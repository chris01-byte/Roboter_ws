"""Knoten tuerweg_planer: Zwischenknoten vor dem Planer (KONZEPT 10.31).

Bietet die Aktion ``compute_path_to_pose`` (nav2_msgs/action/ComputePathToPose)
an, die der Verhaltensbaum ruft, fragt den echten Planer (im Start umbenannt
auf ``planer/compute_path_to_pose``) und legt den Weg nach der Regel
``robot_navigation.tuerweg`` mittig und gerade durch Engstellen der
gespeicherten Karte. Der Baum bleibt, wie er ist.

Verhalten bei Fehlern (im Zweifel der Weg des Planers, nie ein eigener Weg):

- Scheitert der Planer, scheitert die Aktion genauso (gleiches Ergebnis).
- Fehlen Karte oder aktuelle Kostenkarte, ist die Kostenkarte veraltet,
  scheitert ein Teilplan, dauert er zu lange oder wirft die Regel, geht der
  Weg des Planers unverändert weiter.
- Läuft dieser Knoten nicht, gibt es die Aktion nicht: Der Baum plant nicht,
  Amadeus bleibt stehen.

Der Knoten sendet keinen Fahrbefehl. Er veröffentlicht seinen Stand als JSON
auf ``tuerweg/stand_json`` (Zähler und Befund des letzten Plans).

Läuft unter ROS 2 Humble (Roboter) und Jazzy (Simulation): Das Ergebnis des
Planers geht als Ganzes weiter, also auch Felder, die nur eine Fassung kennt.

Betriebsart (Parameter ``art``):

- ``gerade`` (Vorgabe): Türweg wie oben (KONZEPT 10.31).
- ``einparken`` (KONZEPT 10.32): Regel ``robot_navigation.einparken``. Der Weg
  endet vor einer engen Tür am Parkpunkt (der Regler hält dort und dreht zur
  Tür); ist Amadeus dort angekommen, geht der nächste Weg gerade hindurch.
  Dazu bietet der Knoten auch den Dienst ``is_path_valid`` an, den der Baum
  zur Prüfung des Wegs ruft (der Planer im Start umbenannt auf
  ``planer/is_path_valid``): Er reicht jede Frage an den Planer weiter, außer
  für die Etappe zum Parkpunkt, wenn Amadeus sie beendet hat; die gilt dann
  als erledigt (ungültig), und der Baum plant die nächste. Nur mit dem Baum
  ``navigate_to_pose_raumfahrt_einparken.xml`` (Etappen bis zum echten Ziel);
  der Start verdrahtet beides zusammen. Die Lage des Roboters kommt aus TF;
  ohne Lage, Karte oder Kostenkarte: der Weg des Planers.
  Haltepunkte (KONZEPT 10.35, Parameter ``haltepunkte_ordner``): Liegt dort
  eine Datei für die Karte auf /map (Fingerabdruck wie Karten- und
  Raumspeicher), endet die Etappe vor einer Engstelle, auf die ein
  Haltepunkt blickt, an diesem Haltepunkt (``robot_navigation.haltepunkt``).
  Die Datei wird bei jeder Planung auf Änderungen geprüft; passt sie nicht
  zur Karte oder ist sie fehlerhaft, gilt die Regel ohne Haltepunkte.
  Zurücksetzen (KONZEPT 10.44, Parameter ``zuruecksetzen``, nur mit
  ``annaeherung`` und dem Baum mit Freikommen): Hält der Kollisionsmonitor
  Amadeus auf der geraden Strecke durch eine enge Tür an und steht dort
  nichts Neues, meldet der Knoten eine Klemme: Der Weg gilt als ungültig, der
  nächste Plan scheitert einmal, und die Frage, ob der Weg versperrt ist,
  verneint er. So wartet der Baum nicht, sondern ruft gleich das Freikommen;
  danach geht es versetzt neu durch die Tür (``einparken.klemme_versatz``).
"""
import collections
import json
import math
import os
import struct
import threading
import time
from typing import Dict, List, Optional, Sequence, Tuple

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped, Twist
from nav2_msgs.action import ComputePathToPose
from nav2_msgs.srv import IsPathValid
from nav_msgs.msg import OccupancyGrid, Odometry, Path
from rclpy.action import ActionClient, ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
import tf2_ros

import numpy as np

from robot_navigation import (
    durchfahrt, einparken, freikommen_befund, haltepunkt, laserbild, tuerweg)

Punkt = Tuple[float, float]

# Aktion, die der Baum ruft, und Aktion des echten Planers (Start benennt um)
AKTION = 'compute_path_to_pose'
PLANER_AKTION = 'planer/compute_path_to_pose'
KARTE_THEMA = 'map'
KOSTENKARTE_THEMA = 'global_costmap/costmap'
STAND_THEMA = 'tuerweg/stand_json'
SCHEMA = 'tuerweg.v2'
# Betriebsart (Parameter art) und Dienst zur Prüfung des Wegs (nur einparken)
ARTEN = ('gerade', 'einparken')
PFAD_GUELTIG = 'is_path_valid'
PLANER_PFAD_GUELTIG = 'planer/is_path_valid'
PRUEF_FRIST_S = 2.0
TF_FRIST_S = 0.2
# Etappe zum Parkpunkt: höchstens so viele Engstellen ausschließen, weil die
# Ankunft am Parkpunkt nicht frei war, dann der Weg des Planers.
AUSSCHLUSS_MAX = 4
# Am Parkpunkt erst planen, wenn Amadeus still steht: Der Antrieb läuft nach
# (ein Rad braucht für einen Richtungswechsel 1,25 bis 3 s, K-6h); begänne die
# Fahrt durch die Tür, während er noch dreht, drehte er schräg weiter.
# Still: in RUHE_TAKT_S weniger als RUHE_GIER_RAD und RUHE_WEG_M (0,02 rad/s,
# 0,012 m/s); höchstens RUHE_FRIST_S, dann wird trotzdem geplant.
RUHE_TAKT_S = 0.25
RUHE_GIER_RAD = 0.005
RUHE_WEG_M = 0.003
RUHE_FRIST_S = 3.0
# Erledigt auch mit Restwinkel bis einparken.GIER_OHNE_DREHEN_RAD, wenn Amadeus so
# lange still steht (die Drehung steckt fest); Lagen dafür alle LAGE_TAKT_S.
FEST_S = 2.0
LAGE_TAKT_S = 0.2
# Der Planer rechnet auf dem Jetson deutlich unter 1 s; länger heißt Störung.
PLANER_FRIST_S = 5.0
PLANER_DA_FRIST_S = 2.0
# Findet der Planer keinen Weg, fragt der Knoten im Paket Annäherung den zweiten Rechenweg
# (nav2_annaeherung.yaml, dort die Gründe). Seit er vor einer engen Tür wartet, statt dem Weg
# des Planers zu folgen, stünde er sonst dort für immer.
PLANER_ZWEITER = 'GridBasedVoll'
# Die globale Kostenkarte kommt mit 1 Hz (publish_frequency, voll gesendet:
# always_send_full_costmap); älter als so heißt: Was der Laser jetzt sieht,
# ist unbekannt.
KOSTENKARTE_ALTER_MAX_S = 5.0

GRUND_OHNE_KARTE = 'gespeicherte Karte fehlt'
GRUND_OHNE_KOSTENKARTE = 'aktuelle Kostenkarte fehlt'
GRUND_KOSTENKARTE_ALT = 'aktuelle Kostenkarte veraltet'
GRUND_RAHMEN = 'Weg, Karte und Kostenkarte nicht im selben Rahmen'
GRUND_REGEL = 'Fehler in der Regel'
GRUND_TEILPLAN = 'Teilplan gescheitert'
GRUND_UMWEG = 'Umweg zu lang'
GRUND_KEINE = 'keine verwertbare Engstelle'
GRUND_OHNE_LAGE = 'Lage des Roboters unbekannt'
# Angelernte Durchfahrt (KONZEPT 10.37): Auf dem angelernten Weg fährt der Regler
# „Durchfahrt“ (Schritttempo, kurzer Vorausblick; nav2_einparken.yaml). Der Baum wählt
# den Regler über dieses Thema (ControllerSelector); ohne Nachricht den normalen.
REGLER_WAHL_THEMA = 'controller_selector'
REGLER_NORMAL = 'FollowPath'
REGLER_DURCHFAHRT = 'Durchfahrt'
# Paket Annäherung (KONZEPT 10.40, Parameter annaeherung): die Etappe gerade durch die
# enge Tür endet hinter ihr (Etappe mit gerade_ende) und fährt mit dem Regler „Gerade“
# (nav2_annaeherung.yaml: dreht schon ab 0,10 rad Abweichung auf der Stelle zur
# Strecke, statt im Bogen in die Zarge zu ziehen).
REGLER_GERADE = 'Gerade'
# Mittellinie des Durchgangs aus dem Laser (Paket Annäherung, KONZEPT 2.46): verschiebt sich
# die gemessene Linie um mehr als so viel gegenüber der des Wegs, wird der Weg neu gesetzt
# (Laser rauscht um etwa 1 cm; der Spielraum in einer engen Tür beträgt wenige Zentimeter).
# Im Durchgang schon ab 1 cm: Rutscht er an der Schwelle, zählt jeder Zentimeter
# (einparken.GEGENLENKEN_AB_M).
LINIE_NACHFUEHR_M = 0.02
LINIE_NACHFUEHR_TUER_M = 0.01
# Am Parkpunkt wird die Linie im Stand gemessen, bevor die gerade Etappe beginnt: höchstens so
# lange, je Versuch ein neuer Scan (10 Hz). Ohne Messung gilt die Linie der Karte; auf ihr
# blieb Amadeus vor einer engen Tür zweimal von zweimal hängen (KONZEPT 2.49). Fällt später
# eine einzelne Messung aus, gilt die zuletzt gemessene Linie dieser Tür, nicht die der Karte.
LINIE_FRIST_S = 3.0
LINIE_TAKT_S = 0.1
MESSUNG_OHNE_LASER = 'kein frischer Laser'
# Steht Amadeus schon in der engen Tür, geht es von dort gerade weiter, sobald der Laser den
# Durchgang misst; höchstens so lange wird es versucht (einzelne Scans fallen aus).
AB_HIER_FRIST_S = 1.0
# Führung am Laserbild vom Anlernen (Stufe D-2, KONZEPT 2.41): Der Laser (so alt
# höchstens) wird auf das Laserbild der Durchfahrt gelegt; der Weg für den Regler wird
# neu gesetzt, sobald er um NACHFUEHR_* neben dem angelernten läge. Spur: Hinter dem
# Anlauf (dort läuft er noch auf die Linie) gilt der Weg nicht mehr, wenn Amadeus weiter
# als SPUR_MAX_* neben dem angelernten Weg steht.
SCAN_THEMA_VORGABE = '/scan_normiert'
SCAN_ALTER_MAX_S = 0.5
# So lange wartet er höchstens auf die Lage zum Zeitpunkt des Scans (sonst gilt die jetzige)
SCAN_LAGE_FRIST_S = 0.05
NACHFUEHR_M = 0.01
NACHFUEHR_RAD = 0.01
SPUR_ANLAUF_M = 0.40
SPUR_MAX_M = 0.05
SPUR_MAX_RAD = math.radians(10.0)
# Klemme (Parameter zuruecksetzen): was vor und nach dem Kollisionsmonitor befohlen wird, und
# wie Amadeus dabei vorankommt (freikommen_befund.MonitorHalt, dieselbe Regel wie im Knoten
# freikommen). So lange gilt eine gemeldete Klemme: Der Baum fragt binnen eines Takts nach
# dem Weg und danach, ob er versperrt ist.
KLEMME_THEMEN = ('/cmd_vel_smoothed', '/cmd_vel', '/odom')
KLEMME_FRIST_S = 5.0
# So weit muss er nach einer Klemme zurückgesetzt haben, damit ihr Versatz gilt (die kürzeste
# Rückfahrt sind 6 cm).
KLEMME_ZURUECK_M = 0.03
# Ob der Knoten freikommen hier zurücksetzen darf; er liest dasselbe Schema
RUECKZUG_THEMA = '/tuerweg/rueckzug_json'
RUECKZUG_SCHEMA = 'tuerweg_rueckzug.v1'
GRUND_ANKUNFT = 'Ankunft an keinem Parkpunkt frei'
GRUND_ENGE_TUER = 'enge Tür: etwas im Weg, das nicht zur Karte gehört'


def gitter_aus_nachricht(nachricht, belegt_ab=tuerweg.KARTE_BELEGT_AB) -> tuerweg.Gitter:
    """nav_msgs/OccupancyGrid -> Gitter. Ein gedrehtes Raster gibt es in der
    Raumfahrt nicht (map_server und Kostenkarte senden achsparallel)."""
    i = nachricht.info
    return tuerweg.Gitter(nachricht.data, i.width, i.height, i.resolution,
                          i.origin.position.x, i.origin.position.y, belegt_ab=belegt_ab)


def fingerabdruck_aus(nachricht) -> Optional[str]:
    """Fingerabdruck der Karte aus /map, wie ihn Karten- und Raumspeicher rechnen
    (amadeus_map_identity); None, wenn er sich nicht rechnen lässt."""
    try:
        from amadeus_map_identity import compact_occupancy_cells, map_snapshot_fingerprint
        i = nachricht.info
        o, q = i.origin.position, i.origin.orientation
        # Rasterweite ist in nav_msgs/MapMetaData ein float32 (so sieht sie der Speicher)
        raster = struct.unpack('<f', struct.pack('<f', float(i.resolution)))[0]
        return map_snapshot_fingerprint(
            width=int(i.width), height=int(i.height), resolution=raster,
            frame_id=nachricht.header.frame_id,
            origin=(float(o.x), float(o.y), float(o.z), float(q.x), float(q.y), float(q.z),
                    float(q.w)),
            compact_cells=compact_occupancy_cells(cells=nachricht.data,
                                                  cell_count=int(i.width) * int(i.height)))
    except Exception:  # noqa: BLE001 - ohne Fingerabdruck keine Haltepunkte
        return None


def gier_entlang(punkte: Sequence[Punkt]) -> List[float]:
    """Blickrichtung je Wegpunkt aus den Nachbarn."""
    aus = []
    for k in range(len(punkte)):
        nx, ny = punkte[min(k + 1, len(punkte) - 1)]
        px, py = punkte[max(k - 1, 0)]
        aus.append(math.atan2(ny - py, nx - px))
    return aus


def befund_text(befund) -> str:
    """Befund der Regel je Engstelle in einer Zeile: Breite und gerade oder der Grund."""
    teile = []
    for e in befund or ():
        breite = f"{e.get('breite_m', 0.0):.2f}".replace('.', ',') + ' m'
        if 'vor' in e:
            was = 'gerade'
        elif 'park' in e and e.get('durchfahrt') and 'durchfahrt_grund' not in e:
            was = f"Durchfahrt {e['durchfahrt']}"
        elif 'park' in e and e.get('haltepunkt') and 'haltepunkt_grund' not in e:
            was = f"Haltepunkt {e['haltepunkt']}" + (', mit Einfahrt' if 'einfahrt' in e else '')
        elif 'park' in e:
            was = 'einparken'
        elif e.get('durch'):
            was = 'hindurch'
        else:
            was = e.get('bleibt', '?')
            if 'platz_m' in e:
                was += ' (höchstens ' + f"{e['platz_m']:.2f}".replace('.', ',') + ' m frei)'
        if e.get('durchfahrt_grund'):
            was += f" (Durchfahrt {e.get('durchfahrt', '')}: {e['durchfahrt_grund']})"
        if e.get('haltepunkt_grund'):
            was += f" (Haltepunkt {e.get('haltepunkt', '')}: {e['haltepunkt_grund']})"
        teile.append(f'{breite} {was}')
    return '; '.join(teile) or 'keine Engstelle auf dem Weg'


def warte_auf(zukunft, frist_s: float, abbruch=lambda: False, takt_s: float = 0.05) -> bool:
    """Wartet in diesem Faden, bis die rclpy-Zukunft fertig ist (True), die
    Frist abläuft oder abbruch() wahr wird (False); ein anderer Faden des
    Ausführers bedient die Zukunft derweil."""
    fertig = threading.Event()
    zukunft.add_done_callback(lambda _z: fertig.set())
    ende = time.monotonic() + frist_s
    while not (fertig.wait(takt_s) or zukunft.done()):
        if abbruch() or time.monotonic() >= ende:
            return False
    return True


def lage(xy: Punkt, rahmen: str, stempel, gier: float = 0.0) -> PoseStamped:
    p = PoseStamped()
    p.header.frame_id, p.header.stamp = rahmen, stempel
    p.pose.position.x, p.pose.position.y = float(xy[0]), float(xy[1])
    p.pose.orientation.z, p.pose.orientation.w = math.sin(gier / 2), math.cos(gier / 2)
    return p


def gier_aus(q) -> float:
    """Gierwinkel aus einer Quaternion (nur Drehung um z genutzt)."""
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def ist_etappe(pfad, etappe) -> bool:
    """Ist pfad (nav_msgs/Path) der Weg dieser Etappe zum Parkpunkt? Gleich viele
    Punkte und derselbe letzte Punkt."""
    if etappe is None or len(pfad.poses) != etappe['punkte'] or not pfad.poses:
        return False
    p = pfad.poses[-1].pose.position
    return math.hypot(p.x - etappe['ende'][0], p.y - etappe['ende'][1]) < 1e-3


def hindurch_noch(etappe, lage_jetzt) -> bool:
    """Fährt Amadeus gerade durch die Tür, an deren Parkpunkt die Etappe begann
    (einparken.noch_hindurch)?"""
    return (etappe is not None and etappe.get('hindurch_von') is not None
            and not etappe['hindurch_von'].get('weg')      # angelernt: _durchfahrt_stufe
            and lage_jetzt is not None
            and einparken.noch_hindurch(lage_jetzt[:2], etappe['hindurch_von']))


def gleiches_ziel(etappe, ziel) -> bool:
    p = ziel.pose.position
    return (etappe is not None
            and math.hypot(p.x - etappe['ziel'][0], p.y - etappe['ziel'][1]) < 0.01)


class TuerwegPlaner(Node):
    def __init__(self, **optionen):
        super().__init__('tuerweg_planer', **optionen)
        gruppe = ReentrantCallbackGroup()
        self.art = self.declare_parameter('art', 'gerade').value
        if self.art not in ARTEN:
            raise ValueError(f'tuerweg_planer: art={self.art!r} unbekannt '
                             f'(erlaubt: {", ".join(ARTEN)}); nicht gestartet.')
        self.toleranz_xy = float(self.declare_parameter('ziel_toleranz_xy', 0.15).value)
        self.toleranz_gier = float(self.declare_parameter('ziel_toleranz_gier', 0.15).value)
        self.roboter_rahmen = self.declare_parameter('roboter_rahmen', 'base_link').value
        # Haltepunkte (KONZEPT 10.35): Ordner mit einer Datei je Karte (Fingerabdruck);
        # leer: keine. Nur in der Betriebsart einparken.
        self.haltepunkte_ordner = str(self.declare_parameter('haltepunkte_ordner', '').value)
        self._karte_abdruck: Optional[str] = None
        self._haltepunkte: List[Dict] = []
        self._haltepunkte_stand = None       # (Pfad, Änderungszeit) der geladenen Datei
        self._haltepunkte_fehler = ''
        # Durchfahrten (KONZEPT 10.37): wie die Haltepunkte, eigener Ordner
        self.durchfahrten_ordner = str(self.declare_parameter('durchfahrten_ordner', '').value)
        # Paket Annäherung: Drehkreis und Punkt hinter der Tür aus der gepolsterten Kontur,
        # die gerade Strecke als eigene Etappe mit dem Regler „Gerade“ (KONZEPT 10.40)
        annaeherung = self.declare_parameter('annaeherung', False).value
        if not isinstance(annaeherung, bool):
            raise ValueError('annaeherung muss true oder false sein')
        self.annaeherung = annaeherung
        # Zurücksetzen und versetzt neu ansetzen (KONZEPT 10.44), Vorgabe aus
        zuruecksetzen = self.declare_parameter('zuruecksetzen', False).value
        if not isinstance(zuruecksetzen, bool):
            raise ValueError('zuruecksetzen muss true oder false sein')
        if zuruecksetzen and not annaeherung:
            raise ValueError('zuruecksetzen nur mit annaeherung:=true')
        self._monitor_halt = freikommen_befund.MonitorHalt() if zuruecksetzen else None
        # (Stufe, Zeit): 1 gemeldet, 2 Plan verweigert; danach wieder None
        self._klemme = None
        self._befund: List[Dict] = []           # Engstellen des letzten Wegs (Regel)
        self._rueckzug_stand = None
        self._neu_bild = None                   # (Kostenkarte, Karte, Neues) des letzten Bilds
        self.drehform = (einparken.DREHFORM_KONTUR if annaeherung
                         else einparken.DREHFORM_HALTEBEREICH)
        self._durchfahrten: List[Dict] = []
        self._durchfahrten_stand = None
        self._durchfahrten_fehler = ''
        self.scan_thema = str(self.declare_parameter('scan_thema', SCAN_THEMA_VORGABE).value)
        self._scan = None                    # (Zeit, LaserScan)
        self._laser_lage: Dict[str, Tuple[float, float, float]] = {}
        self._etappe = None
        self._lagen = collections.deque(maxlen=int(3 * FEST_S / LAGE_TAKT_S))
        self._schloss = threading.Lock()
        self._karte: Optional[tuerweg.Gitter] = None
        self._karte_rahmen = ''
        self._kosten: Optional[tuerweg.Gitter] = None
        self._kosten_rahmen = ''
        self._kosten_zeit: Optional[float] = None
        self._zaehler = {'plaene': 0, 'mit_tuerweg': 0, 'planer_gescheitert': 0,
                         'etappen_parkpunkt': 0, 'etappen_hindurch': 0,
                         'etappe_erledigt': 0, 'etappen_haltepunkt': 0,
                         'etappen_durchfahrt': 0, 'durchfahrt_belegt': 0,
                         'durchfahrt_spur': 0, 'durchfahrt_ohne_fuehrung': 0,
                         'nachgefuehrt': 0, 'etappen_gerade': 0, 'linie_laser': 0,
                         'linie_gemerkt': 0, 'linie_karte': 0, 'linie_geradeaus': 0,
                         'linie_nachgefuehrt': 0, 'gewartet': 0, 'ab_hier': 0, 'klemmen': 0,
                         'planer_zweiter': 0, 'nachgesehen': 0}
        # Paket Annäherung: der letzte Plan wartet vor einer engen Tür (kein Weg)
        self._wartet = False
        # Paket Annäherung: Weg des Planers, weil das Einparken nur von dort aus nicht ging:
        # (Mitte der Tür, Lage beim letzten Nachsehen), sonst None (einparken.nachsehen)
        self._nachsehen = None
        fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(OccupancyGrid, KARTE_THEMA, self._karte_neu, fest,
                                 callback_group=gruppe)
        self.create_subscription(OccupancyGrid, KOSTENKARTE_THEMA, self._kosten_neu, fest,
                                 callback_group=gruppe)
        self._stand = self.create_publisher(String, STAND_THEMA, fest)
        self._planer = ActionClient(self, ComputePathToPose, PLANER_AKTION,
                                    callback_group=gruppe)
        self._server = ActionServer(
            self, ComputePathToPose, AKTION,
            execute_callback=self._ausfuehren, callback_group=gruppe,
            goal_callback=lambda _g: GoalResponse.ACCEPT,
            cancel_callback=lambda _g: CancelResponse.ACCEPT)
        if self.art == 'einparken':
            self._tf = tf2_ros.Buffer()
            self._tf_hoerer = tf2_ros.TransformListener(self._tf, self)
            self._pruefer = self.create_client(IsPathValid, PLANER_PFAD_GUELTIG,
                                               callback_group=gruppe)
            self.create_service(IsPathValid, PFAD_GUELTIG, self._pfad_gueltig,
                                callback_group=gruppe)
            self.create_timer(LAGE_TAKT_S, self._lage_merken, callback_group=gruppe)
            self._regler_wahl = self.create_publisher(String, REGLER_WAHL_THEMA, fest)
            self.create_subscription(LaserScan, self.scan_thema, self._scan_neu,
                                     qos_profile_sensor_data, callback_group=gruppe)
            if self._monitor_halt is not None:
                for typ, thema, ziel in zip(
                        (Twist, Twist, Odometry), KLEMME_THEMEN,
                        (self._vor_dem_monitor, self._nach_dem_monitor, self._odometrie)):
                    self.create_subscription(typ, thema, ziel, 10, callback_group=gruppe)
                self._rueckzug_stand = self.create_publisher(String, RUECKZUG_THEMA, 10)
            self._regler_melden(REGLER_NORMAL)
        self._melden(None)
        self.get_logger().info(
            f'Türweg bereit ({self.art}): Aktion {AKTION}, Planer unter {PLANER_AKTION}'
            + (f'; Dienst {PFAD_GUELTIG}, Planer unter {PLANER_PFAD_GUELTIG}.'
               if self.art == 'einparken' else '.'))

    # --- Eingänge ----------------------------------------------------------
    def _karte_neu(self, nachricht):
        gitter = gitter_aus_nachricht(nachricht)
        abdruck = (fingerabdruck_aus(nachricht)
                   if self.art == 'einparken'
                   and (self.haltepunkte_ordner or self.durchfahrten_ordner) else None)
        with self._schloss:
            self._karte, self._karte_rahmen = gitter, nachricht.header.frame_id
            self._karte_abdruck = abdruck
            self._haltepunkte_stand = None
            self._durchfahrten_stand = None

    def _durchfahrten_holen(self) -> List[Dict]:
        """Angelernte Durchfahrten der Karte, aufbereitet; neu gelesen, wenn sich die
        Datei geändert hat. Ohne Ordner, ohne Fingerabdruck oder mit einer fehlerhaften
        Datei: keine."""
        if not self.durchfahrten_ordner:
            return []
        with self._schloss:
            abdruck = self._karte_abdruck
        if abdruck is None:
            return []
        try:
            pfad = durchfahrt.datei_fuer(os.path.expanduser(self.durchfahrten_ordner), abdruck)
            stand = (str(pfad), pfad.stat().st_mtime_ns if pfad.exists() else None)
            if stand != self._durchfahrten_stand:
                self._durchfahrten = durchfahrt.laden(pfad, abdruck)
                self._durchfahrten_stand, self._durchfahrten_fehler = stand, ''
                self.get_logger().info(f'Einparken: {len(self._durchfahrten)} angelernte '
                                       'Durchfahrt(en) für diese Karte.')
        except (haltepunkt.AblageFehler, OSError) as fehler:
            self._durchfahrten, self._durchfahrten_stand = [], None
            if str(fehler) != self._durchfahrten_fehler:
                self._durchfahrten_fehler = str(fehler)
                self.get_logger().warn(f'Einparken: Durchfahrten nicht genutzt ({fehler}).')
        return list(self._durchfahrten)

    def _scan_neu(self, nachricht):
        with self._schloss:
            self._scan = (time.monotonic(), nachricht)

    def _laserpunkte(self):
        """Laserpunkte des letzten Scans im Rahmen des Roboters (N, 2) bis zur Reichweite
        des Laserbilds; None ohne frischen Scan oder ohne Lage des Lasers."""
        return self._laserpunkte_mit_stempel()[0]

    def _laserpunkte_mit_stempel(self):
        """(Laserpunkte wie _laserpunkte oder None, Zeitstempel ihres Scans)."""
        with self._schloss:
            scan = self._scan
        if scan is None or time.monotonic() - scan[0] > SCAN_ALTER_MAX_S:
            return None, None
        m = scan[1]
        rahmen = m.header.frame_id
        lage_laser = self._laser_lage.get(rahmen)
        if lage_laser is None:
            try:
                t = self._tf.lookup_transform(self.roboter_rahmen, rahmen, Time(),
                                              timeout=Duration(seconds=TF_FRIST_S))
            except tf2_ros.TransformException:
                return None, None
            lage_laser = (float(t.transform.translation.x), float(t.transform.translation.y),
                          gier_aus(t.transform.rotation))
            self._laser_lage[rahmen] = lage_laser
        r = np.asarray(m.ranges, dtype=float)
        w = m.angle_min + m.angle_increment * np.arange(len(r))
        gut = (np.isfinite(r) & (r >= max(float(m.range_min), 0.05))
               & (r <= min(float(m.range_max), laserbild.BILD_REICHWEITE_M)))
        return laserbild.in_welt(np.column_stack((r[gut] * np.cos(w[gut]),
                                                  r[gut] * np.sin(w[gut]))),
                                 lage_laser), m.header.stamp

    def _punkte_in_der_karte(self, lage_karte):
        """Laserpunkte des letzten Scans im Rahmen der Karte oder None, mit der Lage zum
        Zeitpunkt des Scans: Dreht Amadeus, während der Scan 0,3 s alt ist, wanderte die
        gemessene Tür sonst um Zentimeter mit. Ohne diese Lage gilt die jetzige."""
        punkte, stempel = self._laserpunkte_mit_stempel()
        if punkte is None or lage_karte is None:
            return None
        with self._schloss:
            rahmen = self._karte_rahmen
        damals = self._roboterlage(rahmen or 'map', Time.from_msg(stempel), SCAN_LAGE_FRIST_S)
        return laserbild.in_welt(punkte, lage_karte if damals is None else damals)

    def _gerade_linie(self, park, lage_karte, hinaus=True) -> Tuple[float, str]:
        """Paket Annäherung: Versatz der Linie für die gerade Strecke durch die Tür (zur Mitte
        der engsten Stelle laut Karte, park['mitte_karte']): gemessen mit dem Laser, die
        Mitte der Lücke (einparken.versatz_aus_punkten); fällt die Messung aus, die zuletzt
        gemessene Linie dieser Tür (park['linie']; park lebt vom Parkpunkt bis hinter die
        Tür), und nur wenn nie eine gelang, die Linie der Karte (park['versatz']). Ragt er
        schon in die Tür, entscheidet die Luft zu den Laserpunkten, wie weit er gegenlenkt
        (_ziel_der_linie). park['lichte'] (einparken.Lichte) sagt, ob in der Tür etwas steht,
        das nicht dorthin gehört.
        Sind seine Räder (die Achse) aus dem Rahmen heraus (``hinaus``), gilt keine Messung
        mehr: geradeaus weiter (_geradeaus).
        -> (Versatz, 'laser', 'gemerkt', 'karte' oder 'geradeaus'); park['messung'] nennt den
        Grund der letzten ausgefallenen Messung."""
        if hinaus and einparken.an_der_mitte_vorbei(lage_karte[:2], park,
                                                    park.get('hinter_m', 0.0)):
            return self._geradeaus(park, lage_karte), 'geradeaus'
        park['geradeaus'] = None
        bezug = float(park.get('versatz', 0.0))
        punkte = self._punkte_in_der_karte(lage_karte)
        if punkte is None:
            park['messung'] = MESSUNG_OHNE_LASER
        else:
            befund: Dict = {}
            luecke = einparken.versatz_aus_punkten(
                punkte, park['mitte_karte'], park['achse'],
                park.get('vor_m', 0.0), park.get('hinter_m', 0.0), bezug, befund=befund,
                breite=park.get('breite'))
            lichte = park.setdefault('lichte', einparken.Lichte(park['breite']))
            if luecke is not None or befund.get('messung') == einparken.MESSUNG_KEINE_LUECKE:
                lichte.messung(luecke, time.monotonic(), self._laengs(park, lage_karte))
            else:
                lichte.ohne_messung()
            if luecke is not None:
                park['linie'], park['luecke'] = (luecke[0] + luecke[1]) / 2, tuple(luecke)
                return self._ziel_der_linie(park, lage_karte, punkte), 'laser'
            park['messung'] = befund.get('messung', '')
        if park.get('tuer_linie') is not None:
            return park['tuer_linie'], 'gemerkt'
        if park.get('linie') is not None:
            return self._linie_mit_zusatz(park, float(park['linie'])), 'gemerkt'
        return self._linie_mit_zusatz(park, bezug), 'karte'

    def _geradeaus(self, park, lage_karte) -> float:
        """Hinter dem Rahmen: parallel zur Achse der Tür weiter, dort, wo er quer zu ihr steht.
        Die Räder sind über die Schwelle, nur das Heck steckt noch im Rahmen. Lenken schwenkte
        es gegen die Zarge; dazu misst der Laser die Zargen hinter ihm schlecht, und so kurz
        vor dem Ende der Etappe heißen wenige Zentimeter daneben große Winkel (mit neuer
        Messung drehte er dort in der Simulation bis zu 90 s hin und her). Rutscht er noch
        einmal mehr als LINIE_NACHFUEHR_M, gilt die neue Querlage."""
        lichte = park.get('lichte')
        if lichte is not None:
            lichte.ohne_messung()                   # was hinter ihm ist, hält ihn nicht auf
        park['tuer_linie'] = None
        (mx, my), (ax, ay) = park['mitte_karte'], park['achse']
        quer = -(lage_karte[0] - mx) * ay + (lage_karte[1] - my) * ax
        alt = park.get('geradeaus')
        if alt is None or abs(quer - alt) > LINIE_NACHFUEHR_M:
            park['geradeaus'] = quer
        return park['geradeaus']

    @staticmethod
    def _linie_mit_zusatz(park, mitte: float) -> float:
        """Nach einer Klemme an dieser Tür (park['zusatz']) versetzt, sonst unverändert."""
        return einparken.linie_versetzt(mitte, park.get('zusatz', 0.0), park.get('luecke'))

    def _ziel_der_linie(self, park, lage_karte, punkte) -> float:
        """Versatz nach einer gelungenen Messung: die Mitte der Tür (nach einer Klemme
        versetzt). Ragt er schon in sie, lenkt er gegen, soweit die Laserpunkte (im Rahmen
        der Karte) es zulassen (einparken.quer_im_durchgang), gemerkt in park['tuer_linie'].
        Gerechnet wird, bis er hindurch ist, höchstens bis zum Ende der Etappe."""
        ziel = self._linie_mit_zusatz(park, park['linie'])
        laengs = self._laengs(park, lage_karte)
        durch = (einparken.durchgang_bereich(park.get('vor_m', 0.0),
                                             park.get('hinter_m', 0.0))[1]
                 + einparken.DREH_HINTEN_M)
        bis = min(durch, self._laengs(park, park['hinter'])) - laengs
        if not einparken.im_durchgang(laengs, park.get('vor_m', 0.0)) or bis <= 0.0:
            park['tuer_linie'] = None
            return ziel
        (mx, my), (ax, ay) = park['mitte_karte'], park['achse']
        quer = -(lage_karte[0] - mx) * ay + (lage_karte[1] - my) * ax
        c, s = math.cos(lage_karte[2]), math.sin(lage_karte[2])
        dx, dy = punkte[:, 0] - lage_karte[0], punkte[:, 1] - lage_karte[1]
        park['tuer_linie'] = quer + einparken.quer_im_durchgang(
            np.column_stack((c * dx + s * dy, -s * dx + c * dy)),
            einparken.gier_der_achse(park['achse']) - lage_karte[2], ziel - quer, bis)
        return park['tuer_linie']

    @staticmethod
    def _etwas_in_der_tuer(park, jetzt=True) -> bool:
        """Steht in dieser Tür etwas, das nicht dorthin gehört? ``jetzt``: so, dass er noch
        darauf wartet (einparken.Lichte.schmaler), sonst auch nach der Frist (etwas_da)."""
        lichte = park.get('lichte')
        return lichte is not None and (lichte.schmaler if jetzt else lichte.etwas_da)

    # --- Klemme (Parameter zuruecksetzen) -----------------------------------
    def _vor_dem_monitor(self, m):
        with self._schloss:
            self._monitor_halt.eingang(m.linear.x, m.angular.z, time.monotonic())

    def _nach_dem_monitor(self, m):
        with self._schloss:
            self._monitor_halt.ausgang(m.linear.x, m.angular.z, time.monotonic())

    def _odometrie(self, m):
        p = m.pose.pose
        with self._schloss:
            self._monitor_halt.lage(p.position.x, p.position.y, gier_aus(p.orientation),
                                    time.monotonic())

    def _klemme_stufe(self) -> int:
        with self._schloss:
            klemme = self._klemme
        if klemme is None or time.monotonic() - klemme[1] > KLEMME_FRIST_S:
            return 0
        return klemme[0]

    def _klemme_setzen(self, stufe):
        with self._schloss:
            self._klemme = None if stufe is None else (stufe, time.monotonic())

    def _klemmt(self, etappe, lage_jetzt, karte, kosten) -> bool:
        """Hält der Kollisionsmonitor Amadeus auf der geraden Strecke an, ohne dass auf ihr
        etwas Neues steht (dann wartet er wie bisher)? Merkt sich dann den Versatz für den
        nächsten Anlauf (park['zusatz']) und meldet die Klemme."""
        if self._monitor_halt is None:
            return False
        with self._schloss:
            haelt = self._monitor_halt.haelt(time.monotonic())
        if not haelt:
            return False
        durch = etappe['hindurch_von']
        if 'versatz' in etappe and 'mitte_karte' in durch:
            self._gerade_linie(durch, lage_jetzt)       # misst neu, ob dort etwas steht
            if self._etwas_in_der_tuer(durch, jetzt=False) or not self._ohne_neues(
                    karte, kosten, durch, lage_jetzt, etappe['versatz']):
                return False
        elif not tuerweg.kontur_frei(tuerweg.neue_hindernisse(kosten, karte), lage_jetzt[:2],
                                     tuple(etappe['ende'])):
            return False
        punkte = self._laserpunkte()
        weg = einparken.klemme_versatz(punkte) if punkte is not None else 0.0
        # gilt erst, wenn er wirklich zurückgesetzt hat (_klemme_uebernehmen)
        durch['klemme'] = (self._laengs(durch, lage_jetzt), weg)
        self._klemme_setzen(1)
        self._zaehlen('klemmen')
        self.get_logger().warn(
            'Einparken: klemmt in der engen Tür (der Kollisionsmonitor hält an); '
            f'zurücksetzen und {weg * 100:+.0f} cm versetzt neu ansetzen.')
        return True

    @staticmethod
    def _laengs(park, lage_jetzt) -> float:
        """Lage entlang der Achse der Tür ab ihrer Mitte (negativ: davor). Eine Etappe vom
        Haltepunkt kennt nur 'mitte'."""
        (mx, my), (ax, ay) = park.get('mitte_karte') or park['mitte'], park['achse']
        return (lage_jetzt[0] - mx) * ax + (lage_jetzt[1] - my) * ay

    def _klemme_uebernehmen(self, park, lage_jetzt):
        """Hat Amadeus nach einer Klemme zurückgesetzt, gilt ihr Versatz für den neuen
        Anlauf (park['zusatz'], zusammen höchstens KLEMME_VERSATZ_GESAMT_M). Ohne Rückfahrt
        nicht: Sonst wüchse er im Stand mit jedem Versuch."""
        klemme = park.get('klemme')
        if klemme is None or self._laengs(park, lage_jetzt) > klemme[0] - KLEMME_ZURUECK_M:
            return
        park['klemme'] = None
        grenze = einparken.KLEMME_VERSATZ_GESAMT_M
        park['zusatz'] = min(grenze, max(-grenze, park.get('zusatz', 0.0) + klemme[1]))

    def _rueckzug_melden(self, erlaubt, grund=''):
        """Dem Knoten freikommen sagen, ob Amadeus hier zurücksetzen darf (nur an einer
        engen Tür, nur ohne etwas Neues vor ihm)."""
        if self._rueckzug_stand is not None:
            self._rueckzug_stand.publish(String(data=json.dumps(
                {'schema': RUECKZUG_SCHEMA, 'erlaubt': bool(erlaubt), 'grund': grund},
                ensure_ascii=False)))

    def _rueckzug_pruefen(self, rahmen):
        """Mit jeder Antwort an den Baum: Fährt er gerade durch eine Tür (die gerade
        Etappe), oder steht er an einer engen Tür seines letzten Wegs, und steht vor ihm
        nichts, das nicht zur Karte gehört? Der Baum ruft das Freikommen gleich nach dieser
        Antwort."""
        if self._rueckzug_stand is None:
            return
        lage_jetzt = self._roboterlage(rahmen or 'map')
        karte, kosten, grund = self._gitter(rahmen or 'map')
        with self._schloss:
            tueren, etappe = list(self._befund), self._etappe or {}
        durch = etappe.get('hindurch_von') or {}
        if grund is None and lage_jetzt is None:
            grund = GRUND_OHNE_LAGE
        if grund is None and not etappe.get('gerade_ende') \
                and not einparken.an_enger_tuer(lage_jetzt, tueren):
            grund = 'keine enge Tür'
        if grund is None and (
                self._etwas_in_der_tuer(durch, jetzt=False)
                or einparken.neues_voraus(self._neues(kosten, karte), lage_jetzt)):
            grund = 'etwas Neues vor ihm'
        self._rueckzug_melden(grund is None, grund or '')

    def _linie_messen(self, ziel, auftrag):
        """Paket Annäherung: Steht Amadeus am Parkpunkt (Etappe beendet), im Stand die
        Mittellinie messen, bevor die gerade Etappe beginnt; höchstens LINIE_FRIST_S."""
        with self._schloss:
            etappe = self._etappe
        park = etappe.get('park') if etappe is not None else None
        if not self.annaeherung or not gleiches_ziel(etappe, ziel) or park is None \
                or 'mitte_karte' not in park:
            return
        rahmen = ziel.header.frame_id or 'map'
        ende = time.monotonic() + LINIE_FRIST_S
        while True:
            jetzt = self._roboterlage(rahmen)
            if jetzt is not None:
                if not self._erledigt(etappe, jetzt):
                    return                      # noch nicht zur Tür gedreht
                if self._gerade_linie(park, jetzt)[1] == 'laser':
                    return
            if time.monotonic() >= ende or auftrag.is_cancel_requested:
                break
            time.sleep(LINIE_TAKT_S)
        self.get_logger().warn(
            'Einparken: Mittellinie am Parkpunkt nicht gemessen '
            f"({park.get('messung') or GRUND_OHNE_LAGE}); es gilt die Linie der Karte.")

    def _gerade_ecken(self, park, jetzt: Punkt, versatz: float) -> List[Punkt]:
        """Paket Annäherung: Ecken des Wegs gerade durch die Tür auf der Linie mit dem
        Versatz (einparken.linie_ecken), bis auf die Höhe von park['hinter']."""
        linie = einparken.versetzt(park['mitte_karte'], park['achse'], versatz)
        ax, ay = park['achse']
        ende_laengs = ((park['hinter'][0] - linie[0]) * ax + (park['hinter'][1] - linie[1]) * ay)
        return einparken.linie_ecken(jetzt[:2], linie, park['achse'], ende_laengs)

    def _neues(self, kosten, karte):
        """Was weiter als NEU_AN_DER_LINIE_M von jeder Wand der Karte liegt; einmal je Bild der
        Kostenkarte gerechnet."""
        with self._schloss:
            alt = self._neu_bild
        if alt is None or alt[0] is not kosten or alt[1] is not karte:
            alt = (kosten, karte, tuerweg.neue_hindernisse(kosten, karte,
                                                           einparken.NEU_AN_DER_LINIE_M))
            with self._schloss:
                self._neu_bild = alt
        return alt[2]

    def _ohne_neues(self, karte, kosten, park, lage_jetzt, versatz, gemessen=False) -> bool:
        """Paket Annäherung: Steht auf der Linie ab hier bis dorthin, wo die Kontur am Ende der
        Etappe vorn reicht, nichts, das nicht zur Karte gehört? ``gemessen``: Den Durchgang
        selbst hat der Laser gerade frei gemessen; geprüft wird davor und dahinter."""
        hier = self._laengs(park, lage_jetzt)
        ende = self._laengs(park, park['hinter']) + einparken.KONTUR_VORN_M
        davor, dahinter = einparken.durchgang_bereich(park.get('vor_m', 0.0),
                                                      park.get('hinter_m', 0.0))
        neu = self._neues(kosten, karte)
        return all(einparken.linie_ohne_neues(neu, park['mitte_karte'], park['achse'], versatz,
                                              von, bis)
                   for von, bis in (((hier, -davor), (max(hier, dahinter), ende)) if gemessen
                                    else ((hier, ende),)))

    def _linie_sperre(self, karte, kosten, park, lage_jetzt, versatz, quelle) -> Optional[str]:
        """Paket Annäherung: None, wenn er auf dieser Linie gerade durch die Tür darf, sonst
        'neues' (dort steht etwas, das nicht zur Karte gehört) oder 'karte'. Auf der Linie
        der Karte müssen Karte und Kostenkarte im Streifen der Kontur frei sein. Auf der
        gemessenen gilt der Laser statt der Karte: Steht nach ihrer Breite nichts in der Tür
        (einparken.Lichte), hat er den Durchgang frei gemessen, und geprüft wird nur, ob
        davor oder dahinter etwas Neues steht; gilt die gemerkte (die Messung fiel aus), prüft
        er das überall. Die Wände selbst hält der Kollisionsmonitor am Laser ab."""
        if quelle == 'karte':
            if self._etwas_in_der_tuer(park):
                return 'neues'
            grund = einparken.linie_frei(karte, tuerweg.neue_hindernisse(kosten, karte),
                                         self._gerade_ecken(park, lage_jetzt, versatz))
            return (None if grund is None else
                    'neues' if grund == einparken.GRUND_BELEGT else 'karte')
        if self._etwas_in_der_tuer(park) or not self._ohne_neues(
                karte, kosten, park, lage_jetzt, versatz, quelle == 'laser'):
            return 'neues'
        return None

    def _fuehrung(self, durch, lage_karte):
        """Standort am Laserbild der Durchfahrt (laserbild.ausrichten), mit der Umrechnung
        vom Rahmen der Karte in den des angelernten Wegs (``um``) und den Laserpunkten
        in diesem Rahmen (``punkte``). None, wenn die Durchfahrt kein Laserbild hat."""
        bild = durch.get('bild')
        if bild is None:
            return None
        punkte = self._laserpunkte()
        if punkte is None:
            return {'gilt': False, 'grund': 'kein frischer Laser'}
        r = laserbild.ausrichten(bild, punkte, lage_karte)
        if r['gilt']:
            r['um'] = laserbild.umrechnung(lage_karte, r['lage'])
            r['punkte'] = laserbild.in_welt(punkte, r['lage'])
        return r

    def _durchfahrt_pruefen(self, durch, lage_karte, karte, kosten):
        """(Grund oder None, Führung, Lage im Rahmen des angelernten Wegs, Rest des Wegs
        in diesem Rahmen). Grund: 'ohne_fuehrung' (Laserbild da, passt aber nicht),
        'spur' (zu weit neben dem angelernten Weg), 'belegt' (etwas im Streifen)."""
        fuehrung = self._fuehrung(durch, lage_karte)
        if fuehrung is not None and not fuehrung['gilt']:
            return 'ohne_fuehrung', fuehrung, tuple(lage_karte), []
        lage_weg = tuple(lage_karte) if fuehrung is None else fuehrung['lage']
        rest = durchfahrt.rest_ab(lage_weg[:2], durch['weg'])
        if len(rest) < 2:
            return 'belegt', fuehrung, lage_weg, rest
        if fuehrung is None:
            frei = durchfahrt.weg_frei(karte, tuerweg.neue_hindernisse(kosten, karte), rest)
            return (None if frei else 'belegt'), fuehrung, lage_weg, rest
        k, quer, blick = laserbild.spur(lage_weg, durch['weg'])
        fuehrung['spur_m'] = quer
        if (k * durchfahrt.ABSTAND_M > SPUR_ANLAUF_M
                and (abs(quer) > SPUR_MAX_M or abs(blick) > SPUR_MAX_RAD)):
            return 'spur', fuehrung, lage_weg, rest
        if laserbild.korridor_belegt(fuehrung['punkte'], rest, ab=lage_weg[:2]) is not None:
            return 'belegt', fuehrung, lage_weg, rest
        return None, fuehrung, lage_weg, rest

    def _regler_melden(self, name: str):
        """Wahl des Reglers für den Weg, der gleich zurückgegeben wird."""
        self._regler_wahl.publish(String(data=name))

    def _haltepunkte_holen(self) -> List[Dict]:
        """Haltepunkte der Karte; die Datei wird neu gelesen, wenn sie sich geändert hat.
        Ohne Ordner, ohne Fingerabdruck oder mit einer fehlerhaften Datei: keine."""
        if not self.haltepunkte_ordner:
            return []
        with self._schloss:
            abdruck = self._karte_abdruck
        if abdruck is None:
            return []
        try:
            pfad = haltepunkt.datei_fuer(os.path.expanduser(self.haltepunkte_ordner), abdruck)
            stand = (str(pfad), pfad.stat().st_mtime_ns if pfad.exists() else None)
            if stand != self._haltepunkte_stand:
                self._haltepunkte = haltepunkt.laden(pfad, abdruck)
                self._haltepunkte_stand, self._haltepunkte_fehler = stand, ''
                self.get_logger().info(f'Einparken: {len(self._haltepunkte)} Haltepunkt(e) '
                                       'für diese Karte.')
        except (haltepunkt.AblageFehler, OSError) as fehler:
            self._haltepunkte, self._haltepunkte_stand = [], None
            if str(fehler) != self._haltepunkte_fehler:
                self._haltepunkte_fehler = str(fehler)
                self.get_logger().warn(f'Einparken: Haltepunkte nicht genutzt ({fehler}).')
        return list(self._haltepunkte)

    def _kosten_neu(self, nachricht):
        gitter = gitter_aus_nachricht(nachricht, belegt_ab=tuerweg.KOSTEN_HINDERNIS)
        with self._schloss:
            self._kosten, self._kosten_zeit = gitter, time.monotonic()
            self._kosten_rahmen = nachricht.header.frame_id

    # --- Planer ------------------------------------------------------------
    def _planen(self, ziel, start, kennung, auftrag):
        """(Ergebnis des echten Planers oder None, gelungen). None: nicht da,
        abgelehnt, Frist, Abbruch verlangt. Gelungen nur mit einem Weg."""
        g = ComputePathToPose.Goal()
        g.goal, g.planner_id = ziel, kennung
        if start is not None:
            g.start, g.use_start = start, True
        if not self._planer.wait_for_server(timeout_sec=PLANER_DA_FRIST_S):
            self.get_logger().error(f'Türweg: Planer unter {PLANER_AKTION} nicht da.')
            return None, False
        senden = self._planer.send_goal_async(g)
        if not warte_auf(senden, PLANER_DA_FRIST_S):
            return None, False
        griff = senden.result()
        if griff is None or not griff.accepted:
            return None, False
        ergebnis = griff.get_result_async()
        if not warte_auf(ergebnis, PLANER_FRIST_S, lambda: auftrag.is_cancel_requested):
            griff.cancel_goal_async()
            return None, False
        antwort = ergebnis.result()
        if antwort is None:
            return None, False
        gelungen = (antwort.status == GoalStatus.STATUS_SUCCEEDED
                    and bool(antwort.result.path.poses))
        return antwort.result, gelungen

    def _planen_mit_zweitem(self, ziel, start, kennung, auftrag):
        """Wie _planen. Findet der Planer keinen Weg, fragt der Knoten im Paket Annäherung
        gleich noch den zweiten Rechenweg (PLANER_ZWEITER)."""
        erst, gelungen = self._planen(ziel, start, kennung, auftrag)
        if gelungen or erst is None or not self.annaeherung:
            return erst, gelungen
        zweit, gelungen = self._planen(ziel, start, PLANER_ZWEITER, auftrag)
        if not gelungen:
            return erst, False
        self._zaehlen('planer_zweiter')
        return zweit, True

    # --- Stand -------------------------------------------------------------
    def _melden(self, letzter):
        with self._schloss:
            stand = {'schema': SCHEMA, 'art': self.art, **self._zaehler,
                     'haltepunkte': len(self._haltepunkte),
                     'durchfahrten': len(self._durchfahrten), 'letzter': letzter}
        self._stand.publish(String(data=json.dumps(stand, ensure_ascii=False)))

    def _zaehlen(self, name):
        with self._schloss:
            self._zaehler[name] += 1

    def _gitter(self, rahmen):
        """(Karte, Kostenkarte, Grund): Grund nennt, warum die Regel nicht
        angewandt werden kann."""
        with self._schloss:
            karte, kosten, zeit = self._karte, self._kosten, self._kosten_zeit
            rahmen_da = (self._karte_rahmen, self._kosten_rahmen)
        if karte is None:
            return None, None, GRUND_OHNE_KARTE
        if kosten is None or zeit is None:
            return None, None, GRUND_OHNE_KOSTENKARTE
        if time.monotonic() - zeit > KOSTENKARTE_ALTER_MAX_S:
            return None, None, GRUND_KOSTENKARTE_ALT
        if any(rahmen.lstrip('/') != r.lstrip('/') for r in rahmen_da):
            return None, None, GRUND_RAHMEN
        return karte, kosten, None

    # --- Aktion ------------------------------------------------------------
    def _ausfuehren(self, auftrag):
        anfrage = auftrag.request
        start_vorgabe = anfrage.start if anfrage.use_start else None
        erst = None
        self._wartet = False
        if self._klemme_stufe() == 1:
            # Klemme gemeldet: kein Weg; der Baum ruft das Freikommen (_pfad_gueltig)
            self._klemme_setzen(2)
            self._melden({'ergebnis': 'klemme'})
            auftrag.abort()
            return ComputePathToPose.Result()
        self._klemme_setzen(None)
        if self.art == 'einparken':
            if self._am_parkpunkt_ruhe_abwarten(anfrage.goal, auftrag):
                self._linie_messen(anfrage.goal, auftrag)
            # am Anfang einer angelernten Durchfahrt oder schon darauf: ihr Weg, ohne Planer
            stufe = self._durchfahrt_stufe(anfrage)
            if stufe is not None:
                ergebnis, letzter = stufe
                self._zaehlen('plaene')
                self._melden(letzter)
                if ergebnis is None:
                    auftrag.abort()
                    return ComputePathToPose.Result()
                self._zaehlen('mit_tuerweg')
                self._regler_melden(REGLER_DURCHFAHRT)
                auftrag.succeed()
                return ergebnis
            # geparkt: gerade hindurch, der Planer erst ab hinter der Tür
            erst = self._hindurch_weg(anfrage, auftrag)
        if erst is not None:
            gelungen = True
        else:
            erst, gelungen = self._planen_mit_zweitem(
                anfrage.goal, start_vorgabe, anfrage.planner_id, auftrag)
        self._zaehlen('plaene')
        leer = ComputePathToPose.Result()
        if auftrag.is_cancel_requested:
            auftrag.canceled()
            return erst if erst is not None else leer
        if erst is None or not gelungen:
            # der Planer hat keinen Weg: genauso scheitern
            self._zaehlen('planer_gescheitert')
            self._melden({'ergebnis': 'planer_gescheitert'})
            auftrag.abort()
            return erst if erst is not None else leer
        if self.art == 'einparken':
            pfad, letzter = self._einparken(erst.path, anfrage, start_vorgabe, auftrag)
        else:
            pfad, letzter = self._tuerweg(erst.path, anfrage, start_vorgabe, auftrag)
        if auftrag.is_cancel_requested:
            auftrag.canceled()
            return erst
        if letzter['ergebnis'] == 'wartet':
            # Paket Annäherung: vor einer engen Tür warten, statt mit dem normalen Regler
            # hindurch zu fahren. Kein Weg; der Baum wartet und fragt wieder (_pfad_gueltig)
            self._wartet = True
            self._zaehlen('gewartet')
            self._melden(letzter)
            auftrag.abort()
            return leer
        if pfad is not None:
            self._zaehlen('mit_tuerweg')
            erst.path = pfad
        if self.art == 'einparken':
            with self._schloss:
                etappe = self._etappe
            gerade = pfad is not None and etappe is not None and etappe.get('gerade_ende')
            self._regler_melden(REGLER_GERADE if gerade else REGLER_NORMAL)
        self._melden(letzter)
        auftrag.succeed()
        return erst

    def _tuerweg(self, weg_planer, anfrage, start_vorgabe, auftrag):
        """(Weg mit Türweg oder None, Befund für den Stand)."""
        rahmen, stempel = weg_planer.header.frame_id, weg_planer.header.stamp
        weg = [(q.pose.position.x, q.pose.position.y) for q in weg_planer.poses]
        karte, kosten, grund = self._gitter(rahmen)
        if grund is not None:
            self.get_logger().warn(f'Türweg: Weg des Planers ({grund}).',
                                   throttle_duration_sec=10.0)
            return None, {'ergebnis': 'planer', 'grund': grund}
        ziel = (anfrage.goal.pose.position.x, anfrage.goal.pose.position.y)
        try:
            teile, befund = tuerweg.tuerweg_plan(karte, kosten, weg, weg[0], ziel)
        except Exception as fehler:  # noqa: BLE001 - im Zweifel der Weg des Planers
            self.get_logger().error(f'Türweg: Weg des Planers ({GRUND_REGEL}: {fehler!r}).')
            return None, {'ergebnis': 'planer', 'grund': GRUND_REGEL}
        if teile is None:
            self.get_logger().info(f'Türweg: Weg des Planers ({befund_text(befund)}).')
            return None, {'ergebnis': 'planer', 'grund': GRUND_KEINE, 'engstellen': befund}
        punkte = self._zusammensetzen(teile, weg[0], anfrage, start_vorgabe, auftrag,
                                      rahmen, stempel)
        if punkte is None:
            self.get_logger().warn(f'Türweg: Weg des Planers ({GRUND_TEILPLAN}).')
            return None, {'ergebnis': 'planer', 'grund': GRUND_TEILPLAN,
                          'engstellen': befund}
        if not tuerweg.umweg_zulaessig(weg, punkte):
            self.get_logger().warn(f'Türweg: Weg des Planers ({GRUND_UMWEG}).')
            return None, {'ergebnis': 'planer', 'grund': GRUND_UMWEG, 'engstellen': befund}
        pfad = Path()
        pfad.header.frame_id, pfad.header.stamp = rahmen, stempel
        for xy, gier in zip(punkte, gier_entlang(punkte)):
            pfad.poses.append(lage(xy, rahmen, stempel, gier))
        pfad.poses[-1].pose.orientation = anfrage.goal.pose.orientation
        geaendert = sum(1 for e in befund if 'vor' in e)
        self.get_logger().info(
            f'Türweg: {geaendert} Engstelle(n) mittig und gerade, {len(punkte)} Wegpunkte '
            f'({befund_text(befund)}).')
        return pfad, {'ergebnis': 'tuerweg', 'engstellen': befund}

    def _zusammensetzen(self, teile, jetzt: Punkt, anfrage, start_vorgabe, auftrag, rahmen,
                        stempel) -> Optional[List[Punkt]]:
        """Punkte aus den Teilstücken; Teile des Planers neu geplant. None, wenn ein
        Teilplan scheitert. von = None heißt jetzige Lage (jetzt)."""
        punkte: List[Punkt] = []
        for art, von, nach in teile:
            if art == 'gerade':
                stueck = tuerweg.gerade(jetzt if von is None else von, nach)
                punkte += stueck if not punkte else stueck[1:]
                continue
            z = anfrage.goal if nach is None else lage(nach, rahmen, stempel)
            s = start_vorgabe if von is None else lage(von, rahmen, stempel)
            teil, gelungen = self._planen_mit_zweitem(z, s, anfrage.planner_id, auftrag)
            if teil is None or not gelungen:
                return None
            stueck = [(q.pose.position.x, q.pose.position.y) for q in teil.path.poses]
            punkte += stueck if not punkte else stueck[1:]
        return punkte

    # --- Einparken (art einparken) -----------------------------------------
    def _roboterlage(self, rahmen, zeit=None,
                     frist_s=None) -> Optional[Tuple[float, float, float]]:
        """(x, y, Gier) des Roboters im Rahmen, jetzt oder zu ``zeit``; None ohne TF."""
        try:
            t = self._tf.lookup_transform(
                rahmen, self.roboter_rahmen, Time() if zeit is None else zeit,
                timeout=Duration(seconds=TF_FRIST_S if frist_s is None else frist_s))
        except Exception:  # noqa: BLE001 - jede TF-Störung: Lage unbekannt
            return None
        v = t.transform.translation
        return float(v.x), float(v.y), gier_aus(t.transform.rotation)

    def _am_parkpunkt_ruhe_abwarten(self, ziel, auftrag) -> bool:
        """Steht Amadeus am Parkpunkt der Etappe zu diesem Ziel (Lage wie beendet,
        Winkel egal), wartet dies, bis er still steht (höchstens RUHE_FRIST_S).
        True, wenn gewartet wurde und er still steht."""
        with self._schloss:
            etappe = self._etappe
        if not gleiches_ziel(etappe, ziel) or etappe['park'] is None:
            return False
        rahmen = ziel.header.frame_id or 'map'
        vorher = self._roboterlage(rahmen)
        if vorher is None or not einparken.ist_geparkt(
                vorher, etappe['ende'], etappe['gier_achse'], self.toleranz_xy, math.pi):
            return False
        ende = time.monotonic() + RUHE_FRIST_S
        while time.monotonic() < ende and not auftrag.is_cancel_requested:
            time.sleep(RUHE_TAKT_S)
            jetzt = self._roboterlage(rahmen)
            if jetzt is None:
                return False
            dgier = abs((jetzt[2] - vorher[2] + math.pi) % (2 * math.pi) - math.pi)
            if dgier < RUHE_GIER_RAD and math.hypot(jetzt[0] - vorher[0],
                                                    jetzt[1] - vorher[1]) < RUHE_WEG_M:
                return True
            vorher = jetzt
        return False

    def _durchfahrt_stufe(self, anfrage):
        """Steht Amadeus am Anfang einer angelernten Durchfahrt (Etappe dorthin beendet)
        oder fährt er schon darauf: (Ergebnis mit ihrem Weg, Befund); der Weg endet am
        Ende der Durchfahrt und ist eine eigene Etappe mit dem Regler „Durchfahrt“.
        Hat die Durchfahrt ein Laserbild, richtet sich der Weg nach dem Standort am
        Laserbild, nicht nach der Lokalisierung (Stufe D-2). Liegt etwas im Streifen des
        angelernten Wegs, steht Amadeus zu weit daneben oder passt das Laserbild nicht:
        (None, Befund), dann gibt es keinen Weg (der Baum wartet und fragt wieder;
        ausgewichen wird in der Durchfahrt nie). Sonst None: dann plant der Planer wie
        immer."""
        with self._schloss:
            etappe = self._etappe
        if not gleiches_ziel(etappe, anfrage.goal):
            return None
        rahmen = anfrage.goal.header.frame_id or 'map'
        jetzt = self._roboterlage(rahmen)
        if jetzt is None:
            return None
        unterwegs = bool(etappe.get('durchfahrt_ende'))
        if unterwegs:
            durch = etappe['hindurch_von']
            if self._erledigt(etappe, jetzt):
                self._etappe_setzen(None)       # am Ende: wieder der Planer
                return None
        elif (etappe['park'] is not None and etappe['park'].get('weg')
              and self._erledigt(etappe, jetzt)):
            durch = etappe['park']
        else:
            return None
        karte, kosten, grund = self._gitter(rahmen)
        if grund is not None:
            return None
        kennung = durch['durchfahrt']
        grund, fuehrung, lage_weg, rest = self._durchfahrt_pruefen(durch, jetzt, karte, kosten)
        if (unterwegs and grund != 'ohne_fuehrung'
                and durchfahrt.noch_unterwegs(lage_weg[:2], durch['weg']) is None):
            self._etappe_setzen(None)           # vom Weg ab oder am Ende: wieder der Planer
            return None
        if grund is not None:
            self._zaehlen('durchfahrt_' + grund)
            text = {'belegt': 'belegt (etwas liegt auf dem angelernten Weg)',
                    'spur': 'verlassen (Amadeus steht '
                            f"{abs((fuehrung or {}).get('spur_m', 0.0)) * 100:.1f} cm neben "
                            'dem angelernten Weg)'.replace('.', ','),
                    'ohne_fuehrung': 'ohne Führung (das Laserbild passt nicht: '
                                     f"{(fuehrung or {}).get('grund', '')})"}[grund]
            self.get_logger().warn(f'Einparken: Durchfahrt {kennung} {text}; kein Weg.',
                                   throttle_duration_sec=5.0)
            return None, {'ergebnis': 'durchfahrt_' + grund, 'durchfahrt': kennung}
        um = None
        if fuehrung is not None:
            um = fuehrung['um']
            rest = laserbild.anwenden(laserbild.umrechnung(lage_weg, jetzt), rest)
        stempel = anfrage.goal.header.stamp
        pfad = Path()
        pfad.header.frame_id, pfad.header.stamp = rahmen, stempel
        for x, y, gier in rest:
            pfad.poses.append(lage((x, y), rahmen, stempel, gier))
        ziel = (anfrage.goal.pose.position.x, anfrage.goal.pose.position.y)
        self._etappe_setzen({'ziel': ziel, 'park': None, 'ende': (rest[-1][0], rest[-1][1]),
                             'gier_achse': rest[-1][2], 'punkte': len(rest), 'rahmen': rahmen,
                             'hindurch_von': durch, 'durchfahrt_ende': True, 'um': um})
        self._zaehlen('etappen_durchfahrt')
        befund = {'ergebnis': 'durchfahrt', 'durchfahrt': kennung, 'hindurch': True}
        zusatz = ''
        if fuehrung is not None:
            befund['fuehrung'] = {'korrektur_m': round(fuehrung['korrektur_m'], 3),
                                  'korrektur_rad': round(fuehrung['korrektur_rad'], 4),
                                  'anteil': round(fuehrung['anteil'], 2),
                                  'spur_m': round(fuehrung['spur_m'], 3)}
            zusatz = (f", Laserbild: Standort um {fuehrung['korrektur_m'] * 100:.1f} cm "
                      f"berichtigt ({fuehrung['anteil'] * 100:.0f} % passen), Spur "
                      f"{fuehrung['spur_m'] * 100:+.1f} cm").replace('.', ',')
        self.get_logger().info(f'Einparken: Durchfahrt {kennung}, angelernter Weg, '
                               f'{len(rest)} Wegpunkte{zusatz}.')
        ergebnis = ComputePathToPose.Result()
        ergebnis.path = pfad
        return ergebnis, befund

    def _hindurch_weg(self, anfrage, auftrag):
        """Steht Amadeus am Parkpunkt der Etappe zu diesem Ziel (oder fährt er schon
        gerade durch die Tür, hindurch_noch) und ist die gerade Strecke bis hinter die
        Tür frei: Ergebnis des Planers ab dort, mit dem Weg gerade hindurch davor.
        Sonst None (dann plant der Planer wie immer).

        So hängt die Fahrt durch die enge Tür nicht davon ab, ob der Planer selbst
        hindurch findet (er rechnet mit einem Kreis um Amadeus, der an der Tür
        breiter ist als die Kontur); die gerade Strecke prüft die Regel gegen
        gespeicherte Karte und neue Hindernisse, und Regler, Fahrtor und
        Kollisionsmonitor prüfen sie wie jede Fahrt."""
        with self._schloss:
            etappe = self._etappe
        if not gleiches_ziel(etappe, anfrage.goal):
            return None
        rahmen = anfrage.goal.header.frame_id or 'map'
        jetzt = self._roboterlage(rahmen)
        if jetzt is None or etappe.get('durchfahrt_ende'):
            return None
        if etappe['park'] is not None and etappe['park'].get('weg'):
            return None                     # angelernt: _durchfahrt_stufe
        if etappe.get('gerade_ende'):
            # Paket Annäherung: die gerade Etappe selbst; nach ihrem Ende plant der Planer
            if self._erledigt(etappe, jetzt) or not hindurch_noch(etappe, jetzt):
                return None
            durch = etappe['hindurch_von']
        elif self._erledigt(etappe, jetzt):
            durch = etappe['park']
        elif hindurch_noch(etappe, jetzt):
            durch = etappe['hindurch_von']
        else:
            return None
        karte, kosten, grund = self._gitter(rahmen)
        if grund is not None:
            return None
        if self.annaeherung and 'mitte_karte' in durch:
            # Paket Annäherung: auf der Mittellinie des Durchgangs (_gerade_linie)
            versatz, quelle = self._gerade_linie(durch, jetzt)
            if self._linie_sperre(karte, kosten, durch, jetzt, versatz, quelle) is not None:
                return None
            ecken = self._gerade_ecken(durch, jetzt, versatz)
            hinter = ecken[-1]
            strecke = einparken.punkte_der_ecken(ecken)
        else:
            neu = tuerweg.neue_hindernisse(kosten, karte)
            hinter = tuple(durch['hinter'])
            if einparken.gerade_frei(karte, neu, jetzt[:2], hinter) is not None:
                return None
            strecke = tuerweg.gerade(jetzt[:2], hinter)
        stempel = anfrage.goal.header.stamp
        teil, gelungen = self._planen_mit_zweitem(
            anfrage.goal, lage(hinter, rahmen, stempel), anfrage.planner_id, auftrag)
        if teil is None or not gelungen:
            return None
        punkte = strecke + [
            (q.pose.position.x, q.pose.position.y) for q in teil.path.poses][1:]
        pfad = Path()
        pfad.header = teil.path.header
        for xy, gier in zip(punkte, gier_entlang(punkte)):
            pfad.poses.append(lage(xy, pfad.header.frame_id, pfad.header.stamp, gier))
        pfad.poses[-1].pose.orientation = anfrage.goal.pose.orientation
        teil.path = pfad
        return teil

    def _lage_merken(self):
        """Lagen merken, solange eine Etappe zum Parkpunkt läuft (für _steht_still)."""
        with self._schloss:
            etappe = self._etappe
        if etappe is None:
            self._lagen.clear()
            return
        jetzt = self._roboterlage(etappe.get('rahmen', 'map'))
        if jetzt is not None:
            self._lagen.append((time.monotonic(), *jetzt))

    def _steht_still(self, dauer_s: float = None) -> bool:
        """Hat sich Amadeus in den letzten dauer_s Sekunden nicht bewegt (Lagen aus
        _lage_merken, lückenlos über die ganze Dauer)?"""
        dauer_s = FEST_S if dauer_s is None else dauer_s
        jetzt = time.monotonic()
        lagen = [lg for lg in list(self._lagen) if jetzt - lg[0] <= dauer_s + LAGE_TAKT_S]
        if len(lagen) < 2 or jetzt - lagen[0][0] < dauer_s:
            return False
        x0, y0, g0 = lagen[-1][1:]
        for _t, x, y, g in lagen:
            dg = abs((g - g0 + math.pi) % (2 * math.pi) - math.pi)
            if math.hypot(x - x0, y - y0) > RUHE_WEG_M or dg > RUHE_GIER_RAD:
                return False
        return True

    def _erledigt(self, etappe, lage_jetzt) -> bool:
        """Ist die Etappe zum Parkpunkt beendet? Wie die Zielprüfung des Reglers;
        steht Amadeus still (Drehung steckt fest), auch mit Restwinkel bis
        einparken.GIER_OHNE_DREHEN_RAD. Eine Etappe ohne Parkpunkt (nach dem Parken bis
        zum Ziel) ist nie beendet."""
        if etappe.get('durchfahrt_ende') or etappe.get('gerade_ende'):
            # Ende des angelernten Wegs oder der geraden Strecke durch die Tür (Paket
            # Annäherung): nur die Lage zählt (er kommt in Fahrt an)
            return einparken.ist_geparkt(lage_jetzt, etappe['ende'], etappe['gier_achse'],
                                         self.toleranz_xy, math.pi)
        if etappe.get('park') is None:
            return False
        if einparken.ist_geparkt(lage_jetzt, etappe['ende'], etappe['gier_achse'],
                                 self.toleranz_xy, self.toleranz_gier):
            return True
        # Lage wie die Zielprüfung (mit Rand), Winkel bis GIER_OHNE_DREHEN_RAD (der Rand
        # 0,05 ist darin enthalten)
        return (einparken.ist_geparkt(lage_jetzt, etappe['ende'], etappe['gier_achse'],
                                      self.toleranz_xy, einparken.GIER_OHNE_DREHEN_RAD - 0.05)
                and self._steht_still())

    def _etappe_setzen(self, etappe):
        with self._schloss:
            self._etappe = etappe
            self._nachsehen = None

    def _nachsehen_merken(self, befund, lage_jetzt):
        """Paket Annäherung: Weg des Planers. Ging das Einparken vor einer Tür nur von hier
        aus nicht, unterwegs wieder nachsehen (_nachsehen_faellig)."""
        tuer = einparken.spaeter_einparken(befund) if self.annaeherung else None
        with self._schloss:
            self._nachsehen = None if tuer is None else (tuer, tuple(lage_jetzt[:2]))

    def _nachsehen_faellig(self, rahmen) -> bool:
        """Ist er weit genug gefahren, um neu zu prüfen, ob er vor der Tür einparken kann?"""
        with self._schloss:
            stand = self._nachsehen
        if stand is None:
            return False
        lage_jetzt = self._roboterlage(rahmen)
        if lage_jetzt is None or not einparken.nachsehen(*stand, tuple(lage_jetzt[:2])):
            return False
        with self._schloss:
            # erst nach dem nächsten Stück Weg wieder, auch wenn der Plan scheitert
            self._nachsehen = (stand[0], tuple(lage_jetzt[:2]))
        self._zaehlen('nachgesehen')
        return True

    def _warten(self, grund, befund=()):
        """Paket Annäherung: vor einer engen Tür kein Weg (None, Befund). Die Etappe bleibt,
        damit er danach dort weitermacht, wo er war."""
        self.get_logger().warn(f'Einparken: wartet, kein Weg ({grund}'
                               + (f'; {befund_text(befund)}' if befund else '') + ').',
                               throttle_duration_sec=5.0)
        return None, {'ergebnis': 'wartet', 'grund': grund, 'engstellen': list(befund)}

    def _ab_hier(self, karte, kosten, weg, rahmen, ziel, auftrag):
        """Paket Annäherung: Steht Amadeus schon zur Tür gedreht in einer engen Tür oder dicht
        davor und misst der Laser den Durchgang so, dass er gerade hindurch passt: die Tür
        als geparkt (einparken.ab_hier), sonst None."""
        ende = time.monotonic() + AB_HIER_FRIST_S
        while True:
            jetzt = self._roboterlage(rahmen)
            if jetzt is not None:
                park = einparken.ab_hier(karte, kosten, weg, jetzt, ziel)
                if park is None:
                    return None
                # gemessen auch hinter der Mitte: Hier belegt erst der Laser, dass er in ihr steht
                if (self._gerade_linie(park, jetzt, hinaus=False)[1] == 'laser'
                        and einparken.in_der_luecke(jetzt, park, park['luecke'])):
                    self._zaehlen('ab_hier')
                    return park
            if time.monotonic() >= ende or auftrag.is_cancel_requested:
                return None
            time.sleep(LINIE_TAKT_S)

    def _einparken(self, weg_planer, anfrage, start_vorgabe, auftrag):
        """(Weg der nächsten Etappe oder None, Befund für den Stand)."""
        rahmen, stempel = weg_planer.header.frame_id, weg_planer.header.stamp
        weg = [(q.pose.position.x, q.pose.position.y) for q in weg_planer.poses]
        karte, kosten, grund = self._gitter(rahmen)
        lage_jetzt = self._roboterlage(rahmen) if grund is None else None
        if grund is None and lage_jetzt is None:
            grund = GRUND_OHNE_LAGE
        if grund is not None and self.annaeherung:
            return self._warten(grund)          # ob eine enge Tür kommt, ist unbekannt
        if grund is not None:
            self._etappe_setzen(None)
            self.get_logger().warn(f'Einparken: Weg des Planers ({grund}).',
                                   throttle_duration_sec=10.0)
            return None, {'ergebnis': 'planer', 'grund': grund}
        with self._schloss:
            vorige = self._etappe
        geparkt = None
        if gleiches_ziel(vorige, anfrage.goal):
            if self._erledigt(vorige, lage_jetzt):
                geparkt = vorige['park']
            elif vorige['park'] is not None and einparken.ist_geparkt(
                    lage_jetzt, vorige['ende'], vorige['gier_achse'], self.toleranz_xy,
                    math.pi):
                # am Parkpunkt, aber noch nicht zur Tür gedreht (neu geplant, während
                # er drehte): dieselbe Etappe ab hier, der Regler dreht fertig
                return self._noch_drehen(vorige, weg[0], rahmen, stempel)
            elif hindurch_noch(vorige, lage_jetzt):
                # neu geplant, während er gerade durch die Tür fährt (etwa weil der
                # Planer den Weg in der Tür für ungültig hielt): von hier gerade weiter,
                # nicht zurück zum Parkpunkt
                geparkt = vorige['hindurch_von']
        ziel = (anfrage.goal.pose.position.x, anfrage.goal.pose.position.y)
        # schon unterwegs zum Parkpunkt der vorigen Etappe: dort bleibt er
        unterwegs = (vorige['park']['mitte']
                     if geparkt is None and gleiches_ziel(vorige, anfrage.goal)
                     and vorige['park'] is not None else None)
        ausschliessen: List[Punkt] = []
        gier_fest = None            # tatsächliche Ankunft aus dem vorigen Durchlauf
        halte = self._haltepunkte_holen()
        angelernt = self._durchfahrten_holen()
        gerade_ende = False         # Paket Annäherung: Etappe gerade durch die Tür
        nah = einparken.NAH_MELDEN if self.annaeherung else einparken.NAH_FEST
        while True:
            try:
                teile, befund, park = einparken.einparken_plan(
                    karte, kosten, weg, weg[0], ziel, geparkt, ausschliessen, unterwegs,
                    gier_fest, haltepunkte=halte, durchfahrten=angelernt, form=self.drehform,
                    nah=nah)
                # Paket Annäherung: nur die gerade Strecke durch die Tür, an der er
                # geparkt hat, als eigene Etappe (Regler „Gerade“); danach plant der
                # Planer weiter. Liegt diese Tür nicht mehr auf dem Weg (erstes Teil
                # kein 'gerade'), gilt die Etappe der Regel wie ohne den Schalter.
                with self._schloss:
                    self._befund = befund
                gerade_ende = bool(self.annaeherung and geparkt is not None and teile
                                   and teile[0][0] == 'gerade')
                if gerade_ende:
                    teile, park = teile[:1], None
                # Paket Annäherung: enge Tür, an der er jetzt nicht einparken kann
                sperre = None if gerade_ende else einparken.sperre(befund)
                if sperre is not None and sperre['sperre'] == einparken.SPERRE_NAH:
                    # er steht selbst zu nah: von hier gerade hindurch, sonst zu einem
                    # Parkpunkt weiter weg; im Rahmen kann er nicht wenden (dann wie bisher)
                    geparkt = self._ab_hier(karte, kosten, weg, rahmen, ziel, auftrag)
                    nah = (einparken.NAH_FEST if geparkt is not None or sperre['im_rahmen']
                           else einparken.NAH_FREI)
                    continue
                if sperre is not None:
                    return self._warten(GRUND_ENGE_TUER, befund)
            except Exception as fehler:  # noqa: BLE001 - im Zweifel der Weg des Planers
                self._etappe_setzen(None)
                self.get_logger().error(
                    f'Einparken: Weg des Planers ({GRUND_REGEL}: {fehler!r}).')
                return None, {'ergebnis': 'planer', 'grund': GRUND_REGEL}
            if teile is None:
                self._etappe_setzen(None)
                self._nachsehen_merken(befund, lage_jetzt)
                self.get_logger().info(f'Einparken: Weg des Planers ({befund_text(befund)}).')
                return None, {'ergebnis': 'planer', 'grund': GRUND_KEINE, 'engstellen': befund}
            punkte = self._zusammensetzen(teile, weg[0], anfrage, start_vorgabe, auftrag,
                                          rahmen, stempel)
            if punkte is None and self.annaeherung and park is not None:
                return self._warten(GRUND_TEILPLAN, befund)
            if punkte is None:
                self._etappe_setzen(None)
                self.get_logger().warn(f'Einparken: Weg des Planers ({GRUND_TEILPLAN}).')
                return None, {'ergebnis': 'planer', 'grund': GRUND_TEILPLAN,
                              'engstellen': befund}
            if park is None:
                break
            richtung = einparken.ankunft(punkte, lage_jetzt[2])
            neu = tuerweg.neue_hindernisse(kosten, karte)
            # mit der tatsächlichen Ankunft nachprüfen: frei bis zum letzten Wegpunkt,
            # und frei, was er beim Drehen von dort zur Achse überstreicht
            gier_an = math.atan2(richtung[1], richtung[0])
            frei_voraus = einparken.ankunft_frei(karte, neu, park['park'], richtung,
                                                 self.toleranz_xy)
            if frei_voraus and einparken.drehung_frei(
                    karte, neu, park['park'], gier_an,
                    einparken.gier_der_achse(park['achse']), self.drehform):
                ende = einparken.zielpunkt(park['park'], richtung, self.toleranz_xy)
                punkte += tuerweg.gerade(park['park'], ende)[1:]
                break
            if frei_voraus and gier_fest is None:
                # die Schätzung der Ankunft traf nicht: einmal mit der tatsächlichen
                # Richtung neu suchen (ein anderer Parkpunkt derselben Tür)
                gier_fest = gier_an
                continue
            gier_fest = None
            if (self.annaeherung and park['breite'] < einparken.NUR_GERADE_M
                    and einparken.ankunft_ohne_neues_frei(karte, neu, park, richtung,
                                                          self.toleranz_xy, self.drehform)):
                # Wände, die nur wegen der Ortung neu aussehen, sind kein Grund zu warten
                weit = self._neues(kosten, karte)
                if not (einparken.ankunft_frei(karte, weit, park['park'], richtung,
                                               self.toleranz_xy)
                        and einparken.drehung_frei(
                            karte, weit, park['park'], gier_an,
                            einparken.gier_der_achse(park['achse']), self.drehform)):
                    return self._warten(GRUND_ENGE_TUER, befund)
                ende = einparken.zielpunkt(park['park'], richtung, self.toleranz_xy)
                punkte += tuerweg.gerade(park['park'], ende)[1:]
                break
            ausschliessen.append(park['mitte'])
            if len(ausschliessen) >= AUSSCHLUSS_MAX:
                self._etappe_setzen(None)
                self._nachsehen_merken(befund, lage_jetzt)
                self.get_logger().warn(f'Einparken: Weg des Planers ({GRUND_ANKUNFT}).')
                return None, {'ergebnis': 'planer', 'grund': GRUND_ANKUNFT,
                              'engstellen': befund}
        linie = {}
        if gerade_ende and 'mitte_karte' in geparkt:
            # Paket Annäherung: auf der Mittellinie des Durchgangs (Laser, sonst die zuletzt
            # gemessene, sonst Karte); steht er daneben, zuerst auf sie (linie_ecken)
            self._klemme_uebernehmen(geparkt, lage_jetzt)
            versatz, quelle = self._gerade_linie(geparkt, lage_jetzt)
            if self._linie_sperre(karte, kosten, geparkt, lage_jetzt, versatz,
                                  quelle) == 'neues':
                # steht etwas in der Tür oder davor, wartet er, statt darauf zuzufahren
                return self._warten(GRUND_ENGE_TUER, befund)
            punkte = einparken.punkte_der_ecken(self._gerade_ecken(geparkt, lage_jetzt,
                                                                   versatz))
            linie = {'versatz': versatz, 'linie': quelle}
            self._zaehlen(f'linie_{quelle}')
        if park is None and not gerade_ende and not tuerweg.umweg_zulaessig(weg, punkte):
            self._etappe_setzen(None)
            self.get_logger().warn(f'Einparken: Weg des Planers ({GRUND_UMWEG}).')
            return None, {'ergebnis': 'planer', 'grund': GRUND_UMWEG, 'engstellen': befund}
        pfad = Path()
        pfad.header.frame_id, pfad.header.stamp = rahmen, stempel
        for xy, gier in zip(punkte, gier_entlang(punkte)):
            pfad.poses.append(lage(xy, rahmen, stempel, gier))
        if park is not None:
            gier_achse = einparken.gier_der_achse(park['achse'])
            pfad.poses[-1] = lage(punkte[-1], rahmen, stempel, gier_achse)
            self._etappe_setzen({'ziel': ziel, 'park': park, 'ende': punkte[-1],
                                 'gier_achse': gier_achse, 'punkte': len(punkte),
                                 'rahmen': rahmen, 'hindurch_von': geparkt})
            self._zaehlen('etappen_parkpunkt')
            if park.get('haltepunkt'):
                self._zaehlen('etappen_haltepunkt')
        elif gerade_ende:
            # Paket Annäherung: gerade durch die Tür bis hinter sie, Blick entlang der
            # Achse; das Ende zählt nur nach der Lage (_erledigt), danach der Planer
            gier_achse = einparken.gier_der_achse(geparkt['achse'])
            pfad.poses[-1] = lage(punkte[-1], rahmen, stempel, gier_achse)
            self._etappe_setzen({'ziel': ziel, 'park': None, 'ende': punkte[-1],
                                 'gier_achse': gier_achse, 'punkte': len(punkte),
                                 'rahmen': rahmen, 'hindurch_von': geparkt,
                                 'gerade_ende': True, **linie})
            self._zaehlen('etappen_gerade')
        else:
            pfad.poses[-1].pose.orientation = anfrage.goal.pose.orientation
            # nach dem Parken bis zum Ziel: gemerkt wird nur die Tür, durch die er fährt
            self._etappe_setzen(None if geparkt is None else {
                'ziel': ziel, 'park': None, 'ende': punkte[-1], 'gier_achse': None,
                'punkte': len(punkte), 'rahmen': rahmen, 'hindurch_von': geparkt})
        if geparkt is not None:
            self._zaehlen('etappen_hindurch')
        was = ('gerade durch die Tür bis dahinter'
               + (f" auf der Linie ({linie['linie']}, Versatz "
                  f"{linie['versatz'] * 100:+.0f} cm"
                  + ('' if linie['linie'] in ('laser', 'geradeaus') else
                     f"; Messung: {geparkt.get('messung', '')}") + ')'
                  if linie else '') if gerade_ende
               else 'bis zum Ziel' if park is None
               else f"bis zum Anfang der Durchfahrt {park['durchfahrt']}"
               if park.get('durchfahrt')
               else f"bis zum Haltepunkt {park['haltepunkt']}"
               + (', mit Einfahrt' if park.get('einfahrt') is not None else '')
               if park.get('haltepunkt') else 'bis zum Parkpunkt')
        self.get_logger().info(
            f'Einparken: Etappe {was}{", zuerst gerade hindurch" if geparkt else ""}, '
            f'{len(punkte)} Wegpunkte ({befund_text(befund)}).')
        return pfad, {'ergebnis': 'einparken', 'engstellen': befund,
                      'park': einparken.als_liste(park), 'hindurch': geparkt is not None}

    def _noch_drehen(self, vorige, jetzt: Punkt, rahmen, stempel):
        """Weg vom Roboter zum letzten Wegpunkt der Etappe, Blick zur Tür."""
        punkte = tuerweg.gerade(jetzt, vorige['ende'])
        pfad = Path()
        pfad.header.frame_id, pfad.header.stamp = rahmen, stempel
        for xy in punkte:
            pfad.poses.append(lage(xy, rahmen, stempel, vorige['gier_achse']))
        self._etappe_setzen(dict(vorige, punkte=len(punkte)))
        self._zaehlen('etappen_parkpunkt')
        self.get_logger().info('Einparken: am Parkpunkt, zur Tür drehen.')
        return pfad, {'ergebnis': 'einparken', 'park': einparken.als_liste(vorige['park']),
                      'hindurch': False, 'drehen': True}

    def _pfad_gueltig(self, anfrage, antwort):
        """Dienst is_path_valid. Mit jeder Antwort sagt der Knoten auch, ob Amadeus hier
        zurücksetzen dürfte (_rueckzug_pruefen, nach der Messung für die Antwort)."""
        antwort = self._pfad_pruefen(anfrage, antwort)
        self._rueckzug_pruefen(anfrage.path.header.frame_id)
        return antwort

    def _pfad_pruefen(self, anfrage, antwort):
        """Die beendete Etappe zum Parkpunkt ist erledigt (ungültig); alles andere fragt
        den Planer. Ohne Antwort des Planers: ungültig (der Baum plant neu, wie wenn der
        Dienst fehlte)."""
        if self._wartet:
            # Paket Annäherung: vor einer engen Tür wartet er; der Baum wartet und fragt
            # dann wieder nach einem Weg
            antwort.is_valid = False
            return antwort
        if self._klemme_stufe() == 2:
            # Klemme: Der Weg ist nicht versperrt; warten hilft nicht, zurücksetzen schon.
            # Nur auf diese eine Frage (nach einem gescheiterten Plan ist der Weg leer)
            self._klemme_setzen(None)
            antwort.is_valid = True
            return antwort
        with self._schloss:
            etappe = self._etappe
        if ist_etappe(anfrage.path, etappe):
            lage_jetzt = self._roboterlage(anfrage.path.header.frame_id)
            if lage_jetzt is not None and self._erledigt(etappe, lage_jetzt):
                self._zaehlen('etappe_erledigt')
                antwort.is_valid = False
                return antwort
            if etappe.get('gerade_ende') and lage_jetzt is not None:
                # Paket Annäherung: die gerade Strecke prüft die Regel selbst (Kontur
                # gegen Karte und neue Hindernisse); der Planer rechnet in der engen Tür
                # mit einem Kreis und hielte sie für versperrt
                karte, kosten, grund = self._gitter(anfrage.path.header.frame_id)
                if grund is None:
                    durch = etappe['hindurch_von']
                    if self._klemmt(etappe, lage_jetzt, karte, kosten):
                        antwort.is_valid = False
                        return antwort
                    if 'versatz' in etappe and 'mitte_karte' in durch:
                        # Mittellinie: misst der Laser sie jetzt anders, neu setzen
                        versatz, quelle = self._gerade_linie(durch, lage_jetzt)
                        ab = (LINIE_NACHFUEHR_M if durch.get('tuer_linie') is None
                              else LINIE_NACHFUEHR_TUER_M)
                        if (quelle in ('laser', 'geradeaus')
                                and abs(versatz - etappe['versatz']) > ab):
                            self._zaehlen('linie_nachgefuehrt')
                            antwort.is_valid = False
                            return antwort
                        antwort.is_valid = self._linie_sperre(
                            karte, kosten, durch, lage_jetzt, etappe['versatz'],
                            quelle) is None
                    else:
                        antwort.is_valid = einparken.gerade_frei(
                            karte, tuerweg.neue_hindernisse(kosten, karte), lage_jetzt[:2],
                            tuple(etappe['ende'])) is None
                    return antwort
            if etappe.get('durchfahrt_ende') and lage_jetzt is not None:
                # der angelernte Weg: die Regel prüft ihn selbst (Kontur gegen Karte und
                # neue Hindernisse); der Planer rechnet in der engen Stelle mit einem
                # Kreis und hielte ihn für versperrt
                karte, kosten, grund = self._gitter(anfrage.path.header.frame_id)
                if grund is None:
                    grund_weg, fuehrung, _lage, _rest = self._durchfahrt_pruefen(
                        etappe['hindurch_von'], lage_jetzt, karte, kosten)
                    antwort.is_valid = grund_weg is None
                    if antwort.is_valid and fuehrung is not None:
                        # der Weg wurde mit einer anderen Berichtigung gesetzt: neu setzen
                        alt = etappe.get('um')
                        weit, dreh = ((math.inf, math.inf) if alt is None else
                                      laserbild.unterschied(alt, fuehrung['um'], lage_jetzt))
                        if weit > NACHFUEHR_M or dreh > NACHFUEHR_RAD:
                            self._zaehlen('nachgefuehrt')
                            antwort.is_valid = False
                    return antwort
        elif self._nachsehen_faellig(anfrage.path.header.frame_id):
            # Paket Annäherung: jetzt neu planen; vielleicht kann er vor der Tür einparken
            antwort.is_valid = False
            return antwort
        if not self._pruefer.wait_for_service(timeout_sec=PRUEF_FRIST_S):
            antwort.is_valid = False
            return antwort
        zukunft = self._pruefer.call_async(anfrage)
        if not warte_auf(zukunft, PRUEF_FRIST_S) or zukunft.result() is None:
            antwort.is_valid = False
            return antwort
        return zukunft.result()


def main(argv=None):
    rclpy.init(args=argv)
    knoten = TuerwegPlaner()
    ausfuehrer = MultiThreadedExecutor(num_threads=4)
    ausfuehrer.add_node(knoten)
    try:
        ausfuehrer.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        knoten.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
r"""Messung der Raumfahrt: warum Amadeus neu plant und sich dreht (K-6f).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Stufe K-6, Abschnitt 2.16). In K-6e drehte sich Amadeus mit dem Laser in der
Planung etwa 80 % der Zeit auf der Stelle und plante 12- bis 24-mal neu; die
Simulation zeigte das nicht. Dieses Werkzeug misst, statt zu raten.

Zwei Teile, beide ohne Publisher, ohne Dienst- und Action-Aufruf; sie können
Amadeus nicht bewegen:

``aufzeichnen``
    ist ein eigener, nur lesender ROS-Knoten ``raumfahrt_messung_aufzeichnung``
    (rclpy, rosbag2_py als Schreiber, SQLite, Profil „resilient“; kein
    ``ros2 bag``). Er abonniert nur THEMEN (seit K-6i auch die Fahrbefehle
    der Kette und den Zustand von base_hardware, seit Auswertung 7 die
    Raddrehung roh und den Kreisel roh, „best effort“; keine
    Action-Themen), sendet nichts und endet selbst, wenn die Höchstdauer um
    ist oder der beobachtete Start (``--solange-pid``) nicht mehr läuft.
    Seit K-6v holt er die Nachrichten im Takt ab (ohne Executor, niedrige
    Priorität) und legt sie mit der Zeit ihres Senders ab: Er braucht rund
    ein Fünftel der Rechenzeit, und sein Rückstand verfälscht keine Zeiten.
    Danach eine Zusammenfassung ``<ausgabe>-aufzeichnung.json``.
    Die Aufzeichnung enthält Karte, Kostenkarte, Scans und Lage: Sie bleibt am
    Jetson (wie jede ROS-Aufzeichnung, AGENTS.md Regel 5) und gehört nie ins
    Repository, in den Chat oder in einen Bericht.

``auswerten``
    liest die fertige Aufzeichnung (nie während der Aufnahme: SQLite-Sperre,
    tools/kartierung/README.md) und gibt **nur Zahlen** aus: Fahrten, Drehen,
    neue Wege und warum der alte ungültig wurde, Sprünge der Lokalisierung,
    wie gut der Laser zur Karte passt (im Stand, beim Drehen, beim Fahren),
    den Zeitversatz zwischen Laser und Lage, die Drehskala der Odometrie,
    die Befehlskette (Auswertung 3, K-6i: was der Regler befiehlt, was davon
    an den Rädern ankommt und welches Glied zuerst in die falsche Richtung
    dreht), Warnungen. Seit Auswertung 4 (nach K-6j) außerdem: Abstand der
    Laserpunkte zur gepolsterten Kontur (wie Amadeus an einer Engstelle
    stand), die Wandtrefferquote über die Zeit (ab wann der Laser nicht mehr
    zur Karte passt), Bewegung ohne Befehl zwischen den Fahrten, die Zeilen
    des Wächters und zu jedem „kein Weg“ des Planers, ob die Kostenkarte
    wirklich zu war. Seit Auswertung 5 (nach K-6k, Paket Wiederfinden):
    die laufende Lageprüfung (``pose_check``) offline wie der Lokalisierer
    nachgerechnet, mit der Halteregel des Wächters (Zustände je Fahrt und
    Pause, Fehlalarme in Fahrten ohne Anlass), die Regel „Bewegung ohne
    Befehl“ des Pakets aus ``/odom`` und ``/cmd_vel_nav`` (auch während der
    Fahrten) und die Zeit von einer solchen Bewegung bis „widerlegt“; dazu
    die aufgezeichnete Lageprüfung des Lokalisierers, wenn sie lief
    (``wiederfinden`` ab ``beobachten``). Seit Auswertung 6 (Paket
    Freikommen, Teil A „was wäre gewesen“): je Halt in einer Fahrt (Stillstand
    ab 1 s) der Rückweg nach der Spurregel des Fahrtors
    (``freikommen_spur``) mit Grund, der Anlass wie der Knoten
    ``freikommen`` ihn aus Regler und Fahrtor liest, die Laserpunkte im
    Haltebereich und im Rand um die Kontur und die Vorschau des
    Haltebereichs (``freikommen_befund``); dazu, ob eine Rückfahrt
    zugelassen worden wäre und wie lang. Gerechnet ohne Stetigkeitskennung
    und ohne Lage (die Aufzeichnung kennt sie nicht): eine obere Schranke.
    Seit Auswertung 6 Teil B (Folgepaket „Spur rückwärts“, P-G1): je Halt
    auch die gebogene Spur (``freikommen_weg``) – erlaubter Rückweg oder
    Grund der Ablehnung –, wie Amadeus die letzten 0,4 m Gehäuseweg vor dem
    Halt fuhr (Drehen, Bogen, Pendeln, Stückwechsel) und ob die gewollte
    Drehung nach dem erlaubten Rückweg frei wäre (sonst „nicht bestimmbar“).
    Seit Auswertung 7 (P-G3, P-G7): Gierdrift im Stand ab 40 s ohne
    Fahrbefehl mit einem Vorschlag für SPUR_ALTER_S, Drehung laut Rädern
    gegen laut Kreisel beim Drehen auf der Stelle, Rauschen von Gier und
    Radgeschwindigkeiten, eigene Laserpunkte im Umriss im Stand; fehlt ein
    Thema, sagt der Teil es.
    Seit Auswertung 6 Teil C (Stand 8, nach K-6l, KONZEPT 10.20 a): je Zeile
    „Controller patience exceeded“, je Scheitern von FollowPath und je Frage
    des Baums (RaumfahrtMitWarten scheitert, dann riefe der Baum mit
    Freikommen den Knoten) die Zeitreihe von Regler und Fahrtor in den 4 s
    davor, die Bewegung und der Anlass, den ``freikommen_befund.anlass`` mit
    dem Befehlsverlauf des Knotens zum Ereignis, 0,2 / 0,5 / 1,0 s danach und
    zum Takt des Knotens nach der Frage liefert; daneben, was Teil A am
    selben Halt rechnete, und die gerade Spurregel. Zählung über alle
    Ereignisse. Seit Stand 8 setzt die Nachrechnung der Lageprüfung
    (Auswertung 5) im Stand nicht mehr aus, wenn die jüngste AMCL-Pose vor der
    Aufzeichnung kam: Die Odometrie zu ihrem Stempel, die der Lokalisierer
    beim Empfang aufgelöst hat, folgt dann aus map->odom (Regel unverändert).
    Seit Stand 9 (nach K-6n, KONZEPT 10.23): Teil A nennt je Halt den neuen
    Auslöser „Kollisionsmonitor hält vorn, Nav2 will fahren“ (mehr als 3
    Punkte im Haltebereich, letzter Reglerbefehl ungleich null und höchstens
    1 s alt) und zählt ihn in der Kopfzeile. Teil D (Weg B, KONZEPT 10.23):
    je Halt, was der Kollisionsmonitor mit „approach“ statt des
    Haltebereichs durchgelassen hätte (Nav2-Befehl, links/rechts drehen,
    gerade zurück, vorwärts), nachgerechnet wie nav2_collision_monitor
    1.1.20 mit der gepolsterten Kontur; am Roboter wirkt weiter StopVorne.
    Keine Koordinaten, keine Bilder; Richtungen nur relativ zu Amadeus.

Aufrufe (am Jetson, Humble; hier in der Cloud unter Jazzy getestet)::

    python3 tools/kartierung/raumfahrt_messung.py aufzeichnen \\
        --ausgabe DIR/aufzeichnung --hoechstens 3000 --solange-pid PID
    python3 tools/kartierung/raumfahrt_messung.py auswerten DIR/aufzeichnung

Was ein ungültiger Weg ist, folgt Nav2 Humble (planner_server isPathValid):
Ab der Wegstelle, die Amadeus am nächsten liegt, darf keine Zelle der
globalen Kostenkarte „tödlich“ (254, im Bild 100) oder „in der Kontur“
(253, im Bild 99) sein. Jede solche Prüfung, die scheitert, löst im Baum der
Raumfahrt (navigate_to_pose_raumfahrt.xml) eine neue Planung aus.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import signal
import sys
import time
from types import SimpleNamespace

import numpy as np

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
# Reine Bausteine aus diesem Stand (pose_check, localization_contract,
# relocalization_policy, global_scan_matcher), wie raumfahrt_pruefen.py: Die
# Auswertung rechnet die Regel, die dieser Stand am Roboter rechnet, auch wenn
# das installierte Paket älter ist. Woher sie kam, steht im Bericht.
_BAUSTEINE = REPO / 'src' / 'robot_navigation'
if str(_BAUSTEINE) not in sys.path:
    sys.path.insert(0, str(_BAUSTEINE))

# Diese Zeile steht wörtlich im Kopf des Berichts (grep findet sie im Quelltext).
STAND_DER_AUSWERTUNG = 'Stand der Auswertung raumfahrt_messung 11'
WERKZEUG = STAND_DER_AUSWERTUNG[len('Stand der Auswertung '):]

# --- feste Größen (aus den Profilen der Raumfahrt) -------------------------

# Ohne Action-Themen (…/_action/status): Ein Abonnent dort wäre für
# raumfahrt_pruefen.py ein fremder Kunde von /navigate_to_pose (mit Antrieb
# NICHT BEREIT). Seit K-6i mit der Fahrbefehlskette und dem Zustand von
# base_hardware: Als Empfänger von /cmd_vel* zählt dieser Knoten in
# raumfahrt_pruefen.py und raumauftrag.py als mitlesend (BEOBACHTER), nicht
# als zweiter Empfänger. Alle neuen Abos „best effort“: Sie können einen
# Sender nie bremsen.
KETTE = ('/cmd_vel_nav_raw', '/cmd_vel_nav', '/cmd_vel_smoothed', '/cmd_vel')
KETTE_NAMEN = {'/cmd_vel_nav_raw': 'Regler', '/cmd_vel_nav': 'Fahrtor',
               '/cmd_vel_smoothed': 'Glätter', '/cmd_vel': 'Kollisionsmonitor'}
BASIS_ZUSTAND = '/base_hardware/state_json'
# Laufende Lageprüfung des global_scan_localizer (Paket Wiederfinden): Nur mit
# wiederfinden ab beobachten gibt es einen Sender, und erst nach der eigenen
# Annahme des Lokalisierers. Das Urteil enthält Lagen auf der Karte; die
# Auswertung liest daraus nur Urteil, Weg, Grund, Rechenzeit und Stempel.
LAGEPRUEFUNG = '/localization/pose_check_json'
NUR_MIT_WIEDERFINDEN = (LAGEPRUEFUNG,)
# Seit Auswertung 7 (Folgepaket „Spur rückwärts“, P-G1/P-G3): Drehung laut
# Rädern (Encoder, twist.angular.z; base_hardware mit Antrieb, sonst der
# motorlose Encoderleser, je auf diesem Namen, raumfahrt_basis.launch.py)
# und Kreisel roh (Gyro z, hwt601_shadow.yaml imu_output). Beide „best
# effort“ und flüchtig: Sie können ihren Sender nie bremsen.
RAD_ODOM = '/fusion/hwt601/wheel_odom_raw'
KREISEL_ROH = '/shadow/hwt601/imu/yaw_rate'
TYPEN = {
    '/tf': 'tf2_msgs/msg/TFMessage', '/tf_static': 'tf2_msgs/msg/TFMessage',
    '/map': 'nav_msgs/msg/OccupancyGrid', '/global_costmap/costmap': 'nav_msgs/msg/OccupancyGrid',
    '/plan': 'nav_msgs/msg/Path', '/behavior_tree_log': 'nav2_msgs/msg/BehaviorTreeLog',
    '/scan_normiert': 'sensor_msgs/msg/LaserScan', '/odom': 'nav_msgs/msg/Odometry',
    '/amcl_pose': 'geometry_msgs/msg/PoseWithCovarianceStamped',
    '/lookahead_point': 'geometry_msgs/msg/PointStamped', '/rosout': 'rcl_interfaces/msg/Log',
    **{thema: 'geometry_msgs/msg/Twist' for thema in KETTE},
    BASIS_ZUSTAND: 'std_msgs/msg/String', LAGEPRUEFUNG: 'std_msgs/msg/String',
    RAD_ODOM: 'nav_msgs/msg/Odometry', KREISEL_ROH: 'sensor_msgs/msg/Imu'}
THEMEN = tuple(TYPEN)
# Ohne Fahrt sendet niemand auf diesen Themen (Zwischenstand „Nach 10 s“).
ERST_BEI_FAHRT = ('/plan', '/behavior_tree_log', '/lookahead_point', '/cmd_vel_nav_raw',
                  '/cmd_vel')
# (verlässlich, dauerhaft, Tiefe); dauerhaft für Themen, die selten kommen
QOS = {'/tf': (True, False, 200), '/tf_static': (True, True, 100), '/map': (True, True, 1),
       '/global_costmap/costmap': (True, True, 2), '/plan': (True, False, 10),
       '/behavior_tree_log': (True, False, 100), '/scan_normiert': (False, False, 20),
       '/odom': (False, False, 50), '/amcl_pose': (True, True, 10),
       '/lookahead_point': (False, False, 20), '/rosout': (True, False, 1000),
       **{thema: (False, False, 50) for thema in KETTE}, BASIS_ZUSTAND: (False, False, 200),
       # „best effort“, flüchtig: passt zu jedem Sender (der Lokalisierer sendet
       # verlässlich und dauerhaft) und kann ihn nie bremsen; 2 Hz
       LAGEPRUEFUNG: (False, False, 20),
       # Räder mit etwa 50 Hz, Kreisel mit 100 Hz (poll_rate_hz)
       RAD_ODOM: (False, False, 50), KREISEL_ROH: (False, False, 200)}
KNOTEN_NAME = 'raumfahrt_messung_aufzeichnung'   # raumfahrt_pruefen.BEOBACHTER
# Der Aufzeichner soll die Fahrt nicht stören (K-6v: Last 9 bis 16 auf sechs
# Kernen): niedrige Priorität, und der Schreiber legt aus einem eigenen Faden
# ab, statt jede Nachricht einzeln auf die Platte zu bringen.
AUFZEICHNER_NICE = 10
AUFZEICHNER_PUFFER_B = 32 * 1024 * 1024
ABHOLEN_S = 0.02           # Takt des Abholens; die Tiefen in QOS reichen für über 1 s
KARTE = 'map'
BASIS = 'base_link'
KONTUR_M = 0.28            # global_costmap robot_radius (nav2_params_real.yaml)
VORAUS_M = 0.4             # RPP lookahead_dist
DREH_SCHWELLE_RAD = 0.35   # RPP rotate_to_heading_min_angle
LASER_REICHWEITE_M = 2.5   # lidar_layer obstacle_max_range (nav2_raumfahrt.yaml)
KOSTEN_SPERRE = (99, 100)  # OccupancyGrid-Bild der Kostenkarte: 253 -> 99, 254 -> 100
KOSTEN_TOEDLICH = 100
KARTE_BELEGT = 65          # /map: belegt ab diesem Wert (map_server trinary: 100)
WAND_NAH_M = 0.06          # Lasermarke gilt als „an der Karte“ (zwei Zellen à 3 cm)
NEU_AB_M = 0.10            # Laserpunkt gilt als neu, wenn die Karte weiter weg ist
WAND_TREFFER_BIS_M = 0.15  # für die Passung: nur Punkte, die eine bekannte Wand treffen
AM_ROBOTER_M = 0.45        # Marke „am Roboter“ (Kontur 0,28 m, Ecken 0,39 m)
NAH_M = 1.0
BILD_HOECHSTENS_S = 1.5    # Kostenkartenbild höchstens so weit vom Ereignis
BESTAND_FENSTER_S = 2.0    # Scans vor dem Ereignis für „dauerhaft/flüchtig“
BESTAND_RADIUS_M = 0.05
VERSATZ_S = tuple(round(-0.30 + 0.02 * i, 2) for i in range(31))
STEHEN_V, STEHEN_W = 0.005, 0.01
DREHEN_W, DREHEN_V = 0.05, 0.02
SPRUNG_M, SPRUNG_RAD = 0.02, math.radians(1.0)
TF_SPIEL_S = 0.2           # so weit darf eine Lage über die letzte TF hinaus gelten
VERSATZ_DEUTLICH_M = 0.003  # Zeitversatz gilt als deutlich ab 3 mm und 15 % besserer Passung
VERSATZ_DREHEN_W = 0.1     # für den Zeitversatz nur Scans bei deutlichem Drehen (rad/s)


# --- kleine Rechenhilfen ----------------------------------------------------

def gier_aus(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def winkel_norm(a):
    return (np.asarray(a) + math.pi) % (2.0 * math.pi) - math.pi


def zeit_s(stamp) -> float:
    return stamp.sec + stamp.nanosec * 1e-9


def komma(wert, stellen: int = 2) -> str:
    if wert is None or (isinstance(wert, float) and not math.isfinite(wert)):
        return '–'
    return f'{wert:.{stellen}f}'.replace('.', ',')


def prozent(teil, ganz) -> str:
    return '–' if not ganz else f'{100.0 * teil / ganz:.0f} %'


def ohne_zahlen(text: str) -> str:
    """Logtext ohne Zahlen (Koordinaten!) und ohne Heimatpfad."""
    text = text.replace(os.path.expanduser('~'), '~')
    text = re.sub(r'-?\d+(?:[.,]\d+)?(?:e-?\d+)?', '#', text)
    return re.sub(r'\s+', ' ', text).strip()[:140]


# --- TF in der Ebene ----------------------------------------------------------

class TfBaum:
    """Rahmenbaum nur in der Ebene (x, y, Gier), wie tf2 nach Zeitstempel.

    Dynamische Kanten werden linear zwischen ihren Zeitstempeln
    interpoliert (Gier über den kürzeren Weg). Außerhalb ihrer Zeitspanne
    gilt eine Kante höchstens TF_SPIEL_S weit (sonst nan) – AMCL stempelt
    map->odom mit transform_tolerance in die Zukunft, das ist abgedeckt.
    """

    def __init__(self):
        self.eltern = {}
        self.statisch = {}
        self._roh = {}
        self.dynamisch = {}

    def statisch_setzen(self, eltern: str, kind: str, x, y, gier):
        self.eltern[kind] = eltern
        self.statisch[kind] = (float(x), float(y), float(gier))

    def dynamisch_dazu(self, eltern: str, kind: str, t, x, y, gier):
        self.eltern.setdefault(kind, eltern)
        self._roh.setdefault(kind, []).append((float(t), float(x), float(y), float(gier)))

    def fertig(self):
        for kind, reihe in self._roh.items():
            reihe.sort()
            a = np.array(reihe, dtype=float)
            # doppelte Zeitstempel: der letzte gilt
            _, idx = np.unique(a[:, 0][::-1], return_index=True)
            a = a[::-1][idx]
            self.dynamisch[kind] = tuple(np.ascontiguousarray(c) for c in
                                         (a[:, 0], a[:, 1], a[:, 2], np.unwrap(a[:, 3])))
        self._roh = {}
        return self

    def _kante(self, kind: str, zeiten: np.ndarray):
        if kind in self.statisch:
            x, y, g = self.statisch[kind]
            n = len(zeiten)
            return np.full(n, x), np.full(n, y), np.full(n, g)
        t, x, y, g = self.dynamisch[kind]
        xs = np.interp(zeiten, t, x)
        ys = np.interp(zeiten, t, y)
        gs = np.interp(zeiten, t, g)
        aus = (zeiten < t[0] - TF_SPIEL_S) | (zeiten > t[-1] + TF_SPIEL_S)
        xs[aus] = np.nan
        return xs, ys, gs

    def kette(self, ziel: str, quelle: str):
        kette, f = [], quelle
        for _ in range(32):
            if f == ziel:
                return kette
            if f not in self.eltern:
                return None
            kette.append(f)
            f = self.eltern[f]
        return None

    def lage(self, ziel: str, quelle: str, zeiten) -> np.ndarray:
        """(n, 3) Lage von ``quelle`` in ``ziel`` zu den Zeiten; nan, wo unbekannt."""
        zeiten = np.atleast_1d(np.asarray(zeiten, dtype=float))
        n = len(zeiten)
        kette = self.kette(ziel, quelle)
        if kette is None:
            return np.full((n, 3), np.nan)
        x, y, g = np.zeros(n), np.zeros(n), np.zeros(n)
        for kind in kette:            # von der Quelle aufwärts: T_ziel = T_e * T
            ex, ey, eg = self._kante(kind, zeiten)
            c, s = np.cos(eg), np.sin(eg)
            x, y, g = ex + c * x - s * y, ey + s * x + c * y, eg + g
        return np.stack([x, y, winkel_norm(g)], axis=1)


# --- Karten ------------------------------------------------------------------

class Gitter:
    """OccupancyGrid als Feld (ohne Drehung des Ursprungs, wie Nav2).

    ``gier``: Gier des Kartenursprungs, nur für die Nachrechnung der
    Lageprüfung (MapScorer rechnet wie der Lokalisierer mit ihr); alle
    übrigen Auswertungen lassen sie weg wie Nav2.
    """

    def __init__(self, breite, hoehe, aufloesung, ox, oy, daten, gier=0.0):
        self.breite, self.hoehe = int(breite), int(hoehe)
        self.aufloesung = float(aufloesung)
        self.ox, self.oy = float(ox), float(oy)
        self.gier = float(gier)
        self.feld = np.asarray(daten, dtype=np.int16).reshape(self.hoehe, self.breite)

    @classmethod
    def aus_nachricht(cls, m):
        o = m.info.origin.position
        return cls(m.info.width, m.info.height, m.info.resolution, o.x, o.y, m.data,
                   gier=gier_aus(m.info.origin.orientation))

    def zellen(self, xy):
        xy = np.atleast_2d(np.asarray(xy, dtype=float))
        mx = np.floor((xy[:, 0] - self.ox) / self.aufloesung).astype(int)
        my = np.floor((xy[:, 1] - self.oy) / self.aufloesung).astype(int)
        drin = (mx >= 0) & (my >= 0) & (mx < self.breite) & (my < self.hoehe)
        return mx, my, drin

    def wert(self, xy, ausserhalb=-1):
        mx, my, drin = self.zellen(xy)
        aus = np.full(len(mx), ausserhalb, dtype=np.int16)
        aus[drin] = self.feld[my[drin], mx[drin]]
        return aus

    def mitte(self, mx, my):
        return np.stack([self.ox + (np.asarray(mx) + 0.5) * self.aufloesung,
                         self.oy + (np.asarray(my) + 0.5) * self.aufloesung], axis=1)


def abstandsfeld(belegt: np.ndarray, aufloesung: float, bis_m: float = 1.0) -> np.ndarray:
    """Abstand jeder Zelle zur nächsten belegten Zelle in m (höchstens bis_m)."""
    if not belegt.any():
        return np.full(belegt.shape, bis_m)
    try:
        from scipy.ndimage import distance_transform_edt
        return np.minimum(distance_transform_edt(~belegt) * aufloesung, bis_m)
    except ImportError:
        pass
    r = int(math.ceil(bis_m / aufloesung))
    feld = np.full(belegt.shape, bis_m)
    hoehe, breite = belegt.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            d = math.hypot(dx, dy) * aufloesung
            if d >= bis_m:
                continue
            quelle = belegt[max(0, -dy):hoehe - max(0, dy), max(0, -dx):breite - max(0, dx)]
            ziel = feld[max(0, dy):hoehe - max(0, -dy), max(0, dx):breite - max(0, -dx)]
            np.minimum(ziel, np.where(quelle, d, bis_m), out=ziel)
    return feld


class KartenAbstand:
    """Abstände zur gespeicherten Karte (/map).

    ``abstand``: Zelle zur nächsten belegten Zelle (Raster der Karte, 3 cm).
    ``kante``: Punkt zur nächsten Grenze zwischen frei und nicht frei auf
    einem feineren Raster (etwa 1 cm), damit die Passung des Lasers auch
    Verschiebungen unter einer Kartenzelle zeigt. Ohne scipy bleibt die
    Kante beim groben Raster (``fein`` ist dann False).
    """

    def __init__(self, karte: Gitter, fein_m: float = 0.01):
        self.karte = karte
        belegt = karte.feld >= KARTE_BELEGT
        self.feld = abstandsfeld(belegt, karte.aufloesung)
        self.fein = False
        frei = (karte.feld >= 0) & ~belegt
        bekannt = np.argwhere(karte.feld >= 0)
        if len(bekannt) == 0:
            self._kante = None
            return
        rand = 10
        (y0, x0), (y1, x1) = bekannt.min(0), bekannt.max(0)
        self._y0, self._x0 = max(0, y0 - rand), max(0, x0 - rand)
        y1, x1 = min(karte.hoehe, y1 + rand + 1), min(karte.breite, x1 + rand + 1)
        frei = frei[self._y0:y1, self._x0:x1]
        try:
            from scipy.ndimage import distance_transform_edt
            self._f = max(1, int(round(karte.aufloesung / fein_m)))
            fein = np.kron(frei, np.ones((self._f, self._f), dtype=bool))
            schritt = karte.aufloesung / self._f
            self._kante = ((distance_transform_edt(fein) + distance_transform_edt(~fein))
                           * schritt).astype(np.float32)
            self.fein = True
        except ImportError:
            self._f = 1
            self._kante = (abstandsfeld(~frei, karte.aufloesung, 0.5)
                           + abstandsfeld(frei, karte.aufloesung, 0.5)).astype(np.float32)

    def abstand(self, xy) -> np.ndarray:
        mx, my, drin = self.karte.zellen(xy)
        aus = np.full(len(mx), np.nan)
        aus[drin] = self.feld[my[drin], mx[drin]]
        return aus

    def kante(self, xy) -> np.ndarray:
        xy = np.atleast_2d(np.asarray(xy, dtype=float))
        aus = np.full(len(xy), np.nan)
        if self._kante is None:
            return aus
        g = self.karte
        schritt = g.aufloesung / self._f
        fx = np.floor((xy[:, 0] - g.ox) / schritt).astype(int) - self._x0 * self._f
        fy = np.floor((xy[:, 1] - g.oy) / schritt).astype(int) - self._y0 * self._f
        h, b = self._kante.shape
        drin = (fx >= 0) & (fy >= 0) & (fx < b) & (fy < h)
        aus[drin] = self._kante[fy[drin], fx[drin]]
        return aus


# --- Verhaltensbaum ---------------------------------------------------------

def fahrten_aus_baum(ereignisse):
    """Fahrten aus dem Baumlog: Wurzel „Raumfahrt“ läuft -> endet.

    ``ereignisse``: Liste (t, knoten, vorher, nachher) nach Zeit.
    Rückgabe: Liste dict(start, ende, ausgang).
    """
    fahrten, offen = [], None
    for t, knoten, vorher, nachher in ereignisse:
        if knoten != 'Raumfahrt':
            continue
        if nachher == 'RUNNING' and offen is None:
            offen = t
        elif vorher == 'RUNNING' and nachher != 'RUNNING' and offen is not None:
            fahrten.append({'start': offen, 'ende': t, 'ausgang': nachher})
            offen = None
    if offen is not None:
        fahrten.append({'start': offen, 'ende': None, 'ausgang': 'läuft'})
    return fahrten


def fahrten_aus_bewegung(zeiten, luecke_s: float = 5.0):
    """Ersatz ohne Baumlog: Abschnitte, in denen sich Amadeus bewegt."""
    fahrten = []
    for z in np.asarray(zeiten, dtype=float):
        if fahrten and z - fahrten[-1]['ende'] <= luecke_s:
            fahrten[-1]['ende'] = float(z)
        else:
            fahrten.append({'start': float(z), 'ende': float(z),
                            'ausgang': 'unbekannt (ohne Baumlog)'})
    return fahrten


def baum_ereignisse_ordnen(ereignisse):
    """Zählt die Ereignisse des Baums und ordnet jedes Scheitern von IsPathValid.

    Es gibt zwei IsPathValid ohne eigenen Namen: im Neuplanen
    (ReactiveSequence, danach ComputePathToPose) und vor dem Warten
    (NurWennWegVersperrt, danach WegVersperrtWarten). Welches gemeint war,
    zeigt der nächste der beiden Knoten, der anläuft.

    Nach „kein Weg“ (ComputePathToPose FAILURE, on_aborted) und nach einer
    abgebrochenen Planung (RUNNING -> IDLE, halt) setzt Nav2 Humble den Weg
    leer; ein Scheitern von IsPathValid danach liegt am leeren Weg, nicht an
    der Kostenkarte (``neuplanen_leer``).
    """
    neuplanen, warten_pruefung, leer = [], [], []
    weg_leer = False
    zaehler = {'neuer_weg_angefragt': 0, 'weg_gefunden': 0, 'kein_weg': 0,
               'fahren_gescheitert': 0, 'warten': 0, 'ziel_geaendert': 0,
               'laserebene_geleert': 0}
    offen = []
    for t, knoten, vorher, nachher in ereignisse:
        if knoten == 'IsPathValid' and nachher == 'FAILURE':
            offen.append(t)
            if weg_leer:
                leer.append(t)
        elif knoten == 'ComputePathToPose':
            if nachher == 'RUNNING' and vorher == 'IDLE':
                zaehler['neuer_weg_angefragt'] += 1
                neuplanen.extend(offen)
                offen = []
            elif nachher == 'SUCCESS':
                zaehler['weg_gefunden'] += 1
                weg_leer = False
            elif nachher == 'FAILURE':
                zaehler['kein_weg'] += 1
                weg_leer = True
            elif vorher == 'RUNNING' and nachher == 'IDLE':
                weg_leer = True               # halt() leert den Weg (Nav2 1.1.20)
        elif knoten == 'WegVersperrtWarten' and nachher == 'RUNNING' and vorher == 'IDLE':
            zaehler['warten'] += 1
            warten_pruefung.extend(offen)
            offen = []
        elif knoten == 'FollowPath' and nachher == 'FAILURE':
            zaehler['fahren_gescheitert'] += 1
        elif knoten == 'GlobalUpdatedGoal' and nachher == 'SUCCESS':
            zaehler['ziel_geaendert'] += 1
        elif knoten == 'GlobaleLaserebeneLeeren' and nachher == 'SUCCESS':
            zaehler['laserebene_geleert'] += 1
    return {'neuplanen': neuplanen, 'warten_pruefung': warten_pruefung,
            'ohne_folge': offen, 'zaehler': zaehler,
            'neuplanen_leer': [t for t in neuplanen if t in set(leer)]}


# --- Weg und Sperre ---------------------------------------------------------

def naechster_index(weg_xy: np.ndarray, xy) -> int:
    d = np.hypot(weg_xy[:, 0] - xy[0], weg_xy[:, 1] - xy[1])
    return int(np.argmin(d))


def weg_sperre(kosten: Gitter, weg_xy: np.ndarray, lage):
    """Wie isPathValid (Humble): erste gesperrte Wegstelle ab der nächsten.

    Rückgabe None (frei) oder dict(index, entlang_m, anzahl).
    """
    if len(weg_xy) == 0:
        return {'index': 0, 'entlang_m': 0.0, 'anzahl': 0, 'leer': True}
    i0 = naechster_index(weg_xy, lage[:2])
    rest = weg_xy[i0:]
    werte = kosten.wert(rest, ausserhalb=0)
    gesperrt = np.isin(werte, KOSTEN_SPERRE)
    if not gesperrt.any():
        return None
    erste = int(np.argmax(gesperrt))
    schritte = np.hypot(np.diff(rest[:erste + 1, 0]), np.diff(rest[:erste + 1, 1]))
    return {'index': i0 + erste, 'entlang_m': float(schritte.sum()),
            'anzahl': int(gesperrt.sum()), 'leer': False}


def toedlich_nahe(kosten: Gitter, punkt, radius: float):
    """Tödliche Zellen im Umkreis (Mittelpunkte, Abstände), nächste zuerst."""
    r = int(math.ceil(radius / kosten.aufloesung)) + 1
    mx, my, _ = kosten.zellen(punkt)
    x0, x1 = max(0, mx[0] - r), min(kosten.breite, mx[0] + r + 1)
    y0, y1 = max(0, my[0] - r), min(kosten.hoehe, my[0] + r + 1)
    if x0 >= x1 or y0 >= y1:
        return np.zeros((0, 2)), np.zeros(0)
    ys, xs = np.nonzero(kosten.feld[y0:y1, x0:x1] == KOSTEN_TOEDLICH)
    mitten = kosten.mitte(xs + x0, ys + y0)
    d = np.hypot(mitten[:, 0] - punkt[0], mitten[:, 1] - punkt[1])
    wahl = d <= radius + kosten.aufloesung * 0.75
    ordnung = np.argsort(d[wahl])
    return mitten[wahl][ordnung], d[wahl][ordnung]


def richtung_text(dx: float, dy: float, gier: float) -> str:
    """Richtung eines Punkts relativ zu Amadeus (vorn/hinten, links/rechts)."""
    c, s = math.cos(-gier), math.sin(-gier)
    vx, vy = c * dx - s * dy, s * dx + c * dy
    w = math.degrees(math.atan2(vy, vx))
    for grenze, text in ((22.5, 'vorn'), (67.5, 'vorn links'), (112.5, 'links'),
                         (157.5, 'hinten links')):
        if abs(w) <= grenze:
            return text.replace('links', 'rechts') if w < 0 else text
    return 'hinten'


def ursache_ordnen(kosten: Gitter, karte: KartenAbstand, weg_xy, lage, scans_nah=()):
    """Warum war der Weg ungültig? Eine Klasse je Ereignis.

    ``scans_nah``: Liste (n, 2) Laserpunkte in der Karte aus den Scans kurz
    vor dem Ereignis (für „dauerhaft“ oder „flüchtig“).
    """
    sperre = weg_sperre(kosten, weg_xy, lage)
    if sperre is None:
        return {'klasse': 'im Bild frei'}
    if sperre.get('leer'):
        return {'klasse': 'kein Weg da'}
    mitte_wert = int(kosten.wert(np.array([lage[:2]]), ausserhalb=0)[0])
    befund = {'entlang_m': sperre['entlang_m'], 'gesperrte_stellen': sperre['anzahl'],
              'unter_amadeus': mitte_wert in KOSTEN_SPERRE}
    p = weg_xy[sperre['index']]
    mitten, abst = toedlich_nahe(kosten, p, KONTUR_M)
    if len(mitten) == 0:
        befund['klasse'] = 'ohne tödliche Zelle'
        return befund
    m = mitten[0]
    d_karte = float(karte.abstand(np.array([m]))[0])
    d_amadeus = math.hypot(m[0] - lage[0], m[1] - lage[1])
    befund.update({'abstand_karte_m': d_karte, 'abstand_amadeus_m': d_amadeus,
                   'richtung': richtung_text(m[0] - lage[0], m[1] - lage[1], lage[2])})
    if scans_nah:
        treffer = sum(1 for pts in scans_nah if len(pts) and
                      np.min(np.hypot(pts[:, 0] - m[0], pts[:, 1] - m[1])) <= BESTAND_RADIUS_M)
        befund['bestand'] = treffer / len(scans_nah)
    else:
        befund['bestand'] = None
    if befund['unter_amadeus']:
        klasse = 'Amadeus steht in der Polsterung'
    elif not math.isfinite(d_karte):
        klasse = 'Marke außerhalb der Karte'
    elif d_karte < 0.5 * karte.karte.aufloesung:
        klasse = 'Wand der gespeicherten Karte'
    elif d_karte <= WAND_NAH_M:
        klasse = 'Laser an bekannter Wand'
    elif d_amadeus <= AM_ROBOTER_M:
        klasse = 'neu, am Roboter'
    else:
        dauer = befund['bestand']
        art = '' if dauer is None else (', dauerhaft' if dauer >= 0.5 else ', flüchtig')
        klasse = ('neu, nah' if d_amadeus <= NAH_M else 'neu, fern') + art
    befund['klasse'] = klasse
    return befund


def voraus_winkel(weg_xy: np.ndarray, lage, voraus_m: float = VORAUS_M):
    """Winkel vom Blick zu dem Punkt, auf den RPP (Humble, getLookAheadPoint)
    zielt: ab der nächsten Wegstelle der erste Punkt mindestens ``voraus_m``
    von Amadeus entfernt, zwischen ihm und seinem Vorgänger auf genau
    ``voraus_m`` gelegt; sonst der letzte Punkt. Über DREH_SCHWELLE_RAD
    dreht RPP auf der Stelle."""
    if len(weg_xy) < 2:
        return None
    i = naechster_index(weg_xy, lage[:2])
    rest = weg_xy[i:]
    if len(rest) < 2:
        return None
    d = np.hypot(rest[:, 0] - lage[0], rest[:, 1] - lage[1])
    weit = np.nonzero(d >= voraus_m)[0]
    if len(weit) == 0:
        ziel = rest[-1]
    elif weit[0] == 0:
        ziel = rest[0]
    else:
        a, b = rest[weit[0] - 1], rest[weit[0]]
        # Schnitt der Strecke a->b mit dem Kreis um Amadeus (Radius voraus_m)
        ax, ay, bx, by = a[0] - lage[0], a[1] - lage[1], b[0] - lage[0], b[1] - lage[1]
        dx, dy = bx - ax, by - ay
        qa, qb, qc = dx * dx + dy * dy, 2 * (ax * dx + ay * dy), ax * ax + ay * ay - voraus_m ** 2
        wurzel = math.sqrt(max(qb * qb - 4 * qa * qc, 0.0))
        u = min(max((-qb + wurzel) / (2 * qa), 0.0), 1.0) if qa > 0 else 1.0
        ziel = np.array([a[0] + u * dx, a[1] + u * dy])
    if math.hypot(ziel[0] - lage[0], ziel[1] - lage[1]) < 1e-6:
        return None
    return float(winkel_norm(math.atan2(ziel[1] - lage[1], ziel[0] - lage[0]) - lage[2]))


# --- Bewegung ---------------------------------------------------------------

def bewegung(t, v, w, start=None, ende=None):
    """Weg, Drehung und Zeitanteile aus der Odometrie (Geschwindigkeiten)."""
    t, v, w = (np.asarray(a, dtype=float) for a in (t, v, w))
    wahl = np.ones(len(t), dtype=bool)
    if start is not None:
        wahl &= t >= start
    if ende is not None:
        wahl &= t <= ende
    t, v, w = t[wahl], v[wahl], w[wahl]
    if len(t) < 2:
        return None
    dt = np.minimum(np.diff(t), 0.5)
    v, w = v[:-1], w[:-1]
    stehen = (np.abs(v) < STEHEN_V) & (np.abs(w) < STEHEN_W)
    drehen = (np.abs(w) >= DREHEN_W) & (np.abs(v) < DREHEN_V)
    fahren = np.abs(v) >= DREHEN_V
    return {
        'dauer_s': float(dt.sum()), 'weg_m': float(np.sum(np.abs(v) * dt)),
        'drehung_grad': float(np.degrees(np.sum(np.abs(w) * dt))),
        'drehen_s': float(dt[drehen].sum()), 'fahren_s': float(dt[fahren].sum()),
        'stehen_s': float(dt[stehen].sum()),
        'rechts_grad': float(np.degrees(np.sum(np.abs(w[drehen & (w < 0)]) * dt[drehen & (w < 0)]))),
        'links_grad': float(np.degrees(np.sum(w[drehen & (w > 0)] * dt[drehen & (w > 0)]))),
        'hoechstens_v': float(np.max(np.abs(v))) if len(v) else 0.0,
    }


def zustand_zu(t_odom, v, w, zeiten):
    """Bewegungszustand je Zeitpunkt: 'stehen', 'drehen', 'fahren' oder ''."""
    t_odom = np.asarray(t_odom)
    if len(t_odom) == 0:
        return [''] * len(zeiten)
    i = np.clip(np.searchsorted(t_odom, zeiten), 0, len(t_odom) - 1)
    vv, ww = np.abs(np.asarray(v)[i]), np.abs(np.asarray(w)[i])
    aus = []
    for a, b in zip(vv, ww):
        if a < STEHEN_V and b < STEHEN_W:
            aus.append('stehen')
        elif b >= DREHEN_W and a < DREHEN_V:
            aus.append('drehen')
        elif a >= DREHEN_V:
            aus.append('fahren')
        else:
            aus.append('')
    return aus


def lok_spruenge(t, x, y, g, fenster=None, basis=None):
    """Änderungen von map->odom zwischen zwei Korrekturen der Lokalisierung.

    Die Verschiebung von map->odom wächst mit dem Abstand vom Ursprung der
    Odometrie, auch bei reiner Gierkorrektur (K-6k). ``basis`` ((n, 3),
    odom->base_link zu jeder Korrektur) rechnet jede Änderung zusätzlich auf
    die Lage von Amadeus um: dieselbe Odometrie mit der alten und der neuen
    map->odom (``lage_*``). Ohne ``basis`` fehlen diese Schlüssel."""
    t, x, y, g = (np.asarray(a, dtype=float) for a in (t, x, y, g))
    if basis is not None:
        basis = np.asarray(basis, dtype=float).reshape(-1, 3)
    if fenster is not None:
        wahl = (t >= fenster[0]) & (t <= fenster[1])
        t, x, y, g = t[wahl], x[wahl], y[wahl], g[wahl]
        if basis is not None:
            basis = basis[wahl]
    if len(t) < 2:
        leer = {'korrekturen': 0, 'spruenge': 0, 'max_m': 0.0, 'max_grad': 0.0,
                'zeiten': []}
        if basis is not None:
            leer.update({'lage_spruenge': 0, 'lage_max_m': 0.0, 'lage_zeiten': []})
        return leer
    dm = np.hypot(np.diff(x), np.diff(y))
    dg = np.abs(winkel_norm(np.diff(g)))
    sprung = (dm > SPRUNG_M) | (dg > SPRUNG_RAD)
    # AMCL sendet map->odom mit jedem Scan neu; gezählt wird nur, was sich ändert
    aus = {'korrekturen': int(np.sum((dm > 1e-5) | (dg > 1e-6))), 'spruenge': int(sprung.sum()),
           'max_m': float(dm.max()), 'max_grad': float(np.degrees(dg.max())),
           'summe_m': float(dm.sum()), 'summe_grad': float(np.degrees(dg.sum())),
           'zeiten': [float(z) for z in t[1:][sprung]]}
    if basis is not None:
        ox, oy = basis[1:, 0], basis[1:, 1]

        def lage(mx, my, mg):
            return mx + np.cos(mg) * ox - np.sin(mg) * oy, my + np.sin(mg) * ox + np.cos(mg) * oy
        x0, y0 = lage(x[:-1], y[:-1], g[:-1])
        x1, y1 = lage(x[1:], y[1:], g[1:])
        dl = np.hypot(x1 - x0, y1 - y0)
        gut = np.isfinite(dl)
        l_sprung = gut & ((np.nan_to_num(dl) > SPRUNG_M) | (dg > SPRUNG_RAD))
        aus.update({'lage_spruenge': int(l_sprung.sum()),
                    'lage_max_m': float(dl[gut].max()) if gut.any() else 0.0,
                    'lage_zeiten': [float(z) for z in t[1:][l_sprung]]})
    return aus


# --- Laser ------------------------------------------------------------------

def scan_lokal(winkel_min, schritt, entfernungen, rmin, rmax, bis_m=LASER_REICHWEITE_M):
    r = np.asarray(entfernungen, dtype=float)
    a = winkel_min + schritt * np.arange(len(r))
    gut = np.isfinite(r) & (r >= max(rmin, 0.0)) & (r <= min(rmax, bis_m))
    return np.stack([r[gut] * np.cos(a[gut]), r[gut] * np.sin(a[gut])], axis=1)


def in_karte(punkte, lage):
    c, s = math.cos(lage[2]), math.sin(lage[2])
    return np.stack([lage[0] + c * punkte[:, 0] - s * punkte[:, 1],
                     lage[1] + s * punkte[:, 0] + c * punkte[:, 1]], axis=1)


def passung(punkte_karte, karte: KartenAbstand):
    """(mittlerer Abstand zur Kante der Karte für Punkte, die eine bekannte
    Wand treffen; Zahl neuer Punkte; Zahl der Punkte in der Karte).

    Mittelwert statt Median: Eine kleine Verschiebung (Drehung mit falscher
    Zeit) trifft nur einen Teil der Punkte quer zur Wand; der Median bliebe
    dann beim Raster stehen.
    """
    kante = karte.kante(punkte_karte)
    kante = kante[np.isfinite(kante)]
    wand = kante[kante <= WAND_TREFFER_BIS_M]
    d = karte.abstand(punkte_karte)
    d = d[np.isfinite(d)]
    return (float(np.mean(wand)) if len(wand) >= 20 else None,
            int(np.sum(d > NEU_AB_M)), int(len(d)))


def gierkorrektur(baum, punkte_odom_lokal, basis_lage, laser_in_basis, grob=0.12):
    """Gierwinkel um base_link, der den Scan am besten auf den Bezug legt.

    ``baum``: cKDTree der Bezugspunkte (odom); ``basis_lage``: base_link in
    odom (x, y, Gier) zum Scan; ``laser_in_basis``: Laser in base_link.
    Rückgabe (Winkel, Güte) oder None.
    """
    def guete(phi):
        g = basis_lage[2] + phi
        c, s_ = math.cos(g), math.sin(g)
        lx, ly, lg = laser_in_basis
        lage = (basis_lage[0] + c * lx - s_ * ly, basis_lage[1] + s_ * lx + c * ly, g + lg)
        d, _ = baum.query(in_karte(punkte_odom_lokal, lage), distance_upper_bound=0.10)
        return float(np.mean(np.minimum(d, 0.10)))
    stufen = np.arange(-grob, grob + 1e-9, 0.01)
    werte = [guete(p) for p in stufen]
    beste = float(stufen[int(np.argmin(werte))])
    fein = np.arange(beste - 0.01, beste + 0.01 + 1e-9, 0.002)
    werte_f = [guete(p) for p in fein]
    k = int(np.argmin(werte_f))
    if abs(float(fein[k])) >= grob - 1e-6:
        return None                       # am Rand: kein sicheres Minimum
    return float(fein[k]), werte_f[k]


def drehfehler_odom(tf, scans, bezuege, odom_t, odom_w, mindestens=8):
    """Zeitversatz Laser/Odometrie und Drehskala der Odometrie, getrennt.

    ``scans``: (Zeit, Rahmen, Punkte lokal, Bezugsnummer) beim Drehen,
    ``bezuege``: (Zeit, Rahmen, Punkte lokal) im Stand. Je Scan die
    Gierkorrektur phi (gierkorrektur); dann phi = a·w + b·dtheta (kleinste
    Quadrate, ohne festen Anteil: Scan und Bezug stehen beide nur in der
    Odometrie, bei dtheta = 0 und w = 0 gibt es nichts zu korrigieren;
    mit festem Anteil wären a und er bei gleichmäßiger Drehrate nicht zu
    trennen): a ist der Zeitversatz in s (positiv: der Laser ist
    zu früh gestempelt, wie ``bester_s`` gegen die Karte), -b der Anteil,
    um den die Odometrie zu viel Drehung zählt. Ein Skalenfehler sähe gegen
    einen alten Stand-Scan sonst wie ein Zeitversatz aus.
    """
    try:
        from scipy.spatial import cKDTree
    except ImportError:
        return {'fehlt': 'scipy'}
    odom_rahmen = tf.eltern.get(BASIS)
    if not odom_rahmen or BASIS not in tf.dynamisch or len(scans) < mindestens:
        return None
    t_b, _, _, g_b = tf.dynamisch[BASIS]
    baeume = {}
    zeilen = []
    for ts, rahmen, lokal, b in scans:
        if b not in baeume:
            tb, rb, pb = bezuege[b]
            lb = tf.lage(odom_rahmen, rb, [tb])[0]
            baeume[b] = cKDTree(in_karte(pb, lb)) if np.isfinite(lb).all() else None
        if baeume[b] is None:
            continue
        basis = tf.lage(odom_rahmen, BASIS, [ts])[0]
        laser = tf.lage(BASIS, rahmen, [ts])[0]
        if not (np.isfinite(basis).all() and np.isfinite(laser).all()):
            continue
        k = gierkorrektur(baeume[b], lokal, basis, laser)
        if k is None:
            continue
        i = min(int(np.searchsorted(odom_t, ts)), len(odom_t) - 1)
        dtheta = float(np.interp(ts, t_b, g_b) - np.interp(bezuege[b][0], t_b, g_b))
        zeilen.append((float(odom_w[i]), dtheta, k[0]))
    if len(zeilen) < mindestens:
        return {'scans': len(zeilen)}
    a = np.array(zeilen)
    X = np.column_stack([a[:, 0], a[:, 1]])
    try:
        koeff, *_ = np.linalg.lstsq(X, a[:, 2], rcond=None)
        rest = a[:, 2] - X @ koeff
        dof = max(len(a) - 2, 1)
        kov = np.linalg.inv(X.T @ X) * float(rest @ rest) / dof
    except np.linalg.LinAlgError:
        return {'scans': len(zeilen)}
    se = np.sqrt(np.maximum(np.diag(kov), 0.0))
    versatz, skala = float(koeff[0]), float(-koeff[1])
    return {'scans': len(zeilen), 'versatz_s': versatz, 'versatz_se_s': float(se[0]),
            'skala': skala, 'skala_se': float(se[1]),
            'drehung_max_grad': float(np.degrees(np.max(np.abs(a[:, 1])))),
            'versatz_deutlich': bool(abs(versatz) >= 0.03 and abs(versatz) >= 3 * se[0]),
            'skala_deutlich': bool(abs(skala) >= 0.01 and abs(skala) >= 3 * se[1])}


def versatz_kurve(scans, guete, mit_bezug=False):
    """Bester Zeitversatz: ``guete(ts + dt, rahmen, punkte[, bezug])`` je Scan,
    gemittelt je dt aus VERSATZ_S; kleiner ist besser."""
    fehler = []
    for dt in VERSATZ_S:
        werte = []
        for v in scans:
            g = guete(v[0] + dt, v[1], v[2], v[3]) if mit_bezug else guete(v[0] + dt, v[1], v[2])
            if g is not None:
                werte.append(g)
        fehler.append(float(np.mean(werte)) if werte else math.inf)
    if not np.isfinite(fehler).any():
        return None
    best = int(np.argmin(fehler))
    null = fehler[VERSATZ_S.index(0.0)]
    return {'bester_s': VERSATZ_S[best], 'bester_cm': fehler[best] * 100, 'null_cm': null * 100,
            'scans': len(scans),
            'deutlich': bool(null - fehler[best] >= VERSATZ_DEUTLICH_M
                             and null - fehler[best] >= 0.15 * null)}


BAHN_TAKT_S = 0.1
ZIEL_BEREICHE = ((1.0, math.inf, 'über 1 m'), (0.4, 1.0, '0,4 bis 1 m'), (0.0, 0.4, 'unter 0,4 m'))
ZIEL_TOLERANZ_M = 0.15     # SimpleGoalChecker xy_goal_tolerance (nav2_params_real.yaml)


def bahn_diagnose(tf, plaene, odom_t, odom_w, voraus, start, ende):
    """Wie Amadeus dem Weg folgt (K-6f: ein Weg, trotzdem viel Drehen).

    ``plaene``: (Zeit, Wegpunkte, Gier am Ende) bis zum Ende der Fahrt;
    ``voraus``: (Zeit, x, y) des Zielpunkts von RPP im Rahmen von Amadeus.
    Je 0,1 s aus der Lage (TF): Abstand zum gültigen Weg und zu seinem Ende
    (dem Ziel), Drehen auf der Stelle nach Abstand zum Ziel, ob Amadeus beim
    Drehen zum Zielpunkt hin dreht, und ob die Drehrate der Odometrie
    (/odom, die RPP für seine Beschleunigungsgrenzen nutzt) zur Lage passt.
    Nur Abstände und Winkel relativ zu Amadeus, keine Koordinaten.
    """
    zeiten = np.arange(start, ende, BAHN_TAKT_S)
    if len(zeiten) < 10 or not plaene:
        return None
    lagen = tf.lage(KARTE, BASIS, zeiten)
    ok = np.isfinite(lagen).all(axis=1)
    zeiten, lagen = zeiten[ok], lagen[ok]
    plan_t = np.array([p[0] for p in plaene])
    idx = np.searchsorted(plan_t, zeiten, side='right') - 1
    gilt = idx >= 0
    zeiten, lagen, idx = zeiten[gilt], lagen[gilt], idx[gilt]
    if len(zeiten) < 10:
        return None
    gier = np.unwrap(lagen[:, 2])
    w_lage = np.gradient(gier, zeiten)
    v_lage = np.hypot(np.gradient(lagen[:, 0], zeiten), np.gradient(lagen[:, 1], zeiten))
    dt = np.minimum(np.gradient(zeiten), 0.5)
    d_ziel = np.empty(len(zeiten))
    d_weg = np.empty(len(zeiten))
    gier_ziel = np.empty(len(zeiten))
    weg_richtung = np.full(len(zeiten), np.nan)   # Richtung des Wegs an der nächsten Stelle, zum Blick
    for k, i in enumerate(idx):
        xy = plaene[i][1]
        if len(xy) == 0:
            d_ziel[k] = d_weg[k] = gier_ziel[k] = math.nan
            continue
        d_ziel[k] = math.hypot(xy[-1, 0] - lagen[k, 0], xy[-1, 1] - lagen[k, 1])
        abst = np.hypot(xy[:, 0] - lagen[k, 0], xy[:, 1] - lagen[k, 1])
        n = int(np.argmin(abst))
        d_weg[k] = float(abst[n])
        a, b = (n, min(n + 3, len(xy) - 1)) if n < len(xy) - 1 else (max(n - 3, 0), n)
        if b > a:
            weg_richtung[k] = float(winkel_norm(math.atan2(xy[b, 1] - xy[a, 1], xy[b, 0] - xy[a, 0])
                                                - lagen[k, 2]))
        gier_ziel[k] = plaene[i][2]
    stelle = (np.abs(w_lage) >= DREHEN_W) & (v_lage < DREHEN_V)
    # Zielpunkt des Reglers je Probe (nächste Meldung höchstens 0,15 s entfernt)
    peil = np.full(len(zeiten), np.nan)
    if voraus:
        vt = np.array([v[0] for v in voraus])
        ordnung = np.argsort(vt)
        vt = vt[ordnung]
        va = np.array([math.atan2(v[2], v[1]) for v in voraus])[ordnung]
        j = np.clip(np.searchsorted(vt, zeiten), 1, len(vt) - 1)
        nah = np.where(np.abs(vt[j - 1] - zeiten) < np.abs(vt[j] - zeiten), j - 1, j)
        treffer = np.abs(vt[nah] - zeiten) <= 0.15
        peil[treffer] = va[nah][treffer]
    hinten = np.abs(peil) > math.pi / 2
    bereiche = []
    for unten, oben, name in ZIEL_BEREICHE:
        im = (d_ziel >= unten) & (d_ziel < oben)
        mit_peil = im & np.isfinite(peil)
        bereiche.append({
            'name': name, 'zeit_s': float(dt[im].sum()),
            'drehen_grad': float(np.degrees(np.sum(np.abs(w_lage[im & stelle]) * dt[im & stelle]))),
            'drehen_s': float(dt[im & stelle].sum()),
            'hinten_anteil': (float(np.mean(hinten[mit_peil])) if mit_peil.any() else None)})
    seitlich = stelle & np.isfinite(peil) & (np.abs(peil) > DREH_SCHWELLE_RAD)
    hin = np.sign(w_lage[seitlich]) == np.sign(peil[seitlich])
    innen_04 = d_ziel < 0.4
    innen_tol = d_ziel < ZIEL_TOLERANZ_M
    eintritte = (lambda m: int(np.sum(m[1:] & ~m[:-1]) + (1 if len(m) and m[0] else 0)))
    gueltig_peil = peil[np.isfinite(peil)]
    spruenge = int(np.sum(np.abs(winkel_norm(np.diff(gueltig_peil))) > math.pi / 2)) \
        if len(gueltig_peil) > 1 else 0
    # Drehrate der Odometrie (/odom) gegen die Drehrate der Lage
    zwilling = None
    if len(odom_t) > 10:
        dreht = np.abs(w_lage) >= DREHEN_W
        if dreht.sum() >= 10:
            w_odom = np.interp(zeiten, odom_t, odom_w)
            gleich = float(np.mean(np.sign(w_odom[dreht]) == np.sign(w_lage[dreht])))
            verh = float(np.median(np.abs(w_odom[dreht]) / np.abs(w_lage[dreht])))
            bester, beste_k = 0.0, -math.inf
            for tau in np.arange(-0.5, 0.501, 0.05):
                a = np.interp(zeiten + tau, odom_t, odom_w)
                if np.std(a) > 1e-9 and np.std(w_lage) > 1e-9:
                    k = float(np.corrcoef(a, w_lage)[0, 1])
                    if k > beste_k:
                        bester, beste_k = float(tau), k
            zwilling = {'vorzeichen_gleich': gleich, 'verhaeltnis': verh,
                        'verzug_s': round(bester, 2), 'korrelation': beste_k}
    # Drehphasen: zusammenhängendes Drehen auf der Stelle, mindestens 0,5 s
    phasen = []
    k = 0
    while k < len(stelle):
        if not stelle[k]:
            k += 1
            continue
        j = k
        while j < len(stelle) and stelle[j]:
            j += 1
        if zeiten[j - 1] - zeiten[k] >= 0.5:
            p0 = peil[k:j][np.isfinite(peil[k:j])]
            vorher = (zeiten >= zeiten[k] - 1.0) & (zeiten < zeiten[k]) & np.isfinite(peil)
            phasen.append((float(np.degrees(np.sum(np.abs(w_lage[k:j]) * dt[k:j]))),
                           float(np.degrees(abs(p0[0]))) if len(p0) else math.nan,
                           float(d_ziel[k]),
                           {'dauer_s': float(zeiten[j - 1] - zeiten[k]),
                            'drehung_grad': float(np.degrees(np.sum(w_lage[k:j] * dt[k:j]))),
                            'peil_vorher_grad': (float(np.degrees(np.median(peil[vorher])))
                                                 if vorher.any() else None),
                            'peil_anfang_grad': (float(np.degrees(p0[0])) if len(p0) else None),
                            'weg_abstand_cm': float(d_weg[k]) * 100,
                            'weg_richtung_grad': (float(np.degrees(weg_richtung[k]))
                                                  if math.isfinite(weg_richtung[k]) else None),
                            'ziel_m': float(d_ziel[k])}))
        k = j
    p_anfang = [p[1] for p in phasen if math.isfinite(p[1])]
    gier_fehler = (float(abs(winkel_norm(lagen[-1, 2] - gier_ziel[-1])))
                   if math.isfinite(gier_ziel[-1]) else None)
    return {
        'weg_median_cm': float(np.nanmedian(d_weg)) * 100,
        'weg_95_cm': float(np.nanpercentile(d_weg, 95)) * 100,
        'weg_max_cm': float(np.nanmax(d_weg)) * 100,
        'ziel_naechst_cm': float(np.nanmin(d_ziel)) * 100,
        'ziel_04_eintritte': eintritte(innen_04), 'ziel_tol_eintritte': eintritte(innen_tol),
        'ziel_04_s': float(dt[innen_04].sum()),
        'ende_ziel_cm': float(d_ziel[-1]) * 100,
        'ende_gier_grad': (math.degrees(gier_fehler) if gier_fehler is not None else None),
        'bereiche': bereiche,
        'seitlich_proben': int(seitlich.sum()),
        'zum_zielpunkt_hin': (float(np.mean(hin)) if len(hin) else None),
        'zielpunkt_spruenge': spruenge,
        'phasen': len(phasen),
        'phasen_einzeln': [p[3] for p in phasen[:12]],
        'gegen_weg_anteil': (float(np.mean(np.abs(weg_richtung[np.isfinite(weg_richtung)]) > math.pi / 2))
                             if np.isfinite(weg_richtung).any() else None),
        'phase_median_grad': (float(np.median([p[0] for p in phasen])) if phasen else None),
        'phase_max_grad': (float(max(p[0] for p in phasen)) if phasen else None),
        'phase_anfang_peil_median_grad': (float(np.median(p_anfang)) if p_anfang else None),
        'phasen_anfang_hinten': int(sum(1 for a in p_anfang if a > 90.0)),
        'odometrie': zwilling,
    }


# --- Auswertung 3: Befehlskette (K-6i) ---------------------------------------
# K-6h hat gezeigt: Der Servo wechselt die Richtung auch im Lauf. Was Nav2 in
# K-6f befahl, war nie gemessen. Hier: je 0,05 s der Drehbefehl jedes Glieds
# der Kette, Soll und Ist je Rad (Encoder) aus base_hardware, die Drehrate der
# Odometrie (/odom, gegen die RPP seine Beschleunigung begrenzt) und der Lage.

KETTE_TAKT_S = 0.05
BEFEHL_ALTER_S = 0.3        # älter: „kein Befehl“
BASIS_ALTER_S = 0.15        # state_json kommt mit 50 Hz
W_KLEIN = 0.02              # |w| darunter: kein Drehbefehl
WECHSEL_W = 0.05            # Drehrichtungswechsel erst ab diesem Betrag
WECHSEL_BIS_S = 5.0
KLEMME_RAD = 0.1            # RPP max_angular_accel 2,0 rad/s² × 0,05 s (20 Hz), Stand bis K-6i
REGLER_TAKT_HZ = 20.0       # controller_frequency (nav2_params_real.yaml)
# Die Grenze kann nicht greifen, wenn sie größer ist als jeder mögliche
# Abstand zwischen Befehl (höchstens 0,2) und /odom (höchstens 0,25 rad/s).
KLEMME_WIRKT_BIS = 0.45
NAV2_RAUMFAHRT = Path(__file__).resolve().parents[2] / 'src' / 'robot_bringup' / 'config' / \
    'nav2_raumfahrt.yaml'
NAV2_REAL = Path(__file__).resolve().parents[2] / 'src' / 'robot_navigation' / 'config' / \
    'nav2_params_real.yaml'
KLEMME_TOL = 0.012
RPP_DREH_RAD = 0.2          # rotate_to_heading_angular_vel
DREHMODUS_V = 0.005         # RPP dreht auf der Stelle: Vorwärtsbefehl genau 0
# RPP dreht am Ende auf die Zielrichtung statt zum Zielpunkt, sobald der
# Zielpunkt näher als goal_dist_tol liegt: diese Proben zählen nicht als „weg“.
# RPP übernimmt goal_dist_tol in jedem Takt aus dem Goal-Checker
# (general_goal_checker.xy_goal_tolerance in nav2_params_real.yaml, 0,15 m);
# ändert sich diese Toleranz, muss dieser Wert mit.
RPP_ZIEL_NAH_M = 0.15
SOLL_MIN_RPM = 3.0
IST_SPANNE_S = 0.2          # Encoder-Drehzahl über 0,2 s, mittig um die Zeit
MAX_MOTOR_RPM = 700.0       # base_hardware_params.yaml; Encoderschritte über das Doppelte: Ausreißer
# Verzug je Glied: Korrelation für jeden Versatz bis 4 s (K-6h: das Rad
# braucht unter der Rampe des Glätters bis 3 s). Gewählt wird die erste
# Spitze, deren Korrelation höchstens 0,01 unter der besten liegt; darunter
# 0,3 gilt der Verzug als unklar.
# Lücke zwischen zwei Befehlen eines Glieds (Takt 0,05 s); länger als die
# zweite Grenze ist eine Pause (kein Ziel in Nav2)
STOCKUNG_S = 0.2
STOCKUNG_HOECHSTENS_S = 5.0
VERZUG_BIS_S = 4.0
VERZUG_BREITE_R = 0.01
VERZUG_MIN_R = 0.3
# Richtungswechsel: die alte Richtung höchstens so lange vorher befohlen
# (RPP gibt beim Wechsel unter der Beschleunigungsgrenze kleine Werte aus)
WECHSEL_ALT_S = 2.0
RAD_HALB = 0.5              # wie K-6h: Ist mit mindestens dem halben Sollwert
RAD_KURZ_S = 1.0            # Sollwert kürzer in der neuen Richtung: „zu kurz“
# Radgeometrie wie base_hardware_params.yaml (12.08.2026 kalibriert): nur, um
# aus Soll und Ist je Rad die Drehrate von Amadeus zu rechnen.
RAD_RADIUS_M, RAD_ABSTAND_M, GETRIEBE = 0.0624, 0.3845, 10.0


def halten(t_q, werte, zeiten, alter):
    """Letzter Wert vor jeder Zeit (höchstens ``alter`` s alt), sonst NaN."""
    zeiten = np.asarray(zeiten, dtype=float)
    aus = np.full(len(zeiten), np.nan)
    if len(t_q) == 0:
        return aus
    t_q = np.asarray(t_q, dtype=float)
    werte = np.asarray(werte, dtype=float)
    ordnung = np.argsort(t_q, kind='stable')
    t_q, werte = t_q[ordnung], werte[ordnung]
    i = np.searchsorted(t_q, zeiten, side='right') - 1
    ok = i >= 0
    ok[ok] = (zeiten[ok] - t_q[i[ok]]) <= alter
    aus[ok] = werte[i[ok]]
    return aus


def stockungen(odom_t, odom_e, kette_s):
    """Stockte ein Glied der Befehlskette, oder hing die Aufzeichnung?

    Gezählt sind Lücken zwischen zwei empfangenen Befehlen eines Glieds von
    STOCKUNG_S bis STOCKUNG_HOECHSTENS_S (länger: eine Pause). /odom trägt den
    Stempel seines Senders: Kam es in der Lücke um mindestens die Hälfte der
    Lücke zu spät an, war die Aufzeichnung nicht an der Reihe, und die Lücke
    sagt nichts über den Roboter. Kam es pünktlich, stockte der Sender. Ohne
    /odom in der Lücke: unklar. ``odom_e`` ist der Empfang im Bezug der
    Stempel (Median abgezogen). None ohne /odom."""
    odom_t, odom_e = np.asarray(odom_t, dtype=float), np.asarray(odom_e, dtype=float)
    if len(odom_t) < 2:
        return None
    spaet = odom_e - odom_t
    glieder = []
    for thema, (zeiten, _v, _w) in kette_s.items():
        zeiten = np.sort(np.asarray(zeiten, dtype=float))
        dauer = np.diff(zeiten)
        treffer = np.flatnonzero((dauer > STOCKUNG_S) & (dauer <= STOCKUNG_HOECHSTENS_S))
        if not len(treffer):
            continue
        ursache = {'aufzeichnung': 0, 'sender': 0, 'unklar': 0}
        for i in treffer:
            drin = spaet[np.searchsorted(odom_t, zeiten[i], side='right'):
                         np.searchsorted(odom_t, zeiten[i + 1], side='left')]
            ursache['unklar' if not len(drin) else
                    'aufzeichnung' if drin.max() >= 0.5 * dauer[i] else 'sender'] += 1
        glieder.append({'thema': thema, 'luecken': int(len(treffer)),
                        'groesste_s': float(dauer[treffer].max()), **ursache})
    return {'odom_spaet_99_s': float(np.percentile(spaet, 99)),
            'odom_spaet_max_s': float(spaet.max()), 'glieder': glieder}


# Halt des Fahrtors: So lange muss es null bleiben, damit er zählt, und so lange wird auf
# /cmd_vel gewartet. Der Glätter bremst aus 0,12 m/s in 0,4 s; mit zwei Takten der Kette
# ist /cmd_vel nach spätestens 0,6 s null. In der Simulation (22.12.2026) waren es im
# Mittel 0,3 s, auf dem überlasteten Rechner dreimal bis zu 1,1 s.
NACHLAUF_RUHE_S, NACHLAUF_BIS_S, NACHLAUF_LANG_S = 0.8, 3.0, 0.6


def tor_nachlauf(kette_s):
    """Wie lange fährt /cmd_vel weiter, nachdem das Fahrtor auf null ging?

    Gezählt ist jeder Wechsel des Fahrtors (/cmd_vel_nav) von einem Fahrbefehl auf
    null, nach dem es NACHLAUF_RUHE_S null bleibt und bei dem /cmd_vel noch fuhr.
    ``offen``: keine Null auf /cmd_vel binnen NACHLAUF_BIS_S. None ohne eines der
    beiden Themen."""
    reihen = []
    for thema in ('/cmd_vel_nav', '/cmd_vel'):
        t, v, w = (np.asarray(x, dtype=float) for x in kette_s.get(thema, ((), (), ())))
        if not len(t):
            return None
        ordnung = np.argsort(t, kind='stable')
        reihen.append((t[ordnung], (np.abs(v) + np.abs(w))[ordnung] > 1e-6))
    (t_tor, faehrt_tor), (t_cmd, faehrt_cmd) = reihen
    dauern, offen = [], 0
    for i in np.flatnonzero(faehrt_tor[:-1] & ~faehrt_tor[1:]) + 1:
        t0 = t_tor[i]
        if faehrt_tor[i:np.searchsorted(t_tor, t0 + NACHLAUF_RUHE_S, side='right')].any():
            continue
        k = np.searchsorted(t_cmd, t0, side='right')
        if k == 0 or not faehrt_cmd[k - 1]:
            continue                                  # stand schon (Kollisionsmonitor)
        null = np.flatnonzero(~faehrt_cmd[k:np.searchsorted(t_cmd, t0 + NACHLAUF_BIS_S,
                                                            side='right')])
        if len(null):
            dauern.append(float(t_cmd[k + null[0]] - t0))
        else:
            offen += 1
    return {'halte': len(dauern) + offen, 'offen': offen,
            'lang': sum(1 for d in dauern if d > NACHLAUF_LANG_S),
            'median_s': float(np.median(dauern)) if dauern else None,
            'p90_s': float(np.percentile(dauern, 90)) if dauern else None,
            'max_s': max(dauern) if dauern else None}


def tor_nachlauf_text(s) -> str:
    if not s['halte']:
        return 'Nachlauf nach einem Halt des Fahrtors: kein Halt aus der Fahrt'
    zeiten = ('' if s['median_s'] is None else
              f", bis /cmd_vel null im Mittel (Median) {komma(s['median_s'], 2)} s, 90 % "
              f"{komma(s['p90_s'], 2)} s, höchstens {komma(s['max_s'], 2)} s; über "
              f"{komma(NACHLAUF_LANG_S, 1)} s: {s['lang']}")
    return (f"Nachlauf nach einem Halt des Fahrtors: {s['halte']} Halt(e) aus der Fahrt{zeiten}"
            + (f"; ohne Null binnen {komma(NACHLAUF_BIS_S, 0)} s: {s['offen']}" if s['offen']
               else ''))


def stockungen_text(s) -> str:
    teile = [f"{KETTE_NAMEN.get(g['thema'], g['thema'])} {g['luecken']} (größte "
             f"{komma(g['groesste_s'], 2)} s; Aufzeichnung hing {g['aufzeichnung']}, "
             f"Sender stockte {g['sender']}, unklar {g['unklar']})" for g in s['glieder']]
    return (f"Lücken über {komma(STOCKUNG_S, 1)} s in der Befehlskette, Ursache nach dem "
            f"Empfang von /odom: {'; '.join(teile) if teile else 'keine'}. /odom kam "
            f"höchstens {komma(s['odom_spaet_max_s'], 2)} s zu spät an "
            f"(99 %: {komma(s['odom_spaet_99_s'], 2)} s)")


def verzug(a, b, takt=KETTE_TAKT_S, bis_s=VERZUG_BIS_S, schwelle=W_KLEIN):
    """Um wie viele Sekunden ``b`` hinter ``a`` herläuft.

    Korrelation für jeden Versatz von 0 bis ``bis_s``, nur über Proben, in
    denen eines der beiden Glieder mindestens ``schwelle`` hat (lange Strecken
    ohne Drehen machen das Maximum sonst flach). Gewählt wird die erste
    Spitze mit höchstens 0,01 unter der besten Korrelation (eine Nebenspitze
    eine Periode später gewinnt so nicht); ``bereich`` ist das zusammen-
    hängende Stück um sie mit dieser Korrelation, ``am_rand``: es reicht bis
    zur Suchgrenze (oder ans Ende eines kurzen Abschnitts), der Verzug kann
    größer sein. Beste Korrelation unter 0,3: ``s`` None (unklar)."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    r = {}
    # nie weiter als der Abschnitt lang ist (K-6v, Lauf 3: Abbruch)
    grenze = min(int(round(bis_s / takt)), len(a) - 1)
    for k in range(grenze + 1):
        x = a[:len(a) - k]
        y = b[k:]
        m = np.isfinite(x) & np.isfinite(y) & ((np.abs(x) >= schwelle) | (np.abs(y) >= schwelle))
        if m.sum() < 20 or np.std(x[m]) < 1e-6 or np.std(y[m]) < 1e-6:
            continue
        r[k] = float(np.corrcoef(x[m], y[m])[0, 1])
    if not r:
        return None
    beste = max(r.values())
    if beste < VERZUG_MIN_R:
        return {'s': None, 'korrelation': beste, 'bereich': None, 'am_rand': False}
    nah = beste - VERZUG_BREITE_R
    k0 = min(k for k, c in r.items() if c >= nah)
    k1 = k0
    while k1 + 1 in r and r[k1 + 1] >= nah:
        k1 += 1
    spitze = max(range(k0, k1 + 1), key=lambda k: r[k])
    return {'s': round(spitze * takt, 2), 'korrelation': r[spitze],
            'bereich': (round(k0 * takt, 2), round(k1 * takt, 2)), 'am_rand': k1 >= max(r)}


def verzug_text(v) -> str:
    if v is None:
        return 'Verzug –'
    if v['s'] is None:
        return f"Verzug unklar (Korrelation höchstens {komma(v['korrelation'], 2)})"
    von, bis = v['bereich']
    if v['am_rand']:
        return (f"Verzug ≥ {komma(von, 2)} s (bis zur Suchgrenze {komma(VERZUG_BIS_S, 1)} s, "
                f"r {komma(v['korrelation'], 2)})")
    spanne = '' if von == bis else f", {komma(von, 2)}–{komma(bis, 2)} s"
    return f"Verzug {komma(v['s'], 2)} s (r {komma(v['korrelation'], 2)}{spanne})"


def glied_vergleich(oben, unten):
    """Vorzeichen eines Glieds gegen das nächste, wo das obere dreht."""
    m = np.isfinite(oben) & np.isfinite(unten) & (np.abs(oben) >= W_KLEIN)
    n = int(m.sum())
    if not n:
        return {'proben': 0}
    gleich = (np.sign(unten[m]) == np.sign(oben[m])) & (np.abs(unten[m]) >= W_KLEIN)
    null = np.abs(unten[m]) < W_KLEIN
    v = verzug(oben, unten)
    return {'proben': n, 'gleich': float(gleich.mean()), 'null': float(null.mean()),
            'gegen': max(0.0, float(1.0 - gleich.mean() - null.mean())),
            'verzug': v, 'verzug_s': v['s'] if v else None}


def rad_drehrate(links_reg, rechts_reg):
    """Drehrate von Amadeus (rad/s, + links) aus Motordrehzahlen im Bezug des
    Registers (rechts gespiegelt, invert_right)."""
    umrechnung = 2 * math.pi * RAD_RADIUS_M / 60.0 / GETRIEBE
    return (-np.asarray(rechts_reg) - np.asarray(links_reg)) * umrechnung / RAD_ABSTAND_M


def encoder_drehzahl(t_q, zaehler_u32, zeiten, je_umdrehung, spanne=IST_SPANNE_S):
    """Motordrehzahl (U/min, Zählrichtung) aus der Encoderstellung, über
    ``spanne`` mittig um jede Zeit (ohne Nachlauf). Schritte über das Doppelte
    von MAX_MOTOR_RPM gelten als Ausreißer und zählen nicht."""
    aus = np.full(len(zeiten), np.nan)
    gut = [(t, z) for t, z in zip(t_q, zaehler_u32) if z is not None]
    if len(gut) < 3 or not je_umdrehung:
        return aus
    gut.sort(key=lambda x: x[0])
    t_arr = np.array([t for t, _ in gut])
    summe, vorher, fort = 0, None, []
    for t, z in gut:
        if vorher is not None:
            schritt = (z - vorher[1]) & 0xFFFFFFFF
            if schritt >= 2 ** 31:
                schritt -= 2 ** 32
            hoechstens = 2 * MAX_MOTOR_RPM / 60.0 * je_umdrehung * max(t - vorher[0], 0.02)
            if abs(schritt) <= hoechstens:
                summe += schritt
        vorher = (t, z)
        fort.append(summe)
    fort = np.array(fort, dtype=float)
    zeiten = np.asarray(zeiten, dtype=float)
    halb = spanne / 2
    innen = (zeiten - halb >= t_arr[0]) & (zeiten + halb <= t_arr[-1])
    vorn = np.interp(zeiten[innen] + halb, t_arr, fort)
    hinten = np.interp(zeiten[innen] - halb, t_arr, fort)
    aus[innen] = (vorn - hinten) / spanne * 60.0 / je_umdrehung
    return aus


def _erstes_erreichen(zeiten, w, ab, richtung, schwelle=WECHSEL_W, bis_s=WECHSEL_BIS_S):
    """Sekunden ab ``ab``, bis ``w`` in ``richtung`` mindestens ``schwelle`` erreicht."""
    m = (zeiten >= ab) & (zeiten <= ab + bis_s) & np.isfinite(w) & (richtung * w >= schwelle)
    return float(zeiten[m][0] - ab) if m.any() else None


def drehgrenze_aus_profil(raumfahrt: Path = NAV2_RAUMFAHRT, real: Path = NAV2_REAL):
    """FollowPath.max_angular_accel wie der Regler der Raumfahrt ihn lädt (das
    Profil der Raumfahrt über dem Realprofil); None, wenn nicht lesbar.
    Seit K-6j 20,0; K-6e bis K-6i fuhren mit 2,0 (für sie --drehgrenze 2.0)."""
    try:
        import yaml
    except ImportError:          # pragma: no cover
        return None
    wert = None
    for datei in (real, raumfahrt):
        try:
            daten = yaml.safe_load(Path(datei).read_text(encoding='utf-8')) or {}
            x = daten['controller_server']['ros__parameters']['FollowPath']['max_angular_accel']
            wert = float(x)
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return wert


def geklemmt_je_befehl(t_raw, v_raw, w_raw, odom_e, odom_w, peil_t=(), peil_w=(),
                       klemme=KLEMME_RAD):
    """Je Befehl des Reglers: hat RPP die Drehrate gegen /odom begrenzt?

    RPP (Humble) dreht auf der Stelle mit ±0,2 rad/s (Vorwärtsbefehl 0) und
    begrenzt das auf die Drehrate der letzten empfangenen /odom-Nachricht
    ± ``klemme`` (max_angular_accel / 20 Hz; mit 2,0 also ±0,1 rad/s). Ein
    Befehl genau null (der Halt des controller_server, etwa bei „collision
    ahead“) zählt nie; ist die Grenze größer als KLEMME_WIRKT_BIS, kann sie
    nicht greifen, und kein Befehl zählt. Verglichen wird darum jeder Befehl mit den /odom-Nachrichten,
    die bis zu seinem Empfang ankamen (die letzte, die beiden davor, soweit
    höchstens 0,15 s älter), nach Empfangszeit. Begrenzt heißt: der Befehl
    liegt genau 0,1 rad/s neben einer davon und ist nicht die gewollte
    Drehrate (Vorzeichen des Zielpunkts × 0,2; ohne Zielpunkt: Betrag nicht 0,2)."""
    t_raw = np.asarray(t_raw, dtype=float)
    aus = np.zeros(len(t_raw), dtype=bool)
    if not len(t_raw) or len(odom_e) == 0 or klemme is None or klemme > KLEMME_WIRKT_BIS:
        return aus
    odom_e = np.asarray(odom_e, dtype=float)
    odom_w = np.asarray(odom_w, dtype=float)
    ordnung = np.argsort(odom_e, kind='stable')
    odom_e, odom_w = odom_e[ordnung], odom_w[ordnung]
    peil = halten(peil_t, peil_w, t_raw, 0.15) if len(peil_t) else np.full(len(t_raw), np.nan)
    for i, (t, v, w) in enumerate(zip(t_raw, v_raw, w_raw)):
        if (not (math.isfinite(v) and math.isfinite(w)) or abs(v) >= DREHMODUS_V
                or (w == 0.0 and v == 0.0)):
            continue
        j = int(np.searchsorted(odom_e, t, side='right')) - 1
        nahe = [odom_w[k] for k in range(max(0, j - 2), j + 1) if t - odom_e[k] <= 0.15 or k == j]
        if not any(abs(abs(w - x) - klemme) <= KLEMME_TOL for x in nahe):
            continue
        if math.isfinite(peil[i]):
            aus[i] = abs(w - math.copysign(RPP_DREH_RAD, peil[i])) > 0.005
        else:
            aus[i] = abs(abs(w) - RPP_DREH_RAD) > 0.005
    return aus


def rad_wechsel(zeiten, soll, ist):
    """Richtungswechsel des Sollwerts eines Rads (je ab 3 U/min, die alte
    Richtung höchstens 2 s vorher) und wie lange das Ist (Encoder) braucht,
    bis es mit mindestens dem halben Sollwert in der neuen Richtung läuft
    (Kriterium wie K-6h, hier ab dem Vorzeichenwechsel des Sollwerts).
    Gesucht wird bis 5 s oder bis zum nächsten Wechsel; lag der Sollwert
    kürzer als 1 s in der neuen Richtung, zählt der Wechsel als „zu kurz“.
    Lief das Rad beim Wechsel schon in der neuen Richtung (der Sollwert kehrt
    zur Richtung zurück, in der das Rad noch läuft), musste es nicht umkehren:
    „schon“, ohne Zeit."""
    stellen = []
    letzte_s, letzte_t = 0, None
    for k, x in enumerate(soll):
        if not np.isfinite(x) or abs(x) < SOLL_MIN_RPM:
            continue
        s = 1 if x > 0 else -1
        if letzte_s and s != letzte_s and zeiten[k] - letzte_t <= WECHSEL_ALT_S:
            stellen.append((k, s))
        letzte_s, letzte_t = s, zeiten[k]
    zeiten_s, nie, kurz, schon = [], 0, 0, 0
    schritte = int(round(WECHSEL_BIS_S / KETTE_TAKT_S))
    for i, (k, s) in enumerate(stellen):
        if np.isfinite(ist[k]) and s * ist[k] >= RAD_HALB * abs(soll[k]):
            schon += 1
            continue
        ende = min(stellen[i + 1][0] if i + 1 < len(stellen) else len(zeiten), k + schritte + 1)
        neu = 0
        erreicht = None
        for j in range(k, ende):
            if not (np.isfinite(soll[j]) and s * soll[j] >= SOLL_MIN_RPM):
                continue
            neu += 1
            if np.isfinite(ist[j]) and s * ist[j] >= RAD_HALB * abs(soll[j]):
                erreicht = float(zeiten[j] - zeiten[k])
                break
        if erreicht is not None:
            zeiten_s.append(erreicht)
        elif neu * KETTE_TAKT_S < RAD_KURZ_S:
            kurz += 1
        else:
            nie += 1
    return {'anzahl': len(stellen),
            'median_s': float(np.median(zeiten_s)) if zeiten_s else None,
            'max_s': float(max(zeiten_s)) if zeiten_s else None,
            'nie': nie, 'kurz': kurz, 'schon': schon}


def befehlskette(kette, basis, odom_t, odom_w, tf, voraus, start, ende, odom_empfang=None,
                 klemme=KLEMME_RAD):
    """Auswertung 3 einer Fahrt. ``kette``: {Thema: (t, v, w)}; ``basis``: dict
    mit Listen ``t``, ``cmd_w``, ``soll_l``, ``soll_r``, ``enc_l``, ``enc_r``,
    ``aus``, ``ok`` und ``je_umdrehung``; ``voraus``: (t, x, y) des Zielpunkts
    im Rahmen von Amadeus; ``odom_empfang``: Empfangszeit jeder /odom-Nachricht
    (sonst ihr Zeitstempel). Alle Zeiten im Bezug der Zeitstempel."""
    zeiten = np.arange(start, ende, KETTE_TAKT_S)
    if len(zeiten) < 20 or not any(len(kette.get(k, ((),))[0]) for k in KETTE):
        return None
    w = {}
    for thema in KETTE:
        t_q, v_q, w_q = kette.get(thema, ([], [], []))
        w[thema] = halten(t_q, w_q, zeiten, BEFEHL_ALTER_S)
    t_raw, v_raw_q, _ = kette.get(KETTE[0], ([], [], []))
    v_raw = halten(t_raw, v_raw_q, zeiten, BEFEHL_ALTER_S)
    w_odom = (np.interp(zeiten, odom_t, odom_w, left=np.nan, right=np.nan)
              if len(odom_t) > 1 else np.full(len(zeiten), np.nan))
    lagen = tf.lage(KARTE, BASIS, zeiten)
    gier = lagen[:, 2].copy()
    ok_lage = np.isfinite(gier)
    w_lage = np.full(len(zeiten), np.nan)
    v_lage = np.full(len(zeiten), np.nan)
    if ok_lage.sum() > 5:
        zl = zeiten[ok_lage]
        w_lage[ok_lage] = np.gradient(np.unwrap(gier[ok_lage]), zl)
        v_lage[ok_lage] = np.hypot(np.gradient(lagen[ok_lage, 0], zl),
                                   np.gradient(lagen[ok_lage, 1], zl))
    peil = np.full(len(zeiten), np.nan)
    peil_m = np.full(len(zeiten), np.nan)
    if voraus:
        vt = np.array([v[0] for v in voraus])
        va = np.array([math.atan2(v[2], v[1]) for v in voraus])
        peil = halten(vt, va, zeiten, 0.15)
        peil_m = halten(vt, [math.hypot(v[1], v[2]) for v in voraus], zeiten, 0.15)
    # Am Ende dreht RPP auf die Zielrichtung (Zielpunkt näher als goal_dist_tol)
    am_ziel = np.isfinite(peil_m) & (peil_m < RPP_ZIEL_NAH_M)
    # Basis: Befehl, Soll und Ist je Rad
    bt = basis.get('t', [])
    w_basis = halten(bt, basis.get('cmd_w', []), zeiten, BASIS_ALTER_S)
    soll_l = halten(bt, basis.get('soll_l', []), zeiten, BASIS_ALTER_S)
    soll_r = halten(bt, basis.get('soll_r', []), zeiten, BASIS_ALTER_S)
    je_u = basis.get('je_umdrehung')
    ist_l = encoder_drehzahl(bt, basis.get('enc_l', []), zeiten, je_u)
    ist_r = encoder_drehzahl(bt, basis.get('enc_r', []), zeiten, je_u)
    w_soll = rad_drehrate(soll_l, soll_r)
    w_ist = rad_drehrate(ist_l, ist_r)
    aus = halten(bt, [1.0 if a else 0.0 for a in basis.get('aus', [])], zeiten, BASIS_ALTER_S)
    krank = halten(bt, [0.0 if o in (True, None) else 1.0 for o in basis.get('ok', [])],
                   zeiten, BASIS_ALTER_S)
    raw = w[KETTE[0]]
    # 1) Regler gegen Zielpunkt; begrenzt gegen /odom je Befehl (Empfangszeiten)
    seitlich = (np.isfinite(peil) & (np.abs(peil) > DREH_SCHWELLE_RAD) & np.isfinite(raw)
                & ~am_ziel)
    _, _, w_raw_q = kette.get(KETTE[0], ([], [], []))
    klemme_q = geklemmt_je_befehl(
        t_raw, v_raw_q, w_raw_q, odom_t if odom_empfang is None else odom_empfang, odom_w,
        [v[0] for v in voraus] if voraus else (),
        [math.atan2(v[2], v[1]) for v in voraus] if voraus else (), klemme=klemme)
    geklemmt = halten(t_raw, klemme_q.astype(float), zeiten, BEFEHL_ALTER_S) >= 0.5
    regler = {'proben': int(seitlich.sum()), 'klemme_rad': klemme,
              'am_ziel_s': float((am_ziel & np.isfinite(raw)).sum() * KETTE_TAKT_S)}
    if seitlich.any():
        hin = (np.sign(raw[seitlich]) == np.sign(peil[seitlich])) & (np.abs(raw[seitlich]) >= W_KLEIN)
        null = np.abs(raw[seitlich]) < W_KLEIN
        weg = ~hin & ~null
        regler.update({
            'hin': float(hin.mean()), 'weg': float(weg.mean()), 'null': float(null.mean()),
            'geklemmt': float(geklemmt[seitlich].mean()),
            'weg_geklemmt': (float(geklemmt[seitlich][weg].mean()) if weg.any() else None),
            'voll': float(np.mean(np.abs(np.abs(raw[seitlich]) - RPP_DREH_RAD) <= 0.005)),
            'v_median': float(np.nanmedian(np.abs(v_raw[seitlich])))})
    # 2) Glieder der Kette
    glieder = []
    folge = [(KETTE_NAMEN[t], w[t]) for t in KETTE] + [('Basis', w_basis), ('Sollwert der Räder', w_soll)]
    for (name_o, oben), (name_u, unten) in zip(folge, folge[1:]):
        glieder.append({'von': name_o, 'nach': name_u, **glied_vergleich(oben, unten)})
    glieder.append({'von': 'Sollwert der Räder', 'nach': 'Ist der Räder (Encoder)',
                    **glied_vergleich(w_soll, w_ist)})
    glieder.append({'von': 'Ist der Räder (Encoder)', 'nach': 'Lage',
                    **glied_vergleich(w_ist, w_lage)})
    glieder.append({'von': 'Regler', 'nach': 'Lage', **glied_vergleich(raw, w_lage)})
    # 3) je Rad Soll gegen Ist
    raeder = {}
    for name, soll, ist in (('links', soll_l, ist_l), ('rechts', soll_r, ist_r)):
        m = np.isfinite(soll) & np.isfinite(ist) & (np.abs(soll) >= SOLL_MIN_RPM)
        if m.sum() < 5:
            raeder[name] = {'proben': int(m.sum())}
            continue
        q = ist[m] / soll[m]
        v = verzug(soll, ist, schwelle=SOLL_MIN_RPM)
        raeder[name] = {'proben': int(m.sum()), 'gleich': float(np.mean(q >= 0.2)),
                        'gegen': float(np.mean(q <= -0.2)), 'steht': float(np.mean(np.abs(q) < 0.2)),
                        'verhaeltnis_median': float(np.median(q)),
                        'verzug': v, 'verzug_s': v['s'] if v else None}
    # 4) Wechsel der Drehrichtung im Regler beim Drehen auf der Stelle (RPP:
    #    Vorwärtsbefehl 0; Kurven mit Vorwärtsfahrt kehren kein Rad um): die
    #    alte Richtung höchstens 2 s vorher, die neue hält mindestens zwei
    #    Befehle. Wie lange braucht jedes Glied?
    wechsel = []
    letztes, letzte_t = 0, None
    drehmodus = np.isfinite(v_raw) & (np.abs(v_raw) < 2 * DREHMODUS_V)
    for k, x in enumerate(raw):
        if not drehmodus[k]:
            letztes = 0
            continue
        if not np.isfinite(x) or abs(x) < WECHSEL_W:
            continue
        s = 1 if x > 0 else -1
        haelt = (k + 1 < len(raw) and drehmodus[k + 1] and np.isfinite(raw[k + 1])
                 and s * raw[k + 1] >= WECHSEL_W)
        if letztes and s != letztes and zeiten[k] - letzte_t <= WECHSEL_ALT_S and haelt:
            t0 = float(zeiten[k])
            wechsel.append({'t': t0, 'richtung': s, **{
                name: _erstes_erreichen(zeiten, reihe, t0, s)
                for name, reihe in (('cmd_vel', w[KETTE[-1]]), ('soll', w_soll), ('ist', w_ist),
                                    ('lage', w_lage))}})
        if letztes == 0 or s != letztes and haelt or s == letztes:
            letztes, letzte_t = s, zeiten[k]
    def zusammen(name):
        werte = [x[name] for x in wechsel if x[name] is not None]
        return {'median_s': float(np.median(werte)) if werte else None,
                'max_s': float(max(werte)) if werte else None,
                'nie': sum(1 for x in wechsel if x[name] is None)}
    wechsel_zus = {'anzahl': len(wechsel), **{n: zusammen(n) for n in ('cmd_vel', 'soll', 'ist', 'lage')}}
    for name, soll, ist in (('links', soll_l, ist_l), ('rechts', soll_r, ist_r)):
        raeder.setdefault(name, {})['wechsel'] = rad_wechsel(zeiten, soll, ist)
    # 5) Drehen vom Zielpunkt weg: welches Glied dreht zuerst falsch?
    stelle = np.isfinite(w_lage) & (np.abs(w_lage) >= DREHEN_W) & (v_lage < DREHEN_V)
    falsch = stelle & np.isfinite(peil) & (np.abs(peil) > DREH_SCHWELLE_RAD) \
        & (np.sign(w_lage) != np.sign(peil)) & ~am_ziel
    klassen = {}
    # Die Basis sendet Stopp bei Watchdog (cmd_w bleibt auf dem letzten Befehl)
    # und bei kranken Radsensoren (HOLD; motor_rpm bleibt auf der Anforderung):
    # das zählt vor Soll und Ist der Räder.
    halt_watchdog = np.where(np.isfinite(aus), aus, 0.0) >= 0.5
    halt_hold = np.where(np.isfinite(krank), krank, 0.0) >= 0.5
    pruef = [('Regler', raw), ('Fahrtor', w[KETTE[1]]), ('Glätter', w[KETTE[2]]),
             ('Kollisionsmonitor', w[KETTE[3]]), ('Basis', w_basis),
             ('Basis: Watchdog (Stopp)', halt_watchdog),
             ('Basis: Radsensoren/HOLD (Stopp gesendet)', halt_hold),
             ('Sollwert der Räder', w_soll), ('Ist der Räder', w_ist)]
    zuordnung = np.array([''] * len(zeiten), dtype=object)
    for k in np.flatnonzero(falsch):
        richtung = np.sign(peil[k])
        klasse = 'keines (nur die Lage)'
        for name, reihe in pruef:
            if reihe.dtype == bool:
                if reihe[k]:
                    klasse = name
                    break
                continue
            x = reihe[k]
            if not np.isfinite(x):
                klasse = f'{name}: ohne Daten'
                break
            if not (np.sign(x) == richtung and abs(x) >= W_KLEIN):
                klasse = name
                if name == 'Regler' and geklemmt[k]:
                    klasse = 'Regler, durch die Beschleunigungsgrenze gegen /odom'
                break
        zuordnung[k] = klasse
        klassen[klasse] = klassen.get(klasse, 0.0) + KETTE_TAKT_S
    # 6) Drehphasen auf der Stelle mit den Befehlen
    phasen = []
    k = 0
    while k < len(stelle) and len(phasen) < 12:
        if not stelle[k]:
            k += 1
            continue
        j = k
        while j < len(stelle) and stelle[j]:
            j += 1
        if zeiten[j - 1] - zeiten[k] >= 0.5:
            sl = slice(k, j)
            meist = [z for z in zuordnung[sl] if z]
            phasen.append({
                'dauer_s': float(zeiten[j - 1] - zeiten[k]),
                'drehung_grad': float(np.degrees(np.nansum(w_lage[sl]) * KETTE_TAKT_S)),
                'peil_anfang_grad': (float(np.degrees(peil[k])) if np.isfinite(peil[k]) else None),
                'regler': _median(raw[sl]), 'cmd_vel': _median(w[KETTE[-1]][sl]),
                'soll_raeder': _median(w_soll[sl]), 'ist_raeder': _median(w_ist[sl]),
                'odom': _median(w_odom[sl]),
                'geklemmt': float(np.mean(geklemmt[sl])),
                'falsch_zuerst': (max(set(meist), key=meist.count) if meist else None)})
        k = j
    dauer = float(len(zeiten) * KETTE_TAKT_S)
    return {
        'regler': regler, 'glieder': glieder, 'raeder': raeder, 'wechsel': wechsel_zus,
        'falsch_s': float(falsch.sum() * KETTE_TAKT_S),
        'seitlich_stelle_s': float((stelle & np.isfinite(peil) & ~am_ziel
                                    & (np.abs(peil) > DREH_SCHWELLE_RAD)).sum() * KETTE_TAKT_S),
        'falsch_klassen': klassen, 'phasen': phasen,
        'basis': {'proben': len(bt), 'aus_s': float(np.nansum(aus) * KETTE_TAKT_S),
                  'krank_s': float(np.nansum(krank) * KETTE_TAKT_S), 'dauer_s': dauer,
                  'je_umdrehung': je_u},
        'ohne_befehl_s': {KETTE_NAMEN[t]: float(np.isnan(w[t]).sum() * KETTE_TAKT_S) for t in KETTE},
    }


def _klemme_wirkt(klemme) -> bool:
    return klemme is not None and klemme <= KLEMME_WIRKT_BIS


def _median(reihe):
    reihe = np.asarray(reihe, dtype=float)
    reihe = reihe[np.isfinite(reihe)]
    return float(np.median(reihe)) if len(reihe) else None


def _rad_s(wert) -> str:
    return '–' if wert is None else f"{wert:+.2f}".replace('.', ',')


def kette_zeilen(k) -> list:
    if not k:
        return ['  Befehlskette: keine Fahrbefehle aufgezeichnet']
    z = ['  Befehlskette (Auswertung 3, je 0,05 s; Drehrate + links):']
    r = k['regler']
    if r.get('proben'):
        z.append(f"    Regler (RPP, /cmd_vel_nav_raw) bei Zielpunkt über 20° seitlich ({r['proben']} "
                 f"Proben): dreht zum Zielpunkt {prozent(r['hin'], 1)}, davon weg "
                 f"{prozent(r['weg'], 1)}, kein Drehbefehl {prozent(r['null'], 1)}; volle "
                 f"Drehrate 0,2 rad/s {prozent(r['voll'], 1)}; "
                 + (f"durch die Beschleunigungsgrenze gegen /odom begrenzt "
                    f"{prozent(r['geklemmt'], 1)}"
                    + (f" (unter „davon weg“: {prozent(r['weg_geklemmt'], 1)})"
                       if r.get('weg_geklemmt') is not None else '')
                    if _klemme_wirkt(r.get('klemme_rad', KLEMME_RAD))
                    else f"Beschleunigungsgrenze ±{komma(r.get('klemme_rad'), 2)} rad/s je Takt "
                         f"(kann nicht greifen)")
                 + f"; vorwärts dabei Median {komma(r['v_median'], 3)} m/s; nicht gezählt: "
                 f"Zielpunkt näher als {komma(RPP_ZIEL_NAH_M, 2)} m (RPP dreht dann auf die "
                 f"Zielrichtung) "
                 f"{komma(r['am_ziel_s'], 1)} s")
    else:
        z.append('    Regler: kein Zielpunkt über 20° seitlich')
    teile = []
    for g in k['glieder']:
        if not g.get('proben'):
            teile.append(f"{g['von']} -> {g['nach']}: –")
            continue
        teile.append(f"{g['von']} -> {g['nach']}: gleich {prozent(g['gleich'], 1)}, null "
                     f"{prozent(g['null'], 1)}, gegen {prozent(g['gegen'], 1)}, "
                     f"{verzug_text(g.get('verzug'))}")
    z.append('    Kette (Vorzeichen des Drehbefehls, wo das obere Glied dreht):')
    z.extend(f'      {t}' for t in teile)
    o = k['ohne_befehl_s']
    z.append('    Ohne Befehl (älter als 0,3 s): ' + ', '.join(f"{n} {komma(s, 1)} s" for n, s in o.items()))
    for name, rad in k['raeder'].items():
        if rad.get('proben', 0) < 5:
            z.append(f"    Rad {name}: zu wenig Proben mit Sollwert")
        else:
            z.append(f"    Rad {name} (Soll ab 3 U/min, Ist aus dem Encoder, {rad['proben']} Proben): "
                     f"gleiche Richtung {prozent(rad['gleich'], 1)}, Gegenrichtung "
                     f"{prozent(rad['gegen'], 1)}, steht {prozent(rad['steht'], 1)}; Ist/Soll Median "
                     f"{komma(rad['verhaeltnis_median'])}; {verzug_text(rad.get('verzug'))}")
        rw = rad.get('wechsel')
        if rw is not None:
            z.append(f"    Rad {name}, Richtungswechsel des Sollwerts: {rw['anzahl']}"
                     + (f"; bis das Ist mit mindestens dem halben Sollwert in der neuen Richtung "
                        f"läuft: Median {komma(rw['median_s'], 2)} s, längste {komma(rw['max_s'], 2)} s, "
                        f"nie (5 s) {rw['nie']}, Sollwert zu kurz in der neuen Richtung {rw['kurz']}, "
                        f"Rad lief schon in der neuen Richtung {rw['schon']}"
                        if rw['anzahl'] else ''))
    w = k['wechsel']
    if w['anzahl']:
        def t(x):
            return (f"Median {komma(x['median_s'], 2)} s, längste {komma(x['max_s'], 2)} s"
                    + (f", nie (5 s) {x['nie']}" if x['nie'] else ''))
        z.append(f"    Wechsel der Drehrichtung im Regler (auf der Stelle): {w['anzahl']}; bis /cmd_vel {t(w['cmd_vel'])}; "
                 f"bis Sollwert der Räder {t(w['soll'])}; bis Ist der Räder {t(w['ist'])}; bis zur "
                 f"Lage {t(w['lage'])}")
    else:
        z.append('    Wechsel der Drehrichtung im Regler (auf der Stelle): keiner')
    z.append(f"    Drehen auf der Stelle vom Zielpunkt weg (Zielpunkt über 20° seitlich, "
             f"weiter als {komma(RPP_ZIEL_NAH_M, 2)} m): "
             f"{komma(k['falsch_s'], 1)} s von {komma(k['seitlich_stelle_s'], 1)} s")
    z.append('    erstes Glied, das dabei nicht zum Zielpunkt dreht: ' + (', '.join(
        f"{n} {komma(s, 1)} s" for n, s in sorted(k['falsch_klassen'].items(),
                                                 key=lambda kv: -kv[1]))
        if k['falsch_klassen'] else 'keines (0,0 s)'))
    if not k['phasen']:
        z.append('    Drehphasen auf der Stelle ab 0,5 s: keine')
    for i, p in enumerate(k['phasen'], 1):
        z.append(f"    Phase {i}: {komma(p['dauer_s'], 1)} s, {komma(p['drehung_grad'], 0)}°; Zielpunkt "
                 f"zu Beginn {komma(p['peil_anfang_grad'], 0)}°; Median rad/s: Regler "
                 f"{_rad_s(p['regler'])}, /cmd_vel {_rad_s(p['cmd_vel'])}, Soll Räder "
                 f"{_rad_s(p['soll_raeder'])}, Ist Räder {_rad_s(p['ist_raeder'])}, /odom "
                 f"{_rad_s(p['odom'])}; begrenzt {prozent(p['geklemmt'], 1)}; zuerst falsch: "
                 f"{p['falsch_zuerst'] or '–'}")
    b = k['basis']
    z.append(f"    Basis: {b['proben']} Zustände, Watchdog (timed_out) {komma(b['aus_s'], 1)} s, "
             f"Radsensoren nicht gesund {komma(b['krank_s'], 1)} s von {komma(b['dauer_s'], 0)} s; "
             f"Encoder je Umdrehung {komma(b['je_umdrehung'], 0)}")
    return z


def weg_form(xy, kosten=None):
    """Form eines Wegs, nur relativ: Länge, Luftlinie, Knicke (Richtungsänderung
    auf 0,2 m), Umkehren, und – mit einem Kostenkartenbild zur Planzeit – der
    Abstand der Wegpunkte zur nächsten tödlichen Zelle."""
    if xy is None or len(xy) < 3:
        return None
    seg = np.hypot(np.diff(xy[:, 0]), np.diff(xy[:, 1]))
    bogen = np.concatenate([[0.0], np.cumsum(seg)])
    knicke = []
    for i in range(len(xy)):
        j = int(np.searchsorted(bogen, bogen[i] + 0.1))
        k = int(np.searchsorted(bogen, bogen[i] + 0.2))
        if k >= len(xy):
            break
        h1 = math.atan2(xy[j, 1] - xy[i, 1], xy[j, 0] - xy[i, 0])
        h2 = math.atan2(xy[k, 1] - xy[j, 1], xy[k, 0] - xy[j, 0])
        knicke.append(abs(float(winkel_norm(h2 - h1))))
    knicke = np.array(knicke) if knicke else np.zeros(1)
    ueber45 = knicke > math.radians(45)
    form = {'laenge_m': float(bogen[-1]),
            'luftlinie_m': float(math.hypot(xy[-1, 0] - xy[0, 0], xy[-1, 1] - xy[0, 1])),
            'knick_max_grad': float(np.degrees(knicke.max())),
            'knicke_45': int(np.sum(ueber45[1:] & ~ueber45[:-1]) + (1 if ueber45[0] else 0)),
            'umkehren': int(np.sum(knicke > math.radians(120)) > 0)}
    if kosten is not None:
        try:
            from scipy.ndimage import distance_transform_edt
            feld = distance_transform_edt(kosten.feld != KOSTEN_TOEDLICH) * kosten.aufloesung
            mx, my, drin = kosten.zellen(xy)
            werte = feld[my[drin], mx[drin]]
            if len(werte):
                form['hindernis_median_m'] = float(np.median(werte))
                form['hindernis_min_m'] = float(np.min(werte))
                form['in_polsterung_anteil'] = float(np.mean(kosten.feld[my[drin], mx[drin]] >= 50))
        except ImportError:
            pass
    return form


def weg_zeile(w) -> str:
    if not w:
        return '  Form des Wegs: –'
    z = (f"  Form des Wegs: {komma(w['laenge_m'])} m lang (Luftlinie {komma(w['luftlinie_m'])} m), "
         f"stärkster Knick {komma(w['knick_max_grad'], 0)}° auf 0,2 m, Knicke über 45°: "
         f"{w['knicke_45']}, Umkehr über 120°: {'ja' if w['umkehren'] else 'nein'}")
    if 'hindernis_median_m' in w:
        z += (f"; Abstand zur nächsten tödlichen Zelle (Kostenkarte zur Planzeit): Median "
              f"{komma(w['hindernis_median_m'])} m, kleinster {komma(w['hindernis_min_m'])} m, "
              f"Wegpunkte in der Polsterung (Kosten ab 50) {prozent(w['in_polsterung_anteil'], 1)}")
    return z


def bahn_zeilen(b) -> list:
    if b and b.get('kein_eigener_weg'):
        # K-6k: ohne eigenen Weg rechneten Bahn und Ziel mit dem Weg der vorigen Fahrt
        return ['  Bahn und Ziel: kein eigener Weg in dieser Fahrt (der Weg einer früheren '
                'Fahrt zählt nicht; Abstände zum Weg und zum Ziel nicht berechnet)']
    if not b:
        return ['  Bahn: zu wenig Daten']
    z = [f"  Bahn: Abstand zum Weg Median {komma(b['weg_median_cm'], 1)} cm, 95 % "
         f"{komma(b['weg_95_cm'], 1)} cm, höchstens {komma(b['weg_max_cm'], 1)} cm; dem Ziel am "
         f"nächsten {komma(b['ziel_naechst_cm'], 0)} cm; näher als 0,4 m {b['ziel_04_eintritte']}-mal "
         f"gekommen ({komma(b['ziel_04_s'], 0)} s), näher als 0,15 m {b['ziel_tol_eintritte']}-mal; "
         f"am Ende {komma(b['ende_ziel_cm'], 0)} cm vom Ziel, Blick "
         f"{komma(b['ende_gier_grad'], 0)}° neben der Zielrichtung"]
    if (b.get('ohne_weg_s') or 0.0) >= BAHN_TAKT_S:
        z[0] += (f"; die ersten {komma(b['ohne_weg_s'], 1)} s der Fahrt ohne eigenen Weg "
                 f"zählen nicht")
    teile = []
    for x in b['bereiche']:
        teile.append(f"{x['name']}: {komma(x['drehen_grad'], 0)}° in {komma(x['drehen_s'], 0)} s "
                     f"von {komma(x['zeit_s'], 0)} s, Zielpunkt hinten "
                     f"{prozent(x['hinten_anteil'] or 0, 1) if x['hinten_anteil'] is not None else '–'}")
    z.append('  Drehen auf der Stelle nach Abstand zum Ziel (aus der Lage): ' + '; '.join(teile))
    if b.get('gegen_weg_anteil') is not None:
        z.append(f"  Blick mehr als 90° gegen die Richtung des Wegs (an der nächsten Stelle): "
                 f"{prozent(b['gegen_weg_anteil'], 1)} der Zeit")
    if b.get('phasen'):
        z.append(f"  Drehphasen auf der Stelle (ab 0,5 s): {b['phasen']}, je Phase Median "
                 f"{komma(b['phase_median_grad'], 0)}°, längste {komma(b['phase_max_grad'], 0)}°; "
                 f"Zielpunkt zu Beginn Median {komma(b['phase_anfang_peil_median_grad'], 0)}° neben "
                 f"dem Blick, {b['phasen_anfang_hinten']}-mal hinter Amadeus")
        for i, p in enumerate(b.get('phasen_einzeln') or [], 1):
            z.append(f"    Phase {i}: {komma(p['dauer_s'], 1)} s, {komma(p['drehung_grad'], 0)}° "
                     f"(+ links); Zielpunkt 1 s vorher {komma(p['peil_vorher_grad'], 0)}°, zu Beginn "
                     f"{komma(p['peil_anfang_grad'], 0)}°; Weg {komma(p['weg_abstand_cm'], 0)} cm "
                     f"daneben, Richtung des Wegs {komma(p['weg_richtung_grad'], 0)}° zum Blick; "
                     f"Ziel {komma(p['ziel_m'])} m entfernt")
    z.append(f"  Beim Drehen auf der Stelle mit Zielpunkt über 20° seitlich ({b['seitlich_proben']} "
             f"Proben) dreht Amadeus zum Zielpunkt hin: "
             f"{prozent(b['zum_zielpunkt_hin'] or 0, 1) if b['zum_zielpunkt_hin'] is not None else '–'}"
             f"; Zielpunkt sprang über 90°: {b['zielpunkt_spruenge']}-mal")
    o = b.get('odometrie')
    if o:
        z.append(f"  Drehrate der Odometrie (/odom) gegen die Lage: Vorzeichen gleich "
                 f"{prozent(o['vorzeichen_gleich'], 1)}, Verhältnis {komma(o['verhaeltnis'])}, "
                 f"Verzug {komma(o['verzug_s'])} s (Übereinstimmung {komma(o['korrelation'])})")
    return z


def passung_je_zustand(pass_werte, zustaende, start=-math.inf, ende=math.inf):
    """Mediane der Passung und der neuen Punkte je Bewegungszustand."""
    werte = {'stehen': [], 'drehen': [], 'fahren': []}
    neu = {'stehen': [], 'drehen': [], 'fahren': []}
    for (t, med, n_neu), zs in zip(pass_werte, zustaende):
        if start <= t <= ende and zs in werte:
            if med is not None:
                werte[zs].append(med)
            neu[zs].append(n_neu)
    return {**{f'{k}_cm': (float(np.median(v)) * 100 if v else None) for k, v in werte.items()},
            **{f'neu_{k}': (float(np.median(v)) if v else None) for k, v in neu.items()},
            **{f'scans_{k}': len(v) for k, v in neu.items()}}


def passung_zeile(p) -> str:
    return (f"stehen {komma(p['stehen_cm'], 1)} cm, drehen {komma(p['drehen_cm'], 1)} cm, "
            f"fahren {komma(p['fahren_cm'], 1)} cm; neue Punkte je Scan (über 10 cm von der "
            f"Karte, bis 2,5 m): stehen {komma(p['neu_stehen'], 0)}, drehen "
            f"{komma(p['neu_drehen'], 0)}, fahren {komma(p['neu_fahren'], 0)}")


# --- Bericht ----------------------------------------------------------------

# --- Auswertung 4: Stand an Hindernissen, Passung über die Zeit, „kein Weg“ ----
#
# Fragen nach K-6j (11.12.2026): Wie stand Amadeus, als der Regler an der
# Küchentür „collision ahead“ meldete? Ab wann passte der Laser nicht mehr zur
# Karte (Versetzen von Hand), und wie gut passt er in guten Fahrten? War die
# Kostenkarte bei „kein Weg“ wirklich zu, und lag es an der Karte oder an
# Lasermarken? Alles nur aus der Aufzeichnung; Abstände im Rahmen von Amadeus,
# keine Lagen auf der Karte.

# Gepolsterte Kontur der lokalen Kostenkarte (nav2_params_real.yaml: footprint
# x -0,11..0,31, y ±0,23, footprint_padding 0,02): hinten, vorn, halbe Breite [m]
KONTUR_RECHTECK = (-0.13, 0.33, 0.25)
SAUM_M = 0.05              # eine Zelle der lokalen Kostenkarte (resolution 0,05)
# StopVorne (kollisionsmonitor_raumfahrt.yaml): x von, bis, halbe Breite [m]; hält ab 4 Punkten
HALTEBEREICH = (0.31, 0.43, 0.25)
HALT_AB_PUNKTEN = 4
DURCHGANG_BIS_M = 0.30     # seitlicher Abstand je Seite, bis zu dem es als Durchgang zählt
STAND_ENDE_S = 1.0         # „am Ende“: Zählwerte über die letzte Sekunde der Fahrt
TREFFER_FENSTER_S = 2.0    # gleitendes Mittel der Wandtrefferquote
PAUSE_AB_S = 2.0           # Pausen zwischen Fahrten erst ab dieser Dauer berichten
PAUSE_RAND_S = (0.5, 0.2)  # so viel am Anfang und am Ende einer Pause zählt nicht mit
PLAN_TOLERANZ_M = 0.3      # GridBased tolerance (nav2_params_real.yaml)
PLANER_RADIUS_M = 0.28     # global_costmap robot_radius
# Nav2 macht aus robot_radius ein 16-Eck; gesperrt (253, im Bild 99) ist eine
# Zelle bis zum Inkreis dieses Vielecks von der nächsten tödlichen Zellmitte
PLANER_INKREIS_M = PLANER_RADIUS_M * math.cos(math.pi / 16)
START_GRENZE = 0.85        # minimum_endpoint_ratio des Starts (localization_guard)
OHNE_BEFEHL_UM_S = 0.5     # so nah an einem Fahrbefehl ≠ 0 zählt Bewegung nicht als „ohne Befehl“
NAVFN_PAAR_S = 0.5         # NavFn-Fehlerzeile so kurz vor dem „kein Weg“ gehört dazu
SPERRE_MARKEN_UM_M = 0.30  # Marken bis so weit vom Rand der Sperre zählen als Ursache
ORTE = ('Seite', 'Vorderecke', 'vorn', 'Heckecke', 'hinten')
# „kein Weg“ des Planers: Humble „… failed to generate a valid path to (x, y)“,
# Jazzy „… failed to plan from (x, y) to (x, y): …“; das Ziel ist das letzte Zahlenpaar
KEIN_WEG_TEXTE = ('failed to generate a valid path to', 'failed to plan from')
LOG_MUSTER = (('kollision', 'detected collision ahead'),
              ('geduld', 'Controller patience exceeded'),
              ('kein_weg', KEIN_WEG_TEXTE),
              ('navfn', 'legal potential was found'),
              ('halt', 'Robot to stop due to'))
# Was Amadeus selbst behebt (KONZEPT 10.42), aus den Zeilen von Fahrtor und
# Missionsdienst. Eine Raumfahrt aus der App besteht seitdem oft aus mehreren
# Fahrten von Nav2; ihre Nummer steht in der Zeile vor dem Losfahren.
SELBST_MUSTER = (('sensorhalte', 'Sensorpruefung haelt an:'),
                 ('sensor_weiter', 'Sensoren wieder gesund: Die laufende'),
                 ('sperre_geloest', 'HWT-Sperre ohne Erkunder geloest'),
                 ('weiter', 'Raumfahrt geht von selbst weiter ('),
                 ('gedreht', 'beginnt (Fenster'),
                 ('vorgefahren', 'beginnt gerade vorwaerts'))
WARTET_GRUND = re.compile(r'Raumfahrt wartet im Stand \(Grund (\w+)')
WEITER_VERSUCH = re.compile(r'Raumfahrt geht von selbst weiter \(Versuch (\d+)\)')
# INFO-Zeilen, die mitgelesen werden
LOG_INFO = ('Robot to stop due to', 'Raumfahrt geht von selbst weiter',
            'HWT-Sperre ohne Erkunder geloest')
WAECHTER = 'localization_guard'
ZIEL_IM_TEXT = re.compile(r'\((-?\d+(?:\.\d+)?), (-?\d+(?:\.\d+)?)\)')


def _ort(x: float, y: float, rechteck=KONTUR_RECHTECK) -> int:
    xh, xv, hb = rechteck
    if x > xv:
        return 2 if abs(y) <= hb else 1
    if x < xh:
        return 4 if abs(y) <= hb else 3
    return 0


def kontur_abstand(punkte, rechteck=KONTUR_RECHTECK, halt=HALTEBEREICH) -> tuple:
    """Laserpunkte im Rahmen von Amadeus gegen die gepolsterte Kontur.

    Liefert (links, ort, x, rechts, ort, x, seite_links, seite_rechts, vorn,
    in_kontur, im_saum, im_haltebereich): je Seite (y >= 0 links) den kleinsten
    Abstand eines Punkts außerhalb der Kontur, wo er liegt (ORTE) und wie weit
    vor der Achse; ``seite_*`` nur Punkte neben dem Aufbau (Breite eines
    Durchgangs); ``vorn`` gerade voraus; dazu Zählwerte. Fehlendes ist nan.
    """
    nan = math.nan
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    if len(p) == 0:
        return (nan, -1, nan, nan, -1, nan, nan, nan, nan, 0, 0, 0)
    xh, xv, hb = rechteck
    x, y = p[:, 0], p[:, 1]
    dx = np.maximum(np.maximum(xh - x, x - xv), 0.0)
    dy = np.maximum(np.abs(y) - hb, 0.0)
    d = np.hypot(dx, dy)
    innen = d <= 0.0
    aus = []
    for seite in (y >= 0, y < 0):
        wahl = np.flatnonzero(seite & ~innen)
        if len(wahl):
            i = int(wahl[np.argmin(d[wahl])])
            aus += [float(d[i]), _ort(x[i], y[i], rechteck), float(x[i])]
        else:
            aus += [nan, -1, nan]
    for seite in (y >= 0, y < 0):
        neben = seite & (x >= xh) & (x <= xv) & (np.abs(y) > hb)
        aus.append(float(np.min(np.abs(y[neben]) - hb)) if neben.any() else nan)
    davor = (x > xv) & (np.abs(y) <= hb)
    aus.append(float(np.min(x[davor] - xv)) if davor.any() else nan)
    aus += [int(innen.sum()), int(((d > 0.0) & (d <= SAUM_M)).sum()),
            int(((x >= halt[0]) & (x <= halt[1]) & (np.abs(y) <= halt[2])).sum())]
    return tuple(aus)


STAND_SPALTEN = ('t', 'links', 'ort_l', 'x_l', 'rechts', 'ort_r', 'x_r', 'seite_l', 'seite_r',
                 'vorn', 'kontur', 'saum', 'halt')


def stand_feld(zeilen) -> dict:
    """Liste von (t,) + kontur_abstand(...) als Spalten."""
    a = np.asarray(zeilen, dtype=float).reshape(-1, len(STAND_SPALTEN))
    ordnung = np.argsort(a[:, 0], kind='stable')
    return {name: a[ordnung, i] for i, name in enumerate(STAND_SPALTEN)}


def _seite(st, i, seite):
    k = 'l' if seite == 'links' else 'r'
    d = st[seite][i]
    if not math.isfinite(d):
        return None
    return {'abstand_m': float(d), 'ort': ORTE[int(st['ort_' + k][i])],
            'vor_achse_m': float(st['x_' + k][i])}


def stand_auswerten(st, start, ende) -> dict | None:
    """Stand an Hindernissen in einer Fahrt: am Ende, an der engsten Stelle,
    kleinster Abstand, und wie lange Punkte in Kontur, Saum und Haltebereich lagen."""
    if st is None or len(st['t']) == 0:
        return None
    t = st['t']
    wahl = np.flatnonzero((t >= start) & (t <= ende))
    if len(wahl) < 2:
        return None
    takt = float(np.median(np.diff(t[wahl])))
    letzter = int(wahl[-1])
    zuletzt = wahl[t[wahl] >= t[letzter] - STAND_ENDE_S]
    aus = {'ende': {'links': _seite(st, letzter, 'links'), 'rechts': _seite(st, letzter, 'rechts'),
                    'vorn_m': float(st['vorn'][letzter]) if math.isfinite(st['vorn'][letzter]) else None,
                    'in_kontur': int(np.max(st['kontur'][zuletzt])),
                    'im_saum': int(np.max(st['saum'][zuletzt])),
                    'halt': int(np.max(st['halt'][zuletzt]))},
           'saum_s': float(np.sum(st['saum'][wahl] > 0) * takt),
           'kontur_s': float(np.sum(st['kontur'][wahl] > 0) * takt),
           'halt_s': float(np.sum(st['halt'][wahl] >= HALT_AB_PUNKTEN) * takt),
           'engste': None, 'kleinster': None}
    beide = wahl[np.isfinite(st['seite_l'][wahl]) & np.isfinite(st['seite_r'][wahl])]
    beide = beide[(st['seite_l'][beide] <= DURCHGANG_BIS_M) & (st['seite_r'][beide] <= DURCHGANG_BIS_M)]
    if len(beide):
        i = int(beide[np.argmin(st['seite_l'][beide] + st['seite_r'][beide])])
        aus['engste'] = {'links_m': float(st['seite_l'][i]), 'rechts_m': float(st['seite_r'][i]),
                         'breite_m': float(st['seite_l'][i] + st['seite_r'][i]
                                           + 2 * KONTUR_RECHTECK[2]),
                         'nach_s': float(t[i] - start), 'scans': int(len(beide))}
    nah = np.fmin(st['links'][wahl], st['rechts'][wahl])
    if np.isfinite(nah).any():
        i = int(wahl[np.nanargmin(nah)])
        # nan-sicher: fehlt eine Seite (kein Punkt in Reichweite), zählt die andere
        seite = ('rechts' if not math.isfinite(st['links'][i])
                 or st['rechts'][i] < st['links'][i] else 'links')
        aus['kleinster'] = dict(_seite(st, i, seite), seite=seite, nach_s=float(t[i] - start))
    return aus


def treffer_auswerten(tr_t, tr_q, start, ende, fenster=TREFFER_FENSTER_S) -> dict | None:
    """Wandtrefferquote in einem Zeitraum: Anteil aller gültigen Laserpunkte,
    die höchstens 15 cm von einer belegten Kartenzelle liegen (Punkte außerhalb
    der Karte zählen als Fehltreffer, wie beim Vollscan-Abgleich). Median,
    5-%-Wert, das schlechteste gleitende Mittel über ``fenster`` und wie lange
    dieses Mittel unter der Grenze des Starts (START_GRENZE) lag."""
    wahl = (tr_t >= start) & (tr_t <= ende)
    t, q = tr_t[wahl], tr_q[wahl]
    if len(q) < 5:
        return None
    takt = float(np.median(np.diff(t)))
    n = max(1, int(round(fenster / takt))) if takt > 0 else 1
    if len(q) >= n:
        gleitend, zeit = np.convolve(q, np.ones(n) / n, mode='valid'), t[n - 1:]
    else:
        gleitend, zeit = np.array([q.mean()]), t[-1:]
    unter = gleitend < START_GRENZE
    return {'scans': int(len(q)), 'median': float(np.median(q)),
            'p05': float(np.percentile(q, 5)), 'schlechteste': float(gleitend.min()),
            'unter_s': float(unter.sum() * takt),
            'erst_nach_s': float(zeit[np.argmax(unter)] - t[0]) if unter.any() else None}


def wandtreffer(punkte_karte, karte: KartenAbstand) -> float | None:
    """Anteil der Laserpunkte höchstens 15 cm von einer belegten Kartenzelle.
    Punkte außerhalb der Karte zählen als Fehltreffer und bleiben im Nenner,
    wie in global_scan_matcher.MapScorer.score. None unter 20 Punkten."""
    if len(punkte_karte) < 20:
        return None
    d = np.nan_to_num(karte.abstand(punkte_karte), nan=np.inf)
    return float(np.mean(d <= WAND_TREFFER_BIS_M))


def bewegung_ohne_befehl(t, v, w, befehl_t, start, ende, um_s=OHNE_BEFEHL_UM_S) -> dict | None:
    """Weg und Drehung laut Odometrie, nur aus Abtastwerten über dem Totband
    (STEHEN_V, STEHEN_W; Rauschen und Restfehler des Kreisels zählen nicht)
    und nur, wo im Umkreis von ``um_s`` kein Fahrbefehl ≠ 0 lag: von Hand
    gedreht oder geschoben. Reines Verschieben mit stehenden Rädern sieht die
    Odometrie nicht. ``erst_t``/``letzt_t``: Zeit des ersten und letzten
    solchen Abtastwerts (None ohne Bewegung; K-6k: der Zeitpunkt fehlte)."""
    t, v, w = (np.asarray(a, dtype=float) for a in (t, v, w))
    wahl = (t >= start) & (t <= ende)
    t, v, w = t[wahl], v[wahl], w[wahl]
    if len(t) < 2:
        return None
    dt = np.minimum(np.diff(t), 0.5)
    t, v, w = t[:-1], v[:-1], w[:-1]
    b = np.sort(np.asarray(befehl_t, dtype=float))
    if len(b):
        k = np.searchsorted(b, t)
        davor = np.abs(t - b[np.clip(k - 1, 0, len(b) - 1)])
        danach = np.abs(b[np.clip(k, 0, len(b) - 1)] - t)
        ruhig = np.minimum(davor, danach) > um_s
    else:
        ruhig = np.ones(len(t), dtype=bool)
    fahrt = (np.abs(v) >= STEHEN_V) & ruhig
    dreht = (np.abs(w) >= STEHEN_W) & ruhig
    bewegt = t[fahrt | dreht]
    return {'weg_m': float(np.sum(np.abs(v[fahrt]) * dt[fahrt])),
            'drehung_grad': float(np.degrees(np.sum(np.abs(w[dreht]) * dt[dreht]))),
            'dauer_s': float(dt[fahrt | dreht].sum()),
            'erst_t': float(bewegt[0]) if len(bewegt) else None,
            'letzt_t': float(bewegt[-1]) if len(bewegt) else None}


def _zelle_rund(bild: Gitter, xy):
    """Zelle wie NavfnPlanner::worldToMap (Humble): gerundet, nicht
    abgeschnitten wie in der Kostenkarte selbst. None außerhalb."""
    mx = int(math.floor((xy[0] - bild.ox) / bild.aufloesung + 0.5))
    my = int(math.floor((xy[1] - bild.oy) / bild.aufloesung + 0.5))
    return (mx, my) if 0 <= mx < bild.breite and 0 <= my < bild.hoehe else None


def _zielzellen(bild: Gitter, ziel, toleranz=PLAN_TOLERANZ_M) -> list:
    """Zellen, die NavFn um das Ziel probiert: ein Quadrat ± Toleranz in
    Schritten der Auflösung, jede Probe gerundet."""
    n = int(math.floor(2 * toleranz / bild.aufloesung + 1e-9)) + 1
    zellen = set()
    for iy in range(n):
        for ix in range(n):
            z = _zelle_rund(bild, (ziel[0] - toleranz + ix * bild.aufloesung,
                                   ziel[1] - toleranz + iy * bild.aufloesung))
            if z is not None:
                zellen.add(z)
    return sorted(zellen)


def _verbindung(frei, bild: Gitter, lage, ziel):
    """(Klasse, Nummernfeld der freien Bereiche, Nummern am Start, Zielzellen).

    Wie NavFn (Humble) rechnet: Die Zelle von Amadeus wird freigesetzt, die
    Ausbreitung beginnt bei ihren vier Nachbarn und läuft über freie Zellen
    (Kosten unter 253, nicht unbekannt) mit vier Nachbarn; das Ziel gilt als
    erreicht, wenn eine der Zielzellen ein Potential hat."""
    from scipy.ndimage import label
    marken, _ = label(frei)                    # 4er-Nachbarschaft
    start = _zelle_rund(bild, lage[:2])
    ziele = _zielzellen(bild, ziel)
    am_start = set()
    if start is not None:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = start[0] + dx, start[1] + dy
            if 0 <= x < bild.breite and 0 <= y < bild.hoehe and frei[y, x]:
                am_start.add(int(marken[y, x]))
    am_ziel = {int(marken[y, x]) for x, y in ziele if frei[y, x]}
    if start is not None and start in ziele and (am_start or frei[start[1], start[0]]):
        klasse = 'verbunden'                   # Amadeus steht schon in der Toleranz
    elif not am_ziel:
        klasse = 'Ziel gesperrt'
    elif not am_start:
        klasse = 'Start gesperrt'
    elif am_start & am_ziel:
        klasse = 'verbunden'
    else:
        klasse = 'getrennt'
    return klasse, marken, am_start, ziele


def kein_weg_befund(bild: Gitter, abstand: KartenAbstand, lage, ziel) -> dict:
    """Ein „kein Weg“ des Planers gegen ein Kostenkartenbild.

    ``bild``: verbunden (die Kostenkarte war offen, der Planer scheiterte
    trotzdem), getrennt, Start gesperrt, Ziel gesperrt. ``karte``: dasselbe für
    die gespeicherte Karte allein, gepolstert wie die Kostenkarte (Inkreis des
    Planerradius, unbekannt gesperrt). War die Karte allein offen, sperrten
    Marken des Lasers. Gesucht wird dann **die Sperre, die Amadeus vom Rest
    trennt**: zusammenhängende Stücke aus Zellen, die laut Karte frei und im
    Bild gesperrt sind und die sowohl an den Bereich von Amadeus als auch an
    einen anderen freien Bereich grenzen (ein Streifen vor einer Wand, die
    der Laser eine Zelle versetzt sieht, grenzt nur an einen Bereich und
    zählt nicht). ``sperre_m``: Abstand dieser Stücke zu Amadeus;
    ``marken_karte_m``: Abstand der tödlichen Zellen dort zur Karte.
    """
    try:
        from scipy.ndimage import binary_dilation, distance_transform_edt, label
    except ImportError:
        return {'bild': 'nicht berechnet (scipy fehlt)'}
    frei = (bild.feld >= 0) & (bild.feld < KOSTEN_SPERRE[0])
    klasse, marken, am_start, ziele = _verbindung(frei, bild, lage, ziel)
    aus = {'bild': klasse}
    karte = abstand.karte
    gleich = (karte.feld.shape == bild.feld.shape and abs(karte.aufloesung - bild.aufloesung) < 1e-6
              and abs(karte.ox - bild.ox) < 1e-6 and abs(karte.oy - bild.oy) < 1e-6)
    if klasse == 'verbunden' or not gleich:
        if not gleich:
            aus['karte'] = 'nicht vergleichbar (anderes Raster)'
        return aus
    frei_k = (karte.feld >= 0) & (karte.feld < KARTE_BELEGT) & (abstand.feld > PLANER_INKREIS_M)
    aus['karte'] = _verbindung(frei_k, bild, lage, ziel)[0]
    if aus['karte'] != 'verbunden':
        return aus
    acht = np.ones((3, 3), dtype=bool)
    zu = frei_k & ~frei                         # laut Karte frei, im Bild gesperrt
    stuecke, _ = label(zu, structure=acht)
    bereich = np.isin(marken, list(am_start)) if am_start else np.zeros(frei.shape, dtype=bool)
    start = _zelle_rund(bild, lage[:2])
    if start is not None:
        bereich[start[1], start[0]] = True
    kandidaten = set(np.unique(stuecke[binary_dilation(bereich, structure=acht) & zu]).tolist()) - {0}
    if klasse == 'Ziel gesperrt':               # die Sperre liegt am Ziel
        kandidaten = {int(stuecke[y, x]) for x, y in ziele if zu[y, x]}
    trennend = np.zeros(frei.shape, dtype=bool)
    for nr in sorted(kandidaten):
        stueck = stuecke == nr
        if klasse != 'Ziel gesperrt':
            nachbarn = set(np.unique(marken[binary_dilation(stueck, structure=acht) & frei]).tolist())
            if not (nachbarn - am_start - {0}):
                continue                        # grenzt nur an den Bereich von Amadeus
        trennend |= stueck
    if not trennend.any():
        return aus
    ty, tx = np.nonzero(trennend)
    mitte = bild.mitte(tx, ty)
    aus['sperre_m'] = float(np.min(np.hypot(mitte[:, 0] - lage[0], mitte[:, 1] - lage[1])))
    marke = (bild.feld >= KOSTEN_TOEDLICH) & (karte.feld < KARTE_BELEGT)
    nah = marke & (distance_transform_edt(~trennend) * bild.aufloesung <= SPERRE_MARKEN_UM_M)
    if nah.any():
        aus['marken'] = int(nah.sum())
        aus['marken_karte_m'] = float(np.median(abstand.feld[nah]))
        aus['marken_karte_max_m'] = float(np.max(abstand.feld[nah]))
    return aus


# Grenzen des Wächters und des Starts für einen Vollscan-Treffer
# (localization_guard.py, global_scan_localizer.py)
VOLLSCAN_GRENZEN = {'minimum_score': 0.85, 'minimum_endpoint_ratio': 0.85,
                    'minimum_score_ratio': 1.15}
VOLLSCAN_EINIG = {'maximum_position_error_m': 0.20, 'maximum_yaw_error_rad': math.radians(8.0)}
VOLLSCAN_PUNKTE = 400          # minimum_scan_points
VOLLSCAN_ABSTAND_S = 2.0       # retry_interval_s: zweiter Scan so viel früher
VOLLSCAN_SUCHFENSTER_S = 0.6   # Scan höchstens so weit vom gewünschten Zeitpunkt
VOLLSCAN_FREIRAUM_M = 0.40     # global_scan_matcher.ROBOT_CLEARANCE_M


def vollscan_suche(karte: Gitter, scans, laser_in_basis, lage, speicher=None) -> dict:
    """Die globale Suche des Starts (global_scan_matcher) auf aufgezeichneten
    Scans im Stand nachgerechnet. ``scans``: ein oder zwei Punktwolken im
    Laserrahmen (zeitlich geordnet, die letzte zählt für den Treffer). Wie
    beim Start gilt „eindeutig“ nur, wenn jeder Scan die Grenzen hält und zwei
    Scans dieselbe Lage liefern; mit nur einem Scan steht das dabei.
    ``abstand_m`` ist der Abstand des Treffers zur Lage, die Amadeus auf der
    Karte hatte (die gefundene Lage selbst bleibt intern); er ist nur bei
    „eindeutig“ als Versatz lesbar. ``freiraum_m``: Freiraum der Karte an der
    geglaubten Lage; unter 0,40 m lässt die Suche diese Stelle gar nicht zu.
    ``freiraum_treffer_m``: derselbe Freiraum am Treffer (nach einem Versetzen
    sagt die geglaubte Lage nichts über den wahren Ort). ``je_scan``: Werte
    und Urteil jedes Scans; „nicht eindeutig“ mit bestandenen Werten des
    letzten Scans heißt, ein früherer bestand nicht (K-6k)."""
    try:
        from robot_navigation.global_scan_matcher import (
            MapScorer, result_is_accepted, scan_candidates_consistent, search_global_pose)
    except ImportError:
        return {'fehlt': 'robot_navigation nicht geladen'}
    speicher = speicher if speicher is not None else {}
    try:
        if 'scorer' not in speicher:
            speicher['scorer'] = MapScorer(karte.feld, karte.aufloesung, karte.ox, karte.oy)
        scorer = speicher['scorer']
        beste, angenommen, je_scan = [], [], []
        for punkte in scans:
            punkte = np.asarray(punkte, dtype=np.float64)
            if len(punkte) < VOLLSCAN_PUNKTE:
                return {'fehlt': f'nur {len(punkte)} Scanpunkte'}
            ergebnis = search_global_pose(
                scorer, punkte, laser_translation_x=float(laser_in_basis[0]),
                laser_translation_y=float(laser_in_basis[1]),
                laser_yaw_rad=float(laser_in_basis[2]))
            angenommen.append(bool(result_is_accepted(ergebnis, **VOLLSCAN_GRENZEN)[0]))
            beste.append(ergebnis.best)
            je_scan.append({'wertung': float(ergebnis.best.score),
                            'treffer': float(ergebnis.best.endpoint_within_0_15_m_ratio),
                            'bestenabstand': float(ergebnis.score_ratio),
                            'bestanden': angenommen[-1]})
        einig = (bool(scan_candidates_consistent(beste[0], beste[1], **VOLLSCAN_EINIG))
                 if len(beste) == 2 else None)

        def freiraum_an(x, y):
            zeilen, spalten, drin = scorer.world_to_grid_arrays(
                np.array([float(x)]), np.array([float(y)]))
            return float(scorer.clearance[zeilen[0], spalten[0]]) if drin[0] else None
        freiraum = freiraum_an(lage[0], lage[1])
        freiraum_treffer = freiraum_an(beste[-1].x_m, beste[-1].y_m)
    except (ValueError, RuntimeError) as fehler:
        return {'fehlt': ohne_zahlen(str(fehler))}
    bester = beste[-1]
    return {'scans': len(beste), 'einig': einig,
            'eindeutig': bool(all(angenommen) and einig is not False),
            'wertung': float(bester.score),
            'treffer': float(bester.endpoint_within_0_15_m_ratio),
            'bestenabstand': float(ergebnis.score_ratio),
            'abstand_m': float(math.hypot(bester.x_m - lage[0], bester.y_m - lage[1])),
            'winkel_grad': float(abs(math.degrees(winkel_norm(bester.yaw_rad - lage[2])))),
            'freiraum_m': freiraum, 'freiraum_treffer_m': freiraum_treffer,
            'je_scan': je_scan}


def vollscan_text(v) -> str:
    if not v:
        return 'kein Scan im Stand'
    if v.get('fehlt'):
        return f"nicht berechnet ({v['fehlt']})"
    wie = ('zwei Scans einig' if v['einig'] else 'zwei Scans NICHT einig' if v['einig'] is False
           else 'nur ein Scan, der Start verlangt zwei einige')

    def werte_text(s):
        return (f"Wertung {komma(s['wertung'])}, Wandtrefferquote {prozent(s['treffer'], 1)}, "
                f"Bestenabstand {komma(s['bestenabstand'])}")
    je_scan = v.get('je_scan') or []
    if len(je_scan) >= 2:
        # beide Scans: „nicht eindeutig“ kann am früheren Scan liegen (K-6k)
        werte = '; '.join(
            f"Scan {i} ({'2 s früher' if i < len(je_scan) else 'zuletzt'}): {werte_text(s)} – "
            f"{'bestanden' if s['bestanden'] else 'NICHT bestanden'}"
            for i, s in enumerate(je_scan, 1))
    else:
        werte = werte_text(v)
    werte += f"; verlangt 0,85 / 85 % / 1,15; {wie}"
    wo = f"{komma(v['abstand_m'] * 100, 0)} cm und {komma(v['winkel_grad'], 0)}°"
    text = (f"eindeutig ({werte}), Treffer {wo} neben der Lage auf der Karte" if v['eindeutig'] else
            f"NICHT eindeutig ({werte}); bester Kandidat {wo} neben der Lage auf der Karte – "
            f"nicht als Versatz lesbar")
    raum = []
    if v.get('freiraum_m') is not None:
        teil = f"an der geglaubten Lage {komma(v['freiraum_m'] * 100, 0)} cm"
        if v['freiraum_m'] < VOLLSCAN_FREIRAUM_M:
            # gilt nur für die geglaubte Lage; nach einem Versetzen nicht für den wahren Ort
            teil += (f" (unter {komma(VOLLSCAN_FREIRAUM_M * 100, 0)} cm: Die Suche lässt diese "
                     f"Stelle nicht zu – steht Amadeus wirklich dort, findet sie ihn dort nicht)")
        raum.append(teil)
    if v.get('freiraum_treffer_m') is not None:
        raum.append(f"{'am Treffer' if v['eindeutig'] else 'am besten Kandidaten'} "
                    f"{komma(v['freiraum_treffer_m'] * 100, 0)} cm")
    if raum:
        text += '; Freiraum der Karte ' + ', '.join(raum)
    return text


def kein_weg_zusammen(befunde) -> dict:
    """Befunde am Bild vor und am Bild nach einem „kein Weg“ (die Kostenkarte
    wird nur einmal je Sekunde veröffentlicht): „verbunden“ gilt nur, wenn
    beide Bilder offen waren; sonst zählt das Bild mit der Sperre, und
    ``wechselt`` hält fest, dass das andere offen war."""
    zu = [b for b in befunde if b.get('bild') != 'verbunden']
    if not zu:
        return dict(befunde[0], bilder=len(befunde))
    return dict(zu[0], bilder=len(befunde), wechselt=len(zu) < len(befunde))


FEHLER_AUSWERTUNG_4 = []      # (Funktion, Fehlertext) aus _sicher, für den Bericht


def _sicher(funktion, *args):
    """Ruft einen Teil der Auswertung 4 auf; ein Fehler wird festgehalten und
    kostet nicht den ganzen Bericht (Auswertungen 1 bis 3 bleiben)."""
    try:
        return funktion(*args)
    except Exception as fehler:      # noqa: BLE001 - bewusst breit, nur lesende Rechnung
        name = getattr(funktion, '__name__', 'Teil')
        FEHLER_AUSWERTUNG_4.append((name, ohne_zahlen(f'{type(fehler).__name__}: {fehler}')))
        return None


def selbst_zaehlen(zeilen, start, ende) -> dict:
    """Zeilen (t, Text) eines Zeitraums [start, ende) nach SELBST_MUSTER, dazu
    die Gründe, aus denen eine Raumfahrt wartete."""
    aus = {name: 0 for name, _ in SELBST_MUSTER}
    aus['gewartet'] = {}
    for t, text in zeilen:
        if start <= t < ende:
            for name, muster in SELBST_MUSTER:
                aus[name] += muster in text
            m = WARTET_GRUND.search(text)
            if m:
                aus['gewartet'][m[1]] = aus['gewartet'].get(m[1], 0) + 1
    return aus


def selbst_zeile(s, einzug='  ') -> str | None:
    if not s or not any(s.values()):
        return None
    gruende = ', '.join(f'{g} {n}' for g, n in sorted(s['gewartet'].items()))
    return (f"{einzug}Von selbst weiter (KONZEPT 10.42): gewartet "
            f"{sum(s['gewartet'].values())}{f' ({gruende})' if gruende else ''}, wieder "
            f"losgefahren {s['weiter']}; Sensorhalte {s['sensorhalte']}, danach dieselbe Fahrt "
            f"weiter {s['sensor_weiter']}, Sperre im Stand gelöst {s['sperre_geloest']}; "
            f"umgesehen: gedreht {s['gedreht']}, vorgefahren {s['vorgefahren']}")


def log_zaehlen(zeilen, start, ende) -> dict:
    """Zeilen (t, Text) eines Zeitraums [start, ende) nach LOG_MUSTER gezählt.
    „collision ahead“ zählt Zeilen des Reglers (20 je Sekunde), keine Ereignisse."""
    aus = {name: 0 for name, _ in LOG_MUSTER}
    for t, text in zeilen:
        if start <= t < ende:                  # halboffen: jede Zeile in genau einem Abschnitt
            for name, muster in LOG_MUSTER:
                if any(m in text for m in ((muster,) if isinstance(muster, str) else muster)):
                    aus[name] += 1
    return aus


_ZAHL_MIT_EINHEIT = re.compile(
    r'(?<![\w.])-?\d+(?:[.,]\d+)?(?!\d)(\s?(?:cm|mm|m|s|Hz|Grad|deg|rad|°|%|Versuch\w*|Mess\w*|Scan\w*|'
    r'Punkt\w*|Strahl\w*)(?![\w]))?')


def waechter_text(text: str) -> str:
    """Zeile des Wächters: Zahlen bleiben nur stehen, wenn direkt eine Einheit
    folgt (Abstände, Winkel, Zeiten, Anteile, Zählwerte). Alles andere,
    Zahlenpaare, „x=…“ und nackte Zahlen, wird ersetzt: Es könnte eine Lage
    auf der Karte sein. Ohne Heimatpfad."""
    text = text.replace(os.path.expanduser('~'), '~')
    text = ZIEL_IM_TEXT.sub('(#, #)', text)
    text = re.sub(r'\b([xy]|yaw)\s*=\s*-?\d+(?:[.,]\d+)?\s*\w*', r'\1=#', text)   # x=1.2 m bleibt nicht
    text = _ZAHL_MIT_EINHEIT.sub(lambda m: m.group(0) if m.group(1) else '#', text)
    return re.sub(r'\s+', ' ', text).strip()[:300]


def _cm(wert) -> str:
    return '–' if wert is None or not math.isfinite(wert) else f"{komma(wert * 100, 0)} cm"


def _seite_text(s) -> str:
    if not s:
        return '–'
    x = s['vor_achse_m'] * 100
    return (f"{_cm(s['abstand_m'])} ({s['ort']}, {komma(abs(x), 0)} cm "
            f"{'vor' if x >= 0 else 'hinter'} der Achse)")


def treffer_text(tr) -> str:
    if not tr:
        return '–'
    text = (f"Median {prozent(tr['median'], 1)}, 5 % der Scans unter {prozent(tr['p05'], 1)}, "
            f"schlechteste {komma(TREFFER_FENSTER_S, 0)} s {prozent(tr['schlechteste'], 1)}; unter "
            f"{prozent(START_GRENZE, 1)} (Grenze des Starts) im {komma(TREFFER_FENSTER_S, 0)}-s-Mittel "
            f"{komma(tr.get('unter_s', 0.0), 1)} s")
    if tr.get('erst_nach_s') is not None:
        text += f", zuerst nach {komma(tr['erst_nach_s'], 0)} s"
    return text


def kein_weg_zeile(liste) -> str | None:
    if not liste:
        return None
    def zaehlen(schluessel):
        z = {}
        for b in liste:
            if b.get(schluessel):
                z[b[schluessel]] = z.get(b[schluessel], 0) + 1
        return ', '.join(f"{k} {n}" for k, n in sorted(z.items(), key=lambda kv: -kv[1])) or '–'
    text = (f"  Kein Weg ({len(liste)}-mal) gegen das Kostenkartenbild des Augenblicks: "
            f"{zaehlen('bild')}")
    if any(b.get('karte') for b in liste):
        text += (f"; die gespeicherte Karte allein (gepolstert wie die Kostenkarte, Inkreis "
                 f"{komma(PLANER_INKREIS_M, 3)} m): {zaehlen('karte')}")
    sperre = [b['sperre_m'] for b in liste if 'sperre_m' in b]
    if sperre:
        text += (f"; trennende Sperre durch Lasermarken ab {komma(min(sperre))} m von Amadeus "
                 f"(Median {komma(float(np.median(sperre)))} m)")
    marken = [b['marken_karte_m'] for b in liste if 'marken_karte_m' in b]
    if marken:
        weit = [b['marken_karte_max_m'] for b in liste if 'marken_karte_max_m' in b]
        text += (f", Marken dort im Median {komma(float(np.median(marken)))} m neben der Karte, "
                 f"die weiteste {komma(max(weit))} m")
    paar = sum(1 for b in liste if b.get('navfn'))
    text += (f"; laut Log hatte NavFn dabei {paar}-mal das Ziel erreicht und scheiterte an der "
             f"Wegbildung („legal potential“), {len(liste) - paar}-mal fand er kein Potential")
    wechsel = sum(1 for b in liste if b.get('wechselt'))
    einzeln = sum(1 for b in liste if b.get('bilder') == 1)
    if wechsel:
        text += f"; {wechsel}-mal war nur eines der beiden Bilder (davor, danach) zu"
    if einzeln:
        text += f"; {einzeln}-mal gab es nur ein Bild"
    return text


def stand_zeilen(f) -> list:
    """Zeilen der Auswertung 4 zu einer Fahrt."""
    z = []
    st = f.get('stand')
    if st:
        e = st['ende']
        z.append(f"  Laserpunkte zur gepolsterten Kontur (Auswertung 4; Kontur "
                 f"{komma(KONTUR_RECHTECK[1] - KONTUR_RECHTECK[0])} × {komma(2 * KONTUR_RECHTECK[2])} m, "
                 f"Abstände im Rahmen von Amadeus): am Ende links {_seite_text(e['links'])}, rechts "
                 f"{_seite_text(e['rechts'])}, gerade voraus {_cm(e['vorn_m'])}; in der Kontur "
                 f"{e['in_kontur']} Punkte, im Saum bis {komma(SAUM_M * 100, 0)} cm (im Stand) {e['im_saum']}, "
                 f"im Haltebereich StopVorne {e['halt']} (hält ab {HALT_AB_PUNKTEN})")
        teile = []
        if st['engste']:
            g = st['engste']
            teile.append(f"engster Durchgang seitlich links {_cm(g['links_m'])}, rechts "
                         f"{_cm(g['rechts_m'])} (lichte Breite quer zu Amadeus etwa "
                         f"{_cm(g['breite_m'])}; schräg erscheint sie schmaler) nach "
                         f"{komma(g['nach_s'], 0)} s")
        else:
            teile.append(f"kein enger Durchgang (nie beidseitig näher als "
                         f"{komma(DURCHGANG_BIS_M * 100, 0)} cm)")
        if st['kleinster']:
            k = st['kleinster']
            teile.append(f"kleinster Abstand {k['seite']} {_seite_text(k)} nach {komma(k['nach_s'], 0)} s")
        teile.append(f"Punkte im Saum {komma(st['saum_s'], 1)} s, in der Kontur "
                     f"{komma(st['kontur_s'], 1)} s, StopVorne belegt {komma(st['halt_s'], 1)} s")
        z.append('  Während der Fahrt: ' + '; '.join(teile))
    if f.get('treffer'):
        z.append('  Wandtrefferquote (Laserpunkte bis 15 cm an einer Kartenwand, alle Reichweiten): '
                 + treffer_text(f['treffer']))
    lg = f.get('log')
    if lg:
        z.append(f"  Log der Fahrt: collision ahead {lg['kollision']}, Controller patience exceeded "
                 f"{lg['geduld']}, kein Weg {lg['kein_weg']}, NavFn „legal potential“ {lg['navfn']}, "
                 f"Halte des Kollisionsmonitors {lg['halt']}"
                 + (f", NOT-AUS {f['notaus']}" if 'notaus' in f else ''))
    zeile = kein_weg_zeile(f.get('kein_weg'))
    if zeile:
        z.append(zeile)
    return z


def pausen_zeilen(e) -> list:
    """Abschnitt „zwischen den Fahrten“ und die Zeilen des Wächters."""
    z = []
    pausen = e.get('pausen') or []
    if pausen:
        z.append('Zwischen den Fahrten (Auswertung 4; ohne Mission):')
        for p in pausen:
            b = p.get('bewegung')
            text = f"  {p['name']} ({komma(p['dauer_s'], 0)} s): "
            if b:
                text += (f"Odometrie Weg {komma(b['weg_m'])} m, Drehung {komma(b['drehung_grad'], 0)}°, "
                         + ('Fahrbefehle nicht aufgezeichnet' if p.get('befehle') is None
                            else f"Fahrbefehle ≠0 auf /cmd_vel {p['befehle']}"))
            o = p.get('ohne_befehl')
            if o:
                text += (f"; davon ohne Fahrbefehl in der Nähe und über dem Totband: Weg "
                         f"{komma(o['weg_m'])} m, Drehung {komma(o['drehung_grad'], 0)}° in "
                         f"{komma(o['dauer_s'], 0)} s")
                if o.get('ab_s') is not None:
                    # K-6k: der Zeitpunkt fehlte
                    text += (f" (von {komma(o['ab_s'], 1)} bis {komma(o['bis_s'], 1)} s der "
                             f"Aufzeichnung, {komma(o['ab_pause_s'], 1)} s nach Beginn der Pause)")
                if o['weg_m'] > 0.02 or o['drehung_grad'] > 5.0:
                    text += ' – BEWEGT OHNE BEFEHL'
            text += '; Wandtrefferquote ' + treffer_text(p.get('treffer'))
            lg = p.get('log') or {}
            if any(lg.values()):
                text += (f"; Log: collision ahead {lg['kollision']}, kein Weg {lg['kein_weg']}, "
                         f"Halte {lg['halt']}")
            z.append(text)
            z.append('    Vollscan-Suche wie beim Start, am Ende der Pause: '
                     + vollscan_text(p.get('vollscan')))
            z.extend(lagepruefung_zeilen(p.get('lagepruefung'), p.get('lagepruefung_aufgezeichnet'),
                                         einzug='    '))
            zeile = ohne_befehl_regel_zeile(p.get('ohne_befehl_regel'), 'der Pause', einzug='    ')
            if zeile:
                z.append(zeile)
    if e.get('treffer_gesamt'):
        z.append('Wandtrefferquote, ganze Aufzeichnung: ' + treffer_text(e['treffer_gesamt']))
    w = e.get('waechter')
    if w is not None:
        z.append(f"Wächter ({WAECHTER}) im Log: {len(w)} Zeile(n)")
        for zeile in w:
            z.append(f"  nach {komma(zeile['nach_s'], 0)} s ({zeile['wo']}): {zeile['text']}")
    n = e.get('notaus')
    if n is not None:
        # K-6k: die Warnungsliste ordnete die NOT-AUS keiner Fahrt zu
        z.append(f"NOT-AUS im Log: {len(n)} Zeile(n)")
        for zeile in n:
            wann = (f", {komma(zeile['nach_fahrtbeginn_s'], 1)} s nach ihrem Start"
                    if zeile.get('nach_fahrtbeginn_s') is not None else '')
            z.append(f"  nach {komma(zeile['nach_s'], 0)} s ({zeile['wo']}{wann}): {zeile['text']}")
    fehler = e.get('fehler_auswertung_4') or []
    if fehler:
        z.append(f"FEHLER in der Auswertung 4 ({len(fehler)} Teil(e) nicht berechnet):")
        gezaehlt = {}
        for name, text in fehler:
            gezaehlt[(name, text)] = gezaehlt.get((name, text), 0) + 1
        for (name, text), n in sorted(gezaehlt.items(), key=lambda kv: -kv[1])[:10]:
            z.append(f"  {n}× {name}: {text}")
    return z


def bericht_text(e: dict) -> str:
    z = []
    a = e['aufzeichnung']
    z.append(f"Messung der Raumfahrt (nur Zahlen) – Aufzeichnung {a['name']}, "
             f"{komma(a['dauer_s'], 0)} s, {STAND_DER_AUSWERTUNG}")
    z.append('Nachrichten: ' + ', '.join(f"{k} {v}" for k, v in sorted(a['nachrichten'].items())))
    # die Lageprüfung sendet nur mit wiederfinden ab beobachten: kein Fehlen;
    # Rad- und Kreiselthema nennen Auswertungen 6 Teil B und 7 je Teil (vor
    # Auswertung 7 nahm der Aufzeichner sie nicht auf)
    fehlt = [t for t in THEMEN if not a['nachrichten'].get(t)
             and t not in NUR_MIT_WIEDERFINDEN + ZUSATZ_LESEN]
    if fehlt:
        z.append('FEHLT in der Aufzeichnung: ' + ', '.join(fehlt))
    d = e.get('drehgrenze')
    if d:
        z.append(f"Drehgrenze des Reglers für Auswertung 3: max_angular_accel "
                 f"{komma(d['max_angular_accel'], 1)} rad/s² ({d['quelle']}), also "
                 f"±{komma(d['klemme_rad'], 2)} rad/s je Takt"
                 + ('' if _klemme_wirkt(d['klemme_rad']) else ' – kann nicht greifen'))
    z.append(f"Zeitbezug (Empfang minus Zeitstempel, Median): Baumlog "
             f"{komma(a['versatz_baum_s'], 3)} s, Odometrie {komma(a['versatz_lage_s'], 3)} s")
    if a.get('stockungen'):
        z.append(stockungen_text(a['stockungen']))
    if a.get('tor_nachlauf'):
        z.append(tor_nachlauf_text(a['tor_nachlauf']))
    zeile = selbst_zeile(e.get('selbst'), einzug='Ganze Aufzeichnung: ')
    if zeile:
        z.append(zeile)
    z.append(f"Fahrten erkannt aus: {e.get('fahrten_quelle', '–')}")
    if not e['fahrten']:
        z.append('Keine Fahrt erkannt.')
    for f in e['fahrten']:
        z.append('')
        z.append(f"Fahrt {f['nr']}: {komma(f['dauer_s'], 1)} s, Ausgang {f['ausgang']}"
                 + (f" – Fortsetzung desselben Auftrags (Versuch {f['versuch']})"
                    if f.get('versuch', 1) > 1 else ''))
        b = f.get('bewegung')
        if b:
            z.append(f"  Bewegung (Odometrie): Weg {komma(b['weg_m'])} m, Drehung "
                     f"{komma(b['drehung_grad'], 0)}°, auf der Stelle drehen "
                     f"{komma(b['drehen_s'], 0)} s ({prozent(b['drehen_s'], b['dauer_s'])}), fahren "
                     f"{komma(b['fahren_s'], 0)} s, stehen {komma(b['stehen_s'], 0)} s; "
                     f"auf der Stelle rechts {komma(b['rechts_grad'], 0)}°, links "
                     f"{komma(b['links_grad'], 0)}°; höchstens {komma(b['hoechstens_v'])} m/s")
        k = f['baum']
        z.append(f"  Baum: Weg ungültig -> neu geplant {len(f['neuplanen'])} (davon am leeren Weg "
                 f"nach „kein Weg“ {f.get('neuplanen_leer', 0)}), neue Wege angefragt "
                 f"{k['neuer_weg_angefragt']}, gefunden {k['weg_gefunden']}, kein Weg "
                 f"{k['kein_weg']}, Regler gescheitert {k['fahren_gescheitert']}, gewartet "
                 f"{k['warten']}, Ziel neu (auch zu Beginn) {k['ziel_geaendert']}, Laserebene geleert "
                 f"{k['laserebene_geleert']}")
        if f['neuplanen']:
            abst = [p for p in f['neuplanen_abstaende'] if p is not None]
            z.append(f"  Abstand zwischen zwei Neuplanungen: Median "
                     f"{komma(float(np.median(abst)), 1) if abst else '–'} s, kürzester "
                     f"{komma(min(abst), 1) if abst else '–'} s")
        w = f['wege']
        z.append(f"  Neue Wege (/plan): {w['anzahl']}, davon Ziel des Reglers mehr als 20° "
                 f"neben dem Blick {w['dreh_anlass']} (dann dreht er auf der Stelle); "
                 f"Sprung des Zielpunkts gegen den vorigen Weg: Median "
                 f"{komma(w['sprung_median_grad'], 0)}°, über 20° {w['sprung_ueber']}")
        if w.get('drehung_nach_weg_grad') is not None:
            z.append(f"  Drehung bis 3 s nach einem neuen Weg mit Ziel über 20° neben dem Blick: "
                     f"{komma(w['drehung_nach_weg_grad'], 0)}° von "
                     f"{komma(b['drehung_grad'] if b else None, 0)}°")
        if f.get('regler') and f['regler']['voraus_anzahl']:
            r = f['regler']
            n = r['voraus_anzahl']
            z.append(f"  Zielpunkt des Reglers (lookahead_point, {n}): über 20° rechts "
                     f"{prozent(r['voraus_rechts'], n)}, über 20° links "
                     f"{prozent(r['voraus_links'], n)}, hinter Amadeus "
                     f"{prozent(r['voraus_hinten'], n)}")
        rt = f.get('regler_takt')
        if rt:
            z.append(f"  Takt des Reglers (Abstand der Zielpunkte beim Empfang): Median "
                     f"{komma(rt['median_s'], 3)} s, 95 % {komma(rt['p95_s'], 3)} s, längste Lücke "
                     f"{komma(rt['max_s'], 2)} s, Lücken über 0,1 s {prozent(rt['ueber_01_anteil'], 1)}")
        u = f['ursachen']
        if u:
            z.append('  Warum der Weg ungültig war (je Neuplanung eine Klasse):')
            for klasse, n in sorted(u['klassen'].items(), key=lambda kv: -kv[1]):
                z.append(f"    {klasse}: {n}")
            if u['entlang']:
                z.append(f"    erste gesperrte Stelle entlang des Wegs: Median "
                         f"{komma(float(np.median(u['entlang'])))} m, nächste "
                         f"{komma(min(u['entlang']))} m, fernste {komma(max(u['entlang']))} m")
            if u['amadeus']:
                z.append(f"    Abstand der sperrenden Marke zu Amadeus: Median "
                         f"{komma(float(np.median(u['amadeus'])))} m, nächste "
                         f"{komma(min(u['amadeus']))} m")
            if u['karte']:
                z.append(f"    Abstand der sperrenden Marke zur gespeicherten Karte: Median "
                         f"{komma(float(np.median(u['karte'])))} m")
            if u['richtungen']:
                z.append('    Richtung der Marke (von Amadeus aus): ' + ', '.join(
                    f"{r} {n}" for r, n in sorted(u['richtungen'].items(), key=lambda kv: -kv[1])))
            z.append(f"    Kostenkartenbild: vor dem Ereignis {u['bild_vorher']}, danach "
                     f"{u['bild_nachher']}, keines {u['bild_keines']}; "
                     f"Lage von Amadeus sprang (map->odom umgerechnet) in den 2 s davor: "
                     f"{u['nach_sprung']}")
        z.append(weg_zeile(f.get('weg_form')))
        z.extend(bahn_zeilen(f.get('bahn')))
        if any(a['nachrichten'].get(t) for t in KETTE):
            z.extend(kette_zeilen(f.get('kette')))
        L = f['lokalisierung']
        # K-6k: Sprünge von map->odom wachsen mit dem Abstand vom Ursprung der
        # Odometrie, auch bei reiner Gierkorrektur; umgerechnet zählt die Lage
        z.append(f"  Lokalisierung: Sprünge von map->odom (wachsen mit dem Abstand vom Ursprung "
                 f"der Odometrie, auch bei reiner Gierkorrektur): Korrekturen {L['korrekturen']}, "
                 f"über 2 cm oder 1° {L['spruenge']}, größter {komma(L['max_m'] * 100, 1)} cm / "
                 f"{komma(L['max_grad'], 1)}°"
                 + (f"; umgerechnet auf die Lage von Amadeus: über 2 cm oder 1° "
                    f"{L['lage_spruenge']}, größte Verschiebung {komma(L['lage_max_m'] * 100, 1)} cm"
                    if 'lage_spruenge' in L else ''))
        z.append('  Laser zur Karte (mittlerer Abstand der Punkte an bekannten Wänden): '
                 + passung_zeile(f['passung']))
        z.extend(stand_zeilen(f))
        zeile = selbst_zeile(f.get('selbst'))
        if zeile:
            z.append(zeile)
        z.extend(lagepruefung_zeilen(f.get('lagepruefung'), f.get('lagepruefung_aufgezeichnet')))
        zeile = ohne_befehl_regel_zeile(f.get('ohne_befehl_regel'), 'der Fahrt')
        if zeile:
            z.append(zeile)
    v = e.get('versatz')
    vo = e.get('drehfehler_odom')
    z.append('')
    nachlese = pausen_zeilen(e)
    if nachlese:
        z.extend(nachlese)
        z.append('')
    fuenf = wiederfinden_zeilen(e.get('wiederfinden'))
    if fuenf:
        z.extend(fuenf)
        z.append('')
    sechs = freikommen_zeilen(e.get('freikommen'))
    if sechs:
        z.extend(sechs)
        z.append('')
    sechs_b = freikommen_b_zeilen(e.get('freikommen_b'))
    if sechs_b:
        z.extend(sechs_b)
        z.append('')
    sechs_c = freikommen_c_zeilen(e.get('freikommen_c'))
    if sechs_c:
        z.extend(sechs_c)
        z.append('')
    sechs_d = annaeherung_zeilen(e.get('freikommen_d'))
    if sechs_d:
        z.extend(sechs_d)
        z.append('')
    sieben = auswertung_7_zeilen(e.get('auswertung_7'))
    if sieben:
        z.extend(sieben)
        z.append('')
    if e.get('passung_gesamt'):
        p = e['passung_gesamt']
        z.append('Laser zur Karte, ganze Aufzeichnung (Scans stehen/drehen/fahren '
                 f"{p['scans_stehen']}/{p['scans_drehen']}/{p['scans_fahren']}"
                 + ('' if e.get('kante_fein') else ', nur 3-cm-Raster') + '): ' + passung_zeile(p))
    if v and v.get('bester_s') is not None:
        urteil = ('DEUTLICH: Laser und Lage passen mit diesem Versatz besser zusammen'
                  if v.get('deutlich') else 'kein deutlicher Versatz')
        z.append(f"Zeitversatz Laser zu Lage beim Drehen: bester {komma(v['bester_s'])} s "
                 f"({komma(v['bester_cm'], 1)} cm), bei 0 s {komma(v['null_cm'], 1)} cm "
                 f"({v['scans']} Scans beim Drehen) – {urteil}")
    else:
        z.append('Zeitversatz Laser zu Lage: zu wenig Scans beim Drehen')
    if vo and 'versatz_s' in vo:
        mehr = 'zu viel' if vo['skala'] >= 0 else 'zu wenig'
        z.append(f"Laser gegen Odometrie (Scan beim Drehen gegen Scan im Stand davor, ohne AMCL; "
                 f"{vo['scans']} Scans, bis {komma(vo['drehung_max_grad'], 0)}° seit dem Stand): "
                 f"Zeitversatz {komma(vo['versatz_s'])} s (± {komma(vo['versatz_se_s'], 3)}) – "
                 + ('DEUTLICH' if vo['versatz_deutlich'] else 'nicht deutlich')
                 + f"; die Odometrie zählt beim Drehen {komma(abs(vo['skala']) * 100, 1)} % "
                 f"{mehr} (± {komma(vo['skala_se'] * 100, 1)} %) – "
                 + ('DEUTLICH' if vo['skala_deutlich'] else 'nicht deutlich'))
    else:
        grund = ('scipy fehlt' if vo and vo.get('fehlt') else
                 f"zu wenig Scans beim Drehen mit Stand davor ({(vo or {}).get('scans', 0)})")
        z.append(f'Laser gegen Odometrie: nicht berechnet ({grund})')
    s = e.get('scan')
    if s:
        z.append(f"Scan: {s['strahlen']} Strahlen, Zeit je Umlauf {komma(s['scan_time_s'], 3)} s, "
                 f"je Strahl {komma(s['time_increment_s'] * 1e6, 1)} µs, Takt "
                 f"{komma(s['takt_hz'], 1)} Hz, Alter beim Empfang Median "
                 f"{komma(s['alter_median_s'], 3)} s")
    if e.get('amcl'):
        m = e['amcl']
        z.append(f"AMCL-Unsicherheit (Median während der Fahrten): {komma(m['xy_cm'], 1)} cm, "
                 f"{komma(m['gier_grad'], 1)}°")
    if e['warnungen']:
        z.append('Warnungen und Fehler im Log (Zahlen durch # ersetzt), häufigste zuerst:')
        for w in e['warnungen'][:15]:
            z.append(f"  {w['anzahl']}× [{w['stufe']}] {w['knoten']}: {w['text']}"
                     + (f" ({w['wo']})" if w.get('wo') else ''))
    return '\n'.join(z) + '\n'


# --- Auswertung 5: Lageprüfung nachgerechnet, Bewegung ohne Befehl -----------
#
# Nach K-6k (Paket Wiederfinden, Entscheidung des Integrators 3.7): die
# laufende Lageprüfung offline über eine Aufzeichnung rechnen, ohne dass
# etwas fährt – Zustände je Fahrt und Pause, Fehlalarme in Fahrten ohne
# Anlass, Zeit von einer Bewegung ohne Befehl bis „widerlegt“. Gerechnet wird
# mit den Bausteinen dieses Stands (pose_check, localization_contract,
# relocalization_policy) und den Vorgaben des Lokalisierers; ein Test hält
# die Zahlen gleich mit global_scan_localizer.py.

LP_TAKT_S = 0.5            # pose_check_period_s des Lokalisierers
LP_SCAN_ALTER_S = 0.75     # scan_timeout_s des Lokalisierers
LP_TF_ALTER_S = 1.5        # pose_check_tf_timeout_s (= tf_timeout_s des Wächters)
LP_TOLERANZ_M = 0.30       # pose_check_tolerance_m (= global_scan_maximum_seed_error_m)
LP_TOLERANZ_GRAD = 12.0    # pose_check_tolerance_yaw_deg (= global_scan_maximum_seed_yaw_deg)
LP_ODOM_ALTER_S = 0.5      # odom_timeout_s des Wächters (Entwurf Wiederfinden 2.4)
URTEILE = ('confirmed', 'supported', 'occluded', 'refuted', 'skipped')
URTEIL_TEXT = {'confirmed': 'bestätigt', 'supported': 'gestützt', 'occluded': 'nicht prüfbar',
               'refuted': 'widerlegt', 'skipped': 'ausgesetzt', 'unbekannt': 'unbekannt'}
ART_TEXT = {'confirmed': 'bestätigt', 'supported': 'gestützt', 'stale': 'veraltet',
            'occluded': 'nicht prüfbar', 'unchecked': 'noch nicht bestätigt',
            'refuted': 'verloren (widerlegt)', 'unconfirmed': 'verloren (Neues im Blick)'}


def bausteine():
    """Die reinen Bausteine des Pakets Wiederfinden; ImportError, wenn sie fehlen."""
    from robot_navigation import localization_contract, pose_check, relocalization_policy
    from robot_navigation.global_scan_matcher import MapScorer
    try:
        Path(pose_check.__file__).resolve().relative_to(_BAUSTEINE.resolve())
        quelle = 'Quelltext dieses Stands'
    except ValueError:
        quelle = 'installiertes Paket'
    return SimpleNamespace(vertrag=localization_contract, pose_check=pose_check,
                           policy=relocalization_policy, MapScorer=MapScorer, quelle=quelle)


class Verlustfolge:
    """„Verlust“ wie die Halteregel des Wächters, aber ohne Gedächtnis:
    ``noetig`` widerlegte Proben in Folge. Nur „bestätigt“ oder „gestützt“
    beendet eine Folge; „ausgesetzt“ und „nicht prüfbar“ zählen nicht und
    beenden sie nicht (localization_contract.PoseCheckHold). Jede Folge zählt
    einmal, damit sich Fehlalarme auch nach einem ersten Verlust zählen lassen."""

    def __init__(self, noetig: int):
        self.noetig, self.folge, self.gemeldet = int(noetig), 0, False

    def probe(self, urteil: str) -> bool:
        if urteil in ('confirmed', 'supported'):
            self.folge, self.gemeldet = 0, False
        elif urteil == 'refuted':
            self.folge += 1
            if self.folge >= self.noetig and not self.gemeldet:
                self.gemeldet = True
                return True
        return False


class LagepruefungNachrechnung:
    """pose_check offline, so wie der Lokalisierer ihn mit
    ``continuous_pose_check`` rechnet (global_scan_localizer._pose_check_payload),
    dazu die Halteregel des Wächters (``PoseCheckHold``) und Verlustfolgen.

    Je Takt (LP_TAKT_S, in der Zeit des Empfangs): die jüngste empfangene
    map->odom (nie interpoliert; AMCL datiert sie voraus; Stempel höchstens
    LP_TF_ALTER_S neben der Zeit) und die jüngste /amcl_pose mit der Odometrie
    zu ihrem Stempel – eine Probe nur, wenn map->odom zu dieser Pose gehört
    (``pose_basis_agrees``); dann der jüngste empfangene Scan oder, fehlt
    die Odometrie zu dessen Stempel, der vorige (je höchstens
    LP_SCAN_ALTER_S alt und mit größerem Stempel als der zuletzt geprüfte).
    Lage = map->odom ∘ odom->base_link zum Scanstempel; Grenzen des Starts,
    Karte mit der Gier ihres Ursprungs. Jeder Fehlschlag ist „ausgesetzt“
    mit Grund, nie eine Bestätigung. Alles wie
    global_scan_localizer._pose_check_payload, auch die Reihenfolge.

    Odometrie (odom->base_link) gilt nur, wie tf2 sie zur Taktzeit hätte:
    aus Abtastwerten mit Stempel bis zur Taktzeit (die Zeit des Empfangs ist
    auf die Zeitstempel umgerechnet, Empfang ≈ Stempel), zwischen zwei
    Abtastwerten, nie aus der Zukunft und ohne Spiel über den letzten hinaus.

    Odometrie zum Stempel der AMCL-Pose: Der Lokalisierer löst sie einmal auf,
    sobald tf2 sie hat (beim Empfang der Pose oder im nächsten Takt), und
    behält sie bis zur nächsten Pose (_resolve_amcl_odometry). AMCL sendet
    seine Pose nur nach Bewegung; im Stand ist die jüngste oft älter als die
    Aufzeichnung (die dauerhafte Nachricht kommt beim Abonnieren, K-6l: in
    der Standaufnahme 117 von 117 Proben ausgesetzt). Dann hatte der
    Lokalisierer sie längst aufgelöst, die Aufzeichnung hat die Odometrie zu
    diesem Stempel aber nicht. Liegt der Stempel vor der ersten
    aufgezeichneten Odometrie, gilt deshalb die Odometrie, aus der AMCL selbst
    map->odom gebildet hat: map->odom = Pose ∘ (odom->base_link zum Stempel)⁻¹,
    also odom->base_link = (map->odom)⁻¹ ∘ Pose, mit der ersten map->odom, die
    nach der Pose empfangen wurde (bis zur Taktzeit). Die Prüfung, ob die
    jüngste map->odom zu dieser Pose gehört, bleibt: Ändert sich map->odom
    ohne neue Pose, ist die Probe weiter „ausgesetzt“ wie beim Lokalisierer.
    Ausgesetzt bleibt sie auch, solange keine map->odom nach der Pose kam.

    Die Halteregel beginnt mit der Aufzeichnung (der Start davor ist nicht
    aufgezeichnet; zwei bestätigte Proben geben frei) und bleibt nach einem
    Verlust gesperrt, wie Stufe a allein bis zum Neustart (keine Neusuche).
    """

    def __init__(self, b, karte: Gitter, tf: TfBaum, mo, amcl, odom_t, odom_weg,
                 laser_in_basis: dict, scorer=None):
        self.b = b
        self.scorer = scorer if scorer is not None else b.MapScorer(
            karte.feld, karte.aufloesung, karte.ox, karte.oy, getattr(karte, 'gier', 0.0))
        self.tf = tf
        self.mo = self._geordnet(mo)        # Empfang, Stempel, x, y, Gier
        self.amcl = self._geordnet(amcl)
        # erster Stempel der aufgezeichneten Odometrie (odom->base_link)
        dyn = tf.dynamisch.get(BASIS)
        self.odom_anfang = float(dyn[0][0]) if dyn is not None and len(dyn[0]) else None
        self.odom_t = np.asarray(odom_t, dtype=float)
        self.odom_weg = np.asarray(odom_weg, dtype=float)
        self.laser_in_basis = laser_in_basis
        self.naechster = None
        self.letzter = None                 # (Empfang, Stempel, Rahmen, Punkte im Laser)
        self.vorletzter = None              # der Scan davor (wie _previous_scan)
        self.geprueft = None
        self.proben = []
        self.halt = b.vertrag.PoseCheckHold()
        self.frei = False
        self.folge = Verlustfolge(b.vertrag.POSE_CHECK_REFUTED_COUNT)
        self.nummer = 0

    @staticmethod
    def _geordnet(reihe):
        a = np.asarray(reihe, dtype=float).reshape(-1, 5)
        return a[np.argsort(a[:, 0], kind='stable')]

    def scan(self, t: float, ts: float, rahmen: str, punkte) -> bool:
        """Ein Scan, empfangen bei ``t`` (Zeit des Empfangs), Stempel ``ts``."""
        if self.naechster is None:
            self.naechster = t + LP_TAKT_S
        while self.naechster < t:           # Takte vor diesem Scan sehen den vorigen
            self._takt(self.naechster)
            self.naechster += LP_TAKT_S
        self.vorletzter, self.letzter = self.letzter, (t, ts, rahmen, punkte)
        return True

    def fertig(self, ende: float) -> list:
        while self.naechster is not None and self.naechster <= ende:
            self._takt(self.naechster)
            self.naechster += LP_TAKT_S
        return self.proben

    @staticmethod
    def _juengste(reihe, t):
        i = int(np.searchsorted(reihe[:, 0], t, side='right')) - 1
        return reihe[i] if i >= 0 else None

    def _odometrie(self, zeit, jetzt):
        """odom->base_link zu ``zeit``, wie tf2 sie zur Taktzeit ``jetzt`` hätte."""
        rahmen = self.tf.eltern.get(BASIS)
        if not rahmen:
            return None
        if BASIS in self.tf.dynamisch:
            t = self.tf.dynamisch[BASIS][0]
            k = int(np.searchsorted(t, jetzt, side='right')) - 1
            if k < 0 or not t[0] <= zeit <= t[k]:
                return None
        lage = self.tf.lage(rahmen, BASIS, [zeit])[0]
        return tuple(float(v) for v in lage) if np.isfinite(lage).all() else None

    def _odometrie_vor_der_aufzeichnung(self, amcl, jetzt):
        """odom->base_link zum Stempel einer AMCL-Pose, die älter ist als die
        aufgezeichnete Odometrie: aus der ersten danach empfangenen map->odom
        (wie AMCL sie aus dieser Pose bildet); None, wenn es keine gibt."""
        if self.odom_anfang is None or not amcl[1] < self.odom_anfang:
            return None
        k = int(np.searchsorted(self.mo[:, 0], amcl[0], side='left'))
        if k >= len(self.mo) or self.mo[k, 0] > jetzt:
            return None
        mx, my, mg = (float(v) for v in self.mo[k, 2:5])
        c, s = math.cos(mg), math.sin(mg)
        dx, dy = float(amcl[2]) - mx, float(amcl[3]) - my
        return (c * dx + s * dy, -s * dx + c * dy,
                math.atan2(math.sin(float(amcl[4]) - mg), math.cos(float(amcl[4]) - mg)))

    def _weg(self, jetzt):
        """Weg der Odometrie über dem Totband bis jetzt; None, wenn sie alt ist."""
        i = int(np.searchsorted(self.odom_t, jetzt, side='right')) - 1
        if i < 0 or jetzt - self.odom_t[i] > LP_ODOM_ALTER_S:
            return None
        return float(self.odom_weg[i])

    def _pruefen(self, jetzt, probe):
        """Wie _pose_check_payload; Rückgabe der Grund für „ausgesetzt“ oder None."""
        pc = self.b.pose_check
        mo = self._juengste(self.mo, jetzt)
        if mo is None:
            return 'map->odom nicht verfügbar'
        if mo[1] <= 0.0:
            return 'map->odom hat keinen dynamischen Zeitstempel'
        if not abs(jetzt - mo[1]) <= LP_TF_ALTER_S:
            return 'map->odom-Zeitstempel ist unplausibel'
        amcl = self._juengste(self.amcl, jetzt)
        if amcl is None:
            return 'AMCL-Pose fehlt'
        probe['amcl_t'] = float(amcl[1])
        o_s = self._odometrie(amcl[1], jetzt)
        if o_s is None:
            o_s = self._odometrie_vor_der_aufzeichnung(amcl, jetzt)
            probe['amcl_vor_aufzeichnung'] = o_s is not None
        if o_s is None:
            return 'Odometrie zum Stempel der AMCL-Pose fehlt'
        mo_lage = tuple(float(v) for v in mo[2:5])
        if not pc.pose_basis_agrees(mo_lage, o_s, tuple(float(v) for v in amcl[2:5])):
            return 'map->odom gehört nicht zur jüngsten AMCL-Pose'
        grund, gewaehlt = 'Frischer normalisierter LiDAR-Scan fehlt', None
        for kandidat in (self.letzter, self.vorletzter):
            if kandidat is None or jetzt - kandidat[0] > LP_SCAN_ALTER_S:
                continue
            if self.geprueft is not None and kandidat[1] <= self.geprueft:
                grund = 'Kein neuer Scan seit der letzten Prüfung'
                continue
            ob = self._odometrie(kandidat[1], jetzt)
            if ob is None:
                grund = 'odom->base_link zum Scanstempel fehlt'
                continue
            gewaehlt = kandidat + (ob,)
            break
        if gewaehlt is None:
            return grund
        _, ts, rahmen, punkte, ob = gewaehlt
        probe['scan_t'] = float(ts)
        laser = self.laser_in_basis.get(rahmen)
        if laser is None:
            return 'Laserlage nicht verfügbar'
        try:
            r = pc.check_pose(
                self.scorer, pc.compose(mo_lage, ob), np.asarray(punkte, dtype=np.float64),
                laser_translation_x=float(laser[0]), laser_translation_y=float(laser[1]),
                laser_yaw_rad=float(laser[2]),
                minimum_score=VOLLSCAN_GRENZEN['minimum_score'],
                minimum_endpoint_ratio=VOLLSCAN_GRENZEN['minimum_endpoint_ratio'],
                minimum_scan_points=VOLLSCAN_PUNKTE, tolerance_m=LP_TOLERANZ_M,
                tolerance_yaw_rad=math.radians(LP_TOLERANZ_GRAD))
        except ValueError as fehler:
            return 'Lageprüfung nicht berechenbar: ' + ohne_zahlen(str(fehler))
        self.geprueft = ts
        probe.update({'urteil': r.verdict, 'weg': r.path, 'grund': r.reason,
                      'quote': r.endpoint_ratio_at_pose, 'anteil': r.supported_ratio,
                      'aussage': float(r.informative_points)})
        return None

    def _takt(self, jetzt):
        v = self.b.vertrag
        self.nummer += 1
        probe = {'t': float(jetzt), 'urteil': 'skipped', 'weg': None, 'grund': '',
                 'scan_t': None, 'amcl_t': None, 'quote': None, 'anteil': None, 'aussage': 0.0,
                 'amcl_vor_aufzeichnung': False}
        beginn = time.perf_counter()
        grund = self._pruefen(jetzt, probe)
        probe['ms'] = (time.perf_counter() - beginn) * 1000.0
        if grund is not None:
            probe.update({'urteil': 'skipped', 'grund': grund})

        def ns(wert):
            return None if wert is None else int(round(wert * 1e9))
        stichprobe = v.PoseCheckSample(
            sequence=self.nummer, scan_stamp_ns=ns(probe['scan_t']),
            amcl_pose_stamp_ns=ns(probe['amcl_t']), verdict=probe['urteil'],
            endpoint_ratio=probe['quote'], supported_ratio=probe['anteil'],
            informative_points=probe['aussage'], reason=probe['grund'])
        weg = self._weg(jetzt)
        self.halt.update(stichprobe, now=jetzt, odom_path_m=weg)
        frei, _, art = self.halt.release(
            now=jetzt, odom_path_m=weg, previously_ready=self.frei,
            timeout_s=v.POSE_CHECK_TIMEOUT_S, bridge_distance_m=v.POSE_CHECK_BRIDGE_DISTANCE_M,
            refuted_count=v.POSE_CHECK_REFUTED_COUNT, confirm_count=v.POSE_CHECK_CONFIRM_COUNT)
        self.frei = bool(frei)
        probe.update({'art': art, 'frei': self.frei, 'verloren': bool(self.halt.lost),
                      'verlust': self.folge.probe(probe['urteil']),
                      'in_verlust': self.folge.gemeldet})
        self.proben.append(probe)


def odometrie_weg(odom_t, odom_v) -> np.ndarray:
    """Aufsummierter Weg der Odometrie über dem Totband (STEHEN_V) je Abtastwert,
    wie ihn der Wächter für die Brücke „gestützt“ führt."""
    t, v = np.asarray(odom_t, dtype=float), np.abs(np.asarray(odom_v, dtype=float))
    if len(t) < 2:
        return np.zeros(len(t))
    dt = np.minimum(np.diff(t), 0.5)
    stueck = np.where(v[:-1] >= STEHEN_V, v[:-1] * dt, 0.0)
    return np.concatenate([[0.0], np.cumsum(stueck)])


def lagepruefung_abschnitt(proben, start, ende) -> dict | None:
    """Zustände der Lageprüfung in [start, ende): Urteile, Halteregel, Verluste."""
    p = [x for x in proben if start <= x['t'] < ende]
    if not p:
        return None
    vorher = [x for x in proben if x['t'] < start]
    verloren_vorher = bool(vorher and vorher[-1]['verloren'])
    arten, gruende, ausgesetzt = {}, {}, {}
    for x in p:
        arten[x['art']] = arten.get(x['art'], 0) + 1
        if x['urteil'] == 'refuted':
            g = ohne_zahlen(x['grund']) or '–'
            gruende[g] = gruende.get(g, 0) + 1
        elif x['urteil'] == 'skipped':
            g = ohne_zahlen(x['grund']) or '–'
            ausgesetzt[g] = ausgesetzt.get(g, 0) + 1
    verloren_ab = next((x['t'] - start for x in p if x['verloren']), None)
    return {'proben': len(p),
            'urteile': {u: sum(1 for x in p if x['urteil'] == u) for u in URTEILE},
            'direkt': sum(1 for x in p if x.get('weg') == 'direct'),
            'frei': sum(1 for x in p if x['frei']), 'arten': arten,
            'verlust_nach_s': [x['t'] - start for x in p if x['verlust']],
            'verlust_laeuft': bool(vorher and vorher[-1]['in_verlust']),
            'verloren_vorher': verloren_vorher,
            'verloren_ab_s': None if verloren_vorher else verloren_ab,
            'gruende_widerlegt': sorted(gruende.items(), key=lambda kv: -kv[1])[:3],
            'gruende_ausgesetzt': sorted(ausgesetzt.items(), key=lambda kv: -kv[1])[:3]}


def aufgezeichnete_lagepruefung(roh) -> list:
    """Proben von /localization/pose_check_json (Zeit, Text) zu Einträgen. Gelesen
    werden nur Urteil, Weg, Grund, Rechenzeit, Stempel und Generation – nie
    ``pose`` oder ``best`` (Lagen auf der Karte). Verlustfolgen wie nachgerechnet."""
    aus = []
    for t, text in sorted(roh, key=lambda r: r[0]):
        try:
            d = json.loads(text)
        except (TypeError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        urteil = d.get('verdict') if d.get('verdict') in URTEILE else 'unbekannt'
        if d.get('ok') is not True:
            urteil = 'skipped'
        stempel = d.get('scan_stamp')
        scan_t = None
        if isinstance(stempel, dict) and all(isinstance(stempel.get(k), int)
                                              for k in ('sec', 'nanosec')):
            scan_t = stempel['sec'] + stempel['nanosec'] * 1e-9
        ms = d.get('compute_ms')
        aus.append({'t': float(t), 'urteil': urteil, 'weg': d.get('path'),
                    'grund': ohne_zahlen(str(d.get('reason') or '')),
                    'ms': float(ms) if isinstance(ms, (int, float)) and not isinstance(ms, bool)
                    and math.isfinite(ms) else None,
                    'scan_t': scan_t, 'generation': d.get('global_initialization_generation')})
    folge = Verlustfolge(2)
    try:
        folge = Verlustfolge(bausteine().vertrag.POSE_CHECK_REFUTED_COUNT)
    except ImportError:
        pass
    for x in aus:
        x['verlust'] = folge.probe(x['urteil'])
        x['in_verlust'] = folge.gemeldet
    return aus


def aufgezeichnet_abschnitt(aufz, nachgerechnet, start, ende) -> dict | None:
    """Aufgezeichnete Proben in [start, ende) und der Vergleich mit der
    Nachrechnung an denselben Scans (gleicher Scanstempel)."""
    a = [x for x in aufz if start <= x['t'] < ende]
    if not a:
        return None
    nach = {round(x['scan_t'], 6): x['urteil'] for x in (nachgerechnet or [])
            if x['scan_t'] is not None and x['urteil'] != 'skipped'}
    paare = []
    for x in a:
        if x['scan_t'] is not None and x['urteil'] != 'skipped':
            k = round(x['scan_t'], 6)
            if k in nach:
                paare.append((x['urteil'], nach[k]))
    ms = [x['ms'] for x in a if x['ms'] is not None]
    urteile = {u: sum(1 for x in a if x['urteil'] == u) for u in URTEILE}
    if any(x['urteil'] == 'unbekannt' for x in a):
        urteile['unbekannt'] = sum(1 for x in a if x['urteil'] == 'unbekannt')
    vorher = [x for x in aufz if x['t'] < start]
    return {'proben': len(a), 'urteile': urteile,
            'verlust_nach_s': [x['t'] - start for x in a if x['verlust']],
            'verlust_laeuft': bool(vorher and vorher[-1]['in_verlust']),
            'ms_median': float(np.median(ms)) if ms else None,
            'ms_max': float(max(ms)) if ms else None,
            'gemeinsam': len(paare), 'gleich': sum(1 for p, q in paare if p == q)}


def ohne_befehl_regel(b, odom_e, odom_x, odom_y, odom_g, odom_v, odom_w,
                      cmd_t, cmd_v, cmd_w) -> list:
    """Regel „Bewegung ohne Befehl“ des Pakets (relocalization_policy.UnbiddenMotion)
    über die ganze Aufzeichnung, auch während der Fahrten: ``/odom`` (Lage und
    Geschwindigkeit, Zeit des Empfangs) und der Ausgang des Fahrtors
    (``/cmd_vel_nav``, auch Nullen). Jede Auslösung (2 cm oder 0,05 rad ohne
    Befehl) setzt die Summe zurück; Auslösungen, die höchstens die Ruhezeit
    der Regel auseinanderliegen, sind eine Bewegung. Rückgabe je Bewegung:
    beginn (erster Abtastwert der Summe), ausloesung (erste Auslösung), ende
    (letzte), ausloesungen, weg_m, drehung_grad."""
    regel = b.policy.UnbiddenMotion()
    reihe = [(float(t), 0, bool(abs(v) > 1e-4 or abs(w) > 1e-4))
             for t, v, w in zip(cmd_t, cmd_v, cmd_w)]
    reihe += [(float(t), 1, i) for i, t in enumerate(odom_e)]
    reihe.sort(key=lambda r: (r[0], r[1]))
    ausloesungen, beginn = [], None
    for t, art, wert in reihe:
        if art == 0:
            regel.command(now=t, nonzero=wert)
            continue
        r = regel.odom(now=t, x=float(odom_x[wert]), y=float(odom_y[wert]),
                       yaw=float(odom_g[wert]), v=float(odom_v[wert]), w=float(odom_w[wert]))
        if r is not None:
            ausloesungen.append((t if beginn is None else beginn, t, r[0], r[1]))
            beginn = None
        elif regel.accumulated == (0.0, 0.0):
            beginn = None
        elif beginn is None:
            beginn = t
    bewegungen = []
    for a0, a1, weg, dreh in ausloesungen:
        if bewegungen and a0 - bewegungen[-1]['ende'] <= regel.quiet_s:
            m = bewegungen[-1]
            m.update(ende=a1, ausloesungen=m['ausloesungen'] + 1, weg_m=m['weg_m'] + weg,
                     drehung_grad=m['drehung_grad'] + math.degrees(dreh))
        else:
            bewegungen.append({'beginn': a0, 'ausloesung': a1, 'ende': a1, 'ausloesungen': 1,
                               'weg_m': float(weg), 'drehung_grad': math.degrees(dreh)})
    return bewegungen


def bis_widerlegt(bewegung, proben, bis=math.inf) -> dict:
    """Wann nach einer Bewegung ohne Befehl die Lageprüfung widersprach.

    Gesucht wird ab der letzten bestätigten oder gestützten Probe vor der
    Auslösung (eine Widerlegung danach gehört zu dieser Bewegung; Anheben und
    Tragen sieht die Odometrie nicht, die Widerlegung kann darum auch vor der
    Auslösung liegen) bis ``bis``. ``widerlegt_t``: erste widerlegte Probe,
    ``verlust_t``: Beginn der ersten Verlustfolge (zweimal widerlegt);
    ``vorher``: schon vor dem Beginn der Bewegung widerlegt."""
    t1 = bewegung['ausloesung']
    ab = -math.inf
    for x in proben:
        if x['t'] > t1:
            break
        if x['urteil'] in ('confirmed', 'supported'):
            ab = x['t']
    erst_w = erst_v = None
    for x in proben:
        if x['t'] <= ab or x['t'] >= bis:
            continue
        if erst_w is None and x['urteil'] == 'refuted':
            erst_w = x['t']
        if erst_v is None and x['verlust']:
            erst_v = x['t']
    return {'widerlegt_t': erst_w, 'verlust_t': erst_v,
            'vorher': erst_w is not None and erst_w < bewegung['beginn']}


def wiederfinden_zusammenfassen(b, proben, fehlt, aufz, bewegungen, bew_fehlt, fahrten, pausen,
                                ort, fahrt_um, anfang) -> dict:
    """Auswertung 5 über die ganze Aufzeichnung. ``fahrten`` und ``pausen``
    tragen schon ihre Abschnitte (``lagepruefung``, ``ohne_anlass``); ``ort``
    benennt eine Zeit („nach Fahrt 9“), ``fahrt_um`` findet die Fahrt dazu."""
    w = {'fehlt': fehlt, 'quelle': b.quelle if b is not None else None,
         'aufgezeichnet': (aufgezeichnet_abschnitt(aufz, proben, anfang, math.inf)
                           if aufz else None),
         'bewegung_fehlt': bew_fehlt, 'bewegungen': None, 'gute': None}
    gerechnet = proben is not None and fehlt is None
    if gerechnet:
        ms = np.array([x['ms'] for x in proben], dtype=float)
        ausgesetzt = {}
        for x in proben:
            if x['urteil'] == 'skipped':
                g = ohne_zahlen(x['grund']) or '–'
                ausgesetzt[g] = ausgesetzt.get(g, 0) + 1
        w.update({
            'proben': len(proben),
            'urteile': {u: sum(1 for x in proben if x['urteil'] == u) for u in URTEILE},
            'rechenzeit': ({'median_ms': float(np.median(ms)), 'p95_ms': float(np.percentile(ms, 95)),
                            'max_ms': float(ms.max())} if len(ms) else
                           {'median_ms': None, 'p95_ms': None, 'max_ms': None}),
            'gruende_ausgesetzt': sorted(ausgesetzt.items(), key=lambda kv: -kv[1])[:3],
            'amcl_vor_aufzeichnung': sum(1 for x in proben if x.get('amcl_vor_aufzeichnung')),
            'amcl_vor_aufzeichnung_gewertet': sum(
                1 for x in proben if x.get('amcl_vor_aufzeichnung') and x['urteil'] != 'skipped'),
            'frist_s': float(b.vertrag.POSE_CHECK_TIMEOUT_S),
            'verlust_folge': int(b.vertrag.POSE_CHECK_REFUTED_COUNT)})
        if bewegungen is not None:
            gf = [f for f in fahrten if f.get('ohne_anlass') and f.get('lagepruefung')]
            gp = [p for p in pausen if p.get('ohne_anlass') and p.get('lagepruefung')]
            w['gute'] = {
                'fahrten': len(gf), 'fahrten_alle': len(fahrten),
                'fahrten_mit_verlust': sum(1 for f in gf if f['lagepruefung']['verlust_nach_s']),
                'verluste_fahrten': sum(len(f['lagepruefung']['verlust_nach_s']) for f in gf),
                'widerlegt_fahrten': sum(f['lagepruefung']['urteile']['refuted'] for f in gf),
                'pausen': len(gp),
                'pausen_mit_verlust': sum(1 for p in gp if p['lagepruefung']['verlust_nach_s']),
                'verluste_pausen': sum(len(p['lagepruefung']['verlust_nach_s']) for p in gp)}
    if bewegungen is not None:
        liste = []
        for i, m in enumerate(bewegungen):
            bis = bewegungen[i + 1]['beginn'] if i + 1 < len(bewegungen) else math.inf
            eintrag = {'nach_s': m['beginn'] - anfang, 'wo': ort(m['beginn'])[0],
                       'in_fahrt': fahrt_um(m['beginn']) is not None,
                       'dauer_s': m['ende'] - m['beginn'], 'drehung_grad': m['drehung_grad'],
                       'weg_m': m['weg_m'], 'ausloesungen': m['ausloesungen']}
            for wer, reihe in (('nachgerechnet', proben if gerechnet else None),
                               ('aufgezeichnet', aufz or None)):
                if reihe is None:
                    eintrag[wer] = None
                    continue
                r = bis_widerlegt(m, reihe, bis)
                eintrag[wer] = {
                    'vorher': r['vorher'],
                    'widerlegt_nach_s': (None if r['widerlegt_t'] is None
                                         else r['widerlegt_t'] - m['ausloesung']),
                    'verlust_nach_s': (None if r['verlust_t'] is None
                                       else r['verlust_t'] - m['ausloesung']),
                    'widerlegt_wo': None if r['widerlegt_t'] is None else ort(r['widerlegt_t'])[0]}
            liste.append(eintrag)
        w['bewegungen'] = liste
    return w


def _urteile_text(u) -> str:
    return ', '.join(f"{URTEIL_TEXT[k]} {n}" for k, n in u.items() if n or k != 'unbekannt')


def _sekunden_liste(werte, wie_viele=5) -> str:
    teile = [f"nach {komma(s, 1)} s" for s in werte[:wie_viele]]
    return ', '.join(teile) + (f" und {len(werte) - wie_viele} weitere" if len(werte) > wie_viele else '')


def _verlust_text(abschnitt) -> str:
    """Verlustfolgen eines Abschnitts; eine Folge, die schon vorher begann, zählt dort."""
    v = abschnitt['verlust_nach_s']
    if v:
        return '; Verlust (zweimal widerlegt in Folge) ' + _sekunden_liste(v)
    if abschnitt.get('verlust_laeuft'):
        return '; Verlust schon vorher, die Folge widerlegter Proben läuft weiter'
    return '; nie zweimal widerlegt in Folge'


def lagepruefung_zeilen(lp, aufz=None, einzug='  ') -> list:
    """Zeilen zur Lageprüfung eines Abschnitts (Fahrt oder Pause)."""
    z = []
    if lp:
        text = (f"{einzug}Lageprüfung nachgerechnet (Auswertung 5, wie der Lokalisierer alle "
                f"{komma(LP_TAKT_S, 1)} s): {lp['proben']} Proben: {_urteile_text(lp['urteile'])} "
                f"(direkt bestätigt {lp['direkt']})")
        if lp['verloren_vorher']:
            text += ('; Halteregel des Wächters schon vorher verloren (Stufe a allein: gesperrt '
                     'bis zum Neustart)')
        else:
            gesperrt = {k: n for k, n in lp['arten'].items() if k not in ('confirmed', 'supported')}
            text += (f"; Halteregel des Wächters (ab pruefen, ohne Neusuche): frei "
                     f"{prozent(lp['frei'], lp['proben'])} der Proben")
            if gesperrt:
                text += ', gesperrt: ' + ', '.join(
                    f"{ART_TEXT.get(k, k)} {n}" for k, n in sorted(gesperrt.items(), key=lambda kv: -kv[1]))
            if lp['verloren_ab_s'] is not None:
                text += f"; verloren nach {komma(lp['verloren_ab_s'], 1)} s"
        text += _verlust_text(lp)
        if lp['gruende_widerlegt']:
            text += '; Gründe der widerlegten: ' + '; '.join(
                f"{n}× {g}" for g, n in lp['gruende_widerlegt'])
        if lp['gruende_ausgesetzt']:
            text += '; ausgesetzt: ' + '; '.join(f"{n}× {g}" for g, n in lp['gruende_ausgesetzt'])
        z.append(text)
    if aufz:
        text = (f"{einzug}Lageprüfung aufgezeichnet ({LAGEPRUEFUNG}, Lokalisierer): "
                f"{aufz['proben']} Proben: {_urteile_text(aufz['urteile'])}")
        text += _verlust_text(aufz)
        if aufz['ms_median'] is not None:
            text += (f"; Rechenzeit am Roboter Median {komma(aufz['ms_median'], 1)} ms, höchstens "
                     f"{komma(aufz['ms_max'], 0)} ms")
        if aufz['gemeinsam']:
            text += (f"; gleiches Urteil wie nachgerechnet bei {prozent(aufz['gleich'], aufz['gemeinsam'])} "
                     f"von {aufz['gemeinsam']} gemeinsamen Scans")
        z.append(text)
    return z


def ohne_befehl_regel_zeile(bewegungen, wo='der Fahrt', einzug='  ') -> str | None:
    """Zeile zur Regel „Bewegung ohne Befehl“ in einem Abschnitt; None ohne Daten."""
    if bewegungen is None:
        return None
    text = (f"{einzug}Bewegung ohne Befehl (Regel des Pakets Wiederfinden, aus /odom und "
            f"/cmd_vel_nav nachgerechnet): ")
    if not bewegungen:
        return text + 'keine Auslösung'
    return text + '; '.join(
        f"ab {komma(m['beginn_s'], 1)} s {wo} für {komma(m['dauer_s'], 1)} s, Drehung "
        f"{komma(m['drehung_grad'], 0)}°, Weg {komma(m['weg_m'])} m ({m['ausloesungen']} Auslösungen)"
        for m in bewegungen)


def wiederfinden_zeilen(w) -> list:
    """Zusammenfassung der Auswertung 5 über die ganze Aufzeichnung."""
    if not w:
        return []
    z = ['Lageprüfung und Bewegung ohne Befehl, ganze Aufzeichnung (Auswertung 5, Paket '
         'Wiederfinden):']
    a = w.get('aufgezeichnet')
    if a:
        z.append(f"  Lageprüfung des Lokalisierers aufgezeichnet: {a['proben']} Proben: "
                 f"{_urteile_text(a['urteile'])}; Verlust (zweimal widerlegt in Folge) "
                 f"{len(a['verlust_nach_s'])}-mal"
                 + (f"; Rechenzeit am Roboter Median {komma(a['ms_median'], 1)} ms, höchstens "
                    f"{komma(a['ms_max'], 0)} ms" if a['ms_median'] is not None else '')
                 + (f"; gleiches Urteil wie nachgerechnet bei {prozent(a['gleich'], a['gemeinsam'])} "
                    f"von {a['gemeinsam']} gemeinsamen Scans" if a['gemeinsam'] else ''))
    else:
        z.append(f"  Lageprüfung des Lokalisierers ({LAGEPRUEFUNG}) nicht aufgezeichnet: Sie "
                 f"sendet nur mit wiederfinden ab beobachten.")
    if w.get('fehlt'):
        z.append(f"  Lageprüfung nicht nachgerechnet ({w['fehlt']})")
    else:
        r = w['rechenzeit']
        z.append(f"  Nachgerechnet mit pose_check ({w['quelle']}): Grenzen des Starts 0,85 / 85 % / "
                 f"{VOLLSCAN_PUNKTE} Punkte, Toleranz {komma(LP_TOLERANZ_M)} m / "
                 f"{komma(LP_TOLERANZ_GRAD, 0)}°, alle {komma(LP_TAKT_S, 1)} s; Halteregel wie der "
                 f"Wächter (Frist {komma(w['frist_s'], 1)} s, Verlust nach {w['verlust_folge']} "
                 f"widerlegten Proben in Folge, beginnt mit der Aufzeichnung); {w['proben']} Proben: "
                 f"{_urteile_text(w['urteile'])}; Rechenzeit hier Median {komma(r['median_ms'], 1)} ms, "
                 f"95 % {komma(r['p95_ms'], 1)} ms, höchstens {komma(r['max_ms'], 0)} ms")
        if w['gruende_ausgesetzt']:
            z.append('  Ausgesetzt: ' + '; '.join(f"{n}× {g}" for g, n in w['gruende_ausgesetzt']))
        z.append(f"  Odometrie zum Stempel der AMCL-Pose aus map->odom zurückgerechnet (Pose älter "
                 f"als die Aufzeichnung; der Lokalisierer hat sie beim Empfang aufgelöst): "
                 f"{w.get('amcl_vor_aufzeichnung', 0)} Proben, davon gewertet "
                 f"{w.get('amcl_vor_aufzeichnung_gewertet', 0)}")
        g = w.get('gute')
        if g is None:
            z.append('  Fehlalarme: nicht einzuordnen (ohne /cmd_vel_nav keine Regel „Bewegung '
                     'ohne Befehl“)')
        else:
            z.append(f"  Fahrten ohne Anlass (vor der Fahrt keine Bewegung ohne Befehl zwischen den "
                     f"Fahrten): {g['fahrten']} von {g['fahrten_alle']}; darin Verlust in "
                     f"{g['fahrten_mit_verlust']} Fahrt(en), zusammen {g['verluste_fahrten']}-mal, "
                     f"einzelne widerlegte Proben {g['widerlegt_fahrten']}; Pausen ohne Anlass "
                     f"{g['pausen']}: Verlust in {g['pausen_mit_verlust']}, zusammen "
                     f"{g['verluste_pausen']}-mal. Jeder Verlust dort ist ein Fehlalarm, sofern die "
                     f"Lage stimmte – den wahren Ort kennt das Werkzeug nicht (Wandtrefferquote "
                     f"und Vollscan-Suche daneben lesen).")
    bew = w.get('bewegungen')
    if bew is None:
        z.append('  Bewegung ohne Befehl (Regel des Pakets): nicht nachgerechnet '
                 f"({w.get('bewegung_fehlt') or 'keine Daten'})")
    else:
        z.append(f"  Bewegung ohne Befehl (Regel des Pakets, aus /odom und /cmd_vel_nav): "
                 f"{len(bew)} Bewegung(en), davon in Fahrten "
                 f"{sum(1 for m in bew if m['in_fahrt'])}")
        for m in bew:
            text = (f"    {m['wo']}, ab {komma(m['nach_s'], 1)} s der Aufzeichnung, {komma(m['dauer_s'], 1)} s: "
                    f"Drehung {komma(m['drehung_grad'], 0)}°, Weg {komma(m['weg_m'])} m; ")
            text += _widerlegt_text(m.get('nachgerechnet'), 'nachgerechnet')
            if m.get('aufgezeichnet') is not None:
                text += '; ' + _widerlegt_text(m['aufgezeichnet'], 'aufgezeichnet')
            z.append(text)
    return z


def _widerlegt_text(r, wer) -> str:
    if r is None:
        return f"{wer}: –"
    if r['vorher']:
        return f"{wer}: schon vor der Bewegung widerlegt"
    if r['widerlegt_nach_s'] is None:
        return f"{wer}: bis zur nächsten Bewegung bzw. zum Ende nie widerlegt"

    def wann(s):
        # Anheben und Tragen sieht die Odometrie nicht: widerlegt kann vor der Auslösung liegen
        return (f"{komma(s, 1)} s nach der Auslösung" if s >= 0.0
                else f"{komma(-s, 1)} s vor der Auslösung")
    text = f"{wer}: erste widerlegte Probe {wann(r['widerlegt_nach_s'])} ({r['widerlegt_wo']})"
    if r['verlust_nach_s'] is not None:
        text += f", Verlust (zweimal widerlegt) {wann(r['verlust_nach_s'])}"
    else:
        text += ', nie zweimal in Folge'
    return text


# --- Auswertung 6: Freikommen, was wäre gewesen (Teil A) ---------------------
#
# Paket Freikommen (Entwurf Freikommen 3.8, Teil A; Entscheidung 4.2: offline an
# der Aufzeichnung nachrechnen, ob die strenge Spurregel echte Halte befreit).
# Je Stillstand in einer Fahrt: Spur aus /odom (nur Vorwärtsfahrt, während das
# Fahrtor einen Befehl ungleich null durchließ; geleert bei jeder Fahrt und
# bei Rückwärtsbewegung), Rückweg mit derselben Regel wie das Fahrtor, Anlass
# wie der Knoten freikommen (Befehlsverlauf aus /cmd_vel_nav_raw und
# /cmd_vel_nav), Laserpunkte im Haltebereich und im Rand, Vorschau des
# Haltebereichs, Zähler je Stelle und Fahrt. Ohne Stetigkeit und Lage (nicht
# aufgezeichnet): Was hier „zugelassen“ heißt, hätte das Fahrtor höchstens
# zugelassen. Nur Zahlen: keine Lagen, keine Koordinaten.

FK_HALT_AB_S = 1.0          # Stillstand in einer Fahrt ab so lange
FK_STEHEN_V = 0.01          # Ruhe wie das Fahrtor (FREIKOMMEN_RUHE_MPS)
FK_STEHEN_W = 0.03          # (FREIKOMMEN_RUHE_RADPS)
FK_TOR_FRIST_S = 0.25       # Befehl des Tors so frisch: Fahrt war freigegeben
# Anfrage des Baums: FollowPath gibt nach failure_tolerance (1,5 s) auf, die
# Anfrage kommt danach. Ausgewertet wird so lange nach Beginn des Halts
# (kürzere Halte an ihrem Ende).
FK_ANFRAGE_NACH_S = 2.0
FK_SCAN_UM_S = 0.5          # Scans so nah an der Anfrage zählen (die zwei nächsten)
FK_SCANS = 2
# StopVorne als Polygon (Reihenfolge wie im Kollisionsmonitor)
FK_HALTEBEREICH = ((HALTEBEREICH[1], HALTEBEREICH[2]), (HALTEBEREICH[1], -HALTEBEREICH[2]),
                   (HALTEBEREICH[0], -HALTEBEREICH[2]), (HALTEBEREICH[0], HALTEBEREICH[2]))
FK_HALT_MEHR_ALS = HALT_AB_PUNKTEN - 1
# Zähler wie das Fahrtor (FREIKOMMEN_MAX_JE_STELLE, FREIKOMMEN_MAX_JE_FAHRT,
# FREIKOMMEN_STELLE_M; ein Test hält sie gleich)
FK_JE_STELLE, FK_JE_FAHRT, FK_STELLE_M = 2, 4, 0.46
# Neuer Auslöser (Entscheidung des Projektinhabers vom 14.12.2026, KONZEPT
# 10.23): „Kollisionsmonitor hält vorn, Nav2 will fahren“. Monitor hält vorn:
# mehr als FK_HALT_MEHR_ALS Punkte im Haltebereich (wie oben). Nav2 will
# fahren: Der letzte Befehl des Reglers (/cmd_vel_nav_raw) vor der Anfrage war
# ungleich null und höchstens so alt (der Regler sendet mit 20 Hz; in K-6n
# befahl er an der Türzarge 10 s lang 0,2 rad/s). Nur nachgerechnet, der
# Knoten freikommen nutzt ihn noch nicht.
FK_NAV2_WILL_S = 1.0


def freikommen_bausteine():
    """Spurregel und Befund dieses Stands; ImportError, wenn sie fehlen."""
    from robot_navigation import freikommen_befund, freikommen_gleichlauf, freikommen_spur
    return SimpleNamespace(spur=freikommen_spur, befund=freikommen_befund,
                           gleichlauf=freikommen_gleichlauf)


def freikommen_halte(odom_t, odom_v, odom_w, fahrten) -> list:
    """Stillstände ab FK_HALT_AB_S in Fahrten -> [{'fahrt', 'beginn', 'dauer_s', 't'}].

    ``fahrten``: [{'nr', 'start', 'ende_s'}] (Zeit der Zeitstempel). ``t``: Zeit
    der gespielten Anfrage (FK_ANFRAGE_NACH_S nach Beginn, höchstens das Ende).
    """
    halte = []
    t = np.asarray(odom_t, dtype=float)
    v = np.abs(np.asarray(odom_v, dtype=float))
    w = np.abs(np.asarray(odom_w, dtype=float))
    for f in fahrten:
        drin = (t >= f['start']) & (t <= f['ende_s'])
        idx = np.flatnonzero(drin)
        beginn = None
        for k in list(idx) + [None]:
            steht = k is not None and v[k] <= FK_STEHEN_V and w[k] <= FK_STEHEN_W
            if steht and beginn is None:
                beginn = float(t[k])
            elif not steht and beginn is not None:
                ende = float(t[k]) if k is not None else float(t[idx[-1]])
                if ende - beginn >= FK_HALT_AB_S:
                    halte.append({'fahrt': f['nr'], 'beginn': beginn, 'dauer_s': ende - beginn,
                                  't': min(ende, beginn + FK_ANFRAGE_NACH_S)})
                beginn = None
    return halte


def _befehle_vorher(zeiten, werte, t):
    k = int(np.searchsorted(zeiten, t, side='right')) - 1
    return (zeiten[k], werte[k]) if k >= 0 else (None, None)


def freikommen_teil_a(bs, odom_t, odom_x, odom_y, odom_g, odom_v, odom_w, regler, tor,
                      fahrten, halte) -> list:
    """Spur, Rückweg und Anlass je Halt (ohne Laser; freikommen_scan ergänzt).

    ``regler`` und ``tor``: (t, v, w) von /cmd_vel_nav_raw und /cmd_vel_nav.
    Alles in der Zeit der Zeitstempel. Ändert ``halte`` und gibt sie zurück.
    """
    sp, bf, gleichlauf = bs.spur, bs.befund, bs.gleichlauf
    tor_t = np.asarray(tor[0], dtype=float)
    tor_v = np.asarray(tor[1], dtype=float)
    regler_t = np.asarray(regler[0], dtype=float)
    regler_vw = np.column_stack((np.asarray(regler[1], dtype=float),
                                 np.asarray(regler[2], dtype=float))) if len(regler_t) else None
    ereignisse = []
    for f in fahrten:
        ereignisse.append((f['start'], 0, 'fahrt', f))
    for k, t in enumerate(odom_t):
        ereignisse.append((float(t), 1, 'odom', k))
    for t, v, w in zip(*regler):
        ereignisse.append((float(t), 1, 'regler', (v, w)))
    for t, v, w in zip(*tor):
        ereignisse.append((float(t), 1, 'tor', (v, w)))
    for h in halte:
        ereignisse.append((h['t'], 2, 'halt', h))
    ereignisse.sort(key=lambda e: (e[0], e[1]))
    spur = sp.Spur()
    verlauf = bf.Befehlsverlauf()
    bahn = []
    for t, _rang, art, wert in ereignisse:
        if art == 'fahrt':
            spur.leeren('fahrt', t)
            verlauf.neue_fahrt()
            bahn = []
        elif art == 'regler':
            verlauf.regler(wert[0], wert[1], t)
        elif art == 'tor':
            verlauf.tor(wert[0], wert[1], t)
        elif art == 'odom':
            k = wert
            x, y, g, v = float(odom_x[k]), float(odom_y[k]), float(odom_g[k]), float(odom_v[k])
            bahn.append((t, x, y, g))
            _spur_aufnehmen(spur, t, x, y, g, v, tor_t, tor_v)
        else:
            h = wert
            if not bahn:
                h.update(rueckweg_m=0.0, spur_grund='keine Odometrie', anlass='keine_engstelle',
                         untergrund='kein_weg')
                continue
            _tb, x, y, g = bahn[-1]
            # Wie das Fahrtor seit f62ed4b: nur so weit, wie die Eckenpruefung auf der
            # geraden Rueckfahrt zulaesst (Stand 10)
            zul, grund, _kette = spur.rueckweg_m(x, y, g, t,
                                                 ecke_max_m=gleichlauf.ECKE_MAX_M)
            fenster = [(px, py, pg) for pt, px, py, pg in bahn if t - pt <= bf.GESPERRT_FENSTER_S]
            bewegt = any(math.hypot(px - x, py - y) >= bf.BEWEGT_M
                         or abs(winkel_norm(pg - g)) >= bf.BEWEGT_RAD for px, py, pg in fenster)
            art_a, untergrund = bf.anlass(verlauf.null_s(t), verlauf.alter_s(t),
                                          verlauf.gesperrt_s(t), bewegt, verlauf.zuletzt_fahrt)
            alter = verlauf.alter_s(t)
            nav2_will = bool(verlauf.zuletzt_fahrt and alter <= FK_NAV2_WILL_S)
            befehl = None
            if nav2_will and regler_vw is not None:   # Teil D: was Nav2 zuletzt wollte
                _tz, vw = _befehle_vorher(regler_t, regler_vw, t)
                if vw is not None:
                    befehl = (float(vw[0]), float(vw[1]))
            h.update(rueckweg_m=float(zul), spur_grund=grund or '', anlass=art_a,
                     untergrund=untergrund, lage=(x, y), scans=[],
                     regler_alter_s=None if math.isinf(alter) else float(alter),
                     nav2_will=nav2_will, nav2_befehl=befehl)
    return halte


def freikommen_scan(bs, h, ts, punkte_basis, laser_lage):
    """Einen Scan (Punkte in base_link, Nx2) zu einem Halt merken (die zwei nächsten)."""
    if abs(ts - h['t']) > FK_SCAN_UM_S or 'scans' not in h:
        return
    lx, ly = float(laser_lage[0]), float(laser_lage[1])
    punkte = [(float(x), float(y), math.degrees(math.atan2(y - ly, x - lx)) % 360.0)
              for x, y in punkte_basis]
    bf = bs.befund
    eintrag = (abs(ts - h['t']), {
        'halt': bf.punkte_im_haltebereich(punkte, FK_HALTEBEREICH),
        'rand': bf.punkte_im_rand(punkte),
        'vorschau': bf.haltebereich_vorschau_m(punkte, FK_HALTEBEREICH, FK_HALT_MEHR_ALS,
                                               bs.spur.RUECK_MAX_M)})
    h['scans'] = sorted(h['scans'] + [eintrag], key=lambda e: e[0])[:FK_SCANS]


def freikommen_entscheiden(bs, halte) -> list:
    """Je Halt das Ergebnis wie Knoten und Fahrtor (ohne Stetigkeit und Lage)."""
    sp, bf = bs.spur, bs.befund
    stellen = {}
    for h in halte:
        if 'scans' not in h:
            h['ergebnis'] = h.get('spur_grund') or 'nicht berechnet'
            continue
        zaehler = stellen.setdefault(h['fahrt'], bf.Stellen(FK_JE_STELLE, FK_JE_FAHRT,
                                                             FK_STELLE_M))
        scans = [s for _, s in h.pop('scans')]
        h['scans'] = len(scans)
        h['haltebereich'] = max((s['halt'] for s in scans), default=None)
        h['rand'] = min((s['rand'] for s in scans), default=None)
        h['vorschau_m'] = min((s['vorschau'] for s in scans), default=None)
        # Neuer Auslöser (KONZEPT 10.23): nur mit Scan beurteilbar
        h['monitor_haelt'] = (None if h['haltebereich'] is None
                              else h['haltebereich'] > FK_HALT_MEHR_ALS)
        h['ausloeser_neu'] = (None if h['monitor_haelt'] is None
                              else bool(h['monitor_haelt'] and h.get('nav2_will')))
        lage = h.pop('lage', None)
        h['ziel_m'] = None
        if not scans:
            h['ergebnis'] = 'kein_scan'
        elif h['haltebereich'] > FK_HALT_MEHR_ALS:
            h['ergebnis'] = 'haltebereich_belegt'
        elif h['anlass'] != bf.ANLASS_REGLER:
            h['ergebnis'] = h['anlass']
        elif h['rand'] <= bf.PUNKTE_MEHR_ALS:
            h['ergebnis'] = 'nichts_im_rand'
        else:
            if lage is not None:
                zaehler.halt(*lage)
            if not zaehler.rueckfahrt_erlaubt():
                h['ergebnis'] = 'versuche'
            elif h['vorschau_m'] < sp.ZUL_MIN_M - 1e-9:
                h['ergebnis'] = 'wuerde_belegt'
            elif h['rueckweg_m'] < sp.ZUL_MIN_M - 1e-9:
                h['ergebnis'] = h['spur_grund'] or sp.GRUND_SPUR_ZU_KURZ
            else:
                h['ergebnis'] = 'zugelassen'
                h['ziel_m'] = (min(h['rueckweg_m'], h['vorschau_m'], sp.RUECK_MAX_M)
                               - 2.0 * sp.ANHALTEWEG_M)
                zaehler.rueckfahrt()
    return halte


def freikommen_zusammenfassen(halte, fehlt=None) -> dict:
    """Auswertung 6 über die ganze Aufzeichnung (nur Zahlen)."""
    if fehlt:
        return {'fehlt': fehlt}
    ergebnisse = {}
    for h in halte:
        ergebnisse[h['ergebnis']] = ergebnisse.get(h['ergebnis'], 0) + 1
    ziele = [h['ziel_m'] for h in halte if h.get('ziel_m') is not None]
    regler = [h for h in halte if h.get('anlass') == 'regler']
    return {
        'halte': [{k: h.get(k) for k in ('fahrt', 'dauer_s', 'anlass', 'untergrund',
                                         'rueckweg_m', 'spur_grund', 'haltebereich', 'rand',
                                         'vorschau_m', 'ergebnis', 'ziel_m', 'scans',
                                         'monitor_haelt', 'nav2_will', 'regler_alter_s',
                                         'ausloeser_neu')}
                  for h in halte],
        'anzahl': len(halte), 'anlass_regler': len(regler), 'ergebnisse': ergebnisse,
        'ausloeser_neu': sum(1 for h in halte if h.get('ausloeser_neu')),
        'zugelassen': len(ziele), 'ziel_median_m': _median(ziele) if ziele else None,
        'ziel_max_m': max(ziele) if ziele else None,
        'haltebereich_belegt_bei_regler': sum(
            1 for h in regler if (h.get('haltebereich') or 0) > FK_HALT_MEHR_ALS),
        'spur_bei_regler': {g: sum(1 for h in regler if (h.get('spur_grund') or 'zulässig') == g)
                            for g in sorted({h.get('spur_grund') or 'zulässig' for h in regler})},
    }


def freikommen_zeilen(z) -> list:
    """Zeilen der Auswertung 6 (keine Koordinaten)."""
    if not z:
        return []
    kopf = ('Freikommen, was wäre gewesen (Auswertung 6, Teil A; Spurregel und Befund dieses '
            'Stands, ohne Stetigkeit und Lage gerechnet – obere Schranke)')
    if z.get('fehlt'):
        return [f'{kopf}: nicht berechnet ({z["fehlt"]})']
    zeilen = [f"{kopf}: {z['anzahl']} Halt(e) ab {komma(FK_HALT_AB_S, 0)} s in Fahrten, davon "
              f"Anlass Regler {z['anlass_regler']}; Rückfahrt zugelassen {z['zugelassen']}"
              + (f" (Ziel Median {komma(z['ziel_median_m'])} m, höchstens "
                 f"{komma(z['ziel_max_m'])} m)" if z['zugelassen'] else '')
              + '; Ergebnisse: ' + (', '.join(f'{k} {v}' for k, v in sorted(
                  z['ergebnisse'].items())) or 'keine')
              + f"; neuer Auslöser (Kollisionsmonitor hält vorn, Nav2 will fahren; KONZEPT "
              f"10.23) erfüllt {z.get('ausloeser_neu', 0)}"]
    if z['anlass_regler']:
        zeilen.append('  Bei Anlass Regler: Haltebereich belegt '
                      f"{z['haltebereich_belegt_bei_regler']}; Spurregel: "
                      + ', '.join(f'{k} {v}' for k, v in z['spur_bei_regler'].items()))
    for nr, h in enumerate(z['halte'], 1):
        teile = [f"Anlass {h['anlass']}" + (f" ({h['untergrund']})" if h.get('untergrund')
                                            else ''),
                 f"Rückweg nach der Spurregel {komma(h['rueckweg_m'] or 0.0)} m"
                 + (f" ({h['spur_grund']})" if h.get('spur_grund') else '')]
        if h.get('scans'):
            teile.append(f"Haltebereich {h['haltebereich']} und Rand {h['rand']} Punkte, "
                         f"Vorschau {komma(h['vorschau_m'])} m")
        else:
            teile.append('kein Scan')
        alter = h.get('regler_alter_s')
        teile.append('neuer Auslöser ' + ({True: 'ja', False: 'nein'}.get(
            h.get('ausloeser_neu'), 'nicht beurteilbar')) + ' (Monitor hält vorn: '
            + ({True: 'ja', False: 'nein'}.get(h.get('monitor_haelt'), '?'))
            + ', Nav2 will fahren: ' + ('ja' if h.get('nav2_will') else 'nein')
            + (f", letzter Reglerbefehl vor {komma(alter, 1)} s" if alter is not None
               else ', kein Reglerbefehl') + ')')
        ergebnis = h['ergebnis'] + (f", Ziel {komma(h['ziel_m'])} m" if h.get('ziel_m')
                                    is not None else '')
        zeilen.append(f"  Halt {nr} (Fahrt {h['fahrt']}, {komma(h['dauer_s'], 1)} s): "
                      + '; '.join(teile) + f' → {ergebnis}')
    return zeilen


# --- Auswertung 6, Teil D: Annäherung statt Halt (Weg B, KONZEPT 10.23) ------
#
# Was hätte der Kollisionsmonitor an diesem Halt durchgelassen, wenn vorn
# statt des Haltebereichs StopVorne (Aktion stop: jede Bewegung null) eine
# „Annäherung“ wirkte (Aktion approach)? Nachgerechnet wie
# nav2_collision_monitor 1.1.20 (Humble, Stand des Roboters):
# Polygon::getCollisionTime mit projectState/transformPoints (kinematics.cpp)
# und dem Strahlverfahren Polygon::isPointInside. Polygon: die gepolsterte
# eigene Kontur (local_costmap/published_footprint: footprint plus
# footprint_padding, turn_area.BODY). Vorgaben von Nav2: time_before_collision
# 2,0 s, simulation_time_step 0,1 s, max_points 3. Ergebnis je Befehl:
# frei (keine Berührung in 2,0 s), Halt (schon jetzt mindestens 3 Punkte in
# der Kontur oder Berührung im ersten Schritt) oder gebremst auf t / 2,0 s.
# Nur nachgerechnet; am Roboter wirkt weiter StopVorne.

FD_ZEIT_S = 2.0
FD_SCHRITT_S = 0.1
FD_MAX_PUNKTE = 3
FD_BEFEHLE = (('links drehen', 0.0, 0.2), ('rechts drehen', 0.0, -0.2),
              ('gerade zurück', -0.036, 0.0), ('vorwärts', 0.05, 0.0))
FD_SCANS = 2


def fd_kontur():
    """Gepolsterte eigene Kontur als Polygon (wie published_footprint)."""
    from robot_navigation import turn_area
    hinten, vorn, halb = turn_area.BODY
    return ((vorn, halb), (vorn, -halb), (hinten, -halb), (hinten, halb))


def _fd_drin(x, y, poly) -> bool:
    """Polygon::isPointInside (Strahl nach X+, ungerade Schnitte: innen)."""
    drin = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (y <= yj) == (y > yi):
            x_schnitt = xj + (y - yj) * (xi - xj) / (yi - yj)
            if x_schnitt > x:
                drin = not drin
        j = i
    return drin


def fd_punkte_drin(punkte, poly) -> int:
    return sum(1 for x, y in punkte if _fd_drin(x, y, poly))


def annaeherung_zeit(punkte, v, w, poly, zeit_s=FD_ZEIT_S, schritt_s=FD_SCHRITT_S,
                     max_punkte=FD_MAX_PUNKTE) -> float:
    """Polygon::getCollisionTime: -1 frei, 0 Halt, sonst Zeit bis zur Berührung.

    ``punkte``: [(x, y)] in base_link. Wie Nav2: statisch ab ``max_punkte``
    Punkten Halt; dann je Schritt die Lage mit (v, w) weiterrechnen, die
    Punkte in die neue Lage drehen und bei mehr als ``max_punkte`` die Zeit zu
    Beginn des Schritts melden.
    """
    if fd_punkte_drin(punkte, poly) >= max_punkte:
        return 0.0
    px = py = pt = 0.0
    vx, vy = float(v), 0.0
    zeit = 0.0
    while zeit <= zeit_s:
        theta = float(w) * schritt_s
        px += vx * schritt_s
        py += vy * schritt_s
        pt += theta
        vx, vy = (vx * math.cos(theta) - vy * math.sin(theta),
                  vx * math.sin(theta) + vy * math.cos(theta))
        c, s_ = math.cos(pt), math.sin(pt)
        bewegt = [((x - px) * c + (y - py) * s_, -(x - px) * s_ + (y - py) * c)
                  for x, y in punkte]
        if fd_punkte_drin(bewegt, poly) > max_punkte:
            return zeit
        zeit += schritt_s
    return -1.0


def annaeherung_scan(h, ts, punkte_basis):
    """Teil D an einem Scan (die zwei nächsten an der Anfrage zählen)."""
    if abs(ts - h['t']) > FK_SCAN_UM_S:
        return
    poly = fd_kontur()
    punkte = [(float(x), float(y)) for x, y in punkte_basis]
    zeiten = {name: annaeherung_zeit(punkte, v, w, poly) for name, v, w in FD_BEFEHLE}
    if h.get('nav2_befehl') is not None:
        zeiten['Nav2-Befehl'] = annaeherung_zeit(punkte, *h['nav2_befehl'], poly)
    eintrag = (abs(ts - h['t']), {'kontur': fd_punkte_drin(punkte, poly), 'zeiten': zeiten})
    h['fd_scans'] = sorted(h.get('fd_scans', []) + [eintrag], key=lambda e: e[0])[:FD_SCANS]


def _fd_schlechter(a, b):
    """Die strengere von zwei Zeiten (-1 frei ist die mildeste)."""
    if a is None:
        return b
    if a < 0:
        return b
    if b < 0:
        return a
    return min(a, b)


def annaeherung_zusammenfassen(halte, fehlt=None) -> dict:
    """Teil D über die ganze Aufzeichnung (nur Zahlen, ohne Lagen)."""
    if fehlt:
        return {'fehlt': fehlt}
    zeilen = []
    for h in halte:
        scans = [e for _, e in h.pop('fd_scans', [])]
        eintrag = {'fahrt': h.get('fahrt'), 'dauer_s': h.get('dauer_s'), 'scans': len(scans),
                   'nav2_befehl': (list(h['nav2_befehl']) if h.get('nav2_befehl') is not None
                                   else None)}
        if scans:
            eintrag['kontur'] = max(e['kontur'] for e in scans)
            zeiten = {}
            for e in scans:
                for name, t in e['zeiten'].items():
                    zeiten[name] = _fd_schlechter(zeiten.get(name), t)
            eintrag['zeiten'] = zeiten
        zeilen.append(eintrag)
    mit = [e for e in zeilen if e.get('zeiten')]

    def frei(e, name):
        t = e['zeiten'].get(name)
        return t is not None and t < 0
    return {
        'halte': zeilen, 'anzahl': len(zeilen), 'mit_scan': len(mit),
        'nav2_frei': sum(1 for e in mit if frei(e, 'Nav2-Befehl')),
        'nav2_bekannt': sum(1 for e in mit if 'Nav2-Befehl' in e['zeiten']),
        'wegdrehen_frei': sum(1 for e in mit if frei(e, 'links drehen')
                              or frei(e, 'rechts drehen')),
        'zurueck_frei': sum(1 for e in mit if frei(e, 'gerade zurück')),
        'kontur_belegt': sum(1 for e in mit if e['kontur'] >= FD_MAX_PUNKTE),
    }


def _fd_text(t) -> str:
    if t is None:
        return '?'
    if t < 0:
        return 'frei'
    if t <= 0.0:
        return 'Halt'
    return f'gebremst auf {komma(100.0 * t / FD_ZEIT_S, 0)} % (Berührung nach {komma(t, 1)} s)'


def annaeherung_zeilen(z) -> list:
    """Zeilen der Auswertung 6 Teil D (keine Koordinaten)."""
    if not z:
        return []
    kopf = ('Freikommen, Annäherung statt Halt (Auswertung 6, Teil D; Weg B, KONZEPT 10.23; '
            'nachgerechnet wie nav2_collision_monitor unter Humble (approach) mit der '
            f'gepolsterten Kontur, {komma(FD_ZEIT_S, 1)} s voraus, Schritt {komma(FD_SCHRITT_S, 1)} s, Halt '
            f'ab {FD_MAX_PUNKTE} Punkten)')
    if z.get('fehlt'):
        return [f'{kopf}: nicht berechnet ({z["fehlt"]})']
    zeilen = [f"{kopf}: {z['anzahl']} Halt(e), mit Scan {z['mit_scan']}; Nav2-Befehl frei "
              f"{z['nav2_frei']} von {z['nav2_bekannt']}, Wegdrehen (links oder rechts) frei "
              f"{z['wegdrehen_frei']}, gerade zurück frei {z['zurueck_frei']}, Kontur schon "
              f"belegt {z['kontur_belegt']}"]
    for nr, e in enumerate(z['halte'], 1):
        kopf_h = f"  Halt {nr} (Fahrt {e['fahrt']}, {komma(e['dauer_s'] or 0.0, 1)} s): "
        if not e.get('zeiten'):
            zeilen.append(kopf_h + 'kein Scan')
            continue
        teile = [f"Kontur {e['kontur']} Punkte"]
        if e.get('nav2_befehl') is not None:
            v, w = e['nav2_befehl']
            teile.append(f"Nav2-Befehl ({komma(v)} m/s, {komma(w)} rad/s): "
                         + _fd_text(e['zeiten'].get('Nav2-Befehl')))
        else:
            teile.append('Nav2-Befehl: keiner')
        teile += [f'{name}: ' + _fd_text(e['zeiten'].get(name)) for name, _, _ in FD_BEFEHLE]
        zeilen.append(kopf_h + '; '.join(teile))
    return zeilen


# --- Auswertung 6, Teil B: beide Regeln an echten Halten (P-G1) -------------
#
# Folgepaket „Spur rückwärts“ (KONZEPT 10.19, Entwurf 7.2 P-G1): Lohnt die
# gebogene Spur? Je Halt in einer Fahrt beide Regeln – gerade (freikommen_spur,
# Teil A) und gebogen (freikommen_weg) –, der erlaubte Rückweg und der Grund
# einer Ablehnung; dazu wie Amadeus in den letzten 0,4 m Gehäuseweg vor dem
# Halt fuhr (Drehen auf der Stelle, Bogen, Pendeln, Stückwechsel) und ob die
# Drehung, die der Regler wollte, nach dem erlaubten Rückweg frei wäre (aus
# dem Scan am Halt und dem eben überstrichenen Weg; sonst „nicht bestimmbar“).
# Gebogene Spur wie das Fahrtor sie im Modus mission aufnähme: jede
# Odometrienachricht in einer Fahrt, Drehlagen nur nach einer Drehung des
# Fahrtors (/cmd_vel_nav) gleichen Vorzeichens, Räder gegen Kreisel, wenn ein
# Radthema da ist (/fusion/hwt601/wheel_odom_raw oder die Encoderstände in
# /base_hardware/state_json), sonst ohne diese Prüfung (im Bericht vermerkt).
# Wie Teil A ohne Stetigkeit und Lage: eine obere Schranke. Nur Zahlen.

# Themen, die die Auswertung auch liest (ältere Aufzeichnungen haben sie nicht;
# seit dem Aufzeichner dieses Stands stehen sie in THEMEN)
ZUSATZ_LESEN = (RAD_ODOM, KREISEL_ROH)
FKB_FENSTER_M = 0.40        # letzte 0,4 m Gehäuseweg (Weg der schnellsten Ecke) vor dem Halt
FKB_PENDEL_GRAD = 1.0       # ein Wechsel der Drehrichtung zählt ab so viel Drehung zurück
FKB_GERADE_GRAD = 1.0       # weniger Drehung im Fahren: gerade, kein Bogenhalbmesser
# „Gedreht seit dem letzten Fahrstück“ (Entwurf 4, Zeile Auswertung 6): ein
# Fahrstück sind zusammenhängende Fahrschritte (gerade oder Bogen) mit so viel
# Achsweg; eine Zelle der lokalen Kostenkarte (wie LUECKE_M), damit kleines
# Vorrücken beim Ausrichten nicht als Fahrstück zählt
FKB_FAHRSTUECK_M = 0.05
FKB_UEBERSTRICHEN_S = 25.0  # so lange gilt eben befahrene Fläche als frei (SPUR_ALTER_S)
FKB_RASTER_M = 0.03         # Raster für „gesehen oder überstrichen“
FKB_DREH_SCHRITT_GRAD = 1.0
FKB_SICHT_ZUGABE_M = 0.02   # ein Strahl sieht eine Stelle frei, wenn er so viel weiter reicht
FKB_SICHT_S = 10.0          # Scans so lange vor dem Halt zeigen, wo eben frei war
FKB_SICHT_TAKT_S = 0.5      # davon einer je so viel Zeit
FKB_ZIELPUNKT_VOR_S = 1.0   # Zielpunkt des Reglers bis so lange vor dem Halt
FKB_PUNKTE_MEHR_ALS = 3     # wie StopVorne und die eigene Kontur (turn_area)
FKB_RAD_ALTER_S = 0.15      # Raddrehung nur, wenn das Radthema so dicht ist
DREH_KLASSEN = ((3.0, 'bis 3°'), (10.0, '3–10°'), (26.0, '10–26°'), (31.0, '26–31°'),
                (45.0, '31–45°'), (math.inf, 'über 45°'))
BOGEN_KLASSEN = ((0.4, 'unter 0,4 m'), (0.8, '0,4–0,8 m'), (1.5, '0,8–1,5 m'),
                 (3.0, '1,5–3 m'), (math.inf, 'über 3 m'))


def freikommen_weg_baustein():
    """Regel der gebogenen Spur dieses Stands; ImportError, wenn sie fehlt."""
    from robot_navigation import freikommen_weg
    return freikommen_weg


def raeder_aus_radodom(t, w):
    """Drehrate laut Rädern (rad/s) aus /fusion/hwt601/wheel_odom_raw."""
    return np.asarray(t, dtype=float), np.asarray(w, dtype=float)


def raeder_aus_basis(basis, takt=KETTE_TAKT_S):
    """Drehrate laut Rädern aus den Encoderständen von base_hardware (Auswertung 3)."""
    bt = np.asarray(basis.get('t', []), dtype=float)
    if len(bt) < 3 or not basis.get('je_umdrehung'):
        return None
    zeiten = np.arange(bt.min(), bt.max(), takt)
    links = encoder_drehzahl(bt, basis.get('enc_l', []), zeiten, basis['je_umdrehung'])
    rechts = encoder_drehzahl(bt, basis.get('enc_r', []), zeiten, basis['je_umdrehung'])
    w = rad_drehrate(links, rechts)
    gut = np.isfinite(w)
    if gut.sum() < 3:
        return None
    return zeiten[gut], w[gut]


def drehung_je_intervall(odom_t, quelle, alter_s=FKB_RAD_ALTER_S):
    """Drehung laut Rädern zwischen zwei Odometrienachrichten (rad), NaN ohne Daten.

    ``quelle``: (t, w) mit Drehrate laut Rädern. Trapezregel, linear
    zwischen den Proben; ein Intervall ohne Probe näher als ``alter_s``
    an beiden Enden bleibt NaN.
    """
    t_o = np.asarray(odom_t, dtype=float)
    aus = np.full(len(t_o), np.nan)
    if quelle is None or len(quelle[0]) < 2 or len(t_o) < 2:
        return aus
    t_r, w_r = (np.asarray(a, dtype=float) for a in quelle)
    ordnung = np.argsort(t_r)
    t_r, w_r = t_r[ordnung], w_r[ordnung]
    kum = np.concatenate([[0.0], np.cumsum(0.5 * (w_r[1:] + w_r[:-1]) * np.diff(t_r))])
    innen = (t_o >= t_r[0]) & (t_o <= t_r[-1])
    k = np.searchsorted(t_r, t_o)
    naechst = np.minimum(np.abs(t_r[np.clip(k, 0, len(t_r) - 1)] - t_o),
                         np.abs(t_r[np.clip(k - 1, 0, len(t_r) - 1)] - t_o))
    stand = np.interp(t_o, t_r, kum)
    gut = innen & (naechst <= alter_s)
    aus[1:] = np.where(gut[1:] & gut[:-1], np.diff(stand), np.nan)
    aus[0] = 0.0 if gut[0] else np.nan
    return aus


def letzte_bewegung(fwm, lagen, fenster_m=FKB_FENSTER_M) -> dict:
    """Wie Amadeus in den letzten ``fenster_m`` Gehäuseweg vor dem Halt fuhr.

    ``lagen``: Odometrielagen (x, y, Gier) der Fahrt bis zum Halt (alt -> neu),
    im Abstand der Spur ausgedünnt. Drehen auf der Stelle: Schritte, in
    denen die Achse unter einem Fünftel des Eckenwegs läuft; Bogenhalbmesser:
    Achsweg der übrigen Schritte durch ihre Drehung (unter FKB_GERADE_GRAD:
    gerade); Pendeln: Wechsel der Drehrichtung ab FKB_PENDEL_GRAD;
    Stückwechsel wie die Regel der gebogenen Spur.

    Dazu, ohne Fenster: auf der Stelle gedreht seit dem letzten Fahrstück
    (``dreh_seit_fahrt_grad``, Summe der Beträge; Fahrstück: zusammenhängende
    Fahrschritte mit mindestens FKB_FAHRSTUECK_M Achsweg). Eine Drehung vor
    einer geraden Anfahrt zählt dort nicht, im Fenster der 0,4 m schon
    (``dreh_stelle_grad``). ``fahrstueck``: ob es eines gab (sonst ab Beginn
    der Lagen gezählt).
    """
    lagen = fwm.ausduennen(lagen)
    # rückwärts bis zum letzten Fahrstück; die Drehung kurzer Fahrstücke
    # (unter FKB_FAHRSTUECK_M, auch ihre Übergangsschritte) zählt mit
    seit, fahr, fahr_dreh, fahrstueck = 0.0, 0.0, 0.0, False
    for a, b in zip(reversed(lagen[:-1]), reversed(lagen[1:])):
        d = fwm.eckenabstand(a, b)
        ds = math.hypot(b[0] - a[0], b[1] - a[1])
        dth = abs(fwm.wickeln(b[2] - a[2]))
        if ds < 0.2 * d:
            seit += dth + fahr_dreh
            fahr = fahr_dreh = 0.0
        else:
            fahr += ds
            fahr_dreh += dth
            if fahr >= FKB_FAHRSTUECK_M - 1e-9:
                fahrstueck = True
                break
    if not fahrstueck:
        seit += fahr_dreh
    wahl = [lagen[-1]]
    weg = 0.0
    for p in reversed(lagen[:-1]):
        d = fwm.eckenabstand(p, wahl[-1])
        if weg + d > fenster_m + 1e-9:
            break
        weg += d
        wahl.append(p)
    wahl.reverse()
    stelle = stelle_netto = fahr_dreh = achs = netto = 0.0
    richtung, gegen, pendeln = 0, 0.0, 0
    for a, b in zip(wahl, wahl[1:]):
        d = fwm.eckenabstand(a, b)
        ds = math.hypot(b[0] - a[0], b[1] - a[1])
        dth = fwm.wickeln(b[2] - a[2])
        netto += dth
        if ds < 0.2 * d:
            stelle += abs(dth)
            stelle_netto += dth
        else:
            fahr_dreh += dth
            achs += ds
        if richtung == 0:
            gegen += dth
            if abs(gegen) >= math.radians(FKB_PENDEL_GRAD):
                richtung, gegen = (1 if gegen > 0 else -1), 0.0
        elif dth * richtung >= 0.0:
            gegen = 0.0
        else:
            gegen += abs(dth)
            if gegen >= math.radians(FKB_PENDEL_GRAD):
                pendeln += 1
                richtung, gegen = -richtung, 0.0
    bogen = (achs / abs(fahr_dreh) if abs(fahr_dreh) >= math.radians(FKB_GERADE_GRAD)
             else None)
    return {'gehaeuseweg_m': weg, 'dreh_stelle_grad': math.degrees(stelle),
            'dreh_stelle_netto_grad': math.degrees(stelle_netto),
            'dreh_netto_grad': math.degrees(netto), 'achsweg_m': achs,
            'bogen_m': bogen, 'pendeln': pendeln, 'stueckwechsel': fwm.stueckwechsel(wahl),
            'dreh_seit_fahrt_grad': math.degrees(seit), 'fahrstueck': fahrstueck}


def _verknuepfen(a, b):
    """Lage b (im Rahmen von a) in den Rahmen von a's Eltern."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2])


def _relativ(a, b):
    """Lage b im Rahmen der Lage a."""
    c, s = math.cos(a[2]), math.sin(a[2])
    dx, dy = b[0] - a[0], b[1] - a[1]
    return (c * dx + s * dy, -s * dx + c * dy, b[2] - a[2])


def _lage_bei(odom_t, x, y, g, t):
    k = int(np.searchsorted(odom_t, t, side='right')) - 1
    return None if k < 0 else (float(x[k]), float(y[k]), float(g[k]))


def freikommen_teil_b(fwm, odom_t, odom_x, odom_y, odom_g, odom_v, odom_w, tor, raeder_dth,
                      fahrten, halte, voraus=()) -> list:
    """Gebogene Spur, Rückweg und letzte Bewegung je Halt (ohne Laser).

    ``tor``: (t, v, w) von /cmd_vel_nav; ``raeder_dth``: Drehung laut Rädern
    je Odometrieintervall (``drehung_je_intervall``) oder None; ``voraus``:
    (t, x, y) des Zielpunkts im Rahmen von Amadeus. Ergänzt je Halt ``b``.
    """
    odom_t = np.asarray(odom_t, dtype=float)
    ereignisse = [(f['start'], 0, 'fahrt', f) for f in fahrten]
    ereignisse += [(float(t), 1, 'odom', k) for k, t in enumerate(odom_t)]
    ereignisse += [(float(t), 1, 'tor', w) for t, _v, w in zip(*tor)]
    ereignisse += [(h['t'], 2, 'halt', h) for h in halte]
    ereignisse.sort(key=lambda e: (e[0], e[1]))
    ohne_raeder = raeder_dth is None
    aufn, fahrt = None, None
    for t, _rang, art, wert in ereignisse:
        if art == 'fahrt':
            aufn, fahrt = fwm.Aufnahme(ohne_raeder=ohne_raeder), wert
        elif aufn is None:
            continue
        elif art == 'tor':
            aufn.befehl(t, wert)
        elif art == 'odom':
            k = wert
            if not fahrt['start'] <= t <= fahrt['ende_s'] or k == 0:
                continue
            dth_k = fwm.wickeln(float(odom_g[k]) - float(odom_g[k - 1]))
            dth_r = None
            if not ohne_raeder:
                dth_r = float(raeder_dth[k]) if np.isfinite(raeder_dth[k]) else None
                if dth_r is None:
                    aufn.spur.leeren('raeder_fehlen')
                    continue
            aufn.odom(t, float(odom_x[k]), float(odom_y[k]), float(odom_g[k]),
                      float(odom_v[k]), float(odom_w[k]), dth_k, dth_r)
        else:
            h = wert
            q = _lage_bei(odom_t, odom_x, odom_y, odom_g, t)
            if q is None or h['fahrt'] != fahrt['nr']:
                continue
            rw = fwm.rueckweg(aufn.spur, q, t, mit_frist=True)
            rw0 = fwm.rueckweg(aufn.spur, q, t, mit_frist=False)
            drin = (odom_t >= fahrt['start']) & (odom_t <= t)
            idx = np.flatnonzero(drin)
            lagen = [(float(odom_x[i]), float(odom_y[i]), float(odom_g[i])) for i in idx]
            jung = idx[odom_t[idx] >= t - FKB_UEBERSTRICHEN_S]
            ueber = [(float(odom_x[i]), float(odom_y[i]), float(odom_g[i]))
                     for i in jung[::3]] + [q]
            ziel = None
            vor = [v for v in voraus if h['beginn'] - FKB_ZIELPUNKT_VOR_S <= v[0] <= t]
            if vor:
                tv, vx, vy = vor[-1]
                lage_v = _lage_bei(odom_t, odom_x, odom_y, odom_g, tv)
                if lage_v is not None:
                    ziel = _verknuepfen(lage_v, (vx, vy, 0.0))[:2]
            h['b'] = {
                'grund': rw.grund, 'zulaessig': rw.zulaessig,
                'gehaeuseweg_m': rw.gehaeuseweg_m, 'achsweg_m': rw.achsweg_m,
                'drehanteil_m': rw.drehanteil_m, 'stueckwechsel_abschnitt': rw.stueckwechsel,
                'gekuerzt': rw.gekuerzt, 'zulaessig_ohne_frist': rw0.zulaessig,
                'ohne_drehpruefung': ohne_raeder,
                'geleert': dict(aufn.geleert),
                'vorher': letzte_bewegung(fwm, lagen) if lagen else None,
                # nur intern (Lagen bleiben in dieser Funktion und der nächsten)
                '_q': q, '_lagen': rw.lagen, '_sigma': rw.sigma, '_ueber': ueber,
                '_ziel': ziel, '_scan': None, '_sicht': []}
    return halte


def freikommen_b_scan(h, ts, scan, laser_lage, lage_odom):
    """Scans eines Halts merken (Rohstrahlen): den nächsten an der Anfrage
    (``_scan``, für Punkte im Weg) und je FKB_SICHT_TAKT_S einen aus den
    FKB_SICHT_S davor (``_sicht``, wo Amadeus eben frei sah)."""
    b = h.get('b')
    if b is None or lage_odom is None or not (
            h['t'] - FKB_SICHT_S <= ts <= h['t'] + FK_SCAN_UM_S):
        return
    eintrag = (float(ts), scan, tuple(float(v) for v in laser_lage), tuple(lage_odom))
    if abs(ts - h['t']) <= FK_SCAN_UM_S and (
            b['_scan'] is None or abs(ts - h['t']) < abs(b['_scan'][0] - h['t'])):
        b['_scan'] = eintrag
    if not b['_sicht'] or ts - b['_sicht'][-1][0] >= FKB_SICHT_TAKT_S:
        b['_sicht'].append(eintrag)


def _scanpunkte(scan, laser_lage):
    """(Punkte in base_link Nx2, Richtung vom Laser in Grad) aller gültigen Strahlen."""
    r = np.asarray(scan['ranges'], dtype=float)
    a = scan['angle_min'] + scan['angle_increment'] * np.arange(len(r))
    gut = np.isfinite(r) & (r >= max(scan['range_min'], 0.0)) & (r <= scan['range_max'])
    lx, ly, lg = laser_lage
    richtung = a[gut] + lg
    punkte = np.stack([lx + r[gut] * np.cos(richtung), ly + r[gut] * np.sin(richtung)], axis=1)
    return punkte, np.degrees(richtung) % 360.0


def _im_mast(richtung_grad):
    from robot_navigation import turn_area
    a, b = turn_area.MAST_SECTOR_DEG
    r = np.asarray(richtung_grad, dtype=float) % 360.0
    return (r >= a) & (r <= b)


def _in_rechteck(px, py, rechteck):
    hinten, vorn, halb = rechteck
    return (px >= hinten) & (px <= vorn) & (np.abs(py) <= halb)


def _scan_in_odom(eintrag):
    """(Punkte Nx2 im Odometrierahmen, Lage des Lasers im Odometrierahmen)."""
    _ts, scan, laser_lage, lage = eintrag
    punkte, richt = _scanpunkte(scan, laser_lage)
    punkte = punkte[~_im_mast(richt)]
    c, s = math.cos(lage[2]), math.sin(lage[2])
    welt = np.stack([lage[0] + c * punkte[:, 0] - s * punkte[:, 1],
                     lage[1] + s * punkte[:, 0] + c * punkte[:, 1]], axis=1)
    return welt, _verknuepfen(lage, laser_lage)


def _durchsehen(eintrag, laser_odom, wx, wy):
    """Reicht ein Strahl des Scans über die Stellen (wx, wy) hinaus (nicht im Mast)?"""
    _ts, scan, laser_lage, lage = eintrag
    dx, dy = wx - laser_odom[0], wy - laser_odom[1]
    dist = np.hypot(dx, dy)
    winkel = np.arctan2(dy, dx) - laser_odom[2]          # im Laserrahmen
    strahl = np.rint((winkel - scan['angle_min']) / scan['angle_increment']).astype(int)
    strahl %= len(scan['ranges'])
    r = np.asarray(scan['ranges'], dtype=float)[strahl]
    weiter = np.isposinf(r) | (np.isfinite(r) & (r >= dist + FKB_SICHT_ZUGABE_M))
    richtung_basis = np.degrees(winkel + laser_lage[2]) % 360.0
    return weiter & ~_im_mast(richtung_basis)


def drehung_frei(fwm, sicht, q_ende, ziel, ueberstrichen) -> dict:
    """Wäre die Drehung, die der Regler wollte, an ``q_ende`` frei?

    Gewollt: Drehung auf den Zielpunkt des Reglers (``ziel`` im
    Odometrierahmen); unter rotate_to_heading_min_angle dreht der Regler
    nicht. Die gepolsterte Kontur (turn_area.BODY) überstreicht dabei eine
    Fläche (Raster FKB_RASTER_M). Je Rasterstelle gilt die jüngste Auskunft:
    Scans von neu nach alt (``sicht``, der jüngste ist der am Halt) – ein
    Punkt darin: belegt; ein Strahl reicht weiter (nicht im Mastsektor):
    frei; ohne Auskunft eines Scans: frei, wenn das Gehäuse eben dort war
    (``ueberstrichen``). Mehr als FKB_PUNKTE_MEHR_ALS Punkte in belegten
    Stellen: nein; eine Stelle ohne jede Auskunft: nicht bestimmbar. Nur
    Zahlen (Winkel, Anteile, Punkte).
    """
    from robot_navigation import turn_area
    if not sicht:
        return {'frei': 'nicht bestimmbar', 'grund': 'kein Scan'}
    if ziel is None:
        return {'frei': 'nicht bestimmbar', 'grund': 'kein Zielpunkt'}
    zx, zy, _ = _relativ(q_ende, (ziel[0], ziel[1], 0.0))
    alpha = math.atan2(zy, zx)
    drehen = abs(alpha) > DREH_SCHWELLE_RAD
    schritte = int(math.ceil(abs(math.degrees(alpha)) / FKB_DREH_SCHRITT_GRAD)) + 1
    winkel = np.linspace(0.0, alpha, max(2, schritte)) if drehen else np.zeros(1)
    hinten, vorn, halb = turn_area.BODY
    rand = 0.5 * FKB_RASTER_M
    weit = math.hypot(max(-hinten, vorn), halb) + rand
    achse = np.arange(-weit, weit + 1e-9, FKB_RASTER_M)
    gx, gy = (m.ravel() for m in np.meshgrid(achse, achse))
    drin = np.zeros(len(gx), dtype=bool)
    for phi in winkel:
        cp, sp = math.cos(phi), math.sin(phi)
        drin |= _in_rechteck(cp * gx + sp * gy, -sp * gx + cp * gy,
                             (hinten - rand, vorn + rand, halb + rand))
    gx, gy = gx[drin], gy[drin]
    ce, se = math.cos(q_ende[2]), math.sin(q_ende[2])
    wx, wy = q_ende[0] + ce * gx - se * gy, q_ende[1] + se * gx + ce * gy
    zustand = np.zeros(len(gx), dtype=np.int8)          # 0 ohne Auskunft, 1 frei, 2 belegt
    punkte_je = np.zeros(len(gx), dtype=int)
    for eintrag in sorted(sicht, key=lambda e: -e[0]):
        offen = zustand == 0
        if not offen.any():
            break
        welt, laser_odom = _scan_in_odom(eintrag)
        # Punkte in die Rasterstellen der Endlage
        px = ce * (welt[:, 0] - q_ende[0]) + se * (welt[:, 1] - q_ende[1])
        py = -se * (welt[:, 0] - q_ende[0]) + ce * (welt[:, 1] - q_ende[1])
        nah = (np.abs(px) <= weit + rand) & (np.abs(py) <= weit + rand)
        zahl = np.zeros(len(gx), dtype=int)
        if nah.any():
            ix = np.rint((px[nah] - achse[0]) / FKB_RASTER_M).astype(int)
            iy = np.rint((py[nah] - achse[0]) / FKB_RASTER_M).astype(int)
            nach_stelle = {}
            for i, j in zip(ix, iy):
                nach_stelle[(i, j)] = nach_stelle.get((i, j), 0) + 1
            gi = np.rint((gx - achse[0]) / FKB_RASTER_M).astype(int)
            gj = np.rint((gy - achse[0]) / FKB_RASTER_M).astype(int)
            zahl = np.array([nach_stelle.get((i, j), 0) for i, j in zip(gi, gj)], dtype=int)
        belegt = offen & (zahl > 0)
        zustand[belegt] = 2
        punkte_je[belegt] = zahl[belegt]
        frei = offen & ~belegt & _durchsehen(eintrag, laser_odom, wx, wy)
        zustand[frei] = 1
    ohne_ecke = (-fwm.HECK_M, fwm.BUG_M, fwm.HALBE_BREITE_M)
    for lage in ueberstrichen:
        offen = zustand == 0
        if not offen.any():
            break
        cl, sl = math.cos(lage[2]), math.sin(lage[2])
        dx, dy = wx - lage[0], wy - lage[1]
        zustand[offen & _in_rechteck(cl * dx + sl * dy, -sl * dx + cl * dy, ohne_ecke)] = 1
    treffer = int(punkte_je.sum())
    ungesehen = float(np.mean(zustand == 0)) if len(zustand) else 0.0
    aus = {'drehung_grad': math.degrees(alpha) if drehen else 0.0,
           'zielwinkel_grad': math.degrees(alpha), 'punkte': treffer,
           'ungesehen_anteil': ungesehen, 'scans': len(sicht)}
    if treffer > FKB_PUNKTE_MEHR_ALS:
        aus.update(frei='nein', grund='Punkte im Drehbereich')
    elif ungesehen > 0.0:
        aus.update(frei='nicht bestimmbar',
                   grund='Teil des Drehbereichs weder gesehen noch eben überstrichen')
    else:
        aus.update(frei='ja', grund='' if drehen else 'keine Drehung nötig')
    return aus


def _knoten_ende_sigma(fwm, lagen, sigma) -> float:
    """Station, an der der Knoten endete: Achse am weitesten vom Halt (Rest nur
    Drehen fährt er nicht), nie unter zwei Anhaltewegen (Ende ``weg`` des Tors)."""
    q = lagen[-1]
    amax = fwm.achsweg_m(lagen)
    ende = 0.0
    for p, s in zip(reversed(lagen), reversed(sigma)):
        if math.hypot(p[0] - q[0], p[1] - q[1]) >= amax - 0.005:
            ende = s
            break
    return max(ende, 2.0 * fwm.ANHALTEWEG_M)


def freikommen_b_entscheiden(bs, fwm, halte) -> list:
    """Ergebnis der gebogenen Regel wie Knoten und Fahrtor es fänden (nach Teil A).

    Gleiche Vorbedingungen wie Teil A (Scan, Haltebereich, Anlass, Rand),
    eigene Zähler je Stelle und Fahrt; dazu entlang des Wegs: StopVorne
    (mehr als 3 Punkte: der Monitor hielte) und Punkte im Gehäuse ohne
    Polster (``weg_belegt``, ohne die Punkte, die schon am Halt im eigenen
    Umriss lagen). Danach je Regel, ob die gewollte Drehung frei wäre.
    """
    bf = bs.befund
    stellen = {}
    for h in halte:
        b = h.get('b')
        if b is None:
            continue
        zaehler = stellen.setdefault(h['fahrt'], bf.Stellen(FK_JE_STELLE, FK_JE_FAHRT,
                                                             FK_STELLE_M))
        scan = b['_scan']
        q = b['_q']
        punkte = richt = None
        if scan is not None:
            # Punkte im Rahmen der Lage am Halt (über die Odometrie des Scans)
            welt, _laser = _scan_in_odom(scan)
            c0, s0 = math.cos(q[2]), math.sin(q[2])
            dx, dy = welt[:, 0] - q[0], welt[:, 1] - q[1]
            punkte = np.stack([c0 * dx + s0 * dy, -s0 * dx + c0 * dy], axis=1)
        ergebnis, ende = None, None
        vorher = h.get('ergebnis')
        if punkte is None:
            ergebnis = 'kein_scan'
        elif vorher in ('kein_scan', 'haltebereich_belegt'):
            ergebnis = vorher
        elif h.get('anlass') != bf.ANLASS_REGLER:
            ergebnis = h.get('anlass') or 'nicht berechnet'
        elif vorher == 'nichts_im_rand':
            ergebnis = vorher
        else:
            zaehler.halt(q[0], q[1])
            if not zaehler.rueckfahrt_erlaubt():
                ergebnis = 'versuche'
            elif not b['zulaessig']:
                ergebnis = b['grund']
        b['haltebereich_weg'] = b['weg_belegt'] = None
        if ergebnis is None:
            lagen, sigma = b['_lagen'], b['_sigma']
            s_ende = _knoten_ende_sigma(fwm, lagen, sigma)
            eigen = _in_rechteck(punkte[:, 0], punkte[:, 1],
                                 (-fwm.HECK_M, fwm.BUG_M, fwm.HALBE_BREITE_M))
            fremd = punkte[~eigen]
            hb_max = wb_max = 0
            for p, s in zip(reversed(lagen), reversed(sigma)):
                if s < s_ende - 1e-9:
                    break
                rel = _relativ(p, q)
                c, sn = math.cos(rel[2]), math.sin(rel[2])
                px = rel[0] + c * punkte[:, 0] - sn * punkte[:, 1]
                py = rel[1] + sn * punkte[:, 0] + c * punkte[:, 1]
                hb = bf.punkte_im_haltebereich([(x, y, 0.0) for x, y in zip(px, py)],
                                               FK_HALTEBEREICH)
                fx = rel[0] + c * fremd[:, 0] - sn * fremd[:, 1]
                fy = rel[1] + sn * fremd[:, 0] + c * fremd[:, 1]
                wb = int(_in_rechteck(fx, fy, (-fwm.HECK_M, fwm.BUG_M,
                                               fwm.HALBE_BREITE_M)).sum())
                hb_max, wb_max = max(hb_max, hb), max(wb_max, wb)
                if hb > FK_HALT_MEHR_ALS or wb > FKB_PUNKTE_MEHR_ALS:
                    ergebnis = 'wuerde_belegt' if hb > FK_HALT_MEHR_ALS else 'weg_belegt'
                    break
            b['haltebereich_weg'], b['weg_belegt'] = hb_max, wb_max
            if ergebnis is None:
                ergebnis = 'zugelassen'
                ende = _weg_lage(fwm, lagen, sigma, s_ende)
                b['achse_zurueck_m'] = math.hypot(ende[0] - q[0], ende[1] - q[1])
                b['gehaeuseweg_zurueck_m'] = sigma[-1] - s_ende
                zaehler.rueckfahrt()
        b['ergebnis'] = ergebnis
        b['danach_gebogen'] = (drehung_frei(fwm, b['_sicht'], ende, b['_ziel'],
                                            b['_ueber'] + list(b['_lagen']))
                               if ende is not None else {'frei': 'keine Rückfahrt'})
        if h.get('ergebnis') == 'zugelassen' and h.get('ziel_m') is not None:
            ende_g = (q[0] - h['ziel_m'] * math.cos(q[2]), q[1] - h['ziel_m'] * math.sin(q[2]),
                      q[2])
            b['danach_gerade'] = drehung_frei(fwm, b['_sicht'], ende_g, b['_ziel'],
                                              b['_ueber'])
        else:
            b['danach_gerade'] = {'frei': 'keine Rückfahrt'}
    return halte


def _weg_lage(fwm, lagen, sigma, s):
    """Lage des eingefrorenen Wegs bei Station s."""
    return fwm.Weg(lagen, sigma).lage_bei(s)


def _klasse(wert, klassen):
    for grenze, name in klassen:
        if wert < grenze:
            return name
    return klassen[-1][1]


def freikommen_b_zusammenfassen(halte, fehlt=None) -> dict:
    """Teil B über die ganze Aufzeichnung: je Halt Zahlen, dazu Zählungen."""
    if fehlt:
        return {'fehlt': fehlt}
    eintraege = []
    for h in halte:
        b = h.get('b')
        if b is None:
            continue
        vorher = b.get('vorher') or {}
        eintraege.append({
            'fahrt': h['fahrt'], 'dauer_s': h['dauer_s'], 'anlass': h.get('anlass'),
            'gerade': {'rueckweg_m': h.get('rueckweg_m'), 'grund': h.get('spur_grund') or '',
                       'ergebnis': h.get('ergebnis'), 'ziel_m': h.get('ziel_m'),
                       'danach': {k: v for k, v in b['danach_gerade'].items()}},
            'gebogen': {'grund': b['grund'], 'gehaeuseweg_m': b['gehaeuseweg_m'],
                        'achsweg_m': b['achsweg_m'], 'drehanteil_m': b['drehanteil_m'],
                        'stueckwechsel': b['stueckwechsel_abschnitt'],
                        'gekuerzt': b['gekuerzt'],
                        'zulaessig_ohne_frist': b['zulaessig_ohne_frist'],
                        'ergebnis': b['ergebnis'],
                        'achse_zurueck_m': b.get('achse_zurueck_m'),
                        'gehaeuseweg_zurueck_m': b.get('gehaeuseweg_zurueck_m'),
                        'haltebereich_weg': b.get('haltebereich_weg'),
                        'weg_belegt': b.get('weg_belegt'),
                        'geleert': b['geleert'],
                        'danach': {k: v for k, v in b['danach_gebogen'].items()}},
            'vorher': vorher})
    regler = [e for e in eintraege if e['anlass'] == 'regler']

    def zaehlen(werte):
        aus = {}
        for w in werte:
            aus[w] = aus.get(w, 0) + 1
        return dict(sorted(aus.items()))
    return {
        'halte': eintraege, 'anzahl': len(eintraege), 'anlass_regler': len(regler),
        'ohne_drehpruefung': any(h['b']['ohne_drehpruefung'] for h in halte if h.get('b')),
        'gerade': zaehlen(e['gerade']['ergebnis'] for e in regler),
        'gebogen': zaehlen(e['gebogen']['ergebnis'] for e in regler),
        'gebogen_grund': zaehlen(e['gebogen']['grund'] or 'zulässig' for e in regler),
        'nur_gebogen': sum(1 for e in regler if e['gebogen']['ergebnis'] == 'zugelassen'
                           and e['gerade']['ergebnis'] != 'zugelassen'),
        'danach_gerade': zaehlen(e['gerade']['danach']['frei'] for e in regler),
        'danach_gebogen': zaehlen(e['gebogen']['danach']['frei'] for e in regler),
        # gedreht seit dem letzten Fahrstück (Entwurf 4), nicht im Fenster der
        # 0,4 m: eine Drehung vor einer geraden Anfahrt zählt nicht
        'dreh_klassen': zaehlen(_klasse(e['vorher'].get('dreh_seit_fahrt_grad', 0.0),
                                        DREH_KLASSEN) for e in regler if e['vorher']),
        'ohne_fahrstueck': sum(1 for e in regler if e['vorher']
                               and not e['vorher'].get('fahrstueck', True)),
        'bogen_klassen': zaehlen('gerade' if e['vorher'].get('bogen_m') is None else
                                 _klasse(e['vorher']['bogen_m'], BOGEN_KLASSEN)
                                 for e in regler if e['vorher']),
        'pendeln': zaehlen(min(e['vorher'].get('pendeln', 0), 2) for e in regler
                           if e['vorher']),
        'stueckwechsel': zaehlen(min(e['vorher'].get('stueckwechsel', 0), 3) for e in regler
                                 if e['vorher']),
    }


def _zaehl_text(d, namen=None) -> str:
    if not d:
        return 'keine'
    return ', '.join(f'{(namen or {}).get(k, k)} {v}' for k, v in d.items())


def _frei_text(d) -> str:
    if d.get('frei') == 'keine Rückfahrt':
        return 'keine Rückfahrt'
    zusatz = []
    if 'zielwinkel_grad' in d:
        zusatz.append(f"Zielpunkt {komma(d['zielwinkel_grad'], 0)}°, Drehung "
                      f"{komma(d['drehung_grad'], 0)}°, Punkte {d['punkte']}, ungesehen "
                      f"{prozent(d['ungesehen_anteil'], 1)}")
    if d.get('grund'):
        zusatz.append(d['grund'])
    return d['frei'] + (f" ({'; '.join(zusatz)})" if zusatz else '')


def freikommen_b_zeilen(z) -> list:
    """Zeilen der Auswertung 6 Teil B (keine Koordinaten)."""
    if not z:
        return []
    kopf = ('Freikommen, beide Regeln (Auswertung 6, Teil B, P-G1; gerade Spur und gebogene '
            'Spur dieses Stands, ohne Stetigkeit und Lage – obere Schranke)')
    if z.get('fehlt'):
        return [f'{kopf}: nicht berechnet ({z["fehlt"]})']
    zeilen = [f"{kopf}: {z['anzahl']} Halt(e), davon Anlass Regler {z['anlass_regler']}"
              + ('; ohne Drehprüfung (Thema fehlt in der Aufzeichnung: '
                 f'{RAD_ODOM} oder Encoder in {BASIS_ZUSTAND})' if z['ohne_drehpruefung']
                 else f"; Drehung laut Rädern aus {z.get('raeder') or '–'}")]
    if z['anlass_regler']:
        zeilen += [
            f"  Bei Anlass Regler – gerade Regel: {_zaehl_text(z['gerade'])}; gebogene Regel: "
            f"{_zaehl_text(z['gebogen'])} (Spurregel: {_zaehl_text(z['gebogen_grund'])}); "
            f"nur mit der gebogenen zugelassen: {z['nur_gebogen']}",
            f"  Danach die gewollte Drehung frei – gerade: {_zaehl_text(z['danach_gerade'])}; "
            f"gebogen: {_zaehl_text(z['danach_gebogen'])}",
            f"  Vor dem Halt auf der Stelle gedreht seit dem letzten Fahrstück (gerade oder "
            f"Bogen, ab {komma(FKB_FAHRSTUECK_M * 100, 0)} cm Achsweg): "
            f"{_zaehl_text(z['dreh_klassen'])}"
            + (f" (davon {z['ohne_fahrstueck']} ohne Fahrstück in der Fahrt, ab ihrem Beginn)"
               if z.get('ohne_fahrstueck') else ''),
            f"  Letzte 0,4 m Gehäuseweg vor dem Halt – Bogenhalbmesser beim Fahren: "
            f"{_zaehl_text(z['bogen_klassen'])}; Pendeln: "
            f"{_zaehl_text(z['pendeln'], {2: '2 und mehr'})}; Stückwechsel: "
            f"{_zaehl_text(z['stueckwechsel'], {3: '3 und mehr'})}"]
    for nr, e in enumerate(z['halte'], 1):
        g, b, v = e['gerade'], e['gebogen'], e['vorher'] or {}
        teile = [f"Anlass {e['anlass']}"]
        if v:
            teile.append(
                f"vorher {komma(v['gehaeuseweg_m'])} m Gehäuseweg: auf der Stelle "
                f"{komma(v['dreh_stelle_grad'], 0)}° (netto {komma(v['dreh_stelle_netto_grad'], 0)}°), "
                f"seit dem letzten Fahrstück {komma(v['dreh_seit_fahrt_grad'], 0)}°"
                + ('' if v.get('fahrstueck', True) else ' (keins in der Fahrt)')
                + f", Drehung gesamt {komma(v['dreh_netto_grad'], 0)}°, Bogen "
                + ('gerade' if v['bogen_m'] is None else f"{komma(v['bogen_m'])} m")
                + f", Pendeln {v['pendeln']}, Stückwechsel {v['stueckwechsel']}")
        teile.append(f"gerade: {komma(g['rueckweg_m'] or 0.0)} m"
                     + (f" ({g['grund']})" if g['grund'] else '') + f" → {g['ergebnis']}"
                     + (f", danach {_frei_text(g['danach'])}" if g['ergebnis'] == 'zugelassen'
                        else ''))
        teile.append(f"gebogen: Abschnitt {komma(b['gehaeuseweg_m'])} m (Drehen "
                     f"{komma(b['drehanteil_m'])} m, Achse {komma(b['achsweg_m'])} m, "
                     f"Stückwechsel {b['stueckwechsel']}"
                     + (', für die Frist gekürzt' if b['gekuerzt'] else '') + ')'
                     + (f" ({b['grund']})" if b['grund'] else '') + f" → {b['ergebnis']}"
                     + (f", Achse zurück {komma(b['achse_zurueck_m'])} m, danach "
                        f"{_frei_text(b['danach'])}" if b['ergebnis'] == 'zugelassen' else ''))
        zeilen.append(f"  Halt {nr} (Fahrt {e['fahrt']}, {komma(e['dauer_s'], 1)} s): "
                      + '; '.join(teile))
    return zeilen


# --- Auswertung 6, Teil C: wann und woraus der Anlass entsteht (P5) ---------
#
# K-6l (KONZEPT 2.24, 10.20 a): An der Küchentür (K-6j, Ende Fahrt 8) hätte
# die gerade Spurregel 0,40 m erlaubt, Teil A fand aber „keine_engstelle
# (kein_halt)“. Teil A rechnet den Anlass 2 s nach Beginn des Stillstands.
# Der Knoten freikommen rechnet ihn, wenn der Baum ihn fragt: Scheitert
# FollowPath („Controller patience exceeded“) und ist der Weg gültig, scheitert
# der innere RecoveryNode RaumfahrtMitWarten, und der äußere ruft BackUp
# (navigate_to_pose_raumfahrt_freikommen.xml). Dann prüft der Knoten in jedem
# Takt (20 Hz), bis Amadeus 0,3 s steht (gibt erst auf, wenn mehr als 2 s
# vergangen sind, also im Takt bei 2,05 s), und ruft
# freikommen_befund.anlass mit seinem Befehlsverlauf (FreikommenAblauf._pruefen).
# Teil C zeigt je Ereignis die Zeitreihe von Regler und Fahrtor davor, die
# Bewegung und den Anlass zum Ereignis, 0,2 / 0,5 / 1,0 s danach und zum Takt
# des Knotens. Der Befehlsverlauf und anlass() sind Produktcode dieses Stands
# (freikommen_befund); was der Knoten drumherum tut (Zeit des Empfangs,
# Odometrie für „bewegt“ und Stillstand, neue Fahrt), bildet
# ``FreikommenLesung`` nach, ein Test vergleicht sie mit FreikommenAblauf.
# Nicht nachgebaut: Frische der Eingänge, Stand des Fahrtors, Haltebereich und
# Rand (Teil A hat Laser und Spur). Nur Zahlen.

FKC_GEDULD = 'Controller patience exceeded'
FKC_KOLLISION = 'detected collision ahead'
FKC_FOLLOWPATH = 'FollowPath'
# innerer RecoveryNode beider Bäume; scheitert er, ruft der Baum mit
# Freikommen den Knoten (BackUp), der Baum ohne beendet die Fahrt
FKC_FRAGE_KNOTEN = 'RaumfahrtMitWarten'
FKC_FENSTER_S = 4.0          # Zeitreihe so lange vor dem Ereignis
FKC_LUECKE_S = 0.1           # Lücke zwischen zwei Befehlen ab zwei Takten (20 Hz)
FKC_NACH_S = (0.0, 0.2, 0.5, 1.0)
FKC_DANACH_S = 1.0           # Reglerbefehle nach dem Ereignis so lange zählen
FKC_PAAR_S = (-0.5, 2.0)     # FollowPath scheitert so nah an der Zeile (Baumlog)
FKC_FRAGE_BIS_S = 1.0        # der Baum fragt so bald nach dem Scheitern (sonst wartete er)
FKC_STILL_S = BEFEHL_ALTER_S  # älter: der Regler schweigt (wie die Befehlskette)
# Null der Aufgabe: Gibt der Regler auf, sendet Nav2 (Humble, controller_server)
# nach der Fehlerzeile genau eine Null (publishZeroVelocity) und beendet dann
# FollowPath. Sie liegt damit vor dem Scheitern im Baum und, je nach Empfang,
# kurz vor oder nach der Zeile. Eine einzelne Null höchstens so lange vor dem
# Ereignis, davor Fahrt oder eine Lücke über FKC_STILL_S, zählt nicht zur
# Klasse (sonst hieße „schwieg“ oder „fuhr bis zuletzt“ wegen ihr „sendete null“).
FKC_AUFGABE_S = 0.1
# Knoten freikommen (robot_navigation/freikommen.py; ein Test liest sie dort)
FKC_TAKT_S = 0.05            # 1 / COMMAND_RATE_HZ
FKC_STILLSTAND_S = 0.3       # STILLSTAND_S
FKC_STILLSTAND_FRIST_S = 2.0  # STILLSTAND_FRIST_S
# Der Knoten gibt erst auf, wenn now − Anfrage > STILLSTAND_FRIST_S: im ersten
# Takt danach. In diesem Takt prüft er zuerst noch den Stillstand.
FKC_LETZTER_TAKT = int(round(FKC_STILLSTAND_FRIST_S / FKC_TAKT_S)) + 1
FKC_BAHN_ABSTAND_S = 0.1     # BEWEGT_ABSTAND_S
REGLER_KLASSEN = {'null': 'sendete null', 'still_nach_null': 'schwieg nach Null',
                  'fahrt': 'fuhr bis zuletzt', 'still_nach_fahrt': 'schwieg nach Fahrt',
                  'kein_befehl': f'kein Befehl in {komma(FKC_FENSTER_S, 0)} s'}
AUFGABE_TEXT = 'dann Null der Aufgabe'
QUELLEN_TEXT = {'geduld': 'Zeile „Controller patience exceeded“',
                'followpath': 'FollowPath gescheitert (Baumlog)',
                'frage': 'Baum fragt ohne Scheitern von FollowPath'}


def _ist_null(v, w) -> bool:
    """Nullbefehl wie freikommen_befund (nicht Endliches gilt als Fahrt)."""
    return (math.isfinite(v) and math.isfinite(w) and abs(v) <= 1e-9
            and abs(w) <= 1e-9)


class FreikommenLesung:
    """Was der Knoten freikommen bis zu einer Zeit gelesen hätte (nur lesend).

    Nachbau von ``FreikommenAblauf`` (robot_navigation/freikommen.py) für den
    Anlass: der Befehlsverlauf des Befunds (Produktcode) je Nachricht auf
    /cmd_vel_nav_raw (``regler``) und /cmd_vel_nav (``tor``) mit der Zeit des
    Empfangs; die Odometrie wie ``odom`` (Ruhe ab FREIKOMMEN_RUHE_*, Lage
    höchstens alle 0,1 s gemerkt, Fenster des Fortschrittsprüfers plus 1 s);
    ``neue_fahrt`` wie ``status`` bei einem Fahrtbeginn (der Knoten erkennt ihn
    am Missionsstatus, hier am Baumlog). ``anlass`` ruft freikommen_befund.anlass
    mit denselben Argumenten wie ``_pruefen``.
    """

    def __init__(self, bf):
        self.bf = bf
        self.fenster_s = float(bf.GESPERRT_FENSTER_S)
        self.verlauf = bf.Befehlsverlauf(tor_frist_s=bf.GESPERRT_AB_S)
        self.bahn = []
        self.lage = None
        self.steht_seit = None

    def neue_fahrt(self):
        self.verlauf.neue_fahrt()
        self.bahn = []

    def regler(self, t, v, w):
        self.verlauf.regler(v, w, t)

    def tor(self, t, v, w):
        self.verlauf.tor(v, w, t)

    def odom(self, t, x, y, g, v, w):
        if not all(math.isfinite(z) for z in (x, y, g, v, w)):
            self.lage = self.steht_seit = None
            return
        self.lage = (x, y, g)
        if abs(v) <= FK_STEHEN_V and abs(w) <= FK_STEHEN_W:
            if self.steht_seit is None:
                self.steht_seit = t
        else:
            self.steht_seit = None
        if not self.bahn or t - self.bahn[-1][0] >= FKC_BAHN_ABSTAND_S:
            self.bahn.append((t, x, y, g))
        while self.bahn and t - self.bahn[0][0] > self.fenster_s + 1.0:
            self.bahn.pop(0)

    def bewegt(self) -> bool:
        if self.lage is None:
            return True
        x, y, g = self.lage
        bf = self.bf
        return any(math.hypot(px - x, py - y) >= bf.BEWEGT_M
                   or abs(math.atan2(math.sin(pg - g), math.cos(pg - g))) >= bf.BEWEGT_RAD
                   for _t, px, py, pg in self.bahn)

    def steht(self, t) -> bool:
        return self.steht_seit is not None and t - self.steht_seit >= FKC_STILLSTAND_S

    def anlass(self, t) -> dict:
        v, bf = self.verlauf, self.bf
        werte = {'null_s': v.null_s(t), 'alter_s': v.alter_s(t),
                 'gesperrt_s': v.gesperrt_s(t, self.fenster_s), 'bewegt': self.bewegt(),
                 'zuletzt_fahrt': v.zuletzt_fahrt}
        art, untergrund = bf.anlass(
            werte['null_s'], werte['alter_s'], werte['gesperrt_s'], werte['bewegt'],
            werte['zuletzt_fahrt'], regler_halt_s=bf.REGLER_HALT_S,
            anfrage_frist_s=bf.ANFRAGE_FRIST_S, gesperrt_ab_s=bf.GESPERRT_AB_S)
        if not math.isfinite(werte['alter_s']):
            werte['alter_s'] = None              # kein Reglerbefehl in dieser Fahrt
        return dict(werte, anlass=art, untergrund=untergrund)


def freikommen_c_ereignisse(log_s, baum, fahrten) -> list:
    """Ereignisse, an denen der Baum Freikommen fragen würde.

    ``log_s``: [(t, Text)], ``baum``: [(t, Knoten, vorher, nachher)], beide in der
    Zeit der Auswertung. Je Zeile „Controller patience exceeded“ ein Ereignis
    mit dem nächsten Scheitern von FollowPath (FKC_PAAR_S) und der Frage des
    Baums (RaumfahrtMitWarten scheitert bis FKC_FRAGE_BIS_S danach); ein
    Scheitern von FollowPath ohne Zeile und eine Frage ohne beides sind eigene
    Ereignisse. Rückgabe nach Zeit: {'quelle', 't', 'followpath_t', 'frage_t',
    'fahrt'}.
    """
    geduld = sorted(t for t, text in log_s if FKC_GEDULD in text)
    fp = sorted(t for t, k, _a, b in baum if k == FKC_FOLLOWPATH and b == 'FAILURE')
    frage = sorted(t for t, k, _a, b in baum if k == FKC_FRAGE_KNOTEN and b == 'FAILURE')
    fp_frei, frage_frei = set(range(len(fp))), set(range(len(frage)))

    def nimm(frei, reihe, von, bis, bezug):
        kandidaten = [i for i in frei if von <= reihe[i] <= bis]
        if not kandidaten:
            return None
        i = min(kandidaten, key=lambda j: (abs(reihe[j] - bezug), reihe[j]))
        frei.discard(i)
        return reihe[i]

    roh = []
    for t in geduld:
        roh.append({'quelle': 'geduld', 't': t,
                    'followpath_t': nimm(fp_frei, fp, t + FKC_PAAR_S[0], t + FKC_PAAR_S[1], t)})
    for i in sorted(fp_frei):
        roh.append({'quelle': 'followpath', 't': fp[i], 'followpath_t': fp[i]})
    fp_frei.clear()
    roh.sort(key=lambda e: e['t'])
    for e in roh:
        anker = e['followpath_t'] if e['followpath_t'] is not None else e['t']
        e['frage_t'] = nimm(frage_frei, frage, anker - 0.05, anker + FKC_FRAGE_BIS_S, anker)
    for i in sorted(frage_frei):
        roh.append({'quelle': 'frage', 't': frage[i], 'followpath_t': None, 'frage_t': frage[i]})
    roh.sort(key=lambda e: e['t'])
    for e in roh:
        f = next((f for f in fahrten if f['start'] <= e['t'] <= f['ende_s'] + 0.5), None)
        e['fahrt'] = None if f is None else f['nr']
    return roh


def befehle_bis(zeiten, v, w, bis, fenster_s=FKC_FENSTER_S, danach_s=FKC_DANACH_S) -> dict:
    """Zeitreihe eines Fahrbefehlsthemas in [bis − fenster_s, bis] (Zeit des Empfangs).

    Anzahl, davon null, Nullfolge am Ende (Anzahl und Dauer von der ersten bis
    zur letzten Null, wie Befehlsverlauf.null_s), längste Nullfolge im Fenster,
    Lücken über FKC_LUECKE_S (Beginn relativ zu ``bis`` und Länge; die letzte
    reicht bis ``bis``, wenn danach nichts kam), Alter der letzten Nachricht und
    der letzten ungleich null (über die ganze Reihe bis ``bis``), Klasse und die
    Nachrichten bis ``danach_s`` nach ``bis``.

    Die Klasse sagt, was vor der Aufgabe kam: Ist die letzte Nachricht eine
    einzelne Null höchstens FKC_AUFGABE_S vor ``bis`` und davor Fahrt (oder
    nichts) oder eine Lücke über FKC_STILL_S, ist sie die Null der Aufgabe
    (``aufgabe_null_s``, relativ zu ``bis``); die Klasse kommt dann aus der Reihe
    davor (``alter_vor_aufgabe_s``). Zählung, Nullfolgen, Lücken und Alter
    bleiben roh (mit ihr).
    """
    t = np.asarray(zeiten, dtype=float)
    vv = np.asarray(v, dtype=float)
    ww = np.asarray(w, dtype=float)
    null = np.array([_ist_null(a, b) for a, b in zip(vv, ww)], dtype=bool)
    bis_k = int(np.searchsorted(t, bis, side='right'))
    von_k = int(np.searchsorted(t, bis - fenster_s, side='left'))
    tt, nn = t[von_k:bis_k], null[von_k:bis_k]
    ende_n, k = 0, len(nn) - 1
    while k >= 0 and nn[k]:
        ende_n += 1
        k -= 1
    ende_s = float(tt[-1] - tt[len(tt) - ende_n]) if ende_n else 0.0
    laengste, beginn = 0.0, None
    for zeit, ist in zip(tt, nn):
        if ist:
            beginn = zeit if beginn is None else beginn
            laengste = max(laengste, float(zeit - beginn))
        else:
            beginn = None
    luecken = [{'ab_s': float(a - bis), 'laenge_s': float(b - a), 'bis_ereignis': False}
               for a, b in zip(tt[:-1], tt[1:]) if b - a > FKC_LUECKE_S]
    if len(tt) and bis - tt[-1] > FKC_LUECKE_S:
        luecken.append({'ab_s': float(tt[-1] - bis), 'laenge_s': float(bis - tt[-1]),
                        'bis_ereignis': True})
    fahrt_k = np.flatnonzero(~null[:bis_k])
    alter = float(bis - t[bis_k - 1]) if bis_k else None
    k = bis_k - 1                       # letzte Nachricht bis ``bis``
    aufgabe = (k >= von_k and bool(null[k]) and bis - t[k] <= FKC_AUFGABE_S
               and (k == 0 or not null[k - 1] or t[k] - t[k - 1] > FKC_STILL_S))
    ende_k = k if aufgabe else bis_k    # Reihe, aus der die Klasse kommt
    alter_vor = float(bis - t[ende_k - 1]) if aufgabe and ende_k > 0 else None
    if ende_k <= von_k:
        klasse = 'kein_befehl'
    else:
        a = float(bis - t[ende_k - 1])
        if null[ende_k - 1]:
            klasse = 'null' if a <= FKC_STILL_S else 'still_nach_null'
        else:
            klasse = 'fahrt' if a <= FKC_STILL_S else 'still_nach_fahrt'
    nach = (t > bis) & (t <= bis + danach_s)
    return {'anzahl': int(len(tt)), 'null': int(nn.sum()), 'nullfolge_ende_n': ende_n,
            'nullfolge_ende_s': ende_s, 'nullfolge_laengste_s': laengste, 'luecken': luecken,
            'alter_s': alter,
            'fahrt_alter_s': float(bis - t[fahrt_k[-1]]) if len(fahrt_k) else None,
            'klasse': klasse, 'aufgabe_null_s': float(t[k] - bis) if aufgabe else None,
            'alter_vor_aufgabe_s': alter_vor,
            'danach': int(nach.sum()), 'danach_null': int((nach & null).sum())}


def _odom_fenster(odom_t, odom_x, odom_y, odom_g, bis, fenster_s=FKC_FENSTER_S) -> dict:
    """Weg und Drehung laut /odom (Zeitstempel) in [bis − fenster_s, bis]."""
    t = np.asarray(odom_t, dtype=float)
    k = np.flatnonzero((t >= bis - fenster_s) & (t <= bis))
    if len(k) < 2:
        return {'weg_m': None, 'drehung_grad': None}
    x, y, g = (np.asarray(a, dtype=float)[k] for a in (odom_x, odom_y, odom_g))
    return {'weg_m': float(np.sum(np.hypot(np.diff(x), np.diff(y)))),
            'drehung_grad': float(np.degrees(np.sum(np.abs(winkel_norm(np.diff(g))))))}


def _spur_aufnehmen(spur, t, x, y, g, v, tor_t, tor_v):
    """Eine Odometrienachricht in die Spur wie das Fahrtor (Teile A und C): nur
    vorwärts, solange das Fahrtor frisch einen Befehl vorwärts durchließ;
    rückwärts leert sie."""
    if v < -FK_STEHEN_V:
        spur.leeren('rueckwaerts', t)
        return
    tt, tv = _befehle_vorher(tor_t, tor_v, t)
    if (v > FK_STEHEN_V and tt is not None and 0.0 <= t - tt <= FK_TOR_FRIST_S
            and tv > 0.0):
        spur.aufnehmen(x, y, g, t)


def freikommen_teil_c(bs, odom_t, odom_e, odom_x, odom_y, odom_g, odom_v, odom_w, regler, tor,
                      fahrten, ereignisse, halte_a=(), log_s=()) -> list:
    """Je Ereignis (``freikommen_c_ereignisse``) Zeitreihe, Bewegung, Anlass zu den
    Zeiten FKC_NACH_S nach dem Ereignis und zum Takt des Knotens, gerade
    Spurregel wie Teil A und der Anlass, den Teil A an diesem Halt rechnete.

    ``odom_t``: Zeitstempel (Spur und Bewegung wie Teil A), ``odom_e``: Empfang
    (der Knoten liest mit der Zeit des Empfangs). ``regler``, ``tor``: (t, v, w)
    nach Empfang. ``halte_a``: Halte aus Teil A (``beginn``, ``dauer_s``, ``t``,
    ``anlass``, ``untergrund``). Ändert ``ereignisse`` und gibt sie zurück.
    """
    sp, bf = bs.spur, bs.befund
    regler = tuple(np.asarray(a, dtype=float) for a in regler)
    tor = tuple(np.asarray(a, dtype=float) for a in tor)
    tor_t, tor_v = tor[0], tor[1]
    strom = [(f['start'], 0, 'fahrt', None) for f in fahrten]
    for k in range(len(odom_t)):
        strom.append((float(odom_e[k]), 1, 'odom_knoten', k))
        strom.append((float(odom_t[k]), 1, 'odom_spur', k))
    for t, v, w in zip(*regler):
        strom.append((float(t), 1, 'regler', (float(v), float(w))))
    for t, v, w in zip(*tor):
        strom.append((float(t), 1, 'tor', (float(v), float(w))))
    for i, e in enumerate(ereignisse):
        for j, nach in enumerate(FKC_NACH_S):
            strom.append((e['t'] + nach, 2, 'nach', (i, j)))
        frage = e['frage_t'] if e.get('frage_t') is not None else (
            e['followpath_t'] if e.get('followpath_t') is not None else e['t'])
        e['knoten'] = None
        e['_frage'] = frage
        for n in range(FKC_LETZTER_TAKT + 1):
            strom.append((frage + n * FKC_TAKT_S, 3, 'takt', (i, n)))
        e['anlaesse'] = [None] * len(FKC_NACH_S)
    strom.sort(key=lambda s: (s[0], s[1]))
    lesung = FreikommenLesung(bf)
    spur = sp.Spur()
    spur_lage = None
    for t, _rang, art, wert in strom:
        if art == 'fahrt':
            lesung.neue_fahrt()
            spur.leeren('fahrt', t)
        elif art == 'regler':
            lesung.regler(t, *wert)
        elif art == 'tor':
            lesung.tor(t, *wert)
        elif art == 'odom_knoten':
            k = wert
            lesung.odom(t, float(odom_x[k]), float(odom_y[k]), float(odom_g[k]),
                        float(odom_v[k]), float(odom_w[k]))
        elif art == 'odom_spur':
            k = wert
            spur_lage = (float(odom_x[k]), float(odom_y[k]), float(odom_g[k]))
            _spur_aufnehmen(spur, t, *spur_lage, float(odom_v[k]), tor_t, tor_v)
        elif art == 'nach':
            i, j = wert
            e = ereignisse[i]
            e['anlaesse'][j] = dict(lesung.anlass(t), nach_s=FKC_NACH_S[j])
            if j == 0:
                e['steht_s'] = (None if lesung.steht_seit is None
                                else float(t - lesung.steht_seit))
                if spur_lage is None:
                    e['rueckweg_m'], e['spur_grund'] = 0.0, 'keine Odometrie'
                else:
                    zul, grund, _kette = spur.rueckweg_m(*spur_lage, t)
                    e['rueckweg_m'], e['spur_grund'] = float(zul), grund or ''
        else:                                     # Takt des Knotens nach der Frage
            i, n = wert
            e = ereignisse[i]
            if e['knoten'] is not None:
                continue
            if lesung.steht(t):
                e['knoten'] = dict(lesung.anlass(t), nach_s=float(t - e['t']),
                                   nach_frage_s=n * FKC_TAKT_S)
            elif n == FKC_LETZTER_TAKT:
                e['knoten'] = {'anlass': 'kein_stillstand', 'untergrund': '',
                               'nach_s': float(t - e['t']), 'nach_frage_s': n * FKC_TAKT_S}
    kollision = np.array(sorted(t for t, text in log_s if FKC_KOLLISION in text))
    for e in ereignisse:
        t = e['t']
        e['regler'] = befehle_bis(*regler, t)
        e['tor'] = befehle_bis(*tor, t)
        e['bewegung'] = _odom_fenster(odom_t, odom_x, odom_y, odom_g, t)
        e['kollision'] = int(np.sum((kollision >= t - FKC_FENSTER_S) & (kollision <= t)))
        e['followpath_s'] = None if e['followpath_t'] is None else e['followpath_t'] - t
        e['frage_s'] = None if e['frage_t'] is None else e['frage_t'] - t
        passend = [h for h in halte_a if h.get('fahrt') == e['fahrt'] and 'anlass' in h
                   and h['beginn'] - 0.05 <= t <= h['beginn'] + h['dauer_s'] + 0.05]
        h = max(passend, key=lambda h: h['beginn']) if passend else None
        e['teil_a'] = (None if h is None else
                       {'nach_s': h['t'] - t, 'beginn_s': h['beginn'] - t,
                        'anlass': h['anlass'], 'untergrund': h.get('untergrund', '')})
        for schluessel in ('_frage', 'followpath_t', 'frage_t'):
            e.pop(schluessel, None)
    return ereignisse


def _zaehlen(werte) -> dict:
    aus = {}
    for w in werte:
        aus[w] = aus.get(w, 0) + 1
    return dict(sorted(aus.items()))


def _anlass_name(a) -> str:
    if a is None:
        return 'nicht berechnet'
    return a['anlass'] + (f" ({a['untergrund']})" if a.get('untergrund') else '')


def freikommen_c_zusammenfassen(bs, ereignisse, fehlt=None, baumlog=True) -> dict:
    """Teil C über die ganze Aufzeichnung (nur Zahlen, keine Zeiten der Aufzeichnung).
    Grenzen aus dem Befund (REGLER_HALT_S) und der Spurregel (ZUL_MIN_M) dieses Stands."""
    if fehlt:
        return {'fehlt': fehlt}
    halt_s, zul_m = float(bs.befund.REGLER_HALT_S), float(bs.spur.ZUL_MIN_M)
    aus = []
    for e in ereignisse:
        aus.append({k: e.get(k) for k in (
            'quelle', 'fahrt', 'followpath_s', 'frage_s', 'regler', 'tor', 'bewegung',
            'steht_s', 'kollision', 'anlaesse', 'knoten', 'teil_a', 'rueckweg_m', 'spur_grund')})
    return {
        'ereignisse': aus, 'anzahl': len(aus), 'baumlog': bool(baumlog),
        'quellen': _zaehlen(e['quelle'] for e in aus),
        'mit_frage': sum(1 for e in aus if e['frage_s'] is not None),
        'regler_klassen': _zaehlen(e['regler']['klasse'] for e in aus),
        'aufgabe_null': sum(1 for e in aus if e['regler'].get('aufgabe_null_s') is not None),
        'regler_halt_s': halt_s, 'zul_min_m': zul_m,
        'nullfolge_ab_halt': sum(1 for e in aus if e['regler']['nullfolge_ende_s'] >= halt_s),
        'anlass_nach': [{'nach_s': nach, 'anlaesse': _zaehlen(
            _anlass_name(e['anlaesse'][j]) for e in aus)} for j, nach in enumerate(FKC_NACH_S)],
        'anlass_knoten': _zaehlen(_anlass_name(e['knoten']) for e in aus),
        'anlass_teil_a': _zaehlen(
            _anlass_name(e['teil_a']) if e['teil_a'] else 'kein Halt in Teil A' for e in aus),
        'spur_zugelassen': sum(1 for e in aus if (e['rueckweg_m'] or 0.0) >= zul_m - 1e-9),
    }


def _s(wert, stellen=2) -> str:
    return '–' if wert is None else f"{'+' if wert > 0 else ''}{komma(wert, stellen)} s"


def _reihe_text(r) -> str:
    teile = [f"{r['anzahl']} Nachrichten, davon null {r['null']}",
             f"Nullfolge am Ende {r['nullfolge_ende_n']} ({komma(r['nullfolge_ende_s'])} s), "
             f"längste {komma(r['nullfolge_laengste_s'])} s"]
    if r['luecken']:
        teile.append(f"Lücken über {komma(FKC_LUECKE_S, 1)} s: " + ', '.join(
            f"{_s(lu['ab_s'])} für {komma(lu['laenge_s'])} s"
            + (' bis zum Ereignis' if lu['bis_ereignis'] else '') for lu in r['luecken']))
    else:
        teile.append(f"keine Lücke über {komma(FKC_LUECKE_S, 1)} s")
    alter = '–' if r['alter_s'] is None else f"{komma(r['alter_s'])} s"
    fahrt = 'keiner' if r['fahrt_alter_s'] is None else f"{komma(r['fahrt_alter_s'])} s"
    if r.get('aufgabe_null_s') is not None:
        vor = ('keine' if r['alter_vor_aufgabe_s'] is None
               else f"vor {komma(r['alter_vor_aufgabe_s'])} s")
        alter += f" (Null der Aufgabe; die Nachricht davor {vor})"
    teile.append(f'letzte Nachricht vor {alter}, letzte ungleich null vor {fahrt}')
    return '; '.join(teile)


def _klasse_text(r) -> str:
    text = REGLER_KLASSEN.get(r['klasse'], r['klasse'])
    return text + (f', {AUFGABE_TEXT}' if r.get('aufgabe_null_s') is not None else '')


def _anlass_text(a) -> str:
    if a is None:
        return 'nicht berechnet'
    if a['anlass'] == 'kein_stillstand':
        return 'kein_stillstand (nicht 0,3 s gestanden)'
    alter = 'keiner' if a.get('alter_s') is None else f"{komma(a['alter_s'])} s"
    return (f"{_anlass_name(a)} [Nullfolge {komma(a['null_s'])} s, Alter {alter}, zuletzt "
            f"{'Fahrt' if a['zuletzt_fahrt'] else 'null'}, Tor gesperrt "
            f"{komma(a['gesperrt_s'])} s, bewegt {'ja' if a['bewegt'] else 'nein'}]")


def freikommen_c_zeilen(z) -> list:
    """Zeilen der Auswertung 6 Teil C (keine Koordinaten, keine Uhrzeiten)."""
    if not z:
        return []
    kopf = ('Freikommen, wann der Anlass entsteht (Auswertung 6, Teil C; Befehlsverlauf und '
            'anlass() des Befunds dieses Stands, Takt und Odometrie wie der Knoten freikommen)')
    if z.get('fehlt'):
        return [f'{kopf}: nicht berechnet ({z["fehlt"]})']
    zeilen = [f"{kopf}: {z['anzahl']} Ereignis(se): " + (', '.join(
        f"{QUELLEN_TEXT.get(k, k)} {n}" for k, n in z['quellen'].items()) or 'keine')
        + (f"; Baum fragte Freikommen bei {z['mit_frage']}" if z['baumlog']
           else '; ohne Baumlog (Frage des Baums unbekannt, Takt ab der Zeile)')]
    if not z['anzahl']:
        return zeilen
    zeilen.append('  Regler vor dem Ereignis (ohne die Null der Aufgabe): ' + ', '.join(
        f"{REGLER_KLASSEN.get(k, k)} {n}" for k, n in z['regler_klassen'].items())
        + f"; Null der Aufgabe vor dem Ereignis abgetrennt: {z.get('aufgabe_null', 0)}"
        + f"; Nullfolge am Ende ab {komma(z['regler_halt_s'])} s: {z['nullfolge_ab_halt']}")
    for eintrag in z['anlass_nach']:
        wann = _s(eintrag['nach_s'], 1) if eintrag['nach_s'] else 'beim Ereignis'
        zeilen.append(f"  Anlass {wann}: " + ', '.join(
            f"{k} {n}" for k, n in eintrag['anlaesse'].items()))
    zeilen.append('  Anlass wie der Knoten (erster Takt nach der Frage mit 0,3 s Stillstand, '
                  'sonst kein_stillstand im ersten Takt nach 2 s): '
                  + ', '.join(f"{k} {n}" for k, n in z['anlass_knoten'].items()))
    zeilen.append('  Anlass, den Teil A am selben Halt rechnete: ' + ', '.join(
        f"{k} {n}" for k, n in z['anlass_teil_a'].items())
        + f"; gerade Spurregel (wie Teil A, zum Ereignis) erlaubte mindestens "
        f"{komma(z['zul_min_m'])} m bei {z['spur_zugelassen']}")
    for nr, e in enumerate(z['ereignisse'], 1):
        wo = f"Fahrt {e['fahrt']}" if e['fahrt'] is not None else 'außerhalb einer Fahrt'
        paar = []
        if e['quelle'] == 'geduld':
            paar.append('FollowPath gescheitert ' + (_s(e['followpath_s']) if e['followpath_s']
                                                     is not None else 'nicht im Baumlog'))
        paar.append('Baum fragte Freikommen ' + (_s(e['frage_s']) if e['frage_s'] is not None
                                                 else 'nicht (sofort)'))
        zeilen.append(f"  Ereignis {nr} ({wo}, {QUELLEN_TEXT.get(e['quelle'], e['quelle'])}; "
                      + ', '.join(paar) + ')')
        zeilen.append(f"    Regler (/cmd_vel_nav_raw) in den {komma(FKC_FENSTER_S, 0)} s davor "
                      f"({_klasse_text(e['regler'])}): "
                      + _reihe_text(e['regler'])
                      + f"; danach bis {komma(FKC_DANACH_S, 1)} s: {e['regler']['danach']}, "
                      f"davon null {e['regler']['danach_null']}")
        zeilen.append('    Fahrtor (/cmd_vel_nav) im selben Fenster: ' + _reihe_text(e['tor']))
        b = e['bewegung']
        zeilen.append(f"    Bewegung (/odom) in den {komma(FKC_FENSTER_S, 0)} s davor: Weg "
                      f"{komma(b['weg_m'])} m, Drehung {komma(b['drehung_grad'], 0)}°; steht "
                      + ('nicht (Ruhe wie der Knoten)' if e.get('steht_s') is None
                         else f"seit {komma(e['steht_s'])} s")
                      + f"; „collision ahead“ in den {komma(FKC_FENSTER_S, 0)} s davor: "
                      f"{e['kollision']}")
        zeilen.append('    Anlass: ' + '; '.join(
            ('beim Ereignis ' if not a or not a['nach_s'] else f"{_s(a['nach_s'], 1)} ")
            + _anlass_text(a) for a in e['anlaesse']))
        k = e['knoten']
        zeilen.append('    Wie der Knoten: ' + ('nicht berechnet' if k is None else
                                                f"Takt {_s(k['nach_frage_s'])} nach der Frage "
                                                f"({_s(k['nach_s'])} nach dem Ereignis): "
                                                + _anlass_text(k)))
        a = e['teil_a']
        zeilen.append('    Teil A: ' + ('kein Halt ab 1 s um das Ereignis' if a is None else
                                        f"Halt ab {_s(a['beginn_s'])}, gerechnet bei "
                                        f"{_s(a['nach_s'])}: {_anlass_name(a)}")
                      + f"; gerade Spurregel zum Ereignis {komma(e['rueckweg_m'] or 0.0)} m"
                      + (f" ({e['spur_grund']})" if e.get('spur_grund') else ''))
    return zeilen


# --- Auswertung 7: Kreisel, Räder, eigene Laserpunkte (P-G3, P-G7) ----------
#
# Folgepaket „Spur rückwärts“ (Entwurf 7.2): Was die Regel der gebogenen
# Spur über Kreisel, Räder und Laser annimmt, an einer Aufzeichnung messen.
# (a) Gierdrift im Stand (Fenster ohne Fahrbefehl ab 40 s) und daraus ein
#     VORSCHLAG für SPUR_ALTER_S (Entwurf 2.3, 9.1 Nr. 11), gebogen und gerade;
# (b) Drehen auf der Stelle: Drehung laut Rädern gegen laut Kreisel, Weg von
#     base_link in /odom je Grad, ob die vorläufige Drehprüfung ausgelöst hätte;
# (c) Rauschen der Gier im Stand und der Radgeschwindigkeiten im Stand und bei
#     kleinem, gleichbleibendem Befehl;
# (d) P-G7: Laserpunkte im eigenen Umriss ohne Polster und im Polster, wenn
#     Amadeus steht. Ob die Umgebung dabei frei war, prüft die Auswertung
#     nicht: Eigene Punkte belegt nur eine Standaufnahme bei freier Umgebung
#     (Entwurf 7.2 P-G7). Im Umriss ohne Polster kann nichts Fremdes liegen
#     (dort steht Amadeus); im Polster schon, etwa an Halten vor Türen und
#     Wänden in K-6i/K-6j. Die Zeile sagt das.
# Fehlt ein nötiges Thema, sagt der Teil das ausdrücklich. Nur Zahlen.

A7_STAND_MIN_S = 40.0       # Entwurf 7.2: Stand über 40 s
A7_D_VORBEHALT = ('ob die Umgebung frei war, prüft die Auswertung nicht: eigene Punkte belegt '
                  'nur eine Standaufnahme bei freier Umgebung (P-G7); im Polster können sonst '
                  'fremde liegen, etwa an Halten vor Türen und Wänden, im Umriss ohne Polster nicht')
A7_FENSTER_S = 40.0         # Drift je 40 s, gleitend
A7_SCHRITT_S = 1.0
A7_BEFEHL_UM_S = OHNE_BEFEHL_UM_S   # so nah an einem Fahrbefehl ≠ 0 ist kein Stand
A7_LUECKE_S = 0.5           # längere Lücke der Odometrie beendet einen Stand
A7_RAUSCH_STAND_MIN_S = 5.0  # Rauschen im Stand ab so langen Ständen
A7_DREH_MIN_S = 1.0         # Drehen auf der Stelle ab so lange
A7_DREH_MIN_GRAD = 5.0      # und ab so viel Drehung
A7_DREH_LUECKE_S = 0.2
A7_KLEIN_MPS = 0.06         # kleines Tempo je Rad (Rückfahrt höchstens 0,036)
A7_RAD_MIN_MPS = 0.003      # Entwurf 2.3, RAD_MIN
A7_GLEICH_MPS = 0.002       # Befehl je Rad gilt als gleichbleibend
A7_KLEIN_MIN_S = 1.0
A7_ANLAUF_S = 0.5           # erst danach zählt das Rauschen
A7_TAKT_S = 0.05
A7_BEFEHL_FRISCH_S = 0.12   # Befehl (20 Hz) gilt so lange; danach kein Sollwert mehr
# Frist des geraden Pakets bei 0,40 m (Fahrtor: Weg / 0,036 + 3,5 s + 1,5 s;
# bis zur Gegenprüfung F0 mit 0,049 m/s)
FK_FRIST_GERADE_S = 0.40 / 0.036 + 3.5 + 1.5
EIGEN_OHNE_POLSTER = (-0.11, 0.31, 0.23)    # footprint (nav2_params_real.yaml)
EIGEN_MIT_POLSTER = KONTUR_RECHTECK          # footprint plus footprint_padding


def _fehlt(*themen) -> dict:
    return {'fehlt': 'Thema fehlt in der Aufzeichnung: ' + ' oder '.join(themen)}


def befehl_zeiten(kette) -> np.ndarray:
    """Zeiten aller Fahrbefehle ungleich null auf den Themen der Kette."""
    zeiten = []
    for thema in KETTE:
        t, v, w = kette.get(thema, ([], [], []))
        zeiten += [tt for tt, vv, ww in zip(t, v, w) if abs(vv) > 1e-4 or abs(ww) > 1e-4]
    return np.array(sorted(zeiten), dtype=float)


def stand_fenster(odom_t, v, w, befehl_t, mindestens_s) -> list:
    """Längste Stücke, in denen Amadeus laut /odom steht und kein Fahrbefehl
    ungleich null näher als A7_BEFEHL_UM_S ist: [(von, bis)]."""
    t = np.asarray(odom_t, dtype=float)
    if len(t) < 2:
        return []
    steht = (np.abs(v) <= STEHEN_V) & (np.abs(w) <= STEHEN_W)
    if len(befehl_t):
        k = np.searchsorted(befehl_t, t)
        naechst = np.minimum(np.abs(befehl_t[np.clip(k, 0, len(befehl_t) - 1)] - t),
                             np.abs(befehl_t[np.clip(k - 1, 0, len(befehl_t) - 1)] - t))
        steht &= naechst > A7_BEFEHL_UM_S
    stuecke, anfang = [], None
    for i in range(len(t)):
        if steht[i] and anfang is not None and t[i] - t[i - 1] > A7_LUECKE_S:
            stuecke.append((anfang, t[i - 1]))
            anfang = None
        if steht[i] and anfang is None:
            anfang = t[i]
        elif not steht[i] and anfang is not None:
            stuecke.append((anfang, t[i - 1]))
            anfang = None
    if anfang is not None:
        stuecke.append((anfang, t[-1]))
    return [(a, b) for a, b in stuecke if b - a >= mindestens_s]


def gier_drift(odom_t, gier, von, bis) -> dict:
    """Drift der Gier in einem Stand: Steigung (Ausgleichsgerade) über das ganze
    Stück und größte über A7_FENSTER_S gleitend, Rauschen um die Gerade."""
    t = np.asarray(odom_t, dtype=float)
    m = (t >= von) & (t <= bis)
    tt, gg = t[m], np.unwrap(np.asarray(gier, dtype=float)[m])
    steigung, achse = np.polyfit(tt - tt[0], gg, 1)
    rest = gg - (achse + steigung * (tt - tt[0]))
    gleitend = []
    a = tt[0]
    while a + A7_FENSTER_S <= tt[-1] + 1e-9:
        teil = (tt >= a) & (tt <= a + A7_FENSTER_S)
        gleitend.append(np.polyfit(tt[teil] - a, gg[teil], 1)[0])
        a += A7_SCHRITT_S
    return {'dauer_s': float(tt[-1] - tt[0]), 'drift_rad_s': float(steigung),
            'drift_40s_max_rad_s': float(max(np.abs(gleitend))) if gleitend else None,
            'gier_rauschen_rad': float(np.std(rest))}


def kreisel_im_stand(odom_t, odom_v, odom_w, odom_g, befehl_t, kreisel_roh, ohne_befehle):
    """(a) Gierdrift im Stand und der Vorschlag für SPUR_ALTER_S."""
    fwm = freikommen_weg_baustein()
    staende = stand_fenster(odom_t, odom_v, odom_w, befehl_t, A7_STAND_MIN_S)
    aus = {'befehle_fehlen': ohne_befehle,
           'kreisel_roh_fehlt': not len(kreisel_roh['t'])}
    if not staende:
        aus['kein_stand'] = True
        return aus
    fenster = []
    for von, bis in staende:
        d = gier_drift(odom_t, odom_g, von, bis)
        if len(kreisel_roh['t']):
            kt = np.asarray(kreisel_roh['t'], dtype=float)
            kw = np.asarray(kreisel_roh['w'], dtype=float)
            sel = (kt >= von) & (kt <= bis)
            d['kreisel_roh_mittel_rad_s'] = float(np.mean(kw[sel])) if sel.any() else None
        fenster.append(d)
    drift = max(abs(d['drift_40s_max_rad_s'] or abs(d['drift_rad_s'])) for d in fenster)
    gebogen = fwm.spur_alter_vorschlag_s(drift, fwm.FRIST_MAX_S)
    gerade = fwm.spur_alter_vorschlag_s(drift, FK_FRIST_GERADE_S)
    aus.update(fenster=fenster, drift_max_rad_s=drift,
               vorschlag_gebogen_s=gebogen, vorschlag_gerade_s=gerade,
               frist_gebogen_s=fwm.FRIST_MAX_S, frist_gerade_s=FK_FRIST_GERADE_S,
               drift_rad_max=fwm.GIERDRIFT_RAD_MAX, alter_min_s=fwm.SPUR_ALTER_MIN_S,
               alter_heute_s=fwm.SPUR_ALTER_S)
    return aus


def dreh_stuecke(odom_t, odom_v, odom_w) -> list:
    """Drehen auf der Stelle laut /odom (DREHEN_W, DREHEN_V wie Auswertung 1):
    [(von, bis)], Lücken bis A7_DREH_LUECKE_S überbrückt, ab A7_DREH_MIN_S."""
    t = np.asarray(odom_t, dtype=float)
    dreht = (np.abs(odom_w) >= DREHEN_W) & (np.abs(odom_v) < DREHEN_V)
    stuecke, anfang, letzt, richtung = [], None, None, 0
    for i in range(len(t)):
        r = int(np.sign(odom_w[i])) if dreht[i] else 0
        if r and anfang is not None and (r != richtung or t[i] - letzt > A7_DREH_LUECKE_S):
            stuecke.append((anfang, letzt))
            anfang = None
        if r and anfang is None:
            anfang, richtung = t[i], r
        if r:
            letzt = t[i]
    if anfang is not None:
        stuecke.append((anfang, letzt))
    return [(a, b) for a, b in stuecke if b - a >= A7_DREH_MIN_S]


def _integral(quelle, von, bis):
    """∫ w dt über [von, bis] aus (t, w); None ohne Proben an beiden Enden."""
    if quelle is None:
        return None
    t, w = (np.asarray(a, dtype=float) for a in quelle)
    if len(t) < 2 or t[0] > von + FKB_RAD_ALTER_S or t[-1] < bis - FKB_RAD_ALTER_S:
        return None
    kum = np.concatenate([[0.0], np.cumsum(0.5 * (w[1:] + w[:-1]) * np.diff(t))])
    a, b = np.interp([von, bis], t, kum)
    return float(b - a)


def drehen_raeder_kreisel(odom_t, odom_v, odom_w, odom_x, odom_y, odom_g, raeder, kreisel_roh,
                          fahrten=()):
    """(b) Je Drehen auf der Stelle: Kreisel (/odom-Gier), Räder, Kreisel roh,
    Weg von base_link je Grad; dazu die vorläufige Drehprüfung über die Fahrten."""
    fwm = freikommen_weg_baustein()
    t = np.asarray(odom_t, dtype=float)
    gg = np.unwrap(np.asarray(odom_g, dtype=float))
    stuecke = []
    roh = ((kreisel_roh['t'], kreisel_roh['w']) if len(kreisel_roh['t']) >= 2 else None)
    for von, bis in dreh_stuecke(odom_t, odom_v, odom_w):
        m = (t >= von) & (t <= bis)
        kreisel = float(gg[m][-1] - gg[m][0])
        if abs(math.degrees(kreisel)) < A7_DREH_MIN_GRAD:
            continue
        weg = float(np.sum(np.hypot(np.diff(np.asarray(odom_x)[m]),
                                    np.diff(np.asarray(odom_y)[m]))))
        netto = float(math.hypot(np.asarray(odom_x)[m][-1] - np.asarray(odom_x)[m][0],
                                 np.asarray(odom_y)[m][-1] - np.asarray(odom_y)[m][0]))
        rad = _integral(raeder, von, bis)
        e = {'dauer_s': bis - von, 'kreisel_grad': math.degrees(kreisel),
             'weg_mm_je_grad': 1000.0 * weg / abs(math.degrees(kreisel)),
             'versatz_mm_je_grad': 1000.0 * netto / abs(math.degrees(kreisel)),
             'kreisel_roh_grad': None}
        roh_drehung = _integral(roh, von, bis) if roh is not None else None
        if roh_drehung is not None:
            e['kreisel_roh_grad'] = math.degrees(roh_drehung)
        if rad is not None:
            e.update(raeder_grad=math.degrees(rad), verhaeltnis=rad / kreisel,
                     unterschied_grad=math.degrees(rad - kreisel),
                     pruefung_loest_aus=abs(kreisel - rad) > (
                         fwm.DREH_TOL_REL * abs(kreisel) + fwm.DREH_TOL_ABS_RAD))
        stuecke.append(e)
    aus = {'stuecke': stuecke, 'raeder_fehlen': raeder is None,
           'kreisel_roh_fehlt': roh is None}
    if raeder is not None and len(t) >= 2:
        dth_r = drehung_je_intervall(t, raeder)
        pruefung = fwm.Drehpruefung()
        ausloesungen, vorher_ok, verhaeltnis = 0, True, []
        for k in range(1, len(t)):
            if not any(f['start'] <= t[k] <= f['ende_s'] for f in fahrten) or \
                    not np.isfinite(dth_r[k]):
                continue
            ok = pruefung.odom(float(t[k]), float(gg[k] - gg[k - 1]), float(dth_r[k]))
            if not ok and vorher_ok:
                ausloesungen += 1
            vorher_ok = ok
            abstand, erlaubt = pruefung.unterschied()
            if pruefung.betrag > 0.05:
                verhaeltnis.append(abstand / pruefung.betrag)
        aus.update(drehpruefung_ausloesungen=ausloesungen,
                   drehpruefung_anteil_max=max(verhaeltnis) if verhaeltnis else None,
                   tol_rel=fwm.DREH_TOL_REL, tol_abs_rad=fwm.DREH_TOL_ABS_RAD,
                   fenster_s=fwm.DREH_FENSTER_S)
    return aus


def rad_tempo(radodom, basis):
    """(t, links, rechts) in m/s laut Rädern: /fusion/hwt601/wheel_odom_raw,
    sonst Encoderstände aus base_hardware; None ohne beides."""
    if len(radodom['t']) >= 2:
        t = np.asarray(radodom['t'], dtype=float)
        v, w = np.asarray(radodom['v'], dtype=float), np.asarray(radodom['w'], dtype=float)
        return t, v - w * RAD_ABSTAND_M / 2, v + w * RAD_ABSTAND_M / 2, RAD_ODOM
    bt = np.asarray(basis.get('t', []), dtype=float)
    if len(bt) < 3 or not basis.get('je_umdrehung'):
        return None
    zeiten = np.arange(bt.min(), bt.max(), A7_TAKT_S)
    k = 2 * math.pi * RAD_RADIUS_M / 60.0 / GETRIEBE
    links = encoder_drehzahl(bt, basis.get('enc_l', []), zeiten, basis['je_umdrehung']) * k
    rechts = -encoder_drehzahl(bt, basis.get('enc_r', []), zeiten, basis['je_umdrehung']) * k
    gut = np.isfinite(links) & np.isfinite(rechts)
    if gut.sum() < 3:
        return None
    return zeiten[gut], links[gut], rechts[gut], f'Encoder in {BASIS_ZUSTAND}'


def _p95(werte):
    return float(np.percentile(np.abs(werte), 95)) if len(werte) else None


def rauschen(odom_t, odom_v, odom_w, odom_g, befehl_t, tempo, kette) -> dict:
    """(c) Rauschen der Gier im Stand und der Radgeschwindigkeiten im Stand und
    bei kleinem, gleichbleibendem Befehl (/cmd_vel, sonst /cmd_vel_smoothed)."""
    t = np.asarray(odom_t, dtype=float)
    aus = {}
    staende = stand_fenster(odom_t, odom_v, odom_w, befehl_t, A7_RAUSCH_STAND_MIN_S)
    if staende:
        w_std, gier_std, dauer = [], [], 0.0
        for von, bis in staende:
            m = (t >= von) & (t <= bis)
            w_std.append(float(np.std(np.asarray(odom_w)[m])))
            gier_std.append(gier_drift(odom_t, odom_g, von, bis)['gier_rauschen_rad'])
            dauer += bis - von
        aus['stand'] = {'staende': len(staende), 'dauer_s': dauer,
                        'w_std_rad_s': max(w_std), 'gier_std_rad': max(gier_std)}
    if tempo is None:
        aus['raeder'] = _fehlt(RAD_ODOM, f'Encoderstände in {BASIS_ZUSTAND}')
        return aus
    rt, links, rechts, quelle = tempo
    r = {'quelle': quelle}
    if staende:
        sel = np.zeros(len(rt), dtype=bool)
        for von, bis in staende:
            sel |= (rt >= von) & (rt <= bis)
        if sel.any():
            r['stand'] = {'links_std': float(np.std(links[sel])),
                          'rechts_std': float(np.std(rechts[sel])),
                          'groesster': float(max(np.max(np.abs(links[sel])),
                                                 np.max(np.abs(rechts[sel]))))}
    thema = next((th for th in ('/cmd_vel', '/cmd_vel_smoothed')
                  if len(kette.get(th, ((),))[0])), None)
    if thema is None:
        r['klein'] = _fehlt('/cmd_vel', '/cmd_vel_smoothed')
        aus['raeder'] = r
        return aus
    ct, cv, cw = (np.asarray(a, dtype=float) for a in kette[thema])
    gitter = np.arange(max(rt[0], ct[0]), min(rt[-1], ct[-1]), A7_TAKT_S)
    soll_v = halten(ct, cv, gitter, A7_BEFEHL_FRISCH_S)
    soll_w = halten(ct, cw, gitter, A7_BEFEHL_FRISCH_S)
    soll = np.stack([soll_v - soll_w * RAD_ABSTAND_M / 2, soll_v + soll_w * RAD_ABSTAND_M / 2])
    ist = np.stack([np.interp(gitter, rt, links), np.interp(gitter, rt, rechts)])
    passend = (np.all(np.isfinite(soll), axis=0) & np.all(np.abs(soll) <= A7_KLEIN_MPS, axis=0)
               & (np.max(np.abs(soll), axis=0) >= A7_RAD_MIN_MPS))
    reste = ([], [])
    stuecke, i = 0, 0
    while i < len(gitter):
        if not passend[i]:
            i += 1
            continue
        j = i
        while (j + 1 < len(gitter) and passend[j + 1]
               and np.all(np.abs(soll[:, j + 1] - soll[:, i]) <= A7_GLEICH_MPS)):
            j += 1
        if gitter[j] - gitter[i] >= A7_KLEIN_MIN_S + A7_ANLAUF_S:
            m = gitter[i:j + 1] >= gitter[i] + A7_ANLAUF_S
            stuecke += 1
            for rad in (0, 1):
                werte = ist[rad, i:j + 1][m]
                reste[rad].extend((werte - np.median(werte)).tolist())
        i = j + 1
    r['klein'] = {'thema': thema, 'stuecke': stuecke,
                  'dauer_s': len(reste[0]) * A7_TAKT_S,
                  'links_std': float(np.std(reste[0])) if reste[0] else None,
                  'rechts_std': float(np.std(reste[1])) if reste[1] else None,
                  'links_p95': _p95(reste[0]), 'rechts_p95': _p95(reste[1])}
    aus['raeder'] = r
    return aus


def eigene_punkte(punkte_basis, richtung_grad) -> tuple:
    """(d) Punkte im Umriss ohne Polster und im Polster (Ring), je auch ohne
    die Strahlen im Mastsektor."""
    px, py = punkte_basis[:, 0], punkte_basis[:, 1]
    innen = _in_rechteck(px, py, EIGEN_OHNE_POLSTER)
    polster = _in_rechteck(px, py, EIGEN_MIT_POLSTER) & ~innen
    mast = _im_mast(richtung_grad)
    return (int(innen.sum()), int(polster.sum()), int((innen & ~mast).sum()),
            int((polster & ~mast).sum()))


def eigene_punkte_zusammen(roh) -> dict:
    """(d) über alle Scans im Stand: Zahl, größter Wert, Median, Anteil mit ≥ 1."""
    if not roh:
        return {'scans': 0}
    a = np.asarray(roh, dtype=int)
    namen = ('ohne_polster', 'polster', 'ohne_polster_ohne_mast', 'polster_ohne_mast')
    return {'scans': len(roh), **{n: {'max': int(a[:, i].max()),
                                     'median': float(np.median(a[:, i])),
                                     'anteil_mit_punkt': float(np.mean(a[:, i] >= 1))}
                                  for i, n in enumerate(namen)}}


def _grad_h(rad_s) -> str:
    return komma(math.degrees(rad_s) * 3600.0, 1)


def auswertung_7_zeilen(z) -> list:
    """Zeilen der Auswertung 7 (nur Zahlen)."""
    if not z:
        return []
    kopf = 'Kreisel, Räder und eigene Laserpunkte (Auswertung 7, P-G3 und P-G7)'
    if z.get('fehlt'):
        return [f'{kopf}: nicht berechnet ({z["fehlt"]})']
    zeilen = [f'{kopf}:']
    a = z.get('a')
    if a is None:
        pass
    elif a.get('fehlt'):
        zeilen.append(f"  (a) Gierdrift im Stand: {a['fehlt']}")
    elif a.get('kein_stand'):
        zeilen.append(f"  (a) Gierdrift im Stand: kein Stand von mindestens "
                      f"{komma(A7_STAND_MIN_S, 0)} s ohne Fahrbefehl in der Aufzeichnung")
    else:
        for nr, d in enumerate(a['fenster'], 1):
            zeilen.append(
                f"  (a) Stand {nr}: {komma(d['dauer_s'], 0)} s ohne Fahrbefehl, Gierdrift /odom "
                f"{komma(d['drift_rad_s'] * 1e6, 1)} µrad/s ({_grad_h(d['drift_rad_s'])}°/h), "
                f"größte über {komma(A7_FENSTER_S, 0)} s "
                f"{komma((d['drift_40s_max_rad_s'] or 0.0) * 1e6, 1)} µrad/s, Rauschen der "
                f"Gier {komma(d['gier_rauschen_rad'] * 1e3, 2)} mrad"
                + (f", Kreisel roh im Mittel {komma(d['kreisel_roh_mittel_rad_s'] * 1e6, 1)} "
                   f"µrad/s" if d.get('kreisel_roh_mittel_rad_s') is not None else ''))
        zeilen.append(
            f"  (a) VORSCHLAG (nicht übernommen, Entwurf 2.3): größte Drift "
            f"{komma(a['drift_max_rad_s'] * 1e6, 1)} µrad/s → SPUR_ALTER_S = min("
            f"{komma(a['alter_heute_s'], 0)} s; {komma(a['drift_rad_max'], 4)} rad / Drift − "
            f"Frist): gebogen (Frist {komma(a['frist_gebogen_s'], 1)} s) "
            f"{komma(a['vorschlag_gebogen_s'], 1)} s, gerade (Frist "
            f"{komma(a['frist_gerade_s'], 1)} s) {komma(a['vorschlag_gerade_s'], 1)} s"
            + (f"; unter {komma(a['alter_min_s'], 0)} s: nach Entwurf 2.3 statt kürzen die "
               "Reserve vergrößern (D_ABBRUCH_M kleiner, nicht unter 10 mm), reicht das nicht: "
               "kein gebogenes Freikommen"
               if min(a['vorschlag_gebogen_s'], a['vorschlag_gerade_s']) < a['alter_min_s']
               else ''))
    if a and a.get('befehle_fehlen'):
        zeilen.append('  (a) Thema fehlt in der Aufzeichnung: /cmd_vel_nav und /cmd_vel – '
                      '„ohne Fahrbefehl“ nur aus der Odometrie')
    if a and a.get('kreisel_roh_fehlt'):
        zeilen.append(f'  (a) Thema fehlt in der Aufzeichnung: {KREISEL_ROH} (Kreisel roh; '
                      'Drift nur aus /odom)')
    b = z.get('b')
    if b is None:
        pass
    elif b.get('fehlt'):
        zeilen.append(f"  (b) Drehen auf der Stelle: {b['fehlt']}")
    else:
        st = b.get('stuecke', [])
        if not st:
            zeilen.append('  (b) Drehen auf der Stelle: kein Drehen ab '
                          f'{komma(A7_DREH_MIN_S, 0)} s und {komma(A7_DREH_MIN_GRAD, 0)}°')
        else:
            mit = [e for e in st if 'verhaeltnis' in e]
            zeilen.append(
                f"  (b) Drehen auf der Stelle: {len(st)} Mal, Weg von base_link in /odom je "
                f"Grad Median {komma(_median([e['weg_mm_je_grad'] for e in st]), 2)} mm, "
                f"höchstens {komma(max(e['weg_mm_je_grad'] for e in st), 2)} mm (Versatz "
                f"höchstens {komma(max(e['versatz_mm_je_grad'] for e in st), 2)} mm je Grad)"
                + (f"; Räder/Kreisel Median {komma(_median([e['verhaeltnis'] for e in mit]), 3)}, "
                   f"kleinstes {komma(min(e['verhaeltnis'] for e in mit), 3)}, größtes "
                   f"{komma(max(e['verhaeltnis'] for e in mit), 3)}, Unterschied höchstens "
                   f"{komma(max(abs(e['unterschied_grad']) for e in mit), 1)}°; vorläufige "
                   f"Drehprüfung hätte je Drehen {sum(e['pruefung_loest_aus'] for e in mit)}-mal "
                   "ausgelöst" if mit else ''))
            for nr, e in enumerate(st, 1):
                zeilen.append(
                    f"    Drehen {nr}: {komma(e['dauer_s'], 1)} s, Kreisel "
                    f"{komma(e['kreisel_grad'], 1)}°"
                    + (f", Räder {komma(e['raeder_grad'], 1)}° (Verhältnis "
                       f"{komma(e['verhaeltnis'], 3)}, Unterschied "
                       f"{komma(e['unterschied_grad'], 1)}°)" if 'raeder_grad' in e else '')
                    + (f", Kreisel roh {komma(e['kreisel_roh_grad'], 1)}°"
                       if e.get('kreisel_roh_grad') is not None else '')
                    + f", Weg {komma(e['weg_mm_je_grad'], 2)} mm je Grad")
        if b.get('raeder_fehlen'):
            zeilen.append(f'  (b) Thema fehlt in der Aufzeichnung: {RAD_ODOM} oder Encoderstände '
                          f'in {BASIS_ZUSTAND} (Räder gegen Kreisel nicht berechnet)')
        elif 'drehpruefung_ausloesungen' in b:
            zeilen.append(
                f"  (b) Vorläufige Drehprüfung (Räder gegen Kreisel über "
                f"{komma(b['fenster_s'], 0)} s, Toleranz {komma(b['tol_rel'], 2)} × Drehung + "
                f"{komma(b['tol_abs_rad'], 3)} rad) in den Fahrten: hätte "
                f"{b['drehpruefung_ausloesungen']}-mal die Spur geleert; Unterschied höchstens "
                + (f"{prozent(b['drehpruefung_anteil_max'], 1)} der gedrehten Winkel"
                   if b.get('drehpruefung_anteil_max') is not None else '–'))
    c = z.get('c')
    if c is None:
        pass
    elif c.get('fehlt'):
        zeilen.append(f"  (c) Rauschen: {c['fehlt']}")
    else:
        s = c.get('stand')
        zeilen.append(
            '  (c) Gier im Stand: ' + (
                f"{s['staende']} Stände ab {komma(A7_RAUSCH_STAND_MIN_S, 0)} s "
                f"({komma(s['dauer_s'], 0)} s), Drehrate /odom Streuung höchstens "
                f"{komma(s['w_std_rad_s'] * 1e3, 2)} mrad/s, Gier um die Gerade höchstens "
                f"{komma(s['gier_std_rad'] * 1e3, 2)} mrad" if s else
                f'kein Stand ab {komma(A7_RAUSCH_STAND_MIN_S, 0)} s ohne Fahrbefehl'))
        r = c.get('raeder') or {}
        if r.get('fehlt'):
            zeilen.append(f"  (c) Radgeschwindigkeiten: {r['fehlt']}")
        else:
            rs = r.get('stand')
            zeilen.append(
                f"  (c) Radgeschwindigkeiten (aus {r['quelle']}) im Stand: "
                + (f"Streuung links {komma(rs['links_std'] * 1e3, 2)} mm/s, rechts "
                   f"{komma(rs['rechts_std'] * 1e3, 2)} mm/s, größter Betrag "
                   f"{komma(rs['groesster'] * 1e3, 2)} mm/s" if rs else 'kein Stand'))
            k = r.get('klein') or {}
            if k.get('fehlt'):
                zeilen.append(f"  (c) Radgeschwindigkeiten bei kleinem Tempo: {k['fehlt']}")
            elif not k.get('stuecke'):
                zeilen.append(f"  (c) Radgeschwindigkeiten bei kleinem Tempo: kein gleichbleibender "
                              f"Befehl je Rad bis {komma(A7_KLEIN_MPS)} m/s über "
                              f"{komma(A7_KLEIN_MIN_S + A7_ANLAUF_S, 1)} s ({k['thema']})")
            else:
                zeilen.append(
                    f"  (c) Radgeschwindigkeiten bei kleinem Tempo ({k['stuecke']} Stücke, "
                    f"{komma(k['dauer_s'], 1)} s nach je {komma(A7_ANLAUF_S, 1)} s Anlauf, "
                    f"Befehl {k['thema']}): Streuung links {komma(k['links_std'] * 1e3, 2)} mm/s, "
                    f"rechts {komma(k['rechts_std'] * 1e3, 2)} mm/s; 95 % innerhalb links "
                    f"{komma(k['links_p95'] * 1e3, 2)} mm/s, rechts "
                    f"{komma(k['rechts_p95'] * 1e3, 2)} mm/s")
    d = z.get('d')
    if d is None:
        pass
    elif d.get('fehlt'):
        zeilen.append(f"  (d) Laserpunkte im eigenen Umriss: {d['fehlt']}")
    elif not d.get('scans'):
        zeilen.append('  (d) Laserpunkte im eigenen Umriss: kein Scan im Stand')
    else:
        teile = []
        for n, text in (('ohne_polster', 'im Umriss ohne Polster'),
                        ('polster', 'im Polster (2 cm)'),
                        ('ohne_polster_ohne_mast', 'ohne Polster, ohne Mastsektor'),
                        ('polster_ohne_mast', 'im Polster, ohne Mastsektor')):
            e = d[n]
            teile.append(f"{text}: höchstens {e['max']}, Median {komma(e['median'], 1)}, "
                         f"Scans mit Punkt {prozent(e['anteil_mit_punkt'], 1)}")
        zeilen.append(f"  (d) Laserpunkte im eigenen Umriss je Scan im Stand ({d['scans']} Scans; "
                      f"{A7_D_VORBEHALT}): " + '; '.join(teile))
    return zeilen


def auswertung_7(odom_t, odom_v, odom_w, odom_x, odom_y, odom_g, kette, radodom, kreisel_roh,
                 basis, fahrten, eigen_roh, scans_da, laser_da) -> dict:
    """Auswertung 7 über die ganze Aufzeichnung; je Teil ein Ergebnis oder
    ``fehlt`` (Thema fehlt) bzw. ``Fehler in der Auswertung``."""
    try:
        freikommen_weg_baustein()
    except ImportError as fehler:
        return {'fehlt': f'robot_navigation nicht geladen: {ohne_zahlen(str(fehler))}'}
    fehler = {'fehlt': 'Fehler in der Auswertung'}
    aus = {}
    befehl_t = befehl_zeiten(kette)
    ohne_befehle = not any(len(kette.get(th, ((),))[0]) for th in KETTE)
    tempo = _sicher(rad_tempo, radodom, basis)
    raeder = None if tempo is None else (
        (np.asarray(radodom['t'], dtype=float),
         np.asarray(radodom['w'], dtype=float)) if len(radodom['t']) >= 2
        else (tempo[0], (tempo[2] - tempo[1]) / RAD_ABSTAND_M))
    if len(odom_t) < 2:
        aus['a'] = aus['b'] = aus['c'] = _fehlt('/odom')
    else:
        aus['a'] = _sicher(kreisel_im_stand, odom_t, odom_v, odom_w, odom_g, befehl_t,
                           kreisel_roh, ohne_befehle) or fehler
        aus['b'] = _sicher(drehen_raeder_kreisel, odom_t, odom_v, odom_w, odom_x, odom_y,
                           odom_g, raeder, kreisel_roh, fahrten) or fehler
        aus['c'] = _sicher(rauschen, odom_t, odom_v, odom_w, odom_g, befehl_t, tempo,
                           kette) or fehler
    if not scans_da:
        aus['d'] = _fehlt('/scan_normiert')
    elif not laser_da:
        aus['d'] = _fehlt('/tf_static (Lage des Lasers)')
    elif len(odom_t) < 2:
        aus['d'] = _fehlt('/odom')
    else:
        aus['d'] = _sicher(eigene_punkte_zusammen, eigen_roh) or fehler
    return aus


# --- Aufzeichnung lesen -----------------------------------------------------

def _leser(pfad: Path, themen):
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message
    meta = pfad / 'metadata.yaml'
    if not meta.exists():
        raise SystemExit(f'{pfad}: metadata.yaml fehlt – die Aufnahme lief nicht sauber zu Ende. '
                         f'Erst nach ihrem Ende „ros2 bag reindex {pfad} -s sqlite3“, dann erneut.')
    import yaml
    speicher = yaml.safe_load(meta.read_text())['rosbag2_bagfile_information']['storage_identifier']
    leser = rosbag2_py.SequentialReader()
    leser.open(rosbag2_py.StorageOptions(uri=str(pfad), storage_id=speicher),
               rosbag2_py.ConverterOptions(input_serialization_format='cdr',
                                           output_serialization_format='cdr'))
    typen = {t.name: t.type for t in leser.get_all_topics_and_types()}
    themen = [t for t in themen if t in typen]
    if not themen:
        return
    leser.set_filter(rosbag2_py.StorageFilter(topics=themen))
    klassen = {t: get_message(typen[t]) for t in themen}
    while leser.has_next():
        thema, daten, t_ns = leser.read_next()
        yield thema, deserialize_message(daten, klassen[thema]), t_ns * 1e-9


def auswerten(pfad: Path, drehgrenze=None, vollscan: bool = True,
              lagepruefung: bool = True) -> dict:
    """``drehgrenze``: FollowPath.max_angular_accel der aufgezeichneten Fahrt
    (rad/s²); None liest sie aus dem Profil der Raumfahrt dieses Stands.
    ``vollscan``: am Ende jeder Pause die globale Suche des Starts nachrechnen
    (einige Sekunden je Pause). ``lagepruefung``: die laufende Lageprüfung alle
    0,5 s nachrechnen (Auswertung 5; nach einem Versetzen bis etwa 0,1 s je
    Probe)."""
    FEHLER_AUSWERTUNG_4.clear()
    grenze_quelle = 'Angabe'
    if drehgrenze is None:
        drehgrenze, grenze_quelle = drehgrenze_aus_profil(), 'nav2_raumfahrt.yaml dieses Stands'
    klemme = None if drehgrenze is None else float(drehgrenze) / REGLER_TAKT_HZ
    tf = TfBaum()
    zaehler = {}
    baum, plaene, rosout, amcl, voraus, plan_gier = [], [], [], [], [], []
    rosout_info = []          # ausgewählte INFO-Zeilen (LOG_INFO) für Auswertung 4
    odom_t, odom_v, odom_w, odom_e = [], [], [], []
    karte = None
    versatz_baum, versatz_lage = [], []
    lok = {'t': [], 'x': [], 'y': [], 'g': [], 'e': [], 'kind': []}
    odom_x, odom_y, odom_g = [], [], []
    amcl_lagen = []           # Auswertung 5: (Empfang, Stempel, x, y, Gier) im Rahmen map
    lp_roh = []               # Auswertung 5: (Empfang, Text) von /localization/pose_check_json
    kette_roh = {thema: ([], [], []) for thema in KETTE}
    basis_roh = {k: [] for k in ('t', 'cmd_w', 'soll_l', 'soll_r', 'enc_l', 'enc_r', 'aus', 'ok')}
    basis_roh['je_umdrehung'] = None
    basis_fehler = 0
    t_erst, t_letzt = math.inf, -math.inf
    erster_teil = [t for t in THEMEN if t not in ('/scan_normiert', '/global_costmap/costmap')]
    erster_teil += [t for t in ZUSATZ_LESEN if t not in erster_teil]
    radodom = {'t': [], 'v': [], 'w': []}     # Auswertungen 6B und 7: Räder roh
    kreisel_roh = {'t': [], 'w': []}         # Auswertung 7: Kreisel roh
    for thema, m, t in _leser(pfad, erster_teil):
        zaehler[thema] = zaehler.get(thema, 0) + 1
        t_erst, t_letzt = min(t_erst, t), max(t_letzt, t)
        if thema in ('/tf', '/tf_static'):
            for tr in m.transforms:
                q, p = tr.transform.rotation, tr.transform.translation
                eltern = tr.header.frame_id.lstrip('/')
                kind = tr.child_frame_id.lstrip('/')
                if thema == '/tf_static':
                    tf.statisch_setzen(eltern, kind, p.x, p.y, gier_aus(q))
                else:
                    ts = zeit_s(tr.header.stamp)
                    tf.dynamisch_dazu(eltern, kind, ts, p.x, p.y, gier_aus(q))
                    if eltern == KARTE:
                        # Zeitstempel: AMCL stempelt map->odom mit transform_tolerance
                        # in die Zukunft; tf2 (Kostenkarte, Lage des Roboters) nutzt
                        # eine Korrektur erst ab diesem Stempel
                        for k, wert in zip('txyg', (ts, p.x, p.y, gier_aus(q))):
                            lok[k].append(wert)
                        lok['e'].append(t)        # Empfang: Auswertung 5, Umrechnung
                        lok['kind'].append(kind)
        elif thema == '/map':
            karte = Gitter.aus_nachricht(m)
        elif thema == '/odom':
            odom_t.append(zeit_s(m.header.stamp))
            odom_v.append(m.twist.twist.linear.x)
            odom_w.append(m.twist.twist.angular.z)
            odom_e.append(t)
            versatz_lage.append(t - odom_t[-1])
            # Lage der Odometrie für die Regel „Bewegung ohne Befehl“ (Auswertung 5)
            odom_x.append(m.pose.pose.position.x)
            odom_y.append(m.pose.pose.position.y)
            odom_g.append(gier_aus(m.pose.pose.orientation))
        elif thema == LAGEPRUEFUNG:
            lp_roh.append((t, m.data))
        elif thema == RAD_ODOM:
            radodom['t'].append(zeit_s(m.header.stamp))
            radodom['v'].append(m.twist.twist.linear.x)
            radodom['w'].append(m.twist.twist.angular.z)
        elif thema == KREISEL_ROH:
            kreisel_roh['t'].append(zeit_s(m.header.stamp))
            kreisel_roh['w'].append(m.angular_velocity.z)
        elif thema == '/behavior_tree_log':
            for ev in m.event_log:
                ts = zeit_s(ev.timestamp)
                versatz_baum.append(t - ts)
                baum.append((ts, ev.node_name, ev.previous_status, ev.current_status))
        elif thema == '/plan':
            xy = np.array([[p.pose.position.x, p.pose.position.y] for p in m.poses]).reshape(-1, 2)
            plaene.append((t, xy))
            plan_gier.append(gier_aus(m.poses[-1].pose.orientation) if m.poses else math.nan)
        elif thema == '/rosout':
            if m.level >= 30:
                rosout.append((t, m.level, m.name, m.msg))
            elif any(muster in m.msg for muster in LOG_INFO):
                rosout_info.append((t, m.msg))
        elif thema == '/amcl_pose':
            c = m.pose.covariance
            amcl.append((t, math.sqrt(max(c[0], 0) + max(c[7], 0)), math.sqrt(max(c[35], 0))))
            pp = m.pose.pose
            werte = (pp.position.x, pp.position.y, pp.orientation.x, pp.orientation.y,
                     pp.orientation.z, pp.orientation.w)
            # wie der Lokalisierer: nur Posen im Rahmen map mit endlichen Werten
            if m.header.frame_id.lstrip('/') == KARTE and all(math.isfinite(w) for w in werte):
                amcl_lagen.append((t, zeit_s(m.header.stamp), pp.position.x, pp.position.y,
                                   gier_aus(pp.orientation)))
        elif thema == '/lookahead_point':
            voraus.append((t, m.point.x, m.point.y, m.header.frame_id))
        elif thema in kette_roh:
            for liste, wert in zip(kette_roh[thema], (t, m.linear.x, m.angular.z)):
                liste.append(wert)
        elif thema == BASIS_ZUSTAND:
            try:
                d = json.loads(m.data)
            except ValueError:
                basis_fehler += 1
                continue

            def zahl(schluessel):
                wert = d.get(schluessel)
                return (float(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool)
                        else math.nan)

            def zaehlerstand(schluessel):
                wert = d.get(schluessel)
                return (wert & 0xFFFFFFFF if isinstance(wert, int) and not isinstance(wert, bool)
                        else None)
            basis_roh['t'].append(t)
            basis_roh['cmd_w'].append(zahl('cmd_w_radps'))
            basis_roh['soll_l'].append(zahl('motor_rpm_left'))
            basis_roh['soll_r'].append(zahl('motor_rpm_right'))
            basis_roh['enc_l'].append(zaehlerstand('encoder_position_left_u32'))
            basis_roh['enc_r'].append(zaehlerstand('encoder_position_right_u32'))
            basis_roh['aus'].append(d.get('timed_out') is True)
            basis_roh['ok'].append(d.get('encoder_feedback_ok'))
            je_u = zahl('encoder_counts_per_motor_revolution')
            if math.isfinite(je_u) and je_u > 0:
                basis_roh['je_umdrehung'] = je_u
    tf.fertig()
    vb = float(np.median(versatz_baum)) if versatz_baum else 0.0
    vl = float(np.median(versatz_lage)) if versatz_lage else 0.0
    # alles auf die Zeit der Zeitstempel (wie TF) bringen
    baum.sort(key=lambda ev: ev[0])         # stabil: Reihenfolge im Log bleibt
    baum = [(t + vb - vl, k, a, b) for t, k, a, b in baum]
    plaene = [(t - vl, xy) for t, xy in plaene]
    rosout_s = [(t - vl, s, n, x) for t, s, n, x in rosout]
    # Auswertung 4: Logzeilen mit Zeit, „kein Weg“ des Planers mit seinem Ziel
    # (steht nur im Text der Warnung; bleibt intern), Zeilen des Wächters
    log_s = sorted([(t, x) for t, _, _, x in rosout_s] + [(t - vl, x) for t, x in rosout_info])
    kein_weg_roh = []
    navfn_t = np.array(sorted(t for t, _, _, text in rosout_s
                              if 'legal potential was found' in text))
    for t, _, knoten, text in rosout_s:
        paare = ZIEL_IM_TEXT.findall(text) if any(m in text for m in KEIN_WEG_TEXTE) else []
        if paare:
            kein_weg_roh.append((t, (float(paare[-1][0]), float(paare[-1][1]))))
    kein_weg_roh.sort()
    kw_t = np.array([t for t, _ in kein_weg_roh])
    kw_bild = {}              # (Index, 'vor' | 'nach') -> (Abstand in s, Kostenkartenbild)
    stand_roh, treffer_roh, laser_in_basis = [], [], {}
    eigen_roh = []            # Auswertung 7 (d): eigene Laserpunkte je Scan im Stand
    kette_s = {thema: ([t - vl for t in tt], vv, ww) for thema, (tt, vv, ww) in kette_roh.items()}
    basis_s = dict(basis_roh, t=[t - vl for t in basis_roh['t']])
    order = np.argsort(odom_t)
    odom_t = np.asarray(odom_t)[order]
    odom_v = np.asarray(odom_v)[order]
    odom_w = np.asarray(odom_w)[order]
    odom_e = np.asarray(odom_e, dtype=float)[order] - vl     # Empfangszeit im Bezug der Stempel
    odom_x, odom_y, odom_g = (np.asarray(a, dtype=float)[order] for a in (odom_x, odom_y, odom_g))
    abstand = KartenAbstand(karte) if karte is not None else None

    # Auswertung 5: Bausteine des Pakets Wiederfinden, Lagegrundlage wie der
    # Lokalisierer (map->odom und /amcl_pose nach Empfang), aufgezeichnete Proben
    odom_rahmen = tf.eltern.get(BASIS)
    lp_aufz = aufgezeichnete_lagepruefung([(t - vl, text) for t, text in lp_roh])
    try:
        bs = bausteine()
        bs_fehlt = None
    except ImportError as fehler:
        bs, bs_fehlt = None, f'robot_navigation nicht geladen: {ohne_zahlen(str(fehler))}'
    lp = None
    lp_fehlt = ('abgeschaltet' if not lagepruefung else bs_fehlt if bs is None
                else 'Karte fehlt in der Aufzeichnung' if karte is None else None)
    if lp_fehlt is None:
        mo_reihe = [(e - vl, t, x, y, g) for t, x, y, g, e, kind in
                    zip(lok['t'], lok['x'], lok['y'], lok['g'], lok['e'], lok['kind'])
                    if kind == odom_rahmen]
        lp = _sicher(LagepruefungNachrechnung, bs, karte, tf, mo_reihe,
                     [(t - vl, ts, x, y, g) for t, ts, x, y, g in amcl_lagen],
                     odom_t, odometrie_weg(odom_t, odom_v), laser_in_basis)
        if lp is None:
            lp_fehlt = 'Fehler in der Auswertung'

    # Fahrten aus dem Baumlog (Wurzel „Raumfahrt“); dessen letzte Zeilen einer
    # Fahrt schreibt bt_navigator erst bei der nächsten Fahrt – das Ende der
    # letzten Fahrt fehlt dann. Ohne Baumlog aus der Bewegung (Odometrie).
    aktiv_t = odom_t[(np.abs(odom_v) >= DREHEN_V) | (np.abs(odom_w) >= DREHEN_W)]
    fahrten, quelle = fahrten_aus_baum(baum), 'Baumlog'
    if not baum:
        fahrten, quelle = fahrten_aus_bewegung(aktiv_t), 'Bewegung (ohne Baumlog)'
    ende_aufz = t_letzt - vl
    ereignisse = []           # (t, fahrt_index) aller Neuplanungen
    for i, f in enumerate(fahrten):
        ende = f['ende']
        if ende is None:      # Ende nicht aufgezeichnet: letzte Spur der Fahrt
            naechste = fahrten[i + 1]['start'] if i + 1 < len(fahrten) else ende_aufz
            spur = [ev[0] for ev in baum if f['start'] <= ev[0] < naechste]
            spur += [float(z) for z in aktiv_t if f['start'] <= z < naechste]
            ende = min(naechste, max(spur, default=f['start']) + 1.0)
            f['ausgang'] = 'Ende nicht aufgezeichnet (letzte Spur + 1 s)'
        teil = [ev for ev in baum if f['start'] <= ev[0] <= ende]
        geordnet = baum_ereignisse_ordnen(teil)
        f.update({'nr': i + 1, 'dauer_s': ende - f['start'], 'ende_s': ende,
                  'baum': geordnet['zaehler'], 'neuplanen': geordnet['neuplanen']})
        leer_t = set(geordnet['neuplanen_leer'])
        ereignisse.extend((t, i) for t in geordnet['neuplanen'] if t not in leer_t)
        f['neuplanen_leer'] = len(leer_t)
    ereignisse.sort()

    # Auswertung 6: Halte, Spur und Anlass (Laser kommt im zweiten Durchgang)
    try:
        fk_bs, fk_fehlt = freikommen_bausteine(), None
    except ImportError as fehler:
        fk_bs, fk_fehlt = None, f'robot_navigation nicht geladen: {ohne_zahlen(str(fehler))}'
    fk_halte = []
    if fk_bs is not None:
        fk_halte = _sicher(lambda: freikommen_teil_a(
            fk_bs, odom_t, odom_x, odom_y, odom_g, odom_v, odom_w,
            kette_s['/cmd_vel_nav_raw'], kette_s['/cmd_vel_nav'], fahrten,
            freikommen_halte(odom_t, odom_v, odom_w, fahrten)))
        if fk_halte is None:
            fk_halte, fk_fehlt = [], 'Fehler in der Auswertung'
    # Auswertung 6 Teil B: gebogene Spur je Halt (Laser im zweiten Durchgang)
    fwm, fkb_fehlt, rad_quelle = None, fk_fehlt, None
    if fkb_fehlt is None:
        try:
            fwm = freikommen_weg_baustein()
        except ImportError as fehler:
            fkb_fehlt = f'robot_navigation nicht geladen: {ohne_zahlen(str(fehler))}'
    if fkb_fehlt is None and not len(kette_s['/cmd_vel_nav'][0]):
        fkb_fehlt = 'Thema fehlt in der Aufzeichnung: /cmd_vel_nav (Ausgang des Fahrtors)'
    if fkb_fehlt is None and len(odom_t) < 2:
        fkb_fehlt = 'Thema fehlt in der Aufzeichnung: /odom'
    if fkb_fehlt is None:
        raeder = None
        if len(radodom['t']) >= 2:
            raeder, rad_quelle = raeder_aus_radodom(radodom['t'], radodom['w']), RAD_ODOM
        else:
            raeder = _sicher(raeder_aus_basis, basis_s)
            rad_quelle = f'Encoder in {BASIS_ZUSTAND}' if raeder is not None else None
        raeder_dth = drehung_je_intervall(odom_t, raeder) if raeder is not None else None
        voraus_basis = [(t - vl, x, y) for t, x, y, rahmen in voraus
                        if rahmen.lstrip('/') == BASIS]
        if _sicher(freikommen_teil_b, fwm, odom_t, odom_x, odom_y, odom_g, odom_v, odom_w,
                   kette_s['/cmd_vel_nav'], raeder_dth, fahrten, fk_halte,
                   voraus_basis) is None:
            fkb_fehlt = 'Fehler in der Auswertung'

    # Auswertung 6 Teil C: Zeitreihe und Anlass an jedem Ereignis, an dem der
    # Baum Freikommen fragen würde (braucht keinen Laser)
    fkc_fehlt = fk_fehlt
    if fkc_fehlt is None and not (len(kette_s['/cmd_vel_nav_raw'][0])
                                  or len(kette_s['/cmd_vel_nav'][0])):
        fkc_fehlt = ('Thema fehlt in der Aufzeichnung: /cmd_vel_nav_raw und /cmd_vel_nav '
                     '(Fahrbefehle des Reglers und des Fahrtors)')
    if fkc_fehlt is None and len(odom_t) < 2:
        fkc_fehlt = 'Thema fehlt in der Aufzeichnung: /odom'
    freikommen_c = None
    if fkc_fehlt is None:
        fkc = _sicher(lambda: freikommen_teil_c(
            fk_bs, odom_t, odom_e, odom_x, odom_y, odom_g, odom_v, odom_w,
            kette_s['/cmd_vel_nav_raw'], kette_s['/cmd_vel_nav'], fahrten,
            freikommen_c_ereignisse(log_s, baum, fahrten), fk_halte, log_s))
        freikommen_c = (freikommen_c_zusammenfassen(fk_bs, [], 'Fehler in der Auswertung')
                        if fkc is None else
                        _sicher(freikommen_c_zusammenfassen, fk_bs, fkc, None, bool(baum)))
        if freikommen_c is None:
            freikommen_c = freikommen_c_zusammenfassen(fk_bs, [], 'Fehler in der Auswertung')
    else:
        freikommen_c = freikommen_c_zusammenfassen(fk_bs, [], fkc_fehlt)

    # Auswertung 4: Pausen zwischen den Fahrten; am Ende jeder Pause ein Scan
    # im Stand für die Vollscan-Suche
    anfang = t_erst - vl
    grenzen = ([(anfang, fahrten[0]['start'], 'vor Fahrt 1')] if fahrten else [])
    for a, b in zip(fahrten, fahrten[1:]):
        grenzen.append((a['ende_s'], b['start'], f"nach Fahrt {a['nr']}"))
    if fahrten:
        grenzen.append((fahrten[-1]['ende_s'], ende_aufz,
                        f"nach Fahrt {fahrten[-1]['nr']} bis zum Ende"))
    grenzen = [g for g in grenzen if g[1] - g[0] >= PAUSE_AB_S]
    # Logfenster, halboffen, jede Zeile in genau einem Abschnitt: Eine Fahrt
    # reicht bis 0,5 s nach ihrem Ende, wenn danach eine berichtete Pause
    # folgt, sonst bis zum Start der nächsten Fahrt; die Pause von dort bis
    # zum nächsten Start.
    pause_nach = {a for a, _, _ in grenzen}
    for i, f in enumerate(fahrten):
        naechster = fahrten[i + 1]['start'] if i + 1 < len(fahrten) else math.inf
        f['log_bis'] = (min(f['ende_s'] + PAUSE_RAND_S[0], naechster)
                        if f['ende_s'] in pause_nach else naechster)
    # je Pause zwei Scans im Stand für die Suche, VOLLSCAN_ABSTAND_S auseinander
    such_ziel = []            # (Index der Pause, 0 früher | 1 später, gewünschte Zeit)
    for nr, (a, b, _) in enumerate(grenzen):
        spaet = b - PAUSE_RAND_S[1] - 0.3
        such_ziel.append((nr, 1, spaet))
        if spaet - VOLLSCAN_ABSTAND_S >= a + PAUSE_RAND_S[0]:
            such_ziel.append((nr, 0, spaet - VOLLSCAN_ABSTAND_S))
    such_t = np.array([t for _, _, t in such_ziel])
    such_scan = {}            # (Pause, 0 | 1) -> (Abstand in s, Zeit, Rahmen, Punkte im Laser)

    # zweiter Durchgang: Scans und Kostenkarten (nur, was gebraucht wird)
    ereignis_t = np.array([t for t, _ in ereignisse]) if ereignisse else np.zeros(0)
    bilder_vorher, bilder_nachher = {}, {}
    plan_bilder = {}          # erstes Kostenkartenbild bis 2 s nach jedem Weg
    plan_zeiten = [t for t, _ in plaene]
    scans_um = {i: [] for i in range(len(ereignisse))}
    pass_werte = []           # (t, zustand-Zeit, median, neu)
    versatz_scans = []        # (Zeit, Rahmen, Punkte lokal, Bezug) beim Drehen
    bezuege = []              # (Zeit, Rahmen, Punkte lokal) im Stand
    dreh_zaehler, dreh_schritt = 0, 1
    scan_info = None
    scan_alter = []
    scan_t = []
    n_scan = 0
    for thema, m, t in _leser(pfad, ('/scan_normiert', '/global_costmap/costmap')):
        zaehler[thema] = zaehler.get(thema, 0) + 1
        t_s = t - vl
        if thema == '/global_costmap/costmap':
            bild = None
            for k in np.flatnonzero(np.abs(kw_t - t_s) <= BILD_HOECHSTENS_S):
                # letztes Bild vor dem „kein Weg“ und erstes danach (das Bild kommt mit 1 Hz)
                schluessel = (int(k), 'vor' if t_s <= kw_t[k] else 'nach')
                if schluessel not in kw_bild or abs(kw_t[k] - t_s) < kw_bild[schluessel][0]:
                    bild = bild or Gitter.aus_nachricht(m)
                    kw_bild[schluessel] = (abs(float(kw_t[k]) - t_s), bild)
            for pi, tp in enumerate(plan_zeiten):
                if pi not in plan_bilder and tp <= t_s <= tp + 2.0:
                    bild = bild or Gitter.aus_nachricht(m)
                    plan_bilder[pi] = bild
            if len(ereignis_t) == 0:
                continue
            # letztes Bild vor jedem Ereignis, erstes danach
            j = int(np.searchsorted(ereignis_t, t_s))
            for k in range(j, len(ereignis_t)):
                if ereignis_t[k] - t_s > BILD_HOECHSTENS_S:
                    break
                bild = bild or Gitter.aus_nachricht(m)
                bilder_vorher[k] = bild
            for k in range(j - 1, -1, -1):
                if t_s - ereignis_t[k] > BILD_HOECHSTENS_S:
                    break
                if k not in bilder_nachher:
                    bild = bild or Gitter.aus_nachricht(m)
                    bilder_nachher[k] = bild
            continue
        n_scan += 1
        ts = zeit_s(m.header.stamp)
        scan_t.append(ts)
        scan_alter.append(t - ts)
        if scan_info is None:
            scan_info = {'strahlen': len(m.ranges), 'scan_time_s': m.scan_time,
                         'time_increment_s': m.time_increment, 'rahmen': m.header.frame_id}
        lokal = scan_lokal(m.angle_min, m.angle_increment, m.ranges, m.range_min, m.range_max)
        rahmen_scan = m.header.frame_id.lstrip('/')
        if rahmen_scan not in laser_in_basis:
            lb = tf.lage(BASIS, rahmen_scan, [ts])[0]
            if np.isfinite(lb).all():
                laser_in_basis[rahmen_scan] = lb
        if rahmen_scan in laser_in_basis:        # Auswertung 4: Stand an Hindernissen
            stand_roh.append((ts,) + kontur_abstand(in_karte(lokal, laser_in_basis[rahmen_scan])))
            if len(odom_t):                      # Auswertung 7 (d): eigene Punkte im Stand
                k_o = min(int(np.searchsorted(odom_t, ts)), len(odom_t) - 1)
                if abs(odom_v[k_o]) <= STEHEN_V and abs(odom_w[k_o]) <= STEHEN_W:
                    lb = laser_in_basis[rahmen_scan]
                    richt = (np.degrees(np.arctan2(lokal[:, 1], lokal[:, 0]) + lb[2]) % 360.0
                             if len(lokal) else np.zeros(0))
                    eigen_roh.append(eigene_punkte(in_karte(lokal, lb), richt))
            for h in fk_halte:                   # Auswertung 6: Laser je Halt
                if abs(ts - h['t']) <= FK_SCAN_UM_S:
                    _sicher(freikommen_scan, fk_bs, h, ts,
                            in_karte(lokal, laser_in_basis[rahmen_scan]),
                            laser_in_basis[rahmen_scan])
                    _sicher(annaeherung_scan, h, ts,       # Teil D (Weg B)
                            in_karte(lokal, laser_in_basis[rahmen_scan]))
                if h.get('b') is not None and h['t'] - FKB_SICHT_S <= ts <= h['t'] + FK_SCAN_UM_S:
                    freikommen_b_scan(h, ts, {
                        'ranges': np.asarray(m.ranges, dtype=np.float32),
                        'angle_min': m.angle_min, 'angle_increment': m.angle_increment,
                        'range_min': m.range_min, 'range_max': m.range_max},
                        laser_in_basis[rahmen_scan],
                        _lage_bei(odom_t, odom_x, odom_y, odom_g, ts))
        # Auswertungen 4 und 5, alle Reichweiten (vor der Abfrage auf nahe Punkte);
        # wie global_scan_localizer.scan_points
        voll = scan_lokal(m.angle_min, m.angle_increment, m.ranges, m.range_min, m.range_max,
                          bis_m=math.inf)
        if lp is not None and not _sicher(lp.scan, t - vl, ts, rahmen_scan, voll):
            lp, lp_fehlt = None, 'Fehler in der Auswertung'
        if abstand is None:
            continue
        lage = tf.lage(KARTE, rahmen_scan, [ts])[0]
        if not np.isfinite(lage).all():
            continue
        for k in np.flatnonzero(np.abs(such_t - ts) <= VOLLSCAN_SUCHFENSTER_S):
            schluessel = such_ziel[int(k)][:2]
            if schluessel not in such_scan or abs(such_t[k] - ts) < such_scan[schluessel][0]:
                such_scan[schluessel] = (abs(float(such_t[k]) - ts), ts, rahmen_scan, voll)
        quote = wandtreffer(in_karte(voll, lage), abstand)
        if quote is not None:
            treffer_roh.append((ts, quote))
        if len(lokal) == 0:
            continue
        pkt = in_karte(lokal, lage)
        if n_scan % 2 == 0:
            pass_werte.append((ts,) + passung(pkt, abstand)[:2])
        for k in range(int(np.searchsorted(ereignis_t, ts)), len(ereignis_t)):
            if ereignis_t[k] - ts > BESTAND_FENSTER_S:
                break
            scans_um[k].append(pkt)
        if len(odom_t):
            k = min(int(np.searchsorted(odom_t, ts)), len(odom_t) - 1)
            rahmen = m.header.frame_id.lstrip('/')
            if abs(odom_v[k]) < STEHEN_V and abs(odom_w[k]) < STEHEN_W:
                if not bezuege or ts - bezuege[-1][0] > 5.0:
                    bezuege.append((ts, rahmen, lokal))
            elif abs(odom_w[k]) >= VERSATZ_DREHEN_W and abs(odom_v[k]) < DREHEN_V:
                dreh_zaehler += 1
                if dreh_zaehler % dreh_schritt == 0:
                    bezug = len(bezuege) - 1 if bezuege and ts - bezuege[-1][0] <= 30.0 else None
                    versatz_scans.append((ts, rahmen, lokal[::2], bezug))
                    if len(versatz_scans) >= 600:      # Speicher begrenzen: jeden zweiten behalten
                        versatz_scans = versatz_scans[::2]
                        dreh_schritt *= 2

    # Auswertung je Fahrt
    zustaende = zustand_zu(odom_t, odom_v, odom_w, [p[0] for p in pass_werte])
    stand = stand_feld(stand_roh) if stand_roh else None
    treffer_roh.sort()
    tr_t = np.array([t for t, _ in treffer_roh])
    tr_q = np.array([q for _, q in treffer_roh])
    kein_weg = []             # (Zeit, Befund) je „kein Weg“ mit Kostenkartenbild
    for k, (t, ziel) in enumerate(kein_weg_roh):
        lage = tf.lage(KARTE, BASIS, [t])[0]
        bilder = [kw_bild[(k, wann)][1] for wann in ('vor', 'nach') if (k, wann) in kw_bild]
        if not bilder or abstand is None or not np.isfinite(lage).all():
            kein_weg.append((t, {'bild': 'kein Kostenkartenbild', 'navfn': bool(np.any(
                (navfn_t <= t + 0.05) & (navfn_t >= t - NAVFN_PAAR_S)))}))
            continue
        befund = _sicher(lambda: kein_weg_zusammen(
            [kein_weg_befund(b, abstand, lage, ziel) for b in bilder])) or {
                'bild': 'nicht berechnet (Fehler in der Auswertung)'}
        # Gegenprobe ohne Bild: NavFn schreibt „legal potential“ genau dann, wenn
        # es das Ziel erreicht hat und nur die Wegbildung scheiterte
        befund['navfn'] = bool(np.any((navfn_t <= t + 0.05) & (navfn_t >= t - NAVFN_PAAR_S)))
        kein_weg.append((t, befund))

    # Auswertung 5: Lageprüfung zu Ende rechnen; Regel „Bewegung ohne Befehl“ über
    # die ganze Aufzeichnung; Anlass = eine solche Bewegung zwischen den Fahrten
    lp_proben = None
    if lp is not None:
        lp_proben = _sicher(lp.fertig, ende_aufz)
        if lp_proben is None:
            lp_fehlt = 'Fehler in der Auswertung'
    cmd_nav = kette_s['/cmd_vel_nav']
    bewegungen = None
    if bs is None:
        bew_fehlt = bs_fehlt
    elif not len(cmd_nav[0]):
        bew_fehlt = 'Ausgang des Fahrtors (/cmd_vel_nav) nicht aufgezeichnet'
    elif len(odom_t) < 2:
        bew_fehlt = 'Odometrie fehlt'
    else:
        bewegungen = _sicher(ohne_befehl_regel, bs, odom_e, odom_x, odom_y, odom_g, odom_v,
                             odom_w, *cmd_nav)
        bew_fehlt = None if bewegungen is not None else 'Fehler in der Auswertung'

    def fahrt_um(t):
        return next((f for f in fahrten if f['start'] <= t <= f['ende_s']), None)
    anlass = (None if bewegungen is None else
              sorted(m['beginn'] for m in bewegungen if fahrt_um(m['beginn']) is None))
    # Sprünge von map->odom auf die Lage umrechnen: odom->base_link beim Empfang
    lok_ordnung = np.argsort(lok['t'])
    lok_basis = (tf.lage(odom_rahmen, BASIS, np.asarray(lok['e'], dtype=float)[lok_ordnung] - vl)
                 if odom_rahmen and len(lok['t']) else None)

    def bewegungen_in(start, ende):
        """Bewegungen ohne Befehl, die in [start, ende) beginnen, relativ zu start."""
        if bewegungen is None:
            return None
        return [{'beginn_s': m['beginn'] - start, 'dauer_s': m['ende'] - m['beginn'],
                 'drehung_grad': m['drehung_grad'], 'weg_m': m['weg_m'],
                 'ausloesungen': m['ausloesungen']}
                for m in bewegungen if start <= m['beginn'] < ende]

    for i, f in enumerate(fahrten):
        s, e = f['start'], f['ende_s']
        f['bewegung'] = bewegung(odom_t, odom_v, odom_w, s, e)
        # Auswertung 4: ein Fehler hier darf den übrigen Bericht nicht kosten
        f['stand'] = _sicher(stand_auswerten, stand, s, e)
        f['treffer'] = _sicher(treffer_auswerten, tr_t, tr_q, s, e) if len(tr_t) else None
        f['log'] = log_zaehlen(log_s, s, f['log_bis'])
        f['selbst'] = selbst_zaehlen(log_s, s, f['log_bis'])
        # Fortsetzung desselben Auftrags: Zeile zwischen der Fahrt davor und
        # dem Losfahren (1 s Spiel zwischen Log und Baumlog)
        davor = fahrten[i - 1]['ende_s'] - 1.0 if i else -math.inf
        nummern = [int(m[1]) for t, x in log_s if davor <= t <= s + 1.0
                   for m in [WEITER_VERSUCH.search(x)] if m]
        f['versuch'] = nummern[-1] if nummern else 1
        f['kein_weg'] = [b for t, b in kein_weg if s <= t < f['log_bis']]
        nps = f['neuplanen']
        f['neuplanen_abstaende'] = [b - a for a, b in zip(nps, nps[1:])]
        # Wege
        eigene = [(t, xy) for t, xy in plaene if s <= t <= e]
        winkel, spruenge = [], []
        vorig = None
        dreh_nach = 0.0
        naechste = [t for t, _ in eigene[1:]] + [e]
        for (t, xy), t_naechst in zip(eigene, naechste):
            lage = tf.lage(KARTE, BASIS, [t])[0]
            if not np.isfinite(lage).all():
                continue
            a = voraus_winkel(xy, lage)
            if a is not None:
                winkel.append(abs(a))
            if vorig is not None and a is not None:
                b = voraus_winkel(vorig, lage)
                if b is not None:
                    spruenge.append(abs(float(winkel_norm(a - b))))
            vorig = xy
            bw = bewegung(odom_t, odom_v, odom_w, t, min(t + 3.0, t_naechst, e))
            if bw and a is not None and abs(a) > DREH_SCHWELLE_RAD:
                dreh_nach += bw['drehung_grad']
        f['wege'] = {'anzahl': len(eigene),
                     'dreh_anlass': int(sum(1 for a in winkel if a > DREH_SCHWELLE_RAD)),
                     'sprung_median_grad': float(np.degrees(np.median(spruenge))) if spruenge else None,
                     'sprung_ueber': int(sum(1 for a in spruenge if a > DREH_SCHWELLE_RAD)),
                     'drehung_nach_weg_grad': dreh_nach if eigene else None}
        # Regler: Zielpunkt (RPP lookahead_point, im Rahmen von Amadeus)
        vor = [math.atan2(y, x) for t, x, y, rahmen in voraus
               if s <= t - vl <= e and rahmen.lstrip('/') == BASIS]
        takt = np.diff(sorted(t - vl for t, x, y, rahmen in voraus
                              if s <= t - vl <= e and rahmen.lstrip('/') == BASIS))
        f['regler_takt'] = ({'median_s': float(np.median(takt)), 'p95_s': float(np.percentile(takt, 95)),
                             'max_s': float(np.max(takt)), 'ueber_01_anteil': float(np.mean(takt > 0.1))}
                            if len(takt) >= 10 else None)
        f['regler'] = {'voraus_anzahl': len(vor),
                       'voraus_rechts': int(sum(1 for a in vor if a < -DREH_SCHWELLE_RAD)),
                       'voraus_links': int(sum(1 for a in vor if a > DREH_SCHWELLE_RAD)),
                       'voraus_hinten': int(sum(1 for a in vor if abs(a) > math.pi / 2))}
        # Ursachen
        L = lok_spruenge(*(np.asarray(lok[k])[lok_ordnung] for k in 'txyg'), fenster=(s, e),
                         basis=lok_basis)
        f['lokalisierung'] = {k: v for k, v in L.items() if k not in ('zeiten', 'lage_zeiten')}
        # zählt, was die Lage von Amadeus bewegte (umgerechnet), nicht map->odom selbst
        sprung_zeiten = L.get('lage_zeiten', L['zeiten'])
        u = {'klassen': {}, 'entlang': [], 'amadeus': [], 'karte': [], 'richtungen': {},
             'bild_vorher': 0, 'bild_nachher': 0, 'bild_keines': 0, 'nach_sprung': 0}
        for k, (t, fi) in enumerate(ereignisse):
            if fi != i:
                continue
            if any(0.0 <= t - z <= 2.0 for z in sprung_zeiten):
                u['nach_sprung'] += 1
            weg = [xy for tp, xy in plaene if tp <= t]
            lage = tf.lage(KARTE, BASIS, [t])[0]
            if not weg or abstand is None or not np.isfinite(lage).all():
                klasse = 'ohne Daten'
                befund = {}
            else:
                befund = None
                for name, bilder in (('bild_vorher', bilder_vorher), ('bild_nachher', bilder_nachher)):
                    if k in bilder:
                        b = ursache_ordnen(bilder[k], abstand, weg[-1], lage, scans_um.get(k, ()))
                        if b['klasse'] != 'im Bild frei':
                            befund = b
                            u[name] += 1
                            break
                        befund = befund or b
                if befund is None:
                    befund = {'klasse': 'kein Kostenkartenbild'}
                if befund['klasse'] in ('im Bild frei', 'kein Kostenkartenbild'):
                    u['bild_keines'] += 1
                klasse = befund['klasse']
            u['klassen'][klasse] = u['klassen'].get(klasse, 0) + 1
            if 'entlang_m' in befund:
                u['entlang'].append(befund['entlang_m'])
            if 'abstand_amadeus_m' in befund:
                u['amadeus'].append(befund['abstand_amadeus_m'])
                if math.isfinite(befund['abstand_karte_m']):
                    u['karte'].append(befund['abstand_karte_m'])
                u['richtungen'][befund['richtung']] = u['richtungen'].get(befund['richtung'], 0) + 1
        if f.get('neuplanen_leer'):
            u['klassen']['Weg leer (vorher kein Weg gefunden)'] = f['neuplanen_leer']
        f['ursachen'] = u if nps else None
        f['passung'] = passung_je_zustand(pass_werte, zustaende, s, e)
        eigene_i = [i for i, (t, _) in enumerate(plaene) if s <= t <= e]
        f['weg_form'] = (weg_form(plaene[eigene_i[0]][1], plan_bilder.get(eigene_i[0]))
                         if eigene_i else None)
        # Bahn und Ziel nur gegen die eigenen Wege der Fahrt (K-6k: ohne eigenen Weg
        # rechneten sie mit dem Weg der vorigen Fahrt)
        eigene_wege = [(t, xy, g) for (t, xy), g in zip(plaene, plan_gier) if s <= t <= e]
        if eigene_wege:
            f['bahn'] = bahn_diagnose(
                tf, eigene_wege, odom_t, odom_w,
                [(t - vl, x, y) for t, x, y, rahmen in voraus if rahmen.lstrip('/') == BASIS], s, e)
            if f['bahn']:
                f['bahn']['ohne_weg_s'] = float(eigene_wege[0][0] - s)
        else:
            f['bahn'] = {'kein_eigener_weg': True}
        f['kette'] = befehlskette(
            kette_s, basis_s, odom_t, odom_w, tf,
            [(t - vl, x, y) for t, x, y, rahmen in voraus if rahmen.lstrip('/') == BASIS], s, e,
            odom_empfang=odom_e, klemme=klemme)
        # Auswertung 5
        if lp_proben is not None:
            f['lagepruefung'] = _sicher(lagepruefung_abschnitt, lp_proben, s, e)
        if lp_aufz:
            f['lagepruefung_aufgezeichnet'] = _sicher(aufgezeichnet_abschnitt, lp_aufz, lp_proben,
                                                      s, e)
        f['ohne_befehl_regel'] = bewegungen_in(s, e)
        f['ohne_anlass'] = None if anlass is None else not any(a < s for a in anlass)

    passung_gesamt = passung_je_zustand(pass_werte, zustaende)

    # Zeitversatz beim Drehen über alle Fahrten
    versatz = None
    schritt = max(1, len(versatz_scans) // 300)
    drehscans = versatz_scans[::schritt]
    if abstand is not None and len(drehscans) >= 5:
        # gegen die Karte, mit der ganzen Kette wie die Kostenkarte (map->odom von AMCL)
        def gegen_karte(ts, rahmen, lokal):
            lage = tf.lage(KARTE, rahmen, [ts])[0]
            return passung(in_karte(lokal, lage), abstand)[0] if np.isfinite(lage).all() else None
        versatz = versatz_kurve(drehscans, gegen_karte)
    # gegen einen Scan im Stand, nur über die Odometrie (ohne AMCL): je Scan
    # die Gierkorrektur, die ihn auf den Stand-Scan legt, dann zerlegt in
    # Zeitversatz (wächst mit der Drehrate) und Drehskala der Odometrie
    # (wächst mit der Drehung seit dem Stand)
    drehfehler = drehfehler_odom(tf, [v for v in drehscans if v[3] is not None], bezuege,
                                 odom_t, odom_w)
    def ort(t):
        """(„in Fahrt N“ | „nach Fahrt N“ | „vor Fahrt 1“, Fahrt oder None) nach den
        Logfenstern der Auswertung 4 (eine Fahrt reicht bis 0,5 s nach ihrem Ende)."""
        for f in fahrten:
            if f['start'] <= t < f['log_bis']:
                return f"in Fahrt {f['nr']}", f
        vorher = [f['nr'] for f in fahrten if f['start'] <= t]
        return (f"nach Fahrt {vorher[-1]}" if vorher else 'vor Fahrt 1'), None

    # Warnungen; je Gruppe, wo sie auftrat (K-6k: die NOT-AUS ließen sich keiner
    # Fahrt zuordnen)
    gruppen, orte = {}, {}
    for t, stufe, knoten, text in rosout_s:
        schluessel = (stufe, knoten, ohne_zahlen(text))
        gruppen[schluessel] = gruppen.get(schluessel, 0) + 1
        orte.setdefault(schluessel, []).append(ort(t))
    stufen = {30: 'WARN', 40: 'ERROR', 50: 'FATAL'}

    def orte_text(liste):
        if len(liste) <= 3:
            namen = list(dict.fromkeys(name for name, _ in liste))
            zahl = {n: sum(1 for m, _ in liste if m == n) for n in namen}
            return ', '.join(n if zahl[n] == 1 else f"{n} {zahl[n]}×" for n in namen)
        drin = sum(1 for _, f in liste if f is not None)
        return f"in Fahrten {drin}, zwischen den Fahrten {len(liste) - drin}"
    warnungen = [{'anzahl': n, 'stufe': stufen.get(s, str(s)), 'knoten': k, 'text': x,
                  'in_fahrten': sum(1 for _, f in orte[(s, k, x)] if f is not None),
                  'wo': orte_text(orte[(s, k, x)])}
                 for (s, k, x), n in sorted(gruppen.items(), key=lambda kv: -kv[1])]
    notaus = []
    for t, _, knoten, text in rosout_s:
        if 'NOT-AUS' in text:
            name, f = ort(t)
            notaus.append({'nach_s': t - anfang, 'wo': name, 'knoten': knoten,
                           'nach_fahrtbeginn_s': None if f is None else t - f['start'],
                           'text': waechter_text(text)})
            if f is not None:
                f['notaus'] = f.get('notaus', 0) + 1
    for f in fahrten:
        f.setdefault('notaus', 0)
    amcl_f = [(xy, g) for t, xy, g in amcl
              if any(f['start'] <= t - vl <= f['ende_s'] for f in fahrten)]
    scan = None
    if scan_info:
        dt_scan = np.diff(np.sort(scan_t)) if len(scan_t) > 1 else np.array([math.nan])
        scan = {**scan_info, 'takt_hz': float(1.0 / np.median(dt_scan)) if len(scan_t) > 1 else None,
                'alter_median_s': float(np.median(scan_alter))}
    # Auswertung 4: zwischen den Fahrten (Bewegung ohne Befehl, Passung) und der Wächter
    cmd_t = np.asarray(kette_s['/cmd_vel'][0], dtype=float)
    cmd_an = ((np.abs(np.asarray(kette_s['/cmd_vel'][1], dtype=float)) > 1e-4)
              | (np.abs(np.asarray(kette_s['/cmd_vel'][2], dtype=float)) > 1e-4))
    log_von = {f['ende_s']: f['log_bis'] for f in fahrten}     # Pause beginnt, wo die Fahrt endet
    pausen = []
    such_speicher = {}
    for nr, (a, b, name) in enumerate(grenzen):
        # Ränder aussparen: Auslauf nach dem Ende der Fahrt, erste Befehle der nächsten
        a_in, b_in = a + PAUSE_RAND_S[0], b - PAUSE_RAND_S[1]
        suche = None
        if vollscan and karte is not None and (nr, 1) in such_scan:
            _, ts, rahmen, punkte = such_scan[(nr, 1)]
            lage = tf.lage(KARTE, BASIS, [ts])[0]
            if np.isfinite(lage).all() and rahmen in laser_in_basis:
                scans = ([such_scan[(nr, 0)][3]] if (nr, 0) in such_scan else []) + [punkte]
                suche = _sicher(vollscan_suche, karte, scans, laser_in_basis[rahmen], lage,
                                such_speicher) or {'fehlt': 'Fehler in der Auswertung'}
        elif not vollscan:
            suche = {'fehlt': 'abgeschaltet'}
        pausen.append({'name': name, 'dauer_s': b - a, 'vollscan': suche,
                       'bewegung': bewegung(odom_t, odom_v, odom_w, a_in, b_in),
                       # ohne aufgezeichnetes /cmd_vel (vor K-6i) keine Aussage über Befehle
                       'befehle': (int(np.sum(cmd_an & (cmd_t >= a_in) & (cmd_t <= b_in)))
                                   if len(cmd_t) else None),
                       'ohne_befehl': (bewegung_ohne_befehl(odom_t, odom_v, odom_w, cmd_t[cmd_an],
                                                            a_in, b_in) if len(cmd_t) else None),
                       'treffer': (_sicher(treffer_auswerten, tr_t, tr_q, a_in, b_in)
                                   if len(tr_t) else None),
                       # Logfenster ohne Ränder: vom Ende des Fensters der Fahrt davor
                       # (oder dem Anfang) bis zum Start der nächsten Fahrt
                       'log': log_zaehlen(log_s, log_von.get(a, -math.inf),
                                          math.inf if nr == len(grenzen) - 1 and b >= ende_aufz else b)})
        p = pausen[-1]
        o = p['ohne_befehl']
        if o and o.get('erst_t') is not None:
            # Zeitpunkt der Bewegung ohne Befehl (K-6k: fehlte), ohne absolute Zeiten
            o.update(ab_s=o['erst_t'] - anfang, bis_s=o['letzt_t'] - anfang,
                     ab_pause_s=o['erst_t'] - a)
        if o:
            o.pop('erst_t', None)
            o.pop('letzt_t', None)
        # Auswertung 5: Lageprüfung und Regel „Bewegung ohne Befehl“ in der ganzen Pause
        if lp_proben is not None:
            p['lagepruefung'] = _sicher(lagepruefung_abschnitt, lp_proben, a, b)
        if lp_aufz:
            p['lagepruefung_aufgezeichnet'] = _sicher(aufgezeichnet_abschnitt, lp_aufz, lp_proben,
                                                      a, b)
        p['ohne_befehl_regel'] = bewegungen_in(a, b)
        p['ohne_anlass'] = None if anlass is None else not any(x < b for x in anlass)

    # Auswertung 6: Ergebnis je Halt und Zusammenfassung (Teil B nach Teil A:
    # er braucht das Ziel der geraden Regel)
    freikommen = (freikommen_zusammenfassen([], fk_fehlt) if fk_fehlt else
                  _sicher(lambda: freikommen_zusammenfassen(
                      freikommen_entscheiden(fk_bs, fk_halte))))
    if fkb_fehlt is None and freikommen is not None:
        freikommen_b = _sicher(lambda: freikommen_b_zusammenfassen(
            freikommen_b_entscheiden(fk_bs, fwm, fk_halte)))
        if freikommen_b is None:
            freikommen_b = freikommen_b_zusammenfassen([], 'Fehler in der Auswertung')
        else:
            freikommen_b['raeder'] = rad_quelle
    else:
        freikommen_b = freikommen_b_zusammenfassen(
            [], fkb_fehlt or 'Fehler in der Auswertung (Teil A)')
    # Auswertung 6 Teil D (Weg B); ein Fehler kostet nur diesen Teil
    freikommen_d = (annaeherung_zusammenfassen([], fk_fehlt) if fk_fehlt else
                    _sicher(annaeherung_zusammenfassen, fk_halte))
    if freikommen_d is None:
        freikommen_d = annaeherung_zusammenfassen([], 'Fehler in der Auswertung')
    for h in fk_halte:                   # Lagen und Scans nie in die Ausgabe
        h.pop('b', None)
        h.pop('fd_scans', None)
    # Auswertung 5: Zusammenfassung
    wiederfinden = _sicher(wiederfinden_zusammenfassen, bs, lp_proben, lp_fehlt, lp_aufz,
                           bewegungen, bew_fehlt, fahrten, pausen, ort, fahrt_um, anfang)

    def wo(t):
        for f in fahrten:
            if f['start'] <= t <= f['ende_s']:
                return f"in Fahrt {f['nr']}"
        vorher = [f['nr'] for f in fahrten if f['ende_s'] < t]
        return f"nach Fahrt {vorher[-1]}" if vorher else 'vor Fahrt 1'
    waechter = [{'nach_s': t - anfang, 'wo': wo(t), 'text': waechter_text(text)}
                for t, _, knoten, text in rosout_s
                if knoten == WAECHTER and text.startswith('Lokalisierung')]
    # Auswertung 7: Kreisel, Räder, eigene Laserpunkte (P-G3, P-G7)
    auswertung7 = _sicher(auswertung_7, odom_t, odom_v, odom_w, odom_x, odom_y, odom_g,
                          kette_s, radodom, kreisel_roh, basis_s, fahrten, eigen_roh,
                          bool(zaehler.get('/scan_normiert')), bool(laser_in_basis)) or {
        'fehlt': 'Fehler in der Auswertung'}
    for f in fahrten:
        for k in ('start', 'ende', 'ende_s', 'log_bis'):
            f.pop(k, None)
    return {
        'werkzeug': WERKZEUG,
        'fehler_auswertung_4': [list(x) for x in FEHLER_AUSWERTUNG_4],
        'pausen': pausen, 'waechter': waechter, 'notaus': notaus,
        'selbst': selbst_zaehlen(log_s, -math.inf, math.inf),
        'wiederfinden': wiederfinden,
        'freikommen': freikommen,
        'freikommen_b': freikommen_b,
        'freikommen_c': freikommen_c,
        'freikommen_d': freikommen_d,
        'auswertung_7': auswertung7,
        'treffer_gesamt': (treffer_auswerten(tr_t, tr_q, -math.inf, math.inf)
                           if len(tr_t) else None),
        'drehgrenze': {'max_angular_accel': drehgrenze, 'klemme_rad': klemme,
                       'quelle': grenze_quelle},
        'aufzeichnung': {'name': pfad.name, 'dauer_s': max(0.0, t_letzt - t_erst),
                         'nachrichten': zaehler, 'versatz_baum_s': vb,
                         'versatz_lage_s': vl,
                         'stockungen': _sicher(stockungen, odom_t, odom_e, kette_s),
                         'tor_nachlauf': _sicher(tor_nachlauf, kette_s)},
        'fahrten': fahrten, 'fahrten_quelle': quelle, 'versatz': versatz,
        'drehfehler_odom': drehfehler, 'scan': scan,
        'passung_gesamt': passung_gesamt,
        'kante_fein': bool(abstand.fein) if abstand is not None else None,
        'amcl': ({'xy_cm': float(np.median([a for a, _ in amcl_f])) * 100,
                  'gier_grad': float(np.degrees(np.median([b for _, b in amcl_f])))}
                 if amcl_f else None),
        'warnungen': warnungen,
        'basis_json_fehler': basis_fehler,
    }


# --- Aufzeichnen ------------------------------------------------------------

def _ist_aufzeichner(pid: int) -> bool:
    """Läuft unter dieser PID wirklich dieser Aufzeichner (nicht eine neu vergebene PID)?"""
    try:
        zeile = Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0', b' ').decode(errors='replace')
    except OSError:
        return False
    return 'raumfahrt_messung' in zeile and 'aufzeichnen' in zeile and _lebt(pid)


def _lebt(pid: int) -> bool:
    """Läuft der Prozess noch? Ein Zombie (beendet, nicht abgeholt) gilt als beendet."""
    try:
        stat = Path(f'/proc/{pid}/stat').read_text()
    except OSError:
        return False
    return stat[stat.rfind(')') + 2:][:1] not in ('Z', 'X')


def warten_bis_stopp(stopp: dict, hoechstens_s: float, solange_pid=None, drehen=None,
                     zwischenstand=None, pid_pruefen_s: float = 0.5) -> str:
    """Dreht ``drehen()``, bis die Höchstdauer um ist, der Start endet oder
    ein Signal ``stopp['grund']`` setzt. Gibt den Grund zurück."""
    beginn = time.monotonic()
    zuletzt_pid = beginn
    while stopp['grund'] is None:
        drehen()
        jetzt = time.monotonic()
        if zwischenstand is not None:
            zwischenstand(jetzt - beginn)
        if jetzt - beginn >= hoechstens_s:
            stopp['grund'] = 'Höchstdauer erreicht'
        elif solange_pid is not None and jetzt - zuletzt_pid >= pid_pruefen_s:
            zuletzt_pid = jetzt
            if not _lebt(solange_pid):
                stopp['grund'] = f'Start (PID {solange_pid}) beendet'
    return stopp['grund']


def _qos(thema: str):
    from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
    verlaesslich, dauerhaft, tiefe = QOS[thema]
    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST, depth=tiefe,
        reliability=ReliabilityPolicy.RELIABLE if verlaesslich else ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.TRANSIENT_LOCAL if dauerhaft else DurabilityPolicy.VOLATILE)


def _sendezeit(angaben) -> int:
    """Zeit des Senders [ns]; Humble gibt ein dict, neuere Stände ein Objekt."""
    wert = (angaben.get('source_timestamp', 0) if isinstance(angaben, dict)
            else getattr(angaben, 'source_timestamp', 0))
    return wert if isinstance(wert, int) else 0


def aufzeichnen(ausgabe: Path, hoechstens_s: float, solange_pid=None) -> dict:
    """Eigener, nur lesender Aufzeichner (ein rclpy-Knoten, rosbag2_py als Schreiber).

    Kein ``ros2 bag record``: Dessen Knoten wäre für raumfahrt_pruefen.py
    unbekannt, und mit den Action-Themen wäre er ein fremder Kunde von
    /navigate_to_pose – beides hieße mit Antrieb NICHT BEREIT. Dieser Knoten
    heißt KNOTEN_NAME (in raumfahrt_pruefen.BEOBACHTER), abonniert nur
    THEMEN, sendet nichts (kein /rosout, keine Parameterdienste) und endet
    selbst. Keine Action-Themen; die Fahrbefehle (/cmd_vel*) nur mitlesend.
    """
    if ausgabe.exists():
        raise SystemExit(f'{ausgabe} gibt es schon – nichts überschreiben.')
    if solange_pid is not None and not _lebt(solange_pid):
        raise SystemExit(f'PID {solange_pid} läuft nicht – keine Aufzeichnung.')
    import rclpy
    import rosbag2_py
    from rclpy.node import Node
    from rosidl_runtime_py.utilities import get_message

    zusammenfassung = ausgabe.with_name(ausgabe.name + '-aufzeichnung.json')
    try:
        os.nice(max(0, AUFZEICHNER_NICE - os.nice(0)))
    except OSError:
        pass
    info = {'ausgabe': str(ausgabe), 'knoten': KNOTEN_NAME, 'themen': list(THEMEN),
            'beginn': time.time(), 'hoechstens_s': hoechstens_s, 'solange_pid': solange_pid,
            'pid': os.getpid()}
    zusammenfassung.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    stopp = {'grund': None}

    def anfrage(signum, _frame):
        stopp['grund'] = stopp['grund'] or f'Signal {signum} an die Aufzeichnung'

    try:
        from rclpy.signals import SignalHandlerOptions
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    except (ImportError, TypeError):
        rclpy.init()
    signal.signal(signal.SIGINT, anfrage)
    signal.signal(signal.SIGTERM, anfrage)
    halter = {'schreiber': rosbag2_py.SequentialWriter()}
    schreiber = halter['schreiber']
    optionen = rosbag2_py.StorageOptions(uri=str(ausgabe), storage_id='sqlite3')
    for name, wert in (('storage_preset_profile', 'resilient'),   # SQLite-WAL
                       ('max_cache_size', AUFZEICHNER_PUFFER_B)):
        try:
            setattr(optionen, name, wert)
        except (AttributeError, TypeError):
            pass
    schreiber.open(optionen, rosbag2_py.ConverterOptions(
        input_serialization_format='cdr', output_serialization_format='cdr'))
    for i, (thema, typ) in enumerate(TYPEN.items()):
        try:
            meta = rosbag2_py.TopicMetadata(id=i, name=thema, type=typ, serialization_format='cdr')
        except TypeError:
            meta = rosbag2_py.TopicMetadata(name=thema, type=typ, serialization_format='cdr')
        schreiber.create_topic(meta)
    from rclpy.parameter import Parameter
    # Jazzy bietet sonst den Dienst get_type_description an (Humble kennt ihn nicht)
    ohne_dienst = [Parameter('start_type_description_service', Parameter.Type.BOOL, False)]
    try:
        knoten = Node(KNOTEN_NAME, enable_rosout=False, start_parameter_services=False,
                      parameter_overrides=ohne_dienst)
    except TypeError:
        knoten = Node(KNOTEN_NAME, start_parameter_services=False)
    zaehler = {t: 0 for t in THEMEN}
    fehler = []

    abos = {thema: knoten.create_subscription(
        get_message(TYPEN[thema]), thema, lambda _daten: None, _qos(thema), raw=True)
        for thema in THEMEN}
    ab_ns = time.time_ns()

    def abholen():
        """Alle wartenden Nachrichten ablegen, dann kurz schlafen.

        Ohne Executor: Er baut für jede Nachricht seine Warteliste neu, das
        kostete den größten Teil der Rechenzeit. Zeit ist die des Senders
        (source_timestamp); so verschiebt ein später Aufzeichner nichts. Was
        vor dem Beginn gesendet wurde (/map, /tf_static), zählt ab Empfang.
        """
        for thema, abo in abos.items():
            for _ in range(QOS[thema][2]):
                with abo.handle:
                    empfangen = abo.handle.take_message(abo.msg_type, True)
                if empfangen is None:
                    break
                daten, angaben = empfangen
                gesendet = _sendezeit(angaben)
                try:
                    halter['schreiber'].write(
                        thema, daten, gesendet if gesendet >= ab_ns else time.time_ns())
                    zaehler[thema] += 1
                except Exception as f:  # noqa: BLE001 - als Befund festhalten
                    if len(fehler) < 5:
                        fehler.append(f'{thema}: {type(f).__name__}: {f}')
        time.sleep(ABHOLEN_S)

    print(f'Aufzeichnung gestartet: Knoten {KNOTEN_NAME}, PID {os.getpid()}, '
          f'{len(THEMEN)} Themen, höchstens {komma(hoechstens_s, 0)} s', flush=True)
    gemeldet = {'ja': False}

    def zwischenstand(sekunden):
        if not gemeldet['ja'] and sekunden >= 10.0:
            gemeldet['ja'] = True
            ohne = [t for t in THEMEN if knoten.count_publishers(t) == 0]
            print(f'Nach 10 s: {len(THEMEN) - len(ohne)} von {len(THEMEN)} Themen mit Sender'
                  + (f"; ohne Sender: {', '.join(ohne)}" if ohne else '')
                  + (f" (erst bei einer Fahrt: {', '.join(t for t in ohne if t in ERST_BEI_FAHRT)})"
                     if any(t in ERST_BEI_FAHRT for t in ohne) else '')
                  + (f" (nur mit wiederfinden ab beobachten: "
                     f"{', '.join(t for t in ohne if t in NUR_MIT_WIEDERFINDEN)})"
                     if any(t in NUR_MIT_WIEDERFINDEN for t in ohne) else ''), flush=True)

    try:
        info['grund'] = warten_bis_stopp(
            stopp, hoechstens_s, solange_pid,
            drehen=abholen,
            zwischenstand=zwischenstand)
    finally:
        knoten.destroy_node()
        # Humble kennt kein close(): Der Schreiber schließt (metadata.yaml), wenn
        # der letzte Verweis fällt
        schliessen = getattr(schreiber, 'close', None)
        schreiber = None
        if callable(schliessen):
            schliessen()
        schliessen = None
        halter.clear()
        import gc
        gc.collect()
        try:
            rclpy.shutdown()
        except Exception:  # noqa: BLE001
            pass
    info.update({'ende': time.time(), 'nachrichten': zaehler, 'fehler': fehler,
                 'metadata': (ausgabe / 'metadata.yaml').exists()})
    groesse = sum(p.stat().st_size for p in ausgabe.glob('*')) if ausgabe.exists() else 0
    info['groesse_mb'] = round(groesse / 1e6, 1)
    zusammenfassung.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    leer = [t for t in THEMEN if not zaehler[t]]
    print(f"Aufzeichnung beendet: {info['grund']}; metadata "
          f"{'da' if info['metadata'] else 'FEHLT'}, {komma(info['groesse_mb'], 1)} MB, "
          f"Nachrichten {sum(zaehler.values())}"
          + (f"; ohne Nachricht: {', '.join(leer)}" if leer else '')
          + (f"; Schreibfehler: {'; '.join(fehler)}" if fehler else ''), flush=True)
    return info


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    unter = p.add_subparsers(dest='befehl', required=True)
    a = unter.add_parser('aufzeichnen', help='nur lesender Aufzeichner mit fester Themenliste')
    a.add_argument('--ausgabe', required=True, type=Path)
    a.add_argument('--hoechstens', type=float, default=3600.0, help='Sekunden')
    a.add_argument('--solange-pid', type=int, default=None,
                   help='endet, sobald dieser Prozess (der Start der Raumfahrt) endet')
    b = unter.add_parser('auswerten', help='fertige Aufzeichnung auswerten (nur Zahlen)')
    b.add_argument('aufzeichnung', type=Path)
    b.add_argument('--json', type=Path, default=None)
    b.add_argument('--drehgrenze', type=float, default=None,
                   help='FollowPath.max_angular_accel der Fahrt (rad/s²); ohne Angabe aus '
                        'nav2_raumfahrt.yaml dieses Stands (K-6e bis K-6i: 2.0)')
    b.add_argument('--ohne-vollscan', action='store_true',
                   help='die globale Suche am Ende jeder Pause nicht nachrechnen')
    b.add_argument('--ohne-lagepruefung', action='store_true',
                   help='die laufende Lageprüfung (Auswertung 5) nicht nachrechnen')
    args = p.parse_args(argv)
    if args.befehl == 'aufzeichnen':
        info = aufzeichnen(args.ausgabe, args.hoechstens, args.solange_pid)
        return 0 if info['metadata'] else 1
    pfad = args.aufzeichnung
    zus = pfad.with_name(pfad.name + '-aufzeichnung.json')
    if zus.exists():
        info = json.loads(zus.read_text(encoding='utf-8'))
        if 'ende' not in info:
            if info.get('pid') and _ist_aufzeichner(info['pid']):
                print('Die Aufzeichnung läuft noch – erst nach ihrem Ende auswerten.')
                return 2
            print('Die Aufzeichnung endete nicht sauber (keine Endangabe).')
            if not (pfad / 'metadata.yaml').exists():
                return 2
    elif not (pfad / 'metadata.yaml').exists():
        print('Die Aufzeichnung ist nicht fertig (metadata.yaml fehlt).')
        return 2
    e = auswerten(pfad, args.drehgrenze, vollscan=not args.ohne_vollscan,
                  lagepruefung=not args.ohne_lagepruefung)
    print(bericht_text(e), end='')
    if args.json:
        args.json.write_text(json.dumps(e, ensure_ascii=False, indent=1, default=float),
                             encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())

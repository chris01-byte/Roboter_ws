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
"""
import json
import math
import threading
import time
from typing import List, Optional, Sequence, Tuple

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import ComputePathToPose
from nav_msgs.msg import OccupancyGrid, Path
from rclpy.action import ActionClient, ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String

from robot_navigation import tuerweg

Punkt = Tuple[float, float]

# Aktion, die der Baum ruft, und Aktion des echten Planers (Start benennt um)
AKTION = 'compute_path_to_pose'
PLANER_AKTION = 'planer/compute_path_to_pose'
KARTE_THEMA = 'map'
KOSTENKARTE_THEMA = 'global_costmap/costmap'
STAND_THEMA = 'tuerweg/stand_json'
SCHEMA = 'tuerweg.v1'
# Der Planer rechnet auf dem Jetson deutlich unter 1 s; länger heißt Störung.
PLANER_FRIST_S = 5.0
PLANER_DA_FRIST_S = 2.0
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


def gitter_aus_nachricht(nachricht, belegt_ab=tuerweg.KARTE_BELEGT_AB) -> tuerweg.Gitter:
    """nav_msgs/OccupancyGrid -> Gitter. Ein gedrehtes Raster gibt es in der
    Raumfahrt nicht (map_server und Kostenkarte senden achsparallel)."""
    i = nachricht.info
    return tuerweg.Gitter(nachricht.data, i.width, i.height, i.resolution,
                          i.origin.position.x, i.origin.position.y, belegt_ab=belegt_ab)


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
        teile.append(f"{breite} {'gerade' if 'vor' in e else e.get('bleibt', '?')}")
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


class TuerwegPlaner(Node):
    def __init__(self):
        super().__init__('tuerweg_planer')
        gruppe = ReentrantCallbackGroup()
        self._schloss = threading.Lock()
        self._karte: Optional[tuerweg.Gitter] = None
        self._karte_rahmen = ''
        self._kosten: Optional[tuerweg.Gitter] = None
        self._kosten_rahmen = ''
        self._kosten_zeit: Optional[float] = None
        self._zaehler = {'plaene': 0, 'mit_tuerweg': 0, 'planer_gescheitert': 0}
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
        self._melden(None)
        self.get_logger().info(f'Türweg bereit: Aktion {AKTION}, Planer unter {PLANER_AKTION}.')

    # --- Eingänge ----------------------------------------------------------
    def _karte_neu(self, nachricht):
        gitter = gitter_aus_nachricht(nachricht)
        with self._schloss:
            self._karte, self._karte_rahmen = gitter, nachricht.header.frame_id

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

    # --- Stand -------------------------------------------------------------
    def _melden(self, letzter):
        with self._schloss:
            stand = {'schema': SCHEMA, **self._zaehler, 'letzter': letzter}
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
        erst, gelungen = self._planen(anfrage.goal, start_vorgabe, anfrage.planner_id, auftrag)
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
        pfad, letzter = self._tuerweg(erst.path, anfrage, start_vorgabe, auftrag)
        if auftrag.is_cancel_requested:
            auftrag.canceled()
            return erst
        if pfad is not None:
            self._zaehlen('mit_tuerweg')
            erst.path = pfad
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
        punkte: List[Punkt] = []
        for art, von, nach in teile:
            if art == 'gerade':
                punkte += tuerweg.gerade(von, nach)[1:]
                continue
            z = anfrage.goal if nach is None else lage(nach, rahmen, stempel)
            s = start_vorgabe if von is None else lage(von, rahmen, stempel)
            teil, gelungen = self._planen(z, s, anfrage.planner_id, auftrag)
            if teil is None or not gelungen:
                self.get_logger().warn(f'Türweg: Weg des Planers ({GRUND_TEILPLAN}).')
                return None, {'ergebnis': 'planer', 'grund': GRUND_TEILPLAN,
                              'engstellen': befund}
            stueck = [(q.pose.position.x, q.pose.position.y) for q in teil.path.poses]
            punkte += stueck if not punkte else stueck[1:]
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

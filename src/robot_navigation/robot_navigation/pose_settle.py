"""ROS-freie Regel: den geglaubten Standort im Stand nachruecken.

Anlass (K-6v, Lauf 1): An einer Tuerschwelle rutschten die Raeder, der
geglaubte Standort lag danach bis 25 cm neben dem wahren. Die Lagepruefung
sah das (sie fand die bessere Lage im Fenster und nannte den Standort
bestaetigt), aber niemand rueckte ihn nach: AMCL rechnet nur bei Bewegung
neu, und die Fahrt fand keinen Weg mehr.

Die Regel nimmt die Lage, die ``pose_check.nearest_good_pose`` vorschlaegt,
nur im Stand, nur ohne laufende Fahrt und nur, wenn zwei Proben in Folge
dieselbe Stelle nennen. Der Schritt bleibt innerhalb der Toleranz, in der die
Lagepruefung den Standort ohnehin bestaetigt (0,30 m, 12 Grad). Gemessen am
Rechner (398 Faelle, acht erfundene Grundrisse und die Laborkarte): Fehler
vorher im Mittel 19 cm, danach 3,5 cm, nie um mehr als 2 cm schlechter.

Dieses Modul sendet nichts und bewegt nichts. Alle Groessen in Metern,
Radiant und Sekunden.
"""

import json
import math
from typing import Callable, Optional, Tuple

from robot_navigation.pose_check import Pose2D, normalize_angle


# Kleinere Abweichungen bleiben: Sie liegen im Raster der Suche, und jedes
# Nachruecken kostet einige Sekunden Freigabe (Stetigkeit von map->odom).
SETTLE_MINIMUM_M = 0.08
SETTLE_MINIMUM_YAW_RAD = math.radians(4.0)
# Zwei Proben nennen dieselbe Stelle (Raster des Fensters; gemessen 90 %
# innerhalb 0,06 m und 1 Grad).
SETTLE_AGREE_M = 0.06
SETTLE_AGREE_YAW_RAD = math.radians(2.0)
# Stillstand: Raeder und Kreisel melden zwischen den Proben keine Bewegung.
SETTLE_STANDING_M = 0.005
SETTLE_STANDING_YAW_RAD = math.radians(0.3)
# Danach erst wieder, wenn AMCL und Waechter den neuen Stand kennen
# (Fenster der Stetigkeit 3 s), und je Halt nur wenige Male.
SETTLE_PAUSE_S = 5.0
SETTLE_MAX_PER_STOP = 3
# Streuung der neuen Startlage fuer AMCL: doppelter mittlerer Restfehler der
# Messung (3,5 cm; 90 % unter 6,5 cm und 2,1 Grad).
SETTLE_POSITION_STDDEV_M = 0.07
SETTLE_YAW_STDDEV_RAD = math.radians(3.0)

# Zustaende des Missionsdienstes, in denen kein Fahrziel laeuft. Eine
# Erlaubnisliste: Unbekanntes, Fehlendes und Veraltetes sperrt.
RESTING_STATES = frozenset({'idle', 'success', 'failed', 'canceled'})
# Eine laufende Raumfahrt, die gerade steht und wartet
# (mission_manager.weiterfahrt.PHASE_WARTET; ein Test haelt beide gleich):
# Nav2 hat kein Ziel, das Fahrtor ist zu.
WAITING_PHASE = 'wartet'


def mission_at_rest(data: str) -> bool:
    """Faehrt laut Statusmeldung des Missionsdienstes sicher nichts?"""
    try:
        status = json.loads(data)
    except (TypeError, ValueError):
        return False
    if not isinstance(status, dict) or status.get('cancel_pending') is not False:
        return False
    state = status.get('state')
    if not isinstance(state, str):
        return False
    return state in RESTING_STATES or (
        state == 'running' and status.get('phase') == WAITING_PHASE)


def _apart(a: Pose2D, b: Pose2D) -> Tuple[float, float]:
    return (
        math.hypot(a[0] - b[0], a[1] - b[1]), abs(normalize_angle(a[2] - b[2])))


class PoseSettle:
    """Zwei gleiche Vorschlaege im Stand, dann ein Nachruecken."""

    def __init__(self):
        self.moves = 0             # seit dem Start des Knotens
        self.reset()

    def reset(self) -> None:
        """Neuer Suchauftrag: Zaehler und Vorschlag von vorn."""
        self._stand: Optional[Pose2D] = None    # Odometrie dieses Halts
        self._at_stand = 0
        self._moved_at: Optional[float] = None
        self._first: Optional[Tuple[Pose2D, Pose2D]] = None

    def step(self, *, now: float, allowed: bool, odom_to_base: Pose2D,
             believed: Pose2D, offset_m: float, offset_yaw_rad: float,
             propose: Callable[[], Pose2D]) -> Optional[Pose2D]:
        """Je Probe der Lagepruefung; die neue Lage oder None.

        ``allowed``: im Fenster bestaetigt, nicht an dessen Rand, und nichts
        faehrt. ``offset_*``: Versatz der besten Lage im Fenster.
        ``propose`` rechnet den Vorschlag und wird nur gerufen, wenn er
        gebraucht wird.
        """
        if self._stand is None or not self._same_place(
                self._stand, odom_to_base):
            self._stand = odom_to_base
            self._at_stand = 0
            self._first = None
            return None
        waiting = (
            self._moved_at is not None
            and not now - self._moved_at >= SETTLE_PAUSE_S)
        if (
                allowed is not True or waiting
                or self._at_stand >= SETTLE_MAX_PER_STOP
                or not self._worth_it(offset_m, offset_yaw_rad)):
            self._first = None
            return None
        target = propose()
        if not self._worth_it(*_apart(target, believed)):
            self._first = None
            return None
        first, self._first = self._first, (target, believed)
        if first is None or not self._same_place(first[1], believed):
            return None
        distance, turn = _apart(first[0], target)
        if distance > SETTLE_AGREE_M or turn > SETTLE_AGREE_YAW_RAD:
            return None
        self._first = None
        self._moved_at = now
        self._at_stand += 1
        self.moves += 1
        return target

    @staticmethod
    def _worth_it(distance: float, turn: float) -> bool:
        return distance >= SETTLE_MINIMUM_M or turn >= SETTLE_MINIMUM_YAW_RAD

    @staticmethod
    def _same_place(a: Pose2D, b: Pose2D) -> bool:
        distance, turn = _apart(a, b)
        return distance <= SETTLE_STANDING_M and turn <= SETTLE_STANDING_YAW_RAD

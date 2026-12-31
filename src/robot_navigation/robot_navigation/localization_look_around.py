#!/usr/bin/env python3
"""Umsehen-Knoten: im Fenster des Waechters auf der Stelle drehen.

Paket Wiederfinden, Stufe umsehen (Entwurf Wiederfinden 2.8, 3.3; Commit
28). Nach einem erschoepften Suchauftrag oeffnet der localization_guard ein
Umsehen-Fenster (Nummer auf /localization/look_around_window, 0 = keins).
Dieser Knoten dreht darin einen Schritt von 90 Grad auf der Stelle, damit die
naechste Suche eine andere Blickrichtung bekommt, und meldet das Ergebnis
(turned, declined, aborted) auf /localization/look_around_json. Er sendet
nur dort und auf /cmd_vel_localization_raw (Sucheingang des Fahrtors); das
Fahrtor laesst dort nur reines Drehen mit eigenen Grenzen durch
(allow_look_around_unseen_rear, Commit 26).

Den Abschnitt direkt hinter Amadeus zeigt der Laser nie (Mastschatten,
Entwurf 2.6). Ohne ``rear_unseen_confirmed`` (Vorgabe false) legt der Knoten
deshalb KEINEN Sender fuer Fahrbefehle an und lehnt jedes Fenster ab
(„Bereich hinter Amadeus nicht einsehbar“). Der Projektinhaber hat dem
Drehen trotzdem zugestimmt (KONZEPT 10.18, „Ja das darf er“); gesetzt wird
die Bestaetigung nur ueber das Startargument wiederfinden_heck_bestaetigt.

Ablauf je Fenster (LookAroundStep, ROS-frei, unten):

1. Vorpruefung: Bestaetigung, kein NOT-AUS in diesem Verlust, NOT-AUS frei
   und frisch, /localization/ready frisch und false, Fenster frisch, Scan
   plausibel und frisch, Odometrie frisch, Drehbereich frei
   (turn_area.turn_area_free: Ring und gepolsterte Kontur je hoechstens 3
   Punkte; ein Gegenstand im Polster neben der Kontur sperrt auch). Sonst
   ``declined`` mit Grund, ohne jeden Fahrbefehl.
2. Warten auf Stillstand (settle_time_s laut /odom, Totband wie im Fahrtor),
   damit die Pause des Fahrtors erfuellt ist.
3. Drehen mit angular_speed in positiver Richtung, 20 Hz, ohne Null
   zwischen zwei Drehbefehlen. Je Scan Ringpruefung, je Odometrie Gier und
   Weg aufsummieren.
4. Ziel: step_angle_deg minus 3 Grad Nachlauf. Dann 0,5 s Nullbefehle,
   danach Schweigen; nach Stillstand ``turned`` mit gedrehtem Winkel.
5. Abbruch (``aborted``, immer zuerst Nullbefehl): NOT-AUS (merkt sich den
   Verlust: estop_latched, bis zur naechsten Freigabe), Freigabe der Lage
   (sofort Null), Fenster geschlossen oder aelter als 0,5 s, Scan oder
   Odometrie alt, Drehbereich nicht frei, Weg ueber max_drift_m, Drehrate
   im Mittel ueber stall_time_s unter stall_ratio mal Befehl nach
   stall_startup_s Anlauf („Drehen blockiert“), step_timeout_s.

Jede Fenster-Nummer wird hoechstens einmal bearbeitet (nur aufsteigend; ein
Waechter-Neustart beginnt bei 1 und bleibt unbearbeitet). Im Leerlauf sendet
der Knoten keine Fahrbefehle. Grenzen an drei Stellen unabhaengig: Fahrtor
(zaehlt selbst), Waechter (Schritte je Verlust), dieser Knoten.

Kurze Schritte vorwaerts (``forward_step``, Vorgabe false, KONZEPT 10.42):
Der Projektinhaber will, dass Amadeus einen verlorenen Standort „durch kurze
Fahrtwege“ selbst ermittelt. Drehen bringt am meisten (gemessen: von 41 auf
79 % der Orte mit einer Vierteldrehung), geht aber nur mit 0,50 m Platz
ringsum. Darum waehlt der Knoten je Fenster nach dem juengsten Scan:

- zuerst zwei Vierteldrehungen, wo Platz ist;
- sonst, und danach zuerst, gerade vorwaerts: 0,15 bis 0,30 m mit 0,05 m/s
  (bestaetigte Grenze fuer Bewegung in ungesehenem Raum), so weit, dass vor
  der gepolsterten Kontur 0,20 m frei bleiben; nie rueckwaerts, dort sieht
  der Laser nichts;
- die dritte Drehung bleibt fuer den Fall, dass vorn kein Platz ist.

Hoechstens drei Drehungen und drei Schritte; neue gibt es erst, wenn die Lage
danach 30 s am Stueck freigegeben war. Das Fahrtor zaehlt unabhaengig mit
(allow_look_around_step, LOOK_AROUND_REFILL_S). Ein Schritt vorwaerts endet
ausserdem, wenn vorn weniger als 0,15 m frei sind, Amadeus schief faehrt
oder die Raeder nicht folgen. Meldet das Fahrtor einen Halt der Radsensoren
oder die Sperre nach einem Halt durch einen Menschen (``drive_status_topic``,
umsehen_gesperrt), lehnt der Knoten ab, statt gegen das geschlossene Tor zu
senden.
"""

import json
import math
import time
from collections import deque

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import ParameterDescriptor
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy,
    qos_profile_sensor_data,
)
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String, UInt32
from tf2_ros import Buffer, TransformException, TransformListener

from robot_navigation import turn_area
from robot_navigation.cmd_vel_mission_gate import (
    LOOK_AROUND_BLIND_SPEED_MPS,
    LOOK_AROUND_REAR_CORNER_M,
    LOOK_AROUND_REFILL_S,
    ROOM_SCAN_MIN_VALID_POINTS,
    room_scan_plausible,
)
from robot_navigation.relocalization_policy import (
    LOOK_AROUND_RESULTS,
    STANDSTILL_ANGULAR_RADPS,
    STANDSTILL_LINEAR_MPS,
    UNBIDDEN_QUIET_S,
)

NODE_NAME = 'localization_look_around'
# Fest, kein Parameter: Der Knoten sendet nur auf den Sucheingang des
# Fahrtors (nie hinter das Tor). Eine Umbenennung setzt keine Startdatei.
COMMAND_TOPIC = '/cmd_vel_localization_raw'
STATUS_SCHEMA = 1                      # wie decode_look_around_status im Waechter
COMMAND_RATE_HZ = 20.0                 # wie publish_rate_hz des Fahrtors
STATUS_RATE_HZ = 5.0                   # wie der Status des Waechters

# Vorgaben der Parameter (Entwurf 2.8, je hergeleitet)
# Grenze des Fahrtors (look_around_max_angular); Heckecke 4,2 cm/s, unter
# den bestaetigten 5 cm/s fuer blinde Bewegung.
ANGULAR_SPEED = 0.15
# Mehr als der Mastschatten (68 Grad) plus Fensterwinkel; nach drei Schritten
# war jede Richtung einmal vorn.
STEP_ANGLE_DEG = 90.0
# Unter den 20 s des Fahrtors je Fenster.
STEP_TIMEOUT_S = 18.0
# Gemessene Drehrate unter der Haelfte des Befehls, gemittelt ueber 1,5 s,
# nach 1,0 s Anlauf (Rampe des Glaetters 0,5 s, Raeder folgen mit 0,15 s):
# blockiert. Am Anfang einer Drehung also fruehestens nach 2,5 s.
STALL_RATIO = 0.5
STALL_TIME_S = 1.5
STALL_STARTUP_S = 1.0
# Unter den 0,05 m des Fahrtors (aufsummierter Weg wie dort).
MAX_DRIFT_M = 0.04
# Wie standstill_time_s und die Pause des Fahrtors (1,0 s Stillstand).
SETTLE_TIME_S = 1.0

# Feste Groessen des Ablaufs (Entwurf 3.3)
# Der Befehl endet 3 Grad vor dem Ziel (Nachlauf aus 0,15 rad/s mit der
# Bremsrampe des Glaetters gerechnet 2,8 Grad).
STOP_LEAD_DEG = 3.0
# Nach dem Ziel oder einem Abbruch 0,5 s Nullbefehle, dann Schweigen.
STOP_ZERO_S = 0.5
# Schritte vorwaerts (forward_step, Kopf). Das Tempo ist die bestaetigte
# Grenze fuer Bewegung in ungesehenem Raum: Dinge niedriger als die
# Laserebene (etwa 0,75 m) sieht Amadeus auch vorn nicht.
FORWARD_SPEED_MPS = LOOK_AROUND_BLIND_SPEED_MPS
STEP_LENGTH_M = 0.30
# Kuerzer bringt keine neue Ansicht (multi_view_match: ab 0,10 m).
STEP_LENGTH_MIN_M = 0.15
# So viel bleibt nach dem Schritt vor der gepolsterten Kontur frei: ueber dem
# Halt waehrend der Fahrt (turn_area.LANE_STOP_M) und dem Haltebereich des
# Kollisionsmonitors (0,10 m davor).
STEP_RESERVE_M = 0.20
# Nachlauf aus 0,05 m/s: Bremsrampe und Laufzeit, hoechstens 1 cm.
STEP_LEAD_M = 0.01
# Schiefer faehrt nur, wer auf einer Seite haengt (ein stehendes Rad dreht
# ihn mit 8 Grad/s).
FORWARD_MAX_YAW_DEG = 6.0
# Schieben waehrend der eigenen Bewegung: Der Waechter zaehlt Bewegung erst
# UNBIDDEN_QUIET_S nach dem letzten Befehl als „ohne Fahrbefehl“. Bis dahin
# vergleicht dieser Knoten mit seinem Befehl. Die Grenzen liegen ueber dem
# Nachlauf (2,8 Grad, 1 cm) und ueber dem, was ein haengendes Rad bis zum
# Abbruch anrichtet; Haengen oder Blockieren allein ist kein Schieben.
PUSH_ANGLE_DEG = 10.0
PUSH_DISTANCE_M = 0.04
PUSH_WATCH_S = UNBIDDEN_QUIET_S + 0.5
MAX_TURNS = 3
MAX_FORWARD_STEPS = 3
# So viele Drehungen kommen vor dem ersten Schritt vorwaerts, wo beides geht.
TURNS_FIRST = 2
# Sensorstand des Fahrtors (/fusion/hwt601/status_json), etwa 5 Hz; Frist wie
# mission_manager.weiterfahrt.
DRIVE_STATUS_TIMEOUT_S = 1.5
DRIVE_STATUS_MAX_BYTES = 256 * 1024
# Fenster-Nummer kommt mit 5 Hz; aelter als 0,5 s heisst: weg.
WINDOW_TIMEOUT_S = 0.5
# Fristen wie im Fahrtor: localization_timeout_s, estop_timeout_s,
# explore_sensor_timeout_s (plausibler Scan), localization_search_odom_timeout_s.
READY_TIMEOUT_S = 1.0
ESTOP_TIMEOUT_S = 1.0
SCAN_TIMEOUT_S = 0.8
ODOM_TIMEOUT_S = 0.5

# Gruende (an den Waechter; in „braucht Hilfe“ in der App sichtbar)
REASON_REAR_UNSEEN = 'Bereich hinter Amadeus nicht einsehbar'
REASON_RING = 'Drehbereich nicht frei'
REASON_STALL = 'Drehen blockiert'
REASON_DRIFT = 'Amadeus verschiebt sich beim Drehen'
REASON_ESTOP = 'NOT-AUS gedrückt'
REASON_ESTOP_STALE = 'NOT-AUS-Meldung fehlt oder veraltet'
REASON_ESTOP_LATCHED = 'nach NOT-AUS keine eigene Bewegung bis zum nächsten Auftrag'
REASON_READY = 'Standort freigegeben'
REASON_READY_STALE = 'Standortmeldung fehlt oder veraltet'
REASON_WINDOW_CLOSED = 'Fenster vom Wächter geschlossen'
REASON_WINDOW_STALE = 'Fenster-Nummer veraltet'
REASON_SCAN_STALE = 'Laserscan fehlt oder veraltet'
REASON_ODOM_STALE = 'Odometrie fehlt oder veraltet'
REASON_ODOM_INVALID = 'Odometrie nicht endlich'
REASON_NOT_STILL = 'Amadeus steht nicht still'
REASON_TIMEOUT = 'Zeit für den Schritt abgelaufen'
REASON_NO_ROOM = 'weder zum Drehen noch nach vorn genug Platz'
REASON_USED_UP = 'kurze Bewegungen aufgebraucht'
REASON_LANE = 'Weg nach vorn nicht mehr frei'
REASON_FORWARD_STALL = 'Räder folgen beim Vorwärtsfahren nicht'
REASON_SKEW = 'Amadeus fährt schief, hängt vielleicht an etwas'
REASON_PUSHED = 'Amadeus wurde von Hand bewegt'
REASON_DRIVE = 'Radsensoren noch nicht bereit'
REASON_DRIVE_STALE = 'Meldung der Sensorprüfung fehlt'
REASON_DRIVE_SILENT = (
    'nach einer Unterbrechung der Motoren keine eigene Bewegung bis zum '
    'nächsten Auftrag')
REASON_DRIVE_CANCELED = (
    'nach „Fahrt abbrechen“ keine eigene Bewegung bis zum nächsten Auftrag')
# Warum das Fahrtor das Umsehen sperrt (umsehen_gesperrt_grund)
DRIVE_LOCK_REASONS = {
    'notaus': REASON_ESTOP_LATCHED,
    'abbruch': REASON_DRIVE_CANCELED,
    'motoren_stumm': REASON_DRIVE_SILENT,
}
SCAN_IMPLAUSIBLE = 'Laserscan nicht plausibel'
LASER_POSE_UNKNOWN = 'Lage des Lasers unbekannt'
RING_UNCOUNTABLE = 'Drehbereich nicht prüfbar'

STATES = ('idle', 'waiting', 'turning', 'driving', 'stopping', 'settling')
_ACTIVE = ('waiting', 'turning', 'driving', 'stopping', 'settling')
_MOVING = ('turning', 'driving')

START_LOG_UNCONFIRMED = (
    'Umsehen-Knoten ohne Bestätigung des Hecks: kein Sender für Fahrbefehle, '
    'jedes Umsehen-Fenster wird abgelehnt (Bereich hinter Amadeus nicht '
    'einsehbar).')
START_LOG_CONFIRMED = (
    'UMSEHEN mit Bestätigung des Hecks (rear_unseen_confirmed, KONZEPT 10.18): '
    'Amadeus dreht im Fenster des Wächters von selbst auf der Stelle. Den '
    'Bereich direkt hinter ihm sieht der Laser nicht; nach dem Absetzen nicht '
    'direkt hinter ihm stehen bleiben.')
START_LOG_FORWARD = (
    'Mit kurzen Schritten vorwärts (forward_step, KONZEPT 10.42): Amadeus '
    'fährt dabei auch direkt nach dem Start und ohne Auftrag von selbst '
    f'höchstens {MAX_FORWARD_STEPS} × {STEP_LENGTH_M:.2f} m vor. Dinge '
    'niedriger als der Laser sieht er nicht.')


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{label} muss eine Zahl sein')
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f'{label} muss endlich sein')
    return value


def _positive(value, label):
    value = _number(value, label)
    if value <= 0.0:
        raise ValueError(f'{label} muss > 0 sein')
    return value


def _fresh(stamp, now, timeout_s):
    return stamp is not None and 0.0 <= now - stamp <= timeout_s


def _wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def drive_status(data):
    """(bereit, Grund der Sperre oder '') aus dem Sensorstand des Fahrtors.

    Gesperrt ist das Umsehen, nachdem ein Mensch angehalten hat (NOT-AUS,
    Abbruch, Motoren stumm). None bei jedem Formfehler: Der letzte gueltige
    Stand altert dann aus.
    """
    if not isinstance(data, str) or len(data) > DRIVE_STATUS_MAX_BYTES:
        return None
    try:
        payload = json.loads(data)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(payload, dict) or not isinstance(
            payload.get('hwt_motion_ready'), bool):
        return None
    grund = ''
    if payload.get('umsehen_gesperrt') is True:
        grund = DRIVE_LOCK_REASONS.get(
            str(payload.get('umsehen_gesperrt_grund')), REASON_DRIVE_SILENT)
    return payload['hwt_motion_ready'], grund


class OwnMotionWatch:
    """Bewegt sich Amadeus anders, als sein eigener Schritt es erklaert?

    Von ``begin`` bis PUSH_WATCH_S nach ``stop`` (letzter Befehl) vergleicht
    ``odom`` Weg und Drehung mit dem Befehl: Weiter als befohlen oder zurueck
    kommt er nur von fremder Hand, quer dazu nur bis zur Abbruchgrenze des
    Schritts.
    """

    def __init__(self, max_drift_m):
        self._across_m = max_drift_m + PUSH_DISTANCE_M
        self._across_rad = math.radians(FORWARD_MAX_YAW_DEG + PUSH_ANGLE_DEG)
        self._started = None

    def begin(self, now, kind, speed, pose):
        self._forward = kind == 'forward'
        self._margin = (
            PUSH_DISTANCE_M if self._forward else math.radians(PUSH_ANGLE_DEG))
        self._speed = speed
        self._origin = self._previous = pose
        self._turned = self._path = self._best = 0.0
        self._started = now
        self._stopped = None

    def stop(self, now):
        if self._started is not None and self._stopped is None:
            self._stopped = now

    def odom(self, now, pose):
        """True einmal je Schritt, sobald ihn jemand bewegt hat."""
        if self._started is None:
            return False
        if self._stopped is not None and now - self._stopped > PUSH_WATCH_S:
            self._started = None
            return False
        x, y, yaw = self._previous
        self._previous = pose
        self._turned += _wrap(pose[2] - yaw)
        self._path += math.hypot(pose[0] - x, pose[1] - y)
        if self._forward:
            x, y, yaw = self._origin
            progress = (math.cos(yaw) * (pose[0] - x)
                        + math.sin(yaw) * (pose[1] - y))
            pushed = abs(self._turned) > self._across_rad
        else:
            progress = self._turned
            pushed = self._path > self._across_m
        self._best = max(self._best, progress)
        until = now if self._stopped is None else self._stopped
        if (
                pushed or progress < self._best - self._margin
                or progress > self._speed * (until - self._started)
                + self._margin):
            self._started = None
            return True
        return False


class LookAroundStep:
    """ROS-freier Ablauf eines Umsehen-Schritts je Fenster (Entwurf 3.3).

    Eingaben mit Zeit (monoton, s): ``window``, ``ready``, ``estop``,
    ``scan`` (Punkte im Drehbereich oder None mit Grund), ``odom``. Jede
    Eingabe gibt True zurueck, wenn sofort ein Nullbefehl noetig ist
    (Abbruch waehrend des Drehens, Ziel erreicht). ``tick`` liefert je Takt
    den Drehbefehl [rad/s], 0.0 fuer einen Nullbefehl oder None (nichts
    senden). ``status`` liefert den Status fuer den Waechter.

    Mit ``forward`` auch kurze Schritte vorwaerts: ``kind`` sagt, ob der
    Befehl ein Tempo [m/s] (``forward``) oder eine Drehrate (``turn``) ist.
    Mit ``watch_drive`` zaehlt zusaetzlich ``drive`` (Sensorstand des Tors).
    """

    def __init__(self, *, confirmed, angular_speed=ANGULAR_SPEED,
                 step_angle_deg=STEP_ANGLE_DEG, step_timeout_s=STEP_TIMEOUT_S,
                 stall_ratio=STALL_RATIO, stall_time_s=STALL_TIME_S,
                 stall_startup_s=STALL_STARTUP_S, max_drift_m=MAX_DRIFT_M,
                 settle_time_s=SETTLE_TIME_S,
                 ring_max_points=turn_area.RING_MAX_POINTS,
                 own_max_points=turn_area.OWN_MAX_POINTS,
                 forward=False, watch_drive=False):
        if not isinstance(confirmed, bool):
            raise ValueError('rear_unseen_confirmed muss true oder false sein')
        if not isinstance(forward, bool) or not isinstance(watch_drive, bool):
            raise ValueError('forward_step muss true oder false sein')
        if forward and not confirmed:
            raise ValueError('forward_step verlangt rear_unseen_confirmed')
        self.confirmed = confirmed
        self.forward = forward
        self.watch_drive = watch_drive
        self.angular_speed = _positive(angular_speed, 'angular_speed')
        # Wie die Startpruefung des Fahrtors: Die Heckecke laeuft beim Drehen
        # in nie gesehenen Raum, hoechstens mit der bestaetigten Grenze fuer
        # blinde Bewegung.
        if (self.angular_speed * LOOK_AROUND_REAR_CORNER_M
                > LOOK_AROUND_BLIND_SPEED_MPS + 1e-12):
            raise ValueError(
                'angular_speed zu gross: die Heckecke liefe schneller als '
                f'{LOOK_AROUND_BLIND_SPEED_MPS:.2f} m/s in nie gesehenen Raum')
        step_angle_deg = _positive(step_angle_deg, 'step_angle_deg')
        if not STOP_LEAD_DEG < step_angle_deg <= 360.0:
            raise ValueError(
                f'step_angle_deg muss groesser als {STOP_LEAD_DEG:.0f} und '
                'hoechstens 360 sein')
        self.step_angle = math.radians(step_angle_deg)
        self.target = math.radians(step_angle_deg - STOP_LEAD_DEG)
        self.step_timeout_s = _positive(step_timeout_s, 'step_timeout_s')
        self.stall_ratio = _positive(stall_ratio, 'stall_ratio')
        if self.stall_ratio >= 1.0:
            raise ValueError('stall_ratio muss kleiner als 1 sein')
        self.stall_time_s = _positive(stall_time_s, 'stall_time_s')
        self.stall_startup_s = _positive(stall_startup_s, 'stall_startup_s')
        self.max_drift_m = _positive(max_drift_m, 'max_drift_m')
        self.settle_time_s = _positive(settle_time_s, 'settle_time_s')
        if (isinstance(ring_max_points, bool)
                or not isinstance(ring_max_points, int) or ring_max_points < 0):
            raise ValueError('ring_max_points muss eine ganze Zahl >= 0 sein')
        self.ring_max_points = ring_max_points
        if (isinstance(own_max_points, bool)
                or not isinstance(own_max_points, int) or own_max_points < 0):
            raise ValueError('own_max_points muss eine ganze Zahl >= 0 sein')
        self.own_max_points = own_max_points

        self.state = 'idle'
        self.revision = 0              # steigt mit jedem neuen Ergebnis
        self.estop_latched = False
        self.highest_window = 0
        self.status_window = 0
        self.result = None
        self.reason = ''
        self.turned = 0.0              # Fortschritt in Drehrichtung [rad]
        self.path = 0.0                # aufsummierter Weg [m]
        self._active_window = 0
        self._window_id = 0
        self._window_time = None
        self._ready = None
        self._ready_time = None
        self._estop_pressed = None
        self._estop_time = None
        self._scan_time = None         # letzter plausibler, zaehlbarer Scan
        self.ring_points = None
        self.own_points = None         # Punkte in der gepolsterten Kontur
        self._scan_problem = 'noch kein Laserscan'
        self._odom_time = None
        self._pose = None              # (x, y, yaw)
        self._standing_since = None
        self._window_started = None
        self._turn_started = None
        self._reference = None
        self._samples = deque()
        self._stop_until = None
        self._pending_turned = False
        # Schritte vorwaerts und Zaehler seit der letzten Freigabe
        self.kind = 'turn'
        self.moved = 0.0               # Weg in Fahrtrichtung [m]
        # Zaehler der Drehungen und Schritte seit der letzten langen Freigabe
        self.turns = 0
        self.forward_steps = 0
        self._ready_since = None
        self.free_ahead = None         # freier Weg vor der Kontur [m]
        self._start_pose = None
        self._length = 0.0
        self._drive_time = None
        self._drive_ready = False
        self._drive_locked = ''
        self._own_motion = OwnMotionWatch(self.max_drift_m)
        self.pushed = 0                # so oft von Hand bewegt, waechst nur

    # -- Zustand --------------------------------------------------------
    @property
    def commanding(self):
        """In diesen Zustaenden hat der Knoten Fahrbefehle gesendet."""
        return self.state in ('turning', 'driving', 'stopping')

    def _finish(self, result, reason=''):
        assert result in LOOK_AROUND_RESULTS
        self.status_window = self._active_window
        self.result = result
        self.reason = reason
        self.revision += 1

    def _to_idle(self):
        self.state = 'idle'
        self._window_started = None
        self._turn_started = None
        self._reference = None
        self._samples.clear()
        self._stop_until = None
        self._pending_turned = False

    def _start_stop(self, now, *, turned):
        self._own_motion.stop(now)
        self.state = 'stopping'
        self._stop_until = now + STOP_ZERO_S
        self._pending_turned = turned

    def _abort(self, now, reason):
        """Laufendes Fenster beenden; True, wenn sofort eine Null noetig ist."""
        if self.state == 'waiting':
            # Noch kein Fahrbefehl gesendet: abgelehnt, nichts senden.
            self._finish('declined', reason)
            self._to_idle()
            return False
        if self.state in _MOVING:
            self._finish('aborted', reason)
            self._start_stop(now, turned=False)
            return True
        if self.state == 'stopping' and self._pending_turned:
            # Ziel erreicht, aber noch nicht beruhigt: kein turned mehr.
            self._finish('aborted', reason)
            self._pending_turned = False
            return True
        if self.state == 'settling':
            self._finish('aborted', reason)
            self._to_idle()
        return False

    # -- Eingaben -------------------------------------------------------
    def window(self, now, window_id):
        """Fenster-Nummer vom Waechter (0 = kein Fenster)."""
        if (isinstance(window_id, bool) or not isinstance(window_id, int)
                or window_id < 0):
            window_id = 0
        self._window_id = window_id
        self._window_time = now
        if self.state == 'idle':
            if window_id > self.highest_window:
                # Jede Nummer hoechstens einmal, nur aufsteigend.
                self.highest_window = window_id
                self._begin(now, window_id)
            return False
        if window_id != self._active_window:
            return self._abort(now, REASON_WINDOW_CLOSED)
        return False

    def ready(self, now, ready):
        was = self._ready
        self._ready = ready is True
        self._ready_time = now
        if self._ready and was is not True:
            # Freigabe: der Verlust ist vorbei, ein NOT-AUS darin vergessen.
            self.estop_latched = False
            self._ready_since = now
        elif not self._ready and was is True:
            if now - self._ready_since >= LOOK_AROUND_REFILL_S:
                self.turns = self.forward_steps = 0
        if self._ready and self.state in _ACTIVE:
            # Freigabe beendet das Umsehen sofort mit einer Null.
            return self._abort(now, REASON_READY)
        return False

    def estop(self, now, pressed):
        self._estop_pressed = pressed is not False
        self._estop_time = now
        if not self._estop_pressed:
            return False
        if self.state != 'idle' or self._ready is not True:
            # Kein weiteres Drehen in diesem Verlust (bis zur Freigabe).
            self.estop_latched = True
        if self.state in _ACTIVE:
            return self._abort(now, REASON_ESTOP)
        return False

    def drive(self, now, motion_ready, locked=''):
        """Sensorstand des Fahrtors: Kaeme ein Fahrbefehl gerade durch?

        ``locked``: Grund, aus dem das Tor das Umsehen sperrt, sonst leer.
        """
        self._drive_time = now
        self._drive_ready = motion_ready is True
        self._drive_locked = str(locked)
        if self.state in _MOVING and self._drive_problem(now) is not None:
            return self._abort(now, self._drive_problem(now))
        return False

    def scan(self, now, ring_points, problem=None, own_points=0,
             free_ahead=None):
        """Punkte im Drehbereich aus einem plausiblen Scan, sonst None mit Grund.

        ``own_points``: Punkte in der gepolsterten Kontur (erste Zahl von
        turn_area.near_points; die ROS-Huelle gibt sie immer mit). Mehr als
        own_max_points heisst: etwas steht im Polster neben der Kontur, die
        echte Kontur dreht hinein; dann ist der Drehbereich nicht frei.
        Ein nicht zaehlbarer Scan erneuert die Frische nicht; nach
        SCAN_TIMEOUT_S ohne zaehlbaren Scan bricht der Schritt ab.
        ``free_ahead``: freier Weg vor der Kontur (turn_area.free_ahead) fuer
        den Schritt vorwaerts; None: unbekannt, nicht frei.
        """
        if (ring_points is None or isinstance(ring_points, bool)
                or not isinstance(ring_points, int) or ring_points < 0
                or isinstance(own_points, bool)
                or not isinstance(own_points, int) or own_points < 0):
            self._scan_problem = problem or RING_UNCOUNTABLE
            return False
        self._scan_time = now
        self._scan_problem = None
        self.ring_points = ring_points
        self.own_points = own_points
        self.free_ahead = free_ahead
        if self.state == 'turning' and not self._ring_clear():
            return self._abort(now, REASON_RING)
        if self.state == 'driving' and not self._lane_clear():
            return self._abort(now, REASON_LANE)
        return False

    def odom(self, now, x, y, yaw, v, w):
        values = (x, y, yaw, v, w)
        if not all(not isinstance(value, bool)
                   and isinstance(value, (int, float))
                   and math.isfinite(value) for value in values):
            self._odom_time = None
            self._pose = None
            self._standing_since = None
            if self.state in _ACTIVE:
                return self._abort(now, REASON_ODOM_INVALID)
            return False
        self._odom_time = now
        standing = (abs(v) < STANDSTILL_LINEAR_MPS
                    and abs(w) < STANDSTILL_ANGULAR_RADPS)
        if not standing:
            self._standing_since = None
        elif self._standing_since is None:
            self._standing_since = now
        current = (float(x), float(y), float(yaw))
        self._pose = current
        if self._own_motion.odom(now, current):
            self.pushed += 1
            self.revision += 1
            return self._abort(now, REASON_PUSHED)
        if self.state == 'driving':
            return self._drive_progress(now)
        if self.state != 'turning':
            return False
        reference = self._reference
        if reference is not None:
            self.turned += _wrap(current[2] - reference[2])
            self.path += math.hypot(current[0] - reference[0],
                                    current[1] - reference[1])
        self._reference = current
        self._sample(now, self.turned)
        if self.path > self.max_drift_m:
            return self._abort(now, REASON_DRIFT)
        if self.turned >= self.target:
            self._start_stop(now, turned=True)
            return True
        return False

    def _sample(self, now, value):
        self._samples.append((now, value))
        while (len(self._samples) > 2
               and now - self._samples[1][0] >= self.stall_time_s):
            self._samples.popleft()

    def _drive_progress(self, now):
        """Weg und Schraeglage seit Beginn des Schritts vorwaerts."""
        x, y, yaw = self._pose
        x0, y0, yaw0 = self._start_pose
        self.moved = (math.cos(yaw0) * (x - x0) + math.sin(yaw0) * (y - y0))
        self.turned = _wrap(yaw - yaw0)
        self._sample(now, self.moved)
        if abs(self.turned) > math.radians(FORWARD_MAX_YAW_DEG):
            return self._abort(now, REASON_SKEW)
        if self.moved >= self._length - STEP_LEAD_M:
            self._start_stop(now, turned=True)
            return True
        return False

    # -- Pruefungen -----------------------------------------------------
    def _ring_clear(self):
        return turn_area.turn_area_free(
            self.own_points, self.ring_points, max_own=self.own_max_points,
            max_ring=self.ring_max_points)

    def _lane_clear(self):
        """Waehrend der Fahrt: vorn bleibt der Halteabstand frei."""
        return (self.free_ahead is not None
                and self.free_ahead >= turn_area.LANE_STOP_M)

    def _forward_length(self):
        """Laenge eines Schritts vorwaerts nach dem juengsten Scan (0: keiner)."""
        if self.free_ahead is None:
            return 0.0
        length = min(STEP_LENGTH_M, self.free_ahead - STEP_RESERVE_M)
        return length if length >= STEP_LENGTH_MIN_M else 0.0

    def _choose(self):
        """Art des naechsten Schritts nach dem juengsten Scan; None: keiner."""
        turn = self._ring_clear()
        if not self.forward:
            return 'turn' if turn else None
        turn = turn and self.turns < MAX_TURNS
        ahead = (self._forward_length() > 0.0
                 and self.forward_steps < MAX_FORWARD_STEPS)
        if turn and (self.turns < TURNS_FIRST or not ahead):
            return 'turn'
        return 'forward' if ahead else None

    def _choice_problem(self):
        """Warum kein Schritt geht (leer, wenn einer geht)."""
        if self._choose() is not None:
            return None
        if not self.forward:
            return REASON_RING
        room = self._ring_clear() or self._forward_length() > 0.0
        return REASON_USED_UP if room else REASON_NO_ROOM

    def _drive_problem(self, now):
        """Liesse das Fahrtor gerade fahren (nur mit watch_drive)?"""
        if not self.watch_drive:
            return None
        if not _fresh(self._drive_time, now, DRIVE_STATUS_TIMEOUT_S):
            return REASON_DRIVE_STALE
        if self._drive_locked:
            return self._drive_locked
        return None if self._drive_ready else REASON_DRIVE

    def _common_problem(self, now):
        """Gruende fuer Vorpruefung und Bewegung, in dieser Rangfolge."""
        if not _fresh(self._estop_time, now, ESTOP_TIMEOUT_S):
            return REASON_ESTOP_STALE
        if self._estop_pressed is not False:
            return REASON_ESTOP
        if not _fresh(self._ready_time, now, READY_TIMEOUT_S):
            return REASON_READY_STALE
        if self._ready is not False:
            return REASON_READY
        if self._window_id != self._active_window:
            return REASON_WINDOW_CLOSED
        if not _fresh(self._window_time, now, WINDOW_TIMEOUT_S):
            return REASON_WINDOW_STALE
        if not _fresh(self._scan_time, now, SCAN_TIMEOUT_S):
            return self._scan_problem or REASON_SCAN_STALE
        if not _fresh(self._odom_time, now, ODOM_TIMEOUT_S) or self._pose is None:
            return REASON_ODOM_STALE
        problem = self._drive_problem(now)
        if problem is not None:
            return problem
        if self.state == 'driving':
            return None if self._lane_clear() else REASON_LANE
        if self.state == 'turning':
            return None if self._ring_clear() else REASON_RING
        return self._choice_problem()

    def _begin(self, now, window_id):
        self._active_window = window_id
        self.status_window = window_id
        self.result = None
        self.reason = ''
        self.turned = 0.0
        self.path = 0.0
        self.moved = 0.0
        self.kind = 'turn'
        self.revision += 1
        if not self.confirmed:
            self._finish('declined', REASON_REAR_UNSEEN)
            return
        if self.estop_latched:
            self._finish('declined', REASON_ESTOP_LATCHED)
            return
        problem = self._common_problem(now)
        if problem is not None:
            self._finish('declined', problem)
            return
        self.state = 'waiting'
        self._window_started = now

    def _stalled(self, now):
        if now - self._turn_started < self.stall_startup_s + self.stall_time_s:
            return False
        if len(self._samples) < 2:
            return True
        latest_time, latest = self._samples[-1]
        earlier = None
        for sample_time, value in self._samples:
            if latest_time - sample_time >= self.stall_time_s:
                earlier = (sample_time, value)
            else:
                break
        if earlier is None:
            # Kein Wert vor stall_time_s (Odometrie luechenhaft): die
            # Frische der Odometrie prueft _common_problem.
            earlier = self._samples[0]
        span = latest_time - earlier[0]
        if span <= 0.0:
            return True
        rate = (latest - earlier[1]) / span
        return rate < self.stall_ratio * self.command_speed

    @property
    def command_speed(self):
        """Tempo [m/s] oder Drehrate [rad/s] des laufenden Schritts."""
        return (FORWARD_SPEED_MPS if self.kind == 'forward'
                else self.angular_speed)

    def _start_motion(self, now):
        self.kind = self._choose()
        self._turn_started = now
        self.turned = 0.0
        self.path = 0.0
        self.moved = 0.0
        self._reference = self._pose
        self._start_pose = self._pose
        self._samples.clear()
        self._samples.append((now, 0.0))
        if self.kind == 'forward':
            self._length = self._forward_length()
            self.forward_steps += 1
            self.state = 'driving'
        else:
            self.turns += 1
            self.state = 'turning'
        self._own_motion.begin(now, self.kind, self.command_speed, self._pose)
        return self.command_speed

    # -- Takt -----------------------------------------------------------
    def tick(self, now):
        """Befehl dieses Takts (Achse: ``kind``), 0.0 (Null) oder None (nichts)."""
        if self.state == 'waiting':
            problem = self._common_problem(now)
            if problem is not None:
                self._finish('declined', problem)
                self._to_idle()
                return None
            if now - self._window_started > self.step_timeout_s:
                self._finish('declined', REASON_NOT_STILL)
                self._to_idle()
                return None
            if (self._standing_since is None
                    or now - self._standing_since < self.settle_time_s):
                return None
            return self._start_motion(now)
        if self.state in _MOVING:
            driving = self.state == 'driving'
            problem = self._common_problem(now)
            if problem is None and self.path > self.max_drift_m:
                problem = REASON_DRIFT
            if problem is None and self._stalled(now):
                problem = REASON_FORWARD_STALL if driving else REASON_STALL
            if problem is None and now - self._turn_started > self.step_timeout_s:
                problem = REASON_TIMEOUT
            if problem is not None:
                if problem == REASON_ESTOP:
                    self.estop_latched = True
                self._abort(now, problem)
                return 0.0
            if not driving and self.turned >= self.target:
                self._start_stop(now, turned=True)
                return 0.0
            return self.command_speed
        if self.state == 'stopping':
            if now < self._stop_until:
                return 0.0
            if self._pending_turned:
                self.state = 'settling'
            else:
                self._to_idle()
            return None
        if self.state == 'settling':
            problem = None
            if not _fresh(self._estop_time, now, ESTOP_TIMEOUT_S):
                problem = REASON_ESTOP_STALE
            elif self._estop_pressed is not False:
                problem = REASON_ESTOP
            elif self._window_id != self._active_window:
                problem = REASON_WINDOW_CLOSED
            elif not _fresh(self._window_time, now, WINDOW_TIMEOUT_S):
                problem = REASON_WINDOW_STALE
            elif not _fresh(self._odom_time, now, ODOM_TIMEOUT_S):
                problem = REASON_ODOM_STALE
            elif now - self._turn_started > self.step_timeout_s:
                problem = REASON_TIMEOUT
            if problem is not None:
                self._abort(now, problem)
                return None
            if (self._standing_since is not None
                    and now - self._standing_since >= self.settle_time_s):
                self._finish('turned')
                self._to_idle()
            return None
        return None

    def inputs_ok(self, now):
        """Alle Eingaben frisch und lesbar (nur zur Anzeige)."""
        return (_fresh(self._estop_time, now, ESTOP_TIMEOUT_S)
                and _fresh(self._ready_time, now, READY_TIMEOUT_S)
                and _fresh(self._scan_time, now, SCAN_TIMEOUT_S)
                and _fresh(self._odom_time, now, ODOM_TIMEOUT_S))

    def status(self, now, wall_time):
        """Status fuer den Waechter (/localization/look_around_json)."""
        extra = {} if not self.forward else {
            'forward_step': True,
            'step_kind': self.kind,
            'moved_m': round(self.moved, 3),
            'free_ahead_m': (None if self.free_ahead is None
                             else round(self.free_ahead, 2)),
            'turns': self.turns,
            'forward_steps': self.forward_steps,
            'locked': self._drive_locked or None,
        }
        return {
            'schema_version': STATUS_SCHEMA,
            'ok': self.inputs_ok(now),
            'available': True,
            'rear_unseen_confirmed': self.confirmed,
            'state': self.state,
            'window': self.status_window,
            'turned_deg': round(math.degrees(self.turned), 2),
            'ring_points': self.ring_points,
            'result': self.result,
            'reason': self.reason or None,
            'estop_latched': self.estop_latched,
            'pushed': self.pushed,
            'time': wall_time,
            **extra,
        }


class LocalizationLookAround(Node):
    """ROS-Huelle um LookAroundStep (Entwurf 2.8)."""

    def __init__(self):
        super().__init__(NODE_NAME)
        read_only = ParameterDescriptor(read_only=True)

        def parameter(name, value):
            return self.declare_parameter(name, value, descriptor=read_only).value

        confirmed = parameter('rear_unseen_confirmed', False)
        angular_speed = parameter('angular_speed', ANGULAR_SPEED)
        step_angle_deg = parameter('step_angle_deg', STEP_ANGLE_DEG)
        step_timeout_s = parameter('step_timeout_s', STEP_TIMEOUT_S)
        stall_ratio = parameter('stall_ratio', STALL_RATIO)
        stall_time_s = parameter('stall_time_s', STALL_TIME_S)
        stall_startup_s = parameter('stall_startup_s', STALL_STARTUP_S)
        max_drift_m = parameter('max_drift_m', MAX_DRIFT_M)
        settle_time_s = parameter('settle_time_s', SETTLE_TIME_S)
        window_topic = parameter('window_topic', '/localization/look_around_window')
        status_topic = parameter('status_topic', '/localization/look_around_json')
        scan_topic = parameter('scan_topic', '/scan_normiert')
        odom_topic = parameter('odom_topic', '/odom')
        ready_topic = parameter('ready_topic', '/localization/ready')
        estop_topic = parameter('estop_topic', '/safety/estop')
        self._scan_frame = parameter('scan_frame', 'laser_frame')
        self._min_valid_points = parameter(
            'scan_min_valid_points', ROOM_SCAN_MIN_VALID_POINTS)
        self._base_frame = parameter('base_frame', 'base_link')
        # Kurze Schritte vorwaerts (Kopf); der Sensorstand des Fahrtors nur
        # mit ihnen, leer: nicht pruefen (Simulation ohne HWT).
        forward_step = parameter('forward_step', False)
        drive_status_topic = ''
        if forward_step is True:
            drive_status_topic = parameter('drive_status_topic', '')
            if not isinstance(drive_status_topic, str):
                raise ValueError('drive_status_topic muss ein Name sein')
            drive_status_topic = drive_status_topic.strip()
        for name, value in (('window_topic', window_topic),
                            ('status_topic', status_topic),
                            ('scan_topic', scan_topic), ('odom_topic', odom_topic),
                            ('ready_topic', ready_topic),
                            ('estop_topic', estop_topic),
                            ('scan_frame', self._scan_frame),
                            ('base_frame', self._base_frame)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{name} muss ein Name sein')
        if (isinstance(self._min_valid_points, bool)
                or not isinstance(self._min_valid_points, int)
                or self._min_valid_points < 1):
            raise ValueError('scan_min_valid_points muss eine ganze Zahl >= 1 sein')
        self.step = LookAroundStep(
            confirmed=confirmed, angular_speed=angular_speed,
            step_angle_deg=step_angle_deg, step_timeout_s=step_timeout_s,
            stall_ratio=stall_ratio, stall_time_s=stall_time_s,
            stall_startup_s=stall_startup_s, max_drift_m=max_drift_m,
            settle_time_s=settle_time_s, forward=forward_step,
            watch_drive=bool(drive_status_topic))
        self._laser_pose = None
        self._published_revision = -1

        # Ohne Bestaetigung kein Sender fuer Fahrbefehle (Entwurf 2.6, 2.8).
        self._command_publisher = (
            self.create_publisher(Twist, COMMAND_TOPIC, 10)
            if self.step.confirmed else None)
        self._status_publisher = self.create_publisher(String, status_topic, 10)
        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)
        self.create_subscription(UInt32, window_topic, self._on_window, 10)
        self.create_subscription(Bool, ready_topic, self._on_ready, 10)
        latched = QoSProfile(depth=1)
        latched.reliability = QoSReliabilityPolicy.RELIABLE
        latched.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
        self.create_subscription(Bool, estop_topic, self._on_estop, latched)
        self.create_subscription(
            LaserScan, scan_topic, self._on_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, odom_topic, self._on_odom, 20)
        if drive_status_topic:
            self.create_subscription(
                String, drive_status_topic, self._on_drive_status, 1)
        self.create_timer(1.0 / COMMAND_RATE_HZ, self._on_tick)
        self.create_timer(1.0 / STATUS_RATE_HZ, self._publish_status)
        if self.step.confirmed:
            self.get_logger().warn(
                f'{START_LOG_CONFIRMED} Schritt {step_angle_deg:.0f} Grad bei '
                f'{self.step.angular_speed:.2f} rad/s auf {COMMAND_TOPIC}.')
            if self.step.forward:
                self.get_logger().warn(START_LOG_FORWARD)
        else:
            self.get_logger().info(START_LOG_UNCONFIRMED)

    # -- Ausgaben -------------------------------------------------------
    def _send(self, command):
        if self._command_publisher is None:
            return
        message = Twist()
        if self.step.kind == 'forward':
            message.linear.x = float(command)
        else:
            message.angular.z = float(command)
        self._command_publisher.publish(message)

    def _after_input(self, zero):
        if zero:
            self._send(0.0)
        if self.step.revision != self._published_revision:
            self._publish_status()

    def _publish_status(self):
        step = self.step
        if step.revision != self._published_revision:
            self._published_revision = step.revision
            if step.result is not None:
                text = (f'Umsehen-Fenster {step.status_window}: {step.result}'
                        + (f' ({step.reason})' if step.reason else '')
                        + (f', {step.moved:.2f} m vorwärts.'
                           if step.kind == 'forward' else
                           f', {math.degrees(step.turned):.1f} Grad.'))
                if step.result == 'turned':
                    self.get_logger().info(text)
                else:
                    self.get_logger().warn(text)
        payload = step.status(time.monotonic(), time.time())
        self._status_publisher.publish(
            String(data=json.dumps(payload, ensure_ascii=False)))

    # -- Eingaben -------------------------------------------------------
    def _on_tick(self):
        command = self.step.tick(time.monotonic())
        if command is not None:
            self._send(command)
        if self.step.revision != self._published_revision:
            self._publish_status()

    def _on_window(self, message):
        try:
            window_id = int(message.data)
        except (AttributeError, TypeError, ValueError):
            window_id = 0
        self._after_input(self.step.window(time.monotonic(), window_id))

    def _on_drive_status(self, message):
        state = drive_status(message.data)
        if state is not None:
            self._after_input(self.step.drive(time.monotonic(), *state))

    def _on_ready(self, message):
        self._after_input(self.step.ready(time.monotonic(), message.data is True))

    def _on_estop(self, message):
        self._after_input(
            self.step.estop(time.monotonic(), message.data is not False))

    def _on_odom(self, message):
        pose = message.pose.pose
        twist = message.twist.twist
        q = pose.orientation
        try:
            yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                             1.0 - 2.0 * (q.y * q.y + q.z * q.z))
            speed = math.hypot(twist.linear.x, twist.linear.y)
        except (TypeError, ValueError):
            yaw = speed = math.nan
        self._after_input(self.step.odom(
            time.monotonic(), pose.position.x, pose.position.y, yaw, speed,
            twist.angular.z))

    def _on_scan(self, message):
        now = time.monotonic()
        if not room_scan_plausible(message, self._scan_frame,
                                   self._min_valid_points):
            self._after_input(self.step.scan(now, None, SCAN_IMPLAUSIBLE))
            return
        laser_pose = self._laser()
        if laser_pose is None:
            self._after_input(self.step.scan(now, None, LASER_POSE_UNKNOWN))
            return
        try:
            # Ring und gepolsterte Kontur getrennt (wie das Fahrtor): ein
            # Gegenstand im Polster zaehlt nicht im Ring, sperrt aber.
            own, points = turn_area.near_points(
                message.ranges, message.angle_min, message.angle_increment,
                message.range_min, message.range_max, laser_pose)
            ahead = None if not self.step.forward else turn_area.free_ahead(
                message.ranges, message.angle_min, message.angle_increment,
                message.range_min, message.range_max, laser_pose)
        except (AttributeError, TypeError, ValueError):
            self._after_input(self.step.scan(now, None, RING_UNCOUNTABLE))
            return
        self._after_input(self.step.scan(
            now, points, own_points=own, free_ahead=ahead))

    def _laser(self):
        """Lage des Lasers base_link <- scan_frame, einmal aus TF."""
        if self._laser_pose is not None:
            return self._laser_pose
        try:
            transform = self._tf_buffer.lookup_transform(
                self._base_frame, self._scan_frame, Time())
            t = transform.transform.translation
            r = transform.transform.rotation
            pose = turn_area.laser_transform(
                ((t.x, t.y, t.z), (r.x, r.y, r.z, r.w)))
        except (TransformException, AttributeError, ValueError):
            return None
        self._laser_pose = pose
        return pose


def main(args=None):
    rclpy.init(args=args)
    node = LocalizationLookAround()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        # Humble kann beim Stoppen mitten in take_message() statt der
        # vorgesehenen Ausnahme einen RuntimeError werfen (wie im Fahrtor).
        if rclpy.ok():
            raise
    finally:
        # Nur wenn er gerade Fahrbefehle sendete: zum Schluss eine Null.
        if rclpy.ok() and node.step.commanding:
            try:
                node._send(0.0)
            except RCLError:
                pass
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

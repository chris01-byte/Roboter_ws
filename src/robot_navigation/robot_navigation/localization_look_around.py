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
    ROOM_SCAN_MIN_VALID_POINTS,
    room_scan_plausible,
)
from robot_navigation.relocalization_policy import (
    LOOK_AROUND_RESULTS,
    STANDSTILL_ANGULAR_RADPS,
    STANDSTILL_LINEAR_MPS,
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
REASON_ESTOP_LATCHED = 'nach NOT-AUS kein Umsehen bis zur nächsten Freigabe'
REASON_READY = 'Standort freigegeben'
REASON_READY_STALE = 'Standortmeldung fehlt oder veraltet'
REASON_WINDOW_CLOSED = 'Fenster vom Wächter geschlossen'
REASON_WINDOW_STALE = 'Fenster-Nummer veraltet'
REASON_SCAN_STALE = 'Laserscan fehlt oder veraltet'
REASON_ODOM_STALE = 'Odometrie fehlt oder veraltet'
REASON_ODOM_INVALID = 'Odometrie nicht endlich'
REASON_NOT_STILL = 'Amadeus steht nicht still'
REASON_TIMEOUT = 'Zeit für den Schritt abgelaufen'
SCAN_IMPLAUSIBLE = 'Laserscan nicht plausibel'
LASER_POSE_UNKNOWN = 'Lage des Lasers unbekannt'
RING_UNCOUNTABLE = 'Drehbereich nicht prüfbar'

STATES = ('idle', 'waiting', 'turning', 'stopping', 'settling')
_ACTIVE = ('waiting', 'turning', 'stopping', 'settling')

START_LOG_UNCONFIRMED = (
    'Umsehen-Knoten ohne Bestätigung des Hecks: kein Sender für Fahrbefehle, '
    'jedes Umsehen-Fenster wird abgelehnt (Bereich hinter Amadeus nicht '
    'einsehbar).')
START_LOG_CONFIRMED = (
    'UMSEHEN mit Bestätigung des Hecks (rear_unseen_confirmed, KONZEPT 10.18): '
    'Amadeus dreht im Fenster des Wächters von selbst auf der Stelle. Den '
    'Bereich direkt hinter ihm sieht der Laser nicht; nach dem Absetzen nicht '
    'direkt hinter ihm stehen bleiben.')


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


class LookAroundStep:
    """ROS-freier Ablauf eines Umsehen-Schritts je Fenster (Entwurf 3.3).

    Eingaben mit Zeit (monoton, s): ``window``, ``ready``, ``estop``,
    ``scan`` (Punkte im Drehbereich oder None mit Grund), ``odom``. Jede
    Eingabe gibt True zurueck, wenn sofort ein Nullbefehl noetig ist
    (Abbruch waehrend des Drehens, Ziel erreicht). ``tick`` liefert je Takt
    den Drehbefehl [rad/s], 0.0 fuer einen Nullbefehl oder None (nichts
    senden). ``status`` liefert den Status fuer den Waechter.
    """

    def __init__(self, *, confirmed, angular_speed=ANGULAR_SPEED,
                 step_angle_deg=STEP_ANGLE_DEG, step_timeout_s=STEP_TIMEOUT_S,
                 stall_ratio=STALL_RATIO, stall_time_s=STALL_TIME_S,
                 stall_startup_s=STALL_STARTUP_S, max_drift_m=MAX_DRIFT_M,
                 settle_time_s=SETTLE_TIME_S,
                 ring_max_points=turn_area.RING_MAX_POINTS,
                 own_max_points=turn_area.OWN_MAX_POINTS):
        if not isinstance(confirmed, bool):
            raise ValueError('rear_unseen_confirmed muss true oder false sein')
        self.confirmed = confirmed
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

    # -- Zustand --------------------------------------------------------
    @property
    def commanding(self):
        """In diesen Zustaenden hat der Knoten Fahrbefehle gesendet."""
        return self.state in ('turning', 'stopping')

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
        if self.state == 'turning':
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

    def scan(self, now, ring_points, problem=None, own_points=0):
        """Punkte im Drehbereich aus einem plausiblen Scan, sonst None mit Grund.

        ``own_points``: Punkte in der gepolsterten Kontur (erste Zahl von
        turn_area.near_points; die ROS-Huelle gibt sie immer mit). Mehr als
        own_max_points heisst: etwas steht im Polster neben der Kontur, die
        echte Kontur dreht hinein; dann ist der Drehbereich nicht frei.
        Ein nicht zaehlbarer Scan erneuert die Frische nicht; nach
        SCAN_TIMEOUT_S ohne zaehlbaren Scan bricht der Schritt ab.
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
        if self.state == 'turning' and not self._ring_clear():
            return self._abort(now, REASON_RING)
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
        if self.state != 'turning':
            return False
        reference = self._reference
        if reference is not None:
            self.turned += _wrap(current[2] - reference[2])
            self.path += math.hypot(current[0] - reference[0],
                                    current[1] - reference[1])
        self._reference = current
        self._samples.append((now, self.turned))
        while (len(self._samples) > 2
               and now - self._samples[1][0] >= self.stall_time_s):
            self._samples.popleft()
        if self.path > self.max_drift_m:
            return self._abort(now, REASON_DRIFT)
        if self.turned >= self.target:
            self._start_stop(now, turned=True)
            return True
        return False

    # -- Pruefungen -----------------------------------------------------
    def _ring_clear(self):
        return turn_area.turn_area_free(
            self.own_points, self.ring_points, max_own=self.own_max_points,
            max_ring=self.ring_max_points)

    def _common_problem(self, now):
        """Gruende fuer Vorpruefung und Drehen, in dieser Rangfolge."""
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
        if not self._ring_clear():
            return REASON_RING
        return None

    def _begin(self, now, window_id):
        self._active_window = window_id
        self.status_window = window_id
        self.result = None
        self.reason = ''
        self.turned = 0.0
        self.path = 0.0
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
        return rate < self.stall_ratio * self.angular_speed

    # -- Takt -----------------------------------------------------------
    def tick(self, now):
        """Befehl dieses Takts: Drehrate, 0.0 (Null) oder None (nichts)."""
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
            self.state = 'turning'
            self._turn_started = now
            self.turned = 0.0
            self.path = 0.0
            self._reference = self._pose
            self._samples.clear()
            self._samples.append((now, 0.0))
            return self.angular_speed
        if self.state == 'turning':
            problem = self._common_problem(now)
            if problem is None and self.path > self.max_drift_m:
                problem = REASON_DRIFT
            if problem is None and self._stalled(now):
                problem = REASON_STALL
            if problem is None and now - self._turn_started > self.step_timeout_s:
                problem = REASON_TIMEOUT
            if problem is not None:
                if problem == REASON_ESTOP:
                    self.estop_latched = True
                self._abort(now, problem)
                return 0.0
            if self.turned >= self.target:
                self._start_stop(now, turned=True)
                return 0.0
            return self.angular_speed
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
            'time': wall_time,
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
            settle_time_s=settle_time_s)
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
        self.create_timer(1.0 / COMMAND_RATE_HZ, self._on_tick)
        self.create_timer(1.0 / STATUS_RATE_HZ, self._publish_status)
        if self.step.confirmed:
            self.get_logger().warn(
                f'{START_LOG_CONFIRMED} Schritt {step_angle_deg:.0f} Grad bei '
                f'{self.step.angular_speed:.2f} rad/s auf {COMMAND_TOPIC}.')
        else:
            self.get_logger().info(START_LOG_UNCONFIRMED)

    # -- Ausgaben -------------------------------------------------------
    def _send(self, angular_z):
        if self._command_publisher is None:
            return
        message = Twist()
        message.angular.z = float(angular_z)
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
                        + f', {math.degrees(step.turned):.1f} Grad.')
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
        except (AttributeError, TypeError, ValueError):
            self._after_input(self.step.scan(now, None, RING_UNCOUNTABLE))
            return
        self._after_input(self.step.scan(now, points, own_points=own))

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

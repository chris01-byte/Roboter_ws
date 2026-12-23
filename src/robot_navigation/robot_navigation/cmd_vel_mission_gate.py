#!/usr/bin/env python3
"""Fail-closed command gate between Nav2 and the velocity smoother."""

import json
import math
import struct
import time

import rclpy
from rclpy.time import Time
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from geometry_msgs.msg import PolygonStamped, Twist
from nav_msgs.msg import OccupancyGrid, Odometry
from rcl_interfaces.msg import ParameterDescriptor
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import (
    ExternalShutdownException, MultiThreadedExecutor, SingleThreadedExecutor)
from rclpy.node import Node
from std_msgs.msg import Bool, String, UInt32
from std_srvs.srv import Trigger
from sensor_msgs.msg import LaserScan, PointCloud2
from robot_interfaces.msg import NearFieldStatus
from rclpy.qos import (
    QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy,
    qos_profile_sensor_data,
)
from tf2_ros import Buffer, TransformException, TransformListener
from robot_navigation.tf_reception import receive_current_tf
from robot_navigation import turn_area
from robot_navigation import freikommen_spur
from robot_navigation import freikommen_gleichlauf
from robot_navigation import freikommen_weg
from robot_navigation.monitor_kontur import VOLL_PUNKTE as MONITOR_VOLL_PUNKTE
from robot_navigation.rueckfahr_kontur import kontur_punkte
from robot_navigation.localization_contract import (
    CONTINUITY_EPOCH_MAX_AGE_S, decode_continuity_epoch)


AUTHORIZED_PHASES = {'nav2_ziel_senden', 'fahre_zum_raum'}
AUTHORIZED_EXPLORE_PHASES = {'Explore'}


def idle_without_active_command(status):
    if not isinstance(status, dict) or status.get('state') != 'idle':
        return False
    command = status.get('active_command')
    return command is None or (isinstance(command, dict) and not command)


def diagnostic_startup_at_rest(gate):
    """Never resume a used diagnostic; validate actual stationary feedback."""
    if not getattr(gate, '_allow_stage3_diagnostic', False):
        return True
    command = getattr(gate, '_stage3_command', None)
    if getattr(gate, '_stage3_active', True) or command is None:
        return False
    if any(v != 0. for v in (command.linear.x, command.linear.y, command.linear.z,
                            command.angular.x, command.angular.y, command.angular.z)):
        return False
    health = gate._hwt_guard.health
    with health.lock:
        feedback = health.statuses.get('wheel', ({},))[0]
        twist = health.sample_details.get('wheel', {}).get('twist')
        try:
            values = tuple(float(feedback[k]) for k in (
                'meas_motor_rpm_left', 'meas_motor_rpm_right',
                'meas_v_mps', 'meas_w_radps', 'encoder_feedback_age_s'))
        except (KeyError, TypeError, ValueError):
            return False
        return (all(math.isfinite(v) for v in values)
                and values[0] == values[1] == 0.
                and abs(values[2]) < .01 and abs(values[3]) < .03
                and 0 <= values[4] <= .18
                and isinstance(twist, list) and len(twist) == 6
                and all(type(v) in (int, float) and math.isfinite(v) and v == 0. for v in twist))


def room_motion_authorized(status):
    """Return True only for an explicitly running go_to_room mission."""
    if not isinstance(status, dict):
        return False
    command = status.get('active_command')
    return (
        status.get('state') == 'running'
        and status.get('phase') in AUTHORIZED_PHASES
        and isinstance(command, dict)
        and command.get('type') == 'go_to_room'
    )


def explore_motion_authorized(status, enabled):
    """Allow exploration only behind the explicit mapping opt-in."""
    if enabled is not True or not isinstance(status, dict):
        return False
    command = status.get('active_command')
    return (
        status.get('state') == 'running'
        and status.get('phase') in AUTHORIZED_EXPLORE_PHASES
        and isinstance(command, dict)
        and command.get('type') == 'explore'
    )


def explore_health_authorized(
        enabled, map_at, scan_at, left_at, right_at, odom_at, now,
        map_timeout_s, sensor_timeout_s, odom_timeout_s,
        allow_stale_map_for_scan=False, require_near_field=True):
    """Require fresh mapping, LiDAR, both VL53 streams and odometry.

    ``require_near_field=False`` drops only the two VL53 streams; it is set
    solely by the owner-approved lab test without near-field sensors and
    only for the explorer's bounded scan/direct channels.
    """
    values = [map_at, scan_at, odom_at, now,
              map_timeout_s, sensor_timeout_s, odom_timeout_s]
    if require_near_field is not False:
        values += [left_at, right_at]
    if enabled is not True or not all(
            value is not None and math.isfinite(value) for value in values):
        return False
    if map_timeout_s <= 0.0 or sensor_timeout_s <= 0.0 or odom_timeout_s <= 0.0:
        return False
    near_field_fresh = require_near_field is False or (
        0.0 <= now - left_at <= sensor_timeout_s
        and 0.0 <= now - right_at <= sensor_timeout_s)
    return (
        (allow_stale_map_for_scan or 0.0 <= now - map_at <= map_timeout_s)
        and now >= map_at
        and 0.0 <= now - scan_at <= sensor_timeout_s
        and near_field_fresh
        and 0.0 <= now - odom_at <= odom_timeout_s
    )


# Kanaele des Explorers mit festen Grenzen (Drehen bis 0,15 rad/s,
# Geradeaus bis 0,08 m/s). Nur fuer sie gilt der Testbetrieb ohne VL53.
NEAR_FIELD_WAIVABLE_SOURCES = ('explore_scan', 'explore_direct')

# Raumfahrten ohne Nahsensoren (Handkartierung K-6, Entscheidung des
# Projektinhabers 07.12.2026): nur Nav2-Befehle einer Raumfahrt und nur bei
# frischem, plausiblem Laserscan. Die Dreh- und Direktkanaele des Explorers
# laufen mit require_near_field:=false schon ohne VL53 (bestehende
# Laborprobe, NEAR_FIELD_WAIVABLE_SOURCES oben). Ohne VL53 gesperrt bleiben
# nur Nav2-Befehle der Erkundung, die Lokalisierungssuche und die
# Stage-3-Diagnose.
ROOM_NEAR_FIELD_WAIVABLE_SOURCE = 'nav'

# Ein Laserscan zaehlt fuer die Raumfahrt ohne VL53 nur mit mindestens so
# vielen endlichen Strahlen in [range_min, range_max]; dieselbe Schwelle wie
# im Lokalisierungswaechter (localization_guard.py, _on_scan: valid >= 50).
ROOM_SCAN_MIN_VALID_POINTS = 50


def room_motion_without_near_field_checked(
        value, require_near_field, require_localization, sensor_timeout_s):
    """Schalter fuer Raumfahrten ohne VL53 beim Start pruefen.

    Zwei Schluessel: true nur zusammen mit require_near_field:=false. Dazu
    muss die Lokalisierung Pflicht sein und das Laser-Zeitlimit endlich.
    Sonst startet das Tor nicht.
    """
    if not isinstance(value, bool):
        raise ValueError(
            'room_motion_without_near_field muss true oder false sein')
    if not value:
        return False
    if require_near_field is not False:
        raise ValueError(
            'room_motion_without_near_field:=true gibt es nur zusammen mit '
            'require_near_field:=false')
    if require_localization is not True:
        raise ValueError(
            'room_motion_without_near_field:=true verlangt '
            'require_localization:=true')
    if not (math.isfinite(sensor_timeout_s) and sensor_timeout_s > 0.0):
        raise ValueError(
            'room_motion_without_near_field:=true verlangt ein endliches '
            'explore_sensor_timeout_s > 0')
    return True


def room_scan_parameters_checked(frame, min_valid_points):
    """Laser-Frame und Mindestzahl gueltiger Strahlen beim Start pruefen.

    Ohne gueltige Werte startet das Tor nicht (fail-closed). Der Frame wird
    nicht umgeschrieben: angezeigter und wirksamer Wert bleiben gleich.
    """
    if (not isinstance(frame, str) or not frame
            or any(character.isspace() for character in frame)):
        raise ValueError(
            'room_scan_frame muss ein nichtleerer Frame-Name ohne '
            'Leerzeichen sein')
    if (isinstance(min_valid_points, bool)
            or not isinstance(min_valid_points, int)
            or min_valid_points < 1):
        raise ValueError(
            'room_scan_min_valid_points muss eine ganze Zahl >= 1 sein')
    return frame, min_valid_points


def room_scan_plausible(message, expected_frame, min_valid_points):
    """Laserscan fuer Raumfahrten ohne VL53 (K-6) inhaltlich pruefen.

    Plausibel ist nur ein Scan aus dem erwarteten Frame mit mindestens
    min_valid_points endlichen Strahlen in [range_min, range_max] (Regel
    des Lokalisierungswaechters). Leere Strahlenliste, nur NaN/inf,
    falscher Frame, zu wenige Strahlen oder ein unlesbarer Scan: nicht
    plausibel (fail-closed).
    """
    if (not isinstance(expected_frame, str) or not expected_frame
            or isinstance(min_valid_points, bool)
            or not isinstance(min_valid_points, int)
            or min_valid_points < 1):
        return False
    try:
        if message.header.frame_id != expected_frame:
            return False
        range_min = float(message.range_min)
        range_max = float(message.range_max)
        valid = 0
        for value in message.ranges:
            if math.isfinite(value) and range_min <= value <= range_max:
                valid += 1
                if valid >= min_valid_points:
                    return True
    except (AttributeError, TypeError, ValueError):
        return False
    return False


def room_near_field_waiver_authorized(
        enabled, require_near_field, source, scan_at, now, timeout_s):
    """Raumfahrt ohne VL53: beide Schluessel, Nav2-Befehl, frischer Laser.

    scan_at ist die Zeit des letzten plausiblen Laserscans
    (room_scan_plausible), nicht nur die Empfangszeit.
    """
    return (
        enabled is True
        and require_near_field is False
        and source == ROOM_NEAR_FIELD_WAIVABLE_SOURCE
        and scan_at is not None
        and all(math.isfinite(value) for value in (scan_at, now, timeout_s))
        and timeout_s > 0.0
        and 0.0 <= now - scan_at <= timeout_s
    )


def explore_scan_values_valid(values, max_angular_speed):
    """Allow only a bounded in-place scan on the dedicated input."""
    if len(values) != 6 or not all(math.isfinite(value) for value in values):
        return False
    if not math.isfinite(max_angular_speed) or max_angular_speed <= 0.0:
        return False
    linear_x, linear_y, linear_z, angular_x, angular_y, angular_z = values
    return (
        abs(linear_x) <= 1e-9
        and abs(linear_y) <= 1e-9
        and abs(linear_z) <= 1e-9
        and abs(angular_x) <= 1e-9
        and abs(angular_y) <= 1e-9
        and abs(angular_z) <= max_angular_speed
    )


def explore_direct_values_valid(
        values, max_linear_speed, max_angular_speed):
    """Allow only bounded forward motion with a small steering correction."""
    if len(values) != 6 or not all(math.isfinite(value) for value in values):
        return False
    if (
            not math.isfinite(max_linear_speed)
            or max_linear_speed <= 0.0
            or not math.isfinite(max_angular_speed)
            or max_angular_speed <= 0.0):
        return False
    linear_x, linear_y, linear_z, angular_x, angular_y, angular_z = values
    return (
        -1e-9 <= linear_x <= max_linear_speed
        and abs(linear_y) <= 1e-9
        and abs(linear_z) <= 1e-9
        and abs(angular_x) <= 1e-9
        and abs(angular_y) <= 1e-9
        and abs(angular_z) <= max_angular_speed
    )


def localization_motion_authorized(
        required, ready, received_at, now, timeout_s):
    """Fail closed when a required localization signal is false or stale."""
    if not required:
        return True
    return (
        ready is True
        and received_at is not None
        and math.isfinite(received_at)
        and math.isfinite(now)
        and math.isfinite(timeout_s)
        and timeout_s > 0.0
        and 0.0 <= now - received_at <= timeout_s
    )


def stage3_diagnostic_authorized(
        enabled, active, active_at, command_at, mission_status,
        mission_status_at, now, timeout_s, health_ready, estop_clear,
        hwt_ready, tf_ready):
    """Require the explicit one-shot mode and every normal motion interlock."""
    times = (active_at, command_at, mission_status_at, now, timeout_s)
    if not all(value is not None and math.isfinite(value) for value in times):
        return False
    return (
        enabled is True and active is True
        and timeout_s > 0.0
        and all(0.0 <= now - value <= timeout_s
                for value in (active_at, command_at, mission_status_at))
        and isinstance(mission_status, dict)
        and mission_status.get('state') != 'running'
        and not mission_status.get('active_command')
        and health_ready is True and estop_clear is True
        and hwt_ready is True and tf_ready is True
    )


def estop_motion_authorized(clear, received_at, now, timeout_s):
    """Require a fresh explicit clear signal for every gate output."""
    return (
        clear is True
        and received_at is not None
        and all(math.isfinite(value) for value in (
            received_at, now, timeout_s))
        and timeout_s > 0.0
        and 0.0 <= now - received_at <= timeout_s
    )


def transform_motion_authorized(stamp_ns, now_ns, timeout_s):
    """A connected map-to-base transform must describe a recent pose."""
    return (
        isinstance(stamp_ns, int)
        and stamp_ns > 0
        and isinstance(now_ns, int)
        and math.isfinite(timeout_s)
        and timeout_s > 0.0
        and 0 <= now_ns - stamp_ns <= int(timeout_s * 1_000_000_000)
    )


def localization_search_authorized(
        enabled, ready, ever_ready, localization_received_at,
        command_received_at, search_started_at, odom_received_at,
        distance_m, now, localization_timeout_s, command_timeout_s,
        odom_timeout_s, max_duration_s, max_distance_m):
    """Allow only a fresh, explicitly enabled, pre-fix search window."""
    times = (localization_received_at, command_received_at,
             search_started_at, odom_received_at, distance_m, now)
    return (
        enabled is True
        and ready is False
        and ever_ready is False
        and all(value is not None and math.isfinite(value) for value in times)
        and math.isfinite(localization_timeout_s)
        and math.isfinite(command_timeout_s)
        and math.isfinite(odom_timeout_s)
        and math.isfinite(max_duration_s)
        and math.isfinite(max_distance_m)
        and localization_timeout_s > 0.0
        and command_timeout_s > 0.0
        and odom_timeout_s > 0.0
        and max_duration_s > 0.0
        and max_distance_m > 0.0
        and 0.0 <= now - localization_received_at <= localization_timeout_s
        and 0.0 <= now - command_received_at <= command_timeout_s
        and 0.0 <= now - odom_received_at <= odom_timeout_s
        and 0.0 <= now - search_started_at <= max_duration_s
        and 0.0 <= distance_m <= max_distance_m
    )


def localization_search_values_valid(
        values, max_linear_speed, max_angular_speed):
    """Search commands are finite, forward-only and conservatively bounded."""
    if len(values) != 6 or not all(math.isfinite(value) for value in values):
        return False
    if (not math.isfinite(max_linear_speed) or max_linear_speed <= 0.0
            or not math.isfinite(max_angular_speed)
            or max_angular_speed <= 0.0):
        return False
    linear_x, linear_y, linear_z, angular_x, angular_y, angular_z = values
    return (
        -1e-9 <= linear_x <= max_linear_speed
        and abs(linear_y) <= 1e-9
        and abs(linear_z) <= 1e-9
        and abs(angular_x) <= 1e-9
        and abs(angular_y) <= 1e-9
        and abs(angular_z) <= max_angular_speed
    )


# ---------------------------------------------------------------------------
# Umsehen (Paket Wiederfinden, Stufe umsehen, Entwurf 2.7): ein eigener, enger
# Modus neben dem alten Suchmodus. Nur reines Drehen auf der Stelle, nur nach
# einer ersten Freigabe, nur ohne Freigabe der Lage, mit eigenen Budgets, die
# das Tor selbst zaehlt (unabhaengig vom Waechter, den es begrenzen soll).
# ---------------------------------------------------------------------------
LOOK_AROUND_MODE = 'localization_look_around'
# Bestaetigte Grenze fuer Bewegung in nie gesehenen Raum (Entscheidungen des
# Integrators 2.3: 0,05 m/s in der Welt ohne Zuschlag). Die Heckecke der
# gepolsterten Kontur darf beim Drehen nicht schneller laufen.
LOOK_AROUND_BLIND_SPEED_MPS = 0.05
# Halbmesser der Heckecke der gepolsterten Kontur (turn_area.BODY, 0,282 m).
LOOK_AROUND_REAR_CORNER_M = math.hypot(turn_area.BODY[0], turn_area.BODY[2])
# Stillstand laut /odom fuer die Pause zwischen zwei Fenstern: Totband wie
# relocalization_policy (STANDSTILL_LINEAR_MPS, STANDSTILL_ANGULAR_RADPS) und
# raumfahrt_messung; ein Test haelt beides gleich.
LOOK_AROUND_STANDSTILL_LINEAR_MPS = 0.005
LOOK_AROUND_STANDSTILL_ANGULAR_RADPS = 0.01
# Missionszustaende, in denen keine Mission faehrt (mission_manager kennt
# idle, running, success, failed, canceled). Eine Erlaubnisliste: ein
# fehlender, unbekannter oder kuenftiger Zustand sperrt das Umsehen.
LOOK_AROUND_MISSION_STATES = frozenset({'idle', 'success', 'failed', 'canceled'})


# Kurzer Schritt zur Standortsuche (KONZEPT 10.42), Schalter
# allow_look_around_step (Vorgabe false: nichts aendert sich). Der
# Projektinhaber will, dass Amadeus einen verlorenen Standort „durch kurze
# Fahrtwege“ selbst ermittelt, auch gleich nach dem Start und waehrend eine
# Raumfahrt wartet. Mit dem Schalter gilt:
# 1. Bedingung 2 (nie vor der ersten Freigabe) entfaellt. Sie verlangte, dass
#    ein Mensch Amadeus erst dorthin bringt, wo er sich im Stand erkennt
#    (K-6v, Lauf 4: „braucht Hilfe“ gleich nach dem Start).
# 2. Bedingung 6 laesst zusaetzlich eine laufende Raumfahrt in der Phase
#    „wartet“ zu: Nav2 hat dann kein Ziel, und das Tor sperrt Nav2-Befehle.
# 3. Ein Fenster darf statt zu drehen gerade vorwaerts fahren: hoechstens die
#    bestaetigte Grenze fuer ungesehenen Raum (Dinge niedriger als die
#    Laserebene sieht er auch vorn nicht), hoechstens LOOK_AROUND_STEP_MAX_M
#    weit, nur mit freiem Weg vor der Kontur (turn_area.free_ahead) im
#    juengsten plausiblen Scan. Eigene Zahl je Verlust neben den
#    Drehfenstern. Der erste Befehl legt die Art des Fensters fest; ein
#    Befehl der anderen Art beendet es. Nie rueckwaerts, nie beides zugleich.
LOOK_AROUND_TURN = 'drehen'
LOOK_AROUND_FORWARD = 'vorwaerts'
# Schritt des Knotens (0,30 m) plus Nachlauf und Messfehler
LOOK_AROUND_STEP_MAX_M = 0.35
# Er faehrt geradeaus; der Knoten bricht schon bei 6 Grad ab.
LOOK_AROUND_STEP_MAX_YAW_RAD = math.radians(10.0)
# 0,35 m mit 0,05 m/s dauern 7 s, dazu der Anlauf
LOOK_AROUND_STEP_MAX_DURATION_S = 10.0
LOOK_AROUND_STEP_MAX_WINDOWS = 3
# Mit den kurzen Schritten fuellt sich das Kontingent (drei Drehungen, drei
# Schritte) erst wieder auf, wenn die Lage so lange am Stueck freigegeben war
# (Gegenpruefung 22.12.2026). Sonst gaebe jede kurze, falsche Freigabe sechs
# neue Bewegungen, und Amadeus wanderte ohne Standort umher.
LOOK_AROUND_REFILL_S = 30.0
# mission_manager.weiterfahrt.PHASE_WARTET (ein Test haelt beide gleich)
ROOM_WAITING_PHASE = 'wartet'


def room_trip_waiting(status):
    """Eine Raumfahrt laeuft und wartet: kein Ziel in Nav2, Tor zu."""
    command = status.get('active_command') if isinstance(status, dict) else None
    return (isinstance(command, dict) and command.get('type') == 'go_to_room'
            and status.get('state') == 'running'
            and status.get('phase') == ROOM_WAITING_PHASE)


# Nach einem Halt durch einen Menschen bewegt sich nichts von selbst, bis ein
# neuer Auftrag laeuft (Gegenpruefung 22.12.2026): NOT-AUS, „Fahrt abbrechen“
# (vom_nutzer_beendet im Missionsstatus) oder Motoren, die laenger geschwiegen
# haben (Not-Halt am Geraet, _hwt_silence_tick). Eine Freigabe der Lage hebt
# die Sperre nicht auf: Dass Amadeus weiss, wo er ist, heisst nicht, dass er
# sich bewegen soll. Status: umsehen_gesperrt, umsehen_gesperrt_grund.
LOOK_AROUND_LOCK_TEXTS = {
    'notaus': 'NOT-AUS',
    'abbruch': 'Fahrt abgebrochen',
    'motoren_stumm': 'Motoren haben geschwiegen',
}


def order_number(status):
    """Nummer des juengsten Auftrags im Missionsstatus (None: nicht gemeldet)."""
    number = status.get('auftrag_nr') if isinstance(status, dict) else None
    return (number if isinstance(number, int) and not isinstance(number, bool)
            else None)


def look_around_step_checked(value, look_around_enabled):
    """Schalter allow_look_around_step beim Start pruefen."""
    if not isinstance(value, bool):
        raise ValueError('allow_look_around_step muss true oder false sein')
    if value and look_around_enabled is not True:
        raise ValueError(
            'allow_look_around_step:=true verlangt '
            'allow_look_around_unseen_rear:=true')
    return value


def look_around_step_values_valid(values):
    """Nur gerade vorwaerts, hoechstens mit der Grenze fuer blinde Bewegung."""
    return (_values_finite(values)
            and 0.0 <= values[0] <= LOOK_AROUND_BLIND_SPEED_MPS + 1e-9
            and all(abs(value) <= 1e-9 for value in values[1:]))


def look_around_kind(command):
    """Art eines gueltigen Umsehen-Befehls; None fuer einen Nullbefehl."""
    if command.linear.x > 1e-9:
        return LOOK_AROUND_FORWARD
    return LOOK_AROUND_TURN if abs(command.angular.z) > 1e-9 else None


def look_around_values_valid(values, max_angular_speed):
    """Nur reines Drehen: endlich, alle Anteile ausser angular.z hoechstens
    1e-9, |angular.z| hoechstens die Grenze."""
    if len(values) != 6 or not all(
            not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value) for value in values):
        return False
    if (isinstance(max_angular_speed, bool)
            or not isinstance(max_angular_speed, (int, float))
            or not math.isfinite(max_angular_speed)
            or max_angular_speed <= 0.0):
        return False
    linear_x, linear_y, linear_z, angular_x, angular_y, angular_z = values
    return (
        abs(linear_x) <= 1e-9
        and abs(linear_y) <= 1e-9
        and abs(linear_z) <= 1e-9
        and abs(angular_x) <= 1e-9
        and abs(angular_y) <= 1e-9
        and abs(angular_z) <= max_angular_speed
    )


def look_around_parameters_checked(
        value, allow_search, require_localization, require_near_field,
        room_without_near_field, allow_stage3_diagnostic=False):
    """Schalter allow_look_around_unseen_rear beim Start pruefen.

    true nur mit require_localization true, allow_localization_search false
    (der alte Suchmodus und das Umsehen schliessen sich aus) und entweder
    require_near_field true oder room_motion_without_near_field true (dann
    ersetzt der Laser die VL53 wie bei der Raumfahrt); dazu nicht mit der
    Stage-3-Diagnose (zwei Bewegungsquellen im Leerlauf). Sonst startet das
    Tor nicht. Mit false keine neue Bedingung.
    """
    if not isinstance(value, bool):
        raise ValueError(
            'allow_look_around_unseen_rear muss true oder false sein')
    if not value:
        return False
    if allow_search is not False:
        raise ValueError(
            'allow_look_around_unseen_rear:=true verlangt '
            'allow_localization_search:=false (alter Suchmodus und Umsehen '
            'schliessen sich aus)')
    if require_localization is not True:
        raise ValueError(
            'allow_look_around_unseen_rear:=true verlangt '
            'require_localization:=true')
    if require_near_field is not True and room_without_near_field is not True:
        raise ValueError(
            'allow_look_around_unseen_rear:=true verlangt '
            'require_near_field:=true oder '
            'room_motion_without_near_field:=true')
    if allow_stage3_diagnostic is not False:
        raise ValueError(
            'allow_look_around_unseen_rear:=true verlangt '
            'allow_stage3_motion_diagnostic:=false')
    return True


def look_around_limits_checked(
        max_angular, max_angle_deg, max_duration_s, max_drift_m, ring_m,
        ring_max_points, max_windows, max_total_angle_deg, min_pause_s):
    """Grenzen des Umsehens beim Start pruefen; Rueckgabe in rad.

    Die Heckecke laeuft beim Drehen in nie gesehenen Raum; ihr Tempo bleibt
    unter der bestaetigten Grenze fuer blinde Bewegung (0,05 m/s).
    """
    def positive(name, value):
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value <= 0.0):
            raise ValueError(f'{name} muss endlich und > 0 sein')
        return float(value)

    def count(name, value, minimum):
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValueError(f'{name} muss eine ganze Zahl >= {minimum} sein')
        return value

    max_angular = positive('look_around_max_angular', max_angular)
    if max_angular * LOOK_AROUND_REAR_CORNER_M > LOOK_AROUND_BLIND_SPEED_MPS + 1e-12:
        raise ValueError(
            'look_around_max_angular zu gross: die Heckecke liefe schneller '
            f'als {LOOK_AROUND_BLIND_SPEED_MPS:.2f} m/s in nie gesehenen Raum')
    max_angle_deg = positive('look_around_max_angle_deg', max_angle_deg)
    if max_angle_deg > 360.0:
        raise ValueError('look_around_max_angle_deg darf hoechstens 360 sein')
    max_total_angle_deg = positive(
        'look_around_max_total_angle_deg', max_total_angle_deg)
    return {
        'max_angular': max_angular,
        'max_angle_rad': math.radians(max_angle_deg),
        'max_duration_s': positive('look_around_max_duration_s', max_duration_s),
        'max_drift_m': positive('look_around_max_drift_m', max_drift_m),
        'ring_m': positive('look_around_ring_m', ring_m),
        'ring_max_points': count(
            'look_around_ring_max_points', ring_max_points, 0),
        'max_windows': count('look_around_max_windows', max_windows, 1),
        'max_total_angle_rad': math.radians(max_total_angle_deg),
        'min_pause_s': positive('look_around_min_pause_s', min_pause_s),
    }


def _fresh_at(stamp, now, timeout_s):
    return (stamp is not None and not isinstance(stamp, bool)
            and isinstance(stamp, (int, float)) and math.isfinite(stamp)
            and 0.0 <= now - stamp <= timeout_s)


def look_around_authorized(
        enabled, ready, ever_ready, localization_received_at, window_id,
        window_received_at, highest_window_id, consumed_window_id,
        active_window_id, windows_used, total_turned_rad, standing_since,
        last_window_ended_at, mission_status, mission_status_at,
        command_received_at, odom_received_at, ring_clear_at, started_at,
        turned_rad, drift_m, now, *, localization_timeout_s, window_timeout_s,
        status_timeout_s, command_timeout_s, odom_timeout_s, sensor_timeout_s,
        max_duration_s, max_angle_rad, max_drift_m, max_windows,
        max_total_angle_rad, min_pause_s, waiting_trip=False):
    """Alle neun Bedingungen des Umsehens zugleich (Entwurf 2.7).

    1. Schalter an; /localization/ready frisch und false.
    2. ever_ready: in diesem Lauf schon einmal freigegeben (vor der ersten
       Freigabe dreht das Tor nie).
    3. Budget je Verlust: hoechstens max_windows Fenster und
       max_total_angle_rad Gesamtdrehung seit der letzten Freigabe.
    4. Fenster-Nummer frisch, groesser null, groesser als jede verbrauchte und
       nicht kleiner als die hoechste je gesehene (jede Nummer einmal, nur
       aufsteigend; ein Waechter-Neustart beginnt bei 1 und bleibt gesperrt).
       Laeuft ein Fenster, gilt nur dessen Nummer.
    5. Pause: ein neues Fenster erst nach min_pause_s Stillstand laut /odom
       seit dem Ende des vorigen.
    6. Missionsstatus frisch, Zustand einer aus LOOK_AROUND_MISSION_STATES
       (nie running, nie fehlend oder unbekannt), cancel_pending genau False.
       Mit ``waiting_trip`` auch eine wartende Raumfahrt (room_trip_waiting).
    7. Befehl und Odometrie frisch.
    8. Plausibler Scan frisch und Drehbereich darin frei (ring_clear_at:
       Ring und gepolsterte Kontur, turn_area.turn_area_free).
    9. Budget des laufenden Fensters: Dauer, Gierwinkel und Weg.
    NOT-AUS und HWT-Waechter prueft der Aufrufer wie bei jedem Ausgang.
    """
    numbers = (now, localization_timeout_s, window_timeout_s,
               status_timeout_s, command_timeout_s, odom_timeout_s,
               sensor_timeout_s, max_duration_s, max_angle_rad, max_drift_m,
               max_total_angle_rad, min_pause_s, total_turned_rad,
               turned_rad, drift_m)
    if not all(not isinstance(value, bool) and isinstance(value, (int, float))
               and math.isfinite(value) for value in numbers):
        return False
    if any(value <= 0.0 for value in numbers[1:12]):
        return False
    counts = (window_id, highest_window_id, consumed_window_id, windows_used,
              max_windows)
    if not all(not isinstance(value, bool) and isinstance(value, int)
               and value >= 0 for value in counts):
        return False
    # 1. Schalter, Lokalisierung frisch und nicht bereit
    if enabled is not True or ready is not False:
        return False
    if not _fresh_at(localization_received_at, now, localization_timeout_s):
        return False
    # 2. nie vor der ersten Freigabe
    if ever_ready is not True:
        return False
    # 4. Fenster-Nummer
    if (window_id <= 0 or window_id <= consumed_window_id
            or window_id < highest_window_id
            or not _fresh_at(window_received_at, now, window_timeout_s)):
        return False
    active = active_window_id is not None
    if active and (active_window_id != window_id or started_at is None):
        return False
    if active:
        # 3. Budget je Verlust (laufendes Fenster zaehlt mit)
        if windows_used > max_windows or total_turned_rad > max_total_angle_rad:
            return False
        # 9. Budget des Fensters
        if not _fresh_at(started_at, now, max_duration_s):
            return False
        if turned_rad > max_angle_rad or drift_m > max_drift_m:
            return False
    else:
        # 3. ein neues Fenster nur mit Rest im Budget des Verlusts
        if windows_used >= max_windows or total_turned_rad >= max_total_angle_rad:
            return False
        # 5. Pause: Stillstand seit dem Ende des vorigen Fensters
        if standing_since is None or not math.isfinite(standing_since):
            return False
        since = standing_since
        if last_window_ended_at is not None:
            if not math.isfinite(last_window_ended_at):
                return False
            since = max(since, last_window_ended_at)
        if now - since < min_pause_s:
            return False
    # 6. Missionsstatus: Erlaubnisliste, kein Abbruch anhaengig
    if (not isinstance(mission_status, dict)
            or not isinstance(mission_status.get('state'), str)
            or not (mission_status.get('state') in LOOK_AROUND_MISSION_STATES
                    or (waiting_trip is True
                        and room_trip_waiting(mission_status)))
            or mission_status.get('cancel_pending') is not False
            or not _fresh_at(mission_status_at, now, status_timeout_s)):
        return False
    # 7. Befehl und Odometrie frisch
    if not (_fresh_at(command_received_at, now, command_timeout_s)
            and _fresh_at(odom_received_at, now, odom_timeout_s)):
        return False
    # 8. plausibler Scan mit freiem Drehbereich
    if not _fresh_at(ring_clear_at, now, sensor_timeout_s):
        return False
    return True


# ---------------------------------------------------------------------------
# Freikommen (Paket Freikommen, Commit F2, Entwurf Freikommen 3.2,
# Entscheidungen 4.1 bis 4.9): kurz gerade rueckwaerts auf der eigenen Spur.
# Eigener Eingang, eigene Spur (freikommen_spur), eigene Zaehler, die das Tor
# selbst fuehrt. Nur mit allow_freikommen (Vorgabe false); ohne den Schalter
# legt das Tor weder Parameter noch Themen noch Zustand an. Das Tor erzeugt
# nie einen Befehl: sein Ausgang ist der Eingang oder null.
# ---------------------------------------------------------------------------
FREIKOMMEN_MODE = 'freikommen'
# Bestaetigte Grenze 0,05 m/s (KONZEPT 10.15) in der Welt ohne Zuschlag
# (Entscheidung 2.3), fuer jeden Punkt des Gehaeuses: Steht ein Rad, laeuft
# die schnellste Ecke 1,362-mal so schnell wie das laufende Rad. Darum
# hoechstens freikommen_gleichlauf.FAHRT_MAX_MPS (ein Test haelt beide
# gleich): 0,036 m/s ergibt 55 Motor-U/min = 0,0359 m/s, Ecke hoechstens
# 0,0490 m/s. Bis zur Gegenpruefung F0 waren es 0,049 m/s (75 U/min; mit
# stehendem Rad Ecke 0,0668 m/s). Geprueft wird der Befehl.
FREIKOMMEN_MAX_RUECK_MPS = 0.036
# Zaehler (Entscheidung 4.3): zwei Rueckfahrten je Stelle, vier je Fahrt.
# Keine physikalische Herleitung, eine Entscheidung; vier begrenzen die blinde
# Rueckwaertsstrecke je Fahrt auf 1,6 m.
FREIKOMMEN_MAX_JE_FAHRT = 4
FREIKOMMEN_MAX_JE_STELLE = 2
# Eine Stelle: Startlagen zweier Rueckfahrten naeher als die gepolsterte
# Konturlaenge (0,42 m + 2 x 0,02 m). Erst eine Gehaeuselaenge weiter ist es
# eine andere Stelle; eine Rueckfahrt (hoechstens 0,40 m) verlaesst sie nie.
FREIKOMMEN_STELLE_M = (freikommen_spur.HECK_M + freikommen_spur.BUG_M
                       + 2.0 * freikommen_spur.RAND_M)
# Enger als AUTHORIZED_PHASES: erst nach angenommenem Ziel.
FREIKOMMEN_PHASE = 'fahre_zum_raum'
# Ruhe laut /odom vor einer Aktivierung (sechs Takte des Tors).
FREIKOMMEN_RUHE_MPS = 0.01
FREIKOMMEN_RUHE_RADPS = 0.03
FREIKOMMEN_RUHE_S = 0.3
# Odometrie: Luecke ueber sensor_timeout des EKF (ekf_hwt601_mapping.yaml)
# oder ein Sprung ueber 0,12 m/s x dt + 0,02 m leert die Spur; aelter als die
# Odometriefrist der Suche sperrt.
FREIKOMMEN_ODOM_LUECKE_S = 0.35
FREIKOMMEN_ODOM_ALTER_S = 0.5
FREIKOMMEN_SPRUNG_MPS = 0.12
FREIKOMMEN_SPRUNG_M = 0.02
# Kennung der Stetigkeit hoechstens fuenf Perioden alt (localization_contract).
FREIKOMMEN_STETIGKEIT_ALTER_S = CONTINUITY_EPOCH_MAX_AGE_S
# Nach dem Ende des Rueckwaertsbefehls bleibt der Modus, bis Amadeus steht,
# hoechstens so lange; der Ausgang ist dann null.
FREIKOMMEN_AUSLAUF_S = 1.0
# Grenzen je Rueckfahrt, die das Tor selbst durchsetzt (seit der
# Gegenpruefung; der Entwurf E4 liess den Fortschritt nur den Knoten pruefen):
# Hinter Amadeus sieht der Laser nichts, das Ausbleiben von Fortschritt ist
# die einzige Erkennung eines Hindernisses dahinter. Der Knoten prueft das
# mit seiner Frist ohne_fortschritt_s (hoechstens 3,0 s, Entwurf 3.3); das Tor
# haelt dieselbe Obergrenze fuer JEDEN Sender des Eingangs, mit 0,5 s Spiel,
# damit der Knoten zuerst und mit eigenem Grund endet. Fortschritt: halbes
# Spurraster laut /odom (wie der Knoten).
FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S = 3.0
FREIKOMMEN_OHNE_FORTSCHRITT_S = FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S + 0.5
FREIKOMMEN_FORTSCHRITT_M = freikommen_spur.PUNKT_ABSTAND_M / 2.0
# Frist je Aktivierung: zulaessiger Weg mit dem hoechsten Tempo des Eingangs
# plus die Frist ohne Fortschritt (Anlauf) plus dieselbe Reserve wie der
# Knoten (ZEIT_RESERVE_S 1,5 s). Bei 0,40 m rund 16,1 s, unter time_allowance
# 18 s des Baums.
FREIKOMMEN_FRIST_RESERVE_S = 1.5
# Haltebereich StopVorne des Kollisionsmonitors (kollisionsmonitor_raumfahrt.
# yaml, points und max_points; ein Vertragstest liest die Datei): Liegen dort
# mehr als 3 Laserpunkte, gibt es keine Rueckfahrt (Entscheidung 4.9).
FREIKOMMEN_HALTEBEREICH = ((0.43, 0.25), (0.43, -0.25), (0.31, -0.25),
                           (0.31, 0.25))
FREIKOMMEN_HALT_MEHR_ALS = 3
# Paket Annaeherung (Parameter freikommen_annaeherung, KONZEPT 10.44): Dort hat
# der Kollisionsmonitor keinen Haltebereich vor der Kontur; eine gerade
# Rueckfahrt laesst er zu, solange hinter Amadeus frei ist (Kontur vom Knoten
# monitor_kontur). Nur mit mehr als 3 Punkten im Gehaeuse selbst haelt sein
# fester Bereich StopKontur alles an (kollisionsmonitor_annaeherung_zurueck.yaml,
# ein Vertragstest vergleicht); dann gibt es auch hier keine Rueckfahrt.
FREIKOMMEN_KOERPER = (
    (freikommen_spur.BUG_M, freikommen_spur.HALBE_BREITE_M),
    (freikommen_spur.BUG_M, -freikommen_spur.HALBE_BREITE_M),
    (-freikommen_spur.HECK_M, -freikommen_spur.HALBE_BREITE_M),
    (-freikommen_spur.HECK_M, freikommen_spur.HALBE_BREITE_M))
# Der Monitor prueft im Paket gegen die Kontur, die monitor_kontur schickt: die
# volle, ausser bei gerader Rueckfahrt. Faellt der Knoten aus, bliebe die
# letzte gueltig, schlimmstenfalls die der Rueckfahrt ohne den Bereich vorn;
# kaeme bei ihm keine an, pruefte er gar nichts, und sein fester Bereich haelt
# hier erst am Gehaeuse. Darum gilt, was der Monitor selbst meldet: Bei jedem
# Fahrbefehl (das Tor sendet auch im Stand mit 20 Hz) schickt er die Kontur,
# gegen die er eben geprueft hat (visualize). Vorwaerts und drehen geht nur,
# solange das frisch die volle ist (zehn Perioden Spiel).
FREIKOMMEN_KONTUR_THEMA = '/kollisionsmonitor_sicht'
FREIKOMMEN_KONTUR_ALTER_S = 0.5
FREIKOMMEN_STAND_SCHEMA = 'fahrtor_freikommen.v1'
FREIKOMMEN_STAND_PERIODE_S = 0.2
# Anlauf-Sicherung (KONZEPT 10.19 Befund, 10.20 b; freikommen_gleichlauf):
# Raddrehung von den Radsensoren, mit Antrieb aus base_hardware, ohne Antrieb
# aus dem Encoderleser (raumfahrt_basis.launch.py, beide nav_msgs/Odometry,
# linear.x = (links + rechts) / 2, angular.z = (rechts - links) / Spurweite,
# vorwaerts positiv). Fest, kein Parameter (wie im HWT-Waechter).
FREIKOMMEN_RAD_THEMA = '/fusion/hwt601/wheel_odom_raw'
# Aelter ist die Raddrehung unbekannt: keine Rueckfahrt (raeder_alt). Fuenf
# Perioden der Radsensoren (20 Hz); base_hardware selbst veroeffentlicht nach
# 0,18 s ohne gueltiges Encoderpaar keine Odometrie mehr
# (encoder_stale_timeout_s in raumfahrt_basis.launch.py).
FREIKOMMEN_RAD_ALTER_S = 0.25
# Sperrgruende im Stand (Feld sperrgrund), in der Rangfolge der Pruefung.
FREIKOMMEN_SPERRGRUENDE = (
    'not_aus', 'kreisel', 'tf', 'status_alt', 'fahrt', 'lage', 'stetigkeit',
    'laser', 'haltebereich_belegt', 'nahbereich', 'odom_alt', 'konflikt',
    'kein_stillstand', 'versuche_fahrt', 'versuche_stelle',
    freikommen_spur.GRUND_KEINE_SPUR, freikommen_spur.GRUND_SPUR_ZU_ALT,
    freikommen_spur.GRUND_SPUR_ZU_KURZ, freikommen_spur.GRUND_LAGE_UNGUELTIG,
    'befehl_ungueltig', 'weg', 'abweichung', 'odom_luecke', 'rueckwaerts',
    'fehler', 'zeit', 'ohne_fortschritt',
    # Anlauf-Sicherung (KONZEPT 10.20 b)
    'raeder_alt', freikommen_gleichlauf.GRUND_ANLAUF,
    freikommen_gleichlauf.GRUND_GLEICHLAUF, freikommen_gleichlauf.GRUND_TEMPO,
    freikommen_spur.GRUND_ECKE)


def freikommen_checked(value, require_localization, allow_explore,
                       allow_search, allow_stage3, require_near_field,
                       room_without_near_field):
    """Schalter allow_freikommen beim Start pruefen (sonst startet das Tor nicht).

    true nur mit require_localization true (Freikommen nur mit bestaetigter
    Lage, Entscheidung 4.6), nicht mit Erkundung, altem Suchmodus oder
    Stage-3-Diagnose (andere Bewegungsquellen ohne Fahrt) und nur, wenn
    Raumfahrten ueberhaupt fahren koennen (VL53 Pflicht oder Raumfahrt ohne
    Nahbereich). Mit false keine neue Bedingung.
    """
    if not isinstance(value, bool):
        raise ValueError('allow_freikommen muss true oder false sein')
    if not value:
        return False
    if require_localization is not True:
        raise ValueError(
            'allow_freikommen:=true verlangt require_localization:=true')
    if allow_explore is not False:
        raise ValueError(
            'allow_freikommen:=true verlangt allow_explore_mission:=false')
    if allow_search is not False:
        raise ValueError(
            'allow_freikommen:=true verlangt allow_localization_search:=false')
    if allow_stage3 is not False:
        raise ValueError(
            'allow_freikommen:=true verlangt '
            'allow_stage3_motion_diagnostic:=false')
    if require_near_field is not True and room_without_near_field is not True:
        raise ValueError(
            'allow_freikommen:=true verlangt require_near_field:=true oder '
            'room_motion_without_near_field:=true')
    return True


def freikommen_annaeherung_checked(value, allow_freikommen, gebogen):
    """Schalter freikommen_annaeherung beim Start pruefen (sonst kein Start).

    true nur mit allow_freikommen true und ohne die gebogene Rueckfahrt (deren
    Regeln rechnen mit dem Haltebereich StopVorne). Mit false keine neue
    Bedingung.
    """
    if not isinstance(value, bool):
        raise ValueError('freikommen_annaeherung muss true oder false sein')
    if not value:
        return False
    if allow_freikommen is not True:
        raise ValueError(
            'freikommen_annaeherung:=true verlangt allow_freikommen:=true')
    if gebogen is not False:
        raise ValueError(
            'freikommen_annaeherung:=true verlangt allow_freikommen_gebogen:=false')
    return True


def kontur_ist_voll(punkte):
    """Ist das die volle gepolsterte Kontur (monitor_kontur.VOLL_PUNKTE)?"""
    voll = kontur_punkte(MONITOR_VOLL_PUNKTE)
    try:
        werte = [(float(p[0]), float(p[1])) for p in punkte]
    except (TypeError, ValueError, IndexError):
        return False
    return (len(werte) == len(voll)
            and all(abs(a - c) <= 1e-3 and abs(b - d) <= 1e-3
                    for (a, b), (c, d) in zip(werte, voll)))


# HWT-Sperre ohne Erkunder loesen (Raumfahrt, KONZEPT 10.22, 14.12.2026).
# Nach einem HOLD der HWT-Pruefung bleibt _hwt_resume_pending gesetzt, bis
# der Erkunder RESUME meldet (_on_explore_status). In der Raumfahrt laeuft
# kein Erkunder: das Tor blieb bis zum Neustart zu (K-6n, Lauf 1). Mit
# hwt_release_without_explorer:=true loest das Tor die Sperre selbst, wenn
# HWT_FREIGABE_RUHE_S lang ununterbrochen gilt: Quellen gesund (HEALTHY,
# kein verriegelter Fehler), Missionsdienst frisch und ohne laufenden
# Auftrag (Zustand idle, success, failed oder canceled wie beim Umsehen,
# kein Abbruch anhaengig; nach einer Fahrt bleibt der letzte Auftrag im
# Status stehen), auf keinem Eingang (Nav2, Umsehen, alte Suche,
# Freikommen, Stage 3) ein frischer Befehl ungleich null, letzte
# Radmessung frisch, gueltig und in Ruhe. Danach gilt nur ein Befehl nach
# der Freigabe (_hwt_resume_at), und ein angebotenes oder laufendes
# Umsehen-Fenster ist verbraucht; eine unterbrochene Fahrt laeuft nicht
# weiter, die naechste braucht einen neuen Auftrag. NOT-AUS, Lage, TF und
# alle anderen Bedingungen der Fahrt bleiben unveraendert.
HWT_FREIGABE_RUHE_S = 1.0
HWT_FREIGABE_RAD_ALTER_S = 0.5
HWT_FREIGABE_RUHE_MPS = 0.01
HWT_FREIGABE_RUHE_RADPS = 0.03
HWT_FREIGABE_GRUND = 'awaiting_idle_at_rest'
# Missionsdienst ohne laufenden Auftrag: wie beim Umsehen (Bedingung 6)
HWT_FREIGABE_MISSION_STATES = LOOK_AROUND_MISSION_STATES


def hwt_release_checked(value, allow_explore, allow_search, allow_stage3):
    """Schalter hwt_release_without_explorer beim Start pruefen.

    true nur ohne Erkunder (dort gilt HOLD/RESUME), ohne alten Suchmodus
    (sein Pfad prueft _hwt_resume_at nicht) und ohne Stage-3-Diagnose
    (dort gilt die LAB-Bestaetigung). Mit false keine neue Bedingung.
    """
    if not isinstance(value, bool):
        raise ValueError('hwt_release_without_explorer muss true oder false sein')
    if not value:
        return False
    if allow_explore is not False:
        raise ValueError(
            'hwt_release_without_explorer:=true verlangt allow_explore_mission:=false')
    if allow_search is not False:
        raise ValueError(
            'hwt_release_without_explorer:=true verlangt '
            'allow_localization_search:=false')
    if allow_stage3 is not False:
        raise ValueError(
            'hwt_release_without_explorer:=true verlangt '
            'allow_stage3_motion_diagnostic:=false')
    return True


def hwt_wheels_at_rest(health, now):
    """Letzte Radmessung frisch, gueltig und in Ruhe (wie FREIKOMMEN_RUHE).

    Das Alter zaehlt ab einer Zeit, die unter dem Lock der Pruefung gelesen
    ist (wie Hwt601FusionHealth._source_failure): Der Takt nimmt ``now`` vor
    dem Abholen der Radmessung, und ohne Antrieb schreibt der Rad-Callback
    parallel; eine Messung nach ``now`` ist frisch, nicht ungueltig.
    """
    with health.lock:
        jetzt = max(now, time.monotonic())
        sample = health.samples.get('wheel')
        twist = health.sample_details.get('wheel', {}).get('twist')
    if not isinstance(sample, tuple) or len(sample) < 4 or sample[3] is not True:
        return False
    received = sample[1]
    if (type(received) not in (int, float) or not math.isfinite(received)
            or not 0.0 <= jetzt - received <= HWT_FREIGABE_RAD_ALTER_S):
        return False
    if not (isinstance(twist, list) and len(twist) == 6 and all(
            type(v) in (int, float) and math.isfinite(v) for v in twist)):
        return False
    return (math.hypot(twist[0], twist[1]) <= HWT_FREIGABE_RUHE_MPS
            and abs(twist[5]) <= HWT_FREIGABE_RUHE_RADPS)


def _hwt_release_input_busy(command, command_time, now, timeout):
    """Frischer Befehl ungleich null (unlesbar zaehlt als belegt)."""
    if command is None or command_time is None:
        return False
    if type(command_time) not in (int, float) or not math.isfinite(command_time):
        return True
    if not 0.0 <= now - command_time <= timeout:
        return False
    try:
        values = (command.linear.x, command.linear.y, command.linear.z,
                  command.angular.x, command.angular.y, command.angular.z)
    except AttributeError:
        return True
    return any(value != 0.0 for value in values)


def _hwt_waiting_trip(gate, status):
    """Wartende Raumfahrt, deren Sperre sich loesen darf (hwt_selbstheilung).

    In der Phase „wartet“ laesst das Tor keinen Fahrbefehl durch. Bliebe die
    Sperre dort stehen, bis die Fahrt weitergeht, kaeme eine Fahrt mit
    verlorenem Standort nie frei: Sie geht erst mit Standort weiter, und die
    Schritte der Standortsuche brauchen ein offenes Tor. Nach langem
    Schweigen der Motoren bleibt es beim neuen Auftrag.
    """
    return (getattr(gate, '_hwt_selbstheilung', False) is True
            and getattr(gate, '_hwt_neuer_auftrag', False) is False
            and room_trip_waiting(status))


def hwt_release_without_explorer_ready(gate, now, health_status):
    """Alle Bedingungen der Freigabe in diesem Takt (die Dauer zaehlt das Tor)."""
    if getattr(gate, '_hwt_release_without_explorer', False) is not True:
        return False
    if getattr(gate, '_hwt_resume_pending', False) is not True:
        return False
    if (not isinstance(health_status, dict)
            or health_status.get('recovery_state') != 'HEALTHY'
            or health_status.get('latched_fault') is not None
            or health_status.get('sources_ready') is not True):
        return False
    status = gate._status
    if (not isinstance(status, dict)
            or not (status.get('state') in HWT_FREIGABE_MISSION_STATES
                    or _hwt_waiting_trip(gate, status))
            or status.get('cancel_pending') is not False
            or not 0.0 <= now - gate._status_time <= gate._status_timeout):
        return False
    # Kein Eingang darf frisch etwas ungleich null verlangen: Nav2, Umsehen,
    # alte Suche, Freikommen, Stage 3 (fehlende Eingaenge zaehlen als still).
    for command_name, time_name in (
            ('_command', '_command_time'),
            ('_look_around_command', '_look_around_command_time'),
            ('_search_command', '_search_command_time'),
            ('_freikommen_command', '_freikommen_command_time'),
            ('_stage3_command', '_stage3_command_time')):
        if _hwt_release_input_busy(getattr(gate, command_name, None),
                                   getattr(gate, time_name, None),
                                   now, gate._command_timeout):
            return False
    guard = getattr(gate, '_hwt_guard', None)
    if guard is None:
        return False
    return hwt_wheels_at_rest(guard.health, now)


# Selbstheilung (KONZEPT 10.42, 21.12.2026), Parameter hwt_selbstheilung. Zwei
# Dinge aendern sich gegenueber 10.22 (Vorgabe false: nichts):
# 1. Die Pruefung verriegelt nach einer Unterbrechung nicht mehr bis zum
#    Neustart (Hwt601FusionHealth self_healing), und das Tor holt mit Antrieb
#    vor jeder Entscheidung die neueste Messung selbst ab
#    (prefer_latest_wheel, wie beim Kartieren der alten Hauptlinie). In K-6v
#    lag die Radmessung vor, kam im einzigen Faden des Tores aber zu spaet an
#    die Reihe; daraus wurden 13 gescheiterte Fahrten und drei Neustarts.
# 2. Eine laufende Raumfahrt geht nach der Heilung von selbst weiter, wenn
#    HWT_WEITERFAHRT_RUHE_S lang ununterbrochen gilt: Quellen gesund
#    (HEALTHY), Raumfahrt laeuft und ist frisch gemeldet, kein Abbruch
#    anhaengig, NOT-AUS frei, Lage freigegeben, Raeder in Ruhe. Auch hier
#    zaehlt danach nur ein Befehl nach der Freigabe (_hwt_resume_at). Ein
#    NOT-AUS, ein Abbruch in der App oder ein Verlust der Lage beendet die
#    Fahrt wie bisher im Missionsdienst; dann gilt wieder der Weg nach 10.22.
#    Ausnahme: Kam waehrend des Halts laenger als HWT_WEITERFAHRT_RADLUECKE_S
#    keine Radmessung, haben die Motoren so lange nicht geantwortet. Das kann
#    ein Mensch gewesen sein (Not-Aus-Schalter, Motorsperre, Stecker), und
#    wer ihn wieder loest, rechnet nicht damit, dass Amadeus von selbst
#    losfaehrt. Dann geht diese Fahrt nicht weiter; erst ein neuer Auftrag
#    faehrt (_hwt_neuer_auftrag, im Status selbstheilung.neuer_auftrag_noetig).
#    3 s: Ein verspaetetes oder verlorenes Telegramm und ein neu geoeffneter
#    Anschluss dauern kuerzer; druecken, wieder loesen und weggehen laenger.
#    Aus demselben Grund ruht danach auch das Umsehen (LOOK_AROUND_LOCK_TEXTS).
#    Das gilt auch, wenn die Motoren schon beim Start schweigen (Zustand
#    STARTUP): Dann meldet base_hardware, wie lange er sie nicht erreicht.
# 3. In einer wartenden Raumfahrt loest sich die Sperre wie ohne Auftrag
#    (_hwt_waiting_trip).
HWT_WEITERFAHRT_RUHE_S = 0.3
HWT_WEITERFAHRT_RADLUECKE_S = 3.0


def hwt_silent_too_long(health_status):
    """Haben die Motoren laenger geschwiegen, als eine Fahrt es vertraegt?"""
    luecke = health_status['selbstheilung'].get('radluecke_s')
    return (isinstance(luecke, bool) or not isinstance(luecke, (int, float))
            or not luecke <= HWT_WEITERFAHRT_RADLUECKE_S)


def hwt_healing_checked(value, require_hwt, release_without_explorer):
    """Schalter hwt_selbstheilung beim Start pruefen.

    true nur mit der HWT-Pruefung und mit der Freigabe ohne Erkunder: Deren
    eigene Bedingungen (kein Erkunder, keine alte Suche, keine
    Stage-3-Diagnose) gelten damit auch hier.
    """
    if not isinstance(value, bool):
        raise ValueError('hwt_selbstheilung muss true oder false sein')
    if not value:
        return False
    if require_hwt is not True:
        raise ValueError(
            'hwt_selbstheilung:=true verlangt require_hwt601_fusion:=true')
    if release_without_explorer is not True:
        raise ValueError(
            'hwt_selbstheilung:=true verlangt hwt_release_without_explorer:=true')
    return True


def _hwt_health_released(health_status):
    """Quellen gesund und nichts verriegelt (Stand dieses Takts)."""
    return (isinstance(health_status, dict)
            and health_status.get('recovery_state') == 'HEALTHY'
            and health_status.get('latched_fault') is None
            and health_status.get('sources_ready') is True)


def hwt_running_trip_release_ready(gate, now, health_status):
    """Alle Bedingungen, um eine laufende Raumfahrt fortzusetzen (ein Takt)."""
    if getattr(gate, '_hwt_selbstheilung', False) is not True:
        return False
    if getattr(gate, '_hwt_resume_pending', False) is not True:
        return False
    if getattr(gate, '_hwt_neuer_auftrag', False) is not False:
        return False
    if not _hwt_health_released(health_status):
        return False
    status = gate._status
    if (not room_motion_authorized(status)
            or status.get('cancel_pending') is not False
            or not 0.0 <= now - gate._status_time <= gate._status_timeout):
        return False
    if not estop_motion_authorized(gate._estop_clear, gate._estop_time, now,
                                   gate._estop_timeout):
        return False
    if not localization_motion_authorized(
            gate._require_localization, gate._localization_ready,
            gate._localization_time, now, gate._localization_timeout):
        return False
    guard = getattr(gate, '_hwt_guard', None)
    return guard is not None and hwt_wheels_at_rest(guard.health, now)


def _values_finite(values):
    return len(values) == 6 and all(
        not isinstance(value, bool) and isinstance(value, (int, float))
        and math.isfinite(value) for value in values)


# ---------------------------------------------------------------------------
# Freikommen gebogen (Commit G2, docs/handkartierung/ENTWURF_GEBOGEN.md 3 und
# 4): die eben gefahrene Bewegung rueckwaerts rueckgaengig machen, auch Boegen
# und Drehen auf der Stelle. Unterschalter allow_freikommen_gebogen (Vorgabe
# false, nur mit allow_freikommen). Regel: freikommen_weg (G1, G1b). Der
# Knoten fragt an, das Tor friert den Weg ein und veroeffentlicht ihn, der
# Knoten folgt; das Tor prueft jeden Befehl und jede Odometrie gegen den Weg
# und erzeugt nie einen Befehl. Mit false legt das Tor nichts davon an.
# ---------------------------------------------------------------------------
FREIKOMMEN_GEBOGEN_STAND_SCHEMA = 'fahrtor_freikommen.v2'
FREIKOMMEN_ANFRAGE_SCHEMA = 'freikommen_anfrage.v1'
# Feste Themen (kein Parameter, wie FREIKOMMEN_RAD_THEMA).
FREIKOMMEN_ANFRAGE_THEMA = '/fahrtor/freikommen_anfrage'
FREIKOMMEN_WEG_THEMA = '/fahrtor/freikommen_weg'
# So lange nach dem Einfrieren muss der erste Befehl kommen: Der Knoten liest
# den Weg (dauerhaft, Tiefe 1) und sendet im naechsten Takt (20 Hz).
FREIKOMMEN_WEG_BEREIT_S = 1.0
# Eingang: Gehaeusetempo hoechstens V_K; beim Drehen auf der Stelle
# |w| hoechstens V_K / Abstand der Bugecke (0,127 rad/s).
FREIKOMMEN_GEBOGEN_MAX_W = freikommen_weg.V_K / freikommen_weg.R_BUG_M
# Gruende, die es nur mit dem Unterschalter gibt (Stand sperrgrund).
FREIKOMMEN_GEBOGEN_GRUENDE = (
    'keine_anfrage', 'weg_verfallen', freikommen_weg.GRUND_LAGE_NEBEN_SPUR,
    freikommen_weg.GRUND_HAND, freikommen_weg.GRUND_RAEDER_FEHLEN,
    freikommen_weg.GRUND_UMKEHR, freikommen_weg.GRUND_RAMPE,
    freikommen_weg.GRUND_RICHTUNG, freikommen_weg.GRUND_VORSCHAU,
    freikommen_weg.GRUND_RAD_ZU_SCHNELL,
    # Laser im Weg (Commit G3)
    freikommen_weg.GRUND_WEG_BELEGT)


def freikommen_gebogen_checked(value, allow_freikommen):
    """Unterschalter allow_freikommen_gebogen beim Start pruefen.

    true nur mit allow_freikommen true (dieselben Bedingungen: bestaetigte
    Lage, keine andere Bewegungsquelle). Mit false keine neue Bedingung.
    """
    if not isinstance(value, bool):
        raise ValueError('allow_freikommen_gebogen muss true oder false sein')
    if not value:
        return False
    if allow_freikommen is not True:
        raise ValueError(
            'allow_freikommen_gebogen:=true verlangt allow_freikommen:=true')
    return True


def freikommen_gebogen_values_valid(values):
    """Rueckwaerts mit Drehung: -V_K <= v <= 0, |w| <= MAX_W, sonst null.

    Gehaeusetempo, Grenze je Rad, Rampe, Richtung und Vorschau prueft das Tor
    danach gegen den eingefrorenen Weg (freikommen_weg.befehl_grund).
    """
    if not _values_finite(values):
        return False
    linear_x, angular_z = values[0], values[5]
    return (-freikommen_weg.V_K - 1e-9 <= linear_x <= 1e-9
            and abs(angular_z) <= FREIKOMMEN_GEBOGEN_MAX_W + 1e-9
            and all(abs(value) <= 1e-9 for value in values[1:5]))


def freikommen_anfrage_lesen(text):
    """Anfrage des Knotens: ganze Zahl 1 bis 2^31-1 oder None (fail-closed)."""
    if not isinstance(text, str) or len(text) > 256:
        return None
    try:
        anfrage = json.loads(text)
    except (ValueError, TypeError):
        return None
    if (not isinstance(anfrage, dict)
            or anfrage.get('schema') != FREIKOMMEN_ANFRAGE_SCHEMA):
        return None
    nummer = anfrage.get('anfrage')
    if (isinstance(nummer, bool) or not isinstance(nummer, int)
            or not 1 <= nummer <= 2 ** 31 - 1):
        return None
    return nummer


def freikommen_values_valid(values, hoechstens_mps=FREIKOMMEN_MAX_RUECK_MPS):
    """Nur gerade rueckwaerts: -hoechstens <= v <= 0, alle anderen Anteile 0."""
    if not _values_finite(values):
        return False
    linear_x = values[0]
    return (-hoechstens_mps - 1e-9 <= linear_x <= 1e-9
            and all(abs(value) <= 1e-9 for value in values[1:]))


def nav_values_forward_only(values):
    """Nav2-Befehl ohne Rueckwaertsanteil (nur mit allow_freikommen angewandt)."""
    return _values_finite(values) and values[0] >= -1e-9


def freikommen_near_field_waived(room_switch, require_near_field, scan_at,
                                 now, timeout_s):
    """Rueckfahrt ohne VL53: dieselben zwei Schluessel und derselbe frische,
    plausible Laser wie bei der Raumfahrt (room_near_field_waiver_authorized)."""
    return (
        room_switch is True
        and require_near_field is False
        and _fresh_at(scan_at, now, timeout_s)
        and math.isfinite(timeout_s) and timeout_s > 0.0)


def stetigkeit_gueltig(kennung, empfangen_at, spur_kennung, now,
                       alter_s=FREIKOMMEN_STETIGKEIT_ALTER_S):
    """Kennung frisch, nicht leer und gleich der Kennung der Spur."""
    current = decode_continuity_epoch(kennung)
    return (
        current is not None
        and _fresh_at(empfangen_at, now, alter_s)
        and decode_continuity_epoch(spur_kennung) == current)


def freikommen_room_status(status):
    """Laufende Raumfahrt in fahre_zum_raum, kein Abbruch angefordert."""
    if not isinstance(status, dict):
        return False
    command = status.get('active_command')
    return (
        status.get('state') == 'running'
        and status.get('phase') == FREIKOMMEN_PHASE
        and isinstance(command, dict)
        and command.get('type') == 'go_to_room'
        and status.get('cancel_pending') is False)


def fahrt_beendet(status):
    """Empfangener Status ohne laufende Raumfahrt: Ende der Fahrt (Zaehler 0)."""
    if not isinstance(status, dict):
        return False
    command = status.get('active_command')
    return not (
        status.get('state') == 'running'
        and isinstance(command, dict)
        and command.get('type') == 'go_to_room')


def freikommen_sperrgrund(*, estop_clear, hwt_ready, tf_ready, status,
                          status_fresh, localization_ok, stetigkeit_ok,
                          near_field_ok, scan_ok, halt_punkte, odom_ok,
                          raeder_ok):
    """Erster Grund, aus dem keine Rueckfahrt durchgeht; leer: alles frei.

    Rangfolge (Entscheidung 3.9): jeder Haltegrund (NOT-AUS, HWT-Waechter,
    TF, veraltete Eingaenge) zuerst, dann Fahrt, Lage, Stetigkeit, Laser und
    Haltebereich, Nahbereich, Odometrie, Raddrehung (Anlauf-Sicherung).
    """
    if estop_clear is not True:
        return 'not_aus'
    if hwt_ready is not True:
        return 'kreisel'
    if tf_ready is not True:
        return 'tf'
    if status_fresh is not True:
        return 'status_alt'
    if not freikommen_room_status(status):
        return 'fahrt'
    if localization_ok is not True:
        return 'lage'
    if stetigkeit_ok is not True:
        return 'stetigkeit'
    if scan_ok is not True or isinstance(halt_punkte, bool) or not isinstance(
            halt_punkte, int) or halt_punkte < 0:
        return 'laser'
    if halt_punkte > FREIKOMMEN_HALT_MEHR_ALS:
        return 'haltebereich_belegt'
    if near_field_ok is not True:
        return 'nahbereich'
    if odom_ok is not True:
        return 'odom_alt'
    if raeder_ok is not True:
        return 'raeder_alt'
    return ''


def freikommen_authorized(**kwargs):
    """Alle Bedingungen der Rueckfahrt zugleich (freikommen_sperrgrund leer)."""
    return freikommen_sperrgrund(**kwargs) == ''


def freikommen_frist_s(zulaessig_m, tempo_mps=FREIKOMMEN_MAX_RUECK_MPS):
    """Hoechste Dauer einer Aktivierung (FREIKOMMEN_FRIST_RESERVE_S)."""
    return (float(zulaessig_m) / tempo_mps
            + FREIKOMMEN_OHNE_FORTSCHRITT_S + FREIKOMMEN_FRIST_RESERVE_S)


def freikommen_lauf_sperrgrund(now, aktiv_seit, zulaessig_m, fortschritt_at,
                               tempo_mps=FREIKOMMEN_MAX_RUECK_MPS):
    """Grenzen einer laufenden Rueckfahrt: Frist und Fortschritt; leer: frei.

    Nicht endliche oder fehlende Zeiten sperren (fail-closed).
    """
    werte = (now, aktiv_seit, zulaessig_m, fortschritt_at)
    if any(isinstance(w, bool) or not isinstance(w, (int, float))
           or not math.isfinite(w) for w in werte):
        return 'zeit'
    if now - aktiv_seit > freikommen_frist_s(zulaessig_m, tempo_mps):
        return 'zeit'
    if now - fortschritt_at > FREIKOMMEN_OHNE_FORTSCHRITT_S:
        return 'ohne_fortschritt'
    return ''


def freikommen_stelle_belegt(starts, x, y):
    """So viele Rueckfahrten dieser Fahrt begannen an dieser Stelle."""
    return sum(1 for sx, sy in starts
               if math.hypot(x - sx, y - sy) < FREIKOMMEN_STELLE_M)


def freikommen_aktivierung_sperrgrund(standing_since, now, nav_conflict,
                                      rueckfahrten, starts, x, y):
    """Zusaetzlich zur Aktivierung: Stillstand, kein Reglerbefehl, Zaehler."""
    if nav_conflict:
        return 'konflikt'
    if (standing_since is None or not _fresh_at(standing_since, now, math.inf)
            or now - standing_since < FREIKOMMEN_RUHE_S):
        return 'kein_stillstand'
    if (isinstance(rueckfahrten, bool) or not isinstance(rueckfahrten, int)
            or rueckfahrten >= FREIKOMMEN_MAX_JE_FAHRT):
        return 'versuche_fahrt'
    if freikommen_stelle_belegt(starts, x, y) >= FREIKOMMEN_MAX_JE_STELLE:
        return 'versuche_stelle'
    return ''


def haltebereich_punkte(ranges, angle_min, angle_increment, range_min,
                        range_max, laser_pose,
                        polygon=FREIKOMMEN_HALTEBEREICH):
    """Laserpunkte, die der Kollisionsmonitor im Haltebereich zaehlen wuerde.

    Wie die Scan-Quelle des Monitors: jeder endliche Strahl in
    [range_min, range_max], per Lage des Lasers nach base_link, Punkt im
    Polygon wie Polygon::isPointInside (turn_area.inside_polygon). Nur
    Strahlen, die das Polygon erreichen koennen, werden umgerechnet.
    """
    (lx, ly, _lz), q = turn_area.laser_transform(laser_pose)
    reach = max(math.hypot(px - lx, py - ly) for px, py in polygon)
    scale = turn_area._smallest_horizontal_scale(q)
    limit = reach / scale + 1e-6 if scale > 1e-6 else math.inf
    r_min, r_max = float(range_min), float(range_max)
    start, step = float(angle_min), float(angle_increment)
    count = 0
    for index, value in enumerate(ranges):
        r = float(value)
        if not (math.isfinite(r) and r_min <= r <= r_max) or r > limit:
            continue
        angle = start + index * step
        ux, uy, _ = turn_area.rotate(q, (math.cos(angle), math.sin(angle), 0.0))
        if turn_area.inside_polygon(lx + r * ux, ly + r * uy, polygon):
            count += 1
    return count


def scan_punkte_base(ranges, angle_min, angle_increment, range_min,
                     range_max, laser_pose, reichweite_m):
    """Laserpunkte (x, y) in base_link bis etwa reichweite_m (Commit G3).

    Wie haltebereich_punkte: jeder endliche Strahl in [range_min, range_max],
    per Lage des Lasers nach base_link. Strahlen, die laenger sind, als
    reichweite_m plus der Abstand des Lasers zu base_link (geteilt durch die
    kleinste Bodenprojektion) es zulassen, werden nicht umgerechnet; nur sie
    fehlen, kein kuerzerer.
    """
    (lx, ly, _lz), q = turn_area.laser_transform(laser_pose)
    scale = turn_area._smallest_horizontal_scale(q)
    limit = ((float(reichweite_m) + math.hypot(lx, ly)) / scale + 1e-6
             if scale > 1e-6 else math.inf)
    r_min, r_max = float(range_min), float(range_max)
    start, step = float(angle_min), float(angle_increment)
    punkte = []
    for index, value in enumerate(ranges):
        r = float(value)
        if not (math.isfinite(r) and r_min <= r <= r_max) or r > limit:
            continue
        angle = start + index * step
        ux, uy, _ = turn_area.rotate(q, (math.cos(angle), math.sin(angle), 0.0))
        punkte.append((lx + r * ux, ly + r * uy))
    return punkte


def _yaw_of(orientation):
    return math.atan2(
        2.0 * (orientation.w * orientation.z + orientation.x * orientation.y),
        1.0 - 2.0 * (orientation.y * orientation.y
                     + orientation.z * orientation.z))


def _angle_between(left, right):
    return abs(math.atan2(math.sin(left - right), math.cos(left - right)))


def _null_ausgeben(gate):
    """Ausgang null. Mit Unterschalter allow_freikommen_gebogen auch Bezug der
    Rampe des naechsten Befehls (Befund der Gegenpruefung vom 15.12.2026: eine
    Null aus einem anderen Rueckruf zaehlte nicht, der naechste Befehl einer
    laufenden gebogenen Rueckfahrt sprang ungeprueft auf das alte Tempo; jetzt
    endet sie dann mit rampe). Modulfunktion, weil Tests Rueckrufe auch mit
    einem Ersatzobjekt aufrufen, das nur ``_publisher`` hat."""
    gate._publisher.publish(Twist())
    if (getattr(gate, '_allow_freikommen', False) is True
            and getattr(gate, '_allow_freikommen_gebogen', False) is True):
        gate._gebogen_aus = (0.0, 0.0)
        gate._gebogen_aus_at = time.monotonic()


def _nonzero(command):
    return any(value != 0.0 for value in (
        command.linear.x, command.linear.y, command.linear.z,
        command.angular.x, command.angular.y, command.angular.z))


class CmdVelMissionGate(Node):
    def __init__(self):
        super().__init__('cmd_vel_mission_gate')
        require_hwt = self.declare_parameter('require_hwt601_fusion', False).value
        hwt_drive = self.declare_parameter('hwt601_active_drive', False).value
        mapping = self.declare_parameter('allow_explore_mission', False).value
        diagnostic = self.declare_parameter('allow_stage3_motion_diagnostic', False).value
        # Selbstheilung (KONZEPT 10.42); nur beim Start setzbar, Vorgabe
        # false: wie vorher. Geprueft unten mit hwt_release_without_explorer.
        healing = self.declare_parameter(
            'hwt_selbstheilung', False, ParameterDescriptor(read_only=True)).value
        self._hwt_guard = None
        self._hwt_source_cb = None
        self._hwt_wheel_cb = None
        self._hwt_status_pub = None
        self._hwt_status_worker = None
        self._hwt_diagnostic_next = 0.0
        self._hwt_diagnostic_event = -1
        if require_hwt:
            from robot_state_estimation.hwt601_fusion_guard import Hwt601FusionGuard, DeferredJsonPublisher
            # In the passive fullstack newer wheel messages reached the
            # recorder while IMU/status callbacks shared the wheel group and
            # the gate still selected an older wheel sample. Give wheel data
            # its own group; command/estop/timers stay serialized. Health owns
            # its existing lock. Active-drive scheduling remains unchanged.
            if not hwt_drive:
                self._hwt_source_cb = MutuallyExclusiveCallbackGroup()
                self._hwt_wheel_cb = MutuallyExclusiveCallbackGroup()
            self._hwt_guard = Hwt601FusionGuard(
                self, hwt_drive, self._hwt_source_cb, self._hwt_wheel_cb,
                prefer_latest_wheel=bool(
                    mapping or diagnostic or (healing is True and hwt_drive)),
                self_healing=healing is True)
            self._hwt_status_pub = self.create_publisher(
                String, '/fusion/hwt601/status_json', 10)
            self._hwt_status_worker = DeferredJsonPublisher(self._hwt_status_pub)
        self.declare_parameter('input_topic', '/cmd_vel_nav_raw')
        self.declare_parameter('output_topic', '/cmd_vel_nav')
        self.declare_parameter(
            'mission_status_topic', '/mission_manager/status_json')
        self.declare_parameter('status_timeout_s', 1.0)
        self.declare_parameter('command_timeout_s', 0.25)
        self.declare_parameter('require_localization', True)
        self.declare_parameter(
            'explore_scan_command_topic', '/cmd_vel_explore_scan_raw')
        self.declare_parameter('explore_scan_max_angular', 0.15)
        self.declare_parameter(
            'explore_direct_command_topic', '/cmd_vel_explore_direct_raw')
        self.declare_parameter('explore_direct_max_linear', 0.08)
        # Der reale Schwellenlauf benoetigt bis 0.10 rad/s Gegenlenkung. Bei
        # 0.08 m/s bleiben damit beide Antriebsraeder vorwaerts gerichtet.
        self.declare_parameter('explore_direct_max_angular', 0.10)
        self.declare_parameter('explore_map_topic', '/map')
        self.declare_parameter('explore_scan_topic', '/scan_normiert')
        self.declare_parameter(
            'explore_vl53_left_topic', '/near_field/left/points')
        self.declare_parameter(
            'explore_vl53_right_topic', '/near_field/right/points')
        self.declare_parameter(
            'near_field_status_topic', '/near_field/status')
        # Laborprobe ohne Nahsensoren (Entscheidung Projektinhaber 22.11.2026):
        # false nur zusammen mit nahsensoren:=false im Startfile. Dann gibt das
        # Tor ausschliesslich die begrenzten Dreh- und Direktbefehle des
        # Explorers ohne VL53-Daten frei; Nav2- und Raumfahrten verlangen die
        # VL53 weiterhin (Raumfahrten: Ausnahme nur mit dem Schalter darunter).
        # Vorgabe true = unveraendert.
        self.declare_parameter('require_near_field', True)
        # Raumfahrten ohne Nahsensoren (Handkartierung K-6, Entscheidung
        # Projektinhaber 07.12.2026): true nur zusammen mit
        # require_near_field:=false und require_localization:=true. Dann gibt
        # das Tor Nav2-Befehle einer Raumfahrt (go_to_room) ohne VL53-Daten
        # frei, solange ein frischer, plausibler Laserscan
        # (explore_scan_topic, room_scan_frame, room_scan_min_valid_points)
        # vorliegt. Alle anderen Sperren bleiben. Vorgabe false =
        # unveraendert. Das Tor liest den Wert nur beim Start; read_only
        # sorgt dafuer, dass ein spaeteres "ros2 param set" abgelehnt wird
        # und der angezeigte Wert immer der wirksame ist. Start und Launch
        # (-p, Parameterdatei) setzen ihn wie bisher.
        self.declare_parameter(
            'room_motion_without_near_field', False,
            descriptor=ParameterDescriptor(read_only=True))
        # Plausibler Laserscan fuer diese Raumfahrten: nur aus diesem Frame
        # (STL-27L: laser_frame) und mit mindestens so vielen endlichen
        # Strahlen in [range_min, range_max] (50 wie im
        # Lokalisierungswaechter). Ebenfalls nur beim Start setzbar.
        self.declare_parameter(
            'room_scan_frame', 'laser_frame',
            descriptor=ParameterDescriptor(read_only=True))
        self.declare_parameter(
            'room_scan_min_valid_points', ROOM_SCAN_MIN_VALID_POINTS,
            descriptor=ParameterDescriptor(read_only=True))
        # Paket Wiederfinden, Stufe umsehen (Entwurf 2.6, 2.7): reines Drehen
        # auf der Stelle ueber /cmd_vel_localization_raw, obwohl der Laser
        # den Abschnitt direkt hinter Amadeus nie zeigt. Der Name traegt die
        # bestaetigte Bedingung (KONZEPT 10.18). Vorgabe false: keine neuen
        # Themen, Parameter oder Zweige. Nur beim Start setzbar; die Grenzen
        # des Umsehens werden nur mit true deklariert (_setup_look_around).
        self.declare_parameter(
            'allow_look_around_unseen_rear', False,
            descriptor=ParameterDescriptor(read_only=True))
        # Kurze Schritte vorwaerts zur Standortsuche, auch vor der ersten
        # Freigabe und in einer wartenden Raumfahrt (KONZEPT 10.42). Vorgabe
        # false: wie vorher. Nur mit allow_look_around_unseen_rear.
        self.declare_parameter(
            'allow_look_around_step', False,
            descriptor=ParameterDescriptor(read_only=True))
        # Paket Freikommen (Entwurf 3.2): kurz gerade rueckwaerts auf der
        # eigenen Spur ueber /cmd_vel_freikommen_raw, nur in einer laufenden
        # Raumfahrt mit bestaetigter Lage und gueltiger Kennung der
        # Stetigkeit. Vorgabe false: kein weiterer Parameter, kein Thema,
        # kein Zweig (_setup_freikommen nur mit true). Nur beim Start setzbar.
        self.declare_parameter(
            'allow_freikommen', False,
            descriptor=ParameterDescriptor(read_only=True))
        # Unterschalter gebogenes Freikommen (Commit G2, ENTWURF_GEBOGEN.md):
        # Vorgabe false, nur mit allow_freikommen, nur beim Start setzbar.
        self.declare_parameter(
            'allow_freikommen_gebogen', False,
            descriptor=ParameterDescriptor(read_only=True))
        # Freikommen im Paket Annaeherung (KONZEPT 10.44): Flaechenregel und
        # eigene Grenzen (freikommen_gleichlauf.ART_FLAECHE), kein Haltebereich
        # vor der Kontur, vorwaerts und drehen nur mit frischer voller Kontur des
        # Kollisionsmonitors. Vorgabe false, nur beim Start setzbar.
        self.declare_parameter(
            'freikommen_annaeherung', False,
            descriptor=ParameterDescriptor(read_only=True))
        # HWT-Sperre ohne Erkunder loesen (Raumfahrt, KONZEPT 10.22); nur
        # beim Start setzbar, Vorgabe false: wie vorher.
        self.declare_parameter(
            'hwt_release_without_explorer', False,
            descriptor=ParameterDescriptor(read_only=True))
        self.declare_parameter('explore_map_timeout_s', 5.0)
        self.declare_parameter('explore_sensor_timeout_s', 0.8)
        self.declare_parameter('explore_odom_timeout_s', 0.8)
        self.declare_parameter(
            'localization_ready_topic', '/localization/ready')
        self.declare_parameter('localization_timeout_s', 1.0)
        self.declare_parameter('allow_localization_search', False)
        self.declare_parameter(
            'localization_search_input_topic', '/cmd_vel_localization_raw')
        self.declare_parameter('localization_search_max_angular', 0.15)
        self.declare_parameter('localization_search_max_linear', 0.04)
        self.declare_parameter('localization_search_max_duration_s', 110.0)
        self.declare_parameter('localization_search_max_distance_m', 0.35)
        self.declare_parameter('localization_search_odom_topic', '/odom')
        self.declare_parameter('localization_search_odom_timeout_s', 0.5)
        self.declare_parameter('publish_rate_hz', 20.0)
        self.declare_parameter(
            'stage3_diagnostic_command_topic',
            '/cmd_vel_stage3_diagnostic_raw')
        self.declare_parameter(
            'stage3_diagnostic_active_topic',
            '/stage3_motion_test/active')
        self.declare_parameter('estop_topic', '/safety/estop')
        self.declare_parameter('estop_timeout_s', 1.0)
        self.declare_parameter('global_frame', 'map')
        self.declare_parameter('odom_frame', 'odom')
        self.declare_parameter('base_frame', 'base_link')
        self.declare_parameter('motion_map_tf_timeout_s', 0.8)
        self.declare_parameter('motion_base_tf_timeout_s', 0.2)

        input_topic = self.get_parameter('input_topic').value
        output_topic = self.get_parameter('output_topic').value
        status_topic = self.get_parameter('mission_status_topic').value
        localization_topic = self.get_parameter(
            'localization_ready_topic').value
        search_topic = self.get_parameter(
            'localization_search_input_topic').value
        search_odom_topic = self.get_parameter(
            'localization_search_odom_topic').value
        self._require_localization = bool(
            self.get_parameter('require_localization').value)
        self._allow_explore = bool(
            self.get_parameter('allow_explore_mission').value)
        self._explore_scan_max_angular = float(
            self.get_parameter('explore_scan_max_angular').value)
        self._explore_direct_max_linear = float(
            self.get_parameter('explore_direct_max_linear').value)
        self._explore_direct_max_angular = float(
            self.get_parameter('explore_direct_max_angular').value)
        self._allow_localization_search = bool(
            self.get_parameter('allow_localization_search').value)
        self._allow_stage3_diagnostic = bool(
            self.get_parameter('allow_stage3_motion_diagnostic').value)
        rate_hz = float(self.get_parameter('publish_rate_hz').value)
        if not math.isfinite(rate_hz) or rate_hz <= 0.0:
            raise ValueError('publish_rate_hz muss endlich und > 0 sein')

        self._status_timeout = float(
            self.get_parameter('status_timeout_s').value)
        self._command_timeout = float(
            self.get_parameter('command_timeout_s').value)
        self._localization_timeout = float(
            self.get_parameter('localization_timeout_s').value)
        self._explore_map_timeout = float(
            self.get_parameter('explore_map_timeout_s').value)
        self._explore_sensor_timeout = float(
            self.get_parameter('explore_sensor_timeout_s').value)
        self._explore_odom_timeout = float(
            self.get_parameter('explore_odom_timeout_s').value)
        self._search_max_angular = float(
            self.get_parameter('localization_search_max_angular').value)
        self._search_max_linear = float(
            self.get_parameter('localization_search_max_linear').value)
        self._search_max_duration = float(
            self.get_parameter('localization_search_max_duration_s').value)
        self._search_max_distance = float(
            self.get_parameter('localization_search_max_distance_m').value)
        self._search_odom_timeout = float(
            self.get_parameter('localization_search_odom_timeout_s').value)
        self._estop_timeout = float(
            self.get_parameter('estop_timeout_s').value)
        self._motion_map_tf_timeout = float(
            self.get_parameter('motion_map_tf_timeout_s').value)
        self._motion_base_tf_timeout = float(
            self.get_parameter('motion_base_tf_timeout_s').value)
        self._global_frame = str(self.get_parameter('global_frame').value)
        self._odom_frame = str(self.get_parameter('odom_frame').value)
        self._base_frame = str(self.get_parameter('base_frame').value)
        self._require_near_field = self.get_parameter('require_near_field').value
        if not isinstance(self._require_near_field, bool):
            raise ValueError('require_near_field muss true oder false sein')
        self._room_motion_without_near_field = (
            room_motion_without_near_field_checked(
                self.get_parameter('room_motion_without_near_field').value,
                self._require_near_field, self._require_localization,
                self._explore_sensor_timeout))
        self._room_scan_frame, self._room_scan_min_valid_points = (
            room_scan_parameters_checked(
                self.get_parameter('room_scan_frame').value,
                self.get_parameter('room_scan_min_valid_points').value))
        self._look_around_enabled = look_around_parameters_checked(
            self.get_parameter('allow_look_around_unseen_rear').value,
            self._allow_localization_search, self._require_localization,
            self._require_near_field, self._room_motion_without_near_field,
            self._allow_stage3_diagnostic)
        self._look_around_step = look_around_step_checked(
            self.get_parameter('allow_look_around_step').value,
            self._look_around_enabled)
        self._allow_freikommen = freikommen_checked(
            self.get_parameter('allow_freikommen').value,
            self._require_localization, self._allow_explore,
            self._allow_localization_search, self._allow_stage3_diagnostic,
            self._require_near_field, self._room_motion_without_near_field)
        self._allow_freikommen_gebogen = freikommen_gebogen_checked(
            self.get_parameter('allow_freikommen_gebogen').value,
            self._allow_freikommen)
        self._freikommen_annaeherung = freikommen_annaeherung_checked(
            self.get_parameter('freikommen_annaeherung').value,
            self._allow_freikommen, self._allow_freikommen_gebogen)
        self._monitor_kontur_at = None      # letzte volle Kontur des Monitors
        self._hwt_release_without_explorer = hwt_release_checked(
            self.get_parameter('hwt_release_without_explorer').value,
            self._allow_explore, self._allow_localization_search,
            self._allow_stage3_diagnostic)
        self._hwt_selbstheilung = hwt_healing_checked(
            healing, require_hwt, self._hwt_release_without_explorer)
        if self._hwt_selbstheilung:
            self.get_logger().info(
                'Selbstheilung der Sensoren: Eine Unterbrechung von Kreisel oder '
                'Radsensoren haelt an, sperrt aber nicht bis zum Neustart; eine '
                'laufende Raumfahrt geht nach der Heilung von selbst weiter.')
        elif self._hwt_release_without_explorer:
            self.get_logger().info(
                'HWT-Sperre ohne Erkunder: nach einem HOLD gibt das Tor erst '
                f'nach {HWT_FREIGABE_RUHE_S:.1f} s mit gesunden Quellen, ohne '
                'Auftrag und im Stillstand wieder frei; die naechste Fahrt '
                'braucht einen neuen Auftrag.')
        if not self._require_near_field:
            self.get_logger().warn(
                'TESTBETRIEB OHNE NAHSENSOREN: Dreh- und Direktbefehle des '
                'Explorers werden ohne VL53-Daten freigegeben; '
                + ('Nav2-Befehle der Erkundung bleiben ohne VL53 gesperrt.'
                   if self._room_motion_without_near_field else
                   'Nav2- und Raumfahrten bleiben ohne VL53 gesperrt.'))
        if self._room_motion_without_near_field:
            self.get_logger().warn(
                'RAUMFAHRTEN OHNE NAHSENSOREN: Nav2-Befehle einer Raumfahrt '
                '(go_to_room) werden ohne VL53-Daten freigegeben, nur bei '
                'frischem, plausiblem Laserscan (Frame '
                f'{self._room_scan_frame}, mindestens '
                f'{self._room_scan_min_valid_points} gueltige Strahlen). '
                'Hindernisse sehen nur Laser und Karte; was '
                'unterhalb der Laserebene liegt (etwa 75 cm ueber dem '
                'Boden), sieht Amadeus nicht.')
        if (
                self._status_timeout <= 0.0
                or self._command_timeout <= 0.0
                or self._localization_timeout <= 0.0
                or self._search_max_angular <= 0.0
                or self._search_max_linear <= 0.0
                or self._search_max_duration <= 0.0
                or self._search_max_distance <= 0.0
                or self._search_odom_timeout <= 0.0
                or self._explore_map_timeout <= 0.0
                or self._explore_sensor_timeout <= 0.0
                or self._explore_odom_timeout <= 0.0
                or self._explore_scan_max_angular <= 0.0
                or self._explore_direct_max_linear <= 0.0
                or self._explore_direct_max_angular <= 0.0):
            raise ValueError('Gate-Timeouts muessen > 0 sein')
        if not math.isfinite(self._estop_timeout) or self._estop_timeout <= 0.0:
            raise ValueError('estop_timeout_s muss endlich und > 0 sein')
        if (not math.isfinite(self._motion_map_tf_timeout)
                or self._motion_map_tf_timeout <= 0.0
                or not math.isfinite(self._motion_base_tf_timeout)
                or self._motion_base_tf_timeout <= 0.0
                or not self._global_frame or not self._odom_frame
                or not self._base_frame):
            raise ValueError('Missions-TF braucht Frames und positives Zeitlimit')

        self._status = None
        self._status_time = 0.0
        self._command = Twist()
        self._command_time = 0.0
        self._command_source = 'none'
        self._localization_ready = False
        self._localization_time = None
        self._ever_localized = False
        self._search_command = Twist()
        self._search_command_time = None
        self._search_started_at = None
        self._odom_xy = None
        self._odom_time = None
        self._search_last_odom_xy = None
        self._search_distance = 0.0
        self._explore_map_time = None
        self._explore_scan_time = None
        self._room_scan_valid_time = None
        self._explore_left_time = None
        self._explore_right_time = None
        self._near_clouds = {'left': {}, 'right': {}}
        self._near_statuses = {}
        self._estop_clear = None
        self._estop_time = None
        self._estop_order = None        # Auftrag, den der NOT-AUS getroffen hat
        self._mode = 'blocked'
        self._stage3_command = Twist()
        self._stage3_command_time = None
        self._stage3_active = False
        self._stage3_active_time = None
        self._hwt_resume_pending = False
        self._hwt_hold_sequence = None
        self._hwt_seen_sequence = 0
        self._hwt_resume_at = None
        self._hwt_mission_seen = False
        self._hwt_release_since = None
        self._hwt_neuer_auftrag = False

        self._publisher = self.create_publisher(Twist, output_topic, 10)
        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)
        self.create_subscription(Twist, input_topic, self._on_command, 10)
        self.create_subscription(
            Twist,
            self.get_parameter('explore_scan_command_topic').value,
            self._on_explore_scan_command,
            10)
        self.create_subscription(
            Twist,
            self.get_parameter('explore_direct_command_topic').value,
            self._on_explore_direct_command,
            10)
        self.create_subscription(String, status_topic, self._on_status, 10)
        if self._hwt_guard is not None:
            self.create_subscription(
                String, '/explore/status_json', self._on_explore_status, 10)
        self.create_subscription(
            Bool, localization_topic, self._on_localization, 10)
        self.create_subscription(
            Twist, search_topic, self._on_search_command, 10)
        self.create_subscription(
            Twist,
            self.get_parameter('stage3_diagnostic_command_topic').value,
            self._on_stage3_diagnostic_command,
            10)
        self.create_subscription(
            Bool,
            self.get_parameter('stage3_diagnostic_active_topic').value,
            self._on_stage3_diagnostic_active,
            10)
        if self._allow_stage3_diagnostic:
            self.create_service(Trigger,
                '/stage3_motion_test/acknowledge_recovered_hold',
                self._acknowledge_diagnostic_hold)
        self.create_subscription(
            Odometry, search_odom_topic, self._on_odom, 20)
        self.create_subscription(
            OccupancyGrid, self.get_parameter('explore_map_topic').value,
            self._on_explore_map, 1)
        self.create_subscription(
            LaserScan, self.get_parameter('explore_scan_topic').value,
            self._on_explore_scan, qos_profile_sensor_data)
        self.create_subscription(
            PointCloud2, self.get_parameter('explore_vl53_left_topic').value,
            self._on_explore_left, qos_profile_sensor_data)
        self.create_subscription(
            PointCloud2, self.get_parameter('explore_vl53_right_topic').value,
            self._on_explore_right, qos_profile_sensor_data)
        self.create_subscription(
            NearFieldStatus, self.get_parameter('near_field_status_topic').value,
            self._on_near_status, 10)
        latched = QoSProfile(depth=1)
        latched.reliability = QoSReliabilityPolicy.RELIABLE
        latched.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
        self.create_subscription(
            Bool, self.get_parameter('estop_topic').value,
            self._on_estop, latched)
        if self._look_around_enabled:
            self._setup_look_around()
        if self._allow_freikommen:
            self._setup_freikommen()
        self.create_timer(1.0 / rate_hz, self._publish)
        self.get_logger().warn(
            'Nav2-Fahrtor aktiv: Befehle nur bei explizit freigegebener Mission'
            + (' und belastbarer Lokalisierung.'
               if self._require_localization else '.'))
        if self._allow_explore:
            self.get_logger().warn(
                'AUTOMATISCHE ERKUNDUNG im Fahrtor freigegeben; Karte, LiDAR, '
                'Odometrie und beide VL53 muessen fortlaufend frisch bleiben.')
        if self._allow_localization_search:
            self.get_logger().warn(
                'Lokalisierungssuche freigegeben: vorwaerts bis '
                f'{self._search_max_linear:.2f} m/s, Drehung bis '
                f'{self._search_max_angular:.2f} rad/s, maximal '
                f'{self._search_max_distance:.2f} m / '
                f'{self._search_max_duration:.0f} s und nur vor AMCL-Freigabe.')

    # ------------------------------------------------------------------
    # Umsehen (nur mit allow_look_around_unseen_rear)
    # ------------------------------------------------------------------
    def _setup_look_around(self):
        """Grenzen, Zustand und Abonnement des Umsehens (Entwurf 2.7).

        Nur mit Schalter: Mit false bleiben Parameter und Themen wie vor dem
        Paket. Alle Grenzen nur beim Start setzbar (read_only).
        """
        def read_only(name, value):
            self.declare_parameter(
                name, value, descriptor=ParameterDescriptor(read_only=True))
            return self.get_parameter(name).value

        # Fenster-Nummer vom Lokalisierungswaechter (UInt32, 0 = kein Fenster).
        topic = read_only(
            'look_around_window_topic', '/localization/look_around_window')
        if not isinstance(topic, str) or not topic.strip():
            raise ValueError('look_around_window_topic muss ein Thema sein')
        limits = look_around_limits_checked(
            # Grenze des alten Suchmodus und des Rundblicks; Heckecke
            # 0,15 x 0,282 = 4,2 cm/s, unter 0,05 m/s.
            read_only('look_around_max_angular', 0.15),
            # ein Schritt 90 Grad plus Nachlauf und Reserve
            read_only('look_around_max_angle_deg', 100.0),
            # 90 Grad bei 0,15 rad/s = 10,5 s, Rampe 0,5 s; knapp doppelt
            read_only('look_around_max_duration_s', 20.0),
            # reines Drehen verschiebt base_link nicht; eine Zelle der
            # lokalen Kostenkarte
            read_only('look_around_max_drift_m', 0.05),
            # Haltebereich StopVorne beim Drehen (turn_area)
            read_only('look_around_ring_m', turn_area.RING_M),
            read_only('look_around_ring_max_points', turn_area.RING_MAX_POINTS),
            # je Verlust 3 x 90 Grad: danach war jede Richtung einmal vorn
            read_only('look_around_max_windows', 3),
            read_only('look_around_max_total_angle_deg', 300.0),
            # Stillstand zwischen zwei Fenstern, wie standstill_time_s
            read_only('look_around_min_pause_s', 1.0))
        self._look_around_max_angular = limits['max_angular']
        self._look_around_max_angle = limits['max_angle_rad']
        self._look_around_max_duration = limits['max_duration_s']
        self._look_around_max_drift = limits['max_drift_m']
        self._look_around_ring_m = limits['ring_m']
        self._look_around_ring_max_points = limits['ring_max_points']
        self._look_around_max_windows = limits['max_windows']
        self._look_around_max_total = limits['max_total_angle_rad']
        self._look_around_min_pause = limits['min_pause_s']
        self._init_look_around_state()
        self.create_subscription(
            UInt32, topic.strip(), self._on_look_around_window, 10)
        self.get_logger().warn(
            'UMSEHEN freigegeben (allow_look_around_unseen_rear): reines '
            'Drehen auf der Stelle bis '
            f'{self._look_around_max_angular:.2f} rad/s ueber '
            f'{self.get_parameter("localization_search_input_topic").value}, '
            'nur ohne Freigabe der Lage und nach einer ersten Freigabe, nur '
            f'mit Fenster vom Waechter ({topic.strip()}), hoechstens '
            f'{self._look_around_max_windows} Fenster und '
            f'{math.degrees(self._look_around_max_total):.0f} Grad je '
            'Verlust, nur bei freiem Drehbereich bis '
            f'{self._look_around_ring_m:.2f} m. Den Bereich direkt hinter '
            'Amadeus sieht der Laser nicht.')
        if self._look_around_step:
            self.get_logger().warn(
                'KURZE SCHRITTE ZUR STANDORTSUCHE freigegeben '
                '(allow_look_around_step): Umsehen auch vor der ersten '
                'Freigabe und waehrend eine Raumfahrt wartet; dazu gerade '
                f'vorwaerts bis {LOOK_AROUND_BLIND_SPEED_MPS:.2f} m/s, je '
                f'Fenster hoechstens {LOOK_AROUND_STEP_MAX_M:.2f} m, '
                f'hoechstens {LOOK_AROUND_STEP_MAX_WINDOWS} je Verlust und nur '
                f'mit {turn_area.LANE_STOP_M:.2f} m freiem Weg vor der Kontur. '
                'Dinge niedriger als der Laser sieht Amadeus nicht.')

    def _init_look_around_state(self):
        self._look_around_window = 0
        self._look_around_window_time = None
        self._look_around_highest_window = 0
        self._look_around_consumed = 0
        self._look_around_active = None
        self._look_around_started_at = None
        self._look_around_turned = 0.0
        self._look_around_drift = 0.0
        self._look_around_reference = None
        self._look_around_windows_used = 0
        self._look_around_total_turned = 0.0
        self._look_around_ended_at = None
        self._look_around_standing_since = None
        self._look_around_odom_pose = None
        self._look_around_odom_time = None
        self._look_around_command = Twist()
        self._look_around_command_time = None
        self._look_around_ring_clear_at = None
        self._look_around_ring_points = None
        self._look_around_own_points = None
        self._look_around_laser_pose = None
        # Schritt vorwaerts (allow_look_around_step); Art und Anfang gelten
        # nur im laufenden Fenster
        self._look_around_active_kind = None
        self._look_around_start = None
        self._look_around_steps_used = 0
        self._look_around_ready_since = None
        self._look_around_lane_clear_at = None
        # Ein Mensch hat angehalten (LOOK_AROUND_LOCK_TEXTS): Grund und Nummer
        # des Auftrags, nach dem erst ein neuer die Sperre aufhebt
        self._look_around_locked = None
        self._look_around_locked_order = None

    def _look_around_on(self):
        return getattr(self, '_look_around_enabled', False) is True

    def _look_around_step_on(self):
        return getattr(self, '_look_around_step', False) is True

    def _look_around_refill(self):
        """Wieder drei Drehungen und drei Schritte."""
        self._look_around_windows_used = 0
        self._look_around_total_turned = 0.0
        self._look_around_steps_used = 0

    def _look_around_release_over(self, now):
        """Freigabe der Lage weg: Mit den Schritten fuellt nur eine lange auf."""
        since = self._look_around_ready_since
        if (self._look_around_step_on() and since is not None
                and now - since >= LOOK_AROUND_REFILL_S):
            self._look_around_refill()

    def _look_around_forward(self):
        """Laufendes Fenster, sonst der letzte Befehl: gerade vorwaerts?"""
        if not self._look_around_step_on():
            return False
        kind = (self._look_around_active_kind
                if self._look_around_active is not None
                else look_around_kind(self._look_around_command))
        return kind == LOOK_AROUND_FORWARD

    def _look_around_budget(self):
        """Grenzen eines Fensters: Dauer [s], Gierwinkel [rad], Weg [m]."""
        if self._look_around_forward():
            return (LOOK_AROUND_STEP_MAX_DURATION_S,
                    LOOK_AROUND_STEP_MAX_YAW_RAD, LOOK_AROUND_STEP_MAX_M)
        return (self._look_around_max_duration, self._look_around_max_angle,
                self._look_around_max_drift)

    def _look_around_total(self):
        """Gesamtwinkel je Verlust [rad]; er begrenzt nur das Drehen."""
        return 0.0 if self._look_around_forward() else self._look_around_total_turned

    def _look_around_consume(self, *window_ids):
        """Fenster verbrauchen: nie wieder diese oder eine kleinere Nummer."""
        for window_id in window_ids:
            if isinstance(window_id, int) and window_id > self._look_around_consumed:
                self._look_around_consumed = window_id

    def _look_around_end(self, now, reason, *, offered=False):
        """Laufendes Fenster beenden und verbrauchen (mit offered auch das
        angebotene). Die Pause zaehlt ab jetzt."""
        active = self._look_around_active
        ids = [active] if active is not None else []
        if offered:
            ids.append(self._look_around_window)
        self._look_around_consume(*ids)
        if active is not None:
            self._look_around_ended_at = now
            self.get_logger().warn(
                f'Umsehen-Fenster {active} beendet: {reason} '
                f'({math.degrees(self._look_around_turned):.1f} Grad, '
                f'{self._look_around_drift:.3f} m).')
        self._look_around_active = None
        self._look_around_started_at = None
        self._look_around_turned = 0.0
        self._look_around_drift = 0.0
        self._look_around_reference = None

    def _look_around_lock(self, now, reason):
        """Ein Mensch hat angehalten: nichts von selbst bis zum neuen Auftrag.

        Darf in jedem Takt gerufen werden, solange der Anlass besteht; das
        angebotene Fenster ist danach verbraucht.
        """
        text = LOOK_AROUND_LOCK_TEXTS[reason]
        self._look_around_end(now, text, offered=True)
        if self._look_around_locked is None:
            self._look_around_locked = reason
            self.get_logger().warn(
                f'Umsehen gesperrt ({text}): Amadeus bewegt sich erst mit '
                'einem neuen Auftrag wieder.')
        self._look_around_locked_order = order_number(self._status)

    def _look_around_on_status(self, now, status):
        """„Fahrt abbrechen“ sperrt, ein neuer Auftrag danach hebt auf."""
        if not isinstance(status, dict):
            return
        if status.get('vom_nutzer_beendet') is True:
            self._look_around_lock(now, 'abbruch')
            return
        number = order_number(status)
        if (self._look_around_locked is not None and number is not None
                and number != self._look_around_locked_order
                and status.get('state') == 'running'):
            self._look_around_locked = None

    def _look_around_authorized(self, now):
        """Bedingungen 1 bis 9 (ohne NOT-AUS und HWT) im Zustand des Tors."""
        if getattr(self, '_look_around_enabled', False) is not True:
            return False
        if self._look_around_locked is not None:
            return False
        resume_at = getattr(self, '_hwt_resume_at', None)
        command_time = self._look_around_command_time
        if (resume_at is not None and command_time is not None
                and command_time <= resume_at):
            return False
        step = self._look_around_step_on()
        # Vorwaerts: eigene Zahl der Fenster und freier Weg statt Drehbereich
        forward = self._look_around_forward()
        max_duration, max_angle, max_drift = self._look_around_budget()
        return look_around_authorized(
            True, self._localization_ready, step or self._ever_localized,
            self._localization_time, self._look_around_window,
            self._look_around_window_time, self._look_around_highest_window,
            self._look_around_consumed, self._look_around_active,
            (self._look_around_steps_used if forward
             else self._look_around_windows_used),
            self._look_around_total(),
            self._look_around_standing_since, self._look_around_ended_at,
            self._status, self._status_time, command_time,
            self._look_around_odom_time,
            (self._look_around_lane_clear_at if forward
             else self._look_around_ring_clear_at),
            self._look_around_started_at, self._look_around_turned,
            self._look_around_drift, now,
            localization_timeout_s=self._localization_timeout,
            window_timeout_s=self._localization_timeout,
            status_timeout_s=self._status_timeout,
            command_timeout_s=self._command_timeout,
            odom_timeout_s=self._search_odom_timeout,
            sensor_timeout_s=self._explore_sensor_timeout,
            max_duration_s=max_duration,
            max_angle_rad=max_angle,
            max_drift_m=max_drift,
            max_windows=(LOOK_AROUND_STEP_MAX_WINDOWS if forward
                         else self._look_around_max_windows),
            max_total_angle_rad=self._look_around_max_total,
            min_pause_s=self._look_around_min_pause,
            waiting_trip=step)

    def _look_around_open(self, now, hwt_ready=None):
        """Im laufenden Takt gilt das Umsehen (mit NOT-AUS und HWT).

        Mit Schalter aus fest falsch: Die beiden Nullbefehl-Stellen in
        _on_status und _on_localization wirken dann woertlich wie vorher
        (auch fuer Testobjekte ohne die Attribute des Umsehens).
        """
        if getattr(self, '_look_around_enabled', False) is not True:
            return False
        if hwt_ready is None:
            guard = getattr(self, '_hwt_guard', None)
            hwt_ready = ((guard is None or guard.failure() is None)
                         and not getattr(self, '_hwt_resume_pending', False))
        return (
            hwt_ready is True
            and estop_motion_authorized(
                self._estop_clear, self._estop_time, now, self._estop_timeout)
            and CmdVelMissionGate._look_around_authorized(self, now))

    def _look_around_expire(self, now):
        """Laufendes Fenster ueber dem Budget oder ohne frische Nummer:
        verbrauchen (Nullbefehl folgt im Takt)."""
        if self._look_around_active is None:
            return
        max_duration, max_angle, max_drift = self._look_around_budget()
        reason = None
        if not _fresh_at(self._look_around_started_at, now, max_duration):
            reason = 'Dauer ueber dem Budget'
        elif self._look_around_turned > max_angle:
            reason = 'Winkel ueber dem Budget'
        elif self._look_around_drift > max_drift:
            reason = 'Weg ueber dem Budget'
        elif self._look_around_total() > self._look_around_max_total:
            reason = 'Gesamtwinkel des Verlusts ueber dem Budget'
        elif not _fresh_at(self._look_around_window_time, now,
                           self._localization_timeout):
            reason = 'Fenster-Nummer veraltet'
        if reason is not None:
            self._look_around_end(now, reason)

    def _on_look_around_window(self, message):
        """Fenster-Nummer vom Waechter (UInt32, 0 = kein Fenster)."""
        if not self._look_around_on():
            return
        now = time.monotonic()
        try:
            window_id = int(message.data)
        except (AttributeError, TypeError, ValueError):
            window_id = 0
        if window_id < 0:
            window_id = 0
        self._look_around_window = window_id
        self._look_around_window_time = now
        if window_id > self._look_around_highest_window:
            self._look_around_highest_window = window_id
        active = self._look_around_active
        if active is not None and window_id != active:
            self._look_around_end(now, 'Fenster vom Waechter geschlossen')
            _null_ausgeben(self)

    def _on_look_around_command(self, message):
        """Befehl auf dem Sucheingang im Umsehen-Modus: nur reines Drehen.

        Mit allow_look_around_step auch gerade vorwaerts, im laufenden
        Fenster nur die Art, mit der es begann.
        """
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        step = self._look_around_step_on()
        valid = (look_around_values_valid(values, self._look_around_max_angular)
                 or (step and look_around_step_values_valid(values)))
        if (step and self._look_around_active is not None
                and look_around_kind(message)
                not in (None, self._look_around_active_kind)):
            valid = False
        if not valid:
            now = time.monotonic()
            self._look_around_command = Twist()
            self._look_around_command_time = None
            self._look_around_end(
                now, ('Befehl ausser den Grenzen verworfen' if step
                      else 'Befehl ausser reinem Drehen verworfen'),
                offered=True)
            _null_ausgeben(self)
            self.get_logger().error(
                'Umsehen-Befehl verworfen: nur Drehen auf der Stelle bis '
                f'{self._look_around_max_angular:.2f} rad/s '
                + (f'oder gerade vorwaerts bis {LOOK_AROUND_BLIND_SPEED_MPS:.2f} '
                   'm/s, je Fenster nur eines davon; ' if step
                   else 'ist erlaubt; ')
                + 'Fenster verbraucht.')
            return
        self._look_around_command = message
        self._look_around_command_time = time.monotonic()

    def _look_around_on_odom(self, now, message):
        """Gier, Weg und Stillstand fuer das Umsehen (nach der alten Pruefung)."""
        pose = message.pose.pose
        twist = message.twist.twist
        values = (pose.position.x, pose.position.y, pose.orientation.x,
                  pose.orientation.y, pose.orientation.z, pose.orientation.w,
                  twist.linear.x, twist.linear.y, twist.angular.z)
        if not all(math.isfinite(value) for value in values):
            self._look_around_odom_time = None
            self._look_around_standing_since = None
            self._look_around_reference = None
            if self._look_around_active is not None:
                self._look_around_end(now, 'Odometrie nicht endlich')
            return
        yaw = _yaw_of(pose.orientation)
        current = (pose.position.x, pose.position.y, yaw)
        self._look_around_odom_pose = current
        self._look_around_odom_time = now
        standing = (
            math.hypot(twist.linear.x, twist.linear.y)
            < LOOK_AROUND_STANDSTILL_LINEAR_MPS
            and abs(twist.angular.z) < LOOK_AROUND_STANDSTILL_ANGULAR_RADPS)
        if not standing:
            self._look_around_standing_since = None
        elif self._look_around_standing_since is None:
            self._look_around_standing_since = now
        if self._look_around_active is None:
            return
        reference = self._look_around_reference
        if reference is not None:
            if self._look_around_forward():
                # geradeaus: Schraeglage gegen den Anfang, kein Summieren
                self._look_around_turned = _angle_between(
                    yaw, self._look_around_start[2])
            else:
                turned = _angle_between(yaw, reference[2])
                self._look_around_turned += turned
                self._look_around_total_turned += turned
            self._look_around_drift += math.hypot(
                current[0] - reference[0], current[1] - reference[1])
        self._look_around_reference = current
        _, max_angle, max_drift = self._look_around_budget()
        if (self._look_around_turned > max_angle
                or self._look_around_drift > max_drift
                or self._look_around_total() > self._look_around_max_total):
            self._look_around_end(now, 'Budget des Fensters erreicht')
            _null_ausgeben(self)

    def _look_around_on_scan(self, now, message):
        """Plausibler Scan und freier Drehbereich in genau diesem Scan.

        Mit allow_look_around_step auch der freie Weg vor der Kontur.
        """
        self._look_around_ring_clear_at = None
        self._look_around_ring_points = None
        self._look_around_own_points = None
        self._look_around_lane_clear_at = None
        if self._localization_ready is True:
            # Umsehen gibt es nur ohne Freigabe der Lage. Waehrend der Fahrt
            # rechnet das Tor hier nichts: In K-6v kamen die Radsensoren im
            # selben Faden zu spaet an die Reihe.
            return
        if not room_scan_plausible(
                message, self._room_scan_frame,
                self._room_scan_min_valid_points):
            return
        laser_pose = self._look_around_laser()
        if laser_pose is None:
            return
        try:
            # Ring und gepolsterte Kontur getrennt: ein Gegenstand im Polster
            # (0..2 cm neben der echten Kontur) zaehlt nicht im Ring, die
            # echte Kontur dreht aber in ihn hinein (turn_area_free).
            own, points = turn_area.near_points(
                message.ranges, message.angle_min, message.angle_increment,
                message.range_min, message.range_max, laser_pose,
                ring_m=self._look_around_ring_m)
        except (AttributeError, TypeError, ValueError):
            return
        self._look_around_ring_points = points
        self._look_around_own_points = own
        if turn_area.turn_area_free(
                own, points, max_ring=self._look_around_ring_max_points):
            self._look_around_ring_clear_at = now
        if (self._look_around_step_on() and turn_area.free_ahead(
                message.ranges, message.angle_min, message.angle_increment,
                message.range_min, message.range_max, laser_pose)
                >= turn_area.LANE_STOP_M):
            self._look_around_lane_clear_at = now

    def _look_around_laser(self):
        """Lage des Lasers base_link <- room_scan_frame, einmal aus TF."""
        if self._look_around_laser_pose is not None:
            return self._look_around_laser_pose
        try:
            transform = self._tf_buffer.lookup_transform(
                self._base_frame, self._room_scan_frame, Time())
            t = transform.transform.translation
            r = transform.transform.rotation
            pose = turn_area.laser_transform(
                ((t.x, t.y, t.z), (r.x, r.y, r.z, r.w)))
        except (TransformException, AttributeError, ValueError):
            return None
        self._look_around_laser_pose = pose
        return pose

    # ------------------------------------------------------------------
    # Freikommen (nur mit allow_freikommen)
    # ------------------------------------------------------------------
    def _setup_freikommen(self):
        """Themen, Stand und Zustand des Freikommens (Entwurf 3.2).

        Nur mit Schalter: Mit false bleiben Parameter und Themen wie vor dem
        Paket. Grenzen sind Konstanten des Moduls, keine Parameter.
        """
        def topic(name, value):
            self.declare_parameter(
                name, value, descriptor=ParameterDescriptor(read_only=True))
            value = self.get_parameter(name).value
            if (not isinstance(value, str) or not value.strip()
                    or any(character.isspace() for character in value.strip())):
                raise ValueError(f'{name} muss ein Thema sein')
            return value.strip()

        command_topic = topic(
            'freikommen_command_topic', '/cmd_vel_freikommen_raw')
        status_topic = topic(
            'freikommen_status_topic', '/fahrtor/freikommen_json')
        continuity_topic = topic(
            'continuity_topic', '/localization/continuity_epoch')
        self._init_freikommen_state()
        self._freikommen_stand_pub = self.create_publisher(
            String, status_topic, 10)
        self.create_subscription(
            Twist, command_topic, self._on_freikommen_command, 10)
        self.create_subscription(
            String, continuity_topic, self._on_continuity, 10)
        self.create_subscription(
            Odometry, FREIKOMMEN_RAD_THEMA, self._on_freikommen_rad, 10)
        art = self._freikommen_art()
        if art.flaeche:
            self.create_subscription(
                PolygonStamped, FREIKOMMEN_KONTUR_THEMA, self._on_monitor_kontur, 10)
        self.get_logger().warn(
            'FREIKOMMEN freigegeben (allow_freikommen'
            + (', freikommen_annaeherung' if art.flaeche else '')
            + '): nur gerade rueckwaerts '
            f'bis {art.tempo_mps:.3f} m/s ueber {command_topic}, '
            f'nur in einer laufenden Raumfahrt ({FREIKOMMEN_PHASE}) mit '
            'bestaetigter Lage und gueltiger Kennung der Stetigkeit '
            f'({continuity_topic}), nur aus dem Stillstand, nur '
            + ('dorthin, wo sein Gehaeuse eben beim Vorwaertsfahren war, '
               if art.flaeche else 'auf der eben vorwaerts gefahrenen Spur, ')
            + f'hoechstens {art.max_m:.2f} m, '
            f'{FREIKOMMEN_MAX_JE_STELLE} je Stelle und '
            f'{FREIKOMMEN_MAX_JE_FAHRT} je Fahrt, nie bei '
            + ('Laserpunkten im Gehaeuse' if art.flaeche else 'belegtem Haltebereich')
            + '. Anlauf hoechstens '
            f'{freikommen_gleichlauf.ANLAUF_MAX_MPS:.3f} m/s, bis beide Raeder '
            f'folgen ({FREIKOMMEN_RAD_THEMA}); jede Ecke hoechstens '
            f'{art.ecke_m * 1000:.0f} mm neben '
            + ('der geraden Rueckfahrt, ' if art.flaeche else 'der Spur, ')
            + f'Gehaeuse hoechstens {freikommen_gleichlauf.TEMPO_MAX_MPS:.3f} m/s. '
            'Hinter Amadeus sieht der Laser nichts.'
            + (f' Vorwaerts und drehen nur mit frischer voller Kontur auf '
               f'{FREIKOMMEN_KONTUR_THEMA}.' if art.flaeche else ''))
        if getattr(self, '_allow_freikommen_gebogen', False) is True:
            self._setup_freikommen_gebogen()

    def _init_freikommen_state(self):
        self._freikommen_spur = freikommen_spur.Spur()
        self._freikommen_spur_epoch = None
        self._freikommen_epoch_data = None
        self._freikommen_epoch_time = None
        self._freikommen_command = Twist()
        self._freikommen_command_time = None
        self._freikommen_attempted = False
        self._freikommen_active = False
        self._freikommen_coasting_since = None
        self._freikommen_chain = ()
        self._freikommen_start = None
        self._freikommen_active_epoch = None
        self._freikommen_allowed_m = 0.0
        self._freikommen_driven_m = 0.0
        self._freikommen_active_at = None
        self._freikommen_progress = None
        self._freikommen_count = 0
        self._freikommen_starts = []
        self._freikommen_block = ''
        self._freikommen_track_reason = self._freikommen_spur.letzter_grund
        self._freikommen_pose = None
        self._freikommen_odom_time = None
        self._freikommen_standing_since = None
        self._freikommen_scan_at = None
        self._freikommen_halt_points = None
        self._freikommen_laser_pose = None
        self._freikommen_stand_last = None
        self._freikommen_stand_at = None
        # Anlauf-Sicherung: letzte Raddrehung (links, rechts in m/s) und je
        # Aktivierung ein freikommen_gleichlauf.Gleichlauf
        self._freikommen_rad = None
        self._freikommen_rad_time = None
        self._freikommen_gleichlauf = None

    def _freikommen_on(self):
        return getattr(self, '_allow_freikommen', False) is True

    def _freikommen_art(self):
        """Grenzen der geraden Rueckfahrt (freikommen_gleichlauf.Rueckfahrtart)."""
        return (freikommen_gleichlauf.ART_FLAECHE
                if getattr(self, '_freikommen_annaeherung', False) is True
                else freikommen_gleichlauf.ART_SPUR)

    def _on_monitor_kontur(self, message):
        """Kontur, gegen die der Kollisionsmonitor eben geprueft hat (von ihm selbst).

        Gemerkt wird die Zeit der letzten vollen Kontur im Rahmen des
        Roboters; jede andere (Rueckfahrt, leer, unlesbar) loescht sie.
        """
        try:
            voll = (message.header.frame_id.lstrip('/') == self._base_frame
                    and kontur_ist_voll([(p.x, p.y) for p in message.polygon.points]))
        except AttributeError:
            voll = False
        self._monitor_kontur_at = time.monotonic() if voll else None

    def _monitor_kontur_ok(self, now):
        """Vorwaerts und drehen nur, wenn der Monitor frisch die volle Kontur hat
        (nur im Paket Annaeherung mit Freikommen; sonst immer)."""
        if getattr(self, '_freikommen_annaeherung', False) is not True:
            return True
        return _fresh_at(getattr(self, '_monitor_kontur_at', None), now,
                         FREIKOMMEN_KONTUR_ALTER_S)

    def _monitor_kontur_melden(self, now):
        """Hinweis im Protokoll (hoechstens alle 5 s): Ein Fahrbefehl liegt an, aber
        die volle Kontur fehlt. Kurz nach einer Rueckfahrt ist das der Normalfall
        (monitor_kontur schickt noch 0,3 s die Kontur der Rueckfahrt)."""
        seit = getattr(self, '_monitor_kontur_fehlt_seit', None)
        if seit is None:
            self._monitor_kontur_fehlt_seit = now
        elif now - seit >= FREIKOMMEN_KONTUR_ALTER_S:
            self._monitor_kontur_fehlt_seit = now + 5.0
            self.get_logger().warn(
                'Fahrtor zu: Der Kollisionsmonitor rechnet nicht frisch mit der vollen '
                f'Kontur ({FREIKOMMEN_KONTUR_THEMA}; Kontur vom Knoten monitor_kontur).')

    def _freikommen_current_epoch(self, now):
        """Jetzt gueltige Kennung der Stetigkeit oder None."""
        if not _fresh_at(self._freikommen_epoch_time, now,
                         FREIKOMMEN_STETIGKEIT_ALTER_S):
            return None
        return decode_continuity_epoch(self._freikommen_epoch_data)

    def _freikommen_clear(self, now, reason):
        """Spur verwerfen (nur eine volle Spur: der erste Grund bleibt stehen)."""
        if self._freikommen_gebogen_on():
            # Gebogen: Aufnahme und ein eingefrorener, noch nicht befahrener
            # Weg gelten nicht mehr (fail-closed)
            self._gebogen_clear(reason)
            return
        if not self._freikommen_spur.leer:
            self._freikommen_spur.leeren(reason, now)
            self._freikommen_track_reason = reason
        self._freikommen_spur_epoch = None

    def _freikommen_end(self, now, reason):
        """Aktivierung beenden; Ausgang sofort null. reason leer: regulaer."""
        if not self._freikommen_active:
            return
        self._freikommen_active = False
        self._freikommen_coasting_since = None
        self._freikommen_chain = ()
        self._freikommen_start = None
        self._freikommen_active_epoch = None
        self._freikommen_gleichlauf = None
        self._freikommen_block = reason
        self._publisher.publish(Twist())
        if self._freikommen_gebogen_on():
            self._gebogen_station = None
            self._gebogen_frist = None
            self._gebogen_aus = (0.0, 0.0)
            self._gebogen_aus_at = now
        self.get_logger().warn(
            'Freikommen beendet'
            + (f': {reason}' if reason else ' (Befehl beendet, Amadeus steht)')
            + f' ({self._freikommen_driven_m:.3f} m von '
            f'{self._freikommen_allowed_m:.3f} m).')

    def _freikommen_error(self, now, error):
        """Fehler im neuen Zweig: Spur leer, Aktivierung zu, heutiger Weg weiter."""
        try:
            self._freikommen_spur.leeren('fehler', now)
            self._freikommen_track_reason = 'fehler'
            self._freikommen_spur_epoch = None
            if self._freikommen_gebogen_on():
                self._gebogen_clear('fehler')
            self._freikommen_end(now, 'fehler')
            self._freikommen_block = 'fehler'
        finally:
            _null_ausgeben(self)
            self.get_logger().error(
                f'Freikommen: Fehler im Fahrtor ({type(error).__name__}: '
                f'{error}); Spur verworfen, keine Rueckfahrt.')

    def _on_freikommen_command(self, message):
        """Eingang des Knotens freikommen: nur gerade rueckwaerts bis 0,036 m/s."""
        if not self._freikommen_on():
            return
        now = time.monotonic()
        try:
            values = (message.linear.x, message.linear.y, message.linear.z,
                      message.angular.x, message.angular.y, message.angular.z)
            if self._freikommen_gebogen_on():
                if not freikommen_gebogen_values_valid(values):
                    self._freikommen_command = Twist()
                    self._freikommen_command_time = None
                    if self._freikommen_active:
                        self._freikommen_end(now, 'befehl_ungueltig')
                    self._freikommen_block = 'befehl_ungueltig'
                    _null_ausgeben(self)
                    self.get_logger().error(
                        'Freikommen-Befehl verworfen: nur rueckwaerts bis '
                        f'{freikommen_weg.V_K:.3f} m/s, Drehung bis '
                        f'{FREIKOMMEN_GEBOGEN_MAX_W:.3f} rad/s, sonst null.')
                    return
                self._freikommen_command = message
                self._freikommen_command_time = now
                return
            hoechstens = self._freikommen_art().tempo_mps
            if not freikommen_values_valid(values, hoechstens):
                self._freikommen_command = Twist()
                self._freikommen_command_time = None
                if self._freikommen_active:
                    self._freikommen_end(now, 'befehl_ungueltig')
                self._freikommen_block = 'befehl_ungueltig'
                _null_ausgeben(self)
                self.get_logger().error(
                    'Freikommen-Befehl verworfen: nur gerade rueckwaerts bis '
                    f'{hoechstens:.3f} m/s ohne Drehung ist '
                    'erlaubt.')
                return
            self._freikommen_command = message
            self._freikommen_command_time = now
        except Exception as error:  # noqa: BLE001 - neuer Zweig, fail-closed
            self._freikommen_error(now, error)

    def _on_freikommen_rad(self, message):
        """Raddrehung (Odometrie der Radsensoren): Radtempi fuer den Gleichlauf.

        Nicht endlich: keine Raddrehung, eine laufende Rueckfahrt endet
        (raeder_alt). In einer Aktivierung prueft der Gleichlauf jede Messung.
        """
        if not self._freikommen_on():
            return
        now = time.monotonic()
        try:
            twist = message.twist.twist
            v, w = twist.linear.x, twist.angular.z
            if not all(not isinstance(value, bool) and math.isfinite(value)
                       for value in (v, w)):
                self._freikommen_rad = None
                self._freikommen_rad_time = None
                self._freikommen_end(now, 'raeder_alt')
                return
            links, rechts = freikommen_gleichlauf.rad_tempi(v, w)
            self._freikommen_rad = (links, rechts)
            self._freikommen_rad_time = now
            gleichlauf = self._freikommen_gleichlauf
            if self._freikommen_active and gleichlauf is not None:
                grund = gleichlauf.rad(now, links, rechts)
                if grund:
                    self._freikommen_end(now, grund)
        except Exception as error:  # noqa: BLE001 - neuer Zweig, fail-closed
            self._freikommen_error(now, error)

    def _on_continuity(self, message):
        """Kennung der Stetigkeit vom Lokalisierungswaechter (String, leer: keine)."""
        if not self._freikommen_on():
            return
        now = time.monotonic()
        try:
            data = getattr(message, 'data', None)
            self._freikommen_epoch_data = data
            self._freikommen_epoch_time = now
            current = decode_continuity_epoch(data)
            if self._freikommen_gebogen_on():
                if ((not self._gebogen_aufnahme.spur.leer
                     or self._gebogen_weg is not None)
                        and current != self._gebogen_epoch):
                    self._freikommen_clear(now, 'stetigkeit')
            elif (not self._freikommen_spur.leer
                    and current != self._freikommen_spur_epoch):
                self._freikommen_clear(now, 'stetigkeit')
            if (self._freikommen_active
                    and current != self._freikommen_active_epoch):
                self._freikommen_end(now, 'stetigkeit')
        except Exception as error:  # noqa: BLE001
            self._freikommen_error(now, error)

    def _freikommen_on_odom(self, now, message):
        """Lage, Ruhe, Luecken, Weg der Rueckfahrt und Aufnahme der Spur."""
        try:
            pose = message.pose.pose
            twist = message.twist.twist
            values = (pose.position.x, pose.position.y, pose.orientation.x,
                      pose.orientation.y, pose.orientation.z,
                      pose.orientation.w, twist.linear.x, twist.linear.y,
                      twist.angular.z)
            if not all(math.isfinite(value) for value in values):
                self._freikommen_pose = None
                self._freikommen_odom_time = None
                self._freikommen_standing_since = None
                self._freikommen_clear(now, 'odom_luecke')
                self._freikommen_end(now, 'odom_luecke')
                return
            x, y = pose.position.x, pose.position.y
            yaw = _yaw_of(pose.orientation)
            v, w = twist.linear.x, twist.angular.z
            previous, previous_at = self._freikommen_pose, self._freikommen_odom_time
            if previous is not None and previous_at is not None:
                dt = now - previous_at
                if (not 0.0 <= dt <= FREIKOMMEN_ODOM_LUECKE_S
                        or math.hypot(x - previous[0], y - previous[1])
                        > FREIKOMMEN_SPRUNG_MPS * dt + FREIKOMMEN_SPRUNG_M):
                    self._freikommen_clear(now, 'odom_luecke')
                    self._freikommen_end(now, 'odom_luecke')
            self._freikommen_pose = (x, y, yaw)
            self._freikommen_odom_time = now
            standing = (math.hypot(v, twist.linear.y) < FREIKOMMEN_RUHE_MPS
                        and abs(w) < FREIKOMMEN_RUHE_RADPS)
            if not standing:
                self._freikommen_standing_since = None
            elif self._freikommen_standing_since is None:
                self._freikommen_standing_since = now
            if self._freikommen_gebogen_on():
                self._gebogen_on_odom(now, x, y, yaw, v, w)
                return
            if self._freikommen_active:
                start = self._freikommen_start
                self._freikommen_driven_m = math.hypot(x - start[0], y - start[1])
                px, py, _pt = self._freikommen_progress
                if math.hypot(x - px, y - py) >= FREIKOMMEN_FORTSCHRITT_M:
                    self._freikommen_progress = (x, y, now)
                if self._freikommen_coasting_since is None:
                    art = self._freikommen_art()
                    # Weggrenze: Ziel = zulaessig minus zwei Anhaltewege
                    if (self._freikommen_driven_m >= self._freikommen_allowed_m
                            - 2.0 * art.anhalteweg_m):
                        self._freikommen_end(now, 'weg')
                    elif not freikommen_spur.auf_kette(
                            self._freikommen_chain, start, x, y, yaw):
                        self._freikommen_end(now, 'abweichung')
                    elif (freikommen_spur.eckenabstand_m(
                            self._freikommen_chain, start, x, y, yaw)
                            > art.ecke_m):
                        self._freikommen_end(now, freikommen_spur.GRUND_ECKE)
                return
            if v < -FREIKOMMEN_RUHE_MPS:
                # gemessen rueckwaerts ausserhalb einer Rueckfahrt
                self._freikommen_clear(now, 'rueckwaerts')
                return
            # Aufnahme: nur Vorwaertsfahrt im Modus mission (letzter Takt) bei
            # frischer, gleicher Kennung der Stetigkeit
            if self._mode != 'mission' or v <= FREIKOMMEN_RUHE_MPS:
                return
            current = self._freikommen_current_epoch(now)
            if current is None:
                return
            if (not self._freikommen_spur.leer
                    and current != self._freikommen_spur_epoch):
                self._freikommen_clear(now, 'stetigkeit')
            if self._freikommen_spur.leer:
                self._freikommen_spur_epoch = current
            if self._freikommen_spur.aufnehmen(x, y, yaw, now):
                self._freikommen_track_reason = ''
        except Exception as error:  # noqa: BLE001
            self._freikommen_error(now, error)

    def _freikommen_on_scan(self, now, message):
        """Plausibler Scan und Punkte im Haltebereich StopVorne (im Paket
        Annaeherung: im Gehaeuse, FREIKOMMEN_KOERPER)."""
        try:
            self._freikommen_scan_at = None
            self._freikommen_halt_points = None
            if self._freikommen_gebogen_on():
                self._gebogen_punkte = None
            if not room_scan_plausible(
                    message, self._room_scan_frame,
                    self._room_scan_min_valid_points):
                self._freikommen_end(now, 'laser')
                return
            laser = self._freikommen_laser()
            if laser is None:
                self._freikommen_end(now, 'laser')
                return
            points = haltebereich_punkte(
                message.ranges, message.angle_min, message.angle_increment,
                message.range_min, message.range_max, laser,
                polygon=(FREIKOMMEN_KOERPER if self._freikommen_art().flaeche
                         else FREIKOMMEN_HALTEBEREICH))
            self._freikommen_halt_points = points
            self._freikommen_scan_at = now
            if points > FREIKOMMEN_HALT_MEHR_ALS:
                self._freikommen_end(now, 'haltebereich_belegt')
            if self._freikommen_gebogen_on():
                self._gebogen_scan(now, message, laser)
        except Exception as error:  # noqa: BLE001
            self._freikommen_error(now, error)

    def _freikommen_laser(self):
        """Lage des Lasers base_link <- room_scan_frame, einmal aus TF."""
        if self._freikommen_laser_pose is not None:
            return self._freikommen_laser_pose
        try:
            transform = self._tf_buffer.lookup_transform(
                self._base_frame, self._room_scan_frame, Time())
            t = transform.transform.translation
            r = transform.transform.rotation
            pose = turn_area.laser_transform(
                ((t.x, t.y, t.z), (r.x, r.y, r.z, r.w)))
        except (TransformException, AttributeError, ValueError):
            return None
        self._freikommen_laser_pose = pose
        return pose

    def _freikommen_status(self, now, status):
        """Empfangener Missionsstatus: Fahrtende setzt die Zaehler zurueck."""
        try:
            if not isinstance(status, dict):
                # unlesbar: Spur leer und Sperre, Zaehler bleiben
                self._freikommen_clear(now, 'status_alt')
                self._freikommen_end(now, 'status_alt')
                return
            if fahrt_beendet(status):
                self._freikommen_clear(now, 'fahrt')
                self._freikommen_end(now, 'fahrt')
                self._freikommen_count = 0
                self._freikommen_starts = []
                self._freikommen_allowed_m = 0.0
                self._freikommen_driven_m = 0.0
            elif not freikommen_room_status(status):
                self._freikommen_end(now, 'fahrt')
        except Exception as error:  # noqa: BLE001
            self._freikommen_error(now, error)

    def _freikommen_localization(self, now, ready):
        try:
            if ready is not True:
                self._freikommen_clear(now, 'lage')
                self._freikommen_end(now, 'lage')
        except Exception as error:  # noqa: BLE001
            self._freikommen_error(now, error)

    def _freikommen_estop(self, now, clear):
        try:
            if clear is not True:
                self._freikommen_clear(now, 'not_aus')
                self._freikommen_end(now, 'not_aus')
        except Exception as error:  # noqa: BLE001
            self._freikommen_error(now, error)

    def _freikommen_tick(self, now, estop_clear, hwt_ready, nav_fresh):
        """Ein Takt: (Befehl im Modus freikommen oder None, Anfrage liegt an).

        Verwerfen nach Zustand, Ende einer Aktivierung, sonst hoechstens eine
        Aktivierung je Anfrage. Nur mit allow_freikommen aufgerufen.
        """
        if self._freikommen_gebogen_on():
            return self._gebogen_tick(now, estop_clear, hwt_ready, nav_fresh)
        art = self._freikommen_art()
        spur = self._freikommen_spur
        status_fresh = _fresh_at(self._status_time, now, self._status_timeout)
        localization_ok = localization_motion_authorized(
            True, self._localization_ready, self._localization_time, now,
            self._localization_timeout)
        current_epoch = self._freikommen_current_epoch(now)
        if estop_clear is not True:
            self._freikommen_clear(now, 'not_aus')
        if hwt_ready is not True:
            self._freikommen_clear(now, 'kreisel')
        if not status_fresh:
            self._freikommen_clear(now, 'status_alt')
        if not localization_ok:
            self._freikommen_clear(now, 'lage')
        if current_epoch is None or current_epoch != self._freikommen_spur_epoch:
            self._freikommen_clear(now, 'stetigkeit')

        command = self._freikommen_command
        command_time = self._freikommen_command_time
        resume_at = getattr(self, '_hwt_resume_at', None)
        values = (command.linear.x, command.linear.y, command.linear.z,
                  command.angular.x, command.angular.y, command.angular.z)
        wants = (
            _fresh_at(command_time, now, self._command_timeout)
            and (resume_at is None or command_time > resume_at)
            and freikommen_values_valid(values, art.tempo_mps)
            and command.linear.x < -1e-9)
        if not wants:
            self._freikommen_attempted = False
        if not (self._freikommen_active or wants):
            return None, False
        if not self._freikommen_active and self._freikommen_attempted:
            # Diese Anfrage ist verbraucht (gerechnet oder gefahren); erst
            # ein neuer Befehl nach null oder Pause fragt neu. Der Grund des
            # Endes oder der Ablehnung bleibt stehen.
            return None, wants
        nav_conflict = bool(nav_fresh) and _nonzero(self._command)
        if self._freikommen_active:
            stetigkeit_ok = (current_epoch is not None
                             and current_epoch == self._freikommen_active_epoch)
        else:
            stetigkeit_ok = current_epoch is not None
        pose = self._freikommen_pose
        block = freikommen_sperrgrund(
            estop_clear=estop_clear, hwt_ready=hwt_ready,
            tf_ready=self._motion_tf_authorized(),
            status=self._status, status_fresh=status_fresh,
            localization_ok=localization_ok, stetigkeit_ok=stetigkeit_ok,
            near_field_ok=(
                self._near_quality_authorized(now)
                or freikommen_near_field_waived(
                    getattr(self, '_room_motion_without_near_field', False),
                    getattr(self, '_require_near_field', True),
                    self._freikommen_scan_at, now,
                    self._explore_sensor_timeout)),
            scan_ok=_fresh_at(self._freikommen_scan_at, now,
                              self._explore_sensor_timeout),
            halt_punkte=self._freikommen_halt_points,
            odom_ok=(pose is not None and _fresh_at(
                self._freikommen_odom_time, now, FREIKOMMEN_ODOM_ALTER_S)),
            raeder_ok=(self._freikommen_rad is not None and _fresh_at(
                self._freikommen_rad_time, now, FREIKOMMEN_RAD_ALTER_S)))
        if self._freikommen_active:
            gleichlauf = self._freikommen_gleichlauf
            if not block and nav_conflict:
                block = 'konflikt'
            if not block and self._freikommen_coasting_since is None:
                block = freikommen_lauf_sperrgrund(
                    now, self._freikommen_active_at, self._freikommen_allowed_m,
                    self._freikommen_progress[2], art.tempo_mps)
            if block:
                self._freikommen_end(now, block)
                return None, wants
            if self._freikommen_coasting_since is None and not wants:
                # Befehl null oder alt: auslaufen lassen, Ausgang null
                self._freikommen_coasting_since = now
            if self._freikommen_coasting_since is not None:
                if (self._freikommen_standing_since is not None
                        or now - self._freikommen_coasting_since
                        >= FREIKOMMEN_AUSLAUF_S):
                    self._freikommen_end(now, '')
                    return None, wants
                # Sollwert null: der Gleichlauf wertet das Bremsen nicht als Fehler
                block = gleichlauf.befehl(now, 0.0, 0.0)
                if block:
                    self._freikommen_end(now, block)
                    return None, wants
                return Twist(), wants
            # Anlauf hoechstens ANLAUF_MAX_MPS, bis beide Raeder folgen; befehl
            # prueft dabei auch die Fristen (Gleichlauf, Tempo, Anlauf), also
            # in jedem Takt, auch wenn keine neue Messung kam
            block = gleichlauf.befehl(now, command.linear.x, command.linear.x)
            if block:
                self._freikommen_end(now, block)
                return None, wants
            return command, wants
        if not block:
            block = freikommen_aktivierung_sperrgrund(
                self._freikommen_standing_since, now, nav_conflict,
                self._freikommen_count, self._freikommen_starts,
                pose[0], pose[1])
        if block:
            self._freikommen_block = block
            return None, wants
        if (abs(command.linear.x)
                > freikommen_gleichlauf.ANLAUF_MAX_MPS + 1e-9):
            # Anlauf-Sicherung: aus dem Stand hoechstens das Anlauftempo; diese
            # Anfrage ist verbraucht (erst nach null oder Pause neu).
            self._freikommen_attempted = True
            self._freikommen_block = freikommen_gleichlauf.GRUND_ANLAUF
            self.get_logger().warn(
                'Freikommen nicht freigegeben: anlauf (aus dem Stand hoechstens '
                f'{freikommen_gleichlauf.ANLAUF_MAX_MPS:.3f} m/s, bis beide '
                'Raeder folgen).')
            return None, wants
        # hoechstens eine Rechnung je Anfrage
        self._freikommen_attempted = True
        x, y, yaw = pose
        # Kettenregel: zulaessig nur so weit, wie die Eckenpruefung waehrend der
        # Fahrt auf der geraden Rueckfahrt zulaesst (sonst Abbruch ecke nach einem
        # Bogen, obwohl Amadeus gerade faehrt; freikommen_spur.rueckweg_m).
        # Flaechenregel (Paket Annaeherung): die Kette ist die gerade Rueckfahrt.
        allowed, reason, chain = art.rueckweg(spur, x, y, yaw, now)
        if reason or allowed < art.min_m - 1e-9:
            reason = reason or freikommen_spur.GRUND_SPUR_ZU_KURZ
            self._freikommen_block = reason
            if not spur.leer:
                self._freikommen_track_reason = reason
            self.get_logger().warn(
                f'Freikommen nicht freigegeben: {reason} (Spur: '
                f'{self._freikommen_track_reason or "vorhanden"}).')
            return None, wants
        self._freikommen_active = True
        self._freikommen_coasting_since = None
        self._freikommen_chain = chain
        self._freikommen_start = (x, y, yaw)
        self._freikommen_active_epoch = current_epoch
        self._freikommen_allowed_m = allowed
        self._freikommen_driven_m = 0.0
        self._freikommen_active_at = now
        self._freikommen_progress = (x, y, now)
        self._freikommen_count += 1
        self._freikommen_starts.append((x, y))
        self._freikommen_block = ''
        self._freikommen_gleichlauf = freikommen_gleichlauf.Gleichlauf(now)
        block = self._freikommen_gleichlauf.befehl(
            now, command.linear.x, command.linear.x)
        # Die Spur ist verbraucht: eine zweite Rueckfahrt braucht neue
        # Vorwaertsfahrt und ist hoechstens so lang wie diese.
        self._freikommen_clear(now, 'rueckfahrt')
        self.get_logger().warn(
            f'Freikommen {self._freikommen_count} von {FREIKOMMEN_MAX_JE_FAHRT} '
            f'in dieser Fahrt: gerade rueckwaerts hoechstens {allowed:.2f} m '
            f'(Ziel {allowed - 2.0 * art.anhalteweg_m:.2f} m, '
            f'Frist {freikommen_frist_s(allowed, art.tempo_mps):.1f} s, ohne Fortschritt '
            f'hoechstens {FREIKOMMEN_OHNE_FORTSCHRITT_S:.1f} s).')
        if block:
            # nur doppelt gesichert: die Pruefung oben laesst nichts Schnelleres zu
            self._freikommen_end(now, block)
            return None, wants
        return command, wants

    def _freikommen_stand(self):
        stand = {
            'schema': FREIKOMMEN_STAND_SCHEMA,
            'aktiv': bool(self._freikommen_active),
            'zulaessig_m': round(float(self._freikommen_allowed_m), 3),
            'gefahren_m': round(float(self._freikommen_driven_m), 3),
            'rueckfahrten': int(self._freikommen_count),
            'sperrgrund': str(self._freikommen_block),
            'spur_grund': str(self._freikommen_track_reason),
            # Anlauf-Sicherung: beide Raeder bestaetigt; erst dann faehrt der
            # Knoten schneller als im Anlauf (KONZEPT 10.20 b)
            'gleichlauf': bool(
                self._freikommen_active
                and self._freikommen_gleichlauf is not None
                and self._freikommen_gleichlauf.gleichlauf),
        }
        if self._freikommen_gebogen_on():
            stand.update(self._gebogen_stand())
        return stand

    def _freikommen_publish_stand(self, now):
        """Stand mit 5 Hz und bei jeder Aenderung (eigenes Thema)."""
        stand = self._freikommen_stand()
        # 10 ms Spiel: bei 20 Hz kommt der Stand jeden vierten Takt
        if (stand == self._freikommen_stand_last
                and self._freikommen_stand_at is not None
                and 0.0 <= now - self._freikommen_stand_at
                < FREIKOMMEN_STAND_PERIODE_S - 0.01):
            return
        self._freikommen_stand_pub.publish(
            String(data=json.dumps(stand, sort_keys=True)))
        self._freikommen_stand_last = stand
        self._freikommen_stand_at = now

    # ------------------------------------------------------------------
    # Freikommen gebogen (nur mit allow_freikommen_gebogen, Commit G2)
    # ------------------------------------------------------------------
    def _freikommen_gebogen_on(self):
        return (getattr(self, '_allow_freikommen', False) is True
                and getattr(self, '_allow_freikommen_gebogen', False) is True)

    def _setup_freikommen_gebogen(self):
        """Anfrage, Weg-Thema und Zustand (ENTWURF_GEBOGEN.md 3 und 4).

        Feste Themen, keine weiteren Parameter; Grenzen sind Konstanten von
        freikommen_weg und dieses Moduls.
        """
        self._init_freikommen_gebogen_state()
        latched = QoSProfile(depth=1)
        latched.reliability = QoSReliabilityPolicy.RELIABLE
        latched.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
        self._freikommen_weg_pub = self.create_publisher(
            String, FREIKOMMEN_WEG_THEMA, latched)
        self.create_subscription(
            String, FREIKOMMEN_ANFRAGE_THEMA, self._on_freikommen_anfrage, 10)
        self.get_logger().warn(
            'FREIKOMMEN GEBOGEN freigegeben (allow_freikommen_gebogen): '
            'Amadeus macht seine eben gefahrene Bewegung rueckwaerts '
            'rueckgaengig, auch Boegen und Drehen auf der Stelle. Weg je '
            f'Anfrage ({FREIKOMMEN_ANFRAGE_THEMA}) eingefroren auf '
            f'{FREIKOMMEN_WEG_THEMA}, hoechstens '
            f'{freikommen_weg.WEG_MAX_M:.2f} m Gehaeuseweg; jede Ecke '
            f'hoechstens {freikommen_weg.D_ABBRUCH_M * 1000:.0f} mm neben dem '
            f'Weg; Gehaeuse hoechstens {freikommen_weg.V_K:.3f} m/s, jedes Rad '
            f'hoechstens {freikommen_weg.RAD_MAX_MPS:.3f} m/s; Rampe, Richtung '
            'und Vorschau je Befehl; Raeder gegen Kreisel. Hinter Amadeus '
            'sieht der Laser nichts.')

    def _init_freikommen_gebogen_state(self):
        self._gebogen_aufnahme = freikommen_weg.Aufnahme()
        self._gebogen_epoch = None          # Kennung der Aufnahme
        self._gebogen_anfrage = None        # noch nicht gerechnete Anfrage
        self._gebogen_anfrage_n = 0         # zuletzt gerechnete Anfrage
        self._gebogen_weg = None            # eingefroren, noch nicht befahren
        self._gebogen_weg_at = None
        self._gebogen_weg_lage = None
        self._gebogen_weg_epoch = None
        # Grund, aus dem ein bereiter Weg verworfen wurde (fuer den ersten
        # Befehl danach; leer nach jeder Anfrage)
        self._gebogen_weg_verworfen = ''
        self._gebogen_wechsel = 0
        self._gebogen_station = None        # waehrend der Rueckfahrt
        self._gebogen_frist = None
        self._gebogen_aus = (0.0, 0.0)      # zuletzt ausgegebener Befehl
        self._gebogen_aus_at = None
        self._gebogen_odom_gier = None      # (Gier, Zeit) der letzten Odometrie
        # Laser im Weg (Commit G3): Punkte des letzten plausiblen Scans in
        # base_link, Lage dazu, Zahl im Weg
        self._gebogen_punkte = None
        self._gebogen_punkte_lage = None
        self._gebogen_weg_punkte = 0

    def _gebogen_clear(self, reason):
        """Aufnahme und eingefrorenen Weg verwerfen (erster Grund bleibt)."""
        aufnahme = self._gebogen_aufnahme
        if not aufnahme.spur.leer:
            aufnahme.spur.leeren(reason)
            self._freikommen_track_reason = reason
        self._gebogen_epoch = None
        if self._gebogen_weg is not None:
            self._gebogen_weg = None
            self._gebogen_weg_verworfen = reason
            if not self._freikommen_active:
                self._freikommen_block = reason

    def _on_freikommen_anfrage(self, message):
        """Anfrage des Knotens; gerechnet wird im naechsten Takt."""
        if not self._freikommen_gebogen_on():
            return
        now = time.monotonic()
        try:
            nummer = freikommen_anfrage_lesen(getattr(message, 'data', None))
            if nummer is None:
                self.get_logger().error(
                    'Freikommen-Anfrage verworfen (unlesbar).')
                return
            if self._freikommen_active:
                # Waehrend einer Rueckfahrt und ihres Auslaufs nicht halten:
                # nach dem Ende gerechnet, ueberschrieb sie Anfrage und
                # Sperrgrund im Stand, bevor der Knoten das regulaere Ende las
                # (Befund der Gegenpruefung vom 15.12.2026).
                self.get_logger().warn(
                    f'Freikommen-Anfrage {nummer} verworfen: es laeuft eine '
                    'Rueckfahrt.')
                return
            self._gebogen_anfrage = nummer
        except Exception as error:  # noqa: BLE001 - neuer Zweig, fail-closed
            self._freikommen_error(now, error)

    def _gebogen_on_odom(self, now, x, y, yaw, v, w):
        """Station und Drehpruefung waehrend der Rueckfahrt, sonst Aufnahme."""
        vorher = self._gebogen_odom_gier
        self._gebogen_odom_gier = (yaw, now)
        dth_kreisel = dth_raeder = None
        if vorher is not None and 0.0 <= now - vorher[1] <= FREIKOMMEN_ODOM_LUECKE_S:
            dt = now - vorher[1]
            dth_kreisel = freikommen_weg.wickeln(yaw - vorher[0])
            rad = self._freikommen_rad
            if rad is not None and _fresh_at(
                    self._freikommen_rad_time, now, FREIKOMMEN_RAD_ALTER_S):
                dth_raeder = (rad[1] - rad[0]) / freikommen_gleichlauf.SPURWEITE_M * dt
        aufnahme = self._gebogen_aufnahme
        if self._freikommen_active:
            station = self._gebogen_station
            gleichlauf = self._freikommen_gleichlauf
            if gleichlauf is not None and not gleichlauf.gleichlauf:
                # Anlauf (Beginn, nach einem Radwechsel): die Uhr ohne
                # Fortschritt steht; den Anlauf begrenzt ANLAUF_FRIST_S
                station.uhr_anhalten(now)
            grund = station.odom((x, y, yaw), now)
            self._freikommen_driven_m = station.gehaeuseweg
            if grund:
                self._freikommen_end(now, grund)
                return
            if (dth_kreisel is not None and dth_raeder is not None
                    and not aufnahme.dreh.odom(now, dth_kreisel, dth_raeder)):
                self._freikommen_end(now, freikommen_weg.GRUND_HAND)
            return
        if v < -FREIKOMMEN_RUHE_MPS:
            # gemessen rueckwaerts ausserhalb einer Rueckfahrt
            self._freikommen_clear(now, 'rueckwaerts')
            return
        # Aufnahme nur im Modus mission (letzter Takt) bei frischer, gleicher
        # Kennung der Stetigkeit (wie die gerade Spur)
        if self._mode != 'mission' or dth_kreisel is None:
            return
        current = self._freikommen_current_epoch(now)
        if current is None:
            return
        if not aufnahme.spur.leer and current != self._gebogen_epoch:
            self._freikommen_clear(now, 'stetigkeit')
        if aufnahme.spur.leer:
            self._gebogen_epoch = current
        grund = aufnahme.odom(now, x, y, yaw, v, w, dth_kreisel, dth_raeder)
        if grund:
            self._freikommen_track_reason = grund
            if self._gebogen_weg is not None:
                # bereiter Weg verworfen: Grund im Stand wie _gebogen_clear
                # (Befund der Gegenpruefung vom 15.12.2026)
                self._gebogen_weg = None
                self._gebogen_weg_verworfen = grund
                self._freikommen_block = grund
        elif not aufnahme.spur.leer:
            self._freikommen_track_reason = ''

    def _gebogen_anfrage_rechnen(self, now, nummer, block, nav_conflict):
        """Anfrage: Weg einfrieren und veroeffentlichen oder ablehnen."""
        if nummer == self._gebogen_anfrage_n:
            return                      # je Anfrage hoechstens eine Rechnung
        self._gebogen_anfrage_n = nummer
        self._gebogen_weg = None
        self._gebogen_weg_verworfen = ''
        pose = self._freikommen_pose
        rueck = None
        if not block:
            block = freikommen_aktivierung_sperrgrund(
                self._freikommen_standing_since, now, nav_conflict,
                self._freikommen_count, self._freikommen_starts,
                pose[0], pose[1])
        if not block:
            rueck = freikommen_weg.rueckweg(self._gebogen_aufnahme.spur, pose, now)
            if not rueck.zulaessig:
                block = rueck.grund or freikommen_weg.GRUND_SPUR_ZU_KURZ
                if (self._gebogen_aufnahme.spur.leer
                        and block != freikommen_weg.GRUND_LAGE_UNGUELTIG):
                    # wie das gerade Paket: keine_spur; der Leerungsgrund (etwa
                    # rueckfahrt) steht in spur_grund (Befund der
                    # Gegenpruefung vom 15.12.2026: sonst tor_gesperrt)
                    block = freikommen_weg.GRUND_KEINE_SPUR
        if not block:
            # Laser im Weg (Commit G3): der ganze Weg vom Stand bis zum Anfang
            weg_neu = freikommen_weg.Weg(rueck.lagen, rueck.sigma)
            if (self._gebogen_im_weg(weg_neu, weg_neu.laenge)
                    > freikommen_weg.WEG_BELEGT_MEHR_ALS):
                block = freikommen_weg.GRUND_WEG_BELEGT
        if block:
            self._freikommen_block = block
            if block in (freikommen_weg.GRUND_KEINE_SPUR,
                         freikommen_weg.GRUND_SPUR_ZU_KURZ,
                         freikommen_weg.GRUND_SPUR_ZU_ALT,
                         freikommen_weg.GRUND_LAGE_NEBEN_SPUR):
                self._freikommen_track_reason = (
                    self._freikommen_track_reason or block)
            self.get_logger().warn(
                f'Freikommen (gebogen), Anfrage {nummer}: nicht freigegeben: '
                f'{block} (Spur: {self._freikommen_track_reason or "vorhanden"}).')
            return
        weg = freikommen_weg.Weg(rueck.lagen, rueck.sigma)
        self._gebogen_weg = weg
        self._gebogen_weg_at = now
        self._gebogen_weg_lage = tuple(pose)
        self._gebogen_weg_epoch = self._gebogen_epoch
        self._gebogen_wechsel = rueck.stueckwechsel
        self._freikommen_block = ''
        self._freikommen_allowed_m = weg.laenge
        self._freikommen_driven_m = 0.0
        self._freikommen_weg_pub.publish(String(data=weg.als_json(nummer)))
        self.get_logger().warn(
            f'Freikommen (gebogen), Anfrage {nummer}: Weg eingefroren, '
            f'{weg.laenge:.2f} m Gehaeuseweg (Achse {rueck.achsweg_m:.2f} m, '
            f'Drehen {rueck.drehanteil_m:.2f} m, {rueck.stueckwechsel} '
            f'Stueckwechsel{", fuer die Frist gekuerzt" if rueck.gekuerzt else ""}); '
            f'erster Befehl binnen {FREIKOMMEN_WEG_BEREIT_S:.1f} s.')

    def _gebogen_tick(self, now, estop_clear, hwt_ready, nav_fresh):
        """Ein Takt mit Unterschalter: (Befehl oder None, Befehl liegt an)."""
        status_fresh = _fresh_at(self._status_time, now, self._status_timeout)
        localization_ok = localization_motion_authorized(
            True, self._localization_ready, self._localization_time, now,
            self._localization_timeout)
        current_epoch = self._freikommen_current_epoch(now)
        if estop_clear is not True:
            self._freikommen_clear(now, 'not_aus')
        if hwt_ready is not True:
            self._freikommen_clear(now, 'kreisel')
        if not status_fresh:
            self._freikommen_clear(now, 'status_alt')
        if not localization_ok:
            self._freikommen_clear(now, 'lage')
        if current_epoch is None or (
                (not self._gebogen_aufnahme.spur.leer
                 or self._gebogen_weg is not None)
                and current_epoch != self._gebogen_epoch):
            self._freikommen_clear(now, 'stetigkeit')

        command = self._freikommen_command
        command_time = self._freikommen_command_time
        resume_at = getattr(self, '_hwt_resume_at', None)
        values = (command.linear.x, command.linear.y, command.linear.z,
                  command.angular.x, command.angular.y, command.angular.z)
        wants = (
            _fresh_at(command_time, now, self._command_timeout)
            and (resume_at is None or command_time > resume_at)
            and freikommen_gebogen_values_valid(values)
            and (values[0] < -1e-9 or abs(values[5]) > 1e-9))
        nav_conflict = bool(nav_fresh) and _nonzero(self._command)
        if self._freikommen_active:
            stetigkeit_ok = (current_epoch is not None
                             and current_epoch == self._freikommen_active_epoch)
        else:
            stetigkeit_ok = current_epoch is not None
        pose = self._freikommen_pose
        block = freikommen_sperrgrund(
            estop_clear=estop_clear, hwt_ready=hwt_ready,
            tf_ready=self._motion_tf_authorized(),
            status=self._status, status_fresh=status_fresh,
            localization_ok=localization_ok, stetigkeit_ok=stetigkeit_ok,
            near_field_ok=(
                self._near_quality_authorized(now)
                or freikommen_near_field_waived(
                    getattr(self, '_room_motion_without_near_field', False),
                    getattr(self, '_require_near_field', True),
                    self._freikommen_scan_at, now,
                    self._explore_sensor_timeout)),
            scan_ok=_fresh_at(self._freikommen_scan_at, now,
                              self._explore_sensor_timeout),
            halt_punkte=self._freikommen_halt_points,
            odom_ok=(pose is not None and _fresh_at(
                self._freikommen_odom_time, now, FREIKOMMEN_ODOM_ALTER_S)),
            raeder_ok=(self._freikommen_rad is not None and _fresh_at(
                self._freikommen_rad_time, now, FREIKOMMEN_RAD_ALTER_S)))
        aus_dt = (0.05 if self._gebogen_aus_at is None
                  else now - self._gebogen_aus_at)
        if self._freikommen_active:
            gleichlauf = self._freikommen_gleichlauf
            station = self._gebogen_station
            if not block and nav_conflict:
                block = 'konflikt'
            if (not block and self._freikommen_coasting_since is None
                    and now - self._freikommen_active_at > self._gebogen_frist):
                block = 'zeit'
            if block:
                self._freikommen_end(now, block)
                return None, wants
            if self._freikommen_coasting_since is None and not wants:
                # Befehl null oder alt: auslaufen lassen, Ausgang null
                self._freikommen_coasting_since = now
            if self._freikommen_coasting_since is not None:
                if (self._freikommen_standing_since is not None
                        or now - self._freikommen_coasting_since
                        >= FREIKOMMEN_AUSLAUF_S):
                    self._freikommen_end(now, '')
                    return None, wants
                block = gleichlauf.befehl(now, 0.0, 0.0)
                if block:
                    self._freikommen_end(now, block)
                    return None, wants
                return Twist(), wants
            v, w = command.linear.x, command.angular.z
            block = freikommen_weg.befehl_grund(
                station.weg, pose, station.s, v, w, aus=self._gebogen_aus,
                dt=aus_dt)
            if not block:
                links, rechts = freikommen_gleichlauf.rad_tempi(v, w)
                block = gleichlauf.befehl(now, links, rechts)
            if block:
                self._freikommen_end(now, block)
                return None, wants
            return command, wants
        # nicht aktiv: Anfrage rechnen, bereiten Weg verfallen lassen
        anfrage, self._gebogen_anfrage = self._gebogen_anfrage, None
        if anfrage is not None:
            self._gebogen_anfrage_rechnen(now, anfrage, block, nav_conflict)
        if (self._gebogen_weg is not None
                and now - self._gebogen_weg_at > FREIKOMMEN_WEG_BEREIT_S):
            self._gebogen_weg = None
            self._gebogen_weg_verworfen = 'weg_verfallen'
            self._freikommen_block = 'weg_verfallen'
            self.get_logger().warn(
                'Freikommen (gebogen): kein Befehl binnen '
                f'{FREIKOMMEN_WEG_BEREIT_S:.1f} s nach dem Einfrieren; Weg '
                'verworfen (weg_verfallen).')
        if not wants:
            self._freikommen_attempted = False
            return None, False
        if self._freikommen_attempted:
            # Diese Befehlsfolge ist verbraucht; erst nach null oder Pause neu.
            return None, wants
        self._freikommen_attempted = True
        weg, self._gebogen_weg = self._gebogen_weg, None   # je Weg ein Versuch
        if weg is None:
            # ein verworfener Weg nennt seinen Grund, sonst fehlte die Anfrage
            block = block or self._gebogen_weg_verworfen or 'keine_anfrage'
        if not block:
            block = freikommen_aktivierung_sperrgrund(
                self._freikommen_standing_since, now, nav_conflict,
                self._freikommen_count, self._freikommen_starts,
                pose[0], pose[1])
        if not block and current_epoch != self._gebogen_weg_epoch:
            block = 'stetigkeit'
        if not block and (freikommen_weg.eckenabstand(self._gebogen_weg_lage, pose)
                          > freikommen_weg.PUNKT_M):
            block = freikommen_weg.GRUND_LAGE_NEBEN_SPUR
        v, w = command.linear.x, command.angular.z
        links, rechts = freikommen_gleichlauf.rad_tempi(v, w)
        if not block and (freikommen_gleichlauf.eckentempo(links, rechts)
                          > freikommen_gleichlauf.ANLAUF_MAX_MPS + 1e-9):
            # Anlauf-Sicherung: aus dem Stand hoechstens das Anlauftempo
            block = freikommen_gleichlauf.GRUND_ANLAUF
        if not block and (self._gebogen_im_weg(weg, weg.laenge)
                          > freikommen_weg.WEG_BELEGT_MEHR_ALS):
            block = freikommen_weg.GRUND_WEG_BELEGT
        if not block:
            block = freikommen_weg.befehl_grund(
                weg, pose, weg.laenge, v, w, aus=self._gebogen_aus, dt=aus_dt)
        if block:
            self._freikommen_block = block
            self.get_logger().warn(
                f'Freikommen (gebogen) nicht freigegeben: {block}.')
            return None, wants
        x, y, yaw = pose
        self._freikommen_active = True
        self._freikommen_coasting_since = None
        self._freikommen_chain = ()
        self._freikommen_start = (x, y, yaw)
        self._freikommen_active_epoch = current_epoch
        self._freikommen_allowed_m = weg.laenge
        self._freikommen_driven_m = 0.0
        self._freikommen_active_at = now
        self._freikommen_progress = (x, y, now)
        self._freikommen_count += 1
        self._freikommen_starts.append((x, y))
        self._freikommen_block = ''
        self._freikommen_gleichlauf = freikommen_gleichlauf.Gleichlauf(now)
        self._gebogen_station = freikommen_weg.Station(weg, zeit=now)
        self._gebogen_frist = freikommen_weg.frist_s(weg.laenge, self._gebogen_wechsel)
        block = self._freikommen_gleichlauf.befehl(now, links, rechts)
        # Die Aufnahme ist verbraucht: eine zweite Rueckfahrt braucht neue
        # Vorwaertsfahrt (oder Drehen) und ist hoechstens so lang wie diese.
        self._freikommen_clear(now, 'rueckfahrt')
        self.get_logger().warn(
            f'Freikommen {self._freikommen_count} von {FREIKOMMEN_MAX_JE_FAHRT} '
            f'in dieser Fahrt (gebogen, Anfrage {self._gebogen_anfrage_n}): '
            f'{weg.laenge:.2f} m Gehaeuseweg, Frist {self._gebogen_frist:.1f} s, '
            f'ohne Fortschritt hoechstens {freikommen_weg.OHNE_FORTSCHRITT_S:.1f} s.')
        if block:
            self._freikommen_end(now, block)
            return None, wants
        return command, wants

    def _gebogen_scan(self, now, message, laser):
        """Laser im Weg (Commit G3): Punkte merken, im Lauf zaehlen."""
        self._gebogen_punkte = scan_punkte_base(
            message.ranges, message.angle_min, message.angle_increment,
            message.range_min, message.range_max, laser,
            freikommen_weg.WEG_BELEGT_REICHWEITE_M)
        self._gebogen_punkte_lage = self._freikommen_pose
        station = self._gebogen_station
        if self._freikommen_active and station is not None:
            zahl = self._gebogen_im_weg(station.weg, station.s)
            if zahl > freikommen_weg.WEG_BELEGT_MEHR_ALS:
                self._freikommen_end(now, freikommen_weg.GRUND_WEG_BELEGT)

    def _gebogen_im_weg(self, weg, s_jetzt):
        """Punkte des letzten Scans im Gehaeuse an noch zu fahrenden Lagen;
        ohne Scan oder Lage gilt der Weg als belegt (fail-closed)."""
        punkte, lage = self._gebogen_punkte, self._gebogen_punkte_lage
        if punkte is None or lage is None:
            zahl = freikommen_weg.WEG_BELEGT_MEHR_ALS + 1
        else:
            zahl = freikommen_weg.weg_belegt_punkte(weg, s_jetzt, lage, punkte)
        self._gebogen_weg_punkte = zahl
        return zahl

    def _gebogen_stand(self):
        """Zusatzfelder des Stands mit Unterschalter (Schema v2)."""
        station = self._gebogen_station
        aktiv = bool(self._freikommen_active and station is not None)
        weg = station.weg if aktiv else self._gebogen_weg
        return {
            'schema': FREIKOMMEN_GEBOGEN_STAND_SCHEMA,
            'gebogen': True,
            'anfrage': int(self._gebogen_anfrage_n),
            'weg_bereit': bool(not aktiv and self._gebogen_weg is not None),
            'weg_m': round(float(weg.laenge) if weg is not None else 0.0, 3),
            'station_m': round(float(station.s) if aktiv else 0.0, 3),
            'abstand_m': round(float(station.abstand) if aktiv else 0.0, 4),
            'stueckwechsel': int(self._gebogen_wechsel),
            # Laser im Weg (Commit G3): Punkte bei der letzten Zaehlung
            'weg_punkte': int(self._gebogen_weg_punkte),
        }

    def _gebogen_nach_ausgabe(self, now, command, mode):
        """Jeder Ausgang: Rampe des naechsten Befehls, Drehpruefung (mission)."""
        self._gebogen_aus = (float(command.linear.x), float(command.angular.z))
        self._gebogen_aus_at = now
        if mode == 'mission':
            self._gebogen_aufnahme.befehl(now, command.angular.z)

    def _on_command(self, message):
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        if not all(math.isfinite(value) for value in values):
            self._command = Twist()
            self._command_time = 0.0
            self.get_logger().error('Nicht-endlicher Nav2-Befehl verworfen.')
            return
        if (getattr(self, '_allow_freikommen', False) is True
                and not nav_values_forward_only(values)):
            # Mit Freikommen laesst das Overlay des Glaetters rueckwaerts zu;
            # die einzige Quelle fuer Rueckwaerts ist dann der Modus
            # freikommen, nie der Nav2-Eingang.
            self._command = Twist()
            self._command_time = 0.0
            _null_ausgeben(self)
            self.get_logger().error(
                'Nav2-Befehl rueckwaerts verworfen: rueckwaerts nur ueber den '
                'Eingang Freikommen.')
            return
        self._command = message
        self._command_time = time.monotonic()
        self._command_source = 'nav'

    def _on_explore_scan_command(self, message):
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        if not explore_scan_values_valid(
                values, self._explore_scan_max_angular):
            self._command = Twist()
            self._command_time = time.monotonic()
            self._command_source = 'explore_scan'
            _null_ausgeben(self)
            self.get_logger().error(
                'Explore-Rundblickbefehl verworfen: nur begrenzte Drehung '
                'auf der Stelle ist erlaubt.')
            return
        self._command = message
        self._command_time = time.monotonic()
        self._command_source = 'explore_scan'

    def _on_explore_direct_command(self, message):
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        if not explore_direct_values_valid(
                values, self._explore_direct_max_linear,
                self._explore_direct_max_angular):
            self._command = Twist()
            self._command_time = time.monotonic()
            self._command_source = 'explore_direct'
            _null_ausgeben(self)
            self.get_logger().error(
                'Direkter Explore-Befehl verworfen: nur begrenzte '
                'Vorwaertsfahrt mit kleiner Lenkkorrektur ist erlaubt.')
            return
        self._command = message
        self._command_time = time.monotonic()
        self._command_source = 'explore_direct'

    def _on_status(self, message):
        try:
            status = json.loads(message.data)
        except (json.JSONDecodeError, TypeError):
            self._status = None
            self._status_time = 0.0
            if getattr(self, '_allow_freikommen', False) is True:
                self._freikommen_status(time.monotonic(), None)
            if not self._search_authorized(time.monotonic()):
                _null_ausgeben(self)
            return
        self._status = status
        self._status_time = time.monotonic()
        if order_number(status) not in (None, getattr(self, '_estop_order', None)):
            self._estop_order = None        # neuer Auftrag, neuer Missionsdienst
        if getattr(self, '_look_around_enabled', False) is True:
            self._look_around_on_status(self._status_time, status)
        if getattr(self, '_allow_freikommen', False) is True:
            self._freikommen_status(self._status_time, status)
        if isinstance(status, dict) and not idle_without_active_command(status):
            self._hwt_mission_seen = True
        if (CmdVelMissionGate._order_stopped(self)
                or not self._mission_authorized(status, time.monotonic())):
            # Nicht erst auf den naechsten Timer-Tick warten.
            if not self._search_authorized(time.monotonic()):
                guard = getattr(self, '_hwt_guard', None)
                hwt_ready = ((guard is None or guard.failure() is None)
                             and not getattr(self, '_hwt_resume_pending', False))
                # Umsehen: kein Nullbefehl zwischen zwei Drehbefehlen; der
                # Missionsdienst meldet im Leerlauf fuenfmal je Sekunde.
                if (not CmdVelMissionGate._diagnostic_input_authorized(
                        self, time.monotonic(), hwt_ready)
                        and not CmdVelMissionGate._look_around_open(
                            self, time.monotonic(), hwt_ready)):
                    _null_ausgeben(self)

    def _on_explore_status(self, message):
        """Only a new HOLD then RESUME from the existing Explorer opens a hold."""
        try:
            status = json.loads(message.data)
        except (ValueError, TypeError):
            return
        if not isinstance(status, dict):
            return
        sequence = status.get('hwt_recovery_sequence')
        if type(sequence) is not int or sequence < 0:
            return
        phase = status.get('phase')
        if (self._hwt_guard is not None
                and self._hwt_guard.health.recovery_state in
                ('HOLD', 'RECOVERY_VALIDATION', 'TERMINAL_FAULT')):
            self._hwt_resume_pending = True
        if (phase in ('we_hwt_hold', 'we_hwt_recovery_validation')
                and sequence >= self._hwt_seen_sequence):
            # Validation can become false again after an earlier resume
            # signal. Close immediately; the next release needs a new cmd.
            self._hwt_resume_pending = True
            self._hwt_hold_sequence = sequence
            self._hwt_seen_sequence = sequence
            return
        if not self._hwt_resume_pending:
            self._hwt_seen_sequence = max(self._hwt_seen_sequence, sequence)
            return
        # A recovered source gap before the first mission has no interrupted
        # Explorer task that could send RESUME. Accept fresh idle observers
        # only; after any mission, the existing HOLD/RESUME handshake applies.
        now = time.monotonic()
        if (not getattr(self, '_hwt_mission_seen', True)
                and status.get('state') == 'idle' and phase == 'idle'
                and sequence == 0 and self._hwt_hold_sequence is None
                and idle_without_active_command(self._status)
                and 0.0 <= now - self._status_time <= self._status_timeout
                and not getattr(self, '_allow_localization_search', True)
                and diagnostic_startup_at_rest(self)
                and self._hwt_guard.health.recovery_state == 'HEALTHY'
                and self._hwt_guard.health.source_failure() is None
                and all(value == 0.0 for value in (
                    self._command.linear.x, self._command.linear.y,
                    self._command.linear.z, self._command.angular.x,
                    self._command.angular.y, self._command.angular.z))):
            self._hwt_resume_pending = False
            self._hwt_resume_at = now
            return
        if (phase != 'we_hwt_resumed'
                or self._hwt_hold_sequence != sequence
                or self._hwt_guard.health.recovery_state != 'HEALTHY'
                or not self._allow_explore
                or not isinstance(self._status, dict)
                or self._status.get('state') != 'running'
                or not isinstance(self._status.get('active_command'), dict)
                or self._status['active_command'].get('type') != 'explore'):
            return
        self._hwt_resume_pending = False
        self._hwt_resume_at = time.monotonic()

    def _on_search_command(self, message):
        if getattr(self, '_look_around_enabled', False) is True:
            # Umsehen-Modus (allow_localization_search ist dann false): der
            # alte Suchmodus bleibt unberuehrt.
            self._on_look_around_command(message)
            return
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        if not localization_search_values_valid(
                values, self._search_max_linear, self._search_max_angular):
            self._search_command = Twist()
            self._search_command_time = None
            _null_ausgeben(self)
            self.get_logger().error(
                'Lokalisierungsbefehl verworfen: Suchgrenzen verletzt.')
            return
        now = time.monotonic()
        self._search_command = message
        self._search_command_time = now
        if abs(message.angular.z) > 1e-9 and self._search_started_at is None:
            self._search_started_at = now
            self._search_last_odom_xy = self._odom_xy
        elif message.linear.x > 1e-9 and self._search_started_at is None:
            self._search_started_at = now
            self._search_last_odom_xy = self._odom_xy

    def _on_odom(self, message):
        now = time.monotonic()
        xy = (message.pose.pose.position.x, message.pose.pose.position.y)
        if not all(math.isfinite(value) for value in xy):
            self._odom_xy = None
            self._odom_time = None
            _null_ausgeben(self)
            if getattr(self, '_look_around_enabled', False) is True:
                self._look_around_on_odom(now, message)
            if getattr(self, '_allow_freikommen', False) is True:
                self._freikommen_on_odom(now, message)
            return
        self._odom_xy = xy
        self._odom_time = now
        if self._search_started_at is not None:
            if self._search_last_odom_xy is not None:
                self._search_distance += math.dist(
                    self._search_last_odom_xy, xy)
            self._search_last_odom_xy = xy
            if self._search_distance > self._search_max_distance:
                _null_ausgeben(self)
        if getattr(self, '_look_around_enabled', False) is True:
            self._look_around_on_odom(now, message)
        if getattr(self, '_allow_freikommen', False) is True:
            self._freikommen_on_odom(now, message)

    def _on_stage3_diagnostic_command(self, message):
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        if not explore_direct_values_valid(
                values, self._explore_direct_max_linear,
                self._explore_direct_max_angular):
            self._stage3_command = Twist()
            self._stage3_command_time = None
            _null_ausgeben(self)
            self.get_logger().error(
                'Stage-3-Diagnosebefehl verworfen: nur vorwaerts oder '
                'Drehung auf der Stelle innerhalb der bestehenden '
                'Explore-Bewegungsgrenzen ist erlaubt.')
            return
        self._stage3_command = message
        self._stage3_command_time = time.monotonic()

    def _on_stage3_diagnostic_active(self, message):
        self._stage3_active = bool(message.data)
        self._stage3_active_time = time.monotonic()
        if self._stage3_active:
            # A used diagnostic has real motion history even without a
            # MissionManager mission. It must never receive startup recovery.
            self._hwt_mission_seen = True
        if not self._stage3_active:
            self._stage3_command = Twist()
            self._stage3_command_time = None
            _null_ausgeben(self)

    def _acknowledge_diagnostic_hold(self, _request, response):
        """Explicit LAB acknowledgement after recovery and measured stop.

        Never resume a command, clear a source fault, reset a budget or start
        a test. A separate, new diagnostic Trigger must still pass its checks.
        """
        now = time.monotonic()
        guard = self._hwt_guard
        okay = (self._allow_stage3_diagnostic and guard is not None
                and not self._stage3_active
                and self._stage3_active_time is not None
                and 0 <= now-self._stage3_active_time <= .25
                and idle_without_active_command(self._status)
                and 0 <= now-self._status_time <= self._status_timeout
                and estop_motion_authorized(self._estop_clear, self._estop_time,
                                           now, self._estop_timeout)
                and not self._allow_localization_search
                and self._motion_tf_authorized()
                and self._stage3_diagnostic_health_authorized(now)
                and all(v == 0. for v in (self._command.linear.x,
                    self._command.linear.y, self._command.linear.z,
                    self._command.angular.x, self._command.angular.y,
                    self._command.angular.z)))
        if okay:
            guard.refresh_current_wheel()
            guard.refresh_current_imu()
            with guard.health.lock:
                okay = (guard.health.motion_failure() is None
                        and guard.health.recovery_state == 'HEALTHY'
                        and guard.health.latched_fault is None
                        and diagnostic_startup_at_rest(self))
        response.success = bool(okay)
        if okay:
            self._stage3_command = Twist()
            self._stage3_command_time = None
            self._hwt_resume_pending = False
            self._hwt_resume_at = now
            response.message = 'Recovered LAB hold acknowledged at measured stop; new test required.'
        else:
            response.message = 'LAB acknowledgement rejected: current source/stop/idle/safety checks failed.'
        return response

    def _on_explore_map(self, _message):
        self._explore_map_time = time.monotonic()

    def _on_explore_scan(self, message):
        now = time.monotonic()
        # Erkundung und Stage-3-Diagnose: nur die Empfangszeit, unveraendert.
        self._explore_scan_time = now
        # Raumfahrt ohne VL53 (K-6): eigene Zeit nur fuer einen plausiblen
        # Scan. Ein unplausibler Scan (leer, NaN, falscher Frame, zu wenige
        # Strahlen) sperrt sofort, nicht erst nach dem Zeitlimit. Ohne
        # Schalter wird der Scan gar nicht ausgewertet.
        if getattr(self, '_room_motion_without_near_field', False) is True:
            self._room_scan_valid_time = (
                now if room_scan_plausible(
                    message, getattr(self, '_room_scan_frame', None),
                    getattr(self, '_room_scan_min_valid_points', None))
                else None)
        # Umsehen: eigene Zeit nur fuer einen plausiblen Scan mit freiem
        # Drehbereich; jeder andere Scan sperrt sofort.
        if getattr(self, '_look_around_enabled', False) is True:
            self._look_around_on_scan(now, message)
        # Freikommen: plausibler Scan und Punkte im Haltebereich StopVorne
        if getattr(self, '_allow_freikommen', False) is True:
            self._freikommen_on_scan(now, message)

    def _near_cloud(self, side, message):
        now = time.monotonic()
        stamp = (int(message.header.stamp.sec) * 1_000_000_000
                 + int(message.header.stamp.nanosec))
        age_ns = self.get_clock().now().nanoseconds - stamp
        fields = {field.name: field for field in message.fields}
        valid = (
            bool(message.header.frame_id)
            and message.height > 0 and message.point_step >= 12
            and message.row_step >= message.width * message.point_step
            and len(message.data) == message.height * message.row_step
            and all(name in fields and fields[name].datatype == 7
                    and fields[name].count == 1
                    and 0 <= fields[name].offset <= message.point_step - 4
                    for name in ('x', 'y', 'z'))
            and age_ns >= 0)
        if valid and message.width:
            endian = '>' if message.is_bigendian else '<'
            for row in range(message.height):
                for col in range(message.width):
                    offset = row * message.row_step + col * message.point_step
                    point = tuple(struct.unpack_from(
                        endian + 'f', message.data,
                        offset + fields[name].offset)[0]
                        for name in ('x', 'y', 'z'))
                    if (not all(math.isfinite(value) for value in point)
                            or sum(value * value for value in point) == 0.0):
                        valid = False
                        break
                if not valid:
                    break
        if valid:
            clouds = self._near_clouds[side]
            clouds[stamp] = (now, now - age_ns / 1_000_000_000)
            for older in sorted(clouds)[:-3]:
                del clouds[older]
        else:
            self._near_clouds[side].clear()
        if side == 'left':
            self._explore_left_time = now if valid else None
        else:
            self._explore_right_time = now if valid else None

    def _on_explore_left(self, message):
        self._near_cloud('left', message)

    def _on_explore_right(self, message):
        self._near_cloud('right', message)

    def _on_near_status(self, message):
        now = time.monotonic()
        stamp = (int(message.header.stamp.sec) * 1_000_000_000
                 + int(message.header.stamp.nanosec))
        age_ns = self.get_clock().now().nanoseconds - stamp
        observed = (
            now - age_ns / 1_000_000_000
            if message.header.frame_id == 'base_link' and age_ns >= 0
            else None)
        self._near_statuses[stamp] = (message, now, observed)
        for older in sorted(self._near_statuses)[:-3]:
            del self._near_statuses[older]

    def _near_quality_authorized(self, now):
        if not self._near_statuses:
            return False
        latest, latest_received, latest_observed = self._near_statuses[
            max(self._near_statuses)]
        # A newly reported failure stops immediately, even while a previous
        # complete triplet is still inside its normal freshness window.
        if (any(value is None or not 0 <= now - value <=
                self._explore_sensor_timeout
                for value in (latest_received, latest_observed))
                or not all(getattr(latest, f'{side}_frame_healthy')
                           for side in ('left', 'right'))):
            return False
        for stamp in sorted(self._near_statuses, reverse=True):
            status, received, observed = self._near_statuses[stamp]
            if (any(value is None or not 0 <= now - value <=
                    self._explore_sensor_timeout
                    for value in (received, observed))
                    or not all(getattr(status, f'{side}_frame_healthy')
                               for side in ('left', 'right'))):
                continue
            paired = True
            for side in ('left', 'right'):
                cloud = self._near_clouds[side].get(stamp)
                if (cloud is None or any(
                        not 0 <= now - value <= self._explore_sensor_timeout
                        for value in cloud)):
                    paired = False
                    break
            if paired:
                return True
        return False

    def _near_field_waived(self):
        """Laborprobe ohne VL53: nur fuer die begrenzten Kanaele des Explorers."""
        return (getattr(self, '_require_near_field', True) is False
                and self._command_source in NEAR_FIELD_WAIVABLE_SOURCES)

    def _room_near_field_waived(self, now):
        """Raumfahrt ohne VL53 (K-6): nur Nav2-Befehle bei frischem Laser.

        Massgeblich ist die Zeit des letzten plausiblen Laserscans
        (_room_scan_valid_time), nicht die blosse Empfangszeit.
        """
        enabled = getattr(self, '_room_motion_without_near_field', False)
        return enabled is True and room_near_field_waiver_authorized(
            enabled, getattr(self, '_require_near_field', True),
            self._command_source,
            getattr(self, '_room_scan_valid_time', None), now,
            self._explore_sensor_timeout)

    def _explore_health_authorized(self, now):
        waived = self._near_field_waived()
        return ((waived or self._near_quality_authorized(now))
                and explore_health_authorized(
                    self._allow_explore,
                    self._explore_map_time,
                    self._explore_scan_time,
                    self._explore_left_time,
                    self._explore_right_time,
                    self._odom_time,
                    now,
                    self._explore_map_timeout,
                    self._explore_sensor_timeout,
                    self._explore_odom_timeout,
                    allow_stale_map_for_scan=(
                        self._command_source == 'explore_scan'),
                    require_near_field=not waived))

    def _stage3_diagnostic_health_authorized(self, now):
        return self._near_quality_authorized(now) and explore_health_authorized(
            True,
            self._explore_map_time,
            self._explore_scan_time,
            self._explore_left_time,
            self._explore_right_time,
            self._odom_time,
            now,
            self._explore_map_timeout,
            self._explore_sensor_timeout,
            self._explore_odom_timeout)

    def _mission_authorized(self, status, now):
        return (
            (room_motion_authorized(status)
             and (self._near_quality_authorized(now)
                  or self._room_near_field_waived(now)))
            or (
                explore_motion_authorized(status, self._allow_explore)
                and self._explore_health_authorized(now)
            )
        )

    def _on_localization(self, message):
        was_ready = self._localization_ready
        self._localization_ready = message.data is True
        self._localization_time = time.monotonic()
        if (was_ready and not self._localization_ready
                and getattr(self, '_look_around_enabled', False) is True):
            self._look_around_release_over(self._localization_time)
        if self._localization_ready:
            self._ever_localized = True
            if not was_ready:
                # Die Freigabe beendet eine laufende Lokalisierungssuche
                # sofort. Nur an der Flanke: localization_guard meldet fuenfmal
                # je Sekunde, und ein Nullbefehl bei jeder Meldung schob
                # waehrend einer Raumfahrt Nullen zwischen die Nav2-Befehle
                # (K-6b-Simulation: Saegezahn hinter dem velocity_smoother).
                # Die Suche bleibt danach ohnehin gesperrt (ever_localized).
                _null_ausgeben(self)
                if getattr(self, '_look_around_enabled', False) is True:
                    # Freigabe: Umsehen sofort beenden; das Budget des
                    # Verlusts beginnt von vorn (nur hier, nie durch den
                    # Waechter), mit den Schritten erst nach einer langen
                    # Freigabe (_look_around_release_over).
                    self._look_around_end(
                        self._localization_time, 'Freigabe der Lage')
                    self._look_around_ready_since = self._localization_time
                    if not self._look_around_step_on():
                        self._look_around_refill()
        elif self._require_localization and (
                was_ready or not self._allow_localization_search):
            # Lokalisierungsverlust ist ein unmittelbarer, harter Gate-Stopp.
            # Umsehen: keine Null zwischen zwei Drehbefehlen bei
            # wiederholtem "nicht bereit" (fuenfmal je Sekunde); die
            # Verlust-Flanke stoppt immer.
            if was_ready or not CmdVelMissionGate._look_around_open(
                    self, self._localization_time):
                _null_ausgeben(self)
        if getattr(self, '_allow_freikommen', False) is True:
            # Freigabe der Lage weg: Spur leer, Rueckfahrt sofort null
            self._freikommen_localization(
                self._localization_time, self._localization_ready)

    def _order_stopped(self):
        """Hat ein NOT-AUS den Auftrag im Missionsstatus getroffen?

        Er faehrt dann nie weiter, auch wenn der Missionsdienst den NOT-AUS
        verpasst hat (Rechenstau) und ihn weiter als laufend meldet. Ohne
        auftrag_nr im Status unbekannt: wie bisher.
        """
        order = getattr(self, '_estop_order', None)
        return order is not None and order_number(self._status) == order

    def _on_estop(self, message):
        self._estop_clear = message.data is False
        self._estop_time = time.monotonic()
        if not self._estop_clear:
            self._estop_order = order_number(self._status)
            _null_ausgeben(self)
            if getattr(self, '_look_around_enabled', False) is True:
                # NOT-AUS verbraucht das Fenster (auch ein angebotenes) und
                # sperrt jedes weitere bis zum naechsten Auftrag, auch wenn
                # die Lage gerade freigegeben ist: Wer ihn loest, nachdem er
                # Amadeus verschoben hat, rechnet nicht mit einer Bewegung.
                self._look_around_lock(self._estop_time, 'notaus')
        if getattr(self, '_allow_freikommen', False) is True:
            self._freikommen_estop(self._estop_time, self._estop_clear)

    def _search_authorized(self, now):
        return localization_search_authorized(
            self._allow_localization_search,
            self._localization_ready,
            self._ever_localized,
            self._localization_time,
            self._search_command_time,
            self._search_started_at,
            self._odom_time,
            self._search_distance,
            now,
            self._localization_timeout,
            self._command_timeout,
            self._search_odom_timeout,
            self._search_max_duration,
            self._search_max_distance)

    def _motion_tf_authorized(self):
        if not receive_current_tf(getattr(self, '_tf_listener', None)):
            return False
        try:
            map_transform = self._tf_buffer.lookup_transform(
                self._global_frame, self._base_frame, Time())
            base_transform = self._tf_buffer.lookup_transform(
                self._odom_frame, self._base_frame, Time())
        except TransformException:
            return False
        now_ns = self.get_clock().now().nanoseconds
        def stamp_ns(transform):
            stamp = transform.header.stamp
            return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)
        return (
            transform_motion_authorized(
                stamp_ns(map_transform), now_ns,
                self._motion_map_tf_timeout)
            and transform_motion_authorized(
                stamp_ns(base_transform), now_ns,
                self._motion_base_tf_timeout)
        )

    def _diagnostic_input_authorized(self, now, hwt_ready):
        if not getattr(self, '_allow_stage3_diagnostic', False):
            return False
        return stage3_diagnostic_authorized(
            True, self._stage3_active, self._stage3_active_time,
            self._stage3_command_time, self._status, self._status_time,
            now, self._status_timeout, self._stage3_diagnostic_health_authorized(now),
            estop_motion_authorized(self._estop_clear, self._estop_time,
                                   now, self._estop_timeout),
            hwt_ready, self._motion_tf_authorized())

    def destroy_node(self):
        worker = getattr(self, '_hwt_status_worker', None)
        if worker is not None:
            worker.close()
        return super().destroy_node()

    def _hwt_silence_tick(self, health_status):
        """Merken, ob die Motoren in diesem Halt zu lange geschwiegen haben.

        Gilt bis zum Ende der Sperre (nur noch ohne Auftrag zu loesen); ein
        zweiter, kurzer Halt davor hebt es nicht auf.
        """
        stand = health_status['selbstheilung']
        if not getattr(self, '_hwt_resume_pending', False):
            self._hwt_neuer_auftrag = False
        elif (hwt_silent_too_long(health_status)
                and not getattr(self, '_hwt_neuer_auftrag', False)):
            self._hwt_neuer_auftrag = True
            self.get_logger().warn(
                'Motoren haben laenger als '
                f'{HWT_WEITERFAHRT_RADLUECKE_S:.0f} s nicht geantwortet: Diese '
                'Fahrt geht nicht von selbst weiter, erst ein neuer Auftrag.')
        if (getattr(self, '_hwt_neuer_auftrag', False) is True
                and getattr(self, '_look_around_enabled', False) is True):
            # in jedem Takt, bis die Sperre des Tors geloest ist
            self._look_around_lock(time.monotonic(), 'motoren_stumm')
        stand['neuer_auftrag_noetig'] = getattr(self, '_hwt_neuer_auftrag', False)

    def _hwt_release_tick(self, now, health_status):
        """HWT-Sperre ohne Erkunder nach HWT_FREIGABE_RUHE_S Ruhe loesen.

        Jede verletzte Bedingung setzt die Dauer zurueck. Ein Fehler in
        diesem Zweig laesst die Sperre stehen (fail closed). Mit
        hwt_selbstheilung geht eine laufende Raumfahrt nach
        HWT_WEITERFAHRT_RUHE_S weiter (hwt_running_trip_release_ready); beide
        Wege schliessen sich ueber den Zustand des Missionsdienstes aus.
        """
        fahrt = False
        try:
            ready = hwt_release_without_explorer_ready(self, now, health_status)
            if not ready:
                fahrt = hwt_running_trip_release_ready(self, now, health_status)
        except Exception as error:  # noqa: BLE001 - neuer Zweig, fail closed
            self._hwt_release_since = None
            self.get_logger().warn(
                f'HWT-Sperre ohne Erkunder: Pruefung fehlgeschlagen ({error!r}); '
                'Sperre bleibt.')
            return
        if not (ready or fahrt):
            self._hwt_release_since = None
            return
        since = getattr(self, '_hwt_release_since', None)
        if (since is None or now < since
                or fahrt is not getattr(self, '_hwt_release_fahrt', False)):
            self._hwt_release_since = now
            self._hwt_release_fahrt = fahrt
            return
        if now - since < (HWT_WEITERFAHRT_RUHE_S if fahrt else HWT_FREIGABE_RUHE_S):
            return
        self._hwt_release_since = None
        if getattr(self, '_look_around_enabled', False) is True:
            # Ein Fenster aus der Zeit der Sperre dreht nie: das angebotene
            # und ein laufendes verbrauchen; erst ein neues darf drehen.
            self._look_around_end(now, 'HWT-Sperre geloest', offered=True)
        self._hwt_resume_pending = False
        self._hwt_hold_sequence = None
        self._hwt_resume_at = now
        if fahrt:
            stand = (health_status.get('selbstheilung') or {})
            self.get_logger().warn(
                'Sensoren wieder gesund: Die laufende Raumfahrt geht weiter '
                f"(Halt {stand.get('letzter_halt_s') or 0.0:.1f} s, "
                f"{stand.get('halte_im_fenster')} Halt(e) in "
                f"{stand.get('fenster_s') or 0.0:.0f} s).")
            return
        wartend = room_trip_waiting(self._status)
        self.get_logger().info(
            'HWT-Sperre ohne Erkunder geloest: Quellen gesund, '
            f"{'die Raumfahrt wartet' if wartend else 'kein Auftrag'}, "
            f'{HWT_FREIGABE_RUHE_S:.1f} s Stillstand; '
            + ('ihr naechster Fahrbefehl gilt wieder.' if wartend
               else 'erst ein neuer Auftrag faehrt.'))

    def _publish(self):
        now = time.monotonic()
        guard = getattr(self, '_hwt_guard', None)
        hwt_failure = None
        health_status = None
        if guard is not None:
            guard.refresh_passive_wheel()
            # DDS take/callback groups must not be acquired while owning the
            # health mutex: a dispatched source callback may already own its
            # group and be waiting for that same mutex. Receive first, then
            # evaluate and capture one atomic decision under the health lock.
            guard.refresh_current_wheel()
            guard.refresh_current_imu()
            with guard.health.lock:
                hwt_failure = guard.health.motion_failure()
                # One source decision supplies both authorization and status.
                # A second evaluation while formatting could select another
                # sample and report a different state from the command check.
                health_status = {
                    'sources_ready': guard.health.last_source_failure is None,
                    'active_drive': guard.health.active_drive,
                    'latched_fault': guard.health.latched_fault,
                    # Event snapshots are immutable after capture. The queue
                    # owns this new view/list; no repeated deep copy under the
                    # source lock and no JSON or publisher I/O here.
                    'first_fault': guard.health._first_fault,
                    'last_fault': guard.health.last_fault,
                    'recovery_state': guard.health.recovery_state,
                    'hwt_recovery_attempts': guard.health.recovery_attempts,
                    'wheel_recovery_attempts': guard.health.wheel_recovery_attempts,
                    'recovery_attempt_limit_per_source': guard.health.recovery_attempt_limit,
                    'recovery_budget_s': guard.health.recovery_budget_s,
                    'recovery_events_tail': list(guard.health.recovery_events[-16:]),
                    'source_contract': guard.health.contract_diagnostics(time.monotonic()),
                }
                if getattr(self, '_hwt_selbstheilung', False) is True:
                    # keine Hoechstzahl, keine Gesamtfrist
                    health_status['recovery_attempt_limit_per_source'] = None
                    health_status['recovery_budget_s'] = None
                    health_status['selbstheilung'] = guard.health.healing_state(
                        time.monotonic())
        if (health_status is not None and (
                health_status['recovery_state'] in
                ('HOLD', 'RECOVERY_VALIDATION', 'TERMINAL_FAULT')
                # Motoren schweigen schon beim Start (Not-Halt am Geraet noch
                # gedrueckt): dieselbe Sperre wie bei einem Halt, sonst fuehre
                # Amadeus los, sobald ihn jemand loest.
                or (getattr(self, '_hwt_selbstheilung', False) is True
                    and health_status['recovery_state'] == 'STARTUP'
                    and hwt_silent_too_long(health_status)))):
            if not getattr(self, '_hwt_resume_pending', False):
                self._hwt_hold_sequence = None
                if getattr(self, '_hwt_selbstheilung', False) is True:
                    self.get_logger().warn(f'Sensorpruefung haelt an: {hwt_failure}')
            self._hwt_resume_pending = True
        if getattr(self, '_hwt_selbstheilung', False) is True and health_status is not None:
            CmdVelMissionGate._hwt_silence_tick(self, health_status)
        if getattr(self, '_look_around_enabled', False) is True and health_status is not None:
            health_status['umsehen_gesperrt'] = self._look_around_locked is not None
            health_status['umsehen_gesperrt_grund'] = self._look_around_locked
        if getattr(self, '_hwt_release_without_explorer', False) is True:
            CmdVelMissionGate._hwt_release_tick(self, now, health_status)
        hwt_motion_ready = (
            hwt_failure is None
            and not getattr(self, '_hwt_resume_pending', False))
        if health_status is not None:
            waiting = (HWT_FREIGABE_GRUND
                       if getattr(self, '_hwt_release_without_explorer', False) is True
                       else 'awaiting_explore_resume')
            health_status.update(
                hwt_motion_ready=hwt_motion_ready,
                reason=(hwt_failure or (waiting if not hwt_motion_ready
                                       else 'raw_sources_ready')),
                resume_sequence=self._hwt_hold_sequence)
            worker = getattr(self, '_hwt_status_worker', None)
            if worker is None:
                # Object-only unit fixtures; live HWT nodes always have worker.
                self._hwt_status_pub.publish(String(data=json.dumps(health_status)))
            elif (now >= self._hwt_diagnostic_next
                  or self._hwt_diagnostic_event != guard.health._event_sequence):
                self._hwt_diagnostic_next = now+.2
                self._hwt_diagnostic_event = guard.health._event_sequence
                worker.submit(health_status)
        estop_clear = estop_motion_authorized(
            self._estop_clear, self._estop_time, now, self._estop_timeout)
        order_stopped = CmdVelMissionGate._order_stopped(self)
        # Paket Annaeherung mit Freikommen: Der Kollisionsmonitor prueft gegen
        # die Kontur vom Knoten monitor_kontur; ohne frische volle Kontur faehrt
        # hier nur die Rueckfahrt selbst
        kontur_ok = CmdVelMissionGate._monitor_kontur_ok(self, now)
        if kontur_ok:
            self._monitor_kontur_fehlt_seit = None
        mission_authorized = (
            estop_clear
            and kontur_ok
            and not order_stopped
            and hwt_motion_ready
            and self._motion_tf_authorized()
            and self._mission_authorized(self._status, now)
            and now - self._status_time <= self._status_timeout
            and localization_motion_authorized(
                self._require_localization,
                self._localization_ready,
                self._localization_time,
                now,
                self._localization_timeout)
            )
        diagnostic_active = CmdVelMissionGate._diagnostic_input_authorized(
            self, now, hwt_motion_ready)
        command_fresh = (
            now - self._command_time <= self._command_timeout
            and (getattr(self, '_hwt_resume_at', None) is None
                 or self._command_time > self._hwt_resume_at))
        if not kontur_ok and command_fresh and _nonzero(self._command):
            self._monitor_kontur_melden(now)
        search_authorized = (estop_clear and self._search_authorized(now)
                             and kontur_ok and hwt_motion_ready
                             and self._near_quality_authorized(now))
        look_around = False
        if getattr(self, '_look_around_enabled', False) is True:
            self._look_around_expire(now)
            look_around = (estop_clear and kontur_ok and hwt_motion_ready
                           and self._look_around_authorized(now))
        freikommen_command, freikommen_wants = None, False
        freikommen_on = getattr(self, '_allow_freikommen', False) is True
        if freikommen_on:
            try:
                freikommen_command, freikommen_wants = self._freikommen_tick(
                    now, estop_clear and not order_stopped, hwt_motion_ready,
                    command_fresh)
            except Exception as error:  # noqa: BLE001 - neuer Zweig
                self._freikommen_error(now, error)
                freikommen_command, freikommen_wants = None, False
        if search_authorized:
            command = self._search_command
            mode = 'localization_search'
        elif look_around:
            command = self._look_around_command
            mode = LOOK_AROUND_MODE
            if _nonzero(command):
                if self._look_around_active is None:
                    # Erster freigegebener Drehbefehl: Fenster beginnt; das
                    # Tor zaehlt Fenster, Winkel, Weg und Dauer selbst.
                    forward = self._look_around_forward()
                    self._look_around_active = self._look_around_window
                    self._look_around_active_kind = look_around_kind(command)
                    self._look_around_started_at = now
                    self._look_around_turned = 0.0
                    self._look_around_drift = 0.0
                    self._look_around_reference = self._look_around_odom_pose
                    self._look_around_start = self._look_around_odom_pose
                    if forward:
                        self._look_around_steps_used += 1
                        text = (f'gerade vorwaerts (Schritt '
                                f'{self._look_around_steps_used} von '
                                f'{LOOK_AROUND_STEP_MAX_WINDOWS} in diesem '
                                'Verlust)')
                    else:
                        self._look_around_windows_used += 1
                        text = (f'(Fenster {self._look_around_windows_used} von '
                                f'{self._look_around_max_windows} in diesem '
                                'Verlust)')
                    self.get_logger().warn(
                        f'Umsehen-Fenster {self._look_around_active} beginnt '
                        f'{text}.')
                # Der Anlaufpfad des HWT-Waechters nimmt an, dass ohne
                # Mission nichts fuhr (wie bei der Stage-3-Diagnose).
                self._hwt_mission_seen = True
        elif diagnostic_active:
            command = self._stage3_command
            mode = 'stage3_diagnostic'
        elif freikommen_command is not None:
            command = freikommen_command
            mode = FREIKOMMEN_MODE
        elif (mission_authorized and command_fresh
              and not (freikommen_wants and _nonzero(self._command))):
            # Mit Freikommen: frischer Rueckwaertsbefehl und frischer
            # Nav2-Befehl ungleich null zugleich ergeben null (Konflikt).
            command = self._command
            mode = 'mission'
            if (getattr(self, '_look_around_locked', None) is not None
                    and _nonzero(command)):
                # Nach einem Halt durch einen Menschen faehrt nur ein neuer
                # Auftrag: Jemand hat Amadeus wieder losgeschickt.
                self._look_around_locked = None
        else:
            command = Twist()
            mode = 'blocked'
        if (freikommen_on and mode != FREIKOMMEN_MODE
                and getattr(self, '_freikommen_active', False)):
            # ein Modus mit hoeherem Rang: die Rueckfahrt endet
            self._freikommen_end(now, 'konflikt')
        self._publisher.publish(command)
        if freikommen_on and getattr(self, '_allow_freikommen_gebogen', False) is True:
            try:
                self._gebogen_nach_ausgabe(now, command, mode)
            except Exception as error:  # noqa: BLE001
                self._freikommen_error(now, error)
        if mode != self._mode:
            self.get_logger().warn(f'Fahrtor-Modus: {mode}')
            self._mode = mode
        if freikommen_on:
            try:
                self._freikommen_publish_stand(now)
            except Exception as error:  # noqa: BLE001
                self._freikommen_error(now, error)


def spin_passive_gate(executor, stop_requested=lambda: False):
    """Give independent source workers a bounded scheduling opportunity.

    Older Humble MultiThreadedExecutor.spin() can busy-poll a blocked default
    callback group and starve its own ready source workers. This yield changes
    no message time or health deadline; a delayed real source still fails.
    """
    while executor.context.ok() and not stop_requested():
        executor.spin_once(timeout_sec=.02)
        time.sleep(.001)


def main(args=None):
    rclpy.init(args=args)
    node = CmdVelMissionGate()
    executor = (MultiThreadedExecutor(num_threads=3)
                if node._hwt_source_cb is not None else SingleThreadedExecutor())
    executor.add_node(node)
    try:
        if node._hwt_source_cb is not None:
            spin_passive_gate(executor)
        else:
            executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        # Humble kann beim globalen SIGINT waehrend take_message() statt der
        # vorgesehenen ExternalShutdownException einen RuntimeError werfen.
        # Echte RuntimeError im laufenden Kontext bleiben sichtbar.
        if rclpy.ok():
            raise
    finally:
        executor.shutdown()
        if rclpy.ok():
            try:
                node._publisher.publish(Twist())
            except RCLError:
                # Bei globalem SIGINT kann rclpy.ok() noch kurz True liefern,
                # obwohl der Publisher-Kontext bereits ungueltig ist.
                pass
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

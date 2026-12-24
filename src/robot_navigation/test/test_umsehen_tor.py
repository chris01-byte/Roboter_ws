"""Fahrtor: Umsehen, reines Drehen auf der Stelle (Paket Wiederfinden, Commit 26).

Entwurf Wiederfinden 2.7 (Schutzbereich). Der Schalter
allow_look_around_unseen_rear (Vorgabe false, nur beim Start setzbar) laesst
auf dem Sucheingang /cmd_vel_localization_raw nur reines Drehen durch, und nur
wenn alle neun Bedingungen zugleich gelten:

1. Schalter an, /localization/ready frisch und false;
2. in diesem Lauf schon einmal freigegeben (nie vor der ersten Freigabe);
3. Budget je Verlust: 3 Fenster, 300 Grad, zurueck nur an der Freigabe-Flanke;
4. Fenster-Nummer frisch, > 0, groesser als jede verbrauchte, nie kleiner als
   die hoechste gesehene;
5. Pause: 1,0 s Stillstand laut /odom vor einem neuen Fenster;
6. Missionsstatus frisch, Zustand idle, success, failed oder canceled
   (Erlaubnisliste), cancel_pending genau False;
7. Befehl (0,25 s) und Odometrie (0,5 s) frisch;
8. plausibler Scan hoechstens 0,8 s alt und Drehbereich darin frei;
9. Budget des Fensters: 20 s, 100 Grad, 0,05 m.

Dazu NOT-AUS frei und HWT-Waechter bereit. Aufbau wie
test_raumfahrt_ohne_nahbereich_tor.py: Tor ueber __new__ mit den Vorgaben aus
__init__, Zeit gespielt; echte Knoten nur lokal in der Testdomaene.
"""
import json
import math
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String, UInt32

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import turn_area  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import (  # noqa: E402
    LOOK_AROUND_MISSION_STATES,
    LOOK_AROUND_MODE,
    LOOK_AROUND_REAR_CORNER_M,
    LOOK_AROUND_STANDSTILL_ANGULAR_RADPS,
    LOOK_AROUND_STANDSTILL_LINEAR_MPS,
    CmdVelMissionGate,
    look_around_authorized,
    look_around_limits_checked,
    look_around_parameters_checked,
    look_around_values_valid,
)
import referenz_werkzeug as R  # noqa: E402

JETZT = 1000.0
IDLE = {'state': 'idle', 'phase': 'idle', 'active_command': None,
        'cancel_pending': False}
ROOM = {'state': 'running', 'phase': 'fahre_zum_raum',
        'active_command': {'type': 'go_to_room', 'room': 'Raum A'},
        'cancel_pending': False}
DREHEN = 0.15
LASER_TF = ((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.pi / 4),
                                 math.cos(math.pi / 4)))
STRAHLEN = 2160
MAST = range(336, 745)         # stl27l.yaml 236..304 nativ: 56..124 Grad im Scan, hinten
READ_ONLY = (
    'allow_look_around_unseen_rear', 'look_around_window_topic',
    'look_around_max_angular', 'look_around_max_angle_deg',
    'look_around_max_duration_s', 'look_around_max_drift_m',
    'look_around_ring_m', 'look_around_ring_max_points',
    'look_around_max_windows', 'look_around_max_total_angle_deg',
    'look_around_min_pause_s')
VORGABEN = {
    'look_around_window_topic': '/localization/look_around_window',
    'look_around_max_angular': 0.15, 'look_around_max_angle_deg': 100.0,
    'look_around_max_duration_s': 20.0, 'look_around_max_drift_m': 0.05,
    'look_around_ring_m': 0.50, 'look_around_ring_max_points': 3,
    'look_around_max_windows': 3, 'look_around_max_total_angle_deg': 300.0,
    'look_around_min_pause_s': 1.0}
RAUMFAHRT = (
    'require_localization:=true', 'allow_localization_search:=false',
    'require_near_field:=false', 'room_motion_without_near_field:=true',
    'allow_explore_mission:=false', 'allow_stage3_motion_diagnostic:=false')


class Uhr:
    """Gespielte Zeit fuer das Tormodul (time.monotonic)."""

    def __init__(self, now=JETZT):
        self.now = float(now)

    def monotonic(self):
        return self.now

    def time(self):
        return 1.8e9 + self.now

    def sleep(self, _seconds):
        return None


@pytest.fixture
def uhr(monkeypatch):
    clock = Uhr()
    monkeypatch.setattr(tor_modul, 'time', clock)
    return clock


def twist(linear_x=0.0, angular_z=0.0, linear_y=0.0):
    message = Twist()
    message.linear.x = float(linear_x)
    message.linear.y = float(linear_y)
    message.angular.z = float(angular_z)
    return message


def odom(x=0.0, y=0.0, yaw=0.0, v=0.0, w=0.0):
    message = Odometry()
    message.header.frame_id = 'odom'
    message.pose.pose.position.x = float(x)
    message.pose.pose.position.y = float(y)
    message.pose.pose.orientation.z = math.sin(yaw / 2.0)
    message.pose.pose.orientation.w = math.cos(yaw / 2.0)
    message.twist.twist.linear.x = float(v)
    message.twist.twist.angular.z = float(w)
    return message


def laser_scan(ranges=None, frame='laser_frame'):
    """Wie /scan_normiert: 2160 Strahlen, Mast als NaN, sonst 3 m."""
    if ranges is None:
        ranges = [math.nan if index in MAST else 3.0
                  for index in range(STRAHLEN)]
    scan = LaserScan()
    scan.header.frame_id = frame
    scan.angle_min = 0.0
    scan.angle_max = 2.0 * math.pi
    scan.angle_increment = 2.0 * math.pi / STRAHLEN
    scan.range_min = 0.02
    scan.range_max = 25.0
    scan.ranges = ranges
    return scan


def scan_mit_punkten(anzahl, abstand=0.20):
    """Gesunder Scan mit anzahl Strahlen 0,20 m voraus vom Laser (im Ring)."""
    ranges = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    vorn = round((0.0 - math.pi / 2) % (2 * math.pi) / (2 * math.pi / STRAHLEN))
    for k in range(anzahl):
        ranges[(vorn + k) % STRAHLEN] = abstand
    return laser_scan(ranges)


def scan_mit_gegenstand(y, x0=0.05, x1=0.15, anzahl=None):
    """Gesunder Scan, dazu ein Gegenstand auf der Linie y (base_link) von x0
    bis x1: jeder Strahl, der sie dort trifft, endet dort (hoechstens anzahl
    Strahlen). y 0,245: 1,5 cm neben der echten linken Flanke (0,23 m), in
    der gepolsterten Kontur (0,25 m), nicht im Ring."""
    lx, ly = LASER_TF[0][0], LASER_TF[0][1]
    ranges = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    treffer = 0
    for index in range(STRAHLEN):
        if index in MAST or (anzahl is not None and treffer >= anzahl):
            continue
        richtung = index * 2.0 * math.pi / STRAHLEN + math.pi / 2.0
        sinus = math.sin(richtung)
        if abs(sinus) < 1e-6:
            continue
        r = (y - ly) / sinus
        if r <= 0.02:
            continue
        if x0 <= lx + r * math.cos(richtung) <= x1:
            ranges[index] = r
            treffer += 1
    return laser_scan(ranges), treffer


def is_zero(message):
    return all(value == 0.0 for value in (
        message.linear.x, message.linear.y, message.linear.z,
        message.angular.x, message.angular.y, message.angular.z))


def make_gate(uhr, *, window=1, ready=False, ever=True, status=IDLE,
              standing_for=2.0):
    """Tor mit Umsehen; alles frisch und frei, Fenster 1 angeboten.

    Vorgaben wie CmdVelMissionGate.__init__ und _setup_look_around (ein
    Test mit echtem __init__ haelt sie gleich).
    """
    now = uhr.now
    gate = CmdVelMissionGate.__new__(CmdVelMissionGate)
    output, log = [], []
    gate._publisher = SimpleNamespace(publish=output.append)
    logger = SimpleNamespace(warn=log.append, error=log.append, info=log.append)
    gate._logger = logger
    gate.get_logger = lambda: logger
    gate._room_motion_without_near_field = True
    gate._require_near_field = False
    gate._room_scan_frame = 'laser_frame'
    gate._room_scan_min_valid_points = 50
    gate._status_timeout = 1.0
    gate._command_timeout = 0.25
    gate._localization_timeout = 1.0
    gate._explore_map_timeout = 5.0
    gate._explore_sensor_timeout = 0.8
    gate._explore_odom_timeout = 0.8
    gate._estop_timeout = 1.0
    gate._explore_scan_max_angular = 0.15
    gate._explore_direct_max_linear = 0.08
    gate._explore_direct_max_angular = 0.10
    gate._search_max_angular = 0.15
    gate._search_max_linear = 0.04
    gate._search_max_duration = 110.0
    gate._search_max_distance = 0.35
    gate._search_odom_timeout = 0.5
    gate._require_localization = True
    gate._allow_explore = False
    gate._allow_localization_search = False
    gate._allow_stage3_diagnostic = False
    gate._hwt_guard = None
    gate._hwt_resume_pending = False
    gate._hwt_hold_sequence = None
    gate._hwt_resume_at = None
    gate._hwt_mission_seen = False
    gate._mode = 'blocked'
    gate._status = status
    gate._status_time = now
    gate._command = Twist()
    gate._command_time = 0.0
    gate._command_source = 'none'
    gate._estop_clear = True
    gate._estop_time = now
    gate._localization_ready = ready
    gate._localization_time = now
    gate._ever_localized = ever
    gate._search_command = Twist()
    gate._search_command_time = None
    gate._search_started_at = None
    gate._search_last_odom_xy = None
    gate._search_distance = 0.0
    gate._odom_xy = (0.0, 0.0)
    gate._odom_time = now
    gate._explore_map_time = None
    gate._explore_scan_time = now
    gate._room_scan_valid_time = now
    gate._explore_left_time = gate._explore_right_time = None
    gate._near_clouds = {'left': {}, 'right': {}}
    gate._near_statuses = {}
    gate._stage3_active = False
    gate._stage3_active_time = None
    gate._stage3_command = Twist()
    gate._stage3_command_time = None
    gate._motion_tf_authorized = lambda: True
    gate._tf_buffer = SimpleNamespace(lookup_transform=_tf_fehlt)
    # Umsehen: Vorgaben aus _setup_look_around
    gate._look_around_enabled = True
    gate._look_around_max_angular = 0.15
    gate._look_around_max_angle = math.radians(100.0)
    gate._look_around_max_duration = 20.0
    gate._look_around_max_drift = 0.05
    gate._look_around_ring_m = turn_area.RING_M
    gate._look_around_ring_max_points = turn_area.RING_MAX_POINTS
    gate._look_around_max_windows = 3
    gate._look_around_max_total = math.radians(300.0)
    gate._look_around_min_pause = 1.0
    CmdVelMissionGate._init_look_around_state(gate)
    gate._look_around_laser_pose = LASER_TF
    gate._look_around_ring_clear_at = now
    gate._look_around_ring_points = 0
    gate._look_around_odom_pose = (0.0, 0.0, 0.0)
    gate._look_around_odom_time = now
    gate._look_around_standing_since = (
        None if standing_for is None else now - standing_for)
    if window:
        gate._look_around_window = window
        gate._look_around_window_time = now
        gate._look_around_highest_window = window
    gate._look_around_command = twist(angular_z=DREHEN)
    gate._look_around_command_time = now
    return gate, output, log


def _tf_fehlt(*_args, **_kwargs):
    from tf2_ros import TransformException
    raise TransformException('kein TF im Test')


def dreht(gate, output, speed=DREHEN):
    return (output and output[-1].angular.z == speed
            and output[-1].linear.x == 0.0
            and gate._mode == LOOK_AROUND_MODE)


def gesperrt(gate, output):
    return output and is_zero(output[-1]) and gate._mode != LOOK_AROUND_MODE


def frische_eingaenge(gate, uhr, *, yaw=None, w=0.0, status=IDLE,
                      ready=False, window=None, command=DREHEN):
    """Ein Satz Eingaben ueber die echten Callbacks zur jetzigen Zeit."""
    gate._on_localization(Bool(data=ready))
    gate._on_status(String(data=json.dumps(status)))
    gate._on_estop(Bool(data=False))
    gate._on_look_around_window(UInt32(
        data=gate._look_around_window if window is None else window))
    gate._on_explore_scan(laser_scan())
    pose = gate._look_around_odom_pose
    gate._on_odom(odom(yaw=pose[2] if yaw is None else yaw, w=w))
    if command is not None:
        gate._on_search_command(twist(angular_z=command))


def drehe_fenster(gate, output, uhr, grad, *, schritt_s=0.05):
    """Dreht mit 0,15 rad/s (Gier aus /odom), bis grad erreicht oder gesperrt.

    Gibt die gesendeten Befehle zurueck."""
    gesendet = []
    yaw = gate._look_around_odom_pose[2]
    ziel = yaw + math.radians(grad)
    while yaw < ziel:
        uhr.now += schritt_s
        # erst der Befehl und der Takt, dann folgt die Drehung (/odom)
        start = len(output)
        gate._on_search_command(twist(angular_z=DREHEN))
        gate._on_explore_scan(laser_scan())
        gate._on_localization(Bool(data=False))
        gate._on_look_around_window(UInt32(data=gate._look_around_window))
        gate._on_estop(Bool(data=False))
        gate._on_status(String(data=json.dumps(IDLE)))
        gate._publish()
        gesendet.extend(output[start:])
        if gate._mode != LOOK_AROUND_MODE:
            break
        yaw = min(ziel, yaw + DREHEN * schritt_s)
        start = len(output)
        gate._on_odom(odom(yaw=yaw, w=DREHEN))
        gesendet.extend(output[start:])
        if gate._look_around_active is None:
            break
    return gesendet


def stillstand(gate, uhr, sekunden, *, schritt_s=0.1, window=None):
    """Steht sekunden lang still (Odometrie, Status, Fenster frisch)."""
    ende = uhr.now + sekunden
    while uhr.now < ende - 1e-9:
        uhr.now += schritt_s
        pose = gate._look_around_odom_pose
        gate._on_odom(odom(yaw=pose[2]))
        gate._on_localization(Bool(data=False))
        gate._on_status(String(data=json.dumps(IDLE)))
        gate._on_estop(Bool(data=False))
        gate._on_explore_scan(laser_scan())
        gate._on_look_around_window(UInt32(
            data=gate._look_around_window if window is None else window))


# ---------------------------------------------------------------------------
# Reine Funktionen
# ---------------------------------------------------------------------------
def test_werte_nur_reines_drehen():
    for values in ((0.0,) * 5 + (0.15,), (0.0,) * 5 + (-0.15,), (0.0,) * 6,
                   (1e-10, -1e-10, 0.0, 0.0, 0.0, 0.1)):
        assert look_around_values_valid(values, 0.15), values
    for values in (
            (0.01,) + (0.0,) * 5, (-0.01,) + (0.0,) * 5,     # vor, zurueck
            (0.0, 0.01, 0.0, 0.0, 0.0, 0.0),                 # seitlich
            (0.0, 0.0, 0.01, 0.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 0.01, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0, 0.01, 0.0),
            (0.0,) * 5 + (0.151,), (0.0,) * 5 + (-0.151,),
            (0.0,) * 5 + (math.nan,), (math.nan,) + (0.0,) * 5,
            (0.0,) * 5 + (math.inf,), (0.0,) * 5, (0.0,) * 7,
            (0.0,) * 5 + (True,)):
        assert not look_around_values_valid(values, 0.15), values
    for grenze in (0.0, -0.15, math.nan, math.inf, True, None, '0.15'):
        assert not look_around_values_valid((0.0,) * 5 + (0.1,), grenze), grenze


def _kwargs(**changes):
    now = 100.0
    base = dict(
        enabled=True, ready=False, ever_ready=True,
        localization_received_at=now - 0.1, window_id=2,
        window_received_at=now - 0.1, highest_window_id=2,
        consumed_window_id=1, active_window_id=None, windows_used=1,
        total_turned_rad=math.radians(90.0), standing_since=now - 3.0,
        last_window_ended_at=now - 1.5, mission_status=dict(IDLE),
        mission_status_at=now - 0.1, command_received_at=now - 0.05,
        odom_received_at=now - 0.05, ring_clear_at=now - 0.1,
        started_at=None, turned_rad=0.0, drift_m=0.0, now=now,
        localization_timeout_s=1.0, window_timeout_s=1.0,
        status_timeout_s=1.0, command_timeout_s=0.25, odom_timeout_s=0.5,
        sensor_timeout_s=0.8, max_duration_s=20.0,
        max_angle_rad=math.radians(100.0), max_drift_m=0.05, max_windows=3,
        max_total_angle_rad=math.radians(300.0), min_pause_s=1.0)
    base.update(changes)
    return base


def _laufend(**changes):
    """Fenster 2 laeuft seit 5 s, 45 Grad gedreht."""
    return _kwargs(**{
        'active_window_id': 2, 'started_at': 95.0, 'windows_used': 2,
        'turned_rad': math.radians(45.0), 'drift_m': 0.01,
        'total_turned_rad': math.radians(135.0), 'standing_since': None,
        **changes})


# Jede der neun Bedingungen einzeln falsch: nie frei.
BEDINGUNGEN = {
    # 1. Schalter, ready frisch und false
    'Schalter aus': {'enabled': False}, 'Schalter 1': {'enabled': 1},
    'ready true': {'ready': True}, 'ready None': {'ready': None},
    'ready alt': {'localization_received_at': 98.9},
    'ready nie': {'localization_received_at': None},
    'ready aus der Zukunft': {'localization_received_at': 100.5},
    # 2. nie vor der ersten Freigabe
    'nie zuvor freigegeben': {'ever_ready': False},
    'ever_ready None': {'ever_ready': None},
    # 3. Budget je Verlust
    'drei Fenster verbraucht': {'windows_used': 3},
    'Gesamtwinkel erreicht': {'total_turned_rad': math.radians(300.0)},
    # 4. Fenster-Nummer
    'Fenster 0': {'window_id': 0, 'highest_window_id': 0},
    'Fenster alt': {'window_received_at': 98.9},
    'Fenster nie': {'window_received_at': None},
    'Fenster verbraucht': {'window_id': 1, 'highest_window_id': 1},
    'Nummer kleiner als die hoechste': {'window_id': 2, 'highest_window_id': 3},
    'Nummer kein int': {'window_id': 2.0},
    # 5. Pause
    'kein Stillstand': {'standing_since': None},
    'Stillstand zu kurz': {'standing_since': 99.2},
    'Pause seit Fensterende zu kurz': {'last_window_ended_at': 99.5},
    # 6. Missionsstatus
    'Mission laeuft': {'mission_status': dict(ROOM)},
    'Abbruch anhaengig': {'mission_status': {**IDLE, 'cancel_pending': True}},
    'Status alt': {'mission_status_at': 98.9},
    'Status nie': {'mission_status_at': None},
    'Status kein Objekt': {'mission_status': None},
    # 7. Befehl und Odometrie frisch
    'Befehl alt': {'command_received_at': 99.7},
    'Befehl nie': {'command_received_at': None},
    'Odometrie alt': {'odom_received_at': 99.4},
    'Odometrie nie': {'odom_received_at': None},
    # 8. Scan plausibel und Ring frei
    'Scan alt oder Ring belegt': {'ring_clear_at': 99.1},
    'nie ein freier Ring': {'ring_clear_at': None},
}
LAUFEND = {
    # 9. Budget des Fensters
    'Dauer ueber 20 s': {'started_at': 79.9},
    'Winkel ueber 100 Grad': {'turned_rad': math.radians(100.5)},
    'Weg ueber 0,05 m': {'drift_m': 0.051},
    # 3. auch waehrend des Fensters
    'Gesamtwinkel ueber 300 Grad': {'total_turned_rad': math.radians(300.5)},
    'mehr Fenster als erlaubt': {'windows_used': 4},
    # 4. laufendes Fenster: nur dessen Nummer
    'andere Nummer als das laufende': {'window_id': 3, 'highest_window_id': 3},
    'laufend ohne Start': {'started_at': None},
}


def test_frei_nur_wenn_alles_gilt():
    assert look_around_authorized(**_kwargs())
    assert look_around_authorized(**_laufend())
    # Grenzen genau: noch frei
    assert look_around_authorized(**_kwargs(standing_since=99.0,
                                            last_window_ended_at=None))
    assert look_around_authorized(**_laufend(started_at=80.0,
                                             turned_rad=math.radians(100.0),
                                             drift_m=0.05))
    assert look_around_authorized(**_kwargs(windows_used=2))
    assert look_around_authorized(**_laufend(windows_used=3))


@pytest.mark.parametrize('name', sorted(BEDINGUNGEN))
def test_jede_bedingung_einzeln_sperrt(name):
    assert not look_around_authorized(**_kwargs(**BEDINGUNGEN[name])), name


@pytest.mark.parametrize('name', sorted(LAUFEND))
def test_jede_bedingung_im_laufenden_fenster_sperrt(name):
    assert not look_around_authorized(**_laufend(**LAUFEND[name])), name


# Bedingung 6 als Erlaubnisliste (Gegenpruefung bau/umsehen, Befund 2): ein
# fehlender, unbekannter oder kuenftiger Zustand sperrt, ebenso ein
# cancel_pending, das nicht genau False ist.
STATUS_GESPERRT = {
    'ohne state': {'cancel_pending': False},
    'state None': {'state': None, 'cancel_pending': False},
    'state gross geschrieben': {'state': 'RUNNING', 'cancel_pending': False},
    'state unbekannt': {'state': 'starting', 'cancel_pending': False,
                        'active_command': {'type': 'go_to_room'}},
    'state kein Text': {'state': 1, 'cancel_pending': False},
    'state als Liste': {'state': ['idle'], 'cancel_pending': False},
    'ohne cancel_pending': {'state': 'idle'},
    'cancel_pending None': {'state': 'idle', 'cancel_pending': None},
    'cancel_pending als Text': {'state': 'idle', 'cancel_pending': 'false'},
    'cancel_pending 0': {'state': 'idle', 'cancel_pending': 0},
    'leer': {},
}


def test_missionszustaende_wie_der_missionsdienst():
    """Erlaubt sind genau die Zustaende des mission_manager ausser running."""
    import re
    quelle = (PACKAGE_ROOT.parents[1] / 'src' / 'mission_manager'
              / 'mission_manager' / 'mission_manager_node.py').read_text(
                  encoding='utf-8')
    zustaende = set(re.findall(r"self\.state = '(\w+)'", quelle))
    zustaende |= set(re.findall(r"self\._finish\(\s*'(\w+)'", quelle))
    assert zustaende == {'idle', 'running', 'success', 'failed', 'canceled'}
    assert LOOK_AROUND_MISSION_STATES == zustaende - {'running'}


@pytest.mark.parametrize('zustand', sorted(LOOK_AROUND_MISSION_STATES))
def test_missionsstatus_ohne_fahrt_frei(zustand):
    status = {'state': zustand, 'cancel_pending': False}
    assert look_around_authorized(**_kwargs(mission_status=status))
    assert look_around_authorized(**_laufend(mission_status=status))


@pytest.mark.parametrize('name', sorted(STATUS_GESPERRT))
def test_missionsstatus_nur_aus_der_erlaubnisliste(name):
    status = STATUS_GESPERRT[name]
    assert not look_around_authorized(**_kwargs(mission_status=status)), name
    assert not look_around_authorized(**_laufend(mission_status=status)), name


@pytest.mark.parametrize('name', sorted(STATUS_GESPERRT))
def test_missionsstatus_ausserhalb_der_liste_sperrt_das_tor(uhr, name):
    gate, output, _ = make_gate(uhr)
    uhr.now += 0.05
    gate._on_status(String(data=json.dumps(STATUS_GESPERRT[name])))
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output), name
    assert gate._look_around_active is None


def test_unbrauchbare_grenzen_sperren():
    for name in ('localization_timeout_s', 'window_timeout_s',
                 'status_timeout_s', 'command_timeout_s', 'odom_timeout_s',
                 'sensor_timeout_s', 'max_duration_s', 'max_angle_rad',
                 'max_drift_m', 'max_total_angle_rad', 'min_pause_s'):
        for value in (0.0, -1.0, math.nan, math.inf, True, None):
            assert not look_around_authorized(**_kwargs(**{name: value})), (
                name, value)
    for value in (math.nan, None):
        assert not look_around_authorized(**_kwargs(now=value))
    assert not look_around_authorized(**_kwargs(max_windows=-1))
    assert not look_around_authorized(**_kwargs(max_windows=True))


def test_startpruefung_rein():
    assert look_around_parameters_checked(False, True, False, False, False) is False
    assert look_around_parameters_checked(True, False, True, False, True) is True
    assert look_around_parameters_checked(True, False, True, True, False) is True
    for value in ('true', 1, 0, None, 1.0):
        with pytest.raises(ValueError, match='true oder false'):
            look_around_parameters_checked(value, False, True, True, False)
    for search in (True, None, 1):
        with pytest.raises(ValueError, match='allow_localization_search'):
            look_around_parameters_checked(True, search, True, True, False)
    for localization in (False, None, 1):
        with pytest.raises(ValueError, match='require_localization'):
            look_around_parameters_checked(True, False, localization, True, False)
    with pytest.raises(ValueError, match='room_motion_without_near_field'):
        look_around_parameters_checked(True, False, True, False, False)
    with pytest.raises(ValueError, match='allow_stage3_motion_diagnostic'):
        look_around_parameters_checked(True, False, True, True, False, True)


def test_grenzen_beim_start_und_heckecke():
    werte = look_around_limits_checked(0.15, 100.0, 20.0, 0.05, 0.5, 3, 3,
                                       300.0, 1.0)
    assert werte['max_angle_rad'] == pytest.approx(math.radians(100.0))
    assert werte['max_total_angle_rad'] == pytest.approx(math.radians(300.0))
    # Heckecke 0,282 m: 0,15 rad/s = 4,2 cm/s, unter 0,05 m/s; 0,18 nicht.
    assert LOOK_AROUND_REAR_CORNER_M == pytest.approx(0.282, abs=5e-4)
    assert 0.15 * LOOK_AROUND_REAR_CORNER_M == pytest.approx(0.042, abs=5e-4)
    with pytest.raises(ValueError, match='Heckecke'):
        look_around_limits_checked(0.18, 100.0, 20.0, 0.05, 0.5, 3, 3, 300.0, 1.0)
    for index, falsch in ((0, 0.0), (1, 361.0), (1, -1.0), (2, math.inf),
                          (3, 0.0), (4, math.nan), (5, -1), (5, 3.0),
                          (6, 0), (6, True), (7, 0.0), (8, 0.0)):
        args = [0.15, 100.0, 20.0, 0.05, 0.5, 3, 3, 300.0, 1.0]
        args[index] = falsch
        with pytest.raises(ValueError):
            look_around_limits_checked(*args)


def test_stillstand_wie_der_ablauf():
    from robot_navigation import relocalization_policy as ablauf
    assert LOOK_AROUND_STANDSTILL_LINEAR_MPS == ablauf.STANDSTILL_LINEAR_MPS
    assert LOOK_AROUND_STANDSTILL_ANGULAR_RADPS == ablauf.STANDSTILL_ANGULAR_RADPS


# ---------------------------------------------------------------------------
# Tor mit Umsehen: freigegeben und jede Sperre einzeln
# ---------------------------------------------------------------------------
def test_alles_frei_dreht(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    assert gate._look_around_active == 1
    assert gate._look_around_windows_used == 1
    # erster freigegebener Drehbefehl: der HWT-Anlaufpfad gilt nicht mehr
    assert gate._hwt_mission_seen is True


def _hwt(art):
    failure = 'wheel_stale' if art == 'fehler' else None
    health = SimpleNamespace(
        lock=threading.Lock(), motion_failure=lambda: failure,
        last_source_failure=failure, active_drive=True, latched_fault=None,
        _first_fault=None, last_fault=failure,
        recovery_state='HOLD' if art == 'halt' else 'HEALTHY',
        recovery_attempts=0, wheel_recovery_attempts=0,
        recovery_attempt_limit=2, recovery_budget_s=30.0, recovery_events=[],
        contract_diagnostics=lambda now: {}, _event_sequence=0)
    return SimpleNamespace(
        health=health, failure=lambda: failure,
        refresh_passive_wheel=lambda: None, refresh_current_wheel=lambda: None,
        refresh_current_imu=lambda: None)


def _sperre(name, gate, uhr):
    now = uhr.now
    if name == 'NOT-AUS gedrueckt':
        gate._estop_clear = False
    elif name == 'NOT-AUS alt':
        gate._estop_time = now - 1.5
    elif name == 'NOT-AUS nie':
        gate._estop_clear = gate._estop_time = None
    elif name == 'HWT-Fehler':
        gate._hwt_guard = _hwt('fehler')
        gate._hwt_status_pub = SimpleNamespace(publish=lambda _m: None)
        gate._hwt_status_worker = None
    elif name == 'HWT-Halt':
        gate._hwt_guard = _hwt('halt')
        gate._hwt_status_pub = SimpleNamespace(publish=lambda _m: None)
        gate._hwt_status_worker = None
    elif name == 'HWT wartet auf Wiederanlauf':
        gate._hwt_resume_pending = True
    elif name == 'Befehl vor dem HWT-Wiederanlauf':
        gate._hwt_resume_at = gate._look_around_command_time
    elif name == 'ready true':
        gate._localization_ready = True
    elif name == 'ready alt':
        gate._localization_time = now - 1.5
    elif name == 'nie zuvor lokalisiert':
        gate._ever_localized = False
    elif name == 'Fenster 0':
        gate._look_around_window = 0
    elif name == 'Fenster alt':
        gate._look_around_window_time = now - 1.5
    elif name == 'Fenster verbraucht':
        gate._look_around_consumed = 1
    elif name == 'Nummer nicht die hoechste':
        gate._look_around_highest_window = 2
    elif name == 'Mission laeuft':
        gate._status = dict(ROOM)
    elif name == 'Abbruch anhaengig':
        gate._status = {**IDLE, 'cancel_pending': True}
    elif name == 'Status alt':
        gate._status_time = now - 1.5
    elif name == 'Befehl alt':
        gate._look_around_command_time = now - 0.3
    elif name == 'Odometrie alt':
        gate._look_around_odom_time = now - 0.6
    elif name == 'Scan alt':
        gate._look_around_ring_clear_at = now - 0.9
    elif name == 'Scan unplausibel':
        gate._on_explore_scan(laser_scan([math.nan] * STRAHLEN))
    elif name == 'Scan im falschen Rahmen':
        gate._on_explore_scan(laser_scan(frame='base_link'))
    elif name == 'Ring nicht frei':
        gate._on_explore_scan(scan_mit_punkten(4))
    elif name == 'Laserlage fehlt':
        gate._look_around_laser_pose = None
        gate._on_explore_scan(laser_scan())
    elif name == 'kein Stillstand':
        gate._look_around_standing_since = None
    elif name == 'Stillstand zu kurz':
        gate._look_around_standing_since = now - 0.5
    elif name == 'drei Fenster verbraucht':
        gate._look_around_windows_used = 3
    elif name == 'Gesamtwinkel verbraucht':
        gate._look_around_total_turned = math.radians(300.0)
    else:
        raise KeyError(name)


SPERREN = (
    'NOT-AUS gedrueckt', 'NOT-AUS alt', 'NOT-AUS nie', 'HWT-Fehler',
    'HWT-Halt', 'HWT wartet auf Wiederanlauf',
    'Befehl vor dem HWT-Wiederanlauf', 'ready true', 'ready alt',
    'nie zuvor lokalisiert', 'Fenster 0', 'Fenster alt', 'Fenster verbraucht',
    'Nummer nicht die hoechste', 'Mission laeuft', 'Abbruch anhaengig',
    'Status alt', 'Befehl alt', 'Odometrie alt', 'Scan alt',
    'Scan unplausibel', 'Scan im falschen Rahmen', 'Ring nicht frei',
    'Laserlage fehlt', 'kein Stillstand', 'Stillstand zu kurz',
    'drei Fenster verbraucht', 'Gesamtwinkel verbraucht')


@pytest.mark.parametrize('name', SPERREN)
def test_jede_sperre_einzeln_sperrt_das_tor(uhr, name):
    # Gegenprobe: dasselbe Tor dreht ohne die Sperre.
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    gate, output, _ = make_gate(uhr)
    _sperre(name, gate, uhr)
    used = gate._look_around_windows_used
    gate._publish()
    assert gesperrt(gate, output), name
    assert gate._look_around_active is None
    assert gate._look_around_windows_used == used


def test_ring_mit_drei_punkten_frei_mit_vier_nicht(uhr):
    for punkte, frei in ((0, True), (3, True), (4, False), (40, False)):
        gate, output, _ = make_gate(uhr)
        gate._on_explore_scan(scan_mit_punkten(punkte))
        assert gate._look_around_ring_points == punkte
        assert (gate._look_around_ring_clear_at is not None) is frei
        gate._publish()
        assert bool(dreht(gate, output)) is frei, punkte


def test_gegenstand_im_polster_neben_der_flanke_sperrt(uhr):
    """Gegenpruefung bau/umsehen, Befund 1: Ein Gegenstand 1,5 cm neben der
    echten Flanke liegt in der gepolsterten Kontur, nicht im Ring. Die echte
    Kontur dreht nach 7,5 Grad in ihn hinein; der Kollisionsmonitor (StopVorne
    ab x 0,31) sieht ihn nie. Er sperrt wie beim Start im Pruefwerkzeug: mehr
    als 3 Punkte in der Kontur sind nicht frei."""
    scan, treffer = scan_mit_gegenstand(0.245)
    assert treffer > turn_area.OWN_MAX_POINTS
    gate, output, _ = make_gate(uhr)
    gate._on_explore_scan(scan)
    assert gate._look_around_ring_points == 0
    assert gate._look_around_own_points == treffer
    assert gate._look_around_ring_clear_at is None
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)
    assert gate._look_around_active is None
    # Gegenprobe: derselbe Gegenstand 4 cm neben der Flanke liegt im Ring
    scan, treffer = scan_mit_gegenstand(0.27)
    gate, output, _ = make_gate(uhr)
    gate._on_explore_scan(scan)
    assert gate._look_around_ring_points == treffer
    assert gate._look_around_own_points == 0
    gate._publish()
    assert gesperrt(gate, output)
    # Wie beim Start: bis 3 Punkte in der Kontur (Halter, Kabel) frei, 4 nicht
    for punkte, frei in ((0, True), (3, True), (4, False)):
        scan, treffer = scan_mit_gegenstand(0.245, anzahl=punkte)
        assert treffer == punkte
        gate, output, _ = make_gate(uhr)
        gate._on_explore_scan(scan)
        assert gate._look_around_own_points == punkte
        assert (gate._look_around_ring_clear_at is not None) is frei, punkte
        gate._publish()
        assert bool(dreht(gate, output)) is frei, punkte


def test_gegenstand_im_polster_waehrend_des_drehens_null_im_naechsten_takt(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    uhr.now += 0.05
    gate._on_explore_scan(scan_mit_gegenstand(0.245)[0])
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)


def test_laserlage_kommt_einmal_aus_tf(uhr):
    gate, output, _ = make_gate(uhr)
    gate._look_around_laser_pose = None
    abfragen = []

    def lookup(target, source, _when):
        abfragen.append((target, source))
        t = SimpleNamespace(x=0.245, y=0.0, z=0.66)
        r = SimpleNamespace(x=0.0, y=0.0, z=math.sin(math.pi / 4),
                            w=math.cos(math.pi / 4))
        return SimpleNamespace(transform=SimpleNamespace(translation=t, rotation=r))

    gate._tf_buffer = SimpleNamespace(lookup_transform=lookup)
    gate._base_frame = 'base_link'
    for _ in range(3):
        gate._on_explore_scan(laser_scan())
    assert abfragen == [('base_link', 'laser_frame')]
    gate._publish()
    assert dreht(gate, output)
    # eine unbrauchbare Lage (kein Einheitsquaternion) bleibt gesperrt
    gate, output, _ = make_gate(uhr)
    gate._look_around_laser_pose = None

    def kaputt(*_args):
        t = SimpleNamespace(x=0.245, y=0.0, z=0.66)
        r = SimpleNamespace(x=0.0, y=0.0, z=0.0, w=2.0)
        return SimpleNamespace(transform=SimpleNamespace(translation=t, rotation=r))

    gate._tf_buffer = SimpleNamespace(lookup_transform=kaputt)
    gate._base_frame = 'base_link'
    gate._on_explore_scan(laser_scan())
    assert gate._look_around_ring_clear_at is None
    gate._publish()
    assert gesperrt(gate, output)


# ---------------------------------------------------------------------------
# Befehle
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('falsch', [
    twist(linear_x=0.02, angular_z=0.1), twist(linear_x=-0.02),
    twist(linear_y=0.01, angular_z=0.1), twist(angular_z=0.2),
    twist(angular_z=math.nan)])
def test_befehl_ausser_drehen_verworfen_null_fenster_verbraucht(uhr, falsch):
    gate, output, log = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    gate._on_search_command(falsch)
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._look_around_consumed == 1
    assert gate._look_around_active is None
    assert any('Umsehen-Befehl verworfen' in str(line) for line in log)
    # danach dreht dasselbe Fenster auch mit gueltigem Befehl nicht mehr
    uhr.now += 0.05
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)


def test_falscher_befehl_vor_dem_ersten_drehen_verbraucht_das_angebot(uhr):
    gate, output, _ = make_gate(uhr)
    gate._on_search_command(twist(linear_x=0.02))
    assert gate._look_around_consumed == 1
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)


def test_umsehen_oeffnet_nie_den_missions_oder_alten_suchzweig(uhr):
    gate, output, _ = make_gate(uhr)
    # frischer Nav2-Befehl liegt an: mit ready false gibt es keine Mission
    gate._on_command(twist(linear_x=0.05, angular_z=0.1))
    gate._publish()
    assert dreht(gate, output)
    assert not gate._search_authorized(uhr.now)
    # der alte Suchzustand bleibt unberuehrt
    assert gate._search_command_time is None
    assert gate._search_started_at is None
    # mit laufender Raumfahrt (ready true) faehrt die Mission, nie das Umsehen
    gate, output, _ = make_gate(uhr, ready=True, status=ROOM)
    gate._room_scan_valid_time = uhr.now
    gate._on_command(twist(linear_x=0.05, angular_z=0.1))
    gate._publish()
    assert gate._mode == 'mission' and output[-1].linear.x == 0.05


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------
def test_budget_des_fensters_winkel(uhr):
    gate, output, _ = make_gate(uhr)
    gesendet = drehe_fenster(gate, output, uhr, 110.0)
    assert gate._look_around_active is None
    assert gate._look_around_consumed == 1
    assert is_zero(output[-1])
    # gedreht wurde knapp ueber 100 Grad, nie darueber hinaus befohlen
    assert math.degrees(gate._look_around_total_turned) == pytest.approx(
        100.0, abs=1.0)
    assert sum(1 for m in gesendet if m.angular.z == DREHEN) > 100


def test_budget_des_fensters_dauer(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    # 20 s ohne messbare Drehung (Raeder stehen): noch frei bis 20 s
    while uhr.now < JETZT + 20.0 - 1e-9:
        uhr.now += 0.05
        frische_eingaenge(gate, uhr, w=0.0)
        gate._publish()
    assert dreht(gate, output)
    uhr.now += 0.06
    frische_eingaenge(gate, uhr, w=0.0)
    gate._publish()
    assert gesperrt(gate, output)
    assert gate._look_around_consumed == 1


def test_budget_des_fensters_weg(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    for x in (0.02, 0.04, 0.05):
        uhr.now += 0.05
        gate._on_odom(odom(x=x, w=DREHEN))
        gate._on_search_command(twist(angular_z=DREHEN))
        gate._publish()
        assert dreht(gate, output), x
    count = len(output)
    uhr.now += 0.05
    gate._on_odom(odom(x=0.051, w=DREHEN))
    # sofort im Callback: Null, Fenster verbraucht
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._look_around_consumed == 1
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)


def _naechstes_fenster(gate, output, uhr, nummer, grad=90.0, pause=1.1):
    stillstand(gate, uhr, 0.3)                       # Waechter schliesst
    stillstand(gate, uhr, 0.2, window=0)
    stillstand(gate, uhr, pause, window=nummer)      # neues Fenster, Pause
    return drehe_fenster(gate, output, uhr, grad)


def test_budget_des_verlusts_drei_fenster(uhr):
    gate, output, _ = make_gate(uhr)
    drehe_fenster(gate, output, uhr, 90.0)
    assert gate._look_around_windows_used == 1
    for nummer in (2, 3):
        _naechstes_fenster(gate, output, uhr, nummer)
        assert gate._look_around_windows_used == nummer
    # viertes Fenster gesperrt, auch mit steigenden Nummern eines
    # fehlerhaften Waechters
    for nummer in (4, 5, 6, 50):
        gesendet = _naechstes_fenster(gate, output, uhr, nummer, grad=10.0)
        assert all(is_zero(m) for m in gesendet), nummer
        assert gate._mode != LOOK_AROUND_MODE
        assert gate._look_around_windows_used == 3
    # nur die Freigabe-Flanke setzt zurueck
    gate._on_localization(Bool(data=True))
    assert gate._look_around_windows_used == 0
    assert gate._look_around_total_turned == 0.0
    gate._on_localization(Bool(data=False))
    _naechstes_fenster(gate, output, uhr, 51, grad=20.0)
    assert gate._look_around_windows_used == 1


def test_budget_des_verlusts_gesamtwinkel(uhr):
    gate, output, _ = make_gate(uhr)
    gate._look_around_max_windows = 10            # nur der Winkel begrenzt
    drehe_fenster(gate, output, uhr, 100.0)
    for nummer in (2, 3):
        _naechstes_fenster(gate, output, uhr, nummer, grad=100.0)
    assert math.degrees(gate._look_around_total_turned) == pytest.approx(
        300.0, abs=1.0)
    gesendet = _naechstes_fenster(gate, output, uhr, 4, grad=10.0)
    assert all(is_zero(m) for m in gesendet)
    assert gate._look_around_windows_used == 3


def test_waechter_kann_das_budget_nicht_zuruecksetzen(uhr):
    """Fenster-Nummern, Schliessen und Wiederoeffnen aendern nichts am Budget."""
    gate, output, _ = make_gate(uhr)
    drehe_fenster(gate, output, uhr, 90.0)
    for nummer in (2, 3):
        _naechstes_fenster(gate, output, uhr, nummer)
    for window in (0, 0, 7, 0, 8):
        gate._on_look_around_window(UInt32(data=window))
    assert gate._look_around_windows_used == 3
    assert gate._look_around_total_turned > math.radians(260.0)


def test_pause_vor_dem_zweiten_fenster(uhr):
    gate, output, _ = make_gate(uhr)
    drehe_fenster(gate, output, uhr, 90.0)
    stillstand(gate, uhr, 0.2, window=0)          # Waechter schliesst Fenster 1
    assert gate._look_around_consumed == 1
    ende = gate._look_around_ended_at             # erster Schritt von stillstand
    # Fenster 2 sofort: Stillstand seit dem Ende noch keine 1,0 s
    stillstand(gate, uhr, 0.5, window=2)
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)
    stillstand(gate, uhr, 0.3, window=2)          # 0,9 s nach dem Ende
    assert uhr.now - ende == pytest.approx(0.9)
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)
    stillstand(gate, uhr, 0.2, window=2)          # 1,1 s
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert dreht(gate, output)
    assert gate._look_around_active == 2
    # Bewegung unterbricht die Pause
    gate2, output2, _ = make_gate(uhr)
    drehe_fenster(gate2, output2, uhr, 90.0)
    stillstand(gate2, uhr, 0.2, window=0)
    stillstand(gate2, uhr, 0.8, window=2)
    gate2._on_odom(odom(yaw=gate2._look_around_odom_pose[2], v=0.01))
    stillstand(gate2, uhr, 0.5, window=2)
    gate2._on_search_command(twist(angular_z=DREHEN))
    gate2._publish()
    assert gesperrt(gate2, output2)


def test_pause_verlangt_auch_stillstand_der_drehung(uhr):
    """Gegenpruefung bau/umsehen, Befund 3b: Stillstand fuer die Pause heisst
    auch keine Drehung. Meldet /odom nur Drehen (v 0, w 0,05 rad/s), bleibt
    ein neues Fenster gesperrt, so lange es dauert; erst 1,0 s echter
    Stillstand gibt es frei."""
    gate, output, _ = make_gate(uhr)
    drehe_fenster(gate, output, uhr, 90.0)
    stillstand(gate, uhr, 0.2, window=0)          # Waechter schliesst Fenster 1
    ende = uhr.now + 2.0
    while uhr.now < ende - 1e-9:                  # 2 s nur Drehung, kein Weg
        uhr.now += 0.1
        pose = gate._look_around_odom_pose
        gate._on_odom(odom(yaw=pose[2] + 0.005, w=0.05))
        gate._on_localization(Bool(data=False))
        gate._on_status(String(data=json.dumps(IDLE)))
        gate._on_estop(Bool(data=False))
        gate._on_explore_scan(laser_scan())
        gate._on_look_around_window(UInt32(data=2))
        gate._on_search_command(twist(angular_z=DREHEN))
        gate._publish()
        assert gesperrt(gate, output)
        assert gate._look_around_standing_since is None
    assert gate._look_around_active is None
    stillstand(gate, uhr, 0.9, window=2)          # 0,9 s still: noch gesperrt
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)
    stillstand(gate, uhr, 0.2, window=2)          # 1,1 s still: frei
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert dreht(gate, output)
    assert gate._look_around_active == 2


# ---------------------------------------------------------------------------
# Fenster-Nummern
# ---------------------------------------------------------------------------
def test_nummer_kleiner_oder_gleich_gesperrt(uhr):
    gate, output, _ = make_gate(uhr, window=5)
    drehe_fenster(gate, output, uhr, 90.0)
    stillstand(gate, uhr, 0.2, window=0)
    for nummer in (5, 4, 1):
        stillstand(gate, uhr, 1.2, window=nummer)
        gate._on_search_command(twist(angular_z=DREHEN))
        gate._publish()
        assert gesperrt(gate, output), nummer
    # eine noch nie gesehene, aber kleinere Nummer als die hoechste: gesperrt
    gate, output, _ = make_gate(uhr, window=3)
    gate._on_look_around_window(UInt32(data=7))
    gate._on_look_around_window(UInt32(data=4))
    gate._publish()
    assert gesperrt(gate, output)


def test_waechter_neustart_bleibt_gesperrt(uhr):
    gate, output, _ = make_gate(uhr)
    drehe_fenster(gate, output, uhr, 90.0)
    _naechstes_fenster(gate, output, uhr, 2)
    # Waechter startet neu: zaehlt wieder ab 1
    stillstand(gate, uhr, 2.0, window=0)
    for nummer in (1, 2):
        stillstand(gate, uhr, 1.2, window=nummer)
        gate._on_search_command(twist(angular_z=DREHEN))
        gate._publish()
        assert gesperrt(gate, output), nummer


def test_veraltete_nummer_im_fenster_verbraucht_es(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    uhr.now += 1.05                       # Waechter schweigt
    gate._look_around_command_time = uhr.now
    gate._look_around_odom_time = uhr.now
    gate._look_around_ring_clear_at = uhr.now
    gate._localization_time = gate._status_time = gate._estop_time = uhr.now
    gate._publish()
    assert gesperrt(gate, output)
    assert gate._look_around_consumed == 1
    # kommt dieselbe Nummer wieder, dreht sie nicht weiter
    gate._on_look_around_window(UInt32(data=1))
    gate._publish()
    assert gesperrt(gate, output)


def test_waechter_schliesst_das_fenster_null_sofort(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    gate._on_look_around_window(UInt32(data=0))
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._look_around_consumed == 1
    assert gate._look_around_ended_at == uhr.now


# ---------------------------------------------------------------------------
# NOT-AUS, Freigabe, Odometrie
# ---------------------------------------------------------------------------
def test_notaus_verbraucht_das_fenster_kein_wiederanlauf(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    gate._on_estop(Bool(data=True))
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._look_around_consumed == 1
    gate._publish()
    assert gesperrt(gate, output)
    # Loesen: dasselbe Fenster dreht nicht weiter
    uhr.now += 0.5
    frische_eingaenge(gate, uhr)
    gate._publish()
    assert gesperrt(gate, output)
    # auch kein neues Fenster: erst ein neuer Auftrag (Gegenpruefung 22.12.2026)
    stillstand(gate, uhr, 1.1, window=2)
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)


def test_notaus_vor_dem_drehen_verbraucht_das_angebot(uhr):
    gate, output, _ = make_gate(uhr)
    gate._on_estop(Bool(data=True))
    assert gate._look_around_consumed == 1
    gate._on_estop(Bool(data=False))
    gate._publish()
    assert gesperrt(gate, output)


def test_freigabe_beendet_das_umsehen_sofort_mit_null(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    gate._on_localization(Bool(data=True))
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._look_around_active is None
    assert gate._look_around_consumed == 1
    gate._publish()
    assert gesperrt(gate, output)


def test_verlust_flanke_stoppt_immer(uhr):
    gate, output, _ = make_gate(uhr, ready=True)
    count = len(output)
    gate._on_localization(Bool(data=False))
    assert len(output) == count + 1 and is_zero(output[-1])


def test_odometrie_nicht_endlich_beendet_das_fenster(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    gate._on_odom(odom(yaw=math.nan))
    assert gate._look_around_active is None and gate._look_around_consumed == 1
    gate._on_odom(odom(x=math.nan))
    assert len(output) >= count + 1 and is_zero(output[-1])
    gate._publish()
    assert gesperrt(gate, output)


def test_position_nicht_endlich_im_laufenden_fenster_beendet_es(uhr):
    """Gegenpruefung bau/umsehen, Befund 3a: /odom mit x = NaN (Gier endlich)
    im laufenden Fenster: sofort eine Null, das Fenster ist verbraucht, die
    Odometrie gilt als alt, der naechste Takt bleibt gesperrt."""
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    uhr.now += 0.02
    gate._on_odom(odom(x=math.nan, yaw=0.0, w=DREHEN))
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._look_around_active is None
    assert gate._look_around_consumed == 1
    assert gate._look_around_odom_time is None
    for _ in range(3):
        uhr.now += 0.05
        gate._on_search_command(twist(angular_z=DREHEN))
        gate._publish()
        assert gesperrt(gate, output)
    # auch y = NaN allein
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    gate._on_odom(odom(y=math.nan, yaw=0.0, w=DREHEN))
    assert is_zero(output[-1]) and gate._look_around_active is None
    uhr.now += 0.05
    gate._on_search_command(twist(angular_z=DREHEN))
    gate._publish()
    assert gesperrt(gate, output)


# ---------------------------------------------------------------------------
# Keine Nullen zwischen den Drehbefehlen
# ---------------------------------------------------------------------------
def test_keine_null_zwischen_den_drehbefehlen(uhr):
    gate, output, _ = make_gate(uhr)
    gate._publish()                          # erster Drehbefehl
    assert dreht(gate, output)
    start = len(output)
    yaw = 0.0
    for takt in range(200):                  # 10 s Takt 20 Hz
        uhr.now += 0.05
        yaw += DREHEN * 0.05 * 0.5           # Raeder folgen langsamer
        gate._on_odom(odom(yaw=yaw, w=DREHEN))
        gate._on_search_command(twist(angular_z=DREHEN))
        if takt % 4 == 0:                    # Waechter und Missionsdienst 5 Hz
            gate._on_localization(Bool(data=False))
            gate._on_status(String(data=json.dumps(IDLE)))
            gate._on_look_around_window(UInt32(data=1))
            gate._on_estop(Bool(data=False))
        if takt % 2 == 0:                    # Laser 10 Hz
            gate._on_explore_scan(laser_scan())
        gate._publish()
    gesendet = output[start:]
    assert len(gesendet) == 200
    assert all(m.angular.z == DREHEN for m in gesendet)
    assert gate._mode == LOOK_AROUND_MODE


def test_ohne_offenes_fenster_bleiben_die_nullen(uhr):
    """Gegenprobe: ohne Fenster senden Status und Waechter weiter Nullen."""
    gate, output, _ = make_gate(uhr, window=0)
    count = len(output)
    gate._on_localization(Bool(data=False))
    gate._on_status(String(data=json.dumps(IDLE)))
    assert len(output) == count + 2 and all(is_zero(m) for m in output[-2:])
    # mit Schalter aus wie heute (ohne Attribute des Umsehens)
    gate, output, _ = make_gate(uhr)
    gate._look_around_enabled = False
    count = len(output)
    gate._on_localization(Bool(data=False))
    gate._on_status(String(data=json.dumps(IDLE)))
    assert len(output) == count + 2


# ---------------------------------------------------------------------------
# Startpruefung und echte Knoten
# ---------------------------------------------------------------------------
class _LogRecorder:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append(
            (level, str(message)))


def _echtes_tor(monkeypatch, parameters):
    import rclpy
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1'
    assert os.environ.get('ROS_DOMAIN_ID', '0') not in ('', '0')
    recorder = _LogRecorder()
    monkeypatch.setattr(CmdVelMissionGate, 'get_logger', lambda self: recorder)
    args = ['--ros-args', '-r', '__node:=umsehen_tor_test',
            '-p', 'output_topic:=/umsehen_tor_test/cmd_vel_nav']
    for parameter in parameters:
        args += ['-p', parameter]
    rclpy.init(args=args)
    return rclpy, recorder


@pytest.mark.parametrize('parameters', [
    RAUMFAHRT + ('allow_look_around_unseen_rear:=true',),
    ('allow_look_around_unseen_rear:=true',),          # mit VL53-Pflicht
])
def test_echtes_tor_mit_schalter(monkeypatch, parameters):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._look_around_enabled is True
        for name in READ_ONLY:
            assert gate.describe_parameter(name).read_only is True, name
        for name, value in VORGABEN.items():
            assert gate.get_parameter(name).value == value, name
        # Vorgaben gleich denen des Testtors (make_gate)
        assert gate._look_around_max_angular == 0.15
        assert gate._look_around_max_angle == pytest.approx(math.radians(100.0))
        assert gate._look_around_max_duration == 20.0
        assert gate._look_around_max_drift == 0.05
        assert gate._look_around_ring_m == turn_area.RING_M
        assert gate._look_around_ring_max_points == turn_area.RING_MAX_POINTS
        assert gate._look_around_max_windows == 3
        assert gate._look_around_max_total == pytest.approx(math.radians(300.0))
        assert gate._look_around_min_pause == 1.0
        fenster = [s for s in gate.subscriptions
                   if s.topic_name == '/localization/look_around_window']
        assert len(fenster) == 1 and fenster[0].msg_type is UInt32
        assert fenster[0].callback == gate._on_look_around_window
        such = [s for s in gate.subscriptions
                if s.topic_name == '/cmd_vel_localization_raw']
        assert len(such) == 1 and such[0].callback == gate._on_search_command
        # kein neuer Sender
        assert sorted(p.topic_name for p in gate.publishers
                      if p.topic_name not in ('/rosout', '/parameter_events')) == [
            '/umsehen_tor_test/cmd_vel_nav']
        assert any('UMSEHEN freigegeben' in line for _, line in recorder.lines)
        # Startzustand: nichts angeboten, nichts verbraucht
        assert gate._look_around_window == 0
        assert gate._look_around_consumed == 0
        assert gate._look_around_active is None
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,error', [
    (('allow_look_around_unseen_rear:=true', 'allow_localization_search:=true'),
     'allow_localization_search'),
    (('allow_look_around_unseen_rear:=true', 'require_localization:=false'),
     'require_localization'),
    (('allow_look_around_unseen_rear:=true', 'require_near_field:=false'),
     'room_motion_without_near_field'),
    (('allow_look_around_unseen_rear:=true',
      'allow_stage3_motion_diagnostic:=true'), 'allow_stage3_motion_diagnostic'),
    (RAUMFAHRT + ('allow_look_around_unseen_rear:=true',
                  'look_around_max_angular:=0.2'), 'Heckecke'),
    (RAUMFAHRT + ('allow_look_around_unseen_rear:=true',
                  'look_around_max_windows:=0'), 'look_around_max_windows'),
    (RAUMFAHRT + ('allow_look_around_unseen_rear:=true',
                  "look_around_window_topic:=' '"), 'look_around_window_topic'),
    (('allow_look_around_unseen_rear:=ja',), None),
    (('allow_look_around_unseen_rear:=1',), None),
])
def test_echtes_tor_startet_nicht(monkeypatch, parameters, error):
    from rclpy.exceptions import InvalidParameterTypeException
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    try:
        if error is None:
            with pytest.raises(InvalidParameterTypeException):
                CmdVelMissionGate()
        else:
            with pytest.raises(ValueError, match=error):
                CmdVelMissionGate()
        assert not any('UMSEHEN' in line for _, line in recorder.lines)
    finally:
        if rclpy.ok():
            rclpy.shutdown()


def test_echtes_tor_lehnt_aenderung_zur_laufzeit_ab(monkeypatch):
    from rclpy.parameter import Parameter
    rclpy, _ = _echtes_tor(
        monkeypatch, RAUMFAHRT + ('allow_look_around_unseen_rear:=true',))
    gate = None
    try:
        gate = CmdVelMissionGate()
        for name, value in (('allow_look_around_unseen_rear', False),
                            ('look_around_max_angular', 0.1),
                            ('look_around_max_windows', 9),
                            ('look_around_window_topic', '/anders')):
            result, = gate.set_parameters([Parameter(name, value=value)])
            assert result.successful is False, name
            assert 'read-only' in result.reason
        assert gate._look_around_enabled is True
        assert gate._look_around_max_windows == 3
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters', [(), RAUMFAHRT])
def test_schalter_aus_themen_und_parameter_wie_heute(monkeypatch, parameters):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._look_around_enabled is False
        assert gate.get_parameter('allow_look_around_unseen_rear').value is False
        assert gate.describe_parameter(
            'allow_look_around_unseen_rear').read_only is True
        assert not [name for name in gate._parameters
                    if name.startswith('look_around_')]
        assert not [s for s in gate.subscriptions if s.msg_type is UInt32]
        assert not hasattr(gate, '_look_around_window')
        assert not any('UMSEHEN' in line for _, line in recorder.lines)
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def test_schalter_aus_ausgang_wie_referenz_auch_mit_fenster_nummern(monkeypatch):
    """Eingefrorenes Eingangsprodukt (Commit 1) mit zusaetzlichen
    Fenster-Nummern und Befehlen auf dem Sucheingang: Ausgang wie heute."""
    soll = R.tor_ausgang_dekodiert(R.referenz_lesen('tor_ausgang.json'))
    alt = R._ereignisse

    def mit_fenster(werte):
        events = list(alt(werte))
        # Fenster-Nummern wie vom Waechter: bei Schalter aus gibt es kein
        # Abonnement; ruft man den Callback trotzdem, aendert sich nichts.
        events.append((-0.12, '_on_look_around_window', UInt32(data=1)))
        events.append((-0.02, '_on_look_around_window', UInt32(data=2)))
        return sorted(events, key=lambda event: event[0])

    monkeypatch.setattr(R, '_ereignisse', mit_fenster)
    ist = R.tor_ausgang(R.tor_vorlagen())
    assert set(ist) == set(soll)
    abweichungen = [
        (key, index) for key in soll
        for index, (heute, jetzt) in enumerate(zip(soll[key], ist[key]))
        if heute != jetzt]
    assert not abweichungen, abweichungen[:5]


@pytest.mark.parametrize('sperre', [
    'NOT-AUS alt', 'NOT-AUS nie', 'HWT wartet auf Wiederanlauf', 'Fenster alt',
    'Ring nicht frei', 'Befehl alt'])
def test_offen_nur_mit_allen_sperren_sonst_nullen_aus_status_und_waechter(
        uhr, sperre):
    """Die zwei geaenderten Nullbefehl-Stellen fragen das ganze Umsehen."""
    gate, output, _ = make_gate(uhr)
    gate._publish()
    assert dreht(gate, output)
    count = len(output)
    gate._on_localization(Bool(data=False))
    gate._on_status(String(data=json.dumps(IDLE)))
    assert len(output) == count  # offen: keine Null
    _sperre(sperre, gate, uhr)
    count = len(output)
    gate._on_localization(Bool(data=False))
    gate._on_status(String(data=json.dumps(IDLE)))
    assert len(output) == count + 2 and all(is_zero(m) for m in output[-2:])

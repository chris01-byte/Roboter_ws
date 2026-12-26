"""Fahrtor: Raumfahrten ohne Nahsensoren (Handkartierung K-6b).

Der Schalter room_motion_without_near_field (Vorgabe false) laesst nur
Nav2-Befehle einer Raumfahrt (go_to_room) ohne VL53-Daten durch, nur bei
frischem, plausiblem Laserscan (/scan_normiert aus room_scan_frame mit
mindestens room_scan_min_valid_points gueltigen Strahlen, Regel des
Lokalisierungswaechters) und nur zusammen mit require_near_field:=false.
Schalter und Scanregeln gelten ab Start und sind danach nicht aenderbar
(read_only). NOT-AUS, TF, Missionsstatus, Lokalisierung, Befehlsalter,
HWT-Waechter, Erkundung, Lokalisierungssuche und Stage-3-Diagnose bleiben
unveraendert.
"""
import itertools
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_interfaces.msg import NearFieldStatus  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import (  # noqa: E402
    ROOM_SCAN_MIN_VALID_POINTS,
    CmdVelMissionGate,
    room_motion_authorized,
    room_motion_without_near_field_checked,
    room_near_field_waiver_authorized,
    room_scan_parameters_checked,
    room_scan_plausible,
)


ROOM = {'state': 'running', 'phase': 'fahre_zum_raum',
        'active_command': {'type': 'go_to_room', 'room': 'Labor'}}
ROOM_GOAL = {**ROOM, 'phase': 'nav2_ziel_senden'}
EXPLORE = {'state': 'running', 'phase': 'Explore',
           'active_command': {'type': 'explore'}}
IDLE = {'state': 'idle', 'active_command': None}
LASER_TIMEOUT_S = 0.8  # explore_sensor_timeout_s, Vorgabe im Tor
LASER_FRAME = 'laser_frame'  # room_scan_frame, Vorgabe im Tor (STL-27L)
MIN_POINTS = 50  # room_scan_min_valid_points, Vorgabe im Tor
UNSET = object()
SAME = object()
# Startparameter, die nach dem Start nicht mehr aenderbar sein duerfen.
READ_ONLY = ('room_motion_without_near_field', 'room_scan_frame',
             'room_scan_min_valid_points')

# /scan_normiert wie vom STL-27L nach scan_vereinheitlichen: 2160 Strahlen,
# 0,02..25 m, der Mast verdeckt 68 Grad (NaN).
STRAHLEN = 2160
MAST = range(336, 745)         # stl27l.yaml 236..304 nativ: 56..124 Grad im Scan, hinten


def laser_scan(ranges=None, frame=LASER_FRAME, range_min=0.02,
               range_max=25.0):
    """LaserScan wie /scan_normiert; ohne ranges ein gesunder Scan."""
    if ranges is None:
        ranges = [math.nan if index in MAST else 3.0
                  for index in range(STRAHLEN)]
    scan = LaserScan()
    scan.header.frame_id = frame
    scan.angle_min = 0.0
    scan.angle_max = 2.0 * math.pi
    scan.angle_increment = 2.0 * math.pi / (STRAHLEN - 1)
    scan.range_min = range_min
    scan.range_max = range_max
    scan.ranges = ranges
    return scan


def with_valid(count, filler=math.nan, total=STRAHLEN):
    """count gueltige Strahlen (3 m), der Rest filler."""
    return [3.0] * count + [filler] * (total - count)


# Nicht plausibel: diese Scans duerfen eine Raumfahrt ohne VL53 nie tragen.
UNPLAUSIBEL = {
    'nur NaN': lambda: laser_scan([math.nan] * STRAHLEN),
    'nur inf': lambda: laser_scan([math.inf] * STRAHLEN),
    'nur -inf': lambda: laser_scan([-math.inf] * STRAHLEN),
    'leere Strahlenliste': lambda: laser_scan([]),
    'Frame base_link': lambda: laser_scan(frame='base_link'),
    'Frame leer': lambda: laser_scan(frame=''),
    'Frame mit Leerzeichen': lambda: laser_scan(frame='laser_frame '),
    'Frame Gross/klein': lambda: laser_scan(frame='Laser_frame'),
    '49 gueltige, Rest NaN': lambda: laser_scan(with_valid(MIN_POINTS - 1)),
    '49 gueltige, Rest 0 (maskiert)': lambda: laser_scan(
        with_valid(MIN_POINTS - 1, 0.0)),
    '49 gueltige, Rest zu weit': lambda: laser_scan(
        with_valid(MIN_POINTS - 1, 30.0)),
    'alles ausserhalb des Messbereichs': lambda: laser_scan(
        [0.01, 26.0, -1.0] * (STRAHLEN // 3)),
    'Messbereich NaN': lambda: laser_scan(range_min=math.nan),
    'Messbereich vertauscht': lambda: laser_scan(
        range_min=25.0, range_max=0.02),
}
# Plausibel: Frame stimmt, mindestens 50 Strahlen in [range_min, range_max].
PLAUSIBEL = {
    'STL-27L mit Mast': lambda: laser_scan(),
    'genau 50 gueltige': lambda: laser_scan(with_valid(MIN_POINTS)),
    '50 gueltige, Rest inf': lambda: laser_scan(
        with_valid(MIN_POINTS, math.inf)),
    # Binaer exakte Grenzen (ranges sind float32).
    'Grenzen des Messbereichs': lambda: laser_scan(
        [0.5, 8.0] * 25 + [math.nan] * 10, range_min=0.5, range_max=8.0),
}
ALLE_SCANS = {**UNPLAUSIBEL, **PLAUSIBEL}


def vl53_healthy(gate, now):
    """Gesunde VL53 wie im echten Tor: Status und Wolken mit gleichem Stempel."""
    status = NearFieldStatus()
    status.left_frame_healthy = status.right_frame_healthy = True
    gate._near_statuses = {1: (status, now, now)}
    gate._near_clouds = {'left': {1: (now, now)}, 'right': {1: (now, now)}}
    gate._explore_left_time = gate._explore_right_time = now


def make_gate(now, *, switch=True, require_near_field=False, source='nav',
              scan_age=0.1, room_scan_age=SAME, vl53=False, status=ROOM,
              allow_explore=False, map_age=0.1, odom_age=0.1):
    """Tor ueber __new__ mit den Vorgaben aus __init__.

    Alles ist frisch und frei (NOT-AUS geloest, TF, Status, Lokalisierung,
    Befehl, HWT); es fehlen nur die VL53. scan_age=None: nie ein Laser.
    room_scan_age: Alter des letzten plausiblen Scans; Vorgabe wie
    scan_age (ein plausibler Scan setzt beide Zeiten), None: nie einer.
    switch/require_near_field=UNSET: Attribut fehlt wie in alten Tests.
    """
    gate = CmdVelMissionGate.__new__(CmdVelMissionGate)
    output, log = [], []
    gate._publisher = SimpleNamespace(publish=output.append)
    gate._logger = SimpleNamespace(
        warn=log.append, error=log.append, info=log.append)
    if switch is not UNSET:
        gate._room_motion_without_near_field = switch
    if require_near_field is not UNSET:
        gate._require_near_field = require_near_field
    # Vorgaben aus CmdVelMissionGate.__init__
    gate._room_scan_frame = LASER_FRAME
    gate._room_scan_min_valid_points = MIN_POINTS
    gate._status_timeout = 1.0
    gate._command_timeout = 0.25
    gate._localization_timeout = 1.0
    gate._explore_map_timeout = 5.0
    gate._explore_sensor_timeout = LASER_TIMEOUT_S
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
    gate._allow_explore = allow_explore
    gate._allow_localization_search = False
    gate._allow_stage3_diagnostic = False
    gate._hwt_guard = None
    gate._hwt_resume_pending = False
    gate._hwt_hold_sequence = None
    gate._hwt_resume_at = None
    gate._mode = 'blocked'
    # Zustand: frisch und frei, keine VL53
    gate._status = status
    gate._status_time = now
    command = Twist()
    command.linear.x = 0.05
    command.angular.z = 0.1
    gate._command = command
    gate._command_time = now
    gate._command_source = source
    gate._estop_clear = True
    gate._estop_time = now
    gate._localization_ready = True
    gate._localization_time = now
    gate._ever_localized = True
    gate._search_command = Twist()
    gate._search_command_time = None
    gate._search_started_at = None
    gate._search_distance = 0.0
    gate._odom_time = now - odom_age
    gate._explore_map_time = now - map_age
    gate._explore_scan_time = None if scan_age is None else now - scan_age
    if room_scan_age is SAME:
        room_scan_age = scan_age
    gate._room_scan_valid_time = (
        None if room_scan_age is None else now - room_scan_age)
    gate._explore_left_time = gate._explore_right_time = None
    gate._near_clouds = {'left': {}, 'right': {}}
    gate._near_statuses = {}
    gate._stage3_active = False
    gate._stage3_active_time = None
    gate._stage3_command = Twist()
    gate._stage3_command_time = None
    # TF wird im echten Tor eigens geprueft; hier frei oder gesperrt.
    gate._motion_tf_authorized = lambda: True
    if vl53:
        vl53_healthy(gate, now)
    return gate, output, log


def is_zero(message):
    return all(value == 0.0 for value in (
        message.linear.x, message.linear.y, message.linear.z,
        message.angular.x, message.angular.y, message.angular.z))


def passes_command(gate, output):
    return (output[-1].linear.x == 0.05 and output[-1].angular.z == 0.1
            and gate._mode == 'mission')


# (a) Vorgabe: ohne Schalter bleibt eine Raumfahrt ohne VL53 gesperrt.
@pytest.mark.parametrize('status', [ROOM, ROOM_GOAL])
@pytest.mark.parametrize('require_near_field', [UNSET, True, False])
@pytest.mark.parametrize('switch', [UNSET, False])
def test_default_room_drive_without_vl53_stays_blocked(
        switch, require_near_field, status):
    now = time.monotonic()
    gate, output, _ = make_gate(
        now, switch=switch, require_near_field=require_near_field,
        status=status)
    # Nicht leer: der Raumzweig wird erreicht, frischer Laser, Nav2-Befehl.
    assert room_motion_authorized(status)
    assert not gate._mission_authorized(status, now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    # Gegenprobe: mit gesunden VL53 faehrt dieselbe Raumfahrt wie bisher.
    vl53_healthy(gate, time.monotonic())
    assert gate._mission_authorized(status, time.monotonic())
    gate._publish()
    assert passes_command(gate, output)


# (b) Schalter an, frischer Laser, Befehl von Nav2: Raumfahrt frei.
@pytest.mark.parametrize('status', [ROOM, ROOM_GOAL])
def test_switch_with_fresh_laser_lets_nav2_room_drive_pass(status):
    now = time.monotonic()
    gate, output, _ = make_gate(now, status=status)
    assert gate._mission_authorized(status, now)
    gate._publish()
    assert passes_command(gate, output)


@pytest.mark.parametrize('status', [
    None, IDLE, EXPLORE,
    {**ROOM, 'state': 'failed'}, {**ROOM, 'state': 'success'},
    {**ROOM, 'state': 'canceled'}, {**ROOM, 'phase': 'gestartet'},
    {**ROOM, 'phase': 'Explore'}, {**ROOM, 'active_command': None},
    {**ROOM, 'active_command': {'type': 'explore'}}])
def test_switch_acts_only_on_a_running_go_to_room(status):
    now = time.monotonic()
    gate, output, _ = make_gate(now, status=status, allow_explore=True)
    assert not gate._mission_authorized(status, now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'


def test_source_comes_from_the_real_input_callbacks():
    now = time.monotonic()
    gate, output, _ = make_gate(now, source='none')
    assert not gate._mission_authorized(ROOM, now)
    command = Twist()
    command.linear.x = 0.05
    command.angular.z = 0.1
    gate._on_command(command)  # Nav2-Eingang
    assert gate._command_source == 'nav'
    gate._publish()
    assert passes_command(gate, output)
    turn = Twist()
    turn.angular.z = 0.1
    gate._on_explore_scan_command(turn)  # Rundblick des Explorers
    assert gate._command_source == 'explore_scan'
    gate._publish()
    assert is_zero(output[-1])
    forward = Twist()
    forward.linear.x = 0.05
    gate._on_explore_direct_command(forward)  # Direktkanal des Explorers
    assert gate._command_source == 'explore_direct'
    gate._publish()
    assert is_zero(output[-1])
    gate._on_command(command)
    gate._publish()
    assert passes_command(gate, output)


# (c) Laser zu alt, aus der Zukunft oder ungueltig: gesperrt.
@pytest.mark.parametrize('scan_age', [
    0.81, 0.9, 5.0, -0.05, math.nan, math.inf, -math.inf])
def test_switch_with_stale_or_invalid_laser_blocks(scan_age):
    now = time.monotonic()
    gate, output, _ = make_gate(now, scan_age=scan_age)
    assert not gate._mission_authorized(ROOM, now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'


def test_laser_freshness_limit_is_inclusive_and_fails_closed():
    ok = dict(enabled=True, require_near_field=False, source='nav',
              scan_at=99.5, now=100.0, timeout_s=LASER_TIMEOUT_S)
    assert room_near_field_waiver_authorized(**ok)
    assert room_near_field_waiver_authorized(**ok | {'scan_at': 100.0})
    assert room_near_field_waiver_authorized(**ok | {'scan_at': 99.25})
    # Grenze genau (binaer exakt): Alter gleich Zeitlimit gilt noch.
    exact = dict(ok, scan_at=0.25, now=1.0, timeout_s=0.75)
    assert room_near_field_waiver_authorized(**exact)
    assert not room_near_field_waiver_authorized(**exact | {'scan_at': 0.0})
    for changes in (
            {'scan_at': 99.15}, {'scan_at': 100.01}, {'scan_at': None},
            {'scan_at': math.nan}, {'scan_at': -math.inf},
            {'now': math.nan}, {'now': math.inf},
            {'timeout_s': 0.0}, {'timeout_s': -LASER_TIMEOUT_S},
            {'timeout_s': math.inf}, {'timeout_s': math.nan},
            {'enabled': False}, {'enabled': 1}, {'enabled': 'true'},
            {'enabled': None},
            {'require_near_field': True}, {'require_near_field': None},
            {'require_near_field': 0}, {'require_near_field': 'false'},
            *({'source': source} for source in (
                'explore_scan', 'explore_direct', 'none',
                'localization_search', 'stage3_diagnostic', 'NAV', ''))):
        assert not room_near_field_waiver_authorized(**ok | changes), changes


def test_laser_loss_during_room_drive_stops_on_next_tick_and_status():
    now = time.monotonic()
    gate, output, _ = make_gate(now)
    gate._publish()
    assert passes_command(gate, output)
    # Freigegeben: ein Statusbericht schiebt keinen Zwischen-Nullbefehl ein.
    count = len(output)
    gate._on_status(String(data=json.dumps(ROOM)))
    assert len(output) == count
    # Laser bleibt aus (kein Scan mehr): naechster Takt stoppt, jeder
    # Statusbericht sofort.
    stale = time.monotonic() - (LASER_TIMEOUT_S + 0.1)
    gate._explore_scan_time = gate._room_scan_valid_time = stale
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    count = len(output)
    gate._on_status(String(data=json.dumps(ROOM)))
    assert len(output) == count + 1 and is_zero(output[-1])
    # Ein neuer, plausibler Laserscan gibt nur zusammen mit frischem Befehl
    # wieder frei.
    gate._on_explore_scan(laser_scan())
    gate._command_time = time.monotonic() - 0.5
    gate._publish()
    assert is_zero(output[-1])
    gate._command_time = time.monotonic()
    gate._publish()
    assert passes_command(gate, output)


# (d) Nie ein Laserscan: gesperrt.
def test_switch_without_any_laser_message_blocks():
    now = time.monotonic()
    gate, output, _ = make_gate(now, scan_age=None)
    assert gate._explore_scan_time is None
    assert gate._room_scan_valid_time is None
    assert not gate._mission_authorized(ROOM, now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'


# (e) Andere Quellen und Wege brauchen die VL53 weiterhin.
@pytest.mark.parametrize('source', ['explore_scan', 'explore_direct', 'none'])
def test_switch_does_not_waive_vl53_for_other_command_sources(source):
    now = time.monotonic()
    gate, output, _ = make_gate(now, source=source)
    assert not gate._mission_authorized(ROOM, now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    # Unveraendert: mit gesunden VL53 gibt der Raumzweig frei wie bisher.
    vl53_healthy(gate, time.monotonic())
    assert gate._mission_authorized(ROOM, time.monotonic())


def test_switch_keeps_vl53_requirement_of_localization_search():
    now = time.monotonic()
    gate, output, _ = make_gate(now, status=IDLE)
    gate._allow_localization_search = True
    gate._localization_ready = gate._ever_localized = False
    search = Twist()
    search.angular.z = 0.1
    gate._search_command = search
    gate._search_command_time = gate._search_started_at = now
    # Schalter an, Laser frisch, Nav2 als Quelle: die Suche bleibt gesperrt.
    assert gate._room_near_field_waived(now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    # Gegenprobe: mit gesunden VL53 laeuft dieselbe Suche wie bisher.
    vl53_healthy(gate, time.monotonic())
    gate._publish()
    assert output[-1].angular.z == 0.1
    assert gate._mode == 'localization_search'


def test_switch_keeps_vl53_requirement_of_stage3_diagnostic():
    now = time.monotonic()
    gate, output, _ = make_gate(now, status=IDLE)
    gate._allow_stage3_diagnostic = True
    gate._stage3_active = True
    gate._stage3_active_time = gate._stage3_command_time = now
    diagnostic = Twist()
    diagnostic.linear.x = 0.08
    gate._stage3_command = diagnostic
    assert gate._room_near_field_waived(now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    # Gegenprobe: mit gesunden VL53 laeuft dieselbe Diagnose wie bisher.
    vl53_healthy(gate, time.monotonic())
    gate._publish()
    assert output[-1].linear.x == 0.08
    assert gate._mode == 'stage3_diagnostic'


def test_runtime_waiver_needs_both_keys_even_without_startup_check():
    now = time.monotonic()
    for switch, require_near_field in (
            (True, True), (True, UNSET), (False, False), (UNSET, False),
            (1, False), ('true', False)):
        gate, output, _ = make_gate(
            now, switch=switch, require_near_field=require_near_field)
        assert not gate._room_near_field_waived(now)
        assert not gate._mission_authorized(ROOM, now)
        gate._publish()
        assert is_zero(output[-1])


# (f), (g) Startpruefung: zwei Schluessel, nur echte Wahrheitswerte.
def test_startup_check_two_keys_and_strict_bool():
    assert room_motion_without_near_field_checked(False, True, True, .8) is False
    # Aus: keine neue Bedingung, auch nicht an andere Parameter.
    assert room_motion_without_near_field_checked(
        False, False, False, math.inf) is False
    assert room_motion_without_near_field_checked(True, False, True, .8) is True
    for require_near_field in (True, None, 0, 'false'):
        with pytest.raises(ValueError, match='require_near_field:=false'):
            room_motion_without_near_field_checked(
                True, require_near_field, True, .8)
    for value in ('true', 'false', 'ja', 1, 0, 1.0, None, [], {}):
        with pytest.raises(ValueError, match='true oder false'):
            room_motion_without_near_field_checked(value, False, True, .8)
    for require_localization in (False, None, 1):
        with pytest.raises(ValueError, match='require_localization:=true'):
            room_motion_without_near_field_checked(
                True, False, require_localization, .8)
    for timeout in (math.inf, math.nan, 0.0, -.8):
        with pytest.raises(ValueError, match='explore_sensor_timeout_s'):
            room_motion_without_near_field_checked(True, False, True, timeout)


class _LogRecorder:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append(
            (level, message))


def _real_gate_case(monkeypatch, parameters, extra_args=()):
    """Echtes Tor mit rclpy-Parametern; nur lokal und unter Testnamen."""
    import rclpy
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1'
    assert os.environ.get('ROS_DOMAIN_ID', '0') not in ('', '0')
    recorder = _LogRecorder()
    monkeypatch.setattr(CmdVelMissionGate, 'get_logger', lambda self: recorder)
    args = ['--ros-args', '-r', '__node:=k6b_tor_test_gate',
            '-p', 'output_topic:=/k6b_tor_test/cmd_vel_nav']
    for parameter in parameters:
        args += ['-p', parameter]
    args += list(extra_args)
    rclpy.init(args=args)
    return rclpy, recorder


def _spinning_test_domain():
    """Tests mit echtem DDS-Verkehr nur in der eigenen Testdomaene."""
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1'
    assert 200 <= int(os.environ.get('ROS_DOMAIN_ID', '-1')) <= 230


RAUMFAHRT_WARNUNG = (
    'RAUMFAHRTEN OHNE NAHSENSOREN: Nav2-Befehle einer Raumfahrt '
    '(go_to_room) werden ohne VL53-Daten freigegeben, nur bei frischem, '
    'plausiblem Laserscan (Frame laser_frame, mindestens 50 gueltige '
    'Strahlen). Hindernisse sehen nur Laser und Karte; was unterhalb der '
    'Laserebene liegt (etwa 75 cm ueber dem Boden), sieht Amadeus nicht.')


@pytest.mark.parametrize('parameters,switch,lines', [
    ((), False, ()),
    (('require_near_field:=false',), False,
     ('TESTBETRIEB OHNE NAHSENSOREN: Dreh- und Direktbefehle des Explorers '
      'werden ohne VL53-Daten freigegeben; Nav2- und Raumfahrten bleiben '
      'ohne VL53 gesperrt.',)),
    (('require_near_field:=false', 'room_motion_without_near_field:=true'),
     True,
     ('TESTBETRIEB OHNE NAHSENSOREN: Dreh- und Direktbefehle des Explorers '
      'werden ohne VL53-Daten freigegeben; Nav2-Befehle der Erkundung '
      'bleiben ohne VL53 gesperrt.',
      RAUMFAHRT_WARNUNG)),
])
def test_real_gate_starts_with_default_or_both_keys(
        monkeypatch, parameters, switch, lines):
    rclpy, recorder = _real_gate_case(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._room_motion_without_near_field is switch
        assert gate._require_near_field is (not parameters)
        # Startwert und Vorgaben der Scanregeln; bis zum ersten Scan zu.
        assert gate.get_parameter(
            'room_motion_without_near_field').value is switch
        assert gate.get_parameter('room_scan_frame').value == LASER_FRAME
        assert gate.get_parameter(
            'room_scan_min_valid_points').value == MIN_POINTS
        assert (gate._room_scan_frame, gate._room_scan_min_valid_points) == (
            LASER_FRAME, MIN_POINTS)
        assert gate._room_scan_valid_time is None
        for name in READ_ONLY:
            assert gate.describe_parameter(name).read_only is True, name
        # Der Laser wird auch ohne allow_explore_mission empfangen.
        assert gate._allow_explore is False
        scans = [s for s in gate.subscriptions
                 if s.topic_name == '/scan_normiert']
        assert len(scans) == 1 and scans[0].msg_type is LaserScan
        assert scans[0].callback == gate._on_explore_scan
        warnings = tuple(message for level, message in recorder.lines
                         if 'OHNE NAHSENSOREN' in message)
        assert warnings == lines
        assert all(level == 'warn' for level, message in recorder.lines
                   if message in lines)
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,error', [
    (('room_motion_without_near_field:=true',), 'require_near_field:=false'),
    (('room_motion_without_near_field:=true', 'require_near_field:=true'),
     'require_near_field:=false'),
    (('room_motion_without_near_field:=true', 'require_near_field:=false',
      'require_localization:=false'), 'require_localization:=true'),
    (('room_motion_without_near_field:=true', 'require_near_field:=false',
      'explore_sensor_timeout_s:=.inf'), 'explore_sensor_timeout_s'),
    (('room_motion_without_near_field:=ja',), None),
    (('room_motion_without_near_field:=1',), None),
])
def test_real_gate_refuses_to_start_with_one_key_or_non_bool(
        monkeypatch, parameters, error):
    from rclpy.exceptions import InvalidParameterTypeException
    rclpy, recorder = _real_gate_case(monkeypatch, parameters)
    try:
        if error is None:
            # rclpy prueft den Typ schon beim Deklarieren (Vorgabe bool).
            with pytest.raises(InvalidParameterTypeException):
                CmdVelMissionGate()
        else:
            with pytest.raises(ValueError, match=error):
                CmdVelMissionGate()
        assert not any('RAUMFAHRTEN' in message
                       for _, message in recorder.lines)
    finally:
        if rclpy.ok():
            rclpy.shutdown()


# (j) Nur ein plausibler Laserscan traegt eine Raumfahrt ohne VL53.
def test_threshold_is_the_one_of_the_localization_guard():
    from robot_navigation.localization_guard import LocalizationGuard
    assert ROOM_SCAN_MIN_VALID_POINTS == MIN_POINTS == 50
    source = (PACKAGE_ROOT / 'robot_navigation' /
              'localization_guard.py').read_text(encoding='utf-8')
    assert re.findall(r'if valid >= (\d+):', source) == ['50']
    # Gleiches Urteil wie der Waechter fuer dieselben Scans (Frame stimmt).
    checked = 0
    for count in (0, 1, 49, 50, 51, 300):
        for filler in (math.nan, math.inf, -math.inf, 0.0, 26.0, -1.0):
            scan = laser_scan(with_valid(count, filler))
            guard = LocalizationGuard.__new__(LocalizationGuard)
            guard._scan_received = None
            guard._scan_valid_rays = 0
            guard._on_scan(scan)
            accepted = guard._scan_received is not None
            assert accepted is (count >= 50), (count, filler)
            assert room_scan_plausible(
                scan, LASER_FRAME, ROOM_SCAN_MIN_VALID_POINTS) is accepted, (
                    count, filler)
            checked += 1
    assert checked == 36


def test_room_scan_rules_are_exact_and_fail_closed():
    assert room_scan_plausible(laser_scan(), LASER_FRAME, MIN_POINTS)
    # Schwelle genau: 50 ja, 49 nein; keine Fuellung zaehlt mit.
    for filler in (math.nan, math.inf, -math.inf, 0.0, 0.01, 25.5, -3.0):
        assert room_scan_plausible(
            laser_scan(with_valid(50, filler)), LASER_FRAME, 50), filler
        assert not room_scan_plausible(
            laser_scan(with_valid(49, filler)), LASER_FRAME, 50), filler
    # Die Grenzen des Messbereichs zaehlen (binaer exakte Werte).
    edges = [0.5] * 25 + [8.0] * 25
    assert room_scan_plausible(
        laser_scan(edges, range_min=0.5, range_max=8.0), LASER_FRAME, 50)
    for outside in (0.4999, 8.0001):
        assert not room_scan_plausible(
            laser_scan(edges[:-1] + [outside], range_min=0.5, range_max=8.0),
            LASER_FRAME, 50), outside
    # Eigene Schwelle und eigener Frame aus den Startparametern.
    assert room_scan_plausible(laser_scan(with_valid(1)), LASER_FRAME, 1)
    assert not room_scan_plausible(laser_scan(with_valid(1)), LASER_FRAME, 2)
    assert room_scan_plausible(
        laser_scan(frame='laser_alt'), 'laser_alt', MIN_POINTS)
    for frame in ('base_link', '', 'laser_frame ', ' laser_frame',
                  'Laser_frame', '/laser_frame', 'laser_alt'):
        assert not room_scan_plausible(
            laser_scan(frame=frame), LASER_FRAME, MIN_POINTS), frame
    # Unbrauchbare Pruefwerte: nie plausibel, keine Ausnahme.
    for frame, points in (('', 50), (None, 50), (5, 50),
                          (LASER_FRAME, 0), (LASER_FRAME, -1),
                          (LASER_FRAME, True), (LASER_FRAME, 50.0),
                          (LASER_FRAME, None), (LASER_FRAME, '50')):
        assert not room_scan_plausible(laser_scan(), frame, points), (
            frame, points)
    # Unlesbare Nachrichten: nie plausibel, keine Ausnahme.
    header = SimpleNamespace(frame_id=LASER_FRAME)
    for message in (
            None, object(), SimpleNamespace(header=header),
            SimpleNamespace(header=header, range_min=0.02, range_max=25.0),
            SimpleNamespace(header=header, range_min=0.02, range_max=25.0,
                            ranges=None),
            SimpleNamespace(header=header, range_min=0.02, range_max=25.0,
                            ranges=['3.0'] * 60),
            SimpleNamespace(header=header, range_min='a', range_max=25.0,
                            ranges=[3.0] * 60)):
        assert not room_scan_plausible(message, LASER_FRAME, MIN_POINTS)


def test_room_scan_start_parameters_fail_closed():
    assert room_scan_parameters_checked(LASER_FRAME, 50) == (LASER_FRAME, 50)
    assert room_scan_parameters_checked('laser_alt', 1) == ('laser_alt', 1)
    for frame in ('', ' ', 'laser frame', ' laser_frame', 'laser_frame\n',
                  '\tlaser_frame', None, 5, b'laser_frame'):
        with pytest.raises(ValueError, match='room_scan_frame'):
            room_scan_parameters_checked(frame, 50)
    for points in (0, -1, -50, True, False, 50.0, '50', None):
        with pytest.raises(ValueError, match='room_scan_min_valid_points'):
            room_scan_parameters_checked(LASER_FRAME, points)


@pytest.mark.parametrize('kind', sorted(UNPLAUSIBEL))
def test_implausible_scan_never_opens_the_room_waiver(kind):
    now = time.monotonic()
    gate, output, _ = make_gate(now, scan_age=None)  # noch kein Scan
    before = time.monotonic()
    gate._on_explore_scan(UNPLAUSIBEL[kind]())
    # Empfangen ist er (Erkundung wie bisher), plausibel nicht.
    assert before <= gate._explore_scan_time <= time.monotonic()
    assert gate._room_scan_valid_time is None
    now = time.monotonic()
    assert not gate._room_near_field_waived(now)
    assert not gate._mission_authorized(ROOM, now)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    # Gegenprobe: derselbe Ablauf mit einem gesunden Scan faehrt.
    gate._on_explore_scan(laser_scan())
    gate._publish()
    assert passes_command(gate, output)


@pytest.mark.parametrize('kind', sorted(PLAUSIBEL))
def test_plausible_scan_opens_the_room_waiver(kind):
    now = time.monotonic()
    gate, output, _ = make_gate(now, scan_age=None)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'  # ohne Scan zu
    before = time.monotonic()
    gate._on_explore_scan(PLAUSIBEL[kind]())
    assert gate._room_scan_valid_time == gate._explore_scan_time
    assert before <= gate._room_scan_valid_time <= time.monotonic()
    gate._publish()
    assert passes_command(gate, output)


def test_callback_uses_the_configured_frame_and_threshold():
    """Startwerte room_scan_frame/room_scan_min_valid_points wirken."""
    gate, output, _ = make_gate(time.monotonic(), scan_age=None)
    gate._room_scan_frame = 'laser_alt'
    gate._room_scan_min_valid_points = 60
    for scan, plausible in (
            (laser_scan(frame=LASER_FRAME), False),  # Vorgabe zaehlt nicht
            (laser_scan(with_valid(59), frame='laser_alt'), False),
            (laser_scan(with_valid(MIN_POINTS), frame='laser_alt'), False),
            (laser_scan(with_valid(60), frame='laser_alt'), True)):
        gate._on_explore_scan(scan)
        assert (gate._room_scan_valid_time is not None) is plausible
        gate._command_time = time.monotonic()
        gate._publish()
        assert passes_command(gate, output) is plausible
        assert is_zero(output[-1]) is not plausible


@pytest.mark.parametrize('kind', sorted(UNPLAUSIBEL))
def test_implausible_scan_during_room_drive_stops_at_once(kind):
    gate, output, _ = make_gate(time.monotonic(), scan_age=None)
    gate._on_explore_scan(laser_scan())
    gate._publish()
    assert passes_command(gate, output)
    # Der naechste Scan ist unplausibel: sofort zu, nicht erst nach 0,8 s.
    gate._on_explore_scan(UNPLAUSIBEL[kind]())
    assert gate._room_scan_valid_time is None
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    count = len(output)
    gate._on_status(String(data=json.dumps(ROOM)))
    assert len(output) == count + 1 and is_zero(output[-1])
    # Wieder plausibel und frischer Befehl: die Raumfahrt geht weiter.
    gate._on_explore_scan(laser_scan())
    gate._command_time = time.monotonic()
    gate._publish()
    assert passes_command(gate, output)


@pytest.mark.parametrize('kind', sorted(ALLE_SCANS))
@pytest.mark.parametrize('switch', [UNSET, False, True])
def test_explore_branch_keeps_receipt_time_for_every_scan(switch, kind):
    """Erkundung: jede empfangene Nachricht zaehlt wie bisher, Inhalt egal."""
    now = time.monotonic()
    gate, _, _ = make_gate(
        now, switch=switch, scan_age=None, room_scan_age=None,
        status=EXPLORE, allow_explore=True, source='explore_scan')
    assert not gate._mission_authorized(EXPLORE, now)  # noch kein Scan
    state = dict(vars(gate))
    before = time.monotonic()
    gate._on_explore_scan(ALLE_SCANS[kind]())
    after = time.monotonic()
    # Nur die Empfangszeit aendert sich; mit Schalter und plausiblem Scan
    # zusaetzlich die eigene Zeit der Raumfahrt. Sonst nichts.
    changed = {key for key, value in vars(gate).items()
               if key not in state or value is not state[key]}
    expected = {'_explore_scan_time'}
    if switch is True and kind in PLAUSIBEL:
        expected.add('_room_scan_valid_time')
    assert changed == expected
    assert before <= gate._explore_scan_time <= after
    # Erkundungszweig wie bisher: Rundblick und Direktfahrt ohne VL53 frei,
    # Nav2 der Erkundung ohne VL53 gesperrt, unabhaengig vom Scaninhalt.
    now = time.monotonic()
    for source, allowed in (('explore_scan', True), ('explore_direct', True),
                            ('nav', False), ('none', False)):
        gate._command_source = source
        assert gate._mission_authorized(EXPLORE, now) is allowed, source


@pytest.mark.parametrize('switch', [UNSET, False])
def test_without_switch_the_scan_content_is_never_read(switch):
    class Unlesbar:
        def __getattr__(self, name):
            raise AssertionError(f'Scaninhalt gelesen: {name}')

    gate, _, _ = make_gate(time.monotonic(), switch=switch, scan_age=None,
                           room_scan_age=None)
    before = time.monotonic()
    gate._on_explore_scan(Unlesbar())
    gate._on_explore_scan(None)  # wie bisher: der Inhalt ist egal
    assert before <= gate._explore_scan_time <= time.monotonic()
    assert gate._room_scan_valid_time is None


def test_with_switch_an_unreadable_scan_only_closes_the_room_waiver():
    gate, output, _ = make_gate(time.monotonic(), scan_age=None)
    gate._on_explore_scan(laser_scan())
    gate._publish()
    assert passes_command(gate, output)
    for message in (None, object(), SimpleNamespace(header=None)):
        before = time.monotonic()
        gate._on_explore_scan(message)  # keine Ausnahme im Rueckruf
        assert before <= gate._explore_scan_time <= time.monotonic()
        assert gate._room_scan_valid_time is None
        gate._publish()
        assert is_zero(output[-1]) and gate._mode == 'blocked'


# (k) Schalter und Scanregeln gelten ab Start; spaeter nicht aenderbar.
@pytest.mark.parametrize('parameters,start', [
    ((), {'room_motion_without_near_field': False,
          'room_scan_frame': LASER_FRAME,
          'room_scan_min_valid_points': MIN_POINTS}),
    (('require_near_field:=false', 'room_motion_without_near_field:=true',
      'room_scan_frame:=laser_alt', 'room_scan_min_valid_points:=60'),
     {'room_motion_without_near_field': True,
      'room_scan_frame': 'laser_alt',
      'room_scan_min_valid_points': 60}),
])
def test_real_gate_refuses_runtime_change_of_switch_and_scan_rules(
        monkeypatch, parameters, start):
    from rcl_interfaces.srv import SetParameters
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.parameter import Parameter
    _spinning_test_domain()
    rclpy, _ = _real_gate_case(monkeypatch, parameters)
    gate = client_node = executor = None
    try:
        gate = CmdVelMissionGate()

        def effective():
            return {
                'room_motion_without_near_field':
                    gate._room_motion_without_near_field,
                'room_scan_frame': gate._room_scan_frame,
                'room_scan_min_valid_points':
                    gate._room_scan_min_valid_points}

        def shown():
            return {name: gate.get_parameter(name).value for name in start}

        # Der Startwert aus -p gilt; read_only sperrt nur spaeter.
        assert effective() == shown() == start
        changes = [
            Parameter('room_motion_without_near_field',
                      value=not start['room_motion_without_near_field']),
            Parameter('room_scan_frame', value='base_link'),
            Parameter('room_scan_min_valid_points', value=1)]
        assert sorted(change.name for change in changes) == sorted(READ_ONLY)
        for change in changes:
            assert gate.describe_parameter(change.name).read_only is True
            result, = gate.set_parameters([change])
            assert result.successful is False
            assert 'read-only' in result.reason
            assert change.name in result.reason
            assert gate.set_parameters_atomically(
                [change]).successful is False
        # Von aussen wie "ros2 param set": ueber den Parameterdienst.
        client_node = rclpy.create_node(
            'k6b_tor_test_param_client', use_global_arguments=False,
            start_parameter_services=False)
        client = client_node.create_client(
            SetParameters, '/k6b_tor_test_gate/set_parameters')
        executor = SingleThreadedExecutor()
        executor.add_node(gate)
        executor.add_node(client_node)
        assert client.wait_for_service(timeout_sec=10.0)
        future = client.call_async(SetParameters.Request(
            parameters=[change.to_parameter_msg() for change in changes]))
        executor.spin_until_future_complete(future, timeout_sec=10.0)
        assert future.done()
        results = future.result().results
        assert [result.successful for result in results] == [False] * 3
        assert all('read-only' in result.reason for result in results)
        # Angezeigter und wirksamer Wert bleiben der Startwert.
        assert effective() == shown() == start
    finally:
        if executor is not None:
            executor.shutdown()
        if client_node is not None:
            client_node.destroy_node()
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def test_real_gate_takes_switch_and_scan_rules_from_a_parameter_file(
        monkeypatch, tmp_path):
    """Launch uebergibt Parameter als Datei; read_only hindert das nicht."""
    datei = tmp_path / 'fahrtor.yaml'
    datei.write_text(
        '/**:\n'
        '  ros__parameters:\n'
        '    require_near_field: false\n'
        '    room_motion_without_near_field: true\n'
        '    room_scan_frame: laser_alt\n'
        '    room_scan_min_valid_points: 60\n', encoding='utf-8')
    rclpy, recorder = _real_gate_case(
        monkeypatch, (), extra_args=('--params-file', str(datei)))
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._require_near_field is False
        assert gate._room_motion_without_near_field is True
        assert (gate._room_scan_frame, gate._room_scan_min_valid_points) == (
            'laser_alt', 60)
        assert gate.get_parameter(
            'room_motion_without_near_field').value is True
        for name in READ_ONLY:
            assert gate.describe_parameter(name).read_only is True, name
        assert any('Frame laser_alt, mindestens 60 gueltige Strahlen'
                   in message for _, message in recorder.lines)
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,error', [
    (('room_scan_min_valid_points:=0',), 'room_scan_min_valid_points'),
    (('require_near_field:=false', 'room_motion_without_near_field:=true',
      'room_scan_min_valid_points:=-1'), 'room_scan_min_valid_points'),
    (('room_scan_frame:=laser frame',), 'room_scan_frame'),
    (("room_scan_frame:=''",), 'room_scan_frame'),
    (('room_scan_min_valid_points:=50.0',), None),
    (('room_scan_frame:=5',), None),
])
def test_real_gate_refuses_to_start_with_invalid_scan_rules(
        monkeypatch, parameters, error):
    from rclpy.exceptions import InvalidParameterTypeException
    rclpy, recorder = _real_gate_case(monkeypatch, parameters)
    try:
        if error is None:
            # rclpy prueft den Typ schon beim Deklarieren.
            with pytest.raises(InvalidParameterTypeException):
                CmdVelMissionGate()
        else:
            with pytest.raises(ValueError, match=error):
                CmdVelMissionGate()
        assert not any('RAUMFAHRTEN' in message
                       for _, message in recorder.lines)
    finally:
        if rclpy.ok():
            rclpy.shutdown()


def test_real_gate_judges_dds_scans_like_the_callback(monkeypatch):
    """Echte Scans ueber DDS: nur ein plausibler setzt die Raumfahrt-Zeit."""
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.qos import qos_profile_sensor_data
    _spinning_test_domain()
    rclpy, _ = _real_gate_case(monkeypatch, (
        'require_near_field:=false', 'room_motion_without_near_field:=true'))
    gate = sender = executor = None
    try:
        gate = CmdVelMissionGate()
        sender = rclpy.create_node(
            'k6b_tor_test_scan_sender', use_global_arguments=False,
            start_parameter_services=False)
        publisher = sender.create_publisher(
            LaserScan, '/scan_normiert', qos_profile_sensor_data)
        executor = SingleThreadedExecutor()
        executor.add_node(gate)
        executor.add_node(sender)
        end = time.monotonic() + 10.0
        while publisher.get_subscription_count() < 1:
            assert time.monotonic() < end, 'Tor abonniert /scan_normiert nicht'
            executor.spin_once(timeout_sec=0.05)

        def deliver(scan):
            """Senden, bis das Tor ihn empfangen hat; Kopien abwarten."""
            received = gate._explore_scan_time
            end = time.monotonic() + 10.0
            while time.monotonic() < end:
                publisher.publish(scan)
                retry = time.monotonic() + 1.0
                while time.monotonic() < min(retry, end):
                    executor.spin_once(timeout_sec=0.02)
                    if gate._explore_scan_time != received:
                        drain = time.monotonic() + 0.2
                        while time.monotonic() < drain:
                            executor.spin_once(timeout_sec=0.02)
                        return
            pytest.fail('Scan kam nicht beim Tor an')

        deliver(UNPLAUSIBEL['nur NaN']())
        assert gate._room_scan_valid_time is None
        deliver(UNPLAUSIBEL['Frame base_link']())
        assert gate._room_scan_valid_time is None
        deliver(laser_scan())
        assert gate._room_scan_valid_time is not None
        assert gate._room_scan_valid_time == gate._explore_scan_time
        deliver(UNPLAUSIBEL['49 gueltige, Rest NaN']())
        assert gate._room_scan_valid_time is None
        assert gate._explore_scan_time is not None
    finally:
        if executor is not None:
            executor.shutdown()
        if sender is not None:
            sender.destroy_node()
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


# (h) Der Schalter umgeht keine andere Sperre.
def _break_estop_pressed(gate, now):
    gate._estop_clear = False


def _break_estop_stale(gate, now):
    gate._estop_time = now - 1.5


def _break_estop_never(gate, now):
    gate._estop_clear = gate._estop_time = None


def _break_localization_not_ready(gate, now):
    gate._localization_ready = False


def _break_localization_stale(gate, now):
    gate._localization_time = now - 1.5


def _break_localization_never(gate, now):
    gate._localization_ready = False
    gate._localization_time = None


def _break_tf(gate, now):
    gate._motion_tf_authorized = lambda: False


def _break_status_stale(gate, now):
    gate._status_time = now - 1.5


def _break_command_stale(gate, now):
    gate._command_time = now - 0.5


def _break_hwt_hold(gate, now):
    gate._hwt_resume_pending = True


def _break_command_before_hwt_resume(gate, now):
    gate._hwt_resume_at = gate._command_time


@pytest.mark.parametrize('break_interlock', [
    _break_estop_pressed, _break_estop_stale, _break_estop_never,
    _break_localization_not_ready, _break_localization_stale,
    _break_localization_never, _break_tf, _break_status_stale,
    _break_command_stale, _break_hwt_hold, _break_command_before_hwt_resume,
])
def test_switch_never_bypasses_another_interlock(break_interlock):
    now = time.monotonic()
    gate, output, _ = make_gate(now)
    gate._publish()
    assert passes_command(gate, output)  # Gegenprobe: sonst alles frei
    break_interlock(gate, time.monotonic())
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    assert gate._room_near_field_waived(time.monotonic())  # Schalter wirkt


def test_estop_and_localization_loss_stop_immediately_with_switch():
    now = time.monotonic()
    gate, output, _ = make_gate(now)
    gate._publish()
    assert passes_command(gate, output)
    count = len(output)
    gate._on_estop(Bool(data=True))  # NOT-AUS gedrueckt
    assert len(output) == count + 1 and is_zero(output[-1])
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'

    gate, output, _ = make_gate(time.monotonic())
    gate._allow_localization_search = False
    gate._publish()
    assert passes_command(gate, output)
    count = len(output)
    gate._on_localization(Bool(data=False))  # Lokalisierung verloren
    assert len(output) == count + 1 and is_zero(output[-1])
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'


def test_switch_never_bypasses_the_hwt_source_guard():
    root = PACKAGE_ROOT.parent
    sys.path.insert(0, str(root / 'robot_state_estimation' / 'test'))
    from test_hwt601_fusion_health import ready_health
    now = time.monotonic()
    gate, output, _ = make_gate(now)
    health = ready_health(now=now)
    gate._hwt_guard = SimpleNamespace(
        health=health, refresh_passive_wheel=lambda: None,
        refresh_current_wheel=lambda: None,
        refresh_current_imu=lambda: None)
    status = []
    gate._hwt_status_pub = SimpleNamespace(publish=status.append)
    gate._publish()
    assert passes_command(gate, output)
    del health.samples['wheel']  # Radquelle faellt aus
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    assert json.loads(status[-1].data)['hwt_motion_ready'] is False


# (i) Erkundungszweig unveraendert; Raumzweig ohne Schalter wie bisher.
def test_switch_leaves_explore_branch_unchanged_and_room_branch_exact():
    now = 100.0
    ages = {'frisch': 0.1, 'alt': 0.9, 'nie': None}
    checked = 0
    for (allow_explore, source, vl53, laser, room_scan, map_age, odom_age,
         status) in itertools.product(
            (False, True),
            ('nav', 'explore_scan', 'explore_direct', 'none'),
            (False, True), ages, ages, (0.1, 6.0), (0.1, 0.9),
            (EXPLORE, ROOM, ROOM_GOAL, IDLE)):
        common = dict(
            require_near_field=False, source=source, scan_age=ages[laser],
            vl53=vl53, status=status, allow_explore=allow_explore,
            map_age=map_age, odom_age=odom_age)
        results = {}
        for switch in (False, True):
            gate, _, _ = make_gate(
                now, switch=switch, room_scan_age=ages[room_scan], **common)
            results[switch] = gate._mission_authorized(status, now)
        # Bisherige Vorgabe (Schalter fehlt, VL53 Pflicht) als Vergleich.
        legacy, _, _ = make_gate(
            now, switch=UNSET, require_near_field=UNSET, source=source,
            scan_age=ages[laser], room_scan_age=ages[room_scan], vl53=vl53,
            status=status, allow_explore=allow_explore, map_age=map_age,
            odom_age=odom_age)
        if status is EXPLORE or status is IDLE:
            # Weder Schalter noch die Zeit des plausiblen Scans aendern den
            # Erkundungszweig: gleich wie ganz ohne Raumfahrt-Zeit.
            reference, _, _ = make_gate(
                now, switch=False, room_scan_age=None, **common)
            assert results[True] == results[False] == (
                reference._mission_authorized(status, now)), (
                allow_explore, source, vl53, laser, room_scan, map_age,
                odom_age)
        else:
            room = room_motion_authorized(status)
            assert results[False] == (room and vl53)
            assert legacy._mission_authorized(status, now) == (room and vl53)
            # Mit Schalter zaehlt nur der plausible Scan, nicht der blosse
            # Empfang.
            assert results[True] == (room and (
                vl53 or (source == 'nav' and room_scan == 'frisch'))), (
                source, vl53, laser, room_scan)
        checked += 1
    assert checked == 2 * 4 * 2 * 3 * 3 * 2 * 2 * 4
    # Nicht leer: der Erkundungszweig gibt mit Schalter frei wie bisher
    # (Rundblick ohne VL53) und sperrt Nav2 ohne VL53 wie bisher.
    for source, expected in (('explore_scan', True), ('explore_direct', True),
                             ('nav', False), ('none', False)):
        gate, _, _ = make_gate(now, source=source, status=EXPLORE,
                               allow_explore=True)
        assert gate._mission_authorized(EXPLORE, now) is expected, source
    gate, _, _ = make_gate(now, source='nav', status=EXPLORE,
                           allow_explore=True, vl53=True)
    assert gate._mission_authorized(EXPLORE, now) is True


# (k) Lokalisierungsmeldungen schieben waehrend einer Raumfahrt keine Nullen
# zwischen die Nav2-Befehle (K-6b-Simulation: localization_guard meldet
# fuenfmal je Sekunde; vorher folgte jeder Meldung ein Nullbefehl).
@pytest.mark.parametrize('switch,vl53', [(True, False), (False, True)])
def test_ready_stream_during_room_drive_injects_no_zero(switch, vl53):
    gate, output, _ = make_gate(time.monotonic(), switch=switch, vl53=vl53)
    gate._publish()
    assert passes_command(gate, output)
    for _ in range(25):  # fuenf Sekunden Meldungen des Waechters
        count = len(output)
        gate._on_localization(Bool(data=True))
        assert len(output) == count  # kein eingeschobener Nullbefehl
        gate._publish()
        assert passes_command(gate, output)
    assert gate._ever_localized is True


def test_first_ready_still_stops_a_search_at_once():
    now = time.monotonic()
    gate, output, _ = make_gate(now)
    gate._allow_localization_search = True
    gate._localization_ready = False
    gate._ever_localized = False
    gate._odom_xy = (0.0, 0.0)
    search = Twist()
    search.angular.z = 0.1
    gate._on_search_command(search)
    assert gate._search_authorized(time.monotonic())  # Suche laeuft
    count = len(output)
    gate._on_localization(Bool(data=True))  # Freigabe: Suche endet sofort
    assert len(output) == count + 1 and is_zero(output[-1])
    assert gate._ever_localized is True
    assert not gate._search_authorized(time.monotonic())
    count = len(output)
    gate._on_localization(Bool(data=True))  # weitere Meldung: nichts Neues
    assert len(output) == count


def test_relocalization_after_loss_stops_once_and_loss_still_stops():
    gate, output, _ = make_gate(time.monotonic())
    gate._publish()
    assert passes_command(gate, output)
    count = len(output)
    gate._on_localization(Bool(data=False))  # Verlust: sofort Null
    assert len(output) == count + 1 and is_zero(output[-1])
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    count = len(output)
    gate._on_localization(Bool(data=True))  # wieder bereit: eine Null
    assert len(output) == count + 1 and is_zero(output[-1])
    count = len(output)
    gate._on_localization(Bool(data=True))
    assert len(output) == count
    for value in (False, None):  # jeder Nicht-bereit-Wert stoppt weiter
        count = len(output)
        gate._on_localization(Bool(data=False) if value is False
                              else SimpleNamespace(data=None))
        assert len(output) == count + 1 and is_zero(output[-1])

"""Fahrtor: Raumfahrten ohne Nahsensoren (Handkartierung K-6b).

Der Schalter room_motion_without_near_field (Vorgabe false) laesst nur
Nav2-Befehle einer Raumfahrt (go_to_room) ohne VL53-Daten durch, nur bei
frischem Laser (/scan_normiert) und nur zusammen mit
require_near_field:=false. NOT-AUS, TF, Missionsstatus, Lokalisierung,
Befehlsalter, HWT-Waechter, Erkundung, Lokalisierungssuche und
Stage-3-Diagnose bleiben unveraendert.
"""
import itertools
import json
import math
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_interfaces.msg import NearFieldStatus  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import (  # noqa: E402
    CmdVelMissionGate,
    room_motion_authorized,
    room_motion_without_near_field_checked,
    room_near_field_waiver_authorized,
)


ROOM = {'state': 'running', 'phase': 'fahre_zum_raum',
        'active_command': {'type': 'go_to_room', 'room': 'Labor'}}
ROOM_GOAL = {**ROOM, 'phase': 'nav2_ziel_senden'}
EXPLORE = {'state': 'running', 'phase': 'Explore',
           'active_command': {'type': 'explore'}}
IDLE = {'state': 'idle', 'active_command': None}
LASER_TIMEOUT_S = 0.8  # explore_sensor_timeout_s, Vorgabe im Tor
UNSET = object()


def vl53_healthy(gate, now):
    """Gesunde VL53 wie im echten Tor: Status und Wolken mit gleichem Stempel."""
    status = NearFieldStatus()
    status.left_frame_healthy = status.right_frame_healthy = True
    gate._near_statuses = {1: (status, now, now)}
    gate._near_clouds = {'left': {1: (now, now)}, 'right': {1: (now, now)}}
    gate._explore_left_time = gate._explore_right_time = now


def make_gate(now, *, switch=True, require_near_field=False, source='nav',
              scan_age=0.1, vl53=False, status=ROOM, allow_explore=False,
              map_age=0.1, odom_age=0.1):
    """Tor ueber __new__ mit den Vorgaben aus __init__.

    Alles ist frisch und frei (NOT-AUS geloest, TF, Status, Lokalisierung,
    Befehl, HWT); es fehlen nur die VL53. scan_age=None: nie ein Laser.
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
    # Laser bleibt aus: naechster Takt stoppt, jeder Statusbericht sofort.
    gate._explore_scan_time = time.monotonic() - (LASER_TIMEOUT_S + 0.1)
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'
    count = len(output)
    gate._on_status(String(data=json.dumps(ROOM)))
    assert len(output) == count + 1 and is_zero(output[-1])
    # Ein neuer Laserscan gibt nur zusammen mit frischem Befehl wieder frei.
    gate._on_explore_scan(None)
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


def _real_gate_case(monkeypatch, parameters):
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
    rclpy.init(args=args)
    return rclpy, recorder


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
      'RAUMFAHRTEN OHNE NAHSENSOREN: Nav2-Befehle einer Raumfahrt '
      '(go_to_room) werden ohne VL53-Daten freigegeben, nur bei frischem '
      'Laser. Hindernisse sehen nur Laser und Karte; was unterhalb der '
      'Laserebene liegt (etwa 75 cm ueber dem Boden), sieht Amadeus '
      'nicht.')),
])
def test_real_gate_starts_with_default_or_both_keys(
        monkeypatch, parameters, switch, lines):
    from sensor_msgs.msg import LaserScan
    rclpy, recorder = _real_gate_case(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._room_motion_without_near_field is switch
        assert gate._require_near_field is (not parameters)
        # Der Laser wird auch ohne allow_explore_mission empfangen.
        assert gate._allow_explore is False
        scans = [s for s in gate.subscriptions
                 if s.topic_name == '/scan_normiert']
        assert len(scans) == 1 and scans[0].msg_type is LaserScan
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
    laser_ages = {'frisch': 0.1, 'alt': 0.9, 'nie': None}
    checked = 0
    for (allow_explore, source, vl53, laser, map_age, odom_age,
         status) in itertools.product(
            (False, True),
            ('nav', 'explore_scan', 'explore_direct', 'none'),
            (False, True), laser_ages, (0.1, 6.0), (0.1, 0.9),
            (EXPLORE, ROOM, ROOM_GOAL, IDLE)):
        results = {}
        for switch in (False, True):
            gate, _, _ = make_gate(
                now, switch=switch, require_near_field=False, source=source,
                scan_age=laser_ages[laser], vl53=vl53, status=status,
                allow_explore=allow_explore, map_age=map_age,
                odom_age=odom_age)
            results[switch] = gate._mission_authorized(status, now)
        # Bisherige Vorgabe (Schalter fehlt, VL53 Pflicht) als Vergleich.
        legacy, _, _ = make_gate(
            now, switch=UNSET, require_near_field=UNSET, source=source,
            scan_age=laser_ages[laser], vl53=vl53, status=status,
            allow_explore=allow_explore, map_age=map_age, odom_age=odom_age)
        if status is EXPLORE or status is IDLE:
            assert results[True] == results[False], (
                allow_explore, source, vl53, laser, map_age, odom_age)
        else:
            room = room_motion_authorized(status)
            assert results[False] == (room and vl53)
            assert legacy._mission_authorized(status, now) == (room and vl53)
            assert results[True] == (room and (
                vl53 or (source == 'nav' and laser == 'frisch')))
        checked += 1
    assert checked == 2 * 4 * 2 * 3 * 2 * 2 * 4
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

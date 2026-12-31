"""HWT-Sperre ohne Erkunder loesen (Raumfahrt, KONZEPT 10.22).

Nach einem HOLD der HWT-Pruefung wartete das Fahrtor auf RESUME des
Erkunders; in der Raumfahrt laeuft keiner (K-6n, Lauf 1: bis zum Neustart
„awaiting_explore_resume“). Mit hwt_release_without_explorer:=true loest das
Tor die Sperre selbst nach HWT_FREIGABE_RUHE_S mit gesunden Quellen, ohne
Auftrag, ohne frischen Fahrbefehl und mit ruhenden Raedern; danach faehrt
nur ein Befehl nach der Freigabe.
"""
import json
import math
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Twist

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_hwt601_gate_integration import gate_with_ready_sources  # noqa: E402
from robot_navigation import cmd_vel_mission_gate as tor  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import CmdVelMissionGate  # noqa: E402

RUHE = [0.0] * 6


def rad(health, t, twist=RUHE, valid=True):
    health.sample('wheel', t, t, t, valid=valid, details={'twist': list(twist)})


def takt(gate, health, t, twist=RUHE):
    """Ein Takt um t: Radmessung und Status des Missionsdienstes frisch."""
    rad(health, t, twist)
    gate._status_time = t
    CmdVelMissionGate._hwt_release_tick(gate, t, gesund())


def gesund():
    return {'recovery_state': 'HEALTHY', 'latched_fault': None, 'sources_ready': True}


def raumfahrt_tor():
    gate, health, output, status = gate_with_ready_sources()
    logs = []
    gate._allow_explore = False
    gate._hwt_release_without_explorer = True
    gate._hwt_release_since = None
    gate._hwt_mission_seen = True
    gate._hwt_resume_pending = True
    gate._status = {'state': 'idle', 'active_command': None, 'cancel_pending': False}
    gate._command = Twist()
    gate._mission_authorized = lambda status, now: False
    gate.get_logger = lambda: SimpleNamespace(warn=logs.append, info=logs.append)
    rad(health, time.monotonic())
    health.motion_failure()
    return gate, health, output, status, logs


def test_loest_erst_nach_einer_sekunde_ruhe():
    gate, health, _, _, logs = raumfahrt_tor()
    t = time.monotonic()
    takt(gate, health, t)
    assert gate._hwt_resume_pending is True and gate._hwt_release_since == t
    takt(gate, health, t + 0.5)
    assert gate._hwt_resume_pending is True
    takt(gate, health, t + 0.99)
    assert gate._hwt_resume_pending is True
    takt(gate, health, t + 1.0)
    assert gate._hwt_resume_pending is False
    assert gate._hwt_resume_at == t + 1.0 and gate._hwt_release_since is None
    assert gate._hwt_hold_sequence is None
    assert any('HWT-Sperre ohne Erkunder geloest' in line for line in logs)


def test_unterbrechung_beginnt_die_sekunde_neu():
    gate, health, _, _, _ = raumfahrt_tor()
    t = time.monotonic()
    takt(gate, health, t)
    takt(gate, health, t + 0.6, twist=[0.02, 0, 0, 0, 0, 0])   # bewegt
    assert gate._hwt_release_since is None
    takt(gate, health, t + 0.7)
    takt(gate, health, t + 1.2)
    assert gate._hwt_resume_pending is True                    # erst 0,5 s seit 0,7
    takt(gate, health, t + 1.7)
    assert gate._hwt_resume_pending is False


def _gegenfall(gate, health, fall, t):
    status = gesund()
    if fall == 'schalter_aus':
        gate._hwt_release_without_explorer = False
    elif fall in ('HOLD', 'RECOVERY_VALIDATION', 'TERMINAL_FAULT'):
        status['recovery_state'] = fall
    elif fall == 'verriegelt':
        status['latched_fault'] = 'wheel_missing_stale_or_invalid'
    elif fall == 'quelle_krank':
        status['sources_ready'] = False
    elif fall == 'status_fehlt':
        status = None
    elif fall == 'auftrag_laeuft':
        gate._status = {'state': 'running', 'active_command': {'type': 'go_to_room'},
                        'cancel_pending': False}
    elif fall == 'abbruch_anhaengig':
        gate._status = {'state': 'failed', 'active_command': {'type': 'go_to_room'},
                        'cancel_pending': True}
    elif fall == 'abbruch_unbekannt':
        gate._status = {'state': 'idle', 'active_command': None}
    elif fall == 'zustand_unbekannt':
        gate._status = {'state': 'paused', 'active_command': None, 'cancel_pending': False}
    elif fall == 'status_kein_dict':
        gate._status = None
    elif fall == 'status_alt':
        gate._status_time = t - 2.0
    elif fall == 'befehl_frisch':
        gate._command.angular.z = 0.2
        gate._command_time = t
    elif fall == 'rad_vor':
        rad(health, t, twist=[0.011, 0, 0, 0, 0, 0])
    elif fall == 'rad_seitlich':
        rad(health, t, twist=[0, 0.011, 0, 0, 0, 0])
    elif fall == 'rad_dreht':
        rad(health, t, twist=[0, 0, 0, 0, 0, -0.031])
    elif fall == 'rad_alt':
        health.samples['wheel'] = (t - 0.6, t - 0.6, t - 0.6, True)
    elif fall == 'rad_ungueltig':
        rad(health, t, valid=False)
    elif fall == 'rad_ohne_twist':
        health.sample_details['wheel'] = {}
    elif fall == 'rad_nan':
        rad(health, t, twist=[math.nan, 0, 0, 0, 0, 0])
    elif fall == 'rad_fehlt':
        del health.samples['wheel']
    elif fall == 'ohne_waechter':
        gate._hwt_guard = None
    return status


@pytest.mark.parametrize('fall', [
    'schalter_aus', 'HOLD', 'RECOVERY_VALIDATION', 'TERMINAL_FAULT', 'verriegelt',
    'quelle_krank', 'status_fehlt', 'auftrag_laeuft', 'abbruch_anhaengig',
    'abbruch_unbekannt', 'zustand_unbekannt', 'status_kein_dict', 'status_alt',
    'befehl_frisch', 'rad_vor', 'rad_seitlich', 'rad_dreht', 'rad_alt', 'rad_ungueltig',
    'rad_ohne_twist', 'rad_nan', 'rad_fehlt', 'ohne_waechter'])
def test_gegenfaelle_loesen_nie(fall):
    gate, health, _, _, _ = raumfahrt_tor()
    t = time.monotonic()
    if not fall.startswith('rad_'):
        rad(health, t)                   # sonst setzt der Gegenfall die Radmessung
    gate._status_time = t
    gate._hwt_release_since = t - 5.0
    status = _gegenfall(gate, health, fall, t)
    CmdVelMissionGate._hwt_release_tick(gate, t, status)
    assert gate._hwt_resume_pending is True
    assert gate._hwt_resume_at is None
    if fall != 'schalter_aus':
        assert gate._hwt_release_since is None


@pytest.mark.parametrize('zustand', ['idle', 'success', 'failed', 'canceled'])
def test_nach_einer_fahrt_bleibt_der_auftrag_im_status_und_loest_trotzdem(zustand):
    # mission_manager._finish laesst active_command stehen; nach jeder Fahrt
    # meldet er success, failed oder canceled, nie wieder idle.
    gate, health, _, _, _ = raumfahrt_tor()
    gate._status = {'state': zustand, 'active_command': {'type': 'go_to_room'},
                    'cancel_pending': False}
    t = time.monotonic()
    takt(gate, health, t)
    takt(gate, health, t + 1.0)
    assert gate._hwt_resume_pending is False


def test_alter_befehl_ungleich_null_hindert_nicht():
    gate, health, _, _, _ = raumfahrt_tor()
    t = time.monotonic()
    gate._command.linear.x = 0.05
    gate._command_time = t - 1.0                    # aelter als command_timeout 0,25 s
    gate._status_time = t
    rad(health, t)
    gate._hwt_release_since = t - 1.0
    CmdVelMissionGate._hwt_release_tick(gate, t, gesund())
    assert gate._hwt_resume_pending is False


def test_ohne_sperre_aendert_sich_nichts():
    gate, health, _, _, _ = raumfahrt_tor()
    gate._hwt_resume_pending = False
    t = time.monotonic()
    rad(health, t)
    gate._hwt_release_since = t - 5.0
    CmdVelMissionGate._hwt_release_tick(gate, t, gesund())
    assert gate._hwt_resume_pending is False and gate._hwt_resume_at is None


def test_fehler_in_der_pruefung_laesst_die_sperre_stehen(monkeypatch):
    gate, health, _, _, logs = raumfahrt_tor()
    def kaputt(*_):
        raise RuntimeError('kaputt')
    monkeypatch.setattr(tor, 'hwt_release_without_explorer_ready', kaputt)
    gate._hwt_release_since = time.monotonic() - 5.0
    CmdVelMissionGate._hwt_release_tick(gate, time.monotonic(), gesund())
    assert gate._hwt_resume_pending is True and gate._hwt_release_since is None
    assert any('Sperre bleibt' in line for line in logs)


def test_im_takt_grund_freigabe_und_nur_neuer_befehl_faehrt():
    gate, health, output, status, _ = raumfahrt_tor()
    # erster Takt: Sperre, Grund nennt das Warten auf Stillstand ohne Auftrag
    gate._status_time = time.monotonic()
    rad(health, time.monotonic())
    CmdVelMissionGate._publish(gate)
    gemeldet = json.loads(status[-1].data)
    assert gemeldet['reason'] == tor.HWT_FREIGABE_GRUND == 'awaiting_idle_at_rest'
    assert gemeldet['hwt_motion_ready'] is False
    assert gate._hwt_release_since is not None
    # eine Sekunde spaeter (Beginn zurueckgesetzt): Freigabe im Takt
    gate._hwt_release_since -= 1.5
    gate._status_time = time.monotonic()
    rad(health, time.monotonic())
    CmdVelMissionGate._publish(gate)
    assert gate._hwt_resume_pending is False
    gemeldet = json.loads(status[-1].data)
    assert gemeldet['hwt_motion_ready'] is True and gemeldet['reason'] == 'raw_sources_ready'
    assert output[-1].linear.x == 0.0                  # kein Auftrag
    # Auftrag da, aber der Befehl stammt von vor der Freigabe: weiter null
    gate._mission_authorized = lambda status, now: True
    gate._command.linear.x = 0.05
    gate._command_time = gate._hwt_resume_at
    gate._status_time = time.monotonic()
    rad(health, time.monotonic())
    CmdVelMissionGate._publish(gate)
    assert output[-1].linear.x == 0.0
    # neuer Befehl nach der Freigabe faehrt
    gate._command_time = time.monotonic()
    CmdVelMissionGate._publish(gate)
    assert output[-1].linear.x == 0.05


def test_neuer_hold_setzt_die_sperre_wieder():
    gate, health, output, status, _ = raumfahrt_tor()
    gate._hwt_resume_pending = False
    gate._hwt_resume_at = time.monotonic() - 10.0
    gate._mission_authorized = lambda status, now: True
    gate._command.linear.x = 0.05
    gate._command_time = time.monotonic()
    gate._status_time = time.monotonic()
    rad(health, time.monotonic())
    CmdVelMissionGate._publish(gate)
    assert output[-1].linear.x == 0.05
    del health.samples['raw']                          # echte Quellenluecke: HOLD
    CmdVelMissionGate._publish(gate)
    assert health.recovery_state == 'HOLD'
    assert gate._hwt_resume_pending is True and output[-1].linear.x == 0.0


def test_ohne_schalter_grund_wie_vorher():
    gate, health, _, status, _ = raumfahrt_tor()
    gate._hwt_release_without_explorer = False
    gate._hwt_release_since = time.monotonic() - 5.0
    gate._status_time = time.monotonic()
    rad(health, time.monotonic())
    CmdVelMissionGate._publish(gate)
    assert json.loads(status[-1].data)['reason'] == 'awaiting_explore_resume'
    assert gate._hwt_resume_pending is True


def test_schalter_beim_start_geprueft():
    assert tor.hwt_release_checked(False, True, True, True) is False
    assert tor.hwt_release_checked(True, False, False, False) is True
    with pytest.raises(ValueError, match='allow_explore_mission'):
        tor.hwt_release_checked(True, True, False, False)
    with pytest.raises(ValueError, match='allow_localization_search'):
        tor.hwt_release_checked(True, False, True, False)
    with pytest.raises(ValueError, match='allow_stage3_motion_diagnostic'):
        tor.hwt_release_checked(True, False, False, True)
    for falsch in ('true', 1, None):
        with pytest.raises(ValueError, match='true oder false'):
            tor.hwt_release_checked(falsch, False, False, False)


@pytest.mark.parametrize('eingang', ['_look_around_command', '_search_command',
                                     '_freikommen_command', '_stage3_command'])
def test_frischer_befehl_auf_jedem_eingang_haelt_die_sperre(eingang):
    gate, health, _, _, _ = raumfahrt_tor()
    t = time.monotonic()
    befehl = Twist()
    befehl.angular.z = 0.15
    setattr(gate, eingang, befehl)
    setattr(gate, eingang + '_time', t)
    gate._hwt_release_since = t - 5.0
    takt(gate, health, t)
    assert gate._hwt_resume_pending is True and gate._hwt_release_since is None
    # derselbe Befehl, aber alt (laenger als command_timeout): loest
    setattr(gate, eingang + '_time', t - 1.0)
    takt(gate, health, t + 0.01)
    takt(gate, health, t + 1.01)
    assert gate._hwt_resume_pending is False


def test_unlesbare_befehlszeit_haelt_die_sperre():
    assert tor._hwt_release_input_busy(Twist(), math.nan, 1.0, 0.25) is True
    assert tor._hwt_release_input_busy(Twist(), 'jetzt', 1.0, 0.25) is True
    assert tor._hwt_release_input_busy(object(), 1.0, 1.0, 0.25) is True
    assert tor._hwt_release_input_busy(None, 1.0, 1.0, 0.25) is False
    assert tor._hwt_release_input_busy(Twist(), None, 1.0, 0.25) is False
    assert tor._hwt_release_input_busy(Twist(), 0.9, 1.0, 0.25) is False


def test_radmessung_nach_dem_takt_ist_frisch():
    # Der Takt nimmt now vor dem Abholen der Radmessung; ohne Antrieb
    # schreibt der Rad-Callback parallel (Gegenpruefung, Befund 2).
    gate, health, _, _, _ = raumfahrt_tor()
    t = time.monotonic()                               # now des Takts
    time.sleep(0.005)
    rad(health, time.monotonic())                      # Messung danach empfangen
    assert health.samples['wheel'][1] > t
    assert tor.hwt_wheels_at_rest(health, t) is True
    time.sleep(0.005)
    rad(health, time.monotonic(), twist=[0.05, 0, 0, 0, 0, 0])
    assert tor.hwt_wheels_at_rest(health, t) is False


def test_echter_hold_erholt_sich_und_das_tor_loest_ohne_neuen_befehl_nicht_zu_fahren():
    """HOLD -> RECOVERY_VALIDATION -> HEALTHY mit der echten Pruefung, dann Freigabe."""
    gate, health, output, status, _ = raumfahrt_tor()
    gate._hwt_resume_pending = False
    gate._mission_authorized = lambda status, now: True
    gate._command.linear.x = 0.05
    nutzlast = {name: dict(health.statuses[name][0]) for name in ('raw', 'yaw', 'wheel')}

    def quellen(t, ohne=()):
        for name in ('raw', 'yaw'):
            if name not in ohne:
                health.sample(name, t, t, t)
        rad(health, t)
        for name, daten in nutzlast.items():
            health.status(name, dict(daten), t)

    t = time.monotonic()
    quellen(t)
    gate._command_time = gate._status_time = t
    CmdVelMissionGate._publish(gate)
    assert output[-1].linear.x == 0.05
    del health.samples['raw']                          # Kreisel faellt aus
    CmdVelMissionGate._publish(gate)
    assert health.recovery_state == 'HOLD' and gate._hwt_resume_pending is True
    gate._command = Twist()                            # Nav2 gibt auf, Fahrt endet
    gate._status = {'state': 'failed', 'active_command': {'type': 'go_to_room'},
                    'cancel_pending': False}
    zustaende = []
    ende = time.monotonic() + 4.0
    while gate._hwt_resume_pending and time.monotonic() < ende:
        t = time.monotonic()
        quellen(t)
        gate._status_time = t
        CmdVelMissionGate._publish(gate)
        if not zustaende or zustaende[-1] != health.recovery_state:
            zustaende.append(health.recovery_state)
        assert output[-1].linear.x == 0.0
        time.sleep(0.04)
    assert 'RECOVERY_VALIDATION' in zustaende and zustaende[-1] == 'HEALTHY', zustaende
    assert gate._hwt_resume_pending is False
    assert health.latched_fault is None
    # alter Befehl faehrt nicht, ein neuer schon
    gate._command.linear.x = 0.05
    gate._command_time = gate._hwt_resume_at
    CmdVelMissionGate._publish(gate)
    assert output[-1].linear.x == 0.0
    gate._command_time = gate._status_time = gate._estop_time = time.monotonic()
    quellen(time.monotonic())
    CmdVelMissionGate._publish(gate)
    assert output[-1].linear.x == 0.05


def test_grenzen_wie_freikommen_ruhe():
    assert tor.HWT_FREIGABE_RUHE_MPS == tor.FREIKOMMEN_RUHE_MPS
    assert tor.HWT_FREIGABE_RUHE_RADPS == tor.FREIKOMMEN_RUHE_RADPS
    assert tor.HWT_FREIGABE_RUHE_S == 1.0


# --- echtes Tor (rclpy) ------------------------------------------------------
RAUMFAHRT = ('require_near_field:=false', 'room_motion_without_near_field:=true')


class _Log:
    def __init__(self):
        self.lines = []

    def __getattr__(self, name):
        return lambda message, *a, **k: self.lines.append((name, message))


def _echtes_tor(monkeypatch, parameters):
    import rclpy
    if os.environ.get('ROS_LOCALHOST_ONLY') != '1' or os.environ.get(
            'ROS_DOMAIN_ID', '0') in ('', '0'):
        pytest.skip('nur mit ROS_LOCALHOST_ONLY=1 und eigener ROS_DOMAIN_ID')
    recorder = _Log()
    monkeypatch.setattr(CmdVelMissionGate, 'get_logger', lambda self: recorder)
    args = ['--ros-args', '-r', '__node:=hwt_freigabe_test',
            '-p', 'output_topic:=/hwt_freigabe_test/cmd_vel_nav']
    for parameter in parameters:
        args += ['-p', parameter]
    rclpy.init(args=args)
    return rclpy, recorder


@pytest.mark.parametrize('parameters,erwartet', [
    ((), False),
    (RAUMFAHRT + ('hwt_release_without_explorer:=true',), True),
])
def test_echtes_tor_schalter(monkeypatch, parameters, erwartet):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._hwt_release_without_explorer is erwartet
        assert gate.describe_parameter('hwt_release_without_explorer').read_only is True
        assert gate._hwt_release_since is None
        assert any('HWT-Sperre ohne Erkunder' in m for _, m in recorder.lines) is erwartet
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,fehler', [
    (('hwt_release_without_explorer:=true', 'allow_explore_mission:=true'),
     'allow_explore_mission'),
    (('hwt_release_without_explorer:=true', 'allow_stage3_motion_diagnostic:=true'),
     'allow_stage3_motion_diagnostic'),
    (('hwt_release_without_explorer:=true', 'allow_localization_search:=true'),
     'allow_localization_search'),
])
def test_echtes_tor_startet_nicht(monkeypatch, parameters, fehler):
    rclpy, _ = _echtes_tor(monkeypatch, parameters)
    try:
        with pytest.raises(ValueError, match=fehler):
            CmdVelMissionGate()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


# --- Umsehen (Gegenpruefung, Befund 1) ----------------------------------------
from test_umsehen_tor import (  # noqa: E402
    make_gate, uhr, dreht, twist, DREHEN, IDLE)  # noqa: F401 (uhr ist eine Fixture)
import threading  # noqa: E402
from std_msgs.msg import Bool, String, UInt32  # noqa: E402


def _waechter():
    health = SimpleNamespace(
        lock=threading.Lock(), motion_failure=lambda: None,
        last_source_failure=None, active_drive=True, latched_fault=None,
        _first_fault=None, last_fault=None, recovery_state='HEALTHY',
        recovery_attempts=1, wheel_recovery_attempts=0,
        recovery_attempt_limit=2, recovery_budget_s=5.0, recovery_events=[],
        contract_diagnostics=lambda now: {}, _event_sequence=0,
        samples={}, sample_details={'wheel': {'twist': [0.0] * 6}})
    return SimpleNamespace(
        health=health, failure=lambda: None,
        refresh_passive_wheel=lambda: None, refresh_current_wheel=lambda: None,
        refresh_current_imu=lambda: None)


def test_umsehen_aus_der_sperre_dreht_nach_der_freigabe_nicht(uhr):
    gate, output, _ = make_gate(uhr)
    gate._hwt_guard = _waechter()
    gate._hwt_status_pub = SimpleNamespace(publish=lambda _m: None)
    gate._hwt_status_worker = None
    gate._hwt_release_without_explorer = True
    gate._hwt_release_since = None
    gate._hwt_resume_pending = True                    # HOLD vorbei, Sperre steht
    fenster = gate._look_around_window

    def takt(sendet):
        uhr.now += 0.05
        gate._hwt_guard.health.samples['wheel'] = (uhr.now, uhr.now, uhr.now, True)
        if sendet:                                     # Umsehen-Knoten: 0,15 rad/s
            gate._on_search_command(twist(angular_z=DREHEN))
        gate._on_localization(Bool(data=False))
        gate._on_status(String(data=json.dumps(IDLE)))
        gate._on_estop(Bool(data=False))
        gate._on_look_around_window(UInt32(data=fenster))
        gate._look_around_ring_clear_at = uhr.now
        gate._look_around_odom_time = uhr.now
        CmdVelMissionGate._publish(gate)
        assert not dreht(gate, output), uhr.now

    for _ in range(40):                                # 2 s: der Knoten sendet
        takt(True)
    assert gate._hwt_resume_pending is True            # frischer Drehbefehl haelt
    for _ in range(40):                                # Knoten verstummt
        takt(False)
    assert gate._hwt_resume_pending is False           # nach 0,25 s + 1 s geloest
    assert gate._look_around_consumed >= fenster       # Fenster der Sperre verbraucht
    for _ in range(20):                                # dasselbe Fenster dreht nie
        takt(True)

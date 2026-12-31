"""Fahrtor mit Selbstheilung der Sensoren (KONZEPT 10.42, hwt_selbstheilung).

Bis K-6v blieb das Tor nach einem kurzen Aussetzer fuer den Rest der Fahrt zu
(KONZEPT 10.22); die Fahrt brach nach 10 s ohne Fortschritt ab, und Christopher
musste in der App noch einmal tippen. Mit hwt_selbstheilung geht eine laufende
Raumfahrt nach der Heilung von selbst weiter.
"""
import json
import sys
import time
from pathlib import Path

import pytest
from geometry_msgs.msg import Twist

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_hwt_freigabe_raumfahrt import (  # noqa: E402
    RAUMFAHRT, _echtes_tor, gesund, rad, raumfahrt_tor)
from robot_navigation import cmd_vel_mission_gate as tor  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import CmdVelMissionGate  # noqa: E402

FAHRT = {'state': 'running', 'phase': 'fahre_zum_raum', 'cancel_pending': False,
         'active_command': {'type': 'go_to_room', 'room': 'Raum'}}


def fahrendes_tor():
    gate, health, output, status, logs = raumfahrt_tor()
    gate._hwt_selbstheilung = True
    gate._status = dict(FAHRT)
    gate._command.linear.x = 0.05
    return gate, health, output, status, logs


def takt(gate, health, t, **aenderung):
    rad(health, t, aenderung.pop('twist', [0.0] * 6))
    gate._status_time = gate._estop_time = gate._localization_time = t
    for name, wert in aenderung.items():
        setattr(gate, name, wert)
    CmdVelMissionGate._hwt_release_tick(gate, t, gesund())


def test_laufende_fahrt_geht_nach_kurzer_ruhe_weiter():
    gate, health, _, _, logs = fahrendes_tor()
    t = time.monotonic()
    takt(gate, health, t)
    assert gate._hwt_resume_pending is True
    takt(gate, health, t + 0.2)
    assert gate._hwt_resume_pending is True
    takt(gate, health, t + 0.31)
    assert gate._hwt_resume_pending is False
    assert gate._hwt_resume_at == t + 0.31
    assert any('Die laufende Raumfahrt geht weiter' in zeile for zeile in logs)


def test_ohne_schalter_bleibt_die_laufende_fahrt_gesperrt():
    gate, health, _, _, _ = fahrendes_tor()
    gate._hwt_selbstheilung = False
    t = time.monotonic()
    for schritt in range(100):
        takt(gate, health, t + 0.05 * schritt)
    assert gate._hwt_resume_pending is True


@pytest.mark.parametrize('aenderung', [
    {'_status': dict(FAHRT, state='canceling')},
    {'_status': dict(FAHRT, cancel_pending=True)},
    {'_status': dict(FAHRT, phase='karte_pruefen')},
    {'_status': dict(FAHRT, active_command={'type': 'explore'})},
    {'_status': {}}, {'_status': None},
    {'_estop_clear': False},
    {'_require_localization': True, '_localization_ready': False},
    {'twist': [0.05, 0.0, 0.0, 0.0, 0.0, 0.0]},
    {'twist': [0.0, 0.0, 0.0, 0.0, 0.0, 0.2]},
])
def test_gegenfaelle_setzen_die_fahrt_nie_fort(aenderung):
    gate, health, _, _, _ = fahrendes_tor()
    t = time.monotonic()
    for schritt in range(60):
        takt(gate, health, t + 0.05 * schritt, **dict(aenderung))
    assert gate._hwt_resume_pending is True


@pytest.mark.parametrize('zeit', ['_status_time', '_estop_time', '_localization_time'])
def test_alte_meldungen_setzen_die_fahrt_nie_fort(zeit):
    gate, health, _, _, _ = fahrendes_tor()
    gate._require_localization = True
    t = time.monotonic()
    for schritt in range(60):
        jetzt = t + 0.05 * schritt
        rad(health, jetzt)
        gate._status_time = gate._estop_time = gate._localization_time = jetzt
        setattr(gate, zeit, t - 1.5)
        CmdVelMissionGate._hwt_release_tick(gate, jetzt, gesund())
    assert gate._hwt_resume_pending is True


@pytest.mark.parametrize('stand', [
    {'recovery_state': 'HOLD'}, {'recovery_state': 'RECOVERY_VALIDATION'},
    {'recovery_state': 'TERMINAL_FAULT', 'latched_fault': 'x'}, {'sources_ready': False}])
def test_nur_mit_gesunden_quellen(stand):
    gate, health, _, _, _ = fahrendes_tor()
    t = time.monotonic()
    for schritt in range(60):
        jetzt = t + 0.05 * schritt
        rad(health, jetzt)
        gate._status_time = gate._estop_time = jetzt
        CmdVelMissionGate._hwt_release_tick(gate, jetzt, dict(gesund(), **stand))
    assert gate._hwt_resume_pending is True


def test_wechsel_von_ruhe_ohne_auftrag_zur_fahrt_zaehlt_neu():
    gate, health, _, _, _ = fahrendes_tor()
    leerlauf = {'state': 'idle', 'active_command': None, 'cancel_pending': False}
    gate._command = Twist()
    t = time.monotonic()
    takt(gate, health, t, _status=leerlauf)
    takt(gate, health, t + 0.5, _status=leerlauf)
    takt(gate, health, t + 0.6, _status=dict(FAHRT))
    assert gate._hwt_resume_pending is True                    # Dauer beginnt neu
    takt(gate, health, t + 0.91, _status=dict(FAHRT))
    assert gate._hwt_resume_pending is False


def test_echter_aussetzer_haelt_an_heilt_und_die_fahrt_geht_weiter():
    """Mit der echten Pruefung: Halt, 1 s gesund, dann faehrt der naechste Befehl."""
    from robot_state_estimation.hwt601_fusion_health import Hwt601FusionHealth
    gate, vorlage, output, status, logs = fahrendes_tor()
    health = Hwt601FusionHealth(True, self_healing=True)
    gate._hwt_guard.health = health
    gate._hwt_resume_pending = False
    gate._mission_authorized = lambda status, now: tor.room_motion_authorized(status)
    nutzlast = {name: dict(vorlage.statuses[name][0]) for name in ('raw', 'yaw', 'wheel')}

    def quellen(ohne=()):
        t = time.monotonic()
        for name in ('raw', 'yaw'):
            health.sample(name, t, t, t)
        if 'wheel' not in ohne:
            rad(health, t)
        for name, daten in nutzlast.items():
            health.status(name, dict(daten), t)
        gate._command_time = gate._status_time = gate._estop_time = t
        gate._localization_time = t
        CmdVelMissionGate._publish(gate)

    quellen()
    assert output[-1].linear.x == 0.05
    beginn = time.monotonic()
    while time.monotonic() - beginn < 0.45:                    # Radmessung fehlt
        quellen(ohne=('wheel',))
        time.sleep(0.02)
    assert health.recovery_state == 'HOLD' and output[-1].linear.x == 0.0
    # Der Grund steht einmal je Halt im Log (Auswertung der naechsten Fahrt)
    gruende = [zeile for zeile in logs if zeile.startswith('Sensorpruefung haelt an: ')]
    assert len(gruende) == 1 and 'wheel' in gruende[0], logs
    gemeldet = json.loads(status[-1].data)
    assert gemeldet['hwt_motion_ready'] is False
    assert gemeldet['selbstheilung']['aktiv'] is True
    assert gemeldet['selbstheilung']['neuer_auftrag_noetig'] is False
    assert 0.2 < gemeldet['selbstheilung']['radluecke_s'] < 1.0
    assert gemeldet['recovery_attempt_limit_per_source'] is None
    halt = time.monotonic()
    while output[-1].linear.x == 0.0 and time.monotonic() - halt < 4.0:
        quellen()
        time.sleep(0.02)
    dauer = time.monotonic() - halt
    assert output[-1].linear.x == 0.05                         # dieselbe Fahrt
    assert 1.2 <= dauer <= 2.0, dauer                          # 1 s gesund + 0,3 s Ruhe
    assert health.latched_fault is None
    assert gate._hwt_resume_pending is False


# --- wartende Raumfahrt: Sperre loest sich, das Tor bleibt fuer Nav2 zu ------
WARTET = dict(FAHRT, phase='wartet')


def test_wartende_fahrt_loest_die_sperre_nach_einer_sekunde_ruhe():
    """Sonst kaeme eine Fahrt mit verlorenem Standort nie frei: Sie wartet auf
    den Standort, und die Schritte der Suche brauchen ein offenes Tor."""
    gate, health, output, _, logs = fahrendes_tor()
    gate._command = Twist()                                    # Nav2 ohne Ziel
    t = time.monotonic()
    for schritt in range(20):
        takt(gate, health, t + 0.05 * schritt, _status=dict(WARTET))
        assert gate._hwt_resume_pending is True, schritt
    takt(gate, health, t + 1.01, _status=dict(WARTET))
    assert gate._hwt_resume_pending is False
    assert gate._hwt_resume_at == t + 1.01
    assert any('die Raumfahrt wartet' in zeile for zeile in logs)
    # Nav2-Befehle bleiben in dieser Phase gesperrt
    assert tor.room_motion_authorized(gate._status) is False
    assert not output or all(m.linear.x == 0.0 for m in output)


@pytest.mark.parametrize('aenderung', [
    {'_hwt_selbstheilung': False},
    {'_hwt_neuer_auftrag': True},                              # Motoren stumm
    {'_status': dict(WARTET, cancel_pending=True)},
    {'_status': dict(WARTET, state='canceling')},
    {'_status': dict(WARTET, active_command={'type': 'explore'})},
    {'_status': dict(WARTET, active_command=None)},
    {'twist': [0.05, 0.0, 0.0, 0.0, 0.0, 0.0]},
])
def test_wartende_fahrt_gegenfaelle(aenderung):
    gate, health, _, _, _ = fahrendes_tor()
    gate._command = Twist()
    t = time.monotonic()
    for schritt in range(60):
        takt(gate, health, t + 0.05 * schritt,
             **{'_status': dict(WARTET), **aenderung})
    assert gate._hwt_resume_pending is True


# --- lange geschwiegen: nie von selbst weiter --------------------------------
def schweigen(gate, luecke):
    """Ein Takt der Schutzregel mit der gemeldeten Pause der Radmessung."""
    stand = gesund()
    stand['selbstheilung'] = {'radluecke_s': luecke}
    CmdVelMissionGate._hwt_silence_tick(gate, stand)
    return stand['selbstheilung']['neuer_auftrag_noetig']


@pytest.mark.parametrize('luecke,noetig', [
    (0.0, False), (0.4, False), (3.0, False), (3.1, True), (60.0, True),
    (None, True), (float('nan'), True), ('0.1', True), (True, True)])
def test_nach_langem_schweigen_der_motoren_faehrt_erst_ein_neuer_auftrag(luecke, noetig):
    gate, health, _, _, logs = fahrendes_tor()
    assert schweigen(gate, luecke) is noetig
    assert schweigen(gate, 0.0) is noetig                      # zweiter, kurzer Halt
    t = time.monotonic()
    for schritt in range(60):
        takt(gate, health, t + 0.05 * schritt)
    assert gate._hwt_resume_pending is noetig
    assert any('erst ein neuer Auftrag' in zeile for zeile in logs) is noetig


def test_nach_dem_ende_der_fahrt_ist_die_regel_wieder_frei():
    gate, health, _, _, _ = fahrendes_tor()
    assert schweigen(gate, 10.0) is True
    gate._command = Twist()
    leerlauf = {'state': 'idle', 'active_command': None, 'cancel_pending': False}
    t = time.monotonic()
    for schritt in range(40):
        takt(gate, health, t + 0.05 * schritt, _status=leerlauf)
    assert gate._hwt_resume_pending is False                   # Weg nach 10.22
    assert schweigen(gate, 10.0) is False                      # alte Pause zaehlt nicht mehr


@pytest.mark.parametrize('dauer,geht_weiter', [(2.5, True), (6.0, False)])
def test_not_halt_schon_beim_start_loesen_setzt_nichts_in_bewegung(monkeypatch, dauer,
                                                                 geht_weiter):
    """Start mit gedruecktem Not-Halt am Geraet, eine Raumfahrt wartet schon, jemand
    loest ihn (Gegenpruefung 22.12.2026). Nach laengerem Schweigen faehrt nur ein neuer
    Auftrag; einen kurzen Rueckstand beim Start holt die Fahrt auf."""
    from robot_state_estimation.hwt601_fusion_health import Hwt601FusionHealth
    zeit = [1000.0]
    monkeypatch.setattr(tor.time, 'monotonic', lambda: zeit[0])
    gate, vorlage, output, status, logs = fahrendes_tor()
    health = Hwt601FusionHealth(True, self_healing=True)
    gate._hwt_guard.health = health
    gate._hwt_resume_pending = False
    gate._mission_authorized = lambda status, now: tor.room_motion_authorized(status)
    nutzlast = {name: dict(vorlage.statuses[name][0]) for name in ('raw', 'yaw', 'wheel')}

    def takt_(seit=None, **aenderung):
        zeit[0] += 0.05
        t = zeit[0]
        for name in ('raw', 'yaw'):
            health.sample(name, t, t, t)
        wheel = dict(nutzlast['wheel'])
        if seit is None:
            rad(health, t)
        else:
            wheel.update(encoder_feedback_ok=False, encoder_timing_recovery={
                'selbstheilung': True, 'heilung': {'laeuft': True, 'seit_s': seit}})
        for name, daten in dict(nutzlast, wheel=wheel).items():
            health.status(name, dict(daten), t)
        gate._command_time = gate._status_time = gate._estop_time = t
        gate._localization_time = t
        for name, wert in aenderung.items():
            setattr(gate, name, wert)
        CmdVelMissionGate._publish(gate)
        return output[-1].linear.x

    for schritt in range(int(dauer / 0.05)):
        assert takt_(seit=0.05 * (schritt + 1)) == 0.0
    noetig = json.loads(status[-1].data)['selbstheilung']['neuer_auftrag_noetig']
    assert noetig is not geht_weiter
    assert gate._hwt_resume_pending is not geht_weiter     # ein normaler Start sperrt nichts
    tempo = [takt_() for _ in range(200)]                      # geloest, 10 s gesund
    assert (max(tempo) > 0.0) is geht_weiter
    if geht_weiter:
        return
    assert any('erst ein neuer Auftrag' in zeile for zeile in logs)
    # Der Missionsdienst beendet die Fahrt daraufhin; nach 1 s Ruhe ist das Tor frei
    ende = {'state': 'failed', 'active_command': None, 'cancel_pending': False}
    assert max(takt_(_status=ende, _command=Twist()) for _ in range(40)) == 0.0
    neu = Twist()
    neu.linear.x = 0.05
    assert takt_(_status=dict(FAHRT), _command=neu) == 0.05


# --- echtes Tor (rclpy) ------------------------------------------------------
KERN = RAUMFAHRT + ('hwt_release_without_explorer:=true', 'require_hwt601_fusion:=true')


@pytest.mark.parametrize('parameters,heilt,neueste', [
    (KERN, False, False),
    (KERN + ('hwt_selbstheilung:=true',), True, False),
    (KERN + ('hwt601_active_drive:=true',), False, False),
    (KERN + ('hwt601_active_drive:=true', 'hwt_selbstheilung:=true'), True, True),
])
def test_echtes_tor_schalter(monkeypatch, parameters, heilt, neueste):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._hwt_selbstheilung is heilt
        assert gate._hwt_guard.health.self_healing is heilt
        assert gate._hwt_guard.prefer_latest_wheel is neueste
        assert gate.describe_parameter('hwt_selbstheilung').read_only is True
        assert any('Selbstheilung der Sensoren' in m for _, m in recorder.lines) is heilt
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,fehler', [
    (RAUMFAHRT + ('hwt_selbstheilung:=true', 'hwt_release_without_explorer:=true'),
     'require_hwt601_fusion'),
    (RAUMFAHRT + ('hwt_selbstheilung:=true', 'require_hwt601_fusion:=true'),
     'hwt_release_without_explorer'),
])
def test_echtes_tor_startet_nicht(monkeypatch, parameters, fehler):
    rclpy, _ = _echtes_tor(monkeypatch, parameters)
    try:
        with pytest.raises(ValueError, match=fehler):
            CmdVelMissionGate()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


def test_wert_muss_ja_oder_nein_sein():
    with pytest.raises(ValueError, match='true oder false'):
        tor.hwt_healing_checked('true', True, True)

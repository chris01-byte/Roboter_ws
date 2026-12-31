"""Vertrag der Startdatei der Antriebsprobe rückwärts (Paket Freikommen, Entwurf 3.9).

freikommen_probe.launch.py startet die Basis der Raumfahrt und die echte Kette
AB DEM GLÄTTER (velocity_smoother mit den drei Dateien der Raumfahrt mit
freikommen:=true, collision_monitor unverändert), KEIN Fahrtor, KEIN Regler,
kein Baum, kein Knoten freikommen. Ausgewertet wie ``ros2 launch``, ohne
Prozesse; die Probe läuft hier nie gegen einen Antrieb.
"""
from pathlib import Path

import pytest

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from test_raumfahrt_launch_contract import (  # noqa: E402
    ANTRIEB, BASIS_IMMER, KOLLISION, NAV2_UMBENENNUNGEN, NUR_LESEN, REAL, UEBERLAGE,
    _auswerten, _modul, _raumfahrt, _share, braucht_pakete, karte)  # noqa: F401

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
PROBE = PACKAGE_ROOT / 'launch' / 'freikommen_probe.launch.py'
FREIKOMMEN_OVERLAY = PACKAGE_ROOT / 'config' / 'nav2_freikommen.yaml'
KETTE = {
    ('velocity_smoother', 'nav2_velocity_smoother', 'velocity_smoother'),
    ('collision_monitor', 'nav2_collision_monitor', 'collision_monitor'),
    ('lifecycle_manager_freikommen_probe', 'nav2_lifecycle_manager', 'lifecycle_manager'),
}
# Was in der Probe nie laufen darf: alles vor dem Glätter und alles, was
# Fahrbefehle erzeugt oder Aufträge annimmt
VERBOTEN = {'cmd_vel_mission_gate', 'controller_server', 'planner_server', 'behavior_server',
            'bt_navigator', 'freikommen', 'mission_manager', 'localization_guard',
            'localization_look_around', 'amcl', 'rosbridge_websocket', 'safety_monitor',
            'teleop_node', 'joy_node'}


def _probe(**argumente):
    werte = {'stillstand_bestaetigt': 'true'}
    werte.update(argumente)
    return _auswerten(PROBE, **werte)


@braucht_pakete
@pytest.mark.parametrize('antrieb,leser', [('false', NUR_LESEN), ('true', ANTRIEB)])
def test_knotensatz_basis_und_kette_ab_dem_glaetter(antrieb, leser):
    lauf = _probe(antrieb=antrieb)
    assert lauf.satz() == BASIS_IMMER | {leser} | KETTE
    assert not lauf.namen() & VERBOTEN


@braucht_pakete
def test_vorgabe_ohne_antrieb():
    assert _probe().satz() == _probe(antrieb='false').satz()
    assert NUR_LESEN in _probe().satz()


@braucht_pakete
def test_glaetter_mit_den_drei_dateien_der_raumfahrt_mit_freikommen():
    glaetter = _probe(antrieb='true').eins('velocity_smoother')
    # Realprofil aus dem installierten Paket, die beiden Ueberlagen neben der
    # Startdatei (wie der Kern)
    assert glaetter.parameter == [_share('robot_navigation', 'config', 'nav2_params_real.yaml'),
                                  str(UEBERLAGE), str(FREIKOMMEN_OVERLAY)]
    # dieselben Umbenennungen wie im Kern: Eingang cmd_vel_nav
    assert glaetter.umbenennungen == NAV2_UMBENENNUNGEN['velocity_smoother']
    # installiertes Realprofil = Arbeitskopie
    assert Path(glaetter.dateien[0]).read_bytes() == REAL.read_bytes()


@braucht_pakete
def test_glaetter_wie_der_kern_mit_freikommen():
    kern = _modul(PACKAGE_ROOT / 'launch' / 'raumfahrt_kern.launch.py')
    probe = _modul(PROBE)
    assert probe.NAV2_FREIKOMMEN == kern.NAV2_FREIKOMMEN
    assert probe.NAV2_RAUMFAHRT == kern.NAV2_RAUMFAHRT
    assert probe.KOLLISIONSMONITOR == kern.KOLLISIONSMONITOR
    assert probe._nav2_real() == kern._dateien()['nav2_real']


@braucht_pakete
def test_kollisionsmonitor_unveraendert():
    monitor = _probe(antrieb='true').eins('collision_monitor')
    assert monitor.parameter == [str(KOLLISION)]
    assert monitor.umbenennungen == []


@braucht_pakete
def test_niemand_ausser_dem_glaetter_am_eingang_cmd_vel_nav():
    lauf = _probe(antrieb='true')
    for knoten in lauf.knoten:
        ziele = {b for _a, b in knoten.umbenennungen}
        if knoten.name != 'velocity_smoother':
            assert 'cmd_vel_nav' not in ziele, knoten.name
            assert 'cmd_vel_nav_raw' not in ziele, knoten.name
            assert 'cmd_vel_freikommen_raw' not in ziele, knoten.name


@braucht_pakete
def test_verwalter_nur_fuer_glaetter_und_monitor():
    verwalter = _probe().eins('lifecycle_manager_freikommen_probe')
    assert verwalter.werte['autostart'] is True
    assert list(verwalter.werte['node_names']) == ['velocity_smoother', 'collision_monitor']
    assert sorted(verwalter.werte) == ['autostart', 'node_names']


@braucht_pakete
def test_basis_wie_die_raumfahrt_mit_100_ms(karte):  # noqa: F811
    probe = _probe(antrieb='true')
    raumfahrt = _raumfahrt(karte, antrieb='true', hwt601_accel_ms='100')
    basis = {name for name, _p, _x in BASIS_IMMER} | {'base_hardware'}
    for name in sorted(basis):
        a, b = probe.eins(name), raumfahrt.eins(name)
        assert (a.paket, a.programm, a.parameter, a.umbenennungen, a.argumente, a.zeit) == \
            (b.paket, b.programm, b.parameter, b.umbenennungen, b.argumente, b.zeit), name
    antrieb = probe.eins('base_hardware').werte
    assert antrieb['accel_ms'] == 100 and antrieb['decel_ms'] == 100
    assert antrieb['dry_run'] is False and antrieb['allow_rs485'] is True


@braucht_pakete
def test_kette_steht_vor_dem_antrieb():
    lauf = _probe(antrieb='true')
    for name, _p, _x in KETTE:
        assert lauf.eins(name).zeit < lauf.eins('base_hardware').zeit


@braucht_pakete
@pytest.mark.parametrize('argumente,text', [
    ({'hwt601_accel_ms': '2000'}, 'nimmt die Probe nicht an'),
    ({'freikommen': 'true'}, 'nimmt die Probe nicht an'),
    ({'karte': '/tmp/x.yaml'}, 'nimmt die Probe nicht an'),
    ({'antrieb': 'ja'}, 'antrieb:= muss true oder false sein'),
    ({'stillstand_bestaetigt': 'false'}, 'stillstand_bestaetigt:=true'),
])
def test_vorpruefung_bricht_ab_bevor_etwas_startet(argumente, text):
    werte = {'stillstand_bestaetigt': 'true'}
    werte.update(argumente)
    with pytest.raises(RuntimeError, match=text) as fehler:
        _auswerten(PROBE, **werte)
    assert 'nichts gestartet' in str(fehler.value)


def test_kopf_nennt_halt_und_hinten():
    text = ' '.join(PROBE.read_text(encoding='utf-8').replace('#', ' ').split())
    assert 'Nach hinten sieht Amadeus nichts' in text
    assert 'NOT-AUS der App wirkt hier NICHT' in text
    assert 'freikommen_probe.py' in text
    for wort in ('Fahrtor', 'Regler'):
        assert wort in text.split('BEWUSST NICHT DABEI:')[1][:200], wort

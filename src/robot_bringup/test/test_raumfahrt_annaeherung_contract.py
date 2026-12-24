"""Vertrag des Pakets Annäherung in der Raumfahrt (Startdateien; KONZEPT 10.40).

Mit annaeherung:=true (nur zusammen mit einparken:=true) dieselben Knoten wie
mit einparken:=true; anders sind nur: der Kollisionsmonitor lädt
kollisionsmonitor_annaeherung.yaml statt kollisionsmonitor_raumfahrt.yaml,
planner_server und controller_server bekommen nav2_annaeherung.yaml als
letzte Datei, tuerweg_planer den Parameter annaeherung und keinen Ordner für
angelernte Durchfahrten (KONZEPT 10.42), und eine Meldung mehr.
Mit false oder ohne das Argument derselbe Lauf wie vorher.
"""
import sys
from pathlib import Path

import pytest
import yaml

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from launch.actions import DeclareLaunchArgument  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_raumfahrt_einparken_contract import (  # noqa: E402
    EP_KNOTEN, MELDUNG_EP, PARAMETER, _kern, _stand_ep, karte)
from test_raumfahrt_launch_contract import (  # noqa: E402
    KERN, Lauf, RAUMFAHRT, _modul, _raumfahrt, braucht_pakete)

SRC = Path(__file__).resolve().parents[2]
CONFIG = SRC / 'robot_bringup' / 'config'
REAL = SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
AN = 'annaeherung'
MELDUNG_AN = (
    'Annäherung (annaeherung:=true): Der Kollisionsmonitor bremst vor Hindernissen an der '
    'gepolsterten Kontur, statt 12 cm davor jede Bewegung anzuhalten; Drehen und '
    'Zurückweichen bleiben möglich. Planer und Einparken rechnen mit der echten Kontur. '
    'Angelernte Durchfahrten bleiben ungenutzt.')
# für den Türweg-Knoten; ohne Ordner holt er keine angelernte Durchfahrt
WERTE_AN = {'annaeherung': True, 'durchfahrten_ordner': ''}

__all__ = ['karte']        # Fixture aus dem Vertrag des Einparkens


def _yaml(pfad):
    return yaml.safe_load(Path(pfad).read_text(encoding='utf-8'))


def _kontur_real():
    """(footprint als Punkte, footprint_padding) der lokalen Kostenkarte im Realprofil."""
    lokal = _yaml(REAL)['local_costmap']['local_costmap']['ros__parameters']
    return yaml.safe_load(lokal['footprint']), lokal['footprint_padding']


def _gepolstert(punkte, polster):
    """Wie Nav2 padFootprint: jede Koordinate um das Polster vom Mittelpunkt weg."""
    def weg(w):
        return w + polster if w > 0 else w - polster
    return [[weg(x), weg(y)] for x, y in punkte]


def _monitor(pfad):
    return _yaml(pfad)['collision_monitor']['ros__parameters']


def _datei(knoten, ende):
    return [p for p in knoten.parameter if str(p).endswith(ende)]


# --- Konstanten und Dateien ---------------------------------------------------

def test_konstanten_des_kerns():
    kern = _modul(KERN)
    assert kern.ANNAEHERUNG == AN and kern.ANNAEHERUNG_VORGABE == 'false'
    assert kern.ANNAEHERUNG_PARAMETER == WERTE_AN
    assert kern.ANNAEHERUNG_MELDUNG == MELDUNG_AN
    assert Path(kern.KOLLISIONSMONITOR_ANNAEHERUNG).name == 'kollisionsmonitor_annaeherung.yaml'
    assert Path(kern.NAV2_ANNAEHERUNG).name == 'nav2_annaeherung.yaml'
    assert kern.STAND_ANNAEHERUNG == (
        ('robot_navigation', 'robot_navigation.einparken',
         ('DREHFORM_KONTUR', 'dahinter_kontur')),
        ('robot_navigation', 'robot_navigation.tuerweg_planer',
         ('REGLER_GERADE', 'gerade_ende')))
    for modul, namen in ((SRC / 'robot_navigation' / 'robot_navigation' / 'einparken.py',
                          ('DREHFORM_KONTUR', 'dahinter_kontur')),
                         (SRC / 'robot_navigation' / 'robot_navigation' / 'tuerweg_planer.py',
                          ('REGLER_GERADE', 'gerade_ende'))):
        text = modul.read_text(encoding='utf-8')
        assert all(n in text for n in namen), modul


def test_monitor_knotenwerte_quelle_und_laser_wie_in_der_raumfahrt():
    raum = _monitor(CONFIG / 'kollisionsmonitor_raumfahrt.yaml')
    an = _monitor(CONFIG / 'kollisionsmonitor_annaeherung.yaml')
    eigen_raum = set(raum['polygons']) | {'polygons'}
    eigen_an = set(an['polygons']) | {'polygons'}
    assert ({k: v for k, v in raum.items() if k not in eigen_raum}
            == {k: v for k, v in an.items() if k not in eigen_an})
    assert an['observation_sources'] == ['laser']
    assert an['laser'] == {'type': 'scan', 'topic': '/scan_normiert', 'enabled': True}
    assert an['cmd_vel_in_topic'] == 'cmd_vel_smoothed' and an['cmd_vel_out_topic'] == 'cmd_vel'


def test_monitor_annaeherung_an_der_kontur_der_kostenkarte():
    an = _monitor(CONFIG / 'kollisionsmonitor_annaeherung.yaml')
    assert an['polygons'] == ['Annaeherung', 'StopKontur']
    assert 'StopVorne' not in an
    poly = an['Annaeherung']
    assert poly == {'type': 'polygon', 'action_type': 'approach',
                    'footprint_topic': '/local_costmap/published_footprint',
                    'time_before_collision': 2.0, 'simulation_time_step': 0.1,
                    'max_points': 3, 'visualize': False, 'enabled': True}
    # dieselbe Schwelle wie heute StopVorne
    raum = _monitor(CONFIG / 'kollisionsmonitor_raumfahrt.yaml')
    assert poly['max_points'] == raum['StopVorne']['max_points']
    # die Kontur kommt aus der lokalen Kostenkarte des Reglers (Realprofil)
    lokal = _yaml(REAL)['local_costmap']['local_costmap']['ros__parameters']
    assert lokal['footprint_padding'] == pytest.approx(0.02)


def test_monitor_rueckhalt_ist_genau_die_gepolsterte_kontur():
    """StopKontur hält ohne Kontur der Kostenkarte; mit ihr nie früher als die
    Annäherung: dieselbe Form (Realprofil mit Polster), Halt erst ab mehr Punkten."""
    an = _monitor(CONFIG / 'kollisionsmonitor_annaeherung.yaml')
    stop = an['StopKontur']
    assert stop['type'] == 'polygon' and stop['action_type'] == 'stop' and stop['enabled']
    assert stop['max_points'] == an['Annaeherung']['max_points']
    punkte, polster = _kontur_real()
    erwartet = _gepolstert(punkte, polster)
    ist = [stop['points'][i:i + 2] for i in range(0, len(stop['points']), 2)]
    assert len(ist) == len(erwartet)
    for a, b in zip(ist, erwartet):
        assert a == pytest.approx(b)
    # dieselbe Form rechnet die Einparken-Regel als Drehform (vorn, hinten, halb)
    xs = [x for x, _y in ist]
    ys = [y for _x, y in ist]
    assert max(xs) == pytest.approx(0.33) and min(xs) == pytest.approx(-0.13)
    assert max(ys) == pytest.approx(0.25) and min(ys) == pytest.approx(-0.25)


def test_nav2_annaeherung_regler_gerade_wie_durchfahrt_nur_dreht_er_frueher():
    kern = _modul(KERN)
    ep = _yaml(kern.NAV2_EINPARKEN)['controller_server']['ros__parameters']
    an = _yaml(kern.NAV2_ANNAEHERUNG)
    assert set(an) == {'controller_server', 'planner_server', 'global_costmap'}
    regler = an['controller_server']['ros__parameters']
    assert set(regler) == {'controller_plugins', 'Gerade'}
    assert regler['controller_plugins'] == ep['controller_plugins'] + ['Gerade']
    durch, gerade = ep['Durchfahrt'], regler['Gerade']
    anders = {k for k in set(durch) | set(gerade) if durch.get(k) != gerade.get(k)}
    assert anders == {'rotate_to_heading_min_angle', 'use_collision_detection'}
    raum = _yaml(CONFIG / 'nav2_raumfahrt.yaml')['controller_server']['ros__parameters']
    real = _yaml(REAL)['controller_server']['ros__parameters']
    normal = {**real['FollowPath'], **raum['FollowPath']}
    assert (gerade['rotate_to_heading_min_angle'] < normal['rotate_to_heading_min_angle']
            < durch['rotate_to_heading_min_angle'])
    assert gerade['rotate_to_heading_min_angle'] == pytest.approx(0.10)
    # die gerade Strecke prüfen Knoten und Kollisionsmonitor (Kopf der Datei), nicht der
    # Regler selbst; die anderen Regler prüfen weiter selbst
    assert gerade['use_collision_detection'] is False and gerade['allow_reversing'] is False
    assert durch['use_collision_detection'] is True
    assert normal.get('use_collision_detection', True) is True
    # der Knoten wählt genau diesen Namen
    knoten = (SRC / 'robot_navigation' / 'robot_navigation' / 'tuerweg_planer.py').read_text(
        encoding='utf-8')
    assert "REGLER_GERADE = 'Gerade'" in knoten


def test_nav2_annaeherung_planer_kreis_aus_der_kontur():
    """Planer-Kreis = halbe Breite der Kontur plus Polster (wie die lokale Kontur);
    die 5 cm globale Planungsreserve des Realprofils entfallen nur mit dem Schalter."""
    kern = _modul(KERN)
    an = _yaml(kern.NAV2_ANNAEHERUNG)['global_costmap']['global_costmap']['ros__parameters']
    assert set(an) == {'robot_radius'}
    punkte, polster = _kontur_real()
    halb = max(abs(y) for _x, y in punkte)
    assert an['robot_radius'] == pytest.approx(halb + polster)
    real = _yaml(REAL)['global_costmap']['global_costmap']['ros__parameters']
    assert an['robot_radius'] < real['robot_radius']
    # die Raumfahrt selbst ändert den Kreis nicht
    raum = _yaml(CONFIG / 'nav2_raumfahrt.yaml')['global_costmap']['global_costmap'][
        'ros__parameters']
    assert 'robot_radius' not in raum and 'footprint' not in raum


def test_nav2_annaeherung_zweiter_rechenweg_nur_ohne_abkuerzung():
    """Der erste Planer bleibt, wie er ist; der zweite ist derselbe ohne A*."""
    kern = _modul(KERN)
    an = _yaml(kern.NAV2_ANNAEHERUNG)['planner_server']['ros__parameters']
    real = _yaml(REAL)['planner_server']['ros__parameters']
    zweiter = _navigation('tuerweg_planer').PLANER_ZWEITER
    assert set(an) == {'planner_plugins', zweiter}
    assert real['planner_plugins'] == ['GridBased']
    assert an['planner_plugins'] == ['GridBased', zweiter]
    assert real['GridBased']['use_astar'] is True
    assert an[zweiter] == {**real['GridBased'], 'use_astar': False}


# --- Kern ---------------------------------------------------------------------

@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_ohne_argument_gleich_false_gleich_heute(karte, tmp_path, monkeypatch, antrieb):
    _stand_ep(tmp_path, monkeypatch)
    ohne = _kern(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true')
    mit = _kern(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true',
                annaeherung='false')
    assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen
    assert _datei(ohne.eins('collision_monitor'), 'kollisionsmonitor_raumfahrt.yaml')
    assert MELDUNG_AN not in ohne.meldungen


@braucht_pakete
@pytest.mark.parametrize('stufe', ['aus', 'suchen'])
def test_mit_annaeherung_monitor_planer_regler_und_knoten(karte, tmp_path, monkeypatch, stufe):
    _stand_ep(tmp_path, monkeypatch)
    ep = _kern(karte, wiederfinden=stufe, einparken='true')
    an = _kern(karte, wiederfinden=stufe, einparken='true', annaeherung='true')
    assert an.satz() == ep.satz() and EP_KNOTEN in an.satz()
    # Kollisionsmonitor: die andere Datei, sonst gleich
    mon_ep, mon_an = ep.eins('collision_monitor'), an.eins('collision_monitor')
    assert [Path(str(p)).name for p in mon_ep.parameter] == ['kollisionsmonitor_raumfahrt.yaml']
    assert [Path(str(p)).name for p in mon_an.parameter] == [
        'kollisionsmonitor_annaeherung.yaml']
    assert mon_an.umbenennungen == mon_ep.umbenennungen and mon_an.zeit == mon_ep.zeit
    # Planer und Regler: genau eine Datei mehr, als letzte
    for name in ('planner_server', 'controller_server'):
        k_ep, k_an = ep.eins(name), an.eins(name)
        assert str(k_an.parameter[-1]).endswith('nav2_annaeherung.yaml'), name
        assert k_an.parameter[:-1] == k_ep.parameter, name
        assert k_an.umbenennungen == k_ep.umbenennungen
    # Regler: nav2_einparken.yaml vor nav2_annaeherung.yaml (Liste der Regler)
    regler = [Path(str(p)).name for p in an.eins('controller_server').parameter
              if str(p).endswith('.yaml')]
    assert regler.index('nav2_einparken.yaml') < regler.index('nav2_annaeherung.yaml')
    # Türweg-Knoten: Parameter annaeherung, nach den Werten des Einparkens (die letzte
    # Angabe gilt: kein Ordner für angelernte Durchfahrten)
    tw_ep, tw_an = ep.eins('tuerweg_planer'), an.eins('tuerweg_planer')
    assert PARAMETER in tw_an.parameter and WERTE_AN in tw_an.parameter
    assert tw_an.parameter.index(PARAMETER) < tw_an.parameter.index(WERTE_AN)
    assert [p for p in tw_an.parameter if p != WERTE_AN] == tw_ep.parameter
    assert PARAMETER['durchfahrten_ordner'] and WERTE_AN['durchfahrten_ordner'] == ''
    # alle anderen Knoten gleich
    geaendert = {'collision_monitor', 'planner_server', 'controller_server', 'tuerweg_planer'}
    assert ({k.name: k for k in an.knoten if k.name not in geaendert}
            == {k.name: k for k in ep.knoten if k.name not in geaendert})
    assert an.meldungen == ep.meldungen + [MELDUNG_AN]
    assert MELDUNG_EP in an.meldungen


@braucht_pakete
def test_nur_mit_einparken(karte, tmp_path, monkeypatch):
    _stand_ep(tmp_path, monkeypatch)
    kern = _modul(KERN)
    for einparken in ('false', None):
        lauf = Lauf()
        mehr = {} if einparken is None else {'einparken': einparken}
        with pytest.raises(RuntimeError, match='nur zusammen mit einparken:=true'):
            _kern(karte, lauf, wiederfinden='suchen', annaeherung='true', **mehr)
        assert lauf.knoten == [] and lauf.meldungen == []
    assert 'nichts gestartet' in kern.ANNAEHERUNG_GRUND_EINPARKEN


@braucht_pakete
@pytest.mark.parametrize('wert', ['ja', 'True', '1', ''])
def test_nur_true_oder_false(karte, tmp_path, monkeypatch, wert):
    _stand_ep(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='annaeherung:= muss true oder false sein'):
        _kern(karte, lauf, einparken='true', annaeherung=wert)
    assert lauf.knoten == [] and lauf.meldungen == []


@braucht_pakete
@pytest.mark.parametrize('datei, namen', [
    ('einparken.py', ('DREHFORM_KONTUR', 'dahinter_kontur')),
    ('tuerweg_planer.py', ('REGLER_GERADE', 'gerade_ende')),
])
def test_alter_stand_bricht_ab(karte, tmp_path, monkeypatch, datei, namen):
    alt = (SRC / 'robot_navigation' / 'robot_navigation' / datei).read_text(encoding='utf-8')
    for name in namen:
        alt = alt.replace(name, 'X' * len(name))
    _stand_ep(tmp_path, monkeypatch, {datei: alt})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='robot_navigation ist zu alt für annaeherung:=true'):
        _kern(karte, lauf, einparken='true', annaeherung='true')
    assert lauf.knoten == [] and lauf.meldungen == []


# --- Raumfahrt (äußere Startdatei) --------------------------------------------

def test_raumfahrt_nimmt_annaeherung_an():
    raumfahrt = _modul(RAUMFAHRT)
    # danach nur noch die Schalter aus KONZEPT 10.42 (eigener Vertragstest)
    assert raumfahrt.ARGUMENTE.count(AN) == 1
    assert raumfahrt.ARGUMENTE[raumfahrt.ARGUMENTE.index(AN) + 1:] == (
        'sensorheilung', 'weiterfahren')
    deklariert = {e.name: e for e in raumfahrt.generate_launch_description().entities
                  if isinstance(e, DeclareLaunchArgument)}
    assert set(deklariert) == set(raumfahrt.ARGUMENTE)
    assert deklariert[AN].default_value[0].text == 'false'
    text = RAUMFAHRT.read_text(encoding='utf-8')
    assert "'annaeherung': LaunchConfiguration('annaeherung')," in text
    kopf = text.split('import importlib.util')[0]
    assert '[--annaeherung]' in kopf


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_raumfahrt_mit_annaeherung_wie_der_kern(karte, tmp_path, monkeypatch, antrieb):
    _stand_ep(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true',
                      annaeherung='true')
    kern = _kern(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true',
                 annaeherung='true')
    for name in ('tuerweg_planer', 'planner_server', 'controller_server', 'collision_monitor'):
        assert lauf.eins(name) == kern.eins(name), name
    assert MELDUNG_AN in lauf.meldungen
    ohne = _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true')
    mit = _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true',
                     annaeherung='false')
    assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen


# --- Beide Pakete zusammen: aus der Klemme zurück (KONZEPT 10.44) -------------------------

ZURUECK = CONFIG / 'kollisionsmonitor_annaeherung_zurueck.yaml'
MELDUNG_ZURUECK = (
    'Zurücksetzen an engen Türen (annaeherung und freikommen): Hält der Kollisionsmonitor '
    'Amadeus dort 2 s an, setzt er selbst gerade zurück (höchstens 0,24 m mit 0,02 m/s, nur wo '
    'sein Gehäuse eben war) und setzt versetzt neu an; an anderen Stellen nicht. Steht etwas '
    'Neues in der Tür, etwa eine Person, wartet er. Nach hinten sieht er nichts: nicht hinter '
    'ihm stehen, nichts hinter ihm abstellen.')


def _navigation(modul):
    sys.path.insert(0, str(SRC / 'robot_navigation'))
    try:
        return __import__(f'robot_navigation.{modul}', fromlist=['x'])
    finally:
        sys.path.pop(0)


def test_overlay_zurueck_aendert_genau_vier_werte():
    neu = _monitor(ZURUECK)
    assert set(neu) == {'Annaeherung', 'StopKontur'}
    assert set(neu['Annaeherung']) == {'footprint_topic', 'visualize', 'polygon_pub_topic'}
    assert set(neu['StopKontur']) == {'points'}
    # StopKontur: das Gehäuse ohne Polster (dieselben Maße wie im Fahrtor), sonst wie vorher
    kontur, _polster = _kontur_real()
    p = neu['StopKontur']['points']
    punkte = {(x, y) for x, y in zip(p[0::2], p[1::2])}
    assert punkte == {tuple(q) for q in kontur}
    tor = _navigation('cmd_vel_mission_gate')
    assert punkte == set(tor.FREIKOMMEN_KOERPER)
    alt = _monitor(CONFIG / 'kollisionsmonitor_annaeherung.yaml')
    assert alt['StopKontur']['max_points'] == tor.FREIKOMMEN_HALT_MEHR_ALS
    assert alt['StopKontur']['action_type'] == 'stop' and alt['StopKontur']['enabled'] is True


def test_kontur_vom_knoten_ist_die_der_kostenkarte():
    """Vorwärts und beim Drehen prüft der Monitor gegen dieselbe Kontur wie ohne Overlay. Er
    meldet, womit er wirklich rechnet; das Fahrtor lauscht dort und verlangt genau sie."""
    mk, tor = _navigation('monitor_kontur'), _navigation('cmd_vel_mission_gate')
    an = _monitor(ZURUECK)['Annaeherung']
    assert an['footprint_topic'] == '/kollisionsmonitor_kontur'
    assert an['visualize'] is True
    assert an['polygon_pub_topic'] == tor.FREIKOMMEN_KONTUR_THEMA == '/kollisionsmonitor_sicht'
    # Humble: ein haltender Bereich davor beendete die Prüfung, bevor die Kontur neu ist
    assert _monitor(CONFIG / 'kollisionsmonitor_annaeherung.yaml')['polygons'][0] == 'Annaeherung'
    quelle = Path(mk.__file__).read_text(encoding='utf-8')
    assert "self.declare_parameter('topic', 'kollisionsmonitor_kontur')" in quelle
    kontur, polster = _kontur_real()
    voll = [list(q) for q in zip(mk.VOLL_PUNKTE[0::2], mk.VOLL_PUNKTE[1::2])]
    assert sorted(voll) == sorted([round(w, 6) for w in q]
                                  for q in _gepolstert(kontur, polster))
    assert tor.kontur_ist_voll(voll)
    # so schnell, wie das Fahrtor sie verlangt, und auch für den Anlauf der Rückfahrt
    assert "self.declare_parameter('rate_hz', 20.0)" in quelle
    assert tor.FREIKOMMEN_KONTUR_ALTER_S >= 5 / 20.0
    gl = _navigation('freikommen_gleichlauf')
    assert gl.KNOTEN_ANLAUF_MPS > -mk.V_RUECK_MPS > 0.0


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_beide_pakete_monitor_tor_und_knoten(karte, tmp_path, monkeypatch, antrieb):
    _stand_ep(tmp_path, monkeypatch)
    werte = {'antrieb': antrieb, 'wiederfinden': 'suchen', 'einparken': 'true'}
    an = _kern(karte, annaeherung='true', **werte)
    fk = _kern(karte, freikommen='true', **werte)
    beide = _kern(karte, annaeherung='true', freikommen='true', **werte)
    kontur = ('monitor_kontur', 'robot_navigation', 'monitor_kontur')
    assert beide.satz() == an.satz() | fk.satz() | {kontur}
    assert kontur not in an.satz() and kontur not in fk.satz()
    # Kollisionsmonitor: das Overlay zuletzt; die Kontur kommt vor ihm
    assert [Path(str(p)).name for p in beide.eins('collision_monitor').parameter] == [
        'kollisionsmonitor_annaeherung.yaml', 'kollisionsmonitor_annaeherung_zurueck.yaml']
    assert beide.eins('monitor_kontur').zeit < beide.eins('collision_monitor').zeit
    assert beide.eins('monitor_kontur').parameter == []
    # Fahrtor: genau ein Schlüssel mehr als mit Freikommen allein, ein echter Wahrheitswert
    tor_fk = fk.eins('cmd_vel_mission_gate').werte
    tor = beide.eins('cmd_vel_mission_gate').werte
    assert tor == {**tor_fk, 'freikommen_annaeherung': True}
    assert tor['freikommen_annaeherung'] is True and 'freikommen_annaeherung' not in tor_fk
    assert 'freikommen_annaeherung' not in an.eins('cmd_vel_mission_gate').werte
    # Knoten: je ein Schalter
    assert beide.eins('freikommen').werte == {'annaeherung': True}
    assert fk.eins('freikommen').werte == {}
    assert beide.eins('tuerweg_planer').parameter == an.eins('tuerweg_planer').parameter + [
        {'zuruecksetzen': True}]
    # alle anderen wie in ihrem Paket
    for name in ('planner_server', 'controller_server'):
        assert beide.eins(name) == an.eins(name), name
    for name in ('velocity_smoother', 'bt_navigator', 'mission_manager'):
        assert beide.eins(name) == fk.eins(name), name
    assert MELDUNG_ZURUECK in beide.meldungen
    assert MELDUNG_ZURUECK not in an.meldungen + fk.meldungen
    kern = _modul(KERN)
    assert kern.ZURUECK_MELDUNG == MELDUNG_ZURUECK
    # nicht zugleich die 0,40 m des Pakets Freikommen allein
    assert kern.FREIKOMMEN_MELDUNG in fk.meldungen
    assert kern.FREIKOMMEN_MELDUNG not in beide.meldungen


def test_erlaubnis_zum_zuruecksetzen_ein_thema_ein_schema():
    fk, tp = _navigation('freikommen'), _navigation('tuerweg_planer')
    assert fk.RUECKZUG_THEMA == tp.RUECKZUG_THEMA == '/tuerweg/rueckzug_json'
    assert fk.RUECKZUG_SCHEMA == tp.RUECKZUG_SCHEMA
    # Baum: höchstens ein Warten (3 s) und ein Plan (2 s) zwischen Frage und Freikommen
    assert fk.RUECKZUG_ALTER_S > 3.0 + 2.0


@braucht_pakete
@pytest.mark.parametrize('datei, name', [
    ('cmd_vel_mission_gate.py', 'freikommen_annaeherung'), ('freikommen.py', 'monitor_aus_topic'),
    ('tuerweg_planer.py', 'zuruecksetzen'), ('monitor_kontur.py', 'rueckzug_erlaubt')])
def test_beide_pakete_mit_altem_stand_brechen_ab(karte, tmp_path, monkeypatch, datei, name):
    alt = (SRC / 'robot_navigation' / 'robot_navigation' / datei).read_text(encoding='utf-8')
    _stand_ep(tmp_path, monkeypatch, {datei: alt.replace(name, 'X' * len(name))})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='zu alt für annaeherung:=true mit freikommen:=true'):
        _kern(karte, lauf, wiederfinden='suchen', einparken='true', annaeherung='true',
              freikommen='true')
    assert lauf.knoten == [] and lauf.meldungen == []

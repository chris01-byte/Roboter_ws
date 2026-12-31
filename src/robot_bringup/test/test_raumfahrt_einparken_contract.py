"""Vertrag des Einparkens in der Raumfahrt (Startdateien; KONZEPT 10.32).

Mit einparken:=true genau ein Knoten mehr (tuerweg_planer mit art einparken,
bei 7 s vor Nav2), der planner_server bietet Aktion und Pruefdienst unter
planer/... an, bt_navigator und mission_manager bekommen den Baum mit Etappen,
der controller_server eine dritte Datei, eine Meldung mehr; sonst alles wie
vorher. Mit false oder ohne das Argument derselbe Lauf wie vorher.
"""
import ast
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from launch.actions import DeclareLaunchArgument  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_raumfahrt_launch_contract import (  # noqa: E402
    KERN, KERN_NAMEN, Lauf, RAUMFAHRT, _auswerten, _modul, _raumfahrt, braucht_pakete)

SRC = Path(__file__).resolve().parents[2]
NAVIGATION = SRC / 'robot_navigation' / 'robot_navigation'
CONFIG = SRC / 'robot_bringup' / 'config'
EP = 'einparken'
EP_KNOTEN = ('tuerweg_planer', 'robot_navigation', 'tuerweg_planer')
MELDUNG_EP = (
    'Einparken: Vor engen Türen der gespeicherten Karte hält Amadeus auf der Türachse, '
    'dreht auf der Stelle zur Tür und fährt gerade hindurch; ohne Platz zum Drehen oder '
    'mit Hindernis bleibt der Weg des Planers.')
TEILE = ('send_goal', 'cancel_goal', 'get_result', 'feedback', 'status')
UMBENENNUNG = [(f'compute_path_to_pose/_action/{t}', f'planer/compute_path_to_pose/_action/{t}')
               for t in TEILE] + [('is_path_valid', 'planer/is_path_valid')]
PARAMETER = {'art': 'einparken', 'ziel_toleranz_xy': 0.15, 'ziel_toleranz_gier': 0.15,
             'haltepunkte_ordner': '~/.local/share/amadeus/haltepunkte',
             'durchfahrten_ordner': '~/.local/share/amadeus/durchfahrten',
             'scan_thema': '/scan_normiert'}
STUFEN = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen')


@pytest.fixture(scope='module')
def karte(tmp_path_factory):
    ordner = tmp_path_factory.mktemp('fassung_einparken')
    (ordner / 'map.pgm').write_bytes(b'P5\n1 1\n255\n\xfe')
    datei = ordner / 'map.yaml'
    datei.write_text('image: map.pgm\nresolution: 0.03\norigin: [0.0, 0.0, 0.0]\n'
                     'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    return str(datei)


def _stand_ep(tmp_path, monkeypatch, ersetzen=None):
    """robot_navigation dieses Stands vor allen anderen auf sys.path; ``ersetzen``:
    {Datei: Text oder None (Datei fehlt)}."""
    ordner = tmp_path / 'stand_ep'
    shutil.copytree(NAVIGATION, ordner / 'robot_navigation',
                    ignore=shutil.ignore_patterns('__pycache__'))
    for name in ['robot_navigation'] + [n for n in list(sys.modules)
                                        if n.startswith('robot_navigation.')]:
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.syspath_prepend(str(ordner))
    for datei, text in (ersetzen or {}).items():
        pfad = ordner / 'robot_navigation' / datei
        if text is None:
            pfad.unlink()
        else:
            pfad.write_text(text, encoding='utf-8')
    # mission_manager mit den Bäumen und der Einstellung dieses Stands vor allen
    # anderen (der Kern findet sie über den Paketindex)
    vorne = tmp_path / 'praefix'
    teilen = vorne / 'share' / 'mission_manager'
    for unter in ('behavior_trees', 'config'):
        shutil.copytree(SRC / 'mission_manager' / unter, teilen / unter)
    index = vorne / 'share' / 'ament_index' / 'resource_index' / 'packages'
    index.mkdir(parents=True)
    (index / 'mission_manager').write_text('')
    alt = __import__('os').environ.get('AMENT_PREFIX_PATH', '')
    monkeypatch.setenv('AMENT_PREFIX_PATH', f'{vorne}:{alt}' if alt else str(vorne))


def _kern(karte, lauf=None, **argumente):
    return _auswerten(KERN, lauf, karte=karte, **argumente)


def _konstante(datei, name):
    """Wert einer Modulkonstante aus dem Quelltext (ohne Import, ohne rclpy)."""
    baum = ast.parse(datei.read_text(encoding='utf-8'))
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign) and any(
                isinstance(z, ast.Name) and z.id == name for z in knoten.targets):
            return ast.literal_eval(knoten.value)
    raise AssertionError(f'{name} fehlt in {datei}')


def _baum(knoten):
    """Pfad des Baums aus den Parametern von bt_navigator oder mission_manager."""
    for p in knoten.parameter:
        if isinstance(p, dict):
            for schluessel in ('default_nav_to_pose_bt_xml', 'go_to_room_behavior_tree'):
                if schluessel in p:
                    return p[schluessel]
    raise AssertionError(f'kein Baum in {knoten.name}')


# --- Konstanten ---------------------------------------------------------------

def test_konstanten_des_kerns():
    kern = _modul(KERN)
    assert kern.EINPARKEN == 'einparken' and kern.EINPARKEN_VORGABE == 'false'
    assert kern.EINPARKEN_KNOTEN == 'tuerweg_planer'
    assert kern.EINPARKEN_UMBENENNUNG == UMBENENNUNG
    assert kern.EINPARKEN_PARAMETER == PARAMETER
    assert kern.EINPARKEN_MELDUNG == MELDUNG_EP
    assert kern.EINPARKEN_BAUM == 'navigate_to_pose_raumfahrt_einparken.xml'
    assert kern.EINPARKEN_FREIKOMMEN_BAUM == 'navigate_to_pose_raumfahrt_freikommen_einparken.xml'
    assert kern.STAND_EINPARKEN == (
        ('robot_navigation', 'robot_navigation.tuerweg_planer',
         ('TuerwegPlaner', 'PLANER_PFAD_GUELTIG', 'RUHE_FRIST_S')),
        ('robot_navigation', 'robot_navigation.einparken', ('einparken_plan', 'DREH_RADIUS_M')),
        ('robot_navigation', 'robot_navigation.haltepunkt', ('etappe', 'zuordnen', 'laden')),
        ('robot_navigation', 'robot_navigation.durchfahrt',
         ('etappe', 'zuordnen', 'laden', 'rest_ab')),
        ('robot_navigation', 'robot_navigation.laserbild',
         ('ausrichten', 'korridor_belegt', 'umrechnung')))


def test_namen_wie_im_knoten():
    """Start und Knoten nennen dieselben Namen: sonst fände der Knoten den Planer
    nicht, und der Baum riefe den Planer am Einparken vorbei."""
    kern = _modul(KERN)
    knoten = NAVIGATION / 'tuerweg_planer.py'
    assert _konstante(knoten, 'PLANER_AKTION') == kern.EINPARKEN_PLANER_AKTION
    assert _konstante(knoten, 'PLANER_PFAD_GUELTIG') == kern.EINPARKEN_PLANER_PRUEFUNG
    assert _konstante(knoten, 'AKTION') == 'compute_path_to_pose'
    assert _konstante(knoten, 'PFAD_GUELTIG') == 'is_path_valid'
    assert 'einparken' in _konstante(knoten, 'ARTEN')
    # die Bäume rufen Planer und Prüfung unter dem Standardnamen (ohne server_name
    # oder service_name)
    for datei in (kern.EINPARKEN_BAUM, kern.EINPARKEN_FREIKOMMEN_BAUM):
        text = (SRC / 'mission_manager' / 'behavior_trees' / datei).read_text(encoding='utf-8')
        rufe = re.findall(r'<(?:ComputePathToPose|IsPathValid)\b[^>]*>', text)
        assert rufe and all('server_name' not in r and 'service_name' not in r for r in rufe)


def test_regler_der_durchfahrt_wie_followpath_nur_langsamer_und_genauer():
    """Angelernte Durchfahrt (KONZEPT 10.37, Stufe D-1): Der zweite Regler ist
    FollowPath der Raumfahrt mit denselben Prüfungen; anders sind nur Tempo, Vorausblick,
    die Schwelle für das Drehen auf der Stelle und der Kurvenradius, ab dem er bremst."""
    kern = _modul(KERN)
    real = yaml.safe_load((SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml')
                          .read_text(encoding='utf-8'))['controller_server']['ros__parameters']
    raum = yaml.safe_load((CONFIG / 'nav2_raumfahrt.yaml').read_text(encoding='utf-8'))[
        'controller_server']['ros__parameters']
    ep = yaml.safe_load(Path(kern.NAV2_EINPARKEN).read_text(encoding='utf-8'))[
        'controller_server']['ros__parameters']
    assert ep['controller_plugins'] == real['controller_plugins'] + ['Durchfahrt']
    normal = {**real['FollowPath'], **raum['FollowPath']}
    durch = ep['Durchfahrt']
    anders = {k for k in set(normal) | set(durch) if normal.get(k) != durch.get(k)}
    assert anders == {'desired_linear_vel', 'lookahead_dist', 'min_lookahead_dist',
                      'max_lookahead_dist', 'rotate_to_heading_min_angle',
                      'regulated_linear_scaling_min_radius'}
    assert durch['plugin'] == normal['plugin']
    assert durch['use_collision_detection'] is True and durch['allow_reversing'] is False
    assert 0.04 <= durch['desired_linear_vel'] < normal['desired_linear_vel']
    assert durch['desired_linear_vel'] >= durch['regulated_linear_scaling_min_speed']
    assert (durch['lookahead_dist'] == durch['min_lookahead_dist']
            == durch['max_lookahead_dist'] < normal['lookahead_dist'])
    assert durch['rotate_to_heading_min_angle'] > normal['rotate_to_heading_min_angle']
    # der Knoten wählt genau diesen Namen (und sonst den normalen)
    knoten = (SRC / 'robot_navigation' / 'robot_navigation' / 'tuerweg_planer.py').read_text(
        encoding='utf-8')
    assert "REGLER_DURCHFAHRT = 'Durchfahrt'" in knoten and "REGLER_NORMAL = 'FollowPath'" in knoten
    assert "REGLER_WAHL_THEMA = 'controller_selector'" in knoten


def test_toleranzen_wie_beim_regler():
    """Der Knoten erkennt die beendete Etappe am selben Bereich, in dem der Regler sie
    beendet: xy aus dem Realprofil, Gier aus nav2_einparken.yaml."""
    kern = _modul(KERN)
    real = yaml.safe_load((SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml')
                          .read_text(encoding='utf-8'))
    pruefer = real['controller_server']['ros__parameters']['general_goal_checker']
    assert kern.EINPARKEN_PARAMETER['ziel_toleranz_xy'] == pruefer['xy_goal_tolerance']
    ep = yaml.safe_load(Path(kern.NAV2_EINPARKEN).read_text(encoding='utf-8'))
    assert list(ep) == ['controller_server']
    regler = ep['controller_server']['ros__parameters']
    assert set(regler) == {'general_goal_checker', 'controller_plugins', 'Durchfahrt'}
    assert regler['general_goal_checker'] == {'yaw_goal_tolerance': 0.15}
    assert kern.EINPARKEN_PARAMETER['ziel_toleranz_gier'] == 0.15
    assert pruefer['yaw_goal_tolerance'] > 0.15            # nur mit dem Schalter enger
    # die Raumfahrt selbst setzt keine eigene Gier-Toleranz
    raum = yaml.safe_load((CONFIG / 'nav2_raumfahrt.yaml').read_text(encoding='utf-8'))
    assert 'general_goal_checker' not in raum['controller_server']['ros__parameters']


def test_einstiegspunkt_des_knotens():
    setup = (SRC / 'robot_navigation' / 'setup.py').read_text(encoding='utf-8')
    assert "'tuerweg_planer = '" in setup
    assert "'robot_navigation.tuerweg_planer:main'" in setup


# --- Kern ---------------------------------------------------------------------

@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', ['aus', 'suchen'])
def test_ohne_argument_gleich_false_gleich_heute(karte, tmp_path, monkeypatch, antrieb, stufe):
    _stand_ep(tmp_path, monkeypatch)
    ohne = _kern(karte, antrieb=antrieb, wiederfinden=stufe)
    mit = _kern(karte, antrieb=antrieb, wiederfinden=stufe, einparken='false')
    assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen
    assert 'tuerweg_planer' not in ohne.namen()
    assert ohne.eins('planner_server').umbenennungen == []
    assert _baum(ohne.eins('bt_navigator')).endswith('navigate_to_pose_raumfahrt.xml')


@braucht_pakete
@pytest.mark.parametrize('stufe', STUFEN)
def test_ein_knoten_mehr_planer_umbenannt_baum_mit_etappen(karte, tmp_path, monkeypatch, stufe):
    _stand_ep(tmp_path, monkeypatch)
    ohne = _kern(karte, wiederfinden=stufe)
    mit = _kern(karte, wiederfinden=stufe, einparken='true')
    assert mit.satz() == ohne.satz() | {EP_KNOTEN}
    assert KERN_NAMEN <= mit.namen()
    knoten = mit.eins('tuerweg_planer')
    assert knoten.zeit == 7.0                       # vor Nav2 (10 s)
    assert knoten.zeit < mit.eins('bt_navigator').zeit
    assert PARAMETER in knoten.parameter and knoten.umbenennungen == []
    planer_ohne, planer_mit = ohne.eins('planner_server'), mit.eins('planner_server')
    assert planer_mit.umbenennungen == UMBENENNUNG
    assert planer_mit.parameter == planer_ohne.parameter
    # Baum mit Etappen für bt_navigator und mission_manager
    for name in ('bt_navigator', 'mission_manager'):
        assert _baum(mit.eins(name)).endswith('navigate_to_pose_raumfahrt_einparken.xml')
    # Regler: genau eine Datei mehr, nav2_einparken.yaml
    regler_ohne, regler_mit = ohne.eins('controller_server'), mit.eins('controller_server')
    assert regler_mit.parameter[:-1] == regler_ohne.parameter or (
        [p for p in regler_mit.parameter if not str(p).endswith('nav2_einparken.yaml')]
        == regler_ohne.parameter)
    assert sum(str(p).endswith('nav2_einparken.yaml') for p in regler_mit.parameter) == 1
    assert regler_mit.umbenennungen == regler_ohne.umbenennungen
    # alle anderen Knoten gleich
    geaendert = {'planner_server', 'controller_server', 'bt_navigator', 'mission_manager',
                 'tuerweg_planer'}
    assert ({k.name: k for k in mit.knoten if k.name not in geaendert}
            == {k.name: k for k in ohne.knoten if k.name not in geaendert})
    assert mit.meldungen == ohne.meldungen + [MELDUNG_EP]


@braucht_pakete
def test_mit_freikommen_der_baum_mit_freikommen_und_etappen(karte, tmp_path, monkeypatch):
    _stand_ep(tmp_path, monkeypatch)
    fk = _kern(karte, wiederfinden='suchen', freikommen='true')
    beide = _kern(karte, wiederfinden='suchen', freikommen='true', einparken='true')
    assert beide.satz() == fk.satz() | {EP_KNOTEN}
    for name in ('bt_navigator', 'mission_manager'):
        assert _baum(beide.eins(name)).endswith(
            'navigate_to_pose_raumfahrt_freikommen_einparken.xml')
    assert beide.eins('planner_server').umbenennungen == UMBENENNUNG


@braucht_pakete
@pytest.mark.parametrize('wert', ['ja', 'True', '1', ''])
def test_nur_true_oder_false(karte, tmp_path, monkeypatch, wert):
    _stand_ep(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='einparken:= muss true oder false sein'):
        _kern(karte, lauf, einparken=wert)
    assert lauf.knoten == [] and lauf.meldungen == []


@braucht_pakete
@pytest.mark.parametrize('datei,namen', [
    ('tuerweg_planer.py', ('PLANER_PFAD_GUELTIG', 'RUHE_FRIST_S')),
    ('einparken.py', ('einparken_plan', 'DREH_RADIUS_M')),
])
def test_alter_stand_bricht_ab(karte, tmp_path, monkeypatch, datei, namen):
    alt = (NAVIGATION / datei).read_text(encoding='utf-8')
    for name in namen:
        alt = alt.replace(name, 'X' * len(name))
    _stand_ep(tmp_path, monkeypatch, {datei: alt})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='robot_navigation ist zu alt für einparken:=true'):
        _kern(karte, lauf, einparken='true')
    assert lauf.knoten == [] and lauf.meldungen == []
    # ohne Schalter startet derselbe Stand
    assert 'tuerweg_planer' not in _kern(karte).namen()


@braucht_pakete
def test_modul_fehlt_bricht_ab(karte, tmp_path, monkeypatch):
    _stand_ep(tmp_path, monkeypatch, {'einparken.py': None})
    with pytest.raises(RuntimeError, match='robot_navigation ist nicht importierbar'):
        _kern(karte, einparken='true')


# --- Raumfahrt (äußere Startdatei) --------------------------------------------

def test_raumfahrt_nimmt_einparken_an():
    raumfahrt = _modul(RAUMFAHRT)
    # einparken folgt auf freikommen; danach kamen annaeherung (Paket
    # Annaeherung) und die Schalter aus KONZEPT 10.42 (je eigener Vertragstest)
    assert raumfahrt.ARGUMENTE.count(EP) == 1
    stelle = raumfahrt.ARGUMENTE.index(EP)
    assert raumfahrt.ARGUMENTE[stelle - 1] == 'freikommen'
    assert raumfahrt.ARGUMENTE[stelle + 1:] == ('annaeherung', 'sensorheilung', 'weiterfahren')
    assert len(raumfahrt.ARGUMENTE) == 14
    deklariert = {e.name: e for e in raumfahrt.generate_launch_description().entities
                  if isinstance(e, DeclareLaunchArgument)}
    assert set(deklariert) == set(raumfahrt.ARGUMENTE)
    assert deklariert[EP].default_value[0].text == 'false'
    text = RAUMFAHRT.read_text(encoding='utf-8')
    assert "'einparken': LaunchConfiguration('einparken')," in text
    kopf = text.split('import importlib.util')[0]
    assert '[--einparken]' in kopf
    assert 'einparken prueft der Kern' in kopf


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_raumfahrt_ohne_argument_gleich_false(karte, tmp_path, monkeypatch, antrieb):
    _stand_ep(tmp_path, monkeypatch)
    ohne = _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen')
    mit = _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen', einparken='false')
    assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen
    assert 'tuerweg_planer' not in ohne.namen()


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_raumfahrt_mit_einparken_wie_der_kern(karte, tmp_path, monkeypatch, antrieb):
    _stand_ep(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true')
    kern = _kern(karte, antrieb=antrieb, wiederfinden='suchen', einparken='true')
    assert EP_KNOTEN in lauf.satz()
    for name in ('tuerweg_planer', 'planner_server', 'controller_server', 'bt_navigator',
                 'mission_manager'):
        assert lauf.eins(name) == kern.eins(name), name
    assert MELDUNG_EP in lauf.meldungen


@braucht_pakete
def test_raumfahrt_einparken_ungueltig_startet_nichts(karte, tmp_path, monkeypatch):
    _stand_ep(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='einparken:= muss true oder false sein'):
        _raumfahrt(karte, lauf, einparken='vielleicht')
    assert lauf.knoten == [] and lauf.meldungen == []          # auch der Laser nicht

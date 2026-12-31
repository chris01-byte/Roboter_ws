"""Vertrag des Pakets Freikommen in der Raumfahrt (Startdateien und Overlay).

Paket Freikommen (docs/handkartierung/KONZEPT.md 10.15, Entwurf Freikommen 3.5,
5, 7.2; Entscheidungen des Integrators 4.1 bis 4.10).

Commit F7: ``nav2_freikommen.yaml`` (dritte Parameterdatei nur des
velocity_smoother, nur mit freikommen:=true) hat genau einen Schluessel:
``min_velocity`` x von 0,0 auf -0,05 m/s (bestaetigte Grenze), y und
Drehung wie im Realprofil.
"""
import copy
import re
from pathlib import Path
import sys

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC = PACKAGE_ROOT.parent
CONFIG = PACKAGE_ROOT / 'config'
REAL = SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
UEBERLAGE = CONFIG / 'nav2_raumfahrt.yaml'
FREIKOMMEN_OVERLAY = CONFIG / 'nav2_freikommen.yaml'


def _yaml(datei):
    return yaml.safe_load(Path(datei).read_text(encoding='utf-8'))


def _mischen(basis, oben):
    for schluessel, wert in oben.items():
        if isinstance(wert, dict) and isinstance(basis.get(schluessel), dict):
            _mischen(basis[schluessel], wert)
        else:
            basis[schluessel] = wert
    return basis


def _tor():
    pfad = SRC / 'robot_navigation'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    from robot_navigation import cmd_vel_mission_gate
    return cmd_vel_mission_gate


# --- F7: Overlay des Glaetters -----------------------------------------------
def test_overlay_genau_ein_schluessel():
    overlay = _yaml(FREIKOMMEN_OVERLAY)
    assert list(overlay) == ['velocity_smoother']
    assert list(overlay['velocity_smoother']) == ['ros__parameters']
    assert list(overlay['velocity_smoother']['ros__parameters']) == ['min_velocity']


def test_overlay_nur_rueckwaerts_bis_zur_bestaetigten_grenze():
    wert = _yaml(FREIKOMMEN_OVERLAY)['velocity_smoother']['ros__parameters']['min_velocity']
    assert wert == [-0.05, 0.0, -0.25]
    assert all(type(v) is float for v in wert)
    real = _yaml(REAL)['velocity_smoother']['ros__parameters']
    # y und Drehung wie im Realprofil, nur x rueckwaerts
    assert wert[1:] == real['min_velocity'][1:]
    assert real['min_velocity'][0] == 0.0
    # bestaetigte Grenze 0,05 m/s; das Fahrtor laesst hoechstens 0,036 durch
    assert -wert[0] == 0.05
    assert _tor().FREIKOMMEN_MAX_RUECK_MPS <= -wert[0]


def test_overlay_aendert_auf_der_ueberlage_nur_diesen_wert():
    ohne = _mischen(_yaml(REAL), _yaml(UEBERLAGE))
    mit = _mischen(copy.deepcopy(ohne), _yaml(FREIKOMMEN_OVERLAY))
    glaetter_ohne = ohne['velocity_smoother']['ros__parameters']
    glaetter_mit = mit['velocity_smoother']['ros__parameters']
    assert glaetter_ohne['min_velocity'] == [0.0, 0.0, -0.25]
    assert glaetter_mit['min_velocity'] == [-0.05, 0.0, -0.25]
    glaetter_mit = dict(glaetter_mit, min_velocity=glaetter_ohne['min_velocity'])
    assert glaetter_mit == glaetter_ohne
    for schluessel in mit:
        if schluessel != 'velocity_smoother':
            assert mit[schluessel] == ohne[schluessel], schluessel
    # Tempo vorwaerts, Rampen und Fristen unveraendert
    for name in ('max_velocity', 'max_accel', 'max_decel', 'velocity_timeout'):
        assert glaetter_mit[name] == glaetter_ohne[name], name


# =============================================================================
# F8: Kern – Argument freikommen, Startpruefung, Knoten, Baum, mission_manager
# =============================================================================
import shutil  # noqa: E402

import pytest  # noqa: E402

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from launch.actions import DeclareLaunchArgument  # noqa: E402

from test_raumfahrt_launch_contract import (  # noqa: E402
    KERN, KERN_NAMEN, Lauf, RAUMFAHRT, _auswerten, _modul, _share, braucht_pakete)

NAVIGATION = SRC / 'robot_navigation' / 'robot_navigation'
MISSIONSDIENST = SRC / 'mission_manager' / 'mission_manager'
FK = 'freikommen'
FK_KNOTEN = ('freikommen', 'robot_navigation', 'freikommen')
STUFEN_MIT = ('pruefen', 'suchen', 'umsehen')        # dazu selbst (nur mit heck_bestaetigt)
STUFEN_OHNE = ('aus', 'beobachten')
MELDUNG_FK = ('Freikommen: an einer Engstelle setzt Amadeus selbst kurz zurück (gerade, '
              'höchstens 0,40 m, nur auf der eben gefahrenen Spur, nur mit bestätigter Lage). '
              'Nach hinten sieht er nichts: hinter ihm nichts abstellen, solange er an einer '
              'Engstelle steht.')
PROBE_BELEGT = "RUECKWAERTS_PROBE = 'docs/handkartierung/archiv/probe_gespielt'\n"
PROBE_FEHLT = 'RUECKWAERTS_PROBE = None\n'
TOR = 'cmd_vel_mission_gate'
GLAETTER = 'velocity_smoother'
NAV2_ANDERE = ('controller_server', 'planner_server', 'behavior_server', 'bt_navigator')


@pytest.fixture(scope='module')
def karte(tmp_path_factory):
    """Gespielte Kartendatei; die Startdateien pruefen nur, dass sie da ist."""
    ordner = tmp_path_factory.mktemp('fassung_freikommen')
    (ordner / 'map.pgm').write_bytes(b'P5\n1 1\n255\n\xfe')
    datei = ordner / 'map.yaml'
    datei.write_text('image: map.pgm\nresolution: 0.03\norigin: [0.0, 0.0, 0.0]\n'
                     'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    return str(datei)


def _stand_fk(tmp_path, monkeypatch, ersetzen=None):
    """robot_navigation und mission_manager dieses Stands vor allen anderen auf sys.path.

    Unabhaengig davon, was installiert ist: Der Start findet die Module wie ein
    frisch gestarteter Knoten (find_spec). ``ersetzen``: {(Paket, Datei): Text
    oder None (Datei fehlt)}.
    """
    for paket, quelle in (('robot_navigation', NAVIGATION),
                          ('mission_manager', MISSIONSDIENST)):
        ordner = tmp_path / f'stand_fk_{paket}'
        shutil.copytree(quelle, ordner / paket,
                        ignore=shutil.ignore_patterns('__pycache__'))
        for name in [paket] + [n for n in list(sys.modules) if n.startswith(paket + '.')]:
            monkeypatch.delitem(sys.modules, name, raising=False)
        monkeypatch.syspath_prepend(str(ordner))
    for (paket, datei), text in (ersetzen or {}).items():
        pfad = tmp_path / f'stand_fk_{paket}' / paket / datei
        if text is None:
            pfad.unlink()
        else:
            pfad.write_text(text, encoding='utf-8')


def _kern(karte, lauf=None, **argumente):
    return _auswerten(KERN, lauf, karte=karte, **argumente)


def _baum_fk():
    return _share('mission_manager', 'behavior_trees',
                  'navigate_to_pose_raumfahrt_freikommen.xml')


def test_freikommen_konstanten_des_kerns():
    kern = _modul(KERN)
    assert kern.FREIKOMMEN == FK
    assert kern.FREIKOMMEN_VORGABE == 'false'
    assert kern.FREIKOMMEN_KNOTEN == 'freikommen'
    assert kern.FREIKOMMEN_STUFEN == STUFEN_MIT + ('selbst',)
    assert set(kern.FREIKOMMEN_STUFEN) <= set(kern.WIEDERFINDEN_GEBAUT)
    assert kern.FREIKOMMEN_MISSION == {'report_freikommen': True, 'freikommen_abbruch': True}
    assert all(type(w) is bool for w in kern.FREIKOMMEN_MISSION.values())
    assert kern.FREIKOMMEN_MELDUNG == MELDUNG_FK
    assert kern.NAV2_FREIKOMMEN == str(FREIKOMMEN_OVERLAY)
    assert kern.FREIKOMMEN_BAUM == 'navigate_to_pose_raumfahrt_freikommen.xml'
    deklariert = {e.name: e for e in kern.generate_launch_description().entities
                  if isinstance(e, DeclareLaunchArgument)}
    assert FK in deklariert
    assert deklariert[FK].default_value[0].text == 'false'
    # woertliche Gruende (grep im Auftrag)
    text = KERN.read_text(encoding='utf-8')
    assert ("'freikommen:=true nur mit wiederfinden:=pruefen, suchen, umsehen oder selbst "
            in text)
    assert "'freikommen:=true mit antrieb:=true erst nach der Antriebsprobe rückwärts '" in text


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', ['aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'])
def test_ohne_argument_gleich_false_gleich_heute(karte, tmp_path, monkeypatch, antrieb, stufe):
    """Ohne Argument und mit false: derselbe Lauf (Knoten, Parameter, Zeiten, Meldungen)."""
    _stand_fk(tmp_path, monkeypatch)
    ohne = _kern(karte, antrieb=antrieb, wiederfinden=stufe)
    mit = _kern(karte, antrieb=antrieb, wiederfinden=stufe, freikommen='false')
    assert mit.knoten == ohne.knoten
    assert mit.meldungen == ohne.meldungen
    assert 'freikommen' not in ohne.namen()
    assert MELDUNG_FK not in ohne.meldungen
    baum = _share('mission_manager', 'behavior_trees', 'navigate_to_pose_raumfahrt.xml')
    assert ohne.eins('mission_manager').werte['go_to_room_behavior_tree'] == baum
    assert {'report_freikommen', 'freikommen_abbruch'}.isdisjoint(
        ohne.eins('mission_manager').werte)


@braucht_pakete
@pytest.mark.parametrize('stufe', STUFEN_OHNE)
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_freikommen_nur_mit_laufender_lagepruefung(karte, tmp_path, monkeypatch, stufe,
                                                     antrieb):
    _stand_fk(tmp_path, monkeypatch, {('robot_navigation', 'freikommen_spur.py'): (
        (NAVIGATION / 'freikommen_spur.py').read_text(encoding='utf-8') + PROBE_BELEGT)})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=re.escape(
            'freikommen:=true nur mit wiederfinden:=pruefen, suchen, umsehen oder selbst')):
        _kern(karte, lauf, antrieb=antrieb, wiederfinden=stufe, freikommen='true')
    assert lauf.knoten == [] and lauf.meldungen == []


@braucht_pakete
@pytest.mark.parametrize('stufe', STUFEN_MIT)
def test_mit_antrieb_ohne_antriebsprobe_abbruch(karte, tmp_path, monkeypatch, stufe):
    _stand_fk(tmp_path, monkeypatch, {('robot_navigation', 'freikommen_spur.py'): (
        (NAVIGATION / 'freikommen_spur.py').read_text(encoding='utf-8') + PROBE_FEHLT)})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=re.escape(
            'freikommen:=true mit antrieb:=true erst nach der Antriebsprobe rückwärts')):
        _kern(karte, lauf, antrieb='true', wiederfinden=stufe, freikommen='true')
    assert lauf.knoten == [] and lauf.meldungen == []


@braucht_pakete
def test_dieser_stand_startet_mit_antrieb(karte, tmp_path, monkeypatch):
    """Die Probe ist gefahren (K-6r, K-6s): RUECKWAERTS_PROBE nennt das Archiv."""
    _stand_fk(tmp_path, monkeypatch)
    assert FK_KNOTEN in _kern(karte, antrieb='true', wiederfinden='selbst',
                              wiederfinden_heck_bestaetigt='true', freikommen='true').satz()


@braucht_pakete
def test_mit_belegter_antriebsprobe_startet_auch_mit_antrieb(karte, tmp_path, monkeypatch):
    _stand_fk(tmp_path, monkeypatch, {('robot_navigation', 'freikommen_spur.py'): (
        (NAVIGATION / 'freikommen_spur.py').read_text(encoding='utf-8') + PROBE_BELEGT)})
    lauf = _kern(karte, antrieb='true', wiederfinden='suchen', freikommen='true')
    assert FK_KNOTEN in lauf.satz()
    # leerer Text gilt nicht als belegt
    _stand_fk(tmp_path / 'leer', monkeypatch, {('robot_navigation', 'freikommen_spur.py'): (
        (NAVIGATION / 'freikommen_spur.py').read_text(encoding='utf-8')
        + "RUECKWAERTS_PROBE = '  '\n")})
    with pytest.raises(RuntimeError, match='Antriebsprobe'):
        _kern(karte, antrieb='true', wiederfinden='suchen', freikommen='true')


@braucht_pakete
@pytest.mark.parametrize('wert', ['ja', 'True', '1', ''])
def test_freikommen_nur_true_oder_false(karte, tmp_path, monkeypatch, wert):
    _stand_fk(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='freikommen:= muss true oder false sein'):
        _kern(karte, lauf, wiederfinden='suchen', freikommen=wert)
    assert lauf.knoten == [] and lauf.meldungen == []


def _ohne_fk(lauf):
    return [k for k in lauf.knoten if k.name != 'freikommen']


@braucht_pakete
@pytest.mark.parametrize('stufe', STUFEN_MIT)
def test_genau_ein_knoten_mehr_und_der_baum(karte, tmp_path, monkeypatch, stufe):
    _stand_fk(tmp_path, monkeypatch)
    ohne = _kern(karte, wiederfinden=stufe)
    mit = _kern(karte, wiederfinden=stufe, freikommen='true')
    assert mit.satz() == ohne.satz() | {FK_KNOTEN}
    assert KERN_NAMEN <= mit.namen()
    knoten = mit.eins('freikommen')
    assert knoten.zeit == 7.0                       # vor Nav2 (10 s)
    assert knoten.parameter == [] and knoten.umbenennungen == []
    assert knoten.zeit < mit.eins('bt_navigator').zeit
    baum = _baum_fk()
    assert Path(baum).is_file()
    # bt_navigator und mission_manager mit dem Baum mit Freikommen
    navigator_ohne, navigator_mit = ohne.eins('bt_navigator'), mit.eins('bt_navigator')
    assert navigator_mit.parameter[:-1] == navigator_ohne.parameter[:-1]
    assert navigator_mit.parameter[-1] == {'default_nav_to_pose_bt_xml': baum}
    auftrag_ohne, auftrag_mit = ohne.eins('mission_manager'), mit.eins('mission_manager')
    assert auftrag_mit.werte == dict(auftrag_ohne.werte, go_to_room_behavior_tree=baum,
                                     report_freikommen=True, freikommen_abbruch=True)
    assert type(auftrag_mit.werte['report_freikommen']) is bool
    assert type(auftrag_mit.werte['freikommen_abbruch']) is bool
    assert auftrag_mit.werte['report_localization_state'] is True
    # alle anderen Knoten gleich (Fahrtor eigener Test, F9; Glaetter eigener
    # Test, F10)
    andere_ohne = {k.name: k for k in ohne.knoten
                   if k.name not in ('bt_navigator', 'mission_manager', TOR, GLAETTER)}
    andere_mit = {k.name: k for k in _ohne_fk(mit)
                  if k.name not in ('bt_navigator', 'mission_manager', TOR, GLAETTER)}
    assert andere_mit == andere_ohne
    assert mit.meldungen == ohne.meldungen + [MELDUNG_FK]


@braucht_pakete
@pytest.mark.parametrize('paket,datei,namen', [
    ('robot_navigation', 'freikommen.py', ('FreikommenAblauf', 'COMMAND_TOPIC')),
    ('robot_navigation', 'freikommen_befund.py', ('haltebereich_vorschau_m',)),
    ('robot_navigation', 'freikommen_spur.py', ('RUECKWAERTS_PROBE', 'auf_kette')),
    ('robot_navigation', 'cmd_vel_mission_gate.py', ('allow_freikommen', 'stetigkeit_gueltig')),
    ('mission_manager', 'mission_manager_node.py', ('report_freikommen', 'freikommen_abbruch')),
    ('mission_manager', 'freikommen_meldung.py', ('ANFRAGE_HOECHSTENS_S',)),
])
def test_alter_stand_bricht_ab(karte, tmp_path, monkeypatch, paket, datei, namen):
    kern = _modul(KERN)
    modul = f'{paket}.{datei[:-3]}'
    assert (paket, modul, namen) in kern.STAND_FREIKOMMEN
    quelle = ((NAVIGATION if paket == 'robot_navigation' else MISSIONSDIENST) / datei).read_text(
        encoding='utf-8')
    alt = quelle
    for name in namen:
        alt = alt.replace(name, 'X' * len(name))
    _stand_fk(tmp_path, monkeypatch, {(paket, datei): alt})
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=f'{paket} ist zu alt für freikommen:=true'):
        _kern(karte, lauf, wiederfinden='suchen', freikommen='true')
    assert lauf.knoten == [] and lauf.meldungen == []
    # ohne Schalter startet derselbe Stand (falls die anderen Pruefungen ihn tragen)
    if datei not in ('cmd_vel_mission_gate.py', 'mission_manager_node.py'):
        assert 'freikommen' not in _kern(karte, wiederfinden='suchen').namen()


@braucht_pakete
def test_modul_fehlt_bricht_ab(karte, tmp_path, monkeypatch):
    _stand_fk(tmp_path, monkeypatch, {('robot_navigation', 'freikommen.py'): None})
    with pytest.raises(RuntimeError, match='robot_navigation ist nicht importierbar'):
        _kern(karte, wiederfinden='suchen', freikommen='true')


# =============================================================================
# F9: Kern – Fahrtor mit allow_freikommen (Schutzbereich)
# =============================================================================
def _probe_belegt(tmp_path, monkeypatch):
    _stand_fk(tmp_path, monkeypatch, {('robot_navigation', 'freikommen_spur.py'): (
        (NAVIGATION / 'freikommen_spur.py').read_text(encoding='utf-8') + PROBE_BELEGT)})


def test_fahrtor_schluessel_des_kerns():
    kern = _modul(KERN)
    assert kern.FREIKOMMEN_TOR == {'allow_freikommen': True}
    assert type(kern.FREIKOMMEN_TOR['allow_freikommen']) is bool


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', STUFEN_MIT)
def test_fahrtor_heutiges_woerterbuch_plus_genau_ein_schluessel(karte, tmp_path, monkeypatch,
                                                                 antrieb, stufe):
    """Tor-Woerterbuch: heutiges plus genau allow_freikommen (echter Wahrheitswert)."""
    _probe_belegt(tmp_path, monkeypatch)
    ohne = _kern(karte, antrieb=antrieb, wiederfinden=stufe).eins(TOR)
    mit = _kern(karte, antrieb=antrieb, wiederfinden=stufe, freikommen='true').eins(TOR)
    assert len(ohne.parameter) == 1 and len(mit.parameter) == 1
    assert 'allow_freikommen' not in ohne.parameter[0]
    assert mit.parameter == [dict(ohne.parameter[0], allow_freikommen=True)]
    assert set(mit.parameter[0]) - set(ohne.parameter[0]) == {'allow_freikommen'}
    for name, wert in mit.parameter[0].items():
        assert type(wert) is bool, name
    assert mit.parameter[0]['allow_freikommen'] is True
    assert (mit.zeit, mit.umbenennungen, mit.paket, mit.programm) == (
        ohne.zeit, ohne.umbenennungen, ohne.paket, ohne.programm)


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', ['aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'])
def test_fahrtor_ohne_schalter_nie_allow_freikommen(karte, tmp_path, monkeypatch, antrieb,
                                                    stufe):
    _stand_fk(tmp_path, monkeypatch)
    for argumente in ({}, {'freikommen': 'false'}):
        tor = _kern(karte, antrieb=antrieb, wiederfinden=stufe, **argumente).eins(TOR)
        assert all('allow_freikommen' not in teil for teil in tor.parameter
                   if isinstance(teil, dict))


@braucht_pakete
def test_fahrtor_nimmt_den_schalter_beim_start_an(karte, tmp_path, monkeypatch):
    """Das Tor prueft allow_freikommen beim Start (freikommen_checked) und startete
    sonst nicht: Das Woerterbuch des Kerns erfuellt jede Bedingung."""
    _stand_fk(tmp_path, monkeypatch)
    werte = _kern(karte, wiederfinden='suchen', freikommen='true').eins(TOR).parameter[0]
    tor = _tor()
    assert tor.freikommen_checked(
        werte['allow_freikommen'], werte['require_localization'],
        werte['allow_explore_mission'], werte['allow_localization_search'],
        werte['allow_stage3_motion_diagnostic'], werte['require_near_field'],
        werte['room_motion_without_near_field']) is True


@braucht_pakete
def test_nur_das_fahrtor_bekommt_den_schalter(karte, tmp_path, monkeypatch):
    _stand_fk(tmp_path, monkeypatch)
    lauf = _kern(karte, wiederfinden='umsehen', freikommen='true')
    for knoten in lauf.knoten:
        if knoten.name != TOR:
            assert 'allow_freikommen' not in knoten.werte, knoten.name


# =============================================================================
# F10: Kern – Glaetter mit dem Overlay nur mit Schalter (Schutzbereich)
# =============================================================================
def _wirksam(dateien):
    """Parameter des Glaetters, wie Nav2 die Dateien der Reihe nach laedt."""
    ergebnis = {}
    for datei in dateien:
        _mischen(ergebnis, _yaml(datei))
    return ergebnis['velocity_smoother']['ros__parameters']


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', STUFEN_MIT)
def test_glaetter_drei_dateien_die_anderen_nav2_knoten_zwei(karte, tmp_path, monkeypatch,
                                                            antrieb, stufe):
    _probe_belegt(tmp_path, monkeypatch)
    ohne = _kern(karte, antrieb=antrieb, wiederfinden=stufe)
    mit = _kern(karte, antrieb=antrieb, wiederfinden=stufe, freikommen='true')
    real = _share('robot_navigation', 'config', 'nav2_params_real.yaml')
    assert ohne.eins(GLAETTER).parameter == [real, str(UEBERLAGE)]
    assert mit.eins(GLAETTER).parameter == [real, str(UEBERLAGE), str(FREIKOMMEN_OVERLAY)]
    assert (mit.eins(GLAETTER).umbenennungen, mit.eins(GLAETTER).zeit) == (
        ohne.eins(GLAETTER).umbenennungen, ohne.eins(GLAETTER).zeit)
    for name in NAV2_ANDERE:
        dateien = [t for t in mit.eins(name).parameter if isinstance(t, str)]
        assert dateien == [real, str(UEBERLAGE)], name
        assert str(FREIKOMMEN_OVERLAY) not in mit.eins(name).parameter, name
    # behavior_server sendet weiter ins Leere; Kollisionsmonitor unveraendert
    assert mit.eins('behavior_server').umbenennungen == ohne.eins('behavior_server').umbenennungen
    assert ('cmd_vel', 'cmd_vel_recovery_blocked') in mit.eins('behavior_server').umbenennungen
    assert mit.eins('collision_monitor') == ohne.eins('collision_monitor')
    assert mit.eins('lifecycle_manager_collision') == ohne.eins('lifecycle_manager_collision')
    for verboten in ('rueckfahr_kontur', 'monitor_kontur', 'explore'):
        assert verboten not in mit.namen()


@braucht_pakete
def test_glaetter_wirksam_rueckwaerts_bis_0_05(karte, tmp_path, monkeypatch):
    _stand_fk(tmp_path, monkeypatch)
    mit = _kern(karte, wiederfinden='suchen', freikommen='true').eins(GLAETTER)
    ohne = _kern(karte, wiederfinden='suchen').eins(GLAETTER)
    wirksam_mit, wirksam_ohne = _wirksam(mit.parameter), _wirksam(ohne.parameter)
    assert wirksam_ohne['min_velocity'] == [0.0, 0.0, -0.25]
    assert wirksam_mit['min_velocity'] == [-0.05, 0.0, -0.25]
    assert dict(wirksam_mit, min_velocity=None) == dict(wirksam_ohne, min_velocity=None)


@braucht_pakete
@pytest.mark.parametrize('stufe', ['aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'])
def test_glaetter_ohne_schalter_wie_heute(karte, tmp_path, monkeypatch, stufe):
    _stand_fk(tmp_path, monkeypatch)
    for argumente in ({}, {'freikommen': 'false'}):
        lauf = _kern(karte, wiederfinden=stufe, **argumente)
        for knoten in lauf.knoten:
            assert str(FREIKOMMEN_OVERLAY) not in knoten.parameter, knoten.name
        assert _wirksam(lauf.eins(GLAETTER).parameter)['min_velocity'][0] == 0.0


@braucht_pakete
def test_glaetter_zusatzparameter_bleibt_zuletzt(karte, tmp_path, monkeypatch):
    _stand_fk(tmp_path, monkeypatch)
    zusatz = tmp_path / 'simulation.yaml'
    zusatz.write_text('{}\n')
    glaetter = _kern(karte, wiederfinden='suchen', freikommen='true',
                     zusatz_parameter=str(zusatz)).eins(GLAETTER)
    assert glaetter.parameter[-2:] == [str(FREIKOMMEN_OVERLAY), str(zusatz)]


# =============================================================================
# F11: raumfahrt.launch.py – ARGUMENTE, Weitergabe an den Kern, Kopfsaetze
# =============================================================================
from test_raumfahrt_launch_contract import _raumfahrt  # noqa: E402


def test_raumfahrt_nimmt_freikommen_an():
    raumfahrt = _modul(RAUMFAHRT)
    # freikommen kam nach den Argumenten des Wiederfindens (seit dem Einparken nicht
    # mehr das letzte)
    assert raumfahrt.ARGUMENTE.index(FK) == raumfahrt.ARGUMENTE.index(
        'wiederfinden_heck_bestaetigt') + 1
    assert raumfahrt.ARGUMENTE.count(FK) == 1
    deklariert = {e.name: e for e in raumfahrt.generate_launch_description().entities
                  if isinstance(e, DeclareLaunchArgument)}
    assert set(deklariert) == set(raumfahrt.ARGUMENTE)
    assert deklariert[FK].default_value[0].text == 'false'
    text = RAUMFAHRT.read_text(encoding='utf-8')
    assert "'freikommen': LaunchConfiguration('freikommen')," in text


def test_kopfsaetze_nennen_die_argumente():
    raumfahrt = _modul(RAUMFAHRT)
    text = RAUMFAHRT.read_text(encoding='utf-8')
    kopf = text.split('import importlib.util')[0]
    fliesstext = ' '.join(w for w in kopf.split() if w != '#')
    satz = fliesstext.split('Nur die eigenen Argumente (ARGUMENTE:', 1)[1].split(
        'ros2 launch setzt', 1)[0]
    for name in raumfahrt.ARGUMENTE:
        assert re.search(rf'\b{name}\b', satz), name
    zahl = {12: 'zwoelf', 13: 'dreizehn', 14: 'vierzehn'}[len(raumfahrt.ARGUMENTE)]
    assert f'{zahl} Argumente' in satz
    assert f'# Genau diese {zahl} Argumente (ARGUMENTE)' in text
    assert '[--freikommen]' in kopf
    for teil in ('freikommen: Schalter des Pakets Freikommen',
                 'Nach hinten sieht er nichts (Mastschatten): hinter ihm nichts abstellen, '
                 'solange er an einer Engstelle steht.',
                 'freikommen prueft der Kern'):
        assert teil in fliesstext, teil


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', ['aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'])
def test_raumfahrt_ohne_argument_gleich_false(karte, tmp_path, monkeypatch, antrieb, stufe):
    if antrieb == 'true' and stufe == 'pruefen':
        pytest.skip('pruefen nur ohne Antrieb (Entscheidung 3.8)')
    _stand_fk(tmp_path, monkeypatch)
    ohne = _raumfahrt(karte, antrieb=antrieb, wiederfinden=stufe)
    mit = _raumfahrt(karte, antrieb=antrieb, wiederfinden=stufe, freikommen='false')
    assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen
    assert 'freikommen' not in ohne.namen()


@braucht_pakete
@pytest.mark.parametrize('stufe', STUFEN_MIT)
def test_raumfahrt_mit_freikommen_wie_der_kern(karte, tmp_path, monkeypatch, stufe):
    _stand_fk(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, wiederfinden=stufe, freikommen='true')
    kern = _kern(karte, wiederfinden=stufe, freikommen='true')
    assert FK_KNOTEN in lauf.satz()
    for name in ('freikommen', TOR, GLAETTER, 'bt_navigator', 'mission_manager'):
        assert lauf.eins(name) == kern.eins(name), name
    assert MELDUNG_FK in lauf.meldungen


@braucht_pakete
@pytest.mark.parametrize('stufe', STUFEN_OHNE)
def test_raumfahrt_freikommen_ohne_lagepruefung_startet_nichts(karte, tmp_path, monkeypatch,
                                                                 stufe):
    _stand_fk(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=re.escape(
            'freikommen:=true nur mit wiederfinden:=pruefen, suchen, umsehen oder selbst')):
        _raumfahrt(karte, lauf, wiederfinden=stufe, freikommen='true')
    assert lauf.knoten == [] and lauf.meldungen == []           # auch der Laser nicht


@braucht_pakete
def test_raumfahrt_freikommen_mit_antrieb_ohne_probe_startet_nichts(karte, tmp_path,
                                                                    monkeypatch):
    _stand_fk(tmp_path, monkeypatch, {('robot_navigation', 'freikommen_spur.py'): (
        (NAVIGATION / 'freikommen_spur.py').read_text(encoding='utf-8') + PROBE_FEHLT)})
    for stufe in ('suchen', 'umsehen'):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match='erst nach der Antriebsprobe rückwärts'):
            _raumfahrt(karte, lauf, antrieb='true', wiederfinden=stufe, freikommen='true')
        assert lauf.knoten == [] and lauf.meldungen == []

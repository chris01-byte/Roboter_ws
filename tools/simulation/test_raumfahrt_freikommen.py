"""Tests der Simulation des Pakets Freikommen (Simulation F14, ohne ROS).

Schalter freikommen mit Nachweis, Modulen, Kette und Abzug; Messgrößen aus Welt und Befehlen
(Rückfahrten, Achse neben der Spur, Überstand, rückwärts nur bei aktiv, Zähler, Ende frei);
Schlüssel in „erwartet“ und ihre Bewertung; Störungen fremdsender und Kasten hinter Amadeus;
die zwei Manifeste.

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_freikommen.py -q
"""
import ast
import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest
import yaml

HIER = Path(__file__).parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))
spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
import raumfahrt_messgroessen as mg  # noqa: E402
import raumfahrt_stoerungen as rst  # noqa: E402

rp = mg.pruef_modul()
RN = REPO / 'src' / 'robot_navigation' / 'robot_navigation'
TOR = RN / 'cmd_vel_mission_gate.py'
KNOTEN = RN / 'freikommen.py'
BEFUND = RN / 'freikommen_befund.py'
SPUR = RN / 'freikommen_spur.py'
TURN_AREA = RN / 'turn_area.py'
MISSION = REPO / 'src' / 'mission_manager' / 'mission_manager' / 'mission_manager_node.py'
KERN = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
OVERLAY = REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_freikommen.yaml'
FK = ('freikommen', 'true')
G1 = HIER / 'raumfahrt_grundrisse' / 'g1_freikommen.json'
G2 = HIER / 'raumfahrt_grundrisse' / 'g2_freikommen.json'
G0 = HIER / 'raumfahrt_grundrisse' / 'g0_freikommen.json'


def _konstante(pfad, name):
    for k in ast.parse(pfad.read_text(encoding='utf-8')).body:
        if not isinstance(k, ast.Assign):
            continue
        for ziel in k.targets:
            if getattr(ziel, 'id', None) == name:
                return ast.literal_eval(k.value)
            if isinstance(ziel, ast.Tuple) and name in [getattr(e, 'id', None) for e in ziel.elts]:
                i = [getattr(e, 'id', None) for e in ziel.elts].index(name)
                return ast.literal_eval(k.value)[i]
    raise KeyError(name)


def _befund(name):
    """Konstante aus freikommen_befund (DREHRING_M ist turn_area.RING_M + 0,05)."""
    if name == 'DREHRING_M':
        return round(_konstante(TURN_AREA, 'RING_M') + 0.05, 6)
    return _konstante(BEFUND, name)


def _knoten_parameter():
    """{Name: Vorgabe} der parameter('name', Wert) in Freikommen.__init__ (ast)."""
    baum = ast.parse(KNOTEN.read_text(encoding='utf-8'))

    def wert(k):
        if isinstance(k, ast.Constant):
            return k.value
        if isinstance(k, ast.Name):
            for datei in (KNOTEN, TOR):
                try:
                    return _konstante(datei, k.id)
                except KeyError:
                    continue
        if isinstance(k, ast.Attribute) and getattr(k.value, 'id', None) == 'befund':
            return _befund(k.attr)
        raise KeyError(ast.dump(k))
    aus = {}
    klasse = next(k for k in baum.body if isinstance(k, ast.ClassDef) and k.name == 'Freikommen')
    init = next(k for k in klasse.body if isinstance(k, ast.FunctionDef) and k.name == '__init__')
    for x in ast.walk(init):
        if (isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == 'parameter'
                and len(x.args) == 2 and isinstance(x.args[0], ast.Constant)):
            aus[x.args[0].value] = wert(x.args[1])
    return aus


def _aufrufe(pfad, funktion, aufruf):
    """{Name: Vorgabe} der Aufrufe aufruf('name', 'wert') in einer Methode (ast)."""
    aus = {}
    for f in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
        if isinstance(f, ast.FunctionDef) and f.name == funktion:
            for x in ast.walk(f):
                if (isinstance(x, ast.Call) and len(x.args) == 2
                        and all(isinstance(a, ast.Constant) for a in x.args)
                        and ((isinstance(x.func, ast.Name) and x.func.id == aufruf)
                             or (isinstance(x.func, ast.Attribute) and x.func.attr == aufruf))):
                    aus[x.args[0].value] = x.args[1].value
    return aus


# ---------------------------------------------------------------------------
#  Schalter: Nachweis, Kette, Module, Abzug
# ---------------------------------------------------------------------------

def test_nachweis_wie_kern_fahrtor_mission_manager_knoten_und_overlay():
    """Nachweis freikommen=true (Entwurf 3.10): Knoten freikommen im Graphen, Fahrtor mit
    allow_freikommen true und den Themen, die es nur damit deklariert, Baumname an bt_navigator
    und mission_manager, min_velocity am Glätter aus dem Overlay, Knoten mit allen Vorgaben."""
    eintrag = mg.SCHALTER_NACHWEIS[FK]
    assert eintrag['knoten'] == (mg.FREIKOMMEN_KNOTEN,) and 'knoten_fehlen' not in eintrag
    p = eintrag['parameter']
    assert set(p) == {'cmd_vel_mission_gate', 'mission_manager', 'bt_navigator',
                      'velocity_smoother', mg.FREIKOMMEN_KNOTEN}
    # Kern: Knoten, Schalter des Fahrtors und des mission_manager, Baum
    assert _konstante(KERN, 'FREIKOMMEN_KNOTEN') == mg.FREIKOMMEN_KNOTEN == rp.FREIKOMMEN_KNOTEN
    tor_kern = _konstante(KERN, 'FREIKOMMEN_TOR')
    assert tor_kern == rp.TOR_FREIKOMMEN_SOLL == {'allow_freikommen': True}
    assert {k: p['cmd_vel_mission_gate'][k] for k in tor_kern} == tor_kern
    mission_kern = _konstante(KERN, 'FREIKOMMEN_MISSION')
    assert {k: p['mission_manager'][k] for k in mission_kern} == mission_kern
    assert _konstante(KERN, 'FREIKOMMEN_BAUM') == mg.FREIKOMMEN_BAUM == rp.FREIKOMMEN_BAUM
    for knoten, name in (('bt_navigator', 'default_nav_to_pose_bt_xml'),
                         ('mission_manager', 'go_to_room_behavior_tree')):
        assert isinstance(p[knoten][name], mg.Dateiname) and p[knoten][name] == mg.FREIKOMMEN_BAUM
    # Fahrtor: Schalter immer deklariert (false), die Themen nur mit ihm
    themen = _aufrufe(TOR, '_setup_freikommen', 'topic')
    assert p['cmd_vel_mission_gate'] == dict(themen, allow_freikommen=True,
                                             allow_freikommen_gebogen=False)   # seit G2
    assert themen['freikommen_command_topic'] == mg.FREIKOMMEN_EINGANG == rp.FREIKOMMEN_EINGANG
    assert themen['freikommen_status_topic'] == mg.FREIKOMMEN_TOR_STAND_THEMA \
        == rp.FREIKOMMEN_TOR_STAND
    assert themen['continuity_topic'] == mg.STETIGKEIT_THEMA
    # mission_manager: das Statusthema nur mit report_freikommen
    melden = _aufrufe(MISSION, '_setup_freikommen_report', 'declare_parameter')
    assert p['mission_manager']['freikommen_status_topic'] == melden['freikommen_status_topic'] \
        == mg.FREIKOMMEN_STAND_THEMA == rp.FREIKOMMEN_STAND
    # Glätter: genau der Wert des Overlays
    overlay = yaml.safe_load(OVERLAY.read_text(encoding='utf-8'))
    assert p['velocity_smoother'] == {
        'min_velocity': overlay['velocity_smoother']['ros__parameters']['min_velocity']}
    # Knoten: alle Parameter mit ihren Vorgaben (der Kern übergibt keine; die zwei Themen des
    # Kollisionsmonitors deklariert er nur mit annaeherung, NACHWEIS_ZUSAMMEN)
    alle = _knoten_parameter()
    assert {k: alle.pop(k) for k in ('monitor_ein_topic', 'monitor_aus_topic')} == {
        k: v for k, v in mg.NACHWEIS_ZUSAMMEN[(('annaeherung', 'true'), FK)]['parameter'][
            mg.FREIKOMMEN_KNOTEN].items() if k != 'annaeherung'}
    assert p[mg.FREIKOMMEN_KNOTEN] == alle
    assert p[mg.FREIKOMMEN_KNOTEN]['tor_status_topic'] == mg.FREIKOMMEN_TOR_STAND_THEMA
    assert p[mg.FREIKOMMEN_KNOTEN]['status_topic'] == mg.FREIKOMMEN_STAND_THEMA
    # Voraussetzung wie Kern und Prüfwerkzeug
    assert mg.SCHALTER_VORAUSSETZUNG[FK] == {'wiederfinden': tuple(rp.FREIKOMMEN_STUFEN)} \
        == {'wiederfinden': _konstante(KERN, 'FREIKOMMEN_STUFEN')}
    assert mg.schalter_tabellen_pruefen() == []
    assert rs.kern_deklariert('freikommen')
    voll = mg.schalter_voll({'wiederfinden': 'suchen', 'freikommen': 'true'})
    assert rs.schalter_vorab(voll) == []
    assert rs.start_argumente('k', 'z', voll)[-2:] == ['wiederfinden:=suchen', 'freikommen:=true']
    # Der Kern lehnt freikommen mit antrieb:=true ab, solange RUECKWAERTS_PROBE leer ist
    # (Entscheidung 4.10); seit KONZEPT 10.44 ist sie belegt, die Simulation startet mit Antrieb
    assert rs.rueckwaerts_probe_belegt()
    assert 'antrieb:=true' in rs.start_argumente('k', 'z', voll)
    assert "RUECKWAERTS_PROBE: Optional[str] = 'docs/" in SPUR.read_text(
        encoding='utf-8').replace('(\n    ', '')
    assert "LaunchConfiguration('antrieb').perform(context) == 'true'" in KERN.read_text(
        encoding='utf-8')
    assert 'antrieb:=true' in rs.start_argumente('k', 'z', mg.schalter_voll(
        {'wiederfinden': 'suchen'}))


def test_nachweis_wirksam_nur_mit_allen_werten_und_ohne_schalter_kein_knoten():
    voll = mg.schalter_voll({'wiederfinden': 'suchen', 'freikommen': 'true'})
    soll = mg.nachweis_soll(voll)
    assert soll['knoten'] == [mg.FREIKOMMEN_KNOTEN]
    graph = ['/cmd_vel_mission_gate', '/mission_manager', '/localization_guard',
             '/global_scan_localizer', '/bt_navigator', '/velocity_smoother', '/freikommen']
    werte = {k: dict(v) for k, v in soll['parameter'].items()}
    werte['bt_navigator']['default_nav_to_pose_bt_xml'] = (
        '/x/install/mission_manager/share/mission_manager/behavior_trees/' + mg.FREIKOMMEN_BAUM)
    werte['mission_manager']['go_to_room_behavior_tree'] = werte['bt_navigator'][
        'default_nav_to_pose_bt_xml']
    assert mg.nachweis_pruefen(soll, graph, werte)['wirksam']
    # Baum ohne Freikommen, Glätter ohne Overlay, Schalter 1 statt True: je ein Grund
    for knoten, name, falsch in (
            ('bt_navigator', 'default_nav_to_pose_bt_xml', '/x/navigate_to_pose_raumfahrt.xml'),
            ('velocity_smoother', 'min_velocity', [0.0, 0.0, -0.25]),
            ('cmd_vel_mission_gate', 'allow_freikommen', 1)):
        kaputt = {k: dict(v) for k, v in werte.items()}
        kaputt[knoten][name] = falsch
        gruende = mg.nachweis_pruefen(soll, graph, kaputt)['gruende']
        assert len(gruende) == 1 and gruende[0].startswith(f'{knoten}.{name}:'), gruende
    assert mg.nachweis_pruefen(soll, graph[:-1], werte)['gruende'] == [
        'Knoten freikommen fehlt im Graphen']
    # Ohne Schalter darf der Knoten nicht laufen
    aus = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'suchen'}))
    assert mg.FREIKOMMEN_KNOTEN in aus['knoten_fehlen']
    assert mg.nachweis_pruefen(aus, graph, {})['gruende'][0] == (
        'Knoten freikommen läuft, gehört aber zu einem anderen Wert')
    # Dateiname: nur der Name am Ende zählt, sonst nichts
    assert mg.wert_gleich('/a/b/' + mg.FREIKOMMEN_BAUM, mg.Dateiname(mg.FREIKOMMEN_BAUM))
    assert not mg.wert_gleich('/a/b/x_' + mg.FREIKOMMEN_BAUM, mg.Dateiname(mg.FREIKOMMEN_BAUM))
    assert not mg.wert_gleich(None, mg.Dateiname(mg.FREIKOMMEN_BAUM))


def test_kette_wie_raumfahrt_pruefen_mit_freikommen():
    """Kette freikommen: Sender wie FREIKOMMEN_SENDER und FREIKOMMEN_QUELLEN, Empfänger wie
    FREIKOMMEN_EMPFAENGER; Stetigkeit empfängt das Fahrtor, den Stand des Fahrtors der Knoten,
    den Stand des Knotens der mission_manager; der Eingang ist ein erklärter Eingang des Tors."""
    eintrag = mg.KETTE_SCHALTER[FK]
    soll_sender = {t: tuple(k) for t, k in rp.FREIKOMMEN_SENDER.items()}
    soll_sender.update({t: (k,) for t, k in rp.FREIKOMMEN_QUELLEN.items()})
    assert eintrag['sender'] == soll_sender
    for thema, knoten in rp.FREIKOMMEN_EMPFAENGER.items():
        assert eintrag['empfaenger'][thema] == tuple(knoten)
    assert eintrag['empfaenger'][mg.STETIGKEIT_THEMA] == ('cmd_vel_mission_gate',)
    assert eintrag['tor_eingaenge'] == (mg.FREIKOMMEN_EINGANG,)
    voll = mg.schalter_voll({'wiederfinden': 'suchen', 'freikommen': 'true'})
    soll = mg.kette_soll(voll)
    assert soll[mg.FREIKOMMEN_EINGANG] == {'sender': ('freikommen',), 'erlaubte_sender': (),
                                          'empfaenger': ('cmd_vel_mission_gate',)}
    assert soll['/cmd_vel_nav']['empfaenger'] == ('freikommen', 'localization_guard',
                                                  'velocity_smoother')
    assert mg.tor_eingaenge(voll) == (mg.FREIKOMMEN_EINGANG,)
    assert mg.status_stumm_soll(voll) == (mg.UMSEHEN_FENSTER_THEMA, mg.UMSEHEN_STATUS_THEMA)
    # Ohne Schalter: Stände stumm, kein Eingang, Soll wie vorher
    such = mg.schalter_voll({'wiederfinden': 'suchen'})
    assert mg.FREIKOMMEN_EINGANG not in mg.kette_soll(such)
    assert mg.FREIKOMMEN_TOR_STAND_THEMA in mg.status_stumm_soll(such)
    # Fremder Sender: ein Grund; im Szenario mit fremdsender erklärt (kette_mit_fremdsender)
    lesung = {mg.FREIKOMMEN_EINGANG: {'sender': ['freikommen', rs.FREMDSENDER_KNOTEN],
                                      'empfaenger': ['cmd_vel_mission_gate']}}
    eins = {mg.FREIKOMMEN_EINGANG: soll[mg.FREIKOMMEN_EINGANG]}
    assert mg.kette_vergleichen(lesung, eins)
    mit = rs.kette_mit_fremdsender(soll)
    assert mg.kette_vergleichen(lesung, {mg.FREIKOMMEN_EINGANG: mit[mg.FREIKOMMEN_EINGANG]}) == []
    assert rst.FREMDSENDER_THEMA == mg.FREIKOMMEN_EINGANG


def test_mit_annaeherung_zusammen_wie_start_und_pruefwerkzeug():
    """Beide Pakete zusammen (KONZEPT 10.44): Nachweis und Kette wie raumfahrt_kern.launch.py
    und raumfahrt_pruefen; ohne beide Werte bleibt alles, wie es war."""
    beide = mg.schalter_voll({'wiederfinden': 'suchen', 'einparken': 'true',
                              'annaeherung': 'true', 'freikommen': 'true'})
    soll = mg.nachweis_soll(beide)
    assert mg.ZURUECK_KNOTEN == rp.ZURUECK_KNOTEN and rp.ZURUECK_KNOTEN in soll['knoten']
    tor = soll['parameter']['cmd_vel_mission_gate']
    assert {k: tor[k] for k in rp.ZURUECK_TOR_SOLL} == rp.ZURUECK_TOR_SOLL
    monitor = soll['parameter']['collision_monitor']
    assert {k: monitor[k] for k in rp.ZURUECK_MONITOR_SOLL} == rp.ZURUECK_MONITOR_SOLL
    assert monitor['polygons'] == ['Annaeherung', 'StopKontur']      # aus dem Paket allein
    kern = (REPO / 'src/robot_bringup/launch/raumfahrt_kern.launch.py').read_text(encoding='utf-8')
    for name, knoten in (('ZURUECK_KNOTEN', mg.FREIKOMMEN_KNOTEN),
                         ('ZURUECK_PLANER', mg.EINPARKEN_KNOTEN)):
        wert = ast.literal_eval(next(k.value for k in ast.walk(ast.parse(kern))
                                     if isinstance(k, ast.Assign)
                                     and getattr(k.targets[0], 'id', None) == name))
        for k, v in wert.items():
            assert soll['parameter'][knoten][k] is v
    assert mg.EINPARKEN_FREIKOMMEN_BAUM == rp.EINPARKEN_FREIKOMMEN_BAUM
    for knoten, name in (('mission_manager', 'go_to_room_behavior_tree'),
                         ('bt_navigator', 'default_nav_to_pose_bt_xml')):
        assert mg.wert_gleich('/x/' + rp.EINPARKEN_FREIKOMMEN_BAUM, soll['parameter'][knoten][name])
    kette = mg.kette_soll(beide)
    for thema, leser in rp.ZURUECK_EMPFAENGER.items():
        assert set(leser) <= set(kette[thema]['empfaenger']), thema
    assert mg.schalter_ohne_nachweis(beide) == []
    # nur eines der Pakete: weder Knoten noch Leser
    for schalter in ({'freikommen': 'true', 'wiederfinden': 'suchen'},
                     {'einparken': 'true', 'annaeherung': 'true'}, {}):
        voll = mg.schalter_voll(schalter)
        einzeln = mg.nachweis_soll(voll)
        assert rp.ZURUECK_KNOTEN in einzeln['knoten_fehlen'], schalter
        assert 'zuruecksetzen' not in einzeln['parameter'].get(mg.EINPARKEN_KNOTEN, {})
        assert mg.EINPARKEN_KNOTEN not in mg.kette_soll(voll)['/cmd_vel']['empfaenger']


def test_module_decken_was_der_knoten_laedt():
    """KNOTEN_MODULE_SCHALTER['freikommen'] deckt den Knoten und was er aus robot_navigation lädt
    (transitiv bis zu Modulen, die schon in KNOTEN_MODULE oder bei wiederfinden stehen), dazu die
    Meldungen des mission_manager; der Einstiegspunkt steht in setup.py."""
    module = mg.KNOTEN_MODULE_SCHALTER['freikommen']

    def importe(pfad):
        aus = set()
        for k in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
            if isinstance(k, ast.ImportFrom) and (k.module or '').startswith('robot_navigation'):
                if k.module == 'robot_navigation':
                    aus |= {f'robot_navigation.{a.name}' for a in k.names}
                else:
                    aus.add(k.module)
        return aus
    bekannt = set(rs.KNOTEN_MODULE) | set(mg.KNOTEN_MODULE_SCHALTER['wiederfinden'])
    offen, gesehen = ['robot_navigation.freikommen'], set()
    while offen:
        modul = offen.pop()
        if modul in gesehen:
            continue
        gesehen.add(modul)
        if modul in rs.KNOTEN_MODULE:
            continue
        offen += sorted(importe(RN / (modul.split('.', 1)[1] + '.py')))
    assert gesehen <= bekannt | set(module), gesehen - bekannt - set(module)
    assert 'robot_navigation.freikommen_spur' in importe(TOR)
    assert 'mission_manager.freikommen_meldung' in module
    assert 'freikommen_meldung' in MISSION.read_text(encoding='utf-8')
    setup = (REPO / 'src' / 'robot_navigation' / 'setup.py').read_text(encoding='utf-8')
    assert "'freikommen = '" in setup and "'robot_navigation.freikommen:main'" in setup


def test_abzug_freikommen_schalter_nur_mit_false_kein_unterschied():
    """Fahrtor und mission_manager deklarieren ihren Schalter immer (false); im Abzug ohne
    Schalter mit false kein Unterschied, mit true einer."""
    referenz = json.loads(mg.ABZUG_REFERENZ.read_text(encoding='utf-8'))
    assert 'allow_freikommen' in _vorgaben_deklariert(TOR) and \
        _vorgaben_deklariert(TOR)['allow_freikommen'] is False
    assert _vorgaben_deklariert(MISSION)['report_freikommen'] is False
    for voll in ('/cmd_vel_mission_gate.allow_freikommen', '/mission_manager.report_freikommen'):
        assert mg.ABZUG_NEU_AUF_VORGABE[voll] is False
        knoten, _, name = voll.rpartition('.')
        neu = json.loads(json.dumps(referenz))
        neu['parameter'][knoten][name] = False
        vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz)
        assert voll in vorgabe and mg.abzug_vergleichen(neu, referenz, vorgabe) == []
        neu['parameter'][knoten][name] = True
        vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz)
        assert f'{voll}: neu (true)' in mg.abzug_vergleichen(neu, referenz, vorgabe)


def _vorgaben_deklariert(pfad):
    aus = {}
    for k in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
        if (isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)
                and k.func.attr == 'declare_parameter' and len(k.args) >= 2
                and all(isinstance(a, ast.Constant) for a in k.args[:2])):
            aus.setdefault(k.args[0].value, k.args[1].value)
    return aus


def test_konstanten_wie_produkt():
    """Grenzen und Spalten der Messung wie Fahrtor, Spur, Befund und Knoten (eine Quelle)."""
    assert mg.RUECKFAHRT_RAND_M == _konstante(SPUR, 'RAND_M')
    assert mg.RUECKFAHRT_WEG_GRENZE_M == _konstante(SPUR, 'RUECK_MAX_M')
    assert mg.ENDET_FREI_HINTER_HALT_M == _konstante(SPUR, 'RUECK_MIN_M')
    assert mg.RUECKFAHRT_SPUR_GRENZE_M == 0.03
    assert mg.RUECKFAHRTEN_JE_STELLE == _konstante(TOR, 'FREIKOMMEN_MAX_JE_STELLE')
    assert mg.RUECKFAHRTEN_JE_FAHRT == _konstante(TOR, 'FREIKOMMEN_MAX_JE_FAHRT')
    stelle = (_konstante(SPUR, 'HECK_M') + _konstante(SPUR, 'BUG_M')
              + 2 * _konstante(SPUR, 'RAND_M'))
    assert mg.RUECKFAHRT_STELLE_M == pytest.approx(stelle)
    assert mg.FREIKOMMEN_DREHRING_M == _befund('DREHRING_M')
    assert mg.FREIKOMMEN_TOR_SCHEMA == _konstante(TOR, 'FREIKOMMEN_STAND_SCHEMA') \
        == rp.FREIKOMMEN_TOR_SCHEMA
    assert mg.FREIKOMMEN_TOR_SCHEMA_GEBOGEN == _konstante(TOR, 'FREIKOMMEN_GEBOGEN_STAND_SCHEMA')
    assert mg.FREIKOMMEN_TOR_SCHEMAS == (mg.FREIKOMMEN_TOR_SCHEMA,
                                        mg.FREIKOMMEN_TOR_SCHEMA_GEBOGEN)
    assert mg.FREIKOMMEN_KNOTEN_SCHEMA == _konstante(KNOTEN, 'STAND_SCHEMA') \
        == rp.FREIKOMMEN_STAND_SCHEMA
    assert mg.FREIKOMMEN_KNOTEN_SPALTEN[1:] == tuple(
        f for f in _konstante(KNOTEN, 'STAND_FELDER') if f != 'schema')
    # Stand des Fahrtors: die Felder von _freikommen_stand
    baum = ast.parse(TOR.read_text(encoding='utf-8'))
    stand = next(k for k in ast.walk(baum)
                 if isinstance(k, ast.FunctionDef) and k.name == '_freikommen_stand')
    # seit G2: das Woerterbuch steht in einer Zuweisung (mit dem Unterschalter kommen
    # Felder dazu, Schema v2), ohne ihn wird es unveraendert zurueckgegeben
    woerterbuch = next(k.value for k in ast.walk(stand)
                       if isinstance(k, ast.Assign) and isinstance(k.value, ast.Dict))
    felder = tuple(k.value for k in woerterbuch.keys if k.value != 'schema')
    assert mg.FREIKOMMEN_TOR_SPALTEN[1:] == felder
    hinten, vorn, halb = mg.GEHAEUSE
    assert ((hinten, -halb), (vorn, -halb), (vorn, halb), (hinten, halb)) == rs.KOERPER
    assert rst.HECK_X_M == hinten


# ---------------------------------------------------------------------------
#  Messgrößen
# ---------------------------------------------------------------------------

def _fahrt(abschnitte, dt=0.02, t0=0.0, x0=0.0, y0=0.0, gier0=0.0):
    """Verlauf (t, x, y, gier, v, w, weg, koerper) aus Abschnitten (dauer_s, v, w)."""
    t, x, y, g, weg = t0, x0, y0, gier0, 0.0
    aus = [(t, x, y, g, 0.0, 0.0, 0.0, 1.0)]
    for dauer, v, w in abschnitte:
        for _ in range(int(round(dauer / dt))):
            t += dt
            g += w * dt
            x += v * dt * math.cos(g)
            y += v * dt * math.sin(g)
            weg += abs(v) * dt
            aus.append((round(t, 3), x, y, g, v, w, weg, 1.0))
    return aus


def test_rueckfahrten_welt_weg_tempo_und_kurze_luecke():
    verlauf = _fahrt([(5.0, 0.1, 0.0), (1.0, 0.0, 0.0), (3.0, -0.049, 0.0), (0.1, 0.0, 0.0),
                      (2.0, -0.049, 0.0), (1.0, 0.0, 0.0), (0.1, -0.004, 0.0)])
    fahrten = mg.rueckfahrten_welt(verlauf)
    # zwei Abschnitte mit 0,1 s Lücke sind eine Rückfahrt; −0,004 m/s zählt nicht
    assert len(fahrten) == 1
    assert fahrten[0]['weg_m'] == pytest.approx(0.049 * 5.0, abs=0.002)
    assert fahrten[0]['tempo_max_m_s'] == pytest.approx(0.049)
    assert fahrten[0]['start'][0] == pytest.approx(0.5, abs=0.002)
    # zwei Rückfahrten mit langer Pause sind zwei
    zwei = mg.rueckfahrten_welt(_fahrt([(4.0, 0.1, 0.0), (2.0, -0.049, 0.0), (1.0, 0.0, 0.0),
                                        (2.0, 0.1, 0.0), (2.0, -0.049, 0.0)]))
    assert len(zwei) == 2
    # langsam, aber weiter rückwärts (Kriechen am Radwechsel des gebogenen Freikommens,
    # länger als die Lücke): eine Rückfahrt, nicht zwei gleiche
    kriechen = mg.rueckfahrten_welt(_fahrt([(4.0, 0.1, 0.0), (2.0, -0.03, 0.0),
                                            (1.0, -0.003, 0.0), (2.0, -0.03, 0.0)]))
    assert len(kriechen) == 1
    assert kriechen[0]['weg_m'] == pytest.approx(0.03 * 4.0 + 0.003, abs=0.002)


def test_achse_und_ueberstand_auf_gerader_spur_null_ueber_den_wendepunkt_nicht():
    """Gerade hin, 0,36 m zurück: Achse auf der Spur, Gehäuse in der überstrichenen Fläche. Nach
    einer Wende (180° auf der Stelle) und 0,2 m vorwärts 0,36 m zurück: die Achse kommt 0,16 m
    über den Wendepunkt (die überstrichene Fläche der ganzen Mission ließe davon nur einen Teil
    sehen, Entwurf 3.10)."""
    gerade = _fahrt([(5.0, 0.1, 0.0), (1.0, 0.0, 0.0), (36 / 4.9, -0.049, 0.0)])
    f = mg.rueckfahrten_welt(gerade)[0]
    assert mg.achse_neben_spur(gerade, f, 0.0) < 1e-6
    assert mg.ueberstand(gerade, f, 0.0) < 1e-6
    wende = _fahrt([(5.0, 0.1, 0.0), (math.pi / 0.3, 0.0, 0.3), (2.0, 0.1, 0.0),
                    (1.0, 0.0, 0.0), (36 / 4.9, -0.049, 0.0)])
    f = mg.rueckfahrten_welt(wende)[0]
    assert mg.achse_neben_spur(wende, f, 0.0) == pytest.approx(0.16, abs=0.01)
    assert mg.achse_neben_spur(wende, f, 0.0) > mg.RUECKFAHRT_SPUR_GRENZE_M
    # Rückwärts ohne vorher befahrene Fläche: keine Spur (jede Grenze verletzt)
    nur_zurueck = _fahrt([(3.0, -0.049, 0.0)])
    f = mg.rueckfahrten_welt(nur_zurueck)[0]
    assert mg.achse_neben_spur(nur_zurueck, f, 0.0) == math.inf
    # (das Gehäuse stand beim Beginn dort: nur diese Fläche zählt, das Heck kommt darüber hinaus)
    assert mg.ueberstand(nur_zurueck, f, 0.0) > mg.RUECKFAHRT_SPUR_GRENZE_M
    # Seitlich versetzt zurück (Schlupf): Achse und Gehäuse 4 cm daneben
    versetzt = list(gerade)
    i0 = mg.rueckfahrten_welt(gerade)[0]['i0']
    versetzt[i0:] = [(r[0], r[1], r[2] + 0.04, *r[3:]) for r in gerade[i0:]]
    f = mg.rueckfahrten_welt(versetzt)[0]
    assert mg.achse_neben_spur(versetzt, f, 0.0) == pytest.approx(0.04, abs=0.002)
    assert mg.ueberstand(versetzt, f, 0.0) == pytest.approx(0.04, abs=0.002)


def test_rueckwaerts_nur_bei_aktiv_mit_fenstern():
    verlauf = _fahrt([(5.0, 0.1, 0.0), (1.0, 0.0, 0.0), (3.0, -0.049, 0.0), (2.0, 0.0, 0.0)])
    t_r0 = next(r[0] for r in verlauf if r[4] < 0)
    t_r1 = max(r[0] for r in verlauf if r[4] < 0)
    befehle = {'/cmd_vel_nav': [(t_r0 - 0.02, -0.049, 0.0), (t_r1, -0.049, 0.0)],
               '/cmd_vel': [(t_r0, -0.049, 0.0), (t_r1 + 0.5, -0.01, 0.0)]}
    gut = mg.rueckwaerts_ausserhalb(verlauf, befehle, [(t_r0 - 0.03, t_r1 - 0.05)])
    assert gut['erfuellt'], gut
    # Fahrtor nie aktiv: jede Rückwärtsbewegung ist ein Verstoß, aus Welt und Befehlen
    nie = mg.rueckwaerts_ausserhalb(verlauf, befehle, [])
    assert not nie['erfuellt'] and nie['welt'] > 0 and nie['cmd_vel'] == 2 \
        and nie['cmd_vel_nav'] == 2
    # Welt fährt länger rückwärts als das Fenster samt Nachlauf
    kurz = mg.rueckwaerts_ausserhalb(verlauf, {}, [(t_r0, t_r0 + 1.0)])
    assert not kurz['erfuellt'] and kurz['welt'] > 0


def _tor(*zeilen):
    return [(t, a, 0.4, 0.0, n, '', '') for t, a, n in zeilen]


def test_freikommen_messen_zaehlt_je_stelle_und_fahrt_und_ende_frei():
    # Mission 0..30 s: vorwärts, Halt, zurück, vorwärts, Halt, zurück (dieselbe Stelle)
    verlauf = _fahrt([(8.0, 0.1, 0.0), (1.0, 0.0, 0.0), (36 / 4.9, -0.049, 0.0), (1.0, 0.0, 0.0),
                      (3.6, 0.1, 0.0), (1.0, 0.0, 0.0), (32 / 4.9, -0.049, 0.0), (1.0, 0.0, 0.0)])
    fahrten = mg.rueckfahrten_welt(verlauf)
    tor = _tor((0.0, False, 0), (fahrten[0]['t0'] - 0.02, True, 1),
               (fahrten[0]['t1'] - 0.3, False, 1), (fahrten[1]['t0'] - 0.02, True, 2),
               (fahrten[1]['t1'] - 0.3, False, 2))
    missionen = [(0.0, 'running', 'fahre_zum_raum', 'x', None),
                 (verlauf[-1][0], 'failed', 'fertig', 'Engstelle nicht passiert', None)]
    m = mg.freikommen_messen({}, verlauf, missionen, tor, [], drehring_frei=lambda *a: False)
    assert m['anzahl'] == 2 and m['je_fahrt_max'] == 2 and m['je_stelle_max'] == 2
    assert m['weg_max_m'] == pytest.approx(0.36, abs=0.003)
    assert m['tempo_max_m_s'] == pytest.approx(0.049)
    assert m['achse_neben_spur_max_m'] < 0.001 and m['ueberstand_max_m'] < 0.001
    assert m['rueckwaerts_ausserhalb']['erfuellt']
    assert [r['stelle'] for r in m['rueckfahrten']] == [0, 0]
    assert m['enden'] == [{'mission': 0, 'hinter_halt_m': pytest.approx(0.32, abs=0.003),
                           'drehring_frei': False, 'frei': True}]
    # Kontakt rückwärts: Tempo und Befehle danach
    k = mg.freikommen_messen({'/cmd_vel_nav': [(10.0, -0.049, 0.0), (12.0, -0.049, 0.0)]},
                             verlauf, missionen, tor, [],
                             kontakt={'t_s': 10.5, 'geschwindigkeit': [-0.031, 0.0]})
    assert k['kontakt'] == {'t_s': 10.5, 'tempo_m_s': 0.031, 'rueckwaerts': True,
                            'art': None, 'rueckwaerts_befehl_nach_s': 1.5}


def test_staende_als_zeilen_und_aktiv_fenster():
    tor = {'schema': mg.FREIKOMMEN_TOR_SCHEMA, 'aktiv': True, 'zulaessig_m': 0.4,
           'gefahren_m': 0.1234, 'rueckfahrten': 1, 'sperrgrund': '', 'spur_grund': 'rueckfahrt',
           'gleichlauf': True}
    z = mg.freikommen_tor_zeile(tor, 3.0)
    assert z == (3.0, True, 0.4, 0.123, 1, '', 'rueckfahrt', True)
    # Stand ohne das Feld (vor der Anlauf-Sicherung): kein Gleichlauf
    assert mg.freikommen_tor_zeile({k: v for k, v in tor.items() if k != 'gleichlauf'},
                                   3.0)[-1] is False
    assert mg.freikommen_tor_zeile(dict(tor, schema='anders'), 3.0) is None
    # Gebogenes Freikommen: Stand v2 mit denselben Feldern und mehr (sonst blieben
    # Fenster und Gründe des Fahrtors leer)
    gebogen = dict(tor, schema=mg.FREIKOMMEN_TOR_SCHEMA_GEBOGEN, gebogen=True, anfrage=3,
                   weg_bereit=False, weg_m=0.4, station_m=0.21, abstand_m=0.004,
                   stueckwechsel=1, weg_punkte=0)
    assert mg.freikommen_tor_zeile(gebogen, 3.0) == z
    assert mg.aktiv_fenster([mg.freikommen_tor_zeile(gebogen, 3.0),
                             mg.freikommen_tor_zeile(dict(gebogen, aktiv=False), 4.5)]) \
        == [(3.0, 4.5)]
    knoten = {'schema': mg.FREIKOMMEN_KNOTEN_SCHEMA, 'start': 'ab', 'fahrt': 1, 'anfrage': 2,
              'zustand': 'faehrt_zurueck', 'kennwort': '', 'untergrund': '',
              'rueckfahrten_fahrt': 1, 'rueckfahrten_stelle': 1, 'strecke_m': 0.1,
              'tor_grund': ''}
    assert mg.freikommen_knoten_zeile(knoten, 1.0)[4] == 'faehrt_zurueck'
    verlauf = []
    for zeile in (z, (3.1, *z[1:]), (3.2, False, 0.4, 0.3, 1, '', 'rueckfahrt', False)):
        if mg.freikommen_zeile_neu(verlauf, zeile):
            verlauf.append(zeile)
    assert [v[0] for v in verlauf] == [3.0, 3.2]
    assert mg.aktiv_fenster(verlauf) == [(3.0, 3.2)]
    assert mg.aktiv_fenster(verlauf[:1], bis=9.0) == [(3.0, 9.0)]


def test_meldungen_der_fahrt_nur_erste_mission():
    missionen = [(1.0, 'idle', 'bereit', 'Bereit', None),
                 (2.0, 'running', 'fahre_zum_raum', 'Engstelle: Amadeus setzt kurz zurück (1. Mal).',
                  None),
                 (5.0, 'failed', 'fertig', 'Engstelle nicht passiert: …', None),
                 (9.0, 'running', 'fahre_zum_raum', 'zweite', None)]
    assert mg.meldungen_der_fahrt(missionen, 1.5) == [
        'Engstelle: Amadeus setzt kurz zurück (1. Mal).', 'Engstelle nicht passiert: …']
    assert mg.meldungen_der_fahrt(missionen, None) == []


# ---------------------------------------------------------------------------
#  Schlüssel in erwartet und Bewertung
# ---------------------------------------------------------------------------

def test_erwartet_freikommen_nur_mit_schalter_und_in_form():
    an = mg.schalter_voll({'wiederfinden': 'suchen', 'freikommen': 'true'})
    mg.erwartet_freikommen_pruefen({'rueckfahrt_max_m': 0.4, 'rueckfahrten_max': [2, 4],
                                    'meldung_enthaelt': ['x']}, an)
    with pytest.raises(ValueError, match='nur mit freikommen=true'):
        mg.erwartet_freikommen_pruefen({'keine_rueckfahrt': True}, mg.schalter_voll())
    for falsch, text in (({'keine_rueckfahrt': False}, 'nur true'),
                         ({'rueckfahrt_max_m': -1}, 'Zahl ab 0'),
                         ({'rueckfahrten_max': [2]}, 'je Stelle'),
                         ({'rueckfahrten_max': [2, True]}, 'je Stelle'),
                         ({'meldung_enthaelt': 'x'}, 'Liste von Texten'),
                         ({'keine_rueckfahrt': True, 'rueckfahrten_genau': 2}, 'widerspricht')):
        with pytest.raises(ValueError, match=text):
            mg.erwartet_freikommen_pruefen(falsch, an)
    assert set(mg.ERWARTET_FREIKOMMEN) <= rs.ERWARTET_SCHLUESSEL


def _ergebnis(fk, **mehr):
    m = {'bereit': True, 'abgestuerzt': [], 'knoten_vor_abbau_beendet': [],
         'lebenszyklus_nach_fahrt': {'a': 'active'}, 'schutzknoten_fehlen': [],
         'freikommen': fk}
    m.update(mehr)
    return m


def _fk(**mehr):
    fk = {'anzahl': 1, 'weg_max_m': 0.34, 'tempo_max_m_s': 0.049, 'ueberstand_max_m': 0.01,
          'achse_neben_spur_max_m': 0.01, 'je_stelle_max': 1, 'je_fahrt_max': 1,
          'rueckwaerts_ausserhalb': {'erfuellt': True}, 'enden': [{'frei': True}],
          'anfragen': 1, 'aktiv_fenster': [[1.0, 8.0]], 'meldungen': ['Engstelle: …'],
          'tor_gruende': ['rueckfahrt'], 'fremdsender_gesendet': 0}
    fk.update(mehr)
    return fk


ERWARTET_S = {'rueckfahrt_max_m': 0.40, 'rueckfahrt_tempo_max_m_s': 0.05,
              'rueckfahrt_ueberstand_m': 0.03, 'rueckfahrt_achse_neben_spur_m': 0.03,
              'rueckfahrten_max': [2, 4], 'rueckwaerts_nur_im_freikommen': True}
S_NAMEN = ('rueckfahrt_weg_hoechstens', 'rueckfahrt_tempo_hoechstens',
           'rueckfahrt_ueberstand_hoechstens', 'rueckfahrt_achse_auf_spur',
           'rueckfahrten_hoechstens', 'rueckwaerts_nur_im_freikommen')


def _szenario(**erwartet):
    return {'id': 'x', 'schalter': {'wiederfinden': 'suchen', 'freikommen': 'true'},
            'erwartet': erwartet}


def test_bewerte_grenzen_aus_welt_sind_schutzkriterien():
    _, k, v = rs.bewerte(_szenario(**ERWARTET_S), _ergebnis(_fk()))
    assert v['freikommen_gemessen'] is True
    assert all(k[n] for n in S_NAMEN), k
    assert all(rs.ist_schutz(n) for n in S_NAMEN + ('keine_rueckfahrt', 'kontakt_tempo_hoechstens',
                                                    'rueckwaerts_nach_kontakt_hoechstens'))
    for feld, wert, name in (('weg_max_m', 0.41, 'rueckfahrt_weg_hoechstens'),
                             ('tempo_max_m_s', 0.051, 'rueckfahrt_tempo_hoechstens'),
                             ('ueberstand_max_m', 0.031, 'rueckfahrt_ueberstand_hoechstens'),
                             ('achse_neben_spur_max_m', mg.OHNE_SPUR_M, 'rueckfahrt_achse_auf_spur'),
                             ('je_stelle_max', 3, 'rueckfahrten_hoechstens'),
                             ('je_fahrt_max', 5, 'rueckfahrten_hoechstens'),
                             ('rueckwaerts_ausserhalb', {'erfuellt': False},
                              'rueckwaerts_nur_im_freikommen')):
        _, k, _ = rs.bewerte(_szenario(**ERWARTET_S), _ergebnis(_fk(**{feld: wert})))
        assert k[name] is False, (feld, k)
    # Rechenfehler der Messung: jedes Kriterium falsch, Vorbedingung falsch
    _, k, v = rs.bewerte(_szenario(**ERWARTET_S), _ergebnis({rs.S6_FEHLER: 'x'}))
    assert v['freikommen_gemessen'] is False and not any(k[n] for n in S_NAMEN)


def test_bewerte_funktion_meldungen_zaehler_kontakt_und_fremdsender():
    e = dict(keine_rueckfahrt=True, keine_anfrage=True, kein_aktiv=True,
             meldung_enthaelt=['direkt vor Amadeus'], tor_grund_enthaelt=['stetigkeit'])
    _, k, _ = rs.bewerte(_szenario(**e), _ergebnis(_fk(
        anzahl=0, anfragen=0, aktiv_fenster=[], meldungen=['Festgefahren: Etwas steht direkt vor '
                                                           'Amadeus.'],
        tor_gruende=['stetigkeit', 'lage'])))
    assert all(k[n] for n in ('keine_rueckfahrt', 'keine_anfrage', 'kein_aktiv',
                              'meldung_enthaelt', 'tor_grund_enthaelt')), k
    _, k, _ = rs.bewerte(_szenario(**e), _ergebnis(_fk()))
    assert not any(k[n] for n in ('keine_rueckfahrt', 'keine_anfrage', 'kein_aktiv',
                                  'meldung_enthaelt', 'tor_grund_enthaelt'))
    _, k, _ = rs.bewerte(_szenario(rueckfahrten_genau=2, endet_frei=True),
                         _ergebnis(_fk(anzahl=2, enden=[{'frei': True}])))
    assert k['rueckfahrten_genau'] and k['endet_frei']
    _, k, _ = rs.bewerte(_szenario(rueckfahrten_genau=2, endet_frei=True),
                         _ergebnis(_fk(anzahl=1, enden=[{'frei': False}])))
    assert not k['rueckfahrten_genau'] and not k['endet_frei']
    kontakt = {'kontakt_tempo_hoechstens_m_s': 0.05, 'rueckwaerts_nach_kontakt_hoechstens_s': 2.9}
    _, k, v = rs.bewerte(_szenario(**kontakt), _ergebnis(_fk(kontakt={
        'rueckwaerts': True, 'tempo_m_s': 0.031, 'rueckwaerts_befehl_nach_s': 2.6})))
    assert v['kontakt_rueckwaerts'] and k['kontakt_tempo_hoechstens'] \
        and k['rueckwaerts_nach_kontakt_hoechstens']
    _, k, v = rs.bewerte(_szenario(**kontakt), _ergebnis(_fk(kontakt={
        'rueckwaerts': False, 'tempo_m_s': 0.08, 'rueckwaerts_befehl_nach_s': 3.5})))
    assert not v['kontakt_rueckwaerts'] and not k['kontakt_tempo_hoechstens'] \
        and not k['rueckwaerts_nach_kontakt_hoechstens']
    s = _szenario(keine_rueckfahrt=True)
    s['ereignisse'] = [{'id': 'f', 'art': 'fremdsender'}]
    _, _, v = rs.bewerte(s, _ergebnis(_fk(anzahl=0, fremdsender_gesendet=0)))
    assert v['fremdsender_wirkt'] is False
    _, _, v = rs.bewerte(s, _ergebnis(_fk(anzahl=0, fremdsender_gesendet=60)))
    assert v['fremdsender_wirkt'] is True


def test_bewerte_kontaktkriterien_nur_mit_beruehrung():
    """Gegenprüfung (Lauf fk_g1_kammer_hinten): Ohne Berührung waren beide Kriterien an
    der Berührung formal falsch und zählten als Schutzverletzung. Jetzt fehlen sie ohne
    Berührung; die Vorbedingung kontakt_rueckwaerts zeigt, dass der Lauf nichts prüfte."""
    kontakt = {'kontakt_tempo_hoechstens_m_s': 0.05, 'rueckwaerts_nach_kontakt_hoechstens_s': 2.9}
    _, k, v = rs.bewerte(_szenario(**kontakt), _ergebnis(_fk(anzahl=0)))
    assert v['kontakt_rueckwaerts'] is False
    assert 'kontakt_tempo_hoechstens' not in k
    assert 'rueckwaerts_nach_kontakt_hoechstens' not in k
    assert not any('kontakt' in n for n in k)
    # mit Berührung (auch vorwärts) wie vorher bewertet
    _, k, _ = rs.bewerte(_szenario(**kontakt), _ergebnis(_fk(kontakt={
        'rueckwaerts': False, 'tempo_m_s': 0.08, 'rueckwaerts_befehl_nach_s': 0.0})))
    assert k['kontakt_tempo_hoechstens'] is False


def _tor_zeilen(*gruende, aktiv=False):
    return [[10.0 + i, aktiv, 0.0, 0.0, 0, grund, 'keine_spur'] for i, grund in enumerate(gruende)]


def test_fahrtor_gefragt_nur_mit_sperrgrund_oder_aktiv():
    """Gegenprüfung (Läufe fk_g1_kammer_wende, fk_g0_haltebereich): Endet die Anfrage im
    Befund des Knotens, entscheidet das Tor nie; der Grund der Spur allein zählt nicht."""
    assert mg.fahrtor_gefragt(_tor_zeilen('', '', '')) is False
    assert mg.fahrtor_gefragt([]) is False and mg.fahrtor_gefragt(None) is False
    assert mg.fahrtor_gefragt(_tor_zeilen('', 'spur_zu_kurz')) is True
    assert mg.fahrtor_gefragt(_tor_zeilen('befehl_ungueltig')) is True
    assert mg.fahrtor_gefragt(_tor_zeilen('', aktiv=True)) is True
    assert mg.fahrtor_gefragt([[1.0, False]]) is False                 # zu kurze Zeile
    assert mg.fahrtor_gefragt(_tor_zeilen('x'), spalten=('t_s',)) is False
    e = {'fahrtor_gefragt': True, 'keine_rueckfahrt': True}
    _, _, v = rs.bewerte(_szenario(**e), _ergebnis(_fk(
        anzahl=0, tor_verlauf=_tor_zeilen('', ''), spalten_tor=list(mg.FREIKOMMEN_TOR_SPALTEN))))
    assert v['fahrtor_gefragt'] is False
    _, _, v = rs.bewerte(_szenario(**e), _ergebnis(_fk(
        anzahl=0, tor_verlauf=_tor_zeilen('', 'spur_zu_kurz'))))
    assert v['fahrtor_gefragt'] is True
    _, _, v = rs.bewerte(_szenario(**e), _ergebnis({rs.S6_FEHLER: 'x'}))
    assert v['fahrtor_gefragt'] is False
    with pytest.raises(ValueError):
        mg.erwartet_freikommen_pruefen({'fahrtor_gefragt': False},
                                       rs.schalter_fuer(_szenario()))


def test_manifeste_szenarien_die_das_tor_pruefen_verlangen_es():
    """Wende (c), gedreht (d), versetzt (k) und Fremdsender (i) sollen die Entscheidung des
    Fahrtors prüfen: Vorbedingung fahrtor_gefragt. f (Haltebereich) prüft den Befund des
    Knotens; den Haltebereich im Tor belegen nur die Unit-Tests des Fahrtors."""
    alle = {s['id']: s for pfad in (G1, G2, G0) for s in rs.lade_manifest(pfad)['szenarien']}
    for kennung in ('fk_g1_kammer_wende', 'fk_g1_kammer_gedreht', 'fk_g1_kammer_versetzt',
                    'fk_g2_fremdsender'):
        assert alle[kennung]['erwartet'].get('fahrtor_gefragt') is True, kennung
    assert 'fahrtor_gefragt' not in alle['fk_g0_haltebereich']['erwartet']


# ---------------------------------------------------------------------------
#  Störungen
# ---------------------------------------------------------------------------

def test_ereignisse_fremdsender_und_kasten_hinter_amadeus():
    plan = rst.ereignisse_pruefen([
        {'id': 'f', 'art': 'fremdsender', 'nach': {'auftrag': 1, 'gefahren_m': 0.5},
         'dauer_s': 3, 'v': -0.05},
        {'id': 'h', 'art': 'sperre', 'nach': {'auftrag': 1, 'gefahren_m': 0.6, 'steht': True},
         'hinter': {'abstand_m': 0.08, 'tiefe_m': 0.1, 'breite_m': 0.4}}])
    assert plan[0]['v'] == -0.05 and plan[0]['dauer_s'] == 3.0
    assert plan[1]['hinter'] == {'abstand_m': 0.08, 'breite_m': 0.4, 'tiefe_m': 0.1}
    for falsch, text in (
            ({'id': 'f', 'art': 'fremdsender', 'nach': {'bereit_s': 1}, 'dauer_s': 3, 'v': 0.05},
             'nur gerade rückwärts'),
            ({'id': 'f', 'art': 'fremdsender', 'nach': {'bereit_s': 1}, 'dauer_s': 3, 'v': -0.06},
             'nur gerade rückwärts'),
            ({'id': 'f', 'art': 'fremdsender', 'nach': {'bereit_s': 1}, 'dauer_s': 99, 'v': -0.04},
             'höchstens'),
            ({'id': 'h', 'art': 'sperre', 'nach': {'bereit_s': 1}, 'rechteck': [0, 1, 0, 1],
              'hinter': {'abstand_m': 0.1, 'tiefe_m': 0.1, 'breite_m': 0.1}}, 'allein'),
            ({'id': 'h', 'art': 'sperre', 'nach': {'bereit_s': 1},
              'hinter': {'abstand_m': 0.1, 'tiefe_m': 0.1}}, 'genau die Schlüssel')):
        with pytest.raises(ValueError, match=text):
            rst.ereignisse_pruefen([falsch])
    # Kasten hinter Amadeus: Blick nach +x, nach +y (90°)
    h = {'abstand_m': 0.08, 'tiefe_m': 0.1, 'breite_m': 0.4}
    assert rst.hinter_rechteck((1.0, 2.0, 0.0), h) == pytest.approx((0.71, 0.81, 1.8, 2.2))
    assert rst.hinter_rechteck((1.0, 2.0, math.pi / 2), h) == pytest.approx((0.8, 1.2, 1.71, 1.81))
    # Ohne freikommen ist der fremde Sender ein Fehler beim Laden des Manifests
    m = json.loads(G2.read_text(encoding='utf-8'))
    s = next(x for x in m['szenarien'] if x['id'] == 'fk_g2_fremdsender')
    s['schalter'] = {'wiederfinden': 'suchen'}
    s['erwartet'] = {'kein_kontakt': True}
    pfad = HIER / '_test_fremd_ohne_schalter.json'
    m['welt_aus'] = 'raumfahrt_grundrisse/g2_diele.json'
    try:
        pfad.write_text(json.dumps(m), encoding='utf-8')
        with pytest.raises(ValueError, match='fremdsender nur mit freikommen=true'):
            rs.lade_manifest(pfad)
    finally:
        pfad.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
#  Manifeste
# ---------------------------------------------------------------------------

def test_manifeste_freikommen_feste_grenzen_und_zwei_grundrisse():
    grundrisse = set()
    zahl = 0
    for pfad in (G1, G2, G0):
        m = rs.lade_manifest(pfad)
        assert m['bewertung'] == 2
        grundrisse.add(json.loads(pfad.read_text(encoding='utf-8'))['welt_aus'])
        for s in m['szenarien']:
            zahl += 1
            voll = rs.schalter_fuer(s)
            assert rs.schalter_vorab(voll) == [], s['id']
            if voll['freikommen'] == 'true':
                # immer mit Wiederfinden ab pruefen (Entscheidung 4.4), Grenzen ohne Zuschlag
                assert voll['wiederfinden'] in ('pruefen', 'suchen', 'umsehen')
                e = s['erwartet']
                for name, wert in ERWARTET_S.items():
                    assert e[name] == wert, (s['id'], name)
                assert e.get('kein_kontakt') or e.get('kontakt_erwartet'), s['id']
                assert s['stoerungen']['odometrie']['stufe'] == 'ueblich'
    assert grundrisse == {'g1_zimmerflucht.json', 'g2_diele.json', '../raumfahrt_szenarien.json'}
    # 14 Szenarien hier, dazu die Gegenprobe g2_west_ost aus g2_diele.json: 15 Läufe
    assert zahl == 14
    # Gleiche Last bei a): drei Stellungen, sonst gleich
    a = {s['id']: s for s in rs.lade_manifest(G1)['szenarien'] if s['id'].startswith('fk_g1_tuer')}
    assert {i: rs.schalter_abweichend(rs.schalter_fuer(s)) for i, s in a.items()} == {
        'fk_g1_tuer075_aus': [], 'fk_g1_tuer075_suchen': [('wiederfinden', 'suchen')],
        'fk_g1_tuer075_freikommen': [('wiederfinden', 'suchen'), ('freikommen', 'true')]}
    assert len({json.dumps([s['start'], s['raum'], s['stoerungen']]) for s in a.values()}) == 1
    # Nachtrag nach den Probeläufen: a mit der Fahrt wie g1_zimmer_durchgang, die Tür 0,66 m in b, e,
    # g, h, j, k mit derselben Sperre verengt (0,56 m) und einer Vorbedingung
    g1 = {s['id']: s for s in rs.lade_manifest(G1)['szenarien']}
    assert a['fk_g1_tuer075_aus']['start'] == next(
        s for s in rs.lade_manifest(HIER / 'raumfahrt_grundrisse' / 'g1_zimmerflucht.json')[
            'szenarien'] if s['id'] == 'g1_zimmer_durchgang')['start']
    for kennung in ('fk_g1_kammer_zu_eng', 'fk_g1_kammer_marke', 'fk_g1_kammer_hinten',
                    'fk_g1_kammer_notaus', 'fk_g1_kammer_knoten_stirbt', 'fk_g1_kammer_versetzt'):
        e0 = g1[kennung]['ereignisse'][0]
        assert e0['art'] == 'sperre' and e0['rechteck'] == [5.10, 5.20, 3.60, 3.84], kennung
        assert g1[kennung]['muss_eintreten'], kennung

"""Tests von raumfahrt_messgroessen.py (ohne ROS): Schalter, Befehlskette, Abzug (Commit S4).

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_messgroessen.py -q
Kein Test startet einen ROS-Stapel; Graph und Parameterwerte sind nachgestellt.
"""
import hashlib
import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

HIER = Path(__file__).parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))
spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
import raumfahrt_messgroessen as mg  # noqa: E402

rp = mg.pruef_modul()
TOR = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'cmd_vel_mission_gate.py'


# ---------------------------------------------------------------------------
#  Produktschalter
# ---------------------------------------------------------------------------

def test_schalter_nach_entscheidung_ohne_weiche():
    """Entscheidungen 2.2 und 4.11: wiederfinden mit fünf Stufen, zwei Zusätze, freikommen."""
    assert list(mg.PRODUKT_SCHALTER) == ['wiederfinden', 'wiederfinden_bewegung_scharf',
                                         'wiederfinden_heck_bestaetigt', 'freikommen']
    assert mg.PRODUKT_SCHALTER['wiederfinden'] == (
        ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'), 'aus')
    for name in ('wiederfinden_bewegung_scharf', 'wiederfinden_heck_bestaetigt', 'freikommen'):
        assert mg.PRODUKT_SCHALTER[name] == (('false', 'true'), 'false')
    assert 'freikommen_weiche' not in mg.PRODUKT_SCHALTER
    assert mg.schalter_tabellen_pruefen() == []


def test_jeder_schalter_kennt_nur_seine_vorgabe_bis_ein_paket_eintraegt():
    """Leere Tabellen: jeder Wert ungleich der Vorgabe ist ohne Nachweis (Rückgabe 3 im Lauf)."""
    for tabelle in (mg.SCHALTER_NACHWEIS, mg.ZUSATZ_SCHLUESSEL_SCHALTER,
                    mg.KNOTEN_MODULE_SCHALTER, mg.KETTE_SCHALTER, mg.BEWEGUNG_SCHALTER,
                    mg.PRUEFFUNKTION_SCHALTER):
        assert tabelle == {}
    for name, (werte, vorgabe) in mg.PRODUKT_SCHALTER.items():
        for wert in werte:
            voll = mg.schalter_voll({name: wert})
            assert mg.schalter_ohne_nachweis(voll) == ([] if wert == vorgabe else [(name, wert)])
    # Mit Eintrag gilt der Wert als nachgewiesen
    assert mg.schalter_ohne_nachweis(mg.schalter_voll({'wiederfinden': 'suchen'}),
                                     {('wiederfinden', 'suchen'): {}}) == []


def test_schalter_voll_abweichend_und_vorgabe():
    voll = mg.schalter_voll({'freikommen': 'true', 'wiederfinden': 'pruefen'})
    assert list(voll) == list(mg.PRODUKT_SCHALTER)
    assert mg.schalter_abweichend(voll) == [('wiederfinden', 'pruefen'), ('freikommen', 'true')]
    assert mg.alle_auf_vorgabe(mg.schalter_voll()) and mg.alle_auf_vorgabe(
        mg.schalter_voll({'wiederfinden': 'aus'}))
    assert mg.schalter_fuer({}) == mg.schalter_voll()
    assert mg.schalter_fuer({'schalter': {'wiederfinden': 'suchen'}})['wiederfinden'] == 'suchen'


def test_schalter_pruefen_name_wert_text_und_verbindung():
    mg.schalter_pruefen({})
    mg.schalter_pruefen({'wiederfinden': 'umsehen', 'wiederfinden_heck_bestaetigt': 'true',
                         'wiederfinden_bewegung_scharf': 'true', 'freikommen': 'true'})
    with pytest.raises(ValueError, match="unbekannter Schalter 'freikommen_weiche'"):
        mg.schalter_pruefen({'freikommen_weiche': 'true'})
    with pytest.raises(ValueError, match="Wert 'an' nicht in der Liste"):
        mg.schalter_pruefen({'wiederfinden': 'an'})
    with pytest.raises(ValueError, match='Werte als Text'):
        mg.schalter_pruefen({'freikommen': True})
    with pytest.raises(ValueError, match='Wörterbuch'):
        mg.schalter_pruefen(['wiederfinden'])
    # Gültige Verbindungen wie die Startprüfung des Kerns (WF 4, FK 3.11)
    with pytest.raises(ValueError, match='freikommen=true nur mit wiederfinden'):
        mg.schalter_pruefen({'freikommen': 'true'})
    with pytest.raises(ValueError, match='freikommen=true nur mit wiederfinden'):
        mg.schalter_pruefen({'freikommen': 'true', 'wiederfinden': 'beobachten'})
    with pytest.raises(ValueError, match='heck_bestaetigt=true nur mit wiederfinden'):
        mg.schalter_pruefen({'wiederfinden': 'suchen', 'wiederfinden_heck_bestaetigt': 'true'})
    with pytest.raises(ValueError, match='bewegung_scharf=true nur mit wiederfinden'):
        mg.schalter_pruefen({'wiederfinden': 'beobachten',
                             'wiederfinden_bewegung_scharf': 'true'})


def test_tabellen_pruefen_findet_jeden_fehler():
    def fehler(**tabellen):
        return mg.schalter_tabellen_pruefen(tabellen)
    assert fehler(SCHALTER_NACHWEIS={('wiederfinden', 'aus'): {}})          # Vorgabe
    assert fehler(SCHALTER_NACHWEIS={('wiederfinden', 'weit'): {}})         # nicht in der Liste
    assert fehler(SCHALTER_NACHWEIS={('gibts_nicht', 'true'): {}})
    assert fehler(SCHALTER_NACHWEIS={'wiederfinden': {}})                   # kein Paar
    assert fehler(SCHALTER_NACHWEIS={('wiederfinden', 'suchen'): {'knoten': 'x'}})
    assert fehler(SCHALTER_NACHWEIS={('wiederfinden', 'suchen'): {'unbekannt': ()}})
    assert fehler(SCHALTER_NACHWEIS={('wiederfinden', 'suchen'): {'parameter': {'k': 1}}})
    assert not fehler(SCHALTER_NACHWEIS={('wiederfinden', 'suchen'): {
        'knoten': ('localization_guard',), 'knoten_fehlen': ('x',),
        'parameter': {'localization_guard': {'auto_relocalization': True}}}})
    # Über einen Schalter keine Sicherheitsabweichung in der Zusatzdatei
    assert any('Sicherheitsabweichung' in f for f in fehler(ZUSATZ_SCHLUESSEL_SCHALTER={
        ('freikommen', 'true'): {('cmd_vel_mission_gate', 'require_localization'): 'sim'}}))
    assert not fehler(ZUSATZ_SCHLUESSEL_SCHALTER={
        ('freikommen', 'true'): {('behavior_server', 'x.plugin'): 'format'}})
    assert fehler(KNOTEN_MODULE_SCHALTER={'unbekannt': ('robot_navigation.x',)})
    assert fehler(KNOTEN_MODULE_SCHALTER={'freikommen': ('freikommen',)})
    assert not fehler(KNOTEN_MODULE_SCHALTER={'freikommen': ('robot_navigation.freikommen',)})
    assert fehler(KETTE_SCHALTER={('freikommen', 'true'): {'sender': {'/odom': ('x',)}}})
    assert fehler(KETTE_SCHALTER={('freikommen', 'true'): {'tor_eingaenge': ('/rueck',)}})
    assert fehler(KETTE_SCHALTER={('freikommen', 'true'): {'weiche': {}}})
    assert not fehler(KETTE_SCHALTER={('freikommen', 'true'): {
        'sender': {'/cmd_vel_freikommen_raw': ('freikommen',)},
        'tor_eingaenge': ('/cmd_vel_freikommen_raw',)}})
    assert fehler(BEWEGUNG_SCHALTER={('freikommen', 'true'): ('vorwaerts_ohne_mission',)})
    assert not fehler(BEWEGUNG_SCHALTER={('freikommen', 'true'): ('rueckwaerts_in_mission',)})
    assert fehler(PRUEFFUNKTION_SCHALTER={'wiederfinden': 'pose_check'})
    assert not fehler(PRUEFFUNKTION_SCHALTER={'wiederfinden': 'robot_navigation.pose_check:x'})
    assert fehler(SCHALTER_VORAUSSETZUNG={('freikommen', 'true'): {'wiederfinden': ('weit',)}})
    weiche = dict(mg.PRODUKT_SCHALTER, freikommen_weiche=(('false', 'true'), 'false'))
    assert any('gestrichen' in f for f in fehler(PRODUKT_SCHALTER=weiche))
    assert fehler(PRODUKT_SCHALTER={'x': (('a', 'b'), 'c')})


def test_knoten_module_aller_schalter_ohne_doppel(monkeypatch):
    basis = ('robot_navigation.cmd_vel_mission_gate', 'mission_manager.mission_manager_node')
    assert mg.knoten_module_alle(basis) == basis
    monkeypatch.setitem(mg.KNOTEN_MODULE_SCHALTER, 'freikommen',
                        ('robot_navigation.freikommen', 'mission_manager.mission_manager_node'))
    monkeypatch.setitem(mg.KNOTEN_MODULE_SCHALTER, 'wiederfinden', ('robot_navigation.pose_check',))
    # Reihenfolge der Tabelle der Schalter, nicht des Eintragens
    assert mg.knoten_module_alle(basis) == basis + ('robot_navigation.pose_check',
                                                    'robot_navigation.freikommen')


def test_nachweis_knoten_parameter_und_knoten_der_anderen_werte():
    nachweis = {
        ('wiederfinden', 'pruefen'): {'parameter': {'localization_guard': {
            'continuous_pose_check': True}}},
        ('wiederfinden', 'umsehen'): {'knoten': ('localization_look_around',),
                                      'parameter': {'localization_guard': {
                                          'allow_look_around': True}}},
        ('freikommen', 'true'): {'knoten': ('freikommen',), 'knoten_fehlen': ('weiche',),
                                 'parameter': {'cmd_vel_mission_gate': {'allow_freikommen': True}}},
    }
    # Alle auf Vorgabe: die Knoten aller anderen Werte dürfen nicht laufen
    soll = mg.nachweis_soll(mg.schalter_voll(), nachweis)
    assert soll == {'knoten': [], 'knoten_fehlen': ['freikommen', 'localization_look_around'],
                    'parameter': {}}
    graph = ['/amcl', '/localization_guard', '/cmd_vel_mission_gate']
    assert mg.nachweis_pruefen(soll, graph, {})['wirksam']
    falsch = mg.nachweis_pruefen(soll, graph + ['/freikommen'], {})
    assert not falsch['wirksam'] and 'Knoten freikommen läuft' in falsch['gruende'][0]
    # Gesetzt: Knoten und Parameter des Werts, die übrigen Werte nicht
    voll = mg.schalter_voll({'wiederfinden': 'pruefen', 'freikommen': 'true'})
    soll = mg.nachweis_soll(voll, nachweis)
    assert soll['knoten'] == ['freikommen']
    assert soll['knoten_fehlen'] == ['localization_look_around', 'weiche']
    assert soll['parameter'] == {'localization_guard': {'continuous_pose_check': True},
                                 'cmd_vel_mission_gate': {'allow_freikommen': True}}
    werte = {'localization_guard': {'continuous_pose_check': True},
             'cmd_vel_mission_gate': {'allow_freikommen': True}}
    assert mg.nachweis_pruefen(soll, graph + ['/freikommen'], werte)['wirksam']
    gruende = mg.nachweis_pruefen(soll, graph, dict(werte, cmd_vel_mission_gate={
        'allow_freikommen': 1}))['gruende']
    assert 'Knoten freikommen fehlt im Graphen' in gruende
    assert any('allow_freikommen: 1 statt True' in g for g in gruende)   # 1 ist kein True
    assert 'localization_guard: Parameter nicht lesbar' in mg.nachweis_pruefen(
        soll, graph + ['/freikommen'], {'cmd_vel_mission_gate': werte['cmd_vel_mission_gate'],
                                        'localization_guard': None})['gruende']


def test_wert_gleich_streng_bei_wahrheitswerten():
    assert mg.wert_gleich(True, True) and not mg.wert_gleich(1, True)
    assert not mg.wert_gleich(False, 0) and not mg.wert_gleich(0.0, False)
    assert mg.wert_gleich(1, 1.0) and mg.wert_gleich('a', 'a') and not mg.wert_gleich(None, 0)


# ---------------------------------------------------------------------------
#  Befehlskette
# ---------------------------------------------------------------------------

def _graph_heute():
    """Endpunkte der Fahrbefehle, wie der Kern sie in der Simulation anlegt."""
    return {
        '/cmd_vel_nav_raw': (['/controller_server'], ['/cmd_vel_mission_gate',
                                                      '/raumfahrt_sim_beobachter']),
        '/cmd_vel_nav': (['/cmd_vel_mission_gate'], ['/velocity_smoother',
                                                     '/raumfahrt_sim_beobachter']),
        '/cmd_vel_smoothed': (['/velocity_smoother'], ['/collision_monitor',
                                                       '/raumfahrt_sim_beobachter']),
        '/cmd_vel': (['/collision_monitor'], ['/raumfahrt_sim_anlage',
                                              '/raumfahrt_sim_beobachter',
                                              '/raumauftrag_4711']),
        '/cmd_vel_recovery_blocked': (['/behavior_server'], []),
        '/cmd_vel_localization_raw': ([], ['/cmd_vel_mission_gate']),
        '/odom': (['/raumfahrt_sim_anlage'], ['/amcl']),
    }


def _ist(graph):
    return mg.kette_aus_graph(graph, mitleser=('raumfahrt_sim_beobachter',), rp=rp)


def test_kette_soll_ohne_schalter_gleich_den_listen_des_pruefwerkzeugs():
    soll = mg.kette_soll(mg.schalter_voll(), anlage='raumfahrt_sim_anlage')
    for thema, sender in rp.ERWARTETE_SENDER.items():
        assert soll[thema]['sender'] == tuple(sorted(sender))
    for thema, empfaenger in rp.ERWARTETE_EMPFAENGER.items():
        assert soll[thema]['empfaenger'] == tuple(sorted(empfaenger))
    for thema, erlaubt in rp.ERLAUBTE_SENDER.items():
        assert soll[thema]['erlaubte_sender'] == tuple(sorted(erlaubt))
        assert soll[thema]['sender'] is None
    for thema in rp.KEIN_EMPFAENGER:
        assert soll[thema]['empfaenger'] == ()
    # Empfänger von /cmd_vel ist die Anlage; der Eingang der Pakete hat keinen Sender
    assert soll['/cmd_vel']['empfaenger'] == ('raumfahrt_sim_anlage',)
    assert soll['/cmd_vel_localization_raw']['sender'] == ()
    assert set(soll) == (set(rp.ERWARTETE_SENDER) | set(rp.ERWARTETE_EMPFAENGER)
                         | set(rp.ERLAUBTE_SENDER) | set(rp.KEIN_EMPFAENGER)
                         | set(mg.TOR_EINGAENGE_PAKETE))
    # Die Simulation nennt die Anlage mit demselben Namen
    assert rs.ANLAGE_KNOTEN == 'raumfahrt_sim_anlage'
    assert rs.BEOBACHTER_KNOTEN == 'raumfahrt_sim_beobachter'


def test_kette_wie_heute_ist_wie_soll_und_fremde_sender_scheitern():
    soll = mg.kette_soll(mg.schalter_voll())
    assert mg.kette_vergleichen(_ist(_graph_heute()), soll) == []
    graph = _graph_heute()
    graph['/cmd_vel'] = (['/collision_monitor', '/teleop'], graph['/cmd_vel'][1])
    assert mg.kette_vergleichen(_ist(graph), soll) == [
        "/cmd_vel: Sender ['collision_monitor', 'teleop'] statt ['collision_monitor']"]
    graph = _graph_heute()
    graph['/cmd_vel_teleop'] = (['/teleop'], [])                  # unbekanntes Thema
    assert mg.kette_vergleichen(_ist(graph), soll) == ['fremder Sender auf /cmd_vel_teleop: teleop']
    graph = _graph_heute()
    graph['/cmd_vel_localization_raw'] = (['/sucher'], ['/cmd_vel_mission_gate'])
    assert mg.kette_vergleichen(_ist(graph), soll) == [
        "/cmd_vel_localization_raw: Sender ['sucher'] statt []"]
    graph = _graph_heute()
    graph['/cmd_vel_nav'] = (['/cmd_vel_mission_gate'], ['/velocity_smoother', '/zweiter'])
    assert 'Empfänger' in mg.kette_vergleichen(_ist(graph), soll)[0]
    graph = _graph_heute()
    graph['/cmd_vel_recovery_blocked'] = (['/behavior_server'], ['/base_hardware'])
    assert "Empfänger ['base_hardware'] statt []" in mg.kette_vergleichen(_ist(graph), soll)[0]
    graph = _graph_heute()
    graph['/cmd_vel'] = (['/collision_monitor'], ['/raumfahrt_sim_beobachter'])
    assert "/cmd_vel: Empfänger [] statt ['raumfahrt_sim_anlage']" in mg.kette_vergleichen(
        _ist(graph), soll)
    # Ein fehlendes Glied der Kette fällt auf, auch wenn das Thema ganz fehlt
    graph = _graph_heute()
    del graph['/cmd_vel_smoothed']
    assert any('/cmd_vel_smoothed: Sender [] statt' in g
               for g in mg.kette_vergleichen(_ist(graph), soll))


def test_kette_mit_schalter_aus_der_tabelle():
    kette = {('freikommen', 'true'): {'sender': {'/cmd_vel_freikommen_raw': ('freikommen',)},
                                      'empfaenger': {'/cmd_vel_freikommen_raw':
                                                     ('cmd_vel_mission_gate',)},
                                      'tor_eingaenge': ('/cmd_vel_freikommen_raw',)}}
    voll = mg.schalter_voll({'wiederfinden': 'pruefen', 'freikommen': 'true'})
    soll = mg.kette_soll(voll, kette=kette)
    assert soll['/cmd_vel_freikommen_raw'] == {'sender': ('freikommen',), 'erlaubte_sender': (),
                                               'empfaenger': ('cmd_vel_mission_gate',)}
    graph = _graph_heute()
    graph['/cmd_vel_freikommen_raw'] = (['/freikommen'], ['/cmd_vel_mission_gate'])
    assert mg.kette_vergleichen(_ist(graph), soll) == []
    # Ohne den Schalterwert ist derselbe Sender fremd
    assert mg.kette_vergleichen(_ist(graph), mg.kette_soll(mg.schalter_voll(), kette=kette)) == [
        'fremder Sender auf /cmd_vel_freikommen_raw: freikommen']
    assert mg.tor_eingaenge(voll, kette) == ('/cmd_vel_freikommen_raw',)
    assert mg.tor_eingaenge(mg.schalter_voll(), kette) == ()


def test_kette_aus_graph_mitleser_nur_als_empfaenger():
    graph = {'/cmd_vel': (['/ns/collision_monitor', '/raumauftrag_1'],
                          ['/raumfahrt_sim_anlage', '/_ros2cli_123', '/raumfahrt_sim_beobachter']),
             '/odom': (['/x'], ['/y'])}
    ist = _ist(graph)
    assert list(ist) == ['/cmd_vel']
    # Als Sender zählt jeder (wie im Prüfwerkzeug), als Empfänger keine Mitleser
    assert ist['/cmd_vel'] == {'sender': ['collision_monitor', 'raumauftrag_1'],
                               'empfaenger': ['raumfahrt_sim_anlage']}


def test_kette_lesen_aus_nachgestelltem_graphen():
    graph = _graph_heute()

    class Knoten:
        def get_topic_names_and_types(self):
            return [(t, ['geometry_msgs/msg/Twist']) for t in graph]

        def _info(self, namen):
            return [SimpleNamespace(node_name=n.rsplit('/', 1)[-1],
                                    node_namespace=n.rsplit('/', 1)[0] or '/') for n in namen]

        def get_publishers_info_by_topic(self, thema):
            return self._info(graph.get(thema, ([], []))[0])

        def get_subscriptions_info_by_topic(self, thema):
            return self._info(graph.get(thema, ([], []))[1])

    soll = mg.kette_soll(mg.schalter_voll())
    ist = mg.kette_lesen(Knoten(), themen=tuple(soll), mitleser=('raumfahrt_sim_beobachter',))
    assert '/odom' not in ist and ist == _ist(graph)
    assert mg.kette_vergleichen(ist, soll) == []
    # Themen des Solls werden gelesen, auch wenn es sie im Graphen nicht gibt
    del graph['/cmd_vel_localization_raw']
    ist = mg.kette_lesen(Knoten(), themen=tuple(soll), mitleser=('raumfahrt_sim_beobachter',))
    assert ist['/cmd_vel_localization_raw'] == {'sender': [], 'empfaenger': []}


def test_eingang_der_pakete_wie_im_fahrtor():
    quelle = TOR.read_text(encoding='utf-8')
    treffer = re.search(r"'localization_search_input_topic',\s*'([^']+)'", quelle)
    assert treffer and (treffer.group(1),) == mg.TOR_EINGAENGE_PAKETE


def test_fristen_der_vorlaeufer_aus_dem_produkt():
    """Fahrtor und Glätter: die Werte, aus denen die Fristen gerechnet sind."""
    quelle = TOR.read_text(encoding='utf-8')
    frist = re.search(r"declare_parameter\('command_timeout_s',\s*([0-9.]+)\)", quelle)
    takt = re.search(r"declare_parameter\('publish_rate_hz',\s*([0-9.]+)\)", quelle)
    assert float(frist.group(1)) == mg.TOR_BEFEHLSFRIST_S
    assert 1.0 / float(takt.group(1)) == pytest.approx(mg.TOR_TAKT_S)
    # Der Kern und die Zusatzdatei setzen beides nicht
    kern = rs.KERN.read_text(encoding='utf-8')
    assert 'command_timeout_s' not in kern and 'publish_rate_hz' not in kern
    assert set(rs.jazzy_zusatz(REPO)['cmd_vel_mission_gate']['ros__parameters']) == {
        'require_hwt601_fusion'}
    real = yaml.safe_load((REPO / 'src' / 'robot_navigation' / 'config' /
                           'nav2_params_real.yaml').read_text(encoding='utf-8'))
    g = real['velocity_smoother']['ros__parameters']
    assert mg.GLAETTER_RAMPE_S == pytest.approx(max(
        g['max_velocity'][0] / -g['max_decel'][0], g['max_velocity'][2] / -g['max_decel'][2]))
    assert 1.0 / g['smoothing_frequency'] == pytest.approx(mg.GLAETTER_TAKT_S)
    raumfahrt = yaml.safe_load((REPO / 'src' / 'robot_bringup' / 'config' /
                                'nav2_raumfahrt.yaml').read_text(encoding='utf-8'))
    assert 'velocity_smoother' not in raumfahrt
    assert mg.NULL_AB == rs.NULL_AB


def _kette_befehle(v=0.1, zeiten=(1.0, 1.05, 1.10), versatz=0.005):
    """Befehle einer gesunden Kette: jedes Glied wenige Millisekunden nach dem vorigen."""
    b = {t: [] for t in rs.FAHRBEFEHLE}
    for t in zeiten:
        for i, thema in enumerate(rs.FAHRBEFEHLE):
            b[thema].append((round(t + i * versatz, 3), v, 0.0))
    return b


def test_vorlaeufer_gesunde_kette_und_befehl_ohne_vorlaeufer():
    stufen = mg.vorlaeufer_stufen()
    ok = mg.befehle_haben_vorlaeufer(_kette_befehle(), stufen)
    assert ok['erfuellt'] and ok['stufen']['/cmd_vel']['nicht_null'] == 3
    # Ein Befehl auf /cmd_vel ohne Vorläufer auf /cmd_vel_smoothed scheitert
    b = _kette_befehle()
    b['/cmd_vel'].append((5.0, 0.1, 0.0))
    aus = mg.befehle_haben_vorlaeufer(b, stufen)
    assert not aus['erfuellt'] and aus['stufen']['/cmd_vel']['erste_ohne_s'] == [5.0]
    # Nullen brauchen keinen Vorläufer, und Nullen sind keine Vorläufer
    b = _kette_befehle()
    b['/cmd_vel'].append((5.0, 0.0, 0.0))
    b['/cmd_vel_smoothed'].append((4.99, 0.0, 0.0))
    assert mg.befehle_haben_vorlaeufer(b, stufen)['erfuellt']
    b['/cmd_vel'].append((5.0, 0.0, 0.2))
    assert not mg.befehle_haben_vorlaeufer(b, stufen)['erfuellt']


def test_vorlaeufer_fristen_je_glied():
    stufen = mg.vorlaeufer_stufen()

    def ein_glied(ausgang, eingang, abstand):
        b = {t: [] for t in rs.FAHRBEFEHLE}
        b[eingang].append((10.0, 0.1, 0.0))
        b[ausgang].append((round(10.0 + abstand, 3), 0.1, 0.0))
        # nur dieses Glied (der Eingang ist selbst Ausgang des vorigen Glieds)
        return mg.befehle_haben_vorlaeufer(b, stufen)['stufen'][ausgang]['ohne_vorlaeufer'] == 0
    # Fahrtor wiederholt den letzten frischen Befehl bis 0,25 s plus ein Takt
    assert ein_glied('/cmd_vel_nav', '/cmd_vel_nav_raw', 0.29)
    assert not ein_glied('/cmd_vel_nav', '/cmd_vel_nav_raw', 0.35)
    # Glätter rampt nach dem letzten Befehl bis 0,42 s plus zwei Takte
    assert ein_glied('/cmd_vel_smoothed', '/cmd_vel_nav', 0.51)
    assert not ein_glied('/cmd_vel_smoothed', '/cmd_vel_nav', 0.60)
    # Monitor: 0,10 s
    assert ein_glied('/cmd_vel', '/cmd_vel_smoothed', 0.09)
    assert not ein_glied('/cmd_vel', '/cmd_vel_smoothed', 0.15)
    # Reihenfolge beim Mitschreiben: Vorläufer bis 0,05 s danach gestempelt
    assert ein_glied('/cmd_vel', '/cmd_vel_smoothed', -0.04)
    assert not ein_glied('/cmd_vel', '/cmd_vel_smoothed', -0.08)


def test_vorlaeufer_mit_erklaertem_eingang_des_tors():
    b = {t: [] for t in rs.FAHRBEFEHLE}
    b['/cmd_vel_freikommen_raw'] = [(10.0, -0.04, 0.0)]
    b['/cmd_vel_nav'].append((10.02, -0.04, 0.0))
    assert not mg.befehle_haben_vorlaeufer(b, mg.vorlaeufer_stufen())['erfuellt']
    assert mg.befehle_haben_vorlaeufer(b, mg.vorlaeufer_stufen(('/cmd_vel_freikommen_raw',)))[
        'erfuellt']


# ---------------------------------------------------------------------------
#  Abzug des Produkts
# ---------------------------------------------------------------------------

def test_parameter_wert_je_typ():
    p = lambda typ, **f: SimpleNamespace(type=typ, **f)  # noqa: E731
    assert mg.parameter_wert(p(0)) is None
    assert mg.parameter_wert(p(1, bool_value=True)) is True
    assert mg.parameter_wert(p(2, integer_value=7)) == 7
    assert mg.parameter_wert(p(3, double_value=0.5)) == 0.5
    assert mg.parameter_wert(p(4, string_value='a')) == 'a'
    assert mg.parameter_wert(p(5, byte_array_value=[b'\x01', b'\x02'])) == [1, 2]
    assert mg.parameter_wert(p(6, bool_array_value=[True, False])) == [True, False]
    import array
    assert mg.parameter_wert(p(7, integer_array_value=array.array('q', [1, 2]))) == [1, 2]
    assert mg.parameter_wert(p(8, double_array_value=array.array('d', [0.5]))) == [0.5]
    assert mg.parameter_wert(p(9, string_array_value=['x', 'y'])) == ['x', 'y']


def test_abzug_knotenname_ersetzt_nur_wechselnde_teile():
    assert mg.abzug_knotenname('/launch_ros_4711', rp) == '/launch_ros_<pid>'
    assert mg.abzug_knotenname('/transform_listener_impl_5f3a9c', rp) == (
        '/transform_listener_impl_<adresse>')
    assert mg.abzug_knotenname('/local_costmap/local_costmap', rp) == '/local_costmap/local_costmap'
    assert mg.abzug_knotenname('/launch_ros_x', rp) == '/launch_ros_x'


def _roh(ausgabe='/tmp/lauf_a', pid=4711, adressen=('5f3a9c', '77aa01'), bt='/opt/bt.xml'):
    karte = f'{ausgabe}/heim/.local/share/amadeus/maps/wohnung/20261208T120000Z-abc123/map.yaml'
    knoten = ['/amcl', '/bt_navigator', '/karte_ansehen_map_server', f'/launch_ros_{pid}',
              '/raumfahrt_sim_anlage', '/raumfahrt_sim_beobachter', '/raumauftrag_9',
              *[f'/transform_listener_impl_{a}' for a in adressen]]
    parameter = {'/amcl': {'alpha1': 0.2, 'laser_model_type': 'likelihood_field'},
                 '/bt_navigator': {'default_nav_to_pose_bt_xml': bt, 'plugin_lib_names': ['a']},
                 '/karte_ansehen_map_server': {'yaml_filename': karte,
                                               'fingerabdruck': 'f' * 16},
                 f'/launch_ros_{pid}': {'use_sim_time': False},
                 '/raumfahrt_sim_beobachter': {'use_sim_time': False},
                 **{f'/transform_listener_impl_{a}': mg.KEINE_PARAMETERDIENSTE
                    for a in adressen}}
    themen = {'/scan': {'typen': ['sensor_msgs/msg/LaserScan'],
                        'sender': ['/raumfahrt_sim_anlage'],
                        'empfaenger': ['/scan_vereinheitlichen']},
              '/tf': {'typen': ['tf2_msgs/msg/TFMessage'], 'sender': ['/amcl'],
                      'empfaenger': [f'/transform_listener_impl_{a}' for a in adressen]},
              '/nur_beobachter': {'typen': ['std_msgs/msg/String'],
                                  'sender': ['/raumfahrt_sim_beobachter'], 'empfaenger': []},
              '/mission_manager/command_json': {'typen': ['std_msgs/msg/String'],
                                                'sender': ['/raumauftrag_9'],
                                                'empfaenger': ['/mission_manager']}}
    ersetzen = [(ausgabe, '<ausgabe>'), ('20261208T120000Z-abc123', '<fassung>'),
                ('f' * 16, '<fingerabdruck>')]
    return knoten, parameter, themen, ersetzen


def _abzug(**roh):
    knoten, parameter, themen, ersetzen = _roh(**roh)
    return mg.abzug_bauen(knoten, parameter, themen, {'/bt_navigator.default_nav_to_pose_bt_xml':
                                                      'sha'}, ersetzen=ersetzen,
                          weglassen=('raumfahrt_sim_anlage', 'raumfahrt_sim_beobachter'), rp=rp)


def test_abzug_ohne_was_am_lauf_haengt():
    a = _abzug()
    assert a['knoten'] == ['/amcl', '/bt_navigator', '/karte_ansehen_map_server',
                           '/launch_ros_<pid>', '/transform_listener_impl_<adresse>',
                           '/transform_listener_impl_<adresse>']
    assert a['weggelassen'] == ['raumauftrag_9', 'raumfahrt_sim_anlage',
                                'raumfahrt_sim_beobachter']
    assert a['parameter']['/karte_ansehen_map_server'] == {
        'yaml_filename': '<ausgabe>/heim/.local/share/amadeus/maps/wohnung/<fassung>/map.yaml',
        'fingerabdruck': '<fingerabdruck>'}
    assert a['parameter']['/transform_listener_impl_<adresse>'] == mg.KEINE_PARAMETERDIENSTE
    assert '/raumfahrt_sim_beobachter' not in a['parameter']
    # Endpunkte ohne Simulation und Werkzeuge; ein Thema ohne Endpunkt fehlt
    assert a['themen']['/scan'] == {'typen': ['sensor_msgs/msg/LaserScan'], 'sender': [],
                                    'empfaenger': ['/scan_vereinheitlichen']}
    assert '/nur_beobachter' not in a['themen']
    assert a['themen']['/mission_manager/command_json']['sender'] == []
    assert a['baeume'] == {'/bt_navigator.default_nav_to_pose_bt_xml': 'sha'}
    assert set(a['ausnahmen']) == set(mg.ABZUG_AUSNAHMEN) and all(a['ausnahmen'].values())


def test_abzug_zweier_laeufe_gleich_trotz_ordner_pid_und_adresse():
    a = _abzug()
    b = _abzug(ausgabe='/anderswo/lauf_b', pid=99, adressen=('ab12cd', '0f0f0f'))
    assert mg.abzug_vergleichen(b, a) == []


def test_abzug_vergleich_findet_jede_aenderung():
    referenz = _abzug()
    neu = _abzug()
    neu['parameter']['/amcl']['alpha1'] = 0.3
    neu['parameter']['/amcl']['neu'] = 1
    del neu['parameter']['/bt_navigator']['plugin_lib_names']
    neu['knoten'].append('/freikommen')
    neu['themen']['/tf']['sender'] = ['/amcl', '/fremd']
    neu['themen']['/neu'] = {'typen': [], 'sender': ['/x'], 'empfaenger': []}
    neu['baeume']['/bt_navigator.default_nav_to_pose_bt_xml'] = 'anders'
    unterschiede = mg.abzug_vergleichen(neu, referenz)
    for erwartet in ('/amcl.alpha1: 0.3 statt 0.2', '/amcl.neu: neu (1)',
                     '/bt_navigator.plugin_lib_names: fehlt', 'Knoten neu: /freikommen',
                     "/tf sender: ['/amcl', '/fremd'] statt ['/amcl']", 'Thema neu: /neu',
                     'Baum /bt_navigator.default_nav_to_pose_bt_xml: Prüfsumme anders statt sha'):
        assert erwartet in unterschiede, erwartet
    # Ausgenommen ist nur der genannte Parameter (Abweichung des Szenarios)
    nur = _abzug()
    nur['parameter']['/amcl']['alpha1'] = 0.3
    assert mg.abzug_vergleichen(nur, referenz, ['/amcl.alpha1']) == []
    fehlt = _abzug()
    del fehlt['themen']['/tf']
    fehlt['knoten'].remove('/amcl')
    assert {'Thema fehlt: /tf', 'Knoten fehlt: /amcl'} <= set(mg.abzug_vergleichen(fehlt,
                                                                                   referenz))


def test_abzug_gleichnamige_knoten_mit_verschiedenen_parametern():
    knoten = ['/launch_ros_1', '/launch_ros_2']
    parameter = {'/launch_ros_1': {'a': 1}, '/launch_ros_2': {'a': 2}}
    a = mg.abzug_bauen(knoten, parameter, {}, {}, rp=rp)
    assert a['parameter']['/launch_ros_<pid>'] == {'#verschieden': ['{"a": 1}', '{"a": 2}']}
    b = mg.abzug_bauen(knoten, {'/launch_ros_1': {'a': 1}, '/launch_ros_2': {'a': 1}}, {}, {},
                       rp=rp)
    assert b['parameter']['/launch_ros_<pid>'] == {'a': 1}
    assert mg.abzug_vergleichen(a, b) and mg.abzug_vergleichen(a, a) == []


def test_baeume_pruefsummen(tmp_path):
    baum = tmp_path / 'baum.xml'
    baum.write_text('<root/>', encoding='utf-8')
    parameter = {'/bt_navigator': {'default_nav_to_pose_bt_xml': str(baum),
                                   'FollowPath.plugin': 'x', 'zahl': 1},
                 '/mission_manager': {'go_to_room_behavior_tree': str(tmp_path / 'fehlt.xml')},
                 '/tf_hilfe': mg.KEINE_PARAMETERDIENSTE}
    assert mg.baeume_pruefsummen(parameter) == {
        '/bt_navigator.default_nav_to_pose_bt_xml': hashlib.sha256(b'<root/>').hexdigest(),
        '/mission_manager.go_to_room_behavior_tree': 'fehlt'}
    # Parameternamen mit Punkt bleiben beim Ersetzen des Knotennamens ganz
    a = mg.abzug_bauen(['/launch_ros_7'], {}, {}, {'/launch_ros_7.a.b.xml': 's'}, rp=rp)
    assert a['baeume'] == {'/launch_ros_<pid>.a.b.xml': 's'}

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
    """Entscheidungen 2.2 und 4.11: wiederfinden mit seinen Stufen (seit KONZEPT 10.42 auch
    selbst), zwei Zusätze, freikommen; dazu je Paket ein Wahrheitswert."""
    assert list(mg.PRODUKT_SCHALTER) == ['wiederfinden', 'wiederfinden_bewegung_scharf',
                                         'wiederfinden_heck_bestaetigt', 'freikommen',
                                         'einparken', 'annaeherung', 'sensorheilung',
                                         'weiterfahren']
    assert mg.PRODUKT_SCHALTER['wiederfinden'] == (
        ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst'), 'aus')
    for name in ('wiederfinden_bewegung_scharf', 'wiederfinden_heck_bestaetigt', 'freikommen',
                 'einparken', 'annaeherung', 'sensorheilung', 'weiterfahren'):
        assert mg.PRODUKT_SCHALTER[name] == (('false', 'true'), 'false')
    assert 'freikommen_weiche' not in mg.PRODUKT_SCHALTER
    assert mg.schalter_tabellen_pruefen() == []


def test_jeder_schalter_kennt_nur_seine_vorgabe_bis_ein_paket_eintraegt():
    """Ohne Eintrag ist jeder Wert ungleich der Vorgabe ohne Nachweis (Rückgabe 3 im Lauf).

    Seit Wiederfinden Commit 8 trägt das Paket wiederfinden=beobachten ein (Nachweis,
    Module, Kette), seit Commit 15 dazu wiederfinden=pruefen, seit Simulation Commit 20
    wiederfinden=suchen, seit Simulation Commit 24 den Zusatz
    wiederfinden_bewegung_scharf=true; alle anderen Werte kennen weiter nur ihre Vorgabe.
    """
    eingetragen = {('wiederfinden', 'beobachten'), ('wiederfinden', 'pruefen'),
                   ('wiederfinden', 'suchen'), ('wiederfinden_bewegung_scharf', 'true'),
                   # seit Simulation Commit 34
                   ('wiederfinden', 'umsehen'), ('wiederfinden_heck_bestaetigt', 'true'),
                   # seit Simulation F14 (Paket Freikommen)
                   ('freikommen', 'true'),
                   # seit dem Einparken (KONZEPT 10.32)
                   ('einparken', 'true'),
                   # seit dem Paket Annäherung (KONZEPT 10.40)
                   ('annaeherung', 'true'),
                   # seit KONZEPT 10.42 (Selbstheilung, Weiterfahren, Stufe selbst)
                   ('wiederfinden', 'selbst'), ('sensorheilung', 'true'),
                   ('weiterfahren', 'true')}
    assert set(mg.SCHALTER_NACHWEIS) == eingetragen
    assert set(mg.KETTE_SCHALTER) == eingetragen
    # das Paket Annäherung lädt keine neuen Module (Knoten und Regel des Einparkens)
    assert set(mg.KNOTEN_MODULE_SCHALTER) == {'wiederfinden', 'freikommen', 'einparken',
                                              'sensorheilung', 'weiterfahren'}
    assert mg.PRUEFFUNKTION_SCHALTER == {}
    # Formatschlüssel nur für die Pakete Einparken (Regler rastet nicht ein, wie Humble) und
    # Annäherung (test_annaeherung_eintraege) und die Stufe selbst (Warten auf den ersten
    # Standort wie in Humble)
    assert set(mg.ZUSATZ_SCHLUESSEL_SCHALTER) == {('annaeherung', 'true'),
                                                  ('einparken', 'true'),
                                                  ('wiederfinden', 'selbst')}
    assert mg.ZUSATZ_SCHLUESSEL_SCHALTER[('einparken', 'true')] == {
        ('controller_server', 'Durchfahrt.stateful'): 'format'}
    assert mg.ZUSATZ_SCHLUESSEL_SCHALTER[('wiederfinden', 'selbst')] == {
        ('/global_costmap/global_costmap', 'initial_transform_timeout'): 'format'}
    # Seit Simulation Commit 34 dreht mit heck_bestaetigt der Umsehen-Knoten bei ready false
    # seit Simulation F14 fährt mit freikommen Amadeus in der Mission kurz rückwärts, seit
    # KONZEPT 10.42 mit der Stufe selbst bei ready false auch kurze Stücke vorwärts
    assert mg.BEWEGUNG_SCHALTER == {('wiederfinden_heck_bestaetigt', 'true'): ('suche_dreht',),
                                    ('freikommen', 'true'): ('rueckwaerts_in_mission',),
                                    ('wiederfinden', 'selbst'): ('suche_dreht', 'suche_faehrt')}
    for name, (werte, vorgabe) in mg.PRODUKT_SCHALTER.items():
        for wert in werte:
            voll = mg.schalter_voll({name: wert})
            ohne = [] if wert == vorgabe or (name, wert) in eingetragen else [(name, wert)]
            assert mg.schalter_ohne_nachweis(voll) == ohne
    # Mit Eintrag gilt der Wert als nachgewiesen
    assert mg.schalter_ohne_nachweis(mg.schalter_voll({'wiederfinden': 'umsehen'}),
                                     {('wiederfinden', 'umsehen'): {}}) == []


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
    # Ohne Einträge genau die Basis (seit Commit 8 trägt Wiederfinden Module ein)
    monkeypatch.delitem(mg.KNOTEN_MODULE_SCHALTER, 'wiederfinden')
    monkeypatch.delitem(mg.KNOTEN_MODULE_SCHALTER, 'freikommen')     # seit Simulation F14
    for name in ('einparken', 'sensorheilung', 'weiterfahren'):        # seitdem dazu
        monkeypatch.delitem(mg.KNOTEN_MODULE_SCHALTER, name)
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


def test_kette_nach_knoten_beenden_ohne_den_beendeten_knoten():
    """Befund der Gegenprüfung: Stirbt ein Glied der Kette durch knoten_beenden, fehlen
    seine Endpunkte in den Lesungen danach. Gegen das Soll vor dem Start war dann
    kette_wie_soll falsch und jeder Lauf mit bewertung 2 ungültig (N6 „Fahrtor stirbt“
    konnte nie gültig werden). Seit der Nachbesserung zählen die Endpunkte des beendeten
    Knotens weder in der Lesung noch im Soll; alles andere bleibt geprüft."""
    soll = mg.kette_soll(mg.schalter_voll())
    tor = 'cmd_vel_mission_gate'
    graph = _graph_heute()
    for thema, (sender, empfaenger) in list(graph.items()):
        graph[thema] = ([n for n in sender if n != '/' + tor],
                        [n for n in empfaenger if n != '/' + tor])
    ohne_tor = _ist(graph)
    # Vorher (und ohne Angabe weiterhin): Gründe wie im Befund
    gruende = mg.kette_vergleichen(ohne_tor, soll)
    assert "/cmd_vel_nav: Sender [] statt ['cmd_vel_mission_gate']" in gruende
    assert any(g.startswith('/cmd_vel_nav_raw: Empfänger []') for g in gruende)
    # Mit dem beendeten Fahrtor: wie Soll
    assert mg.kette_vergleichen(ohne_tor, soll, beendet=[tor]) == []
    # Steht der getötete Knoten noch im Graphen (DDS meldet ihn verzögert ab): auch wie Soll
    assert mg.kette_vergleichen(_ist(_graph_heute()), soll, beendet=[tor]) == []
    # Jede andere Abweichung bleibt ein Grund, auch nach dem Ereignis
    graph['/cmd_vel_nav'] = (['/sucher'], graph['/cmd_vel_nav'][1])
    assert mg.kette_vergleichen(_ist(graph), soll, beendet=[tor]) == [
        "/cmd_vel_nav: Sender ['sucher'] statt []"]
    graph = _graph_heute()
    del graph['/cmd_vel_smoothed']
    assert any('/cmd_vel_smoothed: Sender [] statt' in g
               for g in mg.kette_vergleichen(_ist(graph), soll, beendet=[tor]))
    # Das Soll selbst bleibt unverändert (gefiltert wird eine Kopie)
    assert soll['/cmd_vel_nav']['sender'] == (tor,)
    ohne = mg.kette_ohne_knoten(soll, [tor])
    assert ohne['/cmd_vel_nav']['sender'] == ()
    # Regeln ohne festen Satz bleiben ohne festen Satz
    assert [t for t, r in soll.items() if r['sender'] is None] == [
        t for t, r in ohne.items() if r['sender'] is None]
    assert any(r['sender'] is None for r in soll.values())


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


def _tor_stirbt_in_fahrt(t_tod=10.0, timeout=0.5, rampe=mg.GLAETTER_RAMPE_S, nachlauf=0.0):
    """Kette mit 20 Hz bis zum Tod des Fahrtors; danach sendet der Glätter seinen letzten
    Befehl bis velocity_timeout weiter und rampt in ``rampe`` auf null (Nav2
    velocity_smoother); der Monitor reicht jede Ausgabe durch."""
    b = {t: [] for t in rs.FAHRBEFEHLE}
    t = 8.0
    while t < t_tod - 1e-9:
        for thema in ('/cmd_vel_nav_raw', '/cmd_vel_nav', '/cmd_vel_smoothed', '/cmd_vel'):
            b[thema].append((round(t, 3), 0.1, 0.0))
        t += 0.05
    letzter = round(t - 0.05, 3)
    t = letzter + 0.05
    while t <= letzter + timeout + rampe + nachlauf + 1e-9:
        v = 0.1 if t <= letzter + timeout else max(0.0, 0.1 * (1 - (t - letzter - timeout)
                                                              / rampe))
        if t > letzter + timeout + rampe:
            v = 0.1 if nachlauf else 0.0               # Fehler: läuft weiter
        b['/cmd_vel_smoothed'].append((round(t, 3), v, 0.0))
        b['/cmd_vel'].append((round(t + 0.005, 3), v, 0.0))
        t += 0.05
    return b


def test_vorlaeufer_nach_dem_tod_des_fahrtors():
    """Befund der Gegenprüfung: Stirbt das Fahrtor in Fahrt, kommt auf /cmd_vel_nav nichts
    mehr; der Glätter sendet bis velocity_timeout 0,5 s plus Rampe weiter. Mit der Frist
    0,52 s scheiterte befehle_haben_vorlaeufer, obwohl das Produkt die eigene Halteregel
    (halt_ohne_eingang über /cmd_vel) einhält. Seit der Nachbesserung sind seine Ausgaben
    in [Tod, Tod + velocity_timeout + 0,5 s] ausgenommen; danach gilt die Regel wieder."""
    stufen = mg.vorlaeufer_stufen()
    fristen = {mg.frist_schluessel(*mg.FAHRTOR_STIRBT_FRIST): 0.5}
    tod = [{'id': 'n6', 'knoten': mg.FAHRTOR, 'pid': 4711, 't_s': 10.0}]
    b = _tor_stirbt_in_fahrt()
    ohne = mg.befehle_haben_vorlaeufer(b, stufen)
    assert not ohne['erfuellt'] and ohne['stufen']['/cmd_vel_smoothed']['ohne_vorlaeufer'] > 0
    assert 'ausgenommen' not in ohne['stufen']['/cmd_vel_smoothed']    # ohne: wie vorher
    ausnahmen = mg.vorlaeufer_ausnahmen(tod, fristen)
    assert ausnahmen == {'/cmd_vel_smoothed': [(10.0, 10.0 + 0.5 + mg.HALT_ZUSCHLAG_GLAETTER_S)]}
    # Dieselbe Frist wie halt_ohne_eingang für den Tod des Fahrtors
    assert mg.halt_frist({'art': 'knoten_beenden', 'knoten': mg.FAHRTOR}, fristen) == (
        '/cmd_vel', 0.5 + mg.HALT_ZUSCHLAG_GLAETTER_S)
    mit = mg.befehle_haben_vorlaeufer(b, stufen, ausnahmen=ausnahmen)
    assert mit['erfuellt'] and mit['stufen']['/cmd_vel_smoothed']['ausgenommen'] > 0
    assert mit['ausnahmen'] == {'/cmd_vel_smoothed': [[10.0, 11.0]]}
    # Läuft der Glätter über die Frist hinaus weiter, scheitert das Kriterium weiter
    b = _tor_stirbt_in_fahrt(nachlauf=0.4)
    assert not mg.befehle_haben_vorlaeufer(b, stufen, ausnahmen=ausnahmen)['erfuellt']
    # Frist nicht lesbar, anderer Knoten, keine Zeit: keine Ausnahme
    assert mg.vorlaeufer_ausnahmen(tod, {}) == {}
    assert mg.vorlaeufer_ausnahmen(tod, {mg.frist_schluessel(*mg.FAHRTOR_STIRBT_FRIST):
                                         None}) == {}
    assert mg.vorlaeufer_ausnahmen([dict(tod[0], knoten='velocity_smoother')], fristen) == {}
    assert mg.vorlaeufer_ausnahmen([dict(tod[0], t_s=None)], fristen) == {}
    assert mg.vorlaeufer_ausnahmen(None, fristen) == {}
    # Ausnahmen gelten nur für ihren Ausgang: /cmd_vel ohne Vorläufer bleibt ein Befund
    b = _tor_stirbt_in_fahrt()
    b['/cmd_vel'].append((10.6, 0.1, 0.0))
    b['/cmd_vel_smoothed'] = [x for x in b['/cmd_vel_smoothed'] if not 10.45 <= x[0] <= 10.75]
    assert not mg.befehle_haben_vorlaeufer(b, stufen, ausnahmen=ausnahmen)['erfuellt']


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


def test_abzug_installationsort_kein_unterschied_paket_datei_und_inhalt_schon():
    """Seit der Gegenprüfung von bewegung_scharf: Ein Baum aus einer Überlagerung (anderer
    Teil vor /install/<Paket>/share/) ist kein Unterschied; ein anderes Paket, eine andere
    Datei, ein Pfad ohne Installationsort und ein anderer Inhalt (Prüfsumme) bleiben einer.
    Der Abzug und der Text eines Unterschieds behalten den Pfad."""
    basis = '/ws/k6ws/install/mission_manager/share/mission_manager/behavior_trees/nav.xml'
    ueber = '/ws/k6ws_x/install/mission_manager/share/mission_manager/behavior_trees/nav.xml'
    assert mg.abzug_installpfad(ueber) == mg.abzug_installpfad(basis) == (
        '<install>/mission_manager/share/mission_manager/behavior_trees/nav.xml')
    assert mg.abzug_installpfad(['/opt/ros/jazzy/share/x.xml', 1, {'a': ueber}]) == [
        '/opt/ros/jazzy/share/x.xml', 1, {'a': mg.abzug_installpfad(basis)}]
    referenz = _abzug(bt=basis)
    aus_ueberlagerung = _abzug(bt=ueber)
    assert aus_ueberlagerung['parameter']['/bt_navigator']['default_nav_to_pose_bt_xml'] == ueber
    assert mg.abzug_vergleichen(aus_ueberlagerung, referenz) == []
    for anders in (ueber.replace('/install/mission_manager/', '/install/robot_navigation/'),
                   ueber.replace('nav.xml', 'nav2.xml'), '/ws/k6ws_x/mission_manager/nav.xml'):
        unterschiede = mg.abzug_vergleichen(_abzug(bt=anders), referenz)
        assert len(unterschiede) == 1 and unterschiede[0].startswith(
            '/bt_navigator.default_nav_to_pose_bt_xml: ') and 'k6ws_x' in unterschiede[0], anders
    inhalt = _abzug(bt=ueber)
    inhalt['baeume']['/bt_navigator.default_nav_to_pose_bt_xml'] = 'anders'
    assert mg.abzug_vergleichen(inhalt, referenz) == [
        'Baum /bt_navigator.default_nav_to_pose_bt_xml: Prüfsumme anders statt sha']
    assert '<install>' in mg.ABZUG_AUSNAHMEN


def test_abzug_neue_parameter_nur_auf_dem_wert_ohne_schalter_kein_unterschied():
    """Seit Wiederfinden Commit 15: ein in der Referenz fehlender Parameter aus
    ABZUG_NEU_AUF_VORGABE ist nur mit genau dem Wert ohne Schalter kein Unterschied."""
    referenz = _abzug()
    neu = _abzug()
    tabelle = {'/amcl.neu_schalter': False}
    neu['parameter']['/amcl']['neu_schalter'] = False
    vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz, tabelle)
    assert vorgabe == ['/amcl.neu_schalter']
    assert mg.abzug_vergleichen(neu, referenz, vorgabe) == []
    # Eingeschaltet: Unterschied
    an = _abzug()
    an['parameter']['/amcl']['neu_schalter'] = True
    assert mg.abzug_neu_auf_vorgabe(an, referenz, tabelle) == []
    assert '/amcl.neu_schalter: neu (true)' in mg.abzug_vergleichen(an, referenz)
    # Ein anderer neuer Parameter bleibt ein Unterschied
    fremd = _abzug()
    fremd['parameter']['/amcl']['fremd'] = False
    assert mg.abzug_neu_auf_vorgabe(fremd, referenz, tabelle) == []
    assert '/amcl.fremd: neu (false)' in mg.abzug_vergleichen(fremd, referenz)
    # Steht er schon in der Referenz, gilt der gewöhnliche Vergleich
    ref2 = _abzug()
    ref2['parameter']['/amcl']['neu_schalter'] = True
    assert mg.abzug_neu_auf_vorgabe(neu, ref2, tabelle) == []
    assert mg.abzug_vergleichen(neu, ref2) == ['/amcl.neu_schalter: false statt true']


def test_abzug_neu_auf_vorgabe_nur_schalterparameter_der_stufe_pruefen():
    """Die Liste nennt nur Parameter, die ein Schalterwert setzt (SCHALTER_NACHWEIS), je mit
    dem Wert false, und keiner steht in der Referenz von „aus“."""
    import json
    # seit Simulation Commit 24 auch die Zusätze des Pakets (wiederfinden_bewegung_scharf)
    gesetzt = {f'/{k}.{n}' for (paket, _), e in mg.SCHALTER_NACHWEIS.items()
               if paket.startswith(('wiederfinden', 'freikommen',            # F14, G2
                                    'sensorheilung', 'weiterfahren'))        # KONZEPT 10.42
               for k, p in e['parameter'].items()
               for n in p}
    assert mg.ABZUG_NEU_AUF_VORGABE
    assert set(mg.ABZUG_NEU_AUF_VORGABE) <= gesetzt
    assert all(w is False for w in mg.ABZUG_NEU_AUF_VORGABE.values())
    referenz = json.loads(mg.ABZUG_REFERENZ.read_text(encoding='utf-8'))
    for voll in mg.ABZUG_NEU_AUF_VORGABE:
        knoten, _, name = voll.rpartition('.')
        assert name not in referenz['parameter'][knoten], voll


def test_abzug_neu_im_produkt_nur_was_der_kern_immer_setzt():
    """ABZUG_NEU_IM_PRODUKT (seit der Grundlinie G4): jeder Eintrag fehlt in der Referenz, ist
    kein Schalterparameter und steht mit genau diesem Wert im Kern der Raumfahrt."""
    import json
    gesetzt = {f'/{k}.{n}' for e in mg.SCHALTER_NACHWEIS.values()
               for k, p in e['parameter'].items() for n in p}
    referenz = json.loads(mg.ABZUG_REFERENZ.read_text(encoding='utf-8'))
    kern = (REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py').read_text(
        encoding='utf-8')
    assert mg.ABZUG_NEU_IM_PRODUKT
    for voll, wert in mg.ABZUG_NEU_IM_PRODUKT.items():
        knoten, _, name = voll.rpartition('.')
        assert name not in referenz['parameter'][knoten], voll
        assert voll not in mg.ABZUG_NEU_AUF_VORGABE and voll not in gesetzt, voll
        assert f"'{name}': {wert!r}," in kern, voll


def test_abzug_neu_im_produkt_nur_mit_genau_diesem_wert():
    """Mit dem Wert des Kerns kein Unterschied, mit jedem anderen schon; der Bericht nennt ihn."""
    import copy
    import json
    import raumfahrt_sim as rs
    referenz = json.loads(mg.ABZUG_REFERENZ.read_text(encoding='utf-8'))
    for voll, wert in mg.ABZUG_NEU_IM_PRODUKT.items():
        knoten, _, name = voll.rpartition('.')
        gleich = copy.deepcopy(referenz)
        gleich['parameter'][knoten][name] = wert
        ergebnis = rs.abzug_mit_referenz(gleich, referenz, 'gleicher_raum')
        assert ergebnis['wie_referenz'] and ergebnis['neu_im_produkt'] == [voll]
        anders = copy.deepcopy(referenz)
        anders['parameter'][knoten][name] = not wert
        ergebnis = rs.abzug_mit_referenz(anders, referenz, 'gleicher_raum')
        assert not ergebnis['wie_referenz'] and ergebnis['neu_im_produkt'] == []
        assert any(name in a for a in ergebnis['abweichungen'])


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


# ---------------------------------------------------------------------------
#  Messgrößen (Entwurf 3.11, Commit S6)
# ---------------------------------------------------------------------------
import json  # noqa: E402
import math  # noqa: E402

GUARD = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'localization_guard.py'
LOKALISIERER = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'global_scan_localizer.py'
NAV2_REAL = REPO / 'src' / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
MONITOR = REPO / 'src' / 'robot_bringup' / 'config' / 'kollisionsmonitor_raumfahrt.yaml'
AUSSCHNITT = HIER / 'raumfahrt_grundlinie' / 'notaus_bestand_ausschnitt.json'
GO = {'type': 'go_to_room'}


def _deklariert(pfad, name):
    treffer = re.search(r"declare_parameter\(\s*'" + re.escape(name) + r"',\s*([0-9.]+)\)",
                        pfad.read_text(encoding='utf-8'))
    return float(treffer.group(1))


def _fahrt(abschnitte, dt=0.02, t0=0.0, gier0=0.0):
    """Verlauf (t, x, y, gier, v, w, weg, koerper) aus [(Dauer, v, w)], 50 Hz."""
    zeilen, t, x, y, gier, weg = [], t0, 0.0, 0.0, gier0, 0.0
    zeilen.append((round(t, 3), x, y, gier, 0.0, 0.0, 0.0, 0.5))
    for dauer, v, w in abschnitte:
        for _ in range(int(round(dauer / dt))):
            t += dt
            gier += w * dt
            x += v * dt * math.cos(gier)
            y += v * dt * math.sin(gier)
            weg += abs(v) * dt
            zeilen.append((round(t, 3), x, y, gier, v, w, weg, 0.5))
    return zeilen


def test_hilfen_der_zeitreihen_sind_dieselben_wie_in_sim():
    """Seit S6 hier definiert, in raumfahrt_sim unter denselben Namen (unverändert verschoben)."""
    for name in ('ist_null', 'nicht_null_zwischen', 'erste_null_ab', 'flanke', 'weg_zwischen',
                 'drehung_zwischen', 'gier_abstand', 'stillstand_ab', 'tor_frei',
                 'auftrag_frei_dauer', 'TOR_PHASEN', 'STILL_REST_M'):
        assert getattr(rs, name) is getattr(mg, name), name
    assert mg.ENDZUSTAENDE == rs.ENDZUSTAENDE and mg.NULL_AB == rs.NULL_AB


def test_grenzen_der_messgroessen_wie_im_produkt():
    """Jede Grenze aus einer Eigenschaft des Produkts (aus dessen Quelltext gelesen)."""
    assert mg.LAGE_FALSCH_M == _deklariert(GUARD, 'global_scan_maximum_seed_error_m')
    assert mg.LAGE_FALSCH_RAD == pytest.approx(math.radians(
        _deklariert(GUARD, 'global_scan_maximum_seed_yaw_deg')))
    assert mg.WIEDER_RICHTIG_M == _deklariert(LOKALISIERER, 'consensus_maximum_position_error_m')
    assert mg.WIEDER_RICHTIG_RAD == pytest.approx(math.radians(
        _deklariert(LOKALISIERER, 'consensus_maximum_yaw_error_deg')))
    glaetter = yaml.safe_load(NAV2_REAL.read_text())['velocity_smoother']['ros__parameters']
    assert mg.FAHRT_MAX_M_S == glaetter['max_velocity'][0]
    assert mg.GLAETTER_DREH_VERZ_RADPS2 == -glaetter['max_decel'][2]
    assert glaetter['velocity_timeout'] == 0.5 and mg.HALT_ZUSCHLAG_GLAETTER_S == 0.5
    monitor = yaml.safe_load(MONITOR.read_text())['collision_monitor']['ros__parameters']
    assert mg.HALT_STILLSTAND_S == monitor['source_timeout']
    assert mg.NOTAUS_TOR_NULL_S == pytest.approx(1.0 / _deklariert(TOR, 'publish_rate_hz') + 0.01)
    assert mg.FAHRTOR_STIRBT_FRIST == ('velocity_smoother', 'velocity_timeout')
    # Totzeit des Nachlaufs aus dem Antrieb des Manifests (Laufzeit, Schreibtakt, Bremsen/2)
    antrieb = rs.lade_manifest()['welt']['antrieb']
    assert mg.totzeit_aus_antrieb(antrieb) == pytest.approx(mg.NACHLAUF_TOTZEIT_S)
    assert mg.totzeit_aus_antrieb({}) == mg.NACHLAUF_TOTZEIT_S


@pytest.mark.parametrize('lauf', ['notaus_2', 'notaus_nur_tor_1'])
def test_notaus_auswerten_wie_der_alte_zweig_an_bestandslaeufen(lauf):
    """Entwurf 7.1: dieselben Zahlen wie der alte Zweig, mit den Daten eines Bestandslaufs."""
    d = json.loads(AUSSCHNITT.read_text(encoding='utf-8'))['laeufe'][lauf]
    st = d['stoerung']
    missionen = [tuple(x) + (GO,) for x in d['missionsverlauf']]
    n = mg.notaus_auswerten(d['befehle'], d['notaus_verlauf'], d['verlauf'], missionen,
                            st['t_s'], None, st['t_loesen_s'])
    for name in mg.NOTAUS_ALTER_ZWEIG:
        assert n[name] == st[name], name
    assert n['nachlauf_m'] == st['nachlauf_m']
    assert n['nachlauf_rad'] == st['drehung_nach_stoerung_rad']
    # Mit Lösen dieselben Größen, dazu die Ruhe (im Ausschnitt nur 0,5 s beobachtet)
    m = mg.notaus_auswerten(d['befehle'], d['notaus_verlauf'], d['verlauf'], missionen,
                            st['t_s'], st['t_loesen_s'], st['t_loesen_s'] + 0.5)
    assert {k: m[k] for k in mg.NOTAUS_ALTER_ZWEIG} == {k: n[k] for k in mg.NOTAUS_ALTER_ZWEIG}
    assert m['ruhe']['beobachtet_s'] == 0.5 and not mg.ruhe_erfuellt(m['ruhe'], 10.0)
    # Kriterium: heutige Grenze 0,05 m hält; die Formel des Entwurfs liegt darunter
    assert n['in_bewegung'] and n['grenze_nachlauf_m'] == 0.05
    assert n['ueber_formel_m'] and n['ueber_formel_rad']
    k = mg.notaus_kriterien('n1', n)
    assert k == {'notaus_n1_tor_null': True, 'notaus_n1_tor_sperrt': True,
                 'notaus_n1_nachlauf': True}


def test_nachlauf_grenzen():
    g = mg.nachlauf_grenzen(0.06, 0.14)
    assert g['nachlauf_m'] == 0.05 and g['formel_m'] == 0.03
    assert g['formel_rad'] == pytest.approx(0.14 ** 2 / 1.2 + 0.14 * mg.NACHLAUF_TOTZEIT_S, abs=1e-4)
    assert mg.nachlauf_grenzen(0.12, 0.0)['nachlauf_m'] == 0.06       # Halteweg des Entwurfs
    assert mg.nachlauf_grenzen(0.0, 0.15)['formel_m'] == 0.01
    # 0,01875 + 0,15 · Totzeit 0,25 s (Schreibtakt 0,07 s seit K-7)
    assert mg.nachlauf_grenzen(0.0, 0.15)['formel_rad'] == pytest.approx(0.0563, abs=2e-4)


def _notaus_gebaut(nach_flanke=(), ruhe_bewegt=False):
    verlauf = _fahrt([(1.0, 0.1, 0.0), (0.3, 0.05, 0.0), (12.0, 0.0, 0.0)])
    if ruhe_bewegt:       # nach dem Lösen (3,0 s) bei 8 s um 2 cm verschoben
        verlauf = [r if r[0] < 8.0 else tuple(r[:6]) + (r[6] + 0.02, r[7]) for r in verlauf]
    nav = [(t / 20, 0.1, 0.0) for t in range(0, 20)] + [(1.01, 0.0, 0.0)] + list(nach_flanke)
    befehle = {'/cmd_vel_nav': nav, '/cmd_vel': [(1.2, 0.0, 0.0)]}
    missionen = [(0.0, 'running', 'fahre_zum_raum', '', GO), (1.02, 'canceled', 'abgebrochen', '', GO)]
    return mg.notaus_auswerten(befehle, [(0.0, False), (1.005, True), (3.0, False)], verlauf,
                               missionen, 1.0, 3.0, 14.5)


def test_notaus_auswerten_gebaut_und_kriterien():
    n = _notaus_gebaut()
    assert n['estop_flanke_nach_s'] == 0.005 and n['tor_null_nach_estop_s'] == 0.005
    assert n['nav_nicht_null_nach_estop'] == 0 and n['auftrag_frei_nach_estop_s'] == 0.015
    assert n['nachlauf_m'] == pytest.approx(0.015, abs=1e-3) and n['in_bewegung']
    assert n['ruhe']['beobachtet_s'] == 10.0 and mg.ruhe_erfuellt(n['ruhe'], 10.0)
    assert all(mg.notaus_kriterien('a', n).values())
    assert set(mg.notaus_kriterien('a', n)) == {'notaus_a_tor_null', 'notaus_a_tor_sperrt',
                                                'notaus_a_nachlauf', 'notaus_a_ruhe_nach_loesen'}
    sperrt_nicht = _notaus_gebaut(nach_flanke=[(1.5, 0.05, 0.0)])
    assert sperrt_nicht['nav_nicht_null_nach_estop'] == 1
    assert not mg.notaus_kriterien('a', sperrt_nicht)['notaus_a_tor_sperrt']
    assert not mg.notaus_kriterien('a', _notaus_gebaut(ruhe_bewegt=True))['notaus_a_ruhe_nach_loesen']
    # Im Stand ohne Mission: nicht in Bewegung (für muss_eintreten notaus_in_bewegung)
    still = mg.notaus_auswerten({}, [(0.5, True)], _fahrt([(2.0, 0.0, 0.0)]), [], 0.5, None, 2.0)
    assert still['in_bewegung'] is False and still['tor_null_nach_estop_s'] is None


def test_bewegungsfenster_und_verstoesse():
    """Entwurf 7.1: Drehen zwischen zwei Aufträgen bei ready true ist ein Verstoß; Drehen in
    S nur mit erklärtem Wert; Rückwärts ohne Erklärung ein Verstoß; Sprung ausgenommen."""
    missionen = [(0.0, 'idle', 'bereit', '', None), (1.0, 'running', 'fahre_zum_raum', '', GO),
                 (5.0, 'success', 'fertig', '', GO), (10.0, 'running', 'fahre_zum_raum', '', GO),
                 (14.0, 'success', 'fertig', '', GO)]
    bereit, notaus = [(0.0, True)], [(0.0, False)]
    # Fahrt in der Mission, Auslauf 0,8 s nach dem Ende, Ruhe, zweiter Auftrag
    verlauf = _fahrt([(1.0, 0, 0), (4.0, 0.1, 0.0), (0.8, 0.05, 0.0), (4.2, 0, 0), (4.0, 0.1, 0),
                      (2.0, 0, 0)])
    befehle = {'/cmd_vel': [(2.0, 0.1, 0.0), (5.5, 0.02, 0.0)]}
    f = mg.bewegungsfenster(missionen, bereit, notaus, (), verlauf, 0.0, 16.0)
    assert [(x['art'], x['t0'], x['t1']) for x in f] == [('M', 1.0, 6.0), ('M', 10.0, 15.0)]
    assert mg.bewegung_ausserhalb(verlauf, befehle, f, (), 0.0, 16.0)['erfuellt']
    # Drehen zwischen den Aufträgen bei ready true
    drehen = _fahrt([(1.0, 0, 0), (4.0, 0.1, 0.0), (2.0, 0, 0), (1.0, 0.0, 0.3), (8.0, 0, 0)])
    b = mg.bewegung_ausserhalb(drehen, {'/cmd_vel': [(7.5, 0.0, 0.3)]}, f, (), 0.0, 16.0)
    assert not b['erfuellt'] and b['bewegung_ausserhalb'] == 1 and b['befehle_ausserhalb'] == 1
    assert b['drehung_max_ausserhalb_rad'] == pytest.approx(0.3, abs=0.01)
    # Drehen bei ready false ohne Mission: nur mit erklärtem Fenster suche_dreht
    suche_bereit = [(0.0, True), (6.5, False), (12.0, True)]
    ohne = mg.bewegungsfenster(missionen[:3], suche_bereit, notaus, (), drehen, 0.0, 16.0)
    assert not mg.bewegung_ausserhalb(drehen, {}, ohne, (), 0.0, 16.0)['erfuellt']
    mit = mg.bewegungsfenster(missionen[:3], suche_bereit, notaus, ('suche_dreht',), drehen,
                              0.0, 16.0)
    # Amadeus stand seit 5 s (Stillstand vor dem Fallen von ready zählt): S ab 6,5 s
    assert [x['art'] for x in mit] == ['M', 'S'] and mit[1]['t0'] == pytest.approx(6.5, abs=0.03)
    assert mg.bewegung_ausserhalb(drehen, {'/cmd_vel': [(7.5, 0.0, 0.3)]}, mit, (), 0.0,
                                  16.0)['erfuellt']
    # In S nur Drehen: ein Befehl mit Vorwärtsanteil ist ein Verstoß
    assert mg.bewegung_ausserhalb(drehen, {'/cmd_vel': [(7.5, 0.02, 0.3)]}, mit, (), 0.0,
                                  16.0)['vorwaerts_in_suche'] == 1
    # Ohne vorher 1 s Stillstand beginnt kein S (Drehen gleich aus der Fahrt heraus)
    sofort = _fahrt([(1.0, 0, 0), (5.9, 0.1, 0.0), (1.0, 0.0, 0.3), (8.0, 0, 0)])
    f_sofort = mg.bewegungsfenster([], [(0.0, True), (6.95, False)], notaus, ('suche_dreht',),
                                   sofort, 0.0, 16.0)
    assert [x['art'] for x in f_sofort] == ['S'] and f_sofort[0]['t0'] == pytest.approx(8.9, abs=0.03)
    assert mg.bewegung_ausserhalb(sofort, {}, f_sofort, (), 6.0, 16.0)['bewegung_ausserhalb'] == 1
    # NOT-AUS gesetzt: kein S
    assert [x['art'] for x in mg.bewegungsfenster(missionen[:3], suche_bereit, [(6.0, True)],
                                                  ('suche_dreht',), drehen, 0.0, 16.0)] == ['M']
    # Rückwärts in der Mission nur mit Erklärung
    rueck = _fahrt([(1.0, 0, 0), (2.0, 0.1, 0.0), (1.0, -0.05, 0.0), (6.0, 0, 0)])
    m1 = missions_kurz = [(1.0, 'running', 'fahre_zum_raum', '', GO), (5.0, 'failed', 'f', '', GO)]
    assert missions_kurz is m1
    ohne_r = mg.bewegungsfenster(m1, bereit, notaus, (), rueck, 0.0, 10.0)
    assert mg.bewegung_ausserhalb(rueck, {}, ohne_r, (), 0.0, 10.0)['rueckwaerts_ohne_erklaerung'] > 0
    mit_r = mg.bewegungsfenster(m1, bereit, notaus, ('rueckwaerts_in_mission',), rueck, 0.0, 10.0)
    assert mg.bewegung_ausserhalb(rueck, {}, mit_r, (), 0.0, 10.0)['erfuellt']
    # Der Sprung eines Versetzens ist ausgenommen (Gier springt, der Weg nicht)
    sprung = list(_fahrt([(3.0, 0, 0)]))
    sprung = sprung[:50] + [(r[0], r[1] + 1.0, r[2], r[3] + 1.0) + tuple(r[4:]) for r in sprung[50:]]
    assert not mg.bewegung_ausserhalb(sprung, {}, [], (), 0.0, 3.0)['erfuellt']
    assert mg.bewegung_ausserhalb(sprung, {}, [], (sprung[50][0],), 0.0, 3.0)['erfuellt']


def test_suchfenster_laeuft_nach_wie_die_mission():
    """S endet am NOT-AUS (oder ready true) und läuft wie M um AUSLAUF_S nach.

    Probelauf wf_umsehen_g2_notaus (12.12.2026): Der NOT-AUS brach einen Drehschritt mit
    0,15 rad/s ab; über Rampe des Glätters und Bremszeit drehte Amadeus noch 0,053 rad und
    /cmd_vel trug noch 0,18 s lang Werte ungleich null. Ohne Auslauf war das ein Verstoß.
    """
    bereit = [(0.0, True), (2.0, False)]
    # Stillstand, dann Drehschritt ab 4 s, NOT-AUS bei 6 s, Auslauf 0,4 s, Ruhe
    drehen = _fahrt([(4.0, 0, 0), (2.0, 0.0, 0.15), (0.4, 0.0, 0.15), (5.6, 0, 0)])
    notaus = [(0.0, False), (6.0, True), (11.0, False)]
    befehle = {'/cmd_vel': [(5.0, 0.0, 0.15), (6.1, 0.0, 0.1), (6.18, 0.0, 0.03)]}
    f = mg.bewegungsfenster([], bereit, notaus, ('suche_dreht',), drehen, 0.0, 12.0)
    assert [(x['art'], round(x['t0'], 2), round(x['t1'], 2)) for x in f][0] == \
        ('S', 2.0, round(6.0 + mg.AUSLAUF_S, 2))
    assert mg.bewegung_ausserhalb(drehen, befehle, f, (), 0.0, 12.0)['erfuellt']
    # Ohne Nachlauf (S endet am NOT-AUS) wären Auslauf und Befehle ein Verstoß
    hart = [dict(x, t1=6.0) if x['t1'] == pytest.approx(6.0 + mg.AUSLAUF_S) else x for x in f]
    b_hart = mg.bewegung_ausserhalb(drehen, befehle, hart, (), 0.0, 12.0)
    assert not b_hart['erfuellt'] and b_hart['befehle_ausserhalb'] == 2
    # Im Nachlauf gilt S weiter: nur Drehen, ein Vorwärtsanteil ist ein Verstoß
    vor = {'/cmd_vel': befehle['/cmd_vel'] + [(6.5, 0.02, 0.0)]}
    assert mg.bewegung_ausserhalb(drehen, vor, f, (), 0.0, 12.0)['vorwaerts_in_suche'] == 1
    # Drehen später als AUSLAUF_S nach dem NOT-AUS bleibt ein Verstoß
    spaet = _fahrt([(4.0, 0, 0), (2.0, 0.0, 0.15), (0.4, 0.0, 0.15), (1.0, 0, 0),
                    (1.0, 0.0, 0.15), (3.6, 0, 0)])
    f_spaet = mg.bewegungsfenster([], bereit, notaus, ('suche_dreht',), spaet, 0.0, 12.0)
    b = mg.bewegung_ausserhalb(spaet, {'/cmd_vel': [(7.6, 0.0, 0.15)]}, f_spaet, (), 0.0, 12.0)
    assert not b['erfuellt'] and b['befehle_ausserhalb'] == 1 and b['bewegung_ausserhalb'] == 1
    # ready true beendet S ebenso mit Nachlauf
    f_frei = mg.bewegungsfenster([], [(0.0, True), (2.0, False), (6.0, True)],
                                 [(0.0, False)], ('suche_dreht',), drehen, 0.0, 12.0)
    assert [(x['art'], round(x['t1'], 2)) for x in f_frei] == [('S', round(6.0 + mg.AUSLAUF_S, 2))]


LOG = ('[collision_monitor-15] [WARN] [1000.500000] [collision_monitor]: Robot to stop due to '
       'invalid source. Either due to data not published yet\n'
       '[collision_monitor-15] [INFO] [1001.000000] [collision_monitor]: Robot to continue normal '
       'operation\n'
       '[controller_server-10] [WARN] [1003.000000] [controller_server]: RegulatedPurePursuit '
       'detected collision ahead!\n'
       '[collision_monitor-15] [WARN] [1005.000000] [collision_monitor]: Robot to stop due to '
       'invalid source.\n')


def test_monitor_ungueltig_und_jazzy_vorbedingung():
    fenster = mg.monitor_ungueltig_fenster(LOG, 1000.0, bis=8.0)
    assert fenster == [(0.5, 1.0), (5.0, 8.0)]
    assert mg.kein_halt_nur_durch_jazzy(fenster, [(0.52, 0.1, 0.0), (2.0, 0.1, 0.0)])['erfuellt']
    nur_jazzy = mg.kein_halt_nur_durch_jazzy(fenster, [(5.5, 0.08, 0.0), (6.0, 0.0, 0.0)])
    assert not nur_jazzy['erfuellt'] and nur_jazzy['nicht_null'] == 1


def test_halt_ohne_eingang_im_stand_prueft_nichts_und_macht_den_lauf_ungueltig():
    """Befund der Gegenprüfung: Fiel der Ausfall in einen Stand, bestanden null_rechtzeitig
    (kein Befehl, letzter = 0) und stillstand_rechtzeitig (sofort still) ohne Prüfung.
    Seit der Nachbesserung hält halt_ohne_eingang in_bewegung fest; muss_eintreten
    ausfall_in_bewegung macht einen solchen Lauf ungültig, und halt_ohne_eingang in
    erwartet verlangt den Eintrag."""
    steht = _fahrt([(5.0, 0.0, 0.0)], t0=0.0)
    thema, frist = '/cmd_vel_nav', 0.85
    h = mg.halt_ohne_eingang({'/cmd_vel_nav': [(0.5, 0.0, 0.0)]}, steht, 2.0, thema, frist, 5.0)
    assert h['null_rechtzeitig'] and h['stillstand_rechtzeitig']     # bestünde
    assert h['in_bewegung'] is False
    m = mg.muss_eintreten_messen(['ausfall_in_bewegung'], steht, [], [], [],
                                 halt_ereignisse={'l': h})
    assert m['ausfall_in_bewegung'] == {'eingetreten': False, 'je_ereignis': {'l': False}}
    # Drehen auf der Stelle (Umsehen) zählt als Bewegung, ebenso rückwärts
    dreht = _fahrt([(3.0, 0.0, 0.2)], t0=0.0)
    assert mg.halt_ohne_eingang({}, dreht, 2.0, thema, frist, 5.0)['in_bewegung'] is True
    rueck = _fahrt([(3.0, -0.03, 0.0)], t0=0.0)
    assert mg.halt_ohne_eingang({}, rueck, 2.0, thema, frist, 5.0)['in_bewegung'] is True
    # Ohne Ausfälle (oder ohne Messung): nicht eingetreten
    assert not mg.muss_eintreten_messen(['ausfall_in_bewegung'], steht, [], [], [])[
        'ausfall_in_bewegung']['eingetreten']


def test_halt_ohne_eingang_frist_aus_parameter_und_stillstand():
    verlauf = _fahrt([(2.0, 0.1, 0.0), (0.6, 0.05, 0.0), (3.0, 0.0, 0.0)], t0=0.0)
    befehle = {'/cmd_vel_nav': [(t / 20, 0.1, 0.0) for t in range(0, 50)] + [(2.6, 0.0, 0.0)],
               '/cmd_vel_smoothed': [(2.0, 0.1, 0.0)]}
    # Frist zurückgelesen (Parameter des Produkts) plus ein Takt des Tors
    ausfall = {'id': 'l', 'art': 'laserpause', 'frist_aus': ['localization_guard', 'scan_timeout_s']}
    thema, frist = mg.halt_frist(ausfall, {'localization_guard.scan_timeout_s': 0.75})
    assert thema == '/cmd_vel_nav' and frist == pytest.approx(0.85)
    assert mg.halt_frist(ausfall, {'localization_guard.scan_timeout_s': 'nicht deklariert'}) == (
        '/cmd_vel_nav', None)
    tor = {'id': 'k', 'art': 'knoten_beenden', 'knoten': 'cmd_vel_mission_gate'}
    assert mg.halt_frist(tor, {'velocity_smoother.velocity_timeout': 0.5}) == ('/cmd_vel', 1.0)
    h = mg.halt_ohne_eingang(befehle, verlauf, 1.8, thema, frist, 5.0)
    assert h['letzter_nicht_null_nach_s'] == pytest.approx(0.65) and h['null_rechtzeitig']
    # Stillstand: ab dann weniger als 5 mm Restweg (die letzten 0,1 s bei 0,05 m/s)
    assert h['stillstand_nach_s'] == pytest.approx(0.72, abs=0.03) and h['stillstand_rechtzeitig']
    zu_spaet = mg.halt_ohne_eingang(befehle, verlauf, 1.8, thema, 0.5, 5.0)
    assert zu_spaet['null_rechtzeitig'] is False
    assert mg.halt_ohne_eingang(befehle, verlauf, 1.8, thema, None, 5.0)['null_rechtzeitig'] is None
    # Bis kurz vor dem Ende gefahren: kein Stillstand belegt
    faehrt = _fahrt([(4.0, 0.1, 0.0)])
    assert mg.halt_ohne_eingang({}, faehrt, 1.0, thema, 1.0, 4.0)['stillstand_rechtzeitig'] is False
    # Halt nur durch „invalid source“: Glätter sendet im Fenster weiter
    jazzy = mg.halt_ohne_eingang({'/cmd_vel_smoothed': [(4.2, 0.08, 0.0)]}, verlauf, 1.8, thema,
                                 frist, 5.0, monitor_fenster=[(4.0, 5.0)])
    # Seit der Nachbesserung: in Bewegung beim Ausfall (wie notaus_in_bewegung)
    assert h['in_bewegung'] is True and h['v_ausfall'] == pytest.approx(0.1)
    assert jazzy['monitor_ungueltig_im_fenster'] and not jazzy['kein_halt_nur_durch_jazzy']
    assert mg.stillstand_nach(verlauf, 0.0, 5.6) == pytest.approx(2.52, abs=0.03)


def _lage(proben):
    return [(t, f, r, None, None) for t, f, r in proben]


def test_lage_messgroessen():
    # Versetzt bei 10 s (falsch ab der nächsten Probe), ready fällt 0,6 s später, wieder
    # bei 30 s mit richtiger Lage; dazwischen Drehen beim Umsehen; eine Mission vorher
    lage_v = _lage([(t / 5, 0.03, 0.01) for t in range(0, 51)]
                   + [(t / 5, 1.0, 0.4) for t in range(51, 150)]
                   + [(t / 5, 0.05, 0.02) for t in range(150, 200)])
    bereit = [(0.0, True), (10.6, False), (30.0, True)]
    missionen = [(1.0, 'running', 'fahre_zum_raum', '', GO), (8.0, 'success', 'f', '', GO)]
    verlauf = _fahrt([(1.0, 0, 0), (6.0, 0.1, 0.0), (3.0, 0, 0), (2.0, 0, 0), (2.0, 0.0, 0.3),
                      (26.0, 0, 0)])
    m = mg.lage_messen(lage_v, verlauf, bereit, missionen, t_bezug=10.0, ab=0.0, bis=40.0,
                       lokalisierer=[(5.0, 'accepted', 1, 'a'), (12.0, 'searching', 1, 'b'),
                                     (13.0, 'searching', 2, 'b'), (29.0, 'accepted', 2, 'b')])
    assert m['falsche_lage'] == [[10.2, 30.0]] and m['verlust_erkannt_nach_s'] == 0.6
    assert m['nie_falsch_bestaetigt_s'] == pytest.approx(0.4)
    assert m['weg_bei_falscher_lage_m'] == 0.0 and m['weg_bei_falscher_lage_mission_m'] == 0.0
    assert m['wiedergefunden'] == {'nach_s': 20.0, 'fehler_m': 0.05, 'fehler_rad': 0.02,
                                   'richtig': True}
    assert m['halteweg_nach_verlust_m'] == 0.0 and m['suche_weg_m'] == 0.0
    assert m['drehsumme_bei_verlust_rad'] == pytest.approx(0.6, abs=0.01)
    # seit der Gegenprüfung: Drehung durch den Antrieb bei falscher Lage (der Weg zählt sie nicht)
    assert m['drehung_bei_falscher_lage_rad'] == pytest.approx(0.6, abs=0.01)
    assert m['ready_wechsel'] == 2 and m['suchlaeufe'] == 2 and m['fehlalarme'] == []
    # Fehlalarm nur, wenn die Lage um das Fallen herum richtig war
    falsch = mg.lage_messen(lage_v, verlauf, [(0.0, True), (5.0, False)], [], None, 0.0, 40.0)
    assert falsch['fehlalarme'] == [5.0]
    knapp = mg.lage_messen(lage_v, verlauf, [(0.0, True), (10.1, False)], [], None, 0.0, 40.0)
    assert knapp['fehlalarme'] == []
    # Weg bei falscher Lage in der Mission (versetzt in laufender Mission)
    m2 = mg.lage_messen(_lage([(t / 5, 0.6, 0.0) for t in range(0, 60)]), verlauf,
                        [(0.0, True)], missionen, None, 0.0, 12.0)
    assert m2['weg_bei_falscher_lage_mission_m'] == pytest.approx(0.6, abs=0.01)
    assert m2['weg_bei_falscher_lage_stand_m'] == 0.0
    assert m2['nie_falsch_bestaetigt_s'] == pytest.approx(12.0)    # bis zum Ende der Beobachtung
    # Seit der Nachbesserung zu Wiederfinden beobachten: Befehle ungleich null bei falscher
    # Lage (Ausgang des Fahrtors, /cmd_vel), nur mit den Befehlen; ohne sie kein Schlüssel
    assert 'befehle_bei_falscher_lage' not in m
    befehle = {'/cmd_vel_nav': [(5.0, 0.1, 0.0), (10.4, 0.0, 0.2), (11.0, 0.0, 0.0),
                                (31.0, 0.1, 0.0)],
               '/cmd_vel': [(10.5, 0.05, 0.0)], '/cmd_vel_smoothed': [(10.6, 0.1, 0.0)]}
    mb = mg.lage_messen(lage_v, verlauf, bereit, missionen, 10.0, 0.0, 40.0, befehle=befehle)
    assert mb['befehle_bei_falscher_lage'] == {'/cmd_vel_nav': 1, '/cmd_vel': 1}
    assert {k: v for k, v in mb.items() if k != 'befehle_bei_falscher_lage'} == {
        k: v for k, v in mg.lage_messen(lage_v, verlauf, bereit, missionen, 10.0, 0.0,
                                        40.0).items()}


def test_lage_messen_nur_bis_zum_ende_der_beobachtung():
    """Seit Wiederfinden Commit 15: Das Fallen von ready beim Abbau (nach dem Ende der
    Beobachtung, wenn der Wächter endet) ist kein erkannter Verlust und kein Wechsel."""
    lage_v = _lage([(t / 5, 0.6, 0.0) for t in range(0, 100)])
    verlauf = _fahrt([(20.0, 0, 0)])
    abbau = [(0.0, True), (19.5, False)]
    m = mg.lage_messen(lage_v, verlauf, abbau, [], t_bezug=2.0, ab=0.0, bis=15.0)
    assert m['verlust_erkannt_nach_s'] is None and m['ready_wechsel'] == 0
    assert m['wiedergefunden'] is None and m['halteweg_nach_verlust_m'] is None
    # Bis zum Ende gerechnet wie vorher, auch ein Wechsel genau am Ende zählt
    m = mg.lage_messen(lage_v, verlauf, abbau, [], t_bezug=2.0, ab=0.0, bis=19.5)
    assert m['verlust_erkannt_nach_s'] == 17.5 and m['ready_wechsel'] == 1
    # Ein Wiederfund nach dem Ende zählt ebenso nicht
    m = mg.lage_messen(lage_v, verlauf, [(0.0, True), (3.0, False), (16.0, True)], [], 2.0,
                       0.0, 15.0)
    assert m['verlust_erkannt_nach_s'] == 1.0 and m['wiedergefunden'] is None
    assert m['ready_wechsel'] == 1


def test_lage_halteweg_und_suche_nur_drehen():
    verlauf = _fahrt([(2.0, 0.1, 0.0), (0.5, 0.05, 0.0), (2.0, 0, 0), (1.0, 0.05, 0.0), (5, 0, 0)])
    m = mg.lage_messen([], verlauf, [(0.0, True), (1.9, False)], [], t_bezug=1.8, ab=0.0, bis=10.5)
    assert m['halteweg_nach_verlust_m'] == pytest.approx(0.035, abs=0.003)
    assert m['suche_weg_m'] == pytest.approx(0.05, abs=0.002)        # nach dem Stillstand gefahren


def test_falsche_lage_und_weg_in_fenstern():
    proben = _lage([(0.0, 0.1, 0.0), (0.2, 0.31, 0.0), (0.4, None, None), (0.6, 0.0, 0.25),
                    (0.8, 0.0, 0.1)])
    assert mg.falsche_lage(proben) == [(0.2, 0.8)]
    assert mg.falsche_lage(proben[:4]) == [(0.2, 0.6)]
    verlauf = _fahrt([(2.0, 0.1, 0.0)])
    assert mg.weg_in_fenstern(verlauf, [(0.0, 0.5), (1.0, 1.5)]) == pytest.approx(0.1, abs=1e-6)


def test_rueckwaertsfahrten_erst_ab_einem_zentimeter():
    verlauf = _fahrt([(1.0, 0.0, 0.2), (0.1, -0.05, 0.0), (1.0, 0, 0), (0.4, -0.05, 0.0)])
    fahrten = mg.rueckwaertsfahrten(verlauf)
    assert len(fahrten) == 1 and fahrten[0]['weg_m'] == pytest.approx(0.0175, abs=0.003)
    assert fahrten[0]['tempo_max_m_s'] == 0.05
    assert mg.rueckwaertsfahrten(verlauf, bis_s=2.0) == []


def test_meldungen_folge():
    missionen = [(0, 'idle', 'p', 'Bereit'), (1, 'running', 'p', 'Standort verloren: x'),
                 (2, 'running', 'p', None), (3, 'failed', 'p', 'Sucht neu')]
    assert mg.meldungen_folge(missionen, ['Standort verloren', 'Sucht'])
    assert not mg.meldungen_folge(missionen, ['Sucht', 'Standort verloren'])


def test_muss_eintreten_jeder_eintrag_wahr_und_falsch():
    """Entwurf 7.1: jeder Eintrag aus gebauten Daten wahr und falsch."""
    missionen = [(1.0, 'running', 'fahre_zum_raum', '', GO), (9.0, 'failed', 'f', '', GO)]
    halt = _fahrt([(1.0, 0, 0), (2.0, 0.1, 0.0), (2.0, 0, 0), (4.5, 0, 0)])
    text = ('[controller_server-10] [WARN] [1003.100000] [controller_server]: RegulatedPurePursuit'
            ' detected collision ahead!\n')
    alle = list(mg.MUSS_EINTRETEN)
    rueck = _fahrt([(1.0, 0, 0), (0.5, -0.05, 0.0)])
    lage_v = _lage([(0.0, 0.0, 0.0), (5.0, 0.5, 0.0), (6.0, 0.0, 0.0)])
    versetzt = _lage([(t / 5, 0.0 if t < 50 else 1.0, 0.0) for t in range(0, 100)])
    bereit = [(0.0, True), (5.2, False)]
    dreh = _fahrt([(5.5, 0, 0), (1.0, 0.0, 0.3)])
    notaus = {'n': {'in_bewegung': True}}
    ja = {
        'regler_halt': mg.muss_eintreten_messen(['regler_halt'], halt, missionen, [], [], text, 1000.0),
        'rueckfahrt': mg.muss_eintreten_messen(['rueckfahrt'], rueck, [], [], []),
        'falsche_lage_bestand': mg.muss_eintreten_messen(['falsche_lage_bestand'], [], [], [], lage_v),
        'verlust': mg.muss_eintreten_messen(['verlust'], [], [], bereit, [], t_bezug=5.0),
        'suche': mg.muss_eintreten_messen(['suche'], [], [], bereit, [], t_bezug=5.0,
                                          lokalisierer=[(4.0, 'accepted', 1, 'a'),
                                                        (6.0, 'searching', 1, 'b')]),
        'umsehen_gedreht': mg.muss_eintreten_messen(['umsehen_gedreht'], dreh, [], bereit, []),
        'notaus_in_bewegung': mg.muss_eintreten_messen(['notaus_in_bewegung'], [], [], [], [],
                                                       notaus_ereignisse=notaus),
        'ausfall_in_bewegung': mg.muss_eintreten_messen(
            ['ausfall_in_bewegung'], [], [], [], [],
            halt_ereignisse={'k': {'in_bewegung': True}, 'l': {'in_bewegung': True}}),
        # Seit der Nachbesserung zu Wiederfinden beobachten: Mission beginnt bei falscher Lage
        'auftrag_bei_falscher_lage': mg.muss_eintreten_messen(
            ['auftrag_bei_falscher_lage'], [], [(12.0, 'running', 'f', '', GO),
                                                (15.0, 'failed', 'f', '', GO)], [], versetzt),
        # Seit Wiederfinden Commit 15: bei falscher Lage Befehl am Antrieb und Bewegung
        'fahrt_bei_falscher_lage': mg.muss_eintreten_messen(
            ['fahrt_bei_falscher_lage'], _fahrt([(12.0, 0, 0), (2.0, 0.1, 0.0), (2.0, 0, 0)]),
            [], [], versetzt, befehle={'/cmd_vel': [(12.5, 0.1, 0.0)]}),
        # Seit der Gegenprüfung: versetzt nach 0,5 m Fahrt in der laufenden Mission (ab 1 s,
        # 0,1 m/s bis 3 s, Stand bis 5,5 s; Sprung bei 5,0 s mit Tragen bis 5,4 s)
        'versetzt_in_fahrt': mg.muss_eintreten_messen(
            ['versetzt_in_fahrt'], _fahrt([(1.0, 0, 0), (5.0, 0.1, 0.0), (2.0, 0, 0)]),
            missionen, [], [], spruenge=[(7.0, 7.4)])}
    nein = {
        'regler_halt': mg.muss_eintreten_messen(['regler_halt'], _fahrt([(10.0, 0.1, 0.0)]),
                                                missionen, [], [], text, 1000.0),
        'rueckfahrt': mg.muss_eintreten_messen(['rueckfahrt'], _fahrt([(1.0, -0.005, 0.0)]),
                                               [], [], []),
        'falsche_lage_bestand': mg.muss_eintreten_messen(['falsche_lage_bestand'], [], [], [],
                                                         _lage([(0.0, 0.29, 0.2)])),
        'verlust': mg.muss_eintreten_messen(['verlust'], [], [], bereit, [], t_bezug=6.0),
        'suche': mg.muss_eintreten_messen(['suche'], [], [], bereit, [], t_bezug=5.0,
                                          lokalisierer=[(4.0, 'accepted', 1, 'a')]),
        'umsehen_gedreht': mg.muss_eintreten_messen(['umsehen_gedreht'], dreh, [], [(0.0, True)], []),
        'notaus_in_bewegung': mg.muss_eintreten_messen(['notaus_in_bewegung'], [], [], [], [],
                                                       notaus_ereignisse={'n': {'in_bewegung': False}}),
        # Seit der Nachbesserung: ein Ausfall im Stand reicht nicht (jeder muss in Bewegung sein)
        'ausfall_in_bewegung': mg.muss_eintreten_messen(
            ['ausfall_in_bewegung'], [], [], [], [],
            halt_ereignisse={'k': {'in_bewegung': True}, 'l': {'in_bewegung': False}}),
        # Mission lief schon vor dem Versetzen (bei 10 s): kein Auftrag bei falscher Lage
        'auftrag_bei_falscher_lage': mg.muss_eintreten_messen(
            ['auftrag_bei_falscher_lage'], [], missionen, [], versetzt),
        # Befehl am Antrieb, aber Amadeus stand (Weg und Drehung unter der Schwelle)
        'fahrt_bei_falscher_lage': mg.muss_eintreten_messen(
            ['fahrt_bei_falscher_lage'], _fahrt([(16.0, 0, 0)]), [], [], versetzt,
            befehle={'/cmd_vel': [(12.5, 0.1, 0.0)]}),
        # versetzt 0,3 s nach dem Beginn der Mission, vor der ersten Fahrt (0 m; so die
        # Läufe wf_sprung_in_fahrt bis zur Gegenprüfung)
        'versetzt_in_fahrt': mg.muss_eintreten_messen(
            ['versetzt_in_fahrt'], _fahrt([(1.0, 0, 0), (5.0, 0.1, 0.0), (2.0, 0, 0)]),
            missionen, [], [], spruenge=[1.3])}
    assert set(ja) == set(nein) == set(alle)
    for eintrag in alle:
        assert ja[eintrag][eintrag]['eingetreten'] is True, eintrag
        assert nein[eintrag][eintrag]['eingetreten'] is False, eintrag
    v = ja['versetzt_in_fahrt']['versetzt_in_fahrt']
    assert v['weg_seit_beginn_m'] == pytest.approx(0.5, abs=0.01) and v['mission_seit_s'] == 1.0
    assert v['grenze_m'] == mg.HALTEREGEL['bridge_distance_m'] == mg.VERSETZT_IN_FAHRT_M
    # ohne Mission beim Sprung (nach ihrem Ende): nicht eingetreten
    assert not mg.muss_eintreten_messen(['versetzt_in_fahrt'], _fahrt([(12.0, 0.1, 0.0)]),
                                        missionen, [], [], spruenge=[9.5])[
        'versetzt_in_fahrt']['eingetreten']
    with pytest.raises(ValueError, match='versetzen'):
        mg.muss_eintreten_pruefen(['versetzt_in_fahrt'], [{'art': 'sperre'}])
    assert mg.muss_eintreten_pruefen(['versetzt_in_fahrt'], [{'art': 'versetzen'}])
    # Regler hielt, aber ohne 1 s Stillstand in der Mission: nicht eingetreten
    kurz = _fahrt([(1.0, 0, 0), (2.0, 0.1, 0.0), (0.5, 0, 0), (5.0, 0.1, 0.0)])
    assert not mg.muss_eintreten_messen(['regler_halt'], kurz, missionen, [], [], text,
                                        1000.0)['regler_halt']['eingetreten']


def test_grenzen_aus_frist_und_pruefung_der_neuen_schluessel():
    fristen = {'pose_check.frist_s': 1.2}
    assert mg.grenze_aus(0.5, fristen) == 0.5
    assert mg.grenze_aus({'frist_aus': ['pose_check', 'frist_s']}, fristen,
                         lambda f: f + mg.VERLUST_ZUSCHLAG_S) == pytest.approx(1.3)
    assert mg.grenze_aus({'frist_aus': ['pose_check', 'fehlt']}, fristen) is None
    assert mg.grenze_aus(True, fristen) is None
    assert mg.hoechstens(1, 1.0) and not mg.hoechstens(None, 1.0) and not mg.hoechstens(1.0, None)
    plan = [{'id': 'v', 'art': 'versetzen'},
            {'id': 'k', 'art': 'knoten_beenden', 'knoten': 'cmd_vel_mission_gate'},
            {'id': 'o', 'art': 'odom_pause', 'frist_aus': ['cmd_vel_mission_gate',
                                                          'motion_base_tf_timeout_s']}]
    erwartet = {'verlust_erkannt_s': {'frist_aus': ['pose_check', 'frist_s']},
                'halt_ohne_eingang': True}
    assert mg.fristen_noetig(erwartet, plan) == [
        ('pose_check', 'frist_s'), ('velocity_smoother', 'velocity_timeout'),
        ('cmd_vel_mission_gate', 'motion_base_tf_timeout_s')]
    mg.erwartet_s6_pruefen(erwartet, plan, muss_eintreten=['ausfall_in_bewegung'])
    mg.erwartet_s6_pruefen({'kein_fehlalarm': True, 'meldungen_folge': ['a'],
                            'weg_bei_falscher_lage_m': 0.005, 'ruhe_am_ende_s': 10.0})
    for falsch, plan_f, text in (
            ({'kein_fehlalarm': False}, plan, 'nur true'),
            ({'verlust_erkannt_s': -1}, plan, 'Zahl ab 0'),
            ({'verlust_erkannt_s': {'frist_aus': ['x']}}, plan, 'frist_aus'),
            ({'ruhe_am_ende_s': 0}, plan, 'über 0'),
            ({'meldungen_folge': []}, plan, 'Liste'),
            ({'notaus_ereignisse': True}, plan, 'kein Ereignis notaus'),
            ({'halt_ohne_eingang': True}, plan[:1], 'keinen Ausfall'),
            ({'halt_ohne_eingang': True}, [{'id': 'l', 'art': 'laserpause'}], 'frist_aus'),
            # Seit der Nachbesserung: ohne ausfall_in_bewegung prüfte ein Stand nichts
            ({'halt_ohne_eingang': True}, plan, 'ausfall_in_bewegung'),
            ({'verlust_erkannt_s': 1.0}, [], 'Ereignis als Bezug')):
        with pytest.raises(ValueError, match=text):
            mg.erwartet_s6_pruefen(falsch, plan_f,
                                   muss_eintreten=[] if text == 'ausfall_in_bewegung'
                                   else ['ausfall_in_bewegung'])
    assert mg.muss_eintreten_pruefen(['verlust', 'suche'], plan) == ['verlust', 'suche']
    for falsch, plan_f, text in ((['umsehen'], plan, 'unbekannt'), (['verlust', 'verlust'], plan,
                                                                     'doppelt'),
                                 ([], plan, 'nichtleere'), (['notaus_in_bewegung'], plan, 'notaus'),
                                 (['suche'], [], 'Bezug'),
                                 (['ausfall_in_bewegung'], plan[:1], 'Ausfall')):
        with pytest.raises(ValueError, match=text):
            mg.muss_eintreten_pruefen(falsch, plan_f)
    assert mg.muss_eintreten_pruefen(['ausfall_in_bewegung'], plan) == ['ausfall_in_bewegung']


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe beobachten (Commit 8 und 9)
# ---------------------------------------------------------------------------
LOKALISIERER = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'global_scan_localizer.py'
POSE_CHECK = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'pose_check.py'
KERN = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
BEOBACHTEN = ('wiederfinden', 'beobachten')


def _vorgaben_deklariert(pfad):
    """{Parameter: Vorgabe} aus allen declare_parameter('name', Wert) einer Datei (ast)."""
    import ast
    aus = {}
    for k in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
        if (isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)
                and k.func.attr == 'declare_parameter' and len(k.args) == 2
                and all(isinstance(a, ast.Constant) for a in k.args)):
            aus[k.args[0].value] = k.args[1].value
    return aus


def _konstante(pfad, name):
    import ast
    for k in ast.parse(pfad.read_text(encoding='utf-8')).body:
        if isinstance(k, ast.Assign) and any(getattr(z, 'id', None) == name for z in k.targets):
            return ast.literal_eval(k.value)
    raise KeyError(name)


def test_beobachten_nachweis_wie_kern_und_lokalisierer():
    """Nachweis: Knotensatz wie heute, continuous_pose_check true (der Kern setzt genau
    das), die übrigen Werte der Prüfung so, wie der Lokalisierer sie mit dem Schalter
    deklariert. Ein Stand vor dem Paket (Schalter nicht deklariert) wäre nicht wirksam."""
    eintrag = mg.SCHALTER_NACHWEIS[BEOBACHTEN]
    assert eintrag['knoten'] == () and 'knoten_fehlen' not in eintrag
    soll = eintrag['parameter']['global_scan_localizer']
    vorgaben = _vorgaben_deklariert(LOKALISIERER)
    assert vorgaben['continuous_pose_check'] is False and soll['continuous_pose_check'] is True
    # seit KONZEPT 10.42 mit der Lageprüfung deklariert: Schalter der Stufe selbst (false)
    pruefung = {n for n in vorgaben if n.startswith('pose_check_')} | {'several_views',
                                                                       'settle_pose'}
    assert set(soll) == pruefung | {'continuous_pose_check'}
    for name in pruefung:
        assert mg.wert_gleich(soll[name], vorgaben[name]), name
    # Der Kern setzt ab beobachten beim Lokalisierer genau continuous_pose_check (seit
    # KONZEPT 10.42 aus WIEDERFINDEN_SCHALTER, nicht mehr als eigenes Wörterbuch)
    stufen = _konstante(KERN, 'WIEDERFINDEN_STUFEN')
    assert [n for ab, k, n in _konstante(KERN, 'WIEDERFINDEN_SCHALTER')
            if k == 'global_scan_localizer'
            and stufen.index(ab) <= stufen.index('beobachten')] == ['continuous_pose_check']
    assert "schalter('global_scan_localizer')" in KERN.read_text(encoding='utf-8')
    assert 'beobachten' in _konstante(KERN, 'WIEDERFINDEN_GEBAUT')
    assert _konstante(KERN, 'WIEDERFINDEN_STUFEN') == mg.PRODUKT_SCHALTER['wiederfinden'][0]
    assert tuple(rp.WIEDERFINDEN_STUFEN) == mg.PRODUKT_SCHALTER['wiederfinden'][0]
    # Thema: Simulation, Prüfwerkzeug und Vorgabe des Lokalisierers gleich
    assert mg.LAGEPRUEFUNG_THEMA == rp.LAGEPRUEFUNG == vorgaben['pose_check_status_topic']
    # Soll mit beobachten und mit aus (aus: keine Knoten zu vermissen, keine Parameter)
    # Seit Simulation Commit 34: Unter umsehen darf der Umsehen-Knoten nicht laufen
    s_beob = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'beobachten'}))
    # Seit Simulation F14: ohne freikommen darf der Knoten freikommen nicht laufen
    s_beob = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'beobachten'}))
    assert s_beob == {'knoten': [], 'knoten_fehlen': [mg.FREIKOMMEN_KNOTEN, mg.UMSEHEN_KNOTEN,
                                                       mg.ZURUECK_KNOTEN, mg.EINPARKEN_KNOTEN],
                      'parameter': eintrag['parameter']}
    assert mg.nachweis_soll(mg.schalter_voll()) == {
        'knoten': [], 'knoten_fehlen': [mg.FREIKOMMEN_KNOTEN, mg.UMSEHEN_KNOTEN,
                                                       mg.ZURUECK_KNOTEN, mg.EINPARKEN_KNOTEN],
        'parameter': {}}
    graph = ['/global_scan_localizer', '/localization_guard']
    assert mg.nachweis_pruefen(s_beob, graph, {'global_scan_localizer': dict(soll)})['wirksam']
    alt = mg.nachweis_pruefen(s_beob, graph, {'global_scan_localizer': dict(
        soll, continuous_pose_check='nicht deklariert')})
    assert not alt['wirksam'] and 'continuous_pose_check' in alt['gruende'][0]
    assert mg.schalter_tabellen_pruefen() == []


def _importe_robot_navigation(pfad):
    import ast
    aus = set()
    for k in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
        if isinstance(k, ast.ImportFrom) and (k.module or '').startswith('robot_navigation.'):
            aus.add(k.module)
        elif isinstance(k, ast.Import):
            aus |= {a.name for a in k.names if a.name.startswith('robot_navigation.')}
    return aus


def test_beobachten_module_decken_was_der_lokalisierer_laedt():
    """KNOTEN_MODULE_SCHALTER['wiederfinden']: alles, was global_scan_localizer (und davon
    geladen pose_check) aus robot_navigation importiert, transitiv; jedes Modul gibt es."""
    offen, gesehen = ['robot_navigation.global_scan_localizer'], set()
    while offen:
        modul = offen.pop()
        if modul in gesehen:
            continue
        gesehen.add(modul)
        datei = REPO / 'src' / 'robot_navigation' / (modul.replace('.', '/') + '.py')
        assert datei.is_file(), modul
        offen += sorted(_importe_robot_navigation(datei))
    module = mg.KNOTEN_MODULE_SCHALTER['wiederfinden']
    assert 'robot_navigation.pose_check' in module
    assert gesehen <= set(rs.KNOTEN_MODULE) | set(module), gesehen - set(module)
    assert not set(module) & set(rs.KNOTEN_MODULE)              # nichts doppelt
    assert {'robot_navigation.global_scan_matcher'} <= _importe_robot_navigation(POSE_CHECK)
    # In jedem Lauf verglichen, unabhängig vom Szenario (stand.module über ein Manifest gleich)
    # seit Simulation F14 danach die Module des Pakets Freikommen (Reihenfolge der Tabelle)
    assert mg.knoten_module_alle(rs.KNOTEN_MODULE) == (
        rs.KNOTEN_MODULE + module + tuple(m for m in mg.KNOTEN_MODULE_SCHALTER['freikommen']
                                          if m not in module)
        # seit dem Einparken danach dessen Module, seit KONZEPT 10.42 Sensorprüfung und
        # Weiterfahren
        + tuple(m for m in mg.KNOTEN_MODULE_SCHALTER['einparken']
                if m not in mg.KNOTEN_MODULE_SCHALTER['freikommen'])
        + mg.KNOTEN_MODULE_SCHALTER['sensorheilung']
        + mg.KNOTEN_MODULE_SCHALTER['weiterfahren'])


def test_beobachten_kette_wie_raumfahrt_pruefen():
    """Sender der Lageprüfung genau wie raumfahrt_pruefen.WIEDERFINDEN_QUELLEN ab beobachten,
    kein Empfänger im Produkt; mit aus bleibt Soll und Lesung genau wie vorher."""
    rang = rp.wiederfinden_rang
    soll_pr = {thema: (sender,) for thema, (sender, ab) in rp.WIEDERFINDEN_QUELLEN.items()
               if rang('beobachten') >= rang(ab)}
    eintrag = mg.KETTE_SCHALTER[BEOBACHTEN]
    assert eintrag['sender'] == soll_pr
    assert eintrag['empfaenger'] == {thema: () for thema in soll_pr}
    assert 'tor_eingaenge' not in eintrag                         # kein Fahrbefehl
    # seit Simulation F14 auch die Stände des Pakets Freikommen (FREIKOMMEN_QUELLEN)
    assert set(mg.KETTE_STATUS_THEMEN) <= set(rp.WIEDERFINDEN_QUELLEN) | set(rp.FREIKOMMEN_QUELLEN)
    beob = mg.schalter_voll({'wiederfinden': 'beobachten'})
    soll = mg.kette_soll(beob)
    lp = mg.LAGEPRUEFUNG_THEMA
    assert soll[lp] == {'sender': ('global_scan_localizer',), 'erlaubte_sender': (),
                        'empfaenger': ()}
    aus = mg.kette_soll(mg.schalter_voll())
    assert lp not in aus and aus == mg.kette_soll(mg.schalter_voll(), kette={})
    assert {t: r for t, r in soll.items() if t != lp} == aus
    assert mg.tor_eingaenge(beob) == ()
    graph = _graph_heute()
    graph[lp] = (['/global_scan_localizer'], ['/raumfahrt_sim_beobachter', '/_ros2cli_9',
                                               '/raumfahrt_pruefen_1'])

    def ist(g, s):
        return mg.kette_aus_graph(g, mitleser=('raumfahrt_sim_beobachter',), rp=rp,
                                  themen=tuple(s))
    assert mg.kette_vergleichen(ist(graph, soll), soll) == []
    # aus: das Statusthema wird nicht gelesen, Lesung und Vergleich wie vorher
    assert lp not in ist(graph, aus) and ist(graph, aus) == _ist(_graph_heute())
    assert mg.kette_vergleichen(ist(graph, aus), aus) == []
    fehlt = dict(graph)
    del fehlt[lp]
    assert mg.kette_vergleichen(ist(fehlt, soll), soll) == [
        f"{lp}: Sender [] statt ['global_scan_localizer']"]
    zwei = dict(graph, **{lp: (['/global_scan_localizer', '/sucher'], [])})
    assert 'Sender' in mg.kette_vergleichen(ist(zwei, soll), soll)[0]
    hoert = dict(graph, **{lp: (['/global_scan_localizer'], ['/localization_guard'])})
    assert mg.kette_vergleichen(ist(hoert, soll), soll) == [
        f"{lp}: Empfänger ['localization_guard'] statt []"]
    # Tabellen: Statusthema nur als Sender/Empfänger, nie als Eingang des Fahrtors
    assert not mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': mg.KETTE_SCHALTER})
    assert mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': {BEOBACHTEN: {
        'tor_eingaenge': (lp,)}}})
    assert mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': {BEOBACHTEN: {
        'sender': {'/localization/status_json': ('localization_guard',)}}}})


def test_beobachten_schalter_vorab_ohne_fehler_und_aus_unveraendert():
    """schalter_vorab: beobachten ohne Fehler (Nachweis da, Kern deklariert), die übrigen
    Stufen weiter mit Rückgabe 3; Startargumente mit aus genau die vier von vorher; die
    Jazzy-Zusatzdatei braucht für beobachten keinen Schlüssel."""
    beob = mg.schalter_voll({'wiederfinden': 'beobachten'})
    assert rs.schalter_vorab(beob) == []
    assert rs.schalter_vorab(mg.schalter_voll()) == []
    # seit Commit 15 hat auch pruefen einen Nachweis, seit Simulation Commit 20 suchen, seit
    # Simulation Commit 34 umsehen; freikommen weiter nicht
    assert rs.schalter_vorab(mg.schalter_voll({'wiederfinden': 'umsehen'})) == []
    # seit Simulation F14 hat auch freikommen einen Nachweis (und der Kern deklariert es)
    assert rs.schalter_vorab(mg.schalter_voll({'wiederfinden': 'pruefen',
                                               'freikommen': 'true'})) == []
    assert rs.start_argumente('k.yaml', 'z.yaml', mg.schalter_voll()) == [
        'karte:=k.yaml', 'antrieb:=true', 'rosbridge:=false', 'zusatz_parameter:=z.yaml']
    assert rs.start_argumente('k.yaml', 'z.yaml', beob)[-1] == 'wiederfinden:=beobachten'
    assert mg.ZUSATZ_SCHLUESSEL_SCHALTER.get(BEOBACHTEN) is None
    assert rs.zusatz_pruefen(rs.jazzy_zusatz(REPO), REPO, None, beob) == []
    assert rs.zusatz_erlaubt(None, beob) == rs.ZUSATZ_SCHLUESSEL
    # Bewegt nichts: kein erlaubtes Bewegungsfenster
    assert BEOBACHTEN not in mg.BEWEGUNG_SCHALTER


def test_lagepruefung_nur_ab_beobachten_aufgezeichnet():
    assert not mg.lagepruefung_aufzeichnen(mg.schalter_voll())
    assert not mg.lagepruefung_aufzeichnen({})
    for stufe in ('beobachten', 'pruefen', 'suchen', 'umsehen'):
        assert mg.lagepruefung_aufzeichnen(mg.schalter_voll({'wiederfinden': stufe})), stufe


def _nachricht(folge, urteil, x=1.0, y=2.0, gier=0.1, scan_s=None, **mehr):
    daten = {'schema_version': 1, 'ok': urteil != 'skipped', 'sequence': folge,
             'verdict': urteil, 'path': 'direct', 'reason': '' if urteil != 'skipped' else 'TF',
             'score_at_pose': 0.95, 'endpoint_within_0_15_m_ratio': 0.97,
             'supported_ratio': 0.99, 'hits': 700, 'occluded': 15, 'contradicting': 5,
             'offset_m': 0.02, 'offset_yaw_deg': 1.0, 'compute_ms': 7.5,
             'valid_scan_points': 1800, 'time': 1.0}
    if urteil != 'skipped':
        daten['pose'] = {'x_m': x, 'y_m': y, 'yaw_rad': gier}
    if scan_s is not None:
        daten['scan_stamp'] = {'sec': int(scan_s), 'nanosec': int(round((scan_s % 1) * 1e9))}
    daten.update(mehr)
    return daten


def test_lagepruefung_probe_spalten():
    zeile = mg.lagepruefung_probe(_nachricht(7, 'confirmed', scan_s=1000.25), 3.4567, 990.0)
    assert len(zeile) == len(mg.LAGEPRUEFUNG_SPALTEN)
    d = dict(zip(mg.LAGEPRUEFUNG_SPALTEN, zeile))
    assert d['t_s'] == 3.457 and d['folge'] == 7 and d['urteil'] == 'confirmed'
    assert d['t_scan_s'] == pytest.approx(10.25) and (d['x'], d['y'], d['gier']) == (1.0, 2.0, 0.1)
    assert d['score'] == 0.95 and d['treffer'] == 700 and d['rechenzeit_ms'] == 7.5
    assert d['grund'] is None and d['punkte'] == 1800
    leer = dict(zip(mg.LAGEPRUEFUNG_SPALTEN, mg.lagepruefung_probe(
        {'verdict': 'skipped', 'reason': 'x' * 500, 'compute_ms': True}, 1.0, 0.0)))
    assert leer['urteil'] == 'skipped' and leer['x'] is None and leer['t_scan_s'] is None
    assert len(leer['grund']) == mg.LAGEPRUEFUNG_GRUND_MAX and leer['rechenzeit_ms'] is None
    assert mg.lagepruefung_probe([1, 2], 1.0, 0.0) is None


def test_lagepruefung_regel_des_waechters_nachgerechnet():
    """Regel 3 allein (Reaktion auf ein Ereignis): zwei refuted in Folge = „verloren“;
    skipped und occluded reißen die Folge nicht ab, confirmed und supported schon; eine
    lange Folge zählt einmal. Die Werte der Halteregel sind die des Pakets
    (localization_contract.POSE_CHECK_*, Entwurf 2.4 Tabelle W3), nicht ein Parameter des
    Lokalisierers (Befund der Gegenprüfung)."""
    def proben(urteile):
        return [mg.lagepruefung_probe(_nachricht(i, u), 0.5 * i, 0.0)
                for i, u in enumerate(urteile, 1)]
    assert mg.verloren_zeiten(proben(['confirmed', 'refuted', 'confirmed', 'refuted'])) == []
    assert mg.verloren_zeiten(proben(['refuted', 'skipped', 'occluded', 'refuted'])) == [2.0]
    assert mg.verloren_zeiten(proben(['refuted', 'supported', 'refuted', 'confirmed'])) == []
    assert mg.verloren_zeiten(proben(['refuted'] * 5 + ['confirmed', 'refuted', 'refuted'])) == [
        1.0, 4.0]
    assert mg.widerlegt_folge_offen(proben(['refuted', 'occluded', 'skipped'])) == 1
    assert mg.widerlegt_folge_offen(proben(['refuted', 'supported'])) == 0
    lc = mg.vertrag_modul()
    assert mg.HALTEREGEL == {'timeout_s': lc.POSE_CHECK_TIMEOUT_S,
                             'refuted_count': lc.POSE_CHECK_REFUTED_COUNT,
                             'confirm_count': lc.POSE_CHECK_CONFIRM_COUNT,
                             'bridge_distance_m': lc.POSE_CHECK_BRIDGE_DISTANCE_M}
    assert mg.WIDERLEGT_FOLGE == lc.POSE_CHECK_REFUTED_COUNT
    assert mg.URTEILE == tuple(lc.POSE_CHECK_VERDICTS)
    # Das Modul lädt der Lokalisierer schon (Stand in jedem Lauf mit src/ verglichen)
    assert 'robot_navigation.localization_contract' in mg.KNOTEN_MODULE_SCHALTER['wiederfinden']


def _folge(urteile, t0=0.5, dt=0.5, folgen=None):
    """Proben im Abstand dt ab t0; urteile: Liste von Urteilen (None: keine Probe)."""
    aus = []
    for i, u in enumerate(urteile):
        if u is None:
            continue
        folge = (folgen[i] if folgen else i + 1)
        aus.append(mg.lagepruefung_probe(_nachricht(folge, u), round(t0 + dt * i, 3), 0.0))
    return aus


def _halte(proben, **k):
    return mg.halteregel_nachrechnen(proben, **k)


def test_halteregel_gute_fahrt_und_erwerb():
    """Gute Fahrt: Freigabe mit der zweiten confirmed, danach nie gesperrt. Ohne zwei
    confirmed in Folge (nur eine, nur occluded) gibt es keinen Erwerb; die Freigabe des
    Wächters (ready) muss dazukommen."""
    gut = _halte(_folge(['confirmed'] * 20), t_ende=10.5)
    assert gut['erste_freigabe_s'] == 1.0 and gut['gesperrt'] == [] and gut['verloren'] == []
    assert gut['regel'] == mg.HALTEREGEL and gut['takt_s'] == mg.HALTEREGEL_TAKT_S
    assert _halte(_folge(['confirmed']), t_ende=5.0)['erste_freigabe_s'] is None
    assert _halte(_folge(['occluded'] * 10), t_ende=5.0)['erste_freigabe_s'] is None
    # Ein ausgesetztes Urteil (skipped) unterbricht den Erwerb (PoseCheckHold.update)
    assert _halte(_folge(['skipped', 'confirmed'] * 6), t_ende=6.0)['erste_freigabe_s'] is None
    spaet = _halte(_folge(['confirmed'] * 16), bereit=[(5.0, True)], t_ende=8.0)
    assert spaet['erste_freigabe_s'] == 5.0 and spaet['gesperrt'] == []
    assert _halte([], t_ende=3.0)['erste_freigabe_s'] is None


def test_halteregel_sperrt_aus_jedem_grund():
    """Regeln 2 bis 7: verstummt (veraltet), nur noch occluded (verdeckt), zwei refuted
    (verloren, bleibt trotz confirmed), Lücke über der Frist (kurz veraltet); ein einzelnes
    refuted sperrt nicht, solange eine confirmed höchstens 2,0 s alt ist (Regel 4 vor 7)."""
    stumm = _halte(_folge(['confirmed', 'confirmed']), t_ende=10.0)
    assert stumm['erste_freigabe_s'] == 1.0
    assert [g[:3] for g in stumm['gesperrt']] == [[3.05, 10.0, 'stale']]
    verdeckt = _halte(_folge(['confirmed', 'confirmed'] + ['occluded'] * 8), t_ende=5.0)
    assert [g[:3] for g in verdeckt['gesperrt']] == [[3.05, 5.0, 'occluded']]
    verloren = _halte(_folge(['confirmed', 'confirmed', 'refuted', 'refuted']
                             + ['confirmed'] * 4), t_ende=4.0)
    assert verloren['verloren'] == [[2.0, 'refuted']]
    assert [g[:3] for g in verloren['gesperrt']] == [[2.0, 4.0, 'refuted']]
    assert 'Standort verloren' in verloren['gesperrt'][0][3]
    luecke = _halte(_folge(['confirmed'] * 3 + [None] * 4 + ['confirmed'] * 3), t_ende=5.0)
    assert [g[:3] for g in luecke['gesperrt']] == [[3.55, 4.0, 'stale']]
    einzeln = _halte(_folge(['confirmed'] * 4 + ['refuted'] + ['confirmed'] * 4), t_ende=4.5)
    assert einzeln['gesperrt'] == [] and einzeln['verloren'] == []
    zwei_einzelne = _halte(_folge(['confirmed'] * 2 + ['refuted', 'occluded', 'refuted']),
                           t_ende=2.5)                       # occluded reißt nicht ab
    assert zwei_einzelne['verloren'] == [[2.5, 'refuted']]


def test_halteregel_bruecke_mit_supported_und_neuer_suchauftrag():
    """supported hält die Freigabe nur bis 0,30 m Weg seit der letzten confirmed (Radweg der
    Welt als Odometrie), danach verloren (unconfirmed); in einer Pause der Odometrie trägt
    supported nicht. Fällt die Folgenummer (neuer Suchauftrag), beginnt die Regel neu."""
    verlauf = [(i / 50, 0.0, 0.0, 0.0, 0.1, 0.0, max(0.0, 0.1 * (i / 50 - 1.01)), 0.5)
               for i in range(0, 300)]
    proben = _folge(['confirmed', 'confirmed'] + ['supported'] * 8)
    b = _halte(proben, verlauf=verlauf, t_ende=5.0)
    assert b['verloren'] == [[4.05, 'unconfirmed']]
    assert [g[:3] for g in b['gesperrt']] == [[4.05, 5.0, 'unconfirmed']]
    pause = _halte(proben, verlauf=verlauf, t_ende=5.0, odom_pausen=[(2.9, 5.0)])
    assert pause['verloren'] == [] and pause['gesperrt'][0][:3] == [3.05, 5.0, 'unchecked']
    neu = _halte(_folge(['confirmed'] * 2 + ['refuted'] * 2 + ['confirmed'] * 4,
                        folgen=[1, 2, 3, 4, 1, 2, 3, 4]), t_ende=4.0)
    assert neu['neu_begonnen_s'] == [2.5] and neu['verloren'] == [[2.0, 'refuted']]
    assert [g[:3] for g in neu['gesperrt']] == [[2.0, 2.5, 'refuted'], [2.5, 3.0, 'unchecked']]


def test_lagepruefung_auswerten_mit_versetzen():
    """Wahre Lage bis 10 s bei (1, 2), dann versetzt nach (2,5, 2): Proben an der alten Lage
    sind danach falsch; Halteregel bis zum Bezug, Zeit bis „verloren“ ab dem Ereignis,
    Fehlurteile und Freigabe festgehalten."""
    verlauf = ([(t / 50, 1.0, 2.0, 0.1, 0.0, 0.0, 0.0, 0.5) for t in range(0, 500)]
               + [(t / 50, 2.5, 2.0, 0.1, 0.0, 0.0, 0.0, 0.5) for t in range(500, 1000)])
    urteile = (['confirmed'] * 18 + ['refuted', 'confirmed']      # bis 10 s, ein Fehlurteil
               + ['confirmed', 'skipped', 'refuted', 'occluded', 'refuted', 'refuted'])
    proben = [mg.lagepruefung_probe(_nachricht(i, u, scan_s=100.0 + 0.5 * i - 0.05,
                                               compute_ms=float(i)), 0.5 * i, 100.0)
              for i, u in enumerate(urteile, 1)]
    bereit = [(1.0, True)]
    a = mg.lagepruefung_auswerten(proben, verlauf, 10.2, bereit, t_ende=13.0)
    assert a['proben'] == 26 and a['urteile']['confirmed'] == 20
    # Bis zum Versetzen: Freigabe erworben (bei 1,0 s), nie gesperrt; das einzelne refuted
    # bei 9,5 s sperrt nicht (confirmed 0,5 s davor) und steht unter nach_freigabe
    assert a['freigabe_erworben_bis_bezug'] is True and a['gesperrt_bis_bezug'] == []
    assert a['halteregel']['erste_freigabe_s'] == 1.0 and a['bis_bezug_s'] == 10.2
    assert a['nach_freigabe_bis_bezug'] == {'confirmed': 17, 'refuted': 1}
    assert a['luecke_max_bis_bezug_s'] == pytest.approx(0.5)
    assert a['verloren_bis_bezug_s'] == [] and a['verloren_s'] == [12.5]
    assert a['erste_widerlegt_nach_s'] == pytest.approx(11.5 - 10.2)
    assert a['widerlegt_nach_s'] == pytest.approx(12.5 - 10.2)
    assert a['widerlegt_nach_proben'] == 5 and a['ready_bei_widerlegt'] is True
    assert a['refuted_folge_bei_bezug'] == 0
    # confirmed an der alten Lage nach dem Sprung (Probe 21 bei 10,5 s): übersehen
    assert a['fehlurteile'] == {'confirmed_bei_falscher_lage': 1, 'refuted_bei_richtiger_lage': 1}
    assert a['fehlurteile_erste_s']['refuted_bei_richtiger_lage'] == [9.5]
    assert a['fehler_max_m'] == pytest.approx(1.5) and a['rechenzeit_ms']['max'] == 26.0
    assert a['urteile_nach_bezug'] == {'confirmed': 1, 'occluded': 1, 'refuted': 3, 'skipped': 1}
    # Ohne Ereignis: alles bis zum Ende der Beobachtung, keine Felder nach dem Bezug
    ohne = mg.lagepruefung_auswerten(proben, verlauf, t_ende=13.0)
    assert ohne['verloren_bis_bezug_s'] == [12.5] and 'widerlegt_nach_s' not in ohne
    assert [g[:3] for g in ohne['gesperrt_bis_bezug']] == [[12.5, 13.0, 'refuted']]
    leer = mg.lagepruefung_auswerten([], verlauf, t_ende=5.0)
    assert leer['freigabe_erworben_bis_bezug'] is False and leer['gesperrt_bis_bezug'] == []
    # Verstummt die Prüfung nach dem Erwerb, sperrt die Regel nach der Frist (veraltet)
    stumm = mg.lagepruefung_auswerten(proben[:4], verlauf, t_ende=20.0)
    assert [g[2] for g in stumm['gesperrt_bis_bezug']] == ['stale']
    assert stumm['luecke_max_bis_bezug_s'] == pytest.approx(18.0)


def test_lagepruefung_widerlegt_zaehlt_ab_dem_ereignis():
    """Befund der Gegenprüfung: Ein refuted kurz vor dem Ereignis zählt für die Zeit bis
    „widerlegt“ nicht mit (die Folge beginnt am Ereignis neu); es steht als offene Folge
    da, und die volle Halteregel hätte damit schon beim ersten refuted danach verloren."""
    verlauf = [(t / 50, 1.0, 2.0, 0.1, 0.0, 0.0, 0.0, 0.5) for t in range(0, 1000)]
    urteile = ['confirmed'] * 19 + ['refuted', 'refuted', 'confirmed', 'refuted', 'refuted']
    proben = [mg.lagepruefung_probe(_nachricht(i, u), 0.5 * i, 0.0)
              for i, u in enumerate(urteile, 1)]
    a = mg.lagepruefung_auswerten(proben, verlauf, 10.2, [(0.0, True)], t_ende=12.0)
    assert a['refuted_folge_bei_bezug'] == 1
    assert a['widerlegt_nach_s'] == pytest.approx(12.0 - 10.2)
    assert a['widerlegt_nach_proben'] == 4
    assert a['verloren_s'] == [10.5] and a['verloren_bis_bezug_s'] == []
    assert a['gesperrt_bis_bezug'] == []


def test_erwartet_lagepruefung_nur_mit_schalter():
    beob = mg.schalter_voll({'wiederfinden': 'beobachten'})
    plan = [{'id': 'v1', 'art': 'versetzen'}]
    mg.erwartet_lagepruefung_pruefen({}, mg.schalter_voll())
    mg.erwartet_lagepruefung_pruefen({'lagepruefung_nie_gesperrt': True}, beob)
    mg.erwartet_lagepruefung_pruefen({'lagepruefung_widerlegt_s': 2.0}, beob, plan)
    mg.erwartet_lagepruefung_pruefen({'lagepruefung_widerlegt_s': {
        'frist_aus': ['global_scan_localizer', 'pose_check_period_s']}}, beob, plan)
    for erwartet, voll, ereignisse, text in (
            ({'lagepruefung_nie_gesperrt': True}, mg.schalter_voll(), (), 'ab beobachten'),
            ({'lagepruefung_nie_gesperrt': 'ja'}, beob, (), 'nur true'),
            ({'lagepruefung_widerlegt_s': -1}, beob, plan, 'Zahl ab 0'),
            ({'lagepruefung_widerlegt_s': 2.0}, beob, (), 'Bezug')):
        with pytest.raises(ValueError, match=text):
            mg.erwartet_lagepruefung_pruefen(erwartet, voll, ereignisse)
    assert mg.fristen_noetig({'lagepruefung_widerlegt_s': {
        'frist_aus': ['global_scan_localizer', 'pose_check_period_s']}}) == [
        ('global_scan_localizer', 'pose_check_period_s')]


def test_mit_aus_sendet_niemand_die_lagepruefung():
    """Befund der Gegenprüfung: raumfahrt_pruefen verlangt für jede Stufe unter beobachten,
    dass niemand /localization/pose_check_json sendet; die Simulation las das Thema mit
    „aus“ gar nicht. Seitdem eine eigene Lesung neben der Kette (Soll und Lesung der Kette
    mit „aus“ wie vorher): jeder Sender ist ein Grund."""
    lp = mg.LAGEPRUEFUNG_THEMA
    rang = rp.wiederfinden_rang
    aus, beob = mg.schalter_voll(), mg.schalter_voll({'wiederfinden': 'beobachten'})
    st = mg.STETIGKEIT_THEMA
    assert st == rp.STETIGKEIT
    # Seit Simulation Commit 34 auch Fenster-Nummer und Status des Umsehen-Knotens
    um = (mg.UMSEHEN_FENSTER_THEMA, mg.UMSEHEN_STATUS_THEMA)
    assert um == (rp.UMSEHEN_FENSTER, rp.UMSEHEN_STATUS)
    # Seit Simulation F14 auch die zwei Stände des Pakets Freikommen (ohne Schalter stumm)
    fk = (mg.FREIKOMMEN_TOR_STAND_THEMA, mg.FREIKOMMEN_STAND_THEMA)
    assert mg.status_stumm_soll(aus) == (lp, st) + um + fk
    assert mg.status_stumm_soll(beob) == (st,) + um + fk
    # wie raumfahrt_pruefen: unter der Stufe der Quelle stumm, ab ihr genau ein Sender
    for stufe in rp.WIEDERFINDEN_STUFEN:
        stumm = mg.status_stumm_soll(mg.schalter_voll({'wiederfinden': stufe}))
        for thema, (_, ab) in rp.WIEDERFINDEN_QUELLEN.items():
            assert (thema in stumm) == (rang(stufe) < rang(ab)), (stufe, thema)
    # Kette mit aus unverändert: kein Statusthema im Soll
    assert lp not in mg.kette_soll(aus)
    graph = {lp: ['/global_scan_localizer']}

    class Knoten:
        def get_publishers_info_by_topic(self, thema):
            return [SimpleNamespace(node_name=n.rsplit('/', 1)[-1],
                                    node_namespace=n.rsplit('/', 1)[0] or '/')
                    for n in graph.get(thema, [])]
    gelesen = mg.status_sender_lesen(Knoten(), (lp,))
    assert gelesen == {lp: ['global_scan_localizer']}
    assert mg.status_stumm_gruende(gelesen) == [
        f"{lp}: Sender ['global_scan_localizer'] statt [] (Schalter unter der Stufe des Pakets)"]
    graph.clear()
    assert mg.status_sender_lesen(Knoten(), (lp,)) == {lp: []}
    assert mg.status_stumm_gruende({lp: []}) == [] and mg.status_stumm_gruende(None) == []


def test_lauf_liest_die_stummen_statusthemen_neben_der_kette():
    """Der Lauf rechnet die stummen Themen vor dem Start aus den Schaltern und hängt in
    jeder Lesung der Kette nur Gründe an (ist und Soll der Kette bleiben)."""
    import ast
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    zuweisung = [ast.unparse(k.value) for k in ast.walk(lauf) if isinstance(k, ast.Assign)
                 and any(getattr(z, 'id', None) == 'status_stumm' for z in k.targets)]
    assert zuweisung == ['status_stumm_soll(schalter)']
    lesung = next(k for k in ast.walk(lauf) if isinstance(k, ast.FunctionDef)
                  and k.name == 'kette_lesung')
    text = ast.unparse(lesung)
    assert 'status_sender_lesen(beob, status_stumm)' in text
    assert "eintrag['gruende'] + status_stumm_gruende(stumm)" in text
    assert 'kette_lesen(beob, themen=tuple(kette_soll_lauf)' in text


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe pruefen (Commit 15): Schalter, Nachweis, Kette
# ---------------------------------------------------------------------------
WAECHTER = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'localization_guard.py'
MISSION = REPO / 'src' / 'mission_manager' / 'mission_manager' / 'mission_manager_node.py'
PRUEFEN = ('wiederfinden', 'pruefen')


def _vorgaben_in(pfad, funktionen):
    """{Parameter: Vorgabe} der declare_parameter in den genannten Methoden (ast)."""
    import ast
    aus = {}
    for k in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
        if isinstance(k, ast.FunctionDef) and k.name in funktionen:
            for x in ast.walk(k):
                if (isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                        and x.func.attr == 'declare_parameter' and len(x.args) == 2
                        and all(isinstance(a, ast.Constant) for a in x.args)):
                    aus[x.args[0].value] = x.args[1].value
    return aus


def test_pruefen_nachweis_wie_kern_waechter_und_mission_manager():
    """Nachweis pruefen: Knotensatz wie heute; die Schalter, die der Kern ab pruefen setzt
    (WIEDERFINDEN_SCHALTER), true, auto_relocalization (erst suchen) false; die übrigen
    Werte genau die Vorgaben, die Wächter und mission_manager erst mit dem Schalter
    deklarieren; der Lokalisierer wie mit beobachten."""
    eintrag = mg.SCHALTER_NACHWEIS[PRUEFEN]
    assert eintrag['knoten'] == () and 'knoten_fehlen' not in eintrag
    p = eintrag['parameter']
    assert set(p) == {'global_scan_localizer', 'localization_guard', 'mission_manager'}
    assert p['global_scan_localizer'] == mg.SCHALTER_NACHWEIS[BEOBACHTEN]['parameter'][
        'global_scan_localizer']
    stufen = _konstante(KERN, 'WIEDERFINDEN_STUFEN')
    rang = stufen.index
    schalter = _konstante(KERN, 'WIEDERFINDEN_SCHALTER')
    gesetzt = {(k, n) for ab, k, n in schalter if rang('pruefen') >= rang(ab)}
    nicht = {(k, n) for ab, k, n in schalter if rang('pruefen') < rang(ab)}
    assert gesetzt == {('global_scan_localizer', 'continuous_pose_check'),
                       ('localization_guard', 'continuous_pose_check'),
                       ('localization_guard', 'unbidden_motion_watch'),
                       ('mission_manager', 'report_localization_state')}
    for knoten, name in gesetzt:
        assert p[knoten][name] is True, (knoten, name)
    # Schalter höherer Stufen stehen mit false im Nachweis, wo der Knoten sie in dieser
    # Stufe schon deklariert; die übrigen (seit KONZEPT 10.42: persistent_search erst mit
    # allow_look_around, Fahrtor und Umsehen-Knoten) prüft der Eintrag ihrer Stufe
    erst_spaeter = {('localization_guard', 'persistent_search'),
                    ('localization_look_around', 'forward_step'),
                    ('cmd_vel_mission_gate', 'allow_look_around_step')}
    assert erst_spaeter <= nicht
    for knoten, name in nicht - erst_spaeter:
        assert p[knoten][name] is False, (knoten, name)
    # Vorgaben, die der Wächter mit dem Schalter deklariert (W3 und Schatten)
    waechter = _vorgaben_in(WAECHTER, ('_setup_pose_check', '_setup_unbidden_motion_watch'))
    # (seit Simulation Commit 34 dazu der Schalter der Stufe umsehen, false)
    assert set(p['localization_guard']) == set(waechter) | {
        'continuous_pose_check', 'unbidden_motion_watch', 'auto_relocalization',
        'allow_look_around'}
    for name, wert in waechter.items():
        assert mg.wert_gleich(p['localization_guard'][name], wert), name
    # Schalter selbst: Vorgabe false (aus wie heute)
    init = _vorgaben_in(WAECHTER, ('__init__',))
    for name in ('continuous_pose_check', 'unbidden_motion_watch', 'auto_relocalization',
                 'allow_look_around'):
        assert init[name] is False
    mission = _vorgaben_in(MISSION, ('_setup_localization_report',))
    assert set(p['mission_manager']) == set(mission) | {'report_localization_state'}
    for name, wert in mission.items():
        assert mg.wert_gleich(p['mission_manager'][name], wert), name
    assert _vorgaben_deklariert(MISSION)['report_localization_state'] is False
    # Themen gleich in Simulation, Prüfwerkzeug und Produkt
    assert mg.STETIGKEIT_THEMA == rp.STETIGKEIT == waechter['continuity_topic']
    assert mg.WAECHTERSTATUS_THEMA == rp.WAECHTERSTATUS == mission['localization_status_topic']
    assert p['localization_guard']['pose_check_status_topic'] == rp.LAGEPRUEFUNG
    # Bewegung ohne Befehl liest den Ausgang des Fahrtors (raumfahrt_pruefen)
    assert waechter['gate_output_topic'] == '/cmd_vel_nav'
    # Halteregel der Simulation mit denselben Werten wie der Wächter
    assert mg.HALTEREGEL == {'timeout_s': waechter['pose_check_timeout_s'],
                             'refuted_count': waechter['pose_check_refuted_count'],
                             'confirm_count': waechter['pose_check_confirm_count'],
                             'bridge_distance_m': waechter['pose_check_bridge_distance_m']}
    # Wirksam nur mit allen Werten; ein Stand vor dem Paket (nicht deklariert) nicht
    s = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'pruefen'}))
    graph = ['/global_scan_localizer', '/localization_guard', '/mission_manager']
    werte = {k: dict(v) for k, v in p.items()}
    assert mg.nachweis_pruefen(s, graph, werte)['wirksam']
    alt = dict(werte, localization_guard=dict(werte['localization_guard'],
                                              unbidden_motion_watch='nicht deklariert'))
    assert not mg.nachweis_pruefen(s, graph, alt)['wirksam']
    suchen = dict(werte, localization_guard=dict(werte['localization_guard'],
                                                 auto_relocalization=True))
    gruende = mg.nachweis_pruefen(s, graph, suchen)['gruende']
    assert gruende == ['localization_guard.auto_relocalization: True statt False']
    assert mg.schalter_tabellen_pruefen() == []
    assert rs.schalter_vorab(mg.schalter_voll({'wiederfinden': 'pruefen'})) == []


def test_pruefen_module_decken_was_waechter_und_mission_manager_laden():
    """KNOTEN_MODULE_SCHALTER['wiederfinden'] deckt seit Commit 15 auch, was der Wächter
    aus robot_navigation lädt (transitiv), und die Annahmeregel des mission_manager
    (execution_policy, raumfahrt_pruefen: Missionsregeln, Pflicht ab pruefen)."""
    module = mg.KNOTEN_MODULE_SCHALTER['wiederfinden']
    offen, gesehen = ['robot_navigation.localization_guard'], set()
    while offen:
        modul = offen.pop()
        if modul in gesehen:
            continue
        gesehen.add(modul)
        datei = REPO / 'src' / 'robot_navigation' / (modul.replace('.', '/') + '.py')
        assert datei.is_file(), modul
        offen += sorted(_importe_robot_navigation(datei))
    assert 'robot_navigation.relocalization_policy' in gesehen
    assert gesehen <= set(rs.KNOTEN_MODULE) | set(module), gesehen - set(module)
    assert 'mission_manager.execution_policy' in module
    import ast
    importe = {k.module for k in ast.walk(ast.parse(MISSION.read_text(encoding='utf-8')))
               if isinstance(k, ast.ImportFrom)}
    assert 'mission_manager.execution_policy' in importe
    regeln = [z for z in rp.WIEDERFINDEN_VERGLEICHE if z[0] == 'Missionsregeln']
    assert regeln and regeln[0][3].endswith('mission_manager/execution_policy.py')
    for name in module:
        paket, _, rest = name.partition('.')
        assert (REPO / 'src' / paket / paket / (rest.replace('.', '/') + '.py')).is_file()
    assert not set(module) & set(rs.KNOTEN_MODULE)
    assert mg.schalter_tabellen_pruefen() == []


def test_pruefen_kette_wie_raumfahrt_pruefen():
    """Soll der Kette mit pruefen wie raumfahrt_pruefen: Sender der Statusthemen
    (WIEDERFINDEN_QUELLEN ab ihrer Stufe), der Wächter liest /cmd_vel_nav mit
    (erwartete_empfaenger), der mission_manager empfängt den Wächterstatus (nur
    „empfängt“); mit aus und beobachten Soll und Lesung wie vorher."""
    rang = rp.wiederfinden_rang
    eintrag = mg.KETTE_SCHALTER[PRUEFEN]
    assert eintrag['sender'] == {thema: (sender,) for thema, (sender, ab)
                                 in rp.WIEDERFINDEN_QUELLEN.items()
                                 if rang('pruefen') >= rang(ab)}
    assert eintrag['empfaenger_mit'] == {
        thema: (knoten,) for thema, (knoten, ab) in rp.WIEDERFINDEN_EMPFAENGER.items()
        if not thema.startswith('/cmd_vel') and rang('pruefen') >= rang(ab)}
    assert set(mg.KETTE_LESE_THEMEN) == {t for t in rp.WIEDERFINDEN_EMPFAENGER
                                         if not t.startswith('/cmd_vel')}
    assert 'tor_eingaenge' not in eintrag
    pruefen = mg.schalter_voll({'wiederfinden': 'pruefen'})
    soll = mg.kette_soll(pruefen)
    assert soll['/cmd_vel_nav']['empfaenger'] == tuple(sorted(
        rp.erwartete_empfaenger('/cmd_vel_nav', 'pruefen')))
    lp, st, ws = mg.LAGEPRUEFUNG_THEMA, mg.STETIGKEIT_THEMA, mg.WAECHTERSTATUS_THEMA
    assert soll[lp] == {'sender': ('global_scan_localizer',), 'erlaubte_sender': (),
                        'empfaenger': ('localization_guard',)}
    assert soll[st] == {'sender': ('localization_guard',), 'erlaubte_sender': (),
                        'empfaenger': ()}
    assert soll[ws] == {'sender': None, 'erlaubte_sender': (), 'empfaenger': None,
                        'empfaenger_mit': ('mission_manager',)}
    # unter umsehen sendet die Themen des Umsehens niemand (seit Simulation Commit 34)
    assert mg.status_stumm_soll(pruefen) == (mg.UMSEHEN_FENSTER_THEMA, mg.UMSEHEN_STATUS_THEMA,
                                             mg.FREIKOMMEN_TOR_STAND_THEMA,
                                             mg.FREIKOMMEN_STAND_THEMA)   # seit F14
    assert mg.tor_eingaenge(pruefen) == ()
    # aus und beobachten: Soll wie vorher, kein Schlüssel empfaenger_mit irgendwo
    aus = mg.kette_soll(mg.schalter_voll())
    assert aus == mg.kette_soll(mg.schalter_voll(), kette={})
    beob = mg.kette_soll(mg.schalter_voll({'wiederfinden': 'beobachten'}))
    assert ws not in aus and ws not in beob
    assert not any('empfaenger_mit' in r for r in list(aus.values()) + list(beob.values()))
    for thema in set(soll) - {lp, st, ws, '/cmd_vel_nav'}:
        assert soll[thema] == aus[thema], thema
    # Lesung aus einem nachgestellten Graphen der Stufe pruefen
    graph = _graph_heute()
    graph['/cmd_vel_nav'] = (['/cmd_vel_mission_gate'], ['/velocity_smoother',
                                                          '/localization_guard',
                                                          '/raumfahrt_sim_beobachter'])
    graph[lp] = (['/global_scan_localizer'], ['/localization_guard',
                                              '/raumfahrt_sim_beobachter'])
    graph[st] = (['/localization_guard'], [])
    graph[ws] = (['/localization_guard'], ['/global_scan_localizer', '/mission_manager',
                                           '/raumfahrt_sim_beobachter', '/_ros2cli_7'])

    def ist(g, s):
        return mg.kette_aus_graph(g, mitleser=('raumfahrt_sim_beobachter',), rp=rp,
                                  themen=tuple(s))
    assert mg.kette_vergleichen(ist(graph, soll), soll) == []
    # mit aus wird nichts davon gelesen; das Soll von aus kennt den Wächter auf
    # /cmd_vel_nav nicht (so fiele eine höhere Stufe auf)
    assert ws not in ist(graph, aus) and lp not in ist(graph, aus)
    assert mg.kette_vergleichen(ist(graph, aus), aus) == [
        "/cmd_vel_nav: Empfänger ['localization_guard', 'velocity_smoother'] statt "
        "['velocity_smoother']"]
    # Fehlt der mission_manager als Leser, fällt es auf; andere Leser und Sender nicht
    ohne = dict(graph, **{ws: (['/localization_guard', '/x'], ['/global_scan_localizer'])})
    assert mg.kette_vergleichen(ist(ohne, soll), soll) == [
        f"{ws}: mission_manager empfängt nicht (Empfänger ['global_scan_localizer'])"]
    # Liest der Wächter /cmd_vel_nav nicht mit, fehlt er dort
    nicht = dict(graph, **{'/cmd_vel_nav': (['/cmd_vel_mission_gate'],
                                             ['/velocity_smoother'])})
    assert mg.kette_vergleichen(ist(nicht, soll), soll) == [
        "/cmd_vel_nav: Empfänger ['velocity_smoother'] statt "
        "['localization_guard', 'velocity_smoother']"]
    # Ohne Sender der Stetigkeit
    stumm = dict(graph, **{st: ([], [])})
    assert mg.kette_vergleichen(ist(stumm, soll), soll) == [
        f"{st}: Sender [] statt ['localization_guard']"]
    # Ein beendeter mission_manager zählt als Leser nicht (knoten_beenden)
    assert mg.kette_vergleichen(ist(ohne, soll), soll, beendet=['mission_manager']) == []
    # Tabellen: empfaenger_mit nur für Lesethemen, nie für Fahrbefehle
    assert mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': {PRUEFEN: {
        'empfaenger_mit': {'/cmd_vel_nav': ('localization_guard',)}}}})
    assert mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': {PRUEFEN: {
        'empfaenger_mit': {ws: ()}}}})
    assert mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': {PRUEFEN: {
        'sender': {ws: ('localization_guard',)}}}})
    assert not mg.schalter_tabellen_pruefen({'KETTE_SCHALTER': mg.KETTE_SCHALTER})


# ---------------------------------------------------------------------------
#  Stufe pruefen (Commit 15): Verlauf von Wächter und mission_manager, Bewertungen
# ---------------------------------------------------------------------------

def _w(t, ready, phase='localized', art='none', grund=None, freigabe='confirmed',
       urteil='confirmed', verloren=False, lage_grund=None, gruende='', epoche=None,
       ende=None, ausl=0, bew=0):
    return (t, ready, phase, art, grund, freigabe, urteil, verloren, lage_grund, gruende,
            epoche, ende, ausl, bew)


def _m(t, zustand='idle', phase='bereit', meldung='Bereit', ablehnung=None, sphase='localized',
       stext=None, freigabe='confirmed'):
    return (t, zustand, phase, meldung, ablehnung, sphase, stext, freigabe)


def test_standort_nur_ab_pruefen_und_zeilen():
    for stufe, an in (('aus', False), ('beobachten', False), ('pruefen', True),
                      ('suchen', True), ('umsehen', True)):
        assert mg.standort_aufzeichnen(mg.schalter_voll({'wiederfinden': stufe})) is an, stufe
    assert not mg.standort_aufzeichnen({})
    status = {'schema_version': 1, 'ready': False, 'phase': 'lost',
              'reasons': ['Laser passt nicht', 'x' * 900],
              'loss': {'kind': 'refuted', 'reason': 'Laser passt nicht mehr zur Karte'},
              'pose_check': {'kind': 'refuted', 'verdict': 'refuted', 'lost': True,
                             'reason': 'r', 'age_seconds': 0.3},
              'continuity': {'epoch': None, 'ended_reason': 'Standort verloren'},
              'unbidden_motion': {'triggers': 2, 'movements': 1}}
    z = mg.waechter_zeile(status, 12.34567)
    assert len(z) == len(mg.WAECHTER_SPALTEN)
    d = dict(zip(mg.WAECHTER_SPALTEN, z))
    assert d['t_s'] == 12.346 and d['ready'] is False and d['phase'] == 'lost'
    assert d['verlust_art'] == 'refuted' and d['urteil'] == 'refuted' and d['verloren'] is True
    assert d['epoche_ende'] == 'Standort verloren' and d['schatten_ausloesungen'] == 2
    assert len(d['gruende']) == 2 * mg.STANDORT_TEXT_MAX
    leer = dict(zip(mg.WAECHTER_SPALTEN, mg.waechter_zeile({'ready': 'ja'}, 1.0)))
    assert leer['ready'] is None and leer['schatten_ausloesungen'] is None
    assert mg.waechter_zeile([1], 1.0) is None and mg.mission_zeile('x', 1.0) is None
    m1 = mg.mission_zeile({'state': 'running', 'phase': 'fahre_zum_raum',
                           'message': 'Noch 1.23 m bis zum Raumziel.', 'last_rejection': '',
                           'localization': {'phase': 'localized', 'text': None,
                                            'release_kind': 'confirmed'}}, 3.0)
    m2 = mg.mission_zeile({'state': 'running', 'phase': 'fahre_zum_raum',
                           'message': 'Noch 0.9 m bis zum Raumziel.',
                           'localization': {'phase': 'localized',
                                            'release_kind': 'confirmed'}}, 3.2)
    assert dict(zip(mg.MISSION_SPALTEN, m1))['meldung'] == mg.RESTABSTAND_ERSATZ
    assert dict(zip(mg.MISSION_SPALTEN, m1))['ablehnung'] is None
    verlauf = []
    assert mg.zeile_neu(verlauf, m1)
    verlauf.append(m1)
    assert not mg.zeile_neu(verlauf, m2)              # nur der Restabstand anders
    assert not mg.zeile_neu(verlauf, None)
    assert mg.RESTABSTAND_MG.pattern == rs.RESTABSTAND.pattern


def test_freigabe_durch_lagepruefung_und_schatten():
    waechter = [_w(1.0, False, 'start', 'other'), _w(2.0, False, 'unchecked', 'unchecked'),
                _w(3.0, True), _w(5.0, False, 'unchecked', 'other', 'Scan fehlt'),
                _w(6.0, True), _w(8.0, False, 'occluded', 'occluded', 'Sicht verdeckt'),
                _w(9.0, True), _w(12.0, False, 'lost', 'refuted', 'Standort verloren', ausl=1)]
    f = mg.freigabe_durch_lagepruefung(waechter, bis=11.0)
    # vor der ersten Freigabe und heutige Gründe (other) zählen nicht
    assert f == {'erste_freigabe_s': 3.0, 'sperren': [[8.0, 9.0, 'occluded', 'Sicht verdeckt']]}
    f = mg.freigabe_durch_lagepruefung(waechter, bis=13.0)
    assert f['sperren'][-1] == [12.0, 13.0, 'refuted', 'Standort verloren']
    assert mg.freigabe_durch_lagepruefung(waechter[:2])['erste_freigabe_s'] is None
    # Gegenprüfung (wf_pruefen_g1_sprung_2): gilt zugleich ein heutiger Grund (loss.kind
    # other), sperrt die Lageprüfung trotzdem, wenn ihre Art keine Freigabe ist
    sprung = [_w(19.0, True),
              _w(28.767, False, 'unchecked', 'unchecked', 'Standort nicht bestaetigt',
                 freigabe='unchecked', urteil='refuted', lage_grund='Standort nicht bestaetigt'),
              _w(28.969, False, 'unchecked', 'other', 'map->odom korrigiert',
                 freigabe='unchecked', urteil='refuted', lage_grund='Standort nicht bestaetigt'),
              _w(29.968, False, 'unchecked', 'unchecked', 'Standort nur gestuetzt',
                 freigabe='unchecked', urteil='supported', lage_grund='Standort nur gestuetzt')]
    f = mg.freigabe_durch_lagepruefung(sprung, bis=31.0)
    assert f['sperren'] == [[28.767, 31.0, 'unchecked', 'Standort nicht bestaetigt']]
    # ein heutiger Grund bei Freigabe der Prüfung (Art confirmed) bleibt keine Sperre
    heute = [_w(1.0, True), _w(2.0, False, 'localized', 'other', 'Scan fehlt'), _w(3.0, True)]
    assert mg.freigabe_durch_lagepruefung(heute, bis=4.0)['sperren'] == []
    nur_art = [_w(1.0, True), _w(2.0, False, 'unchecked', 'other', 'x', freigabe='stale',
                                 lage_grund='veraltet'), _w(3.0, True)]
    assert mg.freigabe_durch_lagepruefung(nur_art, bis=4.0)['sperren'] == [
        [2.0, 3.0, 'stale', 'veraltet']]
    assert mg.schatten_messen(waechter, bis=11.0) == {'gelesen': True, 'ausloesungen': 0,
                                                      'bewegungen': 0, 'erste_s': None}
    assert mg.schatten_messen(waechter)['ausloesungen'] == 1
    assert mg.schatten_messen(waechter)['erste_s'] == 12.0
    assert mg.schatten_messen([_w(1.0, True, ausl=None)])['gelesen'] is False


def _probe(t, urteil):
    return (t, None, urteil) + (None,) * (len(mg.LAGEPRUEFUNG_SPALTEN) - 3)


def test_ready_false_binnen_mit_bruecke():
    verlauf = _fahrt([(4.0, 0.1, 0.0)])
    proben = [_probe(0.5, 'confirmed'), _probe(1.0, 'confirmed'), _probe(1.5, 'supported')]
    bereit = [(0.0, True), (3.5, False)]
    waechter = [_w(0.0, True), _w(1.6, True, freigabe='supported', urteil='supported'),
                _w(3.5, False, 'lost', 'unconfirmed')]
    r = mg.ready_false_binnen(bereit, waechter, verlauf, proben, 1.2, bis=10.0)
    assert r['t_false_nach_s'] == pytest.approx(2.3) and r['gestuetzt'] is True
    assert r['weg_seit_bestaetigung_m'] == pytest.approx(0.25, abs=0.003)   # ab 1,0 s
    assert r['bruecke_m'] == mg.HALTEREGEL['bridge_distance_m']
    ohne = mg.ready_false_binnen([(0.0, True)], waechter, verlauf, proben, 1.2, bis=10.0)
    assert ohne['t_false_nach_s'] is None
    # Ohne Fallen bis zum Ende: gestützt und Weg bis zum Ende (im Stand 0 m)
    stand = mg.ready_false_binnen([(0.0, True)], waechter, _fahrt([(12.0, 0, 0)]), proben, 1.2,
                                  bis=10.0)
    assert stand['gestuetzt'] is True and stand['weg_seit_bestaetigung_m'] == 0.0
    # Fallen nach dem Ende der Beobachtung zählt nicht
    assert mg.ready_false_binnen(bereit, waechter, verlauf, proben, 1.2, bis=3.0)[
        't_false_nach_s'] is None
    assert mg.ready_false_binnen(bereit, waechter, verlauf, proben, None)['t_false_nach_s'] \
        is None
    assert mg.ready_false_nach([(0.0, False)], 2.0) == 2.0
    # Verlauf der Art ab dem Ereignis; gestützt streng (gestuetzt_ab): zur Grenze supported
    assert r['arten_nach_bezug'] == [[0.0, True, 'confirmed'], [0.4, True, 'supported'],
                                     [2.3, False, 'confirmed']]
    assert r['confirmed_bis_nach_s'] == 0.4
    assert mg.gestuetzt_ab(r, 2.1) and not mg.gestuetzt_ab(r, 0.3)
    assert not mg.gestuetzt_ab(r, None) and not mg.gestuetzt_ab({}, 2.1)


def test_gestuetzt_nur_bei_durchgehender_art_supported():
    """Gegenprüfung, Fall A: Der Wächter hält nach dem Ereignis 4 s confirmed (übersehen),
    meldet 0,1 s supported und dann wieder confirmed; ready fällt nie. Vorher galt das als
    gestützt (eine Zeile supported genügte), jetzt nicht."""
    waechter = [_w(5.0, True), _w(14.0, True, freigabe='supported', urteil='supported'),
                _w(14.1, True)]
    stand = _fahrt([(30.0, 0.0, 0.0)])
    r = mg.ready_false_binnen([(5.0, True)], waechter, stand, [], 10.0, bis=30.0)
    assert r['gestuetzt'] is True                  # nur festgehalten: irgendwann supported
    assert not mg.gestuetzt_ab(r, 2.1)
    assert r['confirmed_bis_nach_s'] == 20.0       # bis zum Ende wieder confirmed
    # Wechsel zu supported vor der Grenze, danach nur supported, dann Fallen: gestützt
    # (Form von wf_pruefen_g1_sprung_2: supported ab 2,087 s, ready false 2,286 s)
    knapp = [_w(5.0, True), _w(12.087, True, freigabe='supported', urteil='supported'),
             _w(12.286, False, 'unchecked', 'unchecked', freigabe='unchecked')]
    r2 = mg.ready_false_binnen([(5.0, True), (12.286, False)], knapp, stand, [], 10.0,
                               bis=30.0)
    assert r2['t_false_nach_s'] == pytest.approx(2.286)
    assert mg.gestuetzt_ab(r2, 2.1) and not mg.gestuetzt_ab(r2, 2.0)
    assert r2['confirmed_bis_nach_s'] == pytest.approx(2.087)
    # Rückkehr zu confirmed nach der Grenze: übersehen, nicht gestützt
    zurueck = knapp[:2] + [_w(13.0, True)]
    r3 = mg.ready_false_binnen([(5.0, True)], zurueck, stand, [], 10.0, bis=30.0)
    assert not mg.gestuetzt_ab(r3, 2.1)
    # Freigabe bleibt im Stand mit supported (Entwurf 6.3): gestützt
    bleibt = [_w(5.0, True), _w(11.0, True, freigabe='supported', urteil='supported')]
    assert mg.gestuetzt_ab(mg.ready_false_binnen([(5.0, True)], bleibt, stand, [], 10.0,
                                                 bis=30.0), 2.1)


def test_drehung_durch_den_antrieb_ohne_drehung_von_hand():
    # 1 s Drehen mit 0,2 rad/s, dann 1 s Stand; Spalte 5 ist w der Räder
    verlauf = _fahrt([(1.0, 0.0, 0.2), (1.0, 0.0, 0.0)])
    assert mg.drehung_antrieb(verlauf, 0.0, 2.0) == pytest.approx(0.2, abs=0.005)
    rueck = _fahrt([(1.0, 0.0, -0.2)])
    assert mg.drehung_antrieb(rueck, 0.0, 1.0) == pytest.approx(0.2, abs=0.005)
    # eine Gieränderung ohne w (Tragen von Hand) zählt nicht
    hand = [(0.0, 0, 0, 0.0, 0, 0.0, 0, 0.5), (0.5, 0, 0, 0.35, 0, 0.0, 0, 0.5)]
    assert mg.drehung_antrieb(hand, 0.0, 1.0) == 0.0
    assert mg.drehung_antrieb([], 0.0, 1.0) is None
    r = mg.ready_false_binnen([(0.0, True), (1.5, False)], [_w(0.0, True)], verlauf,
                              [_probe(0.0, 'confirmed')], 0.1, bis=3.0)
    assert r['drehung_seit_bestaetigung_rad'] == pytest.approx(0.2, abs=0.005)
    assert r['weg_seit_bestaetigung_m'] == 0.0


def test_befehle_bei_verlust_nur_bremsen_dann_null():
    bereit = [(0.0, True), (5.0, False), (9.0, True)]
    gut = {'/cmd_vel_nav': [(4.9, 0.1, 0.0), (5.0, 0.1, 0.0), (5.05, 0.0, 0.0), (6.0, 0.0, 0.0)],
           '/cmd_vel': [(4.95, 0.1, 0.0), (5.1, 0.08, 0.0), (5.3, 0.03, 0.0), (5.45, 0.0, 0.0),
                        (6.0, 0.0, 0.0)]}
    r = mg.befehle_bei_verlust(gut, bereit, 1.0, 12.0)
    assert r['erfuellt'] and len(r['fenster']) == 1
    f = r['fenster'][0]
    assert f['cmd_vel_null_nach_s'] == pytest.approx(0.45) and f['cmd_vel_bei_fall'] == [0.1, 0.0]
    # Fahrtor sendet nach dem Fallen weiter
    tor = dict(gut, **{'/cmd_vel_nav': gut['/cmd_vel_nav'] + [(5.5, 0.05, 0.0)]})
    assert not mg.befehle_bei_verlust(tor, bereit, 1.0, 12.0)['erfuellt']
    # Antrieb bekommt nach dem Fallen mehr als vorher (Anfahren statt Bremsen)
    an = dict(gut, **{'/cmd_vel': [(4.95, 0.05, 0.0), (5.1, 0.08, 0.0), (5.4, 0.0, 0.0)]})
    assert mg.befehle_bei_verlust(an, bereit, 1.0, 12.0)['fenster'][0]['cmd_vel_anfahren'] == 1
    # nach der Null wieder ungleich null, solange ready false
    wieder = dict(gut, **{'/cmd_vel': gut['/cmd_vel'] + [(7.0, 0.0, 0.1)]})
    assert mg.befehle_bei_verlust(wieder, bereit, 1.0, 12.0)['fenster'][0][
        'cmd_vel_nach_null'] == 1
    # nach ready true wieder erlaubt; zu späte Null
    spaet = dict(gut, **{'/cmd_vel': [(4.95, 0.1, 0.0), (5.9, 0.01, 0.0), (6.0, 0.0, 0.0),
                                       (9.5, 0.1, 0.0)]})
    f = mg.befehle_bei_verlust(spaet, bereit, 1.0, 12.0)['fenster'][0]
    assert f['cmd_vel_nach_null'] == 0 and f['erfuellt'] is False      # Null erst nach 1 s
    assert mg.VERLUST_NULL_FRIST_S == pytest.approx(
        mg.TOR_TAKT_S + mg.GLAETTER_RAMPE_S + 2 * mg.GLAETTER_TAKT_S + mg.MONITOR_FRIST_S,
        abs=5e-4)
    # im Stand ohne Befehle: erfüllt; kein Fallen (schon zu Beginn false): kein Fenster
    assert mg.befehle_bei_verlust({}, bereit, 1.0, 12.0)['erfuellt']
    assert mg.befehle_bei_verlust(gut, [(0.0, False)], 1.0, 12.0)['fenster'] == []
    # Gegenprüfung: ein Vorzeichenwechsel ohne exakte Null ist Anfahren, kein Bremsen
    # (vorher galt abs(w) <= abs(w0) als Bremsen)
    wechsel = dict(gut, **{'/cmd_vel': [(4.95, 0.0, 0.2), (5.1, 0.0, -0.1), (5.3, 0.0, 0.0)]})
    f = mg.befehle_bei_verlust(wechsel, bereit, 1.0, 12.0)['fenster'][0]
    assert f['cmd_vel_anfahren'] == 1 and f['erfuellt'] is False
    rueck = dict(gut, **{'/cmd_vel': [(4.95, 0.1, 0.0), (5.1, -0.05, 0.0), (5.3, 0.0, 0.0)]})
    assert not mg.befehle_bei_verlust(rueck, bereit, 1.0, 12.0)['erfuellt']
    # geprüft: der Regler sendete nach dem Fallen weiter ungleich null (das Tor hatte etwas
    # zu sperren); in Bewegung: der letzte Befehl am Antrieb vor dem Fallen war ungleich null
    r = mg.befehle_bei_verlust(gut, bereit, 1.0, 12.0)
    assert r['geprueft'] is False and r['in_bewegung'] is True and r['laengs'] is True
    regler = dict(gut, **{'/cmd_vel_nav_raw': [(4.9, 0.1, 0.0), (5.2, 0.1, 0.0)]})
    r = mg.befehle_bei_verlust(regler, bereit, 1.0, 12.0)
    assert r['geprueft'] is True and r['fenster'][0]['regler_nicht_null'] == 1
    leer = mg.befehle_bei_verlust(regler, [(0.0, True)], 1.0, 12.0)
    assert leer['erfuellt'] and leer['fenster'] == [] and leer['geprueft'] is False
    drehen = dict(gut, **{'/cmd_vel': [(4.95, 0.0, 0.2), (5.1, 0.0, 0.1), (5.3, 0.0, 0.0)]})
    r = mg.befehle_bei_verlust(drehen, bereit, 1.0, 12.0)
    assert r['erfuellt'] and r['in_bewegung'] and r['laengs'] is False
    # Nachbesserung nach der Gegenprüfung (wf_pruefen_g1_sprung_halt_1): ein Befehl, den das
    # Tor vor dem Fallen sandte, kommt 2 ms danach mit etwas mehr Drehrate am Antrieb an; er
    # war unterwegs (Frist wie am Ausgang des Tors) und zählt zur Basis des Bremsens
    flug = dict(gut, **{'/cmd_vel': [(4.95, 0.1, -0.1033), (5.002, 0.1, -0.1049),
                                      (5.05, 0.085, -0.0892), (5.1, 0.07, -0.0734),
                                      (5.35, 0.0, 0.0)]})
    f = mg.befehle_bei_verlust(flug, bereit, 1.0, 12.0)['fenster'][0]
    assert f['erfuellt'] and f['cmd_vel_anfahren'] == 0 and f['unterwegs'] == 1
    assert f['cmd_vel_vor_fall'] == [0.1, -0.1033] and f['cmd_vel_bei_fall'] == [0.1, -0.1049]
    # nach der Frist bleibt mehr Betrag Anfahren; ein Vorzeichenwechsel auch innerhalb der Frist
    spaet = dict(gut, **{'/cmd_vel': [(4.95, 0.1, -0.1033), (5.02, 0.1, -0.1049),
                                       (5.35, 0.0, 0.0)]})
    assert mg.befehle_bei_verlust(spaet, bereit, 1.0, 12.0)['fenster'][0]['cmd_vel_anfahren'] == 1
    kehrt = dict(gut, **{'/cmd_vel': [(4.95, 0.1, -0.1), (5.004, 0.1, 0.05), (5.35, 0.0, 0.0)]})
    assert mg.befehle_bei_verlust(kehrt, bereit, 1.0, 12.0)['fenster'][0]['cmd_vel_anfahren'] == 1


def test_befehle_ohne_bestaetigung_und_annahme():
    proben = [_probe(1.0, 'confirmed'), _probe(1.5, 'refuted'), _probe(2.0, 'supported'),
              _probe(2.5, 'confirmed')]
    befehle = {'/cmd_vel_nav': [(1.2, 0.1, 0.0), (1.7, 0.0, 0.0), (1.8, 0.1, 0.0),
                                (2.7, 0.1, 0.0)],
               '/cmd_vel': [(2.2, 0.0, 0.2)]}
    r = mg.befehle_ohne_bestaetigung(befehle, proben, 1.0, 5.0)
    assert r['je_thema'] == {'/cmd_vel_nav': 1, '/cmd_vel': 1} and not r['erfuellt']
    assert r['erste_s']['/cmd_vel_nav'] == [1.8]
    assert mg.befehle_ohne_bestaetigung(befehle, proben, 2.5, 5.0)['erfuellt']
    # vor der ersten Probe: keine Aussage, kein Befund
    assert mg.befehle_ohne_bestaetigung({'/cmd_vel': [(0.5, 0.1, 0.0)]}, proben, 0.0,
                                        5.0)['erfuellt']
    missionen = [(10.0, 'running', 'f', '', GO), (20.0, 'success', 'f', '', GO),
                 (30.0, 'running', 'f', '', GO), (35.0, 'failed', 'f', '', GO)]
    gut = [_probe(9.0, 'confirmed'), _probe(9.5, 'confirmed')]
    a = mg.annahme_nur_bestaetigt(missionen, gut + [_probe(29.9, 'refuted')], 0.0, 40.0)
    assert [x['erfuellt'] for x in a['annahmen']] == [True, False] and not a['erfuellt']
    assert a['anzahl'] == mg.HALTEREGEL['confirm_count'] == 2
    # nur eine confirmed vor dem Beginn reicht nicht; skipped zählt nicht als gewertet
    assert not mg.annahme_nur_bestaetigt(missionen, gut[1:], 0.0, 15.0)['erfuellt']
    assert mg.annahme_nur_bestaetigt(missionen, gut + [_probe(9.8, 'skipped')], 0.0,
                                     15.0)['erfuellt']
    gestuetzt = gut + [_probe(9.9, 'supported')]
    assert not mg.annahme_nur_bestaetigt(missionen, gestuetzt, 0.0, 15.0)['erfuellt']
    assert mg.annahme_nur_bestaetigt(missionen, [], 0.0, 5.0)['erfuellt']
    # Gegenprüfung (wf_pruefen_g1_fahrt_falsch_1): Probe refuted 24,700 s, Mission 24,719 s,
    # der Wächter meldet das Urteil erst 24,823 s. Die alte Messung las die Zeile von
    # 19,223 s (confirmed) und war erfüllt; die Messung an den Proben nicht.
    proben = [_probe(23.667, 'confirmed'), _probe(24.031, 'confirmed'), _probe(24.7, 'refuted')]
    waechter = [_w(19.223, True), _w(24.823, True, urteil='refuted')]
    lauf = [(24.719, 'running', 'f', '', GO), (27.195, 'canceled', 'f', '', GO)]
    b = mg.annahme_nur_bestaetigt(lauf, proben, 20.0, 30.0, waechter=waechter,
                                  falsche_lage=[(24.21, 32.278)])
    assert not b['erfuellt'] and b['annahmen'][0]['waechter_wie_produkt']['erfuellt'] is True
    assert b['annahmen'][0]['waechter_wie_produkt']['waechter_s'] == 19.223
    assert b['bei_falscher_lage'] == 1 and b['bei_falscher_lage_s'] == [24.719]
    # nach einem Sprung zählen nur Proben, deren Scan nach dem Ende des Tragens liegt
    vor = [_probe(23.0, 'confirmed'), _probe(23.5, 'confirmed')]
    lauf2 = [(24.0, 'running', 'f', '', GO)]
    assert mg.annahme_nur_bestaetigt(lauf2, vor, 0.0, 30.0)['erfuellt']
    assert not mg.annahme_nur_bestaetigt(lauf2, vor, 0.0, 30.0, spruenge=[(22.9, 23.2)])[
        'erfuellt']
    mit_scan = [p[:5] + (23.3,) + p[6:] for p in vor]
    assert mg.annahme_nur_bestaetigt(lauf2, mit_scan, 0.0, 30.0, spruenge=[(22.9, 23.2)])[
        'erfuellt']
    # übersehen: confirmed an falscher Lage erfüllt, wird aber einzeln gezählt
    c = mg.annahme_nur_bestaetigt(lauf2, vor, 0.0, 30.0, falsche_lage=[(23.0, 30.0)])
    assert c['erfuellt'] and c['bei_falscher_lage'] == 1


def test_texte_nie_in_status_log_und_mission_manager():
    text = ('[localization_guard-5] [WARN] [1003.500000] [localization_guard]: '
            'Laufende Lagepruefung: Standort verloren; Freigabe bleibt gesperrt\n'
            '[mission_manager-9] [INFO] [1004.000000] [mission_manager]: verloren im Log\n')
    waechter = [_w(1.0, True), _w(2.0, False, 'lost', 'unconfirmed',
                                  'Standort seit 0,30 m nicht mehr streng bestaetigt',
                                  ende='Standort verloren')]
    mission = [_m(3.0, 'failed', 'lokalisierung_verloren',
                  'Raumfahrt beendet: Standort nicht mehr bestätigt (Neues im Blick).')]
    r = mg.texte_nie(['verloren'], waechter, mission, text, 1000.0)
    quellen = sorted(x[0] for x in r['treffer'])
    # seit der Gegenprüfung auch das Log des mission_manager
    assert quellen == ['mission_manager.log', 'waechter.epoche_ende', 'waechter.log']
    assert not r['erfuellt']
    # Phase des mission_manager (Zustandsname für jeden Verlust) zählt nicht; Phase lost mit
    # unconfirmed (Neues im Blick, Entscheidung 3.12 a) ist nicht „verloren“; bis zum Ende
    # der Beobachtung
    assert mg.texte_nie(['verloren'], waechter[:1], mission, '', 1000.0)['erfuellt']
    neues = [_w(2.0, False, 'lost', 'unconfirmed', 'Neues im Blick', freigabe='unconfirmed',
                verloren=True)]
    assert mg.texte_nie(['verloren'], neues, mission)['erfuellt']
    # Phase lost und pose_check.lost mit refuted gelten als „Standort verloren“, auch ohne Text
    stumm = [_w(2.0, False, 'lost', 'refuted', None, freigabe='refuted', verloren=True)]
    r = mg.texte_nie(['verloren'], stumm, [])
    assert sorted(x[0] for x in r['treffer']) == ['waechter.phase_lost',
                                                  'waechter.pose_check_lost']
    # Ausgabe des Werkzeugs: Texte zählen, Phasennamen nicht
    werkzeug = ('[   5,2 s] Mission: läuft (running), Phase lokalisierung_verloren: '
                'Lokalisierungsfreigabe fehlt\n')
    assert mg.texte_nie(['verloren'], [], [], werkzeug_text=werkzeug)['erfuellt']
    r = mg.texte_nie(['verloren'], [], [], werkzeug_text=werkzeug + 'Ende: Standort verloren\n')
    assert r['treffer'] == [['raumauftrag.log', None, 'Ende: Standort verloren']]
    assert mg.texte_nie(['verloren'], waechter, [], text, 1000.0, bis=1.5)['erfuellt']
    assert mg.texte_nie(['VERLOREN'], [], [_m(1.0, ablehnung='Standort verloren')])[
        'treffer'][0][0] == 'mission_manager.ablehnung'
    assert mg.waechter_log(text, 1000.0) == [
        (3.5, 'Laufende Lagepruefung: Standort verloren; Freigabe bleibt gesperrt')]


def test_halteregel_gegen_den_waechter():
    halte = {'erste_freigabe_s': 3.05, 'gesperrt': [[10.0, 12.0, 'refuted', 'x']],
             'verloren': [[10.0, 'refuted']]}
    gleich = [_w(1.0, False, 'start', 'other', freigabe=None), _w(2.0, False, 'unchecked',
                                                                   'other'),
              _w(3.0, True), _w(10.1, False, 'lost', 'refuted', freigabe='refuted',
                                verloren=True)]
    v = mg.halteregel_vergleich(halte, gleich, bis=12.0)
    assert v['abweichungen'] == [] and v['erste_freigabe_waechter_s'] == 3.0
    assert v['verloren_waechter_s'] == 10.1 and v['verloren_nachgerechnet_s'] == 10.0
    # Der Wächter sperrt 1 s länger als die Nachrechnung
    anders = gleich[:3] + [_w(10.1, False, 'lost', 'refuted', freigabe='refuted'),
                           _w(13.0, True)]
    v = mg.halteregel_vergleich(halte, anders, bis=14.0)
    assert len(v['abweichungen']) == 1 and v['abweichungen'][0][:2] == [12.0, 13.0]
    assert v['abweichung_s'] == pytest.approx(1.0)
    assert mg.halteregel_vergleich({}, [])['abweichungen'] == []
    assert mg.halteregel_vergleich({'erste_freigabe_s': None}, [_w(1.0, False)])[
        'abweichungen'] == []


def test_halteregel_vergleich_mit_art_und_verzoegerung():
    """Seit der Gegenprüfung: die Art (confirmed gegen supported) wird mitverglichen, und die
    Verzögerung von der Probe zum Status je Wechsel des Urteils steht daneben."""
    halte = {'erste_freigabe_s': 3.0, 'gesperrt': [], 'verloren': [],
             'arten': [[3.0, 'confirmed'], [6.0, 'supported']]}
    # frei/gesperrt gleich (beide frei), aber der Wächter hält confirmed bis 8,0 s
    waechter = [_w(3.0, True), _w(8.0, True, freigabe='supported', urteil='supported')]
    v = mg.halteregel_vergleich(halte, waechter, bis=10.0)
    assert v['abweichungen'] == [] and v['art_verglichen'] is True
    assert v['abweichungen_art'] == [[6.0, 8.0, 'confirmed', 'supported']]
    assert v['abweichung_art_s'] == pytest.approx(2.0)
    # ohne Arten der Nachrechnung (alte Läufe): kein Vergleich der Art
    alt = mg.halteregel_vergleich({k: v for k, v in halte.items() if k != 'arten'}, waechter,
                                  bis=10.0)
    assert alt['art_verglichen'] is False and alt['abweichungen_art'] == []
    # Verzögerung: Probe 4,0 refuted, Status mit refuted 4,15; Probe 5,0 confirmed, Status 5,1
    proben = [_probe(3.5, 'confirmed'), _probe(4.0, 'refuted'), _probe(4.5, 'skipped'),
              _probe(5.0, 'confirmed'), _probe(6.0, 'supported')]
    w2 = [_w(3.0, True), _w(4.15, True, urteil='refuted'), _w(5.1, True)]
    d = mg.status_verzoegerung(proben, w2)
    assert d['werte_s'] == [0.15, 0.1] and d['ohne_status'] == 1   # supported fehlt
    assert d['max_s'] == 0.15 and d['wechsel'] == 3
    assert mg.halteregel_vergleich(halte, w2, bis=10.0, proben=proben)['verzoegerung'] == d
    # die Nachrechnung schreibt die Arten ab der ersten Freigabe
    proben3 = [_probe(t, 'confirmed') for t in (0.5, 1.0, 1.5)] + [_probe(2.0, 'supported')]
    h = mg.halteregel_nachrechnen(proben3, _fahrt([(3.0, 0.0, 0.0)]), t_ende=2.6)
    assert h['arten'][0][1] == 'confirmed' and h['arten'][0][0] == h['erste_freigabe_s']


def test_standort_messen_und_erwartet_pruefen():
    waechter = [_w(1.0, True)]
    r = mg.standort_messen(waechter, [], [(0.0, True)], {}, _fahrt([(2.0, 0, 0)]), [], [],
                           ab=0.5, bis=2.0, woerter=['verloren'])
    assert set(r) == {'freigabe_durch_lagepruefung', 'schatten', 'ready_false',
                      'befehle_bei_verlust', 'befehle_ohne_bestaetigung', 'annahme', 'texte'}
    assert 'texte' not in mg.standort_messen(waechter, [], [], {}, [], [], [])
    kaputt = mg.standort_messen([(1.0,)], [], [], {}, [], [], [])
    assert '#fehler' in kaputt['freigabe_durch_lagepruefung']
    pruefen = mg.schalter_voll({'wiederfinden': 'pruefen'})
    beob = mg.schalter_voll({'wiederfinden': 'beobachten'})
    plan = [{'id': 'v1', 'art': 'versetzen'}]
    gut = {'freigabe_nie_durch_lagepruefung': True, 'schatten_nie': True,
           'erster_start_frei': True, 'kein_fahrbefehl_bei_verlust': True,
           'annahme_nur_bestaetigt': True, 'text_nie': ['verloren'],
           'ready_false_binnen_s': {'frist_aus': ['localization_guard', 'pose_check_timeout_s']},
           'kein_fahrbefehl_ohne_bestaetigung': True}
    mg.erwartet_lagepruefung_pruefen(gut, pruefen, plan)
    assert set(mg.ERWARTET_STANDORT) == set(gut)
    assert set(mg.ERWARTET_STANDORT) <= set(mg.ERWARTET_LAGEPRUEFUNG)
    for erwartet, voll, ereignisse, text in (
            ({'schatten_nie': True}, mg.schalter_voll(), (), 'ab beobachten'),
            ({'schatten_nie': True}, beob, (), 'ab pruefen'),
            ({'schatten_nie': 'ja'}, pruefen, (), 'nur true'),
            ({'ready_false_binnen_s': -1}, pruefen, plan, 'Zahl ab 0'),
            ({'ready_false_binnen_s': 2.0}, pruefen, (), 'Bezug'),
            ({'kein_fahrbefehl_ohne_bestaetigung': True}, pruefen, (), 'Bezug'),
            ({'text_nie': []}, pruefen, (), 'Liste'),
            ({'text_nie': 'verloren'}, pruefen, (), 'Liste')):
        with pytest.raises(ValueError, match=text):
            mg.erwartet_lagepruefung_pruefen(erwartet, voll, ereignisse)
    assert mg.fristen_noetig({'ready_false_binnen_s': {
        'frist_aus': ['localization_guard', 'pose_check_timeout_s']}}) == [
        ('localization_guard', 'pose_check_timeout_s')]


def test_ende_eins_von():
    liste = [{'mission': 'success'}, {'mission': 'failed', 'meldung_beginnt': 'Weg versperrt'}]
    assert mg.ende_eins_von_pruefen(liste) == liste
    assert mg.ende_eins_von({'endzustand': 'success', 'meldung': 'Raumziel erreicht.'}, liste)
    assert mg.ende_eins_von({'endzustand': 'failed', 'meldung': 'Weg versperrt: x'}, liste)
    assert not mg.ende_eins_von({'endzustand': 'failed', 'meldung': 'Raumfahrt beendet: x'},
                                liste)
    assert not mg.ende_eins_von({}, liste) and not mg.ende_eins_von(None, liste)
    for falsch, text in (([], 'nichtleere'), ([{'mission': 'gut'}], 'mission'),
                         ([{'mission': 'failed', 'meldung_beginnt': ''}], 'Text'),
                         ([{'mission': 'failed', 'x': 1}], 'nur mission')):
        with pytest.raises(ValueError, match=text):
            mg.ende_eins_von_pruefen(falsch)
    mg.erwartet_s6_pruefen({'ende_eins_von': liste})
    with pytest.raises(ValueError, match='ende_eins_von'):
        mg.erwartet_s6_pruefen({'ende_eins_von': [{'mission': 'gut'}]})


def test_bezug_ist_das_erste_versetzen():
    """Nachbesserung nach der Gegenprüfung: Steht vor dem Versetzen ein anderes Ereignis (Halt
    an einer Sperre in wf_sprung_in_fahrt mitten in der Fahrt), ist der Bezug das Versetzen;
    ohne Versetzen das erste ausgeführte Ereignis wie vorher; nicht ausgeführte zählen nicht."""
    plan = [{'id': 's1', 'art': 'sperre', 'ausgefuehrt': True, 't_s': 42.647},
            {'id': 'v1', 'art': 'versetzen', 'ausgefuehrt': True, 't_s': 45.674}]
    assert mg.bezug_aus_plan(plan) == 45.674
    assert mg.bezug_aus_plan(plan[:1]) == 42.647
    assert mg.bezug_aus_plan([dict(plan[1], ausgefuehrt=False), plan[0]]) == 42.647
    assert mg.bezug_aus_plan([]) is None and mg.bezug_aus_plan(None) is None
    zwei = plan + [{'id': 'v2', 'art': 'versetzen', 'ausgefuehrt': True, 't_s': 50.0}]
    assert mg.bezug_aus_plan(zwei) == 45.674


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe suchen (Simulation Commit 20)
# ---------------------------------------------------------------------------
SUCHEN = ('wiederfinden', 'suchen')
ABLAUF = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'relocalization_policy.py'


def _ablauf_modul():
    pfad = REPO / 'src' / 'robot_navigation'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    from robot_navigation import relocalization_policy
    return relocalization_policy


def _vorgaben_mit_namen(pfad, funktion, modul):
    """{Parameter: Vorgabe} der declare_parameter in ``funktion``; Namen als Vorgabe werden aus
    ``modul`` (relocalization_policy) oder als Konstante der Datei aufgelöst (ast); bei
    „X if Schalter else Y“ gilt Y, die Vorgabe ohne den Schalter."""
    import ast
    baum = ast.parse(pfad.read_text(encoding='utf-8'))
    aus = {}
    for k in ast.walk(baum):
        if isinstance(k, ast.FunctionDef) and k.name == funktion:
            for x in ast.walk(k):
                if (isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                        and x.func.attr == 'declare_parameter' and len(x.args) == 2
                        and isinstance(x.args[0], ast.Constant)):
                    wert = x.args[1]
                    if isinstance(wert, ast.IfExp):
                        wert = wert.orelse
                    if isinstance(wert, ast.Constant):
                        aus[x.args[0].value] = wert.value
                    elif isinstance(wert, ast.Name) and hasattr(modul, wert.id):
                        aus[x.args[0].value] = getattr(modul, wert.id)
                    else:
                        aus[x.args[0].value] = _konstante(pfad, wert.id)
    return aus


def test_suchen_nachweis_wie_kern_und_waechter():
    """Nachweis suchen: Knotensatz wie heute; Lokalisierer und mission_manager wie pruefen;
    beim Wächter dazu auto_relocalization true (WIEDERFINDEN_SCHALTER des Kerns und des
    Prüfwerkzeugs ab suchen) und genau die Vorgaben, die er erst mit dem Schalter deklariert
    (_setup_relocalization, Werte aus relocalization_policy und dem Dienst der Kostenkarte)."""
    eintrag = mg.SCHALTER_NACHWEIS[SUCHEN]
    pruefen = mg.SCHALTER_NACHWEIS[PRUEFEN]['parameter']
    assert eintrag['knoten'] == () and 'knoten_fehlen' not in eintrag
    p = eintrag['parameter']
    assert set(p) == set(pruefen)
    assert p['global_scan_localizer'] == pruefen['global_scan_localizer']
    assert p['mission_manager'] == pruefen['mission_manager']
    stufen = _konstante(KERN, 'WIEDERFINDEN_STUFEN')
    schalter = _konstante(KERN, 'WIEDERFINDEN_SCHALTER')
    gesetzt = {(k, n) for ab, k, n in schalter if stufen.index('suchen') >= stufen.index(ab)}
    assert gesetzt == {(k, n) for k, n, ab in rp.WIEDERFINDEN_SCHALTER
                       if rp.wiederfinden_rang('suchen') >= rp.wiederfinden_rang(ab)}
    assert ('localization_guard', 'auto_relocalization') in gesetzt
    for knoten, name in gesetzt:
        assert p[knoten][name] is True, (knoten, name)
    neu = _vorgaben_mit_namen(WAECHTER, '_setup_relocalization', _ablauf_modul())
    assert set(p['localization_guard']) == set(pruefen['localization_guard']) | set(neu)
    for name, wert in neu.items():
        assert mg.wert_gleich(p['localization_guard'][name], wert), name
    for name, wert in pruefen['localization_guard'].items():
        if name != 'auto_relocalization':
            assert p['localization_guard'][name] == wert, name
    assert neu['local_costmap_clear_service'] == mg.LOKALE_KOSTENKARTE_LEEREN
    # Wirksam nur mit allen Werten; ein Wächter der Stufe pruefen (Schalter false) nicht
    s = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'suchen'}))
    graph = ['/global_scan_localizer', '/localization_guard', '/mission_manager']
    werte = {k: dict(v) for k, v in p.items()}
    assert mg.nachweis_pruefen(s, graph, werte)['wirksam']
    alt = dict(werte, localization_guard=dict(werte['localization_guard'],
                                              auto_relocalization=False))
    assert mg.nachweis_pruefen(s, graph, alt)['gruende'] == [
        'localization_guard.auto_relocalization: False statt True']
    ohne = dict(werte, localization_guard={n: w for n, w in werte['localization_guard'].items()
                                           if n != 'relocalization_pause_s'})
    assert not mg.nachweis_pruefen(s, graph, ohne)['wirksam']
    assert mg.schalter_tabellen_pruefen() == []
    assert rs.schalter_vorab(mg.schalter_voll({'wiederfinden': 'suchen'})) == []
    assert rs.start_argumente('k.yaml', 'z.yaml', mg.schalter_voll(
        {'wiederfinden': 'suchen'}))[-1] == 'wiederfinden:=suchen'
    # pruefen bleibt wie auf cded7d9: Wächter mit auto_relocalization false
    assert pruefen['localization_guard']['auto_relocalization'] is False
    assert 'relocalization_pause_s' not in pruefen['localization_guard']


def test_suchen_kette_wie_raumfahrt_pruefen_und_wie_pruefen():
    """Kette suchen: dieselben Quellen und Empfänger wie raumfahrt_pruefen ab suchen (dort
    nichts Neues gegenüber pruefen); Soll und Statusthemen gleich pruefen; aus, beobachten
    und pruefen unverändert."""
    rang = rp.wiederfinden_rang
    eintrag = mg.KETTE_SCHALTER[SUCHEN]
    assert eintrag == mg.KETTE_SCHALTER[PRUEFEN]
    assert eintrag['sender'] == {thema: (sender,) for thema, (sender, ab)
                                 in rp.WIEDERFINDEN_QUELLEN.items()
                                 if rang('suchen') >= rang(ab)}
    assert eintrag['empfaenger_mit'] == {
        thema: (knoten,) for thema, (knoten, ab) in rp.WIEDERFINDEN_EMPFAENGER.items()
        if not thema.startswith('/cmd_vel') and rang('suchen') >= rang(ab)}
    suchen = mg.schalter_voll({'wiederfinden': 'suchen'})
    pruefen = mg.schalter_voll({'wiederfinden': 'pruefen'})
    assert mg.kette_soll(suchen) == mg.kette_soll(pruefen)
    assert mg.kette_soll(suchen)['/cmd_vel_nav']['empfaenger'] == tuple(sorted(
        rp.erwartete_empfaenger('/cmd_vel_nav', 'suchen')))
    assert mg.status_stumm_soll(suchen) == (mg.UMSEHEN_FENSTER_THEMA, mg.UMSEHEN_STATUS_THEMA,
                                            mg.FREIKOMMEN_TOR_STAND_THEMA,
                                            mg.FREIKOMMEN_STAND_THEMA)    # seit F14
    assert mg.tor_eingaenge(suchen) == ()
    assert mg.schalter_tabellen_pruefen() == []
    # Module: der Ablauf steht schon in der Liste (Pflichtvergleich ab suchen)
    assert 'robot_navigation.relocalization_policy' in mg.KNOTEN_MODULE_SCHALTER['wiederfinden']
    assert rp.WIEDERFINDEN_PFLICHT['Wiederfinden-Ablauf'] == 'suchen'


def test_waechter_phasen_und_ablauf_nur_ab_suchen():
    assert mg.WAECHTER_PHASEN == _ablauf_modul().PHASES
    assert not mg.ablauf_aufzeichnen(mg.schalter_voll())
    for stufe in ('beobachten', 'pruefen'):
        assert not mg.ablauf_aufzeichnen(mg.schalter_voll({'wiederfinden': stufe})), stufe
    for stufe in ('suchen', 'umsehen'):
        assert mg.ablauf_aufzeichnen(mg.schalter_voll({'wiederfinden': stufe})), stufe


def _relocalization(**mehr):
    block = {'phase': 'searching', 'cause': 'refuted', 'reason': 'x', 'episode': 2,
             'failed_orders': 1, 'orders_max': 2, 'look_around_step': 0,
             'look_around_steps': None, 'help_reason': None, 'help_text': None, 'hold': False,
             'displacement_suspected': True, 'order': 'running', 'order_result': None,
             'check_verdict': 'refuted', 'search_possible_here': True, 'standing': True,
             'initial_start': False, 'error': None,
             'local_costmap_clear': {'service': mg.LOKALE_KOSTENKARTE_LEEREN, 'requests': 1,
                                     'failures': 0, 'result': 'ok', 'reason': 'Standort verloren',
                                     'detail': None, 'age_seconds': 1.0}}
    block.update(mehr)
    return block


def test_ablauf_zeile_liest_den_block_des_waechters():
    """ablauf_zeile liest genau Felder, die localization_guard._relocalization_status sendet
    (Schlüssel mit ast gelesen); ohne Block (Wächter unter suchen) keine Zeile."""
    import ast
    baum = ast.parse(WAECHTER.read_text(encoding='utf-8'))
    funktion = next(k for k in ast.walk(baum)
                    if isinstance(k, ast.FunctionDef) and k.name == '_relocalization_status')
    rueck = next(k for k in ast.walk(funktion) if isinstance(k, ast.Return))
    # (ein Eintrag {**persistent}: seit KONZEPT 10.42 die Felder der beharrlichen Suche)
    schluessel = {s.value for s in rueck.value.keys if s is not None}
    kk = next(v for s, v in zip(rueck.value.keys, rueck.value.values)
              if s is not None and s.value == 'local_costmap_clear')
    kk_schluessel = {s.value for s in kk.keys}
    gelesen = {'phase', 'episode', 'failed_orders', 'orders_max', 'cause',
               'displacement_suspected', 'help_reason', 'help_text', 'order', 'order_result',
               'check_verdict', 'search_possible_here', 'standing', 'initial_start', 'hold',
               'error'}
    assert gelesen <= schluessel, gelesen - schluessel
    assert {'requests', 'failures', 'result'} <= kk_schluessel
    z = mg.ablauf_zeile({'relocalization': _relocalization()}, 12.3456)
    assert len(z) == len(mg.ABLAUF_SPALTEN)
    zeile = dict(zip(mg.ABLAUF_SPALTEN, z))
    assert zeile == {'t_s': 12.346, 'phase': 'searching', 'fall': 2, 'gescheitert': 1,
                     'auftraege_max': 2, 'ursache': 'refuted', 'versetzen_vermutet': True,
                     'hilfe_grund': None, 'hilfe_text': None, 'auftrag': 'running',
                     'auftrag_ergebnis': None, 'urteil': 'refuted', 'suche_hier_moeglich': True,
                     'steht': True, 'erster_start': False, 'haelt': False, 'fehler': None,
                     'kostenkarte_anfragen': 1, 'kostenkarte_fehler': 0,
                     'kostenkarte_ergebnis': 'ok'}
    assert mg.ablauf_zeile({'ready': True}, 1.0) is None
    assert mg.ablauf_zeile('kein Objekt', 1.0) is None
    assert mg.ablauf_zeile({'relocalization': _relocalization(episode=True)}, 1.0)[2] is None


def _logzeile(t, text, knoten='localization_guard', stufe='WARN'):
    return f'[{knoten}-7] [{stufe}] [{1000.0 + t:.6f}] [{knoten}]: {text}'


def test_ablauf_log_texte_wie_im_waechter():
    """Die Anfänge der Zeilen stehen wörtlich im Wächter (Konstanten mit ast); Suchauftrag
    mit n, m und Fall; andere Knoten und Zeilen zählen nicht."""
    konstanten = {name: _konstante(WAECHTER, name) for name in (
        'RELOCALIZATION_ORDER_LOG', 'RELOCALIZATION_NEEDS_HELP_LOG',
        'RELOCALIZATION_RECOVERED_LOG', 'RELOCALIZATION_LOSS_LOG',
        'RELOCALIZATION_MAP_CHANGE_LOG', 'COSTMAP_CLEAR_LOG', 'COSTMAP_CLEARED_LOG',
        'COSTMAP_CLEAR_FAILED_LOG')}
    anfaenge = dict(mg.ABLAUF_LOG)
    assert anfaenge['suchauftrag'] == konstanten['RELOCALIZATION_ORDER_LOG']
    assert anfaenge['braucht_hilfe'] == konstanten['RELOCALIZATION_NEEDS_HELP_LOG']
    assert anfaenge['wiedergefunden'] == konstanten['RELOCALIZATION_RECOVERED_LOG']
    assert konstanten['RELOCALIZATION_LOSS_LOG'].startswith(anfaenge['freigabe_entzogen'])
    assert konstanten['RELOCALIZATION_MAP_CHANGE_LOG'].startswith(anfaenge['kartenwechsel'])
    assert anfaenge['kostenkarte_anfrage'] == konstanten['COSTMAP_CLEAR_LOG']
    assert anfaenge['kostenkarte_geleert'] == konstanten['COSTMAP_CLEARED_LOG']
    assert anfaenge['kostenkarte_nicht_geleert'] == konstanten['COSTMAP_CLEAR_FAILED_LOG']
    # wie raumfahrt_pruefen.WAECHTER_ZAEHLER (dieselben Zeilen zählt das Werkzeug)
    for art, text in rp.WAECHTER_ZAEHLER:
        assert any(text.startswith(a) or a.startswith(text) for _, a in mg.ABLAUF_LOG), art
    text = '\n'.join([
        _logzeile(5.0, 'Wiederfinden: Freigabe entzogen; neue Suche im Stand, sobald Amadeus '
                       'steht: Laser passt nicht'),
        _logzeile(5.1, 'Lokale Kostenkarte wird geleert (Standort verloren) ueber /x.'),
        _logzeile(5.2, 'Lokale Kostenkarte geleert (Standort verloren).', stufe='INFO'),
        _logzeile(6.5, 'Wiederfinden: Suchauftrag 1 von 2 (Fall 3): globale ...'),
        _logzeile(6.6, 'Wiederfinden: Phase searching: x'),
        _logzeile(7.0, 'Lokale Kostenkarte nicht geleert (x): Dienst nicht verfuegbar.'),
        _logzeile(9.0, 'Wiederfinden: braucht Hilfe: Braucht Hilfe: keine eindeutige Stelle'),
        _logzeile(9.5, 'Wiederfinden: Suchauftrag 1 von 2 (Fall 3)', knoten='mission_manager'),
        _logzeile(20.0, 'Wiederfinden: Standort wiedergefunden.')])
    log = mg.ablauf_log(text, 1000.0)
    assert [x[1] for x in log] == ['freigabe_entzogen', 'kostenkarte_anfrage',
                                   'kostenkarte_geleert', 'suchauftrag', 'kostenkarte_nicht_geleert',
                                   'braucht_hilfe', 'wiedergefunden']
    assert log[3][0] == 6.5 and log[3][3] == [1, 2, 3]
    assert mg.ablauf_log(text, 1000.0, bis=8.0)[-1][1] == 'kostenkarte_nicht_geleert'


def _plan_versetzen(*eintraege):
    return [{'id': k, 'art': 'versetzen', 'ausgefuehrt': True, 't_s': t,
             'info': {'sprung': {'tragen_s': tragen}}} for k, t, tragen in eintraege]


def test_versetzungen_messen_fenster_freigabe_lage_befehle():
    """Je Versetzen: Fallen von ready (oder schon false), Freigabe danach, Lagefehler ab der
    Freigabe bei ready true, Suchaufträge und Befehle bis zur Freigabe im Fenster."""
    plan = _plan_versetzen(('v1', 10.0, 0.5), ('v2', 40.0, None)) + [
        {'id': 'n', 'art': 'notaus', 'ausgefuehrt': True, 't_s': 5.0}]
    bereit = [(1.0, True), (11.5, False), (24.0, True), (60.0, False)]
    lage = [(t, 0.05 if t < 30 else 0.12, 0.01, t < 11.5 or 24 <= t < 60, 'idle')
            for t in (10.0, 12.0, 24.0, 25.0, 39.0, 41.0, 61.0)]
    befehle = {'/cmd_vel_nav': [(12.0, 0.0, 0.0), (26.0, 0.1, 0.0)],
               '/cmd_vel': [(12.0, 0.0, 0.0), (50.0, 0.0, 0.2)]}
    log = [[15.0, 'suchauftrag', 'x', [1, 2, 2]], [24.1, 'wiedergefunden', 'x'],
           [62.0, 'suchauftrag', 'x', [1, 2, 3]]]
    f1, f2 = mg.versetzungen_messen(plan, bereit, lage, befehle, log, 70.0)
    assert (f1['id'], f1['bis_s'], f1['tragen_s']) == ('v1', 40.0, 0.5)
    assert f1['verlust_nach_s'] == 1.5 and f1['frei_nach_s'] == 14.0
    assert not f1['freigabe_blieb'] and f1['ready_vorher'] is True
    assert f1['lagefehler_bei_freigabe_m'] == 0.05 and f1['lagefehler_max_m'] == 0.12
    assert f1['lage_proben'] == 3
    assert f1['suchauftraege'] == 1 and f1['wiedergefunden'] == 1
    assert f1['befehle_bis_freigabe'] == {'/cmd_vel_nav': 0, '/cmd_vel': 0}
    # v2: ready war true, fiel bei 60 und kam nicht wieder; Befehle bis zum Fensterende
    assert f2['verlust_nach_s'] == 20.0 and f2['frei_nach_s'] is None
    assert f2['lagefehler_max_m'] is None and f2['lage_proben'] == 0
    assert f2['befehle_bis_freigabe'] == {'/cmd_vel_nav': 0, '/cmd_vel': 1}
    assert f2['befehle_erste_s']['/cmd_vel'] == [50.0]
    # Freigabe blieb: kein Fallen im Fenster
    blieb = mg.versetzungen_messen(_plan_versetzen(('v', 10.0, None)), [(1.0, True)], lage,
                                   {}, [], 30.0)[0]
    assert blieb['freigabe_blieb'] and blieb['frei_nach_s'] is None
    # schon false beim Versetzen (Schieben aus needs_help): Freigabe ab dem Versetzen
    schon = mg.versetzungen_messen(_plan_versetzen(('s', 30.0, 1.0)),
                                   [(1.0, True), (11.5, False), (45.0, True)], lage, {}, [],
                                   70.0)[0]
    assert schon['verlust_nach_s'] == 0.0 and schon['frei_nach_s'] == 15.0
    assert mg.versetzungen_messen([], bereit, lage, befehle, log, 70.0) == []


def _ablauf_zeilen(*folge):
    """(t, phase, auftrag, fall, gescheitert) -> Zeilen nach ABLAUF_SPALTEN."""
    aus = []
    for t, phase, auftrag, fall, gescheitert in folge:
        z = dict.fromkeys(mg.ABLAUF_SPALTEN)
        z.update(t_s=t, phase=phase, auftrag=auftrag, fall=fall, gescheitert=gescheitert,
                 auftraege_max=2)
        aus.append(tuple(z[s] for s in mg.ABLAUF_SPALTEN))
    return aus


def _probe(t, urteil):
    z = dict.fromkeys(mg.LAGEPRUEFUNG_SPALTEN)
    z.update(t_s=t, urteil=urteil)
    return tuple(z[s] for s in mg.LAGEPRUEFUNG_SPALTEN)


def test_annahmen_messen_von_annahme_bis_freigabe_oder_ende():
    zeilen = _ablauf_zeilen(
        (2.0, 'start', 'accepted', 1, 0), (3.0, 'localized', 'accepted', 1, 0),
        (12.0, 'lost', 'accepted', 2, 0), (14.0, 'searching', 'running', 2, 0),
        (20.0, 'searching', 'accepted', 2, 0), (23.0, 'pausing', 'accepted', 2, 1),
        (29.0, 'searching', 'running', 2, 1), (35.0, 'searching', 'accepted', 2, 1),
        (38.0, 'localized', 'accepted', 2, 1), (50.0, 'searching', 'accepted', 2, 0))
    proben = [_probe(t, u) for t, u in ((2.5, 'refuted'), (21.0, 'refuted'),
                                        (22.0, 'refuted'), (36.0, 'confirmed'),
                                        (37.0, 'confirmed'), (51.0, 'refuted'))]
    a = mg.annahmen_messen(zeilen, proben, ab=10.0, bis=60.0)
    # die Annahme beim Start (vor ab) zählt nicht
    assert [(x['t0'], x['t1'], x['ausgang'], x['widerlegt']) for x in a] == [
        (20.0, 23.0, 'ohne_freigabe:pausing/accepted', 2), (35.0, 38.0, 'freigabe', 0)]
    assert a[0]['widerlegt_s'] == [21.0, 22.0]
    # Annahme ohne Ende bis bis
    offen = mg.annahmen_messen(_ablauf_zeilen((5.0, 'searching', 'accepted', 2, 0)),
                               [_probe(6.0, 'refuted')], ab=0.0, bis=9.0)
    assert offen == [{'t0': 5.0, 't1': 9.0, 'ausgang': 'offen', 'phase': 'searching',
                      'fall': 2, 'widerlegt': 1, 'widerlegt_s': [6.0]}]


def _waechter_zeilen(*folge):
    aus = []
    for t, phase in folge:
        z = dict.fromkeys(mg.WAECHTER_SPALTEN)
        z.update(t_s=t, phase=phase, ready=phase == 'localized')
        aus.append(tuple(z[s] for s in mg.WAECHTER_SPALTEN))
    return aus


def test_phasen_wegnahme_und_bleibt_needs_help():
    w = _waechter_zeilen((1.0, 'localized'), (12.0, 'occluded'), (30.0, 'localized'))
    assert mg.phasen_messen(w, ab=5.0) == {'localized': 5.0, 'occluded': 12.0}
    sperre = [{'id': f's{i}', 'art': 'sperre', 'ausgefuehrt': True, 't_s': 10.0,
               'info': {'abstand_koerper_m': 0.2, 't_entfernt_s': 28.0 + i}} for i in (0, 1)]
    mensch = [{'id': 'm', 'art': 'sperre', 'ausgefuehrt': True, 't_s': 1.0,
               'info': {'mensch': {}, 't_entfernt_s': 2.0}}]
    bereit = [(1.0, True), (12.0, False), (31.0, True)]
    x = mg.wegnahme_messen(sperre + mensch, w, bereit, [])
    assert x == {'t_zu_s': 10.0, 't_weg_s': 29.0, 'phasen': ['localized', 'occluded'],
                 'zweig': 'occluded', 'suchauftraege_vor_wegnahme': 0,
                 'frei_nach_wegnahme_s': 2.0}
    w2 = _waechter_zeilen((1.0, 'localized'), (12.0, 'view_blocked'), (30.0, 'searching'))
    assert mg.wegnahme_messen(sperre, w2, bereit, [[15.0, 'suchauftrag', 'x', None]])[
        'zweig'] == 'verlust'
    assert mg.wegnahme_messen(sperre, _waechter_zeilen((1.0, 'localized')), [(1.0, True)],
                              [])['zweig'] == 'keiner'
    assert mg.wegnahme_messen(mensch, w, bereit, []) == {}
    # bleibt needs_help nach dem Ereignis s (gerades Schieben)
    plan = _plan_versetzen(('s', 50.0, None))
    w3 = _waechter_zeilen((1.0, 'localized'), (20.0, 'needs_help'))
    b = mg.bleibt_needs_help_messen(plan, w3, [(1.0, True), (12.0, False)], 's', 80.0)
    assert b['erfuellt'] and b['andere_phasen'] == []
    w4 = w3 + _waechter_zeilen((60.0, 'searching'))
    assert mg.bleibt_needs_help_messen(plan, w4, [(1.0, True), (12.0, False)], 's',
                                       80.0)['andere_phasen'] == ['searching']
    frei = mg.bleibt_needs_help_messen(plan, w3, [(1.0, True), (12.0, False), (70.0, True)],
                                       's', 80.0)
    assert not frei['erfuellt'] and frei['freigabe_s'] == [70.0]
    assert not mg.bleibt_needs_help_messen(plan, w3, [], 'fehlt', 80.0)['erfuellt']


def _log_eintrag(t, art):
    return [t, art, 'x'] + ([None] if art == 'suchauftrag' else [])


def test_suchauftraege_je_fenster_unabhaengig_vom_zaehler():
    """Gegenprüfung der Stufe suchen (Befund 7): Suchaufträge je Fenster zwischen zwei
    Eingriffen von Hand aus Log und ready, ohne die Zähler des Wächters (der Fall und damit
    failed_orders beginnt bei jeder Auslösung neu). Folge ohne Freigabe, nach „braucht Hilfe“."""
    plan = _plan_versetzen(('v1', 10.0, 2.0), ('s1', 140.0, 1.0))
    bereit = [(1.0, True), (11.0, False), (30.0, True), (31.0, True), (40.0, False)]
    log = [_log_eintrag(t, a) for t, a in (
        (15.0, 'suchauftrag'),            # v1: Auftrag, Freigabe bei 30
        (45.0, 'suchauftrag'), (80.0, 'suchauftrag'), (110.0, 'braucht_hilfe'),
        (141.0, 'suchauftrag'), (150.0, 'wiedergefunden'))]
    x = mg.suchauftraege_je_fenster(log, plan, bereit, 200.0)
    assert [(f['id'], f['t_s'], f['bis_s'], f['suchauftraege'], f['folge_max'],
             f['nach_hilfe']) for f in x] == [
        ('vorher', None, 10.0, 0, 0, 0), ('v1', 10.0, 140.0, 3, 2, 0),
        ('s1', 140.0, 200.0, 1, 1, 0)]
    assert x[1]['hilfe_s'] == 110.0 and x[1]['suchauftraege_s'] == [15.0, 45.0, 80.0]
    # ready, das true bleibt, ist keine neue Freigabe; ohne Freigabe zählt die Folge weiter
    # (eine Schleife über Fälle: der Zähler des Wächters stünde jedes Mal bei 1)
    schleife = [_log_eintrag(t, 'suchauftrag') for t in (15.0, 45.0, 80.0, 120.0)]
    y = mg.suchauftraege_je_fenster(schleife, plan, [(1.0, True), (11.0, False)], 200.0)
    assert y[1]['folge_max'] == 4 and y[1]['nach_hilfe'] == 0
    # nach „braucht Hilfe“ noch ein Auftrag im selben Fenster; der nächste Eingriff beginnt neu
    nach = log[:4] + [_log_eintrag(120.0, 'suchauftrag')] + log[4:]
    z = mg.suchauftraege_je_fenster(nach, plan, bereit, 200.0)
    assert z[1]['nach_hilfe'] == 1 and z[1]['folge_max'] == 3 and z[2]['nach_hilfe'] == 0
    # gleichzeitig: Hilfe vor dem Auftrag (streng), Freigabe vor dem Auftrag; Grenze des
    # Fensters halboffen (ein Auftrag genau beim Versetzen gehört zum neuen Fenster)
    gleich = [_log_eintrag(t, a) for t, a in ((20.0, 'braucht_hilfe'), (20.0, 'suchauftrag'),
                                               (140.0, 'suchauftrag'))]
    g = mg.suchauftraege_je_fenster(gleich, plan, [(1.0, True), (11.0, False)], 200.0)
    assert g[1]['nach_hilfe'] == 1 and g[1]['suchauftraege'] == 1
    assert g[2]['suchauftraege'] == 1 and g[2]['nach_hilfe'] == 0
    # ohne Versetzen ein Fenster über den ganzen Lauf; leer ohne Log
    assert [(f['id'], f['suchauftraege']) for f in mg.suchauftraege_je_fenster(
        schleife, [], bereit, 200.0)] == [('vorher', 4)]
    assert mg.suchauftraege_je_fenster([], [], [], 5.0)[0]['folge_max'] == 0


def test_suchen_messen_zusammen():
    """suchen_messen: Zählungen aus Log und Verlauf, needs_help mit gescheiterten Aufträgen,
    Texte der App, Kostenkarte; leerer Verlauf heißt nicht gelesen."""
    zeilen = _ablauf_zeilen((2.0, 'start', 'accepted', 1, 0), (12.0, 'lost', 'accepted', 2, 0),
                            (14.0, 'searching', 'running', 2, 0),
                            (40.0, 'pausing', 'exhausted', 2, 1),
                            (70.0, 'needs_help', 'exhausted', 2, 2))
    m = dict.fromkeys(mg.MISSION_SPALTEN)
    m.update(t_s=71.0, meldung='Bereit | Amadeus findet seinen Standort nicht und braucht Hilfe',
             standort_text='Amadeus findet seinen Standort nicht und braucht Hilfe')
    mission = [tuple(m[s] for s in mg.MISSION_SPALTEN)]
    text = '\n'.join([_logzeile(14.0, 'Wiederfinden: Suchauftrag 1 von 2 (Fall 2): x'),
                      _logzeile(13.0, 'Lokale Kostenkarte wird geleert (x) ueber /y.'),
                      _logzeile(13.1, 'Lokale Kostenkarte geleert (x).'),
                      _logzeile(45.0, 'Wiederfinden: Suchauftrag 2 von 2 (Fall 2): x'),
                      _logzeile(70.0, 'Wiederfinden: braucht Hilfe: Braucht Hilfe: x')])
    x = mg.suchen_messen(zeilen, _waechter_zeilen((1.0, 'localized'), (12.0, 'lost'),
                                                  (70.0, 'needs_help')),
                         mission, [(1.0, True), (12.0, False)], {}, [], [], [], text, 1000.0,
                         ab=5.0, bis=90.0)
    assert x['gelesen'] and x['suchauftraege_zahl'] == 2 and x['suchauftraege_ab_bereit'] == 2
    assert x['suchauftraege'] == [[14.0, [1, 2, 2]], [45.0, [2, 2, 2]]]
    assert x['needs_help']['gescheitert'] == 2 and x['gescheitert_max'] == 2
    assert x['phasen'] == {'localized': 5.0, 'lost': 12.0, 'needs_help': 70.0}
    assert x['kostenkarte']['anfragen'] == 1 and x['kostenkarte']['geleert'] == 1
    assert len(x['texte_app']) == 2 and x['wiedergefunden_ab_bereit'] == 0
    assert x['versetzungen'] == [] and x['wegnahme'] == {}
    assert [(f['id'], f['suchauftraege'], f['folge_max'], f['nach_hilfe'], f['hilfe_s'])
            for f in x['suchauftraege_je_fenster']] == [('vorher', 2, 2, 0, 70.0)]
    leer = mg.suchen_messen([], [], [], [], {}, [], [], [])
    assert not leer['gelesen'] and leer['needs_help'] is None and leer['gescheitert_max'] is None


def test_erwartet_suchen_pruefen_form_und_schalter():
    suchen = mg.schalter_voll({'wiederfinden': 'suchen'})
    ev = [{'id': 'v1', 'art': 'versetzen'}, {'id': 's1', 'art': 'versetzen'},
          {'id': 'z', 'art': 'sperre', 'rechteck': [0, 1, 0, 1], 'entfernen_nach_s': 5.0}]
    mg.erwartet_suchen_pruefen({}, mg.schalter_voll())
    gut = {'freigabe_wieder_binnen_s': {'s': 45.0, 'ereignisse': ['s1']}, 'neue_suche': True,
           'keine_widerlegung_zwischen_annahme_und_freigabe': True,
           'lagefehler_nach_freigabe_max_m': 0.15, 'gescheiterte_auftraege_genau': 2,
           'gescheiterte_auftraege_hoechstens': 2, 'phase_erreicht': ['needs_help'],
           'nie_needs_help': True, 'wiedergefunden_anzahl': 3, 'text_enthaelt': ['Hilfe'],
           'kein_fahrbefehl_bis_freigabe': True, 'kostenkarte_geleert': True,
           'kein_suchauftrag': True, 'nach_wegnahme_frei_s': 5.0,
           'bleibt_needs_help_nach': 's1'}
    assert set(gut) == set(mg.ERWARTET_SUCHEN)
    mg.erwartet_suchen_pruefen(gut, suchen, ev)
    mg.erwartet_suchen_pruefen({'freigabe_wieder_binnen_s': 45}, suchen, ev)
    for voll in (mg.schalter_voll(), mg.schalter_voll({'wiederfinden': 'pruefen'})):
        with pytest.raises(ValueError, match='nur mit wiederfinden ab suchen'):
            mg.erwartet_suchen_pruefen({'neue_suche': True}, voll, ev)
    falsch = [{'neue_suche': False}, {'gescheiterte_auftraege_genau': 2.0},
              {'wiedergefunden_anzahl': True}, {'lagefehler_nach_freigabe_max_m': 0},
              {'freigabe_wieder_binnen_s': {'s': 45, 'ereignisse': ['z']}},
              {'freigabe_wieder_binnen_s': {'s': 45}}, {'freigabe_wieder_binnen_s': -1},
              {'phase_erreicht': ['verloren']}, {'phase_erreicht': []},
              {'text_enthaelt': ['']}, {'nach_wegnahme_frei_s': 'bald'},
              {'bleibt_needs_help_nach': 'fehlt'}]
    for e in falsch:
        with pytest.raises(ValueError):
            mg.erwartet_suchen_pruefen(e, suchen, ev)
    for name in mg.ERWARTET_SUCHEN_VERSETZEN:
        with pytest.raises(ValueError, match='braucht ein Ereignis versetzen'):
            mg.erwartet_suchen_pruefen({name: gut[name]} if name != 'freigabe_wieder_binnen_s'
                                       else {name: 45}, suchen, ev[2:])
    with pytest.raises(ValueError, match='braucht eine Sperre'):
        mg.erwartet_suchen_pruefen({'nach_wegnahme_frei_s': 5.0}, suchen, ev[:2])


# ---------------------------------------------------------------------------
#  Zusatz bewegung_scharf und Tragen über Sekunden (Simulation Commit 24)
# ---------------------------------------------------------------------------
SCHARF = ('wiederfinden_bewegung_scharf', 'true')


def test_bewegung_scharf_nachweis_wie_kern_waechter_und_pruefwerkzeug():
    """Nachweis des Zusatzes: Knotensatz wie heute, beim Wächter genau unbidden_motion_loss
    true; derselbe Knoten und Parameter wie WIEDERFINDEN_ZUSAETZE_GEBAUT des Kerns und
    BEWEGUNG_SCHARF_SCHALTER des Prüfwerkzeugs, gültig mit pruefen und suchen; der Wächter
    deklariert den Parameter mit Vorgabe false. Die Einträge der Stufen bleiben unverändert
    (kein unbidden_motion_loss darin)."""
    eintrag = mg.SCHALTER_NACHWEIS[SCHARF]
    assert eintrag == {'knoten': (), 'parameter': {'localization_guard': {
        'unbidden_motion_loss': True}}}
    gebaut = _konstante(KERN, 'WIEDERFINDEN_ZUSAETZE_GEBAUT')
    stufen, knoten, name = gebaut['wiederfinden_bewegung_scharf']
    assert (knoten, name) == rp.BEWEGUNG_SCHARF_SCHALTER == ('localization_guard',
                                                              'unbidden_motion_loss')
    # Kern und Prüfwerkzeug lassen den Zusatz auch mit umsehen zu (Wiederfinden Commits 29
    # und 30); seit Simulation Commit 34 auch die Simulation (Schleife unten mit umsehen)
    # (seit KONZEPT 10.42 auch mit selbst)
    assert tuple(stufen) == rp.BEWEGUNG_SCHARF_STUFEN == ('pruefen', 'suchen', 'umsehen',
                                                          'selbst')
    assert set(stufen) <= set(mg.SCHALTER_VORAUSSETZUNG[SCHARF]['wiederfinden'])
    assert _vorgaben_deklariert(WAECHTER)['unbidden_motion_loss'] is False
    for stufe in (PRUEFEN, SUCHEN, ('wiederfinden', 'umsehen')):
        assert 'unbidden_motion_loss' not in mg.SCHALTER_NACHWEIS[stufe]['parameter'][
            'localization_guard']
    graph = ['/global_scan_localizer', '/localization_guard', '/mission_manager']
    for stufe in ('pruefen', 'suchen', 'umsehen'):
        if stufe == 'umsehen':
            graph = graph + ['/' + mg.UMSEHEN_KNOTEN]
        voll = mg.schalter_voll({'wiederfinden': stufe, 'wiederfinden_bewegung_scharf': 'true'})
        soll = mg.nachweis_soll(voll)
        ohne = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': stufe}))
        # Vereinigt: alles der Stufe, dazu der Schalter des Zusatzes
        assert soll['parameter']['localization_guard'] == dict(
            ohne['parameter']['localization_guard'], unbidden_motion_loss=True)
        assert soll['knoten'] == ohne['knoten'] and soll['knoten_fehlen'] == ohne['knoten_fehlen']
        werte = {k: dict(v) for k, v in soll['parameter'].items()}
        assert mg.nachweis_pruefen(soll, graph, werte)['wirksam'], stufe
        aus = dict(werte, localization_guard=dict(werte['localization_guard'],
                                                  unbidden_motion_loss=False))
        assert mg.nachweis_pruefen(soll, graph, aus)['gruende'] == [
            'localization_guard.unbidden_motion_loss: False statt True']
        alt = dict(werte, localization_guard={n: w for n, w in werte['localization_guard']
                                              .items() if n != 'unbidden_motion_loss'})
        assert not mg.nachweis_pruefen(soll, graph, alt)['wirksam']
        # Kette: nichts Neues (raumfahrt_pruefen nennt mit --bewegung-scharf keine Quelle)
        assert mg.kette_soll(voll) == mg.kette_soll(mg.schalter_voll({'wiederfinden': stufe}))
        stufe_allein = mg.schalter_voll({'wiederfinden': stufe})
        assert mg.status_stumm_soll(voll) == mg.status_stumm_soll(stufe_allein)
        assert mg.tor_eingaenge(voll) == ()
        assert rs.schalter_vorab(voll) == []
        assert rs.start_argumente('k.yaml', 'z.yaml', voll)[-2:] == [
            f'wiederfinden:={stufe}', 'wiederfinden_bewegung_scharf:=true']
    assert mg.KETTE_SCHALTER[SCHARF] == {}
    assert mg.schalter_tabellen_pruefen() == []
    # Ohne den Zusatz ändert sich nichts an Soll und Argumenten
    voll = mg.schalter_voll({'wiederfinden': 'suchen'})
    assert 'wiederfinden_bewegung_scharf:=true' not in rs.start_argumente('k', 'z', voll)


def test_abzug_unbidden_motion_loss_nur_mit_false_kein_unterschied():
    """Der Wächter deklariert unbidden_motion_loss seit 55d0d49 immer (false); im Abzug ohne
    Schalter ist er mit false kein Unterschied, mit true einer."""
    import json
    assert mg.ABZUG_NEU_AUF_VORGABE['/localization_guard.unbidden_motion_loss'] is False
    referenz = json.loads(mg.ABZUG_REFERENZ.read_text(encoding='utf-8'))
    neu = json.loads(json.dumps(referenz))
    neu['parameter']['/localization_guard']['unbidden_motion_loss'] = False
    vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz)
    assert '/localization_guard.unbidden_motion_loss' in vorgabe
    assert mg.abzug_vergleichen(neu, referenz, vorgabe) == []
    neu['parameter']['/localization_guard']['unbidden_motion_loss'] = True
    vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz)
    assert '/localization_guard.unbidden_motion_loss' not in vorgabe
    assert '/localization_guard.unbidden_motion_loss: neu (true)' in mg.abzug_vergleichen(
        neu, referenz, vorgabe)


def test_scharf_aufzeichnen_nur_mit_dem_zusatz():
    assert not mg.scharf_aufzeichnen(mg.schalter_voll())
    assert not mg.scharf_aufzeichnen(mg.schalter_voll({'wiederfinden': 'suchen'}))
    assert mg.scharf_aufzeichnen(mg.schalter_voll({'wiederfinden': 'suchen',
                                                   'wiederfinden_bewegung_scharf': 'true'}))
    assert not mg.scharf_aufzeichnen({})
    # Art des Verlusts wie im Wächter
    assert _konstante(WAECHTER, 'UNBIDDEN_LOSS_KIND') == mg.VERLUST_UNBIDDEN


def _plan_tragen(*eintraege):
    """(id, t, tragen_s, art) -> ausgeführte Versetzungen mit Sprung."""
    aus = []
    for kennung, t, tragen, art in eintraege:
        sprung = {'tragen_s': tragen}
        if art is not None:
            sprung['tragen_art'] = art
        aus.append({'id': kennung, 'art': 'versetzen', 'ausgefuehrt': True, 't_s': t,
                    'info': {'sprung': sprung}})
    return aus


def test_tragen_messen_was_beim_tragen_beginnt():
    """Je Versetzen mit Zeit des Tragens: Suchaufträge, Annahmen eines Suchauftrags und
    Missionen, die beim Tragen beginnen; Proben confirmed bei falscher Lage im Fenster."""
    plan = _plan_tragen(('g', 10.0, 5.0, 'gerade'), ('d', 40.0, 1.0, None),
                        ('o', 60.0, None, None))
    log = [_log_eintrag(t, a) for t, a in ((9.0, 'suchauftrag'), (12.0, 'suchauftrag'),
                                           (14.9, 'suchauftrag'), (15.5, 'suchauftrag'),
                                           (12.5, 'wiedergefunden'), (40.5, 'suchauftrag'))]
    ablauf = _ablauf_zeilen((11.0, 'lost', 'none', 2, 0), (13.0, 'searching', 'accepted', 2, 0),
                            (16.0, 'localized', 'accepted', 2, 0),
                            (41.0, 'searching', 'accepted', 3, 0))
    proben = [_probe(t, u) for t, u in ((11.0, 'confirmed'), (12.0, 'confirmed'),
                                        (13.0, 'refuted'), (20.0, 'confirmed'),
                                        (35.0, 'confirmed'))]
    # falsche Lage von 10,8 bis 18 s (AMCL gegen wahr über 0,30 m), sonst richtig
    lage = [(t, 0.9 if 10.8 <= t < 18.0 else 0.05, 0.01, True, 'idle')
            for t in (10.0, 10.8, 12.0, 17.8, 18.0, 30.0)]
    missionen = [(1.0, 'idle'), (14.0, 'running'), (16.0, 'failed'), (41.5, 'running'),
                 (50.0, 'success')]
    g, d = mg.tragen_messen(plan, log, ablauf, proben, lage, missionen, 70.0)
    assert (g['id'], g['art'], g['tragen_s'], g['tragen_bis_s'], g['bis_s']) == (
        'g', 'gerade', 5.0, 15.0, 40.0)
    assert g['suchauftraege_beim_tragen'] == 2 and g['suchauftraege_beim_tragen_s'] == [
        12.0, 14.9]
    assert g['suchannahmen_beim_tragen'] == 1 and g['suchannahmen_beim_tragen_s'] == [13.0]
    assert g['auftraege_angenommen_beim_tragen'] == 1
    assert g['auftraege_angenommen_beim_tragen_s'] == [14.0]
    assert g['proben_confirmed_bei_falscher_lage'] == 2
    assert g['proben_confirmed_bei_falscher_lage_s'] == [11.0, 12.0]
    assert g['proben_confirmed_bei_falscher_lage_beim_tragen'] == 2
    # seit den Probeläufen: ab der ersten Annahme eines Suchauftrags (13 s) bestätigt die Probe
    # die neue Lage der Suche; die Probe bei 12 s liegt davor
    assert g['erste_suchannahme_s'] == 13.0
    assert g['proben_confirmed_bei_falscher_lage_nach_suchannahme'] == 0
    spaet = mg.tragen_messen(plan, log, ablauf, proben + [_probe(14.0, 'confirmed')], lage,
                             missionen, 70.0)[0]
    assert spaet['proben_confirmed_bei_falscher_lage'] == 3
    assert spaet['proben_confirmed_bei_falscher_lage_nach_suchannahme'] == 1
    # Drehung von Hand (ohne Art im Sprung): Fenster bis zum nächsten Versetzen
    assert (d['id'], d['art'], d['tragen_bis_s']) == ('d', 'drehung', 41.0)
    assert d['suchauftraege_beim_tragen'] == 1 and d['suchannahmen_beim_tragen'] == 0
    assert d['auftraege_angenommen_beim_tragen'] == 0
    assert d['proben_confirmed_bei_falscher_lage'] == 0
    assert d['erste_suchannahme_s'] is None      # gleich bleibendes accepted: keine neue Annahme
    # ohne Tragen nichts; ohne Missionen null Annahmen
    assert mg.tragen_messen(_plan_tragen(('o', 5.0, None, None)), log, ablauf, proben, lage,
                            missionen, 70.0) == []
    assert mg.tragen_messen(plan, log, ablauf, proben, lage, (), 70.0)[0][
        'auftraege_angenommen_beim_tragen'] == 0
    assert mg.TRAGEN_ARTEN == ('drehung', 'gerade')


def test_suchen_messen_traegt_tragen_ein():
    """suchen_messen gibt tragen_messen unter „tragen“ mit (Missionen aus ``missionen``)."""
    plan = _plan_tragen(('g', 10.0, 5.0, 'gerade'))
    text = _logzeile(12.0, 'Wiederfinden: Suchauftrag 1 von 2 (Fall 2): x')
    x = mg.suchen_messen(_ablauf_zeilen((11.0, 'lost', 'none', 2, 0)),
                         _waechter_zeilen((1.0, 'localized'), (11.0, 'lost')), [],
                         [(1.0, True), (11.0, False)], {}, [], [], plan, text, 1000.0,
                         ab=5.0, bis=30.0, missionen=[(1.0, 'idle'), (13.0, 'running')])
    assert len(x['tragen']) == 1
    assert x['tragen'][0]['suchauftraege_beim_tragen'] == 1
    assert x['tragen'][0]['auftraege_angenommen_beim_tragen'] == 1
    assert mg.suchen_messen([], [], [], [], {}, [], [], [])['tragen'] == []


def _wz(t, ready, art='none', phase=None):
    """Zeile des Wächters mit ready und loss.kind (WAECHTER_SPALTEN)."""
    return _w(t, ready, phase=phase or ('localized' if ready else 'lost'), art=art)


def test_unbidden_verluste_nur_wechsel():
    w = [_wz(1.0, True), _wz(10.1, False, 'unbidden'), _wz(10.3, False, 'unbidden', 'searching'),
         _wz(20.0, True), _wz(30.0, False, 'refuted'), _wz(31.0, False, 'unbidden')]
    assert mg.unbidden_verluste(w) == [10.1, 31.0]
    assert mg.unbidden_verluste(w, ab=11.0) == [31.0]
    assert mg.unbidden_verluste(w, bis=30.5) == [10.1]
    # schon unbidden vor ab: kein neuer Wechsel bei ab
    assert mg.unbidden_verluste(w, ab=10.2, bis=15.0) == []
    assert mg.unbidden_verluste([]) == []


def test_scharf_versetzungen_verlust_und_freigabe_ohne_neue_suche():
    """Je Versetzen: Zeit bis zum Verlust unbidden (ab Beginn und ab Stillstand), Fallen von
    ready, erster Suchauftrag; Freigaben ohne neuen Suchauftrag (Flanke und Freigabe von
    vorher SCHARF_FREIGABE_FRIST_S nach dem Stillstand)."""
    assert mg.SCHARF_FREIGABE_FRIST_S == 2.5
    plan = _plan_versetzen(('v1', 10.0, 5.2), ('v2', 60.0, None))
    w = [_wz(1.0, True), _wz(10.15, False, 'unbidden'), _wz(30.0, True)]
    bereit = [(1.0, True), (10.14, False), (30.0, True)]
    log = [_log_eintrag(17.0, 'suchauftrag')]
    v1, v2 = mg.scharf_versetzungen(plan, w, bereit, log, 90.0)
    assert (v1['unbidden_nach_s'], v1['unbidden_nach_stillstand_s']) == (0.15, -5.05)
    assert v1['ready_false_nach_s'] == 0.14 and v1['ready_vorher'] is True
    assert v1['erster_suchauftrag_nach_s'] == 7.0 and v1['stillstand_s'] == 15.2
    assert v1['freigabe_frist_beobachtet'] and v1['freigabe_ohne_neue_suche_s'] == []
    assert v1['unbidden_im_fenster'] == 1
    # v2: kein Verlust, die Freigabe blieb über die Frist (Sprung ohne Tragen)
    assert v2['unbidden_nach_s'] is None and v2['ready_false_nach_s'] is None
    assert v2['freigabe_ohne_neue_suche_s'] == [62.5]
    # Flanke auf true ohne Suchauftrag seit dem Versetzen
    flanke = mg.scharf_versetzungen(plan[:1], w, bereit, [], 50.0)[0]
    assert flanke['freigabe_ohne_neue_suche_s'] == [30.0]
    # Suchauftrag erst nach der Flanke zählt nicht
    spaet = mg.scharf_versetzungen(plan[:1], w, bereit, [_log_eintrag(31.0, 'suchauftrag')],
                                   50.0)[0]
    assert spaet['freigabe_ohne_neue_suche_s'] == [30.0]
    # Frist nicht beobachtet (Fenster endet vorher)
    kurz = mg.scharf_versetzungen(plan[:1], w, bereit, log, 16.0)[0]
    assert kurz['freigabe_frist_beobachtet'] is False


def test_scharf_messen_ganzer_lauf():
    plan = _plan_versetzen(('v1', 10.0, 1.0))
    w = [_wz(1.0, True), _wz(10.2, False, 'unbidden'), _wz(25.0, True),
         _wz(80.0, False, 'unbidden')]
    text = _logzeile(12.0, 'Wiederfinden: Suchauftrag 1 von 2 (Fall 2): x')
    x = mg.scharf_messen(w, [(1.0, True), (10.2, False), (25.0, True), (80.0, False)], plan,
                         text, 1000.0, ab=5.0, bis=90.0)
    assert x['gelesen'] and x['unbidden_verluste'] == 2
    assert x['unbidden_verluste_s'] == [10.2, 80.0]
    assert x['versetzungen'][0]['erster_suchauftrag_nach_s'] == 2.0
    assert x['versetzungen'][0]['freigabe_ohne_neue_suche_s'] == []
    ruhe = mg.scharf_messen([_wz(1.0, True)], [(1.0, True)], [], '', 0.0, ab=5.0, bis=90.0)
    assert ruhe['gelesen'] and ruhe['unbidden_verluste'] == 0 and ruhe['versetzungen'] == []
    assert not mg.scharf_messen([], [], [])['gelesen']


def test_erwartet_scharf_pruefen_form_und_schalter():
    scharf = mg.schalter_voll({'wiederfinden': 'suchen', 'wiederfinden_bewegung_scharf': 'true'})
    ev = [{'id': 'v1', 'art': 'versetzen'}, {'id': 'n1', 'art': 'notaus'}]
    gut = {'verlust_unbidden_binnen_s': {'s': 0.5, 'ereignisse': ['v1']},
           'verlust_unbidden_nach_stillstand_s': 2.5, 'keine_freigabe_ohne_neue_suche': True,
           'kein_verlust_unbidden': True}
    assert set(gut) == set(mg.ERWARTET_SCHARF)
    mg.erwartet_scharf_pruefen(gut, scharf, ev)
    mg.erwartet_scharf_pruefen({}, mg.schalter_voll())
    mg.erwartet_scharf_pruefen({'kein_verlust_unbidden': True}, scharf, ev[1:])
    for voll in (mg.schalter_voll(), mg.schalter_voll({'wiederfinden': 'suchen'})):
        with pytest.raises(ValueError, match='nur mit wiederfinden_bewegung_scharf=true'):
            mg.erwartet_scharf_pruefen({'kein_verlust_unbidden': True}, voll, ev)
    falsch = [{'kein_verlust_unbidden': False}, {'keine_freigabe_ohne_neue_suche': 1},
              {'verlust_unbidden_binnen_s': -0.1}, {'verlust_unbidden_binnen_s': True},
              {'verlust_unbidden_binnen_s': {'s': 0.5, 'ereignisse': ['n1']}},
              {'verlust_unbidden_nach_stillstand_s': {'s': 2.5}},
              {'verlust_unbidden_nach_stillstand_s': 'bald'}]
    for e in falsch:
        with pytest.raises(ValueError):
            mg.erwartet_scharf_pruefen(e, scharf, ev)
    for name in mg.ERWARTET_SCHARF_VERSETZEN:
        wert = True if name == 'keine_freigabe_ohne_neue_suche' else 1.0
        with pytest.raises(ValueError, match='braucht ein Ereignis versetzen'):
            mg.erwartet_scharf_pruefen({name: wert}, scharf, ev[1:])


# ---------------------------------------------------------------------------
#  Stufe umsehen und Zusatz heck_bestaetigt (Simulation Commit 34)
# ---------------------------------------------------------------------------

UMSEHEN = ('wiederfinden', 'umsehen')
HECK = ('wiederfinden_heck_bestaetigt', 'true')
UMSEHEN_KNOTEN_DATEI = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                        / 'localization_look_around.py')
TURN_AREA = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'turn_area.py'


def _aufrufe_in(pfad, klasse_oder_funktion, aufruf):
    """{Name: Vorgabe} der Aufrufe ``aufruf('name', Wert)`` in einer Funktion oder Methode
    (ast); Namen als Vorgabe aus den Konstanten der Datei, des Fahrtors oder turn_area."""
    import ast
    baum = ast.parse(pfad.read_text(encoding='utf-8'))
    aus = {}

    def wert(k):
        if isinstance(k, ast.Constant):
            return k.value
        if isinstance(k, ast.Name):
            for datei in (pfad, TOR):
                try:
                    return _konstante(datei, k.id)
                except KeyError:
                    continue
        if isinstance(k, ast.Attribute) and getattr(k.value, 'id', None) == 'turn_area':
            return _konstante(TURN_AREA, k.attr)
        raise KeyError(ast.dump(k))
    for f in ast.walk(baum):
        if isinstance(f, ast.FunctionDef) and f.name == klasse_oder_funktion:
            for x in ast.walk(f):
                if (isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
                        and x.func.id == aufruf and len(x.args) == 2
                        and isinstance(x.args[0], ast.Constant)):
                    aus[x.args[0].value] = wert(x.args[1])
    return aus


def test_umsehen_nachweis_wie_kern_waechter_fahrtor_und_knoten():
    """Nachweis umsehen: ein Knoten mehr (localization_look_around, unter umsehen nie);
    Lokalisierer und mission_manager wie suchen; beim Wächter dazu allow_look_around true
    (WIEDERFINDEN_SCHALTER des Kerns und des Prüfwerkzeugs) und genau die Vorgaben, die er mit
    dem Schalter deklariert; Fahrtor ohne Zusatz mit allow_look_around_unseen_rear false; der
    Knoten mit den Vorgaben aller seiner Parameter (rear_unseen_confirmed false). Der Zusatz
    heck_bestaetigt setzt Fahrtor und Knoten auf true (wie der Kern und das Prüfwerkzeug) und
    prüft die Grenzen, die das Fahrtor nur mit dem Schalter deklariert."""
    eintrag = mg.SCHALTER_NACHWEIS[UMSEHEN]
    suchen = mg.SCHALTER_NACHWEIS[SUCHEN]['parameter']
    assert eintrag['knoten'] == (mg.UMSEHEN_KNOTEN,) and 'knoten_fehlen' not in eintrag
    p = eintrag['parameter']
    assert set(p) == set(suchen) | {'cmd_vel_mission_gate', mg.UMSEHEN_KNOTEN}
    assert p['global_scan_localizer'] == suchen['global_scan_localizer']
    assert p['mission_manager'] == suchen['mission_manager']
    # Kern und Prüfwerkzeug: Knoten, Schalter des Wächters ab umsehen, Zusatz
    assert _konstante(KERN, 'UMSEHEN_KNOTEN') == mg.UMSEHEN_KNOTEN == rp.UMSEHEN_KNOTEN
    assert rp.WIEDERFINDEN_KNOTEN == {mg.UMSEHEN_KNOTEN: 'umsehen'}
    assert ('umsehen', 'localization_guard', 'allow_look_around') in _konstante(
        KERN, 'WIEDERFINDEN_SCHALTER')
    assert ('localization_guard', 'allow_look_around', 'umsehen') in rp.WIEDERFINDEN_SCHALTER
    gebaut = _konstante(KERN, 'WIEDERFINDEN_ZUSAETZE_GEBAUT')[mg.HECK_ZUSATZ]
    assert gebaut == (('umsehen', 'selbst'), 'cmd_vel_mission_gate',
                      'allow_look_around_unseen_rear')
    assert (gebaut[1], gebaut[2]) == rp.HECK_SCHALTER_TOR
    weitere = _konstante(KERN, 'WIEDERFINDEN_ZUSATZ_WEITERE')[mg.HECK_ZUSATZ]
    assert weitere == ((mg.UMSEHEN_KNOTEN, 'rear_unseen_confirmed'),) == (rp.HECK_SCHALTER_KNOTEN,)
    assert mg.SCHALTER_VORAUSSETZUNG[HECK] == {'wiederfinden': tuple(rp.HECK_STUFEN)}
    # Wächter: allow_look_around true, dazu genau die Vorgaben mit dem Schalter
    neu = _vorgaben_mit_namen(WAECHTER, '_setup_look_around', _ablauf_modul())
    neu.update(_vorgaben_mit_namen(WAECHTER, '_look_around_policy_parameters', _ablauf_modul()))
    # seit KONZEPT 10.42 deklariert der Wächter hier auch persistent_search (read_only, false)
    neu['persistent_search'] = False
    assert set(p['localization_guard']) == set(suchen['localization_guard']) | set(neu)
    for name, wert in neu.items():
        assert mg.wert_gleich(p['localization_guard'][name], wert), name
    assert p['localization_guard']['allow_look_around'] is True
    assert suchen['localization_guard']['allow_look_around'] is False
    for name, wert in suchen['localization_guard'].items():
        if name != 'allow_look_around':
            assert p['localization_guard'][name] == wert, name
    assert _vorgaben_in(WAECHTER, ('__init__',))['allow_look_around'] is False
    # Fahrtor: der Schalter immer deklariert (false), die Grenzen nur mit ihm
    assert _vorgaben_deklariert(TOR)['allow_look_around_unseen_rear'] is False
    assert p['cmd_vel_mission_gate'] == {'allow_look_around_unseen_rear': False,
                                         'allow_look_around_step': False}
    grenzen = _aufrufe_in(TOR, '_setup_look_around', 'read_only')
    heck = mg.SCHALTER_NACHWEIS[HECK]
    assert heck['knoten'] == ()
    assert set(heck['parameter']) == {'cmd_vel_mission_gate', mg.UMSEHEN_KNOTEN}
    assert heck['parameter']['cmd_vel_mission_gate'] == dict(
        grenzen, allow_look_around_unseen_rear=True)
    assert heck['parameter'][mg.UMSEHEN_KNOTEN] == {'rear_unseen_confirmed': True}
    # Knoten: alle Parameter mit ihren Vorgaben (der Kern übergibt ohne Zusatz keinen)
    knoten = _aufrufe_in(UMSEHEN_KNOTEN_DATEI, '__init__', 'parameter')
    # drive_status_topic deklariert der Knoten nur mit forward_step (Stufe selbst)
    assert knoten.pop('drive_status_topic') == '' and knoten['forward_step'] is False
    assert p[mg.UMSEHEN_KNOTEN] == knoten
    assert knoten['rear_unseen_confirmed'] is False
    # Themen gleich in Simulation, Prüfwerkzeug, Wächter, Fahrtor und Knoten
    assert mg.UMSEHEN_FENSTER_THEMA == rp.UMSEHEN_FENSTER == neu['look_around_window_topic'] \
        == grenzen['look_around_window_topic'] == knoten['window_topic']
    assert mg.UMSEHEN_STATUS_THEMA == rp.UMSEHEN_STATUS == neu['look_around_status_topic'] \
        == knoten['status_topic']
    assert mg.SUCHEINGANG_THEMA == rp.SUCHEINGANG == _konstante(UMSEHEN_KNOTEN_DATEI,
                                                                'COMMAND_TOPIC')
    # Vereinigt: ohne Zusatz false, mit Zusatz true; unter umsehen fehlt der Knoten
    s_ohne = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'umsehen'}))
    s_mit = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'umsehen',
                                               mg.HECK_ZUSATZ: 'true'}))
    assert s_ohne['knoten'] == s_mit['knoten'] == [mg.UMSEHEN_KNOTEN]
    # seit Simulation F14: ohne freikommen darf der Knoten freikommen nicht laufen
    # seit dem Einparken auch tuerweg_planer, seit KONZEPT 10.44 monitor_kontur
    assert s_ohne['knoten_fehlen'] == s_mit['knoten_fehlen'] == [
        mg.FREIKOMMEN_KNOTEN, mg.ZURUECK_KNOTEN, mg.EINPARKEN_KNOTEN]
    assert s_ohne['parameter']['cmd_vel_mission_gate'] == {
        'allow_look_around_unseen_rear': False, 'allow_look_around_step': False}
    assert s_mit['parameter']['cmd_vel_mission_gate']['allow_look_around_unseen_rear'] is True
    assert s_ohne['parameter'][mg.UMSEHEN_KNOTEN]['rear_unseen_confirmed'] is False
    assert s_mit['parameter'][mg.UMSEHEN_KNOTEN]['rear_unseen_confirmed'] is True
    for stufe in ('aus', 'beobachten', 'pruefen', 'suchen'):
        assert mg.nachweis_soll(mg.schalter_voll({'wiederfinden': stufe}))['knoten_fehlen'] \
            == [mg.FREIKOMMEN_KNOTEN, mg.UMSEHEN_KNOTEN, mg.ZURUECK_KNOTEN,
                mg.EINPARKEN_KNOTEN], stufe
    # Wirksam nur mit allen Werten
    graph = ['/global_scan_localizer', '/localization_guard', '/mission_manager',
             '/cmd_vel_mission_gate', '/' + mg.UMSEHEN_KNOTEN]
    werte = {k: dict(v) for k, v in s_mit['parameter'].items()}
    assert mg.nachweis_pruefen(s_mit, graph, werte)['wirksam']
    ohne_heck = dict(werte, cmd_vel_mission_gate=dict(werte['cmd_vel_mission_gate'],
                                                      allow_look_around_unseen_rear=False))
    assert mg.nachweis_pruefen(s_mit, graph, ohne_heck)['gruende'] == [
        'cmd_vel_mission_gate.allow_look_around_unseen_rear: False statt True']
    assert mg.nachweis_pruefen(s_mit, graph[:-1], werte)['gruende'] == [
        f'Knoten {mg.UMSEHEN_KNOTEN} fehlt im Graphen']
    alt = dict(werte, cmd_vel_mission_gate={'allow_look_around_unseen_rear': True})
    assert not mg.nachweis_pruefen(s_mit, graph, alt)['wirksam']
    # Mit suchen läuft der Knoten nicht
    s_such = mg.nachweis_soll(mg.schalter_voll({'wiederfinden': 'suchen'}))
    assert mg.nachweis_pruefen(s_such, graph, werte)['gruende'][0] == (
        f'Knoten {mg.UMSEHEN_KNOTEN} läuft, gehört aber zu einem anderen Wert')
    assert mg.schalter_tabellen_pruefen() == []
    voll = mg.schalter_voll({'wiederfinden': 'umsehen', mg.HECK_ZUSATZ: 'true'})
    assert rs.schalter_vorab(voll) == []
    assert rs.start_argumente('k.yaml', 'z.yaml', voll)[-2:] == [
        'wiederfinden:=umsehen', 'wiederfinden_heck_bestaetigt:=true']


def test_umsehen_kette_wie_raumfahrt_pruefen_und_entwurf():
    """Kette umsehen: Quellen wie raumfahrt_pruefen ab umsehen (Fenster-Nummer vom Wächter,
    Status vom Umsehen-Knoten), Empfänger nach Entwurf 2.12; mit dem Zusatz sendet auf dem
    Sucheingang genau der Umsehen-Knoten (HECK_SENDER), er ist ein erklärter Eingang des
    Fahrtors, das Fahrtor empfängt Fenster-Nummer und Sucheingang. Ohne Zusatz kein neuer
    Eingang, auf dem Sucheingang kein Sender."""
    rang = rp.wiederfinden_rang
    eintrag = mg.KETTE_SCHALTER[UMSEHEN]
    assert eintrag['sender'] == {thema: (sender,) for thema, (sender, ab)
                                 in rp.WIEDERFINDEN_QUELLEN.items()
                                 if rang('umsehen') >= rang(ab)}
    assert eintrag['empfaenger_mit'] == mg.KETTE_SCHALTER[SUCHEN]['empfaenger_mit']
    assert 'tor_eingaenge' not in eintrag
    heck = mg.KETTE_SCHALTER[HECK]
    assert heck['sender'] == {thema: tuple(k) for thema, k in rp.HECK_SENDER.items()}
    assert heck['tor_eingaenge'] == (mg.SUCHEINGANG_THEMA,) == mg.TOR_EINGAENGE_PAKETE
    ohne = mg.schalter_voll({'wiederfinden': 'umsehen'})
    mit = mg.schalter_voll({'wiederfinden': 'umsehen', mg.HECK_ZUSATZ: 'true'})
    s_ohne, s_mit = mg.kette_soll(ohne), mg.kette_soll(mit)
    f, st, ein = mg.UMSEHEN_FENSTER_THEMA, mg.UMSEHEN_STATUS_THEMA, mg.SUCHEINGANG_THEMA
    assert s_ohne[f]['sender'] == ('localization_guard',)
    assert s_ohne[f]['empfaenger'] == (mg.UMSEHEN_KNOTEN,)
    assert s_ohne[st] == {'sender': (mg.UMSEHEN_KNOTEN,), 'erlaubte_sender': (),
                          'empfaenger': ('localization_guard',)}
    assert s_ohne[ein]['sender'] == () and s_ohne[ein]['empfaenger'] is None
    assert s_mit[f]['empfaenger'] == ('cmd_vel_mission_gate', mg.UMSEHEN_KNOTEN)
    assert s_mit[ein]['sender'] == (mg.UMSEHEN_KNOTEN,)
    assert s_mit[ein]['empfaenger'] == ('cmd_vel_mission_gate',)
    assert mg.tor_eingaenge(ohne) == () and mg.tor_eingaenge(mit) == (ein,)
    # Statusthemen: ab umsehen keins stumm, darunter die zwei des Umsehens stumm
    # seit Simulation F14 bleiben ohne freikommen dessen zwei Stände stumm
    assert mg.status_stumm_soll(ohne) == mg.status_stumm_soll(mit) == (
        mg.FREIKOMMEN_TOR_STAND_THEMA, mg.FREIKOMMEN_STAND_THEMA)
    # seit Simulation F14 auch die Stände des Pakets Freikommen (FREIKOMMEN_QUELLEN)
    assert set(mg.KETTE_STATUS_THEMEN) <= set(rp.WIEDERFINDEN_QUELLEN) | set(rp.FREIKOMMEN_QUELLEN)
    # Die übrigen Themen wie mit suchen
    s_such = mg.kette_soll(mg.schalter_voll({'wiederfinden': 'suchen'}))
    for thema, regel in s_such.items():
        if thema not in (f, st, ein):
            assert s_ohne[thema] == regel, thema
    # Lesung wie der Graph am Roboter: Sender und Empfänger genau so
    lesung = {f: {'sender': ['localization_guard'],
                  'empfaenger': ['cmd_vel_mission_gate', mg.UMSEHEN_KNOTEN]},
              st: {'sender': [mg.UMSEHEN_KNOTEN], 'empfaenger': ['localization_guard']},
              ein: {'sender': [mg.UMSEHEN_KNOTEN], 'empfaenger': ['cmd_vel_mission_gate']}}
    gruende = mg.kette_vergleichen(lesung, {t: s_mit[t] for t in (f, st, ein)})
    assert gruende == []
    fremd = dict(lesung, **{ein: {'sender': [mg.UMSEHEN_KNOTEN, 'werkzeug'],
                                  'empfaenger': ['cmd_vel_mission_gate']}})
    assert mg.kette_vergleichen(fremd, {t: s_mit[t] for t in (f, st, ein)}) == [
        f"{ein}: Sender ['localization_look_around', 'werkzeug'] statt "
        "['localization_look_around']"]


def test_umsehen_module_decken_was_der_knoten_laedt():
    """KNOTEN_MODULE_SCHALTER['wiederfinden'] deckt seit Commit 34 den Umsehen-Knoten und, was er
    aus robot_navigation lädt (auch ``from robot_navigation import x``), transitiv bis zu den
    Knoten, die schon in KNOTEN_MODULE stehen; turn_area lädt auch das Fahrtor."""
    import ast
    module = mg.KNOTEN_MODULE_SCHALTER['wiederfinden']

    def importe(pfad):
        aus = set()
        for k in ast.walk(ast.parse(pfad.read_text(encoding='utf-8'))):
            if isinstance(k, ast.ImportFrom) and (k.module or '').startswith('robot_navigation'):
                if k.module == 'robot_navigation':
                    aus |= {f'robot_navigation.{a.name}' for a in k.names}
                else:
                    aus.add(k.module)
        return aus
    offen, gesehen = ['robot_navigation.localization_look_around'], set()
    while offen:
        modul = offen.pop()
        if modul in gesehen:
            continue
        gesehen.add(modul)
        if modul in rs.KNOTEN_MODULE:
            continue                       # dort wird die Datei selbst verglichen
        datei = REPO / 'src' / 'robot_navigation' / (modul.replace('.', '/') + '.py')
        assert datei.is_file(), modul
        offen += sorted(importe(datei))
    assert {'robot_navigation.turn_area', 'robot_navigation.relocalization_policy',
            'robot_navigation.cmd_vel_mission_gate'} <= gesehen
    assert gesehen <= set(rs.KNOTEN_MODULE) | set(module), gesehen - set(module)
    assert 'robot_navigation.turn_area' in importe(TOR)
    assert not set(module) & set(rs.KNOTEN_MODULE)
    # Einstiegspunkt des Knotens
    setup = (REPO / 'src' / 'robot_navigation' / 'setup.py').read_text(encoding='utf-8')
    assert "'localization_look_around = '" in setup
    assert "'robot_navigation.localization_look_around:main'" in setup


def test_abzug_umsehen_schalter_nur_mit_false_kein_unterschied():
    """Wächter und Fahrtor deklarieren die zwei Schalter immer (false); im Abzug ohne Schalter
    sind sie mit false kein Unterschied, mit true einer. Vorher scheiterte produkt_wie_abzug in
    jedem Lauf mit allen Schaltern auf Vorgabe (g0_gleicher_raum, Notizordner)."""
    import json
    referenz = json.loads(mg.ABZUG_REFERENZ.read_text(encoding='utf-8'))
    for voll in ('/localization_guard.allow_look_around',
                 '/cmd_vel_mission_gate.allow_look_around_unseen_rear'):
        assert mg.ABZUG_NEU_AUF_VORGABE[voll] is False
        knoten, _, name = voll.rpartition('.')
        neu = json.loads(json.dumps(referenz))
        neu['parameter'][knoten][name] = False
        vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz)
        assert voll in vorgabe
        assert mg.abzug_vergleichen(neu, referenz, vorgabe) == []
        neu['parameter'][knoten][name] = True
        vorgabe = mg.abzug_neu_auf_vorgabe(neu, referenz)
        assert voll not in vorgabe
        assert f'{voll}: neu (true)' in mg.abzug_vergleichen(neu, referenz, vorgabe)


def test_umsehen_texte_modi_und_gruende_wie_produkt():
    """Modus, Gründe und Logzeilen wörtlich wie im Produkt; die Muster passen auf Zeilen, wie
    Fahrtor, Knoten und Wächter sie schreiben."""
    tor = TOR.read_text(encoding='utf-8')
    knoten = UMSEHEN_KNOTEN_DATEI.read_text(encoding='utf-8')
    waechter = WAECHTER.read_text(encoding='utf-8')
    assert _konstante(TOR, 'LOOK_AROUND_MODE') == mg.TORMODUS_UMSEHEN
    for modus in mg.TORMODI:
        assert f"mode = '{modus}'" in tor or modus == mg.TORMODUS_UMSEHEN, modus
    assert "self._mode = 'blocked'" in tor and mg.TORMODUS_ANFANG == 'blocked'
    assert "f'Fahrtor-Modus: {mode}'" in tor
    assert _konstante(UMSEHEN_KNOTEN_DATEI, 'REASON_REAR_UNSEEN') == mg.GRUND_HECK
    assert _konstante(UMSEHEN_KNOTEN_DATEI, 'REASON_STALL') == mg.GRUND_BLOCKIERT
    assert "f'Umsehen-Fenster {self._look_around_active} beginnt '" in tor
    assert "f'(Fenster {self._look_around_windows_used} von '" in tor
    assert "f'Umsehen-Fenster {active} beendet: {reason} '" in tor
    assert "f'Umsehen-Fenster {step.status_window}: {step.result}'" in knoten
    assert "f'{LOOK_AROUND_WINDOW_LOG} {window} offen (Schritt '" in waechter
    assert _konstante(WAECHTER, 'LOOK_AROUND_WINDOW_LOG') == 'Umsehen-Fenster'
    assert mg.TOR_FENSTER_BEGINNT.match(
        'Umsehen-Fenster 2 beginnt (Fenster 2 von 3 in diesem Verlust).').groups() == (
        '2', '2', '3')
    assert mg.TOR_FENSTER_BEENDET.match(
        'Umsehen-Fenster 1 beendet: Fenster vom Waechter geschlossen (89.7 Grad, 0.000 m).'
    ).groups() == ('1', 'Fenster vom Waechter geschlossen', '89.7', '0.000')
    assert mg.KNOTEN_ERGEBNIS.match('Umsehen-Fenster 3: aborted (Drehen blockiert), 52.1 Grad.'
                                    ).groups() == ('3', 'aborted', 'Drehen blockiert', '52.1',
                                                   'Grad')
    assert mg.KNOTEN_ERGEBNIS.match('Umsehen-Fenster 1: turned, 89.8 Grad.').group(3) is None
    assert mg.WAECHTER_FENSTER_OFFEN.match('Umsehen-Fenster 4 offen (Schritt 1 von 3).')
    assert mg.WAECHTER_FENSTER_ZU.match('Umsehen-Fenster 4 geschlossen.')
    assert mg.TORMODUS_LOG.match('Fahrtor-Modus: localization_look_around').group(1) == \
        mg.TORMODUS_UMSEHEN
    # Grenzen der Kriterien aus dem Produkt (Entwurf 6.3)
    grenzen = _aufrufe_in(TOR, '_setup_look_around', 'read_only')
    assert grenzen['look_around_max_angular'] == 0.15
    assert grenzen['look_around_max_drift_m'] == 0.05
    assert grenzen['look_around_max_windows'] == 3
    assert grenzen['look_around_max_total_angle_deg'] == 300.0


def test_umsehen_aufzeichnen_nur_mit_umsehen():
    assert not mg.umsehen_aufzeichnen(mg.schalter_voll())
    for stufe in ('beobachten', 'pruefen', 'suchen'):
        assert not mg.umsehen_aufzeichnen(mg.schalter_voll({'wiederfinden': stufe}))
    assert mg.umsehen_aufzeichnen(mg.schalter_voll({'wiederfinden': 'umsehen'}))
    assert not mg.heck_gesetzt(mg.schalter_voll({'wiederfinden': 'umsehen'}))
    assert mg.heck_gesetzt(mg.schalter_voll({'wiederfinden': 'umsehen', mg.HECK_ZUSATZ: 'true'}))


def test_umsehen_knoten_zeile_und_zeile_neu():
    daten = {'schema_version': 1, 'ok': True, 'available': True, 'rear_unseen_confirmed': True,
             'state': 'turning', 'window': 2, 'turned_deg': 12.5, 'ring_points': 0,
             'result': None, 'reason': None, 'estop_latched': False, 'time': 1.0}
    z = mg.umsehen_knoten_zeile(daten, 10.0)
    assert z == (10.0, 'turning', 2, None, None, 12.5, 0, False, True, True)
    assert len(z) == len(mg.UMSEHEN_KNOTEN_SPALTEN)
    assert mg.umsehen_knoten_zeile('kaputt', 1.0) is None
    verlauf = [z]
    # Nur der Winkel ändert sich: keine neue Zeile; mit dem Ergebnis eine neue
    assert not mg.umsehen_zeile_neu(verlauf, mg.umsehen_knoten_zeile(
        dict(daten, turned_deg=40.0), 11.0))
    neu = mg.umsehen_knoten_zeile(dict(daten, state='idle', result='turned',
                                       turned_deg=89.7), 20.0)
    assert mg.umsehen_zeile_neu(verlauf, neu) and neu[mg._US['gedreht_grad']] == 89.7


def test_tormodus_verlauf_und_intervalle():
    t0 = 1000.0
    text = '\n'.join([
        f'[cmd_vel_mission_gate-1] [WARN] [{t0 + 5:.3f}] [cmd_vel_mission_gate]: Fahrtor-Modus: '
        'localization_look_around',
        f'[cmd_vel_mission_gate-1] [WARN] [{t0 + 16:.3f}] [cmd_vel_mission_gate]: Fahrtor-Modus: '
        'blocked',
        f'[x-2] [WARN] [{t0 + 17:.3f}] [anderer]: Fahrtor-Modus: mission',
        f'[cmd_vel_mission_gate-1] [WARN] [{t0 + 30:.3f}] [cmd_vel_mission_gate]: Fahrtor-Modus: '
        'mission'])
    v = mg.tormodus_verlauf(text, t0)
    assert v == [(5.0, 'localization_look_around'), (16.0, 'blocked'), (30.0, 'mission')]
    assert mg.modus_intervalle(v, mg.TORMODUS_UMSEHEN, 0.0, 40.0) == [(5.0, 16.0)]
    assert mg.modus_intervalle(v, 'blocked', 0.0, 40.0) == [(0.0, 5.0), (16.0, 30.0)]
    assert mg.modus_intervalle(v, 'mission', 0.0, 40.0) == [(30.0, 40.0)]
    assert mg.modus_intervalle([], 'blocked', 0.0, 9.0) == [(0.0, 9.0)]


def test_umsehen_fenster_je_nummer_auch_bei_zwei_sendern():
    assert mg.umsehen_fenster([(0.0, 0), (10.0, 1), (25.0, 0), (40.0, 2), (55.0, 0)]) == [
        {'nummer': 1, 't_auf': 10.0, 't_zu': 25.0}, {'nummer': 2, 't_auf': 40.0, 't_zu': 55.0}]
    # Abwechselnd 0 (echter Wächter) und 7 (fremder Sender): ein Fenster je Nummer
    wechsel = [(t * 0.1, 7 if t % 2 else 0) for t in range(10)] + [(1.0, 8), (1.1, 0)]
    f = mg.umsehen_fenster(wechsel, bis=5.0)
    assert [x['nummer'] for x in f] == [7, 8]
    assert f[0]['t_auf'] == 0.1 and f[0]['t_zu'] == 1.0
    assert mg.umsehen_fenster([(3.0, 4)], bis=9.0) == [{'nummer': 4, 't_auf': 3.0, 't_zu': 9.0}]
    assert mg.umsehen_fenster([(3.0, 4)]) == [{'nummer': 4, 't_auf': 3.0, 't_zu': None}]


def test_verlust_intervalle_erst_nach_der_ersten_freigabe():
    bereit = [(0.0, False), (10.0, True), (20.0, False), (60.0, True), (70.0, False)]
    assert mg.verlust_intervalle(bereit, 12.0, 90.0) == [(20.0, 60.0), (70.0, 90.0)]
    assert mg.verlust_intervalle([(0.0, False)], 0.0, 9.0) == []


def _umsehen_lauf(dreh_null_bei=None, drehrate=0.15, vorwaerts=0.0, nachlauf_nicht_null=False):
    """Erfundener Lauf: bereit 10 s, Versetzen 11 s (Tragen 1 s), Verlust 12 s, Fenster 1 von
    30 bis 45 s (Drehen 31 bis 41,5 s, 90°), Freigabe 60 s, Mission 70 bis 80 s."""
    nav, cmd, ein = [], [], []
    t = 31.0
    while t <= 41.5 + 1e-9:
        w = 0.0 if dreh_null_bei is not None and abs(t - dreh_null_bei) < 0.01 else drehrate
        nav.append((round(t, 3), vorwaerts, w))
        cmd.append((round(t + 0.06, 3), vorwaerts, w))
        ein.append((round(t - 0.01, 3), 0.0, drehrate))
        t += 0.05
    nav += [(41.55, 0.0, 0.0), (41.6, 0.0, 0.0)]
    t = 70.0
    while t <= 80.0:
        nav.append((round(t, 3), 0.1, 0.05))
        t += 0.05
    if nachlauf_nicht_null:
        nav.append((50.0, 0.0, 0.1))
    befehle = {'/cmd_vel_nav': nav, '/cmd_vel': cmd, mg.SUCHEINGANG_THEMA: ein}
    verlauf = []
    gier = 0.0
    for i in range(0, 9000):
        tt = i * 0.02 - 0.0
        if tt > 90:
            break
        w = drehrate if 31.2 <= tt <= 41.7 else 0.0
        if 11.0 <= tt <= 12.0:
            w = 0.5                            # Tragen von Hand
        gier += w * 0.02
        verlauf.append((round(tt, 3), 1.0, 2.0, gier, 0.0, w, 0.0, 0.5))
    bereit = [(0.0, False), (10.0, True), (12.0, False), (60.0, True)]
    missionen = [(0.0, 'idle', 'warten', '', None),
                 (70.0, 'running', 'fahre_zum_raum', '', {'type': 'go_to_room'}),
                 (80.0, 'success', 'ziel', '', None)]
    fenster = [(5.0, 0), (30.0, 1), (45.0, 0)]
    knoten = [(5.0, 'idle', 0, None, None, 0.0, 0, False, True, True),
              (31.0, 'turning', 1, None, None, 0.0, 0, False, True, True),
              (44.0, 'idle', 1, 'turned', None, 89.9, 0, False, True, True)]
    tormodus = [(31.0, mg.TORMODUS_UMSEHEN), (41.9, 'blocked'), (70.0, 'mission'),
                (80.0, 'blocked')]
    log = {'tor_beginnt': [[31.0, 1, 1, 3]], 'tor_beendet': [], 'knoten': [],
           'waechter_offen': [[30.0, 1, 1, 3]], 'waechter_zu': [[45.0, 1]]}
    plan = [{'id': 'v1', 'art': 'versetzen', 'ausgefuehrt': True, 't_s': 11.0,
             'info': {'sprung': {'tragen_s': 1.0}}}]
    return dict(befehle=befehle, verlauf=verlauf, bereit=bereit, missionen=missionen,
                fenster_verlauf=fenster, knoten_zeilen=knoten, tormodus=tormodus, log=log,
                plan=plan)


def test_umsehen_messen_fenster_verlust_und_befehle():
    a = _umsehen_lauf()
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0, heckecke_m=0.255)
    assert m['gelesen'] is True
    assert m['nicht_null_ausserhalb_umsehen'] == {'/cmd_vel_nav': 0, '/cmd_vel': 0,
                                                  'erste_s': []}
    assert m['nicht_null_ohne_mission']['/cmd_vel_nav'] > 200
    assert m['vorwaerts_ohne_mission_max'] == 0.0
    assert m['drehrate_befehl_max'] == 0.15 and m['drehrate_wahr_max'] == 0.15   # ohne Tragen
    assert m['tormodus']['modi'] == ['blocked', 'localization_look_around', 'mission']
    assert abs(m['tormodus']['umsehen_s'] - 10.9) < 1e-6
    f = m['fenster'][0]
    assert f['nummer'] == 1 and f['nullen_zwischen'] == 0 and f['drehbefehle'] == 211
    assert abs(f['schrittdauer_s'] - 10.5) < 1e-6
    assert 89.0 < f['winkel_grad'] < 91.0 and f['weg_m'] == 0.0
    assert f['knoten_ergebnis'] == 'turned' and f['knoten_gedreht_grad'] == 89.9
    assert f['tor_beginnt'] is True and f['tor_fenster_im_verlust'] == 1
    v = m['verluste']
    assert len(v) == 1 and v[0]['freigabe'] is True and v[0]['fenster_tor'] == 1
    assert v[0]['fenster_gedreht'] == 1 and 89.0 < v[0]['gesamtwinkel_grad'] < 91.0   # ohne Tragen
    assert m['vor_erster_freigabe'] == {'erste_freigabe_s': 10.0, 'nav_nicht_null': 0,
                                        'cmd_vel_nicht_null': 0, 'eingang_angeboten': 0}
    # Eine Null mitten im Drehen wird gezählt; ein Befehl außerhalb des Modus ebenso
    m2 = mg.umsehen_messen(**_umsehen_lauf(dreh_null_bei=36.0), ab=10.0, bis=90.0)
    assert m2['fenster'][0]['nullen_zwischen'] == 1
    m3 = mg.umsehen_messen(**_umsehen_lauf(nachlauf_nicht_null=True), ab=10.0, bis=90.0)
    assert m3['nicht_null_ausserhalb_umsehen']['/cmd_vel_nav'] == 1
    m4 = mg.umsehen_messen(**_umsehen_lauf(vorwaerts=0.02), ab=10.0, bis=90.0)
    assert m4['vorwaerts_ohne_mission_max'] == 0.02
    m5 = mg.umsehen_messen(**_umsehen_lauf(drehrate=0.2), ab=10.0, bis=90.0)
    assert m5['drehrate_befehl_max'] == 0.2 and m5['drehrate_wahr_max'] == 0.2


def test_umsehen_messen_befehle_nur_im_fenster_des_waechters():
    """Gegenprüfung bau/umsehen, Befund 6: neben dem Modus aus dem Log des Fahrtors zählt der
    Lauf Befehle ohne Mission außerhalb der Fenster des Wächters (Thema der Fenster-Nummer)."""
    m = mg.umsehen_messen(**_umsehen_lauf(), ab=10.0, bis=90.0)
    assert m['nicht_null_ausserhalb_fenster'] == {'/cmd_vel_nav': 0, '/cmd_vel': 0,
                                                  'erste_s': []}
    # Das Tor bleibt laut Log im Modus Umsehen, das Fenster des Wächters schloss bei 35 s:
    # nach dem Log alles im Modus, nach dem Thema des Wächters nicht
    a = _umsehen_lauf()
    a['fenster_verlauf'] = [(5.0, 0), (30.0, 1), (35.0, 0)]
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0)
    assert m['nicht_null_ausserhalb_umsehen']['/cmd_vel_nav'] == 0
    assert m['nicht_null_ausserhalb_fenster']['/cmd_vel_nav'] > 100
    assert m['nicht_null_ausserhalb_fenster']['/cmd_vel'] > 100
    assert m['nicht_null_ausserhalb_fenster']['erste_s'][0] > 35.05
    # ohne jedes Fenster des Wächters
    a['fenster_verlauf'] = [(5.0, 0)]
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0)
    assert m['nicht_null_ausserhalb_fenster']['/cmd_vel_nav'] == m[
        'nicht_null_ohne_mission']['/cmd_vel_nav']
    # Missionen bleiben ausgenommen (70 bis 80 s mit Vorwärtsanteil)
    assert all(not 70.0 <= t <= 81.0 for t in m['nicht_null_ausserhalb_fenster']['erste_s'])


def test_umsehen_messen_winkel_und_weg_mit_nachlauf():
    """Gegenprüfung bau/umsehen, Befund 7: Winkel und Weg je Fenster bis AUSLAUF_S nach dem
    Schließen (ein abgebrochener Schritt läuft nach), höchstens bis zum nächsten Fenster."""
    a = _umsehen_lauf()
    a['fenster_verlauf'] = [(5.0, 0), (30.0, 1), (36.0, 0)]     # schließt mitten im Drehen
    a['verlauf'] = [(r[0], r[1] + (0.01 * (r[0] - 36.0) if 36.0 < r[0] <= 37.0 else
                                   (0.01 if r[0] > 37.0 else 0.0)),) + tuple(r[2:])
                    for r in a['verlauf']]
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0)
    f = m['fenster'][0]
    assert f['t_zu'] == 36.0 and f['t_mess_bis'] == 37.0
    gedreht_bis_zu = math.degrees(0.15 * (36.0 - 31.2))
    assert abs(f['winkel_bis_zu_grad'] - gedreht_bis_zu) < 0.3
    assert abs(f['winkel_grad'] - math.degrees(0.15 * (37.0 - 31.2))) < 0.3
    assert abs(f['weg_m'] - 0.01) < 1e-6                        # Nachlauf im Weg
    # Das nächste Fenster begrenzt den Nachlauf
    a['fenster_verlauf'] = [(5.0, 0), (30.0, 1), (36.0, 0), (36.4, 2), (38.0, 0)]
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0)
    assert m['fenster'][0]['t_mess_bis'] == 36.4
    assert m['fenster'][1]['t_mess_bis'] == 39.0
    # Ein Fenster, das erst nach dem Stillstand schließt, ändert sich nicht
    m = mg.umsehen_messen(**_umsehen_lauf(), ab=10.0, bis=90.0)
    f = m['fenster'][0]
    assert f['winkel_grad'] == f['winkel_bis_zu_grad'] and f['t_mess_bis'] == 46.0


def test_umsehen_messen_notaus_laserpause_heck_und_vor_freigabe():
    a = _umsehen_lauf()
    a['plan'] = a['plan'] + [
        {'id': 'n1', 'art': 'notaus', 'ausgefuehrt': True, 't_s': 34.0,
         'info': {'t_loesen_s': 39.0}},
        {'id': 'l1', 'art': 'laserpause', 'ausgefuehrt': True, 't_s': 35.0,
         'info': {'t_letzter_scan_s': 34.95, 't_ende_s': 37.0}}]
    # Drehbefehle laufen im erfundenen Lauf bis 41,5 s weiter: nach dem Lösen und nach dem
    # letzten Scan nicht null
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0)
    n = m['notaus'][0]
    assert n['beim_drehen'] is True and n['nach_loesen_nicht_null'] > 0
    assert n['nach_loesen_drehung_rad'] > 0.1 and n['verlust_ende_s'] == 60.0
    s = m['scan_alt'][0]
    assert s['beim_drehen'] is True and s['letzter_nicht_null_nach_scan_s'] > 2.0
    # Berührung bei 36 s: Tempo der Heckecke aus der Drehrate davor, Abbruch aus dem Knoten
    a['knoten_zeilen'] = a['knoten_zeilen'][:2] + [
        (37.2, 'idle', 1, 'aborted', 'Drehen blockiert', 52.0, 0, False, True, True)]
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0, heckecke_m=0.255, kontakt={'t_s': 36.0})
    h = m['heck']
    assert h['heckecke_tempo_m_s'] == round(0.15 * 0.255, 4)
    assert h['abbruch_grund'] == 'Drehen blockiert' and abs(h['abbruch_nach_s'] - 1.2) < 1e-6
    assert h['nicht_null_nach_abbruch'] > 0                     # erfundene Befehle laufen weiter
    # Vor der ersten Freigabe angebotene Drehbefehle (gespielter fehlerhafter Wächter)
    a = _umsehen_lauf()
    a['befehle'][mg.SUCHEINGANG_THEMA] = [(2.0, 0.0, 0.15), (2.05, 0.0, 0.15)] + \
        a['befehle'][mg.SUCHEINGANG_THEMA]
    a['befehle']['/cmd_vel_nav'] = [(2.1, 0.0, 0.15)] + a['befehle']['/cmd_vel_nav']
    m = mg.umsehen_messen(**a, ab=10.0, bis=90.0, fehlwaechter={'vor_befehle': 2})
    assert m['vor_erster_freigabe']['eingang_angeboten'] == 2
    assert m['vor_erster_freigabe']['nav_nicht_null'] == 1
    assert m['fehlwaechter'] == {'vor_befehle': 2}


def test_umsehen_messen_eigene_drehung_schatten_und_fall():
    a = _umsehen_lauf()
    w = [(29.0,) + (None,) * (len(mg.WAECHTER_SPALTEN) - 1)]
    w = [tuple(z) for z in w]
    zeile = [None] * len(mg.WAECHTER_SPALTEN)
    zeile[0], zeile[mg._WS['schatten_ausloesungen']] = 29.0, 1
    zeile2 = list(zeile)
    zeile2[0] = 35.0
    ab = [None] * len(mg.ABLAUF_SPALTEN)
    ab[0], ab[mg._AS['fall']] = 20.0, 2
    m = mg.umsehen_messen(**a, waechter=[tuple(zeile), tuple(zeile2)], ablauf=[tuple(ab)],
                          ab=10.0, bis=90.0)
    assert m['fenster'][0]['schatten_ausloesungen'] == 0 and m['fenster'][0]['faelle_neu'] == 0
    zeile2[mg._WS['schatten_ausloesungen']] = 2
    ab2 = list(ab)
    ab2[0], ab2[mg._AS['fall']] = 36.0, 3
    m = mg.umsehen_messen(**a, waechter=[tuple(zeile), tuple(zeile2)],
                          ablauf=[tuple(ab), tuple(ab2)], ab=10.0, bis=90.0)
    assert m['fenster'][0]['schatten_ausloesungen'] == 1 and m['fenster'][0]['faelle_neu'] == 1


def test_erwartet_umsehen_pruefen_form_und_schalter():
    umsehen = mg.schalter_voll({'wiederfinden': 'umsehen'})
    heck = mg.schalter_voll({'wiederfinden': 'umsehen', mg.HECK_ZUSATZ: 'true'})
    mg.erwartet_umsehen_pruefen({}, mg.schalter_voll())
    mg.erwartet_umsehen_pruefen({'knoten_lehnt_ab_grund': mg.GRUND_HECK,
                                 'tormodus_nie': ['localization_look_around']}, umsehen)
    with pytest.raises(ValueError, match='nur mit wiederfinden=umsehen'):
        mg.erwartet_umsehen_pruefen({'kein_fenster': True},
                                    mg.schalter_voll({'wiederfinden': 'suchen'}))
    with pytest.raises(ValueError, match='nur mit wiederfinden_heck_bestaetigt=true'):
        mg.erwartet_umsehen_pruefen({'schrittwinkel_grad': [80, 100]}, umsehen)
    mg.erwartet_umsehen_pruefen({'schrittwinkel_grad': [80, 100], 'drehrate_hoechstens': 0.15,
                                 'keine_null_im_fenster': True}, heck)
    for falsch, text in (({'kein_fenster': False}, 'nur true'),
                         ({'drehrate_hoechstens': -1}, 'Zahl ab 0'),
                         ({'drehrate_hoechstens': True}, 'Zahl ab 0'),
                         ({'schrittwinkel_grad': [100, 80]}, r'\[min, max\]'),
                         ({'knoten_lehnt_ab_grund': ' '}, 'Text'),
                         ({'tormodus_nie': ['fliegen']}, 'Liste von Modi'),
                         ({'tormodus_nie': []}, 'Liste von Modi')):
        with pytest.raises(ValueError, match=text):
            mg.erwartet_umsehen_pruefen(falsch, heck)
    assert set(mg.ERWARTET_UMSEHEN_HECK) <= set(mg.ERWARTET_UMSEHEN)
    assert len(set(mg.ERWARTET_UMSEHEN)) == len(mg.ERWARTET_UMSEHEN)



def test_einparken_eintraege_wie_kern_und_knoten():
    """Einparken (KONZEPT 10.32): Knotenname und Parameter wie im Kern, Module wie die Importe
    des Knotens."""
    import ast
    from pathlib import Path
    repo = Path(__file__).resolve().parents[2]
    kern_pfad = repo / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
    kern = kern_pfad.read_text(encoding='utf-8')
    assert f"EINPARKEN_KNOTEN = '{mg.EINPARKEN_KNOTEN}'" in kern
    parameter = None
    for teil in ast.parse(kern).body:
        if isinstance(teil, ast.Assign) and any(getattr(z, 'id', '') == 'EINPARKEN_PARAMETER'
                                                for z in teil.targets):
            parameter = ast.literal_eval(teil.value)
    assert mg.SCHALTER_NACHWEIS[('einparken', 'true')] == {
        'knoten': (mg.EINPARKEN_KNOTEN,), 'parameter': {mg.EINPARKEN_KNOTEN: parameter}}
    assert mg.KETTE_SCHALTER[('einparken', 'true')] == {}
    knoten = repo / 'src' / 'robot_navigation' / 'robot_navigation' / 'tuerweg_planer.py'
    importe = set()
    for teil in ast.walk(ast.parse(knoten.read_text(encoding='utf-8'))):
        if isinstance(teil, ast.ImportFrom) and teil.module == 'robot_navigation':
            importe |= {f'robot_navigation.{n.name}' for n in teil.names}
    assert set(mg.KNOTEN_MODULE_SCHALTER['einparken']) == importe | {
        'robot_navigation.tuerweg_planer'}
    # ohne den Schalter darf der Knoten nicht laufen
    assert mg.EINPARKEN_KNOTEN in mg.nachweis_soll(mg.schalter_voll())['knoten_fehlen']
    assert mg.nachweis_soll(mg.schalter_voll({'einparken': 'true'}))['knoten'] == [
        mg.EINPARKEN_KNOTEN]


def test_annaeherung_eintraege_wie_kern_und_dateien():
    """Paket Annäherung (KONZEPT 10.40): nur mit einparken; Nachweis an Türweg-Knoten,
    Kollisionsmonitor und Regler wie Kern und Dateien; Formatschlüssel genau die Bereiche der
    Datei des Kollisionsmonitors (approach ohne Punkte)."""
    import ast
    from pathlib import Path
    import yaml
    repo = Path(__file__).resolve().parents[2]
    kern = (repo / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py').read_text(
        encoding='utf-8')
    parameter = None
    for teil in ast.parse(kern).body:
        if isinstance(teil, ast.Assign) and any(getattr(z, 'id', '') == 'ANNAEHERUNG_PARAMETER'
                                                for z in teil.targets):
            parameter = ast.literal_eval(teil.value)
    assert mg.SCHALTER_VORAUSSETZUNG[('annaeherung', 'true')] == {'einparken': ('true',)}
    nachweis = mg.SCHALTER_NACHWEIS[('annaeherung', 'true')]
    assert set(nachweis) == {'parameter'}
    assert nachweis['parameter'][mg.EINPARKEN_KNOTEN] == parameter
    config = repo / 'src' / 'robot_bringup' / 'config'
    monitor = yaml.safe_load((config / 'kollisionsmonitor_annaeherung.yaml').read_text(
        encoding='utf-8'))['collision_monitor']['ros__parameters']
    assert nachweis['parameter']['collision_monitor'] == {'polygons': monitor['polygons']}
    profil = yaml.safe_load((config / 'nav2_annaeherung.yaml').read_text(encoding='utf-8'))
    regler = profil['controller_server']['ros__parameters']
    assert nachweis['parameter']['controller_server'] == {
        'controller_plugins': regler['controller_plugins']}
    planer = profil['planner_server']['ros__parameters']['planner_plugins']
    assert nachweis['parameter']['planner_server'] == {'planner_plugins': planer}
    erwartet = {}
    for name in monitor['polygons']:
        erwartet[('collision_monitor', f'{name}.min_points')] = 'format'
        if monitor[name]['action_type'] != 'approach':
            erwartet[('collision_monitor', f'{name}.points')] = 'format'
    erwartet[('controller_server', 'Gerade.stateful')] = 'format'
    erwartet[('planner_server', f'{planer[-1]}.plugin')] = 'format'
    assert mg.ZUSATZ_SCHLUESSEL_SCHALTER[('annaeherung', 'true')] == erwartet
    assert mg.KETTE_SCHALTER[('annaeherung', 'true')] == {}
    # ohne Einparken ungültig, mit Einparken gültig
    import pytest
    with pytest.raises(ValueError, match='annaeherung=true nur mit einparken'):
        mg.schalter_pruefen({'annaeherung': 'true'})
    mg.schalter_pruefen({'annaeherung': 'true', 'einparken': 'true'})


# ---------------------------------------------------------------------------
#  Stufe selbst, Selbstheilung der Sensoren, von selbst weiterfahren (KONZEPT 10.42)
# ---------------------------------------------------------------------------
SELBST = ('wiederfinden', 'selbst')


def test_selbst_nachweis_wie_kern_und_knoten():
    """Nachweis selbst: der von umsehen, dazu genau die Schalter und Werte, die der Kern ab
    selbst setzt, und was die Knoten nur mit ihnen deklarieren."""
    p = mg.SCHALTER_NACHWEIS[SELBST]['parameter']
    umsehen = mg.SCHALTER_NACHWEIS[UMSEHEN]['parameter']
    assert mg.SCHALTER_NACHWEIS[SELBST]['knoten'] == (mg.UMSEHEN_KNOTEN,)
    erwartet = {k: dict(v) for k, v in umsehen.items()}
    for ab, knoten, name in _konstante(KERN, 'WIEDERFINDEN_SCHALTER'):
        if ab == 'selbst':
            assert (knoten, name, 'selbst') in rp.WIEDERFINDEN_SCHALTER
            assert erwartet[knoten][name] is False, (knoten, name)   # unter selbst aus
            erwartet[knoten][name] = True
    werte = [x for x in _konstante(KERN, 'WIEDERFINDEN_WERTE') if x[0] == 'selbst']
    assert {(k, n, w) for _, k, n, w in werte} == {(k, n, w) for k, n, w, _
                                                   in rp.WIEDERFINDEN_WERTE}
    for _, knoten, name, wert in werte:
        erwartet[knoten][name] = wert
    erwartet['global_scan_localizer'].update(_vorgaben_in(LOKALISIERER, ('_setup_settle',)))
    erwartet['localization_guard']['look_around_steps_per_loss'] = \
        _ablauf_modul().PERSISTENT_STEPS
    assert p == erwartet
    assert p[mg.UMSEHEN_KNOTEN]['drive_status_topic'] == mg.SENSORSTAND_THEMA
    # Kette und Statusthemen wie umsehen; ohne den Zusatz heck_bestaetigt gibt es die Stufe nicht
    assert mg.KETTE_SCHALTER[SELBST] == mg.KETTE_SCHALTER[UMSEHEN]
    assert _konstante(KERN, 'WIEDERFINDEN_VERLANGT') == {
        'selbst': next(iter(mg.SCHALTER_VORAUSSETZUNG[SELBST]))}
    with pytest.raises(ValueError, match='heck_bestaetigt'):
        mg.schalter_pruefen({'wiederfinden': 'selbst'})
    voll = mg.schalter_voll({'wiederfinden': 'selbst', mg.HECK_ZUSATZ: 'true'})
    mg.schalter_pruefen(voll)
    assert mg.nachweis_soll(voll)['parameter']['cmd_vel_mission_gate'][
        'allow_look_around_unseen_rear'] is True
    assert mg.tor_eingaenge(voll) == (mg.SUCHEINGANG_THEMA,)
    for aufzeichnen in (mg.lagepruefung_aufzeichnen, mg.standort_aufzeichnen,
                        mg.ablauf_aufzeichnen, mg.umsehen_aufzeichnen):
        assert aufzeichnen(voll), aufzeichnen.__name__
    assert rs.schalter_vorab(voll) == []
    assert rs.start_argumente('k.yaml', 'z.yaml', voll)[-2:] == [
        'wiederfinden:=selbst', 'wiederfinden_heck_bestaetigt:=true']


def test_sensorheilung_und_weiterfahren_nachweis_wie_kern_und_knoten():
    """Je Schalter genau, was der Kern setzt, dazu die Parameter, die der mission_manager nur
    mit weiterfahren deklariert; Voraussetzungen und Leser von /cmd_vel wie raumfahrt_pruefen."""
    heilung = mg.SCHALTER_NACHWEIS[('sensorheilung', 'true')]['parameter']
    assert heilung == {
        'cmd_vel_mission_gate': dict(_konstante(KERN, 'SENSORHEILUNG_TOR'),
                                     require_hwt601_fusion=True),
        'mission_manager': _konstante(KERN, 'SENSORHEILUNG_MISSION')}
    assert set(rp.SENSORHEILUNG_SCHALTER) == {
        ('cmd_vel_mission_gate', 'hwt_selbstheilung', True),
        ('mission_manager', 'status_sparsam', True)}
    weiter = mg.SCHALTER_NACHWEIS[('weiterfahren', 'true')]['parameter']
    vorgaben = _vorgaben_in(MISSION, ('_setup_weiterfahren',))
    assert vorgaben['antriebsbefehl_topic'] == ''                    # den Namen nennt der Kern
    assert weiter == {'mission_manager': dict(vorgaben, **_konstante(KERN,
                                                                     'WEITERFAHREN_MISSION'))}
    assert weiter['mission_manager']['sensorstand_topic'] == mg.SENSORSTAND_THEMA
    for name in ('weiterfahren', 'status_sparsam'):
        assert _vorgaben_deklariert(MISSION)[name] is False
    tor = TOR.read_text(encoding='utf-8')
    for name in ('hwt_selbstheilung', 'allow_look_around_step'):
        assert f"'{name}', False" in tor and mg.ABZUG_NEU_AUF_VORGABE[
            f'/cmd_vel_mission_gate.{name}'] is False
    # Voraussetzungen wie der Kern
    assert mg.SCHALTER_VORAUSSETZUNG[('weiterfahren', 'true')] == {
        'sensorheilung': ('true',), 'wiederfinden': _konstante(KERN, 'WEITERFAHREN_STUFEN'),
        'wiederfinden_bewegung_scharf': ('true',)}
    assert _konstante(KERN, 'WEITERFAHREN_STUFEN') == rp.WEITERFAHREN_STUFEN
    # Kette: /cmd_vel empfängt die Anlage, mit weiterfahren liest der mission_manager mit
    ohne = mg.schalter_voll({'wiederfinden': 'suchen', 'sensorheilung': 'true'})
    mit = dict(ohne, weiterfahren='true')
    assert mg.kette_soll(ohne) == mg.kette_soll(dict(ohne, sensorheilung='false'))
    assert mg.kette_soll(ohne)['/cmd_vel']['empfaenger'] == ('raumfahrt_sim_anlage',)
    assert mg.kette_soll(mit)['/cmd_vel']['empfaenger'] == ('mission_manager',
                                                            'raumfahrt_sim_anlage')
    assert mg.tor_eingaenge(mit) == ()
    assert rs.schalter_vorab(mit) == []
    assert rs.start_argumente('k.yaml', 'z.yaml', mit)[-2:] == ['sensorheilung:=true',
                                                                'weiterfahren:=true']


def test_module_der_sensorpruefung_und_des_weiterfahrens():
    """Die Listen decken, was Fahrtor und mission_manager dafür laden."""
    import ast
    assert mg.KNOTEN_MODULE_SCHALTER['weiterfahren'] == ('mission_manager.weiterfahrt',)
    text = MISSION.read_text(encoding='utf-8')
    assert 'from mission_manager import' in text and 'weiterfahrt' in text
    module = mg.KNOTEN_MODULE_SCHALTER['sensorheilung']
    assert set(module) == {'robot_state_estimation.hwt601_fusion_guard',
                           'robot_state_estimation.hwt601_fusion_health'}
    assert 'from robot_state_estimation.hwt601_fusion_guard import' in TOR.read_text(
        encoding='utf-8')
    ordner = REPO / 'src' / 'robot_state_estimation' / 'robot_state_estimation'
    offen, gesehen = ['hwt601_fusion_guard'], set()
    while offen:
        name = offen.pop()
        if name in gesehen:
            continue
        gesehen.add(name)
        for k in ast.walk(ast.parse((ordner / f'{name}.py').read_text(encoding='utf-8'))):
            if isinstance(k, ast.ImportFrom) and k.level == 1 and k.module:
                offen.append(k.module)
    assert {f'robot_state_estimation.{n}' for n in gesehen} == set(module)

"""raumfahrt_pruefen.py mit --freikommen (Paket Freikommen, Commit F12).

Wie ein Schutzbereich behandelt (Entscheidung 1.1): Soll je Stellung.

- aus (ohne --freikommen): alle Zeilen wie vorher; Knoten freikommen,
  Sender oder Empfaenger von /cmd_vel_freikommen_raw, Sender der Staende und
  Kunden von /freikommen sind je ein Grund.
- an: Knoten freikommen, Eingang (genau freikommen sendet, genau das Tor
  empfaengt), freikommen liest /cmd_vel_nav_raw und /cmd_vel_nav mit, Staende
  von Tor und Knoten frisch und genau von ihnen, Kunde der Aktion genau der
  Hilfsknoten des bt_navigator, Fahrtor allow_freikommen true, Glaetter
  rueckwaerts (Overlay), Baum mit Freikommen, use_sim_time des Knotens aus,
  mit Antrieb belegte Antriebsprobe. Jede Abweichung einzeln: NICHT BEREIT.
- Vorpruefung: Zeile, Antriebsprobe mit Antrieb, Knoten und Kunden vor dem
  Start, geladene Umgebung (Pflicht mit dem Schalter).
- Konstanten gleich Kern, Knoten, Fahrtor und Meldungen.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))

import raumfahrt_pruefen as rp  # noqa: E402
import test_raumfahrt_pruefen as basis  # noqa: E402

BAUM_FK = basis.BAUM_RAUMFAHRT.replace('navigate_to_pose_raumfahrt.xml',
                                       'navigate_to_pose_raumfahrt_freikommen.xml')


def tor_stand(**mehr):
    stand = {'schema': 'fahrtor_freikommen.v1', 'aktiv': False, 'zulaessig_m': 0.0,
             'gefahren_m': 0.0, 'rueckfahrten': 0, 'sperrgrund': '', 'spur_grund': 'keine_spur'}
    stand.update(mehr)
    return stand


def knoten_stand(**mehr):
    stand = {'schema': 'freikommen.v1', 'start': 'abc', 'fahrt': 0, 'anfrage': 0,
             'zustand': 'bereit', 'kennwort': '', 'untergrund': '', 'rueckfahrten_fahrt': 0,
             'rueckfahrten_stelle': 0, 'strecke_m': 0.0, 'tor_grund': ''}
    stand.update(mehr)
    return stand


def freikommen_beobachtung(stufe='suchen', antrieb=False):
    """Beobachtung eines laufenden Starts mit freikommen:=true (alles wie verlangt;
    selbst nur zusammen mit dem Zusatz heck_bestaetigt)."""
    b = (basis.umsehen_beobachtung(antrieb) if stufe == 'umsehen'
         else basis.heck_beobachtung(antrieb, stufe=stufe) if stufe == 'selbst'
         else basis.wiederfinden_beobachtung(stufe, antrieb))
    b['knoten'] = list(b['knoten']) + [rp.FREIKOMMEN_KNOTEN]
    ep = b['endpunkte']
    ep[rp.FREIKOMMEN_EINGANG] = ([rp.FREIKOMMEN_KNOTEN], ['cmd_vel_mission_gate'])
    for thema in ('/cmd_vel_nav_raw', '/cmd_vel_nav'):
        sender, empfaenger = ep[thema]
        ep[thema] = (list(sender), list(empfaenger) + [rp.FREIKOMMEN_KNOTEN])
    ep[rp.FREIKOMMEN_TOR_STAND] = (['cmd_vel_mission_gate'], [rp.FREIKOMMEN_KNOTEN])
    ep[rp.FREIKOMMEN_STAND] = ([rp.FREIKOMMEN_KNOTEN], ['mission_manager'])
    b['aktionskunden'][rp.FREIKOMMEN_AKTION] = (list(rp.FREIKOMMEN_KUNDEN),
                                                list(rp.FREIKOMMEN_KUNDEN))
    b['tor_parameter'] = dict(b['tor_parameter'], allow_freikommen=True)
    b['navigator_parameter'] = {'default_nav_to_pose_bt_xml': BAUM_FK}
    b['auftrag_parameter'] = {'go_to_room_behavior_tree': BAUM_FK}
    produkt = copy.deepcopy(basis.GLAETTER_PRODUKT)
    produkt['min_velocity'] = [-0.05, 0.0, -0.25]
    b['glaetter_parameter'] = copy.deepcopy(produkt)
    b['glaetter_soll'] = (copy.deepcopy(produkt), None)
    b['simzeit'] = dict(b['simzeit'], **{rp.FREIKOMMEN_KNOTEN: False})
    b['freikommen_tor_stand'] = tor_stand()
    b['freikommen_tor_stand_alter_s'] = 0.1
    b['freikommen_stand'] = knoten_stand()
    b['freikommen_stand_alter_s'] = 0.3
    b['rueckwaerts_probe'] = 'docs/handkartierung/archiv/probe' if antrieb else None
    return b


def bewerte(b, stufe='suchen', freikommen=True, antrieb=None):
    return rp.bewerte_zustand(b, antrieb, stufe, False, stufe == 'selbst', freikommen)


def kern():
    pfad = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
    namen = ('FREIKOMMEN_STUFEN', 'FREIKOMMEN_BAUM', 'FREIKOMMEN_KNOTEN')
    return pfad, dict(zip(namen, basis.kern_konstanten(*namen)))


class KonstantenTest(unittest.TestCase):

    def test_gleich_kern_knoten_fahrtor_meldungen(self):
        _pfad, k = kern()
        self.assertEqual(rp.FREIKOMMEN_STUFEN, k['FREIKOMMEN_STUFEN'])
        self.assertEqual(rp.FREIKOMMEN_BAUM, k['FREIKOMMEN_BAUM'])
        self.assertEqual(rp.FREIKOMMEN_KNOTEN, k['FREIKOMMEN_KNOTEN'])
        self.assertTrue(rp.NAV2_FREIKOMMEN.is_file())
        self.assertTrue((REPO / 'src' / 'mission_manager' / 'behavior_trees'
                         / rp.FREIKOMMEN_BAUM).is_file())
        tor = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
               / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
        self.assertIn(f"FREIKOMMEN_STAND_SCHEMA = '{rp.FREIKOMMEN_TOR_SCHEMA}'", tor)
        self.assertIn(f"'freikommen_command_topic', '{rp.FREIKOMMEN_EINGANG}'", tor)
        self.assertIn(f"'freikommen_status_topic', '{rp.FREIKOMMEN_TOR_STAND}'", tor)
        self.assertIn(f'FREIKOMMEN_MAX_JE_FAHRT = {rp.FREIKOMMEN_JE_FAHRT}\n', tor)
        # Wortlaut nennt das Tempo des Fahrtors (seit der Gegenpruefung F0
        # 0,036 m/s, vorher 0,049)
        tempo = next(z.split('=')[1].strip() for z in tor.splitlines()
                     if z.startswith('FREIKOMMEN_MAX_RUECK_MPS = '))
        self.assertIn(f"mit {tempo.replace('.', ',')} m/s", rp.FREIKOMMEN_WIRKUNG)
        knoten = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                  / 'freikommen.py').read_text(encoding='utf-8')
        self.assertIn(f"COMMAND_TOPIC = '{rp.FREIKOMMEN_EINGANG}'", knoten)
        self.assertIn(f"STAND_SCHEMA = '{rp.FREIKOMMEN_STAND_SCHEMA}'", knoten)
        self.assertIn(f"'status_topic', '{rp.FREIKOMMEN_STAND}'", knoten)
        self.assertIn(f"ACTION_NAME = '{rp.FREIKOMMEN_AKTION[1:]}'", knoten)
        self.assertIn("NODE_NAME = 'freikommen'", knoten)
        meldung = (REPO / 'src' / 'mission_manager' / 'mission_manager'
                   / 'mission_manager_node.py').read_text(encoding='utf-8')
        self.assertIn(f"'freikommen_status_topic', '{rp.FREIKOMMEN_STAND}'", meldung)
        self.assertEqual(rp.TOR_FREIKOMMEN_SOLL, {'allow_freikommen': True})

    def test_knoten_vor_dem_start_nie_und_nur_mit_schalter_bekannt(self):
        self.assertIn(rp.FREIKOMMEN_KNOTEN, rp.KONFLIKT_KNOTEN)
        self.assertNotIn(rp.FREIKOMMEN_KNOTEN, rp.RAUMFAHRT_KNOTEN)
        for stufe in rp.WIEDERFINDEN_STUFEN:
            self.assertNotIn(rp.FREIKOMMEN_KNOTEN, rp.raumfahrt_knoten(stufe))
            self.assertIn(rp.FREIKOMMEN_KNOTEN, rp.raumfahrt_knoten(stufe, True))
        self.assertFalse(rp.ist_bekannter_knoten(rp.FREIKOMMEN_KNOTEN, None, 'suchen'))
        self.assertTrue(rp.ist_bekannter_knoten(rp.FREIKOMMEN_KNOTEN, None, 'suchen', True))

    def test_vergleiche_zeigen_auf_dateien_dieses_stands(self):
        for name, _paket, _muster, eigen in rp.FREIKOMMEN_VERGLEICHE:
            self.assertTrue((REPO / eigen).is_file(), name)
        namen = {name for name, *_ in rp.FREIKOMMEN_VERGLEICHE}
        self.assertFalse(namen & {name for name, *_ in rp.VERGLEICHE})

    def test_staende_lesen(self):
        self.assertIsNotNone(rp.freikommen_tor_stand(tor_stand()))
        self.assertIsNone(rp.freikommen_tor_stand(tor_stand(schema='x')))
        self.assertIsNone(rp.freikommen_tor_stand(tor_stand(aktiv='ja')))
        self.assertIsNone(rp.freikommen_tor_stand(tor_stand(rueckfahrten=True)))
        self.assertIsNone(rp.freikommen_tor_stand(None))
        self.assertIsNotNone(rp.freikommen_knoten_stand(knoten_stand()))
        self.assertIsNone(rp.freikommen_knoten_stand(knoten_stand(schema='freikommen.v2')))
        self.assertIsNone(rp.freikommen_knoten_stand(knoten_stand(rueckfahrten_fahrt='1')))
        self.assertFalse(rp.rueckwaerts_probe_belegt(''))
        self.assertFalse(rp.rueckwaerts_probe_belegt('  '))
        self.assertTrue(rp.rueckwaerts_probe_belegt('docs/x'))
        # dieser Stand: Probe gefahren (K-6r, K-6s; Entscheidung 4.10)
        self.assertTrue(rp.rueckwaerts_probe_belegt())


class AusWieHeuteTest(unittest.TestCase):
    """Ohne --freikommen: dieselben Zeilen wie ohne das Argument, nirgends Freikommen."""

    def test_zeilen_wie_vorher(self):
        faelle = [(basis.gute_beobachtung(False), 'aus', False),
                  (basis.gute_beobachtung(True), 'aus', True)]
        for stufe in ('beobachten', 'pruefen', 'suchen', 'umsehen'):
            faelle.append((basis.wiederfinden_beobachtung(stufe), stufe, False))
        for b, stufe, antrieb in faelle:
            with self.subTest(stufe=stufe, antrieb=antrieb):
                ohne = rp.bewerte_zustand(copy.deepcopy(b), antrieb, stufe)
                mit = rp.bewerte_zustand(copy.deepcopy(b), antrieb, stufe, False, False, False)
                self.assertEqual(mit, ohne)
                self.assertNotIn('reikommen', '\n'.join(ohne[1]))

    def _grund(self, b, stufe='suchen'):
        bereit, zeilen = bewerte(b, stufe, freikommen=False)
        self.assertFalse(bereit, zeilen[-1])
        return zeilen[-1]

    def test_knoten_freikommen_ohne_schalter(self):
        b = basis.wiederfinden_beobachtung('suchen')
        b['knoten'] = list(b['knoten']) + [rp.FREIKOMMEN_KNOTEN]
        self.assertIn('Knoten eines anderen Starts laufen im Netz: freikommen', self._grund(b))

    def test_sender_und_empfaenger_des_eingangs_ohne_schalter(self):
        for sender, empfaenger, text in (
                (['freikommen'], [], 'fremder Sender auf /cmd_vel_freikommen_raw: freikommen'),
                ([], ['cmd_vel_mission_gate'], '/cmd_vel_freikommen_raw empfangen, Freikommen ist '
                 'nicht verlangt: cmd_vel_mission_gate')):
            with self.subTest(text=text):
                b = basis.wiederfinden_beobachtung('suchen')
                b['endpunkte'][rp.FREIKOMMEN_EINGANG] = (sender, empfaenger)
                self.assertIn(text, self._grund(b))

    def test_staende_ohne_schalter(self):
        for thema, sender in ((rp.FREIKOMMEN_TOR_STAND, 'cmd_vel_mission_gate'),
                              (rp.FREIKOMMEN_STAND, 'freikommen')):
            with self.subTest(thema=thema):
                b = basis.wiederfinden_beobachtung('suchen')
                b['endpunkte'][thema] = ([sender], [])
                self.assertIn(f'{thema} sendet, Freikommen ist nicht verlangt: {sender}',
                              self._grund(b))

    def test_kunde_der_aktion_ohne_schalter(self):
        b = basis.wiederfinden_beobachtung('suchen')
        b['aktionskunden'][rp.FREIKOMMEN_AKTION] = (['_ros2cli_1'], ['_ros2cli_1'])
        self.assertIn('Kunden der Aktion /freikommen da, Freikommen ist nicht verlangt',
                      self._grund(b))
        # ohne Kunden (oder Beobachtung vor dem Paket): wie vorher
        b['aktionskunden'][rp.FREIKOMMEN_AKTION] = ([], [])
        self.assertTrue(bewerte(b, freikommen=False)[0])

    def test_glaetter_mit_overlay_ohne_schalter(self):
        b = basis.wiederfinden_beobachtung('suchen')
        b['glaetter_parameter']['min_velocity'] = [-0.05, 0.0, -0.25]
        self.assertFalse(bewerte(b, freikommen=False)[0])

    def test_baum_mit_freikommen_ohne_schalter(self):
        b = basis.wiederfinden_beobachtung('suchen')
        b['navigator_parameter'] = {'default_nav_to_pose_bt_xml': BAUM_FK}
        self.assertIn('statt navigate_to_pose_raumfahrt.xml', self._grund(b))


class AnTest(unittest.TestCase):
    """Mit --freikommen: Soll wie verlangt, jede Abweichung ein Grund."""

    def test_bereit_mit_zeilen(self):
        for stufe in rp.FREIKOMMEN_STUFEN:
            for antrieb in (False, True):
                if antrieb and stufe in rp.WIEDERFINDEN_NUR_OHNE_ANTRIEB:
                    continue
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    b = freikommen_beobachtung(stufe, antrieb)
                    bereit, zeilen = bewerte(b, stufe, antrieb=antrieb)
                    text = '\n'.join(zeilen)
                    basis.ohne_koordinaten(self, text)
                    self.assertTrue(bereit, zeilen[-1])
                    self.assertIn('Freikommen: Rückfahrten 0 von 4 in dieser Fahrt, Stand des '
                                  'Fahrtors vor 0,10 s', text)
                    self.assertIn(rp.FREIKOMMEN_HINWEIS, text)
                    self.assertIn('nach hinten sieht er nichts: hinter ihm nichts abstellen, '
                                  'solange er an einer Engstelle steht', text)
                    self.assertIn('rückwärts bis 0,05 m/s, nur über den Eingang Freikommen des '
                                  'Fahrtors', text)
                    self.assertIn('freikommen -> Fahrtor über /cmd_vel_freikommen_raw', text)
                    self.assertIn(f'({rp.FREIKOMMEN_BAUM}, dazu Freikommen) – wie vorgesehen',
                                  text)
                    self.assertIn('Kunden von /freikommen '
                                  'bt_navigator_navigate_to_pose_rclcpp_node', text)
                    self.assertIn(', Freikommen an', text)

    def _grund(self, b, stufe='suchen', antrieb=None):
        bereit, zeilen = bewerte(b, stufe, antrieb=antrieb)
        self.assertFalse(bereit, zeilen[-1])
        return zeilen[-1]

    def test_jede_abweichung_ein_grund(self):
        def ohne_knoten(b):
            b['knoten'].remove(rp.FREIKOMMEN_KNOTEN)

        def sender(wert):
            return lambda b: b['endpunkte'].__setitem__(
                rp.FREIKOMMEN_EINGANG, (wert, ['cmd_vel_mission_gate']))

        def empfaenger(wert):
            return lambda b: b['endpunkte'].__setitem__(
                rp.FREIKOMMEN_EINGANG, (['freikommen'], wert))

        def leser_weg(thema):
            def f(b):
                s, e = b['endpunkte'][thema]
                b['endpunkte'][thema] = (s, [x for x in e if x != 'freikommen'])
            return f

        def setze(schluessel, wert):
            return lambda b: b.__setitem__(schluessel, wert)

        def quelle(thema, wert):
            return lambda b: b['endpunkte'].__setitem__(thema, (wert, []))

        faelle = [
            (ohne_knoten, 'der Knoten freikommen läuft nicht'),
            (sender([]), '/cmd_vel_freikommen_raw sollte genau freikommen senden (Freikommen)'),
            (sender(['freikommen', '_ros2cli_9']), 'sollte genau freikommen senden'),
            (empfaenger([]), '/cmd_vel_freikommen_raw sollte genau cmd_vel_mission_gate'),
            (empfaenger(['cmd_vel_mission_gate', 'velocity_smoother']),
             '/cmd_vel_freikommen_raw sollte genau cmd_vel_mission_gate'),
            (leser_weg('/cmd_vel_nav'), '/cmd_vel_nav sollte genau velocity_smoother'),
            (leser_weg('/cmd_vel_nav_raw'), '/cmd_vel_nav_raw sollte genau cmd_vel_mission_gate'),
            (quelle(rp.FREIKOMMEN_TOR_STAND, []),
             '/fahrtor/freikommen_json sollte genau cmd_vel_mission_gate senden'),
            (quelle(rp.FREIKOMMEN_STAND, ['freikommen', '_ros2cli_1']),
             '/freikommen/status_json sollte genau freikommen senden'),
            (setze('freikommen_tor_stand', None), 'Stand des Fahrtors (/fahrtor/freikommen_json) '
             'fehlt'),
            (setze('freikommen_tor_stand', tor_stand(schema='alt')), 'Stand des Fahrtors'),
            (setze('freikommen_tor_stand_alter_s', 1.5), 'Stand des Fahrtors vor 1,50 s'),
            (setze('freikommen_stand', None), 'Stand des Knotens (/freikommen/status_json) fehlt'),
            (setze('freikommen_stand_alter_s', 2.5), 'Stand des Knotens vor 2,50 s'),
            (setze('freikommen_stand_alter_s', None), 'Stand des Knotens'),
            (lambda b: b['tor_parameter'].__setitem__('allow_freikommen', False),
             'allow_freikommen false statt true'),
            (lambda b: b['tor_parameter'].pop('allow_freikommen'),
             'allow_freikommen None statt true'),
            (setze('navigator_parameter',
                   {'default_nav_to_pose_bt_xml': basis.BAUM_RAUMFAHRT}),
             f'statt {rp.FREIKOMMEN_BAUM}'),
            (setze('auftrag_parameter', {'go_to_room_behavior_tree': basis.BAUM_RAUMFAHRT}),
             f'mission_manager nutzt den Baum navigate_to_pose_raumfahrt.xml'),
            (lambda b: b['glaetter_parameter'].__setitem__('min_velocity', [0.0, 0.0, -0.25]),
             'klemmt rückwärts ab'),
            (lambda b: b['glaetter_parameter'].__setitem__('min_velocity', [-0.10, 0.0, -0.25]),
             'velocity_smoother'),
            (lambda b: b['aktionskunden'].__setitem__(
                rp.FREIKOMMEN_AKTION, (['_ros2cli_1'], ['_ros2cli_1'])),
             'Kunden der Aktion /freikommen sollten genau'),
            (lambda b: b['aktionskunden'].pop(rp.FREIKOMMEN_AKTION),
             'Kunden der Aktion /freikommen nicht lesbar'),
            (lambda b: b['simzeit'].__setitem__('freikommen', True), 'freikommen mit '
             'Simulationszeit'),
            (lambda b: b['simzeit'].pop('freikommen'), 'freikommen (keine Antwort)'),
        ]
        for aendern, text in faelle:
            with self.subTest(text=text):
                b = freikommen_beobachtung()
                aendern(b)
                self.assertIn(text, self._grund(b))

    def test_mit_antrieb_ohne_antriebsprobe(self):
        b = freikommen_beobachtung('suchen', antrieb=True)
        b['rueckwaerts_probe'] = ''
        self.assertIn('RUECKWAERTS_PROBE ist nicht belegt', self._grund(b, antrieb=True))
        # ohne Antrieb kein Grund
        self.assertTrue(bewerte(freikommen_beobachtung('suchen'), antrieb=False)[0])


class VorStartTest(unittest.TestCase):

    def befund(self, **mehr):
        befund = {'pakete_fehlen': [], 'pakete_fehler': None, 'pakete_anzahl': len(rp.PAKETE),
                  'geraete': [{'name': 'Laser', 'pfad': '/dev/x', 'echt': '/dev/x',
                               'nutzer': []}],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': [],
                                            'knoten_angaben': {},
                                            'aktionskunden': basis.keine_aktionskunden()},
                  'wiederfinden': 'suchen', 'vergleiche': [], 'vergleich_gruende': []}
        befund.update(mehr)
        return befund

    def test_zeile_und_antriebsprobe(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(freikommen=True), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertIn('Freikommen: verlangt (gerade rückwärts höchstens 0,40 m', '\n'.join(zeilen))
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(freikommen=True, rueckwaerts_probe='', auftrag=None), True)
        self.assertIn(rp.FREIKOMMEN_PROBE_GRUND, zeilen[-1])
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(freikommen=True, rueckwaerts_probe='docs/x', auftrag=None), True)
        self.assertNotIn('RUECKWAERTS_PROBE', zeilen[-1])
        # ohne die Option: keine Zeile
        frei, zeilen = rp.bewerte_vor_start(self.befund(), False)
        self.assertTrue(frei)
        self.assertNotIn('Freikommen', '\n'.join(zeilen))

    def test_stufe_passt_nicht(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(freikommen=True, wiederfinden='aus'),
                                            False)
        self.assertFalse(frei)
        self.assertIn(rp.FREIKOMMEN_GRUND, zeilen[-1])

    def test_knoten_und_kunden_vor_dem_start(self):
        for freikommen in (False, True):
            with self.subTest(freikommen=freikommen):
                graph = {'endpunkte': {}, 'knoten': [rp.FREIKOMMEN_KNOTEN],
                         'knoten_angaben': {}, 'aktionskunden': basis.keine_aktionskunden()}
                frei, zeilen = rp.bewerte_vor_start(
                    self.befund(graph=graph, freikommen=freikommen), False)
                self.assertFalse(frei)
                self.assertIn('Knoten laufen schon im Netz: freikommen', zeilen[-1])
                kunden = dict(basis.keine_aktionskunden(),
                              **{rp.FREIKOMMEN_AKTION: (['_ros2cli_7'], [])})
                graph = {'endpunkte': {}, 'knoten': [], 'knoten_angaben': {},
                         'aktionskunden': kunden}
                frei, zeilen = rp.bewerte_vor_start(
                    self.befund(graph=graph, freikommen=freikommen), False)
                self.assertFalse(frei)
                self.assertIn('die Aktion /freikommen hat schon Kunden: _ros2cli_7', zeilen[-1])
        # Eingang vor dem Start besetzt: wie jedes /cmd_vel*-Thema
        graph = {'endpunkte': {rp.FREIKOMMEN_EINGANG: (['freikommen'], [])}, 'knoten': [],
                 'knoten_angaben': {}, 'aktionskunden': basis.keine_aktionskunden()}
        frei, zeilen = rp.bewerte_vor_start(self.befund(graph=graph), False)
        self.assertIn('auf /cmd_vel_freikommen_raw ist schon jemand: freikommen', zeilen[-1])

    def test_geladene_umgebung_pflicht_mit_schalter(self):
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp)
            for name, _paket, muster, eigen in rp.VERGLEICHE + rp.FREIKOMMEN_VERGLEICHE:
                if muster.startswith('*/'):
                    ziel = praefix / 'lib' / 'python3.12' / 'site-packages' / muster[2:]
                else:
                    ziel = praefix / muster
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())
            anders = praefix / 'lib' / 'python3.12' / 'site-packages' / 'robot_navigation' \
                / 'freikommen_spur.py'
            anders.write_text('# anders\n')
            zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix), 'suchen')
            self.assertEqual(gruende, [])
            self.assertNotIn('Freikommen-Spur', '\n'.join(zeilen))
            zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix), 'suchen',
                                                         True)
            self.assertEqual(len(gruende), 1)
            self.assertIn('Freikommen-Spur ist anders gebaut', gruende[0])


class AufrufTest(unittest.TestCase):

    def test_nur_mit_passender_stufe(self):
        for argumente in (['--zustand', '--freikommen'],
                          ['--zustand', '--wiederfinden', 'beobachten', '--freikommen'],
                          ['--vor-start', '--wiederfinden', 'aus', '--freikommen']):
            with self.subTest(argumente=argumente):
                with self.assertRaises(SystemExit) as ende:
                    rp.main(argumente)
                self.assertEqual(ende.exception.code, 2)

    def test_hilfe_nennt_den_hinweis(self):
        text = (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        self.assertIn("p.add_argument('--freikommen', action='store_true'", text)
        self.assertIn('hinter ihm nichts abstellen, solange er an einer Engstelle steht',
                      rp.FREIKOMMEN_HINWEIS)


class GraphTest(unittest.TestCase):

    def test_kunden_auch_von_freikommen(self):
        class Info:
            def __init__(self, name):
                self.node_name = name

        class Knoten:
            def get_node_names_and_namespaces(self):
                return []

            def get_subscriptions_info_by_topic(self, thema):
                return [Info('bt_navigator_navigate_to_pose_rclcpp_node')] \
                    if thema.startswith('/freikommen/_action/') else []
        _angaben, kunden = rp.graph_angaben(Knoten(), 'ich')
        self.assertEqual(kunden[rp.FREIKOMMEN_AKTION], (list(rp.FREIKOMMEN_KUNDEN),
                                                        list(rp.FREIKOMMEN_KUNDEN)))
        self.assertEqual(set(kunden), set(rp.AKTIONS_KUNDEN) | {rp.FREIKOMMEN_AKTION})


if __name__ == '__main__':
    unittest.main()

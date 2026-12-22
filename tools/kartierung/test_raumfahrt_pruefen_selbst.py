"""raumfahrt_pruefen.py mit --wiederfinden selbst, --sensorheilung, --weiterfahren (KONZEPT 10.42).

- Konstanten gleich den Startdateien; Namen und Vorgaben stehen in den Knoten.
- Stufe selbst: alle Schalter und Werte wie verlangt, sonst ein Grund; nur mit
  --heck-bestaetigt; Rat je Phase (der Wächter gibt nie endgültig auf).
- Sensorheilung und Weiterfahren: verlangt genau diese Werte und Meldungen der
  Knoten; ohne die Option alle Zeilen wie vorher, ein Schalter auf true ist
  dann ein Grund.
- Vorprüfung: Zeilen, Bedingungen, geladene Umgebung (Pflicht mit der Option).
"""
import copy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))

import raumfahrt_pruefen as rp  # noqa: E402
import test_raumfahrt_pruefen as basis  # noqa: E402
import test_raumfahrt_pruefen_einparken as ep_test  # noqa: E402

TOR = 'cmd_vel_mission_gate'
START = REPO / 'src' / 'robot_bringup' / 'launch'
QUELLEN = {
    TOR: REPO / 'src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py',
    'mission_manager': REPO / 'src/mission_manager/mission_manager/mission_manager_node.py',
    'base_hardware': REPO / 'src/base_hardware/base_hardware/base_hardware_node.py',
    'global_scan_localizer':
        REPO / 'src/robot_navigation/robot_navigation/global_scan_localizer.py',
    'localization_look_around':
        REPO / 'src/robot_navigation/robot_navigation/localization_look_around.py',
}


def startschalter(sensorheilung=False, weiterfahren=False, antrieb=False,
                  sonst=rp.NICHT_DEKLARIERT):
    """Antworten auf startschalter_paare wie ein Start mit diesen Schaltern (ohne: ``sonst``)."""
    werte = {}
    for an, schalter in ((sensorheilung, rp.SENSORHEILUNG_SCHALTER
                          + ((rp.SENSORHEILUNG_ANTRIEB,) if antrieb else ())),
                         (weiterfahren, rp.WEITERFAHREN_SCHALTER)):
        werte.update({(k, n): (soll if an else sonst) for k, n, soll in schalter})
    if sensorheilung and antrieb:
        werte.update({(k, n): soll for k, n, soll in rp.SENSORHEILUNG_WERTE})
    if weiterfahren:
        werte.update({(k, n): soll for k, n, soll in rp.WEITERFAHREN_WERTE})
    return werte


def heilung(**mehr):
    """Block selbstheilung im Status der HWT-Prüfung (Hwt601FusionHealth.snapshot)."""
    block = {'aktiv': True, 'halte_im_fenster': 0, 'fenster_s': 60.0, 'pruefzeit_s': 0.5,
             'heilungen': 0, 'halt_seit_s': None, 'letzter_halt_s': None,
             'laengster_halt_s': None, 'radluecke_s': 0.06, 'neuer_auftrag_noetig': False}
    block.update(mehr)
    return block


def beobachtung(stufe='suchen', antrieb=False, sensorheilung=False, weiterfahren=False):
    """Ein laufender Start mit diesen Schaltern, alles wie verlangt."""
    b = (basis.heck_beobachtung(antrieb, stufe=stufe) if stufe == 'selbst'
         else basis.wiederfinden_beobachtung(stufe, antrieb))
    b['startschalter'] = startschalter(sensorheilung, weiterfahren, antrieb)
    if sensorheilung:
        b['hwt'] = dict(b['hwt'], selbstheilung=heilung(), umsehen_gesperrt=False,
                        recovery_attempt_limit_per_source=None, recovery_budget_s=None)
    if weiterfahren:
        sender, empfaenger = b['endpunkte']['/cmd_vel']
        b['endpunkte']['/cmd_vel'] = (sender, sorted([*empfaenger, 'mission_manager']))
        b['mission'] = dict(b['mission'], weiterfahrt=None)
        # nur mit dem Zusatz bewegung_scharf startbar (weiterfahren_gruende)
        if stufe in rp.BEWEGUNG_SCHARF_STUFEN:
            b['wiederfinden_schalter'][basis.SCHALTER_SCHARF] = True
            b['lok_status']['unbidden_motion']['affects_release'] = True
    return b


def bewerte(b, stufe='suchen', antrieb=None, sensorheilung=False, weiterfahren=False, heck=None,
            scharf=None):
    heck = stufe == 'selbst' if heck is None else heck
    scharf = weiterfahren if scharf is None else scharf
    return rp.bewerte_zustand(b, antrieb, stufe, scharf, heck, False, False, False,
                              sensorheilung, weiterfahren)


class Zustand(unittest.TestCase):

    def grund(self, b, *argumente, **mehr):
        bereit, zeilen = bewerte(b, *argumente, **mehr)
        basis.ohne_koordinaten(self, '\n'.join(zeilen))
        self.assertFalse(bereit, zeilen[-1])
        return zeilen[-1]

    def bereit(self, b, *argumente, **mehr):
        bereit, zeilen = bewerte(b, *argumente, **mehr)
        basis.ohne_koordinaten(self, '\n'.join(zeilen))
        self.assertTrue(bereit, zeilen[-1])
        return zeilen


class KonstantenTest(unittest.TestCase):

    def test_schalter_und_werte_wie_die_startdateien(self):
        tor, mission_heilung, mission_weiter, stufen, verlangt = basis.kern_konstanten(
            'SENSORHEILUNG_TOR', 'SENSORHEILUNG_MISSION', 'WEITERFAHREN_MISSION',
            'WEITERFAHREN_STUFEN', 'WIEDERFINDEN_VERLANGT')
        self.assertEqual(rp.SENSORHEILUNG_SCHALTER,
                         tuple((TOR, n, w) for n, w in tor.items())
                         + tuple(('mission_manager', n, w) for n, w in mission_heilung.items()))
        gesetzt = {n: w for _k, n, w in rp.WEITERFAHREN_SCHALTER + rp.WEITERFAHREN_WERTE}
        self.assertEqual({n: w for n, w in gesetzt.items() if n in mission_weiter},
                         mission_weiter)
        # dazu die Sensorprüfung mit ihrer Vorgabe (die Startdatei setzt sie nicht)
        self.assertEqual(set(gesetzt) - set(mission_weiter), {'weiterfahren_sensorpruefung'})
        self.assertIn("self.declare_parameter('weiterfahren_sensorpruefung', True)",
                      QUELLEN['mission_manager'].read_text(encoding='utf-8'))
        self.assertIs(gesetzt['weiterfahren_sensorpruefung'], True)
        self.assertEqual(rp.WEITERFAHREN_STUFEN, stufen)
        self.assertEqual(verlangt, {'selbst': 'wiederfinden_heck_bestaetigt'})
        basisdatei = (START / 'raumfahrt_basis.launch.py').read_text(encoding='utf-8')
        knoten, name, wert = rp.SENSORHEILUNG_ANTRIEB
        self.assertEqual((knoten, wert), ('base_hardware', True))
        self.assertIn(f"'{name}': ParameterValue(", basisdatei)
        # Stillstand: derselbe Name beim Sender und beim EKF wie in der Startdatei
        thema, = {w for _k, _n, w in rp.SENSORHEILUNG_WERTE}
        self.assertIn(f"STILLSTAND_THEMA = '{thema}'", basisdatei)
        self.assertEqual([(k, n) for k, n, _w in rp.SENSORHEILUNG_WERTE],
                         [('base_hardware', 'stillstand_topic'), ('hwt601_mapping_ekf', 'odom1')])
        for text in ("'stillstand_topic': ParameterValue(", "'odom1': STILLSTAND_THEMA",
                     "name='hwt601_mapping_ekf'"):
            self.assertIn(text, basisdatei)

    def test_namen_mit_vorgabe_aus_in_den_knoten(self):
        for knoten, name, wert in (rp.SENSORHEILUNG_SCHALTER + (rp.SENSORHEILUNG_ANTRIEB,)
                                   + rp.WEITERFAHREN_SCHALTER):
            with self.subTest(name=name):
                self.assertIs(wert, True)
                self.assertRegex(QUELLEN[knoten].read_text(encoding='utf-8'),
                                 rf"declare_parameter\(\s*'{name}', False[,)]")
        for knoten, name, _wert, _ab in rp.WIEDERFINDEN_WERTE:
            self.assertRegex(QUELLEN[knoten].read_text(encoding='utf-8'),
                             rf"parameter\(\s*'{name}', ")

    def test_vergleiche_zeigen_auf_dateien_dieses_stands(self):
        for name, paket, muster, eigen in (rp.SENSORHEILUNG_VERGLEICHE
                                           + rp.WEITERFAHREN_VERGLEICHE):
            with self.subTest(name=name):
                self.assertTrue((REPO / eigen).is_file())
                self.assertEqual(Path(eigen).parts[1], paket)
                self.assertTrue(muster.endswith('/'.join(Path(eigen).parts[-2:])))
        namen = {name for name, *_ in rp.VERGLEICHE + rp.WIEDERFINDEN_VERGLEICHE}
        self.assertEqual(set(rp.WIEDERFINDEN_PFLICHT) - namen, set())
        for name in ('Vollscan-Abgleich', 'Mehrere Ansichten', 'Suchbeleg', 'Nachrücken'):
            self.assertEqual(rp.WIEDERFINDEN_PFLICHT[name], 'selbst')

    def test_paare_fragen_nur_knoten_die_da_sind(self):
        immer = [(k, n) for k, n, _w in rp.SENSORHEILUNG_SCHALTER]
        antrieb = [('base_hardware', 'encoder_selbstheilung')]
        weiter = [('mission_manager', 'weiterfahren')]
        werte = [('mission_manager', 'antriebsbefehl_topic'),
                 ('mission_manager', 'weiterfahren_sensorpruefung')]
        still = [('base_hardware', 'stillstand_topic'), ('hwt601_mapping_ekf', 'odom1')]
        for heilt in (False, True):
            self.assertEqual(rp.startschalter_paare(False, False, heilt), immer + weiter)
            self.assertEqual(rp.startschalter_paare(True, False, heilt), immer + weiter + werte)
        self.assertEqual(rp.startschalter_paare(False, True, False), immer + antrieb + weiter)
        self.assertEqual(rp.startschalter_paare(True, True, True),
                         immer + antrieb + still + weiter + werte)
        quelle = (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        self.assertIn('start_paare = startschalter_paare(weiterfahren, ANTRIEB_KNOTEN in '
                      'alle_knoten, sensorheilung)', ' '.join(quelle.split()))


class SelbstStufeTest(Zustand):

    def test_bereit(self):
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                zeilen = self.bereit(beobachtung('selbst', antrieb), 'selbst', antrieb)
                text = '\n'.join(zeilen)
                stufe = next(z for z in zeilen if z.startswith('Wiederfinden-Stufe: '))
                self.assertTrue(stufe.startswith('Wiederfinden-Stufe: selbst wie verlangt ('))
                for knoten, name, _ab in rp.WIEDERFINDEN_SCHALTER:
                    self.assertIn(f'{knoten} {name} true', stufe)
                self.assertIn('global_scan_localizer maximum_attempts_per_reset 3', stufe)
                self.assertIn('localization_look_around drive_status_topic '
                              '/fusion/hwt601/status_json', stufe)
                self.assertIn('sucht Amadeus seinen Standort mit kurzen Bewegungen', stufe)
                self.assertIn('Wächter (Stufe selbst): Phase localized', text)
                self.assertIn('Lageprüfung (Stufe selbst, Freigabebedingung des Wächters): ', text)
                self.assertIn('Umsehen (Stufe selbst): kein Fenster, Schritte 0 von 3 (neue erst '
                              'nach 30 s mit bestätigtem Standort)', text)
                self.assertIn('fährt höchstens 0,30 m vor: 1 m Abstand halten', text)
                self.assertIn('nur Drehen auf der Stelle oder ein kurzes Stück vorwärts im '
                              'Umsehen-Fenster', text)
                self.assertNotIn('Stufe umsehen', text)

    def test_gemerkter_notaus_gilt_bis_zum_naechsten_raumauftrag(self):
        """Mit selbst hebt ein bestätigter Standort die Sperre nicht auf (KONZEPT 10.42)."""
        b = beobachtung('selbst', True)
        b['lok_status']['look_around']['node']['estop_latched'] = True
        text = '\n'.join(self.bereit(b, 'selbst', True))
        self.assertIn('NOT-AUS gemerkt (kein Umsehen bis zum nächsten Raumauftrag)', text)
        self.assertNotIn('bis zur Freigabe', text)

    def test_jeder_schalter_und_wert_zaehlt(self):
        for knoten, name, ab in rp.WIEDERFINDEN_SCHALTER:
            for wert, text in ((False, 'false statt true'),
                               (rp.NICHT_DEKLARIERT, 'nicht deklariert statt true (Stand vor'),
                               (None, 'nicht lesbar statt true')):
                with self.subTest(knoten=knoten, name=name, wert=wert):
                    b = beobachtung('selbst')
                    b['wiederfinden_schalter'][(knoten, name)] = wert
                    self.assertIn(f'{knoten} {name} {text}', self.grund(b, 'selbst'))
        for knoten, name, soll, _ab in rp.WIEDERFINDEN_WERTE:
            falsch = 5 if soll == 3 else ''
            for wert, text in ((falsch, '5' if soll == 3 else 'leer'), (None, 'nicht lesbar'),
                               (rp.NICHT_DEKLARIERT, 'nicht deklariert'), (True, 'true')):
                with self.subTest(name=name, wert=wert):
                    b = beobachtung('selbst')
                    b['wiederfinden_schalter'][(knoten, name)] = wert
                    self.assertIn(f'{knoten} {name} {text} statt {soll}', self.grund(b, 'selbst'))
            b = beobachtung('selbst')
            del b['wiederfinden_schalter'][(knoten, name)]
            self.assertIn(f'{knoten} {name} nicht lesbar statt {soll}', self.grund(b, 'selbst'))
        # 3,0 ist nicht 3 (die Art zählt)
        b = beobachtung('selbst')
        b['wiederfinden_schalter'][('global_scan_localizer', 'maximum_attempts_per_reset')] = 3.0
        self.assertIn('maximum_attempts_per_reset 3.0 statt 3', self.grund(b, 'selbst'))

    def test_nur_mit_heck_bestaetigt(self):
        b = beobachtung('selbst')
        self.assertIn('--wiederfinden selbst nur mit --heck-bestaetigt',
                      self.grund(b, 'selbst', heck=False))
        self.assertNotIn(rp.SELBST_GRUND, '\n'.join(self.bereit(b, 'selbst')))
        # umsehen geht wie bisher auch ohne
        b = basis.umsehen_beobachtung()
        self.bereit(b, 'umsehen', heck=False)

    def test_umsehen_verlangt_aber_selbst_laeuft(self):
        b = beobachtung('selbst')
        grund = self.grund(b, 'umsehen', heck=True)
        self.assertIn('verlangt Wiederfinden-Stufe umsehen, es läuft Stufe selbst', grund)
        for knoten, name, ab in rp.WIEDERFINDEN_SCHALTER:
            if ab == 'selbst':
                self.assertIn(f'{knoten} {name} true statt nicht deklariert oder false', grund)
        # und umgekehrt
        grund = self.grund(basis.heck_beobachtung(), 'selbst')
        self.assertIn('verlangt Wiederfinden-Stufe selbst, es läuft Stufe umsehen', grund)
        self.assertIn('localization_look_around forward_step false statt true', grund)

    def test_schritt_im_fahrtor_ohne_die_stufe_ein_grund(self):
        """Den Schalter des Fahrtors fragt jede Stufe: true ohne selbst ist ein Grund, auch mit
        aus; den Umsehen-Knoten fragt sie erst, wo er läuft."""
        for stufe in ('aus', 'suchen'):
            b = basis.wiederfinden_beobachtung(stufe)
            self.assertNotIn((rp.UMSEHEN_KNOTEN, 'forward_step'), b['wiederfinden_schalter'])
            self.bereit(b, stufe)
            b['wiederfinden_schalter'][(TOR, 'allow_look_around_step')] = True
            self.assertIn('cmd_vel_mission_gate allow_look_around_step true statt nicht '
                          'deklariert oder false', self.grund(b, stufe))

    def test_stufe_aus_den_schaltern(self):
        for stufe in rp.WIEDERFINDEN_STUFEN:
            self.assertEqual(rp.laufende_wiederfinden_stufe(basis.schalter_fuer(stufe)), stufe)
        # ohne den Schalter des Umsehen-Knotens (nur ab umsehen gefragt)
        schalter = basis.schalter_fuer('selbst')
        del schalter[(rp.UMSEHEN_KNOTEN, 'forward_step')]
        self.assertEqual(rp.laufende_wiederfinden_stufe(schalter), 'selbst')
        schalter[('localization_guard', 'persistent_search')] = False
        self.assertIsNone(rp.laufende_wiederfinden_stufe(schalter))

    def zeile(self, phase, ablauf='Text des Ablaufs'):
        b = beobachtung('selbst')
        b['lok_bereit'] = False
        b['lok_status'] = dict(basis.waechter_status_suchen(phase, ablauf, 1),
                               look_around=basis.umsehen_block())
        zeilen = bewerte(b, 'selbst')[1]
        return next(z for z in zeilen if z.startswith('Wächter (Stufe selbst): '))

    def test_rat_je_phase_gibt_nie_auf(self):
        for phase, teile in (
                ('lost', ('sucht neu, sobald Amadeus steht (kein Neustart nötig)',)),
                ('searching', ('warten',)),
                ('pausing', ('Amadeus sucht selbst weiter (Stufe selbst)', 'Abstand halten')),
                ('looking_around', ('kurze Bewegung zur Standortsuche',
                                    'fährt höchstens 0,30 m vor', '1 m Abstand halten')),
                ('needs_help', ('sucht alle 30 s im Stand weiter (Stufe selbst)',
                                'schneller geht es so: Amadeus'))):
            with self.subTest(phase=phase):
                zeile = self.zeile(phase)
                for teil in teile:
                    self.assertIn(teil, zeile)
                if phase != 'needs_help':          # dort als letzter Schritt nach dem Schieben
                    self.assertNotIn('neu starten', zeile)
                self.assertIn('Text des Ablaufs', zeile)
        # jede Phase, in der die Stufe suchen einen Rat gibt, hat hier einen eigenen
        self.assertEqual(set(rp.WAECHTER_SELBST_RAT), set(rp.WAECHTER_SUCHEN_RAT))

    def wiederfinden_text(self, phase, versuche):
        b = beobachtung('selbst')
        b['lok_bereit'] = False
        b['lok_status'] = dict(basis.waechter_status_suchen(phase, None, 1),
                               look_around=basis.umsehen_block())
        b['glaetter_protokoll']['starts'][0]['wiederfinden'] = {
            'ablehnungen': versuche, 'versuche': versuche, 'letztes': 'abgelehnt',
            'art': 'Stelle nicht eindeutig', 'beleg': 'Bestenabstand 1,07 < 1,15'}
        return self.grund(b, 'selbst')

    def test_drei_versuche_je_auftrag(self):
        text = self.wiederfinden_text('searching', 2)
        self.assertIn('2 von 3 Versuchen', text)
        self.assertNotIn('neu starten', text)
        text = self.wiederfinden_text('pausing', 3)
        self.assertIn('Abgleich nach 3 von 3 Versuchen aufgegeben', text)
        self.assertIn('Amadeus sucht selbst weiter (Stufe selbst)', text)
        self.assertNotIn('neu starten', text)
        self.assertIn('Amadeus sucht alle 30 s im Stand weiter',
                      self.wiederfinden_text('needs_help', 3))
        # Stufe suchen wie vorher: fünf Versuche
        b = basis.wiederfinden_beobachtung('suchen')
        b['lok_bereit'] = False
        b['lok_status'] = basis.waechter_status_suchen('searching', None, 1)
        b['glaetter_protokoll']['starts'][0]['wiederfinden'] = {
            'ablehnungen': 3, 'versuche': 3, 'letztes': 'abgelehnt',
            'art': 'Stelle nicht eindeutig', 'beleg': 'Bestenabstand 1,07 < 1,15'}
        self.assertIn('3 von 5 Versuchen', self.grund(b, 'suchen'))

    def test_umsehen_block_fehlt(self):
        b = beobachtung('selbst')
        del b['lok_status']['look_around']
        self.assertIn('der Wächter meldet keinen Block look_around der Stufe selbst',
                      self.grund(b, 'selbst'))
        b = beobachtung('selbst')
        b['lok_status']['look_around'] = basis.umsehen_block(frisch=False)
        self.assertIn('mit Stufe selbst öffnet der Wächter dann kein Fenster',
                      self.grund(b, 'selbst'))


class AblehnungTest(unittest.TestCase):
    """Gründe der gemeinsamen Suche hinter denen des einzelnen Scans."""

    KOPF = '[global_scan_localizer]: Globaler Vollscan-Treffer abgelehnt: '

    def test_ein_scan_entscheidet_ueber_die_art(self):
        self.assertEqual(
            rp.vollscan_ereignis(self.KOPF + 'Bestenabstand 1.071 < 1.150; '
                                 'Letzter bestaetigter Ort liegt 9.4 m zurueck; '
                                 '3 Ansichten: Gesamtscore 0.801 < 0.850'),
            ('abgelehnt', 'Stelle nicht eindeutig',
             'Bestenabstand 1,07 < 1,15; auch 3 Ansichten gemeinsam reichen nicht'))

    def test_dieselbe_grenze_nur_einmal(self):
        self.assertEqual(
            rp.vollscan_ereignis(self.KOPF + 'Gesamtscore 0.801 < 0.850; '
                                 'Gesamtscore 0.801 < 0.850'),
            ('abgelehnt', 'Laserbild passt nicht genug zur Karte', 'Gesamtscore 0,80 < 0,85'))

    def test_ohne_ansichten_wie_vorher(self):
        self.assertEqual(
            rp.vollscan_ereignis(self.KOPF + 'Gesamtscore 0.801 < 0.850; '
                                 'Bestenabstand 1.071 < 1.150'),
            ('abgelehnt', 'Laserbild passt nicht genug zur Karte',
             'Gesamtscore 0,80 < 0,85, Bestenabstand 1,07 < 1,15'))


class SensorheilungTest(Zustand):

    ZEILE = ('Selbstheilung der Sensoren: an wie verlangt (cmd_vel_mission_gate '
             'hwt_selbstheilung true, mission_manager status_sparsam true')

    def test_ohne_option_wie_vorher(self):
        """Nicht deklariert, false oder nicht gefragt: Zeilen genau wie vorher."""
        for antrieb in (False, True):
            vorher = rp.bewerte_zustand(basis.gute_beobachtung(antrieb), antrieb)
            for sonst in (rp.NICHT_DEKLARIERT, False):
                b = basis.gute_beobachtung(antrieb)
                b['startschalter'] = startschalter(antrieb=antrieb, sonst=sonst)
                self.assertEqual(rp.bewerte_zustand(b, antrieb), vorher)
            self.assertNotIn('Selbstheilung', '\n'.join(vorher[1]))
            self.assertNotIn('eiterfahren', '\n'.join(vorher[1]))

    def test_ohne_option_aber_an_ein_grund(self):
        for antrieb in (False, True):
            for knoten, name, _w in rp.SENSORHEILUNG_SCHALTER + (
                    (rp.SENSORHEILUNG_ANTRIEB,) if antrieb else ()):
                with self.subTest(name=name, antrieb=antrieb):
                    b = beobachtung(antrieb=antrieb)
                    b['startschalter'][(knoten, name)] = True
                    grund = self.grund(b, antrieb=antrieb)
                    self.assertIn('Selbstheilung der Sensoren läuft, verlangt ist '
                                  f'--sensorheilung nicht: {knoten} {name} true', grund)

    def test_ohne_option_nicht_lesbar_nur_ein_hinweis(self):
        b = beobachtung()
        b['startschalter'][(TOR, 'hwt_selbstheilung')] = None
        zeilen = self.bereit(b)
        self.assertIn('HINWEIS: Selbstheilung der Sensoren: cmd_vel_mission_gate '
                      'hwt_selbstheilung nicht lesbar – ohne --sensorheilung kein Grund', zeilen)

    def test_verlangt_und_da(self):
        for antrieb in (False, True):
            zeilen = self.bereit(beobachtung(antrieb=antrieb, sensorheilung=True),
                                 antrieb=antrieb, sensorheilung=True)
            zeile = next(z for z in zeilen if z.startswith(self.ZEILE))
            for teil in ('base_hardware encoder_selbstheilung true',
                         'base_hardware stillstand_topic /fusion/hwt601/stillstand',
                         'hwt601_mapping_ekf odom1 /fusion/hwt601/stillstand'):
                self.assertEqual(teil in zeile, antrieb, teil)
            self.assertIn('geht die laufende Raumfahrt von selbst weiter', zeile)
            self.assertIn('Selbstheilung der Sensoren: seit dem Start 0-mal von selbst erholt; '
                          'in den letzten 60,0 s 0 Halt(e); letzter Halt –, längster –; Prüfzeit '
                          'nach dem nächsten Halt 0,5 s', zeilen)

    def test_verlangt_jede_abweichung_ein_grund(self):
        paare = rp.SENSORHEILUNG_SCHALTER + (rp.SENSORHEILUNG_ANTRIEB,)
        for knoten, name, _w in paare:
            for wert, text in ((False, 'false statt true'),
                               (rp.NICHT_DEKLARIERT, 'nicht deklariert statt true (Stand davor? '
                                                     'neu bauen)'),
                               (None, 'nicht lesbar statt true'), (1, '1 statt true')):
                with self.subTest(name=name, wert=wert):
                    b = beobachtung(antrieb=True, sensorheilung=True)
                    b['startschalter'][(knoten, name)] = wert
                    grund = self.grund(b, antrieb=True, sensorheilung=True)
                    self.assertIn('verlangt --sensorheilung, es läuft ohne: '
                                  f'{knoten} {name} {text}', grund)
            b = beobachtung(antrieb=True, sensorheilung=True)
            del b['startschalter'][(knoten, name)]
            self.assertIn(f'{knoten} {name} nicht lesbar (keine Antwort)',
                          self.grund(b, antrieb=True, sensorheilung=True))
        for knoten, name, soll in rp.SENSORHEILUNG_WERTE:
            for wert, text in (('', f'leer statt {soll}'),
                               (rp.NICHT_DEKLARIERT, f'nicht deklariert statt {soll} (Stand '
                                                     'davor? neu bauen)')):
                b = beobachtung(antrieb=True, sensorheilung=True)
                b['startschalter'][(knoten, name)] = wert
                self.assertIn('verlangt --sensorheilung, es läuft ohne: '
                              f'{knoten} {name} {text}',
                              self.grund(b, antrieb=True, sensorheilung=True))
        # ohne jede Antwort (kein Schlüssel in der Beobachtung)
        b = beobachtung(sensorheilung=True)
        del b['startschalter']
        self.assertIn('hwt_selbstheilung nicht lesbar', self.grund(b, sensorheilung=True))

    def test_meldung_des_fahrtors_fehlt(self):
        for block in (None, heilung(aktiv=False), 'an'):
            with self.subTest(block=block):
                b = beobachtung(sensorheilung=True)
                b['hwt']['selbstheilung'] = block
                self.assertIn('die HWT-Prüfung des Fahrtors meldet keine Selbstheilung',
                              self.grund(b, sensorheilung=True))

    def test_zaehler_und_hinweise(self):
        b = beobachtung(antrieb=True, sensorheilung=True)
        b['hwt'].update(selbstheilung=heilung(
            halte_im_fenster=2, heilungen=7, letzter_halt_s=0.42, laengster_halt_s=1.3,
            pruefzeit_s=2.0, neuer_auftrag_noetig=True), umsehen_gesperrt=True,
            hwt_recovery_attempts=0, wheel_recovery_attempts=7)
        zeilen = self.bereit(b, antrieb=True, sensorheilung=True)
        text = '\n'.join(zeilen)
        self.assertIn('seit dem Start 7-mal von selbst erholt; in den letzten 60,0 s 2 Halt(e); '
                      'letzter Halt 0,4 s, längster 1,3 s; Prüfzeit nach dem nächsten Halt 2,0 s',
                      text)
        self.assertIn('Hinweis: Die Motoren haben länger geschwiegen', text)
        self.assertIn('Es fährt nur ein neuer Raumauftrag', text)
        self.assertIn('Nach stummen Motoren (NOT-AUS am Gerät?) sucht Amadeus seinen Standort nur '
                      'im Stand, ohne kurze Bewegungen, bis ein neuer Raumauftrag läuft', text)
        for grund, anlass in (('notaus', 'Nach einem NOT-AUS sucht'),
                              ('abbruch', 'Nach „Fahrt abbrechen“ sucht')):
            b['hwt']['umsehen_gesperrt_grund'] = grund
            self.assertIn(f'Hinweis: {anlass} Amadeus seinen Standort nur im Stand',
                          '\n'.join(self.bereit(b, antrieb=True, sensorheilung=True)))
        # ohne sie keine Hinweise
        text = '\n'.join(self.bereit(beobachtung(sensorheilung=True), sensorheilung=True))
        self.assertNotIn('geschwiegen', text)
        self.assertNotIn('nur im Stand', text)

    def test_unbrauchbare_zahlen_brechen_nichts_ab(self):
        for wert in (None, 'zwei', True, float('nan'), -1.5, []):
            b = beobachtung(sensorheilung=True)
            b['hwt']['selbstheilung'] = heilung(**{n: wert for n in (
                'halte_im_fenster', 'fenster_s', 'pruefzeit_s', 'heilungen', 'letzter_halt_s',
                'laengster_halt_s')})
            zeilen = self.bereit(b, sensorheilung=True)
            self.assertTrue(any(z.startswith('Selbstheilung der Sensoren: seit dem Start')
                                for z in zeilen))

    def test_wartet_nach_einer_unterbrechung(self):
        for an, text in ((True, 'eine laufende Fahrt geht von selbst weiter'),
                         (False, 'läuft noch eine Fahrt: in der App abbrechen')):
            b = beobachtung(antrieb=True, sensorheilung=an)
            b['hwt'].update(hwt_motion_ready=False, reason=rp.HWT_FREIGABE_GRUND)
            self.assertIn(text, self.grund(b, antrieb=True, sensorheilung=an))


class WeiterfahrenTest(Zustand):

    def test_ohne_option_aber_an_ein_grund(self):
        b = beobachtung()
        b['startschalter'][('mission_manager', 'weiterfahren')] = True
        self.assertIn('Von selbst weiterfahren läuft, verlangt ist --weiterfahren nicht: '
                      'mission_manager weiterfahren true', self.grund(b))
        # der Missionsdienst auf /cmd_vel ist ohne die Option ein Grund wie vorher
        b = beobachtung(antrieb=True)
        b['endpunkte']['/cmd_vel'] = (['collision_monitor'], ['base_hardware', 'mission_manager'])
        self.assertIn('/cmd_vel sollte genau base_hardware empfangen, empfangen: base_hardware, '
                      'mission_manager', self.grund(b, antrieb=True))

    def test_verlangt_und_da(self):
        for stufe in rp.WEITERFAHREN_STUFEN:
            for antrieb in (False, True):
                if antrieb and stufe in rp.WIEDERFINDEN_NUR_OHNE_ANTRIEB:
                    continue
                if stufe == 'umsehen':
                    continue                  # braucht die Beobachtung mit Umsehen-Knoten
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    b = beobachtung(stufe, antrieb, True, True)
                    for erwartet in (antrieb, None):
                        zeilen = self.bereit(b, stufe, erwartet, True, True)
                    text = '\n'.join(zeilen)
                    self.assertIn('Von selbst weiterfahren: an wie verlangt (mission_manager '
                                  'weiterfahren true, mission_manager antriebsbefehl_topic '
                                  '/cmd_vel, mission_manager weiterfahren_sensorpruefung true',
                                  text)
                    self.assertIn('Weiterfahren: keine Raumfahrt läuft', zeilen)
                    self.assertIn('(mission_manager liest /cmd_vel nur mit)', text)

    def test_bedingungen(self):
        b = beobachtung('suchen', False, True, True)
        self.assertIn('--weiterfahren nur zusammen mit --sensorheilung',
                      self.grund(b, 'suchen', sensorheilung=False, weiterfahren=True))
        b = beobachtung('beobachten', False, True, True)
        self.assertIn('--weiterfahren nur mit --wiederfinden pruefen, suchen, umsehen oder selbst',
                      self.grund(b, 'beobachten', sensorheilung=True, weiterfahren=True))
        b = beobachtung('suchen', False, True, True)
        b['wiederfinden_schalter'][basis.SCHALTER_SCHARF] = False
        b['lok_status']['unbidden_motion']['affects_release'] = False
        self.assertIn('--weiterfahren nur zusammen mit --bewegung-scharf',
                      self.grund(b, 'suchen', sensorheilung=True, weiterfahren=True,
                                 scharf=False))
        self.assertEqual(rp.weiterfahren_gruende('aus', False, False),
                         [rp.WEITERFAHREN_GRUND_SENSORHEILUNG, rp.WEITERFAHREN_GRUND_STUFE,
                          rp.WEITERFAHREN_GRUND_SCHARF])
        self.assertEqual(rp.weiterfahren_gruende('suchen', True, True), [])

    def test_werte_abweichend(self):
        for name, wert, text in (
                ('weiterfahren', False, 'weiterfahren false statt true'),
                ('weiterfahren', rp.NICHT_DEKLARIERT, 'weiterfahren nicht deklariert statt true '
                                                      '(Stand davor? neu bauen)'),
                ('antriebsbefehl_topic', '', 'antriebsbefehl_topic leer statt /cmd_vel'),
                ('antriebsbefehl_topic', '/cmd_vel_nav',
                 'antriebsbefehl_topic /cmd_vel_nav statt /cmd_vel'),
                ('weiterfahren_sensorpruefung', False,
                 'weiterfahren_sensorpruefung false statt true')):
            with self.subTest(name=name, wert=wert):
                b = beobachtung('suchen', False, True, True)
                b['startschalter'][('mission_manager', name)] = wert
                grund = self.grund(b, 'suchen', sensorheilung=True, weiterfahren=True)
                self.assertIn('verlangt --weiterfahren, es läuft ohne: mission_manager ' + text,
                              grund)

    def test_empfaenger_des_fahrbefehls(self):
        soll = {True: ['base_hardware', 'mission_manager'], False: ['mission_manager']}
        for antrieb in (False, True):
            for empfaenger in (soll[antrieb][:-1], soll[antrieb] + ['fremder'],
                               soll[not antrieb]):
                with self.subTest(antrieb=antrieb, empfaenger=empfaenger):
                    b = beobachtung('suchen', antrieb, True, True)
                    b['endpunkte']['/cmd_vel'] = (['collision_monitor'], sorted(empfaenger))
                    grund = self.grund(b, 'suchen', antrieb, True, True)
                    self.assertIn('/cmd_vel sollte ' + ('genau base_hardware' if antrieb
                                                        else 'niemand')
                                  + ' und mission_manager (liest nur mit, Weiterfahren) '
                                  'empfangen', grund)
        b = beobachtung('suchen', True, True, True)
        b['endpunkte']['/cmd_vel'] = (['collision_monitor'], ['fremder', 'mission_manager'])
        self.assertIn('/cmd_vel', self.grund(b, 'suchen', None, True, True))

    def test_missionsstatus(self):
        b = beobachtung('suchen', False, True, True)
        del b['mission']['weiterfahrt']
        self.assertIn('der Missionsstatus kennt keine weiterfahrt (Stand davor? neu bauen)',
                      self.grund(b, 'suchen', None, True, True))
        b = beobachtung('suchen', False, True, True)
        b['mission'].update(state='running', phase='wartet', weiterfahrt={
            'wartet': True, 'grund': 'Radsensoren', 'wartet_seit_s': 3.4, 'versuche': 2,
            'ohne_fortschritt_s': 12.6, 'hoechstens_s': 180.0, 'standort_verluste': 1})
        text = '\n'.join(self.bereit(b, 'suchen', None, True, True))
        self.assertIn('Hinweis: Gerade läuft eine Mission.', text)
        self.assertIn('Weiterfahren: Amadeus wartet seit 3 s (Radsensoren); Versuch 2, ohne '
                      'Fortschritt 13 von höchstens 180 s, Standort in dieser Fahrt 1-mal '
                      'verloren', text)
        b['mission']['weiterfahrt'].update(wartet=False)
        self.assertIn('Weiterfahren: die Raumfahrt läuft; Versuch 2',
                      '\n'.join(self.bereit(b, 'suchen', None, True, True)))
        b['mission']['weiterfahrt'] = {'wartet': True, 'versuche': 'zwei'}
        self.assertIn('Weiterfahren: Amadeus wartet seit ? s (?); Versuch ?',
                      '\n'.join(self.bereit(b, 'suchen', None, True, True)))
        # ohne die Option bleibt der Schlüssel unerwähnt
        b = beobachtung()
        b['mission']['weiterfahrt'] = None
        self.assertNotIn('eiterfahren', '\n'.join(self.bereit(b)))


class VorStartTest(unittest.TestCase):

    befund = ep_test.VorStartTest.befund

    def test_zeilen_nur_mit_option(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(), False)
        self.assertTrue(frei, zeilen[-1])
        for wort in ('Selbstheilung', 'eiterfahren', 'Stufe selbst', 'Ladekabel'):
            self.assertNotIn(wort, '\n'.join(zeilen))
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(sensorheilung=True, weiterfahren=True, bewegung_scharf=True), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertTrue(any(z.startswith('Selbstheilung der Sensoren: verlangt (') for z in zeilen))
        self.assertTrue(any(z.startswith('Von selbst weiterfahren: verlangt (') for z in zeilen))

    def test_weiterfahren_verlangt_sensorheilung_und_stufe(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(weiterfahren=True), False)
        self.assertFalse(frei)
        self.assertIn('--weiterfahren nur zusammen mit --sensorheilung', zeilen[-1])
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(weiterfahren=True, sensorheilung=True, wiederfinden='aus'), False)
        self.assertFalse(frei)
        self.assertIn('--weiterfahren nur mit --wiederfinden pruefen', zeilen[-1])
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(weiterfahren=True, sensorheilung=True), False)
        self.assertFalse(frei)
        self.assertIn('--weiterfahren nur zusammen mit --bewegung-scharf', zeilen[-1])

    def test_selbst_nur_mit_heck_und_mit_antrieb_hinweis(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(wiederfinden='selbst'), False)
        self.assertFalse(frei)
        self.assertIn('--wiederfinden selbst nur mit --heck-bestaetigt', zeilen[-1])
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(wiederfinden='selbst', heck_bestaetigt=True), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertNotIn('Ladekabel', '\n'.join(zeilen))
        frei, zeilen = rp.bewerte_vor_start(
            self.befund(wiederfinden='selbst', heck_bestaetigt=True), True)
        text = '\n'.join(zeilen)
        self.assertIn('HINWEIS: Mit Antrieb bewegt sich Amadeus dann GLEICH NACH DEM START von '
                      'selbst', text)
        for teil in ('Ladekabel abziehen', 'niemanden dicht um ihn', '1 m Abstand halten'):
            self.assertIn(teil, text)

    def umgebung(self, praefix, tabellen):
        for _name, _paket, muster, eigen in tabellen:
            ziel = (praefix / 'lib' / 'python3.12' / 'site-packages' / muster[2:]
                    if muster.startswith('*/') else praefix / muster)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_bytes((REPO / eigen).read_bytes())
        return lambda paket: str(praefix)

    def anders(self, praefix, *teile):
        datei = praefix.joinpath('lib', 'python3.12', 'site-packages', *teile)
        datei.write_bytes(b'# anders\n')

    def test_geladene_umgebung_pflicht_mit_option(self):
        faelle = (
            ({'sensorheilung': True}, ('base_hardware', 'base_hardware_node.py'),
             'Antriebsknoten', 'robot_bringup base_hardware)'),
            ({'sensorheilung': True}, ('robot_state_estimation', 'hwt601_fusion_health.py'),
             'Sensorprüfung', 'robot_bringup robot_state_estimation)'),
            ({'weiterfahren': True}, ('mission_manager', 'weiterfahrt.py'),
             'Weiterfahren-Regeln', 'robot_bringup)'))
        for optionen, datei, name, bau in faelle:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                praefix = Path(tmp)
                finder = self.umgebung(praefix, rp.VERGLEICHE + rp.SENSORHEILUNG_VERGLEICHE
                                       + rp.WEITERFAHREN_VERGLEICHE)
                self.assertEqual(rp.installierte_vergleiche(finder, 'suchen', **optionen)[1], [])
                self.anders(praefix, *datei)
                zeilen, gruende = rp.installierte_vergleiche(finder, 'suchen')
                self.assertEqual(gruende, [])
                self.assertNotIn(name, '\n'.join(zeilen))
                zeilen, gruende = rp.installierte_vergleiche(finder, 'suchen', **optionen)
                self.assertEqual(len(gruende), 1)
                self.assertIn(f'{name} ist anders gebaut', gruende[0])
                self.assertIn('--packages-select robot_navigation mission_manager ' + bau,
                              gruende[0])

    def test_dateien_der_stufe_selbst(self):
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp)
            tabelle = tuple(zeile[:4] for zeile in rp.WIEDERFINDEN_VERGLEICHE)
            finder = self.umgebung(praefix, rp.VERGLEICHE + tabelle)
            self.assertEqual(rp.installierte_vergleiche(finder, 'selbst')[1], [])
            self.anders(praefix, 'robot_navigation', 'multi_view_match.py')
            zeilen, gruende = rp.installierte_vergleiche(finder, 'umsehen')
            self.assertEqual(gruende, [])
            self.assertNotIn('Mehrere Ansichten', '\n'.join(zeilen))
            _zeilen, gruende = rp.installierte_vergleiche(finder, 'selbst')
            self.assertEqual(len(gruende), 1)
            self.assertIn('Mehrere Ansichten ist anders gebaut', gruende[0])


class AufrufTest(unittest.TestCase):

    def fehler(self, *argumente):
        with mock.patch('sys.stderr') as strom, self.assertRaises(SystemExit) as ende:
            rp.main(list(argumente))
        self.assertEqual(ende.exception.code, 2)
        return ''.join(str(a[0][0]) for a in strom.write.call_args_list)

    def test_bedingungen(self):
        for art in ('--vor-start', '--zustand'):
            with self.subTest(art=art):
                self.assertIn('--wiederfinden selbst nur mit --heck-bestaetigt',
                              self.fehler(art, '--wiederfinden', 'selbst'))
                self.assertIn('--weiterfahren nur zusammen mit --sensorheilung',
                              self.fehler(art, '--wiederfinden', 'suchen', '--weiterfahren'))
                self.assertIn('--weiterfahren nur mit --wiederfinden',
                              self.fehler(art, '--sensorheilung', '--weiterfahren'))

    def test_optionen_kommen_an(self):
        optionen = ['--wiederfinden', 'selbst', '--heck-bestaetigt', '--bewegung-scharf',
                    '--sensorheilung', '--weiterfahren']
        with mock.patch.object(rp, 'vor_start', return_value=(rp.FREI, ['frei'])) as vor, \
                mock.patch('builtins.print'):
            self.assertEqual(rp.main(['--vor-start', *optionen]), rp.FREI)
            self.assertIs(vor.call_args.kwargs['sensorheilung'], True)
            self.assertIs(vor.call_args.kwargs['weiterfahren'], True)
            self.assertEqual(vor.call_args.kwargs['wiederfinden'], 'selbst')
            rp.main(['--vor-start'])
            self.assertIs(vor.call_args.kwargs['sensorheilung'], False)
            self.assertIs(vor.call_args.kwargs['weiterfahren'], False)
        b = beobachtung('selbst', False, True, True)
        with mock.patch.object(rp, 'beobachte', return_value=b) as sammeln, \
                mock.patch.object(rp, 'glaetter_protokoll', return_value=basis.SAUBERE_AUSGABE), \
                mock.patch('builtins.print') as ausgabe:
            rp.main(['--zustand', '--ohne-antrieb', *optionen])
            self.assertIs(sammeln.call_args.kwargs['weiterfahren'], True)
            self.assertIs(sammeln.call_args.kwargs['sensorheilung'], True)
            text = '\n'.join(str(a[0][0]) for a in ausgabe.call_args_list if a[0])
        self.assertIn('Selbstheilung der Sensoren: an wie verlangt', text)
        self.assertIn('Von selbst weiterfahren: an wie verlangt', text)
        self.assertIn('Wiederfinden-Stufe: selbst wie verlangt', text)

    def test_vor_start_reicht_die_optionen_weiter(self):
        with mock.patch.object(rp, 'installierte_vergleiche',
                               return_value=([], [])) as vergleiche, \
                mock.patch.object(rp, 'bewerte_vor_start', return_value=(True, ['frei'])) as werten:
            try:
                rp.vor_start(False, sensorheilung=True, weiterfahren=True, wiederfinden='suchen')
            except Exception:                # noqa: BLE001 - Geräte und Netz gibt es hier nicht
                pass
            self.assertEqual(vergleiche.call_args.args[-2:], (True, True))
            if werten.called:
                self.assertIs(werten.call_args.args[0]['sensorheilung'], True)
                self.assertIs(werten.call_args.args[0]['weiterfahren'], True)

    def test_kopf_und_hilfe(self):
        for wort in ('``--sensorheilung``', '``--weiterfahren``', 'GLEICH NACH DEM START'):
            self.assertIn(wort, rp.__doc__)


class NichtsVeraendertTest(unittest.TestCase):

    def test_beobachtung_bleibt_unveraendert(self):
        b = beobachtung('selbst', True, True, True)
        kopie = copy.deepcopy(b)
        bewerte(b, 'selbst', True, True, True)
        self.assertEqual(b, kopie)


if __name__ == '__main__':
    unittest.main()

"""Paket Freikommen, Commit F4: ehrliche Meldungen zum kurzen Zuruecksetzen.

Entwurf Freikommen 3.6. Mit report_freikommen:=true (nur zusammen mit
report_localization_state) liest der mission_manager den Stand des Knotens
freikommen und aendert nur den Text im Feld message: waehrend der Fahrt
("setzt kurz zurueck", "Zurueckgesetzt", "antwortet nicht"), am Ende einer
gescheiterten Fahrt nach dem Kennwort des Knotens. Warten und Zuruecksetzen
zaehlt Nav2 gemeinsam; "Weg versperrt (N. Mal)" zaehlt nur das Warten.
Zustand, Phase und Abbruch bleiben unberuehrt; kein neuer Abbruchweg.
Vorrang: NOT-AUS, dann Lage, dann Freikommen. Mit Vorgabe false bleibt
alles wie heute.

Gleiche Attrappen ohne ROS-Graph wie test_notaus_beendet_raumfahrt.py.
Alle Daten sind erfunden.
"""

import ast
import importlib.util
import json
from pathlib import Path
import time
import unittest
from unittest import mock


_HIER = Path(__file__).resolve().parent
_SRC = _HIER.parents[1]
_GATE_QUELLE = _SRC / 'robot_navigation' / 'robot_navigation' / 'cmd_vel_mission_gate.py'
_SPUR_QUELLE = _SRC / 'robot_navigation' / 'robot_navigation' / 'freikommen_spur.py'
_MODUL_QUELLE = _HIER.parent / 'mission_manager' / 'freikommen_meldung.py'
_KNOTEN_QUELLE = _HIER.parent / 'mission_manager' / 'mission_manager_node.py'


def _laden(name, pfad):
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


attrappen = _laden('notaus_attrappen_freikommen',
                   _HIER / 'test_notaus_beendet_raumfahrt.py')
standort = _laden('standort_freikommen', _HIER / 'test_standort_meldungen.py')
referenz = _laden('referenz_freikommen', _HIER / 'test_referenz_stand_missionsdienst.py')

from mission_manager import freikommen_meldung as F  # noqa: E402

THEMA = '/freikommen/status_json'
SCHALTER = {'report_localization_state': True, 'report_freikommen': True}
NAV2_FEHLER = 'Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).'
NICHT_VERFUEGBAR = 'Zurücksetzen nicht verfügbar (der Knoten meldet sich nicht). '


def stand(zustand='bereit', anfrage=0, kennwort='', *, start='s1', fahrt=1,
          untergrund='', n_fahrt=0, n_stelle=0, strecke=0.0, tor_grund=''):
    return {
        'schema': 'freikommen.v1', 'start': start, 'fahrt': fahrt,
        'anfrage': anfrage, 'zustand': zustand, 'kennwort': kennwort,
        'untergrund': untergrund, 'rueckfahrten_fahrt': n_fahrt,
        'rueckfahrten_stelle': n_stelle, 'strecke_m': strecke,
        'tor_grund': tor_grund}


def lesen(**kwargs):
    return F.status_lesen(json.dumps(stand(**kwargs)))


# ---------------------------------------------------------------------------
# Ohne ROS: Stand, Zuordnung, Texte
# ---------------------------------------------------------------------------
class StandUndTexteTests(unittest.TestCase):
    def test_stand_lesen(self):
        gelesen = lesen(zustand='faehrt_zurueck', anfrage=2, n_fahrt=1,
                        n_stelle=1, strecke=0.1)
        self.assertEqual(set(gelesen), set(F.STAND_FELDER))
        self.assertEqual(gelesen['zustand'], 'faehrt_zurueck')
        self.assertEqual(gelesen['strecke_m'], 0.1)

    def test_stand_fail_closed(self):
        def kaputt(**aenderung):
            daten = stand(anfrage=1, zustand='fertig', kennwort='keine_spur')
            daten.update(aenderung)
            return F.status_lesen(json.dumps(daten))
        self.assertIsNotNone(kaputt())
        for aenderung in (
                {'schema': 'freikommen.v2'}, {'start': ''}, {'start': 7},
                {'fahrt': -1}, {'anfrage': True}, {'anfrage': 1.5},
                {'zustand': 'laeuft'}, {'kennwort': 'erfunden'},
                {'untergrund': 'irgendwo'}, {'rueckfahrten_fahrt': 5},
                {'rueckfahrten_stelle': 3}, {'strecke_m': float('nan')},
                {'strecke_m': -0.1}, {'strecke_m': '0.1'}, {'tor_grund': 3},
                {'start': 'x' * 65}):
            self.assertIsNone(kaputt(**aenderung), aenderung)
        for text in ('', 'kein json', '[1]', '{}', None, 'x' * 20000):
            self.assertIsNone(F.status_lesen(text))

    def test_zuordnung_bindet_an_die_fahrt(self):
        z = F.Zuordnung()
        alt = lesen(zustand='fertig', anfrage=3, kennwort='letzte_rueckfahrt')
        self.assertFalse(z.gehoert(alt))           # keine Fahrt
        z.fahrt_beginnt(alt)
        self.assertFalse(z.gehoert(alt))           # Endstand der vorigen Fahrt
        self.assertTrue(z.gehoert(lesen(zustand='prueft', anfrage=4)))
        self.assertTrue(z.gehoert(lesen(anfrage=0, start='s2')))   # Neustart
        self.assertTrue(z.notieren(lesen(zustand='prueft', anfrage=4)))
        self.assertTrue(z.notieren(lesen(zustand='fertig', anfrage=4,
                                         kennwort='zurueckgesetzt')))
        self.assertTrue(z.notieren(lesen(zustand='prueft', anfrage=5)))
        self.assertEqual(z.anfragen, 2)
        # neue Fahrt: alles neu
        z.fahrt_beginnt(lesen(zustand='fertig', anfrage=5, kennwort='versuche'))
        self.assertEqual(z.anfragen, 0)

    def test_zuordnung_ohne_grundstand(self):
        z = F.Zuordnung()
        z.fahrt_beginnt(None)
        ende = lesen(zustand='fertig', anfrage=3, kennwort='keine_spur')
        self.assertFalse(z.gehoert(ende))           # nie laufend gesehen
        self.assertTrue(z.notieren(lesen(zustand='prueft', anfrage=4)))
        self.assertTrue(z.gehoert(lesen(zustand='fertig', anfrage=4,
                                        kennwort='keine_spur')))
        self.assertFalse(z.gehoert(ende))

    def test_warten_gezaehlt(self):
        self.assertEqual(F.warten_gezaehlt(3, 1), 2)
        self.assertEqual(F.warten_gezaehlt(1, 2), 0)
        self.assertEqual(F.warten_gezaehlt(0, 0), 0)

    def test_laufende_texte(self):
        self.assertIsNone(F.laufend(None, 0.1))
        self.assertIsNone(F.laufend(lesen(zustand='prueft', anfrage=1), 0.1))
        self.assertEqual(
            F.laufend(lesen(zustand='faehrt_zurueck', anfrage=1, n_fahrt=2), 0.1),
            'Engstelle: Amadeus setzt kurz zurück (2. Mal).')
        self.assertEqual(
            F.laufend(lesen(zustand='haelt_an', anfrage=1, n_fahrt=0), 0.1),
            'Engstelle: Amadeus setzt kurz zurück (1. Mal).')
        for zustand in F.LAUFENDE_ZUSTAENDE:
            self.assertEqual(F.laufend(lesen(zustand=zustand, anfrage=1), 2.1),
                             'Zurücksetzen antwortet nicht. Amadeus steht.')
            self.assertNotEqual(F.laufend(lesen(zustand=zustand, anfrage=1), 1.9),
                                'Zurücksetzen antwortet nicht. Amadeus steht.')
        ok = lesen(zustand='fertig', anfrage=1, kennwort='zurueckgesetzt')
        self.assertEqual(F.laufend(ok, 0.1, 7.9),
                         'Zurückgesetzt. Amadeus plant neu und versucht es noch einmal.')
        self.assertIsNone(F.laufend(ok, 0.1, 8.1))
        self.assertIsNone(F.laufend(
            lesen(zustand='fertig', anfrage=1, kennwort='keine_spur'), 0.1, 1.0))

    def _end(self, kennwort, *, untergrund='', n=0, tor_grund='', warten=0,
             alter=0.1, gehoert=True, heute=NAV2_FEHLER):
        return F.endtext(
            lesen(zustand='fertig', anfrage=1, kennwort=kennwort,
                  untergrund=untergrund, n_fahrt=n, tor_grund=tor_grund),
            alter, warten, 6, heute, gehoert=gehoert)

    def test_endtext_je_zeile_der_tabelle(self):
        self.assertEqual(self._end('letzte_rueckfahrt', n=2), (
            'Engstelle nicht passiert: Amadeus hat 2-mal zurückgesetzt und steht '
            'jetzt frei davor. Durchgang prüfen oder ein anderes Fahrziel wählen.'))
        self.assertEqual(self._end('keine_spur', tor_grund='stetigkeit'), (
            'Festgefahren. Zurücksetzen geht hier nicht: Amadeus hat keinen eben '
            'selbst gefahrenen Weg hinter sich (Lageprüfung unterbrochen). Bitte '
            'frei stellen.'))
        self.assertEqual(self._end('spur_zu_kurz'), (
            'Festgefahren. Zurücksetzen geht hier nicht: Hinter Amadeus liegt kein '
            'gerader, eben gefahrener Rückweg (er hat vor dem Halt gedreht oder '
            'kam im Bogen). Bitte frei stellen.'))
        self.assertEqual(self._end('spur_zu_alt'), (
            'Festgefahren. Zurücksetzen nicht freigegeben: Amadeus stand zu lange; '
            'der Weg hinter ihm gilt nicht mehr als eben befahren. Bitte frei '
            'stellen.'))
        haltebereich = (
            'Festgefahren: Etwas steht direkt vor Amadeus. Zurücksetzen ist so '
            'nicht freigegeben. Hindernis wegräumen oder Amadeus frei stellen.')
        self.assertEqual(self._end('haltebereich_belegt'), haltebereich)
        self.assertEqual(self._end('haltebereich_belegt', untergrund='wuerde_belegt'),
                         haltebereich)
        self.assertEqual(self._end('kein_laserhindernis'), (
            'Kein Fortschritt, aber kein Hindernis in Laserhöhe zu sehen. '
            'Möglicherweise liegt etwas Niedriges im Weg. Nicht zurückgesetzt, '
            'bitte nachsehen.'))
        self.assertEqual(self._end('ohne_fortschritt'), (
            'Zurücksetzen abgebrochen: Amadeus kam rückwärts nicht voran. Steht '
            'etwas dahinter? Bitte nachsehen.'))
        self.assertEqual(self._end('versuche', n=4), (
            'Festgefahren: In dieser Fahrt ist das Zurücksetzen aufgebraucht '
            '(4-mal). Bitte frei stellen.'))
        for kennwort, grund in (('abweichung', 'Amadeus wich von der eigenen Spur ab'),
                                ('zeit', 'Zeit überschritten'),
                                ('kein_stillstand', 'Amadeus kam nicht zum Stehen')):
            self.assertEqual(self._end(kennwort),
                             f'Zurücksetzen abgebrochen ({grund}). Amadeus steht.')
        self.assertEqual(
            self._end('tor_gesperrt', tor_grund='haltebereich_belegt'),
            'Zurücksetzen abgebrochen (das Fahrtor sperrt: Haltebereich belegt). '
            'Amadeus steht.')
        self.assertIn('Sensordaten', self._end('eingang_alt'))

    def test_endtext_keine_engstelle(self):
        heute_warten = 'Weg versperrt: … nach 2-mal Warten …'
        self.assertEqual(self._end('keine_engstelle', untergrund='kein_weg',
                                   warten=2, heute=heute_warten), heute_warten)
        self.assertEqual(self._end('keine_engstelle', untergrund='kein_weg'), (
            'Kein Weg zum Raumziel gefunden. Hindernis wegräumen oder ein '
            'anderes Fahrziel wählen.'))
        self.assertEqual(
            self._end('keine_engstelle', untergrund='tor_gesperrt_vorher'),
            'Fahrbefehle wurden vom Fahrtor nicht durchgelassen (eine '
            'Schutzbedingung war nicht erfüllt). Nicht zurückgesetzt.')
        for untergrund in ('kein_halt', 'nichts_im_rand'):
            self.assertEqual(
                self._end('keine_engstelle', untergrund=untergrund),
                'Amadeus kam nicht voran, steht aber an keiner Engstelle, die der '
                'Laser zeigt. Nicht zurückgesetzt.')
        self.assertEqual(
            self._end('keine_engstelle', untergrund='keine_enge_tuer'),
            'Amadeus kam nicht voran. Zurücksetzen darf er nur an einer engen Tür, in '
            'der nichts Neues steht. Nicht zurückgesetzt.')
        # nach mindestens einer Rueckfahrt in dieser Fahrt
        self.assertEqual(
            self._end('keine_engstelle', untergrund='kein_weg', n=1),
            'Amadeus hat 1-mal zurückgesetzt und steht frei. Danach: Kein Weg '
            'zum Raumziel gefunden. Hindernis wegräumen oder ein anderes '
            'Fahrziel wählen.')
        self.assertEqual(
            self._end('zurueckgesetzt', n=2),
            'Amadeus hat 2-mal zurückgesetzt und steht frei. Danach: ' + NAV2_FEHLER)

    def test_endtext_ohne_stand(self):
        self.assertEqual(F.endtext(None, None, 0, 6, NAV2_FEHLER),
                         NICHT_VERFUEGBAR + NAV2_FEHLER)
        self.assertEqual(self._end('keine_spur', alter=2.1),
                         NICHT_VERFUEGBAR + NAV2_FEHLER)
        # frischer Stand, der nicht zu dieser Fahrt gehoert: der Knoten lebt,
        # wurde aber nicht gefragt
        self.assertEqual(self._end('keine_spur', gehoert=False), NAV2_FEHLER)
        # unlesbar (fremdes Schema): heutiger Text
        self.assertEqual(F.endtext(None, None, 0, 6, NAV2_FEHLER, unlesbar=True),
                         NAV2_FEHLER)
        # laeuft noch beim Ergebnis: heutiger Text (Nachmeldung folgt)
        self.assertEqual(F.endtext(lesen(zustand='haelt_an', anfrage=1), 0.1, 0,
                                   6, NAV2_FEHLER), NAV2_FEHLER)
        self.assertTrue(self._end('mission_beendet').startswith(
            'Zurücksetzen nicht verfügbar'))

    def test_jeder_grund_des_tors_hat_klartext(self):
        """Gruende des Fahrtors (FREIKOMMEN_SPERRGRUENDE) und der Spur, aus dem
        Quelltext gelesen (das installierte Paket kann aelter sein)."""
        baum = ast.parse(_GATE_QUELLE.read_text(encoding='utf-8'))
        gruende = None
        for knoten in baum.body:
            if (isinstance(knoten, ast.Assign) and any(
                    isinstance(z, ast.Name) and z.id == 'FREIKOMMEN_SPERRGRUENDE'
                    for z in knoten.targets)):
                gruende = [e.value for e in knoten.value.elts
                           if isinstance(e, ast.Constant)]
        self.assertTrue(gruende)
        spur = _SPUR_QUELLE.read_text(encoding='utf-8')
        for grund in gruende + ['rueckfahrt', 'zeit_rueckwaerts']:
            self.assertIn(grund, F.GRUND_TEXT, grund)
        self.assertIn("'zeit_rueckwaerts'", spur)
        self.assertEqual(F.grund_text('unbekannt_xy'), 'unbekannt_xy')
        self.assertEqual(F.grund_text(''), 'ohne Grund')

    def test_jeder_eigene_grund_des_knotens_hat_klartext(self):
        """Befund der Gegenpruefung vom 15.12.2026: Gruende, die der Knoten
        freikommen selbst als tor_grund setzt (Konstanten im Quelltext, etwa
        keine_antwort), haben Klartext."""
        quelle = _GATE_QUELLE.parent / 'freikommen.py'
        baum = ast.parse(quelle.read_text(encoding='utf-8'))
        def werte(knoten):
            # Konstante, auch als Teil von 'a or b' und 'a if c else b';
            # Feldnamen wie tor['sperrgrund'] sind keine Gruende
            if isinstance(knoten, ast.Constant) and isinstance(knoten.value, str):
                if knoten.value:
                    yield knoten.value
            elif isinstance(knoten, ast.BoolOp):
                for teil in knoten.values:
                    yield from werte(teil)
            elif isinstance(knoten, ast.IfExp):
                yield from werte(knoten.body)
                yield from werte(knoten.orelse)

        gruende = set()
        for k in ast.walk(baum):
            if isinstance(k, ast.keyword) and k.arg == 'tor_grund':
                gruende.update(werte(k.value))
        self.assertIn('keine_antwort', gruende)
        for grund in gruende:
            self.assertIn(grund, F.GRUND_TEXT, grund)
        self.assertEqual(F.grund_text('keine_antwort'),
                         'das Fahrtor antwortete nicht auf die Anfrage')

    def test_jeder_grund_des_gebogenen_freikommens_hat_klartext(self):
        """Commit G5: Gruende, die das Fahrtor nur mit dem Unterschalter
        allow_freikommen_gebogen kennt (FREIKOMMEN_GEBOGEN_GRUENDE, aus dem
        Quelltext; Namen aus freikommen_weg aufgeloest), haben Klartext."""
        baum = ast.parse(_GATE_QUELLE.read_text(encoding='utf-8'))
        weg = ast.parse((_GATE_QUELLE.parent / 'freikommen_weg.py').read_text(encoding='utf-8'))
        konstanten = {z.id: k.value.value for k in weg.body if isinstance(k, ast.Assign)
                      for z in k.targets if isinstance(z, ast.Name)
                      and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)}
        gruende = None
        for knoten in baum.body:
            if (isinstance(knoten, ast.Assign) and any(
                    isinstance(z, ast.Name) and z.id == 'FREIKOMMEN_GEBOGEN_GRUENDE'
                    for z in knoten.targets)):
                gruende = []
                for e in knoten.value.elts:
                    if isinstance(e, ast.Constant):
                        gruende.append(e.value)
                    elif isinstance(e, ast.Attribute):
                        gruende.append(konstanten[e.attr])
        self.assertTrue(gruende)
        for grund in gruende:
            self.assertIn(grund, F.GRUND_TEXT, grund)
        for kennwort, text in (('weg_zu_kurz', F.T_WEG_ZU_KURZ), ('weg_belegt', F.T_WEG_BELEGT)):
            self.assertIn(kennwort, F.KENNWOERTER)
            self.assertEqual(self._end(kennwort), text)
            self.assertIn('Bitte frei stellen.' if kennwort == 'weg_zu_kurz'
                          else 'Hindernis wegräumen', text)

    def test_laufgrenzen_des_tors_im_klartext(self):
        """Seit der Gegenprüfung beendet das Fahrtor eine Rückfahrt selbst nach
        seiner Frist (zeit) und ohne Fortschritt (ohne_fortschritt)."""
        self.assertEqual(F.grund_text('zeit'), 'Zeit überschritten')
        self.assertEqual(F.grund_text('ohne_fortschritt'), 'rückwärts kein Fortschritt')

    def test_anlauf_sicherung_im_klartext(self):
        """Anlauf-Sicherung des Fahrtors (KONZEPT 10.20 b): anlauf, gleichlauf,
        tempo, ecke und raeder_alt haben Klartext; der Knoten meldet sie als
        tor_gesperrt mit diesem Grund."""
        texte = {
            'anlauf': 'die Räder liefen nicht gleichmäßig an',
            'gleichlauf': 'ein Rad folgte nicht mehr',
            'tempo': 'Amadeus war schneller als 0,05 m/s',
            'ecke': 'eine Ecke wich von der eben befahrenen Spur ab',
            'raeder_alt': 'Raddrehung fehlt oder ist veraltet',
        }
        for grund, text in texte.items():
            self.assertEqual(F.grund_text(grund), text)
            self.assertEqual(
                self._end('tor_gesperrt', tor_grund=grund),
                f'Zurücksetzen abgebrochen (das Fahrtor sperrt: {text}). Amadeus steht.')
            self.assertIn(f"'{grund}': '{text}'",
                          _MODUL_QUELLE.read_text(encoding='utf-8'))

    def test_texte_woertlich_im_quelltext(self):
        quelle = _MODUL_QUELLE.read_text(encoding='utf-8')
        for text in ('Engstelle: Amadeus setzt kurz zurück',
                     'Zurücksetzen antwortet nicht. Amadeus steht.',
                     'Engstelle nicht passiert', 'Bitte frei stellen.',
                     'Zurücksetzen nicht verfügbar (der Knoten meldet sich nicht). '):
            self.assertIn(text, quelle)

    def test_kein_fahrbefehl_im_quelltext(self):
        for pfad in (_MODUL_QUELLE, _KNOTEN_QUELLE):
            quelle = pfad.read_text(encoding='utf-8')
            self.assertNotIn("'/cmd_vel", quelle)
        self.assertNotIn('import rclpy', _MODUL_QUELLE.read_text(encoding='utf-8'))


# ---------------------------------------------------------------------------
# Knoten (Attrappen ohne ROS-Graph)
# ---------------------------------------------------------------------------
@unittest.skipUnless(attrappen.ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class FreikommenMeldungKnotenTests(unittest.TestCase):
    setUp_vorlage = attrappen.NotausBeendetRaumfahrtTests.setUp
    accept = attrappen.NotausBeendetRaumfahrtTests.accept
    answer_cancel = attrappen.NotausBeendetRaumfahrtTests.answer_cancel
    finish_goal = attrappen.NotausBeendetRaumfahrtTests.finish_goal

    def setUp(self):
        self.setUp_vorlage()
        self.uhr = standort.Uhr()
        patcher = mock.patch.object(time, 'monotonic', self.uhr)
        patcher.start()
        self.addCleanup(patcher.stop)

    def manager(self, schalter=True, estop=False, **overrides):
        params = dict(attrappen.REAL_ROOM, cancel_go_to_room_on_estop=True)
        if schalter:
            params.update(SCHALTER)
        params.update(overrides)
        manager = attrappen.make_manager(**params)
        manager._on_semantic_map_status(
            self.String(data=attrappen.semantic_status_json()))
        manager._on_localization_ready(self.Bool(data=True))
        if estop is not None:
            manager._on_estop(self.Bool(data=estop))
        return manager

    def melde(self, manager, daten):
        text = daten if isinstance(daten, str) else json.dumps(daten)
        manager._on_freikommen_status(self.String(data=text))

    def feedback(self, manager, remaining=2.0, recoveries=0, basis=1):
        request = manager.navigation_client.sent[-1]
        msg = self.NavigateToPose.Feedback()
        msg.distance_remaining = remaining
        msg.number_of_recoveries = basis + recoveries
        request.feedback_callback(attrappen.SimpleNamespace(feedback=msg))

    def fahrt(self, manager, vorher=None):
        if manager.report_localization_state:
            manager._on_localization_report(
                self.String(data=json.dumps(standort.LOKALISIERT)))
        if vorher is not None:
            self.melde(manager, vorher)
        manager._on_localization_ready(self.Bool(data=True))
        manager._on_command(self.String(data=json.dumps(attrappen.GO_TO_ROOM)))
        self.assertEqual(manager.state, 'running')
        handle = self.accept(manager)
        self.feedback(manager, 2.5, 0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        return handle

    def letzter(self, manager):
        return attrappen.statuses(manager)[-1]

    def takt(self, manager, sekunden=0.2):
        self.uhr.jetzt += sekunden
        manager._on_localization_ready(self.Bool(data=True))
        manager._timer_tick()

    # ------------------------------------------------------------------
    # Schnittstelle
    # ------------------------------------------------------------------
    def test_aus_kein_abo_kein_thema_texte_wie_heute(self):
        for overrides in ({}, {'report_localization_state': True}):
            manager = self.manager(schalter=False, **overrides)
            self.assertIs(manager.report_freikommen, False)
            self.assertEqual(attrappen.subscriptions_on(manager, THEMA), [])
            self.assertNotIn('freikommen_status_topic', manager._test_parameters)
            self.assertFalse(hasattr(manager, '_freikommen_zuordnung'))
        # Weg versperrt sofort und Endtext wie test_weg_versperrt.py
        manager = self.manager(schalter=False)
        handle = self.fahrt(manager)
        self.feedback(manager, 2.0, 1)
        self.assertEqual(manager.message,
                         self.module.room_blocked_message(1))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message,
                         self.module.room_blocked_failure(1, 6))

    def test_schalter_verlangt_wiederfinden_und_echte_werte(self):
        with self.assertRaisesRegex(ValueError, 'report_localization_state'):
            attrappen.make_manager(**dict(attrappen.REAL_ROOM, report_freikommen=True))
        with self.assertRaisesRegex(ValueError, 'true oder false'):
            attrappen.make_manager(**dict(
                attrappen.REAL_ROOM, report_localization_state=True,
                report_freikommen='true'))
        with self.assertRaisesRegex(ValueError, 'freikommen_status_topic'):
            attrappen.make_manager(**dict(
                attrappen.REAL_ROOM, freikommen_status_topic=' ', **SCHALTER))

    def test_schalter_ein_empfaenger_ein_parameter_mehr(self):
        aus = referenz.schnittstelle(dict(
            referenz.FAELLE['raumfahrt'], report_localization_state=True))
        an = referenz.schnittstelle(dict(referenz.FAELLE['raumfahrt'], **SCHALTER))
        neue = {k: v for k, v in an['parameter'].items() if k not in aus['parameter']}
        self.assertEqual(neue, {
            'freikommen_status_topic': {
                'wert': THEMA, 'read_only': False, 'dynamic_typing': False},
            # Commit F5: Waechter fuer haengendes Zuruecksetzen, Vorgabe false
            'freikommen_abbruch': {
                'wert': False, 'read_only': False, 'dynamic_typing': False}})
        neu = [e for e in an['empfaenger'] if e not in aus['empfaenger']]
        self.assertEqual(neu, [{
            'thema': THEMA, 'typ': 'std_msgs/String',
            'qos': {'depth': 10, 'history': 'KEEP_LAST',
                    'reliability': 'RELIABLE', 'durability': 'TRANSIENT_LOCAL'}}])
        for key in ('sender', 'aktionen', 'dienste', 'kunden', 'timer_s',
                    'erster_status'):
            self.assertEqual(an[key], aus[key], key)

    # ------------------------------------------------------------------
    # Warten und Zuruecksetzen gemischt gezaehlt
    # ------------------------------------------------------------------
    def test_warten_wird_nach_0_3_s_gemeldet(self):
        manager = self.manager()
        self.fahrt(manager)
        self.feedback(manager, 2.0, 1)
        self.assertEqual(manager.message, 'Noch 2.00 m bis zum Raumziel.')
        self.uhr.jetzt += 0.31
        self.feedback(manager, 2.0, 1)
        self.assertEqual(manager.message, self.module.room_blocked_message(1))
        self.assertEqual(manager.phase, 'fahre_zum_raum')

    def test_warten_im_takt_ohne_rueckmeldung(self):
        manager = self.manager()
        self.fahrt(manager)
        self.feedback(manager, 2.0, 1)
        self.takt(manager, 0.31)
        self.assertEqual(manager.message, self.module.room_blocked_message(1))
        self.assertEqual(self.letzter(manager)['message'],
                         self.module.room_blocked_message(1))

    def test_zuruecksetzen_zaehlt_nicht_als_warten(self):
        manager = self.manager()
        self.fahrt(manager, vorher=stand())
        self.feedback(manager, 2.0, 1)                # BackUp zaehlt mit
        self.uhr.jetzt += 0.1
        self.melde(manager, stand('prueft', 1))      # Anfrage kam dazu
        self.uhr.jetzt += 0.3
        self.feedback(manager, 2.0, 1)
        self.assertNotIn('Weg versperrt', manager.message)
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        self.feedback(manager, 2.0, 1)
        self.assertEqual(manager.message,
                         'Engstelle: Amadeus setzt kurz zurück (1. Mal).')
        self.assertTrue(attrappen.gate_allows_room_motion(self.letzter(manager)))

    def test_warten_und_zuruecksetzen_gemischt(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.feedback(manager, 2.0, 1)                # Warten 1
        self.uhr.jetzt += 0.4
        self.feedback(manager, 2.0, 1)
        self.assertEqual(manager.message, self.module.room_blocked_message(1))
        self.feedback(manager, 2.0, 2)                # Zuruecksetzen
        self.melde(manager, stand('prueft', 1))
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        self.uhr.jetzt += 9.0
        self.feedback(manager, 2.0, 3)                # Warten 2
        self.uhr.jetzt += 0.4
        self.feedback(manager, 2.0, 3)
        self.assertEqual(manager.message, self.module.room_blocked_message(2))
        # der Knoten wiederholt seinen Stand mit 2 Hz
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        # Endstand zurueckgesetzt und gescheitert: frei, danach heutiger Text
        self.assertEqual(manager.message, (
            'Amadeus hat 1-mal zurückgesetzt und steht frei. Danach: '
            + self.module.room_blocked_failure(2, 6)))

    # ------------------------------------------------------------------
    # Texte waehrend der Fahrt
    # ------------------------------------------------------------------
    def test_zurueckgesetzt_8_s_dann_normal(self):
        manager = self.manager()
        self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        self.feedback(manager, 2.0)
        self.assertEqual(manager.message,
                         'Engstelle: Amadeus setzt kurz zurück (1. Mal).')
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        self.uhr.jetzt += 7.9
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        self.feedback(manager, 2.0)
        self.assertEqual(manager.message,
                         'Zurückgesetzt. Amadeus plant neu und versucht es noch einmal.')
        self.uhr.jetzt += 0.2
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        self.feedback(manager, 1.9)
        self.assertEqual(manager.message, 'Noch 1.90 m bis zum Raumziel.')

    def test_antwortet_nicht_im_takt(self):
        manager = self.manager()
        self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        self.takt(manager, 1.9)
        self.assertNotEqual(manager.message,
                            'Zurücksetzen antwortet nicht. Amadeus steht.')
        self.takt(manager, 0.2)
        self.assertEqual(manager.message,
                         'Zurücksetzen antwortet nicht. Amadeus steht.')
        self.assertEqual(manager.state, 'running')
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        self.assertFalse(manager._cancel_requested)   # kein neuer Abbruchweg

    def test_alter_stand_der_vorigen_fahrt_erzeugt_keinen_text(self):
        manager = self.manager()
        alt = stand('fertig', 3, 'letzte_rueckfahrt', n_fahrt=2)
        handle = self.fahrt(manager, vorher=alt)
        self.melde(manager, alt)                      # wiederholt (2 Hz)
        self.feedback(manager, 2.0)
        self.assertEqual(manager.message, 'Noch 2.00 m bis zum Raumziel.')
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        # der Knoten lebt, wurde in dieser Fahrt aber nicht gefragt
        self.assertEqual(manager.message, NAV2_FEHLER)

    def test_stand_mit_anderem_start_gehoert_zur_fahrt(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand('fertig', 3, 'versuche', n_fahrt=4))
        self.melde(manager, stand('fertig', 1, 'spur_zu_alt', start='neu'))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, F.T_SPUR_ZU_ALT)

    # ------------------------------------------------------------------
    # Endtexte
    # ------------------------------------------------------------------
    def _ende(self, kennwort, **kwargs):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('prueft', 1))
        self.melde(manager, stand('fertig', 1, kennwort, **kwargs))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual((manager.state, manager.phase), ('failed', 'fehler'))
        self.assertEqual(self.letzter(manager)['message'], manager.message)
        return manager.message

    def test_endtexte_je_kennwort(self):
        self.assertEqual(self._ende('letzte_rueckfahrt', n_fahrt=2),
                         F.T_LETZTE.format(n=2))
        self.assertEqual(self._ende('keine_spur', tor_grund='rueckfahrt'),
                         F.T_KEINE_SPUR.format(
                             grund='schon zurückgesetzt, seither nicht vorwärts gefahren'))
        self.assertEqual(self._ende('spur_zu_kurz'), F.T_SPUR_ZU_KURZ)
        self.assertEqual(self._ende('haltebereich_belegt'), F.T_HALTEBEREICH)
        self.assertEqual(self._ende('kein_laserhindernis'), F.T_KEIN_LASERHINDERNIS)
        self.assertEqual(self._ende('ohne_fortschritt'), F.T_OHNE_FORTSCHRITT)
        self.assertEqual(self._ende('versuche', n_fahrt=4), F.T_VERSUCHE.format(n=4))
        self.assertEqual(self._ende('keine_engstelle', untergrund='kein_weg'),
                         F.T_KEIN_WEG)
        self.assertEqual(self._ende('tor_gesperrt', tor_grund='lage'),
                         'Zurücksetzen abgebrochen (das Fahrtor sperrt: Lage nicht '
                         'bestätigt). Amadeus steht.')

    def test_kein_weg_mit_warten_heutiger_text(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.feedback(manager, 2.0, 3)
        self.melde(manager, stand('prueft', 1))
        self.melde(manager, stand('fertig', 1, 'keine_engstelle', untergrund='kein_weg'))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, self.module.room_blocked_failure(2, 6))

    def test_ohne_stand_nicht_verfuegbar(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, NICHT_VERFUEGBAR + NAV2_FEHLER)

    def test_alter_stand_nicht_verfuegbar(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('prueft', 1))
        self.uhr.jetzt += 2.1
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, NICHT_VERFUEGBAR + NAV2_FEHLER)

    def test_unlesbarer_stand_heutiger_text(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('prueft', 1))
        self.melde(manager, '{"schema": "fremd"}')
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, NAV2_FEHLER)

    def test_endstand_nach_dem_ergebnis_ersetzt_den_text_einmal(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=2))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, NAV2_FEHLER)
        anzahl = len(attrappen.statuses(manager))
        self.uhr.jetzt += 0.2
        self.melde(manager, stand('fertig', 1, 'letzte_rueckfahrt', n_fahrt=2))
        self.assertEqual(manager.message, F.T_LETZTE.format(n=2))
        self.assertEqual((manager.state, manager.phase), ('failed', 'fehler'))
        self.assertEqual(len(attrappen.statuses(manager)), anzahl + 1)
        # nur einmal
        self.melde(manager, stand('fertig', 2, 'versuche', n_fahrt=4))
        self.assertEqual(manager.message, F.T_LETZTE.format(n=2))

    def test_wiederholter_endstand_verbraucht_die_nachmeldung_nicht(self):
        """Der Knoten wiederholt seinen Endstand mit 2 Hz; das ist kein
        neuerer Stand. Ein neuerer Endstand binnen 1 s ersetzt trotzdem."""
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('prueft', 1))
        self.melde(manager, stand('fertig', 1, 'spur_zu_kurz'))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, F.T_SPUR_ZU_KURZ)
        self.uhr.jetzt += 0.3
        self.melde(manager, stand('fertig', 1, 'spur_zu_kurz'))
        self.uhr.jetzt += 0.3
        self.melde(manager, stand('fertig', 2, 'versuche', n_fahrt=4))
        self.assertEqual(manager.message, F.T_VERSUCHE.format(n=4))

    def test_takt_ueberschreibt_keinen_abbruchtext(self):
        """Auch wenn die Phase noch fahre_zum_raum hiesse: Nach einem
        angeforderten Abbruch schreibt der Takt keinen Freikommen-Text."""
        manager = self.manager()
        self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        manager._cancel_requested = True
        manager.message = 'Abbruchtext'
        self.takt(manager, 0.2)
        self.assertEqual(manager.message, 'Abbruchtext')

    def test_endstand_nach_1_5_s_bleibt_ohne_wirkung(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=2))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.uhr.jetzt += 1.5
        self.melde(manager, stand('fertig', 1, 'letzte_rueckfahrt', n_fahrt=2))
        self.assertEqual(manager.message, NAV2_FEHLER)

    # ------------------------------------------------------------------
    # Vorrang: NOT-AUS, Lage, Abbruch
    # ------------------------------------------------------------------
    def test_notaus_text_bleibt_vorn(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        manager._on_estop(self.Bool(data=True))
        self.assertEqual(manager.message, attrappen.ESTOP_CANCEL_WAIT)
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        self.feedback(manager, 2.0)
        self.takt(manager, 2.5)
        self.assertEqual(manager.message, attrappen.ESTOP_CANCEL_WAIT)
        self.answer_cancel(handle)
        self.melde(manager, stand('fertig', 1, 'abgebrochen', n_fahrt=1))
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, attrappen.ESTOP_ENDED)

    def test_notaus_und_abgebrochen_mit_aborted_behaelt_vorsatz(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('fertig', 1, 'keine_spur'))
        manager._on_estop(self.Bool(data=True))
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertTrue(manager.message.startswith('NOT-AUS: Raumfahrt beendet; '))
        self.assertNotIn('Festgefahren', manager.message)

    def test_notaus_vor_den_gruenden_der_anlauf_sicherung(self):
        """NOT-AUS-Text zuerst, auch wenn das Fahrtor die Rueckfahrt mit einem
        Grund der Anlauf-Sicherung beendet hat (KONZEPT 10.20 b)."""
        for grund in ('anlauf', 'gleichlauf', 'tempo', 'ecke', 'raeder_alt'):
            for status in (self.GoalStatus.STATUS_ABORTED,
                           self.GoalStatus.STATUS_CANCELED):
                manager = self.manager()
                handle = self.fahrt(manager, vorher=stand())
                self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
                self.melde(manager, stand('fertig', 1, 'tor_gesperrt', n_fahrt=1,
                                          tor_grund=grund))
                manager._on_estop(self.Bool(data=True))
                self.answer_cancel(handle)
                self.finish_goal(handle, status)
                self.assertTrue(manager.message.startswith('NOT-AUS: Raumfahrt beendet'),
                                (grund, status, manager.message))
                self.assertNotIn(F.grund_text(grund), manager.message)
                self.assertNotIn('Zurücksetzen abgebrochen', manager.message)
        # ohne NOT-AUS derselbe Stand: der Klartext des Grundes
        self.assertEqual(
            self._ende('tor_gesperrt', tor_grund='gleichlauf', n_fahrt=1),
            'Zurücksetzen abgebrochen (das Fahrtor sperrt: ein Rad folgte nicht '
            'mehr). Amadeus steht.')

    def test_abbruch_aus_der_app_heutiger_text(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('fertig', 1, 'keine_spur'))
        manager._on_command(self.String(data=json.dumps({'type': 'cancel'})))
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, 'Raumfahrt abgebrochen.')

    def test_lage_vor_freikommen(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        manager._on_localization_report(
            self.String(data=json.dumps(standort.VERLOREN)))
        manager._on_localization_ready(self.Bool(data=False))
        manager._timer_tick()
        self.uhr.jetzt += manager.localization_loss_grace_s + 0.1
        manager._on_localization_report(
            self.String(data=json.dumps(standort.VERLOREN)))
        manager._on_localization_ready(self.Bool(data=False))
        manager._timer_tick()
        self.assertEqual(manager.phase, 'lokalisierung_verloren')
        self.melde(manager, stand('fertig', 1, 'tor_gesperrt', tor_grund='lage'))
        self.takt(manager, 0.2)
        self.assertNotIn('Zurücksetzen', manager.message)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, standort.E_VERLOREN)

    def test_ankunft_wie_heute(self):
        manager = self.manager()
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        self.finish_goal(handle, self.GoalStatus.STATUS_SUCCEEDED)
        self.assertEqual(manager.message, 'Raumziel erreicht.')

    def test_phase_bleibt_fahre_zum_raum_waehrend_aller_texte(self):
        manager = self.manager()
        self.fahrt(manager, vorher=stand())
        start = len(attrappen.statuses(manager))
        for daten in (stand('prueft', 1), stand('faehrt_zurueck', 1, n_fahrt=1),
                      stand('haelt_an', 1, n_fahrt=1),
                      stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1)):
            self.melde(manager, daten)
            self.feedback(manager, 2.0, 1)
            self.takt(manager, 0.2)
        for status in attrappen.statuses(manager)[start:]:
            self.assertEqual(status['phase'], 'fahre_zum_raum')
            self.assertTrue(attrappen.gate_allows_room_motion(status))

    def test_kein_neuer_sender(self):
        manager = self.manager()
        self.assertEqual(set(manager._test_publishers), {'/mission_manager/status_json'})


if __name__ == '__main__':
    unittest.main()

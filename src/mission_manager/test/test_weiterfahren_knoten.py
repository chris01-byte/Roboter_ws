"""Von selbst weiterfahren im mission_manager (KONZEPT 10.42).

Mit weiterfahren:=true endet eine Raumfahrt nicht mehr, sobald Nav2 aufgibt:
Der Dienst wartet im Stand (Phase wartet, das Fahrtor laesst nichts durch) und
schickt dasselbe Ziel wieder los, sobald Sensoren, Standort und Navigation
bereit sind. NOT-AUS, "Fahrt abbrechen", eine andere Karte, Bewegung ohne
Fahrbefehl, stehende Raeder und laenger stumme Motoren beenden die Fahrt.
Mit der Vorgabe false bleibt alles wie vorher.

Gleiche Attrappen ohne ROS-Graph wie test_notaus_beendet_raumfahrt.py.
"""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import time
import unittest
from unittest import mock


_HIER = Path(__file__).resolve().parent


def _laden(name, pfad):
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


standort = _laden('standort_weiterfahren', _HIER / 'test_standort_meldungen.py')
regeln = _laden('regeln_weiterfahren', _HIER / 'test_weiterfahrt.py')
attrappen = standort.attrappen

from mission_manager import weiterfahrt as W  # noqa: E402

SCHALTER = {
    'cancel_go_to_room_on_estop': True, 'report_localization_state': True,
    'weiterfahren': True, 'antriebsbefehl_topic': '/cmd_vel'}
SUCHT = standort.bericht(
    'searching', loss_kind='refuted', loss_reason=standort.G_VERLOREN,
    relocalization=dict(standort.STUFE_B, cause='refuted'))
HILFE = standort.bericht(
    'needs_help', loss_kind='refuted', loss_reason=standort.G_VERLOREN,
    relocalization=dict(standort.STUFE_B, cause='refuted', help_text='mehrdeutig'))
GESCHOBEN = standort.bericht(
    'searching', loss_kind='unbidden', loss_reason=standort.G_OHNE_BEFEHL,
    relocalization=dict(standort.STUFE_B, cause='unbidden'))
VERLOREN_OHNE_SUCHE = standort.VERLOREN


class DienstAttrappe:
    """Klient fuer clear_around_local_costmap."""

    def __init__(self):
        self.bereit = True
        self.anfragen = []

    def service_is_ready(self):
        return self.bereit

    def call_async(self, anfrage):
        zukunft = attrappen.FakeFuture()
        self.anfragen.append((anfrage, zukunft))
        return zukunft


@unittest.skipUnless(attrappen.ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class WeiterfahrenTests(unittest.TestCase):
    setUp_vorlage = attrappen.NotausBeendetRaumfahrtTests.setUp
    command = attrappen.NotausBeendetRaumfahrtTests.command
    accept = attrappen.NotausBeendetRaumfahrtTests.accept
    estop = attrappen.NotausBeendetRaumfahrtTests.estop
    answer_cancel = attrappen.NotausBeendetRaumfahrtTests.answer_cancel
    finish_goal = attrappen.NotausBeendetRaumfahrtTests.finish_goal

    def setUp(self):
        self.setUp_vorlage()
        self.uhr = standort.Uhr()
        patcher = mock.patch.object(time, 'monotonic', self.uhr)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.dienst = DienstAttrappe()
        klasse = attrappen.offline_manager_class()
        patcher = mock.patch.object(
            klasse, 'create_client', lambda _s, typ, name, **_k: self._klient(typ, name),
            create=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sensoren = regeln.sensoren()
        self.lage = standort.LOKALISIERT
        self.tempo = 0.1
        self.ort = 0.0

    def _klient(self, typ, name):
        self.dienst.typ, self.dienst.name = typ, name
        return self.dienst

    # --- Helfer ---------------------------------------------------------
    def manager(self, **extra):
        params = dict(attrappen.REAL_ROOM, **SCHALTER)
        params.update(extra)
        manager = attrappen.make_manager(**params)
        manager._on_estop(self.Bool(data=False))
        self.frisch(manager)
        return manager

    def frisch(self, manager):
        """Alles, was von aussen laufend kommt."""
        manager._on_semantic_map_status(
            self.String(data=attrappen.semantic_status_json()))
        if self.lage is not None:
            manager._on_localization_ready(
                self.Bool(data=self.lage['ready']))
            manager._on_localization_report(
                self.String(data=json.dumps(self.lage)))
        if self.sensoren is not None and manager.weiterfahren_sensorpruefung:
            manager._on_sensorstand(self.String(data=self.sensoren))

    def takt(self, manager, sekunden=0.2, takte=1, dienst_antwortet=True):
        for _ in range(takte):
            self.uhr.jetzt += sekunden
            self.frisch(manager)
            if dienst_antwortet:
                for _anfrage, zukunft in self.dienst.anfragen:
                    if not zukunft.done():
                        zukunft.set_result(SimpleNamespace())
            manager._timer_tick()

    def rueckmeldung(self, manager, x, rest=2.0, gier=0.0, rahmen='map', recoveries=0):
        msg = self.NavigateToPose.Feedback()
        msg.distance_remaining = rest
        msg.number_of_recoveries = recoveries
        msg.current_pose.header.frame_id = rahmen
        msg.current_pose.pose.position.x = x
        msg.current_pose.pose.orientation.z = __import__('math').sin(gier / 2)
        msg.current_pose.pose.orientation.w = __import__('math').cos(gier / 2)
        manager.navigation_client.sent[-1].feedback_callback(
            SimpleNamespace(feedback=msg))

    def befehl(self, manager, tempo, drehrate=0.0):
        from geometry_msgs.msg import Twist
        msg = Twist()
        msg.linear.x, msg.angular.z = tempo, drehrate
        manager._on_antriebsbefehl(msg)

    def fahrt(self, manager, sekunden=4.0, befehl=0.1, wirklich=0.1):
        """Auftrag annehmen und fahren; Rueckgabe: Zielgriff."""
        self.command(manager, attrappen.GO_TO_ROOM)
        griff = self.accept(manager)
        self.fahren(manager, sekunden, befehl, wirklich)
        return griff

    def fahren(self, manager, sekunden, befehl=0.1, wirklich=0.1):
        for _ in range(int(sekunden / 0.2)):
            self.befehl(manager, befehl)
            self.ort += wirklich * 0.2
            self.rueckmeldung(manager, self.ort)
            self.takt(manager)

    def letzter(self, manager):
        return attrappen.statuses(manager)[-1]

    def bis_gesendet(self, manager, anzahl, hoechstens_s=60.0):
        beginn = self.uhr.jetzt
        while len(manager.navigation_client.sent) < anzahl:
            self.takt(manager)
            self.assertLess(self.uhr.jetzt - beginn, hoechstens_s, 'nicht gesendet')
        return self.uhr.jetzt - beginn

    def assert_wartet(self, manager, grund):
        status = self.letzter(manager)
        self.assertEqual((status['state'], status['phase']), ('running', 'wartet'))
        self.assertEqual(status['active_command']['type'], 'go_to_room')
        self.assertFalse(status['cancel_pending'])
        self.assertFalse(attrappen.gate_allows_room_motion(status))
        self.assertTrue(status['weiterfahrt']['wartet'])
        self.assertEqual(status['weiterfahrt']['grund'], grund)

    def assert_ende(self, manager, zustand, phase, meldung):
        status = self.letzter(manager)
        self.assertEqual(
            (status['state'], status['phase'], status['message'].split(' | ')[0]),
            (zustand, phase, meldung))
        self.assertIsNone(status['weiterfahrt'])
        # und es geht nie wieder von selbst los
        gesendet = len(manager.navigation_client.sent)
        self.sensoren = regeln.sensoren()
        self.lage = standort.LOKALISIERT
        self.takt(manager, takte=100)
        self.assertEqual(len(manager.navigation_client.sent), gesendet)

    # --- Schalter -------------------------------------------------------
    def test_schalter_nur_als_wahrheitswert_und_mit_voraussetzungen(self):
        for name in ('weiterfahren', 'status_sparsam'):
            with self.assertRaisesRegex(ValueError, name):
                self.manager(**{name: 'true'})
        for fehlt in ('cancel_go_to_room_on_estop', 'report_localization_state',
                      'enable_real_go_to_room'):
            with self.assertRaisesRegex(ValueError, 'weiterfahren verlangt'):
                attrappen.make_manager(**dict(
                    attrappen.REAL_ROOM, **dict(SCHALTER, **{fehlt: False})))
        with self.assertRaisesRegex(ValueError, 'weiterfahren_sensorpruefung'):
            self.manager(weiterfahren_sensorpruefung=1)
        # Der Start muss nennen, wo der Antriebsbefehl zu lesen ist.
        for name in ('sensorstand_topic', 'antriebsbefehl_topic', 'naehe_leeren_dienst'):
            with self.assertRaisesRegex(ValueError, name):
                self.manager(**{name: ' '})

    def test_vorgabe_aus_nichts_neues(self):
        manager = attrappen.make_manager(**dict(
            attrappen.REAL_ROOM, cancel_go_to_room_on_estop=True,
            report_localization_state=True))
        self.assertIs(manager.weiterfahren, False)
        self.assertIs(manager.status_sparsam, False)
        self.assertNotIn('weiterfahren_sensorpruefung', manager._test_parameters)
        self.assertNotIn('weiterfahrt', self.letzter(manager))
        themen = {abo.topic for abo in manager._test_subscriptions}
        self.assertFalse(themen & {'/cmd_vel', '/fusion/hwt601/status_json'})

    def test_abos_und_dienst_mit_schalter(self):
        manager = self.manager()
        themen = {abo.topic for abo in manager._test_subscriptions}
        self.assertLessEqual({'/cmd_vel', '/fusion/hwt601/status_json'}, themen)
        self.assertEqual(
            self.dienst.name, '/local_costmap/clear_around_local_costmap')
        self.assertEqual(self.dienst.typ.__name__, 'ClearCostmapAroundRobot')
        # Der Missionsdienst liest den Antriebsbefehl, er sendet keinen.
        self.assertEqual(
            set(manager._test_publishers), {'/mission_manager/status_json'})
        ohne = self.manager(weiterfahren_sensorpruefung=False)
        self.assertNotIn('/fusion/hwt601/status_json',
                         {abo.topic for abo in ohne._test_subscriptions})

    # --- Weiterfahren ---------------------------------------------------
    def test_nav2_gibt_auf_dann_geht_es_von_selbst_weiter(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        erstes = manager.navigation_client.sent[-1].goal
        self.rueckmeldung(manager, self.ort, recoveries=0)
        self.rueckmeldung(manager, self.ort, recoveries=4)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assert_wartet(manager, 'weg')
        self.assertEqual(self.letzter(manager)['message'], W.TEXT_WEG)
        dauer = self.bis_gesendet(manager, 2)
        self.assertGreaterEqual(dauer, W.PAUSEN_S[0] + W.RAEUMEN_RUHE_S - 1e-6)
        self.assertLess(dauer, 4.5)
        # vorher genau einmal die Naehe geleert, mit 1,2 m Kante
        self.assertEqual([round(a.reset_distance, 3) for a, _z in self.dienst.anfragen], [1.2])
        zweites = manager.navigation_client.sent[-1].goal
        self.assertEqual(zweites.pose.pose, erstes.pose.pose)
        self.assertEqual(zweites.behavior_tree, erstes.behavior_tree)
        status = self.letzter(manager)
        self.assertEqual(status['phase'], 'nav2_ziel_senden')
        self.assertEqual(status['message'], "Amadeus fährt weiter zu 'Wohnzimmer'.")
        self.assertTrue(attrappen.gate_allows_room_motion(status))
        griff = self.accept(manager)
        self.fahren(manager, 2.0)
        self.finish_goal(griff, self.GoalStatus.STATUS_SUCCEEDED)
        status = self.letzter(manager)
        self.assertEqual((status['state'], status['message']),
                         ('success', 'Raumziel erreicht.'))
        self.assertIsNone(status['weiterfahrt'])
        ereignisse = [e['event'] for e in manager.history]
        self.assertEqual(ereignisse.count('weiterfahrt_gesendet'), 1)
        self.assertEqual(ereignisse.count('start_room_navigation'), 1)

    def test_fortschrittsanzeige_beginnt_nicht_von_vorn(self):
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        griff = self.accept(manager)
        self.rueckmeldung(manager, 0.0, rest=4.0)
        self.rueckmeldung(manager, 3.0, rest=1.0)
        self.assertAlmostEqual(self.letzter(manager)['progress'], 0.75)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assertAlmostEqual(self.letzter(manager)['progress'], 0.75)
        self.bis_gesendet(manager, 2)
        self.accept(manager)
        self.rueckmeldung(manager, 3.0, rest=1.0)
        self.assertAlmostEqual(self.letzter(manager)['progress'], 0.75)

    def test_ohne_dienst_zum_leeren_geht_es_trotzdem_weiter(self):
        manager = self.manager()
        self.dienst.bereit = False
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.bis_gesendet(manager, 2)
        self.assertEqual(self.dienst.anfragen, [])
        self.assertTrue(any('Leeren der Naehe fehlt' in text
                            for _l, text in manager._test_logger.records))

    def test_fehler_beim_leeren_haelt_nicht_auf(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        while not self.dienst.anfragen:
            self.takt(manager)
        self.dienst.anfragen[0][1].set_exception(RuntimeError('weg'))
        self.bis_gesendet(manager, 2)

    def test_nav2_lehnt_das_ziel_ab_dann_neuer_versuch(self):
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        self.accept(manager, accepted=False)
        self.assert_wartet(manager, 'navigation')
        self.bis_gesendet(manager, 2)
        self.accept(manager)
        self.fahren(manager, 1.0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')

    def test_navigation_nicht_bereit_wartet(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        manager.navigation_client.ready = False
        self.takt(manager, takte=50)
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.assertEqual(self.letzter(manager)['message'], W.TEXT_NAVIGATION)
        manager.navigation_client.ready = True
        self.bis_gesendet(manager, 2)

    def test_weg_bleibt_drei_minuten_versperrt_dann_ende(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        beginn = self.uhr.jetzt
        while manager.state == 'running':
            self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
            anzahl = len(manager.navigation_client.sent)
            while (manager.state == 'running'
                   and len(manager.navigation_client.sent) == anzahl):
                self.takt(manager)
            if manager.state == 'running':
                griff = self.accept(manager)
                self.takt(manager, takte=10)
        self.assertAlmostEqual(self.uhr.jetzt - beginn, 180.0, delta=3.0)
        self.assertGreater(len(manager.navigation_client.sent), 8)
        self.assert_ende(manager, 'failed', 'fehler',
                         W.ende_ohne_fortschritt(W.GRUND_WEG))

    def test_waehrend_des_wartens_kein_zweiter_auftrag(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(self.letzter(manager)['last_rejection'],
                         'Es laeuft bereits eine Mission')
        self.assert_wartet(manager, 'weg')

    # --- Sensoren ------------------------------------------------------
    def test_sensoraussetzer_waehrend_der_fahrt(self):
        """Der Fall aus K-6v: Das Fahrtor haelt, Nav2 gibt nach 10 s auf."""
        manager = self.manager()
        griff = self.fahrt(manager)
        self.sensoren = regeln.halt(2.0)
        self.takt(manager)
        self.rueckmeldung(manager, self.ort)
        status = self.letzter(manager)
        self.assertEqual(status['phase'], 'fahre_zum_raum')
        self.assertTrue(status['message'].startswith('Kurzer Aussetzer der Radsensoren'))
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assert_wartet(manager, 'sensor')
        self.sensoren = regeln.halt(35.0)
        self.takt(manager, takte=100)
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.assertTrue(self.letzter(manager)['message'].startswith(
            'Die Radsensoren antworten seit 35 s nicht richtig.'))
        self.sensoren = regeln.sensoren()
        dauer = self.bis_gesendet(manager, 2)
        self.assertLess(dauer, 2.0)

    def test_kurzer_aussetzer_ohne_aufgeben_aendert_nur_den_text(self):
        manager = self.manager()
        self.fahrt(manager)
        self.sensoren = regeln.halt(1.0)
        self.takt(manager)
        self.rueckmeldung(manager, self.ort)
        self.sensoren = regeln.sensoren()
        self.takt(manager)
        self.rueckmeldung(manager, self.ort, rest=1.5)
        self.assertEqual(self.letzter(manager)['message'], 'Noch 1.50 m bis zum Raumziel.')
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_ohne_meldung_der_sensorpruefung_wird_gewartet(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.sensoren = None
        self.takt(manager, takte=60)
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.assertEqual(self.letzter(manager)['message'], W.TEXT_SENSORPRUEFUNG_STUMM)

    def test_ohne_verlangte_sensorpruefung_keine_bedingung(self):
        self.sensoren = None
        manager = self.manager(weiterfahren_sensorpruefung=False)
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.bis_gesendet(manager, 2)

    def test_motoren_zu_lange_stumm_beendet_die_laufende_fahrt(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.sensoren = regeln.halt(4.0, neuer_auftrag=True)
        self.takt(manager)
        self.assertEqual(griff.cancel_calls, 1)
        self.assertFalse(attrappen.gate_allows_room_motion(self.letzter(manager)))
        self.takt(manager, takte=10)
        self.assertEqual(griff.cancel_calls, 1)       # einmal je Fahrt
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_ende(manager, 'failed', 'fehler', W.ENDE_MOTOREN_STUMM)

    def test_nur_auf_der_stelle_beendet_die_laufende_fahrt(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        for i in range(int(W.OHNE_FORTSCHRITT_HOECHSTENS_S / 0.2) - 30):
            self.rueckmeldung(manager, self.ort, rest=0.16, gier=0.1 * (-1) ** (i // 10))
            self.takt(manager)
        self.assertEqual(griff.cancel_calls, 0)
        for i in range(40):
            self.rueckmeldung(manager, self.ort, rest=0.16, gier=0.1 * (-1) ** (i // 10))
            self.takt(manager)
        self.assertEqual(griff.cancel_calls, 1)
        self.assertFalse(attrappen.gate_allows_room_motion(self.letzter(manager)))
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_ende(manager, 'failed', 'fehler', W.ENDE_AUF_DER_STELLE)
        self.takt(manager, takte=100)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_motoren_stumm_abbruch_scheitert_ende_mit_dem_ergebnis(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.sensoren = regeln.halt(4.0, neuer_auftrag=True)
        self.takt(manager)
        self.answer_cancel(griff, accepted=False)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assert_ende(manager, 'failed', 'fehler', W.ENDE_MOTOREN_STUMM)

    def test_motoren_stumm_waehrend_des_wartens(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.sensoren = regeln.halt(4.0, neuer_auftrag=True)
        self.takt(manager)
        self.assert_ende(manager, 'failed', 'fehler', W.ENDE_MOTOREN_STUMM)

    def test_neuer_auftrag_erst_wenn_das_fahrtor_ihn_annimmt(self):
        self.sensoren = regeln.halt(4.0, neuer_auftrag=True)
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(manager.navigation_client.sent, [])
        self.assertEqual(self.letzter(manager)['last_rejection'],
                         'Raumfahrt gesperrt: ' + W.SPERRE_MOTOREN_STUMM)
        self.sensoren = regeln.sensoren()
        self.frisch(manager)
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_vor_der_ersten_gesunden_messung_kein_auftrag(self):
        manager = self.manager()
        self.sensoren = regeln.sensoren(zustand='STARTUP', bereit=False, quellen=False,
                                        grund='wheel_missing_stale_or_invalid')
        self.frisch(manager)
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(manager.navigation_client.sent, [])
        self.assertEqual(manager.last_rejection,
                         'Raumfahrt gesperrt: ' + W.SPERRE_RADSENSOREN_START)
        self.assertEqual(self.letzter(manager)['auftrag_nr'], 0)
        self.sensoren = regeln.sensoren()
        self.frisch(manager)
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_status_nennt_auftrag_und_ende_durch_den_nutzer(self):
        """Das Fahrtor sperrt damit das Umsehen, bis ein neuer Auftrag laeuft."""
        def stand(manager):
            status = self.letzter(manager)
            return status['auftrag_nr'], status['vom_nutzer_beendet'], status['state']
        manager = self.manager()
        self.takt(manager)
        self.assertEqual(stand(manager), (0, False, 'idle'))
        # wartende Fahrt, dann „Fahrt abbrechen“
        self.command(manager, attrappen.GO_TO_ROOM)
        handle = self.accept(manager)
        self.assertEqual(stand(manager), (1, False, 'running'))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(self.letzter(manager)['phase'], W.PHASE_WARTET)
        self.command(manager, {'type': 'cancel'})
        self.assertEqual(stand(manager), (1, True, 'canceled'))
        self.takt(manager, takte=20)
        self.assertEqual(stand(manager), (1, True, 'canceled'))
        # abgelehnte Auftraege zaehlen nicht, der naechste angenommene schon
        self.command(manager, {'type': 'go_to_room', 'room': 'gibt es nicht'})
        self.assertEqual(stand(manager), (1, True, 'canceled'))
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(stand(manager), (2, False, 'running'))
        # Abbruch waehrend Nav2 faehrt: schon vor dessen Antwort gemeldet
        handle = self.accept(manager)
        self.command(manager, {'type': 'cancel'})
        self.assertEqual(stand(manager), (2, True, 'running'))
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(stand(manager), (2, True, 'canceled'))

    def test_notaus_steht_im_status_bis_zum_naechsten_auftrag(self):
        """Fuer ein Fahrtor, das den NOT-AUS verpasst hat (Rechenstau); auch im Leerlauf."""
        def stand(manager):
            self.takt(manager)
            status = self.letzter(manager)
            return status['auftrag_nr'], status['vom_nutzer_beendet'], status['state']
        manager = self.manager()
        manager._on_estop(self.Bool(data=True))
        manager._on_estop(self.Bool(data=False))
        self.assertEqual(stand(manager), (0, True, 'idle'))
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(stand(manager), (1, False, 'running'))
        griff = self.accept(manager)
        # Auftrag und NOT-AUS kommen nach einem Stau zusammen an
        manager._on_estop(self.Bool(data=True))
        manager._on_estop(self.Bool(data=False))
        self.assertEqual(stand(manager)[:2], (1, True))
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(stand(manager), (1, True, 'canceled'))

    def test_abbruch_von_nav2_abgelehnt_faehrt_nicht_weiter(self):
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        handle = self.accept(manager)
        self.rueckmeldung(manager, 0.0)
        self.assertTrue(attrappen.gate_allows_room_motion(self.letzter(manager)))
        self.command(manager, {'type': 'cancel'})
        self.answer_cancel(handle, accepted=False)
        for x in (0.1, 0.2, 0.3):
            self.rueckmeldung(manager, x)
            self.assertFalse(attrappen.gate_allows_room_motion(self.letzter(manager)))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(self.letzter(manager)['state'], 'failed')
        self.takt(manager, takte=50)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_bleibende_sperre_wird_gleich_gemeldet(self):
        self.sensoren = regeln.sensoren(
            zustand='TERMINAL_FAULT', bereit=False, quellen=False, bleibend='raw_wrong_port')
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        self.assertEqual(manager.navigation_client.sent, [])
        self.assertIn('Sensoren bleibend gesperrt', self.letzter(manager)['last_rejection'])

    # --- Raeder --------------------------------------------------------
    def test_raeder_stehen_trotz_befehl_beendet_statt_neu_anzufahren(self):
        manager = self.manager()
        griff = self.fahrt(manager, sekunden=2.0)
        self.fahren(manager, 10.0, befehl=0.1, wirklich=0.0)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assert_ende(manager, 'failed', 'fehler', W.ENDE_STEHT_TROTZ_BEFEHL)

    def test_kollisionsmonitor_haelt_ist_kein_haengendes_rad(self):
        manager = self.manager()
        griff = self.fahrt(manager, sekunden=2.0)
        self.fahren(manager, 10.0, befehl=0.0, wirklich=0.0)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assert_wartet(manager, 'weg')

    def test_rueckmeldung_ohne_lage_zaehlt_nicht(self):
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        self.accept(manager)
        self.rueckmeldung(manager, 5.0, rahmen='')
        self.assertIsNone(manager._weiterfahrt._anker)

    # --- Standort ------------------------------------------------------
    def verlust(self, manager, lage, sekunden=1.2):
        self.lage = lage
        self.takt(manager, takte=int(sekunden / 0.2))

    def test_standort_verloren_wiedergefunden_faehrt_weiter(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.verlust(manager, SUCHT)
        self.assertEqual(griff.cancel_calls, 1)
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_wartet(manager, 'standort')
        self.assertEqual(
            self.letzter(manager)['message'],
            'Standort verloren. Amadeus sucht sich neu (Suche 2 von 4). '
            'Danach fährt er von selbst weiter.')
        self.takt(manager, sekunden=0.5, takte=500)          # 250 s Suche
        self.assert_wartet(manager, 'standort')
        # nur gestuetzt genuegt nicht
        self.lage = standort.GESTUETZT
        self.takt(manager, takte=25)
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.lage = standort.LOKALISIERT
        self.bis_gesendet(manager, 2)
        self.accept(manager)
        self.fahren(manager, 2.0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')

    def test_standort_verloren_abbruch_vor_der_zielannahme(self):
        manager = self.manager()
        self.command(manager, attrappen.GO_TO_ROOM)
        self.verlust(manager, SUCHT)
        self.accept(manager, accepted=False)
        self.assert_wartet(manager, 'standort')

    def test_nicht_weiter_wenn_jemand_ihn_bewegt_hat(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.verlust(manager, GESCHOBEN)
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_ende(manager, 'canceled', 'abgebrochen', standort.E_OHNE_BEFEHL_SUCHE)

    def test_waehrend_des_wartens_bewegt_beendet(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.lage = GESCHOBEN
        self.takt(manager)
        self.assert_ende(manager, 'failed', 'fehler', standort.E_OHNE_BEFEHL_SUCHE)

    def test_braucht_hilfe_beendet(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.verlust(manager, SUCHT)
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.lage = HILFE
        self.takt(manager)
        self.assertIn('braucht Hilfe', self.letzter(manager)['message'])
        self.assert_ende(manager, 'failed', 'fehler', standort.E_VERLOREN)

    def test_ohne_suche_endet_der_verlust_wie_vorher(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.verlust(manager, VERLOREN_OHNE_SUCHE)
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_ende(manager, 'canceled', 'abgebrochen', standort.E_VERLOREN)

    def test_sicht_verdeckt_wartet(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.verlust(manager, standort.VERDECKT)
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_wartet(manager, 'standort')
        self.assertTrue(self.letzter(manager)['message'].startswith(standort.T_VERDECKT))
        self.lage = standort.LOKALISIERT
        self.bis_gesendet(manager, 2)

    # --- Abbruch, NOT-AUS, Karte -----------------------------------------
    def test_fahrt_abbrechen_waehrend_des_wartens(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.command(manager, {'type': 'cancel'})
        self.assert_ende(manager, 'canceled', 'abgebrochen', 'Raumfahrt abgebrochen.')

    def test_not_aus_waehrend_des_wartens(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.estop(manager, True)
        self.assertEqual(manager.message, attrappen.ESTOP_ENDED)
        self.estop(manager, True)
        self.takt(manager, takte=5)
        self.estop(manager, False)           # Loesen setzt nichts fort
        self.assert_ende(manager, 'canceled', 'abgebrochen', attrappen.ESTOP_ENDED)

    def test_not_aus_waehrend_der_fahrt(self):
        for status in (self.GoalStatus.STATUS_CANCELED, self.GoalStatus.STATUS_ABORTED):
            manager = self.manager()
            griff = self.fahrt(manager)
            self.estop(manager, True)
            self.answer_cancel(griff)
            self.finish_goal(griff, status)
            self.estop(manager, False)
            self.assertIn(manager.state, ('canceled', 'failed'))
            self.assertTrue(manager.message.startswith('NOT-AUS: Raumfahrt beendet'))
            self.takt(manager, takte=100)
            self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_not_aus_waehrend_der_standort_abgebrochen_wird(self):
        """Der Abbruch laeuft schon: Der NOT-AUS fordert keinen zweiten an,
        beendet die Fahrt aber trotzdem endgueltig."""
        for status in (self.GoalStatus.STATUS_CANCELED, self.GoalStatus.STATUS_ABORTED):
            manager = self.manager()
            griff = self.fahrt(manager)
            self.verlust(manager, SUCHT)
            self.estop(manager, True)
            self.assertEqual(griff.cancel_calls, 1)
            self.answer_cancel(griff)
            self.finish_goal(griff, status)
            self.estop(manager, False)
            self.assertIn(manager.state, ('canceled', 'failed'))
            self.assertTrue(manager.message.startswith('NOT-AUS: Raumfahrt beendet'))
            self.lage = standort.LOKALISIERT
            self.takt(manager, takte=100)
            self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_not_aus_nach_dem_wiederaufnehmen(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.bis_gesendet(manager, 2)
        self.estop(manager, True)            # vor der Zielannahme
        griff = self.accept(manager)
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.estop(manager, False)
        self.assert_ende(manager, 'canceled', 'abgebrochen', attrappen.ESTOP_ENDED)

    def test_abbruch_der_app_und_nav2_gibt_gleichzeitig_auf(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.command(manager, {'type': 'cancel'})
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.state, 'failed')
        self.takt(manager, takte=100)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_abbruch_der_app_waehrend_der_standort_abgebrochen_wird(self):
        """Der Wunsch des Menschen gilt, auch wenn schon ein Abbruch laeuft."""
        manager = self.manager()
        griff = self.fahrt(manager)
        self.verlust(manager, SUCHT)
        self.command(manager, {'type': 'cancel'})
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_ende(manager, 'canceled', 'abgebrochen', standort.E_VERLOREN)

    def test_fremder_abbruch_des_ziels_beendet_wie_vorher(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_CANCELED)
        self.assert_ende(manager, 'canceled', 'abgebrochen', 'Raumfahrt abgebrochen.')

    def test_andere_karte_waehrend_des_wartens(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        andere = json.loads(attrappen.semantic_status_json())
        andere['semantic_map']['revision'] = 8
        manager._on_semantic_map_status(self.String(data=json.dumps(andere)))
        self.assertEqual((manager.state, manager.phase), ('failed', 'ziel_ungueltig'))
        self.takt(manager, takte=100)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_kartenstatus_veraltet_waehrend_des_wartens(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.uhr.jetzt += 7.0
        manager._timer_tick()
        self.assertEqual((manager.state, manager.phase), ('failed', 'ziel_ungueltig'))

    def test_karte_ungueltig_waehrend_der_fahrt_geht_nicht_weiter(self):
        manager = self.manager()
        griff = self.fahrt(manager)
        manager._on_semantic_map_status(self.String(data='{}'))
        self.answer_cancel(griff)
        self.finish_goal(griff, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.state, 'failed')
        self.takt(manager, takte=100)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    # --- Status sparsam --------------------------------------------------
    def test_status_sparsam(self):
        for sparsam, hoechstens, mindestens in ((False, 400, 100), (True, 12, 4)):
            manager = self.manager(status_sparsam=sparsam)
            self.command(manager, attrappen.GO_TO_ROOM)
            self.accept(manager)
            vorher = len(attrappen.statuses(manager))
            for nummer in range(100):            # 1 s Rueckmeldungen mit 100 Hz
                self.uhr.jetzt += 0.01
                self.rueckmeldung(manager, 0.0, rest=2.0 - 0.001 * nummer)
            neu = attrappen.statuses(manager)[vorher:]
            self.assertLessEqual(len(neu), hoechstens)
            self.assertGreaterEqual(len(neu), mindestens)
            self.assertEqual(manager.message, 'Noch 1.90 m bis zum Raumziel.')


if __name__ == '__main__':
    unittest.main()

"""Paket Freikommen, Commit F5: Waechter fuer haengendes Zuruecksetzen.

Entwurf Freikommen 3.7 (Schutzbereich: neuer Abbruchweg einer Fahrt). Der
BT-Knoten BackUp wartet ohne eigene Frist auf das Ergebnis einer
angenommenen Aktion. Mit freikommen_abbruch:=true (nur zusammen mit
report_freikommen deklariert) beendet der mission_manager eine Raumfahrt,
wenn der juengste Stand des Knotens freikommen zu dieser Fahrt gehoert,
seine Anfrage noch laeuft (prueft, faehrt_zurueck, haelt_an) und

(a) der Knoten laenger als 2,0 s schweigt, oder
(b) dieselbe Anfrage laenger als 20,0 s laeuft (Zeitrahmen 18 s plus
    Dienstfrist 2 s des Baums).

Wirkung: Abbruch ueber den vorhandenen Weg (_request_real_cancel), einmal je
Fahrt, und am Ende der Text "Zuruecksetzen antwortet nicht; Raumfahrt
beendet. Amadeus steht." Vorrang: NOT-AUS, dann Lage, dann dieser Text.
Ohne freikommen_abbruch nur der Text "antwortet nicht" (Commit F4).

Gleiche Attrappen ohne ROS-Graph wie test_notaus_beendet_raumfahrt.py.
"""

import importlib.util
import json
from pathlib import Path
import time
import unittest
from unittest import mock
import xml.etree.ElementTree as ET


_HIER = Path(__file__).resolve().parent
_BAUM = _HIER.parent / 'behavior_trees' / 'navigate_to_pose_raumfahrt_freikommen.xml'


def _laden(name, pfad):
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


attrappen = _laden('notaus_attrappen_waechter', _HIER / 'test_notaus_beendet_raumfahrt.py')
meldung = _laden('freikommen_meldung_tests_waechter', _HIER / 'test_freikommen_meldung.py')
standort = meldung.standort

from mission_manager import freikommen_meldung as F  # noqa: E402

stand = meldung.stand
SCHALTER = dict(meldung.SCHALTER, freikommen_abbruch=True)
HAENGT_ENDE = 'Zurücksetzen antwortet nicht; Raumfahrt beendet. Amadeus steht.'
HAENGT_LAUFEND = 'Zurücksetzen antwortet nicht; Raumfahrt wird beendet.'


class WaechterReinTests(unittest.TestCase):
    def test_haengt(self):
        laufend = F.status_lesen(json.dumps(stand('faehrt_zurueck', 1)))
        self.assertEqual(F.haengt(laufend, 2.1, 0.0), 'schweigt')
        self.assertIsNone(F.haengt(laufend, 1.9, 19.9))
        self.assertEqual(F.haengt(laufend, 0.1, 20.1), 'zu_lange')
        for zustand in ('bereit', 'fertig'):
            ruhig = F.status_lesen(json.dumps(stand(zustand, 1, 'keine_spur')))
            self.assertIsNone(F.haengt(ruhig, 99.0, 99.0))
        self.assertIsNone(F.haengt(None, 99.0, 99.0))

    def test_fristen(self):
        self.assertEqual(F.STAND_ALTER_S, 2.0)
        self.assertEqual(F.ANFRAGE_HOECHSTENS_S, 20.0)
        self.assertEqual(F.ANFRAGE_HOECHSTENS_S,
                         F.BACKUP_ZEITRAHMEN_S + F.BACKUP_DIENSTFRIST_S)

    def test_fristen_gegen_den_baum(self):
        """Sobald der Baum mit Freikommen existiert (Commit F6): Zeitrahmen
        und Dienstfrist des BackUp gleich den Konstanten."""
        if not _BAUM.exists():
            self.skipTest('Baum mit Freikommen kommt mit Commit F6')
        backup = [k for k in ET.parse(_BAUM).iter() if k.tag == 'BackUp']
        self.assertEqual(len(backup), 1)
        self.assertEqual(float(backup[0].get('time_allowance')), F.BACKUP_ZEITRAHMEN_S)
        self.assertEqual(float(backup[0].get('server_timeout')) / 1000.0,
                         F.BACKUP_DIENSTFRIST_S)


@unittest.skipUnless(attrappen.ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class WaechterKnotenTests(unittest.TestCase):
    setUp_vorlage = attrappen.NotausBeendetRaumfahrtTests.setUp
    accept = attrappen.NotausBeendetRaumfahrtTests.accept
    answer_cancel = attrappen.NotausBeendetRaumfahrtTests.answer_cancel
    finish_goal = attrappen.NotausBeendetRaumfahrtTests.finish_goal
    manager_vorlage = meldung.FreikommenMeldungKnotenTests.manager
    melde = meldung.FreikommenMeldungKnotenTests.melde
    feedback = meldung.FreikommenMeldungKnotenTests.feedback
    fahrt = meldung.FreikommenMeldungKnotenTests.fahrt

    def setUp(self):
        self.setUp_vorlage()
        self.uhr = standort.Uhr()
        patcher = mock.patch.object(time, 'monotonic', self.uhr)
        patcher.start()
        self.addCleanup(patcher.stop)

    def manager(self, abbruch=True, **overrides):
        params = dict(meldung.SCHALTER, freikommen_abbruch=abbruch)
        params.update(overrides)
        return self.manager_vorlage(schalter=False, **params)

    def takt(self, manager, sekunden=0.2, stand_neu=None):
        self.uhr.jetzt += sekunden
        # Semantik, Lage und Bericht frisch: nur der Stand des Freikommens
        # altert, wenn der Test es will
        manager._on_semantic_map_status(
            self.String(data=attrappen.semantic_status_json()))
        manager._on_localization_ready(self.Bool(data=True))
        manager._on_localization_report(
            self.String(data=json.dumps(standort.LOKALISIERT)))
        if stand_neu is not None:
            self.melde(manager, stand_neu)
        manager._timer_tick()

    def zurueck(self, manager):
        handle = self.fahrt(manager, vorher=stand())
        self.melde(manager, stand('prueft', 1))
        self.melde(manager, stand('faehrt_zurueck', 1, n_fahrt=1))
        return handle

    def letzter(self, manager):
        return attrappen.statuses(manager)[-1]

    # ------------------------------------------------------------------
    def test_parameter_nur_mit_meldungen(self):
        manager = attrappen.make_manager(**dict(
            attrappen.REAL_ROOM, report_localization_state=True))
        self.assertNotIn('freikommen_abbruch', manager._test_parameters)
        manager = attrappen.make_manager(**dict(attrappen.REAL_ROOM, **meldung.SCHALTER))
        self.assertIs(manager.freikommen_abbruch, False)
        with self.assertRaisesRegex(ValueError, 'freikommen_abbruch'):
            attrappen.make_manager(**dict(
                attrappen.REAL_ROOM, freikommen_abbruch='ja', **meldung.SCHALTER))

    def test_knoten_schweigt_2_1_s_abbruch(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        self.takt(manager, 1.9)
        self.assertEqual(handle.cancel_calls, 0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        self.takt(manager, 0.2)
        self.assertEqual(handle.cancel_calls, 1)
        self.assertTrue(manager._cancel_requested)
        self.assertEqual(manager.phase, 'abbruch_angefordert')
        self.assertEqual(manager.message, HAENGT_LAUFEND)
        self.assertFalse(attrappen.gate_allows_room_motion(self.letzter(manager)))
        self.assertTrue(self.letzter(manager)['cancel_pending'])
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual((manager.state, manager.message), ('canceled', HAENGT_ENDE))
        self.assertIn('freikommen_haengt', {e['event'] for e in manager.history})

    def test_anfrage_ueber_20_s_bei_frischem_stand_abbruch(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        # 0,25 s ist binaer genau: 80 Schritte sind genau 20,0 s
        for _ in range(79):                       # 19,75 s, Stand frisch
            self.takt(manager, 0.25, stand('faehrt_zurueck', 1, n_fahrt=1))
        self.assertEqual(handle.cancel_calls, 0)
        self.takt(manager, 0.25, stand('faehrt_zurueck', 1, n_fahrt=1))  # 20,0
        self.assertEqual(handle.cancel_calls, 0)
        self.takt(manager, 0.25, stand('haelt_an', 1, n_fahrt=1))        # 20,25
        self.assertEqual(handle.cancel_calls, 1)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, HAENGT_ENDE)

    def test_neue_anfrage_beginnt_neu_zu_zaehlen(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        for _ in range(60):                       # 12 s
            self.takt(manager, 0.2, stand('faehrt_zurueck', 1, n_fahrt=1))
        self.melde(manager, stand('fertig', 1, 'zurueckgesetzt', n_fahrt=1))
        for _ in range(60):                       # weitere 12 s, neue Anfrage
            self.takt(manager, 0.2, stand('faehrt_zurueck', 2, n_fahrt=2))
        self.assertEqual(handle.cancel_calls, 0)

    def test_ruhender_knoten_alt_kein_abbruch(self):
        for daten in (stand('fertig', 1, 'keine_spur'), stand('bereit', 1)):
            manager = self.manager()
            handle = self.fahrt(manager, vorher=stand())
            self.melde(manager, stand('prueft', 1))
            self.melde(manager, daten)
            self.takt(manager, 30.0)
            self.assertEqual(handle.cancel_calls, 0)
            self.assertFalse(manager._cancel_requested)

    def test_laufender_stand_der_vorigen_fahrt_kein_abbruch(self):
        manager = self.manager()
        alt = stand('faehrt_zurueck', 4, n_fahrt=1)   # Knoten starb damals
        handle = self.fahrt(manager, vorher=alt)
        self.takt(manager, 5.0)
        self.assertEqual(handle.cancel_calls, 0)

    def test_ohne_freikommen_abbruch_nur_der_text(self):
        manager = self.manager(abbruch=False)
        handle = self.zurueck(manager)
        self.takt(manager, 2.1)
        self.takt(manager, 20.0)
        self.assertEqual(handle.cancel_calls, 0)
        self.assertFalse(manager._cancel_requested)
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        self.assertEqual(manager.message, 'Zurücksetzen antwortet nicht. Amadeus steht.')

    def test_einmal_je_fahrt(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        self.takt(manager, 2.1)
        self.assertEqual(handle.cancel_calls, 1)
        # Nav2 lehnt den Abbruch ab: kein zweiter vom Waechter
        self.answer_cancel(handle, accepted=False)
        self.takt(manager, 0.2)
        self.takt(manager, 0.2)
        self.assertEqual(handle.cancel_calls, 1)

    def test_notaus_geht_vor(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        manager._on_estop(self.Bool(data=True))
        self.assertEqual(handle.cancel_calls, 1)
        self.takt(manager, 2.5)
        self.assertEqual(handle.cancel_calls, 1)
        self.assertEqual(manager.message, attrappen.ESTOP_CANCEL_WAIT)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, attrappen.ESTOP_ENDED)

    def test_notaus_mit_abgelehntem_abbruch_waechter_bleibt_still(self):
        """Den Abbruch nach einem NOT-AUS fordert nur ein neuer NOT-AUS erneut
        an (K-6b); auch der Waechter fordert dann keinen weiteren an."""
        manager = self.manager()
        handle = self.zurueck(manager)
        manager._on_estop(self.Bool(data=True))
        self.assertEqual(handle.cancel_calls, 1)
        self.answer_cancel(handle, accepted=False)
        self.assertFalse(manager._cancel_requested)
        self.takt(manager, 2.5)
        self.takt(manager, 0.2)
        self.assertEqual(handle.cancel_calls, 1)
        self.assertNotIn('freikommen_haengt', {e['event'] for e in manager.history})

    def test_notaus_nach_dem_waechter_behaelt_vorsatz(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        self.takt(manager, 2.1)
        self.assertEqual(handle.cancel_calls, 1)
        manager._on_estop(self.Bool(data=True))
        self.assertEqual(manager.message, attrappen.ESTOP_CANCEL_WAIT)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, attrappen.ESTOP_ENDED)

    def test_abbruch_aus_der_app_ohne_vermerk_wie_heute(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        manager._on_command(self.String(data=json.dumps({'type': 'cancel'})))
        self.takt(manager, 2.5)
        self.assertEqual(handle.cancel_calls, 1)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, 'Raumfahrt abgebrochen.')

    def test_lage_geht_vor(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        manager._on_localization_report(self.String(data=json.dumps(standort.VERLOREN)))
        manager._on_localization_ready(self.Bool(data=False))
        manager._timer_tick()
        self.uhr.jetzt += manager.localization_loss_grace_s + 0.1
        manager._on_localization_report(self.String(data=json.dumps(standort.VERLOREN)))
        manager._on_localization_ready(self.Bool(data=False))
        manager._timer_tick()
        self.assertEqual(manager.phase, 'lokalisierung_verloren')
        self.assertEqual(handle.cancel_calls, 1)
        self.uhr.jetzt += 2.5
        manager._timer_tick()
        self.assertEqual(handle.cancel_calls, 1)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, standort.E_VERLOREN)

    def test_ergebnis_aborted_nach_dem_waechter(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        self.takt(manager, 2.1)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual((manager.state, manager.message), ('failed', HAENGT_ENDE))

    def test_naechste_fahrt_ohne_vermerk(self):
        manager = self.manager()
        handle = self.zurueck(manager)
        self.takt(manager, 2.1)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.melde(manager, stand('bereit', 1, start='s2'))
        handle = self.fahrt(manager)
        manager._on_command(self.String(data=json.dumps({'type': 'cancel'})))
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, 'Raumfahrt abgebrochen.')


if __name__ == '__main__':
    unittest.main()

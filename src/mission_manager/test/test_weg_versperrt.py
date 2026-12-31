"""Umfahren Schritt a (docs/handkartierung/KONZEPT.md 10.11): „Weg versperrt“.

Der Baum der Raumfahrt (navigate_to_pose_raumfahrt.xml) wartet im Stand und
plant neu, wenn Amadeus nicht weiterkommt; Nav2 zaehlt jedes Warten in
number_of_recoveries. Der mission_manager meldet das in der App als Text.
Die Phase bleibt fahre_zum_raum, sonst sperrte das Fahrtor die Weiterfahrt
nach dem Warten (AUTHORIZED_PHASES in cmd_vel_mission_gate).

Gleiche Attrappen ohne ROS-Graph wie test_notaus_beendet_raumfahrt.py.
"""

import importlib.util
from pathlib import Path
import time
import unittest
from unittest import mock


_HIER = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    'notaus_attrappen', _HIER / 'test_notaus_beendet_raumfahrt.py')
attrappen = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(attrappen)

_VORLAGE = attrappen.NotausBeendetRaumfahrtTests
NOCH_2 = 'Noch 2.00 m bis zum Raumziel.'
NAV2_FEHLER = 'Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).'


class Uhr:
    """Ersatz fuer time.monotonic, nur waehrend eines Tests."""

    def __init__(self, start=1000.0):
        self.jetzt = start

    def __call__(self):
        return self.jetzt


@unittest.skipUnless(attrappen.ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class WegVersperrtTests(unittest.TestCase):
    setUp = _VORLAGE.setUp
    ready_manager = _VORLAGE.ready_manager
    command = _VORLAGE.command
    estop = _VORLAGE.estop
    accept = _VORLAGE.accept
    finish_goal = _VORLAGE.finish_goal

    def _feedback_roh(self, manager, remaining, recoveries=0):
        request = manager.navigation_client.sent[-1]
        msg = self.NavigateToPose.Feedback()
        msg.distance_remaining = remaining
        msg.number_of_recoveries = recoveries
        request.feedback_callback(attrappen.SimpleNamespace(feedback=msg))

    def last(self, manager):
        return attrappen.statuses(manager)[-1]

    def drive(self, manager, basis=1):
        """Fahrt starten; erste Rückmeldung mit dem Grundstand (das Leeren der
        globalen Kostenkarte zu Beginn zählt Nav2 als Recovery)."""
        self.command(manager, attrappen.GO_TO_ROOM)
        handle = self.accept(manager)
        self.basis = basis
        self.feedback(manager, 2.5, recoveries=0)
        return handle

    def feedback(self, manager, remaining, recoveries=0):
        """recoveries: Warten des Baums; gesendet wird Grundstand + recoveries."""
        self._feedback_roh(manager, remaining, getattr(self, 'basis', 0) + recoveries)

    def setUp_clock(self):
        uhr = Uhr()
        patcher = mock.patch.object(time, 'monotonic', uhr)
        patcher.start()
        self.addCleanup(patcher.stop)
        return uhr

    # ------------------------------------------------------------------
    def test_meldungen_sind_feste_saetze(self):
        m = self.module
        self.assertEqual(
            m.room_blocked_message(2),
            'Weg versperrt (2. Mal): Amadeus wartet kurz und plant neu.')
        self.assertEqual(
            m.room_blocked_failure(5, 6),
            'Weg versperrt: Amadeus kam nach 5-mal Warten und Neuplanen nicht '
            'zum Raumziel (Action-Status 6). Hindernis wegraeumen oder ein '
            'anderes Fahrziel waehlen.')
        self.assertGreater(m.ROOM_BLOCKED_MESSAGE_S, 3.0)   # laenger als Wait

    def test_ohne_warten_wie_bisher(self):
        self.setUp_clock()
        manager = self.ready_manager()
        self.drive(manager)
        self.feedback(manager, 2.0)
        status = self.last(manager)
        self.assertEqual(status['phase'], 'fahre_zum_raum')
        self.assertEqual(status['message'], NOCH_2)

    def test_warten_meldet_weg_versperrt_und_fahrtor_bleibt_offen(self):
        self.setUp_clock()
        manager = self.ready_manager()
        self.drive(manager)
        self.feedback(manager, 2.0)
        self.feedback(manager, 2.0, recoveries=1)
        status = self.last(manager)
        self.assertEqual(status['state'], 'running')
        self.assertEqual(status['phase'], 'fahre_zum_raum')
        self.assertEqual(status['message'], self.module.room_blocked_message(1))
        self.assertTrue(attrappen.gate_allows_room_motion(status))

    def test_meldung_endet_nach_der_frist(self):
        uhr = self.setUp_clock()
        manager = self.ready_manager()
        self.drive(manager)
        self.feedback(manager, 2.0, recoveries=1)
        uhr.jetzt += self.module.ROOM_BLOCKED_MESSAGE_S - 0.1
        self.feedback(manager, 1.9, recoveries=1)
        self.assertEqual(self.last(manager)['message'],
                         self.module.room_blocked_message(1))
        uhr.jetzt += 0.2
        self.feedback(manager, 1.8, recoveries=1)
        self.assertEqual(self.last(manager)['message'],
                         'Noch 1.80 m bis zum Raumziel.')
        # Ein weiteres Warten meldet sich wieder, mit neuer Zahl
        self.feedback(manager, 1.8, recoveries=2)
        self.assertEqual(self.last(manager)['message'],
                         self.module.room_blocked_message(2))

    def test_fehlschlag_nach_warten_heisst_weg_versperrt(self):
        self.setUp_clock()
        manager = self.ready_manager()
        handle = self.drive(manager)
        self.feedback(manager, 2.0, recoveries=4)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        status = self.last(manager)
        self.assertEqual(status['state'], 'failed')
        self.assertEqual(status['phase'], 'fehler')
        self.assertEqual(status['message'],
                         self.module.room_blocked_failure(4, 6))

    def test_fehlschlag_ohne_warten_wie_bisher(self):
        self.setUp_clock()
        manager = self.ready_manager()
        handle = self.drive(manager)
        self.feedback(manager, 2.0)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(self.last(manager)['message'], NAV2_FEHLER)

    def test_ankunft_nach_warten_wie_bisher(self):
        self.setUp_clock()
        manager = self.ready_manager()
        handle = self.drive(manager)
        self.feedback(manager, 2.0, recoveries=2)
        self.finish_goal(handle, self.GoalStatus.STATUS_SUCCEEDED)
        status = self.last(manager)
        self.assertEqual(status['state'], 'success')
        self.assertEqual(status['message'], 'Raumziel erreicht.')

    def test_grundstand_der_ersten_rueckmeldung_zaehlt_nicht(self):
        """Das Leeren zu Beginn (number_of_recoveries 1 ab der ersten Rückmeldung)
        meldet kein „Weg versperrt“ und macht aus einem Fehlschlag keines."""
        self.setUp_clock()
        manager = self.ready_manager()
        handle = self.drive(manager, basis=1)
        self.feedback(manager, 2.0)
        self.assertEqual(self.last(manager)['message'], NOCH_2)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(self.last(manager)['message'], NAV2_FEHLER)
        # ohne Leeren (Grundstand 0) zählt weiter jedes Warten
        handle = self.drive(manager, basis=0)
        self.feedback(manager, 2.0, recoveries=1)
        self.assertEqual(self.last(manager)['message'], self.module.room_blocked_message(1))

    def test_naechste_fahrt_zaehlt_neu(self):
        self.setUp_clock()
        manager = self.ready_manager()
        handle = self.drive(manager)
        self.feedback(manager, 2.0, recoveries=3)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        handle = self.drive(manager)
        self.feedback(manager, 2.0)
        self.assertEqual(self.last(manager)['message'], NOCH_2)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(self.last(manager)['message'], NAV2_FEHLER)

    def test_notaus_beim_warten_bleibt_notaus(self):
        self.setUp_clock()
        manager = self.ready_manager(estop=False)
        handle = self.drive(manager)
        self.feedback(manager, 2.0, recoveries=1)
        self.estop(manager, True)
        status = self.last(manager)
        self.assertFalse(attrappen.gate_allows_room_motion(status))
        # Nach dem NOT-AUS setzt Feedback die Fahrphase nie wieder
        self.feedback(manager, 2.0, recoveries=2)
        self.assertFalse(attrappen.gate_allows_room_motion(self.last(manager)))
        self.assertNotIn('Weg versperrt (2. Mal)', self.last(manager)['message'])
        del handle


if __name__ == '__main__':
    unittest.main()

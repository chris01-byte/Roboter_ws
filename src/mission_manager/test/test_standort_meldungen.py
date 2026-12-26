"""Paket Wiederfinden, Commit 12: Standortzustand melden (Entwurf 2.9).

Mit report_localization_state:=true (Stufe pruefen) liest der
mission_manager den Status des localization_guard, meldet Verlust, Suche,
Umsehen, "nicht pruefbar" und "braucht Hilfe" als Klartext im Feld message
(Entscheidung 3.10), beendet eine wegen fehlender Freigabe abgebrochene
Raumfahrt mit dem Grund des Waechters und nimmt eine neue Raumfahrt nur bei
frisch und streng bestaetigter Lage an. Ein NOT-AUS behaelt immer seinen
Text. Die neue Bedingung kann nur verweigern, nie erlauben. Mit Vorgabe
false bleibt alles wie heute (Referenz aus Commit 1).

Zusatz bewegung_scharf des Waechters (unbidden_motion_loss, Commit 21):
Ein Verlust durch Bewegung ohne Fahrbefehl heisst ehrlich "ohne Fahrbefehl
bewegt" (mit Stufe suchen: "sucht sich neu"), nicht "Der Laser passt nicht
mehr zur Karte"; ein NOT-AUS behaelt auch dann seinen Text.

Gleiche Attrappen ohne ROS-Graph wie test_notaus_beendet_raumfahrt.py; der
Abschnitt "Vertrag mit dem echten Waechter" baut den localization_guard aus
dem Quellbaum lokal in einer Testdomaene (ohne spin). Alle Daten sind
erfunden.
"""

import importlib.util
import itertools
import json
from pathlib import Path
import re
import sys
import time
import unittest
from unittest import mock


_HIER = Path(__file__).resolve().parent
_SRC = _HIER.parents[1]
_NAV_PAKET = _SRC / 'robot_navigation'
_NAV_WAECHTER_TEST = _NAV_PAKET / 'test' / 'test_localization_guard_node.py'
_POLICY_QUELLE = _HIER.parent / 'mission_manager' / 'execution_policy.py'
_KNOTEN_QUELLE = _HIER.parent / 'mission_manager' / 'mission_manager_node.py'


def _laden(name, pfad):
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


attrappen = _laden('notaus_attrappen_standort',
                   _HIER / 'test_notaus_beendet_raumfahrt.py')
referenz = _laden('referenz_missionsdienst_standort',
                  _HIER / 'test_referenz_stand_missionsdienst.py')

from mission_manager import execution_policy as P  # noqa: E402

GO_TO_ROOM = attrappen.GO_TO_ROOM
ESTOP_ENDED = attrappen.ESTOP_ENDED
ESTOP_CANCEL_WAIT = attrappen.ESTOP_CANCEL_WAIT
SCHALTER = {'report_localization_state': True}
STATUS_THEMA = '/localization/status_json'
ABBRUCH_HEUTE = (
    'Lokalisierungsfreigabe fehlt oder ist anhaltend veraltet; '
    'Nav2-Abbruch angefordert.')
LOKALISIERUNG_HEUTE = (
    'Reale Raumfahrt gesperrt: globale Lokalisierung fehlt oder ist veraltet')
NAV2_FEHLER = 'Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).'

# Gruende, wie der Waechter sie meldet (localization_contract,
# localization_guard).
G_VERLOREN = 'Laser passt nicht mehr zur Karte: Standort verloren'
G_UNBESTAETIGT = 'Standort seit 0.30 m nicht mehr streng bestaetigt: Neues im Blick'
G_VERDECKT = 'Standort nicht pruefbar: Sicht verdeckt'
G_VERALTET = 'Laufende Lagepruefung fehlt oder ist veraltet'
G_SCAN = 'Normalisierter LiDAR-Scan fehlt oder ist veraltet'
G_START = 'Globale AMCL-Initialisierung ist nicht abgeschlossen (scan_matching)'

# Texte aus Entwurf 2.9 (Entscheidung 3.10), hier unabhaengig vom Quelltext
# abgeschrieben.
T_VERLOREN_OHNE_SUCHE = (
    'Standort verloren: Der Laser passt nicht mehr zur Karte. '
    'Start beenden und neu starten.')
T_VERDECKT = (
    'Standort nicht prüfbar: Der Laser sieht fast nur Neues. Amadeus wartet.')
T_WIEDERGEFUNDEN = 'Standort wiedergefunden. Fahrt neu beauftragen.'
T_GESTUETZT = 'Standort nur gestützt: etwas Neues verdeckt die Sicht.'
T_UNBEKANNT = 'Standort unbekannt: keine Meldung des Wächters.'
# Entscheidung 12.12.2026 (KONZEPT 10.17): bei "braucht Hilfe" schieben und
# dabei drehen, er sucht von selbst neu; Neustart nur als Rueckfall.
T_HILFE = (
    'Amadeus findet seinen Standort nicht und braucht Hilfe: an eine freie '
    'Stelle schieben (etwa in die Mitte des Raums) und dabei etwas drehen, '
    'dann sucht er von selbst neu. Sucht er nicht neu: Start beenden und neu '
    'starten.')
E_VERLOREN = 'Raumfahrt beendet: Standort verloren.'
# Gegenpruefung (Neues im Blick, Entscheidung 3.12 a): nicht "verloren".
T_UNBESTAETIGT_OHNE_SUCHE = (
    'Standort nicht mehr bestätigt: Neues im Blick, der Laser widerspricht '
    'der Karte nicht. Start beenden und neu starten.')
T_SUCHE_UNBESTAETIGT = (
    'Standort nicht mehr bestätigt (Neues im Blick). Amadeus sucht sich neu')
E_UNBESTAETIGT = (
    'Raumfahrt beendet: Standort nicht mehr bestätigt (Neues im Blick).')
# Gegenpruefung (Erststart): erster Suchauftrag des Starts gescheitert.
T_SUCHE_START = 'Standort beim Start noch nicht gefunden. Amadeus sucht'
E_VERDECKT = 'Raumfahrt beendet: Standort nicht prüfbar (Sicht verdeckt).'
# Zusatz bewegung_scharf (unbidden_motion_loss des Waechters): ehrlich, warum.
G_OHNE_BEFEHL = 'Amadeus wurde ohne Fahrbefehl bewegt: Standort verloren'
T_OHNE_BEFEHL_OHNE_SUCHE = (
    'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt. '
    'Start beenden und neu starten.')
T_SUCHE_OHNE_BEFEHL = (
    'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt. Amadeus sucht '
    'sich neu')
E_OHNE_BEFEHL = (
    'Raumfahrt beendet: Standort verloren, Amadeus wurde ohne Fahrbefehl '
    'bewegt.')
E_OHNE_BEFEHL_SUCHE = (
    'Raumfahrt beendet: Standort verloren, Amadeus wurde ohne Fahrbefehl '
    'bewegt; er sucht sich neu.')
E_AUSGEFALLEN = 'Raumfahrt beendet: Lageprüfung ausgefallen.'


_URTEIL_WIE_ART = object()


def bericht(phase, *, kind=None, loss_kind=None, loss_reason=None,
            reasons=None, relocalization=None, verdict=_URTEIL_WIE_ART,
            newest=_URTEIL_WIE_ART, **extra):
    """Status des Waechters in der Form von localization_guard._tick.

    ``verdict``: Urteil der juengsten gewerteten Probe (pose_check.verdict);
    ohne Angabe wie die Art, soweit sie ein Urteil ist. ``newest``: Urteil
    der juengsten Probe ueberhaupt (pose_check.newest_verdict, auch
    skipped); ohne Angabe wie ``verdict``."""
    ready = phase == 'localized'
    if verdict is _URTEIL_WIE_ART:
        verdict = kind if kind in (
            'confirmed', 'supported', 'occluded', 'refuted') else None
    if newest is _URTEIL_WIE_ART:
        newest = verdict
    if loss_kind is None:
        loss_kind = 'none' if ready else 'other'
    if reasons is None:
        reasons = [] if ready else [loss_reason or G_SCAN]
    payload = {
        'schema_version': 1,
        'ready': ready,
        'state': 'localized' if ready else 'converging',
        'reasons': reasons,
        'map_fingerprint': 'a' * 64,
        'global_initialization': 'completed',
        'phase': phase,
        'loss': {'kind': loss_kind, 'reason': loss_reason},
        'pose_check': {'kind': kind, 'reason': None, 'lost': phase == 'lost',
                       'verdict': verdict, 'newest_verdict': newest},
        'continuity': {'epoch': None, 'started': None, 'ended_reason': None},
        'time': 1.8e9,
    }
    if relocalization is not None:
        payload['relocalization'] = relocalization
    payload.update(extra)
    return payload


LOKALISIERT = bericht('localized', kind='confirmed')
GESTUETZT = bericht('localized', kind='supported')
VERLOREN = bericht('lost', kind='refuted', loss_kind='refuted',
                   loss_reason=G_VERLOREN)
UNBESTAETIGT = bericht('lost', kind='unconfirmed', loss_kind='unconfirmed',
                       loss_reason=G_UNBESTAETIGT)
VERDECKT = bericht('occluded', kind='occluded', loss_kind='occluded',
                   loss_reason=G_VERDECKT)
VERALTET = bericht('unchecked', kind='stale', loss_kind='stale',
                   loss_reason=G_VERALTET)
ANDERER_GRUND = bericht('unchecked', loss_kind='other', loss_reason=G_SCAN)
START = bericht('start', loss_kind='other', loss_reason=G_START)
STUFE_B = {'failed_orders': 1, 'orders_max': 4, 'look_around_step': 1,
           'look_around_steps': 3}
ALLE_BERICHTE = {
    'lokalisiert': LOKALISIERT, 'gestuetzt': GESTUETZT, 'verloren': VERLOREN,
    'unbestaetigt': UNBESTAETIGT, 'verdeckt': VERDECKT, 'veraltet': VERALTET,
    'anderer_grund': ANDERER_GRUND, 'start': START,
    'suche': bericht('searching', loss_kind='refuted', loss_reason=G_VERLOREN,
                     relocalization=STUFE_B),
    'hilfe': bericht('needs_help', loss_kind='refuted', loss_reason=G_VERLOREN,
                     relocalization=dict(STUFE_B, help_text='keine eindeutige Stelle')),
}


def lesen(payload):
    return P.decode_localization_report(json.dumps(payload))


class Uhr:
    """Ersatz fuer time.monotonic, nur waehrend eines Tests."""

    def __init__(self, start=1000.0):
        self.jetzt = start

    def __call__(self):
        return self.jetzt


# ---------------------------------------------------------------------------
# ROS-frei: Dekodierer, Texte, Endtexte, Annahme
# ---------------------------------------------------------------------------
class StandortTexteTests(unittest.TestCase):
    def test_texte_woertlich_wie_im_entwurf(self):
        self.assertEqual(P.LOCALIZATION_TEXT_LOST_NO_SEARCH, T_VERLOREN_OHNE_SUCHE)
        self.assertEqual(P.LOCALIZATION_TEXT_OCCLUDED, T_VERDECKT)
        self.assertEqual(P.LOCALIZATION_TEXT_RECOVERED, T_WIEDERGEFUNDEN)
        self.assertEqual(P.LOCALIZATION_TEXT_SUPPORTED, T_GESTUETZT)
        self.assertEqual(P.LOCALIZATION_TEXT_UNKNOWN, T_UNBEKANNT)
        self.assertEqual(P.LOCALIZATION_TEXT_NEEDS_HELP, T_HILFE)
        self.assertEqual(P.LOSS_END_LOST, E_VERLOREN)
        self.assertEqual(P.LOSS_END_OCCLUDED, E_VERDECKT)
        self.assertEqual(P.LOSS_END_STALE, E_AUSGEFALLEN)
        self.assertEqual(P.ORDER_REJECT_PREFIX, 'Raumfahrt gesperrt: ')
        self.assertEqual(
            P.LOCALIZATION_TEXT_UNCONFIRMED_NO_SEARCH, T_UNBESTAETIGT_OHNE_SUCHE)
        self.assertEqual(
            P.LOCALIZATION_TEXT_SEARCHING_UNCONFIRMED, T_SUCHE_UNBESTAETIGT)
        self.assertEqual(P.LOSS_END_UNCONFIRMED, E_UNBESTAETIGT)
        self.assertEqual(P.LOCALIZATION_TEXT_SEARCHING_START, T_SUCHE_START)

    def test_hilfe_raet_wie_agents_und_pruefwerkzeug(self):
        """Entscheidung 12.12.2026 (KONZEPT 10.17): Bei "braucht Hilfe" (nur
        Stufe suchen) darf Amadeus bei laufendem Start geschoben werden; der
        Waechter sucht nach Bewegung ohne Befehl selbst neu. Die Odometrie
        sieht beim Schieben nur die Drehung, darum "dabei etwas drehen" und
        der Neustart als Rueckfall. App, AGENTS.md und Pruefwerkzeug raten
        dasselbe (vorher Gegenpruefung D2: erst Start beenden)."""
        text = P.LOCALIZATION_TEXT_NEEDS_HELP
        self.assertIn('schieben', text)
        self.assertIn('dabei etwas drehen', text)
        self.assertIn('von selbst neu', text)
        # Schieben zuerst, der Neustart nur als Rueckfall danach.
        self.assertLess(text.index('schieben'), text.index('Start beenden'))
        self.assertIn('Sucht er nicht neu: Start beenden und neu starten', text)
        agents = (_SRC.parent / 'AGENTS.md').read_text(encoding='utf-8')
        # Die Regel bleibt, die Ausnahme gilt nur fuer "braucht Hilfe".
        self.assertIn('Amadeus bei laufendem Start nicht von Hand versetzen', agents)
        self.assertIn('Ausnahme (Entscheidung 12.12.2026, KONZEPT 10.17)', agents)
        werkzeug = (_SRC.parent / 'tools' / 'kartierung'
                    / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        self.assertIn("WIEDERFINDEN_HILFE_RAT = 'der Wächter braucht Hilfe (Stufe "
                      "suchen): ' + WIEDERFINDEN_SCHIEBEN_RAT", werkzeug)
        self.assertIn("'die Mitte des Raums) und dabei etwas drehen, der Wächter "
                      "sucht dann '", werkzeug)

    def test_texte_stehen_woertlich_im_quelltext(self):
        # Lehre aus K-6k: Was ein Auftrag mit grep sucht, steht so im Code.
        quelle = _POLICY_QUELLE.read_text(encoding='utf-8')
        for text in (
                'Standort verloren: Der Laser passt nicht mehr zur Karte. ',
                'Start beenden und neu starten.',
                "'Standort verloren. Amadeus sucht sich neu'",
                'Standort nicht prüfbar: Der Laser sieht fast nur Neues. '
                'Amadeus wartet.',
                'Standort nicht prüfbar: Etwas Neues steht dicht vor dem Laser. ',
                "'Standort nicht bestätigt: '",
                "'Amadeus sieht sich um: dreht auf der Stelle'",
                '(Suche {current} von {orders_max})',
                '(Schritt {step} von {steps})',
                'Amadeus findet seinen Standort nicht und braucht Hilfe: an eine '
                'freie ',
                'dann sucht er von selbst neu. Sucht er nicht neu: Start beenden '
                'und neu ',
                "'Standort wiedergefunden. Fahrt neu beauftragen.'",
                'Standort nur gestützt: etwas Neues verdeckt die Sicht.',
                "'Standort unbekannt: keine Meldung des Wächters.'",
                "'Raumfahrt beendet: Standort verloren.'",
                'Standort nicht mehr bestätigt: Neues im Blick, der Laser '
                'widerspricht ',
                "'Standort nicht mehr bestätigt (Neues im Blick). Amadeus "
                "sucht sich neu'",
                "'Raumfahrt beendet: Standort nicht mehr bestätigt (Neues im "
                "Blick).'",
                "'Standort beim Start noch nicht gefunden. Amadeus sucht'",
                "'Raumfahrt beendet: Standort nicht prüfbar (Sicht verdeckt).'",
                "'Raumfahrt beendet: Lageprüfung ausgefallen.'",
                "'Raumfahrt beendet: Standortfreigabe fehlt ('",
                "'Raumfahrt gesperrt: '"):
            self.assertIn(text, quelle)
        knoten = _KNOTEN_QUELLE.read_text(encoding='utf-8')
        for text in (
                "'Standortzustand des Waechters wird gemeldet: neue Raumfahrt "
                "nur bei '",
                "LOCALIZATION_STATE_LOG = 'Standortzustand des Waechters'",
                "'Raumfahrt wird wegen fehlender Standortfreigabe abgebrochen'"):
            self.assertIn(text, knoten)

    def test_text_je_zustand(self):
        faelle = {
            'verloren': T_VERLOREN_OHNE_SUCHE,
            'unbestaetigt': T_UNBESTAETIGT_OHNE_SUCHE,
            'verdeckt': T_VERDECKT,
            'veraltet': f'Standort nicht bestätigt: {G_VERALTET}',
            'anderer_grund': f'Standort nicht bestätigt: {G_SCAN}',
            'start': f'Standort nicht bestätigt: {G_START}',
            'gestuetzt': T_GESTUETZT,
            'lokalisiert': None,
            'suche': 'Standort verloren. Amadeus sucht sich neu (Suche 2 von 4).',
            'hilfe': f'{T_HILFE} Grund: keine eindeutige Stelle.',
        }
        for name, soll in faelle.items():
            with self.subTest(zustand=name):
                self.assertEqual(
                    P.localization_user_text(
                        lesen(ALLE_BERICHTE[name]), fresh=True), soll)

    def test_text_der_stufen_b_und_c(self):
        def text(phase, block=STUFE_B, **extra):
            return P.localization_user_text(
                lesen(bericht(phase, loss_kind='refuted',
                              loss_reason=G_VERLOREN, relocalization=block,
                              **extra)),
                fresh=True)
        suche = 'Standort verloren. Amadeus sucht sich neu'
        self.assertEqual(text('lost'), f'{suche} (Suche 2 von 4).')
        self.assertEqual(text('pausing'), f'{suche} (Suche 2 von 4).')
        self.assertEqual(
            text('searching', dict(STUFE_B, failed_orders=0, orders_max=2)),
            f'{suche} (Suche 1 von 2).')
        # Nach der letzten Suche nie "Suche 5 von 4".
        self.assertEqual(
            text('pausing', dict(STUFE_B, failed_orders=4)),
            f'{suche} (Suche 4 von 4).')
        self.assertEqual(
            text('looking_around'),
            'Amadeus sieht sich um: dreht auf der Stelle (Schritt 1 von 3).')
        self.assertEqual(
            text('looking_around', dict(STUFE_B, look_around_steps=None)),
            'Amadeus sieht sich um: dreht auf der Stelle (Schritt 1).')
        for grund in ('Drehbereich nicht frei',
                      'Bereich hinter Amadeus nicht einsehbar',
                      'keine eindeutige Stelle', 'Drehen blockiert',
                      'Drehbudget verbraucht'):
            with self.subTest(grund=grund):
                self.assertEqual(
                    text('needs_help', dict(STUFE_B, help_text=grund)),
                    f'{T_HILFE} Grund: {grund}.')
        self.assertEqual(text('needs_help'), T_HILFE)
        # Entscheidung 3.12 a: Etwas dicht vor dem Laser heisst nicht verloren.
        sicht = text('view_blocked')
        self.assertTrue(sicht.startswith('Standort nicht prüfbar: '))
        self.assertNotIn('verloren', sicht)
        # Ohne Stufe b gibt es keine Suche: der Text sagt "neu starten".
        self.assertEqual(text('lost', None), T_VERLOREN_OHNE_SUCHE)

    def test_beharrliche_suche_kuendigt_bewegung_an_und_gibt_nicht_auf(self):
        """KONZEPT 10.42: Nach jeder erfolglosen Suche bewegt sich Amadeus ein
        kleines Stueck von selbst. Das steht vorher in der App, und "braucht
        Hilfe" schickt niemanden mehr zum Neustart."""
        block = dict(STUFE_B, look_around_steps=6, orders_max=7,
                     persistent=True, step_follows=False)

        def text(phase, **aenderung):
            return P.localization_user_text(
                lesen(bericht(phase, loss_kind='refuted',
                              loss_reason=G_VERLOREN,
                              relocalization=dict(block, **aenderung))),
                fresh=True)
        self.assertEqual(
            text('pausing', step_follows=True),
            'Standort verloren. Amadeus sucht sich neu. Gleich dreht er sich '
            'oder fährt ein kurzes Stück vor, um sich umzusehen. Bitte etwas '
            'Platz lassen.')
        self.assertEqual(
            text('searching'),
            'Standort verloren. Amadeus sucht sich neu (Suche 2).')
        self.assertEqual(
            text('looking_around'),
            'Amadeus sieht sich um: dreht sich oder fährt ein kurzes Stück '
            'vor (Schritt 1 von 6).')
        hilfe = text('needs_help', help_text='keine eindeutige Stelle')
        self.assertTrue(hilfe.startswith(
            'Amadeus findet seinen Standort noch nicht. Er sucht von selbst '
            'weiter, etwa alle 30 Sekunden. '))
        self.assertTrue(hilfe.endswith('Grund: keine eindeutige Stelle.'))
        self.assertNotIn('neu starten', hilfe)
        # Ohne die beiden Felder bleibt alles wie bisher.
        self.assertEqual(
            text('searching', persistent=False),
            'Standort verloren. Amadeus sucht sich neu (Suche 2 von 7).')
        for name in ('persistent', 'step_follows'):
            with self.subTest(formfehler=name):
                self.assertIsNone(lesen(bericht(
                    'pausing', loss_kind='refuted',
                    relocalization=dict(block, **{name: 'ja'}))))

    def test_neues_im_blick_heisst_nie_verloren(self):
        """Gegenpruefung (Neues im Blick): Verlust "unconfirmed" heisst weder
        in Stufe pruefen noch in Stufe suchen "verloren" oder "Der Laser
        passt nicht mehr zur Karte" (Entscheidung 3.12 a); widerlegt schon."""
        def mit_ursache(phase, ursache, loss_kind=None):
            return lesen(bericht(
                phase, loss_kind=loss_kind or ursache, loss_reason='Grund',
                relocalization=dict(STUFE_B, failed_orders=0, orders_max=2,
                                    cause=ursache)))
        for phase in ('lost', 'searching', 'pausing'):
            with self.subTest(phase=phase):
                report = mit_ursache(phase, 'unconfirmed')
                self.assertEqual(
                    P.localization_user_text(report, fresh=True),
                    f'{T_SUCHE_UNBESTAETIGT} (Suche 1 von 2).')
                self.assertEqual(
                    P.localization_user_text(mit_ursache(phase, 'refuted'),
                                             fresh=True),
                    'Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).')
        report = lesen(UNBESTAETIGT)
        for text in (P.localization_user_text(report, fresh=True),
                     P.loss_end_message(report, fresh=True),
                     P.order_allowed(report, fresh=True)[1]):
            self.assertNotIn('verloren', text)
            self.assertNotIn('passt nicht mehr zur Karte', text)

    def test_neues_im_blick_nach_schieben_heisst_verloren(self):
        """Gegenpruefung der Nachbesserungen, Befund B: Spricht etwas fuer ein
        Versetzen (displacement_suspected: Bewegung ohne Befehl gemerkt oder
        Lage im Fall widerlegt), heisst ein Verlust "unconfirmed" in App und
        Endtext "verloren", nicht "Neues im Blick". Ohne Verdacht (false
        oder fehlend) bleibt "Neues im Blick"; ein falscher Typ ist ein
        Formfehler."""
        def mit_verdacht(phase, verdacht):
            block = dict(STUFE_B, failed_orders=0, orders_max=2,
                         cause='unconfirmed')
            if verdacht is not None:
                block['displacement_suspected'] = verdacht
            return lesen(bericht(phase, loss_kind='unconfirmed',
                                 loss_reason='Grund', relocalization=block))
        for phase in ('lost', 'searching', 'pausing'):
            with self.subTest(phase=phase):
                report = mit_verdacht(phase, True)
                self.assertEqual(
                    P.localization_user_text(report, fresh=True),
                    'Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).')
                self.assertEqual(P.loss_end_message(report, fresh=True),
                                 E_VERLOREN)
                for verdacht in (False, None):
                    report = mit_verdacht(phase, verdacht)
                    self.assertEqual(
                        P.localization_user_text(report, fresh=True),
                        f'{T_SUCHE_UNBESTAETIGT} (Suche 1 von 2).')
                    self.assertEqual(P.loss_end_message(report, fresh=True),
                                     E_UNBESTAETIGT)
        block = dict(STUFE_B, failed_orders=0, orders_max=2,
                     cause='unconfirmed', displacement_suspected='ja')
        self.assertIsNone(lesen(bericht('lost', loss_kind='unconfirmed',
                                        relocalization=block)))

    def test_erster_start_ist_kein_verlust(self):
        """Gegenpruefung (Erststart): Mit Stufe b scheitert der erste
        Suchauftrag des Starts. Kein "Standort verloren", und die spaetere
        Freigabe heisst nicht "wiedergefunden"."""
        def start(phase, gescheitert=1):
            return lesen(bericht(
                phase, loss_kind='other', loss_reason='Grund',
                relocalization=dict(STUFE_B, failed_orders=gescheitert,
                                    orders_max=2, cause='start')))
        for phase in ('pausing', 'lost', 'searching'):
            with self.subTest(phase=phase):
                report = start(phase)
                self.assertEqual(
                    P.localization_user_text(report, fresh=True),
                    f'{T_SUCHE_START} (Suche 2 von 2).')
                self.assertFalse(P.localization_loss_phase(report))
        self.assertFalse(P.localization_loss_phase(start('needs_help', 2)))
        # Ein echter Verlust (auch ohne Stufe b) zaehlt.
        self.assertTrue(P.localization_loss_phase(lesen(VERLOREN)))
        self.assertTrue(P.localization_loss_phase(lesen(ALLE_BERICHTE['suche'])))
        for name in ('lokalisiert', 'gestuetzt', 'verdeckt', 'veraltet', 'start'):
            self.assertFalse(P.localization_loss_phase(lesen(ALLE_BERICHTE[name])))
        self.assertFalse(P.localization_loss_phase(None))

    def test_erster_start_mit_echtem_ablauf(self):
        """Wie die Gegenprobe: echte RelocalizationPolicy, erster Auftrag
        erschoepft, zweiter findet; Texte des Missionsdienstes."""
        policy, = _robot_navigation_module('relocalization_policy')
        if policy is None:
            self.skipTest('robot_navigation (Quellbaum) nicht importierbar')
        ablauf = policy.RelocalizationPolicy()
        gesehen = False
        texte = []
        for zeit, ready, auftrag in ((0.0, False, 'running'),
                                     (1.0, False, 'exhausted'),
                                     (7.0, False, 'none'),
                                     (8.5, False, 'running'),
                                     (9.0, True, 'accepted')):
            out = ablauf.step(policy.PolicyInputs(
                now=zeit, ready=ready, order=auftrag, initial_start=True,
                odom_fresh=True, standing=True))
            report = lesen(bericht(
                out.phase, kind='confirmed' if ready else None,
                loss_kind='none' if ready else 'other',
                loss_reason=None if ready else out.reason,
                relocalization={
                    'failed_orders': out.failed_orders,
                    'orders_max': out.orders_max,
                    'look_around_step': out.look_around_step,
                    'help_text': None, 'cause': out.cause or None}))
            gesehen = gesehen or P.localization_loss_phase(report)
            texte.append(P.localization_user_text(
                report, fresh=True,
                recovered=report['phase'] == 'localized' and gesehen))
        self.assertIsNone(texte[-1])
        for text in texte[:-1]:
            self.assertNotIn('verloren', text)
        self.assertEqual(texte[1], f'{T_SUCHE_START} (Suche 2 von 2).')

    def test_wiedergefunden_nur_mit_vorangegangenem_verlust(self):
        report = lesen(LOKALISIERT)
        self.assertIsNone(P.localization_user_text(report, fresh=True))
        self.assertEqual(
            P.localization_user_text(report, fresh=True, recovered=True),
            T_WIEDERGEFUNDEN)
        # Nur gestuetzt geht vor (die Lage ist nicht streng bestaetigt).
        self.assertEqual(
            P.localization_user_text(lesen(GESTUETZT), fresh=True,
                                     recovered=True), T_GESTUETZT)

    def test_ohne_frischen_status_unbekannt(self):
        for report in (None, lesen(LOKALISIERT), lesen(VERLOREN)):
            with self.subTest(report=report and report['phase']):
                self.assertEqual(
                    P.localization_user_text(report, fresh=False), T_UNBEKANNT)
        self.assertEqual(P.localization_user_text(None, fresh=True), T_UNBEKANNT)

    def test_endtext_je_grund(self):
        faelle = {
            'verloren': E_VERLOREN,
            'unbestaetigt': E_UNBESTAETIGT,
            'verdeckt': E_VERDECKT,
            'veraltet': E_AUSGEFALLEN,
            'anderer_grund': f'Raumfahrt beendet: Standortfreigabe fehlt ({G_SCAN}).',
            'start': f'Raumfahrt beendet: Standortfreigabe fehlt ({G_START}).',
            'suche': E_VERLOREN,
        }
        for name, soll in faelle.items():
            with self.subTest(grund=name):
                self.assertEqual(
                    P.loss_end_message(lesen(ALLE_BERICHTE[name]), fresh=True),
                    soll)
        # Mit dem Zusatz bewegung_scharf, Stufe pruefen: ohne Fahrbefehl
        # bewegt (vor Commit 21 hier noch "Standort verloren." als Platzhalter).
        bewegt = bericht('lost', kind='unbidden', loss_kind='unbidden',
                         loss_reason=G_OHNE_BEFEHL)
        self.assertEqual(P.loss_end_message(lesen(bewegt), fresh=True),
                         E_OHNE_BEFEHL)
        fehlt = 'Raumfahrt beendet: Standortfreigabe fehlt (keine Meldung des Wächters).'
        self.assertEqual(P.loss_end_message(None, fresh=True), fehlt)
        self.assertEqual(
            P.loss_end_message(lesen(VERLOREN), fresh=False), fehlt)
        # Meldet der Waechter keinen Grund, gilt der des Missionsdienstes.
        ohne = lesen(bericht('localized', kind='confirmed'))
        self.assertEqual(
            P.loss_end_message(ohne, fresh=True, default_reason='Freigabe alt'),
            'Raumfahrt beendet: Standortfreigabe fehlt (Freigabe alt).')

    def test_endtext_nach_der_ursache_des_ablaufs(self):
        """Gegenpruefung W3: Verlust im Stand, der Ablauf startet im selben Takt
        den Suchauftrag; der Waechter meldet danach loss.kind other mit dem
        Grund des laufenden Auftrags. Der Endtext folgt der Ursache des Falls,
        nicht diesem technischen Grund."""
        technisch = 'Vollscan-Treffer gehoert nicht zur aktuellen Reset-Generation'
        def nach_ursache(phase, ursache):
            return P.loss_end_message(lesen(bericht(
                phase, loss_kind='other', loss_reason=technisch,
                relocalization=dict(STUFE_B, cause=ursache))), fresh=True)
        for phase in ('lost', 'view_blocked', 'searching', 'pausing',
                      'looking_around', 'needs_help'):
            with self.subTest(phase=phase):
                self.assertEqual(nach_ursache(phase, 'refuted'), E_VERLOREN)
                # Zusatz bewegung_scharf (vor Commit 21 als Platzhalter
                # E_VERLOREN): ehrlich, und Stufe b sucht neu.
                self.assertEqual(nach_ursache(phase, 'unbidden'),
                                 E_OHNE_BEFEHL_SUCHE)
                self.assertEqual(nach_ursache(phase, 'unconfirmed'), E_UNBESTAETIGT)
        # Ohne Verlust (erster Start, Lage nicht widerlegt) bleibt der Grund.
        for phase, ursache in (('searching', 'start'), ('start', 'start'),
                               ('unchecked', None), ('occluded', None)):
            with self.subTest(phase=phase, ursache=ursache):
                self.assertEqual(
                    nach_ursache(phase, ursache),
                    f'Raumfahrt beendet: Standortfreigabe fehlt ({technisch}).')

    def test_ohne_fahrbefehl_bewegt_texte_woertlich(self):
        self.assertEqual(P.LOCALIZATION_UNBIDDEN_KIND, 'unbidden')
        self.assertIn(P.LOCALIZATION_UNBIDDEN_KIND, P.LOCALIZATION_LOST_KINDS)
        self.assertEqual(P.LOCALIZATION_TEXT_UNBIDDEN_NO_SEARCH,
                         T_OHNE_BEFEHL_OHNE_SUCHE)
        self.assertEqual(P.LOCALIZATION_TEXT_SEARCHING_UNBIDDEN,
                         T_SUCHE_OHNE_BEFEHL)
        self.assertEqual(P.LOSS_END_UNBIDDEN, E_OHNE_BEFEHL)
        self.assertEqual(P.LOSS_END_UNBIDDEN_SEARCHING, E_OHNE_BEFEHL_SUCHE)
        quelle = _POLICY_QUELLE.read_text(encoding='utf-8')
        for text in ("'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt. '",
                     "'Raumfahrt beendet: Standort verloren, Amadeus wurde ohne "
                     "Fahrbefehl '"):
            self.assertIn(text, quelle)
        # Alle beginnen wie die uebrigen Verlusttexte; nie "Laser passt nicht"
        for text in (E_OHNE_BEFEHL, E_OHNE_BEFEHL_SUCHE):
            self.assertTrue(text.startswith('Raumfahrt beendet: Standort verloren'))
        for text in (T_OHNE_BEFEHL_OHNE_SUCHE, T_SUCHE_OHNE_BEFEHL, E_OHNE_BEFEHL,
                     E_OHNE_BEFEHL_SUCHE):
            self.assertIn('ohne Fahrbefehl bewegt', text)
            self.assertNotIn('Laser', text)

    def test_ohne_fahrbefehl_bewegt_text_je_zustand(self):
        """Stufe pruefen (kein Block relocalization): nur der Neustart hilft.
        Stufe suchen: Ursache unbidden im Ablauf, auch nach dem Start des
        Suchauftrags (loss.kind other) und im Status direkt nach der
        Ausloesung, in dem der Ablauf die Ursache noch nicht nennt."""
        pruefen = lesen(bericht('lost', kind='unbidden', loss_kind='unbidden',
                                loss_reason=G_OHNE_BEFEHL))
        self.assertEqual(P.localization_user_text(pruefen, fresh=True),
                         T_OHNE_BEFEHL_OHNE_SUCHE)
        self.assertEqual(P.loss_end_message(pruefen, fresh=True), E_OHNE_BEFEHL)
        self.assertEqual(P.order_allowed(pruefen, fresh=True),
                         (False, T_OHNE_BEFEHL_OHNE_SUCHE))
        block = dict(STUFE_B, failed_orders=0, orders_max=2, cause='unbidden',
                     displacement_suspected=True)
        for phase, loss in (('lost', 'unbidden'), ('searching', 'other'),
                            ('pausing', 'other')):
            with self.subTest(phase=phase):
                r = lesen(bericht(phase, loss_kind=loss, loss_reason=G_OHNE_BEFEHL,
                                  relocalization=block))
                soll = f'{T_SUCHE_OHNE_BEFEHL} (Suche 1 von 2).'
                self.assertEqual(P.localization_user_text(r, fresh=True), soll)
                self.assertEqual(P.loss_end_message(r, fresh=True),
                                 E_OHNE_BEFEHL_SUCHE)
                self.assertEqual(P.order_allowed(r, fresh=True), (False, soll))
        # Status direkt nach der Ausloesung: Block des letzten Takts (localized,
        # ohne Ursache), Phase lost, loss.kind unbidden
        sofort = lesen(bericht('lost', kind='unbidden', loss_kind='unbidden',
                               loss_reason=G_OHNE_BEFEHL,
                               relocalization=dict(STUFE_B, failed_orders=0,
                                                   orders_max=2, cause=None)))
        self.assertEqual(P.localization_user_text(sofort, fresh=True),
                         f'{T_SUCHE_OHNE_BEFEHL} (Suche 1 von 2).')
        self.assertEqual(P.loss_end_message(sofort, fresh=True), E_OHNE_BEFEHL_SUCHE)
        self.assertFalse(P.order_allowed(sofort, fresh=True)[0])
        # "braucht Hilfe" bleibt "braucht Hilfe" (Rat: schieben und drehen)
        hilfe = lesen(bericht('needs_help', loss_kind='other',
                              relocalization=dict(block, help_text='keine '
                                                  'eindeutige Stelle')))
        self.assertEqual(P.localization_user_text(hilfe, fresh=True),
                         f'{T_HILFE} Grund: keine eindeutige Stelle.')
        self.assertEqual(P.loss_end_message(hilfe, fresh=True), E_OHNE_BEFEHL_SUCHE)
        # Andere Ursachen behalten ihre Texte (aus wie vorher)
        widerlegt = lesen(bericht('searching', loss_kind='other',
                                  relocalization=dict(block, cause='refuted')))
        self.assertEqual(P.localization_user_text(widerlegt, fresh=True),
                         'Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).')
        self.assertEqual(P.loss_end_message(widerlegt, fresh=True), E_VERLOREN)

    def test_endtexte_nennen_nie_weg_versperrt_oder_abbruch_ohne_grund(self):
        for name, payload in ALLE_BERICHTE.items():
            for fresh in (True, False):
                text = P.loss_end_message(lesen(payload), fresh=fresh)
                with self.subTest(grund=name, fresh=fresh):
                    self.assertTrue(text.startswith('Raumfahrt beendet: '))
                    self.assertNotIn('Weg versperrt', text)
                    self.assertNotIn('NOT-AUS', text)
                    self.assertNotEqual(text, 'Raumfahrt abgebrochen.')

    def test_annahme_nur_bei_localized_und_confirmed(self):
        self.assertEqual(
            P.order_allowed(lesen(LOKALISIERT), fresh=True), (True, ''))
        for name, payload in ALLE_BERICHTE.items():
            if name == 'lokalisiert':
                continue
            report = lesen(payload)
            with self.subTest(zustand=name):
                allowed, text = P.order_allowed(report, fresh=True)
                self.assertFalse(allowed)
                self.assertEqual(
                    text, P.localization_user_text(report, fresh=True))
        for report in (None, lesen(LOKALISIERT)):
            self.assertEqual(
                P.order_allowed(report, fresh=False), (False, T_UNBEKANNT))
        self.assertEqual(P.order_allowed(None, fresh=True), (False, T_UNBEKANNT))
        self.assertEqual(
            P.order_allowed(lesen(GESTUETZT), fresh=True), (False, T_GESTUETZT))

    def test_annahme_nur_wenn_auch_die_juengste_probe_bestaetigt(self):
        """Gegenpruefung W4: Art confirmed gilt bis zur Frist nach der letzten
        bestaetigten Probe; ist die juengste widerlegt, gestuetzt, verdeckt
        oder fehlt ihr Urteil, nimmt der Dienst keinen neuen Auftrag an."""
        for urteil, text in (('refuted', P.LOCALIZATION_TEXT_NOT_CONFIRMED_NOW),
                             ('supported', T_GESTUETZT),
                             ('occluded', T_VERDECKT),
                             (None, P.LOCALIZATION_TEXT_NOT_CONFIRMED_NOW)):
            with self.subTest(urteil=urteil):
                report = lesen(bericht('localized', kind='confirmed',
                                       verdict=urteil))
                self.assertEqual(P.order_allowed(report, fresh=True),
                                 (False, text))
        self.assertEqual(
            P.LOCALIZATION_TEXT_NOT_CONFIRMED_NOW,
            'Standort nicht bestätigt: Die jüngste Lageprüfung bestätigt die '
            'Lage nicht.')
        self.assertEqual(P.order_allowed(lesen(LOKALISIERT), fresh=True),
                         (True, ''))

    def test_annahme_nicht_wenn_die_juengste_probe_ausgesetzt_ist(self):
        """Gegenpruefung der Nachbesserungen, Befund A: Nach dem Schieben
        setzen die Proben oft erst aus; die gewertete bleibt confirmed. Die
        juengste Probe ueberhaupt (newest_verdict) muss bestaetigen. Fehlt
        das Feld, keine Annahme (fail-closed)."""
        for neueste in ('skipped', None):
            with self.subTest(neueste=neueste):
                report = lesen(bericht('localized', kind='confirmed',
                                       verdict='confirmed', newest=neueste))
                self.assertEqual(report['verdict'], 'confirmed')
                self.assertEqual(report['newest_verdict'], neueste)
                self.assertEqual(
                    P.order_allowed(report, fresh=True),
                    (False, P.LOCALIZATION_TEXT_NOT_CONFIRMED_NOW))
        # Gewertet gestuetzt, danach ausgesetzt: der Text der gewerteten.
        report = lesen(bericht('localized', kind='confirmed',
                               verdict='supported', newest='skipped'))
        self.assertEqual(P.order_allowed(report, fresh=True),
                         (False, T_GESTUETZT))
        # Wie ein Waechter ohne das Feld: Schluessel fehlt ganz.
        status = bericht('localized', kind='confirmed', verdict='confirmed')
        del status['pose_check']['newest_verdict']
        report = lesen(status)
        self.assertIsNone(report['newest_verdict'])
        self.assertFalse(P.order_allowed(report, fresh=True)[0])
        # Ein falscher Typ ist ein Formfehler (None: Standort unbekannt).
        status = bericht('localized', kind='confirmed', verdict='confirmed')
        status['pose_check']['newest_verdict'] = 1
        self.assertIsNone(lesen(status))
        report = lesen(bericht('localized', kind='confirmed',
                               verdict='confirmed', newest='confirmed'))
        self.assertEqual(P.order_allowed(report, fresh=True), (True, ''))

    def test_dekodierer_liest_den_status_des_waechters(self):
        report = lesen(VERLOREN)
        self.assertEqual(report['phase'], 'lost')
        self.assertIs(report['ready'], False)
        self.assertEqual(report['loss'], 'refuted')
        self.assertEqual(report['reason'], G_VERLOREN)
        self.assertEqual(report['release_kind'], 'refuted')
        self.assertEqual(report['verdict'], 'refuted')
        self.assertIsNone(report['relocalization'])
        # Ohne loss.reason gilt der erste Grund aus reasons.
        report = lesen(bericht('unchecked', loss_reason=None,
                               reasons=['', G_SCAN, G_VERALTET]))
        self.assertEqual(report['reason'], G_SCAN)
        report = lesen(ALLE_BERICHTE['hilfe'])
        self.assertEqual(report['relocalization'], {
            'failed_orders': 1, 'orders_max': 4, 'look_around_step': 1,
            'look_around_steps': 3, 'help_text': 'keine eindeutige Stelle',
            'cause': None, 'displaced': False,
            'persistent': False, 'step_follows': False})

    def test_dekodierer_fail_closed(self):
        def kaputt(**aenderung):
            payload = json.loads(json.dumps(LOKALISIERT))
            for schluessel, wert in aenderung.items():
                if wert is ...:
                    payload.pop(schluessel)
                else:
                    payload[schluessel] = wert
            return json.dumps(payload)

        faelle = {
            'kein_json': '{',
            'liste': '[]',
            'kein_text': None,
            'zu_gross': json.dumps(dict(LOKALISIERT, x='x' * 70000)),
            'zu_tief': '[' * 100000 + ']' * 100000,
            'schema_2': kaputt(schema_version=2),
            'schema_bool': kaputt(schema_version=True),
            'ohne_schema': kaputt(schema_version=...),
            'ready_text': kaputt(ready='true'),
            'ohne_phase': kaputt(phase=...),           # Waechter ohne Stufe pruefen
            'phase_unbekannt': kaputt(phase='irgendwas'),
            'phase_zahl': kaputt(phase=1),
            'reasons_text': kaputt(reasons='Grund'),
            'reasons_zahl': kaputt(reasons=[1]),
            'ohne_loss': kaputt(loss=...),
            'loss_liste': kaputt(loss=[]),
            'loss_kind_zahl': kaputt(loss={'kind': 1, 'reason': None}),
            'loss_reason_zahl': kaputt(loss={'kind': 'none', 'reason': 2}),
            'pose_check_null': kaputt(pose_check=None),
            'localized_ohne_ready': kaputt(ready=False),
            'ready_ohne_localized': kaputt(phase='lost'),
            'ready_ohne_art': kaputt(pose_check={'kind': None}),
            'ready_art_verdeckt': kaputt(pose_check={'kind': 'occluded'}),
            'ready_ohne_pose_check': kaputt(pose_check=...),
            'urteil_zahl': kaputt(pose_check={'kind': 'confirmed', 'verdict': 1}),
        }
        for block in (
                [], {'orders_max': 4},
                dict(STUFE_B, failed_orders=-1),
                dict(STUFE_B, failed_orders=True),
                dict(STUFE_B, orders_max=0),
                dict(STUFE_B, look_around_step=1.0),
                dict(STUFE_B, look_around_steps=0),
                dict(STUFE_B, help_text=3),
                dict(STUFE_B, cause=3)):
            faelle[f'stufe_b_{block!r}'] = json.dumps(bericht(
                'searching', loss_kind='refuted', loss_reason=G_VERLOREN,
                relocalization=block))
        for name, data in faelle.items():
            with self.subTest(fall=name):
                self.assertIsNone(P.decode_localization_report(data))

    def test_phasen_und_arten_wie_im_waechter(self):
        """Gleich den Konstanten aus robot_navigation (Quellbaum)."""
        policy, contract = _robot_navigation_module(
            'relocalization_policy', 'localization_contract')
        if policy is None:
            self.skipTest('robot_navigation (Quellbaum) nicht importierbar')
        self.assertEqual(P.LOCALIZATION_PHASES, policy.PHASES)
        self.assertEqual(
            set(P.LOCALIZATION_LOSS_PHASES),
            set(policy.HOLD_PHASES) | {'searching'})
        self.assertEqual(
            set(P.LOCALIZATION_LOST_KINDS) | {P.LOCALIZATION_UNCONFIRMED_KIND},
            set(policy.SEARCH_LOSSES))
        self.assertLessEqual(
            set(P.LOCALIZATION_RELEASE_KINDS), set(contract.POSE_CHECK_KINDS))


def _robot_navigation_module(*names):
    """Module aus src/robot_navigation; (None, ...) wenn nicht importierbar."""
    geladen = sys.modules.get('robot_navigation')
    if geladen is not None and not str(
            Path(geladen.__file__).resolve()).startswith(str(_NAV_PAKET)):
        return (None,) * len(names)
    if not _NAV_PAKET.is_dir():
        return (None,) * len(names)
    if str(_NAV_PAKET) not in sys.path:
        sys.path.insert(0, str(_NAV_PAKET))
    try:
        return tuple(
            importlib.import_module(f'robot_navigation.{name}') for name in names)
    except ImportError:
        return (None,) * len(names)


# ---------------------------------------------------------------------------
# Am Knoten (Attrappen ohne ROS-Graph)
# ---------------------------------------------------------------------------
@unittest.skipUnless(attrappen.ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class StandortKnotenTests(unittest.TestCase):
    # Helfer der NOT-AUS-Tests; die Klasse selbst wird hier nicht gebunden,
    # sonst sammelte pytest ihre Tests ein zweites Mal.
    setUp_vorlage = attrappen.NotausBeendetRaumfahrtTests.setUp
    accept = attrappen.NotausBeendetRaumfahrtTests.accept
    feedback = attrappen.NotausBeendetRaumfahrtTests.feedback
    answer_cancel = attrappen.NotausBeendetRaumfahrtTests.answer_cancel
    finish_goal = attrappen.NotausBeendetRaumfahrtTests.finish_goal

    def setUp(self):
        self.setUp_vorlage()
        self.uhr = Uhr()
        patcher = mock.patch.object(time, 'monotonic', self.uhr)
        patcher.start()
        self.addCleanup(patcher.stop)

    # ------------------------------------------------------------------
    # Helfer
    # ------------------------------------------------------------------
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

    def melden(self, manager, payload):
        data = payload if isinstance(payload, str) else json.dumps(payload)
        manager._on_localization_report(self.String(data=data))

    def ready(self, manager, value=True):
        manager._on_localization_ready(self.Bool(data=value))

    def command(self, manager, payload=GO_TO_ROOM):
        self.ready(manager, True)
        manager._on_command(self.String(data=json.dumps(payload)))

    def estop(self, manager, active):
        manager._on_estop(self.Bool(data=active))

    def status(self, manager):
        return attrappen.statuses(manager)[-1]

    def fahrt(self, manager):
        if manager.report_localization_state:
            self.melden(manager, LOKALISIERT)
        self.command(manager)
        self.assertEqual(manager.state, 'running')
        handle = self.accept(manager)
        self.feedback(manager, 2.0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        return handle

    def verlust(self, manager, payload=VERLOREN, *, bis_abbruch=True):
        """Waechter sperrt; der Takt bricht nach localization_loss_grace_s ab."""
        if payload is not None:
            self.melden(manager, payload)
        self.ready(manager, False)
        manager._timer_tick()
        if not bis_abbruch:
            return
        self.uhr.jetzt += manager.localization_loss_grace_s + 0.1
        if payload is not None:
            self.melden(manager, payload)
        self.ready(manager, False)
        manager._timer_tick()

    def logzeilen(self, manager):
        return [text for _, text in manager._test_logger.records]

    # ------------------------------------------------------------------
    # Aus bleibt wie heute
    # ------------------------------------------------------------------
    def test_aus_kein_abonnement_kein_parameter_kein_statusschluessel(self):
        for overrides in ({}, {'report_localization_state': False}):
            with self.subTest(overrides=overrides):
                manager = attrappen.make_manager(
                    **dict(attrappen.REAL_ROOM, **overrides))
                self.assertIs(manager.report_localization_state, False)
                self.assertEqual(
                    attrappen.subscriptions_on(manager, STATUS_THEMA), [])
                self.assertNotIn(
                    'localization_status_topic', manager._test_parameters)
                self.assertNotIn(
                    'localization_status_timeout_s', manager._test_parameters)
                block = self.status(manager)['localization']
                self.assertEqual(set(block), {
                    'required_for_real_go_to_room', 'ready', 'last_signal',
                    'status_age_seconds', 'stale_timeout_seconds',
                    'loss_age_seconds', 'mission_cancel_grace_seconds'})
        # Paket Freikommen, Commit F4, und KONZEPT 10.42: weitere Schalter mit
        # Vorgabe false
        self.assertEqual(
            referenz.NEUE_SCHALTER_AUS, {'report_localization_state': False,
                                         'report_freikommen': False,
                                         'weiterfahren': False,
                                         'status_sparsam': False})

    def test_aus_endtexte_bei_verlust_wie_heute(self):
        for status, soll in (
                (self.GoalStatus.STATUS_CANCELED, 'Raumfahrt abgebrochen.'),
                (self.GoalStatus.STATUS_ABORTED, NAV2_FEHLER)):
            with self.subTest(status=status):
                manager = self.manager(schalter=False)
                handle = self.fahrt(manager)
                self.verlust(manager, None)
                self.assertEqual(manager.phase, 'lokalisierung_verloren')
                self.assertEqual(manager.message, ABBRUCH_HEUTE)
                self.answer_cancel(handle)
                self.finish_goal(handle, status)
                self.assertEqual(manager.message, soll)
                self.assertEqual(self.status(manager)['message'], soll)
                self.assertNotIn(
                    'Raumfahrt beendet: Standort', ' '.join(
                        s['message'] for s in attrappen.statuses(manager)))

    def test_aus_ablehnung_ohne_freigabe_wie_heute(self):
        manager = self.manager(schalter=False)
        self.uhr.jetzt += 1.5                           # ready-Frist 1,0 s
        manager._on_command(self.String(data=json.dumps(GO_TO_ROOM)))
        self.assertEqual(manager.state, 'idle')
        self.assertEqual(manager.last_rejection, LOKALISIERUNG_HEUTE)
        self.assertEqual(self.status(manager)['message'], 'Bereit')

    # ------------------------------------------------------------------
    # Schnittstelle mit Schalter
    # ------------------------------------------------------------------
    def test_schalter_genau_ein_empfaenger_und_zwei_parameter_mehr(self):
        soll = json.loads(referenz.REFERENZ.read_text(encoding='utf-8'))[
            'raumfahrt']
        overrides = dict(referenz.FAELLE['raumfahrt'], **SCHALTER)
        ist = referenz.schnittstelle(overrides)
        neue_parameter = {
            name: eintrag for name, eintrag in ist['parameter'].items()
            if name not in soll['parameter']}
        self.assertEqual(neue_parameter, {
            'report_localization_state': {
                'wert': False, 'read_only': False, 'dynamic_typing': False},
            # Paket Freikommen, Commit F4: eigener Schalter, Vorgabe false
            'report_freikommen': {
                'wert': False, 'read_only': False, 'dynamic_typing': False},
            # KONZEPT 10.42: eigene Schalter, Vorgabe false
            'weiterfahren': {
                'wert': False, 'read_only': False, 'dynamic_typing': False},
            'status_sparsam': {
                'wert': False, 'read_only': False, 'dynamic_typing': False},
            'localization_status_topic': {
                'wert': STATUS_THEMA, 'read_only': False,
                'dynamic_typing': False},
            'localization_status_timeout_s': {
                'wert': 2.0, 'read_only': False, 'dynamic_typing': False},
        })
        self.assertEqual(
            {name: e for name, e in ist['parameter'].items()
             if name in soll['parameter']}, soll['parameter'])
        self.assertEqual(ist['sender'], soll['sender'])
        neu = [e for e in ist['empfaenger'] if e not in soll['empfaenger']]
        self.assertEqual(neu, [{
            'thema': STATUS_THEMA, 'typ': 'std_msgs/String',
            'qos': {'depth': 1, 'history': 'KEEP_LAST',
                    'reliability': 'RELIABLE', 'durability': 'VOLATILE'}}])
        self.assertTrue(all(e in ist['empfaenger'] for e in soll['empfaenger']))
        for key in ('aktionen', 'dienste', 'kunden', 'timer_s'):
            self.assertEqual(ist[key], soll[key], key)
        # Erster Status: die neuen Schluessel im Block localization, und
        # message mit dem Standorttext (noch kein Status des Waechters).
        erster = ist['erster_status']
        self.assertEqual(erster['message'], f'Bereit | {T_UNBEKANNT}')
        self.assertEqual(
            set(erster['localization']) - set(soll['erster_status']['localization']),
            {'phase', 'release_kind', 'text', 'report_age_seconds',
             'report_timeout_seconds', 'report_error'})

    def test_statusabo_ruft_den_dekodierer(self):
        manager = self.manager()
        subscription, = attrappen.subscriptions_on(manager, STATUS_THEMA)
        self.assertIs(subscription.msg_type, self.String)
        self.assertEqual(
            subscription.callback.__func__,
            self.module.MissionManager._on_localization_report)

    def test_ungueltige_parameter_starten_nicht(self):
        for overrides in (
                {'report_localization_state': 'true'},
                {'report_localization_state': 1},
                {'report_localization_state': None},
                dict(SCHALTER, require_localization_for_real_go_to_room=False),
                dict(SCHALTER, localization_status_timeout_s=0.0),
                dict(SCHALTER, localization_status_timeout_s=-1.0),
                dict(SCHALTER, localization_status_timeout_s=float('nan')),
                dict(SCHALTER, localization_status_timeout_s=float('inf')),
                dict(SCHALTER, localization_status_timeout_s=True),
                dict(SCHALTER, localization_status_timeout_s='2'),
                dict(SCHALTER, localization_status_topic=' ')):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    attrappen.make_manager(**overrides)

    def test_keine_fahrbefehle_kein_neuer_sender(self):
        quelle = _KNOTEN_QUELLE.read_text(encoding='utf-8')
        self.assertNotIn("'/cmd_vel", quelle)
        self.assertEqual(len(re.findall(r'create_publisher\(', quelle)), 1)
        # Genau ein Dienstklient, nur mit dem Schalter weiterfahren
        # (KONZEPT 10.42): alte Hindernismarken im Nahbereich loeschen.
        self.assertEqual(len(re.findall(r'create_client\(', quelle)), 1)
        aufbau = quelle[quelle.index('    def _setup_weiterfahren('):]
        aufbau = aufbau[:aufbau.index('\n    def ', 1)]
        self.assertIn('self.create_client(', aufbau)
        self.assertIn('ClearCostmapAroundRobot', aufbau)
        manager = self.manager()
        self.assertEqual(
            set(manager._test_publishers), {'/mission_manager/status_json'})

    def test_logzeilen(self):
        manager = self.manager()
        self.assertIn(
            f"{self.module.LOCALIZATION_REPORT_ACTIVE_LOG} (Status "
            f"'{STATUS_THEMA}', Frist 2.0 s).", self.logzeilen(manager))
        for _ in range(3):
            self.melden(manager, VERLOREN)
        self.melden(manager, LOKALISIERT)
        zeilen = [z for z in self.logzeilen(manager)
                  if z.startswith('Standortzustand des Waechters: ')]
        self.assertEqual(zeilen, [
            f'Standortzustand des Waechters: lost ({T_VERLOREN_OHNE_SUCHE})',
            f'Standortzustand des Waechters: localized ({T_WIEDERGEFUNDEN})'])
        aus = self.manager(schalter=False)
        self.assertFalse([z for z in self.logzeilen(aus) if 'Standort' in z])

    # ------------------------------------------------------------------
    # Annahme nur bei streng bestaetigter Lage
    # ------------------------------------------------------------------
    def assert_abgelehnt(self, manager, text):
        self.command(manager)
        self.assertEqual(manager.state, 'idle')
        self.assertEqual(manager.last_rejection, text)
        self.assertEqual(manager.navigation_client.sent, [])

    def test_annahme_nur_bei_localized_und_confirmed(self):
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.command(manager)
        self.assertEqual(manager.state, 'running')
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.assertEqual(manager.last_rejection, '')

    def test_ablehnung_je_zustand_mit_text(self):
        faelle = {
            'gestuetzt': T_GESTUETZT,
            'verdeckt': T_VERDECKT,
            'verloren': T_VERLOREN_OHNE_SUCHE,
            'unbestaetigt': T_UNBESTAETIGT_OHNE_SUCHE,
            'veraltet': f'Standort nicht bestätigt: {G_VERALTET}',
            'start': f'Standort nicht bestätigt: {G_START}',
            'suche': 'Standort verloren. Amadeus sucht sich neu (Suche 2 von 4).',
        }
        for name, text in faelle.items():
            with self.subTest(zustand=name):
                manager = self.manager()
                self.melden(manager, ALLE_BERICHTE[name])
                self.assert_abgelehnt(manager, f'Raumfahrt gesperrt: {text}')

    def test_ablehnung_wenn_die_juengste_probe_nicht_bestaetigt(self):
        """Gegenpruefung W4 am Knoten: Phase localized, Art confirmed, aber
        die juengste Probe widerlegt: kein neuer Auftrag."""
        manager = self.manager()
        self.melden(manager, bericht('localized', kind='confirmed',
                                     verdict='refuted'))
        self.assert_abgelehnt(
            manager, 'Raumfahrt gesperrt: Standort nicht bestätigt: Die jüngste '
            'Lageprüfung bestätigt die Lage nicht.')

    def test_ohne_oder_mit_altem_oder_kaputtem_status_abgelehnt(self):
        gesperrt = f'Raumfahrt gesperrt: {T_UNBEKANNT}'
        manager = self.manager()
        self.assert_abgelehnt(manager, gesperrt)        # nie ein Status
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.uhr.jetzt += 2.01                          # Frist 2,0 s
        self.assert_abgelehnt(manager, gesperrt)
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.melden(manager, '{kaputt')                 # verwirft den alten
        self.assert_abgelehnt(manager, gesperrt)
        self.assertTrue(self.status(manager)['localization']['report_error'])
        manager = self.manager()
        ohne_stufe = dict(LOKALISIERT)
        for key in ('phase', 'loss', 'pose_check', 'continuity'):
            ohne_stufe.pop(key)                         # Waechter ohne Schalter
        self.melden(manager, ohne_stufe)
        self.assert_abgelehnt(manager, gesperrt)

    def test_frist_des_status_gilt_bis_einschliesslich_zwei_sekunden(self):
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.uhr.jetzt += 2.0
        manager._on_semantic_map_status(
            self.String(data=attrappen.semantic_status_json()))
        self.command(manager)
        self.assertEqual(manager.state, 'running')

    def test_notaus_geht_bei_der_ablehnung_vor(self):
        for payload in (LOKALISIERT, VERLOREN, None):
            for estop in (True, None):
                with self.subTest(phase=payload and payload['phase'], estop=estop):
                    manager = self.manager(estop=estop)
                    if payload is not None:
                        self.melden(manager, payload)
                    self.assert_abgelehnt(
                        manager, self.module.ESTOP_REJECT_REASON)

    def test_heutige_freigabepruefung_bleibt_zusaetzlich(self):
        # Waechter-Status frisch und bestaetigt, aber /localization/ready alt:
        # die heutige Pruefung lehnt weiter ab.
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.uhr.jetzt += 1.5                           # ready-Frist 1,0 s
        self.melden(manager, LOKALISIERT)
        manager._on_command(self.String(data=json.dumps(GO_TO_ROOM)))
        self.assertEqual(manager.last_rejection, LOKALISIERUNG_HEUTE)
        self.assertEqual(manager.navigation_client.sent, [])
        # ready false, Status bestaetigt (zwischen zwei Takten des Waechters)
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.ready(manager, False)
        manager._on_command(self.String(data=json.dumps(GO_TO_ROOM)))
        self.assertEqual(manager.last_rejection, LOKALISIERUNG_HEUTE)

    def test_simulierte_raumvorbereitung_unveraendert(self):
        manager = self.manager(enable_real_go_to_room=False)
        self.melden(manager, VERLOREN)
        self.command(manager)
        self.assertEqual((manager.state, manager.mode), ('running', 'sim'))

    def test_meldung_erlaubt_nie_was_heute_verweigert_wird(self):
        """Gleiche Eingaenge mit und ohne Schalter: nie mehr Annahmen."""
        berichte = [None, '{kaputt'] + list(ALLE_BERICHTE.values())
        angenommen_an = 0
        for estop, ready, semantik, payload, alt in itertools.product(
                (False, True, None), (True, False, 'alt'), (True, False),
                berichte, (False, True)):
            ergebnis = {}
            for schalter in (False, True):
                self.uhr.jetzt = 1000.0
                manager = attrappen.make_manager(**dict(
                    attrappen.REAL_ROOM, cancel_go_to_room_on_estop=True,
                    **(SCHALTER if schalter else {})))
                if semantik:
                    manager._on_semantic_map_status(
                        self.String(data=attrappen.semantic_status_json()))
                if estop is not None:
                    self.estop(manager, estop)
                if schalter and payload is not None:
                    self.melden(manager, payload)
                signal = ready in (True, 'alt')
                self.ready(manager, signal)
                if alt:                                 # Status 2,5 s alt
                    self.uhr.jetzt += 2.5
                    if semantik:
                        manager._on_semantic_map_status(self.String(
                            data=attrappen.semantic_status_json()))
                    if ready != 'alt':
                        self.ready(manager, signal)
                elif ready == 'alt':                    # nur ready alt
                    self.uhr.jetzt += 1.5
                    if schalter and payload is not None:
                        self.melden(manager, payload)
                manager._on_command(self.String(data=json.dumps(GO_TO_ROOM)))
                ergebnis[schalter] = manager.state == 'running'
            fall = (estop, ready, semantik, payload, alt)
            if ergebnis[True]:
                angenommen_an += 1
                self.assertTrue(ergebnis[False], fall)
                self.assertIs(payload, LOKALISIERT, fall)
                self.assertFalse(alt, fall)
        self.assertGreater(angenommen_an, 0)

    # ------------------------------------------------------------------
    # Ende einer Fahrt nach dem Grund des Waechters
    # ------------------------------------------------------------------
    def test_endtext_je_grund_bei_abbruch(self):
        faelle = (
            (VERLOREN, E_VERLOREN),
            (UNBESTAETIGT, E_UNBESTAETIGT),
            (VERDECKT, E_VERDECKT),
            (VERALTET, E_AUSGEFALLEN),
            (ANDERER_GRUND, f'Raumfahrt beendet: Standortfreigabe fehlt ({G_SCAN}).'),
            (None, 'Raumfahrt beendet: Standortfreigabe fehlt '
                   '(keine Meldung des Wächters).'),
        )
        for payload, soll in faelle:
            for status in (self.GoalStatus.STATUS_CANCELED,
                           self.GoalStatus.STATUS_ABORTED):
                with self.subTest(grund=payload and payload['loss']['kind'],
                                  status=status):
                    manager = self.manager()
                    handle = self.fahrt(manager)
                    if payload is None:
                        # Status des Waechters bleibt aus (Frist 2,0 s).
                        self.uhr.jetzt += 2.1
                    self.verlust(manager, payload)
                    # Unterwegs der heutige Text; noch kein "beendet".
                    self.assertEqual(manager.phase, 'lokalisierung_verloren')
                    self.assertEqual(manager.message, ABBRUCH_HEUTE)
                    self.assertTrue(manager._cancel_requested)
                    self.assertIn(
                        f'{self.module.LOCALIZATION_LOSS_STOP_LOG} (Endtext: '
                        f'{soll})', self.logzeilen(manager))
                    self.answer_cancel(handle)
                    self.finish_goal(handle, status)
                    self.assertEqual(manager.message, soll)
                    self.assertEqual(
                        manager.state,
                        'canceled' if status == self.GoalStatus.STATUS_CANCELED
                        else 'failed')
                    self.assertIsNone(manager._loss_stopped_epoch)
                    self.assertIsNone(manager._loss_end_text)

    def test_endtext_ohne_fahrbefehl_bewegt_bei_abbruch(self):
        block = dict(STUFE_B, failed_orders=0, orders_max=2, cause='unbidden')
        faelle = (
            (bericht('lost', kind='unbidden', loss_kind='unbidden',
                     loss_reason=G_OHNE_BEFEHL), E_OHNE_BEFEHL),
            (bericht('lost', kind='unbidden', loss_kind='unbidden',
                     loss_reason=G_OHNE_BEFEHL, relocalization=block),
             E_OHNE_BEFEHL_SUCHE),
            (bericht('searching', loss_kind='other', relocalization=block),
             E_OHNE_BEFEHL_SUCHE),
        )
        for payload, soll in faelle:
            for status in (self.GoalStatus.STATUS_CANCELED,
                           self.GoalStatus.STATUS_ABORTED):
                with self.subTest(phase=payload['phase'], status=status):
                    manager = self.manager()
                    handle = self.fahrt(manager)
                    self.verlust(manager, payload)
                    self.assertEqual(manager.phase, 'lokalisierung_verloren')
                    self.assertEqual(manager.message, ABBRUCH_HEUTE)
                    self.answer_cancel(handle)
                    self.finish_goal(handle, status)
                    self.assertEqual(manager.message, soll)
                    self.assertNotIn('Weg versperrt', manager.message)

    def test_notaus_behaelt_seinen_text_auch_ohne_fahrbefehl_bewegt(self):
        bewegt = bericht('lost', kind='unbidden', loss_kind='unbidden',
                         loss_reason=G_OHNE_BEFEHL,
                         relocalization=dict(STUFE_B, cause='unbidden'))
        for reihenfolge in ('notaus_nach_verlust', 'verlust_nach_notaus'):
            with self.subTest(reihenfolge=reihenfolge):
                manager = self.manager()
                handle = self.fahrt(manager)
                if reihenfolge == 'notaus_nach_verlust':
                    self.verlust(manager, bewegt)
                    self.estop(manager, True)
                else:
                    self.estop(manager, True)
                    self.verlust(manager, bewegt)
                self.answer_cancel(handle)
                self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
                self.assert_notaus_text(manager, ESTOP_ENDED)
                self.assertNotIn('ohne Fahrbefehl', manager.message)

    def test_kein_weg_versperrt_in_einer_verlust_epoche(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        manager.navigation_client.sent[-1].feedback_callback(
            attrappen.SimpleNamespace(feedback=self._feedback_mit_warten(3)))
        self.verlust(manager)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.message, E_VERLOREN)
        # Ohne Verlust bleibt "Weg versperrt" wie heute.
        manager = self.manager()
        handle = self.fahrt(manager)
        request = manager.navigation_client.sent[-1]
        request.feedback_callback(attrappen.SimpleNamespace(
            feedback=self._feedback_mit_warten(0)))
        request.feedback_callback(attrappen.SimpleNamespace(
            feedback=self._feedback_mit_warten(3)))
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertTrue(manager.message.startswith('Weg versperrt: '))

    def _feedback_mit_warten(self, recoveries):
        feedback = self.NavigateToPose.Feedback()
        feedback.distance_remaining = 2.0
        feedback.number_of_recoveries = recoveries
        return feedback

    def test_ankunft_trotz_abbruch_bleibt_ankunft(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.verlust(manager)
        self.finish_goal(handle, self.GoalStatus.STATUS_SUCCEEDED)
        self.assertEqual(manager.message, 'Raumziel erreicht.')

    def test_ziel_vor_der_annahme_abgelehnt_nennt_den_grund(self):
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.command(manager)
        self.assertTrue(manager._real_goal_pending)
        self.verlust(manager)
        self.assertTrue(manager._cancel_requested)
        self.accept(manager, accepted=False)
        self.assertEqual(
            (manager.state, manager.phase, manager.message),
            ('canceled', 'abgebrochen', E_VERLOREN))
        # Ohne Schalter wie heute.
        manager = self.manager(schalter=False)
        self.command(manager)
        self.verlust(manager, None)
        self.accept(manager, accepted=False)
        self.assertEqual(
            manager.message, 'Raumfahrt vor der Zielannahme abgebrochen.')

    def test_naechste_fahrt_traegt_keinen_alten_endtext(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.verlust(manager)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, E_VERLOREN)
        handle = self.fahrt(manager)
        self.command(manager, {'type': 'cancel'})
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, 'Raumfahrt abgebrochen.')

    def test_app_abbruch_vor_dem_verlust_bleibt_app_abbruch(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.command(manager, {'type': 'cancel'})
        self.verlust(manager)
        self.assertIsNone(manager._loss_stopped_epoch)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, 'Raumfahrt abgebrochen.')

    # ------------------------------------------------------------------
    # Vorrang NOT-AUS (Texte aus test_notaus_beendet_raumfahrt.py)
    # ------------------------------------------------------------------
    def assert_notaus_text(self, manager, text):
        self.assertEqual(manager.message, text)
        veroeffentlicht = self.status(manager)['message']
        self.assertTrue(
            veroeffentlicht == text or veroeffentlicht.startswith(f'{text} | '),
            veroeffentlicht)
        self.assertNotIn('Raumfahrt beendet: Standort', veroeffentlicht)
        self.assertNotIn('Lageprüfung ausgefallen', veroeffentlicht)

    def test_notaus_nach_verlust(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.verlust(manager)
        self.assertIsNotNone(manager._loss_stopped_epoch)
        self.estop(manager, True)
        self.assertEqual(manager.message, ESTOP_CANCEL_WAIT)
        self.assertEqual(len(handle.cancel_futures), 1)   # kein zweiter Abbruch
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assert_notaus_text(manager, ESTOP_ENDED)

    def test_verlust_nach_notaus(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.estop(manager, True)
        self.verlust(manager)
        self.assertIsNone(manager._loss_stopped_epoch)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assert_notaus_text(manager, ESTOP_ENDED)

    def test_notaus_und_verlust_im_selben_takt(self):
        for reihenfolge in ('notaus_zuerst', 'takt_zuerst'):
            for status, soll in (
                    (self.GoalStatus.STATUS_CANCELED, ESTOP_ENDED),
                    (self.GoalStatus.STATUS_ABORTED,
                     'NOT-AUS: Raumfahrt beendet; Nav2-Raumfahrt fehlgeschlagen '
                     '(Action-Status 6).')):
                with self.subTest(reihenfolge=reihenfolge, status=status):
                    manager = self.manager()
                    handle = self.fahrt(manager)
                    self.verlust(manager, bis_abbruch=False)
                    self.uhr.jetzt += manager.localization_loss_grace_s + 0.1
                    self.melden(manager, VERLOREN)
                    if reihenfolge == 'notaus_zuerst':
                        self.estop(manager, True)
                        manager._timer_tick()
                    else:
                        manager._timer_tick()
                        self.estop(manager, True)
                    self.assertEqual(len(handle.cancel_futures), 1)
                    self.answer_cancel(handle)
                    self.finish_goal(handle, status)
                    self.assert_notaus_text(manager, soll)

    def test_notaus_mit_gescheitertem_abbruch_und_spaeterem_verlust(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.estop(manager, True)
        self.answer_cancel(handle, accepted=False)     # Nav2 nimmt nicht an
        self.assertFalse(manager._cancel_requested)
        self.verlust(manager)                          # markiert die Epoche
        self.assertIsNotNone(manager._loss_stopped_epoch)
        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assert_notaus_text(
            manager, 'NOT-AUS: Raumfahrt beendet; Nav2-Raumfahrt fehlgeschlagen '
                     '(Action-Status 6).')

    def test_notaus_ohne_verlust_mit_schalter_wie_heute(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.estop(manager, True)
        self.assertEqual(manager.message, ESTOP_CANCEL_WAIT)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.message, ESTOP_ENDED)

    # ------------------------------------------------------------------
    # Anhang an message und Block localization
    # ------------------------------------------------------------------
    def test_anhang_nur_ohne_laufende_mission(self):
        manager = self.manager()
        self.melden(manager, VERLOREN)
        manager._timer_tick()
        status = self.status(manager)
        self.assertEqual(manager.message, 'Bereit')
        self.assertEqual(status['message'], f'Bereit | {T_VERLOREN_OHNE_SUCHE}')
        self.assertEqual(status['localization']['phase'], 'lost')
        self.assertEqual(status['localization']['text'], T_VERLOREN_OHNE_SUCHE)
        # Laufende Fahrt: message wie heute, der Text steht nur im Block.
        handle = self.fahrt(manager)
        self.melden(manager, GESTUETZT)
        self.feedback(manager, 1.0)
        status = self.status(manager)
        self.assertEqual(status['message'], 'Noch 1.00 m bis zum Raumziel.')
        self.assertEqual(status['localization']['text'], T_GESTUETZT)
        self.assertEqual(status['localization']['release_kind'], 'supported')
        # Waehrend das Ziel gesendet wird, ebenso.
        self.finish_goal(handle, self.GoalStatus.STATUS_SUCCEEDED)
        self.melden(manager, LOKALISIERT)
        self.command(manager)
        self.assertTrue(manager._real_goal_pending)
        self.melden(manager, VERDECKT)
        manager._timer_tick()
        self.assertEqual(
            self.status(manager)['message'],
            "Fahrt zu 'Wohnzimmer' wird gestartet.")

    def test_kein_anhang_bei_streng_bestaetigter_lage(self):
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        manager._timer_tick()
        status = self.status(manager)
        self.assertEqual(status['message'], 'Bereit')
        self.assertIsNone(status['localization']['text'])
        self.assertEqual(status['localization']['release_kind'], 'confirmed')

    def test_status_alt_heisst_unbekannt(self):
        manager = self.manager()
        self.melden(manager, LOKALISIERT)
        self.uhr.jetzt += 2.5
        manager._on_semantic_map_status(
            self.String(data=attrappen.semantic_status_json()))
        manager._timer_tick()
        status = self.status(manager)
        self.assertEqual(status['message'], f'Bereit | {T_UNBEKANNT}')
        self.assertIsNone(status['localization']['phase'])
        self.assertAlmostEqual(status['localization']['report_age_seconds'], 2.5)

    def test_erster_start_meldet_danach_nicht_wiedergefunden(self):
        """Gegenpruefung (Erststart), Knoten: Stufe b, erster Suchauftrag des
        Starts gescheitert (Ursache start), dann frei."""
        manager = self.manager()
        block = dict(STUFE_B, failed_orders=1, orders_max=2, cause='start')
        self.melden(manager, bericht('pausing', loss_kind='other',
                                     loss_reason='Grund', relocalization=block))
        manager._timer_tick()
        self.assertTrue(self.status(manager)['message'].endswith(
            f'| {T_SUCHE_START} (Suche 2 von 2).'))
        self.melden(manager, LOKALISIERT)
        manager._timer_tick()
        status = self.status(manager)
        self.assertIsNone(status['localization']['text'])
        self.assertNotIn(T_WIEDERGEFUNDEN, status['message'])

    def test_wiedergefunden_bis_zum_naechsten_auftrag(self):
        manager = self.manager()
        handle = self.fahrt(manager)
        self.verlust(manager)
        self.answer_cancel(handle)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        manager._timer_tick()
        self.assertEqual(
            self.status(manager)['message'],
            f'{E_VERLOREN} | {T_VERLOREN_OHNE_SUCHE}')
        # Neustart des Waechters oder Kartenwechsel: start, dann frei.
        self.melden(manager, START)
        self.melden(manager, LOKALISIERT)
        manager._timer_tick()
        self.assertEqual(
            self.status(manager)['message'], f'{E_VERLOREN} | {T_WIEDERGEFUNDEN}')
        # Verdeckt ist kein Verlust; danach weiter "wiedergefunden".
        self.melden(manager, VERDECKT)
        self.melden(manager, LOKALISIERT)
        manager._timer_tick()
        self.assertEqual(
            self.status(manager)['localization']['text'], T_WIEDERGEFUNDEN)
        # Neuer Auftrag: danach heisst eine Freigabe nicht mehr so.
        handle = self.fahrt(manager)
        self.finish_goal(handle, self.GoalStatus.STATUS_SUCCEEDED)
        manager._timer_tick()
        self.assertEqual(self.status(manager)['message'], 'Raumziel erreicht.')
        # Verdeckt allein macht keine Freigabe zu "wiedergefunden".
        self.melden(manager, VERDECKT)
        self.melden(manager, LOKALISIERT)
        manager._timer_tick()
        self.assertEqual(self.status(manager)['message'], 'Raumziel erreicht.')

    def test_ablehnung_aendert_den_laufenden_zustand_nicht(self):
        manager = self.manager()
        self.melden(manager, VERDECKT)
        self.command(manager)
        status = self.status(manager)
        self.assertEqual(status['state'], 'idle')
        self.assertEqual(status['last_rejection'], f'Raumfahrt gesperrt: {T_VERDECKT}')
        self.assertEqual(status['message'], f'Bereit | {T_VERDECKT}')


# ---------------------------------------------------------------------------
# Vertrag mit dem echten Waechter (Quellbaum, lokal, ohne spin)
# ---------------------------------------------------------------------------
def _waechter_vorlage():
    """Spielstand des echten Waechters aus seinen Knotentests; None ohne."""
    if not _NAV_WAECHTER_TEST.is_file():
        return None
    (contract,) = _robot_navigation_module('localization_contract')
    if contract is None:
        return None
    try:
        return _laden('waechter_vorlage_standort', _NAV_WAECHTER_TEST)
    except ImportError:
        return None


@unittest.skipUnless(attrappen.ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class WaechterVertragTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vorlage = _waechter_vorlage()
        if cls.vorlage is None:
            raise unittest.SkipTest('localization_guard (Quellbaum) fehlt')

    def zustaende(self):
        """Echte Status des Waechters in den Phasen der Stufe a."""
        v = self.vorlage
        with v.waechter() as lauf:
            lauf.bis_abgeschlossen()
            start = lauf.status[0]
            for _ in range(25):
                veraltet = lauf.schritt()
            for _ in range(25):
                bereit = lauf.schritt(probe='confirmed')
                if bereit['ready']:
                    break
            # Nur gestuetzt, laenger als die Frist der letzten Bestaetigung.
            letzte = lauf.zeit.now
            while lauf.zeit.now - letzte < v.POSE_CHECK_TIMEOUT_S + 0.5:
                gestuetzt = lauf.schritt(probe='supported')
            assert gestuetzt['ready'] is True
            letzte = lauf.zeit.now
            while lauf.zeit.now - letzte < v.POSE_CHECK_TIMEOUT_S + 0.5:
                verdeckt = lauf.schritt(probe='occluded')
            lauf.schritt(probe='confirmed')
            assert lauf.schritt(probe='confirmed')['ready'] is True
            lauf.probe('refuted')
            lauf.probe('refuted')
            verloren = lauf.takt()
        with v.waechter(()) as heute:
            ohne_schalter = heute.bis_bereit(probe=None)
        return {
            'start': start, 'veraltet': veraltet, 'bereit': bereit,
            'gestuetzt': gestuetzt, 'verdeckt': verdeckt, 'verloren': verloren,
            'ohne_schalter': ohne_schalter,
        }

    def test_status_des_waechters_wird_gelesen(self):
        z = {name: P.decode_localization_report(json.dumps(status))
             for name, status in self.zustaende().items()}
        self.assertEqual(
            {name: (r and r['phase']) for name, r in z.items()},
            {'start': 'start', 'veraltet': 'unchecked', 'bereit': 'localized',
             'gestuetzt': 'localized', 'verdeckt': 'occluded',
             'verloren': 'lost', 'ohne_schalter': None})
        text = {name: P.localization_user_text(r, fresh=True)
                for name, r in z.items()}
        self.assertTrue(text['start'].startswith('Standort nicht bestätigt: '))
        self.assertEqual(text['veraltet'], f'Standort nicht bestätigt: {G_VERALTET}')
        self.assertIsNone(text['bereit'])
        self.assertEqual(text['gestuetzt'], T_GESTUETZT)
        self.assertEqual(text['verdeckt'], T_VERDECKT)
        self.assertEqual(text['verloren'], T_VERLOREN_OHNE_SUCHE)
        # Waechter ohne Stufe pruefen: gemischte Einstellung, "unbekannt".
        self.assertEqual(text['ohne_schalter'], T_UNBEKANNT)
        erlaubt = {name: P.order_allowed(r, fresh=True)[0]
                   for name, r in z.items()}
        self.assertEqual(
            [name for name, ja in erlaubt.items() if ja], ['bereit'])
        self.assertEqual(z['bereit']['verdict'], 'confirmed')
        ende = {name: P.loss_end_message(r, fresh=True) for name, r in z.items()}
        self.assertEqual(ende['veraltet'], E_AUSGEFALLEN)
        self.assertEqual(ende['verdeckt'], E_VERDECKT)
        self.assertEqual(ende['verloren'], E_VERLOREN)

    def test_juengste_probe_mit_echtem_waechter(self):
        """Gegenpruefung W4 mit dem echten Waechter: nach einer bestaetigten
        Probe eine widerlegte, gestuetzte oder verdeckte; die Art bleibt
        confirmed (Halteregel), ein neuer Auftrag wird nicht angenommen."""
        v = self.vorlage
        for urteil in ('refuted', 'supported', 'occluded'):
            with self.subTest(urteil=urteil):
                with v.waechter() as lauf:
                    lauf.bis_bereit()
                    lauf.schritt(probe='confirmed')
                    status = lauf.schritt(probe=urteil)
                    report = P.decode_localization_report(json.dumps(status))
                    self.assertEqual(
                        (status['ready'], status['pose_check']['kind'],
                         report['verdict']), (True, 'confirmed', urteil))
                    self.assertFalse(P.order_allowed(report, fresh=True)[0])
                    # Zwei bestaetigte Proben danach: wieder erlaubt.
                    lauf.schritt(probe='confirmed')
                    status = lauf.schritt(probe='confirmed')
                    report = P.decode_localization_report(json.dumps(status))
                    self.assertTrue(P.order_allowed(report, fresh=True)[0])

    def test_verlust_im_stand_endtext_mit_echtem_waechter(self):
        """Gegenpruefung W3: echter Waechter (Stufe suchen), Amadeus steht
        laenger als 1,0 s, zwei widerlegte Proben: Der Suchauftrag startet im
        Verlusttakt. Jeder Status der naechsten Sekunde (der Missionsdienst
        bricht nach 0,8 s ab) ergibt "Standort verloren"."""
        v = self.vorlage
        with v.waechter(v.SUCHEN) as lauf:
            v._bereit_gehalten(lauf)
            v._verlieren(lauf)
            berichte = [lauf.takt()]
            for _ in range(5):
                berichte.append(lauf.schritt(vollscan=False))
        self.assertEqual(berichte[0]['phase'], 'searching')
        self.assertEqual(berichte[-1]['loss']['kind'], 'other')
        for status in berichte:
            report = P.decode_localization_report(json.dumps(status))
            self.assertEqual(P.loss_end_message(report, fresh=True), E_VERLOREN)

    def test_neues_im_blick_mit_echtem_waechter_nie_verloren(self):
        """Gegenpruefung (Neues im Blick): echter Waechter, Fahrt mit nur
        gestuetzten Proben bis zum Verlust "unconfirmed"; Stufe pruefen und
        suchen."""
        v = self.vorlage
        with v.waechter() as lauf:              # Stufe pruefen
            lauf.bis_bereit()
            x = 0.0
            while not lauf.guard._pose_check_hold.lost:
                x += 0.04
                lauf.odometrie(x=x, v=0.2)
                lauf.schritt(probe='supported')
            report = P.decode_localization_report(json.dumps(lauf.takt()))
        self.assertEqual((report['phase'], report['loss']), ('lost', 'unconfirmed'))
        self.assertEqual(
            P.localization_user_text(report, fresh=True), T_UNBESTAETIGT_OHNE_SUCHE)
        self.assertEqual(P.loss_end_message(report, fresh=True), E_UNBESTAETIGT)
        with v.waechter(v.SUCHEN) as lauf:      # Stufe suchen
            v._bereit_gehalten(lauf)
            v._gestuetzt_verlieren(lauf)
            berichte = [lauf.takt()]
            for _ in range(20):                 # Person geht, Proben bleiben aus
                berichte.append(lauf.schritt(probe=None))
                if berichte[-1]['phase'] == 'searching':
                    break
        texte = []
        for status in berichte:
            report = P.decode_localization_report(json.dumps(status))
            texte += [P.localization_user_text(report, fresh=True),
                      P.loss_end_message(report, fresh=True)]
        self.assertEqual(berichte[-1]['phase'], 'searching')
        self.assertEqual(texte[-2], f'{T_SUCHE_UNBESTAETIGT} (Suche 1 von 2).')
        for text in texte:
            self.assertNotIn('verloren', text)


    def test_ohne_fahrbefehl_bewegt_mit_echtem_waechter(self):
        """Zusatz bewegung_scharf (Commit 21) mit dem echten Waechter: Status
        direkt nach der Ausloesung und jeder Takt danach, Stufe suchen und
        pruefen: ehrlicher Text, keine Annahme, Endtext "ohne Fahrbefehl"."""
        v = self.vorlage
        if not hasattr(v, 'SCHARF'):
            self.skipTest('Waechter ohne Zusatz bewegung_scharf')
        for parameter, text, ende in (
                (v.SCHARF, f'{T_SUCHE_OHNE_BEFEHL} (Suche 1 von 2).',
                 E_OHNE_BEFEHL_SUCHE),
                (v.SCHARF_PRUEFEN, T_OHNE_BEFEHL_OHNE_SUCHE, E_OHNE_BEFEHL)):
            with self.subTest(stufe='suchen' if parameter == v.SCHARF else 'pruefen'):
                with v.waechter(parameter) as lauf:
                    lauf.bis_bereit()
                    for _ in range(12):
                        lauf.schritt(probe='confirmed')
                    report = P.decode_localization_report(json.dumps(lauf.status[-1]))
                    self.assertEqual(P.order_allowed(report, fresh=True), (True, ''))
                    lauf.tor()
                    v._drehen_von_hand(lauf, 3)
                    berichte = [lauf.status[-1]]        # sofort, vor dem Takt
                    for _ in range(4):                  # dreht noch, keine Suche
                        lauf.odometrie(w=0.05)
                        berichte.append(lauf.schritt(probe='confirmed'))
                for status in berichte:
                    report = P.decode_localization_report(json.dumps(status))
                    self.assertIsNotNone(report)
                    self.assertEqual(report['phase'], 'lost')
                    self.assertEqual(P.localization_user_text(report, fresh=True), text)
                    self.assertEqual(P.order_allowed(report, fresh=True), (False, text))
                    self.assertEqual(P.loss_end_message(report, fresh=True), ende)


if __name__ == '__main__':
    unittest.main()

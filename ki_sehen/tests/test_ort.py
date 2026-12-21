"""Ort gegen das Maßband (S-2, B3): Vergleich, Proben, Ablage und die Seite."""
import http.client
import io
import json
import math
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import ThreadingHTTPServer

import hilfe
from hilfe import MitOrdner

import ort_pruefen
from ort_pruefen import Dienst, Pruefung
from sehen import ort
from sehen.ort import FRONT_X_M, STANDARD_PLAN, Messung, Probe, Stelle


def messung(vorne, seitlich=0.0, dx=0.0, dy=0.0):
    stelle = Stelle(vorne, seitlich)
    x, y = ort.erwartet(stelle)
    return Messung(stelle, x + dx, y + dy, 0.75, 5, 0.6)


class Grundlagen(unittest.TestCase):

    def test_plan_und_grenzen(self):
        self.assertEqual(len(STANDARD_PLAN), 12)
        self.assertEqual(STANDARD_PLAN[0], Stelle(1.5, 0.3))
        self.assertEqual(ort.grenze_m(Stelle(1.5)), 0.05)
        self.assertEqual(ort.grenze_m(Stelle(2.0)), 0.10)
        self.assertEqual(ort.erwartet(Stelle(2.0, -0.3)), (FRONT_X_M + 2.0, -0.3))
        self.assertEqual(Stelle(2.0, 0.3).name(), '2,0 m, 0,30 m links')
        self.assertEqual(Stelle(2.5, -0.3).name(), '2,5 m, 0,30 m rechts')

    def test_plan_lesen(self):
        self.assertEqual(ort.plan_lesen('1,5 2', '0'), (Stelle(1.5), Stelle(2.0)))
        for vorne, seitlich in (('', '0'), ('x', '0'), ('0.1', '0'), ('2', '3'), ('2', '')):
            with self.subTest(vorne=vorne, seitlich=seitlich), self.assertRaises(ValueError):
                ort.plan_lesen(vorne, seitlich)

    def test_grenze_genau_auf_der_kante_zaehlt(self):
        self.assertTrue(messung(1.5, dx=0.05).ok)
        self.assertFalse(messung(1.5, dx=0.03, dy=0.041).ok)        # 5,1 cm
        self.assertTrue(messung(3.0, dx=-0.06, dy=0.08).ok)        # 10 cm
        self.assertAlmostEqual(messung(2.0, dx=0.03, dy=-0.04).abweichung, 0.05)


class Proben(unittest.TestCase):

    def uhr(self):
        zeit = [0.0]

        def lesen():
            return zeit[0]

        def schlafen(s):
            zeit[0] += s
        return lesen, schlafen

    def test_nur_frische_und_jede_einmal(self):
        antworten = iter([None, Probe(1, 0, 0, .5, 9.0), Probe(1, 0, 0, .5, 10.5), Probe(1, 0, 0, .5, 10.5),
                          Probe(2, 0, 0, .5, 11.0), Probe(3, 0, 0, .5, 12.0)])
        lesen, schlafen = self.uhr()
        proben = ort.proben_sammeln(lambda: next(antworten, None), ab_zeit=10.0, anzahl=3,
                                    uhr=lesen, schlafen=schlafen)
        self.assertEqual([p.zeit for p in proben], [10.5, 11.0, 12.0])

    def test_frist_endet_ohne_genug_proben(self):
        lesen, schlafen = self.uhr()
        proben = ort.proben_sammeln(lambda: Probe(1, 0, 0, .5, 1.0), ab_zeit=5.0, anzahl=5,
                                    frist_s=2.0, uhr=lesen, schlafen=schlafen)
        self.assertEqual(proben, [])
        self.assertGreaterEqual(lesen(), 2.0)

    def test_median_und_mindestzahl(self):
        stelle = Stelle(2.0)
        self.assertIsNone(ort.messung_aus_proben(stelle, [Probe(2.3, 0, .7, .5, 1), Probe(2.3, 0, .7, .5, 2)]))
        proben = [Probe(x, y, .7, w, z) for x, y, w, z in
                  ((2.27, 0.01, .5, 1), (2.29, 0.02, .6, 2), (3.50, 0.40, .4, 3))]
        m = ort.messung_aus_proben(stelle, proben)
        self.assertEqual((m.x, m.y, m.proben, m.wert), (2.29, 0.02, 3, .5))
        self.assertAlmostEqual(m.gemessen_vorne(), 2.02)


class Auswertung(unittest.TestCase):

    def test_b3_erst_wenn_alle_stellen_gemessen(self):
        plan = (Stelle(1.5), Stelle(3.0))
        a = ort.auswerten([messung(1.5, dx=0.02)], plan)
        self.assertIsNone(a['b3'])
        self.assertEqual((a['gemessen'], a['in_grenze']), (1, 1))
        self.assertTrue(ort.auswerten([messung(1.5, dx=0.02), messung(3.0, dx=0.09)], plan)['b3'])
        self.assertFalse(ort.auswerten([messung(1.5, dx=0.06), messung(3.0)], plan)['b3'])

    def test_hinweis_auf_neigung_bei_wachsender_abweichung(self):
        # Je Meter 6 cm zu weit: das Muster einer zu kleinen Neigung.
        messungen = [messung(v, s, dx=0.06 * (v - 1.0)) for v, s in ((1.5, 0), (2.0, 0), (2.5, 0), (3.0, 0))]
        a = ort.auswerten(messungen, tuple(m.stelle for m in messungen))
        self.assertAlmostEqual(a['steigung_dx'], 0.06)
        texte = ort.hinweise(a)
        self.assertEqual(len(texte), 1)
        self.assertIn('Neigung', texte[0])
        self.assertIn('zu weit', texte[0])

    def test_hinweis_auf_festen_versatz_und_ausrichtung(self):
        messungen = [messung(v, dx=-0.05, dy=0.04) for v in (1.5, 2.0, 3.0)]
        texte = ort.hinweise(ort.auswerten(messungen, tuple(m.stelle for m in messungen)))
        self.assertEqual(len(texte), 2)
        self.assertIn('5 cm zu nah', texte[0])
        self.assertIn('--front-x', texte[0])
        self.assertIn('links', texte[1])

    def test_keine_hinweise_bei_kleinen_fehlern(self):
        messungen = [messung(v, dx=0.01, dy=-0.01) for v in (1.5, 2.0, 3.0)]
        self.assertEqual(ort.hinweise(ort.auswerten(messungen, tuple(m.stelle for m in messungen))), [])

    def test_bericht(self):
        plan = (Stelle(1.5, 0.3), Stelle(3.0))
        text = ort.bericht([messung(1.5, 0.3, dx=0.07)], plan)
        self.assertIn('1,5 m, 0,30 m links', text)
        self.assertIn('NEIN', text)
        self.assertIn('noch nicht gemessen', text)
        self.assertIn('B3: offen, 1 von 2', text)
        self.assertIn('0,84 m', text)                 # Höhe über dem Boden: 0,75 + 0,09


class Ablage(MitOrdner):

    def test_nur_zahlen_und_zurueck(self):
        plan = (Stelle(1.5, 0.3), Stelle(2.0))
        pfad = self.ordner / 'unter' / 's2_ort.json'
        ort.speichern(pfad, [messung(1.5, 0.3, dx=0.01)], plan, {'front_x': 0.27})
        daten = json.loads(pfad.read_text(encoding='utf-8'))

        def nur_zahlen(wert):
            if isinstance(wert, dict):
                return all(isinstance(k, str) and nur_zahlen(v) for k, v in wert.items())
            if isinstance(wert, list):
                return all(nur_zahlen(v) for v in wert)
            return isinstance(wert, (int, float, bool))
        self.assertTrue(nur_zahlen(daten))
        messungen, gelesen = ort.laden(pfad)
        self.assertEqual(gelesen, plan)
        self.assertAlmostEqual(messungen[0].dx, 0.01)
        self.assertEqual(list(self.ordner.joinpath('unter').iterdir()), [pfad])


class Sucher(Dienst):
    """Nachgestellter Sucher: jede Frage eine neue Erkennung am selben Ort."""

    def __init__(self, x, y, bereit=True, start=100.0):
        self.x, self.y, self._bereit, self.zeit = x, y, bereit, start
        self.fragen = 0

    def bereit(self):
        return self._bereit

    def frage(self):
        self.fragen += 1
        self.zeit += 1.0
        return Probe(self.x, self.y, 0.75, 0.6, self.zeit)


class Seite(MitOrdner):

    def setUp(self):
        super().setUp()
        self.ablage = self.ordner / 's2_ort.json'
        self.plan = (Stelle(1.5, 0.3), Stelle(2.0))
        self.sucher = Sucher(FRONT_X_M + 1.52, 0.29)
        self.pruefung = Pruefung(self.plan, self.sucher, self.ablage, schluessel='geheim',
                                 wanduhr=lambda: self.sucher.zeit, frist_s=1.0)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), ort_pruefen.baue_bearbeiter(self.pruefung))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def frage(self, methode, pfad, daten=None, schluessel='geheim'):
        verbindung = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=10)
        koepfe = {'X-Schluessel': schluessel} if schluessel else {}
        verbindung.request(methode, pfad, body=None if daten is None else json.dumps(daten).encode(), headers=koepfe)
        antwort = verbindung.getresponse()
        inhalt = antwort.read()
        verbindung.close()
        return antwort.status, json.loads(inhalt) if inhalt.startswith(b'{') else inhalt

    def test_ohne_schluessel_nichts(self):
        for methode, pfad in (('GET', '/'), ('GET', '/live.jpg'), ('GET', '/api/zustand'),
                              ('POST', '/api/messen'), ('POST', '/api/verwerfen')):
            with self.subTest(pfad):
                self.assertEqual(self.frage(methode, pfad, {} if methode == 'POST' else None, schluessel=None)[0], 403)

    def test_seite_wird_ausgeliefert(self):
        status, inhalt = self.frage('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'/api/messen', inhalt)

    def test_messen_ablegen_verwerfen(self):
        status, daten = self.frage('POST', '/api/messen', {'stelle': 0})
        self.assertEqual(status, 200, daten)
        m = daten['messung']
        self.assertEqual(m['proben'], ort_pruefen.PROBEN_JE_STELLE)
        self.assertAlmostEqual(m['abweichung'], math.hypot(0.02, 0.01), places=3)
        self.assertTrue(m['ok'])
        status, zustand = self.frage('GET', '/api/zustand')
        self.assertEqual(zustand['stellen'][0]['messung']['ok'], True)
        self.assertIsNone(zustand['auswertung']['b3'])
        self.assertAlmostEqual(zustand['sicht']['vorne'], 1.52)
        self.assertTrue(self.ablage.exists())
        # Eine neue Prüfung liest die abgelegten Messungen wieder ein.
        wieder = Pruefung(self.plan, self.sucher, self.ablage)
        self.assertEqual(list(wieder.messungen), [Stelle(1.5, 0.3)])
        self.assertEqual(self.frage('POST', '/api/verwerfen', {'stelle': 0})[0], 200)
        self.assertEqual(self.frage('POST', '/api/verwerfen', {'stelle': 0})[0], 409)
        self.assertEqual(Pruefung(self.plan, self.sucher, self.ablage).messungen, {})

    def test_b3_ueber_die_seite(self):
        self.frage('POST', '/api/messen', {'stelle': 0})
        self.sucher.x, self.sucher.y = FRONT_X_M + 2.12, 0.0        # 12 cm zu weit: über der Grenze
        self.frage('POST', '/api/messen', {'stelle': 1})
        zustand = self.frage('GET', '/api/zustand')[1]
        self.assertIs(zustand['auswertung']['b3'], False)
        self.assertIn('B3 erfüllt: NEIN', zustand['bericht'])

    def test_falsche_stelle_und_sucher_aus(self):
        for eingabe in ({}, {'stelle': 2}, {'stelle': -1}, {'stelle': True}, {'stelle': '0'}):
            with self.subTest(eingabe=eingabe):
                self.assertEqual(self.frage('POST', '/api/messen', eingabe)[0], 400)
        self.sucher._bereit = False
        status, daten = self.frage('POST', '/api/messen', {'stelle': 0})
        self.assertEqual(status, 503)
        self.assertIn('ki_sehen_sucher', daten['fehler'])

    def test_alte_erkennung_zaehlt_nicht(self):
        # Der Sucher antwortet nur noch aus dem Gedächtnis, mit dem Stempel von vorhin.
        alt = Probe(FRONT_X_M + 1.5, 0.3, 0.75, 0.6, 50.0)
        self.sucher.frage = lambda: alt
        status, daten = self.frage('POST', '/api/messen', {'stelle': 0})
        self.assertEqual(status, 503)
        self.assertIn('Nur 0 frische Erkennungen', daten['fehler'])
        self.assertFalse(self.ablage.exists())

    def test_zweite_messung_gleichzeitig_abgelehnt(self):
        self.pruefung._sperre.acquire()
        try:
            self.assertEqual(self.frage('POST', '/api/messen', {'stelle': 0})[0], 409)
        finally:
            self.pruefung._sperre.release()


class Start(MitOrdner):

    def lauf(self, *argumente):
        aus, fehler = io.StringIO(), io.StringIO()
        with redirect_stdout(aus), redirect_stderr(fehler):
            code = ort_pruefen.main(list(argumente))
        return code, aus.getvalue(), fehler.getvalue()

    def test_ablage_im_repository_abgelehnt(self):
        code, _, fehler = self.lauf('--ablage', str(hilfe.ORDNER / 's2_ort.json'), '--bericht')
        self.assertEqual(code, 2)
        self.assertIn('Repository', fehler)

    def test_bericht_ohne_ros(self):
        pfad = self.ordner / 's2_ort.json'
        plan = (Stelle(1.5), Stelle(2.0))
        ort.speichern(pfad, [messung(1.5, dx=0.01), messung(2.0, dy=0.02)], plan)
        code, aus, _ = self.lauf('--ablage', str(pfad), '--bericht')
        self.assertEqual(code, 0)
        self.assertIn('B3 erfüllt: ja (2 von 2', aus)
        ort.speichern(pfad, [messung(1.5, dx=0.01)], plan)
        self.assertEqual(self.lauf('--ablage', str(pfad), '--bericht')[0], 1)

    def test_bericht_ohne_ablage(self):
        code, _, fehler = self.lauf('--ablage', str(self.ordner / 'fehlt.json'), '--bericht')
        self.assertEqual(code, 2)
        self.assertIn('nicht lesbar', fehler)

    def test_ohne_ros_klare_meldung(self):
        with hilfe.module_ersetzen({'rclpy': None}):
            code, _, fehler = self.lauf('--ablage', str(self.ordner / 'o.json'))
        self.assertEqual(code, 2)
        self.assertIn('ROS 2 fehlt', fehler)


if __name__ == '__main__':
    unittest.main()

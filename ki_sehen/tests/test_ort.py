"""Ort gegen das Maßband (S-2, B3): Schätzung der Aufstellung, Proben,
Ablage und die Seite."""
import http.client
import io
import json
import math
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest import mock

import hilfe
from hilfe import MitOrdner

import ort_pruefen
from ort_pruefen import Dienst, Pruefung
from sehen import ort
from sehen.ort import ABSTAND_MARKEN_M, FRONT_X_M, MARKEN, Ablage, Messung, Probe

S = ABSTAND_MARKEN_M


def aufstellung(abstand, richtung_grad=0.0, schraeg_grad=0.0):
    """Wahre Orte der drei Marken in base_link, wenn Amadeus schräg steht."""
    r, k = math.radians(richtung_grad), math.radians(schraeg_grad)
    mitte = (FRONT_X_M + abstand * math.cos(r), abstand * math.sin(r))
    kante = (math.sin(k), math.cos(k))          # entlang der Tischkante nach links
    return {m: (mitte[0] + m * S * kante[0], mitte[1] + m * S * kante[1]) for m in MARKEN}


def weiter(punkte, um):
    """Alle Punkte von der Gehäusefront aus um ``um`` Meter weiter weg."""
    aus = {}
    for m, (x, y) in punkte.items():
        d = math.hypot(x - FRONT_X_M, y)
        aus[m] = (FRONT_X_M + (x - FRONT_X_M) * (d + um) / d, y * (d + um) / d)
    return aus


def messungen(platz, punkte):
    return [Messung(platz, m, x, y, 0.75, 5, 0.6) for m, (x, y) in punkte.items()]


def mit_neigungsfehler(abstaende, grad, kamera=(0.15, 0.0, 1.25), z=0.71):
    """Was der Sucher meldet, wenn cam_pitch um ``grad`` zu groß angegeben ist:
    Alle Orte sind um die Kamera (oak.launch.py) gedreht."""
    c, s = math.cos(math.radians(grad)), math.sin(math.radians(grad))
    alles = []
    for platz, abstand in enumerate(abstaende):
        for marke, (x, y) in aufstellung(abstand).items():
            dx, dz = x - kamera[0], z - kamera[2]
            alles.append(Messung(platz, marke, kamera[0] + dx * c + dz * s, y,
                                 kamera[2] + dz * c - dx * s, 5, 0.6))
    return alles


class Aufstellung(unittest.TestCase):

    def test_schraeg_stehen_kostet_nichts(self):
        for richtung, schraeg in ((0, 0), (6, -8), (-10, 15)):
            with self.subTest(richtung=richtung, schraeg=schraeg):
                e = ort.platz_auswerten(2.0, aufstellung(2.0, richtung, schraeg))
                self.assertTrue(all(w['abweichung'] < 1e-9 for w in e['marken'].values()))
                self.assertAlmostEqual(e['schraeg_grad'], abs(schraeg), places=6)
                self.assertAlmostEqual(e['fehler_entfernung'], 0.0, places=9)

    def test_entfernungsfehler_bleibt_sichtbar(self):
        e = ort.platz_auswerten(2.0, weiter(aufstellung(2.0, 5, 10), 0.04))
        self.assertAlmostEqual(e['fehler_entfernung'], 0.04, places=6)
        for w in e['marken'].values():
            self.assertAlmostEqual(w['abweichung'], 0.04, delta=0.002)
        self.assertTrue(all(w['ok'] for w in e['marken'].values()))           # Grenze 10 cm

    def test_nah_gilt_die_engere_grenze(self):
        e = ort.platz_auswerten(1.52, weiter(aufstellung(1.52), 0.06))
        self.assertEqual(e['grenze'], 0.05)
        self.assertFalse(any(w['ok'] for w in e['marken'].values()))
        self.assertEqual(ort.grenze_m(1.75), 0.05)
        self.assertEqual(ort.grenze_m(1.9), 0.10)

    def test_seitlicher_fehler_einer_tasse_bleibt_sichtbar(self):
        punkte = aufstellung(2.5, 4, 6)
        punkte[1] = (punkte[1][0], punkte[1][1] + 0.12)
        e = ort.platz_auswerten(2.5, punkte)
        self.assertGreater(e['marken'][1]['abweichung'], 0.07)
        self.assertGreater(e['abstaende'][1], S + 0.08)

    def test_ohne_mass_oder_mitte_keine_wertung(self):
        punkte = aufstellung(2.0)
        self.assertIsNone(ort.platz_auswerten(None, punkte))
        self.assertIsNone(ort.platz_auswerten(2.0, {1: punkte[1], -1: punkte[-1]}))
        nur_mitte = ort.platz_auswerten(2.0, {0: (FRONT_X_M + 2.03, 0.1)})
        self.assertAlmostEqual(nur_mitte['marken'][0]['abweichung'], math.hypot(2.03, 0.1) - 2.0, places=9)
        self.assertIsNone(nur_mitte['schraeg_grad'])

    def test_zahlen_lesen(self):
        self.assertEqual(ort.zahl_lesen('1,52'), 1.52)
        self.assertEqual(ort.zahl_lesen(' 2.5 m'), 2.5)
        self.assertEqual(ort.plaetze_lesen('1,5 2'), (1.5, 2.0))
        for falsch in ('', 'x', True, float('nan')):
            with self.subTest(falsch=falsch), self.assertRaises(ValueError):
                ort.zahl_lesen(falsch)
        with self.assertRaises(ValueError):
            ort.abstand_pruefen(0.2)
        with self.assertRaises(ValueError):
            ort.plaetze_lesen(' ')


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
        self.assertIsNone(ort.messung_aus_proben(0, 0, [Probe(2.3, 0, .7, .5, 1), Probe(2.3, 0, .7, .5, 2)]))
        proben = [Probe(x, y, .7, w, z) for x, y, w, z in
                  ((2.27, 0.01, .5, 1), (2.29, 0.02, .6, 2), (3.50, 0.40, .4, 3))]
        m = ort.messung_aus_proben(1, -1, proben)
        self.assertEqual((m.platz, m.marke, m.x, m.y, m.proben, m.wert), (1, -1, 2.29, 0.02, 3, .5))
        self.assertAlmostEqual(m.entfernung(), math.hypot(2.02, 0.02))


class Auswertung(unittest.TestCase):

    def test_b3_erst_wenn_alles_gemessen(self):
        a = ort.auswerten([1.5, 2.5], messungen(0, aufstellung(1.5, 3, 5)))
        self.assertIsNone(a['b3'])
        self.assertEqual((a['noetig'], a['gemessen'], a['in_grenze']), (6, 3, 3))
        alles = messungen(0, aufstellung(1.5, 3, 5)) + messungen(1, weiter(aufstellung(2.5, -2, 9), 0.08))
        self.assertTrue(ort.auswerten([1.5, 2.5], alles)['b3'])
        alles = messungen(0, weiter(aufstellung(1.5), 0.06)) + messungen(1, aufstellung(2.5))
        self.assertFalse(ort.auswerten([1.5, 2.5], alles)['b3'])
        self.assertIsNone(ort.auswerten([1.5, None], alles)['b3'])            # Maß fehlt

    def test_wachsende_entfernung_heisst_massstab_der_tiefe(self):
        # Je Meter 6 cm zu weit, Höhe überall gleich: das macht keine falsche Neigung.
        abstaende = [1.5, 2.0, 2.5, 3.0]
        alles = [m for i, d in enumerate(abstaende)
                 for m in messungen(i, weiter(aufstellung(d, 2, 7), 0.06 * (d - 1.0)))]
        a = ort.auswerten(abstaende, alles)
        self.assertAlmostEqual(a['steigung_entfernung'], 0.06, places=6)
        texte = ort.hinweise(a)
        self.assertEqual(len(texte), 1)
        self.assertIn('Maßstabsfehler der Tiefe', texte[0])
        self.assertIn('depth_scale', texte[0])
        self.assertNotIn('wiederholen', texte[0], 'die Neigung ist nicht schuld')

    def test_falsche_neigung_zeigt_sich_in_der_hoehe(self):
        abstaende = [1.5, 2.0, 2.5, 3.0]
        for grad, richtung, wort in ((3, 'tiefer', 'flacher'), (-3, 'höher', 'steiler')):
            with self.subTest(grad=grad):
                a = ort.auswerten(abstaende, mit_neigungsfehler(abstaende, grad))
                self.assertAlmostEqual(a['steigung_hoehe'], -math.tan(math.radians(grad)), delta=0.002)
                self.assertLess(abs(a['steigung_entfernung']), 0.005)     # waagerecht fast überall gleich
                texte = ort.hinweise(a)
                self.assertIn(richtung, texte[0])
                self.assertIn(f'etwa 3° {wort} als mit cam_pitch', texte[0])
                self.assertFalse(any('Das spricht für einen festen Versatz' in t for t in texte))

    def test_kleiner_neigungsfehler_bleibt_ohne_hinweis(self):
        abstaende = [1.5, 2.0, 2.5, 3.0]
        a = ort.auswerten(abstaende, mit_neigungsfehler(abstaende, 1))
        self.assertTrue(a['b3'])
        self.assertAlmostEqual(a['mittel_entfernung'], -0.01, delta=0.003)   # etwa 1 cm je Grad
        self.assertEqual(ort.hinweise(a), [])

    def test_hoehe_zaehlt_erst_bei_genug_abstand_der_plaetze(self):
        nah = [1.5, 2.0, None]
        self.assertIsNone(ort.auswerten(nah, mit_neigungsfehler([1.5, 2.0], 5))['steigung_hoehe'])
        self.assertIsNone(ort.auswerten([None, None], [])['steigung_hoehe'])
        self.assertIsNotNone(ort.auswerten([1.5, 2.4], mit_neigungsfehler([1.5, 2.4], 5))['steigung_hoehe'])

    def test_hinweis_auf_festen_versatz_und_marken(self):
        abstaende = [1.5, 2.5]
        alles = []
        for i, d in enumerate(abstaende):
            punkte = weiter(aufstellung(d), -0.05)
            punkte[1] = (punkte[1][0], punkte[1][1] + 0.04)
            punkte[-1] = (punkte[-1][0], punkte[-1][1] - 0.04)
            alles += messungen(i, punkte)
        texte = ort.hinweise(ort.auswerten(abstaende, alles))
        self.assertEqual(len(texte), 2)
        self.assertIn('5 cm zu klein', texte[0])
        self.assertIn('--front-x', texte[0])
        self.assertIn('zu weit auseinander', texte[1])

    def test_keine_hinweise_bei_kleinen_fehlern(self):
        alles = messungen(0, weiter(aufstellung(1.5), 0.01)) + messungen(1, weiter(aufstellung(3.0), 0.02))
        self.assertEqual(ort.hinweise(ort.auswerten([1.5, 3.0], alles)), [])

    def test_bericht(self):
        alles = messungen(0, weiter(aufstellung(1.5, 0, 12), 0.07))[:2]
        text = ort.bericht([1.5, None], alles, (1.5, 3.0))
        self.assertRegex(text, r'Standplatz 1 \(etwa 1,5 m\): Maßband 1,50 m, Grenze 5 cm, Amadeus 1[12]° schräg')
        self.assertIn('in Grenze NEIN', text)
        self.assertIn('Standplatz 2 (etwa 3,0 m): Maß fehlt', text)
        self.assertIn('noch nicht gemessen', text)
        self.assertIn('B3: offen, 2 von 6', text)
        self.assertIn('je Standplatz: 1: 0,84 m\n', text)     # 0,75 + 0,09; Platz 2 fehlt noch
        self.assertIn('Nicht geprüft', text)


class Ablagetest(MitOrdner):

    def test_nur_zahlen_und_zurueck(self):
        pfad = self.ordner / 'unter' / 's2_ort.json'
        stand = Ablage((1.5, 2.0), [1.52, None], messungen(0, aufstellung(1.52)))
        ort.speichern(pfad, stand)
        daten = json.loads(pfad.read_text(encoding='utf-8'))

        def nur_zahlen(wert):
            if isinstance(wert, dict):
                return all(isinstance(k, str) and nur_zahlen(v) for k, v in wert.items())
            if isinstance(wert, list):
                return all(nur_zahlen(v) for v in wert)
            return wert is None or isinstance(wert, (int, float, bool))
        self.assertTrue(nur_zahlen(daten))
        gelesen = ort.laden(pfad)
        self.assertEqual((gelesen.ungefaehr, gelesen.abstaende), ((1.5, 2.0), [1.52, None]))
        self.assertEqual(len(gelesen.messungen), 3)
        self.assertEqual(list(self.ordner.joinpath('unter').iterdir()), [pfad])

    def test_altes_format_wird_abgelehnt(self):
        pfad = self.ordner / 'alt.json'
        pfad.write_text(json.dumps({'schema_version': 1, 'plan': [], 'messungen': []}), encoding='utf-8')
        with self.assertRaises(ValueError):
            ort.laden(pfad)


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


class Einmal(unittest.TestCase):
    """Eine Tasse gegen das Maßband, ohne Seite (``--einmal``)."""

    def lauf(self, entfernung, mass, antwortet=True):
        sucher = Sucher(FRONT_X_M + entfernung, 0.0)
        if not antwortet:
            sucher.frage = lambda: None
        aus, fehler = io.StringIO(), io.StringIO()
        with redirect_stdout(aus), redirect_stderr(fehler):
            code = ort_pruefen.einmal(sucher, mass, frist_s=0.5, wanduhr=lambda: 100.0)
        return code, aus.getvalue(), fehler.getvalue()

    def test_passt_und_passt_nicht(self):
        code, aus, _ = self.lauf(3.05, 2.96)
        self.assertEqual(code, 0)
        self.assertIn('Tasse 3,05 m von der Gehäusefront, Maßband 2,96 m, Abweichung 9,0 cm, Grenze 10 cm: passt', aus)
        code, aus, _ = self.lauf(1.44, 1.50)
        self.assertEqual(code, 1)
        self.assertIn('Abweichung -6,0 cm, Grenze 5 cm: PASST NICHT', aus)

    def test_ohne_massband_genuegt_gefunden(self):
        code, aus, _ = self.lauf(2.04, None)
        self.assertEqual((code, aus), (0, 'Tasse gefunden, 2,04 m von der Gehäusefront (ohne Maßband).\n'))

    def test_ohne_erkennung(self):
        code, aus, fehler = self.lauf(1.5, 1.5, antwortet=False)
        self.assertEqual((code, aus), (1, ''))
        self.assertIn('Keine Tasse gemessen', fehler)


class Dauerprobe(unittest.TestCase):
    """Eine Weile suchen lassen und die Funde zählen (``--dauer``)."""

    def lauf(self, sieht):
        """``sieht(t)``: Zeit des letzten Funds zur Zeit t, None ohne Fund."""
        t = [0.0]
        sucher = Sucher(FRONT_X_M + 1.54, 0.0)
        ort_ = sucher.frage()

        def frage():
            zeit = sieht(t[0])
            return None if zeit is None else Probe(ort_.x + 0.02 * (int(zeit) % 2), ort_.y, ort_.z, ort_.wert, 1000.0 + zeit)

        def schlafen(s):
            t[0] += s
        sucher.frage = frage
        aus = io.StringIO()
        with redirect_stdout(aus):
            code = ort_pruefen.dauerprobe(sucher, 120.0, uhr=lambda: t[0], schlafen=schlafen, wanduhr=lambda: 1000.0)
        return code, aus.getvalue()

    def test_stetig(self):
        code, aus = self.lauf(lambda t: int(t) + 0.5)
        self.assertEqual(code, 0)
        self.assertRegex(aus, r'^120 s gesucht: 1[12]\d Funde, (59|60) je Minute, längste Lücke 1,[0-5] s\. '
                              r'Entfernung 1,5[46] m, neun von zehn zwischen 1,54 und 1,56 m\. Das genügt\.$')

    def test_anfangs_gut_dann_nichts(self):
        """So war es am 27.12.2026: Nach einer halben Minute kam nichts mehr."""
        code, aus = self.lauf(lambda t: min(int(t), 30) + 0.5)
        self.assertEqual(code, 1)
        self.assertRegex(aus, r'längste Lücke (89|90),\d s')
        self.assertIn('Das genügt NICHT.', aus)

    def test_gedaechtnis_von_vorher_zaehlt_nicht(self):
        code, aus = self.lauf(lambda t: -5.0)
        self.assertEqual(code, 1)
        self.assertIn('0 Funde', aus)
        self.assertEqual(self.lauf(lambda t: None)[0], 1)


class Seite(MitOrdner):

    def setUp(self):
        super().setUp()
        self.ablage = self.ordner / 's2_ort.json'
        self.orte = aufstellung(1.5, 4, 9)
        self.sucher = Sucher(*self.orte[0])
        self.pruefung = Pruefung((1.5, 2.5), self.sucher, self.ablage, schluessel='geheim',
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

    def messen(self, platz, marke, ort_xy):
        self.sucher.x, self.sucher.y = ort_xy
        return self.frage('POST', '/api/messen', {'platz': platz, 'marke': marke})

    def test_ohne_schluessel_nichts(self):
        for methode, pfad in (('GET', '/'), ('GET', '/live.jpg'), ('GET', '/api/zustand'),
                              ('POST', '/api/messen'), ('POST', '/api/verwerfen'), ('POST', '/api/abstand')):
            with self.subTest(pfad):
                self.assertEqual(self.frage(methode, pfad, {} if methode == 'POST' else None, schluessel=None)[0], 403)

    def test_seite_wird_ausgeliefert(self):
        status, inhalt = self.frage('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'/api/abstand', inhalt)

    def test_mass_messen_verwerfen(self):
        status, daten = self.frage('POST', '/api/abstand', {'platz': 0, 'abstand': '1,5'})
        self.assertEqual((status, daten['abstand']), (200, 1.5))
        for marke in MARKEN:
            status, daten = self.messen(0, marke, self.orte[marke])
            self.assertEqual(status, 200, daten)
            self.assertEqual(daten['proben'], ort_pruefen.PROBEN_JE_STELLE)
        zustand = self.frage('GET', '/api/zustand')[1]
        platz = zustand['plaetze'][0]
        self.assertAlmostEqual(platz['schraeg_grad'], 9.0, places=1)
        self.assertTrue(all(m['ok'] and m['abweichung'] < 0.001 for m in platz['marken']))
        self.assertIsNone(zustand['auswertung']['b3'])                        # Standplatz 2 fehlt
        rechts = self.orte[-1]                                                # zuletzt gemessen
        self.assertAlmostEqual(zustand['sicht']['entfernung'], math.hypot(rechts[0] - FRONT_X_M, rechts[1]), places=3)
        # Eine neue Prüfung liest das Abgelegte wieder ein.
        wieder = Pruefung((1.5, 2.5), self.sucher, self.ablage)
        self.assertEqual((wieder.stand.abstaende, len(wieder.stand.messungen)), ([1.5, None], 3))
        self.assertEqual(self.frage('POST', '/api/verwerfen', {'platz': 0, 'marke': 1})[0], 200)
        self.assertEqual(self.frage('POST', '/api/verwerfen', {'platz': 0, 'marke': 1})[0], 409)
        self.assertEqual(self.frage('POST', '/api/verwerfen', {'platz': 0})[0], 200)
        leer = Pruefung((1.5, 2.5), self.sucher, self.ablage).stand
        self.assertEqual((leer.abstaende, leer.messungen), ([None, None], []))

    def test_b3_ueber_die_seite(self):
        self.frage('POST', '/api/abstand', {'platz': 0, 'abstand': 1.5})
        self.frage('POST', '/api/abstand', {'platz': 1, 'abstand': 2.5})
        for marke in MARKEN:
            self.messen(0, marke, self.orte[marke])
        fern = weiter(aufstellung(2.5, -3, 4), 0.12)                          # 12 cm zu weit
        for marke in MARKEN:
            self.messen(1, marke, fern[marke])
        zustand = self.frage('GET', '/api/zustand')[1]
        self.assertIs(zustand['auswertung']['b3'], False)
        self.assertEqual(zustand['auswertung']['in_grenze'], 3)
        self.assertIn('B3 erfüllt: NEIN', zustand['bericht'])

    def test_falsche_eingaben(self):
        for pfad, eingabe in (('/api/messen', {}), ('/api/messen', {'platz': 2, 'marke': 0}),
                              ('/api/messen', {'platz': 0, 'marke': 2}), ('/api/messen', {'platz': True, 'marke': 0}),
                              ('/api/messen', {'platz': 0, 'marke': True}),
                              ('/api/abstand', {'platz': 0}), ('/api/abstand', {'platz': 0, 'abstand': 'x'}),
                              ('/api/abstand', {'platz': 0, 'abstand': 9}), ('/api/verwerfen', {'platz': -1})):
            with self.subTest(pfad=pfad, eingabe=eingabe):
                self.assertEqual(self.frage('POST', pfad, eingabe)[0], 400)

    def test_sucher_aus(self):
        self.sucher._bereit = False
        status, daten = self.frage('POST', '/api/messen', {'platz': 0, 'marke': 0})
        self.assertEqual(status, 503)
        self.assertIn('ki_sehen_sucher', daten['fehler'])

    def test_alte_erkennung_zaehlt_nicht(self):
        # Der Sucher antwortet nur noch aus dem Gedächtnis, mit dem Stempel von vorhin.
        alt = Probe(FRONT_X_M + 1.5, 0.0, 0.75, 0.6, 50.0)
        self.sucher.frage = lambda: alt
        status, daten = self.frage('POST', '/api/messen', {'platz': 0, 'marke': 0})
        self.assertEqual(status, 503)
        self.assertIn('Nur 0 frische Erkennungen', daten['fehler'])
        self.assertFalse(self.ablage.exists())

    def test_zweite_messung_gleichzeitig_abgelehnt(self):
        self.pruefung._sperre.acquire()
        try:
            self.assertEqual(self.frage('POST', '/api/messen', {'platz': 0, 'marke': 0})[0], 409)
        finally:
            self.pruefung._sperre.release()

    def test_andere_standplaetze_als_in_der_ablage(self):
        self.frage('POST', '/api/abstand', {'platz': 0, 'abstand': 1.5})
        with self.assertRaises(ValueError):
            Pruefung((1.5, 2.0, 2.5), self.sucher, self.ablage)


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
        alles = messungen(0, aufstellung(1.5, 2, 5)) + messungen(1, weiter(aufstellung(2.0), 0.03))
        ort.speichern(pfad, Ablage((1.5, 2.0), [1.5, 2.0], alles))
        code, aus, _ = self.lauf('--ablage', str(pfad), '--bericht')
        self.assertEqual(code, 0)
        self.assertIn('B3 erfüllt: ja (6 von 6', aus)
        ort.speichern(pfad, Ablage((1.5, 2.0), [1.5, None], alles))
        self.assertEqual(self.lauf('--ablage', str(pfad), '--bericht')[0], 1)

    def test_bericht_ohne_ablage(self):
        code, _, fehler = self.lauf('--ablage', str(self.ordner / 'fehlt.json'), '--bericht')
        self.assertEqual(code, 2)
        self.assertIn('nicht lesbar', fehler)

    def test_falsche_angaben(self):
        for argumente in (('--plaetze', 'x'), ('--abstand-marken', '0.01'), ('--front-x', '2')):
            with self.subTest(argumente=argumente):
                self.assertEqual(self.lauf('--ablage', str(self.ordner / 'o.json'), *argumente, '--bericht')[0], 2)

    def test_ohne_seite_kein_live_bild_und_ohne_sucher_gleich_schluss(self):
        t, eingaenge = [0.0], []
        uhr = SimpleNamespace(monotonic=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + s))
        with mock.patch.object(ort_pruefen, 'time', uhr), mock.patch.object(
                ort_pruefen, 'ros_starten', lambda eingang, *_: eingaenge.append(eingang) or (Dienst(), lambda: None)):
            for argumente in (['--dauer', '300'], ['--einmal']):
                code, _, fehler = self.lauf('--ablage', str(self.ordner / 'o.json'), *argumente)
                self.assertEqual(code, 2)
                self.assertIn('Der Sucher antwortet nicht', fehler)
        self.assertEqual(eingaenge, [None, None], 'das Live-Bild kostet WLAN')
        self.assertLess(t[0], 25.0)
        self.assertEqual(self.lauf('--ablage', str(self.ordner / 'o.json'), '--dauer', '5')[0], 2)

    def test_ohne_ros_klare_meldung(self):
        with hilfe.module_ersetzen({'rclpy': None}):
            code, _, fehler = self.lauf('--ablage', str(self.ordner / 'o.json'))
        self.assertEqual(code, 2)
        self.assertIn('ROS 2 fehlt', fehler)


if __name__ == '__main__':
    unittest.main()

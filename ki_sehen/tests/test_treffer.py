"""Zuordnung und Kennzahlen: IoU, B1, B2, Schwellensuche, Paar Sucher + Prüfer."""
import unittest
from pathlib import Path

import hilfe  # noqa: F401  (setzt den Suchpfad, auch wenn diese Datei allein läuft)

from sehen.bildsatz import Bild, Bildsatz, Klasse, Objekt
from sehen.treffer import (Grenzen, Treffer, b1_eingehalten, b2_belegt, b2_eingehalten, bestaetigen,
                           eine_klasse_je_ort, grau_entfernen, iou, paar_suchen, raster, schwelle_suchen,
                           treffer_regeln, zaehlen, zeit_kennzahlen, zuordnen)

R = (100.0, 100.0, 200.0, 200.0)
WOANDERS = (400.0, 20.0, 460.0, 80.0)


def satz(bilder):
    return Bildsatz(Path('/nirgends'), [Klasse('Tasse', ('cup',)), Klasse('Flasche', ('bottle',), False)], bilder)


def bild(name, entfernung=None, tassen=1, geprueft=True, flasche=False):
    objekte = [Objekt('Tasse', R)] * tassen + ([Objekt('Flasche', WOANDERS)] if flasche else [])
    return Bild(name, 640, 360, entfernung, geprueft, list(objekte))


class Ueberdeckung(unittest.TestCase):
    def test_iou(self):
        self.assertEqual(iou(R, R), 1.0)
        self.assertEqual(iou(R, WOANDERS), 0.0)
        self.assertAlmostEqual(iou(R, (150, 100, 250, 200)), 1 / 3)
        self.assertEqual(iou(R, (200, 100, 300, 200)), 0.0)          # nur die Kante berührt

    def test_zuordnen(self):
        treffer = [Treffer('Tasse', 0.9, R), Treffer('Tasse', 0.8, (105, 105, 205, 205)),
                   Treffer('Tasse', 0.7, WOANDERS)]
        gefunden, fehl = zuordnen([R], treffer, 0.3)
        self.assertEqual(gefunden, [True])
        self.assertEqual(fehl, 1, 'der zweite Rahmen auf derselben Tasse ist kein Fehltreffer')

    def test_jeder_treffer_findet_nur_einen_gegenstand(self):
        zwei = [R, (300.0, 100.0, 400.0, 200.0)]
        gefunden, fehl = zuordnen(zwei, [Treffer('Tasse', 0.9, R)], 0.3)
        self.assertEqual((gefunden, fehl), ([True, False], 0))


class Zaehlen(unittest.TestCase):
    def setUp(self):
        self.satz = satz([bild('nah.jpg', 1.5), bild('fern.jpg', 3.0), bild('grenze.jpg', 2.0),
                          bild('ohne_angabe.jpg', None), bild('leer.jpg', None, tassen=0),
                          bild('nur_flasche.jpg', None, tassen=0, flasche=True),
                          bild('offen.jpg', 1.0, geprueft=False)])
        self.treffer = {
            'nah.jpg': [Treffer('Tasse', 0.8, R)],
            'fern.jpg': [Treffer('Tasse', 0.3, R), Treffer('Tasse', 0.6, WOANDERS)],
            'grenze.jpg': [Treffer('Flasche', 0.9, R)],                 # falsche Klasse
            'leer.jpg': [Treffer('Tasse', 0.4, WOANDERS)],
            'nur_flasche.jpg': [Treffer('Flasche', 0.9, WOANDERS)],
            'offen.jpg': [Treffer('Tasse', 0.9, WOANDERS)],             # ungeprüft: zählt nicht
        }

    def test_baender_und_bilder_ohne(self):
        z = zaehlen(self.satz, self.treffer, 0.25)
        self.assertEqual(z.vorhanden, {'nah': 2, 'fern': 1, 'ohne_angabe': 1})
        self.assertEqual(z.gefunden, {'nah': 1, 'fern': 1, 'ohne_angabe': 0})
        self.assertEqual((z.bilder_ohne, z.bilder_ohne_falsch), (2, 1))
        self.assertEqual(z.fehltreffer_mit, 1)
        self.assertEqual(z.je_entfernung, {1.5: [1, 1], 3.0: [1, 1], 2.0: [0, 1]})
        self.assertEqual(z.anteil('nah'), 0.5)

    def test_schwelle_wirkt(self):
        z = zaehlen(self.satz, self.treffer, 0.5)
        self.assertEqual(z.gefunden['fern'], 0)
        self.assertEqual(z.bilder_ohne_falsch, 0)
        self.assertEqual(z.fehltreffer_mit, 1)

    def test_grenze_zwischen_nah_und_fern_ist_einstellbar(self):
        z = zaehlen(self.satz, self.treffer, 0.25, Grenzen(nah_bis_m=1.0))
        self.assertEqual(z.vorhanden, {'nah': 0, 'fern': 3, 'ohne_angabe': 1})

    def test_kriterien(self):
        g = Grenzen()
        z = zaehlen(self.satz, self.treffer, 0.5)
        self.assertEqual(b1_eingehalten(z, g), {'nah': False, 'fern': False})
        self.assertTrue(b2_eingehalten(z, g))
        self.assertFalse(b2_belegt(z, g), 'zwei Bilder ohne Gegenstand belegen nichts')
        leer = zaehlen(satz([]), {}, 0.5)
        self.assertEqual(b1_eingehalten(leer, g), {'nah': None, 'fern': None})


class Schwelle(unittest.TestCase):
    def test_kleinste_schwelle_die_b2_einhaelt(self):
        bilder = [bild(f'p{i}.jpg', 1.0) for i in range(10)] + [bild(f'n{i}.jpg', None, 0) for i in range(60)]
        treffer = {f'p{i}.jpg': [Treffer('Tasse', 0.30 + i * 0.05, R)] for i in range(10)}
        treffer['n0.jpg'] = [Treffer('Tasse', 0.42, WOANDERS)]
        treffer['n1.jpg'] = [Treffer('Tasse', 0.36, WOANDERS)]
        z = schwelle_suchen(satz(bilder), treffer)
        # ein falsches Bild von 60 ist erlaubt (1,7 %), zwei nicht
        self.assertAlmostEqual(z.schwelle, 0.37)
        self.assertEqual(z.bilder_ohne_falsch, 1)
        self.assertEqual(z.gefunden['nah'], 8)
        self.assertTrue(b2_belegt(z, Grenzen()))

    def test_keine_schwelle_haelt_b2_ein(self):
        bilder = [bild('p.jpg', 1.0)] + [bild(f'n{i}.jpg', None, 0) for i in range(4)]
        treffer = {f'n{i}.jpg': [Treffer('Tasse', 0.99, WOANDERS)] for i in range(2)}
        z = schwelle_suchen(satz(bilder), treffer, schwellen=raster(0.1, 0.9, 0.1))
        self.assertFalse(b2_eingehalten(z, Grenzen()))
        self.assertEqual((z.schwelle, z.bilder_ohne_falsch), (0.1, 2))

    def test_raster(self):
        self.assertEqual(raster(0.1, 0.3, 0.1), [0.1, 0.2, 0.3])
        self.assertEqual(len(raster()), 91)


class Paar(unittest.TestCase):
    def setUp(self):
        self.bilder = [bild(f'p{i}.jpg', 1.0) for i in range(6)] + [bild(f'n{i}.jpg', None, 0) for i in range(60)]
        # Der Sucher findet alles, erfindet aber auf zehn leeren Bildern etwas.
        self.sucher = {f'p{i}.jpg': [Treffer('Tasse', 0.3, R)] for i in range(6)}
        self.sucher.update({f'n{i}.jpg': [Treffer('Tasse', 0.5, WOANDERS)] for i in range(10)})
        # Der Prüfer bestätigt nur die echten Tassen.
        self.pruefer = {f'p{i}.jpg': [Treffer('Tasse', 0.7, (102, 98, 205, 204))] for i in range(6)}
        self.pruefer['n0.jpg'] = [Treffer('Flasche', 0.9, WOANDERS)]

    def test_sucher_allein_verliert_die_tassen(self):
        z = schwelle_suchen(satz(self.bilder), self.sucher)
        self.assertEqual(z.gefunden['nah'], 0)

    def test_bestaetigen(self):
        ergebnis, aufrufe = bestaetigen(self.sucher, self.pruefer, 0.2, 0.5, 0.3, ['Tasse'])
        self.assertEqual(sorted(ergebnis), [f'p{i}.jpg' for i in range(6)])
        self.assertEqual(aufrufe, 16)
        ergebnis, aufrufe = bestaetigen(self.sucher, self.pruefer, 0.4, 0.5, 0.3, ['Tasse'])
        self.assertEqual((ergebnis, aufrufe), ({}, 10))
        ergebnis, _ = bestaetigen(self.sucher, self.pruefer, 0.2, 0.8, 0.3, ['Tasse'])
        self.assertEqual(ergebnis, {}, 'der Prüfer liegt unter seiner Schwelle')

    def test_paar_findet_alles_ohne_falsche_treffer(self):
        paar = paar_suchen(satz(self.bilder), self.sucher, self.pruefer)
        self.assertEqual(paar.zaehlung.gefunden['nah'], 6)
        self.assertEqual(paar.zaehlung.bilder_ohne_falsch, 0)
        self.assertLessEqual(paar.schwelle_sucher, 0.30)
        self.assertEqual(paar.aufrufe, 16)



class Regeln(unittest.TestCase):
    """Befund vom 21.12.2026: Wassergläser werden als „cup“ erkannt."""

    GLAS = (300.0, 100.0, 340.0, 180.0)

    def test_eine_klasse_je_ort(self):
        treffer = [Treffer('Tasse', 0.6, self.GLAS), Treffer('Glas', 0.8, (302, 101, 341, 179)),
                   Treffer('Tasse', 0.9, R)]
        self.assertEqual(eine_klasse_je_ort(treffer), [Treffer('Tasse', 0.9, R), Treffer('Glas', 0.8, (302, 101, 341, 179))])
        self.assertEqual(len(eine_klasse_je_ort([Treffer('Tasse', 0.9, self.GLAS), Treffer('Glas', 0.8, self.GLAS)])), 1)

    def test_grau_entfernen(self):
        bild_ = Bild('g.jpg', 640, 360, None, True, [Objekt('Glas', self.GLAS)])
        treffer = [Treffer('Tasse', 0.95, self.GLAS), Treffer('Tasse', 0.5, WOANDERS), Treffer('Glas', 0.9, self.GLAS)]
        self.assertEqual(grau_entfernen(bild_, treffer, ['Glas'], ['Tasse'], 0.3),
                         [Treffer('Tasse', 0.5, WOANDERS), Treffer('Glas', 0.9, self.GLAS)])
        self.assertEqual(grau_entfernen(bild('x.jpg', 1.0), treffer, ['Glas'], ['Tasse'], 0.3), treffer)

    def test_regeln_auf_den_bildsatz(self):
        satz_ = Bildsatz(Path('/nirgends'), [Klasse('Tasse', ('cup',)), Klasse('Glas', ('drinking glass',), False)],
                         [Bild('g.jpg', 640, 360, None, True, [Objekt('Glas', self.GLAS)])])
        treffer = {'g.jpg': [Treffer('Tasse', 0.95, self.GLAS)]}
        self.assertIs(treffer_regeln(satz_, treffer), treffer, 'ohne Regel bleibt alles')
        self.assertEqual(treffer_regeln(satz_, treffer, grau=['Glas']), {'g.jpg': []})
        self.assertEqual(zaehlen(satz_, treffer, 0.5).bilder_ohne_falsch, 1)
        self.assertEqual(zaehlen(satz_, treffer_regeln(satz_, treffer, grau=['Glas']), 0.5).bilder_ohne_falsch, 0)


class Zeit(unittest.TestCase):
    def test_erstes_bild_ist_anlauf(self):
        self.assertEqual(zeit_kennzahlen([9.0, 0.1, 0.1, 0.2, 0.1, 0.3]),
                         {'mittel_s': 0.1, 'p95_s': 0.3, 'bilder': 5})
        self.assertEqual(zeit_kennzahlen([0.4, 0.2])['mittel_s'], 0.3)
        self.assertIsNone(zeit_kennzahlen([]))


if __name__ == '__main__':
    unittest.main()

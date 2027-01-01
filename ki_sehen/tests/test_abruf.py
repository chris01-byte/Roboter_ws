"""Ein Bildpaar je Anfrage (S-3): bilder_auf_abruf.py und der Sucher an einer langsamen Leitung. Kein ROS."""
import sys
import unittest

import hilfe
from bilder_auf_abruf import Bote

sys.path.insert(0, str(hilfe.ORDNER.parent / 'src' / 'semantic_perception'))
from semantic_perception.zuhoeren import Abruf  # noqa: E402

PAAR_BIT = 8 * (41e3 + 159e3)           # Farb- und Tiefenbild, wie am 27.12.2026 gemessen


class BoteTest(unittest.TestCase):
    def setUp(self):
        self.b = Bote()

    def test_ohne_anfrage_geht_nichts_hinaus(self):
        for i in range(20):
            self.assertIsNone(self.b.bild('farbe', i * 0.2, 'f', i * 0.2))
            self.assertIsNone(self.b.bild('tiefe', i * 0.2, 't', i * 0.2))
        self.assertFalse(self.b.zuhoeren(4.0))

    def test_frische_tiefe_und_die_naechste_farbe_dazu(self):
        self.b.bild('farbe', 9.8, 'f0', 9.9)
        self.b.bild('tiefe', 9.9, 't0', 10.0)
        self.b.anfrage(10.1)
        self.assertIsNone(self.b.bild('farbe', 10.0, 'f1', 10.1), 'die Tiefe von vorher zählt nicht')
        self.assertIsNone(self.b.bild('farbe', 10.2, 'f2', 10.3))
        self.assertEqual(self.b.bild('tiefe', 10.4, 't1', 10.5), None, '0,2 s daneben: erst auf die nächste warten')
        self.assertEqual(self.b.bild('farbe', 10.4, 'f3', 10.6), ('f3', 't1'))
        self.assertIsNone(self.b.bild('tiefe', 10.9, 't2', 11.0), 'ein Paar je Anfrage')
        self.assertEqual(self.b.verschickt, 1)

    def test_lieber_ein_etwas_schlechteres_paar_als_keins(self):
        self.b.anfrage(10.0)
        self.b.bild('farbe', 10.0, 'f1', 10.1)
        self.assertIsNone(self.b.bild('tiefe', 10.2, 't1', 10.2))
        self.assertIsNone(self.b.bild('farbe', 10.6, 'f2', 10.4))
        self.assertEqual(self.b.bild('farbe', 10.8, 'f3', 10.6), ('f1', 't1'))

    def test_zu_weit_auseinander_nie(self):
        self.b.anfrage(10.0)
        self.b.bild('farbe', 10.0, 'f1', 10.1)
        for i in range(4):
            self.assertIsNone(self.b.bild('tiefe', 10.5 + i, 't', 10.5 + i))

    def test_ruhe_nach_der_letzten_anfrage(self):
        self.b.anfrage(0.0)
        self.assertTrue(self.b.zuhoeren(4.9))
        self.assertEqual(self.b.wartet_s(4.5), 4.5)
        self.assertFalse(self.b.zuhoeren(5.1))
        self.assertEqual(self.b.wartet_s(6.0), 0.0)
        self.assertIsNone(self.b.bild('tiefe', 6.0, 't', 6.0))


class LangsameLeitung(unittest.TestCase):
    def suche(self, mbit, sekunden=40, verlust=()):
        """Sucher, Bote und Kamera (5 und 2 Bilder je s) an einer Leitung: [(Zeit, Alter des Bilds)]."""
        bote, sucher, unterwegs, funde, verschickt = Bote(), Abruf(), [], [], 0
        for i in range(int(sekunden / 0.05)):
            t = i * 0.05
            if i % 20 == 0:
                sucher.anfrage(t)
            for strom, takt in (('farbe', 4), ('tiefe', 10)):
                if i % takt == 0:
                    paar = bote.bild(strom, t - 0.1, t - 0.1, t)
                    if paar:
                        verschickt += 1
                        if verschickt not in verlust:
                            unterwegs.append((t + PAAR_BIT / mbit / 1e6, min(paar)))
            self.assertLessEqual(len(unterwegs), 1, 'nie mehr als ein Bildpaar unterwegs')
            if i % 10 == 0 and unterwegs and unterwegs[0][0] <= t:         # alle 0,5 s nachsehen
                _, aufnahme = unterwegs.pop()
                self.assertTrue(sucher.paar(aufnahme, t))
                funde.append((t, t - aufnahme))
            if i % 4 == 0 and sucher.takt(t):
                bote.anfrage(t)
        return funde

    def test_auch_bei_einem_mbit_genug_und_frisch(self):
        for mbit, mindestens, hoechstens_s in ((0.5, 9, 4.5), (1.0, 14, 2.5), (2.0, 20, 1.8), (20.0, 35, 1.1)):
            with self.subTest(mbit=mbit):
                funde = self.suche(mbit)
                self.assertGreaterEqual(len(funde), mindestens)
                self.assertLessEqual(max(alter for _, alter in funde), hoechstens_s)

    def test_ein_verlorenes_paar_haelt_nur_kurz_auf(self):
        funde = self.suche(5.0, verlust=(3,))
        self.assertGreater(len(funde), 20)
        self.assertLess(max(b - a for (a, _), (b, _) in zip(funde, funde[1:])), 10.0)


if __name__ == '__main__':
    unittest.main()

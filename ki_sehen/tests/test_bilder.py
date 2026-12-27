"""Zählen, ob die Bilder beim Sucher ankommen: erfundene Ankünfte, kein ROS."""
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

import hilfe  # noqa: F401  (Pfad)
import bilder_zaehlen as z


class Uhr:
    t = 0.0

    def __call__(self):
        return self.t


def strom(farbe, tiefe, ende, rahmen='rgb'):
    """farbe, tiefe: Listen (Aufnahme, Ankunft)."""
    uhr = Uhr()
    zaehler = z.Zaehler(uhr)
    for art, liste in (('farbe', farbe), ('tiefe', tiefe)):
        for aufnahme, ankunft in liste:
            uhr.t = ankunft
            zaehler.bild(art, aufnahme, 100_000, 'rgb' if art == 'farbe' else rahmen)
    zaehler.kenndaten('rgb')
    uhr.t = ende
    return zaehler


class Zaehlen(unittest.TestCase):

    def test_guter_strom(self):
        farbe = [(i / 5, i / 5 + 0.05) for i in range(50)]
        tiefe = [(i / 5 + 0.09, i / 5 + 0.15) for i in range(50)]
        gut, text = z.urteil(strom(farbe, tiefe, 10.0))
        self.assertTrue(gut)
        self.assertIn('Farbe 5,0 je s, Tiefe 5,0 je s, zusammen 5,0 je s', text)
        self.assertIn('8,0 Mbit/s', text)

    def test_nur_eine_haelfte_kommt_an(self):
        """So sah es in S-3a aus: Tiefe da, Farbe weg."""
        gut, text = z.urteil(strom([], [(i / 5, i / 5) for i in range(50)], 10.0))
        self.assertFalse(gut)
        self.assertIn('zusammen 0,0 je s, längste Lücke 10,0 s', text)

    def test_zu_weit_auseinander_ist_kein_paar(self):
        self.assertEqual(strom([(1.0, 1.1)], [(1.25, 1.3)], 2.0).paare(), [])
        self.assertEqual(strom([(1.0, 1.1)], [(1.19, 1.3)], 2.0).paare(), [1.3], 'vollständig erst mit dem zweiten')

    def test_lange_pause_genuegt_nicht(self):
        zeiten = [i / 5 for i in range(200) if not 10 <= i / 5 < 16]
        gut, text = z.urteil(strom([(t, t) for t in zeiten], [(t, t) for t in zeiten], 40.0))
        self.assertFalse(gut)
        self.assertRegex(text, r'längste Lücke 6,[0-3] s')

    def test_fremde_sicht(self):
        zeiten = [(i / 5, i / 5) for i in range(50)]
        gut, text = z.urteil(strom(zeiten, zeiten, 10.0, rahmen='right'))
        self.assertFalse(gut)
        self.assertIn('anderen Sicht (right)', text)

    def test_aufruf(self):
        aus, fehler = io.StringIO(), io.StringIO()
        zeiten = [(i / 5, i / 5) for i in range(50)]
        with redirect_stdout(aus), redirect_stderr(fehler):
            self.assertEqual(z.main(['--sekunden', '10'], zaehlen=lambda s: strom(zeiten, zeiten, s)), 0)
            self.assertEqual(z.main(['--sekunden', '10'], zaehlen=lambda s: strom([], [], s)), 1)
            self.assertEqual(z.main(['--sekunden', '1']), 2)
        self.assertIn('Das genügt dem Sucher.', aus.getvalue())


if __name__ == '__main__':
    unittest.main()

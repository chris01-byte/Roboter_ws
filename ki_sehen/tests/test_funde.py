"""Funde zeigen, suchen und vergleichen (S-3b): erfundene Orte, kein ROS."""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout

import hilfe
import funde

sys.path.insert(0, str(hilfe.ORDNER.parent / 'src' / 'semantic_perception'))
from semantic_perception.fundbuch import Fundbuch  # noqa: E402

KARTE = 'c' * 64
RAEUME = [{'id': 'k', 'name': 'Küche', 'ecken': [(0, 0), (4, 0), (4, 3), (0, 3)]},
          {'id': 'l', 'name': 'Labor', 'ecken': [(4, 0), (9, 0), (9, 3), (4, 3)]}]


class Alter(unittest.TestCase):
    def test_in_worten(self):
        for sekunden, text in ((1, 'vor 1 Sekunde'), (45, 'vor 45 Sekunden'), (100, 'vor 2 Minuten'), (7200, 'vor 2 Stunden'),
                               (3 * 86400, 'vor 3 Tagen'), (-5, 'vor 0 Sekunden')):
            self.assertEqual(funde.alter(sekunden), text)


class MitFundbuch(hilfe.MitOrdner):
    def setUp(self):
        super().setUp()
        self.buch = Fundbuch(self.ordner / 'funde', boden_z=-0.09)
        self.buch.karte_setzen(KARTE, 'wohnung', RAEUME)
        self.zeit = 1000.0
        self.plaetze = self.ordner / 'plaetze.json'

    def sehen(self, x, y, mal=3, was='Tasse'):
        for _ in range(mal):
            self.zeit += 1.0
            self.buch.bild([(was, x, y, 0.71, 0.7)], self.zeit)

    def lauf(self, *argumente, suchen=None):
        aus, fehler = io.StringIO(), io.StringIO()
        with redirect_stdout(aus), redirect_stderr(fehler):
            code = funde.main([*argumente, '--ordner', str(self.ordner / 'funde'), '--ablage', str(self.plaetze)],
                              suchen_=suchen or self.fail)
        return code, aus.getvalue(), fehler.getvalue()

    def sucher(self, orte, standort=''):
        """Wie der echte Sucher: erst der alte Stand, dann je Bild eine Meldung."""
        def suchen(suche, frist_s):
            suche.meldung(json.dumps(self.buch.meldung(self.zeit, standort)))
            for x, y in orte:
                if suche.fertig:
                    break
                self.sehen(x, y, mal=1)
                suche.meldung(json.dumps(self.buch.meldung(self.zeit, standort)))
        return suchen

    def test_liste_ohne_orte(self):
        self.assertEqual(self.lauf()[0], 1)
        self.sehen(1.234, 2.345)
        self.sehen(5.678, 1.111, was='Flasche')
        self.buch.speichern()
        code, aus, _ = self.lauf()
        self.assertEqual(code, 0)
        self.assertIn('Karte „wohnung“: 2 Funde', aus)
        self.assertRegex(aus, r'Tasse: Küche, 0,8 m hoch, zuletzt gesehen vor \d+ Tagen, 3-mal \(Nr\. 1\)')
        self.assertIn('Flasche: Labor', aus)
        for ziffern in ('1,2', '1.2', '5,6', '5.6', '2,3', '2.3'):
            self.assertNotIn(ziffern, aus, 'keine Orte der Wohnung')

    def test_streichen(self):
        self.sehen(1.0, 1.0)
        self.sehen(5.0, 1.0)
        self.buch.speichern()
        self.assertEqual(self.lauf('--vergessen', '1')[0], 0)
        self.assertNotIn('Küche', self.lauf()[1])
        self.assertEqual(self.lauf('--vergessen', '1')[0], 1)
        self.assertIn('1 gestrichen', self.lauf('--vergessen', 'alle')[1])
        self.assertIn('0 Funde', self.lauf()[1])

    def test_suche_zaehlt_nur_neue_sichtungen(self):
        self.sehen(1.0, 1.0)
        code, _, fehler = self.lauf('--suche', 'Tasse', suchen=self.sucher([]))
        self.assertEqual(code, 1)
        self.assertIn('0 neue Sichtungen, nötig 1', fehler)
        code, aus, _ = self.lauf('--suche', 'tasse', suchen=self.sucher([(1.02, 1.0)]))
        self.assertEqual(code, 0)
        self.assertIn('Tasse: Küche', aus)

    def test_suche_nennt_den_grund(self):
        code, _, fehler = self.lauf('--suche', 'Tasse', suchen=self.sucher([], 'Amadeus bewegt sich'))
        self.assertEqual((code, fehler), (1, 'Tasse nicht gefunden: Amadeus bewegt sich.\n'))

    def test_plaetze_vergleichen(self):
        self.assertEqual(self.lauf('--vergleich')[0], 2)
        for platz, x in (('1', 1.0), ('2', 1.1), ('3', 0.95)):
            code, aus, _ = self.lauf('--suche', 'Tasse', '--platz', platz, suchen=self.sucher([(x, 1.0)] * 9))
            self.assertEqual(code, 0)
            self.assertIn('Median aus 5 Sichtungen', aus)
        code, aus, _ = self.lauf('--vergleich')
        self.assertEqual(code, 0)
        self.assertIn('Größter Abstand zwischen zwei Plätzen: 15 cm (Grenze 25 cm), immer derselbe Raum: passt', aus)
        self.lauf('--suche', 'Tasse', '--platz', '4', suchen=self.sucher([(1.5, 1.0)] * 9))
        code, aus, _ = self.lauf('--vergleich')
        self.assertEqual(code, 1)
        self.assertIn('55 cm (Grenze 25 cm), immer derselbe Raum: PASST NICHT', aus)
        self.lauf('--suche', 'Tasse', '--platz', '4', suchen=self.sucher([(4.1, 1.0)] * 9))
        self.assertIn('VERSCHIEDENE RÄUME', self.lauf('--vergleich')[1])

    def test_zwei_tassen_im_bild_verwirren_nicht(self):
        suche = funde.Suche('Tasse')
        for i in range(12):
            self.zeit += 1.0
            self.buch.bild([('Tasse', 1.0, 1.0, 0.7, 0.6 + 0.1 * (i % 2)), ('Tasse', 1.4, 1.0, 0.7, 0.65)], self.zeit)
            suche.meldung(json.dumps(self.buch.meldung(self.zeit)))
        self.assertTrue(suche.fertig)
        self.assertEqual(len({o[0] for o in suche.orte}), 1)

    def test_falsche_angaben(self):
        for argumente in (['--platz', '1'], ['--vergessen', 'x']):
            with self.subTest(argumente=argumente), self.assertRaises(SystemExit):
                self.lauf(*argumente)
        with redirect_stderr(io.StringIO()) as fehler:
            self.assertEqual(funde.main(['--ordner', str(hilfe.ORDNER / 'funde')]), 2)
        self.assertIn('außerhalb des Repositorys', fehler.getvalue())


if __name__ == '__main__':
    unittest.main()

"""start_raumfahrt.sh mit --annaeherung (Paket Annäherung, KONZEPT 10.40).

Dasselbe Gerüst wie test_einparken_start.py (echtes Skript, Attrappen für ros2
und python3):

- --annaeherung nur zusammen mit --einparken; dann annaeherung:=true (mit und
  ohne Antrieb) nach einparken:=true, mit Hinweis vor der PID-Zeile; dieselbe
  Option geht an die Vorprüfung und in die Zeile zum Zustand;
- ohne --einparken Abbruch (Rückgabe 3), nichts gestartet und nichts geprüft;
- ohne die Option kein Argument und kein Hinweis;
- zweimal die Option ist ein Aufruffehler.
"""
from pathlib import Path
import sys
import unittest

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

from test_freikommen_start import FreikommenStartskriptTest  # noqa: E402


class AnnaeherungStartskriptTest(unittest.TestCase):
    setUp = FreikommenStartskriptTest.setUp
    tearDown = FreikommenStartskriptTest.tearDown
    starte = FreikommenStartskriptTest.starte
    gestartet = FreikommenStartskriptTest.gestartet
    python_aufrufe = FreikommenStartskriptTest.python_aufrufe
    leeren = FreikommenStartskriptTest.leeren

    def test_mit_einparken_und_antrieb(self):
        for antrieb in ((), ('--antrieb',)):
            with self.subTest(antrieb=antrieb):
                self.leeren()
                lauf = self.starte('--wiederfinden', 'suchen', '--einparken', '--annaeherung',
                                   *antrieb)
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                start = self.gestartet()
                self.assertEqual(len(start), 1)
                self.assertTrue(start[0].endswith(
                    'wiederfinden:=suchen einparken:=true annaeherung:=true'), start)
                self.assertEqual(start[0].count('annaeherung:='), 1)
                zeilen = lauf.stdout.splitlines()
                hinweis = next(z for z in zeilen
                               if z.startswith('Annäherung (annaeherung:=true)'))
                pid = next(z for z in zeilen if z.startswith('PID '))
                self.assertLess(zeilen.index(hinweis), zeilen.index(pid))
                vor_start = [a for a in self.python_aufrufe() if '--vor-start' in a]
                self.assertEqual(len(vor_start), 1)
                self.assertTrue(vor_start[0].endswith(' --einparken --annaeherung'), vor_start)
                self.assertRegex(lauf.stdout, r"raumfahrt_pruefen\.py --zustand [^']*"
                                              r"--einparken --annaeherung'")

    def test_ohne_einparken_abbruch(self):
        for mehr in ((), ('--wiederfinden', 'suchen'), ('--antrieb',)):
            with self.subTest(mehr=mehr):
                self.leeren()
                lauf = self.starte(*mehr, '--annaeherung')
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn('--annaeherung nur zusammen mit --einparken', lauf.stderr)
                self.assertEqual(self.gestartet(), [])
                self.assertFalse(any('--vor-start' in a for a in self.python_aufrufe()))

    def test_ohne_option_kein_argument(self):
        lauf = self.starte('--wiederfinden', 'suchen', '--einparken')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertNotIn('annaeherung', self.gestartet()[0])
        self.assertNotIn('Annäherung', lauf.stdout)
        self.assertFalse(any('annaeherung' in a for a in self.python_aufrufe()))

    def test_zweimal_ist_ein_aufruffehler(self):
        lauf = self.starte('--einparken', '--annaeherung', '--annaeherung')
        self.assertEqual(lauf.returncode, 3)
        self.assertEqual(self.gestartet(), [])

    def test_hilfe_und_kopf_nennen_die_option(self):
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        kopf = text.split('KARTE_PRUEFEN=')[0]
        self.assertIn('#  --annaeherung:', kopf)
        self.assertIn('[--annaeherung]', text)
        self.assertIn('  --annaeherung       Annäherung, nur mit --einparken:', text)


if __name__ == '__main__':
    unittest.main()

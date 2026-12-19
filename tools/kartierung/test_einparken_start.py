"""start_raumfahrt.sh mit --einparken (Einparken, KONZEPT 10.32).

Dasselbe Gerüst wie test_freikommen_start.py (echtes Skript, Attrappen für
ros2 und python3):

- --einparken wird einparken:=true (mit jeder Stufe, mit und ohne Antrieb), mit
  Hinweis vor der PID-Zeile; dieselbe Option geht an die Vorprüfung und in
  die Zeile zum Zustand;
- ohne die Option kein Argument und kein Hinweis;
- zweimal die Option ist ein Aufruffehler.
"""
from pathlib import Path
import sys
import unittest

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

from test_freikommen_start import FreikommenStartskriptTest  # noqa: E402


class EinparkenStartskriptTest(unittest.TestCase):
    setUp = FreikommenStartskriptTest.setUp
    tearDown = FreikommenStartskriptTest.tearDown
    starte = FreikommenStartskriptTest.starte
    gestartet = FreikommenStartskriptTest.gestartet
    python_aufrufe = FreikommenStartskriptTest.python_aufrufe
    leeren = FreikommenStartskriptTest.leeren

    def test_einparken_mit_jeder_stufe_und_antrieb(self):
        for stufe in ((), ('--wiederfinden', 'aus'), ('--wiederfinden', 'suchen')):
            for antrieb in ((), ('--antrieb',)):
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    self.leeren()
                    lauf = self.starte(*stufe, '--einparken', *antrieb)
                    self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                    start = self.gestartet()
                    self.assertEqual(len(start), 1)
                    self.assertTrue(start[0].endswith('einparken:=true'), start)
                    self.assertEqual(start[0].count('einparken:='), 1)
                    zeilen = lauf.stdout.splitlines()
                    hinweis = next(z for z in zeilen if z.startswith('Einparken (einparken:=true)'))
                    pid = next(z for z in zeilen if z.startswith('PID '))
                    self.assertLess(zeilen.index(hinweis), zeilen.index(pid))
                    vor_start = [a for a in self.python_aufrufe() if '--vor-start' in a]
                    self.assertEqual(len(vor_start), 1)
                    self.assertTrue(vor_start[0].endswith(' --einparken'), vor_start)
                    self.assertRegex(lauf.stdout, r"raumfahrt_pruefen\.py --zustand [^']*"
                                                  r"--einparken'")

    def test_mit_freikommen_beide(self):
        lauf = self.starte('--wiederfinden', 'suchen', '--freikommen', '--einparken')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertTrue(self.gestartet()[0].endswith(
            'wiederfinden:=suchen freikommen:=true einparken:=true'), self.gestartet())

    def test_ohne_option_kein_argument(self):
        for antrieb in ((), ('--antrieb',)):
            with self.subTest(antrieb=antrieb):
                self.leeren()
                lauf = self.starte('--wiederfinden', 'suchen', *antrieb)
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                self.assertNotIn('einparken', self.gestartet()[0])
                self.assertNotIn('Einparken', lauf.stdout)
                self.assertFalse(any('einparken' in a for a in self.python_aufrufe()))

    def test_zweimal_ist_ein_aufruffehler(self):
        lauf = self.starte('--einparken', '--einparken')
        self.assertEqual(lauf.returncode, 3)
        self.assertEqual(self.gestartet(), [])

    def test_hilfe_und_kopf_nennen_die_option(self):
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        kopf = text.split('KARTE_PRUEFEN=')[0]
        self.assertIn('#  --einparken:', kopf)
        self.assertIn('[--einparken]', text)
        self.assertIn('  --einparken         Einparken:', text)


if __name__ == '__main__':
    unittest.main()

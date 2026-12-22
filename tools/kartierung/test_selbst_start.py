"""start_raumfahrt.sh mit den Schaltern aus KONZEPT 10.42.

Dasselbe Gerüst wie test_annaeherung_start.py (echtes Skript, Attrappen für ros2
und python3):

- --wiederfinden selbst nur zusammen mit --heck-bestaetigt, mit und ohne
  Antrieb; mit Antrieb eine eigene Warnung (Amadeus bewegt sich gleich nach dem
  Start von selbst);
- --sensorheilung: sensorheilung:=true, allein erlaubt;
- --weiterfahren nur mit --sensorheilung, --bewegung-scharf und einer Stufe ab pruefen;
- dieselben Optionen gehen an die Vorprüfung und in die Zeile zum Zustand;
- ohne die Optionen kein Argument und kein Hinweis, zweimal ein Aufruffehler.
"""
from pathlib import Path
import sys
import unittest

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

from test_freikommen_start import FreikommenStartskriptTest  # noqa: E402

ALLES = ('--wiederfinden', 'selbst', '--bewegung-scharf', '--heck-bestaetigt', '--einparken',
         '--annaeherung', '--sensorheilung', '--weiterfahren')


class SelbstStartskriptTest(unittest.TestCase):
    setUp = FreikommenStartskriptTest.setUp
    tearDown = FreikommenStartskriptTest.tearDown
    starte = FreikommenStartskriptTest.starte
    gestartet = FreikommenStartskriptTest.gestartet
    python_aufrufe = FreikommenStartskriptTest.python_aufrufe
    leeren = FreikommenStartskriptTest.leeren

    def abbruch(self, *argumente, text):
        self.leeren()
        lauf = self.starte(*argumente)
        self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertIn(text, lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertFalse(any('--vor-start' in a for a in self.python_aufrufe()))

    def test_alles_zusammen_mit_und_ohne_antrieb(self):
        for antrieb in ((), ('--antrieb',)):
            with self.subTest(antrieb=antrieb):
                self.leeren()
                lauf = self.starte(*ALLES, *antrieb)
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                start = self.gestartet()
                self.assertEqual(len(start), 1)
                self.assertTrue(start[0].endswith(
                    'wiederfinden:=selbst wiederfinden_bewegung_scharf:=true '
                    'wiederfinden_heck_bestaetigt:=true einparken:=true annaeherung:=true '
                    'sensorheilung:=true weiterfahren:=true'), start)
                zeilen = lauf.stdout.splitlines()
                pid = next(i for i, z in enumerate(zeilen) if z.startswith('PID '))
                for anfang in ('Selbstheilung der Sensoren (sensorheilung:=true)',
                               'Von selbst weiterfahren (weiterfahren:=true)',
                               'Wiederfinden: Stufe selbst'):
                    self.assertLess(next(i for i, z in enumerate(zeilen)
                                         if z.startswith(anfang)), pid, anfang)
                vor_start = [a for a in self.python_aufrufe() if '--vor-start' in a]
                self.assertEqual(len(vor_start), 1)
                self.assertTrue(vor_start[0].endswith(
                    '--wiederfinden selbst --bewegung-scharf --heck-bestaetigt --einparken '
                    '--annaeherung --sensorheilung --weiterfahren'), vor_start)
                self.assertRegex(
                    lauf.stdout, r"raumfahrt_pruefen\.py --zustand [^']*--wiederfinden selbst "
                    r"--bewegung-scharf --heck-bestaetigt --einparken --annaeherung "
                    r"--sensorheilung --weiterfahren'")
                warnung = ('Mit --wiederfinden selbst bewegt sich Amadeus GLEICH NACH DEM START'
                           in lauf.stdout)
                self.assertEqual(warnung, bool(antrieb))

    def test_selbst_nur_mit_heck_bestaetigt(self):
        for antrieb in ((), ('--antrieb',)):
            self.abbruch('--wiederfinden', 'selbst', *antrieb,
                         text='--wiederfinden selbst nur mit --heck-bestaetigt')

    def test_zusaetze_gelten_auch_mit_selbst(self):
        for option, argument in (('--bewegung-scharf', 'wiederfinden_bewegung_scharf:=true'),
                                 ('--freikommen', 'freikommen:=true')):
            with self.subTest(option=option):
                self.leeren()
                lauf = self.starte('--wiederfinden', 'selbst', '--heck-bestaetigt', option)
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                self.assertIn(argument, self.gestartet()[0])

    def test_sensorheilung_allein(self):
        for mehr in ((), ('--antrieb',), ('--wiederfinden', 'suchen')):
            with self.subTest(mehr=mehr):
                self.leeren()
                lauf = self.starte(*mehr, '--sensorheilung')
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                self.assertTrue(self.gestartet()[0].endswith('sensorheilung:=true'))
                self.assertNotIn('weiterfahren', self.gestartet()[0])

    def test_weiterfahren_verlangt_heilung_und_stufe(self):
        self.abbruch('--wiederfinden', 'suchen', '--weiterfahren',
                     text='--weiterfahren nur zusammen mit --sensorheilung')
        for stufe in ((), ('--wiederfinden', 'aus'), ('--wiederfinden', 'beobachten')):
            self.abbruch(*stufe, '--sensorheilung', '--weiterfahren',
                         text='--weiterfahren nur mit --wiederfinden pruefen, suchen, umsehen '
                              'oder selbst')
        self.abbruch('--wiederfinden', 'suchen', '--sensorheilung', '--weiterfahren',
                     text='--weiterfahren nur zusammen mit --bewegung-scharf')
        for stufe in ('pruefen', 'suchen', 'umsehen'):
            with self.subTest(stufe=stufe):
                self.leeren()
                lauf = self.starte('--wiederfinden', stufe, '--bewegung-scharf',
                                   '--sensorheilung', '--weiterfahren')
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                self.assertTrue(self.gestartet()[0].endswith(
                    f'wiederfinden:={stufe} wiederfinden_bewegung_scharf:=true '
                    'sensorheilung:=true weiterfahren:=true'), self.gestartet()[0])

    def test_ohne_optionen_kein_argument(self):
        lauf = self.starte('--wiederfinden', 'suchen', '--bewegung-scharf', '--einparken',
                           '--annaeherung')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        for wort in ('sensorheilung', 'weiterfahren', 'selbst '):
            self.assertNotIn(wort, self.gestartet()[0])
            self.assertFalse(any(wort in a for a in self.python_aufrufe()), wort)
        self.assertNotIn('Selbstheilung', lauf.stdout)
        self.assertNotIn('Von selbst weiterfahren', lauf.stdout)

    def test_zweimal_ist_ein_aufruffehler(self):
        for option in ('--sensorheilung', '--weiterfahren'):
            self.abbruch('--wiederfinden', 'suchen', '--sensorheilung', '--weiterfahren', option,
                         text='Aufruf:')

    def test_unbekannte_stufe(self):
        self.abbruch('--wiederfinden', 'selber', text='pruefen, suchen, umsehen, selbst)')

    def test_hilfe_und_kopf_nennen_die_optionen(self):
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        kopf = text.split('KARTE_PRUEFEN=')[0]
        for option in ('--sensorheilung', '--weiterfahren'):
            self.assertIn(f'#  {option}:', kopf)
            self.assertIn(f'[{option}]', text)
            self.assertIn(f'\n  {option} ', text)
        self.assertIn('GLEICH NACH DEM START und ohne Raumauftrag', kopf)


if __name__ == '__main__':
    unittest.main()

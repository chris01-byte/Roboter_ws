"""start_raumfahrt.sh mit --freikommen (Paket Freikommen, Commit F11).

Das echte Skript in einem nachgebauten Stand (wie StartskriptTest in
test_raumfahrt_pruefen.py): Kopie im temporaeren Ordner, daneben eine leere
raumfahrt.launch.py; ros2 und python3 sind Attrappen, die nur aufschreiben,
womit sie gerufen werden. Die Attrappe von python3 antwortet auf die Frage
nach der Antriebsprobe rueckwaerts mit PROBE_AUSGABE (sonst Rueckgabe 3,
wie ein fehlendes Modul).

- --freikommen wird freikommen:=true (nur mit --wiederfinden pruefen, suchen
  oder umsehen), mit Hinweis vor der PID-Zeile;
- ohne die Option kein Argument, keine Frage nach der Probe;
- mit --antrieb Abbruch (Rueckgabe 3), solange die Probe nicht belegt ist;
- zweimal die Option ist ein Aufruffehler.
"""
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import unittest

HIER = Path(__file__).resolve().parent


class FreikommenStartskriptTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        werkzeuge = self.tmp / 'stand' / 'tools' / 'kartierung'
        werkzeuge.mkdir(parents=True)
        self.skript = werkzeuge / 'start_raumfahrt.sh'
        self.skript.write_bytes((HIER / 'start_raumfahrt.sh').read_bytes())
        self.start = (self.tmp / 'stand' / 'src' / 'robot_bringup' / 'launch'
                      / 'raumfahrt.launch.py')
        self.start.parent.mkdir(parents=True)
        self.start.write_text('# leer\n')
        (self.tmp / 'karte.yaml').write_text('image: map.pgm\n')
        bin_ = self.tmp / 'bin'
        bin_.mkdir()
        (bin_ / 'ros2').write_text(
            '#!/bin/bash\n'
            'if [ "$1" = launch ]; then echo "$*" >> "$ATTRAPPE/gestartet"; exit 0; fi\n'
            'exit 1\n')
        (bin_ / 'python3').write_text(
            '#!/bin/bash\n'
            'echo "$*" | head -n 1 >> "$ATTRAPPE/python_aufrufe"\n'
            'case "$*" in\n'
            '  *freikommen_spur*)\n'
            '    if [ -n "${PROBE_AUSGABE+x}" ]; then printf "%s\\n" "$PROBE_AUSGABE"; exit 0; fi\n'
            '    exit 3 ;;\n'
            '  *karte_ansehen_pruefen.py*)\n'
            '    echo "Fassung: geprüft"; echo "KARTE $ATTRAPPE/karte.yaml"; exit 0 ;;\n'
            '  *--vor-start*)\n'
            '    echo "VOR DEM START: frei"; exit 0 ;;\n'
            'esac\nexit 3\n')
        for datei in bin_.iterdir():
            datei.chmod(0o755)
        self.umgebung = dict(os.environ, PATH=f'{bin_}:' + os.environ.get('PATH', ''),
                             ATTRAPPE=str(self.tmp))

    def tearDown(self):
        self._tmp.cleanup()

    def starte(self, *argumente, **umgebung):
        return subprocess.run(
            ['bash', str(self.skript), '--steht-still', '--fassung', 'wohnung/v1',
             *argumente], stdin=subprocess.DEVNULL, env=dict(self.umgebung, **umgebung),
            capture_output=True, text=True, timeout=60,
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))

    def gestartet(self):
        datei = self.tmp / 'gestartet'
        return datei.read_text().splitlines() if datei.exists() else []

    def python_aufrufe(self):
        datei = self.tmp / 'python_aufrufe'
        return datei.read_text().splitlines() if datei.exists() else []

    def leeren(self):
        for name in ('gestartet', 'python_aufrufe'):
            (self.tmp / name).unlink(missing_ok=True)

    def test_freikommen_mit_passender_stufe(self):
        for stufe in ('pruefen', 'suchen', 'umsehen'):
            for zuerst in (False, True):
                with self.subTest(stufe=stufe, zuerst=zuerst):
                    self.leeren()
                    optionen = ['--wiederfinden', stufe]
                    optionen = (['--freikommen'] + optionen if zuerst
                                else optionen + ['--freikommen'])
                    lauf = self.starte(*optionen)
                    self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                    self.assertEqual(self.gestartet(), [
                        f'launch {self.start} karte:={self.tmp / "karte.yaml"} '
                        'antrieb:=false stillstand_bestaetigt:=true hwt601_accel_ms:=100 '
                        f'wiederfinden:={stufe} freikommen:=true'])
                    # ohne Antrieb keine Frage nach der Probe
                    self.assertFalse(any('freikommen_spur' in a for a in self.python_aufrufe()))
                    zeilen = lauf.stdout.splitlines()
                    hinweis = next(z for z in zeilen if z.startswith('Freikommen (freikommen:=true)'))
                    pid = next(z for z in zeilen if z.startswith('PID '))
                    self.assertLess(zeilen.index(hinweis), zeilen.index(pid))
                    self.assertIn('Nach hinten sieht er\nnichts: hinter ihm nichts abstellen, '
                                  'solange er an einer Engstelle steht.', lauf.stdout)

    def test_option_geht_an_vorpruefung_und_zustand(self):
        """F12: dieselbe Option an raumfahrt_pruefen.py --vor-start und in die Zeile zum
        Zustand (das Prüfwerkzeug kennt --freikommen)."""
        for antrieb, umgebung in (((), {}), (('--antrieb',), {'PROBE_AUSGABE': 'belegt'})):
            with self.subTest(antrieb=antrieb):
                self.leeren()
                lauf = self.starte('--wiederfinden', 'suchen', '--freikommen', *antrieb,
                                   **umgebung)
                self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                vor_start = [a for a in self.python_aufrufe() if '--vor-start' in a]
                self.assertEqual(len(vor_start), 1)
                self.assertRegex(vor_start[0], r'raumfahrt_pruefen\.py --vor-start --start-pid '
                                 r'\d+' + (' --antrieb' if antrieb else '')
                                 + ' --wiederfinden suchen --freikommen$')
                modus = '--antrieb' if antrieb else '--ohne-antrieb'
                self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand "
                              f"{modus} --wiederfinden suchen --freikommen'", lauf.stdout)

    def test_freikommen_mit_den_zusaetzen(self):
        lauf = self.starte('--wiederfinden', 'umsehen', '--bewegung-scharf', '--heck-bestaetigt',
                           '--freikommen')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertTrue(self.gestartet()[0].endswith(
            'wiederfinden:=umsehen wiederfinden_bewegung_scharf:=true '
            'wiederfinden_heck_bestaetigt:=true freikommen:=true'), self.gestartet())

    def test_ohne_option_kein_argument(self):
        for stufe in ((), ('--wiederfinden', 'suchen')):
            for antrieb in ((), ('--antrieb',)):
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    self.leeren()
                    lauf = self.starte(*stufe, *antrieb)
                    self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                    self.assertNotIn('freikommen', self.gestartet()[0])
                    self.assertNotIn('Freikommen', lauf.stdout)
                    self.assertFalse(any('freikommen' in a for a in self.python_aufrufe()))
                    self.assertNotIn('--freikommen', lauf.stdout)

    def test_freikommen_ohne_passende_stufe_startet_nichts(self):
        grund = ('ABBRUCH: --freikommen nur mit --wiederfinden pruefen, suchen, umsehen oder '
                 'selbst\n(Paket Freikommen: Rückwärtsfahren nur mit laufender Lageprüfung, '
                 'Entscheidung\ndes Integrators 4.4); nichts gestartet.')
        for mehr in ((), ('--antrieb',), ('--wiederfinden', 'aus'),
                     ('--wiederfinden', 'beobachten'),
                     ('--wiederfinden', 'beobachten', '--antrieb')):
            with self.subTest(mehr=mehr):
                lauf = self.starte(*mehr, '--freikommen')
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(grund, lauf.stderr)
        lauf = self.starte('--wiederfinden', 'suchen', '--freikommen', '--freikommen')
        self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertIn('[--freikommen]', lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])              # weder Karte noch Vorprüfung

    def test_mit_antrieb_abgelehnt_solange_die_probe_nicht_belegt_ist(self):
        grund = 'ABBRUCH: --freikommen mit --antrieb erst nach der Antriebsprobe rückwärts'
        for umgebung in ({}, {'PROBE_AUSGABE': 'nicht belegt'}, {'PROBE_AUSGABE': ''},
                         {'PROBE_AUSGABE': 'belegt\nnicht belegt'}):
            with self.subTest(umgebung=umgebung):
                self.leeren()
                lauf = self.starte('--wiederfinden', 'suchen', '--antrieb', '--freikommen',
                                   **umgebung)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(grund, lauf.stderr)
                self.assertEqual(self.gestartet(), [])
                # gefragt wird vor Karten- und Vorprüfung
                self.assertEqual(len(self.python_aufrufe()), 1)

    def test_mit_antrieb_und_belegter_probe(self):
        lauf = self.starte('--wiederfinden', 'suchen', '--antrieb', '--freikommen',
                           PROBE_AUSGABE='belegt')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertTrue(self.gestartet()[0].endswith(
            'antrieb:=true stillstand_bestaetigt:=true hwt601_accel_ms:=100 '
            'wiederfinden:=suchen freikommen:=true'), self.gestartet())

    def test_hilfe_und_kopf_nennen_die_option(self):
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        kopf = text.split('set -euo pipefail')[0]
        fliesstext = ' '.join(w for w in kopf.split() if w != '#')
        for satz in ('--freikommen: Schalter des Pakets Freikommen',
                     'Nach hinten sieht er nichts: hinter ihm nichts abstellen, solange er an '
                     'einer Engstelle steht.',
                     'Nur mit --wiederfinden pruefen, suchen, umsehen oder selbst',
                     'RUECKWAERTS_PROBE'):
            self.assertIn(satz, fliesstext)
        hilfe = subprocess.run(['bash', str(HIER / 'start_raumfahrt.sh'), '--hilfe'],
                               capture_output=True, text=True, timeout=30)
        self.assertEqual(hilfe.returncode, 0)
        self.assertIn('--freikommen        Paket Freikommen', hilfe.stdout)
        self.assertIn('Amadeus setzt an einer Engstelle selbst\n', hilfe.stdout)


if __name__ == '__main__':
    unittest.main()

"""Fahrsoftware ohne Antrieb für S-3a: das Skript gegen einen nachgebauten Jetson-Ordner.

Die Werkzeuge der Fahrsoftware sind Attrappen, die ihre Aufrufe mitschreiben. Geprüft wird vor
allem, dass nie ein Antrieb verlangt wird und nur ohne Antrieb ein Raumauftrag hinausgeht."""
import os
import subprocess
import time
import unittest

from hilfe import ORDNER, MitOrdner

SKRIPT = ORDNER / 'werkzeuge' / 's3a_fahrsoftware.sh'
MITSCHRIFT = '''import os, sys
open(os.environ["PROTOKOLL"], "a").write(os.path.basename(sys.argv[0]) + " " + " ".join(sys.argv[1:]) + "\\n")
'''
ATTRAPPEN = {
    'roboterknoten.py': 'print("Keine Amadeus-Knoten aktiv."); sys.exit(int(os.environ.get("KNOTEN", "0")))',
    'raumfahrt_pruefen.py': '''if "--vor-start" in sys.argv: print("VOR DEM START: frei"); sys.exit()
print("Raumfahrt möglich nach: Flur, Labor"); print(os.environ.get("ZUSTAND", "BEREIT (ohne Antrieb)"))''',
    'raumauftrag.py': '''import time
if "--raum" in sys.argv:
    print("+0,0 s GESENDET (genau einmal) auf /mission_manager/command_json: Raumfahrt"); time.sleep(1)
    print("+1,0 s Raumfahrt beendet: Amadeus soll fahren, kommt aber nicht vom Fleck. Bitte nachsehen")''',
    'karte_ansehen_pruefen.py': '''pid = open(os.path.expanduser("~/amadeus_kamera_s3/raumfahrt.pid")).read().strip()
laeuft = os.path.exists("/proc/" + pid) and "Z" not in open("/proc/" + pid + "/stat").read().split(")")[1][:3]
print("ros2 launch" if laeuft else "Nichts läuft."); sys.exit(1 if laeuft else 0)''',
}


class S3a(MitOrdner):

    def setUp(self):
        super().setUp()
        self.heim = self.ordner / 'heim'
        self.stand = self.heim / 'roboter_worktrees' / 'selbstheilung-v2'
        werkzeuge = self.stand / 'tools' / 'kartierung'
        werkzeuge.mkdir(parents=True)
        (self.stand / 'src').mkdir()
        (self.stand / 'src' / 'datei').write_text('1', encoding='utf-8')
        for name, inhalt in ATTRAPPEN.items():
            (werkzeuge / name).write_text(MITSCHRIFT + inhalt + '\n', encoding='utf-8')
        # Wie am Jetson steht „raumfahrt“ in der Befehlszeile des laufenden Starts.
        (werkzeuge / 'start_raumfahrt.sh').write_text(
            'echo "start_raumfahrt.sh $*" >> "$PROTOKOLL"\nexec -a raumfahrt.launch.py sleep 60\n', encoding='utf-8')
        (self.heim / 'roboter_worktrees' / 'k6x.env').write_text('export K6X=ja\n', encoding='utf-8')
        self.daten = self.heim / 'amadeus_kamera_s3'
        self.daten.mkdir()
        (self.heim / 'amadeus_kamera_s2').mkdir()
        (self.heim / 'amadeus_kamera_s2' / 'oak_params_s2.yaml').write_text('', encoding='utf-8')
        (self.daten / 'last_messen.py').write_text(MITSCHRIFT + 'print("gemessen", os.environ.get("K6X"))\n',
                                                   encoding='utf-8')
        self.protokoll = self.ordner / 'protokoll.txt'
        self.protokoll.write_text('', encoding='utf-8')
        git = ['git', '-C', str(self.stand), '-c', 'user.name=x', '-c', 'user.email=x@x', '-c', 'commit.gpgsign=false']
        subprocess.run([*git, 'init', '-q'], check=True)
        subprocess.run([*git, 'add', '-A'], check=True)
        subprocess.run([*git, 'commit', '-qm', 'K-6x'], check=True)
        self.addCleanup(self.aufraeumen)

    def aufraeumen(self):
        try:
            os.kill(int((self.daten / 'raumfahrt.pid').read_text()), 9)
        except (OSError, ValueError):
            pass

    def lauf(self, *angaben, **umgebung):
        lauf = subprocess.run(
            ['bash', str(SKRIPT), *angaben], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
            env={'PATH': os.environ['PATH'], 'HOME': str(self.heim), 'PROTOKOLL': str(self.protokoll), 'S3A_BAU': 'HEAD',
                 'ROS_DOMAIN_ID': '42', 'RMW_IMPLEMENTATION': 'x', 'CYCLONEDDS_URI': 'x', 'S3A_SEKUNDEN': '1', 'S3A_HOCHFAHREN': '1', 'S3A_PAUSE': '0', 'S3A_VORLAUF': '0', **umgebung})
        return lauf.returncode, lauf.stdout

    def aufrufe(self):
        return self.protokoll.read_text(encoding='utf-8')

    def test_vorher(self):
        self.assertEqual(self.lauf('vorher')[0], 0)
        self.assertEqual(self.lauf('vorher', KNOTEN='1')[0], 3)
        code, aus = self.lauf('vorher', AMENT_PREFIX_PATH='/home/p/roboter_ws/install/x:/opt/ros/humble')
        self.assertEqual(code, 3)
        self.assertIn('frische Shell', aus)
        for name in ('ROS_DOMAIN_ID', 'RMW_IMPLEMENTATION', 'CYCLONEDDS_URI'):
            code, aus = self.lauf('vorher', **{name: ''})
            self.assertEqual(code, 3)
            self.assertIn(f'{name} ist nicht gesetzt', aus)
        (self.stand / 'src' / 'datei').write_text('2', encoding='utf-8')
        code, aus = self.lauf('vorher')
        self.assertEqual(code, 3)
        self.assertIn('verändert', aus)

    def test_starten_messen_rechnen_beenden_ohne_antrieb(self):
        code, aus = self.lauf('start', 'wohnung/x')
        self.assertEqual(code, 0, aus)
        self.assertIn('Raumfahrt möglich nach: Flur, Labor', aus)
        self.assertEqual(self.lauf('start', 'wohnung/x')[0], 3, 'kein zweiter Start')
        code, aus = self.lauf('messen', 'A', 'steht')
        self.assertEqual(code, 0)
        self.assertIn('gemessen ja', aus, 'die Umgebung von K-6x ist geladen')
        code, aus = self.lauf('rechnen', 'B', 'wie in der Fahrt', 'Flur')
        self.assertEqual(code, 0)
        self.assertRegex(aus, r'Phase B: [1-9]\d* Raumaufträge gesendet, 0 abgelehnt')
        self.assertIn('Raumfahrt beendet: Amadeus soll fahren', aus)
        beginn = time.monotonic()
        code, aus = self.lauf('ende')
        self.assertEqual((code, aus.strip()), (0, 'Nichts läuft.'))
        self.assertLess(time.monotonic() - beginn, 20)
        self.assertIn('Phase B', self.lauf('bericht')[1])
        zeilen = self.aufrufe().splitlines()
        self.assertFalse([z for z in zeilen if ' --antrieb' in z], 'nie mit Antrieb')
        raum = [z for z in zeilen if z.startswith('raumauftrag.py --raum')]
        self.assertTrue(raum)
        self.assertTrue(all('--ohne-antrieb' in z for z in raum))
        self.assertTrue(zeilen.index('raumauftrag.py --abbrechen') > max(i for i, z in enumerate(zeilen) if z in raum))
        self.assertTrue(any('--frist /fusion/hwt601/wheel_odom_raw=0.18' in z for z in zeilen))

    def test_nicht_bereit_kein_raumauftrag(self):
        for zustand in ('NICHT BEREIT: Wiederfinden', 'BEREIT (mit Antrieb)'):
            with self.subTest(zustand=zustand):
                code, aus = self.lauf('rechnen', 'B', 'wie in der Fahrt', 'Flur', ZUSTAND=zustand)
                self.assertEqual(code, 1)
                self.assertIn('kein Raumauftrag', aus)
        self.assertNotIn('raumauftrag.py', self.aufrufe())
        self.assertEqual(self.lauf('start', 'wohnung/x', ZUSTAND='NICHT BEREIT: x')[0], 1)

    def test_alle_gruende_und_der_not_halt(self):
        """S-3a, Teil 3: Der wahre Grund stand hinter der Stelle, an der die Zeile abgeschnitten war."""
        zeile = ('NICHT BEREIT: Wiederfinden: Stelle nicht eindeutig ' + 'x' * 500
                 + '; Räder: encoderkonfiguration_ungueltig; App nicht verbunden')
        for angaben in (('zustand', 'g'), ('bericht',)):
            code, aus = self.lauf(*angaben, ZUSTAND=zeile)
            zeilen = [z.strip() for z in aus.splitlines()]
            self.assertIn('Räder: encoderkonfiguration_ungueltig;', zeilen)
            self.assertIn('App nicht verbunden', zeilen)
            self.assertIn('Not-Halt am Roboter gedrückt?', aus)
        self.assertEqual(code, 0)
        self.assertNotIn('Not-Halt', self.lauf('zustand', 'g', ZUSTAND='NICHT BEREIT: App nicht verbunden')[1])

    def test_skript_kennt_keinen_antrieb(self):
        befehle = [z for z in SKRIPT.read_text(encoding='utf-8').splitlines() if not z.lstrip().startswith('#')]
        self.assertFalse([z for z in befehle if '--antrieb' in z.replace('--ohne-antrieb', '')])


if __name__ == '__main__':
    unittest.main()

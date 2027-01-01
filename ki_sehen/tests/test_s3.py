"""Erste Suche mit Fahrt (S-3): s3_suche.sh gegen einen nachgebauten Jetson-Ordner. Kein ROS.

Die Werkzeuge der Fahrsoftware, die Kamera und das Mitschreiben sind Attrappen, die ihre Aufrufe
mitschreiben. Echt sind das Skript, das Kameraskript und das Lesen der Zustandszeile."""
import os
import shutil
import signal
import subprocess
import unittest

from hilfe import ORDNER, MitOrdner

WERKZEUGE = ORDNER / 'werkzeuge'
MITSCHRIFT = '''import os, sys
open(os.environ["PROTOKOLL"], "a").write(os.path.basename(sys.argv[0]) + " " + " ".join(sys.argv[1:]) + "\\n")
'''
LEBT = '''def lebt(datei):
    try:
        pid = open(os.path.expanduser(datei)).read().strip()
        return "Z" not in open("/proc/" + pid + "/stat").read().split(")")[1][:3]
    except OSError:
        return False
'''
UNBEKANNT = ('NICHT BEREIT: unbekannte Knoten im Netz: ki_sehen_sucher, oak – mit Antrieb nur Knoten der Raumfahrt und '
             'mitlesende Werkzeuge (ein fremder Knoten könnte Ziele oder Fahrbefehle senden)')
ATTRAPPEN = {
    'roboterknoten.py': 'print("Keine Amadeus-Knoten aktiv."); sys.exit(int(os.environ.get("KNOTEN", "0")))',
    'karte_ansehen_pruefen.py': LEBT + '''import glob
an = [d for d in glob.glob(os.environ["SH_PR"] + "/k6z/*/raumfahrt.pid") if lebt(d)]
if lebt("~/suche/kamera.pid"): an.append("Kamera")
print("\\n".join(an) or "Nichts läuft."); sys.exit(1 if an else 0)''',
    'raumfahrt_pruefen.py': '''if "--vor-start" in sys.argv:
    print("Nebenprogramme (Anteil eines Kerns): x 3 %"); print("VOR DEM START: " + os.environ.get("VORHER", "frei"))
    sys.exit(2 if "VORHER" in os.environ else 0)
mit = "--antrieb" in sys.argv
print("Raumfahrt möglich nach: Küche, Labor"); print("Mission: idle / idle – wartet")
print("HWT-Verlauf: Zustand x; HOLD 0; verriegelt " + os.environ.get("RIEGEL", "nein"))
print(os.environ.get("ZUSTAND") or ("BEREIT (mit Antrieb)" if mit else "BEREIT (ohne Antrieb)"))''',
    'raumfahrt_messung.py': 'print("Aufzeichnung gestartet")',
    'raumauftrag.py': '''import time
print("  1,0 s Mission: nichts"); sys.stdout.flush(); time.sleep(1)''',
}
SUCHER = '''import importlib.util, signal, time
if sys.argv[1] == "zustand":
    spec = importlib.util.spec_from_file_location("echt", os.environ["ECHT"]); m = importlib.util.module_from_spec(spec)
    sys.modules["echt"] = m; spec.loader.exec_module(m); sys.exit(m.main(sys.argv[1:]))
if sys.argv[1] == "warten": sys.exit(int(os.environ.get("KEIN_SUCHER", "0")))
aus = open(sys.argv[sys.argv.index("--datei") + 1], "a")
aus.write(os.environ.get("HALT", "12:00:00 GENUG GESEHEN: Labor, 12 s, 12 Bilder, keine Tasse") + "\\n"); aus.flush()
signal.signal(signal.SIGINT, lambda *_: sys.exit()); time.sleep(60)'''


class S3(MitOrdner):

    def setUp(self):
        super().setUp()
        self.heim = self.ordner / 'heim'
        self.stand = self.heim / 'roboter_worktrees' / 'selbstheilung-v2'
        karte = self.stand / 'tools' / 'kartierung'
        karte.mkdir(parents=True)
        (self.stand / 'src').mkdir()
        (self.stand / 'src' / 'datei').write_text('1', encoding='utf-8')
        for name, inhalt in ATTRAPPEN.items():
            (karte / name).write_text(MITSCHRIFT + inhalt + '\n', encoding='utf-8')
        # Wie am Jetson: Ohne Freigabe in der Überschrift startet mit Antrieb nichts.
        (karte / 'start_raumfahrt.sh').write_text(
            'echo "start_raumfahrt.sh $*" >> "$PROTOKOLL"\n'
            'case "$*" in *--antrieb*) [ -n "$FREIGABE" ] || { echo "VOR DEM START: NICHT FREI – ohne Freigabe"; exit 3; };; esac\n'
            'echo "[mission] Raumfahrt geht von selbst weiter" > "${@: -1}"\n'
            'exec -a "ros2 launch raumfahrt.launch.py" sleep 60\n', encoding='utf-8')
        self.pruefung = self.heim / 'releases' / 'k7-probe' / 'pruefung'
        self.pruefung.mkdir(parents=True)
        (self.heim / 'roboter_worktrees' / 'k7.env').write_text(
            f'export SH_REL={self.pruefung.parent} SH_PR={self.pruefung}\n', encoding='utf-8')
        self.suche = self.heim / 'suche'
        self.suche.mkdir()
        for name in ('s3_suche.sh', 'kamera_jetson.sh'):
            shutil.copy(WERKZEUGE / name, self.suche)
        (self.suche / 'suche_mitlesen.py').write_text(MITSCHRIFT + SUCHER + '\n', encoding='utf-8')
        (self.suche / 'oak_sehen.yaml').write_text('', encoding='utf-8')
        bin_, release = self.ordner / 'bin', self.ordner / 'kamera' / 'install'
        bin_.mkdir()
        release.mkdir(parents=True)
        (bin_ / 'ros2').write_text('#!/usr/bin/env bash\necho "ros2 $*" >> "$PROTOKOLL"\necho "${KAMERA_SAGT:-Camera ready!}"\n'
                                   'trap "exit 0" INT\nwhile :; do sleep 0.1; done # oak.launch.py\n', encoding='utf-8')
        (bin_ / 'ros2').chmod(0o755)
        for f in (release / 'local_setup.bash', self.ordner / 'ros.bash'):
            f.write_text('true\n', encoding='utf-8')
        self.protokoll = self.ordner / 'protokoll.txt'
        self.protokoll.write_text('', encoding='utf-8')
        git = ['git', '-C', str(self.stand), '-c', 'user.name=x', '-c', 'user.email=x@x', '-c', 'commit.gpgsign=false']
        for befehl in (['init', '-q'], ['add', '-A'], ['commit', '-qm', 'K-7']):
            subprocess.run([*git, *befehl], check=True)
        self.addCleanup(self.aufraeumen)

    def aufraeumen(self):
        for datei in [self.suche / 'kamera.pid', *self.pruefung.glob('k6z/*/*.pid')]:
            try:
                os.kill(int(datei.read_text()), signal.SIGKILL)
            except (OSError, ValueError):
                pass

    def lauf(self, *angaben, **umgebung):
        lauf = subprocess.run(
            ['bash', str(self.suche / 's3_suche.sh'), *angaben], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=60, env={'PATH': f'{self.ordner}/bin:' + os.environ['PATH'], 'HOME': str(self.heim), 'PROTOKOLL': str(self.protokoll),
                             'S3_BAU': 'HEAD', 'S3_HOCHFAHREN': '1', 'S3_PAUSE': '0', 'S3_VERSUCHE': '2', 'S3_WARTEN': '3',
                             'S3_ERSTER_HALT': '4', 'S3_SUCHER_S': '1', 'KAMERA_FRIST': '3', 'KAMERA_ROS': f'{self.ordner}/ros.bash',
                             'KAMERA_RELEASE': f'{self.ordner}/kamera', 'ECHT': str(WERKZEUGE / 'suche_mitlesen.py'),
                             'ROS_DOMAIN_ID': '42', 'RMW_IMPLEMENTATION': 'x', 'CYCLONEDDS_URI': 'file:///x.xml', **umgebung})
        return lauf.returncode, lauf.stdout

    def aufrufe(self, anfang=''):
        return [z for z in self.protokoll.read_text(encoding='utf-8').splitlines() if z.startswith(anfang)]

    def test_pruefen(self):
        code, aus = self.lauf('pruefen')
        self.assertEqual(code, 0, aus)
        self.assertIn('Alles da: Stand K-7 (k7-probe), nichts läuft, der Sucher ist da', aus)
        for umgebung, text in (({'KNOTEN': '1'}, 'laufen schon Knoten'), ({'KEIN_SUCHER': '1'}, 'ohne Sucher keine Suche (hier Netz 42, x.xml)'),
                               ({'AMENT_PREFIX_PATH': '/home/p/roboter_ws/install/x'}, 'frische Shell'),
                               ({'ROS_DOMAIN_ID': ''}, 'ROS_DOMAIN_ID ist nicht gesetzt')):
            with self.subTest(text=text):
                code, aus = self.lauf('pruefen', **umgebung)
                self.assertEqual(code, 3)
                self.assertIn(text, aus)
        (self.heim / '.bashrc').write_text('# export ROS_DOMAIN_ID=7\nexport ROS_DOMAIN_ID=42\necho laut\n', encoding='utf-8')
        code, aus = self.lauf('pruefen', ROS_DOMAIN_ID='')
        self.assertEqual(code, 0, 'das Netz steht in der .bashrc')
        self.assertNotIn('laut', aus, 'nur diese eine Zeile')
        (self.stand / 'src' / 'datei').write_text('2', encoding='utf-8')
        self.assertIn('verändert', self.lauf('pruefen')[1])

    def test_im_stand_ohne_antrieb(self):
        code, aus = self.lauf('start', 'ohne', 'wohnung/x')
        self.assertEqual(code, 0, aus)
        self.assertIn('BEREIT (ohne Antrieb)', aus)
        self.assertEqual(self.lauf('start', 'ohne', 'wohnung/x')[0], 3, 'kein zweiter Start')
        code, aus = self.lauf('suche', HALT='12:00:01 gefunden: Tasse, Raum Labor\n12:00:09 GENUG GESEHEN: Labor, 12 Bilder')
        self.assertEqual(code, 0, aus)
        self.assertIn('Die Kamera ist bereit', aus)
        self.assertIn('gefunden: Tasse, Raum Labor', aus)
        self.assertEqual(self.lauf('pruefen')[0], 3, 'es läuft etwas')
        code, aus = self.lauf('ende')
        self.assertEqual(code, 0, aus)
        self.assertRegex(aus, r'SIGINT an die Fahrsoftware\nDie Kamera ist beendet\.\nNichts läuft\.\nBeendet\.')
        self.assertFalse([z for z in self.aufrufe('start_raumfahrt.sh') if '--antrieb' in z])
        self.assertFalse(self.aufrufe('raumfahrt_messung.py'), 'aufgezeichnet wird nur mit Antrieb')
        self.assertIn('== ohne1', self.lauf('bericht')[1])

    def test_mit_antrieb_nur_mit_freigabe(self):
        code, aus = self.lauf('start', 'antrieb', 'wohnung/x')
        self.assertEqual(code, 1)
        self.assertIn('ohne Freigabe', aus)
        self.assertIn('es läuft nichts', aus)
        self.assertEqual(self.lauf('suche')[0], 3, 'ohne Fahrsoftware keine Kamera')
        code, aus = self.lauf('start', 'antrieb', 'wohnung/x', FREIGABE='ja')
        self.assertEqual(code, 0, aus)
        zeile = self.aufrufe('start_raumfahrt.sh')[-1]
        self.assertIn('--steht-still --antrieb --wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken '
                      '--annaeherung --freikommen --sensorheilung --weiterfahren --fassung wohnung/x --log ', zeile)
        code, aus = self.lauf('suche', ZUSTAND=UNBEKANNT)
        self.assertEqual(code, 0, aus)
        self.assertIn('BEREIT (mit Antrieb), Kamera und Sucher laufen daneben', aus)
        self.assertTrue(self.aufrufe('raumfahrt_messung.py aufzeichnen'))

        d = self.pruefung / 'k6z' / 'antrieb2'
        code, aus = self.lauf('lesen', ZUSTAND=UNBEKANNT)
        self.assertEqual(code, 0)
        self.assertIn('Lesung 1', aus)
        self.assertIn('von selbst weiter 1', aus)
        for wort in ('FAHRT ZU ENDE', 'HALT AUSGEWERTET', 'GESEHEN', 'GESPERRT'):
            self.assertNotIn(wort, aus)
        with (d / 'beob2.txt').open('a', encoding='utf-8') as f:
            f.write("  3,0 s Mission: fährt, Phase x: Fahrt zu 'Küche' wird gestartet.\n"
                    ' 90,0 s ERGEBNIS: Mission erfolgreich beendet – Raumziel erreicht.\n')
        self.assertIn('FAHRT ZU ENDE (1 in diesem Start)', self.lauf('lesen', ZUSTAND=UNBEKANNT)[1])
        with (d / 'halte.txt').open('a', encoding='utf-8') as f:
            f.write('12:03:00 gefunden: Tasse, Raum Küche\n12:03:09 GENUG GESEHEN: Küche, 12 s, 12 Bilder, Tasse Nr. 1 12-mal\n')
        code, aus = self.lauf('lesen', ZUSTAND=UNBEKANNT, RIEGEL='encoder')
        self.assertIn('HALT AUSGEWERTET\n12:03:00 gefunden', aus)
        self.assertNotIn('FAHRT ZU ENDE', aus)
        self.assertIn('SENSOREN GESPERRT', aus)
        self.assertNotIn('GESEHEN', self.lauf('lesen', ZUSTAND=UNBEKANNT)[1], 'nichts zweimal')

        vorher = len(self.aufrufe('raumfahrt_pruefen.py --zustand'))
        self.assertIn('NICHT BEREIT, ERNST: fremder Sender', self.lauf('lesen', ZUSTAND='NICHT BEREIT: fremder Sender auf /cmd_vel: x')[1])
        self.assertEqual(len(self.aufrufe('raumfahrt_pruefen.py --zustand')) - vorher, 2, 'Ernstes wird zweimal gelesen')
        self.assertIn('kann vorbeigehen: NOT-AUS aktiv', self.lauf('lesen', ZUSTAND='NICHT BEREIT: NOT-AUS aktiv')[1])
        self.assertEqual(self.lauf('ende')[0], 0)
        self.assertEqual(self.lauf('lesen')[0], 1)
        bericht = self.lauf('bericht')[1]
        self.assertIn('== antrieb2', bericht)
        self.assertIn('Raum Küche', bericht)

        for _ in range(1):
            self.assertEqual(self.lauf('start', 'antrieb', 'wohnung/x', FREIGABE='ja')[0], 0)
            self.assertEqual(self.lauf('ende')[0], 0)
        code, aus = self.lauf('start', 'antrieb', 'wohnung/x', FREIGABE='ja')
        self.assertEqual(code, 3)
        self.assertIn('schon 3 Starts mit Antrieb', aus)

    def test_nicht_bereit_sagt_was_noch_laeuft(self):
        code, aus = self.lauf('start', 'ohne', 'wohnung/x', VORHER='NICHT FREI – Platte voll; Akku leer')
        self.assertEqual(code, 1)
        self.assertIn('Platte voll\n    Akku leer\nNichts gestartet.', aus)
        code, aus = self.lauf('start', 'ohne', 'wohnung/x', ZUSTAND='NICHT BEREIT: Wiederfinden nicht bestätigt; Nav2 wartet')
        self.assertEqual(code, 1)
        self.assertIn('kann vorbeigehen: Wiederfinden nicht bestätigt\n    Nav2 wartet', aus)
        self.assertIn('Die Fahrsoftware läuft noch (ohne2)', aus)
        code, aus = self.lauf('suche', KAMERA_SAGT='[ERROR] No available devices')
        self.assertEqual(code, 1)
        self.assertIn('KEINE KAMERA', aus)
        self.assertEqual(self.lauf('ende')[0], 0)
        self.assertEqual(self.lauf('start', 'ohne', 'wohnung/x')[0], 0)
        code, aus = self.lauf('suche', HALT='12:00:00 steht seit 12 s in Labor, NOCH KEIN BILD')
        self.assertEqual(code, 1)
        self.assertIn('noch nicht genug gesehen', aus)
        self.assertEqual(self.lauf('ende')[0], 0)

    def test_schickt_nie_einen_auftrag(self):
        befehle = '\n'.join(z for z in (WERKZEUGE / 's3_suche.sh').read_text(encoding='utf-8').splitlines()
                            if not z.lstrip().startswith('#'))
        for verboten in ('--raum', '--abbrechen', 'topic pub', 'pkill', 'killall', 'kill -9', 'kill -TERM', 'send_goal', 'param set'):
            self.assertNotIn(verboten, befehle)


if __name__ == '__main__':
    unittest.main()

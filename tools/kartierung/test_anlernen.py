"""Anlernen einer Durchfahrt (KONZEPT 10.38): Werkzeug anlernen.py und Startskript.

Bewertungen ohne ROS; das Startskript echt, mit Attrappen für ros2 und python3
(wie test_freikommen_start.py). Keine Wohnungsdaten.
"""
from datetime import date
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER.parents[1] / 'src' / 'robot_navigation' / 'test'))

import anlernen as al  # noqa: E402

HEUTE = date(2026, 12, 20)
FREIGABE = ('# Aktueller Auftrag der Handkartierung: K-6u – Durchfahrten anlernen '
            '(mit Antrieb, freigegeben am 20.12.2026)')
OHNE = '# Aktueller Auftrag der Handkartierung: K-6t – Anlernen vorbereiten (ohne Antrieb)'


def leer():
    return {'endpunkte': {}, 'knoten': []}


class VorStart(unittest.TestCase):

    def test_ruhiges_netz_ist_frei(self):
        frei, zeilen = al.bewerte_vor_start(leer(), antrieb=False)
        self.assertTrue(frei, zeilen)
        self.assertEqual(zeilen[-1], 'VOR DEM START: frei')
        self.assertEqual(sum(z.startswith('VOR DEM START') for z in zeilen), 1)

    def test_jemand_auf_einem_thema_oder_ein_fremder_knoten(self):
        for g, wort in (
                ({'endpunkte': {'/cmd_vel': (['teleop_twist_joy_node'], [])}}, '/cmd_vel'),
                ({'endpunkte': {'/localization/ready': (['localization_guard'], [])}},
                 '/localization/ready'),
                ({'endpunkte': {'/initialpose': ([], ['amcl'])}}, '/initialpose'),
                ({'knoten': ['amcl']}, 'Raumfahrt oder Aufnahme'),
                ({'knoten': ['durchfahrt_aufnahme']}, 'durchfahrt_aufnahme'),
                ({'knoten': ['tuerweg_planer']}, 'tuerweg_planer'),
                ({'knoten': ['slam_toolbox']}, 'Sitzung')):
            with self.subTest(g=g):
                frei, zeilen = al.bewerte_vor_start(dict(leer(), **g), antrieb=False)
                self.assertFalse(frei)
                self.assertTrue(zeilen[-1].startswith('VOR DEM START: NICHT FREI – '), zeilen)
                self.assertIn(wort, zeilen[-1])
        # mitlesende Werkzeuge sind erlaubt
        frei, _ = al.bewerte_vor_start(dict(leer(), endpunkte={
            '/localization/ready': ([], ['anlernen_zustand_ab12cd'])}), antrieb=False)
        self.assertTrue(frei)

    def test_mit_antrieb_nur_mit_datierter_freigabe(self):
        frei, zeilen = al.bewerte_vor_start(leer(), True, FREIGABE, HEUTE)
        self.assertTrue(frei, zeilen)
        self.assertIn('Auftrag: Freigabe mit Antrieb festgehalten', zeilen)
        for titel, wort in ((OHNE, 'ohne Antrieb'), (None, 'nicht lesbar'),
                            ('# Aktueller Auftrag der Handkartierung: keiner', 'kein aktueller'),
                            (FREIGABE.replace('20.12.2026', '01.12.2026'), 'älter als')):
            with self.subTest(titel=titel):
                frei, zeilen = al.bewerte_vor_start(leer(), True, titel, HEUTE)
                self.assertFalse(frei)
                self.assertIn(wort, zeilen[-1])
        # ohne Antrieb zählt der Auftrag nicht
        self.assertTrue(al.bewerte_vor_start(leer(), False, OHNE, HEUTE)[0])

    def test_gefahren_des_startprozesses(self):
        frei, zeilen = al.bewerte_vor_start(leer(), False, gefahren=[None, 'SIGINT ignoriert'])
        self.assertFalse(frei)
        self.assertIn('SIGINT ignoriert', zeilen[-1])


def beobachtung(**abweichend):
    b = {'joy_sender': ['joy_node'], 'joy_empfaenger': ['teleop_twist_joy_node'],
         'cmd_sender': ['teleop_twist_joy_node'], 'cmd_empfaenger': ['base_hardware'],
         'sekunden': 5.0, 'scan_anzahl': 50, 'lage_anzahl': 100, 'rad_anzahl': 100,
         'kreisel': {'ready': True}, 'tf_alter_s': 0.05,
         'karte_quellen': ['karte_ansehen_map_server'],
         'karte': {'breite': 100, 'hoehe': 80, 'raster': 0.03},
         'standort': (0.2, True), 'aufnahme_da': True,
         'aufnahme': {'zustand': 'bereit', 'karte': True}, 'app': True}
    b.update(abweichend)
    return b


class Zustand(unittest.TestCase):

    def test_alles_da_ist_bereit(self):
        bereit, zeilen = al.bewerte(beobachtung(), antrieb=True)
        self.assertTrue(bereit, zeilen)
        self.assertTrue(zeilen[-1].startswith('BEREIT (mit Antrieb'))
        bereit, zeilen = al.bewerte(beobachtung(cmd_empfaenger=[]), antrieb=False)
        self.assertTrue(bereit, zeilen)
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)')

    def test_gruende(self):
        for abweichend, antrieb, wort in (
                ({'cmd_sender': ['teleop_twist_joy_node', 'controller_server']}, True,
                 'fremder Sender auf /cmd_vel'),
                ({'cmd_empfaenger': ['base_hardware', 'localization_guard']}, True,
                 'Empfänger auf /cmd_vel'),
                ({}, False, 'Empfänger auf /cmd_vel'),            # ohne Antrieb kein Antrieb
                ({'kreisel': {'ready': False, 'reason': 'bias'}}, True, 'Kreisel noch nicht'),
                ({'kreisel': None}, True, 'Kreisel meldet keinen'),
                ({'rad_anzahl': 3}, True, 'Radsensoren'),
                ({'karte_quellen': ['slam_toolbox']}, True, 'Kartenserver'),
                ({'karte': None}, True, 'Kartenserver'),
                ({'tf_alter_s': None}, True, 'keine Lage auf der Karte'),
                ({'tf_alter_s': 3.0}, True, 'zu alt'),
                ({'standort': (0.2, False)}, True, 'Standort nicht bestätigt'),
                ({'standort': None}, True, 'keinen Standort'),
                ({'standort': (9.0, True)}, True, 'Meldung des Standorts zu alt'),
                ({'aufnahme_da': False}, True, 'durchfahrt_aufnahme läuft nicht'),
                ({'aufnahme': None}, True, 'keinen Stand'),
                ({'aufnahme': {'zustand': 'bereit', 'karte': False}}, True, 'keine Karte')):
            with self.subTest(abweichend=abweichend, antrieb=antrieb):
                bereit, zeilen = al.bewerte(beobachtung(**abweichend), antrieb)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: '), zeilen)
                self.assertIn(wort, zeilen[-1])

    def test_laufende_aufnahme_wird_genannt(self):
        _b, zeilen = al.bewerte(beobachtung(aufnahme={
            'zustand': 'nimmt_auf', 'karte': True, 'kennung': 'kueche', 'lagen': 42,
            'strecke_m': 0.8}), antrieb=True)
        self.assertIn('Aufnahme: nimmt_auf, Karte gebunden, nimmt auf „kueche“: 42 Lagen, '
                      '0.8 m', zeilen)


class Liste(unittest.TestCase):

    def test_ohne_und_mit_karte_ohne_koordinaten(self):
        from robot_navigation import durchfahrt as df
        from test_durchfahrt import breiter_flur, lehrfahrt
        from test_laserbild import waende
        from test_tuerweg import karte
        self.assertEqual(al.liste_zeilen([]), ['Keine Durchfahrten zu dieser Karte.'])
        gut = df.vorbereiten({'id': 'kueche', 'name': 'Küche hinein', 'lagen': lehrfahrt(),
                              'laserbild': [[float(x), float(y)] for x, y in waende()]})
        eng = df.vorbereiten({'id': 'eng', 'name': '', 'lagen': lehrfahrt(quer=0.08)})
        zeilen = al.liste_zeilen([gut, eng], karte(breiter_flur()))
        self.assertEqual(zeilen[0], '2 Durchfahrt(en) zu dieser Karte:')
        self.assertRegex(zeilen[1], r'^- kueche „Küche hinein“: 3\.38 m, \d+ Wegpunkte, '
                                    r'Laserbild \d+ Punkte; Prüfung: gut$')
        self.assertRegex(zeilen[2], r'^- eng „“: .* Laserbild keins; Prüfung: gut$')
        # mit Laserbild und dicht an der Zarge: der Hinweis der Vorschau
        dicht = df.vorbereiten({'id': 'dicht', 'name': 'x', 'lagen': lehrfahrt(quer=0.08),
                                'laserbild': [[float(x), float(y)] for x, y in waende()]})
        z = al.liste_zeilen([dicht], karte(breiter_flur()))[1]
        self.assertIn('Vorschau: ', z)
        self.assertIn('der Regler hielte an', z)


class Aufruf(unittest.TestCase):

    def test_beginnen_braucht_eine_gueltige_kennung(self):
        for argumente in (['--beginnen'], ['--beginnen', '--kennung', 'küche'],
                          ['--beginnen', '--kennung', 'a b'],
                          ['--beginnen', '--kennung', 'k', '--name', 'x' * 61],
                          ['--zustand'], ['--vorpruefung']):
            with self.subTest(argumente=argumente):
                self.assertEqual(al.main(argumente), al.AUFRUF)


class Startskript(unittest.TestCase):
    """start_anlernen.sh echt, ros2 und python3 als Attrappen."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        werkzeuge = self.tmp / 'stand' / 'tools' / 'kartierung'
        werkzeuge.mkdir(parents=True)
        self.skript = werkzeuge / 'start_anlernen.sh'
        self.skript.write_bytes((HIER / 'start_anlernen.sh').read_bytes())
        self.start = self.tmp / 'stand' / 'src' / 'robot_bringup' / 'launch' / 'anlernen.launch.py'
        self.start.parent.mkdir(parents=True)
        self.start.write_text('# leer\n')
        (self.tmp / 'karte.yaml').write_text('image: map.pgm\n')
        bin_ = self.tmp / 'bin'
        bin_.mkdir()
        (bin_ / 'ros2').write_text(
            '#!/bin/bash\n'
            'if [ "$1" = launch ]; then echo "$*" >> "$ATTRAPPE/gestartet"; exit 0; fi\n'
            'if [ "$1 $2" = "pkg prefix" ]; then [ "$3" != "$FEHLT" ] && exit 0; exit 1; fi\n'
            'exit 1\n')
        (bin_ / 'python3').write_text(
            '#!/bin/bash\n'
            'echo "$*" >> "$ATTRAPPE/python_aufrufe"\n'
            'case "$*" in\n'
            '  *karte_ansehen_pruefen.py*)\n'
            '    echo "Fassung: geprüft"; echo "KARTE $ATTRAPPE/karte.yaml"; exit 0 ;;\n'
            '  *--vorpruefung*) echo "VORPRÜFUNG: in Ordnung"; exit "${VORPRUEFUNG:-0}" ;;\n'
            '  *--vor-start*)\n'
            '    echo "${VOR_START:-VOR DEM START: frei}"; exit "${VOR_START_RC:-0}" ;;\n'
            'esac\nexit 3\n')
        for datei in bin_.iterdir():
            datei.chmod(0o755)
        self.umgebung = dict(os.environ, PATH=f'{bin_}:' + os.environ.get('PATH', ''),
                             ATTRAPPE=str(self.tmp))

    def tearDown(self):
        self._tmp.cleanup()

    def starte(self, *argumente, sigint_ignoriert=False, **umgebung):
        def vorher():
            signal.signal(signal.SIGINT, signal.SIG_IGN if sigint_ignoriert else signal.SIG_DFL)
        return subprocess.run(['bash', str(self.skript), *argumente], stdin=subprocess.DEVNULL,
                              env=dict(self.umgebung, **umgebung), capture_output=True,
                              text=True, timeout=60, preexec_fn=vorher)

    def gestartet(self):
        datei = self.tmp / 'gestartet'
        return datei.read_text().splitlines() if datei.exists() else []

    def python_aufrufe(self):
        datei = self.tmp / 'python_aufrufe'
        return datei.read_text().splitlines() if datei.exists() else []

    def test_ohne_antrieb(self):
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(self.gestartet(), [
            f'launch {self.start} karte:={self.tmp / "karte.yaml"} antrieb:=false '
            'stillstand_bestaetigt:=true'])
        aufrufe = self.python_aufrufe()
        self.assertTrue(aufrufe[1].endswith('anlernen.py --vorpruefung --ohne-antrieb'), aufrufe)
        self.assertRegex(aufrufe[2], r'anlernen\.py --vor-start --start-pid \d+$')
        self.assertIn('Start Anlernen OHNE Antrieb', lauf.stdout)
        self.assertNotIn('WARNUNG', lauf.stdout)
        self.assertIn("anlernen.py --zustand --ohne-antrieb'", lauf.stdout)

    def test_mit_antrieb_und_ordner(self):
        lauf = self.starte('--antrieb', '--steht-still', '--fassung', 'wohnung/v1', '--ordner',
                           '/tmp/df')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertTrue(self.gestartet()[0].endswith(
            'antrieb:=true stillstand_bestaetigt:=true durchfahrten_ordner:=/tmp/df'))
        aufrufe = self.python_aufrufe()
        self.assertTrue(aufrufe[1].endswith('--vorpruefung --mit-antrieb'))
        self.assertRegex(aufrufe[2], r'--vor-start --start-pid \d+ --antrieb$')
        self.assertIn('WARNUNG: --antrieb bestromt den Antrieb', lauf.stdout)
        self.assertLess(lauf.stdout.index('WARNUNG'), lauf.stdout.index('PID '))

    def test_nichts_gestartet(self):
        for argumente, umgebung, code, wort in (
                (('--fassung', 'w/v1'), {}, 3, '--steht-still'),
                (('--steht-still',), {}, 3, '--fassung AUSWAHL fehlt'),
                (('--steht-still', '--fassung', 'w/v1', '--ordner', 'relativ'), {}, 3,
                 'absoluten Pfad'),
                (('--steht-still', '--fassung', 'w/v1', '--fassung', 'w/v2'), {}, 3, 'Aufruf'),
                (('--steht-still', '--fassung', 'w/v1', '--wiederfinden', 'suchen'), {}, 3,
                 'unbekanntes Argument'),
                (('--steht-still', '--fassung', 'w/v1'), {'FEHLT': 'nav2_amcl'}, 3,
                 'Paket nav2_amcl fehlt'),
                (('--steht-still', '--fassung', 'w/v1'), {'VORPRUEFUNG': '2'}, 2, ''),
                (('--steht-still', '--fassung', 'w/v1', '--antrieb'),
                 {'VOR_START': 'VOR DEM START: NICHT FREI – kein aktueller Auftrag',
                  'VOR_START_RC': '2'}, 2, 'nicht frei')):
            with self.subTest(argumente=argumente, umgebung=umgebung):
                (self.tmp / 'gestartet').unlink(missing_ok=True)
                lauf = self.starte(*argumente, **umgebung)
                self.assertEqual(lauf.returncode, code, lauf.stdout + lauf.stderr)
                self.assertIn(wort, lauf.stdout + lauf.stderr)
                self.assertEqual(self.gestartet(), [])

    def test_sigint_ignoriert_startet_nicht(self):
        lauf = self.starte('--steht-still', '--fassung', 'w/v1', sigint_ignoriert=True)
        self.assertEqual(lauf.returncode, 2)
        self.assertIn('ignoriert SIGINT', lauf.stderr)
        self.assertEqual(self.gestartet(), [])


if __name__ == '__main__':
    unittest.main()

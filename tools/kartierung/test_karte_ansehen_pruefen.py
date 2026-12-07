"""Tests für karte_ansehen_pruefen.py und start_karte_ansehen.sh (ohne ROS).

Die Kette mit echtem Kartenserver prüft karte_ansehen_probe.py.
"""
import json
import math
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for pfad in (HIER, REPO / 'src' / 'amadeus_map_identity', REPO / 'src' / 'robot_map_manager'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402
from robot_map_manager.map_core import MapOrigin, MapRepository, MapSnapshot  # noqa: E402

ZEIT = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)


def zellen(breite=60, hoehe=40, mitte=0):
    werte = []
    for y in range(hoehe):
        for x in range(breite):
            if 5 <= x < breite - 5 and 5 <= y < hoehe - 5:
                rand = x in (5, breite - 6) or y in (5, hoehe - 6)
                werte.append(100 if rand else mitte)
            else:
                werte.append(-1)
    return werte


def speichere(wurzel: Path, name='wohnung', *, aufloesung=None, gier=0.0, z=0.0,
              frame='map', mitte=0, sekunde=0, x=-1.0):
    origin = MapOrigin(x, -2.0, z, 0.0, 0.0, math.sin(gier / 2), math.cos(gier / 2))
    karte = MapSnapshot.from_values(
        width=60, height=40,
        resolution=pruefen.als_float32(0.05) if aufloesung is None else aufloesung,
        frame_id=frame, origin=origin, cells=zellen(mitte=mitte))
    return MapRepository(wurzel, default_name=name).save(
        karte, now=ZEIT + timedelta(seconds=sekunde)), karte.fingerprint


class Grundlage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.karten = self.tmp / 'heim/.local/share/amadeus/maps'
        self.raeume = self.tmp / 'heim/.local/share/amadeus/semantic_maps'
        self.proc = self.tmp / 'proc'
        self.proc.mkdir()
        # Die erfundenen Prozessnummern dürfen nicht die eigene sein (laufende()
        # lässt eigene PID und Eltern-PID aus; im Container sind PIDs klein).
        for name in ('getpid', 'getppid'):
            stellvertreter = mock.patch.object(os, name, return_value=4_000_000)
            stellvertreter.start()
            self.addCleanup(stellvertreter.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def pruefe(self, auswahl):
        return pruefen.pruefe(auswahl, self.karten, self.raeume, self.proc)

    def prozess(self, pid, *argv):
        (self.proc / str(pid)).mkdir()
        (self.proc / str(pid) / 'cmdline').write_bytes(
            b'\0'.join(a.encode() for a in argv) + b'\0')


class VorpruefungTest(Grundlage):
    def test_fassung_aus_dem_speicher_wird_mit_gleichem_abdruck_geladen(self):
        gespeichert, abdruck = speichere(self.karten)
        zeilen = self.pruefe(f'wohnung/{gespeichert.version}')
        self.assertTrue(zeilen[-1].startswith('KARTE '))
        karte = Path(zeilen[-1][6:])
        self.assertEqual(karte.name, 'map.yaml')
        self.assertTrue(any(abdruck[:12] in z and 'genau diese Fassung' in z for z in zeilen))
        self.assertTrue(any('keine Raumablage' in z for z in zeilen))
        self.assertEqual(pruefen.fingerabdruck_nach_laden(karte)[0], abdruck)

    def test_ursprung_minus_null_behaelt_sein_vorzeichen(self):
        # Gegenprüfung 05.12.2026: „-0“ in map.yaml liest yaml-cpp als -0.0
        gespeichert, abdruck = speichere(self.karten, x=-0.0)
        yaml_text = (self.karten / 'wohnung' / gespeichert.version / 'map.yaml').read_text()
        self.assertIn('origin: [-0, -2, 0]', yaml_text)
        self.assertTrue(any(abdruck[:12] in z for z in self.pruefe(abdruck[:12])))

    def test_auswahl_ueber_abdruck_ordner_und_mapyaml(self):
        gespeichert, abdruck = speichere(self.karten)
        ordner = self.karten / 'wohnung' / gespeichert.version
        for auswahl in (abdruck[:8], str(ordner), str(ordner / 'map.yaml')):
            self.assertEqual(self.pruefe(auswahl)[-1], f'KARTE {ordner / "map.yaml"}')

    def test_fremde_pfade_links_und_unbekanntes_werden_abgelehnt(self):
        gespeichert, _ = speichere(self.karten)
        kopie = self.tmp / 'kopie'
        kopie.mkdir()
        for datei in ('map.yaml', 'map.pgm', 'metadata.json'):
            (kopie / datei).write_bytes(
                (self.karten / 'wohnung' / gespeichert.version / datei).read_bytes())
        link = self.tmp / 'link'
        link.symlink_to(self.karten / 'wohnung' / gespeichert.version)
        for auswahl in (str(kopie), str(link), 'wohnung/gibtsnicht', 'deadbeefdeadbeef'):
            with self.assertRaises(pruefen.Abbruch) as fehler:
                self.pruefe(auswahl)
            self.assertEqual(fehler.exception.code, pruefen.AUFRUF, auswahl)

    def test_abweichender_abdruck_wird_abgelehnt(self):
        # Rasterweite, die keine float32-Zahl ist (nie aus einer /map-Nachricht)
        a, _ = speichere(self.karten, 'doppelt', aufloesung=0.05)
        # Zwischenwert 50: der Kartenserver macht daraus „unbekannt“
        b, _ = speichere(self.karten, 'zwischen', mitte=50, sekunde=10)
        # Ursprung mit z != 0: steht nicht in map.yaml
        c, _ = speichere(self.karten, 'hoehe', z=0.5, sekunde=20)
        for auswahl in (f'doppelt/{a.version}', f'zwischen/{b.version}', f'hoehe/{c.version}'):
            with self.assertRaises(pruefen.Abbruch) as fehler:
                self.pruefe(auswahl)
            self.assertEqual(fehler.exception.code, pruefen.UNGEEIGNET, auswahl)
            self.assertIn('anderen Fingerabdruck', str(fehler.exception))

    def test_gefaehrliche_schwelle_und_fremder_rahmen_werden_abgelehnt(self):
        a, _ = speichere(self.karten, 'schwelle')
        yaml_datei = self.karten / 'schwelle' / a.version / 'map.yaml'
        yaml_datei.write_text(yaml_datei.read_text().replace('0.196', '0.25'))
        b, _ = speichere(self.karten, 'rahmen', frame='odom', sekunde=10)
        for auswahl in (f'schwelle/{a.version}', f'rahmen/{b.version}'):
            with self.assertRaises(pruefen.Abbruch) as fehler:
                self.pruefe(auswahl)
            self.assertEqual(fehler.exception.code, pruefen.UNGEEIGNET, auswahl)

    def test_raeume_werden_genannt(self):
        gespeichert, abdruck = speichere(self.karten)
        (self.raeume / abdruck).mkdir(parents=True)
        (self.raeume / abdruck / 'current.json').write_text(json.dumps(
            {'rooms': [{'name': 'Küche'}, {'name': 'Bad'}]}))
        self.assertIn('Räume: 2 (Küche, Bad)', self.pruefe(abdruck[:10]))

    def test_anderer_start_sperrt(self):
        gespeichert, _ = speichere(self.karten)
        self.prozess(101, '/usr/bin/python3',
                     '/opt/ros/humble/lib/rosbridge_server/rosbridge_websocket', '--ros-args')
        with self.assertRaises(pruefen.Abbruch) as fehler:
            self.pruefe(f'wohnung/{gespeichert.version}')
        self.assertEqual(fehler.exception.code, pruefen.LAEUFT)
        self.assertIn('rosbridge_server', str(fehler.exception))


class LaufendeTest(Grundlage):
    def test_erkennt_knoten_und_launch_aber_keine_shellzeilen(self):
        self.prozess(201, '/opt/ros/humble/lib/nav2_map_server/map_server', '--ros-args')
        self.prozess(202, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch', 'x.py')
        self.prozess(203, 'bash', '-c', 'echo /lib/base_hardware/ robot_map_manager')
        self.prozess(204, '/usr/bin/python3',
                     '/home/p/rel/install/base_hardware/lib/base_hardware/base_hardware_node')
        self.prozess(205, '/opt/ros/humble/lib/rclcpp_components/component_container',
                     '--ros-args', '-r', '__node:=oak_container')
        self.prozess(206, '/usr/bin/python3', '-c', 'import launch',
                     '/w/src/robot_bringup/launch/karte_ansehen.launch.py', 'karte:=/x')
        self.prozess(207, 'bash', '-c', 'ros2 launch /w/karte_ansehen.launch.py karte:=/x')
        self.prozess(208, '/usr/bin/python3', '-c', 'import launch',
                     '/w/src/robot_bringup/launch/kartiersitzung.launch.py', 'antrieb:=false')
        self.prozess(209, '/usr/bin/python3', '-c', 'import launch',
                     '/w/launch/app_dienste.launch.py', 'rosbridge:=false')
        self.prozess(210, '/usr/bin/python3', '/w/tools/kartierung/kartiersitzung_probe.py',
                     '--welt', '/w/x_kartiersitzung.launch.py.txt')
        self.prozess(211, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'topic', 'pub',
                     '-r', '10', '/cmd_vel', 'geometry_msgs/msg/Twist', '{}')
        self.prozess(212, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'run', 'joy',
                     'joy_node')
        self.prozess(213, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'topic', 'echo',
                     '/cmd_vel')
        funde = pruefen.laufende(self.proc)
        self.assertEqual(funde, ['PID 201: nav2_map_server', 'PID 202: ros2 launch',
                                 'PID 204: base_hardware', 'PID 205: rclcpp_components',
                                 'PID 206: Start karte_ansehen', 'PID 208: Start kartiersitzung',
                                 'PID 209: Start app_dienste', 'PID 211: ros2 topic pub',
                                 'PID 212: ros2 run'])

    def dauerteil(self):
        self.prozess(401, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     '/w/src/robot_bringup/launch/app_betrieb.launch.py', 'antrieb_erlaubt:=false')
        self.prozess(402, '/usr/bin/python3', '/w/tools/kartierung/kartierdienst.py',
                     '--ros-args', '-r', '__node:=kartierdienst')
        self.prozess(403, '/usr/bin/python3',
                     '/rel/install/robot_map_manager/lib/robot_map_manager/robot_map_manager')
        self.prozess(404, '/usr/bin/python3', '/rel/install/semantic_map_manager/lib/'
                     'semantic_map_manager/semantic_map_manager')
        self.prozess(405, '/usr/bin/python3',
                     '/opt/ros/humble/lib/rosbridge_server/rosbridge_websocket')

    def test_app_betrieb_wird_erkannt_und_darf_mit_dauerteil_bleiben(self):
        self.dauerteil()
        self.assertEqual(pruefen.laufende(self.proc), [
            'PID 401: Start app_betrieb', 'PID 402: Kartierdienst', 'PID 403: robot_map_manager',
            'PID 404: semantic_map_manager', 'PID 405: rosbridge_server'])
        self.assertEqual(pruefen.laufende(self.proc, pruefen.DAUERTEIL), [])
        self.assertEqual(pruefen.dauerteil_fehlt(self.proc), [])
        # alles andere bleibt sichtbar, ein zweites Exemplar ebenso
        self.prozess(406, '/opt/ros/humble/lib/slam_toolbox/async_slam_toolbox_node')
        self.prozess(407, '/usr/bin/python3',
                     '/rel/install/robot_map_manager/lib/robot_map_manager/robot_map_manager')
        self.assertEqual(pruefen.laufende(self.proc, pruefen.DAUERTEIL), [
            'PID 406: slam_toolbox',
            'PID 407: robot_map_manager (zweites Mal neben dem App-Betrieb)'])

    def test_beobachter_ist_kein_zweiter_kartierdienst(self):
        # README: kartierdienst.py --beobachten läuft neben dem App-Betrieb (nur lesen)
        self.dauerteil()
        self.prozess(408, 'python3', 'tools/kartierung/kartierdienst.py', '--beobachten', '3600')
        self.assertEqual(pruefen.laufende(self.proc, pruefen.DAUERTEIL), [])
        # ein zweiter echter Kartierdienst bleibt sichtbar
        self.prozess(409, '/usr/bin/python3', '/w2/tools/kartierung/kartierdienst.py',
                     '--ros-args', '-r', '__node:=kartierdienst')
        self.assertEqual(pruefen.laufende(self.proc, pruefen.DAUERTEIL),
                         ['PID 409: Kartierdienst (zweites Mal neben dem App-Betrieb)'])

    def test_wiederfinden_messen_wird_erkannt(self):
        self.prozess(601, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     '/w/src/robot_bringup/launch/wiederfinden_messen.launch.py', 'karte:=/k.yaml')
        self.assertEqual(pruefen.laufende(self.proc), ['PID 601: Start wiederfinden_messen'])

    def test_app_betrieb_auch_in_paketform(self):
        self.prozess(501, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     'robot_bringup', 'app_betrieb.launch.py', 'antrieb_erlaubt:=false')
        self.prozess(502, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     'robot_bringup', 'robot.launch.py')
        self.assertEqual(pruefen.laufende(self.proc), ['PID 501: Start app_betrieb',
                                                       'PID 502: ros2 launch'])

    def test_dauerteil_fehlt(self):
        self.assertEqual(pruefen.dauerteil_fehlt(self.proc), list(pruefen.DAUERTEIL))
        self.dauerteil()
        (self.proc / '402' / 'cmdline').unlink()
        self.assertEqual(pruefen.dauerteil_fehlt(self.proc), ['Kartierdienst'])

    def test_pruefe_neben_dem_app_betrieb(self):
        gespeichert, _ = speichere(self.karten)
        with self.assertRaises(pruefen.Abbruch) as fall:
            pruefen.pruefe(f'wohnung/{gespeichert.version}', self.karten, self.raeume,
                           self.proc, dauerteil=True)
        self.assertEqual(fall.exception.code, pruefen.AUFRUF)
        self.dauerteil()
        with self.assertRaises(pruefen.Abbruch) as fall:
            self.pruefe(f'wohnung/{gespeichert.version}')
        self.assertEqual(fall.exception.code, pruefen.LAEUFT)
        zeilen = pruefen.pruefe(f'wohnung/{gespeichert.version}', self.karten, self.raeume,
                                self.proc, dauerteil=True)
        self.assertTrue(zeilen[-1].startswith('KARTE '))
        self.assertEqual(pruefen.main(['--laeuft', '--dauerteil', '--proc', str(self.proc)]),
                         pruefen.OK)

    def test_main_laeuft_und_liste(self):
        self.assertEqual(pruefen.main(['--laeuft', '--proc', str(self.proc)]), pruefen.OK)
        self.prozess(301, '/opt/ros/humble/lib/slam_toolbox/async_slam_toolbox_node')
        self.assertEqual(pruefen.main(['--laeuft', '--proc', str(self.proc)]), pruefen.LAEUFT)
        speichere(self.karten)
        self.assertEqual(pruefen.liste(self.karten, self.raeume)[0].split()[-2:],
                         ['keine', 'Raumablage'])


class StartskriptTest(Grundlage):
    """start_karte_ansehen.sh mit einem nachgebildeten ros2-Kommando."""

    def falsches_ros2(self, fehlendes_paket=''):
        werkzeug = self.tmp / 'bin'
        werkzeug.mkdir(exist_ok=True)
        ros2 = werkzeug / 'ros2'
        ros2.write_text(
            '#!/usr/bin/env bash\n'
            f'if [ "$1" = pkg ] && [ "$3" = "{fehlendes_paket}" ]; then exit 1; fi\n'
            'if [ "$1" = pkg ]; then exit 0; fi\n'
            f'echo "$@" > "{self.tmp}/aufruf.txt"\n')
        ros2.chmod(ros2.stat().st_mode | stat.S_IEXEC)
        umgebung = dict(os.environ, HOME=str(self.tmp / 'heim'),
                        PATH=f'{werkzeug}:{os.environ["PATH"]}')
        return umgebung

    def starte(self, umgebung, *argumente):
        return subprocess.run(['bash', str(HIER / 'start_karte_ansehen.sh'), *argumente],
                              env=umgebung, capture_output=True, text=True, timeout=60)

    def test_startet_mit_der_geprueften_karte(self):
        gespeichert, _ = speichere(self.karten)
        ergebnis = self.starte(self.falsches_ros2(), f'wohnung/{gespeichert.version}',
                               str(self.tmp / 'start.log'))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stdout + ergebnis.stderr)
        aufruf = (self.tmp / 'aufruf.txt').read_text().split()
        self.assertEqual(aufruf[0], 'launch')
        self.assertTrue(aufruf[1].endswith('src/robot_bringup/launch/karte_ansehen.launch.py'))
        self.assertEqual(aufruf[2],
                         f'karte:={self.karten / "wohnung" / gespeichert.version / "map.yaml"}')

    def test_bricht_ohne_paket_und_bei_falscher_auswahl_ab(self):
        speichere(self.karten)
        ergebnis = self.starte(self.falsches_ros2('rosbridge_server'), 'wohnung/x',
                               str(self.tmp / 'start.log'))
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn('rosbridge_server', ergebnis.stderr)
        ergebnis = self.starte(self.falsches_ros2(), 'wohnung/gibtsnicht',
                               str(self.tmp / 'start.log'))
        self.assertEqual(ergebnis.returncode, 3)
        self.assertFalse((self.tmp / 'aufruf.txt').exists())
        self.assertEqual(self.starte(self.falsches_ros2(), 'nur_eins').returncode, 3)


if __name__ == '__main__':
    unittest.main()

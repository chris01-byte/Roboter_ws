"""Tests für kartiersitzung.py, start_kartiersitzung.sh und die Probe (ohne ROS).

Die Kette mit echtem slam_toolbox, Kartenspeicher und Kartenserver prüft
kartiersitzung_probe.py.
"""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for pfad in (HIER, REPO / 'tools' / 'simulation', REPO / 'src' / 'amadeus_map_identity',
             REPO / 'src' / 'robot_map_manager'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import kartiersitzung as ks  # noqa: E402
import kartiersitzung_probe as probe  # noqa: E402


class Grundlage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.proc = self.tmp / 'proc'
        self.proc.mkdir()
        self.dev = self.tmp / 'dev'
        self.dev.mkdir()
        self.eingabe = self.dev / 'input'
        self.eingabe.mkdir()
        self.geraete = []
        for name, kurz in (('Laser', 'amadeus_lidar'), ('Antrieb und Radsensoren',
                                                        'ttyUSB_BASE'),
                           ('Kreisel', 'ttyUSB_HWT601')):
            echt = self.dev / f'tty_{kurz}'
            echt.write_text('')
            alias = self.dev / kurz
            alias.symlink_to(echt)
            self.geraete.append((name, str(alias)))

    def tearDown(self):
        self._tmp.cleanup()

    def prozess(self, pid, argv, offen=(), name='python3'):
        ordner = self.proc / str(pid)
        (ordner / 'fd').mkdir(parents=True)
        (ordner / 'cmdline').write_bytes(b'\0'.join(a.encode() for a in argv) + b'\0')
        (ordner / 'comm').write_text(name + '\n')
        for nummer, ziel in enumerate(offen):
            (ordner / 'fd' / str(nummer + 3)).symlink_to(ziel)

    def vorpruefung(self, antrieb, joy=True):
        if joy:
            (self.eingabe / 'js0').write_text('')
        return ks.vorpruefung(antrieb, 0, geraete=self.geraete, eingabe=self.eingabe,
                              proc=self.proc)


class VorpruefungTest(Grundlage):
    def test_alles_frei(self):
        code, zeilen = self.vorpruefung(True)
        self.assertEqual(code, ks.OK, zeilen)
        self.assertEqual(zeilen[-1], 'VORPRÜFUNG: in Ordnung')
        self.assertTrue(any('Kreisel' in z and 'von keinem eigenen Prozess' in z for z in zeilen))

    def test_geraet_von_anderem_prozess_geoeffnet(self):
        echt = os.path.realpath(self.geraete[1][1])
        self.prozess(4711, ['/usr/bin/python3', '/home/p/altes_skript.py'], offen=[echt],
                     name='altes_skript')
        code, zeilen = self.vorpruefung(False)
        self.assertEqual(code, ks.BELEGT)
        self.assertTrue(any('Antrieb und Radsensoren' in z and 'PID 4711 (altes_skript)' in z
                            for z in zeilen), zeilen)

    def test_geraet_fehlt(self):
        os.unlink(self.geraete[0][1])
        code, zeilen = self.vorpruefung(False)
        self.assertEqual(code, ks.AUFRUF)
        self.assertTrue(any(z.startswith('Laser:') and 'fehlt' in z for z in zeilen))

    def test_fernbedienung_nur_mit_antrieb_pflicht(self):
        code, zeilen = self.vorpruefung(True, joy=False)
        self.assertEqual(code, ks.AUFRUF)
        self.assertTrue(any('kein Start mit Antrieb' in z for z in zeilen))
        code, zeilen = self.vorpruefung(False, joy=False)
        self.assertEqual(code, ks.OK, zeilen)
        self.assertTrue(any('nur ein Hinweis' in z for z in zeilen))

    def test_anderer_start_laeuft(self):
        self.prozess(5000, ['/opt/ros/humble/lib/slam_toolbox/async_slam_toolbox_node'])
        code, zeilen = self.vorpruefung(True)
        self.assertEqual(code, ks.BELEGT)
        self.assertTrue(any('Es läuft schon' in z and 'slam_toolbox' in z for z in zeilen))


def beobachtung(**aenderung):
    b = {'cmd_sender': [ks.SENDER], 'cmd_empfaenger': [ks.EMPFAENGER], 'sekunden': 5.0,
         'scan_anzahl': 50, 'lage_anzahl': 150,
         'karte': {'breite': 200, 'hoehe': 150, 'raster': ks.als_float32(0.03)},
         'karte_quellen': ['slam_toolbox'], 'tf_alter_s': 0.05, 'app': True,
         'kartenspeicher': 'ab' * 32}
    b.update(aenderung)
    return b


class BewertungTest(unittest.TestCase):
    def test_bereit_mit_antrieb(self):
        bereit, zeilen = ks.bewerte(beobachtung(), True)
        self.assertTrue(bereit, zeilen)
        self.assertTrue(zeilen[-1].startswith('BEREIT'))

    def test_bereit_ohne_antrieb_ohne_empfaenger(self):
        bereit, zeilen = ks.bewerte(beobachtung(cmd_empfaenger=[]), False)
        self.assertTrue(bereit, zeilen)

    def test_fremder_sender(self):
        bereit, zeilen = ks.bewerte(beobachtung(cmd_sender=[ks.SENDER, 'rosbridge_websocket']),
                                    True)
        self.assertFalse(bereit)
        self.assertIn('fremder Sender', zeilen[-1])

    def test_keine_fernbedienung(self):
        bereit, zeilen = ks.bewerte(beobachtung(cmd_sender=[]), True)
        self.assertFalse(bereit)

    def test_ohne_antrieb_darf_niemand_zuhoeren(self):
        bereit, zeilen = ks.bewerte(beobachtung(), False)
        self.assertFalse(bereit)
        self.assertIn('ohne Antrieb hört trotzdem', zeilen[-1])

    def test_mit_antrieb_muss_der_antrieb_zuhoeren(self):
        bereit, _ = ks.bewerte(beobachtung(cmd_empfaenger=[]), True)
        self.assertFalse(bereit)
        bereit, _ = ks.bewerte(beobachtung(cmd_empfaenger=['base_hardware', 'x']), True)
        self.assertFalse(bereit)

    def test_laser_lage_karte(self):
        self.assertFalse(ks.bewerte(beobachtung(scan_anzahl=10), True)[0])
        self.assertFalse(ks.bewerte(beobachtung(lage_anzahl=0), True)[0])
        self.assertFalse(ks.bewerte(beobachtung(tf_alter_s=None), True)[0])
        self.assertFalse(ks.bewerte(beobachtung(tf_alter_s=2.5), True)[0])
        self.assertFalse(ks.bewerte(beobachtung(karte=None), True)[0])
        falsch = {'breite': 200, 'hoehe': 150, 'raster': ks.als_float32(0.01)}
        bereit, zeilen = ks.bewerte(beobachtung(karte=falsch), True)
        self.assertFalse(bereit)
        self.assertIn('Einstellung der Handkartierung', zeilen[-1])
        self.assertFalse(ks.bewerte(beobachtung(karte_quellen=['slam_toolbox',
                                                               'karte_ansehen_map_server']),
                                    True)[0])

    def test_app_und_kartenspeicher_nur_hinweis(self):
        bereit, zeilen = ks.bewerte(beobachtung(app=False, kartenspeicher=None), True)
        self.assertTrue(bereit)
        self.assertIn('Verbindung zur App: läuft nicht', zeilen)


class StartskriptTest(unittest.TestCase):
    SKRIPT = HIER / 'start_kartiersitzung.sh'

    def lauf(self, *argumente):
        umgebung = dict(os.environ, PATH='/usr/bin:/bin')   # ohne ros2
        return subprocess.run(['bash', str(self.SKRIPT), *argumente], capture_output=True,
                              text=True, env=umgebung)

    def test_syntax(self):
        self.assertEqual(subprocess.run(['bash', '-n', str(self.SKRIPT)]).returncode, 0)

    def test_aufruf_braucht_modus_und_stillstand(self):
        self.assertEqual(self.lauf().returncode, 3)
        self.assertEqual(self.lauf('--schnell', '--steht-still', '/tmp/x.log').returncode, 3)
        ohne = self.lauf('--mit-antrieb', '--egal', '/tmp/x.log')
        self.assertEqual(ohne.returncode, 3)
        self.assertIn('Nullpunkt', ohne.stderr)

    def test_ohne_ros_kein_start(self):
        lauf = self.lauf('--ohne-antrieb', '--steht-still', '/tmp/x.log')
        self.assertEqual(lauf.returncode, 3)
        self.assertIn('ros2 nicht gefunden', lauf.stderr)

    def test_startet_genau_die_kartiersitzung(self):
        text = self.SKRIPT.read_text()
        self.assertIn('src/robot_bringup/launch/kartiersitzung.launch.py', text)
        self.assertIn('exec ros2 launch "$START" antrieb:="$ANTRIEB" '
                      'stillstand_bestaetigt:=true', text)
        self.assertIn('--vorpruefung "$MODUS"', text)


class ProbeWeltTest(unittest.TestCase):
    def test_runde_stoesst_nirgends_an(self):
        # Die Runde der Probe offline nachfahren (gleiche Regeln wie der Welt-Prozess)
        import numpy as np
        from ap06_world import World, rectangle
        welt = World(.8, probe.START)
        welt.obstacles = [rectangle(*r) for r in probe.hindernisse()]
        ziel, gedreht, schritte = 0, None, 0
        while ziel < len(probe.RUNDE) and schritte < 20000:
            v = w = 0.0
            z = probe.RUNDE[ziel]
            if z == 'drehe':
                if gedreht is None:
                    gedreht = [welt.pose[2], 0.0]
                d = math.atan2(math.sin(welt.pose[2] - gedreht[0]),
                               math.cos(welt.pose[2] - gedreht[0]))
                gedreht = [welt.pose[2], gedreht[1] + abs(d)]
                if gedreht[1] >= 2 * math.pi:
                    gedreht, ziel = None, ziel + 1
                else:
                    w = probe.W_RADS
            else:
                dx, dy = z[0] - welt.pose[0], z[1] - welt.pose[1]
                if math.hypot(dx, dy) < 0.06:
                    ziel += 1
                else:
                    f = math.atan2(dy, dx) - welt.pose[2]
                    f = math.atan2(math.sin(f), math.cos(f))
                    if abs(f) > 0.08:
                        w = math.copysign(probe.W_RADS, f)
                    else:
                        v, w = probe.V_MS, max(-probe.W_RADS, min(probe.W_RADS, 2 * f))
            for _ in range(5):
                welt.integrate(np.array((v, w)), 0.01)
            schritte += 1
        self.assertEqual(ziel, len(probe.RUNDE), 'Runde nicht zu Ende gefahren')
        self.assertFalse(welt.collision)
        self.assertGreater(welt.minimum_clearance, 0.08)

    def test_tuer_ist_offen_und_waende_geschlossen(self):
        rechtecke = probe.hindernisse()
        ty = (probe.TUER[2] + probe.TUER[3]) / 2
        for x in (3.55, 3.6, 3.65, 3.7, 3.75):
            self.assertFalse(any(r[0] <= x <= r[1] and r[2] <= ty <= r[3] for r in rechtecke))
        # neben der Tür ist Wand
        self.assertTrue(any(r[0] <= 3.62 <= r[1] and r[2] <= 0.5 <= r[3] for r in rechtecke))


class VergleichTest(unittest.TestCase):
    def test_ideale_karte_besteht(self):
        """Eine aus der Welt gezeichnete Karte (Start als Ursprung) erfüllt den Vergleich."""
        import numpy as np
        raster = ks.als_float32(0.03)
        x0, y0, breite, hoehe = -2.0, -2.0, 300, 220
        gitter = np.full((hoehe, breite), -1, dtype=np.int8)
        sp, ze = np.meshgrid(np.arange(breite), np.arange(hoehe))
        mx = x0 + (sp + .5) * raster
        my = y0 + (ze + .5) * raster
        wx, wy = mx + probe.START[0], my + probe.START[1]      # Start-Gier 0
        for a, b, c, d in probe.RAEUME.values():
            gitter[(wx >= a) & (wx <= b) & (wy >= c) & (wy <= d)] = 0
        t = probe.TUER
        gitter[(wx >= t[0]) & (wx <= t[1]) & (wy >= t[2]) & (wy <= t[3])] = 0
        for a, b, c, d in probe.hindernisse():
            gitter[(wx >= a - raster / 2) & (wx <= b + raster / 2) & (wy >= c - raster / 2)
                   & (wy <= d + raster / 2)] = 100
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp)
            (ordner / 'occupancy.bin').write_bytes(gitter.tobytes())
            (ordner / 'metadata.json').write_text(json.dumps({
                'width': breite, 'height': hoehe, 'resolution': raster,
                'origin': {'position': {'x': x0, 'y': y0, 'z': 0.0},
                           'orientation': {'x': 0.0, 'y': 0.0, 'z': 0.0, 'w': 1.0}}}))
            v = probe.vergleiche(ordner)
        self.assertGreater(v['wandnah'], 0.99)
        self.assertGreater(v['abdeckung'], 0.95)
        self.assertTrue(v['tuer_frei'])

    def test_verschobene_karte_faellt_durch(self):
        import numpy as np
        raster = ks.als_float32(0.03)
        breite, hoehe = 300, 220
        gitter = np.zeros((hoehe, breite), dtype=np.int8)
        gitter[::7, :] = 100                         # Streifen, die keiner Wand gleichen
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp)
            (ordner / 'occupancy.bin').write_bytes(gitter.tobytes())
            (ordner / 'metadata.json').write_text(json.dumps({
                'width': breite, 'height': hoehe, 'resolution': raster,
                'origin': {'position': {'x': -2.0, 'y': -2.0, 'z': 0.0},
                           'orientation': {'x': 0.0, 'y': 0.0, 'z': 0.0, 'w': 1.0}}}))
            v = probe.vergleiche(ordner)
        self.assertLess(v['wandnah'], 0.9)


if __name__ == '__main__':
    unittest.main()

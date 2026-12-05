"""Vertrag der Startdateien der Handkartierung (Teil ohne Fahrt).

app_dienste.launch.py und karte_ansehen.launch.py dürfen nichts starten,
was fährt oder Fahrbefehle sendet (docs/handkartierung/KONZEPT.md).
"""
import ast
import os
from pathlib import Path
import unittest


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
LAUNCH = PACKAGE_ROOT / 'launch'
VERBOTEN = (
    'base_hardware', 'ldlidar', 'slam_toolbox', 'teleop', 'joy_node', 'cmd_vel',
    'nav2_bringup', 'navigate_to_pose', 'explore', 'collision_monitor', 'vl53',
    'depthai', 'static_transform_publisher', 'nav_mapping', 'active_drive',
)


def _zeichenketten(pfad):
    baum = ast.parse(pfad.read_text(encoding='utf-8'))
    return {knoten.value for knoten in ast.walk(baum)
            if isinstance(knoten, ast.Constant) and isinstance(knoten.value, str)}


class HandkartierungLaunchVertrag(unittest.TestCase):
    def test_nichts_faehrt(self):
        for name in ('app_dienste.launch.py', 'karte_ansehen.launch.py'):
            werte = _zeichenketten(LAUNCH / name)
            code = '\n'.join(werte).lower()
            for wort in VERBOTEN:
                self.assertNotIn(wort, code, f'{name}: {wort}')

    def test_app_dienste_hat_genau_die_drei_dienste(self):
        quelle = (LAUNCH / 'app_dienste.launch.py').read_text(encoding='utf-8')
        self.assertEqual(quelle.count("'map_manager.launch.py'"), 1)
        self.assertEqual(quelle.count("'semantic_map_manager.launch.py'"), 1)
        self.assertEqual(quelle.count("executable='rosbridge_websocket'"), 1)
        self.assertIn("'rosbridge', default_value='true'", quelle)

    def test_karte_ansehen_braucht_eine_karte_und_bindet_relativ_ein(self):
        quelle = (LAUNCH / 'karte_ansehen.launch.py').read_text(encoding='utf-8')
        baum = ast.parse(quelle)
        karte = [k for k in ast.walk(baum) if isinstance(k, ast.Call)
                 and getattr(k.func, 'id', '') == 'DeclareLaunchArgument'
                 and k.args and getattr(k.args[0], 'value', '') == 'karte']
        self.assertEqual(len(karte), 1)
        self.assertNotIn('default_value', {k.arg for k in karte[0].keywords})
        self.assertIn("os.path.join(HIER, 'app_dienste.launch.py')", quelle)
        self.assertEqual(quelle.count("executable='map_server'"), 1)
        self.assertIn("'autostart': True", quelle)

    def test_relativer_einbau_ist_installiert(self):
        # setup.py installiert launch/*.launch.py; beide Dateien liegen dann
        # nebeneinander, der relative Einbau trägt auch im Release.
        setup = (PACKAGE_ROOT / 'setup.py').read_text(encoding='utf-8')
        self.assertIn("glob('launch/*.launch.py')", setup)
        self.assertTrue(os.path.isfile(LAUNCH / 'app_dienste.launch.py'))


if __name__ == '__main__':
    unittest.main()

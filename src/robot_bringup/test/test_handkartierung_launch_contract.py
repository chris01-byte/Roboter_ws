"""Vertrag der Startdateien der Handkartierung.

app_dienste.launch.py und karte_ansehen.launch.py dürfen nichts starten,
was fährt oder Fahrbefehle sendet. kartiersitzung.launch.py setzt nur
vorhandene Teile zusammen: Laser/Kreisel/SLAM unverändert mit der eigenen
Einstellung, die Fernbedienung unverändert auf /cmd_vel, die App-Dienste;
keine Nahbereichssensoren, kein Kollisionsmonitor, kein Nav2
(docs/handkartierung/KONZEPT.md, Entscheidung vom 02.12.2026).
"""
import ast
import importlib.util
import os
from pathlib import Path
import unittest

import yaml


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


def _lade(name):
    spec = importlib.util.spec_from_file_location(name.replace('.', '_'), LAUNCH / name)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


class KartiersitzungVertrag(unittest.TestCase):
    QUELLE = (LAUNCH / 'kartiersitzung.launch.py').read_text(encoding='utf-8')

    def test_startet_keine_schutz_oder_navigationsteile(self):
        code = '\n'.join(_zeichenketten(LAUNCH / 'kartiersitzung.launch.py')).lower()
        for wort in ('vl53', 'collision_monitor', 'nav2', 'nav_mapping', 'explore',
                     'depthai', 'oak', 'cmd_vel_smoothed', 'fahrtor', 'mission'):
            self.assertNotIn(wort, code, wort)

    def test_vorgaben_motorlos_und_stillstand_pflicht(self):
        self.assertIn("'antrieb', default_value='false'", self.QUELLE)
        self.assertIn("'stillstand_bestaetigt', default_value='false'", self.QUELLE)
        self.assertEqual(self.QUELLE.count("'slam_lidar_hwt601.launch.py'"), 1)
        self.assertIn("'active_drive': antrieb,", self.QUELLE)
        self.assertIn("'operator_stationary_confirmed': LaunchConfiguration(\n"
                      "                    'stillstand_bestaetigt'),", self.QUELLE)
        self.assertIn("'slam_params_overlay': EINSTELLUNG,", self.QUELLE)

    def test_fernbedienung_unveraendert_direkt_an_den_antrieb(self):
        self.assertIn("os.path.join(HIER, 'teleop_joy.launch.py')", self.QUELLE)
        self.assertIn("'cmd_topic': FAHRBEFEHLE,", self.QUELLE)
        self.assertIn("FAHRBEFEHLE = '/cmd_vel'", self.QUELLE)
        basis = (PACKAGE_ROOT.parent / 'base_hardware' / 'config' /
                 'base_hardware_params.yaml').read_text(encoding='utf-8')
        self.assertIn('cmd_vel_topic: "/cmd_vel"', basis)
        self.assertIn("os.path.join(HIER, 'app_dienste.launch.py')", self.QUELLE)

    def test_pruefung_vor_dem_start(self):
        from launch import LaunchContext
        modul = _lade('kartiersitzung.launch.py')
        for antrieb, still, app, bridge, begrenzt, fehler in (
                ('true', 'true', 'true', 'true', 'true', None),
                ('true', 'true', 'true', 'false', 'false', None),
                ('false', 'true', 'true', 'true', 'false', None),
                ('true', 'true', 'false', 'true', 'false', None),
                ('true', 'true', 'true', 'true', 'false', 'begrenzter App-Verbindung'),
                # Lesart wie launch: True/1/0 zählen, sonst ließe sich die Sperre umgehen
                ('true', 'true', 'True', '1', '0', 'begrenzter App-Verbindung'),
                ('true', 'true', 'true', 'true', 'True', None),
                ('true', 'false', 'true', 'true', 'true', 'Nullpunkt'),
                ('ja', 'true', 'true', 'true', 'true', 'true oder false')):
            kontext = LaunchContext()
            kontext.launch_configurations.update(
                {'antrieb': antrieb, 'stillstand_bestaetigt': still, 'app_dienste': app,
                 'rosbridge': bridge, 'themen_begrenzen': begrenzt})
            if fehler is None:
                self.assertEqual(modul._pruefen(kontext), [])
            else:
                with self.assertRaisesRegex(RuntimeError, fehler):
                    modul._pruefen(kontext)

    def test_einstellung_3_cm_sonst_wie_selbstheilung(self):
        modul = _lade('kartiersitzung.launch.py')
        einstellung = Path(modul.EINSTELLUNG)
        self.assertEqual(einstellung, PACKAGE_ROOT / 'config' /
                         'slam_toolbox_handkartierung.yaml')
        eigen = yaml.safe_load(einstellung.read_text())['slam_toolbox']['ros__parameters']
        lidar = PACKAGE_ROOT.parent / 'amadeus_lidar_bringup' / 'config'
        heilung = yaml.safe_load((lidar / 'slam_toolbox_self_healing.yaml').read_text())
        heilung = heilung['slam_toolbox']['ros__parameters']
        basis = yaml.safe_load((lidar / 'slam_toolbox_amadeus.yaml').read_text())
        basis = basis['slam_toolbox']['ros__parameters']
        self.assertEqual(eigen.pop('resolution'), 0.03)
        self.assertEqual(eigen, heilung)
        for schluessel in eigen:
            self.assertIn(schluessel, basis)

    def test_reicht_die_begrenzung_durch(self):
        self.assertIn("'themen_begrenzen', default_value='true'", self.QUELLE)
        self.assertIn("'themen_begrenzen': LaunchConfiguration('themen_begrenzen'),",
                      self.QUELLE)

    def test_probe_nimmt_dieselben_dateien(self):
        quelle = (PACKAGE_ROOT.parents[1] / 'tools' / 'kartierung' /
                  'kartiersitzung_probe.py').read_text(encoding='utf-8')
        self.assertIn("'src' / 'robot_bringup' / 'config' / 'slam_toolbox_handkartierung.yaml'",
                      quelle)
        self.assertIn("'config' / 'slam_toolbox_amadeus.yaml'", quelle)
        self.assertIn("'-p', 'scan_topic:=/scan_normiert'", quelle)
        lidar = (PACKAGE_ROOT.parent / 'amadeus_lidar_bringup' / 'launch' /
                 'slam_lidar_hwt601.launch.py').read_text(encoding='utf-8')
        self.assertIn("parameters=[slam_params, slam_params_overlay, {'scan_topic': scan_topic}]",
                      lidar)
        self.assertIn("'normalize_scan', default_value='true'", lidar.replace('\n', '').replace(
            '        ', ''))


class AppVerbindungVertrag(unittest.TestCase):
    """Begrenzung der Verbindung zur App (Bereich Netzwerk, 05.12.2026)."""

    def test_nur_die_noetigen_themen(self):
        modul = _lade('app_dienste.launch.py')
        self.assertEqual(modul.APP_LESEN, (
            '/map', '/robot_map_manager/status_json', '/robot_map_manager/robot_pose',
            '/semantic_map/status_json', '/kartierdienst/status_json'))
        self.assertEqual(modul.APP_SENDEN, (
            '/robot_map_manager/command_json', '/semantic_map/command_json',
            '/kartierdienst/command_json'))
        for thema in modul.APP_LESEN + modul.APP_SENDEN:
            self.assertNotIn('*', thema)           # fnmatch: * träfe auch Unterthemen
            for verboten in ('cmd_vel', 'joy', 'estop', 'mission', 'navigate'):
                self.assertNotIn(verboten, thema)
        # Lesen und Senden getrennt: auf ein Statusthema darf die App nichts senden
        self.assertFalse(set(modul.APP_LESEN) & set(modul.APP_SENDEN))

    def test_glob_format_wie_rosbridge_es_zerlegt(self):
        modul = _lade('app_dienste.launch.py')
        text = modul.glob_liste(['/a', '/b/c'])
        self.assertEqual(text, '[/a, /b/c]')
        # parse_glob_string aus rosbridge 2.0.7: erstes/letztes Zeichen ab, an Kommas trennen
        zerlegt = [e.strip().strip("'") for e in text[1:-1].split(',') if e.strip()]
        self.assertEqual(zerlegt, ['/a', '/b/c'])
        self.assertEqual(modul.glob_liste([]), '[]')

    def test_parameter_im_start(self):
        quelle = (LAUNCH / 'app_dienste.launch.py').read_text(encoding='utf-8')
        for zeile in ("'topics_sub_glob': ParameterValue(glob_liste(APP_LESEN), value_type=str)",
                      "'topics_pub_glob': ParameterValue(glob_liste(APP_SENDEN), value_type=str)",
                      "'services_glob': ParameterValue('[]', value_type=str)",
                      "'actions_glob': ParameterValue(glob_liste([KEINE_AKTION]), value_type=str)",
                      "'themen_begrenzen', default_value='true'"):
            self.assertIn(zeile, quelle)
        self.assertNotIn("'topics_glob'", quelle)

    def test_begrenzt_ausser_ausdruecklich_false(self):
        from launch import LaunchContext
        modul = _lade('app_dienste.launch.py')
        modul.Node = lambda **kw: kw                     # nur die Parameter ansehen
        modul.get_package_prefix = lambda paket: '/nirgends'
        modul.begrenzung_bekannt = lambda skript: []
        for wert, begrenzt in (('true', True), ('True', True), ('1', True), ('ja', True),
                               ('', True), ('false', False), ('False', False), ('0', False)):
            kontext = LaunchContext()
            kontext.launch_configurations.update(
                {'rosbridge': 'true', 'rosbridge_port': '9090',
                 'rosbridge_address': '0.0.0.0', 'themen_begrenzen': wert})
            parameter = modul._rosbridge(kontext)[0]['parameters'][0]
            self.assertEqual('topics_pub_glob' in parameter, begrenzt, wert)
        for wert, laeuft in (('true', True), ('True', True), ('1', True),
                             ('false', False), ('0', False)):
            kontext = LaunchContext()
            kontext.launch_configurations.update(
                {'rosbridge': wert, 'rosbridge_port': '9090',
                 'rosbridge_address': '0.0.0.0', 'themen_begrenzen': 'true'})
            self.assertEqual(bool(modul._rosbridge(kontext)), laeuft, wert)

    def test_zu_alte_rosbridge_wird_erkannt(self):
        import tempfile
        modul = _lade('app_dienste.launch.py')
        with tempfile.TemporaryDirectory() as tmp:
            alt = Path(tmp) / 'alt'
            alt.write_text('services_glob = self.declare_parameter("services_glob", "").value\n'
                           'topics_glob = self.declare_parameter("topics_glob", "").value\n')
            self.assertEqual(modul.begrenzung_bekannt(str(alt)),
                             ['topics_pub_glob', 'topics_sub_glob', 'actions_glob'])
            neu = Path(tmp) / 'neu'
            neu.write_text('\n'.join(f'("{n}", str, "", "x"),' for n in modul.NOETIGE_PARAMETER))
            self.assertEqual(modul.begrenzung_bekannt(str(neu)), [])
            self.assertEqual(modul.begrenzung_bekannt(str(Path(tmp) / 'fehlt')),
                             list(modul.NOETIGE_PARAMETER))


class AppBetriebVertrag(unittest.TestCase):
    QUELLE = (LAUNCH / 'app_betrieb.launch.py').read_text(encoding='utf-8')

    def test_vorgabe_ohne_antrieb_und_nur_der_kartierdienst(self):
        self.assertIn("'antrieb_erlaubt', default_value='false'", self.QUELLE)
        self.assertIn("os.path.join(HIER, 'app_dienste.launch.py')", self.QUELLE)
        # immer begrenzt: fest true an app_dienste, auch gegen die Kommandozeile
        self.assertEqual(self.QUELLE.count('themen_begrenzen'), 2)
        self.assertIn("'themen_begrenzen': 'true',", self.QUELLE)
        code = '\n'.join(_zeichenketten(LAUNCH / 'app_betrieb.launch.py')).lower()
        for wort in ('base_hardware', 'slam_toolbox', 'teleop', 'joy_node', 'cmd_vel',
                     'nav2', 'collision_monitor', 'vl53', 'active_drive'):
            self.assertNotIn(wort, code, wort)

    def test_begrenzung_laesst_sich_nicht_abschalten(self):
        from launch import LaunchContext
        from launch.actions import IncludeLaunchDescription
        from launch.utilities import normalize_to_list_of_substitutions, perform_substitutions

        def text(teil):
            return perform_substitutions(kontext, normalize_to_list_of_substitutions(teil))
        modul = _lade('app_betrieb.launch.py')
        kontext = LaunchContext()
        kontext.launch_configurations.update(
            {'themen_begrenzen': 'false',                 # von der Kommandozeile
             'rosbridge': 'true', 'rosbridge_address': '0.0.0.0', 'rosbridge_port': '9090'})
        einbindung = [a for a in modul.generate_launch_description().entities
                      if isinstance(a, IncludeLaunchDescription)]
        self.assertEqual(len(einbindung), 1)
        werte = {text(name): text(wert) for name, wert in einbindung[0].launch_arguments}
        self.assertEqual(werte['themen_begrenzen'], 'true')

    def test_kartierdienst_bekommt_zeit_zum_beenden(self):
        modul = _lade('app_betrieb.launch.py')
        self.assertTrue(os.path.isfile(modul.KARTIERDIENST))
        self.assertGreaterEqual(int(modul.ENDE_SIGTERM_S), 90)
        self.assertIn('sigterm_timeout=ENDE_SIGTERM_S', self.QUELLE)

    def test_antrieb_nur_true_oder_false(self):
        from launch import LaunchContext
        modul = _lade('app_betrieb.launch.py')
        kontext = LaunchContext()
        kontext.launch_configurations.update(
            {'antrieb_erlaubt': 'ja', 'probe_sitzung_befehl': '', 'probe_karte_befehl': ''})
        with self.assertRaisesRegex(RuntimeError, 'true oder false'):
            modul._kartierdienst(kontext)
        kontext.launch_configurations['antrieb_erlaubt'] = 'false'
        prozess = modul._kartierdienst(kontext)[0]
        befehl = ' '.join(''.join(t.perform(kontext) for t in teil) for teil in prozess.cmd)
        self.assertIn('antrieb_erlaubt:=false', befehl)
        self.assertNotIn('probe_', befehl)


if __name__ == '__main__':
    unittest.main()

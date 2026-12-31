"""Vertrag des Starts „Durchfahrt anlernen“ (anlernen.launch.py, KONZEPT 10.38).

Er setzt nur vorhandene Teile zusammen: die Basis der Raumfahrt, die
Kartenansicht im Modus handkartierung, die Ortung wie im Raumfahrt-Kern
(Stufe pruefen), die Fernbedienung unverändert auf /cmd_vel und die Aufnahme,
die nie Fahrbefehle sendet. Kein Nav2, kein Fahrtor, kein Kollisionsmonitor,
kein NOT-AUS-Wächter, kein mission_manager; der Mensch mit der Fernbedienung
ist die Sicherung (wie in der Kartiersitzung).
"""
import ast
import importlib.util
from pathlib import Path
import sys
import unittest

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
LAUNCH = PACKAGE_ROOT / 'launch'
QUELLE = (LAUNCH / 'anlernen.launch.py').read_text(encoding='utf-8')


def _lade(name):
    spec = importlib.util.spec_from_file_location(name.replace('.', '_'), LAUNCH / name)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _zeichenketten(text):
    return {k.value for k in ast.walk(ast.parse(text))
            if isinstance(k, ast.Constant) and isinstance(k.value, str)}


def _kern_attrappe(karte_datei, **abweichend):
    kern = _lade('raumfahrt_kern.launch.py')
    gerufen = []
    kern._dateien = lambda: {'nav2_real': str(karte_datei)}
    kern._stand_wiederfinden_pruefen = lambda stufe: gerufen.append(stufe)
    kern._quelltext = abweichend.get('quelltext', lambda paket, modul: (
        '/x/durchfahrt_aufnahme.py',
        'durchfahrten_ordner scan_thema _unsicher_takt schutz'))
    kern.gerufen = gerufen
    return kern


class AnlernenStartVertrag(unittest.TestCase):

    def test_startet_keine_navigation_und_keinen_schutz(self):
        code = '\n'.join(_zeichenketten(QUELLE)).lower()
        for wort in ('collision_monitor', 'controller_server', 'planner_server', 'bt_navigator',
                     'velocity_smoother', 'cmd_vel_mission_gate', 'safety_monitor',
                     'mission_manager', 'tuerweg_planer', 'freikommen', 'vl53', 'depthai',
                     'slam_toolbox', 'cmd_vel_smoothed', 'raumfahrt.launch.py'):
            self.assertNotIn(wort, code, wort)
        # genau diese Knoten legt die Datei selbst an
        baum = ast.parse(QUELLE)
        ausfuehrbar = sorted(
            kw.value.value if isinstance(kw.value, ast.Constant) else kw.value.id
            for k in ast.walk(baum) if isinstance(k, ast.Call)
            and getattr(k.func, 'id', '') == 'Node'
            for kw in k.keywords if kw.arg == 'executable')
        self.assertEqual(ausfuehrbar, ['AUFNAHME', 'amcl', 'global_scan_localizer',
                                       'lifecycle_manager', 'localization_guard'])

    def test_bindet_vorhandene_teile_ein(self):
        modul = _lade('anlernen.launch.py')
        self.assertEqual(Path(modul.BASIS).name, 'raumfahrt_basis.launch.py')
        self.assertEqual(Path(modul.KARTE_ANSEHEN).name, 'karte_ansehen.launch.py')
        self.assertEqual(Path(modul.FERNBEDIENUNG).name, 'teleop_joy.launch.py')
        self.assertEqual(modul.AUFNAHME, 'durchfahrt_aufnahme')
        for datei in (modul.BASIS, modul.KARTE_ANSEHEN, modul.FERNBEDIENUNG, modul.KERN):
            self.assertTrue(Path(datei).is_file(), datei)
        # Raumfahrt-Basis: 24 s wie raumfahrt.launch.py
        raumfahrt = _lade('raumfahrt.launch.py')
        self.assertEqual(modul.ENCODER_START_S, raumfahrt.ENCODER_START_S)
        self.assertIn("'encoder_start_verzoegerung_s': ENCODER_START_S,", QUELLE)
        # App: Modus der Kartiersitzung, fest
        self.assertEqual(modul.APP_MODUS, 'handkartierung')
        self.assertIn("'app_modus': APP_MODUS,", QUELLE)

    def test_fernbedienung_direkt_an_den_antrieb_ohne_schnellgang(self):
        modul = _lade('anlernen.launch.py')
        self.assertEqual(modul.FAHRBEFEHLE, '/cmd_vel')
        self.assertIn("'cmd_topic': FAHRBEFEHLE,", QUELLE)
        self.assertIn('**TEMPO,', QUELLE)
        basis = (PACKAGE_ROOT.parent / 'base_hardware' / 'config' /
                 'base_hardware_params.yaml').read_text(encoding='utf-8')
        self.assertIn('cmd_vel_topic: "/cmd_vel"', basis)
        # normaler Gang wie in der Kartiersitzung, Schnellgang nicht schneller
        einstellung = yaml.safe_load((PACKAGE_ROOT / 'config' / 'teleop_joy.yaml').read_text())
        p = einstellung['teleop_twist_joy_node']['ros__parameters']
        self.assertEqual(float(modul.TEMPO['linear_scale']), p['scale_linear']['x'])
        self.assertEqual(float(modul.TEMPO['angular_scale']), p['scale_angular']['yaw'])
        self.assertEqual(modul.TEMPO['linear_turbo_scale'], modul.TEMPO['linear_scale'])
        self.assertEqual(modul.TEMPO['angular_turbo_scale'], modul.TEMPO['angular_scale'])
        teleop = (LAUNCH / 'teleop_joy.launch.py').read_text(encoding='utf-8')
        for name in modul.TEMPO:
            self.assertIn(f"'{name}'", teleop)

    def test_ortung_wie_der_kern_mit_stufe_pruefen(self):
        modul = _lade('anlernen.launch.py')
        kern = _lade('raumfahrt_kern.launch.py')
        self.assertEqual(modul.STUFE, 'pruefen')
        self.assertEqual(modul._schalter(kern, 'localization_guard'),
                         {'continuous_pose_check': True, 'unbidden_motion_watch': True})
        self.assertEqual(modul._schalter(kern, 'global_scan_localizer'),
                         {'continuous_pose_check': True})
        # der Kern nennt dieselben Grundwerte des Wächters
        self.assertIn("waechter = {'auto_global_localization': True, "
                      "'require_global_scan_match': True}",
                      (LAUNCH / 'raumfahrt_kern.launch.py').read_text(encoding='utf-8'))
        self.assertIn("waechter = {'auto_global_localization': True, "
                      "'require_global_scan_match': True}", QUELLE)
        self.assertIn("waechter['unbidden_motion_watch'] = False", QUELLE)
        self.assertIn('TimerAction(period=kern.AMCL_S', QUELLE)
        self.assertIn('TimerAction(period=kern.WAECHTER_S', QUELLE)

    def _kontext(self, **werte):
        from launch import LaunchContext
        kontext = LaunchContext()
        grund = {'karte': str(self.karte), 'antrieb': 'false', 'stillstand_bestaetigt': 'true',
                 'fernbedienung': 'true', 'joy_dev': '0', 'app_dienste': 'true',
                 'rosbridge': 'true', 'durchfahrten_ordner': ''}
        grund.update(werte)
        kontext.launch_configurations.update(grund)
        return kontext

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.karte = Path(self._tmp.name) / 'map.yaml'
        self.karte.write_text('image: map.pgm\n')

    def tearDown(self):
        self._tmp.cleanup()

    def test_pruefung_vor_dem_start(self):
        if importlib.util.find_spec('launch') is None:
            self.skipTest('launch fehlt')
        modul = _lade('anlernen.launch.py')
        kern = _kern_attrappe(self.karte)
        modul._kern = lambda: kern
        # die Ortung wird auf Stufe pruefen geprüft
        self.assertEqual(modul._pruefen(self._kontext()), [])
        self.assertEqual(kern.gerufen, ['pruefen'])
        self.assertEqual(modul._pruefen(self._kontext(antrieb='true')), [])
        for werte, fehler in (
                ({'stillstand_bestaetigt': 'false'}, 'Nullpunkt'),
                ({'antrieb': 'ja'}, 'true oder false'),
                ({'antrieb': 'true', 'fernbedienung': 'false'}, 'nur mit Fernbedienung'),
                ({'karte': ''}, 'absoluten Pfad zur map.yaml'),
                ({'karte': 'relativ/map.yaml'}, 'absoluten Pfad zur map.yaml'),
                ({'karte': str(self.karte) + '.fehlt'}, 'absoluten Pfad zur map.yaml'),
                ({'durchfahrten_ordner': 'relativ'}, 'absoluten Pfad'),
                # jedes fremde Argument gälte still im ganzen Start
                ({'themen_begrenzen': 'false'}, 'nimmt das Anlernen nicht an'),
                ({'cmd_topic': '/cmd_vel_x'}, 'nimmt das Anlernen nicht an'),
                ({'linear_turbo_scale': '0.5'}, 'nimmt das Anlernen nicht an'),
                ({'hwt601_accel_ms': '100'}, 'nimmt das Anlernen nicht an')):
            with self.subTest(werte=werte):
                with self.assertRaisesRegex(RuntimeError, fehler):
                    modul._pruefen(self._kontext(**werte))
        # eine alte Aufnahme (ohne die Namen dieses Stands) startet nicht
        alt = _kern_attrappe(self.karte, quelltext=lambda p, m: ('/x/alt.py', 'scan_thema'))
        modul._kern = lambda: alt
        with self.assertRaisesRegex(RuntimeError, 'zu alt für das Anlernen'):
            modul._pruefen(self._kontext())

    def test_knoten_und_ihre_parameter(self):
        if importlib.util.find_spec('launch_ros') is None:
            self.skipTest('launch_ros fehlt')
        from launch.actions import TimerAction
        modul = _lade('anlernen.launch.py')
        kern = _kern_attrappe(self.karte)
        modul._kern = lambda: kern
        for ordner, erwartet in (('', {'scan_thema': '/scan_normiert'}),
                                 ('/tmp/df', {'scan_thema': '/scan_normiert',
                                              'durchfahrten_ordner': '/tmp/df'})):
            with self.subTest(ordner=ordner):
                aktionen = modul._knoten(self._kontext(durchfahrten_ordner=ordner))
                zeiten = [a for a in aktionen if isinstance(a, TimerAction)]
                self.assertEqual(len(zeiten), 2)
                ausfuehrbar = sorted(n._Node__node_executable
                                     for zeit in zeiten for n in zeit.actions)
                self.assertEqual(ausfuehrbar, ['amcl', 'durchfahrt_aufnahme',
                                               'global_scan_localizer', 'lifecycle_manager',
                                               'localization_guard'])
                waechter, lokalisierer, aufnahme = modul._parameter(kern, ordner)
                self.assertEqual(waechter, {
                    'auto_global_localization': True, 'require_global_scan_match': True,
                    'continuous_pose_check': True, 'unbidden_motion_watch': False})
                self.assertEqual(lokalisierer, {'continuous_pose_check': True})
                self.assertEqual(aufnahme, erwartet)
        self.assertIn('parameters=[waechter]', QUELLE)
        self.assertIn('parameters=[lokalisierer]', QUELLE)
        self.assertIn('parameters=[aufnahme]', QUELLE)
        self.assertIn('parameters=[nav2_real]', QUELLE)

    def test_argumente_sind_die_deklarierten(self):
        modul = _lade('anlernen.launch.py')
        baum = ast.parse(QUELLE)
        deklariert = sorted(
            k.args[0].value for k in ast.walk(baum) if isinstance(k, ast.Call)
            and getattr(k.func, 'id', '') == 'DeclareLaunchArgument')
        self.assertEqual(deklariert, sorted(modul.ARGUMENTE))
        self.assertIn("'antrieb', default_value='false'", QUELLE)
        self.assertIn("'stillstand_bestaetigt', default_value='false'", QUELLE)


if __name__ == '__main__':
    sys.exit(unittest.main())

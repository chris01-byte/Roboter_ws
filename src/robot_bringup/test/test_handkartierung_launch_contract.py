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


# Was rosbridge in der Handkartierung bekommt, Zeichen für Zeichen wie vor app_modus.
HEUTE = {
    'topics_sub_glob': '[/map, /robot_map_manager/status_json, /robot_map_manager/robot_pose, '
                       '/semantic_map/status_json, /kartierdienst/status_json]',
    'topics_pub_glob': '[/robot_map_manager/command_json, /semantic_map/command_json, '
                       '/kartierdienst/command_json]',
    'services_glob': '[]',
    'actions_glob': '[/rosbridge_keine_aktion]',
}
# Raumfahrt (K-6b): dieselben Listen und genau diese fünf Themen dazu.
DAZU_LESEN = ['/safety/estop', '/mission_manager/status_json', '/localization/ready']
DAZU_SENDEN = ['/safety/estop_request', '/mission_manager/command_json']
RAUMFAHRT = dict(
    HEUTE,
    topics_sub_glob=HEUTE['topics_sub_glob'][:-1] + ', ' + ', '.join(DAZU_LESEN) + ']',
    topics_pub_glob=HEUTE['topics_pub_glob'][:-1] + ', ' + ', '.join(DAZU_SENDEN) + ']')


def _zerlegt(text):
    """Wie parse_glob_string in rosbridge: Klammern ab, an Kommas trennen."""
    return [e.strip().strip("'") for e in text[1:-1].split(',') if e.strip()]


def _text(kontext, teil):
    from launch.utilities import normalize_to_list_of_substitutions, perform_substitutions
    return perform_substitutions(kontext, normalize_to_list_of_substitutions(teil))


class AppModusVertrag(unittest.TestCase):
    """app_modus (K-6b, Bereich Netzwerk): handkartierung (Vorgabe) wie bisher,
    raumfahrt genau fünf Themen mehr (NOT-AUS, Missionsauftrag, Standort), nur begrenzt."""

    @staticmethod
    def _dienste():
        modul = _lade('app_dienste.launch.py')
        modul.Node = lambda **kw: kw                     # nur die Parameter ansehen
        modul.get_package_prefix = lambda paket: '/nirgends'
        modul.get_package_share_directory = lambda paket: '/nirgends'
        modul.begrenzung_bekannt = lambda skript: []
        return modul

    @staticmethod
    def _kontext(**werte):
        from launch import LaunchContext
        kontext = LaunchContext()
        kontext.launch_configurations.update(dict(
            {'rosbridge': 'true', 'rosbridge_port': '9090', 'rosbridge_address': '0.0.0.0',
             'themen_begrenzen': 'true'}, **werte))
        return kontext

    def _globs(self, modul, kontext):
        """Die vier Listen so, wie launch sie an rosbridge übergibt."""
        knoten = modul._rosbridge(kontext)
        self.assertEqual(len(knoten), 1)
        parameter = knoten[0]['parameters'][0]
        self.assertEqual(set(parameter), {'port', 'address'} | set(HEUTE))  # kein topics_glob
        return {name: parameter[name].evaluate(kontext) for name in HEUTE}

    def _start_bis_zur_pruefung(self, modul, kontext):
        """Den Start der Reihe nach ausführen; vor der Prüfung darf nichts eingebunden sein."""
        from launch.actions import IncludeLaunchDescription
        for eintrag in modul.generate_launch_description().entities:
            self.assertNotIsInstance(eintrag, IncludeLaunchDescription,
                                     'Manager starten vor der Prüfung von app_modus')
            eintrag.execute(kontext)

    def test_vorgabe_wie_heute(self):
        quelle = (LAUNCH / 'app_dienste.launch.py').read_text(encoding='utf-8')
        self.assertIn("'app_modus', default_value='handkartierung'", quelle)
        modul = self._dienste()
        self.assertEqual(modul.APP_MODI, ('handkartierung', 'raumfahrt'))
        # ohne app_modus (wie die Tests oben) und ausdrücklich
        for werte in ({}, {'app_modus': 'handkartierung'}):
            self.assertEqual(self._globs(modul, self._kontext(**werte)), HEUTE, werte)
        # die Vorgabe so, wie launch sie setzt
        from launch.actions import DeclareLaunchArgument
        kontext = self._kontext()
        for eintrag in modul.generate_launch_description().entities:
            if isinstance(eintrag, DeclareLaunchArgument):
                eintrag.execute(kontext)
        self.assertEqual(kontext.launch_configurations['app_modus'], 'handkartierung')
        self.assertEqual(self._globs(modul, kontext), HEUTE)

    def test_raumfahrt_genau_fuenf_themen_mehr(self):
        modul = self._dienste()
        self.assertEqual(modul.RAUMFAHRT_LESEN, tuple(DAZU_LESEN))
        self.assertEqual(modul.RAUMFAHRT_SENDEN, tuple(DAZU_SENDEN))
        globs = self._globs(modul, self._kontext(app_modus='raumfahrt'))
        self.assertEqual(globs, RAUMFAHRT)
        lesen, senden = _zerlegt(globs['topics_sub_glob']), _zerlegt(globs['topics_pub_glob'])
        self.assertEqual(lesen, _zerlegt(HEUTE['topics_sub_glob']) + DAZU_LESEN)
        self.assertEqual(senden, _zerlegt(HEUTE['topics_pub_glob']) + DAZU_SENDEN)
        self.assertEqual(len(set(lesen)), len(lesen))
        self.assertEqual(len(set(senden)), len(senden))
        # Lesen und Senden getrennt: kein gefälschtes „frei“, „bereit“ oder Status
        self.assertFalse(set(lesen) & set(senden))
        # Die Handkartierung bleibt danach unverändert
        self.assertEqual(self._globs(modul, self._kontext(app_modus='handkartierung')), HEUTE)

    def test_kein_fahrbefehl_in_keiner_art(self):
        modul = self._dienste()
        for modus in modul.APP_MODI:
            globs = self._globs(modul, self._kontext(app_modus=modus))
            self.assertEqual(_zerlegt(globs['services_glob']), [], modus)
            self.assertEqual(_zerlegt(globs['actions_glob']), [modul.KEINE_AKTION], modus)
            for thema in _zerlegt(globs['topics_sub_glob']) + _zerlegt(globs['topics_pub_glob']):
                self.assertTrue(thema.startswith('/'), (modus, thema))
                for zeichen in '*?[], ':                 # fnmatch träfe sonst weitere Themen
                    self.assertNotIn(zeichen, thema, (modus, thema))
                for verboten in ('cmd_vel', 'joy', 'teleop', 'navigate'):
                    self.assertNotIn(verboten, thema, (modus, thema))

    def test_falscher_modus_bricht_ab(self):
        modul = self._dienste()
        for falsch in ('', 'Raumfahrt', 'RAUMFAHRT', 'raumfahrt ', ' handkartierung',
                       'handkartierung,raumfahrt', 'true', 'frei'):
            for bridge in ('true', 'false'):
                kontext = self._kontext(app_modus=falsch, rosbridge=bridge)
                with self.assertRaisesRegex(RuntimeError, 'app_modus:= muss handkartierung oder '
                                                          'raumfahrt sein'):
                    modul.app_modus(kontext)
                with self.assertRaisesRegex(RuntimeError, 'handkartierung oder raumfahrt'):
                    modul._rosbridge(kontext)
            with self.assertRaisesRegex(RuntimeError, 'handkartierung oder raumfahrt'):
                self._start_bis_zur_pruefung(modul, self._kontext(app_modus=falsch))

    def test_raumfahrt_nur_begrenzt(self):
        modul = self._dienste()
        for wert in ('false', 'False', '0', ' FALSE '):
            for bridge in ('true', 'false'):             # auch ohne rosbridge: nie gewollt
                kontext = self._kontext(app_modus='raumfahrt', themen_begrenzen=wert,
                                        rosbridge=bridge)
                with self.assertRaisesRegex(RuntimeError, 'Raumfahrt nur mit begrenzter '
                                                          'App-Verbindung'):
                    modul._rosbridge(kontext)
            with self.assertRaisesRegex(RuntimeError, 'Raumfahrt nur mit begrenzter'):
                self._start_bis_zur_pruefung(
                    modul, self._kontext(app_modus='raumfahrt', themen_begrenzen=wert))
        # jede andere Schreibweise heißt begrenzt (wie bisher)
        for wert in ('true', 'True', '1', 'ja', ''):
            globs = self._globs(modul, self._kontext(app_modus='raumfahrt', themen_begrenzen=wert))
            self.assertEqual(globs, RAUMFAHRT, wert)
        # Handkartierung unbegrenzt bleibt möglich (Gegenprobe der Probe, ohne Antrieb)
        kontext = self._kontext(app_modus='handkartierung', themen_begrenzen='false')
        self.assertNotIn('topics_pub_glob', modul._rosbridge(kontext)[0]['parameters'][0])

    def test_app_betrieb_nimmt_immer_die_handkartierung(self):
        from launch.actions import IncludeLaunchDescription
        betrieb = _lade('app_betrieb.launch.py')
        dienste = self._dienste()
        for von_hand in ('raumfahrt', 'handkartierung', 'quatsch'):
            # von der Kommandozeile: Startargumente gelten im ganzen Start
            kontext = self._kontext(app_modus=von_hand, themen_begrenzen='false')
            einbindung = [a for a in betrieb.generate_launch_description().entities
                          if isinstance(a, IncludeLaunchDescription)]
            self.assertEqual(len(einbindung), 1)
            # die Einbindung setzt ihre Werte vor app_dienste (wie SetLaunchConfiguration)
            werte = {_text(kontext, n): _text(kontext, w)
                     for n, w in einbindung[0].launch_arguments}
            kontext.launch_configurations.update(werte)
            self.assertEqual(werte['app_modus'], 'handkartierung', von_hand)
            self.assertEqual(dienste.app_modus(kontext), 'handkartierung')
            self.assertEqual(self._globs(dienste, kontext), HEUTE)
        # kein eigenes Startargument und kein Weg zur Raumfahrt
        quelle = (LAUNCH / 'app_betrieb.launch.py').read_text(encoding='utf-8')
        self.assertIn("'app_modus': 'handkartierung',", quelle)
        deklariert = [k for k in ast.walk(ast.parse(quelle)) if isinstance(k, ast.Call)
                      and getattr(k.func, 'id', '') == 'DeclareLaunchArgument'
                      and k.args and getattr(k.args[0], 'value', '') == 'app_modus']
        self.assertEqual(deklariert, [])
        code = '\n'.join(_zeichenketten(LAUNCH / 'app_betrieb.launch.py')).lower()
        self.assertNotIn('raumfahrt', code)

    def test_kartiersitzung_nimmt_immer_die_handkartierung(self):
        """Die Handfahrt (einziger Start mit Antrieb) bleibt bei den alten Themen."""
        from launch import LaunchContext
        from launch.actions import IncludeLaunchDescription
        sitzung = _lade('kartiersitzung.launch.py')
        dienste = self._dienste()
        leer = LaunchContext()
        # die Einbindung von app_dienste: die einzige mit themen_begrenzen
        einbindungen = [a for a in sitzung.generate_launch_description().entities
                        if isinstance(a, IncludeLaunchDescription)
                        and any(_text(leer, n) == 'themen_begrenzen'
                                for n, _ in a.launch_arguments)]
        self.assertEqual(len(einbindungen), 1)
        for von_hand in ('raumfahrt', 'handkartierung', 'quatsch'):
            # von der Kommandozeile: Startargumente gelten im ganzen Start
            kontext = self._kontext(app_modus=von_hand)
            werte = {_text(kontext, n): _text(kontext, w)
                     for n, w in einbindungen[0].launch_arguments}
            kontext.launch_configurations.update(werte)
            self.assertEqual(werte['app_modus'], 'handkartierung', von_hand)
            self.assertEqual(dienste.app_modus(kontext), 'handkartierung')
            self.assertEqual(self._globs(dienste, kontext), HEUTE)
        quelle = (LAUNCH / 'kartiersitzung.launch.py').read_text(encoding='utf-8')
        self.assertIn("'app_modus': 'handkartierung',", quelle)

    def test_karte_ansehen_reicht_den_modus_durch(self):
        from launch import LaunchContext
        from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
        quelle = (LAUNCH / 'karte_ansehen.launch.py').read_text(encoding='utf-8')
        self.assertIn("'app_modus', default_value='handkartierung'", quelle)
        beschreibung = _lade('karte_ansehen.launch.py').generate_launch_description()
        argumente = {a.name: a for a in beschreibung.entities
                     if isinstance(a, DeclareLaunchArgument)}
        einbindung = [a for a in beschreibung.entities if isinstance(a, IncludeLaunchDescription)]
        self.assertEqual(len(einbindung), 1)
        for von_hand, erwartet in ((None, 'handkartierung'), ('handkartierung', 'handkartierung'),
                                   ('raumfahrt', 'raumfahrt'), ('quatsch', 'quatsch')):
            kontext = LaunchContext()
            if von_hand is not None:
                kontext.launch_configurations['app_modus'] = von_hand
            for name in ('rosbridge', 'app_modus'):     # setzt die Vorgabe, falls nicht angegeben
                argumente[name].execute(kontext)
            werte = {_text(kontext, n): _text(kontext, w)
                     for n, w in einbindung[0].launch_arguments}
            # unverändert weiter; geprüft wird in app_dienste (test_falscher_modus_bricht_ab)
            self.assertEqual(werte['app_modus'], erwartet)

    def test_probe_prueft_weiter_die_vorgabe(self):
        # tools/kartierung/app_verbindung_probe.py startet app_dienste ohne app_modus,
        # also als Handkartierung, und nimmt /mission_manager/* als verbotene Fälle.
        probe = (PACKAGE_ROOT.parents[1] / 'tools' / 'kartierung' /
                 'app_verbindung_probe.py').read_text(encoding='utf-8')
        self.assertNotIn('app_modus', probe)
        lesen, senden = _zerlegt(HEUTE['topics_sub_glob']), _zerlegt(HEUTE['topics_pub_glob'])
        self.assertIn("'topic': '/mission_manager/status_json'", probe)
        self.assertNotIn('/mission_manager/status_json', lesen)
        for thema in ('/mission_manager/command_json', '/cmd_vel', '/joy',
                      '/robot_map_manager/status_json'):
            self.assertIn(f"'topic': '{thema}'", probe)
            self.assertNotIn(thema, senden)
        self.assertIn('/kartierdienst/status_json', lesen)
        self.assertIn('/kartierdienst/command_json', senden)


if __name__ == '__main__':
    unittest.main()

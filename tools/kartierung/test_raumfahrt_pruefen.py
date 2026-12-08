"""Tests für raumfahrt_pruefen.py und start_raumfahrt.sh (Stufe K-6b).

Ohne ROS: reine Rechnungen (Haltebereich mit NaN und Montagepose, eigene
Kontur, Drehbereich und Mastsektor, Frische, Status, Freiraum am Fahrziel und
am Startplatz, Entscheidung BEREIT), die Vorprüfung mit gespielten Prozessen,
Geräten, Auftrag, Terminal und Netz, und das echte Startskript mit gespielten
``ros2`` und ``python3`` (wie test_kartierdienst.py).

Mit ROS nur auf ausdrücklichen Wunsch (``RAUMFAHRT_ROS_TEST=1``, eigene
Domäne ``RAUMFAHRT_TEST_DOMAENE``, Vorgabe 82, nur lokal): ein gespielter
Start der Raumfahrt (alle Knotennamen, Themen, Dienste und Parameter) und
das echte Werkzeug dagegen, auch das einmalige „list“ an den gespielten
Kartenspeicher. Kein Gerät, kein Antrieb, keine Fahrbefehle. Hier so
gelaufen: ``RAUMFAHRT_ROS_TEST=1 RAUMFAHRT_TEST_DOMAENE=92 unshare --pid
--fork --mount-proc python3 -m pytest tools/kartierung/test_raumfahrt_pruefen.py``.
"""
from array import array
import json
import math
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for pfad in (HIER, REPO / 'src' / 'amadeus_map_identity', REPO / 'src' / 'robot_map_manager',
             REPO / 'src' / 'robot_navigation', REPO / 'src' / 'robot_state_estimation'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import raumfahrt_pruefen as rp  # noqa: E402

FP = 'ab' * 32
FP2 = 'cd' * 32
# Montagepose des Lasers wie stl27l.launch.py: 0,245 m vor base_link, 0,66 m
# hoch, um +90° gedreht (Frontobjekt bei -90° im Laserrahmen).
LASER_TF = ((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.pi / 4), math.cos(math.pi / 4)))
# Erfundene Koordinaten weit weg von allen Zeiten, Raten und Abständen; sie
# dürfen nie in einer Ausgabe stehen.
URSPRUNG = (10.0, 20.0, 0.0)
ZIEL_LABOR = (11.3456, 22.4321)
ZIEL_FLUR = (14.7123, 22.9876)
LAGE = (12.3456, 21.6789)
ENGE_LAGE = (10.5123, 22.5432)            # 0,46 m bis zur Randzelle: zu eng
# Gepolsterte eigene Kontur aus nav2_params_real.yaml (footprint ± 0,02 m)
KONTUR = [(0.33, 0.25), (0.33, -0.25), (-0.13, -0.25), (-0.13, 0.25)]


# ---------------------------------------------------------------------------
#  Gespielte Daten
# ---------------------------------------------------------------------------

def kartenstatus(fingerprint=FP, publisher=1, ok=True):
    return json.dumps({'schema_version': 1, 'ok': ok, 'map': {
        'snapshot_available': True, 'publisher_count': publisher,
        'summary': {'fingerprint': fingerprint, 'frame_id': 'map'}}})


def rechteck(x0, y0, x1, y1):
    return [{'x': x0, 'y': y0}, {'x': x1, 'y': y0}, {'x': x1, 'y': y1}, {'x': x0, 'y': y1}]


def raeume_liste():
    return [
        {'id': 'r1', 'name': 'Labor', 'polygon': rechteck(10.1, 20.1, 12.5, 24.9),
         'navigation_goal': {'x': ZIEL_LABOR[0], 'y': ZIEL_LABOR[1], 'yaw': 0.0}},
        {'id': 'r2', 'name': 'Flur', 'polygon': rechteck(12.6, 21.1, 14.9, 24.9),
         'navigation_goal': {'x': ZIEL_FLUR[0], 'y': ZIEL_FLUR[1], 'yaw': 1.0}},
        {'id': 'r3', 'name': 'Bad', 'polygon': rechteck(12.6, 20.1, 14.9, 21.0)},
    ]


def raumstatus(fingerprint=FP, beobachtet=FP, editierbar=True, raeume=None):
    return json.dumps({'schema_version': 1, 'ok': True, 'semantic_map': {
        'editable': editierbar, 'map_ref': {'fingerprint': fingerprint, 'frame_id': 'map'},
        'rooms': raeume_liste() if raeume is None else raeume},
        'map_manager': {'observed_fingerprint': beobachtet}})


def raumstatus_unbestaetigt(beobachtet=FP):
    """Wie semantic_map_manager vor der Bestätigung der Fassung (map_unconfirmed)."""
    return json.dumps({'schema_version': 1, 'event': 'map_binding_required', 'ok': False,
                       'last_operation': 'map_unconfirmed', 'semantic_map': {
                           'map_ref': None, 'revision': None, 'rooms': [], 'editable': False,
                           'edit_block_reason': 'Die aktuelle metrische Karte wurde noch nicht '
                                                'als gespeicherte Version bestätigt.'},
                       'map_manager': {'observed_fingerprint': beobachtet}})


def karte_daten(breite=100, hoehe=100):
    """5 m × 5 m bei 5 cm, Rand belegt, innen frei."""
    daten = []
    for zeile in range(hoehe):
        for spalte in range(breite):
            rand = zeile in (0, hoehe - 1) or spalte in (0, breite - 1)
            daten.append(100 if rand else 0)
    return daten


def karte(ursprung=URSPRUNG, fingerprint=FP):
    return {'breite': 100, 'hoehe': 100, 'raster': 0.05, 'ursprung': ursprung,
            'daten': karte_daten(), 'rahmen': 'map', 'fingerprint': fingerprint}


def scan(hindernis_punkte=0, eigen_punkte=0, seite_punkte=0, mast_punkte=0):
    """2160 Strahlen rundum; Mast hinten NaN; optional Punkte (Laserrahmen):

    hindernis: -90° in 0,125 m = 0,37 m vor base_link (im Haltebereich);
    eigen: -30° in 0,08 m (in der eigenen Kontur);
    seite: +10° in 0,40 m (links, im Drehbereich, außerhalb der Kontur);
    mast: +90° in 0,40 m (genau nach hinten, im Mastsektor).
    """
    anzahl = 2160
    schritt = 2 * math.pi / anzahl
    ranges = [3.0] * anzahl
    for i in range(anzahl):
        winkel = -math.pi + i * schritt
        if abs(winkel - math.pi / 2) < 0.3:        # Mast (nach der Drehung hinten)
            ranges[i] = math.nan

    def setze(winkel, n, abstand):
        mitte = round((winkel + math.pi) / schritt)
        for k in range(n):
            ranges[mitte - n // 2 + k] = abstand
    setze(-math.pi / 2, hindernis_punkte, 0.125)
    setze(math.radians(-30.0), eigen_punkte, 0.08)
    setze(math.radians(10.0), seite_punkte, 0.40)
    setze(math.pi / 2, mast_punkte, 0.40)
    return {'ranges': ranges, 'angle_min': -math.pi, 'angle_increment': schritt,
            'range_min': 0.05, 'range_max': 25.0, 'rahmen': 'laser_frame'}


def strahlen(*paare):
    """Scan in 0,1°-Schritten nur mit den Strahlen (Winkel im Laserrahmen [°], Abstand)."""
    ranges = [math.nan] * 3600
    for grad, abstand in paare:
        ranges[round((grad + 180.0) * 10) % 3600] = abstand
    return {'ranges': ranges, 'angle_min': -math.pi, 'angle_increment': 2 * math.pi / 3600,
            'range_min': 0.05, 'range_max': 25.0, 'rahmen': 'laser_frame'}


def hwt_status(antrieb=False, **mehr):
    """Wie cmd_vel_mission_gate._publish auf /fusion/hwt601/status_json, Quellen gesund.

    Ohne Antrieb meldet das Fahrtor immer hwt_motion_ready false und den
    Grund readonly_preflight_no_motion (Hwt601FusionHealth.motion_failure).
    """
    status = {
        'sources_ready': True, 'active_drive': antrieb, 'latched_fault': None,
        'first_fault': None, 'last_fault': None, 'recovery_state': 'HEALTHY',
        'hwt_recovery_attempts': 0, 'wheel_recovery_attempts': 0,
        'recovery_attempt_limit_per_source': 2, 'recovery_budget_s': 5.0,
        'recovery_events_tail': [{
            'event_id': 1, 'component': 'Hwt601FusionHealth',
            'observer': 'cmd_vel_mission_gate', 'state_before': 'STARTUP',
            'state_after': 'STARTUP', 'state': 'STARTUP',
            'reason': 'imu_sample_missing_stale_or_invalid', 'monotonic_s': 3.25}],
        'source_contract': {
            'contract': 'legacy', 'transport_ok': True, 'transport_degraded': False,
            'data_valid': True, 'data_fresh': True, 'raw_max_age_s': 0.2,
            'hold_required': False, 'recovery_pending': False, 'terminal_fault': None,
            'hwt_recovery_interval_s': None, 'hwt_attempts_in_window': 0,
            'hwt_lifetime_attempts': 0},
        'hwt_motion_ready': antrieb,
        'reason': 'raw_sources_ready' if antrieb else rp.HWT_OHNE_ANTRIEB,
        'resume_sequence': None,
    }
    status.update(mehr)
    return status


def endpunkte(antrieb=False):
    return {
        '/cmd_vel': (['collision_monitor'], ['base_hardware'] if antrieb else []),
        '/cmd_vel_nav_raw': (['controller_server'], ['cmd_vel_mission_gate']),
        '/cmd_vel_nav': (['cmd_vel_mission_gate'], ['velocity_smoother']),
        '/cmd_vel_smoothed': (['velocity_smoother'], ['collision_monitor']),
        '/cmd_vel_recovery_blocked': (['behavior_server'], []),
        '/cmd_vel_explore_scan_raw': ([], ['cmd_vel_mission_gate']),
        rp.NOTAUS: (['safety_monitor'], ['cmd_vel_mission_gate', 'mission_manager']),
        rp.NOTAUS_ANFORDERUNG: (['rosbridge_websocket'], ['safety_monitor']),
        '/map': ([rp.KARTENSERVER], ['amcl', 'robot_map_manager', 'rosbridge_websocket',
                                     'planner_server']),
        '/scan_normiert': (['scan_vereinheitlichen'],
                           ['collision_monitor', 'controller_server', 'amcl',
                            'cmd_vel_mission_gate']),
        '/odom': (['hwt601_mapping_ekf'], ['velocity_smoother', 'robot_map_manager']),
        rp.WIEDERGEFUNDEN: (['localization_guard'], ['cmd_vel_mission_gate', 'mission_manager',
                                                     'rosbridge_websocket']),
        '/localization/status_json': (['localization_guard'], []),
        '/robot_map_manager/robot_pose': (['robot_map_manager'], ['rosbridge_websocket']),
        rp.KARTENSTATUS: (['robot_map_manager'], ['semantic_map_manager', 'localization_guard',
                                                  'rosbridge_websocket']),
        '/semantic_map/status_json': (['semantic_map_manager'],
                                      ['mission_manager', 'rosbridge_websocket']),
        rp.HWT_STATUS: (['cmd_vel_mission_gate'], []),
        rp.MISSIONSSTATUS: (['mission_manager'], ['cmd_vel_mission_gate',
                                                  'rosbridge_websocket']),
    }


def gute_beobachtung(antrieb=False):
    knoten = [k for k in rp.RAUMFAHRT_KNOTEN
              if k != (rp.LESER_KNOTEN if antrieb else rp.ANTRIEB_KNOTEN)]
    tor = dict(rp.TOR_SOLL, hwt601_active_drive=antrieb)
    return {
        'sekunden': 4.0,
        'knoten': knoten + ['_ros2cli_daemon_82_abc'],
        'odom_anzahl': 120, 'odom_alter_s': 0.03,
        'hwt': hwt_status(antrieb), 'hwt_alter_s': 0.1,
        'lok_bereit': True, 'lok_bereit_alter_s': 0.15,
        'lok_status': {'state': 'localized', 'global_initialization': 'completed', 'reasons': []},
        'pose_anzahl': 20, 'pose_alter_s': 0.2,
        'lage': ('map',) + LAGE,
        'kartenstatus': kartenstatus(), 'kartenstatus_alter_s': 1.0,
        'raumstatus': raumstatus(), 'raumstatus_alter_s': 1.2,
        'karte': karte(),
        'estop': False, 'estop_alter_s': 0.1,
        'endpunkte': endpunkte(antrieb),
        'lebenszyklus': {k: 'active' for k in rp.LEBENSZYKLUS_KNOTEN},
        'monitor_parameter': {'observation_sources': ['laser'], 'laser.topic': '/scan_normiert',
                              'StopVorne.points': [0.43, 0.25, 0.43, -0.25, 0.31, -0.25,
                                                   0.31, 0.25],
                              'StopVorne.max_points': 3, 'polygons': ['StopVorne'],
                              'StopVorne.action_type': 'stop',
                              'cmd_vel_in_topic': 'cmd_vel_smoothed',
                              'cmd_vel_out_topic': 'cmd_vel',
                              'laser.type': 'scan', 'base_frame_id': 'base_link'},
        'monitor_schalter': {'StopVorne.enabled': True, 'laser.enabled': True},
        'glaetter_parameter': {'max_velocity': [0.12, 0.0, 0.25],
                               'min_velocity': [0.0, 0.0, -0.25]},
        'glaetter_soll': (0.0, None),
        'tor_parameter': tor,
        'app_parameter': {'topics_pub_glob': '[/robot_map_manager/command_json, '
                                             '/semantic_map/command_json, '
                                             '/kartierdienst/command_json, '
                                             '/safety/estop_request, '
                                             '/mission_manager/command_json]',
                          'topics_sub_glob': '[/map, /robot_map_manager/status_json, '
                                             '/robot_map_manager/robot_pose, '
                                             '/semantic_map/status_json, '
                                             '/kartierdienst/status_json, /safety/estop, '
                                             '/mission_manager/status_json, '
                                             '/localization/ready]',
                          'topics_glob': '', 'services_glob': '[]',
                          'actions_glob': '[/rosbridge_keine_aktion]'},
        'app_soll': rp.app_sendeliste(),
        'app_soll_lesen': rp.app_leseliste(),
        'fussabdruck': (list(KONTUR), None),
        'scan': scan(), 'scan_alter_s': 0.05,
        'laser_tf': LASER_TF, 'laser_tf_fehler': None,
        'mission': {'state': 'idle', 'phase': 'bereit', 'message': 'Bereit',
                    'go_to_room_execution': 'nav2_explicit_opt_in',
                    'semantic_map': {'available': True, 'map_fingerprint': FP,
                                     'error': None}},
        'mission_alter_s': 0.1,
    }


def app_glob_liste():
    """glob_liste aus app_dienste.launch.py, ohne die Startdatei (und launch) zu laden."""
    import ast
    baum = ast.parse(rp.APP_DIENSTE.read_text(encoding='utf-8'))
    funktion = next(k for k in baum.body
                    if isinstance(k, ast.FunctionDef) and k.name == 'glob_liste')
    namen: dict = {}
    exec(compile(ast.Module(body=[funktion], type_ignores=[]), str(rp.APP_DIENSTE), 'exec'),
         namen)
    return namen['glob_liste']


def ohne_koordinaten(test, text):
    """Keine der erfundenen Koordinaten (Fahrziele, Lage) steht in der Ausgabe."""
    for wert in (*ZIEL_LABOR, *ZIEL_FLUR, *LAGE, *ENGE_LAGE):
        for stellen in (2, 3, 4):
            for form in (f'{wert:.{stellen}f}', f'{wert:.{stellen}f}'.replace('.', ',')):
                test.assertNotIn(form, text)


def kartennachricht(k):
    """Karte als nav_msgs/OccupancyGrid-Ersatz (Rasterweite als float32 wie in ROS)."""
    raster = struct.unpack('f', struct.pack('f', k['raster']))[0]
    return SimpleNamespace(
        header=SimpleNamespace(frame_id='map'),
        info=SimpleNamespace(width=k['breite'], height=k['hoehe'], resolution=raster,
                             origin=SimpleNamespace(
                                 position=SimpleNamespace(x=k['ursprung'][0],
                                                          y=k['ursprung'][1], z=0.0),
                                 orientation=SimpleNamespace(x=0.0, y=0.0, z=0.0, w=1.0))),
        data=array('b', k['daten']))


# ---------------------------------------------------------------------------
#  Vorgaben stimmen mit den Einstellungen überein
# ---------------------------------------------------------------------------

class VorgabenTest(unittest.TestCase):
    def test_haltebereich_wie_kollisionsmonitor_einstellung(self):
        import yaml
        datei = REPO / 'src' / 'robot_bringup' / 'config' / 'kollisionsmonitor_raumfahrt.yaml'
        p = yaml.safe_load(datei.read_text())['collision_monitor']['ros__parameters']
        self.assertEqual(p['observation_sources'], rp.MONITOR_QUELLEN)
        self.assertEqual(p['laser']['topic'], rp.MONITOR_LASERTHEMA)
        self.assertEqual(p['StopVorne']['points'], [w for paar in rp.HALTEBEREICH for w in paar])
        self.assertEqual(p['StopVorne']['max_points'], rp.HALT_AB_MEHR_ALS)
        for name, soll in rp.MONITOR_SOLL.items():
            wert = p
            for teil in name.split('.'):
                wert = wert[teil]
            self.assertEqual(wert, soll, name)
        for name in rp.MONITOR_PARAMETER:
            wert = p
            for teil in name.split('.'):
                wert = wert[teil]
        # Die Schalter stehen eingeschaltet in der Datei (Nav2 nimmt sie zur Laufzeit an)
        for name, soll in rp.MONITOR_SCHALTER.items():
            feld, schalter = name.split('.')
            self.assertIs(p[feld][schalter], soll, name)
        self.assertEqual(rp.MONITOR_SOLL['laser.type'], p['laser']['type'])
        self.assertEqual(rp.MONITOR_SOLL['base_frame_id'], p['base_frame_id'])

    def test_tempo_grenze_wie_haltebereich_und_produkt(self):
        import yaml
        real = yaml.safe_load(rp.NAV2_PROFIL.read_text())['velocity_smoother']['ros__parameters']
        # StopVorne (0,12 m tief) ist für 0,12 m/s bemessen; das Produkt fährt genau so schnell
        self.assertEqual(rp.HALT_TEMPO_MPS, 0.12)
        self.assertEqual(real['max_velocity'][0], rp.HALT_TEMPO_MPS)
        kopf = (REPO / 'src' / 'robot_bringup' / 'config'
                / 'kollisionsmonitor_raumfahrt.yaml').read_text(encoding='utf-8')
        self.assertIn('Hoechstens 0,12 m/s (velocity_smoother max_velocity', kopf)
        self.assertIn('WARUM 0,12 m TIEFE', kopf)
        # Rückwärts: das Produkt (Realprofil, darüber nav2_raumfahrt.yaml) sagt nie
        self.assertEqual(rp.rueckwaerts_aus_profil(), (0.0, None))
        self.assertTrue(rp.NAV2_UEBERLAGE.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            ueber = Path(tmp) / 'ueber.yaml'
            ueber.write_text('velocity_smoother:\n  ros__parameters:\n'
                             '    min_velocity: [-0.05, 0.0, -0.25]\n')
            self.assertEqual(rp.rueckwaerts_aus_profil((rp.NAV2_PROFIL, ueber)), (-0.05, None))
            for text in ('velocity_smoother:\n  ros__parameters:\n    min_velocity: []\n',
                         'velocity_smoother:\n  ros__parameters:\n    min_velocity: [.nan]\n',
                         'velocity_smoother:\n  ros__parameters:\n    min_velocity: [true]\n',
                         'kaputt: ['):
                ueber.write_text(text)
                wert, fehler = rp.rueckwaerts_aus_profil((rp.NAV2_PROFIL, ueber))
                self.assertIsNone(wert, text)
                self.assertIn('ueber.yaml', fehler)
            ueber.write_text('x: 1\n')
            self.assertEqual(rp.rueckwaerts_aus_profil((ueber,))[0], None)

    def test_montage_wie_stl27l_vorgaben(self):
        """Die Konstanten des Werkzeugs sind die Vorgaben von stl27l.launch.py ..."""
        import ast
        start = REPO / 'src' / 'amadeus_lidar_bringup' / 'launch' / 'stl27l.launch.py'
        vorgaben = {}
        for knoten in ast.walk(ast.parse(start.read_text(encoding='utf-8'))):
            if (isinstance(knoten, ast.Call) and getattr(knoten.func, 'id', None)
                    == 'DeclareLaunchArgument'):
                name = ast.literal_eval(knoten.args[0])
                wert = next(ast.literal_eval(k.value) for k in knoten.keywords
                            if k.arg == 'default_value')
                vorgaben[name] = wert
        for achse in ('x', 'y', 'z', 'roll', 'pitch', 'yaw'):
            self.assertEqual(float(vorgaben[f'tf_{achse}']), rp.LASER_MONTAGE[achse], achse)
        self.assertEqual(set(rp.LASER_MONTAGE), {'x', 'y', 'z', 'roll', 'pitch', 'yaw'})
        self.assertIn("'--child-frame-id', 'laser_frame'", start.read_text(encoding='utf-8'))
        self.assertEqual(rp.LASER_RAHMEN, 'laser_frame')
        # ... und die Basis lässt sie unverändert (gibt nur publish_static_tf und crop)
        basis = (REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_basis.launch.py')
        baum = ast.parse(basis.read_text(encoding='utf-8'))
        laser = [k for k in ast.walk(baum) if isinstance(k, ast.Call)
                 and getattr(k.func, 'id', None) == 'IncludeLaunchDescription'
                 and "dateien['laser_start']" in ast.unparse(k)]
        self.assertEqual(len(laser), 1)
        argumente = next(k.value for k in laser[0].keywords if k.arg == 'launch_arguments')
        self.assertEqual(ast.literal_eval(argumente.func.value),
                         {'publish_static_tf': 'true', 'crop': 'true'})
        # Die Montagepose der Tests ist genau diese
        self.assertEqual(rp.montage_abweichung(LASER_TF)[0], 0.0)
        self.assertLess(rp.montage_abweichung(LASER_TF)[1], 0.01)

    def test_statusquellen_aus_den_startdateien(self):
        """Jeder erwartete Absender wird unter genau diesem Namen gestartet."""
        texte = {
            'karte_ansehen': (REPO / 'src' / 'robot_bringup' / 'launch'
                              / 'karte_ansehen.launch.py').read_text(),
            'basis': (REPO / 'src' / 'robot_bringup' / 'launch'
                      / 'raumfahrt_basis.launch.py').read_text(),
            'kern': (REPO / 'src' / 'robot_bringup' / 'launch'
                     / 'raumfahrt_kern.launch.py').read_text(),
            'karten': (REPO / 'src' / 'robot_map_manager' / 'launch'
                       / 'map_manager.launch.py').read_text(),
            'raeume': (REPO / 'src' / 'semantic_map_manager' / 'launch'
                       / 'semantic_map_manager.launch.py').read_text(),
        }
        for thema, knoten in rp.STATUS_QUELLEN.items():
            with self.subTest(thema=thema):
                self.assertIn(knoten, rp.RAUMFAHRT_KNOTEN)
                self.assertTrue(any(f"name='{knoten}'" in t or f'name="{knoten}"' in t
                                    or f"KARTENSERVER = '{knoten}'" in t
                                    for t in texte.values()), knoten)
        # /odom: der EKF ist der einzige Besitzer (odometry/filtered -> /odom)
        self.assertIn("remappings=[('odometry/filtered', '/odom')]", texte['basis'])
        self.assertIn("'ausgang': '/scan_normiert'", texte['basis'])
        for thema in ('/robot_map_manager/robot_pose', rp.KARTENSTATUS):
            self.assertIn(thema, (REPO / 'src' / 'robot_map_manager' / 'config'
                                  / 'robot_map_manager.yaml').read_text())
        self.assertIn('/semantic_map/status_json', (REPO / 'src' / 'semantic_map_manager'
                                                    / 'config' / 'semantic_map_manager.yaml'
                                                    ).read_text())
        waechter = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                    / 'localization_guard.py').read_text()
        self.assertIn("'status_topic', '/localization/status_json'", waechter)

    def test_nebenknoten_aus_dem_quelltext(self):
        """Die Nebenknoten der eigenen Prozesse heißen so, wie der Quelltext sie anlegt."""
        quelle = (REPO / 'src' / 'base_hardware' / 'base_hardware'
                  / 'encoder_publication.py').read_text()
        self.assertIn("node_name='hwt601_encoder_shadow_output'", quelle)
        antrieb = (REPO / 'src' / 'base_hardware' / 'base_hardware'
                   / 'base_hardware_node.py').read_text()
        self.assertIn("node_name='base_hardware_feedback_output'", antrieb)
        kreisel = (REPO / 'src' / 'robot_state_estimation' / 'robot_state_estimation'
                   / 'hwt601_imu_node.py').read_text()
        self.assertIn("node_name=self.get_name()+'_output'", kreisel)
        basis = (REPO / 'src' / 'robot_bringup' / 'launch'
                 / 'raumfahrt_basis.launch.py').read_text()
        self.assertIn("'isolate_feedback_output': True", basis)
        for name in ('hwt601_encoder_shadow_output', 'base_hardware_feedback_output',
                     'hwt601_shadow_reader_output'):
            self.assertIn(name, rp.NEBENKNOTEN)
        for name in ('launch_ros_4711', 'transform_listener_impl_5f3a9c', '_ros2cli_daemon_0_x',
                     'raumfahrt_pruefen_ab', 'raumauftrag_12', 'local_costmap'):
            self.assertTrue(rp.ist_bekannter_knoten(name), name)
        for name in ('rviz', 'launch_ros_x', 'transform_listener_impl_xyz', 'teleop',
                     'launch_ros_12_extra', 'mein_local_costmap'):
            self.assertFalse(rp.ist_bekannter_knoten(name), name)

    def test_freiraum_wie_in_der_app(self):
        swift = (REPO / 'ios' / 'Robotersteuerung' / 'Robotersteuerung' / 'Models'
                 / 'RobotMapModels.swift').read_text()
        self.assertRegex(swift, r'minimumClearanceMeters = 0\.60\b')
        self.assertRegex(swift, rf'occupiedThreshold = {rp.BELEGT_AB}\b')
        self.assertEqual(rp.FREIRAUM_M, 0.60)
        kopf = (REPO / 'src' / 'robot_bringup' / 'config'
                / 'kollisionsmonitor_raumfahrt.yaml').read_text(encoding='utf-8')
        self.assertIn('0,60 m', kopf)
        self.assertIn('0,50 m', kopf)

    def test_drehbereich_wie_haltebereich(self):
        ecke = max(math.hypot(x, y) for x, y in rp.HALTEBEREICH)
        self.assertLessEqual(ecke, rp.DREHRING_M)
        self.assertAlmostEqual(ecke, 0.4975, places=3)
        self.assertEqual(rp.drehring_m(), rp.DREHRING_M)
        groesser = [(0.5, 0.25), (0.5, -0.25), (0.31, -0.25), (0.31, 0.25)]
        self.assertAlmostEqual(rp.drehring_m(groesser), math.hypot(0.5, 0.25))

    def test_mastsektor_wie_lasereinstellung(self):
        import yaml
        laser = yaml.safe_load((REPO / 'src' / 'amadeus_lidar_bringup' / 'config'
                                / 'stl27l.yaml').read_text())['amadeus_stl27l']['ros__parameters']
        self.assertIs(laser['laser_scan_dir'], True)          # gespiegelt
        start = (REPO / 'src' / 'amadeus_lidar_bringup' / 'launch'
                 / 'stl27l.launch.py').read_text()
        self.assertIn("'tf_yaw', default_value='1.5708'", start)
        # nativ im Uhrzeigersinn, gespiegelt (-a) und um +90° gedreht
        sektor = sorted(((360.0 - laser[grenze]) + 90.0) % 360.0
                        for grenze in ('angle_crop_min', 'angle_crop_max'))
        self.assertEqual(tuple(sektor), rp.MAST_SEKTOR_GRAD)
        kopf = (REPO / 'src' / 'robot_bringup' / 'config'
                / 'kollisionsmonitor_raumfahrt.yaml').read_text(encoding='utf-8')
        self.assertIn('146..214 Grad', kopf)

    def test_eigene_kontur_aus_dem_realprofil(self):
        kontur, fehler = rp.fussabdruck_aus_profil()
        self.assertIsNone(fehler)
        for (x, y), (sx, sy) in zip(kontur, KONTUR):
            self.assertAlmostEqual(x, sx)
            self.assertAlmostEqual(y, sy)
        ueberlage = (REPO / 'src' / 'robot_bringup' / 'config'
                     / 'nav2_raumfahrt.yaml').read_text(encoding='utf-8')
        self.assertIn('footprint_clearing_enabled: False', ueberlage)

    def test_eigene_kontur_ohne_polsterung_und_kaputt(self):
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp) / 'nav2.yaml'
            datei.write_text('local_costmap:\n  local_costmap:\n    ros__parameters:\n'
                             '      footprint: "[[0.3, 0.2], [0.3, -0.2], [-0.1, -0.2], '
                             '[-0.1, 0.2]]"\n')
            self.assertEqual(rp.fussabdruck_aus_profil(datei)[0],
                             [(0.3, 0.2), (0.3, -0.2), (-0.1, -0.2), (-0.1, 0.2)])
            datei.write_text('local_costmap:\n  local_costmap:\n    ros__parameters:\n'
                             '      footprint: "[[0.3, 0.0], [0.0, -0.2], [-0.1, 0.0]]"\n'
                             '      footprint_padding: 0.05\n')
            # Nav2 (padFootprint): Vorzeichen 0 bleibt 0
            kontur = rp.fussabdruck_aus_profil(datei)[0]
            for (x, y), (sx, sy) in zip(kontur, [(0.35, 0.0), (0.0, -0.25), (-0.15, 0.0)]):
                self.assertAlmostEqual(x, sx)
                self.assertAlmostEqual(y, sy)
            self.assertEqual(len(kontur), 3)
            for text in ('kaputt: [', 'local_costmap: {}\n',
                         'local_costmap:\n  local_costmap:\n    ros__parameters:\n'
                         '      footprint: "[[0.3, 0.2]]"\n',
                         'local_costmap:\n  local_costmap:\n    ros__parameters:\n'
                         '      footprint: "[[0.3, 0.2], [0.3, -0.2], [-0.1, -0.2]]"\n'
                         '      footprint_padding: -1.0\n'):
                datei.write_text(text)
                kontur, fehler = rp.fussabdruck_aus_profil(datei)
                self.assertIsNone(kontur, text)
                self.assertIn('nav2.yaml', fehler)
            self.assertIsNone(rp.fussabdruck_aus_profil(Path(tmp) / 'fehlt.yaml')[0])

    def test_sendeliste_der_app_aus_app_dienste(self):
        themen, fehler = rp.app_sendeliste()
        self.assertIsNone(fehler)
        self.assertEqual(themen, ['/robot_map_manager/command_json', '/semantic_map/command_json',
                                  '/kartierdienst/command_json', '/safety/estop_request',
                                  '/mission_manager/command_json'])
        for thema in rp.APP_MUSS_SENDEN:
            self.assertIn(thema, themen)
        themen, fehler = rp.app_leseliste()
        self.assertIsNone(fehler)
        self.assertEqual(themen, ['/map', '/robot_map_manager/status_json',
                                  '/robot_map_manager/robot_pose', '/semantic_map/status_json',
                                  '/kartierdienst/status_json', '/safety/estop',
                                  '/mission_manager/status_json', '/localization/ready'])
        for thema in rp.APP_MUSS_LESEN:
            self.assertIn(thema, themen)
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp) / 'app_dienste.launch.py'
            for text in ("APP_SENDEN = ('/a',)\n", 'APP_SENDEN = (\n',
                         "APP_SENDEN = ('/a',)\nRAUMFAHRT_SENDEN = (irgendwas(),)\n",
                         "APP_SENDEN = ('/a',)\nRAUMFAHRT_SENDEN = ('kein_schraegstrich',)\n"):
                datei.write_text(text)
                self.assertIsNone(rp.app_sendeliste(datei)[0], text)
            self.assertIsNone(rp.app_sendeliste(Path(tmp) / 'fehlt.py')[0])

    def test_geraete_wie_einstellungen(self):
        geraete = dict(rp.GERAETE)
        text = (REPO / 'src' / 'base_hardware' / 'config' / 'encoder_shadow.yaml').read_text()
        self.assertIn(f'port: {geraete["Antrieb und Radsensoren"]}\n', text)
        text = (REPO / 'src' / 'base_hardware' / 'config'
                / 'base_hardware_params.yaml').read_text()
        self.assertIn(f'rs485_port: "{geraete["Antrieb und Radsensoren"]}"', text)
        text = (REPO / 'src' / 'robot_state_estimation' / 'config'
                / 'hwt601_shadow.yaml').read_text()
        self.assertIn(f'port: {geraete["Kreisel"]}\n', text)
        text = (REPO / 'src' / 'amadeus_lidar_bringup' / 'launch' / 'stl27l.launch.py').read_text()
        self.assertIn(f"'port', default_value='{geraete['Laser']}'", text)

    def test_pakete_des_auftrags_vollstaendig(self):
        vorgegeben = {'nav2_amcl', 'nav2_collision_monitor', 'nav2_bt_navigator',
                      'nav2_controller', 'nav2_planner', 'nav2_behaviors',
                      'nav2_velocity_smoother', 'nav2_lifecycle_manager', 'nav2_map_server',
                      'robot_localization', 'rosbridge_server', 'safety_monitor',
                      'mission_manager', 'robot_navigation', 'amadeus_lidar_bringup',
                      'robot_state_estimation', 'base_hardware', 'robot_map_manager',
                      'semantic_map_manager'}
        self.assertLessEqual(vorgegeben, set(rp.PAKETE))

    def test_fahrtor_parameter_gibt_es(self):
        tor = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
               / 'cmd_vel_mission_gate.py').read_text()
        hwt = (REPO / 'src' / 'robot_state_estimation' / 'robot_state_estimation'
               / 'hwt601_fusion_guard.py').read_text()
        for name in rp.TOR_PARAMETER:
            self.assertTrue(f"'{name}'" in tor or f"'{name}'" in hwt, name)

    def test_hwt_status_wie_das_fahrtor(self):
        """Die gespielte HWT-Meldung hat genau die Felder, die das Fahrtor sendet."""
        tor = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
               / 'cmd_vel_mission_gate.py').read_text()
        block = tor.split('health_status = {', 1)[1].split('}', 1)[0]
        felder = set(re.findall(r"'(\w+)':", block))
        nachtrag = tor.split('health_status.update(', 1)[1].split('\n            worker', 1)[0]
        felder |= set(re.findall(r'(\w+)=', nachtrag))
        self.assertEqual(felder, set(hwt_status()))
        self.assertIn(f"'{rp.HWT_STATUS}'", tor)

    def test_ohne_antrieb_gibt_das_fahrtor_nie_frei(self):
        from robot_state_estimation.hwt601_fusion_health import Hwt601FusionHealth
        for antrieb, erwartet in ((False, rp.HWT_OHNE_ANTRIEB), (True, None)):
            gesund = Hwt601FusionHealth(antrieb)
            with mock.patch.object(gesund, 'source_failure', return_value=None):
                self.assertEqual(gesund.motion_failure(), erwartet)
            krank = Hwt601FusionHealth(antrieb)
            with mock.patch.object(krank, 'source_failure', return_value='wheel_stale'):
                self.assertEqual(krank.motion_failure(), 'wheel_stale')

    def test_app_modus_raumfahrt_erlaubt_not_aus_und_raumauftrag(self):
        text = (REPO / 'src' / 'robot_bringup' / 'launch' / 'app_dienste.launch.py').read_text()
        senden = re.search(r'RAUMFAHRT_SENDEN = \(([^)]*)\)', text).group(1)
        for thema in rp.APP_MUSS_SENDEN:
            self.assertIn(f"'{thema}'", senden)
        # Dienste zu, Aktionen nur die nicht vorhandene, kein topics_glob
        self.assertIn(f"KEINE_AKTION = '{rp.APP_KEINE_AKTION}'", text)
        self.assertIn("'services_glob': ParameterValue('[]', value_type=str)", text)
        self.assertNotIn("'topics_glob'", text)
        self.assertEqual(set(rp.APP_PARAMETER) - {'topics_glob'},
                         {'topics_pub_glob', 'topics_sub_glob', 'services_glob',
                          'actions_glob'})
        lesen = re.search(r'RAUMFAHRT_LESEN = \(([^)]*)\)', text).group(1)
        for thema in rp.APP_MUSS_LESEN:
            self.assertIn(f"'{thema}'", lesen)
        for name in rp.APP_PARAMETER:
            if name != 'topics_glob':
                self.assertIn(f"'{name}'", text)

    def test_echte_raumfahrt_im_missionsdienst(self):
        text = (REPO / 'src' / 'mission_manager' / 'mission_manager'
                / 'execution_policy.py').read_text()
        self.assertIn(f"GO_TO_ROOM_NAV2_STATUS = '{rp.GO_TO_ROOM_ECHT}'", text)

    def test_statusquellen_wie_der_start(self):
        kern = (REPO / 'src' / 'robot_bringup' / 'launch'
                / 'raumfahrt_kern.launch.py').read_text()
        ansehen = (REPO / 'src' / 'robot_bringup' / 'launch'
                   / 'karte_ansehen.launch.py').read_text()
        self.assertIn(f"KARTENSERVER = '{rp.KARTENSERVER}'", ansehen)
        for knoten in ('localization_guard', 'cmd_vel_mission_gate', 'mission_manager'):
            self.assertIn(f"name='{knoten}'", kern)
        self.assertEqual(set(rp.STATUS_QUELLEN.values()) - set(rp.RAUMFAHRT_KNOTEN), set())


# ---------------------------------------------------------------------------
#  Haltebereich, Montagepose, NaN, eigene Kontur, Drehbereich
# ---------------------------------------------------------------------------

class HaltebereichTest(unittest.TestCase):
    def test_punkt_im_polygon_wie_der_monitor(self):
        polygon = rp.HALTEBEREICH
        self.assertTrue(rp.im_haltebereich(0.37, 0.0, polygon))
        self.assertTrue(rp.im_haltebereich(0.42, -0.249, polygon))
        self.assertFalse(rp.im_haltebereich(0.30, 0.0, polygon))
        self.assertFalse(rp.im_haltebereich(0.44, 0.0, polygon))
        self.assertFalse(rp.im_haltebereich(0.37, 0.26, polygon))
        self.assertFalse(rp.im_haltebereich(-0.37, 0.0, polygon))

    def test_drehen_wie_tf2(self):
        q = LASER_TF[1]                              # +90° um z
        x, y, z = rp.drehen(q, (0.0, -1.0, 0.0))
        self.assertAlmostEqual(x, 1.0)
        self.assertAlmostEqual(y, 0.0)
        self.assertAlmostEqual(z, 0.0)
        x, y, _ = rp.drehen((0.0, 0.0, 1.0, 0.0), (1.0, 0.0, 0.0))   # 180°
        self.assertAlmostEqual(x, -1.0)
        self.assertAlmostEqual(y, 0.0)

    def test_zaehlt_nur_gueltige_punkte_mit_montagepose(self):
        s = scan(hindernis_punkte=9)
        self.assertEqual(rp.punkte_im_haltebereich(s, LASER_TF), 9)
        # ohne Montagepose lägen dieselben Strahlen außerhalb
        ohne = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))
        self.assertEqual(rp.punkte_im_haltebereich(s, ohne), 0)
        # NaN, unendlich, zu nah und zu weit zählen nicht
        mitte = round((-math.pi / 2 + math.pi) / s['angle_increment'])
        for k, wert in enumerate((math.nan, math.inf, 0.01, 30.0)):
            s['ranges'][mitte - 4 + k] = wert
        self.assertEqual(rp.punkte_im_haltebereich(s, LASER_TF), 5)

    def test_rueckwaerts_montierter_laser(self):
        s = {'ranges': [0.37], 'angle_min': math.pi, 'angle_increment': 0.0,
             'range_min': 0.05, 'range_max': 10.0}
        self.assertEqual(rp.punkte_im_haltebereich(s, ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0))), 1)
        self.assertEqual(rp.punkte_im_haltebereich(s, ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))), 0)

    def test_richtung_in_base_link(self):
        richtungen = [round(r) % 360 for _, _, r in rp.laserpunkte(
            strahlen((-90.0, 1.0), (0.0, 1.0), (90.0, 1.0), (180.0, 1.0)), LASER_TF)]
        self.assertEqual(richtungen, [270, 0, 90, 180])     # -90° im Laser = vorne

    def test_mastsektor(self):
        for richtung, drin in ((145.9, False), (146.0, True), (180.0, True), (214.0, True),
                               (214.1, False), (0.0, False), (-180.0, True), (540.0, True)):
            self.assertEqual(rp.im_mastsektor(richtung), drin, richtung)

    def test_eigene_kontur_und_drehbereich(self):
        # -30° in 0,08 m: in der Kontur; +10° in 0,40 m: im Drehbereich (0,43 m um base_link)
        self.assertEqual(rp.laser_naehe(strahlen((-30.0, 0.08)), LASER_TF, KONTUR), (1, 0))
        self.assertEqual(rp.laser_naehe(strahlen((10.0, 0.40)), LASER_TF, KONTUR), (0, 1))
        # genau hinten (Mastsektor) zählt nicht, knapp daneben (145°) schon
        self.assertEqual(rp.laser_naehe(strahlen((90.0, 0.40)), LASER_TF, KONTUR), (0, 0))
        self.assertEqual(rp.laser_naehe(strahlen((55.0, 0.45)), LASER_TF, KONTUR), (0, 1))
        # vorne im Haltebereich (0,37 m) liegt auch im Drehbereich
        self.assertEqual(rp.laser_naehe(strahlen((-90.0, 0.125)), LASER_TF, KONTUR), (0, 1))
        # weiter als 0,50 m um base_link: frei
        self.assertEqual(rp.laser_naehe(strahlen((10.0, 0.55), (-90.0, 0.30)), LASER_TF,
                                        KONTUR), (0, 0))
        # ohne Kontur zählt alles im Ring (fail closed)
        self.assertEqual(rp.laser_naehe(strahlen((-30.0, 0.08)), LASER_TF, []), (0, 1))
        # der ganze gespielte Scan
        self.assertEqual(rp.laser_naehe(scan(eigen_punkte=5, seite_punkte=2, mast_punkte=7),
                                        LASER_TF, KONTUR), (5, 2))
        self.assertEqual(rp.laser_naehe(scan(), LASER_TF, KONTUR), (0, 0))

    def test_parameter_humble_und_jazzy(self):
        humble = rp.polygon_aus_parameter([0.43, 0.25, 0.43, -0.25, 0.31, -0.25, 0.31, 0.25])
        jazzy = rp.polygon_aus_parameter('[[0.43, 0.25], [0.43, -0.25], [0.31, -0.25], '
                                         '[0.31, 0.25]]')
        self.assertEqual(humble, list(rp.HALTEBEREICH))
        self.assertEqual(jazzy, list(rp.HALTEBEREICH))
        for falsch in (None, [], [0.1, 0.2, 0.3], 'kein json', [0.1, 'x', 0.3, 0.4, 0.5, 0.6],
                       [math.nan] * 8, [True] * 8):
            self.assertIsNone(rp.polygon_aus_parameter(falsch), falsch)

    def test_themenliste_der_app(self):
        self.assertEqual(rp.glob_liste('[/a, /b/c]'), ['/a', '/b/c'])
        self.assertEqual(rp.glob_liste("['/a', '/b/c']"), ['/a', '/b/c'])
        self.assertEqual(rp.glob_liste('[/a,,/b,]'), ['/a', '/b'])
        self.assertEqual(rp.glob_liste('[]'), [])
        self.assertEqual(rp.glob_liste('[ ]'), [])
        self.assertIsNone(rp.glob_liste(None))
        self.assertIsNone(rp.glob_liste(''))
        self.assertIsNone(rp.glob_liste('/a, /b'))
        self.assertEqual(rp.platzhalter(['/a', '/b*', '/c?', '/d[x]', '/e{f}', '/g!']),
                         ['/b*', '/c?', '/d[x]', '/e{f}', '/g!'])

    @staticmethod
    def rosbridge_humble(wert):
        """rosbridge_websocket.py, Humble 1.3.x (wörtlich die Zerlegung)."""
        return [element.strip().strip("'") for element in wert[1:-1].split(',')
                if len(element.strip().strip("'")) > 0]

    @staticmethod
    def rosbridge_jazzy(wert):
        """rosbridge_websocket.py, Jazzy 2.7.x (parse_glob_string, wörtlich)."""
        if not wert:
            return None
        if wert == '[]':
            return []
        return [s.strip().strip("'") for s in wert[1:-1].split(',') if s.strip()]

    def test_themenliste_genau_wie_rosbridge(self):
        """Was das Werkzeug als Liste annimmt, liest rosbridge genauso; sonst None.

        Gegenbeispiele der Gegenprüfung: Anführungszeichen (rosbridge nimmt
        '"/a"' wörtlich, die App erreichte /safety/estop_request nie) und
        Leerraum vor oder nach den Klammern (rosbridge liest '[/a' bzw. '/b]').
        """
        senden = rp.app_sendeliste()[0]
        lesen = rp.app_leseliste()[0]
        nur_karte = rp._app_listen(rp.APP_DIENSTE, ('APP_SENDEN',))[0]
        formatieren = app_glob_liste()          # so baut app_dienste.launch.py die Werte
        gut = [formatieren(senden), formatieren(lesen), formatieren(nur_karte),
               formatieren([rp.APP_KEINE_AKTION]), '[]', "['/a', '/b']", '[/a,/b]',
               '[/a, , /b, ]']
        for wert in gut:
            with self.subTest(wert=wert):
                liste_ = rp.glob_liste(wert)
                self.assertIsNotNone(liste_)
                self.assertEqual(liste_, self.rosbridge_humble(wert))
                self.assertEqual(liste_, self.rosbridge_jazzy(wert))
        self.assertEqual(rp.glob_liste(formatieren(senden)), senden)
        self.assertEqual(rp.glob_liste(formatieren(lesen)), lesen)
        schlecht = ['[' + ', '.join(f'"{t}"' for t in senden) + ']',
                    ' [' + ', '.join(senden) + ']',
                    '[' + ', '.join(senden) + '] ',
                    '[' + ', '.join(senden) + ']\n',
                    "[/a, '']", '[/a b]', '[[/a], /b]', '[/a]]', 'x/a, /b]', '[/a, /b',
                    '"[/a]"', '', None, 7]
        for wert in schlecht:
            with self.subTest(wert=wert):
                self.assertIsNone(rp.glob_liste(wert))
        # Die Gegenbeispiele: rosbridge liest dort wirklich etwas anderes
        mit_zeichen = '[' + ', '.join(f'"{t}"' for t in senden) + ']'
        self.assertNotIn(rp.NOTAUS_ANFORDERUNG, self.rosbridge_humble(mit_zeichen))
        self.assertNotIn(senden[0], self.rosbridge_humble(' [' + ', '.join(senden) + ']'))
        self.assertNotIn(senden[-1], self.rosbridge_humble('[' + ', '.join(senden) + '] '))


# ---------------------------------------------------------------------------
#  Freiraum, Räume, Startplatz
# ---------------------------------------------------------------------------

def gitter(zellen, breite=40, hoehe=40, raster=0.1, ursprung=(0.0, 0.0, 0.0)):
    daten = [0] * (breite * hoehe)
    for (zeile, spalte), wert in zellen.items():
        daten[zeile * breite + spalte] = wert
    return {'breite': breite, 'hoehe': hoehe, 'raster': raster, 'ursprung': ursprung,
            'daten': daten, 'fingerprint': FP}


class FreiraumTest(unittest.TestCase):
    def test_abstand_bis_zum_rand_der_zelle_wie_die_app(self):
        k = gitter({(20, 30): 100})
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), 0.95)
        k = gitter({(20, 15): -1})               # unbekannt zählt wie belegt
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), 0.45)
        k = gitter({(25, 25): 100})              # schräg: bis zur Ecke
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), math.hypot(0.45, 0.45))
        k = gitter({(20, 30): 64, (20, 31): 65})  # 64 gilt als frei, ab 65 belegt
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), 1.05)

    def test_kartenrand_und_ausserhalb(self):
        k = gitter({})
        self.assertAlmostEqual(rp.freiraum_m(k, 0.3, 2.0), 0.3)
        self.assertIsNone(rp.freiraum_m(k, -0.2, 2.0))
        self.assertIsNone(rp.freiraum_m(k, 2.0, 4.5))
        self.assertIsNone(rp.freiraum_m(k, math.nan, 1.0))
        self.assertIsNone(rp.freiraum_m(None, 1.0, 1.0))
        falsch = dict(k, daten=[0] * 10)
        self.assertIsNone(rp.freiraum_m(falsch, 1.0, 1.0))

    def test_gedrehter_ursprung(self):
        gerade = gitter({(20, 30): 100})
        gedreht = gitter({(20, 30): 100}, ursprung=(5.0, -1.0, math.pi / 2))
        # lokaler Punkt (2,05 | 2,05) liegt bei gedrehtem Ursprung in der Welt bei
        # (ox - ly, oy + lx)
        self.assertAlmostEqual(rp.freiraum_m(gedreht, 5.0 - 2.05, -1.0 + 2.05),
                               rp.freiraum_m(gerade, 2.05, 2.05))

    def test_schwelle_060_ist_genug_059_nicht(self):
        k = gitter({(20, 26): 100})              # Zelle x 2,6..2,7, y 2,0..2,1
        genau = rp.freiraum_m(k, 2.0, 2.05)
        self.assertAlmostEqual(genau, 0.60)
        self.assertTrue(rp.freiraum_genug(genau))
        knapp = rp.freiraum_m(k, 2.01, 2.05)
        self.assertAlmostEqual(knapp, 0.59)
        self.assertFalse(rp.freiraum_genug(knapp))
        self.assertFalse(rp.freiraum_genug(0.45))
        self.assertFalse(rp.freiraum_genug(None))

    def test_raeume_ohne_koordinaten(self):
        zeilen, gruende, fahrbereit = rp.raeume_pruefen(raumstatus(), karte())
        text = '\n'.join(zeilen)
        self.assertEqual(gruende, [])
        self.assertEqual(fahrbereit, ['Labor'])
        self.assertIn('Labor: Fahrziel da, im eigenen Raum, Freiraum 1,30 m – genug', text)
        self.assertIn('Flur: Fahrziel da, im eigenen Raum, Freiraum 0,24 m – zu eng', text)
        self.assertIn('Bad: kein Fahrziel', text)
        self.assertIn('Raumfahrt möglich nach: Labor', text)
        ohne_koordinaten(self, text)

    def test_fahrziel_mit_060_und_059(self):
        k = gitter({(20, 26): 100}, ursprung=(10.0, 20.0, 0.0))
        for x, genug in ((12.0, True), (12.01, False)):
            raeume = [{'id': 'r1', 'name': 'Labor', 'polygon': rechteck(10.1, 20.1, 13.9, 23.9),
                       'navigation_goal': {'x': x, 'y': 22.05, 'yaw': 0.0}}]
            zeilen, gruende, fahrbereit = rp.raeume_pruefen(raumstatus(raeume=raeume), k)
            with self.subTest(x=x):
                self.assertEqual(fahrbereit, ['Labor'] if genug else [])
                self.assertEqual(bool(gruende), not genug)
                if not genug:
                    self.assertIn('Freiraum 0,59 m – zu eng', '\n'.join(zeilen))
                    self.assertIn('mindestens 0,60 m', gruende[0])

    def test_kein_brauchbares_fahrziel_ist_ein_grund(self):
        raeume = raeume_liste()[1:]
        zeilen, gruende, fahrbereit = rp.raeume_pruefen(raumstatus(raeume=raeume), karte())
        self.assertEqual(fahrbereit, [])
        self.assertTrue(any('kein Raum mit Fahrziel und genug Freiraum' in g for g in gruende))
        # Ziel außerhalb des eigenen Raums zählt nicht
        raeume = raeume_liste()[:1]
        raeume[0]['polygon'] = rechteck(12.6, 21.1, 14.9, 24.9)
        zeilen, gruende, fahrbereit = rp.raeume_pruefen(raumstatus(raeume=raeume), karte())
        self.assertEqual(fahrbereit, [])
        self.assertIn('NICHT im eigenen Raum', '\n'.join(zeilen))
        # ohne Karte und ohne lesbaren Status
        _, gruende, _ = rp.raeume_pruefen(raumstatus(), None)
        self.assertIn('keine Karte /map empfangen', gruende)
        _, gruende, _ = rp.raeume_pruefen('{kaputt', karte())
        self.assertEqual(gruende, ['Räume unbekannt'])
        _, gruende, _ = rp.raeume_pruefen(raumstatus(raeume=[]), karte())
        self.assertEqual(gruende, ['keine Räume im Raumspeicher'])

    def test_startplatz(self):
        def pruefe(lage, k):
            zeilen, gruende = [], []
            rp._startplatz({'lage': lage, 'karte': k}, zeilen, gruende)
            ohne_koordinaten(self, '\n'.join(zeilen + gruende))
            return zeilen, gruende
        zeilen, gruende = pruefe(('map',) + LAGE, karte())
        self.assertEqual(gruende, [])
        self.assertEqual(zeilen, ['Startplatz: Freiraum auf der Karte 1,63 m – genug'])
        zeilen, gruende = pruefe(('map',) + ENGE_LAGE, karte())
        self.assertEqual(zeilen, ['Startplatz: Freiraum auf der Karte 0,46 m – zu eng'])
        self.assertIn('Startplatz zu eng (Freiraum 0,46 m auf der Karte, mindestens 0,60 m)',
                      gruende[0])
        k = gitter({(20, 26): 100})
        self.assertEqual(pruefe(('map', 2.0, 2.05), k)[1], [])
        self.assertIn('Startplatz zu eng', pruefe(('map', 2.01, 2.05), k)[1][0])
        for lage, k, teil in ((None, karte(), 'keine Position'),
                              (('odom',) + LAGE, karte(), 'nicht im Rahmen map'),
                              (('map', math.nan, 1.0), karte(), 'nicht im Rahmen map'),
                              (('map',) + LAGE, None, 'keine Karte /map'),
                              (('map', 30.0, 1.0), karte(), 'außerhalb der Karte')):
            with self.subTest(teil=teil):
                gruende = pruefe(lage, k)[1]
                self.assertEqual(len(gruende), 1)
                self.assertIn(teil, gruende[0])


# ---------------------------------------------------------------------------
#  Zustand: Entscheidung BEREIT / NICHT BEREIT
# ---------------------------------------------------------------------------

class ZustandTest(unittest.TestCase):
    def bewerte(self, b, erwartet=None):
        bereit, zeilen = rp.bewerte_zustand(b, erwartet)
        ohne_koordinaten(self, '\n'.join(zeilen))
        return bereit, zeilen

    def test_bereit_ohne_antrieb(self):
        bereit, zeilen = self.bewerte(gute_beobachtung())
        self.assertTrue(bereit, zeilen[-1])
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)')
        text = '\n'.join(zeilen)
        for teil in ('Antrieb laut Netz: ohne Antrieb',
                     'HWT-Prüfung: bereit ohne Antrieb (Quellen gesund; ohne Antrieb gibt das '
                     'Fahrtor nichts frei) (readonly_preflight_no_motion)',
                     'Wiederfinden (/localization/ready): bestätigt',
                     'Karte und Räume: gebunden (Fingerabdruck abababababab',
                     'Startplatz: Freiraum auf der Karte 1,63 m – genug',
                     'NOT-AUS (/safety/estop): frei', 'Fremde Starts im Netz: keine',
                     'Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): keine',
                     'Absender der 10 Status- und Sensorthemen (/map, /scan_normiert, /odom, '
                     'Wiederfinden, Position, Karten- und Raumspeicher, HWT-Prüfung, '
                     'Missionsstatus): je genau der vorgesehene',
                     'Verbindung zur App: läuft, begrenzt; sendet genau die 5 vorgesehenen '
                     'Themen, liest genau die 8 vorgesehenen Themen (mit NOT-AUS und '
                     'Raumauftrag); keine Dienste, keine Aktionen',
                     'Kollisionsmonitor: Zustand active, Quellen laser, Haltebereich wie '
                     'vorgesehen, hält an (StopVorne), Kette cmd_vel_smoothed -> cmd_vel, '
                     'eingeschaltet: StopVorne.enabled, laser.enabled',
                     'Tempo (velocity_smoother): vorwärts höchstens 0,12 m/s, rückwärts nie '
                     '(StopVorne ist für höchstens 0,12 m/s bemessen)',
                     'Montagepose des Lasers (base_link -> laser_frame): wie gemessen '
                     '(Abweichung 0,0 cm, 0,0 Grad; erlaubt 1 cm, 1 Grad)',
                     'Laserpunkte im Haltebereich: 0 (der Monitor hält ab 4)',
                     'Laserpunkte in der eigenen Kontur (footprint mit Polsterung): 0 '
                     '(höchstens 3)',
                     'Laserpunkte im Drehbereich (bis 0,50 m um base_link, ohne eigene Kontur '
                     'und Mastsektor): 0',
                     'Fahrbefehle /cmd_vel: Sender collision_monitor; Empfänger keiner',
                     'Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                     'collision_monitor -> niemand',
                     'Raumkarte im mission_manager: die gebundene Karte',
                     'Mission: idle / bereit – Bereit',
                     'Fahrtor: Raumfahrt ohne Nahbereichssensoren an'):
            self.assertIn(teil, text)

    def test_bereit_mit_antrieb(self):
        bereit, zeilen = self.bewerte(gute_beobachtung(antrieb=True), erwartet=True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertEqual(zeilen[-1], 'BEREIT (mit Antrieb)')
        self.assertIn('AUFTRAG.md', zeilen[-2])
        self.assertIn('HWT-Prüfung: bereit (raw_sources_ready)', '\n'.join(zeilen))
        self.assertIn('collision_monitor -> base_hardware', '\n'.join(zeilen))

    def test_verlangter_modus_muss_laufen(self):
        bereit, zeilen = self.bewerte(gute_beobachtung(), erwartet=True)
        self.assertFalse(bereit)
        self.assertIn('verlangt mit Antrieb, es läuft ohne Antrieb', zeilen[-1])
        bereit, zeilen = self.bewerte(gute_beobachtung(antrieb=True), erwartet=False)
        self.assertFalse(bereit)

    def test_hwt_pruefung_je_modus(self):
        faelle = (
            # (Antrieb im Netz, HWT-Meldung, bereit, Teil des Grundes)
            (False, hwt_status(False), True, None),
            (False, hwt_status(False, sources_ready=False, reason='wheel_stale'), False,
             'HWT-Prüfung nicht bereit (wheel_stale)'),
            (False, hwt_status(False, reason='awaiting_explore_resume'), False,
             'HWT-Prüfung nicht bereit (awaiting_explore_resume)'),
            (False, hwt_status(False, wheel_recovery_attempts=1), False,
             'seit dem Start 1-mal HOLD'),
            (False, hwt_status(False, hwt_recovery_attempts=1, wheel_recovery_attempts=1),
             False, 'seit dem Start 2-mal HOLD'),
            (False, {k: v for k, v in hwt_status(False).items()
                     if k != 'wheel_recovery_attempts'}, False, 'Zähler der HOLDs fehlen'),
            (False, hwt_status(False, active_drive=True), False,
             'HWT-Prüfung im Fahrtor rechnet mit Antrieb'),
            # die alte, falsche Erwartung: ohne Antrieb kein hwt_motion_ready true
            (False, hwt_status(False, hwt_motion_ready=True, reason='raw_sources_ready'), False,
             'HWT-Prüfung nicht bereit (raw_sources_ready)'),
            (True, hwt_status(True), True, None),
            (True, hwt_status(True, hwt_motion_ready=False, reason='awaiting_explore_resume'),
             False, 'HWT-Prüfung nicht bereit (awaiting_explore_resume)'),
            (True, hwt_status(True, hwt_motion_ready=False, reason='readonly_preflight_no_motion',
                              active_drive=False), False, 'rechnet ohne Antrieb'),
        )
        for antrieb, hwt, bereit, teil in faelle:
            with self.subTest(antrieb=antrieb, teil=teil):
                b = gute_beobachtung(antrieb)
                b['hwt'] = hwt
                ok, zeilen = self.bewerte(b, antrieb)
                self.assertEqual(ok, bereit, zeilen[-1])
                if teil:
                    self.assertIn(teil, zeilen[-1])

    def test_jeder_grund_macht_nicht_bereit(self):
        def setze(**werte):
            return lambda b: b.update(werte)

        def endpunkt(thema, sender=None, empfaenger=None):
            def aendern(b):
                alt = b['endpunkte'].get(thema, ([], []))
                b['endpunkte'][thema] = (alt[0] if sender is None else sender,
                                         alt[1] if empfaenger is None else empfaenger)
            return aendern

        def knoten_weg(name):
            return lambda b: b['knoten'].remove(name)

        def knoten_dazu(name):
            return lambda b: b['knoten'].append(name)

        faelle = [
            (knoten_weg(rp.LESER_KNOTEN), 'weder Antrieb (base_hardware) noch Leser'),
            (knoten_dazu('base_hardware'), 'laufen beide'),
            (knoten_dazu('collision_monitor'), 'doppelt im Netz: collision_monitor'),
            (knoten_dazu('slam_toolbox'), 'Knoten eines anderen Starts laufen im Netz: '
                                          'slam_toolbox'),
            (knoten_dazu('joy_node'), 'Knoten eines anderen Starts laufen im Netz: joy_node'),
            (knoten_dazu('kartierdienst'), 'anderen Starts laufen im Netz: kartierdienst'),
            (knoten_dazu('explore_node'), 'anderen Starts laufen im Netz: explore_node'),
            (knoten_dazu('map_server'), 'anderen Starts laufen im Netz: map_server'),
            (knoten_dazu('rosapi'), 'rosapi läuft im Netz'),
            (knoten_dazu('rosapi_params'), 'rosapi läuft im Netz'),
            (setze(odom_alter_s=1.5), 'Odometrie /odom'),
            (setze(odom_anzahl=10), 'Odometrie /odom'),
            (setze(hwt=None, hwt_alter_s=None), 'HWT-Prüfung des Fahrtors meldet nichts'),
            (setze(hwt={'hwt_motion_ready': False, 'reason': 'wheel_stale'}),
             'HWT-Prüfung nicht bereit (wheel_stale)'),
            (setze(hwt={'hwt_motion_ready': True, 'reason': 'x', 'active_drive': True}),
             'HWT-Prüfung im Fahrtor rechnet mit Antrieb'),
            (setze(hwt_alter_s=2.0), 'HWT-Prüfung zu alt'),
            (setze(lok_bereit=False), 'Wiederfinden nicht bestätigt'),
            (setze(lok_bereit_alter_s=1.4), 'Wiederfinden nicht bestätigt'),
            (setze(pose_alter_s=2.0), 'Position für die App fehlt oder ist alt'),
            (setze(kartenstatus=kartenstatus(publisher=2)), 'Karte und Räume nicht gebunden'),
            (setze(raumstatus=raumstatus(editierbar=False)), 'Karte und Räume nicht gebunden'),
            (setze(raumstatus=raumstatus(fingerprint=FP2, beobachtet=FP2)),
             'Karte und Räume nicht gebunden'),
            (setze(kartenstatus_alter_s=6.0), 'Karte und Räume nicht gebunden'),
            (setze(kartenstatus=None, kartenstatus_alter_s=None), 'Karte und Räume nicht'),
            (setze(karte=None), 'keine Karte /map empfangen'),
            (setze(karte=karte(fingerprint=FP2)),
             'die empfangene Karte /map ist nicht die gebundene Karte'),
            (setze(karte=karte(fingerprint=None)),
             'Fingerabdruck der empfangenen Karte /map nicht berechenbar'),
            (setze(raumstatus=raumstatus(raeume=raeume_liste()[1:])),
             'kein Raum mit Fahrziel und genug Freiraum (mindestens 0,60 m)'),
            (setze(lage=('map',) + ENGE_LAGE), 'Startplatz zu eng (Freiraum 0,46 m'),
            (setze(lage=None), 'Freiraum am Startplatz nicht prüfbar (keine Position)'),
            (setze(estop=True), 'NOT-AUS aktiv'),
            (setze(estop_alter_s=1.5), 'NOT-AUS-Zustand fehlt oder ist alt'),
            (setze(estop=None, estop_alter_s=None), 'NOT-AUS-Zustand fehlt oder ist alt'),
            (endpunkt(rp.NOTAUS, sender=['safety_monitor', 'rosbridge_websocket']),
             'den NOT-AUS sollte genau safety_monitor senden'),
            (endpunkt(rp.NOTAUS, empfaenger=['cmd_vel_mission_gate']),
             'mission_manager empfängt den NOT-AUS nicht'),
            (endpunkt(rp.NOTAUS_ANFORDERUNG, empfaenger=[]),
             'safety_monitor empfängt die NOT-AUS-Anforderung der App nicht'),
            (endpunkt('/map', sender=[rp.KARTENSERVER, 'map_server']),
             '/map sollte genau karte_ansehen_map_server senden, senden: '
             'karte_ansehen_map_server, map_server'),
            (endpunkt('/map', sender=['_ros2cli_77']),
             '/map sollte genau karte_ansehen_map_server senden, senden: _ros2cli_77'),
            (endpunkt(rp.WIEDERGEFUNDEN, sender=[]),
             '/localization/ready sollte genau localization_guard senden, senden: keiner'),
            (endpunkt(rp.WIEDERGEFUNDEN, sender=['localization_guard', 'raumfahrt_pruefen_1']),
             '/localization/ready sollte genau localization_guard senden'),
            (endpunkt(rp.HWT_STATUS, sender=['cmd_vel_mission_gate', 'explore_node']),
             '/fusion/hwt601/status_json sollte genau cmd_vel_mission_gate senden'),
            (endpunkt(rp.MISSIONSSTATUS, sender=['mission_manager', 'mission_manager']),
             '/mission_manager/status_json sollte genau mission_manager senden'),
            # F5: weitere Status- und Sensorthemen mit genau einem Absender
            (endpunkt('/scan_normiert', sender=['scan_vereinheitlichen', 'laser_spiel']),
             '/scan_normiert sollte genau scan_vereinheitlichen senden, senden: laser_spiel, '
             'scan_vereinheitlichen'),
            (endpunkt('/scan_normiert', sender=[]),
             '/scan_normiert sollte genau scan_vereinheitlichen senden, senden: keiner'),
            (endpunkt('/odom', sender=['hwt601_mapping_ekf', 'base_hardware']),
             '/odom sollte genau hwt601_mapping_ekf senden'),
            (endpunkt('/odom', sender=['_ros2cli_33']),
             '/odom sollte genau hwt601_mapping_ekf senden, senden: _ros2cli_33'),
            (endpunkt('/robot_map_manager/robot_pose', sender=['robot_map_manager', 'rviz']),
             '/robot_map_manager/robot_pose sollte genau robot_map_manager senden'),
            (endpunkt(rp.KARTENSTATUS, sender=['robot_map_manager', 'robot_map_manager']),
             '/robot_map_manager/status_json sollte genau robot_map_manager senden'),
            (endpunkt('/semantic_map/status_json', sender=['semantic_map_manager',
                                                           'raumfahrt_pruefen_x']),
             '/semantic_map/status_json sollte genau semantic_map_manager senden'),
            (endpunkt('/localization/status_json', sender=['global_scan_localizer']),
             '/localization/status_json sollte genau localization_guard senden, senden: '
             'global_scan_localizer'),
            (knoten_weg('rosbridge_websocket'), 'Verbindung zur App läuft nicht'),
            (setze(app_parameter=None), 'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(topics_pub_glob=''),
             'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(services_glob=''),
             'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(
                topics_pub_glob='[/robot_map_manager/command_json]'),
             'die App darf nicht senden: /semantic_map/command_json, '
             '/kartierdienst/command_json, /safety/estop_request, /mission_manager/command_json'),
            (lambda b: b['app_parameter'].update(
                topics_pub_glob=b['app_parameter']['topics_pub_glob'][:-1] + ', /cmd_vel]'),
             'die App darf mehr senden als vorgesehen: /cmd_vel'),
            (lambda b: b['app_parameter'].update(
                topics_pub_glob=b['app_parameter']['topics_pub_glob'][:-1]
                + ', /semantic_map/status_json]'),
             'die App darf mehr senden als vorgesehen: /semantic_map/status_json'),
            (lambda b: b['app_parameter'].update(
                topics_pub_glob=b['app_parameter']['topics_pub_glob'][:-1]
                + ', /mission_manager/command_json]'),
             'Sendeliste der App nennt Themen doppelt: /mission_manager/command_json'),
            (lambda b: b['app_parameter'].update(topics_glob='[/cmd_vel]'),
             'lässt Fahrbefehle durch: /cmd_vel'),
            (lambda b: b['app_parameter'].update(
                topics_pub_glob=b['app_parameter']['topics_pub_glob'][:-1] + ', /mission_*]'),
             'Platzhalter in der App-Verbindung: /mission_*'),
            (lambda b: b['app_parameter'].update(topics_glob='[/sem?ntic]'),
             'Platzhalter in der App-Verbindung: /sem?ntic'),
            (lambda b: b['app_parameter'].update(services_glob='[/collision_monitor/*]'),
             'die App darf Dienste rufen: /collision_monitor/*'),
            (lambda b: b['app_parameter'].update(services_glob='[/collision_monitor/*]'),
             'Platzhalter in der App-Verbindung: /collision_monitor/*'),
            (lambda b: b['app_parameter'].update(actions_glob='[/navigate_to_pose]'),
             'die App darf Aktionen senden: /navigate_to_pose'),
            (setze(app_soll=(None, 'app_dienste.launch.py nicht lesbar (OSError)')),
             'Sendeliste der App nicht prüfbar'),
            (setze(app_soll_lesen=(None, 'app_dienste.launch.py nicht lesbar (OSError)')),
             'Leseliste der App nicht prüfbar'),
            (lambda b: b['app_parameter'].update(topics_sub_glob=''),
             'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(
                topics_sub_glob=b['app_parameter']['topics_sub_glob'].replace(
                    '/safety/estop, ', '')),
             'die App darf nicht lesen: /safety/estop – ohne /safety/estop ist der NOT-AUS '
             'der App nicht bedienbar'),
            (lambda b: b['app_parameter'].update(
                topics_sub_glob=b['app_parameter']['topics_sub_glob'][:-1] + ', /tf]'),
             'die App darf mehr lesen als vorgesehen: /tf'),
            (lambda b: b['app_parameter'].update(
                topics_sub_glob=b['app_parameter']['topics_sub_glob'][:-1] + ', /semantic*]'),
             'Platzhalter in der App-Verbindung: /semantic*'),
            (lambda b: b['lebenszyklus'].update(collision_monitor='inactive'),
             'Kollisionsmonitor nicht aktiv (inactive)'),
            (setze(monitor_parameter=None), 'Einstellung des Kollisionsmonitors nicht lesbar'),
            (lambda b: b['monitor_parameter'].update(observation_sources=['laser', 'vl53_links']),
             'Kollisionsmonitor hört nicht genau auf den Laser'),
            (lambda b: b['monitor_parameter'].update({'laser.topic': '/scan'}),
             'Laserquelle des Kollisionsmonitors ist /scan'),
            (lambda b: b['monitor_parameter'].update({'StopVorne.points': [0.5, 0.25, 0.5, -0.25,
                                                                           0.31, -0.25, 0.31,
                                                                           0.25]}),
             'Haltebereich StopVorne weicht'),
            (lambda b: b['monitor_parameter'].update({'StopVorne.max_points': 10}),
             'StopVorne.max_points 10 statt 3'),
            (lambda b: b['monitor_parameter'].update(polygons=['StopVorne', 'LangsamVorne']),
             "Kollisionsmonitor: polygons ['StopVorne', 'LangsamVorne'] statt ['StopVorne']"),
            (lambda b: b['monitor_parameter'].update({'StopVorne.action_type': 'slowdown'}),
             'Kollisionsmonitor: StopVorne.action_type slowdown statt stop'),
            (lambda b: b['monitor_parameter'].update(cmd_vel_in_topic='cmd_vel_nav'),
             'Kollisionsmonitor: cmd_vel_in_topic cmd_vel_nav statt cmd_vel_smoothed'),
            (lambda b: b['monitor_parameter'].update(cmd_vel_out_topic='cmd_vel_x'),
             'Kollisionsmonitor: cmd_vel_out_topic cmd_vel_x statt cmd_vel'),
            # F1: Schalter, Quellentyp, Rahmen und Tempo (zur Laufzeit änderbar)
            (lambda b: b['monitor_schalter'].update({'StopVorne.enabled': False}),
             'Kollisionsmonitor: StopVorne.enabled false statt true – der Haltebereich hält '
             'nichts an'),
            (lambda b: b['monitor_schalter'].update({'laser.enabled': False}),
             'Kollisionsmonitor: laser.enabled false statt true – der Laser zählt nicht'),
            (lambda b: b['monitor_schalter'].update({'laser.enabled': None}),
             'Kollisionsmonitor: laser.enabled nicht lesbar statt true'),
            (lambda b: b['monitor_schalter'].update({'laser.enabled': 'true'}),
             'Kollisionsmonitor: laser.enabled „true“ statt true'),
            (lambda b: b['monitor_schalter'].pop('StopVorne.enabled'),
             'Kollisionsmonitor: StopVorne.enabled nicht lesbar (keine Antwort)'),
            (setze(monitor_schalter=None),
             'Kollisionsmonitor: StopVorne.enabled nicht lesbar (keine Antwort)'),
            (lambda b: b['monitor_parameter'].update({'laser.type': 'pointcloud'}),
             'Kollisionsmonitor: laser.type pointcloud statt scan'),
            (lambda b: b['monitor_parameter'].update(base_frame_id='base_footprint'),
             'Kollisionsmonitor: base_frame_id base_footprint statt base_link'),
            (lambda b: b['glaetter_parameter'].update(max_velocity=[0.2, 0.0, 0.25]),
             'velocity_smoother fährt bis 0,20 m/s vorwärts; StopVorne (0,12 m tief) ist für '
             'höchstens 0,12 m/s bemessen'),
            (lambda b: b['glaetter_parameter'].update(min_velocity=[-0.1, 0.0, -0.25]),
             'velocity_smoother erlaubt rückwärts bis 0,10 m/s, das Produkt nie (min_velocity 0) '
             '– hinten hält nichts an'),
            (setze(glaetter_parameter=None),
             'Tempo des velocity_smoother nicht lesbar (max_velocity, min_velocity)'),
            (lambda b: b['glaetter_parameter'].update(max_velocity=[]),
             'Tempo des velocity_smoother nicht lesbar'),
            (setze(glaetter_soll=(None, 'nav2_params_real.yaml: OSError')),
             'Rückwärtsgrenze des Produkts nicht lesbar (nav2_params_real.yaml: OSError)'),
            (setze(glaetter_soll=(-0.05, None), glaetter_parameter={
                'max_velocity': [0.12, 0.0, 0.25], 'min_velocity': [-0.1, 0.0, -0.25]}),
             'erlaubt rückwärts bis 0,10 m/s, das Produkt höchstens 0,05 m/s'),
            # F2: Montagepose des Lasers live gegen die gemessene
            (setze(laser_tf=((0.245, 0.0, 0.66), (0.0, 0.0, -math.sin(math.pi / 4),
                                                  math.cos(math.pi / 4)))),
             'Montagepose des Lasers weicht von der gemessenen ab (0,0 cm, 180,0 Grad'),
            (setze(laser_tf=((0.265, 0.0, 0.66), LASER_TF[1])),
             'Montagepose des Lasers weicht von der gemessenen ab (2,0 cm, 0,0 Grad'),
            (setze(laser_tf=((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.radians(46.0)),
                                                  math.cos(math.radians(46.0))))),
             'Montagepose des Lasers weicht von der gemessenen ab (0,0 cm, 2,0 Grad'),
            (setze(laser_tf=((math.nan, 0.0, 0.66), LASER_TF[1])),
             'Montagepose des Lasers weicht von der gemessenen ab (nicht lesbar'),
            (lambda b: b['scan'].update(rahmen='base_laser'),
             'Laserscan im Rahmen base_laser statt laser_frame'),
            (setze(scan=scan(hindernis_punkte=4)), '4 Laserpunkte im Haltebereich'),
            (setze(scan=scan(eigen_punkte=4)),
             'Amadeus sieht sich selbst: 4 Punkte in der eigenen Kontur'),
            (setze(scan=scan(seite_punkte=1)), '1 Laserpunkte im Drehbereich (bis 0,50 m um '
                                               'base_link)'),
            (setze(fussabdruck=(None, 'nav2_params_real.yaml: KeyError')),
             'eigene Kontur (footprint aus nav2_params_real.yaml) nicht lesbar'),
            (setze(scan=None, scan_alter_s=None), 'kein Laserscan /scan_normiert'),
            (setze(scan_alter_s=1.5), 'Laserscan zu alt'),
            (setze(laser_tf=None, laser_tf_fehler='LookupException'),
             'Montagepose des Lasers (TF) fehlt'),
            (endpunkt('/cmd_vel', empfaenger=['base_hardware']),
             '/cmd_vel sollte niemand empfangen'),
            (endpunkt('/cmd_vel', sender=['collision_monitor', '_ros2cli_1234']),
             '/cmd_vel sollte genau collision_monitor senden'),
            (endpunkt('/cmd_vel_nav_raw', sender=['controller_server', 'behavior_server']),
             '/cmd_vel_nav_raw sollte genau controller_server senden'),
            (endpunkt('/cmd_vel_teleop', sender=['teleop_twist_joy_node']),
             'fremder Sender auf /cmd_vel_teleop: teleop_twist_joy_node'),
            (endpunkt('/cmd_vel_recovery_blocked', empfaenger=['base_hardware']),
             '/cmd_vel_recovery_blocked sollte niemand empfangen'),
            (setze(tor_parameter=None), 'Einstellung des Fahrtors (cmd_vel_mission_gate) nicht'),
            (lambda b: b['tor_parameter'].update(room_motion_without_near_field=False),
             'room_motion_without_near_field false statt true'),
            (lambda b: b['tor_parameter'].update(allow_explore_mission=True),
             'allow_explore_mission true statt false'),
            (lambda b: b['tor_parameter'].update(hwt601_active_drive=True),
             'hwt601_active_drive true statt false'),
            (lambda b: b['lebenszyklus'].update(bt_navigator=None),
             'Nav2 nicht vollständig aktiv: bt_navigator (keine Antwort)'),
            (setze(mission=None, mission_alter_s=None), 'mission_manager meldet nichts'),
            (setze(mission_alter_s=3.0), 'Missionsstatus zu alt'),
            (lambda b: b['mission'].update(go_to_room_execution='simulation_only_no_navigation'),
             'nur simuliert'),
            (lambda b: b['mission'].update(semantic_map={
                'available': False, 'error': 'Noch kein gueltiger Semantik-Status empfangen'}),
             'mission_manager hat keine gültige Raumkarte (Noch kein gueltiger'),
            (lambda b: b['mission'].pop('semantic_map'), 'mission_manager hat keine gültige'),
            (lambda b: b['mission'].update(semantic_map={'available': True,
                                                         'map_fingerprint': FP2}),
             'mission_manager kennt eine andere Karte als Karten- und Raumspeicher'),
        ]
        for aendern, erwartet in faelle:
            with self.subTest(erwartet=erwartet):
                b = gute_beobachtung()
                aendern(b)
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: '), zeilen[-1])
                self.assertIn(erwartet, zeilen[-1])

    def test_fahrbefehlskette_empfaenger_genau(self):
        """Genau ein echter Empfänger je Kettenglied; sonst ein Grund und keine Kettenzeile."""
        faelle = (
            ('/cmd_vel_nav_raw', [], 'sollte genau cmd_vel_mission_gate empfangen, empfangen: '
                                     'keiner'),
            ('/cmd_vel_nav_raw', ['cmd_vel_mission_gate', 'velocity_smoother'],
             'empfangen: cmd_vel_mission_gate, velocity_smoother'),
            ('/cmd_vel_nav_raw', ['cmd_vel_mission_gate', 'cmd_vel_mission_gate'],
             'empfangen: cmd_vel_mission_gate, cmd_vel_mission_gate'),
            ('/cmd_vel_nav', ['collision_monitor'],
             '/cmd_vel_nav sollte genau velocity_smoother empfangen, empfangen: '
             'collision_monitor'),
            ('/cmd_vel_nav', ['velocity_smoother', 'base_hardware'],
             '/cmd_vel_nav sollte genau velocity_smoother empfangen'),
            ('/cmd_vel_smoothed', [], '/cmd_vel_smoothed sollte genau collision_monitor '
                                      'empfangen, empfangen: keiner'),
            ('/cmd_vel_smoothed', ['collision_monitor', 'base_hardware'],
             '/cmd_vel_smoothed sollte genau collision_monitor empfangen'),
        )
        for thema, empfaenger, teil in faelle:
            with self.subTest(thema=thema, empfaenger=empfaenger):
                b = gute_beobachtung()
                b['endpunkte'][thema] = (b['endpunkte'][thema][0], empfaenger)
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertIn(teil, zeilen[-1])
                self.assertFalse(any(z.startswith('Fahrbefehlskette:') for z in zeilen))
        # Kette mit falschem /cmd_vel-Empfänger: auch keine Kettenzeile
        b = gute_beobachtung()
        b['endpunkte']['/cmd_vel'] = (['collision_monitor'], ['base_hardware'])
        _, zeilen = self.bewerte(b)
        self.assertFalse(any(z.startswith('Fahrbefehlskette:') for z in zeilen))

    def test_mitlesende_werkzeuge_sind_erlaubt(self):
        b = gute_beobachtung()
        b['endpunkte']['/cmd_vel'] = (['collision_monitor'], ['_ros2cli_77', 'raumfahrt_pruefen_x',
                                                              'raumauftrag_ab12cd34'])
        b['endpunkte']['/cmd_vel_recovery_blocked'] = (['behavior_server'], ['_ros2cli_78'])
        for thema, (sender, empfaenger) in list(b['endpunkte'].items()):
            if thema in rp.ERWARTETE_EMPFAENGER:
                b['endpunkte'][thema] = (sender, empfaenger + ['raumauftrag_ab12cd34',
                                                               'kartiersitzung_1', '_ros2cli_2'])
        b['knoten'] += ['raumauftrag_ab12cd34', 'raumfahrt_pruefen_x']
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])

    def test_beobachter_nur_als_empfaenger(self):
        self.assertIn('raumauftrag_', rp.BEOBACHTER)
        self.assertTrue(rp.ist_beobachter('raumauftrag_1234abcd'))
        # als Sender zählt ein Raumauftrag wie jeder andere (auch vor dem Start)
        b = gute_beobachtung()
        b['endpunkte']['/cmd_vel_nav'] = (['cmd_vel_mission_gate', 'raumauftrag_1'],
                                          ['velocity_smoother'])
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('/cmd_vel_nav sollte genau cmd_vel_mission_gate senden', zeilen[-1])

    def test_schalter_nicht_deklariert_ist_zulaessig_und_gemeldet(self):
        """Älteres Nav2 ohne enabled: nicht abschaltbar, also bereit, aber sichtbar gemeldet."""
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                b = gute_beobachtung(antrieb)
                b['monitor_schalter'] = {name: rp.NICHT_DEKLARIERT for name in rp.MONITOR_SCHALTER}
                bereit, zeilen = self.bewerte(b, antrieb)
                self.assertTrue(bereit, zeilen[-1])
                self.assertIn('Kollisionsmonitor: StopVorne.enabled, laser.enabled nicht '
                              'deklariert (älteres Nav2 ohne diesen Schalter: lässt sich nicht '
                              'abschalten, gilt als an)', zeilen)
        b = gute_beobachtung()
        b['monitor_schalter'] = {'StopVorne.enabled': rp.NICHT_DEKLARIERT, 'laser.enabled': False}
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('laser.enabled false statt true', zeilen[-1])
        self.assertIn('Kollisionsmonitor: StopVorne.enabled nicht deklariert', '\n'.join(zeilen))

    def test_schalter_antwort_einzeln(self):
        """get_parameters je Name: leer = nicht deklariert, ein Wert = der Wert."""
        def antwort(*werte):
            return SimpleNamespace(values=[SimpleNamespace(type=1, bool_value=w) for w in werte])
        self.assertIs(rp._schalter(antwort()), rp.NICHT_DEKLARIERT)
        self.assertIs(rp._schalter(antwort(True)), True)
        self.assertIs(rp._schalter(antwort(False)), False)
        self.assertIsNone(rp._schalter(antwort(True, True)))
        self.assertEqual(repr(rp.NICHT_DEKLARIERT), 'nicht deklariert')
        # Leer heißt nur dann nicht deklariert, wenn list_parameters den Namen nicht kennt
        antworten = {'StopVorne.enabled': antwort(), 'laser.enabled': antwort(True)}
        self.assertEqual(rp.schalter_auswerten(antworten, {'StopVorne.points', 'laser.topic'}),
                         {'StopVorne.enabled': rp.NICHT_DEKLARIERT, 'laser.enabled': True})
        # deklariert, aber ohne Wert, oder list_parameters ohne Antwort: nicht lesbar
        self.assertEqual(rp.schalter_auswerten(antworten, {'StopVorne.enabled'}),
                         {'StopVorne.enabled': None, 'laser.enabled': True})
        self.assertEqual(rp.schalter_auswerten(antworten, None),
                         {'StopVorne.enabled': None, 'laser.enabled': True})
        self.assertEqual(rp.schalter_auswerten({'laser.enabled': antwort(False)}, set()),
                         {'laser.enabled': False})
        b = gute_beobachtung()
        b['monitor_schalter'] = rp.schalter_auswerten(antworten, {'StopVorne.enabled'})
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('Kollisionsmonitor: StopVorne.enabled nicht lesbar statt true', zeilen[-1])

    def test_unbekannte_knoten_mit_antrieb_ein_grund_ohne_ein_hinweis(self):
        """Erlaubnisliste: unbekannte Knoten sperren mit Antrieb, ohne Antrieb nur Hinweis."""
        for unbekannt in (['rviz'], ['rviz', 'mein_werkzeug'], ['teleop_spiel']):
            with self.subTest(unbekannt=unbekannt):
                b = gute_beobachtung(antrieb=True)
                b['knoten'] += unbekannt
                bereit, zeilen = self.bewerte(b, True)
                self.assertFalse(bereit)
                self.assertIn('unbekannte Knoten im Netz: ' + ', '.join(sorted(unbekannt))
                              + ' – mit Antrieb nur Knoten der Raumfahrt', zeilen[-1])
                # ohne verlangten Modus: der Antrieb läuft laut Netz -> auch ein Grund
                self.assertFalse(self.bewerte(b)[0])
                b = gute_beobachtung()
                b['knoten'] += unbekannt
                bereit, zeilen = self.bewerte(b, False)
                self.assertTrue(bereit, zeilen[-1])
                self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)')
                self.assertTrue(zeilen[-2].startswith('HINWEIS: unbekannte Knoten im Netz: '
                                                      + ', '.join(sorted(unbekannt))), zeilen[-2])
                self.assertIn('mit Antrieb NICHT BEREIT', zeilen[-2])
                self.assertIn('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): '
                              + ', '.join(sorted(unbekannt)), zeilen)
        # bekannt: Nebenknoten und mitlesende Werkzeuge, auch mit Antrieb
        b = gute_beobachtung(antrieb=True)
        b['knoten'] += ['launch_ros_4711', 'transform_listener_impl_5f3a9c', 'local_costmap',
                        'global_costmap', 'bt_navigator_navigate_to_pose_rclcpp_node',
                        'bt_navigator_navigate_through_poses_rclcpp_node',
                        'base_hardware_feedback_output', 'raumfahrt_pruefen_ab12',
                        'raumauftrag_cd34', '_ros2cli_4242']
        bereit, zeilen = self.bewerte(b, True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertFalse(any(z.startswith('HINWEIS') for z in zeilen))
        # Bekannte Konflikte (anderer Start, rosapi) bleiben immer ein Grund, nicht doppelt
        b = gute_beobachtung()
        b['knoten'] += ['slam_toolbox', 'rosapi']
        bereit, zeilen = self.bewerte(b, False)
        self.assertFalse(bereit)
        self.assertIn('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): keine', zeilen)

    def test_montagepose_von_der_kommandozeile_faellt_auf(self):
        """Gegenprüfung: tf_yaw:=-1.5708 bzw. tf_x:=-0.245 tf_yaw:=0.0 galten als BEREIT."""
        gedreht = ((0.245, 0.0, 0.66), (0.0, 0.0, -math.sin(math.pi / 4), math.cos(math.pi / 4)))
        hinten = ((-0.245, 0.0, 0.66), (0.0, 0.0, 0.0, 1.0))
        for name, tf in (('tf_yaw', gedreht), ('tf_x und tf_yaw', hinten)):
            with self.subTest(name=name):
                b = gute_beobachtung()
                b['scan'] = scan(hindernis_punkte=40)   # Hindernis 0,37 m vor base_link
                b['laser_tf'] = tf
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertIn('Montagepose des Lasers weicht von der gemessenen ab', zeilen[-1])
                self.assertIn('Montagepose des Lasers (base_link -> laser_frame): ANDERS als '
                              'gemessen', '\n'.join(zeilen))
        # Grenzen: 1 cm und 1 Grad gelten noch als gemessen
        knapp = ((0.245 + 0.0099, 0.0, 0.66),
                 (0.0, 0.0, math.sin(math.radians(45.49)), math.cos(math.radians(45.49))))
        abstand, winkel = rp.montage_abweichung(knapp)
        self.assertLess(abstand, 0.01)
        self.assertLess(winkel, 1.0)
        b = gute_beobachtung()
        b['laser_tf'] = knapp
        self.assertTrue(self.bewerte(b)[0])
        self.assertEqual(rp.montage_abweichung(((0.245, 0.0, 0.66), (0.0, 0.0, 0.0, 0.0)))[1],
                         180.0)
        self.assertEqual(rp.montage_abweichung(((0.245, 0.0, 0.66), (0.0, 0.0, 1.0)))[1], 180.0)
        self.assertEqual(rp.montage_abweichung((('x', 0.0, 0.66), LASER_TF[1])),
                         (math.inf, 180.0))

    def test_laufende_mission_ist_nur_ein_hinweis(self):
        b = gute_beobachtung()
        b['mission'] = dict(b['mission'], state='running', phase='fahren',
                            message='Noch 1.20 m bis zum Raumziel.')
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit)
        self.assertIn('Hinweis: Gerade läuft eine Mission.', zeilen)

    def test_wiederfinden_zeigt_den_ersten_grund_des_waechters(self):
        b = gute_beobachtung()
        b['lok_bereit'] = False
        b['lok_status'] = {'state': 'converging', 'global_initialization': 'scan_matching',
                           'reasons': ['Vollscan-Treffer ist nicht eindeutig genug']}
        _, zeilen = self.bewerte(b)
        self.assertTrue(any('Wächter: converging, Initialisierung scan_matching, zuerst: '
                            'Vollscan-Treffer ist nicht eindeutig genug' in z for z in zeilen))

    def test_haltebereich_mit_echter_grenze_des_monitors(self):
        # genau max_points im Haltebereich: der Monitor hält noch nicht, aber die Punkte
        # liegen auch im Drehbereich (0,37 m) – ein Hindernis direkt vor Amadeus.
        b = gute_beobachtung()
        b['scan'] = scan(hindernis_punkte=3)
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertNotIn('Laserpunkte im Haltebereich –', zeilen[-1])
        self.assertIn('3 Laserpunkte im Drehbereich', zeilen[-1])
        self.assertIn('Laserpunkte im Haltebereich: 3 (der Monitor hält ab 4)', zeilen)

    def test_eigene_kontur_bis_drei_punkte_und_mast(self):
        b = gute_beobachtung()
        b['scan'] = scan(eigen_punkte=3, mast_punkte=9)
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Laserpunkte in der eigenen Kontur (footprint mit Polsterung): 3 '
                      '(höchstens 3)', zeilen)

    def test_drehbereich_mit_groesserem_haltebereich(self):
        b = gute_beobachtung()
        b['monitor_parameter']['StopVorne.points'] = [0.60, 0.25, 0.60, -0.25, 0.31, -0.25,
                                                      0.31, 0.25]
        # +10° in 0,55 m liegt 0,57 m von base_link: im größeren Drehbereich (0,65 m)
        b['scan'] = strahlen((10.0, 0.55))
        _, zeilen = self.bewerte(b)
        self.assertIn('Laserpunkte im Drehbereich (bis 0,65 m um base_link, ohne eigene Kontur '
                      'und Mastsektor): 1', zeilen)

    def test_bindung_anstossen_noetig(self):
        b = gute_beobachtung()
        self.assertFalse(rp.bindung_anstossen_noetig(b))               # schon gebunden
        b['raumstatus'] = raumstatus_unbestaetigt()
        self.assertTrue(rp.bindung_anstossen_noetig(b))
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('Karte und Räume nicht gebunden', zeilen[-1])
        # an eine andere Karte gebunden: dieselbe Anfrage hilft
        b['raumstatus'] = raumstatus(fingerprint=FP2, beobachtet=FP2)
        self.assertTrue(rp.bindung_anstossen_noetig(b))
        for aenderung in ({'kartenstatus': None}, {'kartenstatus': kartenstatus(publisher=2)},
                          {'kartenstatus_alter_s': 6.0}, {'raumstatus': None},
                          {'raumstatus_alter_s': 6.0}, {'raumstatus': '{kaputt'},
                          {'raumstatus': '[1, 2]'}):
            with self.subTest(aenderung=aenderung):
                b = gute_beobachtung()
                b['raumstatus'] = raumstatus_unbestaetigt()
                b.update(aenderung)
                self.assertFalse(rp.bindung_anstossen_noetig(b))

    def test_karte_aus_nachricht_mit_fingerabdruck(self):
        from amadeus_map_identity import compact_occupancy_cells, map_snapshot_fingerprint
        k = karte()
        nachricht = kartennachricht(k)
        ergebnis = rp.karte_aus_nachricht(nachricht)
        erwartet = map_snapshot_fingerprint(
            width=100, height=100, resolution=nachricht.info.resolution, frame_id='map',
            origin=(10.0, 20.0, 0.0, 0.0, 0.0, 0.0, 1.0),
            compact_cells=compact_occupancy_cells(cells=bytes(v & 0xff for v in k['daten']),
                                                  cell_count=10000))
        self.assertEqual(ergebnis['fingerprint'], erwartet)
        self.assertEqual((ergebnis['breite'], ergebnis['hoehe'], ergebnis['rahmen']),
                         (100, 100, 'map'))
        self.assertAlmostEqual(rp.freiraum_m(ergebnis, *LAGE), 1.6289, places=3)
        kaputt = kartennachricht(k)
        kaputt.data = array('b', k['daten'][:-1])
        self.assertIsNone(rp.karte_aus_nachricht(kaputt)['fingerprint'])


# ---------------------------------------------------------------------------
#  Vor dem Start: Prozesse, Geräte, Auftrag, Terminal, Netz
# ---------------------------------------------------------------------------

class VorStartGrundlage(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.proc = self.tmp / 'proc'
        self.proc.mkdir()
        self.dev = self.tmp / 'dev'
        self.dev.mkdir()
        self.geraete = []
        for name, kurz in (('Laser', 'amadeus_lidar'), ('Antrieb und Radsensoren', 'ttyUSB_BASE'),
                           ('Kreisel', 'ttyUSB_HWT601')):
            echt = self.dev / f'tty_{kurz}'
            echt.write_text('')
            alias = self.dev / kurz
            alias.symlink_to(echt)
            self.geraete.append((name, str(alias)))
        # eigener Prozess 500 (dieses Werkzeug), Eltern 400 (Startskript), 300 (Shell)
        self.prozess(300, 'bash', ppid=1)
        self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh', '--steht-still',
                     ppid=300)
        self.prozess(500, '/usr/bin/python3', '/w/tools/kartierung/raumfahrt_pruefen.py',
                     '--vor-start', ppid=400)
        self.auftrag = self.tmp / 'AUFTRAG.md'
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: K-6c – Erste '
                                'Raumfahrt im Labor (mit Antrieb)\n\nText\n')

    def tearDown(self):
        self._tmp.cleanup()

    def prozess(self, pid, *argv, ppid=1, offen=(), terminal=0, sigign='0000000000000000',
                gruppe=None, vordergrund=-1):
        """/proc/PID gespielt; stat: Zustand PPid PGrp Sitzung tty_nr tpgid …"""
        ordner = self.proc / str(pid)
        (ordner / 'fd').mkdir(parents=True, exist_ok=True)
        (ordner / 'cmdline').write_bytes(b'\0'.join(a.encode() for a in argv) + b'\0')
        (ordner / 'comm').write_text(os.path.basename(argv[0])[:15] + '\n')
        (ordner / 'status').write_text(f'Name:\tx\nPPid:\t{ppid}\nSigIgn:\t{sigign}\n')
        (ordner / 'stat').write_text(f'{pid} ({os.path.basename(argv[0])}) S {ppid} '
                                     f'{pid if gruppe is None else gruppe} {ppid} {terminal} '
                                     f'{vordergrund} 4194560 0 0 0 0\n')
        for nummer, ziel in enumerate(offen):
            (ordner / 'fd' / str(nummer + 3)).symlink_to(ziel)

    @staticmethod
    def ruhiges_netz(sekunden):
        return {'endpunkte': {'/map': ([], ['rviz']), '/cmd_vel': ([], ['_ros2cli_9']),
                              rp.RAUMBEFEHL: ([], [])},
                'knoten': ['rviz', '_ros2cli_daemon_0_x']}

    def vor_start(self, antrieb=False, graph=None, finder=lambda paket: '/opt/ros/x',
                  start_pid=400):
        return rp.vor_start(antrieb, proc=self.proc, pid=500, geraete=self.geraete,
                            finder=finder, graph=graph or self.ruhiges_netz,
                            auftrag=self.auftrag, start_pid=start_pid, sekunden=0.1)


class ProzesseTest(VorStartGrundlage):
    def test_eigener_prozess_und_vorfahren_zaehlen_nicht(self):
        self.assertEqual(rp.eigene_pids(self.proc, 500), {'500', '400', '300'})
        self.assertEqual(rp.fremde_starts(self.proc, 500), [])

    def test_erkennt_fremde_starts(self):
        self.prozess(600, 'bash', 'tools/kartierung/start_raumfahrt.sh', '--steht-still')
        self.prozess(601, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     '/w/src/robot_bringup/launch/raumfahrt.launch.py', 'karte:=/k.yaml')
        self.prozess(602, '/usr/bin/python3', '-c', 'import launch',
                     '/w/src/robot_bringup/launch/raumfahrt_kern.launch.py', 'antrieb:=false')
        self.prozess(603, '/usr/bin/python3', '/w/tools/kartierung/raumauftrag.py', '--raum',
                     'Küche')
        self.prozess(604, 'python3', 'tools/kartierung/raumauftrag.py', '--beobachten', '60')
        self.prozess(605, '/usr/bin/python3', '/w/tools/kartierung/raumfahrt_pruefen.py',
                     '--zustand')
        self.prozess(606, '/opt/ros/humble/lib/nav2_amcl/amcl', '--ros-args')
        self.prozess(607, '/usr/bin/python3', '/w/tools/kartierung/kartierdienst.py',
                     '--ros-args', '-r', '__node:=kartierdienst')
        self.prozess(608, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     'robot_navigation', 'nav_localized.launch.py')
        self.prozess(609, 'bash', '-c', 'bash start_raumfahrt.sh --steht-still')
        self.prozess(610, '/usr/bin/python3', '/w/tools/kartierung/wiederfinden_messen.py')
        self.prozess(611, '/ws/install/explore/lib/explore/explore')
        self.prozess(612, '/opt/ros/humble/lib/slam_toolbox/async_slam_toolbox_node')
        self.prozess(613, '/usr/bin/python3', '/opt/ros/humble/lib/rosbridge_server/'
                     'rosbridge_websocket')
        self.prozess(614, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     '/w/src/robot_bringup/launch/app_betrieb.launch.py')
        self.prozess(615, '/usr/bin/python3', '/opt/ros/humble/bin/_ros2_daemon',
                     '--rmw-implementation', 'rmw_fastrtps_cpp')
        self.assertEqual(rp.fremde_starts(self.proc, 500), [
            'PID 600: Startskript start_raumfahrt.sh', 'PID 601: ros2 launch',
            'PID 602: Start raumfahrt_kern', 'PID 603: Raumauftrag', 'PID 606: nav2_amcl',
            'PID 607: Kartierdienst', 'PID 608: ros2 launch', 'PID 611: explore',
            'PID 612: slam_toolbox', 'PID 613: rosbridge_server', 'PID 614: Start app_betrieb'])

    def test_unlesbares_proc_ist_nicht_frei(self):
        self.assertEqual(rp.fremde_starts(self.tmp / 'gibtsnicht', 500),
                         [f'{self.tmp / "gibtsnicht"} nicht lesbar'])


class TerminalUndAuftragTest(VorStartGrundlage):
    def test_sighup_nur_mit_terminal_ohne_nohup(self):
        self.prozess(700, 'bash', 'start_raumfahrt.sh', terminal=34816)
        self.assertIn('ignoriert SIGHUP nicht', rp.sighup_gefahr(self.proc, 700))
        self.prozess(701, 'bash', 'start_raumfahrt.sh', terminal=34816,
                     sigign='0000000000000001')
        self.assertIsNone(rp.sighup_gefahr(self.proc, 701))          # nohup
        self.prozess(702, 'bash', 'start_raumfahrt.sh', terminal=0)
        self.assertIsNone(rp.sighup_gefahr(self.proc, 702))          # ohne Terminal
        self.assertIn('nicht prüfbar', rp.sighup_gefahr(self.proc, 703))
        # Klammern im Programmnamen stören das Lesen nicht
        ordner = self.proc / '704'
        ordner.mkdir()
        (ordner / 'stat').write_text('704 (a) b) S 1 704 1 34816 -1 0\n')
        (ordner / 'status').write_text('PPid:\t1\nSigIgn:\t0000000000000000\n')
        self.assertIn('ignoriert SIGHUP nicht', rp.sighup_gefahr(self.proc, 704))
        self.assertIsNone(rp.vordergrund_gefahr(self.proc, 704))

    def test_vordergrund_des_terminals(self):
        # nohup im Vordergrund: SIGHUP egal, aber Strg+C träfe alle Knoten
        self.prozess(720, 'bash', 'start_raumfahrt.sh', terminal=34816, vordergrund=720,
                     sigign='0000000000000001')
        self.assertIn('im Vordergrund eines Terminals', rp.vordergrund_gefahr(self.proc, 720))
        self.assertIn('nohup env --default-signal=INT', rp.vordergrund_gefahr(self.proc, 720))
        self.assertIsNone(rp.sighup_gefahr(self.proc, 720))
        # im Hintergrund (eigene Prozessgruppe, Terminal gehört der Shell)
        self.prozess(721, 'bash', 'start_raumfahrt.sh', terminal=34816, vordergrund=300,
                     sigign='0000000000000001')
        self.assertIsNone(rp.vordergrund_gefahr(self.proc, 721))
        # ohne Terminal (auch wenn tpgid zufällig gleich wäre)
        self.prozess(722, 'bash', 'start_raumfahrt.sh', terminal=0, vordergrund=722)
        self.assertIsNone(rp.vordergrund_gefahr(self.proc, 722))
        # Gruppe ungleich PID, aber Vordergrund (Skript als Kind eines Vordergrund-Jobs)
        self.prozess(723, 'bash', 'start_raumfahrt.sh', terminal=34816, gruppe=710,
                     vordergrund=710, sigign='0000000000000001')
        self.assertIn('Vordergrund', rp.vordergrund_gefahr(self.proc, 723))
        self.assertIn('nicht prüfbar', rp.vordergrund_gefahr(self.proc, 799))
        ordner = self.proc / '724'
        ordner.mkdir()
        (ordner / 'stat').write_text('724 (x) S 1 724\n')           # zu kurz
        self.assertIn('nicht prüfbar', rp.vordergrund_gefahr(self.proc, 724))

    def test_auftrag_erlaubnisliste(self):
        self.assertEqual(rp.auftrag_titel(self.auftrag), '# Aktueller Auftrag der '
                         'Handkartierung: K-6c – Erste Raumfahrt im Labor (mit Antrieb)')
        self.assertEqual(rp.auftrag_gruende(rp.auftrag_titel(self.auftrag)), [])
        frei = (
            '# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor '
            '(mit Antrieb)',
            '# Aktueller Auftrag der Handkartierung:  K-6C  –  Raumfahrt\t(MIT  Antrieb)',
            '# Aktueller Auftrag der Handkartierung: Ｋ-６c – Raumfahrt （ｍｉｔ Antrieb）',
            '# Aktueller Auftrag der Handkartierung: K‑6c – Raumfahrt (mit Antrieb)',
            '# Aktueller Auftrag der Handkartierung: K-6 – Raumfahrt (mit Antrieb)',
            '# Aktueller Auftrag der Handkartierung: K-6d – Raumfahrt, keine Kisten im Weg '
            '(mit Antrieb)',
        )
        for titel in frei:
            with self.subTest(titel=titel):
                self.assertEqual(rp.auftrag_gruende(titel), [])
        nicht = (
            ('# Aktueller Auftrag der Handkartierung: keiner', 'kein aktueller Auftrag'),
            ('# Aktueller Auftrag der Handkartierung: Keiner.', 'kein aktueller Auftrag'),
            ('# Aktueller Auftrag der Handkartierung: kein Auftrag', 'kein aktueller Auftrag'),
            ('', 'kein aktueller Auftrag'),
            (None, 'Auftrag nicht lesbar'),
            ('# Aktueller Auftrag der Handkartierung: K-6b – Raumfahrt prüfen (ohne Antrieb)',
             'ohne Antrieb („ohne antrieb“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb), danach '
             'ohne  Antrieb', 'ohne Antrieb („ohne antrieb“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt motorlos (mit Antrieb)',
             '(„motorlos“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – NUR LESEN (mit Antrieb)',
             '(„nur lesen“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt',
             'nennt nicht ausdrücklich „(mit Antrieb)“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt mit Antrieb',
             'nennt nicht ausdrücklich „(mit Antrieb)“'),
            ('# Aktueller Auftrag der Handkartierung: K-3 – Handfahrt (mit Antrieb)',
             'keiner der Stufe K-6'),
            ('# Aktueller Auftrag der Handkartierung: K-60 – Fahrt (mit Antrieb)',
             'keiner der Stufe K-6'),
            ('# Aktueller Auftrag der Handkartierung: K-6c2 – Fahrt (mit Antrieb)',
             'keiner der Stufe K-6'),
            ('Raumfahrt (mit Antrieb)', 'heißt nicht „# Aktueller Auftrag der Handkartierung: '),
            # Die Gegenprüfung: Teilwörter irgendwo reichen nicht mehr
            ('# Aktueller Auftrag der Handkartierung: K-3b – Nachkartieren (mit Antrieb), danach '
             'Fahrziele für K-6 setzen', 'keiner der Stufe K-6 (der Titel beginnt nicht mit K-6'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb) – noch nicht '
             'freigegeben', 'nicht freigegeben oder vorbei („nicht freigegeben“'),
            ('# Kein aktueller Auftrag: K-6c (mit Antrieb) ist abgeschlossen',
             'heißt nicht „# Aktueller Auftrag der Handkartierung: K-6… (mit Antrieb)“'),
            ('# Kein aktueller Auftrag: K-6c (mit Antrieb) ist abgeschlossen',
             'nicht freigegeben oder vorbei („kein“'),
            # ohne „#“ (so übergab der alte Stand den Titel) oder als Unterüberschrift
            ('Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor '
             '(mit Antrieb)', 'heißt nicht'),
            ('## Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb)',
             'heißt nicht'),
            ('# Aktueller Auftrag der Handkartierung:K-6c – Raumfahrt (mit Antrieb)',
             'heißt nicht'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb), '
             'ausgesetzt', '(„ausgesetzt“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb) BEENDET',
             '(„beendet“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb), '
             'Zurückgezogen', '(„zurückgezogen“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb) '
             'abgeschlossen am 9.12.', '(„abgeschlossen“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c (mit Antrieb) – keiner fährt mit',
             '(„keiner“'),
        )
        for titel, teil in nicht:
            with self.subTest(titel=titel, teil=teil):
                gruende = rp.auftrag_gruende(titel)
                self.assertTrue(gruende)
                self.assertTrue(any(teil in g for g in gruende), gruende)
        self.assertIsNone(rp.auftrag_titel(self.tmp / 'fehlt.md'))
        # Ein BOM vor der ersten Zeile macht nicht eine spätere Überschrift zur ersten
        self.auftrag.write_bytes('﻿# Aktueller Auftrag der Handkartierung: keiner\n\n'
                                 '# Aktueller Auftrag der Handkartierung: K-6c – Beispiel '
                                 '(mit Antrieb)\n'.encode('utf-8'))
        self.assertEqual(rp.auftrag_titel(self.auftrag),
                         '# Aktueller Auftrag der Handkartierung: keiner')
        self.assertIn('kein aktueller Auftrag', rp.auftrag_gruende(rp.auftrag_titel(
            self.auftrag))[0])

    def test_auftrag_der_gegenpruefung_vor_dem_start(self):
        """Die drei Überschriften der Gegenprüfung gaben den Antrieb frei; jetzt nicht frei."""
        for zeile in ('# Aktueller Auftrag der Handkartierung: K-3b – Nachkartieren (mit '
                      'Antrieb), danach Fahrziele für K-6 setzen',
                      '# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb) – '
                      'noch nicht freigegeben',
                      '# Kein aktueller Auftrag: K-6c (mit Antrieb) ist abgeschlossen'):
            with self.subTest(zeile=zeile):
                self.auftrag.write_text(zeile + '\n\nText\n')
                code, zeilen = self.vor_start(antrieb=True)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn('docs/handkartierung/AUFTRAG.md', zeilen[-1])
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: K-6c – Erste '
                                'Raumfahrt im Labor (mit Antrieb)\n')
        self.assertEqual(self.vor_start(antrieb=True)[0], rp.FREI)

    def test_sigint_ignoriert_nie_frei(self):
        """Ein Start, der SIGINT ignoriert, endet nicht mit dem einen SIGINT (auch ohne Antrieb)."""
        self.assertIsNone(rp.sigint_gefahr(self.proc, 400))
        for maske in ('0000000000000002', '0000000000000003', '0000000000004002',
                      'ffffffffffffffff'):
            with self.subTest(maske=maske):
                self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh',
                             '--steht-still', ppid=300, sigign=maske)
                grund = rp.sigint_gefahr(self.proc, 400)
                self.assertIn('der Start ignoriert SIGINT', grund)
                self.assertIn('nohup env --default-signal=INT bash '
                              'tools/kartierung/start_raumfahrt.sh', grund)
                for antrieb in (False, True):
                    code, zeilen = self.vor_start(antrieb=antrieb)
                    self.assertEqual(code, rp.NICHT_FREI, (antrieb, zeilen[-1]))
                    self.assertIn('der Start ignoriert SIGINT', zeilen[-1])
                    self.assertIn(f'Stoppsignal: {grund}', zeilen)
        # nur SIGHUP ignoriert (nohup) oder ein anderes Signal: SIGINT wirkt
        for maske in ('0000000000000001', '0000000000001000', '0000000000000004'):
            with self.subTest(maske=maske):
                self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh',
                             '--steht-still', ppid=300, sigign=maske)
                self.assertIsNone(rp.sigint_gefahr(self.proc, 400))
                code, zeilen = self.vor_start(antrieb=False)
                self.assertEqual(code, rp.FREI, zeilen[-1])
                self.assertIn('Stoppsignal: der Start ignoriert SIGINT nicht (das eine SIGINT '
                              'beendet ihn)', zeilen)
        # nicht lesbar: nicht frei; ohne --start-pid nur ohne Antrieb frei (kein Start)
        self.assertIn('nicht prüfbar', rp.sigint_gefahr(self.proc, 799))
        code, zeilen = self.vor_start(antrieb=False, start_pid=799)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('Signale des Starts (PID 799) nicht prüfbar', zeilen[-1])
        code, zeilen = self.vor_start(antrieb=False, start_pid=None)
        self.assertEqual(code, rp.FREI)
        self.assertIn('Stoppsignal: nicht geprüft (ohne --start-pid)', zeilen)

    def test_auftraege_im_archiv_und_der_aktuelle(self):
        archiv = sorted((REPO / 'docs' / 'handkartierung' / 'archiv').glob('*/AUFTRAG.md'))
        if not archiv:
            self.skipTest('kein Archiv der Aufträge in diesem Stand')
        erwartet = {'k0': 'nur lesen', 'k2a': 'ohne antrieb', 'k2b': 'ohne antrieb',
                    'k2c': 'ohne antrieb', 'k3': 'keiner der Stufe K-6', 'k6a': 'ohne antrieb'}
        for datei in archiv:
            titel = rp.auftrag_titel(datei)
            gruende = rp.auftrag_gruende(titel)
            with self.subTest(auftrag=datei.parent.name):
                self.assertTrue(titel)
                # kein archivierter Auftrag gibt eine Raumfahrt mit Antrieb frei
                self.assertTrue(gruende, titel)
                stufe = datei.parent.name.split('-')[1]
                if stufe in erwartet:
                    self.assertTrue(any(erwartet[stufe] in g for g in gruende), gruende)
        titel = rp.auftrag_titel(rp.AUFTRAG)
        self.assertIsNotNone(titel)
        normal = rp.auftrag_normal(titel)
        gruende = rp.auftrag_gruende(titel)
        if normal.split(':', 1)[-1].strip().startswith('keiner'):
            self.assertEqual(len(gruende), 1)
            self.assertIn('kein aktueller Auftrag', gruende[0])
        else:
            erlaubt = (re.match(r'# aktueller auftrag der handkartierung: k-6[a-z]?\b'
                                r'.*\(mit antrieb\)', normal) is not None
                       and rp.AUFTRAG_SPERRE.search(normal) is None
                       and not any(w in normal for w in rp.AUFTRAG_OHNE_ANTRIEB))
            self.assertEqual(not gruende, erlaubt, titel)


class VorStartTest(VorStartGrundlage):
    def test_frei_ohne_antrieb(self):
        code, zeilen = self.vor_start()
        self.assertEqual(code, rp.FREI, zeilen)
        self.assertEqual(zeilen[-1], 'VOR DEM START: frei')
        text = '\n'.join(zeilen)
        self.assertIn('Vorprüfung Raumfahrt OHNE Antrieb', text)
        self.assertIn('Kreisel: ', text)
        self.assertIn('Prozesse: kein anderer Start von Amadeus', text)
        self.assertIn('andere: rviz', text)
        self.assertNotIn('Auftrag', text)                  # nur mit Antrieb geprüft
        self.assertNotIn('Terminal', text)

    def test_frei_mit_antrieb_nur_mit_auftrag_und_im_hintergrund(self):
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.FREI, zeilen)
        self.assertIn('Terminal: im Hintergrund, kein SIGHUP-Risiko (nohup oder ohne Terminal)',
                      zeilen)
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: keiner\n')
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('kein aktueller Auftrag', zeilen[-1])
        self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)  # ohne Antrieb egal
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: K-6c (mit Antrieb)\n')
        self.assertEqual(self.vor_start(antrieb=True)[0], rp.FREI)
        # dasselbe Startskript, aber im Vordergrund eines Terminals ohne nohup
        self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh', '--steht-still',
                     ppid=300, terminal=34816)
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('ignoriert SIGHUP nicht', zeilen[-1])
        self.assertNotIn('Startskript', zeilen[-1])
        # mit nohup, aber in der Vordergrund-Prozessgruppe des Terminals
        self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh', '--steht-still',
                     ppid=300, terminal=34816, vordergrund=400, sigign='0000000000000001')
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('der Start läuft im Vordergrund eines Terminals', zeilen[-1])
        self.assertNotIn('ignoriert SIGHUP nicht', zeilen[-1])
        self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)  # ohne Antrieb egal
        # im Hintergrund mit nohup: frei
        self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh', '--steht-still',
                     ppid=300, terminal=34816, vordergrund=300, sigign='0000000000000001')
        self.assertEqual(self.vor_start(antrieb=True)[0], rp.FREI)

    def test_mit_antrieb_ohne_start_pid_nicht_frei(self):
        code, zeilen = self.vor_start(antrieb=True, start_pid=None)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('Terminal: nicht geprüft (ohne --start-pid)', zeilen)
        self.assertIn('Terminal des Starts nicht geprüft (--start-pid fehlt)', zeilen[-1])
        self.assertEqual(self.vor_start(antrieb=False, start_pid=None)[0], rp.FREI)

    def test_netz_nicht_frei(self):
        faelle = (
            ({'/map': (['map_server'], [])}, [], '/map sendet schon: map_server'),
            ({'/cmd_vel': ([], ['base_hardware'])}, [], 'auf /cmd_vel ist schon jemand: '
                                                        'base_hardware'),
            ({'/cmd_vel_nav_raw': (['_ros2cli_42'], [])}, [], 'auf /cmd_vel_nav_raw ist schon'),
            ({'/cmd_vel_nav_raw': (['raumauftrag_1'], [])}, [],
             'auf /cmd_vel_nav_raw ist schon jemand: raumauftrag_1'),
            ({rp.RAUMBEFEHL: (['_ros2cli_7'], [])}, [], f'{rp.RAUMBEFEHL} sendet schon'),
            ({rp.RAUMBEFEHL: (['raumauftrag_1'], [])}, [],
             f'{rp.RAUMBEFEHL} sendet schon: raumauftrag_1'),
            ({rp.NOTAUS: (['safety_monitor'], [])}, [], f'{rp.NOTAUS} sendet schon'),
            ({rp.WIEDERGEFUNDEN: (['localization_guard'], [])}, [],
             f'{rp.WIEDERGEFUNDEN} sendet schon'),
            ({}, ['collision_monitor', 'amcl'], 'Knoten laufen schon im Netz: amcl, '
                                                'collision_monitor'),
            ({}, ['slam_toolbox'], 'Knoten laufen schon im Netz: slam_toolbox'),
            ({}, ['rosapi', 'rosapi_params'], 'rosapi läuft im Netz'),
        )
        for endpunkte_, knoten, erwartet in faelle:
            with self.subTest(erwartet=erwartet):
                def graph(sekunden, e=endpunkte_, k=knoten):
                    return {'endpunkte': e, 'knoten': k}
                code, zeilen = self.vor_start(graph=graph)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn(erwartet, zeilen[-1])
        # mitlesende Werkzeuge auf /cmd_vel sind erlaubt, auch ein beobachtender Raumauftrag
        code, _ = self.vor_start(graph=lambda s: {'endpunkte': {'/cmd_vel': (
            [], ['_ros2cli_3', 'kartiersitzung_zustand_ab', 'raumauftrag_ab12cd34'])},
            'knoten': ['raumauftrag_ab12cd34']})
        self.assertEqual(code, rp.FREI)

    def test_netz_nicht_pruefbar_ist_nicht_frei(self):
        def kaputt(sekunden):
            raise RuntimeError('rclpy.init fehlgeschlagen')
        code, zeilen = self.vor_start(graph=kaputt)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('Netz nicht prüfbar (RuntimeError: rclpy.init fehlgeschlagen)', zeilen[-1])

    def test_geraete_pakete_prozesse(self):
        self.geraete.append(('Extra', str(self.dev / 'gibtsnicht')))
        echt = os.path.realpath(self.geraete[1][1])
        self.prozess(900, '/usr/bin/python3', '/home/p/altes_skript.py', offen=[echt])
        self.prozess(901, '/opt/ros/humble/lib/nav2_map_server/map_server')
        code, zeilen = self.vor_start(finder=lambda paket: None if paket == 'nav2_amcl'
                                      else '/opt/ros/x')
        self.assertEqual(code, rp.NICHT_FREI)
        letzte = zeilen[-1]
        self.assertIn('Paket fehlt: nav2_amcl', letzte)
        self.assertIn(f'Extra {self.dev / "gibtsnicht"} fehlt', letzte)
        self.assertIn('Antrieb und Radsensoren', letzte)
        self.assertIn('ist schon geöffnet (PID 900', letzte)
        self.assertIn('PID 901: nav2_map_server', letzte)

    def test_ohne_ament_index_nicht_pruefbar(self):
        with mock.patch.object(rp, '_paketpraefix_finder', return_value=None):
            fehlen, fehler = rp.fehlende_pakete(('a', 'b'))
            self.assertEqual(rp.installierte_vergleiche(), ([], []))
            self.assertEqual(rp.nav2_profil(), rp.NAV2_PROFIL)
        self.assertEqual(fehlen, ['a', 'b'])
        self.assertIn('ament_index_python fehlt', fehler)
        befund = {'pakete_fehlen': fehlen, 'pakete_fehler': fehler, 'geraete': [],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': []}}
        frei, zeilen = rp.bewerte_vor_start(befund, False)
        self.assertFalse(frei)
        self.assertIn('Pakete nicht prüfbar (ament_index_python fehlt', zeilen[-1])
        self.assertIn('Geräte nicht geprüft', zeilen[-1])
        # mit einem Finder: was er nicht kennt, fehlt
        self.assertEqual(rp.fehlende_pakete(('a', 'b'), finder=lambda p: p == 'a' and '/x'),
                         (['b'], None))

    def test_nav2_profil_des_geladenen_pakets(self):
        praefix = self.tmp / 'install' / 'robot_navigation'
        ziel = praefix / 'share' / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
        self.assertEqual(rp.nav2_profil(lambda paket: str(praefix)), rp.NAV2_PROFIL)
        ziel.parent.mkdir(parents=True)
        ziel.write_text('x: 1\n')
        self.assertEqual(rp.nav2_profil(lambda paket: str(praefix)), ziel)

    def nachgebaute_umgebung(self):
        """Präfix = dieser Stand mit share/… und lib/python3.x/site-packages/… nachgebaut."""
        praefix = self.tmp / 'install'
        for _name, paket, muster, eigen in rp.VERGLEICHE:
            ziel = praefix / paket / (muster if not muster.startswith('*/')
                                      else 'lib/python3.10/site-packages/' + muster[2:])
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_bytes((REPO / eigen).read_bytes())
        return praefix

    def test_vergleich_mit_der_geladenen_umgebung(self):
        praefix = self.nachgebaute_umgebung()
        zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix / paket))
        self.assertEqual(gruende, [])
        self.assertEqual(len(zeilen), 1)
        anders = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation/' \
            'cmd_vel_mission_gate.py'
        anders.write_text('# alter Stand\n')
        zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix / paket))
        self.assertTrue(zeilen[0].startswith('Geladene Umgebung gegen diesen Stand: gleich '
                                             'Laserstart'))
        self.assertEqual(zeilen[1], '  ANDERS als in diesem Stand: Fahrtor')
        self.assertEqual(len(zeilen), 2)
        self.assertEqual(len(gruende), 1)

    def test_anderes_fahrtor_oder_missionsdienst_nicht_frei(self):
        """ANDERS sperrt nur bei Fahrtor und Missionsdienst; sonst bleibt es ein Hinweis."""
        self.assertEqual(rp.VERGLEICH_PFLICHT, ('Fahrtor', 'Missionsdienst'))
        self.assertLessEqual(set(rp.VERGLEICH_PFLICHT), {name for name, *_ in rp.VERGLEICHE})
        site = 'lib/python3.10/site-packages/'
        faelle = (
            ('robot_navigation', site + 'robot_navigation/cmd_vel_mission_gate.py', 'Fahrtor'),
            ('mission_manager', site + 'mission_manager/mission_manager_node.py',
             'Missionsdienst'),
        )
        for paket, datei, name in faelle:
            with self.subTest(name=name):
                praefix = self.nachgebaute_umgebung()
                (praefix / paket / datei).write_text('# vor der Korrektur gebaut\n')

                def finder(p, praefix=praefix):
                    return str(praefix / p)
                code, zeilen = self.vor_start(finder=finder)
                self.assertEqual(code, rp.NICHT_FREI, zeilen[-1])
                self.assertIn(f'die geladene Umgebung passt nicht zu diesem Stand: {name} ist '
                              'anders gebaut als im Arbeitsstand, aus dem dieses Werkzeug läuft',
                              zeilen[-1])
                self.assertIn('colcon build --packages-select robot_navigation mission_manager',
                              zeilen[-1])
                self.assertIn(f'  ANDERS als in diesem Stand: {name}', zeilen)
                # auch mit Antrieb
                self.assertEqual(self.vor_start(antrieb=True, finder=finder)[0], rp.NICHT_FREI)
        # andere Abweichungen bleiben ein Hinweis
        praefix = self.nachgebaute_umgebung()
        (praefix / 'robot_navigation' / site / 'robot_navigation'
         / 'localization_guard.py').write_text('# anders\n')
        (praefix / 'base_hardware' / 'share/base_hardware/config/encoder_shadow.yaml').write_text(
            'x: 1\n')
        code, zeilen = self.vor_start(finder=lambda p: str(praefix / p))
        self.assertEqual(code, rp.FREI, zeilen[-1])
        self.assertIn('  ANDERS als in diesem Stand: Radsensoren, Wächter', zeilen)
        # nicht gefunden (z. B. anders installiert): nur ein Hinweis
        code, zeilen = self.vor_start(finder=lambda p: str(self.tmp / 'leer' / p))
        self.assertEqual(code, rp.FREI, zeilen[-1])
        self.assertTrue(any(z.startswith('  nicht gefunden: ') and 'Fahrtor' in z
                            for z in zeilen))

    def test_neueste_fassung(self):
        from robot_map_manager.map_core import MapOrigin, MapRepository, MapSnapshot
        from datetime import datetime, timedelta, timezone
        wurzel = self.tmp / 'maps'
        self.assertIsNone(rp.neueste_fassung(wurzel))
        zeit = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
        gespeichert = []
        for sekunde, name in ((0, 'wohnung'), (5, 'labor'), (10, 'wohnung')):
            schnappschuss = MapSnapshot.from_values(
                width=4, height=3, resolution=0.05, frame_id='map',
                origin=MapOrigin(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0),
                cells=[0, 100, -1, 0] * 3)
            gespeichert.append(MapRepository(wurzel, default_name=name).save(
                schnappschuss, now=zeit + timedelta(seconds=sekunde)))
        self.assertEqual(rp.neueste_fassung(wurzel), f'wohnung/{gespeichert[-1].version}')
        lauf = subprocess.run([sys.executable, str(HIER / 'raumfahrt_pruefen.py'),
                               '--neueste-fassung', '--kartenspeicher', str(wurzel)],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(lauf.returncode, 0, lauf.stderr)
        self.assertEqual(lauf.stdout.strip(), f'wohnung/{gespeichert[-1].version}')
        lauf = subprocess.run([sys.executable, str(HIER / 'raumfahrt_pruefen.py'),
                               '--neueste-fassung', '--kartenspeicher', str(self.tmp / 'leer')],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(lauf.returncode, rp.AUFRUF)
        self.assertIn('keine Fassung', lauf.stderr)


# ---------------------------------------------------------------------------
#  Startskript mit gespielten ros2 und python3
# ---------------------------------------------------------------------------

class StartskriptTest(unittest.TestCase):
    """Das echte start_raumfahrt.sh in einem nachgebauten Stand.

    Kopie im temporären Ordner, daneben eine leere raumfahrt.launch.py; ros2
    und python3 sind Attrappen, die nur aufschreiben, womit sie gerufen werden.
    """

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
            'if [ "$1" = launch ]; then echo "$*" >> "$ATTRAPPE/gestartet"\n'
            '  echo $$ > "$ATTRAPPE/launch_pid"; echo "ros2 launch läuft"; exit 0; fi\n'
            'exit 1\n')
        # Vorprüfung gespielt: letzte Zeile passend zur Rückgabe (wie das echte
        # Werkzeug), VOR_START_ZEILE ersetzt sie; ECHTES_PYTHON ruft stattdessen
        # das echte python3 mit denselben Argumenten (fehlendes Werkzeug, argparse).
        (bin_ / 'python3').write_text(
            '#!/bin/bash\n'
            'echo "$*" >> "$ATTRAPPE/python_aufrufe"\n'
            'case "$*" in\n'
            '  *karte_ansehen_pruefen.py*) echo "Fassung: geprüft"; '
            'echo "KARTE $ATTRAPPE/karte.yaml"; exit "${KARTE_RC:-0}" ;;\n'
            '  *--vor-start*)\n'
            '    if [ -n "${ECHTES_PYTHON:-}" ]; then exec "$ECHTES_PYTHON" "$@"; fi\n'
            '    touch "$ATTRAPPE/vor_start_laeuft"; sleep "${VOR_START_S:-0}"\n'
            '    if [ -n "${VOR_START_ZEILE+x}" ]; then printf "%s\\n" "$VOR_START_ZEILE"\n'
            '    elif [ "${VOR_START_RC:-0}" = 2 ]; then\n'
            '      echo "VOR DEM START: NICHT FREI – gespielt"\n'
            '    else echo "VOR DEM START: frei"; fi\n'
            '    exit "${VOR_START_RC:-0}" ;;\n'
            'esac\nexit 3\n')
        for datei in bin_.iterdir():
            datei.chmod(0o755)
        self.umgebung = dict(os.environ, PATH=f'{bin_}:' + os.environ.get('PATH', ''),
                             ATTRAPPE=str(self.tmp))

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def sigint_wirkt():
        """Im Kind SIGINT wie bei env --default-signal=INT (auch wenn der Testlauf es ignoriert)."""
        signal.signal(signal.SIGINT, signal.SIG_DFL)

    @staticmethod
    def sigint_ignoriert():
        """Im Kind SIGINT ignoriert, wie nach „nohup … &“ aus einem Skript."""
        signal.signal(signal.SIGINT, signal.SIG_IGN)

    def starte(self, *argumente, vorher=None, **umgebung):
        return subprocess.run(['bash', str(self.skript), *argumente], stdin=subprocess.DEVNULL,
                              env=dict(self.umgebung, **umgebung), capture_output=True,
                              text=True, timeout=60, preexec_fn=vorher or self.sigint_wirkt)

    def gestartet(self):
        datei = self.tmp / 'gestartet'
        return datei.read_text().splitlines() if datei.exists() else []

    def python_aufrufe(self):
        datei = self.tmp / 'python_aufrufe'
        return datei.read_text().splitlines() if datei.exists() else []

    def test_pid_zeile_und_vorgabe_ohne_antrieb(self):
        lauf = subprocess.Popen(['bash', str(self.skript), '--steht-still', '--fassung',
                                 'wohnung/v1'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=self.umgebung,
                                preexec_fn=self.sigint_wirkt)
        ausgabe, fehler = lauf.communicate(timeout=60)
        self.assertEqual(lauf.returncode, 0, ausgabe + fehler)
        zeilen = ausgabe.splitlines()
        self.assertIn(f'PID {lauf.pid} (ros2 launch).', zeilen)
        # dieselbe PID ist danach ros2 launch (exec)
        self.assertEqual((self.tmp / 'launch_pid').read_text().strip(), str(lauf.pid))
        pid_zeile = zeilen.index(f'PID {lauf.pid} (ros2 launch).')
        self.assertEqual(zeilen[pid_zeile + 1], 'ros2 launch läuft')
        self.assertEqual(self.gestartet(), [
            f'launch {self.start} karte:={self.tmp / "karte.yaml"} antrieb:=false '
            'stillstand_bestaetigt:=true'])
        aufrufe = self.python_aufrufe()
        self.assertEqual(len(aufrufe), 2)                  # nie eine stille neueste Fassung
        self.assertTrue(aufrufe[0].endswith('karte_ansehen_pruefen.py wohnung/v1'))
        self.assertRegex(aufrufe[1], r'raumfahrt_pruefen\.py --vor-start --start-pid \d+$')
        self.assertNotIn('WARNUNG', ausgabe)
        self.assertIn('OHNE Antrieb', ausgabe)
        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb'",
                      ausgabe)

    def test_mit_antrieb_warnung_und_vorpruefung_mit_antrieb(self):
        lauf = self.starte('--antrieb', '--steht-still', '--fassung', 'wohnung/v1')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertIn('WARNUNG: --antrieb bestromt den Antrieb', lauf.stdout)
        self.assertIn('docs/handkartierung/AUFTRAG.md', lauf.stdout)
        self.assertIn('festgehaltene Freigabe', lauf.stdout)
        self.assertIn('MIT Antrieb', lauf.stdout)
        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb'",
                      lauf.stdout)
        self.assertEqual(self.gestartet(), [
            f'launch {self.start} karte:={self.tmp / "karte.yaml"} antrieb:=true '
            'stillstand_bestaetigt:=true'])
        aufrufe = self.python_aufrufe()
        self.assertEqual(len(aufrufe), 2)                  # keine neueste Fassung gesucht
        self.assertTrue(aufrufe[0].endswith('karte_ansehen_pruefen.py wohnung/v1'))
        self.assertRegex(aufrufe[1], r'--vor-start --start-pid \d+ --antrieb$')

    def test_ohne_fassung_startet_nichts(self):
        for argumente in (('--steht-still',), ('--steht-still', '--antrieb'),
                          ('--steht-still', '--log', str(self.tmp / 'x.log'))):
            with self.subTest(argumente=argumente):
                lauf = self.starte(*argumente)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn('--fassung AUSWAHL fehlt', lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])

    def test_protokolldatei(self):
        log = self.tmp / 'raumfahrt.log'
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--log', str(log))
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(log.read_text(), 'ros2 launch läuft\n')
        self.assertNotIn('ros2 launch läuft', lauf.stdout)
        self.assertEqual(self.starte('--steht-still', '--fassung', 'wohnung/v1', '--log',
                                     str(self.tmp / 'fehlt' / 'x.log')).returncode, 3)
        self.assertEqual(len(self.gestartet()), 1)

    def test_ohne_steht_still_startet_nichts(self):
        for argumente in ((), ('--antrieb',), ('--fassung', 'wohnung/v1')):
            with self.subTest(argumente=argumente):
                lauf = self.starte(*argumente)
                self.assertEqual(lauf.returncode, 3)
                self.assertIn('--steht-still angeben', lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])

    def test_gibt_nie_zusatzparameter_weiter(self):
        self.assertNotIn('zusatz_parameter', (HIER / 'start_raumfahrt.sh').read_text())
        for argumente in (('--steht-still', 'zusatz_parameter:=/tmp/x.yaml'),
                          ('--steht-still', '--zusatz_parameter', '/tmp/x.yaml'),
                          ('--steht-still', 'antrieb:=true'),
                          ('--steht-still', '--fassung'),
                          ('--steht-still', '--fassung', '--antrieb'),
                          ('--steht-still', '--log', '--antrieb'),
                          ('--steht-still', '--fassung', 'a', '--fassung', 'b'),
                          ('--steht-still', '--fassung', 'a', 'antrieb:=true')):
            with self.subTest(argumente=argumente):
                lauf = self.starte(*argumente)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        for antrieb in ((), ('--antrieb',)):
            self.starte('--steht-still', '--fassung', 'wohnung/v1', *antrieb)
        self.assertEqual(len(self.gestartet()), 2)
        for zeile, antrieb in zip(self.gestartet(), ('false', 'true')):
            self.assertNotIn('zusatz', zeile)
            # genau drei Argumente: Karte, Antrieb, Stillstand
            self.assertEqual(zeile.split()[2:], [f'karte:={self.tmp / "karte.yaml"}',
                                                 f'antrieb:={antrieb}',
                                                 'stillstand_bestaetigt:=true'])

    def test_vorpruefung_oder_karte_nicht_frei_startet_nichts(self):
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', VOR_START_RC='2')
        self.assertEqual(lauf.returncode, 2)
        self.assertNotIn('Vorprüfung fehlgeschlagen', lauf.stderr)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', KARTE_RC='1')
        self.assertEqual(lauf.returncode, 1)
        self.assertFalse(any('--vor-start' in a for a in self.python_aufrufe()[-1:]))
        self.start.unlink()
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1')
        self.assertEqual(lauf.returncode, 3)
        self.assertIn('Startdatei fehlt', lauf.stderr)
        self.assertEqual(self.gestartet(), [])

    def test_absturz_der_vorpruefung_endet_mit_3(self):
        for rueckgabe in ('1', '3', '139'):
            with self.subTest(rueckgabe=rueckgabe):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--antrieb',
                                   VOR_START_RC=rueckgabe)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(f'ABBRUCH: Vorprüfung fehlgeschlagen (Rückgabe {rueckgabe}); '
                              'nichts gestartet.', lauf.stderr)
                self.assertNotIn('PID ', lauf.stdout)
        self.assertEqual(self.gestartet(), [])

    def test_rueckgabe_2_ohne_nicht_frei_zeile_ist_ein_abbruch(self):
        """python3 („can't open file“) und argparse enden auch mit 2: das ist nicht „nicht frei“."""
        # (1) Werkzeug fehlt (umbenannt): das echte python3 endet mit 2
        werkzeug = self.skript.parent / 'raumfahrt_pruefen.py'
        self.assertFalse(werkzeug.exists())
        for antrieb in ((), ('--antrieb',)):
            with self.subTest(fall='fehlt', antrieb=antrieb):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *antrieb,
                                   ECHTES_PYTHON=sys.executable)
                self.assertIn("can't open file", lauf.stderr)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn('ABBRUCH: Vorprüfung fehlgeschlagen (Rückgabe 2); nichts '
                              'gestartet.', lauf.stderr)
                self.assertNotIn('PID ', lauf.stdout)
        # (2) ein Werkzeug, dessen argparse die Argumente ablehnt (Rückgabe 2)
        werkzeug.write_text('import argparse\nargparse.ArgumentParser().parse_args()\n')
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                           ECHTES_PYTHON=sys.executable)
        self.assertIn('unrecognized arguments', lauf.stderr)
        self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertIn('ABBRUCH: Vorprüfung fehlgeschlagen (Rückgabe 2)', lauf.stderr)
        # (3) Rückgabe 2 mit einer anderen letzten Zeile (gespielt)
        for zeile in ('', 'usage: raumfahrt_pruefen.py', 'VOR DEM START: frei',
                      'Fehler: VOR DEM START: NICHT FREI'):
            with self.subTest(zeile=zeile):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', VOR_START_RC='2',
                                   VOR_START_ZEILE=zeile)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        # (4) mit der Zeile der Vorprüfung bleibt es „nicht frei“
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', VOR_START_RC='2',
                           VOR_START_ZEILE='VOR DEM START: NICHT FREI – rosapi läuft im Netz')
        self.assertEqual(lauf.returncode, 2, lauf.stdout + lauf.stderr)
        self.assertIn('VOR DEM START: NICHT FREI – rosapi läuft im Netz', lauf.stdout)
        self.assertNotIn('ABBRUCH', lauf.stderr)
        self.assertEqual(self.gestartet(), [])

    def test_rueckgabe_0_nur_mit_frei_zeile(self):
        for zeile in ('', 'alles gut', 'VOR DEM START: NICHT FREI – x', 'VOR DEM START: frei!'):
            with self.subTest(zeile=zeile):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                                   VOR_START_ZEILE=zeile)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn('ABBRUCH: Vorprüfung fehlgeschlagen (Rückgabe 0)', lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                           VOR_START_ZEILE='VOR DEM START: frei')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(len(self.gestartet()), 1)

    def test_ignoriertes_sigint_bricht_ganz_oben_ab(self):
        """„nohup … &“ aus einem Skript erbt SIGINT als ignoriert: dann gar nichts starten."""
        for argumente in (('--steht-still', '--fassung', 'wohnung/v1'),
                          ('--steht-still', '--fassung', 'wohnung/v1', '--antrieb'),
                          ('-h',), ()):
            with self.subTest(argumente=argumente):
                lauf = self.starte(*argumente, vorher=self.sigint_ignoriert)
                self.assertEqual(lauf.returncode, 2, lauf.stdout + lauf.stderr)
                self.assertIn('ABBRUCH: Dieser Start ignoriert SIGINT', lauf.stderr)
                self.assertIn('So starten: nohup env --default-signal=INT bash '
                              'tools/kartierung/start_raumfahrt.sh … < /dev/null &', lauf.stderr)
                self.assertEqual(lauf.stdout, '')
        self.assertEqual(self.python_aufrufe(), [])
        self.assertEqual(self.gestartet(), [])
        # env --default-signal=INT stellt SIGINT zurück: dann startet es
        lauf = subprocess.run(['env', '--default-signal=INT', 'bash', str(self.skript),
                               '--steht-still', '--fassung', 'wohnung/v1'],
                              stdin=subprocess.DEVNULL, env=self.umgebung, capture_output=True,
                              text=True, timeout=60, preexec_fn=self.sigint_ignoriert)
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(len(self.gestartet()), 1)

    def test_sigint_pruefung_steht_ganz_oben(self):
        text = (HIER / 'start_raumfahrt.sh').read_text()
        code = [z for z in text.splitlines() if z and not z.startswith('#')]
        self.assertEqual(code[0], 'set -euo pipefail')
        self.assertTrue(code[1].startswith('SIGIGN="$(sed -n'), code[1])
        self.assertLess(text.index('(( 16#${SIGIGN: -1} & 2 ))'), text.index("trap '"))

    def test_sigint_vor_dem_start_startet_nichts(self):
        lauf = subprocess.Popen(['bash', str(self.skript), '--steht-still', '--fassung',
                                 'wohnung/v1'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True,
                                env=dict(self.umgebung, VOR_START_S='1.5'),
                                preexec_fn=self.sigint_wirkt)
        marke = self.tmp / 'vor_start_laeuft'
        ende = time.monotonic() + 30
        while not marke.exists() and time.monotonic() < ende and lauf.poll() is None:
            time.sleep(0.02)
        self.assertTrue(marke.exists())
        lauf.send_signal(signal.SIGINT)                    # genau ein SIGINT, nur an das Skript
        ausgabe, fehler = lauf.communicate(timeout=60)
        self.assertEqual(lauf.returncode, 130, ausgabe + fehler)
        self.assertIn('ABBRUCH: SIGINT vor dem Start – nichts gestartet.', fehler)
        self.assertNotIn('PID ', ausgabe)
        self.assertEqual(self.gestartet(), [])

    def test_hilfe(self):
        lauf = self.starte('-h')
        self.assertEqual(lauf.returncode, 0)
        for teil in ('--steht-still', '--antrieb', '--fassung', 'AUFTRAG.md', 'SIGINT',
                     '--zustand --ohne-antrieb', 'Pflicht'):
            self.assertIn(teil, lauf.stdout)
        self.assertEqual(self.gestartet(), [])

    def test_skript_syntax(self):
        self.assertEqual(subprocess.run(['bash', '-n', str(HIER / 'start_raumfahrt.sh')]
                                        ).returncode, 0)
        self.assertEqual(subprocess.run([sys.executable, '-m', 'py_compile',
                                         str(HIER / 'raumfahrt_pruefen.py')]).returncode, 0)
        self.assertNotIn('--neueste-fassung', (HIER / 'start_raumfahrt.sh').read_text())


# ---------------------------------------------------------------------------
#  Mit ROS (nur auf Wunsch): gespielter Start, echtes Werkzeug
# ---------------------------------------------------------------------------

GESPIELTER_START = r"""
import json, math, sys, time
import rclpy
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from geometry_msgs.msg import PoseStamped, TransformStamped, Twist
from lifecycle_msgs.srv import GetState
from nav_msgs.msg import OccupancyGrid, Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String
from tf2_ros import StaticTransformBroadcaster

d = json.loads(sys.argv[1])
antrieb = d['antrieb']
fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                  durability=DurabilityPolicy.TRANSIENT_LOCAL)
rclpy.init()
alle = []
def neu(name, **parameter):
    n = Node(name)
    for k, v in parameter.items():
        n.declare_parameter(k, v)
    alle.append(n)
    return n
def lebenszyklus(n, warten=0.0):
    def antwort(_anfrage, r):
        time.sleep(warten)          # langsamer Dienst: die Raten zählen trotzdem nur im Fenster
        r.current_state.id = 3
        r.current_state.label = 'active'
        return r
    n.create_service(GetState, '/' + n.get_name() + '/get_state', antwort)
def periodisch(n, typ, thema, erzeugen, hz, qos=10):
    pub = n.create_publisher(typ, thema, qos)
    n.create_timer(1.0 / hz, lambda: pub.publish(erzeugen()))
    pub.publish(erzeugen())
def nichts(_m):
    pass
def protokoll(text):
    with open(d['protokoll'], 'a', encoding='utf-8') as f:
        f.write(text + '\n')

if antrieb:
    neu('base_hardware').create_subscription(Twist, '/cmd_vel', nichts, 10)
else:
    neu('hwt601_encoder_shadow_reader')
periodisch(neu('hwt601_mapping_ekf'), Odometry, '/odom', Odometry, 30)
tor = neu('cmd_vel_mission_gate', require_localization=True, allow_localization_search=False,
          require_near_field=False, room_motion_without_near_field=True,
          require_hwt601_fusion=True, hwt_development_contract=False,
          allow_explore_mission=False, allow_stage3_motion_diagnostic=False,
          hwt601_active_drive=antrieb)
periodisch(tor, String, '/fusion/hwt601/status_json', lambda: String(data=d['hwt']), 5)
tor.create_publisher(Twist, '/cmd_vel_nav', 10)
tor.create_subscription(Twist, '/cmd_vel_nav_raw', nichts, 10)
tor.create_subscription(Bool, '/safety/estop', nichts, fest)
waechter = neu('localization_guard')
periodisch(waechter, Bool, '/localization/ready', lambda: Bool(data=True), 5)
periodisch(waechter, String, '/localization/status_json', lambda: String(data=json.dumps(
    {'state': 'localized', 'global_initialization': 'completed', 'reasons': []})), 5, fest)
zustand = {'gebunden': not d['unbestaetigt']}
speicher = neu('robot_map_manager')
karten_pub = speicher.create_publisher(String, '/robot_map_manager/status_json', fest)
def kartenstatus(extra=None):
    daten = json.loads(d['kartenstatus'])
    daten.update(extra or {})
    karten_pub.publish(String(data=json.dumps(daten)))
speicher.create_timer(0.5, kartenstatus)
kartenstatus()
def kartenbefehl(m):
    protokoll(m.data)
    befehl = json.loads(m.data)
    if befehl.get('command') == 'list':
        # wie robot_map_manager: Antwort mit request_id; der Raumspeicher bindet danach
        kartenstatus({'event': 'list_result', 'command': 'list',
                      'request_id': befehl.get('request_id'), 'last_operation': 'list',
                      'maps': [{'name': 'wohnung', 'version': 'v1',
                                'fingerprint': d['fp']}]})
        zustand['gebunden'] = True
speicher.create_subscription(String, '/robot_map_manager/command_json', kartenbefehl, 10)
def lage():
    p = PoseStamped()
    p.header.frame_id = 'map'
    p.pose.position.x, p.pose.position.y = d['lage']
    p.pose.orientation.w = 1.0
    return p
periodisch(speicher, PoseStamped, '/robot_map_manager/robot_pose', lage, 5)
periodisch(neu('semantic_map_manager'), String, '/semantic_map/status_json',
           lambda: String(data=d['raumstatus'] if zustand['gebunden']
                          else d['raumstatus_offen']), 2, fest)
k = d['karte']
gitter = OccupancyGrid()
gitter.header.frame_id = 'map'
gitter.info.width, gitter.info.height = k['breite'], k['hoehe']
gitter.info.resolution = k['raster']
gitter.info.origin.position.x, gitter.info.origin.position.y = k['ursprung'][0], k['ursprung'][1]
gitter.info.origin.orientation.w = 1.0
gitter.data = k['daten']
neu('karte_ansehen_map_server').create_publisher(OccupancyGrid, '/map', fest).publish(gitter)
wache = neu('safety_monitor')
periodisch(wache, Bool, '/safety/estop', lambda: Bool(data=d['notaus']), 5, fest)
wache.create_subscription(Bool, '/safety/estop_request', nichts, 10)
mission = neu('mission_manager')
periodisch(mission, String, '/mission_manager/status_json', lambda: String(data=json.dumps(
    {'state': 'idle', 'phase': 'bereit', 'message': 'Bereit',
     'go_to_room_execution': 'nav2_explicit_opt_in',
     'semantic_map': {'available': True, 'map_fingerprint': d['fp']}})), 5, fest)
mission.create_subscription(Bool, '/safety/estop', nichts, fest)
neu('rosbridge_websocket', **d['app_parameter'])
# Ohne die Schalter in d['monitor_schalter'] (älteres Nav2) sind sie nicht deklariert:
# get_parameters antwortet dann leer, wie rclcpp.
monitor = neu('collision_monitor', **{
    'observation_sources': ['laser'], 'laser.topic': '/scan_normiert',
    'StopVorne.points': [0.43, 0.25, 0.43, -0.25, 0.31, -0.25, 0.31, 0.25],
    'StopVorne.max_points': 3, 'polygons': ['StopVorne'], 'StopVorne.action_type': 'stop',
    'cmd_vel_in_topic': 'cmd_vel_smoothed', 'cmd_vel_out_topic': 'cmd_vel',
    'laser.type': 'scan', 'base_frame_id': 'base_link'}, **d['monitor_schalter'])
lebenszyklus(monitor)
monitor.create_publisher(Twist, '/cmd_vel', 10)
monitor.create_subscription(Twist, '/cmd_vel_smoothed', nichts, 10)
lebenszyklus(neu('amcl'), warten=1.0)
for name in ('planner_server', 'bt_navigator'):
    lebenszyklus(neu(name))
regler = neu('controller_server')
lebenszyklus(regler)
regler.create_publisher(Twist, '/cmd_vel_nav_raw', 10)
verhalten = neu('behavior_server')
lebenszyklus(verhalten)
verhalten.create_publisher(Twist, '/cmd_vel_recovery_blocked', 10)
glaetter = neu('velocity_smoother', max_velocity=d['tempo'][0], min_velocity=d['tempo'][1])
lebenszyklus(glaetter)
glaetter.create_publisher(Twist, '/cmd_vel_smoothed', 10)
glaetter.create_subscription(Twist, '/cmd_vel_nav', nichts, 10)
s = d['scan']
def laser():
    m = LaserScan()
    m.header.frame_id = 'laser_frame'
    m.header.stamp = glaetter.get_clock().now().to_msg()
    m.angle_min, m.angle_increment = s['angle_min'], s['angle_increment']
    m.angle_max = s['angle_min'] + s['angle_increment'] * (len(s['ranges']) - 1)
    m.range_min, m.range_max = s['range_min'], s['range_max']
    m.ranges = [float('nan') if r is None else r for r in s['ranges']]
    return m
periodisch(neu('scan_vereinheitlichen'), LaserScan, '/scan_normiert', laser, 10)
tf = TransformStamped()
tf.header.frame_id, tf.child_frame_id = 'base_link', 'laser_frame'
(tf.transform.translation.x, tf.transform.translation.y,
 tf.transform.translation.z) = d['laser_tf'][0]
(tf.transform.rotation.x, tf.transform.rotation.y, tf.transform.rotation.z,
 tf.transform.rotation.w) = d['laser_tf'][1]
statisch = neu('stl27l_static_tf')
StaticTransformBroadcaster(statisch).sendTransform(tf)
ausfuehren = MultiThreadedExecutor(num_threads=8)
for n in alle:
    ausfuehren.add_node(n)
open(d['bereit'], 'w').close()
try:
    ausfuehren.spin()
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    for n in alle:
        n.destroy_node()
    rclpy.try_shutdown()
"""


def _ros_da():
    try:
        import rclpy  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(os.environ.get('RAUMFAHRT_ROS_TEST') == '1' and _ros_da(),
                     'nur mit RAUMFAHRT_ROS_TEST=1 und geladener ROS-Umgebung')
class MitRosTest(unittest.TestCase):
    """Gespielter Start in eigener Domäne (nur lokal), echtes Werkzeug dagegen."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        domaene = os.environ.get('RAUMFAHRT_TEST_DOMAENE', '82')
        self.umgebung = dict(os.environ, ROS_DOMAIN_ID=domaene, ROS_LOCALHOST_ONLY='1',
                             ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST')
        self.start = None
        self.protokoll_datei = self.tmp / 'befehle.txt'

    def tearDown(self):
        if self.start is not None and self.start.poll() is None:
            self.start.send_signal(signal.SIGINT)          # genau ein SIGINT an das eigene Kind
            try:
                self.start.wait(timeout=20)
            except subprocess.TimeoutExpired:
                pass                                       # kein zweites Signal; Test meldet es
        self._tmp.cleanup()

    def befehle(self):
        if not self.protokoll_datei.exists():
            return []
        return [json.loads(z) for z in self.protokoll_datei.read_text().splitlines()]

    def starte_gespielt(self, antrieb=False, notaus=False, hindernis=0, unbestaetigt=False,
                        schalter=None, tempo=([0.12, 0.0, 0.25], [0.0, 0.0, -0.25])):
        bereit = self.tmp / f'bereit_{time.monotonic_ns()}'
        s = scan(hindernis_punkte=hindernis)
        s['ranges'] = [None if math.isnan(r) else r for r in s['ranges']]
        k = karte()
        # Fingerabdruck der gespielten Karte genau so, wie das Werkzeug ihn aus /map rechnet
        fp = rp.karte_aus_nachricht(kartennachricht(k))['fingerprint']
        self.assertIsNotNone(fp)
        daten = {'antrieb': antrieb, 'notaus': notaus, 'bereit': str(bereit), 'lage': LAGE,
                 'kartenstatus': kartenstatus(fingerprint=fp),
                 'raumstatus': raumstatus(fingerprint=fp, beobachtet=fp),
                 'raumstatus_offen': raumstatus_unbestaetigt(beobachtet=fp),
                 'unbestaetigt': unbestaetigt, 'fp': fp, 'karte': dict(k, fingerprint=None),
                 'hwt': json.dumps(hwt_status(antrieb)), 'protokoll': str(self.protokoll_datei),
                 'scan': s, 'laser_tf': LASER_TF,
                 'app_parameter': gute_beobachtung()['app_parameter'],
                 'monitor_schalter': (dict(rp.MONITOR_SCHALTER) if schalter is None
                                      else schalter),
                 'tempo': tempo}
        protokoll = self.tmp / 'gespielt.log'
        with protokoll.open('w') as ausgabe:
            self.start = subprocess.Popen(
                [sys.executable, '-c', GESPIELTER_START, json.dumps(daten)], env=self.umgebung,
                stdin=subprocess.DEVNULL, stdout=ausgabe, stderr=subprocess.STDOUT)
        ende = time.monotonic() + 30
        while not bereit.exists() and time.monotonic() < ende:
            if self.start.poll() is not None:
                self.fail('gespielter Start endete: ' + protokoll.read_text()[-2000:])
            time.sleep(0.05)
        self.assertTrue(bereit.exists(), protokoll.read_text()[-2000:])
        time.sleep(1.0)

    def stoppe_gespielt(self):
        self.start.send_signal(signal.SIGINT)
        self.assertEqual(self.start.wait(timeout=20), 0)
        self.start = None

    def werkzeug(self, *argumente):
        lauf = subprocess.run([sys.executable, str(HIER / 'raumfahrt_pruefen.py'), *argumente],
                              env=self.umgebung, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=120)
        ohne_koordinaten(self, lauf.stdout)
        return lauf

    def test_bereit_ohne_antrieb_und_vor_start_nicht_frei(self):
        self.starte_gespielt()
        lauf = self.werkzeug('--zustand', '--timeout', '2', '--ohne-antrieb')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        self.assertEqual(lauf.returncode, 0)
        self.assertIn('Raumfahrt möglich nach: Labor', zeilen)
        self.assertIn('Laserpunkte im Haltebereich: 0 (der Monitor hält ab 4)', zeilen)
        self.assertIn('Startplatz: Freiraum auf der Karte 1,63 m – genug', zeilen)
        self.assertNotIn('Bindung angestoßen', lauf.stdout)        # schon gebunden
        self.assertEqual(self.befehle(), [])
        # Raten nur im Sammelfenster (amcl antwortet erst nach 1 s; /odom mit 30 je s)
        rate = re.search(r'Odometrie /odom: (\d+),(\d) je Sekunde', lauf.stdout)
        self.assertIsNotNone(rate, lauf.stdout)
        self.assertLess(float(f'{rate.group(1)}.{rate.group(2)}'), 38.0, lauf.stdout)
        self.assertGreater(float(f'{rate.group(1)}.{rate.group(2)}'), 20.0, lauf.stdout)
        lauf = self.werkzeug('--vor-start', '--sekunden', '2')
        self.assertEqual(lauf.returncode, rp.NICHT_FREI)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('/map sendet schon: karte_ansehen_map_server',
                     'auf /cmd_vel ist schon jemand: collision_monitor',
                     f'{rp.NOTAUS} sendet schon: safety_monitor',
                     'Knoten laufen schon im Netz: amcl'):
            self.assertIn(teil, letzte)
        lauf = self.werkzeug('--zustand', '--timeout', '1', '--antrieb')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT)
        self.assertIn('verlangt mit Antrieb, es läuft ohne Antrieb', lauf.stdout)
        self.stoppe_gespielt()

    def test_fehlende_bindung_genau_ein_list(self):
        self.starte_gespielt(unbestaetigt=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5')
        zeilen = lauf.stdout.splitlines()
        self.assertIn('Bindung angestoßen (list an den Kartenspeicher)', zeilen,
                      lauf.stdout + lauf.stderr)
        self.assertIn('Kartenspeicher: Antwort list (ok)', zeilen)
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        befehle = self.befehle()
        self.assertEqual(len(befehle), 1, befehle)
        self.assertEqual(befehle[0]['command'], 'list')
        self.assertEqual(set(befehle[0]), {'command', 'request_id'})
        self.assertTrue(befehle[0]['request_id'].startswith('raumfahrt-pruefen-'))
        # gebunden: kein weiteres list
        lauf = self.werkzeug('--zustand', '--timeout', '1')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (ohne Antrieb)')
        self.assertNotIn('Bindung angestoßen', lauf.stdout)
        self.assertEqual(len(self.befehle()), 1)
        self.stoppe_gespielt()

    def test_schalter_einzeln_und_tempo_live(self):
        """Ohne deklarierte Schalter (älteres Nav2) bereit mit Meldung.

        Abgeschaltet oder zu schnell: nicht bereit.
        """
        self.starte_gespielt(schalter={})
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        self.assertIn('Kollisionsmonitor: StopVorne.enabled, laser.enabled nicht deklariert '
                      '(älteres Nav2 ohne diesen Schalter: lässt sich nicht abschalten, gilt als '
                      'an)', zeilen)
        self.assertIn('Tempo (velocity_smoother): vorwärts höchstens 0,12 m/s, rückwärts nie '
                      '(StopVorne ist für höchstens 0,12 m/s bemessen)', zeilen)
        self.assertIn('Montagepose des Lasers (base_link -> laser_frame): wie gemessen '
                      '(Abweichung 0,0 cm, 0,0 Grad; erlaubt 1 cm, 1 Grad)', zeilen)
        self.stoppe_gespielt()
        self.starte_gespielt(schalter={'StopVorne.enabled': False, 'laser.enabled': True},
                             tempo=([0.2, 0.0, 0.25], [-0.1, 0.0, -0.25]))
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        for teil in ('Kollisionsmonitor: StopVorne.enabled false statt true',
                     'velocity_smoother fährt bis 0,20 m/s vorwärts',
                     'velocity_smoother erlaubt rückwärts bis 0,10 m/s'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()

    def test_notaus_und_hindernis_und_antrieb(self):
        self.starte_gespielt(notaus=True, hindernis=6)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT)
        self.assertIn('NOT-AUS aktiv', letzte)
        self.assertIn('6 Laserpunkte im Haltebereich', letzte)
        self.assertIn('6 Laserpunkte im Drehbereich', letzte)
        self.stoppe_gespielt()
        self.starte_gespielt(antrieb=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.stoppe_gespielt()


if __name__ == '__main__':
    unittest.main()

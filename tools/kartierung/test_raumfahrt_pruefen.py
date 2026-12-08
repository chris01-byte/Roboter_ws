"""Tests für raumfahrt_pruefen.py und start_raumfahrt.sh (Stufe K-6b).

Ohne ROS: reine Rechnungen (Haltebereich mit NaN und Montagepose, Frische,
Status, Freiraum, Entscheidung BEREIT), die Vorprüfung mit gespielten
Prozessen, Geräten und Netz, und das echte Startskript mit gespielten
``ros2`` und ``python3`` (wie test_kartierdienst.py).

Mit ROS nur auf ausdrücklichen Wunsch (``RAUMFAHRT_ROS_TEST=1``, eigene
Domäne ``RAUMFAHRT_TEST_DOMAENE``, Vorgabe 82, nur lokal): ein gespielter
Start der Raumfahrt (alle Knotennamen, Themen, Dienste und Parameter) und
das echte Werkzeug dagegen. Kein Gerät, kein Antrieb, keine Fahrbefehle.
"""
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for pfad in (HIER, REPO / 'src' / 'amadeus_map_identity', REPO / 'src' / 'robot_map_manager',
             REPO / 'src' / 'robot_navigation'):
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


def karte_daten(breite=100, hoehe=100):
    """5 m × 5 m bei 5 cm, Rand belegt, innen frei."""
    daten = []
    for zeile in range(hoehe):
        for spalte in range(breite):
            rand = zeile in (0, hoehe - 1) or spalte in (0, breite - 1)
            daten.append(100 if rand else 0)
    return daten


def karte(ursprung=URSPRUNG):
    return {'breite': 100, 'hoehe': 100, 'raster': 0.05, 'ursprung': ursprung,
            'daten': karte_daten()}


def scan(hindernis_punkte=0):
    """2160 Strahlen rundum; Mast hinten NaN; optional Punkte direkt vor Amadeus."""
    anzahl = 2160
    schritt = 2 * math.pi / anzahl
    ranges = [3.0] * anzahl
    for i in range(anzahl):
        winkel = -math.pi + i * schritt
        if abs(winkel - math.pi / 2) < 0.3:        # Mast (nach der Drehung hinten)
            ranges[i] = math.nan
    # vorne = -90° im Laserrahmen; 0,125 m vom Laser = 0,37 m vor base_link
    mitte = round((-math.pi / 2 + math.pi) / schritt)
    for k in range(hindernis_punkte):
        ranges[mitte - hindernis_punkte // 2 + k] = 0.125
    return {'ranges': ranges, 'angle_min': -math.pi, 'angle_increment': schritt,
            'range_min': 0.05, 'range_max': 25.0, 'rahmen': 'laser_frame'}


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
    }


def gute_beobachtung(antrieb=False):
    knoten = [k for k in rp.RAUMFAHRT_KNOTEN
              if k != (rp.LESER_KNOTEN if antrieb else rp.ANTRIEB_KNOTEN)]
    tor = dict(rp.TOR_SOLL, hwt601_active_drive=antrieb)
    return {
        'sekunden': 4.0,
        'knoten': knoten + ['_ros2cli_daemon_82_abc'],
        'odom_anzahl': 120, 'odom_alter_s': 0.03,
        'hwt': {'hwt_motion_ready': True, 'reason': 'raw_sources_ready', 'active_drive': antrieb},
        'hwt_alter_s': 0.1,
        'lok_bereit': True, 'lok_bereit_alter_s': 0.15,
        'lok_status': {'state': 'localized', 'global_initialization': 'completed', 'reasons': []},
        'pose_anzahl': 20, 'pose_alter_s': 0.2,
        'kartenstatus': kartenstatus(), 'kartenstatus_alter_s': 1.0,
        'raumstatus': raumstatus(), 'raumstatus_alter_s': 1.2,
        'karte': karte(),
        'estop': False, 'estop_alter_s': 0.1,
        'endpunkte': endpunkte(antrieb),
        'lebenszyklus': {k: 'active' for k in rp.LEBENSZYKLUS_KNOTEN},
        'monitor_parameter': {'observation_sources': ['laser'], 'laser.topic': '/scan_normiert',
                              'StopVorne.points': [0.43, 0.25, 0.43, -0.25, 0.31, -0.25,
                                                   0.31, 0.25],
                              'StopVorne.max_points': 3},
        'tor_parameter': tor,
        'app_parameter': {'topics_pub_glob': '[/robot_map_manager/command_json, '
                                             '/semantic_map/command_json, '
                                             '/kartierdienst/command_json, '
                                             '/safety/estop_request, '
                                             '/mission_manager/command_json]',
                          'topics_glob': '', 'services_glob': '[]',
                          'actions_glob': '[/rosbridge_keine_aktion]'},
        'scan': scan(), 'scan_alter_s': 0.05,
        'laser_tf': LASER_TF, 'laser_tf_fehler': None,
        'mission': {'state': 'idle', 'phase': 'bereit', 'message': 'Bereit',
                    'go_to_room_execution': 'nav2_explicit_opt_in'},
        'mission_alter_s': 0.1,
    }


def ohne_koordinaten(test, text):
    """Keine der erfundenen Koordinaten (Fahrziele, Lage) steht in der Ausgabe."""
    for wert in (*ZIEL_LABOR, *ZIEL_FLUR, *LAGE):
        for stellen in (2, 3, 4):
            for form in (f'{wert:.{stellen}f}', f'{wert:.{stellen}f}'.replace('.', ',')):
                test.assertNotIn(form, text)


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
        self.assertEqual(p['cmd_vel_out_topic'], 'cmd_vel')
        self.assertEqual(p['cmd_vel_in_topic'], 'cmd_vel_smoothed')
        for name in rp.MONITOR_PARAMETER:
            teile = name.split('.')
            wert = p
            for teil in teile:
                wert = wert[teil]

    def test_freiraum_wie_in_der_app(self):
        swift = (REPO / 'ios' / 'Robotersteuerung' / 'Robotersteuerung' / 'Models'
                 / 'RobotMapModels.swift').read_text()
        self.assertRegex(swift, r'minimumClearanceMeters = 0\.45\b')
        self.assertRegex(swift, rf'occupiedThreshold = {rp.BELEGT_AB}\b')
        self.assertEqual(rp.FREIRAUM_M, 0.45)

    def test_geraete_wie_einstellungen(self):
        geraete = dict(rp.GERAETE)
        text = (REPO / 'src' / 'base_hardware' / 'config' / 'encoder_shadow.yaml').read_text()
        self.assertIn(f'port: {geraete["Antrieb und Radsensoren"]}\n', text)
        text = (REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml').read_text()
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
                         {'topics_pub_glob', 'services_glob', 'actions_glob'})

    def test_echte_raumfahrt_im_missionsdienst(self):
        text = (REPO / 'src' / 'mission_manager' / 'mission_manager'
                / 'execution_policy.py').read_text()
        self.assertIn(f"GO_TO_ROOM_NAV2_STATUS = '{rp.GO_TO_ROOM_ECHT}'", text)


# ---------------------------------------------------------------------------
#  Haltebereich, Montagepose, NaN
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
        self.assertEqual(rp.glob_liste('[]'), [])
        self.assertIsNone(rp.glob_liste(None))
        self.assertIsNone(rp.glob_liste('/a, /b'))


# ---------------------------------------------------------------------------
#  Freiraum und Räume
# ---------------------------------------------------------------------------

class FreiraumTest(unittest.TestCase):
    def gitter(self, zellen, breite=40, hoehe=40, raster=0.1, ursprung=(0.0, 0.0, 0.0)):
        daten = [0] * (breite * hoehe)
        for (zeile, spalte), wert in zellen.items():
            daten[zeile * breite + spalte] = wert
        return {'breite': breite, 'hoehe': hoehe, 'raster': raster, 'ursprung': ursprung,
                'daten': daten}

    def test_abstand_bis_zum_rand_der_zelle_wie_die_app(self):
        k = self.gitter({(20, 30): 100})
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), 0.95)
        k = self.gitter({(20, 15): -1})               # unbekannt zählt wie belegt
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), 0.45)
        k = self.gitter({(25, 25): 100})              # schräg: bis zur Ecke
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), math.hypot(0.45, 0.45))
        k = self.gitter({(20, 30): 64, (20, 31): 65})  # 64 gilt als frei, ab 65 belegt
        self.assertAlmostEqual(rp.freiraum_m(k, 2.05, 2.05), 1.05)

    def test_kartenrand_und_ausserhalb(self):
        k = self.gitter({})
        self.assertAlmostEqual(rp.freiraum_m(k, 0.3, 2.0), 0.3)
        self.assertIsNone(rp.freiraum_m(k, -0.2, 2.0))
        self.assertIsNone(rp.freiraum_m(k, 2.0, 4.5))
        self.assertIsNone(rp.freiraum_m(k, math.nan, 1.0))
        self.assertIsNone(rp.freiraum_m(None, 1.0, 1.0))
        falsch = dict(k, daten=[0] * 10)
        self.assertIsNone(rp.freiraum_m(falsch, 1.0, 1.0))

    def test_gedrehter_ursprung(self):
        gerade = self.gitter({(20, 30): 100})
        gedreht = self.gitter({(20, 30): 100}, ursprung=(5.0, -1.0, math.pi / 2))
        # lokaler Punkt (2,05 | 2,05) liegt bei gedrehtem Ursprung in der Welt bei
        # (ox - ly, oy + lx)
        self.assertAlmostEqual(rp.freiraum_m(gedreht, 5.0 - 2.05, -1.0 + 2.05),
                               rp.freiraum_m(gerade, 2.05, 2.05))

    def test_schwelle_genau_045_ist_genug(self):
        k = self.gitter({(20, 25): 100})
        frei = rp.freiraum_m(k, 2.05, 2.05)
        self.assertAlmostEqual(frei, 0.45)
        self.assertGreaterEqual(frei + 1e-12, rp.FREIRAUM_M)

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
        for teil in ('Antrieb laut Netz: ohne Antrieb', 'HWT-Prüfung: bereit',
                     'Wiederfinden (/localization/ready): bestätigt',
                     'Karte und Räume: gebunden (Fingerabdruck abababababab',
                     'NOT-AUS (/safety/estop): frei', 'Kollisionsmonitor: Zustand active, '
                     'Quellen laser, Haltebereich wie vorgesehen',
                     'Laserpunkte im Haltebereich: 0 (der Monitor hält ab 4)',
                     'Fahrbefehle /cmd_vel: Sender collision_monitor; Empfänger keiner',
                     'collision_monitor -> niemand', 'Mission: idle / bereit – Bereit',
                     'Fahrtor: Raumfahrt ohne Nahbereichssensoren an'):
            self.assertIn(teil, text)

    def test_bereit_mit_antrieb(self):
        bereit, zeilen = self.bewerte(gute_beobachtung(antrieb=True), erwartet=True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertEqual(zeilen[-1], 'BEREIT (mit Antrieb)')
        self.assertIn('AUFTRAG.md', zeilen[-2])

    def test_verlangter_modus_muss_laufen(self):
        bereit, zeilen = self.bewerte(gute_beobachtung(), erwartet=True)
        self.assertFalse(bereit)
        self.assertIn('verlangt mit Antrieb, es läuft ohne Antrieb', zeilen[-1])
        bereit, zeilen = self.bewerte(gute_beobachtung(antrieb=True), erwartet=False)
        self.assertFalse(bereit)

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

        faelle = [
            (knoten_weg(rp.LESER_KNOTEN), 'weder Antrieb (base_hardware) noch Leser'),
            (lambda b: b['knoten'].append('base_hardware'), 'laufen beide'),
            (lambda b: b['knoten'].append('collision_monitor'), 'doppelt im Netz: '
                                                                'collision_monitor'),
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
            (setze(raumstatus=raumstatus(raeume=raeume_liste()[1:])),
             'kein Raum mit Fahrziel und genug Freiraum'),
            (setze(estop=True), 'NOT-AUS aktiv'),
            (setze(estop_alter_s=1.5), 'NOT-AUS-Zustand fehlt oder ist alt'),
            (setze(estop=None, estop_alter_s=None), 'NOT-AUS-Zustand fehlt oder ist alt'),
            (endpunkt(rp.NOTAUS, sender=['safety_monitor', 'rosbridge_websocket']),
             'den NOT-AUS sollte genau safety_monitor senden'),
            (endpunkt(rp.NOTAUS, empfaenger=['cmd_vel_mission_gate']),
             'mission_manager empfängt den NOT-AUS nicht'),
            (endpunkt(rp.NOTAUS_ANFORDERUNG, empfaenger=[]),
             'safety_monitor empfängt die NOT-AUS-Anforderung der App nicht'),
            (knoten_weg('rosbridge_websocket'), 'Verbindung zur App läuft nicht'),
            (lambda b: b['knoten'].append('rosapi'), 'rosapi läuft im Netz'),
            (setze(app_parameter=None), 'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(topics_pub_glob=''),
             'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(services_glob=''),
             'Begrenzung der App-Verbindung nicht nachweisbar'),
            (lambda b: b['app_parameter'].update(
                topics_pub_glob='[/robot_map_manager/command_json]'),
             'die App darf nicht senden: /safety/estop_request, /mission_manager/command_json'),
            (lambda b: b['app_parameter'].update(topics_glob='[/cmd_vel]'),
             'lässt Fahrbefehle durch: /cmd_vel'),
            (lambda b: b['app_parameter'].update(services_glob='[/collision_monitor/*]'),
             'die App darf Dienste rufen: /collision_monitor/*'),
            (lambda b: b['app_parameter'].update(actions_glob='[/navigate_to_pose]'),
             'die App darf Aktionen senden: /navigate_to_pose'),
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
            (setze(scan=scan(hindernis_punkte=4)), '4 Laserpunkte im Haltebereich'),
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
            (setze(mission={'state': 'idle', 'go_to_room_execution':
                            'simulation_only_no_navigation'}),
             'nur simuliert'),
        ]
        for aendern, erwartet in faelle:
            with self.subTest(erwartet=erwartet):
                b = gute_beobachtung()
                aendern(b)
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: '), zeilen[-1])
                self.assertIn(erwartet, zeilen[-1])

    def test_mitlesende_werkzeuge_sind_erlaubt(self):
        b = gute_beobachtung()
        b['endpunkte']['/cmd_vel'] = (['collision_monitor'], ['_ros2cli_77', 'raumfahrt_pruefen_x'])
        b['endpunkte']['/cmd_vel_recovery_blocked'] = (['behavior_server'], ['_ros2cli_78'])
        self.assertTrue(self.bewerte(b)[0])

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
        b = gute_beobachtung()
        b['scan'] = scan(hindernis_punkte=3)          # genau max_points: hält noch nicht
        self.assertTrue(self.bewerte(b)[0])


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

    def prozess(self, pid, *argv, ppid=1, offen=(), terminal=0, sigign='0000000000000000'):
        ordner = self.proc / str(pid)
        (ordner / 'fd').mkdir(parents=True, exist_ok=True)
        (ordner / 'cmdline').write_bytes(b'\0'.join(a.encode() for a in argv) + b'\0')
        (ordner / 'comm').write_text(os.path.basename(argv[0])[:15] + '\n')
        (ordner / 'status').write_text(f'Name:\tx\nPPid:\t{ppid}\nSigIgn:\t{sigign}\n')
        (ordner / 'stat').write_text(f'{pid} ({os.path.basename(argv[0])}) S {ppid} {pid} '
                                     f'{ppid} {terminal} -1 4194560 0 0 0 0\n')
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

    def test_auftrag(self):
        self.assertEqual(rp.auftrag_gruende(rp.auftrag_titel(self.auftrag)), [])
        for titel, teil in (
                ('Aktueller Auftrag der Handkartierung: keiner', 'kein aktueller Auftrag'),
                ('Aktueller Auftrag der Handkartierung: K-6b – Raumfahrt prüfen (ohne Antrieb)',
                 'ohne Antrieb'),
                ('', 'kein aktueller Auftrag'),
                (None, 'Auftrag nicht lesbar')):
            with self.subTest(titel=titel):
                gruende = rp.auftrag_gruende(titel)
                self.assertEqual(len(gruende), 1)
                self.assertIn(teil, gruende[0])
        self.assertIsNone(rp.auftrag_titel(self.tmp / 'fehlt.md'))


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

    def test_frei_mit_antrieb_nur_mit_auftrag_und_ohne_sighup(self):
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.FREI, zeilen)
        self.assertIn('Terminal: kein SIGHUP-Risiko (nohup oder ohne Terminal)', zeilen)
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: keiner\n')
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('kein aktueller Auftrag', zeilen[-1])
        self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)  # ohne Antrieb egal
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: K-6c (mit Antrieb)\n')
        # dasselbe Startskript, aber im Vordergrund eines Terminals ohne nohup
        self.prozess(400, 'bash', '/w/tools/kartierung/start_raumfahrt.sh', '--steht-still',
                     ppid=300, terminal=34816)
        code, zeilen = self.vor_start(antrieb=True)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('ignoriert SIGHUP nicht', zeilen[-1])
        self.assertNotIn('Startskript', zeilen[-1])

    def test_netz_nicht_frei(self):
        faelle = (
            ({'/map': (['map_server'], [])}, [], '/map sendet schon: map_server'),
            ({'/cmd_vel': ([], ['base_hardware'])}, [], 'auf /cmd_vel ist schon jemand: '
                                                        'base_hardware'),
            ({'/cmd_vel_nav_raw': (['_ros2cli_42'], [])}, [], 'auf /cmd_vel_nav_raw ist schon'),
            ({rp.RAUMBEFEHL: (['_ros2cli_7'], [])}, [], f'{rp.RAUMBEFEHL} sendet schon'),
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
        # mitlesende Werkzeuge auf /cmd_vel sind erlaubt
        code, _ = self.vor_start(graph=lambda s: {'endpunkte': {'/cmd_vel': (
            [], ['_ros2cli_3', 'kartiersitzung_zustand_ab'])}, 'knoten': []})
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
            self.assertEqual(rp.installierte_vergleiche(), [])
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

    def test_vergleich_mit_der_geladenen_umgebung(self):
        # Präfix = dieser Stand mit share/… und lib/python3.x/site-packages/… nachgebaut
        praefix = self.tmp / 'install'
        for _name, paket, muster, eigen in rp.VERGLEICHE:
            ziel = praefix / paket / (muster if not muster.startswith('*/')
                                      else 'lib/python3.10/site-packages/' + muster[2:])
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_bytes((REPO / eigen).read_bytes())
        anders = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation/' \
            'cmd_vel_mission_gate.py'
        anders.write_text('# alter Stand\n')
        zeilen = rp.installierte_vergleiche(lambda paket: str(praefix / paket))
        self.assertTrue(zeilen[0].startswith('Geladene Umgebung gegen diesen Stand: gleich '
                                             'Laserstart'))
        self.assertEqual(zeilen[1], '  ANDERS als in diesem Stand: Fahrtor')
        self.assertEqual(len(zeilen), 2)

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
        self.start = self.tmp / 'stand' / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt.launch.py'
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
        (bin_ / 'python3').write_text(
            '#!/bin/bash\n'
            'echo "$*" >> "$ATTRAPPE/python_aufrufe"\n'
            'case "$*" in\n'
            '  *karte_ansehen_pruefen.py*) echo "Fassung: geprüft"; '
            'echo "KARTE $ATTRAPPE/karte.yaml"; exit "${KARTE_RC:-0}" ;;\n'
            '  *--neueste-fassung*) echo "wohnung/20261207T140133130753Z-2a35c5c2672e"; exit 0 ;;\n'
            '  *--vor-start*) touch "$ATTRAPPE/vor_start_laeuft"; sleep "${VOR_START_S:-0}"; '
            'echo "VOR DEM START: frei"; exit "${VOR_START_RC:-0}" ;;\n'
            'esac\nexit 3\n')
        for datei in bin_.iterdir():
            datei.chmod(0o755)
        self.umgebung = dict(os.environ, PATH=f'{bin_}:' + os.environ.get('PATH', ''),
                             ATTRAPPE=str(self.tmp))

    def tearDown(self):
        self._tmp.cleanup()

    def starte(self, *argumente, **umgebung):
        return subprocess.run(['bash', str(self.skript), *argumente], stdin=subprocess.DEVNULL,
                              env=dict(self.umgebung, **umgebung), capture_output=True,
                              text=True, timeout=60)

    def gestartet(self):
        datei = self.tmp / 'gestartet'
        return datei.read_text().splitlines() if datei.exists() else []

    def python_aufrufe(self):
        datei = self.tmp / 'python_aufrufe'
        return datei.read_text().splitlines() if datei.exists() else []

    def test_pid_zeile_und_vorgabe_ohne_antrieb(self):
        lauf = subprocess.Popen(['bash', str(self.skript), '--steht-still'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=self.umgebung)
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
        self.assertTrue(aufrufe[0].endswith('raumfahrt_pruefen.py --neueste-fassung'))
        self.assertTrue(aufrufe[1].endswith('karte_ansehen_pruefen.py '
                                            'wohnung/20261207T140133130753Z-2a35c5c2672e'))
        self.assertRegex(aufrufe[2], r'raumfahrt_pruefen\.py --vor-start --start-pid \d+$')
        self.assertNotIn('WARNUNG', ausgabe)
        self.assertIn('OHNE Antrieb', ausgabe)

    def test_mit_antrieb_warnung_und_vorpruefung_mit_antrieb(self):
        lauf = self.starte('--antrieb', '--steht-still', '--fassung', 'wohnung/v1')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertIn('WARNUNG: --antrieb bestromt den Antrieb', lauf.stdout)
        self.assertIn('docs/handkartierung/AUFTRAG.md', lauf.stdout)
        self.assertIn('festgehaltene Freigabe', lauf.stdout)
        self.assertIn('MIT Antrieb', lauf.stdout)
        self.assertEqual(self.gestartet(), [
            f'launch {self.start} karte:={self.tmp / "karte.yaml"} antrieb:=true '
            'stillstand_bestaetigt:=true'])
        aufrufe = self.python_aufrufe()
        self.assertEqual(len(aufrufe), 2)                  # keine neueste Fassung gesucht
        self.assertTrue(aufrufe[0].endswith('karte_ansehen_pruefen.py wohnung/v1'))
        self.assertRegex(aufrufe[1], r'--vor-start --start-pid \d+ --antrieb$')

    def test_protokolldatei(self):
        log = self.tmp / 'raumfahrt.log'
        lauf = self.starte('--steht-still', '--log', str(log))
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(log.read_text(), 'ros2 launch läuft\n')
        self.assertNotIn('ros2 launch läuft', lauf.stdout)
        self.assertEqual(self.starte('--steht-still', '--log',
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
                          ('--steht-still', '--fassung', 'a', '--fassung', 'b')):
            with self.subTest(argumente=argumente):
                lauf = self.starte(*argumente)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        for antrieb in ((), ('--antrieb',)):
            self.starte('--steht-still', *antrieb)
        self.assertEqual(len(self.gestartet()), 2)
        for zeile, antrieb in zip(self.gestartet(), ('false', 'true')):
            self.assertNotIn('zusatz', zeile)
            # genau drei Argumente: Karte, Antrieb, Stillstand
            self.assertEqual(zeile.split()[2:], [f'karte:={self.tmp / "karte.yaml"}',
                                                 f'antrieb:={antrieb}',
                                                 'stillstand_bestaetigt:=true'])

    def test_vorpruefung_oder_karte_nicht_frei_startet_nichts(self):
        lauf = self.starte('--steht-still', VOR_START_RC='2')
        self.assertEqual(lauf.returncode, 2)
        lauf = self.starte('--steht-still', KARTE_RC='1')
        self.assertEqual(lauf.returncode, 1)
        self.assertFalse(any('--vor-start' in a for a in self.python_aufrufe()[-1:]))
        self.start.unlink()
        lauf = self.starte('--steht-still')
        self.assertEqual(lauf.returncode, 3)
        self.assertIn('Startdatei fehlt', lauf.stderr)
        self.assertEqual(self.gestartet(), [])

    def test_sigint_vor_dem_start_startet_nichts(self):
        lauf = subprocess.Popen(['bash', str(self.skript), '--steht-still'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True,
                                env=dict(self.umgebung, VOR_START_S='1.5'))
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
        for teil in ('--steht-still', '--antrieb', '--fassung', 'AUFTRAG.md', 'SIGINT'):
            self.assertIn(teil, lauf.stdout)
        self.assertEqual(self.gestartet(), [])

    def test_skript_syntax(self):
        self.assertEqual(subprocess.run(['bash', '-n', str(HIER / 'start_raumfahrt.sh')]
                                        ).returncode, 0)
        self.assertEqual(subprocess.run([sys.executable, '-m', 'py_compile',
                                         str(HIER / 'raumfahrt_pruefen.py')]).returncode, 0)


# ---------------------------------------------------------------------------
#  Mit ROS (nur auf Wunsch): gespielter Start, echtes Werkzeug
# ---------------------------------------------------------------------------

GESPIELTER_START = r"""
import json, math, sys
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
def lebenszyklus(n):
    def antwort(_anfrage, r):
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
periodisch(tor, String, '/fusion/hwt601/status_json', lambda: String(data=json.dumps(
    {'hwt_motion_ready': True, 'reason': 'raw_sources_ready', 'active_drive': antrieb})), 5)
tor.create_publisher(Twist, '/cmd_vel_nav', 10)
tor.create_subscription(Twist, '/cmd_vel_nav_raw', nichts, 10)
tor.create_subscription(Bool, '/safety/estop', nichts, fest)
waechter = neu('localization_guard')
periodisch(waechter, Bool, '/localization/ready', lambda: Bool(data=True), 5)
periodisch(waechter, String, '/localization/status_json', lambda: String(data=json.dumps(
    {'state': 'localized', 'global_initialization': 'completed', 'reasons': []})), 5, fest)
speicher = neu('robot_map_manager')
periodisch(speicher, String, '/robot_map_manager/status_json',
           lambda: String(data=d['kartenstatus']), 2, fest)
def lage():
    p = PoseStamped()
    p.header.frame_id = 'map'
    p.pose.position.x, p.pose.position.y = d['lage']
    p.pose.orientation.w = 1.0
    return p
periodisch(speicher, PoseStamped, '/robot_map_manager/robot_pose', lage, 5)
periodisch(neu('semantic_map_manager'), String, '/semantic_map/status_json',
           lambda: String(data=d['raumstatus']), 2, fest)
k = d['karte']
gitter = OccupancyGrid()
gitter.header.frame_id = 'map'
gitter.info.width, gitter.info.height, gitter.info.resolution = k['breite'], k['hoehe'], k['raster']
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
     'go_to_room_execution': 'nav2_explicit_opt_in'})), 5, fest)
mission.create_subscription(Bool, '/safety/estop', nichts, fest)
neu('rosbridge_websocket', **d['app_parameter'])
monitor = neu('collision_monitor', **{
    'observation_sources': ['laser'], 'laser.topic': '/scan_normiert',
    'StopVorne.points': [0.43, 0.25, 0.43, -0.25, 0.31, -0.25, 0.31, 0.25],
    'StopVorne.max_points': 3})
lebenszyklus(monitor)
monitor.create_publisher(Twist, '/cmd_vel', 10)
monitor.create_subscription(Twist, '/cmd_vel_smoothed', nichts, 10)
for name in ('amcl', 'planner_server', 'bt_navigator'):
    lebenszyklus(neu(name))
regler = neu('controller_server')
lebenszyklus(regler)
regler.create_publisher(Twist, '/cmd_vel_nav_raw', 10)
verhalten = neu('behavior_server')
lebenszyklus(verhalten)
verhalten.create_publisher(Twist, '/cmd_vel_recovery_blocked', 10)
glaetter = neu('velocity_smoother')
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
ausfuehren = MultiThreadedExecutor()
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

    def tearDown(self):
        if self.start is not None and self.start.poll() is None:
            self.start.send_signal(signal.SIGINT)          # genau ein SIGINT an das eigene Kind
            try:
                self.start.wait(timeout=20)
            except subprocess.TimeoutExpired:
                pass                                       # kein zweites Signal; Test meldet es
        self._tmp.cleanup()

    def starte_gespielt(self, antrieb=False, notaus=False, hindernis=0):
        bereit = self.tmp / f'bereit_{time.monotonic_ns()}'
        s = scan(hindernis_punkte=hindernis)
        s['ranges'] = [None if math.isnan(r) else r for r in s['ranges']]
        daten = {'antrieb': antrieb, 'notaus': notaus, 'bereit': str(bereit), 'lage': LAGE,
                 'kartenstatus': kartenstatus(), 'raumstatus': raumstatus(), 'karte': karte(),
                 'scan': s, 'laser_tf': LASER_TF,
                 'app_parameter': gute_beobachtung()['app_parameter']}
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
                              text=True, timeout=90)
        ohne_koordinaten(self, lauf.stdout)
        return lauf

    def test_bereit_ohne_antrieb_und_vor_start_nicht_frei(self):
        self.starte_gespielt()
        lauf = self.werkzeug('--zustand', '--timeout', '2')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        self.assertEqual(lauf.returncode, 0)
        self.assertIn('Raumfahrt möglich nach: Labor', zeilen)
        self.assertIn('Laserpunkte im Haltebereich: 0 (der Monitor hält ab 4)', zeilen)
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

    def test_notaus_und_hindernis_und_antrieb(self):
        self.starte_gespielt(notaus=True, hindernis=6)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT)
        self.assertIn('NOT-AUS aktiv', letzte)
        self.assertIn('6 Laserpunkte im Haltebereich', letzte)
        self.stoppe_gespielt()
        self.starte_gespielt(antrieb=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.stoppe_gespielt()


if __name__ == '__main__':
    unittest.main()

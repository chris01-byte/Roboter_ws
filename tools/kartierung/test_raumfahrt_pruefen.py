"""Tests für raumfahrt_pruefen.py und start_raumfahrt.sh (Stufe K-6b).

Ohne ROS: reine Rechnungen (Haltebereich mit NaN und Montagepose, eigene
Kontur, Drehbereich und Mastsektor, Frische, Status, Freiraum am Fahrziel und
am Startplatz, Entscheidung BEREIT), die Vorprüfung mit gespielten Prozessen,
Geräten, Auftrag, Terminal und Netz, und das echte Startskript mit gespielten
``ros2`` und ``python3`` (wie test_kartierdienst.py).

Mit ROS nur auf ausdrücklichen Wunsch (``RAUMFAHRT_ROS_TEST=1``, eigene
Domäne ``RAUMFAHRT_TEST_DOMAENE``, Vorgabe 82, nur lokal): ein gespielter
Start der Raumfahrt (alle Knotennamen, Themen, Dienste, Parameter und Kunden
der Aktion) und das echte Werkzeug dagegen, auch das einmalige „list“ an den
gespielten Kartenspeicher und gespielte ros2-Kommandos (lesend, sendend,
ros2 param get und set). Der gespielte Start läuft für /proc wie „ros2
launch …/raumfahrt.launch.py“, seine Ausgabe geht in eine Datei; sein Glätter
lehnt ein falsches Vorzeichen ab wie Nav2 Humble (Warnung in der Ausgabe), und
mit Antrieb meldet sein base_hardware dort das Anfahrverhalten wie das echte.
Kein Gerät, kein Antrieb, keine Fahrbefehle. Hier so gelaufen:
``RAUMFAHRT_ROS_TEST=1 RAUMFAHRT_TEST_DOMAENE=216 ROS_LOCALHOST_ONLY=1 unshare
--pid --fork --mount-proc python3 -m pytest tools/kartierung/test_raumfahrt_pruefen.py``.
"""
from array import array
import contextlib
import copy
from datetime import date, timedelta
import io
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
# Wie am Jetson installiert (Pfad nur zur Anschauung; geprüft wird der Dateiname)
BAUM_RAUMFAHRT = ('/home/amadeus/.local/share/amadeus/releases/x/install/mission_manager/'
                  'share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml')
BAUM_ALT = BAUM_RAUMFAHRT.replace('navigate_to_pose_raumfahrt.xml',
                                  'navigate_to_pose_no_recovery.xml')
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
ENGE_LAGE = (10.5123, 22.5432)            # 0,46 m bis zur Randzelle: Fahrziel zu eng
SEHR_ENGE_LAGE = (10.2234, 23.3765)       # 0,17 m bis zur Randzelle: Startplatz zu eng
# Gepolsterte eigene Kontur aus nav2_params_real.yaml (footprint ± 0,02 m)
KONTUR = [(0.33, 0.25), (0.33, -0.25), (-0.13, -0.25), (-0.13, 0.25)]
# velocity_smoother im Produkt (nav2_params_real.yaml; nav2_raumfahrt.yaml ändert nichts)
GLAETTER_PRODUKT = {'max_velocity': [0.12, 0.0, 0.25], 'min_velocity': [0.0, 0.0, -0.25],
                    'max_accel': [0.12, 0.0, 0.3], 'max_decel': [-0.3, 0.0, -0.6],
                    'smoothing_frequency': 20.0, 'velocity_timeout': 0.5,
                    'feedback': 'OPEN_LOOP'}
# Ein ros2-Kommando, das nur liest (wie ros2 topic echo: nur die Standardsender)
NUR_LESEN = {'sendet': [], 'aktionen': [], 'dienste': []}


def anfahr_zeile(beschleunigen=100, bremsen=100):
    """So meldet base_hardware (base_hardware_node.py, _write_ramps) das Anfahrverhalten in
    der Ausgabe von ros2 launch; Vorgabe wie mit start_raumfahrt.sh (hwt601_accel_ms:=100) und
    raumfahrt_basis.launch.py (BREMSEN_MS 100; start_speed_rpm 5)."""
    return ('[base_hardware-5] [INFO] [1796791520.5] [base_hardware]: Anfahrverhalten '
            f'bestaetigt: Beschleunigen {beschleunigen} ms, Bremsen {bremsen} ms, Startdrehzahl '
            '5 rpm.')


ANFAHR_ZEILE = anfahr_zeile()
ANFAHR_FEHLER_ZEILE = ('[base_hardware-5] [ERROR] [1796791520.4] [base_hardware]: '
                       'Anfahrparameter Motor 2, Reg 0x001E nicht bestaetigt')
# start_ausgabe nach ANFAHR_ZEILE: Anfahrverhalten wie für Raumfahrten vorgesehen
ANFAHREN_OK = {'letztes': {'art': 'bestaetigt', 'beschleunigen_ms': 100, 'bremsen_ms': 100},
               'nicht_bestaetigt': 0}
# Ausgabe des laufenden Starts ohne abgelehnte Änderung am Glätter (glaetter_protokoll); mit
# Antrieb hat base_hardware darin das Anfahrverhalten bestätigt (ohne Antrieb wird es nicht
# ausgewertet)
SAUBERE_AUSGABE = {'starts': [{'pid': '4321', 'datei': '/w/k6b/raumfahrt.log', 'uebernommen': [],
                               'abgelehnt': [], 'anfahren': copy.deepcopy(ANFAHREN_OK),
                               'fehler': None}], 'fehler': None}
# Datum der Tests für die Freigabe im Auftrag (fest, damit kein Test am Tageswechsel kippt)
HEUTE = date(2026, 12, 9)


def freigabe(tag=HEUTE):
    """„(mit Antrieb, freigegeben am TT.MM.JJJJ)“ für ein Datum."""
    return f'(mit Antrieb, freigegeben am {tag:%d.%m.%Y})'


# So steht die Warnung des Glätters (Nav2 Humble 1.1.20, dynamicParametersCallback) in
# der Ausgabe von ros2 launch, wenn max_decel ein positiver Wert gesetzt werden sollte
HUMBLE_WARNUNG = ('[velocity_smoother-12] [WARN] [1765200000.123456789] [velocity_smoother]: '
                  'Positive values set of deceleration! These should be negative to slow down!')


def vollscan_zeile(text, stufe='WARN'):
    """Eine Zeile von global_scan_localizer, wie ros2 launch sie in die Ausgabe schreibt."""
    return f'[global_scan_localizer-14] [{stufe}] [1796791490.5] [global_scan_localizer]: {text}'


# K-6b2 (09.12.2026): je fünf Ablehnungen des Vollscan-Abgleichs, dann wartet die globale
# Kostenkarte in planner_server (Nav2 Humble) auf map -> base_link
K6B2_ABLEHNUNGEN = tuple(vollscan_zeile(f'Globaler Vollscan-Treffer abgelehnt: Bestenabstand '
                                        f'{wert} < 1.150')
                         for wert in ('1.128', '1.120', '1.124', '1.121', '1.126'))
COSTMAP_ZEILE = ('[planner_server-16] [INFO] [1796791503.5] [global_costmap.global_costmap]: '
                 'Timed out waiting for transform from base_link to map to become available, '
                 'tf error: Invalid frame ID "map" passed to canTransform argument target_frame - '
                 'frame does not exist')
# Nach dem fünften Versuch gibt global_scan_localizer auf (maximum_attempts_per_reset 5):
# erst dann der Rat, neu zu starten
K6B2_GRUND = ('Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 < 1,15, 5 '
              'Ablehnungen), Abgleich nach 5 von 5 Versuchen aufgegeben – Start mit einem SIGINT '
              'beenden, Amadeus an eine Stelle schieben, an der er sich schon wiedergefunden hat '
              '(etwa die Mitte des Raums), neu starten')
K6B2_ZEILE = ('Wiederfinden laut Ausgabe des Starts: 5 Ablehnungen des Vollscan-Abgleichs seit '
              'dem Start, zuletzt Stelle nicht eindeutig (Bestenabstand 1,13 < 1,15); Abgleich '
              'nach 5 von 5 Versuchen aufgegeben')
K6B2_NAV2 = ('Nav2 wartet auf das Wiederfinden (planner_server schaltet erst mit map → base_link '
             'ein): nicht aktiv planner_server (keine Antwort), behavior_server (inactive), '
             'bt_navigator (inactive), velocity_smoother (inactive)')
K6B2_BELEG = ('; in der Ausgabe des Starts: „Timed out waiting for transform from base_link to '
              'map“')
K6B2_WIEDERFINDEN = {'ablehnungen': 5, 'versuche': 5, 'letztes': 'abgelehnt',
                     'art': 'Stelle nicht eindeutig', 'beleg': 'Bestenabstand 1,13 < 1,15'}
# Paket Wiederfinden, Stufe suchen: Zähler der Zeilen des Wächters ohne jede solche Zeile
WAECHTER_NULL = {'freigabe_entzogen': 0, 'suchauftraege': 0, 'wiedergefunden': 0,
                 'braucht_hilfe': 0, 'kostenkarte_geleert': 0, 'kostenkarte_nicht_geleert': 0}


def waechter_log(text, stufe='WARN'):
    """Eine Zeile von localization_guard, wie ros2 launch sie in die Ausgabe schreibt."""
    return f'[localization_guard-13] [{stufe}] [1796791495.5] [localization_guard]: {text}'


# Die Kostenkarte wartet, tf2 meldet keinen ungültigen Rahmen (ohne „Invalid “ in der Zeile)
COSTMAP_ZEILE_VERBINDUNG = ('[planner_server-16] [INFO] [1796791503.5] '
                            '[global_costmap.global_costmap]: Timed out waiting for transform '
                            'from base_link to map to become available, tf error: Could not find '
                            "a connection between 'map' and 'base_link' because they are not "
                            'part of the same tree.Tf has two or more unconnected trees.')


def aktionskunden(**aenderungen):
    """Kunden der Aktionen wie im laufenden Start: (Abonnenten Feedback, Abonnenten Status)."""
    kunden = {aktion: (list(soll), list(soll)) for aktion, soll in rp.AKTIONS_KUNDEN.items()}
    kunden.update(aenderungen)
    return kunden


def keine_aktionskunden():
    """Kunden der Aktionen vor dem Start: niemand."""
    return {aktion: ([], []) for aktion in rp.AKTIONS_KUNDEN}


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
        # bt_navigator abonniert /goal_pose, AMCL /initialpose (Nav2 Humble)
        rp.ZIELTHEMA: ([], ['bt_navigator']),
        rp.STARTLAGE: (['global_scan_localizer'], ['amcl']),
    }


def gute_beobachtung(antrieb=False):
    knoten = [k for k in rp.RAUMFAHRT_KNOTEN
              if k != (rp.LESER_KNOTEN if antrieb else rp.ANTRIEB_KNOTEN)]
    tor = dict(rp.TOR_SOLL, hwt601_active_drive=antrieb)
    return {
        'sekunden': 4.0,
        'knoten': knoten + ['_ros2cli_daemon_82_abc'],
        'knoten_angaben': {'_ros2cli_daemon_82_abc': dict(NUR_LESEN)},
        'aktionskunden': aktionskunden(),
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
        'glaetter_parameter': copy.deepcopy(GLAETTER_PRODUKT),
        'glaetter_soll': (copy.deepcopy(GLAETTER_PRODUKT), None),
        'glaetter_protokoll': copy.deepcopy(SAUBERE_AUSGABE),
        'tor_parameter': tor,
        'simzeit': {k: False for k in rp.SIMZEIT_KNOTEN},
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
        # Umfahren Schritt a (KONZEPT 10.11): Baum und Laser im Planer
        'navigator_parameter': {'default_nav_to_pose_bt_xml': BAUM_RAUMFAHRT},
        'auftrag_parameter': {'go_to_room_behavior_tree': BAUM_RAUMFAHRT},
        'global_ebenen': {'plugins': ['static_layer', 'lidar_layer', 'inflation_layer']},
        'global_laser': {'lidar_layer.observation_sources': 'lidar',
                         'lidar_layer.lidar.topic': '/scan_normiert'},
        # K-6i: der Regler bremst sich nicht an der gemessenen Drehrate aus
        'regler_parameter': {'FollowPath.max_angular_accel': 20.0},
    }


def k6b2_beobachtung(antrieb=False):
    """Wie am 09.12.2026: Wiederfinden nicht bestätigt, keine Position, Nav2 hängt ab
    planner_server (die übrigen Werte wie in gute_beobachtung)."""
    b = gute_beobachtung(antrieb)
    b.update(lok_bereit=False, lok_bereit_alter_s=0.1,
             lok_status={'state': 'converging', 'global_initialization': 'scan_matching',
                         'reasons': ['Vollscan-Status bestaetigt den Zustand nicht mit ok=true']},
             pose_anzahl=0, pose_alter_s=None, lage=None)
    b['lebenszyklus'].update(planner_server=None, behavior_server='inactive',
                             bt_navigator='inactive', velocity_smoother='inactive')
    return b


def ausgabe_mit(wiederfinden, costmap=False):
    """SAUBERE_AUSGABE mit Angaben zum Wiederfinden und zur Kostenkarte (start_ausgabe)."""
    ausgabe = copy.deepcopy(SAUBERE_AUSGABE)
    ausgabe['starts'][0].update(wiederfinden=dict(wiederfinden), costmap_wartet=costmap)
    return ausgabe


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
    for wert in (*ZIEL_LABOR, *ZIEL_FLUR, *LAGE, *ENGE_LAGE, *SEHR_ENGE_LAGE):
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
        # Das Produkt (Realprofil, darüber nav2_raumfahrt.yaml): alle sechs Werte,
        # rückwärts nie (min_velocity 0)
        self.assertEqual(rp.glaetter_aus_profil(), (GLAETTER_PRODUKT, None))
        self.assertEqual(set(rp.GLAETTER_PARAMETER), set(GLAETTER_PRODUKT))
        for name in rp.GLAETTER_PARAMETER:
            self.assertIn(name, real)
        self.assertTrue(rp.NAV2_UEBERLAGE.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            ueber = Path(tmp) / 'ueber.yaml'
            # spätere Datei gewinnt je Parameter, die übrigen bleiben aus dem Realprofil
            ueber.write_text('velocity_smoother:\n  ros__parameters:\n'
                             '    min_velocity: [-0.05, 0.0, -0.25]\n'
                             '    velocity_timeout: 0.3\n')
            werte, fehler = rp.glaetter_aus_profil((rp.NAV2_PROFIL, ueber))
            self.assertIsNone(fehler)
            self.assertEqual(werte, dict(GLAETTER_PRODUKT, min_velocity=[-0.05, 0.0, -0.25],
                                         velocity_timeout=0.3))
            for text in ('velocity_smoother:\n  ros__parameters:\n    min_velocity: []\n',
                         'velocity_smoother:\n  ros__parameters:\n    min_velocity: [.nan]\n',
                         'velocity_smoother:\n  ros__parameters:\n    min_velocity: [true]\n',
                         'velocity_smoother:\n  ros__parameters:\n    max_decel: [-0.3, 0.0]\n',
                         'velocity_smoother:\n  ros__parameters:\n    max_accel: 0.12\n',
                         'velocity_smoother:\n  ros__parameters:\n    smoothing_frequency: .inf\n',
                         'velocity_smoother:\n  ros__parameters:\n    velocity_timeout: "0.5"\n',
                         'velocity_smoother:\n  ros__parameters:\n    feedback: ""\n',
                         'kaputt: ['):
                ueber.write_text(text)
                werte, fehler = rp.glaetter_aus_profil((rp.NAV2_PROFIL, ueber))
                self.assertIsNone(werte, text)
                self.assertIn('ueber.yaml', fehler)
            # ein Wert fehlt ganz (etwa velocity_timeout): nicht lesbar
            ueber.write_text('velocity_smoother:\n  ros__parameters:\n'
                             + ''.join(f'    {n}: {json.dumps(w)}\n'
                                       for n, w in GLAETTER_PRODUKT.items()
                                       if n != 'velocity_timeout'))
            werte, fehler = rp.glaetter_aus_profil((ueber,))
            self.assertIsNone(werte)
            self.assertIn('velocity_timeout des velocity_smoother fehlt', fehler)
            ueber.write_text('x: 1\n')
            self.assertEqual(rp.glaetter_aus_profil((ueber,))[0], None)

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

    def test_ziele_und_kunden_aus_den_quellen(self):
        """Wer im Start /initialpose sendet und /navigate_to_pose nutzt, steht im Quelltext.

        /initialpose: nur global_scan_localizer (Vorgabe /initialpose, im Kern
        ohne andere Einstellung); sonst nennt kein Knoten der Raumfahrt das
        Thema, und die App darf es nicht senden. /navigate_to_pose: der
        mission_manager (Aktion aus dem Kern) und bt_navigator selbst (Nav2
        Humble, NavigateToPoseNavigator::configure: self_client_ für /goal_pose).
        """
        lokalisierer = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                        / 'global_scan_localizer.py').read_text(encoding='utf-8')
        self.assertIn("self.declare_parameter('initialpose_topic', '/initialpose')", lokalisierer)
        self.assertIn('PoseWithCovarianceStamped, initialpose_topic, 10)', lokalisierer)
        pakete = ('robot_navigation', 'mission_manager', 'robot_map_manager',
                  'semantic_map_manager', 'safety_monitor', 'base_hardware',
                  'robot_state_estimation', 'amadeus_lidar_bringup')
        nennen = sorted(datei.name for paket in pakete
                        for datei in (REPO / 'src' / paket / paket).glob('*.py')
                        if 'initialpose' in datei.read_text(encoding='utf-8'))
        self.assertEqual(nennen, ['global_scan_localizer.py', 'localization_contract.py'])
        vertrag = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                   / 'localization_contract.py').read_text(encoding='utf-8')
        self.assertNotIn('create_publisher', vertrag)
        starts = ('raumfahrt.launch.py', 'raumfahrt_basis.launch.py', 'raumfahrt_kern.launch.py',
                  'karte_ansehen.launch.py', 'app_dienste.launch.py')
        for name in starts:
            text = (REPO / 'src' / 'robot_bringup' / 'launch' / name).read_text(encoding='utf-8')
            for thema in ('initialpose', 'goal_pose'):
                self.assertNotIn(thema, text, (name, thema))
        kern = (REPO / 'src' / 'robot_bringup' / 'launch'
                / 'raumfahrt_kern.launch.py').read_text(encoding='utf-8')
        self.assertIn("executable='global_scan_localizer',\n                 "
                      "name='global_scan_localizer', output='screen',\n"
                      "                 parameters=parameter()),", kern)
        self.assertIn("'navigate_to_pose_action': '/navigate_to_pose',", kern)
        mission = (REPO / 'src' / 'mission_manager' / 'mission_manager'
                   / 'mission_manager_node.py').read_text(encoding='utf-8')
        self.assertIn('ActionClient(\n            self, NavigateToPose, '
                      'self.navigate_to_pose_action)', mission)
        self.assertEqual(mission.count('NavigateToPose,'), 1)
        senden = rp.app_sendeliste()[0]
        self.assertNotIn(rp.STARTLAGE, senden)
        self.assertNotIn(rp.ZIELTHEMA, senden)
        self.assertEqual(rp.STARTLAGE_SENDER, ('global_scan_localizer',))
        self.assertEqual(rp.AKTIONS_KUNDEN, {'/navigate_to_pose': ('bt_navigator',
                                                                   'mission_manager'),
                                             '/navigate_through_poses': ()})
        for name in rp.STARTLAGE_SENDER + rp.AKTIONS_KUNDEN['/navigate_to_pose']:
            self.assertIn(name, rp.RAUMFAHRT_KNOTEN)
        # Vor dem Start sendet niemand ein Ziel oder eine Lage
        for thema in (rp.ZIELTHEMA, rp.STARTLAGE):
            self.assertIn(thema, rp.SENDEVERBOT_VOR_START)

    def test_freiraum_wie_in_der_app(self):
        swift = (REPO / 'ios' / 'Robotersteuerung' / 'Robotersteuerung' / 'Models'
                 / 'RobotMapModels.swift').read_text()
        self.assertRegex(swift, r'minimumClearanceMeters = 0\.50\b')
        self.assertRegex(swift, rf'occupiedThreshold = {rp.BELEGT_AB}\b')
        # Entscheidung des Projektinhabers vom 10.12.2026: 0,50 m (vorher 0,60 m).
        # Der Kopf von kollisionsmonitor_raumfahrt.yaml nennt noch 0,60 m (Stand
        # des Builds k6b, src/ bleibt bis zum nächsten Build unverändert); er
        # begründet den Ring von 0,50 m, den das Drehen überstreicht.
        self.assertEqual(rp.FREIRAUM_M, 0.50)
        kopf = (REPO / 'src' / 'robot_bringup' / 'config'
                / 'kollisionsmonitor_raumfahrt.yaml').read_text(encoding='utf-8')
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

    @staticmethod
    def texte_im_quelltext(datei):
        """Alle Zeichenketten einer Python-Datei; in f-Strings jede Einsetzung als „{}“."""
        import ast
        texte = []
        for knoten in ast.walk(ast.parse(datei.read_text(encoding='utf-8'))):
            if isinstance(knoten, ast.Constant) and isinstance(knoten.value, str):
                texte.append(knoten.value)
            elif isinstance(knoten, ast.JoinedStr):
                texte.append(''.join(t.value if isinstance(t, ast.Constant) else '{}'
                                     for t in knoten.values))
        return texte

    def test_texte_des_vollscan_abgleichs_aus_dem_quelltext(self):
        """K-6c: Die gesuchten Meldungen stehen so in robot_navigation (alle Arten)."""
        ordner = REPO / 'src' / 'robot_navigation' / 'robot_navigation'
        lokalisierer = self.texte_im_quelltext(ordner / 'global_scan_localizer.py')
        abgleich = self.texte_im_quelltext(ordner / 'global_scan_matcher.py')
        for text in (rp.VOLLSCAN_ABGELEHNT, rp.VOLLSCAN_WIDERSPRUCH, rp.VOLLSCAN_FEHLGESCHLAGEN,
                     rp.VOLLSCAN_ANGENOMMEN, rp.VOLLSCAN_ERSTER):
            with self.subTest(text=text):
                self.assertTrue(any(text in s for s in lokalisierer), text)
        # Gründe der Ablehnung: Gesamtscore, Wandtrefferquote, Bestenabstand (result_is_accepted)
        self.assertEqual(rp.VOLLSCAN_GRUENDE, ('Gesamtscore', 'Wandtrefferquote', 'Bestenabstand'))
        for name in rp.VOLLSCAN_GRUENDE:
            with self.subTest(grund=name):
                self.assertIn(f'{name} {{}} < {{}}', abgleich)
        # zu wenige Scanpunkte (der Fehler, den der Abgleich selbst meldet)
        vorlage = next(s for s in lokalisierer if 'gueltige Scanpunkte' in s)
        self.assertIsNotNone(rp.VOLLSCAN_ZU_WENIG.search(vorlage.replace('{}', '12')), vorlage)
        # die Zeile genau so gebaut wie global_scan_localizer, mit den Gründen aus dem
        # echten result_is_accepted und seinen Vorgaben (0,85; 0,85; 1,15)
        from robot_navigation.global_scan_matcher import (
            result_is_accepted, ScanCandidate, SearchResult)
        quelle = (ordner / 'global_scan_localizer.py').read_text(encoding='utf-8')
        for name, wert in (('minimum_score', 0.85), ('minimum_endpoint_ratio', 0.85),
                           ('minimum_score_ratio', 1.15)):
            self.assertIn(f"self.declare_parameter('{name}', {wert})", quelle)
        self.assertIn("'Globaler Vollscan-Treffer abgelehnt: ' + self._reason", quelle)
        self.assertIn("self._reason = '; '.join([*reasons, *further_reasons])", quelle)
        # Stufe selbst: Gründe der gemeinsamen Suche dahinter, „N Ansichten: …“
        self.assertIn('{} Ansichten: {}', lokalisierer)
        self.assertEqual(rp.VOLLSCAN_ANSICHTEN.match('3 Ansichten: Widerspruch').group(1), '3')
        # K-6c (F1): Versuche je Auftrag (Vorgabe aus declare_parameter, die Startdatei ändert
        # sie nicht), danach gibt er auf; jeder Versuch endet mit genau einer Zeile, weil
        # schon der zweite passende Treffer angenommen wird
        import ast
        vorgaben = {}
        for knoten in ast.walk(ast.parse(quelle)):
            if (isinstance(knoten, ast.Call) and getattr(knoten.func, 'attr', None)
                    == 'declare_parameter' and len(knoten.args) == 2):
                vorgaben[ast.literal_eval(knoten.args[0])] = ast.literal_eval(knoten.args[1])
        self.assertEqual(vorgaben['maximum_attempts_per_reset'], rp.VOLLSCAN_VERSUCHE)
        self.assertEqual(vorgaben['required_consistent_matches'], 2)
        self.assertEqual(vorgaben['retry_interval_s'], 2.0)
        self.assertIn('if self._attempts >= self._maximum_attempts:', quelle)
        self.assertIn('Kein eindeutiger Treffer nach {} Versuchen', lokalisierer)
        kern = (REPO / 'src' / 'robot_bringup' / 'launch'
                / 'raumfahrt_kern.launch.py').read_text(encoding='utf-8')
        for name in ('required_consistent_matches', 'retry_interval_s'):
            self.assertNotIn(name, kern)
        # die Versuche nur für die Stufe selbst (KONZEPT 10.42; eine Stelle in der Tabelle)
        self.assertEqual(kern.count("'maximum_attempts_per_reset'"), 1)
        self.assertIn("('selbst', 'global_scan_localizer', 'maximum_attempts_per_reset', "
                      f"{rp.VOLLSCAN_VERSUCHE_SELBST})", ' '.join(kern.split()))
        # ein neuer Auftrag (localization_guard) setzt die Versuche zurück
        self.assertTrue(any(rp.VOLLSCAN_NEU in s for s in self.texte_im_quelltext(
            ordner / 'localization_guard.py')))
        self.assertIn('self._attempts = 0', quelle)
        self.assertIn('except (RuntimeError, ValueError, TransformException) as error:', quelle)
        # Fehler des Abgleichs: jeder Kartenfehler nennt „Karte“, kein anderer
        for datei in ('global_scan_localizer.py', 'global_scan_matcher.py'):
            for knoten in ast.walk(ast.parse((ordner / datei).read_text(encoding='utf-8'))):
                if not (isinstance(knoten, ast.Raise) and isinstance(knoten.exc, ast.Call)
                        and knoten.exc.args and isinstance(knoten.exc.args[0], ast.Constant)):
                    continue
                text = knoten.exc.args[0].value
                with self.subTest(fehler=text):
                    beleg = rp.vollscan_ereignis(vollscan_zeile(
                        rp.VOLLSCAN_FEHLGESCHLAGEN + text, 'ERROR'))[2]
                    karte = text.startswith('Karte') or ' Karte ' in text
                    self.assertEqual(beleg == rp.BELEG_KARTE, karte, text)
                    self.assertNotEqual(beleg, rp.BELEG_TF, text)
        # Texte von tf2 (so meldet TransformException): gegen die Bibliothek, wenn installiert
        bibliotheken = sorted(Path('/opt/ros').glob('*/lib/libtf2.so'))
        for datei in bibliotheken:
            inhalt = datei.read_bytes()
            for teil in rp.VOLLSCAN_TF:
                with self.subTest(bibliothek=str(datei), teil=teil):
                    self.assertIn(teil.encode(), inhalt)

        def zeile(*kandidaten):
            ergebnis = SearchResult(candidates=tuple(
                ScanCandidate(x_m=LAGE[0], y_m=LAGE[1], yaw_rad=0.5, score=s,
                              endpoint_within_0_15_m_ratio=q) for s, q in kandidaten),
                valid_scan_points=300)
            ok, gruende = result_is_accepted(ergebnis, minimum_score=0.85,
                                             minimum_endpoint_ratio=0.85,
                                             minimum_score_ratio=1.15)
            self.assertFalse(ok)
            return vollscan_zeile(rp.VOLLSCAN_ABGELEHNT + '; '.join(gruende))
        self.assertEqual(rp.vollscan_ereignis(zeile((0.9024, 0.95), (0.8, 0.9))),
                         ('abgelehnt', 'Stelle nicht eindeutig', 'Bestenabstand 1,13 < 1,15'))
        self.assertEqual(rp.vollscan_ereignis(zeile((0.41, 0.5), (0.4, 0.5))),
                         ('abgelehnt', 'Laserbild passt nicht genug zur Karte',
                          'Gesamtscore 0,41 < 0,85, Wandtrefferquote 0,50 < 0,85, '
                          'Bestenabstand 1,02 < 1,15'))

    def test_kostenkarte_wartet_wie_nav2(self):
        """K-6c: Meldung der Kostenkarte (Nav2) und Reihenfolge des Einschaltens (Startdatei)."""
        import ast
        import yaml
        profil = yaml.safe_load(rp.NAV2_PROFIL.read_text(encoding='utf-8'))
        global_karte = profil['global_costmap']['global_costmap']['ros__parameters']
        self.assertEqual(rp.COSTMAP_WARTET, 'Timed out waiting for transform from %s to %s'
                         % (global_karte['robot_base_frame'], global_karte['global_frame']))
        kern = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
        baum = ast.parse(kern.read_text(encoding='utf-8'))
        reihenfolge = next(ast.literal_eval(k.value) for k in baum.body
                           if isinstance(k, ast.Assign)
                           and getattr(k.targets[0], 'id', None) == 'NAV2_KNOTEN')
        # planner_server und alles, was der lifecycle_manager danach einschaltet
        self.assertEqual(rp.NAV2_NACH_KARTE,
                         tuple(reihenfolge[reihenfolge.index('planner_server'):]))
        self.assertEqual(set(reihenfolge) | {'amcl'}, set(rp.NAV2_KNOTEN))
        # Stufe selbst: dieselben Knoten; was ohne Standort wartet, ist auch dort bekannt
        selbst = next(ast.literal_eval(k.value) for k in baum.body
                      if isinstance(k, ast.Assign)
                      and getattr(k.targets[0], 'id', None) == 'NAV2_KNOTEN_SELBST')
        self.assertEqual(sorted(selbst), sorted(reihenfolge))
        self.assertLessEqual(set(selbst[selbst.index('planner_server'):]),
                             set(rp.NAV2_NACH_KARTE))
        bibliotheken = sorted(Path('/opt/ros').glob('*/lib/libnav2_costmap_2d_core.so'))
        if not bibliotheken:
            self.skipTest('Nav2 hier nicht installiert (Text nur gegen das Profil geprüft)')
        for datei in bibliotheken:
            with self.subTest(bibliothek=str(datei)):
                self.assertIn(b'Timed out waiting for transform from %s to %s to become '
                              b'available', datei.read_bytes())

    def test_anfahrverhalten_aus_dem_quelltext_des_antriebs(self):
        """K-6c: Die Meldungen zum Anfahrverhalten stehen so in base_hardware (_write_ramps);
        die Bremszeit des Produkts ist 400 ms, die Basis der Raumfahrt setzt
        BREMSEN_HOECHSTENS_MS (100 ms, K-6j) und nimmt die Anfahrzeit 100 ms an."""
        import ast
        import yaml
        knoten = REPO / 'src' / 'base_hardware' / 'base_hardware' / 'base_hardware_node.py'
        baum = ast.parse(knoten.read_text(encoding='utf-8'))
        rampen = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef) and k.name == '_write_ramps')
        # jede Meldung aus _write_ramps so ausgefüllt, wie base_hardware sie ausgibt
        werte = {'self': SimpleNamespace(accel_ms=100, decel_ms=100, start_speed_rpm=5),
                 'motor_id': 2, 'register': 0x001E}
        texte = [eval(compile(ast.Expression(body=m), str(knoten), 'eval'), {}, dict(werte))
                 for m in ast.walk(rampen) if isinstance(m, ast.JoinedStr)]
        ereignisse = [rp.anfahr_ereignis(t) for t in texte]
        self.assertIn({'art': 'bestaetigt', 'beschleunigen_ms': 100, 'bremsen_ms': 100},
                      ereignisse, texte)
        self.assertIn({'art': 'nicht_bestaetigt', 'motor': '2', 'register': '0x001E'},
                      ereignisse, texte)
        # die Zeilen der Tests sehen aus wie die echten
        self.assertIn(rp.anfahr_ereignis(ANFAHR_ZEILE), ereignisse)
        self.assertIn(rp.anfahr_ereignis(ANFAHR_FEHLER_ZEILE), ereignisse)
        parameter = yaml.safe_load((REPO / 'src' / 'base_hardware' / 'config'
                                    / 'base_hardware_params.yaml').read_text(encoding='utf-8'))
        parameter = parameter['base_hardware']['ros__parameters']
        # Produkt 400 ms; die Raumfahrt setzt in ihrer Basis 100 ms (K-6j)
        self.assertEqual(parameter['decel_ms'], 400)
        self.assertEqual(rp.BREMSEN_HOECHSTENS_MS, 100)
        self.assertEqual(parameter['start_speed_rpm'], 5)
        self.assertEqual((parameter['accel_register'], parameter['decel_register']),
                         (0x001E, 0x001F))
        basis = (REPO / 'src' / 'robot_bringup' / 'launch'
                 / 'raumfahrt_basis.launch.py').read_text(encoding='utf-8')
        self.assertIn(f'BREMSEN_MS = {rp.BREMSEN_HOECHSTENS_MS}\n', basis)
        self.assertEqual(basis.count("'decel_ms': BREMSEN_MS,"), 1)
        self.assertIn("'accel_ms': ParameterValue(LaunchConfiguration('hwt601_accel_ms'),", basis)
        self.assertIn(f'RAMPE_MS = ({rp.ANFAHREN_MS}, 2000)', basis)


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

    def test_drehbereich_aus_turn_area_und_fail_closed(self):
        # Paket Wiederfinden, Commit 25: laser_naehe rechnet mit
        # robot_navigation.turn_area (eine Quelle mit dem Fahrtor).
        from robot_navigation import turn_area
        s = scan(eigen_punkte=5, seite_punkte=2, mast_punkte=7)
        self.assertEqual(rp.laser_naehe(s, LASER_TF, KONTUR), turn_area.near_points(
            s['ranges'], s['angle_min'], s['angle_increment'], s['range_min'],
            s['range_max'], LASER_TF, polygon=KONTUR))
        self.assertEqual(rp.DREHRING_M, turn_area.RING_M)
        self.assertEqual(rp.MAST_SEKTOR_GRAD, turn_area.MAST_SECTOR_DEG)
        # unlesbare Lage des Lasers: nicht prüfbar, kein stilles (0, 0)
        for falsch in (((math.nan, 0.0, 0.66), LASER_TF[1]),
                       ((0.245, 0.0, 0.66), (0.0, 0.0, 0.0, 2.0))):
            with self.assertRaises(ValueError):
                rp.laser_naehe(s, falsch, KONTUR)
            zeilen, gruende = [], []
            rp._laser({'scan': s, 'scan_alter_s': 0.05, 'laser_tf': falsch,
                       'fussabdruck': (KONTUR, None)},
                      list(rp.HALTEBEREICH), rp.HALT_AB_MEHR_ALS, zeilen, gruende)
            self.assertIn('eigene Kontur und Drehbereich nicht prüfbar: Lage des Lasers '
                          'unlesbar', gruende)
            self.assertIn('Eigene Kontur und Drehbereich: nicht prüfbar', zeilen[-1])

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

    def test_schwelle_050_ist_genug_049_nicht(self):
        k = gitter({(20, 26): 100})              # Zelle x 2,6..2,7, y 2,0..2,1
        genau = rp.freiraum_m(k, 2.1, 2.05)
        self.assertAlmostEqual(genau, 0.50)
        self.assertTrue(rp.freiraum_genug(genau))
        knapp = rp.freiraum_m(k, 2.11, 2.05)
        self.assertAlmostEqual(knapp, 0.49)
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

    def test_fahrziel_mit_050_und_049(self):
        k = gitter({(20, 26): 100}, ursprung=(10.0, 20.0, 0.0))
        for x, genug in ((12.1, True), (12.11, False)):
            raeume = [{'id': 'r1', 'name': 'Labor', 'polygon': rechteck(10.1, 20.1, 13.9, 23.9),
                       'navigation_goal': {'x': x, 'y': 22.05, 'yaw': 0.0}}]
            zeilen, gruende, fahrbereit = rp.raeume_pruefen(raumstatus(raeume=raeume), k)
            with self.subTest(x=x):
                self.assertEqual(fahrbereit, ['Labor'] if genug else [])
                self.assertEqual(bool(gruende), not genug)
                if not genug:
                    self.assertIn('Freiraum 0,49 m – zu eng', '\n'.join(zeilen))
                    self.assertIn('mindestens 0,50 m', gruende[0])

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
        # KONZEPT 10.21: am Startplatz genügen 0,20 m; unter 0,50 m ein Hinweis
        zeilen, gruende = pruefe(('map',) + ENGE_LAGE, karte())
        self.assertEqual(gruende, [])
        self.assertEqual(zeilen, ['Startplatz: Freiraum auf der Karte 0,46 m – genug (Grenze '
                                  '0,20 m; unter 0,50 m kann der Kollisionsmonitor das Drehen '
                                  'auf der Stelle sperren)'])
        zeilen, gruende = pruefe(('map',) + SEHR_ENGE_LAGE, karte())
        self.assertEqual(zeilen, ['Startplatz: Freiraum auf der Karte 0,17 m – zu eng'])
        self.assertEqual(gruende, ['Startplatz zu eng (Freiraum 0,17 m auf der Karte, mindestens '
                                   '0,20 m) – Amadeus steht auf der Karte fast an einem '
                                   'Hindernis; Start beenden, Amadeus freier stellen, neu '
                                   'starten'])
        k = gitter({(20, 26): 100})              # Zelle x 2,6..2,7
        self.assertEqual(pruefe(('map', 2.4, 2.05), k)[1], [])
        self.assertIn('Startplatz zu eng', pruefe(('map', 2.41, 2.05), k)[1][0])
        self.assertEqual(pruefe(('map', 2.1, 2.05), k)[0],
                         ['Startplatz: Freiraum auf der Karte 0,50 m – genug'])
        self.assertEqual(rp.STARTPLATZ_FREIRAUM_M, 0.20)
        self.assertTrue(rp.startplatz_genug(0.20))
        self.assertFalse(rp.startplatz_genug(0.19))
        self.assertFalse(rp.startplatz_genug(None))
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
                     'Tempo (velocity_smoother): vorwärts höchstens 0,12 m/s, rückwärts nie, '
                     'drehen höchstens 0,25 rad/s, bremst mit 0,30 m/s², 20 Hz, OPEN_LOOP, ohne '
                     'Befehl Halt nach 0,50 s – alle 14 Werte und feedback wie im Produkt oder '
                     'vorsichtiger '
                     '(StopVorne ist für höchstens 0,12 m/s bemessen)',
                     'Ausgabe des Starts (/w/k6b/raumfahrt.log): seit dem Start keine abgelehnte '
                     'Änderung am Glätter',
                     'Ziele an Nav2: /goal_pose Sender keiner; /initialpose Sender '
                     'global_scan_localizer; Kunden von /navigate_to_pose bt_navigator, '
                     'mission_manager; Kunden von /navigate_through_poses keiner',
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
            # seit KONZEPT 10.22 ein HOLD seit dem Start nur ein Hinweis
            (False, hwt_status(False, wheel_recovery_attempts=1), True, None),
            (False, hwt_status(False, hwt_recovery_attempts=1, wheel_recovery_attempts=1),
             True, None),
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
            (True, hwt_status(True, hwt_motion_ready=False, reason='awaiting_idle_at_rest'),
             False, 'HWT-Prüfung wartet nach einer Unterbrechung (awaiting_idle_at_rest) – das '
                    'Fahrtor gibt nach 1 s Stillstand ohne laufende Fahrt wieder frei'),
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

    def test_hold_seit_dem_start_ist_ein_hinweis(self):
        b = gute_beobachtung()
        b['hwt'] = hwt_status(False, hwt_recovery_attempts=1, wheel_recovery_attempts=1)
        bereit, zeilen = self.bewerte(b, False)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Hinweis: seit dem Start 2-mal HOLD (Kreisel oder Radsensoren '
                      'unterbrochen; Ursache in der Zeile HWT-Verlauf)', zeilen)
        self.assertIn('HWT-Verlauf: Zustand HEALTHY; HOLD Kreisel 1, Räder 1; erster Fehler '
                      'keiner; letzter Fehler keiner; verriegelt nein', zeilen)

    def test_hwt_verlauf_nennt_die_ursache_ohne_zahlen_der_lage(self):
        erster = {'aggregate_reason': 'raw_driver_not_ready', 'state': 'HOLD',
                  'violations': ['raw_status_missing_or_stale', 'a', 'b', 'c'],
                  'raw_status': {'state': 'verbinde', 'reconnects': 3, 'consecutive_errors': 5,
                                 'port': '/dev/ttyUSB_HWT601', 'age_s': 12.3456},
                  'wheel_status': {'dry_run': False, 'rs485_ready': False,
                                   'encoder_feedback_ok': True, 'encoder_stale': True},
                  'original_message_and_clock_pair': {'position': [LAGE[0], LAGE[1], 0.0]}}
        letzter = {'reason': 'wheel_missing_stale_or_invalid', 'state': 'TERMINAL_FAULT',
                   'violations': []}
        text = rp.hwt_verlauf(hwt_status(True, first_fault=erster, last_fault=letzter,
                                         latched_fault='wheel_missing_stale_or_invalid',
                                         recovery_state='TERMINAL_FAULT',
                                         wheel_recovery_attempts=2))
        self.assertEqual(text, 'HWT-Verlauf: Zustand TERMINAL_FAULT; HOLD Kreisel 0, Räder 2; '
                         'erster Fehler HOLD: raw_driver_not_ready; Verstöße '
                         'raw_status_missing_or_stale, a, b …; Kreisel state verbinde, '
                         'reconnects 3, consecutive_errors 5; Räder rs485_ready, encoder_stale; '
                         'letzter Fehler TERMINAL_FAULT: wheel_missing_stale_or_invalid; '
                         'verriegelt wheel_missing_stale_or_invalid')
        ohne_koordinaten(self, text)
        self.assertNotIn('12,3', text)
        self.assertNotIn('ttyUSB', text)
        self.assertIn('Zustand ?; HOLD unbekannt', rp.hwt_verlauf({}))

    def test_freigabegrund_wie_im_fahrtor(self):
        tor = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
               / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
        self.assertIn(f"HWT_FREIGABE_GRUND = '{rp.HWT_FREIGABE_GRUND}'", tor)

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
             'kein Raum mit Fahrziel und genug Freiraum (mindestens 0,50 m)'),
            (setze(lage=('map',) + SEHR_ENGE_LAGE), 'Startplatz zu eng (Freiraum 0,17 m'),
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
             'Tempo des velocity_smoother nicht lesbar (max_velocity, min_velocity, max_accel, '
             'max_decel, smoothing_frequency, velocity_timeout, feedback)'),
            (lambda b: b['glaetter_parameter'].update(max_velocity=[]),
             'Tempo des velocity_smoother nicht lesbar (max_velocity)'),
            (setze(glaetter_soll=(None, 'nav2_params_real.yaml: OSError')),
             'Grenzen des Produkts für den velocity_smoother nicht lesbar '
             '(nav2_params_real.yaml: OSError)'),
            (setze(glaetter_soll=(dict(GLAETTER_PRODUKT, min_velocity=[-0.05, 0.0, -0.25]), None),
                   glaetter_parameter=dict(GLAETTER_PRODUKT, min_velocity=[-0.1, 0.0, -0.25])),
             'erlaubt rückwärts bis 0,10 m/s, das Produkt höchstens 0,05 m/s'),
            # Dritte Gegenprüfung: alle zur Laufzeit änderbaren Werte des Glätters
            (lambda b: b['glaetter_parameter'].update(max_decel=[-0.02, 0.0, -0.6]),
             'velocity_smoother: max_decel (x) -0,02 statt höchstens -0,30 wie im Produkt – '
             'bremst schwächer'),
            (lambda b: b['glaetter_parameter'].update(smoothing_frequency=1.0),
             'velocity_smoother: smoothing_frequency nicht genau wie im Produkt (1,0 Hz statt '
             '20,0 Hz)'),
            # Runde 3 (F2): ein höherer Takt ist nicht vorsichtiger
            (lambda b: b['glaetter_parameter'].update(smoothing_frequency=40.0),
             'velocity_smoother: smoothing_frequency nicht genau wie im Produkt (40,0 Hz statt '
             '20,0 Hz)'),
            # K-6c: use_sim_time am Roboter (keine /clock): Fristen liefen nie ab
            (lambda b: b['simzeit'].update(controller_server=True),
             'controller_server mit Simulationszeit (use_sim_time true) – am Roboter sendet '
             'niemand /clock'),
            (lambda b: b['simzeit'].update(velocity_smoother=None),
             'use_sim_time nicht lesbar: velocity_smoother (keine Antwort)'),
            (lambda b: b['simzeit'].pop('collision_monitor'),
             'use_sim_time nicht lesbar: collision_monitor (keine Antwort)'),
            # Runde 3 (F0): die Ausgabe des Starts zeigt, was get_parameters nicht zeigt
            (lambda b: b['glaetter_protokoll']['starts'][0].update(
                uebernommen=[rp.GLAETTER_UEBERNOMMEN[1]]),
             'Nav2 hat einen abgelehnten Grenzwert des Glätters intern übernommen („Positive '
             'values set of deceleration!“ in der Ausgabe des Starts /w/k6b/raumfahrt.log'),
            (lambda b: b['glaetter_protokoll']['starts'][0].update(
                abgelehnt=['Invalid size of parameter max_accel. Must be size 3']),
             'Nav2 hat eine Änderung am Glätter abgelehnt („Invalid size of parameter max_accel. '
             'Must be size 3“'),
            (lambda b: b['glaetter_parameter'].update(max_velocity=[0.12, 0.0, 2.5]),
             'velocity_smoother: max_velocity (Drehung) 2,50 statt höchstens 0,25 wie im Produkt'),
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
            # Umfahren Schritt a (KONZEPT 10.11): alter Stand sperrt
            (setze(navigator_parameter=None),
             'Einstellung für das Umfahren nicht lesbar (bt_navigator)'),
            (setze(auftrag_parameter=None, global_ebenen=None),
             'Einstellung für das Umfahren nicht lesbar (mission_manager, globale Kostenkarte)'),
            (lambda b: b['navigator_parameter'].update(
                default_nav_to_pose_bt_xml=BAUM_ALT),
             'bt_navigator nutzt den Baum navigate_to_pose_no_recovery.xml statt '
             'navigate_to_pose_raumfahrt.xml'),
            (lambda b: b['auftrag_parameter'].update(go_to_room_behavior_tree=''),
             'mission_manager nutzt den Baum keinen statt navigate_to_pose_raumfahrt.xml'),
            (lambda b: b['global_ebenen'].update(plugins=['static_layer', 'inflation_layer']),
             'globale Kostenkarte ohne Laser (Ebenen: static_layer, inflation_layer)'),
            (setze(global_laser=None), 'Laser der globalen Kostenkarte nicht lesbar'),
            (lambda b: b['global_laser'].update({'lidar_layer.lidar.topic': '/scan'}),
             'Laser der globalen Kostenkarte anders eingestellt (Quelle lidar, Thema /scan '
             'statt lidar, /scan_normiert)'),
            # K-6i: Release vor der Drehgrenze 20,0 sperrt
            (setze(regler_parameter=None), 'Drehgrenze des Reglers nicht lesbar (controller_server)'),
            (lambda b: b['regler_parameter'].update({'FollowPath.max_angular_accel': 2.0}),
             'Drehgrenze des Reglers 2,0 statt 20,0 (Stand vor K-6j? neu bauen)'),
            (lambda b: b['regler_parameter'].update({'FollowPath.max_angular_accel': None}),
             'Drehgrenze des Reglers unbekannt statt 20,0'),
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

    def test_glaetter_jeder_wert_gegen_das_produkt(self):
        """Dritte Gegenprüfung: Nav2 ändert alle Werte des Glätters zur Laufzeit.

        Vorher prüfte das Werkzeug nur max_velocity[0] und min_velocity[0]:
        max_decel [-0.02, 0, -0.6] (der NOT-AUS bremste 15-mal schwächer),
        smoothing_frequency 1.0 und max_velocity [0.12, 0, 2.5] galten als BEREIT.
        """
        faelle = (
            ('max_velocity', [0.12, 0.0, 2.5],
             'max_velocity (Drehung) 2,50 statt höchstens 0,25 wie im Produkt'),
            ('max_velocity', [0.12, 0.1, 0.25],
             'max_velocity (y) 0,10 statt höchstens 0,00 wie im Produkt'),
            ('max_velocity', [0.12, 0.0, -0.3], 'Grenzen (Drehung) schließen 0 aus'),
            ('max_velocity', [-0.05, 0.0, 0.25],
             'Grenzen (x) schließen 0 aus (min_velocity 0,00, max_velocity -0,05) – auch der '
             'Nullbefehl des Fahrtors (NOT-AUS) würde zu Fahrt'),
            ('min_velocity', [0.0, 0.0, -2.5],
             'min_velocity (Drehung) -2,50 statt mindestens -0,25 wie im Produkt'),
            ('min_velocity', [0.0, -0.1, -0.25],
             'min_velocity (y) -0,10 statt mindestens 0,00 wie im Produkt'),
            ('min_velocity', [0.05, 0.0, -0.25],
             'Grenzen (x) schließen 0 aus (min_velocity 0,05, max_velocity 0,12)'),
            ('max_accel', [0.5, 0.0, 0.3],
             'max_accel (x) 0,50 statt höchstens 0,12 wie im Produkt – zieht stärker an'),
            ('max_accel', [0.12, 0.0, 3.2], 'max_accel (Drehung) 3,20 statt höchstens 0,30'),
            # falsches Vorzeichen: nicht „Nav2 lehnt das ab“ (Humble übernimmt es trotzdem)
            ('max_accel', [-0.1, 0.0, 0.3], 'max_accel (x) -0,10 unter 0 – mit falschem '
                                            'Vorzeichen gibt der Glätter auch bei einem '
                                            'Nullbefehl Fahrt aus'),
            ('max_decel', [-0.02, 0.0, -0.6],
             'max_decel (x) -0,02 statt höchstens -0,30 wie im Produkt – bremst schwächer: '
             'Nach dem NOT-AUS der App (das Fahrtor gibt null) stünde Amadeus später'),
            ('max_decel', [-0.3, 0.0, -0.1], 'max_decel (Drehung) -0,10 statt höchstens -0,60'),
            ('max_decel', [0.5, 0.0, -0.6], 'max_decel (x) 0,50 über 0 – mit falschem Vorzeichen '
                                            'gibt der Glätter auch bei einem Nullbefehl Fahrt '
                                            'aus'),
            ('smoothing_frequency', 1.0,
             'smoothing_frequency nicht genau wie im Produkt (1,0 Hz statt 20,0 Hz)'),
            ('velocity_timeout', 5.0,
             'velocity_timeout 5,00 s statt höchstens 0,50 s wie im Produkt'),
            # CLOSED_LOOP: die Ausgabe folgt der Odometrie und ist nicht mehr begrenzt
            ('feedback', 'CLOSED_LOOP',
             'velocity_smoother: feedback CLOSED_LOOP statt OPEN_LOOP wie im Produkt – mit '
             'CLOSED_LOOP folgt die Ausgabe der Odometrie'),
            ('feedback', '', 'Tempo des velocity_smoother nicht lesbar (feedback)'),
            ('feedback', None, 'Tempo des velocity_smoother nicht lesbar (feedback)'),
            # nicht lesbar (falscher Typ, falsche Länge, NaN): fail closed
            ('max_decel', [-0.3, 0.0], 'Tempo des velocity_smoother nicht lesbar (max_decel)'),
            ('smoothing_frequency', math.nan,
             'Tempo des velocity_smoother nicht lesbar (smoothing_frequency)'),
            ('velocity_timeout', True,
             'Tempo des velocity_smoother nicht lesbar (velocity_timeout)'),
        )
        for name, wert, teil in faelle:
            for antrieb in (False, True):
                with self.subTest(name=name, wert=wert, antrieb=antrieb):
                    b = gute_beobachtung(antrieb)
                    b['glaetter_parameter'][name] = wert
                    bereit, zeilen = self.bewerte(b, antrieb)
                    self.assertFalse(bereit)
                    self.assertIn(teil, zeilen[-1])
                    self.assertNotIn('lehnt das ab', zeilen[-1])
                    tempo = next(z for z in zeilen if z.startswith('Tempo (velocity_smoother)'))
                    self.assertNotIn('wie im Produkt oder vorsichtiger', tempo)
        # Ein Wert des Produkts fehlt oder ist kaputt: nicht prüfbar
        for soll in (dict(GLAETTER_PRODUKT, max_decel=None), {}, 0.0):
            with self.subTest(soll=soll):
                b = gute_beobachtung()
                b['glaetter_soll'] = (soll, None)
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertIn('Grenzen des Produkts für den velocity_smoother nicht lesbar',
                              zeilen[-1])
        # 0,12 m/s vorwärts bleibt die feste Grenze, auch wenn das Produkt mehr erlaubte
        b = gute_beobachtung()
        b['glaetter_soll'] = (dict(GLAETTER_PRODUKT, max_velocity=[0.3, 0.0, 0.25]), None)
        b['glaetter_parameter']['max_velocity'] = [0.2, 0.0, 0.25]
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('velocity_smoother fährt bis 0,20 m/s vorwärts', zeilen[-1])
        self.assertNotIn('max_velocity (x)', zeilen[-1])

    def test_glaetter_vorsichtiger_als_das_produkt_ist_bereit(self):
        # Takt genau wie im Produkt (Runde 3, F2); alles andere vorsichtiger
        vorsichtig = {'max_velocity': [0.08, 0.0, 0.2], 'min_velocity': [0.0, 0.0, -0.1],
                      'max_accel': [0.05, 0.0, 0.1], 'max_decel': [-0.5, 0.0, -1.0],
                      'smoothing_frequency': 20.0, 'velocity_timeout': 0.2,
                      'feedback': 'OPEN_LOOP'}
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                b = gute_beobachtung(antrieb)
                b['glaetter_parameter'] = dict(vorsichtig)
                bereit, zeilen = self.bewerte(b, antrieb)
                self.assertTrue(bereit, zeilen[-1])
                self.assertIn('Tempo (velocity_smoother): vorwärts höchstens 0,08 m/s, rückwärts '
                              'nie, drehen höchstens 0,20 rad/s, bremst mit 0,50 m/s², 20 Hz, '
                              'OPEN_LOOP, ohne Befehl Halt nach 0,20 s – alle 14 Werte und '
                              'feedback wie im Produkt oder vorsichtiger', '\n'.join(zeilen))
        # ganzzahlige Werte (rclpy liefert sie für INTEGER) zählen wie Kommazahlen
        b = gute_beobachtung()
        b['glaetter_parameter'].update(smoothing_frequency=20, max_decel=[-1, 0, -1])
        self.assertTrue(self.bewerte(b)[0])

    def test_glaetter_takt_genau_wie_im_produkt(self):
        """Runde 3 (F2) und K-6c: Der Takt genau wie im Produkt, ohne jede Toleranz.

        Nav2 Humble stellt den Takt auf milliseconds(int(1000 / f)), begrenzt je
        Takt aber mit max_accel / f: Über dem Produkt kann der Glätter stärker
        anziehen (2000 Hz: 0 ms, ohne Pause), darunter käme jeder Halt später.
        Früher galt eine Toleranz von 1e-6 Hz (20,0000005 war BEREIT).
        """
        self.assertEqual(GLAETTER_PRODUKT['smoothing_frequency'], 20.0)
        self.assertFalse(hasattr(rp, 'TAKT_TOLERANZ_HZ'))
        for wert, teil in (
                (40.0, '40,0 Hz statt 20,0 Hz'),
                (2000.0, '2000,0 Hz statt 20,0 Hz'),
                (30.0, '30,0 Hz statt 20,0 Hz'),
                (20.001, '20,001 Hz statt 20,0 Hz'),
                (19.99, '19,99 Hz statt 20,0 Hz'),
                (20.000002, '20,000002 Hz statt 20,0 Hz'),
                # innerhalb der früheren Toleranz: jetzt auch NICHT BEREIT
                (20.0000005, '20,0000005 Hz statt 20,0 Hz'),
                (19.9999995, '19,9999995 Hz statt 20,0 Hz'),
                (math.nextafter(20.0, 21.0), '20,000000000000004 Hz statt 20,0 Hz')):
            for antrieb in (False, True):
                with self.subTest(wert=wert, antrieb=antrieb):
                    b = gute_beobachtung(antrieb)
                    b['glaetter_parameter']['smoothing_frequency'] = wert
                    bereit, zeilen = self.bewerte(b, antrieb)
                    self.assertFalse(bereit)
                    grund = next(g for g in zeilen[-1].split('; ')
                                 if 'smoothing_frequency' in g)
                    # nur diese Wendung, ohne lange Erklärung
                    self.assertTrue(grund.endswith(f'velocity_smoother: smoothing_frequency nicht '
                                                   f'genau wie im Produkt ({teil})'), grund)
                    tempo = next(z for z in zeilen if z.startswith('Tempo (velocity_smoother)'))
                    self.assertIn('ABWEICHEND vom Produkt', tempo)
        # genau wie im Produkt (auch als ganze Zahl): bereit
        for wert in (20.0, 20):
            with self.subTest(wert=wert):
                b = gute_beobachtung(True)
                b['glaetter_parameter']['smoothing_frequency'] = wert
                bereit, zeilen = self.bewerte(b, True)
                self.assertTrue(bereit, zeilen[-1])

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

    def test_aufzeichnung_der_messung_liest_nur_mit(self):
        """K-6f: Der Aufzeichner (raumfahrt_messung.py) ist ein mitlesendes Werkzeug."""
        self.assertTrue(rp.ist_beobachter('raumfahrt_messung_aufzeichnung'))
        b = gute_beobachtung()
        b['knoten'] += ['raumfahrt_messung_aufzeichnung']
        b['endpunkte']['/cmd_vel'] = (['collision_monitor'], ['raumfahrt_messung_aufzeichnung'])
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])
        # als Sender zählt er wie jeder andere
        b = gute_beobachtung()
        b['knoten'] += ['raumfahrt_messung_aufzeichnung']
        b['endpunkte']['/cmd_vel_nav'] = (['cmd_vel_mission_gate', 'raumfahrt_messung_aufzeichnung'],
                                          ['velocity_smoother'])
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('/cmd_vel_nav sollte genau cmd_vel_mission_gate senden', zeilen[-1])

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
        # bekannt: Nebenknoten und mitlesende Werkzeuge, auch mit Antrieb (ein
        # ros2-Kommando nur, wenn der Graph zeigt, dass es nur liest)
        b = gute_beobachtung(antrieb=True)
        b['knoten'] += ['launch_ros_4711', 'transform_listener_impl_5f3a9c', 'local_costmap',
                        'global_costmap', 'bt_navigator_navigate_to_pose_rclcpp_node',
                        'bt_navigator_navigate_through_poses_rclcpp_node',
                        'base_hardware_feedback_output', 'raumfahrt_pruefen_ab12',
                        'raumauftrag_cd34', '_ros2cli_4242']
        b['knoten_angaben']['_ros2cli_4242'] = dict(NUR_LESEN)
        bereit, zeilen = self.bewerte(b, True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertFalse(any(z.startswith('HINWEIS') for z in zeilen))
        # ohne Angaben aus dem Graphen ist das Lesen nicht nachweisbar
        del b['knoten_angaben']['_ros2cli_4242']
        bereit, zeilen = self.bewerte(b, True)
        self.assertFalse(bereit)
        self.assertIn('unbekannte Knoten im Netz: _ros2cli_4242 (ros2-Kommando: Sender und '
                      'Aktionen nicht prüfbar)', zeilen[-1])
        # Bekannte Konflikte (anderer Start, rosapi) bleiben immer ein Grund, nicht doppelt
        b = gute_beobachtung()
        b['knoten'] += ['slam_toolbox', 'rosapi']
        bereit, zeilen = self.bewerte(b, False)
        self.assertFalse(bereit)
        self.assertIn('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): keine', zeilen)

    def test_ros2cli_nur_lesend_ist_beobachter(self):
        """Dritte Gegenprüfung: jedes „_ros2cli_…“ galt als lesend, auch topic pub und send_goal."""
        def angaben(**info):
            return {'_ros2cli_1': dict(NUR_LESEN, **info)}
        # Beobachter: nur lesen, auch lesende Dienste (ros2 param get, lifecycle get)
        for info in ({}, {'dienste': []}):
            self.assertTrue(rp.liest_nur('_ros2cli_1', angaben(**info)))
            self.assertTrue(rp.ist_bekannter_knoten('_ros2cli_1', angaben(**info)))
        self.assertIsNone(rp.ros2cli_grund('_ros2cli_1', angaben()))
        # Sender, Kunde einer Aktion, schreibender Dienst: kein Beobachter
        for info, grund in (
                ({'sendet': ['/goal_pose']}, 'sendet /goal_pose'),
                ({'sendet': ['/cmd_vel_smoothed']}, 'sendet /cmd_vel_smoothed'),
                ({'aktionen': ['/navigate_to_pose']}, 'Kunde der Aktion /navigate_to_pose'),
                ({'aktionen': ['/follow_path']}, 'Kunde der Aktion /follow_path'),
                ({'dienste': ['/velocity_smoother/set_parameters']},
                 'ruft /velocity_smoother/set_parameters'),
                ({'dienste': ['/collision_monitor/change_state']},
                 'ruft /collision_monitor/change_state')):
            with self.subTest(info=info):
                self.assertEqual(rp.ros2cli_grund('_ros2cli_1', angaben(**info)), grund)
                self.assertFalse(rp.liest_nur('_ros2cli_1', angaben(**info)))
                self.assertFalse(rp.ist_bekannter_knoten('_ros2cli_1', angaben(**info)))
                # als Empfänger zählt ein ros2-Kommando weiter nur als mitlesend
                self.assertTrue(rp.ist_beobachter('_ros2cli_1'))
        # ohne oder mit unvollständigen Angaben: nicht nachweisbar; der Daemon schon
        for werte in (None, {}, {'_ros2cli_1': None}, {'_ros2cli_1': {'sendet': []}}):
            with self.subTest(werte=werte):
                self.assertFalse(rp.ist_bekannter_knoten('_ros2cli_1', werte))
                self.assertTrue(rp.ist_bekannter_knoten('_ros2cli_daemon_0_ab', werte))
        # ein „Daemon“, der nachweislich sendet, ist kein Beobachter
        self.assertFalse(rp.ist_bekannter_knoten(
            '_ros2cli_daemon_0_ab', {'_ros2cli_daemon_0_ab': dict(NUR_LESEN,
                                                                  sendet=['/goal_pose'])}))
        # Die Gegenprüfung: beide galten ohne Angaben als bekannt
        for name in ('_ros2cli_4711', '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose'):
            self.assertFalse(rp.ist_bekannter_knoten(name))

    @staticmethod
    def wie_cli_probe(b, mit_angaben=False):
        """Die Änderungen aus cli_probe.py der dritten Gegenprüfung (ros2 topic pub, send_goal).

        ``mit_angaben``: dazu, was der Graph für diese Kommandos liefert.
        """
        b = copy.deepcopy(b)
        b['knoten'] = list(b['knoten']) + ['_ros2cli_4711',
                                           '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose']
        ep = dict(b['endpunkte'])
        ep['/goal_pose'] = (['_ros2cli_4711'], ['bt_navigator_navigate_to_pose_rclcpp_node'])
        ep['/initialpose'] = (['global_scan_localizer', '_ros2cli_4711'], ['amcl'])
        b['endpunkte'] = ep
        if mit_angaben:
            b['knoten_angaben'].update({
                '_ros2cli_4711': dict(NUR_LESEN, sendet=['/goal_pose', '/initialpose']),
                '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose': dict(
                    NUR_LESEN, aktionen=['/navigate_to_pose'])})
            kunden = ['_ros2cli_send_goal_nav2_msgs_action_NavigateToPose', 'bt_navigator',
                      'mission_manager']
            b['aktionskunden']['/navigate_to_pose'] = (list(kunden), list(kunden))
        return b

    def test_ros2cli_sender_der_gegenpruefung_nicht_bereit(self):
        """Wie cli_probe.py der dritten Gegenprüfung: vorher BEREIT, danach NICHT BEREIT."""
        b = gute_beobachtung(antrieb=True)
        bereit, zeilen = self.bewerte(b, True)
        self.assertEqual(zeilen[-1], 'BEREIT (mit Antrieb)')
        # genau die Änderungen der Probe (ohne Angaben aus dem Graphen)
        bereit, zeilen = self.bewerte(self.wie_cli_probe(b), True)
        self.assertFalse(bereit)
        for teil in ('unbekannte Knoten im Netz: _ros2cli_4711 (ros2-Kommando: Sender und '
                     'Aktionen nicht prüfbar), _ros2cli_send_goal_nav2_msgs_action_NavigateToPose',
                     '/goal_pose sendet: _ros2cli_4711 – bt_navigator führte jedes Ziel darauf '
                     'aus', '/initialpose sollte nur global_scan_localizer senden, senden: '
                     '_ros2cli_4711, global_scan_localizer'):
            self.assertIn(teil, zeilen[-1])
        # dasselbe mit den Angaben, die der Graph für diese Kommandos liefert
        bereit, zeilen = self.bewerte(self.wie_cli_probe(b, mit_angaben=True), True)
        self.assertFalse(bereit)
        for teil in ('_ros2cli_4711 (ros2-Kommando: sendet /goal_pose, /initialpose)',
                     '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose (ros2-Kommando: Kunde '
                     'der Aktion /navigate_to_pose)',
                     'Kunden der Aktion /navigate_to_pose sollten genau bt_navigator, '
                     'mission_manager sein, da: '
                     '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose, '
                     'bt_navigator, mission_manager'):
            self.assertIn(teil, zeilen[-1])
        # ohne Antrieb: Ziele und Kunden bleiben Gründe, die Knoten nur ein Hinweis
        bereit, zeilen = self.bewerte(self.wie_cli_probe(gute_beobachtung(), True), False)
        self.assertFalse(bereit)
        self.assertIn('/goal_pose sendet: _ros2cli_4711', zeilen[-1])
        self.assertNotIn('unbekannte Knoten', zeilen[-1])
        self.assertTrue(zeilen[-2].startswith('HINWEIS: unbekannte Knoten im Netz: _ros2cli_4711'))
        # Ist das Kommando beendet (wie nach K-6b Schritt 8), ist alles wieder bereit
        self.assertTrue(self.bewerte(gute_beobachtung(antrieb=True), True)[0])
        self.assertTrue(self.bewerte(gute_beobachtung(), False)[0])

    class GespielterGraph:
        """Graph wie rclpy ihn liefert (nur die Aufrufe, die graph_angaben nutzt).

        ``knoten``: {Name: {'sendet': [...], 'liest': [...], 'ruft': [...]}}; jeder
        Knoten sendet dazu die Standardthemen eines rclpy-Knotens.
        """

        def __init__(self, knoten):
            self.knoten = knoten

        def get_node_names_and_namespaces(self):
            return [(name, '/') for name in self.knoten]

        def get_publisher_names_and_types_by_node(self, name, _namensraum):
            return [(t, ['x/msg/X']) for t in list(rp.STANDARD_SENDER)
                    + self.knoten[name].get('sendet', [])]

        def get_subscriber_names_and_types_by_node(self, name, _namensraum):
            return [(t, ['x/msg/X']) for t in self.knoten[name].get('liest', [])]

        def get_client_names_and_types_by_node(self, name, _namensraum):
            return [(d, ['x/srv/X']) for d in self.knoten[name].get('ruft', [])]

        def get_subscriptions_info_by_topic(self, thema):
            return [SimpleNamespace(node_name=name) for name, info in self.knoten.items()
                    if thema in info.get('liest', [])]

    def test_graph_angaben_ros2_param_set_und_get(self):
        """Runde 3 (F3): der Zweig der Dienste in graph_angaben und ros2cli_grund.

        Ein „ros2 param set“ ist Kunde von …/set_parameters (schreibt): mit
        Antrieb NICHT BEREIT. Ein „ros2 param get“ ist nur Kunde lesender Dienste:
        bereit, auch mit Antrieb.
        """
        graph = self.GespielterGraph({
            '_ros2cli_4713': {'ruft': ['/velocity_smoother/set_parameters']},
            '_ros2cli_4714': {'ruft': ['/velocity_smoother/get_parameters',
                                       '/velocity_smoother/list_parameters',
                                       '/velocity_smoother/describe_parameters']},
            '_ros2cli_4716': {'ruft': ['/collision_monitor/change_state']},
            '_ros2cli_send_goal_x': {'ruft': ['/navigate_to_pose/_action/send_goal',
                                              '/navigate_to_pose/_action/get_result'],
                                     'liest': ['/navigate_to_pose/_action/feedback',
                                               '/navigate_to_pose/_action/status']},
            'raumfahrt_pruefen_eigen': {'ruft': ['/velocity_smoother/get_parameters']},
            'velocity_smoother': {'sendet': ['/cmd_vel_smoothed']},
        })
        angaben, kunden = rp.graph_angaben(graph, 'raumfahrt_pruefen_eigen')
        self.assertEqual(angaben, {
            '_ros2cli_4713': dict(NUR_LESEN, dienste=['/velocity_smoother/set_parameters']),
            '_ros2cli_4714': dict(NUR_LESEN),
            '_ros2cli_4716': dict(NUR_LESEN, dienste=['/collision_monitor/change_state']),
            '_ros2cli_send_goal_x': dict(NUR_LESEN, aktionen=['/navigate_to_pose'])})
        self.assertEqual(kunden['/navigate_to_pose'], (['_ros2cli_send_goal_x'],
                                                       ['_ros2cli_send_goal_x']))
        self.assertEqual(rp.ros2cli_grund('_ros2cli_4713', angaben),
                         'ruft /velocity_smoother/set_parameters')
        self.assertIsNone(rp.ros2cli_grund('_ros2cli_4714', angaben))
        # mit Antrieb: param set sperrt, param get nicht
        for name, bereit_soll, teil in (
                ('_ros2cli_4713', False, 'unbekannte Knoten im Netz: _ros2cli_4713 (ros2-Kommando: '
                                         'ruft /velocity_smoother/set_parameters) – mit Antrieb'),
                ('_ros2cli_4716', False, '_ros2cli_4716 (ros2-Kommando: ruft '
                                         '/collision_monitor/change_state)'),
                ('_ros2cli_4714', True, 'BEREIT (mit Antrieb)')):
            with self.subTest(name=name):
                b = gute_beobachtung(antrieb=True)
                b['knoten'].append(name)
                b['knoten_angaben'].update(angaben)
                bereit, zeilen = self.bewerte(b, True)
                self.assertEqual(bereit, bereit_soll, zeilen[-1])
                self.assertIn(teil, zeilen[-1])

    def test_ausgabe_des_starts_zeigt_was_get_parameters_nicht_zeigt(self):
        """Runde 3 (F0): Nav2 Humble übernimmt einen abgelehnten Grenzwert des Glätters.

        get_parameters zeigt weiter den Wert des Produkts, die Werteprüfung ist
        zufrieden; nur die Ausgabe des Starts verrät die Ablehnung. Gefunden:
        immer NICHT BEREIT. Nicht prüfbar: mit Antrieb ein Grund, ohne ein Hinweis.
        """
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                b = gute_beobachtung(antrieb)
                b['glaetter_protokoll']['starts'][0]['uebernommen'] = list(
                    rp.GLAETTER_UEBERNOMMEN)
                bereit, zeilen = self.bewerte(b, antrieb)
                self.assertFalse(bereit)
                self.assertIn('Nav2 hat einen abgelehnten Grenzwert des Glätters intern übernommen '
                              '(„Negative values set of acceleration!“, „Positive values set of '
                              'deceleration!“ in der Ausgabe des Starts /w/k6b/raumfahrt.log: '
                              'get_parameters zeigt weiter den alten Wert, mit falschem Vorzeichen '
                              'gibt der Glätter auch bei einem Nullbefehl Fahrt aus) – Start mit '
                              'einem SIGINT beenden und neu starten', zeilen[-1])
                self.assertIn('Ausgabe des Starts (/w/k6b/raumfahrt.log): Nav2 hat Änderungen am '
                              'Glätter abgelehnt: „Negative values set of acceleration!“, '
                              '„Positive values set of deceleration!“', zeilen)
                # die Werte selbst sehen aus wie im Produkt
                tempo = next(z for z in zeilen if z.startswith('Tempo (velocity_smoother)'))
                self.assertIn('wie im Produkt oder vorsichtiger', tempo)
        # nicht prüfbar: kein Start, Ausgabe nicht in einer Datei, nicht gelesen
        for protokoll, teil in (
                ({'starts': [], 'fehler': 'kein laufender Start der Raumfahrt gefunden (ros2 '
                                          'launch … raumfahrt.launch.py)'},
                 'kein laufender Start der Raumfahrt gefunden'),
                ({'starts': [dict(SAUBERE_AUSGABE['starts'][0], datei='/dev/pts/3',
                                  fehler='die Ausgabe des Starts (PID 4321) geht nicht in eine '
                                         'Datei (/dev/pts/3; mit --log DATEI starten)')],
                  'fehler': None}, 'geht nicht in eine Datei (/dev/pts/3'),
                ({'starts': [], 'fehler': None}, 'kein laufender Start der Raumfahrt gefunden'),
                (None, 'nicht gelesen')):
            with self.subTest(protokoll=protokoll):
                b = gute_beobachtung(antrieb=True)
                b['glaetter_protokoll'] = protokoll
                bereit, zeilen = self.bewerte(b, True)
                self.assertFalse(bereit)
                self.assertIn('Ausgabe des Starts nicht prüfbar (', zeilen[-1])
                self.assertIn(teil, zeilen[-1])
                self.assertIn('mit Antrieb nur mit lesbarer Ausgabe (start_raumfahrt.sh --log '
                              'DATEI)', zeilen[-1])
                # ohne verlangten Modus: der Antrieb läuft laut Netz -> auch ein Grund
                self.assertFalse(self.bewerte(b)[0])
                b = gute_beobachtung()
                b['glaetter_protokoll'] = protokoll
                bereit, zeilen = self.bewerte(b, False)
                self.assertTrue(bereit, zeilen[-1])
                self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)')
                self.assertTrue(zeilen[-2].startswith('HINWEIS: Ausgabe des Starts nicht '
                                                      'prüfbar ('),
                                zeilen[-2])
                self.assertIn(teil, zeilen[-2])
                self.assertIn('mit Antrieb NICHT BEREIT', zeilen[-2])
        # ein Start lesbar mit Fund, ein zweiter nicht lesbar: beides gemeldet
        b = gute_beobachtung()
        b['glaetter_protokoll']['starts'][0]['abgelehnt'] = [
            'Invalid feedback_type, options are OPEN_LOOP and CLOSED_LOOP.']
        b['glaetter_protokoll']['starts'].append(
            {'pid': '4322', 'datei': None, 'uebernommen': [], 'abgelehnt': [],
             'fehler': 'Ausgabe des Starts (PID 4322) nicht lesbar (PermissionError)'})
        bereit, zeilen = self.bewerte(b, False)
        self.assertFalse(bereit)
        self.assertIn('Nav2 hat eine Änderung am Glätter abgelehnt („Invalid feedback_type, '
                      'options are OPEN_LOOP and CLOSED_LOOP.“ in der Ausgabe des Starts '
                      '/w/k6b/raumfahrt.log: Werte derselben Anfrage kann der Glätter intern '
                      'übernommen haben, get_parameters zeigt sie nicht) – Start mit einem SIGINT '
                      'beenden und neu starten', zeilen[-1])
        self.assertTrue(zeilen[-2].startswith('HINWEIS: Ausgabe des Starts nicht prüfbar (Ausgabe '
                                              'des Starts (PID 4322) nicht lesbar'), zeilen[-2])

    def test_ziele_an_nav2(self):
        """Niemand sendet /goal_pose; /initialpose nur global_scan_localizer; Kunden genau."""
        faelle = (
            (lambda b: b['endpunkte'].update({rp.ZIELTHEMA: (['rviz'], ['bt_navigator'])}),
             '/goal_pose sendet: rviz'),
            # auch ein Knoten der Raumfahrt darf es nicht
            (lambda b: b['endpunkte'].update({rp.ZIELTHEMA: (['mission_manager'], [])}),
             '/goal_pose sendet: mission_manager'),
            (lambda b: b['endpunkte'].update({rp.STARTLAGE: (['rviz'], ['amcl'])}),
             '/initialpose sollte nur global_scan_localizer senden, senden: rviz'),
            (lambda b: b['endpunkte'].update({rp.STARTLAGE: (
                ['global_scan_localizer', 'localization_guard'], ['amcl'])}),
             'senden: global_scan_localizer, localization_guard'),
            (lambda b: b['endpunkte'].update({rp.STARTLAGE: (
                ['global_scan_localizer', 'global_scan_localizer'], ['amcl'])}),
             'senden: global_scan_localizer, global_scan_localizer'),
            (lambda b: b['aktionskunden'].update({'/navigate_to_pose': (
                ['bt_navigator'], ['bt_navigator'])}),
             'Kunden der Aktion /navigate_to_pose sollten genau bt_navigator, mission_manager '
             'sein, da: bt_navigator'),
            (lambda b: b['aktionskunden'].update({'/navigate_to_pose': (
                ['bt_navigator', 'mission_manager', 'rviz'],
                ['bt_navigator', 'mission_manager', 'rviz'])}),
             'da: bt_navigator, mission_manager, rviz – ein fremder Kunde gäbe Nav2 ein '
             'anderes Ziel'),
            (lambda b: b['aktionskunden'].update({'/navigate_to_pose': (
                ['bt_navigator', 'mission_manager', 'mission_manager'],
                ['bt_navigator', 'mission_manager', 'mission_manager'])}),
             'da: bt_navigator, mission_manager, mission_manager'),
            # nur den Status mitlesen (ros2 topic echo …/_action/status) zählt auch
            (lambda b: b['aktionskunden'].update({'/navigate_to_pose': (
                ['bt_navigator', 'mission_manager'],
                ['_ros2cli_5', 'bt_navigator', 'mission_manager'])}),
             'da: _ros2cli_5, bt_navigator, mission_manager'),
            (lambda b: b['aktionskunden'].update({'/navigate_through_poses': (
                ['rviz'], ['rviz'])}),
             'Kunden der Aktion /navigate_through_poses sollten keine sein, da: rviz'),
            (lambda b: b['aktionskunden'].pop('/navigate_to_pose'),
             'Kunden der Aktion /navigate_to_pose nicht lesbar'),
            (lambda b: b.pop('aktionskunden'), 'Kunden der Aktion /navigate_to_pose nicht lesbar'),
        )
        for aendern, teil in faelle:
            for antrieb in (False, True):
                with self.subTest(teil=teil, antrieb=antrieb):
                    b = gute_beobachtung(antrieb)
                    aendern(b)
                    bereit, zeilen = self.bewerte(b, antrieb)
                    self.assertFalse(bereit)
                    self.assertIn(teil, zeilen[-1])
        # bt_navigator darf /goal_pose empfangen (er abonniert es), niemand muss /initialpose senden
        b = gute_beobachtung()
        b['endpunkte'][rp.STARTLAGE] = ([], ['amcl'])
        self.assertTrue(self.bewerte(b)[0])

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
        # genau max_points im Haltebereich: der Monitor hält noch nicht; die Punkte liegen
        # auch im Drehbereich (0,37 m), seit KONZEPT 10.21 nur ein Hinweis.
        b = gute_beobachtung()
        b['scan'] = scan(hindernis_punkte=3)
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Laserpunkte im Haltebereich: 3 (der Monitor hält ab 4)', zeilen)
        self.assertIn('Hinweis: 3 Laserpunkte im Drehbereich – beim Drehen auf der Stelle kann '
                      'der Kollisionsmonitor anhalten (kein Grund mehr, KONZEPT 10.21)', zeilen)
        b['scan'] = scan(hindernis_punkte=4)
        bereit, zeilen = self.bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('4 Laserpunkte im Haltebereich', zeilen[-1])
        self.assertNotIn('Drehbereich', zeilen[-1])

    def test_drehbereich_am_start_nur_hinweis(self):
        # KONZEPT 10.21: ein Punkt seitlich in 0,43 m sperrt den Start nicht mehr
        b = gute_beobachtung()
        b['scan'] = scan(seite_punkte=1)
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Laserpunkte im Drehbereich (bis 0,50 m um base_link, ohne eigene Kontur '
                      'und Mastsektor): 1', zeilen)
        self.assertIn('Hinweis: 1 Laserpunkte im Drehbereich – beim Drehen auf der Stelle kann '
                      'der Kollisionsmonitor anhalten (kein Grund mehr, KONZEPT 10.21)', zeilen)
        b['scan'] = scan()
        _, zeilen = self.bewerte(b)
        self.assertFalse(any(z.startswith('Hinweis:') and 'Drehbereich' in z for z in zeilen))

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

    def test_wiederfinden_zuerst_und_nav2_als_folge(self):
        """K-6b2 (09.12.2026): Die Ursache stand nur in der Ausgabe des Starts.

        Der erste Grund nennt das Wiederfinden mit der letzten Ablehnung; Nav2
        steht als Folge da (bleibt ein Grund), mit der Zeile der Kostenkarte als
        Beleg.
        """
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                b = k6b2_beobachtung(antrieb)
                b['glaetter_protokoll'] = ausgabe_mit(K6B2_WIEDERFINDEN, costmap=True)
                bereit, zeilen = self.bewerte(b, antrieb)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + K6B2_GRUND + '; '),
                                zeilen[-1])
                self.assertIn(K6B2_NAV2 + K6B2_BELEG, zeilen[-1])
                self.assertNotIn('Nav2 nicht vollständig aktiv', zeilen[-1])
                self.assertNotIn('Wiederfinden nicht bestätigt', zeilen[-1])
                self.assertIn('Position für die App fehlt oder ist alt', zeilen[-1])
                self.assertIn(K6B2_ZEILE, zeilen)
                self.assertIn('Nav2: nicht aktiv: planner_server (keine Antwort), behavior_server '
                              '(inactive), bt_navigator (inactive), velocity_smoother (inactive) '
                              '– wartet auf das Wiederfinden', zeilen)
        # zuerst auch vor einem Grund, der früher geprüft wird (verlangter Modus)
        b = k6b2_beobachtung()
        b['glaetter_protokoll'] = ausgabe_mit(K6B2_WIEDERFINDEN)
        bereit, zeilen = self.bewerte(b, True)
        self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + K6B2_GRUND + '; '), zeilen[-1])
        self.assertIn('verlangt mit Antrieb, es läuft ohne Antrieb', zeilen[-1])
        # ohne die Zeile der Kostenkarte: Folge ohne Beleg
        self.assertIn(K6B2_NAV2, zeilen[-1])
        self.assertNotIn('Timed out', zeilen[-1])
        # Einzahl und die übrigen Arten der letzten Ablehnung
        for wiederfinden, anfang in (
                (dict(K6B2_WIEDERFINDEN, ablehnungen=1, versuche=1),
                 'Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 < 1,15, 1 '
                 'Ablehnung), Abgleich läuft noch (1 von 5 Versuchen) – kurz warten und noch '
                 'einmal prüfen; '),
                ({'ablehnungen': 2, 'versuche': 3, 'letztes': 'abgelehnt',
                  'art': 'Treffer widersprechen sich',
                  'beleg': 'zwei Treffer nacheinander an verschiedenen Stellen'},
                 'Wiederfinden: Treffer widersprechen sich (zuletzt zwei Treffer nacheinander an '
                 'verschiedenen Stellen, 2 Ablehnungen), der neue Treffer wartet auf einen '
                 'zweiten, Abgleich läuft noch (3 von 5 Versuchen) – kurz warten und noch einmal '
                 'prüfen; '),
                ({'ablehnungen': 5, 'versuche': 5, 'letztes': 'abgelehnt',
                  'art': 'Laserbild passt nicht genug zur Karte',
                  'beleg': 'Gesamtscore 0,41 < 0,85, Wandtrefferquote 0,50 < 0,85'},
                 'Wiederfinden: Laserbild passt nicht genug zur Karte (zuletzt Gesamtscore 0,41 '
                 '< 0,85, Wandtrefferquote 0,50 < 0,85, 5 Ablehnungen), Abgleich nach 5 von 5 '
                 'Versuchen aufgegeben – Start mit einem SIGINT beenden, Amadeus an eine Stelle '
                 'schieben, an der er sich schon wiedergefunden hat (etwa die Mitte des Raums), '
                 'neu starten; '),
                (dict(K6B2_WIEDERFINDEN, ablehnungen=1, versuche=2, letztes='treffer'),
                 'Wiederfinden: ein erster gültiger Vollscan-Treffer wartet auf einen zweiten, '
                 'Abgleich läuft noch (2 von 5 Versuchen) – kurz warten und noch einmal prüfen; '),
                ({'ablehnungen': 0, 'versuche': 0, 'letztes': 'angenommen', 'art': None,
                  'beleg': None},
                 'Wiederfinden nicht bestätigt (/localization/ready nicht frisch true; der '
                 'Vollscan-Treffer ist an AMCL übergeben, der Wächter bestätigt nicht); '),
                (rp._wiederfinden_leer(),
                 'Wiederfinden nicht bestätigt (/localization/ready nicht frisch true); ')):
            with self.subTest(wiederfinden=wiederfinden):
                b = k6b2_beobachtung()
                b['glaetter_protokoll'] = ausgabe_mit(wiederfinden)
                bereit, zeilen = self.bewerte(b, False)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + anfang), zeilen[-1])
                self.assertIn(K6B2_NAV2, zeilen[-1])
        # Ausgabe ohne Angaben, nicht lesbar oder kein Start: der allgemeine Grund, zuerst
        for protokoll in (copy.deepcopy(SAUBERE_AUSGABE), None,
                          {'starts': [], 'fehler': 'kein laufender Start der Raumfahrt gefunden'},
                          {'starts': [dict(ausgabe_mit(K6B2_WIEDERFINDEN)['starts'][0],
                                           fehler='nicht lesbar (PermissionError)')],
                           'fehler': None}):
            with self.subTest(protokoll=protokoll):
                b = k6b2_beobachtung()
                b['glaetter_protokoll'] = protokoll
                bereit, zeilen = self.bewerte(b, False)
                self.assertTrue(zeilen[-1].startswith(
                    'NICHT BEREIT: Wiederfinden nicht bestätigt (/localization/ready nicht frisch '
                    'true); '), zeilen[-1])
                self.assertIn(K6B2_NAV2, zeilen[-1])
                self.assertFalse(any(z.startswith('Wiederfinden laut') for z in zeilen))
        # Wiederfinden bestätigt: alte Ablehnungen in der Ausgabe zählen nicht
        b = gute_beobachtung()
        b['glaetter_protokoll'] = ausgabe_mit(K6B2_WIEDERFINDEN, costmap=True)
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])
        self.assertFalse(any('laut Ausgabe' in z for z in zeilen))
        # Nav2 nur als Folge, wenn planner_server und die danach eingeschalteten hängen
        for bestaetigt, zustaende, teil in (
                (True, {'planner_server': None},
                 'Nav2 nicht vollständig aktiv: planner_server (keine Antwort)'),
                (False, {'controller_server': 'inactive', 'planner_server': 'inactive'},
                 'Nav2 nicht vollständig aktiv: planner_server (inactive), controller_server '
                 '(inactive)'),
                (False, {'amcl': 'inactive', 'planner_server': None},
                 'Nav2 nicht vollständig aktiv: amcl (inactive), planner_server (keine Antwort)'),
                (False, {'bt_navigator': 'inactive'},
                 'Nav2 nicht vollständig aktiv: bt_navigator (inactive)')):
            with self.subTest(bestaetigt=bestaetigt, zustaende=zustaende):
                b = gute_beobachtung()
                b['glaetter_protokoll'] = ausgabe_mit(K6B2_WIEDERFINDEN, costmap=True)
                b['lok_bereit'] = bestaetigt
                b['lebenszyklus'].update(zustaende)
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertIn(teil, zeilen[-1])
                self.assertNotIn('Nav2 wartet', zeilen[-1])
                self.assertNotIn('Timed out', zeilen[-1])
                if not bestaetigt:
                    self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + K6B2_GRUND),
                                    zeilen[-1])

    RAT = ('Start mit einem SIGINT beenden, Amadeus an eine Stelle schieben, an der er sich '
           'schon wiedergefunden hat (etwa die Mitte des Raums), neu starten')

    def test_neustart_erst_wenn_der_abgleich_aufgegeben_hat(self):
        """K-6c (F1): global_scan_localizer versucht es bis zu 5-mal, mindestens 2 s auseinander.

        Nach einer einzelnen Ablehnung ist ein Neustart verfrüht; geraten wird er
        erst nach dem fünften Versuch. Nach einem Widerspruch wartet der neue
        Treffer wie ein erster. Scheitert der Abgleich an TF oder Karte, hilft
        Schieben nicht: Der Grund nennt die Ursache. Ein Grund bleibt es immer.
        """
        self.assertEqual(rp.VOLLSCAN_VERSUCHE, 5)
        stelle = {'letztes': 'abgelehnt', 'art': 'Stelle nicht eindeutig',
                  'beleg': 'Bestenabstand 1,13 < 1,15'}
        widerspruch = {'letztes': 'abgelehnt', 'art': 'Treffer widersprechen sich',
                       'beleg': 'zwei Treffer nacheinander an verschiedenen Stellen'}
        tf = {'letztes': 'abgelehnt', 'art': 'Vollscan-Abgleich fehlgeschlagen',
              'beleg': rp.BELEG_TF}
        karte = {'letztes': 'abgelehnt', 'art': 'Vollscan-Abgleich fehlgeschlagen',
                 'beleg': rp.BELEG_KARTE}
        punkte = {'letztes': 'abgelehnt', 'art': 'Vollscan-Abgleich fehlgeschlagen',
                  'beleg': 'zu wenige Laserpunkte (12 statt mindestens 400)'}
        faelle = []
        for v in (1, 2, 3, 4):
            faelle.append((dict(stelle, ablehnungen=v, versuche=v),
                           'Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 < '
                           f'1,15, {v} Ablehnung{"" if v == 1 else "en"}), Abgleich läuft noch '
                           f'({v} von 5 Versuchen) – kurz warten und noch einmal prüfen'))
        faelle += [
            (dict(stelle, ablehnungen=5, versuche=5), K6B2_GRUND),
            (dict(stelle, ablehnungen=4, versuche=6),
             'Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 < 1,15, 4 '
             'Ablehnungen), Abgleich nach 6 von 5 Versuchen aufgegeben – ' + self.RAT),
            # Widerspruch: der neue Treffer ist der Kandidat
            (dict(widerspruch, ablehnungen=1, versuche=2),
             'Wiederfinden: Treffer widersprechen sich (zuletzt zwei Treffer nacheinander an '
             'verschiedenen Stellen, 1 Ablehnung), der neue Treffer wartet auf einen zweiten, '
             'Abgleich läuft noch (2 von 5 Versuchen) – kurz warten und noch einmal prüfen'),
            (dict(widerspruch, ablehnungen=4, versuche=5),
             'Wiederfinden: Treffer widersprechen sich (zuletzt zwei Treffer nacheinander an '
             'verschiedenen Stellen, 4 Ablehnungen), der neue Treffer blieb ohne Bestätigung, '
             'Abgleich nach 5 von 5 Versuchen aufgegeben – ' + self.RAT),
            # erster Treffer
            ({'ablehnungen': 0, 'versuche': 1, 'letztes': 'treffer', 'art': None,
              'beleg': None},
             'Wiederfinden: ein erster gültiger Vollscan-Treffer wartet auf einen zweiten, '
             'Abgleich läuft noch (1 von 5 Versuchen) – kurz warten und noch einmal prüfen'),
            (dict(stelle, ablehnungen=4, versuche=5, letztes='treffer'),
             'Wiederfinden: ein erster gültiger Vollscan-Treffer blieb ohne Bestätigung, '
             'Abgleich nach 5 von 5 Versuchen aufgegeben – ' + self.RAT),
            # TF und Karte: nie schieben, die Ursache nennen
            (dict(tf, ablehnungen=2, versuche=2),
             'Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt TF-Fehler: Lage des Lasers '
             'zu base_link fehlt, 2 Ablehnungen), Abgleich läuft noch (2 von 5 Versuchen) – TF '
             'des Lasers prüfen (base_link → Laser, Laserstart), kurz warten und noch einmal '
             'prüfen'),
            (dict(tf, ablehnungen=5, versuche=5),
             'Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt TF-Fehler: Lage des Lasers '
             'zu base_link fehlt, 5 Ablehnungen), Abgleich nach 5 von 5 Versuchen aufgegeben – '
             'TF des Lasers prüfen (base_link → Laser, Laserstart), dann Start mit einem SIGINT '
             'beenden und neu starten'),
            (dict(karte, ablehnungen=1, versuche=1),
             'Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt keine brauchbare Karte im '
             'Abgleich, 1 Ablehnung), Abgleich läuft noch (1 von 5 Versuchen) – Karte prüfen '
             '(/map vom Kartenserver, gewählte Fassung), kurz warten und noch einmal prüfen'),
            (dict(karte, ablehnungen=5, versuche=5),
             'Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt keine brauchbare Karte im '
             'Abgleich, 5 Ablehnungen), Abgleich nach 5 von 5 Versuchen aufgegeben – Karte '
             'prüfen (/map vom Kartenserver, gewählte Fassung), dann Start mit einem SIGINT '
             'beenden und neu starten'),
            # zu wenige Laserpunkte: wie eine Ablehnung (schieben kann helfen)
            (dict(punkte, ablehnungen=3, versuche=3),
             'Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt zu wenige Laserpunkte (12 '
             'statt mindestens 400), 3 Ablehnungen), Abgleich läuft noch (3 von 5 Versuchen) – '
             'kurz warten und noch einmal prüfen'),
            (dict(punkte, ablehnungen=5, versuche=5),
             'Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt zu wenige Laserpunkte (12 '
             'statt mindestens 400), 5 Ablehnungen), Abgleich nach 5 von 5 Versuchen aufgegeben '
             '– ' + self.RAT),
        ]
        for wiederfinden, grund in faelle:
            for antrieb in (False, True):
                with self.subTest(wiederfinden=wiederfinden, antrieb=antrieb):
                    b = k6b2_beobachtung(antrieb)
                    b['glaetter_protokoll'] = ausgabe_mit(wiederfinden)
                    bereit, zeilen = self.bewerte(b, antrieb)
                    self.assertFalse(bereit)
                    self.assertTrue(zeilen[-1].startswith(f'NICHT BEREIT: {grund}; '),
                                    zeilen[-1])
                    aufgegeben = wiederfinden['versuche'] >= 5
                    ursache = wiederfinden['beleg'] in (rp.BELEG_TF, rp.BELEG_KARTE)
                    self.assertEqual('schieben' in zeilen[-1], aufgegeben and not ursache,
                                     zeilen[-1])
                    self.assertEqual('Abgleich läuft noch' in zeilen[-1], not aufgegeben)
                    self.assertIn(K6B2_NAV2, zeilen[-1])
        # Zeile zum Wiederfinden: Ablehnungen und Versuche
        b = k6b2_beobachtung()
        b['glaetter_protokoll'] = ausgabe_mit(dict(stelle, ablehnungen=2, versuche=2))
        self.assertIn('Wiederfinden laut Ausgabe des Starts: 2 Ablehnungen des '
                      'Vollscan-Abgleichs seit dem Start, zuletzt Stelle nicht eindeutig '
                      '(Bestenabstand 1,13 < 1,15); Abgleich läuft noch (2 von 5 Versuchen)',
                      self.bewerte(b)[1])
        b['glaetter_protokoll'] = ausgabe_mit({'ablehnungen': 1, 'versuche': 2,
                                               'letztes': 'treffer', 'art': 'x', 'beleg': 'y'})
        self.assertIn('Wiederfinden laut Ausgabe des Starts: ein erster gültiger '
                      'Vollscan-Treffer wartet auf einen zweiten (1 Ablehnung davor); Abgleich '
                      'läuft noch (2 von 5 Versuchen)', self.bewerte(b)[1])
        b['glaetter_protokoll'] = ausgabe_mit({'ablehnungen': 4, 'versuche': 5,
                                               'letztes': 'treffer', 'art': 'x', 'beleg': 'y'})
        self.assertIn('Wiederfinden laut Ausgabe des Starts: ein erster gültiger '
                      'Vollscan-Treffer blieb ohne Bestätigung (4 Ablehnungen davor); Abgleich '
                      'nach 5 von 5 Versuchen aufgegeben', self.bewerte(b)[1])

    def test_nav2_als_folge_nur_wenn_planner_server_haengt(self):
        """K-6c (F2): Antwortet planner_server „inactive“ (ohne die Zeile der Kostenkarte),
        hängt er nicht im Einschalten: Nav2 nicht vollständig aktiv, nicht „wartet auf das
        Wiederfinden“. Keine Antwort oder die Zeile der Kostenkarte: Folge."""
        inaktiv = ('planner_server (inactive), behavior_server (inactive), bt_navigator '
                   '(inactive), velocity_smoother (inactive)')
        for planner, costmap, folge in ((None, False, True), (None, True, True),
                                        ('inactive', True, True), ('inactive', False, False),
                                        ('unconfigured', False, False)):
            with self.subTest(planner=planner, costmap=costmap):
                b = k6b2_beobachtung()
                b['lebenszyklus']['planner_server'] = planner
                b['glaetter_protokoll'] = ausgabe_mit(K6B2_WIEDERFINDEN, costmap=costmap)
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + K6B2_GRUND),
                                zeilen[-1])
                teil = (K6B2_NAV2 if planner is None
                        else K6B2_NAV2.replace('(keine Antwort)', f'({planner})'))
                if folge:
                    self.assertIn(teil + (K6B2_BELEG if costmap else ''), zeilen[-1])
                    self.assertNotIn('Nav2 nicht vollständig aktiv', zeilen[-1])
                else:
                    self.assertIn('Nav2 nicht vollständig aktiv: '
                                  + inaktiv.replace('inactive), behavior',
                                                    f'{planner}), behavior'), zeilen[-1])
                    self.assertNotIn('Nav2 wartet', zeilen[-1])
                    self.assertIn('Nav2: nicht aktiv: ' + inaktiv.replace(
                        'inactive), behavior', f'{planner}), behavior'), zeilen)

    def test_simulationszeit_je_knoten(self):
        """K-6c: use_sim_time true an einem Knoten der Kette ist ein Grund (am Roboter keine
        /clock: Fristen liefen nie ab); nicht deklariert ist zulässig, keine Antwort nicht."""
        self.assertEqual(rp.SIMZEIT_KNOTEN, ('velocity_smoother', 'collision_monitor',
                                             'cmd_vel_mission_gate', 'controller_server'))
        bereit, zeilen = self.bewerte(gute_beobachtung())
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Simulationszeit (use_sim_time): aus bei velocity_smoother, '
                      'collision_monitor, cmd_vel_mission_gate, controller_server', zeilen)
        for knoten in rp.SIMZEIT_KNOTEN:
            for antrieb in (False, True):
                with self.subTest(knoten=knoten, antrieb=antrieb):
                    b = gute_beobachtung(antrieb)
                    b['simzeit'][knoten] = True
                    bereit, zeilen = self.bewerte(b, antrieb)
                    self.assertFalse(bereit)
                    self.assertIn(f'{knoten} mit Simulationszeit (use_sim_time true) – am Roboter '
                                  'sendet niemand /clock, die Uhr stünde und Befehlsfristen '
                                  'liefen nie ab; Start mit einem SIGINT beenden und ohne '
                                  'Zusatzparameter neu starten', zeilen[-1])
                    zeile = next(z for z in zeilen if z.startswith('Simulationszeit'))
                    self.assertIn(f'AN bei {knoten}', zeile)
        b = gute_beobachtung()
        b['simzeit'].update(velocity_smoother=True, controller_server=True)
        self.assertIn('velocity_smoother, controller_server mit Simulationszeit',
                      self.bewerte(b)[1][-1])
        # nicht deklariert: zulässig und gemeldet
        b = gute_beobachtung()
        b['simzeit'] = {k: rp.NICHT_DEKLARIERT for k in rp.SIMZEIT_KNOTEN}
        bereit, zeilen = self.bewerte(b)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Simulationszeit (use_sim_time): nicht deklariert bei velocity_smoother, '
                      'collision_monitor, cmd_vel_mission_gate, controller_server', zeilen)
        # keine Antwort, fehlend oder ein unerwarteter Wert: Grund (fail closed)
        alle = ('use_sim_time nicht lesbar: velocity_smoother (keine Antwort), collision_monitor '
                '(keine Antwort), cmd_vel_mission_gate (keine Antwort), controller_server (keine '
                'Antwort)')
        for simzeit, teil in (
                ({}, alle), (None, alle), ('kaputt', alle),
                (dict.fromkeys(rp.SIMZEIT_KNOTEN, False) | {'controller_server': 'true'},
                 "use_sim_time nicht lesbar: controller_server ('true')"),
                (dict.fromkeys(rp.SIMZEIT_KNOTEN, False) | {'collision_monitor': 1},
                 'use_sim_time nicht lesbar: collision_monitor (1)'),
                (dict.fromkeys(rp.SIMZEIT_KNOTEN, False) | {'cmd_vel_mission_gate': None},
                 'use_sim_time nicht lesbar: cmd_vel_mission_gate (keine Antwort)')):
            with self.subTest(simzeit=simzeit):
                b = gute_beobachtung()
                b['simzeit'] = simzeit
                bereit, zeilen = self.bewerte(b)
                self.assertFalse(bereit)
                self.assertIn(teil, zeilen[-1])
        b = gute_beobachtung()
        del b['simzeit']
        self.assertIn(alle, self.bewerte(b)[1][-1])

    def test_simulationszeit_aus_der_antwort(self):
        """get_parameters für use_sim_time: rclcpp leer, rclpy ohne Typ, wenn nicht deklariert."""
        def antwort(*werte):
            return SimpleNamespace(values=list(werte))
        aus = SimpleNamespace(type=1, bool_value=False)
        an = SimpleNamespace(type=1, bool_value=True)
        ohne_typ = SimpleNamespace(type=0)
        text = SimpleNamespace(type=4, string_value='true')
        gelistet = {'use_sim_time'}
        for antwort_, deklariert, erwartet in (
                (antwort(aus), gelistet, False),
                (antwort(an), gelistet, True),
                (antwort(an), None, True),
                (antwort(), set(), rp.NICHT_DEKLARIERT),            # rclcpp, nicht deklariert
                (antwort(ohne_typ), set(), rp.NICHT_DEKLARIERT),    # rclpy, nicht deklariert
                (antwort(), gelistet, None),                        # deklariert, aber leer
                (antwort(ohne_typ), gelistet, None),
                (antwort(), None, None),                            # list_parameters schwieg
                (None, set(), None),                                # keine Antwort
                (antwort(aus, aus), gelistet, None),
                (antwort(text), gelistet, 'true')):
            with self.subTest(antwort=antwort_, deklariert=deklariert):
                wert = rp.simzeit_auswerten(antwort_, deklariert)
                if erwartet is rp.NICHT_DEKLARIERT or erwartet is None:
                    self.assertIs(wert, erwartet)
                else:
                    self.assertEqual(wert, erwartet)
                    self.assertIs(type(wert), type(erwartet))


# ---------------------------------------------------------------------------
#  Vor dem Start: Prozesse, Geräte, Auftrag, Terminal, Netz
# ---------------------------------------------------------------------------

def bestaetigt(beschleunigen=100, bremsen=100):
    """Letzte Meldung des Antriebs „Anfahrverhalten bestaetigt“ (anfahr_ereignis)."""
    return {'art': 'bestaetigt', 'beschleunigen_ms': beschleunigen, 'bremsen_ms': bremsen}


NICHT_BESTAETIGT = {'art': 'nicht_bestaetigt', 'motor': '2', 'register': '0x001E'}


class AnfahrverhaltenTest(unittest.TestCase):
    """K-6c (10.12.2026): Mit Antrieb nur mit 100 ms Anfahrzeit (AT-1b, AT-2).

    Die erste Raumfahrt mit Antrieb kroch (1,79 m in 169 s), weil der Start ohne
    hwt601_accel_ms:=100 lief und base_hardware „Beschleunigen 2000 ms“ meldete. Mit
    Antrieb verlangt --zustand darum als letzte Meldung seit dem Start „Anfahrverhalten
    bestaetigt: Beschleunigen 100 ms, Bremsen höchstens 100 ms“; ohne Antrieb nur eine Zeile.
    """

    GRUND_2000 = ('Anfahrzeit des Antriebs 2000 ms statt 100 ms – der Antrieb folgt Nav2 dann '
                  'nur zu 11–22 % (AT-1b); Start mit einem SIGINT beenden und mit '
                  'start_raumfahrt.sh neu starten')
    ZEILE_2000 = ('Anfahrverhalten des Antriebs: Beschleunigen 2000 ms, Bremsen 100 ms – NICHT wie '
                  'für Raumfahrten vorgesehen (Beschleunigen 100 ms, Bremsen höchstens 100 ms)')
    GRUND_FEHLT = ('Anfahrverhalten des Antriebs nicht bestätigt (seit dem Start keine Zeile '
                   '„Anfahrverhalten bestaetigt: Beschleunigen … ms, Bremsen … ms“ von '
                   'base_hardware in der Ausgabe des Starts; verlangt Beschleunigen 100 ms, '
                   'Bremsen höchstens 100 ms) – base_hardware startet 24 s nach dem Start: kurz '
                   'warten und noch einmal prüfen, sonst Start mit einem SIGINT beenden und mit '
                   'start_raumfahrt.sh neu starten')
    GRUND_FEHLER = ('Anfahrverhalten des Antriebs nicht bestätigt (zuletzt „Anfahrparameter Motor '
                    '2, Reg 0x001E nicht bestaetigt“ in der Ausgabe des Starts) – RS485 und '
                    'Antrieb prüfen, dann Start mit einem SIGINT beenden und mit '
                    'start_raumfahrt.sh neu starten')
    OHNE = 'Anfahrverhalten des Antriebs: ohne Antrieb nicht geprüft (base_hardware läuft nicht)'

    @staticmethod
    def mit(letztes, nicht_bestaetigt=0, antrieb=True):
        b = gute_beobachtung(antrieb)
        b['glaetter_protokoll']['starts'][0]['anfahren'] = {
            'letztes': copy.deepcopy(letztes), 'nicht_bestaetigt': nicht_bestaetigt}
        return b

    def bewerte(self, b, erwartet):
        bereit, zeilen = rp.bewerte_zustand(b, erwartet)
        ohne_koordinaten(self, '\n'.join(zeilen))
        return bereit, zeilen

    def test_zeilen_des_antriebs_lesen(self):
        self.assertEqual(rp.anfahr_ereignis(ANFAHR_ZEILE), bestaetigt(100, 100))
        self.assertEqual(rp.anfahr_ereignis(anfahr_zeile(2000)), bestaetigt(2000, 100))
        self.assertEqual(rp.anfahr_ereignis(ANFAHR_FEHLER_ZEILE), NICHT_BESTAETIGT)
        for zeile in ('[base_hardware-5] [INFO] [1.0] [base_hardware]: Anfahrverhalten '
                      'bestaetigt: Beschleunigen schnell, Bremsen 400 ms',
                      'Anfahrverhalten bestaetigt: Beschleunigen -100 ms, Bremsen 400 ms'):
            with self.subTest(zeile=zeile):
                self.assertEqual(rp.anfahr_ereignis(zeile), {'art': 'unlesbar'})
        for zeile in ('[base_hardware-5] [WARN] [1.0] [base_hardware]: RS485 verbunden auf '
                      '/dev/ttyUSB_BASE @ 115200; Fahrfreigabe erst nach bestaetigtem Stop, '
                      'Rampen und Feedback.', HUMBLE_WARNUNG, ''):
            with self.subTest(zeile=zeile):
                self.assertIsNone(rp.anfahr_ereignis(zeile))

    def test_100_ms_und_bremsen_bis_100_ms_ist_bereit(self):
        """Seit K-6j bremst die Raumfahrt mit 100 ms; 400 ms (Release davor) sperrt."""
        bereit, zeilen = self.bewerte(self.mit(bestaetigt(100, 400)), True)
        self.assertFalse(bereit)
        self.assertIn('Bremszeit des Antriebs 400 ms statt höchstens 100 ms', zeilen[-1])
        self.assertIn('Arbeitskopie vor K-6j? Stand holen und neu bauen', zeilen[-1])
        for bremsen in (100, 60):
            with self.subTest(bremsen=bremsen):
                b = self.mit(bestaetigt(100, bremsen))
                for erwartet in (True, None):             # verlangt oder laut Netz
                    bereit, zeilen = self.bewerte(b, erwartet)
                    self.assertTrue(bereit, zeilen[-1])
                    self.assertEqual(zeilen[-1], 'BEREIT (mit Antrieb)')
                    self.assertIn(f'Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen '
                                  f'{bremsen} ms – wie für Raumfahrten vorgesehen', zeilen)

    def test_2000_ms_wie_am_10_12_ist_nicht_bereit(self):
        b = self.mit(bestaetigt(2000, 100))
        for erwartet in (True, None):
            with self.subTest(erwartet=erwartet):
                bereit, zeilen = self.bewerte(b, erwartet)
                self.assertFalse(bereit)
                self.assertEqual(zeilen[-1], 'NICHT BEREIT: ' + self.GRUND_2000)
                self.assertIn(self.ZEILE_2000, zeilen)

    def test_andere_werte_sind_nicht_bereit(self):
        neu = 'Start mit einem SIGINT beenden und mit start_raumfahrt.sh neu starten'
        for meldung, gruende in (
                (bestaetigt(500, 100),
                 ['Anfahrzeit des Antriebs 500 ms statt 100 ms – der Antrieb folgt Nav2 dann nur '
                  f'zum Teil (mit 2000 ms nur zu 11–22 %, AT-1b); {neu}']),
                (bestaetigt(101, 100),
                 ['Anfahrzeit des Antriebs 101 ms statt 100 ms – der Antrieb folgt Nav2 dann nur '
                  f'zum Teil (mit 2000 ms nur zu 11–22 %, AT-1b); {neu}']),
                (bestaetigt(50, 100),
                 ['Anfahrzeit des Antriebs 50 ms statt 100 ms – nicht die für Raumfahrten '
                  f'vorgesehene Anfahrzeit (Entscheidung 15.11.2026); {neu}']),
                (bestaetigt(100, 101),
                 ['Bremszeit des Antriebs 101 ms statt höchstens 100 ms – die Räder folgen dann '
                  'träge, und Amadeus dreht über die Wegrichtung hinaus (K-6i); '
                  'Arbeitskopie vor K-6j? Stand holen und neu bauen '
                  f'(raumfahrt_basis.launch.py, BREMSEN_MS), dann {neu}']),
                (bestaetigt(2000, 800),
                 [self.GRUND_2000,
                  'Bremszeit des Antriebs 800 ms statt höchstens 100 ms – die Räder folgen dann '
                  'träge, und Amadeus dreht über die Wegrichtung hinaus (K-6i); '
                  'Arbeitskopie vor K-6j? Stand holen und neu bauen '
                  f'(raumfahrt_basis.launch.py, BREMSEN_MS), dann {neu}']),
                ({'art': 'unlesbar'},
                 ['Anfahrverhalten des Antriebs nicht lesbar (Zeile „Anfahrverhalten bestaetigt“ '
                  'ohne Beschleunigen und Bremsen in ms; verlangt Beschleunigen 100 ms, Bremsen '
                  'höchstens 100 ms) – Stand von base_hardware und von raumfahrt_pruefen.py '
                  'prüfen'])):
            with self.subTest(meldung=meldung):
                bereit, zeilen = self.bewerte(self.mit(meldung), True)
                self.assertFalse(bereit)
                self.assertEqual(zeilen[-1], 'NICHT BEREIT: ' + '; '.join(gruende))

    def test_fehlende_zeile_mit_antrieb_ist_nicht_bereit(self):
        b = self.mit(None)
        bereit, zeilen = self.bewerte(b, True)
        self.assertFalse(bereit)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: ' + self.GRUND_FEHLT)
        self.assertIn('Anfahrverhalten des Antriebs: seit dem Start nicht bestätigt (keine Zeile '
                      '„Anfahrverhalten bestaetigt“ von base_hardware in der Ausgabe des Starts)',
                      zeilen)
        # eine Ausgabe ohne Angabe zum Antrieb (älteres start_ausgabe) zählt wie keine Zeile
        del b['glaetter_protokoll']['starts'][0]['anfahren']
        self.assertEqual(self.bewerte(b, True)[1][-1], 'NICHT BEREIT: ' + self.GRUND_FEHLT)
        self.assertEqual(self.bewerte(b, None)[1][-1], 'NICHT BEREIT: ' + self.GRUND_FEHLT)

    def test_zuletzt_nicht_bestaetigt_ist_nicht_bereit(self):
        bereit, zeilen = self.bewerte(self.mit(NICHT_BESTAETIGT, nicht_bestaetigt=1), True)
        self.assertFalse(bereit)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: ' + self.GRUND_FEHLER)
        self.assertIn('Anfahrverhalten des Antriebs: zuletzt nicht bestätigt („Anfahrparameter '
                      'Motor 2, Reg 0x001E nicht bestaetigt“)', zeilen)
        # danach beim Neuaufbau der Verbindung bestätigt: die letzte Meldung gilt
        bereit, zeilen = self.bewerte(self.mit(bestaetigt(), nicht_bestaetigt=2), True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen 100 ms – wie '
                      'für Raumfahrten vorgesehen (seit dem Start 2-mal „Anfahrparameter … nicht '
                      'bestaetigt“, danach bestätigt)', zeilen)

    def test_ausgabe_nicht_lesbar_mit_antrieb_ein_grund(self):
        for protokoll, warum in (
                ({'starts': [], 'fehler': 'kein laufender Start der Raumfahrt gefunden (ros2 '
                                          'launch … raumfahrt.launch.py)'},
                 'kein laufender Start der Raumfahrt gefunden (ros2 launch … '
                 'raumfahrt.launch.py)'),
                ({'starts': [dict(SAUBERE_AUSGABE['starts'][0], datei='/dev/pts/3',
                                  anfahren=copy.deepcopy(ANFAHREN_OK),
                                  fehler='die Ausgabe des Starts (PID 4321) geht nicht in eine '
                                         'Datei (/dev/pts/3; mit --log DATEI starten)')],
                  'fehler': None},
                 'die Ausgabe des Starts (PID 4321) geht nicht in eine Datei (/dev/pts/3; mit '
                 '--log DATEI starten)'),
                ({'starts': [], 'fehler': None}, 'kein laufender Start der Raumfahrt gefunden'),
                (None, 'nicht gelesen')):
            with self.subTest(warum=warum):
                b = gute_beobachtung(True)
                b['glaetter_protokoll'] = protokoll
                bereit, zeilen = self.bewerte(b, True)
                self.assertFalse(bereit)
                self.assertIn('Anfahrverhalten des Antriebs nicht prüfbar, die Ausgabe des Starts '
                              f'ist nicht lesbar ({warum}) – ob der Antrieb mit 100 ms '
                              'Anfahrzeit läuft, ist nicht nachweisbar; mit Antrieb nur mit '
                              'lesbarer Ausgabe (start_raumfahrt.sh --log DATEI)', zeilen[-1])
                self.assertIn(f'Anfahrverhalten des Antriebs: nicht prüfbar ({warum})', zeilen)

    def test_ohne_antrieb_nur_eine_zeile_nie_ein_grund(self):
        for letztes in (None, bestaetigt(2000, 800), NICHT_BESTAETIGT, {'art': 'unlesbar'},
                        bestaetigt()):
            for erwartet in (False, None):
                with self.subTest(letztes=letztes, erwartet=erwartet):
                    bereit, zeilen = self.bewerte(self.mit(letztes, 1, antrieb=False), erwartet)
                    self.assertTrue(bereit, zeilen[-1])
                    self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)')
                    self.assertIn(self.OHNE, zeilen)
                    self.assertEqual([z for z in zeilen if 'Anfahr' in z], [self.OHNE])
        # Ausgabe nicht lesbar: nur der Hinweis zum Glätter, keiner zum Antrieb
        b = gute_beobachtung(False)
        b['glaetter_protokoll'] = None
        bereit, zeilen = self.bewerte(b, False)
        self.assertTrue(bereit, zeilen[-1])
        self.assertEqual([z for z in zeilen if 'Anfahr' in z], [self.OHNE])
        self.assertTrue(zeilen[-2].startswith('HINWEIS: Ausgabe des Starts nicht prüfbar'))

    def test_base_hardware_im_netz_wird_immer_geprueft(self):
        """Auch wenn der Modus unklar ist (Antrieb und Leser laufen beide) oder ohne Antrieb
        verlangt war: läuft base_hardware, gilt die Anfahrzeit."""
        b = self.mit(bestaetigt(2000, 100), antrieb=False)
        b['knoten'].append(rp.ANTRIEB_KNOTEN)
        bereit, zeilen = self.bewerte(b, None)
        self.assertFalse(bereit)
        self.assertIn('Antrieb und Leser der Radsensoren laufen beide', zeilen[-1])
        self.assertIn(self.GRUND_2000, zeilen[-1])
        self.assertIn(self.ZEILE_2000, zeilen)
        bereit, zeilen = self.bewerte(self.mit(bestaetigt(2000, 100)), False)
        self.assertFalse(bereit)
        self.assertIn('verlangt ohne Antrieb, es läuft mit Antrieb', zeilen[-1])
        self.assertIn(self.GRUND_2000, zeilen[-1])

    def test_zwei_starts_jeder_zaehlt(self):
        b = self.mit(bestaetigt())
        b['glaetter_protokoll']['starts'].append(
            dict(copy.deepcopy(SAUBERE_AUSGABE['starts'][0]), pid='4322',
                 anfahren={'letztes': bestaetigt(2000, 100), 'nicht_bestaetigt': 0}))
        bereit, zeilen = self.bewerte(b, True)
        self.assertFalse(bereit)
        self.assertIn(self.GRUND_2000, zeilen[-1])
        self.assertIn('Anfahrverhalten des Antriebs: Start PID 4321: Beschleunigen 100 ms, '
                      'Bremsen 100 ms – wie für Raumfahrten vorgesehen', zeilen)
        self.assertIn('Anfahrverhalten des Antriebs: Start PID 4322: Beschleunigen 2000 ms, '
                      'Bremsen 100 ms – NICHT wie für Raumfahrten vorgesehen (Beschleunigen 100 '
                      'ms, Bremsen höchstens 100 ms)', zeilen)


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
                                f'Raumfahrt im Labor {freigabe()}\n\nText\n')

    def tearDown(self):
        self._tmp.cleanup()

    def prozess(self, pid, *argv, ppid=1, offen=(), terminal=0, sigign='0000000000000000',
                gruppe=None, vordergrund=-1, ausgabe=None):
        """/proc/PID gespielt; stat: Zustand PPid PGrp Sitzung tty_nr tpgid …

        ``ausgabe``: Ziel von Kanal 1 (fd/1), wie /proc es als Verweis zeigt.
        """
        ordner = self.proc / str(pid)
        (ordner / 'fd').mkdir(parents=True, exist_ok=True)
        if ausgabe is not None:
            kanal = ordner / 'fd' / '1'
            if kanal.is_symlink():
                kanal.unlink()
            kanal.symlink_to(ausgabe)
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
                              rp.RAUMBEFEHL: ([], []), rp.ZIELTHEMA: ([], []),
                              rp.STARTLAGE: ([], [])},
                'knoten': ['rviz', '_ros2cli_daemon_0_x', '_ros2cli_9'],
                'knoten_angaben': {'_ros2cli_daemon_0_x': dict(NUR_LESEN),
                                   '_ros2cli_9': dict(NUR_LESEN)},
                'aktionskunden': keine_aktionskunden()}

    def vor_start(self, antrieb=False, graph=None, finder=lambda paket: '/opt/ros/x',
                  start_pid=400, heute=HEUTE):
        return rp.vor_start(antrieb, proc=self.proc, pid=500, geraete=self.geraete,
                            finder=finder, graph=graph or self.ruhiges_netz,
                            auftrag=self.auftrag, start_pid=start_pid, sekunden=0.1,
                            heute=heute)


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


class AusgabeDesStartsTest(VorStartGrundlage):
    """Runde 3 (F0): --zustand liest die Ausgabe des laufenden Starts (gespieltes /proc).

    Nav2 Humble 1.1.20 lehnt einen negativen max_accel- oder positiven
    max_decel-Wert ab, übernimmt ihn aber intern; get_parameters zeigt weiter
    den alten. Nur die Warnung in der Ausgabe des Starts verrät es.
    """

    START = ('/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
             '/w/src/robot_bringup/launch/raumfahrt.launch.py', 'karte:=/k/map.yaml',
             'antrieb:=true', 'stillstand_bestaetigt:=true')

    def start_mit_ausgabe(self, text, pid=800, argv=None):
        datei = self.tmp / f'raumfahrt_{pid}.log'
        datei.write_text(text, encoding='utf-8')
        self.prozess(pid, *(argv or self.START), ppid=1, ausgabe=datei)
        return datei

    def test_start_erkannt_wie_start_raumfahrt_sh_ihn_startet(self):
        ja = (self.START,
              ('/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch', 'robot_bringup',
               'raumfahrt.launch.py', 'antrieb:=false'),
              ('/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch', '-n',
               '/w/src/robot_bringup/launch/raumfahrt.launch.py'),
              ('/bin/bash', '/tmp/x/bin/ros2', 'launch', '/tmp/x/raumfahrt.launch.py', 'a:=b'),
              ('ros2', 'launch', 'raumfahrt.launch.py'))
        nein = (('/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                 '/w/src/robot_bringup/launch/raumfahrt_kern.launch.py'),
                ('/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch', 'robot_bringup',
                 'app_betrieb.launch.py', 'x:=raumfahrt.launch.py'),
                ('/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'run', 'robot_bringup',
                 'raumfahrt.launch.py'),
                ('bash', '-c', 'ros2 launch raumfahrt.launch.py'),
                ('bash', '/w/tools/kartierung/start_raumfahrt.sh', '--steht-still'),
                ('/usr/bin/python3', '-c', 'import launch',
                 '/w/src/robot_bringup/launch/raumfahrt.launch.py'),
                ('/usr/bin/python3', '/w/tools/kartierung/raumfahrt_pruefen.py', '--zustand'),
                ())
        for argv in ja:
            self.assertTrue(rp.ist_raumfahrt_start(argv), argv)
        for argv in nein:
            self.assertFalse(rp.ist_raumfahrt_start(argv), argv)
        # die eigenen Prozesse (Werkzeug, Startskript, Shell) sind keine Starts
        self.assertEqual(rp.raumfahrt_starts(self.proc), ([], None))
        self.start_mit_ausgabe('')
        self.prozess(801, '/usr/bin/python3', '/opt/ros/humble/bin/ros2', 'launch',
                     '/w/src/robot_bringup/launch/raumfahrt_kern.launch.py')
        self.assertEqual(rp.raumfahrt_starts(self.proc), (['800'], None))
        self.assertEqual(rp.raumfahrt_starts(self.tmp / 'gibtsnicht'),
                         ([], f'{self.tmp / "gibtsnicht"} nicht lesbar'))

    def test_findet_die_warnungen_des_glaetters(self):
        datei = self.start_mit_ausgabe(
            '[INFO] [launch]: All log files can be found below /home/x/.ros/log/1\n'
            '[velocity_smoother-12] [INFO] [1765200000.1] [velocity_smoother]: Activating\n'
            + HUMBLE_WARNUNG + '\n' + HUMBLE_WARNUNG + '\n'
            '[velocity_smoother-12] [WARN] [1765200001.2] [velocity_smoother]: Negative values '
            'set of acceleration! These should be positive to speed up!\n'
            '[velocity_smoother-12] [WARN] [1765200002.3] [velocity_smoother]: Invalid size of '
            'parameter max_accel. Must be size 3\n'
            '[velocity_smoother-12] [WARN] [1765200003.4] [velocity_smoother]: Invalid '
            'feedback_type, options are OPEN_LOOP and CLOSED_LOOP.\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc), {'starts': [{
            'pid': '800', 'datei': str(datei),
            'uebernommen': [rp.GLAETTER_UEBERNOMMEN[1], rp.GLAETTER_UEBERNOMMEN[0]],
            'abgelehnt': ['Invalid size of parameter max_accel. Must be size 3',
                          'Invalid feedback_type, options are OPEN_LOOP and CLOSED_LOOP.'],
            'wiederfinden': {'ablehnungen': 0, 'versuche': 0, 'letztes': None, 'art': None,
                             'beleg': None},
            'costmap_wartet': False, 'anfahren': {'letztes': None, 'nicht_bestaetigt': 0},
            'waechter': WAECHTER_NULL, 'fehler': None}], 'fehler': None})
        # genau die Texte aus Nav2 Humble 1.1.20 (velocity_smoother.cpp)
        self.assertEqual(rp.GLAETTER_UEBERNOMMEN, (
            'Negative values set of acceleration! These should be positive to speed up!',
            'Positive values set of deceleration! These should be negative to slow down!'))
        # ohne Warnung: nichts gefunden, kein Fehler
        datei.write_text('[INFO] [launch]: ok\n[velocity_smoother-12] [WARN] [1.0] '
                         '[velocity_smoother]: Velocity message contains NaNs\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc)['starts'][0],
                         {'pid': '800', 'datei': str(datei), 'uebernommen': [], 'abgelehnt': [],
                          'wiederfinden': {'ablehnungen': 0, 'versuche': 0, 'letztes': None,
                                           'art': None, 'beleg': None},
                          'costmap_wartet': False,
                          'anfahren': {'letztes': None, 'nicht_bestaetigt': 0},
                          'waechter': WAECHTER_NULL, 'fehler': None})

    def test_nur_die_ausgabe_seit_dem_start(self):
        """Ohne --log steht davor, was das Skript ausgab (und in einer angehängten Datei ein
        früherer Lauf); gezählt wird erst nach der letzten Zeile „PID <pid> (ros2 launch).“."""
        self.start_mit_ausgabe(HUMBLE_WARNUNG + '\nPID 700 (ros2 launch).\n' + HUMBLE_WARNUNG
                               + '\nVOR DEM START: frei\nPID 800 (ros2 launch).\n'
                               '[INFO] [launch]: ok\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc)['starts'][0]['uebernommen'], [])
        # nach der eigenen Zeile zählt sie, die Zeile eines anderen Starts setzt nicht zurück
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + HUMBLE_WARNUNG
                               + '\nPID 801 (ros2 launch).\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc)['starts'][0]['uebernommen'],
                         [rp.GLAETTER_UEBERNOMMEN[1]])
        # ohne die Zeile (mit --log): die ganze Datei
        self.start_mit_ausgabe(HUMBLE_WARNUNG + '\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc)['starts'][0]['uebernommen'],
                         [rp.GLAETTER_UEBERNOMMEN[1]])

    def test_nicht_pruefbar(self):
        # kein Start
        self.assertEqual(rp.glaetter_protokoll(self.proc), {
            'starts': [], 'fehler': 'kein laufender Start der Raumfahrt gefunden (ros2 launch … '
                                    'raumfahrt.launch.py)'})
        # Kanal 1 ist eine Pipe (FIFO): nie öffnen, nie lesen (blockiert nicht)
        rohr = self.tmp / 'rohr'
        os.mkfifo(rohr)
        self.prozess(800, *self.START, ausgabe=rohr)
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertEqual(start['fehler'], f'die Ausgabe des Starts (PID 800) geht nicht in eine '
                                          f'Datei ({rohr}; mit --log DATEI starten)')
        # Kanal 1 ist /dev/null (ein Gerät)
        self.prozess(800, *self.START, ausgabe='/dev/null')
        self.assertIn('geht nicht in eine Datei (/dev/null',
                      rp.glaetter_protokoll(self.proc)['starts'][0]['fehler'])
        # Kanal 1 fehlt oder zeigt ins Leere (z. B. ein anderer Benutzer, gelöschter Ordner)
        self.prozess(801, *self.START)
        self.prozess(802, *self.START, ausgabe=self.tmp / 'weg' / 'raumfahrt.log')
        starts = rp.glaetter_protokoll(self.proc)['starts']
        self.assertEqual([s['pid'] for s in starts], ['800', '801', '802'])
        self.assertEqual(starts[1]['fehler'],
                         'Ausgabe des Starts (PID 801) nicht lesbar (FileNotFoundError)')
        self.assertEqual(starts[2]['fehler'],
                         'Ausgabe des Starts (PID 802) nicht lesbar (FileNotFoundError)')

    def test_zustand_mit_der_ausgabe_des_starts(self):
        """Vom gespielten /proc bis zur Entscheidung: gefunden -> NICHT BEREIT, auch ohne
        Antrieb."""
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + ANFAHR_ZEILE + '\n' + HUMBLE_WARNUNG
                               + '\n')
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                b = gute_beobachtung(antrieb)
                b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
                bereit, zeilen = rp.bewerte_zustand(b, antrieb)
                self.assertFalse(bereit)
                self.assertIn('Nav2 hat einen abgelehnten Grenzwert des Glätters intern übernommen '
                              '(„Positive values set of deceleration!“ in der Ausgabe des Starts '
                              f'{self.tmp / "raumfahrt_800.log"}: get_parameters zeigt weiter den '
                              'alten Wert', zeilen[-1])
                self.assertTrue(zeilen[-1].endswith('– Start mit einem SIGINT beenden und neu '
                                                    'starten'), zeilen[-1])
        # sauber: bereit, mit der Datei in der Zeile (mit Antrieb hat base_hardware das
        # Anfahrverhalten bestätigt)
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n[INFO] [launch]: ok\n' + ANFAHR_ZEILE
                               + '\n')
        b = gute_beobachtung(True)
        b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
        bereit, zeilen = rp.bewerte_zustand(b, True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn(f'Ausgabe des Starts ({self.tmp / "raumfahrt_800.log"}): seit dem Start '
                      'keine abgelehnte Änderung am Glätter', zeilen)
        self.assertIn('Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen 100 ms – wie '
                      'für Raumfahrten vorgesehen', zeilen)

    ABGELEHNT_GROESSE = ('[velocity_smoother-12] [WARN] [1765200002.3] [velocity_smoother]: '
                         'Invalid size of parameter max_accel. Must be size 3')
    ABGELEHNT_FEEDBACK = ('[velocity_smoother-12] [WARN] [1765200003.4] [velocity_smoother]: '
                          'Invalid feedback_type, options are OPEN_LOOP and CLOSED_LOOP.')

    def test_glaetter_abgelehnt_vor_der_startzeile_und_zwei_startzeilen(self):
        """K-6c (Testlücke): Eine Ablehnung des Glätters VOR der Startzeile zählt nicht (die
        Startzeile setzt auch „abgelehnt“ zurück); bei zwei Startzeilen derselben PID zählt nur,
        was nach der letzten steht."""
        self.start_mit_ausgabe(self.ABGELEHNT_GROESSE + '\n' + self.ABGELEHNT_FEEDBACK
                               + '\nVOR DEM START: frei\nPID 800 (ros2 launch).\n'
                               '[INFO] [launch]: ok\n' + ANFAHR_ZEILE + '\n')
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertEqual((start['abgelehnt'], start['uebernommen']), ([], []))
        b = gute_beobachtung(True)
        b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
        bereit, zeilen = rp.bewerte_zustand(b, True)
        self.assertTrue(bereit, zeilen[-1])
        # zwei Startzeilen derselben PID: nur was nach der letzten steht
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + self.ABGELEHNT_GROESSE + '\n'
                               + HUMBLE_WARNUNG + '\nPID 800 (ros2 launch).\n'
                               + self.ABGELEHNT_FEEDBACK + '\n')
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertEqual(start['abgelehnt'],
                         ['Invalid feedback_type, options are OPEN_LOOP and CLOSED_LOOP.'])
        self.assertEqual(start['uebernommen'], [])
        b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
        bereit, zeilen = rp.bewerte_zustand(b, True)
        self.assertFalse(bereit)
        self.assertIn('Nav2 hat eine Änderung am Glätter abgelehnt („Invalid feedback_type, '
                      'options are OPEN_LOOP and CLOSED_LOOP.“', zeilen[-1])
        self.assertNotIn('Invalid size', zeilen[-1])
        self.assertNotIn('Positive values', zeilen[-1])
        # nach der zweiten Startzeile nichts: sauber (auch mit Leerraum und \r\n um die Zeile)
        for text in ('PID 800 (ros2 launch).\n' + self.ABGELEHNT_GROESSE + '\n'
                     + HUMBLE_WARNUNG + '\nPID 800 (ros2 launch).\n[INFO] [launch]: ok\n',
                     self.ABGELEHNT_GROESSE + '\r\n  PID 800 (ros2 launch).  \r\n'):
            with self.subTest(text=text):
                self.start_mit_ausgabe(text)
                start = rp.glaetter_protokoll(self.proc)['starts'][0]
                self.assertEqual((start['abgelehnt'], start['uebernommen']), ([], []))
        # die Startzeile eines anderen Starts setzt nichts zurück
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + self.ABGELEHNT_GROESSE
                               + '\nPID 801 (ros2 launch).\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc)['starts'][0]['abgelehnt'],
                         ['Invalid size of parameter max_accel. Must be size 3'])

    def test_wiederfinden_in_der_ausgabe_des_starts(self):
        """K-6b2: Ablehnungen des Vollscan-Abgleichs und die wartende Kostenkarte seit dem Start;
        nie eine Koordinate."""
        vor = ('[INFO] [launch]: All log files can be found below /home/x/.ros/log/1\n'
               + vollscan_zeile('Globaler Vollscan-Abgleich aktiv: keine Fahrbefehle, '
                                'AMCL-Freigabe nur nach eindeutigem Kartentreffer.') + '\n'
               + vollscan_zeile('Kartenfeste Vollscan-Initialisierung gestartet; AMCL erhaelt '
                                'erst nach eindeutigem Treffer eine Startpose.') + '\n')
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + vor + '\n'.join(K6B2_ABLEHNUNGEN)
                               + '\n' + (COSTMAP_ZEILE + '\n') * 3)
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertEqual(start['wiederfinden'], K6B2_WIEDERFINDEN)
        self.assertTrue(start['costmap_wartet'])
        self.assertEqual((start['abgelehnt'], start['uebernommen'], start['fehler']),
                         ([], [], None))
        # vor der Startzeile: zählt nicht
        self.start_mit_ausgabe('\n'.join(K6B2_ABLEHNUNGEN) + '\n' + COSTMAP_ZEILE
                               + '\nPID 800 (ros2 launch).\n' + vor)
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertEqual(start['wiederfinden'], rp._wiederfinden_leer())
        self.assertFalse(start['costmap_wartet'])
        # Ablauf: erster gültiger Treffer, Widerspruch, angenommen, wieder abgelehnt
        konsens = vollscan_zeile(f'Vollscan-Konsens verworfen: vorher ({LAGE[0]:.3f}, '
                                 f'{LAGE[1]:.3f}, 45.0 Grad), jetzt ({ZIEL_FLUR[0]:.3f}, '
                                 f'{ZIEL_FLUR[1]:.3f}, 90.0 Grad).')
        erster = vollscan_zeile(f'Erster Vollscan-Treffer noch nicht freigegeben: '
                                f'x={LAGE[0]:.3f} m, y={LAGE[1]:.3f} m, yaw=45.0 Grad. Warte auf '
                                'zweiten konsistenten Scan.')
        angenommen = vollscan_zeile(f'Globaler Vollscan-Treffer akzeptiert und an AMCL '
                                    f'uebergeben: x={LAGE[0]:.3f} m, y={LAGE[1]:.3f} m, '
                                    'yaw=45.0 Grad, Score=0.912, Abstand=1.203.')
        zu_wenig = vollscan_zeile('Globaler Vollscan-Abgleich fehlgeschlagen: Nur 12 gueltige '
                                  'Scanpunkte; mindestens 120 erforderlich', 'ERROR')
        neu = vor.splitlines()[2]           # localization_guard: neuer Auftrag, Versuche von vorn
        for zeilen, erwartet in (
                ((K6B2_ABLEHNUNGEN[0], erster),
                 dict(K6B2_WIEDERFINDEN, ablehnungen=1, versuche=2, letztes='treffer')),
                ((K6B2_ABLEHNUNGEN[0], erster, konsens),
                 {'ablehnungen': 2, 'versuche': 3, 'letztes': 'abgelehnt',
                  'art': 'Treffer widersprechen sich',
                  'beleg': 'zwei Treffer nacheinander an verschiedenen Stellen'}),
                (K6B2_ABLEHNUNGEN + (erster, angenommen),
                 {'ablehnungen': 0, 'versuche': 0, 'letztes': 'angenommen', 'art': None,
                  'beleg': None}),
                ((angenommen, zu_wenig, K6B2_ABLEHNUNGEN[1]),
                 {'ablehnungen': 2, 'versuche': 2, 'letztes': 'abgelehnt',
                  'art': 'Stelle nicht eindeutig', 'beleg': 'Bestenabstand 1,12 < 1,15'}),
                ((angenommen, zu_wenig),
                 {'ablehnungen': 1, 'versuche': 1, 'letztes': 'abgelehnt',
                  'art': 'Vollscan-Abgleich fehlgeschlagen',
                  'beleg': 'zu wenige Laserpunkte (12 statt mindestens 120)'}),
                # ein neuer Auftrag zählt von vorn (auch die Ablehnungen)
                (K6B2_ABLEHNUNGEN + (neu, K6B2_ABLEHNUNGEN[2]),
                 {'ablehnungen': 1, 'versuche': 1, 'letztes': 'abgelehnt',
                  'art': 'Stelle nicht eindeutig', 'beleg': 'Bestenabstand 1,12 < 1,15'}),
                (K6B2_ABLEHNUNGEN[:2] + (erster, neu), rp._wiederfinden_leer())):
            with self.subTest(zeilen=zeilen):
                self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + '\n'.join(zeilen) + '\n')
                wiederfinden = rp.glaetter_protokoll(self.proc)['starts'][0]['wiederfinden']
                self.assertEqual(wiederfinden, erwartet)
                ohne_koordinaten(self, repr(wiederfinden))
        # einzelne Zeilen: alle Arten, ohne Koordinaten
        for zeile, erwartet in (
                (vollscan_zeile('Globaler Vollscan-Treffer abgelehnt: Gesamtscore 0.412 < 0.850; '
                                'Wandtrefferquote 0.701 < 0.850'),
                 ('abgelehnt', 'Laserbild passt nicht genug zur Karte',
                  'Gesamtscore 0,41 < 0,85, Wandtrefferquote 0,70 < 0,85')),
                (vollscan_zeile('Globaler Vollscan-Treffer abgelehnt: Bestenabstand 1.148 < 1.150'),
                 ('abgelehnt', 'Stelle nicht eindeutig', 'Bestenabstand 1,148 < 1,150')),
                (vollscan_zeile('Globaler Vollscan-Treffer abgelehnt: etwas Neues'),
                 ('abgelehnt', 'Vollscan-Treffer abgelehnt', 'Grund nicht lesbar')),
                (vollscan_zeile('Globaler Vollscan-Abgleich fehlgeschlagen: Keine zwei '
                                'unterscheidbaren Scan-Hypothesen gefunden', 'ERROR'),
                 ('abgelehnt', 'Vollscan-Abgleich fehlgeschlagen', 'Fehler im Abgleich')),
                (konsens, ('abgelehnt', 'Treffer widersprechen sich',
                           'zwei Treffer nacheinander an verschiedenen Stellen')),
                (erster, ('treffer', None, None)),
                (angenommen, ('angenommen', None, None)),
                (vor.splitlines()[1], None), (vor.splitlines()[2], ('neu', None, None)),
                (COSTMAP_ZEILE, None), (COSTMAP_ZEILE_VERBINDUNG, None),
                (HUMBLE_WARNUNG, None)):
            with self.subTest(zeile=zeile):
                self.assertEqual(rp.vollscan_ereignis(zeile), erwartet)
                ohne_koordinaten(self, repr(rp.vollscan_ereignis(zeile)))

    def test_zustand_nennt_die_ursache_des_wiederfindens(self):
        """K-6b2 (09.12.2026) vom gespielten /proc bis zur Entscheidung: Die Ursache zuerst,
        Nav2 als Folge mit Beleg, nie eine Koordinate."""
        konsens = vollscan_zeile(f'Vollscan-Konsens verworfen: vorher ({LAGE[0]:.3f}, '
                                 f'{LAGE[1]:.3f}, 45.0 Grad), jetzt ({ZIEL_LABOR[0]:.3f}, '
                                 f'{ZIEL_LABOR[1]:.3f}, 90.0 Grad).')
        # fünf Versuche: ein Widerspruch, dann vier Ablehnungen (der Abgleich gibt auf); mit
        # Antrieb hat base_hardware das Anfahrverhalten bestätigt
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                self.start_mit_ausgabe(('Start Raumfahrt MIT Antrieb\n' if antrieb else
                                        'Start Raumfahrt OHNE Antrieb (niemand nimmt /cmd_vel '
                                        'ab)\n')
                                       + 'PID 800 (ros2 launch).\n'
                                       + (ANFAHR_ZEILE + '\n' if antrieb else '')
                                       + konsens + '\n' + '\n'.join(K6B2_ABLEHNUNGEN[1:]) + '\n'
                                       + (COSTMAP_ZEILE + '\n') * 3)
                b = k6b2_beobachtung(antrieb)
                b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
                bereit, zeilen = rp.bewerte_zustand(b, antrieb)
                ohne_koordinaten(self, '\n'.join(zeilen))
                self.assertFalse(bereit)
                self.assertEqual(zeilen[-1], 'NICHT BEREIT: ' + '; '.join((
                    K6B2_GRUND,
                    'Position für die App fehlt oder ist alt',
                    'Freiraum am Startplatz nicht prüfbar (keine Position)',
                    K6B2_NAV2 + K6B2_BELEG)))

    def test_neustart_erst_nach_dem_letzten_versuch_aus_der_ausgabe(self):
        """K-6c (F1) vom gespielten /proc bis zur Entscheidung: Versuche seit dem Auftrag."""
        neu = vollscan_zeile('Kartenfeste Vollscan-Initialisierung gestartet; AMCL erhaelt erst '
                             'nach eindeutigem Treffer eine Startpose.')
        for zeilen, grund in (
                (K6B2_ABLEHNUNGEN[:2],
                 'Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,12 < 1,15, 2 '
                 'Ablehnungen), Abgleich läuft noch (2 von 5 Versuchen) – kurz warten und noch '
                 'einmal prüfen'),
                (K6B2_ABLEHNUNGEN[:4],
                 'Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,12 < 1,15, 4 '
                 'Ablehnungen), Abgleich läuft noch (4 von 5 Versuchen) – kurz warten und noch '
                 'einmal prüfen'),
                (K6B2_ABLEHNUNGEN, K6B2_GRUND),
                # nach einem neuen Auftrag zählt global_scan_localizer von vorn
                (K6B2_ABLEHNUNGEN + (neu, K6B2_ABLEHNUNGEN[0]),
                 'Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 < 1,15, 1 '
                 'Ablehnung), Abgleich läuft noch (1 von 5 Versuchen) – kurz warten und noch '
                 'einmal prüfen')):
            with self.subTest(zeilen=len(zeilen)):
                self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + '\n'.join(zeilen) + '\n')
                b = k6b2_beobachtung()
                b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
                bereit, ergebnis = rp.bewerte_zustand(b, False)
                self.assertFalse(bereit)
                self.assertTrue(ergebnis[-1].startswith(f'NICHT BEREIT: {grund}; '),
                                ergebnis[-1])

    # Paket Wiederfinden, Stufe suchen: Zeilen des Wächters, wie localization_guard sie mit
    # auto_relocalization schreibt (Texte aus seinen Konstanten, Zahlen erfunden)
    WAECHTER_ZEILEN = (
        waechter_log('Wiederfinden aktiv: nach einem Verlust sucht Amadeus im Stand von selbst '
                     'neu (Stufe suchen); der Waechter sendet nie Fahrbefehle (hoechstens 2 '
                     'gescheiterte Suchauftraege je Fall, dann "braucht Hilfe"; lokale '
                     'Kostenkarte nach Verlust ueber '
                     '/local_costmap/clear_entirely_local_costmap).'),
        waechter_log('Wiederfinden: Freigabe entzogen; neue Suche im Stand, sobald Amadeus '
                     'steht: Laser passt nicht mehr zur Karte: Standort verloren'),
        waechter_log('Lokalisierung GESPERRT: Laser passt nicht mehr zur Karte: Standort '
                     'verloren'),
        waechter_log('Lokale Kostenkarte wird geleert (Standort verloren) ueber '
                     '/local_costmap/clear_entirely_local_costmap.'),
        waechter_log('Lokale Kostenkarte geleert (Standort verloren).', 'INFO'),
        waechter_log('Wiederfinden: Phase searching: Standort verloren: Laser passt nicht mehr '
                     'zur Karte. Suche 1 von 2: Suche laeuft'),
        waechter_log('Wiederfinden: Suchauftrag 1 von 2 (Fall 1): globale AMCL-Initialisierung '
                     'wird im Stand fail-closed wiederholt.'),
        waechter_log('Kartenfeste Vollscan-Initialisierung gestartet; AMCL erhaelt erst nach '
                     'eindeutigem Treffer eine Startpose.'),
        waechter_log('Wiederfinden: Suchauftrag 2 von 2 (Fall 1): globale AMCL-Initialisierung '
                     'wird im Stand fail-closed wiederholt.'),
        waechter_log('Lokale Kostenkarte nicht geleert (Suchtreffer bestaetigt): Dienst nicht '
                     'verfuegbar. Der Halt bleibt davon unberuehrt.'),
        waechter_log('Wiederfinden: Phase needs_help: Braucht Hilfe: keine eindeutige Stelle'),
        waechter_log('Wiederfinden: braucht Hilfe: Braucht Hilfe: keine eindeutige Stelle'),
        waechter_log('Wiederfinden: Standort wiedergefunden.'),
    )
    WAECHTER_GEZAEHLT = {'freigabe_entzogen': 1, 'suchauftraege': 2, 'wiedergefunden': 1,
                         'braucht_hilfe': 1, 'kostenkarte_geleert': 1,
                         'kostenkarte_nicht_geleert': 1}

    def test_zeilen_des_waechters_in_der_ausgabe_des_starts(self):
        """Stufe suchen: Die Texte stehen so im Wächter (seine Konstanten, aus denen er die Zeilen
        baut); gezählt wird seit dem Start, je Zeile höchstens ein Zähler, „wird geleert“,
        Phasenzeilen und Sperrzeilen zählen nicht."""
        import ast
        waechter = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                    / 'localization_guard.py').read_text(encoding='utf-8')
        werte = {}
        for knoten in ast.parse(waechter).body:
            if (isinstance(knoten, ast.Assign) and len(knoten.targets) == 1
                    and isinstance(knoten.targets[0], ast.Name)
                    and isinstance(knoten.value, ast.Constant)
                    and isinstance(knoten.value.value, str)):
                werte[knoten.targets[0].id] = knoten.value.value
        zaehlt = {'RELOCALIZATION_LOSS_LOG': 'freigabe_entzogen',
                  'RELOCALIZATION_ORDER_LOG': 'suchauftraege',
                  'RELOCALIZATION_RECOVERED_LOG': 'wiedergefunden',
                  'RELOCALIZATION_NEEDS_HELP_LOG': 'braucht_hilfe',
                  'COSTMAP_CLEARED_LOG': 'kostenkarte_geleert',
                  'COSTMAP_CLEAR_FAILED_LOG': 'kostenkarte_nicht_geleert',
                  'RELOCALIZATION_ACTIVE_LOG': None, 'RELOCALIZATION_PHASE_LOG': None,
                  'COSTMAP_CLEAR_LOG': None, 'POSE_CHECK_LOST_LOG': None,
                  'POSE_CHECK_ACTIVE_LOG': None}
        for name, zaehler in zaehlt.items():
            with self.subTest(name=name):
                self.assertEqual(rp.waechter_ereignis(werte[name]), zaehler)
        texte = dict(rp.WAECHTER_ZAEHLER)
        self.assertEqual(list(texte), list(WAECHTER_NULL))
        for name, text in texte.items():
            self.assertIn(f"'{text}", waechter)                        # wörtlich im Quelltext
            self.assertTrue(any(w.startswith(text) for w in werte.values()), text)
        # Andere Knoten des Starts und die Meldungen der Startdateien schreiben in dieselbe
        # Ausgabe: keiner darf einen gezählten Text enthalten
        for datei in (REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py',
                      REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt.launch.py',
                      REPO / 'src' / 'mission_manager' / 'mission_manager'
                      / 'mission_manager_node.py',
                      REPO / 'src' / 'mission_manager' / 'mission_manager' / 'execution_policy.py',
                      REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                      / 'global_scan_localizer.py',
                      REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                      / 'relocalization_policy.py'):
            quelltext = datei.read_text(encoding='utf-8')
            for text in texte.values():
                self.assertNotIn(text, quelltext, (datei.name, text))
        # aus der Ausgabe des Starts, seit der Startzeile
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + '\n'.join(self.WAECHTER_ZEILEN)
                               + '\n')
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertEqual(start['waechter'], self.WAECHTER_GEZAEHLT)
        self.assertEqual(start['wiederfinden'], rp._wiederfinden_leer())  # Auftrag neu
        self.assertEqual((start['abgelehnt'], start['uebernommen'], start['fehler']),
                         ([], [], None))
        # vor der Startzeile: zählt nicht; eine zweite Startzeile setzt zurück
        self.start_mit_ausgabe('\n'.join(self.WAECHTER_ZEILEN) + '\nPID 800 (ros2 launch).\n'
                               + self.WAECHTER_ZEILEN[6] + '\n')
        self.assertEqual(rp.glaetter_protokoll(self.proc)['starts'][0]['waechter'],
                         dict(WAECHTER_NULL, suchauftraege=1))
        self.assertEqual(rp._waechter_leer(), WAECHTER_NULL)

    def test_zeilen_des_waechters_nur_mit_suchen(self):
        """Mit suchen eine Zeile mit den Zählern (nie ein Grund), eine nicht geleerte
        Kostenkarte als Hinweis; mit pruefen, beobachten und aus dieselben Zeilen wie ohne die
        Zeilen des Wächters."""
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + ANFAHR_ZEILE + '\n'
                               + '\n'.join(self.WAECHTER_ZEILEN) + '\n')
        protokoll = rp.glaetter_protokoll(self.proc)
        b = wiederfinden_beobachtung('suchen')
        b['glaetter_protokoll'] = protokoll
        bereit, zeilen = rp.bewerte_zustand(b, False, 'suchen')
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Wiederfinden laut Ausgabe des Starts (Zeilen des Wächters, Stufe suchen): '
                      'Freigabe entzogen 1, Suchaufträge 2, wiedergefunden 1, braucht Hilfe 1; '
                      'lokale Kostenkarte geleert 1, nicht geleert 1', zeilen)
        hinweis = ('HINWEIS: lokale Kostenkarte 1-mal nicht geleert (Wächter, Stufe suchen) – '
                   'alte Marken der Kostenkarte können einen Halt ohne Laserpunkt auslösen; '
                   'Freigabe und Halt bleiben davon unberührt')
        self.assertEqual(zeilen[-2], hinweis)
        # ohne lesbare Ausgabe: nur die Zeile, kein Grund
        b['glaetter_protokoll'] = {'starts': [], 'fehler': 'kein laufender Start'}
        _, zeilen = rp.bewerte_zustand(b, False, 'suchen')
        self.assertIn(rp.WAECHTER_ZAEHLER_KOPF + 'nicht lesbar (keine lesbare Ausgabe des '
                                                 'Starts)', zeilen)
        self.assertNotIn('Zeilen des Wächters', zeilen[-1])
        # unter suchen: keine Zeile, kein Hinweis, alles wie ohne die Zeilen des Wächters
        ohne = copy.deepcopy(protokoll)
        ohne['starts'][0]['waechter'] = dict(WAECHTER_NULL)
        for stufe in ('aus', 'beobachten', 'pruefen'):
            with self.subTest(stufe=stufe):
                b = wiederfinden_beobachtung(stufe)
                b['glaetter_protokoll'] = protokoll
                mit_zeilen = rp.bewerte_zustand(b, False, stufe)
                b['glaetter_protokoll'] = ohne
                self.assertEqual(mit_zeilen, rp.bewerte_zustand(b, False, stufe))
                self.assertTrue(mit_zeilen[0], mit_zeilen[1][-1])
                self.assertFalse([z for z in mit_zeilen[1] if 'Zeilen des Wächters' in z
                                  or 'Kostenkarte' in z])

    def test_mit_suchen_kein_neustart_nach_fuenf_versuchen(self):
        """Stufe suchen: Nach den fünf Versuchen eines Auftrags startet der Wächter selbst den
        nächsten; den Neustart rät der Grund erst, wenn er Hilfe braucht. Bis pruefen bleibt
        der Grund wie vorher (Neustart nach dem letzten Versuch)."""
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + '\n'.join(K6B2_ABLEHNUNGEN) + '\n')
        kopf = K6B2_GRUND.split(' – ')[0]
        self.assertTrue(kopf.endswith('Abgleich nach 5 von 5 Versuchen aufgegeben'))
        for stufe, phase, rat in (
                ('suchen', 'pausing', rp.WIEDERFINDEN_NAECHSTER_AUFTRAG),
                ('suchen', 'searching', rp.WIEDERFINDEN_NAECHSTER_AUFTRAG),
                ('suchen', 'lost', rp.WIEDERFINDEN_NAECHSTER_AUFTRAG),
                ('suchen', 'needs_help', rp.WIEDERFINDEN_HILFE_RAT),
                ('pruefen', 'lost', rp.WIEDERFINDEN_RAT),
                ('pruefen', 'start', rp.WIEDERFINDEN_RAT)):
            with self.subTest(stufe=stufe, phase=phase):
                b = wiederfinden_beobachtung(stufe)
                status = (waechter_status_suchen(phase, 'Suche') if stufe == 'suchen'
                          else waechter_status(phase, 'refuted', 'verloren'))
                b.update(lok_bereit=False, lok_status=status)
                b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
                bereit, zeilen = rp.bewerte_zustand(b, False, stufe)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith(f'NICHT BEREIT: {kopf} – {rat}; ')
                                or zeilen[-1] == f'NICHT BEREIT: {kopf} – {rat}', zeilen[-1])
                if stufe == 'suchen' and phase != 'needs_help':
                    self.assertNotIn('neu starten', zeilen[-1])
        # Gegenprüfung D5: suchen verlangt, aber kein Wächter der Stufe suchen läuft (pruefen
        # läuft, Schalter nicht lesbar, kein Status, Ablauf nicht auswertbar): Neustart wie
        # vorher, nie „kein Neustart nötig“.
        faelle = {
            'pruefen_laeuft': (schalter_fuer('pruefen'),
                               waechter_status('start', 'stale', 'Initialisierung')),
            'schalter_nicht_lesbar': (mit_schalter('suchen', ('localization_guard',
                                                                'auto_relocalization'), FEHLT),
                                      waechter_status_suchen('pausing', 'Suche')),
            'ohne_status': (schalter_fuer('suchen'), None),
            'ablauf_fehler': (schalter_fuer('suchen'),
                              waechter_status_suchen('pausing', 'Suche',
                                                     fehler='Wiederfinden nicht auswertbar')),
        }
        for name, (schalter, status) in faelle.items():
            with self.subTest(fall=name):
                b = wiederfinden_beobachtung('suchen', schalter=schalter)
                b.update(lok_bereit=False, lok_status=status)
                b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
                bereit, zeilen = rp.bewerte_zustand(b, False, 'suchen')
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith(f'NICHT BEREIT: {kopf} – '
                                                      f'{rp.WIEDERFINDEN_RAT}'), zeilen[-1])
                self.assertNotIn('kein Neustart nötig', zeilen[-1])
        self.assertEqual(rp.WIEDERFINDEN_NAECHSTER_AUFTRAG,
                         'der Wächter startet den nächsten Suchauftrag selbst (Stufe suchen, kein '
                         'Neustart nötig); kurz warten und noch einmal prüfen')
        # Entscheidung 12.12.2026 (KONZEPT 10.17): bei „braucht Hilfe“ schieben und dabei
        # drehen, der Wächter sucht selbst neu; der Neustart ist nur der Rückfall.
        self.assertEqual(rp.WIEDERFINDEN_HILFE_RAT,
                         'der Wächter braucht Hilfe (Stufe suchen): Amadeus bei laufendem Start '
                         'an eine freie Stelle schieben (etwa in die Mitte des Raums) und dabei '
                         'etwas drehen, der Wächter sucht dann selbst neu; sucht er nicht neu: '
                         + rp.WIEDERFINDEN_RAT)
        hilfe = rp.WIEDERFINDEN_HILFE_RAT
        self.assertLess(hilfe.index('schieben'), hilfe.index('SIGINT'))
        self.assertNotIn('kein Neustart nötig', hilfe)
        # ohne Stufe (Vorgabe aus) unverändert der Grund von K-6b2
        b = k6b2_beobachtung()
        b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
        self.assertTrue(rp.bewerte_zustand(b, False)[1][-1].startswith(
            f'NICHT BEREIT: {K6B2_GRUND}; '))

    def test_tf_fehler_der_kostenkarte_ohne_invalid(self):
        """K-6c (F4): Die Zeile der Kostenkarte zählt auch ohne „Invalid “ (Vorfilter)."""
        self.assertNotIn('Invalid ', COSTMAP_ZEILE_VERBINDUNG)
        self.assertNotIn('Vollscan', COSTMAP_ZEILE_VERBINDUNG)
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + COSTMAP_ZEILE_VERBINDUNG + '\n')
        start = rp.glaetter_protokoll(self.proc)['starts'][0]
        self.assertTrue(start['costmap_wartet'])
        self.assertEqual(start['wiederfinden'], rp._wiederfinden_leer())
        b = k6b2_beobachtung()
        b['lebenszyklus']['planner_server'] = 'inactive'
        b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
        bereit, zeilen = rp.bewerte_zustand(b, False)
        self.assertFalse(bereit)
        self.assertIn(K6B2_NAV2.replace('(keine Antwort)', '(inactive)') + K6B2_BELEG,
                      zeilen[-1])

    def test_fehlgeschlagen_an_tf_oder_karte(self):
        """K-6c (F1): TF-Fehler (Texte von tf2) und Kartenfehler werden als Ursache erkannt."""
        for fehler, beleg in (
                ('"laser_frame" passed to lookupTransform argument source_frame does not exist. ',
                 rp.BELEG_TF),
                ("Could not find a connection between 'base_link' and 'laser_frame' because they "
                 'are not part of the same tree.Tf has two or more unconnected trees.',
                 rp.BELEG_TF),
                ('Lookup would require extrapolation into the future.  Requested time 1.5 but '
                 'the latest data is at time 1.2, when looking up transform from frame '
                 '[laser_frame] to frame [base_link]', rp.BELEG_TF),
                ('Invalid argument "" passed to lookupTransform argument source_frame - frame '
                 'does not exist', rp.BELEG_TF),
                ('Gueltige Karte im map-Frame fehlt', rp.BELEG_KARTE),
                ('Kartenabmessungen oder Kartendaten sind ungueltig', rp.BELEG_KARTE),
                ('Karte enthaelt keine Position mit Roboterfreiraum', rp.BELEG_KARTE),
                ('Keine zwei unterscheidbaren Scan-Hypothesen gefunden', 'Fehler im Abgleich'),
                ('Nur 12 gueltige Scanpunkte; mindestens 400 erforderlich',
                 'zu wenige Laserpunkte (12 statt mindestens 400)')):
            with self.subTest(fehler=fehler):
                zeile = vollscan_zeile(rp.VOLLSCAN_FEHLGESCHLAGEN + fehler, 'ERROR')
                self.assertEqual(rp.vollscan_ereignis(zeile),
                                 ('abgelehnt', 'Vollscan-Abgleich fehlgeschlagen', beleg))
        # vom gespielten /proc: TF-Fehler zweimal -> läuft noch, Ursache genannt, kein Schieben
        tf = vollscan_zeile(rp.VOLLSCAN_FEHLGESCHLAGEN + '"laser_frame" passed to '
                            'lookupTransform argument source_frame does not exist. ', 'ERROR')
        self.start_mit_ausgabe('PID 800 (ros2 launch).\n' + (tf + '\n') * 2)
        b = k6b2_beobachtung()
        b['glaetter_protokoll'] = rp.glaetter_protokoll(self.proc)
        bereit, zeilen = rp.bewerte_zustand(b, False)
        self.assertFalse(bereit)
        self.assertTrue(zeilen[-1].startswith(
            'NICHT BEREIT: Wiederfinden: Vollscan-Abgleich fehlgeschlagen (zuletzt TF-Fehler: '
            'Lage des Lasers zu base_link fehlt, 2 Ablehnungen), Abgleich läuft noch (2 von 5 '
            'Versuchen) – TF des Lasers prüfen (base_link → Laser, Laserstart), kurz warten und '
            'noch einmal prüfen; '), zeilen[-1])
        self.assertNotIn('schieben', zeilen[-1])

    def test_zwei_starts_der_neueste_zaehlt(self):
        """K-6c (F4): Laufen zwei Starts, zählt fürs Wiederfinden der neueste (höchste PID)."""
        alt = 'PID 800 (ros2 launch).\n' + '\n'.join(K6B2_ABLEHNUNGEN) + '\n' + COSTMAP_ZEILE
        neu = 'PID 900 (ros2 launch).\n' + K6B2_ABLEHNUNGEN[0] + '\n'
        einer = ('Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 < 1,15, 1 '
                 'Ablehnung), Abgleich läuft noch (1 von 5 Versuchen) – kurz warten und noch '
                 'einmal prüfen; ')
        for texte, grund, beleg in (((alt, neu), einer, False),
                                    ((neu.replace('900', '800'), alt.replace('800', '900')),
                                     K6B2_GRUND + '; ', True)):
            with self.subTest(neuester=grund[:60]):
                self.start_mit_ausgabe(texte[0], pid=800)
                self.start_mit_ausgabe(texte[1], pid=900)
                protokoll = rp.glaetter_protokoll(self.proc)
                self.assertEqual([s['pid'] for s in protokoll['starts']], ['800', '900'])
                b = k6b2_beobachtung()
                b['glaetter_protokoll'] = protokoll
                bereit, zeilen = rp.bewerte_zustand(b, False)
                self.assertFalse(bereit)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + grund), zeilen[-1])
                self.assertIn(K6B2_NAV2, zeilen[-1])
                self.assertEqual(K6B2_BELEG in zeilen[-1], beleg)

    def test_anfahrverhalten_die_letzte_meldung_seit_dem_start_gilt(self):
        """K-6c: Vom gespielten /proc bis zur Entscheidung. Es gilt die letzte Meldung des
        Antriebs seit der Startzeile (ein Neuaufbau der RS485-Verbindung schreibt und meldet
        wieder); was davor steht (ein früherer Lauf), zählt nicht."""
        zweitausend = bestaetigt(2000, 100)
        for nach, letztes, nicht_bestaetigt, bereit_soll in (
                ((ANFAHR_ZEILE,), bestaetigt(), 0, True),
                ((anfahr_zeile(2000), ANFAHR_ZEILE), bestaetigt(), 0, True),
                ((ANFAHR_ZEILE, anfahr_zeile(2000)), zweitausend, 0, False),
                # K-6j: Bremszeit 400 ms (Stand davor) ist nicht bereit, 100 ms danach schon
                ((ANFAHR_ZEILE, anfahr_zeile(100, 400)), bestaetigt(100, 400), 0, False),
                ((anfahr_zeile(100, 400), ANFAHR_ZEILE), bestaetigt(), 0, True),
                ((anfahr_zeile(2000),), zweitausend, 0, False),
                ((ANFAHR_FEHLER_ZEILE, ANFAHR_ZEILE), bestaetigt(), 1, True),
                ((ANFAHR_ZEILE, ANFAHR_FEHLER_ZEILE), NICHT_BESTAETIGT, 1, False),
                (('[INFO] [launch]: ok',), None, 0, False)):
            with self.subTest(nach=nach):
                self.start_mit_ausgabe('Start Raumfahrt MIT Antrieb\nPID 800 (ros2 launch).\n'
                                       + ''.join(z + '\n' for z in nach))
                protokoll = rp.glaetter_protokoll(self.proc)
                self.assertEqual(protokoll['starts'][0]['anfahren'],
                                 {'letztes': letztes, 'nicht_bestaetigt': nicht_bestaetigt})
                b = gute_beobachtung(True)
                b['glaetter_protokoll'] = protokoll
                bereit, zeilen = rp.bewerte_zustand(b, True)
                self.assertEqual(bereit, bereit_soll, zeilen[-1])
                if not bereit_soll:
                    self.assertIn('des Antriebs', zeilen[-1])
                # ohne Antrieb (Leser der Radsensoren statt base_hardware): nie ein Grund
                b = gute_beobachtung(False)
                b['glaetter_protokoll'] = protokoll
                self.assertEqual(rp.bewerte_zustand(b, False)[1][-1], 'BEREIT (ohne Antrieb)')
        # vor der Startzeile: 100 ms eines früheren Laufs zählen nicht
        self.start_mit_ausgabe(ANFAHR_ZEILE + '\nVOR DEM START: frei\nPID 800 (ros2 launch).\n'
                               '[INFO] [launch]: ok\n')
        protokoll = rp.glaetter_protokoll(self.proc)
        self.assertEqual(protokoll['starts'][0]['anfahren'], rp._anfahren_leer())
        b = gute_beobachtung(True)
        b['glaetter_protokoll'] = protokoll
        bereit, zeilen = rp.bewerte_zustand(b, True)
        self.assertFalse(bereit)
        self.assertIn('Anfahrverhalten des Antriebs nicht bestätigt (seit dem Start keine Zeile',
                      zeilen[-1])
        # 2000 ms und ein Fehlschlag eines früheren Laufs, 100 ms dieses Laufs: bereit
        self.start_mit_ausgabe(anfahr_zeile(2000) + '\n' + ANFAHR_FEHLER_ZEILE
                               + '\nPID 800 (ros2 launch).\n' + ANFAHR_ZEILE + '\n')
        protokoll = rp.glaetter_protokoll(self.proc)
        self.assertEqual(protokoll['starts'][0]['anfahren'], ANFAHREN_OK)
        b['glaetter_protokoll'] = protokoll
        self.assertEqual(rp.bewerte_zustand(b, True)[1][-1], 'BEREIT (mit Antrieb)')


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
        f = freigabe()
        self.assertEqual(rp.auftrag_titel(self.auftrag), '# Aktueller Auftrag der '
                         f'Handkartierung: K-6c – Erste Raumfahrt im Labor {f}')
        self.assertEqual(rp.auftrag_gruende(rp.auftrag_titel(self.auftrag), HEUTE), [])
        frei = (
            f'# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor {f}',
            '# Aktueller Auftrag der Handkartierung:  K-6C  –  Raumfahrt\t(MIT  Antrieb,  '
            'FREIGEGEBEN am 09.12.2026)',
            '# Aktueller Auftrag der Handkartierung: Ｋ-６c – Raumfahrt （ｍｉｔ Antrieb， '
            'ｆｒｅｉｇｅｇｅｂｅｎ am ０９．１２．２０２６）',
            f'# Aktueller Auftrag der Handkartierung: K‑6c – Raumfahrt {f}',
            f'# Aktueller Auftrag der Handkartierung: K-6 – Raumfahrt {f}',
            f'# Aktueller Auftrag der Handkartierung: K-6c {f}',
            f'# Aktueller Auftrag der Handkartierung: K-6c: Raumfahrt {f}',
            f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrten in alle Räume {f}   ',
            f'# Aktueller Auftrag der Handkartierung: K-6d – Raumfahrt durch den Flur {f}',
        )
        for titel in frei:
            with self.subTest(titel=titel):
                self.assertEqual(rp.auftrag_gruende(titel, HEUTE), [])
        nicht = (
            # Dritte Gegenprüfung: starke Sperren stehen auch in einem echten Titel nicht
            (f'# Aktueller Auftrag der Handkartierung: K-6d – Raumfahrt, keine Kisten im Weg '
             f'{f}', 'nicht freigegeben oder vorbei („keine“'),
            ('# Aktueller Auftrag der Handkartierung: keiner', 'kein aktueller Auftrag'),
            ('# Aktueller Auftrag der Handkartierung: Keiner.', 'kein aktueller Auftrag'),
            ('# Aktueller Auftrag der Handkartierung: kein Auftrag', 'kein aktueller Auftrag'),
            ('', 'kein aktueller Auftrag'),
            (None, 'Auftrag nicht lesbar'),
            ('# Aktueller Auftrag der Handkartierung: K-6b – Raumfahrt prüfen (ohne Antrieb)',
             'ohne Antrieb („ohne antrieb“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f}, danach '
             'ohne  Antrieb', 'ohne Antrieb („ohne antrieb“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt motorlos {f}',
             '(„motorlos“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – NUR LESEN {f}', '(„nur lesen“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt',
             'nennt keine datierte Freigabe „(mit Antrieb, freigegeben am TT.MM.JJJJ)“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt mit Antrieb',
             'nennt keine datierte Freigabe'),
            # das alte Muster ohne Datum gibt nichts mehr frei
            ('# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor '
             '(mit Antrieb)',
             'der Titel endet nicht genau mit „(mit Antrieb, freigegeben am TT.MM.JJJJ)“'),
            (f'# Aktueller Auftrag der Handkartierung: K-3 – Handfahrt {f}',
             'keiner der Stufe K-6'),
            (f'# Aktueller Auftrag der Handkartierung: K-60 – Fahrt {f}', 'keiner der Stufe K-6'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c2 – Fahrt {f}',
             'keiner der Stufe K-6'),
            (f'Raumfahrt {f}', 'heißt nicht „# Aktueller Auftrag der Handkartierung: '),
            # Die Gegenprüfung: Teilwörter irgendwo reichen nicht mehr
            (f'# Aktueller Auftrag der Handkartierung: K-3b – Nachkartieren {f}, danach '
             'Fahrziele für K-6 setzen', 'keiner der Stufe K-6 (der Titel beginnt nicht mit K-6'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f} – noch nicht '
             'freigegeben', 'nicht freigegeben oder vorbei („nicht freigegeben“'),
            (f'# Kein aktueller Auftrag: K-6c {f} ist abgeschlossen',
             'heißt nicht „# Aktueller Auftrag der Handkartierung: K-6… (mit Antrieb, '
             'freigegeben am TT.MM.JJJJ)“'),
            (f'# Kein aktueller Auftrag: K-6c {f} ist abgeschlossen',
             'nicht freigegeben oder vorbei („kein“'),
            # ohne „#“ (so übergab der alte Stand den Titel) oder als Unterüberschrift
            (f'Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor {f}',
             'heißt nicht'),
            (f'## Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f}', 'heißt nicht'),
            (f'# Aktueller Auftrag der Handkartierung:K-6c – Raumfahrt {f}', 'heißt nicht'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f}, ausgesetzt',
             '(„ausgesetzt“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f} BEENDET',
             '(„beendet“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f}, Zurückgezogen',
             '(„zurückgezogen“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f} abgeschlossen am '
             '9.12.', '(„abgeschlossen“'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c {f} – keiner fährt mit',
             '(„keiner“'),
            # festes Muster: Stufe genau am Anfang, die Freigabe genau am Ende
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f}.',
             'der Titel endet nicht mit der Freigabe „(mit Antrieb, freigegeben am '
             'TT.MM.JJJJ)“ (danach steht „.“'),
            ('# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt (mit Antrieb, nur Küche)',
             'der Titel endet nicht genau mit'),
            (f'# Aktueller Auftrag der Handkartierung: **K-6c** – Raumfahrt {f}',
             'keiner der Stufe K-6'),
            (f'# Aktueller Auftrag der Handkartierung: Stufe K-6c – Raumfahrt {f}',
             'keiner der Stufe K-6'),
            # genau eine Stufe: keine weitere K-<Zahl> irgendwo in der Überschrift
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt wie K-6b {f}',
             'nennt mehr als eine Stufe (K-6c, K-6b)'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt nach K 3 {f}',
             'nennt mehr als eine Stufe (K-6c, K 3)'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt nach K—6b {f}',
             'nennt mehr als eine Stufe (K-6c, K-6b)'),
            # unsichtbare Formatzeichen trennen weder Stufen noch Sperren
            (f'# Aktueller Auftrag der Handkartierung: K-6b – Prüfung, danach K​-6c {f}',
             'nennt mehr als eine Stufe (K-6b, K-6c)'),
            (f'# Aktueller Auftrag der Handkartierung: K-6c – Freigabe wider­rufen {f}',
             '(„widerrufen“'),
        )
        for titel, teil in nicht:
            with self.subTest(titel=titel, teil=teil):
                gruende = rp.auftrag_gruende(titel, HEUTE)
                self.assertTrue(gruende)
                self.assertTrue(any(teil in g for g in gruende), gruende)
        self.assertIsNone(rp.auftrag_titel(self.tmp / 'fehlt.md'))
        # Ein BOM vor der ersten Zeile macht nicht eine spätere Überschrift zur ersten
        self.auftrag.write_bytes('﻿# Aktueller Auftrag der Handkartierung: keiner\n\n'
                                 '# Aktueller Auftrag der Handkartierung: K-6c – Beispiel '
                                 f'{f}\n'.encode('utf-8'))
        self.assertEqual(rp.auftrag_titel(self.auftrag),
                         '# Aktueller Auftrag der Handkartierung: keiner')
        self.assertIn('kein aktueller Auftrag', rp.auftrag_gruende(rp.auftrag_titel(
            self.auftrag), HEUTE)[0])

    def test_auftrag_freigabe_mit_datum(self):
        """K-6c: Frei nur mit „(mit Antrieb, freigegeben am TT.MM.JJJJ)“ am Ende.

        Das Datum ist gültig, nicht in der Zukunft (keine Toleranz für eine
        falsch gehende Uhr) und höchstens 14 Tage alt; lokales Datum des
        Rechners, wenn keines übergeben wird.
        """
        kopf = rp.AUFTRAG_KOPF + 'K-6c – Erste Raumfahrt im Labor '
        self.assertEqual(rp.FREIGABE_TAGE, 14)
        for tage in (0, 1, 13, 14):
            with self.subTest(frei_vor_tagen=tage):
                self.assertEqual(rp.auftrag_gruende(
                    kopf + freigabe(HEUTE - timedelta(days=tage)), HEUTE), [])
        faelle = (
            (freigabe(HEUTE - timedelta(days=15)), 'Freigabe vom 24.11.2026 ist älter als 14 '
             'Tage (heute laut diesem Rechner 09.12.2026'),
            (freigabe(HEUTE - timedelta(days=400)), 'ist älter als 14 Tage'),
            (freigabe(HEUTE + timedelta(days=1)), 'Datum der Freigabe liegt in der Zukunft '
             '(10.12.2026, heute laut diesem Rechner 09.12.2026'),
            (freigabe(HEUTE + timedelta(days=365)), 'liegt in der Zukunft'),
            ('(mit Antrieb, freigegeben am 31.02.2026)', 'Datum der Freigabe ungültig '
             '(31.02.2026'),
            ('(mit Antrieb, freigegeben am 00.12.2026)', 'Datum der Freigabe ungültig'),
            ('(mit Antrieb, freigegeben am 09.13.2026)', 'Datum der Freigabe ungültig'),
            # genau dieses Muster: zweistellig, vierstellig, nur Ziffern 0-9
            ('(mit Antrieb, freigegeben am 9.12.2026)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am 09.12.26)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am 2026-12-09)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am ٠٩.١٢.٢٠٢٦)', 'endet nicht genau mit'),
            # gemischte Ziffern (\d nähme sie an, int() auch): nur 0-9
            ('(mit Antrieb, freigegeben am 09.12.٢٠٢٦)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am ٠٩.12.2026)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am 09.١٢.2026)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am 09.12.२०२६)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am 09.12.2026', 'endet nicht genau mit'),
            ('(mit Antrieb freigegeben am 09.12.2026)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben am TT.MM.JJJJ)', 'endet nicht genau mit'),
            ('(mit Antrieb, freigegeben)', 'endet nicht genau mit'),
            ('(mit Antrieb)', 'endet nicht genau mit'),
            ('freigegeben am 09.12.2026 (mit Antrieb)', 'endet nicht genau mit'),
            (freigabe() + ' bis 10.12.', 'endet nicht mit der Freigabe'),
        )
        for ende, teil in faelle:
            with self.subTest(ende=ende):
                gruende = rp.auftrag_gruende(kopf + ende, HEUTE)
                self.assertEqual(len(gruende), 1, gruende)
                self.assertIn(teil, gruende[0])
                self.assertIn('docs/handkartierung/AUFTRAG.md', gruende[0])
        # ohne Vergleichsdatum: das lokale Datum dieses Rechners
        heute = date.today()
        self.assertEqual(rp.auftrag_gruende(kopf + freigabe(heute)), [])
        self.assertIn('liegt in der Zukunft', rp.auftrag_gruende(
            kopf + freigabe(heute + timedelta(days=1)))[0])
        self.assertIn('ist älter als 14 Tage', rp.auftrag_gruende(
            kopf + freigabe(heute - timedelta(days=15)))[0])
        # vor dem Start mit Antrieb (gespieltes Datum und das des Rechners)
        for tage, code in ((0, rp.FREI), (14, rp.FREI), (15, rp.NICHT_FREI), (-1, rp.NICHT_FREI)):
            with self.subTest(vor_start_tage=tage):
                self.auftrag.write_text(kopf + freigabe(HEUTE - timedelta(days=tage)) + '\n')
                self.assertEqual(self.vor_start(antrieb=True)[0], code)
                self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)
        self.auftrag.write_text(kopf + freigabe(heute) + '\n')
        self.assertEqual(self.vor_start(antrieb=True, heute=None)[0], rp.FREI)
        self.auftrag.write_text(kopf + freigabe(heute + timedelta(days=1)) + '\n')
        code, zeilen = self.vor_start(antrieb=True, heute=None)
        self.assertEqual(code, rp.NICHT_FREI)
        self.assertIn('Datum der Freigabe liegt in der Zukunft', zeilen[-1])

    # Dritte Gegenprüfung: diese Überschriften gaben den Antrieb frei
    AUFTRAG_GEGENPRUEFUNG_3 = (
        (f'K-6b – Kette am Jetson prüfen, Antrieb stromlos; danach K-6c {freigabe()}',
         ('(„stromlos“', 'nennt mehr als eine Stufe (K-6b, K-6c)')),
        (f'K-6c – Raumfahrt {freigabe()} – keine Freigabe', ('(„keine“',)),
        (f'K-6c – Raumfahrt {freigabe()} – Freigabe widerrufen', ('(„widerrufen“',)),
        (f'K-6c – Raumfahrt {freigabe()} – Freigabe entzogen', ('(„entzogen“',)),
        (f'K-6c – Raumfahrt {freigabe()} – abgebrochen am 10.12.2026', ('(„abgebrochen“',)),
        (f'K-6c – Raumfahrt {freigabe()} – erledigt', ('(„erledigt“',)),
        (f'K-6c – Raumfahrt {freigabe()} – pausiert', ('(„pausiert“',)),
        (f'K-6c – Raumfahrt {freigabe()} – wartet auf Freigabe', ('(„wartet auf freigabe“',)),
        (f'K-6c – Raumfahrt {freigabe()} – gesperrt', ('(„gesperrt“',)),
    )
    # Starke Sperren (ganze Wörter): auch VOR der Freigabe, wo das Ende allein nicht hilft;
    # (Wendung, so gemeldet)
    SPERRWOERTER = (
        ('kein', 'kein'), ('keine', 'keine'), ('keiner', 'keiner'), ('keinen', 'keinen'),
        ('keinem', 'keinem'), ('keines', 'keines'),
        ('nicht freigegeben', 'nicht freigegeben'),
        ('nicht mehr freigegeben', 'nicht mehr freigegeben'),
        ('noch nicht freigegeben', 'nicht freigegeben'),
        ('nicht freigeben', 'nicht freigeben'), ('nicht freigeschaltet', 'nicht freigeschaltet'),
        ('nicht übergeben', 'nicht übergeben'), ('noch nicht übergeben', 'nicht übergeben'),
        ('nicht erteilt', 'nicht erteilt'), ('Freigabe nicht erteilt', 'nicht erteilt'),
        ('nicht aktiv', 'nicht aktiv'), ('nicht mehr aktiv', 'nicht mehr aktiv'),
        ('nicht starten', 'nicht starten'), ('noch nicht fahren', 'nicht fahren'),
        ('ohne Freigabe', 'ohne freigabe'), ('ohne die Freigabe', 'ohne die freigabe'),
        ('wartet auf Freigabe', 'wartet auf freigabe'),
        ('wartet auf die Freigabe', 'wartet auf die freigabe'),
        ('Freigabe ausstehend', 'freigabe ausstehend'),
        ('Freigabe noch ausstehend', 'freigabe noch ausstehend'),
        ('widerrufen', 'widerrufen'), ('entzogen', 'entzogen'), ('abgebrochen', 'abgebrochen'),
        ('zurückgezogen', 'zurückgezogen'), ('ausgesetzt', 'ausgesetzt'), ('Entwurf', 'entwurf'),
        ('abgeschlossen', 'abgeschlossen'), ('beendet', 'beendet'), ('erledigt', 'erledigt'),
        ('ausgeführt', 'ausgeführt'), ('aufgehoben', 'aufgehoben'), ('abgesagt', 'abgesagt'),
        ('pausiert', 'pausiert'), ('unterbrochen', 'unterbrochen'), ('gestoppt', 'gestoppt'),
        ('gesperrt', 'gesperrt'), ('stromlos', 'stromlos'), ('verschoben', 'verschoben'),
        ('vertagt', 'vertagt'), ('durchgeführt', 'durchgeführt'),
        ('zurückgenommen', 'zurückgenommen'), ('verweigert', 'verweigert'),
        ('abgelaufen', 'abgelaufen'), ('Vorschlag', 'vorschlag'),
        # K-6c (F0): bis zu drei Wörter zwischen „nicht“ und dem Verb, weitere Verben
        ('nicht von Christopher freigegeben', 'nicht von christopher freigegeben'),
        ('nicht von ihm schon freigegeben', 'nicht von ihm schon freigegeben'),
        ('nicht erlaubt', 'nicht erlaubt'), ('nicht gültig', 'nicht gültig'),
        ('nicht genehmigt', 'nicht genehmigt'), ('nicht bestätigt', 'nicht bestätigt'),
        ('nicht zugelassen', 'nicht zugelassen'), ('nicht aktiviert', 'nicht aktiviert'),
        ('gilt nicht', 'gilt nicht'), ('gilt noch nicht', 'gilt noch nicht'),
        ('Freigabe folgt', 'freigabe folgt'), ('Freigabe offen', 'freigabe offen'),
        ('Freigabe durch Christopher folgt', 'freigabe durch christopher folgt'),
        ('erst nach Freigabe', 'erst nach freigabe'),
        ('erst nach der Freigabe', 'erst nach der freigabe'),
        ('ungültig', 'ungültig'), ('storniert', 'storniert'), ('verboten', 'verboten'))

    def test_auftrag_der_dritten_gegenpruefung(self):
        """Ein festes Muster statt einer Liste verbotener Endungen."""
        kopf = rp.AUFTRAG_KOPF
        for titel, teile in self.AUFTRAG_GEGENPRUEFUNG_3:
            with self.subTest(titel=titel):
                gruende = rp.auftrag_gruende(kopf + titel, HEUTE)
                self.assertTrue(gruende)
                for teil in teile:
                    self.assertTrue(any(teil in g for g in gruende), gruende)
                if titel.startswith('K-6c'):
                    # schon das Ende allein sperrt (nach der Freigabe steht noch etwas)
                    self.assertTrue(any('der Titel endet nicht mit der Freigabe' in g
                                        for g in gruende), gruende)
        # weitere Endungen, die keine Sperre brauchen: nach der Freigabe steht etwas
        for rest in ('gestoppt nach NOT-AUS', 'ausgeführt', 'aufgehoben', 'nicht freigeben',
                     'Freigabe noch offen', 'noch ohne Freigabe', 'Entwurf, nicht starten',
                     'unterbrochen', 'ausgesetzt', 'abgeschlossen', 'folgt erst nach Freigabe'):
            with self.subTest(rest=rest):
                gruende = rp.auftrag_gruende(f'{kopf}K-6c – Raumfahrt {freigabe()} – {rest}',
                                             HEUTE)
                self.assertTrue(any('der Titel endet nicht mit der Freigabe' in g
                                    for g in gruende), gruende)
        for wort, gemeldet in self.SPERRWOERTER:
            with self.subTest(wort=wort):
                gruende = rp.auftrag_gruende(f'{kopf}K-6c – Raumfahrt, {wort} {freigabe()}',
                                             HEUTE)
                self.assertEqual(len(gruende), 1, gruende)       # nur die Sperre
                self.assertIn(f'(„{gemeldet}“ in der ersten', gruende[0])
        # ganze Wörter: ein Wort, das nur so anfängt, sperrt nicht
        for titel in ('K-6c – Keinort-Raumfahrt', 'K-6c – Raumfahrt zum Entwurfstisch',
                      'K-6c – Raumfahrt mit beendeter Kartierung'):
            with self.subTest(titel=titel):
                self.assertEqual(rp.auftrag_gruende(f'{kopf}{titel} {freigabe()}', HEUTE), [])
        # der Auftrag K-6b und alles ohne Antrieb bleibt gesperrt
        gruende = rp.auftrag_gruende(f'{kopf}K-6b – Raumfahrt-Start am Roboter prüfen '
                                     '(ohne Antrieb)', HEUTE)
        self.assertTrue(any('ohne Antrieb („ohne antrieb“' in g for g in gruende), gruende)
        # Vor dem Start mit Antrieb: nicht frei
        for titel, _ in self.AUFTRAG_GEGENPRUEFUNG_3:
            with self.subTest(vor_start=titel):
                self.auftrag.write_text(kopf + titel + '\n\nText\n')
                code, zeilen = self.vor_start(antrieb=True)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn('docs/handkartierung/AUFTRAG.md', zeilen[-1])
                self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)

    # Runde 3 (F1): diese Überschriften gaben den Antrieb frei; mit Freigabe und Datum
    # bleiben sie gesperrt (starke Sperre vor der Freigabe)
    AUFTRAG_RUNDE_3 = (
        ('K-6c – Erste Raumfahrt im Labor, noch nicht übergeben', '(„nicht übergeben“'),
        ('K-6c – Erste Raumfahrt im Labor (noch nicht aktiv)', '(„nicht aktiv“'),
        ('K-6c – Erste Raumfahrt im Labor, Freigabe ausstehend', '(„freigabe ausstehend“'),
        ('K-6c – Erste Raumfahrt im Labor, Freigabe nicht erteilt', '(„nicht erteilt“'),
        ('K-6c – Erste Raumfahrt im Labor, Freigabe zurückgenommen', '(„zurückgenommen“'),
        ('K-6c – Erste Raumfahrt im Labor, Freigabe verweigert', '(„verweigert“'),
        ('K-6c – Erste Raumfahrt im Labor, noch nicht fahren', '(„nicht fahren“'),
        ('K-6c – Erste Raumfahrt im Labor, verschoben', '(„verschoben“'),
        ('K-6c – Erste Raumfahrt im Labor, durchgeführt', '(„durchgeführt“'),
        ('K-6c – Vorschlag: Erste Raumfahrt im Labor', '(„vorschlag“'),
        ('K-6c – Erste Raumfahrt im Labor, Antrieb nicht freigeschaltet',
         '(„nicht freigeschaltet“'),
    )
    # natürliche Titel eines Auftrags K-6c bleiben frei (ganze Wörter); die ersten sperrten
    # früher an mehrdeutigen Einzelwörtern
    NATUERLICH_FREI = ('K-6c – Erste Raumfahrt im Labor, Gefahren beachten',
                       'K-6c – Erste Raumfahrt bei offener Labortür, Tür bleibt offen',
                       'K-6c – Raumfahrt noch einmal ins Labor',
                       'K-6c – Raumfahrt, Nahbereichssensoren inaktiv',
                       'K-6c – Raumfahrt, Amadeus folgt dem Flur',
                       'K-6c – Raumfahrt ins Labor, nicht in die Küche',
                       'K-6c – Raumfahrt, Ergebnis ausstehend',
                       'K-6c – Raumfahrt vom Labor in die Küche',
                       'K-6c – Raumfahrt nochmals ins Labor',
                       'K-6c: Raumfahrten Labor und Flur, Antrieb bestromt',
                       'K-6d – Raumfahrt durch den Flur, Nichtraucherzimmer')

    # Runde 4 (F0): mit dem Wegfall von „nicht“, „noch“, „folgt“, „offen“ als Einzelsperre
    # gaben diese Überschriften den Antrieb frei; (X, so gemeldet)
    AUFTRAG_RUNDE_4 = (
        ('Freigabe gilt nicht mehr', 'gilt nicht'),
        ('Freigabe nicht mehr gültig', 'nicht mehr gültig'),
        ('Fahrt nicht erlaubt', 'nicht erlaubt'),
        ('Antrieb nicht aktiviert', 'nicht aktiviert'),
        ('Freigabe nicht bestätigt', 'nicht bestätigt'),
        ('Fahrt noch nicht zugelassen', 'nicht zugelassen'),
        ('noch nicht von Christopher freigegeben', 'nicht von christopher freigegeben'),
        ('Freigabe durch Christopher folgt', 'freigabe durch christopher folgt'),
        ('Freigabe noch offen', 'freigabe noch offen'),
        ('Raumfahrt nicht genehmigt', 'nicht genehmigt'),
        ('Freigabe ungültig', 'ungültig'),
        ('storniert', 'storniert'),
        ('verboten', 'verboten'),
        ('Fahrt erst nach Freigabe', 'erst nach freigabe'))

    def test_auftrag_runde_4_starke_sperren_mit_abstand(self):
        """K-6c (F0): Diese Überschriften gaben den Antrieb frei; jetzt sperren sie.

        Die natürlichen Titel (NATUERLICH_FREI) bleiben frei, auch „nicht in
        die Küche“ und „Amadeus folgt dem Flur“.
        """
        kopf = rp.AUFTRAG_KOPF + 'K-6c – Erste Raumfahrt im Labor, '
        for x, gemeldet in self.AUFTRAG_RUNDE_4:
            with self.subTest(x=x):
                titel = f'{kopf}{x} {freigabe()}'
                self.assertEqual(titel, '# Aktueller Auftrag der Handkartierung: K-6c – Erste '
                                        f'Raumfahrt im Labor, {x} (mit Antrieb, freigegeben am '
                                        '09.12.2026)')
                gruende = rp.auftrag_gruende(titel, HEUTE)
                self.assertEqual(gruende, ['der Auftrag ist nicht freigegeben oder vorbei '
                                           f'(„{gemeldet}“ in der ersten Überschrift von '
                                           'docs/handkartierung/AUFTRAG.md) – ohne festgehaltene '
                                           'Freigabe keine Fahrt'])
                self.auftrag.write_text(titel + '\n\nText\n')
                code, zeilen = self.vor_start(antrieb=True)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn(f'„{gemeldet}“', zeilen[-1])
                self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)
        for titel in self.NATUERLICH_FREI:
            with self.subTest(frei=titel):
                self.assertEqual(rp.auftrag_gruende(
                    f'{rp.AUFTRAG_KOPF}{titel} {freigabe()}', HEUTE), [])

    def test_auftrag_genau_eine_datierte_freigabe(self):
        """K-6c (F0): Mehr als eine Freigabe in der Überschrift ist ein Grund."""
        kopf = rp.AUFTRAG_KOPF + 'K-6c – Erste Raumfahrt im Labor '
        gestern = freigabe(HEUTE - timedelta(days=1))
        for titel, mal in (
                (f'{kopf}{gestern} {freigabe()}', 2),
                (f'{kopf}{freigabe()} {freigabe()}', 2),
                (f'{kopf}{gestern}, {gestern} {freigabe()}', 3),
                # auch eine zweite, nicht genau geschriebene Freigabe
                (f'{kopf}(mit Antrieb, freigegeben am 1.12.2026) {freigabe()}', 2),
                (f'{kopf}freigegeben am 01.12.2026 {freigabe()}', 2),
                (f'{kopf}FREIGEGEBEN  AM 01.12.2026 {freigabe()}', 2)):
            with self.subTest(titel=titel):
                gruende = rp.auftrag_gruende(titel, HEUTE)
                self.assertEqual(gruende, [
                    f'die erste Überschrift nennt mehr als eine Freigabe („freigegeben am“ '
                    f'{mal}-mal) – ein Auftrag mit Antrieb nennt genau eine datierte Freigabe '
                    '„(mit Antrieb, freigegeben am TT.MM.JJJJ)“ am Ende des Titels '
                    '(docs/handkartierung/AUFTRAG.md)'])
                self.auftrag.write_text(titel + '\n')
                code, zeilen = self.vor_start(antrieb=True)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn('mehr als eine Freigabe', zeilen[-1])
        # genau eine: frei
        self.assertEqual(rp.auftrag_gruende(kopf + freigabe(), HEUTE), [])
        self.assertEqual(rp.auftrag_gruende(kopf.replace('im Labor', 'freigegebener Raum')
                                            + freigabe(), HEUTE), [])

    def test_auftrag_starke_sperren_statt_mehrdeutiger_woerter(self):
        """K-6c: Mehrdeutige Einzelwörter sperren nicht mehr, die starken Sperren schon."""
        kopf = rp.AUFTRAG_KOPF
        self.assertEqual(rp.AUFTRAG_FREIE_WOERTER, ('noch', 'nicht', 'offen', 'folgt',
                                                    'gefahren', 'inaktiv', 'ausstehend'))
        for wort in rp.AUFTRAG_FREIE_WOERTER:
            with self.subTest(frei=wort):
                self.assertIsNone(rp.AUFTRAG_SPERRE.search(rp.auftrag_normal(
                    f'Raumfahrt, {wort} Labor')))
                self.assertEqual(rp.auftrag_gruende(
                    f'{kopf}K-6c – Raumfahrt, {wort} {freigabe()}', HEUTE), [])
        # der Titel aus dem Auftrag dieser Runde
        titel = f'{kopf}K-6c – Erste Raumfahrt im Labor, Gefahren beachten {freigabe()}'
        self.assertEqual(rp.auftrag_gruende(titel, HEUTE), [])
        self.auftrag.write_text(titel + '\n\nText\n')
        self.assertEqual(self.vor_start(antrieb=True)[0], rp.FREI)
        for titel in self.NATUERLICH_FREI:
            with self.subTest(frei=titel):
                self.assertEqual(rp.auftrag_gruende(f'{kopf}{titel} {freigabe()}', HEUTE), [])
                self.auftrag.write_text(f'{kopf}{titel} {freigabe()}\n')
                self.assertEqual(self.vor_start(antrieb=True)[0], rp.FREI)
                # ohne datierte Freigabe nie frei
                self.assertTrue(rp.auftrag_gruende(f'{kopf}{titel} (mit Antrieb)', HEUTE))
        for titel, teil in self.AUFTRAG_RUNDE_3:
            with self.subTest(titel=titel):
                gruende = rp.auftrag_gruende(f'{kopf}{titel} {freigabe()}', HEUTE)
                self.assertEqual(len(gruende), 1, gruende)
                self.assertIn('der Auftrag ist nicht freigegeben oder vorbei ' + teil, gruende[0])
                self.auftrag.write_text(f'{kopf}{titel} {freigabe()}\n\nText\n')
                code, zeilen = self.vor_start(antrieb=True)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn('docs/handkartierung/AUFTRAG.md', zeilen[-1])
                self.assertEqual(self.vor_start(antrieb=False)[0], rp.FREI)
        # mehrere Sperren: alle genannt, in der Reihenfolge der Überschrift
        gruende = rp.auftrag_gruende(f'{kopf}K-6c – Raumfahrt, noch nicht freigegeben, '
                                     f'Freigabe ausstehend {freigabe()}', HEUTE)
        self.assertEqual(len(gruende), 1, gruende)
        self.assertIn('(„nicht freigegeben“, „freigabe ausstehend“ in der ersten', gruende[0])

    def test_stufe_nur_vor_leerraum_oder_doppelpunkt(self):
        """Runde 3 (F3): Nach der Stufe folgt Leerraum oder ein Doppelpunkt.

        Mit dem früheren Muster r'k-6[a-z]?\\b' galten diese drei als Stufe
        K-6 (Wortgrenze vor „–“, „.“ und „/“) und gaben den Antrieb frei.
        """
        kopf = rp.AUFTRAG_KOPF
        f = freigabe()
        for titel in (f'K-6c–Raumfahrt {f}', f'K-6c. – Raumfahrt {f}', f'K-6.3 – Raumfahrt {f}',
                      f'K-6c/ Raumfahrt {f}', f'K-6c-Raumfahrt {f}'):
            with self.subTest(titel=titel):
                gruende = rp.auftrag_gruende(kopf + titel, HEUTE)
                self.assertEqual(len(gruende), 1, gruende)
                self.assertIn('der aktuelle Auftrag ist keiner der Stufe K-6 (der Titel beginnt '
                              'nicht mit K-6, K-6a …', gruende[0])
                self.assertIsNone(rp.AUFTRAG_STUFE.match(rp.auftrag_normal(titel)))
        for titel in (f'K-6c – Raumfahrt {f}', f'K-6c: Raumfahrt {f}', f'K-6 – Raumfahrt {f}',
                      f'K-6c {f}', f'K-6c\tRaumfahrt {f}'):
            with self.subTest(frei=titel):
                self.assertEqual(rp.auftrag_gruende(kopf + titel, HEUTE), [])

    def test_auftrag_der_gegenpruefung_vor_dem_start(self):
        """Die drei Überschriften der Gegenprüfung gaben den Antrieb frei; jetzt nicht frei."""
        f = freigabe()
        for zeile in (f'# Aktueller Auftrag der Handkartierung: K-3b – Nachkartieren {f}, '
                      'danach Fahrziele für K-6 setzen',
                      f'# Aktueller Auftrag der Handkartierung: K-6c – Raumfahrt {f} – '
                      'noch nicht freigegeben',
                      f'# Kein aktueller Auftrag: K-6c {f} ist abgeschlossen',
                      # das alte Muster ohne Datum
                      '# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor '
                      '(mit Antrieb)'):
            with self.subTest(zeile=zeile):
                self.auftrag.write_text(zeile + '\n\nText\n')
                code, zeilen = self.vor_start(antrieb=True)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn('docs/handkartierung/AUFTRAG.md', zeilen[-1])
        self.auftrag.write_text('# Aktueller Auftrag der Handkartierung: K-6c – Erste '
                                f'Raumfahrt im Labor {f}\n')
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
                    'k2c': 'ohne antrieb', 'k3': 'keiner der Stufe K-6', 'k6a': 'ohne antrieb',
                    'k6b': 'ohne antrieb', 'k6b2': 'ohne antrieb'}
        for datei in archiv:
            titel = rp.auftrag_titel(datei)
            gruende = rp.auftrag_gruende(titel)
            # auch an jedem Tag der Freigabefrist: nie frei
            for tage in range(rp.FREIGABE_TAGE + 2):
                self.assertTrue(rp.auftrag_gruende(titel, HEUTE + timedelta(days=tage)), titel)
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
            # festes Muster: genau eine Stufe am Anfang, die datierte Freigabe am Ende
            ende = re.fullmatch(r'# aktueller auftrag der handkartierung: k-6[a-z]?[\s:].*'
                                r'\(mit antrieb, freigegeben am ([0-9]{2})\.([0-9]{2})\.'
                                r'([0-9]{4})\)', normal)
            erlaubt = (ende is not None
                       and len(re.findall(r'\bk\s?-?\s?\d', normal)) == 1
                       and len(re.findall(r'\bfreigegeben am\b', normal)) == 1
                       and rp.AUFTRAG_SPERRE.search(normal) is None
                       and not any(w in normal for w in rp.AUFTRAG_OHNE_ANTRIEB))
            if erlaubt:
                try:
                    tag = date(*(int(x) for x in reversed(ende.groups())))
                except ValueError:
                    erlaubt = False
                else:
                    erlaubt = 0 <= (date.today() - tag).days <= rp.FREIGABE_TAGE
            self.assertEqual(not gruende, erlaubt, titel)
        if '(ohne antrieb)' in normal or 'freigegeben am' not in normal:
            self.assertTrue(gruende, titel)     # ohne Antrieb oder ohne datierte Freigabe nie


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
        self.auftrag.write_text(f'# Aktueller Auftrag der Handkartierung: K-6c {freigabe()}\n')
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
            # Dritte Gegenprüfung: Ziele, Lagen und wartende Kunden der Aktionen
            ({rp.ZIELTHEMA: (['_ros2cli_4711'], [])}, [], '/goal_pose sendet schon: _ros2cli_4711'),
            ({rp.ZIELTHEMA: (['rviz'], [])}, [], '/goal_pose sendet schon: rviz'),
            ({rp.STARTLAGE: (['_ros2cli_4711'], [])}, [],
             '/initialpose sendet schon: _ros2cli_4711'),
            ({rp.STARTLAGE: (['global_scan_localizer'], [])}, [],
             '/initialpose sendet schon: global_scan_localizer'),
        )
        for endpunkte_, knoten, erwartet in faelle:
            with self.subTest(erwartet=erwartet):
                def graph(sekunden, e=endpunkte_, k=knoten):
                    return {'endpunkte': e, 'knoten': k, 'aktionskunden': keine_aktionskunden()}
                code, zeilen = self.vor_start(graph=graph)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn(erwartet, zeilen[-1])
        # ein wartendes „ros2 action send_goal“ (Kunde ohne Server) und ohne Angaben
        senden = '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose'
        for kunden, erwartet in (
                (dict(keine_aktionskunden(), **{'/navigate_to_pose': ([senden], [senden])}),
                 f'die Aktion /navigate_to_pose hat schon Kunden: {senden} (ein Ziel ginge an '
                 'Nav2, sobald es läuft)'),
                (dict(keine_aktionskunden(), **{'/navigate_through_poses': ([], ['rviz'])}),
                 'die Aktion /navigate_through_poses hat schon Kunden: rviz'),
                ({'/navigate_to_pose': ([], [])},
                 'Kunden der Aktion /navigate_through_poses nicht prüfbar'),
                (None, 'Kunden der Aktion /navigate_to_pose nicht prüfbar')):
            with self.subTest(kunden=kunden):
                def graph(sekunden, kunden=kunden):
                    return dict(self.ruhiges_netz(sekunden), aktionskunden=kunden)
                code, zeilen = self.vor_start(graph=graph)
                self.assertEqual(code, rp.NICHT_FREI)
                self.assertIn(erwartet, zeilen[-1])
        # mitlesende Werkzeuge auf /cmd_vel sind erlaubt, auch ein beobachtender Raumauftrag
        code, _ = self.vor_start(graph=lambda s: {'endpunkte': {'/cmd_vel': (
            [], ['_ros2cli_3', 'kartiersitzung_zustand_ab', 'raumauftrag_ab12cd34'])},
            'knoten': ['raumauftrag_ab12cd34'], 'aktionskunden': keine_aktionskunden()})
        self.assertEqual(code, rp.FREI)

    def test_sendendes_ros2_kommando_steht_bei_den_anderen(self):
        """Vor dem Start: ein lesendes ros2-Kommando ist unsichtbar, ein sendendes wird genannt."""
        code, zeilen = self.vor_start()
        self.assertEqual(code, rp.FREI)
        self.assertIn('Knoten der Raumfahrt im Netz: keine; andere: rviz', zeilen)
        netz = self.ruhiges_netz(0)
        netz['knoten_angaben']['_ros2cli_9'] = dict(NUR_LESEN, sendet=['/chatter'])
        code, zeilen = self.vor_start(graph=lambda s: netz)
        self.assertEqual(code, rp.FREI, zeilen[-1])            # /chatter stört nicht
        self.assertIn('Knoten der Raumfahrt im Netz: keine; andere: _ros2cli_9, rviz', zeilen)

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
        """ANDERS sperrt nur bei Fahrtor, Missionsdienst, Profil und Baum der Raumfahrt;
        sonst bleibt es ein Hinweis."""
        self.assertEqual(rp.VERGLEICH_PFLICHT, ('Fahrtor', 'Missionsdienst',
                                                'Raumfahrt-Profil', 'Raumfahrt-Baum'))
        self.assertLessEqual(set(rp.VERGLEICH_PFLICHT), {name for name, *_ in rp.VERGLEICHE})
        site = 'lib/python3.10/site-packages/'
        faelle = (
            ('robot_navigation', site + 'robot_navigation/cmd_vel_mission_gate.py', 'Fahrtor'),
            ('mission_manager', site + 'mission_manager/mission_manager_node.py',
             'Missionsdienst'),
            # Umfahren Schritt a: ein Release vor e8cf429/584ee46 und der Baum
            ('robot_bringup', 'share/robot_bringup/config/nav2_raumfahrt.yaml',
             'Raumfahrt-Profil'),
            ('mission_manager',
             'share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml',
             'Raumfahrt-Baum'),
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
                self.assertIn('colcon build --packages-select robot_navigation mission_manager '
                              'robot_bringup', zeilen[-1])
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
#  Paket Wiederfinden: verlangte Stufe (--wiederfinden)
# ---------------------------------------------------------------------------

SCHALTER_LOK = ('global_scan_localizer', 'continuous_pose_check')
STANDARD = object()


def kern_konstanten(*namen):
    """Werte der genannten Konstanten aus raumfahrt_kern.launch.py (ohne launch)."""
    import ast
    datei = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
    werte = {}
    for knoten in ast.parse(datei.read_text(encoding='utf-8')).body:
        if (isinstance(knoten, ast.Assign) and len(knoten.targets) == 1
                and isinstance(knoten.targets[0], ast.Name) and knoten.targets[0].id in namen):
            werte[knoten.targets[0].id] = ast.literal_eval(knoten.value)
    return tuple(werte[name] for name in namen)


def probe(**mehr):
    """Eine Probe der laufenden Lageprüfung wie global_scan_localizer (_pose_check_payload);
    Lage und beste Lage sind die erfundenen Koordinaten (sie dürfen nie in einer Ausgabe stehen)."""
    daten = {'schema_version': 1, 'ok': True, 'sequence': 7, 'map_fingerprint': FP,
             'global_initialization_generation': 1, 'global_initialization_id': 'auftrag-1',
             'verdict': 'confirmed', 'path': 'direct', 'reason': '',
             'pose': {'x_m': LAGE[0], 'y_m': LAGE[1], 'yaw_rad': 0.5},
             'best': {'x_m': LAGE[0], 'y_m': LAGE[1], 'yaw_rad': 0.5},
             'offset_m': 0.0, 'offset_yaw_deg': 0.0, 'compute_ms': 41.7, 'time': 1.0}
    daten.update(mehr)
    return daten


SCHALTER_WAECHTER = ('localization_guard', 'continuous_pose_check')
SCHALTER_SCHATTEN = ('localization_guard', 'unbidden_motion_watch')
SCHALTER_MISSION = ('mission_manager', 'report_localization_state')
FEHLT = object()


def schalter_fuer(stufe, darunter=False):
    """Alle Schalter so, wie sie zur Stufe passen (darunter: Wert unterhalb ihrer Stufe)."""
    rang = rp.wiederfinden_rang(stufe)
    schalter = {(k, n): (True if rang >= rp.wiederfinden_rang(ab) else darunter)
                for k, n, ab in rp.stufenschalter(stufe)}
    schalter.update({(k, n): soll for k, n, soll, ab in rp.WIEDERFINDEN_WERTE
                     if rang >= rp.wiederfinden_rang(ab)})
    return schalter


def mit_schalter(stufe, paar, wert):
    """schalter_fuer(stufe) mit einem anderen Wert für ``paar`` (FEHLT: keine Antwort)."""
    schalter = schalter_fuer(stufe)
    if wert is FEHLT:
        del schalter[paar]
    else:
        schalter[paar] = wert
    return schalter


def waechter_status(phase='localized', art='confirmed', grund=None, bewegungen=0):
    """Status des Wächters mit den Blöcken der Stufe pruefen (localization_guard,
    _pose_check_status und _unbidden_motion_status; ohne Lage)."""
    return {'state': 'localized' if phase == 'localized' else 'converging',
            'global_initialization': 'completed', 'reasons': [] if grund is None else [grund],
            'phase': phase, 'loss': {'kind': 'none' if phase == 'localized' else art,
                                     'reason': grund},
            'pose_check': {'kind': art, 'reason': grund, 'lost': phase == 'lost',
                           'verdict': 'confirmed', 'age_seconds': 0.2},
            'continuity': {'epoch': 'e1' if phase == 'localized' else None},
            'unbidden_motion': {'affects_release': False, 'triggers': bewegungen,
                                'movements': bewegungen, 'last': None}}


def waechter_status_suchen(phase='localized', ablauf=None, gescheitert=0, fall=1,
                           art='confirmed', grund=None, bewegungen=0, fehler=None):
    """Status des Wächters mit dem Block der Stufe suchen (localization_guard,
    _relocalization_status; ``phase`` aus dem Ablauf, ``ablauf`` sein Text; ohne Lage)."""
    status = waechter_status(phase, art, grund, bewegungen)
    status['relocalization'] = {
        'phase': phase, 'cause': None if phase == 'localized' else 'refuted', 'reason': ablauf,
        'episode': fall, 'failed_orders': gescheitert, 'orders_max': 2, 'look_around_step': 0,
        'look_around_steps': None, 'help_reason': None, 'help_text': None,
        'hold': phase in ('lost', 'view_blocked', 'pausing', 'looking_around', 'needs_help'),
        'displacement_suspected': False, 'order': 'none', 'order_result': None,
        'check_verdict': 'confirmed', 'search_possible_here': True, 'standing': True,
        'initial_start': False, 'error': fehler,
        'local_costmap_clear': {'service': '/local_costmap/clear_entirely_local_costmap',
                                'requests': 0, 'failures': 0, 'result': None, 'reason': None,
                                'detail': None, 'age_seconds': None}}
    return status


def wiederfinden_beobachtung(stufe, antrieb=False, schalter=STANDARD, sender=STANDARD,
                             lagepruefung=STANDARD, stetigkeit=STANDARD, leser=STANDARD):
    """gute_beobachtung mit der Einstellung, die zur Stufe passt (Abweichungen einzeln).

    ``schalter``: ein Wert gilt für den Schalter des Lokalisierers (die übrigen
    passen zur Stufe), ein Wörterbuch ist die ganze Belegung. ``sender``:
    Sender der Lageprüfung, ``stetigkeit``: Sender der Kennung, ``leser``:
    zusätzliche Empfänger (Wächter auf /cmd_vel_nav, mission_manager auf
    /localization/status_json) als Liste von (Thema, Knoten).
    """
    b = gute_beobachtung(antrieb)
    rang = rp.wiederfinden_rang(stufe)
    an = rang >= rp.wiederfinden_rang('beobachten')
    pruefen = rang >= rp.wiederfinden_rang('pruefen')
    if isinstance(schalter, dict):
        b['wiederfinden_schalter'] = dict(schalter)
    else:
        b['wiederfinden_schalter'] = schalter_fuer(stufe)
        if schalter is not STANDARD:
            b['wiederfinden_schalter'][SCHALTER_LOK] = schalter
    sender = (['global_scan_localizer'] if an else []) if sender is STANDARD else sender
    if sender:
        b['endpunkte'][rp.LAGEPRUEFUNG] = (list(sender), [])
    stetigkeit = (['localization_guard'] if pruefen else []) if stetigkeit is STANDARD \
        else stetigkeit
    if stetigkeit:
        b['endpunkte'][rp.STETIGKEIT] = (list(stetigkeit), [])
    leser = ([('/cmd_vel_nav', 'localization_guard'), (rp.WAECHTERSTATUS, 'mission_manager')]
             if pruefen else []) if leser is STANDARD else leser
    for thema, knoten in leser:
        sender_, empfaenger = b['endpunkte'].get(thema, ([], []))
        b['endpunkte'][thema] = (list(sender_), list(empfaenger) + [knoten])
    if pruefen:
        b['lok_status'] = waechter_status()
    if rang >= rp.wiederfinden_rang('suchen'):
        b['lok_status'] = waechter_status_suchen()
        b['glaetter_protokoll']['starts'][0]['waechter'] = dict(WAECHTER_NULL)
    b['lagepruefung'] = (probe() if an else None) if lagepruefung is STANDARD else lagepruefung
    b['lagepruefung_alter_s'] = 0.3 if b['lagepruefung'] is not None else None
    return b


class WiederfindenStufeTest(unittest.TestCase):
    """Die verlangte Stufe (Argument) gegen die laufende Einstellung; aus wie vor dem Paket."""

    ZEILE_BEOBACHTEN = ('Wiederfinden-Stufe: beobachten wie verlangt (global_scan_localizer '
                        'continuous_pose_check true; laufende Lageprüfung nur als Status, niemand '
                        'handelt danach)')
    LAGEPRUEFUNG = 'Lageprüfung (Stufe beobachten, niemand handelt danach): '

    def bewerte(self, b, *argumente):
        bereit, zeilen = rp.bewerte_zustand(b, *argumente)
        ohne_koordinaten(self, '\n'.join(zeilen))
        return bereit, zeilen

    def test_stufen_schalter_und_thema_wie_im_stand(self):
        # Stufen, gebaute Stufen, Schalter und „nur ohne Antrieb“ wie im Kern
        self.assertEqual((rp.WIEDERFINDEN_STUFEN, rp.WIEDERFINDEN_GEBAUT),
                         StartskriptTest.kern_stufen())
        kern_schalter, nur_ohne, kern_knoten, kern_werte = kern_konstanten(
            'WIEDERFINDEN_SCHALTER', 'WIEDERFINDEN_NUR_OHNE_ANTRIEB', 'UMSEHEN_KNOTEN',
            'WIEDERFINDEN_WERTE')
        self.assertEqual(rp.WIEDERFINDEN_NUR_OHNE_ANTRIEB, nur_ohne)
        self.assertEqual(rp.WIEDERFINDEN_NUR_OHNE_ANTRIEB, ('pruefen',))
        self.assertEqual(rp.WIEDERFINDEN_SCHALTER,
                         tuple((k, n, ab) for ab, k, n in kern_schalter))
        self.assertEqual(rp.WIEDERFINDEN_SCHALTER, (
            ('global_scan_localizer', 'continuous_pose_check', 'beobachten'),
            ('localization_guard', 'continuous_pose_check', 'pruefen'),
            ('localization_guard', 'unbidden_motion_watch', 'pruefen'),
            ('mission_manager', 'report_localization_state', 'pruefen'),
            ('localization_guard', 'auto_relocalization', 'suchen'),
            ('localization_guard', 'allow_look_around', 'umsehen'),
            ('global_scan_localizer', 'several_views', 'selbst'),
            ('global_scan_localizer', 'settle_pose', 'selbst'),
            ('localization_guard', 'several_views', 'selbst'),
            ('localization_guard', 'persistent_search', 'selbst'),
            ('localization_look_around', 'forward_step', 'selbst'),
            ('cmd_vel_mission_gate', 'allow_look_around_step', 'selbst')))
        # Werte der Stufe selbst: wie der Kern, je mit ihrer Art
        self.assertEqual(rp.WIEDERFINDEN_WERTE,
                         tuple((k, n, wert, ab) for ab, k, n, wert in kern_werte))
        self.assertEqual(rp.WIEDERFINDEN_WERTE, (
            ('global_scan_localizer', 'maximum_attempts_per_reset', 3, 'selbst'),
            ('localization_look_around', 'drive_status_topic', '/fusion/hwt601/status_json',
             'selbst')))
        self.assertEqual(rp.VOLLSCAN_VERSUCHE_SELBST, 3)
        # Knoten, die das Paket anlegt: wie der Kern (UMSEHEN_KNOTEN ab umsehen)
        self.assertEqual(rp.WIEDERFINDEN_KNOTEN, {kern_knoten: 'umsehen'})
        self.assertEqual(rp.UMSEHEN_KNOTEN, 'localization_look_around')
        self.assertEqual(set(rp.WIEDERFINDEN_WIRKUNG), set(rp.WIEDERFINDEN_GEBAUT) - {'aus'})
        # (der Umsehen-Knoten läuft mit aus nicht und wird dort nicht gefragt)
        self.assertEqual(set(rp.WIEDERFINDEN_BELEG), {k for k, _n, _ab in rp.WIEDERFINDEN_SCHALTER}
                         - set(rp.WIEDERFINDEN_KNOTEN))
        self.assertEqual(set(rp.LAGEPRUEFUNG_KOPF), set(rp.WIEDERFINDEN_GEBAUT) - {'aus'})
        # Schalter und Themen stehen so in den Knoten dieses Stands
        navigation = REPO / 'src' / 'robot_navigation' / 'robot_navigation'
        quellen = {'global_scan_localizer': navigation / 'global_scan_localizer.py',
                   'localization_guard': navigation / 'localization_guard.py',
                   'localization_look_around': navigation / 'localization_look_around.py',
                   'cmd_vel_mission_gate': navigation / 'cmd_vel_mission_gate.py',
                   'mission_manager': (REPO / 'src' / 'mission_manager' / 'mission_manager'
                                       / 'mission_manager_node.py')}
        texte = {k: p.read_text(encoding='utf-8') for k, p in quellen.items()}
        for knoten, name, _ab in rp.WIEDERFINDEN_SCHALTER:
            self.assertRegex(texte[knoten],
                             rf"(declare_parameter\(|parameter\()\s*'{name}', False[,)]")
        self.assertIn(f"'pose_check_status_topic', '{rp.LAGEPRUEFUNG}')",
                      texte['global_scan_localizer'])
        self.assertIn(f"'continuity_topic', '{rp.STETIGKEIT}')", texte['localization_guard'])
        self.assertIn("self.declare_parameter('gate_output_topic', '/cmd_vel_nav')",
                      texte['localization_guard'])
        self.assertIn(f"'localization_status_topic', '{rp.WAECHTERSTATUS}')",
                      texte['mission_manager'])
        self.assertEqual(rp.WIEDERFINDEN_QUELLEN, {
            '/localization/pose_check_json': ('global_scan_localizer', 'beobachten'),
            '/localization/continuity_epoch': ('localization_guard', 'pruefen'),
            '/localization/look_around_window': ('localization_guard', 'umsehen'),
            '/localization/look_around_json': ('localization_look_around', 'umsehen')})
        # Themen des Umsehens: so in Wächter und Umsehen-Knoten dieses Stands
        umsehen = (navigation / 'localization_look_around.py').read_text(encoding='utf-8')
        self.assertIn(f"'look_around_window_topic', '{rp.UMSEHEN_FENSTER}')",
                      texte['localization_guard'])
        self.assertIn(f"'look_around_status_topic', '{rp.UMSEHEN_STATUS}')",
                      texte['localization_guard'])
        self.assertIn(f"parameter('window_topic', '{rp.UMSEHEN_FENSTER}')", umsehen)
        self.assertIn(f"parameter('status_topic', '{rp.UMSEHEN_STATUS}')", umsehen)
        self.assertIn(f"NODE_NAME = '{rp.UMSEHEN_KNOTEN}'", umsehen)
        self.assertIn(f"REASON_REAR_UNSEEN = '{rp.UMSEHEN_ABGELEHNT}'", umsehen)
        self.assertEqual(rp.WIEDERFINDEN_EMPFAENGER, {
            '/cmd_vel_nav': ('localization_guard', 'pruefen'),
            '/localization/status_json': ('mission_manager', 'pruefen')})
        # die Liste von vor dem Paket bleibt (mit aus gilt sie unverändert)
        self.assertEqual(rp.ERWARTETE_EMPFAENGER['/cmd_vel_nav'], ('velocity_smoother',))
        self.assertEqual(rp.erwartete_empfaenger('/cmd_vel_nav'), ('velocity_smoother',))
        self.assertEqual(rp.erwartete_empfaenger('/cmd_vel_nav', 'beobachten'),
                         ('velocity_smoother',))
        self.assertEqual(rp.erwartete_empfaenger('/cmd_vel_nav', 'pruefen'),
                         ('velocity_smoother', 'localization_guard'))
        kern = (REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py').read_text(
            encoding='utf-8')
        self.assertIn("parameters=parameter(schalter('global_scan_localizer'))", kern)
        for _name, paket, muster, eigen, ab in rp.WIEDERFINDEN_VERGLEICHE:
            self.assertTrue((REPO / eigen).is_file(), eigen)
            self.assertTrue(muster.startswith(f'*/{paket}/'), muster)
            self.assertTrue(eigen.startswith(f'src/{paket}/{paket}/'), eigen)
            self.assertIn(ab, rp.WIEDERFINDEN_GEBAUT)
        # nicht zugleich in VERGLEICHE und nie in VERGLEICH_PFLICHT (Pflicht nur ab der Stufe)
        namen = {name for name, *_ in rp.WIEDERFINDEN_VERGLEICHE}
        self.assertFalse(namen & {name for name, *_ in rp.VERGLEICHE})
        self.assertFalse(namen & set(rp.VERGLEICH_PFLICHT))
        # Pflicht ab pruefen: der Wächter (Schutzbereich), seine Halteregel, die Urteile der
        # Lageprüfung, der Lokalisierer, der sie bildet, und die Annahmeregel des
        # Missionsdienstes (Gegenprüfung D1); ab suchen auch der Wiederfinden-Ablauf (er hält
        # die Freigabe zusätzlich)
        self.assertEqual(rp.WIEDERFINDEN_PFLICHT,
                         {'Wächter': 'pruefen', 'Lokalisierungsvertrag': 'pruefen',
                          'Lageprüfung': 'pruefen', 'Lokalisierer': 'pruefen',
                          'Missionsregeln': 'pruefen', 'Wiederfinden-Ablauf': 'suchen',
                          'Drehbereich': 'umsehen', 'Umsehen-Knoten': 'umsehen',
                          # KONZEPT 10.42: welche Lage an AMCL geht
                          'Vollscan-Abgleich': 'selbst', 'Mehrere Ansichten': 'selbst',
                          'Suchbeleg': 'selbst', 'Nachrücken': 'selbst'})
        # jede Datei des Pakets ist ab pruefen Pflicht, nur der Ablauf erst ab suchen
        self.assertEqual({name for name, *_ in rp.WIEDERFINDEN_VERGLEICHE},
                         set(rp.WIEDERFINDEN_PFLICHT) - {'Wächter'})
        alle = namen | {name for name, *_ in rp.VERGLEICHE}
        self.assertLessEqual(set(rp.WIEDERFINDEN_PFLICHT), alle)
        self.assertNotIn('Wächter', rp.VERGLEICH_PFLICHT)          # mit aus nur ein Hinweis
        self.assertIn('class PoseCheckHold', (navigation / 'localization_contract.py').read_text(
            encoding='utf-8'))

    def test_aus_wie_vor_dem_paket(self):
        """Heutige Testdaten (ohne die neuen Schlüssel) und jede passende Einstellung mit aus:
        dieselben Zeilen wie ohne Argument, BEREIT."""
        for antrieb, erwartet in ((False, None), (True, True)):
            vorher = rp.bewerte_zustand(gute_beobachtung(antrieb), erwartet)
            self.assertTrue(vorher[0], vorher[1][-1])
            for wert in (False, rp.NICHT_DEKLARIERT):
                b = wiederfinden_beobachtung('aus', antrieb, schalter=wert)
                with self.subTest(antrieb=antrieb, wert=wert):
                    self.assertEqual(self.bewerte(b, erwartet), vorher)
                    self.assertEqual(self.bewerte(b, erwartet, 'aus'), vorher)
            self.assertEqual(self.bewerte(gute_beobachtung(antrieb), erwartet, 'aus'), vorher)
        _, zeilen = self.bewerte(wiederfinden_beobachtung('aus'))
        self.assertFalse([z for z in zeilen if 'Wiederfinden-Stufe' in z or 'Lageprüfung' in z])

    def test_aus_aber_hoehere_stufe_laeuft(self):
        bereit, zeilen = self.bewerte(wiederfinden_beobachtung('beobachten'), None, 'aus')
        self.assertFalse(bereit)
        self.assertIn('verlangt Wiederfinden-Stufe aus, es läuft Stufe beobachten: '
                      'global_scan_localizer continuous_pose_check true statt nicht deklariert '
                      'oder false', zeilen[-1])
        self.assertIn('/localization/pose_check_json sollte niemand (Stufe aus) senden, senden: '
                      'global_scan_localizer', zeilen[-1])
        self.assertIn('Wiederfinden-Stufe: NICHT wie verlangt – global_scan_localizer '
                      'continuous_pose_check true statt nicht deklariert oder false', zeilen)
        # schon ein Sender allein (etwa ein Werkzeug) ist ein Grund
        b = wiederfinden_beobachtung('aus', sender=['_ros2cli_4711'])
        bereit, zeilen = self.bewerte(b, None, 'aus')
        self.assertFalse(bereit)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: /localization/pose_check_json sollte niemand '
                                     '(Stufe aus) senden, senden: _ros2cli_4711')

    # Schalter des Lokalisierers nicht lesbar (die übrigen passen): FEHLT = keine Antwort
    NICHT_LESBAR = ((FEHLT, 'nicht lesbar'), (None, 'nicht lesbar'),
                    ('true', "nicht lesbar ('true')"), (1, 'nicht lesbar (1)'))

    def test_nicht_lesbar_ist_ab_beobachten_ein_grund(self):
        for wert, text in self.NICHT_LESBAR:
            with self.subTest(wert=wert):
                b = wiederfinden_beobachtung('beobachten')
                b['wiederfinden_schalter'] = mit_schalter('beobachten', SCHALTER_LOK, wert)
                bereit, zeilen = self.bewerte(b, None, 'beobachten')
                self.assertFalse(bereit)
                self.assertIn('verlangt Wiederfinden-Stufe beobachten, es läuft eine gemischte '
                              'oder nicht lesbare Einstellung: global_scan_localizer '
                              f'continuous_pose_check {text} statt', zeilen[-1])

    def test_nicht_lesbar_mit_aus_nur_ein_hinweis(self):
        """Befund 4 der Gegenprüfung: Vor dem Paket fragte das Werkzeug den Lokalisierer
        nie; antwortet er nicht binnen der Frist (etwa während einer Vollscan-Suche), ist
        das mit aus kein neuer Grund, nur ein Hinweis vor der letzten Zeile. Die Zeilen
        sonst wie vor dem Paket; true und ein Sender bleiben Gründe."""
        for antrieb, erwartet in ((False, None), (True, True)):
            vorher = rp.bewerte_zustand(gute_beobachtung(antrieb), erwartet)
            for wert, text in self.NICHT_LESBAR:
                with self.subTest(antrieb=antrieb, wert=wert):
                    b = wiederfinden_beobachtung('aus', antrieb)
                    b['wiederfinden_schalter'] = mit_schalter('aus', SCHALTER_LOK, wert)
                    bereit, zeilen = self.bewerte(b, erwartet, 'aus')
                    self.assertTrue(bereit, zeilen[-1])
                    self.assertEqual(zeilen[-1], vorher[1][-1])
                    hinweis = (f'HINWEIS: Wiederfinden-Schalter global_scan_localizer '
                               f'continuous_pose_check {text} – mit Stufe aus kein Grund '
                               '(geprüft: Sender von /localization/pose_check_json)')
                    self.assertEqual(zeilen.count(hinweis), 1)
                    self.assertEqual([z for z in zeilen if z != hinweis], vorher[1])
            # Antwortet keiner der drei Knoten (Wächter und mission_manager fragt das Werkzeug
            # seit pruefen auch, den Wächter seit suchen auch nach auto_relocalization): je
            # Schalter ein Hinweis mit dem Beleg, sonst wie vor dem Paket
            b = wiederfinden_beobachtung('aus', antrieb, schalter={})
            bereit, zeilen = self.bewerte(b, erwartet, 'aus')
            self.assertTrue(bereit, zeilen[-1])
            hinweise = [z for z in zeilen if z.startswith('HINWEIS: Wiederfinden-Schalter')]
            self.assertEqual(hinweise, [
                'HINWEIS: Wiederfinden-Schalter global_scan_localizer continuous_pose_check '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/pose_check_json)',
                'HINWEIS: Wiederfinden-Schalter localization_guard continuous_pose_check '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)',
                'HINWEIS: Wiederfinden-Schalter localization_guard unbidden_motion_watch '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)',
                'HINWEIS: Wiederfinden-Schalter mission_manager report_localization_state '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Empfänger von '
                '/localization/status_json)',
                'HINWEIS: Wiederfinden-Schalter localization_guard auto_relocalization '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)',
                'HINWEIS: Wiederfinden-Schalter localization_guard allow_look_around '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)',
                # Stufe selbst (KONZEPT 10.42); den Umsehen-Knoten fragt es erst ab umsehen
                'HINWEIS: Wiederfinden-Schalter global_scan_localizer several_views '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/pose_check_json)',
                'HINWEIS: Wiederfinden-Schalter global_scan_localizer settle_pose '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/pose_check_json)',
                'HINWEIS: Wiederfinden-Schalter localization_guard several_views '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)',
                'HINWEIS: Wiederfinden-Schalter localization_guard persistent_search '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)',
                'HINWEIS: Wiederfinden-Schalter cmd_vel_mission_gate allow_look_around_step '
                'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                '/cmd_vel_localization_raw)'])
            self.assertEqual([z for z in zeilen if z not in hinweise], vorher[1])
        # Läuft dabei doch eine höhere Stufe, zeigen sie Sender und Empfänger (je ein Grund).
        b = wiederfinden_beobachtung('aus', sender=['global_scan_localizer'], schalter={})
        bereit, zeilen = self.bewerte(b, None, 'aus')
        self.assertFalse(bereit)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: /localization/pose_check_json sollte niemand '
                                     '(Stufe aus) senden, senden: global_scan_localizer')
        b = wiederfinden_beobachtung('pruefen', schalter={})
        bereit, zeilen = self.bewerte(b, None, 'aus')
        self.assertFalse(bereit)
        for teil in ('/localization/pose_check_json sollte niemand (Stufe aus) senden, senden: '
                     'global_scan_localizer',
                     '/localization/continuity_epoch sollte niemand (Stufe aus) senden, senden: '
                     'localization_guard',
                     'mission_manager sollte /localization/status_json nicht empfangen (Stufe '
                     'aus), empfängt es',
                     '/cmd_vel_nav sollte genau velocity_smoother empfangen, empfangen: '
                     'localization_guard, velocity_smoother'):
            self.assertIn(teil, zeilen[-1])

    def test_beobachten_wie_verlangt(self):
        for antrieb, erwartet, letzte in ((False, False, 'BEREIT (ohne Antrieb)'),
                                          (True, True, 'BEREIT (mit Antrieb)')):
            with self.subTest(antrieb=antrieb):
                vorher = rp.bewerte_zustand(gute_beobachtung(antrieb), erwartet)[1]
                bereit, zeilen = self.bewerte(wiederfinden_beobachtung('beobachten', antrieb),
                                              erwartet, 'beobachten')
                self.assertTrue(bereit, zeilen[-1])
                self.assertEqual(zeilen[-1], letzte)
                self.assertIn(self.ZEILE_BEOBACHTEN, zeilen)
                self.assertIn(self.LAGEPRUEFUNG + 'zuletzt confirmed (direct), Rechenzeit 42 ms, '
                              'vor 0,30 s', zeilen)
                # genau diese zwei Zeilen mehr, direkt nach dem Wiederfinden
                neu = [z for z in zeilen if z not in vorher]
                self.assertEqual(len(neu), 2, neu)
                stelle = next(i for i, z in enumerate(zeilen)
                              if z.startswith('Wiederfinden (/localization/ready)'))
                self.assertEqual(zeilen[stelle + 1:stelle + 3], neu)

    def test_lagepruefung_nur_als_zeile(self):
        """Mit beobachten handelt niemand nach der Probe: Urteil, Alter und Rechenzeit sind
        Zeilen, nie ein Grund; die Lage steht nie in der Ausgabe."""
        faelle = (
            (None, 'noch keine Probe (der global_scan_localizer prüft erst nach seinem '
                   'Vollscan-Treffer)'),
            (probe(verdict='refuted', path='none', reason='Wandtrefferquote 0.412 < 0.850',
                   offset_m=0.61, compute_ms=187.2),
             'zuletzt refuted, Wandtrefferquote 0.412 < 0.850, Rechenzeit 187 ms, vor 0,30 s'),
            (probe(verdict='skipped', ok=False, path=None, reason='AMCL-Pose fehlt',
                   compute_ms=float('nan')), 'zuletzt skipped, AMCL-Pose fehlt, vor 0,30 s'),
            (probe(verdict='supported', path='supported', reason='x' * 200),
             'zuletzt supported (supported), ' + 'x' * 79 + '…, Rechenzeit 42 ms, vor 0,30 s'),
        )
        for lagepruefung, teil in faelle:
            with self.subTest(teil=teil):
                b = wiederfinden_beobachtung('beobachten', lagepruefung=lagepruefung)
                bereit, zeilen = self.bewerte(b, None, 'beobachten')
                self.assertTrue(bereit, zeilen[-1])
                self.assertIn(self.LAGEPRUEFUNG + teil, zeilen)
        # sehr alt: auch nur eine Zeile
        b = wiederfinden_beobachtung('beobachten')
        b['lagepruefung_alter_s'] = 600.0
        bereit, zeilen = self.bewerte(b, None, 'beobachten')
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn(self.LAGEPRUEFUNG + 'zuletzt confirmed (direct), Rechenzeit 42 ms, '
                      'vor 600,00 s', zeilen)

    def test_beobachten_aber_es_laeuft_weniger(self):
        faelle = (
            (False, 'verlangt Wiederfinden-Stufe beobachten, es läuft Stufe aus: '
                    'global_scan_localizer continuous_pose_check false statt true'),
            (rp.NICHT_DEKLARIERT, 'verlangt Wiederfinden-Stufe beobachten, es läuft Stufe aus: '
                                  'global_scan_localizer continuous_pose_check nicht deklariert '
                                  'statt true (Stand vor dem Paket? neu bauen)'),
        )
        for wert, grund in faelle:
            with self.subTest(wert=wert):
                b = wiederfinden_beobachtung('beobachten', schalter=wert, sender=[],
                                             lagepruefung=None)
                bereit, zeilen = self.bewerte(b, None, 'beobachten')
                self.assertFalse(bereit)
                self.assertIn(grund, zeilen[-1])
                self.assertIn('/localization/pose_check_json sollte genau global_scan_localizer '
                              'senden, senden: keiner', zeilen[-1])
                self.assertNotIn(self.ZEILE_BEOBACHTEN, zeilen)
        # heutige Testdaten ohne die Abfrage: mit beobachten nicht prüfbar
        bereit, zeilen = self.bewerte(gute_beobachtung(), None, 'beobachten')
        self.assertFalse(bereit)
        self.assertIn('verlangt Wiederfinden-Stufe beobachten, es läuft eine gemischte oder nicht '
                      'lesbare Einstellung: Schalter nicht abgefragt', zeilen[-1])

    def test_beobachten_mit_falschem_sender(self):
        for sender in (['global_scan_localizer', 'global_scan_localizer'],
                       ['_ros2cli_4711', 'global_scan_localizer'], ['raumfahrt_messung_1']):
            with self.subTest(sender=sender):
                b = wiederfinden_beobachtung('beobachten', sender=sender)
                bereit, zeilen = self.bewerte(b, None, 'beobachten')
                self.assertFalse(bereit)
                self.assertIn('/localization/pose_check_json sollte genau global_scan_localizer '
                              f'senden, senden: {", ".join(sorted(sender))}', zeilen[-1])
                self.assertIn(self.ZEILE_BEOBACHTEN, zeilen)          # der Schalter stimmt
                # eine Probe mit fremdem Sender wird nicht gezeigt
                self.assertFalse([z for z in zeilen if z.startswith(self.LAGEPRUEFUNG)])

    def test_laufende_stufe(self):
        for stufe in rp.WIEDERFINDEN_GEBAUT:
            self.assertEqual(rp.laufende_wiederfinden_stufe(schalter_fuer(stufe)), stufe)
            self.assertEqual(rp.laufende_wiederfinden_stufe(
                schalter_fuer(stufe, rp.NICHT_DEKLARIERT)), stufe)
        for wert in (None, 'true', 1, 0, FEHLT):
            self.assertIsNone(rp.laufende_wiederfinden_stufe(
                mit_schalter('aus', SCHALTER_LOK, wert)), wert)
            self.assertIsNone(rp.laufende_wiederfinden_stufe(
                mit_schalter('pruefen', SCHALTER_MISSION, wert)), wert)
        self.assertIsNone(rp.laufende_wiederfinden_stufe({}))
        # gemischt: Wächter mit pruefen, mission_manager ohne (oder umgekehrt), Wächter halb
        for paar in (SCHALTER_MISSION, SCHALTER_WAECHTER, SCHALTER_SCHATTEN, SCHALTER_LOK):
            self.assertIsNone(rp.laufende_wiederfinden_stufe(
                mit_schalter('pruefen', paar, False)), paar)
        self.assertIsNone(rp.laufende_wiederfinden_stufe(
            mit_schalter('beobachten', SCHALTER_MISSION, True)))

    def test_einzelparameter_wie_rclpy_und_rclcpp(self):
        def antwort(*werte):
            return SimpleNamespace(values=list(werte))

        def wert(art, **felder):
            return SimpleNamespace(type=art, **felder)
        name = 'continuous_pose_check'
        self.assertIs(rp.einzelparameter_auswerten(name, antwort(wert(1, bool_value=True)),
                                                   {name}), True)
        self.assertIs(rp.einzelparameter_auswerten(name, antwort(wert(1, bool_value=False)),
                                                   {name}), False)
        # leer (rclcpp, rclpy in Jazzy) oder ohne Typ (rclpy in Humble): nur mit list_parameters
        for leer in (antwort(), antwort(wert(0))):
            self.assertIs(rp.einzelparameter_auswerten(name, leer, set()), rp.NICHT_DEKLARIERT)
            self.assertIs(rp.einzelparameter_auswerten(name, leer, {'anderer'}),
                          rp.NICHT_DEKLARIERT)
            self.assertIsNone(rp.einzelparameter_auswerten(name, leer, {name}))
            self.assertIsNone(rp.einzelparameter_auswerten(name, leer, None))
        self.assertIsNone(rp.einzelparameter_auswerten(name, None, set()))
        self.assertIsNone(rp.einzelparameter_auswerten(
            name, antwort(wert(1, bool_value=True), wert(1, bool_value=True)), {name}))
        self.assertEqual(rp.einzelparameter_auswerten(name, antwort(wert(4, string_value='true')),
                                                      {name}), 'true')

    def test_argument_nur_gebaute_stufen(self):
        for stufe in rp.WIEDERFINDEN_GEBAUT:
            self.assertEqual(rp._wiederfinden_stufe_argument(stufe), stufe)
        # alle sechs Stufen sind gebaut (KONZEPT 10.42: auch selbst)
        self.assertEqual(rp.WIEDERFINDEN_GEBAUT, rp.WIEDERFINDEN_STUFEN)
        for stufe in ():
            with self.subTest(stufe=stufe), mock.patch('sys.stderr') as fehler:
                with self.assertRaises(SystemExit) as ende:
                    rp.main(['--zustand', '--wiederfinden', stufe])
                self.assertEqual(ende.exception.code, 2)
                text = ''.join(str(a[0][0]) for a in fehler.write.call_args_list)
                self.assertIn(f'Stufe {stufe} ist noch nicht gebaut (prüfbar: aus, beobachten, '
                              'pruefen, suchen)', text)
        for stufe in ('Beobachten', 'an', ''):
            with self.subTest(stufe=stufe), mock.patch('sys.stderr') as fehler:
                with self.assertRaises(SystemExit):
                    rp.main(['--vor-start', '--wiederfinden', stufe])
                text = ''.join(str(a[0][0]) for a in fehler.write.call_args_list)
                self.assertIn('Stufe aus, beobachten, pruefen, suchen, umsehen oder selbst', text)

    def test_argument_geht_an_vorpruefung_und_zustand(self):
        with mock.patch.object(rp, 'vor_start', return_value=(rp.FREI, ['VOR DEM START: frei'])) \
                as vor, mock.patch('builtins.print'):
            self.assertEqual(rp.main(['--vor-start', '--wiederfinden', 'beobachten']), rp.FREI)
            self.assertEqual(vor.call_args.kwargs['wiederfinden'], 'beobachten')
            rp.main(['--vor-start'])
            self.assertEqual(vor.call_args.kwargs['wiederfinden'], 'aus')
        b = wiederfinden_beobachtung('beobachten')
        with mock.patch.object(rp, 'beobachte', return_value=b) as sammeln, \
                mock.patch.object(rp, 'glaetter_protokoll', return_value=SAUBERE_AUSGABE), \
                mock.patch('builtins.print') as ausgabe:
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb', '--wiederfinden',
                                      'beobachten']), rp.BEREIT)
            self.assertEqual(sammeln.call_args.kwargs['wiederfinden'], 'beobachten')
            self.assertIn(self.ZEILE_BEOBACHTEN, ausgabe.call_args.args[0])
            # dieselbe Einstellung, aber aus verlangt (Vorgabe)
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb']), rp.NICHT_BEREIT)
            self.assertEqual(sammeln.call_args.kwargs['wiederfinden'], 'aus')
            self.assertIn('verlangt Wiederfinden-Stufe aus, es läuft Stufe beobachten',
                          ausgabe.call_args.args[0])

    def test_vorpruefung_mit_aus_wie_vor_dem_paket(self):
        befund = {'pakete_fehlen': [], 'geraete': [{'name': 'Laser', 'pfad': '/dev/x',
                                                    'echt': '/dev/y', 'nutzer': []}],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': [],
                                            'aktionskunden': keine_aktionskunden()}}
        vorher = rp.bewerte_vor_start(dict(befund), False)
        self.assertEqual(rp.bewerte_vor_start(dict(befund, wiederfinden='aus'), False), vorher)
        frei, zeilen = rp.bewerte_vor_start(dict(befund, wiederfinden='beobachten'), False)
        self.assertEqual(frei, vorher[0])
        self.assertEqual(zeilen[1], 'Wiederfinden: verlangt Stufe beobachten (laufende '
                                    'Lageprüfung nur als Status, niemand handelt danach; den '
                                    'Stand der Knoten prüft der Start)')
        self.assertEqual(zeilen[:1] + zeilen[2:], vorher[1])

    def test_vergleiche_ab_beobachten_nur_als_hinweis(self):
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp) / 'install'
            for _name, paket, muster, eigen, *_ in rp.VERGLEICHE + rp.WIEDERFINDEN_VERGLEICHE:
                ziel = praefix / paket / (muster if not muster.startswith('*/')
                                          else 'lib/python3.10/site-packages/' + muster[2:])
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())

            def finder(paket):
                return str(praefix / paket)
            aus = rp.installierte_vergleiche(finder)
            self.assertEqual(rp.installierte_vergleiche(finder, 'aus'), aus)
            self.assertNotIn('Lokalisierer', aus[0][0])
            zeilen, gruende = rp.installierte_vergleiche(finder, 'beobachten')
            self.assertEqual(gruende, [])
            self.assertTrue(zeilen[0].endswith(', Lokalisierer, Lageprüfung'), zeilen[0])
            site = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation'
            (site / 'pose_check.py').write_text('# alter Stand\n')
            (site / 'global_scan_localizer.py').unlink()
            zeilen, gruende = rp.installierte_vergleiche(finder, 'beobachten')
            self.assertEqual(gruende, [])                              # nur Hinweise
            self.assertIn('  ANDERS als in diesem Stand: Lageprüfung', zeilen)
            self.assertIn('  nicht gefunden: Lokalisierer', zeilen)
            # mit aus wird beides nicht verglichen
            self.assertEqual(rp.installierte_vergleiche(finder, 'aus'), aus)

    # --- Stufe pruefen ------------------------------------------------------------------
    ZEILE_PRUEFEN = ('Wiederfinden-Stufe: pruefen wie verlangt (global_scan_localizer '
                     'continuous_pose_check true, localization_guard continuous_pose_check true, '
                     'localization_guard unbidden_motion_watch true, mission_manager '
                     'report_localization_state true; laufende Lageprüfung ist '
                     'Freigabebedingung des Wächters, Bewegung ohne Befehl nur als Schatten, '
                     'mission_manager meldet den Standort; nur ohne Antrieb)')
    LAGEPRUEFUNG_PRUEFEN = 'Lageprüfung (Stufe pruefen, Freigabebedingung des Wächters): '
    WAECHTER = 'Wächter (Stufe pruefen): '
    KETTE_PRUEFEN = ('Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                     'collision_monitor -> niemand (localization_guard liest /cmd_vel_nav nur '
                     'mit)')

    def test_pruefen_wie_verlangt(self):
        """Ohne Antrieb BEREIT; dazu die Zeilen zu Stufe, Lageprüfung und Wächter, und die
        Fahrbefehlskette nennt den mitlesenden Wächter. Sonst dieselben Zeilen."""
        vorher = rp.bewerte_zustand(gute_beobachtung(), False)[1]
        bereit, zeilen = self.bewerte(wiederfinden_beobachtung('pruefen'), False, 'pruefen')
        self.assertTrue(bereit, zeilen[-1])
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)')
        neu = [z for z in zeilen if z not in vorher]
        self.assertEqual(neu, [
            self.ZEILE_PRUEFEN,
            self.LAGEPRUEFUNG_PRUEFEN + 'zuletzt confirmed (direct), Rechenzeit 42 ms, vor 0,30 s',
            self.WAECHTER + 'Phase localized, Art der Freigabe confirmed, Bewegung ohne Befehl '
                            '(nur Schatten): 0 erkannt',
            self.KETTE_PRUEFEN])
        stelle = next(i for i, z in enumerate(zeilen)
                      if z.startswith('Wiederfinden (/localization/ready)'))
        self.assertEqual(zeilen[stelle + 1:stelle + 4], neu[:3])
        # ohne die neuen Zeilen und mit der alten Kette genau die Zeilen von vor dem Paket
        alte_kette = self.KETTE_PRUEFEN.split(' (localization_guard')[0]
        self.assertEqual([alte_kette if z == self.KETTE_PRUEFEN else z for z in zeilen
                          if z not in neu[:3]], vorher)

    def test_pruefen_nur_ohne_antrieb(self):
        """Entscheidung des Integrators 3.8: mit pruefen und Antrieb (verlangt oder im Netz)
        NICHT BEREIT, wie Start und Startskript; beobachten mit Antrieb bleibt bereit."""
        grund = ('Wiederfinden-Stufe pruefen nur ohne Antrieb: pruefen geht nur zusammen mit '
                 'suchen mit Antrieb an den Roboter (Entscheidung des Integrators 3.8); mit '
                 'Antrieb --wiederfinden suchen (schließt pruefen ein)')
        self.assertEqual(rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND, grund)
        self.assertNotIn('noch nicht gebaut', grund)
        self.assertIn("    'Wiederfinden-Stufe pruefen nur ohne Antrieb: pruefen geht nur",
                      (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8'))
        for erwartet in (True, None):
            with self.subTest(erwartet=erwartet):
                bereit, zeilen = self.bewerte(wiederfinden_beobachtung('pruefen', True),
                                              erwartet, 'pruefen')
                self.assertFalse(bereit)
                self.assertIn(grund, zeilen[-1])
        # ohne Antrieb verlangt, aber base_hardware im Netz: auch dann
        b = wiederfinden_beobachtung('pruefen', True)
        bereit, zeilen = self.bewerte(b, False, 'pruefen')
        self.assertFalse(bereit)
        self.assertIn(grund, zeilen[-1])
        # Modus unklar (Antrieb und Leser der Radsensoren zugleich): base_hardware läuft
        b = wiederfinden_beobachtung('pruefen', True)
        b['knoten'].append(rp.LESER_KNOTEN)
        for erwartet in (None, False):
            bereit, zeilen = self.bewerte(b, erwartet, 'pruefen')
            self.assertFalse(bereit)
            self.assertIn('Antrieb laut Netz: unklar', zeilen)
            self.assertIn(grund, zeilen[-1])
        bereit, zeilen = self.bewerte(wiederfinden_beobachtung('beobachten', True), True,
                                      'beobachten')
        self.assertTrue(bereit, zeilen[-1])
        self.assertNotIn(grund, '\n'.join(zeilen))

    def test_pruefen_aber_es_laeuft_weniger(self):
        b = wiederfinden_beobachtung('beobachten')
        bereit, zeilen = self.bewerte(b, False, 'pruefen')
        self.assertFalse(bereit)
        for teil in ('verlangt Wiederfinden-Stufe pruefen, es läuft Stufe beobachten: '
                     'localization_guard continuous_pose_check false statt true; '
                     'localization_guard unbidden_motion_watch false statt true; mission_manager '
                     'report_localization_state false statt true',
                     '/localization/continuity_epoch sollte genau localization_guard senden, '
                     'senden: keiner',
                     'mission_manager sollte /localization/status_json empfangen, empfängt es '
                     'nicht',
                     '/cmd_vel_nav sollte genau velocity_smoother und localization_guard (liest '
                     'nur mit, Wiederfinden-Stufe pruefen) empfangen, empfangen: '
                     'velocity_smoother',
                     'der Wächter meldet keinen Standortzustand der Stufe pruefen '
                     '(/localization/status_json ohne phase)'):
            self.assertIn(teil, zeilen[-1])
        self.assertNotIn(self.ZEILE_PRUEFEN, zeilen)
        self.assertNotIn(self.KETTE_PRUEFEN, zeilen)
        # Stand vor dem Paket bei Wächter und mission_manager
        b = wiederfinden_beobachtung('beobachten', schalter=schalter_fuer('beobachten',
                                                                          rp.NICHT_DEKLARIERT))
        bereit, zeilen = self.bewerte(b, False, 'pruefen')
        self.assertFalse(bereit)
        self.assertIn('localization_guard continuous_pose_check nicht deklariert statt true '
                      '(Stand vor dem Paket? neu bauen)', zeilen[-1])
        self.assertIn('mission_manager report_localization_state nicht deklariert statt true '
                      '(Stand vor dem Paket? neu bauen)', zeilen[-1])

    def test_beobachten_aber_pruefen_laeuft(self):
        """Höher als verlangt ist nicht frei: Schalter, Sender der Kennung, Empfänger."""
        b = wiederfinden_beobachtung('pruefen')
        bereit, zeilen = self.bewerte(b, False, 'beobachten')
        self.assertFalse(bereit)
        for teil in ('verlangt Wiederfinden-Stufe beobachten, es läuft Stufe pruefen: '
                     'localization_guard continuous_pose_check true statt nicht deklariert oder '
                     'false; localization_guard unbidden_motion_watch true statt nicht '
                     'deklariert oder false; mission_manager report_localization_state true '
                     'statt nicht deklariert oder false',
                     '/localization/continuity_epoch sollte niemand (Stufe beobachten) senden, '
                     'senden: localization_guard',
                     'mission_manager sollte /localization/status_json nicht empfangen (Stufe '
                     'beobachten), empfängt es',
                     '/cmd_vel_nav sollte genau velocity_smoother empfangen, empfangen: '
                     'localization_guard, velocity_smoother'):
            self.assertIn(teil, zeilen[-1])
        self.assertFalse([z for z in zeilen if z.startswith(self.WAECHTER)])
        # schon einer der Belege allein ist ein Grund (auch wenn die Schalter passen)
        for mehr, teil in (
                ({'stetigkeit': ['localization_guard']},
                 '/localization/continuity_epoch sollte niemand (Stufe beobachten) senden'),
                ({'leser': [('/cmd_vel_nav', 'localization_guard')]},
                 '/cmd_vel_nav sollte genau velocity_smoother empfangen'),
                ({'leser': [(rp.WAECHTERSTATUS, 'mission_manager')]},
                 'mission_manager sollte /localization/status_json nicht empfangen')):
            with self.subTest(mehr=mehr):
                bereit, zeilen = self.bewerte(wiederfinden_beobachtung('beobachten', **mehr),
                                              False, 'beobachten')
                self.assertFalse(bereit)
                self.assertIn(teil, zeilen[-1])

    def test_pruefen_gemischt_ist_nicht_frei(self):
        for paar in (SCHALTER_MISSION, SCHALTER_WAECHTER, SCHALTER_SCHATTEN, SCHALTER_LOK):
            for wert in (False, rp.NICHT_DEKLARIERT, None, FEHLT):
                with self.subTest(paar=paar, wert=wert):
                    b = wiederfinden_beobachtung('pruefen',
                                                 schalter=mit_schalter('pruefen', paar, wert))
                    bereit, zeilen = self.bewerte(b, False, 'pruefen')
                    self.assertFalse(bereit)
                    self.assertIn('verlangt Wiederfinden-Stufe pruefen, es läuft eine gemischte '
                                  f'oder nicht lesbare Einstellung: {paar[0]} {paar[1]} ',
                                  zeilen[-1])
        # Sender der Kennung fremd oder doppelt; Wächter liest /cmd_vel_nav nicht
        for mehr, teil in (
                ({'stetigkeit': ['localization_guard', 'localization_guard']},
                 '/localization/continuity_epoch sollte genau localization_guard senden, '
                 'senden: localization_guard, localization_guard'),
                ({'stetigkeit': ['_ros2cli_4711']},
                 '/localization/continuity_epoch sollte genau localization_guard senden, '
                 'senden: _ros2cli_4711'),
                ({'leser': [(rp.WAECHTERSTATUS, 'mission_manager')]},
                 '/cmd_vel_nav sollte genau velocity_smoother und localization_guard'),
                ({'leser': [('/cmd_vel_nav', 'localization_guard')]},
                 'mission_manager sollte /localization/status_json empfangen, empfängt es '
                 'nicht')):
            with self.subTest(mehr=mehr):
                bereit, zeilen = self.bewerte(wiederfinden_beobachtung('pruefen', **mehr),
                                              False, 'pruefen')
                self.assertFalse(bereit)
                self.assertIn(teil, zeilen[-1])

    def test_waechter_zeile_je_phase(self):
        """Phase, Art und Grund stehen in einer Zeile; ob frei, entscheidet /localization/ready.
        Der Schatten „Bewegung ohne Befehl“ ist nie ein Grund. Nach einem Verlust nennt die
        Zeile den Neustart (ohne Stufe suchen gibt nur er wieder frei)."""
        verloren = 'Laser passt nicht mehr zur Karte: Standort verloren'
        faelle = (
            (waechter_status(), True, 'Phase localized, Art der Freigabe confirmed, Bewegung '
                                      'ohne Befehl (nur Schatten): 0 erkannt'),
            (waechter_status(art='supported'), True,
             'Phase localized, Art der Freigabe supported, Bewegung ohne Befehl (nur '
             'Schatten): 0 erkannt'),
            (waechter_status(bewegungen=3), True,
             'Phase localized, Art der Freigabe confirmed, Bewegung ohne Befehl (nur '
             'Schatten): 3 erkannt'),
            (waechter_status('lost', 'refuted', verloren), False,
             f'Phase lost, Art der Freigabe refuted, {verloren}, nur ein Neustart gibt wieder '
             'frei (ohne Stufe suchen): ' + rp.WIEDERFINDEN_RAT
             + ', Bewegung ohne Befehl (nur Schatten): 0 erkannt'),
            (waechter_status('occluded', 'occluded', 'Standort nicht prüfbar: Sicht verdeckt'),
             False, 'Phase occluded, Art der Freigabe occluded, Standort nicht prüfbar: Sicht '
                    'verdeckt, Bewegung ohne Befehl (nur Schatten): 0 erkannt'),
        )
        for status, frei, teil in faelle:
            with self.subTest(teil=teil):
                b = wiederfinden_beobachtung('pruefen')
                b['lok_status'] = status
                b['lok_bereit'] = frei
                bereit, zeilen = self.bewerte(b, False, 'pruefen')
                self.assertEqual(bereit, frei, zeilen[-1])
                self.assertIn(self.WAECHTER + teil, zeilen)
                if not frei:            # der Grund kommt vom Wiederfinden, nicht von der Zeile
                    self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: Wiederfinden nicht '
                                                          'bestätigt'), zeilen[-1])
                    self.assertNotIn('Standortzustand der Stufe pruefen', zeilen[-1])
        # ein Status ohne den Block der Stufe pruefen oder gar keiner ist ein Grund (es läuft
        # nicht, was verlangt ist; der mission_manager nähme keine Raumfahrt an)
        b = wiederfinden_beobachtung('pruefen')
        b['lok_status'] = {'state': 'localized', 'global_initialization': 'completed',
                           'reasons': []}
        bereit, zeilen = self.bewerte(b, False, 'pruefen')
        self.assertFalse(bereit)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: der Wächter meldet keinen Standortzustand '
                                     'der Stufe pruefen (/localization/status_json ohne phase)')
        b['lok_status'] = None
        bereit, zeilen = self.bewerte(b, False, 'pruefen')
        self.assertFalse(bereit)
        self.assertIn(self.WAECHTER + 'kein Status', zeilen)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: der Wächter meldet keinen Standortzustand '
                                     'der Stufe pruefen (kein /localization/status_json)')

    def test_vorpruefung_pruefen(self):
        befund = {'pakete_fehlen': [], 'geraete': [{'name': 'Laser', 'pfad': '/dev/x',
                                                    'echt': '/dev/y', 'nutzer': []}],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': [],
                                            'aktionskunden': keine_aktionskunden()}}
        vorher = rp.bewerte_vor_start(dict(befund), False)
        frei, zeilen = rp.bewerte_vor_start(dict(befund, wiederfinden='pruefen'), False)
        self.assertEqual(frei, vorher[0])
        self.assertEqual(zeilen[1], 'Wiederfinden: verlangt Stufe pruefen (laufende Lageprüfung '
                                    'ist Freigabebedingung des Wächters, Bewegung ohne Befehl '
                                    'nur als Schatten, mission_manager meldet den Standort; nur '
                                    'ohne Antrieb; den Stand der Knoten prüft der Start)')
        self.assertEqual(zeilen[:1] + zeilen[2:], vorher[1])
        # mit Antrieb: NICHT FREI mit dem Grund (zuerst), mit beobachten nicht
        antrieb = dict(befund, heute=date(2026, 12, 12), auftrag=None)
        frei, zeilen = rp.bewerte_vor_start(dict(antrieb, wiederfinden='pruefen'), True)
        self.assertFalse(frei)
        self.assertTrue(zeilen[-1].startswith('VOR DEM START: NICHT FREI – '
                                              + rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND + '; '),
                        zeilen[-1])
        _, zeilen = rp.bewerte_vor_start(dict(antrieb, wiederfinden='beobachten'), True)
        self.assertNotIn(rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND, zeilen[-1])
        # über vor_start und main: die Stufe kommt an
        with mock.patch.object(rp, 'vor_start', return_value=(rp.FREI, ['VOR DEM START: frei'])) \
                as vor, mock.patch('builtins.print'):
            self.assertEqual(rp.main(['--vor-start', '--wiederfinden', 'pruefen']), rp.FREI)
            self.assertEqual(vor.call_args.kwargs['wiederfinden'], 'pruefen')

    def test_zustand_mit_pruefen_ueber_main(self):
        b = wiederfinden_beobachtung('pruefen')
        with mock.patch.object(rp, 'beobachte', return_value=b) as sammeln, \
                mock.patch.object(rp, 'glaetter_protokoll', return_value=SAUBERE_AUSGABE), \
                mock.patch('builtins.print') as ausgabe:
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb', '--wiederfinden',
                                      'pruefen']), rp.BEREIT)
            self.assertEqual(sammeln.call_args.kwargs['wiederfinden'], 'pruefen')
            self.assertIn(self.ZEILE_PRUEFEN, ausgabe.call_args.args[0])
            # dieselbe Einstellung mit aus verlangt: eine höhere Stufe läuft
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb']), rp.NICHT_BEREIT)
            self.assertIn('verlangt Wiederfinden-Stufe aus, es läuft Stufe pruefen',
                          ausgabe.call_args.args[0])

    def test_vergleiche_ab_pruefen_waechter_pflicht(self):
        """Ab pruefen entscheiden Wächter, Halteregel, Lageprüfung, Lokalisierer und die
        Annahmeregel des Missionsdienstes über Freigabe und Annahme: ANDERS ist dann ein Grund
        (Gegenprüfung D1); der Wiederfinden-Ablauf erst ab suchen; mit aus und beobachten ist
        jede dieser Dateien wie vor dem Paket nur ein Hinweis."""
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp) / 'install'
            for _name, paket, muster, eigen, *_ in rp.VERGLEICHE + rp.WIEDERFINDEN_VERGLEICHE:
                ziel = praefix / paket / (muster if not muster.startswith('*/')
                                          else 'lib/python3.10/site-packages/' + muster[2:])
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())

            def finder(paket):
                return str(praefix / paket)
            zeilen, gruende = rp.installierte_vergleiche(finder, 'pruefen')
            self.assertEqual(gruende, [])
            self.assertTrue(zeilen[0].endswith(', Lokalisierer, Lageprüfung, '
                                               'Lokalisierungsvertrag, Wiederfinden-Ablauf, '
                                               'Missionsregeln'), zeilen[0])
            site = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation'
            mission = praefix / 'mission_manager' / 'lib/python3.10/site-packages/mission_manager'
            for datei, name, pflicht in (
                    (site / 'localization_guard.py', 'Wächter', True),
                    (site / 'localization_contract.py', 'Lokalisierungsvertrag', True),
                    (site / 'relocalization_policy.py', 'Wiederfinden-Ablauf', False),
                    (mission / 'execution_policy.py', 'Missionsregeln', True),
                    (site / 'pose_check.py', 'Lageprüfung', True),
                    (site / 'global_scan_localizer.py', 'Lokalisierer', True)):
                with self.subTest(name=name):
                    echt = datei.read_bytes()
                    datei.write_text('# alter Stand\n')
                    try:
                        zeilen, gruende = rp.installierte_vergleiche(finder, 'pruefen')
                        self.assertIn(f'  ANDERS als in diesem Stand: {name}', zeilen)
                        if pflicht:
                            self.assertEqual(len(gruende), 1)
                            self.assertTrue(gruende[0].startswith(
                                'die geladene Umgebung passt nicht zu diesem Stand: '
                                f'{name} ist anders gebaut'), gruende[0])
                        else:
                            self.assertEqual(gruende, [])
                        for stufe in ('aus', 'beobachten'):
                            self.assertEqual(rp.installierte_vergleiche(finder, stufe)[1], [])
                    finally:
                        datei.write_bytes(echt)

    # --- Stufe suchen -------------------------------------------------------------------
    ZEILE_SUCHEN = ('Wiederfinden-Stufe: suchen wie verlangt (global_scan_localizer '
                    'continuous_pose_check true, localization_guard continuous_pose_check true, '
                    'localization_guard unbidden_motion_watch true, mission_manager '
                    'report_localization_state true, localization_guard auto_relocalization '
                    'true; wie pruefen, dazu sucht der Wächter nach einem Verlust im Stand selbst '
                    'neu (keine Fahrbefehle) und leert die lokale Kostenkarte; nach gescheiterten '
                    'Suchaufträgen braucht Amadeus Hilfe; auch mit Antrieb)')
    LAGEPRUEFUNG_SUCHEN = 'Lageprüfung (Stufe suchen, Freigabebedingung des Wächters): '
    WAECHTER_SUCHEN = 'Wächter (Stufe suchen): '
    ZAEHLER_SUCHEN = ('Wiederfinden laut Ausgabe des Starts (Zeilen des Wächters, Stufe suchen): '
                      'Freigabe entzogen 0, Suchaufträge 0, wiedergefunden 0, braucht Hilfe 0; '
                      'lokale Kostenkarte geleert 0, nicht geleert 0')
    SCHATTEN_SUCHEN = ('Bewegung ohne Befehl (entzieht nie die Freigabe, beginnt einen neuen '
                       'Fall): 0 erkannt')
    SCHALTER_SUCHE = ('localization_guard', 'auto_relocalization')

    def test_suchen_wie_verlangt(self):
        """Ohne und mit Antrieb BEREIT (suchen schließt pruefen ein, Entscheidung 3.8); dazu die
        Zeilen zu Stufe, Lageprüfung, Wächter und den Zeilen des Wächters, und die
        Fahrbefehlskette nennt den mitlesenden Wächter. Sonst dieselben Zeilen."""
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                vorher = rp.bewerte_zustand(gute_beobachtung(antrieb), antrieb)[1]
                bereit, zeilen = self.bewerte(wiederfinden_beobachtung('suchen', antrieb),
                                              antrieb, 'suchen')
                self.assertTrue(bereit, zeilen[-1])
                self.assertEqual(zeilen[-1], f'BEREIT ({"mit" if antrieb else "ohne"} Antrieb)')
                kette = ('Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                         'collision_monitor -> ' + ('base_hardware' if antrieb else 'niemand'))
                neu = [z for z in zeilen if z not in vorher]
                self.assertEqual(neu, [
                    self.ZEILE_SUCHEN,
                    self.LAGEPRUEFUNG_SUCHEN + 'zuletzt confirmed (direct), Rechenzeit 42 ms, vor '
                                               '0,30 s',
                    self.WAECHTER_SUCHEN + 'Phase localized, Art der Freigabe confirmed, Fall 1, '
                                           'gescheiterte Suchaufträge 0 von 2, '
                    + self.SCHATTEN_SUCHEN,
                    self.ZAEHLER_SUCHEN,
                    kette + ' (localization_guard liest /cmd_vel_nav nur mit)'])
                stelle = next(i for i, z in enumerate(zeilen)
                              if z.startswith('Wiederfinden (/localization/ready)'))
                self.assertEqual(zeilen[stelle + 1:stelle + 5], neu[:4])
                self.assertEqual([kette if z == neu[4] else z for z in zeilen
                                  if z not in neu[:4]], vorher)
                self.assertNotIn(rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND, '\n'.join(zeilen))

    def test_suchen_aber_es_laeuft_pruefen(self):
        """Weniger als verlangt: der Schalter der neuen Suche fehlt oder ist aus, und der Status
        des Wächters hat keinen Wiederfinden-Ablauf; beides ist ein Grund."""
        for wert, text in ((False, 'false statt true'),
                           (rp.NICHT_DEKLARIERT,
                            'nicht deklariert statt true (Stand vor dem Paket? neu bauen)')):
            with self.subTest(wert=wert):
                b = wiederfinden_beobachtung('pruefen',
                                             schalter=mit_schalter('suchen', self.SCHALTER_SUCHE,
                                                                   wert))
                bereit, zeilen = self.bewerte(b, False, 'suchen')
                self.assertFalse(bereit)
                for teil in ('verlangt Wiederfinden-Stufe suchen, es läuft Stufe pruefen: '
                             f'localization_guard auto_relocalization {text}',
                             'der Wächter meldet keinen Wiederfinden-Ablauf der Stufe suchen '
                             '(/localization/status_json ohne relocalization)'):
                    self.assertIn(teil, zeilen[-1])
                self.assertIn(self.WAECHTER_SUCHEN + 'Phase localized, Status ohne '
                              'Wiederfinden-Ablauf der Stufe suchen', zeilen)
                self.assertNotIn(self.ZEILE_SUCHEN, zeilen)
        # Schalter passt, aber der Status kommt ohne den Block (anderer Stand des Wächters)
        b = wiederfinden_beobachtung('suchen')
        del b['lok_status']['relocalization']
        bereit, zeilen = self.bewerte(b, False, 'suchen')
        self.assertFalse(bereit)
        self.assertEqual(zeilen[-1], 'NICHT BEREIT: der Wächter meldet keinen Wiederfinden-Ablauf '
                                     'der Stufe suchen (/localization/status_json ohne '
                                     'relocalization)')
        for status, teil in ((None, 'Stufe suchen (kein /localization/status_json)'),
                             ({'state': 'localized'},
                              'Stufe suchen (/localization/status_json ohne phase)')):
            b['lok_status'] = status
            bereit, zeilen = self.bewerte(b, False, 'suchen')
            self.assertFalse(bereit)
            self.assertIn('der Wächter meldet keinen Standortzustand der ' + teil, zeilen[-1])

    def test_hoehere_stufe_suchen_ist_nicht_frei(self):
        b = wiederfinden_beobachtung('suchen')
        for stufe, teil in (
                ('pruefen', 'verlangt Wiederfinden-Stufe pruefen, es läuft Stufe suchen: '
                            'localization_guard auto_relocalization true statt nicht deklariert '
                            'oder false'),
                ('beobachten', 'verlangt Wiederfinden-Stufe beobachten, es läuft Stufe suchen'),
                ('aus', 'verlangt Wiederfinden-Stufe aus, es läuft Stufe suchen')):
            with self.subTest(stufe=stufe):
                bereit, zeilen = self.bewerte(b, False, stufe)
                self.assertFalse(bereit)
                self.assertIn(teil, zeilen[-1])
                # unterhalb von suchen keine Zeile der Stufe suchen
                self.assertFalse([z for z in zeilen if 'Stufe suchen' in z
                                  and not z.startswith('NICHT BEREIT')])
        self.assertEqual(rp.laufende_wiederfinden_stufe(schalter_fuer('suchen')), 'suchen')
        self.assertEqual(rp.laufende_wiederfinden_stufe(schalter_fuer('pruefen')), 'pruefen')
        self.assertEqual(rp.laufende_wiederfinden_stufe(
            schalter_fuer('pruefen', rp.NICHT_DEKLARIERT)), 'pruefen')

    def test_suchen_gemischt_ist_nicht_frei(self):
        for paar in (self.SCHALTER_SUCHE, SCHALTER_MISSION, SCHALTER_WAECHTER, SCHALTER_SCHATTEN,
                     SCHALTER_LOK):
            for wert in (False, rp.NICHT_DEKLARIERT, None, FEHLT):
                if paar == self.SCHALTER_SUCHE and wert in (False, rp.NICHT_DEKLARIERT):
                    continue                  # das ist genau pruefen (vorheriger Test)
                with self.subTest(paar=paar, wert=wert):
                    b = wiederfinden_beobachtung('suchen',
                                                 schalter=mit_schalter('suchen', paar, wert))
                    bereit, zeilen = self.bewerte(b, False, 'suchen')
                    self.assertFalse(bereit)
                    self.assertIn('verlangt Wiederfinden-Stufe suchen, es läuft eine gemischte '
                                  f'oder nicht lesbare Einstellung: {paar[0]} {paar[1]} ',
                                  zeilen[-1])
        # mit aus ist ein nicht lesbarer Schalter der Suche nur ein Hinweis, true ein Grund
        b = wiederfinden_beobachtung('aus', schalter=mit_schalter('aus', self.SCHALTER_SUCHE,
                                                                  None))
        bereit, zeilen = self.bewerte(b, False, 'aus')
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('HINWEIS: Wiederfinden-Schalter localization_guard auto_relocalization '
                      'nicht lesbar – mit Stufe aus kein Grund (geprüft: Sender von '
                      '/localization/continuity_epoch, Empfänger von /cmd_vel_nav)', zeilen)
        b = wiederfinden_beobachtung('aus', schalter=mit_schalter('aus', self.SCHALTER_SUCHE,
                                                                  True))
        bereit, zeilen = self.bewerte(b, False, 'aus')
        self.assertFalse(bereit)
        self.assertIn('localization_guard auto_relocalization true statt nicht deklariert oder '
                      'false', zeilen[-1])

    def test_waechter_zeile_suchen_je_phase(self):
        """Mit suchen: Phase, Art, der Text des Ablaufs, Fall, gescheiterte Suchaufträge und der
        Rat je Phase; nie ein Grund (ob frei, entscheidet /localization/ready). Den Neustart rät
        die Zeile erst, wenn der Wächter Hilfe braucht."""
        verloren = 'Standort verloren: Laser passt nicht mehr zur Karte'
        faelle = (
            ('lost', f'{verloren}. wartet auf Stillstand', 0,
             'der Wächter sucht neu, sobald Amadeus steht (kein Neustart nötig)'),
            ('searching', f'{verloren}. Suche 1 von 2: Suche laeuft', 0, rp.WARTEN_RAT),
            ('pausing', f'{verloren}. Suche 1 von 2 gescheitert (der Scan passt nirgends gut '
                        'genug zur Karte); Pause', 1, rp.WIEDERFINDEN_NAECHSTER_AUFTRAG),
            ('view_blocked', f'{verloren}. Sicht verdeckt: etwas Neues steht dicht vor dem '
                             'Laser, nichts spricht fuer ein Versetzen; Amadeus wartet auf freie '
                             'Sicht und sucht dann neu', 0, None),
            ('needs_help', 'Braucht Hilfe: hier kann ich nicht suchen: der Freiraum ist kleiner, '
                           'als die Suche verlangt', 0, rp.WIEDERFINDEN_HILFE_RAT),
        )
        for phase, ablauf, gescheitert, rat in faelle:
            with self.subTest(phase=phase):
                b = wiederfinden_beobachtung('suchen')
                b['lok_status'] = waechter_status_suchen(phase, ablauf, gescheitert, 2, 'refuted',
                                                         verloren, 1)
                b['lok_bereit'] = False
                bereit, zeilen = self.bewerte(b, False, 'suchen')
                self.assertFalse(bereit)
                erwartet = (self.WAECHTER_SUCHEN + f'Phase {phase}, Art der Freigabe refuted, '
                            f'{ablauf}, Fall 2, gescheiterte Suchaufträge {gescheitert} von 2, '
                            + (f'{rat}, ' if rat else '')
                            + self.SCHATTEN_SUCHEN.replace(': 0 erkannt', ': 1 erkannt'))
                self.assertIn(erwartet, zeilen)
                self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: Wiederfinden nicht '
                                                      'bestätigt'), zeilen[-1])
                self.assertNotIn('Wiederfinden-Ablauf der Stufe suchen', zeilen[-1])
                self.assertNotIn('Stufe suchen noch nicht gebaut', '\n'.join(zeilen))
                if phase != 'needs_help':
                    self.assertNotIn(rp.WIEDERFINDEN_RAT, '\n'.join(zeilen))
        # Ablauf nicht auswertbar: steht in der Zeile (ready ist dann false)
        b = wiederfinden_beobachtung('suchen')
        b['lok_status'] = waechter_status_suchen('lost', None, fehler='Eingaenge ungueltig')
        b['lok_bereit'] = False
        _, zeilen = self.bewerte(b, False, 'suchen')
        self.assertTrue([z for z in zeilen if z.startswith(self.WAECHTER_SUCHEN)
                         and 'Ablauf nicht auswertbar: Eingaenge ungueltig' in z], zeilen)

    def test_vorpruefung_suchen(self):
        befund = {'pakete_fehlen': [], 'geraete': [{'name': 'Laser', 'pfad': '/dev/x',
                                                    'echt': '/dev/y', 'nutzer': []}],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': [],
                                            'aktionskunden': keine_aktionskunden()}}
        vorher = rp.bewerte_vor_start(dict(befund), False)
        frei, zeilen = rp.bewerte_vor_start(dict(befund, wiederfinden='suchen'), False)
        self.assertEqual(frei, vorher[0])
        self.assertEqual(zeilen[1], 'Wiederfinden: verlangt Stufe suchen (wie pruefen, dazu '
                                    'sucht der Wächter nach einem Verlust im Stand selbst neu '
                                    '(keine Fahrbefehle) und leert die lokale Kostenkarte; nach '
                                    'gescheiterten Suchaufträgen braucht Amadeus Hilfe; auch mit '
                                    'Antrieb; den Stand der Knoten prüft der Start)')
        self.assertEqual(zeilen[:1] + zeilen[2:], vorher[1])
        # mit Antrieb: kein Grund aus der Stufe (Entscheidung 3.8), pruefen weiter nicht frei
        antrieb = dict(befund, heute=date(2026, 12, 12), auftrag=None)
        mit = {stufe: rp.bewerte_vor_start(dict(antrieb, wiederfinden=stufe), True)
               for stufe in ('aus', 'pruefen', 'suchen')}
        self.assertNotIn(rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND, mit['suchen'][1][-1])
        self.assertIn(rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND, mit['pruefen'][1][-1])
        self.assertEqual(mit['suchen'][1][-1], mit['aus'][1][-1])
        with mock.patch.object(rp, 'vor_start', return_value=(rp.FREI, ['VOR DEM START: frei'])) \
                as vor, mock.patch('builtins.print'):
            self.assertEqual(rp.main(['--vor-start', '--antrieb', '--wiederfinden', 'suchen']),
                             rp.FREI)
            self.assertEqual(vor.call_args.kwargs['wiederfinden'], 'suchen')

    def test_zustand_mit_suchen_ueber_main(self):
        b = wiederfinden_beobachtung('suchen', True)
        ausgabe_suchen = copy.deepcopy(SAUBERE_AUSGABE)
        ausgabe_suchen['starts'][0]['waechter'] = dict(WAECHTER_NULL)
        with mock.patch.object(rp, 'beobachte', return_value=b) as sammeln, \
                mock.patch.object(rp, 'glaetter_protokoll', return_value=ausgabe_suchen), \
                mock.patch('builtins.print') as ausgabe:
            self.assertEqual(rp.main(['--zustand', '--antrieb', '--wiederfinden', 'suchen']),
                             rp.BEREIT)
            self.assertEqual(sammeln.call_args.kwargs['wiederfinden'], 'suchen')
            self.assertIn(self.ZEILE_SUCHEN, ausgabe.call_args.args[0])
            self.assertIn(self.ZAEHLER_SUCHEN, ausgabe.call_args.args[0])
            # dieselbe Einstellung mit pruefen verlangt: eine höhere Stufe läuft (und Antrieb)
            self.assertEqual(rp.main(['--zustand', '--antrieb', '--wiederfinden', 'pruefen']),
                             rp.NICHT_BEREIT)
            self.assertIn('verlangt Wiederfinden-Stufe pruefen, es läuft Stufe suchen',
                          ausgabe.call_args.args[0])

    def test_gegenprobe_annahmeregel_und_lagepruefung_anders(self):
        """Gegenprüfung D1 wie gespielt: die Installation gleich dem Stand, nur nimmt
        execution_policy.order_allowed auch 'supported' an und pose_check.py ist verändert.
        Mit pruefen und suchen NICHT FREI (beide genannt), mit aus und beobachten ein Hinweis."""
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp) / 'install'
            for _name, paket, muster, eigen, *_ in rp.VERGLEICHE + rp.WIEDERFINDEN_VERGLEICHE:
                ziel = praefix / paket / (muster if not muster.startswith('*/')
                                          else 'lib/python3.10/site-packages/' + muster[2:])
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())
            site = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation'
            mission = praefix / 'mission_manager' / 'lib/python3.10/site-packages/mission_manager'
            regel = mission / 'execution_policy.py'
            alt = "and report['release_kind'] == 'confirmed'):"
            self.assertIn(alt, regel.read_text(encoding='utf-8'))
            regel.write_text(regel.read_text(encoding='utf-8').replace(
                alt, "and report['release_kind'] in ('confirmed', 'supported')):"),
                encoding='utf-8')
            (site / 'pose_check.py').write_text(
                (site / 'pose_check.py').read_text(encoding='utf-8') + '\n# geaendert\n',
                encoding='utf-8')

            def finder(paket):
                return str(praefix / paket)
            for stufe in ('pruefen', 'suchen'):
                with self.subTest(stufe=stufe):
                    zeilen, gruende = rp.installierte_vergleiche(finder, stufe)
                    self.assertIn('  ANDERS als in diesem Stand: Lageprüfung, Missionsregeln',
                                  zeilen)
                    self.assertEqual(len(gruende), 1)
                    self.assertTrue(gruende[0].startswith(
                        'die geladene Umgebung passt nicht zu diesem Stand: Lageprüfung, '
                        'Missionsregeln ist anders gebaut'), gruende[0])
            for stufe in ('aus', 'beobachten'):
                with self.subTest(stufe=stufe):
                    self.assertEqual(rp.installierte_vergleiche(finder, stufe)[1], [])

    def test_vergleiche_ab_suchen_ablauf_pflicht(self):
        """Ab suchen hält der Wiederfinden-Ablauf die Freigabe zusätzlich: ANDERS ist dann ein
        Grund; mit pruefen bleibt er ein Hinweis (test_vergleiche_ab_pruefen_waechter_pflicht)."""
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp) / 'install'
            for _name, paket, muster, eigen, *_ in rp.VERGLEICHE + rp.WIEDERFINDEN_VERGLEICHE:
                ziel = praefix / paket / (muster if not muster.startswith('*/')
                                          else 'lib/python3.10/site-packages/' + muster[2:])
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())

            def finder(paket):
                return str(praefix / paket)
            self.assertEqual(rp.installierte_vergleiche(finder, 'suchen'),
                             rp.installierte_vergleiche(finder, 'pruefen'))
            site = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation'
            mission = praefix / 'mission_manager' / 'lib/python3.10/site-packages/mission_manager'
            for datei, name, pflicht in (
                    (site / 'relocalization_policy.py', 'Wiederfinden-Ablauf', True),
                    (site / 'localization_guard.py', 'Wächter', True),
                    (site / 'localization_contract.py', 'Lokalisierungsvertrag', True),
                    (mission / 'execution_policy.py', 'Missionsregeln', True),
                    (site / 'pose_check.py', 'Lageprüfung', True)):
                with self.subTest(name=name):
                    echt = datei.read_bytes()
                    datei.write_text('# alter Stand\n')
                    try:
                        zeilen, gruende = rp.installierte_vergleiche(finder, 'suchen')
                        self.assertIn(f'  ANDERS als in diesem Stand: {name}', zeilen)
                        if pflicht:
                            self.assertEqual(len(gruende), 1)
                            self.assertTrue(gruende[0].startswith(
                                'die geladene Umgebung passt nicht zu diesem Stand: '
                                f'{name} ist anders gebaut'), gruende[0])
                        else:
                            self.assertEqual(gruende, [])
                        if name == 'Wiederfinden-Ablauf':
                            self.assertEqual(rp.installierte_vergleiche(finder, 'pruefen')[1], [])
                    finally:
                        datei.write_bytes(echt)


# ---------------------------------------------------------------------------
#  Startskript mit gespielten ros2 und python3
# ---------------------------------------------------------------------------

SCHALTER_SCHARF = ('localization_guard', 'unbidden_motion_loss')


def scharf_beobachtung(stufe, antrieb=False, wert=True, entzieht=True):
    """wiederfinden_beobachtung der Stufe mit dem Zusatz bewegung_scharf: Schalter des
    Wächters (``wert``; FEHLT: nicht abgefragt) und affects_release im Status
    (``entzieht``)."""
    b = wiederfinden_beobachtung(stufe, antrieb)
    if wert is not FEHLT:
        b['wiederfinden_schalter'][SCHALTER_SCHARF] = wert
    b['lok_status']['unbidden_motion']['affects_release'] = entzieht
    return b


class BewegungScharfTest(unittest.TestCase):
    """Zusatz bewegung_scharf (--bewegung-scharf): unbidden_motion_loss des Wächters gegen
    das Verlangte; ohne Option und ohne Zusatz im Netz wie vorher."""

    ZEILE = ('Wiederfinden-Zusatz bewegung_scharf wie verlangt (localization_guard '
             'unbidden_motion_loss true; Bewegung ohne Fahrbefehl entzieht die '
             'Standortfreigabe des Wächters; gerades Schieben ohne Drehung bemerkt er nicht)')

    def bewerte(self, b, *argumente):
        bereit, zeilen = rp.bewerte_zustand(b, *argumente)
        ohne_koordinaten(self, '\n'.join(zeilen))
        return bereit, zeilen

    def test_konstanten_wie_der_kern(self):
        (gebaut,) = kern_konstanten('WIEDERFINDEN_ZUSAETZE_GEBAUT')
        stufen, knoten, parameter = gebaut['wiederfinden_bewegung_scharf']
        self.assertEqual(rp.BEWEGUNG_SCHARF_SCHALTER, (knoten, parameter))
        self.assertEqual(rp.BEWEGUNG_SCHARF_SCHALTER, SCHALTER_SCHARF)
        self.assertEqual(rp.BEWEGUNG_SCHARF_STUFEN, stufen)
        self.assertEqual(rp.BEWEGUNG_SCHARF_STUFEN, ('pruefen', 'suchen', 'umsehen', 'selbst'))
        self.assertNotIn(SCHALTER_SCHARF, [(k, n) for k, n, _ in rp.WIEDERFINDEN_SCHALTER])
        waechter = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                    / 'localization_guard.py').read_text(encoding='utf-8')
        self.assertIn("self.declare_parameter('unbidden_motion_loss', False)", waechter)

    def test_zusatz_wie_verlangt(self):
        for stufe, antriebe, wirkung in (
                ('pruefen', (False,), 'dann gesperrt bis zum Neustart'),
                ('suchen', (False, True), 'dann neue Suche nach Stillstand')):
            for antrieb in antriebe:
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    ohne = self.bewerte(wiederfinden_beobachtung(stufe, antrieb), antrieb,
                                        stufe)[1]
                    bereit, zeilen = self.bewerte(scharf_beobachtung(stufe, antrieb), antrieb,
                                                  stufe, True)
                    self.assertTrue(bereit, zeilen[-1])
                    self.assertIn(self.ZEILE, zeilen)
                    waechter = next(z for z in zeilen if z.startswith('Wächter (Stufe'))
                    self.assertIn('Bewegung ohne Befehl (entzieht die Freigabe, Zusatz '
                                  f'bewegung_scharf; {wirkung}): 0 erkannt', waechter)
                    # sonst dieselben Zeilen (die Wächterzeile nennt nur die andere Wirkung)
                    neu = [z for z in zeilen if z not in ohne]
                    self.assertEqual(neu, [self.ZEILE, waechter])

    def test_zusatz_verlangt_aber_nicht_wirksam(self):
        for wert, text in ((False, 'false statt true'),
                           (rp.NICHT_DEKLARIERT,
                            'nicht deklariert statt true (Stand vor dem Paket? neu bauen)'),
                           (None, 'nicht lesbar statt true')):
            with self.subTest(wert=wert):
                bereit, zeilen = self.bewerte(scharf_beobachtung('suchen', wert=wert,
                                                                 entzieht=False),
                                              False, 'suchen', True)
                self.assertFalse(bereit)
                self.assertIn('verlangt Zusatz bewegung_scharf, es läuft ohne ihn: '
                              f'localization_guard unbidden_motion_loss {text}', zeilen[-1])
                self.assertIn('der Wächter meldet Bewegung ohne Befehl nur als Schatten '
                              '(affects_release nicht true), verlangt ist der Zusatz '
                              'bewegung_scharf', zeilen[-1])
                self.assertNotIn(self.ZEILE, zeilen)
        bereit, zeilen = self.bewerte(scharf_beobachtung('suchen', wert=FEHLT, entzieht=False),
                                      False, 'suchen', True)
        self.assertFalse(bereit)
        self.assertIn('verlangt Zusatz bewegung_scharf: localization_guard '
                      'unbidden_motion_loss nicht abgefragt', zeilen[-1])
        # Schalter true, aber der Status sagt Schatten: ein Grund (anderer Stand des Wächters)
        bereit, zeilen = self.bewerte(scharf_beobachtung('pruefen', entzieht=False),
                                      False, 'pruefen', True)
        self.assertFalse(bereit)
        self.assertIn('affects_release nicht true', zeilen[-1])

    def test_zusatz_laeuft_ohne_verlangt(self):
        """Mehr als verlangt ist ein Grund (wie bei den Stufen)."""
        bereit, zeilen = self.bewerte(scharf_beobachtung('suchen'), False, 'suchen')
        self.assertFalse(bereit)
        self.assertIn('Zusatz bewegung_scharf läuft, verlangt ist er nicht: localization_guard '
                      'unbidden_motion_loss true statt nicht deklariert oder false', zeilen[-1])
        self.assertIn('der Wächter meldet Bewegung ohne Befehl mit Entzug der Freigabe '
                      '(affects_release true), verlangt ist der Zusatz bewegung_scharf nicht',
                      zeilen[-1])

    def test_ohne_option_und_ohne_zusatz_wie_vorher(self):
        """Nicht abgefragt (alter Befund), false und nicht deklariert: dieselben Zeilen wie
        vorher. Nicht lesbar ohne Option: nur ein Hinweis, weiter BEREIT."""
        for stufe in ('pruefen', 'suchen'):
            vorher = self.bewerte(wiederfinden_beobachtung(stufe), False, stufe)
            self.assertTrue(vorher[0], vorher[1][-1])
            for wert in (False, rp.NICHT_DEKLARIERT):
                with self.subTest(stufe=stufe, wert=wert):
                    self.assertEqual(self.bewerte(scharf_beobachtung(stufe, wert=wert,
                                                                     entzieht=False),
                                                  False, stufe), vorher)
            bereit, zeilen = self.bewerte(scharf_beobachtung(stufe, wert=None, entzieht=False),
                                          False, stufe)
            self.assertTrue(bereit, zeilen[-1])
            self.assertIn('HINWEIS: Wiederfinden-Zusatz localization_guard unbidden_motion_loss '
                          'nicht lesbar – ohne --bewegung-scharf kein Grund (er entzöge die '
                          'Freigabe nur zusätzlich)', zeilen)
        # aus und beobachten fragen den Zusatz nicht (dort kann der Wächter ihn nicht haben)
        for stufe in ('aus', 'beobachten'):
            b = wiederfinden_beobachtung(stufe)
            vorher = self.bewerte(b, False, stufe)
            b['wiederfinden_schalter'][SCHALTER_SCHARF] = None
            self.assertEqual(self.bewerte(b, False, stufe), vorher)

    def test_zusatz_nur_mit_pruefen_oder_suchen(self):
        for stufe in ('aus', 'beobachten'):
            with self.subTest(stufe=stufe):
                bereit, zeilen = self.bewerte(wiederfinden_beobachtung(stufe), False, stufe,
                                              True)
                self.assertFalse(bereit)
                self.assertIn(rp.BEWEGUNG_SCHARF_GRUND, zeilen[-1])

    def test_vorpruefung_mit_zusatz(self):
        befund = {'pakete_fehlen': [], 'geraete': [{'name': 'Laser', 'pfad': '/dev/x',
                                                    'echt': '/dev/y', 'nutzer': []}],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': [],
                                            'aktionskunden': keine_aktionskunden()}}
        zeile = ('Wiederfinden: verlangt Zusatz bewegung_scharf (Bewegung ohne Fahrbefehl '
                 'entzieht die Standortfreigabe des Wächters; gerades Schieben ohne Drehung '
                 'bemerkt er nicht; den Stand der Knoten prüft der Start)')
        for stufe in ('pruefen', 'suchen'):
            vorher = rp.bewerte_vor_start(dict(befund, wiederfinden=stufe), False)
            self.assertEqual(rp.bewerte_vor_start(dict(befund, wiederfinden=stufe,
                                                       bewegung_scharf=False), False), vorher)
            frei, zeilen = rp.bewerte_vor_start(dict(befund, wiederfinden=stufe,
                                                     bewegung_scharf=True), False)
            self.assertEqual(frei, vorher[0])
            self.assertEqual([z for z in zeilen if z != zeile], vorher[1])
            self.assertEqual(zeilen[2], zeile)
        frei, zeilen = rp.bewerte_vor_start(dict(befund, wiederfinden='aus',
                                                 bewegung_scharf=True), False)
        self.assertFalse(frei)
        self.assertIn(rp.BEWEGUNG_SCHARF_GRUND, zeilen[-1])

    def test_aufruf(self):
        """argparse: --bewegung-scharf nur mit --wiederfinden pruefen, suchen oder umsehen,
        --heck-bestaetigt nur mit umsehen (Rückgabe 2 von argparse, nichts geprüft)."""
        for argumente, text in (
                (['--zustand', '--bewegung-scharf'], rp.BEWEGUNG_SCHARF_GRUND),
                (['--vor-start', '--wiederfinden', 'beobachten', '--bewegung-scharf'],
                 rp.BEWEGUNG_SCHARF_GRUND),
                (['--zustand', '--wiederfinden', 'suchen', '--heck-bestaetigt'],
                 rp.HECK_GRUND)):
            with self.subTest(argumente=argumente):
                fehler = io.StringIO()
                with contextlib.redirect_stderr(fehler), \
                        mock.patch.object(rp, 'beobachte') as sammeln, \
                        mock.patch.object(rp, 'vor_start') as vorher:
                    with self.assertRaises(SystemExit) as ende:
                        rp.main(argumente)
                self.assertEqual(ende.exception.code, 2)
                self.assertIn(text, fehler.getvalue())
                sammeln.assert_not_called()
                vorher.assert_not_called()
        # Mit passender Stufe geht der Zusatz an beide Prüfungen
        with mock.patch.object(rp, 'vor_start', return_value=(rp.FREI, ['frei'])) as vorher, \
                mock.patch('builtins.print'):
            self.assertEqual(rp.main(['--vor-start', '--wiederfinden', 'pruefen',
                                      '--bewegung-scharf']), rp.FREI)
        self.assertIs(vorher.call_args.kwargs['bewegung_scharf'], True)
        with mock.patch.object(rp, 'beobachte', return_value=scharf_beobachtung('suchen')), \
                mock.patch.object(rp, 'glaetter_protokoll',
                                  return_value=scharf_beobachtung('suchen')['glaetter_protokoll']), \
                mock.patch('builtins.print') as ausgabe:
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb', '--wiederfinden', 'suchen',
                                      '--bewegung-scharf']), rp.BEREIT)
            self.assertIn(self.ZEILE, ausgabe.call_args.args[0])
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb', '--wiederfinden',
                                      'suchen']), rp.NICHT_BEREIT)

    def test_beobachte_fragt_den_zusatz_nur_mit_pruefen_und_suchen(self):
        quelle = (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        self.assertIn("[BEWEGUNG_SCHARF_SCHALTER] if wiederfinden in BEWEGUNG_SCHARF_STUFEN "
                      "else []", quelle)
        self.assertIn("for name_knoten, name in wf_paare:", quelle)
        self.assertIn("for k, n in wf_paare if ('wf_schalter', k, n) in antworten}", quelle)


def umsehen_block(fenster=0, schritte=0, frisch=True, ergebnis=None, grund=None,
                  gemerkt=False, zustand='idle'):
    """Block look_around im Status des Wächters (localization_guard,
    _look_around_status_block; Stufe umsehen)."""
    return {'window': fenster, 'windows_opened': fenster, 'steps_used': schritte,
            'steps_max': 3,
            'node': {'fresh': frisch, 'age_seconds': 0.1 if frisch else 9.0,
                     'available': True if frisch else None,
                     'state': zustand if frisch else None,
                     'window': fenster if ergebnis else 0, 'result': ergebnis,
                     'reason': grund, 'estop_latched': gemerkt,
                     'error': None if frisch else 'Noch kein Status des Umsehen-Knotens'},
            'status_timeout_s': 2.0, 'timeout_s': 30.0}


def umsehen_beobachtung(antrieb=False, knoten=True, fenster_sender=STANDARD,
                        status_sender=STANDARD, block=STANDARD, stufe='umsehen'):
    """wiederfinden_beobachtung('umsehen') mit allem, was die Stufe dazu anlegt: Knoten
    localization_look_around, Sender der Fenster-Nummer (Wächter) und des Status (Knoten),
    Block look_around im Status des Wächters (Abweichungen einzeln). ``stufe``: auch
    selbst, die umsehen einschließt."""
    b = wiederfinden_beobachtung(stufe, antrieb)
    if knoten:
        b['knoten'] = list(b['knoten']) + [rp.UMSEHEN_KNOTEN]
    for thema, sender, soll in ((rp.UMSEHEN_FENSTER, fenster_sender, ['localization_guard']),
                                (rp.UMSEHEN_STATUS, status_sender, [rp.UMSEHEN_KNOTEN])):
        sender = soll if sender is STANDARD else sender
        if sender:
            b['endpunkte'][thema] = (list(sender), [])
    b['lok_status']['relocalization']['look_around_steps'] = 3
    b['lok_status']['look_around'] = umsehen_block() if block is STANDARD else block
    if block is None:
        del b['lok_status']['look_around']
    return b


class UmsehenStufeTest(unittest.TestCase):
    """Stufe umsehen (Wiederfinden Commit 30): Knoten, Schalter, Quellen, Block look_around."""

    ZEILE = ('Wiederfinden-Stufe: umsehen wie verlangt (global_scan_localizer '
             'continuous_pose_check true, localization_guard continuous_pose_check true, '
             'localization_guard unbidden_motion_watch true, mission_manager '
             'report_localization_state true, localization_guard auto_relocalization true, '
             'localization_guard allow_look_around true; wie suchen, dazu darf der Wächter nach '
             'einem erschöpften Suchauftrag ein Umsehen-Fenster öffnen; ohne --heck-bestaetigt '
             'lehnt der Umsehen-Knoten jedes Fenster ab (Bereich hinter Amadeus nicht '
             'einsehbar): Amadeus dreht nicht; auch mit Antrieb)')
    UMSEHEN = ('Umsehen (Stufe umsehen): kein Fenster, Schritte 0 von 3 in diesem Verlust, '
               'Umsehen-Knoten idle, ohne --heck-bestaetigt lehnt der Umsehen-Knoten jedes '
               'Fenster ab (Bereich hinter Amadeus nicht einsehbar): Amadeus dreht nicht')

    def bewerte(self, b, *argumente):
        bereit, zeilen = rp.bewerte_zustand(b, *argumente)
        ohne_koordinaten(self, '\n'.join(zeilen))
        return bereit, zeilen

    def test_umsehen_wie_verlangt(self):
        """Ohne und mit Antrieb BEREIT (umsehen geht wie suchen auch mit Antrieb); Zeilen zu
        Stufe, Wächter und Umsehen; der Knoten steht auf der Erlaubnisliste."""
        for antrieb, erwartet in ((False, False), (True, True)):
            with self.subTest(antrieb=antrieb):
                bereit, zeilen = self.bewerte(umsehen_beobachtung(antrieb), erwartet, 'umsehen')
                self.assertTrue(bereit, zeilen[-1])
                self.assertEqual(zeilen[-1], 'BEREIT (mit Antrieb)' if antrieb
                                 else 'BEREIT (ohne Antrieb)')
                self.assertIn(self.ZEILE, zeilen)
                self.assertIn(self.UMSEHEN, zeilen)
                self.assertIn('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): keine',
                              zeilen)
                self.assertIn('Fremde Starts im Netz: keine', zeilen)
                self.assertTrue(any(z.startswith('Wächter (Stufe umsehen): Phase localized')
                                    for z in zeilen), zeilen)
                self.assertIn('Lageprüfung (Stufe umsehen, Freigabebedingung des Wächters): '
                              'zuletzt confirmed (direct), Rechenzeit 42 ms, vor 0,30 s', zeilen)

    def test_raumfahrt_knoten_je_stufe(self):
        self.assertEqual(rp.raumfahrt_knoten(), tuple(rp.RAUMFAHRT_KNOTEN))
        for stufe in ('aus', 'beobachten', 'pruefen', 'suchen'):
            self.assertEqual(rp.raumfahrt_knoten(stufe), tuple(rp.RAUMFAHRT_KNOTEN), stufe)
            self.assertFalse(rp.ist_bekannter_knoten(rp.UMSEHEN_KNOTEN, None, stufe), stufe)
        self.assertEqual(rp.raumfahrt_knoten('umsehen'),
                         tuple(rp.RAUMFAHRT_KNOTEN) + (rp.UMSEHEN_KNOTEN,))
        self.assertTrue(rp.ist_bekannter_knoten(rp.UMSEHEN_KNOTEN, None, 'umsehen'))
        self.assertNotIn(rp.UMSEHEN_KNOTEN, rp.RAUMFAHRT_KNOTEN)    # aus wie vor dem Paket
        # vor dem Start darf er nirgends laufen
        self.assertIn(rp.UMSEHEN_KNOTEN, rp.KONFLIKT_KNOTEN)

    def test_knoten_nur_mit_umsehen(self):
        """Läuft localization_look_around mit einer niedrigeren Stufe, ist das ein Grund, auch
        ohne Antrieb (es läuft mehr als verlangt); fehlt er mit umsehen, ebenso. Er steht dann
        weder bei den fremden noch bei den unbekannten Knoten."""
        for stufe in ('aus', 'beobachten', 'pruefen', 'suchen'):
            for antrieb in (False, True):
                if stufe == 'pruefen' and antrieb:
                    continue
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    b = wiederfinden_beobachtung(stufe, antrieb)
                    b['knoten'] = list(b['knoten']) + [rp.UMSEHEN_KNOTEN]
                    bereit, zeilen = self.bewerte(b, antrieb, stufe)
                    self.assertFalse(bereit)
                    self.assertIn(f'localization_look_around läuft, verlangt ist Stufe {stufe} '
                                  '(der Knoten gehört zu Stufe umsehen)', zeilen[-1])
                    self.assertIn('Fremde Starts im Netz: keine', zeilen)
                    self.assertIn('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): '
                                  'keine', zeilen)
        for antrieb in (False, True):
            bereit, zeilen = self.bewerte(umsehen_beobachtung(antrieb, knoten=False), antrieb,
                                          'umsehen')
            self.assertFalse(bereit)
            self.assertIn('localization_look_around läuft nicht, verlangt ist Stufe umsehen '
                          '(der Knoten gehört dazu)', zeilen[-1])
        # doppelt im Netz: ein Grund
        b = umsehen_beobachtung()
        b['knoten'].append(rp.UMSEHEN_KNOTEN)
        bereit, zeilen = self.bewerte(b, False, 'umsehen')
        self.assertFalse(bereit)
        self.assertIn('doppelt im Netz: localization_look_around', zeilen[-1])

    def test_schalter_hoeher_niedriger_gemischt(self):
        # suchen verlangt, umsehen läuft (Schalter und alles andere der Stufe umsehen)
        b = umsehen_beobachtung()
        bereit, zeilen = self.bewerte(b, False, 'suchen')
        self.assertFalse(bereit)
        self.assertIn('verlangt Wiederfinden-Stufe suchen, es läuft Stufe umsehen: '
                      'localization_guard allow_look_around true statt nicht deklariert oder '
                      'false', zeilen[-1])
        # umsehen verlangt, der Wächter ohne Umsehen
        for wert in (False, rp.NICHT_DEKLARIERT, None, FEHLT):
            with self.subTest(wert=wert):
                b = umsehen_beobachtung()
                b['wiederfinden_schalter'] = mit_schalter(
                    'umsehen', ('localization_guard', 'allow_look_around'), wert)
                bereit, zeilen = self.bewerte(b, False, 'umsehen')
                self.assertFalse(bereit)
                self.assertIn('verlangt Wiederfinden-Stufe umsehen, es läuft ', zeilen[-1])
                self.assertIn('localization_guard allow_look_around ', zeilen[-1])
        # gemischt: allow_look_around true ohne auto_relocalization
        b = umsehen_beobachtung()
        b['wiederfinden_schalter'] = mit_schalter(
            'umsehen', ('localization_guard', 'auto_relocalization'), False)
        bereit, zeilen = self.bewerte(b, False, 'umsehen')
        self.assertFalse(bereit)
        self.assertIn('es läuft eine gemischte oder nicht lesbare Einstellung', zeilen[-1])
        self.assertEqual(rp.laufende_wiederfinden_stufe(schalter_fuer('umsehen')), 'umsehen')

    def test_quellen_der_umsehen_themen(self):
        for thema, feld, soll in ((rp.UMSEHEN_FENSTER, 'fenster_sender', 'localization_guard'),
                                  (rp.UMSEHEN_STATUS, 'status_sender', rp.UMSEHEN_KNOTEN)):
            for sender in ([], ['raumfahrt_werkzeug'], [soll, 'raumfahrt_werkzeug']):
                with self.subTest(thema=thema, sender=sender):
                    b = umsehen_beobachtung(**{feld: sender})
                    bereit, zeilen = self.bewerte(b, False, 'umsehen')
                    self.assertFalse(bereit)
                    self.assertIn(f'{thema} sollte genau {soll} senden, senden: '
                                  + (', '.join(sorted(sender)) or 'keiner'), zeilen[-1])
            # unterhalb von umsehen sendet dort niemand
            b = wiederfinden_beobachtung('suchen')
            b['endpunkte'][thema] = ([soll], [])
            bereit, zeilen = self.bewerte(b, False, 'suchen')
            self.assertFalse(bereit)
            self.assertIn(f'{thema} sollte niemand (Stufe suchen) senden, senden: {soll}',
                          zeilen[-1])

    def test_block_look_around_und_knoten_frisch(self):
        bereit, zeilen = self.bewerte(umsehen_beobachtung(block=None), False, 'umsehen')
        self.assertFalse(bereit)
        self.assertIn('der Wächter meldet keinen Block look_around der Stufe umsehen '
                      '(/localization/status_json ohne look_around)', zeilen[-1])
        self.assertIn('Umsehen (Stufe umsehen): Status ohne Umsehen-Block', zeilen)
        bereit, zeilen = self.bewerte(umsehen_beobachtung(block=umsehen_block(frisch=False)),
                                      False, 'umsehen')
        self.assertFalse(bereit)
        self.assertIn('der Umsehen-Knoten (localization_look_around) meldet sich beim Wächter '
                      'nicht frisch (Noch kein Status des Umsehen-Knotens): mit Stufe umsehen '
                      'öffnet der Wächter dann kein Fenster', zeilen[-1])
        # mit suchen fragt das Werkzeug den Block nicht
        bereit, zeilen = self.bewerte(wiederfinden_beobachtung('suchen'), False, 'suchen')
        self.assertTrue(bereit, zeilen[-1])
        self.assertFalse([z for z in zeilen if z.startswith('Umsehen (')])

    def test_abgelehntes_fenster_ist_kein_grund(self):
        """Ohne --heck-bestaetigt lehnt der Knoten jedes Fenster ab: die Zeile zeigt es, BEREIT
        bleibt; ein gemerkter NOT-AUS steht dabei."""
        block = umsehen_block(fenster=0, schritte=1, ergebnis='declined',
                              grund='Bereich hinter Amadeus nicht einsehbar', gemerkt=True)
        block['node']['window'] = 4
        bereit, zeilen = self.bewerte(umsehen_beobachtung(block=block), False, 'umsehen')
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Umsehen (Stufe umsehen): kein Fenster, Schritte 1 von 3 in diesem '
                      'Verlust, Umsehen-Knoten idle, zuletzt declined (Fenster 4: Bereich hinter '
                      'Amadeus nicht einsehbar), NOT-AUS in diesem Verlust gemerkt (kein Umsehen '
                      'bis zur Freigabe), ' + rp.UMSEHEN_OHNE_HECK, zeilen)

    def test_waechter_zeile_umsehen_phase_looking_around(self):
        b = umsehen_beobachtung()
        b['lok_bereit'] = False
        b['lok_status'] = waechter_status_suchen('looking_around', ablauf='Umsehen laeuft',
                                                 gescheitert=1)
        b['lok_status']['look_around'] = umsehen_block(fenster=1, schritte=1,
                                                       zustand='idle')
        gruende = []
        zeile = rp._waechter_zeile(b, gruende, 'umsehen')
        self.assertEqual(gruende, [])
        self.assertTrue(zeile.startswith('Wächter (Stufe umsehen): Phase looking_around'), zeile)
        self.assertIn('Umsehen-Fenster offen (' + rp.UMSEHEN_OHNE_HECK + '); kurz warten und '
                      'noch einmal prüfen', zeile)
        # die Phase kennt suchen nicht: kein Rat zum Umsehen
        self.assertNotIn('Umsehen-Fenster offen', rp._waechter_zeile(b, [], 'suchen'))
        self.assertIn('Umsehen (Stufe umsehen): Fenster 1, Schritte 1 von 3',
                      rp._umsehen_zeile(b, []))

    def test_mit_bewegung_scharf(self):
        b = umsehen_beobachtung()
        b['wiederfinden_schalter'][SCHALTER_SCHARF] = True
        b['lok_status']['unbidden_motion']['affects_release'] = True
        bereit, zeilen = self.bewerte(b, False, 'umsehen', True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn(BewegungScharfTest.ZEILE, zeilen)
        self.assertTrue(any('Bewegung ohne Befehl (entzieht die Freigabe, Zusatz '
                            'bewegung_scharf; dann neue Suche nach Stillstand)' in z
                            for z in zeilen))

    def test_vor_start_umsehen_auch_mit_antrieb(self):
        for antrieb in (False, True):
            befund = {'wiederfinden': 'umsehen', 'pakete_fehlen': [], 'pakete_anzahl': 3}
            zeilen = rp.bewerte_vor_start(befund, antrieb)[1]
            self.assertIn('Wiederfinden: verlangt Stufe umsehen (' + rp.WIEDERFINDEN_WIRKUNG[
                'umsehen'] + '; den Stand der Knoten prüft der Start)', zeilen)
            self.assertFalse([z for z in zeilen if rp.WIEDERFINDEN_OHNE_ANTRIEB_GRUND in z])
        befund = {'wiederfinden': 'umsehen', 'bewegung_scharf': True, 'pakete_fehlen': [],
                  'pakete_anzahl': 3}
        zeilen = rp.bewerte_vor_start(befund, False)[1]
        self.assertFalse([z for z in zeilen if rp.BEWEGUNG_SCHARF_GRUND in z])

    def test_vergleiche_ab_umsehen_pflicht(self):
        """Ab umsehen sind Umsehen-Knoten und Drehbereich Pflicht (ANDERS ist ein Grund); mit
        suchen werden sie nicht verglichen."""
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp) / 'install'
            for _name, paket, muster, eigen, *_ in rp.VERGLEICHE + rp.WIEDERFINDEN_VERGLEICHE:
                ziel = praefix / paket / (muster if not muster.startswith('*/')
                                          else 'lib/python3.10/site-packages/' + muster[2:])
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())

            def finder(paket):
                return str(praefix / paket)
            zeilen, gruende = rp.installierte_vergleiche(finder, 'umsehen')
            self.assertEqual(gruende, [])
            self.assertTrue(zeilen[0].endswith(', Drehbereich, Umsehen-Knoten'), zeilen[0])
            self.assertNotIn('Drehbereich', rp.installierte_vergleiche(finder, 'suchen')[0][0])
            site = praefix / 'robot_navigation' / 'lib/python3.10/site-packages/robot_navigation'
            for datei, name in ((site / 'localization_look_around.py', 'Umsehen-Knoten'),
                                (site / 'turn_area.py', 'Drehbereich')):
                with self.subTest(name=name):
                    echt = datei.read_bytes()
                    datei.write_text('# alter Stand\n')
                    try:
                        zeilen, gruende = rp.installierte_vergleiche(finder, 'umsehen')
                        self.assertIn(f'  ANDERS als in diesem Stand: {name}', zeilen)
                        self.assertEqual(len(gruende), 1)
                        self.assertTrue(gruende[0].startswith(
                            'die geladene Umgebung passt nicht zu diesem Stand: '
                            f'{name} ist anders gebaut'), gruende[0])
                        self.assertEqual(rp.installierte_vergleiche(finder, 'suchen')[1], [])
                    finally:
                        datei.write_bytes(echt)

    def test_argumente_umsehen(self):
        self.assertEqual(rp._wiederfinden_stufe_argument('umsehen'), 'umsehen')
        with mock.patch.object(rp, 'vor_start', return_value=(0, ['VOR DEM START: frei'])) as vs, \
                mock.patch('sys.stdout', new=io.StringIO()):
            self.assertEqual(rp.main(['--vor-start', '--wiederfinden', 'umsehen',
                                      '--bewegung-scharf']), 0)
        self.assertEqual(vs.call_args.kwargs['wiederfinden'], 'umsehen')
        self.assertIs(vs.call_args.kwargs['bewegung_scharf'], True)


def heck_beobachtung(antrieb=False, tor=True, knoten=True, sender=STANDARD, stufe='umsehen'):
    """umsehen_beobachtung mit dem Zusatz heck_bestaetigt: Schalter des Fahrtors und des
    Umsehen-Knotens (einzeln gefragt; FEHLT: nicht abgefragt) und der Sender des Knotens
    auf /cmd_vel_localization_raw (Empfänger das Fahrtor, Sucheingang)."""
    b = umsehen_beobachtung(antrieb, stufe=stufe)
    for paar, wert in ((rp.HECK_SCHALTER_TOR, tor), (rp.HECK_SCHALTER_KNOTEN, knoten)):
        if wert is not FEHLT:
            b['wiederfinden_schalter'][paar] = wert
    sender = [rp.UMSEHEN_KNOTEN] if sender is STANDARD else sender
    b['endpunkte'][rp.SUCHEINGANG] = (list(sender), ['cmd_vel_mission_gate'])
    return b


class HeckBestaetigtTest(unittest.TestCase):
    """Zusatz heck_bestaetigt (Wiederfinden Commit 32): Schalter des Fahrtors und des
    Umsehen-Knotens gegen das Verlangte; TOR_SOLL bleibt ohne den Zusatz wie vorher."""

    ZEILE = ('Wiederfinden-Zusatz heck_bestaetigt wie verlangt (cmd_vel_mission_gate '
             'allow_look_around_unseen_rear true, localization_look_around rear_unseen_confirmed '
             'true; im Fenster des Wächters dreht der Umsehen-Knoten 90 Grad bei 0,15 rad/s, '
             'höchstens drei Schritte je Verlust; den Bereich direkt hinter Amadeus sieht der '
             'Laser nicht. Beim Umsehen dreht Amadeus von selbst auf der Stelle; nach dem '
             'Absetzen nicht direkt hinter ihm stehen bleiben (KONZEPT 10.18))')

    def bewerte(self, b, *argumente):
        bereit, zeilen = rp.bewerte_zustand(b, *argumente)
        ohne_koordinaten(self, '\n'.join(zeilen))
        return bereit, zeilen

    def test_konstanten_wie_der_kern(self):
        gebaut, weitere = kern_konstanten('WIEDERFINDEN_ZUSAETZE_GEBAUT',
                                          'WIEDERFINDEN_ZUSATZ_WEITERE')
        stufen, knoten, parameter = gebaut['wiederfinden_heck_bestaetigt']
        self.assertEqual(tuple(stufen), rp.HECK_STUFEN)
        self.assertEqual((knoten, parameter), rp.HECK_SCHALTER_TOR)
        self.assertEqual(tuple(weitere['wiederfinden_heck_bestaetigt']),
                         (rp.HECK_SCHALTER_KNOTEN,))
        self.assertEqual(rp.TOR_HECK_SOLL, {'allow_look_around_unseen_rear': True})
        # TOR_SOLL bleibt ohne den Zusatz wie vor dem Paket (gemeinsame Abfrage unverändert)
        self.assertNotIn('allow_look_around_unseen_rear', rp.TOR_SOLL)
        self.assertNotIn('allow_look_around_unseen_rear', rp.TOR_PARAMETER)
        self.assertIn(rp.HECK_HINWEIS, rp.HECK_WIRKUNG)
        self.assertEqual(rp.HECK_HINWEIS, 'Beim Umsehen dreht Amadeus von selbst auf der Stelle; '
                         'nach dem Absetzen nicht direkt hinter ihm stehen bleiben (KONZEPT 10.18)')

    def test_wie_verlangt(self):
        for antrieb, erwartet in ((False, False), (True, True)):
            with self.subTest(antrieb=antrieb):
                bereit, zeilen = self.bewerte(heck_beobachtung(antrieb), erwartet, 'umsehen',
                                              False, True)
                self.assertTrue(bereit, zeilen[-1])
                self.assertIn(self.ZEILE, zeilen)
                umsehen = [z for z in zeilen if z.startswith('Umsehen (Stufe umsehen)')]
                self.assertEqual(len(umsehen), 1)
                self.assertTrue(umsehen[0].endswith(rp.UMSEHEN_MIT_HECK), umsehen[0])
                self.assertNotIn(rp.UMSEHEN_OHNE_HECK, umsehen[0])

    def test_verlangt_aber_tor_oder_knoten_ohne(self):
        for feld, paar in (('tor', rp.HECK_SCHALTER_TOR), ('knoten', rp.HECK_SCHALTER_KNOTEN)):
            for wert, text in ((False, 'false statt true'),
                               (rp.NICHT_DEKLARIERT, 'nicht deklariert statt true (Stand vor '
                                                     'dem Paket? neu bauen)'),
                               (None, 'nicht lesbar statt true'), (FEHLT, 'nicht abgefragt')):
                with self.subTest(feld=feld, wert=wert):
                    b = heck_beobachtung(**{feld: wert})
                    bereit, zeilen = self.bewerte(b, False, 'umsehen', False, True)
                    self.assertFalse(bereit)
                    self.assertIn('verlangt Zusatz heck_bestaetigt, es läuft ohne ihn: '
                                  f'{paar[0]} {paar[1]} {text}', zeilen[-1])

    def test_nicht_verlangt_aber_tor_mit_schalter(self):
        """Ein Fahrtor mit allow_look_around_unseen_rear true ohne den Zusatz ist ein Grund, in
        jeder Stufe und auch ohne Antrieb (Amadeus dürfte trotz nie gesehenem Heck drehen)."""
        grund = ('Zusatz heck_bestaetigt läuft, verlangt ist er nicht: cmd_vel_mission_gate '
                 'allow_look_around_unseen_rear true statt nicht deklariert oder false')
        for stufe in ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'):
            for antrieb in (False, True):
                if stufe == 'pruefen' and antrieb:
                    continue
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    b = (umsehen_beobachtung(antrieb) if stufe == 'umsehen'
                         else wiederfinden_beobachtung(stufe, antrieb))
                    b['wiederfinden_schalter'][rp.HECK_SCHALTER_TOR] = True
                    bereit, zeilen = self.bewerte(b, antrieb, stufe)
                    self.assertFalse(bereit)
                    self.assertIn(grund, zeilen[-1])
        # der Knoten mit Bestätigung ohne den Zusatz ebenso
        b = heck_beobachtung(tor=False, knoten=True)
        bereit, zeilen = self.bewerte(b, False, 'umsehen')
        self.assertFalse(bereit)
        self.assertIn('localization_look_around rear_unseen_confirmed true statt nicht '
                      'deklariert oder false', zeilen[-1])

    def test_ohne_zusatz_wie_vorher(self):
        """Ohne den Zusatz: Schalter false oder nicht deklariert ergibt dieselben Zeilen wie
        ohne Abfrage (aus wie vor dem Paket); nicht lesbar ist nur ein Hinweis."""
        for antrieb, erwartet in ((False, None), (True, True)):
            vorher = rp.bewerte_zustand(gute_beobachtung(antrieb), erwartet)[1]
            for wert in (False, rp.NICHT_DEKLARIERT):
                with self.subTest(antrieb=antrieb, wert=wert):
                    b = wiederfinden_beobachtung('aus', antrieb)
                    b['wiederfinden_schalter'][rp.HECK_SCHALTER_TOR] = wert
                    bereit, zeilen = self.bewerte(b, erwartet, 'aus')
                    self.assertTrue(bereit, zeilen[-1])
                    self.assertEqual(zeilen, vorher)
            b = wiederfinden_beobachtung('aus', antrieb)
            b['wiederfinden_schalter'][rp.HECK_SCHALTER_TOR] = None
            bereit, zeilen = self.bewerte(b, erwartet, 'aus')
            self.assertTrue(bereit, zeilen[-1])
            hinweis = ('HINWEIS: Wiederfinden-Zusatz cmd_vel_mission_gate '
                       'allow_look_around_unseen_rear nicht lesbar – ohne --heck-bestaetigt kein '
                       'Grund (nur true ließe das Drehen trotz nie gesehenem Heck zu)')
            self.assertEqual(zeilen.count(hinweis), 1)
            self.assertEqual([z for z in zeilen if z != hinweis], vorher)

    def test_nur_mit_umsehen(self):
        for stufe in ('aus', 'beobachten', 'pruefen', 'suchen'):
            with self.subTest(stufe=stufe):
                b = wiederfinden_beobachtung(stufe)
                b['wiederfinden_schalter'][rp.HECK_SCHALTER_TOR] = True
                bereit, zeilen = self.bewerte(b, False, stufe, False, True)
                self.assertFalse(bereit)
                self.assertIn(rp.HECK_GRUND, zeilen[-1])

    def test_schalter_paare_fragt_das_fahrtor_immer(self):
        for stufe in rp.WIEDERFINDEN_STUFEN:
            with self.subTest(stufe=stufe):
                paare = rp.schalter_paare(stufe)
                umsehen = stufe in ('umsehen', 'selbst')
                # alle Schalter der Stufen; die des Umsehen-Knotens nur, wo er läuft
                schalter = [(k, n) for k, n, _ab in rp.WIEDERFINDEN_SCHALTER
                            if k != rp.UMSEHEN_KNOTEN or umsehen]
                self.assertEqual(paare[:len(schalter)], schalter)
                self.assertEqual((rp.UMSEHEN_KNOTEN, 'forward_step') in paare, umsehen)
                self.assertIn(('cmd_vel_mission_gate', 'allow_look_around_step'), paare)
                self.assertEqual([p for p in paare if p in
                                  [(k, n) for k, n, *_ in rp.WIEDERFINDEN_WERTE]],
                                 [(k, n) for k, n, *_ in rp.WIEDERFINDEN_WERTE]
                                 if stufe == 'selbst' else [])
                self.assertEqual(len(paare), len(set(paare)))
                self.assertIn(rp.HECK_SCHALTER_TOR, paare)
                self.assertEqual(rp.HECK_SCHALTER_KNOTEN in paare, umsehen)
                self.assertEqual(rp.BEWEGUNG_SCHARF_SCHALTER in paare,
                                 stufe in rp.BEWEGUNG_SCHARF_STUFEN)
        self.assertIn('wf_paare = schalter_paare(wiederfinden)',
                      (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8'))

    def test_sender_auf_dem_sucheingang_nur_mit_zusatz(self):
        """Mit dem Zusatz sendet auf /cmd_vel_localization_raw genau localization_look_around
        (fehlt er, ein zweiter oder ein fremder: ein Grund); ohne den Zusatz ist jeder Sender
        dort ein Grund, auch der Umsehen-Knoten und auch mit umsehen."""
        self.assertEqual(rp.SUCHEINGANG, '/cmd_vel_localization_raw')
        self.assertNotIn(rp.SUCHEINGANG, rp.ERWARTETE_SENDER)          # aus wie vorher
        self.assertEqual(rp.erwartete_sender(rp.SUCHEINGANG), None)
        self.assertEqual(rp.erwartete_sender(rp.SUCHEINGANG, True), (rp.UMSEHEN_KNOTEN,))
        self.assertEqual(rp.erwartete_sender('/cmd_vel_nav', True), ('cmd_vel_mission_gate',))
        self.assertEqual(rp.erwartete_sender('/cmd_vel_nav'), ('cmd_vel_mission_gate',))
        bereit, zeilen = self.bewerte(heck_beobachtung(), False, 'umsehen', False, True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                      'collision_monitor -> niemand (localization_guard liest /cmd_vel_nav nur '
                      'mit); localization_look_around -> Fahrtor über /cmd_vel_localization_raw '
                      '(nur reines Drehen im Umsehen-Fenster, Zusatz heck_bestaetigt)', zeilen)
        for sender in ([], ['raumfahrt_werkzeug'],
                       [rp.UMSEHEN_KNOTEN, 'raumfahrt_werkzeug']):
            with self.subTest(sender=sender):
                bereit, zeilen = self.bewerte(heck_beobachtung(sender=sender), False, 'umsehen',
                                              False, True)
                self.assertFalse(bereit)
                self.assertIn('/cmd_vel_localization_raw sollte genau localization_look_around '
                              'senden (Zusatz heck_bestaetigt), senden: '
                              + (', '.join(sorted(sender)) or 'keiner'), zeilen[-1])
                self.assertFalse([z for z in zeilen if z.startswith('Fahrbefehlskette:')])
        # das Thema fehlt im Graphen ganz (niemand sendet oder empfängt): ebenso ein Grund
        b = heck_beobachtung()
        del b['endpunkte'][rp.SUCHEINGANG]
        bereit, zeilen = self.bewerte(b, False, 'umsehen', False, True)
        self.assertFalse(bereit)
        self.assertIn('/cmd_vel_localization_raw sollte genau localization_look_around senden '
                      '(Zusatz heck_bestaetigt), senden: keiner', zeilen[-1])
        # ohne den Zusatz: jeder Sender ist fremd (in jeder Stufe, ohne und mit Antrieb)
        for stufe in ('aus', 'suchen', 'umsehen'):
            for antrieb in (False, True):
                for sender in ([rp.UMSEHEN_KNOTEN], ['raumfahrt_werkzeug']):
                    with self.subTest(stufe=stufe, antrieb=antrieb, sender=sender):
                        b = (umsehen_beobachtung(antrieb) if stufe == 'umsehen'
                             else wiederfinden_beobachtung(stufe, antrieb))
                        b['endpunkte'][rp.SUCHEINGANG] = (list(sender),
                                                          ['cmd_vel_mission_gate'])
                        bereit, zeilen = self.bewerte(b, antrieb, stufe)
                        self.assertFalse(bereit)
                        self.assertIn('fremder Sender auf /cmd_vel_localization_raw: '
                                      + sender[0], zeilen[-1])
        # ohne Sender und ohne den Zusatz: Zeilen wie vorher
        for antrieb, erwartet in ((False, None), (True, True)):
            vorher = rp.bewerte_zustand(gute_beobachtung(antrieb), erwartet)[1]
            b = gute_beobachtung(antrieb)
            b['endpunkte'][rp.SUCHEINGANG] = ([], ['cmd_vel_mission_gate'])
            self.assertEqual(rp.bewerte_zustand(b, erwartet)[1], vorher)

    def test_waechter_rat_mit_heck(self):
        b = heck_beobachtung()
        b['lok_status'] = waechter_status_suchen('looking_around', ablauf='Umsehen laeuft')
        b['lok_status']['look_around'] = umsehen_block(fenster=1, schritte=1)
        zeile = rp._waechter_zeile(b, [], 'umsehen', False, True)
        self.assertIn(rp.WAECHTER_UMSEHEN_HECK_RAT, zeile)
        self.assertIn('nach dem Absetzen nicht direkt hinter ihm stehen bleiben', zeile)
        self.assertNotIn(rp.UMSEHEN_OHNE_HECK, zeile)

    def test_vor_start(self):
        for antrieb in (False, True):
            befund = {'wiederfinden': 'umsehen', 'heck_bestaetigt': True, 'pakete_fehlen': [],
                      'pakete_anzahl': 3}
            zeilen = rp.bewerte_vor_start(befund, antrieb)[1]
            self.assertIn('Wiederfinden: verlangt Zusatz heck_bestaetigt (' + rp.HECK_WIRKUNG
                          + '; den Stand der Knoten prüft der Start)', zeilen)
            self.assertFalse([z for z in zeilen if rp.HECK_GRUND in z])
        befund = {'wiederfinden': 'suchen', 'heck_bestaetigt': True, 'pakete_fehlen': [],
                  'pakete_anzahl': 3}
        frei, zeilen = rp.bewerte_vor_start(befund, False)
        self.assertFalse(frei)
        self.assertIn(rp.HECK_GRUND, zeilen[-1])

    def test_aufruf(self):
        with mock.patch.object(rp, 'vor_start', return_value=(rp.FREI, ['frei'])) as vorher, \
                mock.patch('builtins.print'):
            self.assertEqual(rp.main(['--vor-start', '--wiederfinden', 'umsehen',
                                      '--heck-bestaetigt']), rp.FREI)
        self.assertIs(vorher.call_args.kwargs['heck'], True)
        with mock.patch.object(rp, 'beobachte', return_value=heck_beobachtung()), \
                mock.patch.object(rp, 'glaetter_protokoll',
                                  return_value=heck_beobachtung()['glaetter_protokoll']), \
                mock.patch('builtins.print') as ausgabe:
            self.assertEqual(rp.main(['--zustand', '--ohne-antrieb', '--wiederfinden', 'umsehen',
                                      '--heck-bestaetigt']), rp.BEREIT)
        self.assertIn(self.ZEILE, '\n'.join(str(a[0][0]) for a in ausgabe.call_args_list))
        for argumente in (['--zustand', '--heck-bestaetigt'],
                          ['--vor-start', '--wiederfinden', 'suchen', '--heck-bestaetigt']):
            with self.subTest(argumente=argumente):
                fehler = io.StringIO()
                with contextlib.redirect_stderr(fehler), \
                        mock.patch.object(rp, 'beobachte') as sammeln, \
                        mock.patch.object(rp, 'vor_start') as vor:
                    with self.assertRaises(SystemExit) as ende:
                        rp.main(argumente)
                self.assertEqual(ende.exception.code, 2)
                self.assertIn(rp.HECK_GRUND, fehler.getvalue())
                sammeln.assert_not_called()
                vor.assert_not_called()


class NebenprogrammeTest(unittest.TestCase):
    """Hinweis vor dem Start: Was schon Rechenzeit braucht (KONZEPT 10.48). Sperrt nie."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.proc = Path(self.tmp.name)
        self.takt = os.sysconf('SC_CLK_TCK')
        self.eltern = {}

    def prozess(self, pid, name, prozent_vorher, eltern=1):
        (self.proc / str(pid)).mkdir(exist_ok=True)
        self.eltern[pid] = (name, eltern)
        self.zeit(pid, prozent_vorher)

    def zeit(self, pid, ticks):
        name, eltern = self.eltern[pid]
        (self.proc / str(pid) / 'stat').write_text(
            f'{pid} ({name}) S {eltern} 0 0 0 -1 0 0 0 0 0 {int(ticks)} 0 0 0 20 0 1 0 5\n')

    def messen(self, prozent, eigene_pid=900):
        """prozent: {pid: % eines Kerns} während der Messung"""
        stand = {pid: 1000 for pid in self.eltern}

        def warten(dauer):
            for pid, anteil in prozent.items():
                self.zeit(pid, stand[pid] + anteil / 100.0 * self.takt * dauer)
        for pid in self.eltern:
            self.zeit(pid, 1000)
        return rp.nebenprogramme(self.proc, eigene_pid, warten)

    def test_groesste_zuerst_je_name_zusammen_und_kleine_fehlen(self):
        for pid, name in ((10, 'rustdesk'), (11, 'claude-desktop'), (12, 'claude-desktop'),
                          (13, 'gnome-shell'), (14, 'a (b) c')):
            self.prozess(pid, name, 0)
        funde = self.messen({10: 40, 11: 12, 12: 10, 13: 5, 14: 30})
        self.assertEqual([n for n, _p in funde], ['rustdesk', 'a (b) c', 'claude-desktop'])
        self.assertAlmostEqual(dict(funde)['claude-desktop'], 22.0, delta=2.0)
        zeile = rp.nebenprogramme_zeile(funde)
        self.assertIn('rustdesk 40 %, a (b) c 30 %, claude-desktop 22 % eines Kerns', zeile)

    def test_hoechstens_fuenf_und_ohne_den_eigenen_prozess(self):
        for pid in range(20, 28):
            self.prozess(pid, f'p{pid}', 0)
        self.prozess(900, 'python3', 0, eltern=20)
        with mock.patch.object(rp, 'eigene_pids', return_value={'900', '20'}):
            funde = self.messen({pid: 50 for pid in self.eltern})
        self.assertEqual([n for n, _p in funde], ['p21', 'p22', 'p23', 'p24', 'p25'])

    def test_ohne_lesbare_prozesse_wird_nicht_gewartet(self):
        (self.proc / '77').mkdir()
        self.assertEqual(rp.nebenprogramme(
            self.proc, 1, lambda _s: self.fail('nichts zu messen')), [])
        self.assertEqual(rp.nebenprogramme(self.proc / 'fehlt', 1), [])

    def test_hinweis_sperrt_nie(self):
        ohne = {'pakete_fehlen': [], 'pakete_anzahl': 3}
        frei, zeilen = rp.bewerte_vor_start(ohne, False)
        self.assertFalse([z for z in zeilen if 'Nebenprogramme' in z])
        for funde in ([], [('rustdesk', 40.0)]):
            jetzt, mehr = rp.bewerte_vor_start(dict(ohne, nebenprogramme=funde), False)
            self.assertEqual((jetzt, mehr[-1]), (frei, zeilen[-1]))
            self.assertEqual(mehr[-2], rp.nebenprogramme_zeile(funde))


# Überschrift eines Auftrags, dessen Fahrt erst vor Ort freigegeben wird (seit K-6x): Sie
# sperrt den Antrieb, bis der Agent am Jetson nach der Antwort das Datum einträgt.
VOR_ORT = '(mit Antrieb, Freigabe folgt vor Ort)'
VOR_ORT_DATUM = 'freigegeben am {datetime.date.today():%d.%m.%Y}'


def auftrag_maengel(text: str) -> list:
    """Startet der Auftrag mit Antrieb: Ist seine Überschrift an dem Tag frei, an dem sie
    gebraucht wird? Gründe dagegen, leer = in Ordnung.

    Mit datierter Freigabe zählt der Tag „Festgehalten am TT.MM.JJJJ“. Endet die Überschrift
    mit VOR_ORT, muss sie jetzt sperren, der Schritt im Text stehen, der das Datum einträgt,
    und sie mit Datum frei sein."""
    if not re.search(r'start_raumfahrt\.sh[^\n]*--antrieb', text):
        return []
    titel = next(z.strip() for z in text.splitlines() if z.startswith('#'))
    tag = re.search(r'Festgehalten am ([0-9]{2})\.([0-9]{2})\.([0-9]{4})', text)
    if tag is None:
        return ['Auftrag mit Antrieb ohne „Festgehalten am TT.MM.JJJJ“']
    heute = date(int(tag.group(3)), int(tag.group(2)), int(tag.group(1)))
    schritt = f"'{VOR_ORT}'" in text and VOR_ORT_DATUM in text
    if titel.endswith(VOR_ORT):
        if not rp.auftrag_gruende(titel, heute):
            return ['die Überschrift sperrt den Antrieb nicht']
        if not schritt:
            return ['der Schritt fehlt, der nach der Freigabe vor Ort das Datum einträgt']
        titel = titel[:-len(VOR_ORT)] + f'(mit Antrieb, freigegeben am {heute:%d.%m.%Y})'
    elif schritt:                                     # das Datum ist schon eingetragen
        neu = re.search(r'freigegeben am ([0-9]{2})\.([0-9]{2})\.([0-9]{4})\)$', titel)
        if neu:
            heute = date(int(neu.group(3)), int(neu.group(2)), int(neu.group(1)))
    return rp.auftrag_gruende(titel, heute)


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
        # ROS2_AUSGABE: eine weitere Zeile der Ausgabe (etwa die Warnung des Glätters);
        # ROS2_WARTEN: läuft weiter, bis es diese Datei gibt (Prüfung des laufenden Starts).
        (bin_ / 'ros2').write_text(
            '#!/bin/bash\n'
            'if [ "$1" = launch ]; then echo "$*" >> "$ATTRAPPE/gestartet"\n'
            '  echo $$ > "$ATTRAPPE/launch_pid"; echo "ros2 launch läuft"\n'
            '  if [ -n "${ROS2_AUSGABE:-}" ]; then printf "%s\\n" "$ROS2_AUSGABE"; fi\n'
            '  if [ -n "${ROS2_WARTEN:-}" ]; then touch "$ATTRAPPE/launch_bereit"\n'
            '    while [ ! -e "$ROS2_WARTEN" ]; do sleep 0.05; done; fi\n'
            '  exit 0; fi\n'
            'exit 1\n')
        # Vorprüfung gespielt: letzte Zeile passend zur Rückgabe (wie das echte
        # Werkzeug), VOR_START_ZEILE ersetzt sie; ECHTES_PYTHON ruft stattdessen
        # das echte python3 mit denselben Argumenten (fehlendes Werkzeug, argparse).
        # Kartenprüfung gespielt: KARTE_AUSGABE ersetzt ihre Ausgabe (etwa die
        # des echten Werkzeugs, echte_kartenausgabe), ECHTE_KARTE ruft das echte
        # python3 (fehlendes oder abstürzendes Werkzeug).
        (bin_ / 'python3').write_text(
            '#!/bin/bash\n'
            'echo "$*" >> "$ATTRAPPE/python_aufrufe"\n'
            'case "$*" in\n'
            '  *karte_ansehen_pruefen.py*)\n'
            '    if [ -n "${ECHTE_KARTE:-}" ]; then exec "$ECHTE_KARTE" "$@"; fi\n'
            '    if [ -n "${KARTE_AUSGABE+x}" ]; then printf "%s" "$KARTE_AUSGABE"\n'
            '    else echo "Fassung: geprüft"; echo "KARTE $ATTRAPPE/karte.yaml"; fi\n'
            '    exit "${KARTE_RC:-0}" ;;\n'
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
            'stillstand_bestaetigt:=true hwt601_accel_ms:=100'])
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
            'stillstand_bestaetigt:=true hwt601_accel_ms:=100'])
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

    def test_zustand_liest_die_ausgabe_so_wie_das_skript_sie_umleitet(self):
        """Runde 3 (F0): Kanal 1 des laufenden Starts ist die Datei von --log, sonst die Umleitung.

        Das echte Skript ersetzt sich durch das gespielte ros2 launch; dessen
        Ausgabe liest glaetter_protokoll über /proc/<pid>/fd/1. Ein früherer
        Lauf in derselben, angehängten Datei zählt nicht (Zeile „PID … (ros2
        launch).“), eine --log-Datei leert das Skript beim Start. Das gilt auch
        für das Anfahrverhalten des Antriebs: 2000 ms aus dem früheren Lauf
        zählen nicht, die Zeile dieses Laufs schon.
        """
        for mit_log, warnung in ((True, True), (True, False), (False, True), (False, False)):
            with self.subTest(mit_log=mit_log, warnung=warnung):
                for name in ('ende', 'launch_bereit', 'launch_pid', 'gestartet'):
                    (self.tmp / name).unlink(missing_ok=True)
                start_txt = self.tmp / 'start.txt'
                log = self.tmp / 'raumfahrt.log'
                # früherer Lauf mit Warnung und 2000 ms: in start.txt vor dieser Zeile, in
                # log überschrieben
                frueher = HUMBLE_WARNUNG + '\n' + anfahr_zeile(2000) + '\n'
                start_txt.write_text(frueher + 'PID 1 (ros2 launch).\n')
                log.write_text(frueher)
                umgebung = dict(self.umgebung, ROS2_WARTEN=str(self.tmp / 'ende'))
                if warnung:
                    umgebung['ROS2_AUSGABE'] = HUMBLE_WARNUNG + '\n' + ANFAHR_ZEILE
                argumente = ['--steht-still', '--fassung', 'wohnung/v1']
                if mit_log:
                    argumente += ['--log', str(log)]
                with start_txt.open('a') as ausgabe:
                    lauf = subprocess.Popen(['bash', str(self.skript), *argumente],
                                            stdin=subprocess.DEVNULL, stdout=ausgabe,
                                            stderr=subprocess.STDOUT, env=umgebung,
                                            preexec_fn=self.sigint_wirkt)
                try:
                    ende = time.monotonic() + 30
                    while (not (self.tmp / 'launch_bereit').exists() and lauf.poll() is None
                           and time.monotonic() < ende):
                        time.sleep(0.05)
                    self.assertTrue((self.tmp / 'launch_bereit').exists(), start_txt.read_text())
                    protokoll = rp.glaetter_protokoll(Path('/proc'))
                    eigen = [s for s in protokoll['starts'] if s['pid'] == str(lauf.pid)]
                    self.assertEqual(eigen, [{
                        'pid': str(lauf.pid), 'datei': str(log if mit_log else start_txt),
                        'uebernommen': [rp.GLAETTER_UEBERNOMMEN[1]] if warnung else [],
                        'abgelehnt': [], 'wiederfinden': rp._wiederfinden_leer(),
                        'costmap_wartet': False,
                        'anfahren': ANFAHREN_OK if warnung else rp._anfahren_leer(),
                        'waechter': rp._waechter_leer(), 'fehler': None}], protokoll)
                finally:
                    (self.tmp / 'ende').touch()
                    self.assertEqual(lauf.wait(timeout=30), 0)
                if not mit_log:
                    self.assertIn(f'PID {lauf.pid} (ros2 launch).\nros2 launch läuft\n',
                                  start_txt.read_text())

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
            # genau vier Argumente: Karte, Antrieb, Stillstand, Anfahrzeit 100 ms (AT-2)
            self.assertEqual(zeile.split()[2:], [f'karte:={self.tmp / "karte.yaml"}',
                                                 f'antrieb:={antrieb}',
                                                 'stillstand_bestaetigt:=true',
                                                 'hwt601_accel_ms:=100'])

    def test_anfahrzeit_100_ms_in_beiden_exec_zeilen(self):
        """K-6c: start_raumfahrt.sh gibt immer hwt601_accel_ms:=100 weiter, mit und ohne --log
        (raumfahrt.launch.py hat als Vorgabe noch 2000: der Antrieb folgte Nav2 nur zu 11–22 %,
        AT-1b; am 10.12.2026 kroch Amadeus so)."""
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        befehle = [z.strip() for z in text.replace('\\\n', ' ').splitlines()
                   if z.strip().startswith('exec ')]
        self.assertEqual(len(befehle), 2, befehle)                # mit und ohne --log
        for befehl in befehle:
            with self.subTest(befehl=befehl):
                self.assertTrue(befehl.startswith('exec ros2 launch "$START" '), befehl)
                self.assertEqual(befehl.split().count('hwt601_accel_ms:=100'), 1, befehl)
                self.assertEqual(befehl.count('hwt601_accel_ms'), 1, befehl)
        self.assertIn('> "$LOG" 2>&1', befehle[0])
        # so gestartet: mit und ohne --log, mit und ohne Antrieb
        log = self.tmp / 'raumfahrt.log'
        for mit_log in (False, True):
            for antrieb in ((), ('--antrieb',)):
                with self.subTest(mit_log=mit_log, antrieb=antrieb):
                    (self.tmp / 'gestartet').unlink(missing_ok=True)
                    lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *antrieb,
                                       *(('--log', str(log)) if mit_log else ()))
                    self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                    self.assertEqual(self.gestartet(), [
                        f'launch {self.start} karte:={self.tmp / "karte.yaml"} '
                        f'antrieb:={"true" if antrieb else "false"} stillstand_bestaetigt:=true '
                        'hwt601_accel_ms:=100'])

    def test_vorpruefung_oder_karte_nicht_frei_startet_nichts(self):
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', VOR_START_RC='2')
        self.assertEqual(lauf.returncode, 2)
        self.assertNotIn('Vorprüfung fehlgeschlagen', lauf.stderr)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', KARTE_RC='1',
                           KARTE_AUSGABE='ABBRUCH: Kartenprüfung: Schwelle zu niedrig\n')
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

    def echte_kartenausgabe(self, fall):
        """Ausgabe und Rückgabe des echten karte_ansehen_pruefen.py (main).

        Gespielter Kartenspeicher und gespieltes /proc: ``gut`` (0, letzte Zeile
        KARTE …), ``ungeeignet`` (1, Rahmen odom), ``laeuft`` (2, AMCL läuft),
        ``auswahl`` (3, Fassung fehlt).
        """
        import contextlib
        from datetime import datetime, timezone
        import io
        import karte_ansehen_pruefen as pruefen
        from robot_map_manager.map_core import MapOrigin, MapRepository, MapSnapshot
        ordner = Path(tempfile.mkdtemp(prefix=f'{fall}_', dir=self.tmp))
        wurzel, proc = ordner / 'speicher', ordner / 'proc'
        proc.mkdir()
        zellen = []
        for y in range(40):
            for x in range(60):
                innen = 5 <= x < 55 and 5 <= y < 35
                rand = x in (5, 54) or y in (5, 34)
                zellen.append((100 if rand else 0) if innen else -1)
        karte = MapSnapshot.from_values(
            width=60, height=40, resolution=pruefen.als_float32(0.05),
            frame_id='odom' if fall == 'ungeeignet' else 'map',
            origin=MapOrigin(-1.0, -2.0, 0.0, 0.0, 0.0, 0.0, 1.0), cells=zellen)
        fassung = MapRepository(wurzel, default_name='wohnung').save(
            karte, now=datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc))
        if fall == 'laeuft':
            (proc / '3999999').mkdir()
            (proc / '3999999' / 'cmdline').write_bytes(b'/opt/ros/humble/lib/nav2_amcl/amcl\0')
        auswahl = 'wohnung/gibtsnicht' if fall == 'auswahl' else f'wohnung/{fassung.version}'
        ausgabe = io.StringIO()
        with contextlib.redirect_stdout(ausgabe):
            rueckgabe = pruefen.main([auswahl, '--kartenspeicher', str(wurzel), '--raumspeicher',
                                      str(self.tmp / 'raeume'), '--proc', str(proc)])
        return ausgabe.getvalue(), rueckgabe

    def test_kartenpruefung_gilt_mit_ihrer_eigenen_ausgabe(self):
        """Rückgabe und Ausgabe des echten Werkzeugs: 1 ungeeignet, 2 nicht frei, 3 Auswahl."""
        for fall, erwartet in (('ungeeignet', 1), ('laeuft', 2), ('auswahl', 3)):
            with self.subTest(fall=fall):
                ausgabe, rueckgabe = self.echte_kartenausgabe(fall)
                self.assertEqual(rueckgabe, erwartet, ausgabe)
                self.assertTrue(ausgabe.startswith('ABBRUCH: '), ausgabe)
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                                   KARTE_AUSGABE=ausgabe, KARTE_RC=str(rueckgabe))
                self.assertEqual(lauf.returncode, erwartet, lauf.stdout + lauf.stderr)
                self.assertIn(ausgabe.strip(), lauf.stdout)
                self.assertNotIn('Kartenprüfung fehlgeschlagen', lauf.stderr)
        self.assertIn('ABBRUCH: Es läuft schon ein anderer Start; nichts gestartet:\n  PID '
                      '3999999: nav2_amcl', self.echte_kartenausgabe('laeuft')[0])
        self.assertFalse(any('--vor-start' in a for a in self.python_aufrufe()))
        self.assertEqual(self.gestartet(), [])
        # gut: die letzte Zeile nennt die Karte, mit ihr wird gestartet
        ausgabe, rueckgabe = self.echte_kartenausgabe('gut')
        self.assertEqual(rueckgabe, 0, ausgabe)
        karte = ausgabe.strip().splitlines()[-1][len('KARTE '):]
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', KARTE_AUSGABE=ausgabe)
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(self.gestartet(), [f'launch {self.start} karte:={karte} antrieb:=false '
                                            'stillstand_bestaetigt:=true hwt601_accel_ms:=100'])

    def test_kartenpruefung_fehlt_oder_bricht_ab(self):
        """Dritte Gegenprüfung: python3 („can't open file“ 2, Absturz 1) hieß nicht frei bzw.
        Karte ungeeignet. Ohne die Zeile des Werkzeugs: Abbruch mit 3, nichts gestartet."""
        werkzeug = self.skript.parent / 'karte_ansehen_pruefen.py'
        self.assertFalse(werkzeug.exists())
        # (1) Werkzeug fehlt: das echte python3 endet mit 2
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                           ECHTE_KARTE=sys.executable)
        self.assertIn("can't open file", lauf.stderr)
        self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertIn('ABBRUCH: Kartenprüfung fehlgeschlagen (Rückgabe 2); nichts gestartet.',
                      lauf.stderr)
        # (2) unbehandelter Fehler (fehlendes Modul): das echte python3 endet mit 1
        werkzeug.write_text('import yaml_gibt_es_hier_nicht\n')
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--antrieb',
                           ECHTE_KARTE=sys.executable)
        self.assertIn('ModuleNotFoundError', lauf.stderr)
        self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertIn('ABBRUCH: Kartenprüfung fehlgeschlagen (Rückgabe 1); nichts gestartet.',
                      lauf.stderr)
        # (3) argparse lehnt ab (2) und ein Fehler nach einer Zeile (1)
        for text, rueckgabe in (('import argparse\nargparse.ArgumentParser().parse_args()\n', 2),
                                ("print('Fassung: wohnung/v1')\nraise RuntimeError('kaputt')\n",
                                 1)):
            with self.subTest(text=text):
                werkzeug.write_text(text)
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                                   ECHTE_KARTE=sys.executable)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(f'ABBRUCH: Kartenprüfung fehlgeschlagen (Rückgabe {rueckgabe})',
                              lauf.stderr)
        # (4) gespielt: Rückgabe und Ausgabe passen nicht zusammen
        for ausgabe, rueckgabe in (('Fassung: geprüft\n', 0), ('', 0), ('KARTE\n', 0),
                                   ('Fassung: geprüft\nKARTE /x/map.yaml\nnoch was\n', 0),
                                   ('Fassung: geprüft\n', 1), ('Traceback …\n', 1),
                                   ('ABBRUCH: Kartenprüfung: kaputt\n', 2), ('', 2),
                                   ('Fassung: geprüft\n', 3), ('ABBRUCH: x\n', 4),
                                   ('ABBRUCH: x\n', 139)):
            with self.subTest(ausgabe=ausgabe, rueckgabe=rueckgabe):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                                   KARTE_AUSGABE=ausgabe, KARTE_RC=str(rueckgabe))
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(f'ABBRUCH: Kartenprüfung fehlgeschlagen (Rückgabe {rueckgabe}); '
                              'nichts gestartet.', lauf.stderr)
        self.assertFalse(any('--vor-start' in a for a in self.python_aufrufe()))
        self.assertEqual(self.gestartet(), [])
        # die Kartendatei aus der Zeile fehlt: Karte ungeeignet (wie bisher)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                           KARTE_AUSGABE=f'KARTE {self.tmp / "fehlt.yaml"}\n')
        self.assertEqual(lauf.returncode, 1, lauf.stdout + lauf.stderr)
        self.assertIn('ABBRUCH: keine Kartendatei ermittelt.', lauf.stderr)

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

    @staticmethod
    def kern_stufen():
        """WIEDERFINDEN_STUFEN und WIEDERFINDEN_GEBAUT aus raumfahrt_kern.launch.py (ohne launch)."""
        import ast
        datei = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
        werte = {}
        for knoten in ast.parse(datei.read_text(encoding='utf-8')).body:
            if (isinstance(knoten, ast.Assign) and len(knoten.targets) == 1
                    and isinstance(knoten.targets[0], ast.Name)
                    and knoten.targets[0].id in ('WIEDERFINDEN_STUFEN', 'WIEDERFINDEN_GEBAUT')):
                werte[knoten.targets[0].id] = ast.literal_eval(knoten.value)
        return werte['WIEDERFINDEN_STUFEN'], werte['WIEDERFINDEN_GEBAUT']

    def test_wiederfinden_geht_nur_mit_der_option_an_den_start(self):
        """Paket Wiederfinden: --wiederfinden STUFE wird wiederfinden:=STUFE (mit und ohne
        --log, mit und ohne Antrieb); startbar genau die gebauten Stufen des Kerns, pruefen
        nur ohne Antrieb (test_pruefen_nur_ohne_antrieb), suchen und umsehen auch mit
        Antrieb."""
        stufen, gebaut = self.kern_stufen()
        self.assertEqual(gebaut, ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen',
                                  'selbst'))
        log = self.tmp / 'raumfahrt.log'
        # selbst startet nur mit --heck-bestaetigt (test_selbst_start.py)
        for stufe in gebaut[:-1]:
            for mit_log in (False, True):
                for antrieb in ((), ('--antrieb',)) if stufe != 'pruefen' else ((),):
                    with self.subTest(stufe=stufe, mit_log=mit_log, antrieb=antrieb):
                        for name in ('gestartet', 'python_aufrufe'):
                            (self.tmp / name).unlink(missing_ok=True)
                        lauf = self.starte('--steht-still', '--wiederfinden', stufe, '--fassung',
                                           'wohnung/v1', *antrieb,
                                           *(('--log', str(log)) if mit_log else ()))
                        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                        self.assertEqual(self.gestartet(), [
                            f'launch {self.start} karte:={self.tmp / "karte.yaml"} '
                            f'antrieb:={"true" if antrieb else "false"} '
                            f'stillstand_bestaetigt:=true hwt601_accel_ms:=100 '
                            f'wiederfinden:={stufe}'])
                        self.assertIn(f'Wiederfinden: Stufe {stufe} (wiederfinden:={stufe})',
                                      lauf.stdout.splitlines())
                        zeilen = lauf.stdout.splitlines()
                        pid = next(z for z in zeilen if z.startswith('PID '))
                        # die Zeile steht vor der PID-Zeile (danach ist es ros2 launch)
                        self.assertLess(zeilen.index(f'Wiederfinden: Stufe {stufe} '
                                                     f'(wiederfinden:={stufe})'),
                                        zeilen.index(pid))
                        # dieselbe Stufe an die Vorprüfung und in die Zeile zum Zustand
                        aufrufe = self.python_aufrufe()
                        self.assertEqual(len(aufrufe), 2)
                        self.assertRegex(aufrufe[1], r'raumfahrt_pruefen\.py --vor-start '
                                         r'--start-pid \d+' + (' --antrieb' if antrieb else '')
                                         + f' --wiederfinden {stufe}$')
                        modus = '--antrieb' if antrieb else '--ohne-antrieb'
                        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand "
                                      f"{modus} --wiederfinden {stufe}'", lauf.stdout)
        # ohne die Option kein Argument und keine Zeile (wie vor dem Paket)
        for name in ('gestartet', 'python_aufrufe'):
            (self.tmp / name).unlink(missing_ok=True)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertNotIn('wiederfinden', self.gestartet()[0])
        self.assertNotIn('Wiederfinden: Stufe', lauf.stdout)
        self.assertNotIn('wiederfinden', ' '.join(self.python_aufrufe()))
        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb'",
                      lauf.stdout)

    def test_vorpruefung_kennt_die_stufen_des_skripts(self):
        """Das echte Werkzeug nimmt jede Stufe an, die das Skript startet, und lehnt die nicht
        gebauten ab wie das Skript (argparse); „nur ohne Antrieb“ gilt in beiden gleich."""
        _stufen, gebaut = self.kern_stufen()
        for stufe in gebaut:
            self.assertEqual(rp._wiederfinden_stufe_argument(stufe), stufe)
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        for stufe in rp.WIEDERFINDEN_NUR_OHNE_ANTRIEB:
            self.assertIn(f'ABBRUCH: --wiederfinden {stufe} nur ohne --antrieb', text)

    def test_pruefen_nur_ohne_antrieb(self):
        """Entscheidung des Integrators 3.8: pruefen geht nur zusammen mit suchen mit Antrieb an
        den Roboter; --wiederfinden pruefen --antrieb bricht ab (Rückgabe 3), bevor
        Kartenprüfung oder Vorprüfung laufen, und nennt suchen als Weg. Ohne Antrieb startet
        es; suchen startet auch mit Antrieb (test_wiederfinden_geht_nur_mit_der_option…)."""
        for argumente in (('--antrieb', '--wiederfinden', 'pruefen'),
                          ('--wiederfinden', 'pruefen', '--antrieb')):
            with self.subTest(argumente=argumente):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *argumente)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn('ABBRUCH: --wiederfinden pruefen nur ohne --antrieb: pruefen geht '
                              'nur zusammen\nmit suchen mit Antrieb an den Roboter (Entscheidung '
                              'des Integrators 3.8); mit\n--antrieb also --wiederfinden suchen '
                              '(schließt pruefen ein); nichts gestartet.', lauf.stderr)
                self.assertNotIn('noch nicht gebaut', lauf.stderr)
                self.assertNotIn('WARNUNG', lauf.stdout)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])                # weder Karte noch Vorprüfung
        # ohne Antrieb: gestartet, mit derselben Stufe an Vorprüfung und Zustand
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--wiederfinden',
                           'pruefen')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertEqual(self.gestartet(), [
            f'launch {self.start} karte:={self.tmp / "karte.yaml"} antrieb:=false '
            'stillstand_bestaetigt:=true hwt601_accel_ms:=100 wiederfinden:=pruefen'])
        self.assertRegex(self.python_aufrufe()[1], r'raumfahrt_pruefen\.py --vor-start '
                         r'--start-pid \d+ --wiederfinden pruefen$')
        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb "
                      "--wiederfinden pruefen'", lauf.stdout)

    def test_nicht_gebaute_oder_falsche_stufe_startet_nichts(self):
        stufen, gebaut = self.kern_stufen()
        self.assertEqual(stufen, ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen',
                                  'selbst'))
        for stufe in [s for s in stufen if s not in gebaut]:
            for antrieb in ((), ('--antrieb',)):
                with self.subTest(stufe=stufe, antrieb=antrieb):
                    lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *antrieb,
                                       '--wiederfinden', stufe)
                    self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                    self.assertIn(f'ABBRUCH: --wiederfinden {stufe} ist noch nicht gebaut '
                                  '(startbar: aus,\nbeobachten, pruefen ohne Antrieb, suchen); '
                                  'nichts gestartet.', lauf.stderr)
        for stufe in ('Beobachten', 'AUS', 'an', 'true', 'aus ', 'beobachten,pruefen', '1'):
            with self.subTest(stufe=stufe):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--wiederfinden',
                                   stufe)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(f'ABBRUCH: --wiederfinden „{stufe}“ gibt es nicht', lauf.stderr)
        for argumente in (('--wiederfinden',), ('--wiederfinden', '--antrieb'),
                          ('--wiederfinden', ''), ('--wiederfinden', '-x'),
                          ('--wiederfinden', 'aus', '--wiederfinden', 'beobachten'),
                          ('wiederfinden:=beobachten',)):
            with self.subTest(argumente=argumente):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *argumente)
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn('[--wiederfinden STUFE]', lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])                # weder Karte noch Vorprüfung

    def test_hilfe_und_kopf_nennen_wiederfinden(self):
        lauf = self.starte('-h')
        self.assertEqual(lauf.returncode, 0)
        self.assertNotIn('noch nicht gebaut', lauf.stdout)        # alle Stufen und Zusätze
        for teil in ('--wiederfinden STUFE', 'beobachten', 'pruefen',
                     'nur ohne --antrieb', 'suchen', 'mit --antrieb statt pruefen',
                     '--bewegung-scharf   Zusatz des Pakets Wiederfinden, nur mit '
                     '--wiederfinden\n                      pruefen, suchen, umsehen oder selbst',
                     'ohne Drehung bemerkt er nicht',
                     'umsehen (dazu\n                      Umsehen-Fenster des Wächters',
                     'lehnt der Umsehen-Knoten jedes Fenster ab',
                     '--heck-bestaetigt   Zusatz des Pakets Wiederfinden, nur mit --wiederfinden\n'
                     '                      umsehen oder selbst (dort Pflicht): Beim Umsehen\n'
                     '                      dreht Amadeus von selbst auf der Stelle; nach dem\n'
                     '                      Absetzen nicht direkt hinter ihm stehen bleiben\n'
                     '                      (KONZEPT 10.18).'):
            self.assertIn(teil, lauf.stdout)
        self.assertNotIn('umsehen: noch', lauf.stdout)
        self.assertNotIn('heck-bestaetigt   Zusatz des Pakets Wiederfinden: noch', lauf.stdout)
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        kopf = text.split('\nset -euo pipefail', 1)[0]
        self.assertNotIn('noch nicht gebaut', kopf)
        for teil in ('--wiederfinden STUFE', 'wiederfinden:=STUFE',
                     'WIEDERFINDEN_STUFEN', 'WIEDERFINDEN_GEBAUT', 'NUR OHNE --antrieb',
                     'Entscheidung des Integrators 3.8', 'WIEDERFINDEN_NUR_OHNE_ANTRIEB',
                     '--bewegung-scharf: Zusatz des Pakets Wiederfinden',
                     'WIEDERFINDEN_ZUSAETZE_GEBAUT', 'wiederfinden_bewegung_scharf:=true',
                     '--heck-bestaetigt: Zusatz des Pakets Wiederfinden',
                     'wiederfinden_heck_bestaetigt:=true', 'WIEDERFINDEN_ZUSATZ_WEITERE',
                     'KONZEPT 10.18', 'WIEDERFINDEN_ZUSAETZE'):
            self.assertIn(teil, kopf)
        self.assertIn('Nach dem Absetzen nicht direkt hinter ihm stehen bleiben', ' '.join(
            zeile.lstrip('# ') for zeile in kopf.splitlines()))
        self.assertNotIn('heck-bestaetigt: Zusatz des Pakets Wiederfinden, noch nicht', kopf)
        self.assertIn('Drehung bemerkt er nicht', ' '.join(
            zeile.lstrip('# ') for zeile in kopf.splitlines()))
        self.assertNotIn('suchen ist noch nicht gebaut', kopf)
        self.assertNotIn('suchen ist noch nicht gebaut', lauf.stdout)

    def test_heck_bestaetigt_geht_nur_mit_umsehen_an_den_start(self):
        """Zusatz heck_bestaetigt: --heck-bestaetigt wird wiederfinden_heck_bestaetigt:=true
        (mit und ohne --antrieb und --log, in jeder Reihenfolge), dieselbe Option geht an die
        Vorprüfung und in die Zeile zum Zustand; vor der PID-Zeile steht der Hinweis
        (KONZEPT 10.18)."""
        (gebaut,) = kern_konstanten('WIEDERFINDEN_ZUSAETZE_GEBAUT')
        self.assertEqual(gebaut['wiederfinden_heck_bestaetigt'][0], ('umsehen', 'selbst'))
        log = self.tmp / 'raumfahrt.log'
        for antrieb in ((), ('--antrieb',)):
            for mit_log in (False, True):
                for zuerst in (False, True):
                    with self.subTest(antrieb=antrieb, mit_log=mit_log, zuerst=zuerst):
                        for name in ('gestartet', 'python_aufrufe'):
                            (self.tmp / name).unlink(missing_ok=True)
                        optionen = ['--wiederfinden', 'umsehen']
                        optionen = (['--heck-bestaetigt'] + optionen if zuerst
                                    else optionen + ['--heck-bestaetigt'])
                        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                                           *optionen, *antrieb,
                                           *(('--log', str(log)) if mit_log else ()))
                        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                        self.assertEqual(self.gestartet(), [
                            f'launch {self.start} karte:={self.tmp / "karte.yaml"} '
                            f'antrieb:={"true" if antrieb else "false"} '
                            f'stillstand_bestaetigt:=true hwt601_accel_ms:=100 '
                            f'wiederfinden:=umsehen wiederfinden_heck_bestaetigt:=true'])
                        aufrufe = self.python_aufrufe()
                        self.assertRegex(aufrufe[1], r'raumfahrt_pruefen\.py --vor-start '
                                         r'--start-pid \d+' + (' --antrieb' if antrieb else '')
                                         + ' --wiederfinden umsehen --heck-bestaetigt$')
                        modus = '--antrieb' if antrieb else '--ohne-antrieb'
                        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand "
                                      f"{modus} --wiederfinden umsehen --heck-bestaetigt'",
                                      lauf.stdout)
                        zeilen = lauf.stdout.splitlines()
                        hinweis = ('Wiederfinden: Zusatz heck_bestaetigt '
                                   '(wiederfinden_heck_bestaetigt:=true) – Beim')
                        pid = next(z for z in zeilen if z.startswith('PID '))
                        self.assertLess(zeilen.index(hinweis), zeilen.index(pid))
                        self.assertIn('Umsehen dreht Amadeus von selbst auf der Stelle; nach '
                                      'dem Absetzen nicht direkt\nhinter ihm stehen bleiben '
                                      '(KONZEPT 10.18).', lauf.stdout)
        # mit bewegung_scharf zusammen: beide Argumente
        for name in ('gestartet', 'python_aufrufe'):
            (self.tmp / name).unlink(missing_ok=True)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--wiederfinden',
                           'umsehen', '--bewegung-scharf', '--heck-bestaetigt')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertTrue(self.gestartet()[0].endswith(
            'wiederfinden:=umsehen wiederfinden_bewegung_scharf:=true '
            'wiederfinden_heck_bestaetigt:=true'), self.gestartet())
        # ohne die Option: kein Argument, kein Hinweis (wie vorher)
        for name in ('gestartet', 'python_aufrufe'):
            (self.tmp / name).unlink(missing_ok=True)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--wiederfinden',
                           'umsehen')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertNotIn('heck', self.gestartet()[0])
        self.assertNotIn('heck', '\n'.join(self.python_aufrufe()))
        self.assertNotIn('heck_bestaetigt', lauf.stdout)

    def test_heck_bestaetigt_ohne_umsehen_startet_nichts(self):
        """--heck-bestaetigt ohne --wiederfinden umsehen bricht ab (Rückgabe 3), bevor
        Kartenprüfung oder Vorprüfung laufen, mit jeder anderen Stufe und mit und ohne Antrieb;
        zweimal die Option ist ein Aufruffehler."""
        grund = ('ABBRUCH: --heck-bestaetigt nur mit --wiederfinden umsehen oder selbst (Zusatz '
                 'des Pakets\nWiederfinden: Amadeus dreht beim Umsehen von selbst auf der '
                 'Stelle); nichts\ngestartet.')
        for mehr in ((), ('--antrieb',), ('--wiederfinden', 'aus'),
                     ('--wiederfinden', 'beobachten'), ('--wiederfinden', 'pruefen'),
                     ('--wiederfinden', 'suchen'), ('--wiederfinden', 'suchen', '--antrieb'),
                     ('--wiederfinden', 'suchen', '--bewegung-scharf')):
            with self.subTest(mehr=mehr):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *mehr,
                                   '--heck-bestaetigt')
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(grund, lauf.stderr)
                self.assertNotIn('WARNUNG', lauf.stdout)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--wiederfinden',
                           'umsehen', '--heck-bestaetigt', '--heck-bestaetigt')
        self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
        self.assertIn('[--heck-bestaetigt]', lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])                # weder Karte noch Vorprüfung

    def test_bewegung_scharf_geht_nur_mit_pruefen_oder_suchen_an_den_start(self):
        """Zusatz bewegung_scharf: --bewegung-scharf wird wiederfinden_bewegung_scharf:=true
        (mit und ohne --log, in jeder Reihenfolge der Optionen), dieselbe Option geht an die
        Vorprüfung und in die Zeile zum Zustand; pruefen nur ohne Antrieb, suchen auch mit."""
        (gebaut,) = kern_konstanten('WIEDERFINDEN_ZUSAETZE_GEBAUT')
        # beide Zusätze gebaut (heck_bestaetigt: test_heck_bestaetigt_geht_nur_mit_umsehen…)
        self.assertEqual(set(gebaut), {'wiederfinden_bewegung_scharf',
                                       'wiederfinden_heck_bestaetigt'})
        self.assertEqual(gebaut['wiederfinden_bewegung_scharf'][0],
                         ('pruefen', 'suchen', 'umsehen', 'selbst'))
        log = self.tmp / 'raumfahrt.log'
        for stufe, antrieb in (('pruefen', ()), ('suchen', ()), ('suchen', ('--antrieb',)),
                               ('umsehen', ()), ('umsehen', ('--antrieb',))):
            for mit_log in (False, True):
                for zuerst in (False, True):
                    with self.subTest(stufe=stufe, antrieb=antrieb, mit_log=mit_log,
                                      zuerst=zuerst):
                        for name in ('gestartet', 'python_aufrufe'):
                            (self.tmp / name).unlink(missing_ok=True)
                        optionen = ['--wiederfinden', stufe]
                        optionen = (['--bewegung-scharf'] + optionen if zuerst
                                    else optionen + ['--bewegung-scharf'])
                        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1',
                                           *optionen, *antrieb,
                                           *(('--log', str(log)) if mit_log else ()))
                        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
                        self.assertEqual(self.gestartet(), [
                            f'launch {self.start} karte:={self.tmp / "karte.yaml"} '
                            f'antrieb:={"true" if antrieb else "false"} '
                            f'stillstand_bestaetigt:=true hwt601_accel_ms:=100 '
                            f'wiederfinden:={stufe} wiederfinden_bewegung_scharf:=true'])
                        aufrufe = self.python_aufrufe()
                        self.assertEqual(len(aufrufe), 2)
                        self.assertRegex(aufrufe[1], r'raumfahrt_pruefen\.py --vor-start '
                                         r'--start-pid \d+' + (' --antrieb' if antrieb else '')
                                         + f' --wiederfinden {stufe} --bewegung-scharf$')
                        modus = '--antrieb' if antrieb else '--ohne-antrieb'
                        self.assertIn("'python3 tools/kartierung/raumfahrt_pruefen.py --zustand "
                                      f"{modus} --wiederfinden {stufe} --bewegung-scharf'",
                                      lauf.stdout)
                        zeilen = lauf.stdout.splitlines()
                        zusatz = ('Wiederfinden: Zusatz bewegung_scharf '
                                  '(wiederfinden_bewegung_scharf:=true) – Bewegung')
                        pid = next(z for z in zeilen if z.startswith('PID '))
                        self.assertLess(zeilen.index(zusatz), zeilen.index(pid))
        # ohne die Option kein Argument, keine Zeile, keine Option an die Prüfung
        for name in ('gestartet', 'python_aufrufe'):
            (self.tmp / name).unlink(missing_ok=True)
        lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', '--wiederfinden',
                           'suchen')
        self.assertEqual(lauf.returncode, 0, lauf.stdout + lauf.stderr)
        self.assertNotIn('bewegung', self.gestartet()[0])
        self.assertNotIn('bewegung', '\n'.join(self.python_aufrufe()))
        self.assertNotIn('bewegung_scharf', lauf.stdout)

    def test_bewegung_scharf_ohne_passende_stufe_startet_nichts(self):
        """--bewegung-scharf ohne --wiederfinden oder mit aus, beobachten bricht ab
        (Rückgabe 3), bevor Kartenprüfung oder Vorprüfung laufen; mit pruefen und --antrieb
        gilt die Regel „pruefen nur ohne --antrieb“. Zweimal die Option ist ein
        Aufruffehler. Mit umsehen startet der Zusatz (test_bewegung_scharf_geht_nur_mit…)."""
        grund = ('ABBRUCH: --bewegung-scharf nur mit --wiederfinden pruefen, suchen, umsehen '
                 'oder selbst\n'
                 '(Zusatz des Pakets Wiederfinden: Bewegung ohne Fahrbefehl entzieht die\n'
                 'Standortfreigabe der laufenden Lageprüfung); nichts gestartet.')
        for mehr in ((), ('--wiederfinden', 'aus'), ('--wiederfinden', 'beobachten'),
                     ('--antrieb',), ('--wiederfinden', 'aus', '--antrieb')):
            with self.subTest(mehr=mehr):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *mehr,
                                   '--bewegung-scharf')
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(grund, lauf.stderr)
                self.assertNotIn('WARNUNG', lauf.stdout)
        for mehr, text in (
                (('--wiederfinden', 'pruefen', '--antrieb'),
                 'ABBRUCH: --wiederfinden pruefen nur ohne --antrieb'),
                (('--wiederfinden', 'suchen', '--bewegung-scharf'),
                 '[--wiederfinden STUFE] [--bewegung-scharf]')):
            with self.subTest(mehr=mehr):
                lauf = self.starte('--steht-still', '--fassung', 'wohnung/v1', *mehr,
                                   '--bewegung-scharf')
                self.assertEqual(lauf.returncode, 3, lauf.stdout + lauf.stderr)
                self.assertIn(text, lauf.stderr)
                self.assertNotIn(grund, lauf.stderr)
        self.assertEqual(self.gestartet(), [])
        self.assertEqual(self.python_aufrufe(), [])                # weder Karte noch Vorprüfung

    def test_skript_syntax(self):
        self.assertEqual(subprocess.run(['bash', '-n', str(HIER / 'start_raumfahrt.sh')]
                                        ).returncode, 0)
        self.assertEqual(subprocess.run([sys.executable, '-m', 'py_compile',
                                         str(HIER / 'raumfahrt_pruefen.py')]).returncode, 0)
        self.assertNotIn('--neueste-fassung', (HIER / 'start_raumfahrt.sh').read_text())

    def test_aktueller_auftrag_mit_antrieb_traegt_die_datierte_freigabe(self):
        """K-6i (11.12.2026): Der Auftrag hieß „… (mit Antrieb)“ ohne Datum; der
        erste Start am Jetson war darum NICHT FREI. Startet der aktuelle Auftrag
        die Raumfahrt mit Antrieb (start_raumfahrt.sh … --antrieb im Text), muss
        seine Überschrift an dem Tag frei sein, an dem sie gebraucht wird
        (auftrag_maengel). Aufträge ohne diesen Start (keiner, ohne Antrieb,
        aufgebockt) sind nicht gemeint."""
        self.assertEqual(auftrag_maengel(rp.AUFTRAG.read_text(encoding='utf-8')), [])

    def test_auftrag_maengel(self):
        """Datierte Freigabe wie bisher; oder (K-6x) bis zur Freigabe vor Ort gesperrt, dann
        steht der Schritt im Auftrag, der das Datum einträgt."""
        start = 'nohup bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb\n'
        kopf = rp.AUFTRAG_KOPF + 'K-6x – Probe '

        def text(ende, tag='Festgehalten am 23.12.2026.', schritt=''):
            return f'{kopf}{ende}\n\n{tag}\n{schritt}{start}'

        schritt = f"alt = '{VOR_ORT}'\n{VOR_ORT_DATUM}\n"
        self.assertEqual(auftrag_maengel('# Aktueller Auftrag der Handkartierung: keiner\n'), [])
        self.assertEqual(auftrag_maengel(text('(mit Antrieb, freigegeben am 23.12.2026)')), [])
        self.assertEqual(auftrag_maengel(text(VOR_ORT, schritt=schritt)), [])
        # am Tag der Fahrt eingetragen, später als „Festgehalten“
        self.assertEqual(auftrag_maengel(text('(mit Antrieb, freigegeben am 27.12.2026)',
                                              schritt=schritt)), [])
        for schlecht, wort in (
                (text('(mit Antrieb)'), 'Freigabe mit Datum fehlt'),              # K-6i
                (text('(mit Antrieb, freigegeben am 27.12.2026)'), 'Zukunft'),
                (text(VOR_ORT), 'Schritt'),
                (text(VOR_ORT, tag='', schritt=schritt), 'Festgehalten'),
                (text('und K-6w ' + VOR_ORT, schritt=schritt), 'mehr als eine Stufe'),
                (text('ohne Antrieb ' + VOR_ORT, schritt=schritt), 'ohne Antrieb')):
            with self.subTest(auftrag=schlecht):
                self.assertIn(wort, ' | '.join(auftrag_maengel(schlecht)))
        # solange die Freigabe folgt, bleibt der Antrieb gesperrt (Produkt unverändert)
        self.assertTrue(rp.auftrag_gruende(kopf + VOR_ORT, date(2026, 12, 23)))

    def test_drehgrenze_wie_im_profil_der_raumfahrt(self):
        """K-6i: Die geprüfte Drehgrenze ist die aus nav2_raumfahrt.yaml."""
        import yaml
        profil = yaml.safe_load((REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_raumfahrt.yaml')
                                .read_text(encoding='utf-8'))
        self.assertEqual(profil['controller_server']['ros__parameters']['FollowPath'][
            'max_angular_accel'], rp.REGLER_DREHGRENZE)

    def test_kopf_nennt_die_datierte_freigabe(self):
        """K-6c (F3): Der Kopf des Skripts nennt das Muster mit Datum, nicht das alte."""
        text = (HIER / 'start_raumfahrt.sh').read_text(encoding='utf-8')
        kopf = ' '.join(z.lstrip('#').strip()
                        for z in text.split('\nset -euo pipefail', 1)[0].splitlines())
        kopf = ' '.join(kopf.split())
        for teil in ('# Aktueller Auftrag der Handkartierung: K-6… – TITEL '
                     + rp.AUFTRAG_FREIGABE_TEXT, f'höchstens {rp.FREIGABE_TAGE} Tage',
                     'ohne Toleranz für eine falsch gehende Uhr', 'tools/kartierung/README.md',
                     'Raumfahrt auf der Handkarte'):
            self.assertIn(teil, kopf)
        self.assertNotIn('„(mit Antrieb)“', kopf)
        # der Abschnitt der README gibt es so
        self.assertIn('### Raumfahrt auf der Handkarte',
                      (HIER / 'README.md').read_text(encoding='utf-8'))


# ---------------------------------------------------------------------------
#  Mit ROS (nur auf Wunsch): gespielter Start, echtes Werkzeug
# ---------------------------------------------------------------------------

# Läuft als „ros2“ mit den Argumenten „launch …/raumfahrt.launch.py daten:=DATEI“,
# also für /proc wie der Start aus start_raumfahrt.sh; seine Ausgabe (Kanal 1) geht
# in eine Datei, wie mit --log.
GESPIELTER_START = r"""
import json, math, sys, time
import rclpy
from rclpy.action import ActionClient, ActionServer
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, TransformStamped, Twist
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import ComputePathToPose, NavigateToPose
from nav2_msgs.srv import IsPathValid
from nav_msgs.msg import OccupancyGrid, Odometry
from rcl_interfaces.msg import SetParametersResult
from rclpy.parameter import Parameter
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String
from tf2_ros import StaticTransformBroadcaster

daten = next(a.split(':=', 1)[1] for a in sys.argv[1:] if a.startswith('daten:='))
with open(daten, encoding='utf-8') as f:
    d = json.load(f)
antrieb = d['antrieb']
fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                  durability=DurabilityPolicy.TRANSIENT_LOCAL)
rclpy.init()
alle = []
def neu(name, **parameter):
    n = Node(name)
    # d['startschalter']: Schalter aus KONZEPT 10.42 je Knoten (ohne: nicht deklariert)
    for k, v in dict(parameter, **d['startschalter'].get(name, {})).items():
        n.declare_parameter(k, v)
    alle.append(n)
    return n
def lebenszyklus(n, warten=0.0):
    # d['nav2']: anderer Zustand je Knoten; None = keine Antwort (wie planner_server, der
    # beim Einschalten auf map -> base_link wartet)
    zustand = d['nav2'].get(n.get_name(), 'active')
    if zustand is None:
        return
    def antwort(_anfrage, r):
        time.sleep(warten)          # langsamer Dienst: die Raten zählen trotzdem nur im Fenster
        r.current_state.id = 3 if zustand == 'active' else 2
        r.current_state.label = zustand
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
    basis = neu('base_hardware')
    basis.create_subscription(Twist, '/cmd_vel', nichts, 10)
    # wie base_hardware (_write_ramps) nach dem Aufbau der RS485-Verbindung; die Anfahrzeit
    # aus d['anfahren_ms'] (start_raumfahrt.sh: 100, Vorgabe der Startdatei: 2000)
    basis.get_logger().info(f'Anfahrverhalten bestaetigt: Beschleunigen {d["anfahren_ms"]} ms, '
                            f'Bremsen {d.get("bremsen_ms", 100)} ms, Startdrehzahl 5 rpm.')
else:
    neu('hwt601_encoder_shadow_reader')
periodisch(neu('hwt601_mapping_ekf'), Odometry, '/odom', Odometry, 30)
tor = neu('cmd_vel_mission_gate', require_localization=True, allow_localization_search=False,
          require_near_field=False, room_motion_without_near_field=True,
          require_hwt601_fusion=True, hwt_development_contract=False,
          allow_explore_mission=False, allow_stage3_motion_diagnostic=False,
          hwt_release_without_explorer=True, hwt601_active_drive=antrieb)
periodisch(tor, String, '/fusion/hwt601/status_json', lambda: String(data=d['hwt']), 5)
tor.create_publisher(Twist, '/cmd_vel_nav', 10)
tor.create_subscription(Twist, '/cmd_vel_nav_raw', nichts, 10)
tor.create_subscription(Bool, '/safety/estop', nichts, fest)
# Paket Wiederfinden, Stufe pruefen: mit d['pruefen'] wie localization_guard mit
# continuous_pose_check und unbidden_motion_watch (Schalter, Blöcke im Status, Kennung der
# Stetigkeit, liest /cmd_vel_nav mit); mit d['suchen'] dazu auto_relocalization (der Block
# relocalization steht dann in d['pruefen']); ohne wie vor dem Paket
waechter = neu('localization_guard', **(dict({'continuous_pose_check': True,
                                              'unbidden_motion_watch': True},
                                             **({'auto_relocalization': True}
                                                if d.get('suchen') else {}))
                                        if 'pruefen' in d else {}))
periodisch(waechter, Bool, '/localization/ready', lambda: Bool(data=d['wiederfinden']), 5)
def waechter_status():
    status = ({'state': 'localized', 'global_initialization': 'completed', 'reasons': []}
              if d['wiederfinden'] else
              {'state': 'converging', 'global_initialization': 'scan_matching',
               'reasons': ['Vollscan-Status bestaetigt den Zustand nicht mit ok=true']})
    status.update(d.get('pruefen') or {})
    return String(data=json.dumps(status))
periodisch(waechter, String, '/localization/status_json', waechter_status, 5, fest)
if 'pruefen' in d:
    periodisch(waechter, String, '/localization/continuity_epoch', lambda: String(data='e1'), 5)
    waechter.create_subscription(Twist, '/cmd_vel_nav', nichts, 10)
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
if d['wiederfinden']:              # ohne Wiederfinden kein map -> base_link, keine Position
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
# Umfahren Schritt a (KONZEPT 10.11): Baum der Raumfahrt und Laser im Planer
BAUM = '/x/share/mission_manager/behavior_trees/' + d.get(
    'baum', 'navigate_to_pose_raumfahrt.xml')
mission = neu('mission_manager', go_to_room_behavior_tree=BAUM,
              **({'report_localization_state': True} if 'pruefen' in d else {}))
if 'pruefen' in d:
    mission.create_subscription(String, '/localization/status_json', nichts, fest)
periodisch(mission, String, '/mission_manager/status_json', lambda: String(data=json.dumps(
    dict({'state': 'idle', 'phase': 'bereit', 'message': 'Bereit',
          'go_to_room_execution': 'nav2_explicit_opt_in',
          'semantic_map': {'available': True, 'map_fingerprint': d['fp']}},
         **d['mission_mehr']))), 5, fest)
if d['startschalter'].get('mission_manager', {}).get('weiterfahren'):
    mission.create_subscription(Twist, '/cmd_vel', nichts, 10)      # liest nur mit
mission.create_subscription(Bool, '/safety/estop', nichts, fest)
# Kunden der Aktion wie Nav2 Humble (bt_navigator: self_client_) und mission_manager;
# bt_navigator abonniert /goal_pose, AMCL /initialpose, global_scan_localizer sendet sie.
kunden = [ActionClient(mission, NavigateToPose, '/navigate_to_pose')]
# Paket Wiederfinden: mit d['lagepruefung'] wie global_scan_localizer mit
# continuous_pose_check true (Schalter deklariert, Probe auf /localization/pose_check_json);
# ohne wie ein Stand vor dem Paket (Schalter nicht deklariert, kein Thema)
lokalisierer = neu('global_scan_localizer',
                   **({'continuous_pose_check': True} if 'lagepruefung' in d else {}))
lokalisierer.create_publisher(PoseWithCovarianceStamped, '/initialpose', 10)
if 'lagepruefung' in d:
    periodisch(lokalisierer, String, '/localization/pose_check_json',
               lambda: String(data=json.dumps(d['lagepruefung'])), 2, fest)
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
amcl = neu('amcl')
lebenszyklus(amcl, warten=1.0)
amcl.create_subscription(PoseWithCovarianceStamped, '/initialpose', nichts, 10)
planer = neu('planner_server')
lebenszyklus(planer)
# ohne Einparken (KONZEPT 10.31) bietet der planner_server beides selbst an
bieten = [ActionServer(planer, ComputePathToPose, '/compute_path_to_pose', nichts),
          planer.create_service(IsPathValid, '/is_path_valid', lambda _a, r: r)]
navigator = neu('bt_navigator', default_nav_to_pose_bt_xml=BAUM)
lebenszyklus(navigator)
global_kosten = Node('global_costmap', namespace='global_costmap')
global_kosten.declare_parameter('plugins', d.get(
    'global_ebenen', ['static_layer', 'lidar_layer', 'inflation_layer']))
if 'lidar_layer' in d.get('global_ebenen', ['lidar_layer']):
    global_kosten.declare_parameter('lidar_layer.observation_sources', 'lidar')
    global_kosten.declare_parameter('lidar_layer.lidar.topic', '/scan_normiert')
alle.append(global_kosten)
navigator.create_subscription(PoseStamped, '/goal_pose', nichts, 10)
kunden.append(ActionClient(navigator, NavigateToPose, '/navigate_to_pose'))
regler = neu('controller_server', **{
    'FollowPath.max_angular_accel': d.get('regler_drehgrenze', 20.0)})
lebenszyklus(regler)
regler.create_publisher(Twist, '/cmd_vel_nav_raw', 10)
verhalten = neu('behavior_server')
lebenszyklus(verhalten)
verhalten.create_publisher(Twist, '/cmd_vel_recovery_blocked', 10)
glaetter = neu('velocity_smoother', **d['glaetter'])
lebenszyklus(glaetter)
glaetter.create_publisher(Twist, '/cmd_vel_smoothed', 10)
glaetter.create_subscription(Twist, '/cmd_vel_nav', nichts, 10)
def wie_humble(parameter):
    # Nav2 Humble 1.1.20 (dynamicParametersCallback): warnt und lehnt ab; get_parameters
    # behält den alten Wert (den abgelehnten übernähme Humble intern trotzdem)
    ok = True
    for p in parameter:
        if p.name == 'max_accel' and any(v < 0.0 for v in p.value):
            glaetter.get_logger().warning(
                'Negative values set of acceleration! These should be positive to speed up!')
            ok = False
        if p.name == 'max_decel' and any(v > 0.0 for v in p.value):
            glaetter.get_logger().warning(
                'Positive values set of deceleration! These should be negative to slow down!')
            ok = False
    return SetParametersResult(successful=ok)
glaetter.add_on_set_parameters_callback(wie_humble)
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
# Simulationszeit nur an Knoten ohne eigene Zeitgeber (sonst stünden sie ohne /clock)
for n in alle:
    if n.get_name() in d['simzeit']:
        n.set_parameters([Parameter('use_sim_time', Parameter.Type.BOOL, True)])
# Zeilen wie aus den Knoten des echten Starts (Ausgabe in derselben Datei)
for zeile in d['ausgabe']:
    print(zeile, flush=True)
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


# ros2-Kommandos gespielt (Knotennamen wie ros2cli): „lesen“ wie ros2 topic echo
# (nur ein Abonnement), „senden“ wie ros2 topic pub auf /goal_pose und
# /initialpose und ein wartendes ros2 action send_goal, „param_get“ wie ros2 param
# get (Kunde von …/get_parameters), „param_set“ wie ein wartendes ros2 param set
# (Kunde von …/set_parameters). Sie senden nie etwas: Sender und Kunde stehen nur
# im Graphen. Nur „param_set_falsch“ ruft einmal set_parameters am gespielten
# Glätter (max_decel mit falschem Vorzeichen), wie ein ros2 param set; die Antwort
# (successful) steht danach in der Datei ``bereit``.
ROS2CLI_GESPIELT = r"""
import os
import sys
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, Twist
from nav2_msgs.action import NavigateToPose
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import GetParameters, SetParameters

art, bereit = sys.argv[1], sys.argv[2]
rclpy.init()
knoten = []
antwort = ''
if art == 'lesen':
    n = rclpy.create_node('_ros2cli_4712')
    n.create_subscription(Twist, '/cmd_vel', lambda _m: None, 10)
    knoten.append(n)
elif art == 'param_get':
    n = rclpy.create_node('_ros2cli_4714')
    n.create_client(GetParameters, '/velocity_smoother/get_parameters')
    knoten.append(n)
elif art == 'param_set':
    n = rclpy.create_node('_ros2cli_4713')
    n.create_client(SetParameters, '/velocity_smoother/set_parameters')
    knoten.append(n)
elif art == 'param_set_falsch':
    n = rclpy.create_node('_ros2cli_4715')
    kunde = n.create_client(SetParameters, '/velocity_smoother/set_parameters')
    if not kunde.wait_for_service(timeout_sec=20.0):
        sys.exit(3)
    anfrage = SetParameters.Request()
    anfrage.parameters = [Parameter(name='max_decel', value=ParameterValue(
        type=ParameterType.PARAMETER_DOUBLE_ARRAY, double_array_value=[0.5, 0.0, -0.6]))]
    zukunft = kunde.call_async(anfrage)
    rclpy.spin_until_future_complete(n, zukunft, timeout_sec=20.0)
    if not zukunft.done():
        sys.exit(4)
    antwort = 'successful=' + str(zukunft.result().results[0].successful)
    knoten.append(n)
else:
    n = rclpy.create_node('_ros2cli_4711')
    n.create_publisher(PoseStamped, '/goal_pose', 10)
    n.create_publisher(PoseWithCovarianceStamped, '/initialpose', 10)
    z = rclpy.create_node('_ros2cli_send_goal_nav2_msgs_action_NavigateToPose')
    kunde = ActionClient(z, NavigateToPose, '/navigate_to_pose')
    knoten += [n, z]
ausfuehren = SingleThreadedExecutor()
for k in knoten:
    ausfuehren.add_node(k)
with open(bereit + '.neu', 'w') as f:
    f.write(antwort)
os.replace(bereit + '.neu', bereit)              # erst ganz geschrieben, dann sichtbar
try:
    ausfuehren.spin()
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    for k in knoten:
        k.destroy_node()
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
        self.kinder = []
        self.protokoll_datei = self.tmp / 'befehle.txt'

    def tearDown(self):
        for kind in [self.start] + self.kinder:
            if kind is not None and kind.poll() is None:
                kind.send_signal(signal.SIGINT)            # genau ein SIGINT an das eigene Kind
                try:
                    kind.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    pass                                   # kein zweites Signal; Test meldet es
        self._tmp.cleanup()

    def starte_kind(self, art):
        """Gespieltes ros2-Kommando (ROS2CLI_GESPIELT) als eigenes Kind; wartet, bis es läuft."""
        bereit = self.tmp / f'kind_{art}_{time.monotonic_ns()}'
        kind = subprocess.Popen([sys.executable, '-c', ROS2CLI_GESPIELT, art, str(bereit)],
                                env=self.umgebung, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.kinder.append(kind)
        ende = time.monotonic() + 30
        while not bereit.exists() and time.monotonic() < ende and kind.poll() is None:
            time.sleep(0.05)
        self.assertTrue(bereit.exists(), f'gespieltes ros2-Kommando {art} startete nicht')
        time.sleep(1.0)                                    # im Graphen sichtbar
        return kind

    def stoppe_kind(self, kind):
        kind.send_signal(signal.SIGINT)                    # genau ein SIGINT an das eigene Kind
        self.assertEqual(kind.wait(timeout=20), 0)
        self.kinder.remove(kind)
        time.sleep(1.0)                                    # aus dem Graphen verschwunden

    def befehle(self):
        if not self.protokoll_datei.exists():
            return []
        return [json.loads(z) for z in self.protokoll_datei.read_text().splitlines()]

    def starte_gespielt(self, antrieb=False, notaus=False, hindernis=0, unbestaetigt=False,
                        schalter=None, glaetter=None, wiederfinden=True, nav2=None,
                        ausgabe=(), simzeit=(), anfahren_ms=100, alter_stand=False,
                        bremsen_ms=100, lagepruefung=None, pruefen=None, suchen=False,
                        startschalter=None, hwt_mehr=None, mission_mehr=None):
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
                 'hwt': json.dumps(hwt_status(antrieb, **(hwt_mehr or {}))),
                 'startschalter': dict(startschalter or {}),
                 'mission_mehr': dict(mission_mehr or {}),
                 'protokoll': str(self.protokoll_datei),
                 'scan': s, 'laser_tf': LASER_TF,
                 'app_parameter': gute_beobachtung()['app_parameter'],
                 'monitor_schalter': (dict(rp.MONITOR_SCHALTER) if schalter is None
                                      else schalter),
                 # alle zur Laufzeit änderbaren Werte des Glätters, Vorgabe wie im Produkt
                 'glaetter': dict(GLAETTER_PRODUKT, **(glaetter or {})),
                 'wiederfinden': wiederfinden, 'nav2': dict(nav2 or {}),
                 'ausgabe': list(ausgabe), 'simzeit': list(simzeit),
                 # mit Antrieb meldet der gespielte base_hardware diese Anfahrzeit und
                 # diese Bremszeit (Raumfahrt seit K-6j: 100; Stand davor: 400)
                 'anfahren_ms': anfahren_ms, 'bremsen_ms': bremsen_ms}
        if alter_stand:
            # Release vor Umfahren Schritt a: Baum ohne Recovery, Planer nur auf der Karte
            daten.update(baum='navigate_to_pose_no_recovery.xml',
                         global_ebenen=['static_layer', 'inflation_layer'],
                         regler_drehgrenze=2.0)
        if lagepruefung is not None:
            # Paket Wiederfinden, Stufe beobachten: Lokalisierer mit Schalter und Probe
            daten['lagepruefung'] = lagepruefung
        if pruefen is not None:
            # Stufe pruefen: Wächter und mission_manager mit Schaltern; ``pruefen`` sind die
            # Blöcke der Stufe im Status des Wächters (waechter_status); mit ``suchen`` dazu
            # der Schalter der neuen Suche (Block: waechter_status_suchen)
            daten['pruefen'] = pruefen
            daten['suchen'] = suchen
        datei = self.tmp / f'daten_{time.monotonic_ns()}.json'
        datei.write_text(json.dumps(daten), encoding='utf-8')
        # Für /proc wie der echte Start: „…/ros2 launch …/raumfahrt.launch.py“, die
        # Ausgabe in einer Datei (--zustand liest sie über /proc/<pid>/fd/1)
        ros2 = self.tmp / 'bin' / 'ros2'
        ros2.parent.mkdir(exist_ok=True)
        ros2.write_text(GESPIELTER_START, encoding='utf-8')
        self.protokoll = protokoll = self.tmp / 'gespielt.log'
        with protokoll.open('w') as ausgabe:
            self.start = subprocess.Popen(
                [sys.executable, str(ros2), 'launch',
                 str(REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt.launch.py'),
                 f'antrieb:={"true" if antrieb else "false"}', f'daten:={datei}'],
                env=self.umgebung, stdin=subprocess.DEVNULL, stdout=ausgabe,
                stderr=subprocess.STDOUT)
        ende = time.monotonic() + 30
        while not bereit.exists() and time.monotonic() < ende:
            if self.start.poll() is not None:
                self.fail('gespielter Start endete: ' + protokoll.read_text()[-2000:])
            time.sleep(0.05)
        self.assertTrue(bereit.exists(), protokoll.read_text()[-2000:])
        if antrieb:            # die Meldung des Antriebs steht in der Ausgabe des Starts
            ende = time.monotonic() + 10
            while (rp.ANFAHREN_MARKE not in protokoll.read_text(errors='replace')
                   and time.monotonic() < ende):
                time.sleep(0.05)
            self.assertIn(f'{rp.ANFAHREN_MARKE}: Beschleunigen {anfahren_ms} ms',
                          protokoll.read_text(errors='replace'))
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
        self.assertIn('Anfahrverhalten des Antriebs: ohne Antrieb nicht geprüft (base_hardware '
                      'läuft nicht)', zeilen)
        self.assertIn('Umfahren: Planer sieht den Laser, Baum mit Neuplanen und Warten '
                      '(navigate_to_pose_raumfahrt.xml) – wie vorgesehen', zeilen)
        self.assertIn('Drehgrenze des Reglers: 20,0 rad/s² (bremst sich nicht an der '
                      'gemessenen Drehrate aus, K-6i) – wie vorgesehen', zeilen)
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
        self.assertIn('Tempo (velocity_smoother): vorwärts höchstens 0,12 m/s, rückwärts nie, '
                      'drehen höchstens 0,25 rad/s, bremst mit 0,30 m/s², 20 Hz, OPEN_LOOP, ohne '
                      'Befehl Halt nach 0,50 s – alle 14 Werte und feedback wie im Produkt oder '
                      'vorsichtiger (StopVorne ist für höchstens 0,12 m/s bemessen)', zeilen)
        self.assertIn('Montagepose des Lasers (base_link -> laser_frame): wie gemessen '
                      '(Abweichung 0,0 cm, 0,0 Grad; erlaubt 1 cm, 1 Grad)', zeilen)
        self.stoppe_gespielt()
        # Dritte Gegenprüfung: Bremsen, Takt und Drehen live wie im Produkt oder vorsichtiger
        self.starte_gespielt(schalter={'StopVorne.enabled': False, 'laser.enabled': True},
                             glaetter={'max_velocity': [0.2, 0.0, 2.5],
                                       'min_velocity': [-0.1, 0.0, -0.25],
                                       'max_decel': [-0.02, 0.0, -0.6],
                                       'smoothing_frequency': 1.0})
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        for teil in ('Kollisionsmonitor: StopVorne.enabled false statt true',
                     'velocity_smoother fährt bis 0,20 m/s vorwärts',
                     'velocity_smoother erlaubt rückwärts bis 0,10 m/s',
                     'velocity_smoother: max_velocity (Drehung) 2,50 statt höchstens 0,25',
                     'velocity_smoother: max_decel (x) -0,02 statt höchstens -0,30',
                     'velocity_smoother: smoothing_frequency nicht genau wie im Produkt '
                     '(1,0 Hz statt 20,0 Hz)'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()

    def test_ros2_param_set_und_abgelehnter_grenzwert_live(self):
        """Runde 3 live: ros2 param set am Glätter und was get_parameters nicht zeigt.

        (F3) Ein ros2-Kommando, das Kunde von /velocity_smoother/set_parameters
        ist, sperrt mit Antrieb; eines, das nur get_parameters ruft, nicht.
        (F0) Nach einem abgelehnten max_decel mit falschem Vorzeichen (der
        gespielte Glätter warnt und lehnt ab wie Nav2 Humble 1.1.20) zeigt
        get_parameters weiter den Wert des Produkts; NICHT BEREIT kommt nur aus
        der Ausgabe des Starts, auch nachdem das Kommando beendet ist.
        """
        self.starte_gespielt(antrieb=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.assertIn(f'Ausgabe des Starts ({self.protokoll}): seit dem Start keine abgelehnte '
                      'Änderung am Glätter', lauf.stdout)
        self.assertIn('Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen 100 ms – wie '
                      'für Raumfahrten vorgesehen', lauf.stdout.splitlines())
        lesen = self.starte_kind('param_get')
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        setzen = self.starte_kind('param_set')
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        self.assertIn('unbekannte Knoten im Netz: _ros2cli_4713 (ros2-Kommando: ruft '
                      '/velocity_smoother/set_parameters)', letzte)
        self.assertNotIn('_ros2cli_4714', letzte)
        self.stoppe_kind(setzen)
        self.stoppe_kind(lesen)
        # einmal set_parameters mit falschem Vorzeichen, abgelehnt
        bereit_datei = self.tmp / 'gesetzt'
        kind = subprocess.Popen([sys.executable, '-c', ROS2CLI_GESPIELT, 'param_set_falsch',
                                 str(bereit_datei)], env=self.umgebung,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        self.kinder.append(kind)
        ende = time.monotonic() + 40
        while not bereit_datei.exists() and time.monotonic() < ende and kind.poll() is None:
            time.sleep(0.05)
        self.assertEqual(bereit_datei.read_text(), 'successful=False')
        self.stoppe_kind(kind)
        ende = time.monotonic() + 10
        while (rp.GLAETTER_UEBERNOMMEN[1] not in self.protokoll.read_text(errors='replace')
               and time.monotonic() < ende):
            time.sleep(0.1)
        self.assertIn(rp.GLAETTER_UEBERNOMMEN[1], self.protokoll.read_text(errors='replace'))
        for argumente in (('--antrieb',), ()):
            with self.subTest(argumente=argumente):
                lauf = self.werkzeug('--zustand', '--timeout', '1.5', *argumente)
                zeilen = lauf.stdout.splitlines()
                self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
                self.assertIn('Nav2 hat einen abgelehnten Grenzwert des Glätters intern übernommen '
                              '(„Positive values set of deceleration!“ in der Ausgabe des Starts '
                              f'{self.protokoll}: get_parameters zeigt weiter den alten Wert',
                              zeilen[-1])
                self.assertTrue(zeilen[-1].endswith('Start mit einem SIGINT beenden und neu '
                                                    'starten'), zeilen[-1])
                # get_parameters zeigt den Wert des Produkts: die Werteprüfung ist zufrieden
                tempo = next(z for z in zeilen if z.startswith('Tempo (velocity_smoother)'))
                self.assertIn('bremst mit 0,30 m/s²', tempo)
                self.assertIn('wie im Produkt oder vorsichtiger', tempo)
                self.assertNotIn('ros2-Kommando', zeilen[-1])     # das Kommando ist beendet
        self.stoppe_gespielt()

    def test_ros2cli_sender_und_ziele_live(self):
        """Dritte Gegenprüfung live: ros2-Kommandos, die senden, Ziele und Kunden.

        Ein lesendes Kommando (nur ein Abonnement) stört auch mit Antrieb
        nicht. Ein sendendes (topic pub auf /goal_pose und /initialpose) und
        ein wartendes send_goal sperren; sind sie beendet (wie nach K-6b
        Schritt 8), ist wieder alles bereit.
        """
        self.starte_gespielt(antrieb=True)
        lesen = self.starte_kind('lesen')
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.assertIn('Ziele an Nav2: /goal_pose Sender keiner; /initialpose Sender '
                      'global_scan_localizer; Kunden von /navigate_to_pose bt_navigator, '
                      'mission_manager; Kunden von /navigate_through_poses keiner', lauf.stdout)
        senden = self.starte_kind('senden')
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        for teil in ('_ros2cli_4711 (ros2-Kommando: sendet /goal_pose, /initialpose)',
                     '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose (ros2-Kommando: Kunde '
                     'der Aktion /navigate_to_pose)',
                     '/goal_pose sendet: _ros2cli_4711',
                     '/initialpose sollte nur global_scan_localizer senden, senden: '
                     '_ros2cli_4711, global_scan_localizer',
                     'Kunden der Aktion /navigate_to_pose sollten genau bt_navigator, '
                     'mission_manager sein, da: '
                     '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose, '
                     'bt_navigator, mission_manager'):
            self.assertIn(teil, letzte)
        self.assertNotIn('_ros2cli_4712', letzte)               # das lesende stört nicht
        lauf = self.werkzeug('--vor-start', '--sekunden', '2')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_FREI)
        for teil in ('/goal_pose sendet schon: _ros2cli_4711',
                     '/initialpose sendet schon: _ros2cli_4711, global_scan_localizer',
                     'die Aktion /navigate_to_pose hat schon Kunden: '
                     '_ros2cli_send_goal_nav2_msgs_action_NavigateToPose, bt_navigator, '
                     'mission_manager'):
            self.assertIn(teil, letzte)
        self.stoppe_kind(senden)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.stoppe_kind(lesen)
        self.stoppe_gespielt()

    def test_notaus_und_hindernis_und_antrieb(self):
        self.starte_gespielt(notaus=True, hindernis=6)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT)
        self.assertIn('NOT-AUS aktiv', letzte)
        self.assertIn('6 Laserpunkte im Haltebereich', letzte)
        self.assertNotIn('Drehbereich', letzte)               # KONZEPT 10.21: nur Hinweis
        self.stoppe_gespielt()
        self.starte_gespielt(antrieb=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.stoppe_gespielt()

    def test_anfahrzeit_des_antriebs_live(self):
        """K-6c live: Der gespielte base_hardware meldet in der Ausgabe des Starts
        „Beschleunigen 2000 ms“ (ein Start ohne hwt601_accel_ms:=100, wie am 10.12.2026):
        NICHT BEREIT mit Antrieb, auch ohne verlangten Modus; alles andere ist bereit."""
        self.starte_gespielt(antrieb=True, anfahren_ms=2000)
        for argumente in (('--antrieb',), ()):
            with self.subTest(argumente=argumente):
                lauf = self.werkzeug('--zustand', '--timeout', '1.5', *argumente)
                zeilen = lauf.stdout.splitlines()
                self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
                self.assertEqual(zeilen[-1], 'NICHT BEREIT: ' + AnfahrverhaltenTest.GRUND_2000,
                                 lauf.stdout + lauf.stderr)
                self.assertIn(AnfahrverhaltenTest.ZEILE_2000, zeilen)
        self.stoppe_gespielt()

    def test_bremszeit_des_antriebs_live(self):
        """K-6j live: Der gespielte base_hardware meldet „Bremsen 400 ms“ (Arbeitskopie vor
        K-6j, raumfahrt_basis.launch.py ohne BREMSEN_MS): NICHT BEREIT mit Antrieb, auch
        ohne verlangten Modus, und der einzige Grund ist die Bremszeit."""
        self.starte_gespielt(antrieb=True, bremsen_ms=400)
        for argumente in (('--antrieb',), ()):
            with self.subTest(argumente=argumente):
                lauf = self.werkzeug('--zustand', '--timeout', '1.5', *argumente)
                zeilen = lauf.stdout.splitlines()
                self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
                self.assertTrue(zeilen[-1].startswith(
                    'NICHT BEREIT: Bremszeit des Antriebs 400 ms statt höchstens 100 ms'),
                    lauf.stdout + lauf.stderr)
                self.assertNotIn(';', zeilen[-1].split('dann ', 1)[0].replace('(K-6i);', ''),
                                 zeilen[-1])
                self.assertTrue(any(
                    z.startswith('Anfahrverhalten des Antriebs: Beschleunigen 100 ms, '
                                 'Bremsen 400 ms – NICHT wie für Raumfahrten vorgesehen')
                    for z in zeilen), lauf.stdout)
        self.stoppe_gespielt()

    def test_alter_stand_ohne_umfahren_live(self):
        """Umfahren Schritt a live: Ein Release davor (Baum ohne Recovery, globale
        Kostenkarte ohne Laser) ist NICHT BEREIT; get_parameters an bt_navigator,
        mission_manager und /global_costmap/global_costmap, die Laserwerte dort nicht
        deklariert (wie auf altem Stand)."""
        self.starte_gespielt(alter_stand=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        abweichend = ('bt_navigator nutzt den Baum navigate_to_pose_no_recovery.xml statt '
                      'navigate_to_pose_raumfahrt.xml; mission_manager nutzt den Baum '
                      'navigate_to_pose_no_recovery.xml statt navigate_to_pose_raumfahrt.xml; '
                      'globale Kostenkarte ohne Laser (Ebenen: static_layer, inflation_layer)')
        self.assertIn('Umfahren: NICHT wie vorgesehen – ' + abweichend, zeilen)
        # K-6i: auch die Drehgrenze des Reglers ist auf altem Stand 2,0
        self.assertIn('Drehgrenze des Reglers: NICHT wie vorgesehen – '
                      'FollowPath.max_angular_accel 2,0 statt 20,0', zeilen)
        self.assertTrue(zeilen[-1].startswith(
            'NICHT BEREIT: Umfahren nicht wie vorgesehen (Stand vor Umfahren Schritt a? neu '
            'bauen): ' + abweichend + '; Drehgrenze des Reglers 2,0 statt 20,0 (Stand vor '
            'K-6j? neu bauen)'), lauf.stdout + lauf.stderr)
        self.stoppe_gespielt()

    def test_wiederfinden_abgelehnt_und_simulationszeit_live(self):
        """K-6b2 live: Der Vollscan-Abgleich lehnt ab (Ausgabe des Starts), Nav2 hängt ab
        planner_server; dazu controller_server mit use_sim_time true (get_parameters)."""
        self.starte_gespielt(
            wiederfinden=False,
            nav2={'planner_server': None, 'behavior_server': 'inactive',
                  'bt_navigator': 'inactive', 'velocity_smoother': 'inactive'},
            ausgabe=K6B2_ABLEHNUNGEN + (COSTMAP_ZEILE, COSTMAP_ZEILE),
            simzeit=('controller_server',))
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        self.assertTrue(zeilen[-1].startswith('NICHT BEREIT: ' + K6B2_GRUND + '; '), zeilen[-1])
        self.assertIn(K6B2_NAV2 + K6B2_BELEG, zeilen[-1])
        self.assertNotIn('Nav2 nicht vollständig aktiv', zeilen[-1])
        self.assertIn('controller_server mit Simulationszeit (use_sim_time true)', zeilen[-1])
        self.assertIn('Simulationszeit (use_sim_time): aus bei velocity_smoother, '
                      'collision_monitor, cmd_vel_mission_gate; AN bei controller_server', zeilen)
        self.assertIn(K6B2_ZEILE, zeilen)
        self.stoppe_gespielt()

    def test_wiederfinden_stufe_live(self):
        """Paket Wiederfinden live: Schalter des Lokalisierers (get_parameters, gegengeprüft mit
        list_parameters) und Sender der Lageprüfung gegen die verlangte Stufe; die Probe steht
        ohne Lage in der Ausgabe (werkzeug prüft: keine Koordinaten)."""
        self.starte_gespielt(lagepruefung=probe())
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'beobachten')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        self.assertIn(WiederfindenStufeTest.ZEILE_BEOBACHTEN, zeilen)
        self.assertTrue(any(z.startswith(WiederfindenStufeTest.LAGEPRUEFUNG + 'zuletzt confirmed '
                                         '(direct), Rechenzeit 42 ms, vor ') for z in zeilen),
                        lauf.stdout)
        # dieselbe Einstellung, aber aus verlangt (Vorgabe): eine höhere Stufe läuft
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('verlangt Wiederfinden-Stufe aus, es läuft Stufe beobachten: '
                     'global_scan_localizer continuous_pose_check true statt nicht deklariert '
                     'oder false',
                     '/localization/pose_check_json sollte niemand (Stufe aus) senden, senden: '
                     'global_scan_localizer'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()
        # Stand vor dem Paket (Schalter nicht deklariert, keine Lageprüfung): mit aus bereit
        # (die übrigen Tests), mit beobachten nicht
        self.starte_gespielt()
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'beobachten')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('verlangt Wiederfinden-Stufe beobachten, es läuft Stufe aus: '
                     'global_scan_localizer continuous_pose_check nicht deklariert statt true '
                     '(Stand vor dem Paket? neu bauen)',
                     '/localization/pose_check_json sollte genau global_scan_localizer senden, '
                     'senden: keiner'):
            self.assertIn(teil, letzte)
        # umsehen ist prüfbar (seit Wiederfinden Commit 30): auf einem Stand vor dem Paket
        # fehlen Schalter und Umsehen-Knoten
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'umsehen')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('localization_look_around läuft nicht, verlangt ist Stufe umsehen',
                     'localization_guard allow_look_around nicht deklariert statt true'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()

    def test_wiederfinden_stufe_pruefen_live(self):
        """Stufe pruefen live: Schalter an Lokalisierer, Wächter und mission_manager
        (get_parameters, gegengeprüft mit list_parameters), Sender der Kennung, der Wächter
        liest /cmd_vel_nav mit, der mission_manager den Status des Wächters."""
        bloecke = {k: v for k, v in waechter_status().items()
                   if k in ('phase', 'loss', 'pose_check', 'continuity', 'unbidden_motion')}
        self.starte_gespielt(lagepruefung=probe(), pruefen=bloecke)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'pruefen')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        for zeile in (WiederfindenStufeTest.ZEILE_PRUEFEN, WiederfindenStufeTest.KETTE_PRUEFEN,
                      WiederfindenStufeTest.WAECHTER + 'Phase localized, Art der Freigabe '
                      'confirmed, Bewegung ohne Befehl (nur Schatten): 0 erkannt'):
            self.assertIn(zeile, zeilen)
        # dieselbe Einstellung, aber beobachten verlangt: eine höhere Stufe läuft
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'beobachten')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('verlangt Wiederfinden-Stufe beobachten, es läuft Stufe pruefen',
                     '/localization/continuity_epoch sollte niemand (Stufe beobachten) senden, '
                     'senden: localization_guard',
                     'mission_manager sollte /localization/status_json nicht empfangen',
                     '/cmd_vel_nav sollte genau velocity_smoother empfangen'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()
        # Stand nur mit beobachten (Wächter und mission_manager ohne Schalter): pruefen fehlt
        self.starte_gespielt(lagepruefung=probe())
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'pruefen')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('verlangt Wiederfinden-Stufe pruefen, es läuft Stufe beobachten: '
                     'localization_guard continuous_pose_check nicht deklariert statt true '
                     '(Stand vor dem Paket? neu bauen)',
                     '/localization/continuity_epoch sollte genau localization_guard senden, '
                     'senden: keiner',
                     'der Wächter meldet keinen Standortzustand der Stufe pruefen'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()

    def test_wiederfinden_stufe_suchen_live(self):
        """Stufe suchen live: dazu auto_relocalization am Wächter (get_parameters,
        gegengeprüft mit list_parameters), der Block des Ablaufs im Status und die Zeilen des
        Wächters in der Ausgabe des Starts (gezählt, nie ein Grund)."""
        bloecke = {k: v for k, v in waechter_status_suchen().items()
                   if k in ('phase', 'loss', 'pose_check', 'continuity', 'unbidden_motion',
                            'relocalization')}
        zeilen_des_waechters = AusgabeDesStartsTest.WAECHTER_ZEILEN
        self.starte_gespielt(lagepruefung=probe(), pruefen=bloecke, suchen=True,
                             ausgabe=zeilen_des_waechters)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'suchen')
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (ohne Antrieb)', lauf.stdout + lauf.stderr)
        for zeile in (WiederfindenStufeTest.ZEILE_SUCHEN,
                      WiederfindenStufeTest.WAECHTER_SUCHEN + 'Phase localized, Art der Freigabe '
                      'confirmed, Fall 1, gescheiterte Suchaufträge 0 von 2, '
                      + WiederfindenStufeTest.SCHATTEN_SUCHEN,
                      'Wiederfinden laut Ausgabe des Starts (Zeilen des Wächters, Stufe suchen): '
                      'Freigabe entzogen 1, Suchaufträge 2, wiedergefunden 1, braucht Hilfe 1; '
                      'lokale Kostenkarte geleert 1, nicht geleert 1'):
            self.assertIn(zeile, zeilen)
        self.assertTrue(zeilen[-2].startswith('HINWEIS: lokale Kostenkarte 1-mal nicht geleert'),
                        lauf.stdout)
        # dieselbe Einstellung, aber pruefen verlangt: eine höhere Stufe läuft
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'pruefen')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        self.assertIn('verlangt Wiederfinden-Stufe pruefen, es läuft Stufe suchen: '
                      'localization_guard auto_relocalization true statt nicht deklariert oder '
                      'false', lauf.stdout.splitlines()[-1])
        self.stoppe_gespielt()
        # Stand der Stufe pruefen (Wächter ohne auto_relocalization): suchen fehlt
        bloecke = {k: v for k, v in waechter_status().items()
                   if k in ('phase', 'loss', 'pose_check', 'continuity', 'unbidden_motion')}
        self.starte_gespielt(lagepruefung=probe(), pruefen=bloecke)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--ohne-antrieb', '--wiederfinden',
                             'suchen')
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        letzte = lauf.stdout.splitlines()[-1]
        for teil in ('verlangt Wiederfinden-Stufe suchen, es läuft Stufe pruefen: '
                     'localization_guard auto_relocalization nicht deklariert statt true',
                     'der Wächter meldet keinen Wiederfinden-Ablauf der Stufe suchen'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()

    def test_startschalter_live(self):
        """KONZEPT 10.42 live, mit Antrieb: --sensorheilung und --weiterfahren gegen die
        Knoten (get_parameters, gegengeprüft mit list_parameters), die Meldungen des Fahrtors
        und des Missionsdiensts und dessen Mitlesen auf /cmd_vel; ohne die Optionen je ein
        Grund."""
        bloecke = {k: v for k, v in waechter_status_suchen().items()
                   if k in ('phase', 'loss', 'pose_check', 'continuity', 'unbidden_motion',
                            'relocalization')}
        scharf = dict(bloecke, unbidden_motion=dict(bloecke['unbidden_motion'],
                                                    affects_release=True))
        thema = '/fusion/hwt601/stillstand'
        an = {'cmd_vel_mission_gate': {'hwt_selbstheilung': True},
              'mission_manager': {'status_sparsam': True, 'weiterfahren': True,
                                  'antriebsbefehl_topic': '/cmd_vel',
                                  'weiterfahren_sensorpruefung': True},
              'base_hardware': {'encoder_selbstheilung': True, 'stillstand_topic': thema},
              'hwt601_mapping_ekf': {'odom1': thema}}
        zusatz = {'localization_guard': {'unbidden_motion_loss': True}}
        alle = ('suchen', '--bewegung-scharf', '--sensorheilung', '--weiterfahren')
        self.starte_gespielt(
            antrieb=True, lagepruefung=probe(), pruefen=scharf, suchen=True,
            startschalter=dict(an, **zusatz),
            hwt_mehr={'selbstheilung': {'aktiv': True, 'halte_im_fenster': 0, 'fenster_s': 60.0,
                                        'pruefzeit_s': 0.5, 'heilungen': 3,
                                        'letzter_halt_s': 0.4, 'laengster_halt_s': 0.9,
                                        'neuer_auftrag_noetig': False}},
            mission_mehr={'weiterfahrt': None})
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb', '--wiederfinden',
                             *alle)
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(zeilen[-1], 'BEREIT (mit Antrieb)', lauf.stdout + lauf.stderr)
        for anfang in ('Selbstheilung der Sensoren: an wie verlangt (cmd_vel_mission_gate '
                       'hwt_selbstheilung true, mission_manager status_sparsam true, '
                       'base_hardware encoder_selbstheilung true, base_hardware '
                       f'stillstand_topic {thema}, hwt601_mapping_ekf odom1 {thema}; ',
                       'Von selbst weiterfahren: an wie verlangt (mission_manager weiterfahren '
                       'true, mission_manager antriebsbefehl_topic /cmd_vel, mission_manager '
                       'weiterfahren_sensorpruefung true',
                       'Selbstheilung der Sensoren: seit dem Start 3-mal von selbst erholt',
                       'Weiterfahren: keine Raumfahrt läuft'):
            self.assertTrue(any(z.startswith(anfang) for z in zeilen), (anfang, lauf.stdout))
        self.assertIn('Fahrbefehle /cmd_vel: Sender collision_monitor; Empfänger base_hardware, '
                      'mission_manager', zeilen)
        # dieselbe Einstellung, aber nicht verlangt: je ein Grund
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb', '--wiederfinden',
                             'suchen')
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        for teil in ('Selbstheilung der Sensoren läuft, verlangt ist --sensorheilung nicht: '
                     'cmd_vel_mission_gate hwt_selbstheilung true',
                     'Von selbst weiterfahren läuft, verlangt ist --weiterfahren nicht: '
                     'mission_manager weiterfahren true',
                     '/cmd_vel sollte genau base_hardware empfangen'):
            self.assertIn(teil, letzte)
        self.stoppe_gespielt()
        # ein Stand davor (nichts deklariert): verlangt ist es je ein Grund, sonst wie vorher
        self.starte_gespielt(antrieb=True, lagepruefung=probe(), pruefen=bloecke, suchen=True)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb', '--wiederfinden',
                             *alle)
        letzte = lauf.stdout.splitlines()[-1]
        self.assertEqual(lauf.returncode, rp.NICHT_BEREIT, lauf.stdout + lauf.stderr)
        for knoten, parameter in an.items():
            for name in parameter:
                self.assertIn(f'{knoten} {name} nicht deklariert', letzte)
        for teil in ('die HWT-Prüfung des Fahrtors meldet keine Selbstheilung',
                     'der Missionsstatus kennt keine weiterfahrt'):
            self.assertIn(teil, letzte)
        lauf = self.werkzeug('--zustand', '--timeout', '1.5', '--antrieb', '--wiederfinden',
                             'suchen')
        self.assertEqual(lauf.stdout.splitlines()[-1], 'BEREIT (mit Antrieb)',
                         lauf.stdout + lauf.stderr)
        self.assertNotIn('Selbstheilung', lauf.stdout)
        self.assertNotIn('eiterfahren', lauf.stdout)
        self.stoppe_gespielt()


if __name__ == '__main__':
    unittest.main()

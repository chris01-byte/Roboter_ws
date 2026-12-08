#!/usr/bin/env python3
"""Vorprüfung und Zustand der Raumfahrt auf der Handkarte (Stufe K-6b).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Abschnitte 9 und 10.6; MASTERPLAN §11, Nachtrag 07.12.2026). Das Werkzeug
sendet keine Fahrbefehle, keinen NOT-AUS und keinen Raumauftrag und startet
oder beendet nichts. Es liest nur – mit genau einer Ausnahme in ``--zustand``
(siehe dort: höchstens eine Anfrage „list“ an den Kartenspeicher). Es gibt
**keine Koordinaten** aus (keine Wohnungsdaten in Berichte), nur Namen,
Zustände, Anzahlen und Abstände; die Lage von Amadeus und die Fahrziele
werden nur im Speicher gerechnet.

Betriebsarten:

``--vor-start [--antrieb] [--sekunden S] [--start-pid PID]``
    Unmittelbar vor dem Start (start_raumfahrt.sh ruft es auf). NICHT FREI,
    wenn ein anderer Start von Amadeus läuft (auch App-Betrieb, Kartierdienst,
    „Karte ansehen“, Kartiersitzung, nav_*, SLAM, Erkunder, ein wartender
    Raumauftrag), wenn im ganzen Netz (Domäne) jemand /map, ein /cmd_vel*-
    Thema, Raumaufträge, den NOT-AUS oder die Wiederfinden-Freigabe sendet
    oder /cmd_vel* empfängt, wenn ein Knoten der Raumfahrt oder rosapi schon
    läuft, ein Gerät fehlt oder von einem eigenen Prozess geöffnet ist (Laser,
    Kreisel, RS485 – auch ohne Antrieb, dort liest der Leser der Radsensoren)
    oder ein Paket fehlt, oder wenn Fahrtor oder Missionsdienst in der
    geladenen Umgebung anders gebaut sind als in dem Stand, aus dem dieses
    Werkzeug läuft. Mit ``--start-pid`` (start_raumfahrt.sh gibt sie immer)
    auch ohne Antrieb: NICHT FREI, wenn der Start SIGINT ignoriert (geerbt,
    etwa von „nohup … &“ aus einem Skript): Dann wirkte das eine SIGINT zum
    Beenden nicht. Mit ``--antrieb`` zusätzlich (Erlaubnisliste): Die erste
    Überschrift von docs/handkartierung/AUFTRAG.md heißt genau „# Aktueller
    Auftrag der Handkartierung: TITEL“ (nach NFKC, Leerraum zusammengefasst),
    der TITEL beginnt mit einer Stufe K-6 (K-6, K-6a …) und sagt ausdrücklich
    „(mit Antrieb)“; nirgends „ohne Antrieb“, „motorlos“, „nur lesen“ und
    keines der Wörter kein, keiner, abgeschlossen, nicht freigegeben,
    ausgesetzt, beendet, zurückgezogen (ganze Wörter, ohne Groß/klein); der
    Start (``--start-pid``, Pflicht) läuft nicht im Vordergrund eines
    Terminals (Strg+C träfe ros2 launch und alle Knoten zugleich) und hängt
    nicht ungeschützt an einem Terminal (ein SIGHUP beendete den Antrieb ohne
    Stoppbefehl). Rückgabe 0 frei, 2 nicht frei.

``--zustand [--antrieb | --ohne-antrieb] [--timeout S]``
    Während der Start läuft, vor jedem Raumauftrag (erst Stillstand, dann
    Bewegung, AGENTS.md §2.2). Ein ROS-Knoten sammelt S Sekunden (Vorgabe 4)
    und meldet Odometrie, HWT-Prüfung des Fahrtors (ohne Antrieb: Quellen
    gesund, Grund readonly_preflight_no_motion, kein HOLD seit dem Start),
    Wiederfinden, Position für die App, Bindung von Karte und Räumen (auch:
    die empfangene /map ist die gebundene Karte), je Raum Fahrziel und
    Freiraum, den Startplatz (Freiraum auf der Karte; Laserpunkte im
    Drehbereich), NOT-AUS, genau einen Absender je Status- und Sensorthema
    (/map, /scan_normiert, /odom, Wiederfinden mit Status, Position und
    Status des Kartenspeichers, Raumspeicher, HWT-Prüfung, Missionsstatus),
    fremde Starts im Netz und jeden Knoten außerhalb der Erlaubnisliste (mit
    Antrieb ein Grund, ohne Antrieb ein deutlicher Hinweis), die Verbindung
    zur App (genau die vorgesehene Sende- und Leseliste aus
    app_dienste.launch.py, gelesen wie rosbridge, keine Platzhalter; ohne
    /safety/estop in der Leseliste wäre der NOT-AUS der App nicht
    bedienbar), den Kollisionsmonitor (aktiv, nur der Laser vom Typ scan,
    base_link, StopVorne und Laser eingeschaltet, StopVorne hält an, Kette
    cmd_vel_smoothed -> cmd_vel), das Tempo des velocity_smoother (vorwärts
    höchstens 0,12 m/s, dafür ist StopVorne bemessen; rückwärts nicht mehr
    als das Produkt), die Montagepose des Lasers (live gegen die gemessene
    aus stl27l.launch.py, 1 cm und 1 Grad), Laserpunkte im Haltebereich
    und in der eigenen Kontur, die Fahrbefehlskette (Sender und Empfänger),
    Fahrtor, Nav2 und Mission (Raumkarte wie die gebundene). Fahrziel und Startplatz
    brauchen auf der Karte rundum mindestens 0,60 m Freiraum (wie die App;
    kollisionsmonitor_raumfahrt.yaml: Drehen auf der Stelle überstreicht
    StopVorne bis 0,50 m um base_link). Ob mit Antrieb, liest es aus dem Netz
    (base_hardware oder Leser der Radsensoren); ``--antrieb`` oder
    ``--ohne-antrieb`` verlangen den Modus zusätzlich. Letzte Zeile:
    ``BEREIT (ohne Antrieb)``, ``BEREIT (mit Antrieb)`` oder
    ``NICHT BEREIT: <Gründe>``. Rückgabe 0 BEREIT, 2 sonst.

    Einzige schreibende Handlung des Werkzeugs: Fehlt die Bindung von
    Kartenspeicher und Raumspeicher an die gezeigte Karte (der Raumspeicher
    meldet etwa map_unconfirmed), schickt es GENAU EINMAL
    ``{"command":"list","request_id":…}`` an den Kartenspeicher
    (/robot_map_manager/command_json, wie die App beim Öffnen), meldet
    „Bindung angestoßen (list an den Kartenspeicher)“, wartet kurz und prüft
    noch einmal. „list“ zählt nur gespeicherte Fassungen auf; der Raumspeicher
    bindet daraufhin die bestätigte Fassung. Kein Fahrbefehl, kein NOT-AUS,
    kein Raumauftrag.

``--neueste-fassung``
    NAME/VERSION der neuesten Fassung im Kartenspeicher, nur zur Anzeige
    (start_raumfahrt.sh verlangt --fassung; der Auftrag nennt die Fassung).
    Rückgabe 0, 3 ohne Fassung.
"""
from __future__ import annotations

import argparse
import ast
import filecmp
import glob
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from typing import Callable, Optional, Sequence
import unicodedata
import uuid

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
# Werkzeuge und reine Bausteine aus diesem Stand (wie wiederfinden_messen.py)
for _pfad in (REPO / 'src' / 'robot_navigation', REPO / 'src' / 'amadeus_map_identity', HIER):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402
import kartiersitzung as sitzung  # noqa: E402
from robot_navigation.localization_contract import (  # noqa: E402
    decode_map_manager_binding, decode_semantic_binding)

FREI = BEREIT = 0
NICHT_FREI = NICHT_BEREIT = 2
AUFRUF = 3

# ---------------------------------------------------------------------------
#  Vorgaben
# ---------------------------------------------------------------------------

# Pakete des Starts (raumfahrt.launch.py mit Basis und Kern); dazu der
# Lasertreiber aus stl27l.launch.py.
PAKETE = ('nav2_amcl', 'nav2_collision_monitor', 'nav2_bt_navigator', 'nav2_controller',
          'nav2_planner', 'nav2_behaviors', 'nav2_velocity_smoother', 'nav2_lifecycle_manager',
          'nav2_map_server', 'robot_localization', 'rosbridge_server', 'safety_monitor',
          'mission_manager', 'robot_navigation', 'amadeus_lidar_bringup',
          'robot_state_estimation', 'base_hardware', 'robot_map_manager',
          'semantic_map_manager', 'ldlidar_stl_ros2')
# Laser /dev/amadeus_lidar, RS485 /dev/ttyUSB_BASE (encoder_shadow.yaml und
# base_hardware_params.yaml), Kreisel /dev/ttyUSB_HWT601 (hwt601_shadow.yaml);
# dieselben Geräte wie in der Kartiersitzung. Das RS485 braucht auch die
# Fahrt ohne Antrieb: Dort liest der Leser der Radsensoren.
GERAETE = sitzung.GERAETE
AUFTRAG = REPO / 'docs' / 'handkartierung' / 'AUFTRAG.md'
RAUMAUFTRAG = 'raumauftrag.py'

# Auftrag für eine Fahrt mit Antrieb (Erlaubnisliste): Die erste Überschrift
# heißt genau „# Aktueller Auftrag der Handkartierung: TITEL“ (nach NFKC,
# Leerraum zusammengefasst). Der TITEL beginnt mit einer Stufe K-6 (K-6,
# K-6a, K-6b …) und sagt ausdrücklich „(mit Antrieb)“ (ohne Groß/klein).
# Nie, irgendwo in der Überschrift: „ohne Antrieb“, „motorlos“, „nur lesen“
# und keines der Sperrwörter (ganze Wörter, ohne Groß/klein). Ein Teilwort
# wie „mit Antrieb“ irgendwo reicht nicht: „K-3b … (mit Antrieb), danach
# Fahrziele für K-6 setzen“ ist kein Auftrag der Stufe K-6.
AUFTRAG_KOPF = '# Aktueller Auftrag der Handkartierung: '
AUFTRAG_MIT_ANTRIEB = '(mit antrieb)'
AUFTRAG_OHNE_ANTRIEB = ('ohne antrieb', 'motorlos', 'nur lesen')
AUFTRAG_STUFE = re.compile(r'k-6[a-z]?\b')                 # am Anfang des TITELS
AUFTRAG_SPERRWOERTER = ('kein', 'keiner', 'abgeschlossen', 'nicht freigegeben',
                        'ausgesetzt', 'beendet', 'zurückgezogen')
AUFTRAG_SPERRE = re.compile(r'\b(?:' + '|'.join(re.escape(w) for w in AUFTRAG_SPERRWOERTER)
                            + r')\b')
AUFTRAG_KEINER = re.compile(r'(?:kein|keiner)\b')          # TITEL „keiner“, „kein Auftrag“
_STRICHE = {0x2010: '-', 0x2011: '-', 0x2012: '-', 0x2013: '-', 0x2212: '-'}

EIGENER_KNOTEN = 'raumfahrt_pruefen_'
# Nur mitlesende Knoten: dieses Werkzeug, das der Kartiersitzung, der
# Raumauftrag (zählt Fahrbefehle mit) und ros2-Kommandos wie topic echo/hz.
# Gilt nur für Empfänger: Als Sender zählen auch sie.
BEOBACHTER = (EIGENER_KNOTEN, '_ros2cli_', 'kartiersitzung_', 'raumauftrag_')
# Ein Start, der SIGINT ignoriert, ließe sich mit dem einen SIGINT nicht
# beenden (bash setzt dann keine Falle, ros2 launch übergeht es).
RICHTIGER_START = ('nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh … '
                   '< /dev/null &')

FAHRBEFEHL_PRAEFIX = '/cmd_vel'
NOTAUS = '/safety/estop'
NOTAUS_ANFORDERUNG = '/safety/estop_request'
RAUMBEFEHL = '/mission_manager/command_json'
WIEDERGEFUNDEN = '/localization/ready'
HWT_STATUS = '/fusion/hwt601/status_json'
MISSIONSSTATUS = '/mission_manager/status_json'
KARTENBEFEHL = '/robot_map_manager/command_json'
KARTENSTATUS = '/robot_map_manager/status_json'
KARTENSERVER = 'karte_ansehen_map_server'
# Vor dem Start darf niemand diese Themen senden (dazu /cmd_vel*).
SENDEVERBOT_VOR_START = ('/map', RAUMBEFEHL, NOTAUS, NOTAUS_ANFORDERUNG, WIEDERGEFUNDEN)

ANTRIEB_KNOTEN = 'base_hardware'
LESER_KNOTEN = 'hwt601_encoder_shadow_reader'
# Knoten, die der Start der Raumfahrt anlegt (Basis, Kern, Karte, App-Dienste)
RAUMFAHRT_KNOTEN = (
    'amadeus_stl27l', 'stl27l_static_tf', 'scan_vereinheitlichen', 'hwt601_shadow_reader',
    'hwt601_shadow', 'hwt601_mapping_ekf', LESER_KNOTEN, ANTRIEB_KNOTEN,
    KARTENSERVER, 'karte_ansehen_lifecycle', 'robot_map_manager',
    'semantic_map_manager', 'rosbridge_websocket', 'amcl', 'lifecycle_manager_amcl',
    'localization_guard', 'global_scan_localizer', 'planner_server', 'controller_server',
    'behavior_server', 'bt_navigator', 'velocity_smoother', 'lifecycle_manager_navigation',
    'collision_monitor', 'lifecycle_manager_collision', 'cmd_vel_mission_gate',
    'safety_monitor', 'mission_manager')
# Nebenknoten, die Prozesse der Raumfahrt selbst anlegen: die DDS-Ausgabe
# des Lesers der Radsensoren bzw. des Antriebs (encoder_publication.py,
# base_hardware isolate_feedback_output) und des Kreisels (nur mit
# isolate_sensor_output), die Kostenkarten in controller_server und
# planner_server, die Hilfsknoten des bt_navigator (BtActionServer, je
# Navigator einer).
NEBENKNOTEN = ('hwt601_encoder_shadow_output', 'base_hardware_feedback_output',
               'hwt601_shadow_reader_output', 'local_costmap', 'global_costmap',
               'bt_navigator_navigate_to_pose_rclcpp_node',
               'bt_navigator_navigate_through_poses_rclcpp_node')
# Nebenknoten mit wechselndem Namen: ros2 launch (launch_ros_<PID>) und ein
# tf2-TransformListener ohne eigenen Knoten (transform_listener_impl_<hex>).
NEBENKNOTEN_MUSTER = re.compile(r'(?:launch_ros_[0-9]+|transform_listener_impl_[0-9a-f]+)')
# Diese Knoten dürfen vor dem Start nirgends im Netz laufen: die der
# Raumfahrt, die einer Kartiersitzung und die übrigen Fahr- und Kartenstarts.
# Während der Raumfahrt dürfen nur die der Raumfahrt laufen.
KONFLIKT_KNOTEN = frozenset(RAUMFAHRT_KNOTEN) | frozenset(sitzung.SITZUNGSKNOTEN) | frozenset((
    'map_server', 'slam_toolbox', 'explore', 'explore_node', 'bt_orchestrator', 'rtabmap',
    'tf_map_odom', 'lifecycle_manager_localization', 'hwt601_lidar_observer', 'kartierdienst'))

# Status- und Sensorthemen, die genau ein Knoten der Raumfahrt sendet (wie
# /safety/estop); Knotennamen aus den Startdateien: scan_vereinheitlichen
# und hwt601_mapping_ekf (raumfahrt_basis.launch.py, der EKF ist einziger
# Besitzer von /odom), localization_guard (raumfahrt_kern.launch.py),
# robot_map_manager und semantic_map_manager (app_dienste.launch.py).
# Ein zweiter oder fremder Sender ist ein Grund (auch ein Werkzeug).
STATUS_QUELLEN = {
    '/map': KARTENSERVER,
    '/scan_normiert': 'scan_vereinheitlichen',
    '/odom': 'hwt601_mapping_ekf',
    WIEDERGEFUNDEN: 'localization_guard',
    '/localization/status_json': 'localization_guard',
    '/robot_map_manager/robot_pose': 'robot_map_manager',
    KARTENSTATUS: 'robot_map_manager',
    '/semantic_map/status_json': 'semantic_map_manager',
    HWT_STATUS: 'cmd_vel_mission_gate',
    MISSIONSSTATUS: 'mission_manager',
}

# Nav2-Knoten mit Lebenszyklus; der Kollisionsmonitor hat eine eigene Zeile.
NAV2_KNOTEN = ('amcl', 'planner_server', 'controller_server', 'behavior_server',
               'bt_navigator', 'velocity_smoother')
MONITOR = 'collision_monitor'
LEBENSZYKLUS_KNOTEN = NAV2_KNOTEN + (MONITOR,)

# Fahrbefehlskette des Kerns: controller_server -> /cmd_vel_nav_raw ->
# Fahrtor -> /cmd_vel_nav -> velocity_smoother -> /cmd_vel_smoothed ->
# collision_monitor -> /cmd_vel -> (nur mit Antrieb) base_hardware.
ERWARTETE_SENDER = {
    '/cmd_vel_nav_raw': ('controller_server',),
    '/cmd_vel_nav': ('cmd_vel_mission_gate',),
    '/cmd_vel_smoothed': ('velocity_smoother',),
    '/cmd_vel': (MONITOR,),
}
# Genau diese Empfänger (ohne mitlesende Werkzeuge); /cmd_vel je nach Antrieb.
ERWARTETE_EMPFAENGER = {
    '/cmd_vel_nav_raw': ('cmd_vel_mission_gate',),
    '/cmd_vel_nav': ('velocity_smoother',),
    '/cmd_vel_smoothed': (MONITOR,),
}
# behavior_server sendet ins Leere (umgelenkt, Rückfallverhalten gesperrt).
GESPERRT = '/cmd_vel_recovery_blocked'
ERLAUBTE_SENDER = {GESPERRT: ('behavior_server',)}
KEIN_EMPFAENGER = (GESPERRT,)

# Kollisionsmonitor (src/robot_bringup/config/kollisionsmonitor_raumfahrt.yaml)
MONITOR_QUELLEN = ['laser']
MONITOR_LASERTHEMA = '/scan_normiert'
HALTEBEREICH = ((0.43, 0.25), (0.43, -0.25), (0.31, -0.25), (0.31, 0.25))   # base_link [m]
HALT_AB_MEHR_ALS = 3                                                          # max_points
MONITOR_SOLL = {'polygons': ['StopVorne'], 'StopVorne.action_type': 'stop',
                'cmd_vel_in_topic': 'cmd_vel_smoothed', 'cmd_vel_out_topic': 'cmd_vel',
                'laser.type': 'scan', 'base_frame_id': 'base_link'}
MONITOR_PARAMETER = ('observation_sources', 'laser.topic', 'StopVorne.points',
                     'StopVorne.max_points') + tuple(MONITOR_SOLL)
# Schalter, die Nav2 (Humble 1.1.x) zur Laufzeit annimmt: Ein abgeschaltetes
# Feld oder eine abgeschaltete Quelle übergeht der Monitor still. Ein
# älteres Nav2 ohne diese Schalter deklariert sie nicht; dann lassen sie
# sich nicht abschalten (zulässig, wird gemeldet). Einzeln abgefragt:
# rclcpp antwortet leer, sobald ein Name nicht deklariert ist.
MONITOR_SCHALTER = {'StopVorne.enabled': True, 'laser.enabled': True}


class _NichtDeklariert:
    """Marke: get_parameters antwortete ohne Wert, der Name ist nicht deklariert."""

    def __repr__(self) -> str:
        return 'nicht deklariert'


NICHT_DEKLARIERT = _NichtDeklariert()

# velocity_smoother (nav2_params_real.yaml): StopVorne ist 0,12 m tief und
# für höchstens 0,12 m/s vorwärts bemessen (kollisionsmonitor_raumfahrt.yaml,
# Anhalteweg). Rückwärts höchstens so schnell wie im Produkt (dort 0: nie),
# denn hinten hält nichts an. Beides ändert Nav2 zur Laufzeit.
GLAETTER = 'velocity_smoother'
GLAETTER_PARAMETER = ('max_velocity', 'min_velocity')
HALT_TEMPO_MPS = 0.12

# Gemessene Montagepose des Lasers base_link -> laser_frame: die Vorgaben von
# stl27l.launch.py (tf_x, tf_y, tf_z, tf_roll, tf_pitch, tf_yaw), die
# raumfahrt_basis.launch.py unverändert lässt. Die Pose am laufenden Start
# darf höchstens 1 cm und 1 Grad davon abweichen.
LASER_RAHMEN = 'laser_frame'
LASER_MONTAGE = {'x': 0.245, 'y': 0.0, 'z': 0.660, 'roll': 0.0, 'pitch': 0.0, 'yaw': 1.5708}
MONTAGE_TOLERANZ_M = 0.01
MONTAGE_TOLERANZ_GRAD = 1.0

# Beim Drehen auf der Stelle überstreicht StopVorne einen Ring bis 0,50 m um
# base_link (Ecke x 0,43 / y 0,25); ein Halt sperrt auch das Drehen. Ein
# gültiger Laserpunkt darin (außer in der eigenen Kontur und im Mastsektor)
# hielte Amadeus beim Drehen an (kollisionsmonitor_raumfahrt.yaml).
DREHRING_M = 0.50
# Vom Mast verdeckter Sektor (Strahlrichtung vom Laser aus, in der
# Ausrichtung von base_link, Grad): stl27l.yaml angle_crop 236..304 nativ,
# gespiegelt (laser_scan_dir) und um +90° gedreht -> 146..214. Dort sind die
# Strahlen NaN; ein einzelner Ausreißer zählt nicht als Hindernis.
MAST_SEKTOR_GRAD = (146.0, 214.0)

# Eigene Kontur: footprint der lokalen Kostenkarte mit footprint_padding aus
# dem Realprofil. Die lokale Kostenkarte der Raumfahrt löscht darunter nichts
# (nav2_raumfahrt.yaml, footprint_clearing_enabled False): Mehr als so viele
# Laserpunkte darin hieße, Amadeus sieht sich selbst und käme nicht los.
NAV2_PROFIL = REPO / 'src' / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
# Darüber lädt der Kern nav2_raumfahrt.yaml (relativ zu den Startdateien
# dieses Stands); spätere Dateien gewinnen.
NAV2_UEBERLAGE = REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_raumfahrt.yaml'
EIGEN_HOECHSTENS = 3

# Fahrtor (cmd_vel_mission_gate) für die Raumfahrt; hwt601_active_drive = Antrieb
TOR_SOLL = {
    'require_localization': True,
    'allow_localization_search': False,
    'require_near_field': False,
    'room_motion_without_near_field': True,
    'require_hwt601_fusion': True,
    'hwt_development_contract': False,
    'allow_explore_mission': False,
    'allow_stage3_motion_diagnostic': False,
}
TOR_PARAMETER = tuple(TOR_SOLL) + ('hwt601_active_drive',)
# Hwt601FusionHealth.motion_failure ohne Antrieb: Das Fahrtor gibt nie frei.
HWT_OHNE_ANTRIEB = 'readonly_preflight_no_motion'

# Verbindung zur App (app_dienste.launch.py, app_modus raumfahrt). rosbridge
# vereinigt topics_glob mit der Sendeliste; eine leere Liste („“) heißt dort
# unbegrenzt. Dienste bleiben zu ([]), Aktionen nur die, die es nicht gibt.
APP_KNOTEN = 'rosbridge_websocket'
APP_PARAMETER = ('topics_pub_glob', 'topics_glob', 'services_glob', 'actions_glob',
                 'topics_sub_glob')
APP_MUSS_SENDEN = (NOTAUS_ANFORDERUNG, RAUMBEFEHL)
APP_MUSS_LESEN = (NOTAUS,)          # sonst ist der NOT-AUS der App nicht bedienbar
APP_KEINE_AKTION = '/rosbridge_keine_aktion'
# Die erlaubten Listen stehen nur in app_dienste.launch.py (gelesen, nicht
# abgeschrieben): Handkartierung (APP_SENDEN, APP_LESEN) und Raumfahrt
# (RAUMFAHRT_SENDEN, RAUMFAHRT_LESEN).
APP_DIENSTE = REPO / 'src' / 'robot_bringup' / 'launch' / 'app_dienste.launch.py'
APP_SENDELISTEN = ('APP_SENDEN', 'RAUMFAHRT_SENDEN')
APP_LESELISTEN = ('APP_LESEN', 'RAUMFAHRT_LESEN')
GLOB_ZEICHEN = frozenset('*?[]{}!')

GO_TO_ROOM_ECHT = 'nav2_explicit_opt_in'

# Freiraum um ein Fahrziel und um den Startplatz wie in der App
# (RobotMapModels.swift, NavigationGoalPolicy): mindestens 0,60 m bis zur
# nächsten belegten (ab 65) oder unbekannten Zelle oder zum Kartenrand.
# Grund: kollisionsmonitor_raumfahrt.yaml (Drehen überstreicht StopVorne bis
# 0,50 m; Nav2 dreht am Ziel bis 0,15 m daneben). raumauftrag.py nutzt
# dieselbe Grenze und dieselbe Rechnung.
FREIRAUM_M = 0.60
BELEGT_AB = 65

ALTER_S = 1.0          # Odometrie, HWT-Prüfung, Wiederfinden, NOT-AUS, Laser, Mission
POSE_ALTER_S = 1.5     # Punkt in der App nur bis 1,5 s
STATUS_ALTER_S = 5.0   # Karten- und Raumspeicher (alle 2 s, Wächter: 5 s)
MINDESTRATE_HZ = 5.0
WARMLAUF_S = 2.0
DIENST_FRIST_S = 3.0
VERBINDEN_S = 5.0      # „list“: so lange höchstens auf den Kartenspeicher warten
ANTWORT_S = 3.0        # „list“: so lange höchstens auf seine Antwort warten

# Geladene Umgebung gegen diesen Stand: Name, Paket, Pfad im Paket („*/…“ =
# Python-Modul), Pfad in diesem Stand. ANDERS ist ein Hinweis, außer bei
# VERGLEICH_PFLICHT (Fahrtor und Missionsdienst tragen die Schutzkette der
# Raumfahrt): dort ist die Vorprüfung nicht frei.
VERGLEICHE = (
    ('Laserstart', 'amadeus_lidar_bringup', 'share/amadeus_lidar_bringup/launch/stl27l.launch.py',
     'src/amadeus_lidar_bringup/launch/stl27l.launch.py'),
    ('Kreiselstart', 'robot_state_estimation',
     'share/robot_state_estimation/launch/hwt601_shadow.launch.py',
     'src/robot_state_estimation/launch/hwt601_shadow.launch.py'),
    ('EKF', 'robot_state_estimation',
     'share/robot_state_estimation/config/ekf_hwt601_mapping.yaml',
     'src/robot_state_estimation/config/ekf_hwt601_mapping.yaml'),
    ('Radsensoren', 'base_hardware', 'share/base_hardware/config/encoder_shadow.yaml',
     'src/base_hardware/config/encoder_shadow.yaml'),
    ('Antrieb', 'base_hardware', 'share/base_hardware/config/base_hardware_params.yaml',
     'src/base_hardware/config/base_hardware_params.yaml'),
    ('Nav2-Profil', 'robot_navigation', 'share/robot_navigation/config/nav2_params_real.yaml',
     'src/robot_navigation/config/nav2_params_real.yaml'),
    ('Fahrtor', 'robot_navigation', '*/robot_navigation/cmd_vel_mission_gate.py',
     'src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py'),
    ('Wächter', 'robot_navigation', '*/robot_navigation/localization_guard.py',
     'src/robot_navigation/robot_navigation/localization_guard.py'),
    ('Missionsdienst', 'mission_manager', '*/mission_manager/mission_manager_node.py',
     'src/mission_manager/mission_manager/mission_manager_node.py'),
    ('Missionskatalog', 'mission_manager', 'share/mission_manager/config/mission_catalog.yaml',
     'src/mission_manager/config/mission_catalog.yaml'),
    ('NOT-AUS-Knoten', 'safety_monitor', '*/safety_monitor/safety_monitor_node.py',
     'src/safety_monitor/safety_monitor/safety_monitor_node.py'),
)
VERGLEICH_PFLICHT = ('Fahrtor', 'Missionsdienst')


# ---------------------------------------------------------------------------
#  Kleinigkeiten
# ---------------------------------------------------------------------------

def zahl(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def vor(alter: Optional[float]) -> str:
    return 'nie' if alter is None else f'vor {zahl(alter)} s'


def kurz(text, laenge: int = 140) -> str:
    text = ' '.join(str(text).split())
    return text if len(text) <= laenge else text[:laenge - 1] + '…'


def ist_beobachter(name: str) -> bool:
    return name.startswith(BEOBACHTER)


def ist_bekannter_knoten(name: str) -> bool:
    """Erlaubnisliste für den laufenden Start.

    Knoten der Raumfahrt (Basis, Kern, App-Dienste), ihre Nebenknoten und
    mitlesende Werkzeuge.
    """
    return (name in RAUMFAHRT_KNOTEN or name in NEBENKNOTEN or ist_beobachter(name)
            or NEBENKNOTEN_MUSTER.fullmatch(name) is not None)


def liste(namen) -> str:
    return ', '.join(namen) or 'keiner'


# ---------------------------------------------------------------------------
#  Vor dem Start: Prozesse, Geräte, Pakete, Auftrag, Terminal (ohne ROS)
# ---------------------------------------------------------------------------

def eigene_pids(proc: Path, pid: int) -> set[str]:
    """Der eigene Prozess und seine Vorfahren (Startskript, Shell, nohup …), ohne PID 1."""
    eigen: set[str] = set()
    aktuell = str(pid)
    for _ in range(64):
        if not aktuell.isdigit() or aktuell in ('0', '1') or aktuell in eigen:
            break
        eigen.add(aktuell)
        try:
            text = (proc / aktuell / 'status').read_text(errors='replace')
        except OSError:
            break
        aktuell = next((z.split(':', 1)[1].strip() for z in text.splitlines()
                        if z.startswith('PPid:')), '0')
    return eigen


def bezeichnung(argv: Sequence[str]) -> Optional[str]:
    """Was dieser Prozess ist, oder None, wenn er neben der Raumfahrt nicht stört.

    Zuerst die Regeln von karte_ansehen_pruefen.py (Knoten der Pakete, Starts
    der Handkartierung, ros2 launch/run/topic pub, Kartierdienst), dann:
    ein Raumauftrag, der nicht nur beobachtet; eine Startdatei, die ein
    Python-Prozess direkt ausführt (z. B. raumfahrt.launch.py in einer Probe);
    ein Startskript ``start_*.sh``. Erkannt wird nur an Programm und
    Skriptpfad, nie an losen Wörtern einer Shell-Kommandozeile.
    """
    argv = list(argv)
    name = pruefen._bezeichnung(argv)
    if name:
        return name
    if len(argv) < 2:
        return None
    programm = os.path.basename(argv[0])
    if os.path.basename(argv[1]) == RAUMAUFTRAG:
        return None if '--beobachten' in argv[2:] else 'Raumauftrag'
    if programm.startswith('python'):
        start = next((t for t in argv[1:] if t.endswith('.launch.py') and ' ' not in t), None)
        if start:
            return f'Start {os.path.basename(start)[:-len(".launch.py")]}'
    if programm in ('bash', 'sh', 'dash') and '-c' not in argv[1:]:
        skript = next((t for t in argv[1:] if not t.startswith('-')), '')
        if (' ' not in skript and os.path.basename(skript).startswith('start_')
                and skript.endswith('.sh')):
            return f'Startskript {os.path.basename(skript)}'
    return None


def fremde_starts(proc: Path = Path('/proc'), pid: Optional[int] = None) -> list[str]:
    """Andere Starts von Amadeus; der eigene Prozess und seine Vorfahren zählen nicht."""
    eigen = eigene_pids(proc, os.getpid() if pid is None else pid)
    try:
        eintraege = sorted((e.name for e in proc.iterdir() if e.name.isdigit()), key=int)
    except OSError:
        return [f'{proc} nicht lesbar']
    funde = []
    for nummer in eintraege:
        if nummer in eigen:
            continue
        argv = pruefen._argumente(nummer, proc)
        name = bezeichnung(argv) if argv else None
        if name:
            funde.append(f'PID {nummer}: {name}')
    return funde


def fehlende_pakete(pakete: Sequence[str] = PAKETE,
                    finder: Optional[Callable[[str], Optional[str]]] = None
                    ) -> tuple[list[str], Optional[str]]:
    """(fehlende Pakete, Fehler); ``finder`` liefert den Präfix oder None."""
    if finder is None:
        finder = _paketpraefix_finder()
        if finder is None:
            return list(pakete), 'ament_index_python fehlt (ROS-Umgebung nicht geladen)'
    return [p for p in pakete if not finder(p)], None


def _paketpraefix_finder() -> Optional[Callable[[str], Optional[str]]]:
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    except ImportError:
        return None

    def finder(name: str) -> Optional[str]:
        try:
            return get_package_prefix(name)
        except (PackageNotFoundError, ValueError):
            return None
    return finder


def geraete_befund(geraete=GERAETE, proc: Path = Path('/proc')) -> list[dict]:
    """Je Gerät: Pfad, echter Pfad (None = fehlt), eigene Prozesse, die es offen haben."""
    ziele = {name: os.path.realpath(pfad) for name, pfad in geraete if os.path.exists(pfad)}
    nutzer = sitzung.geraete_nutzer(ziele, proc)
    return [{'name': name, 'pfad': pfad, 'echt': ziele.get(name),
             'nutzer': list(nutzer.get(name, []))} for name, pfad in geraete]


def auftrag_titel(datei: Path = AUFTRAG) -> Optional[str]:
    """Erste Überschrift von AUFTRAG.md als ganze Zeile („# …“); None, wenn die Datei fehlt."""
    try:
        text = datei.read_text(encoding='utf-8-sig')        # ohne BOM vor der ersten Zeile
    except (OSError, UnicodeError):
        return None
    return next((z.strip() for z in text.splitlines() if z.startswith('#')), '')


def auftrag_zeile(zeile: str) -> str:
    """NFKC und Leerraum zu einem Leerzeichen (Groß/klein bleibt)."""
    return ' '.join(unicodedata.normalize('NFKC', str(zeile)).split())


def auftrag_normal(zeile: str) -> str:
    """Wie auftrag_zeile, dazu ohne Groß/klein (casefold) und Striche als „-“."""
    return auftrag_zeile(zeile).casefold().translate(_STRICHE)


def auftrag_gruende(zeile: Optional[str]) -> list[str]:
    """Gründe gegen eine Fahrt mit Antrieb laut Auftrag (Erlaubnisliste).

    ``zeile``: die erste Überschrift von AUFTRAG.md, ganz (auftrag_titel).
    Frei nur, wenn sie genau „# Aktueller Auftrag der Handkartierung: TITEL“
    heißt, der TITEL mit einer Stufe K-6 beginnt und „(mit Antrieb)“ sagt,
    und wenn die Zeile nirgends „ohne Antrieb“, „motorlos“, „nur lesen“ oder
    ein Sperrwort (kein, keiner, abgeschlossen, nicht freigegeben,
    ausgesetzt, beendet, zurückgezogen; ganze Wörter) enthält. Alles andere,
    auch ein unbekanntes Format, ist ein Grund.
    """
    if zeile is None:
        return ['Auftrag nicht lesbar (docs/handkartierung/AUFTRAG.md) – ohne festgehaltene '
                'Freigabe keine Fahrt']
    normal = auftrag_normal(zeile)
    form = auftrag_zeile(zeile).startswith(AUFTRAG_KOPF)
    if form:
        titel = normal[len(AUFTRAG_KOPF):].strip()
    else:
        titel = (normal.split(':', 1)[1] if ':' in normal else normal).strip()
    if not titel or AUFTRAG_KEINER.match(titel):
        return ['kein aktueller Auftrag in docs/handkartierung/AUFTRAG.md – ohne festgehaltene '
                'Freigabe keine Fahrt']
    gruende = []
    if not form:
        gruende.append('die erste Überschrift von docs/handkartierung/AUFTRAG.md heißt nicht '
                       f'„{AUFTRAG_KOPF}K-6… (mit Antrieb)“ – ohne festgehaltene Freigabe '
                       'keine Fahrt')
    sperre = AUFTRAG_SPERRE.search(normal)
    if sperre:
        gruende.append(f'der Auftrag ist nicht freigegeben oder vorbei („{sperre.group(0)}“ in '
                       'der ersten Überschrift von docs/handkartierung/AUFTRAG.md) – ohne '
                       'festgehaltene Freigabe keine Fahrt')
    verboten = [wort for wort in AUFTRAG_OHNE_ANTRIEB if wort in normal]
    if verboten:
        gruende.append(f'der aktuelle Auftrag ist ohne Antrieb („{verboten[0]}“ in '
                       'docs/handkartierung/AUFTRAG.md)')
    elif AUFTRAG_MIT_ANTRIEB not in titel:
        gruende.append('der aktuelle Auftrag nennt nicht ausdrücklich „(mit Antrieb)“ '
                       '(docs/handkartierung/AUFTRAG.md) – ohne festgehaltene Freigabe keine '
                       'Fahrt')
    if not AUFTRAG_STUFE.match(titel):
        gruende.append('der aktuelle Auftrag ist keiner der Stufe K-6 (der Titel beginnt nicht '
                       'mit K-6, K-6a …; Raumfahrt; docs/handkartierung/AUFTRAG.md)')
    return gruende


def _stat_felder(proc: Path, pid: int) -> list[str]:
    """Felder von /proc/PID/stat nach dem Programmnamen (Zustand, PPid, PGrp, …)."""
    stat = (proc / str(pid) / 'stat').read_text(errors='replace')
    return stat.rsplit(')', 1)[1].split()


def _ignorierte_signale(proc: Path, pid: int) -> int:
    """Maske SigIgn aus /proc/PID/status: Bit n-1 = Signal n (SIGHUP Bit 0, SIGINT Bit 1)."""
    status = (proc / str(pid) / 'status').read_text(errors='replace')
    return int(next(z.split()[1] for z in status.splitlines() if z.startswith('SigIgn:')), 16)


def sighup_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn ein Abbruch des Terminals (SIGHUP) den Start beenden könnte.

    Gefahr nur, wenn der Start ein steuerndes Terminal hat und SIGHUP nicht
    ignoriert (nohup ignoriert es, ein Start in eigener Sitzung hat keins).
    """
    try:
        terminal = int(_stat_felder(proc, pid)[4])
        ignoriert = bool(_ignorierte_signale(proc, pid) & 1)     # SIGHUP = 1 -> Bit 0
    except (OSError, IndexError, ValueError, StopIteration):
        return f'Terminal des Starts (PID {pid}) nicht prüfbar'
    if terminal != 0 and not ignoriert:
        return ('der Start hängt an einem Terminal und ignoriert SIGHUP nicht: Bricht die '
                'Verbindung ab, endet der Antrieb ohne Stoppbefehl. Mit nohup … < /dev/null & '
                'starten (tools/kartierung/README.md)')
    return None


def sigint_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn der Start SIGINT ignoriert (mit und ohne Antrieb).

    Ein Start im Hintergrund aus einer Shell ohne Jobsteuerung (etwa ein
    Skript oder Werkzeugaufruf mit „nohup … &“) erbt SIGINT als ignoriert.
    Dann setzt bash seine Falle nicht, und ros2 launch übergeht SIGINT: Das
    eine SIGINT zum Beenden wirkte nicht, der Start liefe weiter (mit
    Antrieb bestromt). ``env --default-signal=INT`` stellt es zurück.
    """
    try:
        ignoriert = bool(_ignorierte_signale(proc, pid) & 2)     # SIGINT = 2 -> Bit 1
    except (OSError, IndexError, ValueError, StopIteration):
        return f'Signale des Starts (PID {pid}) nicht prüfbar'
    if ignoriert:
        return ('der Start ignoriert SIGINT (geerbt, etwa von „nohup … &“ aus einem Skript): '
                'Das eine SIGINT zum Beenden wirkte nicht, ros2 launch und die Knoten liefen '
                f'weiter. So starten: {RICHTIGER_START}')
    return None


def vordergrund_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn der Start in der Vordergrund-Prozessgruppe seines Terminals läuft.

    /proc/PID/stat: tty_nr != 0 und tpgid == pgrp. Dann träfe ein Strg+C im
    Terminal ros2 launch und alle Knoten zugleich (jeder Knoten bekäme sein
    SIGINT doppelt, README „Prozesse sauber beenden“).
    """
    try:
        felder = _stat_felder(proc, pid)
        gruppe, terminal, vordergrund = int(felder[2]), int(felder[4]), int(felder[5])
    except (OSError, IndexError, ValueError):
        return f'Prozessgruppe des Starts (PID {pid}) nicht prüfbar'
    if terminal != 0 and vordergrund == gruppe:
        return ('der Start läuft im Vordergrund eines Terminals: Strg+C träfe ros2 launch und '
                f'alle Knoten zugleich. Im Hintergrund starten: {RICHTIGER_START} '
                '(tools/kartierung/README.md)')
    return None


def _installiert(praefix: str, muster: str) -> Optional[str]:
    if not muster.startswith('*/'):
        pfad = os.path.join(praefix, muster)
        return pfad if os.path.isfile(pfad) else None
    rest = muster[2:]
    for ort in ('lib/python3*/site-packages', 'local/lib/python3*/dist-packages'):
        treffer = sorted(glob.glob(os.path.join(praefix, ort, rest)))
        if treffer:
            return treffer[0]
    return None


def installierte_vergleiche(finder: Optional[Callable[[str], Optional[str]]] = None
                            ) -> tuple[list[str], list[str]]:
    """Gleichen die geladenen Pakete diesem Stand? -> (Zeilen, Gründe).

    ANDERS ist nur ein Hinweis, außer bei Fahrtor und Missionsdienst
    (VERGLEICH_PFLICHT): Dort liefe eine andere Schutzkette, als dieses
    Werkzeug und seine Tests annehmen. „nicht gefunden“ bleibt ein Hinweis
    (z. B. anders installiert); den Stand der geladenen Module prüft der
    Kern selbst (raumfahrt_kern.launch.py, STAND_K6B).
    """
    if finder is None:
        finder = _paketpraefix_finder()
        if finder is None:
            return [], []
    gleich, anders, fehlt = [], [], []
    for name, paket, muster, eigen in VERGLEICHE:
        praefix = finder(paket)
        pfad = _installiert(praefix, muster) if praefix else None
        if pfad is None:
            fehlt.append(name)
        elif filecmp.cmp(pfad, REPO / eigen, shallow=False):
            gleich.append(name)
        else:
            anders.append(name)
    zeilen = ['Geladene Umgebung gegen diesen Stand: gleich ' + (', '.join(gleich) or '–')]
    if anders:
        zeilen.append('  ANDERS als in diesem Stand: ' + ', '.join(anders))
    if fehlt:
        zeilen.append('  nicht gefunden: ' + ', '.join(fehlt))
    pflicht = [name for name in anders if name in VERGLEICH_PFLICHT]
    gruende = []
    if pflicht:
        gruende.append(
            'die geladene Umgebung passt nicht zu diesem Stand: ' + ', '.join(pflicht)
            + f' ist anders gebaut als im Arbeitsstand, aus dem dieses Werkzeug läuft ({REPO}). '
            'Zuerst neu bauen (colcon build --packages-select robot_navigation '
            'mission_manager) oder die Umgebung dieses Stands laden')
    return zeilen, gruende


def bewerte_vor_start(befund: dict, antrieb: bool) -> tuple[bool, list[str]]:
    """Befund vor dem Start -> (frei, Zeilen).

    ``befund``: pakete_fehlen (Liste), pakete_fehler (Text oder None),
    pakete_anzahl, geraete (Liste aus geraete_befund), prozesse (Liste aus
    fremde_starts), auftrag (erste Überschrift oder None; nur mit Antrieb),
    sighup und vordergrund (Grund oder None), terminal_geprueft (mit
    --start-pid und Antrieb), sigint (Grund oder None) und signal_geprueft
    (mit --start-pid, auch ohne Antrieb), graph ({'endpunkte': {Thema:
    (Sender, Empfänger)}, 'knoten': [...]} oder None), graph_fehler,
    vergleiche (Zeilen) und vergleich_gruende.
    """
    zeilen = [f'Vorprüfung Raumfahrt {"MIT" if antrieb else "OHNE"} Antrieb']
    gruende: list[str] = []

    fehlen = list(befund.get('pakete_fehlen') or [])
    if befund.get('pakete_fehler'):
        zeilen.append(f'Pakete: nicht prüfbar ({befund["pakete_fehler"]})')
        gruende.append(f'Pakete nicht prüfbar ({befund["pakete_fehler"]})')
    elif fehlen:
        zeilen.append('Pakete: es fehlen ' + ', '.join(fehlen))
        gruende.append('Paket fehlt: ' + ', '.join(fehlen))
    else:
        zeilen.append(f'Pakete: alle {befund.get("pakete_anzahl", len(PAKETE))} vorhanden')

    geraete = befund.get('geraete')
    if not geraete:
        zeilen.append('Geräte: nicht geprüft')
        gruende.append('Geräte nicht geprüft')
    for g in geraete or []:
        if g.get('echt') is None:
            zeilen.append(f'{g["name"]}: {g["pfad"]} fehlt')
            gruende.append(f'{g["name"]} {g["pfad"]} fehlt')
        elif g.get('nutzer'):
            zeilen.append(f'{g["name"]}: {g["echt"]} belegt von ' + ', '.join(g['nutzer']))
            gruende.append(f'{g["name"]} {g["pfad"]} ist schon geöffnet (' + ', '.join(g['nutzer'])
                           + ')')
        else:
            zeilen.append(f'{g["name"]}: {g["echt"]} vorhanden, von keinem eigenen Prozess '
                          'geöffnet')

    prozesse = list(befund.get('prozesse') or [])
    if prozesse:
        zeilen.append('Es läuft schon: ' + '; '.join(prozesse))
        gruende.append('es läuft schon ein anderer Start (' + '; '.join(prozesse) + ')')
    else:
        zeilen.append('Prozesse: kein anderer Start von Amadeus')

    # Mit und ohne Antrieb: Nur ein Start, der SIGINT nicht ignoriert, endet
    # mit dem einen SIGINT (Kopf von start_raumfahrt.sh).
    if befund.get('signal_geprueft'):
        if befund.get('sigint'):
            zeilen.append(f'Stoppsignal: {befund["sigint"]}')
            gruende.append(befund['sigint'])
        else:
            zeilen.append('Stoppsignal: der Start ignoriert SIGINT nicht (das eine SIGINT '
                          'beendet ihn)')
    else:
        zeilen.append('Stoppsignal: nicht geprüft (ohne --start-pid)')

    if antrieb:
        titel = befund.get('auftrag')
        zeilen.append('Auftrag (docs/handkartierung/AUFTRAG.md): '
                      + (kurz(titel) if titel else 'nicht lesbar'))
        gruende.extend(auftrag_gruende(titel))
        if not befund.get('terminal_geprueft'):
            zeilen.append('Terminal: nicht geprüft (ohne --start-pid)')
            gruende.append('Terminal des Starts nicht geprüft (--start-pid fehlt)')
        else:
            for schluessel in ('vordergrund', 'sighup'):
                if befund.get(schluessel):
                    zeilen.append(f'Terminal: {befund[schluessel]}')
                    gruende.append(befund[schluessel])
            if not befund.get('vordergrund') and not befund.get('sighup'):
                zeilen.append('Terminal: im Hintergrund, kein SIGHUP-Risiko (nohup oder ohne '
                              'Terminal)')

    graph = befund.get('graph')
    if graph is None:
        fehler = befund.get('graph_fehler') or 'keine Antwort'
        zeilen.append(f'Netz: nicht prüfbar ({fehler})')
        gruende.append(f'Netz nicht prüfbar ({fehler})')
    else:
        besetzt = []
        for thema, (sender, empfaenger) in sorted((graph.get('endpunkte') or {}).items()):
            sender = sorted(set(sender))
            empfaenger = sorted({e for e in empfaenger if not ist_beobachter(e)})
            if thema.startswith(FAHRBEFEHL_PRAEFIX):
                beteiligt = sorted(set(sender) | set(empfaenger))
                if beteiligt:
                    besetzt.append(thema)
                    zeilen.append(f'{thema}: Sender {liste(sender)}; '
                                  f'Empfänger {liste(empfaenger)}')
                    gruende.append(f'auf {thema} ist schon jemand: ' + ', '.join(beteiligt))
            elif sender:
                besetzt.append(thema)
                zeilen.append(f'{thema}: Sender {liste(sender)}')
                gruende.append(f'{thema} sendet schon: ' + ', '.join(sender))
        if not besetzt:
            zeilen.append('Netz: niemand sendet /map, /cmd_vel*, Raumaufträge, NOT-AUS oder '
                          'Wiederfinden; niemand empfängt /cmd_vel*')
        knoten = list(graph.get('knoten') or [])
        konflikt = sorted({k for k in knoten if k in KONFLIKT_KNOTEN})
        if konflikt:
            gruende.append('Knoten laufen schon im Netz: ' + ', '.join(konflikt))
        rosapi = sorted({k for k in knoten if k.startswith('rosapi')})
        if rosapi:
            gruende.append('rosapi läuft im Netz (über die App erreichbar): ' + ', '.join(rosapi))
        andere = sorted({k for k in knoten if k not in KONFLIKT_KNOTEN
                         and not k.startswith('rosapi') and not ist_beobachter(k)})
        zeilen.append('Knoten der Raumfahrt im Netz: ' + (', '.join(konflikt) or 'keine')
                      + '; andere: ' + (', '.join(andere) or 'keine'))

    zeilen.extend(befund.get('vergleiche') or [])
    gruende.extend(befund.get('vergleich_gruende') or [])
    zeilen.append('VOR DEM START: frei' if not gruende else
                  'VOR DEM START: NICHT FREI – ' + '; '.join(gruende))
    return not gruende, zeilen


def vor_start(antrieb: bool, *, proc: Path = Path('/proc'), pid: Optional[int] = None,
              geraete=GERAETE, finder=None, graph: Optional[Callable[[float], dict]] = None,
              auftrag: Path = AUFTRAG, start_pid: Optional[int] = None,
              sekunden: float = 4.0) -> tuple[int, list[str]]:
    """Alles sammeln und bewerten -> (Rückgabe, Zeilen). Prüfbar mit gespielten Quellen."""
    befund: dict = {'pakete_anzahl': len(PAKETE)}
    befund['pakete_fehlen'], befund['pakete_fehler'] = fehlende_pakete(PAKETE, finder)
    befund['geraete'] = geraete_befund(geraete, proc)
    befund['prozesse'] = fremde_starts(proc, pid)
    if start_pid is not None:
        # Auch ohne Antrieb: ein Start, der SIGINT ignoriert, endet nicht.
        befund['signal_geprueft'] = True
        befund['sigint'] = sigint_gefahr(proc, start_pid)
    if antrieb:
        befund['auftrag'] = auftrag_titel(auftrag)
        if start_pid is not None:
            befund['terminal_geprueft'] = True
            befund['vordergrund'] = vordergrund_gefahr(proc, start_pid)
            befund['sighup'] = sighup_gefahr(proc, start_pid)
    befund['vergleiche'], befund['vergleich_gruende'] = installierte_vergleiche(finder)
    try:
        befund['graph'] = (graph or graph_kennenlernen)(sekunden)
    except Exception as fehler:  # noqa: BLE001 - jeder Fehler heißt: Netz nicht prüfbar
        befund['graph'] = None
        befund['graph_fehler'] = kurz(f'{type(fehler).__name__}: {fehler}', 120)
    frei, zeilen = bewerte_vor_start(befund, antrieb)
    return (FREI if frei else NICHT_FREI), zeilen


def neueste_fassung(wurzel: Path) -> Optional[str]:
    """NAME/VERSION der neuesten Fassung (Reihenfolge wie karte_ansehen_pruefen --liste)."""
    alle = pruefen.fassungen(wurzel)
    return f'{alle[-1].name}/{alle[-1].version}' if alle else None


# ---------------------------------------------------------------------------
#  Zustand: rein rechnende Teile (ohne ROS, getestet)
# ---------------------------------------------------------------------------

def im_haltebereich(x: float, y: float, polygon: Sequence[tuple[float, float]]) -> bool:
    """Punkt im Polygon genau wie nav2_collision_monitor (Humble, Polygon::isPointInside)."""
    innen = False
    i = len(polygon) - 1
    for j in range(len(polygon)):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (y <= yi) == (y > yj):
            schnitt = xi + (y - yi) * (xj - xi) / (yj - yi)
            if schnitt > x:
                innen = not innen
        i = j
    return innen


def drehen(q: Sequence[float], v: Sequence[float]) -> tuple[float, float, float]:
    """Dreht den Vektor v mit dem Quaternion q in der Reihenfolge x, y, z, w wie tf2."""
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx))


def quaternion_aus_rpy(roll: float, pitch: float, yaw: float) -> tuple[float, float, float, float]:
    """(x, y, z, w) wie tf2 setRPY (static_transform_publisher --roll --pitch --yaw)."""
    cr, sr = math.cos(roll / 2.0), math.sin(roll / 2.0)
    cp, sp = math.cos(pitch / 2.0), math.sin(pitch / 2.0)
    cy, sy = math.cos(yaw / 2.0), math.sin(yaw / 2.0)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


def montage_abweichung(laser_tf, soll: dict = LASER_MONTAGE) -> tuple[float, float]:
    """(Abstand [m], Drehwinkel [Grad]) der Pose ``laser_tf`` von der gemessenen Montage.

    Unlesbare Werte ergeben unendlich bzw. 180 Grad (fail closed).
    """
    try:
        (x, y, z), q = laser_tf
        abstand = math.dist((float(x), float(y), float(z)), (soll['x'], soll['y'], soll['z']))
        q = [float(v) for v in q]
        laenge = math.sqrt(sum(v * v for v in q))
    except (TypeError, ValueError):
        return math.inf, 180.0
    if not math.isfinite(abstand):
        abstand = math.inf
    if len(q) != 4 or not (math.isfinite(laenge) and laenge > 1e-9):
        return abstand, 180.0
    s = quaternion_aus_rpy(soll['roll'], soll['pitch'], soll['yaw'])
    gleich = abs(sum(a / laenge * b for a, b in zip(q, s)))
    return abstand, math.degrees(2.0 * math.acos(min(1.0, gleich)))


def laserpunkte(scan: dict, laser_tf):
    """Gültige Strahlen wie die Scan-Quelle des Kollisionsmonitors (Humble).

    Nur range_min <= r <= range_max (NaN und unendlich fallen weg), Punkt
    (r cos a, r sin a, 0) im Laserrahmen, mit der Montagepose
    ``laser_tf = ((tx, ty, tz), (qx, qy, qz, qw))`` nach base_link. Liefert je
    Strahl (x, y, Richtung): Richtung des Strahls vom Laser aus in der
    Ausrichtung von base_link, 0..360°.
    """
    (tx, ty, _tz), q = laser_tf
    winkel0 = float(scan['angle_min'])
    schritt = float(scan['angle_increment'])
    r_min, r_max = float(scan['range_min']), float(scan['range_max'])
    for i, r in enumerate(scan['ranges']):
        r = float(r)
        if not (math.isfinite(r) and r_min <= r <= r_max):
            continue
        winkel = winkel0 + i * schritt
        ux, uy, _ = drehen(q, (math.cos(winkel), math.sin(winkel), 0.0))
        yield tx + r * ux, ty + r * uy, math.degrees(math.atan2(uy, ux)) % 360.0


def punkte_im_haltebereich(scan: dict, laser_tf, polygon=HALTEBEREICH) -> int:
    """Laserpunkte, die der Kollisionsmonitor im Haltebereich zählen würde."""
    return sum(1 for x, y, _ in laserpunkte(scan, laser_tf) if im_haltebereich(x, y, polygon))


def im_mastsektor(richtung: float, sektor: Sequence[float] = MAST_SEKTOR_GRAD) -> bool:
    return float(sektor[0]) <= richtung % 360.0 <= float(sektor[1])


def drehring_m(polygon: Sequence[tuple[float, float]] = HALTEBEREICH) -> float:
    """Halbmesser, bis zu dem der Haltebereich beim Drehen auf der Stelle reicht."""
    return max([DREHRING_M] + [math.hypot(x, y) for x, y in polygon])


def laser_naehe(scan: dict, laser_tf, kontur: Sequence[tuple[float, float]],
                ring_m: float = DREHRING_M) -> tuple[int, int]:
    """(Punkte in der eigenen Kontur, Punkte im Drehbereich).

    Drehbereich: höchstens ``ring_m`` um base_link, außerhalb der eigenen
    Kontur und außerhalb des Mastsektors. Punkte der eigenen Kontur drehen mit
    Amadeus mit; die zählt die erste Zahl.
    """
    eigen = dreh = 0
    for x, y, richtung in laserpunkte(scan, laser_tf):
        if kontur and im_haltebereich(x, y, kontur):
            eigen += 1
        elif math.hypot(x, y) <= ring_m and not im_mastsektor(richtung):
            dreh += 1
    return eigen, dreh


def freiraum_m(karte: Optional[dict], x: float, y: float) -> Optional[float]:
    """Freier Raum um (x, y) auf /map in Metern; None außerhalb der Karte.

    Wie die App (RobotMapModels.swift, clearance): Abstand vom Punkt zum Rand
    der nächsten Zelle, die nicht frei ist (belegt ab 65 oder unbekannt), oder
    zum Kartenrand (dahinter gilt alles als unbekannt).
    ``karte``: breite, hoehe, raster, ursprung (x, y, gier), daten.
    """
    import numpy as np

    if karte is None or not (math.isfinite(x) and math.isfinite(y)):
        return None
    breite, hoehe = int(karte['breite']), int(karte['hoehe'])
    raster = float(karte['raster'])
    ox, oy, gier = (float(w) for w in karte['ursprung'])
    if breite <= 0 or hoehe <= 0 or not math.isfinite(raster) or raster <= 0:
        return None
    daten = np.asarray(karte['daten'], dtype=np.int16)
    if daten.size != breite * hoehe:
        return None
    dx, dy = x - ox, y - oy
    lx = math.cos(gier) * dx + math.sin(gier) * dy
    ly = -math.sin(gier) * dx + math.cos(gier) * dy
    rand = max(raster * 1e-6, 1e-9)
    if lx < -rand or ly < -rand or lx > breite * raster + rand or ly > hoehe * raster + rand:
        return None
    gitter = daten.reshape(hoehe, breite)
    zeilen, spalten = np.nonzero((gitter >= BELEGT_AB) | (gitter < 0))
    bis_rand = max(0.0, min(lx, ly, breite * raster - lx, hoehe * raster - ly))
    if zeilen.size == 0:
        return bis_rand
    x0 = spalten * raster
    y0 = zeilen * raster
    ddx = np.maximum(np.maximum(x0 - lx, 0.0), lx - (x0 + raster))
    ddy = np.maximum(np.maximum(y0 - ly, 0.0), ly - (y0 + raster))
    return float(min(bis_rand, math.sqrt(float((ddx * ddx + ddy * ddy).min()))))


def freiraum_genug(frei: Optional[float]) -> bool:
    """Mindestens FREIRAUM_M frei (ein Hauch Rundung zählt als genug)."""
    return frei is not None and frei >= FREIRAUM_M - 1e-9


def raeume_pruefen(raumstatus: Optional[str], karte: Optional[dict]
                   ) -> tuple[list[str], list[str], list[str]]:
    """Je Raum: Fahrziel? im eigenen Raum? Freiraum (ohne Koordinaten).

    -> (Zeilen, Gründe, Namen der Räume, die eine Raumfahrt erreichen kann).
    Ein Raum ohne Fahrziel oder mit zu wenig Freiraum (unter 0,60 m) ist nur
    ein Hinweis; NICHT BEREIT erst, wenn kein Raum ein brauchbares Fahrziel
    hat. Vor dem Senden prüft raumauftrag.py das gewählte Fahrziel genauso.
    """
    try:
        import wiederfinden_messen as wf      # Raumliste und Polygon wie K-6a
    except ImportError as fehler:
        return ([f'Räume: nicht prüfbar ({kurz(fehler, 80)})'],
                ['Räume nicht prüfbar'], [])
    try:
        status = json.loads(raumstatus) if raumstatus else None
    except (TypeError, ValueError, RecursionError):
        status = None
    if not isinstance(status, dict):
        return ['Räume: Raumspeicher meldet nichts Lesbares'], ['Räume unbekannt'], []
    raeume = wf.raeume_aus_status(status)
    if not raeume:
        return ['Räume: keine'], ['keine Räume im Raumspeicher'], []
    zeilen = [f'Räume: {len(raeume)}' + ('' if karte is not None else ' (keine Karte /map)')]
    gruende = [] if karte is not None else ['keine Karte /map empfangen']
    fahrbereit = []
    for raum in raeume:
        name = raum['name']
        ziel = raum['ziel']
        if not ziel:
            zeilen.append(f'  {name}: kein Fahrziel')
            continue
        try:
            x, y = float(ziel['x']), float(ziel['y'])
        except (KeyError, TypeError, ValueError):
            x = y = math.nan
        if not (math.isfinite(x) and math.isfinite(y)):
            zeilen.append(f'  {name}: Fahrziel ungültig')
            continue
        innen = wf.im_polygon(x, y, raum['polygon'])
        frei = freiraum_m(karte, x, y)
        teil = f'  {name}: Fahrziel da, {"im" if innen else "NICHT im"} eigenen Raum, '
        if frei is None:
            zeilen.append(teil + ('außerhalb der Karte' if karte is not None
                                  else 'Freiraum unbekannt'))
            continue
        genug = freiraum_genug(frei)
        zeilen.append(teil + f'Freiraum {zahl(frei)} m – '
                      + ('genug' if genug else 'zu eng (in der App neu setzen)'))
        if innen and genug:
            fahrbereit.append(name)
    if fahrbereit:
        zeilen.append('Raumfahrt möglich nach: ' + ', '.join(fahrbereit))
    else:
        gruende.append('kein Raum mit Fahrziel und genug Freiraum (mindestens '
                       f'{zahl(FREIRAUM_M)} m)')
    return zeilen, gruende, fahrbereit


def polygon_aus_parameter(wert) -> Optional[list[tuple[float, float]]]:
    """Polygon aus einem Parameter: Humble 8 Zahlen, Jazzy oder footprint Text „[[x, y], …]“."""
    if isinstance(wert, str):
        try:
            wert = [float(v) for paar in json.loads(wert) for v in paar]
        except (TypeError, ValueError, RecursionError):
            return None
    if (not isinstance(wert, (list, tuple)) or len(wert) < 6 or len(wert) % 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) for v in wert)):
        return None
    return [(float(wert[i]), float(wert[i + 1])) for i in range(0, len(wert), 2)]


def _vorzeichen(wert: float) -> int:
    return (wert > 0) - (wert < 0)


def fussabdruck_aus_profil(datei: Path = NAV2_PROFIL
                           ) -> tuple[Optional[list[tuple[float, float]]], Optional[str]]:
    """Eigene Kontur der lokalen Kostenkarte mit Polsterung -> (Polygon, Fehler).

    footprint und footprint_padding (falls gesetzt) aus local_costmap im
    Realprofil; gepolstert wie Nav2 (padFootprint): jede Ecke in x und y je
    um die Polsterung nach außen.
    """
    try:
        import yaml
    except ImportError:
        return None, 'PyYAML fehlt'
    try:
        daten = yaml.safe_load(Path(datei).read_text(encoding='utf-8'))
        p = daten['local_costmap']['local_costmap']['ros__parameters']
        roh = polygon_aus_parameter(p['footprint'])
        polster = p.get('footprint_padding', 0.0)
    except (OSError, UnicodeError, yaml.YAMLError, KeyError, TypeError, AttributeError) as fehler:
        return None, f'{Path(datei).name}: {type(fehler).__name__}'
    if roh is None:
        return None, f'{Path(datei).name}: footprint nicht lesbar'
    if (isinstance(polster, bool) or not isinstance(polster, (int, float))
            or not math.isfinite(polster) or polster < 0):
        return None, f'{Path(datei).name}: footprint_padding nicht lesbar'
    return [(x + _vorzeichen(x) * polster, y + _vorzeichen(y) * polster) for x, y in roh], None


def nav2_profil(finder: Optional[Callable[[str], Optional[str]]] = None) -> Path:
    """Das Realprofil, das Nav2 lädt (installiertes Paket), sonst das dieses Stands."""
    finder = finder or _paketpraefix_finder()
    praefix = finder('robot_navigation') if finder else None
    if praefix:
        installiert = Path(praefix) / 'share' / 'robot_navigation' / 'config' / NAV2_PROFIL.name
        if installiert.is_file():
            return installiert
    return NAV2_PROFIL


def rueckwaerts_aus_profil(dateien: Sequence[Path] = (NAV2_PROFIL, NAV2_UEBERLAGE)
                           ) -> tuple[Optional[float], Optional[str]]:
    """min_velocity[0] des velocity_smoother im Produkt -> (Wert, Fehler).

    Wie Nav2 die Dateien lädt (Realprofil, darüber nav2_raumfahrt.yaml;
    spätere gewinnen). 0,0 heißt: nie rückwärts.
    """
    try:
        import yaml
    except ImportError:
        return None, 'PyYAML fehlt'
    wert = None
    for datei in dateien:
        try:
            daten = yaml.safe_load(Path(datei).read_text(encoding='utf-8'))
        except (OSError, UnicodeError, yaml.YAMLError) as fehler:
            return None, f'{Path(datei).name}: {type(fehler).__name__}'
        knoten = daten.get(GLAETTER) if isinstance(daten, dict) else None
        p = knoten.get('ros__parameters') if isinstance(knoten, dict) else None
        if not isinstance(p, dict) or 'min_velocity' not in p:
            continue
        liste = p['min_velocity']
        erstes = liste[0] if isinstance(liste, list) and liste else None
        if (isinstance(erstes, bool) or not isinstance(erstes, (int, float))
                or not math.isfinite(erstes)):
            return None, f'{Path(datei).name}: min_velocity nicht lesbar'
        wert = float(erstes)
    if wert is None:
        return None, 'min_velocity des velocity_smoother fehlt im Realprofil'
    return wert, None


def _app_listen(datei: Path, namen: Sequence[str]
                ) -> tuple[Optional[list[str]], Optional[str]]:
    """Themenlisten aus app_dienste.launch.py, ohne die Datei auszuführen (braucht launch)."""
    try:
        baum = ast.parse(Path(datei).read_text(encoding='utf-8'), filename=str(datei))
    except (OSError, UnicodeError, SyntaxError, ValueError) as fehler:
        return None, f'{Path(datei).name} nicht lesbar ({type(fehler).__name__})'
    werte = {}
    for knoten in baum.body:
        if (isinstance(knoten, ast.Assign) and len(knoten.targets) == 1
                and isinstance(knoten.targets[0], ast.Name)
                and knoten.targets[0].id in namen):
            try:
                werte[knoten.targets[0].id] = ast.literal_eval(knoten.value)
            except (ValueError, TypeError, SyntaxError, RecursionError):
                return None, f'{knoten.targets[0].id} in {Path(datei).name} nicht lesbar'
    themen: list[str] = []
    for name in namen:
        wert = werte.get(name)
        if (not isinstance(wert, (tuple, list)) or not wert
                or not all(isinstance(t, str) and t.startswith('/') for t in wert)):
            return None, f'{name} fehlt in {Path(datei).name} oder ist keine Themenliste'
        themen.extend(wert)
    return themen, None


def app_sendeliste(datei: Path = APP_DIENSTE) -> tuple[Optional[list[str]], Optional[str]]:
    """Sendeliste der App im app_modus raumfahrt: APP_SENDEN + RAUMFAHRT_SENDEN."""
    return _app_listen(datei, APP_SENDELISTEN)


def app_leseliste(datei: Path = APP_DIENSTE) -> tuple[Optional[list[str]], Optional[str]]:
    """Leseliste der App im app_modus raumfahrt: APP_LESEN + RAUMFAHRT_LESEN."""
    return _app_listen(datei, APP_LESELISTEN)


def glob_liste(wert) -> Optional[list[str]]:
    """Lies die Liste der App-Verbindung genau so, wie rosbridge sie liest.

    rosbridge_websocket.py (Humble 1.3.x): kein strip() des ganzen Werts,
    [1:-1], an Kommas teilen, je Eintrag strip() und strip("'"), leere
    Einträge weg. „[/a, /b]“ (app_dienste.launch.py, glob_liste) ergibt
    ['/a', '/b']. None heißt: Begrenzung nicht nachweisbar, nämlich wenn der
    Wert fehlt oder leer ist (bei rosbridge: unbegrenzt), nicht genau mit
    „[“ beginnt und mit „]“ endet, ein Eintrag nur aus '' besteht oder noch
    '"', Leerraum oder eckige Klammern enthält. Dann wendete rosbridge ein
    anderes Muster an, als hier geprüft würde: '["/a"]' gilt dort wörtlich
    mit Anführungszeichen (die App erreichte /a nie), ' [/a]' als '[/a'.
    """
    if not isinstance(wert, str) or not wert:
        return None
    if not (wert.startswith('[') and wert.endswith(']')):
        return None
    eintraege = []
    for roh in wert[1:-1].split(','):
        eintrag = roh.strip().strip("'")
        if not eintrag:
            if roh.strip():                    # nur Anführungszeichen: ''
                return None
            continue
        if ('"' in eintrag or '[' in eintrag or ']' in eintrag
                or any(zeichen.isspace() for zeichen in eintrag)):
            return None
        eintraege.append(eintrag)
    return eintraege


def platzhalter(eintraege: Sequence[str]) -> list[str]:
    """Einträge mit Platzhaltern (fnmatch: * ? [ ] und { } !)."""
    return [t for t in eintraege if any(z in GLOB_ZEICHEN for z in t)]


def _modus(b: dict, erwartet: Optional[bool], zeilen: list, gruende: list) -> Optional[bool]:
    knoten = list(b.get('knoten') or [])
    doppelt = sorted({k for k in knoten if k in RAUMFAHRT_KNOTEN and knoten.count(k) > 1})
    if doppelt:
        gruende.append('doppelt im Netz: ' + ', '.join(doppelt))
    basis, leser = ANTRIEB_KNOTEN in knoten, LESER_KNOTEN in knoten
    antrieb: Optional[bool] = None
    if basis and leser:
        gruende.append('Antrieb und Leser der Radsensoren laufen beide (zwei Leser am RS485)')
    elif basis:
        antrieb = True
    elif leser:
        antrieb = False
    else:
        gruende.append('weder Antrieb (base_hardware) noch Leser der Radsensoren laufen')
    zeilen.append('Antrieb laut Netz: ' + {
        True: 'mit Antrieb (base_hardware läuft)',
        False: 'ohne Antrieb (nur der Leser der Radsensoren läuft)',
        None: 'unklar'}[antrieb])
    if erwartet is not None and antrieb is not None and antrieb != erwartet:
        gruende.append(f'verlangt {"mit" if erwartet else "ohne"} Antrieb, es läuft '
                       f'{"mit" if antrieb else "ohne"} Antrieb')
    return antrieb


def _fremde_knoten(b: dict, mit_antrieb: bool, zeilen: list, gruende: list,
                   hinweise: list) -> None:
    """Knoten anderer Starts und rosapi (immer ein Grund), dazu die Erlaubnisliste.

    Erlaubt sind nur die Knoten der Raumfahrt (Basis, Kern, App-Dienste),
    ihre Nebenknoten und mitlesende Werkzeuge (ist_bekannter_knoten). Jeder
    andere Knoten könnte Ziele oder Fahrbefehle senden: mit Antrieb ein
    Grund, ohne Antrieb ein deutlicher Hinweis. So zeigt die Prüfung ohne
    Antrieb die echte Knotenliste, ohne zu sperren.
    """
    knoten = list(b.get('knoten') or [])
    fremd = sorted({k for k in knoten if k in KONFLIKT_KNOTEN and k not in RAUMFAHRT_KNOTEN})
    rosapi = sorted({k for k in knoten if k.startswith('rosapi')})
    zeilen.append('Fremde Starts im Netz: ' + (', '.join(fremd + rosapi) or 'keine'))
    if fremd:
        gruende.append('Knoten eines anderen Starts laufen im Netz: ' + ', '.join(fremd))
    if rosapi:
        gruende.append('rosapi läuft im Netz (über die App erreichbar): ' + ', '.join(rosapi))
    unbekannt = sorted({k for k in knoten if not ist_bekannter_knoten(k)
                        and k not in fremd and k not in rosapi})
    zeilen.append('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): '
                  + (', '.join(unbekannt) or 'keine'))
    if not unbekannt:
        return
    if mit_antrieb:
        gruende.append('unbekannte Knoten im Netz: ' + ', '.join(unbekannt) + ' – mit Antrieb '
                       'nur Knoten der Raumfahrt und mitlesende Werkzeuge (ein fremder Knoten '
                       'könnte Ziele oder Fahrbefehle senden)')
    else:
        hinweise.append('HINWEIS: unbekannte Knoten im Netz: ' + ', '.join(unbekannt) + ' – '
                        'ohne Antrieb nur ein Hinweis, mit Antrieb NICHT BEREIT. Gehören sie zur '
                        'Raumfahrt, in raumfahrt_pruefen.py (NEBENKNOTEN) aufnehmen; sonst den '
                        'fremden Start beenden.')


def _odometrie(b: dict, zeilen: list, gruende: list) -> None:
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    rate = int(b.get('odom_anzahl') or 0) / sekunden
    alter = b.get('odom_alter_s')
    zeilen.append(f'Odometrie /odom: {zahl(rate, 1)} je Sekunde, zuletzt {vor(alter)}')
    if alter is None or alter > ALTER_S or rate < MINDESTRATE_HZ:
        gruende.append('Odometrie /odom fehlt, ist zu selten oder zu alt')


def _hwt(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list) -> None:
    """HWT-Prüfung des Fahrtors (/fusion/hwt601/status_json, cmd_vel_mission_gate).

    Mit Antrieb: hwt_motion_ready true. Ohne Antrieb meldet das Fahrtor immer
    hwt_motion_ready false mit dem Grund readonly_preflight_no_motion
    (Hwt601FusionHealth.motion_failure); dort heißt bereit: Quellen gesund
    (sources_ready), genau dieser Grund, das Fahrtor rechnet ohne Antrieb und
    seit dem Start kein HOLD (mit Antrieb bliebe das Fahrtor danach bis zum
    Neustart zu; raumfahrt_kern.launch.py).
    """
    hwt, alter = b.get('hwt'), b.get('hwt_alter_s')
    if not isinstance(hwt, dict) or alter is None:
        zeilen.append(f'HWT-Prüfung ({HWT_STATUS}): meldet nichts')
        gruende.append('HWT-Prüfung des Fahrtors meldet nichts')
        return
    laut_tor = hwt.get('active_drive')
    modus = antrieb if antrieb is not None else (laut_tor if isinstance(laut_tor, bool) else None)
    grund = kurz(hwt.get('reason') or '?', 80)
    holds = [hwt.get('hwt_recovery_attempts'), hwt.get('wheel_recovery_attempts')]
    holds_lesbar = all(type(h) is int and h >= 0 for h in holds)
    hold_zahl = sum(holds) if holds_lesbar else 0
    hold_grund = None
    if modus is True:
        quellen = hwt.get('hwt_motion_ready') is True
        text = 'bereit' if quellen else 'NICHT bereit'
    elif modus is False:
        quellen = (hwt.get('sources_ready') is True and hwt.get('reason') == HWT_OHNE_ANTRIEB
                   and laut_tor is False)
        if not holds_lesbar:
            hold_grund = 'HWT-Prüfung: Zähler der HOLDs fehlen im Status des Fahrtors'
        elif hold_zahl:
            hold_grund = (f'HWT-Prüfung: seit dem Start {hold_zahl}-mal HOLD (Kreisel oder '
                          'Radsensoren unterbrochen) – mit Antrieb bliebe das Fahrtor bis zum '
                          'Neustart zu')
        text = ('bereit ohne Antrieb (Quellen gesund; ohne Antrieb gibt das Fahrtor nichts '
                'frei)' if quellen and hold_grund is None else
                'NICHT bereit ohne Antrieb (Quellen gesund: ' + ('ja' if quellen else 'nein')
                + (f', {hold_zahl}-mal HOLD' if hold_zahl else '') + ')')
    else:
        quellen = False
        text = 'unklar (Antrieb unbekannt)'
    zeilen.append(f'HWT-Prüfung: {text} ({grund}), zuletzt {vor(alter)}')
    if alter > ALTER_S:
        gruende.append('HWT-Prüfung zu alt')
    if not quellen:
        gruende.append(f'HWT-Prüfung nicht bereit ({grund}) – Kreisel-Nullpunkt oder '
                       'Radsensoren; Amadeus nicht bewegen')
    if hold_grund is not None:
        gruende.append(hold_grund)
    if isinstance(laut_tor, bool) and antrieb is not None and laut_tor != antrieb:
        gruende.append(f'HWT-Prüfung im Fahrtor rechnet {"mit" if laut_tor else "ohne"} '
                       f'Antrieb, im Netz läuft es {"mit" if antrieb else "ohne"}')


def _wiederfinden(b: dict, zeilen: list, gruende: list) -> None:
    bereit, alter = b.get('lok_bereit'), b.get('lok_bereit_alter_s')
    frisch = alter is not None and alter <= ALTER_S
    teil = ('bestätigt' if bereit is True and frisch else
            'nicht bestätigt' if bereit is not None else 'meldet nichts')
    status = b.get('lok_status')
    if isinstance(status, dict):
        teil += (f'; Wächter: {status.get("state")}, Initialisierung '
                 f'{status.get("global_initialization")}')
        warum = status.get('reasons')
        if bereit is not True and isinstance(warum, list) and warum:
            teil += f', zuerst: {kurz(warum[0], 100)}'
    zeilen.append(f'Wiederfinden ({WIEDERGEFUNDEN}): {teil}, zuletzt {vor(alter)}')
    if not (bereit is True and frisch):
        gruende.append(f'Wiederfinden nicht bestätigt ({WIEDERGEFUNDEN} nicht frisch true)')


def _position(b: dict, zeilen: list, gruende: list) -> None:
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    rate = int(b.get('pose_anzahl') or 0) / sekunden
    alter = b.get('pose_alter_s')
    zeilen.append(f'Position für die App (/robot_map_manager/robot_pose): {zahl(rate, 1)} je '
                  f'Sekunde, zuletzt {vor(alter)}')
    if alter is None or alter > POSE_ALTER_S:
        gruende.append('Position für die App fehlt oder ist alt')


def _bindungen(b: dict):
    """(Kartenspeicher-Bindung, Raumspeicher-Bindung, Texte, warum nicht)."""
    teile = []
    karte_b = raum_b = None
    for schluessel, alter_schluessel, dekodieren, name in (
            ('kartenstatus', 'kartenstatus_alter_s', decode_map_manager_binding, 'Kartenspeicher'),
            ('raumstatus', 'raumstatus_alter_s', decode_semantic_binding, 'Raumspeicher')):
        text, alter = b.get(schluessel), b.get(alter_schluessel)
        if text is None or alter is None:
            teile.append(f'{name} meldet nichts')
            continue
        bindung, fehler = dekodieren(text)
        if fehler:
            teile.append(f'{name}: {kurz(fehler, 100)}')
        elif alter > STATUS_ALTER_S:
            teile.append(f'{name}: Meldung zu alt ({zahl(alter, 1)} s)')
        elif name == 'Kartenspeicher':
            karte_b = bindung
        else:
            raum_b = bindung
    return karte_b, raum_b, teile


def _bindung(b: dict, zeilen: list, gruende: list) -> Optional[str]:
    """Karte und Räume gebunden? -> Fingerabdruck der gebundenen Karte oder None."""
    karte_b, raum_b, teile = _bindungen(b)
    if karte_b is not None and raum_b is not None and karte_b == raum_b:
        zeilen.append(f'Karte und Räume: gebunden (Fingerabdruck {karte_b.fingerprint[:12]}, '
                      'Kartenspeicher und Raumspeicher gleich)')
        karte = b.get('karte')
        if isinstance(karte, dict):
            abdruck = karte.get('fingerprint')
            if abdruck is None:
                gruende.append('Fingerabdruck der empfangenen Karte /map nicht berechenbar')
            elif abdruck != karte_b.fingerprint:
                gruende.append('die empfangene Karte /map ist nicht die gebundene Karte')
        return karte_b.fingerprint
    if karte_b is not None and raum_b is not None:
        teile.append('Kartenspeicher und Raumspeicher nennen verschiedene Karten')
    zeilen.append('Karte und Räume: NICHT gebunden (' + '; '.join(teile) + ')')
    gruende.append('Karte und Räume nicht gebunden')
    return None


def bindung_anstossen_noetig(b: dict) -> bool:
    """True, wenn nur die Bindung des Raumspeichers an die Karte fehlt.

    Der Kartenspeicher meldet frisch genau eine Karte; der Raumspeicher meldet
    frisch, ist aber nicht an sie gebunden (z. B. map_unconfirmed). Dann hilft
    eine Anfrage „list“ an den Kartenspeicher (wie die App beim Öffnen).
    """
    karte_b, raum_b, _ = _bindungen(b)
    if karte_b is None or (raum_b is not None and raum_b == karte_b):
        return False
    text, alter = b.get('raumstatus'), b.get('raumstatus_alter_s')
    if text is None or alter is None or alter > STATUS_ALTER_S:
        return False
    try:
        status = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return False
    return isinstance(status, dict) and isinstance(status.get('semantic_map'), dict)


def _startplatz(b: dict, zeilen: list, gruende: list) -> None:
    """Freiraum am Startplatz auf der Karte (Lage nur gerechnet, nie ausgegeben)."""
    karte, lage = b.get('karte'), b.get('lage')
    if not (isinstance(lage, (tuple, list)) and len(lage) == 3):
        zeilen.append('Startplatz: keine Position (/robot_map_manager/robot_pose)')
        gruende.append('Freiraum am Startplatz nicht prüfbar (keine Position)')
        return
    rahmen = lage[0]
    try:
        x, y = float(lage[1]), float(lage[2])
    except (TypeError, ValueError):
        x = y = math.nan
    if rahmen != 'map' or not (math.isfinite(x) and math.isfinite(y)):
        zeilen.append('Startplatz: Position nicht im Rahmen map oder ungültig')
        gruende.append('Freiraum am Startplatz nicht prüfbar (Position nicht im Rahmen map)')
        return
    if not isinstance(karte, dict):
        zeilen.append('Startplatz: keine Karte /map')
        gruende.append('Freiraum am Startplatz nicht prüfbar (keine Karte /map)')
        return
    frei = freiraum_m(karte, x, y)
    if frei is None:
        zeilen.append('Startplatz: außerhalb der Karte /map')
        gruende.append('der Startplatz liegt außerhalb der Karte /map')
        return
    genug = freiraum_genug(frei)
    zeilen.append(f'Startplatz: Freiraum auf der Karte {zahl(frei)} m – '
                  + ('genug' if genug else 'zu eng'))
    if not genug:
        gruende.append(f'Startplatz zu eng (Freiraum {zahl(frei)} m auf der Karte, mindestens '
                       f'{zahl(FREIRAUM_M)} m) – beim Drehen kann Amadeus festsitzen; Start '
                       'beenden, Amadeus freier stellen, neu starten')


def _notaus(b: dict, zeilen: list, gruende: list) -> None:
    endpunkte = b.get('endpunkte') or {}
    sender, empfaenger = endpunkte.get(NOTAUS, ([], []))
    _, anfrage_empfaenger = endpunkte.get(NOTAUS_ANFORDERUNG, ([], []))
    wert, alter = b.get('estop'), b.get('estop_alter_s')
    zustand = 'AKTIV (Halt)' if wert is True else ('frei' if wert is False else 'unbekannt')
    zeilen.append(f'NOT-AUS ({NOTAUS}): {zustand}, zuletzt {vor(alter)}; Sender '
                  f'{liste(sorted(sender))}; Empfänger {liste(sorted(set(empfaenger)))}; '
                  f'Anforderung der App an {liste(sorted(set(anfrage_empfaenger)))}')
    if wert is None or alter is None or alter > ALTER_S:
        gruende.append('NOT-AUS-Zustand fehlt oder ist alt (safety_monitor?)')
    elif wert:
        gruende.append('NOT-AUS aktiv')
    if sorted(sender) != ['safety_monitor']:
        gruende.append('den NOT-AUS sollte genau safety_monitor senden, senden: '
                       + liste(sorted(sender)))
    for name in ('cmd_vel_mission_gate', 'mission_manager'):
        if name not in empfaenger:
            gruende.append(f'{name} empfängt den NOT-AUS nicht')
    if 'safety_monitor' not in anfrage_empfaenger:
        gruende.append('safety_monitor empfängt die NOT-AUS-Anforderung der App nicht')


def _quellen(b: dict, zeilen: list, gruende: list) -> None:
    """Genau ein Absender je Status- und Sensorthema (wie beim NOT-AUS); auch Werkzeuge zählen."""
    endpunkte = b.get('endpunkte') or {}
    falsch = []
    for thema, soll in STATUS_QUELLEN.items():
        sender = sorted(endpunkte.get(thema, ([], []))[0])
        if sender != [soll]:
            falsch.append(thema)
            gruende.append(f'{thema} sollte genau {soll} senden, senden: {liste(sender)}')
    zeilen.append(f'Absender der {len(STATUS_QUELLEN)} Status- und Sensorthemen (/map, '
                  '/scan_normiert, /odom, Wiederfinden, Position, Karten- und Raumspeicher, '
                  'HWT-Prüfung, Missionsstatus): '
                  + ('je genau der vorgesehene' if not falsch else 'FALSCH bei '
                     + ', '.join(falsch)))


def _app(b: dict, zeilen: list, gruende: list) -> None:
    knoten = list(b.get('knoten') or [])
    if APP_KNOTEN not in knoten:
        zeilen.append('Verbindung zur App: läuft nicht')
        gruende.append('Verbindung zur App läuft nicht (der NOT-AUS der App wirkt nicht)')
        return
    p = b.get('app_parameter') or {}
    senden = glob_liste(p.get('topics_pub_glob'))
    lesen = glob_liste(p.get('topics_sub_glob'))
    alt = [] if p.get('topics_glob') == '' else glob_liste(p.get('topics_glob'))
    dienste = glob_liste(p.get('services_glob'))
    aktionen = glob_liste(p.get('actions_glob'))
    if senden is None or lesen is None or alt is None or dienste is None or aktionen is None:
        zeilen.append('Verbindung zur App: läuft, Begrenzung nicht lesbar oder offen')
        gruende.append('Begrenzung der App-Verbindung nicht nachweisbar (topics_pub_glob, '
                       'topics_sub_glob, topics_glob, services_glob, actions_glob)')
        return
    # rosbridge vereinigt topics_glob mit beiden Listen
    senden, lesen = senden + alt, lesen + alt
    platz = sorted(set(platzhalter(senden + lesen + dienste + aktionen)))
    fahren = [t for t in senden if t.startswith(FAHRBEFEHL_PRAEFIX) or t == '/joy']
    aktionen = [a for a in aktionen if a != APP_KEINE_AKTION]
    genau = []
    for art, ist, schluessel in (('senden', senden, 'app_soll'),
                                 ('lesen', lesen, 'app_soll_lesen')):
        soll, soll_fehler = b.get(schluessel) or (None, 'nicht gelesen')
        wort = 'Sendeliste' if art == 'senden' else 'Leseliste'
        if soll is None:
            gruende.append(f'{wort} der App nicht prüfbar (app_dienste.launch.py: '
                           f'{kurz(soll_fehler, 80)})')
            continue
        fehlt = [t for t in soll if t not in ist]
        extra = sorted({t for t in ist if t not in soll})
        doppelt = sorted({t for t in ist if ist.count(t) > 1})
        if fehlt:
            folge = (' – ohne /safety/estop ist der NOT-AUS der App nicht bedienbar'
                     if any(t in fehlt for t in APP_MUSS_LESEN) else ' (app_modus raumfahrt?)')
            gruende.append(f'die App darf nicht {art}: ' + ', '.join(fehlt) + folge)
        if extra:
            gruende.append(f'die App darf mehr {art} als vorgesehen: ' + ', '.join(extra))
        if doppelt:
            gruende.append(f'{wort} der App nennt Themen doppelt: ' + ', '.join(doppelt))
        if sorted(ist) == sorted(soll):
            genau.append(('sendet' if art == 'senden' else 'liest')
                         + f' genau die {len(soll)} vorgesehenen Themen')
    zeilen.append('Verbindung zur App: läuft, begrenzt; '
                  + (', '.join(genau) + ' (mit NOT-AUS und Raumauftrag)' if len(genau) == 2
                     else 'Listen NICHT wie vorgesehen')
                  + ('' if dienste or aktionen else '; keine Dienste, keine Aktionen'))
    if platz:
        gruende.append('Platzhalter in der App-Verbindung: ' + ', '.join(platz))
    if fahren:
        gruende.append('die App-Verbindung lässt Fahrbefehle durch: ' + ', '.join(fahren))
    if dienste:
        gruende.append('die App darf Dienste rufen: ' + ', '.join(dienste))
    if aktionen:
        gruende.append('die App darf Aktionen senden: ' + ', '.join(aktionen))


def _monitor(b: dict, zeilen: list, gruende: list) -> tuple[list, int]:
    """Lebenszyklus und Einstellung des Kollisionsmonitors -> (Haltebereich, Grenze).

    Gezählt wird später mit dem Haltebereich, den der Monitor wirklich nutzt.
    """
    zustand = (b.get('lebenszyklus') or {}).get(MONITOR)
    polygon, grenze = list(HALTEBEREICH), HALT_AB_MEHR_ALS
    teile = [f'Zustand {zustand or "keine Antwort"}']
    if zustand != 'active':
        gruende.append(f'Kollisionsmonitor nicht aktiv ({zustand or "keine Antwort"})')
    p = b.get('monitor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Kollisionsmonitor: ' + ', '.join(teile) + ', Einstellung nicht lesbar')
        gruende.append('Einstellung des Kollisionsmonitors nicht lesbar')
        return polygon, grenze
    abweichung = []
    quellen = p.get('observation_sources')
    teile.append('Quellen ' + (', '.join(quellen) if isinstance(quellen, list) else '?'))
    if quellen != MONITOR_QUELLEN:
        abweichung.append('Kollisionsmonitor hört nicht genau auf den Laser '
                          f'(observation_sources {quellen})')
    if p.get('laser.topic') != MONITOR_LASERTHEMA:
        abweichung.append(f'Laserquelle des Kollisionsmonitors ist {p.get("laser.topic")} '
                          f'statt {MONITOR_LASERTHEMA}')
    for name, soll in MONITOR_SOLL.items():
        if p.get(name) != soll:
            abweichung.append(f'Kollisionsmonitor: {name} {kurz(p.get(name), 60)} statt '
                              f'{kurz(soll, 60)}')
    live = polygon_aus_parameter(p.get('StopVorne.points'))
    if live is None:
        abweichung.append('Haltebereich StopVorne nicht lesbar')
    elif len(live) != len(HALTEBEREICH) or any(
            abs(a - c) > 1e-6 or abs(bb - d) > 1e-6
            for (a, bb), (c, d) in zip(live, HALTEBEREICH)):
        abweichung.append('Haltebereich StopVorne weicht von kollisionsmonitor_raumfahrt.yaml ab')
        polygon = live
    max_punkte = p.get('StopVorne.max_points')
    if isinstance(max_punkte, int) and not isinstance(max_punkte, bool):
        grenze = max_punkte
        if max_punkte != HALT_AB_MEHR_ALS:
            abweichung.append(f'StopVorne.max_points {max_punkte} statt {HALT_AB_MEHR_ALS}')
    else:
        abweichung.append('StopVorne.max_points nicht lesbar')
    # Schalter: einzeln abgefragt; fehlt der Schlüssel, kam keine Antwort.
    schalter = b.get('monitor_schalter') or {}
    an, ohne = [], []
    for name, soll in MONITOR_SCHALTER.items():
        if name not in schalter:
            abweichung.append(f'Kollisionsmonitor: {name} nicht lesbar (keine Antwort)')
        elif schalter[name] is NICHT_DEKLARIERT:
            ohne.append(name)
        elif schalter[name] is soll:
            an.append(name)
        else:
            wert = schalter[name]
            text = (str(wert).lower() if isinstance(wert, bool) else
                    'nicht lesbar' if wert is None else f'„{kurz(wert, 40)}“')
            abweichung.append(
                f'Kollisionsmonitor: {name} {text} statt true – '
                + ('der Haltebereich hält nichts an' if name.startswith('StopVorne') else
                   'der Laser zählt nicht, nichts hält an'))
    if not abweichung:
        teile.append('Haltebereich wie vorgesehen, hält an (StopVorne), Kette cmd_vel_smoothed '
                     '-> cmd_vel')
        if an:
            teile.append('eingeschaltet: ' + ', '.join(an))
    zeilen.append('Kollisionsmonitor: ' + ', '.join(teile))
    if ohne:
        zeilen.append('Kollisionsmonitor: ' + ', '.join(ohne) + ' nicht deklariert (älteres Nav2 '
                      'ohne diesen Schalter: lässt sich nicht abschalten, gilt als an)')
    gruende.extend(abweichung)
    return polygon, grenze


def _erster_wert(p, name) -> Optional[float]:
    """Erster Eintrag einer Zahlenliste aus get_parameters (x-Richtung), sonst None."""
    werte = p.get(name) if isinstance(p, dict) else None
    erstes = werte[0] if isinstance(werte, list) and werte else None
    if isinstance(erstes, bool) or not isinstance(erstes, (int, float)) \
            or not math.isfinite(erstes):
        return None
    return float(erstes)


def _tempo(b: dict, zeilen: list, gruende: list) -> None:
    """Tempo des velocity_smoother (zur Laufzeit änderbar) gegen Haltebereich und Produkt."""
    p = b.get('glaetter_parameter')
    vorwaerts, rueckwaerts = _erster_wert(p, 'max_velocity'), _erster_wert(p, 'min_velocity')
    if vorwaerts is None or rueckwaerts is None:
        zeilen.append(f'Tempo ({GLAETTER}): nicht lesbar')
        gruende.append(f'Tempo des {GLAETTER} nicht lesbar (max_velocity, min_velocity)')
        return
    zeilen.append(f'Tempo ({GLAETTER}): vorwärts höchstens {zahl(vorwaerts)} m/s, '
                  + ('rückwärts nie' if rueckwaerts >= 0.0
                     else f'rückwärts bis {zahl(-rueckwaerts)} m/s')
                  + f' (StopVorne ist für höchstens {zahl(HALT_TEMPO_MPS)} m/s bemessen)')
    if vorwaerts > HALT_TEMPO_MPS + 1e-9:
        gruende.append(f'{GLAETTER} fährt bis {zahl(vorwaerts)} m/s vorwärts; StopVorne (0,12 m '
                       f'tief) ist für höchstens {zahl(HALT_TEMPO_MPS)} m/s bemessen '
                       '(kollisionsmonitor_raumfahrt.yaml)')
    soll, fehler = b.get('glaetter_soll') or (None, 'nicht gelesen')
    if soll is None:
        gruende.append(f'Rückwärtsgrenze des Produkts nicht lesbar ({kurz(fehler, 80)})')
    elif rueckwaerts < soll - 1e-9:
        gruende.append(f'{GLAETTER} erlaubt rückwärts bis {zahl(-rueckwaerts)} m/s, das Produkt '
                       + ('nie (min_velocity 0)' if soll >= 0.0
                          else f'höchstens {zahl(-soll)} m/s')
                       + ' – hinten hält nichts an')


def _laser(b: dict, polygon, grenze: int, zeilen: list, gruende: list) -> None:
    """Laserpunkte im Haltebereich, in der eigenen Kontur und im Drehbereich."""
    scan, alter = b.get('scan'), b.get('scan_alter_s')
    if not isinstance(scan, dict) or alter is None:
        zeilen.append('Laserpunkte im Haltebereich: kein Scan /scan_normiert (auch eigene Kontur '
                      'und Drehbereich nicht prüfbar)')
        gruende.append('kein Laserscan /scan_normiert')
        return
    if alter > ALTER_S:
        gruende.append(f'Laserscan zu alt ({zahl(alter)} s)')
    laser_tf = b.get('laser_tf')
    if laser_tf is None:
        fehler = b.get('laser_tf_fehler') or 'keine'
        zeilen.append(f'Laserpunkte im Haltebereich: keine Montagepose base_link -> '
                      f'{scan.get("rahmen") or "?"} ({kurz(fehler, 80)})')
        gruende.append('Montagepose des Lasers (TF) fehlt')
        return
    # Live-Pose gegen die gemessene Montage (nur Abweichungen ausgeben)
    if scan.get('rahmen') != LASER_RAHMEN:
        gruende.append(f'Laserscan im Rahmen {kurz(scan.get("rahmen"), 40)} statt '
                       f'{LASER_RAHMEN} (Montagepose nicht prüfbar)')
    abstand, winkel = montage_abweichung(laser_tf)
    gut = abstand <= MONTAGE_TOLERANZ_M + 1e-9 and winkel <= MONTAGE_TOLERANZ_GRAD + 1e-9
    abweichung = (f'{zahl(abstand * 100.0, 1)} cm, {zahl(winkel, 1)} Grad'
                  if math.isfinite(abstand) else 'nicht lesbar')
    zeilen.append(f'Montagepose des Lasers (base_link -> {LASER_RAHMEN}): '
                  + ('wie gemessen' if gut else 'ANDERS als gemessen')
                  + f' (Abweichung {abweichung}; erlaubt {zahl(MONTAGE_TOLERANZ_M * 100.0, 0)} '
                  f'cm, {zahl(MONTAGE_TOLERANZ_GRAD, 0)} Grad)')
    if not gut:
        gruende.append(f'Montagepose des Lasers weicht von der gemessenen ab ({abweichung}; '
                       'stl27l.launch.py) – der Kollisionsmonitor sähe Hindernisse an der falschen '
                       'Stelle. Start beenden (genau ein SIGINT) und ohne Zusatzargumente neu '
                       'starten')
    anzahl = punkte_im_haltebereich(scan, laser_tf, polygon)
    zeilen.append(f'Laserpunkte im Haltebereich: {anzahl} (der Monitor hält ab {grenze + 1})')
    if anzahl > grenze:
        gruende.append(f'{anzahl} Laserpunkte im Haltebereich – der Kollisionsmonitor hält '
                       'Amadeus an (vorne steht etwas zu nah)')
    kontur, fehler = b.get('fussabdruck') or (None, 'nicht gelesen')
    if kontur is None:
        zeilen.append(f'Eigene Kontur: nicht lesbar ({kurz(fehler, 80)})')
        gruende.append(f'eigene Kontur (footprint aus nav2_params_real.yaml) nicht lesbar '
                       f'({kurz(fehler, 80)})')
    ring = drehring_m(polygon)
    eigen, dreh = laser_naehe(scan, laser_tf, kontur or [], ring)
    if kontur is not None:
        zeilen.append(f'Laserpunkte in der eigenen Kontur (footprint mit Polsterung): {eigen} '
                      f'(höchstens {EIGEN_HOECHSTENS})')
        if eigen > EIGEN_HOECHSTENS:
            gruende.append(f'Amadeus sieht sich selbst: {eigen} Punkte in der eigenen Kontur – '
                           'die lokale Kostenkarte löscht darunter nichts '
                           '(footprint_clearing_enabled False), Amadeus käme nicht los; Arm, '
                           'Halter und Kabel prüfen')
    zeilen.append(f'Laserpunkte im Drehbereich (bis {zahl(ring)} m um base_link, ohne eigene '
                  f'Kontur und Mastsektor): {dreh}')
    if dreh:
        gruende.append(f'{dreh} Laserpunkte im Drehbereich (bis {zahl(ring)} m um base_link) – '
                       'beim Drehen auf der Stelle hielte der Kollisionsmonitor an: Startplatz '
                       'zu eng (Start beenden, Amadeus freier stellen) oder Amadeus sieht sich '
                       'selbst')


def _fahrbefehle(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list) -> None:
    endpunkte = b.get('endpunkte') or {}
    sender, empfaenger = endpunkte.get('/cmd_vel', ([], []))
    echt = sorted(e for e in empfaenger if not ist_beobachter(e))
    zeilen.append(f'Fahrbefehle /cmd_vel: Sender {liste(sorted(sender))}; Empfänger '
                  f'{liste(echt)}')
    kette_gut = True
    if antrieb is not None and echt != ([ANTRIEB_KNOTEN] if antrieb else []):
        kette_gut = False
        gruende.append('/cmd_vel sollte ' + ('genau base_hardware' if antrieb else 'niemand')
                       + ' empfangen, empfangen: ' + liste(echt))
    elif antrieb is None and echt not in ([], [ANTRIEB_KNOTEN]):
        kette_gut = False
        gruende.append('/cmd_vel empfangen: ' + liste(echt))
    for thema in sorted(set(endpunkte) | set(ERWARTETE_SENDER)):
        if not thema.startswith(FAHRBEFEHL_PRAEFIX):
            continue
        s, e = endpunkte.get(thema, ([], []))
        s = sorted(s)
        if thema in ERWARTETE_SENDER:
            if s != sorted(ERWARTETE_SENDER[thema]):
                kette_gut = False
                gruende.append(f'{thema} sollte genau {ERWARTETE_SENDER[thema][0]} senden, '
                               f'senden: {liste(s)}')
        else:
            fremd = [x for x in s if x not in ERLAUBTE_SENDER.get(thema, ())]
            if fremd:
                kette_gut = False
                gruende.append(f'fremder Sender auf {thema}: ' + ', '.join(fremd))
        if thema in ERWARTETE_EMPFAENGER:
            hoert = sorted(x for x in e if not ist_beobachter(x))
            if hoert != sorted(ERWARTETE_EMPFAENGER[thema]):
                kette_gut = False
                gruende.append(f'{thema} sollte genau {ERWARTETE_EMPFAENGER[thema][0]} '
                               f'empfangen, empfangen: {liste(hoert)}')
        if thema in KEIN_EMPFAENGER:
            hoert = sorted(x for x in e if not ist_beobachter(x))
            if hoert:
                kette_gut = False
                gruende.append(f'{thema} sollte niemand empfangen, empfangen: ' + ', '.join(hoert))
    if kette_gut and antrieb is not None:
        zeilen.append('Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                      'collision_monitor -> ' + ('base_hardware' if antrieb else 'niemand'))


def _tor(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list) -> None:
    p = b.get('tor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Fahrtor: Einstellung nicht lesbar')
        gruende.append('Einstellung des Fahrtors (cmd_vel_mission_gate) nicht lesbar')
        return
    soll = dict(TOR_SOLL)
    if antrieb is not None:
        soll['hwt601_active_drive'] = antrieb

    def text(wert):
        return str(wert).lower() if isinstance(wert, bool) else str(wert)
    abweichend = [f'{name} {text(p.get(name))} statt {text(wert)}' for name, wert in soll.items()
                  if p.get(name) is not wert]
    zeilen.append('Fahrtor: Raumfahrt ohne Nahbereichssensoren '
                  + ('an' if p.get('room_motion_without_near_field') is True else 'AUS')
                  + ', Wiederfinden Pflicht '
                  + ('ja' if p.get('require_localization') is True else 'NEIN')
                  + ', Antrieb laut Fahrtor '
                  + ('ja' if p.get('hwt601_active_drive') is True else 'nein'))
    if abweichend:
        gruende.append('Fahrtor anders eingestellt als für die Raumfahrt: '
                       + ', '.join(abweichend))


def _nav2(b: dict, zeilen: list, gruende: list) -> None:
    zustaende = b.get('lebenszyklus') or {}
    nicht = [f'{k} ({zustaende.get(k) or "keine Antwort"})' for k in NAV2_KNOTEN
             if zustaende.get(k) != 'active']
    zeilen.append('Nav2: ' + ('aktiv (' + ', '.join(NAV2_KNOTEN) + ')' if not nicht else
                              'nicht aktiv: ' + ', '.join(nicht)))
    if nicht:
        gruende.append('Nav2 nicht vollständig aktiv: ' + ', '.join(nicht))


def _mission(b: dict, gebunden: Optional[str], zeilen: list, gruende: list) -> None:
    m, alter = b.get('mission'), b.get('mission_alter_s')
    if not isinstance(m, dict) or alter is None:
        zeilen.append(f'Mission ({MISSIONSSTATUS}): meldet nichts')
        gruende.append('mission_manager meldet nichts')
        return
    zeilen.append(f'Mission: {m.get("state")} / {m.get("phase")} – {kurz(m.get("message"), 120)}')
    if alter > ALTER_S:
        gruende.append(f'Missionsstatus zu alt ({zahl(alter, 1)} s)')
    if m.get('go_to_room_execution') != GO_TO_ROOM_ECHT:
        gruende.append('mission_manager führt Raumfahrten nur simuliert aus '
                       f'(go_to_room_execution {m.get("go_to_room_execution")})')
    sem = m.get('semantic_map') if isinstance(m.get('semantic_map'), dict) else {}
    if sem.get('available') is not True:
        zeilen.append('Raumkarte im mission_manager: keine')
        gruende.append('mission_manager hat keine gültige Raumkarte '
                       f'({kurz(sem.get("error") or "?", 100)})')
    elif gebunden is not None and sem.get('map_fingerprint') != gebunden:
        zeilen.append('Raumkarte im mission_manager: eine andere Karte')
        gruende.append('mission_manager kennt eine andere Karte als Karten- und Raumspeicher')
    elif gebunden is not None:
        zeilen.append('Raumkarte im mission_manager: die gebundene Karte')
    if m.get('state') == 'running':
        zeilen.append('Hinweis: Gerade läuft eine Mission.')


def bewerte_zustand(b: dict, erwartet: Optional[bool] = None) -> tuple[bool, list[str]]:
    """Beobachtung -> (bereit, Zeilen ohne Koordinaten); letzte Zeile BEREIT/NICHT BEREIT.

    ``b`` (aus beobachte): sekunden, knoten, odom_anzahl/odom_alter_s, hwt/
    hwt_alter_s, lok_bereit/lok_bereit_alter_s, lok_status, pose_anzahl/
    pose_alter_s, lage (Rahmen, x, y; nur gerechnet), kartenstatus/raumstatus
    (JSON-Text) mit *_alter_s, karte (breite, hoehe, raster, ursprung, daten,
    fingerprint), estop/estop_alter_s, endpunkte {Thema: (Sender,
    Empfänger)}, lebenszyklus {Knoten: Zustand}, monitor_parameter,
    monitor_schalter ({Name: Wert oder NICHT_DEKLARIERT}; fehlt ein Name,
    kam keine Antwort), glaetter_parameter, glaetter_soll (min_velocity des
    Produkts, Fehler), tor_parameter, app_parameter, app_soll und
    app_soll_lesen (Themen, Fehler), fussabdruck (Polygon, Fehler),
    scan/scan_alter_s, laser_tf/laser_tf_fehler, mission/mission_alter_s.
    ``erwartet``: True/False verlangt den Modus, None nimmt den aus dem Netz.
    Hinweise (unbekannte Knoten ohne Antrieb) stehen vor der letzten Zeile.
    """
    zeilen = [f'Zustand Raumfahrt ({zahl(float(b.get("sekunden") or 0.0), 1)} s beobachtet)']
    gruende: list[str] = []
    hinweise: list[str] = []
    antrieb = _modus(b, erwartet, zeilen, gruende)
    # Mit Antrieb (verlangt oder laut Netz) sperrt jeder unbekannte Knoten.
    _fremde_knoten(b, erwartet is True or antrieb is True, zeilen, gruende, hinweise)
    _odometrie(b, zeilen, gruende)
    _hwt(b, antrieb, zeilen, gruende)
    _wiederfinden(b, zeilen, gruende)
    _position(b, zeilen, gruende)
    gebunden = _bindung(b, zeilen, gruende)
    raum_zeilen, raum_gruende, _ = raeume_pruefen(b.get('raumstatus'), b.get('karte'))
    zeilen.extend(raum_zeilen)
    gruende.extend(raum_gruende)
    _startplatz(b, zeilen, gruende)
    _notaus(b, zeilen, gruende)
    _quellen(b, zeilen, gruende)
    _app(b, zeilen, gruende)
    polygon, grenze = _monitor(b, zeilen, gruende)
    _tempo(b, zeilen, gruende)
    _laser(b, polygon, grenze, zeilen, gruende)
    _fahrbefehle(b, antrieb, zeilen, gruende)
    _tor(b, antrieb, zeilen, gruende)
    _nav2(b, zeilen, gruende)
    _mission(b, gebunden, zeilen, gruende)
    zeilen.extend(hinweise)
    if gruende:
        zeilen.append('NICHT BEREIT: ' + '; '.join(gruende))
        return False, zeilen
    if antrieb:
        zeilen.append('Mit Antrieb: Raumauftrag nur mit der festgehaltenen Freigabe des Auftrags '
                      '(docs/handkartierung/AUFTRAG.md); NOT-AUS der App bereit.')
    zeilen.append('BEREIT (mit Antrieb)' if antrieb else 'BEREIT (ohne Antrieb)')
    return True, zeilen


# ---------------------------------------------------------------------------
#  ROS-Teil
# ---------------------------------------------------------------------------

def _gier(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def karte_aus_nachricht(nachricht) -> dict:
    """nav_msgs/OccupancyGrid -> Karte für freiraum_m, mit Fingerabdruck.

    Fingerabdruck wie der Kartenspeicher (amadeus_map_identity, wie
    karte_ansehen_probe.py); None, wenn er nicht berechenbar ist.
    """
    info = nachricht.info
    o = info.origin
    karte = {'breite': int(info.width), 'hoehe': int(info.height),
             'raster': float(info.resolution),
             'ursprung': (float(o.position.x), float(o.position.y), _gier(o.orientation)),
             'daten': nachricht.data, 'rahmen': str(nachricht.header.frame_id),
             'fingerprint': None}
    try:
        from amadeus_map_identity import compact_occupancy_cells, map_snapshot_fingerprint
        daten = nachricht.data
        roh = (bytes(daten.tobytes()) if hasattr(daten, 'tobytes')
               else bytes(int(v) & 0xff for v in daten))
        kompakt = compact_occupancy_cells(cells=roh, cell_count=karte['breite'] * karte['hoehe'])
        karte['fingerprint'] = map_snapshot_fingerprint(
            width=karte['breite'], height=karte['hoehe'], resolution=float(info.resolution),
            frame_id=nachricht.header.frame_id,
            origin=(float(o.position.x), float(o.position.y), float(o.position.z),
                    float(o.orientation.x), float(o.orientation.y), float(o.orientation.z),
                    float(o.orientation.w)),
            compact_cells=kompakt)
    except (ImportError, ValueError, TypeError, AttributeError, OverflowError):
        pass                                       # ohne Fingerabdruck: nicht bereit
    return karte


def _parameterwert(wert):
    """rcl_interfaces/ParameterValue -> Python (None = nicht gesetzt)."""
    art = int(wert.type)
    if art == 1:
        return bool(wert.bool_value)
    if art == 2:
        return int(wert.integer_value)
    if art == 3:
        return float(wert.double_value)
    if art == 4:
        return str(wert.string_value)
    if art == 6:
        return [bool(v) for v in wert.bool_array_value]
    if art == 7:
        return [int(v) for v in wert.integer_array_value]
    if art == 8:
        return [float(v) for v in wert.double_array_value]
    if art == 9:
        return [str(v) for v in wert.string_array_value]
    return None


def _parameter(namen: Sequence[str], antwort) -> Optional[dict]:
    """Antwort von get_parameters -> {Name: Wert}; None, wenn sie nicht vollständig ist.

    rclcpp antwortet leer, sobald ein Name nicht deklariert ist (fail closed).
    """
    if antwort is None or len(antwort.values) != len(namen):
        return None
    return {name: _parameterwert(wert) for name, wert in zip(namen, antwort.values)}


def _schalter(antwort):
    """Antwort von get_parameters für genau einen Namen -> Wert.

    Leere Antwort: der Name ist nicht deklariert (NICHT_DEKLARIERT); mehr
    als ein Wert: None (nicht lesbar).
    """
    if len(antwort.values) == 0:
        return NICHT_DEKLARIERT
    return _parameterwert(antwort.values[0]) if len(antwort.values) == 1 else None


def schalter_auswerten(antworten: dict, deklariert) -> dict:
    """Antworten von get_parameters je Schalter -> {Name: Wert, NICHT_DEKLARIERT oder None}.

    Leer antwortet rclcpp, wenn der Name nicht deklariert ist, aber auch,
    wenn er deklariert ist und keinen Wert hat. NICHT_DEKLARIERT gilt deshalb
    nur, wenn list_parameters den Namen nicht kennt (``deklariert``: die
    gelisteten Namen, None ohne Antwort); sonst None (nicht lesbar). Ein
    Name ohne Antwort fehlt in ``antworten`` und im Ergebnis.
    """
    werte = {}
    for name, antwort in antworten.items():
        wert = _schalter(antwort)
        if wert is NICHT_DEKLARIERT and (deklariert is None or name in deklariert):
            wert = None
        werte[name] = wert
    return werte


def _dienste(rclpy, knoten, anfragen: dict, frist_s: float) -> dict:
    """Dienste gleichzeitig anfragen.

    ``anfragen``: {Schlüssel: (Typ, Name, Anfrage)} -> {Schlüssel: Antwort}; wer bis
    zur Frist nicht antwortet, fehlt im Ergebnis.
    """
    ende = time.monotonic() + frist_s
    kunden = {k: knoten.create_client(typ, name) for k, (typ, name, _) in anfragen.items()}
    zukunft = {}
    try:
        while time.monotonic() < ende:
            for k, kunde in kunden.items():
                if k not in zukunft and kunde.service_is_ready():
                    zukunft[k] = kunde.call_async(anfragen[k][2])
            if len(zukunft) == len(kunden) and all(z.done() for z in zukunft.values()):
                break
            rclpy.spin_once(knoten, timeout_sec=0.05)
        return {k: z.result() for k, z in zukunft.items()
                if z.done() and z.exception() is None and z.result() is not None}
    finally:
        for kunde in kunden.values():
            knoten.destroy_client(kunde)


def graph_kennenlernen(sekunden: float) -> dict:
    """Den Graphen der Domäne kennenlernen, bevor die Raumfahrt startet (nur lesen)."""
    import rclpy

    rclpy.init()
    knoten = rclpy.create_node(f'{EIGENER_KNOTEN}vor_start_{uuid.uuid4().hex[:6]}')
    try:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        eigen = knoten.get_name()

        def namen(infos):
            return [i.node_name for i in infos if i.node_name != eigen]
        themen = {name for name, _ in knoten.get_topic_names_and_types()}
        pruefen_themen = ({t for t in themen if t.startswith(FAHRBEFEHL_PRAEFIX)}
                          | {'/cmd_vel'} | set(SENDEVERBOT_VOR_START))
        endpunkte = {t: (namen(knoten.get_publishers_info_by_topic(t)),
                         namen(knoten.get_subscriptions_info_by_topic(t)))
                     for t in sorted(pruefen_themen)}
        return {'endpunkte': endpunkte,
                'knoten': [n for n in knoten.get_node_names() if n != eigen]}
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


def beobachte(sammeln_s: float, anstossen: bool = True) -> dict:
    """Ein ROS-Knoten sammelt alles für bewerte_zustand.

    Die Lage von Amadeus (/robot_map_manager/robot_pose) wird nur im Speicher
    gehalten, um den Freiraum am Startplatz zu rechnen, nie ausgegeben; Karte
    und Scan dienen nur zum Messen von Freiraum und Laserpunkten. Fehlt die
    Bindung des Raumspeichers (bindung_anstossen_noetig) und ist ``anstossen``
    gesetzt, geht GENAU EINMAL „list“ an den Kartenspeicher (einzige
    schreibende Handlung); danach wird noch einmal gesammelt. Zeilen dazu
    stehen unter ``vorab``.
    """
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from lifecycle_msgs.srv import GetState
    from nav_msgs.msg import OccupancyGrid, Odometry
    from rcl_interfaces.srv import GetParameters, ListParameters
    from rclpy.qos import (DurabilityPolicy, QoSProfile, ReliabilityPolicy,
                           qos_profile_sensor_data)
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Bool, String
    import tf2_ros

    rclpy.init()
    knoten = rclpy.create_node(f'{EIGENER_KNOTEN}{uuid.uuid4().hex[:8]}')
    letzte: dict = {}
    zaehler = {'odom': 0, 'pose': 0}
    antworten_liste: dict = {}
    try:
        fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        normal = QoSProfile(depth=10)
        puffer = tf2_ros.Buffer()
        tf2_ros.TransformListener(puffer, knoten)   # hängt am Knoten (wie kartiersitzung)

        def merke(schluessel, wert):
            letzte[schluessel] = (time.monotonic(), wert)

        def als_json(text):
            try:
                wert = json.loads(text)
            except (TypeError, ValueError, RecursionError):
                return None
            return wert if isinstance(wert, dict) else None

        def odom(_):
            zaehler['odom'] += 1
            merke('odom', None)                  # nur Zeit und Anzahl

        def lage(m):
            zaehler['pose'] += 1
            merke('pose', None)
            # nur für den Freiraum am Startplatz, nie ausgegeben
            letzte['lage'] = (m.header.frame_id, m.pose.position.x, m.pose.position.y)

        def kartenstatus(m):
            merke('kartenstatus', m.data)
            daten = als_json(m.data)
            if daten is not None and daten.get('request_id') is not None:
                antworten_liste[daten.get('request_id')] = daten

        knoten.create_subscription(Odometry, '/odom', odom, qos_profile_sensor_data)
        knoten.create_subscription(PoseStamped, '/robot_map_manager/robot_pose', lage, normal)
        knoten.create_subscription(String, HWT_STATUS,
                                   lambda m: merke('hwt', als_json(m.data)), normal)
        knoten.create_subscription(Bool, WIEDERGEFUNDEN,
                                   lambda m: merke('lok_bereit', bool(m.data)), normal)
        knoten.create_subscription(String, '/localization/status_json',
                                   lambda m: merke('lok_status', als_json(m.data)), fest)
        knoten.create_subscription(String, KARTENSTATUS, kartenstatus, fest)
        knoten.create_subscription(String, '/semantic_map/status_json',
                                   lambda m: merke('raumstatus', m.data), fest)
        knoten.create_subscription(OccupancyGrid, '/map',
                                   lambda m: merke('karte', karte_aus_nachricht(m)), fest)
        knoten.create_subscription(Bool, NOTAUS, lambda m: merke('estop', bool(m.data)), fest)
        knoten.create_subscription(LaserScan, MONITOR_LASERTHEMA, lambda m: merke('scan', m),
                                   qos_profile_sensor_data)
        knoten.create_subscription(String, MISSIONSSTATUS,
                                   lambda m: merke('mission', als_json(m.data)), fest)

        def drehen_bis(ende):
            while time.monotonic() < ende:
                rclpy.spin_once(knoten, timeout_sec=0.05)

        def parameter_anfrage(namen_liste):
            anfrage = GetParameters.Request()
            anfrage.names = list(namen_liste)
            return anfrage

        def sammle() -> dict:
            drehen_bis(time.monotonic() + WARMLAUF_S)      # Graph und gehaltene Meldungen
            zaehler['odom'] = zaehler['pose'] = 0
            beginn = time.monotonic()
            drehen_bis(beginn + sammeln_s)
            sekunden = time.monotonic() - beginn
            anzahl = dict(zaehler)                          # Fenster zu: Raten zählen bis hier

            eigen = knoten.get_name()

            def namen(infos):
                return [i.node_name for i in infos if i.node_name != eigen]
            themen = {name for name, _ in knoten.get_topic_names_and_types()}
            endpunkte = {t: (namen(knoten.get_publishers_info_by_topic(t)),
                             namen(knoten.get_subscriptions_info_by_topic(t)))
                         for t in sorted({t for t in themen if t.startswith(FAHRBEFEHL_PRAEFIX)}
                                         | set(ERWARTETE_SENDER) | set(STATUS_QUELLEN)
                                         | {NOTAUS, NOTAUS_ANFORDERUNG})}
            alle_knoten = [n for n in knoten.get_node_names() if n != eigen]

            laser_tf, tf_fehler = None, None
            scan_msg = letzte.get('scan', (None, None))[1]
            if scan_msg is not None:
                rahmen = scan_msg.header.frame_id
                ende = time.monotonic() + 1.0
                while (time.monotonic() < ende
                       and not puffer.can_transform('base_link', rahmen, Time())):
                    rclpy.spin_once(knoten, timeout_sec=0.05)
                try:
                    t = puffer.lookup_transform('base_link', rahmen, Time())
                    v, r = t.transform.translation, t.transform.rotation
                    laser_tf = ((v.x, v.y, v.z), (r.x, r.y, r.z, r.w))
                except Exception as fehler:  # noqa: BLE001 - jede TF-Ausnahme: keine Montagepose
                    tf_fehler = type(fehler).__name__

            anfragen = {('zustand', n): (GetState, f'/{n}/get_state', GetState.Request())
                        for n in LEBENSZYKLUS_KNOTEN}
            anfragen[('parameter', MONITOR)] = (GetParameters, f'/{MONITOR}/get_parameters',
                                                parameter_anfrage(MONITOR_PARAMETER))
            # Schalter einzeln: ein nicht deklarierter Name leert sonst die ganze
            # Antwort; list_parameters bestätigt, dass er wirklich fehlt.
            for name in MONITOR_SCHALTER:
                anfragen[('schalter', name)] = (GetParameters, f'/{MONITOR}/get_parameters',
                                                parameter_anfrage([name]))
            namen_anfrage = ListParameters.Request()
            namen_anfrage.prefixes = sorted({name.split('.')[0] for name in MONITOR_SCHALTER})
            namen_anfrage.depth = ListParameters.Request.DEPTH_RECURSIVE
            anfragen[('namen', MONITOR)] = (ListParameters, f'/{MONITOR}/list_parameters',
                                            namen_anfrage)
            anfragen[('parameter', GLAETTER)] = (GetParameters, f'/{GLAETTER}/get_parameters',
                                                 parameter_anfrage(GLAETTER_PARAMETER))
            anfragen[('parameter', 'tor')] = (GetParameters,
                                              '/cmd_vel_mission_gate/get_parameters',
                                              parameter_anfrage(TOR_PARAMETER))
            anfragen[('parameter', 'app')] = (GetParameters, f'/{APP_KNOTEN}/get_parameters',
                                              parameter_anfrage(APP_PARAMETER))
            antworten = _dienste(rclpy, knoten, anfragen, DIENST_FRIST_S)

            jetzt = time.monotonic()

            def alter(schluessel):
                return (None if schluessel not in letzte
                        else max(0.0, jetzt - letzte[schluessel][0]))

            def wert(schluessel):
                return letzte.get(schluessel, (None, None))[1]

            scan = None
            if scan_msg is not None:
                scan = {'ranges': list(scan_msg.ranges), 'angle_min': scan_msg.angle_min,
                        'angle_increment': scan_msg.angle_increment,
                        'range_min': scan_msg.range_min, 'range_max': scan_msg.range_max,
                        'rahmen': scan_msg.header.frame_id}
            return {
                'sekunden': sekunden,
                'knoten': alle_knoten,
                'odom_anzahl': anzahl['odom'], 'odom_alter_s': alter('odom'),
                'hwt': wert('hwt'), 'hwt_alter_s': alter('hwt'),
                'lok_bereit': wert('lok_bereit'), 'lok_bereit_alter_s': alter('lok_bereit'),
                'lok_status': wert('lok_status'),
                'pose_anzahl': anzahl['pose'], 'pose_alter_s': alter('pose'),
                'lage': letzte.get('lage'),
                'kartenstatus': wert('kartenstatus'),
                'kartenstatus_alter_s': alter('kartenstatus'),
                'raumstatus': wert('raumstatus'), 'raumstatus_alter_s': alter('raumstatus'),
                'karte': wert('karte'),
                'estop': wert('estop'), 'estop_alter_s': alter('estop'),
                'endpunkte': endpunkte,
                'lebenszyklus': {n: (antworten[('zustand', n)].current_state.label
                                     if ('zustand', n) in antworten else None)
                                 for n in LEBENSZYKLUS_KNOTEN},
                'monitor_parameter': _parameter(MONITOR_PARAMETER,
                                                antworten.get(('parameter', MONITOR))),
                'monitor_schalter': schalter_auswerten(
                    {name: antworten[('schalter', name)] for name in MONITOR_SCHALTER
                     if ('schalter', name) in antworten},
                    None if ('namen', MONITOR) not in antworten
                    else set(antworten[('namen', MONITOR)].result.names)),
                'glaetter_parameter': _parameter(GLAETTER_PARAMETER,
                                                 antworten.get(('parameter', GLAETTER))),
                'glaetter_soll': rueckwaerts_aus_profil((nav2_profil(), NAV2_UEBERLAGE)),
                'tor_parameter': _parameter(TOR_PARAMETER, antworten.get(('parameter', 'tor'))),
                'app_parameter': _parameter(APP_PARAMETER, antworten.get(('parameter', 'app'))),
                'app_soll': app_sendeliste(),
                'app_soll_lesen': app_leseliste(),
                'fussabdruck': fussabdruck_aus_profil(nav2_profil()),
                'scan': scan, 'scan_alter_s': alter('scan'),
                'laser_tf': laser_tf, 'laser_tf_fehler': tf_fehler,
                'mission': wert('mission'), 'mission_alter_s': alter('mission'),
            }

        def liste_senden() -> tuple[bool, list[str]]:
            """GENAU EINMAL „list“ an den Kartenspeicher; -> (gesendet, Zeilen)."""
            sender = knoten.create_publisher(String, KARTENBEFEHL, QoSProfile(depth=10))
            ende = time.monotonic() + VERBINDEN_S
            while time.monotonic() < ende and sender.get_subscription_count() < 1:
                rclpy.spin_once(knoten, timeout_sec=0.05)
            if sender.get_subscription_count() < 1:
                return False, [f'Bindung NICHT angestoßen: niemand empfängt {KARTENBEFEHL} '
                               '(Kartenspeicher?)']
            anfrage = f'raumfahrt-pruefen-{uuid.uuid4().hex[:12]}'
            sender.publish(String(data=json.dumps({'command': 'list', 'request_id': anfrage},
                                                  separators=(',', ':'))))
            zeilen = ['Bindung angestoßen (list an den Kartenspeicher)']
            ende = time.monotonic() + ANTWORT_S
            while time.monotonic() < ende and anfrage not in antworten_liste:
                rclpy.spin_once(knoten, timeout_sec=0.05)
            antwort = antworten_liste.get(anfrage)
            if antwort is None:
                zeilen.append(f'Kartenspeicher: keine Antwort auf die Liste in '
                              f'{zahl(ANTWORT_S, 0)} s')
            else:
                zeilen.append(f'Kartenspeicher: Antwort {kurz(antwort.get("last_operation"), 40)} '
                              f'({"ok" if antwort.get("ok") is True else "nicht ok"})')
            return True, zeilen

        b = sammle()
        if anstossen and bindung_anstossen_noetig(b):
            gesendet, vorab = liste_senden()
            if gesendet:
                b = sammle()
            b['vorab'] = vorab
        return b
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


# ---------------------------------------------------------------------------
#  Aufruf
# ---------------------------------------------------------------------------

def _sekunden(text: str) -> float:
    try:
        wert = float(text)
    except ValueError as fehler:
        raise argparse.ArgumentTypeError('Sekunden als Zahl angeben') from fehler
    if not math.isfinite(wert) or wert <= 0 or wert > 600:
        raise argparse.ArgumentTypeError('Sekunden größer 0 und höchstens 600')
    return wert


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.split('\n')[0],
        epilog='Rückgabe: 0 frei bzw. BEREIT, 2 nicht frei bzw. NICHT BEREIT, '
               '3 ohne Fassung (--neueste-fassung). Einzige schreibende Handlung: '
               '--zustand schickt höchstens einmal „list“ an den Kartenspeicher, wenn die '
               'Bindung von Karte und Räumen fehlt.')
    art = p.add_mutually_exclusive_group(required=True)
    art.add_argument('--vor-start', action='store_true',
                     help='unmittelbar vor dem Start prüfen (start_raumfahrt.sh)')
    art.add_argument('--zustand', action='store_true',
                     help='den laufenden Start prüfen, vor jedem Raumauftrag (fehlt die Bindung: '
                          'genau einmal „list“ an den Kartenspeicher)')
    art.add_argument('--neueste-fassung', action='store_true',
                     help='NAME/VERSION der neuesten Fassung im Kartenspeicher (nur Anzeige)')
    modus = p.add_mutually_exclusive_group()
    modus.add_argument('--antrieb', action='store_true',
                       help='mit Antrieb (vor dem Start: Auftrag und Terminal; Zustand: '
                            'verlangt base_hardware)')
    modus.add_argument('--ohne-antrieb', action='store_true',
                       help='Zustand: verlangt den Betrieb ohne Antrieb')
    p.add_argument('--timeout', type=_sekunden, default=4.0,
                   help='Zustand: so lange sammeln (Sekunden, Vorgabe 4)')
    p.add_argument('--sekunden', type=_sekunden, default=4.0,
                   help='vor dem Start: so lange das Netz kennenlernen (Vorgabe 4)')
    p.add_argument('--start-pid', type=int,
                   help='vor dem Start: PID des Startskripts (ignoriertes SIGINT, auch ohne '
                        'Antrieb; mit Antrieb auch Vordergrund und SIGHUP); mit --antrieb '
                        'Pflicht')
    p.add_argument('--kartenspeicher', type=Path, default=pruefen.KARTENSPEICHER)
    p.add_argument('--proc', type=Path, default=Path('/proc'), help=argparse.SUPPRESS)
    a = p.parse_args(argv)

    if a.neueste_fassung:
        wurzel = a.kartenspeicher.expanduser()
        name = neueste_fassung(wurzel)
        if name is None:
            print(f'ABBRUCH: Im Kartenspeicher {wurzel} liegt keine Fassung.', file=sys.stderr)
            return AUFRUF
        print(name)
        return FREI
    if a.vor_start:
        code, zeilen = vor_start(a.antrieb, proc=a.proc, start_pid=a.start_pid,
                                 sekunden=a.sekunden)
        print('\n'.join(zeilen))
        return code
    erwartet = True if a.antrieb else (False if a.ohne_antrieb else None)
    try:
        beobachtung = beobachte(a.timeout)
    except ImportError as fehler:
        print(f'NICHT BEREIT: ROS-Umgebung nicht geladen ({kurz(fehler, 100)})')
        return NICHT_BEREIT
    for zeile in beobachtung.get('vorab') or []:
        print(zeile)
    bereit, zeilen = bewerte_zustand(beobachtung, erwartet)
    print('\n'.join(zeilen))
    return BEREIT if bereit else NICHT_BEREIT


if __name__ == '__main__':
    sys.exit(main())

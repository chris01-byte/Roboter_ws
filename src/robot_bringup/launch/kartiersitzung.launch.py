#!/usr/bin/env python3
# =====================================================================
#  kartiersitzung.launch.py  -  Wohnung von Hand kartieren
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“
#  (docs/handkartierung/KONZEPT.md, Abschnitt 6, „Kartiersitzung“):
#  Der Mensch faehrt Amadeus mit dem DualShock durch die Wohnung, Amadeus
#  misst nur. Die App zeigt die wachsende Karte und speichert sie.
#
#  Startet, alles aus vorhandenen Teilen:
#    - slam_lidar_hwt601.launch.py (unveraendert): Laser, Kreisel HWT601,
#      Radsensoren, EKF, slam_toolbox; mit antrieb:=true auch den Antrieb;
#    - die eigene Einstellung slam_toolbox_handkartierung.yaml (3 cm);
#    - teleop_joy.launch.py (unveraendert, teleop_joy.yaml unveraendert),
#      Fahrbefehle direkt auf /cmd_vel an den Antrieb;
#    - app_dienste.launch.py: Kartenspeicher, Raumspeicher, Verbindung zur App.
#
#  Startet NICHT: Nahbereichssensoren, Kollisionsmonitor, Fahrtor, Nav2,
#  Erkunder, Kamera. Entscheidung des Projektinhabers vom 02.12.2026:
#  „Totmannschalter und Nahbereichssensoren brauchen wir nicht.“ Ohne sie
#  bremst nichts von selbst; der Mensch mit der Fernbedienung ist die
#  Sicherung, der Halt in Reichweite (AGENTS.md §2.3). Loslassen haelt an.
#  Jede Fahrt braucht die eigene, festgehaltene Freigabe aus dem Auftrag
#  (docs/handkartierung/AUFTRAG.md); LAB-1 deckt sie nicht.
#
#  antrieb:=false (Vorgabe): motorlos. Die Radsensoren werden nur gelesen
#  (encoder_shadow_reader, keine Schreibfunktion), Fahrbefehle der
#  Fernbedienung erreichen niemanden.
#
#  Gestartet wird ueber tools/kartierung/start_kartiersitzung.sh (prueft
#  vorher Geraete, Pakete, dass nichts anderes laeuft und dass im Netz
#  niemand Fahrbefehle sendet). Der Kreisel misst nach dem Start seinen
#  Nullpunkt (etwa 25-30 s); Amadeus muss so lange stillstehen
#  (stillstand_bestaetigt:=true, wie operator_stationary_confirmed) und
#  wird erst bewegt, wenn tools/kartierung/kartiersitzung.py --zustand
#  BEREIT meldet.
#
#  Die App-Verbindung ist auf die noetigen Themen begrenzt (app_dienste,
#  seit 05.12.2026); ueber sie kommen keine Fahrbefehle. Mit Antrieb lehnt
#  diese Datei eine unbegrenzte eigene App-Verbindung ab
#  (themen_begrenzen:=false). Neben dem App-Betrieb (app_dienste:=false)
#  kommt die Verbindung aus app_betrieb.launch.py, dort immer begrenzt
#  (themen_begrenzen fest true, auch gegen die Kommandozeile).
#
#  Fertig: in der App „Karte fuer Raeume speichern“ (oder
#  tools/kartierung/kartiersitzung.py --speichern), dann diesen Start mit
#  genau einem SIGINT beenden und die gespeicherte Fassung mit
#  start_karte_ansehen.sh bereitstellen; die Raeume dort benennen.
#
#  Die Datei laesst sich ohne Neubau ueber ihren Pfad starten;
#  Fernbedienung, App-Dienste und Einstellung werden relativ zu ihr
#  eingebunden.
# =====================================================================
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

HIER = os.path.dirname(os.path.realpath(__file__))
EINSTELLUNG = os.path.join(os.path.dirname(HIER), 'config',
                           'slam_toolbox_handkartierung.yaml')
# Der Antrieb (base_hardware) hoert auf /cmd_vel; ohne Kollisionsmonitor
# fuehrt cmd_vel_smoothed (Vorgabe von teleop_joy) ins Leere.
FAHRBEFEHLE = '/cmd_vel'


def _pruefen(context):
    antrieb = LaunchConfiguration('antrieb').perform(context)
    if antrieb not in ('true', 'false'):
        raise RuntimeError(f'antrieb:= muss true oder false sein, nicht „{antrieb}“')
    if LaunchConfiguration('stillstand_bestaetigt').perform(context) != 'true':
        raise RuntimeError(
            'Der Kreisel misst beim Start seinen Nullpunkt. Erst pruefen, dass '
            'Amadeus stillsteht und waehrend des Starts nicht bewegt wird, dann '
            'stillstand_bestaetigt:=true angeben (start_kartiersitzung.sh --steht-still).')
    if not os.path.isfile(EINSTELLUNG):
        raise RuntimeError(f'Einstellung der Handkartierung fehlt: {EINSTELLUNG}')
    # Gleiche Lesart wie launch und app_dienste (true/1, Groß-/Kleinschreibung egal)

    def ja(name):
        return LaunchConfiguration(name).perform(context).strip().lower() in ('true', '1')

    def nein(name):
        return LaunchConfiguration(name).perform(context).strip().lower() in ('false', '0')

    offen = ja('app_dienste') and ja('rosbridge') and nein('themen_begrenzen')
    if antrieb == 'true' and offen:
        raise RuntimeError(
            'Mit Antrieb nur mit begrenzter App-Verbindung (themen_begrenzen:=true): '
            'unbegrenzt nimmt sie jedes Thema an, auch Fahrbefehle.')
    return []


def generate_launch_description():
    antrieb = LaunchConfiguration('antrieb')
    lidar_share = get_package_share_directory('amadeus_lidar_bringup')
    return LaunchDescription([
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='true bestromt den Antrieb; nur mit der Freigabe aus dem '
                        'Auftrag. false: motorlos, Radsensoren nur gelesen.'),
        DeclareLaunchArgument(
            'stillstand_bestaetigt', default_value='false',
            description='Muss true sein: Amadeus steht beim Start still (Nullpunkt '
                        'des Kreisels).'),
        DeclareLaunchArgument(
            'fernbedienung', default_value='true',
            description='DualShock mitstarten (teleop_joy.launch.py, unveraendert).'),
        DeclareLaunchArgument(
            'joy_dev', default_value='0',
            description='An teleop_joy.launch.py durchgereicht (/dev/input/js<N>).'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='Kartenspeicher, Raumspeicher und Verbindung zur App '
                        'mitstarten (app_dienste.launch.py).'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='An app_dienste.launch.py durchgereicht.'),
        DeclareLaunchArgument(
            'themen_begrenzen', default_value='true',
            description='An app_dienste.launch.py durchgereicht; mit Antrieb Pflicht.'),
        OpaqueFunction(function=_pruefen),

        LogInfo(condition=IfCondition(antrieb),
                msg='Kartiersitzung MIT Antrieb: Fernbedienung faehrt direkt (/cmd_vel), '
                    'ohne Nahbereichssensoren und ohne Kollisionsmonitor. Halt in '
                    'Reichweite; Loslassen haelt an.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Kartiersitzung OHNE Antrieb: Radsensoren werden nur gelesen, '
                    'Fahrbefehle erreichen niemanden.'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(
                lidar_share, 'launch', 'slam_lidar_hwt601.launch.py')),
            launch_arguments={
                'active_drive': antrieb,
                'operator_stationary_confirmed': LaunchConfiguration(
                    'stillstand_bestaetigt'),
                'slam_params_overlay': EINSTELLUNG,
            }.items()),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(HIER, 'teleop_joy.launch.py')),
            launch_arguments={
                'cmd_topic': FAHRBEFEHLE,
                'joy_dev': LaunchConfiguration('joy_dev'),
            }.items(),
            condition=IfCondition(LaunchConfiguration('fernbedienung'))),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(HIER, 'app_dienste.launch.py')),
            launch_arguments={
                'rosbridge': LaunchConfiguration('rosbridge'),
                'themen_begrenzen': LaunchConfiguration('themen_begrenzen'),
                # Fest, auch gegen die Kommandozeile (Startargumente gelten im
                # ganzen Start): Während einer Handfahrt nimmt die App-Verbindung
                # nie die Themen der Raumfahrt an (NOT-AUS, Missionsbefehle).
                'app_modus': 'handkartierung',
            }.items(),
            condition=IfCondition(LaunchConfiguration('app_dienste'))),
    ])

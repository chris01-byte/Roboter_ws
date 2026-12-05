#!/usr/bin/env python3
# =====================================================================
#  app_dienste.launch.py  -  App-Dienste ohne Antrieb (Handkartierung)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“
#  (docs/handkartierung/KONZEPT.md, Abschnitt 6, „Dauerteil“):
#    robot_map_manager     -> Kartenspeicher (speichern, auflisten, Status)
#    semantic_map_manager  -> Raumspeicher (Räume anlegen, benennen, löschen)
#    rosbridge_websocket   -> Verbindung zur App (ws://<jetson>:9090)
#
#  BEWUSST NICHT DABEI: Antrieb (base_hardware), Laser, SLAM, Nav2,
#  Erkunder, Fahrtor, Kamera, Nahbereichssensoren. Keiner dieser Knoten
#  veröffentlicht Fahrbefehle. Eine Karte liefert erst ein zweiter Start
#  (karte_ansehen.launch.py oder später die Kartiersitzung).
#
#  Nicht neben app_mapping.launch.py, robot.launch.py oder
#  smartphone_gui.launch.py starten: Port 9090 und die beiden Manager gibt
#  es dann doppelt (tools/kartierung/karte_ansehen_pruefen.py --laeuft).
#
#  Die Verbindung zur App ist hier wie in den vorhandenen Starts offen
#  (ohne Anmeldung und Themenliste). Die Begrenzung auf die nötigen Themen
#  ist eine eigene Änderung im Bereich Netzwerk vor der ersten Handfahrt
#  (Konzept, Abschnitt 7).
# =====================================================================
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _manager_launch(package, launch_file):
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(
        get_package_share_directory(package), 'launch', launch_file)))


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='Verbindung zur App (rosbridge) mitstarten. false nur für '
                        'Tests ohne rosbridge_server.'),
        DeclareLaunchArgument(
            'rosbridge_address', default_value='0.0.0.0',
            description='Bind-Adresse der Verbindung zur App.'),

        # Beide Manager sind reine Beobachter/Persistenzschichten: kein
        # /map-Publisher, keine Nav2-Ziele, kein cmd_vel.
        _manager_launch('robot_map_manager', 'map_manager.launch.py'),
        _manager_launch('semantic_map_manager', 'semantic_map_manager.launch.py'),

        Node(
            package='rosbridge_server',
            executable='rosbridge_websocket',
            name='rosbridge_websocket',
            output='screen',
            parameters=[{'port': 9090,
                         'address': LaunchConfiguration('rosbridge_address')}],
            condition=IfCondition(LaunchConfiguration('rosbridge')),
        ),
    ])

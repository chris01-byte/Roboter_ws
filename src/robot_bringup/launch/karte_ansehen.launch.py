#!/usr/bin/env python3
# =====================================================================
#  karte_ansehen.launch.py  -  gespeicherte Karte zeigen, ohne Antrieb
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“
#  (docs/handkartierung/KONZEPT.md, Abschnitt 6, „Karte bereitstellen“):
#  Eine vom Kartenspeicher geschriebene Kartenfassung wird über den
#  Kartenserver als /map veröffentlicht. Mit den App-Diensten
#  (app_dienste.launch.py) zeigt die App diese Karte, und die Räume darauf
#  lassen sich anlegen und benennen.
#
#  Startet weder Antrieb noch Laser, SLAM, Nav2, Erkunder, Kamera oder
#  Nahbereichssensoren und keine Transformation. Kein Knoten dieses Starts
#  veröffentlicht Fahrbefehle.
#
#  Gestartet wird über tools/kartierung/start_karte_ansehen.sh: Das Skript
#  prüft vorher, dass die Fassung aus dem Kartenspeicher stammt, dass der
#  Kartenserver sie mit genau ihrem Fingerabdruck veröffentlichen wird (sonst
#  hängen die Räume nicht an ihr) und dass kein anderer Start läuft.
#
#  Direkt (ohne Prüfung, nur für Tests):
#    ros2 launch <pfad>/karte_ansehen.launch.py karte:=/absolut/map.yaml
#
#  Die Datei lässt sich auch ohne Neubau über ihren Pfad starten; die
#  App-Dienste werden relativ zu dieser Datei eingebunden.
# =====================================================================
import os

from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            OpaqueFunction)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HIER = os.path.dirname(os.path.realpath(__file__))
KARTENSERVER = 'karte_ansehen_map_server'


def _karte_pruefen(context):
    karte = LaunchConfiguration('karte').perform(context)
    if not karte or not os.path.isabs(karte):
        raise RuntimeError('karte:= braucht einen absoluten Pfad zu einer map.yaml '
                           '(Start über tools/kartierung/start_karte_ansehen.sh)')
    if not os.path.isfile(karte):
        raise RuntimeError(f'Kartendatei fehlt: {karte}')
    return []


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'karte',
            description='Absoluter Pfad zur map.yaml einer Fassung aus dem '
                        'Kartenspeicher (~/.local/share/amadeus/maps/NAME/VERSION/).'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='Kartenspeicher, Raumspeicher und Verbindung zur App '
                        'mitstarten (app_dienste.launch.py).'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='An app_dienste.launch.py durchgereicht.'),
        DeclareLaunchArgument(
            'app_modus', default_value='handkartierung',
            description='An app_dienste.launch.py durchgereicht (handkartierung oder '
                        'raumfahrt; dort geprüft).'),
        OpaqueFunction(function=_karte_pruefen),

        Node(
            package='nav2_map_server',
            executable='map_server',
            name=KARTENSERVER,
            output='screen',
            parameters=[{'yaml_filename': LaunchConfiguration('karte'),
                         'frame_id': 'map',
                         'topic_name': 'map'}],
        ),
        Node(
            package='nav2_lifecycle_manager',
            executable='lifecycle_manager',
            name='karte_ansehen_lifecycle',
            output='screen',
            parameters=[{'autostart': True, 'node_names': [KARTENSERVER]}],
        ),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(HIER, 'app_dienste.launch.py')),
            launch_arguments={'rosbridge': LaunchConfiguration('rosbridge'),
                              'app_modus': LaunchConfiguration('app_modus')}.items(),
            condition=IfCondition(LaunchConfiguration('app_dienste')),
        ),
    ])

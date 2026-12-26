#!/usr/bin/env python3
# =====================================================================
#  wiederfinden_messen.launch.py  -  gespeicherte Karte + Laser, OHNE Antrieb
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, Stufe K-6a
#  (docs/handkartierung/KONZEPT.md): misst, ob Amadeus sich auf einer
#  gespeicherten Handkarte wiederfindet, bevor irgendetwas nach Karte fährt.
#
#  Startet „Karte ansehen“ (karte_ansehen.launch.py: Kartenserver mit der
#  geprüften Fassung, Kartenspeicher, Raumspeicher, begrenzte App-Verbindung)
#  und dazu nur den Laser STL-27L mit seiner gemessenen Montagepose
#  (stl27l.launch.py, unverändert, publish_static_tf:=true wie in der
#  Kartiersitzung) und die Scan-Vereinheitlichung auf /scan_normiert.
#
#  BEWUSST NICHT DABEI: Antrieb (base_hardware), Radsensoren, Kreisel, EKF,
#  SLAM, AMCL, Nav2, Fahrtor, mission_manager, Kamera, Nahbereichssensoren.
#  Niemand veröffentlicht /initialpose, map->odom oder Fahrbefehle. Gemessen
#  wird mit tools/kartierung/wiederfinden_messen.py (nur lesen).
#
#  Gestartet wird über tools/kartierung/start_karte_ansehen.sh --laser
#  (Vorprüfung der Fassung und dass nichts anderes läuft).
# =====================================================================
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HIER = os.path.dirname(os.path.realpath(__file__))
# Wie in slam_lidar_hwt601.launch.py (Kartiersitzung): gleiche Strahlenzahl
STRAHLEN = 2160


def generate_launch_description():
    lidar_share = get_package_share_directory('amadeus_lidar_bringup')
    return LaunchDescription([
        DeclareLaunchArgument(
            'karte', default_value='',
            description='Absoluter Pfad zur map.yaml einer gespeicherten Fassung.'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='Kartenspeicher, Raumspeicher und App-Verbindung mitstarten '
                        '(der Raumspeicher liefert die Räume für die Messung).'),
        DeclareLaunchArgument('rosbridge', default_value='true',
                              description='An karte_ansehen.launch.py durchgereicht.'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(HIER, 'karte_ansehen.launch.py')),
            launch_arguments={
                'karte': LaunchConfiguration('karte'),
                'app_dienste': LaunchConfiguration('app_dienste'),
                'rosbridge': LaunchConfiguration('rosbridge'),
            }.items()),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(
                lidar_share, 'launch', 'stl27l.launch.py')),
            launch_arguments={'publish_static_tf': 'true', 'crop': 'true'}.items()),
        Node(
            package='amadeus_lidar_bringup', executable='scan_vereinheitlichen',
            name='scan_vereinheitlichen', output='screen',
            parameters=[{'eingang': '/scan', 'ausgang': '/scan_normiert',
                         'strahlen': STRAHLEN}]),
    ])

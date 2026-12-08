#!/usr/bin/env python3
# =====================================================================
#  raumfahrt_basis.launch.py  -  Sensoren und Antrieb fuer die Raumfahrt
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, Stufe K-6b
#  (docs/handkartierung/KONZEPT.md, Abschnitte 6, 9 und 10.6). Wird von
#  raumfahrt.launch.py eingebunden; allein nur fuer Tests.
#
#  Startet dieselben Teile wie slam_lidar_hwt601.launch.py (Kartiersitzung,
#  am 07.12.2026 mit der ganzen Wohnung belegt), mit denselben Parametern:
#    - Laser STL-27L (stl27l.launch.py, unveraendert) mit seiner gemessenen
#      Montagepose base_link -> laser_frame (publish_static_tf:=true) und
#      der Maske fuer den Mast (crop:=true);
#    - scan_vereinheitlichen: /scan -> /scan_normiert, 2160 Strahlen;
#    - Kreisel HWT601 (hwt601_shadow.launch.py, unveraendert): misst beim
#      Start seinen Nullpunkt, nur mit stillstand_bestaetigt:=true;
#    - nach encoder_start_verzoegerung_s (15 s, wie dort) GENAU EINER von
#      beiden am Bus des Antriebs:
#        antrieb:=false (Vorgabe): encoder_shadow_reader
#          „hwt601_encoder_shadow_reader“ - liest die Radsensoren nur,
#          keine Schreibfunktion, kein Abo auf Fahrbefehle;
#        antrieb:=true: base_hardware im HWT-Modus - bestromt die Motoren
#          und nimmt /cmd_vel an (vom Kollisionsmonitor);
#    - EKF „hwt601_mapping_ekf“ (ekf_hwt601_mapping.yaml): Radsensoren nur
#      Vorwaertsgeschwindigkeit, Kreisel nur Gier; einziger Besitzer von
#      /odom und odom -> base_link.
#  Die Parameter von base_hardware und encoder_shadow_reader sind aus
#  slam_lidar_hwt601.launch.py abgeschrieben; der Test
#  test_raumfahrt_launch_contract.py vergleicht beide Auswertungen.
#
#  BEWUSST NICHT DABEI: slam_toolbox (die Karte kommt gespeichert aus
#  raumfahrt_kern.launch.py, map -> odom aus AMCL) und der LiDAR-Beobachter
#  hwt601_lidar_observer. slam_lidar_hwt601.launch.py startet slam_toolbox
#  immer und laesst sich deshalb nicht einbinden; diese Datei aendert ihn
#  nicht. Keine Nahbereichssensoren, keine Kamera, keine Fernbedienung.
#
#  Mit antrieb:=true faehrt Amadeus auf Befehle des Kollisionsmonitors.
#  Jede Fahrt braucht die eigene, festgehaltene Freigabe aus dem Auftrag
#  (docs/handkartierung/AUFTRAG.md); LAB-1 deckt sie nicht. Gestartet wird
#  ueber tools/kartierung/start_raumfahrt.sh (raumfahrt.launch.py).
# =====================================================================
import math
import os
import re

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction, TimerAction)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

# Wie slam_lidar_hwt601.launch.py (normalize_scan:=true): feste Strahlenzahl
STRAHLEN = 2160
# Grenzen der Anfahrrampe wie slam_lidar_hwt601.launch.py (LAB-Vergleich)
RAMPE_MS = (100, 2000)
# Wie encoder_shadow_start_delay_s in slam_lidar_hwt601.launch.py [s]
VERZOEGERUNG_S = '15.0'


def _pruefen(context):
    """Alle Argumente pruefen, bevor irgendetwas startet."""
    antrieb = LaunchConfiguration('antrieb').perform(context)
    if antrieb not in ('true', 'false'):
        raise RuntimeError(f'antrieb:= muss true oder false sein, nicht „{antrieb}“; '
                           'nichts gestartet.')
    if LaunchConfiguration('stillstand_bestaetigt').perform(context) != 'true':
        raise RuntimeError(
            'Der Kreisel HWT601 misst beim Start seinen Nullpunkt. Erst pruefen, dass '
            'Amadeus stillsteht und waehrend des Starts nicht bewegt wird, dann '
            'stillstand_bestaetigt:=true angeben (start_raumfahrt.sh --steht-still); '
            'nichts gestartet.')
    rampe = LaunchConfiguration('hwt601_accel_ms').perform(context)
    if not re.fullmatch(r'[0-9]+', rampe):
        raise RuntimeError(f'hwt601_accel_ms:= muss eine ganze Zahl sein, nicht „{rampe}“; '
                           'nichts gestartet.')
    if not RAMPE_MS[0] <= int(rampe) <= RAMPE_MS[1]:
        raise RuntimeError(f'hwt601_accel_ms:= {rampe} liegt ausserhalb '
                           f'{RAMPE_MS[0]}..{RAMPE_MS[1]}; nichts gestartet.')
    # Mit Vorgabe: raumfahrt.launch.py ruft diese Pruefung vor dem Einbinden auf.
    text = LaunchConfiguration('encoder_start_verzoegerung_s',
                               default=VERZOEGERUNG_S).perform(context)
    try:
        verzoegerung = float(text)
    except ValueError:
        verzoegerung = float('nan')
    if not (math.isfinite(verzoegerung) and verzoegerung > 0.0):
        raise RuntimeError('encoder_start_verzoegerung_s:= muss eine Zahl > 0 sein, '
                           f'nicht „{text}“; nichts gestartet.')
    return []


def generate_launch_description():
    lidar_share = get_package_share_directory('amadeus_lidar_bringup')
    state_share = get_package_share_directory('robot_state_estimation')
    base_share = get_package_share_directory('base_hardware')
    base_params = os.path.join(base_share, 'config', 'base_hardware_params.yaml')
    encoder_params = os.path.join(base_share, 'config', 'encoder_shadow.yaml')
    hwt_ekf_params = os.path.join(state_share, 'config', 'ekf_hwt601_mapping.yaml')

    antrieb = LaunchConfiguration('antrieb')
    verzoegerung = LaunchConfiguration('encoder_start_verzoegerung_s')
    # Wie slam_lidar_hwt601.launch.py (dort active_drive): motorlos nie
    # bestromt; base_hardware startet ohnehin nur mit antrieb:=true.
    dry_run = ParameterValue(
        PythonExpression(["'", antrieb, "' != 'true'"]), value_type=bool)
    allow_rs485 = ParameterValue(
        PythonExpression(["'", antrieb, "' == 'true'"]), value_type=bool)

    return LaunchDescription([
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='true bestromt den Antrieb (base_hardware im HWT-Modus); nur mit '
                        'der Freigabe aus dem Auftrag. false: Radsensoren nur gelesen.'),
        DeclareLaunchArgument(
            'stillstand_bestaetigt', default_value='false',
            description='Muss true sein: Amadeus steht beim Start still (Nullpunkt des '
                        'Kreisels).'),
        DeclareLaunchArgument(
            'hwt601_accel_ms', default_value='2000',
            description='Anfahrrampe des Antriebs [ms], ganze Zahl 100..2000 (wie '
                        'slam_lidar_hwt601.launch.py; Bremsen unveraendert).'),
        DeclareLaunchArgument(
            'encoder_start_verzoegerung_s', default_value=VERZOEGERUNG_S,
            description='Radsensoren bzw. Antrieb starten erst nach dem Startstoss '
                        '(wie encoder_shadow_start_delay_s in slam_lidar_hwt601.launch.py).'),
        OpaqueFunction(function=_pruefen),

        LogInfo(condition=IfCondition(antrieb),
                msg='Raumfahrt-Basis MIT Antrieb: base_hardware bestromt die Motoren und '
                    'nimmt /cmd_vel vom Kollisionsmonitor an. Not-Aus bereithalten.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Raumfahrt-Basis OHNE Antrieb: Radsensoren werden nur gelesen, '
                    'niemand nimmt /cmd_vel ab.'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(
                lidar_share, 'launch', 'stl27l.launch.py')),
            launch_arguments={'publish_static_tf': 'true', 'crop': 'true'}.items()),
        Node(
            package='amadeus_lidar_bringup', executable='scan_vereinheitlichen',
            name='scan_vereinheitlichen', output='screen',
            parameters=[{'eingang': '/scan', 'ausgang': '/scan_normiert',
                         'strahlen': STRAHLEN}]),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(
                state_share, 'launch', 'hwt601_shadow.launch.py')),
            launch_arguments={
                'operator_stationary_confirmed': LaunchConfiguration(
                    'stillstand_bestaetigt'),
                'hwt_development_contract': 'false',
            }.items()),

        # Einzige Verbindung zum Antrieb, nur mit antrieb:=true. Parameter
        # unveraendert aus slam_lidar_hwt601.launch.py: kein /odom, kein TF
        # (das macht der EKF), Radsensoren auf /fusion/hwt601/wheel_odom_raw.
        TimerAction(period=verzoegerung, condition=IfCondition(antrieb), actions=[Node(
            package='base_hardware', executable='base_hardware',
            name='base_hardware', output='screen',
            condition=IfCondition(antrieb),
            parameters=[base_params, {
                'odom_topic': '/fusion/hwt601/wheel_odom_raw',
                'publish_tf': False,
                'dry_run': dry_run,
                'allow_rs485': allow_rs485,
                'accel_ms': ParameterValue(LaunchConfiguration('hwt601_accel_ms'),
                                           value_type=int),
                'encoder_timing_recovery_enabled': True,
                'isolate_feedback_output': True,
                'feedback_output_cpu_affinity': [-1],
                'encoder_stale_timeout_s': .18,
                'encoder_max_recovery_gap_s': .18,
            }])]),

        # Motorlos: echte Radsensoren (FC03) statt gespielter Odometrie;
        # ausschliesslich statt base_hardware, nie daneben. Kein Abo auf
        # Fahrbefehle, keine Schreibfunktion, kein TF.
        TimerAction(period=verzoegerung, condition=UnlessCondition(antrieb), actions=[Node(
            package='base_hardware', executable='encoder_shadow_reader',
            name='hwt601_encoder_shadow_reader', output='screen',
            condition=UnlessCondition(antrieb),
            parameters=[encoder_params],
            remappings=[('/shadow/hwt601/wheel_odom_raw',
                         '/fusion/hwt601/wheel_odom_raw')])]),

        # Einziger Besitzer von /odom und odom -> base_link.
        Node(
            package='robot_localization', executable='ekf_node',
            name='hwt601_mapping_ekf', output='screen',
            parameters=[hwt_ekf_params],
            remappings=[('odometry/filtered', '/odom')]),
    ])

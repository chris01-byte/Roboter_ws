#!/usr/bin/env python3
# =====================================================================
#  freikommen_probe.launch.py  -  Kette ab dem Glaetter fuer die
#  Antriebsprobe rueckwaerts (Paket Freikommen, Entwurf 3.9)
# ---------------------------------------------------------------------
#  Startet NUR fuer tools/kartierung/freikommen_probe.py (Schritte FK-P
#  aufgebockt und FK-L freies Labor, je mit eigener festgehaltener Freigabe
#  im Auftrag; LAB-1 deckt sie nicht):
#    - die Basis der Raumfahrt (raumfahrt_basis.launch.py: Laser, Kreisel,
#      EKF, nach 24 s base_hardware bzw. motorlos der Leser der
#      Radsensoren), Anfahrzeit fest 100 ms wie jede Raumfahrt mit Antrieb;
#    - nach 10 s velocity_smoother mit GENAU den drei Dateien der Raumfahrt
#      mit freikommen:=true (nav2_params_real.yaml, nav2_raumfahrt.yaml,
#      nav2_freikommen.yaml: min_velocity x -0,05) und denselben
#      Umbenennungen (Eingang cmd_vel_nav, Ausgang cmd_vel_smoothed);
#    - collision_monitor mit kollisionsmonitor_raumfahrt.yaml (unveraendert,
#      Ausgang /cmd_vel an base_hardware) und ein Lebenszyklus-Verwalter fuer
#      beide.
#  Also die echte Kette AB DEM GLAETTER. BEWUSST NICHT DABEI: Regler und
#  restliches Nav2, Fahrtor, Knoten freikommen, Baum, mission_manager,
#  Wiederfinden, App-Verbindung. Das Werkzeug sendet selbst auf
#  /cmd_vel_nav, also hinter dem Fahrtor; darum sendet es nur mit dem
#  Freigabewort und einem festen Programm (nur gerade, hoechstens 0,049 m/s
#  rueckwaerts). Diese Datei allein sendet nichts: Ohne das Werkzeug kommt
#  kein Befehl in den Glaetter, und der Antrieb steht.
#
#  Halt: Funk-Not-Halt und Not-Halt am Roboter. Der NOT-AUS der App wirkt
#  hier NICHT (keine App-Verbindung, kein Fahrtor); das Werkzeug bricht ab,
#  wenn /safety/estop true meldet. Nach hinten sieht Amadeus nichts (der
#  Kollisionsmonitor haelt nur vorne): FK-L nur mit mindestens 1 m freiem
#  Raum hinter ihm, niemand dahinter.
#
#  Argumente (jedes andere bricht ab, wie raumfahrt.launch.py):
#    antrieb                 true bestromt den Antrieb (base_hardware);
#                            false (Vorgabe): Radsensoren nur gelesen, die
#                            Kette laeuft ohne Abnehmer (Probe der Startdatei)
#    stillstand_bestaetigt   muss true sein (Nullpunkt des Kreisels)
#  Fest: hwt601_accel_ms 100, encoder_start_verzoegerung_s 24 (Kopf der
#  Basis). Aufruf am Jetson:
#    ros2 launch robot_bringup freikommen_probe.launch.py antrieb:=true \
#      stillstand_bestaetigt:=true
#  dann nach etwa 30 s (Nullpunkt des Kreisels) das Werkzeug, zuerst
#  --nur-vorpruefung.
# =====================================================================
import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription, LogInfo,
                            OpaqueFunction, TimerAction)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HIER = os.path.dirname(os.path.realpath(__file__))
BASIS = os.path.join(HIER, 'raumfahrt_basis.launch.py')
CONFIG = os.path.join(os.path.dirname(HIER), 'config')
NAV2_RAUMFAHRT = os.path.join(CONFIG, 'nav2_raumfahrt.yaml')
NAV2_FREIKOMMEN = os.path.join(CONFIG, 'nav2_freikommen.yaml')
KOLLISIONSMONITOR = os.path.join(CONFIG, 'kollisionsmonitor_raumfahrt.yaml')

# Die einzigen Argumente dieser Datei; jedes andere gaelte still in den
# eingebundenen Startdateien (Laser, Kreisel) und bricht deshalb ab.
ARGUMENTE = ('antrieb', 'stillstand_bestaetigt')
# Fest an die Basis (wie start_raumfahrt.sh mit --antrieb und raumfahrt.launch.py)
ANFAHR_MS = '100'
ENCODER_START_S = '24.0'
# Kette ab dem Glaetter, nach dem Startstoss von Laser und Kreisel
KETTE_S = 10.0
GLAETTER = 'velocity_smoother'
MONITOR = 'collision_monitor'
VERWALTER = 'lifecycle_manager_freikommen_probe'
# Wie raumfahrt_kern.launch.py (velocity_smoother)
GLAETTER_UMBENENNUNGEN = [('cmd_vel', 'cmd_vel_nav'), ('cmd_vel_smoothed', 'cmd_vel_smoothed')]


def _paket(name):
    try:
        return get_package_share_directory(name)
    except PackageNotFoundError as fehler:
        raise RuntimeError(f'Paket {name} fehlt in der geladenen Umgebung; '
                           'nichts gestartet.') from fehler


def _nav2_real():
    return os.path.join(_paket('robot_navigation'), 'config', 'nav2_params_real.yaml')


def _pruefen(context):
    """Alles pruefen, bevor irgendetwas startet (auch der Laser)."""
    fremd = sorted(name for name in context.launch_configurations if name not in ARGUMENTE)
    if fremd:
        raise RuntimeError(
            'Argument ' + ', '.join(f'{name}:=' for name in fremd) + ' nimmt die Probe '
            'nicht an; erlaubt sind nur ' + ', '.join(f'{name}:=' for name in ARGUMENTE)
            + f' (Anfahrzeit fest {ANFAHR_MS} ms); nichts gestartet.')
    antrieb = LaunchConfiguration('antrieb').perform(context)
    if antrieb not in ('true', 'false'):
        raise RuntimeError(f'antrieb:= muss true oder false sein, nicht „{antrieb}“; '
                           'nichts gestartet.')
    if LaunchConfiguration('stillstand_bestaetigt').perform(context) != 'true':
        raise RuntimeError(
            'Der Kreisel HWT601 misst beim Start seinen Nullpunkt. Erst pruefen, dass '
            'Amadeus stillsteht und waehrend des Starts nicht bewegt wird, dann '
            'stillstand_bestaetigt:=true angeben; nichts gestartet.')
    for datei in (BASIS, _nav2_real(), NAV2_RAUMFAHRT, NAV2_FREIKOMMEN, KOLLISIONSMONITOR):
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    return []


def _kette(context):
    verwalter_parameter = {'autostart': True, 'node_names': [GLAETTER, MONITOR]}
    return [TimerAction(period=KETTE_S, actions=[
        # Dieselben drei Dateien wie die Raumfahrt mit freikommen:=true
        Node(package='nav2_velocity_smoother', executable='velocity_smoother',
             name=GLAETTER, output='screen',
             parameters=[_nav2_real(), NAV2_RAUMFAHRT, NAV2_FREIKOMMEN],
             remappings=list(GLAETTER_UMBENENNUNGEN)),
        # Unveraendert; letzte Instanz vor /cmd_vel
        Node(package='nav2_collision_monitor', executable='collision_monitor',
             name=MONITOR, output='screen', parameters=[KOLLISIONSMONITOR]),
        Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
             name=VERWALTER, output='screen', parameters=[verwalter_parameter]),
    ])]


def generate_launch_description():
    antrieb = LaunchConfiguration('antrieb')
    return LaunchDescription([
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='true bestromt den Antrieb (base_hardware); nur mit der Freigabe '
                        'FK-P oder FK-L aus dem Auftrag. false: Radsensoren nur gelesen.'),
        DeclareLaunchArgument(
            'stillstand_bestaetigt', default_value='false',
            description='Muss true sein: Amadeus steht beim Start still (Nullpunkt des '
                        'Kreisels).'),
        OpaqueFunction(function=_pruefen),
        LogInfo(condition=IfCondition(antrieb),
                msg='Antriebsprobe rückwärts MIT Antrieb: Kette ab dem Glätter ohne Fahrtor. '
                    'Bewegung nur über tools/kartierung/freikommen_probe.py mit Freigabewort. '
                    'Halt: Funk-Not-Halt; der NOT-AUS der App wirkt hier nicht. Nach hinten '
                    'sieht Amadeus nichts.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Antriebsprobe rückwärts OHNE Antrieb: Kette ab dem Glätter, niemand '
                    'nimmt /cmd_vel ab.'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(BASIS),
            launch_arguments={
                'antrieb': antrieb,
                'stillstand_bestaetigt': LaunchConfiguration('stillstand_bestaetigt'),
                'hwt601_accel_ms': ANFAHR_MS,
                'encoder_start_verzoegerung_s': ENCODER_START_S,
            }.items()),
        OpaqueFunction(function=_kette),
    ])

#!/usr/bin/env python3
# =====================================================================
#  raumfahrt_basis.launch.py  -  Sensoren und Antrieb fuer die Raumfahrt
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, Stufe K-6b
#  (docs/handkartierung/KONZEPT.md, Abschnitte 6, 9 und 10.6). Wird von
#  raumfahrt.launch.py eingebunden; allein nur fuer Tests.
#
#  Startet dieselben Teile wie slam_lidar_hwt601.launch.py (Kartiersitzung,
#  am 07.12.2026 mit der ganzen Wohnung belegt), mit denselben Parametern
#  (gewollte Abweichungen: die Verzoegerung unten, seit K-6j die Bremszeit
#  des Antriebs, BREMSEN_MS, und was sensorheilung setzt, unten):
#    - Laser STL-27L (stl27l.launch.py, unveraendert) mit seiner gemessenen
#      Montagepose base_link -> laser_frame (publish_static_tf:=true) und
#      der Maske fuer den Mast (crop:=true);
#    - scan_vereinheitlichen: /scan -> /scan_normiert, 2160 Strahlen;
#    - Kreisel HWT601 (hwt601_shadow.launch.py, unveraendert): misst beim
#      Start seinen Nullpunkt, nur mit stillstand_bestaetigt:=true;
#    - nach encoder_start_verzoegerung_s (24 s, siehe unten) GENAU EINER von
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
#  test_raumfahrt_launch_contract.py vergleicht beide Auswertungen (alles
#  ausser diesen Abweichungen, die er getrennt prueft).
#
#  sensorheilung (true/false, Vorgabe false; KONZEPT 10.42): gibt
#  base_hardware encoder_selbstheilung. Jeder Fehler der Radsensoren haelt
#  weiter sofort an; mit true macht der Treiber danach selbst weiter (Stopp
#  bestaetigen lassen, Verbindung neu pruefen, neue Zaehlerbasis), statt bis
#  zum Neustart zu sperren. Fahrtor und mission_manager bekommen ihren Teil
#  im Kern. Mit antrieb:=false ohne Wirkung (der Leser kennt den Schalter
#  nicht). Mit true prueft der Start, dass das installierte base_hardware
#  den Schalter kennt. Dazu bekommt der EKF eine zweite Quelle, „Stillstand“
#  von base_hardware (STILLSTAND_THEMA, EKF_STILLSTAND unten).
#
#  WARUM 24 s statt 15 s wie in slam_lidar_hwt601.launch.py: Dort startet neben der Basis nur slam_toolbox.
#  Hier startet raumfahrt_kern.launch.py daneben gestaffelt AMCL (4 s),
#  Waechter und Vollscan (7 s), Nav2 (10 s) und als schwerste Gruppe
#  Kollisionsmonitor, Fahrtor, safety_monitor und mission_manager (12 s).
#  Das Paarfenster der Radsensoren verzeiht vor 20 gesunden Paaren keine
#  Luecke ueber 0,18 s (encoder_stale_timeout_s/encoder_max_recovery_gap_s;
#  erst danach gibt es die Zeit-Erholung): eine Luecke im Startstoss sperrt
#  Leser bzw. Antrieb bis zum Neustart. Der Kreisel braucht fuer seinen
#  Nullpunkt ohnehin 25-30 s, vorher meldet raumfahrt_pruefen.py --zustand
#  nicht BEREIT; der spaetere Start kostet also keine Zeit. Unter 20 s
#  bricht diese Datei ab. raumfahrt.launch.py gibt 24 s fest vor (nicht
#  von der Kommandozeile).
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
import importlib.util
import math
import os
import re

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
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
# Bremsrampe des Antriebs [ms] fuer die Raumfahrt, fest (K-6j, 11.12.2026,
# Entscheidung Projektinhaber: „ja baue es neu“). Der ESS23-RS verteilt jede
# Sollwertaenderung auf die Rampenzeit, gerechnet ab dem vorigen Sollwert;
# base_hardware schreibt alle 50 ms. Mit 400 ms aus base_hardware_params.yaml
# folgt ein Rad beim Langsamerwerden feinen Schritten nur mit einem Achtel
# der befohlenen Steigung (K-6i: 1,6 s Verzug, Richtungswechsel am Rad 1,8
# bis 2,4 s); Amadeus dreht ueber die Wegrichtung hinaus. Mit 100 ms folgt
# es mit der halben Steigung, wie beim Anfahren (seit 15.11.2026).
# Wirkung auch auf jeden Halt: Angefahren wird immer ueber die Rampe des
# Glaetters, gehalten wird beim Kollisionsmonitor und beim Watchdog aber als
# Sprung auf null (der Monitor sitzt hinter dem Glaetter). Aus 0,10 m/s
# steht der Antrieb dann rechnerisch (Registerwert) in etwa 0,1 s statt
# 0,4 s: kuerzerer Weg, haerterer Ruck. Am Roboter nicht gemessen (Stand
# 11.12.2026). Beim Fahren von Hand hat der Projektinhaber 250 ms als „zu
# ruppig“ beurteilt und 400 ms gewaehlt (base_hardware_params.yaml); die
# anderen Starts behalten darum 400 ms.
# Rueckfall: die Zeile 'decel_ms' unten entfernen UND BREMSEN_HOECHSTENS_MS
# in tools/kartierung/raumfahrt_pruefen.py samt Tests wieder auf 400 setzen
# (sonst meldet die Pruefung vor der Fahrt NICHT BEREIT); als Commit, dann
# neu bauen.
BREMSEN_MS = 100
# Start der Radsensoren bzw. des Antriebs [s] nach dem Startstoss des Kerns
# (Kopf); slam_lidar_hwt601.launch.py nimmt dafuer 15 s.
VERZOEGERUNG_S = '24.0'
# Selbstheilung der Radsensoren (Kopf): Modul und Name, den es kennen muss
SENSORHEILUNG_VORGABE = 'false'
STAND_SENSORHEILUNG = ('base_hardware.base_hardware_node',
                       ('encoder_selbstheilung', 'stillstand_topic'))
# Fehlt die Radmessung, rechnet der EKF mit dem letzten Tempo weiter: in 6 s
# Pause 60 cm, die Amadeus nie gefahren ist (gemessen am 22.12.2026 am echten
# ekf_node; mit dieser Quelle 1 bis 3 cm). AMCL verschob den Standort dann um
# diesen Weg, und der Waechter hielt es fuer ein Schieben von Hand. Darum
# meldet base_hardware, solange es die Messung heilt, Stillstand auf einem
# eigenen Thema; der EKF nimmt davon wie von odom0 nur das Tempo vorwaerts.
# Die Sensorpruefung des Fahrtors liest das Thema nicht: Fuer sie fehlt die
# Radmessung weiter.
STILLSTAND_THEMA = '/fusion/hwt601/stillstand'
EKF_STILLSTAND = {
    'odom1': STILLSTAND_THEMA,
    'odom1_config': [False] * 6 + [True] + [False] * 8,
    'odom1_queue_size': 5,
    'odom1_nodelay': False,
    'odom1_differential': False,
    'odom1_relative': False,
}
# Darunter bricht der Start ab [s]: Der Startstoss des Kerns (bis 12 s)
# soll vorbei sein, bevor das Paarfenster der Radsensoren zaehlt.
MIN_VERZOEGERUNG_S = 20.0


def _paket(name):
    try:
        return get_package_share_directory(name)
    except PackageNotFoundError as fehler:
        raise RuntimeError(f'Paket {name} fehlt in der geladenen Umgebung; '
                           'nichts gestartet.') from fehler


def _dateien():
    """Was die Basis aus den installierten Paketen liest (wie slam_lidar_hwt601)."""
    laser = _paket('amadeus_lidar_bringup')
    zustand = _paket('robot_state_estimation')
    bus = _paket('base_hardware')
    return {
        'laser_start': os.path.join(laser, 'launch', 'stl27l.launch.py'),
        'kreisel_start': os.path.join(zustand, 'launch', 'hwt601_shadow.launch.py'),
        'base_params': os.path.join(bus, 'config', 'base_hardware_params.yaml'),
        'encoder_params': os.path.join(bus, 'config', 'encoder_shadow.yaml'),
        'hwt_ekf_params': os.path.join(zustand, 'config', 'ekf_hwt601_mapping.yaml'),
    }


def _stand_sensorheilung_pruefen():
    """Das installierte base_hardware kennt die Selbstheilung (Quelltext).

    rclpy uebergeht unbekannte Parameter still; ein aelterer Treiber sperrte
    dann weiter bis zum Neustart.
    """
    modul, namen = STAND_SENSORHEILUNG
    try:
        datei = getattr(importlib.util.find_spec(modul), 'origin', None)
        with open(datei, encoding='utf-8', errors='replace') as quelle:
            text = quelle.read()
    except Exception as fehler:  # noqa: BLE001 - jeder Fehler: nicht starten
        raise RuntimeError(f'base_hardware ist nicht importierbar ({modul}: {fehler}); '
                           'nichts gestartet.') from fehler
    fehlt = [name for name in namen if name not in text]
    if fehlt:
        raise RuntimeError(
            f'base_hardware ist zu alt für sensorheilung:=true: zuerst neu bauen; nichts '
            f'gestartet. {datei} kennt {", ".join(fehlt)} nicht (bauen: colcon build '
            '--packages-select base_hardware).')


def _pruefen(context):
    """Alle Argumente und Dateien pruefen, bevor irgendetwas startet."""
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
    if not (math.isfinite(verzoegerung) and verzoegerung >= MIN_VERZOEGERUNG_S):
        raise RuntimeError(
            f'encoder_start_verzoegerung_s:= muss eine Zahl ab {MIN_VERZOEGERUNG_S:g} sein '
            '(Radsensoren bzw. Antrieb erst nach dem Startstoß des Kerns), nicht '
            f'„{text}“; nichts gestartet.')
    # Mit Vorgabe wie die Verzoegerung
    heilung = LaunchConfiguration('sensorheilung',
                                  default=SENSORHEILUNG_VORGABE).perform(context)
    if heilung not in ('true', 'false'):
        raise RuntimeError(f'sensorheilung:= muss true oder false sein, nicht „{heilung}“; '
                           'nichts gestartet.')
    # Eine fehlende Einstellung faellt sonst erst nach dem Start des Lasers
    # auf (oder, bei den Radsensoren, erst nach 24 s).
    for datei in _dateien().values():
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    if heilung == 'true' and antrieb == 'true':
        _stand_sensorheilung_pruefen()
    return []


def _ekf(context, profil):
    """Einziger Besitzer von /odom und odom -> base_link."""
    heilt = all(LaunchConfiguration(name).perform(context) == 'true'
                for name in ('sensorheilung', 'antrieb'))
    return [Node(
        package='robot_localization', executable='ekf_node',
        name='hwt601_mapping_ekf', output='screen',
        parameters=[profil] + ([EKF_STILLSTAND] if heilt else []),
        remappings=[('odometry/filtered', '/odom')])]


def generate_launch_description():
    dateien = _dateien()
    base_params = dateien['base_params']
    encoder_params = dateien['encoder_params']
    hwt_ekf_params = dateien['hwt_ekf_params']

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
                        'slam_lidar_hwt601.launch.py; Bremsen fest 100 ms, BREMSEN_MS).'),
        DeclareLaunchArgument(
            'encoder_start_verzoegerung_s', default_value=VERZOEGERUNG_S,
            description='Radsensoren bzw. Antrieb starten erst nach dem Startstoss des '
                        'Kerns [s], mindestens 20 (Kopf; slam_lidar_hwt601.launch.py: '
                        'encoder_shadow_start_delay_s 15). raumfahrt.launch.py gibt 24 fest vor.'),
        DeclareLaunchArgument(
            'sensorheilung', default_value=SENSORHEILUNG_VORGABE,
            description='true/false (Vorgabe false): Nach einem Fehler der Radsensoren macht '
                        'base_hardware selbst weiter, statt bis zum Neustart zu sperren '
                        '(encoder_selbstheilung, KONZEPT 10.42); nur mit Antrieb.'),
        OpaqueFunction(function=_pruefen),

        LogInfo(condition=IfCondition(antrieb),
                msg='Raumfahrt-Basis MIT Antrieb: base_hardware bestromt die Motoren und '
                    'nimmt /cmd_vel vom Kollisionsmonitor an. Not-Aus bereithalten.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Raumfahrt-Basis OHNE Antrieb: Radsensoren werden nur gelesen, '
                    'niemand nimmt /cmd_vel ab.'),

        # Montagepose (tf_x … tf_yaw) und Anschluss (port) bleiben die
        # Vorgaben von stl27l.launch.py (gemessen). Launch-Konfigurationen
        # gelten global; deshalb nimmt raumfahrt.launch.py von der
        # Kommandozeile nur seine eigenen Argumente an, und
        # raumfahrt_pruefen.py --zustand vergleicht die Pose am laufenden
        # Start mit diesen Vorgaben.
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(dateien['laser_start']),
            launch_arguments={'publish_static_tf': 'true', 'crop': 'true'}.items()),
        Node(
            package='amadeus_lidar_bringup', executable='scan_vereinheitlichen',
            name='scan_vereinheitlichen', output='screen',
            parameters=[{'eingang': '/scan', 'ausgang': '/scan_normiert',
                         'strahlen': STRAHLEN}]),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(dateien['kreisel_start']),
            launch_arguments={
                'operator_stationary_confirmed': LaunchConfiguration(
                    'stillstand_bestaetigt'),
                'hwt_development_contract': 'false',
            }.items()),

        # Einzige Verbindung zum Antrieb, nur mit antrieb:=true. Parameter
        # aus slam_lidar_hwt601.launch.py, bis auf decel_ms (BREMSEN_MS,
        # oben), encoder_selbstheilung und stillstand_topic (Kopf): kein
        # /odom, kein TF (das macht der EKF), Radsensoren auf
        # /fusion/hwt601/wheel_odom_raw.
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
                'decel_ms': BREMSEN_MS,
                'encoder_timing_recovery_enabled': True,
                'isolate_feedback_output': True,
                'feedback_output_cpu_affinity': [-1],
                'encoder_stale_timeout_s': .18,
                'encoder_max_recovery_gap_s': .18,
                'encoder_selbstheilung': ParameterValue(
                    PythonExpression(["'", LaunchConfiguration('sensorheilung'),
                                      "' == 'true'"]), value_type=bool),
                'stillstand_topic': ParameterValue(
                    PythonExpression([f"'{STILLSTAND_THEMA}' if '",
                                      LaunchConfiguration('sensorheilung'),
                                      "' == 'true' else ''"]), value_type=str),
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

        OpaqueFunction(function=_ekf, args=[hwt_ekf_params]),
    ])

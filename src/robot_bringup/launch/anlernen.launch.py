#!/usr/bin/env python3
# =====================================================================
#  anlernen.launch.py  -  Durchfahrt anlernen (Handfahrt auf der gespeicherten Karte)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, angelernte Durchfahrt
#  Stufe D-3c (docs/handkartierung/KONZEPT.md 10.37, 10.38;
#  ENTWURF_DURCHFAHRT.md 3.1): Der Mensch faehrt Amadeus mit dem DualShock
#  durch eine schwierige Stelle; Amadeus kennt dabei seinen Standort auf der
#  gespeicherten Karte, und die Aufnahme schreibt Weg und Laserbild mit.
#
#  Startet, alles aus vorhandenen Teilen:
#    - raumfahrt_basis.launch.py (unveraendert): Laser, /scan_normiert,
#      Kreisel HWT601, Radsensoren, EKF; mit antrieb:=true auch den Antrieb
#      (base_hardware, nimmt /cmd_vel an);
#    - karte_ansehen.launch.py: die gespeicherte Fassung als /map, mit den
#      App-Diensten im app_modus handkartierung (wie die Kartiersitzung:
#      keine Fahrbefehle, kein NOT-AUS ueber die App, der hier nichts
#      anhalten koennte);
#    - die Ortung wie in raumfahrt_kern.launch.py: AMCL, Waechter und
#      Vollscan, Stufe pruefen des Pakets Wiederfinden (laufende
#      Lagepruefung ist Bedingung fuer „Standort sicher“; nach einem Verlust
#      bleibt er unsicher bis zum Neustart, gesucht wird nicht);
#    - teleop_joy.launch.py (unveraendert, teleop_joy.yaml unveraendert),
#      Fahrbefehle direkt auf /cmd_vel an den Antrieb, wie in der
#      Kartiersitzung; der Schnellgang (R1) ist hier so schnell wie der
#      normale Gang (TEMPO, unten);
#    - die Aufnahme durchfahrt_aufnahme (hoert nur zu, sendet nie
#      Fahrbefehle; bedient mit tools/kartierung/anlernen.py).
#
#  Startet NICHT: Nav2, Fahrtor, Kollisionsmonitor, NOT-AUS-Waechter,
#  mission_manager, Nahbereichssensoren, Kamera, SLAM. Wie in der
#  Kartiersitzung bremst nichts von selbst; der Mensch mit der
#  Fernbedienung ist die Sicherung, der Halt in Reichweite (AGENTS.md
#  §2.3). Stick loslassen haelt an. Jede Fahrt braucht die eigene,
#  festgehaltene Freigabe aus dem Auftrag (docs/handkartierung/AUFTRAG.md);
#  LAB-1 deckt diese Handfahrt nicht (AGENTS.md §7).
#
#  antrieb:=false (Vorgabe): motorlos. Die Radsensoren werden nur gelesen,
#  Fahrbefehle der Fernbedienung erreichen niemanden.
#
#  Gestartet wird ueber tools/kartierung/start_anlernen.sh (prueft vorher
#  Fassung, Geraete, Pakete, dass nichts anderes laeuft, dass im Netz
#  niemand Fahrbefehle sendet und mit Antrieb die Freigabe im Auftrag). Der
#  Kreisel misst nach dem Start seinen Nullpunkt (etwa 25-30 s); Amadeus
#  muss so lange stillstehen (stillstand_bestaetigt:=true) und wird erst
#  bewegt, wenn tools/kartierung/anlernen.py --zustand BEREIT meldet.
#
#  Launch-Konfigurationen gelten im ganzen Start (auch im Laserstart und
#  in den App-Diensten); darum nimmt diese Datei von der Kommandozeile nur
#  ihre eigenen Argumente an (ARGUMENTE).
# =====================================================================
import importlib.util
import os

from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription, LogInfo,
                            OpaqueFunction, TimerAction)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HIER = os.path.dirname(os.path.realpath(__file__))
BASIS = os.path.join(HIER, 'raumfahrt_basis.launch.py')
KERN = os.path.join(HIER, 'raumfahrt_kern.launch.py')
KARTE_ANSEHEN = os.path.join(HIER, 'karte_ansehen.launch.py')
FERNBEDIENUNG = os.path.join(HIER, 'teleop_joy.launch.py')

# Der Antrieb (base_hardware) hoert auf /cmd_vel; ohne Kollisionsmonitor
# fuehrt cmd_vel_smoothed (Vorgabe von teleop_joy) ins Leere.
FAHRBEFEHLE = '/cmd_vel'
# Wie die Kartiersitzung: die App zeigt Karte und Raeume, ohne Fahrbefehle.
APP_MODUS = 'handkartierung'
# Wie raumfahrt.launch.py: Radsensoren bzw. Antrieb starten nach 24 s.
ENCODER_START_S = '24.0'
# Stufe des Pakets Wiederfinden fuer die Ortung: Die laufende Lagepruefung
# entscheidet mit, ob der Standort sicher ist (sonst speichert die Aufnahme
# nicht). suchen braucht die lokale Kostenkarte von Nav2 und liefe hier ins
# Leere; pruefen sucht nach einem Verlust nicht neu (Neustart).
STUFE = 'pruefen'
# Tempo der Fernbedienung [m/s, rad/s]: der normale Gang der Kartiersitzung
# (teleop_joy.yaml), der Schnellgang gleich schnell. Die laufende
# Lagepruefung ist bis 0,12 m/s belegt (Raumfahrten K-6j bis K-6s); ohne
# Bestaetigung ueberbrueckt sie hoechstens 0,30 m.
TEMPO = {'linear_scale': '0.12', 'angular_scale': '0.40',
         'linear_turbo_scale': '0.12', 'angular_turbo_scale': '0.40'}
# Die einzigen Argumente (deklariert unten). Jedes andere bricht ab.
ARGUMENTE = ('karte', 'antrieb', 'stillstand_bestaetigt', 'fernbedienung', 'joy_dev',
             'app_dienste', 'rosbridge', 'durchfahrten_ordner')
AUFNAHME = 'durchfahrt_aufnahme'
AUFNAHME_MODUL = 'robot_navigation.durchfahrt_aufnahme'
# Namen, die die Aufnahme dieses Stands kennen muss (rclpy uebergeht
# unbekannte Parameter still).
AUFNAHME_STAND = ('durchfahrten_ordner', 'scan_thema', '_unsicher_takt', 'schutz')


def _kern():
    """Den Raumfahrt-Kern als Modul laden (Zeitstaffel, Schalter, Dateien); startet nichts."""
    if not os.path.isfile(KERN):
        raise RuntimeError(f'Startdatei fehlt: {KERN}; nichts gestartet.')
    spec = importlib.util.spec_from_file_location('anlernen_raumfahrt_kern', KERN)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _schalter(kern, knoten):
    """Die Schalter der Stufe STUFE fuer diesen Knoten (wie der Kern sie setzt)."""
    rang = kern.WIEDERFINDEN_STUFEN.index(STUFE)
    return {name: True for ab, wer, name in kern.WIEDERFINDEN_SCHALTER
            if wer == knoten and rang >= kern.WIEDERFINDEN_STUFEN.index(ab)}


def _pruefen(context):
    """Alles pruefen, bevor irgendetwas startet (auch der Laser)."""
    fremd = sorted(name for name in context.launch_configurations if name not in ARGUMENTE)
    if fremd:
        raise RuntimeError(
            'Argument ' + ', '.join(f'{name}:=' for name in fremd) + ' nimmt das Anlernen '
            'nicht an; erlaubt sind nur ' + ', '.join(f'{name}:=' for name in ARGUMENTE)
            + '. Jedes andere gaelte still in allen eingebundenen Startdateien; nichts '
            'gestartet.')
    for name in ('antrieb', 'stillstand_bestaetigt', 'fernbedienung', 'app_dienste',
                 'rosbridge'):
        wert = LaunchConfiguration(name).perform(context)
        if wert not in ('true', 'false'):
            raise RuntimeError(f'{name}:= muss true oder false sein, nicht „{wert}“; '
                               'nichts gestartet.')
    if LaunchConfiguration('stillstand_bestaetigt').perform(context) != 'true':
        raise RuntimeError(
            'Der Kreisel misst beim Start seinen Nullpunkt. Erst pruefen, dass Amadeus '
            'stillsteht und waehrend des Starts nicht bewegt wird, dann '
            'stillstand_bestaetigt:=true angeben (start_anlernen.sh --steht-still); nichts '
            'gestartet.')
    antrieb = LaunchConfiguration('antrieb').perform(context) == 'true'
    if antrieb and LaunchConfiguration('fernbedienung').perform(context) != 'true':
        raise RuntimeError('Mit Antrieb nur mit Fernbedienung (fernbedienung:=true): Sie ist '
                           'die einzige Quelle der Fahrbefehle; nichts gestartet.')
    karte = LaunchConfiguration('karte').perform(context)
    if not karte or not os.path.isabs(karte) or not os.path.isfile(karte):
        raise RuntimeError(
            'karte:= braucht den absoluten Pfad zur map.yaml einer gespeicherten Fassung '
            f'(Start über tools/kartierung/start_anlernen.sh), nicht „{karte}“; nichts '
            'gestartet.')
    ordner = LaunchConfiguration('durchfahrten_ordner').perform(context)
    if ordner and not os.path.isabs(os.path.expanduser(ordner)):
        raise RuntimeError(f'durchfahrten_ordner:= braucht einen absoluten Pfad, nicht '
                           f'„{ordner}“; nichts gestartet.')
    kern = _kern()
    for datei in (BASIS, KARTE_ANSEHEN, FERNBEDIENUNG, kern._dateien()['nav2_real']):
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    # Die Knoten der Ortung kennen die Schalter der Stufe (sonst liefen sie
    # still ohne laufende Lagepruefung)
    kern._stand_wiederfinden_pruefen(STUFE)
    datei, text = kern._quelltext('robot_navigation', AUFNAHME_MODUL)
    fehlt = [name for name in AUFNAHME_STAND if name not in text]
    if fehlt:
        raise RuntimeError(f'robot_navigation ist zu alt für das Anlernen: {datei} kennt '
                           f'{", ".join(fehlt)} nicht; zuerst neu bauen; nichts gestartet.')
    return []


def _parameter(kern, ordner):
    """Parameter von Waechter, Lokalisierer und Aufnahme -> (waechter, lokalisierer, aufnahme)."""
    waechter = {'auto_global_localization': True, 'require_global_scan_match': True}
    waechter.update(_schalter(kern, 'localization_guard'))
    # „Bewegung ohne Befehl“ (Schatten, nur Status) sagt bei einer Handfahrt
    # nichts: Ohne Fahrtor gaelte jede Bewegung als ohne Befehl. Aus; dann
    # liest der Waechter auch keine Fahrbefehle.
    waechter['unbidden_motion_watch'] = False
    lokalisierer = _schalter(kern, 'global_scan_localizer')
    aufnahme = {'scan_thema': '/scan_normiert'}
    if ordner:
        aufnahme['durchfahrten_ordner'] = os.path.expanduser(ordner)
    return waechter, lokalisierer, aufnahme


def _knoten(context):
    """Ortung und Aufnahme, gestaffelt wie im Raumfahrt-Kern."""
    kern = _kern()
    nav2_real = kern._dateien()['nav2_real']
    waechter, lokalisierer, aufnahme = _parameter(
        kern, LaunchConfiguration('durchfahrten_ordner').perform(context))
    return [
        LogInfo(msg=f'Anlernen: Ortung auf der gespeicherten Karte, Wiederfinden Stufe {STUFE} '
                    '(nach einem Verlust Neustart); Aufnahme mit tools/kartierung/anlernen.py.'),
        # Einziger Besitzer von map -> odom, wie im Raumfahrt-Kern.
        TimerAction(period=kern.AMCL_S, actions=[
            Node(package='nav2_amcl', executable='amcl', name='amcl', output='screen',
                 parameters=[nav2_real]),
            Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
                 name='lifecycle_manager_amcl', output='screen',
                 parameters=[{'autostart': True, 'node_names': ['amcl']}]),
        ]),
        TimerAction(period=kern.WAECHTER_S, actions=[
            Node(package='robot_navigation', executable='localization_guard',
                 name='localization_guard', output='screen', parameters=[waechter]),
            Node(package='robot_navigation', executable='global_scan_localizer',
                 name='global_scan_localizer', output='screen', parameters=[lokalisierer]),
            Node(package='robot_navigation', executable=AUFNAHME, name=AUFNAHME,
                 output='screen', parameters=[aufnahme]),
        ]),
    ]


def generate_launch_description():
    antrieb = LaunchConfiguration('antrieb')
    return LaunchDescription([
        DeclareLaunchArgument(
            'karte', default_value='',
            description='Absoluter Pfad zur map.yaml einer Fassung aus dem Kartenspeicher. '
                        'Pflicht.'),
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='true bestromt den Antrieb (Fernbedienung faehrt direkt); nur mit '
                        'der Freigabe aus dem Auftrag. false: Radsensoren nur gelesen.'),
        DeclareLaunchArgument(
            'stillstand_bestaetigt', default_value='false',
            description='Muss true sein: Amadeus steht beim Start still (Nullpunkt des '
                        'Kreisels).'),
        DeclareLaunchArgument(
            'fernbedienung', default_value='true',
            description='DualShock mitstarten (teleop_joy.launch.py); mit Antrieb Pflicht.'),
        DeclareLaunchArgument(
            'joy_dev', default_value='0',
            description='An teleop_joy.launch.py durchgereicht (/dev/input/js<N>).'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='Kartenspeicher, Raumspeicher und Verbindung zur App (begrenzt, '
                        'app_modus handkartierung).'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='An karte_ansehen.launch.py durchgereicht.'),
        DeclareLaunchArgument(
            'durchfahrten_ordner', default_value='',
            description='Ablage der Durchfahrten (absolut). Leer (Vorgabe): die der Raumfahrt '
                        '(~/.local/share/amadeus/durchfahrten).'),
        OpaqueFunction(function=_pruefen),

        LogInfo(condition=IfCondition(antrieb),
                msg='Anlernen MIT Antrieb: Fernbedienung faehrt direkt (/cmd_vel), ohne '
                    'Nahbereichssensoren, ohne Kollisionsmonitor. Halt in Reichweite; '
                    'Loslassen haelt an.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Anlernen OHNE Antrieb: Radsensoren werden nur gelesen, Fahrbefehle '
                    'erreichen niemanden.'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(BASIS),
            launch_arguments={
                'antrieb': antrieb,
                'stillstand_bestaetigt': LaunchConfiguration('stillstand_bestaetigt'),
                'encoder_start_verzoegerung_s': ENCODER_START_S,
            }.items()),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(KARTE_ANSEHEN),
            launch_arguments={
                'karte': LaunchConfiguration('karte'),
                'app_dienste': LaunchConfiguration('app_dienste'),
                'rosbridge': LaunchConfiguration('rosbridge'),
                # Fest: nie die Themen der Raumfahrt (NOT-AUS, Raumauftrag)
                'app_modus': APP_MODUS,
            }.items()),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(FERNBEDIENUNG),
            launch_arguments={
                'cmd_topic': FAHRBEFEHLE,
                'joy_dev': LaunchConfiguration('joy_dev'),
                **TEMPO,
            }.items(),
            condition=IfCondition(LaunchConfiguration('fernbedienung'))),

        OpaqueFunction(function=_knoten),
    ])

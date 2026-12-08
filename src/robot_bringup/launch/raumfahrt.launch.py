#!/usr/bin/env python3
# =====================================================================
#  raumfahrt.launch.py  -  auf der Handkarte zu einem benannten Raum fahren
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, Stufe K-6
#  (docs/handkartierung/KONZEPT.md, Abschnitte 6, 9 und 10.6; MASTERPLAN
#  Abschnitt 11, Nachtrag 07.12.2026): Amadeus findet sich auf der
#  gespeicherten Handkarte wieder und faehrt auf einen Raumauftrag
#  (go_to_room) zum Fahrziel eines Raums aus dem Raumspeicher.
#
#  Startet zwei Dateien daneben (relativ zu dieser eingebunden):
#    raumfahrt_basis.launch.py  Laser STL-27L mit Montagepose,
#        /scan_normiert, Kreisel HWT601, Radsensoren oder Antrieb, EKF
#        (/odom); wie slam_lidar_hwt601.launch.py, aber ohne slam_toolbox;
#    raumfahrt_kern.launch.py   „Karte ansehen“ mit der Fassung (App-
#        Verbindung im app_modus raumfahrt), Wiederfinden (AMCL,
#        localization_guard, global_scan_localizer), Nav2 ohne Recovery,
#        Kollisionsmonitor nur mit dem Laser, Fahrtor, safety_monitor
#        (NOT-AUS der App) und mission_manager (go_to_room echt; ein NOT-AUS
#        beendet die Raumfahrt).
#
#  Startet NICHT: slam_toolbox, Nahbereichssensoren (VL53), Kamera (OAK),
#  Erkunder, bt_orchestrator, Fernbedienung. Die geparkten Startdateien
#  (nav_localized, nav_real, nav_mapping) bleiben unveraendert.
#
#  Entscheidung des Projektinhabers vom 07.12.2026 (docs/handkartierung/
#  KONZEPT.md 10.6), wörtlich: „Die Nahbereichssensoren bleiben erstmal
#  deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich
#  muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei
#  in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“
#  Rahmen: ganze Wohnung, ohne Nahbereichssensoren, niemand geht mit.
#  Deshalb sieht der Laser neue Hindernisse live (lokale Kostenkarte,
#  nav2_raumfahrt.yaml) und ist die einzige Quelle des Kollisionsmonitors
#  (kollisionsmonitor_raumfahrt.yaml, haelt nur vorne).
#
#  GRENZE: Der Laser misst nur in einer Ebene etwa 75 cm ueber dem Boden
#  (0,66 m ueber base_link). Was niedriger ist - Kisten, Hocker, Schwellen,
#  Kabel -, sieht Amadeus weder in der Karte noch live; davor haelt nichts
#  an. Hinter Amadeus verdeckt der Mast einen Bereich.
#
#  Jede Fahrt braucht ihre eigene, festgehaltene Freigabe aus dem Auftrag
#  (docs/handkartierung/AUFTRAG.md); der Rahmen vom 07.12.2026 ersetzt sie
#  nicht, LAB-1 deckt sie nicht. Vor der ersten Raumfahrt: diese Kette ohne
#  Antrieb bestanden (K-6b), Fahrziele in der App gesetzt, NOT-AUS der App
#  wirkt. antrieb:=true nur mit App-Verbindung (app_dienste und rosbridge
#  true), sonst erreicht der NOT-AUS der App Amadeus nicht.
#
#  antrieb:=false (Vorgabe): motorlos. Die Radsensoren werden nur gelesen,
#  niemand nimmt /cmd_vel ab; Wiederfinden, Nav2, Fahrtor und
#  Kollisionsmonitor laufen trotzdem, so wird die ganze Kette ohne Bewegung
#  geprueft.
#
#  Gestartet wird ueber
#      bash tools/kartierung/start_raumfahrt.sh --steht-still [--antrieb]
#                                               [--fassung ID]
#  Das Skript prueft vorher (tools/kartierung/raumfahrt_pruefen.py
#  --vor-start), waehlt die Fassung wie start_karte_ansehen.sh und startet
#  diese Datei ueber ihren Pfad, ohne Neubau. Der Kreisel misst nach dem
#  Start seinen Nullpunkt; Amadeus muss so lange stillstehen
#  (stillstand_bestaetigt:=true) und faehrt erst, wenn
#  tools/kartierung/raumfahrt_pruefen.py --zustand BEREIT meldet. Auftrag:
#  tools/kartierung/raumauftrag.py --raum NAME oder die App; Abbrechen:
#  raumauftrag.py --abbrechen (kein Halt); Halt: NOT-AUS der App.
#  Beenden mit GENAU EINEM SIGINT an den Start, nie an die Prozessgruppe
#  (tools/kartierung/README.md).
#
#  zusatz_parameter: NUR fuer die Simulation, an den Kern durchgereicht;
#  start_raumfahrt.sh gibt ihn nie an.
# =====================================================================
import importlib.util
import os

from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

HIER = os.path.dirname(os.path.realpath(__file__))
BASIS = os.path.join(HIER, 'raumfahrt_basis.launch.py')
KERN = os.path.join(HIER, 'raumfahrt_kern.launch.py')


def _pruefung_aus(pfad, name):
    """Die Pruefung einer eingebundenen Datei (dieselbe, die sie selbst ausfuehrt)."""
    if not os.path.isfile(pfad):
        raise RuntimeError(f'Startdatei fehlt: {pfad}; nichts gestartet.')
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul._pruefen


def _pruefen(context):
    """Alles pruefen, bevor irgendetwas startet (auch der Laser).

    Kern und Basis pruefen sich beim Einbinden selbst; hier laufen dieselben
    Pruefungen vorher, damit bei einem Fehler auch die Basis nicht startet.
    """
    # Kern: karte, antrieb, app_dienste, rosbridge, zusatz_parameter,
    # themen_begrenzen, Dateien. Basis: antrieb, stillstand_bestaetigt,
    # hwt601_accel_ms, encoder_start_verzoegerung_s.
    _pruefung_aus(KERN, 'raumfahrt_kern_pruefung')(context)
    _pruefung_aus(BASIS, 'raumfahrt_basis_pruefung')(context)

    def wahr(name):
        return LaunchConfiguration(name).perform(context) == 'true'

    if wahr('antrieb') and not (wahr('app_dienste') and wahr('rosbridge')):
        raise RuntimeError(
            'Mit Antrieb nur mit App-Verbindung (app_dienste:=true, rosbridge:=true): '
            'niemand geht mit, der NOT-AUS der App muss Amadeus erreichen; '
            'nichts gestartet.')
    return []


def generate_launch_description():
    antrieb = LaunchConfiguration('antrieb')
    return LaunchDescription([
        DeclareLaunchArgument(
            'karte', default_value='',
            description='Absoluter Pfad zur map.yaml einer Fassung aus dem Kartenspeicher '
                        '(~/.local/share/amadeus/maps/NAME/VERSION/). Pflicht.'),
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='true bestromt den Antrieb; nur mit der Freigabe aus dem Auftrag. '
                        'false: motorlos, Radsensoren nur gelesen.'),
        DeclareLaunchArgument(
            'stillstand_bestaetigt', default_value='false',
            description='Muss true sein: Amadeus steht beim Start still (Nullpunkt des '
                        'Kreisels).'),
        DeclareLaunchArgument(
            'hwt601_accel_ms', default_value='2000',
            description='Anfahrrampe des Antriebs [ms], ganze Zahl 100..2000.'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='Kartenspeicher, Raumspeicher und App-Verbindung mitstarten; '
                        'mit Antrieb Pflicht.'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='Verbindung zur App (begrenzt, app_modus raumfahrt); mit Antrieb '
                        'Pflicht.'),
        DeclareLaunchArgument(
            'zusatz_parameter', default_value='',
            description='NUR Simulation: Parameterdatei, an den Kern durchgereicht. Leer '
                        '(Vorgabe): keine.'),
        OpaqueFunction(function=_pruefen),

        LogInfo(condition=IfCondition(antrieb),
                msg='Raumfahrt MIT Antrieb: Amadeus faehrt auf Raumauftraege, ohne '
                    'Nahbereichssensoren. Halt: NOT-AUS der App.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Raumfahrt OHNE Antrieb: die ganze Kette laeuft, niemand nimmt '
                    '/cmd_vel ab.'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(BASIS),
            launch_arguments={
                'antrieb': antrieb,
                'stillstand_bestaetigt': LaunchConfiguration('stillstand_bestaetigt'),
                'hwt601_accel_ms': LaunchConfiguration('hwt601_accel_ms'),
            }.items()),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(KERN),
            launch_arguments={
                'karte': LaunchConfiguration('karte'),
                'antrieb': antrieb,
                'app_dienste': LaunchConfiguration('app_dienste'),
                'rosbridge': LaunchConfiguration('rosbridge'),
                'zusatz_parameter': LaunchConfiguration('zusatz_parameter'),
            }.items()),
    ])

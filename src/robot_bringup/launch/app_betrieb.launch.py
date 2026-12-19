#!/usr/bin/env python3
# =====================================================================
#  app_betrieb.launch.py  -  App-Betrieb der Handkartierung (Dauerteil)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“
#  (docs/handkartierung/KONZEPT.md, Abschnitt 6, Punkte 1 und 4):
#  Verbindung zur App (rosbridge, auf die noetigen Themen begrenzt),
#  Kartenspeicher, Raumspeicher und der Kartierdienst
#  (tools/kartierung/kartierdienst.py). Mit dem Knopf „Wohnung
#  kartografieren“ in der App startet der Kartierdienst die Kartiersitzung,
#  mit „Fertig“ speichert er, beendet sie und stellt die Karte bereit.
#
#  Startet selbst keinen Antrieb, keinen Laser, kein SLAM und keine
#  Fahrbefehle. Der Kartierdienst ist nur ein Prozessstarter. Die
#  Verbindung zur App ist hier immer die der Handkartierung (app_modus fest).
#
#  antrieb_erlaubt:=false (Vorgabe): Der Knopf startet die Sitzung OHNE
#  Antrieb. antrieb_erlaubt:=true nur mit der festgehaltenen Freigabe aus
#  dem Auftrag (docs/handkartierung/AUFTRAG.md); LAB-1 deckt diese
#  Handfahrt nicht. Die App kann das nicht umstellen.
#
#  Start ohne Terminal (dann reicht ros2 launch ein SIGINT weiter):
#    nohup env --default-signal=INT ros2 launch <pfad>/app_betrieb.launch.py \
#        > ~/app_betrieb.log 2>&1 < /dev/null &
#  Beenden mit genau einem SIGINT an diese PID; der Kartierdienst beendet
#  dabei eine laufende Sitzung oder Karte mit genau einem SIGINT.
#
#  Die Datei laesst sich ohne Neubau ueber ihren Pfad starten; App-Dienste
#  und Kartierdienst werden relativ zu ihr gefunden (Arbeitsstand).
# =====================================================================
import os
import sys

from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess,
                            IncludeLaunchDescription, OpaqueFunction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

HIER = os.path.dirname(os.path.realpath(__file__))
KARTIERDIENST = os.path.normpath(os.path.join(
    HIER, '..', '..', '..', 'tools', 'kartierung', 'kartierdienst.py'))
# Der Kartierdienst braucht beim Ende Zeit, eine laufende Sitzung mit genau
# einem SIGINT zu beenden (bis 30 s) und einen laufenden Schritt abzuwarten;
# erst danach darf launch nachhelfen.
ENDE_SIGTERM_S = '120'
ENDE_SIGKILL_S = '30'


def _kartierdienst(context):
    antrieb = LaunchConfiguration('antrieb_erlaubt').perform(context)
    if antrieb not in ('true', 'false'):
        raise RuntimeError(f'antrieb_erlaubt:= muss true oder false sein, nicht „{antrieb}“')
    if not os.path.isfile(KARTIERDIENST):
        raise RuntimeError(f'Kartierdienst fehlt: {KARTIERDIENST} (Start aus dem Arbeitsstand, '
                           'nicht aus einem Release)')
    befehl = [sys.executable, KARTIERDIENST, '--ros-args', '-r', '__node:=kartierdienst',
              '-p', f'antrieb_erlaubt:={antrieb}']
    # Nur für die Probe ohne Roboter (kartierdienst_probe.py)
    for name in ('probe_sitzung_befehl', 'probe_karte_befehl'):
        wert = LaunchConfiguration(name).perform(context)
        if wert:
            befehl += ['-p', f'{name}:={wert}']
    return [ExecuteProcess(cmd=befehl, name='kartierdienst', output='screen',
                           sigterm_timeout=ENDE_SIGTERM_S, sigkill_timeout=ENDE_SIGKILL_S)]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'antrieb_erlaubt', default_value='false',
            description='true: Der Knopf startet die Sitzung MIT Antrieb (nur mit Freigabe). '
                        'false: ohne Antrieb.'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='An app_dienste.launch.py durchgereicht (false nur für Proben).'),
        DeclareLaunchArgument('rosbridge_address', default_value='0.0.0.0',
                              description='An app_dienste.launch.py durchgereicht.'),
        DeclareLaunchArgument('rosbridge_port', default_value='9090',
                              description='An app_dienste.launch.py (anders nur für Proben).'),
        DeclareLaunchArgument('probe_sitzung_befehl', default_value='',
                              description='Nur für die Probe ohne Roboter.'),
        DeclareLaunchArgument('probe_karte_befehl', default_value='',
                              description='Nur für die Probe ohne Roboter.'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(HIER, 'app_dienste.launch.py')),
            launch_arguments={
                'rosbridge': LaunchConfiguration('rosbridge'),
                'rosbridge_address': LaunchConfiguration('rosbridge_address'),
                'rosbridge_port': LaunchConfiguration('rosbridge_port'),
                # Fest: Startargumente gelten im ganzen Start; ein
                # themen_begrenzen:=false auf der Kommandozeile würde sonst die
                # Begrenzung in app_dienste aufheben. Hier wird es überschrieben.
                'themen_begrenzen': 'true',
                # Ebenso fest, auch gegen die Kommandozeile: Der App-Betrieb
                # kennt nur die Handkartierung, nie die Themen der Raumfahrt
                # (NOT-AUS, Missionsauftrag; K-6).
                'app_modus': 'handkartierung',
            }.items()),
        OpaqueFunction(function=_kartierdienst),
    ])

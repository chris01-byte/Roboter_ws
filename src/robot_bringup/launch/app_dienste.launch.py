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
#  Die Verbindung zur App ist auf die nötigen Themen begrenzt (seit
#  05.12.2026, Bereich Netzwerk, Konzept Abschnitt 7): Die App darf nur die
#  Karte und die Statusthemen lesen und nur die drei Befehlsthemen
#  (Kartenspeicher, Raumspeicher, Kartierdienst) beschicken; keine Aktionen.
#  Dienste: nur unter /rosapi/*, das rosbridge bei gesetzter Liste immer
#  anhängt; im Stapel läuft kein rosapi (die Prüfung vor dem Start der
#  Sitzung meldet einen rosapi-Knoten). Fahrbefehle (/cmd_vel, /joy) kommen über
#  diese Verbindung nicht durch. Ohne Anmeldung und Verschlüsselung bleibt
#  sie trotzdem: Jedes Gerät im WLAN kann diese Befehle senden.
#  rosbridge übergeht unbekannte Parameter still; deshalb prüft der Start
#  vorher, dass die installierte Fassung die Begrenzung kennt (ab 2.0.7).
# =====================================================================
import os

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

# Was die App in der Handkartierung liest (Reiter „Karte“) ...
APP_LESEN = ('/map', '/robot_map_manager/status_json', '/robot_map_manager/robot_pose',
             '/semantic_map/status_json', '/kartierdienst/status_json')
# ... und was sie sendet (je ein std_msgs/String mit JSON).
APP_SENDEN = ('/robot_map_manager/command_json', '/semantic_map/command_json',
              '/kartierdienst/command_json')
# Eine Aktion, die niemand anbietet: schließt advertise_action (2.0.7/2.0.8
# prüft dort nur „nicht leer“).
KEINE_AKTION = '/rosbridge_keine_aktion'
# Erst ab dieser Fassung kennt rosbridge_websocket die getrennten Listen.
NOETIGE_PARAMETER = ('topics_pub_glob', 'topics_sub_glob', 'services_glob', 'actions_glob')


def _manager_launch(package, launch_file):
    return IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(
        get_package_share_directory(package), 'launch', launch_file)))


def glob_liste(themen) -> str:
    """Format, das rosbridge (parse_glob_string) versteht: "[/a, /b]"."""
    return '[' + ', '.join(themen) + ']'


def begrenzung_bekannt(skript: str) -> list:
    """Welche nötigen Parameter die installierte rosbridge nicht kennt (leer: alle da)."""
    try:
        with open(skript, encoding='utf-8', errors='replace') as datei:
            text = datei.read()
    except OSError:
        return list(NOETIGE_PARAMETER)
    return [name for name in NOETIGE_PARAMETER if f'"{name}"' not in text
            and f"'{name}'" not in text]


def ja(text: str) -> bool:
    """Wie launch (IfCondition) „wahr“ liest: true/1, Groß- und Kleinschreibung egal."""
    return text.strip().lower() in ('true', '1')


def nein(text: str) -> bool:
    return text.strip().lower() in ('false', '0')


def _rosbridge(context):
    if not ja(LaunchConfiguration('rosbridge').perform(context)):
        return []
    parameter = {'port': ParameterValue(LaunchConfiguration('rosbridge_port'), value_type=int),
                 'address': LaunchConfiguration('rosbridge_address')}
    # Begrenzt, außer ausdrücklich false/0 (sonst hieße z. B. „True“ unbegrenzt)
    if not nein(LaunchConfiguration('themen_begrenzen').perform(context)):
        skript = os.path.join(get_package_prefix('rosbridge_server'), 'lib',
                              'rosbridge_server', 'rosbridge_websocket')
        fehlt = begrenzung_bekannt(skript)
        if fehlt:
            raise RuntimeError(
                'rosbridge_server ist zu alt für die Begrenzung (nötig ab 2.0.7; unbekannt: '
                + ', '.join(fehlt) + '). Sie würde still übergangen und die Verbindung zur App '
                'bliebe offen; nichts gestartet.')
        parameter.update({
            # topics_glob bewusst NICHT setzen: rosbridge vereinigt ihn mit beiden Listen.
            'topics_sub_glob': ParameterValue(glob_liste(APP_LESEN), value_type=str),
            'topics_pub_glob': ParameterValue(glob_liste(APP_SENDEN), value_type=str),
            'services_glob': ParameterValue('[]', value_type=str),
            'actions_glob': ParameterValue(glob_liste([KEINE_AKTION]), value_type=str),
        })
    return [Node(package='rosbridge_server', executable='rosbridge_websocket',
                 name='rosbridge_websocket', output='screen', parameters=[parameter])]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='Verbindung zur App (rosbridge) mitstarten. false nur für '
                        'Tests ohne rosbridge_server.'),
        DeclareLaunchArgument(
            'rosbridge_address', default_value='0.0.0.0',
            description='Bind-Adresse der Verbindung zur App.'),
        DeclareLaunchArgument(
            'rosbridge_port', default_value='9090',
            description='Port der Verbindung zur App (anders nur für Proben).'),
        DeclareLaunchArgument(
            'themen_begrenzen', default_value='true',
            description='Verbindung zur App auf die nötigen Themen begrenzen. false nur '
                        'ohne Antrieb (kartiersitzung.launch.py lehnt es mit Antrieb ab).'),

        # Beide Manager sind reine Beobachter/Persistenzschichten: kein
        # /map-Publisher, keine Nav2-Ziele, kein cmd_vel.
        _manager_launch('robot_map_manager', 'map_manager.launch.py'),
        _manager_launch('semantic_map_manager', 'semantic_map_manager.launch.py'),

        OpaqueFunction(function=_rosbridge),
    ])

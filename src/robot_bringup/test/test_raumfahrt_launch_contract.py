"""Vertrag der Startdateien der Raumfahrt (Handkartierung K-6b).

raumfahrt.launch.py bindet raumfahrt_basis.launch.py (Laser, Kreisel,
Radsensoren oder Antrieb, EKF; wie slam_lidar_hwt601.launch.py ohne
slam_toolbox) und raumfahrt_kern.launch.py ein („Karte ansehen“ im
app_modus raumfahrt, Wiederfinden, Nav2 ohne Recovery, Kollisionsmonitor
nur mit dem Laser, Fahrtor, safety_monitor, mission_manager).
Entscheidung Projektinhaber 07.12.2026 (docs/handkartierung/KONZEPT.md
10.6): Raumfahrten ohne Nahbereichssensoren und ohne Kamera.

Die Startbeschreibungen werden ausgewertet wie von ``ros2 launch``: der
Reihe nach Argumente, Prüfungen, Einbindungen, Bedingungen und Zeitstufen,
ohne einen Prozess zu starten. Der Vergleich mit slam_lidar_hwt601.launch.py,
nav_localized.launch.py, mission_manager.launch.py und
safety_monitor.launch.py hält die abgeschriebenen Teile gleich: Name,
Paket, Programm, Parameter, Umbenennungen, Argumente, Zeitstufe und die
Prozessangaben (Namensraum, ROS-Argumente, Präfix, Neustart, Umgebung,
SIGTERM-Frist). Einzige gewollte Abweichung der Basis: Radsensoren bzw.
Antrieb starten nach 24 s statt 15 s (getrennt geprüft).
"""
import copy
import dataclasses
from dataclasses import dataclass, field
import importlib.util
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest
import setuptools
import yaml

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from ament_index_python.packages import (  # noqa: E402
    PackageNotFoundError, get_package_prefix, get_package_share_directory)
from launch import LaunchContext, LaunchDescription  # noqa: E402
from launch.actions import (  # noqa: E402
    DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction,
    SetLaunchConfiguration, TimerAction)
from launch.launch_description_sources import PythonLaunchDescriptionSource  # noqa: E402
from launch.utilities import (  # noqa: E402
    normalize_to_list_of_substitutions, perform_substitutions)
from launch.utilities.type_utils import perform_typed_substitution  # noqa: E402
from launch_ros.actions import Node  # noqa: E402
from launch_ros.utilities import evaluate_parameters  # noqa: E402


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC = PACKAGE_ROOT.parent
LAUNCH = PACKAGE_ROOT / 'launch'
CONFIG = PACKAGE_ROOT / 'config'
RAUMFAHRT = LAUNCH / 'raumfahrt.launch.py'
BASIS = LAUNCH / 'raumfahrt_basis.launch.py'
KERN = LAUNCH / 'raumfahrt_kern.launch.py'
UEBERLAGE = CONFIG / 'nav2_raumfahrt.yaml'
KOLLISION = CONFIG / 'kollisionsmonitor_raumfahrt.yaml'
SLAM_HWT = SRC / 'amadeus_lidar_bringup' / 'launch' / 'slam_lidar_hwt601.launch.py'
STL27L = SRC / 'amadeus_lidar_bringup' / 'launch' / 'stl27l.launch.py'
NAV_LOKALISIERT = SRC / 'robot_navigation' / 'launch' / 'nav_localized.launch.py'
MISSION_START = SRC / 'mission_manager' / 'launch' / 'mission_manager.launch.py'
NOTAUS_START = SRC / 'safety_monitor' / 'launch' / 'safety_monitor.launch.py'
REAL = SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
HEILUNG = SRC / 'robot_navigation' / 'config' / 'nav2_params_self_healing.yaml'

# Für die Auswertung nötig (Pfade der Pakete, Version von rosbridge)
PAKETE = ('amadeus_lidar_bringup', 'robot_state_estimation', 'base_hardware',
          'robot_navigation', 'mission_manager', 'safety_monitor', 'robot_map_manager',
          'semantic_map_manager', 'rosbridge_server', 'vl53_near_field', 'robot_bringup')


def _fehlende_pakete():
    fehlt = []
    for paket in PAKETE:
        try:
            get_package_prefix(paket)
        except PackageNotFoundError:
            fehlt.append(paket)
    return fehlt


braucht_pakete = pytest.mark.skipif(
    bool(_fehlende_pakete()),
    reason='ROS-Umgebung mit den Paketen fehlt: ' + ', '.join(_fehlende_pakete()))

# --- Erwartete Knoten: (Name, Paket, Programm) -------------------------
BASIS_IMMER = {
    ('amadeus_stl27l', 'ldlidar_stl_ros2', 'ldlidar_stl_ros2_node'),
    ('stl27l_static_tf', 'tf2_ros', 'static_transform_publisher'),
    ('scan_vereinheitlichen', 'amadeus_lidar_bringup', 'scan_vereinheitlichen'),
    ('hwt601_shadow_reader', 'robot_state_estimation', 'hwt601_imu'),
    ('hwt601_shadow', 'robot_state_estimation', 'hwt601_shadow'),
    ('hwt601_mapping_ekf', 'robot_localization', 'ekf_node'),
}
NUR_LESEN = ('hwt601_encoder_shadow_reader', 'base_hardware', 'encoder_shadow_reader')
ANTRIEB = ('base_hardware', 'base_hardware', 'base_hardware')
KARTE_ANSEHEN = {
    ('karte_ansehen_map_server', 'nav2_map_server', 'map_server'),
    ('karte_ansehen_lifecycle', 'nav2_lifecycle_manager', 'lifecycle_manager'),
    ('robot_map_manager', 'robot_map_manager', 'robot_map_manager'),
    ('semantic_map_manager', 'semantic_map_manager', 'semantic_map_manager'),
    ('rosbridge_websocket', 'rosbridge_server', 'rosbridge_websocket'),
}
KERN_EIGEN = {
    ('amcl', 'nav2_amcl', 'amcl'),
    ('lifecycle_manager_amcl', 'nav2_lifecycle_manager', 'lifecycle_manager'),
    ('localization_guard', 'robot_navigation', 'localization_guard'),
    ('global_scan_localizer', 'robot_navigation', 'global_scan_localizer'),
    ('planner_server', 'nav2_planner', 'planner_server'),
    ('controller_server', 'nav2_controller', 'controller_server'),
    ('behavior_server', 'nav2_behaviors', 'behavior_server'),
    ('bt_navigator', 'nav2_bt_navigator', 'bt_navigator'),
    ('velocity_smoother', 'nav2_velocity_smoother', 'velocity_smoother'),
    ('lifecycle_manager_navigation', 'nav2_lifecycle_manager', 'lifecycle_manager'),
    ('collision_monitor', 'nav2_collision_monitor', 'collision_monitor'),
    ('lifecycle_manager_collision', 'nav2_lifecycle_manager', 'lifecycle_manager'),
    ('cmd_vel_mission_gate', 'robot_navigation', 'cmd_vel_mission_gate'),
    ('safety_monitor', 'safety_monitor', 'safety_monitor'),
    ('mission_manager', 'mission_manager', 'mission_manager'),
}
KERN_NAMEN = {name for name, _, _ in KERN_EIGEN}
# Zeitstaffel [s]; alle anderen Knoten starten sofort
ZEITEN = {
    'amcl': 4.0, 'lifecycle_manager_amcl': 4.0,
    'localization_guard': 7.0, 'global_scan_localizer': 7.0,
    'planner_server': 10.0, 'controller_server': 10.0, 'behavior_server': 10.0,
    'bt_navigator': 10.0, 'velocity_smoother': 10.0, 'lifecycle_manager_navigation': 10.0,
    'collision_monitor': 12.0, 'lifecycle_manager_collision': 12.0,
    'cmd_vel_mission_gate': 12.0, 'safety_monitor': 12.0, 'mission_manager': 12.0,
    'hwt601_encoder_shadow_reader': 24.0, 'base_hardware': 24.0,
}
# Radsensoren bzw. Antrieb: fest 24 s in der Raumfahrt, 15 s in der Vorlage
# slam_lidar_hwt601.launch.py; die Basis lehnt unter 20 s ab.
RADSENSOREN_S = 24.0
VORLAGE_S = 15.0
MIN_S = 20.0
NAV2_KNOTEN = ('controller_server', 'planner_server', 'behavior_server', 'bt_navigator',
               'velocity_smoother')
NAV2_UMBENENNUNGEN = {
    'planner_server': [],
    'controller_server': [('cmd_vel', 'cmd_vel_nav_raw')],
    'behavior_server': [('cmd_vel', 'cmd_vel_recovery_blocked')],
    'bt_navigator': [],
    'velocity_smoother': [('cmd_vel', 'cmd_vel_nav'), ('cmd_vel_smoothed', 'cmd_vel_smoothed')],
}
# Fahrtor: genau diese Schalter, ohne hwt601_active_drive (folgt antrieb)
FAHRTOR = {
    'require_localization': True,
    'allow_localization_search': False,
    'require_near_field': False,
    'room_motion_without_near_field': True,
    'require_hwt601_fusion': True,
    'hwt_development_contract': False,
    'allow_explore_mission': False,
    'allow_stage3_motion_diagnostic': False,
    'hwt_release_without_explorer': True,      # KONZEPT 10.22
}
VERBOTENE_PAKETE = {
    'slam_toolbox', 'vl53_near_field', 'depthai_ros_driver', 'depthai_examples', 'explore',
    'explore_lite', 'bt_orchestrator', 'teleop_twist_joy', 'joy', 'joy_linux',
    'robot_bringup', 'rtabmap_slam', 'rtabmap_ros'}
VERBOTENE_PROGRAMME = {
    'async_slam_toolbox_node', 'sync_slam_toolbox_node', 'localization_slam_toolbox_node',
    'lidar_odometry', 'vl53_near_field', 'explore', 'teleop_node', 'joy_node',
    'bt_orchestrator', 'oak_rectifier', 'stage3_motion_diagnostic', 'rueckfahr_kontur',
    'monitor_kontur', 'kartierdienst'}
VERBOTEN_IM_NAMEN = ('slam', 'vl53', 'oak', 'depthai', 'explore', 'teleop', 'joy',
                     'orchestrator', 'lidar_observer', 'kartierdienst', 'tf_map_odom')
ZUSATZ_MELDUNG = 'ZUSATZPARAMETER aktiv – nur für die Simulation'
# Laserebene über base_link (stl27l.launch.py tf_z)
LASER_Z = 0.66


# --- Auswertung wie ros2 launch, ohne Prozesse --------------------------
@dataclass
class Knoten:
    name: str
    paket: str
    programm: str
    parameter: list
    umbenennungen: list
    argumente: list
    zeit: float
    # Was ros2 launch außer Parametern noch an den Prozess gibt
    namensraum: tuple          # (geschobener Namensraum, eigener), sonst (None, None)
    ros_argumente: list        # None: keine
    praefix: str               # '' : keiner (z. B. kein gdb, kein Wrapper)
    neustart: bool             # respawn
    neustart_verzoegerung: float
    umgebung: list             # additional_env, None: keine
    umgebung_ersetzt: list     # env (ganze Umgebung ersetzt), None: nein
    sigterm_s: str             # sigterm_timeout

    @property
    def dateien(self):
        return [teil for teil in self.parameter if isinstance(teil, str)]

    @property
    def werte(self):
        """Alle Wörterbücher zusammen; spätere überschreiben frühere."""
        ergebnis = {}
        for teil in self.parameter:
            if isinstance(teil, dict):
                ergebnis.update(teil)
        return ergebnis


@dataclass
class Lauf:
    knoten: list = field(default_factory=list)
    meldungen: list = field(default_factory=list)
    kontext: LaunchContext = None
    # Jedes DeclareLaunchArgument, das die Auswertung trifft (auch in
    # eingebundenen Dateien): Name -> Vorgabe (Text) oder None
    deklariert: dict = field(default_factory=dict)

    def namen(self):
        return {k.name for k in self.knoten}

    def satz(self):
        return {(k.name, k.paket, k.programm) for k in self.knoten}

    def eins(self, name):
        treffer = [k for k in self.knoten if k.name == name]
        assert len(treffer) == 1, (name, len(treffer))
        return treffer[0]


def _text(kontext, teil):
    return perform_substitutions(kontext, normalize_to_list_of_substitutions(teil))


FEHLT = object()


def _feld(objekt, *namen):
    """Erstes vorhandene Attribut (Humble und Jazzy benennen manches anders)."""
    for name in namen:
        wert = getattr(objekt, name, FEHLT)
        if wert is not FEHLT:
            return wert
    raise AssertionError(f'{type(objekt).__name__} ohne {namen}: unbekannte launch-Fassung')


def _paare(kontext, paare):
    return None if paare is None else [(_text(kontext, a), _text(kontext, b))
                                       for a, b in paare]


def _knoten(eintrag, kontext, zeit):
    parameter = []
    for teil in evaluate_parameters(kontext, eintrag._Node__parameters):
        if isinstance(teil, Path):
            parameter.append(str(teil))
        elif isinstance(teil, dict):
            parameter.append(dict(teil))
        else:
            parameter.append(teil)
    prozess = _feld(eintrag, 'process_description', '_ExecuteLocal__process_description')
    namensraum = eintrag._Node__node_namespace
    ros_argumente = _feld(eintrag, '_Node__ros_arguments')
    return Knoten(
        name=_text(kontext, eintrag._Node__node_name),
        paket=_text(kontext, eintrag.node_package),
        programm=_text(kontext, eintrag.node_executable),
        parameter=parameter,
        umbenennungen=[(_text(kontext, a), _text(kontext, b))
                       for a, b in eintrag._Node__remappings],
        argumente=[_text(kontext, a) for a in (eintrag._Node__arguments or [])],
        zeit=zeit,
        # PushRosNamespace legt ros_namespace in den Kontext (launch_ros)
        namensraum=(kontext.launch_configurations.get('ros_namespace'),
                    None if namensraum is None else _text(kontext, namensraum)),
        ros_argumente=(None if ros_argumente is None
                       else [_text(kontext, a) for a in ros_argumente]),
        praefix=_text(kontext, _feld(prozess, 'prefix', '_Executable__prefix')),
        neustart=perform_typed_substitution(
            kontext, _feld(eintrag, '_ExecuteLocal__respawn', '_ExecuteProcess__respawn'),
            bool),
        neustart_verzoegerung=_feld(eintrag, '_ExecuteLocal__respawn_delay',
                                    '_ExecuteProcess__respawn_delay'),
        umgebung=_paare(kontext, _feld(prozess, 'additional_env',
                                       '_Executable__additional_env')),
        umgebung_ersetzt=_paare(kontext, _feld(prozess, 'env', '_Executable__env')),
        sigterm_s=_text(kontext, _feld(eintrag, '_ExecuteLocal__sigterm_timeout',
                                       '_ExecuteProcess__sigterm_timeout')))


def _besuchen(eintraege, kontext, zeit, lauf):
    for eintrag in eintraege:
        if isinstance(eintrag, LaunchDescription):
            _besuchen(eintrag.entities, kontext, zeit, lauf)
            continue
        bedingung = getattr(eintrag, 'condition', None)
        if bedingung is not None and not bedingung.evaluate(kontext):
            continue
        if isinstance(eintrag, TimerAction):
            periode = perform_typed_substitution(kontext, eintrag.period, float)
            _besuchen(eintrag.actions, kontext, zeit + periode, lauf)
        elif isinstance(eintrag, Node):
            lauf.knoten.append(_knoten(eintrag, kontext, zeit))
        elif isinstance(eintrag, LogInfo):
            lauf.meldungen.append(_text(kontext, eintrag.msg))
        elif isinstance(eintrag, (DeclareLaunchArgument, SetLaunchConfiguration)):
            if isinstance(eintrag, DeclareLaunchArgument):
                lauf.deklariert.setdefault(
                    eintrag.name, None if eintrag.default_value is None
                    else _text(kontext, eintrag.default_value))
            eintrag.execute(kontext)
        elif isinstance(eintrag, (IncludeLaunchDescription, OpaqueFunction)):
            _besuchen(eintrag.execute(kontext) or [], kontext, zeit, lauf)
        else:
            raise AssertionError(f'unbekannter Starteintrag {eintrag!r}')


def _auswerten(datei, lauf=None, **argumente):
    """Wie ``ros2 launch DATEI name:=wert ...``; startet nichts."""
    lauf = Lauf() if lauf is None else lauf
    lauf.kontext = LaunchContext()
    einbindung = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(datei)),
        launch_arguments=list(argumente.items()))
    _besuchen([einbindung], lauf.kontext, 0.0, lauf)
    return lauf


def _raumfahrt(karte, lauf=None, **mehr):
    argumente = {'karte': karte, 'stillstand_bestaetigt': 'true'}
    argumente.update(mehr)
    return _auswerten(RAUMFAHRT, lauf, **argumente)


def _modul(pfad):
    spec = importlib.util.spec_from_file_location(pfad.name.replace('.', '_'), pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _share(paket, *teile):
    return os.path.join(get_package_share_directory(paket), *teile)


def _mischen(basis, oben):
    for schluessel, wert in oben.items():
        if isinstance(wert, dict) and isinstance(basis.get(schluessel), dict):
            _mischen(basis[schluessel], wert)
        else:
            basis[schluessel] = wert
    return basis


@pytest.fixture(scope='module')
def karte(tmp_path_factory):
    """Gespielte Kartendatei; die Startdateien prüfen nur, dass sie da ist."""
    ordner = tmp_path_factory.mktemp('fassung')
    (ordner / 'map.pgm').write_bytes(b'P5\n1 1\n255\n\xfe')
    datei = ordner / 'map.yaml'
    datei.write_text('image: map.pgm\nresolution: 0.03\norigin: [0.0, 0.0, 0.0]\n'
                     'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    return str(datei)


@pytest.fixture
def zusatz(tmp_path):
    datei = tmp_path / 'simulation.yaml'
    datei.write_text('{}\n')
    return str(datei)


# --- (1) Knotensatz -------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_knotensatz_mit_und_ohne_antrieb(karte, antrieb):
    lauf = _raumfahrt(karte, antrieb=antrieb)
    erwartet = (BASIS_IMMER | KARTE_ANSEHEN | KERN_EIGEN
                | {ANTRIEB if antrieb == 'true' else NUR_LESEN})
    assert lauf.satz() == erwartet
    assert len(lauf.knoten) == len(erwartet)          # jeder Knoten genau einmal
    for k in lauf.knoten:
        assert k.zeit == ZEITEN.get(k.name, 0.0), k.name


@braucht_pakete
def test_app_dienste_und_rosbridge_werden_durchgereicht(karte):
    voll = BASIS_IMMER | KARTE_ANSEHEN | KERN_EIGEN | {NUR_LESEN}
    bruecke = ('rosbridge_websocket', 'rosbridge_server', 'rosbridge_websocket')
    assert _raumfahrt(karte, rosbridge='false').satz() == voll - {bruecke}
    kartenserver = ('karte_ansehen_map_server', 'karte_ansehen_lifecycle')
    ohne_app = {k for k in KARTE_ANSEHEN if k[0] not in kartenserver}
    assert _raumfahrt(karte, app_dienste='false').satz() == voll - ohne_app


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_basis_und_kern_einzeln(karte, antrieb):
    basis = _auswerten(BASIS, antrieb=antrieb, stillstand_bestaetigt='true')
    assert basis.satz() == BASIS_IMMER | {ANTRIEB if antrieb == 'true' else NUR_LESEN}
    kern = _auswerten(KERN, karte=karte, antrieb=antrieb)
    assert kern.satz() == KARTE_ANSEHEN | KERN_EIGEN


# --- (2) Radsensoren oder Antrieb, abgeschrieben aus slam_lidar_hwt601 ----
def _vorlage(antrieb, **mehr):
    """slam_lidar_hwt601.launch.py mit der Verzögerung der Raumfahrt (24 s).

    Mit derselben Verzögerung muss die Vorlage genau die Knoten der Basis
    liefern (alles außer slam_toolbox und dem LiDAR-Beobachter); dass die
    Vorlage selbst 15 s nimmt, prüft test_radsensoren_oder_antrieb_nach_24_s.
    """
    return _auswerten(SLAM_HWT, active_drive=antrieb, operator_stationary_confirmed='true',
                      encoder_shadow_start_delay_s=str(RADSENSOREN_S), **mehr)


BREMSEN_MS = 100


def _ohne_eigenes(knoten, heilung=False):
    """Antrieb der Raumfahrt ohne seine gewollten Abweichungen von der Vorlage: die
    Bremszeit (K-6j, 11.12.2026) und die Selbstheilung der Radsensoren mit ihrer
    Stillstand-Meldung (KONZEPT 10.42; ohne sensorheilung ausdrücklich false und
    leer). Der Antrieb der Raumfahrt bremst mit 100 ms statt 400 ms aus
    base_hardware_params.yaml, weil die Räder sonst beim Langsamerwerden nur
    träge folgen (K-6i: 1,6 s Verzug)."""
    if knoten.name != ANTRIEB[0]:
        return knoten
    parameter = copy.deepcopy(knoten.parameter)
    eigene = [p for p in parameter if isinstance(p, dict) and 'decel_ms' in p]
    assert len(eigene) == 1 and eigene[0].pop('decel_ms') == BREMSEN_MS, knoten.parameter
    assert eigene[0].pop('encoder_selbstheilung') is heilung, knoten.parameter
    assert bool(eigene[0].pop('stillstand_topic')) is heilung, knoten.parameter
    return dataclasses.replace(knoten, parameter=parameter)


@braucht_pakete
def test_bremszeit_der_raumfahrt(karte):
    """K-6j: decel_ms 100 nur im Antrieb der Raumfahrt, fest in der Basis; das Produkt
    und die Vorlage (slam_lidar_hwt601.launch.py) behalten 400 ms."""
    eigen = _raumfahrt(karte, antrieb='true', hwt601_accel_ms='100')
    assert eigen.eins(ANTRIEB[0]).werte['decel_ms'] == BREMSEN_MS
    assert eigen.eins(ANTRIEB[0]).werte['accel_ms'] == 100
    vorlage = _vorlage('true', hwt601_accel_ms='100')
    assert 'decel_ms' not in vorlage.eins(ANTRIEB[0]).werte
    produkt = yaml.safe_load((SRC / 'base_hardware' / 'config'
                              / 'base_hardware_params.yaml').read_text(encoding='utf-8'))
    assert produkt['base_hardware']['ros__parameters']['decel_ms'] == 400
    quelle = BASIS.read_text(encoding='utf-8')
    assert f'BREMSEN_MS = {BREMSEN_MS}\n' in quelle
    assert quelle.count("'decel_ms': BREMSEN_MS,") == 1
    # ohne Antrieb liest die Raumfahrt die Radsensoren nur; dort gibt es keine Bremszeit
    lesend = _raumfahrt(karte, antrieb='false')
    assert 'decel_ms' not in lesend.eins(NUR_LESEN[0]).werte


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('rampe', ['2000', '1500', '100'])
def test_antriebsteil_gleich_slam_lidar_hwt601(karte, antrieb, rampe):
    eigen = _raumfahrt(karte, antrieb=antrieb, hwt601_accel_ms=rampe)
    vorlage = _vorlage(antrieb, hwt601_accel_ms=rampe)
    da, weg = ((ANTRIEB[0], NUR_LESEN[0]) if antrieb == 'true'
               else (NUR_LESEN[0], ANTRIEB[0]))
    assert weg not in eigen.namen()
    # Name, Paket, Programm, Parameter, Umbenennungen, Prozessangaben und
    # (bei gleicher Verzögerung) Zeitstufe; Abweichungen: Bremszeit und Selbstheilung
    assert _ohne_eigenes(eigen.eins(da)) == vorlage.eins(da)
    if antrieb == 'true':
        werte = eigen.eins(da).werte
        assert werte['dry_run'] is False and werte['allow_rs485'] is True
        assert werte['accel_ms'] == int(rampe) and werte['publish_tf'] is False
    else:
        assert eigen.eins(da).umbenennungen == [('/shadow/hwt601/wheel_odom_raw',
                                                 '/fusion/hwt601/wheel_odom_raw')]


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_basis_ist_slam_lidar_hwt601_ohne_slam(antrieb):
    eigen = _auswerten(BASIS, antrieb=antrieb, stillstand_bestaetigt='true')
    vorlage = _vorlage(antrieb)
    assert vorlage.namen() - {'slam_toolbox', 'hwt601_lidar_observer'} == eigen.namen()
    for k in eigen.knoten:
        # Alle Felder: auch Namensraum, ROS-Argumente, Präfix, Neustart,
        # Umgebung und SIGTERM-Frist
        assert _ohne_eigenes(k) == vorlage.eins(k.name), k.name
    # Der Kreisel bekommt den bestätigten Stillstand als echten Wahrheitswert
    assert eigen.eins('hwt601_shadow').werte['operator_stationary_confirmed'] is True


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_radsensoren_oder_antrieb_nach_24_s(karte, antrieb):
    """Gewollte Abweichung von slam_lidar_hwt601.launch.py (Kopf der Basis); seit K-6j
    dazu die Bremszeit des Antriebs (test_bremszeit_der_raumfahrt)."""
    da = ANTRIEB[0] if antrieb == 'true' else NUR_LESEN[0]
    lauf = _raumfahrt(karte, antrieb=antrieb)
    assert lauf.eins(da).zeit == RADSENSOREN_S
    assert lauf.kontext.launch_configurations['encoder_start_verzoegerung_s'] == '24.0'
    # Erst wenn der Startstoß des Kerns (bis 12 s) vorbei ist
    assert max(k.zeit for k in lauf.knoten if k.name != da) == 12.0 < MIN_S
    # Basis allein: Vorgabe 24 s, Untergrenze 20 s
    basis = _auswerten(BASIS, antrieb=antrieb, stillstand_bestaetigt='true')
    assert basis.eins(da).zeit == RADSENSOREN_S
    grenze = _auswerten(BASIS, antrieb=antrieb, stillstand_bestaetigt='true',
                        encoder_start_verzoegerung_s='20')
    assert grenze.eins(da).zeit == MIN_S
    # Die Vorlage nimmt 15 s; sonst sind beide gleich (Tests oben)
    vorlage = _auswerten(SLAM_HWT, active_drive=antrieb, operator_stationary_confirmed='true')
    assert vorlage.eins(da).zeit == VORLAGE_S
    assert dataclasses.replace(_ohne_eigenes(lauf.eins(da)), zeit=VORLAGE_S) == vorlage.eins(da)
    # Fest von oben, nicht von der Kommandozeile (dort lehnt die Vorprüfung ab)
    quelle = RAUMFAHRT.read_text(encoding='utf-8')
    assert "ENCODER_START_S = '24.0'" in quelle
    assert "'encoder_start_verzoegerung_s': ENCODER_START_S," in quelle
    basis_modul = _modul(BASIS)
    assert basis_modul.VERZOEGERUNG_S == '24.0' and basis_modul.MIN_VERZOEGERUNG_S == MIN_S


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_kein_neustart_kein_praefix(karte, antrieb):
    # Jeder Knoten des Kerns (und der Basis): kein respawn - ein gestorbener
    # Knoten der Schutzkette kommt nicht still wieder -, kein Präfix (gdb,
    # Wrapper), kein Namensraum, keine eigene Umgebung, SIGTERM-Frist wie
    # launch sie vorgibt.
    for lauf in (_raumfahrt(karte, antrieb=antrieb), _auswerten(KERN, karte=karte,
                                                                antrieb=antrieb)):
        assert lauf.knoten
        for k in lauf.knoten:
            assert k.neustart is False and k.neustart_verzoegerung is None, k.name
            assert k.praefix == '', k.name
            assert k.namensraum == (None, None) and k.ros_argumente is None, k.name
            assert k.umgebung is None and k.umgebung_ersetzt is None, k.name
            assert k.sigterm_s == '5', k.name


# --- (3) Was nicht startet ---------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_kein_slam_keine_nahbereichssensoren_keine_kamera(karte, antrieb):
    lauf = _raumfahrt(karte, antrieb=antrieb)
    for k in lauf.knoten:
        assert k.paket not in VERBOTENE_PAKETE, k
        assert k.programm not in VERBOTENE_PROGRAMME, k
        for wort in VERBOTEN_IM_NAMEN:
            assert wort not in k.name, k
    # Genau ein statischer TF: die gemessene Montagepose des Lasers
    tf = [k for k in lauf.knoten if k.programm == 'static_transform_publisher']
    assert [k.name for k in tf] == ['stl27l_static_tf']
    argumente = tf[0].argumente
    assert argumente[argumente.index('--frame-id') + 1] == 'base_link'
    assert argumente[argumente.index('--child-frame-id') + 1] == 'laser_frame'
    # ... und zwar genau die Vorgaben von stl27l.launch.py (gemessen)
    for achse, wert in (('x', '0.245'), ('y', '0.0'), ('z', '0.660'), ('roll', '0.0'),
                        ('pitch', '0.0'), ('yaw', '1.5708')):
        assert argumente[argumente.index(f'--{achse}') + 1] == wert, achse
        assert lauf.deklariert[f'tf_{achse}'] == wert, achse
    # Niemand außer dem Kollisionsmonitor (über seine Datei) schreibt auf /cmd_vel
    for k in lauf.knoten:
        for _, ziel in k.umbenennungen:
            assert ziel.lstrip('/') != 'cmd_vel', k


# --- (4) Genau ein Kartenserver, App im Modus raumfahrt ---------------------
@braucht_pakete
@pytest.mark.parametrize('von_hand', [None, 'handkartierung'])
def test_ein_kartenserver_und_app_modus_raumfahrt(karte, von_hand):
    argumente = {} if von_hand is None else {'app_modus': von_hand}
    laeufe = [_auswerten(KERN, karte=karte, **argumente)]
    if von_hand is None:
        laeufe.append(_raumfahrt(karte))
    else:
        # raumfahrt.launch.py nimmt app_modus von der Kommandozeile gar nicht an
        with pytest.raises(RuntimeError, match='Argument app_modus:= nimmt die Raumfahrt '
                                               'nicht an'):
            _raumfahrt(karte, **argumente)
    for lauf in laeufe:
        server = [k for k in lauf.knoten if k.programm == 'map_server']
        assert [(k.name, k.paket) for k in server] == [('karte_ansehen_map_server',
                                                        'nav2_map_server')]
        assert server[0].werte['yaml_filename'] == karte
        # Fest raumfahrt, auch gegen die Kommandozeile
        assert lauf.kontext.launch_configurations['app_modus'] == 'raumfahrt'
        dienste = _modul(LAUNCH / 'app_dienste.launch.py')
        bruecke = lauf.eins('rosbridge_websocket').werte
        assert bruecke['topics_sub_glob'] == dienste.glob_liste(
            dienste.APP_LESEN + dienste.RAUMFAHRT_LESEN)
        assert bruecke['topics_pub_glob'] == dienste.glob_liste(
            dienste.APP_SENDEN + dienste.RAUMFAHRT_SENDEN)
        assert bruecke['services_glob'] == '[]'


# --- (5) Fahrtor -------------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_fahrtor_genau_diese_schalter_als_echte_wahrheitswerte(karte, antrieb):
    for lauf in (_raumfahrt(karte, antrieb=antrieb),
                 _auswerten(KERN, karte=karte, antrieb=antrieb)):
        tor = lauf.eins('cmd_vel_mission_gate')
        assert tor.parameter == [dict(FAHRTOR, hwt601_active_drive=antrieb == 'true')]
        for name, wert in tor.parameter[0].items():
            assert type(wert) is bool, name
        assert tor.umbenennungen == [] and tor.zeit == 12.0


@braucht_pakete
def test_fahrtor_nimmt_die_schalter_beim_start_an():
    tor = pytest.importorskip('robot_navigation.cmd_vel_mission_gate')
    # Zeitlimit des Lasers: Vorgabe des Tors (der Kern setzt es nicht)
    assert tor.room_motion_without_near_field_checked(
        FAHRTOR['room_motion_without_near_field'], FAHRTOR['require_near_field'],
        FAHRTOR['require_localization'], 0.8) is True


# --- (6) mission_manager und safety_monitor -----------------------------------
@braucht_pakete
def test_mission_manager_wie_sein_start_mit_raumfahrt(karte):
    eigen = _raumfahrt(karte).eins('mission_manager')
    vorlage = _auswerten(MISSION_START, enable_real_go_to_room='true',
                         cancel_go_to_room_on_estop='true').eins('mission_manager')
    baum = _share('mission_manager', 'behavior_trees', 'navigate_to_pose_raumfahrt.xml')
    # Wie der eigene Start, nur mit dem Baum der Raumfahrt (Umfahren
    # Schritt a, KONZEPT 10.11) statt seiner Vorgabe ohne Recovery
    assert vorlage.werte['go_to_room_behavior_tree'].endswith(
        'navigate_to_pose_no_recovery.xml')
    mit_baum = [dict(teil, go_to_room_behavior_tree=baum) if isinstance(teil, dict)
                and 'go_to_room_behavior_tree' in teil else teil
                for teil in vorlage.parameter]
    assert eigen == dataclasses.replace(vorlage, zeit=12.0, parameter=mit_baum)
    assert eigen.dateien == [_share('mission_manager', 'config', 'mission_catalog.yaml')]
    assert eigen.werte == {
        'enable_real_explore': False,
        'enable_real_go_to_room': True,
        'navigate_to_pose_action': '/navigate_to_pose',
        'go_to_room_behavior_tree': baum,
        'require_localization_for_real_go_to_room': True,
        'cancel_go_to_room_on_estop': True,
    }
    for name in ('enable_real_explore', 'enable_real_go_to_room',
                 'require_localization_for_real_go_to_room', 'cancel_go_to_room_on_estop'):
        assert type(eigen.werte[name]) is bool, name


@braucht_pakete
def test_safety_monitor_wie_sein_start(karte):
    eigen = _raumfahrt(karte).eins('safety_monitor')
    vorlage = _auswerten(NOTAUS_START).eins('safety_monitor')
    assert eigen == dataclasses.replace(vorlage, zeit=12.0)


# --- (7) Kollisionsmonitor nur mit dem Laser ------------------------------------
@braucht_pakete
def test_kollisionsmonitor_nur_mit_der_laserdatei(karte):
    lauf = _raumfahrt(karte)
    monitor = lauf.eins('collision_monitor')
    assert monitor.parameter == [str(KOLLISION)]
    assert KOLLISION.is_file()
    assert monitor.umbenennungen == [] and monitor.zeit == 12.0
    assert lauf.eins('lifecycle_manager_collision').parameter == [
        {'autostart': True, 'node_names': ('collision_monitor',)}]
    # Keine Datei der Nahbereichssensoren, nirgends
    for k in lauf.knoten:
        for datei in k.dateien:
            assert 'vl53' not in datei, (k.name, datei)


# --- (8) Nav2 und Wiederfinden ----------------------------------------------------
@braucht_pakete
def test_nav2_mit_realprofil_und_ueberlage(karte):
    lauf = _raumfahrt(karte)
    real = _share('robot_navigation', 'config', 'nav2_params_real.yaml')
    baum = _share('mission_manager', 'behavior_trees', 'navigate_to_pose_raumfahrt.xml')
    for name, umbenennungen in NAV2_UMBENENNUNGEN.items():
        k = lauf.eins(name)
        erwartet = [real, str(UEBERLAGE)]
        if name == 'bt_navigator':
            erwartet.append({'default_nav_to_pose_bt_xml': baum})
        assert k.parameter == erwartet, name
        assert k.umbenennungen == umbenennungen, name
        assert k.zeit == 10.0, name
    assert lauf.eins('lifecycle_manager_navigation').parameter == [
        {'autostart': True, 'node_names': NAV2_KNOTEN}]
    # Gleicher Baum für bt_navigator und Raumauftrag
    assert lauf.eins('mission_manager').werte['go_to_room_behavior_tree'] == baum


@braucht_pakete
def test_baum_plant_neu_und_wartet_nur_im_stand():
    """Umfahren Schritt a (KONZEPT 10.11): Neuplanung, Warten, sonst nichts."""
    baum = Path(_share('mission_manager', 'behavior_trees',
                       'navigate_to_pose_raumfahrt.xml'))
    assert baum.is_file()
    wurzel = ET.parse(baum).getroot()
    elemente = [e.tag for e in wurzel.iter()]
    assert {'ComputePathToPose', 'FollowPath', 'IsPathValid', 'RateController',
            'RecoveryNode', 'Wait', 'ClearEntireCostmap'} <= set(elemente)
    # Keine Recovery, die Amadeus bewegt; kein Leeren während der Fahrt
    for verboten in ('Spin', 'BackUp', 'DriveOnHeading', 'AssistedTeleop',
                     'RoundRobin', 'ClearCostmapAroundRobot', 'ClearCostmapExceptRegion'):
        assert verboten not in elemente, verboten
    # Zu Beginn genau einmal die globale Kostenkarte leeren, dann der RecoveryNode
    oben = wurzel.find('BehaviorTree')[0]
    assert oben.tag == 'Sequence'
    leeren, wiederholen = list(oben)
    assert leeren.tag == 'ClearEntireCostmap'
    assert leeren.get('service_name') == 'global_costmap/clear_entirely_global_costmap'
    assert elemente.count('ClearEntireCostmap') == 1
    assert wiederholen.find('.//ClearEntireCostmap') is None
    # Genau ein Wait, genau ein RecoveryNode, begrenzte Versuche
    assert elemente.count('Wait') == 1 and elemente.count('RecoveryNode') == 1
    assert wiederholen.tag == 'RecoveryNode'
    assert int(wiederholen.get('number_of_retries')) == 4
    fahren, nur_wenn = list(wiederholen)
    assert fahren.tag == 'PipelineSequence' and nur_wenn.tag == 'Sequence'
    # Gewartet wird nur, wenn der Weg wirklich versperrt ist
    pruefung, warten = list(nur_wenn)
    assert pruefung.tag == 'Inverter' and [k.tag for k in pruefung] == ['IsPathValid']
    assert warten.tag == 'Wait' and 0 < float(warten.get('wait_duration')) <= 5
    # Weg zweimal je Sekunde prüfen (wie die globale Kostenkarte, 2 Hz);
    # neu geplant wird nur bei ungültigem Weg
    takt = fahren.find('RateController')
    assert float(takt.get('hz')) == 2.0
    assert takt.find('Fallback/ReactiveSequence/IsPathValid') is not None
    assert takt.find('Fallback/ComputePathToPose').get('planner_id') == 'GridBased'
    assert fahren.find('FollowPath').get('controller_id') == 'FollowPath'


@braucht_pakete
def test_alter_baum_ohne_recovery_bleibt_als_rueckfall():
    baum = Path(_share('mission_manager', 'behavior_trees',
                       'navigate_to_pose_no_recovery.xml'))
    assert baum.is_file()
    elemente = {e.tag for e in ET.parse(baum).iter()}
    for recovery in ('Spin', 'BackUp', 'Wait', 'RecoveryNode'):
        assert recovery not in elemente, recovery


@braucht_pakete
def test_regler_und_glaetter_wie_nav_real_kette(karte):
    eigen = _raumfahrt(karte)
    vorlage = _auswerten(NAV_LOKALISIERT, map=karte, oak='false')
    for name in ('controller_server', 'velocity_smoother'):
        assert eigen.eins(name).umbenennungen == vorlage.eins(name).umbenennungen, name
    # Im Kern gibt es keinen zweiten Kartenserver und kein statisches map -> odom
    assert 'map_server' not in eigen.namen() and 'tf_map_odom' not in eigen.namen()


@braucht_pakete
def test_wiederfinden_wie_nav_localized(karte):
    eigen = _raumfahrt(karte)
    vorlage = _auswerten(NAV_LOKALISIERT, map=karte, oak='false')
    for name in ('amcl', 'lifecycle_manager_amcl', 'localization_guard',
                 'global_scan_localizer'):
        assert eigen.eins(name) == vorlage.eins(name), name
    assert eigen.eins('localization_guard').werte == {
        'auto_global_localization': True, 'require_global_scan_match': True}


# --- (9) Überlage der Kostenkarten ----------------------------------------------
def test_ueberlage_nur_die_ebenen_der_kostenkarten():
    ueberlage = yaml.safe_load(UEBERLAGE.read_text(encoding='utf-8'))
    heilung = yaml.safe_load(HEILUNG.read_text(encoding='utf-8'))
    lidar = heilung['local_costmap']['local_costmap']['ros__parameters']['lidar_layer']
    assert ueberlage == {
        # Feine Felder (KONZEPT 10.31): lokal 2,5 statt 5 cm
        'local_costmap': {'local_costmap': {'ros__parameters': {
            'resolution': 0.025,
            'plugins': ['lidar_layer', 'inflation_layer'],
            'lidar_layer': lidar}}},
        'global_costmap': {'global_costmap': {'ros__parameters': {
            'update_frequency': 2.0,
            'plugins': ['static_layer', 'lidar_layer', 'inflation_layer'],
            'lidar_layer': dict(lidar, footprint_clearing_enabled=True)}}},
        # Umfahren Schritt a: Frist ohne Fortschritt 10 s statt 30 s; nach
        # K-6i: der Regler bremst sich nicht mehr an der gemessenen Drehrate aus
        'controller_server': {'ros__parameters': {
            'progress_checker': {'movement_time_allowance': 10.0},
            'FollowPath': {'max_angular_accel': 20.0}}},
    }


def test_ueberlage_auf_dem_realprofil():
    real = yaml.safe_load(REAL.read_text(encoding='utf-8'))
    gemischt = _mischen(yaml.safe_load(REAL.read_text(encoding='utf-8')),
                        yaml.safe_load(UEBERLAGE.read_text(encoding='utf-8')))
    lokal = gemischt['local_costmap']['local_costmap']['ros__parameters']
    glob = gemischt['global_costmap']['global_costmap']['ros__parameters']
    for kosten, ebenen in ((lokal, ['lidar_layer', 'inflation_layer']),
                           (glob, ['static_layer', 'lidar_layer', 'inflation_layer'])):
        assert kosten['plugins'] == ebenen
        for ebene in ebenen:
            assert 'plugin' in kosten[ebene], ebene       # Block vorhanden
    # Einzige Quelle neuer Hindernisse: der vereinheitlichte Laser, lokal
    # und seit Umfahren Schritt a (KONZEPT 10.11) auch global
    for laser in (lokal['lidar_layer'], glob['lidar_layer']):
        assert laser['observation_sources'] == 'lidar'
        assert laser['lidar']['topic'] == '/scan_normiert'
        assert laser['lidar']['data_type'] == 'LaserScan'
        assert (laser['lidar']['min_obstacle_height'] <= LASER_Z
                <= laser['lidar']['max_obstacle_height'])
    # Lokal schützt die Ebene und löscht nichts unter der Kontur; global plant sie nur
    assert lokal['lidar_layer']['footprint_clearing_enabled'] is False
    assert glob['lidar_layer']['footprint_clearing_enabled'] is True
    assert glob['lidar_layer']['lidar'] == lokal['lidar_layer']['lidar']
    assert "default_value='0.660'" in STL27L.read_text(encoding='utf-8')
    # Unverändert aus dem Realprofil: Tempo, keine Rückwärtsfahrt, Polsterung;
    # im Regler nur die Frist ohne Fortschritt (10 s statt 30 s, Umfahren a)
    for schluessel in ('velocity_smoother', 'planner_server',
                       'behavior_server', 'bt_navigator', 'amcl'):
        assert gemischt[schluessel] == real[schluessel], schluessel
    regler = copy.deepcopy(gemischt['controller_server'])
    pruefer = regler['ros__parameters']['progress_checker']
    assert real['controller_server']['ros__parameters']['progress_checker'][
        'movement_time_allowance'] == 30.0
    assert pruefer['movement_time_allowance'] == 10.0
    pruefer['movement_time_allowance'] = 30.0
    # Nach K-6i (11.12.2026): RPP begrenzt den Drehbefehl auf /odom
    # +/- max_angular_accel x 0,05 s. Mit 2,0 (0,1 rad/s) lief der Befehl beim
    # Richtungswechsel der gemessenen Drehrate hinterher; mit 20,0 (1,0 rad/s)
    # greift die Grenze bei 0,2 rad/s Drehrate und 20 Hz nie. Die Rampe bleibt
    # der Glaetter.
    folgen = regler['ros__parameters']['FollowPath']
    echt = real['controller_server']['ros__parameters']
    assert echt['FollowPath']['max_angular_accel'] == 2.0
    assert folgen['max_angular_accel'] == 20.0
    grenze_je_takt = folgen['max_angular_accel'] / echt['controller_frequency']
    assert grenze_je_takt >= 2 * max(
        folgen['rotate_to_heading_angular_vel'],
        gemischt['velocity_smoother']['ros__parameters']['max_velocity'][2])
    folgen['max_angular_accel'] = 2.0
    # Vorausschau des Reglers bleibt die Vorgabe (1,0 s): 2,5 s hielt beim
    # Drehen an der Labortür an (Simulation flur_engstelle, 10.12.2026)
    assert 'max_allowed_time_to_collision_up_to_carrot' not in regler[
        'ros__parameters']['FollowPath']
    assert regler == real['controller_server']
    # Globale Kostenkarte: 2 Hz statt 1 Hz
    assert real['global_costmap']['global_costmap']['ros__parameters'][
        'update_frequency'] == 1.0
    assert glob['update_frequency'] == 2.0
    assert gemischt['velocity_smoother']['ros__parameters']['min_velocity'][0] == 0.0
    assert gemischt['velocity_smoother']['ros__parameters']['max_velocity'][0] == 0.12
    assert gemischt['controller_server']['ros__parameters']['FollowPath'][
        'allow_reversing'] is False
    for name in ('footprint', 'footprint_padding', 'inflation_layer'):
        assert lokal[name] == real['local_costmap']['local_costmap']['ros__parameters'][name]
    # Feine Felder (KONZEPT 10.31): lokal 2,5 statt 5 cm, nur in diesem Profil;
    # das Realprofil und die globale Kostenkarte bleiben bei 5 cm
    assert real['local_costmap']['local_costmap']['ros__parameters']['resolution'] == 0.05
    assert lokal['resolution'] == 0.025
    assert glob.get('resolution', real['global_costmap']['global_costmap'][
        'ros__parameters']['resolution']) == 0.05
    # Polsterung global wie im Realprofil (0,60 wie in der Selbstheilung blieb
    # im schmalen Flur hängen, Simulation flur_engstelle 10.12.2026)
    for name in ('robot_radius', 'static_layer', 'inflation_layer', 'track_unknown_space'):
        assert glob[name] == real['global_costmap']['global_costmap']['ros__parameters'][name]


# --- (10) Zusatzparameter nur für die Simulation des Kerns -----------------------
@braucht_pakete
def test_zusatzparameter_zuletzt_an_jedem_knoten_des_kerns(karte, zusatz):
    # Nur der Kern allein (Simulation mit gespielten Geräten) nimmt ihn an
    ohne = _auswerten(KERN, karte=karte)
    mit = _auswerten(KERN, karte=karte, zusatz_parameter=zusatz)
    assert mit.namen() == ohne.namen() and KERN_NAMEN <= mit.namen()
    for k in mit.knoten:
        vorher = ohne.eins(k.name)
        if k.name in KERN_NAMEN:
            assert k.parameter == vorher.parameter + [zusatz], k.name
        else:
            assert k == vorher, k.name
    assert [m for m in mit.meldungen if ZUSATZ_MELDUNG in m] == [f'{ZUSATZ_MELDUNG}: {zusatz}']
    assert not [m for m in ohne.meldungen if 'ZUSATZPARAMETER' in m]
    for k in ohne.knoten:
        assert 'simulation.yaml' not in str(k.parameter), k.name


@braucht_pakete
@pytest.mark.parametrize('wert', ['DATEI', 'simulation.yaml', '/nirgends/simulation.yaml', ' ',
                                  ''])
def test_raumfahrt_lehnt_zusatzparameter_ab(karte, zusatz, wert):
    # Der echte Start auf dem Jetson: jeder Wert bricht ab, auch eine
    # vorhandene Datei und auch ein leerer, bevor irgendetwas startet (auch
    # der Laser).
    wert = zusatz if wert == 'DATEI' else wert
    for antrieb in ('false', 'true'):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match='zusatz_parameter nur für die Simulation des '
                                               'Kerns; nichts gestartet'):
            _raumfahrt(karte, lauf, antrieb=antrieb, zusatz_parameter=wert)
        assert lauf.knoten == [] and lauf.meldungen == []


@braucht_pakete
def test_raumfahrt_gibt_dem_kern_keinen_zusatzparameter(karte):
    lauf = _raumfahrt(karte)
    # fest leer an den Kern (Einbindung), nicht von der Kommandozeile
    assert lauf.kontext.launch_configurations['zusatz_parameter'] == ''
    assert not [m for m in lauf.meldungen if 'ZUSATZPARAMETER' in m]
    for name in KERN_NAMEN:
        assert all(not (isinstance(teil, str) and teil.endswith('simulation.yaml'))
                   for teil in lauf.eins(name).parameter), name
    quelle = RAUMFAHRT.read_text(encoding='utf-8')
    assert "'zusatz_parameter': ''," in quelle
    deklariert = {e.name for e in _modul(RAUMFAHRT).generate_launch_description().entities
                  if isinstance(e, DeclareLaunchArgument)}
    # Beide gibt es oben nicht; die Vorprüfung lehnt sie ab
    assert not deklariert & {'zusatz_parameter', 'encoder_start_verzoegerung_s'}


# --- (11) Falsche Argumente brechen ab, bevor etwas startet ------------------------
WEG = object()
FEHLER_RAUMFAHRT = [
    ({'karte': WEG}, 'karte:= braucht'),
    ({'karte': ''}, 'karte:= braucht'),
    ({'karte': 'map.yaml'}, 'karte:= braucht'),
    ({'karte': '/nirgends/map.yaml'}, 'karte:= braucht'),
    ({'antrieb': 'ja'}, 'antrieb:= muss true oder false'),
    ({'antrieb': 'True'}, 'antrieb:= muss true oder false'),
    ({'antrieb': '1'}, 'antrieb:= muss true oder false'),
    ({'antrieb': ''}, 'antrieb:= muss true oder false'),
    ({'stillstand_bestaetigt': WEG}, 'Nullpunkt'),
    ({'stillstand_bestaetigt': 'false'}, 'Nullpunkt'),
    ({'stillstand_bestaetigt': 'True'}, 'Nullpunkt'),
    ({'stillstand_bestaetigt': 'ja'}, 'Nullpunkt'),
    ({'hwt601_accel_ms': '99'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': '2001'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': '0'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': '-500'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': '1500.0'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': 'sanft'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': ''}, 'hwt601_accel_ms'),
    # Nur die Simulation des Kerns nimmt eine Parameterdatei an
    ({'zusatz_parameter': 'simulation.yaml'}, 'zusatz_parameter nur für die Simulation'),
    ({'zusatz_parameter': '/nirgends/simulation.yaml'},
     'zusatz_parameter nur für die Simulation'),
    ({'zusatz_parameter': ''}, 'zusatz_parameter nur für die Simulation'),
    ({'antrieb': 'true', 'rosbridge': 'false'}, 'Mit Antrieb nur mit App-Verbindung'),
    ({'antrieb': 'true', 'app_dienste': 'false'}, 'Mit Antrieb nur mit App-Verbindung'),
    # Die App-Verbindung liegt immer dort, wohin sich die App verbindet
    # (Vorgaben app_dienste); die Kommandozeile ändert sie gar nicht, auch
    # nicht ohne Antrieb und nicht mit dem Wert der Vorgabe.
    ({'antrieb': 'true', 'rosbridge_port': '9091'}, 'Argument rosbridge_port:= nimmt'),
    ({'antrieb': 'true', 'rosbridge_port': '09090'}, 'Argument rosbridge_port:= nimmt'),
    ({'antrieb': 'true', 'rosbridge_port': ''}, 'Argument rosbridge_port:= nimmt'),
    ({'antrieb': 'true', 'rosbridge_address': '127.0.0.1'}, 'Argument rosbridge_address:= nimmt'),
    ({'antrieb': 'true', 'rosbridge_address': 'localhost'}, 'Argument rosbridge_address:= nimmt'),
    ({'rosbridge_port': '9091'}, 'Argument rosbridge_port:= nimmt'),
    ({'rosbridge_port': '9090'}, 'Argument rosbridge_port:= nimmt'),
    ({'rosbridge_address': '0.0.0.0'}, 'Argument rosbridge_address:= nimmt'),
    ({'rosbridge': 'ja'}, 'rosbridge:= muss true oder false'),
    ({'app_dienste': 'True'}, 'app_dienste:= muss true oder false'),
    ({'themen_begrenzen': 'false'}, 'Argument themen_begrenzen:= nimmt'),
    ({'themen_begrenzen': ' False '}, 'Argument themen_begrenzen:= nimmt'),
    ({'themen_begrenzen': '0'}, 'Argument themen_begrenzen:= nimmt'),
    ({'themen_begrenzen': 'true'}, 'Argument themen_begrenzen:= nimmt'),
    # Fest 24 s an die Basis; die Kommandozeile ändert es nicht still
    ({'encoder_start_verzoegerung_s': '0'}, 'Argument encoder_start_verzoegerung_s:= nimmt'),
    ({'encoder_start_verzoegerung_s': '15.0'}, 'Argument encoder_start_verzoegerung_s:= nimmt'),
    ({'encoder_start_verzoegerung_s': '30'}, 'Argument encoder_start_verzoegerung_s:= nimmt'),
    ({'encoder_start_verzoegerung_s': '24'}, 'Argument encoder_start_verzoegerung_s:= nimmt'),
    ({'encoder_start_verzoegerung_s': '24.0'}, 'Argument encoder_start_verzoegerung_s:= nimmt'),
    # Gegenprüfung: Argumente eingebundener Dateien gälten still (Montagepose des Lasers)
    ({'tf_yaw': '-1.5708'}, 'Argument tf_yaw:= nimmt die Raumfahrt nicht an'),
    ({'tf_x': '-0.245', 'tf_yaw': '0.0'}, 'Argument tf_x:=, tf_yaw:= nimmt'),
    ({'port': '/dev/ttyUSB0'}, 'Argument port:= nimmt'),
    ({'launch-prefix': 'gdb -ex run --args'}, 'Argument launch-prefix:= nimmt'),
    ({'app_modus': 'raumfahrt'}, 'Argument app_modus:= nimmt'),
]
FEHLER_BASIS = [
    ({'antrieb': 'ja'}, 'antrieb:= muss true oder false'),
    ({'antrieb': 'TRUE'}, 'antrieb:= muss true oder false'),
    ({'stillstand_bestaetigt': WEG}, 'Nullpunkt'),
    ({'stillstand_bestaetigt': 'false'}, 'Nullpunkt'),
    ({'hwt601_accel_ms': '99'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': '2001'}, 'hwt601_accel_ms'),
    ({'hwt601_accel_ms': '1e3'}, 'hwt601_accel_ms'),
    ({'encoder_start_verzoegerung_s': '0'}, 'encoder_start_verzoegerung_s'),
    ({'encoder_start_verzoegerung_s': '-1'}, 'encoder_start_verzoegerung_s'),
    ({'encoder_start_verzoegerung_s': 'nan'}, 'encoder_start_verzoegerung_s'),
    ({'encoder_start_verzoegerung_s': 'inf'}, 'encoder_start_verzoegerung_s'),
    ({'encoder_start_verzoegerung_s': 'bald'}, 'encoder_start_verzoegerung_s'),
    ({'encoder_start_verzoegerung_s': ''}, 'encoder_start_verzoegerung_s'),
    # Unter 20 s: Startstoß des Kerns noch nicht vorbei (Kopf der Basis)
    ({'encoder_start_verzoegerung_s': '15.0'}, 'ab 20 sein'),
    ({'encoder_start_verzoegerung_s': '15'}, 'ab 20 sein'),
    ({'encoder_start_verzoegerung_s': '19.99'}, 'ab 20 sein'),
]
FEHLER_KERN = [
    ({'karte': WEG}, 'karte:= braucht'),
    ({'karte': 'map.yaml'}, 'karte:= braucht'),
    ({'karte': '/nirgends/map.yaml'}, 'karte:= braucht'),
    ({'antrieb': 'ja'}, 'antrieb:= muss true oder false'),
    ({'app_dienste': 'ja'}, 'app_dienste:= muss true oder false'),
    ({'rosbridge': 'True'}, 'rosbridge:= muss true oder false'),
    ({'zusatz_parameter': 'simulation.yaml'}, 'zusatz_parameter:= braucht'),
    ({'zusatz_parameter': '/nirgends/simulation.yaml'}, 'zusatz_parameter:= braucht'),
    ({'themen_begrenzen': 'false'}, 'begrenzter App-Verbindung'),
]


def _abbruch(datei, grundlage, aenderung, meldung):
    argumente = dict(grundlage)
    for name, wert in aenderung.items():
        if wert is WEG:
            argumente.pop(name, None)
        else:
            argumente[name] = wert
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=meldung):
        _auswerten(datei, lauf, **argumente)
    assert lauf.knoten == []                              # nichts gestartet


@braucht_pakete
@pytest.mark.parametrize('aenderung, meldung', FEHLER_RAUMFAHRT)
def test_raumfahrt_bricht_vor_dem_start_ab(karte, aenderung, meldung):
    _abbruch(RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'}, aenderung, meldung)


@braucht_pakete
@pytest.mark.parametrize('aenderung, meldung', FEHLER_BASIS)
def test_basis_bricht_vor_dem_start_ab(aenderung, meldung):
    _abbruch(BASIS, {'stillstand_bestaetigt': 'true'}, aenderung, meldung)


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_app_verbindung_mit_antrieb_auf_den_vorgaben(karte, antrieb):
    # Immer die Vorgaben von app_dienste.launch.py; von der Kommandozeile
    # nicht änderbar, auch nicht ausdrücklich auf die Vorgabe
    werte = _raumfahrt(karte, antrieb=antrieb).eins('rosbridge_websocket').werte
    assert (werte['address'], werte['port']) == ('0.0.0.0', 9090)
    for name, wert in (('rosbridge_address', '0.0.0.0'), ('rosbridge_port', '9090')):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=f'Argument {name}:= nimmt die Raumfahrt nicht an'):
            _raumfahrt(karte, lauf, antrieb=antrieb, **{name: wert})
        assert lauf.knoten == []
    raumfahrt = _modul(RAUMFAHRT)
    assert (raumfahrt.APP_ADRESSE, raumfahrt.APP_PORT) == ('0.0.0.0', '9090')
    dienste = _modul(LAUNCH / 'app_dienste.launch.py')
    vorgaben = {e.name: _text(LaunchContext(), e.default_value)
                for e in dienste.generate_launch_description().entities
                if isinstance(e, DeclareLaunchArgument)}
    assert vorgaben['rosbridge_address'] == raumfahrt.APP_ADRESSE
    assert vorgaben['rosbridge_port'] == raumfahrt.APP_PORT


@braucht_pakete
def test_ohne_antrieb_keine_andere_adresse(karte):
    # Auch ohne Antrieb nicht: Launch-Konfigurationen gelten global, nur die
    # eigenen Argumente kommen durch (Proben starten den Kern allein).
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='Argument rosbridge_address:=, rosbridge_port:= '
                                           'nimmt die Raumfahrt nicht an'):
        _raumfahrt(karte, lauf, rosbridge_address='127.0.0.1', rosbridge_port='9091')
    assert lauf.knoten == [] and lauf.meldungen == []
    # Der Kern allein (Simulation, Proben) nimmt sie weiter an
    werte = _auswerten(KERN, karte=karte, rosbridge_address='127.0.0.1',
                       rosbridge_port='9091').eins('rosbridge_websocket').werte
    assert (werte['address'], werte['port']) == ('127.0.0.1', 9091)


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_kein_argument_einer_eingebundenen_datei_kommt_durch(karte, antrieb):
    """Gegenprüfung: Launch-Konfigurationen gelten global (tf_yaw:= drehte den Laser).

    Aufgezählt werden die DeclareLaunchArgument aller Dateien, die der
    Start wirklich einbindet (Basis, stl27l, hwt601_shadow, Kern,
    karte_ansehen, app_dienste, Manager). Jedes, das raumfahrt.launch.py
    nicht selbst deklariert, bricht ab, bevor etwas startet: mit der Vorgabe
    der eingebundenen Datei und mit einem anderen Wert.
    """
    modul = _modul(RAUMFAHRT)
    eigen = {e.name for e in modul.generate_launch_description().entities
             if isinstance(e, DeclareLaunchArgument)}
    assert eigen == set(modul.ARGUMENTE)
    alle = _raumfahrt(karte, antrieb=antrieb).deklariert
    assert eigen <= set(alle)
    fremd = set(alle) - eigen
    # mindestens Laser (Montagepose, Anschluss, Maske, TF), Kreisel, Basis,
    # Kern und App-Dienste
    assert {'tf_x', 'tf_y', 'tf_z', 'tf_roll', 'tf_pitch', 'tf_yaw', 'port', 'crop',
            'publish_static_tf', 'hwt_development_contract', 'operator_stationary_confirmed',
            'encoder_start_verzoegerung_s', 'zusatz_parameter', 'app_modus',
            'rosbridge_address', 'rosbridge_port', 'themen_begrenzen'} <= fremd
    # ros2 launch --launch-prefix kommt als Argument launch-prefix an
    for name in sorted(fremd) + ['launch-prefix', 'launch-prefix-filter', 'irgendwas']:
        for wert in {alle.get(name) or 'x', 'anders'}:
            lauf = Lauf()
            erwartet = ('zusatz_parameter nur für die Simulation' if name == 'zusatz_parameter'
                        else f'Argument {name}:= nimmt die Raumfahrt nicht an')
            with pytest.raises(RuntimeError, match=erwartet):
                _raumfahrt(karte, lauf, antrieb=antrieb, **{name: wert})
            assert lauf.knoten == [] and lauf.meldungen == [], (name, wert)
    # Die eigenen Argumente gehen weiter (mit ihren Vorgaben)
    assert _raumfahrt(karte, antrieb=antrieb, hwt601_accel_ms='2000', app_dienste='true',
                      rosbridge='true').knoten


def _alte_rosbridge(tmp_path, monkeypatch, text):
    """rosbridge_server mit einem Startprogramm, das ``text`` enthält."""
    import ament_index_python.packages as pakete
    echt = pakete.get_package_prefix
    praefix = tmp_path / 'rosbridge_alt'
    skript = praefix / 'lib' / 'rosbridge_server' / 'rosbridge_websocket'
    skript.parent.mkdir(parents=True)
    if text is not None:
        skript.write_text(text)
    monkeypatch.setattr(pakete, 'get_package_prefix',
                        lambda paket: str(praefix) if paket == 'rosbridge_server'
                        else echt(paket))


@braucht_pakete
@pytest.mark.parametrize('text', [
    None,                                                      # Programm fehlt
    '#!/usr/bin/env python3\n# topics_glob, services_glob, params_glob\n',
    '"topics_pub_glob", "topics_sub_glob", "services_glob"\n',  # actions_glob fehlt
])
def test_alte_rosbridge_bricht_vor_dem_laser_ab(karte, monkeypatch, tmp_path, text):
    _alte_rosbridge(tmp_path, monkeypatch, text)
    for antrieb in ('false', 'true'):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match='rosbridge_server ist zu alt für die Begrenzung'):
            _raumfahrt(karte, lauf, antrieb=antrieb)
        assert lauf.knoten == []                          # auch der Laser nicht
    # Ohne App-Verbindung prüft niemand rosbridge (dann nur ohne Antrieb)
    for argumente in ({'rosbridge': 'false'}, {'app_dienste': 'false'}):
        assert NUR_LESEN[0] in _raumfahrt(karte, **argumente).namen()


@braucht_pakete
def test_neue_rosbridge_geht(karte, monkeypatch, tmp_path):
    namen = ('topics_pub_glob', 'topics_sub_glob', 'services_glob', 'actions_glob')
    _alte_rosbridge(tmp_path, monkeypatch, ''.join(f"'{name}'\n" for name in namen))
    assert 'rosbridge_websocket' in _raumfahrt(karte, antrieb='true').namen()


@braucht_pakete
def test_fehlende_rosbridge_bricht_vor_dem_laser_ab(karte, monkeypatch):
    import ament_index_python.packages as pakete
    echt = pakete.get_package_prefix

    def fehlt(paket):
        if paket == 'rosbridge_server':
            raise PackageNotFoundError(paket)
        return echt(paket)
    monkeypatch.setattr(pakete, 'get_package_prefix', fehlt)
    for antrieb in ('false', 'true'):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match='Paket rosbridge_server fehlt'):
            _raumfahrt(karte, lauf, antrieb=antrieb)
        assert lauf.knoten == []
    assert NUR_LESEN[0] in _raumfahrt(karte, rosbridge='false').namen()


@braucht_pakete
@pytest.mark.parametrize('aenderung, meldung', FEHLER_KERN)
def test_kern_bricht_vor_dem_start_ab(karte, aenderung, meldung):
    _abbruch(KERN, {'karte': karte}, aenderung, meldung)


@braucht_pakete
@pytest.mark.parametrize('aenderung, meldung', FEHLER_RAUMFAHRT)
def test_vorpruefung_allein_deckt_kern_und_basis(karte, aenderung, meldung):
    # Unabhängig von der Reihenfolge der Einbindungen: die Prüfung ganz oben
    # (vor Basis und Kern) findet jeden Fehler selbst.
    argumente = {'karte': karte, 'stillstand_bestaetigt': 'true'}
    for name, wert in aenderung.items():
        if wert is WEG:
            argumente.pop(name, None)
        else:
            argumente[name] = wert
    kontext = LaunchContext()
    kontext.launch_configurations.update(argumente)
    modul = _modul(RAUMFAHRT)
    for eintrag in modul.generate_launch_description().entities:
        if isinstance(eintrag, DeclareLaunchArgument):
            eintrag.execute(kontext)
    with pytest.raises(RuntimeError, match=meldung):
        modul._pruefen(kontext)


@braucht_pakete
def test_fehlende_installierte_datei_bricht_vor_dem_laser_ab(karte, monkeypatch, tmp_path):
    import ament_index_python.packages as pakete
    echt = pakete.get_package_share_directory
    monkeypatch.setattr(pakete, 'get_package_share_directory',
                        lambda paket: str(tmp_path) if paket == 'mission_manager'
                        else echt(paket))
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='Datei fehlt'):
        _raumfahrt(karte, lauf)
    assert lauf.knoten == []

    def fehlt(paket):
        if paket == 'safety_monitor':
            raise PackageNotFoundError(paket)
        return echt(paket)
    monkeypatch.setattr(pakete, 'get_package_share_directory', fehlt)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='Paket safety_monitor fehlt'):
        _raumfahrt(karte, lauf)
    assert lauf.knoten == []


# Was die Basis aus den installierten Paketen liest: (Paket, Datei)
BASIS_DATEIEN = (
    ('base_hardware', 'config/base_hardware_params.yaml'),
    ('base_hardware', 'config/encoder_shadow.yaml'),
    ('robot_state_estimation', 'config/ekf_hwt601_mapping.yaml'),
    ('robot_state_estimation', 'launch/hwt601_shadow.launch.py'),
    ('amadeus_lidar_bringup', 'launch/stl27l.launch.py'),
)


@braucht_pakete
@pytest.mark.parametrize('paket, fehlt', BASIS_DATEIEN)
def test_fehlende_datei_der_basis_bricht_vor_dem_laser_ab(karte, monkeypatch, tmp_path,
                                                          paket, fehlt):
    import ament_index_python.packages as pakete
    echt = pakete.get_package_share_directory
    # Gespieltes Paket: alle Dateien der Basis da, nur ``fehlt`` nicht
    teilen = tmp_path / paket
    for name, datei in BASIS_DATEIEN:
        if name == paket and datei != fehlt:
            (teilen / datei).parent.mkdir(parents=True, exist_ok=True)
            (teilen / datei).write_text('')
    monkeypatch.setattr(pakete, 'get_package_share_directory',
                        lambda name: str(teilen) if name == paket else echt(name))
    for datei, argumente in ((BASIS, {'stillstand_bestaetigt': 'true'}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        for antrieb in ('false', 'true'):
            lauf = Lauf()
            with pytest.raises(RuntimeError, match=f'Datei fehlt: .*{os.path.basename(fehlt)}; '
                                                   'nichts gestartet'):
                _auswerten(datei, lauf, antrieb=antrieb, **argumente)
            assert lauf.knoten == [], (datei.name, antrieb)


@braucht_pakete
def test_fehlendes_paket_der_basis_bricht_vor_dem_laser_ab(karte, monkeypatch):
    import ament_index_python.packages as pakete
    echt = pakete.get_package_share_directory

    def fehlt(paket):
        if paket == 'base_hardware':
            raise PackageNotFoundError(paket)
        return echt(paket)
    monkeypatch.setattr(pakete, 'get_package_share_directory', fehlt)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='Paket base_hardware fehlt'):
        _raumfahrt(karte, lauf)
    assert lauf.knoten == []


# --- Stand von mission_manager und Fahrtor (rclpy übergeht unbekannte Parameter) ----
def _stand_vorgeben(tmp_path, monkeypatch, paket, modul_datei, text):
    """Ein gespieltes Paket ``paket`` vor allen anderen auf sys.path.

    ``text`` None: das Modul fehlt im Paket. Danach findet find_spec das
    gespielte Paket wie ein frisch gestarteter Knoten (sys.modules geleert,
    am Testende wiederhergestellt).
    """
    ordner = tmp_path / f'stand_{paket}'
    (ordner / paket).mkdir(parents=True)
    (ordner / paket / '__init__.py').write_text('')
    if text is not None:
        (ordner / paket / modul_datei).write_text(text)
    modul = f'{paket}.{modul_datei[:-3]}'
    for name in [paket, modul] + [n for n in list(sys.modules) if n.startswith(paket + '.')]:
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.syspath_prepend(str(ordner))
    return ordner / paket / modul_datei


ALT_MISSION = ('mission_manager', 'mission_manager_node.py')
ALT_TOR = ('robot_navigation', 'cmd_vel_mission_gate.py')
# mission_manager mit NOT-AUS-Abbruch (23d34c2), aber vor 3216291 und 8032442
MISSION_23D34C2 = "self.declare_parameter('cancel_go_to_room_on_estop', False)\n"
# ... mit 3216291 (ehrliche Meldung, erneuter Abbruch), aber vor 8032442
MISSION_3216291 = (MISSION_23D34C2 + "ESTOP_CANCEL_FAILED_REASON = 'NOT-AUS: Abbruch "
                   "fehlgeschlagen'\nself.history.append({'event': 'estop_cancel_retry'})\n")
NEU_MISSION = MISSION_3216291 + "ESTOP_STOPPING_REASON = 'NOT-AUS: Raumfahrt wird beendet'\n"
# Fahrtor mit beiden Parametern, aber ohne die inhaltliche Scanprüfung (5a150bf)
TOR_OHNE_SCANPRUEFUNG = ("self.declare_parameter('room_motion_without_near_field', False)\n"
                         "self.declare_parameter('room_scan_min_valid_points', 50)\n")
NEU_TOR = TOR_OHNE_SCANPRUEFUNG + 'def room_scan_plausible(message, frame, punkte):\n    pass\n'


@braucht_pakete
@pytest.mark.parametrize('stand, text, fehlt', [
    (ALT_MISSION, '# mission_manager vor K-6b\n', 'cancel_go_to_room_on_estop'),
    (ALT_MISSION, 'cancel_go_to_room\n', 'cancel_go_to_room_on_estop'),
    (ALT_TOR, '# Fahrtor vor K-6b\n', 'room_motion_without_near_field'),
    (ALT_TOR, "'room_motion_without_near_field'\n", 'room_scan_min_valid_points'),
    (ALT_TOR, "'room_scan_min_valid_points'\n", 'room_motion_without_near_field'),
    # Gegenprüfung: nach dem ersten Parameter, vor den Sicherheitskorrekturen gebaut
    (ALT_MISSION, MISSION_23D34C2, 'ESTOP_CANCEL_FAILED_REASON, estop_cancel_retry, '
                                   'ESTOP_STOPPING_REASON'),
    (ALT_MISSION, MISSION_3216291, 'ESTOP_STOPPING_REASON'),
    (ALT_TOR, TOR_OHNE_SCANPRUEFUNG, 'room_scan_plausible'),
], ids=['mission-alt', 'mission-fast', 'tor-alt', 'tor-ohne-strahlen', 'tor-ohne-schalter',
        'mission-23d34c2', 'mission-3216291', 'tor-ohne-scanpruefung'])
def test_alter_stand_bricht_vor_dem_start_ab(karte, monkeypatch, tmp_path, stand, text, fehlt):
    paket, modul_datei = stand
    datei = _stand_vorgeben(tmp_path, monkeypatch, paket, modul_datei, text)
    meldung = f'{paket} ist zu alt \\(vor K-6b gebaut\\): zuerst neu bauen; nichts gestartet'
    for start, argumente in ((KERN, {'karte': karte}),
                             (RAUMFAHRT, {'karte': karte, 'stillstand_bestaetigt': 'true'})):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=meldung) as fehler:
            _auswerten(start, lauf, **argumente)
        assert lauf.knoten == [], start.name                # auch der Laser nicht
        assert str(datei) in str(fehler.value) and fehlt in str(fehler.value)


@braucht_pakete
@pytest.mark.parametrize('stand', [ALT_MISSION, ALT_TOR], ids=['mission', 'tor'])
def test_nicht_importierbar_bricht_vor_dem_start_ab(karte, monkeypatch, tmp_path, stand):
    paket, modul_datei = stand
    _stand_vorgeben(tmp_path, monkeypatch, paket, modul_datei, None)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=f'{paket} ist nicht importierbar'):
        _raumfahrt(karte, lauf)
    assert lauf.knoten == []


@braucht_pakete
def test_stand_aus_der_gefundenen_datei(karte, monkeypatch, tmp_path):
    # Gespielte Pakete mit den Namen von K-6b: Der Start geht. Geprüft wird
    # also die Datei, die find_spec findet, nicht dieses Repository.
    _stand_vorgeben(tmp_path, monkeypatch, *ALT_MISSION, NEU_MISSION)
    _stand_vorgeben(tmp_path, monkeypatch, *ALT_TOR, NEU_TOR)
    assert KERN_NAMEN <= _raumfahrt(karte).namen()
    kern = _modul(KERN)
    for paket, modul, _ in kern.STAND_K6B:
        assert kern._quelltext(paket, modul)[0].startswith(str(tmp_path)), modul


def test_stand_k6b_nennt_die_parameter_der_knoten():
    kern = _modul(KERN)
    assert kern.STAND_K6B == (
        ('mission_manager', 'mission_manager.mission_manager_node',
         ('cancel_go_to_room_on_estop', 'ESTOP_CANCEL_FAILED_REASON', 'estop_cancel_retry',
          'ESTOP_STOPPING_REASON')),
        ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
         ('room_motion_without_near_field', 'room_scan_min_valid_points',
          'room_scan_plausible')),
    )
    # Die Namen stehen im Quelltext dieser Knoten (hier), Parameter in Anführungszeichen ...
    for paket, modul, namen in kern.STAND_K6B:
        quelle = (SRC / paket / Path(*modul.split('.'))).with_suffix('.py').read_text(
            encoding='utf-8')
        for name in namen:
            assert re.search(rf'\b{name}\b', quelle), (modul, name)
        for name in ('cancel_go_to_room_on_estop', 'room_motion_without_near_field',
                     'room_scan_min_valid_points', 'estop_cancel_retry'):
            if name in namen:
                assert f"'{name}'" in quelle, (modul, name)
    # ... und der Kern setzt sie
    kern_text = KERN.read_text(encoding='utf-8')
    for name in ('cancel_go_to_room_on_estop', 'room_motion_without_near_field'):
        assert f"'{name}': True" in kern_text, name


def _aus_git(commit, pfad):
    """Quelltext ``pfad`` (relativ zum Repository) im Stand ``commit``; None ohne git."""
    try:
        lauf = subprocess.run(['git', '-C', str(SRC.parent), 'show', f'{commit}:{pfad}'],
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return lauf.stdout if lauf.returncode == 0 else None


# Echte Staende aus der Geschichte: (Commit, Paket und Datei, fehlende Namen oder None)
MISSION_PFAD = 'src/mission_manager/mission_manager/mission_manager_node.py'
TOR_PFAD = 'src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py'
GESCHICHTE = [
    ('23d34c2', ALT_MISSION, MISSION_PFAD, 'ESTOP_CANCEL_FAILED_REASON'),
    ('3216291', ALT_MISSION, MISSION_PFAD, 'ESTOP_STOPPING_REASON'),
    ('8032442', ALT_MISSION, MISSION_PFAD, None),
    ('3ace1d6', ALT_TOR, TOR_PFAD, 'room_scan_plausible'),
    ('5a150bf', ALT_TOR, TOR_PFAD, None),
    ('9b7324c', ALT_TOR, TOR_PFAD, None),
]


@braucht_pakete
@pytest.mark.parametrize('commit, stand, pfad, fehlt', GESCHICHTE,
                         ids=[f'{c}-{s[0]}' for c, s, _, _ in GESCHICHTE])
def test_stand_der_geschichte(karte, monkeypatch, tmp_path, commit, stand, pfad, fehlt):
    """Ein mission_manager vor 8032442 oder ein Fahrtor vor 5a150bf startet nicht."""
    text = _aus_git(commit, pfad)
    if text is None:
        pytest.skip(f'Stand {commit} hier nicht verfügbar (kein git oder flacher Klon)')
    paket, modul_datei = stand
    _stand_vorgeben(tmp_path, monkeypatch, paket, modul_datei, text)
    if fehlt is None:
        assert KERN_NAMEN <= _raumfahrt(karte).namen()
        return
    lauf = Lauf()
    with pytest.raises(RuntimeError, match=f'{paket} ist zu alt') as fehler:
        _raumfahrt(karte, lauf)
    assert lauf.knoten == []
    assert fehlt in str(fehler.value)


@braucht_pakete
def test_meldungen_sagen_nichts_gestartet(karte):
    for datei, argumente in ((RAUMFAHRT, {'karte': karte}), (BASIS, {}),
                             (KERN, {'karte': ''})):
        with pytest.raises(RuntimeError, match='nichts gestartet'):
            _auswerten(datei, **argumente)


@braucht_pakete
@pytest.mark.parametrize('rampe', ['100', '2000'])
def test_grenzen_der_anfahrrampe_gelten(karte, rampe):
    lauf = _raumfahrt(karte, antrieb='true', hwt601_accel_ms=rampe)
    assert lauf.eins('base_hardware').werte['accel_ms'] == int(rampe)


@braucht_pakete
def test_vorgaben_motorlos(karte):
    lauf = _raumfahrt(karte)
    assert NUR_LESEN[0] in lauf.namen() and ANTRIEB[0] not in lauf.namen()
    assert lauf.eins('cmd_vel_mission_gate').werte['hwt601_active_drive'] is False
    for name, vorgabe in (('antrieb', 'false'), ('stillstand_bestaetigt', 'false'),
                          ('hwt601_accel_ms', '2000'), ('app_dienste', 'true'),
                          ('rosbridge', 'true')):
        quelle = RAUMFAHRT.read_text(encoding='utf-8')
        assert f"'{name}', default_value='{vorgabe}'" in quelle, name
    assert any('OHNE Antrieb' in m for m in lauf.meldungen)
    mit = _raumfahrt(karte, antrieb='true')
    assert any('MIT Antrieb' in m for m in mit.meldungen)


# --- Einbau und Kopf -------------------------------------------------------------
def test_einbindung_relativ_und_installiert(monkeypatch):
    raumfahrt = RAUMFAHRT.read_text(encoding='utf-8')
    assert "BASIS = os.path.join(HIER, 'raumfahrt_basis.launch.py')" in raumfahrt
    assert "KERN = os.path.join(HIER, 'raumfahrt_kern.launch.py')" in raumfahrt
    kern = KERN.read_text(encoding='utf-8')
    assert "KARTE_ANSEHEN = os.path.join(HIER, 'karte_ansehen.launch.py')" in kern
    for datei in (BASIS, KERN, LAUNCH / 'karte_ansehen.launch.py', UEBERLAGE, KOLLISION):
        assert datei.is_file(), datei
    erfasst = {}
    monkeypatch.setattr(setuptools, 'setup', lambda **kw: erfasst.update(kw))
    monkeypatch.chdir(PACKAGE_ROOT)                     # glob() ist relativ
    runpy.run_path(str(PACKAGE_ROOT / 'setup.py'))
    ziele = dict(erfasst['data_files'])
    starts = ziele[os.path.join('share', 'robot_bringup', 'launch')]
    for name in ('raumfahrt.launch.py', 'raumfahrt_basis.launch.py',
                 'raumfahrt_kern.launch.py', 'karte_ansehen.launch.py'):
        assert f'launch/{name}' in starts, name
    config = ziele[os.path.join('share', 'robot_bringup', 'config')]
    assert 'config/nav2_raumfahrt.yaml' in config


def test_koepfe_erklaeren_rahmen_und_grenzen():
    for datei in (RAUMFAHRT, BASIS, KERN):
        kopf = datei.read_text(encoding='utf-8').split('import os')[0]
        for satz in ('K-6', 'docs/handkartierung/AUFTRAG.md', 'slam_toolbox',
                     'start_raumfahrt.sh'):
            assert satz in kopf, (datei.name, satz)
    for datei in (RAUMFAHRT, KERN):
        kopf = datei.read_text(encoding='utf-8').split('import os')[0]
        for satz in ('07.12.2026', '75 cm', 'VL53', 'OAK', 'Erkunder', 'bt_orchestrator',
                     'Fernbedienung'):
            assert satz in kopf, (datei.name, satz)
    raumfahrt = RAUMFAHRT.read_text(encoding='utf-8').split('import os')[0]
    for satz in ('--steht-still', '--antrieb', '--fassung', 'raumfahrt_pruefen.py',
                 '--zustand', 'BEREIT', 'raumauftrag.py', 'SIGINT',
                 # Vorprüfung oben
                 'zusatz_parameter gibt es hier nicht', 'fest 24 s', 'rosbridge',
                 'app_dienste.launch.py', 'rosbridge_address 0.0.0.0', 'rosbridge_port 9090'):
        assert satz in raumfahrt, satz
    # Basis: warum 24 s statt 15 s
    basis = BASIS.read_text(encoding='utf-8').split('import math')[0]
    for satz in ('WARUM 24 s', '15 s', '12 s', '20 gesunden Paaren', '0,18 s', '25-30 s',
                 'Unter 20 s'):
        assert satz in basis, satz
    # Kern: Stand der Knoten, HOLD, Bindung, Eigenecho
    kern = KERN.read_text(encoding='utf-8').split('import importlib.util')[0]
    for satz in ('rclpy uebergeht unbekannte Parameter still', 'cancel_go_to_room_on_estop',
                 'ist zu alt (vor K-6b gebaut): zuerst neu bauen',
                 'HOLD', 'hwt_release_without_explorer', 'nach dem dritten HOLD bleibt alles bis '
                 'zum Neustart', 'sensorheilung:=true heilt',
                 'Kartenspeicher „list“', 'raumfahrt_pruefen.py --zustand schickt es einmal',
                 'footprint_clearing_enabled', 'gepolsterten Kontur',
                 'raumfahrt.launch.py lehnt ihn ab'):
        assert (satz in kern or satz in ' '.join(
            w for w in kern.split() if w != '#')), satz
    ueberlage = UEBERLAGE.read_text(encoding='utf-8').split('local_costmap:')[0]
    for satz in ('nav2_params_real.yaml', 'nav2_params_self_healing.yaml', '07.12.2026',
                 '75 cm', 'Rueckfall', 'footprint_clearing_enabled', 'Kein Sensor',
                 'raumfahrt_pruefen.py --zustand', 'gepolsterten Kontur'):
        assert satz in ueberlage, satz

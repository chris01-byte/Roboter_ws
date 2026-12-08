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
safety_monitor.launch.py hält die abgeschriebenen Teile gleich.
"""
import dataclasses
from dataclasses import dataclass, field
import importlib.util
import os
from pathlib import Path
import runpy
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
    'hwt601_encoder_shadow_reader': 15.0, 'base_hardware': 15.0,
}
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


def _knoten(eintrag, kontext, zeit):
    parameter = []
    for teil in evaluate_parameters(kontext, eintrag._Node__parameters):
        if isinstance(teil, Path):
            parameter.append(str(teil))
        elif isinstance(teil, dict):
            parameter.append(dict(teil))
        else:
            parameter.append(teil)
    return Knoten(
        name=_text(kontext, eintrag._Node__node_name),
        paket=_text(kontext, eintrag.node_package),
        programm=_text(kontext, eintrag.node_executable),
        parameter=parameter,
        umbenennungen=[(_text(kontext, a), _text(kontext, b))
                       for a, b in eintrag._Node__remappings],
        argumente=[_text(kontext, a) for a in (eintrag._Node__arguments or [])],
        zeit=zeit)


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
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('rampe', ['2000', '1500', '100'])
def test_antriebsteil_gleich_slam_lidar_hwt601(karte, antrieb, rampe):
    eigen = _raumfahrt(karte, antrieb=antrieb, hwt601_accel_ms=rampe)
    vorlage = _auswerten(SLAM_HWT, active_drive=antrieb, operator_stationary_confirmed='true',
                         hwt601_accel_ms=rampe)
    da, weg = ((ANTRIEB[0], NUR_LESEN[0]) if antrieb == 'true'
               else (NUR_LESEN[0], ANTRIEB[0]))
    assert weg not in eigen.namen()
    # Name, Paket, Programm, Parameter, Umbenennungen und 15 s Verzögerung
    assert eigen.eins(da) == vorlage.eins(da)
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
    vorlage = _auswerten(SLAM_HWT, active_drive=antrieb, operator_stationary_confirmed='true')
    assert vorlage.namen() - {'slam_toolbox', 'hwt601_lidar_observer'} == eigen.namen()
    for k in eigen.knoten:
        assert k == vorlage.eins(k.name), k.name
    # Der Kreisel bekommt den bestätigten Stillstand als echten Wahrheitswert
    assert eigen.eins('hwt601_shadow').werte['operator_stationary_confirmed'] is True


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
    # Niemand außer dem Kollisionsmonitor (über seine Datei) schreibt auf /cmd_vel
    for k in lauf.knoten:
        for _, ziel in k.umbenennungen:
            assert ziel.lstrip('/') != 'cmd_vel', k


# --- (4) Genau ein Kartenserver, App im Modus raumfahrt ---------------------
@braucht_pakete
@pytest.mark.parametrize('von_hand', [None, 'handkartierung'])
def test_ein_kartenserver_und_app_modus_raumfahrt(karte, von_hand):
    argumente = {} if von_hand is None else {'app_modus': von_hand}
    for lauf in (_raumfahrt(karte, **argumente), _auswerten(KERN, karte=karte, **argumente)):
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
    assert eigen == dataclasses.replace(vorlage, zeit=12.0)
    baum = _share('mission_manager', 'behavior_trees', 'navigate_to_pose_no_recovery.xml')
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
    baum = _share('mission_manager', 'behavior_trees', 'navigate_to_pose_no_recovery.xml')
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
def test_baum_ohne_recovery():
    baum = Path(_share('mission_manager', 'behavior_trees',
                       'navigate_to_pose_no_recovery.xml'))
    assert baum.is_file()
    elemente = {e.tag for e in ET.parse(baum).iter()}
    assert {'ComputePathToPose', 'FollowPath'} <= elemente
    for recovery in ('Spin', 'BackUp', 'Wait', 'DriveOnHeading', 'AssistedTeleop',
                     'RecoveryNode', 'RoundRobin', 'ClearEntireCostmap',
                     'ClearCostmapAroundRobot', 'ClearCostmapExceptRegion'):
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
        'local_costmap': {'local_costmap': {'ros__parameters': {
            'plugins': ['lidar_layer', 'inflation_layer'],
            'lidar_layer': lidar}}},
        'global_costmap': {'global_costmap': {'ros__parameters': {
            'plugins': ['static_layer', 'inflation_layer']}}},
    }


def test_ueberlage_auf_dem_realprofil():
    real = yaml.safe_load(REAL.read_text(encoding='utf-8'))
    gemischt = _mischen(yaml.safe_load(REAL.read_text(encoding='utf-8')),
                        yaml.safe_load(UEBERLAGE.read_text(encoding='utf-8')))
    lokal = gemischt['local_costmap']['local_costmap']['ros__parameters']
    glob = gemischt['global_costmap']['global_costmap']['ros__parameters']
    for kosten, ebenen in ((lokal, ['lidar_layer', 'inflation_layer']),
                           (glob, ['static_layer', 'inflation_layer'])):
        assert kosten['plugins'] == ebenen
        for ebene in ebenen:
            assert 'plugin' in kosten[ebene], ebene       # Block vorhanden
    # Einzige Quelle neuer Hindernisse: der vereinheitlichte Laser
    laser = lokal['lidar_layer']
    assert laser['observation_sources'] == 'lidar'
    assert laser['lidar']['topic'] == '/scan_normiert'
    assert laser['lidar']['data_type'] == 'LaserScan'
    assert (laser['lidar']['min_obstacle_height'] <= LASER_Z
            <= laser['lidar']['max_obstacle_height'])
    assert "default_value='0.660'" in STL27L.read_text(encoding='utf-8')
    # Unverändert aus dem Realprofil: Tempo, keine Rückwärtsfahrt, Polsterung
    for schluessel in ('velocity_smoother', 'controller_server', 'planner_server',
                       'behavior_server', 'bt_navigator', 'amcl'):
        assert gemischt[schluessel] == real[schluessel], schluessel
    assert gemischt['velocity_smoother']['ros__parameters']['min_velocity'][0] == 0.0
    assert gemischt['velocity_smoother']['ros__parameters']['max_velocity'][0] == 0.12
    assert gemischt['controller_server']['ros__parameters']['FollowPath'][
        'allow_reversing'] is False
    for name in ('footprint', 'footprint_padding', 'inflation_layer', 'resolution'):
        assert lokal[name] == real['local_costmap']['local_costmap']['ros__parameters'][name]
    for name in ('robot_radius', 'static_layer', 'inflation_layer', 'track_unknown_space'):
        assert glob[name] == real['global_costmap']['global_costmap']['ros__parameters'][name]


# --- (10) Zusatzparameter nur für die Simulation ---------------------------------
@braucht_pakete
@pytest.mark.parametrize('datei', [RAUMFAHRT, KERN], ids=['raumfahrt', 'kern'])
def test_zusatzparameter_zuletzt_an_jedem_knoten_des_kerns(karte, zusatz, datei):
    argumente = {'karte': karte}
    if datei == RAUMFAHRT:
        argumente['stillstand_bestaetigt'] = 'true'
    ohne = _auswerten(datei, **argumente)
    mit = _auswerten(datei, zusatz_parameter=zusatz, **argumente)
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
    ({'zusatz_parameter': 'simulation.yaml'}, 'zusatz_parameter:= braucht'),
    ({'zusatz_parameter': '/nirgends/simulation.yaml'}, 'zusatz_parameter:= braucht'),
    ({'antrieb': 'true', 'rosbridge': 'false'}, 'Mit Antrieb nur mit App-Verbindung'),
    ({'antrieb': 'true', 'app_dienste': 'false'}, 'Mit Antrieb nur mit App-Verbindung'),
    ({'rosbridge': 'ja'}, 'rosbridge:= muss true oder false'),
    ({'app_dienste': 'True'}, 'app_dienste:= muss true oder false'),
    ({'themen_begrenzen': 'false'}, 'begrenzter App-Verbindung'),
    ({'themen_begrenzen': ' False '}, 'begrenzter App-Verbindung'),
    ({'themen_begrenzen': '0'}, 'begrenzter App-Verbindung'),
    # Nur in der Basis deklariert; trotzdem vor dem Laser geprüft
    ({'encoder_start_verzoegerung_s': '0'}, 'encoder_start_verzoegerung_s'),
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
                          ('rosbridge', 'true'), ('zusatz_parameter', '')):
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
                 '--zustand', 'BEREIT', 'raumauftrag.py', 'SIGINT'):
        assert satz in raumfahrt, satz
    ueberlage = UEBERLAGE.read_text(encoding='utf-8').split('local_costmap:')[0]
    for satz in ('nav2_params_real.yaml', 'nav2_params_self_healing.yaml', '07.12.2026',
                 '75 cm', 'Rueckfall'):
        assert satz in ueberlage, satz

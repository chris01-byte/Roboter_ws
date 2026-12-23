"""Fahrtor: Freikommen, kurz gerade rueckwaerts auf der eigenen Spur (Commit F2).

Entwurf Freikommen 3.2 und 7.1, Entscheidungen 4.1 bis 4.9 (Schutzbereich).
Der Schalter allow_freikommen (Vorgabe false, nur beim Start setzbar) oeffnet
einen eigenen Eingang /cmd_vel_freikommen_raw. Das Tor laesst dort nur gerade
Rueckwaertsfahrt bis 0,036 m/s ohne Drehung durch, und nur

- in einer laufenden Raumfahrt in fahre_zum_raum, ohne Abbruch,
- mit frischer, bestaetigter Lage und frischer, unveraenderter Kennung der
  Stetigkeit,
- aus dem Stillstand nach Halt des Reglers (kein frischer Nav2-Befehl),
- auf der eben vorwaerts gefahrenen Spur (Kette eingefroren, freikommen_spur),
  bis zum Ziel zulaessig minus zwei Anhaltewege,
- hoechstens zweimal je Stelle und viermal je Fahrt,
- nie bei belegtem Haltebereich (mehr als 3 Laserpunkte in StopVorne),
- nie gegen NOT-AUS, HWT-Waechter, TF oder veraltete Eingaenge.

Aufbau wie test_umsehen_tor.py: Tor ueber __new__ mit den Vorgaben aus
__init__ (ein Test mit echtem Knoten haelt sie gleich), Zeit gespielt, eine
kleine Welt, in der Amadeus dem Ausgang des Tors ideal folgt. Echte Knoten nur
lokal in der Testdomaene.
"""
import json
import math
import os
from pathlib import Path
import random
import sys
import threading
from types import SimpleNamespace

import pytest
import yaml
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String, UInt32

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO = PACKAGE_ROOT.parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import freikommen_gleichlauf as gl  # noqa: E402
from robot_navigation import freikommen_spur as fs  # noqa: E402
from robot_navigation import turn_area  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import (  # noqa: E402
    FREIKOMMEN_HALT_MEHR_ALS,
    FREIKOMMEN_HALTEBEREICH,
    FREIKOMMEN_MAX_JE_FAHRT,
    FREIKOMMEN_MAX_JE_STELLE,
    FREIKOMMEN_MAX_RUECK_MPS,
    FREIKOMMEN_FORTSCHRITT_M,
    FREIKOMMEN_MODE,
    FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S,
    FREIKOMMEN_OHNE_FORTSCHRITT_S,
    FREIKOMMEN_SPERRGRUENDE,
    FREIKOMMEN_STAND_SCHEMA,
    FREIKOMMEN_STELLE_M,
    LOOK_AROUND_MODE,
    CmdVelMissionGate,
    fahrt_beendet,
    freikommen_authorized,
    freikommen_checked,
    freikommen_frist_s,
    freikommen_lauf_sperrgrund,
    freikommen_near_field_waived,
    freikommen_room_status,
    freikommen_sperrgrund,
    freikommen_values_valid,
    haltebereich_punkte,
    nav_values_forward_only,
    stetigkeit_gueltig,
)
import referenz_werkzeug as R  # noqa: E402

JETZT = 1000.0
TAKT = 0.05
EPOCHE = 'a' * 32
EPOCHE_2 = 'b' * 32
ROOM = {'state': 'running', 'phase': 'fahre_zum_raum',
        'active_command': {'type': 'go_to_room', 'room': 'Raum A'},
        'cancel_pending': False}
IDLE = {'state': 'idle', 'phase': 'bereit', 'active_command': {},
        'cancel_pending': False}
FAILED = {'state': 'failed', 'phase': 'fehler',
          'active_command': {'type': 'go_to_room', 'room': 'Raum A'},
          'cancel_pending': False}
RUECK = -FREIKOMMEN_MAX_RUECK_MPS
# Tempo des Knotens bis zur Gegenpruefung F0 (nur fuer Gegenproben)
ALT_RUECK = -0.049
LASER_TF = ((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.pi / 4),
                                 math.cos(math.pi / 4)))
STRAHLEN = 2160
MAST = range(336, 745)         # stl27l.yaml 236..304 nativ: 56..124 Grad im Scan, hinten
RAUMFAHRT = (
    'require_localization:=true', 'allow_localization_search:=false',
    'require_near_field:=false', 'room_motion_without_near_field:=true',
    'allow_explore_mission:=false', 'allow_stage3_motion_diagnostic:=false')
NEUE_THEMEN = ('/cmd_vel_freikommen_raw', '/fahrtor/freikommen_json',
               '/localization/continuity_epoch', '/fusion/hwt601/wheel_odom_raw')
NEUE_PARAMETER = ('freikommen_command_topic', 'freikommen_status_topic',
                  'continuity_topic')


class Uhr:
    def __init__(self, now=JETZT):
        self.now = float(now)

    def monotonic(self):
        return self.now

    def time(self):
        return 1.8e9 + self.now

    def sleep(self, _seconds):
        return None


@pytest.fixture
def uhr(monkeypatch):
    clock = Uhr()
    monkeypatch.setattr(tor_modul, 'time', clock)
    return clock


def twist(linear_x=0.0, angular_z=0.0, linear_y=0.0, linear_z=0.0):
    message = Twist()
    message.linear.x = float(linear_x)
    message.linear.y = float(linear_y)
    message.linear.z = float(linear_z)
    message.angular.z = float(angular_z)
    return message


def odom(x=0.0, y=0.0, yaw=0.0, v=0.0, w=0.0):
    message = Odometry()
    message.header.frame_id = 'odom'
    message.pose.pose.position.x = float(x)
    message.pose.pose.position.y = float(y)
    message.pose.pose.orientation.z = math.sin(yaw / 2.0)
    message.pose.pose.orientation.w = math.cos(yaw / 2.0)
    message.twist.twist.linear.x = float(v)
    message.twist.twist.angular.z = float(w)
    return message


def laser_scan(ranges=None, frame='laser_frame'):
    if ranges is None:
        ranges = [math.nan if index in MAST else 3.0
                  for index in range(STRAHLEN)]
    scan = LaserScan()
    scan.header.frame_id = frame
    scan.angle_min = 0.0
    scan.angle_max = 2.0 * math.pi
    scan.angle_increment = 2.0 * math.pi / STRAHLEN
    scan.range_min = 0.02
    scan.range_max = 25.0
    scan.ranges = ranges
    return scan


def scan_mit_haltepunkten(anzahl, abstand=0.12):
    """Gesunder Scan, dazu anzahl Strahlen 0,12 m voraus vom Laser: in
    base_link x = 0,365 m, mitten in StopVorne."""
    ranges = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    vorn = round((0.0 - math.pi / 2) % (2 * math.pi) / (2 * math.pi / STRAHLEN))
    for k in range(anzahl):
        ranges[(vorn + k) % STRAHLEN] = abstand
    return laser_scan(ranges)


def is_zero(message):
    return all(value == 0.0 for value in (
        message.linear.x, message.linear.y, message.linear.z,
        message.angular.x, message.angular.y, message.angular.z))


def werte(message):
    return (message.linear.x, message.linear.y, message.linear.z,
            message.angular.x, message.angular.y, message.angular.z)


def _tf_fehlt(*_args, **_kwargs):
    from tf2_ros import TransformException
    raise TransformException('kein TF im Test')


def make_gate(uhr, *, freikommen=True, room_without_near_field=True,
              look_around=False):
    """Tor wie im Start der Raumfahrt (ohne HWT-Waechter), Vorgaben aus __init__."""
    now = uhr.now
    gate = CmdVelMissionGate.__new__(CmdVelMissionGate)
    output, log, stand = [], [], []
    gate._publisher = SimpleNamespace(publish=output.append)
    logger = SimpleNamespace(warn=log.append, error=log.append, info=log.append)
    gate._logger = logger
    gate.get_logger = lambda: logger
    gate._room_motion_without_near_field = room_without_near_field
    gate._require_near_field = not room_without_near_field
    gate._room_scan_frame = 'laser_frame'
    gate._room_scan_min_valid_points = 50
    gate._status_timeout = 1.0
    gate._command_timeout = 0.25
    gate._localization_timeout = 1.0
    gate._explore_map_timeout = 5.0
    gate._explore_sensor_timeout = 0.8
    gate._explore_odom_timeout = 0.8
    gate._estop_timeout = 1.0
    gate._explore_scan_max_angular = 0.15
    gate._explore_direct_max_linear = 0.08
    gate._explore_direct_max_angular = 0.10
    gate._search_max_angular = 0.15
    gate._search_max_linear = 0.04
    gate._search_max_duration = 110.0
    gate._search_max_distance = 0.35
    gate._search_odom_timeout = 0.5
    gate._require_localization = True
    gate._allow_explore = False
    gate._allow_localization_search = False
    gate._allow_stage3_diagnostic = False
    gate._hwt_guard = None
    gate._hwt_resume_pending = False
    gate._hwt_hold_sequence = None
    gate._hwt_resume_at = None
    gate._hwt_mission_seen = False
    gate._mode = 'blocked'
    gate._status = None
    gate._status_time = 0.0
    gate._command = Twist()
    gate._command_time = 0.0
    gate._command_source = 'none'
    gate._estop_clear = None
    gate._estop_time = None
    gate._localization_ready = False
    gate._localization_time = None
    gate._ever_localized = False
    gate._search_command = Twist()
    gate._search_command_time = None
    gate._search_started_at = None
    gate._search_last_odom_xy = None
    gate._search_distance = 0.0
    gate._odom_xy = None
    gate._odom_time = None
    gate._explore_map_time = None
    gate._explore_scan_time = None
    gate._room_scan_valid_time = None
    gate._explore_left_time = gate._explore_right_time = None
    gate._near_clouds = {'left': {}, 'right': {}}
    gate._near_statuses = {}
    gate._stage3_active = False
    gate._stage3_active_time = None
    gate._stage3_command = Twist()
    gate._stage3_command_time = None
    gate._motion_tf_authorized = lambda: True
    gate._tf_buffer = SimpleNamespace(lookup_transform=_tf_fehlt)
    if freikommen:
        gate._allow_freikommen = True
        CmdVelMissionGate._init_freikommen_state(gate)
        gate._freikommen_stand_pub = SimpleNamespace(publish=stand.append)
        gate._freikommen_laser_pose = LASER_TF
    if look_around:
        gate._look_around_enabled = True
        gate._look_around_max_angular = 0.15
        gate._look_around_max_angle = math.radians(100.0)
        gate._look_around_max_duration = 20.0
        gate._look_around_max_drift = 0.05
        gate._look_around_ring_m = turn_area.RING_M
        gate._look_around_ring_max_points = turn_area.RING_MAX_POINTS
        gate._look_around_max_windows = 3
        gate._look_around_max_total = math.radians(300.0)
        gate._look_around_min_pause = 1.0
        CmdVelMissionGate._init_look_around_state(gate)
        gate._look_around_laser_pose = LASER_TF
    gate._test_now = now
    return gate, output, log, stand


class Welt:
    """Eingaenge ueber die echten Callbacks; Amadeus folgt dem Ausgang ideal."""

    def __init__(self, uhr, gate, output):
        self.uhr, self.gate, self.output = uhr, gate, output
        self.x = self.y = self.yaw = 0.0
        self.v = self.w = 0.0
        self.status = ROOM
        self.ready = True
        self.estop = False
        self.epoch = EPOCHE
        self.nav = None
        self.fk = None
        self.scan = laser_scan()
        self.window = None
        self.look = None
        self.odom_aus = False
        self.stoerung_w = 0.0   # Drehung von aussen (rollt, wird geschoben)
        self.folgt = 1.0        # Anteil der befohlenen Fahrt (0: blockiert)
        # Anlauf-Sicherung: Radsensoren folgen dem Ausgang (Anteil rad_folgt;
        # mit folgt 0 und rad_folgt 1 drehen die Raeder durch); rad_aus: keine
        self.rad_folgt = 1.0
        self.rad_aus = False
        # Knoten wie freikommen (F0c): fk ist das Ziel; gesendet wird im
        # Anlauf 0,008 m/s, nach Gleichlauf laut Stand des Tors die Rampe.
        # fk_roh: fk unveraendert senden (fremder Sender, alter Knoten).
        self.fk_roh = False
        self.gleichlauf_seit = None
        self.fk_gesendet = []   # Eingang Freikommen je Takt
        self.fahrwerk = None    # Fahrwerk: Differentialantrieb statt ideal
        self.lagen = []         # wahre Lage (x, y, Gier) je Takt
        self.gesendet = []      # Ausgang je Takt
        self.modi = []

    def knoten_befehl(self):
        """Befehl des nachgestellten Knotens aus Ziel fk und Stand des Tors."""
        if self.fk is None or self.fk_roh or self.fk >= 0.0:
            self.gleichlauf_seit = None
            return self.fk
        stand = (self.gate._freikommen_stand()
                 if getattr(self.gate, '_allow_freikommen', False) is True
                 else {'aktiv': False, 'gleichlauf': False})
        if stand['aktiv'] and stand['gleichlauf']:
            if self.gleichlauf_seit is None:
                self.gleichlauf_seit = self.uhr.now
        else:
            self.gleichlauf_seit = None
        seit = (None if self.gleichlauf_seit is None
                else self.uhr.now - self.gleichlauf_seit)
        return -gl.knoten_tempo_mps(self.fk, seit)

    def takt(self, n=1, dt=TAKT):
        gate = self.gate
        for _ in range(n):
            self.uhr.now += dt
            last = self.output[-1] if self.output else Twist()
            if self.fahrwerk is not None:
                self.fahrwerk.schritt(self, last, dt)
            else:
                self.v = last.linear.x * self.folgt
                self.w = last.angular.z + self.stoerung_w
                self.yaw += self.w * dt
                self.x += self.v * dt * math.cos(self.yaw)
                self.y += self.v * dt * math.sin(self.yaw)
            self.lagen.append((self.x, self.y, self.yaw))
            if self.status is not None:
                gate._on_status(String(data=json.dumps(self.status)))
            if self.ready is not None:
                gate._on_localization(Bool(data=self.ready))
            if self.estop is not None:
                gate._on_estop(Bool(data=self.estop))
            if self.epoch is not None:
                gate._on_continuity(String(data=self.epoch))
            if self.window is not None:
                gate._on_look_around_window(UInt32(data=self.window))
            if self.scan is not None:
                gate._on_explore_scan(self.scan)
            if not self.odom_aus:
                gate._on_odom(odom(self.x, self.y, self.yaw, self.v, self.w))
            if not self.rad_aus and self.fahrwerk is not None:
                links, rechts = self.fahrwerk.gemessen()
                gate._on_freikommen_rad(odom(
                    v=(links + rechts) / 2.0,
                    w=(rechts - links) / gl.SPURWEITE_M))
            elif not self.rad_aus:
                gate._on_freikommen_rad(odom(
                    v=last.linear.x * self.rad_folgt,
                    w=last.angular.z * self.rad_folgt + self.stoerung_w))
            if self.nav is not None:
                gate._on_command(twist(*self.nav))
            if self.look is not None:
                gate._on_search_command(twist(angular_z=self.look))
            befehl = self.knoten_befehl()
            self.fk_gesendet.append(befehl)
            if befehl is not None:
                gate._on_freikommen_command(twist(befehl))
            gate._publish()
            self.gesendet.append(self.output[-1])
            self.modi.append(gate._mode)
        return self

    def vorwaerts(self, strecke, tempo=0.1):
        self.fk = None
        self.nav = (tempo, 0.0)
        self.takt(int(round(strecke / tempo / TAKT)))
        return self

    def drehen(self, grad, tempo=0.2):
        self.fk = None
        self.nav = (0.0, math.copysign(tempo, grad))
        self.takt(int(round(abs(math.radians(grad)) / tempo / TAKT)))
        return self

    def halt(self, sekunden=0.6):
        """Regler haelt: Nullen, dann kein Befehl; Amadeus steht."""
        self.nav = (0.0, 0.0)
        self.takt(3)
        self.nav = None
        self.takt(int(round(sekunden / TAKT)))
        return self

    def zurueck(self, sekunden=12.0, tempo=RUECK):
        """Knoten befiehlt rueckwaerts, bis das Tor nicht mehr aktiv ist."""
        self.nav = None
        self.fk = tempo
        start = len(self.gesendet)
        aktiv_gesehen = False
        for _ in range(int(round(sekunden / TAKT))):
            self.takt()
            aktiv = self.gate._freikommen_active
            aktiv_gesehen = aktiv_gesehen or aktiv
            if aktiv_gesehen and not aktiv:
                break
        self.fk = 0.0
        self.takt(3)
        self.fk = None
        self.takt(10)
        return self.gesendet[start:]

    def bis_voll(self, sekunden=4.0):
        """Takte, bis der Ausgang das Ziel fk erreicht (Anlauf und Rampe des
        Knotens); danach laeuft die Rueckfahrt mit fk."""
        for _ in range(int(round(sekunden / TAKT))):
            self.takt()
            if self.gesendet[-1].linear.x == self.fk:
                return self
        raise AssertionError('Ziel nicht erreicht: Anlauf oder Rampe haengen')

    @property
    def rueckwaerts_gesendet(self):
        return [m for m in self.gesendet if m.linear.x < 0.0]


def bereit(uhr, strecke=1.0, **kwargs):
    """Tor mit Schalter; Raumfahrt, 1 m geradeaus gefahren, Regler haelt."""
    gate, output, log, stand = make_gate(uhr, **kwargs)
    welt = Welt(uhr, gate, output)
    welt.takt(4)   # Eingaenge frisch
    welt.vorwaerts(strecke).halt()
    return gate, welt, log, stand


def rueckwaerts_in(messages):
    return [m for m in messages if m.linear.x < 0.0]


# ---------------------------------------------------------------------------
# Reine Funktionen
# ---------------------------------------------------------------------------
def test_werte_nur_gerade_rueckwaerts():
    assert freikommen_values_valid((RUECK, 0, 0, 0, 0, 0))
    assert freikommen_values_valid((0.0, 0, 0, 0, 0, 0))
    assert freikommen_values_valid((-0.036, 0, 0, 0, 0, 0))
    for falsch in ((0.01, 0, 0, 0, 0, 0), (-0.0361, 0, 0, 0, 0, 0),
                   (-0.049, 0, 0, 0, 0, 0),
                   (-0.05, 0, 0, 0, 0, 0), (RUECK, 0.01, 0, 0, 0, 0),
                   (RUECK, 0, 0.01, 0, 0, 0), (RUECK, 0, 0, 0.01, 0, 0),
                   (RUECK, 0, 0, 0, 0.01, 0), (RUECK, 0, 0, 0, 0, 0.01),
                   (math.nan, 0, 0, 0, 0, 0), (RUECK, 0, 0, 0, 0, math.inf),
                   (True, 0, 0, 0, 0, 0), (RUECK, 0, 0, 0, 0)):
        assert not freikommen_values_valid(falsch), falsch


def test_nav_nur_vorwaerts_mit_schalter():
    assert nav_values_forward_only((0.1, 0, 0, 0, 0, 0.2))
    assert nav_values_forward_only((0.0, 0, 0, 0, 0, -0.2))
    assert nav_values_forward_only((-0.0, 0, 0, 0, 0, 0))
    assert not nav_values_forward_only((-0.01, 0, 0, 0, 0, 0))
    assert not nav_values_forward_only((math.nan, 0, 0, 0, 0, 0))


def test_tempo_unter_der_bestaetigten_grenze_auch_gerundet():
    """0,036 m/s ergibt mit Radradius und Getriebe 55 Motor-U/min; auch mit
    einem stehenden Rad bleibt jede Ecke gerundet bei hoechstens 0,050 m/s
    (Gegenpruefung F0, Befund 2; vorher 0,049 m/s, Ecke dann 0,0668)."""
    assert FREIKOMMEN_MAX_RUECK_MPS == gl.FAHRT_MAX_MPS == 0.036
    assert FREIKOMMEN_MAX_RUECK_MPS * gl.HEBEL_STEHENDES_RAD <= gl.TEMPO_MAX_MPS
    params = yaml.safe_load(
        (REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
        .read_text(encoding='utf-8'))
    p = next(iter(params.values()))['ros__parameters']
    radius, getriebe = p['wheel_radius_m'], p['gear_ratio']
    motor = round(FREIKOMMEN_MAX_RUECK_MPS / (2 * math.pi * radius) * 60 * getriebe)
    rad = motor / getriebe / 60 * 2 * math.pi * radius
    assert motor == 55
    assert gl.eckentempo(-rad, 0.0) <= gl.TEMPO_MAX_MPS


@pytest.mark.parametrize('value,kwargs,error', [
    ('true', {}, 'true oder false'),
    (1, {}, 'true oder false'),
    (True, {'require_localization': False}, 'require_localization'),
    (True, {'allow_explore': True}, 'allow_explore_mission'),
    (True, {'allow_search': True}, 'allow_localization_search'),
    (True, {'allow_stage3': True}, 'allow_stage3_motion_diagnostic'),
    (True, {'require_near_field': False, 'room_without_near_field': False},
     'room_motion_without_near_field'),
])
def test_startpruefung_lehnt_ab(value, kwargs, error):
    args = dict(require_localization=True, allow_explore=False,
                allow_search=False, allow_stage3=False,
                require_near_field=False, room_without_near_field=True)
    args.update(kwargs)
    with pytest.raises(ValueError, match=error):
        freikommen_checked(value, **args)


def test_startpruefung_nimmt_an():
    assert freikommen_checked(True, True, False, False, False, False, True)
    assert freikommen_checked(True, True, False, False, False, True, False)
    # false: keine neue Bedingung
    assert freikommen_checked(False, False, True, True, True, False, False) is False


def test_raumstatus_nur_fahre_zum_raum_ohne_abbruch():
    assert freikommen_room_status(ROOM)
    for falsch in (dict(ROOM, phase='nav2_ziel_senden'),
                   dict(ROOM, phase='abbruch_angefordert'),
                   dict(ROOM, cancel_pending=True),
                   {k: v for k, v in ROOM.items() if k != 'cancel_pending'},
                   dict(ROOM, state='failed'),
                   dict(ROOM, active_command={'type': 'explore'}),
                   dict(ROOM, active_command=None), IDLE, None, [], 'x'):
        assert not freikommen_room_status(falsch), falsch


def test_fahrt_beendet_nur_bei_empfangenem_ende():
    assert fahrt_beendet(IDLE) and fahrt_beendet(FAILED)
    assert fahrt_beendet(dict(ROOM, state='canceled'))
    assert not fahrt_beendet(ROOM)
    assert not fahrt_beendet(dict(ROOM, phase='nav2_ziel_senden'))
    # unlesbar ist kein Ende (Zaehler bleiben)
    assert not fahrt_beendet(None) and not fahrt_beendet([1])


def test_stetigkeit_gueltig():
    assert stetigkeit_gueltig(EPOCHE, JETZT, EPOCHE, JETZT + 1.0)
    assert not stetigkeit_gueltig(EPOCHE, JETZT, EPOCHE, JETZT + 1.01)
    assert not stetigkeit_gueltig('', JETZT, EPOCHE, JETZT)
    assert not stetigkeit_gueltig(EPOCHE, JETZT, EPOCHE_2, JETZT)
    assert not stetigkeit_gueltig(EPOCHE, None, EPOCHE, JETZT)
    assert not stetigkeit_gueltig('A' * 32, JETZT, 'A' * 32, JETZT)


def test_verzicht_auf_nahbereich_nur_mit_beiden_schluesseln_und_laser():
    assert freikommen_near_field_waived(True, False, JETZT, JETZT + 0.8, 0.8)
    assert not freikommen_near_field_waived(True, False, JETZT, JETZT + 0.81, 0.8)
    assert not freikommen_near_field_waived(False, False, JETZT, JETZT, 0.8)
    assert not freikommen_near_field_waived(True, True, JETZT, JETZT, 0.8)
    assert not freikommen_near_field_waived(True, False, None, JETZT, 0.8)


GRUNDLAGE = dict(estop_clear=True, hwt_ready=True, tf_ready=True,
                 status=ROOM, status_fresh=True, localization_ok=True,
                 stetigkeit_ok=True, near_field_ok=True, scan_ok=True,
                 halt_punkte=0, odom_ok=True, raeder_ok=True)


@pytest.mark.parametrize('name,falsch,grund', [
    ('estop_clear', None, 'not_aus'),
    ('estop_clear', False, 'not_aus'), ('hwt_ready', False, 'kreisel'),
    ('tf_ready', False, 'tf'), ('status_fresh', False, 'status_alt'),
    ('status', dict(ROOM, phase='nav2_ziel_senden'), 'fahrt'),
    ('localization_ok', False, 'lage'), ('stetigkeit_ok', False, 'stetigkeit'),
    ('near_field_ok', False, 'nahbereich'), ('scan_ok', False, 'laser'),
    ('halt_punkte', None, 'laser'), ('halt_punkte', 4, 'haltebereich_belegt'),
    ('odom_ok', False, 'odom_alt'), ('raeder_ok', False, 'raeder_alt'),
    ('raeder_ok', None, 'raeder_alt')])
def test_jede_bedingung_einzeln_sperrt(name, falsch, grund):
    assert freikommen_authorized(**GRUNDLAGE)
    assert freikommen_sperrgrund(**dict(GRUNDLAGE, **{name: falsch})) == grund
    assert grund in FREIKOMMEN_SPERRGRUENDE


def test_haltepunkte_drei_frei_vier_belegt():
    assert freikommen_sperrgrund(**dict(GRUNDLAGE, halt_punkte=3)) == ''
    assert freikommen_sperrgrund(**dict(GRUNDLAGE, halt_punkte=4)) == \
        'haltebereich_belegt'


def test_notaus_vor_allem():
    alles_falsch = {name: False for name in GRUNDLAGE}
    alles_falsch.update(status=None, halt_punkte=99)
    assert freikommen_sperrgrund(**alles_falsch) == 'not_aus'


# ---------------------------------------------------------------------------
# Haltebereich: gleiche Geometrie und Zaehlung wie der Kollisionsmonitor
# ---------------------------------------------------------------------------
def _monitor():
    return yaml.safe_load(
        (REPO / 'src' / 'robot_bringup' / 'config'
         / 'kollisionsmonitor_raumfahrt.yaml').read_text(encoding='utf-8'))[
        'collision_monitor']['ros__parameters']


def test_haltebereich_aus_der_datei_des_monitors():
    p = _monitor()
    assert p['polygons'] == ['StopVorne']
    punkte = p['StopVorne']['points']
    assert tuple(zip(punkte[0::2], punkte[1::2])) == FREIKOMMEN_HALTEBEREICH
    assert p['StopVorne']['max_points'] == FREIKOMMEN_HALT_MEHR_ALS
    assert p['StopVorne']['action_type'] == 'stop'


def test_haltebereich_zaehlt_wie_das_pruefwerkzeug():
    pfad = REPO / 'tools' / 'kartierung'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    import raumfahrt_pruefen as rp
    assert tuple(rp.HALTEBEREICH) == FREIKOMMEN_HALTEBEREICH
    assert rp.HALT_AB_MEHR_ALS == FREIKOMMEN_HALT_MEHR_ALS
    rng = random.Random(3)
    for _ in range(60):
        ranges = [math.nan if i in MAST else rng.choice(
            (3.0, rng.uniform(0.02, 0.6), math.inf, math.nan))
            for i in range(STRAHLEN)]
        scan = laser_scan(ranges)
        werkzeug = rp.punkte_im_haltebereich(
            {'angle_min': scan.angle_min, 'angle_increment': scan.angle_increment,
             'range_min': scan.range_min, 'range_max': scan.range_max,
             'ranges': ranges}, LASER_TF)
        assert haltebereich_punkte(
            ranges, scan.angle_min, scan.angle_increment, scan.range_min,
            scan.range_max, LASER_TF) == werkzeug


def test_haltepunkte_im_testscan():
    for anzahl in (0, 3, 4, 10):
        scan = scan_mit_haltepunkten(anzahl)
        assert haltebereich_punkte(
            scan.ranges, scan.angle_min, scan.angle_increment, scan.range_min,
            scan.range_max, LASER_TF) == anzahl


# ---------------------------------------------------------------------------
# Ablauf: Rueckfahrt auf der Spur
# ---------------------------------------------------------------------------
def test_rueckfahrt_nach_gerader_fahrt(uhr):
    gate, welt, log, stand = bereit(uhr)
    assert welt.rueckwaerts_gesendet == []
    x0 = welt.x
    gesendet = welt.zurueck()
    rueck = rueckwaerts_in(gesendet)
    assert rueck, 'keine Rueckfahrt'
    # nur gerade rueckwaerts; seit der Anlauf-Sicherung zuerst der Anlauf
    # (hoechstens 0,010 m/s), dann die Rampe des Knotens bis zum Ziel
    for message in rueck:
        assert werte(message)[1:] == (0.0, 0.0, 0.0, 0.0, 0.0)
        assert RUECK <= message.linear.x < 0.0
    assert -gl.ANLAUF_MAX_MPS <= rueck[0].linear.x
    assert sum(1 for m in rueck if m.linear.x == RUECK) > len(rueck) / 2
    gefahren = x0 - welt.x
    ziel = 0.40 - 2 * fs.ANHALTEWEG_M
    # bis zum Ziel (zulaessig minus zwei Anhaltewege), ein Takt Nachlauf
    assert ziel - 0.01 <= gefahren <= ziel + abs(RUECK) * TAKT + 1e-9
    assert gate._freikommen_count == 1
    assert gate._freikommen_block == 'weg'
    assert gate._freikommen_spur.leer
    assert gate._freikommen_track_reason == 'rueckfahrt'
    # Modus freikommen genau, solange rueckwaerts durchging
    assert FREIKOMMEN_MODE in welt.modi


def test_ohne_vorwaertsfahrt_keine_rueckfahrt(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.takt(10)
    welt.zurueck(3.0)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == fs.GRUND_KEINE_SPUR


def test_vorwaertsfahrt_bei_gesperrtem_tor_zaehlt_nicht(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    # Amadeus faehrt (von Hand, Odometrie), das Tor ist nicht im Modus mission
    welt.status = IDLE
    for i in range(40):
        uhr.now += TAKT
        gate._on_odom(odom(0.005 * i, 0.0, 0.0, 0.1, 0.0))
        gate._publish()
    assert gate._mode != 'mission'
    assert gate._freikommen_spur.leer


def test_vorwaertsfahrt_ohne_kennung_zaehlt_nicht(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.epoch = ''
    welt.takt(4)
    welt.vorwaerts(1.0)
    assert set(welt.modi[-10:]) == {'mission'}
    assert gate._freikommen_spur.leer
    welt.halt()
    welt.zurueck(2.0)
    assert welt.rueckwaerts_gesendet == []


def test_aufnahme_im_rueckruf_nur_mit_kennung(uhr):
    """Die Odometrie nimmt ohne gueltige Kennung nichts auf, schon im
    Rueckruf (nicht erst durch das Leeren im naechsten Takt)."""
    gate, output, _, _ = make_gate(uhr)
    gate._mode = 'mission'
    uhr.now += TAKT
    gate._on_odom(odom(0.0, 0.0, 0.0, 0.1))
    uhr.now += TAKT
    gate._on_odom(odom(0.005, 0.0, 0.0, 0.1))
    assert gate._freikommen_spur.leer
    gate._on_continuity(String(data=EPOCHE))
    uhr.now += TAKT
    gate._on_odom(odom(0.01, 0.0, 0.0, 0.1))
    assert not gate._freikommen_spur.leer
    assert gate._freikommen_spur_epoch == EPOCHE
    # im Modus blocked keine Aufnahme
    gate._freikommen_spur.leeren('test')
    gate._mode = 'blocked'
    uhr.now += TAKT
    gate._on_odom(odom(0.015, 0.0, 0.0, 0.1))
    assert gate._freikommen_spur.leer


def test_neue_kennung_leert_die_spur_im_rueckruf(uhr):
    gate, welt, _, _ = bereit(uhr)
    assert not gate._freikommen_spur.leer
    gate._on_continuity(String(data=EPOCHE_2))
    assert gate._freikommen_spur.leer
    assert gate._freikommen_track_reason == 'stetigkeit'


def test_aktivierung_erst_nach_0_3_s_ruhe(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.takt(4).vorwaerts(1.0)
    welt.nav = (0.0, 0.0)              # Regler haelt mit Nullen
    welt.fk = RUECK                    # Knoten fragt sofort
    ruhe_ab = None
    erste_rueckfahrt = None
    for _ in range(40):
        welt.takt()
        if gate._freikommen_standing_since is not None and ruhe_ab is None:
            ruhe_ab = gate._freikommen_standing_since
        if welt.gesendet[-1].linear.x < 0.0 and erste_rueckfahrt is None:
            erste_rueckfahrt = uhr.now
        if erste_rueckfahrt is None and ruhe_ab is not None:
            assert gate._freikommen_block == 'kein_stillstand'
    assert ruhe_ab is not None and erste_rueckfahrt is not None
    assert erste_rueckfahrt - ruhe_ab >= 0.3 - 1e-9


def test_drehen_auf_der_stelle_nimmt_nicht_auf_und_sperrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.drehen(10).halt()
    welt.zurueck(2.0)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == fs.GRUND_SPUR_ZU_KURZ


def test_kurze_spur_unter_der_mindestlaenge(uhr):
    gate, welt, _, _ = bereit(uhr, strecke=0.15)
    welt.zurueck(2.0)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == fs.GRUND_SPUR_ZU_KURZ


def test_spur_zu_alt_nach_langem_halt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.halt(fs.SPUR_ALTER_S + 1.0)
    welt.zurueck(2.0)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == fs.GRUND_SPUR_ZU_ALT


def test_kurze_spur_kurze_rueckfahrt(uhr):
    gate, welt, _, _ = bereit(uhr, strecke=0.25)
    x0 = welt.x
    welt.zurueck()
    assert welt.rueckwaerts_gesendet
    assert gate._freikommen_allowed_m <= 0.25 + 1e-9
    assert x0 - welt.x <= gate._freikommen_allowed_m - 2 * fs.ANHALTEWEG_M \
        + abs(RUECK) * TAKT + 1e-9


def test_nie_ueber_040_bei_langer_spur(uhr):
    gate, welt, _, _ = bereit(uhr, strecke=1.0)
    x0 = welt.x
    welt.zurueck(20.0)
    assert gate._freikommen_allowed_m == pytest.approx(fs.RUECK_MAX_M)
    assert x0 - welt.x < fs.RUECK_MAX_M - fs.ANHALTEWEG_M


def test_nach_der_rueckfahrt_spur_leer_zweite_erst_nach_neuer_vorwaertsfahrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck()
    n = len(welt.rueckwaerts_gesendet)
    assert n
    welt.halt()
    welt.zurueck(2.0)
    assert len(welt.rueckwaerts_gesendet) == n
    assert gate._freikommen_block == fs.GRUND_KEINE_SPUR
    # neue Vorwaertsfahrt 0,25 m: zweite Rueckfahrt hoechstens so lang
    welt.vorwaerts(0.25).halt()
    x0 = welt.x
    welt.zurueck()
    assert len(welt.rueckwaerts_gesendet) > n
    assert gate._freikommen_allowed_m <= 0.25 + 1e-9
    assert x0 - welt.x <= 0.25


def test_weg_null_am_ziel_auch_wenn_der_knoten_weiter_befiehlt(uhr):
    gate, welt, _, _ = bereit(uhr)
    x0 = welt.x
    welt.nav = None
    welt.fk = RUECK                    # Befehl laeuft weiter
    for _ in range(int(12.0 / TAKT)):
        welt.takt()
        if gate._freikommen_block == 'weg':
            break
    assert gate._freikommen_active is False
    gefahren = x0 - welt.x
    assert gefahren <= 0.40 - 2 * fs.ANHALTEWEG_M + abs(RUECK) * TAKT + 1e-9
    # nach dem Ende keine zweite Aktivierung aus demselben Befehl
    ende = len(welt.gesendet)
    welt.takt(int(5.0 / TAKT))
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[ende:])
    assert gate._freikommen_block == 'weg' and gate._freikommen_count == 1


# ---------------------------------------------------------------------------
# Frist und Fortschritt je Rueckfahrt (seit der Gegenpruefung): das Tor
# beendet eine Rueckfahrt selbst, fuer jeden Sender des Eingangs
# ---------------------------------------------------------------------------
def test_frist_und_fortschritt_reine_funktion():
    frist = freikommen_frist_s(0.40)
    assert frist == pytest.approx(0.40 / FREIKOMMEN_MAX_RUECK_MPS
                                  + FREIKOMMEN_OHNE_FORTSCHRITT_S + 1.5)
    assert freikommen_lauf_sperrgrund(JETZT + frist, JETZT, 0.40, JETZT + frist) == ''
    assert freikommen_lauf_sperrgrund(
        JETZT + frist + 0.01, JETZT, 0.40, JETZT + frist) == 'zeit'
    assert freikommen_lauf_sperrgrund(
        JETZT + 5.0, JETZT, 0.40, JETZT + 5.0 - FREIKOMMEN_OHNE_FORTSCHRITT_S) == ''
    assert freikommen_lauf_sperrgrund(
        JETZT + 5.0, JETZT, 0.40,
        JETZT + 5.0 - FREIKOMMEN_OHNE_FORTSCHRITT_S - 0.01) == 'ohne_fortschritt'
    for falsch in (None, math.nan, math.inf, True, 'x'):
        assert freikommen_lauf_sperrgrund(falsch, JETZT, 0.40, JETZT) == 'zeit'
        assert freikommen_lauf_sperrgrund(JETZT, JETZT, 0.40, falsch) == 'zeit'
    assert 'zeit' in FREIKOMMEN_SPERRGRUENDE
    assert 'ohne_fortschritt' in FREIKOMMEN_SPERRGRUENDE


def test_frist_und_fortschritt_lassen_dem_knoten_den_vortritt():
    """Die Grenzen des Tors liegen ueber denen des Knotens (der endet zuerst
    und mit eigenem Grund) und unter time_allowance des Baums."""
    from robot_navigation import freikommen as knoten
    assert FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S == 3.0
    assert knoten.OHNE_FORTSCHRITT_S <= FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S
    assert FREIKOMMEN_OHNE_FORTSCHRITT_S > FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S
    assert FREIKOMMEN_FORTSCHRITT_M == pytest.approx(knoten.FORTSCHRITT_M)
    for zulaessig in (fs.ZUL_MIN_M, 0.30, fs.RUECK_MAX_M):
        ziel = zulaessig - 2.0 * fs.ANHALTEWEG_M
        knoten_frist = (ziel / knoten.BEFEHL_MPS
                        + FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S
                        + knoten.ZEIT_RESERVE_S)
        assert freikommen_frist_s(zulaessig) > knoten_frist
    baum = (REPO / 'src' / 'mission_manager' / 'behavior_trees'
            / 'navigate_to_pose_raumfahrt_freikommen.xml').read_text(encoding='utf-8')
    import re
    zeit = float(re.search(r'time_allowance="([0-9.]+)"', baum).group(1))
    assert freikommen_frist_s(fs.RUECK_MAX_M) < zeit


def test_blockiert_hinten_tor_endet_ohne_fortschritt(uhr):
    """Befund der Gegenpruefung: Nach 0,10 m steht Amadeus (etwas dahinter),
    der Sender befiehlt weiter rueckwaerts. Frueher liess das Tor das beliebig
    lange durch; jetzt endet die Rueckfahrt nach der Frist ohne Fortschritt."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(int(round(0.10 / abs(RUECK) / TAKT)))
    assert gate._freikommen_active
    welt.folgt = 0.0
    ab = len(welt.gesendet)
    welt.takt(int(round((FREIKOMMEN_OHNE_FORTSCHRITT_S + 1.0) / TAKT)))
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'ohne_fortschritt'
    rueck = [i for i, m in enumerate(welt.gesendet[ab:]) if m.linear.x < 0.0]
    assert rueck, 'vor der Frist geht die Rueckfahrt weiter'
    # letzter Rueckwaertsbefehl spaetestens Frist + ein Takt nach dem Blockieren
    assert (rueck[-1] + 1) * TAKT <= FREIKOMMEN_OHNE_FORTSCHRITT_S + TAKT + 1e-9
    # derselbe Befehl laeuft weiter: nie wieder rueckwaerts
    weiter = len(welt.gesendet)
    welt.takt(int(round(10.0 / TAKT)))
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[weiter:])
    assert gate._freikommen_count == 1


def test_frist_je_rueckfahrt_auch_bei_langsamem_fortschritt(uhr):
    """Amadeus kriecht (Schlupf): alle 2,6 s 1 cm, also Fortschritt, aber der
    Weg reicht nie bis zur Weggrenze. Die Frist beendet die Rueckfahrt."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.folgt = 0.01 / 2.6 / abs(RUECK)
    for _ in range(10):
        welt.takt()
        if gate._freikommen_active:
            break
    assert gate._freikommen_active
    t0 = gate._freikommen_active_at
    frist = freikommen_frist_s(gate._freikommen_allowed_m)
    letzte_rueck = None
    for _ in range(int(round((frist + 2.0) / TAKT))):
        welt.takt()
        if welt.gesendet[-1].linear.x < 0.0:
            letzte_rueck = uhr.now
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'zeit'
    assert letzte_rueck is not None and letzte_rueck - t0 > frist - 1.0
    assert letzte_rueck - t0 <= frist + 1e-9
    assert gate._freikommen_driven_m < gate._freikommen_allowed_m - 0.2


def test_normale_rueckfahrt_ohne_frist_und_fortschritt_als_grund(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck()
    assert gate._freikommen_block == 'weg'


def test_abweichung_von_der_kette_null(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    assert gate._freikommen_active
    # seitlicher Schlupf (Schwelle), 4 mm je Takt: kein Sprung, aber mehr
    # als 2 cm neben der Kette. Seit der Anlauf-Sicherung endet das schon,
    # wenn die Ecken mehr als 8 mm neben ihrer Spur liegen (ecke), bevor die
    # Achse 2 cm neben der Kette liegt (abweichung).
    y0 = welt.y
    for _ in range(8):
        welt.y += 0.004
        welt.takt()
        if not gate._freikommen_active:
            break
    assert gate._freikommen_active is False
    assert gate._freikommen_block == fs.GRUND_ECKE
    assert gl.ECKE_MAX_M < welt.y - y0 <= gl.ECKE_MAX_M + 0.004 + 1e-9
    assert is_zero(welt.gesendet[-1])
    welt.takt(20)
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[-20:])


def test_abweichung_der_achse_vor_der_eckenpruefung(uhr):
    """Ein seitlicher Satz von 25 mm (kein Sprung der Odometrie): die Achse
    liegt mehr als 2 cm neben der Kette, abweichung wird zuerst geprueft."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    assert gate._freikommen_active
    welt.y += 0.025
    welt.takt()
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'abweichung'
    assert is_zero(welt.gesendet[-1])


def test_drehung_waehrend_der_rueckfahrt_null(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    welt.yaw += math.radians(16)
    welt.takt()
    assert gate._freikommen_block == 'abweichung'
    assert is_zero(welt.gesendet[-1])


def test_stand_sieben_felder_aktiv_genau_im_modus(uhr):
    gate, welt, _, stand = bereit(uhr)
    stand.clear()
    welt.zurueck()
    staende = [json.loads(m.data) for m in stand]
    assert staende
    for eintrag in staende:
        assert set(eintrag) == {'schema', 'aktiv', 'zulaessig_m', 'gefahren_m',
                                'rueckfahrten', 'sperrgrund', 'spur_grund',
                                'gleichlauf'}
        # Gleichlauf nur in einer Aktivierung
        assert not eintrag['gleichlauf'] or eintrag['aktiv']
        assert eintrag['schema'] == FREIKOMMEN_STAND_SCHEMA
    assert any(e['aktiv'] for e in staende)
    assert staende[-1]['aktiv'] is False and staende[-1]['rueckfahrten'] == 1
    assert staende[-1]['zulaessig_m'] == pytest.approx(0.40)
    assert staende[-1]['sperrgrund'] == 'weg'


def test_aktiv_im_stand_genau_in_takten_mit_modus_freikommen(uhr):
    gate, welt, _, stand = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    for _ in range(int(12.0 / TAKT)):
        welt.takt()
        assert gate._freikommen_stand()['aktiv'] == (gate._mode == FREIKOMMEN_MODE)
        if gate._freikommen_block == 'weg':
            break


def test_stand_kommt_mit_5_hz_auch_ohne_aenderung(uhr):
    gate, welt, _, stand = bereit(uhr)
    stand.clear()
    welt.takt(20)              # 1 s, nichts aendert sich
    assert 5 <= len(stand) <= 6


def test_auslauf_null_bis_amadeus_steht(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(20)
    assert gate._freikommen_active
    welt.fk = 0.0                     # Knoten ist fertig
    welt.takt()
    assert is_zero(welt.gesendet[-1]) and gate._mode == FREIKOMMEN_MODE
    welt.takt(3)
    assert gate._freikommen_active is False
    assert gate._freikommen_block == ''


def test_auslauf_nach_einem_takt_ruhe_auch_bei_altem_befehl(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(20)
    welt.fk = None                     # Knoten schweigt
    welt.takt(10)
    assert gate._freikommen_active is False
    # nach der Befehlsfrist (0,25 s) null, dann Ende in Ruhe
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[-4:])
    assert gate._freikommen_block == ''


# ---------------------------------------------------------------------------
# Jede Sperre einzeln: keine Rueckfahrt
# ---------------------------------------------------------------------------
def _sperre(name, gate, welt, uhr):
    if name == 'notaus_gedrueckt':
        welt.estop = True
    elif name == 'notaus_alt':
        welt.estop = None
        welt.takt(int(1.2 / TAKT))
    elif name == 'lage_nicht_bereit':
        welt.ready = False
    elif name == 'lage_alt':
        welt.ready = None
        welt.takt(int(1.2 / TAKT))
    elif name == 'stetigkeit_leer':
        welt.epoch = ''
    elif name == 'stetigkeit_anders':
        welt.epoch = EPOCHE_2
    elif name == 'stetigkeit_alt':
        welt.epoch = None
        welt.takt(int(1.2 / TAKT))
    elif name == 'tf':
        gate._motion_tf_authorized = lambda: False
    elif name == 'hwt_wartet':
        gate._hwt_resume_pending = True
    elif name == 'phase_ziel_senden':
        welt.status = dict(ROOM, phase='nav2_ziel_senden')
    elif name == 'anderer_auftrag':
        welt.status = dict(ROOM, active_command={'type': 'explore'})
    elif name == 'abbruch_angefordert':
        welt.status = dict(ROOM, cancel_pending=True)
    elif name == 'status_alt':
        welt.status = None
        welt.takt(int(1.2 / TAKT))
    elif name == 'status_unlesbar':
        welt.status = None
        gate._on_status(String(data='kein json'))
    elif name == 'laser_alt':
        welt.scan = None
        welt.takt(int(1.0 / TAKT))
    elif name == 'laser_unplausibel':
        welt.scan = laser_scan([math.nan] * STRAHLEN)
    elif name == 'laser_falscher_rahmen':
        welt.scan = laser_scan(frame='base_link')
    elif name == 'haltebereich_belegt':
        welt.scan = scan_mit_haltepunkten(4)
    elif name == 'odom_alt':
        welt.odom_aus = True
        welt.takt(int(0.6 / TAKT))
    elif name == 'nicht_in_ruhe':
        # Amadeus dreht sich langsam (von aussen): keine Ruhe laut /odom
        welt.stoerung_w = 0.05
    elif name == 'regler_befiehlt':
        welt.nav = (0.05, 0.0)
    elif name == 'nahbereich_fehlt':
        gate._room_motion_without_near_field = False
    elif name == 'raeder_alt':
        # Radsensoren schweigen (Anlauf-Sicherung): Raddrehung unbekannt
        welt.rad_aus = True
        welt.takt(int(0.3 / TAKT))
    else:
        raise KeyError(name)


# Sperre -> (Grund vor der Aktivierung, Grund beim Ende einer Rueckfahrt).
# Eine neue Kennung der Stetigkeit leert die Spur: vorher keine_spur (Grund
# der Spur: stetigkeit), waehrend der Rueckfahrt stetigkeit.
SPERREN = {
    'notaus_gedrueckt': ('not_aus', 'not_aus'),
    'notaus_alt': ('not_aus', 'not_aus'),
    'lage_nicht_bereit': ('lage', 'lage'),
    'lage_alt': ('lage', 'lage'),
    'stetigkeit_leer': ('stetigkeit', 'stetigkeit'),
    'stetigkeit_anders': (fs.GRUND_KEINE_SPUR, 'stetigkeit'),
    'stetigkeit_alt': ('stetigkeit', 'stetigkeit'),
    'tf': ('tf', 'tf'),
    'hwt_wartet': ('kreisel', 'kreisel'),
    'phase_ziel_senden': ('fahrt', 'fahrt'),
    'anderer_auftrag': ('fahrt', 'fahrt'),
    'abbruch_angefordert': ('fahrt', 'fahrt'),
    'status_alt': ('status_alt', 'status_alt'),
    'status_unlesbar': ('status_alt', 'status_alt'),
    'laser_alt': ('laser', 'laser'),
    'laser_unplausibel': ('laser', 'laser'),
    'laser_falscher_rahmen': ('laser', 'laser'),
    'haltebereich_belegt': ('haltebereich_belegt', 'haltebereich_belegt'),
    'odom_alt': ('odom_alt', 'odom_alt'),
    'nicht_in_ruhe': ('kein_stillstand', None),
    'regler_befiehlt': ('konflikt', 'konflikt'),
    'nahbereich_fehlt': ('nahbereich', 'nahbereich'),
    'raeder_alt': ('raeder_alt', 'raeder_alt'),
}


@pytest.mark.parametrize('name', sorted(SPERREN))
def test_jede_sperre_einzeln_keine_rueckfahrt(uhr, name):
    gate, welt, _, _ = bereit(uhr)
    _sperre(name, gate, welt, uhr)
    welt.fk = RUECK
    welt.takt(int(2.0 / TAKT))
    assert welt.rueckwaerts_gesendet == [], name
    assert gate._freikommen_active is False
    assert gate._freikommen_block == SPERREN[name][0]
    assert gate._freikommen_block in FREIKOMMEN_SPERRGRUENDE


@pytest.mark.parametrize('name', sorted(SPERREN))
def test_jede_sperre_waehrend_der_rueckfahrt_null(uhr, name):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.bis_voll()
    assert gate._freikommen_active and welt.gesendet[-1].linear.x == RUECK
    if name == 'nicht_in_ruhe':
        pytest.skip('Ruhe gilt nur vor der Aktivierung')
    _sperre(name, gate, welt, uhr)
    welt.takt(int(1.5 / TAKT))
    assert gate._freikommen_active is False, name
    assert gate._freikommen_block == SPERREN[name][1]
    assert welt.gesendet[-1].linear.x >= 0.0
    # nach der Sperre nie wieder rueckwaerts
    letzte = welt.gesendet[-int(1.0 / TAKT):]
    assert all(m.linear.x >= 0.0 for m in letzte), name


@pytest.mark.parametrize('name,grund', [
    ('notaus_gedrueckt', 'not_aus'), ('lage_nicht_bereit', 'lage'),
    ('stetigkeit_anders', 'stetigkeit'), ('stetigkeit_leer', 'stetigkeit'),
    ('haltebereich_belegt', 'haltebereich_belegt'),
    ('laser_unplausibel', 'laser'), ('status_unlesbar', 'status_alt')])
def test_sofort_null_im_selben_rueckruf(uhr, name, grund):
    """NOT-AUS, Lage, Stetigkeit, Laser und Status beenden die Rueckfahrt im
    Rueckruf selbst, nicht erst im naechsten Takt."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    assert gate._freikommen_active
    count = len(welt.output)
    if name == 'notaus_gedrueckt':
        gate._on_estop(Bool(data=True))
    elif name == 'lage_nicht_bereit':
        gate._on_localization(Bool(data=False))
    elif name == 'stetigkeit_anders':
        gate._on_continuity(String(data=EPOCHE_2))
    elif name == 'stetigkeit_leer':
        gate._on_continuity(String(data=''))
    elif name == 'haltebereich_belegt':
        gate._on_explore_scan(scan_mit_haltepunkten(4))
    elif name == 'laser_unplausibel':
        gate._on_explore_scan(laser_scan([math.nan] * STRAHLEN))
    elif name == 'status_unlesbar':
        gate._on_status(String(data='kein json'))
    assert gate._freikommen_active is False
    assert gate._freikommen_block == grund
    assert len(welt.output) > count and is_zero(welt.output[-1])
    assert gate._freikommen_spur.leer


def test_notaus_geloest_setzt_nichts_fort(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    welt.estop = True
    welt.takt(5)
    welt.estop = False
    welt.takt(int(2.0 / TAKT))       # derselbe Befehl liegt weiter an
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[-int(2.0 / TAKT):])
    assert gate._freikommen_spur.leer
    assert gate._freikommen_track_reason == 'rueckfahrt'


def test_missionsende_waehrend_der_rueckfahrt_null_und_zaehler_null(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    assert gate._freikommen_count == 1
    welt.status = FAILED
    welt.takt()
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'fahrt'
    assert gate._freikommen_count == 0
    welt.takt(int(2.0 / TAKT))
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[-int(2.0 / TAKT):])


# ---------------------------------------------------------------------------
# Verwerfgruende der Spur
# ---------------------------------------------------------------------------
def _verwerfen(name, gate, welt, uhr):
    if name == 'fahrt':
        welt.status = IDLE
        welt.takt()
        welt.status = ROOM
    elif name == 'status_alt':
        welt.status = None
        welt.takt(int(1.2 / TAKT))
        welt.status = ROOM
    elif name == 'not_aus':
        welt.estop = True
        welt.takt()
        welt.estop = False
    elif name == 'lage':
        welt.ready = False
        welt.takt()
        welt.ready = True
    elif name == 'stetigkeit':
        welt.epoch = EPOCHE_2
        welt.takt()
    elif name == 'stetigkeit_alt':
        # Waechter schweigt 1,5 s (laenger als FREIKOMMEN_STETIGKEIT_ALTER_S)
        # und kommt mit DERSELBEN Kennung zurueck: Die Spur bleibt trotzdem
        # leer (nur der Takt des Tors bemerkt das Alter).
        welt.epoch = None
        welt.takt(int(1.5 / TAKT))
        welt.epoch = EPOCHE
    elif name == 'kreisel':
        gate._hwt_resume_pending = True
        welt.takt()
        gate._hwt_resume_pending = False
    elif name == 'odom_luecke':
        welt.odom_aus = True
        welt.takt(8)
        welt.odom_aus = False
    elif name == 'odom_sprung':
        welt.x += 0.05
    elif name == 'rueckwaerts':
        uhr.now += TAKT
        gate._on_odom(odom(welt.x, welt.y, welt.yaw, -0.02, 0.0))
    else:
        raise KeyError(name)
    welt.takt(2)


VERWERFGRUENDE = ('fahrt', 'status_alt', 'not_aus', 'lage', 'stetigkeit',
                  'stetigkeit_alt', 'kreisel', 'odom_luecke', 'odom_sprung',
                  'rueckwaerts')
# Verwerfgrund im Test -> Grund der Spur (sonst derselbe Name)
SPURGRUND_ZU = {'odom_sprung': 'odom_luecke', 'stetigkeit_alt': 'stetigkeit'}


@pytest.mark.parametrize('name', VERWERFGRUENDE)
def test_jeder_verwerfgrund_leert_die_spur(uhr, name):
    gate, welt, _, _ = bereit(uhr)
    assert not gate._freikommen_spur.leer
    _verwerfen(name, gate, welt, uhr)
    assert gate._freikommen_spur.leer, name
    erwartet = SPURGRUND_ZU.get(name, name)
    assert gate._freikommen_track_reason == erwartet
    welt.zurueck(2.0)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block in (fs.GRUND_KEINE_SPUR, 'kein_stillstand')


def test_statusluecke_leert_die_spur_zaehler_bleibt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck()
    assert gate._freikommen_count == 1
    welt.vorwaerts(0.5)
    welt.status = None
    welt.takt(int(1.5 / TAKT))
    welt.status = ROOM
    assert gate._freikommen_spur.leer
    assert gate._freikommen_track_reason == 'status_alt'
    assert gate._freikommen_count == 1


# ---------------------------------------------------------------------------
# Zaehler: zwei je Stelle, vier je Fahrt, nur am empfangenen Fahrtende null
# ---------------------------------------------------------------------------
def test_dritte_rueckfahrt_an_derselben_stelle_gesperrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck()
    welt.vorwaerts(0.3).halt()
    welt.zurueck()
    assert gate._freikommen_count == FREIKOMMEN_MAX_JE_STELLE
    n = len(welt.rueckwaerts_gesendet)
    welt.vorwaerts(0.3).halt()
    welt.zurueck(2.0)
    assert len(welt.rueckwaerts_gesendet) == n
    assert gate._freikommen_block == 'versuche_stelle'


def test_vier_je_fahrt_fuenfte_gesperrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    for stelle in range(FREIKOMMEN_MAX_JE_FAHRT):
        welt.zurueck()
        assert gate._freikommen_count == stelle + 1
        # weiter zu einer neuen Stelle (mehr als eine Konturlaenge)
        welt.vorwaerts(FREIKOMMEN_STELLE_M + 0.5).halt()
    n = len(welt.rueckwaerts_gesendet)
    welt.zurueck(2.0)
    assert len(welt.rueckwaerts_gesendet) == n
    assert gate._freikommen_block == 'versuche_fahrt'


def test_fahrtende_setzt_zaehler_zurueck(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck()
    assert gate._freikommen_count == 1
    welt.status = FAILED
    welt.takt(3)
    assert gate._freikommen_count == 0 and gate._freikommen_starts == []
    welt.status = dict(ROOM, phase='nav2_ziel_senden')
    welt.takt(3)
    welt.status = ROOM
    welt.vorwaerts(1.0).halt()
    welt.zurueck()
    assert gate._freikommen_count == 1


def test_unlesbarer_status_setzt_zaehler_nicht_zurueck(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck()
    gate._on_status(String(data='kein json'))
    gate._on_status(String(data='[1, 2]'))
    assert gate._freikommen_count == 1


# ---------------------------------------------------------------------------
# Nav2-Eingang, Konflikt, Fremdsender
# ---------------------------------------------------------------------------
def test_nav2_rueckwaerts_mit_schalter_verworfen_null(uhr):
    gate, welt, log, _ = bereit(uhr)
    count = len(welt.output)
    gate._on_command(twist(-0.05, 0.0))
    assert len(welt.output) == count + 1 and is_zero(welt.output[-1])
    assert gate._command_time == 0.0
    gate._publish()
    assert welt.output[-1].linear.x >= 0.0
    assert any('rueckwaerts verworfen' in str(line) for line in log)


def test_nav2_rueckwaerts_ohne_schalter_wie_heute(uhr):
    """Haelt den Ist-Zustand fest: ohne Schalter prueft der Nav2-Eingang kein
    Vorzeichen (der Glaetter klemmt rueckwaerts ab, min_velocity 0)."""
    gate, output, _, _ = make_gate(uhr, freikommen=False)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    welt.nav = (-0.05, 0.0)
    welt.takt(2)
    assert welt.gesendet[-1].linear.x == -0.05 and gate._mode == 'mission'


def test_konflikt_beider_eingaenge_null(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    welt.nav = (0.1, 0.0)
    welt.takt(10)
    assert welt.gesendet[-1].linear.x == 0.1
    welt.fk = RUECK                      # Fremdsender waehrend der Fahrt
    welt.takt(10)
    assert all(is_zero(m) for m in welt.gesendet[-10:])
    assert gate._freikommen_active is False
    welt.fk = None
    welt.takt(10)
    assert welt.gesendet[-1].linear.x == 0.1


@pytest.mark.parametrize('falsch', [
    (0.01, 0.0), (-0.06, 0.0), (RUECK, 0.1), (math.nan, 0.0),
    (RUECK, 0.0, 0.01), (RUECK, 0.0, 0.0, 0.01)])
def test_werte_verworfen_sofort_null_aktivierung_endet(uhr, falsch):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    assert gate._freikommen_active
    count = len(welt.output)
    gate._on_freikommen_command(twist(*falsch))
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'befehl_ungueltig'
    assert gate._freikommen_command_time is None
    assert len(welt.output) > count
    assert all(is_zero(m) for m in welt.output[count:])
    gate._publish()
    assert welt.output[-1].linear.x >= 0.0


def test_fremdsender_im_stand_ohne_spur_keine_bewegung(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    welt.halt()
    welt.fk = RUECK
    welt.takt(int(3.0 / TAKT))
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == fs.GRUND_KEINE_SPUR


def test_fremdsender_nach_missionsende_nichts(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.status = FAILED
    welt.takt(3)
    welt.fk = RUECK
    welt.takt(int(3.0 / TAKT))
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block in ('fahrt', fs.GRUND_KEINE_SPUR)


def test_fremdsender_nach_einer_wende_keine_rueckfahrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.drehen(180).halt()
    welt.zurueck(2.0)
    assert welt.rueckwaerts_gesendet == []


def test_aktivierung_nur_einmal_je_anfrage(uhr, monkeypatch):
    gate, welt, _, _ = bereit(uhr)
    welt.drehen(10).halt()
    aufrufe = []
    original = gate._freikommen_spur.rueckweg_m

    def zaehlen(*args, **kwargs):
        aufrufe.append(args)
        return original(*args, **kwargs)

    gate._freikommen_spur.rueckweg_m = zaehlen
    welt.fk = RUECK
    welt.takt(40)
    assert len(aufrufe) == 1
    welt.fk = None
    welt.takt(10)
    welt.fk = RUECK
    welt.takt(10)
    assert len(aufrufe) == 2


def test_ausnahme_in_rueckweg_gefangen_spur_leer_normalfahrt_weiter(uhr):
    gate, welt, log, _ = bereit(uhr)

    def kaputt(*_args, **_kwargs):
        raise RuntimeError('eingespielt')

    gate._freikommen_spur.rueckweg_m = kaputt
    welt.fk = RUECK
    welt.takt(5)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_spur.leer
    assert gate._freikommen_track_reason == 'fehler'
    assert any('Fehler im Fahrtor' in str(line) for line in log)
    welt.fk = None
    welt.takt(10)
    welt.vorwaerts(0.3)
    assert welt.gesendet[-1].linear.x == 0.1 and gate._mode == 'mission'


# ---------------------------------------------------------------------------
# Kreiselwaechter (HWT): Muster test_hwt601_gate_integration.py
# ---------------------------------------------------------------------------
def _mit_hwt(gate, zustand):
    published = []
    gate._hwt_guard, gate._hwt_status_pub = R._hwt_attrappe(zustand, published)
    gate._hwt_status_worker = None
    return published


@pytest.mark.parametrize('ausfall', ['fehler', 'halt'])
def test_kreisel_faellt_aus_waehrend_der_rueckfahrt(uhr, ausfall):
    gate, output, _, _ = make_gate(uhr)
    _mit_hwt(gate, 'aus')
    welt = Welt(uhr, gate, output)
    welt.takt(4).vorwaerts(1.0).halt()
    welt.nav = None
    welt.fk = RUECK
    welt.bis_voll()
    assert gate._freikommen_active and welt.gesendet[-1].linear.x == RUECK
    _mit_hwt(gate, ausfall)
    welt.takt()
    # null im selben Takt
    assert welt.gesendet[-1].linear.x >= 0.0
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'kreisel'
    # Quelle zurueck: ohne neue Vorwaertsfahrt keine Rueckfahrt
    _mit_hwt(gate, 'aus')
    gate._hwt_resume_pending = False
    welt.fk = None
    welt.takt(10)
    welt.fk = RUECK
    welt.takt(int(2.0 / TAKT))
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[-int(2.0 / TAKT):])
    assert gate._freikommen_spur.leer


def test_kreisel_vor_der_rueckfahrt_leert_die_spur(uhr):
    gate, output, _, _ = make_gate(uhr)
    _mit_hwt(gate, 'aus')
    welt = Welt(uhr, gate, output)
    welt.takt(4).vorwaerts(1.0).halt()
    assert not gate._freikommen_spur.leer
    _mit_hwt(gate, 'fehler')
    welt.takt()
    assert gate._freikommen_spur.leer
    assert gate._freikommen_track_reason == 'kreisel'


# ---------------------------------------------------------------------------
# Nahbereich: mit VL53-Pflicht nur mit gesunden VL53
# ---------------------------------------------------------------------------
def test_mit_vl53_pflicht_ohne_gesunde_vl53_keine_rueckfahrt(uhr):
    gate, output, _, _ = make_gate(uhr, room_without_near_field=False)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    # Fahrt mit gesunden VL53 (Attrappe), dann fallen sie aus
    for _ in range(int(1.0 / 0.1 / TAKT)):
        R._nahbereich_gesund(gate, uhr.now)
        welt.nav = (0.1, 0.0)
        welt.takt()
    assert not gate._freikommen_spur.leer
    welt.nav = None
    for _ in range(12):
        R._nahbereich_gesund(gate, uhr.now)
        welt.takt()
    gate._near_statuses = {}
    welt.fk = RUECK
    welt.takt(int(1.0 / TAKT))
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == 'nahbereich'


def test_mit_vl53_pflicht_und_gesunden_vl53_rueckfahrt(uhr):
    gate, output, _, _ = make_gate(uhr, room_without_near_field=False)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    for _ in range(int(1.0 / 0.1 / TAKT)):
        R._nahbereich_gesund(gate, uhr.now)
        welt.nav = (0.1, 0.0)
        welt.takt()
    welt.nav = None
    for _ in range(12):
        R._nahbereich_gesund(gate, uhr.now)
        welt.takt()
    welt.fk = RUECK
    for _ in range(20):
        R._nahbereich_gesund(gate, uhr.now)
        welt.takt()
    assert welt.rueckwaerts_gesendet


# ---------------------------------------------------------------------------
# Umsehen und Freikommen schliessen sich aus
# ---------------------------------------------------------------------------
def test_umsehen_offen_freikommen_zu(uhr):
    gate, output, _, _ = make_gate(uhr, look_around=True)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    welt.vorwaerts(1.0).halt(1.5)
    assert not gate._freikommen_spur.leer
    # Lage verloren, Mission beendet, Waechter bietet ein Fenster an
    welt.status = IDLE
    welt.ready = False
    welt.window = 1
    welt.look = 0.15
    welt.fk = RUECK
    welt.takt(20)
    assert LOOK_AROUND_MODE in welt.modi[-20:]
    assert FREIKOMMEN_MODE not in welt.modi
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_spur.leer


def test_freikommen_aktiv_umsehen_zu(uhr):
    gate, output, _, _ = make_gate(uhr, look_around=True)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    welt.vorwaerts(1.0).halt()
    welt.window = 1
    welt.look = 0.15                 # Fremdsender auf dem Sucheingang
    welt.nav = None
    welt.fk = RUECK
    welt.takt(10)
    assert gate._freikommen_active
    assert LOOK_AROUND_MODE not in welt.modi
    assert all(m.angular.z == 0.0 for m in welt.gesendet)
    # Lage weg: Rueckfahrt sofort null, Umsehen erst ohne Fahrt
    welt.ready = False
    welt.takt()
    assert gate._freikommen_active is False
    assert all(m.linear.x >= 0.0 for m in welt.gesendet[-1:])


# ---------------------------------------------------------------------------
# Ausgang ist immer einer der Eingaenge oder null
# ---------------------------------------------------------------------------
def test_eigenschaft_ausgang_eingang_oder_null(uhr):
    rng = random.Random(5)
    for durchlauf in range(6):
        gate, output, _, _ = make_gate(uhr, look_around=durchlauf % 2 == 1)
        welt = Welt(uhr, gate, output)
        welt.takt(4)
        eingaenge = set()
        for _ in range(400):
            welt.nav = rng.choice((None, (0.1, 0.0), (0.0, 0.2), (0.05, -0.1),
                                   (0.0, 0.0)))
            welt.fk = rng.choice((None, None, RUECK, -0.02, 0.0, 0.03))
            welt.status = rng.choice((ROOM, ROOM, ROOM, IDLE, FAILED, None))
            welt.ready = rng.choice((True, True, True, False, None))
            welt.estop = rng.choice((False, False, False, True, None))
            welt.epoch = rng.choice((EPOCHE, EPOCHE, EPOCHE, EPOCHE_2, '', None))
            welt.scan = rng.choice((laser_scan(), laser_scan(),
                                    scan_mit_haltepunkten(4), None))
            if welt.look is None and durchlauf % 2:
                welt.window = rng.choice((None, 1, 2))
                welt.look = rng.choice((None, 0.15))
            start = len(output)
            if welt.nav is not None:
                eingaenge.add((welt.nav[0], 0.0, 0.0, 0.0, 0.0, welt.nav[1]))
            if welt.fk is not None:
                eingaenge.add((welt.fk, 0.0, 0.0, 0.0, 0.0, 0.0))
            if welt.look is not None:
                eingaenge.add((0.0, 0.0, 0.0, 0.0, 0.0, welt.look))
            welt.takt()
            for message in output[start:]:
                assert is_zero(message) or werte(message) in eingaenge
            # rueckwaerts nur im Modus freikommen und nie schneller
            if welt.gesendet[-1].linear.x < 0.0:
                assert gate._mode == FREIKOMMEN_MODE
                assert welt.gesendet[-1].linear.x >= -FREIKOMMEN_MAX_RUECK_MPS


# ---------------------------------------------------------------------------
# Schalter aus: wie heute
# ---------------------------------------------------------------------------
def test_tor_ohne_attribute_des_freikommens(uhr):
    """Bestehende Tests bauen das Tor ohne __init__; die geteilten Rueckrufe
    laufen ohne die neuen Attribute, die neuen Rueckrufe tun nichts."""
    gate, output, _, _ = make_gate(uhr, freikommen=False)
    assert not hasattr(gate, '_allow_freikommen')
    welt = Welt(uhr, gate, output)
    welt.takt(4).vorwaerts(0.5).halt()
    welt.fk = RUECK
    welt.takt(10)
    assert welt.rueckwaerts_gesendet == []
    assert not hasattr(gate, '_freikommen_spur')
    gate._on_freikommen_command(twist(0.5))      # ungueltig: aber Schalter aus
    gate._on_continuity(String(data=EPOCHE))
    assert not hasattr(gate, '_freikommen_epoch_data')
    assert FREIKOMMEN_MODE not in welt.modi


def _zufallsfolge(rng, n=300):
    folge = []
    for _ in range(n):
        folge.append(dict(
            dt=rng.choice((0.01, 0.05, 0.05, 0.1, 0.3)),
            status=rng.choice((ROOM, ROOM, ROOM, IDLE, dict(ROOM, phase='nav2_ziel_senden'),
                               {'state': 'running', 'phase': 'Explore',
                                'active_command': {'type': 'explore'}}, 'kaputt', None)),
            ready=rng.choice((True, True, True, False, None)),
            estop=rng.choice((False, False, False, True, None)),
            epoch=rng.choice((EPOCHE, EPOCHE, EPOCHE_2, '', None)),
            scan=rng.choice(('gut', 'gut', 'halt', 'leer', None)),
            odom=rng.choice(('folgen', 'folgen', 'folgen', 'nan', None)),
            nav=rng.choice((None, (0.1, 0.0), (0.05, 0.2), (0.0, 0.0), (0.12, -0.1),
                            (math.nan, 0.0))),
            search=rng.choice((None, None, (0.0, 0.1))),
        ))
    return folge


def _abspielen(uhr, gate, output, folge):
    welt = Welt(uhr, gate, output)
    welt.scan = None
    welt.epoch = None
    welt.status = None
    welt.ready = None
    welt.estop = None
    welt.odom_aus = True
    for schritt in folge:
        uhr.now += schritt['dt']
        last = output[-1] if output else Twist()
        welt.v, welt.w = last.linear.x, last.angular.z
        welt.yaw += welt.w * schritt['dt']
        welt.x += welt.v * schritt['dt'] * math.cos(welt.yaw)
        status = schritt['status']
        if status == 'kaputt':
            gate._on_status(String(data='{kaputt'))
        elif status is not None:
            gate._on_status(String(data=json.dumps(status)))
        if schritt['ready'] is not None:
            gate._on_localization(Bool(data=schritt['ready']))
        if schritt['estop'] is not None:
            gate._on_estop(Bool(data=schritt['estop']))
        if schritt['epoch'] is not None:
            gate._on_continuity(String(data=schritt['epoch']))
        scan = schritt['scan']
        if scan == 'gut':
            gate._on_explore_scan(laser_scan())
        elif scan == 'halt':
            gate._on_explore_scan(scan_mit_haltepunkten(5))
        elif scan == 'leer':
            gate._on_explore_scan(laser_scan([math.nan] * STRAHLEN))
        if schritt['odom'] == 'folgen':
            gate._on_odom(odom(welt.x, welt.y, welt.yaw, welt.v, welt.w))
        elif schritt['odom'] == 'nan':
            gate._on_odom(odom(math.nan, 0.0))
        if schritt['nav'] is not None:
            gate._on_command(twist(*schritt['nav']))
        if schritt['search'] is not None:
            gate._on_search_command(twist(*schritt['search']))
        gate._publish()
    return [werte(message) for message in output]


def test_differenztest_schalter_aus_gleich_schalter_an_ohne_eingang(uhr):
    """Dieselben Zufallsfolgen aller heutigen Eingaenge (Nav2 nur v >= 0, dazu
    die Kennung der Stetigkeit): Ausgang Nachricht fuer Nachricht gleich."""
    rng = random.Random(17)
    aufgenommen = 0
    for _ in range(8):
        folge = _zufallsfolge(rng)
        start = uhr.now
        aus, out_aus, _, _ = make_gate(uhr, freikommen=False)
        ergebnis_aus = _abspielen(uhr, aus, out_aus, folge)
        uhr.now = start
        an, out_an, _, _ = make_gate(uhr, freikommen=True)
        ergebnis_an = _abspielen(uhr, an, out_an, folge)
        assert ergebnis_aus == ergebnis_an
        aufgenommen += len(an._freikommen_spur.punkte) > 0 or \
            an._freikommen_track_reason != fs.GRUND_KEINE_SPUR
    # die Folgen haben die Spur wirklich beruehrt
    assert aufgenommen >= 1


def test_differenztest_mit_kreisel(uhr):
    rng = random.Random(23)
    for zustand in ('aus', 'bereit', 'fehler', 'halt'):
        folge = _zufallsfolge(rng, 150)
        start = uhr.now
        aus, out_aus, _, _ = make_gate(uhr, freikommen=False)
        _mit_hwt(aus, zustand)
        ergebnis_aus = _abspielen(uhr, aus, out_aus, folge)
        uhr.now = start
        an, out_an, _, _ = make_gate(uhr, freikommen=True)
        _mit_hwt(an, zustand)
        ergebnis_an = _abspielen(uhr, an, out_an, folge)
        assert ergebnis_aus == ergebnis_an, zustand


def test_einziger_unterschied_nav2_rueckwaerts(uhr):
    folge = [dict(dt=0.05, status=ROOM, ready=True, estop=False, epoch=EPOCHE,
                  scan='gut', odom='folgen', nav=(-0.05, 0.0), search=None)] * 6
    start = uhr.now
    aus, out_aus, _, _ = make_gate(uhr, freikommen=False)
    ergebnis_aus = _abspielen(uhr, aus, out_aus, folge)
    uhr.now = start
    an, out_an, _, _ = make_gate(uhr, freikommen=True)
    ergebnis_an = _abspielen(uhr, an, out_an, folge)
    assert any(v[0] == -0.05 for v in ergebnis_aus)
    assert all(v[0] >= 0.0 for v in ergebnis_an)


# ---------------------------------------------------------------------------
# Echte Knoten
# ---------------------------------------------------------------------------
class _LogRecorder:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append(
            (level, str(message)))


def _echtes_tor(monkeypatch, parameters):
    import rclpy
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1'
    assert os.environ.get('ROS_DOMAIN_ID', '0') not in ('', '0')
    recorder = _LogRecorder()
    monkeypatch.setattr(CmdVelMissionGate, 'get_logger', lambda self: recorder)
    args = ['--ros-args', '-r', '__node:=freikommen_tor_test',
            '-p', 'output_topic:=/freikommen_tor_test/cmd_vel_nav']
    for parameter in parameters:
        args += ['-p', parameter]
    rclpy.init(args=args)
    return rclpy, recorder


@pytest.mark.parametrize('parameters', [
    RAUMFAHRT + ('allow_freikommen:=true',),
    ('allow_freikommen:=true',),                         # mit VL53-Pflicht
    RAUMFAHRT + ('allow_freikommen:=true', 'allow_look_around_unseen_rear:=true'),
])
def test_echtes_tor_mit_schalter(monkeypatch, parameters):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._allow_freikommen is True
        for name in ('allow_freikommen',) + NEUE_PARAMETER:
            assert gate.describe_parameter(name).read_only is True, name
        assert gate.get_parameter('freikommen_command_topic').value == \
            '/cmd_vel_freikommen_raw'
        assert gate.get_parameter('freikommen_status_topic').value == \
            '/fahrtor/freikommen_json'
        assert gate.get_parameter('continuity_topic').value == \
            '/localization/continuity_epoch'
        befehl = [s for s in gate.subscriptions
                  if s.topic_name == '/cmd_vel_freikommen_raw']
        assert len(befehl) == 1 and befehl[0].msg_type is Twist
        assert befehl[0].callback == gate._on_freikommen_command
        kennung = [s for s in gate.subscriptions
                   if s.topic_name == '/localization/continuity_epoch']
        assert len(kennung) == 1 and kennung[0].msg_type is String
        assert kennung[0].callback == gate._on_continuity
        sender = sorted(p.topic_name for p in gate.publishers
                        if p.topic_name not in ('/rosout', '/parameter_events'))
        assert sender == ['/fahrtor/freikommen_json',
                          '/freikommen_tor_test/cmd_vel_nav']
        assert any('FREIKOMMEN freigegeben' in line for _, line in recorder.lines)
        # Startzustand wie im Testtor
        assert gate._freikommen_spur.leer and gate._freikommen_count == 0
        assert gate._freikommen_active is False
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,error', [
    (('allow_freikommen:=true', 'require_localization:=false'),
     'require_localization'),
    (('allow_freikommen:=true', 'allow_localization_search:=true'),
     'allow_localization_search'),
    (('allow_freikommen:=true', 'allow_explore_mission:=true'),
     'allow_explore_mission'),
    (('allow_freikommen:=true', 'allow_stage3_motion_diagnostic:=true'),
     'allow_stage3_motion_diagnostic'),
    (('allow_freikommen:=true', 'require_near_field:=false'),
     'room_motion_without_near_field'),
    (RAUMFAHRT + ('allow_freikommen:=true', "freikommen_command_topic:=' '"),
     'freikommen_command_topic'),
    (('allow_freikommen:=ja',), None),
    (('allow_freikommen:=1',), None),
])
def test_echtes_tor_startet_nicht(monkeypatch, parameters, error):
    from rclpy.exceptions import InvalidParameterTypeException
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    try:
        if error is None:
            with pytest.raises(InvalidParameterTypeException):
                CmdVelMissionGate()
        else:
            with pytest.raises(ValueError, match=error):
                CmdVelMissionGate()
        assert not any('FREIKOMMEN' in line for _, line in recorder.lines)
    finally:
        if rclpy.ok():
            rclpy.shutdown()


def test_echtes_tor_lehnt_aenderung_zur_laufzeit_ab(monkeypatch):
    from rclpy.parameter import Parameter
    rclpy, _ = _echtes_tor(monkeypatch, RAUMFAHRT + ('allow_freikommen:=true',))
    gate = None
    try:
        gate = CmdVelMissionGate()
        for name, value in (('allow_freikommen', False),
                            ('freikommen_command_topic', '/anders'),
                            ('continuity_topic', '/anders')):
            result, = gate.set_parameters([Parameter(name, value=value)])
            assert result.successful is False, name
            assert 'read-only' in result.reason
        assert gate._allow_freikommen is True
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters', [(), RAUMFAHRT])
def test_schalter_aus_genau_ein_neuer_parameter_keine_themen(monkeypatch, parameters):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._allow_freikommen is False
        assert gate.get_parameter('allow_freikommen').value is False
        assert gate.describe_parameter('allow_freikommen').read_only is True
        assert not [name for name in NEUE_PARAMETER if name in gate._parameters]
        themen = {s.topic_name for s in gate.subscriptions} | {
            p.topic_name for p in gate.publishers}
        assert not set(NEUE_THEMEN) & themen
        assert not hasattr(gate, '_freikommen_spur')
        assert not any('FREIKOMMEN' in line for _, line in recorder.lines)
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def test_schalter_aus_ausgang_wie_referenz_auch_mit_neuen_eingaengen(monkeypatch):
    """Eingefrorenes Eingangsprodukt (Commit 1) mit Kennung und Befehlen auf
    dem Eingang Freikommen: Ausgang ohne Schalter wie heute."""
    soll = R.tor_ausgang_dekodiert(R.referenz_lesen('tor_ausgang.json'))
    alt = R._ereignisse

    def mit_neuem(werte_):
        events = list(alt(werte_))
        events.append((-0.12, '_on_continuity', String(data=EPOCHE)))
        events.append((-0.03, '_on_freikommen_command', twist(RUECK)))
        return sorted(events, key=lambda event: event[0])

    monkeypatch.setattr(R, '_ereignisse', mit_neuem)
    ist = R.tor_ausgang(R.tor_vorlagen())
    assert set(ist) == set(soll)
    abweichungen = [
        (key, index) for key in soll
        for index, (heute, jetzt) in enumerate(zip(soll[key], ist[key]))
        if heute != jetzt]
    assert not abweichungen, abweichungen[:5]


def test_schalter_an_ohne_neue_eingaenge_ausgang_wie_referenz(monkeypatch):
    """Dasselbe Eingangsprodukt durch ein Tor mit Schalter (Vorgabe und
    Raumfahrt): ohne Befehl auf dem neuen Eingang Ausgang wie heute."""
    soll = R.tor_ausgang_dekodiert(R.referenz_lesen('tor_ausgang.json'))
    konfigurationen = {
        'vorgabe': R.TOR_KONFIGURATIONEN['vorgabe'] + ('allow_freikommen:=true',),
        'raumfahrt': R.TOR_KONFIGURATIONEN['raumfahrt'] + ('allow_freikommen:=true',),
    }
    monkeypatch.setattr(R, 'TOR_KONFIGURATIONEN', konfigurationen)
    monkeypatch.setattr(R, 'TOR_HWT', {k: R.TOR_HWT[k] for k in konfigurationen})
    vorlagen = R.tor_vorlagen()
    for vorlage in vorlagen.values():
        assert vorlage.own['_allow_freikommen'] is True
        # Spur und Stand jedes Falls frisch (Vorlage teilt sonst Objekte)
        vorlage.own.pop('_freikommen_stand_pub', None)
    original = R.tor_fall

    def fall(vorlage, hwt, werte_, zeit):
        gate_attrs = vorlage.own
        gate_attrs['_freikommen_spur'] = fs.Spur()
        gate_attrs['_freikommen_starts'] = []
        gate_attrs['_freikommen_stand_pub'] = SimpleNamespace(publish=lambda _m: None)
        return original(vorlage, hwt, werte_, zeit)

    monkeypatch.setattr(R, 'tor_fall', fall)
    ist = R.tor_ausgang(vorlagen)
    abweichungen = [
        (key, index) for key in ist
        for index, (heute, jetzt) in enumerate(zip(soll[key], ist[key]))
        if heute != jetzt]
    schluessel = {f'{k}/{h}' for k in konfigurationen for h in R.TOR_HWT[k]}
    assert set(ist) == schluessel and schluessel <= set(soll)
    assert not abweichungen, abweichungen[:5]


def test_threading_unberuehrt():
    """Keine neue Rueckrufgruppe: neue Rueckrufe laufen in der Vorgabegruppe
    mit Befehlen, NOT-AUS, Odometrie und Takt (nacheinander)."""
    import inspect
    quelle = inspect.getsource(CmdVelMissionGate._setup_freikommen)
    assert 'callback_group' not in quelle
    assert threading is not None


# ---------------------------------------------------------------------------
# Anlauf-Sicherung (KONZEPT 10.19 Befund, 10.20 b; freikommen_gleichlauf):
# Anlauf hoechstens 0,010 m/s, bis beide Raeder folgen; Gleichlauf, Tempo
# und Eckenabstand waehrend der Rueckfahrt; ohne frische Raddrehung keine.
# ---------------------------------------------------------------------------
# Encoder: eine Stufe je 50 ms (39,2 um bei 10 000 Zaehlwerten je Radumdrehung)
ENCODER_STUFE_MPS = 2 * math.pi * 0.0624 / (1000 * 10) / 0.05
# Antrieb rundet auf ganze Motor-U/min (base_hardware_params.yaml)
MOTOR_STUFE_MPS = 2 * math.pi * 0.0624 / 10 / 60


class Fahrwerk:
    """Eigene kinematische Nachstellung des Differentialantriebs.

    Spurweite 0,3845 m, Kontur des footprint (nav2_params_real.yaml). Jedes
    Rad folgt seinem Sollwert (Ausgang des Tors, auf ganze Motor-U/min
    gerundet) mit ``verzug_s`` (Kette bis zum Rad, K-6j 0,15 s) und
    hoechstens ``rampe_mps2`` (Anfahren und Bremsen 100 ms bei 0,049 m/s).
    Ein Rad mit ``anlauf_verzug_s`` bleibt nach dem ersten Sollwert ungleich
    null so lange stehen (laeuft verzoegert an); ``haengt_ab_s`` (Zeit nach
    dem ersten Sollwert): ab dann steht das Rad (Rad haengt mitten in der
    Fahrt). Gemessen werden die Radtempi in Encoderstufen.

    Bremskette (Gegenpruefung F0, Befund 1): Mit ``glaetter`` = (accel,
    decel) laeuft der Ausgang des Tors vorher durch einen Glaetter wie der
    velocity_smoother (OPEN_LOOP, ein Schritt je Takt, 20 Hz; Bremsen, wenn
    der Betrag faellt). ``rutscht``: ein Rad rutscht durch; die Radsensoren
    melden fuer beide Raeder das laufende (Gleichlauf), nur die Ecke zeigt es.
    """

    def __init__(self, welt, *, anlauf_verzug_s=(0.0, 0.0), verzug_s=0.15,
                 rampe_mps2=0.5, haengt_ab_s=(None, None), schritt_s=0.005,
                 glaetter=None, rutscht=False):
        self.welt = welt
        self.glaetter = glaetter
        self.geglaettet = 0.0
        self.rutscht = rutscht
        self.anlauf_verzug = anlauf_verzug_s
        self.verzug = verzug_s
        self.rampe = rampe_mps2
        self.haengt_ab = haengt_ab_s
        self.teilschritt = schritt_s
        self.rad = [0.0, 0.0]
        self.soll_verlauf = []          # (Zeit, links, rechts)
        self.erster_soll = None
        self.t = welt.uhr.now
        self.eckentempo_max = 0.0
        self.lagen = []                 # wahre Lagen je Teilschritt

    def _soll(self, t):
        alt = [e for e in self.soll_verlauf if e[0] <= t - self.verzug + 1e-12]
        return (alt[-1][1], alt[-1][2]) if alt else (0.0, 0.0)

    def schritt(self, welt, ausgang, dt):
        v, w = ausgang.linear.x, ausgang.angular.z
        if self.glaetter is not None:
            accel, decel = self.glaetter
            alt = self.geglaettet
            grenze = (accel if abs(v) >= abs(alt) and alt * v >= 0.0 else decel) * dt
            self.geglaettet = alt + max(-grenze, min(grenze, v - alt))
            v = self.geglaettet
        halb = gl.SPURWEITE_M / 2
        soll = [round(wert / MOTOR_STUFE_MPS) * MOTOR_STUFE_MPS
                for wert in (v - w * halb, v + w * halb)]
        self.soll_verlauf.append((self.t, soll[0], soll[1]))
        if self.erster_soll is None and any(abs(x) > 0 for x in soll):
            self.erster_soll = self.t
        n = max(1, int(round(dt / self.teilschritt)))
        h = dt / n
        for _ in range(n):
            self.t += h
            ziel = list(self._soll(self.t))
            for i in (0, 1):
                if self.erster_soll is not None:
                    seit = self.t - self.erster_soll
                    if seit < self.anlauf_verzug[i]:
                        ziel[i] = 0.0
                    if self.haengt_ab[i] is not None and seit >= self.haengt_ab[i]:
                        self.rad[i] = ziel[i] = 0.0
                d = ziel[i] - self.rad[i]
                self.rad[i] += max(-self.rampe * h, min(self.rampe * h, d))
            links, rechts = self.rad
            self.eckentempo_max = max(self.eckentempo_max, gl.eckentempo(links, rechts))
            vv, ww = (links + rechts) / 2, (rechts - links) / gl.SPURWEITE_M
            welt.x += vv * h * math.cos(welt.yaw + ww * h / 2)
            welt.y += vv * h * math.sin(welt.yaw + ww * h / 2)
            welt.yaw += ww * h
            welt.v, welt.w = vv, ww
            self.lagen.append((welt.x, welt.y, welt.yaw))

    def gemessen(self):
        links, rechts = (round(x / ENCODER_STUFE_MPS) * ENCODER_STUFE_MPS for x in self.rad)
        if self.rutscht:
            links = rechts = max((links, rechts), key=abs)
        return links, rechts


def _abstand_rechteck(px, py, lage):
    x, y, gier = lage
    c, s = math.cos(gier), math.sin(gier)
    laengs = c * (px - x) + s * (py - y)
    quer = -s * (px - x) + c * (py - y)
    dx = max(-fs.HECK_M - laengs, 0.0, laengs - fs.BUG_M)
    dy = max(abs(quer) - fs.HALBE_BREITE_M, 0.0)
    return math.hypot(dx, dy)


def _umriss(lage):
    """Ecken und Kantenmitten des Gehaeuses (ohne Polster)."""
    x, y, gier = lage
    c, s = math.cos(gier), math.sin(gier)
    h, b, q = fs.HECK_M, fs.BUG_M, fs.HALBE_BREITE_M
    punkte = ((-h, q), (-h, -q), (b, q), (b, -q), (-h, 0.0), (b, 0.0),
              ((b - h) / 2, q), ((b - h) / 2, -q))
    return [(x + c * l - s * u, y + s * l + c * u) for l, u in punkte]


def ausschwenken_m(vorwaerts, rueckwaerts):
    """Groesster Abstand eines Umrisspunkts (Rueckfahrt) von der Flaeche, die
    das Gehaeuse in den Lagen ``vorwaerts`` ueberstrichen hat (Vereinigung der
    Rechtecke; bei 5 mm Lagenabstand eher zu klein, also streng)."""
    groesster = 0.0
    for lage in rueckwaerts:
        for px, py in _umriss(lage):
            groesster = max(groesster, min(_abstand_rechteck(px, py, v) for v in vorwaerts))
    return groesster


# Glaetter der Raumfahrt (nav2_params_real.yaml: max_accel 0,12, max_decel
# 0,30) und unguenstig mit 0,12 auch beim Bremsen (Anhaltemodell)
GLAETTER = (0.12, 0.30)
GLAETTER_UNGUENSTIG = (0.12, 0.12)


def kinematik(uhr, *, links=0.0, rechts=0.0, haengt_ab=(None, None), roh=None,
              strecke=1.0, sekunden=15.0, glaetter=None, rutscht=False):
    """Gerade 1 m vorwaerts (ideal), Halt, dann Rueckfahrt mit dem Fahrwerk."""
    gate, welt, log, stand = bereit(uhr, strecke=strecke)
    vorwaerts = list(welt.lagen)
    welt.fahrwerk = Fahrwerk(welt, anlauf_verzug_s=(links, rechts), haengt_ab_s=haengt_ab,
                             glaetter=glaetter, rutscht=rutscht)
    x0 = welt.x
    if roh is not None:
        welt.fk_roh = True
        welt.zurueck(sekunden, tempo=roh)
    else:
        welt.zurueck(sekunden)
    lagen = welt.fahrwerk.lagen[::5]
    return SimpleNamespace(
        gate=gate, welt=welt, log=log, stand=stand, x0=x0,
        weg=x0 - welt.x, ausschwenken=ausschwenken_m(vorwaerts, lagen),
        eckentempo=welt.fahrwerk.eckentempo_max, grund=gate._freikommen_block)


def test_fahrwerk_der_nachstellung_wie_amadeus():
    basis = yaml.safe_load(
        (REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
        .read_text(encoding='utf-8'))
    p = next(iter(basis.values()))['ros__parameters']
    assert p['wheel_separation_m'] == gl.SPURWEITE_M == 0.3845
    assert MOTOR_STUFE_MPS == pytest.approx(
        2 * math.pi * p['wheel_radius_m'] / p['gear_ratio'] / 60)
    assert ENCODER_STUFE_MPS == pytest.approx(
        2 * math.pi * p['wheel_radius_m']
        / (p['encoder_counts_per_motor_revolution'] * p['gear_ratio'])
        / p['encoder_feedback_period_s'])


def test_eckenabstand_rein():
    start = (1.0, 0.0, 0.0)
    kette = tuple((1.0 - 0.02 * k, 0.0, 0.0) for k in range(1, 30))
    assert fs.eckenabstand_m(kette, start, 1.0, 0.0, 0.0) == pytest.approx(0.0)
    assert fs.eckenabstand_m(kette, start, 0.7, 0.0, 0.0) == pytest.approx(0.0)
    # seitlich versetzt: jede Ecke um den Versatz
    assert fs.eckenabstand_m(kette, start, 0.8, 0.012, 0.0) == pytest.approx(0.012)
    # gedreht um die Achse: die Bugecken am weitesten (Hebel 0,31 m), auch
    # die nach innen schwenkende zaehlt (Abstand zur eigenen Spur)
    theta = 0.03
    abstand = fs.eckenabstand_m(kette, start, 0.8, 0.0, theta)
    assert abstand == pytest.approx(
        fs.BUG_M * math.sin(theta) + fs.HALBE_BREITE_M * (1 - math.cos(theta)), abs=1e-6)
    assert abstand > gl.ECKE_MAX_M
    # hinter der Kette waechst der Abstand
    assert fs.eckenabstand_m(kette, start, 1.0 - 0.02 * 29 - 0.02, 0.0, 0.0) \
        == pytest.approx(0.02)
    for falsch in ((), None):
        assert fs.eckenabstand_m(falsch, start, 1.0, 0.0, 0.0) == math.inf
    assert fs.eckenabstand_m(kette, start, math.nan, 0.0, 0.0) == math.inf
    assert fs.eckenabstand_m(((0.9, 0.0),), start, 1.0, 0.0, 0.0) == math.inf
    assert gl.ECKE_MAX_M == pytest.approx(0.008, abs=2e-4) and fs.GRUND_ECKE == 'ecke'
    assert not hasattr(fs, 'ECKE_MAX_M')   # eine Quelle: freikommen_gleichlauf


def test_neue_gruende_im_stand_des_tors():
    for grund in ('raeder_alt', 'anlauf', 'gleichlauf', 'tempo', 'ecke'):
        assert grund in FREIKOMMEN_SPERRGRUENDE
    assert tor_modul.FREIKOMMEN_RAD_THEMA == '/fusion/hwt601/wheel_odom_raw'
    assert tor_modul.FREIKOMMEN_RAD_ALTER_S == 0.25


def test_raddrehung_aus_dem_encoderleser_und_der_basis():
    """Ohne Antrieb liest der Encoderleser die Radsensoren und veroeffentlicht
    auf demselben Thema wie mit Antrieb base_hardware (raumfahrt_basis);
    beide rechnen v = (l + r) / 2, w = (r - l) / Spurweite."""
    basis = (REPO / 'src' / 'robot_bringup' / 'launch'
             / 'raumfahrt_basis.launch.py').read_text(encoding='utf-8')
    assert "'odom_topic': '/fusion/hwt601/wheel_odom_raw'" in basis
    assert ("remappings=[('/shadow/hwt601/wheel_odom_raw',\n"
            "                         '/fusion/hwt601/wheel_odom_raw')]") in basis
    assert "executable='encoder_shadow_reader'" in basis
    odometrie = (REPO / 'src' / 'base_hardware' / 'base_hardware'
                 / 'encoder_odometry.py').read_text(encoding='utf-8')
    assert 'distance = (left_distance + right_distance) / 2.0' in odometrie
    assert 'heading = (right_distance - left_distance) / self.wheel_separation_m' \
        in odometrie
    assert 'linear_velocity_mps=distance / dt' in odometrie
    assert 'angular_velocity_radps=heading / dt' in odometrie
    for datei in ('encoder_shadow_node.py', 'base_hardware_node.py'):
        quelle = (REPO / 'src' / 'base_hardware' / 'base_hardware' / datei).read_text(
            encoding='utf-8')
        assert 'msg.twist.twist.linear.x' in quelle and 'msg.twist.twist.angular.z' in quelle


def test_ohne_raddrehung_keine_rueckfahrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.rad_aus = True
    welt.takt(int(0.3 / TAKT))
    welt.zurueck(3.0)
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == 'raeder_alt'


def test_unlesbare_raddrehung_beendet_sofort(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.bis_voll()
    gate._on_freikommen_rad(odom(v=math.nan))
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'raeder_alt'
    assert is_zero(welt.output[-1])


def test_gleichlauf_im_stand_erst_nach_0_2_s_beider_raeder(uhr):
    gate, welt, _, stand = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    aktiv_ab = gleich_ab = None
    for _ in range(40):
        welt.takt()
        eintrag = gate._freikommen_stand()
        if eintrag['aktiv'] and aktiv_ab is None:
            aktiv_ab = uhr.now
        if eintrag['gleichlauf'] and gleich_ab is None:
            gleich_ab = uhr.now
        if aktiv_ab is not None and gleich_ab is None:
            # vor dem Gleichlauf nie schneller als der Anlauf
            assert abs(welt.gesendet[-1].linear.x) <= gl.ANLAUF_MAX_MPS
    assert aktiv_ab is not None and gleich_ab is not None
    assert gleich_ab - aktiv_ab >= gl.BESTAETIGUNG_S - 1e-9
    assert any(json.loads(m.data)['gleichlauf'] for m in stand)


def test_alter_knoten_mit_0_049_aus_dem_stand_faehrt_nicht(uhr):
    """Ein Sender, der sofort das volle Tempo befiehlt (alter Knoten, fremder Sender):
    das Tor gibt nicht frei, die Anfrage ist verbraucht."""
    gate, welt, log, _ = bereit(uhr)
    welt.nav = None
    welt.fk_roh = True
    welt.fk = RUECK
    welt.takt(int(3.0 / TAKT))
    assert welt.rueckwaerts_gesendet == []
    assert gate._freikommen_block == 'anlauf'
    assert gate._freikommen_count == 0
    assert any('anlauf' in line for line in log)


def test_zu_frueh_schneller_im_anlauf_endet(uhr):
    """Der Sender beschleunigt vor dem Gleichlauf: Ende anlauf, Ausgang null."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk_roh = True
    welt.fk = -0.008
    welt.takt(3)
    for _ in range(10):
        welt.takt()
        if gate._freikommen_active:
            break
    assert gate._freikommen_active and not gate._freikommen_stand()['gleichlauf']
    welt.fk = -0.02
    welt.takt()
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'anlauf'
    assert is_zero(welt.gesendet[-1])


def test_raeder_zu_schnell_tempo(uhr):
    """Beide Raeder folgen (Band bis 0,057), drehen aber 0,0522 m/s: tempo."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.bis_voll()
    welt.rad_folgt = 1.45
    assert abs(RUECK) * 1.45 < gl.FOLGT_OBEN * abs(RUECK) + gl.FOLGT_ZUSCHLAG_MPS
    ende = None
    for k in range(10):
        welt.takt()
        if not gate._freikommen_active:
            ende = k
            break
    assert gate._freikommen_block == 'tempo'
    # mehr als 0,1 s ueber der Grenze: dritte Messung danach
    assert ende is not None and ende >= 2


def test_ein_rad_nur_teilweise_gleichlauf(uhr):
    """Ein Rad faellt auf 0,3x des Sollwerts (Tempo unter der Grenze): gleichlauf."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = -0.03
    welt.bis_voll()
    gate_rad = gate._on_freikommen_rad
    gruende = []

    def rad(message):
        message.twist.twist.angular.z = (-0.03 * 0.3 - (-0.03)) / gl.SPURWEITE_M
        message.twist.twist.linear.x = (-0.03 + -0.03 * 0.3) / 2
        gate_rad(message)
    gate._on_freikommen_rad = rad
    for _ in range(6):
        welt.takt()
        gruende.append(gate._freikommen_block)
        if not gate._freikommen_active:
            break
    assert gate._freikommen_block == 'gleichlauf'
    assert len(gruende) >= 3


def test_drehen_ohne_raddifferenz_ecke(uhr):
    """Amadeus dreht sich (Kreisel, Schlupf auf der Schwelle), die Raeder
    laufen gleich: die Bugecke schwenkt aus, Ende ecke (auf_kette erst bei 15
    Grad)."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.bis_voll()
    gier0 = welt.yaw
    for _ in range(30):
        welt.yaw += 0.004
        welt.takt()
        if not gate._freikommen_active:
            break
    assert gate._freikommen_block == fs.GRUND_ECKE
    assert welt.yaw - gier0 < math.radians(4.0)
    assert is_zero(welt.gesendet[-1])


@pytest.mark.parametrize('glaetter', [None, GLAETTER_UNGUENSTIG])
@pytest.mark.parametrize('seite', ['links', 'rechts'])
@pytest.mark.parametrize('verzug', [0.0, 0.5, 0.8, 1.0, 1.25, 1.6, 2.4])
def test_kinematik_verzoegertes_rad(uhr, seite, verzug, glaetter):
    """Ein Rad laeuft 0,5 bis 2,4 s verzoegert an: das Gehaeuse bleibt im
    Rand von 2 cm ausserhalb der eben ueberstrichenen Flaeche, keine Ecke
    schneller als 0,050 m/s (am Modell des Befunds 17 bis 57 mm, bis
    0,067 m/s), auch mit Bremskette. Bis 0,8 s Verzug faehrt er die
    Rueckfahrt zu Ende; laenger endet sie mit ecke (Grenze 8 mm seit der
    Gegenpruefung F0; vorher mit 15 mm bis 1,6 s zu Ende)."""
    k = kinematik(uhr, glaetter=glaetter, **{seite: verzug})
    assert k.ausschwenken <= fs.RAND_M, (k.ausschwenken, k.grund)
    assert k.eckentempo <= gl.TEMPO_MAX_MPS, (k.eckentempo, k.grund)
    assert k.gate._freikommen_count == 1
    if verzug <= 0.8:
        assert k.grund == 'weg', k.grund
        assert k.weg >= fs.RUECK_MAX_M - 2 * fs.ANHALTEWEG_M - 0.01
    else:
        assert k.grund in ('weg', 'ecke'), k.grund


@pytest.mark.parametrize('verzug', [0.5, 1.0, 1.6, 2.4])
def test_kinematik_alter_knoten_wuerde_ausschwenken(uhr, verzug):
    """Gegenprobe zum Befund: mit sofort vollem Tempo schwenkte Amadeus im selben
    Fahrwerk aus; das Tor gibt das gar nicht erst frei."""
    k = kinematik(uhr, rechts=verzug, roh=RUECK, sekunden=4.0)
    assert k.gate._freikommen_count == 0 and k.grund == 'anlauf'
    assert k.ausschwenken < 1e-9 and k.eckentempo == 0.0
    # dasselbe Fahrwerk ohne Tor, sofort volles Tempo bis 0,36 m: der Befund
    welt = SimpleNamespace(uhr=SimpleNamespace(now=0.0), x=1.0, y=0.0, yaw=0.0,
                           v=0.0, w=0.0)
    vorwaerts = [(0.005 * i, 0.0, 0.0) for i in range(201)]
    fahrwerk = Fahrwerk(welt, anlauf_verzug_s=(0.0, verzug))
    for _ in range(400):
        if 1.0 - welt.x >= 0.36:
            break
        fahrwerk.schritt(welt, twist(ALT_RUECK), TAKT)
    befund = ausschwenken_m(vorwaerts, fahrwerk.lagen[::5])
    assert befund > gl.ECKE_MAX_M, befund
    assert fahrwerk.eckentempo_max > gl.TEMPO_MAX_MPS


@pytest.mark.parametrize('glaetter', [None, GLAETTER, GLAETTER_UNGUENSTIG])
@pytest.mark.parametrize('seite', [0, 1])
def test_kinematik_rad_haengt_mitten_in_der_fahrt(uhr, seite, glaetter):
    """Nach dem Gleichlauf bleibt ein Rad stehen: die Rueckfahrt endet
    (gleichlauf, tempo oder ecke) binnen weniger Takte, Ausgang null. Keine
    Ecke wird dabei schneller als 0,050 m/s (Gegenpruefung F0, Befund 2: mit
    0,049 m/s lief eine Ecke 0,365 s bis 0,0668 m/s), das Gehaeuse bleibt im
    Rand von 2 cm, auch mit Bremskette."""
    haengt = [None, None]
    haengt[seite] = 3.0
    k = kinematik(uhr, haengt_ab=tuple(haengt), glaetter=glaetter)
    assert k.grund in ('gleichlauf', 'tempo', 'ecke'), k.grund
    assert k.eckentempo <= gl.TEMPO_MAX_MPS, k.eckentempo
    assert k.ausschwenken <= fs.RAND_M, k.ausschwenken
    fahrwerk = k.welt.fahrwerk
    # Ende spaetestens 0,3 s nach dem Haengen (Frist 0,1 s, Messung 20 Hz)
    ende = next(i for i, m in enumerate(k.welt.modi) if i > 10
                and k.welt.modi[i - 1] == FREIKOMMEN_MODE and m != FREIKOMMEN_MODE)
    t_ende = k.welt.uhr.now - (len(k.welt.modi) - ende) * TAKT
    assert t_ende - (fahrwerk.erster_soll + 3.0) <= 0.3
    assert k.weg < fs.RUECK_MAX_M - 2 * fs.ANHALTEWEG_M - 0.05
    assert all(m.linear.x >= 0.0 for m in k.welt.gesendet[ende:])


def test_kinematik_verzug_ueber_2_4_s_ecke_beendet(uhr):
    """Laeuft ein Rad erst nach 2,8 s an, beendet die Eckenpruefung den Anlauf
    (ecke). Gemessen wird nach der Pruefung noch ein Takt und das Anhalten:
    das Ausschwenken liegt dann bis 1,5 mm ueber der Grenze, im Rand von 2 cm."""
    k = kinematik(uhr, rechts=2.8)
    assert k.grund == 'ecke'
    assert k.ausschwenken <= gl.ECKE_MAX_M + 0.0015
    assert k.ausschwenken < fs.RAND_M
    assert k.eckentempo <= gl.TEMPO_MAX_MPS


@pytest.mark.parametrize('glaetter', [GLAETTER, GLAETTER_UNGUENSTIG])
@pytest.mark.parametrize('seite', [0, 1])
def test_kinematik_rad_rutscht_nur_die_ecke_greift(uhr, seite, glaetter):
    """Gegenpruefung F0 (Befund 1): Mitten in der Rueckfahrt rutscht ein Rad
    durch (steht am Boden), die Radsensoren melden fuer beide Raeder das
    laufende: Gleichlauf und Tempo sehen nichts, Amadeus dreht um das
    stehende Rad. Allein die Eckenpruefung beendet die Fahrt; auch mit
    Bremskette (Glaetter, Kette 0,15 s, Antrieb 100 ms) bleibt das Gehaeuse
    im Rand von 2 cm. Mit der frueheren Grenze 15 mm kam es 20,5 bis 22,6 mm
    hinaus (0,036 m/s), mit 0,049 m/s 23 bis 27 mm."""
    haengt = [None, None]
    haengt[seite] = 3.0
    k = kinematik(uhr, haengt_ab=tuple(haengt), glaetter=glaetter, rutscht=True)
    assert k.grund == fs.GRUND_ECKE, k.grund
    assert k.ausschwenken <= fs.RAND_M, k.ausschwenken
    assert k.eckentempo <= gl.TEMPO_MAX_MPS, k.eckentempo
    assert all(m.linear.x >= 0.0 for m in k.welt.gesendet[-10:])


def test_gleichlauf_frist_im_takt_auch_ohne_neue_messung(uhr):
    """Letzte Messung: ein Rad steht; danach schweigen die Radsensoren. Das
    Tor endet nach der Frist des Gleichlaufs (0,1 s) mit gleichlauf, nicht
    erst nach dem Alter der Raddrehung (0,25 s) mit raeder_alt."""
    gate, welt, _, _ = bereit(uhr)
    welt.nav = None
    welt.fk = RUECK
    welt.bis_voll()
    welt.rad_aus = True
    gate._on_freikommen_rad(odom(v=RUECK / 2, w=-RUECK / gl.SPURWEITE_M))
    assert gate._freikommen_active
    welt.takt(2)
    assert gate._freikommen_active   # 0,1 s: noch in der Frist
    welt.takt()
    assert gate._freikommen_active is False
    assert gate._freikommen_block == 'gleichlauf'


def test_tor_rechnet_zulaessig_mit_der_eckengrenze():
    """Das Fahrtor gibt die Grenze seiner Eckenpruefung an rueckweg_m (Befund der
    Freikommen-Reihe auf G4: sonst Abbruch ecke nach einem Bogen, obwohl Amadeus gerade
    faehrt)."""
    quelle = (Path(__file__).resolve().parents[1] / 'robot_navigation'
              / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
    assert quelle.count('art.rueckweg(spur, x, y, yaw, now)') == 1
    assert 'rueckweg_m(' not in quelle
    # die Art ohne Paket Annaeherung rechnet mit derselben Grenze
    assert gl.ART_SPUR.ecke_m == gl.ECKE_MAX_M and gl.ART_SPUR.flaeche is False
    gerufen = []
    spur = SimpleNamespace(rueckweg_m=lambda *a, **k: gerufen.append((a, k)))
    gl.ART_SPUR.rueckweg(spur, 1.0, 2.0, 3.0, 4.0)
    assert gerufen == [((1.0, 2.0, 3.0, 4.0), {'ecke_max_m': gl.ECKE_MAX_M})]

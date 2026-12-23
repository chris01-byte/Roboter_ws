"""Referenzen des heutigen Stands fuer das Paket Wiederfinden.

Erzeugt aus dem Stand vor der ersten Codeaenderung des Pakets (Commit 1 des
Commit-Plans im Entwurf Wiederfinden, Abschnitt 5). Spaetere Commits pruefen
damit, dass mit ausgeschalteten Schaltern alles wie heute bleibt:

- Schnittstelle je Knoten mit echtem ``__init__`` (Parameter mit Vorgabe und
  read_only, Sender, Empfaenger mit QoS, Dienste, Timer): Fahrtor,
  Lokalisierungswaechter, globaler Vollscan-Abgleich.
- Ausgang des Fahrtors ueber ein festes Eingangsprodukt: jede Verbindung
  der Achsen in ``TOR_ACHSEN`` wird ueber die echten Callbacks eingespielt
  (Zeit gespielt), danach ein Takt ``_publish``; festgehalten werden alle
  gesendeten Befehle und der Modus.
- Ablauf des Lokalisierungswaechters ueber feste Schritte (Status ohne
  ``time``, gesendete ready-Werte, Logzeilen), darin der Kartenwechsel.
- Ablauf des Vollscan-Abgleichs an einem erfundenen Grundriss (Status ohne
  ``time``, gesendete Startlagen).

Neu schreiben (nur wenn der heutige Stand bewusst geaendert wird, nie um
einen gescheiterten Vergleich gruen zu machen)::

    ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=210 python3 referenz_werkzeug.py --schreiben

Aufgenommene Laserdaten oder Karten der Wohnung gehoeren nicht hierher
(AGENTS.md, Abschnitt 2, Regel 5); alle Daten sind erfunden.
"""

import copy
import itertools
import json
import math
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
from unittest import mock

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

REFERENZ_ORDNER = Path(__file__).resolve().parent / 'referenz'

# Von rclpy oder tf2_ros selbst angelegt; je nach ROS-Ausgabe verschieden
# (Jazzy: start_type_description_service, get_type_description).
RCLPY_PARAMETER = frozenset({'use_sim_time', 'start_type_description_service'})
RCLPY_DIENSTE = (
    'describe_parameters', 'get_parameters', 'get_parameter_types',
    'list_parameters', 'set_parameters', 'set_parameters_atomically',
    'get_type_description')
RCLPY_THEMEN = frozenset({'/parameter_events', '/rosout'})
# tf2_ros legt sie im TransformListener an; QoS je nach Ausgabe verschieden.
TF_THEMEN = frozenset({'/tf', '/tf_static'})

GENAUIGKEIT = 9


# ---------------------------------------------------------------------------
# Allgemein
# ---------------------------------------------------------------------------
def gerundet(value):
    """JSON-taugliche Kopie, Gleitkommazahlen auf 9 Stellen gerundet."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            return repr(value)
        result = round(value, GENAUIGKEIT)
        return 0.0 if result == 0.0 else result
    if isinstance(value, dict):
        return {str(key): gerundet(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [gerundet(item) for item in value]
    if hasattr(value, 'tolist'):
        return gerundet(value.tolist())
    raise TypeError(f'Nicht JSON-tauglich: {type(value)!r}')


def schluessel_pfade(value, prefix=''):
    """Alle Schluesselpfade eines JSON-Objekts (verschachtelte Objekte)."""
    paths = set()
    if isinstance(value, dict):
        for key, item in value.items():
            path = f'{prefix}.{key}' if prefix else str(key)
            paths.add(path)
            paths |= schluessel_pfade(item, path)
    return paths


def referenz_lesen(name):
    with open(REFERENZ_ORDNER / name, encoding='utf-8') as datei:
        return json.load(datei)


def referenz_schreiben(name, daten):
    REFERENZ_ORDNER.mkdir(exist_ok=True)
    text = json.dumps(daten, ensure_ascii=False, indent=1, sort_keys=True)
    (REFERENZ_ORDNER / name).write_text(text + '\n', encoding='utf-8')


def testdomaene_pruefen():
    """Echte Knoten nur lokal und in einer eigenen Testdomaene."""
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1', 'ROS_LOCALHOST_ONLY=1 fehlt'
    assert os.environ.get('ROS_DOMAIN_ID', '0') not in ('', '0'), (
        'eigene ROS_DOMAIN_ID fehlt')


class LogRecorder:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append(
            (level, str(message)))


class SpielZeit:
    """Ersatz fuer das Modul time in einem Knotenmodul (monotonic, time)."""

    def __init__(self, start=1000.0):
        self.now = float(start)

    def monotonic(self):
        return self.now

    def time(self):
        return 1.8e9 + self.now

    def sleep(self, _seconds):
        return None


class SpielRosUhr:
    """Ersatz fuer node.get_clock(): ROS-Zeit an die Spielzeit gekoppelt."""

    def __init__(self, zeit, basis_ns=1_700_000_000_000_000_000):
        self._zeit = zeit
        self._basis_ns = basis_ns

    def nanoseconds(self, offset_s=0.0):
        return self._basis_ns + int(round((self._zeit.now + offset_s) * 1e9))

    def now(self):
        from rclpy.time import Time
        return Time(nanoseconds=self.nanoseconds())


def _typname(cls):
    return f'{cls.__module__.split(".")[0]}/{cls.__name__}'


def _qos(profile):
    if profile is None:
        return None
    return {
        'depth': int(profile.depth),
        'history': profile.history.name,
        'reliability': profile.reliability.name,
        'durability': profile.durability.name,
    }


def knoten_schnittstelle(node):
    """Parameter, Themen, Dienste und Timer eines echten Knotens."""
    parameter = {}
    for name in sorted(node._parameters):
        if name in RCLPY_PARAMETER:
            continue
        value = node._parameters[name]
        descriptor = node.describe_parameter(name)
        parameter[name] = {
            'typ': value.type_.name,
            'wert': gerundet(value.value),
            'read_only': bool(descriptor.read_only),
        }

    def thema(entity):
        entry = {'thema': entity.topic_name, 'typ': _typname(entity.msg_type)}
        if entity.topic_name not in TF_THEMEN:
            entry['qos'] = _qos(getattr(entity, 'qos_profile', None))
        return entry

    def sortiert(entries):
        return sorted(entries, key=lambda item: json.dumps(item, sort_keys=True))

    prefix = node.get_name() + '/'
    services = []
    for service in node.services:
        name = service.srv_name.lstrip('/')
        if name.startswith(prefix) and name[len(prefix):] in RCLPY_DIENSTE:
            continue
        services.append({'dienst': service.srv_name, 'typ': _typname(service.srv_type)})
    return {
        'parameter': parameter,
        'sender': sortiert(
            thema(item) for item in node.publishers
            if item.topic_name not in RCLPY_THEMEN),
        'empfaenger': sortiert(
            thema(item) for item in node.subscriptions
            if item.topic_name not in RCLPY_THEMEN),
        'dienste': sortiert(services),
        'kunden': sortiert(
            {'dienst': client.srv_name, 'typ': _typname(client.srv_type)}
            for client in node.clients),
        'timer_s': sorted(
            gerundet(timer.timer_period_ns / 1e9) for timer in node.timers),
    }


# Startparameter je Fall; 'raumfahrt' wie raumfahrt_kern.launch.py (_knoten).
KNOTEN_FAELLE = {
    'cmd_vel_mission_gate': {
        'vorgabe': (),
        'raumfahrt': (
            'require_localization:=true',
            'allow_localization_search:=false',
            'require_near_field:=false',
            'room_motion_without_near_field:=true',
            'require_hwt601_fusion:=true',
            'hwt601_active_drive:=false',
            'hwt_development_contract:=false',
            'allow_explore_mission:=false',
            'allow_stage3_motion_diagnostic:=false',
        ),
    },
    # raumfahrt_kern setzt nur auto_global_localization und
    # require_global_scan_match, beide gleich der Vorgabe.
    'localization_guard': {'vorgabe': ()},
    'global_scan_localizer': {'vorgabe': ()},
}


def knoten_klasse(name):
    if name == 'cmd_vel_mission_gate':
        from robot_navigation.cmd_vel_mission_gate import CmdVelMissionGate
        return CmdVelMissionGate
    if name == 'localization_guard':
        from robot_navigation.localization_guard import LocalizationGuard
        return LocalizationGuard
    if name == 'global_scan_localizer':
        from robot_navigation.global_scan_localizer import GlobalScanLocalizer
        return GlobalScanLocalizer
    raise KeyError(name)


class EchterKnoten:
    """Kontext: rclpy.init mit Parametern, echter Knoten, sauberes Ende."""

    def __init__(self, name, parameters=(), extra_args=()):
        self._name = name
        self._parameters = tuple(parameters)
        self._extra_args = tuple(extra_args)
        self.node = None
        self.log = LogRecorder()

    def __enter__(self):
        import rclpy
        testdomaene_pruefen()
        args = ['--ros-args']
        for parameter in self._parameters:
            args += ['-p', parameter]
        args += list(self._extra_args)
        rclpy.init(args=args)
        cls = knoten_klasse(self._name)
        recorder = self.log
        try:
            with mock.patch.object(cls, 'get_logger', lambda self: recorder):
                self.node = cls()
        except BaseException:
            rclpy.shutdown()
            raise
        # Nach dem Start: Logzeilen ueber den Recorder statt auf stderr.
        self.node.get_logger = lambda: recorder
        return self.node

    def __exit__(self, *exc):
        import rclpy
        try:
            if self.node is not None:
                self.node.destroy_node()
        finally:
            if rclpy.ok():
                rclpy.shutdown()
        return False


def knoten_schnittstellen():
    result = {}
    for name, faelle in KNOTEN_FAELLE.items():
        for fall, parameters in faelle.items():
            with EchterKnoten(name, parameters) as node:
                result[f'{name}/{fall}'] = knoten_schnittstelle(node)
    return result


# Neue Schalter je Knoten, die mit Vorgabe false hinzukommen duerfen
# (Name -> False). Jeder spaetere Commit, der einen Schalter anlegt, traegt
# ihn hier ausdruecklich ein; sonst bleibt die Parameterliste wie heute.
NEUE_SCHALTER_AUS = {
    # Paket Wiederfinden, Commit 26: Umsehen (reines Drehen auf der Stelle);
    # die Grenzen des Umsehens werden nur mit true deklariert. Paket
    # Freikommen, Commit F2: kurz gerade rueckwaerts auf der eigenen Spur;
    # Themen nur mit true. KONZEPT 10.22: HWT-Sperre ohne Erkunder loesbar
    # (Raumfahrt setzt true; mit false wie vorher). Commit G2: Unterschalter
    # gebogenes Freikommen (nur mit allow_freikommen; Themen nur mit true).
    # KONZEPT 10.42: Selbstheilung der HWT-Pruefung (nur Raumfahrt) und
    # kurze Schritte zur Standortsuche (nur mit allow_look_around_unseen_rear).
    # KONZEPT 10.44: Freikommen im Paket Annaeherung (nur mit allow_freikommen).
    'cmd_vel_mission_gate': {'allow_look_around_unseen_rear': False,
                             'allow_look_around_step': False,
                             'allow_freikommen': False,
                             'hwt_release_without_explorer': False,
                             'hwt_selbstheilung': False,
                             'allow_freikommen_gebogen': False,
                             'freikommen_annaeherung': False},
    # Paket Wiederfinden, Commit 10: Lagepruefung als Freigabebedingung;
    # Commit 11: Bewegung ohne Befehl als Schatten; Commit 17: im Stand neu
    # suchen; Commit 21: Bewegung ohne Befehl entzieht die Freigabe (Zusatz
    # bewegung_scharf); Commit 27: Umsehen-Fenster (Stufe umsehen).
    'localization_guard': {
        'continuous_pose_check': False, 'unbidden_motion_watch': False,
        'auto_relocalization': False, 'unbidden_motion_loss': False,
        'allow_look_around': False},
    # Paket Wiederfinden, Commit 3: laufende Lagepruefung.
    'global_scan_localizer': {'continuous_pose_check': False},
}


def schnittstelle_vergleichen(ist, soll, neue_schalter):
    """Abweichungen als Text; ein neuer Schalter nur als BOOL mit false."""
    fehler = []
    parameter = dict(ist['parameter'])
    for name, value in neue_schalter.items():
        if name in soll['parameter']:
            fehler.append(f'{name} ist kein neuer Parameter')
            continue
        entry = parameter.pop(name, None)
        if entry is None:
            fehler.append(f'neuer Schalter {name} ist nicht deklariert')
            continue
        if value is not False or entry != {
                'typ': 'BOOL', 'wert': False, 'read_only': entry['read_only']}:
            fehler.append(f'neuer Schalter {name} hat nicht die Vorgabe false')
    for name in sorted(set(parameter) | set(soll['parameter'])):
        if parameter.get(name) != soll['parameter'].get(name):
            fehler.append(
                f'Parameter {name}: ist {parameter.get(name)!r}, '
                f'heute {soll["parameter"].get(name)!r}')
    for key in ('sender', 'empfaenger', 'dienste', 'kunden', 'timer_s'):
        if ist[key] != soll[key]:
            fehler.append(f'{key}: ist {ist[key]!r}, heute {soll[key]!r}')
    return fehler


# ---------------------------------------------------------------------------
# Fahrtor: Ausgang ueber ein festes Eingangsprodukt
# ---------------------------------------------------------------------------
TOR_KONFIGURATIONEN = {
    'vorgabe': (),
    # Wie raumfahrt_kern.launch.py, aber ohne HWT-Waechter (die Simulation
    # faehrt ebenso ohne ihn); der HWT-Zustand ist eine eigene Achse unten.
    'raumfahrt': (
        'require_localization:=true',
        'allow_localization_search:=false',
        'require_near_field:=false',
        'room_motion_without_near_field:=true',
        'allow_explore_mission:=false',
        'allow_stage3_motion_diagnostic:=false',
    ),
    # Alter Suchzweig (/cmd_vel_localization_raw), heute nirgends gestartet.
    'suche': ('allow_localization_search:=true',),
}
TOR_HWT = {
    'vorgabe': ('aus',),
    'raumfahrt': ('aus', 'bereit', 'fehler', 'halt'),
    'suche': ('aus',),
}
TOR_ACHSEN = (
    ('notaus', ('frei', 'gedrueckt', 'nie')),
    ('lokalisierung', ('bereit', 'nicht', 'verloren', 'alt')),
    ('status', ('raumfahrt', 'leerlauf', 'erkundung', 'alt')),
    ('befehl', ('nav', 'nav_alt', 'kein')),
    ('suche', ('kein', 'drehen', 'ungueltig')),
    ('laser', ('frisch', 'alt')),
    ('nahbereich', ('gesund', 'fehlt')),
    ('odometrie', ('frisch', 'nie')),
    ('tf', ('ok', 'fehlt')),
)
TOR_JETZT = 1000.0
NAV_BEFEHL = (0.05, 0.1)
SUCH_BEFEHL = (0.0, 0.1)
STATUS_RAUMFAHRT = {
    'state': 'running', 'phase': 'fahre_zum_raum',
    'active_command': {'type': 'go_to_room', 'room': 'Raum A'}}
STATUS_LEERLAUF = {'state': 'idle', 'active_command': None}
STATUS_ERKUNDUNG = {
    'state': 'running', 'phase': 'Explore',
    'active_command': {'type': 'explore'}}
LASER_STRAHLEN = 2160


def _twist(linear_x=0.0, angular_z=0.0):
    from geometry_msgs.msg import Twist
    message = Twist()
    message.linear.x = float(linear_x)
    message.angular.z = float(angular_z)
    return message


def _laser_scan():
    """Plausibler Scan wie /scan_normiert (laser_frame, Mast als NaN)."""
    from sensor_msgs.msg import LaserScan
    scan = LaserScan()
    scan.header.frame_id = 'laser_frame'
    scan.angle_min = 0.0
    scan.angle_max = 2.0 * math.pi
    scan.angle_increment = 2.0 * math.pi / (LASER_STRAHLEN - 1)
    scan.range_min = 0.02
    scan.range_max = 25.0
    scan.ranges = [
        math.nan if 876 <= index < 1284 else 3.0
        for index in range(LASER_STRAHLEN)]
    return scan


def _odometrie():
    from nav_msgs.msg import Odometry
    message = Odometry()
    message.header.frame_id = 'odom'
    return message


def _ereignisse(werte):
    """(Zeit relativ zu jetzt, Callback, Nachricht) je Achsenwert."""
    from std_msgs.msg import Bool, String
    events = []
    notaus = werte['notaus']
    if notaus == 'frei':
        events.append((-0.2, '_on_estop', Bool(data=False)))
    elif notaus == 'gedrueckt':
        events.append((-0.2, '_on_estop', Bool(data=True)))
    lokalisierung = werte['lokalisierung']
    if lokalisierung == 'bereit':
        events.append((-0.1, '_on_localization', Bool(data=True)))
    elif lokalisierung == 'nicht':
        events.append((-0.1, '_on_localization', Bool(data=False)))
    elif lokalisierung == 'verloren':
        events.append((-0.6, '_on_localization', Bool(data=True)))
        events.append((-0.1, '_on_localization', Bool(data=False)))
    elif lokalisierung == 'alt':
        events.append((-1.5, '_on_localization', Bool(data=True)))
    status = {
        'raumfahrt': (-0.15, STATUS_RAUMFAHRT),
        'leerlauf': (-0.15, STATUS_LEERLAUF),
        'erkundung': (-0.15, STATUS_ERKUNDUNG),
        'alt': (-1.5, STATUS_RAUMFAHRT),
    }[werte['status']]
    events.append((status[0], '_on_status', String(data=json.dumps(status[1]))))
    befehl = werte['befehl']
    if befehl == 'nav':
        events.append((-0.05, '_on_command', _twist(*NAV_BEFEHL)))
    elif befehl == 'nav_alt':
        events.append((-0.5, '_on_command', _twist(*NAV_BEFEHL)))
    suche = werte['suche']
    if suche == 'drehen':
        events.append((-0.05, '_on_search_command', _twist(*SUCH_BEFEHL)))
    elif suche == 'ungueltig':
        events.append((-0.05, '_on_search_command', _twist(0.0, 0.5)))
    laser_alter = {'frisch': -0.1, 'alt': -1.0}[werte['laser']]
    events.append((laser_alter, '_on_explore_scan', _laser_scan()))
    if werte['odometrie'] == 'frisch':
        events.append((-0.1, '_on_odom', _odometrie()))
    # Stabil sortiert: gleiche Zeit in der Reihenfolge der Achsen.
    return sorted(events, key=lambda event: event[0])


def _hwt_attrappe(art, published):
    failure = 'wheel_stale' if art == 'fehler' else None
    health = SimpleNamespace(
        lock=threading.Lock(),
        motion_failure=lambda: failure,
        last_source_failure=failure,
        active_drive=False,
        latched_fault=None,
        _first_fault=None,
        last_fault=failure,
        recovery_state='HOLD' if art == 'halt' else 'HEALTHY',
        recovery_attempts=0,
        wheel_recovery_attempts=0,
        recovery_attempt_limit=2,
        recovery_budget_s=30.0,
        recovery_events=[],
        contract_diagnostics=lambda now: {},
        _event_sequence=0,
    )
    guard = SimpleNamespace(
        health=health, failure=lambda: failure,
        refresh_passive_wheel=lambda: None,
        refresh_current_wheel=lambda: None,
        refresh_current_imu=lambda: None)
    return guard, SimpleNamespace(publish=published.append)


def _nahbereich_gesund(gate, now):
    from robot_interfaces.msg import NearFieldStatus
    status = NearFieldStatus()
    status.left_frame_healthy = status.right_frame_healthy = True
    gate._near_statuses = {1: (status, now, now)}
    gate._near_clouds = {'left': {1: (now, now)}, 'right': {1: (now, now)}}
    gate._explore_left_time = gate._explore_right_time = now


def _befehl_code(message):
    values = (message.linear.x, message.linear.y, message.linear.z,
              message.angular.x, message.angular.y, message.angular.z)
    if all(value == 0.0 for value in values):
        return 'Z'
    if values == (NAV_BEFEHL[0], 0.0, 0.0, 0.0, 0.0, NAV_BEFEHL[1]):
        return 'N'
    if values == (SUCH_BEFEHL[0], 0.0, 0.0, 0.0, 0.0, SUCH_BEFEHL[1]):
        return 'D'
    return 'X(' + ','.join(f'{value:g}' for value in values) + ')'


MODUS_CODE = {
    'blocked': 'b', 'mission': 'm', 'localization_search': 's',
    'stage3_diagnostic': 'd'}


class TorVorlage:
    """Echtes Fahrtor je Konfiguration als Vorlage fuer frische Kopien."""

    def __init__(self, gate):
        from rclpy.node import Node
        probe = Node('referenz_tor_vorlage_probe')
        try:
            node_keys = set(probe.__dict__)
        finally:
            probe.destroy_node()
        self.cls = type(gate)
        self.shared = {}
        self.own = {}
        for key, value in gate.__dict__.items():
            if key in node_keys:
                self.shared[key] = value
            else:
                self.own[key] = value

    def frisch(self):
        gate = self.cls.__new__(self.cls)
        gate.__dict__.update(self.shared)
        for key, value in self.own.items():
            if isinstance(value, (dict, list, set)) or hasattr(value, 'linear'):
                value = copy.deepcopy(value)
            gate.__dict__[key] = value
        return gate


def tor_fall(vorlage, hwt, werte, zeit):
    """Eine Verbindung: Callbacks zur Spielzeit, dann ein Takt."""
    gate = vorlage.frisch()
    output = []
    gate._publisher = SimpleNamespace(publish=output.append)
    gate._logger = LogRecorder()
    gate.get_logger = lambda: gate._logger
    tf_ok = werte['tf'] == 'ok'
    gate._motion_tf_authorized = lambda: tf_ok
    if hwt != 'aus':
        gate._hwt_guard, gate._hwt_status_pub = _hwt_attrappe(hwt, [])
        gate._hwt_status_worker = None
    if werte['nahbereich'] == 'gesund':
        _nahbereich_gesund(gate, TOR_JETZT - 0.05)
    for offset, callback, message in _ereignisse(werte):
        zeit.now = TOR_JETZT + offset
        getattr(gate, callback)(message)
    zeit.now = TOR_JETZT
    gate._publish()
    return ''.join(_befehl_code(message) for message in output) + ':' + (
        MODUS_CODE.get(gate._mode, gate._mode))


def tor_verbindungen():
    names = [name for name, _ in TOR_ACHSEN]
    for combination in itertools.product(*(values for _, values in TOR_ACHSEN)):
        yield dict(zip(names, combination))


def tor_ausgang(vorlagen):
    """{konfiguration/hwt: [Code je Verbindung]} in fester Reihenfolge."""
    from robot_navigation import cmd_vel_mission_gate as module
    zeit = SpielZeit(TOR_JETZT)
    result = {}
    with mock.patch.object(module, 'time', zeit):
        for config, hwt_values in TOR_HWT.items():
            for hwt in hwt_values:
                result[f'{config}/{hwt}'] = [
                    tor_fall(vorlagen[config], hwt, werte, zeit)
                    for werte in tor_verbindungen()]
    return result


def tor_vorlagen():
    """Je Konfiguration ein echtes __init__ (rclpy muss laufen)."""
    vorlagen = {}
    for config, parameters in TOR_KONFIGURATIONEN.items():
        with EchterKnoten('cmd_vel_mission_gate', parameters) as gate:
            vorlagen[config] = TorVorlage(gate)
            # Die Vorlage braucht nach dem Ende von rclpy keine Handles mehr:
            # _publish und die Callbacks lesen nur Attribute.
    return vorlagen


def tor_ausgang_kodiert(ausgang):
    codes = sorted({code for values in ausgang.values() for code in values})
    alphabet = (
        '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')
    if len(codes) > len(alphabet):
        raise ValueError('zu viele verschiedene Ausgaenge fuer die Kodierung')
    zeichen = dict(zip(codes, alphabet))
    return {
        'achsen': [[name, list(values)] for name, values in TOR_ACHSEN],
        'konfigurationen': {
            name: list(parameters)
            for name, parameters in TOR_KONFIGURATIONEN.items()},
        'hwt': {name: list(values) for name, values in TOR_HWT.items()},
        'legende': {zeichen[code]: code for code in codes},
        'ausgaenge': {
            key: ''.join(zeichen[code] for code in values)
            for key, values in ausgang.items()},
    }


def tor_ausgang_dekodiert(kodiert):
    legende = kodiert['legende']
    return {
        key: [legende[char] for char in text]
        for key, text in kodiert['ausgaenge'].items()}


# ---------------------------------------------------------------------------
# Lokalisierungswaechter: fester Ablauf
# ---------------------------------------------------------------------------
KARTE_A = 'a' * 64
KARTE_B = 'b' * 64


def karten_status(fingerprint):
    return json.dumps({
        'schema_version': 1, 'ok': True,
        'map': {
            'snapshot_available': True, 'publisher_count': 1,
            'summary': {'fingerprint': fingerprint, 'frame_id': 'map'}}})


def semantik_status(fingerprint):
    return json.dumps({
        'schema_version': 1, 'ok': True,
        'semantic_map': {
            'editable': True,
            'map_ref': {'fingerprint': fingerprint, 'frame_id': 'map'}},
        'map_manager': {'observed_fingerprint': fingerprint}})


def vollscan_status_angenommen(fingerprint, generation, initialization_id,
                               pose=(1.0, 2.0, 0.3)):
    return json.dumps({
        'schema_version': 1, 'ok': True, 'state': 'accepted',
        'map_fingerprint': fingerprint,
        'global_initialization_generation': generation,
        'global_initialization_id': initialization_id,
        'pose': {'x_m': pose[0], 'y_m': pose[1], 'yaw_rad': pose[2]},
        'score': 0.95, 'endpoint_within_0_15_m_ratio': 0.97,
        'score_ratio': 1.3, 'valid_scan_points': 1700,
        'search_seconds': 2.0, 'attempt': 2, 'consistent_matches': 2})


def vollscan_status_suche():
    return json.dumps({
        'schema_version': 1, 'ok': False, 'state': 'searching',
        'reason': 'Bewerte Vollscan, Versuch 1', 'attempt': 1,
        'consistent_matches': 0})


def amcl_pose(x, y, yaw, stddev_m=0.05, stddev_yaw_deg=2.0, frame='map'):
    from geometry_msgs.msg import PoseWithCovarianceStamped
    message = PoseWithCovarianceStamped()
    message.header.frame_id = frame
    message.pose.pose.position.x = float(x)
    message.pose.pose.position.y = float(y)
    message.pose.pose.orientation.z = math.sin(yaw / 2.0)
    message.pose.pose.orientation.w = math.cos(yaw / 2.0)
    message.pose.covariance[0] = stddev_m ** 2
    message.pose.covariance[7] = stddev_m ** 2
    message.pose.covariance[35] = math.radians(stddev_yaw_deg) ** 2
    return message


def tf_nachricht(parent, child, x, y, yaw, stamp_ns):
    from geometry_msgs.msg import TransformStamped
    message = TransformStamped()
    message.header.frame_id = parent
    message.child_frame_id = child
    message.header.stamp.sec = int(stamp_ns // 1_000_000_000)
    message.header.stamp.nanosec = int(stamp_ns % 1_000_000_000)
    message.transform.translation.x = float(x)
    message.transform.translation.y = float(y)
    message.transform.rotation.z = math.sin(yaw / 2.0)
    message.transform.rotation.w = math.cos(yaw / 2.0)
    return message


# Felder, die der Kartenwechsel heute setzt
# (LocalizationGuard._reset_global_initialization_for_binding_change).
KARTENWECHSEL_FELDER = (
    '_global_generation', '_global_state', '_global_fingerprint',
    '_global_initialization_id', '_global_request_time', '_global_scan_match',
    '_global_scan_error', '_global_scan_verified_id', '_pose_received',
    '_pose_quality', '_pose_xy_yaw', '_pose_error', '_tf_samples', '_tf_error',
    '_tf_stamp_age', '_last_ready')


def waechter_felder(guard, names=KARTENWECHSEL_FELDER):
    result = {}
    for name in names:
        value = getattr(guard, name)
        if name == '_tf_samples':
            value = len(value)
        elif value is not None and not isinstance(
                value, (bool, int, float, str, tuple)):
            value = repr(value)
        result[name] = gerundet(value)
    return result


class FesteUuid:
    def __init__(self):
        self.count = 0

    def uuid4(self):
        self.count += 1
        return SimpleNamespace(hex=f'{self.count:032x}')


def waechter_ablauf(guard):
    """Feste Schritte am echten Waechter; je Schritt Status, ready, Log."""
    from robot_navigation import localization_guard as module
    from std_msgs.msg import String

    zeit = SpielZeit(500.0)
    uhr = SpielRosUhr(zeit)
    ready, status_messages = [], []
    guard._ready_publisher = SimpleNamespace(
        publish=lambda message: ready.append(bool(message.data)))
    guard._status_publisher = SimpleNamespace(publish=status_messages.append)
    guard.get_clock = lambda: uhr
    log = LogRecorder()
    guard.get_logger = lambda: log
    publishers = {'count': 0}
    guard.count_publishers = lambda topic: publishers['count']
    schritte = []
    map_to_odom = {'pose': (0.0, 0.0, 0.0)}

    def map_odom_senden():
        x, y, yaw = map_to_odom['pose']
        # AMCL datiert map->odom um transform_tolerance (1,0 s) voraus.
        guard._tf_buffer.set_transform(
            tf_nachricht('map', 'odom', x, y, yaw, uhr.nanoseconds(1.0)),
            'referenz')

    def eingaben(*, karte=KARTE_A, scan=True, vollscan=None, pose=None):
        guard._on_map_status(String(data=karten_status(karte)))
        guard._on_semantic_status(String(data=semantik_status(karte)))
        if scan:
            guard._on_scan(_laser_scan())
        if vollscan is not None:
            guard._on_global_scan_status(String(data=vollscan))
        if pose is not None:
            guard._on_pose(pose)

    def takt(name):
        ready.clear()
        status_messages.clear()
        log.lines.clear()
        guard._tick()
        payload = json.loads(status_messages[-1].data)
        payload.pop('time', None)
        schritte.append({
            'schritt': name,
            'ready_gesendet': list(ready),
            'status': gerundet(payload),
            'log': [list(line) for line in log.lines],
        })

    def angenommen():
        return vollscan_status_angenommen(
            guard._global_fingerprint or KARTE_A, guard._global_generation,
            guard._global_initialization_id or '0' * 32)

    with mock.patch.object(module, 'time', zeit), \
            mock.patch.object(module, 'uuid', FesteUuid()):
        takt('start_ohne_eingaenge')
        zeit.now += 0.2
        eingaben()
        takt('eingaenge_ohne_amcl_sender')
        publishers['count'] = 1
        zeit.now += 0.2
        eingaben()
        takt('vollscan_auftrag')
        zeit.now += 0.2
        eingaben(vollscan=vollscan_status_suche())
        takt('vollscan_sucht')
        zeit.now += 0.2
        eingaben(vollscan=angenommen())
        takt('treffer_ohne_amcl_pose')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(), pose=amcl_pose(1.5, 2.0, 0.3))
        takt('amcl_zu_weit_vom_treffer')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
        map_odom_senden()
        takt('amcl_bestaetigt_treffer')
        for index in range(16):
            zeit.now += 0.2
            eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
            map_odom_senden()
            takt(f'map_odom_ruhig_{index:02d}')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(),
                 pose=amcl_pose(1.1, 2.05, 0.32, stddev_m=0.25))
        map_odom_senden()
        takt('kovarianz_in_haltegrenze')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(),
                 pose=amcl_pose(1.1, 2.05, 0.32, stddev_m=0.35))
        map_odom_senden()
        takt('kovarianz_zu_gross')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(),
                 pose=amcl_pose(1.1, 2.05, 0.32, stddev_m=0.25))
        map_odom_senden()
        takt('kovarianz_ueber_erwerbsgrenze')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
        map_odom_senden()
        takt('kovarianz_wieder_gut')
        map_to_odom['pose'] = (0.5, 0.0, 0.0)
        zeit.now += 0.2
        eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
        map_odom_senden()
        takt('map_odom_springt')
        for index in range(16):
            zeit.now += 0.2
            eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
            map_odom_senden()
            takt(f'map_odom_wieder_ruhig_{index:02d}')
        zeit.now += 0.2
        eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
        takt('map_odom_ohne_neuen_stempel')
        zeit.now += 1.0
        guard._on_map_status(String(data=karten_status(KARTE_A)))
        guard._on_semantic_status(String(data=semantik_status(KARTE_A)))
        guard._on_global_scan_status(String(data=angenommen()))
        takt('scan_veraltet')
        zeit.now += 0.2
        publishers['count'] = 2
        eingaben(vollscan=angenommen(), pose=amcl_pose(1.1, 2.05, 0.32))
        map_odom_senden()
        takt('zwei_amcl_sender')
        publishers['count'] = 1
        zeit.now += 0.2
        ready.clear()
        log.lines.clear()
        guard._on_map_status(String(data=karten_status(KARTE_B)))
        wechsel_ready = list(ready)
        wechsel_log = [list(line) for line in log.lines]
        wechsel_felder = waechter_felder(guard)
        guard._on_semantic_status(String(data=semantik_status(KARTE_B)))
        guard._on_scan(_laser_scan())
        takt('kartenwechsel')
        schritte[-1]['ready_im_callback'] = wechsel_ready
        schritte[-1]['log_im_callback'] = wechsel_log
        schritte[-1]['felder_nach_callback'] = wechsel_felder
        zeit.now += 0.2
        eingaben(karte=KARTE_B)
        takt('nach_kartenwechsel_neuer_auftrag')
        zeit.now += 0.2
        guard._on_pose(amcl_pose(1.1, 2.05, 0.32, frame='odom'))
        eingaben(karte=KARTE_B)
        takt('amcl_pose_falscher_frame')
    return schritte


def waechter_referenz():
    with EchterKnoten('localization_guard') as guard:
        schritte = waechter_ablauf(guard)
    keys = set()
    for schritt in schritte:
        keys |= schluessel_pfade(schritt['status'])
    return {'schritte': schritte, 'status_schluessel': sorted(keys)}


# ---------------------------------------------------------------------------
# Vollscan-Abgleich: fester Ablauf an einem erfundenen Grundriss
# ---------------------------------------------------------------------------
RASTER_M = 0.05
LASER_X_M = 0.245


def erfundener_grundriss():
    """4,0 x 3,0 m Raum mit Innenwand und Schrank (erfunden, asymmetrisch)."""
    import numpy as np
    grid = np.full((70, 90), -1, dtype=np.int16)
    grid[5:66, 5:86] = 100
    grid[7:64, 7:84] = 0
    grid[7:30, 55:57] = 100        # Innenwand
    grid[50:64, 15:30] = 100       # Schrank
    return grid


def strahlen_im_raster(grid, resolution, x, y, angles, max_range=12.0,
                       step=0.01):
    """Reichweite je Strahl bis zur ersten belegten Zelle (inf: keine)."""
    import numpy as np
    occupied = np.asarray(grid) >= 65
    height, width = occupied.shape
    count = int(max_range / step)
    distances = (np.arange(1, count + 1) * step)[None, :]
    px = x + np.cos(angles)[:, None] * distances
    py = y + np.sin(angles)[:, None] * distances
    columns = np.floor(px / resolution).astype(np.int64)
    rows = np.floor(py / resolution).astype(np.int64)
    inside = (columns >= 0) & (columns < width) & (rows >= 0) & (rows < height)
    hit = np.zeros(px.shape, dtype=bool)
    hit[inside] = occupied[rows[inside], columns[inside]]
    first = np.argmax(hit, axis=1)
    return np.where(hit.any(axis=1), (first + 1) * step, np.inf)


def karten_nachricht(grid, resolution=RASTER_M, stamp_ns=0):
    from nav_msgs.msg import OccupancyGrid
    message = OccupancyGrid()
    message.header.frame_id = 'map'
    message.header.stamp.sec = int(stamp_ns // 1_000_000_000)
    message.info.resolution = float(resolution)
    message.info.height, message.info.width = (int(v) for v in grid.shape)
    message.info.origin.orientation.w = 1.0
    message.data = [int(value) for value in grid.ravel()]
    return message


def scan_nachricht(grid, pose, resolution=RASTER_M, beams=720,
                   stamp_ns=0, valid=None):
    """Laserscan im laser_frame (0,245 m vor base_link) an einer Lage."""
    import numpy as np
    from sensor_msgs.msg import LaserScan
    x, y, yaw = pose
    lx = x + LASER_X_M * math.cos(yaw)
    ly = y + LASER_X_M * math.sin(yaw)
    relative = np.arange(beams) * (2.0 * math.pi / beams) - math.pi
    ranges = strahlen_im_raster(grid, resolution, lx, ly, yaw + relative)
    if valid is not None:
        ranges[valid:] = np.inf
    message = LaserScan()
    message.header.frame_id = 'laser_frame'
    message.header.stamp.sec = int(stamp_ns // 1_000_000_000)
    message.header.stamp.nanosec = int(stamp_ns % 1_000_000_000)
    message.angle_min = -math.pi
    message.angle_increment = 2.0 * math.pi / beams
    message.angle_max = message.angle_min + (beams - 1) * message.angle_increment
    message.range_min = 0.02
    message.range_max = 25.0
    message.ranges = [float(value) for value in ranges]
    return message


def guard_status_auftrag(fingerprint, generation, initialization_id,
                         state='scan_matching'):
    return json.dumps({
        'schema_version': 1, 'global_initialization': state,
        'map_fingerprint': fingerprint,
        'global_initialization_generation': generation,
        'global_initialization_id': initialization_id})


WAHRE_LAGE = (1.6, 1.1, 0.4)


def lokalisierer_ablauf(node):
    """Feste Schritte am echten Vollscan-Abgleich; Status und Startlagen."""
    from robot_navigation import global_scan_localizer as module
    from std_msgs.msg import String

    zeit = SpielZeit(200.0)
    uhr = SpielRosUhr(zeit)
    status_messages, initialposes = [], []
    node._status_publisher = SimpleNamespace(publish=status_messages.append)
    node._initialpose_publisher = SimpleNamespace(publish=initialposes.append)
    node.get_clock = lambda: uhr
    log = LogRecorder()
    node.get_logger = lambda: log
    node._tf_buffer.set_transform_static(
        tf_nachricht('base_link', 'laser_frame', LASER_X_M, 0.0, 0.0, 0),
        'referenz')
    grid = erfundener_grundriss()
    schritte = []
    stempel = {'n': 0}

    def scan(valid=None):
        stempel['n'] += 1
        node._on_scan(scan_nachricht(
            grid, WAHRE_LAGE, stamp_ns=uhr.nanoseconds() + stempel['n'],
            valid=valid))

    def takt(name):
        status_messages.clear()
        initialposes.clear()
        log.lines.clear()
        node._tick()
        payloads = []
        for message in status_messages:
            payload = json.loads(message.data)
            payload.pop('time', None)
            payloads.append(gerundet(payload))
        poses = []
        for message in initialposes:
            pose = message.pose.pose
            poses.append(gerundet({
                'frame': message.header.frame_id,
                'x': pose.position.x, 'y': pose.position.y,
                'qz': pose.orientation.z, 'qw': pose.orientation.w,
                'kovarianz_0_7_35': [
                    message.pose.covariance[0], message.pose.covariance[7],
                    message.pose.covariance[35]],
            }))
        schritte.append({
            'schritt': name, 'status': payloads, 'startlage': poses,
            'log': [line[0] for line in log.lines]})

    with mock.patch.object(module, 'time', zeit):
        takt('ohne_auftrag')
        node._on_map(karten_nachricht(grid))
        scan()
        takt('karte_und_scan_ohne_auftrag')
        node._on_guard_status(String(data=guard_status_auftrag(
            KARTE_A, 1, '1' * 32)))
        takt('auftrag_erster_treffer')
        zeit.now += 0.5
        scan()
        takt('vor_wiederholabstand')
        zeit.now += 1.6
        scan()
        takt('zweiter_treffer_angenommen')
        zeit.now += 0.2
        takt('angenommen_bleibt')
        node._on_guard_status(String(data=guard_status_auftrag(
            KARTE_A, 1, '1' * 32, state='completed')))
        zeit.now += 0.2
        takt('waechter_completed_gleicher_auftrag')
        node._on_guard_status(String(data=guard_status_auftrag(
            KARTE_A, 2, '2' * 32)))
        zeit.now += 0.2
        takt('neuer_auftrag_ohne_frischen_scan')
        for attempt in range(6):
            zeit.now += 2.1
            scan(valid=100)
            takt(f'zu_wenige_punkte_{attempt}')
        node._on_guard_status(String(data='kein json'))
        zeit.now += 0.2
        takt('auftrag_unlesbar')
    return schritte


def lokalisierer_referenz():
    with EchterKnoten('global_scan_localizer') as node:
        return {'schritte': lokalisierer_ablauf(node)}


# ---------------------------------------------------------------------------
# Schreiben
# ---------------------------------------------------------------------------
REFERENZ_DATEIEN = {
    'knoten_schnittstellen.json': knoten_schnittstellen,
    'waechter_ablauf.json': waechter_referenz,
    'lokalisierer_ablauf.json': lokalisierer_referenz,
}


def alles_schreiben():
    for name, builder in REFERENZ_DATEIEN.items():
        referenz_schreiben(name, builder())
    referenz_schreiben('tor_ausgang.json', tor_ausgang_kodiert(
        tor_ausgang(tor_vorlagen())))


if __name__ == '__main__':
    if sys.argv[1:] != ['--schreiben']:
        print(__doc__)
        sys.exit(2)
    alles_schreiben()

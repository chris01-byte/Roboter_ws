"""Lokalisierungswaechter am Knoten (Paket Wiederfinden, Stufe pruefen).

Commit 10 (W3): Mit continuous_pose_check:=true nimmt der Waechter die
laufende Lagepruefung des Lokalisierers als zusaetzliche Freigabebedingung.
Zwei widerlegte Proben in Folge sind ein Verlust; die Freigabe bleibt weg,
bis ein neuer Suchauftrag beginnt (Entscheidung 3.2). "Nicht pruefbar"
entzieht nur nach der Frist und ist nie ein Verlust (Entscheidung 3.12 a).
Die Bedingung kann eine Freigabe nur entziehen oder verweigern, nie
erteilen; jeder heutige Grund geht vor. Ohne Schalter bleibt alles wie heute
(Referenzen aus Commit 1).

Commit 11: Mit unbidden_motion_watch:=true laeuft "Bewegung ohne Befehl"
nur als Schatten (Entscheidung 3.5): Status und Ende der Epoche der
Stetigkeit, die Freigabe beruehrt das nie.

Commit 16 (W2): Die Ruecksetzroutine des Kartenwechsels steht als
_restart_global_initialization fuer sich; der Kartenwechsel setzt vorher
und nachher dieselben Felder mit denselben Texten (Referenz aus Commit 1).

Commit 17 (W4b): Mit auto_relocalization:=true sucht der Waechter nach
einem Verlust im Stand neu (relocalization_policy, Vollscan-Auftrag wie
beim Start), nie mit Fahrbefehlen. Eine Stelle, an der die Suche nicht
moeglich ist, heisst "hier kann ich nicht suchen" (3.11); eine Suche, die
an Dingen dicht vor dem Laser scheitert, meldet nicht "verloren", solange
nichts fuer ein Versetzen spricht (3.12 a); nach dem Verlust wird die
lokale Kostenkarte ueber den Nav2-Dienst geleert (3.12 b, Dienst als
Attrappe).

Commit 21 (Zusatz bewegung_scharf): Mit unbidden_motion_loss:=true entzieht
Bewegung ohne Befehl die Freigabe sofort im Callback (Verlust der Art
unbidden, Phase lost, Grund "Amadeus wurde ohne Fahrbefehl bewegt"); mit
Stufe suchen folgt die neue Suche nach Stillstand. Befohlene Bewegung und der
Nachlauf unter unbidden_quiet_s loesen nie aus; ohne frischen Ausgang des
Fahrtors zaehlt jede Bewegung. Ohne den Zusatz bleiben Status und Verhalten
wie vorher. Gerades Schieben ohne Drehung sieht die Odometrie nicht (K-6k).

Commit 27 (W4c): Mit allow_look_around:=true (verlangt auto_relocalization)
oeffnet der Waechter zwischen zwei Suchauftraegen Umsehen-Fenster: Nummer auf
/localization/look_around_window (UInt32, je Takt, 0 = keins), nur in Phase
looking_around, nie vor der ersten Freigabe, nur bei frischem Status des
Umsehen-Knotens (/localization/look_around_json). declined oder aborted
sperren weiteres Umsehen in diesem Verlust; hoechstens 3 Schritte und 4
gescheiterte Auftraege je Verlust. Die eigene Drehung (Ausgang des Fahrtors
ungleich null) loest weder den Schatten noch bewegung_scharf aus. Der
Waechter sendet nie Fahrbefehle; ohne Schalter Status, Parameter und Themen
wie vorher.

Echte Knoten nur lokal und in einer eigenen Testdomaene; sie werden nicht
gedreht (kein spin). Zeit und ROS-Uhr sind gespielt, TF liegt im Puffer des
Knotens. Alle Daten sind erfunden.
"""

from contextlib import contextmanager
import json
import math
from pathlib import Path
import random
import re
import sys
from types import SimpleNamespace
from unittest import mock

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import referenz_werkzeug as R  # noqa: E402
from robot_navigation import localization_guard as module  # noqa: E402
from robot_navigation import relocalization_policy as policy  # noqa: E402
from robot_navigation.localization_contract import (  # noqa: E402
    CONTINUITY_EPOCH_TOPIC,
    POSE_CHECK_BRIDGE_DISTANCE_M,
    POSE_CHECK_CONFIRM_COUNT,
    POSE_CHECK_REFUTED_COUNT,
    POSE_CHECK_TIMEOUT_S,
)

PAKET = Path(__file__).resolve().parents[1]
QUELLE = PAKET / 'robot_navigation' / 'localization_guard.py'
SCHALTER = ('continuous_pose_check:=true',)
SCHATTEN = SCHALTER + ('unbidden_motion_watch:=true',)
# Stufe beobachten: Der Waechter laeuft wie mit aus (nur der Lokalisierer
# bekommt seinen Schalter); hier mit ausdruecklich gesetzten false.
BEOBACHTEN = ('continuous_pose_check:=false', 'unbidden_motion_watch:=false')
NEUE_PARAMETER = {
    'continuous_pose_check': {'typ': 'BOOL', 'wert': True, 'read_only': False},
    'pose_check_status_topic': {
        'typ': 'STRING', 'wert': '/localization/pose_check_json',
        'read_only': False},
    'pose_check_timeout_s': {'typ': 'DOUBLE', 'wert': 2.0, 'read_only': False},
    'pose_check_refuted_count': {
        'typ': 'INTEGER', 'wert': 2, 'read_only': False},
    'pose_check_confirm_count': {
        'typ': 'INTEGER', 'wert': 2, 'read_only': False},
    'pose_check_bridge_distance_m': {
        'typ': 'DOUBLE', 'wert': 0.3, 'read_only': False},
    'odom_topic': {'typ': 'STRING', 'wert': '/odom', 'read_only': False},
    'odom_timeout_s': {'typ': 'DOUBLE', 'wert': 0.5, 'read_only': False},
    'continuity_topic': {
        'typ': 'STRING', 'wert': '/localization/continuity_epoch',
        'read_only': False},
    'unbidden_motion_watch': {'typ': 'BOOL', 'wert': False, 'read_only': False},
    'auto_relocalization': {'typ': 'BOOL', 'wert': False, 'read_only': False},
    'unbidden_motion_loss': {'typ': 'BOOL', 'wert': False, 'read_only': False},
    'allow_look_around': {'typ': 'BOOL', 'wert': False, 'read_only': False},
    'several_views': {'typ': 'BOOL', 'wert': False, 'read_only': False},
}
SCHATTEN_PARAMETER = {
    'unbidden_motion_watch': {'typ': 'BOOL', 'wert': True, 'read_only': False},
    'gate_output_topic': {
        'typ': 'STRING', 'wert': '/cmd_vel_nav', 'read_only': False},
    'unbidden_motion_m': {'typ': 'DOUBLE', 'wert': 0.02, 'read_only': False},
    'unbidden_motion_rad': {'typ': 'DOUBLE', 'wert': 0.05, 'read_only': False},
    'standstill_linear_mps': {
        'typ': 'DOUBLE', 'wert': 0.005, 'read_only': False},
    'standstill_angular_radps': {
        'typ': 'DOUBLE', 'wert': 0.01, 'read_only': False},
    'unbidden_quiet_s': {'typ': 'DOUBLE', 'wert': 2.0, 'read_only': False},
}
STATUS_QOS = {'depth': 1, 'durability': 'TRANSIENT_LOCAL', 'history': 'KEEP_LAST',
              'reliability': 'RELIABLE'}
ODOM_QOS = {'depth': 20, 'durability': 'VOLATILE', 'history': 'KEEP_LAST',
            'reliability': 'RELIABLE'}
TOR_QOS = {'depth': 10, 'durability': 'VOLATILE', 'history': 'KEEP_LAST',
           'reliability': 'RELIABLE'}
KENNUNG_QOS = {'depth': 1, 'durability': 'VOLATILE', 'history': 'KEEP_LAST',
               'reliability': 'RELIABLE'}
PFAD = {'confirmed': 'direct', 'supported': 'supported', 'occluded': 'none',
        'refuted': 'none'}
VERLOREN = 'Laser passt nicht mehr zur Karte: Standort verloren'
VERALTET = 'Laufende Lagepruefung fehlt oder ist veraltet'
VERDECKT = 'Standort nicht pruefbar: Sicht verdeckt'
KENNUNG_RE = re.compile(r'[0-9a-f]{32}')


def referenz_waechter():
    return R.referenz_lesen('knoten_schnittstellen.json')[
        'localization_guard/vorgabe']


def _stempel(stamp_ns):
    return {'sec': stamp_ns // 1_000_000_000, 'nanosec': stamp_ns % 1_000_000_000}


class Zukunft:
    """Wie rclpy.task.Future, soweit der Waechter sie nutzt."""

    def __init__(self):
        self._rueckrufe = []
        self._ergebnis = None
        self._fehler = None
        self._abgebrochen = False
        self._fertig = False

    def add_done_callback(self, rueckruf):
        self._rueckrufe.append(rueckruf)
        if self._fertig:
            rueckruf(self)

    def cancelled(self):
        return self._abgebrochen

    def result(self):
        if self._fehler is not None:
            raise self._fehler
        return self._ergebnis

    def fertig(self, *, ergebnis=None, fehler=None, abgebrochen=False):
        self._ergebnis, self._fehler = ergebnis, fehler
        self._abgebrochen, self._fertig = abgebrochen, True
        for rueckruf in self._rueckrufe:
            rueckruf(self)


class KostenkarteAttrappe:
    """Dienstnutzer fuer ClearEntireCostmap; schreibt jeden Aufruf mit."""

    def __init__(self, ereignisse):
        self.ereignisse = ereignisse
        self.bereit = True
        self.fehler = None
        self.anfragen = []

    def service_is_ready(self):
        return self.bereit

    def call_async(self, anfrage):
        if self.fehler is not None:
            raise self.fehler
        zukunft = Zukunft()
        self.anfragen.append((anfrage, zukunft))
        self.ereignisse.append(('kostenkarte', len(self.anfragen)))
        return zukunft


# ---------------------------------------------------------------------------
# Spielstand am echten Waechter (wie die Referenz aus Commit 1)
# ---------------------------------------------------------------------------
class Lauf:
    """Echter Waechter in festen Schritten; Sender durch Rekorder ersetzt."""

    def __init__(self, guard, zeit):
        from std_msgs.msg import String
        self.String = String
        self.guard = guard
        self.zeit = zeit
        self.uhr = R.SpielRosUhr(zeit)
        self.ready = []          # jedes gesendete ready, auch aus Callbacks
        self.status = []
        self.kennungen = []      # jede Nachricht auf continuity_epoch
        self.log = R.LogRecorder()
        self.sequenz = 0
        self.amcl_stempel = None  # Stempel der zuletzt gesendeten AMCL-Pose
        self.odom_xy = (0.0, 0.0)
        self.odom_v = 0.0
        self.odom_yaw = 0.0
        self.odom_w = 0.0
        self.tor_befehl = (0.0, 0.0)   # Ausgang des Fahrtors; None: keiner
        self.map_odom = (0.0, 0.0, 0.0)
        self.amcl_sender = 1
        self.ereignisse = []     # Reihenfolge: ready und Kostenkarte
        self.kostenkarte = None

        def ready_senden(message):
            self.ready.append(bool(message.data))
            self.ereignisse.append(('ready', bool(message.data)))

        guard._ready_publisher = SimpleNamespace(publish=ready_senden)
        if getattr(guard, '_auto_relocalization', False):
            self.kostenkarte = KostenkarteAttrappe(self.ereignisse)
            guard._costmap_client = self.kostenkarte
        guard._status_publisher = SimpleNamespace(
            publish=lambda message: self.status.append(json.loads(message.data)))
        if guard._continuous_pose_check:
            guard._continuity_publisher = SimpleNamespace(
                publish=lambda message: self.kennungen.append(message.data))
        guard.get_clock = lambda: self.uhr
        guard.get_logger = lambda: self.log
        guard.count_publishers = lambda topic: self.amcl_sender

    @property
    def mit_schalter(self):
        return self.guard._continuous_pose_check

    def eingaben(self, *, karte=R.KARTE_A, scan=True, vollscan=True,
                 pose=(1.1, 2.05, 0.32), stddev=0.05, map_odom=True, odom=True):
        guard, String = self.guard, self.String
        if self.tor_befehl is not None:
            self.tor(*self.tor_befehl)
        guard._on_map_status(String(data=R.karten_status(karte)))
        guard._on_semantic_status(String(data=R.semantik_status(karte)))
        if scan:
            guard._on_scan(R._laser_scan())
        if vollscan and guard._global_initialization_id is not None:
            guard._on_global_scan_status(String(data=R.vollscan_status_angenommen(
                guard._global_fingerprint, guard._global_generation,
                guard._global_initialization_id)))
        if pose is not None:
            message = R.amcl_pose(*pose, stddev_m=stddev)
            stamp = self.uhr.nanoseconds()
            message.header.stamp.sec = stamp // 1_000_000_000
            message.header.stamp.nanosec = stamp % 1_000_000_000
            guard._on_pose(message)
            self.amcl_stempel = stamp
        if map_odom:
            # AMCL datiert map->odom um transform_tolerance (1,0 s) voraus.
            guard._tf_buffer.set_transform(R.tf_nachricht(
                'map', 'odom', *self.map_odom, self.uhr.nanoseconds(1.0)), 'test')
        if odom:
            self.odometrie()

    def tor(self, linear_x=0.0, angular_z=0.0):
        """Eine Nachricht vom Ausgang des Fahrtors (nur mit Schatten)."""
        if getattr(self.guard, '_unbidden_motion_watch', False):
            self.guard._on_gate_output(R._twist(linear_x, angular_z))

    def odometrie(self, *, x=None, y=None, v=None, yaw=None, w=None):
        import math
        from nav_msgs.msg import Odometry
        if x is not None:
            self.odom_xy = (x, self.odom_xy[1] if y is None else y)
        if v is not None:
            self.odom_v = v
        if yaw is not None:
            self.odom_yaw = yaw
        if w is not None:
            self.odom_w = w
        if not self.mit_schalter:
            return
        message = Odometry()
        message.header.frame_id = 'odom'
        message.pose.pose.position.x = float(self.odom_xy[0])
        message.pose.pose.position.y = float(self.odom_xy[1])
        message.pose.pose.orientation.z = math.sin(self.odom_yaw / 2.0)
        message.pose.pose.orientation.w = math.cos(self.odom_yaw / 2.0)
        message.twist.twist.linear.x = float(self.odom_v)
        message.twist.twist.angular.z = float(self.odom_w)
        self.guard._on_odom(message)

    def probe(self, verdict='confirmed', *, amcl_stempel=None, payload=None,
              **extra):
        """Eine Probe wie global_scan_localizer._pose_check_payload."""
        if not self.mit_schalter:
            return
        guard = self.guard
        self.sequenz += 1
        stamp = self.amcl_stempel if amcl_stempel is None else amcl_stempel
        if payload is None:
            payload = {
                'schema_version': 1, 'ok': True, 'sequence': self.sequenz,
                'map_fingerprint': guard._global_fingerprint,
                'global_initialization_generation': guard._global_generation,
                'global_initialization_id': guard._global_initialization_id,
                'verdict': verdict,
                'amcl_pose_stamp': _stempel(stamp),
                'map_to_odom_stamp': _stempel(self.uhr.nanoseconds(1.0)),
                'scan_stamp': _stempel(self.uhr.nanoseconds(-0.1)),
                'path': PFAD.get(verdict), 'reason': '',
                'valid_scan_points': 1752, 'rays': 720,
                'score_at_pose': 0.95, 'endpoint_within_0_15_m_ratio': 0.97,
                'hits': 698, 'occluded': 20, 'contradicting': 2,
                'supported_ratio': 0.99, 'informative_points': 1700.0,
                'compute_ms': 5.0, 'time': 0.0,
            }
            if verdict == 'skipped':
                payload = {
                    'schema_version': 1, 'ok': False, 'sequence': self.sequenz,
                    'map_fingerprint': guard._global_fingerprint,
                    'global_initialization_generation': guard._global_generation,
                    'global_initialization_id': guard._global_initialization_id,
                    'verdict': 'skipped',
                    'reason': 'odom->base_link zum Scanstempel fehlt'}
            payload.update(extra)
        text = payload if isinstance(payload, str) else json.dumps(payload)
        guard._on_pose_check(self.String(data=text))

    def takt(self):
        self.guard._tick()
        return self.status[-1]

    def schritt(self, dt=0.2, *, probe=None, **eingaben):
        """Zeit vor, Eingaenge, wahlweise eine Probe, dann ein Takt."""
        self.zeit.now += dt
        self.eingaben(**eingaben)
        if probe:
            self.probe(probe)
        return self.takt()

    def bis_abgeschlossen(self):
        """Suchauftrag starten und vom Treffer bestaetigen lassen."""
        self.schritt()
        assert self.guard._global_state == 'scan_matching'
        self.schritt()
        assert self.guard._global_state == 'completed'

    def bis_bereit(self, *, probe='confirmed', schritte=25):
        self.bis_abgeschlossen()
        for _ in range(schritte):
            if self.schritt(probe=probe)['ready']:
                return self.status[-1]
        raise AssertionError('nicht freigegeben: ' + repr(self.status[-1]['reasons']))

    def logzeilen(self):
        return [text for _, text in self.log.lines]

    def erschoepft(self, *, score=0.91, quote=0.93, versuch=5,
                   ergebnis_versuch=5):
        """Status des Lokalisierers: Auftrag ohne eindeutigen Treffer."""
        guard = self.guard
        guard._on_global_scan_status(self.String(data=json.dumps({
            'schema_version': 1, 'ok': False, 'state': 'rejected',
            'reason': 'Kein eindeutiger Treffer nach 5 Versuchen',
            'attempt': versuch, 'consistent_matches': 0,
            'map_fingerprint': guard._global_fingerprint,
            'global_initialization_generation': guard._global_generation,
            'global_initialization_id': guard._global_initialization_id,
            'score': score, 'endpoint_within_0_15_m_ratio': quote,
            'score_ratio': 1.05, 'exhausted': True,
            'result_attempt': ergebnis_versuch})))

    def bis(self, bedingung, *, schritte=200, **eingaben):
        for _ in range(schritte):
            status = self.schritt(**eingaben)
            if bedingung(status):
                return status
        raise AssertionError('Bedingung nicht erreicht: ' + repr(
            {k: self.status[-1].get(k) for k in ('phase', 'reasons')}))


@contextmanager
def waechter(parameter=SCHALTER):
    zeit = R.SpielZeit(500.0)
    with R.EchterKnoten('localization_guard', parameter) as guard, \
            mock.patch.object(module, 'time', zeit), \
            mock.patch.object(module, 'uuid', R.FesteUuid()):
        yield Lauf(guard, zeit)


# ---------------------------------------------------------------------------
# Schnittstelle und Vorgaben
# ---------------------------------------------------------------------------
def test_ohne_schalter_wie_heute_nur_der_schalter_neu():
    with R.EchterKnoten('localization_guard') as node:
        ist = R.knoten_schnittstelle(node)
        assert node._continuous_pose_check is False
        assert not hasattr(node, '_pose_check_hold')
    assert R.NEUE_SCHALTER_AUS['localization_guard'] == {
        'continuous_pose_check': False, 'unbidden_motion_watch': False,
        'auto_relocalization': False, 'unbidden_motion_loss': False,
        'allow_look_around': False}
    assert R.schnittstelle_vergleichen(
        ist, referenz_waechter(), R.NEUE_SCHALTER_AUS['localization_guard']) == []
    themen = {entry['thema'] for entry in ist['empfaenger'] + ist['sender']}
    for thema in ('/localization/pose_check_json', '/odom', '/cmd_vel_nav',
                  CONTINUITY_EPOCH_TOPIC):
        assert thema not in themen


def test_mit_schalter_genau_die_neuen_themen_und_parameter():
    with R.EchterKnoten('localization_guard', SCHALTER) as node:
        ist = R.knoten_schnittstelle(node)
    soll = referenz_waechter()
    assert ist['parameter'] == {**soll['parameter'], **NEUE_PARAMETER}
    assert all(e in ist['sender'] for e in soll['sender'])
    assert all(e in ist['empfaenger'] for e in soll['empfaenger'])
    neu_sender = [e for e in ist['sender'] if e not in soll['sender']]
    neu_empfaenger = [e for e in ist['empfaenger'] if e not in soll['empfaenger']]
    assert neu_sender == [{
        'thema': CONTINUITY_EPOCH_TOPIC, 'typ': 'std_msgs/String',
        'qos': KENNUNG_QOS}]
    assert sorted(neu_empfaenger, key=lambda e: e['thema']) == [
        {'thema': '/localization/pose_check_json', 'typ': 'std_msgs/String',
         'qos': STATUS_QOS},
        {'thema': '/odom', 'typ': 'nav_msgs/Odometry', 'qos': ODOM_QOS},
    ]
    assert ist['timer_s'] == soll['timer_s']
    assert ist['dienste'] == soll['dienste'] == []
    assert ist['kunden'] == soll['kunden'] == []


@pytest.mark.parametrize('parameter', [SCHALTER, SCHATTEN],
                         ids=['pruefen', 'mit_schatten'])
def test_waechter_sendet_nie_fahrbefehle_und_ruft_keinen_dienst(parameter):
    quelle = QUELLE.read_text(encoding='utf-8')
    # Twist nur zum Lesen des Fahrtor-Ausgangs (Schatten), nie als Sender.
    # UInt32: Nummer des Umsehen-Fensters (nur mit allow_look_around,
    # Commit 27), kein Fahrbefehl.
    assert re.findall(r'create_publisher\(\s*(\w+)', quelle) == [
        'Bool', 'String', 'UInt32', 'String']
    assert '/reinitialize_global_localization' not in quelle
    # Einziger Dienstnutzer: die lokale Kostenkarte leeren, nur mit Stufe
    # suchen (Commit 17); in Stufe pruefen kein Dienst.
    assert re.findall(r'create_client\(\s*(\w+)', quelle) == [
        'ClearEntireCostmap']
    with R.EchterKnoten('localization_guard', parameter) as node:
        ist = R.knoten_schnittstelle(node)
    assert not any('cmd_vel' in entry['thema'] for entry in ist['sender'])
    assert {entry['typ'] for entry in ist['sender']} == {
        'std_msgs/Bool', 'std_msgs/String'}
    assert ist['dienste'] == [] and ist['kunden'] == []


def test_vorgaben_folgen_aus_den_grenzen_des_starts():
    waechter = {name: eintrag['wert']
                for name, eintrag in referenz_waechter()['parameter'].items()}
    tor = {name: eintrag['wert'] for name, eintrag in R.referenz_lesen(
        'knoten_schnittstellen.json')['cmd_vel_mission_gate/vorgabe'][
            'parameter'].items()}
    neu = {name: eintrag['wert'] for name, eintrag in NEUE_PARAMETER.items()}
    # Gleich den Konstanten des Vertrags (dort gegen die Grenzen des Starts
    # und das Hoechsttempo geprueft).
    assert neu['pose_check_timeout_s'] == POSE_CHECK_TIMEOUT_S
    assert neu['pose_check_refuted_count'] == POSE_CHECK_REFUTED_COUNT
    assert neu['pose_check_confirm_count'] == POSE_CHECK_CONFIRM_COUNT
    assert neu['pose_check_bridge_distance_m'] == POSE_CHECK_BRIDGE_DISTANCE_M
    assert neu['continuity_topic'] == CONTINUITY_EPOCH_TOPIC
    assert neu['pose_check_bridge_distance_m'] == (
        waechter['global_scan_maximum_seed_error_m'])
    assert neu['pose_check_timeout_s'] == waechter['global_scan_match_timeout_s']
    assert neu['odom_timeout_s'] == tor['localization_search_odom_timeout_s']
    nav2 = yaml.safe_load(
        (PAKET / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8'))
    hoechsttempo = nav2['velocity_smoother']['ros__parameters']['max_velocity'][0]
    assert neu['pose_check_timeout_s'] * hoechsttempo <= (
        waechter['global_scan_maximum_seed_error_m'])
    # Statusthema des Lokalisierers (dessen Vorgabe mit Schalter).
    lokalisierer = (PAKET / 'robot_navigation' / 'global_scan_localizer.py'
                    ).read_text(encoding='utf-8')
    assert ("'pose_check_status_topic', '/localization/pose_check_json'"
            in lokalisierer)


@pytest.mark.parametrize('parameter', [
    'pose_check_bridge_distance_m:=0.31',     # mehr als die Toleranz des Starts
    'pose_check_bridge_distance_m:=0.0',
    'pose_check_timeout_s:=0.0',
    'pose_check_refuted_count:=0',
    'pose_check_confirm_count:=0',
    'odom_timeout_s:=-1.0',
    "continuity_topic:=' '",
])
def test_ungueltige_werte_starten_den_waechter_nicht(parameter):
    with pytest.raises(ValueError):
        with R.EchterKnoten('localization_guard', SCHALTER + (parameter,)):
            pass


def test_bruecke_darf_der_toleranz_des_starts_folgen():
    with R.EchterKnoten('localization_guard', SCHALTER + (
            'global_scan_maximum_seed_error_m:=0.2',
            'pose_check_bridge_distance_m:=0.2')) as node:
        assert node._pose_check_bridge == pytest.approx(0.2)


# ---------------------------------------------------------------------------
# Aus bleibt wie heute
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('parameter', [(), BEOBACHTEN],
                         ids=['aus', 'beobachten'])
def test_referenz_des_waechter_ablaufs_mit_aus_und_beobachten(parameter):
    soll = R.referenz_lesen('waechter_ablauf.json')
    with R.EchterKnoten('localization_guard', parameter) as guard:
        schritte = R.waechter_ablauf(guard)
    assert [s['schritt'] for s in schritte] == [
        s['schritt'] for s in soll['schritte']]
    for heute, jetzt in zip(soll['schritte'], schritte):
        assert jetzt == heute, heute['schritt']
    keys = set()
    for schritt in schritte:
        keys |= R.schluessel_pfade(schritt['status'])
    assert sorted(keys) == soll['status_schluessel']


# ---------------------------------------------------------------------------
# Commit 16 (W2): Ruecksetzroutine herausgeloest, ohne Verhaltensaenderung
# ---------------------------------------------------------------------------
KARTENWECHSEL_LOG = (
    'Kartenfingerabdruck geaendert: globale AMCL-Initialisierung wird '
    'fail-closed wiederholt.')


@pytest.mark.parametrize('parameter', [(), BEOBACHTEN, SCHALTER, SCHATTEN],
                         ids=['aus', 'beobachten', 'pruefen', 'mit_schatten'])
def test_w2_kartenwechsel_vor_und_nach_dem_umbau_gleich(parameter):
    """Felder, ready und Logzeile im Callback wie in der Referenz (Commit 1)."""
    heute = [s for s in R.referenz_lesen('waechter_ablauf.json')['schritte']
             if s['schritt'] == 'kartenwechsel']
    with R.EchterKnoten('localization_guard', parameter) as guard:
        jetzt = [s for s in R.waechter_ablauf(guard)
                 if s['schritt'] == 'kartenwechsel']
    assert len(heute) == len(jetzt) == 1
    for key in ('ready_im_callback', 'log_im_callback', 'felder_nach_callback'):
        assert jetzt[0][key] == heute[0][key], key
    assert heute[0]['ready_im_callback'] == [False]
    assert heute[0]['log_im_callback'] == [['warn', KARTENWECHSEL_LOG]]
    felder = heute[0]['felder_nach_callback']
    assert felder['_global_state'] == 'waiting'
    assert felder['_global_scan_error'] == (
        'Kartenwechsel verlangt neuen Vollscan-Abgleich')
    assert felder['_pose_error'] == felder['_tf_error'] == (
        'Kartenwechsel verlangt eine neue Vollscan-Startpose')


def test_w2_kartenwechsel_ruft_die_eine_ruecksetzroutine_mit_den_heutigen_texten():
    import inspect
    rumpf = inspect.getsource(
        module.LocalizationGuard._reset_global_initialization_for_binding_change)
    # Der Kartenwechsel prueft nur noch den Fingerabdruck; die Felder setzt
    # allein die Ruecksetzroutine.
    assert 'self._restart_global_initialization(' in rumpf
    for feld in R.KARTENWECHSEL_FELDER:
        assert f'self.{feld} =' not in rumpf and f'self.{feld} +=' not in rumpf
    routine = inspect.getsource(
        module.LocalizationGuard._restart_global_initialization)
    for feld in R.KARTENWECHSEL_FELDER:
        assert f'self.{feld}' in routine, feld
    with waechter(()) as lauf:
        lauf.bis_bereit(probe=None)
        aufrufe = []
        original = lauf.guard._restart_global_initialization

        def mitschreiben(**kwargs):
            aufrufe.append(kwargs)
            original(**kwargs)

        lauf.guard._restart_global_initialization = mitschreiben
        lauf.eingaben()                         # gleiche Karte: kein Wechsel
        assert aufrufe == []
        lauf.ready.clear()
        lauf.eingaben(karte=R.KARTE_B)
    assert aufrufe == [{
        'scan_error': 'Kartenwechsel verlangt neuen Vollscan-Abgleich',
        'pose_error': 'Kartenwechsel verlangt eine neue Vollscan-Startpose',
        'tf_error': 'Kartenwechsel verlangt eine neue Vollscan-Startpose',
        'log': KARTENWECHSEL_LOG,
        'interruption': 'Kartenwechsel',
    }]
    assert lauf.ready == [False]                # sofort im Callback
    assert lauf.logzeilen().count(KARTENWECHSEL_LOG) == 1


# ---------------------------------------------------------------------------
# Stufe pruefen: Lagepruefung als Freigabebedingung
# ---------------------------------------------------------------------------
def test_ohne_probe_gesperrt_obwohl_heute_frei():
    with waechter(()) as heute:
        assert heute.bis_bereit(probe=None)['ready'] is True
    with waechter() as lauf:
        lauf.bis_abgeschlossen()
        for _ in range(25):
            status = lauf.schritt()
        assert status['ready'] is False
        assert status['reasons'] == [VERALTET]
        assert status['phase'] == 'unchecked'
        assert status['loss'] == {'kind': 'stale', 'reason': VERALTET}
        assert status['pose_check']['kind'] == 'stale'
        assert True not in lauf.ready


def test_zwei_bestaetigte_proben_in_folge_geben_frei_eine_nicht():
    with waechter() as lauf:
        lauf.bis_abgeschlossen()
        for _ in range(20):                     # heutige Bedingungen erfuellt
            lauf.schritt()
        lauf.probe('confirmed')
        status = lauf.schritt()
        assert status['ready'] is False
        assert status['pose_check']['kind'] == 'unchecked'
        assert 'erst 1-mal in Folge bestaetigt; 2 noetig' in status['reasons'][0]
        lauf.probe('confirmed')
        status = lauf.schritt()
        assert status['ready'] is True
        assert status['phase'] == 'localized'
        assert status['loss'] == {'kind': 'none', 'reason': None}
        assert status['pose_check']['kind'] == 'confirmed'
        assert 'Lokalisierung FREIGEGEBEN' in lauf.logzeilen()


def test_proben_vor_dem_bestaetigten_treffer_und_mit_aelterer_amcl_pose_zaehlen_nicht():
    with waechter() as lauf:
        lauf.schritt()                          # Suchauftrag laeuft
        lauf.probe('confirmed')
        assert 'Mindeststempel der AMCL-Pose fehlt' in (
            lauf.guard._pose_check_rejected)
        lauf.schritt()                          # Treffer bestaetigt
        bestaetigend = lauf.amcl_stempel
        assert lauf.guard._pose_check_minimum_stamp_ns == bestaetigend
        aelter = bestaetigend - 1
        for _ in range(25):
            lauf.zeit.now += 0.2
            lauf.eingaben()
            lauf.probe('confirmed', amcl_stempel=aelter)
            status = lauf.takt()
        assert status['ready'] is False
        assert status['pose_check']['confirmed_run'] == 0
        assert 'von vor dem bestaetigten Suchtreffer' in (
            status['pose_check']['rejected'])
        assert 'zuletzt verworfen' in status['reasons'][-1]
        # Die bestaetigende Pose selbst und juengere zaehlen.
        lauf.probe('confirmed', amcl_stempel=bestaetigend)
        lauf.probe('confirmed')
        assert lauf.schritt()['ready'] is True


@pytest.mark.parametrize('aenderung', [
    {'global_initialization_generation': 99},
    {'global_initialization_id': 'f' * 32},
    {'map_fingerprint': 'c' * 64},
    {'path': 'window', 'verdict': 'refuted'},
    {'schema_version': 2},
    {'amcl_pose_stamp': None},
])
def test_ungebundene_oder_kaputte_proben_zaehlen_nicht(aenderung):
    with waechter() as lauf:
        lauf.bis_abgeschlossen()
        aenderung = dict(aenderung)
        urteil = aenderung.pop('verdict', 'confirmed')
        for _ in range(25):
            lauf.zeit.now += 0.2
            lauf.eingaben()
            lauf.probe(urteil, **aenderung)
            status = lauf.takt()
        assert status['ready'] is False
        assert status['pose_check']['rejected']
        assert lauf.guard._pose_check_hold.latest is None


def test_zwei_widerlegte_proben_sperren_sofort_im_callback_und_bleibend():
    with waechter() as lauf:
        lauf.bis_bereit()
        lauf.ready.clear()
        lauf.probe('refuted')
        assert lauf.ready == []                 # eine Widerlegung sperrt nicht
        assert lauf.schritt()['ready'] is True
        lauf.ready.clear()
        lauf.probe('refuted')
        assert lauf.ready == [False]            # im Callback, vor dem Takt
        assert lauf.guard._last_ready is False
        assert f'Lokalisierung GESPERRT: {VERLOREN}' in lauf.logzeilen()
        assert f'{module.POSE_CHECK_LOST_LOG}: {VERLOREN}' in lauf.logzeilen()
        status = lauf.takt()
        assert status['ready'] is False
        assert status['phase'] == 'lost'
        assert status['loss'] == {'kind': 'refuted', 'reason': VERLOREN}
        assert VERLOREN in status['reasons']
        # Entscheidung 3.2: beliebig viele Bestaetigungen geben nicht frei.
        for _ in range(30):
            status = lauf.schritt(probe='confirmed')
            assert status['ready'] is False
            assert status['phase'] == 'lost'
        assert True not in lauf.ready
        assert lauf.logzeilen().count(f'Lokalisierung GESPERRT: {VERLOREN}') == 1


def test_widerlegt_verdeckt_widerlegt_ist_verlust_ausgesetzt_zaehlt_nicht():
    with waechter() as lauf:
        lauf.bis_bereit()
        lauf.ready.clear()
        lauf.probe('refuted')
        lauf.probe('occluded')
        lauf.probe('skipped')
        assert lauf.ready == []
        lauf.probe('refuted')
        assert lauf.ready == [False]
        assert lauf.takt()['phase'] == 'lost'


def test_verdeckt_entzieht_erst_nach_der_frist_und_ist_nie_verlust():
    with waechter() as lauf:
        lauf.bis_bereit()
        letzte_bestaetigung = lauf.zeit.now
        while lauf.zeit.now - letzte_bestaetigung < POSE_CHECK_TIMEOUT_S - 0.25:
            assert lauf.schritt(probe='occluded')['ready'] is True
        for _ in range(3):
            status = lauf.schritt(probe='occluded')
        assert status['ready'] is False
        assert status['reasons'] == [VERDECKT]
        assert status['phase'] == 'occluded'
        assert status['loss'] == {'kind': 'occluded', 'reason': VERDECKT}
        for _ in range(50):                     # zehn Sekunden verdeckt
            status = lauf.schritt(probe='occluded')
            assert status['phase'] == 'occluded'
        assert lauf.guard._pose_check_hold.lost is False
        assert lauf.schritt(probe='confirmed')['ready'] is False
        assert lauf.schritt(probe='confirmed')['ready'] is True


def test_fehlende_proben_sperren_nach_der_frist_mit_grund():
    with waechter() as lauf:
        lauf.bis_bereit()
        start = lauf.zeit.now
        while lauf.zeit.now - start < POSE_CHECK_TIMEOUT_S - 0.25:
            assert lauf.schritt(probe='skipped')['ready'] is True
        for _ in range(3):
            status = lauf.schritt(probe='skipped')
        assert status['ready'] is False
        assert status['reasons'] == [
            f'{VERALTET} (zuletzt ausgesetzt: odom->base_link zum Scanstempel '
            'fehlt)']
        assert status['loss']['kind'] == 'stale'
        assert status['phase'] == 'unchecked'
        assert lauf.guard._pose_check_hold.lost is False
        lauf.schritt(probe='confirmed')
        assert lauf.schritt(probe='confirmed')['ready'] is True


def test_gestuetzt_ueberbrueckt_hoechstens_die_toleranz_des_starts():
    with waechter() as lauf:
        lauf.bis_bereit()
        # Im Stand haelt "gestuetzt" (vor einer Sperre wartet Amadeus).
        for _ in range(30):
            status = lauf.schritt(probe='supported')
            assert status['ready'] is True
        assert status['pose_check']['kind'] == 'supported'
        assert status['pose_check']['distance_since_confirmed_m'] == 0.0
        # Fahrt mit nur gestuetzter Lage: 0,04 m je Takt.
        x = 0.0
        for _ in range(7):                      # 0,28 m
            x += 0.04
            lauf.odometrie(x=x, v=0.2)
            assert lauf.schritt(probe='supported')['ready'] is True
        x += 0.04                               # 0,32 m > 0,30 m
        lauf.odometrie(x=x, v=0.2)
        lauf.ready.clear()
        lauf.probe('supported')
        assert lauf.ready == [False]            # im Callback
        status = lauf.takt()
        assert status['phase'] == 'lost'
        assert status['loss']['kind'] == 'unconfirmed'
        assert 'nicht mehr streng bestaetigt: Neues im Blick' in (
            status['loss']['reason'])
        assert lauf.schritt(probe='confirmed')['ready'] is False


def test_gestuetzt_verloren_sagt_nicht_verloren_widerlegt_schon():
    """Gegenpruefung W2 (Stufe pruefen): Der Verlust "unconfirmed" (Neues im
    Blick, Lage nicht widerlegt) sperrt bleibend wie ein widerlegter, aber
    weder Logzeile noch Ende der Stetigkeit sagen "verloren"
    (Entscheidung 3.12 a). Die Phase bleibt lost (Entwurf Abschnitt 3: zu
    lange nicht streng bestaetigt; nur ein Neustart gibt frei)."""
    with waechter() as lauf:
        lauf.bis_bereit()
        lauf.probe('confirmed')
        x = 0.0
        while not lauf.guard._pose_check_hold.lost:
            x += 0.04
            lauf.odometrie(x=x, v=0.2)
            lauf.schritt(probe='supported')
        status = lauf.takt()
        assert (status['ready'], status['phase']) == (False, 'lost')
        assert status['loss']['kind'] == 'unconfirmed'
        assert (
            f'{module.POSE_CHECK_UNCONFIRMED_LOG}: {GESTUETZT_VERLOREN}'
            in lauf.logzeilen())
        assert not any('verloren' in zeile for zeile in lauf.logzeilen())
        for _ in range(10):                     # bleibend wie heute
            assert lauf.schritt(probe='confirmed')['ready'] is False
    with waechter() as lauf:                    # widerlegt: wie bisher
        lauf.bis_bereit()
        lauf.probe('refuted')
        lauf.probe('refuted')
        assert f'{module.POSE_CHECK_LOST_LOG}: {VERLOREN}' in lauf.logzeilen()
        assert not any(zeile.startswith(module.POSE_CHECK_UNCONFIRMED_LOG)
                       for zeile in lauf.logzeilen())


def test_gestuetzt_haelt_ohne_frische_odometrie_nicht_und_erwirbt_nie():
    with waechter() as lauf:
        lauf.bis_bereit()
        for _ in range(15):                     # Odometrie bleibt aus
            status = lauf.schritt(probe='supported', odom=False)
        assert status['ready'] is False
        assert status['pose_check']['kind'] == 'unchecked'
        assert status['reasons'] == [
            'Standort nur gestuetzt, noch nicht streng bestaetigt']
        assert lauf.guard._pose_check_hold.lost is False
        for _ in range(15):                     # Odometrie wieder da
            status = lauf.schritt(probe='supported')
            assert status['ready'] is False     # gestuetzt erwirbt nie


def test_odometrie_im_stand_summiert_kein_rauschen_nach_luecke_den_sprung():
    with waechter() as lauf:
        lauf.bis_bereit()
        guard = lauf.guard
        weg = guard._odom_path_m
        for index in range(50):                 # Zittern im Stand
            lauf.odometrie(x=0.001 * (index % 2), v=0.001)
            lauf.zeit.now += 0.02
        assert guard._odom_path_m == pytest.approx(weg)
        lauf.zeit.now += 1.0                    # Luecke ueber die Frist
        sprung = 0.25 - lauf.odom_xy[0]
        lauf.odometrie(x=0.25, v=0.0)
        assert guard._odom_path_m == pytest.approx(weg + sprung)


def test_haltegrund_geht_vor_und_die_pruefung_erteilt_nie_eine_freigabe():
    """Gleiche Eingaenge mit und ohne Schalter: nie frei, wo heute gesperrt."""

    def szenario(lauf, seed):
        zufall = random.Random(seed)
        ergebnis = []
        lauf.bis_abgeschlossen()
        for index in range(160):
            stoerung = {}
            if 40 <= index < 46:
                stoerung['scan'] = False         # Scan veraltet
            if 60 <= index < 62:
                stoerung['stddev'] = 0.35        # AMCL zu unsicher
            if index == 80:
                lauf.map_odom = (0.5, 0.0, 0.0)  # map->odom springt
            lauf.amcl_sender = 2 if 100 <= index < 102 else 1
            if index == 120:
                stoerung['karte'] = R.KARTE_B    # Kartenwechsel
            urteil = zufall.choices(
                ['confirmed', 'supported', 'occluded', 'refuted', 'skipped',
                 None], weights=[60, 8, 8, 3, 6, 15])[0]
            ergebnis.append(lauf.schritt(probe=urteil, **stoerung)['ready'])
        return ergebnis, list(lauf.ready)

    verschieden = 0
    for seed in range(6):
        with waechter(()) as heute:
            ohne, ohne_gesendet = szenario(heute, seed)
        with waechter() as lauf:
            mit, mit_gesendet = szenario(lauf, seed)
        assert len(mit) == len(ohne)
        for index, (jetzt, frueher) in enumerate(zip(mit, ohne)):
            assert not (jetzt and not frueher), (seed, index)
        assert any(mit) and any(ohne)
        verschieden += sum(1 for a, b in zip(mit, ohne) if a != b)
        # Auch aus Callbacks nie ein True, das es ohne Schalter nicht gab.
        assert mit_gesendet.count(True) <= ohne_gesendet.count(True)
    assert verschieden > 0


def test_kartenwechsel_beendet_den_verlust_und_verlangt_neue_bestaetigung():
    with waechter() as lauf:
        lauf.bis_bereit()
        lauf.probe('refuted')
        lauf.probe('refuted')
        assert lauf.takt()['phase'] == 'lost'
        status = lauf.schritt(karte=R.KARTE_B)
        assert lauf.guard._pose_check_hold.lost is False
        assert lauf.guard._pose_check_minimum_stamp_ns is None
        assert status['phase'] == 'start'
        assert status['loss']['kind'] == 'other'
        assert 'Kartenfingerabdruck geaendert: globale AMCL-Initialisierung ' \
            'wird fail-closed wiederholt.' in lauf.logzeilen()
        # Neuer Auftrag auf Karte B, neue Bestaetigung, zwei Proben.
        lauf.schritt(karte=R.KARTE_B)
        assert lauf.guard._global_state == 'completed'
        for _ in range(25):
            status = lauf.schritt(karte=R.KARTE_B, probe='confirmed')
            if status['ready']:
                break
        assert status['ready'] is True
        assert status['global_initialization_fingerprint'] == R.KARTE_B


def test_neue_bloecke_im_status_nur_mit_schalter():
    with waechter() as lauf:
        status = lauf.bis_bereit()
        assert {'phase', 'loss', 'pose_check', 'continuity'} <= set(status)
        assert set(status['pose_check']) >= {
            'kind', 'reason', 'verdict', 'age_seconds', 'confirmed_run',
            'refuted_run', 'distance_since_confirmed_m', 'rejected',
            'odom_fresh', 'timeout_s', 'bridge_distance_m'}
        assert status['pose_check']['timeout_s'] == POSE_CHECK_TIMEOUT_S
    with waechter(()) as heute:
        status = heute.bis_bereit(probe=None)
        assert not {'phase', 'loss', 'pose_check', 'continuity'} & set(status)


def test_phase_start_vor_dem_treffer():
    with waechter() as lauf:
        status = lauf.schritt()
        assert status['phase'] == 'start'
        assert status['loss']['kind'] == 'other'
        assert status['pose_check']['kind'] is None


# ---------------------------------------------------------------------------
# Stetigkeit (Entwurf 2.13)
# ---------------------------------------------------------------------------
def test_kennung_nur_bei_freigabe_und_bestaetigter_lage():
    with waechter() as lauf:
        lauf.bis_bereit()
        assert set(lauf.kennungen) == {''}      # vor der Freigabe leer
        lauf.kennungen.clear()
        lauf.probe('confirmed')
        assert len(lauf.kennungen) == 1         # sofort bei Aenderung
        erste = lauf.kennungen[-1]
        assert KENNUNG_RE.fullmatch(erste)
        for urteil in ('confirmed', 'supported', 'confirmed'):
            status = lauf.schritt(probe=urteil)
            assert status['continuity']['epoch'] == erste
        assert lauf.kennungen[-1] == erste      # auch im Takt gesendet
        lauf.probe('occluded')                  # jede andere Probe beendet
        assert lauf.kennungen[-1] == ''
        lauf.schritt()
        lauf.probe('confirmed')
        zweite = lauf.kennungen[-1]
        assert KENNUNG_RE.fullmatch(zweite) and zweite != erste
        # Odometrie alt: Ende im Takt.
        lauf.zeit.now += 0.6
        lauf.eingaben(odom=False)
        lauf.takt()
        assert lauf.kennungen[-1] == ''
        lauf.schritt(probe='confirmed')
        dritte = lauf.kennungen[-1]
        assert dritte not in ('', erste, zweite)
        # Verlust beendet sie, danach keine mehr.
        lauf.probe('refuted')
        lauf.probe('refuted')
        assert lauf.kennungen[-1] == ''
        for _ in range(5):
            lauf.schritt(probe='confirmed')
        assert set(lauf.kennungen[-5:]) == {''}


def test_kennung_endet_mit_luecke_ausgesetzter_probe_und_kartenwechsel():
    with waechter() as lauf:
        lauf.bis_bereit()
        lauf.probe('confirmed')
        assert lauf.kennungen[-1]
        lauf.probe('skipped')
        assert lauf.kennungen[-1] == ''
        lauf.schritt(probe='confirmed')
        assert lauf.kennungen[-1]
        for _ in range(int(POSE_CHECK_TIMEOUT_S / 0.2) + 1):   # Luecke
            lauf.schritt()
        assert lauf.kennungen[-1] == ''
        lauf.schritt(probe='confirmed')
        lauf.schritt(probe='confirmed')
        assert lauf.kennungen[-1]
        lauf.schritt(karte=R.KARTE_B)
        assert lauf.kennungen[-1] == ''
        assert lauf.guard._continuity.ended_reason in (
            'Kartenwechsel', 'Freigabe fehlt')


# ---------------------------------------------------------------------------
# Commit 11: Bewegung ohne Befehl nur als Schatten (Entscheidung 3.5)
# ---------------------------------------------------------------------------
def test_schatten_genau_die_neuen_themen_und_parameter():
    with R.EchterKnoten('localization_guard', SCHALTER) as node:
        pruefen = R.knoten_schnittstelle(node)
        assert not hasattr(node, '_unbidden')
    with R.EchterKnoten('localization_guard', SCHATTEN) as node:
        ist = R.knoten_schnittstelle(node)
    soll = referenz_waechter()
    assert ist['parameter'] == {
        **soll['parameter'], **NEUE_PARAMETER, **SCHATTEN_PARAMETER}
    assert ist['sender'] == pruefen['sender']
    neu_empfaenger = [e for e in ist['empfaenger'] if e not in pruefen['empfaenger']]
    assert neu_empfaenger == [
        {'thema': '/cmd_vel_nav', 'typ': 'geometry_msgs/Twist', 'qos': TOR_QOS}]
    assert ist['timer_s'] == soll['timer_s']


def test_schatten_ohne_lagepruefung_startet_nicht():
    with pytest.raises(ValueError, match='verlangt continuous_pose_check'):
        with R.EchterKnoten('localization_guard', ('unbidden_motion_watch:=true',)):
            pass


@pytest.mark.parametrize('parameter', [
    'unbidden_motion_m:=0.0', 'unbidden_motion_rad:=-0.1',
    'unbidden_quiet_s:=0.0',
    'standstill_linear_mps:=0.0', 'standstill_angular_radps:=-1.0',
])
def test_schatten_ungueltige_werte_starten_den_waechter_nicht(parameter):
    with pytest.raises(ValueError):
        with R.EchterKnoten('localization_guard', SCHATTEN + (parameter,)):
            pass


def test_vorgaben_des_schattens_folgen_aus_amcl_odometrie_und_antrieb():
    neu = {name: eintrag['wert'] for name, eintrag in SCHATTEN_PARAMETER.items()}
    amcl = yaml.safe_load(
        (PAKET / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8')
    )['amcl']['ros__parameters']
    assert neu['unbidden_motion_m'] == amcl['update_min_d'] == policy.UNBIDDEN_MOTION_M
    assert neu['unbidden_motion_rad'] == amcl['update_min_a'] == (
        policy.UNBIDDEN_MOTION_RAD)
    assert neu['standstill_linear_mps'] == policy.STANDSTILL_LINEAR_MPS
    assert neu['standstill_angular_radps'] == policy.STANDSTILL_ANGULAR_RADPS
    assert neu['unbidden_quiet_s'] == policy.UNBIDDEN_QUIET_S >= 1.8
    # Ausgang des Fahrtors (dessen Vorgabe).
    tor = R.referenz_lesen('knoten_schnittstellen.json')[
        'cmd_vel_mission_gate/vorgabe']['parameter']
    assert neu['gate_output_topic'] == tor['output_topic']['wert']


def _drehen_von_hand(lauf, schritte, *, dyaw=0.02, dt=0.05):
    """Gier aendert sich mit stehenden Raedern (Kreisel), ohne Fahrbefehl."""
    for _ in range(schritte):
        lauf.zeit.now += dt
        lauf.odometrie(yaw=lauf.odom_yaw + dyaw, w=dyaw / dt, v=0.0)


def _stehen(lauf, sekunden):
    """Amadeus steht; Fahrtor (solange es sendet) und Odometrie melden weiter."""
    for _ in range(math.ceil(sekunden / 0.1)):
        lauf.zeit.now += 0.1
        if lauf.tor_befehl is not None:
            lauf.tor()
        lauf.odometrie(v=0.0, w=0.0)


def test_bewegung_ohne_befehl_nur_im_status_und_ende_der_kennung():
    with waechter(SCHATTEN) as lauf:
        lauf.bis_bereit()
        lauf.probe('confirmed')
        kennung = lauf.kennungen[-1]
        assert KENNUNG_RE.fullmatch(kennung)
        status = lauf.schritt(probe='confirmed')
        assert status['unbidden_motion']['triggers'] == 0
        assert status['unbidden_motion']['affects_release'] is False
        lauf.ready.clear()
        lauf.tor()                              # Ausgang frisch, null
        _drehen_von_hand(lauf, 3)               # 0,06 rad > 0,05 rad
        assert lauf.kennungen[-1] == ''         # sofort beendet
        assert lauf.ready == []                 # Freigabe unberuehrt
        assert lauf.guard._last_ready is True
        zeilen = [z for z in lauf.logzeilen()
                  if z.startswith(module.UNBIDDEN_SHADOW_LOG)]
        assert len(zeilen) == 1
        status = lauf.schritt(probe='confirmed')
        assert status['ready'] is True
        assert status['phase'] == 'localized'
        schatten = status['unbidden_motion']
        assert schatten['triggers'] == 1 and schatten['movements'] == 1
        assert schatten['last']['rotation_deg'] == pytest.approx(3.4377, abs=1e-3)
        assert schatten['last']['distance_m'] == 0.0
        assert status['continuity']['ended_reason'] == module.UNBIDDEN_INTERRUPTION
        # Die naechste Bestaetigung beginnt eine neue Epoche.
        neue = status['continuity']['epoch']
        assert KENNUNG_RE.fullmatch(neue) and neue != kennung


def test_mehrere_ausloesungen_einer_bewegung_eine_logzeile():
    with waechter(SCHATTEN) as lauf:
        lauf.bis_bereit()
        lauf.tor()
        _drehen_von_hand(lauf, 12)              # 0,24 rad: vier Ausloesungen
        status = lauf.takt()
        assert status['unbidden_motion']['triggers'] == 4
        assert status['unbidden_motion']['movements'] == 1
        assert sum(1 for z in lauf.logzeilen()
                   if z.startswith(module.UNBIDDEN_SHADOW_LOG)) == 1
        _stehen(lauf, 2.5)                      # Ruhe, dann neue Bewegung
        _drehen_von_hand(lauf, 3)
        assert lauf.takt()['unbidden_motion']['movements'] == 2


def test_bewegung_mit_befehl_und_nachlauf_ist_keine():
    with waechter(SCHATTEN) as lauf:
        lauf.bis_bereit()
        guard = lauf.guard
        lauf.ready.clear()
        # Fahrt mit Befehl: Weg und Drehung zaehlen nicht.
        for index in range(20):
            lauf.zeit.now += 0.05
            lauf.tor(0.1, 0.2)
            lauf.odometrie(x=0.005 * (index + 1), v=0.1,
                           yaw=0.01 * (index + 1), w=0.2)
        assert guard._unbidden.triggers == 0
        # Nachlauf nach dem letzten Befehl ungleich null, unter 2,0 s.
        for index in range(30):
            lauf.zeit.now += 0.05
            lauf.tor()
            lauf.odometrie(x=lauf.odom_xy[0] + 0.002, v=0.04)
        assert guard._unbidden.triggers == 0
        # Danach zaehlt Bewegung wieder als ohne Befehl.
        _stehen(lauf, 1.0)
        for _ in range(15):
            lauf.zeit.now += 0.05
            lauf.tor()
            lauf.odometrie(x=lauf.odom_xy[0] + 0.002, v=0.04)
        assert guard._unbidden.triggers == 1
        assert lauf.ready == []                 # kein ready aus dem Schatten


def test_verstummtes_tor_nach_der_ruhezeit_zaehlt_jede_bewegung():
    """Bis dahin rollt Amadeus aus: Der Glaetter faehrt den letzten Befehl noch nach."""
    with waechter(SCHATTEN) as lauf:
        lauf.bis_bereit()
        lauf.tor(0.1, 0.0)                      # Befehl, dann schweigt das Tor
        lauf.tor_befehl = None
        _stehen(lauf, 0.6)
        status = lauf.takt()
        assert status['unbidden_motion']['commanded'] is True
        assert status['unbidden_motion']['gate_output_age_seconds'] == (
            pytest.approx(0.6))
        _drehen_von_hand(lauf, 6)
        assert lauf.guard._unbidden.triggers == 0
        _stehen(lauf, 1.2)                      # 2,1 s nach dem Befehl
        assert lauf.takt()['unbidden_motion']['commanded'] is False
        _drehen_von_hand(lauf, 3)
        assert lauf.guard._unbidden.triggers == 1


def test_waechter_ohne_rechenzeit_haelt_die_fahrt_nicht_fuer_geschoben():
    """Gegenpruefung 22.12.2026: Bekam der Waechter 0,9 s keine Rechenzeit, las er danach
    zuerst die aufgelaufene Odometrie, dann erst die Befehle dazu."""
    with waechter(SCHATTEN) as lauf:
        lauf.bis_bereit()
        for stau in (0.5, 0.9, 3.0):
            for _ in range(10):                 # Fahrt mit 0,10 m/s
                lauf.zeit.now += 0.05
                lauf.tor(0.1, 0.0)
                lauf.odometrie(x=lauf.odom_xy[0] + 0.005, v=0.1)
            lauf.zeit.now += stau
            for _ in range(20):                 # alles auf einmal (Tiefe 20)
                lauf.odometrie(x=lauf.odom_xy[0] + 0.0033, v=0.1)
            lauf.tor(0.1, 0.0)
            for _ in range(20):
                lauf.zeit.now += 0.05
                lauf.tor(0.1, 0.0)
                lauf.odometrie(x=lauf.odom_xy[0] + 0.005, v=0.1)
            assert lauf.guard._unbidden.triggers == 0, stau


def test_ungueltiger_tor_ausgang_ist_kein_befehl():
    with waechter(SCHATTEN) as lauf:
        lauf.bis_bereit()
        lauf.tor_befehl = None
        lauf.tor(0.1, 0.0)                      # letzter gueltiger Befehl
        gueltig = lauf.guard._gate_output_received
        for _ in range(42):                     # 2,1 s nur NaN vom Tor
            lauf.zeit.now += 0.05
            lauf.guard._on_gate_output(R._twist(0.1, float('nan')))
            lauf.odometrie()
        assert lauf.guard._gate_output_received == gueltig
        assert lauf.takt()['unbidden_motion']['commanded'] is False
        _drehen_von_hand(lauf, 3)
        assert lauf.guard._unbidden.triggers == 1


def test_schatten_aendert_die_freigabe_nie():
    """Gleiche Eingaenge mit und ohne Schatten: dieselbe Freigabe."""

    def szenario(lauf, seed):
        zufall = random.Random(seed)
        lauf.bis_abgeschlossen()
        ergebnis = []
        for index in range(120):
            if index % 15 == 7:                 # von Hand gedreht
                _drehen_von_hand(lauf, 4)
            if index % 20 == 11:                # ohne Befehl verschoben
                lauf.odometrie(x=lauf.odom_xy[0] + 0.05, v=0.1)
            lauf.tor_befehl = (0.1, 0.0) if 30 <= index < 40 else (0.0, 0.0)
            urteil = zufall.choices(
                ['confirmed', 'supported', 'occluded', 'refuted', None],
                weights=[70, 10, 5, 2, 13])[0]
            ergebnis.append(lauf.schritt(probe=urteil)['ready'])
        return ergebnis, list(lauf.ready), lauf.guard

    for seed in range(4):
        with waechter(SCHALTER) as ohne_lauf:
            ohne, ohne_gesendet, _ = szenario(ohne_lauf, seed)
        with waechter(SCHATTEN) as mit_lauf:
            mit, mit_gesendet, guard = szenario(mit_lauf, seed)
            ausgeloest = guard._unbidden.triggers
        assert mit == ohne and mit_gesendet == ohne_gesendet, seed
        assert ausgeloest > 0 and any(mit)


def test_status_des_schattens_nur_mit_schalter():
    with waechter(SCHALTER) as lauf:
        assert 'unbidden_motion' not in lauf.bis_bereit()
    with waechter(SCHATTEN) as lauf:
        status = lauf.bis_bereit()
        assert set(status['unbidden_motion']) == {
            'affects_release', 'triggers', 'movements', 'last', 'accumulated',
            'commanded', 'gate_output_age_seconds'}


# ---------------------------------------------------------------------------
# Commit 17 (W4b): im Stand neu suchen
# ---------------------------------------------------------------------------
SUCHEN = SCHATTEN + ('auto_relocalization:=true',)
SUCHEN_PARAMETER = {
    'auto_relocalization': {'typ': 'BOOL', 'wert': True, 'read_only': False},
    'relocalization_orders_without_turn': {
        'typ': 'INTEGER', 'wert': 2, 'read_only': False},
    'relocalization_pause_s': {'typ': 'DOUBLE', 'wert': 5.0, 'read_only': False},
    'relocalization_order_timeout_s': {
        'typ': 'DOUBLE', 'wert': 60.0, 'read_only': False},
    'standstill_time_s': {'typ': 'DOUBLE', 'wert': 1.0, 'read_only': False},
    'episode_reset_distance_m': {
        'typ': 'DOUBLE', 'wert': 1.0, 'read_only': False},
    'local_costmap_clear_service': {
        'typ': 'STRING', 'wert': '/local_costmap/clear_entirely_local_costmap',
        'read_only': False},
}
KOSTENKARTE_KUNDE = {
    'dienst': '/local_costmap/clear_entirely_local_costmap',
    'typ': 'nav2_msgs/ClearEntireCostmap'}
REPO = PAKET.parents[1]
GESTUETZT_VERLOREN = 'Standort seit 0.30 m nicht mehr streng bestaetigt: Neues im Blick'


def _mission_texte():
    """execution_policy des mission_manager aus dem Quellbaum (ROS-frei)."""
    import importlib.util
    pfad = REPO / 'src' / 'mission_manager' / 'mission_manager' / 'execution_policy.py'
    spec = importlib.util.spec_from_file_location('execution_policy_quellbaum', pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _bereit_gehalten(lauf):
    """Freigabe laenger gehalten als die Rueckfallzeit (Entwurf 2.5): ein
    spaeterer Verlust im Stand ist dann ein neuer Fall, kein Rueckfall."""
    lauf.bis_bereit()
    ende = lauf.zeit.now + policy.RELAPSE_TIME_S + 0.5
    while lauf.zeit.now < ende:
        status = lauf.schritt(probe='confirmed')
    assert status['ready'] is True and status['phase'] == 'localized'
    return status


def test_nach_dem_schieben_meldet_der_status_die_ausgesetzte_probe():
    """Gegenpruefung der Nachbesserungen, Befund A: Bestaetigt, dann von Hand
    gedreht (Bewegung ohne Befehl), danach nur ausgesetzte Proben. Die
    Freigabe haelt (Halteregel), pose_check.verdict bleibt das alte
    confirmed; newest_verdict meldet skipped, damit der Missionsdienst
    keinen neuen Auftrag auf die alte Bestaetigung annimmt."""
    with waechter(SUCHEN) as lauf:
        _bereit_gehalten(lauf)
        lauf.tor()
        status = lauf.schritt(probe='confirmed')
        assert status['pose_check']['newest_verdict'] == 'confirmed'
        assert status['pose_check']['newest_age_seconds'] is not None
        _drehen_von_hand(lauf, 3)
        lauf.odometrie(w=0.0)
        for _ in range(3):
            status = lauf.schritt(probe='skipped')
        assert status['ready'] is True
        assert status['pose_check']['verdict'] == 'confirmed'
        assert status['pose_check']['newest_verdict'] == 'skipped'
        texte = _mission_texte()
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.order_allowed(bericht, fresh=True) == (
            False, texte.LOCALIZATION_TEXT_NOT_CONFIRMED_NOW)
        # Kommt wieder eine bestaetigte Probe, ist die Annahme frei.
        status = lauf.schritt(probe='confirmed')
        assert status['pose_check']['newest_verdict'] == 'confirmed'
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.order_allowed(bericht, fresh=True) == (True, '')


@pytest.mark.parametrize('parameter', [SCHALTER, SUCHEN], ids=['pruefen', 'suchen'])
def test_status_kommt_sofort_nach_dem_urteilswechsel(parameter):
    """Simulation wf_pruefen, Entscheidung 3.12 d: Der Waechter sendet seinen
    Status nur im Takt; der Missionsdienst nahm deshalb bis zu einem Takt
    nach einer Probe refuted noch einen Auftrag an. Jetzt kommt der Status
    direkt im Callback, wenn das Urteil wechselt, mit der Freigabe des
    letzten Takts (eine Widerlegung sperrt noch nicht), ohne den Ablauf
    weiterzuschalten und ohne ready zu senden."""
    texte = _mission_texte()
    with waechter(parameter) as lauf:
        _bereit_gehalten(lauf)
        lauf.probe('confirmed')
        lauf.ready.clear()
        vorher = len(lauf.status)
        lauf.probe('confirmed')                 # gleiches Urteil: kein Extra
        assert len(lauf.status) == vorher
        lauf.probe('refuted')                   # Wechsel: sofort, vor dem Takt
        assert len(lauf.status) == vorher + 1
        status = lauf.status[-1]
        assert status['ready'] is True and status['phase'] == 'localized'
        assert status['pose_check']['verdict'] == 'refuted'
        assert status['pose_check']['newest_verdict'] == 'refuted'
        assert lauf.ready == []                 # ready nur im Takt
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.order_allowed(bericht, fresh=True) == (
            False, texte.LOCALIZATION_TEXT_NOT_CONFIRMED_NOW)
        # Zweite Widerlegung: der Callback sendet ready false; der Status
        # mit der Phase des Ablaufs folgt im Takt (keine Freigabe im Extra).
        lauf.probe('refuted')
        assert lauf.ready == [False]
        assert len(lauf.status) == vorher + 1
        assert all(s['ready'] is False for s in lauf.status[vorher + 1:])
        status = lauf.takt()
        assert status['ready'] is False


def _nach_dem_schieben_ausgesetzt(lauf, texte):
    _bereit_gehalten(lauf)
    lauf.probe('confirmed')
    lauf.zeit.now += 0.1
    lauf.probe('skipped')                       # AMCL rechnet nach dem Schieben
    status = lauf.schritt(dt=0.1)
    assert status['ready'] is True
    assert status['pose_check']['newest_verdict'] == 'skipped'
    bericht = texte.decode_localization_report(json.dumps(status))
    assert texte.order_allowed(bericht, fresh=True)[0] is False


def _amcl_pose(lauf, x, y, yaw, stddev_m):
    msg = R.amcl_pose(x, y, yaw, stddev_m=stddev_m)
    stamp = lauf.uhr.nanoseconds()
    msg.header.stamp.sec = stamp // 1_000_000_000
    msg.header.stamp.nanosec = stamp % 1_000_000_000
    lauf.guard._on_pose(msg)
    lauf.amcl_stempel = stamp


def _streuung_zu_gross(lauf):
    _amcl_pose(lauf, 1.1, 2.05, 0.32, stddev_m=0.35)
    assert lauf.guard._pose_error


def _map_odom_springt(lauf):
    lauf.map_odom = (0.5, 0.0, 0.0)
    lauf.guard._tf_buffer.set_transform(R.tf_nachricht(
        'map', 'odom', *lauf.map_odom, lauf.uhr.nanoseconds(1.0)), 'test')
    _amcl_pose(lauf, 1.6, 2.05, 0.32, stddev_m=0.05)


def _kartenstatus_kaputt(lauf):
    lauf.guard._on_map_status(lauf.String(data='{"kaputt": true}'))
    assert lauf.guard._map_binding is None


@pytest.mark.parametrize('parameter', [SCHALTER, SUCHEN],
                         ids=['pruefen', 'suchen'])
@pytest.mark.parametrize('stoerung', [
    _streuung_zu_gross, _map_odom_springt, _kartenstatus_kaputt],
    ids=['streuung', 'map_odom', 'karte'])
def test_wechsel_zu_confirmed_kommt_erst_im_takt(parameter, stoerung):
    """Gegenpruefung 1af7d62: Nach dem Schieben setzt die Probe aus, dann
    sperrt ein anderer Grund (Streuung, Sprung map->odom, Kartenstatus), den
    nur der Takt prueft. Die naechste Probe bestaetigt. Eine Sofortmeldung
    mit Freigabe und Gruenden des letzten Takts liesse einen Auftrag zu;
    deshalb meldet der Waechter den Wechsel zu confirmed erst im Takt, und
    der sperrt."""
    texte = _mission_texte()
    with waechter(parameter) as lauf:
        _nach_dem_schieben_ausgesetzt(lauf, texte)
        vorher = len(lauf.status)
        lauf.zeit.now += 0.05
        stoerung(lauf)
        lauf.zeit.now += 0.02
        lauf.probe('confirmed')                 # skipped -> confirmed
        assert len(lauf.status) == vorher, 'keine Sofortmeldung zu confirmed'
        lauf.zeit.now += 0.1
        status = lauf.takt()
        assert status['ready'] is False
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.order_allowed(bericht, fresh=True)[0] is False


def _verlieren(lauf, **extra):
    """Zwei widerlegte Proben: Verlust im Callback."""
    extra.setdefault('search_possible_here', True)
    lauf.probe('refuted', **extra)
    lauf.probe('refuted', **extra)


def _bis_auftrag(lauf, **eingaben):
    generation = lauf.guard._global_generation
    return lauf.bis(lambda _: lauf.guard._global_generation > generation,
                    **eingaben)


def _gestuetzt_verlieren(lauf):
    """Fahrt mit Befehl, Lage nur gestuetzt: nach mehr als 0,30 m Verlust."""
    lauf.tor_befehl = (0.1, 0.0)
    lauf.tor(0.1, 0.0)                          # Befehl vor der Bewegung
    x = lauf.odom_xy[0]
    while not lauf.guard._pose_check_hold.lost:
        x += 0.04
        lauf.odometrie(x=x, v=0.2)
        lauf.schritt(probe='supported')
    lauf.odometrie(v=0.0)
    lauf.tor_befehl = (0.0, 0.0)


def _texte(status):
    rel = status.get('relocalization') or {}
    return [*status['reasons'], status['loss']['reason'] or '',
            rel.get('reason') or '', rel.get('help_text') or '']


def test_suchen_genau_die_neuen_parameter_und_ein_dienstnutzer_kein_sender_mehr():
    with R.EchterKnoten('localization_guard', SCHATTEN) as node:
        schatten = R.knoten_schnittstelle(node)
        assert not hasattr(node, '_relocalization')
    with R.EchterKnoten('localization_guard',
                        SCHATTEN + ('auto_relocalization:=false',)) as node:
        assert R.knoten_schnittstelle(node) == schatten
    with R.EchterKnoten('localization_guard', SUCHEN) as node:
        ist = R.knoten_schnittstelle(node)
    soll = referenz_waechter()
    assert ist['parameter'] == {
        **soll['parameter'], **NEUE_PARAMETER, **SCHATTEN_PARAMETER,
        **SUCHEN_PARAMETER}
    # Kein Sender und kein Empfaenger mehr; einziger Dienstnutzer: lokale
    # Kostenkarte leeren (Nav2). Nie ein Fahrbefehl.
    assert ist['sender'] == schatten['sender']
    assert ist['empfaenger'] == schatten['empfaenger']
    assert ist['timer_s'] == schatten['timer_s']
    assert ist['dienste'] == []
    assert ist['kunden'] == [KOSTENKARTE_KUNDE]
    assert {entry['typ'] for entry in ist['sender']} == {
        'std_msgs/Bool', 'std_msgs/String'}


@pytest.mark.parametrize('parameter', [
    ('auto_relocalization:=true',),
    SCHALTER + ('auto_relocalization:=true',),      # ohne Schatten
    SCHATTEN + ("auto_relocalization:='true'",),
    SUCHEN + ('relocalization_orders_without_turn:=0',),
    SUCHEN + ('relocalization_pause_s:=0.0',),
    SUCHEN + ('relocalization_order_timeout_s:=-1.0',),
    SUCHEN + ('standstill_time_s:=0.0',),
    SUCHEN + ('episode_reset_distance_m:=0.0',),
    SUCHEN + ("local_costmap_clear_service:=' '",),
])
def test_suchen_ungueltig_startet_den_waechter_nicht(parameter):
    with pytest.raises(Exception):
        with R.EchterKnoten('localization_guard', parameter):
            pass


def test_vorgaben_der_suche_folgen_aus_start_ablauf_und_statusfrist():
    waechter_vorgabe = {
        name: eintrag['wert']
        for name, eintrag in referenz_waechter()['parameter'].items()}
    lokalisierer = {
        name: eintrag['wert'] for name, eintrag in R.referenz_lesen(
            'knoten_schnittstellen.json')['global_scan_localizer/vorgabe'][
                'parameter'].items()}
    neu = {name: eintrag['wert'] for name, eintrag in SUCHEN_PARAMETER.items()}
    assert neu['relocalization_orders_without_turn'] == policy.ORDERS_WITHOUT_TURN
    assert neu['relocalization_pause_s'] == policy.PAUSE_S == (
        waechter_vorgabe['status_timeout_s'])
    assert neu['relocalization_order_timeout_s'] == policy.ORDER_TIMEOUT_S
    # Laenger als ein ganzer Auftrag: alle Versuche zu hoechstens 4,6 s
    # Rechenzeit (K-6a) und die Abstaende dazwischen.
    versuche = lokalisierer['maximum_attempts_per_reset']
    ein_auftrag = versuche * 4.6 + (versuche - 1) * lokalisierer['retry_interval_s']
    assert neu['relocalization_order_timeout_s'] > ein_auftrag
    assert neu['standstill_time_s'] == policy.STANDSTILL_TIME_S
    assert neu['episode_reset_distance_m'] == policy.EPISODE_RESET_DISTANCE_M
    assert neu['episode_reset_distance_m'] > (
        3 * waechter_vorgabe['global_scan_maximum_seed_error_m'])
    # Dienst des Bestands: lokale Kostenkarte "local_costmap" (Nav2,
    # nav2_params_real.yaml), Name clear_entirely_<Kostenkarte> wie in
    # mock_servers und bt_orchestrator.
    assert neu['local_costmap_clear_service'] == module.LOCAL_COSTMAP_CLEAR_SERVICE
    nav2 = yaml.safe_load(
        (PAKET / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8'))
    assert 'local_costmap' in nav2['local_costmap']
    for datei in (
            REPO / 'src' / 'mock_servers' / 'mock_servers' / 'mock_servers_node.py',
            REPO / 'src' / 'bt_orchestrator' / 'config' / 'bt_params.yaml'):
        assert module.LOCAL_COSTMAP_CLEAR_SERVICE in datei.read_text(encoding='utf-8')
    with waechter(SUCHEN) as lauf:
        ablauf = lauf.guard._relocalization
        assert ablauf.relapse_time_s == POSE_CHECK_TIMEOUT_S
        assert ablauf.look_around_steps == policy.LOOK_AROUND_STEPS


def test_vor_dem_ersten_verlust_gleiche_freigabe_wie_stufe_pruefen():
    """Gleiche Eingaenge mit Schatten und mit Stufe suchen, ohne Verlust:
    dieselbe Folge von ready (auch aus Callbacks); jeder Haltegrund geht vor."""

    def szenario(lauf, seed):
        zufall = random.Random(seed)
        ergebnis = []
        lauf.bis_abgeschlossen()
        for index in range(160):
            stoerung = {}
            if 40 <= index < 46:
                stoerung['scan'] = False
            if 60 <= index < 62:
                stoerung['stddev'] = 0.35
            if index == 80:
                lauf.map_odom = (0.5, 0.0, 0.0)
            lauf.amcl_sender = 2 if 100 <= index < 102 else 1
            if index == 120:
                stoerung['karte'] = R.KARTE_B
            urteil = zufall.choices(
                ['confirmed', 'supported', 'occluded', 'skipped', None],
                weights=[60, 8, 8, 6, 15])[0]
            ergebnis.append(lauf.schritt(probe=urteil, **stoerung)['ready'])
        return ergebnis, list(lauf.ready)

    for seed in range(4):
        with waechter(SCHATTEN) as ohne_lauf:
            ohne, ohne_gesendet = szenario(ohne_lauf, seed)
        with waechter(SUCHEN) as mit_lauf:
            mit, mit_gesendet = szenario(mit_lauf, seed)
            assert mit_lauf.kostenkarte.anfragen == []
        assert mit == ohne and mit_gesendet == ohne_gesendet, seed
        assert any(mit) and not all(mit)


def test_verlust_stillstand_suchauftrag_wiedergefunden_nie_fahrbefehle():
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        status = _bereit_gehalten(lauf)
        assert status['relocalization']['failed_orders'] == 0
        generation = guard._global_generation
        lauf.ready.clear()
        lauf.ereignisse.clear()
        lauf.odometrie(w=0.05)                  # dreht noch: kein Stillstand
        _verlieren(lauf)
        # Erst der Halt, dann (asynchron) die lokale Kostenkarte.
        assert lauf.ereignisse == [('ready', False), ('kostenkarte', 1)]
        anfrage, zukunft = lauf.kostenkarte.anfragen[0]
        assert type(anfrage).__name__ == 'ClearEntireCostmap_Request'
        assert f'{module.RELOCALIZATION_LOSS_LOG}: {VERLOREN}' in lauf.logzeilen()
        assert not any(zeile.startswith(module.POSE_CHECK_LOST_LOG)
                       for zeile in lauf.logzeilen())
        zukunft.fertig()
        assert f'{module.COSTMAP_CLEARED_LOG} (Standort verloren).' in (
            lauf.logzeilen())
        # Solange Amadeus dreht: keine Suche; Bestaetigungen geben nicht frei.
        for _ in range(10):
            status = lauf.schritt(probe='confirmed')
            assert status['ready'] is False and status['phase'] == 'lost'
        assert guard._global_generation == generation
        assert status['relocalization']['reason'].endswith('wartet auf Stillstand')
        assert status['relocalization']['local_costmap_clear']['result'] == 'ok'
        # 1,0 s Stillstand: Suchauftrag, neue Generation, Halteregel von vorn.
        lauf.odometrie(w=0.0)
        beginn = lauf.zeit.now
        status = _bis_auftrag(lauf, probe='confirmed')
        assert lauf.zeit.now - beginn >= policy.STANDSTILL_TIME_S
        assert status['phase'] == 'searching' and status['ready'] is False
        assert status['global_initialization'] == 'waiting'
        assert guard._pose_check_hold.lost is False
        assert guard._pose_check_minimum_stamp_ns is None
        auftrag = [z for z in lauf.logzeilen()
                   if z.startswith(module.RELOCALIZATION_ORDER_LOG)]
        assert len(auftrag) == 1 and auftrag[0].startswith(
            'Wiederfinden: Suchauftrag 1 von 2 (Fall ')
        # Ablauf wie beim Start: Auftrag, Treffer, AMCL, zwei Bestaetigungen.
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert lauf.ready.count(True) == 1 and lauf.ready[-1] is True
        assert status['phase'] == 'localized'
        assert status['relocalization']['reason'] == 'Standort wiedergefunden'
        assert status['pose_check']['kind'] == 'confirmed'
        assert f'{module.RELOCALIZATION_RECOVERED_LOG}.' in lauf.logzeilen()
        assert ('Kartenfeste Vollscan-Initialisierung gestartet; AMCL erhaelt '
                'erst nach eindeutigem Treffer eine Startpose.') in lauf.logzeilen()
        # Zweite Leerung bei bestaetigtem Suchtreffer, vor der Freigabe.
        gruende = [eintrag for eintrag in lauf.ereignisse
                   if eintrag[0] == 'kostenkarte']
        assert len(gruende) == 2
        assert lauf.ereignisse.index(('kostenkarte', 2)) < (
            lauf.ereignisse.index(('ready', True)))
        assert status['relocalization']['local_costmap_clear']['reason'] == (
            'Suchtreffer bestaetigt')
        # Ohne neuen Verlust keine weitere Leerung und kein Auftrag.
        generation = guard._global_generation
        for _ in range(20):
            lauf.schritt(probe='confirmed')
        assert guard._global_generation == generation
        assert len(lauf.kostenkarte.anfragen) == 2


def test_zwei_erschoepfte_auftraege_dann_braucht_hilfe_mit_text_fuer_die_app():
    texte = _mission_texte()
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        status = lauf.takt()                    # stand schon: sofort Auftrag
        assert status['phase'] == 'searching'
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.localization_user_text(bericht, fresh=True) == (
            'Standort verloren. Amadeus sucht sich neu (Suche 1 von 2).')
        lauf.schritt(vollscan=False)
        assert guard._global_state == 'scan_matching'
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
        rel = status['relocalization']
        assert status['phase'] == 'pausing'
        assert (rel['failed_orders'], rel['order'], rel['order_result']) == (
            1, 'exhausted', 'ambiguous')
        gescheitert = lauf.zeit.now
        _bis_auftrag(lauf, vollscan=False)
        assert lauf.zeit.now - gescheitert >= policy.PAUSE_S
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
        rel = status['relocalization']
        assert status['phase'] == 'needs_help'
        assert (rel['failed_orders'], rel['orders_max'], rel['help_reason']) == (
            2, 2, 'no_unique_place')
        assert rel['help_text'] == 'keine eindeutige Stelle'
        assert ('Wiederfinden: braucht Hilfe: Braucht Hilfe: keine eindeutige '
                'Stelle') in lauf.logzeilen()
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.localization_user_text(bericht, fresh=True) == (
            texte.LOCALIZATION_TEXT_NEEDS_HELP + ' Grund: keine eindeutige Stelle.')
        # Keine weiteren Auftraege, keine Freigabe.
        generation = guard._global_generation
        lauf.ready.clear()
        for _ in range(100):
            status = lauf.schritt(vollscan=False, probe='confirmed')
        assert guard._global_generation == generation
        assert status['phase'] == 'needs_help' and True not in lauf.ready
        # Schieben (Bewegung ohne Befehl): neuer Fall, Suche nach Stillstand.
        episode = status['relocalization']['episode']
        _drehen_von_hand(lauf, 3)
        status = lauf.takt()
        assert status['phase'] == 'lost'
        assert status['relocalization']['failed_orders'] == 0
        assert status['relocalization']['episode'] == episode + 1
        lauf.odometrie(w=0.0)
        status = _bis_auftrag(lauf)
        assert status['phase'] == 'searching'
        assert lauf.bis(lambda s: s['ready'], probe='confirmed')['ready'] is True


@pytest.mark.parametrize('moeglich,erwartet', [
    (False, 'needs_help'), (None, 'searching'), (True, 'searching')],
    ids=['eng', 'lage_in_der_wand', 'frei'])
def test_hier_kann_ich_nicht_suchen_ohne_versuche_zu_verbrauchen(moeglich, erwartet):
    texte = _mission_texte()
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        generation = guard._global_generation
        _verlieren(lauf, search_possible_here=moeglich)
        status = lauf.takt()
        assert status['phase'] == erwartet
        if erwartet == 'searching':
            assert guard._global_generation > generation
            return
        rel = status['relocalization']
        assert rel['help_reason'] == 'cannot_search_here'
        assert rel['failed_orders'] == 0 and rel['search_possible_here'] is False
        assert rel['help_text'].startswith('hier kann ich nicht suchen')
        assert guard._global_generation == generation       # kein Auftrag
        bericht = texte.decode_localization_report(json.dumps(status))
        assert 'Grund: hier kann ich nicht suchen' in texte.localization_user_text(
            bericht, fresh=True)
        # Der Lokalisierer prueft die geglaubte Lage weiter: solange die Suche
        # dort nicht moeglich ist, kein Auftrag und keine Freigabe.
        for _ in range(30):
            lauf.probe('refuted', search_possible_here=False)
            status = lauf.schritt()
        assert status['phase'] == 'needs_help'
        assert guard._global_generation == generation
        assert status['relocalization']['failed_orders'] == 0
        # Liesse die Suche die Lage zu (Amadeus steht frei): Suche.
        lauf.probe('refuted', search_possible_here=True)
        status = lauf.takt()
        assert status['phase'] == 'searching'
        assert guard._global_generation > generation


def test_eng_aber_von_hand_bewegt_sucht_trotzdem():
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        generation = guard._global_generation
        _drehen_von_hand(lauf, 3)               # Versetzen mit Drehung
        _verlieren(lauf, search_possible_here=False)
        lauf.takt()
        lauf.odometrie(w=0.0)
        status = _bis_auftrag(lauf)
        assert status['phase'] == 'searching'
        assert status['relocalization']['displacement_suspected'] is True
        assert guard._global_generation > generation


def test_eng_von_hand_bewegt_verlust_takte_spaeter_sucht_trotzdem():
    """Gegenpruefung W1: Der Waechter gibt "Bewegung ohne Befehl" als Impuls
    eines Takts weiter. Zwischen Drehung und Verlust liegen hier Takte (die
    Proben setzen aus, solange AMCL neu rechnet); der Ablauf merkt sich die
    Bewegung bis zum Verlust und sucht, statt "hier kann ich nicht suchen" an
    der geglaubten Lage zu melden."""
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        generation = guard._global_generation
        lauf.tor()
        _drehen_von_hand(lauf, 3)               # Versetzen mit Drehung
        lauf.odometrie(w=0.0)
        status = lauf.takt()
        assert (status['phase'], status['ready']) == ('localized', True)
        assert status['unbidden_motion']['triggers'] == 1
        for _ in range(5):                      # 1,0 s ohne Probe
            status = lauf.schritt(probe=None)
        assert status['phase'] == 'localized'
        _verlieren(lauf, search_possible_here=False)
        status = lauf.takt()                    # steht schon laenger als 1,0 s
        rel = status['relocalization']
        assert status['phase'] == 'searching'
        assert rel['help_reason'] is None and rel['failed_orders'] == 0
        assert rel['cause'] == 'unbidden'
        assert 'Amadeus wurde ohne Fahrbefehl bewegt' in rel['reason']
        assert guard._global_generation > generation


@pytest.mark.parametrize('ergebnis_versuch,hilfe,einordnung', [
    (5, 'view_blocked', 'no_fit'),
    # Offener Punkt der Nachbesserung: Der letzte Versuch scheiterte mit
    # einer Ausnahme; die Werte stammen von Versuch 4 und tragen keine
    # Einordnung (kein "Sicht verdeckt" aus einem alten Ergebnis).
    (4, 'no_unique_place', 'unknown'),
], ids=['letzter_versuch', 'letzter_versuch_ohne_ergebnis'])
def test_sicht_verdeckt_meldet_nicht_verloren(ergebnis_versuch, hilfe, einordnung):
    """Entscheidung 3.12 a: Neues dicht vor dem Laser, nichts spricht fuer ein
    Versetzen; weder Wartezeit noch gescheiterte Suche heissen "verloren"."""
    texte = _mission_texte()
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        _gestuetzt_verlieren(lauf)
        status = lauf.takt()
        assert status['loss'] == {'kind': 'unconfirmed', 'reason': GESTUETZT_VERLOREN}
        generation = guard._global_generation
        # Etwas Neues verdeckt weiter die Sicht: warten, nicht suchen.
        verlauf = [status]
        for _ in range(15):
            verlauf.append(lauf.schritt(probe='supported'))
        status = verlauf[-1]
        assert status['phase'] == 'view_blocked'
        assert guard._global_generation == generation
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.localization_user_text(bericht, fresh=True) == (
            texte.LOCALIZATION_TEXT_VIEW_BLOCKED)
        # Proben bleiben aus: Suche; beide Auftraege passen nirgends gut genug.
        verlauf.append(_bis_auftrag(lauf, vollscan=False))
        lauf.schritt(vollscan=False)
        lauf.erschoepft(score=0.6)
        verlauf.append(lauf.schritt(vollscan=False))
        assert verlauf[-1]['phase'] == 'pausing'
        verlauf.append(_bis_auftrag(lauf, vollscan=False))
        lauf.schritt(vollscan=False)
        lauf.erschoepft(score=0.6, ergebnis_versuch=ergebnis_versuch)
        status = lauf.schritt(vollscan=False)
        verlauf.append(status)
        rel = status['relocalization']
        assert status['phase'] == 'needs_help'
        assert (rel['help_reason'], rel['order_result']) == (hilfe, einordnung)
        assert rel['displacement_suspected'] is False
        for eintrag in verlauf:
            assert eintrag['phase'] != 'lost'    # Gegenpruefung W2
            for text in _texte(eintrag):
                assert 'verloren' not in text, text
        assert not any('verloren' in zeile for zeile in lauf.logzeilen())


def test_neues_im_blick_ab_dem_verlust_view_blocked_nie_lost():
    """Gegenpruefung W2: Fahrt mit Befehl, Proben nur gestuetzt (Person voraus),
    nach 0,30 m Verlust "unconfirmed". Vom ersten Takt an view_blocked, auch
    solange Amadeus noch ausrollt; nie phase lost."""
    with waechter(SUCHEN) as lauf:
        _bereit_gehalten(lauf)
        lauf.tor_befehl = (0.1, 0.0)
        lauf.tor(0.1, 0.0)
        x = lauf.odom_xy[0]
        phasen = []
        while not lauf.guard._pose_check_hold.lost:
            x += 0.04
            lauf.odometrie(x=x, v=0.2)
            phasen.append(lauf.schritt(probe='supported')['phase'])
        for _ in range(3):                      # rollt noch aus
            x += 0.01
            lauf.odometrie(x=x, v=0.05)
            phasen.append(lauf.schritt(probe='supported')['phase'])
        lauf.odometrie(v=0.0)
        lauf.tor_befehl = (0.0, 0.0)
        for _ in range(10):
            status = lauf.schritt(probe='supported')
            phasen.append(status['phase'])
        assert 'lost' not in phasen, phasen
        assert phasen[-1] == 'view_blocked'
        assert status['loss'] == {'kind': 'unconfirmed', 'reason': GESTUETZT_VERLOREN}
        assert status['relocalization']['cause'] == 'unconfirmed'


def test_widerlegt_und_passt_nirgends_heisst_nicht_sicht_verdeckt():
    with waechter(SUCHEN) as lauf:
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        for _ in range(2):
            lauf.schritt(vollscan=False)
            lauf.erschoepft(score=0.6)
            status = lauf.schritt(vollscan=False)
            if status['phase'] == 'pausing':
                _bis_auftrag(lauf, vollscan=False)
        rel = status['relocalization']
        assert status['phase'] == 'needs_help'
        assert rel['help_reason'] == 'no_fit'
        assert rel['displacement_suspected'] is True


@pytest.mark.parametrize('fall', [
    'nicht_bereit', 'ausnahme', 'fehler', 'abgebrochen', 'keine_antwort'])
def test_kostenkarte_fehlschlag_wird_gemeldet_und_haelt_nichts_auf(fall):
    erwartet = {
        'nicht_bereit': 'Dienst nicht verfuegbar',
        'ausnahme': 'Aufruf fehlgeschlagen: Kontext ungueltig',
        'fehler': 'Fehler: Dienst abgestuerzt',
        'abgebrochen': 'Aufruf abgebrochen',
        'keine_antwort': 'keine Antwort in 5.0 s',
    }[fall]
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        if fall == 'nicht_bereit':
            lauf.kostenkarte.bereit = False
        if fall == 'ausnahme':
            lauf.kostenkarte.fehler = RuntimeError('Kontext ungueltig')
        lauf.ready.clear()
        generation = guard._global_generation
        _verlieren(lauf)
        assert lauf.ready == [False]            # der Halt kam zuerst
        if fall in ('fehler', 'abgebrochen'):
            zukunft = lauf.kostenkarte.anfragen[0][1]
            if fall == 'fehler':
                zukunft.fertig(fehler=RuntimeError('Dienst abgestuerzt'))
            else:
                zukunft.fertig(abgebrochen=True)
        status = lauf.takt()
        for _ in range(int(5.0 / 0.2) + 2 if fall == 'keine_antwort' else 0):
            status = lauf.schritt(vollscan=False)
        leerung = status['relocalization']['local_costmap_clear']
        assert (leerung['result'], leerung['failures'], leerung['detail']) == (
            'failed', 1, erwartet)
        assert (f'{module.COSTMAP_CLEAR_FAILED_LOG} (Standort verloren): '
                f'{erwartet}. Der Halt bleibt davon unberuehrt.') in lauf.logzeilen()
        # Halt bleibt, der Ablauf geht weiter: Suchauftrag wie ohne Fehler.
        assert True not in lauf.ready
        assert guard._global_generation > generation
        assert status['phase'] == 'searching'


def test_neue_anfrage_wertet_eine_unbeantwortete_vorige_als_fehlschlag():
    with waechter(SUCHEN) as lauf:
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        zukunft = lauf.kostenkarte.anfragen[0][1]
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        leerung = status['relocalization']['local_costmap_clear']
        assert leerung['requests'] == 2 and leerung['failures'] == 1
        assert any(zeile.startswith(
            f'{module.COSTMAP_CLEAR_FAILED_LOG} (Standort verloren): keine '
            'Antwort bis zur naechsten Anfrage') for zeile in lauf.logzeilen())
        zukunft.fertig()                        # spaete Antwort: zaehlt nicht
        assert lauf.takt()['relocalization']['local_costmap_clear'][
            'failures'] == 1
        assert not any(zeile.startswith(module.COSTMAP_CLEARED_LOG + ' (Standort')
                       for zeile in lauf.logzeilen())


def test_spaete_annahme_eines_verworfenen_auftrags_gibt_nie_frei_und_haelt_nichts_an():
    with waechter(SUCHEN + ('relocalization_order_timeout_s:=3.0',)) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        lauf.schritt(vollscan=False)
        assert guard._global_state == 'scan_matching'
        verworfen = guard._global_generation
        lauf.ready.clear()
        # Lokalisierer schweigt: nach der Frist gescheitert, Pause.
        status = lauf.bis(lambda s: s['phase'] == 'pausing', vollscan=False)
        assert status['relocalization']['failed_orders'] == 1
        # Jetzt nimmt er den verworfenen Auftrag doch noch an, Proben bestaetigen.
        while lauf.zeit.now < guard._relocalization._pause_until - 0.3:
            status = lauf.schritt(probe='confirmed')
            assert status['ready'] is False and status['phase'] == 'pausing'
        assert guard._global_state == 'completed'
        assert guard._global_generation == verworfen
        # Nach der Pause ein neuer Auftrag; erst dessen Annahme gibt frei.
        _bis_auftrag(lauf, probe='confirmed')
        assert guard._global_generation > verworfen
        assert True not in lauf.ready
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert status['relocalization']['failed_orders'] == 1


def test_bewegung_ohne_befehl_im_auftrag_verwirft_ihn_und_sucht_neu():
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        assert lauf.schritt(vollscan=False)['relocalization']['failed_orders'] == 1
        status = _bis_auftrag(lauf, vollscan=False)
        episode = status['relocalization']['episode']
        generation = guard._global_generation
        _drehen_von_hand(lauf, 3)
        status = lauf.takt()
        rel = status['relocalization']
        assert status['phase'] == 'lost'
        assert (rel['failed_orders'], rel['episode']) == (0, episode + 1)
        assert rel['displacement_suspected'] is True
        lauf.odometrie(w=0.0)
        _bis_auftrag(lauf, vollscan=False)
        assert guard._global_generation > generation


def test_erster_start_erschoepft_sucht_neu_statt_sackgasse():
    with waechter(SCHATTEN) as heute:
        heute.schritt(vollscan=False)
        heute.erschoepft()
        generation = heute.guard._global_generation
        for _ in range(60):
            heute.schritt(vollscan=False)
        assert heute.guard._global_generation == generation   # Sackgasse
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        lauf.schritt(vollscan=False)
        assert guard._global_state == 'scan_matching'
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'pausing'
        assert status['relocalization']['cause'] == 'start'
        assert status['relocalization']['initial_start'] is True
        assert 'verloren' not in status['relocalization']['reason']
        _bis_auftrag(lauf)
        assert any(zeile.startswith(module.RELOCALIZATION_ORDER_LOG)
                   for zeile in lauf.logzeilen())
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert status['relocalization']['initial_start'] is False
        # Zum ersten Mal gefunden, nicht "wieder" (Gegenpruefung, Erststart):
        # weder Grund noch Logzeile "wiedergefunden".
        assert status['relocalization']['reason'] is None
        assert not any(zeile.startswith(module.RELOCALIZATION_RECOVERED_LOG)
                       for zeile in lauf.logzeilen())
        # Nichts verloren: keine Leerung wegen Verlust, nur beim bestaetigten
        # Treffer des zweiten Auftrags.
        leerung = status['relocalization']['local_costmap_clear']
        assert (leerung['requests'], leerung['reason']) == (
            1, 'Suchtreffer bestaetigt')


def test_kartenwechsel_im_ablauf_beginnt_von_vorn():
    with waechter(SUCHEN) as lauf:
        _bereit_gehalten(lauf)
        _verlieren(lauf, search_possible_here=False)
        assert lauf.takt()['phase'] == 'needs_help'
        status = lauf.schritt(karte=R.KARTE_B)
        rel = status['relocalization']
        assert status['phase'] == 'start'
        assert (rel['failed_orders'], rel['initial_start'], rel['help_reason']) == (
            0, True, None)
        status = lauf.bis(lambda s: s['ready'], karte=R.KARTE_B, probe='confirmed')
        assert status['global_initialization_fingerprint'] == R.KARTE_B
        assert status['phase'] == 'localized'


def test_kartenwechsel_waehrend_ein_suchauftrag_wartet_beginnt_von_vorn():
    """Gegenpruefung W5: Nach dem Suchauftrag des Ablaufs steht der Waechter
    in waiting ohne Fingerabdruck; ein Kartenwechsel in diesem Fenster
    (Karten- und Semantikstatus stimmen noch nicht ueberein, der Auftrag
    startet nicht) beginnt trotzdem einen neuen Fall wie nach dem Start."""
    with waechter(SUCHEN) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        assert lauf.takt()['phase'] == 'searching'
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'pausing'
        assert status['relocalization']['failed_orders'] == 1
        episode = status['relocalization']['episode']
        _bis_auftrag(lauf, vollscan=False)      # Auftrag 2 verworfen: waiting
        assert guard._global_state == 'waiting'
        assert guard._global_fingerprint is None
        # Nur der Kartenmanager wechselt: die Bindungen stimmen nicht
        # ueberein, der Auftrag kann nicht starten.
        guard._on_map_status(lauf.String(data=R.karten_status(R.KARTE_B)))
        assert guard._global_state == 'waiting'
        assert any(zeile.startswith(module.RELOCALIZATION_MAP_CHANGE_LOG)
                   for zeile in lauf.logzeilen())
        status = lauf.takt()
        rel = status['relocalization']
        assert status['phase'] == 'start'
        assert (rel['failed_orders'], rel['initial_start'], rel['cause']) == (
            0, True, 'start')
        assert rel['episode'] > episode
        # Weitere Status derselben Karte beginnen keinen weiteren Fall.
        fall = rel['episode']
        for _ in range(3):
            status = lauf.schritt(karte=R.KARTE_B, vollscan=False)
        assert status['relocalization']['episode'] == fall
        assert status['global_initialization_fingerprint'] == R.KARTE_B
        # Erster Auftrag auf Karte B scheitert: Pause wie beim Start, nicht
        # "braucht Hilfe" mit dem Zaehler von Karte A.
        lauf.erschoepft()
        status = lauf.schritt(karte=R.KARTE_B, vollscan=False)
        assert status['phase'] == 'pausing'
        assert status['relocalization']['failed_orders'] == 1
        status = lauf.bis(lambda s: s['ready'], karte=R.KARTE_B, probe='confirmed')
        assert status['relocalization']['episode'] == fall
    with waechter(SUCHEN) as lauf:              # gleiche Karte: kein neuer Fall
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        status = lauf.takt()
        assert status['phase'] == 'searching'
        assert lauf.guard._global_state == 'waiting'
        episode = status['relocalization']['episode']
        for _ in range(3):
            lauf.guard._on_map_status(lauf.String(data=R.karten_status(R.KARTE_A)))
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'searching'
        assert status['relocalization']['episode'] == episode
        assert not any(zeile.startswith(module.RELOCALIZATION_MAP_CHANGE_LOG)
                       for zeile in lauf.logzeilen())


def test_status_der_suche_nur_mit_schalter_und_lesbar_fuer_den_missionsdienst():
    texte = _mission_texte()
    with waechter(SCHATTEN) as lauf:
        assert 'relocalization' not in lauf.bis_bereit()
    with waechter(SUCHEN) as lauf:
        status = lauf.bis_bereit()
        assert set(status['relocalization']) == {
            'phase', 'cause', 'reason', 'episode', 'failed_orders', 'orders_max',
            'look_around_step', 'look_around_steps', 'help_reason', 'help_text',
            'hold', 'displacement_suspected', 'order', 'order_result',
            'check_verdict', 'search_possible_here', 'standing', 'initial_start',
            'error', 'local_costmap_clear'}
        assert set(status['relocalization']['local_costmap_clear']) == {
            'service', 'requests', 'failures', 'result', 'reason', 'detail',
            'age_seconds'}
        for _ in range(3):
            status = lauf.schritt(probe='confirmed')
            bericht = texte.decode_localization_report(json.dumps(status))
            assert bericht is not None and bericht['phase'] == 'localized'
            assert texte.order_allowed(bericht, fresh=True) == (True, '')
        _verlieren(lauf)
        status = lauf.takt()
        bericht = texte.decode_localization_report(json.dumps(status))
        assert bericht is not None and bericht['relocalization'] is not None
        assert texte.order_allowed(bericht, fresh=True)[0] is False


def test_angenommener_auftrag_laeuft_bis_zur_freigabe_nicht_ab():
    with waechter(SUCHEN + ('relocalization_order_timeout_s:=3.0',)) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        lauf.bis(lambda _: guard._global_state == 'completed')
        for _ in range(25):                     # 5 s ohne Probe, Frist 3 s
            status = lauf.schritt()
            assert status['phase'] == 'searching' and status['ready'] is False
        assert status['relocalization']['order'] == 'accepted'
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert status['relocalization']['failed_orders'] == 0


def test_gefunden_unter_einem_meter_gefahren_wieder_widerlegt_zaehlt_als_gescheitert():
    with waechter(SUCHEN) as lauf:
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        lauf.bis(lambda s: s['ready'], probe='confirmed')
        ende = lauf.zeit.now + policy.RELAPSE_TIME_S + 1.0
        while lauf.zeit.now < ende:             # laenger gehalten als 2,0 s
            lauf.schritt(probe='confirmed')
        lauf.tor_befehl = (0.1, 0.0)            # Fahrt mit Befehl, 0,48 m
        lauf.tor(0.1, 0.0)                      # Befehl vor der Bewegung
        x = lauf.odom_xy[0]
        for _ in range(12):
            x += 0.04
            lauf.odometrie(x=x, v=0.2)
            assert lauf.schritt(probe='confirmed')['ready'] is True
        lauf.odometrie(v=0.0)
        lauf.tor_befehl = (0.0, 0.0)
        _verlieren(lauf)
        status = lauf.takt()
        rel = status['relocalization']
        assert status['phase'] == 'pausing'
        assert (rel['failed_orders'], rel['help_reason']) == (1, None)


# ---------------------------------------------------------------------------
# Commit 21: Bewegung ohne Befehl entzieht die Freigabe (Zusatz bewegung_scharf)
# ---------------------------------------------------------------------------
SCHARF = SUCHEN + ('unbidden_motion_loss:=true',)
# Stufe pruefen mit dem Zusatz: ohne neue Suche (Verlust bis zum Neustart)
SCHARF_PRUEFEN = SCHATTEN + ('unbidden_motion_loss:=true',)
OHNE_BEFEHL = 'Amadeus wurde ohne Fahrbefehl bewegt'


def _scharf_verlust(status):
    """Phase lost mit Art und Grund des Zusatzes (Status des Waechters)."""
    return (
        status['ready'] is False and status['phase'] == 'lost'
        and status['loss']['kind'] == module.UNBIDDEN_LOSS_KIND
        and OHNE_BEFEHL in status['loss']['reason'])


def test_scharf_startzeile_ohne_verloren():
    """"verloren" im Log nur bei einem echten Verlust (Entscheidung 3.12 a).

    Die Startzeile mit dem Zusatz meldet nur, dass er aktiv ist; die Zeilen
    eines Verlusts tragen "Standort verloren" weiter.
    """
    assert 'verloren' not in module.UNBIDDEN_LOSS_ACTIVE_LOG.lower()
    assert 'bewegung_scharf' in module.UNBIDDEN_LOSS_ACTIVE_LOG
    assert 'Standort verloren' in module.UNBIDDEN_LOSS_LOG
    assert 'Standort verloren' in module.UNBIDDEN_LOSS_REASON


def test_scharf_genau_ein_parameter_mehr_keine_themen_kein_sender():
    for ohne, mit in ((SUCHEN, SCHARF), (SCHATTEN, SCHARF_PRUEFEN)):
        with R.EchterKnoten('localization_guard', ohne) as node:
            vorher = R.knoten_schnittstelle(node)
            assert node._unbidden_motion_loss is False
        with R.EchterKnoten('localization_guard',
                            ohne + ('unbidden_motion_loss:=false',)) as node:
            assert R.knoten_schnittstelle(node) == vorher
        with R.EchterKnoten('localization_guard', mit) as node:
            ist = R.knoten_schnittstelle(node)
            assert node._unbidden_motion_loss is True
        assert ist['parameter'] == dict(vorher['parameter'], unbidden_motion_loss={
            'typ': 'BOOL', 'wert': True, 'read_only': False})
        for feld in ('sender', 'empfaenger', 'dienste', 'kunden', 'timer_s'):
            assert ist[feld] == vorher[feld], feld
        assert not any('cmd_vel' in e['thema'] for e in ist['sender'])


@pytest.mark.parametrize('parameter', [
    ('unbidden_motion_loss:=true',),
    SCHALTER + ('unbidden_motion_loss:=true',),          # ohne Schatten
    SUCHEN + ("unbidden_motion_loss:='true'",),            # Text statt Wahrheitswert
    SUCHEN + ('unbidden_motion_loss:=1',),
])
def test_scharf_ohne_schatten_oder_ungueltig_startet_nicht(parameter):
    # ValueError des Waechters oder Typfehler von rclpy beim Deklarieren
    with pytest.raises(Exception, match='unbidden_motion_loss'):
        with R.EchterKnoten('localization_guard', parameter):
            pass


def test_scharf_ohne_zusatz_status_und_verhalten_wie_vorher():
    """Gleiche Eingaenge mit Stufe suchen ohne Zusatz und mit
    unbidden_motion_loss:=false: dieselben Status (Wort fuer Wort), dieselben
    ready und Logzeilen, auch bei Bewegung ohne Befehl."""

    def szenario(lauf):
        _bereit_gehalten(lauf)
        lauf.tor()
        _drehen_von_hand(lauf, 4)
        lauf.odometrie(w=0.0)
        for _ in range(10):
            lauf.schritt(probe='confirmed')
        _verlieren(lauf)
        lauf.bis(lambda s: s['ready'], probe='confirmed')
        _drehen_von_hand(lauf, 4)
        for _ in range(5):
            lauf.schritt(probe='confirmed')
        # Kennungen der Stetigkeit sind zufaellig (uuid4 im Vertrag): nur
        # Wechsel und Gleichheit vergleichen, nicht den Text.
        kennungen = {}
        for status in lauf.status:
            epoche = status['continuity']['epoch']
            if epoche is not None:
                status['continuity']['epoch'] = kennungen.setdefault(
                    epoche, len(kennungen))
        return lauf.status, lauf.ready, lauf.logzeilen()

    with waechter(SUCHEN) as heute:
        soll = szenario(heute)
        assert heute.guard._unbidden.triggers > 0
    with waechter(SUCHEN + ('unbidden_motion_loss:=false',)) as lauf:
        ist = szenario(lauf)
    assert ist == soll
    for status in soll[0]:
        if 'unbidden_motion' in status:
            assert status['unbidden_motion']['affects_release'] is False
    assert not any(z.startswith(module.UNBIDDEN_DETECTED_LOG) for z in soll[2])


def test_scharf_nur_mit_zusatz_verlust_sofort_im_callback():
    for parameter, verlust in ((SUCHEN, False), (SCHARF, True)):
        with waechter(parameter) as lauf:
            _bereit_gehalten(lauf)
            lauf.probe('confirmed')
            lauf.ready.clear()
            vorher = len(lauf.status)
            lauf.tor()                              # Ausgang frisch, null
            _drehen_von_hand(lauf, 3)               # 0,06 rad > 0,05 rad
            if not verlust:
                assert lauf.ready == [] and len(lauf.status) == vorher
                status = lauf.schritt(probe='confirmed')
                assert status['ready'] is True and status['phase'] == 'localized'
                assert status['unbidden_motion']['affects_release'] is False
                continue
            # ready false noch im Callback, genau einmal; Status sofort mit Phase lost
            assert lauf.ready == [False]
            assert lauf.guard._last_ready is False
            assert len(lauf.status) == vorher + 1
            sofort = lauf.status[-1]
            assert _scharf_verlust(sofort)
            assert sofort['pose_check']['kind'] == module.UNBIDDEN_LOSS_KIND
            assert sofort['pose_check']['lost'] is True
            assert sofort['reasons'][-1] == module.UNBIDDEN_LOSS_REASON
            assert sofort['unbidden_motion']['affects_release'] is True
            assert 'Lokalisierung GESPERRT: ' + module.UNBIDDEN_LOSS_REASON in (
                lauf.logzeilen())
            assert (f'{module.RELOCALIZATION_LOSS_LOG}: {module.UNBIDDEN_LOSS_REASON}'
                    in lauf.logzeilen())
            assert any(z.startswith(module.UNBIDDEN_DETECTED_LOG)
                       for z in lauf.logzeilen())
            assert not any(z.startswith(module.UNBIDDEN_SHADOW_LOG)
                           for z in lauf.logzeilen())
            # Weitere Ausloesungen derselben Bewegung: kein zweiter Verlust
            _drehen_von_hand(lauf, 6)
            assert lauf.ready == [False] and lauf.guard._unbidden_losses == 1
            # Der Takt danach: Ablauf in lost mit Ursache unbidden, neuer Fall
            status = lauf.takt()
            assert _scharf_verlust(status)
            rel = status['relocalization']
            assert (rel['phase'], rel['cause'], rel['failed_orders']) == (
                'lost', 'unbidden', 0)
            assert rel['displacement_suspected'] is True
            assert rel['reason'].startswith(
                'Standort verloren: Amadeus wurde ohne Fahrbefehl bewegt')


def test_scharf_auftrag_direkt_nach_der_ausloesung_wird_abgelehnt():
    """Integration mit execution_policy des mission_manager (Quellbaum): Der
    Status direkt nach der Ausloesung (noch vor dem Takt) laesst keinen Auftrag
    zu; davor war die Annahme frei."""
    texte = _mission_texte()
    with waechter(SCHARF) as lauf:
        _bereit_gehalten(lauf)
        status = lauf.schritt(probe='confirmed')
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.order_allowed(bericht, fresh=True) == (True, '')
        lauf.tor()
        _drehen_von_hand(lauf, 3)
        bericht = texte.decode_localization_report(json.dumps(lauf.status[-1]))
        assert bericht is not None and bericht['loss'] == module.UNBIDDEN_LOSS_KIND
        erlaubt, text = texte.order_allowed(bericht, fresh=True)
        assert erlaubt is False and 'Standort verloren' in text
        assert text == texte.localization_user_text(bericht, fresh=True)
        # Auch jeder Takt danach, bis wieder freigegeben ist
        for _ in range(5):
            bericht = texte.decode_localization_report(json.dumps(
                lauf.schritt(probe='confirmed')))
            assert texte.order_allowed(bericht, fresh=True)[0] is False


def test_scharf_bewegung_mit_ausgabe_des_tors_und_nachlauf_kein_verlust():
    with waechter(SCHARF) as lauf:
        _bereit_gehalten(lauf)
        guard = lauf.guard
        lauf.ready.clear()
        # Fahrt mit Befehl (Takt alle 0,2 s): Weg und Drehung zaehlen nicht.
        for index in range(20):
            lauf.zeit.now += 0.05
            lauf.tor(0.1, 0.2)
            lauf.odometrie(x=0.005 * (index + 1), v=0.1,
                           yaw=0.01 * (index + 1), w=0.2)
            if index % 4 == 3:
                assert lauf.schritt(dt=0.0, probe='confirmed')['ready'] is True
        # Nachlauf nach dem letzten Befehl ungleich null, 1,9 s < 2,0 s, mit
        # Weg und Drehung ueber den Schwellen.
        for index in range(38):
            lauf.zeit.now += 0.05
            lauf.tor()
            lauf.odometrie(x=lauf.odom_xy[0] + 0.002, v=0.04,
                           yaw=lauf.odom_yaw + 0.01, w=0.2)
            if index % 4 == 3:
                assert lauf.schritt(dt=0.0, probe='confirmed')['ready'] is True
        assert guard._unbidden.triggers == 0
        assert False not in lauf.ready and not guard._pose_check_hold.lost
        # Danach zaehlt Bewegung als ohne Befehl: Verlust
        lauf.ready.clear()
        for _ in range(15):
            lauf.zeit.now += 0.05
            lauf.tor()
            lauf.odometrie(x=lauf.odom_xy[0] + 0.002, v=0.04, w=0.0)
        assert guard._unbidden.triggers == 1
        assert lauf.ready == [False]
        assert _scharf_verlust(lauf.status[-1])


def test_scharf_verstummtes_tor_nach_der_ruhezeit_zaehlt_jede_bewegung():
    with waechter(SCHARF) as lauf:
        _bereit_gehalten(lauf)
        lauf.tor(0.1, 0.0)                      # Befehl, dann schweigt das Tor
        lauf.tor_befehl = None
        for _ in range(11):                     # 2,2 s
            status = lauf.schritt(probe='confirmed')
        assert status['ready'] is True
        assert status['unbidden_motion']['commanded'] is False
        lauf.ready.clear()
        _drehen_von_hand(lauf, 3)
        assert lauf.ready == [False]
        assert _scharf_verlust(lauf.status[-1])


def test_scharf_verlust_dann_suchauftrag_nach_stillstand_freigabe_erst_nach_annahme():
    with waechter(SCHARF) as lauf:
        guard = lauf.guard
        status = _bereit_gehalten(lauf)
        episode = status['relocalization']['episode']
        generation = guard._global_generation
        lauf.tor()
        lauf.ready.clear()
        lauf.ereignisse.clear()
        _drehen_von_hand(lauf, 3)
        lauf.odometrie(w=0.05)                  # dreht noch: kein Stillstand
        # Erst der Halt, dann (asynchron) die lokale Kostenkarte
        assert lauf.ereignisse == [('ready', False), ('kostenkarte', 1)]
        lauf.kostenkarte.anfragen[0][1].fertig()
        assert (f'{module.COSTMAP_CLEARED_LOG} (Standort verloren, ohne Fahrbefehl '
                'bewegt).') in lauf.logzeilen()
        # Solange Amadeus dreht: keine Suche; Bestaetigungen geben nicht frei
        for _ in range(10):
            status = lauf.schritt(probe='confirmed')
            assert _scharf_verlust(status)
        assert guard._global_generation == generation
        rel = status['relocalization']
        assert rel['episode'] == episode + 1 and rel['failed_orders'] == 0
        assert rel['reason'].endswith('wartet auf Stillstand')
        # 1,0 s Stillstand: Suchauftrag wie beim Start
        lauf.odometrie(w=0.0)
        beginn = lauf.zeit.now
        status = _bis_auftrag(lauf, probe='confirmed')
        assert lauf.zeit.now - beginn >= policy.STANDSTILL_TIME_S
        assert status['phase'] == 'searching' and status['ready'] is False
        assert guard._pose_check_hold.lost is False
        assert guard._released_since_check_reset is False
        auftrag = [z for z in lauf.logzeilen()
                   if z.startswith(module.RELOCALIZATION_ORDER_LOG)]
        assert len(auftrag) == 1
        assert True not in lauf.ready
        # Treffer angenommen: Freigabe erst nach Bestaetigung und zwei Proben
        lauf.schritt(vollscan=False)
        assert guard._global_state == 'scan_matching'
        status = lauf.schritt(probe='confirmed')
        assert guard._global_state == 'completed' and status['ready'] is False
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert lauf.ready.count(True) == 1
        assert status['phase'] == 'localized'
        assert status['relocalization']['reason'] == 'Standort wiedergefunden'
        assert status['relocalization']['failed_orders'] == 0
        # Danach wirkt der Zusatz wieder (neue Lage, freigegeben)
        assert guard._released_since_check_reset is True
        lauf.ready.clear()
        _drehen_von_hand(lauf, 3)
        assert lauf.ready == [False] and guard._unbidden_losses == 2


def test_scharf_vor_der_ersten_freigabe_und_waehrend_der_suche_wertet_der_ablauf():
    """Die erste Suche nach dem Start laeuft wie heute; waehrend eines
    Suchauftrags verwirft der Ablauf ihn (wie ohne den Zusatz). Der Zusatz
    selbst entzieht dort nichts."""
    with waechter(SCHARF) as lauf:
        guard = lauf.guard
        lauf.bis_abgeschlossen()                # Treffer bestaetigt, nie frei
        lauf.tor()
        _drehen_von_hand(lauf, 3)
        assert guard._unbidden.triggers == 1
        assert not guard._pose_check_hold.lost and guard._unbidden_losses == 0
        lauf.odometrie(w=0.0)
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert status['relocalization']['cause'] is None
        # Verlust durch die Lagepruefung, dann Bewegung waehrend des Auftrags
        lauf.ready.clear()
        _verlieren(lauf)
        status = _bis_auftrag(lauf, vollscan=False)
        generation = guard._global_generation
        lauf.tor()
        _drehen_von_hand(lauf, 3)
        assert guard._unbidden_losses == 0
        status = lauf.takt()
        assert status['phase'] == 'lost'
        # geschoben waehrend der Suche: ab jetzt die Ursache
        assert status['relocalization']['cause'] == 'unbidden'
        lauf.odometrie(w=0.0)
        _bis_auftrag(lauf, vollscan=False)
        assert guard._global_generation > generation


def test_scharf_auch_nach_einer_freigabe_mit_verdeckter_sicht():
    """Phase occluded (Freigabe nach der Frist entzogen, Lage nicht widerlegt):
    Bewegung ohne Befehl macht daraus einen Verlust, damit zwei Proben
    confirmed an der neuen Stelle nicht wieder freigeben."""
    with waechter(SCHARF) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        status = lauf.bis(lambda s: s['phase'] == 'occluded', probe='occluded')
        assert status['ready'] is False
        generation = guard._global_generation
        lauf.tor()
        _drehen_von_hand(lauf, 3)
        assert guard._unbidden_losses == 1
        assert _scharf_verlust(lauf.status[-1])
        lauf.odometrie(w=0.0)
        status = _bis_auftrag(lauf, probe='confirmed')
        assert status['phase'] == 'searching' and status['ready'] is False
        assert status['relocalization']['cause'] == 'unbidden'
        assert guard._global_generation == generation + 1
        assert True not in lauf.ready[-5:]
    with waechter(SUCHEN) as heute:             # ohne Zusatz: wieder frei
        _bereit_gehalten(heute)
        heute.bis(lambda s: s['phase'] == 'occluded', probe='occluded')
        heute.tor()
        _drehen_von_hand(heute, 3)
        heute.odometrie(w=0.0)
        status = heute.bis(lambda s: s['ready'], probe='confirmed', schritte=20)
        assert status['phase'] == 'localized'


def test_scharf_mit_stufe_pruefen_verlust_bis_zum_neuen_suchauftrag():
    """Ohne Stufe suchen fuehrt nur ein neuer Suchauftrag (Neustart oder
    Kartenwechsel) aus dem Verlust; Proben confirmed geben nicht frei."""
    with waechter(SCHARF_PRUEFEN) as lauf:
        guard = lauf.guard
        lauf.bis_bereit()
        lauf.probe('confirmed')
        lauf.ready.clear()
        lauf.tor()
        _drehen_von_hand(lauf, 3)
        assert lauf.ready == [False]
        assert _scharf_verlust(lauf.status[-1])
        assert (f'{module.UNBIDDEN_LOSS_LOG}: {module.UNBIDDEN_LOSS_REASON}'
                in lauf.logzeilen())
        assert 'relocalization' not in lauf.status[-1]
        lauf.odometrie(w=0.0)
        generation = guard._global_generation
        for _ in range(30):
            status = lauf.schritt(probe='confirmed')
            assert _scharf_verlust(status)
        assert guard._global_generation == generation
        # Kartenwechsel: neue Suche, Freigabe nur fuer die neue Lage
        status = lauf.bis(lambda s: s['ready'], karte=R.KARTE_B, probe='confirmed')
        assert status['phase'] == 'localized'
        assert status['loss']['kind'] == 'none'


def test_scharf_kostenkarte_und_texte_ohne_stufe_suchen_ohne_dienst():
    with waechter(SCHARF_PRUEFEN) as lauf:
        assert not hasattr(lauf.guard, '_costmap_client')
        lauf.bis_bereit()
        lauf.tor()
        _drehen_von_hand(lauf, 3)
        assert lauf.guard._unbidden_losses == 1
        assert lauf.kostenkarte is None
        assert not any(z.startswith(module.COSTMAP_CLEAR_LOG) for z in lauf.logzeilen())


def test_scharf_schieben_zwischen_zwei_takten_wartet_die_stillstandszeit_ab():
    """Beginnt und endet das Schieben zwischen zwei Takten, sieht kein Takt
    die Bewegung. Der Takt mit der erkannten Bewegung zaehlt trotzdem nicht
    als Stillstand: Der Suchauftrag kommt fruehestens nach der vollen
    Stillstandszeit."""
    with waechter(SCHARF) as lauf:
        guard = lauf.guard
        _bereit_gehalten(lauf)
        generation = guard._global_generation
        lauf.tor()
        _drehen_von_hand(lauf, 3)               # 0,15 s, kein Takt dazwischen
        lauf.odometrie(w=0.0)
        bewegt = lauf.zeit.now
        assert guard._unbidden_losses == 1
        _bis_auftrag(lauf, probe='confirmed')
        assert guard._global_generation == generation + 1
        assert lauf.zeit.now - bewegt >= policy.STANDSTILL_TIME_S


# ---------------------------------------------------------------------------
# Commit 27 (W4c): Umsehen-Fenster (allow_look_around)
# ---------------------------------------------------------------------------
UMSEHEN = SUCHEN + ('allow_look_around:=true',)
UMSEHEN_SCHARF = SCHARF + ('allow_look_around:=true',)
UMSEHEN_PARAMETER = {
    'allow_look_around': {'typ': 'BOOL', 'wert': True, 'read_only': False},
    # Beharrlich weitersuchen (KONZEPT 10.42), eigene Tests unten.
    'persistent_search': {'typ': 'BOOL', 'wert': False, 'read_only': True},
    'look_around_steps_per_loss': {
        'typ': 'INTEGER', 'wert': 3, 'read_only': False},
    'look_around_timeout_s': {'typ': 'DOUBLE', 'wert': 30.0, 'read_only': False},
    'look_around_status_timeout_s': {
        'typ': 'DOUBLE', 'wert': 2.0, 'read_only': False},
    'look_around_window_topic': {
        'typ': 'STRING', 'wert': '/localization/look_around_window',
        'read_only': False},
    'look_around_status_topic': {
        'typ': 'STRING', 'wert': '/localization/look_around_json',
        'read_only': False},
}
FENSTER_QOS = {'depth': 10, 'durability': 'VOLATILE', 'history': 'KEEP_LAST',
               'reliability': 'RELIABLE'}


def _knoten(lauf, **status):
    """Status des Umsehen-Knotens, den die naechsten Schritte senden."""
    lauf.knoten = {
        'schema_version': 1, 'ok': True, 'available': True, 'state': 'idle',
        'window': 0, 'turned_deg': 0.0, 'ring_points': 0, 'result': None,
        'reason': '', 'estop_latched': False, 'time': 0.0, **status}


def _umsehen(lauf):
    """Fenster-Nummern mitschreiben; jeder Schritt sendet den Knotenstatus."""
    fenster = []
    lauf.guard._look_around_window_publisher = SimpleNamespace(
        publish=lambda message: fenster.append(int(message.data)))
    original = lauf.eingaben

    def eingaben(**kwargs):
        original(**kwargs)
        if lauf.knoten is not None:
            lauf.guard._on_look_around_status(
                lauf.String(data=json.dumps(lauf.knoten)))

    lauf.eingaben = eingaben
    _knoten(lauf)
    return fenster


def _bis_fenster(lauf):
    """Verlust, erster Auftrag erschoepft, Pause: das erste Fenster oeffnet."""
    _bereit_gehalten(lauf)
    _verlieren(lauf)
    status = lauf.takt()
    assert status['phase'] == 'searching'
    lauf.schritt(vollscan=False)
    lauf.erschoepft()
    status = lauf.schritt(vollscan=False)
    assert status['phase'] == 'pausing'
    assert status['relocalization']['orders_max'] == 4
    return lauf.bis(lambda s: s['phase'] == 'looking_around', vollscan=False)


def _naechster_auftrag_erschoepft(lauf):
    """Nach dem Umsehen: Suchauftrag nach Stillstand, ohne Treffer."""
    _bis_auftrag(lauf, vollscan=False)
    lauf.schritt(vollscan=False)
    lauf.erschoepft()
    return lauf.schritt(vollscan=False)


def test_umsehen_genau_die_neuen_parameter_ein_sender_ein_empfaenger():
    with R.EchterKnoten('localization_guard', SUCHEN) as node:
        suchen = R.knoten_schnittstelle(node)
        assert node._allow_look_around is False
        assert not hasattr(node, '_look_around_window_publisher')
    with R.EchterKnoten('localization_guard',
                        SUCHEN + ('allow_look_around:=false',)) as node:
        assert R.knoten_schnittstelle(node) == suchen
    with R.EchterKnoten('localization_guard', UMSEHEN) as node:
        ist = R.knoten_schnittstelle(node)
        assert node._relocalization.look_around_steps == 3
        assert node._relocalization.look_around_timeout_s == 30.0
    soll = referenz_waechter()
    assert ist['parameter'] == {
        **soll['parameter'], **NEUE_PARAMETER, **SCHATTEN_PARAMETER,
        **SUCHEN_PARAMETER, **UMSEHEN_PARAMETER}
    neu_sender = [e for e in ist['sender'] if e not in suchen['sender']]
    neu_empfaenger = [e for e in ist['empfaenger'] if e not in suchen['empfaenger']]
    assert neu_sender == [{'thema': '/localization/look_around_window',
                           'typ': 'std_msgs/UInt32', 'qos': FENSTER_QOS}]
    assert neu_empfaenger == [{'thema': '/localization/look_around_json',
                               'typ': 'std_msgs/String', 'qos': FENSTER_QOS}]
    assert all(e in ist['sender'] for e in suchen['sender'])
    assert all(e in ist['empfaenger'] for e in suchen['empfaenger'])
    # Nie ein Fahrbefehl, kein weiterer Dienst.
    assert not any('cmd_vel' in e['thema'] for e in ist['sender'])
    assert {e['typ'] for e in ist['sender']} == {
        'std_msgs/Bool', 'std_msgs/String', 'std_msgs/UInt32'}
    assert ist['dienste'] == [] and ist['kunden'] == [KOSTENKARTE_KUNDE]
    assert ist['timer_s'] == suchen['timer_s']


@pytest.mark.parametrize('parameter', [
    SCHATTEN + ('allow_look_around:=true',),        # ohne Stufe suchen
    ('allow_look_around:=true',),
    SUCHEN + ("allow_look_around:='true'",),
    UMSEHEN + ('look_around_steps_per_loss:=0',),
    UMSEHEN + ("persistent_search:='true'",),
    UMSEHEN + ('look_around_timeout_s:=0.0',),
    UMSEHEN + ('look_around_status_timeout_s:=-1.0',),
    UMSEHEN + ("look_around_window_topic:=' '",),
    UMSEHEN + ("look_around_status_topic:=' '",),
])
def test_umsehen_ungueltig_startet_den_waechter_nicht(parameter):
    with pytest.raises(Exception):
        with R.EchterKnoten('localization_guard', parameter):
            pass


@pytest.mark.parametrize('parameter', [
    SCHATTEN + ('allow_look_around:=true',),
    SCHALTER + ('allow_look_around:=true',),
    ('allow_look_around:=true',),
])
def test_umsehen_verlangt_stufe_suchen_mit_klarem_grund(parameter):
    with pytest.raises(ValueError, match=(
            'allow_look_around verlangt auto_relocalization true')):
        with R.EchterKnoten('localization_guard', parameter):
            pass


def test_vorgaben_des_umsehens_wie_das_budget_des_fahrtors():
    tor = (PAKET / 'robot_navigation' / 'cmd_vel_mission_gate.py').read_text(
        encoding='utf-8')
    fenster = re.search(r"'look_around_max_windows', (\d+)\)", tor)
    dauer = re.search(r"'look_around_max_duration_s', ([0-9.]+)\)", tor)
    thema = re.search(r"'look_around_window_topic', '([^']+)'\)", tor)
    assert fenster and dauer and thema
    werte = {name: e['wert'] for name, e in UMSEHEN_PARAMETER.items()}
    # je Verlust so viele Schritte wie das Tor Fenster zulaesst
    assert werte['look_around_steps_per_loss'] == int(fenster.group(1)) == (
        policy.LOOK_AROUND_STEPS)
    # Frist des Waechters laenger als das Budget des Fensters im Tor
    assert werte['look_around_timeout_s'] == policy.LOOK_AROUND_TIMEOUT_S
    assert werte['look_around_timeout_s'] > float(dauer.group(1))
    assert werte['look_around_window_topic'] == thema.group(1)
    # wie die uebrigen Statusfristen des Pakets
    assert werte['look_around_status_timeout_s'] == POSE_CHECK_TIMEOUT_S


def test_status_des_umsehen_knotens_lesen_fail_closed():
    gut = {'schema_version': 1, 'available': True, 'state': 'turning',
           'window': 3, 'result': None, 'reason': None,
           'estop_latched': False}
    status, fehler = module.decode_look_around_status(json.dumps(gut))
    assert fehler is None
    assert status == {'available': True, 'window': 3, 'result': None,
                      'reason': '', 'state': 'turning', 'estop_latched': False,
                      'pushed': 0, 'locked': ''}
    assert module.decode_look_around_status(
        json.dumps(dict(gut, pushed=2)))[0]['pushed'] == 2
    for ergebnis in policy.LOOK_AROUND_RESULTS:
        status, _ = module.decode_look_around_status(json.dumps(
            dict(gut, result=ergebnis, reason=' Drehen blockiert ')))
        assert status['result'] == ergebnis
        assert status['reason'] == 'Drehen blockiert'
    for kaputt in (
            dict(gut, schema_version=2), dict(gut, schema_version=True),
            {k: v for k, v in gut.items() if k != 'available'},
            dict(gut, available='true'), dict(gut, window=-1),
            dict(gut, window=True), dict(gut, window=1.0),
            dict(gut, result='done'), dict(gut, reason=5),
            dict(gut, state=1), dict(gut, estop_latched=None),
            dict(gut, pushed=True), dict(gut, pushed='1'), dict(gut, pushed=1.0),
            dict(gut, locked=True)):
        assert module.decode_look_around_status(json.dumps(kaputt))[0] is None
    for kaputt in ('', '[]', 'kein json', None, b'{}',
                   json.dumps(dict(gut, reason='x' * 20000))):
        assert module.decode_look_around_status(kaputt)[0] is None


def test_ohne_umsehen_status_wie_stufe_suchen():
    with waechter(SUCHEN) as lauf:
        status = _bereit_gehalten(lauf)
        assert 'look_around' not in status
        assert status['relocalization']['look_around_steps'] is None


def test_umsehen_ablauf_fenster_ergebnis_neue_suche_nie_fahrbefehle():
    texte = _mission_texte()
    with waechter(UMSEHEN) as lauf:
        guard = lauf.guard
        fenster = _umsehen(lauf)
        status = _bis_fenster(lauf)
        # vor dem Fenster nie eine Nummer
        assert set(fenster[:-1]) == {0} and fenster[-1] == 1
        assert status['ready'] is False and status['phase'] == 'looking_around'
        assert status['look_around']['window'] == 1
        assert status['look_around']['steps_used'] == 1
        assert status['look_around']['steps_max'] == 3
        assert status['look_around']['node']['fresh'] is True
        rel = status['relocalization']
        assert (rel['look_around_step'], rel['look_around_steps']) == (1, 3)
        assert any(z.startswith(f'{module.LOOK_AROUND_WINDOW_LOG} 1 offen')
                   for z in lauf.logzeilen())
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.localization_user_text(bericht, fresh=True) == (
            'Amadeus sieht sich um: dreht auf der Stelle (Schritt 1 von 3).')
        generation = guard._global_generation
        # Der Knoten dreht (Ausgang des Fahrtors ungleich null): jeder Takt
        # nennt dieselbe Nummer, kein Auftrag, keine Freigabe.
        _knoten(lauf, state='turning', window=1)
        lauf.tor_befehl = (0.0, 0.15)
        for index in range(25):
            lauf.odometrie(yaw=0.03 * (index + 1), w=0.15)
            status = lauf.schritt(vollscan=False, probe='confirmed')
            assert status['phase'] == 'looking_around' and not status['ready']
        assert fenster[-25:] == [1] * 25
        assert guard._global_generation == generation
        assert guard._unbidden.triggers == 0
        # Ergebnis: gedreht. Fenster zu, Stillstand, neuer Suchauftrag.
        lauf.tor_befehl = (0.0, 0.0)
        lauf.odometrie(w=0.0)
        _knoten(lauf, window=1, result='turned', turned_deg=89.0)
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'lost' and fenster[-1] == 0
        assert any(z.startswith(f'{module.LOOK_AROUND_WINDOW_LOG} 1 geschlossen')
                   for z in lauf.logzeilen())
        status = _bis_auftrag(lauf, vollscan=False)
        assert status['phase'] == 'searching'
        assert set(fenster[fenster.index(0, len(fenster) - 10):]) == {0}
        # Diesmal ein Treffer: Freigabe, kein Fenster mehr.
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert status['look_around']['window'] == 0 and fenster[-1] == 0
        assert status['relocalization']['look_around_step'] == 0
        assert guard._unbidden.triggers == 0
        assert lauf.ready[-1] is True


def test_umsehen_hoechstens_drei_fenster_und_vier_auftraege_je_verlust():
    with waechter(UMSEHEN) as lauf:
        guard = lauf.guard
        fenster = _umsehen(lauf)
        _bis_fenster(lauf)
        nummern = []
        for schritt in (1, 2, 3):
            status = lauf.status[-1]
            assert status['phase'] == 'looking_around'
            nummer = status['look_around']['window']
            nummern.append(nummer)
            _knoten(lauf, window=nummer, result='turned')
            lauf.schritt(vollscan=False)
            status = _naechster_auftrag_erschoepft(lauf)
            if schritt < 3:
                assert status['phase'] == 'pausing'
                lauf.bis(lambda s: s['phase'] == 'looking_around', vollscan=False)
        assert nummern == [1, 2, 3]
        assert status['phase'] == 'needs_help'
        rel = status['relocalization']
        assert (rel['failed_orders'], rel['orders_max'], rel['look_around_step']) == (
            4, 4, 3)
        # danach kein Fenster mehr, auch nicht nach langer Zeit
        for _ in range(200):
            status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'needs_help'
        assert fenster[-200:] == [0] * 200
        assert sorted(set(fenster)) == [0, 1, 2, 3]
        assert guard._look_around_windows_opened == 3


@pytest.mark.parametrize('ergebnis,grund', [
    ('declined', 'Drehbereich nicht frei'),
    ('declined', 'Bereich hinter Amadeus nicht einsehbar'),
    ('aborted', 'Drehen blockiert'),
])
def test_umsehen_abgelehnt_oder_abgebrochen_sperrt_weiteres_umsehen(ergebnis, grund):
    texte = _mission_texte()
    with waechter(UMSEHEN) as lauf:
        fenster = _umsehen(lauf)
        _bis_fenster(lauf)
        _knoten(lauf, window=1, result=ergebnis, reason=grund)
        generation = lauf.guard._global_generation
        status = lauf.schritt(vollscan=False)
        assert fenster[-1] == 0
        geschlossen = len(fenster) - 1
        # Amadeus stand still: die eine Wiederholung ohne Drehen beginnt
        # sofort, danach braucht er Hilfe mit dem Grund des Knotens.
        assert status['phase'] == 'searching'
        assert lauf.guard._global_generation == generation + 1
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'needs_help'
        rel = status['relocalization']
        assert rel['help_reason'] == f'look_around_{ergebnis}'
        assert rel['help_text'] == grund
        assert rel['failed_orders'] == 2
        bericht = texte.decode_localization_report(json.dumps(status))
        assert texte.localization_user_text(bericht, fresh=True) == (
            f'{texte.LOCALIZATION_TEXT_NEEDS_HELP} Grund: {grund}.')
        for _ in range(60):
            lauf.schritt(vollscan=False)
        assert set(fenster[geschlossen:]) == {0}
        assert sorted(set(fenster)) == [0, 1]


def test_ohne_frischen_knotenstatus_kein_fenster():
    with waechter(UMSEHEN) as lauf:
        fenster = _umsehen(lauf)
        lauf.knoten = None                      # Umsehen-Knoten schweigt
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        lauf.schritt(vollscan=False)
        status = lauf.bis(lambda s: s['phase'] != 'pausing', vollscan=False)
        assert status['look_around']['node']['fresh'] is False
        # ohne Knoten: Ablauf wie Stufe suchen, Grund "nicht verfuegbar"
        status = _naechster_auftrag_erschoepft(lauf)
        assert status['phase'] == 'needs_help'
        assert status['relocalization']['help_reason'] == 'look_around_unavailable'
        assert set(fenster) == {0}
    # "nicht verfuegbar" laut Knoten: ebenso kein Fenster
    with waechter(UMSEHEN) as lauf:
        fenster = _umsehen(lauf)
        _knoten(lauf, available=False)
        _bereit_gehalten(lauf)
        _verlieren(lauf)
        lauf.takt()
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        lauf.schritt(vollscan=False)
        lauf.bis(lambda s: s['phase'] != 'pausing', vollscan=False)
        assert set(fenster) == {0}


def test_knotenstatus_veraltet_im_fenster_nummer_sofort_null_dann_frist():
    with waechter(UMSEHEN) as lauf:
        fenster = _umsehen(lauf)
        status = _bis_fenster(lauf)
        assert fenster[-1] == 1
        offen = lauf.zeit.now
        lauf.knoten = None                       # Knoten faellt aus
        # nach der Statusfrist (2,0 s) sofort Nummer 0; der Ablauf wartet
        # bis zur Frist von 30 s und sperrt dann das Umsehen.
        while lauf.zeit.now - offen <= 2.0:
            status = lauf.schritt(vollscan=False)
        lauf.schritt(vollscan=False)
        assert fenster[-1] == 0 and status['phase'] == 'looking_around'
        status = lauf.bis(lambda s: s['phase'] != 'looking_around',
                          vollscan=False)
        assert lauf.zeit.now - offen > policy.LOOK_AROUND_TIMEOUT_S
        assert max(fenster[-int(25 / 0.2):]) == 0
        status = _naechster_auftrag_erschoepft(lauf)
        assert status['phase'] == 'needs_help'
        assert status['relocalization']['help_reason'] == 'look_around_timeout'


def test_umsehen_nie_vor_der_ersten_freigabe():
    with waechter(UMSEHEN) as lauf:
        fenster = _umsehen(lauf)
        guard = lauf.guard
        for _ in range(2):                       # erster Start: zwei erschoepft
            lauf.schritt(vollscan=False)
            assert guard._global_state == 'scan_matching'
            lauf.erschoepft()
            status = lauf.schritt(vollscan=False)
            if status['phase'] == 'pausing':
                _bis_auftrag(lauf, vollscan=False)
        assert status['phase'] == 'needs_help'
        assert status['relocalization']['initial_start'] is True
        for _ in range(100):
            lauf.schritt(vollscan=False)
        assert set(fenster) == {0}


def test_umsehen_mit_bewegung_scharf_eigene_drehung_ist_befohlen():
    assert 'looking_around' in module._RELOCALIZATION_OWN_PHASES
    with waechter(UMSEHEN_SCHARF) as lauf:
        guard = lauf.guard
        fenster = _umsehen(lauf)
        _bis_fenster(lauf)
        lauf.ready.clear()
        # Drehen mit Ausgang des Fahrtors ungleich null (20 Hz), 90 Grad
        _knoten(lauf, state='turning', window=1)
        yaw = lauf.odom_yaw
        for index in range(210):
            lauf.zeit.now += 0.05
            lauf.tor(0.0, 0.15)
            yaw += 0.15 * 0.05
            lauf.odometrie(yaw=yaw, w=0.15)
            if index % 4 == 3:
                status = lauf.schritt(dt=0.0, vollscan=False)
                assert status['phase'] == 'looking_around'
        # Ende: Nullen am Ausgang, Nachlauf 0,6 s unter der Ruhezeit
        for index in range(12):
            lauf.zeit.now += 0.05
            lauf.tor()
            yaw += 0.05 * 0.05
            lauf.odometrie(yaw=yaw, w=0.05)
        lauf.odometrie(w=0.0)
        assert guard._unbidden.triggers == 0
        assert guard._unbidden_losses == 0
        assert not any(_scharf_verlust(s) for s in lauf.status)
        assert True not in lauf.ready
        _knoten(lauf, window=1, result='turned', turned_deg=90.0)
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'lost' and fenster[-1] == 0
        assert status['loss']['kind'] != module.UNBIDDEN_LOSS_KIND
        status = _bis_auftrag(lauf, vollscan=False)
        assert status['phase'] == 'searching'
        assert guard._unbidden.triggers == 0


def test_umsehen_drehen_von_hand_im_fenster_wertet_der_ablauf():
    """Gegenprobe: Drehung ohne Ausgang des Fahrtors im Fenster ist Bewegung
    ohne Befehl. Der Ablauf beginnt einen neuen Fall und schliesst das
    Fenster; der Zusatz entzieht nichts (looking_around gehoert dem Ablauf)."""
    with waechter(UMSEHEN_SCHARF) as lauf:
        guard = lauf.guard
        fenster = _umsehen(lauf)
        status = _bis_fenster(lauf)
        episode = status['relocalization']['episode']
        lauf.tor_befehl = (0.0, 0.0)
        _stehen(lauf, 2.5)                       # Ruhezeit nach jedem Befehl um
        _drehen_von_hand(lauf, 4)
        assert guard._unbidden.triggers >= 1
        assert guard._unbidden_losses == 0
        status = lauf.takt()
        assert status['phase'] == 'lost' and fenster[-1] == 0
        assert status['relocalization']['episode'] == episode + 1


def test_umsehen_knoten_meldet_schieben_wie_bewegung_ohne_befehl():
    """Gegenpruefung 22.12.2026: Wer Amadeus waehrend seines Umsehens schob, blieb
    unbemerkt, und eine wartende Fahrt ging danach von selbst weiter."""
    from mission_manager.execution_policy import (
        decode_localization_report, loss_may_resume)
    with waechter(UMSEHEN_SCHARF) as lauf:
        fenster = _umsehen(lauf)
        status = _bis_fenster(lauf)
        episode = status['relocalization']['episode']
        lauf.tor_befehl = (0.0, 0.15)            # er dreht sich selbst
        _knoten(lauf, window=1, state='turning', pushed=0)
        status = lauf.schritt(vollscan=False)
        assert status['unbidden_motion']['movements'] == 0
        assert loss_may_resume(decode_localization_report(json.dumps(status)), fresh=True)
        _knoten(lauf, window=1, result='aborted', pushed=1,
                reason='Amadeus wurde von Hand bewegt')
        status = lauf.schritt(vollscan=False)
        assert status['phase'] == 'lost' and fenster[-1] == 0
        assert status['relocalization']['episode'] == episode + 1
        assert status['relocalization']['cause'] == 'unbidden'
        assert not loss_may_resume(
            decode_localization_report(json.dumps(status)), fresh=True)
        assert status['unbidden_motion']['movements'] == 1
        assert status['unbidden_motion']['last']['distance_m'] is None
        assert status['unbidden_motion']['last']['rotation_deg'] is None
        assert sum(1 for z in lauf.logzeilen() if 'beim Umsehen' in z
                   and z.startswith(module.UNBIDDEN_DETECTED_LOG)) == 1
        # derselbe Zaehler noch einmal: nichts Neues
        status = lauf.schritt(vollscan=False)
        assert status['unbidden_motion']['movements'] == 1
        assert status['relocalization']['episode'] == episode + 1


def test_zaehler_des_umsehen_knotens_beim_start_und_nach_seinem_neustart():
    with waechter(UMSEHEN_SCHARF) as lauf:
        _umsehen(lauf)
        _knoten(lauf, pushed=5)                  # erster Status: nur der Stand
        _bereit_gehalten(lauf)
        _knoten(lauf, pushed=0)                  # Knoten neu gestartet
        assert lauf.schritt(probe='confirmed')['unbidden_motion']['movements'] == 0
        _knoten(lauf, pushed=1)
        assert lauf.schritt(probe='confirmed')['unbidden_motion']['movements'] == 1


# ---------------------------------------------------------------------------
# Beharrliche Suche (persistent_search, KONZEPT 10.42)
# ---------------------------------------------------------------------------
BEHARRLICH = UMSEHEN_SCHARF + ('persistent_search:=true',)


def _verbrauchen(lauf, schritte):
    """Suche ohne Treffer, dann ein Schritt mit Drehung, so oft es geht."""
    for schritt in range(1, schritte + 1):
        status = lauf.bis(lambda s: s['look_around']['window'], vollscan=False)
        assert status['look_around']['window'] == schritt
        _knoten(lauf, window=schritt, result='turned')
        status = lauf.schritt(vollscan=False)
        if status['phase'] != 'searching':
            _bis_auftrag(lauf, vollscan=False)
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
    return status


def test_beharrlich_nur_mit_umsehen_gleiche_schnittstelle_sechs_schritte():
    with R.EchterKnoten('localization_guard', UMSEHEN_SCHARF) as node:
        ohne = R.knoten_schnittstelle(node)
        assert node._relocalization.persistent is False
    with R.EchterKnoten('localization_guard', BEHARRLICH) as node:
        mit = R.knoten_schnittstelle(node)
        assert node._relocalization.persistent is True
        assert node._relocalization.look_around_steps == policy.PERSISTENT_STEPS == 6
    assert mit['parameter'] == {
        **ohne['parameter'],
        'persistent_search': {'typ': 'BOOL', 'wert': True, 'read_only': True},
        'look_around_steps_per_loss': {
            'typ': 'INTEGER', 'wert': 6, 'read_only': False}}
    for teil in ('sender', 'empfaenger', 'dienste', 'kunden', 'timer_s'):
        assert mit[teil] == ohne[teil]


def test_beharrlich_nach_dem_start_kuendigt_an_bewegt_sich_und_findet():
    """K-6v Lauf 4: Beim Start nicht eindeutig; statt "braucht Hilfe" sieht er
    sich um. Die App sagt vorher, dass er sich gleich bewegt."""
    texte = _mission_texte()

    def app(status):
        bericht = texte.decode_localization_report(json.dumps(status))
        assert bericht is not None
        return texte.localization_user_text(bericht, fresh=True)

    with waechter(BEHARRLICH) as lauf:
        fenster = _umsehen(lauf)
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        status = lauf.schritt(vollscan=False)
        rel = status['relocalization']
        assert status['phase'] == 'pausing' and rel['initial_start'] is True
        assert rel['persistent'] is True and rel['step_follows'] is True
        assert app(status) == (
            'Standort beim Start noch nicht gefunden. Amadeus sucht. Gleich '
            'dreht er sich oder fährt ein kurzes Stück vor, um sich '
            'umzusehen. Bitte etwas Platz lassen.')
        assert set(fenster) == {0}
        status = lauf.bis(lambda s: s['look_around']['window'], vollscan=False)
        assert status['relocalization']['step_follows'] is False
        assert app(status) == (
            'Amadeus sieht sich um: dreht sich oder fährt ein kurzes Stück '
            'vor (Schritt 1 von 6).')
        _knoten(lauf, window=1, result='turned')
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert app(status) is None
        assert status['relocalization']['look_around_step'] == 1      # verbraucht


def test_beharrlich_gesperrt_keine_ankuendigung_und_kein_fenster():
    """Das Fahrtor laesst nach NOT-AUS nichts mehr von selbst fahren; die App sagte
    trotzdem „Gleich dreht er sich“ (Gegenpruefung 22.12.2026)."""
    texte = _mission_texte()
    grund = 'nach NOT-AUS keine eigene Bewegung bis zum nächsten Auftrag'
    with waechter(BEHARRLICH) as lauf:
        fenster = _umsehen(lauf)
        _knoten(lauf, locked=grund)
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        for _ in range(150):                    # 30 s
            status = lauf.schritt(vollscan=False)
            assert status['relocalization']['step_follows'] is False
            if status['phase'] == 'needs_help':
                break
            if status['phase'] == 'searching':
                lauf.erschoepft()
        assert status['relocalization']['help_reason'] == 'look_around_locked'
        assert set(fenster) == {0}
        text = texte.localization_user_text(
            texte.decode_localization_report(json.dumps(status)), fresh=True)
        assert grund in text and 'sucht von selbst weiter' in text


def test_beharrlich_braucht_hilfe_ist_kein_ende():
    texte = _mission_texte()
    with waechter(BEHARRLICH) as lauf:
        fenster = _umsehen(lauf)
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        lauf.schritt(vollscan=False)
        status = _verbrauchen(lauf, 6)
        rel = status['relocalization']
        assert status['phase'] == 'needs_help' and rel['hold'] is True
        assert rel['help_reason'] == 'steps_used'
        bericht = texte.decode_localization_report(json.dumps(status))
        text = texte.localization_user_text(bericht, fresh=True)
        assert 'sucht von selbst weiter' in text
        assert 'Start beenden' not in text
        # Ohne Suche gibt eine spaete Annahme nichts frei.
        for _ in range(20):
            assert lauf.schritt(probe='confirmed')['ready'] is False
        _bis_auftrag(lauf, vollscan=False)
        status = lauf.status[-1]
        assert status['phase'] == 'needs_help'
        assert status['relocalization']['hold'] is False
        assert any('Suchauftrag 8 von 8' in z for z in lauf.logzeilen())
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        assert lauf.schritt(vollscan=False)['relocalization']['hold'] is True
        # Die naechste Suche findet ihn: Marken weg, dann erst die Freigabe.
        _bis_auftrag(lauf, vollscan=False)
        lauf.ereignisse.clear()
        status = lauf.bis(lambda s: s['ready'], probe='confirmed')
        assert status['phase'] == 'localized'
        arten = [ereignis[0] for ereignis in lauf.ereignisse
                 if ereignis != ('ready', False)]
        assert arten[0] != 'ready' and arten[-1] == 'ready'
        assert sorted(set(fenster)) == [0, 1, 2, 3, 4, 5, 6]


def test_beharrlich_abgelehnter_schritt_steht_mit_grund_im_status():
    with waechter(BEHARRLICH) as lauf:
        _umsehen(lauf)
        lauf.schritt(vollscan=False)
        lauf.erschoepft()
        lauf.schritt(vollscan=False)
        lauf.bis(lambda s: s['look_around']['window'], vollscan=False)
        _knoten(lauf, window=1, result='declined', reason='Drehbereich nicht frei')
        status = lauf.schritt(vollscan=False)
        rel = status['relocalization']
        assert status['phase'] == 'pausing' and rel['step_follows'] is False
        assert 'Drehbereich nicht frei' in rel['reason']
        _bis_auftrag(lauf, vollscan=False)
        assert lauf.status[-1]['phase'] == 'searching'


# ---------------------------------------------------------------------------
# Suchtreffer mit Belegen (several_views, KONZEPT 10.42)
# ---------------------------------------------------------------------------
BELEG = {'views': 2, 'turn_deg': 90.0, 'contradiction_max': 0.01,
         'occluded_max': 0.05, 'rival_margin': 0.04}


def _treffer_mit_beleg(lauf, **aenderung):
    guard = lauf.guard
    payload = json.loads(R.vollscan_status_angenommen(
        guard._global_fingerprint, guard._global_generation,
        guard._global_initialization_id))
    payload.update(score_ratio=1.02, rule='views', proof=dict(BELEG))
    payload.update(aenderung)
    guard._on_global_scan_status(lauf.String(data=json.dumps(payload)))


@pytest.mark.parametrize('schalter, aenderung, erwartet', [
    (True, {}, True),
    (True, {'proof': {**BELEG, 'rival_margin': 0.0}}, False),
    (True, {'proof': None}, False),
    (True, {'rule': 'neu'}, False),
    (False, {}, False)])
def test_treffer_mit_beleg_nur_mit_schalter_und_gueltigem_beleg(
        schalter, aenderung, erwartet):
    parameter = SCHALTER + (
        f'several_views:={"true" if schalter else "false"}',)
    with waechter(parameter) as lauf:
        lauf.schritt(vollscan=False)
        assert lauf.guard._global_state == 'scan_matching'
        lauf.zeit.now += 0.2
        lauf.eingaben(vollscan=False)
        _treffer_mit_beleg(lauf, **aenderung)
        lauf.takt()
        assert (lauf.guard._global_state == 'completed') is erwartet
        if not erwartet:
            for _ in range(20):
                lauf.zeit.now += 0.2
                lauf.eingaben(vollscan=False)
                _treffer_mit_beleg(lauf, **aenderung)
                lauf.probe('confirmed')
                assert lauf.takt()['ready'] is False


@pytest.mark.parametrize('wert', ["'true'", '1'])
def test_several_views_nur_als_wahrheitswert(wert):
    with pytest.raises(Exception) as fehler:
        with waechter(SCHALTER + (f'several_views:={wert}',)):
            pass
    assert 'several_views' in str(fehler.value)


def test_several_views_nur_mit_lagepruefung():
    with waechter(('several_views:=true',)) as lauf:
        assert lauf.guard._proof_holds is None

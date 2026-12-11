"""Lokalisierungswaechter am Knoten (Paket Wiederfinden, Stufe pruefen).

Commit 10 (W3): Mit continuous_pose_check:=true nimmt der Waechter die
laufende Lagepruefung des Lokalisierers als zusaetzliche Freigabebedingung.
Zwei widerlegte Proben in Folge sind ein Verlust; die Freigabe bleibt weg,
bis ein neuer Suchauftrag beginnt (Entscheidung 3.2). "Nicht pruefbar"
entzieht nur nach der Frist und ist nie ein Verlust (Entscheidung 3.12 a).
Die Bedingung kann eine Freigabe nur entziehen oder verweigern, nie
erteilen; jeder heutige Grund geht vor. Ohne Schalter bleibt alles wie heute
(Referenzen aus Commit 1).

Echte Knoten nur lokal und in einer eigenen Testdomaene; sie werden nicht
gedreht (kein spin). Zeit und ROS-Uhr sind gespielt, TF liegt im Puffer des
Knotens. Alle Daten sind erfunden.
"""

from contextlib import contextmanager
import json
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
# Stufe beobachten: Der Waechter laeuft wie mit aus (nur der Lokalisierer
# bekommt seinen Schalter); hier mit ausdruecklich gesetztem false.
BEOBACHTEN = ('continuous_pose_check:=false',)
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
}
STATUS_QOS = {'depth': 1, 'durability': 'TRANSIENT_LOCAL', 'history': 'KEEP_LAST',
              'reliability': 'RELIABLE'}
ODOM_QOS = {'depth': 20, 'durability': 'VOLATILE', 'history': 'KEEP_LAST',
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
        self.map_odom = (0.0, 0.0, 0.0)
        self.amcl_sender = 1
        guard._ready_publisher = SimpleNamespace(
            publish=lambda message: self.ready.append(bool(message.data)))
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

    def odometrie(self, *, x=None, y=None, v=None):
        from nav_msgs.msg import Odometry
        if x is not None:
            self.odom_xy = (x, self.odom_xy[1] if y is None else y)
        if v is not None:
            self.odom_v = v
        if not self.mit_schalter:
            return
        message = Odometry()
        message.header.frame_id = 'odom'
        message.pose.pose.position.x = float(self.odom_xy[0])
        message.pose.pose.position.y = float(self.odom_xy[1])
        message.pose.pose.orientation.w = 1.0
        message.twist.twist.linear.x = float(self.odom_v)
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
    assert R.schnittstelle_vergleichen(
        ist, referenz_waechter(), {'continuous_pose_check': False}) == []
    themen = {entry['thema'] for entry in ist['empfaenger'] + ist['sender']}
    for thema in ('/localization/pose_check_json', '/odom',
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


def test_waechter_sendet_nie_fahrbefehle_und_ruft_keinen_dienst():
    quelle = QUELLE.read_text(encoding='utf-8')
    assert 'Twist' not in quelle.split('class LocalizationGuard')[0].split(
        'from geometry_msgs.msg import')[1].split('\n')[0]
    assert '/reinitialize_global_localization' not in quelle
    assert 'create_client' not in quelle
    with R.EchterKnoten('localization_guard', SCHALTER) as node:
        ist = R.knoten_schnittstelle(node)
    assert not any('cmd_vel' in entry['thema'] for entry in ist['sender'])
    assert {entry['typ'] for entry in ist['sender']} == {
        'std_msgs/Bool', 'std_msgs/String'}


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

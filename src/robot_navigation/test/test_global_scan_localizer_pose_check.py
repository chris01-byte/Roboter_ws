"""Vollscan-Abgleich: laufende Lagepruefung (Paket Wiederfinden, Commit 3).

Nur mit continuous_pose_check:=true: Nach der eigenen Annahme schreibt der
Knoten je Takt ein Urteil auf /localization/pose_check_json. Ohne Schalter
bleibt alles wie heute (Referenzen aus Commit 1).

Echte Knoten nur lokal und in einer eigenen Testdomaene; sie werden nicht
gedreht. TF liegt in einem tf2-Puffer im Speicher, die Zeit ist gespielt.
Grundriss und Scans sind erfunden.
"""

from contextlib import contextmanager
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import referenz_werkzeug as R  # noqa: E402
from robot_navigation import global_scan_localizer as module  # noqa: E402
from robot_navigation.pose_check import compose  # noqa: E402

PAKET_QUELLE = Path(__file__).resolve().parents[1] / 'robot_navigation'
SCHALTER = ('continuous_pose_check:=true',)
NEUE_PARAMETER = {
    'continuous_pose_check': {'typ': 'BOOL', 'wert': True, 'read_only': False},
    'pose_check_status_topic': {
        'typ': 'STRING', 'wert': '/localization/pose_check_json',
        'read_only': False},
    'pose_check_period_s': {'typ': 'DOUBLE', 'wert': 0.5, 'read_only': False},
    'pose_check_amcl_pose_topic': {
        'typ': 'STRING', 'wert': '/amcl_pose', 'read_only': False},
    'pose_check_tolerance_m': {'typ': 'DOUBLE', 'wert': 0.3, 'read_only': False},
    'pose_check_tolerance_yaw_deg': {
        'typ': 'DOUBLE', 'wert': 12.0, 'read_only': False},
    'pose_check_tf_timeout_s': {'typ': 'DOUBLE', 'wert': 1.5, 'read_only': False},
    'several_views': {'typ': 'BOOL', 'wert': False, 'read_only': False},
    'settle_pose': {'typ': 'BOOL', 'wert': False, 'read_only': False},
}
STATUS_QOS = {'depth': 1, 'durability': 'TRANSIENT_LOCAL', 'history': 'KEEP_LAST',
              'reliability': 'RELIABLE'}
AMCL_QOS = {'depth': 10, 'durability': 'VOLATILE', 'history': 'KEEP_LAST',
            'reliability': 'RELIABLE'}
# Odometrie, mit der Amadeus steht; map->odom so, dass base_link in der
# Karte an der wahren Lage steht.
ODOM_LAGE = (3.6, 1.1, 0.4)


def invers(pose):
    x, y, yaw = pose
    cosine, sine = math.cos(yaw), math.sin(yaw)
    return (-(cosine * x + sine * y), -(-sine * x + cosine * y), -yaw)


KARTE_ZU_ODOM = compose(R.WAHRE_LAGE, invers(ODOM_LAGE))


def referenz_lokalisierer():
    return R.referenz_lesen('knoten_schnittstellen.json')[
        'global_scan_localizer/vorgabe']


# ---------------------------------------------------------------------------
# Schnittstelle
# ---------------------------------------------------------------------------
def test_ohne_schalter_nur_der_schalter_neu_und_aus():
    with R.EchterKnoten('global_scan_localizer') as node:
        ist = R.knoten_schnittstelle(node)
        assert node._continuous_pose_check is False
    soll = referenz_lokalisierer()
    assert R.schnittstelle_vergleichen(
        ist, soll, {'continuous_pose_check': False}) == []
    assert not any(name.startswith('pose_check_') for name in ist['parameter'])
    assert '/amcl_pose' not in {entry['thema'] for entry in ist['empfaenger']}


def test_mit_schalter_genau_die_neuen_themen_parameter_und_timer():
    with R.EchterKnoten('global_scan_localizer', SCHALTER) as node:
        ist = R.knoten_schnittstelle(node)
    soll = referenz_lokalisierer()
    assert ist['parameter'] == {**soll['parameter'], **NEUE_PARAMETER}
    neu_sender = [e for e in ist['sender'] if e not in soll['sender']]
    neu_empfaenger = [e for e in ist['empfaenger'] if e not in soll['empfaenger']]
    assert all(e in ist['sender'] for e in soll['sender'])
    assert all(e in ist['empfaenger'] for e in soll['empfaenger'])
    assert neu_sender == [{
        'thema': '/localization/pose_check_json', 'typ': 'std_msgs/String',
        'qos': STATUS_QOS}]
    assert neu_empfaenger == [{
        'thema': '/amcl_pose', 'typ': 'geometry_msgs/PoseWithCovarianceStamped',
        'qos': AMCL_QOS}]
    assert sorted(ist['timer_s']) == sorted(soll['timer_s'] + [0.5])
    assert ist['dienste'] == soll['dienste'] and ist['kunden'] == soll['kunden']
    # Weiterhin genau ein Sender fuer Startlagen, keiner fuer Fahrbefehle.
    themen = {entry['thema'] for entry in ist['sender']}
    assert '/initialpose' in themen
    assert not any('cmd_vel' in thema for thema in themen)


def test_toleranz_und_tf_frist_sind_die_des_waechters():
    waechter = R.referenz_lesen('knoten_schnittstellen.json')[
        'localization_guard/vorgabe']['parameter']
    assert NEUE_PARAMETER['pose_check_tolerance_m']['wert'] == (
        waechter['global_scan_maximum_seed_error_m']['wert'])
    assert NEUE_PARAMETER['pose_check_tolerance_yaw_deg']['wert'] == (
        waechter['global_scan_maximum_seed_yaw_deg']['wert'])
    assert NEUE_PARAMETER['pose_check_tf_timeout_s']['wert'] == (
        waechter['tf_timeout_s']['wert'])
    # Grenzen der Pruefung: die vorhandenen des Starts, keine eigene Kopie.
    lokalisierer = referenz_lokalisierer()['parameter']
    for name in ('minimum_score', 'minimum_endpoint_ratio', 'minimum_scan_points',
                 'scan_timeout_s'):
        assert name in lokalisierer
        assert not any(name in neu for neu in NEUE_PARAMETER)


@pytest.mark.parametrize('wert', ["'true'", '1'])
def test_schalter_nur_als_wahrheitswert(wert):
    with pytest.raises(Exception) as fehler:
        with R.EchterKnoten('global_scan_localizer',
                            (f'continuous_pose_check:={wert}',)):
            pass
    assert 'continuous_pose_check' in str(fehler.value)


def test_status_der_suche_wie_heute_exhausted_nur_mit_schalter():
    soll = R.referenz_lesen('lokalisierer_ablauf.json')['schritte']
    with R.EchterKnoten('global_scan_localizer', SCHALTER) as node:
        ist = R.lokalisierer_ablauf(node)
    assert [s['schritt'] for s in ist] == [s['schritt'] for s in soll]
    erschoepft = []
    ergebnis_versuche = []
    for heute, jetzt in zip(soll, ist):
        assert jetzt['startlage'] == heute['startlage'], heute['schritt']
        assert jetzt['log'] == heute['log'], heute['schritt']
        assert len(jetzt['status']) == len(heute['status'])
        for alt, neu in zip(heute['status'], jetzt['status']):
            if alt.get('state') == 'accepted':
                assert neu == alt          # bytegleich bis auf die Wanduhr
                continue
            neu = dict(neu)
            erschoepft.append((neu['state'], neu['attempt'], neu.pop('exhausted')))
            versuch = neu.pop('result_attempt')
            ergebnis_versuche.append((heute['schritt'], neu['attempt'], versuch))
            # Werte eines Ergebnisses gehoeren zu einem Versuch dieses
            # Auftrags; ohne Ergebnis keine Werte.
            assert (versuch is None) == ('score' not in neu), heute['schritt']
            assert versuch is None or 1 <= versuch <= neu['attempt']
            assert neu == alt, heute['schritt']
    # Erster Auftrag: Ergebnis des ersten Versuchs. Zweiter Auftrag: Der erste
    # Versuch bringt ein Ergebnis, alle weiteren scheitern mit zu wenigen
    # Punkten. Die Werte im erschoepften Status stammen also vom ersten
    # Versuch, nicht vom letzten (offener Punkt der Nachbesserung).
    assert ('auftrag_erster_treffer', 1, 1) in ergebnis_versuche
    assert ('neuer_auftrag_ohne_frischen_scan', 1, 1) in ergebnis_versuche
    assert ('zu_wenige_punkte_3', 5, 1) in ergebnis_versuche
    assert ('zu_wenige_punkte_4', 5, 1) in ergebnis_versuche
    assert not any(
        'result_attempt' in payload for schritt in soll
        for payload in schritt['status'])
    assert {wert for _, _, wert in erschoepft} == {True, False}
    # Befund 2 der Gegenpruefung: erst das Ergebnis des letzten Versuchs
    # erschoepft den Auftrag; solange er rechnet ('searching', auch beim
    # letzten Versuch), nie.
    letzter = 5                                   # maximum_attempts_per_reset
    assert ('searching', letzter, False) in erschoepft
    assert ('searching', letzter, True) not in erschoepft
    assert not any(zustand == 'searching' and wert for zustand, _, wert in erschoepft)
    assert ('rejected', letzter, True) in erschoepft
    # Ohne Schalter erscheint das Feld nie (Commit-1-Referenz).
    assert not any(
        'exhausted' in payload for schritt in soll for payload in schritt['status'])


# ---------------------------------------------------------------------------
# Ablauf mit gespielter Zeit
# ---------------------------------------------------------------------------
class Lauf:
    """Echter Knoten mit Schalter, Karte, Laser-TF und Odometrie im Puffer."""

    def __init__(self, node):
        self.node = node
        self.zeit = R.SpielZeit(300.0)
        self.uhr = R.SpielRosUhr(self.zeit)
        self.proben = []
        self.status = []
        self.startlagen = []
        node._pose_check_publisher = SimpleNamespace(
            publish=lambda message: self.proben.append(json.loads(message.data)))
        node._status_publisher = SimpleNamespace(publish=self.status.append)
        node._initialpose_publisher = SimpleNamespace(publish=self.startlagen.append)
        node.get_clock = lambda: self.uhr
        node.get_logger = lambda: R.LogRecorder()
        node._tf_buffer.set_transform_static(
            R.tf_nachricht('base_link', 'laser_frame', R.LASER_X_M, 0.0, 0.0, 0),
            'test')
        self.grid = R.erfundener_grundriss()
        self.odom_bis = None
        self.stempel = 0

    def ns(self, offset_s=0.0):
        return self.uhr.nanoseconds(offset_s)

    def odometrie(self, bis_offset_s=0.0, pose=ODOM_LAGE):
        """odom->base_link alle 0,05 s bis jetzt + bis_offset_s."""
        ende = self.ns(bis_offset_s)
        start = self.ns(-3.0) if self.odom_bis is None else self.odom_bis
        stamp = start
        while stamp <= ende:
            self.node._tf_buffer.set_transform(
                R.tf_nachricht('odom', 'base_link', *pose, stamp), 'test')
            stamp += 50_000_000
        self.odom_bis = stamp

    def karte_zu_odom(self, pose=KARTE_ZU_ODOM, stamp_ns=None):
        # AMCL datiert map->odom um transform_tolerance (1,0 s) voraus.
        stamp_ns = self.ns(1.0) if stamp_ns is None else stamp_ns
        self.node._tf_buffer.set_transform(
            R.tf_nachricht('map', 'odom', *pose, stamp_ns), 'test')

    def amcl(self, karte_zu_odom=KARTE_ZU_ODOM, stamp_ns=None, frame='map'):
        stamp_ns = self.ns(-0.1) if stamp_ns is None else stamp_ns
        x, y, yaw = compose(karte_zu_odom, ODOM_LAGE)
        message = R.amcl_pose(x, y, yaw, frame=frame)
        message.header.stamp.sec = stamp_ns // 1_000_000_000
        message.header.stamp.nanosec = stamp_ns % 1_000_000_000
        self.node._on_amcl_pose(message)
        return message.header.stamp

    def scan(self, offset_s=-0.05, lage=R.WAHRE_LAGE):
        self.stempel += 1
        stamp = self.ns(offset_s) + self.stempel
        self.node._on_scan(R.scan_nachricht(self.grid, lage, stamp_ns=stamp))
        return stamp

    def annehmen(self, generation=1, request_id='1' * 32):
        """Echter Vollscan-Auftrag bis zur Annahme (zwei Treffer)."""
        from std_msgs.msg import String
        node = self.node
        node._on_map(R.karten_nachricht(self.grid))
        node._on_guard_status(String(data=R.guard_status_auftrag(
            R.KARTE_A, generation, request_id)))
        for _ in range(2):
            self.zeit.now += 2.1
            self.scan()
            node._tick()
        assert node._accepted_payload is not None

    def probe(self):
        before = len(self.proben)
        self.node._pose_check_tick()
        return self.proben[-1] if len(self.proben) > before else None


@contextmanager
def lauf(parameters=SCHALTER):
    with R.EchterKnoten('global_scan_localizer', parameters) as node:
        spiel = Lauf(node)
        with mock.patch.object(module, 'time', spiel.zeit):
            yield spiel


def bereit(spiel):
    """Annahme, Odometrie, map->odom und AMCL-Pose passend zur wahren Lage."""
    spiel.annehmen()
    spiel.odometrie()
    spiel.karte_zu_odom()
    return spiel.amcl()


def test_probe_nur_nach_eigener_annahme_neue_bindung_von_vorn():
    from std_msgs.msg import String
    with lauf() as spiel:
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.amcl()
        spiel.scan()
        assert spiel.probe() is None                  # ohne Auftrag
        spiel.node._on_map(R.karten_nachricht(spiel.grid))
        spiel.node._on_guard_status(String(data=R.guard_status_auftrag(
            R.KARTE_A, 1, '1' * 32)))
        assert spiel.probe() is None                  # Auftrag, keine Annahme
        spiel.annehmen()
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.amcl()
        erste = spiel.probe()
        spiel.zeit.now += 0.5
        spiel.odometrie()
        spiel.scan()
        zweite = spiel.probe()
        assert [erste['sequence'], zweite['sequence']] == [1, 2]
        for probe in (erste, zweite):
            assert probe['map_fingerprint'] == R.KARTE_A
            assert probe['global_initialization_generation'] == 1
            assert probe['global_initialization_id'] == '1' * 32
        # Neue Bindung: keine Probe bis zur neuen Annahme, Folge und gemerkte
        # AMCL-Pose von vorn.
        spiel.node._on_guard_status(String(data=R.guard_status_auftrag(
            R.KARTE_A, 2, '2' * 32)))
        assert spiel.node._amcl_sample is None
        assert spiel.probe() is None
        spiel.annehmen(generation=2, request_id='2' * 32)
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.amcl()
        dritte = spiel.probe()
        assert dritte['sequence'] == 1
        assert dritte['global_initialization_generation'] == 2


def test_richtige_lage_bestaetigt_mit_stempeln():
    with lauf() as spiel:
        amcl_stamp = bereit(spiel)
        scan_stamp = spiel.scan()
        probe = spiel.probe()
    assert probe['ok'] is True and probe['schema_version'] == 1
    assert (probe['verdict'], probe['path']) == ('confirmed', 'direct')
    assert probe['amcl_pose_stamp'] == {
        'sec': int(amcl_stamp.sec), 'nanosec': int(amcl_stamp.nanosec)}
    assert probe['scan_stamp'] == {
        'sec': scan_stamp // 1_000_000_000, 'nanosec': scan_stamp % 1_000_000_000}
    pose = probe['pose']
    assert (pose['x_m'], pose['y_m'], pose['yaw_rad']) == pytest.approx(
        R.WAHRE_LAGE, abs=1e-9)
    assert probe['rays'] == 720 and probe['valid_scan_points'] == 720
    assert probe['compute_ms'] >= 0.0
    for key in ('score_at_pose', 'endpoint_within_0_15_m_ratio', 'hits',
                'occluded', 'contradicting', 'supported_ratio',
                'informative_points', 'offset_m', 'offset_yaw_deg',
                'at_window_edge', 'edge_margin', 'score_best', 'best',
                'map_to_odom_stamp', 'reason', 'time'):
        assert key in probe


def test_lagegrundlage_nie_alte_nie_gemischte_lage():
    """AMCL datiert map->odom 1,0 s voraus: alte Korrektur 0 m, neue 2 m."""
    with lauf() as spiel:
        spiel.annehmen()
        spiel.odometrie(bis_offset_s=0.5)
        alt = (0.0, 0.0, 0.0)                      # Lage 2 m neben der wahren
        s0 = spiel.ns(-0.2)
        # AMCL sendet die alte Korrektur mit jedem Scan neu (je + 1,0 s).
        for schritt in range(10, -1, -1):
            spiel.karte_zu_odom(
                alt, stamp_ns=s0 + 1_000_000_000 - schritt * 100_000_000)
        spiel.amcl(alt, stamp_ns=s0)
        spiel.scan()
        vorher = spiel.probe()
        assert vorher['ok'] is True
        assert (vorher['pose']['x_m'], vorher['pose']['y_m']) == pytest.approx(
            ODOM_LAGE[:2], abs=1e-9)
        assert vorher['verdict'] == 'refuted'
        # Neue AMCL-Pose, map->odom noch die alte (mit juengerem Stempel).
        spiel.zeit.now += 0.3
        s1 = spiel.ns(-0.05)
        spiel.amcl(KARTE_ZU_ODOM, stamp_ns=s1)
        assert s0 + 1_000_000_000 > s1
        spiel.scan(offset_s=-0.02)
        zwischen = spiel.probe()
        assert zwischen['ok'] is False and zwischen['verdict'] == 'skipped'
        assert zwischen['reason'] == 'map->odom gehoert nicht zur juengsten AMCL-Pose'
        # Neue map->odom (Stempel s1 + 1,0 s). Eine Abfrage zum Scanstempel
        # liefert noch die alte Korrektur, kurz vor dem neuen Stempel eine
        # gemischte, die es nie gab.
        spiel.karte_zu_odom(KARTE_ZU_ODOM, stamp_ns=s1 + 1_000_000_000)
        scan_stamp = spiel.scan(offset_s=-0.01)
        from rclpy.time import Time

        def abfrage(stamp):
            return compose(module.transform_pose(
                spiel.node._tf_buffer.lookup_transform(
                    'map', 'odom', Time(nanoseconds=stamp))), ODOM_LAGE)

        zum_scanstempel = abfrage(scan_stamp)
        gemischt = abfrage(s0 + 1_200_000_000)
        nachher = spiel.probe()
    assert nachher['ok'] is True and nachher['verdict'] == 'confirmed'
    pose = (nachher['pose']['x_m'], nachher['pose']['y_m'], nachher['pose']['yaw_rad'])
    assert pose == pytest.approx(R.WAHRE_LAGE, abs=1e-9)
    assert nachher['amcl_pose_stamp'] == {
        'sec': s1 // 1_000_000_000, 'nanosec': s1 % 1_000_000_000}
    # Gegenprobe im selben Puffer: zum Scanstempel die alte Lage, dazwischen
    # eine gemischte; die Probe wertet keine von beiden.
    assert zum_scanstempel[:2] == pytest.approx(ODOM_LAGE[:2], abs=1e-9)
    assert math.dist(gemischt[:2], R.WAHRE_LAGE[:2]) > 0.1
    assert math.dist(gemischt[:2], ODOM_LAGE[:2]) > 0.1


def test_ausgesetzt_bei_alten_oder_fehlenden_eingaengen():
    with lauf() as spiel:
        bereit(spiel)
        spiel.scan()
        spiel.zeit.now += 0.8                       # Scan 0,8 s alt
        alt = spiel.probe()
        assert (alt['ok'], alt['verdict']) == (False, 'skipped')
        assert alt['reason'] == 'Frischer normalisierter LiDAR-Scan fehlt'
        # Derselbe Scan wird nicht zweimal geprueft.
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.scan()
        assert spiel.probe()['ok'] is True
        noch_einmal = spiel.probe()
        assert noch_einmal['reason'] == 'Kein neuer Scan seit der letzten Pruefung'
        # Scan juenger als die Odometrie, vorher kein brauchbarer Scan.
        spiel.zeit.now += 1.0
        spiel.karte_zu_odom()
        spiel.node._previous_scan = None
        spiel.scan(offset_s=0.5)
        spiel.node._previous_scan = None
        ohne_odom = spiel.probe()
        assert ohne_odom['reason'] == 'odom->base_link zum Scanstempel fehlt'


def test_vorigen_scan_pruefen_wenn_tf_zum_juengsten_fehlt():
    with lauf() as spiel:
        bereit(spiel)
        voriger = spiel.scan(offset_s=-0.10)
        spiel.scan(offset_s=0.4)                    # Odometrie reicht nicht so weit
        probe = spiel.probe()
    assert probe['ok'] is True
    assert probe['scan_stamp'] == {
        'sec': voriger // 1_000_000_000, 'nanosec': voriger % 1_000_000_000}


def test_nach_einem_neueren_scan_nie_wieder_ein_aelterer():
    # Befund 7 der Gegenpruefung: der juengste Scan ist geprueft, ein neuer
    # kam nicht; der vorige (aeltere) Scan ist noch frisch und hat TF. Frueher
    # wurde er dann geprueft, die Stempel der Proben stiegen nicht mehr.
    def ns(stempel):
        return stempel['sec'] * 1_000_000_000 + stempel['nanosec']

    with lauf() as spiel:
        bereit(spiel)
        aelter = spiel.scan(offset_s=-0.10)
        neuer = spiel.scan(offset_s=-0.05)
        erste = spiel.probe()
        assert erste['ok'] is True and ns(erste['scan_stamp']) == neuer
        spiel.zeit.now += 0.2                      # beide noch unter 0,75 s alt
        zweite = spiel.probe()
        assert (zweite['ok'], zweite['verdict']) == (False, 'skipped')
        assert zweite['reason'] == 'Kein neuer Scan seit der letzten Pruefung'
        assert 'scan_stamp' not in zweite
        assert aelter < neuer
        # Ein neuer Scan wird wieder geprueft; die Stempel steigen.
        spiel.odometrie()
        dritter = spiel.scan()
        dritte = spiel.probe()
        assert dritte['ok'] is True and ns(dritte['scan_stamp']) == dritter > neuer


def test_map_odom_fehlt_oder_stempel_unplausibel():
    with lauf() as spiel:
        spiel.annehmen()
        spiel.odometrie()
        spiel.amcl()
        spiel.scan()
        assert spiel.probe()['reason'].startswith('map->odom nicht verfuegbar')
        spiel.karte_zu_odom(stamp_ns=spiel.ns(-1.6))
        spiel.amcl(stamp_ns=spiel.ns(-2.6))
        probe = spiel.probe()
        assert probe['verdict'] == 'skipped'
        assert probe['reason'] == 'map->odom-Zeitstempel ist unplausibel (1.60 s)'


def test_amcl_pose_fehlt_falscher_frame_oder_ohne_odometrie():
    with lauf() as spiel:
        spiel.annehmen()
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.scan()
        assert spiel.probe()['reason'] == 'AMCL-Pose fehlt'
        spiel.amcl(frame='odom')
        assert spiel.probe()['reason'] == 'AMCL-Pose fehlt'
        spiel.amcl(stamp_ns=spiel.ns(0.5))          # Odometrie dazu fehlt noch
        assert spiel.probe()['reason'] == 'Odometrie zum Stempel der AMCL-Pose fehlt'
        # Sobald die Odometrie zum Stempel da ist, kommt die Probe.
        spiel.zeit.now += 0.6
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.scan()
        assert spiel.probe()['ok'] is True


def test_rechenfehler_ist_ausgesetzt_nie_bestaetigt():
    def kaputt(*args, **kwargs):
        raise ValueError('Laserpunkte enthalten nicht endliche Werte')

    with lauf() as spiel:
        bereit(spiel)
        spiel.scan()
        with mock.patch.object(module, 'check_pose', kaputt):
            probe = spiel.probe()
    assert (probe['ok'], probe['verdict']) == (False, 'skipped')
    assert probe['reason'].startswith('Lagepruefung nicht berechenbar')


def test_mapscorer_je_kartennachricht_einmal():
    with lauf() as spiel:
        bereit(spiel)
        gebaut = []
        original = module.MapScorer

        def zaehlen(*args, **kwargs):
            gebaut.append(1)
            return original(*args, **kwargs)

        with mock.patch.object(module, 'MapScorer', zaehlen):
            for _ in range(3):
                spiel.zeit.now += 0.5
                spiel.odometrie()
                spiel.karte_zu_odom()
                spiel.scan()
                assert spiel.probe()['ok'] is True
            assert len(gebaut) == 1
            spiel.node._on_map(R.karten_nachricht(spiel.grid))
            spiel.scan()
            assert spiel.probe()['ok'] is True
            assert len(gebaut) == 2


def test_versetzt_widerlegt():
    with lauf() as spiel:
        bereit(spiel)
        # Amadeus steht 0,6 m weiter, Odometrie und AMCL merken nichts.
        spiel.scan(lage=(R.WAHRE_LAGE[0] + 0.6, R.WAHRE_LAGE[1] + 0.3, R.WAHRE_LAGE[2]))
        probe = spiel.probe()
    assert probe['ok'] is True and probe['verdict'] == 'refuted'


def test_waechter_liest_die_echten_proben_mit_dem_dekodierer():
    """Vertrag Lokalisierer -> Waechter (Commit 4): Was der Knoten schreibt,
    liest decode_pose_check; gebunden an Auftrag und Mindeststempel."""
    from robot_navigation.localization_contract import decode_pose_check

    def lesen(probe, mindeststempel):
        return decode_pose_check(
            json.dumps(probe), expected_fingerprint=R.KARTE_A,
            expected_generation=1, expected_initialization_id='1' * 32,
            minimum_amcl_pose_stamp_ns=mindeststempel)

    with lauf() as spiel:
        amcl_stamp = bereit(spiel)
        mindeststempel = int(amcl_stamp.sec) * 1_000_000_000 + int(
            amcl_stamp.nanosec)
        scan_stamp = spiel.scan()
        bestaetigt = spiel.probe()
        spiel.zeit.now += 0.8                       # Scan zu alt: ausgesetzt
        ausgesetzt = spiel.probe()
        spiel.odometrie()
        spiel.karte_zu_odom()
        spiel.scan(lage=(R.WAHRE_LAGE[0] + 0.6, R.WAHRE_LAGE[1] + 0.3,
                         R.WAHRE_LAGE[2]))
        widerlegt = spiel.probe()
    sample, error = lesen(bestaetigt, mindeststempel)
    assert error is None
    assert (sample.verdict, sample.scan_stamp_ns, sample.amcl_pose_stamp_ns) == (
        'confirmed', scan_stamp, mindeststempel)
    assert sample.sequence == bestaetigt['sequence']
    sample, error = lesen(ausgesetzt, mindeststempel)
    assert error is None and sample.verdict == 'skipped'
    assert sample.reason == 'Frischer normalisierter LiDAR-Scan fehlt'
    sample, error = lesen(widerlegt, mindeststempel)
    assert error is None and sample.verdict == 'refuted'
    # Eine Probe zu einer AMCL-Pose vor dem bestaetigten Treffer zaehlt nicht.
    sample, error = lesen(bestaetigt, mindeststempel + 1)
    assert sample is None and 'vor dem bestaetigten' in error


# ---------------------------------------------------------------------------
# Angaben fuer Stufe suchen (Entscheidungen 3.11 und 3.12 a)
# ---------------------------------------------------------------------------
def _lage_pruefen(spiel, lage, scan_lage=None):
    """Probe an einer geglaubten Lage; der Scan entsteht an scan_lage."""
    karte_zu_odom = compose(lage, invers(ODOM_LAGE))
    spiel.karte_zu_odom(karte_zu_odom)
    spiel.amcl(karte_zu_odom)
    spiel.scan(lage=lage if scan_lage is None else scan_lage)
    return spiel.probe()


def test_lagepruefung_meldet_ob_die_suche_die_lage_zuliesse():
    from robot_navigation.global_scan_matcher import ROBOT_CLEARANCE_M
    with lauf() as spiel:
        bereit(spiel)
        spiel.scan()
        frei = spiel.probe()
        # Freie Zelle 0,15 m vor der Wand (unter der Grenze der Suche),
        # Scan passt: Lage bestaetigt, Suche hier nicht moeglich (wie in
        # einer engen Tuer, K-6k).
        spiel.zeit.now += 0.5
        spiel.odometrie()
        eng = _lage_pruefen(spiel, (0.5, 1.5, 0.0))
        # Lage in der Wand und ausserhalb der Karte: widerlegt, und ueber den
        # Ort, an dem Amadeus steht, sagt sie nichts.
        spiel.zeit.now += 0.5
        spiel.odometrie()
        wand = _lage_pruefen(spiel, (0.3, 1.5, 0.0), scan_lage=R.WAHRE_LAGE)
        spiel.zeit.now += 0.5
        spiel.odometrie()
        aussen = _lage_pruefen(spiel, (-1.0, -1.0, 0.0), scan_lage=R.WAHRE_LAGE)
    assert (frei['verdict'], frei['search_possible_here']) == ('confirmed', True)
    assert frei['search_clearance_m'] >= ROBOT_CLEARANCE_M
    assert (eng['verdict'], eng['search_possible_here']) == ('confirmed', False)
    assert 0.0 < eng['search_clearance_m'] < ROBOT_CLEARANCE_M
    assert wand['verdict'] == 'refuted' and 'belegten' in wand['reason']
    assert aussen['verdict'] == 'refuted' and 'ausserhalb' in aussen['reason']
    for probe in (wand, aussen):
        assert probe['search_possible_here'] is None
        assert probe['search_clearance_m'] is None


def test_suche_hier_moeglich_mit_derselben_grenze_wie_die_suche():
    from robot_navigation.global_scan_matcher import MapScorer
    import numpy as np
    grid = R.erfundener_grundriss()
    scorer = MapScorer(grid, R.RASTER_M, 0.0, 0.0, 0.0)
    zufall = np.random.default_rng(7)
    gezaehlt = {True: 0, False: 0, None: 0}
    for x, y in zufall.uniform(-0.2, 4.7, size=(400, 2)):
        moeglich, freiraum = module.search_admits_pose(scorer, x, y)
        gezaehlt[moeglich] += 1
        erwartet = bool(scorer.valid_base_poses(np.array([x]), np.array([y]))[0])
        if moeglich is None:
            assert freiraum is None and not erwartet
        else:
            assert moeglich == erwartet
            assert freiraum > 0.0
    assert all(anzahl > 20 for anzahl in gezaehlt.values()), gezaehlt
    # Ohne Schalter kennt der Status der Lagepruefung das Feld nicht (es gibt
    # ihn dann gar nicht); der Startpfad bleibt unberuehrt.
    quelle = (PAKET_QUELLE / 'global_scan_matcher.py').read_text(encoding='utf-8')
    assert 'search_admits_pose' not in quelle


def test_letzter_versuch_mit_ausnahme_traegt_nicht_das_ergebnis_eines_frueheren():
    """Status nennt den Versuch, aus dem score und Quote stammen."""
    from std_msgs.msg import String
    schlecht = SimpleNamespace(
        best=SimpleNamespace(score=0.6, endpoint_within_0_15_m_ratio=0.7,
                             x_m=1.0, y_m=1.0, yaw_rad=0.0),
        score_ratio=1.05, valid_scan_points=720)

    def letzter_status(spiel):
        return json.loads(spiel.status[-1].data)

    with lauf() as spiel:
        node = spiel.node
        node._on_map(R.karten_nachricht(spiel.grid))
        node._on_guard_status(String(data=R.guard_status_auftrag(
            R.KARTE_A, 1, '1' * 32)))
        node._tick()
        assert letzter_status(spiel)['result_attempt'] is None
        with mock.patch.object(module, 'search_global_pose',
                               lambda *args, **kwargs: schlecht):
            for versuch in range(1, 5):
                spiel.zeit.now += 2.1
                spiel.scan()
                node._tick()
                status = letzter_status(spiel)
                assert (status['attempt'], status['result_attempt']) == (
                    versuch, versuch)
                assert status['score'] == 0.6 and status['exhausted'] is False
            # Fuenfter (letzter) Versuch: zu wenige Punkte, kein Ergebnis.
            spiel.zeit.now += 2.1
            spiel.stempel += 1
            node._on_scan(R.scan_nachricht(
                spiel.grid, R.WAHRE_LAGE, stamp_ns=spiel.ns(-0.05) + spiel.stempel,
                valid=100))
            node._tick()
        status = letzter_status(spiel)
        assert (status['state'], status['attempt'], status['exhausted']) == (
            'rejected', 5, True)
        assert 'gueltige Scanpunkte' in status['reason']
        # Die Werte stehen wie heute weiter im Status, gehoeren aber zum
        # vierten Versuch.
        assert status['score'] == 0.6
        assert status['result_attempt'] == 4
        spiel.zeit.now += 0.2
        node._tick()
        status = letzter_status(spiel)
        assert status['reason'] == 'Kein eindeutiger Treffer nach 5 Versuchen'
        assert (status['attempt'], status['result_attempt']) == (5, 4)
        # Neuer Auftrag: von vorn, ohne Ergebnis.
        node._on_guard_status(String(data=R.guard_status_auftrag(
            R.KARTE_A, 2, '2' * 32)))
        node._tick()
        status = letzter_status(spiel)
        assert status['result_attempt'] is None and 'score' not in status

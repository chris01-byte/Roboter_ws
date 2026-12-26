"""Suchknoten: mehrere Ansichten, letzter Ort, Nachruecken (KONZEPT 10.42).

Echter Knoten wie in test_global_scan_localizer_pose_check (nicht gedreht, TF
im Speicher, gespielte Zeit); Grundrisse und Scans sind erfunden.
"""

from dataclasses import replace
import json
import math
from pathlib import Path
import sys
from unittest import mock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lage_testdaten as lt  # noqa: E402
import referenz_werkzeug as R  # noqa: E402
from robot_navigation import global_scan_localizer as module  # noqa: E402
from robot_navigation import multi_view_match as mv  # noqa: E402
from robot_navigation import pose_settle as ps  # noqa: E402
from robot_navigation import search_proof as sp  # noqa: E402
from robot_navigation.global_scan_matcher import MapScorer  # noqa: E402
from robot_navigation.localization_contract import (  # noqa: E402
    decode_global_scan_match,
)
from robot_navigation.pose_check import compose, normalize_angle  # noqa: E402
from test_global_scan_localizer_pose_check import (  # noqa: E402
    NEUE_PARAMETER,
    ODOM_LAGE,
    SCHALTER,
    bereit,
    invers,
    lauf,
)

ANSICHTEN = SCHALTER + ('several_views:=true',)
NACHRUECKEN = SCHALTER + ('settle_pose:=true',)
RASTER = 0.05


# ---------------------------------------------------------------------------
# Schnittstelle
# ---------------------------------------------------------------------------
def _schnittstelle(parameter):
    with R.EchterKnoten('global_scan_localizer', parameter) as node:
        return R.knoten_schnittstelle(node)


def test_ansichten_bringen_keine_neuen_themen():
    ohne, mit = _schnittstelle(SCHALTER), _schnittstelle(ANSICHTEN)
    assert mit['parameter'].pop('several_views')['wert'] is True
    assert ohne['parameter'].pop('several_views')['wert'] is False
    assert mit == ohne


def test_nachruecken_hoert_nur_den_missionsstatus():
    ohne, mit = _schnittstelle(SCHALTER), _schnittstelle(NACHRUECKEN)
    neu = [e for e in mit['empfaenger'] if e not in ohne['empfaenger']]
    assert [entry['thema'] for entry in neu] == ['/mission_manager/status_json']
    assert mit['sender'] == ohne['sender'] and mit['timer_s'] == ohne['timer_s']
    assert set(mit['parameter']) - set(NEUE_PARAMETER) - set(
        ohne['parameter']) == {
            'settle_mission_status_topic', 'settle_mission_timeout_s'}
    assert mit['parameter']['settle_mission_timeout_s']['wert'] == 1.0


@pytest.mark.parametrize('name', ['several_views', 'settle_pose'])
@pytest.mark.parametrize('wert', ["'true'", '1'])
def test_schalter_nur_als_wahrheitswert(name, wert):
    with pytest.raises(Exception) as fehler:
        with R.EchterKnoten(
                'global_scan_localizer', SCHALTER + (f'{name}:={wert}',)):
            pass
    assert name in str(fehler.value)


def test_ohne_lagepruefung_keiner_der_schalter():
    with R.EchterKnoten('global_scan_localizer', (
            'several_views:=true', 'settle_pose:=true')) as node:
        assert node._several_views is False and node._settle is None
        assert not node.has_parameter('several_views')


# ---------------------------------------------------------------------------
# Suche mit mehreren Ansichten und letztem Ort
# ---------------------------------------------------------------------------
class Suche:
    """Mehrdeutiger Ort in einem erfundenen Grundriss mit verstellten Dingen."""

    def __init__(self, spiel, name='a', saat=0):
        self.spiel, self.node = spiel, spiel.node
        self.gitter = lt.GRUNDRISSE[name](RASTER)
        scorer = MapScorer(self.gitter, RASTER, 0.0, 0.0)
        rows, columns = np.nonzero(
            (self.gitter == 0) & (scorer.clearance >= 0.45))
        self.rng = np.random.default_rng(saat)
        index = self.rng.integers(rows.size)
        self.lage = (
            (columns[index] + 0.5) * RASTER, (rows[index] + 0.5) * RASTER,
            float(self.rng.uniform(-3, 3)))
        self.welt = lt.verstellt(
            self.gitter, RASTER, self.rng, 6, 4, meide=((*self.lage[:2], 0.45),))
        self.odom = (12.0, -3.0, 2.2)      # beliebiger Rahmen der Odometrie
        self.nummer = 0
        self.karte()

    def karte(self):
        self.node._on_map(R.karten_nachricht(self.gitter, RASTER))

    def drehen(self, winkel=math.pi / 2, weg=0.0, geschoben=False):
        """Echte Bewegung; geschoben: Raeder und Kreisel merken nichts."""
        schritt = (weg, 0.0, winkel)
        self.lage = compose(self.lage, schritt)
        if not geschoben:
            self.odom = compose(self.odom, schritt)

    def auftrag(self, **status):
        self.nummer += 1
        self.kennung = f'{self.nummer:032x}'
        self.waechter_status(**status)
        assert self.node._target == (R.KARTE_A, self.nummer, self.kennung)

    def waechter_status(self, **status):
        from std_msgs.msg import String
        payload = json.loads(R.guard_status_auftrag(
            R.KARTE_A, self.nummer, self.kennung))
        payload.update(status)
        self.node._on_guard_status(String(data=json.dumps(payload)))

    def scannen(self):
        from sensor_msgs.msg import LaserScan
        punkte = lt.scan(self.welt, RASTER, self.lage, self.rng)
        schritt = 2.0 * math.pi / lt.STRAHLEN
        index = np.rint(np.arctan2(
            punkte[:, 1], punkte[:, 0]) % (2.0 * math.pi) / schritt)
        ranges = np.full(lt.STRAHLEN, np.inf)
        ranges[index.astype(int) % lt.STRAHLEN] = np.hypot(*punkte.T)
        stamp = self.spiel.ns(-0.05)
        message = LaserScan()
        message.header.frame_id = 'laser_frame'
        message.header.stamp.sec = stamp // 1_000_000_000
        message.header.stamp.nanosec = stamp % 1_000_000_000
        message.angle_increment = schritt
        message.range_min, message.range_max = 0.02, 25.0
        message.ranges = [float(value) for value in ranges]
        self.spiel.odometrie(pose=self.odom)
        self.node._on_scan(message)

    def versuch(self):
        self.spiel.zeit.now += 2.1
        self.scannen()
        self.node._tick()
        return json.loads(self.spiel.status[-1].data)

    def bis_angenommen(self, hoechstens):
        for _ in range(hoechstens):
            status = self.versuch()
            if status['state'] == 'accepted':
                return status
        raise AssertionError(status)

    def bestaetigen(self):
        """map->odom wie nach der Annahme, dann eine Lagepruefung."""
        karte_zu_odom = compose(self.lage, invers(self.odom))
        self.spiel.karte_zu_odom(karte_zu_odom)
        message = R.amcl_pose(*self.lage)
        stamp = self.spiel.ns(-0.1)
        message.header.stamp.sec = stamp // 1_000_000_000
        message.header.stamp.nanosec = stamp % 1_000_000_000
        self.node._on_amcl_pose(message)
        probe = self.spiel.probe()
        assert probe['verdict'] == 'confirmed', probe

    def richtig(self, status):
        pose = status['pose']
        return (
            math.hypot(pose['x_m'] - self.lage[0],
                       pose['y_m'] - self.lage[1]) < 0.10
            and abs(normalize_angle(pose['yaw_rad'] - self.lage[2]))
            < math.radians(4.0))


def _waechter_liest(status, suche, proof_holds):
    return decode_global_scan_match(
        json.dumps(status), expected_fingerprint=R.KARTE_A,
        expected_generation=suche.nummer,
        expected_initialization_id=suche.kennung, minimum_score=0.85,
        minimum_endpoint_ratio=0.85, minimum_score_ratio=1.15,
        proof_holds=proof_holds)


@pytest.mark.parametrize('saat', [0, 2, 7])
def test_mehrdeutiger_ort_nach_einer_vierteldrehung_eindeutig(saat):
    with lauf(ANSICHTEN) as spiel:
        suche = Suche(spiel, 'a', saat)
        suche.auftrag()
        status = suche.versuch()
        assert status['state'] == 'rejected'
        assert (status['views'], status['views_turn_deg']) == (1, 0.0)
        assert status['last_place_path_m'] is None
        # Umsehen: Der naechste Auftrag behaelt die Ansicht des vorigen.
        suche.drehen()
        suche.auftrag()
        status = suche.bis_angenommen(3)
        assert suche.richtig(status) and len(spiel.startlagen) == 1
        assert status['rule'] == sp.RULE_VIEWS
        assert status['score_ratio'] < 1.15    # allein nicht eindeutig genug
        assert status['proof']['turn_deg'] == pytest.approx(90.0, abs=1e-6)
        # Der Waechter prueft den Beleg nach; ohne seinen Schalter nicht.
        match, error = _waechter_liest(status, suche, sp.proof_holds)
        assert error is None and match.x_m == status['pose']['x_m']
        match, error = _waechter_liest(status, suche, None)
        assert match is None and 'nicht eindeutig' in error
        # Gefunden: Die Ansichten dieses Verlusts sind verbraucht.
        assert len(spiel.node._views) == 0


def test_naeher_als_der_kreis_an_der_wand_zaehlt_der_umriss():
    """In einer Tuer oder dicht an der Wand liess die Suche den Ort nie zu."""
    gitter = lt.GRUNDRISSE['a'](RASTER)
    scorer = MapScorer(gitter, RASTER, 0.0, 0.0)
    lage = (6.25, 2.45, 0.0)                # mitten in einer Tuer von 0,90 m
    assert scorer.clearance[int(lage[1] / RASTER), int(lage[0] / RASTER)] > 0.4
    eng = (3.3, 4.93, math.pi)              # mitten in der Tuer von 0,66 m
    frei = scorer.clearance[int(eng[1] / RASTER), int(eng[0] / RASTER)]
    assert frei < 0.4
    umriss = module.ROBOT_CONTOUR_M
    assert module.search_admits_pose(scorer, *lage)[0] is True
    assert module.search_admits_pose(scorer, *lage, contour=umriss)[0] is True
    assert module.search_admits_pose(scorer, *eng) == (False, frei)
    assert module.search_admits_pose(scorer, *eng, contour=umriss) == (True, frei)
    # Dicht an der Wand zaehlt die Blickrichtung: vorn ist er laenger.
    for yaw, platz in ((math.pi / 2, False), (-math.pi / 2, True)):
        assert module.search_admits_pose(
            scorer, 3.3, 5.05, yaw, contour=umriss)[0] is platz
    for schalter, gefunden in ((SCHALTER, False), (ANSICHTEN, True)):
        with lauf(schalter) as spiel:
            suche = Suche(spiel)
            suche.lage, suche.welt = eng, suche.gitter == 100
            suche.auftrag()
            status = [suche.versuch() for _ in range(3)][-1]
            assert (status['state'] == 'accepted') is gefunden
            if gefunden:
                assert suche.richtig(status)


def test_ohne_den_schalter_bleibt_derselbe_ort_mehrdeutig():
    with lauf() as spiel:
        suche = Suche(spiel)
        for _ in range(2):
            suche.auftrag()
            for _ in range(3):
                status = suche.versuch()
                assert status['state'] == 'rejected'
                assert not {'views', 'rule', 'last_place_path_m'} & set(status)
            suche.drehen()
        assert spiel.startlagen == []


def test_letzter_bestaetigter_ort_genuegt_im_stand():
    with lauf(ANSICHTEN) as spiel:
        suche = Suche(spiel)
        suche.auftrag()
        suche.versuch()
        suche.drehen()
        suche.auftrag()
        suche.bis_angenommen(3)
        suche.scannen()
        suche.bestaetigen()
        assert spiel.node._last_place is not None
        # Zurueck gedreht zum mehrdeutigen Blick, Standort verloren.
        suche.drehen(-math.pi / 2)
        suche.auftrag()
        status = suche.bis_angenommen(2)
        assert status['rule'] == sp.RULE_LAST_PLACE and suche.richtig(status)
        assert status['proof']['last_place_distance_m'] < 0.10
        assert _waechter_liest(status, suche, sp.proof_holds)[1] is None


@pytest.mark.parametrize('anlass', ['karte', 'bewegt', 'weit'])
def test_letzter_ort_gilt_nicht_mehr(anlass):
    with lauf(ANSICHTEN) as spiel:
        suche = Suche(spiel)
        suche.auftrag(unbidden_motion={'movements': 2})
        suche.versuch()
        suche.drehen()
        suche.auftrag(unbidden_motion={'movements': 2})
        suche.bis_angenommen(3)
        suche.scannen()
        suche.bestaetigen()
        suche.drehen(-math.pi / 2)
        movements = 2
        if anlass == 'karte':
            suche.karte()
        elif anlass == 'bewegt':
            movements = 3
        else:
            spiel.node._last_place_path_m = sp.LAST_PLACE_PATH_MAX_M + 0.01
        suche.auftrag(unbidden_motion={'movements': movements})
        for _ in range(2):
            status = suche.versuch()
            assert status['state'] == 'rejected', status
        if anlass == 'weit':
            assert 'zurueck' in status['reason']
        else:
            assert spiel.node._last_place is None
            assert status['last_place_path_m'] is None


def test_weg_seit_dem_letzten_ort_zaehlt_vor_und_nach_dem_verlust():
    with lauf(ANSICHTEN) as spiel:
        node, suche = spiel.node, Suche(spiel)
        suche.auftrag()
        suche.versuch()
        suche.drehen()
        suche.auftrag()
        suche.bis_angenommen(3)
        suche.scannen()
        suche.bestaetigen()
        assert node._last_place_path_m == 0.0
        # Nicht mehr bestaetigt (hier: widerlegt), 0,3 m vor und zurueck.
        daneben = compose(suche.lage, (0.0, 0.0, 1.5))
        for weg in (0.3, -0.3):
            spiel.zeit.now += 0.5
            suche.odom = compose(suche.odom, (weg, 0.0, 0.0))
            suche.scannen()
            suche.spiel.karte_zu_odom(compose(daneben, invers(suche.odom)))
            message = R.amcl_pose(*daneben)
            stamp = spiel.ns(-0.1)
            message.header.stamp.sec = stamp // 1_000_000_000
            message.header.stamp.nanosec = stamp % 1_000_000_000
            node._on_amcl_pose(message)
            assert spiel.probe()['verdict'] != 'confirmed'
        assert node._last_place_path_m == pytest.approx(0.6, abs=1e-6)
        # Waehrend der Suche zaehlt der Weg weiter.
        suche.auftrag()
        suche.odom = compose(suche.odom, (0.2, 0.0, 0.0))
        node._last_place_path_m, vorher = 0.6, node._last_place_path_m
        suche.versuch()
        assert node._last_place_path_m == pytest.approx(vorher + 0.2, abs=1e-6)


def test_gleicher_zaehler_vergisst_nichts_ein_erster_zaehler_ueber_null_schon():
    with lauf(ANSICHTEN) as spiel:
        node, suche = spiel.node, Suche(spiel)
        suche.auftrag()
        suche.versuch()
        assert len(node._views) == 1
        suche.waechter_status(unbidden_motion={'movements': 0})
        assert len(node._views) == 1                # noch nie bewegt
        suche.waechter_status(unbidden_motion={'movements': 0})
        suche.waechter_status(unbidden_motion={'movements': None})
        suche.waechter_status()
        assert len(node._views) == 1
        suche.waechter_status(unbidden_motion={'movements': 1})
        assert len(node._views) == 0
        # Wer erst spaeter zuhoert, weiss nicht, wann bewegt wurde.
        node._unbidden_movements = None
        suche.versuch()
        assert len(node._views) == 1
        suche.waechter_status(unbidden_motion={'movements': 4})
        assert len(node._views) == 0


def test_geschoben_und_gedreht_ohne_meldung_nie_falsch_angenommen():
    """Raeder und Kreisel merkten nichts: Die Ansichten widersprechen sich."""
    with lauf(ANSICHTEN) as spiel:
        suche = Suche(spiel)
        suche.auftrag()
        suche.versuch()
        suche.drehen(math.radians(70), weg=0.3)
        suche.drehen(math.radians(40), geschoben=True)
        suche.auftrag()
        for _ in range(3):
            status = suche.versuch()
            assert status['state'] != 'accepted' or suche.richtig(status)


def test_ohne_odometrie_zum_scan_kein_weiterer_beleg():
    with lauf(ANSICHTEN) as spiel:
        suche = Suche(spiel)
        suche.auftrag()
        spiel.node._odom_to_base = lambda stamp: None
        status = suche.versuch()
        assert status['state'] == 'rejected' and status['views'] == 0
        assert 'Odometrie zum Scan fehlt' in status['reason']


def test_aelterer_scan_mit_odometrie_wird_bevorzugt():
    """Zum juengsten Scan fehlt die Odometrie noch: der vorige zaehlt."""
    with lauf(ANSICHTEN) as spiel:
        suche = Suche(spiel)
        suche.auftrag()
        spiel.zeit.now += 2.1
        suche.scannen()
        voriger = spiel.node._scan_message
        spiel.zeit.now += 0.1
        suche.spiel.odometrie = lambda pose: None
        suche.scannen()
        assert spiel.node._scan_message is not voriger
        scan, odom = spiel.node._search_scan(spiel.zeit.now)
        assert scan is voriger
        assert odom == pytest.approx(suche.odom, abs=1e-9)


# ---------------------------------------------------------------------------
# Nachruecken im Stand
# ---------------------------------------------------------------------------
NEBEN = (0.16, -0.10, math.radians(3.0))
STEHT = dict(state='idle', phase='', cancel_pending=False)
FAEHRT = dict(state='running', phase='fahre_zum_raum', cancel_pending=False)
WARTET = dict(state='running', phase='wartet', cancel_pending=False)


class Halt:
    """Amadeus steht an R.WAHRE_LAGE, glaubt aber, daneben zu stehen."""

    def __init__(self, spiel, neben=NEBEN):
        self.spiel, self.node = spiel, spiel.node
        bereit(spiel)
        self.wahr, self.odom = R.WAHRE_LAGE, ODOM_LAGE
        self.glauben(compose(self.wahr, neben))
        spiel.startlagen.clear()

    def glauben(self, lage):
        self.geglaubt = lage

    def mission(self, status):
        from std_msgs.msg import String
        self.node._on_mission_status(String(data=json.dumps(status)))

    def probe(self, status=STEHT, dt=0.5):
        spiel = self.spiel
        spiel.zeit.now += dt
        karte_zu_odom = compose(self.geglaubt, invers(self.odom))
        spiel.odometrie(pose=self.odom)
        spiel.karte_zu_odom(karte_zu_odom)
        message = R.amcl_pose(*self.geglaubt)
        stamp = spiel.ns(-0.1)
        message.header.stamp.sec = stamp // 1_000_000_000
        message.header.stamp.nanosec = stamp % 1_000_000_000
        self.node._on_amcl_pose(message)
        spiel.scan(lage=self.wahr)
        if status is not None:
            self.mission(status)
        return spiel.probe()

    def gesendet(self):
        return [
            (p.pose.pose.position.x, p.pose.pose.position.y,
             2.0 * math.atan2(
                 p.pose.pose.orientation.z, p.pose.pose.orientation.w))
            for p in self.spiel.startlagen]


@pytest.mark.parametrize('status', [STEHT, WARTET])
def test_nach_zwei_gleichen_proben_im_stand_eine_neue_startlage(status):
    with lauf(NACHRUECKEN) as spiel:
        halt = Halt(spiel)
        proben = [halt.probe(status) for _ in range(4)]
        assert [p['verdict'] for p in proben] == ['confirmed'] * 4
        assert {p['path'] for p in proben} == {'window'}
        assert [p['settled'] for p in proben] == [False, False, True, False]
        assert [p['settle_moves'] for p in proben] == [0, 0, 1, 1]
        (x, y, yaw), = halt.gesendet()
        assert math.hypot(x - halt.wahr[0], y - halt.wahr[1]) < 0.05
        assert abs(normalize_angle(yaw - halt.wahr[2])) < math.radians(1.5)
        startlage, = spiel.startlagen
        assert startlage.header.frame_id == 'map'
        kovarianz = startlage.pose.covariance
        assert kovarianz[0] == kovarianz[7] == pytest.approx(
            ps.SETTLE_POSITION_STDDEV_M ** 2)
        assert kovarianz[35] == pytest.approx(ps.SETTLE_YAW_STDDEV_RAD ** 2)
        # AMCL uebernimmt die Lage: Danach ist nichts mehr zu tun.
        halt.glauben((x, y, yaw))
        for _ in range(15):
            probe = halt.probe(status)
            assert probe['verdict'] == 'confirmed' and not probe['settled']
        assert len(spiel.startlagen) == 1


@pytest.mark.parametrize('fall', [
    'faehrt', 'status fehlt', 'status alt', 'abbruch laeuft', 'rollt',
    'kleiner Versatz', 'zu weit'])
def test_kein_nachruecken(fall):
    neben = {'kleiner Versatz': (0.05, 0.02, 0.0),
             'zu weit': (0.55, 0.0, 0.0)}.get(fall, NEBEN)
    with lauf(NACHRUECKEN) as spiel:
        halt = Halt(spiel, neben)
        if fall == 'status alt':
            halt.mission(STEHT)
            spiel.zeit.now += 0.6
        status = {
            'faehrt': FAEHRT, 'status fehlt': None, 'status alt': None,
            'abbruch laeuft': dict(STEHT, cancel_pending=True)}.get(fall, STEHT)
        for _ in range(8):
            if fall == 'rollt':
                halt.odom = compose(halt.odom, (0.006, 0.0, 0.0))
                halt.wahr = compose(halt.wahr, (0.006, 0.0, 0.0))
                halt.glauben(compose(halt.wahr, NEBEN))
            assert halt.probe(status)['settled'] is False
        assert spiel.startlagen == []


@pytest.mark.parametrize('aenderung, erwartet', [
    ({}, 1), ({'at_window_edge': True}, 0), ({'path': 'direct'}, 0),
    ({'verdict': 'supported', 'path': 'supported'}, 0),
    ({'verdict': 'occluded', 'path': 'none'}, 0)])
def test_nur_eine_im_fenster_bestaetigte_lage_abseits_des_rands_zaehlt(
        aenderung, erwartet):
    """Am Rand kann die richtige Lage auch ausserhalb des Fensters liegen."""
    original = module.check_pose

    def geaendert(*args, **kwargs):
        return replace(original(*args, **kwargs), **aenderung)

    with lauf(NACHRUECKEN) as spiel:
        halt = Halt(spiel)
        with mock.patch.object(module, 'check_pose', geaendert):
            for _ in range(6):
                halt.probe()
        assert len(spiel.startlagen) == erwartet


def test_hoechstens_drei_mal_je_halt_mit_pause():
    """Uebernimmt AMCL die Lage nicht, wird nicht endlos gesendet."""
    with lauf(NACHRUECKEN) as spiel:
        halt = Halt(spiel)
        zeiten = []
        for _ in range(60):
            if halt.probe()['settled']:
                zeiten.append(spiel.zeit.now)
        assert len(zeiten) == ps.SETTLE_MAX_PER_STOP
        assert all(b - a >= ps.SETTLE_PAUSE_S for a, b in zip(zeiten, zeiten[1:]))


def test_ohne_schalter_nie_eine_zweite_startlage():
    with lauf() as spiel:
        halt = Halt(spiel)
        for _ in range(6):
            probe = halt.probe(None)
            assert probe['verdict'] == 'confirmed'
            assert 'settled' not in probe and 'settle_moves' not in probe
        assert spiel.startlagen == []


def test_ansichten_und_letzter_ort_grenzen_der_belege():
    """Die Regeln hier und im Waechter kommen aus derselben Quelle."""
    assert mv.CONTRADICTION_MAX is sp.CONTRADICTION_MAX
    assert mv.LAST_PLACE_M is sp.LAST_PLACE_M

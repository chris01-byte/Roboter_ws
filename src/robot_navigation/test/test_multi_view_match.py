"""Standortsuche aus mehreren Ansichten (KONZEPT 10.42), nur erfundene Raeume."""

import math
from pathlib import Path
import sys

import numpy as np
import pytest


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lage_testdaten as lt  # noqa: E402
from robot_navigation import multi_view_match as mv  # noqa: E402
from robot_navigation import search_proof as sp  # noqa: E402
from robot_navigation.global_scan_matcher import (  # noqa: E402
    MapScorer,
    ScanCandidate,
    SearchResult,
    angular_difference,
    result_is_accepted,
    search_global_pose,
)

LASER = (lt.LASER_X_M, 0.0, 0.0)
LIMITS = dict(
    minimum_score=0.85, minimum_endpoint_ratio=0.85, minimum_score_ratio=1.15)
RASTER = 0.05
PUNKTE = np.column_stack((np.linspace(1.0, 2.0, 60), np.zeros(60)))


def _fall(name, saat, drehungen=(math.pi / 2,)):
    """Raum mit verstellten Dingen; Scans vor und nach jeder Drehung."""
    gitter = lt.GRUNDRISSE[name](RASTER)
    scorer = MapScorer(gitter, RASTER, 0.0, 0.0)
    rows, columns = np.nonzero((gitter == 0) & (scorer.clearance >= 0.45))
    rng = np.random.default_rng(saat)
    index = rng.integers(rows.size)
    lage = (
        (columns[index] + 0.5) * RASTER, (rows[index] + 0.5) * RASTER,
        float(rng.uniform(-3, 3)))
    welt = lt.verstellt(gitter, RASTER, rng, 6, 4, meide=((*lage[:2], 0.45),))
    lagen = [lage] + [(lage[0], lage[1], lage[2] + d) for d in drehungen]
    return scorer, lagen, [lt.scan(welt, RASTER, ort, rng) for ort in lagen]


def _gedaechtnis(lagen, scans, odometrie=lambda lage: lage):
    memory = mv.ViewMemory()
    for index, (lage, punkte) in enumerate(zip(lagen, scans)):
        memory.add(mv.View(punkte, odometrie(lage), 20.0 * index))
    return memory


def _entscheide(scorer, memory):
    views = memory.relative()
    result = mv.search_views(scorer, views, LASER)
    return result, mv.decide_views(
        scorer, result, views, LASER, turn_rad=memory.turn_rad(), **LIMITS)


def _im_stand(scorer, punkte):
    return search_global_pose(
        scorer, punkte, laser_translation_x=LASER[0],
        laser_translation_y=LASER[1], laser_yaw_rad=LASER[2])


def _nahe(candidate, lage, abstand=0.10, grad=4.0):
    return (
        math.hypot(candidate.x_m - lage[0], candidate.y_m - lage[1]) < abstand
        and angular_difference(candidate.yaw_rad, lage[2]) < math.radians(grad))


# --- Der Zweck: eindeutig mit Drehung, wo es im Stand nicht reicht -------------
@pytest.mark.parametrize('name, saat', [('a', 0), ('a', 2), ('a', 7), ('b', 1)])
def test_a_quarter_turn_makes_an_ambiguous_place_unique(name, saat):
    scorer, lagen, scans = _fall(name, saat)
    allein = _im_stand(scorer, scans[0])
    assert not result_is_accepted(allein, **LIMITS)[0]
    # Der Kreisel kennt nur die Drehung, nicht die Karte: beliebiger Rahmen.
    rahmen = (12.0, -3.0, 2.2)
    memory = _gedaechtnis(
        lagen, scans, lambda lage: mv.compose(rahmen, mv.compose(
            mv.inverse(lagen[0]), lage)))
    result, decision = _entscheide(scorer, memory)
    assert decision.accepted, decision.reasons
    assert decision.rule == mv.RULE_VIEWS
    assert result.score_ratio < 1.15  # die bisherige Regel haette abgelehnt
    assert _nahe(result.best, lagen[-1])
    assert sp.proof_holds(
        decision.rule, decision.proof, score_ratio=result.score_ratio,
        minimum_score_ratio=1.15) == (True, '')


@pytest.mark.parametrize('saat, grund', [
    (1, 'zweiter Ort'), (2, 'zweiter Ort'), (3, 'zweiter Ort'),
    (7, 'zweiter Ort'), (12, 'zweiter Ort'), (0, 'Gesamtscore')])
def test_a_symmetric_room_never_counts_as_unique(saat, grund):
    """Leerer Rechteckraum: um 180 Grad gedreht passt es genauso gut."""
    scorer, lagen, scans = _fall('c', saat)
    _, decision = _entscheide(scorer, _gedaechtnis(lagen, scans))
    assert not decision.accepted
    assert grund in decision.reasons[0]
    scorer, lagen, scans = _fall('c', saat, (math.pi / 2, math.pi))
    assert not _entscheide(scorer, _gedaechtnis(lagen, scans))[1].accepted


def test_wrong_odometry_between_the_views_is_not_accepted():
    """Von Hand gedreht oder gehoben: Die Ansichten passen nicht zusammen."""
    scorer, lagen, scans = _fall('a', 0)
    memory = _gedaechtnis(
        [lagen[0], (lagen[1][0], lagen[1][1], lagen[1][2] + math.radians(40))],
        scans)
    result, decision = _entscheide(scorer, memory)
    assert not decision.accepted
    assert result.best.score < 0.85


def test_one_view_or_a_small_turn_never_uses_the_new_rule():
    scorer, lagen, scans = _fall('a', 0)
    memory = _gedaechtnis(lagen[:1], scans[:1])
    assert not memory.usable()
    _, decision = _entscheide(scorer, memory)
    assert not decision.accepted and 'gedreht' in decision.reasons[0]
    result = mv.search_views(scorer, _gedaechtnis(lagen, scans).relative(), LASER)
    for turn, accepted in ((59.0, False), (60.0, True)):
        decision = mv.decide_views(
            scorer, result, _gedaechtnis(lagen, scans).relative(), LASER,
            turn_rad=math.radians(turn) + 1e-9, **LIMITS)
        assert decision.accepted is accepted


def test_joint_search_of_one_view_is_the_known_search():
    scorer, lagen, scans = _fall('b', 1)
    result = mv.search_views(
        scorer, _gedaechtnis(lagen[:1], scans[:1]).relative(), LASER)
    assert result == _im_stand(scorer, scans[0])


# --- Ansichten merken ----------------------------------------------------------
def _ansicht(x=0.0, y=0.0, grad=0.0, zeit=0.0):
    return mv.View(PUNKTE, (x, y, math.radians(grad)), zeit)


def test_view_memory_replaces_the_same_view_and_keeps_the_newest():
    memory = mv.ViewMemory()
    memory.add(_ansicht(zeit=0.0))
    memory.add(_ansicht(x=0.05, grad=10.0, zeit=2.0))
    assert len(memory) == 1 and not memory.usable()
    memory.add(_ansicht(x=0.05, grad=100.0, zeit=15.0))
    assert len(memory) == 2 and memory.usable()
    assert math.degrees(memory.turn_rad()) == pytest.approx(90.0)
    memory.add(_ansicht(x=0.35, grad=100.0, zeit=20.0))
    memory.add(_ansicht(x=0.35, grad=190.0, zeit=30.0))
    memory.add(_ansicht(x=0.35, grad=280.0, zeit=40.0))
    assert len(memory) == mv.VIEWS_MAX
    neueste = memory.relative()[0]
    assert neueste.base_in_newest == pytest.approx((0.0, 0.0, 0.0), abs=1e-12)
    memory.clear()
    assert len(memory) == 0 and memory.relative() == () and memory.turn_rad() == 0.0


def test_view_memory_drops_old_far_and_future_views():
    memory = mv.ViewMemory()
    memory.add(_ansicht(zeit=0.0))
    memory.add(_ansicht(grad=90.0, zeit=mv.VIEW_AGE_MAX_S + 0.1))
    assert len(memory) == 1
    memory.add(_ansicht(x=mv.VIEW_PATH_MAX_M + 0.01, grad=0.0, zeit=200.0))
    assert len(memory) == 1
    memory.add(_ansicht(x=2.0, grad=90.0, zeit=100.0))  # Uhr lief zurueck
    assert len(memory) == 1


def test_relative_views_follow_the_odometry():
    memory = mv.ViewMemory()
    memory.add(_ansicht(x=1.0, y=2.0, grad=90.0, zeit=0.0))
    memory.add(_ansicht(x=1.0, y=2.3, grad=180.0, zeit=10.0))
    neueste, vorige = memory.relative()
    # Die vorige Basis liegt 0,3 m in -y der Welt; die neueste schaut nach -x.
    assert vorige.base_in_newest == pytest.approx(
        (0.0, 0.3, math.radians(-90.0)), abs=1e-9)
    assert neueste.points is PUNKTE


@pytest.mark.parametrize('werte', [
    dict(points=np.zeros((10, 2))), dict(points=np.full((60, 2), np.inf)),
    dict(odom_to_base=(0.0, math.nan, 0.0)), dict(odom_to_base=(0.0, 0.0)),
    dict(time_s=math.inf)])
def test_unusable_views_are_refused(werte):
    voll = dict(points=PUNKTE, odom_to_base=(0.0, 0.0, 0.0), time_s=0.0)
    with pytest.raises(ValueError):
        mv.View(**{**voll, **werte})


def test_inverse_undoes_a_pose():
    pose = (1.2, -0.7, 2.9)
    assert mv.compose(pose, mv.inverse(pose)) == pytest.approx(
        (0.0, 0.0, 0.0), abs=1e-12)
    assert mv.compose(mv.inverse(pose), pose) == pytest.approx(
        (0.0, 0.0, 0.0), abs=1e-12)


# --- Grenzen der Regel mit gestellten Strahlen ---------------------------------
def _kandidat(score=0.92, quote=0.92, x=1.0):
    return ScanCandidate(x, 1.0, 0.0, score, quote)


def _entscheide_gestellt(monkeypatch, strahlen, *, scores=(0.92, 0.90, 0.88),
                         quote=0.92, anzahl=2, drehung=90.0):
    """``strahlen``: je Kandidat (Treffer, verdeckt, Widerspruch) je Ansicht."""
    result = SearchResult(tuple(
        _kandidat(score, quote, float(i)) for i, score in enumerate(scores)), 1000)
    gerufen = []

    def gestellt(_scorer, candidate, _views, _laser):
        gerufen.append(int(candidate.x_m))
        werte = strahlen[int(candidate.x_m)]
        return None if werte is None else tuple(mv.ViewRays(*w) for w in werte)

    monkeypatch.setattr(mv, 'candidate_rays', gestellt)
    decision = mv.decide_views(
        None, result, [None] * anzahl, LASER, turn_rad=math.radians(drehung),
        **LIMITS)
    return decision, gerufen


GUT = [(700, 20, 0), (700, 20, 0)]
AEHNLICH = [(680, 20, 20), (680, 20, 20)]      # 2,9 % Widerspruch
ANDERS = [(670, 20, 30), (670, 20, 30)]        # 4,3 %


def test_rule_needs_a_clear_gap_to_every_other_candidate(monkeypatch):
    decision, gerufen = _entscheide_gestellt(monkeypatch, [GUT, ANDERS, ANDERS])
    assert decision.accepted and decision.rule == mv.RULE_VIEWS
    assert gerufen == [0, 1, 2]
    assert decision.proof['rival_margin'] == pytest.approx(30 / 700)
    # Der dritte ist zu aehnlich: Ein einziger genuegt zum Ablehnen.
    decision, _ = _entscheide_gestellt(monkeypatch, [GUT, ANDERS, AEHNLICH])
    assert not decision.accepted and 'zweiter Ort' in decision.reasons[0]
    # Wo Amadeus nicht stehen kann, ist kein zweiter Ort.
    decision, _ = _entscheide_gestellt(monkeypatch, [GUT, None, None])
    assert decision.accepted
    decision, _ = _entscheide_gestellt(monkeypatch, [None, ANDERS, ANDERS])
    assert not decision.accepted


def test_every_view_of_the_best_candidate_must_fit(monkeypatch):
    # Im Mittel 2,2 %, aber eine Ansicht mit 4,3 % widerspricht.
    schief = [(700, 20, 0), (670, 20, 30)]
    weit = [(500, 20, 200), (500, 20, 200)]
    decision, _ = _entscheide_gestellt(monkeypatch, [schief, weit, weit])
    assert not decision.accepted and 'Widerspruch' in decision.reasons[0]
    verdeckt = [(700, 20, 0), (600, 120, 0)]   # 16,7 % verdeckt
    decision, _ = _entscheide_gestellt(monkeypatch, [verdeckt, weit, weit])
    assert not decision.accepted and 'Verdeckt' in decision.reasons[0]


def test_limits_of_the_start_stay_in_force(monkeypatch):
    weit = [(500, 20, 200), (500, 20, 200)]
    for scores, quote in (((0.849, 0.80, 0.7), 0.92), ((0.92, 0.8, 0.7), 0.849)):
        decision, gerufen = _entscheide_gestellt(
            monkeypatch, [GUT, weit, weit], scores=scores, quote=quote)
        assert not decision.accepted and gerufen == []


def test_a_clear_score_gap_counts_unless_a_view_contradicts(monkeypatch):
    knapp = [(700, 20, 0), (665, 20, 35)]      # 5,0 % in einer Ansicht
    decision, gerufen = _entscheide_gestellt(
        monkeypatch, [knapp, GUT, GUT], scores=(0.95, 0.80, 0.7))
    assert decision.accepted and decision.rule == mv.RULE_RATIO
    assert gerufen == [0]
    assert sp.proof_holds(
        decision.rule, decision.proof, score_ratio=0.95 / 0.80,
        minimum_score_ratio=1.15)[0]
    gegen = [(700, 20, 0), (600, 20, 100)]
    decision, _ = _entscheide_gestellt(
        monkeypatch, [gegen, GUT, GUT], scores=(0.95, 0.80, 0.7))
    assert not decision.accepted


def test_counting_without_any_informative_ray_is_a_contradiction():
    assert mv.ViewRays(0, 720, 0).contradiction == 1.0
    assert mv.ViewRays(0, 0, 0).occluded_share == 1.0
    assert mv.total_contradiction(None) == 1.0
    assert mv.total_contradiction((mv.ViewRays(0, 5, 0),)) == 1.0
    assert mv.total_contradiction(
        (mv.ViewRays(90, 5, 10), mv.ViewRays(100, 0, 0))) == pytest.approx(0.05)


# --- Letzter bestaetigter Ort --------------------------------------------------
def test_last_place_follows_wheels_and_gyro():
    place = mv.LastPlace((2.0, 1.0, math.radians(90.0)), (5.0, 5.0, 0.0))
    # 0,4 m geradeaus in der Odometrie heisst 0,4 m nach +y der Karte.
    assert place.expected((5.4, 5.0, math.radians(30.0))) == pytest.approx(
        (2.0, 1.4, math.radians(120.0)), abs=1e-9)


def _ergebnis(x, y, grad, score=0.9, quote=0.9, zweiter=0.89):
    return SearchResult((
        ScanCandidate(x, y, math.radians(grad), score, quote),
        ScanCandidate(9.0, 9.0, 0.0, zweiter, 0.9)), 1000)


@pytest.mark.parametrize('x, grad, weg, erlaubt', [
    (0.0, 0.0, 0.0, True), (0.49, 14.0, 4.9, True), (0.51, 0.0, 0.0, False),
    (0.0, 16.0, 0.0, False), (0.0, 0.0, 5.1, False)])
def test_last_place_needs_the_best_match_of_the_whole_map_there(
        x, grad, weg, erlaubt):
    decision = mv.decide_last_place(
        _ergebnis(1.0 + x, 2.0, grad), (1.0, 2.0, 0.0), path_m=weg,
        minimum_score=0.85, minimum_endpoint_ratio=0.85)
    assert decision.accepted is erlaubt
    if erlaubt:
        assert decision.rule == mv.RULE_LAST_PLACE
        assert sp.proof_holds(
            decision.rule, decision.proof, score_ratio=1.0,
            minimum_score_ratio=1.15) == (True, '')


def test_last_place_keeps_the_limits_of_the_start():
    for kwargs in (dict(score=0.84), dict(quote=0.84)):
        assert not mv.decide_last_place(
            _ergebnis(1.0, 2.0, 0.0, **kwargs), (1.0, 2.0, 0.0), path_m=0.0,
            minimum_score=0.85, minimum_endpoint_ratio=0.85).accepted
    for weg in (-0.1, math.nan):
        with pytest.raises(ValueError):
            mv.decide_last_place(
                _ergebnis(1.0, 2.0, 0.0), (1.0, 2.0, 0.0), path_m=weg,
                minimum_score=0.85, minimum_endpoint_ratio=0.85)


# --- Nachpruefung durch den Waechter -------------------------------------------
ANSICHTEN = dict(
    views=2, turn_deg=90.0, contradiction_max=0.01, occluded_max=0.1,
    rival_margin=0.05)
ORT = dict(
    last_place_distance_m=0.1, last_place_yaw_deg=3.0, last_place_path_m=1.0)


@pytest.mark.parametrize('rule, proof, ratio', [
    (mv.RULE_VIEWS, ANSICHTEN, 1.01), (mv.RULE_RATIO, ANSICHTEN, 1.2),
    (mv.RULE_LAST_PLACE, ORT, 1.0)])
def test_guard_accepts_complete_proofs_and_nothing_less(rule, proof, ratio):
    pruefe = dict(score_ratio=ratio, minimum_score_ratio=1.15)
    assert sp.proof_holds(rule, dict(proof), **pruefe) == (True, '')
    for name in proof:
        for wert in (None, 'x', True, math.nan, math.inf):
            assert not sp.proof_holds(rule, {**proof, name: wert}, **pruefe)[0]
        ohne = {k: v for k, v in proof.items() if k != name}
        assert not sp.proof_holds(rule, ohne, **pruefe)[0]
    assert not sp.proof_holds(rule, None, **pruefe)[0]
    assert not sp.proof_holds('irgendwas', dict(proof), **pruefe)[0]


@pytest.mark.parametrize('rule, proof, ratio, schlecht', [
    (mv.RULE_VIEWS, ANSICHTEN, 1.01, dict(views=1)),
    (mv.RULE_VIEWS, ANSICHTEN, 1.01, dict(turn_deg=59.0)),
    (mv.RULE_VIEWS, ANSICHTEN, 1.01, dict(contradiction_max=0.031)),
    (mv.RULE_VIEWS, ANSICHTEN, 1.01, dict(contradiction_max=-0.01)),
    (mv.RULE_VIEWS, ANSICHTEN, 1.01, dict(occluded_max=0.151)),
    (mv.RULE_VIEWS, ANSICHTEN, 1.01, dict(rival_margin=0.029)),
    (mv.RULE_RATIO, ANSICHTEN, 1.14, {}),
    (mv.RULE_RATIO, ANSICHTEN, 1.2, dict(contradiction_max=0.051)),
    (mv.RULE_RATIO, ANSICHTEN, 1.2, dict(turn_deg=30.0)),
    (mv.RULE_LAST_PLACE, ORT, 1.0, dict(last_place_distance_m=0.51)),
    (mv.RULE_LAST_PLACE, ORT, 1.0, dict(last_place_yaw_deg=15.1)),
    (mv.RULE_LAST_PLACE, ORT, 1.0, dict(last_place_path_m=5.1)),
    (mv.RULE_LAST_PLACE, ORT, 1.0, dict(last_place_distance_m=-0.1))])
def test_guard_refuses_proofs_beyond_their_limits(rule, proof, ratio, schlecht):
    assert not sp.proof_holds(
        rule, {**proof, **schlecht}, score_ratio=ratio,
        minimum_score_ratio=1.15)[0]

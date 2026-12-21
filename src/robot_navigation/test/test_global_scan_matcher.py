import math
from pathlib import Path
import sys

import numpy as np
import pytest
import yaml


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lage_testdaten as lt  # noqa: E402
from robot_navigation import global_scan_matcher as gsm  # noqa: E402
from robot_navigation.global_scan_matcher import (  # noqa: E402
    MapScorer,
    ScanCandidate,
    SearchResult,
    build_ray_samples,
    result_is_accepted,
    scan_candidates_consistent,
)


def test_wall_and_free_ray_score_separates_correct_from_wrong_pose():
    resolution = 0.05
    grid = np.zeros((100, 120), dtype=np.int16)
    grid[10, 10:111] = 100
    grid[90, 10:111] = 100
    grid[10:91, 10] = 100
    grid[10:91, 110] = 100
    # Asymmetrische Innenwand verhindert eine reine Rechteckmehrdeutigkeit.
    grid[25:55, 82] = 100
    scorer = MapScorer(grid, resolution, 0.0, 0.0)

    wall_points = []
    for column in range(10, 111, 2):
        wall_points.extend(((
            (column + 0.5) * resolution, (10 + 0.5) * resolution),
            ((column + 0.5) * resolution, (90 + 0.5) * resolution)))
    for row in range(12, 90, 2):
        wall_points.extend(((
            (10 + 0.5) * resolution, (row + 0.5) * resolution),
            ((110 + 0.5) * resolution, (row + 0.5) * resolution)))
    world_endpoints = np.asarray(wall_points, dtype=np.float64)
    true_x, true_y, true_yaw = 2.0, 2.2, math.radians(17.0)
    cosine, sine = math.cos(true_yaw), math.sin(true_yaw)
    delta = world_endpoints - np.asarray((true_x, true_y))
    base_points = np.column_stack((
        cosine * delta[:, 0] + sine * delta[:, 1],
        -sine * delta[:, 0] + cosine * delta[:, 1]))
    rays = build_ray_samples(base_points, 0.0, 0.0, 0.0, 120)

    scores, ratios = scorer.score(
        np.asarray((true_x, 3.1)),
        np.asarray((true_y, 1.0)),
        np.asarray((true_yaw, math.radians(-70.0))),
        base_points, rays)
    assert scores[0] > 0.95
    assert ratios[0] > 0.98
    assert scores[0] > scores[1] + 0.35
    assert ratios[0] > ratios[1] + 0.50


def test_result_requires_absolute_quality_and_a_distinct_winner():
    result = SearchResult(candidates=(
        ScanCandidate(1.2, -1.1, 0.7, 0.98, 0.99),
        ScanCandidate(0.5, 0.4, -2.1, 0.76, 0.72),
    ), valid_scan_points=1668)
    accepted, reasons = result_is_accepted(
        result, minimum_score=0.85, minimum_endpoint_ratio=0.85,
        minimum_score_ratio=1.15)
    assert accepted, reasons

    ambiguous = SearchResult(candidates=(
        ScanCandidate(1.2, -1.1, 0.7, 0.98, 0.99),
        ScanCandidate(2.2, 0.4, -2.1, 0.90, 0.92),
    ), valid_scan_points=1668)
    accepted, reasons = result_is_accepted(
        ambiguous, minimum_score=0.85, minimum_endpoint_ratio=0.85,
        minimum_score_ratio=1.15)
    assert not accepted
    assert any('Bestenabstand' in reason for reason in reasons)


def test_two_independent_scans_must_agree_before_seeding_amcl():
    first = ScanCandidate(2.90, -0.78, math.radians(146.0), 0.98, 0.97)
    close = ScanCandidate(2.84, -0.72, math.radians(150.0), 0.97, 0.96)
    wrong = ScanCandidate(0.10, -0.09, math.radians(6.0), 0.98, 0.97)

    assert scan_candidates_consistent(
        first, close,
        maximum_position_error_m=0.20,
        maximum_yaw_error_rad=math.radians(8.0))
    assert not scan_candidates_consistent(
        first, wrong,
        maximum_position_error_m=0.20,
        maximum_yaw_error_rad=math.radians(8.0))


# --- Rechenweg der Suche (KONZEPT 10.42) --------------------------------------
def _suche_wie_vorher(scorer, points, laser):
    """Die Suche vor der Umstellung auf das Kartenraster, Zeile fuer Zeile."""
    coarse_endpoints = gsm.transform_points(
        gsm.select_evenly(points, gsm.COARSE_RAYS), *laser)
    coarse_rays = gsm.build_ray_samples(points, *laser, 48)
    positions_x, positions_y = scorer.candidate_positions()
    yaws = np.radians(np.arange(-180, 180, gsm.COARSE_YAW_STEP_DEG))
    pose_x = np.repeat(positions_x, yaws.size)
    pose_y = np.repeat(positions_y, yaws.size)
    pose_yaw = np.tile(yaws, positions_x.size)
    coarse_scores, _ = scorer.score(
        pose_x, pose_y, pose_yaw, coarse_endpoints, coarse_rays)
    seeds = gsm._distinct_best(pose_x, pose_y, pose_yaw, coarse_scores, 12)
    offsets = np.arange(
        -gsm.REFINE_POSITION_M, gsm.REFINE_POSITION_M + 0.001, scorer.resolution)
    yaw_offsets = np.radians(
        np.arange(-gsm.REFINE_YAW_DEG, gsm.REFINE_YAW_DEG + 1))
    refined = []
    for seed_x, seed_y, seed_yaw, _, _ in seeds:
        offset_x, offset_y, offset_yaw = np.meshgrid(
            offsets, offsets, yaw_offsets, indexing='ij')
        refined.append((
            (seed_x + offset_x).ravel(), (seed_y + offset_y).ravel(),
            (seed_yaw + offset_yaw).ravel()))
    pose_x, pose_y, pose_yaw = (np.concatenate(v) for v in zip(*refined))
    valid = scorer.valid_base_poses(pose_x, pose_y)
    pose_x, pose_y, pose_yaw = pose_x[valid], pose_y[valid], pose_yaw[valid]
    scores, ratios = scorer.score(
        pose_x, pose_y, pose_yaw,
        gsm.transform_points(
            gsm.select_evenly(points, gsm.REFINE_RAYS), *laser),
        gsm.build_ray_samples(points, *laser, 120), chunk_size=128)
    best = gsm._distinct_best(pose_x, pose_y, pose_yaw, scores, 8)
    return tuple(
        ScanCandidate(
            x, y, math.atan2(math.sin(yaw), math.cos(yaw)), score,
            float(ratios[index]))
        for x, y, yaw, score, index in best)


@pytest.mark.parametrize('name, raster, saat', [
    ('a', 0.05, 1), ('b', 0.05, 2), ('b', 0.03, 3), ('c', 0.05, 4)])
def test_search_on_the_map_lattice_equals_the_former_search(name, raster, saat):
    """Schneller, aber dieselben Kandidaten in derselben Reihenfolge."""
    rng = np.random.default_rng(saat)
    gitter = lt.GRUNDRISSE[name](raster)
    scorer = MapScorer(gitter, raster, -1.37, 0.42)
    rows, columns = np.nonzero(
        (gitter == 0) & (scorer.clearance >= gsm.ROBOT_CLEARANCE_M))
    index = rng.integers(rows.size)
    lage = (
        (columns[index] + 0.5) * raster, (rows[index] + 0.5) * raster,
        float(rng.uniform(-3.0, 3.0)))
    welt = lt.verstellt(gitter, raster, rng, 4, 4, meide=((*lage[:2], 0.45),))
    points = lt.scan(welt, raster, lage, rng)
    laser = (lt.LASER_X_M, 0.0, 0.0)
    result = gsm.search_global_pose(
        scorer, points, laser_translation_x=laser[0],
        laser_translation_y=laser[1], laser_yaw_rad=laser[2])
    former = _suche_wie_vorher(scorer, points, laser)
    assert len(result.candidates) == len(former)
    for new, old in zip(result.candidates, former):
        assert (new.x_m, new.y_m, new.yaw_rad) == pytest.approx(
            (old.x_m, old.y_m, old.yaw_rad), abs=1e-9)
        assert new.score == pytest.approx(old.score, abs=1e-9)
        assert new.endpoint_within_0_15_m_ratio == pytest.approx(
            old.endpoint_within_0_15_m_ratio, abs=1e-9)
    assert result.valid_scan_points == points.shape[0]


def test_search_finds_the_place_on_a_rotated_map_origin():
    """Ein gedrehter Kartenursprung verschiebt nur den Rahmen, nicht den Ort."""
    raster, yaw = 0.05, 0.3
    rng = np.random.default_rng(7)
    gitter = lt.GRUNDRISSE['b'](raster)
    lage = (7.5, 3.5, 0.8)
    points = lt.scan(gitter == 100, raster, lage, rng)
    scorer = MapScorer(gitter, raster, 2.0, -1.0, yaw)
    best = gsm.search_global_pose(
        scorer, points, laser_translation_x=lt.LASER_X_M,
        laser_translation_y=0.0, laser_yaw_rad=0.0).best
    expected = (
        2.0 + math.cos(yaw) * lage[0] - math.sin(yaw) * lage[1],
        -1.0 + math.sin(yaw) * lage[0] + math.cos(yaw) * lage[1])
    assert math.hypot(best.x_m - expected[0], best.y_m - expected[1]) < 0.08
    assert gsm.angular_difference(best.yaw_rad, lage[2] + yaw) < math.radians(2.0)


def test_search_refuses_unusable_scans_and_maps():
    gitter = lt.GRUNDRISSE['c'](0.05)
    scorer = MapScorer(gitter, 0.05, 0.0, 0.0)
    laser = dict(
        laser_translation_x=0.0, laser_translation_y=0.0, laser_yaw_rad=0.0)
    for points in (
            np.zeros((49, 2)), np.zeros((60, 3)), np.full((60, 2), np.nan)):
        with pytest.raises(ValueError):
            gsm.search_global_pose(scorer, points, **laser)
    eng = np.full((20, 20), 100, dtype=np.int16)
    eng[8:12, 8:12] = 0
    with pytest.raises(RuntimeError):
        gsm.search_global_pose(
            MapScorer(eng, 0.05, 0.0, 0.0), np.ones((60, 2)), **laser)


# --- Umriss statt Kreis (KONZEPT 10.42) ---------------------------------------
UMRISS = gsm.ROBOT_CONTOUR_M


def test_contour_is_the_footprint_of_the_navigation():
    text = (PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml').read_text(
        encoding='utf-8')
    nav2 = yaml.safe_load(text)
    ecken = np.asarray(yaml.safe_load(
        nav2['local_costmap']['local_costmap']['ros__parameters']['footprint']))
    hinten, vorn, halbe_breite = UMRISS
    assert (ecken[:, 0].min(), ecken[:, 0].max()) == (hinten, vorn)
    assert (ecken[:, 1].min(), ecken[:, 1].max()) == (
        -halbe_breite, halbe_breite)


def test_contour_points_leave_no_gap_and_refuse_nonsense():
    punkte = gsm.contour_points(UMRISS, 0.04, 0.05)
    assert punkte.min(axis=0) == pytest.approx((-0.07, -0.19))
    assert punkte.max(axis=0) == pytest.approx((0.27, 0.19))
    for achse in (0, 1):
        werte = np.unique(np.round(punkte[:, achse], 9))
        assert np.max(np.diff(werte)) <= 0.05 + 1e-9
    for falsch in (
            ((-0.11, 0.31, 0.03), 0.04, 0.05), ((0.3, 0.31, 0.23), 0.04, 0.05),
            (UMRISS, 0.04, 0.0), ((math.nan, 0.31, 0.23), 0.04, 0.05)):
        with pytest.raises(ValueError):
            gsm.contour_points(*falsch)


def _enge_stelle(scorer, gitter, raster, rng):
    """Ein Ort naeher als 0,33 m an einer Wand, an dem der Umriss Platz hat."""
    punkte = gsm.contour_points(UMRISS, 0.0, 0.02)
    rows, columns = np.nonzero((gitter == 0) & (scorer.clearance < 0.33))
    while True:
        index = rng.integers(rows.size)
        lage = (
            (columns[index] + 0.5) * raster, (rows[index] + 0.5) * raster,
            float(rng.uniform(-3.0, 3.0)))
        if scorer.contour_free(lage, punkte):
            return lage


@pytest.mark.parametrize('name, raster, saat', [
    ('a', 0.05, 1), ('b', 0.03, 2), ('b', 0.05, 5), ('a', 0.03, 6)])
def test_contour_admits_the_place_near_a_wall(name, raster, saat):
    rng = np.random.default_rng(saat)
    gitter = lt.GRUNDRISSE[name](raster)
    scorer = MapScorer(gitter, raster, 0.0, 0.0)
    lage = _enge_stelle(scorer, gitter, raster, rng)
    points = lt.scan(gitter == 100, raster, lage, rng)
    laser = dict(laser_translation_x=lt.LASER_X_M, laser_translation_y=0.0,
                 laser_yaw_rad=0.0)

    def daneben(kandidat):
        return math.hypot(kandidat.x_m - lage[0], kandidat.y_m - lage[1])

    kreis = gsm.search_global_pose(scorer, points, **laser)
    umriss = gsm.search_global_pose(scorer, points, contour=UMRISS, **laser)
    # Der Kreis laesst den Ort selbst nie zu, der Umriss findet ihn.
    assert not scorer.valid_base_poses(*np.asarray(lage[:2])[:, None])[0]
    assert daneben(kreis.best) > 0.07
    assert daneben(umriss.best) < 0.05
    assert gsm.angular_difference(umriss.best.yaw_rad, lage[2]) < math.radians(2)
    assert umriss.best.score > kreis.best.score
    # Jeder Kandidat hat Platz und die Wertung von MapScorer.score.
    punkte = gsm.contour_points(UMRISS, gsm.CONTOUR_SLACK_M, raster)
    x, y, yaw = (np.asarray(werte) for werte in zip(*(
        (k.x_m, k.y_m, k.yaw_rad) for k in umriss.candidates)))
    assert all(scorer.contour_free(pose, punkte) for pose in zip(x, y, yaw))
    achse = (lt.LASER_X_M, 0.0, 0.0)
    scores, ratios = scorer.score(
        x, y, yaw,
        gsm.transform_points(
            gsm.select_evenly(points, gsm.REFINE_RAYS), *achse),
        gsm.build_ray_samples(points, *achse, gsm.REFINE_PATH_RAYS))
    assert [k.score for k in umriss.candidates] == pytest.approx(scores)
    assert [k.endpoint_within_0_15_m_ratio
            for k in umriss.candidates] == pytest.approx(ratios)


def test_contour_keeps_places_where_the_robot_cannot_stand_out():
    """Ein Spalt schmaler als Amadeus bleibt in jeder Richtung verboten."""
    raster = 0.05
    gitter = np.full((80, 80), 100, dtype=np.int16)
    gitter[5:75, 5:35] = 0          # Zimmer
    gitter[5:75, 45:51] = 0         # Spalt 0,30 m
    scorer = MapScorer(gitter, raster, 0.0, 0.0)
    rows, columns = scorer.candidate_cells(UMRISS)
    assert columns.max() > 44       # die Zellen selbst sind frei
    yaws = np.radians(np.arange(-180, 180, gsm.COARSE_YAW_STEP_DEG))
    wolke = np.asarray([[0.5, 0.0], [0.0, 0.5]])
    scores, _ = scorer.lattice(1.0).score(
        rows, columns, 0.5, yaws, wolke, wolke, ratios=False,
        contour_points=gsm.contour_points(UMRISS, gsm.CONTOUR_SLACK_M, raster))
    assert np.all(scores[columns > 44] == -1.0)
    assert np.any(scores[columns < 35] >= 0.0)
    # Aus der Karte heraus reicht der Umriss nie.
    punkte = gsm.contour_points(UMRISS, 0.0, raster)
    assert not scorer.contour_free((0.1, 2.0, 0.0), punkte)
    assert not scorer.contour_free((-5.0, 2.0, 0.0), punkte)

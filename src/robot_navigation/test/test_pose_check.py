"""Laufende Lagepruefung (pose_check.py): Mass und Grenzen des Starts.

Erfundene Grundrisse (lage_testdaten.py), zwei Grundrisse, Kartenraster
0,03 und 0,05 m. Die Zahlen sind keine Werte der Wohnung; die Grenzen
kommen aus dem Start (0,85 / 0,85 / 400 Punkte, Toleranz 0,30 m / 12 Grad).
"""

from functools import lru_cache
import math
from pathlib import Path
import sys
from unittest import mock

import numpy as np
import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lage_testdaten as T  # noqa: E402
from robot_navigation import global_scan_matcher as matcher  # noqa: E402
from robot_navigation import pose_check as pc  # noqa: E402
from robot_navigation.global_scan_matcher import (  # noqa: E402
    REFINE_RAYS,
    MapScorer,
    build_ray_samples,
    select_evenly,
    transform_points,
)

TOLERANZ_M = 0.30
TOLERANZ_GIER = math.radians(12.0)
GRENZEN = dict(
    laser_translation_x=T.LASER_X_M, laser_translation_y=0.0,
    laser_yaw_rad=0.0, minimum_score=0.85, minimum_endpoint_ratio=0.85,
    minimum_scan_points=400, tolerance_m=TOLERANZ_M,
    tolerance_yaw_rad=TOLERANZ_GIER)
RASTER = (0.03, 0.05)
# Je Grundriss zwei Lagen in verschiedenen Raeumen (base_link, Gier).
LAGEN = {
    'a': ((2.5, 2.2, 0.3), (8.3, 2.6, 2.0)),
    'b': ((3.0, 1.1, 0.05), (7.9, 3.5, -2.5)),
}
FAELLE = [
    (plan, raster, index)
    for plan in LAGEN for raster in RASTER for index in range(len(LAGEN[plan]))]


@lru_cache(maxsize=None)
def karte(plan, raster):
    grid = T.GRUNDRISSE[plan](raster)
    return grid, MapScorer(grid, raster, 0.0, 0.0)


def pruefen(plan, raster, index, *, art='keiner', abstand=0.0, richtung=0.0,
            gier_deg=0.0, seed=11):
    grid, scorer = karte(plan, raster)
    lage = LAGEN[plan][index]
    rng = np.random.default_rng(seed + index)
    welt = T.stoerer(scorer.occupied, raster, lage, art)
    punkte = T.scan(welt, raster, lage, rng)
    geglaubt = T.versetzt(lage, abstand, richtung, gier_deg)
    return pc.check_pose(scorer, geglaubt, punkte, **GRENZEN)


def endpunkte_des_starts(punkte):
    return transform_points(select_evenly(punkte, REFINE_RAYS), T.LASER_X_M, 0.0, 0.0)


# ---------------------------------------------------------------------------
# Einteilung der Strahlen
# ---------------------------------------------------------------------------
def kleiner_flur():
    """Zwei Raeume nebeneinander, dazwischen eine Wand; rechts Unbekanntes."""
    grid = np.full((40, 100), -1, dtype=np.int16)
    grid[5:35, 5:80] = 100
    grid[7:33, 7:39] = 0       # linker Raum
    grid[7:33, 41:78] = 0      # rechter Raum hinter der Wand (Spalten 39..40)
    return MapScorer(grid, 0.05, 0.0, 0.0)


def test_einteilung_treffer_verdeckt_widerspruch():
    scorer = kleiner_flur()
    lage = (0.8, 1.0, 0.0)            # base_link im linken Raum, Blick +x
    laser_x = T.LASER_X_M
    origin = lage[0] + laser_x        # 1,045 m
    endpunkte = np.asarray([
        (1.95 - lage[0], 0.0),        # an der Trennwand (x 1,95..2,05)
        (1.50 - lage[0], 0.0),        # frei vor der Wand: etwas Neues
        (3.00 - lage[0], 0.0),        # hinter der Trennwand im rechten Raum
        (4.50 - lage[0], 0.0),        # im Unbekannten hinter der Aussenwand
        (6.00 - lage[0], 0.0),        # ausserhalb der Karte
        (0.40 - lage[0], 0.0),        # an der linken Aussenwand (hinten)
    ])
    klassen = pc.classify_rays(scorer, lage, endpunkte, laser_x, 0.0)
    assert origin < 1.5
    assert list(klassen) == [
        pc.HIT, pc.OCCLUDED, pc.CONTRADICTING, pc.CONTRADICTING,
        pc.CONTRADICTING, pc.HIT]


@pytest.mark.parametrize('raster', RASTER)
def test_treffer_genau_wie_mapscorer_an_zufallslagen(raster):
    grid, scorer = karte('a', raster)
    rng = np.random.default_rng(5)
    punkte = T.scan(scorer.occupied, raster, LAGEN['a'][0], rng)
    endpunkte = endpunkte_des_starts(punkte)
    strahlwege = build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, pc.RAY_PATH_BEAMS)
    frei_r, frei_c = np.nonzero(grid == 0)
    for _ in range(40):
        index = rng.integers(len(frei_r))
        x, y = scorer.grid_centers_to_world(frei_r[index], frei_c[index])
        lage = (float(x), float(y), float(rng.uniform(-math.pi, math.pi)))
        klassen = pc.classify_rays(scorer, lage, endpunkte, T.LASER_X_M, 0.0)
        _, quoten = scorer.score(
            np.asarray([lage[0]]), np.asarray([lage[1]]), np.asarray([lage[2]]),
            endpunkte, strahlwege)
        assert np.mean(klassen == pc.HIT) == quoten[0]


@pytest.mark.parametrize('plan,raster,index', FAELLE)
def test_direkte_stufe_ist_das_mass_des_starts(plan, raster, index):
    grid, scorer = karte(plan, raster)
    lage = LAGEN[plan][index]
    punkte = T.scan(scorer.occupied, raster, lage, np.random.default_rng(3))
    geglaubt = T.versetzt(lage, 0.2, 1.0, 5.0)
    ergebnis = pc.check_pose(scorer, geglaubt, punkte, **GRENZEN)
    scores, quoten = scorer.score(
        np.asarray([geglaubt[0]]), np.asarray([geglaubt[1]]),
        np.asarray([geglaubt[2]]), endpunkte_des_starts(punkte),
        build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, 120))
    assert ergebnis.score_at_pose == scores[0]
    assert ergebnis.endpoint_ratio_at_pose == quoten[0]
    assert ergebnis.rays == REFINE_RAYS
    assert ergebnis.valid_scan_points == len(punkte)


def test_strahlzahl_und_strahlwege_kommen_aus_dem_start():
    assert pc.EDGE_MARGIN == 1.0 / REFINE_RAYS
    # Die Verfeinerung des Starts nutzt so viele Strahlwege wie die Pruefung.
    grid, scorer = karte('c', 0.05)
    punkte = T.scan(scorer.occupied, 0.05, (3.0, 2.0, 0.4), np.random.default_rng(1))
    aufrufe = []
    original = matcher.build_ray_samples

    def mitschreiben(points, tx, ty, yaw, maximum_beams):
        aufrufe.append(maximum_beams)
        return original(points, tx, ty, yaw, maximum_beams)

    with mock.patch.object(matcher, 'build_ray_samples', mitschreiben):
        matcher.search_global_pose(
            scorer, punkte, laser_translation_x=T.LASER_X_M,
            laser_translation_y=0.0, laser_yaw_rad=0.0)
    assert max(aufrufe) == pc.RAY_PATH_BEAMS
    # Strahlwege aus Endpunkten: dieselbe Geometrie und dieselben Anteile.
    wenige = punkte[:100]
    for tx, ty, yaw in ((T.LASER_X_M, 0.0, 0.0), (0.2, -0.05, 0.3)):
        start = build_ray_samples(wenige, tx, ty, yaw, pc.RAY_PATH_BEAMS)
        pruefung = pc.ray_samples_from_endpoints(
            transform_points(wenige, tx, ty, yaw), tx, ty)
        np.testing.assert_allclose(pruefung, start, atol=1e-12)


# ---------------------------------------------------------------------------
# Fenster
# ---------------------------------------------------------------------------
def test_fenster_in_metern_symmetrisch_innen_bis_zur_toleranz():
    versaetze, innen = pc.window_offsets(TOLERANZ_M, TOLERANZ_GIER)
    assert versaetze.shape == (1695, 3) and int(innen.sum()) == 1053
    assert any(np.allclose(row, 0.0) for row in versaetze[innen])
    gerundet = {tuple(np.round(row, 9)) for row in versaetze}
    assert gerundet == {tuple(np.round(-row, 9) + 0.0) for row in versaetze}
    radius = np.hypot(versaetze[:, 0], versaetze[:, 1])
    gier = np.abs(versaetze[:, 2])
    assert radius[innen].max() == pytest.approx(TOLERANZ_M)
    assert gier[innen].max() == pytest.approx(TOLERANZ_GIER)
    assert radius.max() == pytest.approx(TOLERANZ_M + pc.WINDOW_STEP_M)
    assert gier.max() == pytest.approx(
        TOLERANZ_GIER + math.radians(pc.WINDOW_YAW_STEP_DEG))
    # Rand: jenseits der Toleranz in Lage oder Gier, nie innen.
    rand = ~innen
    assert np.all((radius[rand] > TOLERANZ_M + 1e-9)
                  | (gier[rand] > TOLERANZ_GIER + 1e-9))


def test_fenster_gleich_fuer_3_und_5_cm_raster():
    versaetze = {}
    for raster in RASTER:
        _, scorer = karte('a', raster)
        lage = LAGEN['a'][0]
        punkte = T.scan(scorer.occupied, raster, lage, np.random.default_rng(2))
        endpunkte = endpunkte_des_starts(punkte)
        gewertet = []
        original = scorer.score

        def mitschreiben(x, y, yaw, *args, **kwargs):
            gewertet.append(np.column_stack((x, y, yaw)))
            return original(x, y, yaw, *args, **kwargs)

        with mock.patch.object(scorer, 'score', mitschreiben):
            pc.best_pose_in_window(
                scorer, lage, endpunkte,
                build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, 120),
                tolerance_m=TOLERANZ_M, tolerance_yaw_rad=TOLERANZ_GIER)
        versaetze[raster] = np.round(gewertet[0] - np.asarray(lage), 9)
    np.testing.assert_array_equal(versaetze[0.03], versaetze[0.05])


def test_rand_nur_wenn_der_rand_um_mehr_als_einen_strahl_besser_ist():
    _, scorer = karte('a', 0.03)
    lage = LAGEN['a'][0]
    punkte = T.scan(scorer.occupied, 0.03, lage, np.random.default_rng(4))
    endpunkte = endpunkte_des_starts(punkte)
    wege = build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, 120)
    _, am_rand, marge = pc.best_pose_in_window(
        scorer, lage, endpunkte, wege, tolerance_m=TOLERANZ_M,
        tolerance_yaw_rad=TOLERANZ_GIER)
    assert not am_rand and marge <= pc.EDGE_MARGIN
    daneben = T.versetzt(lage, 0.42, 0.5, 0.0)
    best, am_rand, marge = pc.best_pose_in_window(
        scorer, daneben, endpunkte, wege, tolerance_m=TOLERANZ_M,
        tolerance_yaw_rad=TOLERANZ_GIER)
    assert am_rand and marge > pc.EDGE_MARGIN
    # Die beste Lage bleibt innerhalb der Toleranz, auch nach der Feinsuche.
    assert math.hypot(best[0] - daneben[0], best[1] - daneben[1]) <= TOLERANZ_M + 1e-9


@pytest.mark.parametrize('raster', RASTER)
def test_flur_laengs_nicht_am_rand_unabhaengig_von_der_reihenfolge(raster):
    _, scorer = karte('b', raster)
    lage = (3.0, 1.1, 0.0)            # langer Flur, Blick laengs
    punkte = T.scan(scorer.occupied, raster, lage, np.random.default_rng(6))
    endpunkte = endpunkte_des_starts(punkte)
    wege = build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, 120)
    vorher = pc.best_pose_in_window(
        scorer, lage, endpunkte, wege, tolerance_m=TOLERANZ_M,
        tolerance_yaw_rad=TOLERANZ_GIER)
    assert vorher[1] is False
    original = pc.window_offsets
    for ordnung in ('rueckwaerts', 'gemischt'):
        def umgestellt(tol, tol_yaw, ordnung=ordnung):
            versaetze, innen = original(tol, tol_yaw)
            index = np.arange(len(innen))[::-1] if ordnung == 'rueckwaerts' else (
                np.random.default_rng(9).permutation(len(innen)))
            return versaetze[index], innen[index]

        with mock.patch.object(pc, 'window_offsets', umgestellt):
            nachher = pc.best_pose_in_window(
                scorer, lage, endpunkte, wege, tolerance_m=TOLERANZ_M,
                tolerance_yaw_rad=TOLERANZ_GIER)
        assert nachher[1] is vorher[1]
        assert nachher[0] == pytest.approx(vorher[0], abs=1e-12)


@pytest.mark.parametrize('ursprung', [(0.0, 0.0, 0.0), (-3.217, 1.4, 0.0),
                                      (2.0, -1.0, 0.3)])
@pytest.mark.parametrize('raster', (0.03, 0.05, 0.029999999329447746))
def test_fenster_wertet_wie_mapscorer(raster, ursprung):
    """Gemeinsame Rechnung des Fensters gleich ``MapScorer.score``, auch am
    Kartenrand und mit gedrehtem Ursprung."""
    grid = T.GRUNDRISSE['a'](0.03 if raster < 0.04 else 0.05)
    scorer = MapScorer(grid, raster, *ursprung)
    rng = np.random.default_rng(12)
    punkte = T.scan(scorer.occupied, raster, LAGEN['a'][0], rng)
    endpunkte = endpunkte_des_starts(punkte)
    wege = build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, 120)
    versaetze, _ = pc.window_offsets(TOLERANZ_M, TOLERANZ_GIER)
    ecke = scorer.grid_centers_to_world(3.1, 4.2)
    mitte = scorer.grid_centers_to_world(*(0.5 * np.asarray(grid.shape)))
    geprueft = 0
    for x, y in (ecke, mitte):
        lage = (float(x), float(y), float(rng.uniform(-3.0, 3.0)))
        moeglich = pc.possible_base_poses(
            scorer, lage[0] + versaetze[:, 0], lage[1] + versaetze[:, 1])
        ist = pc._window_scores(
            scorer, lage, versaetze, moeglich, endpunkte, wege)
        soll, _ = scorer.score(
            lage[0] + versaetze[moeglich, 0], lage[1] + versaetze[moeglich, 1],
            lage[2] + versaetze[moeglich, 2], endpunkte, wege)
        np.testing.assert_allclose(ist[moeglich], soll, rtol=0.0, atol=1e-12)
        assert np.all(np.isneginf(ist[~moeglich]))
        geprueft += int(np.count_nonzero(moeglich))
    assert geprueft > 1000


def test_nachruecken_bleibt_wo_der_scan_nichts_unterscheidet():
    """Langer Flur: laengs passen viele Lagen gleich gut. Nachgerueckt wird
    nur quer und im Winkel; die beste Lage waere laengs Zufall."""
    _, scorer = karte('b', 0.03)
    wahr = (3.0, 1.1, 0.0)
    for saat in range(4):
        punkte = T.scan(scorer.occupied, 0.03, wahr, np.random.default_rng(saat))
        geglaubt = (wahr[0] + 0.02, wahr[1] + 0.12, math.radians(5.0))
        ziel = pc.nearest_good_pose(
            scorer, geglaubt, punkte, laser_translation_x=T.LASER_X_M,
            laser_translation_y=0.0, laser_yaw_rad=0.0, tolerance_m=TOLERANZ_M,
            tolerance_yaw_rad=TOLERANZ_GIER)
        assert abs(ziel[1] - wahr[1]) <= 0.05
        assert abs(ziel[2] - wahr[2]) <= math.radians(1.5)
        assert abs(ziel[0] - geglaubt[0]) <= 0.05


@pytest.mark.parametrize('plan,raster,index', FAELLE)
def test_nachruecken_bringt_die_lage_zurueck(plan, raster, index):
    grid, scorer = karte(plan, raster)
    wahr = LAGEN[plan][index]
    rng = np.random.default_rng(40 + index)
    punkte = T.scan(scorer.occupied, raster, wahr, rng)
    geglaubt = T.versetzt(wahr, 0.2, rng.uniform(-3.0, 3.0), 5.0)
    if not pc.possible_base_poses(scorer, [geglaubt[0]], [geglaubt[1]])[0]:
        pytest.skip('Versatz endet in der Wand')
    ziel = pc.nearest_good_pose(
        scorer, geglaubt, punkte, laser_translation_x=T.LASER_X_M,
        laser_translation_y=0.0, laser_yaw_rad=0.0, tolerance_m=TOLERANZ_M,
        tolerance_yaw_rad=TOLERANZ_GIER)
    fehler = math.dist(ziel[:2], wahr[:2])
    if (plan, index) == ('b', 0):
        # Laengs im langen Flur unterscheidet der Scan wenig: Dort bleibt ein
        # Rest, quer nicht.
        assert abs(ziel[1] - wahr[1]) <= 0.05 and fehler < 0.15
    else:
        assert fehler <= 0.08
    assert abs(pc.normalize_angle(ziel[2] - wahr[2])) <= math.radians(2.5)


# ---------------------------------------------------------------------------
# Urteile
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('plan,raster,index', FAELLE)
def test_richtige_lage_ohne_neues_direkt_bestaetigt(plan, raster, index):
    ergebnis = pruefen(plan, raster, index)
    assert (ergebnis.verdict, ergebnis.path) == ('confirmed', 'direct')
    assert ergebnis.best == LAGEN[plan][index]


FEHLER_IN_DER_TOLERANZ = [
    (0.10, 0.7, 0.0), (0.20, 2.0, 0.0), (0.0, 0.0, 3.0), (0.0, 0.0, -8.0),
    (0.0, 0.0, 12.0), (0.20, -1.0, 8.0)]


@pytest.mark.parametrize('plan,raster,index', FAELLE)
@pytest.mark.parametrize('art', ['keiner', 'zwei_menschen'])
def test_fehler_in_der_toleranz_des_starts_bestaetigt(plan, raster, index, art):
    for abstand, richtung, gier in FEHLER_IN_DER_TOLERANZ:
        ergebnis = pruefen(plan, raster, index, art=art, abstand=abstand,
                           richtung=richtung, gier_deg=gier)
        assert ergebnis.verdict == 'confirmed', (abstand, gier, ergebnis.reason)
        assert ergebnis.offset_m <= TOLERANZ_M + 1e-9
        assert ergebnis.offset_yaw_rad <= TOLERANZ_GIER + 1e-9


FEHLER_JENSEITS = [
    (0.40, 1.0, 0.0), (0.60, -2.0, 0.0), (0.0, 0.0, 15.0), (0.0, 0.0, -25.0),
    (0.50, 0.3, 15.0)]


@pytest.mark.parametrize('plan,raster,index', FAELLE)
def test_versatz_jenseits_der_toleranz_widerlegt(plan, raster, index):
    for abstand, richtung, gier in FEHLER_JENSEITS:
        ergebnis = pruefen(plan, raster, index, abstand=abstand,
                           richtung=richtung, gier_deg=gier)
        assert ergebnis.verdict == 'refuted', (abstand, gier, ergebnis)
        assert ergebnis.reason


@pytest.mark.parametrize('plan,raster,index', FAELLE)
def test_neues_dicht_vor_dem_laser_widerlegt_die_richtige_lage_nicht(
        plan, raster, index):
    # Entscheidung 3.12 a: Strahlen, die im kartierten Freiraum an etwas
    # Neuem enden, zaehlen nicht gegen die Lage.
    mensch = pruefen(plan, raster, index, art='mensch_0.5')
    assert mensch.verdict == 'confirmed', mensch.reason
    schrank = pruefen(plan, raster, index, art='schrank_1.2')
    assert schrank.verdict in ('confirmed', 'supported'), schrank.reason
    if schrank.verdict == 'supported':
        assert pc.majority_supports(schrank.hits, schrank.contradicting, schrank.rays)


@pytest.mark.parametrize('treffer,widerspruch,score,frei,grund', [
    (95, 5, 0.90, True, ''),
    (80, 20, 0.95, False, 'Wandtrefferquote 0.800 < 0.850'),
    (95, 5, 0.80, False, 'Gesamtscore 0.800 < 0.850'),
    (30, 9, 0.95, False, 'Nur 390 Punkte mit Aussage; mindestens 400 erforderlich'),
])
def test_grenzen_des_starts_an_der_besten_innenlage_einzeln(
        treffer, widerspruch, score, frei, grund):
    # 100 Strahlen aus 1000 gueltigen Punkten; der Rest ist verdeckt.
    klassen = np.full(100, pc.OCCLUDED, dtype=np.int8)
    klassen[:treffer] = pc.HIT
    klassen[treffer:treffer + widerspruch] = pc.CONTRADICTING
    gewertet = []

    def wertung(scorer, pose, endpoints, rays):
        gewertet.append(len(endpoints))
        return score, 1.0

    with mock.patch.object(pc, 'classify_rays', lambda *a: klassen), \
            mock.patch.object(pc, '_score', wertung):
        stufe = pc._stage(None, (0.0, 0.0, 0.0), np.zeros((100, 2)),
                          (T.LASER_X_M, 0.0), 1000, 100, (0.85, 0.85, 400))
    assert stufe.passed is frei and stufe.reason == grund
    assert (stufe.hits, stufe.contradicting) == (treffer, widerspruch)
    assert stufe.occluded == 100 - treffer - widerspruch
    assert stufe.informative_points == (treffer + widerspruch) * 10
    # Der Score zaehlt nur die Strahlen mit Aussage, nie die verdeckten.
    assert gewertet in ([], [treffer + widerspruch])


def test_gestuetzt_braucht_die_mehrheit():
    assert pc.majority_supports(15, 0, 30)
    assert pc.majority_supports(15, 5, 35)
    assert not pc.majority_supports(14, 0, 30)
    assert not pc.majority_supports(10, 5, 30)
    # Fall mit Urteil gestuetzt: Schrank vor Amadeus im Zimmer von Grundriss B.
    _, scorer = karte('b', 0.03)
    lage = (1.7, 4.0, 1.0)
    welt = T.stoerer(scorer.occupied, 0.03, lage, 'schrank_1.2')
    punkte = T.scan(welt, 0.03, lage, np.random.default_rng(7))
    ergebnis = pc.check_pose(scorer, lage, punkte, **GRENZEN)
    assert (ergebnis.verdict, ergebnis.path) == ('supported', 'supported')
    assert ergebnis.hits >= ergebnis.occluded
    # Ohne Mehrheit nie gestuetzt; die Grenzen gelten aber, nichts spricht
    # gegen die Lage: nicht pruefbar, nie widerlegt (Befund 1 der
    # Gegenpruefung, Entscheidung 3.12 a).
    with mock.patch.object(pc, 'majority_supports', lambda *args: False):
        ohne = pc.check_pose(scorer, lage, punkte, **GRENZEN)
    assert (ohne.verdict, ohne.path) == ('occluded', 'none')
    assert 'verdeckte Strahlen' in ohne.reason


MENSCHEN_DICHT = ('zwei_nah', 'drei_nah', 'vier_0.5', 'vier_0.6')


def test_menschen_dicht_um_amadeus_widerlegen_die_richtige_lage_nie():
    # Befund 1 der Gegenpruefung: Zwei bis vier Menschen 0,35 bis 0,6 m vor
    # dem Laser, geglaubte Lage = wahre Lage. Frueher kam hier in bis zu der
    # Haelfte der Lagen zweimal 'refuted' ohne einen widersprechenden Strahl
    # (Mehrheitsregel T >= V in Stufe 3). Jetzt nie 'refuted'.
    ueber_mehrheit = 0
    for plan in ('a', 'b', 'c'):
        grid, scorer = karte(plan, 0.03)
        frei_r, frei_c = np.nonzero((grid == 0) & (scorer.clearance >= 0.45))
        rng = np.random.default_rng(31)
        for art in MENSCHEN_DICHT:
            for _ in range(5):
                k = rng.integers(len(frei_r))
                x, y = scorer.grid_centers_to_world(frei_r[k], frei_c[k])
                lage = (float(x), float(y), float(rng.uniform(-math.pi, math.pi)))
                welt = T.stoerer(scorer.occupied, 0.03, lage, art)
                punkte = T.scan(welt, 0.03, lage, rng)
                ergebnis = pc.check_pose(scorer, lage, punkte, **GRENZEN)
                assert ergebnis.verdict != 'refuted', (plan, art, lage, ergebnis.reason)
                if ergebnis.verdict == 'occluded' and 'Treffer gegen' in ergebnis.reason:
                    ueber_mehrheit += 1
                    assert ergebnis.hits < ergebnis.occluded
    # Der Fall des Befunds kommt in dieser Stichprobe wirklich vor.
    assert ueber_mehrheit >= 3


@pytest.mark.parametrize('raster', RASTER)
def test_score_gilt_endpunkte_12_cm_vor_allen_waenden_nicht_direkt(raster):
    _, scorer = karte('a', raster)
    lage = LAGEN['a'][0]
    punkte = T.scan(scorer.occupied, raster, lage, np.random.default_rng(8),
                    rauschen=0.0)
    laenge = np.hypot(punkte[:, 0], punkte[:, 1])
    kuerzer = punkte * ((laenge - 0.12) / laenge)[:, None]
    ergebnis = pc.check_pose(scorer, lage, kuerzer, **GRENZEN)
    assert ergebnis.endpoint_ratio_at_pose >= 0.85
    assert ergebnis.score_at_pose < 0.85
    assert ergebnis.path != 'direct'


@pytest.mark.parametrize('raster', RASTER)
def test_zu_wenige_punkte_und_zugestellt_nicht_pruefbar(raster):
    _, scorer = karte('a', raster)
    lage = LAGEN['a'][0]
    punkte = T.scan(scorer.occupied, raster, lage, np.random.default_rng(9))
    wenig = pc.check_pose(scorer, lage, punkte[:399], **GRENZEN)
    assert (wenig.verdict, wenig.path) == ('occluded', 'none')
    assert '399' in wenig.reason
    assert pc.check_pose(scorer, lage, punkte[:400], **GRENZEN).verdict != 'occluded'
    zu = pruefen('a', raster, 0, art='umstellt')
    assert zu.verdict == 'occluded', zu.reason


def test_lage_in_belegter_zelle_oder_ausserhalb_der_karte_widerlegt():
    # Entscheidung 3.12 c: dort kann Amadeus nicht stehen.
    _, scorer = karte('a', 0.03)
    lage = LAGEN['a'][0]
    punkte = T.scan(scorer.occupied, 0.03, lage, np.random.default_rng(10))
    in_der_wand = (4.55, 1.0, 0.3)            # Wand zwischen Labor und Flur
    rows, cols, _ = scorer.world_to_grid_arrays(
        np.asarray([in_der_wand[0]]), np.asarray([in_der_wand[1]]))
    assert scorer.occupied[rows[0], cols[0]]
    ergebnis = pc.check_pose(scorer, in_der_wand, punkte, **GRENZEN)
    assert (ergebnis.verdict, ergebnis.path) == ('refuted', 'none')
    assert 'belegten Kartenzelle' in ergebnis.reason
    draussen = pc.check_pose(scorer, (-1.0, 2.0, 0.0), punkte, **GRENZEN)
    assert draussen.verdict == 'refuted' and 'ausserhalb' in draussen.reason
    # Befund 5 der Gegenpruefung: auch bei zu wenigen Punkten (Sicht
    # verdeckt) widerlegt, nicht "nicht pruefbar"; dafuer braucht es keinen Scan.
    for wenig in (punkte[:399], punkte[:0]):
        wand = pc.check_pose(scorer, in_der_wand, wenig, **GRENZEN)
        assert (wand.verdict, wand.path) == ('refuted', 'none'), wand.reason
        assert 'belegten Kartenzelle' in wand.reason
        aussen = pc.check_pose(scorer, (-1.0, 2.0, 0.0), wenig, **GRENZEN)
        assert aussen.verdict == 'refuted' and 'ausserhalb' in aussen.reason
    # An einer freien Lage bleiben zu wenige Punkte "nicht pruefbar".
    assert pc.check_pose(scorer, lage, punkte[:399], **GRENZEN).verdict == 'occluded'
    # Die beste Lage im Fenster liegt nie in einer belegten Zelle.
    nah = (0.62, 2.2, 0.0)                    # 12 cm vor der Aussenwand
    best, _, _ = pc.best_pose_in_window(
        scorer, nah, endpunkte_des_starts(punkte),
        build_ray_samples(punkte, T.LASER_X_M, 0.0, 0.0, 120),
        tolerance_m=TOLERANZ_M, tolerance_yaw_rad=TOLERANZ_GIER)
    assert pc.possible_base_poses(scorer, [best[0]], [best[1]])[0]


def test_nicht_endliche_oder_ungueltige_eingaben_werfen():
    _, scorer = karte('c', 0.05)
    lage = (3.0, 2.0, 0.0)
    punkte = T.scan(scorer.occupied, 0.05, lage, np.random.default_rng(12))
    for falsch in ((math.nan, 2.0, 0.0), (3.0, math.inf, 0.0), (3.0, 2.0), 'xyz'):
        with pytest.raises(ValueError):
            pc.check_pose(scorer, falsch, punkte, **GRENZEN)
    kaputt = punkte.copy()
    kaputt[5, 0] = math.nan
    for falsch in (kaputt, punkte[:, :1], punkte.ravel()):
        with pytest.raises(ValueError):
            pc.check_pose(scorer, lage, falsch, **GRENZEN)
    for name, wert in (
            ('minimum_score', 0.0), ('minimum_score', 1.5),
            ('minimum_endpoint_ratio', math.nan), ('minimum_scan_points', True),
            ('minimum_scan_points', 0), ('minimum_scan_points', 400.0),
            ('tolerance_m', 0.0), ('tolerance_yaw_rad', -0.1),
            ('laser_translation_x', math.nan)):
        with pytest.raises(ValueError):
            pc.check_pose(scorer, lage, punkte, **(GRENZEN | {name: wert}))
    with pytest.raises(ValueError):
        pc.window_offsets(math.inf, TOLERANZ_GIER)
    with pytest.raises(ValueError):
        pc.classify_rays(scorer, lage, punkte, math.nan, 0.0)


# ---------------------------------------------------------------------------
# Lagegrundlage
# ---------------------------------------------------------------------------
def test_compose_verknuepft_ebene_lagen():
    assert pc.compose((0.0, 0.0, 0.0), (1.0, 2.0, 0.5)) == pytest.approx((1.0, 2.0, 0.5))
    x, y, yaw = pc.compose((1.0, 1.0, math.pi / 2), (1.0, 0.0, math.pi))
    assert (x, y) == pytest.approx((1.0, 2.0))
    assert yaw == pytest.approx(-math.pi / 2)
    with pytest.raises(ValueError):
        pc.compose((math.nan, 0.0, 0.0), (0.0, 0.0, 0.0))


def test_lagegrundlage_passt_nur_mit_rechengenauigkeit():
    karte_zu_odom = (2.0, -1.0, 0.4)
    odom_zu_basis = (0.7, 0.3, -0.1)
    amcl = pc.compose(karte_zu_odom, odom_zu_basis)
    assert pc.pose_basis_agrees(karte_zu_odom, odom_zu_basis, amcl)
    assert not pc.pose_basis_agrees(
        karte_zu_odom, odom_zu_basis, (amcl[0] + 0.02, amcl[1], amcl[2]))
    assert not pc.pose_basis_agrees(
        karte_zu_odom, odom_zu_basis, (amcl[0], amcl[1], amcl[2] + math.radians(1.0)))
    assert not pc.pose_basis_agrees(
        karte_zu_odom, odom_zu_basis, (math.nan, amcl[1], amcl[2]))
    with pytest.raises(ValueError):
        pc.pose_basis_agrees(karte_zu_odom, odom_zu_basis, amcl, tolerance_m=0.0)

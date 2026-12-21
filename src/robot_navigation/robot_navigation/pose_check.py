"""ROS-freie laufende Lagepruefung (Paket Wiederfinden, Stufe a).

Prueft eine geglaubte Lage (die Lage, mit der Nav2 faehrt) gegen einen
Laserscan, mit dem Mass und den Grenzen des Starts (global_scan_matcher,
global_scan_localizer, localization_guard). Kein eigener Schwellwert:

- Treffer: Endpunkt hoechstens 0,15 m von einer belegten Zelle, genau wie
  ``MapScorer.score`` (dieselbe Formel).
- Widerspruch: kein Treffer und der Strahl durchstoesst vorher eine belegte
  Zelle, oder der Endpunkt liegt im Unbekannten oder ausserhalb der Karte.
  Etwas Neues verkuerzt Strahlen, es verlaengert keinen.
- Verdeckt: kein Treffer, Strahlweg frei, Endpunkt in kartiertem Freiraum.
  Solche Strahlen enden an etwas Neuem und zaehlen nicht gegen die Lage
  (Entscheidung des Integrators 3.12 a).

Stufen je Probe:

1. Lage in einer belegten Zelle oder ausserhalb der Karte: ``refuted``
   (Amadeus kann dort nicht stehen; Entscheidung 3.12 c), auch ohne Scan;
2. weniger gueltige Punkte als der Start verlangt: ``occluded``;
3. direkt: an der Lage Score und Wandtrefferquote des Starts ueber alle
   Strahlen: ``confirmed``;
4. Fenster um die Lage bis zur Toleranz des Starts (0,30 m, 12 Grad), eine
   Schrittweite Rand dahinter: passt der Scan am Rand nicht um mehr als einen
   Strahl (1/720) besser als innen und gelten an der besten Innenlage die
   Grenzen des Starts ueber die Strahlen mit Aussage: ``confirmed``;
5. wie 4, aber ohne die an der Lage verdeckten Strahlen, und es stuetzen
   mehr Strahlen, als verdeckt entschuldigt werden: ``supported``; gelten
   die Grenzen, aber es ist mehr verdeckt, als stuetzt: ``occluded`` (nichts
   spricht gegen die Lage, etwa Menschen dicht um Amadeus);
6. sonst ``occluded`` (zu wenig Aussage) oder ``refuted`` (passt jenseits
   der Toleranz besser oder verfehlt die Grenzen des Starts).

Herleitung und Rechnung: Entwurf Wiederfinden, Abschnitte 2.1 und 2.2.
Alle Groessen in Metern und Radiant, unabhaengig vom Kartenraster.
"""

from dataclasses import dataclass
import math
from typing import Optional, Tuple

import numpy as np

from robot_navigation.global_scan_matcher import (
    ENDPOINT_SIGMA_M,
    REFINE_RAYS,
    MapScorer,
    build_ray_samples,
    select_evenly,
    transform_points,
)


HIT, OCCLUDED, CONTRADICTING = 0, 1, 2
# Treffergrenze des Starts (MapScorer.score, 0,15 m); ein Test haelt fest,
# dass die Einteilung genau dieselben Treffer zaehlt.
ENDPOINT_TOLERANCE_M = 0.15
# Fenster in Metern, nicht in Zellen: zwei Zellen der 3-cm-Karte.
WINDOW_STEP_M = 0.06
WINDOW_YAW_STEP_DEG = 2.0
# Feinsuche um die beste Innenlage: Aufloesung des Starts auf der 3-cm-Karte.
FINE_STEP_M = 0.03
FINE_YAW_DEG = 1.0
# Mehr, als ein einzelner der 720 Strahlen an der Wertung aendern kann.
EDGE_MARGIN = 1.0 / REFINE_RAYS
# Strahlwege wie in der Verfeinerung des Starts (search_global_pose:
# build_ray_samples mit 120 Strahlen, Anteile 0,2/0,4/0,6/0,8); ein Test
# haelt die Gleichheit fest.
RAY_PATH_BEAMS = 120
RAY_PATH_FRACTIONS = (0.2, 0.4, 0.6, 0.8)
# Nachruecken (nearest_good_pose): So viel schlechter als die beste Lage darf
# die naehere werten (rund vier von 720 Strahlen; gemessen, KONZEPT 10.42). Ein
# Grad Drehung zaehlt dabei wie ein Zentimeter Weg.
NEAREST_MARGIN = 0.006
NEAREST_YAW_M_PER_RAD = 0.01 / math.radians(1.0)
# Abtastung des Strahlwegs: halbe Zelle, damit duenne schraege Waende nicht
# uebersprungen werden.
RAY_TRACE_STEP_CELLS = 0.5
_ANGLE_EPS = 1e-9

Pose2D = Tuple[float, float, float]


@dataclass(frozen=True)
class PoseCheck:
    verdict: str                      # confirmed | supported | occluded | refuted
    path: str                         # direct | window | supported | none
    reason: str
    valid_scan_points: int
    rays: int
    score_at_pose: Optional[float]    # Score des Starts an der Lage, alle Strahlen
    endpoint_ratio_at_pose: Optional[float]  # Quote des Starts an der Lage
    score_best: Optional[float]       # beste Innenlage, Strahlen mit Aussage
    hits: int
    occluded: int
    contradicting: int
    supported_ratio: Optional[float]  # hits / (hits + contradicting)
    informative_points: float         # (hits + contradicting) * valid / rays
    best: Optional[Pose2D]
    offset_m: float                   # beste Innenlage gegen die Lage
    offset_yaw_rad: float
    at_window_edge: bool
    edge_margin: Optional[float]      # bester Rand minus bestes Innen


def normalize_angle(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def _finite_pose(pose, label='Lage') -> Pose2D:
    try:
        values = tuple(float(value) for value in pose)
    except (TypeError, ValueError) as error:
        raise ValueError(f'{label} muss drei Zahlen enthalten') from error
    if len(values) != 3 or not all(math.isfinite(value) for value in values):
        raise ValueError(f'{label} muss drei endliche Zahlen enthalten')
    return values


def _points(points, label='Punkte') -> np.ndarray:
    array = np.asarray(points, dtype=np.float64)
    if array.ndim != 2 or array.shape[1:] != (2,):
        raise ValueError(f'{label} muessen die Form (n, 2) haben')
    if not np.all(np.isfinite(array)):
        raise ValueError(f'{label} enthalten nicht endliche Werte')
    return array


def _positive(value, label):
    if isinstance(value, bool):
        raise ValueError(f'{label} muss eine Zahl sein')
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f'{label} muss eine Zahl sein') from error
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(f'{label} muss endlich und > 0 sein')
    return number


def _ratio(value, label):
    number = _positive(value, label)
    if number > 1.0:
        raise ValueError(f'{label} darf hoechstens 1 sein')
    return number


def window_offsets(tolerance_m: float, tolerance_yaw_rad: float
                   ) -> Tuple[np.ndarray, np.ndarray]:
    """Versaetze (n, 3) um null und Maske ``innen`` (bis zur Toleranz).

    Innen: hoechstens ``tolerance_m`` und ``tolerance_yaw_rad`` neben der
    Lage. Rand: eine Schrittweite weiter (Kreis in der Ebene, Gier getrennt).
    Unabhaengig vom Kartenraster.
    """
    tolerance_m = _positive(tolerance_m, 'Positionstoleranz')
    tolerance_yaw_rad = _positive(tolerance_yaw_rad, 'Winkeltoleranz')
    yaw_step = math.radians(WINDOW_YAW_STEP_DEG)
    inner_ratio = tolerance_m / WINDOW_STEP_M
    inner_yaw_ratio = tolerance_yaw_rad / yaw_step
    outer = int(math.floor(inner_ratio + _ANGLE_EPS)) + 1
    outer_yaw = int(math.floor(inner_yaw_ratio + _ANGLE_EPS)) + 1
    offsets = []
    inner = []
    for i in range(-outer, outer + 1):
        for j in range(-outer, outer + 1):
            radius_squared = i * i + j * j
            if radius_squared > outer * outer:
                continue
            position_inner = radius_squared <= inner_ratio ** 2 + 1e-6
            for k in range(-outer_yaw, outer_yaw + 1):
                offsets.append((i * WINDOW_STEP_M, j * WINDOW_STEP_M, k * yaw_step))
                inner.append(
                    position_inner and abs(k) <= inner_yaw_ratio + 1e-6)
    return np.asarray(offsets, dtype=np.float64), np.asarray(inner, dtype=bool)


def possible_base_poses(scorer: MapScorer, x, y) -> np.ndarray:
    """Lagen, an denen Amadeus stehen kann: in der Karte, nicht belegt."""
    rows, columns, inside = scorer.world_to_grid_arrays(
        np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64))
    result = np.zeros(np.shape(inside), dtype=bool)
    result[inside] = ~scorer.occupied[rows[inside], columns[inside]]
    return result


def ray_samples_from_endpoints(endpoints: np.ndarray, laser_x: float,
                               laser_y: float,
                               maximum_beams: int = RAY_PATH_BEAMS) -> np.ndarray:
    """Strahlwege wie build_ray_samples, aber aus Endpunkten in base_link."""
    selected = select_evenly(np.asarray(endpoints, dtype=np.float64), maximum_beams)
    origin = np.asarray((laser_x, laser_y), dtype=np.float64)
    fractions = np.asarray(RAY_PATH_FRACTIONS, dtype=np.float64)
    relative = selected - origin
    return (origin + relative[:, None, :] * fractions[None, :, None]).reshape(-1, 2)


def classify_rays(scorer: MapScorer, pose: Pose2D, endpoints: np.ndarray,
                  laser_x: float, laser_y: float) -> np.ndarray:
    """Je Strahl HIT, OCCLUDED oder CONTRADICTING an einer Lage.

    ``endpoints`` sind Endpunkte in base_link, ``laser_x``/``laser_y`` der
    Ursprung des Lasers in base_link.
    """
    x, y, yaw = _finite_pose(pose)
    points = _points(endpoints, 'Endpunkte')
    if not (math.isfinite(laser_x) and math.isfinite(laser_y)):
        raise ValueError('Laserlage muss endlich sein')
    cosine, sine = math.cos(yaw), math.sin(yaw)
    end_x = x + cosine * points[:, 0] - sine * points[:, 1]
    end_y = y + sine * points[:, 0] + cosine * points[:, 1]
    origin_x = x + cosine * laser_x - sine * laser_y
    origin_y = y + sine * laser_x + cosine * laser_y

    rows, columns, inside = scorer.world_to_grid_arrays(end_x, end_y)
    likelihood = np.zeros(points.shape[0], dtype=np.float64)
    likelihood[inside] = np.exp(
        -0.5 * (scorer.wall_distance[rows[inside], columns[inside]]
                / ENDPOINT_SIGMA_M) ** 2)
    threshold = math.exp(-0.5 * (ENDPOINT_TOLERANCE_M / ENDPOINT_SIGMA_M) ** 2)
    hit = likelihood >= threshold
    free_end = np.zeros(points.shape[0], dtype=bool)
    free_end[inside] = scorer.grid[rows[inside], columns[inside]] == 0

    delta_x = end_x - origin_x
    delta_y = end_y - origin_y
    length = np.hypot(delta_x, delta_y)
    # Belegte Zellen naeher als Toleranz plus eine Zelle vor dem Endpunkt
    # gehoeren zur Wand am Endpunkt, nicht zu einem Durchstossen.
    reach = length - (ENDPOINT_TOLERANCE_M + scorer.resolution)
    through = np.zeros(points.shape[0], dtype=bool)
    step = scorer.resolution * RAY_TRACE_STEP_CELLS
    safe_length = np.maximum(length, 1e-9)
    unit_x = delta_x / safe_length
    unit_y = delta_y / safe_length
    for start in range(0, points.shape[0], 128):
        stop = min(start + 128, points.shape[0])
        local_reach = reach[start:stop]
        maximum = float(np.max(local_reach)) if local_reach.size else 0.0
        if maximum <= 0.0:
            continue
        distances = np.arange(1, int(math.ceil(maximum / step)) + 1) * step
        sample_x = origin_x + unit_x[start:stop, None] * distances[None, :]
        sample_y = origin_y + unit_y[start:stop, None] * distances[None, :]
        sample_rows, sample_columns, sample_inside = scorer.world_to_grid_arrays(
            sample_x, sample_y)
        occupied = np.zeros(sample_x.shape, dtype=bool)
        occupied[sample_inside] = scorer.occupied[
            sample_rows[sample_inside], sample_columns[sample_inside]]
        occupied &= distances[None, :] <= local_reach[:, None]
        through[start:stop] = occupied.any(axis=1)

    classes = np.full(points.shape[0], CONTRADICTING, dtype=np.int8)
    classes[hit] = HIT
    classes[~hit & ~through & free_end] = OCCLUDED
    return classes


def _score(scorer, pose, endpoints, ray_points):
    scores, ratios = scorer.score(
        np.asarray([pose[0]]), np.asarray([pose[1]]), np.asarray([pose[2]]),
        endpoints, ray_points)
    return float(scores[0]), float(ratios[0])


def _closest_best(scores, offsets, candidates):
    """Index der besten Lage; Gleichstand: die naechste an der Lage."""
    indices = np.flatnonzero(candidates)
    best_score = np.max(scores[indices])
    tied = indices[scores[indices] == best_score]
    distance = offsets[tied, 0] ** 2 + offsets[tied, 1] ** 2
    yaw = np.abs(offsets[tied, 2])
    order = np.lexsort((tied, yaw, distance))
    return int(tied[order[0]])


def _window_scores(scorer: MapScorer, pose: Pose2D, offsets: np.ndarray,
                   possible: np.ndarray, endpoints: np.ndarray,
                   ray_points: np.ndarray) -> np.ndarray:
    """Wertung jeder moeglichen Fensterlage; -inf, wo keine sein kann.

    Die Lagen des Fensters teilen sich Spalten, Zeilen und Blickrichtungen;
    die Tabellen des Rasters rechnen sie deshalb gemeinsam (KONZEPT 10.42).
    Die Wertungen sind die von ``MapScorer.score``; ein Test vergleicht beide.
    Bei gedrehtem Kartenursprung rechnet ``score`` jede Lage fuer sich.
    """
    scores = np.full(offsets.shape[0], -np.inf, dtype=np.float64)
    if scorer.origin_yaw != 0.0:
        scores[possible], _ = scorer.score(
            pose[0] + offsets[possible, 0], pose[1] + offsets[possible, 1],
            pose[2] + offsets[possible, 2], endpoints, ray_points,
            chunk_size=128)
        return scores
    step_x, column = np.unique(offsets[possible, 0], return_inverse=True)
    step_y, row = np.unique(offsets[possible, 1], return_inverse=True)
    step_yaw, turn = np.unique(offsets[possible, 2], return_inverse=True)
    places, place = np.unique(
        column * step_y.size + row, return_inverse=True)
    reach = max(
        float(np.max(np.hypot(points[:, 0], points[:, 1])))
        for points in (endpoints, ray_points))
    scores[possible] = scorer.lattice(reach).score_places(
        (pose[0] + step_x - scorer.origin_x) / scorer.resolution,
        (pose[1] + step_y - scorer.origin_y) / scorer.resolution,
        places // step_y.size, places % step_y.size, pose[2] + step_yaw,
        endpoints, ray_points)[place, turn]
    return scores


def _window(scorer: MapScorer, pose: Pose2D, endpoints: np.ndarray,
            ray_points: np.ndarray, tolerance_m: float,
            tolerance_yaw_rad: float):
    """(Versaetze, Maske innen, Maske moeglich, Wertungen) um eine Lage."""
    offsets, inner = window_offsets(tolerance_m, tolerance_yaw_rad)
    possible = possible_base_poses(
        scorer, pose[0] + offsets[:, 0], pose[1] + offsets[:, 1])
    if not np.any(inner & possible):
        raise ValueError('Im Fenster liegt keine Lage, an der Amadeus stehen kann')
    return offsets, inner, possible, _window_scores(
        scorer, pose, offsets, possible, endpoints, ray_points)


def _refined(scorer: MapScorer, pose: Pose2D, offset: np.ndarray, choose,
             endpoints: np.ndarray, ray_points: np.ndarray,
             tolerance_m: float, tolerance_yaw_rad: float) -> Pose2D:
    """Feinsuche um eine Innenlage; ``choose`` waehlt aus den Wertungen."""
    x, y, yaw = pose
    fine_steps = np.asarray((-FINE_STEP_M, 0.0, FINE_STEP_M))
    fine_yaws = np.radians((-FINE_YAW_DEG, 0.0, FINE_YAW_DEG))
    fine_x, fine_y, fine_yaw = (
        values.ravel() for values in np.meshgrid(
            fine_steps, fine_steps, fine_yaws, indexing='ij'))
    fine_offsets = np.column_stack((
        offset[0] + fine_x, offset[1] + fine_y, offset[2] + fine_yaw))
    # Die Lage bleibt innerhalb der Toleranz des Starts.
    tolerance_m = _positive(tolerance_m, 'Positionstoleranz')
    tolerance_yaw_rad = _positive(tolerance_yaw_rad, 'Winkeltoleranz')
    fine_inner = (
        (np.hypot(fine_offsets[:, 0], fine_offsets[:, 1]) <= tolerance_m + 1e-9)
        & (np.abs(fine_offsets[:, 2]) <= tolerance_yaw_rad + 1e-9))
    fine_possible = fine_inner & possible_base_poses(
        scorer, x + fine_offsets[:, 0], y + fine_offsets[:, 1])
    fine_scores = np.full(fine_offsets.shape[0], -np.inf, dtype=np.float64)
    fine_scores[fine_possible], _ = scorer.score(
        x + fine_offsets[fine_possible, 0], y + fine_offsets[fine_possible, 1],
        yaw + fine_offsets[fine_possible, 2], endpoints, ray_points)
    # Die Mitte der Feinsuche ist die gewaehlte Innenlage selbst.
    index = choose(fine_scores, fine_offsets, fine_possible)
    return (
        x + float(fine_offsets[index, 0]), y + float(fine_offsets[index, 1]),
        normalize_angle(yaw + float(fine_offsets[index, 2])))


def best_pose_in_window(scorer: MapScorer, pose: Pose2D, endpoints: np.ndarray,
                        ray_points: np.ndarray, *, tolerance_m: float,
                        tolerance_yaw_rad: float
                        ) -> Tuple[Pose2D, bool, Optional[float]]:
    """(beste Innenlage nach Feinsuche, am Rand ja/nein, Rand minus Innen).

    Nur Lagen, an denen Amadeus stehen kann (in der Karte, nicht belegt).
    Am Rand heisst: die beste Randlage wertet um mehr als EDGE_MARGIN besser
    als die beste Innenlage. Bei Gleichstand gewinnt innen; die Reihenfolge
    der Aufzaehlung entscheidet nichts.
    """
    pose = _finite_pose(pose)
    endpoints = _points(endpoints, 'Endpunkte')
    ray_points = _points(ray_points, 'Strahlwege')
    offsets, inner, possible, scores = _window(
        scorer, pose, endpoints, ray_points, tolerance_m, tolerance_yaw_rad)
    inner_best = float(np.max(scores[inner & possible]))
    edge_possible = ~inner & possible
    if np.any(edge_possible):
        edge_margin = float(np.max(scores[edge_possible])) - inner_best
    else:
        edge_margin = None
    at_edge = edge_margin is not None and edge_margin > EDGE_MARGIN
    best = _refined(
        scorer, pose, offsets[_closest_best(scores, offsets, inner & possible)],
        _closest_best, endpoints, ray_points, tolerance_m, tolerance_yaw_rad)
    return best, bool(at_edge), edge_margin


def _closest_good(scores, offsets, candidates):
    """Index der naechsten Lage, die fast so gut wertet wie die beste."""
    indices = np.flatnonzero(candidates)
    good = indices[scores[indices] >= np.max(scores[indices]) - NEAREST_MARGIN]
    way = np.hypot(offsets[good, 0], offsets[good, 1]) + (
        NEAREST_YAW_M_PER_RAD * np.abs(offsets[good, 2]))
    return int(good[int(np.argmin(way))])


def nearest_good_pose(scorer: MapScorer, pose: Pose2D, laser_points: np.ndarray,
                      *, laser_translation_x: float, laser_translation_y: float,
                      laser_yaw_rad: float, tolerance_m: float,
                      tolerance_yaw_rad: float) -> Pose2D:
    """Kleinstes Nachruecken, mit dem der Scan (fast) am besten passt.

    Entlang eines Flurs oder einer glatten Wand passen viele Lagen gleich
    gut; die beste ist dort Zufall. Verschoben wird deshalb nur, was der Scan
    wirklich unterscheidet. Gemessen (540 Faelle, acht erfundene Grundrisse
    und die Laborkarte): Fehler im Mittel 18 cm vorher, 4 cm danach; nie mehr als
    5 cm schlechter als vorher, mit der besten Lage in 4 Faellen.
    """
    pose = _finite_pose(pose)
    points = _points(laser_points, 'Laserpunkte')
    laser = (
        float(laser_translation_x), float(laser_translation_y),
        float(laser_yaw_rad))
    endpoints = transform_points(select_evenly(points, REFINE_RAYS), *laser)
    ray_points = build_ray_samples(points, *laser, RAY_PATH_BEAMS)
    offsets, inner, possible, scores = _window(
        scorer, pose, endpoints, ray_points, tolerance_m, tolerance_yaw_rad)
    return _refined(
        scorer, pose, offsets[_closest_good(scores, offsets, inner & possible)],
        _closest_good, endpoints, ray_points, tolerance_m, tolerance_yaw_rad)


def majority_supports(hits: int, contradicting: int, rays: int) -> bool:
    """Mehr Strahlen stuetzen, als insgesamt als verdeckt entschuldigt werden."""
    return hits >= rays - hits - contradicting


@dataclass(frozen=True)
class _Stage:
    passed: bool
    reason: str
    hits: int
    occluded: int
    contradicting: int
    supported_ratio: Optional[float]
    informative_points: float
    score: Optional[float]


def _stage(scorer, best, endpoints, laser, valid, rays, limits, *,
           excluded=0) -> _Stage:
    """Grenzen des Starts an der besten Innenlage, Strahlen mit Aussage."""
    minimum_score, minimum_ratio, minimum_points = limits
    classes = classify_rays(scorer, best, endpoints, *laser)
    hits = int(np.sum(classes == HIT))
    contradicting = int(np.sum(classes == CONTRADICTING))
    occluded = rays - hits - contradicting
    informative = (hits + contradicting) * valid / rays
    ratio = hits / (hits + contradicting) if hits + contradicting else None
    common = dict(hits=hits, occluded=occluded, contradicting=contradicting,
                  supported_ratio=ratio, informative_points=informative)
    if informative < minimum_points:
        return _Stage(False, (
            f'Nur {informative:.0f} Punkte mit Aussage; mindestens '
            f'{minimum_points} erforderlich'), score=None, **common)
    if ratio < minimum_ratio:
        return _Stage(False, (
            f'Wandtrefferquote {ratio:.3f} < {minimum_ratio:.3f}'),
            score=None, **common)
    informative_endpoints = endpoints[classes != OCCLUDED]
    score, _ = _score(
        scorer, best, informative_endpoints,
        ray_samples_from_endpoints(informative_endpoints, *laser))
    if score < minimum_score:
        return _Stage(False, (
            f'Gesamtscore {score:.3f} < {minimum_score:.3f}'),
            score=score, **common)
    return _Stage(True, '', score=score, **common)


def check_pose(scorer: MapScorer, pose: Pose2D, laser_points: np.ndarray, *,
               laser_translation_x: float, laser_translation_y: float,
               laser_yaw_rad: float, minimum_score: float,
               minimum_endpoint_ratio: float, minimum_scan_points: int,
               tolerance_m: float, tolerance_yaw_rad: float) -> PoseCheck:
    """Urteil ueber eine Lage; ungueltige Eingaben werfen ValueError."""
    pose = _finite_pose(pose)
    points = _points(laser_points, 'Laserpunkte')
    laser = (float(laser_translation_x), float(laser_translation_y))
    if not all(math.isfinite(value) for value in (*laser, float(laser_yaw_rad))):
        raise ValueError('Laserlage muss endlich sein')
    minimum_score = _ratio(minimum_score, 'minimum_score')
    minimum_endpoint_ratio = _ratio(minimum_endpoint_ratio, 'minimum_endpoint_ratio')
    if (isinstance(minimum_scan_points, bool)
            or not isinstance(minimum_scan_points, (int, np.integer))
            or minimum_scan_points < 1):
        raise ValueError('minimum_scan_points muss eine ganze Zahl >= 1 sein')
    minimum_scan_points = int(minimum_scan_points)
    tolerance_m = _positive(tolerance_m, 'Positionstoleranz')
    tolerance_yaw_rad = _positive(tolerance_yaw_rad, 'Winkeltoleranz')
    limits = (minimum_score, minimum_endpoint_ratio, minimum_scan_points)
    valid = int(points.shape[0])

    def result(verdict, path, reason, **fields):
        values = dict(
            verdict=verdict, path=path, reason=reason, valid_scan_points=valid,
            rays=0, score_at_pose=None, endpoint_ratio_at_pose=None,
            score_best=None, hits=0, occluded=0, contradicting=0,
            supported_ratio=None, informative_points=0.0, best=None,
            offset_m=0.0, offset_yaw_rad=0.0, at_window_edge=False,
            edge_margin=None)
        values.update(fields)
        return PoseCheck(**values)

    # Zuerst die Lage selbst: Dafuer braucht es keinen Scan (Entscheidung
    # 3.12 c). Sonst hiesse eine Lage in der Wand bei verdeckter Sicht nur
    # "nicht pruefbar", und Stufe b suchte nie neu (Befund 5 der
    # Gegenpruefung).
    _, _, inside = scorer.world_to_grid_arrays(
        np.asarray([pose[0]]), np.asarray([pose[1]]))
    if not inside[0]:
        return result('refuted', 'none', 'Lage liegt ausserhalb der Karte')
    if not possible_base_poses(scorer, [pose[0]], [pose[1]])[0]:
        return result('refuted', 'none', (
            'Lage liegt in einer belegten Kartenzelle; dort kann Amadeus '
            'nicht stehen'))
    if valid < minimum_scan_points:
        return result('occluded', 'none', (
            f'Nur {valid} gueltige Scanpunkte; mindestens '
            f'{minimum_scan_points} erforderlich'))

    endpoints = transform_points(
        select_evenly(points, REFINE_RAYS), laser[0], laser[1],
        float(laser_yaw_rad))
    ray_points = build_ray_samples(
        points, laser[0], laser[1], float(laser_yaw_rad), RAY_PATH_BEAMS)
    rays = int(endpoints.shape[0])
    score_at_pose, ratio_at_pose = _score(scorer, pose, endpoints, ray_points)
    classes_at_pose = classify_rays(scorer, pose, endpoints, *laser)
    at_pose = dict(
        rays=rays, score_at_pose=score_at_pose,
        endpoint_ratio_at_pose=ratio_at_pose)

    def counts(classes):
        hits = int(np.sum(classes == HIT))
        contradicting = int(np.sum(classes == CONTRADICTING))
        return dict(
            hits=hits, occluded=rays - hits - contradicting,
            contradicting=contradicting,
            supported_ratio=(
                hits / (hits + contradicting) if hits + contradicting else None),
            informative_points=(hits + contradicting) * valid / rays)

    def window_fields(best, at_edge, edge_margin):
        return dict(
            best=best, at_window_edge=at_edge, edge_margin=edge_margin,
            offset_m=math.hypot(best[0] - pose[0], best[1] - pose[1]),
            offset_yaw_rad=abs(normalize_angle(best[2] - pose[2])))

    def stage_fields(stage):
        return dict(
            hits=stage.hits, occluded=stage.occluded,
            contradicting=stage.contradicting,
            supported_ratio=stage.supported_ratio,
            informative_points=stage.informative_points,
            score_best=stage.score)

    # 1. Direkt: beide Grenzen des Starts woertlich, alle Strahlen.
    if score_at_pose >= minimum_score and ratio_at_pose >= minimum_endpoint_ratio:
        return result('confirmed', 'direct', '', best=pose,
                      **at_pose, **counts(classes_at_pose))

    # 2. Fenster mit allen Strahlen.
    best, at_edge, edge_margin = best_pose_in_window(
        scorer, pose, endpoints, ray_points, tolerance_m=tolerance_m,
        tolerance_yaw_rad=tolerance_yaw_rad)
    last = dict(**counts(classes_at_pose), **window_fields(best, at_edge, edge_margin))
    if not at_edge:
        stage = _stage(scorer, best, endpoints, laser, valid, rays, limits)
        last.update(stage_fields(stage))
        if stage.passed:
            return result('confirmed', 'window', '', **at_pose, **last)

    # 3. Gestuetzt: die an der Lage verdeckten Strahlen nehmen nicht teil.
    visible = endpoints[classes_at_pose != OCCLUDED]
    if visible.shape[0] * valid / rays < minimum_scan_points:
        return result('occluded', 'none', (
            f'Sicht verdeckt: nur {visible.shape[0] * valid / rays:.0f} Punkte '
            f'mit Aussage; mindestens {minimum_scan_points} erforderlich'),
            **at_pose, **last)
    visible_rays = ray_samples_from_endpoints(visible, *laser)
    best, at_edge, edge_margin = best_pose_in_window(
        scorer, pose, visible, visible_rays, tolerance_m=tolerance_m,
        tolerance_yaw_rad=tolerance_yaw_rad)
    last.update(window_fields(best, at_edge, edge_margin))
    if at_edge:
        return result('refuted', 'none', (
            'Scan passt jenseits der Toleranz des Starts besser'),
            **at_pose, **last)
    stage = _stage(scorer, best, visible, laser, valid, rays, limits)
    last.update(stage_fields(stage))
    if stage.passed and majority_supports(stage.hits, stage.contradicting, rays):
        return result('supported', 'supported', (
            'Sichtbare Waende stuetzen die Lage; etwas Neues verdeckt den Rest'),
            **at_pose, **last)
    if stage.passed:
        # Die sichtbaren Strahlen bestehen alle Grenzen des Starts, nur
        # verdeckt ist mehr, als sie stuetzen (etwa Menschen dicht um
        # Amadeus). Nichts davon spricht gegen die Lage: nicht pruefbar, kein
        # Verlust (Entscheidung 3.12 a). Widerlegt bleibt nur, was jenseits
        # der Toleranz besser passt oder die Grenzen verfehlt.
        return result('occluded', 'none', (
            f'Sicht verdeckt: nur {stage.hits} Treffer gegen '
            f'{stage.occluded} verdeckte Strahlen'), **at_pose, **last)
    if stage.informative_points < minimum_scan_points:
        return result('occluded', 'none', 'Sicht verdeckt: ' + stage.reason,
                      **at_pose, **last)
    return result('refuted', 'none', stage.reason, **at_pose, **last)


def compose(a: Pose2D, b: Pose2D) -> Pose2D:
    """Verknuepfung zweier ebener Lagen: erst a, dann b in a."""
    ax, ay, ayaw = _finite_pose(a, 'erste Lage')
    bx, by, byaw = _finite_pose(b, 'zweite Lage')
    cosine, sine = math.cos(ayaw), math.sin(ayaw)
    return (
        ax + cosine * bx - sine * by,
        ay + sine * bx + cosine * by,
        normalize_angle(ayaw + byaw))


def pose_basis_agrees(map_to_odom: Pose2D, odom_to_base_at_pose_stamp: Pose2D,
                      amcl_pose: Pose2D, *, tolerance_m: float = 0.01,
                      tolerance_yaw_rad: float = math.radians(0.5)) -> bool:
    """Gehoert map->odom zu dieser AMCL-Pose (Rechengenauigkeit, keine Guete)?"""
    tolerance_m = _positive(tolerance_m, 'Positionstoleranz')
    tolerance_yaw_rad = _positive(tolerance_yaw_rad, 'Winkeltoleranz')
    try:
        composed = compose(map_to_odom, odom_to_base_at_pose_stamp)
        amcl = _finite_pose(amcl_pose, 'AMCL-Pose')
    except ValueError:
        return False
    return (
        math.hypot(composed[0] - amcl[0], composed[1] - amcl[1]) <= tolerance_m
        and abs(normalize_angle(composed[2] - amcl[2])) <= tolerance_yaw_rad)

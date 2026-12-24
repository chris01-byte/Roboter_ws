"""ROS-unabhaengiger globaler LiDAR/Karten-Abgleich.

Die Suche bewertet sowohl die Naehe der Scan-Endpunkte zu Kartenwaenden als
auch den freien Strahlweg. Sie veraendert keinerlei Roboterzustand.

Rechenweg (KONZEPT 10.42): Alle Lagen der Grob- und der Feinsuche liegen je
Blickrichtung um ganze Kartenzellen auseinander. Der Zellversatz jedes
Strahls wird deshalb je Blickrichtung nur einmal gerechnet und dann fuer alle
Lagen in einer Tabelle nachgeschlagen (``_LatticeScorer``). Wertung, Grenzen
und Ergebnisse sind die von ``MapScorer.score``; ein Test vergleicht beide.
"""

from dataclasses import dataclass
import math
from typing import Tuple

import numpy as np
from scipy.ndimage import distance_transform_edt


# Derselbe konservative Radius wie in beiden realen Nav2-Costmaps. Eine gute
# Scan-Uebereinstimmung darf nie eine Pose freigeben, an die der Roboter laut
# Navigationsgeometrie nicht passt.
ROBOT_CLEARANCE_M = 0.40
# Genauer als der Kreis (nur auf Verlangen, ``contour``): der Umriss von
# Amadeus in der jeweiligen Blickrichtung (footprint in nav2_params_real.yaml:
# hinten, vorn, halbe Breite in base_link). Der Kreis schliesst je nach
# Grundriss 10 bis 48 % der Lagen aus, an denen Amadeus stehen kann: jeden
# Platz naeher als 0,40 m an einer Wand und jede enge Tuer. Dort war die
# richtige Lage selbst nie unter den Treffern (KONZEPT 10.42).
ROBOT_CONTOUR_M = (-0.11, 0.31, 0.23)
# So viel darf der Umriss an belegte oder unbekannte Zellen heranreichen:
# gut eine Kartenzelle (Dicke der Waende, Raster der Feinsuche).
CONTOUR_SLACK_M = 0.04
ENDPOINT_SIGMA_M = 0.14
COARSE_CELL_STEP = 4
COARSE_YAW_STEP_DEG = 5
COARSE_RAYS = 240
REFINE_RAYS = 720
# Strahlen, deren Weg gewertet wird (je vier Stuetzpunkte, build_ray_samples).
COARSE_PATH_RAYS = 48
REFINE_PATH_RAYS = 120
REFINE_POSITION_M = 0.18
REFINE_YAW_DEG = 7
DISTINCT_POSITION_M = 0.45
DISTINCT_YAW_DEG = 25.0


@dataclass(frozen=True)
class ScanCandidate:
    x_m: float
    y_m: float
    yaw_rad: float
    score: float
    endpoint_within_0_15_m_ratio: float


@dataclass(frozen=True)
class SearchResult:
    candidates: Tuple[ScanCandidate, ...]
    valid_scan_points: int

    @property
    def best(self) -> ScanCandidate:
        if not self.candidates:
            raise ValueError('Suchergebnis enthaelt keine Kandidaten')
        return self.candidates[0]

    @property
    def score_ratio(self) -> float:
        if len(self.candidates) < 2:
            return 0.0
        return self.candidates[0].score / max(self.candidates[1].score, 1e-9)


def select_evenly(points: np.ndarray, maximum: int) -> np.ndarray:
    if points.shape[0] <= maximum:
        return points
    indices = np.linspace(0, points.shape[0] - 1, maximum, dtype=np.int64)
    return points[indices]


def transform_points(
        points: np.ndarray, translation_x: float, translation_y: float,
        yaw_rad: float) -> np.ndarray:
    cosine, sine = math.cos(yaw_rad), math.sin(yaw_rad)
    x = translation_x + cosine * points[:, 0] - sine * points[:, 1]
    y = translation_y + sine * points[:, 0] + cosine * points[:, 1]
    return np.column_stack((x, y))


class MapScorer:
    """Vorberechnete Distanzfelder und vektorisierte Posenbewertung."""

    def __init__(
            self, grid: np.ndarray, resolution: float, origin_x: float,
            origin_y: float, origin_yaw: float = 0.0):
        array = np.asarray(grid, dtype=np.int16)
        if array.ndim != 2 or array.size == 0:
            raise ValueError('Karte muss ein nichtleeres zweidimensionales Feld sein')
        if not math.isfinite(resolution) or resolution <= 0.0:
            raise ValueError('Kartenaufloesung muss endlich und positiv sein')
        if not all(math.isfinite(value) for value in (
                origin_x, origin_y, origin_yaw)):
            raise ValueError('Kartenursprung muss endlich sein')
        self.grid = array
        self.height, self.width = array.shape
        self.resolution = float(resolution)
        self.occupied = self.grid >= 65
        if not np.any(self.occupied):
            raise ValueError('Karte enthaelt keine belegten Zellen')
        self.wall_distance = distance_transform_edt(
            ~self.occupied) * self.resolution
        traversable = self.grid == 0
        self.clearance = distance_transform_edt(traversable) * self.resolution
        self.origin_x = float(origin_x)
        self.origin_y = float(origin_y)
        self.origin_yaw = float(origin_yaw)
        self.origin_cos = math.cos(self.origin_yaw)
        self.origin_sin = math.sin(self.origin_yaw)
        self._lattice = None

    def grid_centers_to_world(self, rows, columns):
        local_x = (columns + 0.5) * self.resolution
        local_y = (rows + 0.5) * self.resolution
        x = (self.origin_x + self.origin_cos * local_x
             - self.origin_sin * local_y)
        y = (self.origin_y + self.origin_sin * local_x
             + self.origin_cos * local_y)
        return x, y

    def world_to_grid_arrays(self, x, y):
        delta_x = x - self.origin_x
        delta_y = y - self.origin_y
        local_x = self.origin_cos * delta_x + self.origin_sin * delta_y
        local_y = -self.origin_sin * delta_x + self.origin_cos * delta_y
        columns = np.floor(local_x / self.resolution).astype(np.int32)
        rows = np.floor(local_y / self.resolution).astype(np.int32)
        inside = (
            (columns >= 0) & (columns < self.width)
            & (rows >= 0) & (rows < self.height))
        return rows, columns, inside

    def lattice(self, reach_m: float) -> '_LatticeScorer':
        """Tabellen fuer Lagen auf dem Kartenraster, je Karte einmal gebaut."""
        if self._lattice is None or self._lattice.reach_m < reach_m:
            self._lattice = _LatticeScorer(self, reach_m)
        return self._lattice

    def candidate_cells(self, contour=None):
        """(Zeilen, Spalten) der Grobsuche: jede vierte zulaessige Zelle.

        Mit ``contour`` jede vierte freie Zelle; ob der Umriss dort Platz hat,
        haengt von der Blickrichtung ab und entscheidet sich bei der Wertung.
        """
        valid = self.grid == 0
        if contour is None:
            valid &= self.clearance >= ROBOT_CLEARANCE_M
        rows, columns = np.nonzero(valid)
        coarse = (
            (rows % COARSE_CELL_STEP == COARSE_CELL_STEP // 2)
            & (columns % COARSE_CELL_STEP == COARSE_CELL_STEP // 2))
        return rows[coarse], columns[coarse]

    def candidate_positions(self):
        return self.grid_centers_to_world(*self.candidate_cells())

    def valid_base_poses(self, x, y):
        rows, columns, inside = self.world_to_grid_arrays(x, y)
        valid = np.zeros_like(inside, dtype=bool)
        valid[inside] = (
            (self.grid[rows[inside], columns[inside]] == 0)
            & (self.clearance[rows[inside], columns[inside]]
               >= ROBOT_CLEARANCE_M))
        return valid

    def contour_free(self, pose, points: np.ndarray) -> bool:
        """Liegen alle Punkte des Umrisses (in base_link) in freien Zellen?"""
        x, y = transform_points(points, *pose).T
        rows, columns, inside = self.world_to_grid_arrays(x, y)
        return bool(
            np.all(inside) and np.all(self.grid[rows, columns] == 0))

    def score(
            self, pose_x: np.ndarray, pose_y: np.ndarray,
            pose_yaw: np.ndarray, endpoint_points: np.ndarray,
            ray_points: np.ndarray, chunk_size: int = 256):
        scores = np.full(pose_x.shape[0], -1.0, dtype=np.float64)
        endpoint_ratios = np.zeros(pose_x.shape[0], dtype=np.float64)
        threshold = math.exp(-0.5 * (0.15 / ENDPOINT_SIGMA_M) ** 2)
        for start in range(0, pose_x.shape[0], chunk_size):
            stop = min(start + chunk_size, pose_x.shape[0])
            x = pose_x[start:stop, None]
            y = pose_y[start:stop, None]
            cosine = np.cos(pose_yaw[start:stop])[:, None]
            sine = np.sin(pose_yaw[start:stop])[:, None]

            end_x = (
                x + cosine * endpoint_points[:, 0]
                - sine * endpoint_points[:, 1])
            end_y = (
                y + sine * endpoint_points[:, 0]
                + cosine * endpoint_points[:, 1])
            rows, columns, inside = self.world_to_grid_arrays(end_x, end_y)
            likelihood = np.zeros_like(end_x)
            likelihood[inside] = np.exp(
                -0.5 * (
                    self.wall_distance[rows[inside], columns[inside]]
                    / ENDPOINT_SIGMA_M) ** 2)
            endpoint_score = np.mean(likelihood, axis=1)
            endpoint_ratios[start:stop] = np.mean(
                likelihood >= threshold, axis=1)

            ray_x = (
                x + cosine * ray_points[:, 0]
                - sine * ray_points[:, 1])
            ray_y = (
                y + sine * ray_points[:, 0]
                + cosine * ray_points[:, 1])
            ray_rows, ray_columns, ray_inside = self.world_to_grid_arrays(
                ray_x, ray_y)
            sampled_values = np.full(ray_x.shape, 100, dtype=np.int16)
            sampled_values[ray_inside] = self.grid[
                ray_rows[ray_inside], ray_columns[ray_inside]]
            free_score = np.zeros_like(ray_x)
            free_score[sampled_values == 0] = 1.0
            free_score[sampled_values < 0] = 0.35
            scores[start:stop] = (
                0.78 * endpoint_score + 0.22 * np.mean(free_score, axis=1))
        return scores, endpoint_ratios


def build_ray_samples(
        laser_points: np.ndarray, laser_translation_x: float,
        laser_translation_y: float, laser_yaw_rad: float,
        maximum_beams: int) -> np.ndarray:
    selected = select_evenly(laser_points, maximum_beams)
    fractions = np.asarray((0.2, 0.4, 0.6, 0.8), dtype=np.float64)
    sampled = (selected[:, None, :] * fractions[None, :, None]).reshape(-1, 2)
    return transform_points(
        sampled, laser_translation_x, laser_translation_y, laser_yaw_rad)


def angular_difference(first: float, second: float) -> float:
    return abs(math.atan2(math.sin(first - second), math.cos(first - second)))


def scan_candidates_consistent(
        first: ScanCandidate, second: ScanCandidate, *,
        maximum_position_error_m: float,
        maximum_yaw_error_rad: float) -> bool:
    """Prueft, ob zwei unabhaengige Vollscans dieselbe Pose liefern."""
    limits = (maximum_position_error_m, maximum_yaw_error_rad)
    if not all(math.isfinite(value) and value > 0.0 for value in limits):
        raise ValueError('Konsensgrenzen muessen endlich und positiv sein')
    values = (
        first.x_m, first.y_m, first.yaw_rad,
        second.x_m, second.y_m, second.yaw_rad)
    if not all(math.isfinite(value) for value in values):
        return False
    return (
        math.hypot(first.x_m - second.x_m, first.y_m - second.y_m)
        <= maximum_position_error_m
        and angular_difference(first.yaw_rad, second.yaw_rad)
        <= maximum_yaw_error_rad)


def _distinct_best(pose_x, pose_y, pose_yaw, scores, count):
    selected = []
    for index in np.argsort(scores)[::-1]:
        if scores[index] < 0.0:
            continue
        candidate = (
            float(pose_x[index]), float(pose_y[index]),
            float(pose_yaw[index]), float(scores[index]), int(index))
        if all(
            math.hypot(candidate[0] - previous[0],
                       candidate[1] - previous[1]) >= DISTINCT_POSITION_M
            or angular_difference(candidate[2], previous[2])
            >= math.radians(DISTINCT_YAW_DEG)
            for previous in selected
        ):
            selected.append(candidate)
            if len(selected) >= count:
                break
    return selected


class _LatticeScorer:
    """Wertung wie ``MapScorer.score`` fuer Lagen auf dem Kartenraster.

    Lagen sind ``(Spalte + Bruch, Zeile + Bruch)`` in Zellen; der Bruch ist
    fuer alle Lagen eines Aufrufs gleich. Dann verschiebt sich jeder Punkt
    der Wolke je Blickrichtung um eine feste Zahl ganzer Zellen. Der Rand der
    Tabellen ist breiter als der weiteste Punkt (``reach_m`` ab einer Zelle
    der Karte): Ausserhalb der Karte zaehlt ein Endpunkt null und ein
    Strahlweg als belegt, wie in ``score``.
    """

    def __init__(self, scorer: MapScorer, reach_m: float):
        self.scorer = scorer
        self.reach_m = float(reach_m)
        self.pad = int(math.ceil(reach_m / scorer.resolution)) + 2
        self.stride = scorer.width + 2 * self.pad
        likelihood = np.exp(
            -0.5 * (scorer.wall_distance / ENDPOINT_SIGMA_M) ** 2)
        threshold = math.exp(-0.5 * (0.15 / ENDPOINT_SIGMA_M) ** 2)
        free = np.zeros(scorer.grid.shape, dtype=np.float64)
        free[scorer.grid == 0] = 1.0
        free[scorer.grid < 0] = 0.35
        self.likelihood = self._padded(likelihood)
        self.hit = self._padded((likelihood >= threshold).astype(np.float64))
        self.free = self._padded(free)

    def _padded(self, values):
        table = np.zeros(
            (self.scorer.height + 2 * self.pad, self.stride), dtype=np.float64)
        table[
            self.pad:self.pad + self.scorer.height,
            self.pad:self.pad + self.scorer.width] = values
        return table.ravel()

    def _offsets(self, points, fraction, yaw):
        cosine = math.cos(yaw) / self.scorer.resolution
        sine = math.sin(yaw) / self.scorer.resolution
        columns = np.floor(
            fraction + cosine * points[:, 0] - sine * points[:, 1])
        rows = np.floor(
            fraction + sine * points[:, 0] + cosine * points[:, 1])
        return rows.astype(np.int64) * self.stride + columns.astype(np.int64)

    def score(self, rows, columns, fraction, yaws, endpoint_points,
              ray_points, *, ratios: bool, contour_points=None):
        """(Wertungen, Quoten oder None) als Felder ``[Lage, Blickrichtung]``.

        ``contour_points``: Punkte des Umrisses in base_link. Liegt einer in
        einer nicht freien Zelle, steht Amadeus dort nicht: Wertung -1.
        """
        base = (
            (np.asarray(rows, dtype=np.int64) + self.pad) * self.stride
            + np.asarray(columns, dtype=np.int64) + self.pad)[:, None]
        scores = np.full((base.size, yaws.size), -1.0, dtype=np.float64)
        endpoint_ratios = np.zeros_like(scores) if ratios else None
        chosen, here = slice(None), base
        for index, yaw in enumerate(yaws - self.scorer.origin_yaw):
            if contour_points is not None:
                cells = base + self._offsets(
                    contour_points, fraction, yaw)[None, :]
                chosen = np.min(self.free[cells], axis=1) >= 1.0
                here = base[chosen]
                if here.size == 0:
                    continue
            cells = here + self._offsets(endpoint_points, fraction, yaw)[None, :]
            values = 0.78 * np.mean(self.likelihood[cells], axis=1)
            if ratios:
                endpoint_ratios[chosen, index] = np.mean(
                    self.hit[cells], axis=1)
            cells = here + self._offsets(ray_points, fraction, yaw)[None, :]
            scores[chosen, index] = values + 0.22 * np.mean(
                self.free[cells], axis=1)
        return scores, endpoint_ratios

    def score_places(self, columns, rows, place_column, place_row, yaws,
                     endpoint_points, ray_points):
        """Wertungen ``[Ort, Blickrichtung]`` fuer Orte neben dem Raster.

        ``columns`` und ``rows`` sind die vorkommenden Spalten und Zeilen in
        Zellen mit Bruch; Ort ``i`` steht bei ``columns[place_column[i]]``,
        ``rows[place_row[i]]``. Je Spalte und je Zeile zaehlt so eine
        Rechnung statt einer je Ort; die Schrittweite ist frei. Nur Karten
        mit ungedrehtem Ursprung.
        """
        scores = np.zeros((len(place_column), yaws.size), dtype=np.float64)
        for index, yaw in enumerate(yaws):
            cosine = math.cos(yaw) / self.scorer.resolution
            sine = math.sin(yaw) / self.scorer.resolution
            for points, table, weight in (
                    (endpoint_points, self.likelihood, 0.78),
                    (ray_points, self.free, 0.22)):
                column = np.floor(
                    columns[:, None] + cosine * points[:, 0]
                    - sine * points[:, 1]).astype(np.int64) + self.pad
                row = np.floor(
                    rows[:, None] + sine * points[:, 0]
                    + cosine * points[:, 1]).astype(np.int64) + self.pad
                cells = (row * self.stride)[place_row] + column[place_column]
                scores[:, index] += weight * np.mean(table[cells], axis=1)
        return scores


@dataclass(frozen=True)
class ScanCloud:
    """Endpunkte und Strahlwege einer Suche, in base_link.

    ``coarse_*`` fuer die Grobsuche, ``refine_*`` fuer die Feinsuche.
    """
    coarse_endpoints: np.ndarray
    coarse_rays: np.ndarray
    refine_endpoints: np.ndarray
    refine_rays: np.ndarray
    valid_scan_points: int


def checked_laser_points(laser_points) -> np.ndarray:
    points = np.asarray(laser_points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1:] != (2,):
        raise ValueError('Laserpunkte muessen die Form (n, 2) haben')
    if points.shape[0] < 50 or not np.all(np.isfinite(points)):
        raise ValueError('Zu wenige oder ungueltige Laserpunkte')
    return points


def scan_cloud(
        laser_points: np.ndarray, *, laser_translation_x: float,
        laser_translation_y: float, laser_yaw_rad: float,
        share: int = 1) -> ScanCloud:
    """Wolke eines Scans; ``share``: Zahl der Scans, die sich die Strahlen teilen."""
    points = checked_laser_points(laser_points)
    laser = (laser_translation_x, laser_translation_y, laser_yaw_rad)
    return ScanCloud(
        coarse_endpoints=transform_points(
            select_evenly(points, COARSE_RAYS // share), *laser),
        coarse_rays=build_ray_samples(points, *laser, COARSE_PATH_RAYS // share),
        refine_endpoints=transform_points(
            select_evenly(points, REFINE_RAYS // share), *laser),
        refine_rays=build_ray_samples(points, *laser, REFINE_PATH_RAYS // share),
        valid_scan_points=int(points.shape[0]))


def contour_points(contour, slack_m: float, spacing_m: float) -> np.ndarray:
    """Punkte, die den um ``slack_m`` verkleinerten Umriss lueckenlos fuellen.

    ``contour``: hinten, vorn, halbe Breite in base_link [m]. Der Abstand der
    Punkte ist hoechstens ``spacing_m``, damit auch ein Stuhlbein auffaellt.
    """
    rear, front, half_width = (float(value) for value in contour)
    if not all(math.isfinite(value) for value in (
            rear, front, half_width, slack_m, spacing_m)):
        raise ValueError('Umriss muss endlich sein')
    rear, front, half_width = (
        rear + slack_m, front - slack_m, half_width - slack_m)
    if rear >= front or half_width <= 0.0 or spacing_m <= 0.0:
        raise ValueError('Umriss ist zu klein')
    x, y = np.meshgrid(
        np.linspace(rear, front, int(math.ceil((front - rear) / spacing_m)) + 1),
        np.linspace(-half_width, half_width,
                    int(math.ceil(2.0 * half_width / spacing_m)) + 1))
    return np.column_stack((x.ravel(), y.ravel()))


def search_cloud(scorer: MapScorer, cloud: ScanCloud,
                 contour=None) -> SearchResult:
    """Sucht hierarchisch freie Kartenpositionen und alle Blickrichtungen.

    Ohne ``contour`` gelten nur Orte mit ROBOT_CLEARANCE_M Freiraum ringsum,
    mit ``contour`` (hinten, vorn, halbe Breite) jeder Ort, an dem der Umriss
    in dieser Blickrichtung Platz hat.
    """
    clouds = (
        cloud.coarse_endpoints, cloud.coarse_rays,
        cloud.refine_endpoints, cloud.refine_rays)
    lattice = scorer.lattice(REFINE_POSITION_M + max(
        float(np.max(np.hypot(points[:, 0], points[:, 1])))
        for points in clouds))
    admissible = scorer.grid == 0
    coarse_contour = fine_contour = None
    if contour is None:
        admissible = admissible & (scorer.clearance >= ROBOT_CLEARANCE_M)
    else:
        # Der Ort der Grobsuche liegt bis zu einer halben Schrittweite neben
        # dem richtigen: Dort darf der Umriss um so viel weiter heranreichen.
        coarse_contour = contour_points(
            contour, CONTOUR_SLACK_M
            + 0.5 * COARSE_CELL_STEP * scorer.resolution, scorer.resolution)
        fine_contour = contour_points(
            contour, CONTOUR_SLACK_M, scorer.resolution)
    rows, columns = scorer.candidate_cells(contour)
    if rows.size == 0:
        raise RuntimeError('Karte enthaelt keine Position mit Roboterfreiraum')
    positions_x, positions_y = scorer.grid_centers_to_world(rows, columns)
    yaws = np.radians(np.arange(-180, 180, COARSE_YAW_STEP_DEG))
    coarse_scores, _ = lattice.score(
        rows, columns, 0.5, yaws, cloud.coarse_endpoints, cloud.coarse_rays,
        ratios=False, contour_points=coarse_contour)
    seeds = _distinct_best(
        np.repeat(positions_x, yaws.size), np.repeat(positions_y, yaws.size),
        np.tile(yaws, positions_x.size), coarse_scores.ravel(), 12)
    if not seeds:
        raise RuntimeError('Keine zulaessige grobe Scan-Hypothese gefunden')

    # Versatz der Feinsuche entlang der Kartenachsen, ab der Zellmitte des
    # groben Treffers: ganze Zellen plus ein Bruch, der fuer alle gleich ist.
    offsets = np.arange(
        -REFINE_POSITION_M, REFINE_POSITION_M + 0.001, scorer.resolution)
    fraction = 0.5 - REFINE_POSITION_M / scorer.resolution
    whole = math.floor(fraction)
    step_column, step_row = (
        values.ravel() for values in np.meshgrid(
            np.arange(offsets.size), np.arange(offsets.size), indexing='ij'))
    yaw_offsets = np.radians(np.arange(-REFINE_YAW_DEG, REFINE_YAW_DEG + 1))
    refined = []
    for seed_x, seed_y, seed_yaw, _, index in seeds:
        seed_row = rows[index // yaws.size] + step_row
        seed_column = columns[index // yaws.size] + step_column
        cell_row, cell_column = seed_row + whole, seed_column + whole
        valid = (
            (cell_row >= 0) & (cell_row < scorer.height)
            & (cell_column >= 0) & (cell_column < scorer.width))
        valid[valid] = admissible[cell_row[valid], cell_column[valid]]
        if not np.any(valid):
            continue
        seed_yaws = seed_yaw + yaw_offsets
        scores, ratios = lattice.score(
            seed_row[valid], seed_column[valid], fraction, seed_yaws,
            cloud.refine_endpoints, cloud.refine_rays, ratios=True,
            contour_points=fine_contour)
        local_x, local_y = offsets[step_column[valid]], offsets[step_row[valid]]
        refined.append((
            np.repeat(
                seed_x + scorer.origin_cos * local_x
                - scorer.origin_sin * local_y, yaw_offsets.size),
            np.repeat(
                seed_y + scorer.origin_sin * local_x
                + scorer.origin_cos * local_y, yaw_offsets.size),
            np.tile(seed_yaws, int(np.count_nonzero(valid))),
            scores.ravel(), ratios.ravel()))
    if not refined:
        raise RuntimeError('Keine zulaessige feine Scan-Hypothese gefunden')
    pose_x, pose_y, pose_yaw, refined_scores, endpoint_ratios = (
        np.concatenate(values) for values in zip(*refined))
    best = _distinct_best(pose_x, pose_y, pose_yaw, refined_scores, 8)
    candidates = tuple(
        ScanCandidate(
            x_m=x,
            y_m=y,
            yaw_rad=math.atan2(math.sin(yaw), math.cos(yaw)),
            score=score,
            endpoint_within_0_15_m_ratio=float(endpoint_ratios[index]))
        for x, y, yaw, score, index in best
    )
    if len(candidates) < 2:
        raise RuntimeError('Keine zwei unterscheidbaren Scan-Hypothesen gefunden')
    return SearchResult(
        candidates=candidates, valid_scan_points=cloud.valid_scan_points)


def search_global_pose(
        scorer: MapScorer, laser_points: np.ndarray, *,
        laser_translation_x: float, laser_translation_y: float,
        laser_yaw_rad: float, contour=None) -> SearchResult:
    """Suche mit einem Vollscan (Erststart und Wiederfinden)."""
    return search_cloud(scorer, scan_cloud(
        laser_points, laser_translation_x=laser_translation_x,
        laser_translation_y=laser_translation_y, laser_yaw_rad=laser_yaw_rad),
        contour)


def result_is_accepted(
        result: SearchResult, *, minimum_score: float,
        minimum_endpoint_ratio: float, minimum_score_ratio: float):
    """Fail-closed Qualitaetsgrenze fuer das globale Suchergebnis."""
    best = result.best
    reasons = []
    if best.score < minimum_score:
        reasons.append(
            f'Gesamtscore {best.score:.3f} < {minimum_score:.3f}')
    if best.endpoint_within_0_15_m_ratio < minimum_endpoint_ratio:
        reasons.append(
            'Wandtrefferquote '
            f'{best.endpoint_within_0_15_m_ratio:.3f} '
            f'< {minimum_endpoint_ratio:.3f}')
    if result.score_ratio < minimum_score_ratio:
        reasons.append(
            f'Bestenabstand {result.score_ratio:.3f} '
            f'< {minimum_score_ratio:.3f}')
    return not reasons, reasons

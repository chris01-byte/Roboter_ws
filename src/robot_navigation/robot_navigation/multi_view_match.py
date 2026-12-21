"""ROS-freie Standortsuche aus mehreren Ansichten (KONZEPT 10.42).

Anlass (K-6v): Von 21 Suchen im Stand waren nur 9 eindeutig, obwohl der beste
Treffer in 20 von 21 Faellen richtig lag. Es fehlt der Suche also nicht der
richtige Ort, sondern der Beleg, dass kein anderer Ort genauso gut passt.
Dieses Modul liefert zwei zusaetzliche Belege; es sendet nichts und bewegt
nichts:

1. **Mehrere Ansichten.** Amadeus dreht sich (und faehrt notfalls ein kurzes
   Stueck). Raeder und Kreisel sagen, wie die Ansichten zueinander liegen;
   gesucht wird die eine Lage, die alle zugleich erklaert. Der Vergleich der
   Kandidaten zaehlt dann nicht nur die Wertung, sondern die *Widersprueche*:
   Strahlen, die an diesem Ort durch eine kartierte Wand gehen muessten. Etwas
   Neues verkuerzt Strahlen, es verlaengert keinen; am richtigen Ort gibt es
   deshalb fast keine Widersprueche, an einem aehnlichen meist einige.
2. **Letzter bestaetigter Ort.** Ging der Standort waehrend des Betriebs
   verloren, sagen Raeder und Kreisel, wo Amadeus ungefaehr sein muss. Liegt
   der beste Treffer der *ganzen* Karte genau dort, stimmen zwei voneinander
   unabhaengige Quellen ueberein.

Gemessen am Rechner (acht erfundene Grundrisse und die Laborkarte, je 596
Faelle, Dinge verstellt, Laserrauschen 1,5 cm und 5 cm Welligkeit): Regel 1
fand nach zwei Vierteldrehungen 52 % statt 40 % (Laborkarte 82 % statt 41 % im
Stand) ohne falschen Treffer; auch wenn die Umgebung von Amadeus in der Karte
ganz fehlte, nahm sie keinen falschen Ort zusaetzlich zur bisherigen Regel an.
Mit nur einer Ansicht waere Regel 1 unsicher (bis zu 13 falsche von 200 in
diesem Extremfall); sie gilt deshalb erst ab zwei Ansichten mit einer Drehung.

Alle Groessen in Metern und Radiant.
"""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from robot_navigation.global_scan_matcher import (
    REFINE_PATH_RAYS,
    REFINE_RAYS,
    MapScorer,
    ScanCandidate,
    ScanCloud,
    SearchResult,
    angular_difference,
    build_ray_samples,
    checked_laser_points,
    scan_cloud,
    search_cloud,
    select_evenly,
    transform_points,
)
from robot_navigation.pose_check import (
    CONTRADICTING,
    HIT,
    OCCLUDED,
    Pose2D,
    best_pose_in_window,
    classify_rays,
    compose,
    normalize_angle,
)


# --- Ansichten ---------------------------------------------------------------
# Hoechstens so viele wie gemessen; bei mehr ersetzt die neueste die aelteste.
VIEWS_MAX = 4
# Aus (fast) derselben Lage sieht der Laser dasselbe Bild: Die neuere Ansicht
# ersetzt die aeltere.
SAME_VIEW_M = 0.10
SAME_VIEW_YAW_RAD = math.radians(15.0)
# Aelter oder weiter weg ist die Lage zueinander nicht mehr belegt (Kreisel
# und Raeder; Dinge und Menschen im Raum aendern sich).
VIEW_AGE_MAX_S = 180.0
VIEW_PATH_MAX_M = 2.0
# Erst eine Drehung zeigt die Seite, die der Mast vorher verdeckte.
VIEW_TURN_MIN_RAD = math.radians(60.0)

# --- Regel 1: Widersprueche ----------------------------------------------------
# Am Kandidaten darf jede Ansicht fuer sich noch etwas zurechtgerueckt werden:
# Fehler von Raedern und Kreisel zwischen den Ansichten, Raster der Feinsuche.
VIEW_FIT_M = 0.12
VIEW_FIT_YAW_RAD = math.radians(6.0)
# Bester Treffer: Anteil widersprechender Strahlen je Ansicht (richtige
# Treffer: Median 0, 95 % unter 0,033) und Anteil verdeckter Strahlen.
CONTRADICTION_MAX = 0.03
OCCLUDED_MAX = 0.15
# Jeder andere Kandidat muss um so viel mehr Widersprueche haben (aehnliche
# falsche Orte: Median 0,05).
RIVAL_MARGIN = 0.03
# Auch ein klarer Bestenabstand gilt bei mehreren Ansichten nur, wenn keine
# Ansicht deutlich widerspricht (nahm in der Messung 3 von 5 falschen weg,
# keinen richtigen).
CONTRADICTION_MAX_WITH_RATIO = 0.05

# --- Regel 2: letzter bestaetigter Ort -----------------------------------------
# Umkreis um den erwarteten Ort: groesster beobachteter Rutscher an einer
# Tuerschwelle 0,25 m (K-6v Lauf 1), doppelt; Winkel wie die Toleranz des
# Starts (12 Grad) mit Reserve fuer den Kreisel.
LAST_PLACE_M = 0.50
LAST_PLACE_YAW_RAD = math.radians(15.0)
# Weiter als so gefahren, ist der erwartete Ort zu ungenau.
LAST_PLACE_PATH_MAX_M = 5.0

RULE_RATIO = 'ratio'
RULE_VIEWS = 'views'
RULE_LAST_PLACE = 'last_place'
RULES = (RULE_RATIO, RULE_VIEWS, RULE_LAST_PLACE)


def _pose(value, label) -> Pose2D:
    try:
        numbers = tuple(float(number) for number in value)
    except (TypeError, ValueError) as error:
        raise ValueError(f'{label} muss drei Zahlen enthalten') from error
    if len(numbers) != 3 or not all(math.isfinite(n) for n in numbers):
        raise ValueError(f'{label} muss drei endliche Zahlen enthalten')
    return numbers


def inverse(pose: Pose2D) -> Pose2D:
    x, y, yaw = _pose(pose, 'Lage')
    cosine, sine = math.cos(yaw), math.sin(yaw)
    return (
        -(cosine * x + sine * y), sine * x - cosine * y, normalize_angle(-yaw))


@dataclass(frozen=True)
class View:
    """Ein Vollscan im Stand und die Odometrie zu seinem Stempel."""
    points: np.ndarray       # Laserpunkte im Laserrahmen, (n, 2)
    odom_to_base: Pose2D
    time_s: float            # monotone Zeit

    def __post_init__(self):
        checked_laser_points(self.points)
        _pose(self.odom_to_base, 'Odometrie der Ansicht')
        if not math.isfinite(self.time_s):
            raise ValueError('Zeit der Ansicht muss endlich sein')


@dataclass(frozen=True)
class RelativeView:
    """Eine Ansicht, ausgedrueckt im Rahmen der neuesten."""
    points: np.ndarray
    base_in_newest: Pose2D


class ViewMemory:
    """Merkt sich die Ansichten eines Verlusts, die neueste zuletzt.

    Wer sie fuettert, leert sie bei allem, was die Lage der Ansichten
    zueinander ungueltig macht: Bewegung ohne Befehl, Kartenwechsel, Sprung
    der Odometrie, neuer Fall.
    """

    def __init__(self):
        self._views: List[View] = []

    def __len__(self) -> int:
        return len(self._views)

    def clear(self) -> None:
        self._views = []

    def add(self, view: View) -> None:
        kept = []
        for previous in self._views:
            distance = math.hypot(
                previous.odom_to_base[0] - view.odom_to_base[0],
                previous.odom_to_base[1] - view.odom_to_base[1])
            turn = angular_difference(
                previous.odom_to_base[2], view.odom_to_base[2])
            age = view.time_s - previous.time_s
            if age < 0.0 or age > VIEW_AGE_MAX_S or distance > VIEW_PATH_MAX_M:
                continue
            if distance <= SAME_VIEW_M and turn <= SAME_VIEW_YAW_RAD:
                continue
            kept.append(previous)
        self._views = (kept + [view])[-VIEWS_MAX:]

    def relative(self) -> Tuple[RelativeView, ...]:
        """Alle Ansichten im Rahmen der neuesten, die neueste zuerst."""
        if not self._views:
            return ()
        to_newest = inverse(self._views[-1].odom_to_base)
        return tuple(
            RelativeView(view.points, compose(to_newest, view.odom_to_base))
            for view in reversed(self._views))

    def turn_rad(self) -> float:
        """Groesste Drehung zwischen zwei Ansichten."""
        yaws = [view.odom_to_base[2] for view in self._views]
        return max(
            (angular_difference(a, b) for a in yaws for b in yaws), default=0.0)

    def usable(self) -> bool:
        """Zwei Ansichten mit einer Drehung: erst dann gilt Regel 1."""
        return len(self._views) >= 2 and self.turn_rad() >= VIEW_TURN_MIN_RAD


def _laser_of(view: RelativeView, laser: Pose2D) -> Pose2D:
    return compose(view.base_in_newest, laser)


def views_cloud(views: Sequence[RelativeView], laser: Pose2D) -> ScanCloud:
    """Eine Wolke aus allen Ansichten; die Strahlen teilen sie sich gerecht."""
    if not views:
        raise ValueError('Mindestens eine Ansicht ist noetig')
    laser = _pose(laser, 'Laserlage')
    clouds = []
    for view in views:
        x, y, yaw = _laser_of(view, laser)
        clouds.append(scan_cloud(
            view.points, laser_translation_x=x, laser_translation_y=y,
            laser_yaw_rad=yaw, share=len(views)))
    return ScanCloud(
        coarse_endpoints=np.vstack([c.coarse_endpoints for c in clouds]),
        coarse_rays=np.vstack([c.coarse_rays for c in clouds]),
        refine_endpoints=np.vstack([c.refine_endpoints for c in clouds]),
        refine_rays=np.vstack([c.refine_rays for c in clouds]),
        valid_scan_points=sum(c.valid_scan_points for c in clouds))


def search_views(scorer: MapScorer, views: Sequence[RelativeView],
                 laser: Pose2D) -> SearchResult:
    """Lage der neuesten Ansicht, die alle Ansichten zugleich erklaert."""
    return search_cloud(scorer, views_cloud(views, laser))


@dataclass(frozen=True)
class ViewRays:
    """Strahlen einer Ansicht an einem Kandidaten, nach kleinem Zurechtruecken."""
    hits: int
    occluded: int
    contradicting: int

    @property
    def contradiction(self) -> float:
        informative = self.hits + self.contradicting
        return self.contradicting / informative if informative else 1.0

    @property
    def occluded_share(self) -> float:
        total = self.hits + self.occluded + self.contradicting
        return self.occluded / total if total else 1.0


def candidate_rays(scorer: MapScorer, candidate: ScanCandidate,
                   views: Sequence[RelativeView],
                   laser: Pose2D) -> Optional[Tuple[ViewRays, ...]]:
    """Strahlen je Ansicht; None, wenn Amadeus dort nicht stehen kann."""
    laser = _pose(laser, 'Laserlage')
    result = []
    for view in views:
        endpoints = transform_points(
            select_evenly(view.points, REFINE_RAYS), *laser)
        paths = build_ray_samples(view.points, *laser, REFINE_PATH_RAYS)
        pose = compose(
            (candidate.x_m, candidate.y_m, candidate.yaw_rad),
            view.base_in_newest)
        try:
            best, _, _ = best_pose_in_window(
                scorer, pose, endpoints, paths, tolerance_m=VIEW_FIT_M,
                tolerance_yaw_rad=VIEW_FIT_YAW_RAD)
        except ValueError:
            return None
        classes = classify_rays(scorer, best, endpoints, laser[0], laser[1])
        result.append(ViewRays(
            hits=int(np.count_nonzero(classes == HIT)),
            occluded=int(np.count_nonzero(classes == OCCLUDED)),
            contradicting=int(np.count_nonzero(classes == CONTRADICTING))))
    return tuple(result)


def total_contradiction(rays: Optional[Sequence[ViewRays]]) -> float:
    """Anteil ueber alle Ansichten; 1,0, wo Amadeus nicht stehen kann."""
    if rays is None:
        return 1.0
    contradicting = sum(view.contradicting for view in rays)
    informative = contradicting + sum(view.hits for view in rays)
    return contradicting / informative if informative else 1.0


@dataclass(frozen=True)
class Decision:
    """Ergebnis einer Regel mit den Zahlen, die sie belegen."""
    accepted: bool
    rule: str = ''                   # '' oder eine aus RULES
    reasons: Tuple[str, ...] = ()
    proof: Dict[str, float] = field(default_factory=dict)


def _limits_met(best: ScanCandidate, minimum_score: float,
                minimum_endpoint_ratio: float) -> Tuple[str, ...]:
    reasons = []
    if best.score < minimum_score:
        reasons.append(f'Gesamtscore {best.score:.3f} < {minimum_score:.3f}')
    if best.endpoint_within_0_15_m_ratio < minimum_endpoint_ratio:
        reasons.append(
            f'Wandtrefferquote {best.endpoint_within_0_15_m_ratio:.3f} '
            f'< {minimum_endpoint_ratio:.3f}')
    return tuple(reasons)


def decide_views(scorer: MapScorer, result: SearchResult,
                 views: Sequence[RelativeView], laser: Pose2D, *,
                 turn_rad: float, minimum_score: float,
                 minimum_endpoint_ratio: float,
                 minimum_score_ratio: float) -> Decision:
    """Regel 1: Passt nur dieser Ort zu allen Ansichten?

    Score und Wandtrefferquote des Starts gelten unveraendert. Eindeutig ist
    der beste Kandidat, wenn er kaum Widersprueche hat und jeder andere
    deutlich mehr, oder wenn sein Bestenabstand schon die Grenze des Starts
    erreicht und keine Ansicht deutlich widerspricht.
    """
    if len(views) < 2 or turn_rad < VIEW_TURN_MIN_RAD:
        return Decision(False, reasons=(
            'Zu wenig gedreht fuer den Vergleich mehrerer Ansichten',))
    missed = _limits_met(result.best, minimum_score, minimum_endpoint_ratio)
    if missed:
        return Decision(False, reasons=missed)
    rays = candidate_rays(scorer, result.best, views, laser)
    if rays is None:
        return Decision(False, reasons=('Am besten Treffer ist kein Platz',))
    worst = max(view.contradiction for view in rays)
    occluded = max(view.occluded_share for view in rays)
    own = total_contradiction(rays)
    proof = {
        'views': len(views),
        'turn_deg': math.degrees(turn_rad),
        'contradiction_max': worst,
        'occluded_max': occluded,
        'rival_margin': 0.0,
    }
    if (
            result.score_ratio >= minimum_score_ratio
            and worst <= CONTRADICTION_MAX_WITH_RATIO):
        return Decision(True, RULE_RATIO, proof=proof)
    reasons = []
    if worst > CONTRADICTION_MAX:
        reasons.append(
            f'Widerspruch {worst:.3f} > {CONTRADICTION_MAX:.3f}')
    if occluded > OCCLUDED_MAX:
        reasons.append(f'Verdeckt {occluded:.3f} > {OCCLUDED_MAX:.3f}')
    if reasons:
        return Decision(False, reasons=tuple(reasons), proof=proof)
    margin = 1.0
    for rival in result.candidates[1:]:
        margin = min(margin, total_contradiction(
            candidate_rays(scorer, rival, views, laser)) - own)
        if margin < RIVAL_MARGIN:
            break
    proof['rival_margin'] = margin
    if margin < RIVAL_MARGIN:
        return Decision(False, reasons=(
            'Ein zweiter Ort passt fast genauso gut: Abstand der '
            f'Widersprueche {margin:.3f} < {RIVAL_MARGIN:.3f}',), proof=proof)
    return Decision(True, RULE_VIEWS, proof=proof)


@dataclass(frozen=True)
class LastPlace:
    """Zuletzt streng bestaetigte Lage mit der Odometrie dazu."""
    map_pose: Pose2D
    odom_to_base: Pose2D

    def expected(self, odom_to_base: Pose2D) -> Pose2D:
        """Wo Amadeus laut Raedern und Kreisel jetzt sein muesste."""
        return compose(self.map_pose, compose(
            inverse(self.odom_to_base), _pose(odom_to_base, 'Odometrie')))


def decide_last_place(result: SearchResult, expected: Pose2D, *,
                      path_m: float, minimum_score: float,
                      minimum_endpoint_ratio: float) -> Decision:
    """Regel 2: Liegt der beste Treffer der ganzen Karte am erwarteten Ort?"""
    expected = _pose(expected, 'Erwarteter Ort')
    if not math.isfinite(path_m) or path_m < 0.0:
        raise ValueError('Weg seit dem letzten Ort muss endlich und >= 0 sein')
    if path_m > LAST_PLACE_PATH_MAX_M:
        return Decision(False, reasons=(
            f'Letzter bestaetigter Ort liegt {path_m:.1f} m zurueck',))
    best = result.best
    missed = _limits_met(best, minimum_score, minimum_endpoint_ratio)
    if missed:
        return Decision(False, reasons=missed)
    distance = math.hypot(best.x_m - expected[0], best.y_m - expected[1])
    turn = angular_difference(best.yaw_rad, expected[2])
    proof = {
        'last_place_distance_m': distance,
        'last_place_yaw_deg': math.degrees(turn),
        'last_place_path_m': path_m,
    }
    if distance > LAST_PLACE_M or turn > LAST_PLACE_YAW_RAD:
        return Decision(False, reasons=(
            f'Bester Treffer liegt {distance:.2f} m und '
            f'{math.degrees(turn):.0f} Grad neben dem erwarteten Ort',),
            proof=proof)
    return Decision(True, RULE_LAST_PLACE, proof=proof)


def proof_holds(rule: str, proof, *, score_ratio: float,
                minimum_score_ratio: float) -> Tuple[bool, str]:
    """Nachpruefung der Belege durch den Waechter, unabhaengig vom Suchknoten.

    Score und Wandtrefferquote prueft der Waechter wie bisher selbst. Fehlt
    eine Zahl oder verfehlt sie ihre Grenze, gilt der Treffer nicht.
    """
    if rule not in RULES:
        return False, 'Unbekannte Regel des Vollscan-Treffers'
    if not isinstance(proof, dict):
        return False, 'Beleg des Vollscan-Treffers fehlt'

    def number(name):
        value = proof.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return float(value) if math.isfinite(value) else None

    def missing(*names):
        return any(number(name) is None for name in names)

    if rule == RULE_LAST_PLACE:
        if missing('last_place_distance_m', 'last_place_yaw_deg',
                   'last_place_path_m'):
            return False, 'Beleg des letzten Orts ist unvollstaendig'
        if not (
                0.0 <= number('last_place_distance_m') <= LAST_PLACE_M
                and 0.0 <= number('last_place_yaw_deg')
                <= math.degrees(LAST_PLACE_YAW_RAD) + 1e-6
                and 0.0 <= number('last_place_path_m')
                <= LAST_PLACE_PATH_MAX_M):
            return False, 'Treffer liegt nicht am letzten bestaetigten Ort'
        return True, ''
    if missing('views', 'turn_deg', 'contradiction_max', 'occluded_max',
               'rival_margin'):
        return False, 'Beleg der Ansichten ist unvollstaendig'
    if (
            number('views') < 2
            or number('turn_deg') < math.degrees(VIEW_TURN_MIN_RAD) - 1e-6):
        return False, 'Zu wenige Ansichten fuer den Beleg'
    if rule == RULE_RATIO:
        if (
                score_ratio < minimum_score_ratio
                or not 0.0 <= number('contradiction_max')
                <= CONTRADICTION_MAX_WITH_RATIO):
            return False, 'Bestenabstand der Ansichten reicht nicht'
        return True, ''
    if not (
            0.0 <= number('contradiction_max') <= CONTRADICTION_MAX
            and 0.0 <= number('occluded_max') <= OCCLUDED_MAX
            and number('rival_margin') >= RIVAL_MARGIN):
        return False, 'Belege der Ansichten verfehlen ihre Grenzen'
    return True, ''

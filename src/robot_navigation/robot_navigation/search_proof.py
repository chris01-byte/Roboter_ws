"""Grenzen und Nachpruefung der Belege der Standortsuche (KONZEPT 10.42).

Der Suchknoten entscheidet mit ``multi_view_match``; der Waechter prueft die
mitgeschickten Zahlen hier noch einmal gegen dieselben Grenzen. Ohne numpy
und ohne ROS, damit der Waechter dafuer nichts nachladen muss.
"""

import math
from typing import Tuple


# Erst eine Drehung zeigt die Seite, die der Mast vorher verdeckte.
VIEW_TURN_MIN_RAD = math.radians(60.0)

# --- Regel 1: Widersprueche ----------------------------------------------------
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

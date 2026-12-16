"""Einparken vor engen Türen (KONZEPT 10.32). Regel ohne ROS.

Gemessen (Prüfbericht 5.10): Kommt Amadeus mittig und gerade vor einer engen
Tür an, fährt er fast immer durch; er kommt aber fast nie so an, auch nicht,
wenn der Weg gerade durch die Tür geplant ist. Der Regler zielt 0,40 m voraus
und schneidet die Ecke vor der Tür ab. Darum fährt er hier in Etappen:

1. **Bis zum Parkpunkt:** auf der Achse der Engstelle, mit Platz zum Drehen.
   Der Weg endet dort, darum zieht ihn keine Ecke vorzeitig zur Tür. Der
   letzte Wegpunkt liegt um die Zieltoleranz des Reglers hinter dem
   Parkpunkt, in Ankunftsrichtung (der Regler hält an, sobald er so nah ist)
   und zeigt entlang der Achse: Dort dreht der Regler auf der Stelle zur Tür.
2. **Gerade hindurch:** vom Parkpunkt auf der Achse bis hinter die
   Engstelle, dann wieder der Planer (bis zum nächsten Parkpunkt oder zum
   Ziel).

Der Knoten ``tuerweg_planer`` (Betriebsart ``einparken``) fragt den Planer,
gibt dessen Weg an diese Regel und setzt die Teilstücke zusammen. Der Baum
fährt Etappe um Etappe, bis Amadeus am echten Ziel steht.

Grundsätze wie beim Türweg (``robot_navigation.tuerweg``):

- **Nur die gespeicherte Karte bestimmt, was eine Engstelle ist.**
- **Im Zweifel der Weg des Planers.** Eingeparkt wird nur, wenn am Parkpunkt
  der ganze Drehkreis frei ist (gespeicherte Karte und neue Hindernisse der
  aktuellen Kostenkarte) und die gerade Strecke durch die Engstelle frei ist.
- **Allgemein (KONZEPT 10.14):** kein Wert einer Wohnung; jede Grenze nennt
  ihren Grund aus Amadeus' Maßen, dem Regler oder dem Kollisionsmonitor.

Was diese Regel nicht tut: Sie sendet keinen Fahrbefehl und ändert keine
Schutzprüfung. Regler, Fahrtor und Kollisionsmonitor prüfen jede Etappe wie
jede andere Fahrt.
"""
import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from robot_navigation import tuerweg
from robot_navigation.tuerweg import Gitter

Punkt = Tuple[float, float]

# --- Grenzen und ihr Grund -----------------------------------------------------
# Eingeparkt wird vor Engstellen unter dieser lichten Breite: Amadeus ist mit
# Polster 2 x KONTUR_HALB_M = 0,50 m breit; darunter bleiben je Seite weniger
# als 0,15 m. Schräg oder versetzt kam er dort meist nicht durch, ab 0,78 m
# fast immer (Prüfbericht 5.10).
SPIEL_JE_SEITE_M = 0.15
BREITE_MAX_M = 2 * tuerweg.KONTUR_HALB_M + 2 * SPIEL_JE_SEITE_M

# Drehkreis am Parkpunkt: Der weiteste Punkt, der sich beim Drehen auf der
# Stelle bewegt, ist die Ecke des Haltebereichs vorn des Kollisionsmonitors
# (x bis 0,43 m, y +-0,25 m: 0,497 m vom Drehpunkt; die Kontur selbst reicht
# 0,39 m). Läge dort beim Drehen eine Wand, hielte der Kollisionsmonitor
# Amadeus mitten in der Drehung an. Dazu Laserrauschen wie beim Türweg.
# Ein Vertragstest hält die Ecke am Kollisionsmonitor fest.
HALTEBEREICH_ECKE_M = (0.43, 0.25)
DREH_RADIUS_M = math.hypot(*HALTEBEREICH_ECKE_M) + tuerweg.LASER_RAUSCHEN_M

# Kontur vorn ab dem Drehpunkt mit Polster (0,31 m + 0,02 m): so weit muss
# hinter dem letzten Wegpunkt frei sein, wenn der Regler ihn als Ziel prüft.
KONTUR_VORN_M = 0.33

# Tiefe des Parkpunkts vor der Mitte der Engstelle (entlang der Achse):
# mindestens so weit, dass die Kontur (0,39 m Drehkreis) aus dem Rahmen ist;
# höchstens so weit, dass die gerade Strecke kurz bleibt und der Parkpunkt
# im selben Raum liegt wie die Tür. Gesucht wird in Schritten des
# Kartenrasters; genommen wird der Punkt mit dem meisten Platz (im Flur: die
# Mitte), bei Gleichstand der nähere.
TIEFE_MIN_M = 0.30
TIEFE_MAX_M = 0.80
TIEFE_SCHRITT_M = 0.025

# Ankunftsrichtung: aus dem letzten Stück des Wegs zum Parkpunkt.
ANKUNFT_STUECK_M = 0.30

# Start nah an der Tür (näher als tuerweg.ABSTAND_MIN_M): eingeparkt wird nur,
# wenn Amadeus davor steht, nicht im Rahmen (mindestens TIEFE_MIN_M vor der
# Mitte) und nicht weit seitlich (höchstens tuerweg.QUER_MAX_M); der Parkpunkt
# liegt dann nie hinter ihm (sonst müsste er wenden).

GRUND_BREIT = 'breit genug ohne Einparken'
GRUND_NAH = tuerweg.GRUND_NAH
GRUND_DICHT = tuerweg.GRUND_DICHT
GRUND_KEIN_PARKPUNKT = 'kein Platz zum Drehen davor'
GRUND_DAHINTER = 'kein freier Punkt dahinter'
GRUND_KARTE = tuerweg.GRUND_KARTE
GRUND_BELEGT = tuerweg.GRUND_BELEGT
GRUND_AUSGESCHLOSSEN = 'Ankunft am Parkpunkt nicht frei'


def platz_bei(karte: Gitter, neu: Gitter, punkt: Punkt) -> float:
    """Platz um den Punkt: Abstand vom Punkt selbst zum nächsten belegten Feld der
    gespeicherten Karte oder neuen Hindernis, bis zu dessen Rand (Mitte minus
    halbes Feld; an einer Wand längs des Rasters genau). Gesucht wird bis
    UMKREIS_MAX_M; nichts darin: so viel. Außerhalb der Karte: 0."""
    x, y = punkt
    platz = tuerweg.UMKREIS_MAX_M
    for g in (karte, neu):
        mitten = g.belegte_mitten_um(x, y, tuerweg.UMKREIS_MAX_M)
        if mitten is None:
            return 0.0
        dx, dy = mitten
        if len(dx):
            platz = min(platz, float(np.hypot(dx, dy).min()) - g.aufl / 2)
    return platz


def parkpunkt(karte: Gitter, neu: Gitter, mitte: Punkt, achse: Punkt,
              vor: float, tiefe_max: float = TIEFE_MAX_M) -> Optional[Punkt]:
    """Parkpunkt vor der Engstelle auf der Achse (achse zeigt in Fahrrichtung):
    der mit dem meisten Platz, mindestens DREH_RADIUS_M, höchstens tiefe_max vor
    der Mitte; sonst None."""
    beste, beste_platz = None, -1.0
    t = max(TIEFE_MIN_M, vor)
    while t <= min(tiefe_max, TIEFE_MAX_M) + 1e-9:
        p = (mitte[0] - t * achse[0], mitte[1] - t * achse[1])
        platz = platz_bei(karte, neu, p)
        if platz >= DREH_RADIUS_M and platz > beste_platz + 1e-9:
            beste, beste_platz = p, platz
        t += TIEFE_SCHRITT_M
    return beste


def gerade_frei(karte: Gitter, neu: Gitter, a: Punkt, b: Punkt) -> Optional[str]:
    """None, wenn der Streifen der Kontur von a nach b frei ist; sonst der Grund."""
    if not tuerweg.kontur_frei(karte, a, b):
        return GRUND_KARTE
    if not tuerweg.kontur_frei(neu, a, b):
        return GRUND_BELEGT
    return None


def ankunft(punkte: Sequence[Punkt], gier: float) -> Punkt:
    """Ankunftsrichtung am Ende des Wegs (Einheitsvektor) aus seinem letzten
    Stück; ist der Weg kürzer als ein Raster, die Blickrichtung (gier)."""
    ende = punkte[-1]
    for p in reversed(punkte[:-1]):
        d = math.hypot(ende[0] - p[0], ende[1] - p[1])
        if d >= ANKUNFT_STUECK_M:
            return ((ende[0] - p[0]) / d, (ende[1] - p[1]) / d)
    if len(punkte) >= 2:
        p = punkte[0]
        d = math.hypot(ende[0] - p[0], ende[1] - p[1])
        if d >= tuerweg.SCHRITT_M:
            return ((ende[0] - p[0]) / d, (ende[1] - p[1]) / d)
    return (math.cos(gier), math.sin(gier))


def zielpunkt(park: Punkt, richtung: Punkt, toleranz: float) -> Punkt:
    """Letzter Wegpunkt der Etappe: um die Zieltoleranz des Reglers hinter dem
    Parkpunkt. Der Regler hält an, sobald er näher als die Toleranz ist, also
    am Parkpunkt, und dreht dort zur Blickrichtung des letzten Wegpunkts."""
    return (park[0] + toleranz * richtung[0], park[1] + toleranz * richtung[1])


def ankunft_frei(karte: Gitter, neu: Gitter, park: Punkt, richtung: Punkt,
                 toleranz: float) -> bool:
    """Ist vom Parkpunkt in Ankunftsrichtung frei bis zur Kontur vorn am letzten
    Wegpunkt? Der Regler prüft die Kontur bis dorthin."""
    ende = zielpunkt(park, richtung, toleranz + KONTUR_VORN_M)
    return gerade_frei(karte, neu, park, ende) is None


# Steckt die Drehung am Parkpunkt fest (etwa weil der Kollisionsmonitor hält) und
# steht Amadeus still, gilt die Etappe auch mit größerem Restwinkel als erledigt,
# solange der Regler danach nicht auf der Stelle drehen müsste
# (rotate_to_heading_min_angle 0,35 rad im Realprofil, mit Rand): Er fährt dann
# mit einem Bogen auf die gerade Strecke.
GIER_OHNE_DREHEN_RAD = 0.30


def ist_geparkt(lage: Tuple[float, float, float], ziel_etappe: Punkt, gier_achse: float,
                toleranz_xy: float, toleranz_gier: float, rand: float = 0.05) -> bool:
    """Hat der Regler die Etappe zum Parkpunkt beendet? Gleicher Bereich wie seine
    Zielprüfung (Abstand zum letzten Wegpunkt, Winkel zur Achse), mit Rand."""
    x, y, gier = lage
    weit = math.hypot(x - ziel_etappe[0], y - ziel_etappe[1])
    winkel = abs((gier - gier_achse + math.pi) % (2 * math.pi) - math.pi)
    return weit <= toleranz_xy + rand and winkel <= toleranz_gier + rand


def _engstellen_zusammengefasst(karte: Gitter, weg: Sequence[Punkt]):
    """Engstellen wie beim Türweg; dicht folgende in einer Linie als eine, und
    die Nummern derer, die dann noch dicht folgen."""
    alle = []
    for st in tuerweg.engstellen(karte, weg):
        if alle and tuerweg.dicht_folgend(alle[-1], st):
            eine = tuerweg.zusammenfassen(alle[-1], st)
            if eine is not None:
                alle[-1] = eine
                continue
        alle.append(st)
    dicht = set()
    for k in range(len(alle) - 1):
        if tuerweg.dicht_folgend(alle[k], alle[k + 1]):
            dicht.update((k, k + 1))
    return alle, dicht


def _nah(a: Punkt, b: Punkt, grenze: float = tuerweg.ABSTAND_MIN_M) -> bool:
    return math.hypot(a[0] - b[0], a[1] - b[1]) < grenze


def vor_der_tuer(start: Punkt, mitte: Punkt, achse: Punkt) -> Optional[float]:
    """Tiefe des Starts vor der Mitte (entlang der Achse), wenn er davor steht:
    mindestens TIEFE_MIN_M davor und höchstens tuerweg.QUER_MAX_M seitlich;
    sonst None (im Rahmen, dahinter oder daneben)."""
    dx, dy = start[0] - mitte[0], start[1] - mitte[1]
    tiefe = -(dx * achse[0] + dy * achse[1])
    quer = abs(dx * achse[1] - dy * achse[0])
    if tiefe >= TIEFE_MIN_M and quer <= tuerweg.QUER_MAX_M:
        return tiefe
    return None


def einparken_plan(karte: Gitter, kosten: Gitter, weg: Sequence[Punkt], start: Punkt,
                   ziel: Punkt, geparkt: Optional[Dict] = None,
                   ausschliessen: Sequence[Punkt] = (), unterwegs: Optional[Punkt] = None):
    """Teilstücke der nächsten Etappe und, was dabei entschieden wurde.

    Rückgabe (teile, befund, park). teile ist eine Liste aus ('planer', von,
    nach) und ('gerade', von, nach); von = None heißt jetzige Lage, nach = None
    heißt Fahrziel. Endet die Etappe an einem Parkpunkt, beschreibt park ihn
    (Parkpunkt, Achse, Mitte, Breite, Punkt dahinter); das letzte Teilstück
    führt dann zum Parkpunkt, den letzten Wegpunkt setzt der Knoten
    (zielpunkt, mit der tatsächlichen Ankunftsrichtung). Ohne Etappe und ohne
    Einparken ist teile None: Der Weg des Planers bleibt.

    geparkt: der Parkpunkt, an dem Amadeus die vorige Etappe beendet hat
    (park der vorigen Etappe); dann geht es von hier gerade durch diese
    Engstelle. ausschliessen: Mitten von Engstellen, vor denen nicht
    eingeparkt wird (der Knoten fand die Ankunft nicht frei).

    Nah am Start wird nur eingeparkt, wenn Amadeus vor der Tür steht
    (vor_der_tuer), mit dem Parkpunkt nie hinter ihm. Außer für die Tür, zu
    deren Parkpunkt er schon fährt (unterwegs: ihre Mitte; der Knoten plant neu,
    etwa weil der Weg kurz versperrt war): Dort bleibt der Parkpunkt der mit dem
    meisten Platz. Sonst rückte er mit jedem neuen Plan näher an die Tür, bis
    der Platz zum Drehen nur noch knapp reichte."""
    neu = tuerweg.neue_hindernisse(kosten, karte)
    alle, dicht = _engstellen_zusammengefasst(karte, weg)
    befund: List[Dict] = []
    teile: List[Tuple] = []
    von: Optional[Punkt] = None
    anfang = 0
    if geparkt is not None:
        k = next((i for i, st in enumerate(alle)
                  if _nah(st['mitte'], geparkt['mitte'], 0.25)), None)
        if k is not None:
            teile.append(('gerade', None, tuple(geparkt['hinter'])))
            von = tuple(geparkt['hinter'])
            anfang = k + 1
            m = alle[k]['mitte']
            befund.append({'breite_m': round(alle[k]['breite'], 3),
                           'mitte': [round(m[0], 3), round(m[1], 3)], 'durch': True})
    for k in range(anfang, len(alle)):
        st = alle[k]
        m = st['mitte']
        eintrag = {'breite_m': round(st['breite'], 3), 'mitte': [round(m[0], 3), round(m[1], 3)]}
        befund.append(eintrag)
        grund = None
        tiefe_max = TIEFE_MAX_M
        if st['breite'] >= BREITE_MAX_M:
            grund = GRUND_BREIT
        elif k in dicht:
            grund = GRUND_DICHT
        elif _nah(m, ziel):
            grund = GRUND_NAH
        elif _nah(m, start):
            # nah am Start: nur, wenn er davor steht; Parkpunkt nicht hinter ihm
            tiefe = vor_der_tuer(start, m, st['achse'])
            if tiefe is None:
                grund = GRUND_NAH
            elif unterwegs is None or not _nah(m, unterwegs, 0.25):
                tiefe_max = tiefe + TIEFE_SCHRITT_M
        if grund is None and any(_nah(m, a, 0.25) for a in ausschliessen):
            grund = GRUND_AUSGESCHLOSSEN
        if grund is None:
            park = parkpunkt(karte, neu, m, st['achse'], st['vor'], tiefe_max)
            hinter = tuerweg.vorlaufpunkt(kosten, karte, m, st['achse'], 1.0, st['hinter'])
            if park is None:
                grund = GRUND_KEIN_PARKPUNKT
            elif hinter is None:
                grund = GRUND_DAHINTER
            else:
                grund = gerade_frei(karte, neu, park, hinter)
        if grund is not None:
            eintrag['bleibt'] = grund
            continue
        eintrag['park'] = [round(park[0], 3), round(park[1], 3)]
        eintrag['hinter'] = [round(hinter[0], 3), round(hinter[1], 3)]
        teile.append(('planer', von, park))
        return teile, befund, {'park': park, 'achse': tuple(st['achse']), 'mitte': m,
                               'breite': st['breite'], 'hinter': hinter}
    if not teile:
        return None, befund, None
    teile.append(('planer', von, None))
    return teile, befund, None


def gier_der_achse(achse: Punkt) -> float:
    return math.atan2(achse[1], achse[0])


def als_liste(park: Optional[Dict]) -> Optional[Dict]:
    """park für JSON (Stand des Knotens)."""
    if park is None:
        return None
    return {k: ([round(float(x), 3) for x in v] if isinstance(v, (tuple, list, np.ndarray))
                else round(float(v), 3)) for k, v in park.items()}

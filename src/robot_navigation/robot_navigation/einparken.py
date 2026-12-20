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
  frei ist, was Amadeus beim Drehen zur Tür überstreicht (gespeicherte Karte
  und neue Hindernisse der aktuellen Kostenkarte), und die gerade Strecke
  durch die Engstelle frei ist.
- **Allgemein (KONZEPT 10.14):** kein Wert einer Wohnung; jede Grenze nennt
  ihren Grund aus Amadeus' Maßen, dem Regler oder dem Kollisionsmonitor.

Was diese Regel nicht tut: Sie sendet keinen Fahrbefehl und ändert keine
Schutzprüfung. Regler, Fahrtor und Kollisionsmonitor prüfen jede Etappe wie
jede andere Fahrt.
"""
from dataclasses import dataclass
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

# Was sich beim Drehen auf der Stelle wirklich bewegt (K-6q, KONZEPT 2.38,
# 10.34): ein Rechteck um den Drehpunkt, nach vorn bis zum Ende des
# Haltebereichs (0,43 m), nach hinten nur bis zur gepolsterten Kontur (0,11 m
# + 0,02 m), je Seite 0,25 m. Der volle Kreis mit DREH_RADIUS_M verlangt
# rundum 0,53 m, also gut 1,10 m Breite; das Rechteck braucht quer zur Tür
# etwa 0,85 m und neben der Achse nur dort Platz, wo es beim Drehen von der
# Ankunftsrichtung zur Achse entlangstreicht. Vor Türen mit einem offenen
# Türblatt oder einem Möbel neben der Öffnung fand der Kreis nie einen
# Parkpunkt. Geprüft wird der Winkelbereich von der Ankunft bis zur Achse,
# auf dem kurzen Weg (so dreht der Regler). Am Anfang um SEKTOR_RAND_RAD
# weiter: Bei der Ankunft blickt Amadeus nicht genau entlang des letzten
# Wegstücks. Am Ende um SEKTOR_RAND_ZIEL_RAD weiter: Der Regler hört in seiner
# Drehtoleranz auf (0,15 rad im Einparken), dazu etwas Nachlauf. Ab
# SEKTOR_VOLL_RAD ist die Drehrichtung nicht sicher; dann und ohne bekannte
# Ankunftsrichtung gilt der volle Kreis.
DREH_VORN_M = HALTEBEREICH_ECKE_M[0]
DREH_HINTEN_M = 0.11 + 0.02
DREH_HALB_M = HALTEBEREICH_ECKE_M[1]
SEKTOR_RAND_RAD = math.radians(20.0)
SEKTOR_RAND_ZIEL_RAD = math.radians(10.0)
SEKTOR_SCHRITT_RAD = math.radians(2.0)
SEKTOR_VOLL_RAD = math.radians(150.0)

# Kontur vorn ab dem Drehpunkt mit Polster (0,31 m + 0,02 m): so weit muss
# hinter dem letzten Wegpunkt frei sein, wenn der Regler ihn als Ziel prüft.
KONTUR_VORN_M = 0.33


@dataclass(frozen=True)
class Drehform:
    """Was beim Drehen auf der Stelle frei sein muss: ein Rechteck um den Drehpunkt
    (vorn, hinten, je Seite halb) und für den vollen Kreis dessen weiteste Ecke plus
    Laserrauschen (radius). name: 'haltebereich' oder 'kontur'."""
    name: str
    vorn: float
    hinten: float
    halb: float

    @property
    def radius(self) -> float:
        return math.hypot(self.vorn, self.halb) + tuerweg.LASER_RAUSCHEN_M


# Heute: Der Kollisionsmonitor hält mit dem Haltebereich vorn (bis 0,43 m) jede
# Bewegung an, auch das Drehen; also muss beim Drehen der Haltebereich frei bleiben.
DREHFORM_HALTEBEREICH = Drehform('haltebereich', DREH_VORN_M, DREH_HINTEN_M, DREH_HALB_M)
# Paket Annäherung (KONZEPT 10.40, Schalter annaeherung): Der Kollisionsmonitor bremst
# nur, was die gepolsterte Kontur in ein Hindernis führt (Aktion approach); einen
# Haltebereich vor ihr gibt es nicht. Beim Drehen muss dann nur die gepolsterte
# Kontur frei bleiben: vorn 0,33 m, hinten 0,13 m, je Seite 0,25 m (Kreis 0,41 m
# plus Laserrauschen statt 0,50 m plus Laserrauschen).
DREHFORM_KONTUR = Drehform('kontur', KONTUR_VORN_M, DREH_HINTEN_M, tuerweg.KONTUR_HALB_M)

# Punkt hinter der Engstelle im Paket Annäherung: Statt eines Felds außerhalb der
# Aufblähung (tuerweg.VORLAUF_KOSTEN_MAX, etwa 0,45 m Abstand zu allem) genügt, dass
# die gepolsterte Kontur dort entlang der Achse frei steht und der Planer dort einen
# Weg beginnen kann: Kosten unter „im Umkreis“ (Kostenkarte 99 = inscribed).
DAHINTER_KOSTEN_MAX_KONTUR = 98

# Tiefe des Parkpunkts vor der Mitte der Engstelle (entlang der Achse):
# mindestens so weit, dass die Kontur (0,39 m Drehkreis) aus dem Rahmen ist;
# höchstens TIEFE_WEIT_M vor dem Rand der Engstelle: ein offenes Türblatt
# steht bis etwa 1,0 m in den Raum (übliche Türblätter bis 1,01 m), davor
# braucht der Haltebereich beim Drehen 0,43 m und etwas Rand. Die Suche endet
# früher, sobald der Streifen der Kontur zwischen Punkt und Engstelle die
# gespeicherte Karte streift (dann läge der Punkt hinter einer Wand, in einem
# anderen Raum). Gesucht wird in Schritten des Kartenrasters; genommen wird
# der Punkt mit dem meisten Platz, bei Gleichstand der nähere.
TIEFE_MIN_M = 0.30
TIEFE_WEIT_M = 1.50
TIEFE_SCHRITT_M = 0.025

# Ankunftsrichtung, solange der Weg zum Parkpunkt noch nicht geplant ist:
# geschätzt aus dem Weg des Planers, von dem Punkt, der so weit vor dem
# Parkpunkt liegt. Der Knoten prüft mit der tatsächlichen Ankunft nach.
ANKUNFT_SCHAETZ_M = 0.60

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


def _winkel(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def drehung_frei(karte: Gitter, neu: Gitter, punkt: Punkt, gier_von: Optional[float],
                 gier_nach: float, form: Drehform = DREHFORM_HALTEBEREICH) -> bool:
    """Ist frei, was Amadeus überstreicht, wenn er am Punkt von gier_von auf dem
    kurzen Weg nach gier_nach dreht (Rechteck der Drehform, am Anfang um
    SEKTOR_RAND_RAD, am Ende um SEKTOR_RAND_ZIEL_RAD weiter)? Ohne gier_von
    oder ab SEKTOR_VOLL_RAD: der volle Kreis (form.radius). Rand:
    Laserrauschen und ein halbes Feld."""
    delta = None if gier_von is None else _winkel(gier_nach - gier_von)
    if delta is None or abs(delta) >= SEKTOR_VOLL_RAD:
        return platz_bei(karte, neu, punkt) >= form.radius
    # Drehung nach links (delta >= 0): Anfang unten, Ziel oben; nach rechts umgekehrt
    if delta >= 0.0:
        lo, hi = -SEKTOR_RAND_RAD, delta + SEKTOR_RAND_ZIEL_RAD
    else:
        lo, hi = delta - SEKTOR_RAND_ZIEL_RAD, SEKTOR_RAND_RAD
    schritte = int(math.ceil((hi - lo) / SEKTOR_SCHRITT_RAD)) + 1
    blicke = gier_von + np.linspace(lo, hi, schritte)
    return rechteck_frei(karte, neu, punkt, blicke, form)


def rechteck_frei(karte: Gitter, neu: Gitter, punkt: Punkt, blicke, form: Drehform,
                  rauschen: float = tuerweg.LASER_RAUSCHEN_M) -> bool:
    """Liegt bei keinem der Blicke (Gier, Feld) ein belegtes Feld der gespeicherten
    Karte oder ein neues Hindernis im Rechteck der Drehform um den Punkt? Rand:
    rauschen und ein halbes Feld."""
    blicke = np.atleast_1d(np.asarray(blicke, dtype=float))
    c, s = np.cos(blicke)[:, None], np.sin(blicke)[:, None]
    for g in (karte, neu):
        rand = rauschen + g.aufl / 2
        mitten = g.belegte_mitten_um(punkt[0], punkt[1], form.radius + g.aufl)
        if mitten is None:
            return False
        dx, dy = mitten
        if not len(dx):
            continue
        vor = dx[None, :] * c + dy[None, :] * s          # im Rahmen von Amadeus
        quer = -dx[None, :] * s + dy[None, :] * c
        drin = ((vor <= form.vorn + rand) & (vor >= -form.hinten - rand)
                & (np.abs(quer) <= form.halb + rand))
        if bool(drin.any()):
            return False
    return True


def dahinter_kontur(kosten: Gitter, karte: Gitter, neu: Gitter, mitte: Punkt, achse: Punkt,
                    ausdehnung: float) -> Optional[Punkt]:
    """Paket Annäherung: Punkt auf der Achse hinter der Engstelle (achse zeigt in
    Fahrrichtung), an dem die gepolsterte Kontur mit Blick entlang der Achse frei
    steht (rechteck_frei mit DREHFORM_KONTUR, ohne Drehung) und der Planer einen Weg
    beginnen kann (Kosten höchstens DAHINTER_KOSTEN_MAX_KONTUR, gespeicherte Karte
    frei); bevorzugt tuerweg.VORLAUF_M hinter dem Rand, sonst näher bis
    tuerweg.VORLAUF_MIN_M. Sonst None."""
    gier = gier_der_achse(achse)
    a = ausdehnung + tuerweg.VORLAUF_M
    while a >= ausdehnung + tuerweg.VORLAUF_MIN_M - 1e-9:
        x, y = mitte[0] + a * achse[0], mitte[1] + a * achse[1]
        if (0 <= kosten.wert(x, y) <= DAHINTER_KOSTEN_MAX_KONTUR
                and not bool(karte.belegt_bei(x, y))
                and rechteck_frei(karte, neu, (x, y), gier, DREHFORM_KONTUR,
                                  rauschen=0.0)):
            return x, y
        a -= tuerweg.VORLAUF_SCHRITT_M
    return None


def ankunft_geschaetzt(weg: Sequence[Punkt], weg_m: float, punkt: Punkt) -> Optional[float]:
    """Blickrichtung, mit der Amadeus voraussichtlich am Punkt ankommt: vom Weg des
    Planers her, von der Stelle ANKUNFT_SCHAETZ_M vor dem Punkt (weg_m: Lage des
    Punkts auf dem Weg). None, wenn der Weg dafür zu kurz ist."""
    p = tuerweg.neu_abtasten(weg)
    if len(p) < 2:
        return None
    bogen = np.concatenate([[0.0], np.cumsum([math.hypot(b[0] - a[0], b[1] - a[1])
                                              for a, b in zip(p, p[1:])])])
    k = int(np.searchsorted(bogen, max(0.0, weg_m - ANKUNFT_SCHAETZ_M)))
    k = min(k, len(p) - 1)
    dx, dy = punkt[0] - p[k][0], punkt[1] - p[k][1]
    if math.hypot(dx, dy) < ANKUNFT_STUECK_M:
        return None
    return math.atan2(dy, dx)


def parkpunkt(karte: Gitter, neu: Gitter, mitte: Punkt, achse: Punkt, vor: float,
              tiefe_max: Optional[float] = None, weg: Optional[Sequence[Punkt]] = None,
              weg_m: float = 0.0, befund: Optional[Dict] = None,
              gier_ankunft: Optional[float] = None,
              form: Drehform = DREHFORM_HALTEBEREICH) -> Optional[Punkt]:
    """Parkpunkt vor der Engstelle auf der Achse (achse zeigt in Fahrrichtung):
    der mit dem meisten Platz, an dem die Drehung von der Ankunft zur Achse frei
    ist (drehung_frei; ohne weg der volle Kreis), höchstens TIEFE_WEIT_M vor dem
    Rand der Engstelle und höchstens tiefe_max vor der Mitte; sonst None. In
    befund steht dann, wie viel Platz der beste geprüfte Punkt hatte (platz_m).
    gier_ankunft: die tatsächliche Ankunftsrichtung aus einem schon geplanten
    Weg (der Knoten prüft nach); sonst wird sie je Punkt aus weg geschätzt."""
    gier_achse = gier_der_achse(achse)
    beste, beste_platz, meist = None, -1.0, 0.0
    t = max(TIEFE_MIN_M, vor)
    ende = vor + TIEFE_WEIT_M if tiefe_max is None else min(tiefe_max, vor + TIEFE_WEIT_M)
    rand = (mitte[0] - vor * achse[0], mitte[1] - vor * achse[1])
    while t <= ende + 1e-9:
        p = (mitte[0] - t * achse[0], mitte[1] - t * achse[1])
        if t > vor and not tuerweg.kontur_frei(karte, p, rand):
            break                                   # dahinter liegt eine Wand
        platz = platz_bei(karte, neu, p)
        meist = max(meist, platz)
        gier_an = (gier_ankunft if gier_ankunft is not None
                   else None if weg is None else ankunft_geschaetzt(weg, weg_m - t, p))
        if platz > beste_platz + 1e-9 and drehung_frei(karte, neu, p, gier_an, gier_achse,
                                                       form):
            beste, beste_platz = p, platz
        t += TIEFE_SCHRITT_M
    if beste is None and befund is not None:
        befund['platz_m'] = round(meist, 2)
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


# Noch auf der geraden Strecke vom Parkpunkt (oder Haltepunkt) durch die Tür: so weit
# neben der Achse und so weit hinter dem Parkpunkt (Zieltoleranz des Reglers mit Rand);
# ab HINDURCH_ENDE_M vor dem Punkt dahinter gilt die Strecke als gefahren.
HINDURCH_RAND_M = 0.30
HINDURCH_ENDE_M = 0.05


def noch_hindurch(punkt: Punkt, park: Dict) -> bool:
    """Ist Amadeus noch auf der geraden Strecke vom Parkpunkt durch die Tür (park wie
    von einparken_plan): zwischen Parkpunkt (bis HINDURCH_RAND_M dahinter) und dem Punkt
    hinter der Tür, höchstens HINDURCH_RAND_M neben der Achse? Dann geht es bei neuer
    Planung von hier gerade weiter, nicht zurück zum Parkpunkt."""
    ax, ay = park['achse']
    px, py = park['park']
    dx, dy = punkt[0] - px, punkt[1] - py
    laengs = dx * ax + dy * ay
    quer = abs(dx * ay - dy * ax)
    ende = (park['hinter'][0] - px) * ax + (park['hinter'][1] - py) * ay
    return -HINDURCH_RAND_M <= laengs < ende - HINDURCH_ENDE_M and quer <= HINDURCH_RAND_M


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
                   ausschliessen: Sequence[Punkt] = (), unterwegs: Optional[Punkt] = None,
                   gier_ankunft: Optional[float] = None, haltepunkte: Sequence[Dict] = (),
                   durchfahrten: Sequence[Dict] = (), form: Drehform = DREHFORM_HALTEBEREICH):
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
    der Platz zum Drehen nur noch knapp reichte.

    gier_ankunft: Mit dieser Blickrichtung kam der schon geplante Weg am
    Parkpunkt an (der Knoten fand die Drehung von dort nicht frei); die Suche
    rechnet dann mit ihr statt mit der Schätzung aus dem Weg.

    haltepunkte (KONZEPT 10.35): vom Menschen gesetzte Punkte mit Blickrichtung
    (haltepunkt.laden). Blickt einer auf eine Engstelle des Wegs (haltepunkt.
    zuordnen), endet die Etappe dort statt am Parkpunkt der Regel, auch vor
    Engstellen ab BREITE_MAX_M und dicht folgenden; mit einem Wendepunkt
    (haltepunkt.einfahrt) führt das letzte Stück gerade auf ihn zu. Taugt er
    gerade nicht (haltepunkt.etappe), gilt für diese Engstelle die Regel, und der
    Befund nennt den Grund (haltepunkt_grund).

    durchfahrten (KONZEPT 10.37): angelernte Wege (durchfahrt.laden). Führt einer durch
    eine Engstelle des Wegs (durchfahrt.zuordnen), endet die Etappe an seinem Anfang;
    park trägt dann den Weg (``weg``) und die Kennung (``durchfahrt``), und den Weg
    hindurch setzt der Knoten als eigene Etappe. Eine Durchfahrt geht dem Haltepunkt
    vor. Taugt sie gerade nicht (durchfahrt.etappe), gelten Haltepunkt und Regel, und
    der Befund nennt den Grund (durchfahrt_grund).

    form: was beim Drehen am Parkpunkt frei sein muss (DREHFORM_HALTEBEREICH heute,
    DREHFORM_KONTUR im Paket Annäherung); mit DREHFORM_KONTUR gilt auch für den Punkt
    hinter der Engstelle die gepolsterte Kontur (dahinter_kontur) statt der
    Aufblähung."""
    neu = tuerweg.neue_hindernisse(kosten, karte)
    if geparkt is not None and geparkt.get('weg'):
        geparkt = None      # die angelernte Etappe setzt der Knoten selbst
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
        if durchfahrten and not _nah(m, ziel):
            from robot_navigation import durchfahrt     # hier: durchfahrt nutzt dieses Modul
            df = durchfahrt.zuordnen(durchfahrten, st)
            if df is not None:
                eintrag['durchfahrt'] = str(df.get('id', ''))
            if df is not None and any(_nah(m, a, 0.25) for a in ausschliessen):
                eintrag['durchfahrt_grund'] = 'Ankunft am Anfang nicht frei'
            elif df is not None:
                park, grund_d = durchfahrt.etappe(karte, neu, df, st, start)
                if park is not None:
                    eintrag['park'] = [round(park['park'][0], 3), round(park['park'][1], 3)]
                    eintrag['hinter'] = [round(park['hinter'][0], 3), round(park['hinter'][1], 3)]
                    teile.append(('planer', von, park['park']))
                    return teile, befund, park
                eintrag['durchfahrt_grund'] = grund_d
        if haltepunkte and not _nah(m, ziel):
            from robot_navigation import haltepunkt     # hier: haltepunkt nutzt dieses Modul
            halt = haltepunkt.zuordnen(haltepunkte, st)
            if halt is not None:
                eintrag['haltepunkt'] = str(halt.get('id', ''))
            if halt is not None and any(_nah(m, a, 0.25) for a in ausschliessen):
                eintrag['haltepunkt_grund'] = 'Ankunft am Haltepunkt nicht frei'
            elif halt is not None:
                park, grund_h = haltepunkt.etappe(karte, neu, halt, st, start, gier_ankunft)
                if park is not None:
                    eintrag['park'] = [round(park['park'][0], 3), round(park['park'][1], 3)]
                    eintrag['hinter'] = [round(park['hinter'][0], 3), round(park['hinter'][1], 3)]
                    wende = park['einfahrt']
                    if wende is not None:
                        eintrag['einfahrt'] = [round(wende[0], 3), round(wende[1], 3)]
                        teile += [('planer', von, wende), ('gerade', wende, park['park'])]
                    else:
                        teile.append(('planer', von, park['park']))
                    return teile, befund, park
                eintrag['haltepunkt_grund'] = grund_h
        grund = None
        tiefe_max = None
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
            park = parkpunkt(karte, neu, m, st['achse'], st['vor'], tiefe_max, weg,
                             st['weg_m'], eintrag, gier_ankunft, form)
            if form.name == DREHFORM_KONTUR.name:
                hinter = dahinter_kontur(kosten, karte, neu, m, st['achse'], st['hinter'])
            else:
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

    def wert(v):
        if v is None or isinstance(v, str):
            return v
        if isinstance(v, (tuple, list, np.ndarray)):
            return [round(float(x), 3) for x in v]
        return round(float(v), 3)
    # der angelernte Weg einer Durchfahrt (weg) steht nur mit seiner Länge im Stand, ihr
    # Laserbild (bild) gar nicht
    return {('wegpunkte' if k == 'weg' else k): (len(v) if k == 'weg' else wert(v))
            for k, v in park.items() if k != 'bild'}

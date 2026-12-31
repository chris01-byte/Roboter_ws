"""Haltepunkt vor einer schwierigen Durchfahrt (KONZEPT 10.35). Regel ohne ROS.

Der Mensch setzt in der App einen Punkt mit Blickrichtung vor eine enge Tür:
Dorthin fährt Amadeus zuerst, dreht in die Blickrichtung und fährt dann
gerade hindurch. Das Wissen über die Wohnung steht damit in den Daten der
Wohnung, nicht im Code (KONZEPT 10.14). Diese Regel prüft einen solchen Punkt
und sagt, ob und warum nicht.

Vorgabe des Projektinhabers (10.35): Der Haltepunkt muss nah an Wänden
setzbar sein. Für ein Fahrziel verlangt die App rundum 0,50 m; hier gilt nur,
was Amadeus wirklich braucht:

1. **Stehen:** Die gepolsterte Kontur berührt in der Blickrichtung nichts.
2. **Durchfahrt voraus:** Geradeaus liegt innerhalb von STRECKE_MAX_M eine
   Engstelle der gespeicherten Karte.
3. **Gerade hindurch:** Der Streifen, den die Kontur geradeaus überstreicht,
   ist bis hinter die Engstelle frei.
4. **Drehen:** Wie weit kann Amadeus am Punkt nach links und rechts drehen,
   ohne dass die Kontur oder der Haltebereich des Kollisionsmonitors etwas
   berührt (dasselbe Rechteck wie beim Einparken)? „Links 90 Grad frei“
   heißt: Er darf mit dem Blick bis 90 Grad nach links gedreht ankommen und
   dreht dann nach rechts zur Durchfahrt. Ohne Platz zum Drehen ist der
   Punkt nur nutzbar, wenn Amadeus schon ausgerichtet ankommt (im Bogen);
   das meldet die Regel, sie verbietet es nicht. Ob die Ankunft einer
   bestimmten Fahrt in den freien Bereich fällt, prüft der Knoten mit der
   tatsächlichen Ankunftsrichtung (einparken.drehung_frei).

``einrasten`` rückt einen grob gesetzten Punkt in die Mitte des freien
Spiels und richtet den Blick aus: Ein Finger auf dem Telefon trifft keine
Durchfahrt auf wenige Zentimeter. ``vorschlagen`` sucht für eine Engstelle
den Punkt auf der Linie durch sie, an dem Amadeus am freiesten drehen kann
(für die App und die Simulation; gesetzt wird er vom Menschen).

In der Fahrt (Knoten ``tuerweg_planer``, Betriebsart einparken): Führt der Weg
des Planers durch eine Engstelle, auf die ein Haltepunkt blickt (``zuordnen``),
endet die Etappe dort statt am Parkpunkt der Regel (``etappe``). Kann Amadeus
am Haltepunkt nicht aus jeder Richtung zur Durchfahrt drehen, fährt er vorher
an einen Wendepunkt mit Platz für eine ganze Drehung und von dort gerade ein
(``einfahrt``). Danach geht es wie beim Einparken gerade hindurch.

Ablage (``laden``, ``speichern``): eine Datei je Karte, benannt nach ihrem
Fingerabdruck, im Ordner der Haltepunkte (``ORDNER_VORGABE``). Ein Haltepunkt
gilt nur für die Karte, auf der er gesetzt wurde.

Die Regel sendet keinen Fahrbefehl und ändert keine Schutzprüfung. Sie rechnet
auf der gespeicherten Karte; während der Fahrt prüfen Regler, Fahrtor und
Kollisionsmonitor wie bei jeder Fahrt.
"""
import json
import math
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from robot_navigation import einparken, tuerweg
from robot_navigation.tuerweg import Gitter

Punkt = Tuple[float, float]

# Kontur wie in nav2_params_real.yaml (footprint und footprint_padding); ein
# Vertragstest hält sie gleich.
KONTUR_VORN_M = 0.31
KONTUR_HINTEN_M = 0.11
KONTUR_HALB_M = 0.23
POLSTER_M = 0.02

# So weit voraus wird die Durchfahrt gesucht: ein Türblatt (bis etwa 1,0 m)
# plus Platz zum Drehen davor, wie TIEFE_WEIT_M beim Einparken, mit Reserve.
STRECKE_MAX_M = 2.5
# So weit hinter der Engstelle muss die gerade Strecke frei sein (wie der
# Vorlaufpunkt des Türwegs): Dort übernimmt wieder der Planer.
HINTER_M = tuerweg.VORLAUF_M
# Drehen: geprüft in Schritten, bis zu einer halben Umdrehung je Seite.
DREH_SCHRITT_GRAD = 5
# Ab so viel freier Drehung nach einer Seite gilt der Punkt als anfahrbar aus
# dieser Richtung (ein Viertel einer Kehre: Amadeus kommt quer zur Tür an).
DREHEN_GENUG_GRAD = 45
# Einrasten: so weit darf der Punkt seitlich rücken und der Blick drehen. Das
# Spiel wird um RASTE_SPIEL_M weiter gemessen, damit die Mitte der Durchfahrt
# auch dann gewinnt, wenn sie am Rand des erlaubten Rückens liegt.
RASTE_SPIEL_M = 0.20
RASTE_QUER_M = 0.20
RASTE_QUER_SCHRITT_M = 0.01
RASTE_GIER_GRAD = 15
RASTE_GIER_SCHRITT_GRAD = 1

# Zuordnung zu einer Engstelle des Wegs: Der Blick des Haltepunkts weicht höchstens
# so weit von der Fahrtrichtung durch die Engstelle ab, seine Linie geht höchstens
# so weit neben ihrer Mitte vorbei, und sie liegt so weit voraus.
ZUORDNUNG_WINKEL_GRAD = 30
ZUORDNUNG_QUER_M = 0.15
ZUORDNUNG_ABSTAND_MIN_M = 0.20
# Steht Amadeus schon so weit hinter dem Haltepunkt, zwischen ihm und der Tür
# (höchstens DAHINTER_QUER_M neben der Linie), gilt der Haltepunkt für diese Fahrt
# nicht mehr (er müsste wenden).
DAHINTER_M = 0.10
DAHINTER_QUER_M = 0.40
# Einfahrt: so lang fährt er vom Wendepunkt gerade auf den Haltepunkt zu
# (mindestens der Vorausblick des Reglers, 0,40 m), in diesen Schritten; die
# Richtung der Einfahrt in Schritten von EINFAHRT_WINKEL_GRAD innerhalb der
# Richtungen, aus denen er am Haltepunkt drehen kann. Näher als EINFAHRT_NAH_M
# am Haltepunkt gestartet, fährt er ohne Einfahrt hin, wenn er aus der Richtung
# vom Start zum Haltepunkt (ab ANKUNFT_RICHTUNG_MIN_M Abstand; näher zählt die
# Richtung, mit der er ankommt) dort zur Durchfahrt drehen kann; sonst mit.
EINFAHRT_MIN_M = 0.40
EINFAHRT_MAX_M = 1.50
EINFAHRT_SCHRITT_M = 0.05
EINFAHRT_WINKEL_GRAD = 10
EINFAHRT_NAH_M = 0.50
ANKUNFT_RICHTUNG_MIN_M = 0.10
# Vorschlag: auf der Linie durch die Engstelle so weit vor ihrer Mitte gesucht.
VORSCHLAG_MIN_M = 0.60
VORSCHLAG_MAX_M = 2.00
VORSCHLAG_SCHRITT_M = 0.10

# Ablage
# Blickrichtung in der Ablage: -π bis π; was durch Runden (App, Vorschlag) bis so weit
# darüber liegt, wird zurückgeführt, nicht abgelehnt.
GIER_RUNDUNG_RAD = 0.01
SCHEMA = 'amadeus_haltepunkte 1'
ORDNER_VORGABE = '~/.local/share/amadeus/haltepunkte'
ANZAHL_MAX = 64
KENNUNG = re.compile(r'[A-Za-z0-9_-]{1,40}')
NAME_MAX = 60
DATEI_MAX_BYTES = 256 * 1024
FINGERABDRUCK = re.compile(r'[0-9a-f]{64}')

GUT = 'gut'
NUR_AUSGERICHTET = 'nur ausgerichtet'
STEHT_NICHT = 'steht nicht'
KEINE_DURCHFAHRT = 'keine Durchfahrt voraus'
STREIFT = 'streift'


def winkel(a: float) -> float:
    """Richtung auf -π bis π zurückgeführt."""
    return math.atan2(math.sin(a), math.cos(a))


def _rechteck(vorn: float, hinten: float, halb: float, schritt: float):
    """Punkte eines Rechtecks im Rahmen von Amadeus (x vor, y links), Abtastung im Schritt."""
    xs = np.linspace(-hinten, vorn, int(math.ceil((vorn + hinten) / schritt)) + 1)
    ys = np.linspace(-halb, halb, int(math.ceil(2 * halb / schritt)) + 1)
    return np.meshgrid(xs, ys)


def form_frei(karte: Gitter, punkt: Punkt, gier: float, vorn: float, hinten: float,
              halb: float) -> bool:
    """Berührt das Rechteck an der Lage kein belegtes Feld (auch: unbekannt, außerhalb)?
    Der Rand zählt mit; abgetastet wird im halben Raster."""
    x, y = _rechteck(vorn, hinten, halb, karte.aufl / 2)
    c, s = math.cos(gier), math.sin(gier)
    return not bool(karte.belegt_bei(punkt[0] + c * x - s * y, punkt[1] + s * x + c * y).any())


def stehen_frei(karte: Gitter, punkt: Punkt, gier: float) -> bool:
    """Steht Amadeus an der Lage, ohne mit der gepolsterten Kontur etwas zu berühren?"""
    return form_frei(karte, punkt, gier, KONTUR_VORN_M + POLSTER_M, KONTUR_HINTEN_M + POLSTER_M,
                     KONTUR_HALB_M + POLSTER_M)


def gerade_frei_m(karte: Gitter, punkt: Punkt, gier: float, weit: float) -> float:
    """Wie weit kann Amadeus von der Lage geradeaus fahren (m, höchstens weit), bis die
    gepolsterte Kontur ein belegtes Feld berührt? Der Stand selbst zählt mit: 0 heißt,
    er steht schon nicht frei."""
    schritt = karte.aufl / 2
    halb = KONTUR_HALB_M + POLSTER_M
    hinten, vorn = KONTUR_HINTEN_M + POLSTER_M, KONTUR_VORN_M + POLSTER_M
    laengs = np.linspace(-hinten, weit + vorn, int(math.ceil((weit + vorn + hinten) / schritt)) + 1)
    quer = np.linspace(-halb, halb, int(math.ceil(2 * halb / schritt)) + 1)
    c, s = math.cos(gier), math.sin(gier)
    belegt = karte.belegt_bei(punkt[0] + c * laengs[:, None] - s * quer[None, :],
                              punkt[1] + s * laengs[:, None] + c * quer[None, :]).any(axis=1)
    if not belegt.any():
        return float(weit)
    erster = float(laengs[int(np.argmax(belegt))])
    return max(0.0, min(float(weit), erster - vorn))


def durchfahrt_voraus(karte: Gitter, punkt: Punkt, gier: float) -> Optional[Dict]:
    """Die erste Engstelle der gespeicherten Karte geradeaus vor der Lage (wie beim
    Türweg erkannt), mit Abstand der Mitte (weg_m); None, wenn keine in STRECKE_MAX_M
    liegt."""
    ende = (punkt[0] + STRECKE_MAX_M * math.cos(gier), punkt[1] + STRECKE_MAX_M * math.sin(gier))
    stellen = tuerweg.engstellen(karte, tuerweg.gerade(punkt, ende))
    return stellen[0] if stellen else None


def drehen_frei_grad(karte: Gitter, neu: Optional[Gitter], punkt: Punkt, gier: float,
                     richtung: int) -> int:
    """So viele Grad darf der Blick bei der Ankunft nach links (richtung +1) oder rechts
    (-1) von gier abweichen, und die Drehung von dort nach gier ist frei. Geprüft wie
    beim Einparken und im Knoten (einparken.drehung_frei: Rechteck aus Kontur und
    Haltebereich, mit Rand), in Schritten von DREH_SCHRITT_GRAD, höchstens 180; ab
    einparken.SEKTOR_VOLL_RAD verlangt jene Prüfung den vollen Kreis."""
    zweites = karte if neu is None else neu
    grad = 0
    while grad < 180:
        von = gier + richtung * math.radians(grad + DREH_SCHRITT_GRAD)
        if not einparken.drehung_frei(karte, zweites, punkt, von, gier):
            break
        grad += DREH_SCHRITT_GRAD
    return grad


def spiel_quer_m(karte: Gitter, punkt: Punkt, gier: float, weit: float) -> Tuple[float, float]:
    """Wie weit darf die Lage nach links und rechts rücken (m), und die gerade Strecke
    bleibt bis weit frei? In Schritten von RASTE_QUER_SCHRITT_M, höchstens RASTE_QUER_M."""
    aus = []
    for seite in (1.0, -1.0):
        frei = 0.0
        t = RASTE_QUER_SCHRITT_M
        while t <= RASTE_QUER_M + 1e-9:
            p = (punkt[0] - seite * t * math.sin(gier), punkt[1] + seite * t * math.cos(gier))
            if gerade_frei_m(karte, p, gier, weit) < weit - 1e-9:
                break
            frei = t
            t += RASTE_QUER_SCHRITT_M
        aus.append(frei)
    return aus[0], aus[1]


def pruefen(karte: Gitter, punkt: Punkt, gier: float, neu: Optional[Gitter] = None) -> Dict:
    """Urteil über einen Haltepunkt mit Blickrichtung.

    Rückgabe: urteil (GUT, NUR_AUSGERICHTET, STEHT_NICHT, KEINE_DURCHFAHRT, STREIFT),
    grund (ein Satz für den Menschen, ohne Koordinaten) und die Zahlen dazu:
    breite_m und abstand_m der Durchfahrt, gerade_m (so weit ist geradeaus frei),
    noetig_m (so weit müsste es sein), spiel_links_m, spiel_rechts_m,
    drehen_links_grad, drehen_rechts_grad.
    """
    aus: Dict = {'urteil': STEHT_NICHT, 'grund': ''}
    if not stehen_frei(karte, punkt, gier):
        aus['grund'] = ('Hier steht Amadeus mit dieser Blickrichtung nicht frei: Die Kontur '
                        'berührt eine Wand oder liegt außerhalb der Karte.')
        return aus
    links = drehen_frei_grad(karte, neu, punkt, gier, +1)
    rechts = drehen_frei_grad(karte, neu, punkt, gier, -1)
    aus.update(drehen_links_grad=links, drehen_rechts_grad=rechts)
    stelle = durchfahrt_voraus(karte, punkt, gier)
    if stelle is None:
        aus['urteil'] = KEINE_DURCHFAHRT
        aus['grund'] = (f'Geradeaus liegt innerhalb von {_komma(STRECKE_MAX_M, 1)} m keine enge '
                        'Durchfahrt.')
        return aus
    noetig = stelle['weg_m'] + stelle['hinter'] + HINTER_M
    frei = gerade_frei_m(karte, punkt, gier, noetig)
    aus.update(breite_m=round(stelle['breite'], 2), abstand_m=round(stelle['weg_m'], 2),
               gerade_m=round(frei, 2), noetig_m=round(noetig, 2))
    if frei < noetig - 1e-9:
        aus['urteil'] = STREIFT
        aus['grund'] = (f'Die gerade Strecke durch die Durchfahrt ({_komma(stelle["breite"])} m '
                        f'breit) ist nur {_komma(frei)} m weit frei, nötig sind '
                        f'{_komma(noetig)} m: Punkt seitlich rücken oder den Blick drehen.')
        return aus
    sl, sr = spiel_quer_m(karte, punkt, gier, noetig)
    aus.update(spiel_links_m=round(sl, 2), spiel_rechts_m=round(sr, 2))
    kopf = (f'Gerade durch die Durchfahrt ({_komma(stelle["breite"])} m breit, '
            f'{_komma(stelle["weg_m"])} m voraus), seitliches Spiel links {_komma(sl)} m, rechts '
            f'{_komma(sr)} m.')
    if max(links, rechts) >= DREHEN_GENUG_GRAD:
        aus['urteil'] = GUT
        aus['grund'] = (f'{kopf} Drehen auf der Stelle: Amadeus kann mit dem Blick bis '
                        f'{links} Grad nach links oder bis {rechts} Grad nach rechts gedreht '
                        'ankommen und sich zur Durchfahrt drehen.')
    else:
        aus['urteil'] = NUR_AUSGERICHTET
        aus['grund'] = (f'{kopf} Zum Drehen ist hier kein Platz (links {links}, rechts {rechts} '
                        'Grad): Amadeus müsste schon ausgerichtet ankommen. Weiter weg von der '
                        'Tür setzen.')
    return aus


def einrasten(karte: Gitter, punkt: Punkt, gier: float) -> Optional[Tuple[Punkt, float]]:
    """Rückt einen grob gesetzten Punkt quer zur Blickrichtung und dreht den Blick so,
    dass die gerade Strecke durch die Durchfahrt frei ist und links und rechts gleich
    viel Spiel bleibt. Gesucht wird höchstens RASTE_QUER_M seitlich und RASTE_GIER_GRAD
    im Blick; bei gleichem Spiel gewinnt der Blick längs der Durchfahrt, dann die
    nächste Lage an der Vorgabe. None, wenn es
    in diesem Bereich keine Lage mit gerader Durchfahrt gibt."""
    beste, beste_guete = None, None
    n_gier = RASTE_GIER_GRAD // RASTE_GIER_SCHRITT_GRAD
    n_quer = int(round(RASTE_QUER_M / RASTE_QUER_SCHRITT_M))
    for kg in sorted(range(-n_gier, n_gier + 1), key=abs):
        blick = winkel(gier + math.radians(kg * RASTE_GIER_SCHRITT_GRAD))
        stelle = durchfahrt_voraus(karte, punkt, blick)
        if stelle is None:
            continue
        noetig = stelle['weg_m'] + stelle['hinter'] + HINTER_M
        achse = math.atan2(stelle['achse'][1], stelle['achse'][0])
        schief = round(abs(math.degrees((blick - achse + math.pi) % (2 * math.pi) - math.pi)))
        # je seitlicher Lage einmal prüfen; das Spiel ist dann die Länge des freien Laufs
        n_weit = n_quer + int(round(RASTE_SPIEL_M / RASTE_QUER_SCHRITT_M))
        frei = []
        for kq in range(-n_weit, n_weit + 1):
            t = kq * RASTE_QUER_SCHRITT_M
            p = (punkt[0] - t * math.sin(blick), punkt[1] + t * math.cos(blick))
            frei.append(stehen_frei(karte, p, blick)
                        and gerade_frei_m(karte, p, blick, noetig) >= noetig - 1e-9)
        for kq in range(-n_quer, n_quer + 1):
            nummer = kq + n_weit
            if not frei[nummer]:
                continue
            links = rechts = 0
            while nummer + links + 1 < len(frei) and frei[nummer + links + 1]:
                links += 1
            while nummer - rechts - 1 >= 0 and frei[nummer - rechts - 1]:
                rechts += 1
            # zuerst das kleinere Spiel (mittig), dann der Blick längs der Durchfahrt,
            # dann nah an der Vorgabe
            guete = (min(links, rechts), -schief, -abs(kq))
            if beste_guete is None or guete > beste_guete:
                t = kq * RASTE_QUER_SCHRITT_M
                beste = ((punkt[0] - t * math.sin(blick), punkt[1] + t * math.cos(blick)), blick)
                beste_guete = guete
    return beste


# --- In der Fahrt ------------------------------------------------------------------

def zuordnen(haltepunkte: Sequence[Dict], stelle: Dict) -> Optional[Dict]:
    """Der Haltepunkt, der auf diese Engstelle (Mitte, Achse in Fahrtrichtung) blickt:
    Blick höchstens ZUORDNUNG_WINKEL_GRAD neben der Fahrtrichtung, Linie höchstens
    ZUORDNUNG_QUER_M neben der Mitte, Mitte ZUORDNUNG_ABSTAND_MIN_M bis STRECKE_MAX_M
    voraus. Mehrere: der mit der Linie am nächsten an der Mitte, dann der nähere."""
    mx, my = stelle['mitte']
    ax, ay = stelle['achse']
    grenze = math.cos(math.radians(ZUORDNUNG_WINKEL_GRAD))
    beste, beste_wert = None, None
    for h in haltepunkte:
        ux, uy = math.cos(h['gier']), math.sin(h['gier'])
        if ux * ax + uy * ay < grenze:
            continue
        dx, dy = mx - h['x'], my - h['y']
        laengs = dx * ux + dy * uy
        quer = abs(dx * uy - dy * ux)
        if not (ZUORDNUNG_ABSTAND_MIN_M <= laengs <= STRECKE_MAX_M) or quer > ZUORDNUNG_QUER_M:
            continue
        wert = (round(quer, 3), laengs)
        if beste_wert is None or wert < beste_wert:
            beste, beste_wert = h, wert
    return beste


def einfahrt(karte: Gitter, neu: Optional[Gitter], punkt: Punkt, gier: float,
             links_grad: int, rechts_grad: int) -> Optional[Tuple[Punkt, float]]:
    """Wendepunkt vor dem Haltepunkt und Richtung der Einfahrt, oder None.

    Am Wendepunkt ist Platz für eine ganze Drehung (einparken.platz_bei mindestens
    einparken.DREH_RADIUS_M): Dort darf der Regler aus jeder Richtung des Planers auf
    die Einfahrt drehen. Von dort geht es gerade (Kontur frei, auf der Karte und gegen
    neue Hindernisse) auf den Haltepunkt zu, in einer Richtung, aus der Amadeus am
    Haltepunkt zur Durchfahrt drehen kann (links_grad, rechts_grad aus ``pruefen``).
    Gesucht wird zuerst die Richtung des Haltepunkts selbst, dann wachsende
    Abweichungen; je Richtung die kürzeste Einfahrt."""
    zweites = karte if neu is None else neu
    grenze_links = min(int(links_grad), 90)
    grenze_rechts = min(int(rechts_grad), 90)
    abweichungen = [0]
    k = EINFAHRT_WINKEL_GRAD
    while k <= max(grenze_links, grenze_rechts):
        if k <= grenze_links:
            abweichungen.append(k)
        if k <= grenze_rechts:
            abweichungen.append(-k)
        k += EINFAHRT_WINKEL_GRAD
    laengen = np.arange(EINFAHRT_MIN_M, EINFAHRT_MAX_M + 1e-9, EINFAHRT_SCHRITT_M)
    for grad in abweichungen:
        richtung = gier + math.radians(grad)
        ux, uy = math.cos(richtung), math.sin(richtung)
        for laenge in laengen:
            wende = (punkt[0] - laenge * ux, punkt[1] - laenge * uy)
            # die gerade Strecke vom Wendepunkt bis zum Haltepunkt: Kontur frei
            if gerade_frei_m(karte, wende, richtung, float(laenge)) < laenge - 1e-9:
                continue
            if einparken.platz_bei(karte, zweites, wende) < einparken.DREH_RADIUS_M:
                continue
            if einparken.gerade_frei(karte, zweites, wende, punkt) is not None:
                continue
            return wende, richtung
    return None


def dreht_von(gier_an: float, gier: float, links_grad: int, rechts_grad: int) -> bool:
    """Kann Amadeus, mit gier_an angekommen, am Haltepunkt zur Blickrichtung gier
    drehen? Die Ankunft darf links_grad nach links und rechts_grad nach rechts
    abweichen (aus ``pruefen``)."""
    abweichung = math.degrees(math.atan2(math.sin(gier_an - gier), math.cos(gier_an - gier)))
    return -float(rechts_grad) - 1e-6 <= abweichung <= float(links_grad) + 1e-6


def etappe(karte: Gitter, neu: Optional[Gitter], halt: Dict, stelle: Dict,
           start: Punkt, gier_ankunft: Optional[float] = None) -> Tuple[Optional[Dict], str]:
    """Etappe zum Haltepunkt vor dieser Engstelle -> (park, '') oder (None, Grund).

    park wie beim Einparken (Parkpunkt, Achse, Mitte, Breite, Punkt dahinter), dazu
    die Kennung des Haltepunkts und der Wendepunkt der Einfahrt (oder None). Der
    Punkt dahinter liegt auf der Linie des Haltepunkts, wie weit ``pruefen`` es
    verlangt (bis HINTER_M hinter die Engstelle).

    Einfahrt: ab EINFAHRT_NAH_M Abstand immer, wenn es eine gibt; näher nur, wenn
    Amadeus aus der erwarteten Ankunft nicht zur Durchfahrt drehen kann. Erwartet
    wird gier_ankunft (die tatsächliche Ankunft eines schon geplanten Wegs, vom
    Knoten) oder die Richtung vom Start zum Haltepunkt."""
    punkt, gier = (float(halt['x']), float(halt['y'])), float(halt['gier'])
    ux, uy = math.cos(gier), math.sin(gier)
    dx, dy = start[0] - punkt[0], start[1] - punkt[1]
    weiter = dx * ux + dy * uy                       # so weit ist der Start schon voraus
    bis_mitte = (stelle['mitte'][0] - punkt[0]) * ux + (stelle['mitte'][1] - punkt[1]) * uy
    if DAHINTER_M < weiter <= bis_mitte and abs(dx * uy - dy * ux) <= DAHINTER_QUER_M:
        return None, 'Start zwischen Haltepunkt und Engstelle'
    urteil = pruefen(karte, punkt, gier, neu)
    if urteil['urteil'] not in (GUT, NUR_AUSGERICHTET):
        return None, f'Haltepunkt {urteil["urteil"]}'
    noetig = urteil['noetig_m']
    hinter = (punkt[0] + noetig * ux, punkt[1] + noetig * uy)
    if neu is not None and einparken.gerade_frei(karte, neu, punkt, hinter) is not None:
        return None, 'neues Hindernis vor dem Haltepunkt'
    wende = None
    links, rechts = urteil['drehen_links_grad'], urteil['drehen_rechts_grad']
    abstand = math.hypot(punkt[0] - start[0], punkt[1] - start[1])
    gier_an = gier_ankunft
    if gier_an is None and abstand >= ANKUNFT_RICHTUNG_MIN_M:
        gier_an = math.atan2(punkt[1] - start[1], punkt[0] - start[0])
    direkt = gier_an is None or dreht_von(gier_an, gier, links, rechts)
    if abstand >= EINFAHRT_NAH_M or not direkt:
        ein = einfahrt(karte, neu, punkt, gier, links, rechts)
        if ein is not None:
            wende = ein[0]
    return {'park': punkt, 'achse': (ux, uy), 'mitte': tuple(stelle['mitte']),
            'breite': float(stelle['breite']), 'hinter': hinter,
            'haltepunkt': str(halt.get('id', '')), 'einfahrt': wende}, ''


def vorschlagen(karte: Gitter, stelle: Dict) -> Optional[Tuple[Punkt, float, Dict]]:
    """Vorschlag für die Engstelle (Mitte, Achse in Fahrtrichtung): auf der Linie durch
    sie, VORSCHLAG_MIN_M bis VORSCHLAG_MAX_M vor ihrer Mitte, eingerastet, der Punkt mit
    dem Urteil GUT und der freiesten Drehung (Summe beider Seiten, je höchstens 90 Grad);
    bei Gleichstand der nähere. None, wenn es dort keinen gibt."""
    mx, my = stelle['mitte']
    ax, ay = stelle['achse']
    gier = math.atan2(ay, ax)
    beste, beste_wert = None, None
    for abstand in np.arange(VORSCHLAG_MIN_M, VORSCHLAG_MAX_M + 1e-9, VORSCHLAG_SCHRITT_M):
        e = einrasten(karte, (mx - abstand * ax, my - abstand * ay), gier)
        if e is None:
            continue
        p, g = e
        r = pruefen(karte, p, g)
        if r['urteil'] != GUT:
            continue
        wert = (min(r['drehen_links_grad'], 90) + min(r['drehen_rechts_grad'], 90), -abstand)
        if beste_wert is None or wert > beste_wert:
            beste, beste_wert = (p, g, r), wert
    return beste


# --- Ablage -------------------------------------------------------------------------

class AblageFehler(ValueError):
    """Die Datei der Haltepunkte passt nicht (Format, Karte, Größe)."""


def datei_fuer(ordner, fingerabdruck: str) -> Path:
    """Pfad der Datei für die Karte mit diesem Fingerabdruck."""
    if not isinstance(fingerabdruck, str) or not FINGERABDRUCK.fullmatch(fingerabdruck):
        raise AblageFehler('Fingerabdruck der Karte ungültig')
    return Path(os.path.expanduser(str(ordner))) / f'{fingerabdruck}.json'


def eintrag_pruefen(eintrag) -> Dict:
    """Ein Haltepunkt: id (Buchstaben, Ziffern, _ und -), name (Text), x, y (endlich),
    gier (-π bis π; bis GIER_RUNDUNG_RAD darüber zurückgeführt). Rückgabe nur mit diesen
    Schlüsseln."""
    if not isinstance(eintrag, dict):
        raise AblageFehler('Haltepunkt ist kein Objekt')
    kennung = eintrag.get('id')
    if not isinstance(kennung, str) or not KENNUNG.fullmatch(kennung):
        raise AblageFehler('Haltepunkt: id fehlt oder ist ungültig')
    name = eintrag.get('name', '')
    if not isinstance(name, str) or len(name) > NAME_MAX:
        raise AblageFehler(f'Haltepunkt {kennung}: name ungültig')
    werte = {}
    for schluessel in ('x', 'y', 'gier'):
        wert = eintrag.get(schluessel)
        if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
            raise AblageFehler(f'Haltepunkt {kennung}: {schluessel} fehlt oder ist keine Zahl')
        werte[schluessel] = float(wert)
    if abs(werte['gier']) > math.pi + GIER_RUNDUNG_RAD:
        raise AblageFehler(f'Haltepunkt {kennung}: gier außerhalb von -π bis π')
    werte['gier'] = winkel(werte['gier'])
    return {'id': kennung, 'name': name, **werte}


def laden(pfad, fingerabdruck: str) -> List[Dict]:
    """Haltepunkte aus der Datei; keine Datei: leere Liste. Gehört die Datei zu einer
    anderen Karte oder passt das Format nicht: AblageFehler."""
    pfad = Path(pfad)
    if not pfad.exists():
        return []
    if pfad.is_symlink() or not pfad.is_file() or pfad.stat().st_size > DATEI_MAX_BYTES:
        raise AblageFehler('Datei der Haltepunkte ist keine einfache Datei oder zu groß')
    try:
        daten = json.loads(pfad.read_text(encoding='utf-8'))
    except (OSError, ValueError) as fehler:
        raise AblageFehler(f'Datei der Haltepunkte nicht lesbar: {fehler}') from fehler
    if not isinstance(daten, dict) or daten.get('schema') != SCHEMA:
        raise AblageFehler(f'Datei der Haltepunkte: Schema {SCHEMA!r} erwartet')
    if daten.get('fingerabdruck') != fingerabdruck:
        raise AblageFehler('Datei der Haltepunkte gehört zu einer anderen Karte')
    liste = daten.get('haltepunkte')
    if not isinstance(liste, list) or len(liste) > ANZAHL_MAX:
        raise AblageFehler(f'Datei der Haltepunkte: Liste mit höchstens {ANZAHL_MAX} erwartet')
    aus = [eintrag_pruefen(e) for e in liste]
    if len({e['id'] for e in aus}) != len(aus):
        raise AblageFehler('Datei der Haltepunkte: id doppelt')
    return aus


def speichern(pfad, fingerabdruck: str, haltepunkte: Sequence[Dict]) -> None:
    """Schreibt die Haltepunkte (geprüft) atomar: erst eine Nebendatei, dann umbenannt."""
    if not isinstance(fingerabdruck, str) or not FINGERABDRUCK.fullmatch(fingerabdruck):
        raise AblageFehler('Fingerabdruck der Karte ungültig')
    liste = [eintrag_pruefen(e) for e in haltepunkte]
    if len(liste) > ANZAHL_MAX or len({e['id'] for e in liste}) != len(liste):
        raise AblageFehler(f'höchstens {ANZAHL_MAX} Haltepunkte, jede id einmal')
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = pfad.with_name(pfad.name + '.neu')
    neu.write_text(json.dumps({'schema': SCHEMA, 'fingerabdruck': fingerabdruck,
                               'haltepunkte': liste}, ensure_ascii=False, indent=1),
                   encoding='utf-8')
    os.replace(neu, pfad)


def _komma(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')

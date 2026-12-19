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
Durchfahrt auf wenige Zentimeter.

Die Regel sendet keinen Fahrbefehl und ändert keine Schutzprüfung. Sie rechnet
auf der gespeicherten Karte; während der Fahrt prüfen Regler, Fahrtor und
Kollisionsmonitor wie bei jeder Fahrt.
"""
import math
from typing import Dict, Optional, Tuple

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

GUT = 'gut'
NUR_AUSGERICHTET = 'nur ausgerichtet'
STEHT_NICHT = 'steht nicht'
KEINE_DURCHFAHRT = 'keine Durchfahrt voraus'
STREIFT = 'streift'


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
        blick = gier + math.radians(kg * RASTE_GIER_SCHRITT_GRAD)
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


def _komma(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')

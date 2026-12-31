"""Führung am Laserbild vom Anlernen (KONZEPT 10.37, ENTWURF_DURCHFAHRT.md Abschnitt 5).

Regel ohne ROS. Beim Anlernen einer Durchfahrt merkt sich Amadeus, was der Laser
entlang des Wegs sah: das Laserbild, eine Punktwolke im selben Rahmen wie der
angelernte Weg. In der Fahrt legt er das, was der Laser jetzt sieht, auf dieses
Bild und weiß so, wo er zum angelernten Weg steht, unabhängig davon, wie genau
die Lokalisierung auf der Karte gerade ist und wie gut die Karte die Tür trifft
(gemessen in Stufe D-1, KONZEPT 2.41: Die Lokalisierung lag 2 bis 5 cm daneben,
auf erfundenen Grundrissen bis 11 cm; das war der größte Fehler).

Ausrichten: Punkt-zu-Linie (jeder Laserpunkt an die Wand, zu der er gehört; längs
einer Wand bleibt die Schätzung, quer dazu wird berichtigt). Punkte, die zu nichts
im Bild passen (ein Mensch, eine Kiste), zählen nicht mit. Passt zu wenig, gilt
die Ausrichtung nicht.

Korridor: Liegt in dem Streifen, den die Kontur auf dem angelernten Weg
überstreicht, etwas, das der Laser jetzt sieht? Das prüft die Fahrt vor dem
Einfahren und unterwegs. Es ersetzt keine Schutzprüfung (Regler, Fahrtor und
Kollisionsmonitor bleiben), es entscheidet nur, ob es einen Weg gibt.
"""
import math
from typing import Dict, Iterable, Optional, Sequence, Tuple

import numpy as np
from scipy.spatial import cKDTree

from robot_navigation import haltepunkt

Lage = Tuple[float, float, float]

# Das Bild: ein Punkt je Feld von BILD_RASTER_M, nur Treffer bis BILD_REICHWEITE_M
# (nahe Wände zählen; ferne Treffer streuen mehr und ändern sich eher).
BILD_RASTER_M = 0.02
BILD_REICHWEITE_M = 3.0
BILD_PUNKTE_MAX = 8000
BILD_PUNKTE_MIN = 100
# Normale je Bildpunkt aus so vielen Nachbarn (Hauptachsen).
NORMALEN_NACHBARN = 8
# Ausrichten: höchstens so viele Laserpunkte (gleichmäßig ausgedünnt); ein Paar zählt
# bis zu diesem Abstand, von Durchgang zu Durchgang enger; am Ende „passt“ ein Punkt
# bis PASST_M.
SCAN_PUNKTE_MAX = 500
PAAR_MAX_M = (0.25, 0.18, 0.12, 0.08, 0.06)
DURCHGAENGE = 15
PASST_M = 0.05
# Schwach bestimmte Richtungen (längs eines Flurs) bleiben bei der Schätzung: Dämpfung
# je Paar.
DAEMPFUNG = 0.02
# Gilt nur, wenn genug Punkte passen, der Rest klein ist und die Berichtigung in dem
# Bereich bleibt, in dem die Lokalisierung liegen kann (sonst stimmt etwas anderes
# nicht: falsche Stelle, andere Wohnung).
PAARE_MIN = 60
ANTEIL_MIN = 0.50
REST_MAX_M = 0.025
KORREKTUR_MAX_M = 0.25
KORREKTUR_MAX_RAD = math.radians(12.0)
# Korridor: die Kontur plus so viel Rand (Laserrauschen); ab so vielen Punkten darin
# gilt der Weg als belegt (ein einzelner Ausreißer nicht); geprüft, so weit der Laser
# verlässlich sieht.
KORRIDOR_RAND_M = 0.01
KORRIDOR_PUNKTE_MIN = 3
KORRIDOR_WEIT_M = 2.5


class Bild:
    """Laserbild einer Durchfahrt: Punkte, Suchbaum und Normalen (einmal gerechnet)."""

    def __init__(self, punkte):
        self.punkte = np.asarray(punkte, dtype=float).reshape(-1, 2)
        if len(self.punkte) < BILD_PUNKTE_MIN:
            raise ValueError(f'Laserbild mit {len(self.punkte)} Punkten (mindestens '
                             f'{BILD_PUNKTE_MIN})')
        self.baum = cKDTree(self.punkte)
        k = min(NORMALEN_NACHBARN, len(self.punkte))
        _d, nachbarn = self.baum.query(self.punkte, k=k)
        gruppe = self.punkte[nachbarn]                        # (N, k, 2)
        mitte = gruppe.mean(axis=1, keepdims=True)
        streu = np.einsum('nki,nkj->nij', gruppe - mitte, gruppe - mitte)
        _w, v = np.linalg.eigh(streu)                         # kleinster Eigenwert zuerst
        self.normalen = v[:, :, 0]


def bild_bauen(aufnahmen: Iterable[Tuple[Sequence[float], np.ndarray]]) -> np.ndarray:
    """Laserbild aus Aufnahmen entlang des Wegs: je Aufnahme die Lage (x, y, gier von
    base_link im Rahmen des angelernten Wegs) und die Laserpunkte im Rahmen von
    base_link. Rückgabe: Punkte (N, 2) im Rahmen des Wegs, einer je Feld."""
    felder: Dict[Tuple[int, int], Tuple[float, float]] = {}
    for lage, punkte in aufnahmen:
        p = np.asarray(punkte, dtype=float).reshape(-1, 2)
        p = p[np.hypot(p[:, 0], p[:, 1]) <= BILD_REICHWEITE_M]
        w = in_welt(p, lage)
        for x, y in w:
            felder.setdefault((int(math.floor(x / BILD_RASTER_M)),
                               int(math.floor(y / BILD_RASTER_M))), (float(x), float(y)))
    aus = np.asarray(list(felder.values()), dtype=float).reshape(-1, 2)
    if len(aus) > BILD_PUNKTE_MAX:
        aus = aus[np.linspace(0, len(aus) - 1, BILD_PUNKTE_MAX).astype(int)]
    return aus


def in_welt(punkte, lage: Sequence[float]) -> np.ndarray:
    """Punkte aus dem Rahmen von base_link in den Rahmen, in dem die Lage gilt."""
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    c, s = math.cos(lage[2]), math.sin(lage[2])
    return np.column_stack((lage[0] + c * p[:, 0] - s * p[:, 1],
                            lage[1] + s * p[:, 0] + c * p[:, 1]))


def ausrichten(bild: Bild, punkte_basis, lage: Sequence[float]) -> Dict:
    """Legt die Laserpunkte (Rahmen base_link) auf das Laserbild; lage ist die Schätzung
    (x, y, gier im Rahmen des angelernten Wegs, aus der Lokalisierung).

    Rückgabe: gilt (bool), lage (berichtigt), korrektur_m, korrektur_rad, paare, anteil
    (passende von den Laserpunkten in Reichweite), rest_m (mittlerer Abstand der
    passenden zur Wand) und grund, wenn es nicht gilt."""
    p = np.asarray(punkte_basis, dtype=float).reshape(-1, 2)
    p = p[np.hypot(p[:, 0], p[:, 1]) <= BILD_REICHWEITE_M]
    if len(p) > SCAN_PUNKTE_MAX:
        p = p[np.linspace(0, len(p) - 1, SCAN_PUNKTE_MAX).astype(int)]
    aus: Dict = {'gilt': False, 'lage': tuple(float(v) for v in lage), 'korrektur_m': 0.0,
                 'korrektur_rad': 0.0, 'paare': 0, 'anteil': 0.0, 'rest_m': None, 'grund': ''}
    if len(p) < PAARE_MIN:
        aus['grund'] = 'zu wenige Laserpunkte'
        return aus
    x, y, th = (float(v) for v in lage)
    for nummer in range(DURCHGAENGE):
        grenze = PAAR_MAX_M[min(nummer, len(PAAR_MAX_M) - 1)]
        w = in_welt(p, (x, y, th))
        weit, k = bild.baum.query(w)
        nah = weit <= grenze
        if int(nah.sum()) < PAARE_MIN:
            aus['grund'] = 'passt nicht zum Laserbild'
            return aus
        n = bild.normalen[k[nah]]
        d = w[nah] - bild.punkte[k[nah]]
        rest = np.einsum('ij,ij->i', n, d)
        hebel = w[nah] - np.array([x, y])
        a = np.column_stack((n[:, 0], n[:, 1], -n[:, 0] * hebel[:, 1] + n[:, 1] * hebel[:, 0]))
        m = a.T @ a + DAEMPFUNG * len(rest) * np.diag([1.0, 1.0, 0.05])
        schritt = np.linalg.solve(m, -a.T @ rest)
        x, y, th = x + schritt[0], y + schritt[1], th + schritt[2]
        if (nummer >= len(PAAR_MAX_M) - 1 and math.hypot(schritt[0], schritt[1]) < 3e-4
                and abs(schritt[2]) < 2e-4):
            break
    w = in_welt(p, (x, y, th))
    weit, k = bild.baum.query(w)
    passt = weit <= PASST_M
    paare = int(passt.sum())
    rest = (float(np.abs(np.einsum('ij,ij->i', bild.normalen[k[passt]],
                                   w[passt] - bild.punkte[k[passt]])).mean())
            if paare else None)
    korrektur = math.hypot(x - lage[0], y - lage[1])
    dreh = abs(haltepunkt.winkel(th - lage[2]))
    aus.update(lage=(x, y, haltepunkt.winkel(th)), korrektur_m=korrektur, korrektur_rad=dreh,
               paare=paare, anteil=paare / len(p), rest_m=rest)
    if paare < PAARE_MIN or aus['anteil'] < ANTEIL_MIN:
        aus['grund'] = 'zu wenig passt zum Laserbild'
    elif rest is None or rest > REST_MAX_M:
        aus['grund'] = 'passt nur ungenau zum Laserbild'
    elif korrektur > KORREKTUR_MAX_M or dreh > KORREKTUR_MAX_RAD:
        aus['grund'] = 'Berichtigung zu groß'
    else:
        aus['gilt'] = True
    return aus


def umrechnung(von: Sequence[float], nach: Sequence[float]) -> Tuple[float, float, float]:
    """Starre Umrechnung (dx, dy, dgier) zwischen zwei Rahmen, in denen derselbe Roboter
    zur selben Zeit die Lage ``von`` und ``nach`` hat: Sie bildet Punkte und Lagen aus
    dem Rahmen von ``von`` in den Rahmen von ``nach`` ab (siehe ``anwenden``)."""
    dth = haltepunkt.winkel(nach[2] - von[2])
    c, s = math.cos(dth), math.sin(dth)
    return (nach[0] - (c * von[0] - s * von[1]), nach[1] - (s * von[0] + c * von[1]), dth)


def anwenden(um: Sequence[float], lagen: Sequence[Sequence[float]]) -> list:
    """Lagen (x, y, gier) mit einer Umrechnung aus ``umrechnung`` in den anderen Rahmen."""
    c, s = math.cos(um[2]), math.sin(um[2])
    return [(um[0] + c * lg[0] - s * lg[1], um[1] + s * lg[0] + c * lg[1],
             haltepunkt.winkel(lg[2] + um[2])) for lg in lagen]


def unterschied(a: Sequence[float], b: Sequence[float],
                lage: Sequence[float]) -> Tuple[float, float]:
    """(Weg in m, Winkel in rad), um die zwei Umrechnungen dieselbe Lage verschieden
    abbilden: so weit läge ein Weg, der mit ``a`` gesetzt wurde, dort heute daneben."""
    (ax, ay, ag), (bx, by, bg) = anwenden(a, [lage])[0], anwenden(b, [lage])[0]
    return math.hypot(ax - bx, ay - by), abs(haltepunkt.winkel(ag - bg))


def korridor_belegt(punkte, weg: Sequence[Lage], ab: Optional[Sequence[float]] = None,
                    rand: float = KORRIDOR_RAND_M) -> Optional[int]:
    """Nummer der ersten Lage des Wegs, an der mindestens KORRIDOR_PUNKTE_MIN Laserpunkte
    in der Kontur (plus rand) liegen; None, wenn der Weg frei ist. punkte und weg im
    selben Rahmen. Mit ``ab`` (Ort des Roboters) nur bis KORRIDOR_WEIT_M davon."""
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    w = np.asarray(weg, dtype=float).reshape(-1, 3)
    if not len(p) or not len(w):
        return None
    if ab is not None:
        w_nah = np.hypot(w[:, 0] - ab[0], w[:, 1] - ab[1]) <= KORRIDOR_WEIT_M
    else:
        w_nah = np.ones(len(w), dtype=bool)
    c, s = np.cos(w[:, 2])[:, None], np.sin(w[:, 2])[:, None]
    dx = p[None, :, 0] - w[:, 0][:, None]
    dy = p[None, :, 1] - w[:, 1][:, None]
    vor = c * dx + s * dy
    quer = -s * dx + c * dy
    drin = ((vor <= haltepunkt.KONTUR_VORN_M + rand) & (vor >= -haltepunkt.KONTUR_HINTEN_M - rand)
            & (np.abs(quer) <= haltepunkt.KONTUR_HALB_M + rand))
    belegt = (drin.sum(axis=1) >= KORRIDOR_PUNKTE_MIN) & w_nah
    return int(np.argmax(belegt)) if bool(belegt.any()) else None


def spur(lage: Sequence[float], weg: Sequence[Lage]) -> Tuple[int, float, float]:
    """(Nummer des nächsten Wegpunkts, seitliche Abweichung in m mit Vorzeichen (links
    positiv), Abweichung des Blicks in rad) der Lage vom angelernten Weg."""
    w = np.asarray(weg, dtype=float).reshape(-1, 3)
    k = int(np.argmin(np.hypot(w[:, 0] - lage[0], w[:, 1] - lage[1])))
    quer = (-(lage[0] - w[k, 0]) * math.sin(w[k, 2]) + (lage[1] - w[k, 1]) * math.cos(w[k, 2]))
    return k, float(quer), haltepunkt.winkel(lage[2] - w[k, 2])

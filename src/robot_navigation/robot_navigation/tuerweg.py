"""Türweg: mittig und gerade durch Engstellen der gespeicherten Karte.

Regel ohne ROS (KONZEPT 10.31). Der Knoten ``tuerweg_planer`` fragt den Planer
nach einem Weg und gibt ihn an diese Regel. Sie sucht auf dem Weg Engstellen
**der gespeicherten Karte** (lichte Breite unter ENG_M), bestimmt je Engstelle
Mitte und Achse und ersetzt das Stück durch: Planer bis zum Punkt VOR der
Engstelle auf der Achse, gerade Strecke durch die Mitte bis zum Punkt DAHINTER,
dann wieder Planer. So kommt Amadeus mittig und gerade an; schräg und versetzt
anzukommen war die gemessene Ursache der Halte vor engen Türen (KONZEPT 2.32).

Grundsätze:

- **Nur die gespeicherte Karte bestimmt, was eine Engstelle ist.** Ein
  Hindernis, das nur der Laser sieht (eine Kiste, ein Mensch), macht keine Tür;
  um solche Hindernisse plant weiter allein der Planer (Umfahren, 10.11).
- **Im Zweifel der Weg des Planers.** Die gerade Strecke gilt nur, wenn im
  Streifen, den die gepolsterte Kontur auf ihr überstreicht, weder die
  gespeicherte Karte etwas belegt noch die aktuelle Kostenkarte ein neues
  Hindernis zeigt (eines, das nicht schon zu einer Wand der Karte gehört:
  Der Laser markiert eine Wand nicht genau an ihrer Kante). Sonst, und bei
  jeder Unklarheit
  (keine Karte, kein freier Punkt davor oder dahinter, lange Engstelle),
  bleibt für diese Engstelle der Weg des Planers.
- **Allgemein (KONZEPT 10.14):** kein Wert einer Wohnung. Jede Grenze unten
  nennt ihren Grund aus Amadeus' Maßen, dem Regler oder dem Raster.

Was diese Regel nicht tut: Sie sendet keinen Fahrbefehl und ändert keine
Schutzprüfung. Regler (Konturprüfung), Fahrtor und Kollisionsmonitor prüfen den
Weg wie jeden anderen.
"""
import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

Punkt = Tuple[float, float]

# --- Maße von Amadeus, die die Regel braucht ---------------------------------
# Halbe Breite der Kontur plus Polster des Reglers: 0,23 m + 0,02 m
# (nav2_raumfahrt.yaml, footprint und footprint_padding der lokalen
# Kostenkarte; der Haltebereich des Kollisionsmonitors ist ebenso breit).
# Ein Vertragstest hält den Wert an diesen Dateien fest.
KONTUR_HALB_M = 0.25

# --- Was eine Engstelle ist ---------------------------------------------------
# Lichte Breite, unter der eine Stelle als Engstelle gilt. Über 0,90 m bleiben
# neben der gepolsterten Kontur (0,50 m) je Seite 0,20 m; dort hält der Regler
# auch bei schräger Anfahrt nicht (KONZEPT 2.32: Halte nur unter 0,11 m Rand).
ENG_M = 0.90
# Schmaler als die gepolsterte Kontur ist keine Durchfahrt: Dort ändert die
# Regel nichts (ein Weg des Planers führt dort ohnehin nicht hindurch).
BREITE_MIN_M = 2 * KONTUR_HALB_M
# So weit wird je Seite quer nach einer Wand gesucht: halbe ENG_M plus der
# Versatz, mit dem ein Weg eine Tür schneidet (Türmessung: bis 0,15 m).
QUER_MAX_M = 0.60
# Belegt in der gespeicherten Karte (nav_msgs/OccupancyGrid 0..100, -1 = unbekannt):
# ab diesem Wert; unbekannt und außerhalb zählen als belegt.
KARTE_BELEGT_AB = 65
# Belegt in der aktuellen Kostenkarte (0..100): nur das Hindernis selbst (100).
# 99 heißt „näher als der Kreis des Planers“ und ist kein Hindernis.
KOSTEN_HINDERNIS = 100
# Rauschen des Lasers an einer Wand (STL27L: rund 1 bis 3 cm). Ein belegtes Feld
# der Kostenkarte zählt nur dann als neues Hindernis, wenn es weiter als ein Feld
# der Kostenkarte, ein halbes Feld der Karte und dieses Rauschen von jeder Wand
# der gespeicherten Karte entfernt liegt (neu_abstand_m); näher gehört es zu ihr.
LASER_RAUSCHEN_M = 0.03

# --- Gerade Strecke -----------------------------------------------------------
# Vorlauf vor und hinter der Engstelle, gezählt ab ihrem Anfang und Ende:
# bevorzugt 0,50 m (über dem Zielpunkt des Reglers von 0,40 m: Amadeus steht
# auf der Achse, bevor seine Front die Engstelle erreicht), wenigstens 0,25 m.
VORLAUF_M = 0.50
VORLAUF_MIN_M = 0.25
VORLAUF_SCHRITT_M = 0.05
# Der Punkt davor und dahinter muss in der aktuellen Kostenkarte so frei sein,
# dass der Planer dort einen Weg enden und beginnen lässt.
VORLAUF_KOSTEN_MAX = 60
# Wegpunkte im Abstand des Rasters der gespeicherten Karte
SCHRITT_M = 0.05
# Eine Engstelle, deren Mitte näher an Amadeus oder am Fahrziel liegt, bleibt
# wie geplant: Für Vorlauf (0,50 m) und Ausrichten fehlt der Platz.
ABSTAND_MIN_M = 0.60
# Ist die Engstelle länger als eine tiefe Türlaibung mit Vorraum, ist sie ein
# Flur und bleibt wie geplant. (Krumme Engstellen scheitern an der Prüfung der
# geraden Strecke, kontur_frei.)
ENGSTELLE_LAENGE_MAX_M = 1.2
# Ein Querschnitt darf höchstens so schräg zur Quernormalen des Wegs liegen:
# Der Weg quert eine Tür im Bogen schräg; noch schräger heißt, die beiden
# Hindernisse liegen eher vor und hinter Amadeus als links und rechts.
SCHRAEG_MAX_GRAD = 50
# Die Mitte des Querschnitts muss längs der Fahrt so nah am Wegpunkt liegen:
# drei Felder. In einer schräg im Raster liegenden Laibung springt das engste
# Paar um bis zu eine Felddiagonale je Seite; weiter weg gehört es zu einer
# Stelle, die der Weg noch nicht erreicht oder schon verlassen hat.
LAENGS_MAX_M = 0.15
# Für die Richtung der Achse zählen die Wandstücke neben der Öffnung mit, je
# Seite so weit: sechs Felder mitteln die Stufen einer schräg im Raster
# liegenden Wand heraus (ein Feld Fehler auf 1,3 m sind 2 Grad).
WANDSTUECK_M = 0.30
# Die so verfeinerte Achse gilt nur, wenn sie der ersten Schätzung aus dem
# engsten Paar nicht widerspricht. Deren Fehler ist höchstens ein Feld auf die
# Breite der Öffnung (0,05 m auf 0,50 m: 6 Grad, schräg im Raster 8); weicht
# die Verfeinerung mehr ab, liegt neben der Öffnung etwas anderes als eine
# gerade Wand, und es bleibt bei der ersten Schätzung.
ACHSE_ABWEICHUNG_MAX_GRAD = 10.0
# Größter Umkreis, in dem die Regel belegte Felder um einen Punkt braucht
UMKREIS_MAX_M = 1.0
# Der zusammengesetzte Weg darf höchstens so viel länger sein als der Weg des
# Planers: zweimal der Versatz zur Achse je Engstelle ist üblich; mehr heißt,
# der Planer musste zu einem Vorlaufpunkt einen Umweg nehmen.
UMWEG_FAKTOR = 1.3
UMWEG_FEST_M = 1.0
# Zwei Engstellen dicht hintereinander (ein Gang zwischen Möbeln, eine Tür in
# einer Nische) werden eine, wenn sie in einer Linie liegen: Ihre Achsen und die
# Linie zwischen ihren Mitten weichen höchstens so weit voneinander ab (mehr ist
# eine Kurve, durch die keine gerade Strecke führt). Ob die gerade Strecke dann
# frei ist, prüft kontur_frei wie bei jeder Engstelle.
ZUSAMMEN_WINKEL_GRAD = 15.0
# Länger als zwei tiefe Laibungen mit Vorraum wird eine zusammengefasste
# Engstelle nicht (sonst ist es ein Flur).
ZUSAMMEN_LAENGE_MAX_M = 2 * ENGSTELLE_LAENGE_MAX_M

# Gründe, aus denen eine Engstelle wie geplant bleibt (für Protokoll und Tests)
GRUND_NAH = 'nah an Start oder Ziel'
GRUND_VORLAUF = 'kein freier Punkt davor oder dahinter'
GRUND_BELEGT = 'neues Hindernis auf der geraden Strecke'
GRUND_KARTE = 'gerade Strecke streift die gespeicherte Karte'
GRUND_DICHT = 'Engstellen zu dicht hintereinander'


class Gitter:
    """Belegungsraster (Zeile = y): gespeicherte Karte oder aktuelle Kostenkarte."""

    def __init__(self, daten, breite, hoehe, aufloesung, ox, oy, belegt_ab=KARTE_BELEGT_AB):
        self.d = np.asarray(daten, dtype=np.int16).reshape(int(hoehe), int(breite))
        self.aufl = float(aufloesung)
        self.ox, self.oy = float(ox), float(oy)
        # unbekannt (-1) zählt als belegt
        self.belegt = (self.d >= belegt_ab) | (self.d < 0)
        # mit belegtem Rand, damit ein Fenster um jeden Punkt der Karte passt
        self._rand = int(math.ceil(UMKREIS_MAX_M / self.aufl)) + 2
        self._belegt_mit_rand = np.pad(self.belegt, self._rand, constant_values=True)

    def abstand_zu_belegt(self, x, y) -> np.ndarray:
        """Abstand von den Punkten zur Mitte des nächsten belegten Felds (m); außerhalb 0.
        Die Abstandskarte wird einmal je Gitter gerechnet."""
        if getattr(self, '_abstand', None) is None:
            from scipy.ndimage import distance_transform_edt
            self._abstand = distance_transform_edt(~self.belegt) * self.aufl
        i, j, innen = self._zellen(x, y)
        aus = np.zeros(np.shape(i), dtype=float)
        aus[innen] = self._abstand[j[innen], i[innen]]
        return aus

    def belegte_mitten_um(self, x: float, y: float, radius: float):
        """Mitten der belegten Felder (auch: unbekannt, außerhalb) im Umkreis
        (höchstens UMKREIS_MAX_M): (dx, dy) relativ zu (x, y). Außerhalb der
        Karte mit Rand: None."""
        n = int(math.ceil(min(radius, UMKREIS_MAX_M) / self.aufl)) + 1
        i0 = int(math.floor((x - self.ox) / self.aufl))
        j0 = int(math.floor((y - self.oy) / self.aufl))
        r = self._rand
        if not (-r + n <= i0 < self.d.shape[1] + r - n and -r + n <= j0 < self.d.shape[0] + r - n):
            return None
        fenster = self._belegt_mit_rand[j0 + r - n:j0 + r + n + 1, i0 + r - n:i0 + r + n + 1]
        jj, ii = np.nonzero(fenster)
        dx = self.ox + (i0 - n + ii + 0.5) * self.aufl - x
        dy = self.oy + (j0 - n + jj + 0.5) * self.aufl - y
        nah = dx * dx + dy * dy <= radius * radius
        return dx[nah], dy[nah]

    def _zellen(self, x, y):
        i = np.floor((np.asarray(x, dtype=float) - self.ox) / self.aufl).astype(int)
        j = np.floor((np.asarray(y, dtype=float) - self.oy) / self.aufl).astype(int)
        innen = (i >= 0) & (i < self.d.shape[1]) & (j >= 0) & (j < self.d.shape[0])
        return i, j, innen

    def wert(self, x: float, y: float) -> int:
        """Wert des Felds; außerhalb -1."""
        i, j, innen = self._zellen(x, y)
        return int(self.d[j, i]) if bool(innen) else -1

    def belegt_bei(self, x, y) -> np.ndarray:
        """Belegt (auch: unbekannt, außerhalb) an den Punkten; Felder wie x und y."""
        i, j, innen = self._zellen(x, y)
        aus = np.ones(np.shape(i), dtype=bool)
        aus[innen] = self.belegt[j[innen], i[innen]]
        return aus


def neu_abtasten(punkte: Sequence[Punkt], schritt: float = SCHRITT_M) -> List[Punkt]:
    """Punkte entlang des Wegs im festen Abstand; der letzte Punkt bleibt."""
    aus = [(float(punkte[0][0]), float(punkte[0][1]))]
    rest = 0.0
    for a, b in zip(punkte, punkte[1:]):
        ax, ay = a
        bx, by = b
        laenge = math.hypot(bx - ax, by - ay)
        if laenge <= 0.0:
            continue
        s = schritt - rest
        while s <= laenge:
            aus.append((ax + (bx - ax) * s / laenge, ay + (by - ay) * s / laenge))
            s += schritt
        rest = laenge - (s - schritt)
    if math.hypot(aus[-1][0] - punkte[-1][0], aus[-1][1] - punkte[-1][1]) > 1e-6:
        aus.append((float(punkte[-1][0]), float(punkte[-1][1])))
    return aus


def weglaenge(punkte: Sequence[Punkt]) -> float:
    return float(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(punkte, punkte[1:])))


def querschnitt_bei(karte: Gitter, x: float, y: float, tx: float, ty: float):
    """Engster Querschnitt am Wegpunkt (x, y) mit Fahrrichtung (tx, ty): (Breite,
    linkes Feld, rechtes Feld) oder None.

    Die Gerade durch den Wegpunkt längs der Fahrt teilt die belegten Felder im
    Umkreis QUER_MAX_M in linke und rechte. Der Querschnitt ist das Paar aus
    einem linken und einem rechten Feld mit dem kleinsten Abstand (Feldmitten;
    die lichte Breite ist der Abstand minus ein Feld). So findet jeder Wegpunkt
    nahe einer Tür dieselben beiden Pfosten, auch wenn die Wand nur ein Feld
    dünn ist, schräg im Raster liegt oder an einem Pfosten eine Seitenwand
    weiterläuft. Sind mehrere Paare gleich eng (Laibung, Gang), gilt das, dessen
    Mitte längs der Fahrt dem Wegpunkt am nächsten liegt.

    Als Querschnitt gilt das Paar nur, wenn es etwa quer zur Fahrt liegt
    (SCHRAEG_MAX_GRAD) und seine Mitte längs der Fahrt nah am Wegpunkt
    (LAENGS_MAX_M)."""
    um = karte.belegte_mitten_um(x, y, QUER_MAX_M)
    if um is None:
        return None
    dx, dy = um
    seite = tx * dy - ty * dx                         # > 0: links des Wegs
    links, rechts = seite > 1e-9, seite < -1e-9
    if not links.any() or not rechts.any():
        return None
    lx, ly, rx, ry = dx[links], dy[links], dx[rechts], dy[rechts]
    vx, vy = lx[:, None] - rx[None, :], ly[:, None] - ry[None, :]
    abstand = np.hypot(vx, vy)
    kleinster = float(abstand.min())
    if kleinster - karte.aufl >= ENG_M:
        return None
    # unter den gleich engen Paaren das nächste längs der Fahrt
    voraus = ((lx[:, None] + rx[None, :]) * tx + (ly[:, None] + ry[None, :]) * ty) / 2
    wahl = np.where(abstand <= kleinster + karte.aufl / 2, np.abs(voraus), np.inf)
    kl, kr = np.unravel_index(int(np.argmin(wahl)), wahl.shape)
    a = float(abstand[kl, kr])
    if a <= 0.0 or abs(float(voraus[kl, kr])) > LAENGS_MAX_M:
        return None
    if abs(float(vx[kl, kr]) * tx + float(vy[kl, kr]) * ty) / a > math.sin(
            math.radians(SCHRAEG_MAX_GRAD)):
        return None
    return (a - karte.aufl, (x + float(lx[kl]), y + float(ly[kl])),
            (x + float(rx[kr]), y + float(ry[kr])))


def _richtung(p: Sequence[Punkt], i: int, j: int) -> Punkt:
    a, b = p[max(i - 1, 0)], p[min(j + 1, len(p) - 1)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    return dx / n, dy / n


def tiefe_der_engstelle(karte: Gitter, mitte, quer, achse, breite: float):
    """(vor, hinter): wie weit die Engstelle längs der Achse vor und hinter der
    Mitte reicht (Laibung einer dicken Wand, Schrank neben einer Wand).

    Gezählt wird die Schicht belegter Felder an jedem Rand der Öffnung (ein
    Feld um den Rand): je Seite der zusammenhängende Lauf längs der Achse um
    die Mitte. Eng ist die Stelle, wo beide Seiten stehen; läuft eine Seite
    weiter (Seitenwand an einem Pfosten), zählt die kürzere."""
    nichts = (0.0, 0.0)
    um = karte.belegte_mitten_um(mitte[0], mitte[1], UMKREIS_MAX_M)
    if um is None:
        return nichts
    dx, dy = um
    q = dx * quer[0] + dy * quer[1]
    s = dx * achse[0] + dy * achse[1]
    rand = breite / 2 + karte.aufl / 2                # Feldmitten am Rand der Öffnung

    def lauf(werte):
        if not len(werte):
            return None
        werte = np.sort(werte)
        k = int(np.argmin(np.abs(werte)))
        if abs(float(werte[k])) > 1.5 * karte.aufl:
            return None
        von = bis = k
        while von > 0 and werte[von] - werte[von - 1] <= 1.5 * karte.aufl:
            von -= 1
        while bis + 1 < len(werte) and werte[bis + 1] - werte[bis] <= 1.5 * karte.aufl:
            bis += 1
        return float(werte[von]), float(werte[bis])

    links = lauf(s[np.abs(q - rand) <= karte.aufl])
    rechts = lauf(s[np.abs(q + rand) <= karte.aufl])
    if links is None or rechts is None:
        return nichts
    von, bis = max(links[0], rechts[0]), min(links[1], rechts[1])
    if von > bis:
        return nichts
    return max(0.0, -von), max(0.0, bis)


def achse_verfeinern(karte: Gitter, mitte, quer, achse, vor: float, hinter: float,
                     breite: float, bezug=None):
    """Querrichtung (Einheitsvektor von rechts nach links) aus den Wandstücken
    neben der Öffnung, oder die übergebene, wenn sie nicht dazu passen: wenn
    das Ergebnis mehr als ACHSE_ABWEICHUNG_MAX_GRAD von bezug abweicht (der
    Schätzung aus dem engsten Paar; ohne Angabe von quer).

    Betrachtet werden die belegten Felder in einem Band quer durch die Stelle
    (längs so tief wie die Engstelle plus ein Feld je Ende, quer bis
    WANDSTUECK_M hinter jeden Rand). Die Linie vom Schwerpunkt der linken zu
    dem der rechten Felder ist die Querrichtung: Bei einer geraden Wand liegt
    jeder Schwerpunkt auf ihrer Mittellinie, gleich wie dünn sie ist und wie sie
    im Raster liegt.

    Gemessen an erfundenen Wänden in allen Lagen im Raster (test_tuerweg.py):
    Fehler der Achse meist unter 1,5 Grad, höchstens 6. Bekannte Grenze: Läuft
    an einem Pfosten eine Wand längs der Durchfahrt weiter (Tür in der
    Raumecke), zieht sie den Schwerpunkt ihrer Seite mit; der Fehler liegt dann
    meist unter 7 Grad, höchstens bei 11. Weil die Gerade durch die Mitte der
    Öffnung geht, kostet ein Achsfehler von 10 Grad in einer 0,20 m tiefen
    Laibung weniger als 2 cm Rand (halbe Tiefe mal Tangens)."""
    weit = breite / 2 + karte.aufl + WANDSTUECK_M
    tief = max(vor, hinter) + karte.aufl
    um = karte.belegte_mitten_um(mitte[0], mitte[1], math.hypot(weit, tief))
    if um is None:
        return quer
    dx, dy = um
    q = dx * quer[0] + dy * quer[1]
    s = dx * achse[0] + dy * achse[1]
    im_band = ((s >= -vor - karte.aufl) & (s <= hinter + karte.aufl)
               & (np.abs(q) <= weit))
    links, rechts = im_band & (q > 0), im_band & (q < 0)
    if not links.any() or not rechts.any():
        return quer
    vx = float(dx[links].mean() - dx[rechts].mean())
    vy = float(dy[links].mean() - dy[rechts].mean())
    n = math.hypot(vx, vy)
    grenze = math.cos(math.radians(ACHSE_ABWEICHUNG_MAX_GRAD))
    bezug = quer if bezug is None else bezug
    if n <= 0.0 or (vx * bezug[0] + vy * bezug[1]) / n < grenze:
        return quer
    return vx / n, vy / n


def engstellen(karte: Gitter, weg: Sequence[Punkt]) -> List[Dict]:
    """Engstellen der gespeicherten Karte entlang des Wegs, in Fahrrichtung.

    Je Stelle: Mitte, Achse (Einheitsvektor in Fahrrichtung), Breite des
    engsten Querschnitts, Tiefe längs der Achse vor und hinter der Mitte und
    die Lage der Mitte auf dem Weg (weg_m, Bogenlänge). Lange Engstellen (Flur)
    und Stellen unter BREITE_MIN_M fehlen in der Liste."""
    p = neu_abtasten(weg)
    if len(p) < 3:
        return []
    quer = [querschnitt_bei(karte, p[i][0], p[i][1], *_richtung(p, i, i))
            for i in range(len(p))]
    eng = [q is not None and q[0] < ENG_M for q in quer]
    stellen, i = [], 0
    while i < len(p):
        if not eng[i]:
            i += 1
            continue
        j = i
        # eine Lücke von einem Punkt (Raster) trennt keine Engstelle
        while j + 1 < len(p) and (eng[j + 1] or (j + 2 < len(p) and eng[j + 2])):
            j += 1
        stellen.append((i, j))
        i = j + 1
    bogen = np.concatenate([[0.0], np.cumsum([math.hypot(b[0] - a[0], b[1] - a[1])
                                              for a, b in zip(p, p[1:])])])
    aus = []
    for i, j in stellen:
        tx, ty = _richtung(p, i, j)
        nummern = [q for q in range(i, j + 1) if eng[q]]
        teil = [quer[q] for q in nummern]
        breite = float(min(c[0] for c in teil))
        if breite < BREITE_MIN_M:
            continue
        links = np.asarray([c[1] for c in teil])
        rechts = np.asarray([c[2] for c in teil])
        lm, rm = links.mean(axis=0), rechts.mean(axis=0)
        abstand = float(np.hypot(*(lm - rm)))
        if abstand <= 0.0:
            continue
        mitte = (lm + rm) / 2
        grob = (float(lm[0] - rm[0]) / abstand, float(lm[1] - rm[1]) / abstand)
        u = grob
        for _durchgang in range(2):
            a = (u[1], -u[0]) if u[1] * tx - u[0] * ty >= 0 else (-u[1], u[0])
            vor, hinter = tiefe_der_engstelle(karte, mitte, u, a, breite)
            u = achse_verfeinern(karte, mitte, u, a, vor, hinter, breite, bezug=grob)
        a = (u[1], -u[0]) if u[1] * tx - u[0] * ty >= 0 else (-u[1], u[0])
        vor, hinter = tiefe_der_engstelle(karte, mitte, u, a, breite)
        if vor + hinter > ENGSTELLE_LAENGE_MAX_M:
            continue                                  # Flur
        # Lage auf dem Weg: der Wegpunkt der Stelle, der der Mitte am nächsten ist
        k = min(nummern, key=lambda q: math.hypot(p[q][0] - mitte[0], p[q][1] - mitte[1]))
        aus.append({'mitte': (float(mitte[0]), float(mitte[1])), 'achse': a,
                    'breite': breite, 'vor': vor, 'hinter': hinter,
                    'weg_m': float(bogen[k])})
    return aus


def vorlaufpunkt(kosten: Gitter, karte: Gitter, mitte: Punkt, achse: Punkt, richtung: float,
                 ausdehnung: float) -> Optional[Punkt]:
    """Freier Punkt auf der Achse vor (richtung -1) oder hinter (+1) der Engstelle:
    bevorzugt VORLAUF_M hinter ihrem Rand, sonst näher bis VORLAUF_MIN_M. Frei
    heißt: in der gespeicherten Karte nicht belegt und in der aktuellen
    Kostenkarte höchstens VORLAUF_KOSTEN_MAX."""
    a = ausdehnung + VORLAUF_M
    while a >= ausdehnung + VORLAUF_MIN_M - 1e-9:
        x = mitte[0] + richtung * a * achse[0]
        y = mitte[1] + richtung * a * achse[1]
        if 0 <= kosten.wert(x, y) <= VORLAUF_KOSTEN_MAX and not bool(karte.belegt_bei(x, y)):
            return x, y
        a -= VORLAUF_SCHRITT_M
    return None


def gerade(a: Punkt, b: Punkt, schritt: float = SCHRITT_M) -> List[Punkt]:
    laenge = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(1, int(math.ceil(laenge / schritt)))
    return [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]


def kontur_frei(hindernisse: Gitter, a: Punkt, b: Punkt, halb: float = KONTUR_HALB_M) -> bool:
    """Liegt auf der geraden Strecke von a nach b kein belegtes Feld in dem
    Streifen, den die Kontur überstreicht (halbe Breite halb je Seite)?
    Abtastung im halben Raster, längs und quer; der Rand zählt mit."""
    laenge = math.hypot(b[0] - a[0], b[1] - a[1])
    if laenge <= 0.0:
        return not bool(hindernisse.belegt_bei(a[0], a[1]))
    ux, uy = (b[0] - a[0]) / laenge, (b[1] - a[1]) / laenge
    schritt = hindernisse.aufl / 2
    s = np.linspace(0.0, laenge, int(math.ceil(laenge / schritt)) + 1)
    q = np.linspace(-halb, halb, int(math.ceil(2 * halb / schritt)) + 1)
    px = a[0] + ux * s[:, None] - uy * q[None, :]
    py = a[1] + uy * s[:, None] + ux * q[None, :]
    return not bool(hindernisse.belegt_bei(px, py).any())


def neu_abstand_m(kosten: Gitter, karte: Gitter) -> float:
    """Abstand zur nächsten Wand der Karte, ab dem ein Feld der Kostenkarte neu ist."""
    return kosten.aufl + karte.aufl / 2 + LASER_RAUSCHEN_M


def neue_hindernisse(kosten: Gitter, karte: Gitter,
                     abstand_m: Optional[float] = None) -> Gitter:
    """Die belegten (und unbekannten) Felder der Kostenkarte, die nicht zu einer Wand der
    gespeicherten Karte gehören (weiter als ``abstand_m`` von jeder, sonst neu_abstand_m),
    als Gitter im Raster der Kostenkarte."""
    if abstand_m is None:
        abstand_m = neu_abstand_m(kosten, karte)
    hoehe, breite = kosten.d.shape
    xs = kosten.ox + (np.arange(breite) + 0.5) * kosten.aufl
    ys = kosten.oy + (np.arange(hoehe) + 0.5) * kosten.aufl
    gx, gy = np.meshgrid(xs, ys)
    weit = karte.abstand_zu_belegt(gx, gy) > abstand_m
    neu = ((kosten.d >= KOSTEN_HINDERNIS) | (kosten.d < 0)) & weit
    return Gitter(np.where(neu, 100, 0).ravel(), breite, hoehe, kosten.aufl, kosten.ox,
                  kosten.oy, belegt_ab=100)


def dicht_folgend(a: Dict, b: Dict) -> bool:
    """Passt zwischen den Engstellen a und b (in Fahrrichtung) nicht der kleinste
    Vorlauf beider? Dann griffen ihre geraden Strecken ineinander."""
    return b['weg_m'] - a['weg_m'] < a['hinter'] + b['vor'] + 2 * VORLAUF_MIN_M


def zusammenfassen(a: Dict, b: Dict) -> Optional[Dict]:
    """Eine Engstelle aus zwei dicht folgenden, wenn sie in einer Linie liegen; sonst None."""
    grenze = math.cos(math.radians(ZUSAMMEN_WINKEL_GRAD))
    aa, ab = a['achse'], b['achse']
    if aa[0] * ab[0] + aa[1] * ab[1] < grenze:
        return None
    vx, vy = b['mitte'][0] - a['mitte'][0], b['mitte'][1] - a['mitte'][1]
    abstand = math.hypot(vx, vy)
    if abstand > 1e-6:
        ux, uy = vx / abstand, vy / abstand
        if min(ux * aa[0] + uy * aa[1], ux * ab[0] + uy * ab[1]) < grenze:
            return None
    else:
        ux, uy = aa
    vor = abstand / 2 + a['vor']
    hinter = abstand / 2 + b['hinter']
    if vor + hinter > ZUSAMMEN_LAENGE_MAX_M:
        return None
    return {'mitte': ((a['mitte'][0] + b['mitte'][0]) / 2, (a['mitte'][1] + b['mitte'][1]) / 2),
            'achse': (ux, uy), 'breite': min(a['breite'], b['breite']), 'vor': vor,
            'hinter': hinter, 'weg_m': (a['weg_m'] + b['weg_m']) / 2,
            'teile': a.get('teile', 1) + b.get('teile', 1)}


def tuerweg_plan(karte: Gitter, kosten: Gitter, weg: Sequence[Punkt], start: Punkt,
                 ziel: Punkt):
    """Teilstücke des Türwegs und, was dabei entschieden wurde.

    Rückgabe (teile, befund). teile ist eine Liste aus ('planer', von, nach)
    und ('gerade', von, nach); von = None heißt jetzige Lage, nach = None heißt
    Fahrziel. Ohne verwertbare Engstelle ist teile None: Der Weg des Planers
    bleibt. befund nennt je Engstelle Breite, Mitte und entweder die Punkte
    davor und dahinter oder den Grund, aus dem sie wie geplant bleibt."""
    hindernisse = neue_hindernisse(kosten, karte)
    stuecke, befund = [], []
    # Dicht folgende Engstellen in einer Linie werden eine (zusammenfassen).
    alle = []
    for st in engstellen(karte, weg):
        if alle and dicht_folgend(alle[-1], st):
            eine = zusammenfassen(alle[-1], st)
            if eine is not None:
                alle[-1] = eine
                continue
        alle.append(st)
    # Was dann noch dicht folgt, bleibt beides wie geplant: Die geraden Strecken
    # griffen ineinander.
    dicht = set()
    for k in range(len(alle) - 1):
        if dicht_folgend(alle[k], alle[k + 1]):
            dicht.update((k, k + 1))
    for k, st in enumerate(alle):
        m = st['mitte']
        eintrag = {'breite_m': round(st['breite'], 3), 'mitte': [round(m[0], 3), round(m[1], 3)]}
        if st.get('teile', 1) > 1:
            eintrag['teile'] = st['teile']
        befund.append(eintrag)
        if k in dicht:
            eintrag['bleibt'] = GRUND_DICHT
            continue
        if (math.hypot(m[0] - start[0], m[1] - start[1]) < ABSTAND_MIN_M
                or math.hypot(m[0] - ziel[0], m[1] - ziel[1]) < ABSTAND_MIN_M):
            eintrag['bleibt'] = GRUND_NAH
            continue
        vor = vorlaufpunkt(kosten, karte, m, st['achse'], -1.0, st['vor'])
        hinter = vorlaufpunkt(kosten, karte, m, st['achse'], 1.0, st['hinter'])
        if vor is None or hinter is None:
            eintrag['bleibt'] = GRUND_VORLAUF
            continue
        if not kontur_frei(karte, vor, hinter):
            eintrag['bleibt'] = GRUND_KARTE
            continue
        if not kontur_frei(hindernisse, vor, hinter):
            eintrag['bleibt'] = GRUND_BELEGT
            continue
        eintrag['vor'] = [round(vor[0], 3), round(vor[1], 3)]
        eintrag['hinter'] = [round(hinter[0], 3), round(hinter[1], 3)]
        stuecke.append((vor, hinter))
    if not stuecke:
        return None, befund
    teile, von = [], None
    for vor, hinter in stuecke:
        teile.append(('planer', von, vor))
        teile.append(('gerade', vor, hinter))
        von = hinter
    teile.append(('planer', von, None))
    return teile, befund


def umweg_zulaessig(weg_planer: Sequence[Punkt], weg_neu: Sequence[Punkt]) -> bool:
    """Ist der zusammengesetzte Weg nicht wesentlich länger als der des Planers?"""
    return weglaenge(weg_neu) <= UMWEG_FAKTOR * weglaenge(weg_planer) + UMWEG_FEST_M

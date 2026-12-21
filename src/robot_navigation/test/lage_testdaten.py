"""Erfundene Grundrisse und gespielte Laserscans fuer die Lagepruefung.

Keine Daten der Wohnung (AGENTS.md, Abschnitt 2, Regel 5). Die Grundrisse
folgen den Rechnungen des Entwurfs Wiederfinden: A mit fuenf Raeumen und
Tueren von 0,66 bis 0,90 m, B mit langem Flur, C ein leerer Raum.
Laser wie am Roboter: 0,245 m vor base_link, 2160 Strahlen, der Mast
verdeckt 146 bis 214 Grad, 1 cm Rauschen.
"""

import math

import numpy as np

LASER_X_M = 0.245
STRAHLEN = 2160
MAST_DEG = (146.0, 214.0)
REICHWEITE_M = 10.0


class Plan:
    def __init__(self, breite, hoehe, raster):
        self.raster = raster
        self.w = int(round(breite / raster))
        self.h = int(round(hoehe / raster))
        self.grid = np.full((self.h, self.w), -1, dtype=np.int16)

    def _box(self, x0, y0, x1, y1):
        c0, c1 = int(round(x0 / self.raster)), int(round(x1 / self.raster))
        r0, r1 = int(round(y0 / self.raster)), int(round(y1 / self.raster))
        return slice(max(r0, 0), min(r1, self.h)), slice(max(c0, 0), min(c1, self.w))

    def raum(self, x0, y0, x1, y1, wand=0.09):
        aussen = self._box(x0 - wand, y0 - wand, x1 + wand, y1 + wand)
        teil = self.grid[aussen]
        teil[teil != 0] = 100
        self.grid[self._box(x0, y0, x1, y1)] = 0

    def frei(self, x0, y0, x1, y1):
        self.grid[self._box(x0, y0, x1, y1)] = 0

    def moebel(self, x0, y0, x1, y1):
        self.grid[self._box(x0, y0, x1, y1)] = 100


def plan_a(raster):
    """Fuenf Raeume, Tueren 0,80 / 0,90 / 0,66 / 0,80 m, Moebel."""
    p = Plan(11.0, 9.0, raster)
    p.raum(0.5, 0.5, 4.5, 4.0)
    p.raum(4.8, 0.5, 6.1, 5.5)
    p.raum(6.4, 0.5, 10.4, 4.7)
    p.raum(0.5, 4.3, 3.1, 7.7)
    p.raum(3.4, 5.8, 10.4, 8.4)
    p.frei(4.5, 1.5, 4.8, 2.3)
    p.frei(6.1, 2.0, 6.4, 2.9)
    p.frei(3.1, 4.6, 4.8, 5.26)
    p.frei(5.0, 5.5, 5.8, 5.8)
    p.moebel(0.5, 0.5, 2.3, 1.1)
    p.moebel(3.9, 2.9, 4.5, 4.0)
    p.moebel(8.2, 0.5, 10.4, 1.4)
    p.moebel(9.8, 3.0, 10.4, 4.7)
    p.moebel(0.5, 6.6, 1.1, 7.7)
    p.moebel(7.0, 7.4, 9.0, 8.4)
    return p.grid


def plan_b(raster):
    """Langer Flur 1,2 x 5,5 m mit vier Tueren, Bad, zwei Zimmer, grosser Raum."""
    p = Plan(10.0, 8.0, raster)
    p.raum(0.5, 0.5, 6.0, 1.7)
    p.raum(0.5, 2.0, 3.0, 6.0)
    p.raum(3.3, 2.0, 5.1, 4.2)
    p.raum(6.3, 0.5, 9.5, 7.0)
    p.raum(3.3, 4.5, 6.0, 7.0)
    p.frei(1.2, 1.7, 1.9, 2.0)
    p.frei(3.8, 1.7, 4.46, 2.0)
    p.frei(6.0, 0.7, 6.3, 1.5)
    p.frei(6.0, 5.2, 6.3, 6.1)
    p.moebel(0.5, 5.2, 1.9, 6.0)
    p.moebel(8.9, 3.0, 9.5, 5.0)
    p.moebel(6.3, 6.2, 7.5, 7.0)
    p.moebel(4.6, 2.0, 5.1, 2.7)
    return p.grid


def plan_c(raster):
    """Leerer Rechteckraum 6 x 5 m."""
    p = Plan(7.0, 6.0, raster)
    p.raum(0.5, 0.5, 6.5, 5.5)
    return p.grid


GRUNDRISSE = {'a': plan_a, 'b': plan_b, 'c': plan_c}


def strahlen(belegt, raster, x, y, winkel, reichweite=REICHWEITE_M,
             schritt=0.01):
    """Reichweite je Strahl in einem Belegungsgitter (inf: nichts getroffen)."""
    h, w = belegt.shape
    n = int(reichweite / schritt)
    d = (np.arange(1, n + 1) * schritt)[None, :]
    px = x + np.cos(winkel)[:, None] * d
    py = y + np.sin(winkel)[:, None] * d
    c = np.floor(px / raster).astype(np.int32)
    r = np.floor(py / raster).astype(np.int32)
    innen = (c >= 0) & (c < w) & (r >= 0) & (r < h)
    treffer = np.zeros(px.shape, dtype=bool)
    treffer[innen] = belegt[r[innen], c[innen]]
    erst = np.argmax(treffer, axis=1)
    return np.where(treffer.any(axis=1), (erst + 1) * schritt, np.inf)


def scan(welt_belegt, raster, lage, rng, rauschen=0.01):
    """Gueltige Laserpunkte im laser_frame (wie global_scan_localizer.scan_points)."""
    x, y, gier = lage
    lx, ly = x + LASER_X_M * math.cos(gier), y + LASER_X_M * math.sin(gier)
    rel = np.arange(STRAHLEN) * (2 * math.pi / STRAHLEN)
    grad = np.degrees(rel)
    sichtbar = ~((grad >= MAST_DEG[0]) & (grad <= MAST_DEG[1]))
    r = strahlen(welt_belegt, raster, lx, ly, gier + rel)
    r = r + rng.normal(0.0, rauschen, r.shape)
    ok = sichtbar & np.isfinite(r) & (r > 0.02)
    return np.column_stack((r[ok] * np.cos(rel[ok]), r[ok] * np.sin(rel[ok])))


def stoerer(karte_belegt, raster, lage, art):
    """Neues in Laserhoehe, das nicht in der Karte steht (Kopie der Welt)."""
    welt = karte_belegt.copy()
    if art == 'keiner':
        return welt
    h, w = welt.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = (xx + 0.5) * raster, (yy + 0.5) * raster
    x, y, gier = lage
    lx, ly = x + LASER_X_M * math.cos(gier), y + LASER_X_M * math.sin(gier)

    def kreis(abstand, richtung, radius):
        mx = lx + abstand * math.cos(gier + richtung)
        my = ly + abstand * math.sin(gier + richtung)
        welt[np.hypot(cx - mx, cy - my) <= radius] = True

    def brett(abstand, breite, tiefe=0.1):
        dx = (cx - lx) * math.cos(gier) + (cy - ly) * math.sin(gier)
        dy = -(cx - lx) * math.sin(gier) + (cy - ly) * math.cos(gier)
        welt[(dx >= abstand) & (dx <= abstand + tiefe)
             & (np.abs(dy) <= breite / 2)] = True

    if art == 'mensch_0.5':
        kreis(0.5, 0.0, 0.17)
    elif art == 'zwei_menschen':
        kreis(0.6, 0.6, 0.2)
        kreis(0.8, -0.9, 0.2)
    elif art == 'schrank_1.2':
        brett(0.6, 1.2, 0.4)
    elif art == 'umstellt':
        for richtung in np.linspace(-2.4, 2.4, 9):
            kreis(0.6, richtung, 0.22)
    # Menschen dicht um Amadeus (Gegenpruefung zu Befund 1: Mehrheitsregel)
    elif art == 'zwei_nah':
        kreis(0.35, 0.9, 0.2)
        kreis(0.35, -0.9, 0.2)
    elif art == 'drei_nah':
        kreis(0.35, 0.0, 0.2)
        kreis(0.4, 1.2, 0.2)
        kreis(0.4, -1.2, 0.2)
    elif art in ('vier_0.5', 'vier_0.6'):
        abstand = float(art[-3:])
        for richtung in (0.45, -0.45, 1.5, -1.5):
            kreis(abstand, richtung, 0.2)
    else:
        raise ValueError(art)
    return welt


def versetzt(lage, abstand, richtung, gier_deg):
    x, y, gier = lage
    return (x + abstand * math.cos(richtung), y + abstand * math.sin(richtung),
            gier + math.radians(gier_deg))


def verstellt(gitter, raster, rng, neu, weg, meide=()):
    """Welt = Karte mit ``neu`` neuen und ``weg`` fehlenden Dingen (Scheiben).

    ``meide``: (x, y, Abstand) bleiben frei von neuen Dingen.
    """
    belegt = gitter == 100
    welt = belegt.copy()
    h, w = welt.shape
    frei_r, frei_c = np.nonzero(gitter == 0)
    belegt_r, belegt_c = np.nonzero(belegt)
    yy, xx = np.mgrid[0:h, 0:w]
    for _ in range(weg):
        i = rng.integers(belegt_r.size)
        radius = rng.uniform(0.10, 0.35) / raster
        welt[(yy - belegt_r[i]) ** 2 + (xx - belegt_c[i]) ** 2
             <= radius * radius] = False
    for _ in range(neu):
        for _ in range(50):
            i = rng.integers(frei_r.size)
            radius = rng.uniform(0.04, 0.25)
            mx, my = (frei_c[i] + 0.5) * raster, (frei_r[i] + 0.5) * raster
            if all(math.hypot(mx - x, my - y) > radius + abstand
                   for x, y, abstand in meide):
                welt[(yy - frei_r[i]) ** 2 + (xx - frei_c[i]) ** 2
                     <= (radius / raster) ** 2] = True
                break
    return welt

"""Türmessung (raumfahrt_tuermessung.py, KONZEPT 10.27): Bausteine ohne ROS."""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
spec = importlib.util.spec_from_file_location('raumfahrt_tuermessung',
                                              HIER / 'raumfahrt_tuermessung.py')
tm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tm)
from raumfahrt_stoerungen import odom_rahmen_start, rahmen_anwenden  # noqa: E402


def rechteck(x0, x1, y0, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], dtype=float)


def test_gepolstert_wie_padfootprint():
    assert tm.GEPOLSTERT == ((-.13, -.25), (.33, -.25), (.33, .25), (-.13, .25))
    assert tm.gepolstert(((1.0, -2.0),), 0.5) == ((1.5, -2.5),)


def test_bresenham_zusammenhaengend_mit_beiden_enden():
    for ende in ((5, 2), (-3, 4), (0, -6), (7, 7)):
        z = tm.bresenham(0, 0, *ende)
        assert z[0] == (0, 0) and z[-1] == ende
        assert all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) == 1 for a, b in zip(z, z[1:]))
        assert len(z) == max(abs(ende[0]), abs(ende[1])) + 1


def test_umriss_nur_der_rand():
    """Wie FootprintCollisionChecker zählt nur der Umriss: eine tödliche Zelle mitten
    unter Amadeus fällt nicht auf, eine unter einer Kante schon."""
    kopf = (0.0, 0.0, 0.0, 0.05, 100, 100)
    zellen = tm.umriss_zellen((2.0, 2.0, 0.0), kopf)
    assert (int(2.1 / 0.05), int(2.0 / 0.05)) not in zellen          # innen
    assert (int(2.33 / 0.05), int(2.0 / 0.05)) in zellen             # Vorderkante
    assert (int(1.87 / 0.05), int(2.25 / 0.05)) in zellen            # hintere linke Ecke
    # gedreht um 90 Grad: Vorderkante liegt jetzt oben
    zellen = tm.umriss_zellen((2.0, 2.0, math.pi / 2), kopf)
    assert (int(2.0 / 0.05), int(2.33 / 0.05)) in zellen


def test_tuer_bezug_vor_der_tuer_von_beiden_seiten():
    tuer = (0.0, 0.70, 1.0, 1.18)                       # Öffnung entlang x, Wand in y
    b, quer, laengs, winkel = tm.tuer_bezug(tuer, (0.30, 0.50, math.pi / 2))
    assert b == pytest.approx(0.70) and quer == pytest.approx(-0.05)
    assert laengs == pytest.approx(-0.59) and winkel == pytest.approx(0.0)
    b, quer, laengs, winkel = tm.tuer_bezug(tuer, (0.40, 1.60, -math.pi / 2 + 0.2))
    assert laengs == pytest.approx(-0.51) and quer == pytest.approx(0.05)
    assert winkel == pytest.approx(0.2)
    # Öffnung entlang y
    b, quer, laengs, winkel = tm.tuer_bezug((2.0, 2.18, 0.0, 0.66), (1.5, 0.40, 0.0))
    assert b == pytest.approx(0.66) and quer == pytest.approx(0.07)
    assert laengs == pytest.approx(-0.59) and winkel == pytest.approx(0.0)


@pytest.mark.parametrize('gier', [0.0, 0.3, -2.5858])
def test_nach_welt_kehrt_den_rahmen_um(gier):
    rahmen = odom_rahmen_start((1.2, -0.7, gier))
    for p in ((0.0, 0.0), (1.5, 2.5), (-3.0, 0.4)):
        o = rahmen_anwenden(rahmen, (*p, 0.0))
        assert tm.nach_welt(rahmen, o[0], o[1]) == pytest.approx(p)


def test_zelle_art_wand_und_rauschen():
    hind = [rechteck(1.0, 1.2, 0.0, 1.0)]
    rahmen = odom_rahmen_start((0.0, 0.0, 0.0))
    kopf = (0.0, 0.0, 0.0, 0.05, 100, 100)
    assert tm.zelle_art((20, 5), kopf, rahmen, hind) == ('wand', 0.0)       # 1,00..1,05
    art, abstand = tm.zelle_art((18, 5), kopf, rahmen, hind)                # 0,90..0,95
    assert art == 'rauschen' and abstand == pytest.approx(0.05, abs=1e-6)


def test_zelle_art_im_gedrehten_gitter():
    """Gitter im Rahmen odom (Startlage gedreht): die Zelle wird in der Welt
    gedreht geprüft."""
    hind = [rechteck(1.0, 1.2, -1.0, 1.0)]
    start = (0.0, 0.0, math.radians(30))
    rahmen = odom_rahmen_start(start)
    kopf = (0.0, -2.0, -2.0, 0.05, 200, 200)
    # Zelle, deren Mitte in der Welt bei (1.1, 0.0) liegt
    o = rahmen_anwenden(rahmen, (1.1, 0.0, 0.0))
    zelle = (int((o[0] + 2.0) / 0.05), int((o[1] + 2.0) / 0.05))
    assert tm.zelle_art(zelle, kopf, rahmen, hind)[0] == 'wand'
    o = rahmen_anwenden(rahmen, (0.8, 0.0, 0.0))
    zelle = (int((o[0] + 2.0) / 0.05), int((o[1] + 2.0) / 0.05))
    art, abstand = tm.zelle_art(zelle, kopf, rahmen, hind)
    assert art == 'rauschen' and 0.12 < abstand < 0.2


def test_episoden():
    halte = [{'t': t} for t in (1.0, 1.5, 2.9, 10.0, 10.1, 12.0)]
    ep = tm.episoden(halte)
    assert [[h['t'] for h in e] for e in ep] == [[1.0, 1.5, 2.9], [10.0, 10.1], [12.0]]


def test_zelle_art_an_einer_ecke_zaehlt_die_drehung():
    """An einer Wandecke hängt das Ergebnis davon ab, wie die Zelle in der Welt
    liegt: Gitter 30 Grad gedreht (Startlage), die Zelle berührt die Ecke; um -30
    Grad gedreht läge sie 9 mm daneben."""
    hind = [rechteck(1.0, 1.2, 0.0, 1.0)]
    rahmen = odom_rahmen_start((0.0, 0.0, math.radians(30)))
    o = rahmen_anwenden(rahmen, (0.991, -0.034, 0.0))
    kopf = (0.0, o[0] - 10.5 * 0.05, o[1] - 10.5 * 0.05, 0.05, 40, 40)
    assert tm.zelle_art((10, 10), kopf, rahmen, hind) == ('wand', 0.0)


@pytest.mark.parametrize('gier', [0.0, 0.7, -2.5858])
def test_lage_nach_welt_kehrt_den_rahmen_um(gier):
    rahmen = odom_rahmen_start((0.4, 1.1, gier))
    for lage in ((0.0, 0.0, 0.0), (1.5, -2.0, 1.2), (-0.3, 0.8, -3.0)):
        o = rahmen_anwenden(rahmen, lage)
        w = tm.lage_nach_welt(rahmen, o)
        assert w[:2] == pytest.approx(lage[:2])
        assert math.cos(w[2] - lage[2]) == pytest.approx(1.0)

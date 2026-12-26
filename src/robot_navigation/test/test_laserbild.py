"""Führung am Laserbild vom Anlernen (KONZEPT 10.37): Regel ohne ROS.

Erfundene Wände als Punkte (keine Wohnungsdaten): ein Flur (y 0,1..2,1) mit einer
Tür bei x 3,0 in der Nordwand, dahinter ein Raum. Der „Laser“ sieht die
Bildpunkte in Reichweite, mit Rauschen."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from robot_navigation import haltepunkt as hp  # noqa: E402
from robot_navigation import laserbild as lb  # noqa: E402


def strecke(a, b, schritt=0.02):
    n = max(2, int(round(math.hypot(b[0] - a[0], b[1] - a[1]) / schritt)) + 1)
    return np.column_stack((np.linspace(a[0], b[0], n), np.linspace(a[1], b[1], n)))


def waende(nur_flur=False):
    teile = [strecke((0.0, 0.1), (6.0, 0.1)), strecke((0.0, 2.1), (2.65, 2.1)),
             strecke((3.35, 2.1), (6.0, 2.1))]
    if not nur_flur:
        teile += [strecke((2.65, 2.1), (2.65, 2.2)), strecke((3.35, 2.1), (3.35, 2.2)),
                  strecke((1.5, 2.2), (2.65, 2.2)), strecke((3.35, 2.2), (4.5, 2.2)),
                  strecke((1.5, 2.2), (1.5, 4.0)), strecke((4.5, 2.2), (4.5, 4.0)),
                  strecke((1.5, 4.0), (4.5, 4.0))]
    return np.vstack(teile)


def laser(lage, punkte, rauschen=0.005, saat=1):
    """Die Punkte in Reichweite, gesehen von der Lage (Rahmen base_link), mit Rauschen."""
    rng = np.random.default_rng(saat)
    d = punkte - np.array(lage[:2])
    nah = np.hypot(d[:, 0], d[:, 1]) <= lb.BILD_REICHWEITE_M
    c, s = math.cos(-lage[2]), math.sin(-lage[2])
    d = d[nah]
    aus = np.column_stack((c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]))
    return aus + rng.normal(0.0, rauschen, aus.shape)


WAHR = (2.6, 1.3, 0.5)


def test_bild_ein_punkt_je_feld_und_nur_in_reichweite():
    w = waende()
    zweite = (3.0, 1.6, 1.5)
    b = lb.bild_bauen([(WAHR, laser(WAHR, w, 0.0)), (zweite, laser(zweite, w, 0.0))])
    felder = {(math.floor(x / lb.BILD_RASTER_M), math.floor(y / lb.BILD_RASTER_M)) for x, y in b}
    assert len(felder) == len(b) > 300
    # jeder Bildpunkt liegt auf einer Wand und war von einer der Lagen in Reichweite
    assert np.abs(b[:, None, :] - w[None, :, :]).sum(axis=2).min(axis=1).max() < 0.02
    nah = np.minimum(np.hypot(b[:, 0] - 2.6, b[:, 1] - 1.3), np.hypot(b[:, 0] - 3.0, b[:, 1] - 1.6))
    assert nah.max() <= lb.BILD_REICHWEITE_M + 1e-6
    with pytest.raises(ValueError):
        lb.Bild(b[:50])


@pytest.mark.parametrize('dx, dy, dth', [(0.04, -0.03, math.radians(2.0)),
                                         (-0.05, 0.05, math.radians(-4.0)),
                                         (0.10, 0.02, math.radians(6.0)), (0.0, 0.0, 0.0)])
def test_ausrichten_findet_die_wahre_lage(dx, dy, dth):
    bild = lb.Bild(waende())
    r = lb.ausrichten(bild, laser(WAHR, waende()), (WAHR[0] + dx, WAHR[1] + dy, WAHR[2] + dth))
    assert r['gilt'], r
    assert math.hypot(r['lage'][0] - WAHR[0], r['lage'][1] - WAHR[1]) < 0.006
    assert abs(hp.winkel(r['lage'][2] - WAHR[2])) < math.radians(0.4)
    assert r['korrektur_m'] == pytest.approx(math.hypot(dx, dy), abs=0.008)
    assert r['anteil'] > 0.9 and r['rest_m'] < 0.01


def test_laengs_eines_flurs_bleibt_die_schaetzung():
    """Nur zwei gerade Wände: Quer wird berichtigt, längs sagt der Laser nichts."""
    w = waende(nur_flur=True)
    w = w[(w[:, 0] < 2.6) | (w[:, 0] > 3.4)]                   # ohne die Türöffnung
    wahr = (1.2, 1.3, 0.2)
    r = lb.ausrichten(lb.Bild(w), laser(wahr, w), (wahr[0] + 0.06, wahr[1] + 0.05, wahr[2] + 0.03))
    assert r['gilt']
    assert abs(r['lage'][1] - wahr[1]) < 0.006                 # quer berichtigt
    assert abs(hp.winkel(r['lage'][2] - wahr[2])) < math.radians(0.4)
    assert r['lage'][0] == pytest.approx(wahr[0] + 0.06, abs=0.015)    # längs unverändert


def test_fremde_punkte_ziehen_die_lage_nicht_mit():
    """Ein Mensch oder eine Kiste im Bild des Lasers (ein Fünftel der Punkte)."""
    bild = lb.Bild(waende())
    scan = laser(WAHR, waende())
    kiste = laser(WAHR, np.vstack([strecke((2.2, 1.0), (2.2, 1.5), 0.005),
                                   strecke((2.2, 1.0), (2.5, 1.0), 0.005)]))
    r = lb.ausrichten(bild, np.vstack([scan, kiste]), (WAHR[0] + 0.04, WAHR[1] - 0.03, WAHR[2]))
    assert r['gilt']
    assert math.hypot(r['lage'][0] - WAHR[0], r['lage'][1] - WAHR[1]) < 0.008
    assert 0.6 < r['anteil'] < 0.9                              # die fremden passen nicht


def test_gilt_nicht_an_der_falschen_stelle_oder_mit_zu_wenig():
    bild = lb.Bild(waende())
    scan = laser(WAHR, waende())
    weit = lb.ausrichten(bild, scan, (WAHR[0] + 1.2, WAHR[1], WAHR[2] + 1.0))
    assert not weit['gilt'] and weit['grund']
    wenig = lb.ausrichten(bild, scan[:40], WAHR)
    assert not wenig['gilt'] and wenig['grund'] == 'zu wenige Laserpunkte'
    # ein ganz anderer Raum (nur eine Wand irgendwo): zu wenig passt
    fremd = lb.ausrichten(bild, laser((0.0, 0.0, 0.0), strecke((1.0, -2.0), (1.0, 2.0))), WAHR)
    assert not fremd['gilt']
    # Berichtigung über der Grenze: gilt nicht, auch wenn es am Ende passt
    gross = lb.ausrichten(bild, scan, (WAHR[0] + 0.24, WAHR[1] + 0.2, WAHR[2]))
    assert not gross['gilt']


def test_umrechnung_zwischen_den_rahmen():
    karte, weg = (2.0, 1.0, 0.3), (2.05, 0.97, 0.34)           # derselbe Roboter, zwei Rahmen
    um = lb.umrechnung(karte, weg)
    assert lb.anwenden(um, [karte])[0] == pytest.approx(weg, abs=1e-9)
    zurueck = lb.umrechnung(weg, karte)
    punkte = [(1.0, 2.0, 1.0), (3.3, -0.4, -2.0)]
    hin = lb.anwenden(um, punkte)
    assert lb.anwenden(zurueck, hin) == [pytest.approx(p, abs=1e-9) for p in punkte]
    # Abstände bleiben (starr)
    assert math.hypot(hin[0][0] - hin[1][0], hin[0][1] - hin[1][1]) == pytest.approx(
        math.hypot(2.3, 2.4), abs=1e-9)
    # dieselbe Umrechnung: kein Unterschied; 2 cm versetzt: 2 cm
    assert lb.unterschied(um, um, karte) == pytest.approx((0.0, 0.0), abs=1e-12)
    um2 = lb.umrechnung(karte, (2.05, 0.99, 0.34))
    assert lb.unterschied(um, um2, karte)[0] == pytest.approx(0.02, abs=1e-9)


def test_korridor_belegt_ab_drei_punkten_in_der_kontur():
    weg = [(1.0 + 0.025 * k, 1.0, 0.0) for k in range(81)]      # 2 m nach Osten
    frei = strecke((0.0, 1.0 + hp.KONTUR_HALB_M + 0.03), (4.0, 1.0 + hp.KONTUR_HALB_M + 0.03))
    assert lb.korridor_belegt(frei, weg) is None                # Wand 3 cm neben der Kontur
    nah = strecke((0.0, 1.0 + hp.KONTUR_HALB_M + 0.005), (4.0, 1.0 + hp.KONTUR_HALB_M + 0.005))
    assert lb.korridor_belegt(nah, weg) == 0                    # im Rand von 1 cm
    kiste = np.array([[2.5, 1.0], [2.5, 1.02], [2.5, 0.98]])
    k = lb.korridor_belegt(kiste, weg)
    assert k is not None and weg[k][0] + hp.KONTUR_VORN_M + lb.KORRIDOR_RAND_M >= 2.5 - 1e-9
    assert weg[k][0] == pytest.approx(2.5 - hp.KONTUR_VORN_M - lb.KORRIDOR_RAND_M, abs=0.03)
    assert lb.korridor_belegt(kiste[:2], weg) is None           # zwei Punkte: Ausreißer
    # hinter dem Roboter zählt nur, was die Kontur noch überstreicht
    hinten = np.array([[0.7, 1.0], [0.7, 1.02], [0.7, 0.98]])
    assert lb.korridor_belegt(hinten, weg) is None
    # nur, so weit der Laser verlässlich sieht
    fern = [(1.0 + 0.025 * k, 1.0, 0.0) for k in range(200)]
    weit_weg = np.array([[5.6, 1.0], [5.6, 1.02], [5.6, 0.98]])
    assert lb.korridor_belegt(weit_weg, fern) is not None
    assert lb.korridor_belegt(weit_weg, fern, ab=(1.0, 1.0)) is None


def test_spur_seite_und_blick():
    weg = [(1.0 + 0.025 * k, 1.0, 0.0) for k in range(81)]
    k, quer, blick = lb.spur((2.0, 1.03, 0.05), weg)
    assert k == 40 and quer == pytest.approx(0.03) and blick == pytest.approx(0.05)
    assert lb.spur((2.0, 0.96, -0.1), weg)[1:] == pytest.approx((-0.04, -0.1))

"""Einparken vor engen Türen (KONZEPT 10.32): Regel ohne ROS.

Erfundene Raster, keine Wohnungsdaten. Grundriss der meisten Fälle: ein Flur
von 1,1 m (y 1,0..2,1) mit einer Tür in der Nordwand (Wand y 2,1..2,2), darüber
ein Raum. Amadeus kommt aus dem Westen den Flur entlang."""
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from robot_navigation import einparken as ep  # noqa: E402
from robot_navigation import tuerweg as tw  # noqa: E402
from test_tuerweg import karte, kosten  # noqa: E402

AUFL = 0.05
START = (0.5, 1.55)
ZIEL = (3.0, 3.3)
TUER_X = 3.0                  # Mitte der Tür


def mitten(d, aufl=AUFL):
    """Mitten der Felder (X[j, i], Y[j, i]) auch für nicht quadratische Raster."""
    ny, nx = d.shape
    return np.meshgrid((np.arange(nx) + 0.5) * aufl, (np.arange(ny) + 0.5) * aufl)


def setze(d, x_von, x_bis, y_von, y_bis, wert):
    X, Y = mitten(d)
    d[(X >= x_von) & (X <= x_bis) & (Y >= y_von) & (Y <= y_bis)] = wert


def flur(breite_tuer=0.70, flur_von=1.0, flur_bis=2.1, groesse=(6.0, 4.0), tuer_x=TUER_X):
    """Flur y flur_von..flur_bis, Südwand darunter, Nordwand flur_bis..+0,1 mit Tür."""
    nx, ny = int(round(groesse[0] / AUFL)), int(round(groesse[1] / AUFL))
    d = np.zeros((ny, nx), dtype=np.int16)
    x = (np.arange(nx) + 0.5) * AUFL
    y = (np.arange(ny) + 0.5) * AUFL
    X, Y = np.meshgrid(x, y)
    d[(Y >= flur_von - 0.1) & (Y <= flur_von)] = 100
    d[Y < flur_von - 0.1] = 100                                     # unter dem Flur: fest
    tuer = (X >= tuer_x - breite_tuer / 2) & (X <= tuer_x + breite_tuer / 2)
    d[(Y >= flur_bis) & (Y <= flur_bis + 0.1) & ~tuer] = 100
    return d


def weg_um_die_ecke(start=START, ziel=ZIEL, tuer_x=TUER_X, flur_mitte=1.55, nord=2.15):
    """Wie ein Planer: den Flur entlang und schräg in die Tür (schneidet die Ecke)."""
    return (tw.gerade(start, (tuer_x - 0.4, flur_mitte))
            + tw.gerade((tuer_x - 0.4, flur_mitte), (tuer_x, nord))[1:]
            + tw.gerade((tuer_x, nord), ziel)[1:])


def plan(d_karte, d_kosten=None, weg=None, start=START, ziel=ZIEL, **kw):
    weg = weg if weg is not None else weg_um_die_ecke(start, ziel)
    return ep.einparken_plan(karte(d_karte), kosten(d_kosten if d_kosten is not None
                                                    else d_karte),
                             weg, start, ziel, **kw)


# --- Grenzen und ihr Grund -----------------------------------------------------------

def test_grenzen_aus_amadeus_massen():
    assert ep.BREITE_MAX_M == pytest.approx(0.80)
    assert ep.DREH_RADIUS_M == pytest.approx(math.hypot(0.43, 0.25) + 0.03)
    # der Drehkreis ist weiter als die Kontur (Ecke vorn 0,31/0,23 plus Polster)
    assert ep.DREH_RADIUS_M > math.hypot(0.31, 0.23) + 0.02
    assert ep.KONTUR_VORN_M == pytest.approx(0.31 + 0.02)


def test_haltebereich_ecke_wie_der_kollisionsmonitor():
    """Vertrag: Die Ecke des Haltebereichs vorn steht in der Einstellung des
    Kollisionsmonitors der Raumfahrt; ändert sie sich, muss der Drehkreis mit."""
    datei = (Path(__file__).resolve().parents[2] / 'robot_bringup' / 'config'
             / 'kollisionsmonitor_raumfahrt.yaml')
    if not datei.exists():
        pytest.skip('robot_bringup nicht im Arbeitsbaum')
    text = datei.read_text(encoding='utf-8')
    block = text[text.index('StopVorne:'):]
    zahlen = [float(z) for z in re.search(r'points:\s*\[([^\]]*)\]', block).group(1).split(',')]
    ecken = list(zip(zahlen[0::2], zahlen[1::2]))
    weitest = max(math.hypot(x, y) for x, y in ecken)
    assert weitest == pytest.approx(math.hypot(*ep.HALTEBEREICH_ECKE_M))


# --- Parkpunkt -------------------------------------------------------------------------

def test_enge_tuer_vom_flur_parkpunkt_auf_der_achse_mit_platz():
    d = flur()
    teile, befund, park = plan(d)
    assert park is not None
    px, py = park['park']
    assert px == pytest.approx(TUER_X, abs=0.03)                 # auf der Achse
    assert 2.15 - 0.70 < py < 2.15 - 0.45                         # im Flur, nicht im Rahmen
    assert park['achse'][1] == pytest.approx(1.0, abs=0.02)       # Achse nach Norden
    assert ep.platz_bei(karte(d), tw.neue_hindernisse(kosten(d), karte(d)),
                        park['park']) >= ep.DREH_RADIUS_M
    # die Etappe endet am Parkpunkt: Planer bis dorthin, sonst nichts
    assert teile == [('planer', None, park['park'])]
    assert befund[0]['park'] and befund[0]['hinter'] and 'bleibt' not in befund[0]
    # dahinter: im Raum auf der Achse
    assert park['hinter'][0] == pytest.approx(TUER_X, abs=0.03) and park['hinter'][1] > 2.2


def test_platz_genau_am_punkt_nicht_an_der_feldmitte():
    # Raum 1,10 m hoch (Wände y 0,9..1,0 und 2,1..2,2): in der Mitte 0,55 m Platz,
    # auch wenn der Punkt nicht auf einer Feldmitte liegt
    d = flur()
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert ep.platz_bei(g, neu, (0.55, 1.5387)) == pytest.approx(0.5387, abs=0.002)
    assert ep.platz_bei(g, neu, (0.55, 1.55)) == pytest.approx(0.55, abs=0.002)
    # außerhalb der Karte: kein Platz
    assert ep.platz_bei(g, neu, (-3.0, 1.55)) == 0.0
    # nichts im Umkreis: so viel wie gesucht
    leer = karte(np.zeros((80, 80), dtype=np.int16))
    assert ep.platz_bei(leer, leer, (2.0, 2.0)) == pytest.approx(tw.UMKREIS_MAX_M)


def test_parkpunkt_mit_dem_meisten_platz_im_flur_die_mitte():
    d = flur()
    _t, _b, park = plan(d)
    # Flur 1,0..2,1: die Mitte liegt bei 1,55; der Punkt mit dem meisten Platz
    # liegt dort, wo Südwand und Türpfosten gleich weit weg sind (nahe der Mitte)
    assert 1.45 <= park['park'][1] <= 1.65


def test_breite_tuer_ohne_einparken():
    teile, befund, park = plan(flur(breite_tuer=1.0))
    assert park is None
    # eine Tür von 1,0 m ist keine Engstelle (ENG_M) oder breit genug
    assert teile is None
    assert all(e.get('bleibt') == ep.GRUND_BREIT for e in befund)


def test_grenze_der_breite():
    _t, befund, park = plan(flur(breite_tuer=0.85))
    assert park is None and befund and befund[0]['bleibt'] == ep.GRUND_BREIT
    _t, befund, park = plan(flur(breite_tuer=0.70))
    assert park is not None


def test_zu_schmaler_flur_kein_platz_zum_drehen():
    # Flur 0,85 m: Drehkreis 0,53 m passt nicht
    d = flur(flur_von=1.25, flur_bis=2.1)
    teile, befund, park = plan(d, weg=weg_um_die_ecke(start=(0.5, 1.67), flur_mitte=1.67),
                               start=(0.5, 1.67))
    assert park is None and teile is None
    tuer = [e for e in befund if e['breite_m'] == pytest.approx(0.70, abs=0.03)]
    assert tuer and tuer[0]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT


def test_neues_hindernis_im_drehkreis_verschiebt_oder_verhindert_den_parkpunkt():
    d = flur()
    k = d.copy()
    setze(k, 2.5, 2.6, 1.3, 1.8, 100)                # Kiste im Flur dicht neben der Achse
    _t, befund, park = plan(d, k)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT
    # Gegenprobe: dieselbe Kiste weit weg stört nicht
    k = d.copy()
    setze(k, 1.0, 1.1, 1.3, 1.8, 100)
    _t, _b, park = plan(d, k)
    assert park is not None


def test_was_der_laser_an_der_wand_markiert_ist_kein_neues_hindernis():
    d = flur()
    k = d.copy()
    # Laser markiert die Südwand eine Zelle zu früh
    setze(k, 0.0, 6.0, 1.0, 1.05, 100)
    _t, _b, park = plan(d, k)
    assert park is not None


def test_neues_hindernis_in_der_tuer_kein_einparken():
    d = flur()
    k = d.copy()
    setze(k, 2.9, 3.0, 2.3, 2.4, 100)               # Kiste gleich hinter der Tür
    teile, befund, park = plan(d, k)
    assert park is None
    assert befund[0]['bleibt'] in (ep.GRUND_BELEGT, ep.GRUND_DAHINTER)


def test_tuer_nah_am_ziel_wie_geplant():
    d = flur()
    ziel = (TUER_X, 2.6)                             # 0,45 m hinter der Tür
    teile, befund, park = plan(d, weg=weg_um_die_ecke(ziel=ziel), ziel=ziel)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_NAH


def test_start_im_rahmen_wie_geplant():
    d = flur()
    start = (TUER_X, 1.95)                           # 0,20 m vor der Mitte
    teile, befund, park = plan(d, weg=tw.gerade(start, ZIEL), start=start)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_NAH


def test_start_nah_vor_der_tuer_parkpunkt_nicht_hinter_ihm():
    d = flur()
    # 0,56 m von der Türmitte, davor und wenig seitlich: eingeparkt, Parkpunkt
    # höchstens so tief wie er selbst
    start = (TUER_X + 0.10, 1.60)
    weg = tw.gerade(start, (TUER_X, 2.15)) + tw.gerade((TUER_X, 2.15), ZIEL)[1:]
    teile, befund, park = plan(d, weg=weg, start=start)
    assert park is not None and teile == [('planer', None, park['park'])]
    tiefe = park['mitte'][1] - park['park'][1]
    assert tiefe <= (park['mitte'][1] - start[1]) + ep.TIEFE_SCHRITT_M + 1e-9
    # 0,40 m davor: kein Platz zum Drehen, der nicht hinter ihm liegt
    start = (TUER_X, 1.75)
    teile, befund, park = plan(d, weg=tw.gerade(start, ZIEL), start=start)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT


def test_nah_vor_der_tuer_auf_dem_weg_zum_parkpunkt_bleibt_er():
    """Neu geplant kurz vor dem Parkpunkt dieser Tür (unterwegs): derselbe Parkpunkt,
    auch wenn er tiefer liegt als Amadeus jetzt steht; ohne unterwegs rückte er."""
    d = flur()
    _t, _b, park = plan(d)
    tiefe_park = park['mitte'][1] - park['park'][1]
    start = (TUER_X - 0.20, park['mitte'][1] - (tiefe_park - 0.06))   # 6 cm näher an der Tür
    weg = tw.gerade(start, (TUER_X, 2.15)) + tw.gerade((TUER_X, 2.15), ZIEL)[1:]
    _t, _b, ohne = plan(d, weg=weg, start=start)
    assert ohne is not None and ohne['park'][1] > park['park'][1] + 0.03     # gerückt
    _t, _b, mit = plan(d, weg=weg, start=start, unterwegs=park['mitte'])
    assert mit['park'] == pytest.approx(park['park'], abs=0.01)
    # eine andere Tür als unterwegs ändert nichts
    _t, _b, andere = plan(d, weg=weg, start=start, unterwegs=(5.0, 2.15))
    assert andere['park'] == pytest.approx(ohne['park'])


@pytest.mark.parametrize('start, erwartet', [
    ((3.0, 1.849), 0.301),                           # knapp TIEFE_MIN_M davor
    ((3.0, 1.90), None),                             # im Rahmen
    ((3.599, 1.80), 0.35),                           # knapp 0,60 m seitlich
    ((3.61, 1.80), None),                            # weiter seitlich
    ((3.0, 2.50), None),                             # dahinter
])
def test_vor_der_tuer(start, erwartet):
    t = ep.vor_der_tuer(start, (3.0, 2.15), (0.0, 1.0))
    if erwartet is None:
        assert t is None
    else:
        assert t == pytest.approx(erwartet)


def test_ausgeschlossene_engstelle_bleibt_wie_geplant():
    d = flur()
    _t, _b, park = plan(d)
    teile, befund, park2 = plan(d, ausschliessen=[park['mitte']])
    assert park2 is None and teile is None
    assert befund[0]['bleibt'] == ep.GRUND_AUSGESCHLOSSEN


# --- zweite Etappe: gerade hindurch ---------------------------------------------------

def test_geparkt_dann_gerade_hindurch_und_weiter_zum_ziel():
    d = flur()
    _t, _b, park = plan(d)
    jetzt = park['park']
    weg = tw.gerade(jetzt, ZIEL)
    teile, befund, park2 = plan(d, weg=weg, start=jetzt, geparkt=park)
    assert park2 is None
    assert teile == [('gerade', None, park['hinter']), ('planer', park['hinter'], None)]
    assert befund[0]['durch'] is True
    assert len(befund) == 1                       # die Tür nur einmal, nicht noch „nah“


def test_geparkt_an_einer_tuer_die_nicht_mehr_auf_dem_weg_liegt():
    d = flur()
    _t, _b, park = plan(d)
    anders = dict(park, mitte=(5.0, 2.15))
    teile, _b, park2 = plan(d, weg=tw.gerade(park['park'], ZIEL), start=park['park'],
                            geparkt=anders)
    # nicht an dieser Tür geparkt: eine neue Etappe zu ihrem Parkpunkt (er steht davor)
    assert park2 is not None and teile == [('planer', None, park2['park'])]


def test_zwei_enge_tueren_nacheinander_je_eine_etappe():
    # Flur mit zwei Türen nach Norden; Ziel im Raum hinter der zweiten; der Weg
    # führt durch die erste in einen Raum, der zur zweiten Tür führt, gibt es hier
    # nicht, darum: Tür im Westen (Einfahrt in den Flur) und Tür im Norden
    d = flur()
    X, Y = mitten(d)
    # Wand quer im Westen des Flurs bei x 1,0..1,1 mit Tür 0,70 m (y 1,2..1,9)
    d[(X >= 1.0) & (X <= 1.1) & (Y > 0.9) & (Y < 2.2) & ~((Y >= 1.2) & (Y <= 1.9))] = 100
    start = (0.3, 1.55)
    weg = (tw.gerade(start, (2.6, 1.55)) + tw.gerade((2.6, 1.55), (3.0, 2.15))[1:]
           + tw.gerade((3.0, 2.15), ZIEL)[1:])
    teile, befund, park = plan(d, weg=weg, start=start)
    assert park is not None and park['mitte'][0] == pytest.approx(1.05, abs=0.05)
    # zweite Etappe: hindurch und bis zum Parkpunkt der zweiten Tür
    jetzt = park['park']
    weg2 = tw.gerade(jetzt, (2.6, 1.55)) + tw.gerade((2.6, 1.55), (3.0, 2.15))[1:] \
        + tw.gerade((3.0, 2.15), ZIEL)[1:]
    teile2, befund2, park2 = plan(d, weg=weg2, start=jetzt, geparkt=park)
    assert park2 is not None and park2['mitte'][0] == pytest.approx(TUER_X, abs=0.05)
    assert teile2 == [('gerade', None, park['hinter']),
                      ('planer', park['hinter'], park2['park'])]


# --- Ankunft, letzter Wegpunkt, geparkt -----------------------------------------------

def test_ankunft_aus_dem_letzten_stueck_des_wegs():
    u = ep.ankunft(tw.gerade((0.0, 0.0), (1.0, 0.0)) + [(1.0, 0.05)], 2.0)
    assert u[0] > 0.98
    u = ep.ankunft(tw.gerade((0.0, 0.0), (0.0, 1.0)), 0.0)
    assert u == pytest.approx((0.0, 1.0))
    # kurzer Weg: vom ersten zum letzten Punkt
    assert ep.ankunft([(0.0, 0.0), (0.1, 0.0)], 2.0) == pytest.approx((1.0, 0.0))
    # kein Weg: die Blickrichtung
    assert ep.ankunft([(1.0, 1.0)], math.pi / 2) == pytest.approx((0.0, 1.0), abs=1e-9)
    assert ep.ankunft([(1.0, 1.0), (1.0, 1.0)], 0.0) == pytest.approx((1.0, 0.0))


def test_zielpunkt_um_die_toleranz_hinter_dem_parkpunkt():
    assert ep.zielpunkt((1.0, 2.0), (1.0, 0.0), 0.15) == pytest.approx((1.15, 2.0))


def test_ankunft_frei_prueft_bis_zur_kontur_vorn():
    d = flur()
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert ep.ankunft_frei(g, neu, (3.0, 1.55), (1.0, 0.0), 0.15)
    # Wand quer im Flur 0,40 m hinter dem Parkpunkt: Kontur vorn am letzten
    # Wegpunkt (0,15 + 0,33 = 0,48 m) läge darin
    setze(d, 3.4, 3.5, 1.0, 2.1, 100)
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert not ep.ankunft_frei(g, neu, (3.0, 1.55), (1.0, 0.0), 0.15)
    # in Gegenrichtung frei
    assert ep.ankunft_frei(g, neu, (3.0, 1.55), (-1.0, 0.0), 0.15)


def test_gier_ohne_drehen_unter_der_grenze_des_reglers():
    # rotate_to_heading_min_angle 0,35 rad im Realprofil
    assert ep.GIER_OHNE_DREHEN_RAD < 0.35 and ep.GIER_OHNE_DREHEN_RAD > 0.15 + 0.05


@pytest.mark.parametrize('lage, erwartet', [
    ((1.0, 2.0, 0.0), True),                       # auf dem letzten Wegpunkt, Achse
    ((0.85, 2.0, 0.1), True),                      # am Parkpunkt (Toleranz davor)
    ((0.79, 2.0, 0.0), False),                     # weiter als Toleranz und Rand
    ((1.0, 2.0, 0.21), False),                     # Winkel zu groß
    ((1.0, 2.0, 2 * math.pi - 0.1), True),         # Winkel über die Grenze von 2 pi
])
def test_ist_geparkt_wie_die_zielpruefung_des_reglers(lage, erwartet):
    assert ep.ist_geparkt(lage, (1.0, 2.0), 0.0, 0.15, 0.15) is erwartet


def test_gier_der_achse_und_als_liste():
    assert ep.gier_der_achse((0.0, 1.0)) == pytest.approx(math.pi / 2)
    assert ep.als_liste(None) is None
    li = ep.als_liste({'park': (1.23456, 2.0), 'breite': 0.70001, 'achse': np.array([0.0, 1.0])})
    assert li == {'park': [1.235, 2.0], 'breite': 0.7, 'achse': [0.0, 1.0]}


def test_kein_freier_punkt_dahinter():
    d = flur()
    k = d.copy()
    setze(k, 2.8, 3.2, 2.25, 2.85, 80)               # teuer (kein Hindernis) hinter der Tür
    teile, befund, park = plan(d, k)
    assert park is None and teile is None
    assert befund[0]['bleibt'] == ep.GRUND_DAHINTER


def vorraum(versatz=0.0):
    """Flur, Nordwand mit Tür bei x 3,0 und 0,4 m dahinter eine zweite Wand mit Tür
    (um versatz in x verschoben)."""
    d = flur()
    X, Y = mitten(d)
    tuer2 = (X >= TUER_X + versatz - 0.35) & (X <= TUER_X + versatz + 0.35)
    d[(Y >= 2.6) & (Y <= 2.7) & ~tuer2] = 100
    return d


def test_zwei_tueren_dicht_in_einer_linie_sind_eine():
    d = vorraum()
    weg = weg_um_die_ecke(ziel=(3.0, 3.4))
    teile, befund, park = plan(d, weg=weg, ziel=(3.0, 3.4))
    assert park is not None and len(befund) == 1
    # eine Engstelle über beide Wände: Mitte dazwischen, dahinter hinter der zweiten
    assert park['mitte'][1] == pytest.approx(2.4, abs=0.06)
    assert park['hinter'][1] > 2.7


def test_zwei_tueren_dicht_versetzt_bleiben_wie_geplant():
    d = vorraum(versatz=0.30)
    weg = (tw.gerade(START, (2.6, 1.55)) + tw.gerade((2.6, 1.55), (3.0, 2.15))[1:]
           + tw.gerade((3.0, 2.15), (3.3, 2.65))[1:] + tw.gerade((3.3, 2.65), (3.3, 3.4))[1:])
    teile, befund, park = plan(d, weg=weg, ziel=(3.3, 3.4))
    assert park is None and teile is None
    assert len(befund) == 2 and all(e['bleibt'] == ep.GRUND_DICHT for e in befund)

"""Einparken vor engen Türen (KONZEPT 10.32): Regel ohne ROS.

Erfundene Raster, keine Wohnungsdaten. Grundriss der meisten Fälle: ein Flur
von 1,1 m (y 1,0..2,1) mit einer Tür in der Nordwand (Wand y 2,1..2,2), darüber
ein Raum. Amadeus kommt aus dem Westen den Flur entlang."""
import json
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


def flur_parkpunkt(breite, befund=None, gier_ankunft=0.0):
    """Parkpunkt vor einer Tür von 0,70 m in einem Flur der Breite, Ankunft den Flur
    entlang (Blick Ost), Drehung nach links zur Tür im Norden."""
    d = flur(flur_von=2.1 - breite, flur_bis=2.1)
    g = karte(d)
    return d, ep.parkpunkt(g, tw.neue_hindernisse(kosten(d), g), (TUER_X, 2.15), (0.0, 1.0),
                           0.05, befund=befund, gier_ankunft=gier_ankunft)


def test_zu_schmaler_flur_kein_platz_zum_drehen():
    # Flur 0,75 m: Was er beim Drehen überstreicht (vorn 0,43 m zur Tür, die rechte
    # vordere Ecke zur Wand gegenüber), passt nicht
    befund = {}
    _d, park = flur_parkpunkt(0.75, befund)
    assert park is None
    assert 0.3 < befund['platz_m'] < ep.DREH_RADIUS_M      # so viel war höchstens frei
    # über die ganze Regel: der Grund steht im Befund der Tür
    d = flur(flur_von=1.35, flur_bis=2.1)
    teile, befund, park = plan(d, weg=weg_um_die_ecke(start=(0.5, 1.72), flur_mitte=1.72),
                               start=(0.5, 1.72), gier_ankunft=0.0)
    assert park is None
    tuer = [e for e in befund if e['breite_m'] == pytest.approx(0.70, abs=0.03)]
    assert tuer and tuer[0]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT and 'platz_m' in tuer[0]


def test_flur_von_neunzig_zentimetern_reicht_zum_drehen():
    # K-6q (KONZEPT 2.38): Der volle Kreis fand hier keinen Punkt; überstrichen
    # wird weniger. Ankunft den Flur entlang, Drehung nach links zur Tür.
    d, park = flur_parkpunkt(0.90)
    assert park is not None
    g, neu = karte(d), tw.neue_hindernisse(kosten(d), karte(d))
    assert ep.platz_bei(g, neu, park) < ep.DREH_RADIUS_M              # der Kreis passte nicht
    assert ep.drehung_frei(g, neu, park, 0.0, math.pi / 2)
    assert not ep.drehung_frei(g, neu, park, None, math.pi / 2)


# --- Was er beim Drehen überstreicht -----------------------------------------------------

def freies_feld(groesse=4.0):
    n = int(round(groesse / AUFL))
    return np.zeros((n, n), dtype=np.int16)


def frei(d, punkt, von, nach):
    g = karte(d)
    return ep.drehung_frei(g, tw.neue_hindernisse(kosten(d), g), punkt, von, nach)


def test_drehbereich_aus_haltebereich_und_kontur():
    assert ep.DREH_VORN_M == pytest.approx(0.43) and ep.DREH_HALB_M == pytest.approx(0.25)
    assert ep.DREH_HINTEN_M == pytest.approx(0.13)
    datei = (Path(__file__).resolve().parents[1] / 'config' / 'nav2_params_real.yaml')
    text = datei.read_text(encoding='utf-8')
    kontur = re.search(r'footprint: "\[\[0\.31, 0\.23\], \[0\.31, -0\.23\], \[-0\.11, -0\.23\], '
                       r'\[-0\.11, 0\.23\]\]"\s+footprint_padding: 0\.02', text)
    assert kontur, 'Kontur oder Polster geändert: DREH_HINTEN_M und DREH_HALB_M nachziehen'


def test_nur_was_er_ueberstreicht_muss_frei_sein():
    p = (2.0, 2.0)
    d = freies_feld()
    setze(d, 2.43, 2.48, 2.13, 2.18, 100)                 # Pfosten im Nordosten, 0,47 m weg
    assert not frei(d, p, 0.0, math.pi / 2)               # von Ost nach Nord: vorn streicht darüber
    assert frei(d, p, math.pi, math.pi / 2)               # von West: vorn bleibt im Westen
    assert not frei(d, p, None, math.pi / 2)              # ohne Ankunft: voller Kreis
    assert frei(freies_feld(), p, 0.0, math.pi / 2)


def test_hinten_braucht_weniger_platz_als_vorn():
    p = (2.0, 2.0)
    d = freies_feld()
    setze(d, 0.0, 4.0, 1.55, 1.65, 100)                   # Wand 0,35 m südlich (Rand 1,65)
    assert frei(d, p, math.radians(60), math.pi / 2)      # Heck zeigt zur Wand: reicht
    assert not frei(d, p, None, math.pi / 2)
    d = freies_feld()
    d[37, 40] = 100                                       # Pfosten 0,13 m genau hinter ihm
    assert not frei(d, p, math.radians(85), math.pi / 2)  # nur das Heck erreicht ihn
    d = freies_feld()
    d[34, 40] = 100                                       # 0,28 m hinter ihm: frei
    assert frei(d, p, math.radians(85), math.pi / 2)
    d = freies_feld()
    setze(d, 0.0, 4.0, 2.35, 2.45, 100)                   # dieselbe Wand vor ihm: reicht nicht
    assert not frei(d, p, math.radians(60), math.pi / 2)


def test_rand_am_ziel_kleiner_als_am_anfang():
    assert ep.SEKTOR_RAND_ZIEL_RAD == pytest.approx(math.radians(10))
    assert ep.SEKTOR_RAND_ZIEL_RAD > 0.15                 # mehr als die Drehtoleranz des Reglers
    p = (2.0, 2.0)
    d = freies_feld()
    d[46, 48] = 100                 # Pfosten 0,425 m östlich, 0,325 m nördlich
    # Drehung von West nach rechts: Die rechte vordere Ecke erreicht ihn erst bei
    # etwa 72 Grad Blick. Ende 90 oder 85 Grad (geprüft bis 80 bzw. 75): frei.
    assert frei(d, p, math.pi, math.radians(90))
    assert frei(d, p, math.pi, math.radians(85))
    assert not frei(d, p, math.pi, math.radians(80))      # geprüft bis 70 Grad
    # gespiegelt, Drehung von Ost nach links: die linke vordere Ecke
    d = freies_feld()
    d[46, 31] = 100                 # Pfosten 0,425 m westlich, 0,325 m nördlich
    assert frei(d, p, 0.0, math.radians(90))
    assert frei(d, p, 0.0, math.radians(95))
    assert not frei(d, p, 0.0, math.radians(100))         # geprüft bis 110 Grad


def test_rand_an_beiden_enden_der_drehung():
    p = (2.0, 2.0)
    # Pfosten rechts vorn, knapp außerhalb der Ankunftslage (Blick Ost): Die
    # vordere rechte Ecke streicht darüber, wenn er 20 Grad weiter rechts blickt
    d = freies_feld()
    setze(d, 2.30, 2.40, 1.60, 1.66, 100)
    assert not frei(d, p, 0.0, math.pi / 2)
    assert ep.SEKTOR_RAND_RAD == pytest.approx(math.radians(20))
    # mit Blick 40 Grad weiter links kommt er dort nicht mehr hin
    assert frei(d, p, math.radians(40), math.pi / 2)


def test_ab_150_grad_gilt_der_volle_kreis():
    p = (2.0, 2.0)
    d = freies_feld()
    setze(d, 1.65, 1.70, 1.65, 1.70, 100)                 # Pfosten im Südwesten, 0,46 m weg
    assert frei(d, p, math.radians(-20), math.pi / 2)     # 110 Grad nach links: weit weg
    assert not frei(d, p, math.radians(-70), math.pi / 2)  # 160 Grad: Richtung unsicher
    assert ep.SEKTOR_VOLL_RAD == pytest.approx(math.radians(150))


def test_ausserhalb_der_karte_nie_frei():
    assert not frei(freies_feld(), (-3.0, 2.0), 0.0, math.pi / 2)


def raum_mit_tuerblatt(tief=2.0, blatt=0.70):
    """Raum y 1,0..1,0+tief unter einer Wand mit Tür bei x 3,0; das offene Türblatt
    steht östlich neben der Öffnung in den Raum."""
    d = flur(flur_von=1.0, flur_bis=1.0 + tief, groesse=(6.0, 1.0 + tief + 2.0))
    setze(d, TUER_X + 0.35, TUER_X + 0.40, 1.0 + tief - blatt, 1.0 + tief, 100)
    return d


def test_offenes_tuerblatt_parkpunkt_weiter_hinten():
    # Neben der Achse steht das Türblatt (0,35 m): Dort kann er nicht drehen. Der
    # Parkpunkt liegt hinter dem Blatt; die alte Grenze von 0,80 m fand keinen.
    tief = 2.0
    d = raum_mit_tuerblatt(tief)
    nord = 1.0 + tief + 0.05
    weg = weg_um_die_ecke(start=(0.5, 1.9), ziel=(3.0, nord + 1.2), flur_mitte=1.9, nord=nord)
    _t, befund, park = plan(d, weg=weg, start=(0.5, 1.9), ziel=(3.0, nord + 1.2),
                            gier_ankunft=0.0)
    assert park is not None, befund
    tiefe = nord - park['park'][1]
    assert tiefe > 0.70 + 0.30                              # hinter dem Blatt
    assert tiefe <= 0.05 + ep.TIEFE_WEIT_M + 0.03
    # ohne Blatt liegt er näher an der Tür
    _t, _b, ohne = plan(raum_mit_tuerblatt(tief, blatt=0.0), weg=weg, start=(0.5, 1.9),
                        ziel=(3.0, nord + 1.2), gier_ankunft=0.0)
    assert ohne is not None and nord - ohne['park'][1] < tiefe


def test_suche_endet_an_der_wand_gegenueber():
    # schmaler Flur (0,80 m frei zwischen Tür und Wand gegenüber), dahinter ein
    # weiter Raum: kein Parkpunkt jenseits der Wand, auch wenn dort Platz wäre
    d = np.zeros((int(6.0 / AUFL), int(6.0 / AUFL)), dtype=np.int16)
    setze(d, 0.0, 6.0, 3.0, 3.1, 100)                      # Wand mit Tür
    setze(d, TUER_X - 0.35, TUER_X + 0.35, 3.0, 3.1, 0)
    setze(d, 0.0, 6.0, 2.1, 2.2, 100)                      # Wand gegenüber, Flur 0,80 m
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    befund = {}
    park = ep.parkpunkt(g, neu, (TUER_X, 3.05), (0.0, 1.0), 0.05, befund=befund,
                        gier_ankunft=0.0)
    assert park is None and befund['platz_m'] < ep.DREH_RADIUS_M
    assert ep.platz_bei(g, neu, (TUER_X, 1.5)) >= ep.DREH_RADIUS_M   # dort wäre Platz


def test_neues_hindernis_im_drehkreis_verschiebt_oder_verhindert_den_parkpunkt():
    d = flur()
    k = d.copy()
    setze(k, 3.4, 3.5, 1.3, 1.8, 100)                # Kiste dort, wo vorn beim Drehen entlangstreicht
    _t, befund, park = plan(d, k, gier_ankunft=0.0)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT
    # dieselbe Kiste hinter ihm (Westen) stört die Drehung nach Norden nicht
    k = d.copy()
    setze(k, 2.5, 2.6, 1.3, 1.8, 100)
    _t, _b, park = plan(d, k, gier_ankunft=0.0)
    assert park is not None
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


def test_noch_hindurch_zwischen_parkpunkt_und_punkt_dahinter():
    """Nach dem Parken fährt er gerade durch die Tür; plant der Knoten unterwegs neu,
    geht es von hier gerade weiter, solange er zwischen Parkpunkt und dem Punkt
    dahinter ist und nah an der Achse (sonst plante er ihn zurück zum Parkpunkt)."""
    _t, _b, park = plan(flur())
    ax, ay = park['achse']
    px, py = park['park']
    ende = (park['hinter'][0] - px) * ax + (park['hinter'][1] - py) * ay

    def bei(laengs, quer=0.0):
        return (px + laengs * ax - quer * ay, py + laengs * ay + quer * ax)
    assert ep.noch_hindurch(bei(0.0), park)
    assert ep.noch_hindurch(bei(ende / 2, 0.05), park)
    assert ep.noch_hindurch(bei(-ep.HINDURCH_RAND_M + 0.01), park)       # Zieltoleranz
    assert not ep.noch_hindurch(bei(-ep.HINDURCH_RAND_M - 0.05), park)   # weit davor
    assert not ep.noch_hindurch(bei(ende - ep.HINDURCH_ENDE_M + 0.01), park)  # gefahren
    assert not ep.noch_hindurch(bei(ende + 0.3), park)
    assert not ep.noch_hindurch(bei(0.2, ep.HINDURCH_RAND_M + 0.05), park)   # daneben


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
    # auch im Paket Annäherung: Warten hilft hier nicht (keine Sperre)
    for form in (ep.DREHFORM_HALTEBEREICH, ep.DREHFORM_KONTUR):
        teile, befund, park = plan(d, weg=weg, ziel=(3.3, 3.4), form=form, nah=ep.NAH_MELDEN)
        assert park is None and teile is None
        assert len(befund) == 2 and all(e['bleibt'] == ep.GRUND_DICHT for e in befund)
        assert all('sperre' not in e for e in befund)


# --- Paket Annäherung (KONZEPT 10.40): Drehform aus der gepolsterten Kontur ----------------

def test_drehformen_haltebereich_und_kontur():
    """Heute muss beim Drehen der Haltebereich des Kollisionsmonitors frei sein (vorn
    0,43 m); im Paket Annäherung bremst der Monitor an der gepolsterten Kontur, also
    zählt nur sie (vorn 0,31 + 0,02, hinten 0,11 + 0,02, je Seite 0,23 + 0,02)."""
    hb, ko = ep.DREHFORM_HALTEBEREICH, ep.DREHFORM_KONTUR
    assert (hb.vorn, hb.hinten, hb.halb) == (ep.DREH_VORN_M, ep.DREH_HINTEN_M, ep.DREH_HALB_M)
    assert hb.radius == pytest.approx(ep.DREH_RADIUS_M)
    assert ko.vorn == pytest.approx(0.33) and ep.KONTUR_VORN_M == pytest.approx(0.33)
    assert ko.hinten == pytest.approx(0.13) and ko.halb == pytest.approx(0.25)
    assert ko.halb == tw.KONTUR_HALB_M
    assert ko.radius == pytest.approx(math.hypot(0.33, 0.25) + tw.LASER_RAUSCHEN_M)
    assert ko.radius < hb.radius
    assert hb.name != ko.name


def test_kontur_prueft_nur_was_die_gepolsterte_kontur_ueberstreicht():
    p = (2.0, 2.0)
    d = freies_feld()
    setze(d, 2.41, 2.44, 2.0, 2.05, 100)        # Pfosten 0,425 m vor ihm (Blick Ost)
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert not ep.rechteck_frei(g, neu, p, 0.0, ep.DREHFORM_HALTEBEREICH)    # bis 0,43 m
    assert ep.rechteck_frei(g, neu, p, 0.0, ep.DREHFORM_KONTUR)              # bis 0,33 m
    assert not ep.rechteck_frei(g, neu, p, [0.3, 0.0], ep.DREHFORM_HALTEBEREICH)
    # ohne Laserrauschen (Punkt hinter der Tür) rückt der Rand näher an die Kontur
    setze(d, 0.0, 4.0, 0.0, 4.0, 0)
    setze(d, 2.36, 2.39, 1.96, 2.04, 100)      # Pfosten 0,375 m vor ihm
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert not ep.rechteck_frei(g, neu, p, 0.0, ep.DREHFORM_KONTUR)
    assert ep.rechteck_frei(g, neu, p, 0.0, ep.DREHFORM_KONTUR, rauschen=0.0)
    # Pfosten im Nordosten, 0,53 m weit: Beim Drehen von Ost nach Nord streicht der
    # Haltebereich darüber, die gepolsterte Kontur nicht
    d = freies_feld()
    setze(d, 2.36, 2.39, 2.36, 2.39, 100)
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert not ep.drehung_frei(g, neu, p, 0.0, math.pi / 2)
    assert ep.drehung_frei(g, neu, p, 0.0, math.pi / 2, ep.DREHFORM_KONTUR)
    # der volle Kreis: 0,50 m bis zum Pfosten reichen der Kontur (0,44 m), dem
    # Haltebereich (0,53 m) nicht
    assert not ep.drehung_frei(g, neu, p, None, math.pi / 2)
    assert ep.drehung_frei(g, neu, p, None, math.pi / 2, ep.DREHFORM_KONTUR)


@pytest.mark.parametrize('breite, haltebereich, kontur', [
    (0.65, False, False), (0.70, False, True), (0.80, False, True), (0.85, True, True)])
def test_mit_der_kontur_dreht_er_im_schmaleren_flur(breite, haltebereich, kontur):
    """Flur mit enger Tür nach Norden, Ankunft den Flur entlang: Mit dem Haltebereich
    findet die Regel erst ab 0,85 m Flurbreite einen Parkpunkt, mit der gepolsterten
    Kontur ab 0,70 m; darunter auch mit ihr nicht."""
    d = flur(flur_von=2.1 - breite, flur_bis=2.1)
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    for form, erwartet in ((ep.DREHFORM_HALTEBEREICH, haltebereich),
                           (ep.DREHFORM_KONTUR, kontur)):
        park = ep.parkpunkt(g, neu, (TUER_X, 2.15), (0.0, 1.0), 0.05, gier_ankunft=0.0,
                            form=form)
        assert (park is not None) == erwartet, form.name
        if park is not None:
            assert ep.drehung_frei(g, neu, park, 0.0, math.pi / 2, form)


def test_plan_mit_der_kontur_parkt_im_schmalen_flur():
    d = flur(flur_von=1.35, flur_bis=2.1)
    start = (0.5, 1.72)
    weg = weg_um_die_ecke(start=start, flur_mitte=1.72)
    _t, befund, park = plan(d, weg=weg, start=start, gier_ankunft=0.0)
    tuer = [e for e in befund if e['breite_m'] == pytest.approx(0.70, abs=0.03)]
    assert park is None and tuer[0]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT
    teile, befund, park = plan(d, weg=weg, start=start, gier_ankunft=0.0,
                               form=ep.DREHFORM_KONTUR)
    assert park is not None and teile == [('planer', None, park['park'])]
    assert park['park'][0] == pytest.approx(TUER_X, abs=0.03)
    assert park['hinter'][0] == pytest.approx(TUER_X, abs=0.03) and park['hinter'][1] > 2.2


def test_punkt_dahinter_aus_der_kontur():
    """Hinter der Tür genügt im Paket Annäherung ein Punkt, an dem die gepolsterte
    Kontur frei steht und der Planer beginnen kann (Kosten unter „im Umkreis“, 99);
    ohne das Paket muss er außerhalb der Aufblähung liegen (Kosten bis 60)."""
    d = flur()
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    mitte, achse = (TUER_X, 2.15), (0.0, 1.0)
    erwartet = (TUER_X, 2.15 + 0.05 + tw.VORLAUF_M)
    assert ep.dahinter_kontur(kosten(d), g, neu, mitte, achse, 0.05) == pytest.approx(erwartet)
    # teuer, aber nicht im Umkreis eines Hindernisses (80): nur mit der Kontur
    k = d.copy()
    setze(k, 2.8, 3.2, 2.25, 2.85, 80)
    assert tw.vorlaufpunkt(kosten(k), g, mitte, achse, 1.0, 0.05) is None
    assert ep.dahinter_kontur(kosten(k), g, neu, mitte, achse, 0.05) == pytest.approx(erwartet)
    # im Umkreis (99) direkt hinter der Tür: nie dort, erst dahinter (die gerade Strecke
    # bis dorthin prüft der Streifen der Kontur gegen Karte und neue Hindernisse)
    k = d.copy()
    setze(k, 2.8, 3.2, 2.25, 2.85, 99)
    p = ep.dahinter_kontur(kosten(k), g, neu, mitte, achse, 0.05)
    assert p is not None and p[0] == pytest.approx(TUER_X) and p[1] >= 2.85 - 1e-9
    assert kosten(k).wert(*p) <= ep.DAHINTER_KOSTEN_MAX_KONTUR
    # ... und mit einem Hindernis dort (neu im Laser) gar nicht
    kh = np.where(k == 99, 100, k)
    assert ep.dahinter_kontur(kosten(kh), g, tw.neue_hindernisse(kosten(kh), g), mitte, achse,
                              0.05) is None
    # über die ganze Regel: mit der Kontur parkt er vor dieser Tür, ohne sie nicht
    teuer = np.where(k == 99, 80, k)
    _t, befund, park = plan(d, teuer)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_DAHINTER
    _t, _b, park = plan(d, teuer, form=ep.DREHFORM_KONTUR)
    assert park is not None and park['hinter'][0] == pytest.approx(TUER_X, abs=0.03)
    assert park['hinter'][1] >= 2.2 + tw.VORLAUF_MIN_M - 0.05


def test_punkt_dahinter_rueckt_vor_eine_wand_quer():
    # Wand quer 0,65 m hinter dem Rand der Tür: der Punkt rückt vor, bis die Kontur
    # (vorn 0,33 m) vor ihr bleibt, aber nicht näher als VORLAUF_MIN_M an die Tür
    d = flur()
    setze(d, 0.0, 6.0, 2.85, 2.95, 100)
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    p = ep.dahinter_kontur(kosten(d), g, neu, (TUER_X, 2.15), (0.0, 1.0), 0.05)
    assert p is not None and p[0] == pytest.approx(TUER_X)
    assert 2.15 + 0.05 + tw.VORLAUF_MIN_M - 1e-9 <= p[1] < 2.85 - ep.KONTUR_VORN_M
    # Wand noch näher: kein Punkt
    d = flur()
    setze(d, 0.0, 6.0, 2.60, 2.70, 100)
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    assert ep.dahinter_kontur(kosten(d), g, neu, (TUER_X, 2.15), (0.0, 1.0), 0.05) is None


# --- Paket Annäherung: Mittellinie des Durchgangs (KONZEPT 2.46) ----------------------------

FEIN = 0.01
GANG_WEG = tw.gerade((0.5, 0.6), (3.0, 0.6)) + tw.gerade((3.0, 0.6), (3.0, 3.3))[1:]


def gang(stueck=None, unten=1.30, oben=1.67):
    """Feines Raster (1 cm): Flur y 0,1..2,1, Tür 0,62 m in der Nordwand (Achse x 3,0) mit
    Laibungen; optional links davor ein Wandstück ``stueck`` m neben der Achse (wie eine
    Laibung, die vor der Tür näher an die Achse rückt). Amadeus kommt die Achse entlang."""
    n = (int(round(6.0 / FEIN)), int(round(4.0 / FEIN)))
    d = np.zeros((n[1], n[0]), dtype=np.int16)
    X, Y = np.meshgrid((np.arange(n[0]) + 0.5) * FEIN, (np.arange(n[1]) + 0.5) * FEIN)
    d[Y < 0.1] = 100
    d[(Y >= 2.1) & (Y <= 2.2) & ~((X >= 2.69) & (X <= 3.31))] = 100
    d[(X >= 2.45) & (X <= 2.69) & (Y >= 1.95) & (Y < 2.1)] = 100
    d[(X >= 3.31) & (X <= 3.55) & (Y >= 1.95) & (Y < 2.1)] = 100
    if stueck is not None:
        d[(X >= 2.30) & (X <= 3.0 - stueck) & (Y >= unten) & (Y < oben)] = 100
    return d


def gang_plan(d, form):
    return ep.einparken_plan(karte(d, FEIN), kosten(d, FEIN), GANG_WEG, GANG_WEG[0],
                             GANG_WEG[-1], form=form)


def quer_zur(park, punkt):
    """Querlage des Punkts zur Mitte der engsten Stelle (links der Fahrrichtung positiv)."""
    m, (ax, ay) = park['mitte_karte'], park['achse']
    return -(punkt[0] - m[0]) * ay + (punkt[1] - m[1]) * ax


def test_ohne_wandstueck_bleibt_die_achse():
    _t, befund, park = gang_plan(gang(), ep.DREHFORM_KONTUR)
    assert park is not None and park['versatz'] == 0.0
    assert befund[0]['versatz_m'] == 0.0
    assert park['mitte'] == park['mitte_karte']
    assert abs(quer_zur(park, park['park'])) < 1e-6


def test_wandstueck_neben_der_tuer_die_linie_weicht_aus():
    """Ein Wandstück 0,255 m neben der Achse: die Kontur (0,25 m) streift es auf der Achse
    fast; die Linie liegt in der Mitte des freien Bereichs, 2 cm zur anderen Seite."""
    d = gang(0.255)
    g = karte(d, FEIN)
    alle, _ = ep._engstellen_zusammengefasst(g, GANG_WEG)
    st = [s for s in alle if s['breite'] < ep.BREITE_MAX_M][0]
    versaetze = ep.durchgang_versaetze(g, st['mitte'], st['achse'], st['vor'], st['hinter'],
                                       st['breite'])
    assert versaetze[0] == pytest.approx(-0.02)            # weg vom Wandstück (rechts)
    assert 0.0 in versaetze and len(versaetze) == 2 * 6 + 1  # höchstens 0,06 m (0,62 - 0,50)
    _t, befund, park = gang_plan(d, ep.DREHFORM_KONTUR)
    assert park is not None and park['versatz'] == pytest.approx(-0.02)
    assert befund[0]['versatz_m'] == pytest.approx(-0.02)
    for punkt in (park['park'], park['hinter'], park['mitte']):
        assert quer_zur(park, punkt) == pytest.approx(-0.02, abs=1e-6)
    assert park['vor_m'] == pytest.approx(st['vor'])
    assert park['hinter_m'] == pytest.approx(st['hinter'])
    # ohne das Paket: kein Versatz, die Mitte der engsten Stelle
    _t, befund, park_h = gang_plan(d, ep.DREHFORM_HALTEBEREICH)
    assert 'versatz' not in (park_h or {}) and 'versatz_m' not in befund[0]


def test_versatz_nur_so_weit_wie_die_engstelle_breiter_ist_als_die_kontur():
    g = karte(gang(), FEIN)
    assert ep.durchgang_versaetze(g, (3.0, 2.15), (0.0, 1.0), 0.05, 0.05, 0.50) == [0.0]
    assert len(ep.durchgang_versaetze(g, (3.0, 2.15), (0.0, 1.0), 0.05, 0.05, 0.535)) == 3


def test_durchgang_bereich_wie_die_kontur_ihn_ueberstreicht():
    davor, dahinter = ep.durchgang_bereich(0.05, 0.06)
    assert davor == pytest.approx(ep.TIEFE_MIN_M + ep.DREH_HINTEN_M)
    assert dahinter == pytest.approx(0.06 + tw.VORLAUF_MIN_M + ep.KONTUR_VORN_M)
    assert ep.durchgang_bereich(0.40, 0.0)[0] == pytest.approx(0.40 + ep.DREH_HINTEN_M)


def laserpunkte_gang(links=0.31, rechts=-0.31, stueck=None, schritt=0.02):
    """Punkte der Seiten eines Durchgangs (Achse y, Mitte (3,0, 2,15)), Querlage links der
    Fahrrichtung positiv (hier: -x)."""
    punkte = []
    for y in np.arange(1.75, 2.75, schritt):
        punkte += [(3.0 - links, y), (3.0 - rechts, y)]
    if stueck is not None:
        for y in np.arange(1.75, 1.95, schritt):
            punkte.append((3.0 - stueck, y))
    return np.array(punkte)


def test_versatz_aus_punkten_mitte_der_luecke():
    mitte, achse = (3.0, 2.15), (0.0, 1.0)
    unten, oben = ep.versatz_aus_punkten(laserpunkte_gang(), mitte, achse, 0.05, 0.05)
    assert (unten + oben) / 2 == pytest.approx(0.0, abs=1e-9)
    assert unten == pytest.approx(-0.06) and oben == pytest.approx(0.06)
    # Ortung 3 cm daneben: der Laser sieht den Gang 3 cm weiter links
    unten, oben = ep.versatz_aus_punkten(laserpunkte_gang(0.34, -0.28), mitte, achse, 0.05, 0.05)
    assert (unten + oben) / 2 == pytest.approx(0.03, abs=1e-9)
    # Wandstück links 0,27 m neben der Achse: die Lücke endet dort
    unten, oben = ep.versatz_aus_punkten(laserpunkte_gang(stueck=0.27), mitte, achse, 0.05,
                                         0.05)
    assert oben == pytest.approx(0.02) and unten == pytest.approx(-0.06)


def test_versatz_aus_punkten_misst_nur_einen_engen_gang():
    mitte, achse = (3.0, 2.15), (0.0, 1.0)

    def grund(punkte, **mehr):
        befund = {}
        assert ep.versatz_aus_punkten(punkte, mitte, achse, 0.05, 0.05, befund=befund,
                                      **mehr) is None
        return befund['messung']
    # nur eine Seite gesehen, oder auf der anderen nur zwei Punkte
    links = np.array([p for p in laserpunkte_gang() if p[0] < 3.0])
    rechts = np.array([p for p in laserpunkte_gang() if p[0] > 3.0])
    assert grund(links) == grund(rechts) == ep.MESSUNG_PUNKTE
    assert grund(np.vstack([links, rechts[20:22]])) == ep.MESSUNG_PUNKTE
    assert grund(np.vstack([rechts, links[20:22]])) == ep.MESSUNG_PUNKTE
    assert ep.versatz_aus_punkten(np.vstack([links, rechts[20:23]]), mitte, achse, 0.05,
                                  0.05) is not None
    # breiter Gang: eine Wand liegt außerhalb dessen, was gesucht wird
    weit = ep.LASER_FENSTER_M + tw.KONTUR_HALB_M
    assert grund(laserpunkte_gang(weit + 0.01, -weit - 0.01)) == ep.MESSUNG_PUNKTE
    assert grund(laserpunkte_gang(0.31, -weit - 0.01)) == ep.MESSUNG_PUNKTE
    # zu eng für die Kontur
    assert grund(laserpunkte_gang(0.24, -0.24)) == ep.MESSUNG_KEINE_LUECKE
    # die Lücke endet nur an der Grenze der Suche (schmalere Kontur, beide Seiten nah)
    assert grund(laserpunkte_gang(0.03, -0.21), halb=0.20) == ep.MESSUNG_OFFEN
    # Punkte außerhalb des Durchgangs zählen nicht
    assert grund(laserpunkte_gang() + np.array([0.0, 3.0])) == ep.MESSUNG_PUNKTE
    assert grund(np.zeros((0, 2))) == ep.MESSUNG_PUNKTE


def test_versatz_aus_punkten_tuer_breiter_als_auf_der_karte_und_ortung_daneben():
    """K-6w (KONZEPT 2.49): Die Grenze gilt für die Mitte der Lücke, nicht für ihre Ränder.
    Eine Tür, die in Wirklichkeit einige Zentimeter breiter ist als auf der Karte, wird auch
    gemessen, wenn die Ortung einige Zentimeter daneben liegt."""
    mitte, achse = (3.0, 2.15), (0.0, 1.0)

    def messen(links, rechts, bezug=0.0):
        befund = {}
        lu = ep.versatz_aus_punkten(laserpunkte_gang(links, rechts), mitte, achse, 0.05, 0.05,
                                    bezug, befund=befund)
        return (None if lu is None else sum(lu) / 2), befund.get('messung')
    # 0,68 statt 0,62 m, die Ortung 4 cm daneben: Ränder bei -2 und +16 cm, Mitte 7 cm
    assert messen(0.41, -0.27) == (pytest.approx(0.07), None)
    assert messen(0.27, -0.41) == (pytest.approx(-0.07), None)
    # die ganze Breite, vor der eingeparkt wird, mittig und bis zur Grenze versetzt
    halb = ep.BREITE_MAX_M / 2
    for d in (0.0, 0.05, -0.05, 0.09, -0.09):
        assert messen(halb + d, -halb + d) == (pytest.approx(d), None)
    # die Mitte weiter als LASER_VERSATZ_MAX_M neben der Linie der Karte: keine Messung
    d = ep.LASER_VERSATZ_MAX_M + 0.01
    assert messen(0.31 + d, -0.31 + d) == (None, ep.MESSUNG_WEIT)
    assert messen(0.31 - d, -0.31 - d) == (None, ep.MESSUNG_WEIT)
    # gemessen ab der Linie der Karte, nicht ab der Mitte der engsten Stelle
    assert messen(0.31 + d, -0.31 + d, bezug=0.03) == (pytest.approx(d), None)


def test_linie_ecken_erst_auf_die_linie_dann_gerade():
    linie, achse = (3.0, 2.15), (0.0, 1.0)
    # auf der Linie (bis 1,5 cm daneben): gleich gerade zum Ende
    assert ep.linie_ecken((3.01, 1.5), linie, achse, 0.6) == [(3.01, 1.5), (3.0, 2.75)]
    # 6 cm daneben: über ANSETZ_M auf die Linie
    ecken = ep.linie_ecken((2.94, 1.5), linie, achse, 0.6)
    assert ecken[0] == (2.94, 1.5)
    assert ecken[1] == pytest.approx((3.0, 1.5 + ep.ANSETZ_M))
    assert ecken[2] == pytest.approx((3.0, 2.75))
    # kurz vor dem Ende: gerade dorthin
    assert len(ep.linie_ecken((2.94, 2.6), linie, achse, 0.6)) == 2
    punkte = ep.gerade_auf_linie((2.94, 1.5), linie, achse, 0.6)
    assert punkte[0] == pytest.approx((2.94, 1.5)) and punkte[-1] == pytest.approx((3.0, 2.75))
    assert all(abs(x - 3.0) < 1e-9 for x, y in punkte if y >= 1.5 + ep.ANSETZ_M)


def test_linie_frei_prueft_jedes_stueck():
    d = gang()
    g = karte(d, FEIN)
    neu = tw.neue_hindernisse(kosten(d, FEIN), g)
    assert ep.linie_frei(g, neu, [(3.0, 1.2), (3.0, 1.5), (3.0, 2.7)]) is None
    # das zweite Stück 0,10 m neben der Achse streift die Laibung
    assert ep.linie_frei(g, neu, [(3.0, 1.2), (3.1, 1.5), (3.1, 2.7)]) == ep.GRUND_KARTE


def test_punkt_dahinter_wo_amadeus_wieder_platz_hat():
    """Hinter der Tür setzt sich die Enge fort (Wandstück neben der Achse bis 0,45 m hinter
    dem Rand): Der Punkt dahinter liegt dort, wo Amadeus sich wieder frei drehen kann, auch
    wenn er um die Zieltoleranz früher anhält."""
    d = flur()
    setze(d, 2.55, 2.74, 2.25, 2.65, 100)      # links hinter der Tür, Feld bis 0,25 m an die Achse
    g = karte(d)
    neu = tw.neue_hindernisse(kosten(d), g)
    p = ep.dahinter_kontur(kosten(d), g, neu, (TUER_X, 2.15), (0.0, 1.0), 0.05)
    assert p is not None and p[0] == pytest.approx(TUER_X)
    for y in (p[1] - ep.ZIEL_TOLERANZ_M, p[1]):
        assert ep.platz_bei(g, neu, (TUER_X, y)) >= ep.DREHFORM_KONTUR.radius
    assert p[1] - ep.ZIEL_TOLERANZ_M - ep.DREH_HINTEN_M >= 2.65   # das Heck ist vorbei
    # ohne Wandstück: wie bisher VORLAUF_M hinter dem Rand
    d0 = flur()
    g0 = karte(d0)
    assert ep.dahinter_kontur(kosten(d0), g0, tw.neue_hindernisse(kosten(d0), g0), (TUER_X, 2.15),
                              (0.0, 1.0), 0.05) == pytest.approx((TUER_X, 2.2 + tw.VORLAUF_M))


def test_zieltoleranz_wie_im_realprofil():
    datei = Path(__file__).resolve().parents[1] / 'config' / 'nav2_params_real.yaml'
    text = datei.read_text(encoding='utf-8')
    assert re.search(r'xy_goal_tolerance: 0\.15\b', text)
    assert ep.ZIEL_TOLERANZ_M == pytest.approx(0.15)


# --- Paket Annäherung: durch enge Türen nur gerade (KONZEPT 10.44) --------------------------

def kasten(d, *rechtecke, wert=100, aufl=FEIN):
    """Kopie des Rasters mit belegten Rechtecken (x von, bis, y von, bis)."""
    d = d.copy()
    X, Y = mitten(d, aufl)
    for x0, x1, y0, y1 in rechtecke:
        d[(X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)] = wert
    return d


# etwas, das vor der Tür steht, so lang, dass kein Parkpunkt frei bleibt, und etwas dahinter
DAVOR = (2.90, 3.20, 0.12, 1.90)
DAHINTER = (2.7, 3.3, 2.40, 3.9)


def gang_eng(neues=(), d=None, start=None, form=ep.DREHFORM_KONTUR, weg=None, ziel=None, **kw):
    """Regel im Gang: gespeicherte Karte d, neue Hindernisse nur in der Kostenkarte."""
    d = gang() if d is None else d
    weg = GANG_WEG if weg is None else weg
    if start is not None:
        weg = tw.gerade(start, ziel or GANG_WEG[-1])
    return ep.einparken_plan(karte(d, FEIN), kosten(kasten(d, *neues), FEIN), weg, weg[0],
                             ziel or weg[-1], form=form, **kw)


@pytest.mark.parametrize('neues, grund', [((DAVOR,), ep.GRUND_KEIN_PARKPUNKT),
                                          ((DAHINTER,), ep.GRUND_DAHINTER)])
def test_enge_tuer_mit_neuem_hindernis_nennt_die_sperre(neues, grund):
    """Steht jemand im Weg, fährt Amadeus nicht mit dem normalen Regler durch die enge Tür:
    Die Regel nennt die Sperre, und der Knoten wartet."""
    teile, befund, park = gang_eng(neues)
    assert teile is None and park is None
    assert befund[-1]['bleibt'] == grund and befund[-1]['sperre'] == ep.SPERRE_NEUES
    assert ep.sperre(befund) is befund[-1]
    # ohne das Hindernis: einparken, keine Sperre
    _t, befund, park = gang_eng()
    assert park is not None and ep.sperre(befund) is None
    # ohne das Paket: wie bisher
    _t, befund, _p = gang_eng(neues, form=ep.DREHFORM_HALTEBEREICH)
    assert all('sperre' not in e for e in befund)


@pytest.mark.parametrize('neues', [(), (DAVOR,)])
def test_laesst_schon_die_karte_kein_einparken_zu_bleibt_der_weg_des_planers(neues):
    """Ein Flur vor der Tür, in dem Amadeus nie zur Tür drehen könnte: Warten hilft nicht,
    auch wenn dort gerade noch etwas steht."""
    d = kasten(tuer_breit(0.66), (0.0, 6.0, 0.0, 1.48))     # Flur 0,62 m breit
    weg = tw.gerade((0.5, 1.79), (3.0, 1.79)) + tw.gerade((3.0, 1.79), (3.0, 3.3))[1:]
    teile, befund, park = gang_eng(neues, d=d, weg=weg)
    assert teile is None and park is None
    tuer = [e for e in befund if abs(e['mitte'][0] - 3.0) < 0.1][0]
    assert tuer['bleibt'] == ep.GRUND_KEIN_PARKPUNKT and ep.sperre(befund) is None


def tuer_breit(breite):
    """Wie gang(), aber ohne Laibungen und mit einer Tür dieser Breite."""
    d = gang()
    X, Y = mitten(d, FEIN)
    d[(Y >= 1.95) & (Y < 2.1)] = 0
    d[(Y >= 2.1) & (Y <= 2.2)] = 100
    d[(Y >= 2.1) & (Y <= 2.2) & (np.abs(X - 3.0) < breite / 2)] = 0
    return d


def test_sperre_nur_unter_der_breite_die_der_normale_regler_schafft():
    assert ep.NUR_GERADE_M == pytest.approx(0.72) and ep.NUR_GERADE_M < ep.BREITE_MAX_M
    for breite, sperrt in ((0.66, True), (0.70, True), (0.74, False), (0.78, False)):
        d = tuer_breit(breite)
        _t, befund, park = gang_eng(d=d)
        assert park is not None and befund[-1]['breite_m'] == pytest.approx(breite, abs=0.011)
        _t, befund, park = gang_eng((DAVOR,), d=d)
        assert park is None and befund[-1]['bleibt'] == ep.GRUND_KEIN_PARKPUNKT
        assert ('sperre' in befund[-1]) is sperrt


@pytest.mark.parametrize('rest', [0.30, 0.20, 0.08])
def test_an_der_mitte_vorbei_bleibt_die_gerade_strecke(rest):
    """Neu geplant, wenn er an der engsten Stelle schon vorbei ist: Die Tür fehlt dann auf
    seinem Weg, das Heck steckt aber noch im Rahmen. Der normale Regler wollte dort drehen
    und verweigerte (Simulation Küche -> Labor); darum gerade weiter bis dahinter."""
    _t, _b, park = gang_eng()
    start = (3.01, park['hinter'][1] - rest)
    assert ep.an_der_mitte_vorbei(start, park)
    weg = tw.gerade(start, GANG_WEG[-1])
    assert not tw.engstellen(karte(gang(), FEIN), weg)
    teile, befund, park2 = gang_eng(weg=weg, geparkt=park)
    assert park2 is None
    assert teile == [('gerade', None, park['hinter']), ('planer', park['hinter'], None)]
    assert len(befund) == 1 and befund[0]['durch'] is True
    assert befund[0]['breite_m'] == pytest.approx(park['breite'], abs=1e-3)
    # klemmt er dort, steht er an einer engen Tür (dann darf er zurücksetzen)
    assert ep.an_enger_tuer((*start, math.pi / 2), befund)
    # ohne das Paket wie bisher: der Weg des Planers
    assert gang_eng(weg=weg, geparkt=park, form=ep.DREHFORM_HALTEBEREICH)[0] is None


def test_an_der_mitte_vorbei_nur_zwischen_mitte_und_punkt_dahinter():
    _t, _b, park = gang_eng()
    mitte, hinter = park['mitte'][1], park['hinter'][1]
    assert not ep.an_der_mitte_vorbei((3.0, mitte - 0.02), park)       # noch davor
    assert ep.an_der_mitte_vorbei((3.0, mitte + 0.02), park)
    # erst so weit dahinter: die Räder aus dem Rahmen (hinter_m)
    assert not ep.an_der_mitte_vorbei((3.0, mitte + 0.02), park, park['hinter_m'])
    assert ep.an_der_mitte_vorbei((3.0, mitte + park['hinter_m'] + 0.01), park,
                                  park['hinter_m'])
    assert not ep.an_der_mitte_vorbei((3.0, hinter - ep.HINDURCH_ENDE_M + 0.01), park)
    assert not ep.an_der_mitte_vorbei((3.0 + ep.HINDURCH_RAND_M + 0.02, hinter - 0.2), park)
    # hinter der Tür angekommen: der Planer, ohne gerade Strecke
    weg = tw.gerade((3.0, hinter), GANG_WEG[-1])
    assert gang_eng(weg=weg, geparkt=park)[0] is None


def test_sperre_beendet_die_suche_auch_nach_der_geraden_strecke():
    """Zwei enge Türen hintereinander: Vor der ersten versperrt, sucht die Regel nicht an der
    zweiten weiter (sonst führe er durch die erste ohne Einparken). Ist er an der ersten
    geparkt, bleibt die gerade Strecke durch sie, auch wenn die zweite versperrt ist."""
    d = np.vstack([gang()[:-1], gang()])            # 8 m tief: Türen bei y 2,1 und 6,1
    X, Y = mitten(d, FEIN)
    d[(Y > 3.95) & (Y < 4.25)] = 0
    weg = GANG_WEG + tw.gerade(GANG_WEG[-1], (3.0, 7.2))[1:]
    _t, befund, erste = gang_eng(d=d, weg=weg)
    assert erste is not None and len(befund) == 1
    _t, befund, park = gang_eng((DAVOR,), d=d, weg=weg)
    assert park is None and len(befund) == 1 and befund[0]['sperre'] == ep.SPERRE_NEUES
    zweite = (2.90, 3.20, 4.2, 5.88)
    teile, befund, park = gang_eng((zweite,), d=d, geparkt=erste,
                                   weg=tw.gerade(erste['park'], (3.0, 7.2)))
    assert [t[0] for t in teile] == ['gerade'] and park is None
    assert befund[0]['durch'] and befund[1]['sperre'] == ep.SPERRE_NEUES


def test_keine_sperre_am_ziel_oder_ausgeschlossen():
    # das Fahrziel liegt dicht vor oder hinter der Tür: wie bisher
    for ziel in ((3.0, 1.6), (3.0, 2.5)):
        _t, befund, park = gang_eng((DAVOR,), start=(3.0, 0.5), ziel=ziel)
        assert park is None and all('sperre' not in e for e in befund)
    # vom Knoten ausgeschlossen (er hat schon entschieden, dass warten nicht hilft)
    _t, befund, _p = gang_eng()
    _t, befund, park = gang_eng(ausschliessen=[befund[0]['mitte']])
    assert park is None and befund[-1]['bleibt'] == ep.GRUND_AUSGESCHLOSSEN
    assert ep.sperre(befund) is None


def test_zu_nah_an_der_engen_tuer():
    """0,40 m vor der Mitte ist kein Platz zum Drehen, im Rahmen erst recht nicht."""
    _t, befund, _p = gang_eng()
    my = befund[0]['mitte'][1]
    # wie bisher (Vorgabe): kein Parkpunkt hinter ihm, der Weg des Planers; warten hilft nicht
    for y in (my - 0.40, my - 0.10):
        teile, befund, park = gang_eng(start=(3.0, y))
        assert teile is None and park is None and ep.sperre(befund) is None
    # gemeldet: davor oder im Rahmen
    for y, rahmen in ((my - 0.40, False), (my - 0.10, True), (my + 0.10, True)):
        teile, befund, park = gang_eng(start=(3.0, y), nah=ep.NAH_MELDEN)
        assert teile is None and park is None
        s = ep.sperre(befund)
        assert s['sperre'] == ep.SPERRE_NAH and s['im_rahmen'] is rahmen
    # frei: auch ein Parkpunkt hinter ihm
    teile, befund, park = gang_eng(start=(3.0, my - 0.40), nah=ep.NAH_FREI)
    assert park is not None and park['park'][1] < my - 0.40 - 0.05
    # findet er davor einen Parkpunkt, der nicht hinter ihm liegt, bleibt es dabei
    _t, befund, park = gang_eng(start=(3.0, my - 0.59), nah=ep.NAH_MELDEN)
    assert park is not None and park['park'][1] >= my - 0.59 - ep.TIEFE_SCHRITT_M - 1e-6
    # neues Hindernis: auch weiter weg kein Parkpunkt, dann warten
    _t, befund, park = gang_eng((DAVOR,), start=(3.0, my - 0.40), nah=ep.NAH_FREI)
    assert park is None and ep.sperre(befund)['sperre'] == ep.SPERRE_NEUES
    with pytest.raises(ValueError):
        gang_eng(nah='irgendwie')


def test_im_rahmen_nur_zwischen_den_seiten():
    st = {'mitte': (3.0, 2.0), 'achse': (0.0, 1.0), 'breite': 0.62}
    assert ep.im_rahmen((3.0, 2.0, 0.0), st) and ep.im_rahmen((3.30, 1.75), st)
    assert ep.im_rahmen((2.70, 2.5), st)
    assert not ep.im_rahmen((3.0, 1.69), st)            # davor
    assert not ep.im_rahmen((3.33, 1.9), st) and not ep.im_rahmen((2.67, 1.9), st)


def test_ab_hier_gerade_hindurch():
    d = gang()
    g, k = karte(d, FEIN), kosten(d, FEIN)
    _t, befund, geparkt = gang_eng()
    my = befund[0]['mitte'][1]
    nord = math.pi / 2

    def hier(x, y, gier=nord, ziel=GANG_WEG[-1], kost=k, gitter=g):
        return ep.ab_hier(gitter, kost, tw.gerade((x, y), ziel), (x, y, gier), ziel)
    for y in (my - 0.45, my, my + 0.10):
        park = hier(3.02, y)
        assert park is not None and park['park'] == (3.02, y)
        assert set(park) == set(geparkt)                # wie vom Parkpunkt aus
        # (beginnt der Weg im Rahmen, rückt ihre Mitte längs der Achse etwas)
        assert park['hinter'] == pytest.approx(geparkt['hinter'], abs=0.12)
        assert park['mitte_karte'][0] == pytest.approx(geparkt['mitte_karte'][0], abs=0.02)
        assert ep.noch_hindurch((3.02, y), park)
    # höchstens 20 Grad schräg, zu beiden Seiten
    assert hier(3.0, my, nord + 0.34) and hier(3.0, my, nord - 0.34)
    assert hier(3.0, my, nord + 0.36) is None and hier(3.0, my, nord - 0.36) is None
    # zu weit davor, schon hindurch, Fahrziel dicht dahinter
    assert hier(3.0, my - 0.65) is None
    assert hier(3.0, my + 0.30) is None
    assert hier(3.0, my, ziel=(3.0, my + 0.5)) is None
    # breitere Tür: das kann der normale Regler
    assert ep.ab_hier(karte(tuer_breit(0.78), FEIN), kosten(tuer_breit(0.78), FEIN),
                      tw.gerade((3.0, 2.1), GANG_WEG[-1]), (3.0, 2.1, nord), GANG_WEG[-1]) is None
    # dahinter steht etwas: kein Punkt, bis zu dem es gerade geht
    assert hier(3.0, my, kost=kosten(kasten(d, DAHINTER), FEIN)) is None


def test_in_der_luecke():
    park = {'mitte_karte': (3.0, 2.1), 'achse': (0.0, 1.0)}
    luecke = (-0.03, 0.05)                              # rechts 3 cm, links (Westen) 5 cm
    for x, passt in ((3.0, True), (2.95, True), (2.931, True), (2.929, False), (3.03, True),
                     (3.049, True), (3.051, False)):
        assert ep.in_der_luecke((x, 1.9, 0.3), park, luecke) is passt, x
    assert ep.AB_HIER_RAND_M == pytest.approx(0.02)     # das Polster der Kontur


# --- Klemme: versetzt neu ansetzen (KONZEPT 10.44) -------------------------------------------

def ecke(x, y, n=6):
    """n Laserpunkte um (x, y) im Rahmen des Roboters."""
    return [(x + 0.001 * k, y) for k in range(n)]


@pytest.mark.parametrize('punkte, versatz', [
    ([], 0.0),
    (ecke(0.34, 0.225), -0.025),                  # links vorn 2,5 cm im Weg: nach rechts
    (ecke(0.34, -0.225), 0.025),                  # rechts: nach links
    (ecke(0.34, 0.245), -0.01),                   # knapp: mindestens 1 cm
    (ecke(0.34, 0.12), -0.04),                    # weit im Weg: höchstens 4 cm je Klemme
    (ecke(0.10, -0.24), 0.01),                    # neben dem Gehäuse im Polster
    (ecke(0.34, 0.225, 2), 0.0),                  # zwei Punkte sind kein Befund
    (ecke(0.40, 0.10), 0.0), (ecke(-0.14, 0.10), 0.0),      # zu weit vorn, hinter ihm
    (ecke(0.34, 0.255), 0.0),                     # neben der Kontur
    (ecke(0.34, 0.23) + ecke(0.34, -0.215), 0.035),         # beide Seiten: weg von der engeren
    (ecke(0.34, 0.10) + ecke(0.34, -0.05), 0.0),  # quer davor: keine Seite
])
def test_klemme_versatz_weg_von_der_seite(punkte, versatz):
    assert ep.klemme_versatz(punkte) == pytest.approx(versatz)


def test_linie_versetzt_nur_in_der_gemessenen_luecke():
    assert ep.linie_versetzt(0.03, 0.0, (-0.02, 0.08)) == 0.03      # ohne Klemme unverändert
    assert ep.linie_versetzt(0.03, 0.02, (-0.02, 0.08)) == pytest.approx(0.05)
    assert ep.linie_versetzt(0.03, 0.08, (-0.02, 0.08)) == pytest.approx(0.07)
    assert ep.linie_versetzt(0.03, -0.08, (-0.02, 0.08)) == pytest.approx(-0.01)
    assert ep.linie_versetzt(0.03, 0.04, (0.025, 0.035)) == 0.03    # keine Luft: die Mitte
    assert ep.linie_versetzt(0.0, -0.08) == pytest.approx(-0.08)    # nur die Karte


# --- Im Durchgang zur Mitte oder geradeaus, Wände neben der Karte (KONZEPT 10.44) ----------

def test_im_durchgang_ab_der_front_der_kontur():
    vorn = ep.KONTUR_VORN_M
    assert ep.im_durchgang(-0.095 - vorn, 0.10) is True
    assert ep.im_durchgang(-0.105 - vorn, 0.10) is False
    assert ep.im_durchgang(0.3, 0.10) is True                   # schon hindurch: bleibt dabei


def laibungen(x=0.0, y=0.0, gier=0.0, halb=0.31, von=-0.10, bis=0.10):
    """Laserpunkte an beiden Seiten einer Tür (Achse +x, Mitte im Ursprung, 2 * halb breit) im
    Rahmen des Roboters bei (x, y, gier)."""
    laengs = np.arange(von, bis + 1e-9, 0.005)
    p = np.vstack([np.column_stack((laengs, np.full_like(laengs, s * halb))) for s in (1, -1)])
    c, s = math.cos(gier), math.sin(gier)
    d = p - (x, y)
    return np.column_stack((c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1]))


@pytest.mark.parametrize('lage, quer, luft', [
    ((0.0, 0.0, 0.0), 0.0, 0.06),                  # mittig: 31 - 25 cm
    ((0.0, -0.03, 0.0), 0.0, 0.03),                # 3 cm rechts: rechts 3 cm
    ((0.0, -0.08, 0.0), 0.0, -0.02),               # ragt schon 2 cm hinein
    ((-0.80, -0.03, 0.0), 0.03, 0.06),             # weit davor zur Mitte: in der Tür 6 cm
    ((-0.60, -0.03, 0.0), 0.03, 0.022),            # knapp davor: die Bugecke schwenkt
])
def test_luft_entlang(lage, quer, luft):
    bis = 0.10 + ep.DREH_HINTEN_M - lage[0]
    assert ep.luft_entlang(laibungen(*lage), 0.0, quer, bis) == pytest.approx(luft, abs=0.004)


def test_luft_entlang_dreht_mit_der_achse_und_zaehlt_wie_der_monitor():
    # schräg vor der Tür: dieselbe Fahrt, die Achse liegt im Rahmen des Roboters gedreht
    for gier in (0.1, -0.2):
        lage = (-0.60, 0.0, gier)
        assert ep.luft_entlang(laibungen(*lage), -gier, 0.0, 0.83) == pytest.approx(0.06, abs=0.004)
    # bis zu zwei Punkte mitten im Weg zählen nicht, ein dritter schon
    p = laibungen()
    for n, frei in ((2, True), (3, False)):
        mit = np.vstack([p, np.tile([0.40, 0.0], (n, 1))])
        assert (ep.luft_entlang(mit, 0.0, 0.0, 0.23) > 0.0) is frei
    assert ep.luft_entlang(np.zeros((0, 2)), 0.0, 0.0, 0.5) == math.inf


def test_im_durchgang_gegenlenken_soweit_die_luft_reicht():
    """Rutscht er in der Tür zur Seite: Liegt die Zarge noch neben dem Bug, lenkt er gegen, ab
    1 cm doppelt so weit, damit der Regler zupackt; liegt sie schon hinter der Achse, drückte
    die Drehung das Heck dagegen."""
    def wahl(x, daneben, seite=1):
        bis = 0.10 + ep.DREH_HINTEN_M - x
        p = laibungen(x, -seite * daneben)
        quer = ep.quer_im_durchgang(p, 0.0, seite * daneben, bis)
        return quer, ep.luft_entlang(p, 0.0, quer, bis)
    assert wahl(-0.30, 0.005)[0] == 0.005                       # rauscht nur: zur Mitte
    for x in (-0.20, -0.10, 0.0, 0.08):
        for seite in (1, -1):
            assert wahl(x, 0.02, seite)[0] == pytest.approx(seite * 0.04), x
    # reicht die Luft dafür nicht, der größte Teil, bei dem 1 cm bleibt
    quer, luft = wahl(-0.30, 0.02)
    assert quer == pytest.approx(0.03) and luft >= ep.LUFT_GENUG_M
    # reicht sie nirgends, der Teil mit der meisten Luft: Zarge neben dem Heck fast geradeaus
    for seite in (1, -1):
        quer, luft = wahl(0.08, 0.055, seite)
        assert 0.0 <= seite * quer <= 0.0276 and luft < ep.LUFT_GENUG_M


def test_linie_ohne_neues_nur_im_streifen_und_abschnitt():
    n = kosten(kasten(np.zeros_like(gang()), (2.90, 3.10, 2.60, 2.70)), FEIN)
    wie = dict(mitte=(3.0, 2.1), achse=(0.0, 1.0), versatz=0.0)
    assert ep.linie_ohne_neues(n, von=0.0, bis=0.4, **wie) is True       # davor
    assert ep.linie_ohne_neues(n, von=0.0, bis=0.6, **wie) is False
    assert ep.linie_ohne_neues(n, von=0.7, bis=1.2, **wie) is True       # dahinter
    assert ep.linie_ohne_neues(n, von=0.7, bis=0.5, **wie) is True       # leerer Abschnitt
    wie['versatz'] = 0.36                                               # 36 cm links vorbei
    assert ep.linie_ohne_neues(n, von=0.0, bis=0.6, **wie) is True


def test_neue_hindernisse_mit_eigenem_abstand():
    d = gang()
    dazu = kasten(d, (2.80, 2.90, 1.95, 2.05))                  # 11 bis 21 cm neben der Laibung
    streng = tw.neue_hindernisse(kosten(dazu, FEIN), karte(d, FEIN))
    weit = tw.neue_hindernisse(kosten(dazu, FEIN), karte(d, FEIN), 0.20)
    assert streng.belegt.sum() > weit.belegt.sum() > 0
    assert tw.neue_hindernisse(kosten(dazu, FEIN), karte(d, FEIN), 0.25).belegt.sum() == 0


# --- Steht etwas in der Tür? (KONZEPT 10.44) --------------------------------------------------

def lichte_nach(messungen, breite=0.62):
    """Lichte nach (Lücke in m oder None, Zeit, laengs); -> (schmaler, etwas_da) je Messung."""
    lichte, aus = ep.Lichte(breite), []
    for weit, t, laengs in messungen:
        luecke = None if weit is None else (0.03 - weit / 2, 0.03 + weit / 2)
        lichte.messung(luecke, t, laengs)
        aus.append((lichte.schmaler, lichte.etwas_da))
    return aus


def test_lichte_leere_tuer_schwankt_auf_der_anfahrt():
    # Karte 0,62 m, wirklich 0,68; am Parkpunkt 0,17, unterwegs bis 6 cm schmaler
    assert lichte_nach([(0.17, 0.0, -0.9), (0.18, 5.0, -0.6), (0.12, 15.0, -0.2),
                        (0.11, 18.0, 0.0), (0.25, 24.0, 0.35)]) == [(False, False)] * 5
    # am Parkpunkt 6 cm schmaler als die Karte
    assert lichte_nach([(0.17, 0.0, -0.9), (0.12, 9.0, -0.2)], 0.73) == [(False, False)] * 2


def test_lichte_jemand_tritt_an_die_zarge():
    # 9 cm schmaler: er wartet; nach 20 s gilt die Tür so, aber zurücksetzen darf er nicht
    assert lichte_nach([(0.17, 0.0, -0.9), (0.08, 5.0, -0.8), (0.08, 24.9, -0.8),
                        (0.08, 25.1, -0.8), (0.08, 26.0, -0.7), (0.17, 27.0, -0.7)]) == [
        (False, False), (True, True), (True, True), (False, True), (False, True),
        (False, False)]
    # geht er dazwischen weg, zählt die Frist neu
    assert lichte_nach([(0.17, 0.0, -0.9), (0.08, 5.0, -0.8), (0.17, 15.0, -0.8),
                        (0.08, 16.0, -0.8), (0.08, 35.0, -0.8)])[-1] == (True, True)


def test_lichte_ohne_luecke_wartet_er_ohne_frist():
    folge = lichte_nach([(0.17, 0.0, -0.9), (None, 1.0, -0.8), (None, 60.0, -0.8),
                         (None, 900.0, -0.8), (0.17, 901.0, -0.8)])
    assert folge == [(False, False)] + [(True, True)] * 3 + [(False, False)]
    # auch gleich am Anfang
    assert lichte_nach([(None, 0.0, -0.9), (None, 60.0, -0.9)]) == [(True, True)] * 2


def test_lichte_wer_schon_dasteht_faellt_gegen_die_karte_auf():
    # Karte 0,72 m (Lücke 0,22), jemand 10 cm in der Tür, von Anfang an
    folge = lichte_nach([(0.12, 0.0, -0.9), (0.12, 19.0, -0.9), (0.12, 21.0, -0.9),
                         (0.12, 30.0, -0.5)], 0.72)
    assert folge == [(True, True), (True, True), (False, True), (False, True)]


def test_lichte_hinter_der_mitte_zaehlt_nicht_als_breite():
    # 0,35 m hinter der Mitte misst der Laser die Tür 9 cm zu breit; danach zurück
    assert lichte_nach([(0.12, 0.0, -0.9), (0.21, 20.0, 0.35), (0.12, 40.0, -0.1)]) == [
        (False, False)] * 3


def test_lichte_ohne_messung_kein_grund_zu_warten():
    lichte = ep.Lichte(0.62)
    lichte.messung((0.0, 0.17), 0.0, -0.9)
    lichte.messung(None, 1.0, -0.8)
    lichte.ohne_messung()
    assert lichte.schmaler is False and lichte.etwas_da is True


def test_breiter_als_die_tuer_der_karte_ist_keine_messung():
    """Jemand vor der Tür verdeckt eine Zarge: Die Lücke endet erst an der Wand dahinter."""
    punkte = [(3.0 + s * w, 2.0 + 0.01 * k) for k in range(8) for s, w in ((-1, 0.31), (1, 0.45))]
    wie = dict(mitte=(3.0, 2.1), achse=(0.0, 1.0), vor=0.15, hinter=0.10)
    befund = {}
    assert ep.versatz_aus_punkten(punkte, befund=befund, breite=0.62, **wie) is None
    assert befund == {'messung': ep.MESSUNG_BREIT}
    assert ep.versatz_aus_punkten(punkte, breite=0.65, **wie) == pytest.approx((-0.20, 0.06))
    assert ep.versatz_aus_punkten(punkte, **wie) == pytest.approx((-0.20, 0.06))


def test_neues_voraus_nur_im_streifen_vor_ihm():
    leer = np.zeros_like(gang())
    for y, blick, davor in ((2.0, 1, True), (2.0, -1, False), (1.35, 1, False)):
        n = kosten(kasten(leer.copy(), (2.95, 3.05, 2.5, 2.6)), FEIN)
        assert ep.neues_voraus(n, (3.0, y, blick * math.pi / 2)) is davor
    n = kosten(kasten(leer.copy(), (3.30, 3.40, 2.5, 2.6)), FEIN)      # neben dem Streifen
    assert ep.neues_voraus(n, (3.0, 2.0, math.pi / 2)) is False


def test_an_enger_tuer_grenzen():
    tuer = {'breite_m': 0.62, 'mitte': [3.0, 2.0], 'achse': [0.0, 1.0]}
    for lage, an in (((3.0, 2.0 - 1.09), True), ((3.0, 2.0 - 1.11), False),
                     ((3.0, 2.59), True), ((3.0, 2.61), False),
                     ((3.44, 1.5), True), ((2.54, 1.5), False)):
        assert ep.an_enger_tuer(lage + (0.0,), [tuer]) is an, lage
    assert ep.an_enger_tuer((3.0, 1.5, 0.0), [dict(tuer, breite_m=ep.NUR_GERADE_M)]) is False
    assert ep.an_enger_tuer((3.0, 1.5, 0.0), [dict(tuer, breite_m=0.9), tuer]) is True
    assert ep.an_enger_tuer((3.0, 1.5, 0.0), []) is False


def test_gemessene_breite_steht_nicht_im_stand():
    park = {'park': (1.0, 2.0), 'breite': 0.62, 'lichte': ep.Lichte(0.62), 'luecke': (0.0, 0.1),
            'klemme': (0.1, -0.02), 'messung': ''}
    assert 'lichte' not in ep.als_liste(park)
    json.dumps(ep.als_liste(park))


# --- Unterwegs neu nachsehen (KONZEPT 10.48) ------------------------------------------------

def test_spaeter_einparken_nur_gruende_die_sich_unterwegs_aendern():
    def e(bleibt=None, **mehr):
        return {'breite_m': 0.74, 'mitte': [3.0, 2.1], 'achse': [0.0, 1.0],
                **({} if bleibt is None else {'bleibt': bleibt}), **mehr}
    breit = {**e(ep.GRUND_BREIT), 'breite_m': 0.88, 'mitte': [1.0, 1.0]}
    for grund in (ep.GRUND_AUSGESCHLOSSEN, ep.GRUND_KEIN_PARKPUNKT):
        assert ep.spaeter_einparken([breit, e(grund)]) == (3.0, 2.1)
    # Breite, zwei Türen dicht hintereinander, Ziel gleich dahinter: daran ändert Fahren nichts
    for grund in (ep.GRUND_BREIT, ep.GRUND_DICHT, ep.GRUND_NAH, None):
        assert ep.spaeter_einparken([breit, e(grund)]) is None
    # die Tür liegt schon hinter ihm
    assert ep.spaeter_einparken([e(ep.GRUND_AUSGESCHLOSSEN, durch=True)]) is None
    assert ep.spaeter_einparken([]) is None and ep.spaeter_einparken(None) is None


def test_nachsehen_erst_nach_einem_stueck_weg_und_nicht_mehr_dicht_davor():
    tuer = (3.0, 2.1)
    assert not ep.nachsehen(tuer, (0.0, 2.1), (ep.NACHSEHEN_WEG_M - 0.01, 2.1))
    assert ep.nachsehen(tuer, (0.0, 2.1), (ep.NACHSEHEN_WEG_M + 0.01, 2.1))
    nah = 3.0 - ep.NACHSEHEN_AB_M
    assert ep.nachsehen(tuer, (0.0, 2.1), (nah - 0.01, 2.1))
    assert not ep.nachsehen(tuer, (0.0, 2.1), (nah + 0.01, 2.1))
    assert not ep.nachsehen(None, (0.0, 2.1), (1.0, 2.1))

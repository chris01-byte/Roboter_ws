"""Türweg (KONZEPT 10.31): Regel ohne ROS.

Erfundene Raster, keine Wohnungsdaten. „Karte“ ist die gespeicherte Karte
(0 frei, 100 belegt, -1 unbekannt), „Kosten“ die aktuelle Kostenkarte
(0..98 frei mit Kosten, 99 näher als der Kreis des Planers, 100 Hindernis)."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from robot_navigation import tuerweg as tw  # noqa: E402

AUFL = 0.05


def feld(groesse=4.0, aufl=AUFL):
    n = int(round(groesse / aufl))
    return np.zeros((n, n), dtype=np.int16)


def mitten(d, aufl=AUFL):
    n = d.shape[0]
    x = (np.arange(n) + 0.5) * aufl
    return np.meshgrid(x, x)                 # X[j, i], Y[j, i]


def wand_mit_tuer(tuer_von=1.0, tuer_bis=1.7, wand_y=(2.0, 2.2)):
    """4 x 4 m, Wand quer bei y 2,0..2,2 mit Öffnung x tuer_von..tuer_bis."""
    d = feld()
    X, Y = mitten(d)
    d[(Y >= wand_y[0]) & (Y <= wand_y[1]) & ~((X >= tuer_von) & (X <= tuer_bis))] = 100
    return d


def karte(d, aufl=AUFL):
    return tw.Gitter(d.ravel(), d.shape[1], d.shape[0], aufl, 0.0, 0.0)


def kosten(d, aufl=AUFL):
    return tw.Gitter(d.ravel(), d.shape[1], d.shape[0], aufl, 0.0, 0.0,
                     belegt_ab=tw.KOSTEN_HINDERNIS)


def setze(d, x_von, x_bis, y_von, y_bis, wert):
    X, Y = mitten(d)
    d[(X >= x_von) & (X <= x_bis) & (Y >= y_von) & (Y <= y_bis)] = wert


# --- Raster --------------------------------------------------------------------

def test_gitter_belegt_ab_schwelle_unbekannt_und_ausserhalb():
    d = feld(1.0)
    d[0, 0], d[0, 1], d[0, 2] = 64, 65, -1
    g = karte(d)
    assert not g.belegt_bei(0.025, 0.025)            # 64: frei
    assert g.belegt_bei(0.075, 0.025)                # 65: belegt
    assert g.belegt_bei(0.125, 0.025)                # unbekannt
    assert g.belegt_bei(-0.01, 0.5) and g.belegt_bei(0.5, 1.01)      # außerhalb
    assert g.wert(-0.01, 0.5) == -1 and g.wert(0.075, 0.025) == 65


def test_kostenkarte_nur_hindernis_ist_belegt_nicht_der_kreis_des_planers():
    d = feld(1.0)
    d[0, 0], d[0, 1], d[0, 2] = 99, 100, -1
    g = kosten(d)
    assert not g.belegt_bei(0.025, 0.025)            # 99: kein Hindernis
    assert g.belegt_bei(0.075, 0.025)
    assert g.belegt_bei(0.125, 0.025)                # unbekannt zählt als belegt


def wand_schraeg(alpha_grad, dicke, tuer=0.70, schub=(0.0, 0.0), groesse=6.0,
                 seitenwand=0.0):
    """Wand unter dem Winkel alpha durch die Mitte des Felds (plus schub), mit einer
    Öffnung der Breite tuer in der Mitte. seitenwand > 0: am linken Rand der
    Öffnung läuft eine Wand dieser Dicke 1,5 m weit nach hinten weg (Tür in der
    Ecke). Rückgabe (Raster, Türmitte, Normale)."""
    d = feld(groesse)
    X, Y = mitten(d)
    cx, cy = groesse / 2 + schub[0], groesse / 2 + schub[1]
    a = math.radians(alpha_grad)
    lx, ly = math.cos(a), math.sin(a)                 # längs der Wand
    laengs = (X - cx) * lx + (Y - cy) * ly
    quer = -(X - cx) * ly + (Y - cy) * lx
    d[(np.abs(quer) <= dicke / 2) & (np.abs(laengs) > tuer / 2)] = 100
    if seitenwand > 0.0:
        im_streifen = (laengs >= tuer / 2) & (laengs <= tuer / 2 + seitenwand)
        d[im_streifen & (quer >= 0.0) & (quer <= 1.5)] = 100
    return d, (cx, cy), (-ly, lx)


def weg_durch(mitte, normale, schraeg_grad=20.0, seitlich=0.08, lang=1.3):
    """Gerader Weg durch die Öffnung, schräg zur Normalen und seitlich versetzt."""
    w = math.atan2(normale[1], normale[0]) + math.radians(schraeg_grad)
    tx, ty = math.cos(w), math.sin(w)
    sx, sy = -normale[1] * seitlich, normale[0] * seitlich
    return tw.gerade((mitte[0] + sx - tx * lang, mitte[1] + sy - ty * lang),
                     (mitte[0] + sx + tx * lang, mitte[1] + sy + ty * lang))


@pytest.mark.parametrize('alpha', [0, 17, 30, 45, 73, 90, 135])
@pytest.mark.parametrize('dicke', [0.05, 0.15, 0.30])
def test_tuer_in_duenner_und_dicker_wand_beliebig_im_raster(alpha, dicke):
    """Wände liegen in echten Karten beliebig im Raster und sind oft nur ein Feld
    dick: Mitte, Achse und Breite müssen trotzdem stimmen."""
    for schub in ((0.0, 0.0), (0.013, 0.031), (0.024, 0.049), (0.037, 0.008)):
        for schraeg in (-20.0, 0.0, 20.0):
            d, mitte, normale = wand_schraeg(alpha, dicke, schub=schub)
            st = tw.engstellen(karte(d), weg_durch(mitte, normale, schraeg))
            lage = f'alpha {alpha}, dicke {dicke}, schub {schub}, schräg {schraeg}'
            assert len(st) == 1, lage
            s = st[0]
            ab = (s['mitte'][0] - mitte[0], s['mitte'][1] - mitte[1])
            laengs_wand = abs(-ab[0] * normale[1] + ab[1] * normale[0])
            quer_wand = abs(ab[0] * normale[0] + ab[1] * normale[1])
            assert laengs_wand <= 0.04, lage              # Mitte der Öffnung
            assert quer_wand <= dicke / 2 + 0.08, lage
            assert s['breite'] == pytest.approx(0.70, abs=0.09), lage
            cos_achse = s['achse'][0] * normale[0] + s['achse'][1] * normale[1]
            assert cos_achse >= math.cos(math.radians(5.0)), lage


@pytest.mark.parametrize('alpha', [0, 30, 73])
@pytest.mark.parametrize('seitenwand', [0.05, 0.15])
def test_tuer_in_der_ecke_neben_einer_seitenwand(alpha, seitenwand):
    """Tür am Ende eines Flurs: An einem Pfosten läuft eine Wand längs der
    Durchfahrt weiter. Die Achse bleibt senkrecht zur Türwand."""
    for schub in ((0.0, 0.0), (0.024, 0.049)):
        d, mitte, normale = wand_schraeg(alpha, 0.10, schub=schub, seitenwand=seitenwand)
        st = tw.engstellen(karte(d), weg_durch(mitte, normale, 10.0, seitlich=-0.05))
        assert len(st) == 1, (alpha, seitenwand, schub)
        s = st[0]
        cos_achse = s['achse'][0] * normale[0] + s['achse'][1] * normale[1]
        # bekannte Grenze: Die Seitenwand zieht die Achse schief (bis 11 Grad)
        assert cos_achse >= math.cos(math.radians(11.0)), (alpha, seitenwand, schub)
        assert s['breite'] == pytest.approx(0.70, abs=0.09)
        # ... und zwar hinter der Tür von der Seitenwand weg, kaum auf sie zu
        zur_seitenwand = normale[1] * s['achse'][0] - normale[0] * s['achse'][1]
        assert zur_seitenwand <= math.sin(math.radians(4.0)), (alpha, seitenwand, schub)
        # die Tiefe ist die der Türwand, nicht die der Seitenwand
        assert s['vor'] + s['hinter'] <= 0.10 + 0.11, (alpha, seitenwand, schub)


def test_luecke_zwischen_moebel_und_wand():
    """Keine Tür, aber eine Engstelle: 0,70 m zwischen einer Wand und der Ecke
    eines Schranks. Achse längs der Wand."""
    d = feld()
    setze(d, 0.0, 0.1, 0.0, 4.0, 100)                # Wand links, Fläche bei x = 0,10
    setze(d, 0.8, 1.4, 1.8, 2.4, 100)                # Schrank ab x = 0,80
    st = tw.engstellen(karte(d), tw.gerade((0.5, 0.6), (0.4, 3.6)))
    assert len(st) == 1
    s = st[0]
    assert s['breite'] == pytest.approx(0.70, abs=0.06)
    assert s['mitte'][0] == pytest.approx(0.45, abs=0.04)
    assert s['mitte'][1] == pytest.approx(2.1, abs=0.1)
    assert s['achse'][1] >= math.cos(math.radians(5.0))
    assert s['vor'] + s['hinter'] == pytest.approx(0.6, abs=0.06)      # Tiefe des Schranks


def test_ecke_eines_raums_und_einzelne_wand_sind_keine_engstelle():
    d = feld()
    setze(d, 0.0, 0.1, 0.0, 4.0, 100)                # Wand links
    setze(d, 0.0, 4.0, 3.9, 4.0, 100)                # Wand oben
    g = karte(d)
    # an der Wand entlang, weit weg von der anderen
    assert tw.engstellen(g, tw.gerade((0.45, 0.5), (0.45, 2.5))) == []
    # im Bogen durch die Ecke
    bogen = [(0.45, 2.0)] + [(0.45 + 0.3 * (1 - math.cos(a)), 3.2 + 0.3 * math.sin(a))
                             for a in np.radians(np.arange(0, 91, 10))] + [(2.5, 3.5)]
    assert tw.tuerweg_plan(g, kosten(d), bogen, bogen[0], bogen[-1])[0] is None


def test_querschnitt_zu_schraeg_zur_fahrt_zaehlt_nicht():
    """Hindernisse vor und hinter Amadeus (statt links und rechts) sind kein Querschnitt."""
    d, mitte, normale = wand_schraeg(0, 0.15)
    g = karte(d)
    fast_laengs = weg_durch(mitte, normale, schraeg_grad=65.0, seitlich=0.0, lang=0.4)
    assert tw.engstellen(g, fast_laengs) == []
    assert len(tw.engstellen(g, weg_durch(mitte, normale, schraeg_grad=40.0, seitlich=0.0))) == 1


def test_punkt_ausserhalb_der_karte_hat_keinen_querschnitt():
    g = karte(wand_mit_tuer())
    assert tw.querschnitt_bei(g, -3.0, 2.0, 0.0, 1.0) is None
    assert tw.querschnitt_bei(g, 2.0, 9.0, 0.0, 1.0) is None
    breite, links, rechts = tw.querschnitt_bei(g, 1.35, 2.1, 0.0, 1.0)
    assert breite == pytest.approx(0.70, abs=0.03)
    assert links[0] < 1.0 < 1.7 < rechts[0]


def test_neu_abtasten_gleichmaessig_und_ohne_doppelte_punkte():
    p = tw.neu_abtasten([(0.0, 0.0), (0.12, 0.0), (0.12, 0.0), (0.12, 0.13)])
    d = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:])]
    assert all(0 < x <= tw.SCHRITT_M + 1e-9 for x in d)
    assert p[-1] == (0.12, 0.13)


# --- Engstellen der gespeicherten Karte ------------------------------------------

def test_engstelle_mitte_achse_breite_bei_schraeger_durchfahrt():
    g = karte(wand_mit_tuer())
    st = tw.engstellen(g, tw.gerade((0.9, 1.0), (1.8, 3.2)))
    assert len(st) == 1
    s = st[0]
    assert s['breite'] == pytest.approx(0.70, abs=0.06)
    assert s['mitte'][0] == pytest.approx(1.35, abs=0.04)
    assert s['mitte'][1] == pytest.approx(2.1, abs=0.15)
    assert s['achse'][1] > 0.98                      # senkrecht zur Wand, in Fahrrichtung


def test_achse_zeigt_in_fahrrichtung_auch_rueckwaerts_durch_die_tuer():
    g = karte(wand_mit_tuer())
    st = tw.engstellen(g, tw.gerade((1.8, 3.2), (0.9, 1.0)))
    assert len(st) == 1 and st[0]['achse'][1] < -0.98


@pytest.mark.parametrize('wand_y', [(2.0, 2.04), (2.0, 2.2), (1.9, 2.3)])
def test_duenne_und_dicke_wand(wand_y):
    """Ein Feld dünn bis 0,40 m Laibung: dieselbe Mitte, Achse senkrecht."""
    g = karte(wand_mit_tuer(wand_y=wand_y))
    st = tw.engstellen(g, tw.gerade((1.0, 1.0), (1.7, 3.2)))
    assert len(st) == 1
    assert st[0]['mitte'][0] == pytest.approx(1.35, abs=0.04)
    assert abs(st[0]['achse'][0]) < 0.12


def test_breiter_durchgang_und_freier_raum_sind_keine_engstelle():
    d = wand_mit_tuer(tuer_von=0.8, tuer_bis=1.9)    # 1,10 m
    weg = tw.gerade((0.9, 0.8), (1.8, 3.2))
    assert tw.engstellen(karte(d), weg) == []
    assert tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1]) == (None, [])


def test_grenze_der_engstelle_bei_090_m():
    schmal = wand_mit_tuer(tuer_von=1.0, tuer_bis=1.85)     # 0,85 m
    breit = wand_mit_tuer(tuer_von=1.0, tuer_bis=2.0)       # 1,00 m
    assert len(tw.engstellen(karte(schmal), tw.gerade((1.4, 1.0), (1.45, 3.2)))) == 1
    assert tw.engstellen(karte(breit), tw.gerade((1.5, 1.0), (1.5, 3.2))) == []


def test_langer_enger_flur_ist_keine_tuer():
    d = feld()
    X, Y = mitten(d)
    d[(Y >= 1.0) & (Y <= 3.0) & ~((X >= 1.6) & (X <= 2.4))] = 100     # 0,80 m über 2 m
    weg = tw.gerade((2.0, 0.3), (2.0, 3.7))
    assert tw.engstellen(karte(d), weg) == []
    assert tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])[0] is None


def test_versetzte_tueren_dicht_hintereinander_bleiben_wie_geplant():
    """Zwei versetzte Türen im Abstand von 0,5 m: Die geraden Strecken griffen
    ineinander, also bleibt der Weg des Planers."""
    d = wand_mit_tuer(tuer_von=1.0, tuer_bis=1.7, wand_y=(1.8, 1.9))
    X, Y = mitten(d)
    d[(Y >= 2.3) & (Y <= 2.4) & ~((X >= 1.3) & (X <= 2.0))] = 100
    d[(Y > 1.9) & (Y < 2.3) & ((X < 0.9) | (X > 2.1))] = 100
    weg = [(1.35, 1.0), (1.35, 1.85), (1.65, 2.35), (1.65, 3.2)]
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile is None
    assert len(befund) >= 2 and all('bleibt' in e for e in befund)
    assert tw.GRUND_DICHT in [e['bleibt'] for e in befund]


def test_versetzter_durchgang_gerade_nur_wenn_die_kontur_frei_bleibt():
    """Ein enger Durchgang mit einem Versatz von 0,15 m: Die engste Stelle liegt
    schräg zwischen zwei Ecken. Eine gerade Strecke gibt es nur, wenn die Kontur
    auf ihr nichts berührt; die Achse weicht höchstens 10 Grad vom engsten
    Paar ab."""
    d = feld()
    X, Y = mitten(d)
    d[(Y >= 1.7) & (Y < 2.0) & ~((X >= 1.0) & (X <= 1.7))] = 100
    d[(Y >= 2.0) & (Y <= 2.3) & ~((X >= 1.15) & (X <= 1.85))] = 100
    weg = [(1.35, 0.8), (1.35, 1.8), (1.5, 2.2), (1.5, 3.2)]
    st = tw.engstellen(karte(d), weg)
    assert len(st) == 1
    assert st[0]['breite'] == pytest.approx(0.55, abs=0.05)
    assert st[0]['mitte'] == pytest.approx((1.425, 2.0), abs=0.04)
    assert st[0]['achse'][1] >= math.cos(math.radians(4.8 + tw.ACHSE_ABWEICHUNG_MAX_GRAD + 0.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    if teile is not None:
        _art, vor, hinter = teile[1]
        assert tw.kontur_frei(kosten(d), vor, hinter)
    else:
        assert befund[0]['bleibt'] == tw.GRUND_BELEGT


def test_zu_schmale_stelle_ist_keine_durchfahrt():
    d = wand_mit_tuer(tuer_von=1.0, tuer_bis=1.44)   # 0,44 m: schmaler als die Kontur
    assert tw.engstellen(karte(d), tw.gerade((1.22, 1.0), (1.22, 3.2))) == []
    assert 0.44 < tw.BREITE_MIN_M == pytest.approx(2 * tw.KONTUR_HALB_M)


@pytest.mark.parametrize('wand_y, tiefe',
                         [((2.0, 2.04), 0.0), ((2.0, 2.2), 0.2), ((1.9, 2.3), 0.4)])
def test_tiefe_der_engstelle_ist_die_dicke_der_wand(wand_y, tiefe):
    g = karte(wand_mit_tuer(wand_y=wand_y))
    st = tw.engstellen(g, tw.gerade((1.2, 1.0), (1.5, 3.2)))
    assert len(st) == 1
    assert st[0]['vor'] + st[0]['hinter'] == pytest.approx(tiefe, abs=0.06)
    mitte_wand = (wand_y[0] + wand_y[1]) / 2
    assert st[0]['mitte'][1] - st[0]['vor'] == pytest.approx(mitte_wand - tiefe / 2, abs=0.06)


def test_lage_auf_dem_weg_steigt_in_fahrrichtung():
    d = wand_mit_tuer(wand_y=(1.2, 1.3))
    X, Y = mitten(d)
    d[(Y >= 2.9) & (Y <= 3.0) & ~((X >= 2.0) & (X <= 2.7))] = 100
    st = tw.engstellen(karte(d), [(1.2, 0.3), (1.4, 1.25), (2.3, 2.95), (2.5, 3.8)])
    assert len(st) == 2 and st[0]['weg_m'] < st[1]['weg_m']
    assert st[0]['weg_m'] == pytest.approx(0.95, abs=0.1)


# --- Plan: davor, gerade hindurch, dahinter --------------------------------------

def test_plan_vor_und_hinter_der_tuer_auf_der_achse():
    d = wand_mit_tuer()
    weg = tw.gerade((0.6, 0.6), (2.2, 3.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert [t[0] for t in teile] == ['planer', 'gerade', 'planer']
    _a, vor, hinter = teile[1]
    assert vor[0] == pytest.approx(1.35, abs=0.05) and hinter[0] == pytest.approx(1.35, abs=0.05)
    assert vor[1] < 2.0 - 0.3 and hinter[1] > 2.2 + 0.3
    assert teile[0][1] is None and teile[0][2] == vor
    assert teile[2][1] == hinter and teile[2][2] is None
    assert len(befund) == 1 and 'bleibt' not in befund[0]
    assert befund[0]['vor'] == [round(vor[0], 3), round(vor[1], 3)]


def test_vorlauf_gezaehlt_ab_rand_der_engstelle():
    """Bei 0,40 m Laibung liegt der Punkt davor weiter von der Mitte als bei dünner Wand."""
    weg = tw.gerade((1.35, 0.4), (1.35, 3.6))
    ab = {}
    for name, wand_y in (('duenn', (2.0, 2.04)), ('dick', (1.9, 2.3))):
        d = wand_mit_tuer(wand_y=wand_y)
        teile, _b = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
        ab[name] = teile[1][2][1] - teile[1][1][1]          # Länge der Geraden
    assert ab['dick'] > ab['duenn'] + 0.25
    assert ab['duenn'] >= 2 * tw.VORLAUF_MIN_M


def test_start_oder_ziel_nah_an_der_tuer_bleibt_wie_geplant():
    d = wand_mit_tuer()
    weg = tw.gerade((1.3, 1.6), (1.4, 3.5))          # Start 0,5 m vor der Mitte
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] == tw.GRUND_NAH
    weg = tw.gerade((1.3, 0.5), (1.4, 2.6))          # Ziel 0,5 m hinter der Mitte
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] == tw.GRUND_NAH


def test_zwei_tueren_hintereinander():
    d = wand_mit_tuer(wand_y=(1.2, 1.3))
    X, Y = mitten(d)
    d[(Y >= 2.9) & (Y <= 3.0) & ~((X >= 2.0) & (X <= 2.7))] = 100
    weg = [(1.2, 0.3), (1.4, 1.25), (2.3, 2.95), (2.5, 3.8)]
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert [t[0] for t in teile] == ['planer', 'gerade', 'planer', 'gerade', 'planer']
    assert teile[2][1] == teile[1][2] and teile[2][2] == teile[3][1]
    assert len(befund) == 2


# --- Nur die gespeicherte Karte macht eine Tür -----------------------------------

def test_hindernis_nur_im_laser_macht_keine_engstelle():
    """Eine Kiste, die nur die aktuelle Kostenkarte kennt, 0,7 m neben einer Wand:
    für den Türweg keine Engstelle, der Weg des Planers bleibt."""
    d_karte = feld()
    setze(d_karte, 0.0, 0.1, 0.0, 4.0, 100)                     # Wand links
    d_kosten = d_karte.copy()
    setze(d_kosten, 0.8, 1.1, 1.8, 2.1, 100)                    # Kiste: Lücke 0,70 m
    weg = tw.gerade((0.45, 0.5), (0.45, 3.5))
    # Gegenprobe: Auf der Kostenkarte gesucht, wäre es eine Engstelle
    assert len(tw.engstellen(karte(d_kosten), weg)) == 1
    assert tw.engstellen(karte(d_karte), weg) == []
    assert tw.tuerweg_plan(karte(d_karte), kosten(d_kosten), weg, weg[0], weg[-1]) == (None, [])


# --- Im Zweifel der Weg des Planers ----------------------------------------------

def test_neues_hindernis_in_der_tuer_bleibt_weg_des_planers():
    d = wand_mit_tuer()
    k = d.copy()
    setze(k, 1.25, 1.3, 2.3, 2.35, 100)              # 0,05 m neben der Achse, hinter der Tür
    weg = tw.gerade((0.6, 0.6), (2.2, 3.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] == tw.GRUND_BELEGT


def test_hindernis_neben_dem_streifen_der_kontur_stoert_nicht():
    d = wand_mit_tuer()
    k = d.copy()
    setze(k, 1.70, 1.75, 2.5, 2.55, 100)             # 0,35 m neben der Achse
    weg = tw.gerade((0.6, 0.6), (2.2, 3.5))
    teile, _befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is not None


def test_kreis_des_planers_in_der_tuer_sperrt_die_gerade_nicht():
    """Kosten 99 (näher als der Kreis des Planers) sind kein Hindernis: Gerade
    dort, wo der Planer selbst kaum durchkommt, ist der Türweg gefragt."""
    d = wand_mit_tuer(tuer_von=1.0, tuer_bis=1.66)   # 0,66 m
    k = d.copy()
    X, Y = mitten(k)
    k[(k == 0) & (Y >= 1.75) & (Y <= 2.45)] = 99
    k[(k == 99) & (np.abs(X - 1.33) < 0.03)] = 0     # dem Planer bleibt ein Feld
    weg = tw.gerade((1.33, 0.5), (1.33, 3.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is not None and 'bleibt' not in befund[0]


def test_unbekannt_in_der_aktuellen_kostenkarte_sperrt_die_gerade():
    d = wand_mit_tuer()
    k = d.copy()
    setze(k, 1.3, 1.4, 2.5, 2.55, -1)
    weg = tw.gerade((0.6, 0.6), (2.2, 3.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] in (tw.GRUND_BELEGT, tw.GRUND_VORLAUF)


def test_kontur_frei_grenze_des_streifens():
    d = feld()
    setze(d, 2.30, 2.35, 2.0, 2.05, 100)             # Feld x 2,30..2,35
    g = kosten(d)
    # Achse bei x = 2,0: Streifen bis 2,25 -> frei; Achse bei 2,06: bis 2,31 -> belegt
    assert tw.kontur_frei(g, (2.0, 1.0), (2.0, 3.0))
    assert not tw.kontur_frei(g, (2.06, 1.0), (2.06, 3.0))
    # vor dem Anfang und hinter dem Ende der Strecke zählt nichts
    assert tw.kontur_frei(g, (2.2, 2.2), (2.2, 3.0))
    assert tw.kontur_frei(g, (2.2, 1.0), (2.2, 1.9))
    # schräge Strecke: dasselbe Hindernis im Streifen
    assert not tw.kontur_frei(g, (1.6, 1.4), (3.0, 2.6))


def test_kontur_halb_ist_breiter_als_die_halbe_kontur_ohne_polster():
    assert tw.KONTUR_HALB_M == pytest.approx(0.23 + 0.02)


def test_vorlaufpunkt_rueckt_naeher_wenn_der_bevorzugte_nicht_frei_ist():
    d = wand_mit_tuer()
    k = d.copy()
    setze(k, 1.2, 1.5, 1.35, 1.55, 80)               # teuer, aber kein Hindernis
    weg = tw.gerade((1.35, 0.3), (1.35, 3.7))
    teile, _b = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    vor = teile[1][1]
    assert 2.0 - 0.5 < vor[1] <= 2.0 - tw.VORLAUF_MIN_M + 0.06
    # Gegenprobe ohne die teuren Felder: der bevorzugte Vorlauf
    teile, _b = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile[1][1][1] == pytest.approx(2.0 - tw.VORLAUF_M, abs=0.08)


def test_kein_freier_vorlaufpunkt_bleibt_weg_des_planers():
    d = wand_mit_tuer()
    k = d.copy()
    setze(k, 1.0, 1.7, 1.3, 1.99, 80)                # alles vor der Tür teuer
    weg = tw.gerade((1.35, 0.3), (1.35, 3.7))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] == tw.GRUND_VORLAUF


def test_vorlaufpunkt_muss_auch_in_der_gespeicherten_karte_frei_sein():
    """Die Kostenkarte allein genügt nicht (etwa kurz nach dem Leeren der Laserebene)."""
    d = wand_mit_tuer()
    weg = tw.gerade((1.35, 0.3), (1.35, 3.7))
    frei = feld()                                     # Kostenkarte ohne jede Wand
    alles_belegt = np.full_like(d, 100)
    st = tw.engstellen(karte(d), weg)[0]
    assert tw.vorlaufpunkt(kosten(frei), karte(d), st['mitte'], st['achse'], -1.0, 0.0)
    assert tw.vorlaufpunkt(kosten(frei), karte(alles_belegt), st['mitte'], st['achse'],
                           -1.0, 0.0) is None


def test_umweg_zulaessig():
    planer = tw.gerade((0.0, 0.0), (4.0, 0.0))
    assert tw.umweg_zulaessig(planer, [(0.0, 0.0), (2.0, 0.6), (4.0, 0.0)])
    lang = [(0.0, 0.0), (0.0, 3.0), (4.0, 3.0), (4.0, 0.0)]
    assert not tw.umweg_zulaessig(planer, lang)
    grenze = tw.UMWEG_FAKTOR * 4.0 + tw.UMWEG_FEST_M
    assert tw.umweg_zulaessig(planer, [(0.0, 0.0), (grenze - 0.01, 0.0)])
    assert not tw.umweg_zulaessig(planer, [(0.0, 0.0), (grenze + 0.01, 0.0)])


def test_gerade_endet_genau_und_bleibt_im_schritt():
    p = tw.gerade((0.0, 0.0), (0.33, 0.0))
    assert p[0] == (0.0, 0.0) and p[-1] == pytest.approx((0.33, 0.0))
    assert all(b[0] - a[0] <= tw.SCHRITT_M + 1e-9 for a, b in zip(p, p[1:]))
    assert tw.gerade((1.0, 1.0), (1.0, 1.0)) == [(1.0, 1.0), (1.0, 1.0)]


def test_weg_mit_weniger_als_drei_punkten():
    d = wand_mit_tuer()
    assert tw.engstellen(karte(d), [(1.35, 2.08), (1.35, 2.1)]) == []


def test_umweg_grenze_haelt_den_faktor():
    """Ein Umweg von 45 % auf 4 m (6,8 m statt 4 m) ist zu lang; 25 % sind zulässig."""
    planer = tw.gerade((0.0, 0.0), (4.0, 0.0))
    assert not tw.umweg_zulaessig(planer, [(0.0, 0.0), (6.8, 0.0)])
    assert tw.umweg_zulaessig(planer, [(0.0, 0.0), (5.0, 0.0)])


def test_verfeinerte_achse_nur_nahe_der_ersten_schaetzung():
    """Liegen die Wandstücke neben der Öffnung nicht in einer Linie (hier 23 Grad
    versetzt), bleibt die erste Schätzung aus dem engsten Paar."""
    d = feld()
    setze(d, 1.0, 1.3, 2.3, 2.35, 100)               # links, 0,30 m höher
    setze(d, 1.7, 2.0, 2.0, 2.05, 100)               # rechts
    g = karte(d)
    quer = (-1.0, 0.0)                               # von rechts nach links
    achse = (0.0, 1.0)
    u = tw.achse_verfeinern(g, (1.5, 2.17), quer, achse, 0.3, 0.3, 0.4)
    assert u == quer
    # Gegenprobe: gerade Wand mit einem Feld Versatz verfeinert die Richtung
    d = feld()
    setze(d, 1.0, 1.3, 2.05, 2.1, 100)
    setze(d, 1.7, 2.0, 2.0, 2.05, 100)
    u = tw.achse_verfeinern(karte(d), (1.5, 2.05), quer, achse, 0.05, 0.05, 0.4)
    assert u != quer and math.degrees(math.acos(-u[0])) < tw.ACHSE_ABWEICHUNG_MAX_GRAD


def test_eine_fehlende_messung_trennt_die_engstelle_nicht(monkeypatch):
    """Fällt am Wegpunkt in der Mitte einer Tür ein Querschnitt aus (Raster), bleibt
    es eine Engstelle; zwei getrennte gälten als zu dicht und blieben wie geplant."""
    d = wand_mit_tuer(wand_y=(1.9, 2.3))
    echt = tw.querschnitt_bei

    def mit_luecke(g, x, y, tx, ty):
        if abs(y - 2.1) < tw.SCHRITT_M / 2:
            return None
        return echt(g, x, y, tx, ty)
    monkeypatch.setattr(tw, 'querschnitt_bei', mit_luecke)
    weg = tw.gerade((1.35, 0.4), (1.35, 3.7))
    st = tw.engstellen(karte(d), weg)
    assert len(st) == 1
    assert st[0]['vor'] + st[0]['hinter'] == pytest.approx(0.4, abs=0.06)
    teile, _befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile is not None


def test_abstand_zu_belegt():
    d = feld(1.0)
    d[10, 10] = 100                                  # Feld um (0,525, 0,525)
    g = karte(d)
    assert g.abstand_zu_belegt(0.525, 0.525) == pytest.approx(0.0)
    assert g.abstand_zu_belegt(0.725, 0.525) == pytest.approx(0.2)
    assert g.abstand_zu_belegt(-1.0, 0.5) == 0.0                 # außerhalb: wie belegt


def test_laserrauschen_an_den_pfosten_sperrt_die_gerade_nicht():
    """Der Laser markiert die Pfosten einer 0,66-m-Tür bis zwei Felder in die Öffnung
    hinein (Rauschen, Raster). Das gehört zur Wand der Karte, nicht zu einem neuen
    Hindernis: Die gerade Strecke bleibt. Ein Feld weiter in der Öffnung ist neu."""
    d = wand_mit_tuer(tuer_von=1.0, tuer_bis=1.66)
    k = d.copy()
    setze(k, 1.0, 1.10, 2.0, 2.2, 100)               # zwei Felder Rauschen links
    setze(k, 1.56, 1.66, 2.0, 2.2, 100)              # und rechts
    weg = tw.gerade((1.33, 0.5), (1.33, 3.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is not None and 'bleibt' not in befund[0]
    # Gegenprobe: mit der ganzen Kostenkarte als Hindernis wäre die Strecke belegt
    voll = tw.Gitter(k.ravel(), k.shape[1], k.shape[0], AUFL, 0.0, 0.0, belegt_ab=100)
    _a, vor, hinter = teile[1]
    assert not tw.kontur_frei(voll, vor, hinter)
    # ein Feld weiter in der Öffnung ist ein neues Hindernis
    setze(k, 1.10, 1.15, 2.05, 2.1, 100)
    teile, befund = tw.tuerweg_plan(karte(d), kosten(k), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] == tw.GRUND_BELEGT


def test_neu_abstand_aus_rastern_und_rauschen():
    g5, g3 = karte(feld(1.0)), karte(feld(1.02, 0.03), 0.03)
    assert tw.neu_abstand_m(g5, g3) == pytest.approx(0.05 + 0.015 + tw.LASER_RAUSCHEN_M)
    assert 0.02 <= tw.LASER_RAUSCHEN_M <= 0.04


def test_gespeicherte_karte_im_streifen_bleibt_weg_des_planers(monkeypatch):
    """Ein Pfeiler der Karte hinter der Tür, 0,17 m neben der Achse: Die Kontur
    streifte ihn auf der geraden Strecke (Engstelle fest vorgegeben, damit nur die
    Prüfung des Streifens wirkt)."""
    d = wand_mit_tuer()                              # Achse x = 1,35
    setze(d, 1.52, 1.57, 2.45, 2.5, 100)
    st = {'mitte': (1.35, 2.1), 'achse': (0.0, 1.0), 'breite': 0.7, 'vor': 0.1,
          'hinter': 0.1, 'weg_m': 1.6}
    monkeypatch.setattr(tw, 'engstellen', lambda _k, _w: [dict(st)])
    weg = tw.gerade((1.35, 0.5), (1.35, 3.5))
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile is None and befund[0]['bleibt'] == tw.GRUND_KARTE
    # Gegenprobe ohne Pfeiler: gerade
    d = wand_mit_tuer()
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert teile is not None and 'bleibt' not in befund[0]


def test_gang_zwischen_moebeln_wird_eine_engstelle():
    """Zwei Engstellen in einer Linie dicht hintereinander (Schrankpaar, dann Tür):
    eine gerade Strecke durch beide statt keiner."""
    d = wand_mit_tuer(tuer_von=1.0, tuer_bis=1.72, wand_y=(1.8, 1.9))
    X, Y = mitten(d)
    d[(Y >= 2.25) & (Y <= 2.35) & ~((X >= 1.0) & (X <= 1.72))] = 100
    weg = tw.gerade((1.36, 0.4), (1.36, 3.7))
    roh = tw.engstellen(karte(d), weg)
    assert len(roh) == 2 and tw.dicht_folgend(roh[0], roh[1])
    teile, befund = tw.tuerweg_plan(karte(d), kosten(d), weg, weg[0], weg[-1])
    assert [t[0] for t in teile] == ['planer', 'gerade', 'planer']
    assert len(befund) == 1 and befund[0]['teile'] == 2 and 'bleibt' not in befund[0]
    _a, vor, hinter = teile[1]
    assert vor[1] < 1.8 - 0.2 and hinter[1] > 2.35 + 0.2
    assert vor[0] == pytest.approx(1.36, abs=0.04) and hinter[0] == pytest.approx(1.36, abs=0.04)


def test_zusammenfassen_nur_in_einer_linie():
    a = {'mitte': (0.0, 0.0), 'achse': (0.0, 1.0), 'breite': 0.7, 'vor': 0.05, 'hinter': 0.05,
         'weg_m': 1.0}
    gerade = dict(a, mitte=(0.0, 0.5), weg_m=1.5)
    eine = tw.zusammenfassen(a, gerade)
    assert eine['mitte'] == pytest.approx((0.0, 0.25)) and eine['achse'] == pytest.approx((0, 1))
    assert eine['vor'] == pytest.approx(0.3) and eine['hinter'] == pytest.approx(0.3)
    assert eine['teile'] == 2 and eine['breite'] == 0.7
    schraeg = dict(a, achse=(math.sin(math.radians(20)), math.cos(math.radians(20))),
                   mitte=(0.0, 0.5), weg_m=1.5)
    assert tw.zusammenfassen(a, schraeg) is None                 # Achsen 20 Grad auseinander
    versetzt = dict(a, mitte=(0.2, 0.5), weg_m=1.5)
    assert tw.zusammenfassen(a, versetzt) is None                # Mitten 22 Grad neben der Achse
    lang = dict(a, mitte=(0.0, 2.5), hinter=0.1, weg_m=3.5)
    assert tw.zusammenfassen(a, lang) is None                    # länger als ein Flur

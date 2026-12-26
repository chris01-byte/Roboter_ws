"""Spur des Pakets Freikommen (freikommen_spur.py, Commit F1, ohne ROS).

Entwurf Freikommen 3.1 und 2.2, Entscheidungen 4.2 (strenge Regel, Rand
2 cm) und 4.8 (Alter 25 s). Alle Sollwerte mit der Aufnahmeregel des
Fahrtors gerechnet: Spurpunkte nur aus Vorwaertsfahrt, Drehen auf der Stelle
erzeugt keinen. Die Odometrie wird in 5-mm-Schritten eingespielt (0,10 m/s
bei 20 Hz), die Spur waehlt die Punkte selbst.

Sollwerte aus Tabelle 2.2 (Rand 0,02 m): gerade 0,40; gedreht 3 Grad 0,26;
4 Grad keine; Wende keine; Bogen R 2 / 3 / 5 m 0,20 / 0,26 / 0,36; Lage
2 cm neben der Spur 0,40, 3 cm keine; Wende plus 0,30 m vorwaerts 0,28, die
Achse endet vor dem Wendepunkt. Eigenschaft ueber Zufallsspuren: Jede bei
der Rueckfahrt erreichte Achslage liegt hoechstens RAND_M von einer frueheren
Achslage.
"""

import math
from pathlib import Path
import random
import sys

import pytest
import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO = PACKAGE_ROOT.parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_navigation import freikommen_spur as fs  # noqa: E402
from robot_navigation.freikommen_spur import (  # noqa: E402
    ANHALTEWEG_M, GIER_GRENZE_RAD, RAND_M, RUECK_MAX_M, RUECK_MIN_M,
    SPUR_ALTER_S, ZUL_MIN_M, Spur, abstand_kettenlinie, auf_kette,
    heckpunkte, im_gehaeuse)

ODOM_SCHRITT_M = 0.005
TAKT_S = 0.05
START_S = 100.0


class Fahrt:
    """Spielt Odometrie aus Vorwaertsfahrt in eine Spur (Aufnahmeregel des Tors)."""

    def __init__(self, x=0.0, y=0.0, gier=0.0, zeit=START_S, spur=None):
        self.x, self.y, self.gier, self.zeit = x, y, gier, zeit
        self.spur = spur if spur is not None else Spur()
        self.weg = [(x, y)]   # wahre Achslagen der Vorwaertsfahrt
        self.spur.aufnehmen(x, y, gier, zeit)

    @property
    def lage(self):
        return (self.x, self.y, self.gier)

    def gerade(self, laenge):
        schritte = int(round(laenge / ODOM_SCHRITT_M))
        for _ in range(schritte):
            self.x += ODOM_SCHRITT_M * math.cos(self.gier)
            self.y += ODOM_SCHRITT_M * math.sin(self.gier)
            self._takt()
        return self

    def bogen(self, radius, laenge):
        schritte = int(round(laenge / ODOM_SCHRITT_M))
        for _ in range(schritte):
            # Mittelpunktregel: wahre Kreisbahn
            self.gier += ODOM_SCHRITT_M / radius / 2.0
            self.x += ODOM_SCHRITT_M * math.cos(self.gier)
            self.y += ODOM_SCHRITT_M * math.sin(self.gier)
            self.gier += ODOM_SCHRITT_M / radius / 2.0
            self._takt()
        return self

    def drehen(self, grad):
        """Auf der Stelle: kein Spurpunkt (Aufnahmeregel des Tors)."""
        self.gier += math.radians(grad)
        self.zeit += abs(math.radians(grad)) / 0.15
        return self

    def _takt(self):
        self.zeit += TAKT_S
        self.weg.append((self.x, self.y))
        self.spur.aufnehmen(self.x, self.y, self.gier, self.zeit)

    def rueckweg(self, x=None, y=None, gier=None, jetzt=None):
        return self.spur.rueckweg_m(
            self.x if x is None else x, self.y if y is None else y,
            self.gier if gier is None else gier,
            self.zeit if jetzt is None else jetzt)


def zulaessig(fahrt, **kwargs):
    return fahrt.rueckweg(**kwargs)[0]


# ---------------------------------------------------------------------------
# Sollwerte der Tabelle 2.2
# ---------------------------------------------------------------------------
def test_gerade_angefahren_040():
    fahrt = Fahrt().gerade(1.0)
    zul, grund, kette = fahrt.rueckweg()
    assert zul == pytest.approx(0.40) and grund == ''
    assert len(kette) > 20


@pytest.mark.parametrize('grad,soll', [
    (1, 0.40), (2, 0.40), (3, 0.26), (-3, 0.26)])
def test_wenig_gedreht(grad, soll):
    assert zulaessig(Fahrt().gerade(1.0).drehen(grad)) == pytest.approx(
        soll, abs=0.02)


@pytest.mark.parametrize('grad', [4, 5, 6, 8, -4, -8])
def test_gedreht_ab_4_grad_keine(grad):
    zul, grund, _ = Fahrt().gerade(1.0).drehen(grad).rueckweg()
    assert zul == 0.0 and grund == fs.GRUND_SPUR_ZU_KURZ


@pytest.mark.parametrize('grad', [10, 15, 20, 45, 90, -90, 135])
def test_viel_gedreht_keine(grad):
    assert zulaessig(Fahrt().gerade(1.0).drehen(grad)) == 0.0


def test_wende_170_bis_190_grad_keine():
    for grad in range(170, 191):
        assert zulaessig(Fahrt().gerade(0.5).drehen(grad)) == 0.0, grad
    for grad in range(60, 301, 5):
        assert zulaessig(Fahrt().gerade(0.5).drehen(grad)) == 0.0, grad


@pytest.mark.parametrize('radius', [0.4, 0.8, 1.5])
def test_enger_bogen_keine(radius):
    assert zulaessig(Fahrt().bogen(radius, 1.0)) == 0.0


@pytest.mark.parametrize('radius,soll', [(2.0, 0.20), (3.0, 0.26), (5.0, 0.36),
                                         (8.0, 0.40)])
def test_weiter_bogen(radius, soll):
    assert zulaessig(Fahrt().bogen(radius, 1.0)) == pytest.approx(soll, abs=0.02)
    # links und rechts gleich
    assert zulaessig(Fahrt().bogen(-radius, 1.0)) == pytest.approx(soll, abs=0.02)


@pytest.mark.parametrize('radius,gerade,soll', [
    (0.4, 0.2, 0.26), (0.8, 0.2, 0.32), (1.5, 0.2, 0.38),
    (0.4, 0.1, 0.0), (0.8, 0.1, 0.22), (1.5, 0.1, 0.28)])
def test_bogen_dann_gerade(radius, gerade, soll):
    fahrt = Fahrt().bogen(radius, 0.8).gerade(gerade)
    # +-0,02 (ein Schritt) wie im Entwurf 7.1; die Spur waehlt ihre Punkte
    # aus der Odometrie selbst
    assert zulaessig(fahrt) == pytest.approx(soll, abs=0.02 + 1e-9)


@pytest.mark.parametrize('daneben,soll', [(0.0, 0.40), (0.01, 0.40), (0.02, 0.40),
                                          (0.03, 0.0), (-0.03, 0.0)])
def test_lage_neben_der_spur(daneben, soll):
    fahrt = Fahrt().gerade(1.0)
    assert zulaessig(fahrt, y=daneben) == pytest.approx(soll)


@pytest.mark.parametrize('danach,soll', [(0.04, 0.0), (0.10, 0.0), (0.20, 0.0),
                                         (0.30, 0.28)])
def test_wende_dann_vorwaerts(danach, soll):
    fahrt = Fahrt().gerade(0.5)
    wendepunkt = fahrt.x
    fahrt.drehen(180).gerade(danach)
    zul = zulaessig(fahrt)
    assert zul == pytest.approx(soll, abs=0.02)
    if zul:
        # Achse nie ueber den Wendepunkt hinaus: Rueckfahrt in Gier 180 Grad
        # fuehrt in +x; sie endet vor dem Wendepunkt
        ende_x = fahrt.x - zul * math.cos(fahrt.gier)
        assert ende_x < wendepunkt
        assert zul <= danach


def test_wende_mit_lagen_aus_der_alten_richtung_im_ruecken():
    """Nach der Wende liegen alte Spurpunkte (Gier 0) hinter Amadeus; sie
    zaehlen nicht (Giergrenze), auch wenn die Flaeche sie decken wuerde."""
    fahrt = Fahrt().gerade(1.0).drehen(180)
    zul, grund, kette = fahrt.rueckweg()
    assert zul == 0.0 and grund == fs.GRUND_SPUR_ZU_KURZ and kette == ()


@pytest.mark.parametrize('laenge,soll', [(0.10, 0.0), (0.18, 0.0), (0.20, 0.20),
                                         (0.24, 0.24), (0.30, 0.30), (0.50, 0.40)])
def test_kurze_spur_seit_fahrtbeginn(laenge, soll):
    zul = zulaessig(Fahrt().gerade(laenge))
    assert zul == pytest.approx(soll)
    # nie hinter den aeltesten Kettenpunkt
    assert zul <= laenge + 1e-9


def test_raender_der_mindestlaenge():
    assert ZUL_MIN_M == pytest.approx(0.19)
    assert zulaessig(Fahrt().gerade(0.18)) == 0.0
    zul = zulaessig(Fahrt().gerade(0.20))
    assert zul == pytest.approx(0.20)
    # Ziel des Knotens dann zulaessig minus zwei Anhaltewege >= Mindestlaenge
    assert zul - 2 * ANHALTEWEG_M >= RUECK_MIN_M - 1e-9


def test_nie_ueber_040_auch_bei_langer_spur():
    fahrt = Fahrt().gerade(1.0)
    assert fahrt.rueckweg()[0] == pytest.approx(RUECK_MAX_M)
    assert max(zulaessig(Fahrt().gerade(laenge)) for laenge in (0.6, 0.8, 1.0, 2.0)) \
        <= RUECK_MAX_M + 1e-9


# ---------------------------------------------------------------------------
# Spur: Aufnahme, Leeren, Alter, Luecke
# ---------------------------------------------------------------------------
def test_leere_spur_keine_spur():
    spur = Spur()
    assert spur.leer and spur.letzter_grund == fs.GRUND_KEINE_SPUR
    zul, grund, kette = spur.rueckweg_m(0.0, 0.0, 0.0, START_S)
    assert (zul, grund, kette) == (0.0, fs.GRUND_KEINE_SPUR, ())


def test_leeren_merkt_den_grund():
    fahrt = Fahrt().gerade(0.5)
    fahrt.spur.leeren('stetigkeit', fahrt.zeit)
    assert fahrt.spur.leer and fahrt.spur.letzter_grund == 'stetigkeit'
    assert fahrt.rueckweg() == (0.0, fs.GRUND_KEINE_SPUR, ())


@pytest.mark.parametrize('falsch', [
    (math.nan, 0.0, 0.0, 1.0), (0.0, math.inf, 0.0, 1.0),
    (0.0, 0.0, -math.inf, 1.0), (0.0, 0.0, 0.0, math.nan),
    (True, 0.0, 0.0, 1.0), ('1', 0.0, 0.0, 1.0)])
def test_nicht_endliche_werte_verworfen(falsch):
    spur = Spur()
    assert spur.aufnehmen(*falsch) is False
    assert spur.leer


def test_zeit_rueckwaerts_leert():
    spur = Spur()
    assert spur.aufnehmen(0.0, 0.0, 0.0, 10.0)
    assert spur.aufnehmen(0.05, 0.0, 0.0, 9.0) is False
    assert spur.leer and spur.letzter_grund == 'zeit_rueckwaerts'


def test_laenge_der_spur_begrenzt():
    fahrt = Fahrt().gerade(5.0)
    punkte = fahrt.spur.punkte
    assert len(punkte) == int(round(fs.SPUR_LAENGE_M / fs.PUNKT_ABSTAND_M)) + 1
    assert punkte[-1][0] - punkte[0][0] >= fs.SPUR_LAENGE_M - 1e-9


def test_punkte_mit_abstand():
    fahrt = Fahrt().gerade(0.5)
    punkte = fahrt.spur.punkte
    for (x0, y0, _, _), (x1, y1, _, _) in zip(punkte, punkte[1:]):
        assert math.hypot(x1 - x0, y1 - y0) >= fs.PUNKT_ABSTAND_M - 1e-9


def test_spur_zu_alt_auch_im_stand():
    fahrt = Fahrt().gerade(1.0)
    # 0,10 m/s: die Punkte der letzten 0,5 m sind hoechstens 5 s aelter
    assert zulaessig(fahrt, jetzt=fahrt.zeit + SPUR_ALTER_S - 5.0) == pytest.approx(0.40)
    zul, grund, _ = fahrt.rueckweg(jetzt=fahrt.zeit + SPUR_ALTER_S + 0.01)
    assert (zul, grund) == (0.0, fs.GRUND_SPUR_ZU_ALT)
    # Stehen allein laesst die Spur altern: keine neue Aufnahme im Stand
    assert fahrt.spur.juengste_zeit == fahrt.zeit


def test_aeltere_punkte_beenden_nur_die_kette():
    """Ein Teil der Spur ist aelter als 25 s: die Kette endet dort."""
    fahrt = Fahrt().gerade(0.5)
    fahrt.zeit += SPUR_ALTER_S - 1.0          # langer Halt, dann weiter
    fahrt.gerade(0.30)                        # 3,0 s
    zul, grund, kette = fahrt.rueckweg()
    # der Punkt am Anfang des neuen Stuecks ist schon zu alt: 0,28 statt 0,30
    assert grund == '' and zul == pytest.approx(0.28, abs=0.02 + 1e-9)
    assert zul < 0.30 + 1e-9
    assert zulaessig(fahrt, jetzt=fahrt.zeit + 21.0) == pytest.approx(zul)
    # 22,5 s spaeter sind nur noch die juengsten 0,25 m juenger als 25 s
    spaeter = zulaessig(fahrt, jetzt=fahrt.zeit + 22.5)
    assert 0.0 < spaeter < zul
    # 23,5 s spaeter nur noch 0,15 m: zu kurz, nicht zu alt
    zul, grund, _ = fahrt.rueckweg(jetzt=fahrt.zeit + 23.5)
    assert (zul, grund) == (0.0, fs.GRUND_SPUR_ZU_KURZ)


def test_luecke_beendet_die_kette():
    spur = Spur()
    fahrt = Fahrt(spur=spur).gerade(0.5)
    # Sprung um 6 cm ohne Zwischenlage (die Spur selbst nimmt ihn auf)
    fahrt.x += 0.06
    fahrt._takt()
    fahrt.gerade(0.24)
    zul, grund, kette = fahrt.rueckweg()
    assert grund == '' and zul == pytest.approx(0.24, abs=0.02)
    assert min(p[0] for p in kette) >= fahrt.x - 0.26 - 1e-9
    # mit hoechstens 5 cm Sprung reicht die Kette weiter
    fahrt = Fahrt().gerade(0.5)
    fahrt.x += 0.045
    fahrt._takt()
    fahrt.gerade(0.24)
    assert zulaessig(fahrt) == pytest.approx(0.40)


def test_umkehr_beendet_die_kette():
    """Ein aelterer Punkt weiter vorn als ein juengerer (Hin und Zurueck ohne
    Drehung, etwa durch ein Versetzen) beendet die Kette."""
    spur = Spur()
    zeit = START_S
    for i in range(30):           # 0 .. 0,58 m vorwaerts
        zeit += TAKT_S
        spur.aufnehmen(0.02 * i, 0.0, 0.0, zeit)
    for i in range(1, 11):        # Lagen in Gier 0, aber wieder zurueck
        zeit += TAKT_S
        spur.aufnehmen(0.58 - 0.02 * i, 0.0, 0.0, zeit)
    zul, grund, kette = spur.rueckweg_m(0.38, 0.0, 0.0, zeit)
    assert zul == 0.0


# ---------------------------------------------------------------------------
# Waehrend der Rueckfahrt: auf_kette
# ---------------------------------------------------------------------------
def _eingefroren(fahrt):
    zul, grund, kette = fahrt.rueckweg()
    assert grund == '' and zul > 0.0
    return zul, kette, fahrt.lage


def test_auf_kette_auf_der_linie():
    fahrt = Fahrt().gerade(1.0)
    zul, kette, start = _eingefroren(fahrt)
    for t in [i * 0.005 for i in range(int(zul / 0.005) + 1)]:
        assert auf_kette(kette, start, start[0] - t, start[1], start[2]), t


def test_auf_kette_falsch_daneben_verdreht_dahinter():
    fahrt = Fahrt().gerade(0.5)
    zul, kette, start = _eingefroren(fahrt)
    x = start[0] - 0.2
    assert auf_kette(kette, start, x, 0.019, 0.0)
    assert not auf_kette(kette, start, x, 0.03, 0.0)
    assert not auf_kette(kette, start, x, -0.03, 0.0)
    assert not auf_kette(kette, start, x, 0.0, math.radians(16.0))
    assert auf_kette(kette, start, x, 0.0, math.radians(1.0))
    aeltester = min(p[0] for p in kette)
    assert not auf_kette(kette, start, aeltester - 0.03, 0.0, 0.0)
    assert abstand_kettenlinie(kette, start, aeltester - 0.03, 0.0) == pytest.approx(0.03)


def test_auf_kette_unlesbares_falsch():
    fahrt = Fahrt().gerade(0.5)
    _, kette, start = _eingefroren(fahrt)
    assert not auf_kette((), start, *start)
    assert not auf_kette(kette, (0.0, 0.0), *start)
    assert not auf_kette(kette, start, math.nan, 0.0, 0.0)
    assert not auf_kette(kette, start, 0.0, 0.0, math.inf)
    assert not auf_kette(kette, ('a', 0.0, 0.0), 0.0, 0.0, 0.0)


def test_auf_kette_gilt_auf_dem_ganzen_zulaessigen_weg_wenig_gedreht():
    for grad in (0.0, 1.0, 2.0, 3.0, -3.0):
        fahrt = Fahrt().gerade(1.0).drehen(grad)
        zul, kette, start = _eingefroren(fahrt)
        c, s = math.cos(start[2]), math.sin(start[2])
        for i in range(int(zul / 0.005) + 1):
            t = i * 0.005
            assert auf_kette(kette, start, start[0] - t * c, start[1] - t * s,
                             start[2]), (grad, t)


# ---------------------------------------------------------------------------
# Eigenschaft ueber Zufallsspuren
# ---------------------------------------------------------------------------
def _abstand_weg(px, py, weg):
    best = math.inf
    for (ax, ay), (bx, by) in zip(weg, weg[1:]):
        vx, vy = bx - ax, by - ay
        laenge2 = vx * vx + vy * vy
        t = 0.0 if laenge2 == 0.0 else max(
            0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / laenge2))
        best = min(best, math.hypot(px - ax - t * vx, py - ay - t * vy))
    return best


def _zufallsfahrt(rng):
    fahrt = Fahrt()
    for _teil in range(rng.randint(1, 4)):
        if rng.random() < 0.5:
            fahrt.drehen(math.degrees(rng.uniform(-math.pi, math.pi)))
        laenge = rng.uniform(0.04, 0.8)
        if rng.random() < 0.5:
            fahrt.gerade(laenge)
        else:
            kruemmung = rng.uniform(-2.5, 2.5)
            if abs(kruemmung) < 1e-3:
                fahrt.gerade(laenge)
            else:
                fahrt.bogen(1.0 / kruemmung, laenge)
    art = rng.random()
    if art < 0.3:
        fahrt.drehen(math.degrees(rng.uniform(-math.pi, math.pi)))
    elif art < 0.6:
        fahrt.drehen(math.degrees(rng.uniform(-0.1, 0.1)))
    return fahrt


def test_eigenschaft_achse_nur_wo_die_achse_war():
    """3000 Zufallsspuren: Jede bei der Rueckfahrt erreichte Achslage liegt
    hoechstens RAND_M von der frueheren Achsbahn, und jede Lage der Rueckfahrt
    liegt auf der eingefrorenen Kette (Heck in einem Kettenrechteck)."""
    rng = random.Random(7)
    mit_rueckfahrt = 0
    groesster = 0.0
    for _ in range(3000):
        fahrt = _zufallsfahrt(rng)
        zul, grund, kette = fahrt.rueckweg()
        if zul <= 0.0:
            continue
        mit_rueckfahrt += 1
        start = fahrt.lage
        c, s = math.cos(start[2]), math.sin(start[2])
        weg = fahrt.weg[-400:]
        for i in range(int(zul / 0.01 + 1e-9) + 1):
            t = i * 0.01
            px, py = start[0] - t * c, start[1] - t * s
            abstand = _abstand_weg(px, py, weg)
            groesster = max(groesster, abstand)
            assert abstand <= RAND_M + 1e-9, (t, abstand)
            assert auf_kette(kette, start, px, py, start[2]), t
            for hx, hy in heckpunkte(px, py, start[2], 0.0):
                assert any(im_gehaeuse(hx, hy, glied, RAND_M) for glied in kette)
    # genug Faelle mit Rueckfahrt, damit die Eigenschaft etwas sagt
    assert mit_rueckfahrt >= 300
    assert groesster <= RAND_M


def test_fuenf_heckpunkte_gegen_47():
    """Mit 5 statt 47 Heckpunkten weicht der Rueckweg hoechstens 0,02 m ab."""
    rng = random.Random(11)
    verglichen = 0
    for _ in range(200):
        fahrt = _zufallsfahrt(rng)
        x, y, gier = fahrt.lage
        fuenf = fahrt.spur.rueckweg_m(x, y, gier, fahrt.zeit)[0]
        viele = fahrt.spur.rueckweg_m(x, y, gier, fahrt.zeit, heck_punkte=47)[0]
        assert viele <= fuenf + 1e-9
        assert fuenf - viele <= 0.02 + 1e-9 or viele == 0.0 and fuenf <= ZUL_MIN_M + 0.02
        verglichen += fuenf > 0.0
    assert verglichen >= 20


def test_rechenzeit_einer_aktivierung_klein():
    """rueckweg_m einmal je Aktivierung; ungunstigster Fall (alle Schritte
    bestehen, volle Kette) deutlich unter 5 ms auf diesem Rechner."""
    import time
    fahrt = Fahrt().gerade(1.0)
    start = time.perf_counter()
    for _ in range(50):
        fahrt.rueckweg(y=0.019)
    je_aufruf = (time.perf_counter() - start) / 50
    assert je_aufruf < 0.005


# ---------------------------------------------------------------------------
# Herleitungen und Vertraege
# ---------------------------------------------------------------------------
def test_konstanten_aus_ihren_formeln():
    assert ZUL_MIN_M == RUECK_MIN_M + 2.0 * ANHALTEWEG_M
    assert GIER_GRENZE_RAD == 2.0 * RAND_M / RUECK_MIN_M
    assert GIER_GRENZE_RAD == pytest.approx(0.2667, abs=1e-4)
    assert fs.PUNKT_ABSTAND_M == RAND_M
    assert RUECK_MAX_M == 0.40 and RUECK_MIN_M == 0.15
    # vorlaeufiger Anhalteweg mindestens der gerechnete (Entwurf 2.2)
    assert ANHALTEWEG_M >= 0.0065 + 0.0104 + 0.0025 - 1e-9


def test_probe_rueckwaerts_belegt():
    """Die Antriebsprobe rueckwaerts (Entscheidung 4.10) ist gefahren: Das Archiv
    nennt Strecke, Versatz und Nachlauf, und sie passen zu den Konstanten."""
    archiv = PACKAGE_ROOT.parents[1] / fs.RUECKWAERTS_PROBE / 'README.md'
    text = archiv.read_text(encoding='utf-8')
    assert '| Strecke | 0,389 m (befohlen 0,40 m)' in text
    assert '| seitlicher Versatz | 0,002 m' in text
    assert '0,007 und 0,008 m' in text and ANHALTEWEG_M >= 0.008


def _spur(lagen):
    """Spur aus (x, y, Gier) im Abstand von 0,1 s, neueste zuletzt bei t = 0."""
    spur = Spur()
    for k, (x, y, g) in enumerate(lagen):
        assert spur.aufnehmen(x, y, g, 0.1 * (k - len(lagen) + 1))
    return spur


def _flaeche(spur, x, y, g, jetzt=0.0, rand=0.0085, mindestens=0.08, hoechstens=0.24):
    return spur.rueckweg_flaeche_m(x, y, g, jetzt, rand_m=rand, min_m=mindestens,
                                   max_m=hoechstens)


GERADE = [(0.02 * k, 0.0, 0.0) for k in range(21)]          # 0,40 m nach +x


def test_flaechenregel_gerade_spur_bis_zum_hoechstwert():
    weit, grund, weg = _flaeche(_spur(GERADE), 0.40, 0.0, 0.0)
    assert (weit, grund) == (pytest.approx(0.24), '')
    # der Rueckweg: gerade nach hinten, die jetzige Lage zuerst
    assert weg[0] == (0.40, 0.0, 0.0) and len(weg) == 13
    assert weg[-1] == (pytest.approx(0.16), pytest.approx(0.0), 0.0)
    assert fs.auf_kette(weg, weg[0], 0.30, 0.0, 0.0)
    assert fs.eckenabstand_m(weg, weg[0], 0.30, 0.004, 0.0) == pytest.approx(0.004)
    # nicht weiter als die Spur zurueckreicht (Heck: 2 cm Raster, Rand 8,5 mm)
    kurz = _spur(GERADE[14:])                                 # 0,12 m
    assert _flaeche(kurz, 0.40, 0.0, 0.0)[0] == pytest.approx(0.12)
    assert _flaeche(_spur(GERADE[17:]), 0.40, 0.0, 0.0) == (0.0, fs.GRUND_SPUR_ZU_KURZ, ())


def test_flaechenregel_rand_achse_und_heck_einzeln():
    spur = _spur(GERADE)
    # schraeg nach dem Halt (auf der Stelle gedreht): die Heckecke kommt um
    # (0,11 m + Weg) x sin(Winkel) hinaus, erlaubt sind 8,5 mm
    for grad, frei in ((0.0, 0.24), (1.0, 0.24), (2.0, 0.12), (-2.0, 0.12), (3.0, 0.0)):
        weit = _flaeche(spur, 0.40, 0.0, math.radians(grad))[0]
        assert weit == pytest.approx(frei), grad
        # nachgerechnet: kein Heckpunkt weiter als der Rand ausserhalb jedes Gehaeuses
        if weit:
            punkte = fs.heckpunkte(0.40, 0.0, math.radians(grad), weit)
            assert all(any(im_gehaeuse(px, py, lage, 0.0085) for lage in GERADE)
                       for px, py in punkte)
    # mehr Rand: weiter; ohne Rand bleibt schon bei 1 Grad fast nichts
    assert _flaeche(spur, 0.40, 0.0, math.radians(3.0), rand=0.02)[0] == pytest.approx(0.24)
    assert _flaeche(spur, 0.40, 0.0, math.radians(1.0), rand=0.0)[0] == 0.0
    # seitlich neben der eigenen Spur (Achse mehr als 2 cm daneben): nichts
    assert _flaeche(spur, 0.40, 0.021, 0.0, rand=0.05)[0] == 0.0
    assert _flaeche(spur, 0.40, 0.019, 0.0, rand=0.05)[0] == pytest.approx(0.24)


def test_flaechenregel_luecke_alter_und_unlesbares():
    # eine Luecke ueber 5 cm: dahinter zaehlt nichts
    mit_luecke = GERADE[:8] + GERADE[12:]
    assert _flaeche(_spur(mit_luecke), 0.40, 0.0, 0.0)[0] == pytest.approx(0.16)
    # die jetzige Lage schliesst nicht an
    assert _flaeche(_spur(GERADE), 0.46, 0.0, 0.0)[0] == 0.0
    # zu alt: ganz, oder nur der aeltere Teil
    spur = _spur(GERADE)
    assert _flaeche(spur, 0.40, 0.0, 0.0, jetzt=fs.SPUR_ALTER_S + 0.1)[1] == \
        fs.GRUND_SPUR_ZU_ALT
    teils = _flaeche(spur, 0.40, 0.0, 0.0, jetzt=fs.SPUR_ALTER_S - 0.95)
    assert 0.08 <= teils[0] < 0.24
    assert _flaeche(Spur(), 0.0, 0.0, 0.0) == (0.0, fs.GRUND_KEINE_SPUR, ())
    assert _flaeche(spur, math.nan, 0.0, 0.0) == (0.0, fs.GRUND_LAGE_UNGUELTIG, ())


def test_flaechenregel_nach_einer_wende_nichts():
    # nach der Wende laege „zurueck“ dort, wo er noch nie war
    assert _flaeche(_spur(GERADE), 0.40, 0.0, math.pi)[0] == 0.0
    # quer zur Spur gedreht: die Achse verliesse die Spur
    assert _flaeche(_spur(GERADE), 0.30, 0.0, math.pi / 2)[0] == 0.0


def _profil():
    return yaml.safe_load(
        (PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8'))


def test_fussabdruck_und_rand_gleich_dem_realprofil():
    p = _profil()['local_costmap']['local_costmap']['ros__parameters']
    roh = yaml.safe_load(p['footprint'])
    xs = [x for x, _ in roh]
    ys = [y for _, y in roh]
    assert (fs.HECK_M, fs.BUG_M, fs.HALBE_BREITE_M) == pytest.approx(
        (-min(xs), max(xs), max(ys)))
    assert max(ys) == -min(ys)
    assert RAND_M == pytest.approx(p['footprint_padding'])


def test_spuralter_aus_vier_profilwerten():
    profil = _profil()
    min_tempo = profil['controller_server']['ros__parameters']['FollowPath'][
        'regulated_linear_scaling_min_speed']
    server_s = profil['bt_navigator']['ros__parameters'][
        'default_server_timeout'] / 1000.0
    raumfahrt = yaml.safe_load(
        (REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_raumfahrt.yaml')
        .read_text(encoding='utf-8'))
    frist = raumfahrt['controller_server']['ros__parameters'][
        'progress_checker']['movement_time_allowance']
    befund_s = 3.0
    assert SPUR_ALTER_S == pytest.approx(
        RUECK_MAX_M / min_tempo + frist + server_s + befund_s)


# ---------------------------------------------------------------------------
# Zulaessig nur so weit, wie die Eckenpruefung erlaubt (Befund Freikommen-Reihe G4)
# ---------------------------------------------------------------------------
def _ecke_gerade_zurueck(fahrt, kette, zurueck):
    c, s = math.cos(fahrt.gier), math.sin(fahrt.gier)
    return fs.eckenabstand_m(kette, fahrt.lage, fahrt.x - c * zurueck,
                             fahrt.y - s * zurueck, fahrt.gier)


def test_nach_einem_bogen_nur_so_weit_wie_die_eckenpruefung():
    """Befund der Freikommen-Reihe auf G4 (14.12.2026): Aus einem Bogen kommend liess die Kette
    (Gier bis GIER_GRENZE_RAD) eine Strecke zu, auf der die Eckenpruefung des Fahrtors die gerade
    Rueckfahrt abbrach (0,36 m zulaessig, Abbruch ecke nach 0,307 m). Mit ecke_max_m endet die
    Strecke vorher; auf der ganzen geraden Rueckfahrt bleibt jede Ecke innerhalb der Grenze."""
    from robot_navigation import freikommen_gleichlauf as fg
    fahrt = Fahrt().gerade(0.5).bogen(0.4, 0.10).gerade(0.30)
    ohne, grund_ohne, kette = fahrt.rueckweg()
    mit, grund, kette_mit = fahrt.spur.rueckweg_m(*fahrt.lage, fahrt.zeit,
                                                  ecke_max_m=fg.ECKE_MAX_M)
    assert grund_ohne == '' and grund == '' and kette_mit == kette
    # Der Befund: ohne die Grenze bricht die Eckenpruefung innerhalb der zulaessigen Strecke ab
    schritte = [k * fs.SCHRITT_M for k in range(1, int(round(ohne / fs.SCHRITT_M)) + 1)]
    assert any(_ecke_gerade_zurueck(fahrt, kette, d) > fg.ECKE_MAX_M for d in schritte)
    # Mit der Grenze: kuerzer, noch eine Rueckfahrt, jede Ecke bis zum Ende innerhalb
    assert fs.ZUL_MIN_M - 1e-9 <= mit < ohne
    assert all(_ecke_gerade_zurueck(fahrt, kette, d) <= fg.ECKE_MAX_M
               for d in schritte if d <= mit + 1e-9)
    # Die Ecke beendet die Strecke (nicht die Flaeche): der naechste Schritt laege darueber
    assert _ecke_gerade_zurueck(fahrt, kette, mit + fs.SCHRITT_M) > fg.ECKE_MAX_M


def test_gerade_angefahren_mit_eckenpruefung_unveraendert():
    """Gerade angefahren aendert die Eckengrenze nichts (Tabelle 2.2 bleibt)."""
    from robot_navigation import freikommen_gleichlauf as fg
    for fahrt in (Fahrt().gerade(1.0), Fahrt().gerade(0.25), Fahrt().gerade(0.6)):
        assert (fahrt.spur.rueckweg_m(*fahrt.lage, fahrt.zeit, ecke_max_m=fg.ECKE_MAX_M)
                == fahrt.rueckweg())


@pytest.mark.parametrize('radius, laenge, vorher', [
    (2.0, 0.8, 0.0), (3.0, 0.8, 0.0), (5.0, 0.8, 0.0), (10.0, 0.8, 0.0), (0.4, 0.10, 0.30)])
def test_nach_boegen_faellt_nur_weg_was_die_eckenpruefung_abbraeche(radius, laenge, vorher):
    """Die Grenze nimmt nur Strecke weg, auf der die Eckenpruefung des Fahrtors die gerade
    Rueckfahrt ohnehin abgebrochen haette; was bleibt, kommt zu Ende. Nach flachen Boegen
    (Halbmesser 2 bis 5 m) bleibt so keine gerade Rueckfahrt: Bisher liess das Tor 0,20 bis
    0,36 m zu, die Eckenpruefung braeche nach 0,06 bis 0,18 m ab."""
    from robot_navigation import freikommen_gleichlauf as fg
    fahrt = Fahrt().gerade(0.5).bogen(radius, laenge)
    if vorher:
        fahrt.gerade(vorher)
    alt, _grund, kette = fahrt.rueckweg()
    neu, grund, _ = fahrt.spur.rueckweg_m(*fahrt.lage, fahrt.zeit, ecke_max_m=fg.ECKE_MAX_M)
    assert neu <= alt
    schritte = [k * fs.SCHRITT_M for k in range(1, int(round(alt / fs.SCHRITT_M)) + 1)]
    if neu < alt:
        assert any(_ecke_gerade_zurueck(fahrt, kette, d) > fg.ECKE_MAX_M for d in schritte)
    assert all(_ecke_gerade_zurueck(fahrt, kette, d) <= fg.ECKE_MAX_M
               for d in schritte if d <= neu + 1e-9)
    assert grund in ('', fs.GRUND_SPUR_ZU_KURZ) and (neu == 0.0) == (grund != '')

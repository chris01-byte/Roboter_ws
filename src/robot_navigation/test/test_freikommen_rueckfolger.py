"""Rueckfolger des gebogenen Freikommens (Commit G4), ROS-frei.

ENTWURF_GEBOGEN.md 6. Der Rueckfolger soll dem eingefrorenen Weg so folgen,
dass keine Pruefung des Fahrtors anschlaegt. Geprueft wird mit dem
Antriebsmodell des Eigenschaftstests von freikommen_weg (Glaetter, Latenz,
Rundung auf Motor-U/min, Verzug je Rad, Bremsrampe), erweitert um einen
Verzug beim Richtungswechsel eines Rads (K-6h/K-6j: meist 0,15 s, bis 1 s
und mehr), und mit den Pruefungen des Fahrtors (befehl_grund, Gleichlauf je
Rad, Station, Frist), wie G2 sie rechnet.
"""
import math
from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import freikommen_gleichlauf as gl  # noqa: E402
from robot_navigation import freikommen_rueckfolger as rf  # noqa: E402
from robot_navigation import freikommen_weg as fw  # noqa: E402
from test_freikommen_weg import (  # noqa: E402
    Antrieb, ausserhalb, rueckweg_von, samen, vorwaerts_im_abschnitt, zufallsspur,
)


class AntriebMitWechsel(Antrieb):
    """Antriebsmodell von freikommen_weg plus Verzug beim Richtungswechsel:
    Kehrt der Sollwert eines Rads sein Vorzeichen, steht das Rad zuerst eine
    zufaellige Zeit (wie der Servo), dann folgt es."""

    def __init__(self, rng, wechsel_s=(0.15, 1.0)):
        super().__init__(rng)
        self.rng = rng
        self.wechsel_s = wechsel_s
        self.zeichen = [0, 0]
        self.halt_bis = [-1.0, -1.0]

    def schritt(self, t, dt):
        a = 0.049 / 0.10 * dt
        for i in (0, 1):
            soll = self._soll(t, i)
            z = 1 if soll > 1e-9 else (-1 if soll < -1e-9 else 0)
            if z and self.zeichen[i] and z != self.zeichen[i]:
                self.halt_bis[i] = t + self.rng.uniform(*self.wechsel_s)
            if z:
                self.zeichen[i] = z
            if t < self.halt_bis[i]:
                soll = 0.0
            r = self.rad[i]
            self.rad[i] = soll if abs(soll - r) <= a else r + math.copysign(a, soll - r)
        links, rechts = self.rad
        return 0.5 * (links + rechts), (rechts - links) / fw.SPURWEITE_M


def fahren(weg, q0, rng, t_max=20.0, dt=0.01, wechsel_s=(0.15, 1.0), s_min=0.0):
    """Rueckfahrt mit Knoten (Rueckfolger), Fahrtor-Modell und Antrieb.

    Ergebnis: Lagen, Grund des Tors ('' = regulaer), Station des Tors,
    gesendete Befehle (t, v, w), Rueckfolger, hoechstes Eckentempo.
    """
    folger = rf.Rueckfolger(weg, s_min=s_min)
    an = AntriebMitWechsel(rng, wechsel_s)
    st = fw.Station(weg, zeit=0.0)
    gleich = gl.Gleichlauf(0.0)
    frist = fw.frist_s(weg.laenge, fw.stueckwechsel(weg.lagen))
    q, t = tuple(q0), 0.0
    lagen = [q]
    aus, t_aus = (0.0, 0.0), -0.05
    gesendet = []
    grund = ''
    gleichlauf_seit = None
    gleichlauf_vorher = False
    t_takt, t_odom = 0.0, 0.0
    ende_t = None
    v_ist = w_ist = 0.0
    eckentempo = 0.0
    while t < t_max:
        if t >= t_takt - 1e-9:
            t_takt += 0.05
            # Stand des Tors erreicht den Knoten einen Takt spaeter
            if gleichlauf_vorher:
                if gleichlauf_seit is None:
                    gleichlauf_seit = t
            else:
                gleichlauf_seit = None
            gleichlauf_vorher = (not grund) and gleich.gleichlauf
            befehl = None if (grund or ende_t is not None) else folger.befehl(
                t, q, fw.gtempo(v_ist, w_ist), gleichlauf_seit)
            if not grund and ende_t is None:
                if befehl is None:
                    ende_t = t                          # Knoten: Nullen, Auslauf
                    aus = (0.0, 0.0)
                else:
                    v, w = befehl
                    gesendet.append((t, v, w))
                    g = fw.befehl_grund(weg, q, st.s, v, w, aus, t - t_aus)
                    if not g:
                        g = gleich.befehl(t, *gl.rad_tempi(v, w))
                    if not g and t > frist:
                        g = 'zeit'
                    if g:
                        grund = g
                        aus = (0.0, 0.0)
                    else:
                        aus, t_aus = (v, w), t
            if not grund and ende_t is None:
                g = gleich.rad(t, *an.rad)
                if g:
                    grund, aus = g, (0.0, 0.0)
            an.setzen(t, *an.glaetter(*aus))
        v_ist, w_ist = an.schritt(t, dt)
        eckentempo = max(eckentempo, fw.gtempo(v_ist, w_ist))
        q = fw.bewege(q, v_ist, w_ist, dt)
        t += dt
        lagen.append(q)
        if t >= t_odom - 1e-9:
            t_odom += 1.0 / 30.0
            if not grund and ende_t is None:
                g = st.odom(q, t)
                if g:
                    grund, aus = g, (0.0, 0.0)
        if (grund or ende_t is not None) and v_ist == 0.0 and w_ist == 0.0 \
                and t - (ende_t or t) > 0.5:
            break
    return lagen, grund, st, gesendet, folger, eckentempo


# ---------------------------------------------------------------------------
# Bausteine
# ---------------------------------------------------------------------------
def test_konstanten_unter_den_grenzen_des_tors():
    assert rf.ZIEL_MPS < fw.V_K
    assert rf.RAD_ZIEL_MPS < fw.RAD_MAX_MPS
    assert rf.ANLAUF_MPS < gl.ANLAUF_MAX_MPS
    assert rf.RAMPE_ANTEIL <= 0.5
    assert rf.ENDE_M > 2.0 * fw.ANHALTEWEG_M
    assert rf.WECHSEL_RUHE_MPS < gl.ANLAUF_MAX_MPS + 1e-9
    # das wechselnde Rad laeuft vor dem Wechsel hoechstens so schnell, wie
    # das Tor einem unbestaetigten Rad in der falschen Richtung erlaubt
    w = rf.ANLAUF_MPS / fw.R_BUG_M
    assert max(abs(r) for r in fw.raeder(0.0, w)) < gl.UNBESTAETIGT_MAX_MPS


def test_rampe_unter_der_grenze_des_tors_auch_bei_zwei_befehlen_je_takt():
    v, w = rf.rampe(-1.0, 1.0, (0.0, 0.0))
    assert abs(v) == pytest.approx(2 * 0.0 + fw.A_V * 0.05 * rf.RAMPE_ANTEIL)
    v2, w2 = rf.rampe(-1.0, 1.0, (v, w))
    assert fw.rampe_ok(v2, w2, 0.0, 0.0, 0.05)       # zwei Schritte in einem Takt


def test_wechsel_erkennt_nur_umkehr():
    assert rf.wechselt((1, -1), (-1, -1))
    assert not rf.wechselt((1, -1), (0, -1))
    assert not rf.wechselt((0, 0), (-1, -1))
    assert rf.rad_zeichen(0.0, 0.1) == (-1, 1)
    assert rf.rad_zeichen(-0.01, 0.0) == (-1, -1)


def test_bremsgrenze():
    assert rf.bremsgrenze(0.0) == 0.0
    for rest in (0.005, 0.02, 0.1):
        g = rf.bremsgrenze(rest)
        assert g * rf.LATENZ_S + g * g / (2 * rf.BREMS_MPS2) == pytest.approx(rest)


# ---------------------------------------------------------------------------
# Rueckfahrten
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('bausteine', [
    [('g', 0.6)],
    [('g', 0.5), ('d', 20)],
    [('g', 0.5), ('d', -25)],
    [('g', 0.2), ('b', 0.4, 60)],
    [('g', 0.3), ('b', 1.5, -30)],
    [('g', 0.3), ('d', 10), ('g', 0.1)],
])
def test_folgt_ohne_einspruch_des_tors(bausteine):
    rng = samen('rueckfolger_' + repr(bausteine))
    r, wahr = rueckweg_von(bausteine, mit_frist=True)
    assert r.zulaessig, r.grund
    weg = fw.Weg(r.lagen, r.sigma)
    lagen, grund, st, gesendet, folger, ecke = fahren(weg, wahr[-1][1:], rng)
    assert grund in ('', fw.GRUND_WEG), grund
    assert st.max_abstand <= 0.010, st.max_abstand
    assert folger.ende and st.s <= rf.ENDE_M + 0.01
    vor = vorwaerts_im_abschnitt(wahr, weg.laenge)
    assert ausserhalb(lagen[::4], vor) <= fw.RAND_M
    assert ecke <= gl.TEMPO_MAX_MPS + 1e-6
    for _t, v, w in gesendet:
        assert v <= 0.0
        assert fw.gtempo(v, w) <= rf.ZIEL_MPS + 1e-9
        assert max(abs(x) for x in fw.raeder(v, w)) <= rf.RAD_ZIEL_MPS + 1e-9


def test_nach_drehen_wechsel_im_anlauftempo():
    """Zurueckdrehen, dann gerade zurueck: Ein Rad kehrt um. Vorher faehrt der
    Rueckfolger im Anlauftempo und wartet, bis Amadeus langsam ist."""
    rng = samen('rueckfolger_wechsel')
    r, wahr = rueckweg_von([('g', 0.5), ('d', 20)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    lagen, grund, st, gesendet, folger, _ = fahren(weg, wahr[-1][1:], rng,
                                                    wechsel_s=(1.0, 1.0))
    assert grund in ('', fw.GRUND_WEG), grund
    assert folger.wechsel == 1
    # rund um den Wechsel: kein Befehl ueber dem Anlauftempo
    t_w = folger.wechsel_at
    um = [(t, v, w) for t, v, w in gesendet if abs(t - t_w) <= 0.3]
    assert um and all(fw.gtempo(v, w) <= rf.ANLAUF_MPS + 1e-6 for _t, v, w in um)
    # es dreht zuerst zurueck (w < 0, v ~ 0), dann faehrt es gerade
    erste = next((v, w) for _t, v, w in gesendet if fw.gtempo(v, w) > 1e-4)
    assert erste[1] < 0.0 and abs(erste[0]) < 1e-3


def test_haelt_an_der_grenze_s_min():
    rng = samen('rueckfolger_smin')
    r, wahr = rueckweg_von([('g', 0.6)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    lagen, grund, st, gesendet, folger, _ = fahren(weg, wahr[-1][1:], rng, s_min=0.25)
    assert grund == ''
    assert folger.ende and 0.20 <= st.s <= 0.26


def test_nie_vorwaerts_auch_neben_dem_weg():
    r, wahr = rueckweg_von([('g', 0.6)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    folger = rf.Rueckfolger(weg)
    q = wahr[-1][1:]
    for dy in (-0.012, -0.005, 0.0, 0.005, 0.012):
        for dg in (-0.03, 0.0, 0.03):
            v, w = folger.richtung((q[0], q[1] + dy, q[2] + dg))
            assert v <= 0.0
            assert fw.richtung_ok(weg, weg.laenge, v, w)


def test_eigenschaft_zufallswege():
    """Zufallswege wie der Eigenschaftstest von G1, Antrieb mit Verzug und
    Wechselverzug: kein Einspruch des Tors, Ecken weit unter 15 mm."""
    rng = samen('rueckfolger_eigenschaft')
    ergebnisse = []
    while len(ergebnisse) < 24:
        b = zufallsspur(rng)
        r, wahr = rueckweg_von(b, mit_frist=True)
        if not r.zulaessig:
            continue
        weg = fw.Weg(r.lagen, r.sigma)
        lagen, grund, st, gesendet, folger, ecke = fahren(weg, wahr[-1][1:], rng)
        vor = vorwaerts_im_abschnitt(wahr, weg.laenge)
        ergebnisse.append((grund, round(st.max_abstand, 4), round(st.s, 3),
                           round(ausserhalb(lagen[::4], vor), 4), round(ecke, 4), b))
    schlecht = [e for e in ergebnisse if e[0] not in ('', fw.GRUND_WEG)]
    assert not schlecht, schlecht
    assert max(e[1] for e in ergebnisse) <= 0.010, ergebnisse
    assert max(e[3] for e in ergebnisse) <= fw.RAND_M, ergebnisse
    assert max(e[4] for e in ergebnisse) <= gl.TEMPO_MAX_MPS + 1e-6, ergebnisse
    assert all(e[2] <= rf.ENDE_M + 0.01 for e in ergebnisse), ergebnisse


def test_nach_wechsel_zaehlt_nur_neuer_gleichlauf():
    """Ein Gleichlauf, den der Knoten schon vor dem Wechsel sah (Stand mit
    Verzug), erlaubt nach dem Wechsel kein schnelleres Tempo."""
    r, wahr = rueckweg_von([('g', 0.5), ('d', 20)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    folger = rf.Rueckfolger(weg)
    folger.wechsel_at = 100.0
    folger.zeichen_soll = rf.rad_zeichen(*folger.richtung(wahr[-1][1:]))
    folger.rad_richtung = folger.zeichen_soll
    folger.aus = rf.auf_gtempo(*folger.richtung(wahr[-1][1:]), rf.NACH_WECHSEL_MPS)
    q = wahr[-1][1:]
    for _ in range(40):
        v, w = folger.befehl(101.0, q, 0.0, gleichlauf_seit=99.0)   # alt
        assert fw.gtempo(v, w) <= rf.NACH_WECHSEL_MPS + 1e-9
    folger2 = rf.Rueckfolger(weg)
    folger2.wechsel_at = 100.0
    folger2.zeichen_soll, folger2.rad_richtung, folger2.aus = (
        folger.zeichen_soll, folger.rad_richtung, folger.aus)
    tempi = [fw.gtempo(*folger2.befehl(102.0 + 0.05 * k, q, 0.0, gleichlauf_seit=100.2))
             for k in range(40)]
    assert max(tempi) > rf.ANLAUF_MPS                                 # neu: Rampe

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

from robot_navigation import freikommen as fk  # noqa: E402
from robot_navigation import freikommen_gleichlauf as gl  # noqa: E402
from robot_navigation import freikommen_rueckfolger as rf  # noqa: E402
from robot_navigation import freikommen_spur  # noqa: E402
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


class AntriebServo(AntriebMitWechsel):
    """Wie AntriebMitWechsel (Glaetter, Latenz, Verzug je Rad, Rundung auf
    Motor-U/min, Wechselverzug), dazu der Servo ESS23 wie in der Simulation
    (tools/simulation/raumfahrt_sim.py, Ess23Antrieb): base_hardware schreibt
    alle 0,05 s den Sollwert je Rad; Beschleunigen verteilt die Aenderung ab
    dem vorigen Sollwert auf anfahr_s (gemessen, AT-1b/AT-2), Bremsen mit
    max(|Aenderung|, anteil x |Sollwert - Tempo|) / brems_s (Annahme aus
    K-6c, Anteil aus K-6i abgeschaetzt: 0,12; 0 ist die reine Regel aus
    AT-1b, 1 die Annahme aus K-6c). Feine 20-Hz-Stufen folgt der Servo so
    nur mit halber Rate (Befund der Reihe FG, 15.12.2026)."""

    def __init__(self, rng, wechsel_s=(0.15, 1.0), anteil=0.12, brems_s=0.10,
                 anfahr_s=0.10):
        super().__init__(rng, wechsel_s)
        self.anteil, self.brems_s, self.anfahr_s = anteil, brems_s, anfahr_s
        self.ziel = [0.0, 0.0]
        self.rate = [0.0, 0.0]
        self.naechster = rng.uniform(0.0, 0.05)       # Phase des Schreibtakts

    def _schreiben(self, t):
        for i in (0, 1):
            neu = self._soll(t, i)
            z = 1 if neu > 1e-9 else (-1 if neu < -1e-9 else 0)
            if z and self.zeichen[i] and z != self.zeichen[i]:
                self.halt_bis[i] = t + self.rng.uniform(*self.wechsel_s)
            if z:
                self.zeichen[i] = z
            if t < self.halt_bis[i]:
                neu = 0.0
            alt = self.ziel[i]
            if neu == alt:
                continue
            if abs(neu) > abs(alt) and neu * alt >= 0.0:
                self.rate[i] = abs(neu - alt) / self.anfahr_s
            else:
                self.rate[i] = max(abs(neu - alt),
                                   self.anteil * abs(neu - self.rad[i])) / self.brems_s
            self.ziel[i] = neu

    def schritt(self, t, dt):
        while t >= self.naechster - 1e-12:
            self._schreiben(self.naechster)
            self.naechster += 0.05
        for i in (0, 1):
            r, z, a = self.rad[i], self.ziel[i], self.rate[i] * dt
            self.rad[i] = z if abs(z - r) <= a else r + math.copysign(a, z - r)
        links, rechts = self.rad
        return 0.5 * (links + rechts), (rechts - links) / fw.SPURWEITE_M


def fahren(weg, q0, rng, t_max=20.0, dt=0.01, wechsel_s=(0.15, 1.0), s_min=0.0,
           antrieb=None):
    """Rueckfahrt mit Knoten (Rueckfolger), Fahrtor-Modell und Antrieb.

    Der Knoten bekommt die Radtempi wie das Tor (20 Hz). Wie im Tor steht die
    Uhr ohne Fortschritt der Station im Anlauf; der Knoten prueft seine
    eigene Uhr (OHNE_FORTSCHRITT_GEBOGEN_S, ebenso im Anlauf angehalten) und
    endet mit 'knoten_ohne_fortschritt', wenn er dabei nicht schon die
    Mindeststrecke hat. Ergebnis: Lagen, Grund des Tors ('' = regulaer, sonst
    auch der Grund des Knotens), Station des Tors, gesendete Befehle (t, v,
    w), Rueckfolger, hoechstes Eckentempo.
    """
    folger = rf.Rueckfolger(weg, s_min=s_min)
    an = antrieb if antrieb is not None else AntriebMitWechsel(rng, wechsel_s)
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
    t_takt, t_odom, t_rad = 0.0, 0.0, 0.0
    ende_t = None
    v_ist = w_ist = 0.0
    raeder = (0.0, 0.0)
    eckentempo = 0.0
    knoten_uhr = (weg.laenge, 0.0)
    while t < t_max:
        if t >= t_rad - 1e-9:
            t_rad += 0.05
            raeder = tuple(an.rad)                      # Radsensoren, 20 Hz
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
                t, q, fw.gtempo(v_ist, w_ist), gleichlauf_seit, raeder=raeder)
            if befehl is not None and not grund:
                # Uhr ohne Fortschritt des Knotens (_zurueck_gebogen)
                s_f, t_f = knoten_uhr
                if not gleichlauf_vorher:
                    t_f = t
                    knoten_uhr = (s_f, t)
                if s_f - folger.s >= 0.01:
                    knoten_uhr = (folger.s, t)
                elif (t - t_f > fk.OHNE_FORTSCHRITT_GEBOGEN_S
                      and weg.laenge - folger.s < freikommen_spur.RUECK_MIN_M - 1e-9):
                    grund = 'knoten_ohne_fortschritt'
                    befehl = None
                    ende_t = t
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
                g = gleich.rad(t, *raeder)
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
                if not gleich.gleichlauf:
                    st.uhr_anhalten(t)                  # wie das Tor im Anlauf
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
    # Der Mindestweg der Regel rechnet mit diesem Ende (Befund der
    # Gegenpruefung: mit 0,19 m kam die Achse nur 0,147 m zurueck)
    assert rf.ENDE_M == fw.ENDE_RUECKFOLGER_M
    assert fw.ACHS_MIN_M - rf.ENDE_M >= fw.RUECK_MIN_M - 1e-12
    assert rf.WECHSEL_RUHE_MPS < gl.ANLAUF_MAX_MPS + 1e-9
    # das wechselnde Rad laeuft vor dem Wechsel hoechstens so schnell, wie
    # das Tor einem unbestaetigten Rad in der falschen Richtung erlaubt
    w = rf.ANLAUF_MPS / fw.R_BUG_M
    assert max(abs(r) for r in fw.raeder(0.0, w)) < gl.UNBESTAETIGT_MAX_MPS
    # Bremsen in Stufen: hoechstens jeden zweiten Takt, und die Stufen
    # schaffen die geplante Verzoegerung (Stufe der Rampe je STUFE_S)
    assert rf.STUFE_S >= 2 * rf.TAKT_S - 1e-9
    assert rf.RAMPE_ANTEIL * fw.A_V * rf.TAKT_S / rf.STUFE_S >= rf.BREMS_MPS2
    # die Vorausschau auf einen Wechsel reicht fuer den Bremsweg aus ZIEL_MPS
    assert rf.bremsgrenze(rf.WECHSEL_VORAUS_M) >= rf.ZIEL_MPS
    assert 0.0 < rf.FOLGE_RAND_MPS < gl.FOLGT_ZUSCHLAG_MPS
    # Richtungen mit fast stehendem Rad (unter 0,05 des schnellen): Die Grenze
    # je Rad deckelt ihr Tempo bei ZIEL_MPS nicht (richtung rechnet ohne
    # Deckel)
    schnell = 0.0
    for k in range(18001):
        phi = math.radians(90.0 + 0.01 * k)
        v, w = rf.auf_gtempo(math.cos(phi), math.sin(phi) / fw.R_BUG_M, 1.0)
        r = sorted(abs(x) for x in fw.raeder(v, w))
        if r[1] > 0.0 and r[0] / r[1] < 0.05:
            schnell = max(schnell, r[1])
    assert schnell * rf.ZIEL_MPS < rf.RAD_ZIEL_MPS


def test_rampe_unter_der_grenze_des_tors_auch_bei_zwei_befehlen_je_takt():
    v, w = rf.rampe(-1.0, 1.0, (0.0, 0.0))
    assert abs(v) == pytest.approx(2 * 0.0 + fw.A_V * 0.05 * rf.RAMPE_ANTEIL)
    v2, w2 = rf.rampe(-1.0, 1.0, (v, w))
    assert fw.rampe_ok(v2, w2, 0.0, 0.0, 0.05)       # zwei Schritte in einem Takt
    # ein Schritt passt auch, wenn der Takt des Tors 25 ms zu frueh kommt
    # (rclpy-Timer holen einen verspaeteten Takt im Raster nach)
    assert fw.rampe_ok(v, w, 0.0, 0.0, 0.025)
    assert rf.AENDERUNG_MIN_S < rf.TAKT_S


def test_hoechstens_eine_aenderung_je_takt_des_tors():
    """Holt der Knoten einen verspaeteten Takt nach (zwei Befehle kurz
    hintereinander), aendert sich der Befehl beim zweiten nicht; so liegt im
    Takt des Tors hoechstens ein Schritt (Befund der Gegenpruefung: zwei
    Schritte in einem 6 ms zu fruehen Takt endeten mit rampe)."""
    folger = _folger_gerade((-0.01, 0.0))
    a = folger._folgen(10.0, -0.0127, 0.0)
    assert a == pytest.approx((-0.0127, 0.0))
    folger.aus = a
    assert folger._folgen(10.02, -0.0154, 0.0) == a                # nachgeholt: halten
    b = folger._folgen(10.05, -0.0154, 0.0)
    assert b == pytest.approx((-0.0154, 0.0))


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
    # Ende am Anfang des Wegs oder vor einem zweiten Radwechsel (hoechstens
    # einer je Rueckfahrt)
    assert folger.ende and st.s <= folger.s_ende + 0.01
    assert folger.wechsel <= 1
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


# ---------------------------------------------------------------------------
# Folgegrenze und Stufen (Befund der Reihe FG, 15.12.2026)
# ---------------------------------------------------------------------------
def _folger_gerade(aus):
    r, wahr = rueckweg_von([('g', 0.6)], mit_frist=True)
    folger = rf.Rueckfolger(fw.Weg(r.lagen, r.sigma))
    folger.aus = aus
    folger.zeichen_soll = folger.rad_richtung = rf.rad_zeichen(*aus)
    return folger


def test_folgegrenze_bremst_nicht_unter_das_band():
    """Ein Rad, das noch 0,03 m/s laeuft, bekommt keinen Sollwert, zu dem es
    ueber dem Band des Tors laege (hoechstens 1,5 x Soll + 3 mm/s)."""
    folger = _folger_gerade((-0.03, 0.0))
    folger.raeder = (-0.03, -0.03)
    v, w = folger._folgen(10.0, -0.005, 0.0)
    boden = (0.03 - gl.FOLGT_ZUSCHLAG_MPS + rf.FOLGE_RAND_MPS) / gl.FOLGT_OBEN
    for r in fw.raeder(v, w):
        assert -0.03 <= r <= -boden + 1e-12
        assert 0.03 <= gl.FOLGT_OBEN * abs(r) + gl.FOLGT_ZUSCHLAG_MPS
    # ohne Messung: bis zum Ziel
    folger2 = _folger_gerade((-0.03, 0.0))
    assert folger2._folgen(10.0, -0.005, 0.0) == pytest.approx((-0.005, 0.0))


def test_folgegrenze_beschleunigt_nicht_ueber_das_band():
    folger = _folger_gerade((-0.01, 0.0))
    folger.raeder = (-0.01, -0.01)
    v, w = folger._folgen(10.0, -0.045, 0.0)
    decke = (0.01 - rf.FOLGE_RAND_MPS) / gl.FOLGT_UNTEN
    for r in fw.raeder(v, w):
        assert decke - 1e-12 <= abs(r) <= decke + 1e-12
    # ohne Messung: bis zum Ziel (naechster Takt)
    folger.raeder = None
    assert folger._folgen(10.05, -0.045, 0.0) == pytest.approx((-0.045, 0.0))
    # ein langsames Rad (Drehen, 2 mm/s) haelt das Schnellerwerden nicht auf,
    # springt aber nicht weiter als DECKE_ZUSCHLAG_MPS ueber das gemessene
    langsam = _folger_gerade((-0.002, 0.0))
    langsam.raeder = (-0.002, -0.002)
    v, w = langsam._folgen(10.0, -0.045, 0.0)
    assert all(abs(r) == pytest.approx(0.002 + rf.DECKE_ZUSCHLAG_MPS) for r in fw.raeder(v, w))
    # die halbe Decke des Bands bleibt unter dem gemessenen Rad
    assert gl.FOLGT_UNTEN * (0.002 + rf.DECKE_ZUSCHLAG_MPS) < 0.002


def test_folgegrenze_frei_bei_wechsel_und_stillstand():
    folger = _folger_gerade((-0.004, 0.0))
    folger.raeder = (0.002, 0.002)         # Rad laeuft noch in der Gegenrichtung
    assert folger._folgen(10.0, -0.008, 0.0) == pytest.approx((-0.008, 0.0))
    folger.raeder = (0.0, 0.0)
    assert folger._folgen(10.1, -0.008, 0.0) == pytest.approx((-0.008, 0.0))


def test_bremsen_in_stufen():
    """Langsamer wird ein Rad hoechstens alle STUFE_S; dazwischen bleibt der
    letzte Befehl (der Servo erreicht so jede Stufe)."""
    folger = _folger_gerade((-0.03, 0.0))
    a = folger._folgen(10.0, -0.027, 0.0)
    assert a == pytest.approx((-0.027, 0.0))
    folger.aus = a
    assert folger._folgen(10.05, -0.024, 0.0) == a            # zu frueh: halten
    b = folger._folgen(10.10, -0.024, 0.0)
    assert b == pytest.approx((-0.024, 0.0))
    folger.aus = b
    # schneller werden geht jeden Takt
    assert folger._folgen(10.15, -0.026, 0.0) == pytest.approx((-0.026, 0.0))


@pytest.mark.parametrize('anteil', [0.0, 0.12, 1.0])
def test_servo_wechsel_ohne_gleichlauf_ende(anteil):
    """Fall aus der Reihe FG: gerade, dann gedreht; zurueck erst Drehen, dann
    ein Wechsel. Mit dem Servo bremste der Rueckfolger vor dem Wechsel
    schneller, als das Rad folgte (Ende gleichlauf). Jetzt nicht, gleich wie
    stark der Servo beim Bremsen das tatsaechliche Tempo beachtet."""
    rng = samen(f'servo_wechsel_{anteil}')
    r, wahr = rueckweg_von([('g', 0.41), ('d', -21.2)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    an = AntriebServo(rng, anteil=anteil)
    lagen, grund, st, gesendet, folger, ecke = fahren(weg, wahr[-1][1:], rng, antrieb=an)
    assert grund in ('', fw.GRUND_WEG), grund
    assert folger.wechsel >= 1
    assert st.max_abstand <= 0.012, st.max_abstand
    assert ecke <= gl.TEMPO_MAX_MPS + 1e-6


# ---------------------------------------------------------------------------
# Befunde der Gegenpruefung vom 15.12.2026
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('radius', [0.30, 0.33, 0.35])
def test_enger_bogen_ohne_zickzack(radius):
    """Bogen, dessen inneres Rad langsamer als 0,3 des aeusseren laeuft: Der
    Rueckfolger faehrt ihn ohne Radwechsel (vorher Zickzack mit Wechseln bis
    zur Frist)."""
    rng = samen(f'enger_bogen_{radius}')
    winkel = math.degrees(0.25 / radius)
    r, wahr = rueckweg_von([('g', 0.3), ('b', 0.25, winkel)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    an = AntriebServo(rng)
    lagen, grund, st, gesendet, folger, ecke = fahren(weg, wahr[-1][1:], rng, antrieb=an)
    assert grund in ('', fw.GRUND_WEG), grund
    assert folger.wechsel == 0
    assert st.max_abstand <= 0.010, st.max_abstand


def test_nach_wechsel_kein_rad_unter_der_nullgrenze():
    """Im Anlauftempo nach einem Wechsel laeuft das langsame Rad jeder
    gewaehlten Richtung mindestens RAD_MIN_MPS (vorher 0,99 mm/s, null
    gesendet, Ende anlauf)."""
    for b in ([('g', 0.3), ('b', 0.25, 50.0)], [('g', 0.5), ('d', 20)],
              [('g', 0.3), ('d', -15), ('g', 0.1)],
              # sehr enger Bogen: das innere Rad laeuft 0,02 bis 0,05 des
              # aeusseren; mit Zieltempo deckelt die Grenze je Rad
              [('g', 0.25), ('b', 0.21, 58.0)], [('g', 0.25), ('b', 0.215, 58.0)]):
        r, wahr = rueckweg_von(b, mit_frist=True)
        weg = fw.Weg(r.lagen, r.sigma)
        folger = rf.Rueckfolger(weg)
        for k in range(0, 36):
            folger.s = weg.laenge - 0.01 * k
            q = weg.lage_bei(folger.s)
            for g in (rf.NACH_WECHSEL_MPS, rf.ANLAUF_MPS, rf.ZIEL_MPS):
                v, w = rf.rad_begrenzt(*rf.auf_gtempo(*folger.richtung(q, g), g))
                assert min(abs(x) for x in fw.raeder(v, w)) >= rf.RAD_MIN_MPS - 1e-12, (b, k, g)


@pytest.mark.parametrize('verzug', [(1.0, 1.2), (1.5, 1.8)])
def test_wechsel_mit_langem_servoverzug(verzug):
    """Kernfall gerade, dann gedreht: Der Servo kehrt ein Rad erst nach 1,0
    bis 1,8 s um (Befund der Gegenpruefung: vorher Ende ohne_fortschritt ab
    etwa 1,4 s). Im Anlauf steht die Uhr ohne Fortschritt in Tor und Knoten;
    die Rueckfahrt endet regulaer. (Steht das Rad 2 s und laenger, dreht das
    andere Amadeus so weit um das stehende, dass er den Korridor verlaesst:
    Ende abweichung, sicher; ENTWURF_GEBOGEN.md 11.)"""
    rng = samen(f'langer_verzug_{verzug}')
    r, wahr = rueckweg_von([('g', 0.44), ('d', 11)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    an = AntriebServo(rng, wechsel_s=verzug)
    lagen, grund, st, gesendet, folger, ecke = fahren(weg, wahr[-1][1:], rng, antrieb=an)
    # mit 1,5 bis 1,8 s Standzeit reicht die Frist knapp nicht mehr; dann
    # endet die Rueckfahrt hoechstens 1 cm vor ihrem Ende
    assert grund in ('', fw.GRUND_WEG) or (
        grund == 'zeit' and st.s <= folger.s_ende + 0.01), (grund, st.s)
    assert folger.wechsel >= 1



@pytest.mark.parametrize('saat', range(4))
def test_spaeter_wechsel_springt_nicht(saat):
    """Befund der Gegenpruefung: gerade, Bogen R 0,25 m um 40 Grad, gerade.
    Ein Rad wurde beim Wechsel kurz null gesendet, das Tor sah den Wechsel
    erst, als der Rueckfolger schon hochgerampt war, und der Befehl sprang in
    einem Takt auf das Anlauftempo (Ende rampe, 4 von 4 Laeufen)."""
    rng = samen(f'spaeter_wechsel_{saat}')
    r, wahr = rueckweg_von([('g', 0.3), ('b', 0.25, -40), ('g', 0.15)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    lagen, grund, st, gesendet, folger, ecke = fahren(weg, wahr[-1][1:], rng)
    assert grund in ('', fw.GRUND_WEG), grund


def test_wechsel_auf_richtungsebene_haelt_das_anlauftempo(monkeypatch):
    """Sieht das Tor einen Wechsel erst einen Takt spaeter (das wechselnde Rad
    wurde einmal null gesendet), bleibt der Rueckfolger trotzdem im
    Anlauftempo, bis das Tor danach Gleichlauf meldet (Befund der
    Gegenpruefung: vorher rampte er hoch, und der spaete Wechsel sprang)."""
    r, wahr = rueckweg_von([('g', 0.5), ('d', 20)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    folger = rf.Rueckfolger(weg)
    drehen = fw.R_BUG_M * math.radians(20)
    folger.s = weg.laenge - drehen - 0.005          # kurz hinter dem Wechsel
    q = weg.lage_bei(folger.s)
    w_alt = -rf.NACH_WECHSEL_MPS / fw.R_BUG_M        # Zurueckdrehen, Anlauftempo
    folger.aus = (0.0, w_alt)
    folger.zeichen_soll = folger.rad_richtung = rf.rad_zeichen(0.0, w_alt)
    folger.ruhig_seit = 9.7
    echt = rf.nullen
    monkeypatch.setattr(rf, 'nullen', lambda v, w: echt(*_klein_null(v, w)))
    befehl = folger.befehl(10.0, q, 0.003, gleichlauf_seit=5.0)
    monkeypatch.setattr(rf, 'nullen', echt)
    assert befehl is not None
    assert folger.zeichen_soll != rf.rad_zeichen(0.0, w_alt)      # Richtung gewechselt
    assert folger.wechsel == 0                                    # das Tor noch nicht
    assert folger.wechsel_at == 10.0
    for k in range(1, 20):                                        # alter Gleichlauf
        v, w = folger.befehl(10.0 + 0.05 * k, q, 0.003, gleichlauf_seit=5.0)
        assert fw.gtempo(v, w) <= rf.NACH_WECHSEL_MPS + 1e-9

    # Bleibt das wechselnde Rad null (das Tor sieht keinen Wechsel), zaehlt
    # auch ein Gleichlauf, der nach dem Wechsel der Richtung beginnt, erst,
    # wenn der Knoten dazwischen einen Anlauf sah (Stand mit Verzug)
    folger2 = rf.Rueckfolger(weg)
    folger2.s = weg.laenge - drehen - 0.005
    folger2.aus = (0.0, w_alt)
    folger2.zeichen_soll = folger2.rad_richtung = rf.rad_zeichen(0.0, w_alt)
    folger2.ruhig_seit = 9.7
    monkeypatch.setattr(rf, 'nullen', lambda v, w: echt(*_klein_null(v, w)))
    assert folger2.befehl(10.0, q, 0.003, gleichlauf_seit=5.0) is not None
    assert folger2.wechsel == 0 and folger2.wechsel_at == 10.0
    for k in range(1, 20):
        v, w = folger2.befehl(10.0 + 0.05 * k, q, 0.003, gleichlauf_seit=10.05)
        assert fw.gtempo(v, w) <= rf.NACH_WECHSEL_MPS + 1e-9
    monkeypatch.setattr(rf, 'nullen', echt)


def _klein_null(v, w):
    """Radsollwerte unter 3 mm/s null (wie ein Wechsel, bei dem die Rampe das
    wechselnde Rad nahe null laesst)."""
    links, rechts = fw.raeder(v, w)
    links = 0.0 if abs(links) < 0.003 else links
    rechts = 0.0 if abs(rechts) < 0.003 else rechts
    if links == 0.0 and rechts == 0.0:
        return v, w
    return 0.5 * (links + rechts), (rechts - links) / fw.SPURWEITE_M


def test_alter_gleichlauf_nach_wechsel_zaehlt_nicht():
    """Ein Gleichlauf von vor dem Wechsel, den der Knoten erst danach sieht
    (gleichlauf_seit springt ueber wechsel_at, ohne dass er zwischendurch
    keinen sah), gilt nicht als neu; erst nach einem gesehenen Anlauf."""
    r, wahr = rueckweg_von([('g', 0.6)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    folger = rf.Rueckfolger(weg)
    q = wahr[-1][1:]
    v0, w0 = folger.richtung(q)
    folger.aus = rf.auf_gtempo(v0, w0, rf.NACH_WECHSEL_MPS)
    folger.zeichen_soll = folger.rad_richtung = rf.rad_zeichen(v0, w0)
    folger.wechsel_at = 10.0
    folger.anlauf_gesehen = False
    for k in range(1, 15):            # Gleichlauf "seit 10,05" ohne Anlauf dazwischen
        v, w = folger.befehl(10.05 + 0.05 * k, q, 0.004, gleichlauf_seit=10.05)
        assert fw.gtempo(v, w) <= rf.NACH_WECHSEL_MPS + 1e-9
    folger.befehl(10.8, q, 0.004, gleichlauf_seit=None)       # Anlauf gesehen
    tempi = [fw.gtempo(*folger.befehl(11.0 + 0.05 * k, q, 0.004, gleichlauf_seit=10.95))
             for k in range(15)]
    assert max(tempi) > rf.ANLAUF_MPS


def test_hoechstens_ein_radwechsel_je_rueckfahrt():
    """Zwei Radwechsel (gerade, gedreht, gerade): Die Rueckfahrt endet vor dem
    zweiten (ZWEITER_WECHSEL_VORHER_M), regulaer und lange vor der Frist
    (Befund der Gegenpruefung: mit zwei Wechseln reichte die Frist nicht)."""
    for saat in range(3):
        rng = samen(f'ein_wechsel_{saat}')
        r, wahr = rueckweg_von([('g', 0.3), ('d', 10), ('g', 0.1)], mit_frist=True)
        weg = fw.Weg(r.lagen, r.sigma)
        folger0 = rf.Rueckfolger(weg)
        zweiter = folger0._zweiter_wechsel()
        assert zweiter is not None
        assert folger0.s_ende == pytest.approx(zweiter + rf.ZWEITER_WECHSEL_VORHER_M)
        lagen, grund, st, gesendet, folger, ecke = fahren(
            weg, wahr[-1][1:], rng, antrieb=AntriebServo(rng))
        assert grund in ('', fw.GRUND_WEG), grund
        assert folger.wechsel == 1
        assert st.s >= zweiter
        assert gesendet[-1][0] < fw.frist_s(weg.laenge, r.stueckwechsel) - 3.0
    # ein Wechsel: das Ende bleibt am Anfang des Wegs
    r, wahr = rueckweg_von([('g', 0.5), ('d', 20)], mit_frist=True)
    assert rf.Rueckfolger(fw.Weg(r.lagen, r.sigma))._zweiter_wechsel() is None


def test_anlauftempo_vor_der_wechselstelle():
    """Schon WECHSEL_VORLAUF_M vor der Wechselstelle plant der Rueckfolger
    hoechstens knapp das Anlauftempo (vorher erst an der Stelle; bei kleinem
    Tempo bremst Amadeus langsamer als geplant und lief darueber)."""
    r, wahr = rueckweg_von([('g', 0.5), ('d', 20)], mit_frist=True)
    weg = fw.Weg(r.lagen, r.sigma)
    folger = rf.Rueckfolger(weg)
    drehen = fw.R_BUG_M * math.radians(20)
    folger.s = weg.laenge - drehen + rf.WECHSEL_VORLAUF_M + 0.001
    q = weg.lage_bei(folger.s)
    v0, w0 = folger.richtung(q, 0.007)
    folger.aus = rf.auf_gtempo(v0, w0, 0.007)
    folger.zeichen_soll = folger.rad_richtung = rf.rad_zeichen(v0, w0)
    v, w = folger.befehl(10.0, q, 0.007, gleichlauf_seit=1.0)
    assert fw.gtempo(v, w) <= 0.0075

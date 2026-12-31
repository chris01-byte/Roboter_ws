"""Gebogene Spur rueckwaerts (freikommen_weg.py, Commit G1, ohne ROS).

Entwurf "Spur rueckwaerts" nach der Gegenpruefung (13.12.2026), Abschnitte 2
und 6.2. Sollwerte aus Tabelle 2.8 (Vorwaertsfahrt 0,10 m/s, Drehen
0,2 rad/s, Spur aus allen Lagen): Abschnitt, Drehanteil und Achsweg; gerade
Rueckfahrt bis 0,40 m, Bogen R 0,4 / 0,8 / 1,5 m, Drehen 10 / 25 / 29 Grad
erlaubt, 31, 45 und 90 Grad nicht (31 Grad bis zum Mindestweg 0,20 m vom
15.12.2026 erlaubt), Wende mit 0,04 / 0,10 m danach nicht, mit
0,20 / 0,30 m danach schon. Dazu die Kuerzung fuer die Frist des Baums
(Entwurf 4, Zeile Baum), die Tabelle 2.8 nicht rechnete.

Eigenschaften mit festem Samen (zlib.crc32 des Namens): (1) jede Lage, die
die Zuordnung mit hoechstens D_ABBRUCH_M annimmt, liegt mit jedem Punkt des
Gehaeuses hoechstens RAND_M ausserhalb der vorwaerts ueberstrichenen
Flaeche (Satz 2); (2) Rueckfahrten mit Fahrtor-Modell (Station, Wert,
Rampe, Richtung, Vorschau), Glaetter, Latenz und Verzug je Rad bleiben
samt Anhalteweg hoechstens RAND_M ausserhalb (Odometrierahmen).

Eingebaute Fehler, die hier scheitern muessen (gegengeprueft): Eckenabstand
(Mittel statt groesster Ecke, nur Achse), Stationsrichtung (max statt min,
Fenster vertauscht), Lesart der 0,40 m (Achsweg statt Gehaeuseweg) im
Abschnitt (Lagenspur.abschnitt) und im gefahrenen Gehaeuseweg der Station,
Ende ``weg`` ueber den gefahrenen Gehaeuseweg fehlt, Gehaeusetempo-Formel
(Bugecke ohne Seitenanteil, Hypotenuse mit R_Bug), Vorschau nur am Endpunkt,
Frist ohne Angabe nicht gekuerzt, Zuordnung ueber das ganze Teilstueck statt
nur im Fenster (Gegenpruefung vom 13.12.2026).
"""

import json
import math
from pathlib import Path
import random
import re
import sys
import zlib

import numpy as np
import pytest
import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO = PACKAGE_ROOT.parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_navigation import freikommen_gleichlauf as fg  # noqa: E402
from robot_navigation import freikommen_spur as fs  # noqa: E402
from robot_navigation import freikommen_weg as fw  # noqa: E402
from robot_navigation.freikommen_weg import (  # noqa: E402
    ACHS_MIN_M, D_ABBRUCH_M, PUNKT_M, R_BUG_M, RAND_M, V_K, WEG_MAX_M,
    Aufnahme, Drehpruefung, Lagenspur, Station, Weg, eckenabstand, gtempo,
    rueckweg)


def samen(name):
    return random.Random(zlib.crc32(name.encode()))


# ---------------------------------------------------------------------------
#  Vorwaertsfahrt aus Bausteinen (wie beispiele.py des Entwurfs)
# ---------------------------------------------------------------------------
def vorwaerts(bausteine, v=0.10, w_dreh=0.2, dt=0.002, p0=(0.0, 0.0, 0.0)):
    """('g', laenge) | ('b', R, winkel_grad) | ('d', winkel_grad) -> [(t, x, y, gier)]."""
    out = [(0.0,) + tuple(p0)]
    p, t = tuple(p0), 0.0
    for b in bausteine:
        if b[0] == 'g':
            schritte, vv, ww = int(abs(b[1]) / (v * dt)), v, 0.0
        elif b[0] == 'b':
            ww = math.copysign(v / b[1], b[2])
            schritte, vv = int(abs(math.radians(b[2])) / (abs(ww) * dt)), v
        else:
            ww = math.copysign(w_dreh, b[1])
            schritte, vv = int(abs(math.radians(b[1])) / (abs(ww) * dt)), 0.0
        for _ in range(schritte):
            p = fw.bewege(p, vv, ww, dt)
            t += dt
            out.append((t,) + p)
    return out


def spur_aus(wahr):
    spur = Lagenspur()
    for t, x, y, g in wahr:
        spur.aufnehmen(x, y, g, t)
    return spur


def rueckweg_von(bausteine, mit_frist=False):
    wahr = vorwaerts(bausteine)
    return rueckweg(spur_aus(wahr), wahr[-1][1:], wahr[-1][0], mit_frist=mit_frist), wahr


# ---------------------------------------------------------------------------
#  Beispiele der Tabelle 2.8 (ohne Fristkuerzung, wie der Entwurf rechnete)
# ---------------------------------------------------------------------------
BEISPIELE = [
    # Name, Bausteine, Grund, Gehaeuseweg, davon Drehen, Achsweg
    ('gerade 0,6 m', [('g', 0.6)], '', 0.400, 0.000, 0.400),
    ('Bogen R 0,4 m', [('g', 0.2), ('b', 0.4, 60)], '', 0.400, 0.000, 0.225),
    ('Bogen R 0,8 m', [('g', 0.2), ('b', 0.8, 45)], '', 0.400, 0.000, 0.296),
    ('Bogen R 1,5 m', [('g', 0.2), ('b', 1.5, 30)], '', 0.400, 0.000, 0.341),
    ('gerade, 10 Grad', [('g', 0.6), ('d', 10)], '', 0.400, 0.067, 0.333),
    ('gerade, 25 Grad', [('g', 0.6), ('d', 25)], '', 0.400, 0.168, 0.232),
    # Seit dem Mindestweg 0,20 m (Befund der Gegenpruefung) endet es bei
    # 29,7 Grad; Tabelle 2.8 erlaubte mit 0,19 m noch 31 Grad.
    ('gerade, 29 Grad', [('g', 0.6), ('d', 29)], '', 0.400, 0.195, 0.205),
    ('gerade, 31 Grad', [('g', 0.6), ('d', 31)], 'spur_zu_kurz', 0.400, 0.208, 0.192),
    ('gerade, 45 Grad', [('g', 0.6), ('d', 45)], 'spur_zu_kurz', 0.400, 0.303, 0.097),
    ('gerade, 90 Grad', [('g', 0.6), ('d', 90)], 'spur_zu_kurz', 0.400, 0.400, 0.000),
    ('Wende, 0,04 m', [('g', 0.5), ('d', 180), ('g', 0.04)], 'spur_zu_kurz', 0.400, 0.353,
     0.040),
    ('Wende, 0,10 m', [('g', 0.5), ('d', 180), ('g', 0.10)], 'spur_zu_kurz', 0.400, 0.293,
     0.100),
    # genau auf dem Mindestweg (Achsweg 0,200 m)
    ('Wende, 0,20 m', [('g', 0.5), ('d', 180), ('g', 0.20)], '', 0.400, 0.193, 0.200),
    ('Wende, 0,30 m', [('g', 0.5), ('d', 180), ('g', 0.30)], '', 0.400, 0.093, 0.300),
    ('Bogen R 0,8, 15 Grad', [('g', 0.2), ('b', 0.8, 30), ('d', 15)], '', 0.400, 0.102, 0.222),
    ('gerade, 20 Grad, 0,15 m', [('g', 0.4), ('d', 20), ('g', 0.15)], '', 0.400, 0.130, 0.263),
]


@pytest.mark.parametrize('name,bausteine,grund,laenge,dreh,achs', BEISPIELE,
                         ids=[b[0] for b in BEISPIELE])
def test_beispiele_tabelle_2_8(name, bausteine, grund, laenge, dreh, achs):
    r, _ = rueckweg_von(bausteine)
    assert r.grund == grund, name
    assert r.zulaessig == (grund == '')
    assert r.gehaeuseweg_m == pytest.approx(laenge, abs=0.002)
    assert r.drehanteil_m == pytest.approx(dreh, abs=0.003)
    assert r.achsweg_m == pytest.approx(achs, abs=0.003)


@pytest.mark.parametrize('grad', [10, 29, 30, 31, 45, 90, -10, -29, -30, -31, -45, -90])
def test_drehen_zaehlt_als_gehaeuseweg_der_bugecke(grad):
    """Lesart A: Drehen auf der Stelle zaehlt mit dem Weg der Bugecke (6,7 mm
    je Grad); der Rest der 0,40 m bleibt fuer die gerade Strecke davor."""
    r, _ = rueckweg_von([('g', 0.6), ('d', grad)])
    dreh = min(R_BUG_M * math.radians(abs(grad)), WEG_MAX_M)
    assert r.drehanteil_m == pytest.approx(dreh, abs=0.003)
    assert r.achsweg_m == pytest.approx(WEG_MAX_M - dreh, abs=0.003)
    assert r.zulaessig == (WEG_MAX_M - dreh >= ACHS_MIN_M)
    assert r.zulaessig == (abs(grad) <= 29)


def test_rueckweg_nach_kleiner_drehung_auch_im_bogen():
    r, _ = rueckweg_von([('g', 0.3), ('b', 0.8, 20), ('d', -8)])
    assert r.zulaessig and r.stueckwechsel == 1
    # Drehanteil auf einen Spurpunkt genau (der Schritt am Uebergang zaehlt nicht)
    assert r.drehanteil_m == pytest.approx(R_BUG_M * math.radians(8), abs=PUNKT_M + 1e-3)


# ---------------------------------------------------------------------------
#  Frist des Baums (Entwurf 4, Zeile Baum)
# ---------------------------------------------------------------------------
def test_frist_und_kuerzung():
    # Commit G1b: Frist mit dem langsamsten Gehaeusetempo der Grenze je Rad
    # (gerade 0,036 m/s) und aus dem Baum von heute (18 s - 1,5 s).
    assert fw.V_FRIST == fw.RAD_MAX_MPS == 0.036
    assert fw.frist_s(0.40, 0) == pytest.approx(0.40 / 0.036 + 5.0)
    assert fw.frist_s(0.40, 0) <= fw.FRIST_MAX_S
    assert fw.frist_s(0.40, 1) == pytest.approx(17.11, abs=0.01)
    assert fw.laenge_fuer_frist(0) == WEG_MAX_M
    assert fw.laenge_fuer_frist(1) == pytest.approx(0.378, abs=1e-4)    # "0,38 m"
    assert fw.laenge_fuer_frist(2) == pytest.approx(0.342, abs=1e-4)    # "0,34 m"
    r, _ = rueckweg_von([('g', 0.6), ('d', 10)], mit_frist=True)
    assert r.gekuerzt and r.zulaessig
    assert r.gehaeuseweg_m == pytest.approx(0.378, abs=0.002)
    assert r.achsweg_m == pytest.approx(0.310, abs=0.003)
    assert r.frist_s <= fw.FRIST_MAX_S + 1e-6
    # ohne Stueckwechsel keine Kuerzung
    r, _ = rueckweg_von([('g', 0.2), ('b', 0.8, 45)], mit_frist=True)
    assert not r.gekuerzt and r.gehaeuseweg_m == pytest.approx(0.40, abs=0.002)


def test_rueckweg_kuerzt_ohne_angabe_fuer_die_frist():
    """Vorgabe wie das Tor: ohne Angabe wird fuer die Frist gekuerzt (ein
    Stueckwechsel: 0,40 m haetten 17,1 s Frist, erlaubt sind 16,5 s)."""
    wahr = vorwaerts([('g', 0.6), ('d', 10)])
    r = rueckweg(spur_aus(wahr), wahr[-1][1:], wahr[-1][0])
    assert r.stueckwechsel == 1 and r.gekuerzt
    assert r.gehaeuseweg_m == pytest.approx(fw.laenge_fuer_frist(1), abs=0.002)
    assert r.frist_s <= fw.FRIST_MAX_S + 1e-6


def test_frist_kostet_drehwinkel():
    """Mit der Fristkuerzung ist nach gerader Anfahrt bei 26,4 Grad Schluss
    (ohne sie 29,7 Grad; mit dem Mindestweg 0,19 m bis 15.12.2026 waren es
    27,9 und 31 Grad)."""
    assert rueckweg_von([('g', 0.6), ('d', 26)], mit_frist=True)[0].zulaessig
    r, _ = rueckweg_von([('g', 0.6), ('d', 27)], mit_frist=True)
    assert not r.zulaessig and r.grund == 'spur_zu_kurz' and r.gekuerzt
    # zwei Stueckwechsel: ohne Frist zulaessig, mit Frist (0,34 m) nicht
    assert rueckweg_von([('g', 0.4), ('d', 28), ('g', 0.10)], mit_frist=False)[0].zulaessig
    r, _ = rueckweg_von([('g', 0.4), ('d', 28), ('g', 0.10)], mit_frist=True)
    assert r.stueckwechsel == 2 and r.gekuerzt and not r.zulaessig


def test_frist_bleibt_unter_dem_baum():
    xml = (REPO / 'src' / 'mission_manager' / 'behavior_trees'
           / 'navigate_to_pose_raumfahrt_freikommen.xml').read_text(encoding='utf-8')
    erlaubt = float(re.search(r'time_allowance="([0-9.]+)"', xml).group(1))
    # Seit der Gegenpruefung F0 hat der Baum 18 s (gerade Rueckfahrt mit
    # 0,036 m/s); seit Commit G1b rechnet das gebogene Paket mit demselben
    # Zeitrahmen minus 1,5 s Reserve.
    assert fw.BAUM_ZEITRAHMEN_S == erlaubt
    assert fw.FRIST_MAX_S == pytest.approx(erlaubt - 1.5)
    for wechsel in range(fw.STUECKWECHSEL_MAX + 1):
        assert fw.frist_s(fw.laenge_fuer_frist(wechsel), wechsel) <= fw.FRIST_MAX_S + 1e-9


# ---------------------------------------------------------------------------
#  Eckenabstand (Satz 1) und Gehaeusetempo
# ---------------------------------------------------------------------------
def test_eckenabstand_werte():
    assert eckenabstand((0, 0, 0), (0.03, 0, 0)) == pytest.approx(0.03)
    for grad in (1, 3, 10):
        d = math.radians(grad)
        assert eckenabstand((0, 0, 0), (0, 0, d)) == pytest.approx(2 * R_BUG_M * math.sin(d / 2))
    # 3 Grad allein sind schon mehr als D_ABBRUCH_M (Achse steht still)
    assert eckenabstand((0, 0, 0), (0, 0, math.radians(3))) > D_ABBRUCH_M
    # Achse und Gier zusammen: groesste Ecke, nicht Mittel
    p, q = (0.0, 0.0, 0.0), (0.0, 0.01, math.radians(1.5))
    einzeln = [math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(fw.ecken(p), fw.ecken(q))]
    assert eckenabstand(p, q) == pytest.approx(max(einzeln))
    assert eckenabstand(p, q) > sum(einzeln) / 4 + 1e-4


def test_satz_1_jeder_gehaeusepunkt():
    rng = samen('satz_1')
    punkte = [(x, y) for x in np.linspace(-fw.HECK_M, fw.BUG_M, 9)
              for y in np.linspace(-fw.HALBE_BREITE_M, fw.HALBE_BREITE_M, 7)]
    for _ in range(400):
        p = (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-math.pi, math.pi))
        q = (p[0] + rng.uniform(-0.05, 0.05), p[1] + rng.uniform(-0.05, 0.05),
             p[2] + rng.uniform(-0.1, 0.1))
        e = eckenabstand(p, q)
        for bx, by in punkte:
            a = (p[0] + math.cos(p[2]) * bx - math.sin(p[2]) * by,
                 p[1] + math.sin(p[2]) * bx + math.cos(p[2]) * by)
            b = (q[0] + math.cos(q[2]) * bx - math.sin(q[2]) * by,
                 q[1] + math.sin(q[2]) * bx + math.cos(q[2]) * by)
            assert math.hypot(a[0] - b[0], a[1] - b[1]) <= e + 1e-12


def test_gtempo_gegen_alle_vier_ecken():
    rng = samen('gtempo')
    for _ in range(500):
        v, w = rng.uniform(-0.1, 0.1), rng.uniform(-0.3, 0.3)
        ecke = max(math.hypot(v - w * cy, w * cx) for cx, cy in fw.ECKEN)
        assert gtempo(v, w) == pytest.approx(ecke, abs=1e-12)
    assert gtempo(-0.049, 0.0) == pytest.approx(0.049)
    assert gtempo(0.0, 0.127) == pytest.approx(0.049, abs=1e-4)    # 7,3 Grad/s
    assert gtempo(0.0, 0.1) == pytest.approx(R_BUG_M * 0.1)
    for radius, faktor in ((0.4, 1.75), (0.8, 1.35), (1.5, 1.17), (3.0, 1.08)):
        assert gtempo(1.0, 1.0 / radius) == pytest.approx(faktor, abs=0.006)


def test_rundung_auf_motor_upm():
    assert fw.radsollwerte_upm(0.049, 0.0) == (75, 75)
    assert fw.gtempo_nach_rundung(-0.049, 0.0) == pytest.approx(0.0490, abs=1e-4)
    # Raster aller Richtungen: Befehl hoechstens V_K -> nach Rundung hoechstens 0,0500
    schlechtest = 0.0
    for i in range(721):
        phi = math.pi * i / 720
        for sgn in (1, -1):
            v0, w0 = -math.cos(phi), sgn * math.sin(phi)
            g1 = gtempo(v0, w0)
            for f in (1.0, 0.999, 0.99, 0.95, 0.9, 0.5):
                v, w = v0 * V_K / g1 * f, w0 * V_K / g1 * f
                schlechtest = max(schlechtest, fw.gtempo_nach_rundung(v, w))
    assert 0.0495 <= schlechtest <= 0.0500
    # 0,050 als Befehl reicht nicht (Rundung geht darueber)
    assert fw.gtempo_nach_rundung(-0.0502, 0.0) > 0.050


def test_anhalteweg():
    assert fw.anhalteweg_vw(-0.049, 0.0) == pytest.approx(0.0229, abs=2e-4)
    assert fw.anhalteweg_vw(0.0, 0.127) == pytest.approx(
        0.049 * (fw.T_LAT_S + 0.05) + 0.5 * 0.049 * 0.127 / 0.30, abs=2e-4)
    assert fw.anhalteweg_vw(0.0, 0.0) == 0.0


# ---------------------------------------------------------------------------
#  Lagenspur und Abschnitt
# ---------------------------------------------------------------------------
def test_aufnehmen_abstand_zeit_endlich():
    spur = Lagenspur()
    assert spur.aufnehmen(0, 0, 0, 1.0)
    spur.aufnehmen(0.005, 0, 0, 1.05)
    assert len(spur.punkte) == 1
    spur.aufnehmen(0.0101, 0, 0, 1.1)
    assert len(spur.punkte) == 2
    # Drehen auf der Stelle: ein Punkt etwa alle 1,5 Grad (1,48 Grad = 1 cm Bugecke)
    for k in range(1, 31):
        spur.aufnehmen(0.0101, 0, math.radians(0.5 * k), 1.1 + 0.05 * k)
    assert len(spur.punkte) == 2 + 10
    assert not spur.aufnehmen(math.nan, 0, 0, 3.0)
    assert not spur.aufnehmen(0, 0, 0, 0.5)
    assert spur.leer and spur.letzter_grund == 'zeit_rueckwaerts'


def test_abschnitt_lage_neben_spur_luecke_alter():
    wahr = vorwaerts([('g', 0.6)])
    spur = spur_aus(wahr)
    t, x, y, g = wahr[-1]
    assert rueckweg(spur, (x, y + 0.012, g), t).grund == 'lage_neben_spur'
    assert rueckweg(spur, (x, y, g), t + fs.SPUR_ALTER_S + 0.1).grund == 'spur_zu_alt'
    assert rueckweg(spur, (x, y, math.nan), t).grund == 'lage_ungueltig'
    assert rueckweg(Lagenspur(), (x, y, g), t).grund == 'keine_spur'
    # Luecke: 6 cm ohne Lage
    spur = Lagenspur()
    for k in range(20):
        spur.aufnehmen(0.01 * k, 0, 0, 0.1 * k)
    for k in range(20):
        spur.aufnehmen(0.25 + 0.01 * k, 0, 0, 2.0 + 0.1 * k)
    ab = spur.abschnitt((0.44, 0, 0), 4.0)
    assert ab.sigma[-1] == pytest.approx(0.19, abs=1e-6)
    # Alter: Punkte aelter als SPUR_ALTER_S beenden die Kette
    spur = Lagenspur()
    for k in range(40):
        spur.aufnehmen(0.01 * k, 0, 0, 0.0 if k < 20 else 30.0)
    ab = spur.abschnitt((0.39, 0, 0), 30.0)
    assert ab.sigma[-1] == pytest.approx(0.19, abs=1e-6)


def test_abschnitt_endet_vor_dem_dritten_stueckwechsel():
    b = [('g', 0.3), ('d', 10), ('g', 0.05), ('d', -10), ('g', 0.05)]
    wahr = vorwaerts(b)
    ab = spur_aus(wahr).abschnitt(wahr[-1][1:], wahr[-1][0])
    assert ab.stueckwechsel == 2
    erwartet = 0.05 + R_BUG_M * math.radians(10) + 0.05
    assert ab.sigma[-1] == pytest.approx(erwartet, abs=0.012)
    assert fw.stueckwechsel(ab.lagen) == 2
    alle = [p[1:] for p in wahr[::5]]
    assert fw.stueckwechsel(alle) == 4


def test_umkehr_der_drehrichtung_ist_ein_stueckwechsel():
    wahr = vorwaerts([('g', 0.3), ('d', 8), ('d', -8)])
    ab = spur_aus(wahr).abschnitt(wahr[-1][1:], wahr[-1][0])
    assert ab.stueckwechsel == 2          # gerade -> links, links -> rechts


# ---------------------------------------------------------------------------
#  Station: nur rueckwaerts
# ---------------------------------------------------------------------------
def weg_aus(bausteine, mit_frist=False):
    r, wahr = rueckweg_von(bausteine, mit_frist=mit_frist)
    assert r.lagen, r.grund
    return Weg(r.lagen, r.sigma), wahr


def test_station_folgt_dem_weg_rueckwaerts_bis_zum_ende():
    weg, _ = weg_aus([('g', 0.3), ('b', 0.8, 20), ('d', 10)])
    st = Station(weg, zeit=0.0)
    s = weg.laenge
    zeit = 0.0
    grund = ''
    while not grund:
        s -= 0.002
        zeit += 0.04
        grund = st.odom(weg.lage_bei(s), zeit)
    assert grund == 'weg'
    assert st.s <= 2 * fw.ANHALTEWEG_M + 0.003
    assert st.max_abstand < 1e-3


def test_station_nur_rueckwaerts_umkehr():
    weg, _ = weg_aus([('g', 0.6), ('d', 20)])
    st = Station(weg)
    for k in range(1, 51):                       # 0,10 m zurueck
        assert st.odom(weg.lage_bei(weg.laenge - 0.002 * k)) == ''
    s_jetzt = st.s
    assert s_jetzt == pytest.approx(weg.laenge - 0.10, abs=1e-3)
    # wieder vor: bis 5 mm geduldet, dann umkehr
    assert st.odom(weg.lage_bei(s_jetzt + 0.004)) == ''
    assert st.s == pytest.approx(s_jetzt, abs=1e-6)
    assert st.odom(weg.lage_bei(s_jetzt + 0.009)) == 'umkehr'
    assert st.odom(weg.lage_bei(s_jetzt - 0.05)) == 'umkehr'   # Ende bleibt


def test_station_kein_sprung_nach_vorn_oder_hinten():
    weg, _ = weg_aus([('g', 0.6), ('d', 20)])
    st = Station(weg)
    for k in range(1, 26):
        st.odom(weg.lage_bei(weg.laenge - 0.002 * k))
    # die juengste Lage liegt ausserhalb des Fensters: keine Zuordnung dorthin
    assert st.odom(weg.lage_bei(weg.laenge)) in ('umkehr', 'abweichung')
    st = Station(weg)
    # 8 cm nach hinten springen: ausserhalb des Fensters (5 cm), Abweichung
    assert st.odom(weg.lage_bei(weg.laenge - 0.08)) == 'abweichung'
    # 4 cm nach hinten (eine Zelle, etwa nach einer Odometrieluecke): im Fenster
    st = Station(weg)
    assert st.odom(weg.lage_bei(weg.laenge - 0.04)) == ''
    assert st.s == pytest.approx(weg.laenge - 0.04, abs=1e-4)
    # nach vorn reicht das Fenster nur 1,5 cm: 4 cm vor ist keine Zuordnung
    st = Station(weg)
    for k in range(1, 51):
        assert st.odom(weg.lage_bei(weg.laenge - 0.002 * k)) == ''
    d, s = weg.match(weg.lage_bei(weg.laenge - 0.06), st.s - fw.FENSTER_RUECK_M,
                     st.s + fw.FENSTER_VOR_M)
    assert s <= st.s + fw.FENSTER_VOR_M + 1e-9 and d > 0.02


def test_station_pendeln_kein_abkuerzen():
    """Nach 10 Grad hin und 10 Grad zurueck hat die jetzige Lage dieselbe Lage
    wie vor dem Pendeln; gerade zurueck waere ein Abkuerzen."""
    weg, wahr = weg_aus([('g', 0.3), ('d', 10), ('d', -10)])
    q = wahr[-1][1:]
    alt = weg.match(q, 0.0, weg.laenge - 0.12)
    assert alt[0] < 1e-3                          # dieselbe Lage gibt es frueher
    st = Station(weg)
    assert st.odom(q) == ''
    assert st.s == pytest.approx(weg.laenge, abs=1e-3)
    zurueck = (q[0] - 0.02 * math.cos(q[2]), q[1] - 0.02 * math.sin(q[2]), q[2])
    assert st.odom(zurueck) == 'abweichung'
    # rueckgaengig in der richtigen Reihenfolge geht
    st = Station(weg)
    s = weg.laenge
    grund = ''
    while s > 0.1 and not grund:
        s -= 0.002
        grund = st.odom(weg.lage_bei(s))
    assert grund == ''


def test_station_wende_nie_zum_ersten_schenkel():
    """Lagen beider Schenkel einer Wende liegen raeumlich uebereinander, aber
    mit 180 Grad Gier: ihr Eckenabstand ist ueberall mindestens 0,46 m."""
    for x in np.linspace(0.0, 0.5, 26):
        assert eckenabstand((x, 0.0, 0.0), (x, 0.0, math.pi)) >= 0.46
    weg, wahr = weg_aus([('g', 0.5), ('d', 180), ('g', 0.3)])
    erster = [p[1:] for p in wahr if p[3] == 0.0 and p[1] > 0.2]
    for q in erster[::20]:
        assert weg.match(q, 0.0, weg.laenge)[0] > 0.4


def test_station_abweichung_beim_drehen_ohne_weg():
    weg, wahr = weg_aus([('g', 0.6)])
    q = wahr[-1][1:]
    st = Station(weg)
    assert st.odom((q[0], q[1], q[2] + math.radians(2.0))) == ''
    assert Station(weg).odom((q[0], q[1], q[2] + math.radians(2.5))) == 'abweichung'


@pytest.mark.parametrize('grad', [10, 25])
def test_station_gehaeuseweg_beim_zurueckdrehen_ist_weg_der_bugecke(grad):
    """Der gefahrene Gehaeuseweg der Station ist der Weg der schnellsten Ecke
    (Lesart A, Entwurf 2.4), auch wenn die Achse still steht: Zurueckdrehen
    um grad zaehlt R_Bug x Winkel, nicht den Achsweg (fast 0)."""
    weg, _ = weg_aus([('g', 0.6), ('d', grad)])
    dreh = R_BUG_M * math.radians(grad)
    st = Station(weg)
    k, q = 0, weg.lagen[-1]
    while 0.002 * (k + 1) <= dreh:
        k += 1
        q = weg.lage_bei(weg.laenge - 0.002 * k)
        assert st.odom(q) == ''
    assert math.hypot(q[0] - weg.lagen[-1][0], q[1] - weg.lagen[-1][1]) < 0.003
    assert st.gehaeuseweg == pytest.approx(0.002 * k, abs=1e-4)
    assert st.gehaeuseweg == pytest.approx(weg.laenge - st.s, abs=1e-3)
    assert st.gehaeuseweg > 0.9 * dreh


def test_station_endet_mit_weg_nach_gefahrenem_gehaeuseweg():
    """Ende ``weg`` auch ohne Fortschritt der Station (Entwurf 2.3): Die
    Rueckfahrt pendelt beim Zurueckdrehen je 4 mm zurueck, 4 mm vor
    (innerhalb UMKEHR_TOL_M) und 1 mm zurueck. Die Station faellt kaum, der
    Eckenweg waechst; bei L - 2 x ANHALTEWEG_M Eckenweg endet die Fahrt,
    damit kein Teil mehr als 0,40 m faehrt (vorher nicht)."""
    weg, _ = weg_aus([('g', 0.3), ('d', 20)])
    grenze = weg.laenge - 2.0 * fw.ANHALTEWEG_M
    st = Station(weg, zeit=0.0)
    s, zeit, gefahren, q_alt = weg.laenge, 0.0, 0.0, weg.lagen[-1]
    grund = ''
    while not grund and zeit < 20.0:
        for ds in (-0.004, 0.004, -0.001):
            s += ds
            zeit += 0.04
            q = weg.lage_bei(s)
            gefahren += eckenabstand(q_alt, q)
            q_alt = q
            grund = st.odom(q, zeit)
            if grund:
                break
            assert gefahren < grenze, (gefahren, st.gehaeuseweg)
    assert grund == 'weg'
    assert gefahren >= grenze
    assert st.gehaeuseweg == pytest.approx(gefahren, abs=1e-9)
    # nicht ueber die Station beendet: sie steht noch im Zurueckdrehen
    assert st.s > 2.0 * fw.ANHALTEWEG_M + 0.2
    assert weg.laenge - st.s < fw.drehanteil_m(weg.lagen)


def test_match_abstand_nur_aus_dem_fenster():
    """Liegt die beste Stelle eines Teilstuecks ausserhalb des Fensters, zaehlt
    der Abstand nur aus dem Fenster (nicht der kleinere des ganzen Stuecks)."""
    lagen = [(0.0, 0.0, 0.0), (0.04, 0.0, 0.0), (0.08, 0.0, 0.0)]
    weg = Weg(lagen, [0.0, 0.04, 0.08])
    q = (0.07, 0.0, 0.0)
    assert weg.match(q, 0.0, 0.08)[0] == pytest.approx(0.0, abs=1e-6)
    d, s = weg.match(q, 0.0, 0.05)
    assert s == pytest.approx(0.05, abs=1e-6) and d == pytest.approx(0.02, abs=1e-5)
    d, s = weg.match(q, 0.0, 0.05, bevorzugt=0.05)
    assert s == pytest.approx(0.05, abs=1e-6) and d == pytest.approx(0.02, abs=1e-5)
    # die Station sieht dieselbe Lage darum als Abweichung
    st = Station(weg)
    st.s = 0.035
    assert st.odom(q) == 'abweichung'


def test_station_ohne_fortschritt():
    weg, _ = weg_aus([('g', 0.6)])
    st = Station(weg, zeit=0.0)
    q = weg.lage_bei(weg.laenge - 0.002)
    assert st.odom(q, 1.0) == ''
    assert st.odom(q, 3.4) == ''
    assert st.odom(q, 3.6) == 'ohne_fortschritt'


# ---------------------------------------------------------------------------
#  Richtung, Vorschau, Rampe, Befehl
# ---------------------------------------------------------------------------
def test_richtung_am_jungen_ende():
    weg, _ = weg_aus([('g', 0.6), ('d', 20)])           # zuletzt links gedreht
    s = weg.laenge
    assert fw.richtung_ok(weg, s, 0.0, -0.1)             # zurueckdrehen
    assert not fw.richtung_ok(weg, s, 0.0, 0.1)          # weiter zur Ursache des Halts
    assert not fw.richtung_ok(weg, s, -0.03, 0.1)
    # Bremsen: verhaeltnisgleich kleiner geht, Richtungswechsel nicht
    assert fw.richtung_ok(weg, s, 0.0, 0.05, vorher=(0.0, 0.1))
    assert not fw.richtung_ok(weg, s, 0.0, 0.12, vorher=(0.0, 0.1))
    assert not fw.richtung_ok(weg, s, 0.0, 0.05, vorher=(-0.01, 0.1))
    assert fw.richtung_ok(weg, s, 0.0, -0.05, vorher=(0.0, 0.1))   # rueckwaerts ohnehin
    assert fw.richtung_ok(weg, s, 0.0, 0.0)
    weg, _ = weg_aus([('g', 0.6)])
    assert fw.richtung_ok(weg, weg.laenge, -0.04, 0.0)
    assert not fw.richtung_ok(weg, weg.laenge, 0.04, 0.0)


def test_richtung_gleicher_befehl_hinter_einer_umkehr():
    """Bremsausnahme nur fuer echtes Verkleinern (Entwurf 2.2): Derselbe Befehl
    wie zuletzt ausgegeben (Faktor 1) oder ein kaum kleinerer wird an der
    jetzigen Station geprueft. Vorwaerts 10 Grad rechts, dann 10 Grad links
    gependelt; zurueck erst rechts bis zur Umkehrstelle, dahinter links."""
    weg, _ = weg_aus([('g', 0.3), ('d', -10), ('d', 10)])
    rechts = (0.0, -0.08)
    # vor der Umkehrstelle ist rechts richtig, auch als gleicher Befehl
    s = weg.laenge - 0.01
    assert fw.richtung_ok(weg, s, *rechts) and fw.richtung_ok(weg, s, *rechts, vorher=rechts)
    # Gegenrichtung (Faktor < 0) ist kein Bremsen
    assert not fw.richtung_ok(weg, s, 0.0, 0.04, vorher=rechts)
    s_um = weg.laenge - R_BUG_M * math.radians(10)
    for hinter in (0.004, 0.02):
        s = s_um - hinter
        q = weg.lage_bei(s)
        assert not fw.richtung_ok(weg, s, *rechts)
        assert not fw.richtung_ok(weg, s, *rechts, vorher=rechts)              # Faktor 1
        assert not fw.richtung_ok(weg, s, 0.0, -0.0799, vorher=rechts)         # kaum kleiner
        assert fw.richtung_ok(weg, s, 0.0, -0.04, vorher=rechts)               # Bremsen
        assert fw.richtung_ok(weg, s, 0.0, 0.08)                               # links richtig
        assert fw.befehl_grund(weg, q, s, *rechts, aus=rechts) == 'richtung'
    # Bremsen heisst: das schnellere Rad mindestens eine Stufe der Rundung langsamer
    assert fw.BREMSEN_MIN_MPS == pytest.approx(1.0 / fw.UPM_JE_MPS)
    rad0 = max(abs(x) for x in fw.raeder(*rechts))
    knapp = 1.0 - fw.BREMSEN_MIN_MPS / rad0
    s = s_um - 0.02
    assert fw.richtung_ok(weg, s, 0.0, rechts[1] * (knapp - 1e-6), vorher=rechts)
    assert not fw.richtung_ok(weg, s, 0.0, rechts[1] * (knapp + 1e-3), vorher=rechts)


def test_vorschau_drehen_ueber_das_stueckende():
    weg, _ = weg_aus([('g', 0.6), ('d', 20)])
    r_dreh = fw.drehanteil_m(weg.lagen)
    s = weg.laenge - r_dreh                              # Drehen ist zurueckgenommen
    q = weg.lage_bei(s)
    ok, d = fw.vorschau_ok(weg, q, s, 0.0, -0.127)
    assert not ok and d > D_ABBRUCH_M
    assert fw.vorschau_ok(weg, q, s, 0.0, -0.05)[0]       # langsamer geht
    assert fw.befehl_grund(weg, q, s, 0.0, -0.126, aus=(0.0, -0.12)) == 'vorschau'
    assert fw.befehl_grund(weg, q, s, 0.0, -0.128, aus=(0.0, -0.12)) == 'befehl_ungueltig'
    # gerade zurueck ist dort richtig
    assert fw.vorschau_ok(weg, q, s, -0.049, 0.0)[0]
    # nicht ueber den Anfang des Abschnitts hinaus
    q0 = weg.lage_bei(0.01)
    assert not fw.vorschau_ok(weg, q0, 0.01, -0.049, 0.0)[0]


def test_vorschau_prueft_jeden_punkt_des_anhaltebogens():
    """Die Mitte des Anhaltebogens liegt weiter als D_ABBRUCH_M vom Weg, sein
    Ende nah: abgelehnt (vier Punkte, Entwurf 2.2). Weg folgerichtig (sigma =
    Eckenweg) mit einer Delle von 12 mm; die jetzige Lage 14,5 mm daneben
    (die Station nimmt sie noch an), Befehl gerade zurueck."""
    lagen = [(-0.20, 0.0, 0.0), (-0.0229, 0.0, 0.0), (-0.0115, -0.012, 0.0), (0.0, 0.0, 0.0)]
    sigma = [0.0]
    for a, b in zip(lagen, lagen[1:]):
        sigma.append(sigma[-1] + eckenabstand(a, b))
    weg = Weg.aus_json(Weg(lagen, sigma).als_json(1))
    q, s = (0.0, 0.0145, 0.0), weg.laenge
    assert weg.match(q, s - fw.FENSTER_RUECK_M, s + fw.FENSTER_VOR_M)[0] <= D_ABBRUCH_M
    v, w = -V_K, 0.0
    tau = fw.anhalteweg_vw(v, w) / gtempo(v, w)
    fenster = (s - fw.anhalteweg_vw(v, w) - fw.VORSCHAU_RUECK_M, s + fw.UMKEHR_TOL_M)
    assert weg.match(fw.bewege(q, v, w, tau), *fenster)[0] <= D_ABBRUCH_M      # Ende nah
    assert weg.match(fw.bewege(q, v, w, 0.5 * tau), *fenster)[0] > D_ABBRUCH_M  # Mitte weit
    ok, d = fw.vorschau_ok(weg, q, s, v, w)
    assert not ok and d > D_ABBRUCH_M
    # Seit Commit G1b scheitert gerade mit V_K schon an der Grenze je Rad
    # (Wert vor Vorschau); mit der Grenze je Rad bleibt es die Vorschau.
    assert fw.befehl_grund(weg, q, s, v, w, aus=(v, w)) == 'rad_zu_schnell'
    v = -fw.RAD_MAX_MPS
    assert not fw.vorschau_ok(weg, q, s, v, w)[0]
    assert fw.befehl_grund(weg, q, s, v, w, aus=(v, w)) == 'vorschau'


def test_rampe_im_takt_mit_echtem_dt():
    assert fw.rampe_ok(-0.006, 0.0, 0.0, 0.0, 0.05)
    assert not fw.rampe_ok(-0.006, 0.0, 0.0, 0.0, 0.01)   # 100-Hz-Sender
    assert not fw.rampe_ok(0.0, 0.02, 0.0, 0.0, 0.05)
    assert fw.rampe_ok(0.0, 0.015, 0.0, 0.0, 0.05)
    assert not fw.rampe_ok(-0.049, 0.0, 0.0, 0.0, 5.0)    # dt hoechstens 0,1 s
    assert fw.rampe_ok(0.0, 0.0, -0.049, 0.127, 0.0)      # Null geht immer


def test_befehl_grund_werte():
    weg, wahr = weg_aus([('g', 0.6)])
    q, s = wahr[-1][1:], weg.laenge
    assert fw.befehl_grund(weg, q, s, 0.001, 0.0) == 'befehl_ungueltig'
    assert fw.befehl_grund(weg, q, s, math.nan, 0.0) == 'befehl_ungueltig'
    assert fw.befehl_grund(weg, q, s, -0.05, 0.0, aus=(-0.049, 0.0)) == 'befehl_ungueltig'
    assert fw.befehl_grund(weg, q, s, 0.0, 0.0) == ''
    assert fw.befehl_grund(weg, q, s, -0.006, 0.0) == ''
    assert fw.befehl_grund(weg, q, s, -0.02, 0.0) == 'rampe'
    # auf gerader Spur steht Drehen genau quer (90 Grad): Richtung erlaubt es
    assert fw.befehl_grund(weg, q, s, 0.0, 0.01) == ''
    weg, wahr = weg_aus([('g', 0.6), ('d', 20)])
    q, s = wahr[-1][1:], weg.laenge
    assert fw.befehl_grund(weg, q, s, 0.0, 0.01) == 'richtung'
    assert fw.befehl_grund(weg, q, s, 0.0, -0.01) == ''


def test_befehl_grenze_je_rad():
    """Commit G1b: kein Rad schneller als RAD_MAX_MPS, auch wenn das
    Gehaeusetempo unter V_K bleibt. Steht dann ein Rad, laeuft keine Ecke
    schneller als 0,049 m/s (Hebel 1,362, freikommen_gleichlauf)."""
    weg, wahr = weg_aus([('g', 0.6)])
    q, s = wahr[-1][1:], weg.laenge
    # gerade: 0,036 geht, 0,040 nicht (frueher bis V_K = 0,049)
    assert fw.befehl_grund(weg, q, s, -0.036, 0.0, aus=(-0.036, 0.0)) == ''
    assert fw.befehl_grund(weg, q, s, -0.040, 0.0, aus=(-0.040, 0.0)) == 'rad_zu_schnell'
    assert fw.befehl_grund(weg, q, s, -0.049, 0.0, aus=(-0.049, 0.0)) == 'rad_zu_schnell'
    # Drehen mit V_K: die Raeder laufen nur 0,024 m/s
    weg, wahr = weg_aus([('g', 0.4), ('d', 20)])
    q, s = wahr[-1][1:], weg.laenge
    w = -fw.V_K / fw.gtempo(0.0, 1.0)
    assert max(abs(r) for r in fw.raeder(0.0, w)) == pytest.approx(0.0244, abs=1e-4)
    assert fw.befehl_grund(weg, q, s, 0.0, w, aus=(0.0, w)) == ''
    # mit einem stehenden Rad: die schnellste Ecke bleibt bei 0,049 m/s
    assert fg.HEBEL_STEHENDES_RAD * fw.RAD_MAX_MPS <= 0.0491
    # die Grenze je Rad ist enger als V_K nur, wo ein Rad schneller als
    # RAD_MAX_MPS liefe: im ganzen Raster der Richtungen bei V_K
    zahl = {'rad_zu_schnell': 0, 'sonst': 0}
    for i in range(181):
        phi = 0.5 * math.pi * i / 180
        for sgn in (1, -1):
            v, w = -math.cos(phi), sgn * math.sin(phi)
            g = fw.gtempo(v, w)
            v, w = v * fw.V_K / g, w * fw.V_K / g
            rad = max(abs(r) for r in fw.raeder(v, w))
            grund = fw.befehl_grund(weg, q, s, v, w, aus=(v, w))
            if rad > fw.RAD_MAX_MPS + 1e-9:
                assert grund == 'rad_zu_schnell'
                zahl['rad_zu_schnell'] += 1
            else:
                assert grund in ('', 'richtung', 'vorschau')
                zahl['sonst'] += 1
    # gerade und flache Boegen fallen unter die Grenze je Rad, Drehen nicht
    assert zahl['rad_zu_schnell'] > 0 and zahl['sonst'] > 0


# ---------------------------------------------------------------------------
#  Aufnahme und Drehpruefung (Entwurf 2.6)
# ---------------------------------------------------------------------------
class Odom:
    """Spielt Odometrie (30 Hz) in eine Aufnahme: v laut Raedern, Gier laut
    Kreisel, Raeder drehen mit dem Faktor ``raeder`` mit."""

    def __init__(self, aufnahme):
        self.a = aufnahme
        self.t, self.x, self.y, self.g = 0.0, 0.0, 0.0, 0.0
        self.gruende = []

    def fahren(self, dauer, v, w, raeder=1.0, befehl=True, dt=1.0 / 30.0):
        for _ in range(int(round(dauer / dt))):
            if befehl:
                self.a.befehl(self.t, w)
            self.x += v * dt * math.cos(self.g)
            self.y += v * dt * math.sin(self.g)
            self.g += w * dt
            self.t += dt
            self.gruende.append(self.a.odom(self.t, self.x, self.y, self.g, v, w, w * dt,
                                            raeder * w * dt))
        return self


def test_drehung_ohne_raeder_leert():
    o = Odom(Aufnahme()).fahren(5.0, 0.1, 0.0).fahren(1.0, 0.0, 0.2, raeder=0.0)
    assert 'hand_oder_schlupf' in o.gruende
    assert o.a.spur.leer


def test_langsame_drehung_von_hand_leert():
    o = Odom(Aufnahme()).fahren(5.0, 0.1, 0.0)
    o.fahren(5.0, 0.0, 0.01, raeder=0.0, befehl=True)    # unter der Aufnahmeschwelle
    assert 'hand_oder_schlupf' in o.gruende


def test_schrubben_20_prozent_bleibt():
    o = Odom(Aufnahme()).fahren(5.0, 0.1, 0.0).fahren(2.6, 0.0, 0.2, raeder=0.8)
    assert set(o.gruende) == {''}
    assert len(o.a.spur.punkte) > 40


def test_drehlage_nur_mit_befehl_gleichen_vorzeichens():
    o = Odom(Aufnahme()).fahren(3.0, 0.1, 0.0)
    o.fahren(0.5, 0.0, 0.2, befehl=False)
    assert o.gruende[-1] == 'hand_oder_schlupf'
    # befohlen, dann 3 s Nachlauf ohne neuen Befehl: bleibt
    o = Odom(Aufnahme()).fahren(3.0, 0.1, 0.0).fahren(1.0, 0.0, 0.2)
    o.fahren(3.0, 0.0, 0.05, befehl=False)
    assert set(o.gruende) == {''}
    o.fahren(0.4, 0.0, 0.05, befehl=False)               # 3,4 s nach dem Befehl
    assert o.gruende[-1] == 'hand_oder_schlupf'
    # Befehl mit anderem Vorzeichen zaehlt nicht
    o = Odom(Aufnahme()).fahren(3.0, 0.1, 0.0).fahren(0.5, 0.0, -0.2)
    o.fahren(0.3, 0.0, 0.2, befehl=False)
    assert o.gruende[-1] == 'hand_oder_schlupf'


def test_ohne_raeder_und_rueckwaerts():
    o = Odom(Aufnahme())
    assert o.a.odom(0.1, 0, 0, 0, 0.1, 0.0, 0.0, None) == 'raeder_fehlen'
    a = Aufnahme(ohne_raeder=True)
    assert a.odom(0.1, 0, 0, 0, 0.1, 0.0, 0.0, None) == ''
    o = Odom(Aufnahme()).fahren(2.0, 0.1, 0.0).fahren(0.2, -0.05, 0.0)
    assert o.gruende[-1] == 'rueckwaerts' and o.a.spur.leer


@pytest.mark.parametrize('kriechen_s', [0.6, 1.0, 1.4, 3.0])
def test_kriechen_vor_dem_halt_wird_aufgenommen(kriechen_s):
    """Befund der Gegenpruefung (Reihe FG, fg_g4s4_nordb_sueda): Amadeus wird
    vor dem Halt langsamer als AUFNAHME_V und rollt noch einige Millimeter.
    Die jetzige Lage bleibt dicht am juengsten Punkt, der Weg wird frei."""
    o = Odom(Aufnahme()).fahren(6.0, 0.1, 0.0).fahren(kriechen_s, 0.009, 0.0)
    assert set(o.gruende) == {''}
    q = (o.x, o.y, o.g)
    assert fw.eckenabstand(o.a.spur.punkte[-1][:3], q) <= fw.PUNKT_M
    r = fw.rueckweg(o.a.spur, q, o.t)
    assert r.zulaessig, r.grund


def test_langsam_rueckwaerts_und_stand_kommen_nicht_in_die_spur():
    # langsam rueckwaerts (ueber RUECKWAERTS_V): kein Punkt, und die Lage
    # liegt dann neben der Spur (keine Rueckfahrt)
    o = Odom(Aufnahme()).fahren(6.0, 0.1, 0.0)
    n = len(o.a.spur.punkte)
    o.fahren(2.0, -0.009, 0.0)
    assert len(o.a.spur.punkte) == n
    assert fw.rueckweg(o.a.spur, (o.x, o.y, o.g), o.t).grund == fw.GRUND_LAGE_NEBEN_SPUR
    # im Stand (auch mit v = 0 und kleiner Lageaenderung unter PUNKT_M) weder
    # Punkt noch Zeit: die Spur altert
    o = Odom(Aufnahme()).fahren(6.0, 0.1, 0.0)
    n, t0 = len(o.a.spur.punkte), o.a.spur.juengste_zeit
    o.fahren(fw.SPUR_ALTER_S + 1.0, 0.0001, 0.0)
    assert len(o.a.spur.punkte) == n and o.a.spur.juengste_zeit == t0
    assert fw.rueckweg(o.a.spur, (o.x, o.y, o.g), o.t).grund == fw.GRUND_SPUR_ZU_ALT


def test_kriechen_nur_wenn_raeder_und_lage_vorwaerts_sagen():
    """Widersprechen sich Raeder und Lage, kommt kein Punkt dazu: Lage 3 cm
    zurueck bei v = 0 (etwa ein Sprung der Odometrie), oder Lage 1,5 cm
    vorwaerts bei v leicht rueckwaerts."""
    o = Odom(Aufnahme()).fahren(6.0, 0.1, 0.0)
    n = len(o.a.spur.punkte)
    t, x, y = o.t, o.x, o.y
    for k in range(1, 31):
        assert o.a.odom(t + k / 30.0, x - 0.001 * k, y, 0.0, 0.0, 0.0, 0.0, 0.0) == ''
    assert len(o.a.spur.punkte) == n
    o2 = Odom(Aufnahme()).fahren(6.0, 0.1, 0.0)
    n2 = len(o2.a.spur.punkte)
    t, x, y = o2.t, o2.x, o2.y
    for k in range(1, 16):
        assert o2.a.odom(t + k / 30.0, x + 0.001 * k, y, 0.0, -0.005, 0.0, 0.0, 0.0) == ''
    assert len(o2.a.spur.punkte) == n2


def test_station_uhr_anhalten():
    weg, _ = weg_aus([('g', 0.6)])
    q = weg.lagen[-1]
    st = fw.Station(weg, zeit=0.0)
    assert st.odom(q, 1.0) == ''
    st.uhr_anhalten(3.0)
    assert st.odom(q, 6.0) == ''                          # 3 s seit dem Anhalten
    assert st.odom(q, 6.6) == fw.GRUND_OHNE_FORTSCHRITT   # 3,6 s
    st2 = fw.Station(weg, zeit=0.0)
    for t in (1.0, 2.0, 3.0, 4.0, 5.0):
        st2.uhr_anhalten(t)
        assert st2.odom(q, t) == ''
    assert st2.odom(q, 8.6) == fw.GRUND_OHNE_FORTSCHRITT
    st2.uhr_anhalten(9.0)                                  # nach dem Ende ohne Wirkung
    assert st2.grund == fw.GRUND_OHNE_FORTSCHRITT


def test_drehpruefung_werte():
    d = Drehpruefung()
    assert d.odom(0.0, 0.5, 0.36)                        # 0,14 <= 0,3*0,5 + 0,02
    assert not d.odom(0.1, 0.05, 0.0)                    # 0,19 > 0,3*0,55 + 0,02
    d = Drehpruefung()
    assert d.odom(0.0, 0.019, 0.0)                       # Drift bis 0,02 rad
    # nach dem Fenster vergessen
    d = Drehpruefung()
    assert not d.odom(0.0, 0.1, 0.0)
    assert d.odom(fw.DREH_FENSTER_S + 1.0, 0.0, 0.0)


# ---------------------------------------------------------------------------
#  Weg als JSON
# ---------------------------------------------------------------------------
def test_weg_json_hin_und_zurueck():
    weg, _ = weg_aus([('g', 0.6), ('d', 20)])
    text = weg.als_json(3)
    d = json.loads(text)
    assert d['schema'] == 'fahrtor_freikommen_weg.v1' and d['aktivierung'] == 3
    assert len(d['lagen']) <= fw.WEG_PUNKTE_MAX == 43
    zurueck = Weg.aus_json(text, 3)
    assert zurueck.laenge == pytest.approx(weg.laenge)
    with pytest.raises(ValueError):
        Weg.aus_json(text, 4)
    falsch = dict(d, schema='x')
    with pytest.raises(ValueError):
        Weg.aus_json(json.dumps(falsch))
    gestreckt = dict(d, lagen=[e[:3] + [e[3] * 1.2] for e in d['lagen']])
    with pytest.raises(ValueError):
        Weg.aus_json(json.dumps(gestreckt))
    with pytest.raises(ValueError):
        Weg.aus_json('{"schema": "fahrtor_freikommen_weg.v1", "aktivierung": 1, '
                     '"lagen": [[0, 0, 0, 0], [NaN, 0, 0, 0.01]]}')
    with pytest.raises(ValueError):
        Weg.aus_json('kein json')


def test_weg_mit_knappem_spurabstand_passt_in_die_nachricht():
    """Befund der Gegenpruefung: Die Aufnahme nimmt Punkte mit 1e-12 Spielraum
    unter PUNKT_M an. Liegen sie so knapp, braucht der Weg 43 Lagen (jetzige
    Lage, juengster Punkt, 40 volle, der gemischte); mit der Grenze 42 lehnte
    der Knoten den eingefrorenen Weg ab."""
    spur = Lagenspur()
    schritt = PUNKT_M - 1e-13
    for i in range(61):
        spur.aufnehmen(i * schritt, 0.0, 0.0, 0.02 * i)
    r = rueckweg(spur, (60 * schritt, 0.0, 0.0), 1.3, mit_frist=False)
    assert r.zulaessig
    weg = Weg(r.lagen, r.sigma)
    text = weg.als_json(5)
    assert len(json.loads(text)['lagen']) == 43
    assert Weg.aus_json(text, 5).laenge == pytest.approx(weg.laenge)


# ---------------------------------------------------------------------------
#  Eigenschaften (fester Samen)
# ---------------------------------------------------------------------------
def zufallsspur(rng):
    b = [('g', rng.uniform(0.1, 0.5))]
    for _ in range(rng.randint(1, 4)):
        art = rng.choice('gbd')
        if art == 'g':
            b.append(('g', rng.uniform(0.03, 0.4)))
        elif art == 'b':
            b.append(('b', rng.uniform(0.3, 3.0), rng.choice((-1, 1)) * rng.uniform(10, 80)))
        else:
            b.append(('d', rng.choice((-1, 1)) * rng.uniform(3, 60)))
    return b


def _umriss(schritt=0.02, innen=0.05):
    pkt = []
    for (ax, ay), (bx, by) in zip(fw.ECKEN, fw.ECKEN[1:] + fw.ECKEN[:1]):
        n = max(1, int(round(math.hypot(bx - ax, by - ay) / schritt)))
        pkt += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
    pkt += [(x, y) for x in np.arange(-fw.HECK_M + innen, fw.BUG_M, innen)
            for y in np.arange(-fw.HALBE_BREITE_M + innen, fw.HALBE_BREITE_M, innen)]
    return np.array(pkt)


UMRISS = _umriss()


def ausserhalb(lagen, vor):
    """Groesster Abstand eines Gehaeusepunkts der ``lagen`` von der Flaeche,
    die das Gehaeuse in den Lagen ``vor`` ueberstrichen hat."""
    V = np.asarray(vor, dtype=float)
    cv, sv = np.cos(V[:, 2]), np.sin(V[:, 2])
    schlecht = 0.0
    for x, y, g in lagen:
        c, s = math.cos(g), math.sin(g)
        px = x + c * UMRISS[:, 0] - s * UMRISS[:, 1]
        py = y + s * UMRISS[:, 0] + c * UMRISS[:, 1]
        dx, dy = px[:, None] - V[None, :, 0], py[:, None] - V[None, :, 1]
        lx, ly = cv * dx + sv * dy, -sv * dx + cv * dy
        ox = np.maximum(np.maximum(-fw.HECK_M - lx, 0.0), lx - fw.BUG_M)
        oy = np.maximum(np.maximum(-fw.HALBE_BREITE_M - ly, 0.0), ly - fw.HALBE_BREITE_M)
        schlecht = max(schlecht, float(np.max(np.min(np.hypot(ox, oy), axis=1))))
    return schlecht


def vorwaerts_im_abschnitt(wahr, laenge):
    """Wahre Vorwaertslagen des Abschnitts (vom Ende zurueck bis laenge Gehaeuseweg)."""
    aus, weg = [wahr[-1][1:]], 0.0
    for a, b in zip(reversed(wahr[:-1]), reversed(wahr[1:])):
        weg += eckenabstand(a[1:], b[1:])
        if weg > laenge + 1e-9:
            break
        aus.append(a[1:])
    return aus[::2]


def test_eigenschaft_angenommene_lagen_bleiben_im_rand():
    """Satz 2 an Zufallslagen nahe dem Weg: Wird eine Lage mit hoechstens
    D_ABBRUCH_M zugeordnet, liegt kein Gehaeusepunkt mehr als RAND_M
    (eigentlich D_ABBRUCH_M plus Rundung) neben der ueberstrichenen Flaeche."""
    rng = samen('eigenschaft_lagen')
    angenommen = abgelehnt = 0
    schlecht = 0.0
    spuren = 0
    while spuren < 25:
        b = zufallsspur(rng)
        r, wahr = rueckweg_von(b)
        if len(r.lagen) < 2:
            continue
        spuren += 1
        weg = Weg(r.lagen, r.sigma)
        vor = vorwaerts_im_abschnitt(wahr, weg.laenge)
        proben = []
        for _ in range(30):
            s = rng.uniform(0.0, weg.laenge)
            p = weg.lage_bei(s)
            q = (p[0] + rng.uniform(-0.025, 0.025), p[1] + rng.uniform(-0.025, 0.025),
                 p[2] + math.radians(rng.uniform(-4.0, 4.0)))
            d, _ = weg.match(q, 0.0, weg.laenge)
            if d <= D_ABBRUCH_M:
                angenommen += 1
                proben.append(q)
            else:
                abgelehnt += 1
        if proben:
            schlecht = max(schlecht, ausserhalb(proben, vor))
    assert angenommen > 150 and abgelehnt > 150
    assert schlecht <= D_ABBRUCH_M + 1e-3
    assert schlecht <= RAND_M


class Antrieb:
    """Glaetter (Rampen 0,12/0,30 hoch, 0,30/0,60 runter, ein Faktor fuer
    beide Achsen), Latenz, Rundung auf Motor-U/min, Verzug je Rad,
    Bremsrampe je Rad (100 ms aus 0,049 m/s)."""

    def __init__(self, rng):
        self.glatt = (0.0, 0.0)
        self.latenz = rng.uniform(0.10, 0.16)
        self.verzug = (rng.uniform(0.0, 0.25), rng.uniform(0.0, 0.25))
        self.puffer = []                           # (t, links, rechts)
        self.rad = [0.0, 0.0]

    def glaetter(self, v, w, dt=0.05):
        hoch, runter = (0.12, 0.30), (0.30, 0.60)
        cur, cmd = self.glatt, (v, w)
        eta = 1.0
        grenzen = []
        for i in (0, 1):
            steigt = abs(cmd[i]) >= abs(cur[i]) and cur[i] * cmd[i] >= 0.0
            grenzen.append((hoch if steigt else runter)[i] * dt)
            d = abs(cmd[i] - cur[i])
            if d > grenzen[i]:
                eta = min(eta, grenzen[i] / d)
        self.glatt = tuple(cur[i] + eta * (cmd[i] - cur[i]) for i in (0, 1))
        return self.glatt

    def setzen(self, t, v, w):
        links, rechts = (u / fw.UPM_JE_MPS for u in fw.radsollwerte_upm(v, w))
        self.puffer.append((t, links, rechts))

    def _soll(self, t, i):
        soll = 0.0
        for tt, links, rechts in self.puffer:
            if tt + self.latenz + self.verzug[i] <= t:
                soll = (links, rechts)[i]
        return soll

    def schritt(self, t, dt):
        a = 0.049 / 0.10 * dt
        for i in (0, 1):
            soll = self._soll(t, i)
            r = self.rad[i]
            self.rad[i] = soll if abs(soll - r) <= a else r + math.copysign(a, soll - r)
        links, rechts = self.rad
        return 0.5 * (links + rechts), (rechts - links) / fw.SPURWEITE_M


def rueckfahrt(weg, q0, rng, sender, t_max=14.0, dt=0.01):
    """Rueckfahrt mit Fahrtor-Modell; Lagen bis zum Stillstand (Odometrie = Welt)."""
    st = Station(weg, zeit=0.0)
    an = Antrieb(rng)
    q, t = tuple(q0), 0.0
    lagen = [q]
    aus, t_aus = (0.0, 0.0), -0.05
    eingang = (0.0, 0.0)
    grund = ''
    t_takt, t_odom, ende_t = 0.0, 0.0, None
    while t < t_max:
        if t >= t_takt - 1e-9:
            t_takt += 0.05
            if not grund:
                lim = V_K
                vf, wf = weg.richtung(min(st.s, weg.laenge - 0.004))
                av, aw = fw.A_V * 0.05 * 0.95, fw.A_W * 0.05 * 0.95
                if sender == 'gefuehrt':
                    zv, zw = -0.8 * lim * vf, -0.8 * lim * wf
                    # Commit G1b: auch der gefuehrte Sender haelt die Grenze
                    # je Rad (mit 0,8 wie beim Gehaeusetempo)
                    rad = max(abs(r) for r in fw.raeder(zv, zw))
                    if rad > 0.8 * fw.RAD_MAX_MPS:
                        zv, zw = (zv * 0.8 * fw.RAD_MAX_MPS / rad,
                                  zw * 0.8 * fw.RAD_MAX_MPS / rad)
                    nv = eingang[0] + 0.5 * max(-av, min(av, zv - eingang[0])) \
                        + 0.5 * rng.uniform(-1, 1) * av
                    nw = eingang[1] + 0.5 * max(-aw, min(aw, zw - eingang[1])) \
                        + 0.5 * rng.uniform(-1, 1) * aw
                else:
                    nv = eingang[0] + rng.uniform(-1, 1) * av
                    nw = eingang[1] + rng.uniform(-1, 1) * aw
                nv = min(nv, 0.0)
                g = gtempo(nv, nw)
                if g > lim:
                    nv, nw = nv * lim / g, nw * lim / g
                eingang = (nv, nw)
                grund = fw.befehl_grund(weg, q, st.s, nv, nw, aus, t - t_aus)
                if not grund:
                    aus, t_aus = eingang, t
            if grund:
                aus = (0.0, 0.0)
                ende_t = t if ende_t is None else ende_t
            an.setzen(t, *an.glaetter(*aus))
        v, w = an.schritt(t, dt)
        q = fw.bewege(q, v, w, dt)
        t += dt
        lagen.append(q)
        if t >= t_odom - 1e-9:
            t_odom += 1.0 / 30.0
            if not grund:
                grund = st.odom(q, t)
        if ende_t is not None and t - ende_t > 1.5 and v == 0.0 and w == 0.0:
            break
    return lagen, grund, st


@pytest.mark.parametrize('sender', ['gefuehrt', 'fremd'])
def test_eigenschaft_rueckfahrt_bleibt_im_rand(sender):
    rng = samen('eigenschaft_rueckfahrt_' + sender)
    ergebnisse = []
    spuren = 0
    while spuren < 14:
        b = zufallsspur(rng)
        r, wahr = rueckweg_von(b)
        if not r.zulaessig:
            continue
        spuren += 1
        weg = Weg(r.lagen, r.sigma)
        lagen, grund, st = rueckfahrt(weg, wahr[-1][1:], rng, sender)
        vor = vorwaerts_im_abschnitt(wahr, weg.laenge)
        ergebnisse.append((ausserhalb(lagen[::4], vor), grund, weg.laenge - st.s))
    schlecht = max(e[0] for e in ergebnisse)
    assert schlecht <= RAND_M, ergebnisse
    if sender == 'gefuehrt':
        # die Rueckfahrten kommen wirklich voran (sonst prueft die Eigenschaft nichts)
        assert sum(1 for e in ergebnisse if e[2] >= 0.15) >= 7, ergebnisse


# ---------------------------------------------------------------------------
#  Herleitungen und Vertraege
# ---------------------------------------------------------------------------
def test_konstanten_aus_ihren_gruenden():
    assert D_ABBRUCH_M == pytest.approx(RAND_M - 0.0052)
    assert D_ABBRUCH_M == pytest.approx(0.0148)
    assert PUNKT_M == pytest.approx(fs.PUNKT_ABSTAND_M / 2)
    assert fw.LUECKE_M == fs.LUECKE_M
    assert WEG_MAX_M == fs.RUECK_MAX_M == 0.40
    # Achse 0,15 m zurueck nach dem Ende des Rueckfolgers (Befund der
    # Gegenpruefung: mit 0,19 m kam sie 0,147 m zurueck)
    assert ACHS_MIN_M == pytest.approx(fs.RUECK_MIN_M + fw.ENDE_RUECKFOLGER_M)
    assert ACHS_MIN_M == pytest.approx(0.20)
    assert fw.FENSTER_RUECK_M == 0.05 and fw.FENSTER_VOR_M == pytest.approx(0.015)
    assert fw.UMKEHR_TOL_M == pytest.approx(PUNKT_M / 2)
    assert R_BUG_M == pytest.approx(0.386, abs=5e-4)
    assert fw.R_HECK_M == pytest.approx(0.255, abs=5e-4)
    assert fw.T_LAT_S == pytest.approx(0.213, abs=1e-3)
    assert fw.WEG_PUNKTE_MAX == 43
    assert fw.DREH_FENSTER_S == fs.SPUR_ALTER_S
    assert (fw.DREH_TOL_REL, fw.DREH_TOL_ABS_RAD, fw.DREH_BEFEHL_S) == (0.3, 0.02, 3.2)
    # Gierdrift: Budget / Hebel, gerundet wie im Entwurf
    assert fw.GIERDRIFT_HEBEL_M == pytest.approx(0.786, abs=1e-3)
    assert fw.GIERDRIFT_RAD_MAX == pytest.approx(
        fw.GIERDRIFT_BUDGET_M / fw.GIERDRIFT_HEBEL_M, rel=0.01)
    assert fw.RUECKWAERTS_PROBE_GEBOGEN is None


def test_spur_alter_vorschlag_aus_drift():
    assert fw.spur_alter_vorschlag_s(0.0) == fs.SPUR_ALTER_S
    # Commit G1b: die Frist reicht bis 16,5 s (Baum 18 s), dazu bis 1 s bis
    # zum ersten Befehl und 1 s Auslauf
    assert fw.spur_alter_vorschlag_s(math.radians(0.004)) == pytest.approx(
        fw.GIERDRIFT_RAD_MAX / math.radians(0.004) - 16.5 - 2.0)
    assert fw.spur_alter_vorschlag_s(math.radians(0.004)) == pytest.approx(15.2, abs=0.05)
    # die gemessene Pausendrift (K-6l, 53,9 urad/s) traegt SPUR_ALTER_S
    assert fw.spur_alter_vorschlag_s(53.9e-6) == fs.SPUR_ALTER_S


def test_reserve_traegt_die_gierdrift():
    """Befund der Gegenpruefung: Seit G1b (Frist 16,5 s) und mit Zeit bis zum
    ersten Befehl und Auslauf reichte die Reserve von 5,0 mm nicht mehr."""
    zeit = fs.SPUR_ALTER_S + fw.FRIST_MAX_S + fw.ZEIT_BIS_BEFEHL_S + fw.AUSLAUF_S
    drift_m = 53.9e-6 * zeit * fw.GIERDRIFT_HEBEL_M
    assert drift_m <= fw.GIERDRIFT_BUDGET_M
    assert 0.0016 + 0.0012 + 0.00003 + 0.0005 + fw.GIERDRIFT_BUDGET_M <= fw.RESERVE_M
    assert fw.D_ABBRUCH_M == pytest.approx(RAND_M - fw.RESERVE_M)
    from robot_navigation import cmd_vel_mission_gate as tor
    assert fw.ZEIT_BIS_BEFEHL_S == tor.FREIKOMMEN_WEG_BEREIT_S
    assert fw.AUSLAUF_S == tor.FREIKOMMEN_AUSLAUF_S
    assert fw.spur_alter_vorschlag_s(1e-6) == fs.SPUR_ALTER_S
    assert fw.spur_alter_vorschlag_s(math.radians(1.0) / 35.0) < fw.SPUR_ALTER_MIN_S
    assert fw.spur_alter_vorschlag_s(-1.0) is None
    assert fw.spur_alter_vorschlag_s(math.nan) is None


def _profil():
    return yaml.safe_load(
        (PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8'))


def test_kontur_und_rand_gleich_spur_und_realprofil():
    assert (fw.HECK_M, fw.BUG_M, fw.HALBE_BREITE_M, fw.RAND_M) == (
        fs.HECK_M, fs.BUG_M, fs.HALBE_BREITE_M, fs.RAND_M)
    p = _profil()['local_costmap']['local_costmap']['ros__parameters']
    roh = yaml.safe_load(p['footprint'])
    xs, ys = [x for x, _ in roh], [y for _, y in roh]
    assert (fw.HECK_M, fw.BUG_M, fw.HALBE_BREITE_M) == pytest.approx(
        (-min(xs), max(xs), max(ys)))
    assert RAND_M == pytest.approx(p['footprint_padding'])
    assert sorted(fw.ECKEN) == sorted((x, y) for x, y in roh)


def test_rampen_aus_dem_glaetter():
    g = _profil()['velocity_smoother']['ros__parameters']
    assert fw.A_V == pytest.approx(min(abs(g['max_accel'][0]), abs(g['max_decel'][0])))
    assert fw.A_W == pytest.approx(min(abs(g['max_accel'][2]), abs(g['max_decel'][2])))


def test_bremszeit_und_takte():
    basis = (REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_basis.launch.py').read_text(
        encoding='utf-8')
    assert re.search(r'^BREMSEN_MS = (\d+)$', basis, re.M).group(1) == str(
        int(round(fw.T_BREMS_S * 1000)))
    ekf = yaml.safe_load((REPO / 'src' / 'robot_state_estimation' / 'config'
                          / 'ekf_hwt601_mapping.yaml').read_text(encoding='utf-8'))
    hz = ekf['hwt601_mapping_ekf']['ros__parameters']['frequency']
    assert fw.T_LAT_S == pytest.approx(0.13 + 1.0 / hz + 0.05)
    tor = (PACKAGE_ROOT / 'robot_navigation' / 'cmd_vel_mission_gate.py').read_text(
        encoding='utf-8')
    assert 'FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S = 3.0\n' in tor
    assert ('FREIKOMMEN_OHNE_FORTSCHRITT_S = FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S + 0.5\n'
            in tor)
    assert fw.OHNE_FORTSCHRITT_S == 3.5
    assert 'FREIKOMMEN_FORTSCHRITT_M = freikommen_spur.PUNKT_ABSTAND_M / 2.0\n' in tor
    assert fw.FORTSCHRITT_M == pytest.approx(fs.PUNKT_ABSTAND_M / 2)
    assert 'FREIKOMMEN_FRIST_RESERVE_S = 1.5\n' in tor
    assert fw.FRIST_FEST_S == pytest.approx(3.5 + 1.5)
    # Seit der Gegenpruefung F0 (Befund 2) faehrt das gerade Paket hoechstens
    # 0,036 m/s (mit stehendem Rad keine Ecke ueber 0,050). Seit Commit G1b
    # gilt dieselbe Grenze je Rad auch im gebogenen Paket (RAD_MAX_MPS); das
    # Gehaeusetempo bleibt V_K.
    assert 'FREIKOMMEN_MAX_RUECK_MPS = 0.036\n' in tor
    assert V_K == 0.049
    assert fw.RAD_MAX_MPS == fg.FAHRT_MAX_MPS == 0.036
    assert 'FREIKOMMEN_RUHE_MPS = 0.01\n' in tor
    assert fw.AUFNAHME_V == 0.01


def test_radgeometrie_wie_base_hardware():
    roh = yaml.safe_load((REPO / 'src' / 'base_hardware' / 'config'
                          / 'base_hardware_params.yaml').read_text(encoding='utf-8'))
    p = next(iter(roh.values()))['ros__parameters']
    assert fw.RAD_RADIUS_M == p['wheel_radius_m']
    assert fw.SPURWEITE_M == p['wheel_separation_m']
    assert fw.GETRIEBE == p['gear_ratio']


# Seit Commit G2 laedt das Fahrtor den Baustein (wirksam nur mit dem
# Unterschalter allow_freikommen_gebogen). Jeder weitere Nutzer kommt mit
# seinem eigenen Commit in diese Liste.
NUTZER_IM_PRODUKT = ['src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py',
                     # Commit G4: Knoten und Rueckfolger (nur mit gebogen)
                     'src/robot_navigation/robot_navigation/freikommen.py',
                     'src/robot_navigation/robot_navigation/freikommen_rueckfolger.py']


def test_nur_bekannte_nutzer_im_produkt_laden_das_modul():
    """Kein Paket, keine Startdatei, kein Einstiegspunkt nennt freikommen_weg
    ausser den bekannten Nutzern (dieses Modul selbst und Tests aussen vor)."""
    treffer = []
    for pfad in (REPO / 'src').rglob('*'):
        if not pfad.is_file() or pfad.suffix not in ('.py', '.xml', '.yaml', '.cfg', '.sh'):
            continue
        if '/test/' in str(pfad) or pfad.name.startswith('test_') or pfad.name == 'freikommen_weg.py':
            continue
        if 'freikommen_weg' in pfad.read_text(encoding='utf-8', errors='replace'):
            treffer.append(str(pfad.relative_to(REPO)))
    assert sorted(treffer) == sorted(NUTZER_IM_PRODUKT)
    for datei in (REPO / 'tools' / 'kartierung' / 'start_raumfahrt.sh',
                  REPO / 'tools' / 'kartierung' / 'raumfahrt_pruefen.py',
                  REPO / 'tools' / 'kartierung' / 'freikommen_probe.py'):
        if datei.exists():
            assert 'freikommen_weg' not in datei.read_text(encoding='utf-8')


# ---------------------------------------------------------------------------
#  Laser im Weg (Commit G3)
# ---------------------------------------------------------------------------
def _gerader_weg(laenge=0.4):
    lagen = [(-laenge + i * 0.01, 0.0, 0.0) for i in range(int(round(laenge / 0.01)) + 1)]
    sigma = [0.0]
    for a, b in zip(lagen, lagen[1:]):
        sigma.append(sigma[-1] + eckenabstand(a, b))
    return Weg(lagen, sigma)


def _drehweg(grad):
    """Auf der Stelle von 0 auf grad gedreht (base_link im Ursprung)."""
    schritte = max(2, int(abs(grad) / 1.0))
    lagen = [(0.0, 0.0, math.radians(grad) * i / schritte) for i in range(schritte + 1)]
    sigma = [0.0]
    for a, b in zip(lagen, lagen[1:]):
        sigma.append(sigma[-1] + eckenabstand(a, b))
    return Weg(lagen, sigma)


def _base(q, welt):
    """Weltpunkte -> base_link der Lage q."""
    x, y, g = q
    c, s = math.cos(g), math.sin(g)
    return [(c * (wx - x) + s * (wy - y), -s * (wx - x) + c * (wy - y)) for wx, wy in welt]


def test_weg_belegt_gerade():
    weg = _gerader_weg()
    q = weg.lagen[-1]
    # neben der Spur, im Gehaeuse einer frueheren Lage: zaehlt
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, [(-0.45, 0.20)])) == 1
    # knapp ausserhalb der halben Breite: zaehlt nicht
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, [(-0.45, 0.24)])) == 0
    # im jetzigen Gehaeuse: eigener Punkt, zaehlt nicht
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, [(0.0, 0.10)])) == 0
    # dicht hinter dem Heck: in der naechsten Lage
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, [(-0.12, 0.0)])) == 1
    # hinter dem Anfang des Wegs: nie im Gehaeuse
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, [(-0.53, 0.0)])) == 0
    # jeder Punkt zaehlt einmal
    assert fw.weg_belegt_punkte(weg, weg.laenge, q,
                                _base(q, [(-0.3, 0.1), (-0.3, -0.1), (-0.2, 0.0)])) == 3


def test_weg_belegt_nur_noch_zu_fahrende_lagen():
    weg = _gerader_weg()
    # halb zurueckgefahren: Lage bei s = 0,2
    q = weg.lage_bei(0.2)
    # vor dem Bug der jetzigen Lage (schon gefahren): zaehlt nicht
    assert fw.weg_belegt_punkte(weg, 0.2, q, _base(q, [(-0.02, 0.0)])) == 0
    assert fw.weg_belegt_punkte(weg, 0.2, q, _base(q, [(-0.40, 0.2)])) == 1
    assert fw.lagen_bis_zum_anfang(weg, 0.0) == (weg.lagen[0],)
    assert len(fw.lagen_bis_zum_anfang(weg, weg.laenge)) == 41


def test_weg_belegt_seite_beim_zurueckdrehen():
    """Nach 30 Grad Drehen links: Beim Zurueckdrehen schwenkt die rechte
    Bugecke durch einen Bereich, den das jetzige Gehaeuse nicht deckt."""
    weg = _drehweg(30)
    q = weg.lagen[-1]
    welt = [(0.30, -0.15)]
    assert not fw.im_gehaeuse(*_base(q, welt)[0])          # jetzt frei
    assert fw.im_gehaeuse(*_base(weg.lagen[0], welt)[0])   # beim Anfang im Gehaeuse
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, welt)) == 1
    # links vorn (dorthin dreht er nicht zurueck): frei
    assert fw.weg_belegt_punkte(weg, weg.laenge, q, _base(q, [(0.20, 0.45)])) == 0


def test_weg_belegt_reichweite():
    assert fw.WEG_BELEGT_REICHWEITE_M == pytest.approx(fw.WEG_MAX_M + R_BUG_M)
    rng = random.Random(5)
    weg = _gerader_weg()
    q = weg.lagen[-1]
    for _ in range(2000):
        r = rng.uniform(fw.WEG_BELEGT_REICHWEITE_M, 3.0)
        phi = rng.uniform(-math.pi, math.pi)
        assert fw.weg_belegt_punkte(weg, weg.laenge, q,
                                    [(r * math.cos(phi), r * math.sin(phi))]) == 0
    assert fw.WEG_BELEGT_MEHR_ALS == 3

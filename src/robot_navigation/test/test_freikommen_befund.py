"""Befund des Knotens freikommen (Paket Freikommen, Commit F3).

Entwurf Freikommen 3.3, 7.1. Ohne ROS-Knoten:

- Laserpunkte und Haltebereich zaehlen wie das Pruefwerkzeug und das
  Fahrtor (Zufallsscans); Rand, Mastsektor, Drehring, Vorschau.
- ``Befehlsverlauf``: Nullfolge 1,2 s kein Anlass, 1,3 s Anlass; Folge der
  vorigen Fahrt nach ``neue_fahrt`` kein Anlass; ``gesperrt_s``.
- ``anlass``: jeder Untergrund von ``keine_engstelle``.
- ``Stellen``: die zweite Rueckfahrt an einer Stelle und die vierte einer
  Fahrt sind die letzten; 0,46 m Fortschritt setzt die Stelle zurueck,
  0,40 m Rueckfahrt nicht.
- Vertraege der Herleitungen gegen die Profile (regler_halt_s,
  gesperrt_fenster_s, anfrage_frist_s, bewegt, befehl_mps).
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

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import freikommen_befund as fb  # noqa: E402
from robot_navigation import freikommen_spur as fs  # noqa: E402
from robot_navigation import turn_area  # noqa: E402

STRAHLEN = 2160
MAST = range(336, 745)         # stl27l.yaml 236..304 nativ: 56..124 Grad im Scan, hinten
LASER_TF = ((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.pi / 4),
                                 math.cos(math.pi / 4)))
WINKEL0 = 0.0
SCHRITT = 2.0 * math.pi / STRAHLEN
R_MIN, R_MAX = 0.02, 25.0


def _rp():
    pfad = REPO / 'tools' / 'kartierung'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    import raumfahrt_pruefen as rp
    return rp


def _zufallsscan(rng):
    return [math.nan if i in MAST else rng.choice(
        (3.0, rng.uniform(0.02, 0.7), math.inf, math.nan, -1.0, 30.0))
        for i in range(STRAHLEN)]


def _punkte(ranges, laser=LASER_TF):
    return fb.laserpunkte(ranges, WINKEL0, SCHRITT, R_MIN, R_MAX, laser)


# ---------------------------------------------------------------------------
#  Laser
# ---------------------------------------------------------------------------

def test_laserpunkte_wie_das_pruefwerkzeug():
    rp = _rp()
    rng = random.Random(11)
    for _ in range(20):
        ranges = _zufallsscan(rng)
        scan = {'angle_min': WINKEL0, 'angle_increment': SCHRITT,
                'range_min': R_MIN, 'range_max': R_MAX, 'ranges': ranges}
        werkzeug = list(rp.laserpunkte(scan, LASER_TF))
        eigen = _punkte(ranges)
        assert len(eigen) == len(werkzeug)
        for (x, y, r), (wx, wy, wr) in zip(eigen, werkzeug):
            assert x == pytest.approx(wx, abs=1e-12)
            assert y == pytest.approx(wy, abs=1e-12)
            assert r == pytest.approx(wr, abs=1e-9)


def test_haltebereich_zaehlt_wie_pruefwerkzeug_und_fahrtor():
    rp = _rp()
    rng = random.Random(5)
    for _ in range(40):
        ranges = _zufallsscan(rng)
        scan = {'angle_min': WINKEL0, 'angle_increment': SCHRITT,
                'range_min': R_MIN, 'range_max': R_MAX, 'ranges': ranges}
        eigen = fb.punkte_im_haltebereich(
            _punkte(ranges), tor_modul.FREIKOMMEN_HALTEBEREICH)
        assert eigen == rp.punkte_im_haltebereich(scan, LASER_TF, rp.HALTEBEREICH)
        assert eigen == tor_modul.haltebereich_punkte(
            ranges, WINKEL0, SCHRITT, R_MIN, R_MAX, LASER_TF)


def test_laserpunkte_unlesbare_lage_fail_closed():
    with pytest.raises(ValueError):
        fb.laserpunkte([1.0], 0.0, 0.1, 0.02, 25.0, ((0, 0, 0), (0, 0, 0, 2.0)))
    with pytest.raises(ValueError):
        fb.laserpunkte([1.0], 0.0, 0.1, 0.02, 25.0, 'kaputt')


def test_rand_um_die_kontur():
    hinten, vorn, halb = fb.KONTUR
    punkte = [
        (0.0, 0.0, 90.0),                       # in der Kontur: nicht im Rand
        (0.0, halb + 0.149, 90.0),              # am Rand
        (0.0, halb + 0.151, 90.0),              # knapp draussen
        (vorn + 0.10, 0.0, 0.0),                # vorn im Rand
        (vorn + 0.10, halb + 0.10, 30.0),       # Ecke: hypot(0,1;0,1) <= 0,15
        (vorn + 0.11, halb + 0.11, 30.0),       # Ecke: 0,156 > 0,15
        (hinten - 0.05, 0.0, 180.0),            # hinten, aber im Mastsektor
        (hinten - 0.05, 0.0, 120.0),            # hinten, ausserhalb des Masts
    ]
    assert fb.punkte_im_rand(punkte) == 4
    assert fb.abstand_zur_kontur(vorn + 0.03, halb + 0.04) == pytest.approx(0.05)
    assert fb.abstand_zur_kontur(0.0, 0.0) == 0.0


def test_drehring_wie_turn_area_mit_gleichem_ring():
    rng = random.Random(8)
    for _ in range(30):
        ranges = _zufallsscan(rng)
        _eigen, ring = turn_area.near_points(
            ranges, WINKEL0, SCHRITT, R_MIN, R_MAX, LASER_TF)
        assert fb.punkte_im_drehring(_punkte(ranges), ring_m=turn_area.RING_M) == ring


def test_drehring_groesser_als_der_ring_der_kontur():
    assert fb.DREHRING_M == pytest.approx(turn_area.RING_M + 0.05)
    punkte = [(0.52, 0.0, 0.0), (0.0, 0.54, 90.0), (0.0, 0.56, 90.0),
              (0.0, 0.0, 90.0), (-0.5, 0.0, 180.0)]
    assert fb.punkte_im_drehring(punkte) == 2


def _pfosten(x0, y=0.24, anzahl=4, abstand=0.02):
    return [(x0 + i * abstand, y, 90.0) for i in range(anzahl)]


def test_vorschau_frei_bis_zur_hoechsten_strecke():
    assert fb.haltebereich_vorschau_m(
        [], tor_modul.FREIKOMMEN_HALTEBEREICH, 3, fs.RUECK_MAX_M) == pytest.approx(0.40)
    # Punkte ausserhalb |y| <= 0,25 laufen nie hinein
    assert fb.haltebereich_vorschau_m(
        _pfosten(0.20, y=0.27), tor_modul.FREIKOMMEN_HALTEBEREICH, 3,
        fs.RUECK_MAX_M) == pytest.approx(0.40)


def test_vorschau_pfosten_an_der_flanke():
    polygon = tor_modul.FREIKOMMEN_HALTEBEREICH
    # belegt erst mit dem vierten Punkt: x = 0,00 + s >= 0,31 ab s = 0,31
    assert fb.haltebereich_vorschau_m(
        _pfosten(0.00), polygon, 3, fs.RUECK_MAX_M) == pytest.approx(0.30)
    # nah: der hinterste der vier Punkte (x = 0,20) braucht 0,11 m
    assert fb.haltebereich_vorschau_m(
        _pfosten(0.20), polygon, 3, fs.RUECK_MAX_M) == pytest.approx(0.10)
    # drei Punkte belegen nie
    assert fb.haltebereich_vorschau_m(
        _pfosten(0.20, anzahl=3), polygon, 3, fs.RUECK_MAX_M) == pytest.approx(0.40)
    # schon jetzt belegt
    assert fb.haltebereich_vorschau_m(
        _pfosten(0.32, y=0.0), polygon, 3, fs.RUECK_MAX_M) == 0.0


def test_vorschau_gleich_der_einzelzaehlung():
    rng = random.Random(4)
    polygon = tor_modul.FREIKOMMEN_HALTEBEREICH
    for _ in range(200):
        punkte = [(rng.uniform(-0.2, 0.5), rng.uniform(-0.3, 0.3), 0.0)
                  for _ in range(rng.randint(0, 12))]
        ergebnis = fb.haltebereich_vorschau_m(punkte, polygon, 3, 0.40)
        erwartet = 0.0
        if fb.punkte_im_haltebereich(punkte, polygon) <= 3:
            for k in range(1, 21):
                s = k * 0.02
                if fb.punkte_im_haltebereich(
                        [(x + s, y, r) for x, y, r in punkte], polygon) > 3:
                    break
                erwartet = s
        assert ergebnis == pytest.approx(erwartet)


# ---------------------------------------------------------------------------
#  Befehlsverlauf und Anlass
# ---------------------------------------------------------------------------

def _nullfolge(verlauf, t0, dauer, takt=0.05):
    t = t0
    while t <= t0 + dauer + 1e-9:
        verlauf.regler(0.0, 0.0, t)
        t += takt
    return t - takt


def test_nullfolge_1_2_s_kein_anlass_1_3_s_anlass():
    for dauer, erwartet in ((1.2, fb.ANLASS_KEINE_ENGSTELLE), (1.3, fb.ANLASS_REGLER)):
        verlauf = fb.Befehlsverlauf()
        verlauf.regler(0.1, 0.0, 99.9)
        ende = _nullfolge(verlauf, 100.0, dauer)
        jetzt = ende + 0.4
        art, _ = fb.anlass(verlauf.null_s(jetzt), verlauf.alter_s(jetzt),
                           verlauf.gesperrt_s(jetzt), True, verlauf.zuletzt_fahrt)
        assert art == erwartet, dauer


def test_nullfolge_endet_mit_fahrt():
    verlauf = fb.Befehlsverlauf()
    _nullfolge(verlauf, 0.0, 2.0)
    assert verlauf.null_s(3.0) == pytest.approx(2.0)
    verlauf.regler(0.05, 0.0, 2.1)
    assert verlauf.null_s(3.0) == 0.0
    assert verlauf.zuletzt_fahrt is True
    # nicht Endliches gilt als Fahrt, nie als Halt
    _nullfolge(verlauf, 3.0, 2.0)
    verlauf.regler(math.nan, 0.0, 5.1)
    assert verlauf.null_s(5.2) == 0.0


def test_folge_der_vorigen_fahrt_ist_kein_anlass():
    verlauf = fb.Befehlsverlauf()
    ende = _nullfolge(verlauf, 0.0, 1.5)
    verlauf.neue_fahrt()
    assert verlauf.null_s(ende + 0.1) == 0.0
    assert verlauf.alter_s(ende + 0.1) == math.inf
    art, untergrund = fb.anlass(verlauf.null_s(ende), verlauf.alter_s(ende),
                                verlauf.gesperrt_s(ende), False, verlauf.zuletzt_fahrt)
    assert (art, untergrund) == (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_KEIN_WEG)


def test_gesperrt_zaehlt_nur_frische_fahrt_mit_null_des_tors():
    verlauf = fb.Befehlsverlauf()
    t = 0.0
    for _ in range(20):            # 1 s Regler faehrt, Tor gibt null
        verlauf.regler(0.1, 0.0, t)
        verlauf.tor(0.0, 0.0, t + 0.01)
        t += 0.05
    assert verlauf.gesperrt_s(t) == pytest.approx(0.95, abs=0.06)
    for _ in range(20):            # Tor laesst durch
        verlauf.regler(0.1, 0.0, t)
        verlauf.tor(0.1, 0.0, t + 0.01)
        t += 0.05
    assert verlauf.gesperrt_s(t) == pytest.approx(0.95, abs=0.06)
    for _ in range(20):            # Regler null: nicht gesperrt
        verlauf.regler(0.0, 0.0, t)
        verlauf.tor(0.0, 0.0, t + 0.01)
        t += 0.05
    assert verlauf.gesperrt_s(t) == pytest.approx(0.95, abs=0.06)
    # Regler schweigt laenger als die Frist: Tor-Null ist nicht gesperrt
    verlauf.regler(0.1, 0.0, t)
    for k in range(1, 20):
        verlauf.tor(0.0, 0.0, t + 0.3 + k * 0.05)
    assert verlauf.gesperrt_s(t + 2.0) == pytest.approx(0.95, abs=0.06)
    # aus dem Fenster gefallen
    assert verlauf.gesperrt_s(t + 20.0) == 0.0


@pytest.mark.parametrize('null_s,alter_s,gesperrt_s,bewegt,fahrt,erwartet', [
    (1.4, 0.5, 0.0, False, False, (fb.ANLASS_REGLER, '')),
    (1.4, 0.5, 2.0, False, False, (fb.ANLASS_REGLER, '')),
    (1.4, 3.5, 0.0, False, False, (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_KEIN_WEG)),
    (0.0, math.inf, 0.0, False, False,
     (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_KEIN_WEG)),
    (0.0, 0.2, 0.3, False, True,
     (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_TOR_VORHER)),
    (0.0, 0.2, 0.25, False, True, (fb.ANLASS_KEIN_LASERHINDERNIS, '')),
    (0.0, 0.2, 0.0, True, True, (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_KEIN_HALT)),
    (0.5, 0.2, 0.0, False, False, (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_KEIN_HALT)),
    (math.nan, 0.2, 0.0, False, False,
     (fb.ANLASS_KEINE_ENGSTELLE, fb.UNTERGRUND_KEIN_HALT)),
])
def test_anlass_je_untergrund(null_s, alter_s, gesperrt_s, bewegt, fahrt, erwartet):
    assert fb.anlass(null_s, alter_s, gesperrt_s, bewegt, fahrt) == erwartet


def test_untergruende_wie_meldungen():
    sys.path.insert(0, str(REPO / 'src' / 'mission_manager'))
    from mission_manager import freikommen_meldung as fm
    assert set(fb.UNTERGRUENDE) == set(fm.UNTERGRUENDE)


# ---------------------------------------------------------------------------
#  Stellen
# ---------------------------------------------------------------------------

def _stellen():
    return fb.Stellen(tor_modul.FREIKOMMEN_MAX_JE_STELLE,
                      tor_modul.FREIKOMMEN_MAX_JE_FAHRT,
                      tor_modul.FREIKOMMEN_STELLE_M)


def test_zweite_rueckfahrt_an_einer_stelle_ist_die_letzte():
    s = _stellen()
    s.halt(1.0, 0.0)
    assert s.rueckfahrt_erlaubt()
    s.rueckfahrt()
    assert not s.ist_letzte()
    s.fortschritt(0.62, 0.0)          # 0,38 m zurueck: dieselbe Stelle
    s.fortschritt(1.10, 0.0)          # 0,10 m ueber den Halt: noch dieselbe
    s.halt(1.05, 0.0)
    assert s.je_stelle == 1
    s.rueckfahrt()
    assert s.ist_letzte()
    assert not s.rueckfahrt_erlaubt()


def test_rueckfahrt_von_0_40_setzt_die_stelle_nie_zurueck():
    s = _stellen()
    s.halt(0.0, 0.0)
    s.rueckfahrt()
    s.fortschritt(-0.40, 0.0)
    assert s.je_stelle == 1
    s.fortschritt(-0.45, 0.0)
    assert s.je_stelle == 1


def test_0_46_m_ueber_die_stelle_hinaus_ist_sie_passiert():
    s = _stellen()
    s.halt(0.0, 0.0)
    s.rueckfahrt()
    s.fortschritt(tor_modul.FREIKOMMEN_STELLE_M, 0.0)
    assert s.je_stelle == 0
    s.halt(0.5, 0.0)
    assert s.rueckfahrt_erlaubt()
    assert s.je_fahrt == 1


def test_vierte_rueckfahrt_der_fahrt_ist_die_letzte():
    s = _stellen()
    for i in range(4):
        s.halt(i * 1.0, 0.0)
        assert s.rueckfahrt_erlaubt(), i
        s.rueckfahrt()
        assert s.ist_letzte() is (i == 3), i
        s.fortschritt(i * 1.0 + 0.5, 0.0)
    s.halt(10.0, 0.0)
    assert not s.rueckfahrt_erlaubt()
    s.neue_fahrt()
    s.halt(10.0, 0.0)
    assert s.rueckfahrt_erlaubt()


def test_zaehler_des_fahrtors_zaehlt_mit():
    s = _stellen()
    s.halt(0.0, 0.0)
    assert not s.rueckfahrt_erlaubt(rueckfahrten_tor=4)
    assert s.rueckfahrt_erlaubt(rueckfahrten_tor=3)
    s.rueckfahrt()
    assert s.ist_letzte(rueckfahrten_tor=4)
    # Unlesbares zaehlt nicht als Zaehler des Tors
    assert s.rueckfahrt_erlaubt(rueckfahrten_tor=True)


@pytest.mark.parametrize('args', [(0, 4, 0.46), (2, True, 0.46), (2, 4, 0.0),
                                  (2, 4, math.nan)])
def test_stellen_ungueltig(args):
    with pytest.raises(ValueError):
        fb.Stellen(*args)


# ---------------------------------------------------------------------------
#  Vertraege der Herleitungen
# ---------------------------------------------------------------------------

def _profil():
    return yaml.safe_load(
        (PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8'))


def _raumfahrt():
    return yaml.safe_load(
        (REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_raumfahrt.yaml')
        .read_text(encoding='utf-8'))


def _tor_vorgabe(name):
    text = (PACKAGE_ROOT / 'robot_navigation' / 'cmd_vel_mission_gate.py').read_text(
        encoding='utf-8')
    marke = f"self.declare_parameter('{name}', "
    assert text.count(marke) == 1, name
    return float(text.split(marke, 1)[1].split(')', 1)[0])


def test_regler_halt_aus_patience_und_befehlsfrist_des_tors():
    regler = _profil()['controller_server']['ros__parameters']
    raumfahrt = _raumfahrt().get('controller_server', {}).get('ros__parameters', {})
    toleranz = raumfahrt.get('failure_tolerance', regler['failure_tolerance'])
    assert fb.REGLER_HALT_S == pytest.approx(toleranz - _tor_vorgabe('command_timeout_s'))
    assert fb.GESPERRT_AB_S == pytest.approx(_tor_vorgabe('command_timeout_s'))


def test_fenster_wie_fortschrittspruefer_der_raumfahrt():
    pruefer = _raumfahrt()['controller_server']['ros__parameters']['progress_checker']
    assert fb.GESPERRT_FENSTER_S == pytest.approx(pruefer['movement_time_allowance'])
    real = _profil()['controller_server']['ros__parameters']['progress_checker']
    assert fb.BEWEGT_M == pytest.approx(
        pruefer.get('required_movement_radius', real['required_movement_radius']))
    assert fb.BEWEGT_RAD == pytest.approx(
        pruefer.get('required_movement_angle', real['required_movement_angle']))


def test_anfrage_frist_aus_dienstfrist_des_baums():
    navigator = _profil()['bt_navigator']['ros__parameters']
    assert fb.ANFRAGE_FRIST_S == pytest.approx(
        navigator['default_server_timeout'] / 1000.0 + 1.0)


def test_kontur_und_haltebereich_eine_quelle():
    assert fb.KONTUR == turn_area.BODY
    p = _profil()['local_costmap']['local_costmap']['ros__parameters']
    rand = p['footprint_padding']
    assert fb.KONTUR == pytest.approx((-0.11 - rand, 0.31 + rand, 0.23 + rand))
    assert fb.PUNKTE_MEHR_ALS == tor_modul.FREIKOMMEN_HALT_MEHR_ALS
    assert fb.VORSCHAU_SCHRITT_M == fs.SCHRITT_M


def test_rand_aus_vorausschau_und_raster():
    """0,10 m Vorausschau + 0,05 m Raster; beim Drehen 0,2 rad x 0,41 m + 0,05."""
    assert fb.RAND_M == pytest.approx(0.10 + 0.05)
    assert fb.RAND_M >= 0.2 * 0.41 + 0.05


# ---------------------------------------------------------------------------
#  Vorschau des Haltebereichs entlang des Wegs (gebogen, Commit G4)
# ---------------------------------------------------------------------------
def _weg_aus_lagen(lagen):
    from robot_navigation import freikommen_weg as fw
    sigma = [0.0]
    for a, b in zip(lagen, lagen[1:]):
        sigma.append(sigma[-1] + fw.eckenabstand(a, b))
    return fw.Weg(lagen, sigma)


def test_vorschau_weg_frei_bis_zum_anfang():
    from robot_navigation.cmd_vel_mission_gate import (
        FREIKOMMEN_HALT_MEHR_ALS, FREIKOMMEN_HALTEBEREICH)
    weg = _weg_aus_lagen([(-0.378 + 0.01 * i, 0.0, 0.0) for i in range(38)] + [(0.0, 0.0, 0.0)])
    q = weg.lagen[-1]
    # nichts in Reichweite: der ganze Weg, auch das Stueck unter 1 cm am Anfang
    assert fb.haltebereich_vorschau_weg([], weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
                                            FREIKOMMEN_HALT_MEHR_ALS) == pytest.approx(weg.laenge)


def test_vorschau_weg_beim_zurueckdrehen_schwenkt_der_haltebereich():
    """Nach 30 Grad Drehen links: Beim Zurueckdrehen schwenkt StopVorne nach
    rechts und fasst Punkte, die heute rechts vor dem Bug liegen."""
    import math
    from robot_navigation.cmd_vel_mission_gate import (
        FREIKOMMEN_HALT_MEHR_ALS, FREIKOMMEN_HALTEBEREICH)
    lagen = [(0.0, 0.0, math.radians(k)) for k in range(31)]
    weg = _weg_aus_lagen(lagen)
    q = weg.lagen[-1]
    # Punkte, die vor dem Drehen (Gier 0) mitten in StopVorne lagen
    welt = [(0.37 + dx, dy) for dx in (-0.02, 0.0, 0.02) for dy in (-0.10, -0.05, 0.0)]
    c, s = math.cos(q[2]), math.sin(q[2])
    punkte = [(c * x + s * y, -s * x + c * y, 0.0) for x, y in welt]
    assert fb.punkte_im_haltebereich(punkte, FREIKOMMEN_HALTEBEREICH) <= FREIKOMMEN_HALT_MEHR_ALS
    vorschau = fb.haltebereich_vorschau_weg(
        punkte, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH, FREIKOMMEN_HALT_MEHR_ALS)
    assert 0.0 < vorschau < weg.laenge - 0.02
    # weiter links (dorthin dreht er nicht zurueck): der ganze Weg frei
    links = [(c * x + s * y, -s * x + c * y, 0.0)
             for x, y in ((0.10 + dx, 0.45 + dy) for dx in (-0.02, 0.0, 0.02)
                          for dy in (0.0, 0.03))]
    assert fb.haltebereich_vorschau_weg(
        links, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
        FREIKOMMEN_HALT_MEHR_ALS) == pytest.approx(weg.laenge)
    # schon jetzt belegt: 0
    voll = [(0.37, 0.0, 0.0)] * 4
    assert fb.haltebereich_vorschau_weg(
        voll, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH, FREIKOMMEN_HALT_MEHR_ALS) == 0.0


def test_abstand_zum_polygon():
    from robot_navigation.cmd_vel_mission_gate import FREIKOMMEN_HALTEBEREICH as P
    assert fb.abstand_zum_polygon(0.37, 0.0, P) == 0.0
    assert fb.abstand_zum_polygon(0.37, -0.26, P) == pytest.approx(0.01)
    assert fb.abstand_zum_polygon(0.45, 0.0, P) == pytest.approx(0.02)
    assert fb.abstand_zum_polygon(0.46, 0.29, P) == pytest.approx(0.05)    # Ecke: 3-4-5
    assert fb.abstand_zum_polygon(0.20, 0.0, P) == pytest.approx(0.11)
    assert fb.abstand_zum_polygon(0.37, 0.27, P) == pytest.approx(0.02)    # linke Kante


def _drehweg_30():
    import math
    return _weg_aus_lagen([(0.0, 0.0, math.radians(k)) for k in range(31)])


def _in_lage(welt, q):
    import math
    c, s = math.cos(q[2]), math.sin(q[2])
    return [(c * (x - q[0]) + s * (y - q[1]), -s * (x - q[0]) + c * (y - q[1]), 0.0)
            for x, y in welt]


def test_vorschau_weg_saum_zaehlt_herankommende_punkte():
    """Befund FG: Beim Zurueckdrehen kommt eine Wand bis auf 1 cm an StopVorne
    heran, ohne hineinzureichen. Ohne Saum ist der ganze Weg frei; mit Saum
    endet die Vorschau, bevor die Wand so nah ist."""
    from robot_navigation.cmd_vel_mission_gate import (
        FREIKOMMEN_HALT_MEHR_ALS, FREIKOMMEN_HALTEBEREICH)
    weg = _drehweg_30()
    q = weg.lagen[-1]
    # in der Lage am Anfang des Wegs (Gier 0) 1 bis 1,5 cm rechts neben StopVorne
    welt = [(0.35 + dx, -0.26 - dy) for dx in (0.0, 0.02, 0.04) for dy in (0.0, 0.005)]
    punkte = _in_lage(welt, q)
    assert all(fb.abstand_zum_polygon(x, y, FREIKOMMEN_HALTEBEREICH) > 0.05
               for x, y, _ in punkte)                           # heute weit weg
    ohne = fb.haltebereich_vorschau_weg(punkte, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
                                        FREIKOMMEN_HALT_MEHR_ALS)
    assert ohne == pytest.approx(weg.laenge)                    # nie im Polygon
    mit = fb.haltebereich_vorschau_weg(punkte, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
                                       FREIKOMMEN_HALT_MEHR_ALS,
                                       saum_m=fb.HALTEBEREICH_SAUM_M)
    assert 0.0 < mit <= weg.laenge - 0.01
    # wo die Vorschau endet, liegen hoechstens drei Punkte im Saum, einen
    # Schritt weiter mehr
    def im_saum(s):
        return sum(1 for x, y, _ in _in_lage(welt, weg.lage_bei(s))
                   if fb.abstand_zum_polygon(x, y, FREIKOMMEN_HALTEBEREICH)
                   <= fb.HALTEBEREICH_SAUM_M)
    assert im_saum(weg.laenge - mit) <= FREIKOMMEN_HALT_MEHR_ALS
    assert im_saum(max(0.0, weg.laenge - mit - 0.01)) > FREIKOMMEN_HALT_MEHR_ALS
    # drei Punkte (nicht mehr als drei) halten nicht an
    drei = _in_lage(welt[:3], q)
    assert fb.haltebereich_vorschau_weg(drei, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
                                        FREIKOMMEN_HALT_MEHR_ALS,
                                        saum_m=fb.HALTEBEREICH_SAUM_M) == pytest.approx(weg.laenge)


def test_vorschau_weg_saum_ohne_punkte_die_sich_entfernen():
    """Das Hindernis vor dem Bug liegt beim Start im Saum (knapp vor StopVorne)
    und entfernt sich beim Zuruecksetzen: Es haelt die Vorschau nicht an."""
    from robot_navigation.cmd_vel_mission_gate import (
        FREIKOMMEN_HALT_MEHR_ALS, FREIKOMMEN_HALTEBEREICH)
    weg = _weg_aus_lagen([(-0.378 + 0.01 * i, 0.0, 0.0) for i in range(38)] + [(0.0, 0.0, 0.0)])
    q = weg.lagen[-1]
    # knapp vor StopVorne (2 bis 6 mm): nach 1 cm Zuruecksetzen noch im Saum,
    # aber weiter weg als beim Start
    vorn = [(0.432 + 0.002 * k, y, 0.0) for k in range(3) for y in (-0.10, 0.0, 0.10)]
    assert all(0.0 < fb.abstand_zum_polygon(x, y, FREIKOMMEN_HALTEBEREICH)
               <= fb.HALTEBEREICH_SAUM_M for x, y, _ in vorn)
    assert fb.haltebereich_vorschau_weg(vorn, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
                                        FREIKOMMEN_HALT_MEHR_ALS,
                                        saum_m=fb.HALTEBEREICH_SAUM_M) == pytest.approx(weg.laenge)
    # dieselben Punkte im Polygon: schon jetzt belegt, auch mit Saum 0
    drin = [(0.40, y, 0.0) for y in (-0.10, -0.05, 0.0, 0.05)]
    assert fb.haltebereich_vorschau_weg(drin, weg, weg.laenge, q, FREIKOMMEN_HALTEBEREICH,
                                        FREIKOMMEN_HALT_MEHR_ALS,
                                        saum_m=fb.HALTEBEREICH_SAUM_M) == 0.0


def test_vorschau_weg_saum_pruefung_der_werte():
    from robot_navigation.cmd_vel_mission_gate import (
        FREIKOMMEN_HALT_MEHR_ALS, FREIKOMMEN_HALTEBEREICH)
    weg = _drehweg_30()
    for saum in (-0.01, math.nan, math.inf, True):
        with pytest.raises(ValueError):
            fb.haltebereich_vorschau_weg([], weg, weg.laenge, weg.lagen[-1],
                                         FREIKOMMEN_HALTEBEREICH, FREIKOMMEN_HALT_MEHR_ALS,
                                         saum_m=saum)
    assert 0.0 < fb.HALTEBEREICH_SAUM_M <= 0.03

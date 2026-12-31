"""Fahrtor: Rueckfahrt im Paket Annaeherung (KONZEPT 10.44, Schutzbereich).

Parameter freikommen_annaeherung (Vorgabe false, nur mit allow_freikommen).
Gegenueber test_freikommen_tor.py aendert sich:

- Flaechenregel statt Kette: zurueck nur dorthin, wo das Gehaeuse eben beim
  Vorwaertsfahren war, auch wenn Amadeus dabei etwas gelenkt hat; hoechstens
  0,24 m und 0,0196 m/s. Das Gehaeuse kommt auch mit einem rutschenden Rad
  hoechstens 2 cm aus dieser Flaeche.
- Vor der Kontur gibt es keinen Haltebereich; gesperrt ist nur mit mehr als
  drei Laserpunkten im Gehaeuse selbst.
- Vorwaerts und drehen nur, solange der Kollisionsmonitor frisch meldet, dass er
  mit der vollen Kontur rechnet (sie kommt vom Knoten monitor_kontur).
"""
import math
import random
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Point32, PolygonStamped, Twist

from test_freikommen_tor import (  # noqa: I100
    EPOCHE_2, FREIKOMMEN_MODE, GLAETTER, GLAETTER_UNGUENSTIG, IDLE, LASER_TF, MAST, ROOM,
    STRAHLEN, TAKT, Fahrwerk, Welt, ausschwenken_m, is_zero, laser_scan, make_gate, twist,
    uhr)
from robot_navigation import cmd_vel_mission_gate as tor_modul
from robot_navigation import freikommen_gleichlauf as gl
from robot_navigation import freikommen_spur as fs
from robot_navigation.monitor_kontur import VOLL_PUNKTE
from robot_navigation.rueckfahr_kontur import STANDARD_PUNKTE

assert uhr                                      # Vorrichtung aus test_freikommen_tor
ART = gl.ART_FLAECHE
RUECK = -ART.tempo_mps


def kontur(werte=VOLL_PUNKTE, rahmen='base_link'):
    message = PolygonStamped()
    message.header.frame_id = rahmen
    message.polygon.points = [Point32(x=float(x), y=float(y), z=0.0)
                              for x, y in zip(werte[0::2], werte[1::2])]
    return message


class WeltA(Welt):
    """Dazu, was der Kollisionsmonitor von sich meldet: Er rechnet mit der Kontur des Knotens
    monitor_kontur, voll, bei gerader Rueckfahrt mit der Rueckfahrkontur."""

    def __init__(self, *args):
        super().__init__(*args)
        self.kontur = 'wie der Knoten'          # sonst eine feste Nachricht oder None

    def takt(self, n=1, dt=TAKT):
        for _ in range(n):
            if self.kontur == 'wie der Knoten':
                zurueck = self.output and self.output[-1].linear.x <= -0.004
                self.gate._on_monitor_kontur(
                    kontur(STANDARD_PUNKTE if zurueck else VOLL_PUNKTE))
            elif self.kontur is not None:
                self.gate._on_monitor_kontur(self.kontur)
            super().takt(1, dt)
        return self


def bereit(uhr, bahn=((0.05, 0.0, 0.40),), **kwargs):
    """Tor mit beiden Schaltern; Raumfahrt, Amadeus ist die Bahn gefahren (Tempo,
    Drehrate, Strecke) und steht."""
    gate, output, log, stand = make_gate(uhr, **kwargs)
    gate._freikommen_annaeherung = True
    gate._base_frame = 'base_link'
    welt = WeltA(uhr, gate, output)
    welt.takt(4)
    for v, w, strecke in bahn:
        welt.fk, welt.nav = None, (v, w)
        welt.takt(int(round(strecke / v / TAKT)))
    welt.halt()
    return gate, welt, log, stand


def scan_mit(punkte):
    """Gesunder Scan, dazu Punkte (x, y) in base_link."""
    ranges = [math.nan if i in MAST else 3.0 for i in range(STRAHLEN)]
    (lx, ly, _z), _q = LASER_TF
    for x, y in punkte:
        winkel = math.atan2(y - ly, x - lx) - math.pi / 2       # Laser um 90 Grad gedreht
        ranges[round(winkel / (2 * math.pi / STRAHLEN)) % STRAHLEN] = math.hypot(x - lx, y - ly)
    return laser_scan(ranges)


# ---------------------------------------------------------------------------
# Grenzen und Startpruefung
# ---------------------------------------------------------------------------

def test_startpruefung():
    pruefe = tor_modul.freikommen_annaeherung_checked
    assert pruefe(False, False, False) is False and pruefe(False, True, True) is False
    assert pruefe(True, True, False) is True
    for wert, frei, gebogen, fehler in (
            ('true', True, False, 'true oder false'), (1, True, False, 'true oder false'),
            (True, False, False, 'allow_freikommen:=true'),
            (True, True, True, 'allow_freikommen_gebogen:=false')):
        with pytest.raises(ValueError, match=fehler):
            pruefe(wert, frei, gebogen)


def test_grenzen_bleiben_zusammen_im_rand_von_2_cm():
    """Geplanter Rand, Abbruch der Eckenpruefung und Querweg der Bugecke im Anhalteweg."""
    quer = gl.QUER_HEBEL_BUG * gl.anhalteweg_m(ART.tempo_mps)
    assert ART.rand_m + ART.ecke_m + quer == pytest.approx(fs.RAND_M)
    assert 0.008 <= ART.rand_m < 0.009 and ART.ecke_m == 0.006
    assert ART.flaeche is True and gl.ART_SPUR.flaeche is False
    # langsamer als die Rueckfahrt nach der Kettenregel, 30 Motor-U/min
    assert ART.tempo_mps == 0.0196 < gl.ART_SPUR.tempo_mps == tor_modul.FREIKOMMEN_MAX_RUECK_MPS
    assert 0.0196 * 60 * 10 / (2 * math.pi * 0.0624) == pytest.approx(30.0, abs=0.01)
    # kurz genug fuer die Zeit des Baums (time_allowance 18 s)
    assert tor_modul.freikommen_frist_s(ART.max_m, ART.tempo_mps) < 18.0
    assert (ART.min_m, ART.max_m, ART.anhalteweg_m) == (0.08, 0.24, 0.01)
    assert gl.anhalteweg_m(ART.tempo_mps) < ART.anhalteweg_m
    # die Kettenregel unveraendert
    alt = gl.ART_SPUR
    assert (alt.ecke_m, alt.min_m, alt.max_m, alt.anhalteweg_m, alt.gelungen_ab_m) == (
        gl.ECKE_MAX_M, fs.ZUL_MIN_M, fs.RUECK_MAX_M, fs.ANHALTEWEG_M, fs.RUECK_MIN_M)


# ---------------------------------------------------------------------------
# Rueckfahrt
# ---------------------------------------------------------------------------

def test_rueckfahrt_nach_gerader_anfahrt(uhr):
    gate, welt, log, _ = bereit(uhr)
    x0 = welt.x
    gesendet = welt.zurueck(25.0, tempo=RUECK)
    assert gate._freikommen_count == 1 and gate._freikommen_block == 'weg'
    assert x0 - welt.x == pytest.approx(ART.max_m - 2 * ART.anhalteweg_m, abs=0.005)
    assert min(m.linear.x for m in gesendet) == pytest.approx(RUECK)
    assert all(m.angular.z == 0.0 for m in gesendet)
    assert any('hoechstens 0.24 m' in zeile for zeile in log)


# Anfahrt an eine enge Tuer: vom Parkpunkt mit einem kleinen Schlenker auf die
# Mittellinie (Tempo 0,05 m/s, bis 6 Grad), dann gerade
SCHLENKER = ((0.05, 0.05, 0.08), (0.05, -0.05, 0.10), (0.05, 0.0, 0.15))


def test_nach_kleinem_schlenker_erlaubt_nur_die_flaechenregel(uhr):
    gate, welt, _, _ = bereit(uhr, SCHLENKER)
    assert abs(math.degrees(welt.yaw)) < 3.0
    alt = gl.ART_SPUR.rueckweg(gate._freikommen_spur, welt.x, welt.y, welt.yaw, uhr.now)
    assert alt[:2] == (0.0, fs.GRUND_SPUR_ZU_KURZ)
    vorwaerts = list(welt.lagen)
    x0, y0 = welt.x, welt.y
    welt.zurueck(25.0, tempo=RUECK)
    weg = math.hypot(welt.x - x0, welt.y - y0)
    assert gate._freikommen_count == 1 and gate._freikommen_block == 'weg'
    assert ART.min_m - 0.025 <= weg <= ART.max_m
    assert ausschwenken_m(vorwaerts, welt.lagen) <= ART.rand_m + 0.001


def test_nach_bogen_kurz_nach_starkem_bogen_oder_wende_nichts(uhr):
    # Bogen mit 0,5 m Halbmesser: Nach 14 cm gerade zurueck laege die Achse 2 cm neben
    # der eigenen Spur
    gate, welt, _, _ = bereit(uhr, ((0.05, 0.10, 0.35),))
    x0, y0 = welt.x, welt.y
    vorwaerts = list(welt.lagen)
    welt.zurueck(25.0, tempo=RUECK)
    assert gate._freikommen_count == 1 and gate._freikommen_allowed_m == pytest.approx(0.14)
    assert 0.10 <= math.hypot(welt.x - x0, welt.y - y0) <= 0.14
    assert ausschwenken_m(vorwaerts, welt.lagen) <= ART.rand_m + 0.001
    # starker Bogen vor dem Halt: nichts
    gate, welt, _, _ = bereit(uhr, ((0.05, 0.0, 0.30), (0.05, 0.30, 0.10)))
    welt.zurueck(3.0, tempo=RUECK)
    assert gate._freikommen_count == 0
    assert gate._freikommen_block == fs.GRUND_SPUR_ZU_KURZ
    # gewendet: hinter ihm liegt, wo er noch nie war
    gate, welt, _, _ = bereit(uhr)
    welt.drehen(180).halt()
    welt.zurueck(3.0, tempo=RUECK)
    assert gate._freikommen_count == 0


def test_etwas_schneller_als_das_tempo_der_flaechenregel_ist_ungueltig(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.fk_roh = True
    welt.zurueck(1.0, tempo=-0.0200)
    assert gate._freikommen_block == 'befehl_ungueltig' and gate._freikommen_count == 0
    gate._on_freikommen_command(twist(-0.0196))
    assert gate._freikommen_command_time is not None


@pytest.mark.parametrize('daneben, bricht_ab', [(0.005, False), (0.007, True)])
def test_eine_ecke_mehr_als_6_mm_daneben_beendet_die_rueckfahrt(uhr, daneben, bricht_ab):
    gate, welt, _, _ = bereit(uhr)
    welt.nav, welt.fk = None, RUECK
    welt.takt(10)
    assert gate._freikommen_active
    welt.y += daneben
    welt.takt()
    assert gate._freikommen_active is not bricht_ab
    if bricht_ab:
        assert gate._freikommen_block == fs.GRUND_ECKE and is_zero(welt.gesendet[-1])


def test_zweite_rueckfahrt_nur_ueber_neue_vorwaertsfahrt(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.zurueck(25.0, tempo=RUECK)
    welt.halt()
    welt.zurueck(2.0, tempo=RUECK)
    assert gate._freikommen_count == 1 and gate._freikommen_block == fs.GRUND_KEINE_SPUR


# ---------------------------------------------------------------------------
# Haltebereich
# ---------------------------------------------------------------------------

def test_punkte_vor_der_kontur_und_im_polster_sperren_nicht(uhr):
    """Die Klemmen von K-6w: 28 bis 36 Punkte dicht vor dem Bug, einige im Polster."""
    vorn = [(0.325 + 0.003 * (k % 30), 0.20 - 0.004 * k) for k in range(40)]
    seite = [(0.31 - 0.01 * k, 0.24) for k in range(20)]
    gate, welt, _, _ = bereit(uhr)
    welt.scan = scan_mit(vorn + seite)
    welt.takt(2)
    assert gate._freikommen_halt_points == 0
    welt.zurueck(25.0, tempo=RUECK)
    assert gate._freikommen_count == 1 and gate._freikommen_block == 'weg'


@pytest.mark.parametrize('anzahl, sperrt', [(3, False), (4, True)])
def test_mehr_als_drei_punkte_im_gehaeuse_sperren(uhr, anzahl, sperrt):
    gate, welt, _, _ = bereit(uhr)
    welt.scan = scan_mit([(0.305, 0.02 * k) for k in range(anzahl)])
    welt.takt(2)
    assert gate._freikommen_halt_points == anzahl
    welt.zurueck(2.0, tempo=RUECK)
    assert (gate._freikommen_count == 0) is sperrt
    if sperrt:
        assert gate._freikommen_block == 'haltebereich_belegt'


def test_gehaeuse_aus_den_massen_der_spurregel():
    assert set(tor_modul.FREIKOMMEN_KOERPER) == {
        (0.31, 0.23), (0.31, -0.23), (-0.11, 0.23), (-0.11, -0.23)}


# ---------------------------------------------------------------------------
# Kontur des Kollisionsmonitors
# ---------------------------------------------------------------------------

def faehrt(welt):
    welt.nav = (0.05, 0.0)
    welt.takt(3)
    return not is_zero(welt.gesendet[-1])


def test_vorwaerts_nur_mit_frischer_voller_kontur(uhr):
    gate, welt, log, _ = bereit(uhr)
    assert faehrt(welt)
    # der Knoten schweigt: nach 0,5 s zu, mit Hinweis
    welt.kontur = None
    welt.takt(9)
    assert not is_zero(welt.gesendet[-1])
    welt.takt(3)
    assert is_zero(welt.gesendet[-1]) and gate._mode == 'blocked'
    assert not any('Kollisionsmonitor' in str(zeile) for zeile in log)
    welt.takt(200)
    assert sum('Kollisionsmonitor' in str(zeile) for zeile in log) == 2   # hoechstens alle 5 s
    # wieder da: es geht weiter
    welt.kontur = 'wie der Knoten'
    assert faehrt(welt)
    # die Kontur der Rueckfahrt, eine andere, ein anderer Rahmen, keine Kontur: zu
    kleiner = list(VOLL_PUNKTE)
    kleiner[0] -= 0.01
    for falsch in (kontur(STANDARD_PUNKTE), kontur(kleiner), kontur(rahmen='odom'),
                   kontur(VOLL_PUNKTE[:6]), PolygonStamped(), SimpleNamespace()):
        welt.kontur = falsch
        assert not faehrt(welt)
    welt.kontur = kontur(rahmen='/base_link')
    assert faehrt(welt)


def test_auch_umsehen_nur_mit_voller_kontur(uhr):
    gate, output, _log, _stand = make_gate(uhr, look_around=True)
    gate._freikommen_annaeherung = True
    gate._base_frame = 'base_link'
    welt = WeltA(uhr, gate, output)
    welt.takt(4)
    welt.vorwaerts(0.5).halt(1.5)
    welt.status, welt.ready, welt.window, welt.look = IDLE, False, 1, 0.15
    welt.takt(20)
    assert gate._mode == tor_modul.LOOK_AROUND_MODE and not is_zero(welt.gesendet[-1])
    welt.kontur = kontur(STANDARD_PUNKTE)
    welt.takt(2)
    assert is_zero(welt.gesendet[-1]) and gate._mode == 'blocked'


def test_auch_die_suche_nur_mit_voller_kontur(uhr, monkeypatch):
    gate, welt, _, _ = bereit(uhr)
    monkeypatch.setattr(gate, '_search_authorized', lambda _now: True)
    monkeypatch.setattr(gate, '_near_quality_authorized', lambda _now: True, raising=False)
    gate._search_command = twist(0.0, 0.2)
    welt.takt(2)
    assert gate._mode == 'localization_search' and not is_zero(welt.gesendet[-1])
    welt.kontur = kontur(STANDARD_PUNKTE)
    welt.takt(2)
    assert is_zero(welt.gesendet[-1]) and gate._mode == 'blocked'


def test_die_rueckfahrt_selbst_braucht_die_volle_kontur_nicht(uhr):
    gate, welt, _, _ = bereit(uhr)
    welt.kontur = None
    welt.takt(20)
    welt.zurueck(25.0, tempo=RUECK)
    assert gate._freikommen_count == 1 and gate._freikommen_block == 'weg'
    # danach vorwaerts erst wieder mit voller Kontur
    assert not faehrt(welt)
    welt.kontur = 'wie der Knoten'
    assert faehrt(welt)


def test_ohne_den_schalter_ist_die_kontur_egal(uhr):
    gate, output, _, _ = make_gate(uhr)
    welt = Welt(uhr, gate, output)
    welt.takt(4)
    assert faehrt(welt)
    assert gate._freikommen_art() is gl.ART_SPUR


# ---------------------------------------------------------------------------
# Kinematik: das Gehaeuse bleibt im Rand von 2 cm
# ---------------------------------------------------------------------------

def _zufallsbahn(wuerfel):
    """Anfahrt wie vor einer engen Tuer: bis 0,45 m mit kleinen Drehungen."""
    bahn, gier = [], 0.0
    for _ in range(wuerfel.randint(2, 5)):
        w = wuerfel.uniform(-0.05, 0.05)
        strecke = wuerfel.uniform(0.04, 0.12)
        if abs(gier + w * strecke / 0.05) > 0.12:
            w = -w
        gier += w * strecke / 0.05
        bahn.append((0.05, w, strecke))
    return tuple(bahn) + ((0.05, 0.0, wuerfel.uniform(0.02, 0.12)),)


@pytest.mark.parametrize('fall', range(24))
def test_kinematik_gehaeuse_bleibt_im_rand(uhr, fall):
    """Zufaellige Anfahrten; in der Rueckfahrt laeuft alles gut, laeuft ein Rad spaet an,
    bleibt stehen oder rutscht (die Radsensoren melden dann Gleichlauf): Nie kommt das
    Gehaeuse weiter als 2 cm aus der Flaeche, die es eben ueberstrichen hat, und nie laeuft
    eine Ecke schneller als 0,05 m/s."""
    wuerfel = random.Random(1000 + fall)
    for _ in range(40):
        gate, welt, _, _ = bereit(uhr, _zufallsbahn(wuerfel))
        if ART.rueckweg(gate._freikommen_spur, welt.x, welt.y, welt.yaw, uhr.now)[0] > 0.0:
            break
    else:
        pytest.fail('keine Anfahrt mit Rueckweg gefunden')
    vorwaerts = list(welt.lagen)
    art, seite = ('gut', 'spaet', 'steht', 'rutscht')[fall % 4], wuerfel.randint(0, 1)
    spaet, haengt = [0.0, 0.0], [None, None]
    if art == 'spaet':
        spaet[seite] = wuerfel.uniform(0.3, 2.4)
    elif art != 'gut':
        haengt[seite] = wuerfel.uniform(1.5, 5.0)
    welt.fahrwerk = Fahrwerk(welt, anlauf_verzug_s=tuple(spaet), haengt_ab_s=tuple(haengt),
                             glaetter=wuerfel.choice((GLAETTER, GLAETTER_UNGUENSTIG)),
                             rutscht=art == 'rutscht')
    welt.zurueck(25.0, tempo=RUECK)
    assert gate._freikommen_count == 1
    hinaus = ausschwenken_m(vorwaerts, welt.fahrwerk.lagen[::5])
    assert hinaus <= fs.RAND_M, (art, hinaus, gate._freikommen_block)
    assert welt.fahrwerk.eckentempo_max <= gl.TEMPO_MAX_MPS
    if art == 'gut':
        assert gate._freikommen_block == 'weg'
        assert hinaus <= ART.rand_m + 0.003
    if art in ('steht', 'rutscht'):
        assert gate._freikommen_block in ('gleichlauf', 'tempo', 'ecke', 'weg')


def test_verwerfgruende_gelten_auch_hier(uhr):
    """Stichprobe: neue Kennung der Stetigkeit und NOT-AUS leeren die Spur."""
    for stoeren in (lambda w: setattr(w, 'epoch', EPOCHE_2),
                    lambda w: setattr(w, 'estop', True)):
        gate, welt, _, _ = bereit(uhr)
        stoeren(welt)
        welt.takt(3)
        welt.estop = False
        welt.takt(3)
        welt.zurueck(2.0, tempo=RUECK)
        assert gate._freikommen_count == 0
        assert gate._freikommen_block == fs.GRUND_KEINE_SPUR
    assert ROOM['phase'] == 'fahre_zum_raum' and FREIKOMMEN_MODE == 'freikommen'
    assert isinstance(Twist(), Twist)

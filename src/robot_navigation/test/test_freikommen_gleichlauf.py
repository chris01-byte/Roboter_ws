"""Anlauf und Gleichlauf beim geraden Freikommen (freikommen_gleichlauf.py, ohne ROS).

KONZEPT 10.19 (Befund) und 10.20 (b). Gespielt wird mit 20 Hz: je Takt ein
Befehl (Sollwert beider Raeder) und eine Messung der Raeder. Geprueft:
Anlauf hoechstens 0,010 m/s, bis beide Raeder 0,2 s folgen; Folgen im Band
0,5x bis 1,5x Sollwert + 0,003 m/s bei gleichem Vorzeichen; ein nicht
bestaetigtes Rad, das nicht folgt, hoechstens 0,006 m/s; Ende gleichlauf
nach mehr als 0,1 s ohne Folgen eines bestaetigten Rads; Ende tempo nach
mehr als 0,1 s ueber 0,050 m/s (schnellste Ecke); Richtungswechsel startet
neuen Anlauf. Alle Werte sind erfunden.
"""

import math
from pathlib import Path
import sys

import pytest
import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO = PACKAGE_ROOT.parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_navigation import freikommen_gleichlauf as gl  # noqa: E402
from robot_navigation import freikommen_spur as fs  # noqa: E402
from robot_navigation.freikommen_gleichlauf import (  # noqa: E402
    ANLAUF_FRIST_S, ANLAUF_MAX_MPS, BESTAETIGUNG_S, GLEICHLAUF_FRIST_S,
    GRUND_ANLAUF, GRUND_GLEICHLAUF, GRUND_TEMPO, KNOTEN_ANLAUF_MPS,
    KNOTEN_RAMPE_MPS2, SPURWEITE_M, TEMPO_FRIST_S, TEMPO_MAX_MPS,
    UNBESTAETIGT_MAX_MPS, Gleichlauf, eckentempo, knoten_tempo_mps, rad_tempi)

T0 = 500.0
TAKT = 0.05
ANLAUF = -KNOTEN_ANLAUF_MPS


def _yaml(pfad):
    daten = yaml.safe_load(pfad.read_text(encoding='utf-8'))
    return next(iter(daten.values()))['ros__parameters']


# ---------------------------------------------------------------------------
# Vertraege
# ---------------------------------------------------------------------------
def test_spurweite_wie_antrieb_und_encoderleser():
    basis = _yaml(REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
    leser = _yaml(REPO / 'src' / 'base_hardware' / 'config' / 'encoder_shadow.yaml')
    assert basis['wheel_separation_m'] == SPURWEITE_M
    assert leser['wheel_separation_m'] == SPURWEITE_M


def test_kontur_wie_footprint_ohne_polster():
    p = yaml.safe_load((PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml')
                       .read_text(encoding='utf-8'))
    lokal = p['local_costmap']['local_costmap']['ros__parameters']
    roh = yaml.safe_load(lokal['footprint'])
    assert sorted(tuple(e) for e in roh) == sorted(gl.KONTUR)
    assert gl.KONTUR[0] == (-fs.HECK_M, fs.HALBE_BREITE_M)


def test_grenzen_zueinander():
    """Tempo ist die bestaetigte Grenze; der Anlauf liegt weit darunter, der
    Knoten im Anlauf auch nach der Rundung des Antriebs darunter; die Rampe
    des Knotens ist flacher als die des Glaetters."""
    assert TEMPO_MAX_MPS == 0.050
    assert TEMPO_FRIST_S == GLEICHLAUF_FRIST_S == 0.1
    assert BESTAETIGUNG_S == 0.2
    assert UNBESTAETIGT_MAX_MPS < KNOTEN_ANLAUF_MPS < ANLAUF_MAX_MPS < TEMPO_MAX_MPS
    basis = _yaml(REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
    upm = round(KNOTEN_ANLAUF_MPS / (2 * math.pi * basis['wheel_radius_m'])
                * 60 * basis['gear_ratio'])
    gerundet = upm / basis['gear_ratio'] / 60 * 2 * math.pi * basis['wheel_radius_m']
    assert 0.5 * KNOTEN_ANLAUF_MPS <= gerundet <= ANLAUF_MAX_MPS
    p = yaml.safe_load((PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml')
                       .read_text(encoding='utf-8'))
    assert KNOTEN_RAMPE_MPS2 < p['velocity_smoother']['ros__parameters']['max_accel'][0]
    from robot_navigation import cmd_vel_mission_gate as tor
    assert ANLAUF_FRIST_S == tor.FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S
    assert gl.GRUENDE == (GRUND_ANLAUF, GRUND_GLEICHLAUF, GRUND_TEMPO)


def _motor_gerundet(tempo):
    """Tempo nach der Rundung auf ganze Motor-U/min (base_hardware)."""
    basis = _yaml(REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
    stufe = 2 * math.pi * basis['wheel_radius_m'] / basis['gear_ratio'] / 60
    return round(tempo / stufe) * stufe, stufe


def test_hoechsttempo_auch_mit_stehendem_rad():
    """Gegenpruefung F0 (Befund 2): Steht ein Rad, dreht Amadeus um dieses
    Rad, die schnellste Ecke laeuft 1,362-mal so schnell wie das laufende.
    Mit FAHRT_MAX_MPS bleibt sie auch dann bei 0,050 m/s oder darunter, nach
    der Rundung des Antriebs auf beiden Seiten; schneller als noetig langsam
    ist das Tempo nicht (eine Motorstufe mehr bleibt unter der Grenze, die
    naechste 0,001 m/s nicht)."""
    hebel = math.hypot(fs.BUG_M, fs.HALBE_BREITE_M + SPURWEITE_M / 2) / SPURWEITE_M
    assert gl.HEBEL_STEHENDES_RAD == pytest.approx(hebel)
    assert gl.HEBEL_STEHENDES_RAD == pytest.approx(1.362, abs=5e-4)
    assert gl.FAHRT_MAX_MPS == 0.036
    gerundet, stufe = _motor_gerundet(gl.FAHRT_MAX_MPS)
    for tempo in (gl.FAHRT_MAX_MPS, gerundet):
        for links, rechts in ((-tempo, 0.0), (0.0, -tempo), (-tempo, -tempo)):
            assert eckentempo(links, rechts) <= TEMPO_MAX_MPS, (links, rechts)
    assert gl.HEBEL_STEHENDES_RAD * (gl.FAHRT_MAX_MPS + 0.001) > TEMPO_MAX_MPS
    # Gegenprobe: das fruehere Tempo 0,049 haette die Grenze verletzt
    assert eckentempo(-0.049, 0.0) > TEMPO_MAX_MPS
    assert stufe < 0.001
    # kein Rad zwischen 0 und FAHRT_MAX_MPS (gleiche Richtung) macht eine
    # Ecke schneller: das Maximum liegt an einer Ecke des Quadrats
    for k in range(11):
        for j in range(11):
            assert eckentempo(-gl.FAHRT_MAX_MPS * k / 10,
                              -gl.FAHRT_MAX_MPS * j / 10) <= TEMPO_MAX_MPS + 1e-12


def test_anhaltemodell_wie_gebogenes_paket():
    """Latenz, Bremszeit und Rampe wie freikommen_weg (Entwurf 2.2); die
    Bremszeit ist die des Antriebs in der Raumfahrt."""
    from robot_navigation import freikommen_weg as fw
    assert gl.ANHALTE_LATENZ_S == pytest.approx(fw.T_LAT_S)
    assert gl.ANHALTE_BREMS_S == fw.T_BREMS_S == 0.10
    assert gl.ANHALTE_RAMPE_MPS2 == fw.A_V
    p = yaml.safe_load((PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml')
                       .read_text(encoding='utf-8'))
    glaetter = p['velocity_smoother']['ros__parameters']
    assert gl.ANHALTE_RAMPE_MPS2 == min(glaetter['max_accel'][0], -glaetter['max_decel'][0])
    basis = (REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_basis.launch.py'
             ).read_text(encoding='utf-8')
    assert 'BREMSEN_MS = 100' in basis
    v = gl.FAHRT_MAX_MPS
    assert gl.anhalteweg_m(v) == pytest.approx(
        v * (0.13 + 1 / 30 + 0.05 + 0.05) + v * v / 0.24)
    assert gl.anhalteweg_m(-v) == gl.anhalteweg_m(v)
    assert gl.anhalteweg_m(0.0) == 0.0
    assert gl.anhalteweg_m(0.05) > gl.anhalteweg_m(v)
    with pytest.raises(ValueError):
        gl.anhalteweg_m(math.nan)


def test_eckengrenze_aus_rand_und_anhalteweg():
    """Gegenpruefung F0 (Befund 1): Eckengrenze plus Querweg der Bugecke im
    Anhalteweg ist genau der Rand von 2 cm; 8,0 mm, ueber dem Rauschen der
    Lage (0,2 Grad Gier schwenken die Bugecke um 1,1 mm). Mit 0,049 m/s
    blieben nach derselben Rechnung kaum 2 mm."""
    assert gl.QUER_HEBEL_BUG == pytest.approx(fs.BUG_M / SPURWEITE_M)
    assert (gl.ECKE_MAX_M + gl.QUER_HEBEL_BUG * gl.anhalteweg_m(gl.FAHRT_MAX_MPS)
            == pytest.approx(fs.RAND_M))
    assert gl.ECKE_MAX_M == pytest.approx(0.0080, abs=2e-4)
    assert gl.ECKE_MAX_M > 3 * fs.BUG_M * math.radians(0.2)
    assert fs.RAND_M - gl.QUER_HEBEL_BUG * gl.anhalteweg_m(0.049) < 0.002


# ---------------------------------------------------------------------------
# Reine Rechnungen
# ---------------------------------------------------------------------------
def test_rad_tempi_wie_base_hardware():
    links, rechts = rad_tempi(-0.049, 0.0)
    assert links == rechts == -0.049
    links, rechts = rad_tempi(0.0, 0.2)
    assert links == pytest.approx(-0.2 * SPURWEITE_M / 2)
    assert rechts == pytest.approx(0.2 * SPURWEITE_M / 2)
    # zurueck: w = (r - l) / b, v = (l + r) / 2
    links, rechts = rad_tempi(-0.03, 0.05)
    assert (links + rechts) / 2 == pytest.approx(-0.03)
    assert (rechts - links) / SPURWEITE_M == pytest.approx(0.05)
    for falsch in (math.nan, math.inf, True, None, 'x'):
        with pytest.raises(ValueError):
            rad_tempi(falsch, 0.0)


def test_eckentempo_gerade_und_um_ein_stehendes_rad():
    assert eckentempo(-0.049, -0.049) == pytest.approx(0.049)
    assert eckentempo(0.0, 0.0) == 0.0
    # um das stehende rechte Rad: schnellste Ecke vorn links, 0,524 m vom Rad
    w = 0.049 / SPURWEITE_M
    hebel = math.hypot(fs.BUG_M, fs.HALBE_BREITE_M + SPURWEITE_M / 2)
    assert eckentempo(-0.049, 0.0) == pytest.approx(w * hebel)
    assert eckentempo(-0.049, 0.0) == pytest.approx(0.0667, abs=5e-4)
    # Drehen auf der Stelle: Bugecke
    assert eckentempo(-0.01, 0.01) == pytest.approx(
        0.02 / SPURWEITE_M * math.hypot(fs.BUG_M, fs.HALBE_BREITE_M))
    with pytest.raises(ValueError):
        eckentempo(math.nan, 0.0)


def test_knoten_tempo_anlauf_dann_rampe():
    assert knoten_tempo_mps(0.049, None) == KNOTEN_ANLAUF_MPS
    assert knoten_tempo_mps(-0.049, None) == KNOTEN_ANLAUF_MPS
    assert knoten_tempo_mps(0.049, 0.0) == KNOTEN_ANLAUF_MPS
    assert knoten_tempo_mps(0.049, 0.5) == pytest.approx(
        KNOTEN_ANLAUF_MPS + 0.5 * KNOTEN_RAMPE_MPS2)
    assert knoten_tempo_mps(0.049, 10.0) == 0.049
    assert knoten_tempo_mps(0.005, None) == 0.005
    assert knoten_tempo_mps(0.049, -1.0) == KNOTEN_ANLAUF_MPS
    with pytest.raises(ValueError):
        knoten_tempo_mps(math.nan, None)


# ---------------------------------------------------------------------------
# Ablauf
# ---------------------------------------------------------------------------
class Spiel:
    """20-Hz-Takte: Befehl (Sollwert) und Messung je Takt."""

    def __init__(self, beginn=T0):
        self.t = beginn
        self.g = Gleichlauf(beginn)
        self.gruende = []

    def takt(self, soll, links, rechts=None, n=1):
        rechts = links if rechts is None else rechts
        soll_l, soll_r = (soll, soll) if not isinstance(soll, tuple) else soll
        for _ in range(n):
            grund = self.g.befehl(self.t, soll_l, soll_r)
            if not grund:
                grund = self.g.rad(self.t, links, rechts)
            self.gruende.append(grund)
            if grund:
                return grund
            self.t += TAKT
        return ''


def test_beide_folgen_gleichlauf_nach_0_2_s():
    s = Spiel()
    for k in range(4):
        assert s.takt(ANLAUF, ANLAUF) == ''
        assert not s.g.gleichlauf, k
    # fuenfte Messung: 0,2 s seit der ersten folgenden
    assert s.takt(ANLAUF, ANLAUF) == ''
    assert s.g.gleichlauf and s.g.bestaetigt == (True, True)
    # danach darf schneller befohlen werden
    assert s.takt(-0.049, -0.049, n=10) == ''


def test_verzoegertes_rad_kein_gleichlauf_kein_ende():
    s = Spiel()
    # links laeuft, rechts steht 1,0 s (unbestaetigt, 0 <= 0,006: zulaessig)
    assert s.takt(ANLAUF, ANLAUF, 0.0, n=20) == ''
    assert s.g.bestaetigt == (True, False) and not s.g.gleichlauf
    # rechts laeuft an und folgt 0,2 s
    assert s.takt(ANLAUF, ANLAUF, ANLAUF, n=4) == ''
    assert not s.g.gleichlauf
    assert s.takt(ANLAUF, ANLAUF, ANLAUF) == ''
    assert s.g.gleichlauf


def test_bestaetigung_braucht_ununterbrochenes_folgen():
    s = Spiel()
    assert s.takt(ANLAUF, ANLAUF, n=3) == ''
    assert s.takt(ANLAUF, ANLAUF, -0.001) == ''      # rechts kurz zu langsam
    assert s.takt(ANLAUF, ANLAUF, n=4) == ''
    assert s.g.bestaetigt == (True, False)           # rechts erst 0,15 s
    assert s.takt(ANLAUF, ANLAUF) == ''
    assert s.g.gleichlauf


@pytest.mark.parametrize('soll,grund', [
    (-ANLAUF_MAX_MPS, ''), (-ANLAUF_MAX_MPS - 0.0005, GRUND_ANLAUF),
    (-0.049, GRUND_ANLAUF)])
def test_anlauf_hoechstens_0_010(soll, grund):
    s = Spiel()
    assert s.takt(soll, 0.0) == grund
    assert s.g.grund == grund


def test_anlauf_auch_nach_einem_bestaetigten_rad():
    s = Spiel()
    assert s.takt(ANLAUF, ANLAUF, 0.0, n=6) == ''
    assert s.g.bestaetigt == (True, False)
    assert s.takt(-0.02, -0.02, 0.0) == GRUND_ANLAUF


def test_anlauf_als_gehaeusetempo_auch_bei_ungleichen_sollwerten():
    s = Spiel()
    # 0,004 / 0,012: Mitte 0,008, aber die schnellste Ecke liegt ueber 0,010
    assert eckentempo(-0.004, -0.012) > ANLAUF_MAX_MPS
    assert s.takt((-0.004, -0.012), 0.0) == GRUND_ANLAUF


@pytest.mark.parametrize('ist,grund', [
    (0.0, ''), (-0.003, ''), (0.005, ''), (-UNBESTAETIGT_MAX_MPS, ''),
    (0.007, GRUND_ANLAUF),          # falsche Richtung
    (-0.020, GRUND_ANLAUF),         # weit zu schnell (Band bis 0,015)
])
def test_unbestaetigtes_rad_hoechstens_0_006(ist, grund):
    s = Spiel()
    assert s.takt(ANLAUF, ANLAUF, ist) == grund


def test_folgendes_aber_noch_unbestaetigtes_rad_darf_dem_sollwert_folgen():
    s = Spiel()
    assert s.takt(ANLAUF, ANLAUF, -0.015) == ''      # oben im Band
    assert s.takt(ANLAUF, ANLAUF, -0.004) == ''      # unten im Band
    assert s.takt(ANLAUF, ANLAUF, -0.0155) == GRUND_ANLAUF


def test_anlauf_frist():
    s = Spiel()
    assert ANLAUF_FRIST_S == 3.0
    n = int(round(3.0 / TAKT))
    assert s.takt(ANLAUF, 0.0, n=n + 1) == ''        # bis genau 3,0 s
    assert s.takt(ANLAUF, 0.0) == GRUND_ANLAUF
    assert s.t - T0 > ANLAUF_FRIST_S


@pytest.mark.parametrize('seite', [0, 1])
def test_anlauf_frist_auch_mit_einem_bestaetigten_rad(seite):
    """Gegenpruefung F0 (Befund 3): Ein Rad laeuft und ist bestaetigt, das
    andere steht. Die Frist des Anlaufs gilt, bis BEIDE Raeder bestaetigt
    sind: Ende anlauf nach 3,0 s, nicht erst ueber die Ecke im Fahrtor."""
    s = Spiel()
    n = int(round(ANLAUF_FRIST_S / TAKT))
    raeder = [ANLAUF, ANLAUF]
    raeder[seite] = 0.0
    assert s.takt(ANLAUF, *raeder, n=n + 1) == ''     # bis genau 3,0 s
    bestaetigt = [True, True]
    bestaetigt[seite] = False
    assert s.g.bestaetigt == tuple(bestaetigt) and not s.g.gleichlauf
    assert s.takt(ANLAUF, *raeder) == GRUND_ANLAUF
    assert s.t - T0 > ANLAUF_FRIST_S


def test_bestaetigtes_rad_folgt_nicht_mehr_gleichlauf():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.049, -0.049, n=10)
    assert s.g.gleichlauf
    # rechts haengt: 0,05 und 0,10 s ohne Folgen sind erlaubt, dann Ende
    assert s.takt(-0.049, -0.049, 0.0) == ''
    assert s.takt(-0.049, -0.049, 0.0) == ''
    assert s.takt(-0.049, -0.049, 0.0) == ''
    assert s.takt(-0.049, -0.049, 0.0) == GRUND_GLEICHLAUF


def test_kurzes_aussetzen_unter_der_frist_kein_ende():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.049, -0.049, n=10)
    for _ in range(5):
        assert s.takt(-0.049, -0.049, -0.01, n=2) == ''   # 0,05 s nicht folgen
        assert s.takt(-0.049, -0.049) == ''
    assert s.g.gleichlauf


def test_gleichlauf_frist_auch_ohne_neue_messung():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.03, -0.03, n=10)
    t = s.t
    assert s.g.befehl(t, -0.03, -0.03) == ''
    assert s.g.rad(t, -0.03, 0.0) == ''
    assert s.g.pruefen(t + GLEICHLAUF_FRIST_S) == ''
    assert s.g.pruefen(t + GLEICHLAUF_FRIST_S + 0.01) == GRUND_GLEICHLAUF


def test_teilweise_haengendes_rad_ohne_tempo_gleichlauf():
    """Rechts faellt auf 0,3x: kein Tempo ueber 0,050, aber kein Folgen."""
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.03, -0.03, n=10)
    assert eckentempo(-0.03, -0.009) < TEMPO_MAX_MPS
    gruende = [s.takt(-0.03, -0.03, -0.009) for _ in range(4)]
    assert gruende == ['', '', '', GRUND_GLEICHLAUF]


def test_tempo_ueber_0_050_laenger_als_0_1_s():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.049, -0.049, n=10)
    # beide folgen (Band bis 0,0765), aber zu schnell
    gruende = [s.takt(-0.049, -0.055) for _ in range(4)]
    assert gruende == ['', '', '', GRUND_TEMPO]


def test_tempo_kurz_ueber_0_050_kein_ende_genau_0_050_kein_ende():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.049, -0.049, n=4)
    for _ in range(6):
        assert s.takt(-0.049, -0.052, n=2) == ''
        assert s.takt(-0.049, -0.049) == ''
    assert s.takt(-0.049, -TEMPO_MAX_MPS, n=20) == ''
    assert s.g.hoechstes_eckentempo == pytest.approx(0.052)


def test_tempo_auch_im_anlauf():
    s = Spiel()
    # ein gemessenes Rad faellt mit 0,06 m/s (nicht folgend, also anlauf)
    assert s.takt(ANLAUF, ANLAUF, -0.06) == GRUND_ANLAUF
    # Tempo allein: um das stehende Rad schnell, beide Sollwerte erfuellt
    g = Gleichlauf(T0)
    for k in range(5):
        g.befehl(T0 + k * TAKT, -0.008, -0.008)
        g.rad(T0 + k * TAKT, -0.008, -0.008)
    assert g.gleichlauf
    t = T0 + 5 * TAKT
    for k in range(3):
        g.befehl(t + k * TAKT, -0.049, -0.049)
        assert g.rad(t + k * TAKT, -0.06, -0.06) == '', k
    assert g.rad(t + 3 * TAKT, -0.06, -0.06) == GRUND_TEMPO


def test_tempo_auch_im_anlauf_ohne_sollwert():
    """Gegenpruefung F0 (Befund 4): Die Tempo-Regel gilt auch, solange noch
    nicht beide Raeder bestaetigt sind. Mit einem Sollwert ungleich null
    enden die Regeln anlauf und gleichlauf dort nie spaeter (ein Rad ueber
    0,050 m/s Eckentempo folgt im Band des Anlaufs nicht). Allein entscheidet
    das Tempo ohne Sollwert: im Auslauf (Befehl null) eines Anlaufs und vor
    dem ersten Befehl. Dort bewegt sich Amadeus nur von aussen (geschoben,
    rollt) oder die Raeder laufen nach."""
    # ein Rad bestaetigt, das andere steht noch; dann Auslauf mit null
    s = Spiel()
    assert s.takt(ANLAUF, ANLAUF, 0.0, n=6) == ''
    assert s.g.bestaetigt == (True, False)
    gruende = [s.takt(0.0, -0.06) for _ in range(4)]
    assert gruende == ['', '', '', GRUND_TEMPO]
    # vor dem ersten Befehl: kein Sollwert, keine Bestaetigung
    g = Gleichlauf(T0)
    gruende = [g.rad(T0 + k * TAKT, -0.06, -0.06) for k in range(4)]
    assert gruende == ['', '', '', GRUND_TEMPO]
    assert g.bestaetigt == (False, False)


def test_richtungswechsel_neuer_anlauf():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.03, -0.03, n=5)
    assert s.g.gleichlauf and s.g.anlaeufe == 1
    # rechts kehrt um (stehend gemessen): neuer Anlauf, beide unbestaetigt
    # (Drehen auf der Stelle: die Bugecke laeuft 0,008 m/s)
    assert eckentempo(-0.004, 0.004) <= ANLAUF_MAX_MPS
    assert s.takt((-0.004, 0.004), 0.0, 0.0) == ''
    assert s.g.anlaeufe == 2 and s.g.bestaetigt == (False, False)
    assert not s.g.gleichlauf
    assert s.takt((-0.02, 0.02), 0.0, 0.0) == GRUND_ANLAUF


def test_richtungswechsel_aus_der_fahrt_endet():
    """Laeuft das Rad nach dem Wechsel noch schneller als 0,006 in die alte
    Richtung, gilt es als nicht bestaetigtes Rad, das nicht folgt."""
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    assert s.takt((0.008, 0.008), -0.008) == GRUND_ANLAUF


def test_rampe_mit_verzug_der_raeder_kein_falsches_ende():
    """Knoten: Anlauf, dann Rampe bis 0,049; beide Raeder folgen mit 0,15 s
    Verzug (K-6j), eines noch 0,1 s spaeter: kein Ende."""
    t = T0
    g = Gleichlauf(t)
    befehle = []
    gleich_seit = None
    for k in range(200):
        t = T0 + k * TAKT
        ziel = -knoten_tempo_mps(0.049, None if gleich_seit is None else t - gleich_seit)
        befehle.append((t, ziel))
        assert g.befehl(t, ziel, ziel) == '', k

        def verzoegert(verzug):
            alt = [v for tt, v in befehle if tt <= t - verzug + 1e-9]
            return alt[-1] if alt else 0.0
        assert g.rad(t, verzoegert(0.15), verzoegert(0.25)) == '', k
        if g.gleichlauf and gleich_seit is None:
            gleich_seit = t
    assert gleich_seit is not None and g.grund == ''
    # ungleicher Verzug: kurz etwas Drehung, die Ecke bleibt unter der Grenze
    assert 0.049 <= g.hoechstes_eckentempo < TEMPO_MAX_MPS


def test_halt_ohne_sollwert_kein_ende():
    s = Spiel()
    s.takt(ANLAUF, ANLAUF, n=5)
    s.takt(-0.03, -0.03, n=5)
    # Befehl null (Auslauf): Raeder bremsen, das ist kein Fehler
    assert s.takt(0.0, -0.02, -0.01, n=10) == ''
    assert s.takt(0.0, 0.0, n=10) == ''


def test_ende_bleibt_und_unlesbares():
    s = Spiel()
    assert s.takt(-0.049, 0.0) == GRUND_ANLAUF
    assert s.g.rad(s.t + 1.0, 0.0, 0.0) == GRUND_ANLAUF
    assert s.g.befehl(s.t + 1.1, 0.0, 0.0) == GRUND_ANLAUF
    assert s.g.pruefen(s.t + 1.2) == GRUND_ANLAUF
    assert not s.g.gleichlauf
    g = Gleichlauf(T0)
    with pytest.raises(ValueError):
        g.rad(T0, math.nan, 0.0)
    with pytest.raises(ValueError):
        g.befehl(T0, -0.008, True)
    g.rad(T0 + 1.0, 0.0, 0.0)
    with pytest.raises(ValueError):
        g.rad(T0 + 0.5, 0.0, 0.0)
    with pytest.raises(ValueError):
        Gleichlauf(math.inf)


def test_ohne_befehl_keine_bestaetigung():
    g = Gleichlauf(T0)
    for k in range(10):
        assert g.rad(T0 + k * TAKT, -0.008, -0.008) == ''
    assert g.bestaetigt == (False, False)

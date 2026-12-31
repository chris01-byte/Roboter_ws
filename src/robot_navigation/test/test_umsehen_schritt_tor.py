"""Fahrtor: kurzer Schritt vorwaerts zur Standortsuche (KONZEPT 10.42).

Schalter allow_look_around_step (Vorgabe false, nur beim Start setzbar, nur
mit allow_look_around_unseen_rear). Ohne ihn gilt test_umsehen_tor.py
unveraendert. Mit ihm:

- Umsehen auch vor der ersten Freigabe und in einer wartenden Raumfahrt, nie
  in einer fahrenden;
- Fenster, in denen Amadeus gerade vorwaerts faehrt: bis 0,05 m/s, 0,35 m,
  10 Grad Schraeglage und 10 s, drei je Verlust, nur mit freiem Weg vor der
  Kontur, je Fenster nur eine Art Bewegung, nie rueckwaerts;
- alle anderen Sperren wie beim Drehen;
- hat ein Mensch angehalten (NOT-AUS, „Fahrt abbrechen“, Motoren stumm),
  ruht das Umsehen (auch ohne diesen Schalter) bis zum naechsten Auftrag;
  eine Freigabe der Lage hebt das nicht auf.
"""
import json
import math
from pathlib import Path
import re
import sys
import threading
from types import SimpleNamespace

import pytest
from std_msgs.msg import Bool, String, UInt32

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import localization_look_around as knoten  # noqa: E402
from robot_navigation import pose_settle, turn_area  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import (  # noqa: E402
    LOOK_AROUND_MODE, CmdVelMissionGate, look_around_authorized,
    look_around_kind, look_around_step_checked, look_around_step_values_valid,
    room_trip_waiting)
from robot_navigation.relocalization_policy import STEPS_REFILL_S  # noqa: E402
import test_umsehen_tor as T  # noqa: E402
from test_umsehen_tor import (  # noqa: E402,F401
    IDLE, RAUMFAHRT, ROOM, is_zero, laser_scan, make_gate, odom, twist, uhr)

VOR = 0.05
WARTET = dict(ROOM, phase='wartet')


def schritt_tor(uhr, *, command=None, **kwargs):  # noqa: F811
    """make_gate mit dem Schalter; angeboten ist ein Schritt vorwaerts."""
    gate, output, log = make_gate(uhr, **kwargs)
    gate._look_around_step = True
    gate._look_around_lane_clear_at = uhr.now
    gate._look_around_command = twist(VOR) if command is None else command
    return gate, output, log


def faehrt(gate, output):
    return (output and output[-1].linear.x == VOR
            and output[-1].angular.z == 0.0 and gate._mode == LOOK_AROUND_MODE)


def frisch(gate, *, status=IDLE, ready=False, scan=None, window=None):
    """Alle Eingaben ausser Odometrie und Befehl ueber die echten Callbacks."""
    gate._on_localization(Bool(data=ready))
    gate._on_status(String(data=json.dumps(status)))
    gate._on_estop(Bool(data=False))
    gate._on_look_around_window(UInt32(
        data=gate._look_around_window if window is None else window))
    gate._on_explore_scan(laser_scan() if scan is None else scan)


def fahre(gate, output, uhr, weg, *, schritt_s=0.05, gier=0.0,  # noqa: F811
          status=IDLE, scan=None, tempo=VOR):
    """Faehrt weg Meter vor (Gier waechst bis gier); gibt die Befehle zurueck."""
    gesendet, gefahren = [], 0.0
    x0, y0, yaw0 = gate._look_around_odom_pose
    while gefahren < weg - 1e-9:
        uhr.now += schritt_s
        start = len(output)
        frisch(gate, status=status, scan=scan)
        gate._on_search_command(twist(VOR))
        gate._publish()
        gesendet.extend(output[start:])
        if gate._mode != LOOK_AROUND_MODE:
            break
        gefahren = min(weg, gefahren + tempo * schritt_s)
        start = len(output)
        gate._on_odom(odom(x=x0 + gefahren * math.cos(yaw0),
                           y=y0 + gefahren * math.sin(yaw0),
                           yaw=yaw0 + gier * gefahren / weg, v=tempo))
        gesendet.extend(output[start:])
        if gate._look_around_active is None:
            break
    return gesendet


def steht(gate, uhr, sekunden, *, window=None, status=IDLE):  # noqa: F811
    ende = uhr.now + sekunden
    while uhr.now < ende - 1e-9:
        uhr.now += 0.1
        x, y, yaw = gate._look_around_odom_pose
        gate._on_odom(odom(x=x, y=y, yaw=yaw))
        frisch(gate, window=window, status=status)


# ---------------------------------------------------------------------------
# Reine Funktionen und Vertraege
# ---------------------------------------------------------------------------
def test_werte_nur_gerade_vorwaerts():
    for values in ((0.05,) + (0.0,) * 5, (0.01,) + (0.0,) * 5, (0.0,) * 6,
                   (0.05, 1e-10, 0.0, 0.0, 0.0, -1e-10)):
        assert look_around_step_values_valid(values), values
    for values in (
            (0.0501,) + (0.0,) * 5, (0.10,) + (0.0,) * 5,
            (-0.001,) + (0.0,) * 5, (-0.05,) + (0.0,) * 5,     # rueckwaerts
            (0.05, 0.0, 0.0, 0.0, 0.0, 0.01),                  # mit Drehung
            (0.05, 0.01, 0.0, 0.0, 0.0, 0.0),
            (0.05, 0.0, 0.01, 0.0, 0.0, 0.0),
            (0.05, 0.0, 0.0, 0.01, 0.0, 0.0),
            (0.05, 0.0, 0.0, 0.0, 0.01, 0.0),
            (math.nan,) + (0.0,) * 5, (math.inf,) + (0.0,) * 5,
            (0.05,) + (0.0,) * 4, (True,) + (0.0,) * 5):
        assert not look_around_step_values_valid(values), values


def test_art_eines_befehls():
    assert look_around_kind(twist(0.05)) == tor_modul.LOOK_AROUND_FORWARD
    assert look_around_kind(twist(angular_z=-0.1)) == tor_modul.LOOK_AROUND_TURN
    assert look_around_kind(twist()) is None


def test_wartende_raumfahrt():
    assert room_trip_waiting(WARTET)
    for status in (ROOM, IDLE, {}, None, 'wartet', dict(WARTET, state='failed'),
                   dict(WARTET, active_command=None),
                   dict(WARTET, active_command={'type': 'explore'}),
                   dict(WARTET, phase='WARTET')):
        assert not room_trip_waiting(status), status
    # Das Tor laesst in dieser Phase keinen Nav2-Befehl durch
    assert not tor_modul.room_motion_authorized(WARTET)


def test_phase_wie_missionsdienst_und_nachsetzen():
    quelle = (PACKAGE_ROOT.parents[1] / 'src' / 'mission_manager'
              / 'mission_manager' / 'weiterfahrt.py').read_text(encoding='utf-8')
    phase, = re.findall(r"^PHASE_WARTET = '(\w+)'", quelle, re.M)
    assert phase == tor_modul.ROOM_WAITING_PHASE == pose_settle.WAITING_PHASE


def test_grenzen_passen_zum_knoten():
    """Das Tor begrenzt unabhaengig, aber nie enger als der Knoten faehrt."""
    assert knoten.FORWARD_SPEED_MPS == tor_modul.LOOK_AROUND_BLIND_SPEED_MPS
    assert (knoten.STEP_LENGTH_M + 0.04
            < tor_modul.LOOK_AROUND_STEP_MAX_M == 0.35)
    assert (math.radians(knoten.FORWARD_MAX_YAW_DEG)
            < tor_modul.LOOK_AROUND_STEP_MAX_YAW_RAD == math.radians(10.0))
    assert knoten.MAX_FORWARD_STEPS == tor_modul.LOOK_AROUND_STEP_MAX_WINDOWS == 3
    assert (knoten.STEP_LENGTH_M / knoten.FORWARD_SPEED_MPS + 3.0
            < tor_modul.LOOK_AROUND_STEP_MAX_DURATION_S == 10.0)
    # Je Verlust hoechstens gut ein Meter vorwaerts
    assert (tor_modul.LOOK_AROUND_STEP_MAX_WINDOWS
            * tor_modul.LOOK_AROUND_STEP_MAX_M <= 1.05 + 1e-9)


def test_startpruefung_rein():
    assert look_around_step_checked(False, False) is False
    assert look_around_step_checked(False, True) is False
    assert look_around_step_checked(True, True) is True
    with pytest.raises(ValueError, match='allow_look_around_unseen_rear'):
        look_around_step_checked(True, False)
    for falsch in ('true', 1, None):
        with pytest.raises(ValueError, match='allow_look_around_step'):
            look_around_step_checked(falsch, True)


def test_reine_bedingung_wartende_fahrt_nur_mit_erlaubnis():
    for basis in (T._kwargs, T._laufend):
        assert not look_around_authorized(**basis(mission_status=WARTET))
        assert look_around_authorized(
            **basis(mission_status=WARTET, waiting_trip=True))
        assert not look_around_authorized(
            **basis(mission_status=ROOM, waiting_trip=True))
        assert not look_around_authorized(**basis(
            mission_status=dict(WARTET, cancel_pending=True), waiting_trip=True))
        for falsch in (1, 'ja', None):
            assert not look_around_authorized(
                **basis(mission_status=WARTET, waiting_trip=falsch))


# ---------------------------------------------------------------------------
# Tor
# ---------------------------------------------------------------------------
def test_alles_frei_faehrt_vor(uhr):  # noqa: F811
    gate, output, log = schritt_tor(uhr)
    gate._publish()
    assert faehrt(gate, output)
    assert gate._look_around_active == 1
    assert gate._look_around_steps_used == 1
    assert gate._look_around_windows_used == 0
    assert any('Schritt 1 von 3' in zeile for zeile in log)


def test_drehen_bleibt_wie_ohne_schalter(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr, command=twist(angular_z=T.DREHEN))
    gate._look_around_lane_clear_at = None            # vorn steht etwas
    gate._publish()
    assert T.dreht(gate, output)
    assert (gate._look_around_windows_used, gate._look_around_steps_used) == (1, 0)
    # Winkel, Weg und Dauer wie bisher
    befehle = T.drehe_fenster(gate, output, uhr, 130.0)
    assert is_zero(befehle[-1])
    assert 100.0 <= math.degrees(gate._look_around_total_turned) <= 101.0


def test_drehbereich_belegt_faehrt_trotzdem_vor_aber_dreht_nicht(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    gate._look_around_ring_clear_at = None
    gate._publish()
    assert faehrt(gate, output)
    gate, output, _ = schritt_tor(uhr, command=twist(angular_z=T.DREHEN))
    gate._look_around_ring_clear_at = None
    gate._publish()
    assert T.gesperrt(gate, output)


SPERREN = {
    'Umsehen aus': lambda g, u: setattr(g, '_look_around_enabled', False),
    'vorn kein Platz': lambda g, u: setattr(g, '_look_around_lane_clear_at', None),
    'Scan alt': lambda g, u: setattr(g, '_look_around_lane_clear_at', u.now - 0.9),
    'NOT-AUS': lambda g, u: setattr(g, '_estop_clear', False),
    'NOT-AUS alt': lambda g, u: setattr(g, '_estop_time', u.now - 1.1),
    'Lage frei': lambda g, u: setattr(g, '_localization_ready', True),
    'Lage alt': lambda g, u: setattr(g, '_localization_time', u.now - 1.1),
    'Fahrt laeuft': lambda g, u: setattr(g, '_status', ROOM),
    'Abbruch': lambda g, u: setattr(g, '_status', dict(WARTET, cancel_pending=True)),
    'Status alt': lambda g, u: setattr(g, '_status_time', u.now - 1.1),
    'Befehl alt': lambda g, u: setattr(g, '_look_around_command_time', u.now - 0.3),
    'Odometrie alt': lambda g, u: setattr(g, '_look_around_odom_time', u.now - 0.6),
    'kein Fenster': lambda g, u: setattr(g, '_look_around_window', 0),
    'Fenster alt': lambda g, u: setattr(g, '_look_around_window_time', u.now - 1.1),
    'Fenster verbraucht': lambda g, u: setattr(g, '_look_around_consumed', 1),
    'keine Pause': lambda g, u: setattr(g, '_look_around_standing_since', u.now - 0.5),
    'drei Schritte': lambda g, u: setattr(g, '_look_around_steps_used', 3),
    'HWT-Sperre': lambda g, u: setattr(g, '_hwt_resume_pending', True),
    'Befehl vor der HWT-Freigabe': lambda g, u: setattr(g, '_hwt_resume_at', u.now),
    'Motoren stumm': lambda g, u: setattr(g, '_look_around_locked', 'motoren_stumm'),
}


@pytest.mark.parametrize('name', sorted(SPERREN))
def test_jede_sperre_einzeln(uhr, name):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    SPERREN[name](gate, uhr)
    gate._publish()
    assert T.gesperrt(gate, output), name
    assert gate._look_around_active is None


@pytest.mark.parametrize('name', sorted(set(SPERREN) - {
    'keine Pause', 'drei Schritte', 'Befehl vor der HWT-Freigabe'}))
def test_jede_sperre_auch_waehrend_der_fahrt(uhr, name):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    gate._publish()
    assert faehrt(gate, output)
    SPERREN[name](gate, uhr)
    gate._publish()
    assert T.gesperrt(gate, output), name


def test_vor_der_ersten_freigabe(uhr):  # noqa: F811
    """Nach dem Start im Stand nicht erkannt: Er dreht und faehrt selbst."""
    for command in (twist(VOR), twist(angular_z=T.DREHEN)):
        gate, output, _ = schritt_tor(uhr, ever=False, command=command)
        gate._publish()
        assert gate._mode == LOOK_AROUND_MODE and not is_zero(output[-1])
    gate, output, _ = schritt_tor(uhr, ever=False,
                                  command=twist(angular_z=T.DREHEN))
    gate._look_around_step = False                    # wie bisher
    gate._publish()
    assert T.gesperrt(gate, output)


def test_wartende_raumfahrt_ja_fahrende_nein(uhr):  # noqa: F811
    for command in (twist(VOR), twist(angular_z=T.DREHEN)):
        gate, output, _ = schritt_tor(uhr, status=WARTET, command=command)
        gate._publish()
        assert gate._mode == LOOK_AROUND_MODE and not is_zero(output[-1])
        for phase in ('fahre_zum_raum', 'nav2_ziel_senden', 'karte_pruefen'):
            gate._status = dict(ROOM, phase=phase)
            gate._publish()
            assert T.gesperrt(gate, output), phase


def test_wartende_raumfahrt_ohne_schalter_dreht_nichts(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr, status=WARTET,
                                  command=twist(angular_z=T.DREHEN))
    gate._look_around_step = False
    gate._publish()
    assert T.gesperrt(gate, output)


def test_wartende_raumfahrt_laesst_nav2_nicht_durch(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr, status=WARTET, ready=True)
    gate._command = twist(0.10)
    gate._command_time = uhr.now
    gate._publish()
    assert is_zero(output[-1]) and gate._mode == 'blocked'


def test_keine_null_zwischen_den_befehlen_auch_in_der_wartenden_fahrt(uhr):  # noqa: F811
    for status in (IDLE, WARTET):
        gate, output, _ = schritt_tor(uhr, status=status)
        befehle = fahre(gate, output, uhr, 0.29, status=status)
        assert len(befehle) > 100
        assert all(m.linear.x == VOR for m in befehle)
        assert gate._look_around_drift == pytest.approx(0.29, abs=0.005)


# ---------------------------------------------------------------------------
# Grenzen eines Fensters und eines Verlusts
# ---------------------------------------------------------------------------
def test_budget_weg(uhr):  # noqa: F811
    gate, output, log = schritt_tor(uhr)
    befehle = fahre(gate, output, uhr, 0.60)
    assert is_zero(befehle[-1])
    assert gate._look_around_active is None and gate._look_around_consumed == 1
    assert gate._look_around_odom_pose[0] == pytest.approx(0.35, abs=0.01)
    gate._on_search_command(twist(VOR))
    gate._publish()
    assert T.gesperrt(gate, output)                   # dasselbe Fenster nie wieder


def test_budget_schraeglage_gegen_den_anfang(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    befehle = fahre(gate, output, uhr, 0.30, gier=math.radians(20.0))
    assert is_zero(befehle[-1])
    assert gate._look_around_odom_pose[0] == pytest.approx(0.15, abs=0.02)
    # Zittern um die Richtung summiert sich nicht
    gate, output, _ = schritt_tor(uhr)
    for k in range(200):
        uhr.now += 0.02
        frisch(gate)
        gate._on_search_command(twist(VOR))
        gate._publish()
        assert faehrt(gate, output), k
        gate._on_odom(odom(x=0.001 * k, yaw=math.radians(1.0) * (-1) ** k, v=VOR))
    assert gate._look_around_active == 1
    # und zaehlt nicht zum Gesamtwinkel des Drehens
    assert gate._look_around_total_turned == 0.0


def test_budget_dauer(uhr):  # noqa: F811
    """Raeder folgen nicht: nach 10 s ist Schluss, auch wenn der Knoten sendet."""
    gate, output, _ = schritt_tor(uhr)
    gate._publish()
    beginn = uhr.now
    while uhr.now - beginn < 12.0:
        uhr.now += 0.05
        frisch(gate)
        gate._on_odom(odom())
        gate._on_search_command(twist(VOR))
        gate._publish()
        if not faehrt(gate, output):
            break
    assert uhr.now - beginn == pytest.approx(10.0, abs=0.11)
    assert gate._look_around_consumed == 1


def _fenster(gate, output, uhr, nummer, command):  # noqa: F811
    steht(gate, uhr, 1.2, window=nummer)
    uhr.now += 0.05
    frisch(gate, window=nummer)
    gate._on_search_command(command)
    gate._publish()
    erlaubt = gate._mode == LOOK_AROUND_MODE
    if erlaubt:
        gate._look_around_end(uhr.now, 'Test')
    return erlaubt


def test_je_verlust_drei_schritte_und_drei_drehungen(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr, window=0)
    vor, drehen = twist(VOR), twist(angular_z=T.DREHEN)
    ablauf = [drehen, drehen, vor, vor, vor, vor, drehen, drehen]
    erlaubt = [_fenster(gate, output, uhr, nummer, command)
               for nummer, command in enumerate(ablauf, start=1)]
    assert erlaubt == [True, True, True, True, True, False, True, False]
    assert (gate._look_around_steps_used, gate._look_around_windows_used) == (3, 3)
    # Erst eine lange Freigabe der Lage am Stueck fuellt auf, nie der Waechter
    assert tor_modul.LOOK_AROUND_REFILL_S == STEPS_REFILL_S == 30.0
    fenster = iter(range(20, 40))
    for dauer in (0.2, 20.0, 20.0, 29.0):
        gate._on_localization(Bool(data=True))
        uhr.now += dauer
        gate._on_localization(Bool(data=True))        # weiter frei
        gate._on_localization(Bool(data=False))
        assert (gate._look_around_steps_used, gate._look_around_windows_used) == (3, 3)
        assert not _fenster(gate, output, uhr, next(fenster), vor)
    gate._on_localization(Bool(data=True))
    uhr.now += 30.0
    gate._on_localization(Bool(data=False))
    assert (gate._look_around_steps_used, gate._look_around_windows_used,
            gate._look_around_total_turned) == (0, 0, 0.0)
    assert _fenster(gate, output, uhr, next(fenster), vor)


def test_nur_drehen_fuellt_sich_wie_bisher_mit_jeder_freigabe(uhr):  # noqa: F811
    """Stufe umsehen (ohne Schritte): unveraendert."""
    gate, _, _ = make_gate(uhr)
    gate._look_around_windows_used, gate._look_around_total_turned = 3, 4.7
    gate._on_localization(Bool(data=True))
    assert (gate._look_around_windows_used, gate._look_around_total_turned) == (0, 0.0)


def test_gesamtwinkel_begrenzt_nur_das_drehen(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    gate._look_around_total_turned = math.radians(301.0)
    befehle = fahre(gate, output, uhr, 0.29)          # ein ganzer Schritt
    assert all(m.linear.x == VOR for m in befehle) and faehrt(gate, output)
    gate, output, _ = schritt_tor(uhr, command=twist(angular_z=T.DREHEN))
    gate._look_around_total_turned = math.radians(300.0)
    gate._publish()
    assert T.gesperrt(gate, output)


@pytest.mark.parametrize('erst,dann', [
    (twist(VOR), twist(angular_z=T.DREHEN)),
    (twist(angular_z=T.DREHEN), twist(VOR))])
def test_je_fenster_nur_eine_art(uhr, erst, dann):  # noqa: F811
    gate, output, log = schritt_tor(uhr, command=erst)
    gate._publish()
    assert gate._mode == LOOK_AROUND_MODE
    anzahl = len(output)
    gate._on_search_command(dann)
    assert len(output) == anzahl + 1 and is_zero(output[-1])   # sofort null
    gate._publish()
    assert T.gesperrt(gate, output)
    assert gate._look_around_consumed == 1
    assert any('Umsehen-Befehl verworfen' in zeile for zeile in log)


def test_null_im_fenster_ist_kein_wechsel(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    gate._publish()
    gate._on_search_command(twist())
    gate._publish()
    assert is_zero(output[-1]) and gate._look_around_active == 1


@pytest.mark.parametrize('falsch', [
    twist(-0.03), twist(0.06), twist(VOR, 0.05), twist(VOR, 0.0, 0.01),
    twist(math.nan)])
def test_falscher_befehl_null_und_fenster_verbraucht(uhr, falsch):  # noqa: F811
    for laufend in (False, True):
        gate, output, _ = schritt_tor(uhr)
        if laufend:
            gate._publish()
            assert faehrt(gate, output)
        gate._on_search_command(falsch)
        assert is_zero(output[-1])
        gate._on_search_command(twist(VOR))
        gate._publish()
        assert T.gesperrt(gate, output)
        assert gate._look_around_consumed == 1


def test_ohne_schalter_wird_vorwaerts_verworfen(uhr):  # noqa: F811
    gate, output, log = schritt_tor(uhr, command=twist(angular_z=T.DREHEN))
    gate._look_around_step = False
    gate._on_search_command(twist(VOR))
    gate._publish()
    assert T.gesperrt(gate, output)
    assert any('nur Drehen auf der Stelle' in zeile for zeile in log)


def test_notaus_und_freigabe_beenden_sofort(uhr):  # noqa: F811
    for ereignis in (lambda g: g._on_estop(Bool(data=True)),
                     lambda g: g._on_localization(Bool(data=True)),
                     lambda g: g._on_look_around_window(UInt32(data=0))):
        gate, output, _ = schritt_tor(uhr)
        gate._publish()
        assert faehrt(gate, output)
        ereignis(gate)
        assert is_zero(output[-1])
        assert gate._look_around_active is None
        assert gate._look_around_consumed == 1


# ---------------------------------------------------------------------------
# Laser
# ---------------------------------------------------------------------------
def _wand_vorn(abstand):
    """Wand quer vor Amadeus, abstand vor der Vorderkante der Kontur."""
    lx = T.LASER_TF[0][0]
    ranges = [math.nan if index in T.MAST else 3.0
              for index in range(T.STRAHLEN)]
    for index in range(T.STRAHLEN):
        if index in T.MAST:
            continue
        richtung = index * 2.0 * math.pi / T.STRAHLEN + math.pi / 2.0
        if math.cos(richtung) > 0.2:
            r = (turn_area.BODY[1] + abstand - lx) / math.cos(richtung)
            ranges[index] = min(3.0, r)
    return laser_scan(ranges)


def test_freier_weg_aus_dem_scan(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    gate._look_around_lane_clear_at = None
    for abstand, frei in ((0.40, True), (0.16, True), (0.14, False), (0.02, False)):
        uhr.now += 0.1
        gate._on_explore_scan(_wand_vorn(abstand))
        assert (gate._look_around_lane_clear_at == uhr.now) is frei, abstand
    # Der naechste Scan sperrt sofort, nicht erst nach der Frist
    gate._on_explore_scan(laser_scan())
    assert gate._look_around_lane_clear_at == uhr.now
    gate._on_explore_scan(laser_scan(frame='anders'))
    assert gate._look_around_lane_clear_at is None


def test_wand_kommt_naeher_haelt_bei_15_zentimetern(uhr):  # noqa: F811
    gate, output, _ = schritt_tor(uhr)
    gate._publish()
    for k in range(60):
        uhr.now += 0.1
        frisch(gate, scan=_wand_vorn(0.30 - 0.005 * k))
        gate._on_odom(odom(x=0.005 * k, v=VOR))
        gate._on_search_command(twist(VOR))
        gate._publish()
        if not faehrt(gate, output):
            break
    assert 0.145 <= 0.30 - 0.005 * k <= 0.155


def test_ohne_schalter_kein_freier_weg(uhr):  # noqa: F811
    gate, _, _ = make_gate(uhr)
    gate._on_explore_scan(laser_scan())
    assert gate._look_around_ring_clear_at == uhr.now
    assert gate._look_around_lane_clear_at is None


def test_mit_freigegebener_lage_rechnet_das_tor_nichts(uhr, monkeypatch):  # noqa: F811
    """Waehrend der Fahrt kein Aufwand im Faden des Tors."""
    gerufen = []
    echt = turn_area.near_points
    monkeypatch.setattr(turn_area, 'near_points',
                        lambda *a, **k: gerufen.append(1) or echt(*a, **k))
    gate, _, _ = schritt_tor(uhr, ready=True)
    gate._on_explore_scan(laser_scan())
    assert gerufen == []
    assert gate._look_around_ring_clear_at is None
    assert gate._look_around_lane_clear_at is None
    assert gate._room_scan_valid_time == uhr.now      # Raumfahrt unveraendert
    gate._on_localization(Bool(data=False))           # Verlust: naechster Scan
    gate._on_explore_scan(laser_scan())
    assert gerufen == [1] and gate._look_around_lane_clear_at == uhr.now


# ---------------------------------------------------------------------------
# Ein Mensch hat angehalten: nichts von selbst bis zum neuen Auftrag
# ---------------------------------------------------------------------------
def _schweigen(gate, sekunden):
    stand = {'selbstheilung': {'radluecke_s': sekunden}}
    gate._hwt_resume_pending = True
    CmdVelMissionGate._hwt_silence_tick(gate, stand)


def _status(gate, status, **mehr):
    gate._on_status(String(data=json.dumps(dict(status, **mehr))))


def _neues_fenster(gate, uhr, nummer):  # noqa: F811
    """Lage wieder verloren, ein neues Fenster, frische Eingaenge."""
    gate._localization_ready = False
    T.stillstand(gate, uhr, 1.1, window=nummer)
    gate._on_search_command(twist(angular_z=T.DREHEN))
    gate._publish()


@pytest.mark.parametrize('schritt', [False, True])
def test_nach_schweigen_ruht_das_umsehen_auch_nach_einer_freigabe(uhr, schritt):  # noqa: F811
    """Nach dem Loesen eines Schalters am Geraet bewegt er sich nicht selbst, auch
    nicht, nachdem er seinen Standort wiederhatte und ihn erneut verliert."""
    gate, output, _ = schritt_tor(uhr, command=twist(angular_z=T.DREHEN))
    gate._look_around_step = schritt
    _schweigen(gate, 2.9)
    assert gate._look_around_locked is None           # kurzer Aussetzer
    _schweigen(gate, 3.1)
    assert gate._look_around_locked == 'motoren_stumm'
    gate._on_localization(Bool(data=True))            # noch waehrend des Schweigens
    gate._hwt_resume_pending = False                  # Sperre geloest
    CmdVelMissionGate._hwt_silence_tick(
        gate, {'selbstheilung': {'radluecke_s': 0.0}})
    assert gate._look_around_locked == 'motoren_stumm'
    _neues_fenster(gate, uhr, 7)
    assert T.gesperrt(gate, output)


def test_ein_fahrender_auftrag_hebt_die_ruhe_auf(uhr):  # noqa: F811
    """Missionsdienst ohne Auftragsnummer: Es zaehlt der erste Fahrbefehl."""
    gate, output, _ = schritt_tor(uhr, ready=True, status=IDLE)
    gate._look_around_locked = 'motoren_stumm'
    gate._on_command(twist(0.10))
    gate._publish()
    assert gate._look_around_locked is not None       # kein Auftrag
    gate._status = ROOM
    gate._on_command(twist())
    gate._publish()
    assert gate._mode == 'mission'
    assert gate._look_around_locked is not None       # faehrt noch nicht
    gate._on_command(twist(0.10))
    gate._publish()
    assert output[-1].linear.x == 0.10 and gate._mode == 'mission'
    assert gate._look_around_locked is None


@pytest.mark.parametrize('ready', [False, True])
def test_notaus_sperrt_bis_zum_neuen_auftrag_auch_bei_bekanntem_standort(uhr, ready):  # noqa: F811
    """NOT-AUS, von Hand verschoben, geloest: Erst danach merkt der Waechter den
    Verlust und bietet ein Fenster an. Amadeus bewegt sich trotzdem nicht."""
    gate, output, _ = schritt_tor(uhr, ready=ready)
    _status(gate, IDLE, auftrag_nr=4, vom_nutzer_beendet=False)
    gate._on_estop(Bool(data=True))
    assert gate._look_around_locked == 'notaus'
    gate._on_estop(Bool(data=False))
    _neues_fenster(gate, uhr, 5)
    assert T.gesperrt(gate, output)
    _status(gate, IDLE, auftrag_nr=4, vom_nutzer_beendet=False)
    assert gate._look_around_locked == 'notaus'       # kein neuer Auftrag
    _status(gate, WARTET, auftrag_nr=5, vom_nutzer_beendet=False)
    assert gate._look_around_locked is None
    _neues_fenster(gate, uhr, 6)
    assert gate._mode == LOOK_AROUND_MODE and not is_zero(output[-1])


def test_solange_der_notaus_steht_zaehlt_kein_auftrag_davor(uhr):  # noqa: F811
    """NOT-AUS genau beim Losschicken: Die Nummer kommt erst nach dem ersten
    NOT-AUS-Signal an; safety_monitor wiederholt es alle 0,2 s."""
    gate, output, _ = schritt_tor(uhr)
    _status(gate, IDLE, auftrag_nr=4)
    gate._on_estop(Bool(data=True))
    _status(gate, WARTET, auftrag_nr=5)
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    _status(gate, WARTET, auftrag_nr=5)
    assert gate._look_around_locked == 'notaus'
    _neues_fenster(gate, uhr, 5)
    assert T.gesperrt(gate, output)


@pytest.mark.parametrize('umsehen', [True, False])
def test_auftrag_den_ein_notaus_traf_faehrt_nie_weiter(uhr, umsehen):  # noqa: F811
    """Der Missionsdienst hat den NOT-AUS verpasst (Rechenstau) und meldet denselben Auftrag
    nach dem Loesen weiter als laufend. Auch ohne Stufe selbst (Weiterfahren mit suchen)."""
    gate, output, _ = schritt_tor(uhr, ready=True)
    gate._look_around_enabled = umsehen
    _status(gate, ROOM, auftrag_nr=4)
    gate._on_command(twist(0.10))
    gate._publish()
    assert gate._mode == 'mission' and output[-1].linear.x == 0.10
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    for _ in range(5):
        uhr.now += 0.05
        frisch(gate, ready=True)
        _status(gate, ROOM, auftrag_nr=4)
        gate._on_command(twist(0.10))
        gate._publish()
        assert gate._mode == 'blocked' and is_zero(output[-1])
    assert (gate._look_around_locked == 'notaus') is umsehen
    _status(gate, ROOM, auftrag_nr=5)
    gate._on_command(twist(0.10))
    gate._publish()
    assert gate._mode == 'mission' and output[-1].linear.x == 0.10


def test_getroffener_auftrag_null_schon_mit_dem_status(uhr):  # noqa: F811
    """Der Fahrbefehl steht nicht bis zum naechsten Takt (0,05 s)."""
    gate, output, _ = schritt_tor(uhr, ready=True)
    gate._room_near_field_waived = lambda now: True      # Raumfahrt
    _status(gate, ROOM, auftrag_nr=4)
    output.clear()
    _status(gate, ROOM, auftrag_nr=4)
    assert output == []                                  # laufende Fahrt: keine Null
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    output.clear()
    _status(gate, ROOM, auftrag_nr=4)
    assert output and is_zero(output[-1])


def test_neuer_auftrag_vergisst_den_getroffenen(uhr):  # noqa: F811
    """Der Missionsdienst zaehlt nach einem Neustart wieder von vorn."""
    gate, _, _ = schritt_tor(uhr, ready=True)
    _status(gate, ROOM, auftrag_nr=2)
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    for nummer in (0, 1, 2):
        _status(gate, ROOM, auftrag_nr=nummer)
        gate._on_command(twist(0.10))
        gate._publish()
        assert gate._mode == 'mission', nummer


def test_getroffener_auftrag_setzt_auch_nicht_zurueck(uhr, monkeypatch):  # noqa: F811
    """Freikommen haengt am selben Auftrag."""
    gate, _, _ = schritt_tor(uhr, ready=True)
    gate._allow_freikommen = True
    for name in ('_freikommen_status', '_freikommen_estop', '_freikommen_localization',
                 '_freikommen_publish_stand'):
        monkeypatch.setattr(gate, name, lambda *_: None)
    frei = []
    monkeypatch.setattr(gate, '_freikommen_tick', lambda now, estop_clear, *_: (
        frei.append(estop_clear), (None, False))[1])
    _status(gate, ROOM, auftrag_nr=4)
    gate._publish()
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    _status(gate, ROOM, auftrag_nr=4)
    gate._publish()
    assert frei == [True, False]


def test_ohne_auftragsnummer_gilt_der_status_wie_bisher(uhr):  # noqa: F811
    """Missionsdienst ohne auftrag_nr: Er beendet die Fahrt selbst (K-6b), das Tor kann den
    alten nicht vom neuen Auftrag unterscheiden."""
    gate, output, _ = schritt_tor(uhr, ready=True)
    _status(gate, ROOM)
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    _status(gate, ROOM)
    gate._on_command(twist(0.10))
    gate._publish()
    assert gate._mode == 'mission' and output[-1].linear.x == 0.10


def test_notaus_den_nur_der_missionsdienst_sah(uhr):  # noqa: F811
    """Das Tor stockte laenger, als der NOT-AUS dauerte (Tiefe 1), und sah nur „frei“. Der
    Missionsdienst meldet das Ende durch den Nutzer."""
    gate, output, _ = schritt_tor(uhr, status=WARTET)
    _status(gate, WARTET, auftrag_nr=4, vom_nutzer_beendet=False)
    gate._on_estop(Bool(data=False))
    ende = {'state': 'canceled', 'phase': 'abgebrochen', 'cancel_pending': False,
            'active_command': {}}
    _status(gate, ende, auftrag_nr=4, vom_nutzer_beendet=True)
    _neues_fenster(gate, uhr, 6)
    assert T.gesperrt(gate, output)
    # Auftrag 5 getippt, dann NOT-AUS: Der Dienst holt beides erst nach dem Loesen nach
    _status(gate, dict(ROOM, phase='nav2_ziel_senden'), auftrag_nr=5, vom_nutzer_beendet=False)
    _status(gate, ende, auftrag_nr=5, vom_nutzer_beendet=True)
    _neues_fenster(gate, uhr, 7)
    assert T.gesperrt(gate, output)


def test_nur_ein_laufender_auftrag_zaehlt_und_zwar_nach_dem_letzten_halt(uhr):  # noqa: F811
    """Ein Auftrag, der gleich scheitert, weil der NOT-AUS noch steht, hebt nichts auf;
    ein zweiter Halt sperrt ab der dann juengsten Nummer."""
    gate, _, _ = schritt_tor(uhr)
    _status(gate, IDLE, auftrag_nr=4)
    gate._on_estop(Bool(data=True))
    _status(gate, {'state': 'failed', 'phase': 'fehler', 'cancel_pending': False,
                   'active_command': {}}, auftrag_nr=5)
    assert gate._look_around_locked == 'notaus'
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    _status(gate, WARTET, auftrag_nr=5)
    assert gate._look_around_locked == 'notaus'
    _status(gate, WARTET, auftrag_nr=6)
    assert gate._look_around_locked is None


def test_fahrt_abbrechen_haelt_das_umsehen_sofort_an(uhr):  # noqa: F811
    """Die Fahrt wartet ohne Standort, Amadeus dreht sich; „Fahrt abbrechen“."""
    gate, output, _ = schritt_tor(uhr, status=WARTET, command=twist(angular_z=T.DREHEN))
    _status(gate, WARTET, auftrag_nr=2, vom_nutzer_beendet=False)
    gate._publish()
    assert gate._mode == LOOK_AROUND_MODE and not is_zero(output[-1])
    anzahl = len(output)
    ENDE = {'state': 'canceled', 'phase': 'abgebrochen', 'cancel_pending': False,
            'active_command': {'type': 'go_to_room'}}
    _status(gate, ENDE, auftrag_nr=2, vom_nutzer_beendet=True)
    assert len(output) == anzahl + 1 and is_zero(output[-1])   # nicht erst im Takt
    assert gate._look_around_active is None
    for nummer in (2, 3):
        _neues_fenster(gate, uhr, nummer)
        assert T.gesperrt(gate, output)
        _status(gate, ENDE, auftrag_nr=2, vom_nutzer_beendet=True)
    _status(gate, ROOM, auftrag_nr=3, vom_nutzer_beendet=False)
    assert gate._look_around_locked is None


def test_ende_ohne_den_nutzer_sperrt_nicht(uhr):  # noqa: F811
    """Auch ein Verlust des Standorts endet als canceled: kein Halt eines Menschen."""
    gate, output, _ = schritt_tor(uhr, command=twist(angular_z=T.DREHEN))
    _status(gate, {'state': 'canceled', 'phase': 'abgebrochen', 'cancel_pending': False,
                   'active_command': {}}, auftrag_nr=2, vom_nutzer_beendet=False)
    gate._publish()
    assert gate._mode == LOOK_AROUND_MODE and not is_zero(output[-1])


@pytest.mark.parametrize('status', [
    {'auftrag_nr': None}, {'auftrag_nr': True}, {'auftrag_nr': '5'}, {}])
def test_unlesbare_auftragsnummer_hebt_nichts_auf(uhr, status):  # noqa: F811
    gate, _, _ = schritt_tor(uhr)
    gate._look_around_lock(uhr.now, 'notaus')
    _status(gate, WARTET, **status)
    assert gate._look_around_locked == 'notaus'


def test_ohne_umsehen_bleibt_alles_ohne_sperre(uhr):  # noqa: F811
    gate, _, _ = schritt_tor(uhr)
    gate._look_around_enabled = False
    _status(gate, IDLE, auftrag_nr=2, vom_nutzer_beendet=True)
    gate._on_estop(Bool(data=True))
    _schweigen(gate, 9.0)
    assert gate._look_around_locked is None


def _tor_mit_pruefung(uhr, *, heilt, umsehen=True):  # noqa: F811
    """Schritt-Tor mit einer gespielten, gesunden HWT-Pruefung."""
    gate, output, _ = schritt_tor(uhr)
    gate._look_around_enabled = umsehen
    gate._hwt_selbstheilung = heilt
    gate._hwt_release_without_explorer = False
    gate._hwt_resume_pending = False
    health = SimpleNamespace(
        lock=threading.RLock(), motion_failure=lambda: None,
        last_source_failure=None, active_drive=True, latched_fault=None,
        _first_fault=None, last_fault=None, recovery_state='HEALTHY',
        recovery_attempts=0, wheel_recovery_attempts=0,
        recovery_attempt_limit=3, recovery_budget_s=30.0, recovery_events=[],
        contract_diagnostics=lambda now: {},
        healing_state=lambda now: {'aktiv': True, 'radluecke_s': 0.0})
    gate._hwt_guard = SimpleNamespace(
        health=health, refresh_passive_wheel=lambda: None,
        refresh_current_wheel=lambda: None, refresh_current_imu=lambda: None)
    stati = []
    gate._hwt_status_worker = None
    gate._hwt_status_pub = SimpleNamespace(
        publish=lambda m: stati.append(json.loads(m.data)))
    return gate, output, stati


def test_sensorstand_nennt_die_ruhe_fuer_den_knoten(uhr):  # noqa: F811
    gate, output, stati = _tor_mit_pruefung(uhr, heilt=True)
    gate._publish()
    assert faehrt(gate, output)
    assert stati[-1]['umsehen_gesperrt'] is False
    assert stati[-1]['umsehen_gesperrt_grund'] is None
    assert knoten.drive_status(json.dumps(stati[-1])) == (True, '')
    for grund, text in knoten.DRIVE_LOCK_REASONS.items():
        gate._look_around_locked = grund
        gate._publish()
        assert T.gesperrt(gate, output)
        assert knoten.drive_status(json.dumps(stati[-1])) == (True, text)
    assert set(knoten.DRIVE_LOCK_REASONS) == set(tor_modul.LOOK_AROUND_LOCK_TEXTS)


@pytest.mark.parametrize('heilt', [False, True])
def test_sperre_im_sensorstand_nur_mit_umsehen(uhr, heilt):  # noqa: F811
    """Auch ohne --sensorheilung: Sonst drehte der Knoten gegen das gesperrte Tor und
    meldete „Drehen blockiert“ (Gegenpruefung 22.12.2026)."""
    gate, _, stati = _tor_mit_pruefung(uhr, heilt=heilt, umsehen=False)
    gate._publish()
    assert 'umsehen_gesperrt' not in stati[-1]
    gate, output, stati = _tor_mit_pruefung(uhr, heilt=heilt)
    gate._on_estop(Bool(data=True))
    gate._on_estop(Bool(data=False))
    gate._publish()
    assert T.gesperrt(gate, output)
    assert (stati[-1]['umsehen_gesperrt'], stati[-1]['umsehen_gesperrt_grund']) == (
        True, 'notaus')


# ---------------------------------------------------------------------------
# Knoten und Tor zusammen
# ---------------------------------------------------------------------------
def test_knoten_faehrt_durch_das_tor(uhr):  # noqa: F811
    """Kein Platz zum Drehen, noch nie freigegeben: ein ganzer Schritt vor."""
    gate, output, _ = schritt_tor(uhr, window=0, ever=False, standing_for=None)
    gate._look_around_command = twist()
    gate._look_around_command_time = None
    step = knoten.LookAroundStep(confirmed=True, forward=True)
    neben = laser_scan()
    for index in range(10):                           # links 0,40 m
        neben.ranges[index] = 0.40
    x = v = 0.0
    befehle, modi = [], []
    for k in range(400):
        uhr.now += 0.05
        x += v * 0.05
        nummer = 1 if k >= 30 else 0
        frisch(gate, scan=neben, window=nummer)
        gate._on_odom(odom(x=x, v=v))
        step.window(uhr.now, nummer)
        step.ready(uhr.now, False)
        step.estop(uhr.now, False)
        own, ring = turn_area.near_points(
            neben.ranges, 0.0, neben.angle_increment, 0.02, 25.0, T.LASER_TF)
        step.scan(uhr.now, ring, own_points=own, free_ahead=turn_area.free_ahead(
            neben.ranges, 0.0, neben.angle_increment, 0.02, 25.0, T.LASER_TF))
        if step.odom(uhr.now, x, 0.0, 0.0, v, 0.0):
            gate._on_search_command(twist())
        befehl = step.tick(uhr.now)
        if befehl is not None:
            gate._on_search_command(twist(befehl))
        start = len(output)
        gate._publish()
        befehle.extend(m.linear.x for m in output[start:])
        modi.append(gate._mode)
        v = output[-1].linear.x
        if step.result is not None:
            break
    assert (step.result, step.kind) == ('turned', 'forward')
    assert 0.28 <= x <= 0.31
    letzter = max(i for i, wert in enumerate(befehle) if wert)
    erster = next(i for i, wert in enumerate(befehle) if wert)
    assert all(wert == VOR for wert in befehle[erster:letzter + 1])
    assert gate._look_around_steps_used == 1


# ---------------------------------------------------------------------------
# Echtes Tor (nur lokal, Testdomaene)
# ---------------------------------------------------------------------------
MIT_UMSEHEN = RAUMFAHRT + ('allow_look_around_unseen_rear:=true',)


@pytest.mark.parametrize('parameters,an', [
    (MIT_UMSEHEN, False), (MIT_UMSEHEN + ('allow_look_around_step:=true',), True),
    (RAUMFAHRT, False)])
def test_echtes_tor_schalter(monkeypatch, parameters, an):
    from rclpy.parameter import Parameter
    rclpy, recorder = T._echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._look_around_step is an
        assert gate.describe_parameter('allow_look_around_step').read_only is True
        result, = gate.set_parameters(
            [Parameter('allow_look_around_step', value=not an)])
        assert result.successful is False
        assert any('KURZE SCHRITTE' in line
                   for _, line in recorder.lines) is an
        # Keine neuen Themen, keine neuen Grenzen als Parameter
        assert {name for name in gate._parameters
                if name.startswith('look_around_')} == (
            set() if parameters == RAUMFAHRT else set(T.VORGABEN))
        assert sorted(p.topic_name for p in gate.publishers
                      if p.topic_name not in ('/rosout', '/parameter_events')) == [
            '/umsehen_tor_test/cmd_vel_nav']
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def test_echtes_tor_startet_nicht_ohne_umsehen(monkeypatch):
    rclpy, _ = T._echtes_tor(
        monkeypatch, RAUMFAHRT + ('allow_look_around_step:=true',))
    try:
        with pytest.raises(ValueError, match='allow_look_around_unseen_rear'):
            CmdVelMissionGate()
    finally:
        if rclpy.ok():
            rclpy.shutdown()

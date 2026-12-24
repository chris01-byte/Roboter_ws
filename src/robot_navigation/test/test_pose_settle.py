"""Standort im Stand nachruecken (pose_settle), ohne ROS (KONZEPT 10.42)."""

import json
import math
from pathlib import Path
import re
import sys

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_navigation import pose_settle as ps  # noqa: E402

ODOM = (4.0, -1.0, 0.7)
GEGLAUBT = (2.0, 3.0, 0.1)
ZIEL = (2.12, 3.05, 0.12)


def _schritt(regel, now, *, allowed=True, odom=ODOM, believed=GEGLAUBT,
             ziel=ZIEL, offset_m=0.13, offset_yaw=0.02, gerufen=None):
    def vorschlag():
        if gerufen is not None:
            gerufen.append(now)
        return ziel
    return regel.step(
        now=now, allowed=allowed, odom_to_base=odom, believed=believed,
        offset_m=offset_m, offset_yaw_rad=offset_yaw, propose=vorschlag)


def test_zwei_gleiche_vorschlaege_im_stand():
    regel = ps.PoseSettle()
    assert _schritt(regel, 0.0) is None      # merkt sich den Halt
    assert _schritt(regel, 0.5) is None      # erster Vorschlag
    assert _schritt(regel, 1.0) == ZIEL      # zweiter, gleicher
    assert regel.moves == 1


def test_uneinige_vorschlaege_ruecken_nichts():
    regel = ps.PoseSettle()
    _schritt(regel, 0.0)
    daneben = (ZIEL[0] + ps.SETTLE_AGREE_M + 0.01, ZIEL[1], ZIEL[2])
    gedreht = (*daneben[:2], ZIEL[2] + ps.SETTLE_AGREE_YAW_RAD + 0.01)
    for takt, ziel in enumerate((ZIEL, daneben, gedreht, ZIEL)):
        assert _schritt(regel, 0.5 * (takt + 1), ziel=ziel) is None
    assert regel.moves == 0


def test_kleine_abweichung_bleibt_und_kostet_keine_rechnung():
    regel, gerufen = ps.PoseSettle(), []
    for takt in range(5):
        assert _schritt(
            regel, 0.5 * takt, offset_m=ps.SETTLE_MINIMUM_M - 0.001,
            offset_yaw=ps.SETTLE_MINIMUM_YAW_RAD - 0.001, gerufen=gerufen) is None
    assert gerufen == []
    # Die beste Lage im Fenster laege weit weg, der kleinste passende Schritt
    # ist aber winzig (glatte Wand): nichts zu tun.
    nah = (GEGLAUBT[0] + 0.03, GEGLAUBT[1], GEGLAUBT[2])
    for takt in range(5, 10):
        assert _schritt(regel, 0.5 * takt, ziel=nah) is None
    assert regel.moves == 0


def test_eine_reine_drehung_genuegt():
    regel = ps.PoseSettle()
    ziel = (*GEGLAUBT[:2], GEGLAUBT[2] + ps.SETTLE_MINIMUM_YAW_RAD + 0.001)
    ergebnisse = [
        _schritt(regel, 0.5 * takt, ziel=ziel, offset_m=0.0,
                 offset_yaw=ps.SETTLE_MINIMUM_YAW_RAD + 0.001)
        for takt in range(3)]
    assert ergebnisse == [None, None, ziel]


@pytest.mark.parametrize('was', ['odometrie', 'drehung', 'geglaubt', 'verboten'])
def test_jede_aenderung_dazwischen_faengt_von_vorn_an(was):
    regel = ps.PoseSettle()
    _schritt(regel, 0.0)
    _schritt(regel, 0.5)
    if was == 'odometrie':
        neu = (ODOM[0] + ps.SETTLE_STANDING_M + 0.001, *ODOM[1:])
        assert _schritt(regel, 1.0, odom=neu) is None
        assert _schritt(regel, 1.5, odom=neu) is None
        assert _schritt(regel, 2.0, odom=neu) == ZIEL
    elif was == 'drehung':
        neu = (*ODOM[:2], ODOM[2] + ps.SETTLE_STANDING_YAW_RAD + 0.001)
        assert _schritt(regel, 1.0, odom=neu) is None
        assert _schritt(regel, 1.5, odom=neu) is None
    elif was == 'geglaubt':
        neu = (GEGLAUBT[0] + 0.02, *GEGLAUBT[1:])
        assert _schritt(regel, 1.0, believed=neu) is None
        assert _schritt(regel, 1.5, believed=neu) == ZIEL
    else:
        assert _schritt(regel, 1.0, allowed=False) is None
        assert _schritt(regel, 1.5) is None
        assert _schritt(regel, 2.0) == ZIEL


def test_pause_und_hoechstzahl_je_halt():
    regel = ps.PoseSettle()
    gerueckt = [
        0.5 * takt for takt in range(200)
        if _schritt(regel, 0.5 * takt) is not None]
    assert len(gerueckt) == ps.SETTLE_MAX_PER_STOP
    assert all(b - a >= ps.SETTLE_PAUSE_S for a, b in zip(gerueckt, gerueckt[1:]))
    # Erst wenn Amadeus gefahren ist, zaehlt ein neuer Halt.
    neu = (ODOM[0] + 1.0, *ODOM[1:])
    for takt in range(3):
        letzter = _schritt(regel, 200.0 + 0.5 * takt, odom=neu)
    assert letzter == ZIEL
    # Ein neuer Suchauftrag vergisst Halt, Zaehler und Vorschlag.
    regel.reset()
    assert _schritt(regel, 300.0, odom=neu) is None


def test_langsames_wandern_der_odometrie_ist_kein_stillstand():
    """Verglichen wird mit dem Beginn des Halts, nicht mit der letzten Probe."""
    regel = ps.PoseSettle()
    ergebnisse = [
        _schritt(regel, 0.5 * takt, odom=(ODOM[0] + 0.004 * takt, *ODOM[1:]))
        for takt in range(20)]
    assert ergebnisse.count(ZIEL) == 0


@pytest.mark.parametrize('status, erwartet', [
    (dict(state='idle', cancel_pending=False), True),
    (dict(state='success', cancel_pending=False), True),
    (dict(state='failed', cancel_pending=False), True),
    (dict(state='canceled', cancel_pending=False), True),
    (dict(state='running', phase='wartet', cancel_pending=False), True),
    (dict(state='running', phase='fahre_zum_raum', cancel_pending=False), False),
    (dict(state='running', phase='nav2_ziel_senden', cancel_pending=False), False),
    (dict(state='running', cancel_pending=False), False),
    (dict(state='idle', cancel_pending=True), False),
    (dict(state='idle'), False),
    (dict(state='neu', cancel_pending=False), False),
    (dict(state=['idle'], cancel_pending=False), False),
    (dict(phase='wartet', cancel_pending=False), False),
    ([], False), (None, False)])
def test_nur_sicher_stehende_mission_erlaubt(status, erwartet):
    assert ps.mission_at_rest(json.dumps(status)) is erwartet


def test_unlesbarer_status_sperrt():
    for data in ('', '{', None, 5):
        assert ps.mission_at_rest(data) is False


def test_zustaende_wie_missionsdienst_und_fahrtor():
    from robot_navigation.cmd_vel_mission_gate import LOOK_AROUND_MISSION_STATES
    assert ps.RESTING_STATES == LOOK_AROUND_MISSION_STATES
    quelle = (
        PACKAGE_ROOT.parent / 'mission_manager/mission_manager/weiterfahrt.py')
    phase = re.search(
        r"^PHASE_WARTET = '(\w+)'", quelle.read_text(encoding='utf-8'), re.M)
    assert phase.group(1) == ps.WAITING_PHASE


def test_schritt_bleibt_klein_gegen_die_toleranz_der_pruefung():
    assert ps.SETTLE_MINIMUM_M < 0.30
    assert ps.SETTLE_MINIMUM_YAW_RAD < math.radians(12.0)
    assert ps.SETTLE_POSITION_STDDEV_M < 0.20   # Grenze der Freigabe
    assert ps.SETTLE_YAW_STDDEV_RAD < math.radians(10.0)

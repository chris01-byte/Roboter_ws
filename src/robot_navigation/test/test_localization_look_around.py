"""Umsehen-Knoten localization_look_around (Paket Wiederfinden, Commit 28).

Entwurf Wiederfinden 2.8, 3.3, 6.1. Geprueft wird der ROS-freie Ablauf
LookAroundStep in einer gespielten Welt (Drehung folgt dem Befehl, Zeit
gespielt) und die ROS-Huelle mit echtem ``__init__`` lokal in der
Testdomaene:

- ohne rear_unseen_confirmed kein Sender fuer Fahrbefehle, jedes Fenster
  ``declined`` mit „Bereich hinter Amadeus nicht einsehbar“;
- Vorpruefung je Grund ohne jeden Fahrbefehl, Ziel 90 Grad, jeder
  Abbruchgrund, Blockade, erst Null dann Schweigen;
- keine Null zwischen zwei Drehbefehlen eines Schritts;
- jede Fenster-Nummer einmal; NOT-AUS merkt sich den Verlust;
- im Leerlauf sendet der Knoten nichts;
- Status, wie ihn der Waechter liest (decode_look_around_status).
"""
import inspect
import json
import math
import os
from pathlib import Path
import sys

import pytest
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String, UInt32

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import localization_look_around as modul  # noqa: E402
from robot_navigation import turn_area  # noqa: E402
from robot_navigation.localization_guard import (  # noqa: E402
    LOOK_AROUND_STATUS_SCHEMA,
    decode_look_around_status,
)
from robot_navigation.localization_look_around import (  # noqa: E402
    COMMAND_TOPIC,
    LookAroundStep,
    LocalizationLookAround,
)
from robot_navigation import relocalization_policy  # noqa: E402

JETZT = 1000.0
TAKT = 1.0 / modul.COMMAND_RATE_HZ
STRAHLEN = 2160
MAST = range(336, 745)         # stl27l.yaml 236..304 nativ: 56..124 Grad im Scan, hinten
LASER_TF = ((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.pi / 4),
                                 math.cos(math.pi / 4)))


# ---------------------------------------------------------------------------
#  Gespielte Welt um LookAroundStep
# ---------------------------------------------------------------------------

class Welt:
    """Eingaben je Takt (20 Hz) und eine Drehung, die dem Befehl folgt.

    Wie das Fahrtor: Ohne Befehl laenger als 0,25 s steht Amadeus.
    ``ausgang``: jeder gesendete Befehl als (Zeit, Wert); sofortige Nullen
    aus einer Eingabe stehen mit drin.
    """

    def __init__(self, *, confirmed=True, start=JETZT, **kwargs):
        self.step = LookAroundStep(confirmed=confirmed, **kwargs)
        self.now = float(start)
        self.yaw = 0.0
        self.x = 0.0
        self.window = 0
        self.ready = False
        self.estop = False
        self.ring = 0
        self.eigen = 0                 # Punkte in der gepolsterten Kontur
        self.scan_problem = None
        self.senden = {'window': True, 'ready': True, 'estop': True,
                       'scan': True, 'odom': True}
        self.folgt = 1.0
        self.blockiert = False
        self.schiebt = 0.0
        self.odom_nan = False
        self.dreht_von_hand = 0.0
        self.rate = 0.0
        self.ausgang = []
        self.sofort = []
        self.letzter_befehl = None

    def _eingabe(self, ergebnis):
        if ergebnis:
            self.sofort.append(self.now)
            self.ausgang.append((self.now, 0.0))
            self._befehl(0.0)

    def _befehl(self, wert):
        self.letzter_befehl = self.now
        self.rate = 0.0 if self.blockiert else self.folgt * wert

    def schritt(self, dt=TAKT):
        self.now += dt
        w = self.rate + self.dreht_von_hand
        self.yaw += w * dt
        self.x += self.schiebt * dt
        step = self.step
        if self.senden['window']:
            self._eingabe(step.window(self.now, self.window))
        if self.senden['ready']:
            self._eingabe(step.ready(self.now, self.ready))
        if self.senden['estop']:
            self._eingabe(step.estop(self.now, self.estop))
        if self.senden['scan']:
            if self.scan_problem is None:
                self._eingabe(step.scan(self.now, self.ring,
                                        own_points=self.eigen))
            else:
                self._eingabe(step.scan(self.now, None, self.scan_problem))
        if self.senden['odom']:
            if self.odom_nan:
                self._eingabe(step.odom(self.now, math.nan, 0.0, 0.0, 0.0, 0.0))
            else:
                self._eingabe(step.odom(self.now, self.x, 0.0, self.yaw,
                                        abs(self.schiebt), w))
        befehl = step.tick(self.now)
        if befehl is not None:
            self.ausgang.append((self.now, befehl))
            self._befehl(befehl)
        elif (self.letzter_befehl is not None
              and self.now - self.letzter_befehl > 0.25):
            self.rate = 0.0          # Fahrtor: Befehl alt -> Null
        return befehl

    def laufe(self, sekunden):
        ende = self.now + sekunden
        while self.now < ende - 1e-9:
            self.schritt()

    def bis(self, bedingung, hoechstens=40.0):
        ende = self.now + hoechstens
        while self.now < ende:
            self.schritt()
            if bedingung():
                return self.now
        raise AssertionError('Bedingung nicht erreicht')

    def vorlauf(self):
        """2 s Stillstand mit allen Eingaben, ohne Fenster."""
        self.laufe(2.0)
        assert self.ausgang == []

    def oeffne(self, nummer=1):
        self.window = nummer
        self.schritt()

    def drehbefehle(self):
        return [(t, v) for t, v in self.ausgang if v != 0.0]


def bereit_zum_drehen(**kwargs):
    welt = Welt(**kwargs)
    welt.vorlauf()
    welt.oeffne(1)
    return welt


def status(step, now=JETZT):
    return step.status(now, 1.8e9)


def keine_null_zwischen_drehbefehlen(ausgang):
    werte = [v for _, v in ausgang]
    drehen = [i for i, v in enumerate(werte) if v != 0.0]
    if not drehen:
        return True
    return all(v != 0.0 for v in werte[drehen[0]:drehen[-1] + 1])


# ---------------------------------------------------------------------------
#  Vorgaben und Vertraege
# ---------------------------------------------------------------------------

def test_vorgaben_wie_entwurf():
    assert modul.ANGULAR_SPEED == 0.15
    assert modul.STEP_ANGLE_DEG == 90.0
    assert modul.STEP_TIMEOUT_S == 18.0
    assert (modul.STALL_RATIO, modul.STALL_TIME_S, modul.STALL_STARTUP_S) == (
        0.5, 1.5, 1.0)
    assert modul.MAX_DRIFT_M == 0.04
    assert modul.SETTLE_TIME_S == 1.0
    assert modul.STOP_LEAD_DEG == 3.0
    assert modul.STOP_ZERO_S == 0.5
    assert modul.WINDOW_TIMEOUT_S == 0.5
    assert modul.COMMAND_RATE_HZ == 20.0
    assert modul.STATUS_RATE_HZ == 5.0
    step = LookAroundStep(confirmed=True)
    assert step.ring_max_points == turn_area.RING_MAX_POINTS == 3


def test_sendet_nur_auf_den_sucheingang_des_fahrtors():
    assert COMMAND_TOPIC == '/cmd_vel_localization_raw'
    quelle = inspect.getsource(modul)
    assert "'/cmd_vel'" not in quelle
    assert "'/cmd_vel_nav" not in quelle
    assert quelle.count('create_publisher(') == 2
    assert 'create_publisher(Twist, COMMAND_TOPIC, 10)' in quelle
    # Das Kommando-Thema ist kein Parameter.
    assert "parameter('command_topic'" not in quelle


def test_stillstand_wie_fahrtor_und_ablauf():
    assert relocalization_policy.STANDSTILL_LINEAR_MPS == (
        tor_modul.LOOK_AROUND_STANDSTILL_LINEAR_MPS)
    assert relocalization_policy.STANDSTILL_ANGULAR_RADPS == (
        tor_modul.LOOK_AROUND_STANDSTILL_ANGULAR_RADPS)


def test_ergebnisse_und_schema_wie_waechter():
    assert modul.STATUS_SCHEMA == LOOK_AROUND_STATUS_SCHEMA
    assert modul.LOOK_AROUND_RESULTS == relocalization_policy.LOOK_AROUND_RESULTS
    # Gruende, die der Missionsdienst in „braucht Hilfe“ zeigt (Entwurf 2.9)
    assert modul.REASON_REAR_UNSEEN == 'Bereich hinter Amadeus nicht einsehbar'
    assert modul.REASON_RING == 'Drehbereich nicht frei'
    assert modul.REASON_STALL == 'Drehen blockiert'


@pytest.mark.parametrize('confirmed', [False, True])
def test_status_liest_der_waechter_in_jedem_zustand(confirmed):
    welt = Welt(confirmed=confirmed)
    gesehen = set()

    def pruefen():
        payload = status(welt.step, welt.now)
        gelesen, fehler = decode_look_around_status(
            json.dumps(payload, ensure_ascii=False))
        assert fehler is None, (payload, fehler)
        assert gelesen['available'] is True
        assert gelesen['window'] == payload['window']
        assert gelesen['result'] == payload['result']
        gesehen.add((payload['state'], payload['result']))

    pruefen()
    welt.vorlauf()
    pruefen()
    welt.oeffne(1)
    for _ in range(400):
        welt.schritt()
        pruefen()
    welt.window = 0
    welt.laufe(1.0)
    pruefen()
    if confirmed:
        assert {'waiting', 'turning', 'stopping', 'settling'} <= {
            zustand for zustand, _ in gesehen} | {'waiting'}
        assert ('idle', 'turned') in gesehen
    else:
        assert gesehen <= {('idle', None), ('idle', 'declined')}
        assert ('idle', 'declined') in gesehen


def test_status_schluessel():
    payload = status(LookAroundStep(confirmed=False))
    assert set(payload) == {
        'schema_version', 'ok', 'available', 'rear_unseen_confirmed', 'state',
        'window', 'turned_deg', 'ring_points', 'result', 'reason',
        'estop_latched', 'pushed', 'time'}
    assert payload['window'] == 0 and payload['result'] is None
    assert payload['pushed'] == 0
    assert payload['ok'] is False and payload['available'] is True


@pytest.mark.parametrize('kwargs,fehler', [
    ({'confirmed': 'ja'}, 'rear_unseen_confirmed'),
    ({'confirmed': 1}, 'rear_unseen_confirmed'),
    ({'confirmed': True, 'angular_speed': 0.2}, 'Heckecke'),
    ({'confirmed': True, 'angular_speed': 0.0}, 'angular_speed'),
    ({'confirmed': True, 'angular_speed': math.nan}, 'angular_speed'),
    ({'confirmed': True, 'step_angle_deg': 3.0}, 'step_angle_deg'),
    ({'confirmed': True, 'step_angle_deg': 400.0}, 'step_angle_deg'),
    ({'confirmed': True, 'stall_ratio': 1.0}, 'stall_ratio'),
    ({'confirmed': True, 'stall_time_s': -1.0}, 'stall_time_s'),
    ({'confirmed': True, 'max_drift_m': 0.0}, 'max_drift_m'),
    ({'confirmed': True, 'step_timeout_s': True}, 'step_timeout_s'),
    ({'confirmed': True, 'ring_max_points': -1}, 'ring_max_points'),
])
def test_ungueltige_grenzen(kwargs, fehler):
    with pytest.raises(ValueError, match=fehler):
        LookAroundStep(**kwargs)


def test_hoechste_drehrate_wie_grenze_fuer_blinde_bewegung():
    grenze = (tor_modul.LOOK_AROUND_BLIND_SPEED_MPS
              / tor_modul.LOOK_AROUND_REAR_CORNER_M)
    LookAroundStep(confirmed=True, angular_speed=grenze)
    with pytest.raises(ValueError, match='Heckecke'):
        LookAroundStep(confirmed=True, angular_speed=grenze * 1.001)


# ---------------------------------------------------------------------------
#  Ohne Bestaetigung
# ---------------------------------------------------------------------------

def test_ohne_bestaetigung_jedes_fenster_abgelehnt():
    welt = Welt(confirmed=False)
    welt.vorlauf()
    for nummer in (1, 2, 3, 7):
        welt.window = nummer
        welt.schritt()
        payload = status(welt.step, welt.now)
        assert payload['window'] == nummer
        assert payload['result'] == 'declined'
        assert payload['reason'] == 'Bereich hinter Amadeus nicht einsehbar'
        assert payload['state'] == 'idle'
        welt.laufe(5.0)
    assert welt.ausgang == []
    assert welt.step.commanding is False


def test_ohne_bestaetigung_auch_bei_notaus_und_ring_derselbe_grund():
    welt = Welt(confirmed=False)
    welt.ring = 20
    welt.estop = True
    welt.vorlauf()
    welt.oeffne(1)
    assert status(welt.step)['reason'] == modul.REASON_REAR_UNSEEN
    assert welt.ausgang == []


# ---------------------------------------------------------------------------
#  Ablauf mit Bestaetigung
# ---------------------------------------------------------------------------

def test_ziel_90_grad_erst_null_dann_schweigen():
    welt = bereit_zum_drehen()
    start = welt.now
    welt.bis(lambda: welt.step.result is not None, hoechstens=20.0)
    payload = status(welt.step, welt.now)
    assert payload['result'] == 'turned' and payload['window'] == 1
    assert payload['reason'] is None
    # Schritt 90 Grad +/- 10 (Befehl endet 3 Grad vorher, Nachlauf hier 0)
    assert 86.9 <= payload['turned_deg'] <= 90.0
    assert 80.0 <= math.degrees(welt.yaw) <= 100.0
    # Schrittdauer hoechstens 12 s (Szenario wf_umsehen)
    assert welt.now - start <= 12.0
    drehen = welt.drehbefehle()
    assert drehen and all(v == modul.ANGULAR_SPEED for _, v in drehen)
    assert keine_null_zwischen_drehbefehlen(welt.ausgang)
    # Nach dem letzten Drehbefehl: 0,5 s Nullen, dann nichts mehr
    letzter = drehen[-1][0]
    nullen = [t for t, v in welt.ausgang if v == 0.0]
    assert nullen and all(t > letzter for t in nullen)
    assert nullen[-1] - nullen[0] == pytest.approx(
        modul.STOP_ZERO_S - TAKT, abs=TAKT + 1e-9)
    assert welt.ausgang[-1][1] == 0.0
    anzahl = len(welt.ausgang)
    welt.laufe(10.0)
    assert len(welt.ausgang) == anzahl
    # Jeder Befehl ist fuer das Fahrtor reines Drehen in dessen Grenze.
    for _, wert in welt.ausgang:
        assert tor_modul.look_around_values_valid(
            (0.0, 0.0, 0.0, 0.0, 0.0, wert), 0.15)


def test_turned_erst_nach_stillstand():
    """Nach den Nullen: turned erst nach 1,0 s Stillstand laut /odom."""
    welt = bereit_zum_drehen()
    welt.bis(lambda: welt.step.state == 'stopping', hoechstens=20.0)
    stillstand = welt.now                # ab der ersten Null steht die Welt
    welt.bis(lambda: welt.step.state == 'settling', hoechstens=2.0)
    # Nachlauf: dreht nach den Nullen noch 0,8 s weiter (von Hand gespielt)
    welt.dreht_von_hand = 0.05
    welt.laufe(0.8)
    welt.dreht_von_hand = 0.0
    stillstand = welt.now
    welt.bis(lambda: welt.step.result is not None, hoechstens=5.0)
    assert welt.now - stillstand >= modul.SETTLE_TIME_S - TAKT
    assert welt.step.result == 'turned'


def test_wartet_auf_stillstand_vor_dem_ersten_befehl():
    welt = Welt()
    welt.dreht_von_hand = 0.05          # noch in Bewegung
    welt.vorlauf()
    welt.oeffne(1)
    welt.laufe(3.0)
    assert welt.ausgang == []
    assert welt.step.state == 'waiting'
    welt.dreht_von_hand = 0.0
    stillstand = welt.now
    welt.bis(lambda: welt.ausgang, hoechstens=3.0)
    assert welt.ausgang[0][0] - stillstand >= modul.SETTLE_TIME_S - TAKT


def test_steht_nicht_still_abgelehnt():
    welt = Welt()
    welt.dreht_von_hand = 0.05
    welt.vorlauf()
    welt.oeffne(1)
    welt.bis(lambda: welt.step.result is not None, hoechstens=25.0)
    assert status(welt.step)['result'] == 'declined'
    assert welt.step.reason == modul.REASON_NOT_STILL
    assert welt.ausgang == []


def _vorpruefung_estop_nie(welt):
    welt.senden['estop'] = False


def _vorpruefung_estop_alt(welt):
    welt.senden['estop'] = False
    welt.laufe(1.5)


@pytest.mark.parametrize('stoerung,grund', [
    (lambda w: setattr(w, 'estop', True), modul.REASON_ESTOP),
    (_vorpruefung_estop_alt, modul.REASON_ESTOP_STALE),
    (lambda w: setattr(w, 'ready', True), modul.REASON_READY),
    (lambda w: (w.senden.__setitem__('ready', False), w.laufe(1.5)),
     modul.REASON_READY_STALE),
    (lambda w: (w.senden.__setitem__('scan', False), w.laufe(1.0)),
     modul.REASON_SCAN_STALE),
    (lambda w: (setattr(w, 'scan_problem', modul.SCAN_IMPLAUSIBLE),
                w.laufe(1.0)), modul.SCAN_IMPLAUSIBLE),
    (lambda w: (setattr(w, 'scan_problem', modul.LASER_POSE_UNKNOWN),
                w.laufe(1.0)), modul.LASER_POSE_UNKNOWN),
    (lambda w: setattr(w, 'ring', 4), modul.REASON_RING),
    (lambda w: setattr(w, 'ring', 40), modul.REASON_RING),
    (lambda w: (w.senden.__setitem__('odom', False), w.laufe(0.7)),
     modul.REASON_ODOM_STALE),
])
def test_vorpruefung_je_grund_ohne_fahrbefehl(stoerung, grund):
    welt = Welt()
    welt.vorlauf()
    stoerung(welt)
    welt.oeffne(1)
    welt.laufe(3.0)
    payload = status(welt.step, welt.now)
    assert payload['window'] == 1
    assert payload['result'] == 'declined'
    assert payload['reason'] == grund
    assert welt.ausgang == []
    assert welt.step.state == 'idle'


def test_vorpruefung_ohne_jede_eingabe():
    step = LookAroundStep(confirmed=True)
    assert step.window(JETZT, 1) is False
    assert step.result == 'declined'
    assert step.reason == modul.REASON_ESTOP_STALE
    assert step.tick(JETZT) is None


def test_drei_punkte_frei_vier_nicht():
    welt = Welt()
    welt.ring = 3
    welt.vorlauf()
    welt.oeffne(1)
    assert welt.drehbefehle()
    welt.ring = 4
    welt.schritt()
    assert welt.step.result == 'aborted'
    assert welt.step.reason == modul.REASON_RING


def test_ring_waehrend_der_wartezeit_abgelehnt():
    welt = Welt()
    welt.dreht_von_hand = 0.05
    welt.vorlauf()
    welt.oeffne(1)
    welt.laufe(0.5)
    welt.ring = 5
    welt.schritt()
    assert welt.step.result == 'declined'
    assert welt.step.reason == modul.REASON_RING
    assert welt.ausgang == []


def test_gegenstand_im_polster_abgelehnt_und_im_drehen_abgebrochen():
    """Gegenpruefung bau/umsehen, Befund 1: mehr als 3 Punkte in der
    gepolsterten Kontur (etwas 0..2 cm neben der echten Kontur) sind nicht
    frei, wie beim Start im Pruefwerkzeug; bis 3 (Halter, Kabel) frei."""
    welt = Welt()
    welt.eigen = 4
    welt.vorlauf()
    welt.oeffne(1)
    welt.laufe(1.5)
    assert welt.step.result == 'declined'
    assert welt.step.reason == modul.REASON_RING
    assert welt.ausgang == []
    welt = Welt()
    welt.eigen = 3
    welt.vorlauf()
    welt.oeffne(1)
    welt.laufe(1.5)
    assert welt.drehbefehle()
    welt.eigen = 4
    welt.schritt()
    assert welt.step.result == 'aborted'
    assert welt.step.reason == modul.REASON_RING
    assert welt.sofort == [welt.now] and welt.ausgang[-1] == (welt.now, 0.0)


@pytest.mark.parametrize('eigen', [-1, True, 1.0, None, '0'])
def test_kontur_nicht_zaehlbar_erneuert_den_scan_nicht(eigen):
    step = LookAroundStep(confirmed=True)
    assert step.scan(JETZT, 0, own_points=0) is False
    assert step._scan_time == JETZT and step.own_points == 0
    assert step.scan(JETZT + 0.1, 0, own_points=eigen) is False
    assert step._scan_time == JETZT
    assert step._scan_problem == modul.RING_UNCOUNTABLE


def test_grenze_der_kontur_wie_beim_start():
    assert LookAroundStep(confirmed=True).own_max_points == turn_area.OWN_MAX_POINTS
    for falsch in (-1, True, 1.5, None):
        with pytest.raises(ValueError, match='own_max_points'):
            LookAroundStep(confirmed=True, own_max_points=falsch)


def _abbruch_sofort(feld, wert):
    def stoeren(welt):
        setattr(welt, feld, wert)
    return stoeren


@pytest.mark.parametrize('stoerung,grund,sofort', [
    (_abbruch_sofort('estop', True), modul.REASON_ESTOP, True),
    (_abbruch_sofort('ready', True), modul.REASON_READY, True),
    (_abbruch_sofort('window', 0), modul.REASON_WINDOW_CLOSED, True),
    (_abbruch_sofort('ring', 4), modul.REASON_RING, True),
    (_abbruch_sofort('odom_nan', True), modul.REASON_ODOM_INVALID, True),
    (_abbruch_sofort('schiebt', 0.05), modul.REASON_DRIFT, True),
    (lambda w: w.senden.__setitem__('window', False),
     modul.REASON_WINDOW_STALE, False),
    (lambda w: w.senden.__setitem__('scan', False),
     modul.REASON_SCAN_STALE, False),
    (lambda w: setattr(w, 'scan_problem', modul.SCAN_IMPLAUSIBLE),
     modul.SCAN_IMPLAUSIBLE, False),
    (lambda w: w.senden.__setitem__('odom', False),
     modul.REASON_ODOM_STALE, False),
    (lambda w: w.senden.__setitem__('estop', False),
     modul.REASON_ESTOP_STALE, False),
    (lambda w: w.senden.__setitem__('ready', False),
     modul.REASON_READY_STALE, False),
    (_abbruch_sofort('blockiert', True), modul.REASON_STALL, False),
])
def test_abbruch_je_grund_erst_null_dann_schweigen(stoerung, grund, sofort):
    welt = bereit_zum_drehen()
    welt.laufe(3.0)
    assert welt.step.state == 'turning'
    vorher = len(welt.ausgang)
    stoerung(welt)
    welt.bis(lambda: welt.step.result is not None, hoechstens=5.0)
    assert welt.step.result == 'aborted'
    assert welt.step.reason == grund
    if sofort:
        assert welt.sofort, 'keine sofortige Null'
    # Ab dem Abbruch nur noch Nullen, 0,5 s lang, dann Schweigen.
    welt.laufe(5.0)
    danach = [v for _, v in welt.ausgang[vorher:]]
    erste_null = danach.index(0.0)
    assert all(v == 0.0 for v in danach[erste_null:])
    assert len(danach) - erste_null <= int(modul.STOP_ZERO_S / TAKT) + 2
    anzahl = len(welt.ausgang)
    welt.laufe(5.0)
    assert len(welt.ausgang) == anzahl
    assert keine_null_zwischen_drehbefehlen(welt.ausgang)


def test_blockiert_von_anfang_an_nach_2_5_s():
    welt = Welt()
    welt.blockiert = True
    welt.vorlauf()
    welt.oeffne(1)
    erster = welt.drehbefehle()[0][0]
    welt.bis(lambda: welt.step.result is not None, hoechstens=5.0)
    dauer = welt.now - erster
    assert modul.STALL_STARTUP_S + modul.STALL_TIME_S - 1e-9 <= dauer <= 2.5 + 2 * TAKT
    assert welt.step.reason == modul.REASON_STALL


def test_beruehrung_mitten_im_schritt_abbruch_binnen_1_5_s():
    welt = bereit_zum_drehen()
    welt.laufe(4.0)
    welt.blockiert = True
    welt.rate = 0.0
    beruehrung = welt.now
    welt.bis(lambda: welt.step.result is not None, hoechstens=3.0)
    assert welt.step.reason == modul.REASON_STALL
    assert welt.now - beruehrung <= modul.STALL_TIME_S + 2 * TAKT


def test_langsames_drehen_unter_der_haelfte_ist_blockiert():
    welt = Welt()
    welt.folgt = 0.45                   # 0,0675 rad/s < 0,075
    welt.vorlauf()
    welt.oeffne(1)
    welt.bis(lambda: welt.step.result is not None, hoechstens=5.0)
    assert welt.step.reason == modul.REASON_STALL


def test_langsames_drehen_ueber_der_haelfte_endet_an_der_frist():
    welt = Welt()
    welt.folgt = 0.55                   # 0,0825 rad/s: 87 Grad in 18,4 s
    welt.vorlauf()
    welt.oeffne(1)
    erster = welt.drehbefehle()[0][0]
    welt.bis(lambda: welt.step.result is not None, hoechstens=25.0)
    assert welt.step.result == 'aborted'
    assert welt.step.reason == modul.REASON_TIMEOUT
    assert welt.now - erster == pytest.approx(modul.STEP_TIMEOUT_S, abs=2 * TAKT)


def test_anlauf_mit_rampe_ist_nicht_blockiert():
    """Raeder folgen erst nach 0,6 s (Rampe und Verzug): kein Abbruch."""
    welt = Welt()
    welt.vorlauf()
    welt.oeffne(1)
    erster = welt.drehbefehle()[0][0]
    welt.blockiert = True
    welt.rate = 0.0
    welt.bis(lambda: welt.now - erster >= 0.6, hoechstens=1.0)
    welt.blockiert = False
    welt.bis(lambda: welt.step.result is not None, hoechstens=20.0)
    assert welt.step.result == 'turned'


def test_drehen_von_hand_gegen_die_richtung_ist_blockiert():
    welt = bereit_zum_drehen()
    welt.laufe(3.0)
    welt.dreht_von_hand = -0.2
    welt.bis(lambda: welt.step.result is not None, hoechstens=3.0)
    assert welt.step.reason == modul.REASON_STALL


# ---------------------------------------------------------------------------
#  Freigabe, NOT-AUS, Fenster-Nummern, Leerlauf
# ---------------------------------------------------------------------------

def test_freigabe_beendet_sofort_mit_null():
    welt = bereit_zum_drehen()
    welt.laufe(2.0)
    step = welt.step
    assert step.state == 'turning'
    assert step.ready(welt.now, True) is True
    assert step.result == 'aborted' and step.reason == modul.REASON_READY
    assert step.tick(welt.now + TAKT) == 0.0
    assert step.estop_latched is False


def test_freigabe_in_der_wartezeit_ohne_befehl():
    welt = Welt()
    welt.dreht_von_hand = 0.05
    welt.vorlauf()
    welt.oeffne(1)
    assert welt.step.ready(welt.now, True) is False
    assert welt.step.result == 'declined'
    assert welt.step.reason == modul.REASON_READY
    assert welt.ausgang == []


def test_notaus_merkt_sich_den_verlust_bis_zur_freigabe():
    welt = bereit_zum_drehen()
    welt.laufe(2.0)
    welt.estop = True
    welt.schritt()
    assert welt.step.result == 'aborted' and welt.step.reason == modul.REASON_ESTOP
    assert welt.step.estop_latched is True
    assert status(welt.step)['estop_latched'] is True
    welt.laufe(2.0)
    welt.estop = False                   # geloest
    welt.window = 0
    welt.laufe(2.0)
    welt.oeffne(2)
    welt.laufe(3.0)
    assert status(welt.step)['window'] == 2
    assert welt.step.result == 'declined'
    assert welt.step.reason == modul.REASON_ESTOP_LATCHED
    drehen = len(welt.drehbefehle())
    # Freigabe: neuer Verlust, Umsehen wieder moeglich
    welt.ready = True
    welt.window = 0
    welt.laufe(1.0)
    assert welt.step.estop_latched is False
    welt.ready = False
    welt.laufe(1.5)
    welt.oeffne(3)
    welt.laufe(1.0)
    assert len(welt.drehbefehle()) > drehen
    assert welt.step.state == 'turning'


def test_notaus_im_leerlauf_waehrend_eines_verlusts_merkt_sich():
    welt = Welt()
    welt.vorlauf()
    welt.estop = True
    welt.schritt()
    assert welt.step.estop_latched is True
    welt.estop = False
    welt.laufe(1.0)
    welt.oeffne(1)
    assert welt.step.reason == modul.REASON_ESTOP_LATCHED
    assert welt.ausgang == []


def test_notaus_bei_freigegebener_lage_merkt_sich_nicht():
    welt = Welt()
    welt.ready = True
    welt.vorlauf()
    welt.estop = True
    welt.schritt()
    assert welt.step.estop_latched is False
    welt.estop = False
    welt.ready = False
    welt.laufe(1.5)
    welt.oeffne(1)
    assert welt.drehbefehle()


def test_jede_fenster_nummer_nur_einmal():
    welt = bereit_zum_drehen()
    welt.bis(lambda: welt.step.result == 'turned', hoechstens=20.0)
    anzahl = len(welt.ausgang)
    # dieselbe Nummer weiter (5 Hz), dann zu und wieder dieselbe
    welt.laufe(3.0)
    welt.window = 0
    welt.laufe(1.0)
    welt.window = 1
    welt.laufe(3.0)
    assert len(welt.ausgang) == anzahl
    assert status(welt.step)['window'] == 1
    assert welt.step.result == 'turned'
    # kleinere Nummer (Waechter neu gestartet): nie bearbeitet
    welt.window = 0
    welt.laufe(1.0)
    welt.oeffne(2)
    welt.bis(lambda: welt.step.result == 'turned' and welt.step.status_window == 2,
             hoechstens=20.0)
    anzahl = len(welt.ausgang)
    welt.window = 0
    welt.laufe(1.0)
    welt.window = 1
    welt.laufe(3.0)
    assert len(welt.ausgang) == anzahl
    assert status(welt.step)['window'] == 2


def test_neues_fenster_waehrend_eines_schritts():
    welt = bereit_zum_drehen()
    welt.laufe(3.0)
    welt.window = 2
    welt.schritt()
    assert welt.sofort
    assert status(welt.step)['window'] == 1
    assert welt.step.result == 'aborted'
    assert welt.step.reason == modul.REASON_WINDOW_CLOSED
    # Nach den Nullen (0,5 s) und 1,0 s Stillstand: Fenster 2 dreht.
    welt.laufe(0.6)
    assert welt.step.status_window == 2
    welt.bis(lambda: welt.step.result == 'turned', hoechstens=20.0)


def test_im_leerlauf_sendet_der_knoten_nichts():
    welt = Welt()
    welt.laufe(60.0)
    welt.ring = 20
    welt.estop = True
    welt.laufe(5.0)
    welt.estop = False
    welt.ready = True
    welt.laufe(5.0)
    assert welt.ausgang == []
    assert welt.sofort == []


def test_keine_null_zwischen_drehbefehlen_bei_meldungen_mit_5_hz():
    """Waechter und Missionsdienst melden fuenfmal je Sekunde: keine Null."""
    welt = bereit_zum_drehen()
    for _ in range(150):
        welt.schritt()
        welt.step.ready(welt.now, False)
        welt.step.window(welt.now, 1)
        welt.step.estop(welt.now, False)
        welt.step.scan(welt.now, 3)
    welt.bis(lambda: welt.step.result is not None, hoechstens=20.0)
    assert welt.step.result == 'turned'
    # Die einzige sofortige Null ist die am Ziel (aus der Odometrie).
    letzter = welt.drehbefehle()[-1][0]
    assert len(welt.sofort) <= 1 and all(t > letzter for t in welt.sofort)
    assert keine_null_zwischen_drehbefehlen(welt.ausgang)


def test_drehung_ueber_die_halbe_umdrehung_wird_richtig_gezaehlt():
    welt = Welt(step_angle_deg=200.0, step_timeout_s=60.0)
    welt.yaw = 3.0                       # Start nahe +pi
    welt.vorlauf()
    welt.oeffne(1)
    welt.bis(lambda: welt.step.result is not None, hoechstens=40.0)
    assert welt.step.result == 'turned'
    assert 196.9 <= status(welt.step)['turned_deg'] <= 200.0


# ---------------------------------------------------------------------------
#  ROS-Huelle mit echtem __init__ (nur lokal, eigene Testdomaene)
# ---------------------------------------------------------------------------

class Aufnahme:
    def __init__(self):
        self.nachrichten = []

    def publish(self, message):
        self.nachrichten.append(message)


class Zeit:
    def __init__(self, now=JETZT):
        self.now = float(now)

    def monotonic(self):
        return self.now

    def time(self):
        return 1.8e9 + self.now


class _Log:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append(
            (level, str(message)))


@pytest.fixture
def echter_knoten(monkeypatch):
    import rclpy
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1'
    assert os.environ.get('ROS_DOMAIN_ID', '0') not in ('', '0')
    knoten = []
    log = _Log()
    monkeypatch.setattr(LocalizationLookAround, 'get_logger', lambda self: log)

    def starten(*parameters):
        args = ['--ros-args']
        for parameter in parameters:
            args += ['-p', parameter]
        rclpy.init(args=args)
        node = LocalizationLookAround()
        knoten.append(node)
        return node

    starten.log = log
    yield starten
    for node in knoten:
        node.destroy_node()
    if rclpy.ok():
        rclpy.shutdown()


def _themen(entities):
    return sorted((e.topic_name, e.msg_type.__name__) for e in entities
                  if e.topic_name not in ('/rosout', '/parameter_events'))


EMPFAENGER = [
    ('/localization/look_around_window', 'UInt32'),
    ('/localization/ready', 'Bool'),
    ('/odom', 'Odometry'),
    ('/safety/estop', 'Bool'),
    ('/scan_normiert', 'LaserScan'),
    ('/tf', 'TFMessage'),
    ('/tf_static', 'TFMessage'),
]
PARAMETER = {
    'rear_unseen_confirmed': False, 'angular_speed': 0.15,
    'step_angle_deg': 90.0, 'step_timeout_s': 18.0, 'stall_ratio': 0.5,
    'stall_time_s': 1.5, 'stall_startup_s': 1.0, 'max_drift_m': 0.04,
    'settle_time_s': 1.0,
    'window_topic': '/localization/look_around_window',
    'status_topic': '/localization/look_around_json',
    'scan_topic': '/scan_normiert', 'odom_topic': '/odom',
    'ready_topic': '/localization/ready', 'estop_topic': '/safety/estop',
    'scan_frame': 'laser_frame', 'scan_min_valid_points': 50,
    'base_frame': 'base_link',
    # kurze Schritte vorwaerts (test_umsehen_schritt_vor.py): Vorgabe aus
    'forward_step': False,
}


def test_echter_knoten_ohne_bestaetigung_kein_sender_fuer_fahrbefehle(echter_knoten):
    node = echter_knoten()
    assert node.get_name() == 'localization_look_around'
    assert node._command_publisher is None
    assert _themen(node.publishers) == [
        ('/localization/look_around_json', 'String')]
    assert _themen(node.subscriptions) == EMPFAENGER
    for name, wert in PARAMETER.items():
        assert node.get_parameter(name).value == wert, name
        assert node.describe_parameter(name).read_only is True, name
    names = {name for name in node._parameters
             if name not in ('use_sim_time', 'start_type_description_service')}
    assert names == set(PARAMETER)
    assert sorted(round(t.timer_period_ns / 1e9, 3) for t in node.timers) == [
        0.05, 0.2]
    assert any(modul.START_LOG_UNCONFIRMED in line
               for _, line in echter_knoten.log.lines)
    # ROS-Mindeststeigung: Kontrollwert der Testdomaene
    assert modul.ROOM_SCAN_MIN_VALID_POINTS == tor_modul.ROOM_SCAN_MIN_VALID_POINTS


def test_echter_knoten_mit_bestaetigung_genau_ein_sender(echter_knoten):
    node = echter_knoten('rear_unseen_confirmed:=true')
    assert node.step.confirmed is True
    assert _themen(node.publishers) == [
        ('/cmd_vel_localization_raw', 'Twist'),
        ('/localization/look_around_json', 'String')]
    assert _themen(node.subscriptions) == EMPFAENGER
    estop = [s for s in node.subscriptions if s.topic_name == '/safety/estop']
    assert estop[0].qos_profile.durability.name == 'TRANSIENT_LOCAL'
    assert any(modul.START_LOG_CONFIRMED in line
               for _, line in echter_knoten.log.lines)


def test_echter_knoten_lehnt_aenderung_zur_laufzeit_ab(echter_knoten):
    from rclpy.parameter import Parameter
    node = echter_knoten('rear_unseen_confirmed:=false')
    for name, wert in (('rear_unseen_confirmed', True),
                       ('angular_speed', 0.1), ('window_topic', '/anders')):
        result, = node.set_parameters([Parameter(name, value=wert)])
        assert result.successful is False, name
    assert node.step.confirmed is False
    assert node._command_publisher is None


@pytest.mark.parametrize('parameters,fehler', [
    (('rear_unseen_confirmed:=true', 'angular_speed:=0.2'), 'Heckecke'),
    (('step_angle_deg:=2.0',), 'step_angle_deg'),
    (('stall_ratio:=1.5',), 'stall_ratio'),
    (("window_topic:=' '",), 'window_topic'),
    (('scan_min_valid_points:=0',), 'scan_min_valid_points'),
    (('rear_unseen_confirmed:=ja',), None),
])
def test_echter_knoten_startet_nicht(echter_knoten, parameters, fehler):
    from rclpy.exceptions import InvalidParameterTypeException
    if fehler is None:
        with pytest.raises((InvalidParameterTypeException, ValueError)):
            echter_knoten(*parameters)
    else:
        with pytest.raises(ValueError, match=fehler):
            echter_knoten(*parameters)


def _scan(ranges=None, frame='laser_frame'):
    if ranges is None:
        ranges = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    scan = LaserScan()
    scan.header.frame_id = frame
    scan.angle_min = 0.0
    scan.angle_max = 2.0 * math.pi
    scan.angle_increment = 2.0 * math.pi / STRAHLEN
    scan.range_min = 0.02
    scan.range_max = 25.0
    scan.ranges = [float(value) for value in ranges]
    return scan


def _odom(yaw=0.0, w=0.0):
    message = Odometry()
    message.pose.pose.orientation.z = math.sin(yaw / 2.0)
    message.pose.pose.orientation.w = math.cos(yaw / 2.0)
    message.twist.twist.angular.z = float(w)
    return message


def _huelle(node, monkeypatch):
    zeit = Zeit()
    monkeypatch.setattr(modul, 'time', zeit)
    befehle = Aufnahme()
    stati = Aufnahme()
    if node._command_publisher is not None:
        node._command_publisher = befehle
    node._status_publisher = stati
    node._laser_pose = turn_area.laser_transform(LASER_TF)
    return zeit, befehle, stati


def _eingaben(node, zeit, *, window=0, ready=False, estop=False, ranges=None,
              yaw=0.0, w=0.0):
    node._on_window(UInt32(data=window))
    node._on_ready(Bool(data=ready))
    node._on_estop(Bool(data=estop))
    node._on_scan(_scan(ranges))
    node._on_odom(_odom(yaw, w))


def test_huelle_dreht_und_notaus_sendet_sofort_null(echter_knoten, monkeypatch):
    node = echter_knoten('rear_unseen_confirmed:=true')
    zeit, befehle, stati = _huelle(node, monkeypatch)
    for _ in range(30):
        zeit.now += TAKT
        _eingaben(node, zeit)
        node._on_tick()
    assert befehle.nachrichten == []
    zeit.now += TAKT
    _eingaben(node, zeit, window=1)
    node._on_tick()
    assert [m.angular.z for m in befehle.nachrichten] == [0.15]
    gelesen, fehler = decode_look_around_status(stati.nachrichten[-1].data)
    assert fehler is None and gelesen['window'] == 1 and gelesen['result'] is None
    for _ in range(20):
        zeit.now += TAKT
        _eingaben(node, zeit, window=1, yaw=0.0075, w=0.15)
        node._on_tick()
    assert all(m.angular.z == 0.15 for m in befehle.nachrichten)
    for m in befehle.nachrichten:
        assert (m.linear.x, m.linear.y, m.linear.z, m.angular.x, m.angular.y) == (
            0.0, 0.0, 0.0, 0.0, 0.0)
    anzahl = len(befehle.nachrichten)
    zeit.now += 0.01
    node._on_estop(Bool(data=True))
    # sofort eine Null, ohne auf den Takt zu warten
    assert len(befehle.nachrichten) == anzahl + 1
    assert befehle.nachrichten[-1].angular.z == 0.0
    gelesen, _ = decode_look_around_status(stati.nachrichten[-1].data)
    assert gelesen['result'] == 'aborted'
    assert gelesen['reason'] == modul.REASON_ESTOP
    assert gelesen['estop_latched'] is True


def test_huelle_ohne_bestaetigung_lehnt_ab_und_sendet_nie(echter_knoten, monkeypatch):
    node = echter_knoten()
    zeit, _befehle, stati = _huelle(node, monkeypatch)
    gesendet = []
    monkeypatch.setattr(node, '_send', lambda wert: gesendet.append(wert))
    for nummer in (0, 0, 0, 1, 1, 2):
        zeit.now += 0.2
        _eingaben(node, zeit, window=nummer)
        node._on_tick()
    assert gesendet == []
    gelesen, fehler = decode_look_around_status(stati.nachrichten[-1].data)
    assert fehler is None
    assert gelesen['window'] == 2 and gelesen['result'] == 'declined'
    assert gelesen['reason'] == 'Bereich hinter Amadeus nicht einsehbar'
    assert gelesen['available'] is True


def test_huelle_scan_falscher_rahmen_und_ring(echter_knoten, monkeypatch):
    node = echter_knoten('rear_unseen_confirmed:=true')
    zeit, befehle, _stati = _huelle(node, monkeypatch)
    node._on_scan(_scan(frame='anders'))
    assert node.step._scan_problem == modul.SCAN_IMPLAUSIBLE
    nah = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    for index in range(0, 10):           # 10 Strahlen 0,40 m links von base_link
        nah[index] = 0.40
    node._on_scan(_scan(nah))
    assert node.step.ring_points == 10
    node._on_scan(_scan())
    assert node.step.ring_points == 0
    node._laser_pose = None              # TF fehlt
    node._on_scan(_scan())
    assert node.step._scan_problem == modul.LASER_POSE_UNKNOWN
    assert befehle.nachrichten == []


def _scan_mit_gegenstand(y, x0=0.05, x1=0.15):
    """Wie test_umsehen_tor.scan_mit_gegenstand: Gegenstand auf der Linie y
    (base_link) von x0 bis x1; y 0,245 liegt im Polster neben der Flanke."""
    lx, ly = LASER_TF[0][0], LASER_TF[0][1]
    ranges = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    treffer = 0
    for index in range(STRAHLEN):
        if index in MAST:
            continue
        richtung = index * 2.0 * math.pi / STRAHLEN + math.pi / 2.0
        sinus = math.sin(richtung)
        if abs(sinus) < 1e-6:
            continue
        r = (y - ly) / sinus
        if r > 0.02 and x0 <= lx + r * math.cos(richtung) <= x1:
            ranges[index] = r
            treffer += 1
    return ranges, treffer


def test_huelle_gegenstand_im_polster_lehnt_ab(echter_knoten, monkeypatch):
    """Gegenpruefung bau/umsehen, Befund 1: 1,5 cm neben der echten linken
    Flanke liegt ein Gegenstand in der gepolsterten Kontur, nicht im Ring;
    der Knoten lehnt das Fenster mit „Drehbereich nicht frei“ ab."""
    node = echter_knoten('rear_unseen_confirmed:=true')
    zeit, befehle, stati = _huelle(node, monkeypatch)
    nah, treffer = _scan_mit_gegenstand(0.245)
    assert treffer > turn_area.OWN_MAX_POINTS
    node._on_scan(_scan(nah))
    assert node.step.own_points == treffer and node.step.ring_points == 0
    for _ in range(30):
        zeit.now += TAKT
        _eingaben(node, zeit, ranges=nah)
        node._on_tick()
    zeit.now += TAKT
    _eingaben(node, zeit, window=1, ranges=nah)
    node._on_tick()
    assert befehle.nachrichten == []
    gelesen, fehler = decode_look_around_status(stati.nachrichten[-1].data)
    assert fehler is None
    assert gelesen['window'] == 1 and gelesen['result'] == 'declined'
    assert gelesen['reason'] == modul.REASON_RING
    # Gegenprobe: Gegenstand weg, das naechste Fenster dreht
    for _ in range(30):
        zeit.now += TAKT
        _eingaben(node, zeit)
        node._on_tick()
    zeit.now += TAKT
    _eingaben(node, zeit, window=2)
    node._on_tick()
    assert node.step.own_points == 0
    assert [m.angular.z for m in befehle.nachrichten] == [0.15]


# ---------------------------------------------------------------------------
#  Knoten und Fahrtor zusammen (Tor wie test_umsehen_tor.make_gate)
# ---------------------------------------------------------------------------

def _mit_tor(monkeypatch, *, gate_window=1):
    import test_umsehen_tor as T
    uhr = T.Uhr(JETZT)
    monkeypatch.setattr(tor_modul, 'time', uhr)
    gate, output, _log = T.make_gate(uhr, window=gate_window,
                                     standing_for=None)
    gate._look_around_command_time = None
    return T, uhr, gate, output


def test_knoten_und_fahrtor_ein_schritt_ohne_null_im_fenster(monkeypatch):
    T, uhr, gate, output = _mit_tor(monkeypatch)
    step = LookAroundStep(confirmed=True)
    yaw = 0.0
    rate = 0.0
    fenster = 0
    modi = []
    ausgang = []

    def takt(window):
        nonlocal yaw
        uhr.now += TAKT
        yaw += rate * TAKT
        gate._on_localization(Bool(data=False))
        gate._on_status(String(data=json.dumps(T.IDLE)))
        gate._on_estop(Bool(data=False))
        gate._on_look_around_window(UInt32(data=window))
        gate._on_explore_scan(T.laser_scan())
        gate._on_odom(T.odom(yaw=yaw, w=rate))
        nullen = [step.window(uhr.now, window), step.ready(uhr.now, False),
                  step.estop(uhr.now, False), step.scan(uhr.now, 0),
                  step.odom(uhr.now, 0.0, 0.0, yaw, 0.0, rate)]
        for null in nullen:
            if null:
                gate._on_search_command(T.twist())
        befehl = step.tick(uhr.now)
        if befehl is not None:
            gate._on_search_command(T.twist(angular_z=befehl))
        start = len(output)
        gate._publish()
        modi.append(gate._mode)
        ausgang.extend(output[start:])
        return output[-1].angular.z if output else 0.0

    # 2 s Stillstand ohne Fenster, dann oeffnet der Waechter Fenster 1
    for _ in range(40):
        rate = takt(0)
    assert all(m == 'blocked' for m in modi)
    fenster = 1
    for _ in range(400):
        rate = takt(fenster)
        if step.result is not None:
            break
    assert step.result == 'turned' and step.status_window == 1
    assert LOOK_AROUND_MODE_TOR in modi
    werte = [m.angular.z for m in ausgang]
    drehen = [i for i, v in enumerate(werte) if v != 0.0]
    assert drehen
    # Auf /cmd_vel_nav steht zwischen erstem und letztem Drehbefehl keine Null
    assert all(v != 0.0 for v in werte[drehen[0]:drehen[-1] + 1])
    assert max(werte) <= 0.15
    assert all(m.linear.x == 0.0 and m.linear.y == 0.0 for m in ausgang)
    # Das Tor zaehlte selbst: ein Fenster, unter 100 Grad
    assert gate._look_around_windows_used == 1
    assert 85.0 <= math.degrees(gate._look_around_turned) <= 100.0
    # Waechter schliesst das Fenster: Tor beendet und verbraucht es
    for _ in range(10):
        rate = takt(0)
    assert gate._look_around_active is None
    assert gate._look_around_consumed == 1
    assert modi[-1] == 'blocked'


LOOK_AROUND_MODE_TOR = tor_modul.LOOK_AROUND_MODE

"""Kurzer Schritt vorwaerts des Umsehen-Knotens (KONZEPT 10.42).

Nur mit ``forward_step``; ohne den Schalter bleibt der Knoten, wie er ist
(test_localization_look_around.py). Geprueft in einer gespielten Welt:

- welche Bewegung er waehlt (Drehen zuerst, vorwaerts ohne Platz zum Drehen
  und nach zwei Drehungen), hoechstens drei und drei je Verlust;
- wie weit er faehrt (0,15 bis 0,30 m, vorn bleiben 0,20 m frei), wie
  schnell, nie rueckwaerts und ohne Drehbefehl;
- jeder Abbruchgrund: erst Null, dann Schweigen;
- der Sensorstand des Fahrtors: kein Schritt gegen ein geschlossenes Tor;
- die ROS-Huelle mit echtem ``__init__`` und derselbe Schritt durch das Tor.
"""
import json
import math
from pathlib import Path
import sys

import pytest
from std_msgs.msg import String

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import localization_look_around as modul  # noqa: E402
from robot_navigation import multi_view_match  # noqa: E402
from robot_navigation import turn_area  # noqa: E402
from robot_navigation.localization_guard import (  # noqa: E402
    decode_look_around_status)
from robot_navigation.localization_look_around import (  # noqa: E402
    LookAroundStep, drive_status)
import test_localization_look_around as basis  # noqa: E402
from test_localization_look_around import (  # noqa: E402,F401
    JETZT, TAKT, echter_knoten)

SENSOR_THEMA = '/fusion/hwt601/status_json'


class Raum:
    """Welt mit Weg: Amadeus folgt dem Befehl, vorn steht eine Wand.

    ``platz``: freier Weg vor der Kontur am Anfang [m]; er schrumpft mit dem
    gefahrenen Weg. Wie das Fahrtor: Befehl aelter als 0,25 s, er steht.
    """

    def __init__(self, *, forward=True, start=JETZT, **kwargs):
        self.step = LookAroundStep(confirmed=True, forward=forward, **kwargs)
        self.now = float(start)
        self.x = self.y = self.yaw = 0.0
        self.weg = 0.0
        self.fenster = 0
        self.ready = False
        self.estop = False
        self.ring = 0
        self.platz = 5.0
        self.sensoren = True             # Meldung des Tors: bereit
        self.gesperrt = ''
        self.senden = {'window': True, 'ready': True, 'estop': True,
                       'scan': True, 'odom': True, 'drive': True}
        self.folgt = 1.0
        self.schief = 0.0                # Drehrate je Tempo [rad/m]
        self.v = self.w = 0.0
        self.ausgang = []                # (Zeit, Art, Wert)
        self.letzter = None

    def frei(self):
        if self.platz is None:
            return None
        return max(0.0, min(turn_area.LANE_REACH_M, self.platz - self.weg))

    def _befehl(self, wert):
        self.letzter = self.now
        self.ausgang.append((self.now, self.step.kind, wert))
        if self.step.kind == 'forward':
            self.v, self.w = self.folgt * wert, self.folgt * wert * self.schief
        else:
            self.v, self.w = 0.0, self.folgt * wert

    def _eingabe(self, null):
        if null:
            self._befehl(0.0)

    def schritt(self):
        self.now += TAKT
        self.yaw += self.w * TAKT
        self.x += self.v * math.cos(self.yaw) * TAKT
        self.y += self.v * math.sin(self.yaw) * TAKT
        self.weg += self.v * TAKT
        step, an = self.step, self.senden
        if an['window']:
            self._eingabe(step.window(self.now, self.fenster))
        if an['ready']:
            self._eingabe(step.ready(self.now, self.ready))
        if an['estop']:
            self._eingabe(step.estop(self.now, self.estop))
        if an['drive']:
            self._eingabe(step.drive(self.now, self.sensoren, self.gesperrt))
        if an['scan']:
            self._eingabe(step.scan(self.now, self.ring, free_ahead=self.frei()))
        if an['odom']:
            self._eingabe(step.odom(self.now, self.x, self.y, self.yaw,
                                    abs(self.v), self.w))
        befehl = step.tick(self.now)
        if befehl is not None:
            self._befehl(befehl)
        elif self.letzter is not None and self.now - self.letzter > 0.25:
            self.v = self.w = 0.0

    def laufe(self, sekunden):
        for _ in range(int(round(sekunden / TAKT))):
            self.schritt()

    def bis(self, bedingung, hoechstens=30.0):
        for _ in range(int(round(hoechstens / TAKT))):
            self.schritt()
            if bedingung():
                return
        raise AssertionError('Bedingung nicht erreicht')

    def oeffne(self):
        """Naechstes Fenster; vorher 2 s Stillstand ohne Fenster."""
        nummer = self.step.highest_window + 1
        self.fenster = 0
        self.laufe(2.0)
        self.fenster = nummer
        self.schritt()

    def fenster_zu_ende(self):
        self.oeffne()
        if self.step.result is None:
            self.bis(lambda: self.step.result is not None)
        return self.step.result, self.step.kind

    def fahrbefehle(self):
        return [eintrag for eintrag in self.ausgang if eintrag[2] != 0.0]


def unterwegs(**kwargs):
    """Amadeus faehrt gerade vor (kein Platz zum Drehen)."""
    raum = Raum(**kwargs)
    raum.ring = 40
    raum.oeffne()
    raum.bis(lambda: raum.step.state == 'driving', hoechstens=2.0)
    raum.laufe(1.5)
    assert raum.step.state == 'driving' and raum.step.moved > 0.05
    return raum


# ---------------------------------------------------------------------------
#  Vorgaben
# ---------------------------------------------------------------------------
def test_vorgaben():
    # Hoechstens so schnell wie bestaetigt fuer Bewegung in ungesehenem Raum
    assert modul.FORWARD_SPEED_MPS == 0.05 == (
        tor_modul.LOOK_AROUND_BLIND_SPEED_MPS)
    assert (modul.STEP_LENGTH_MIN_M, modul.STEP_LENGTH_M) == (0.15, 0.30)
    # Ein Schritt bringt eine neue Ansicht fuer die gemeinsame Suche
    assert modul.STEP_LENGTH_MIN_M > multi_view_match.SAME_VIEW_M
    # Nach dem Schritt bleibt mehr frei als der Halt waehrend der Fahrt
    assert modul.STEP_RESERVE_M == 0.20 > turn_area.LANE_STOP_M
    assert (modul.MAX_TURNS, modul.MAX_FORWARD_STEPS, modul.TURNS_FIRST) == (
        3, 3, 2)
    # Ein ganzer Schritt passt mit der halben Fahrt in die Frist
    assert (modul.STEP_LENGTH_M / modul.FORWARD_SPEED_MPS
            < modul.STEP_TIMEOUT_S / 2.0)


def test_schalter_wird_geprueft():
    for falsch in ('ja', 1, None):
        with pytest.raises(ValueError, match='forward_step'):
            LookAroundStep(confirmed=True, forward=falsch)
    with pytest.raises(ValueError, match='rear_unseen_confirmed'):
        LookAroundStep(confirmed=False, forward=True)


def test_ohne_schalter_nie_vorwaerts():
    raum = Raum(forward=False)
    raum.ring = 40
    assert raum.fenster_zu_ende() == ('declined', 'turn')
    assert raum.step.reason == modul.REASON_RING
    assert raum.ausgang == []
    assert 'forward_step' not in raum.step.status(raum.now, 0.0)
    # auch mehr als drei Drehungen begrenzt dann nur das Tor (wie bisher)
    raum.ring = 0
    assert [raum.fenster_zu_ende() for _ in range(4)] == [('turned', 'turn')] * 4


# ---------------------------------------------------------------------------
#  Wahl der Bewegung
# ---------------------------------------------------------------------------
def test_erst_zweimal_drehen_dann_vor_die_dritte_drehung_zuletzt():
    raum = Raum()
    ablauf = [raum.fenster_zu_ende() for _ in range(6)]
    assert ablauf == [('turned', art) for art in (
        'turn', 'turn', 'forward', 'forward', 'forward', 'turn')]
    assert (raum.step.turns, raum.step.forward_steps) == (3, 3)
    assert raum.weg == pytest.approx(0.90, abs=0.03)
    # danach ist fuer diesen Verlust Schluss
    assert raum.fenster_zu_ende()[0] == 'declined'
    assert raum.step.reason == modul.REASON_USED_UP
    # erst eine lange Freigabe fuellt auf (wie im Fahrtor)
    for dauer, wieder in ((1.0, False), (29.0, False), (30.1, True)):
        raum.ready = True
        raum.schritt()
        raum.now += dauer
        raum.schritt()
        raum.ready = False
        raum.schritt()
        assert (raum.step.turns, raum.step.forward_steps) == (
            (0, 0) if wieder else (3, 3)), dauer
    assert raum.fenster_zu_ende() == ('turned', 'turn')


def test_kein_platz_zum_drehen_sofort_vor():
    raum = Raum()
    raum.ring = 40
    assert [raum.fenster_zu_ende() for _ in range(3)] == [
        ('turned', 'forward')] * 3
    assert raum.fenster_zu_ende()[0] == 'declined'
    assert raum.step.reason == modul.REASON_USED_UP
    # wird es zum Drehen frei, dreht er
    raum.ring = 0
    assert raum.fenster_zu_ende() == ('turned', 'turn')


def test_vorn_kein_platz_dreht_dreimal():
    raum = Raum()
    raum.platz = 0.30
    assert [raum.fenster_zu_ende() for _ in range(3)] == [('turned', 'turn')] * 3
    assert raum.weg == 0.0
    assert raum.fenster_zu_ende()[0] == 'declined'
    assert raum.step.reason == modul.REASON_USED_UP


@pytest.mark.parametrize('platz', [0.0, 0.20, 0.349, None])
def test_nirgends_platz_abgelehnt_ohne_befehl(platz):
    raum = Raum()
    raum.ring = 40
    raum.platz = platz
    assert raum.fenster_zu_ende()[0] == 'declined'
    assert raum.step.reason == modul.REASON_NO_ROOM
    assert raum.ausgang == []
    assert (raum.step.turns, raum.step.forward_steps) == (0, 0)


def test_wahl_nach_dem_scan_beim_losfahren_nicht_beim_oeffnen():
    """Zwischen Fenster und erstem Befehl liegt die Wartezeit auf Stillstand."""
    raum = Raum()
    raum.w = 0.05
    raum.laufe(0.1)
    raum.letzter = None
    raum.w = 0.05                         # jemand dreht ihn noch
    raum.fenster = 1
    raum.schritt()
    assert raum.step.state == 'waiting'
    raum.laufe(0.5)
    raum.ring = 40                        # jetzt steht jemand daneben
    raum.w = 0.0
    raum.bis(lambda: raum.step.state != 'waiting', hoechstens=3.0)
    assert raum.step.state == 'driving' and raum.step.kind == 'forward'


# ---------------------------------------------------------------------------
#  Weg und Befehl
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('platz,weg', [
    (5.0, 0.30), (0.60, 0.30), (0.50, 0.30), (0.45, 0.25), (0.36, 0.16)])
def test_laenge_laesst_vorn_zwanzig_zentimeter(platz, weg):
    raum = Raum()
    raum.ring = 40
    raum.platz = platz
    assert raum.fenster_zu_ende() == ('turned', 'forward')
    assert raum.weg == pytest.approx(weg, abs=0.015)
    assert raum.frei() >= modul.STEP_RESERVE_M - 0.005
    status = raum.step.status(raum.now, 1.8e9)
    assert status['step_kind'] == 'forward' and status['forward_step'] is True
    assert status['moved_m'] == pytest.approx(raum.weg, abs=0.002)
    assert (status['turns'], status['forward_steps']) == (0, 1)
    gelesen, fehler = decode_look_around_status(json.dumps(status))
    assert fehler is None and gelesen['result'] == 'turned'


def test_befehl_nur_vorwaerts_und_ohne_null_dazwischen():
    raum = Raum()
    raum.ring = 40
    raum.fenster_zu_ende()
    werte = [wert for _, art, wert in raum.ausgang]
    assert {art for _, art, _ in raum.ausgang} == {'forward'}
    assert set(werte) == {0.05, 0.0}
    letzter = max(i for i, wert in enumerate(werte) if wert)
    assert 0.0 not in werte[:letzter]
    # nach dem Ziel 0,5 s Nullen, dann Schweigen
    assert len(werte) - letzter - 1 <= int(modul.STOP_ZERO_S / TAKT) + 2
    anzahl = len(raum.ausgang)
    raum.laufe(3.0)
    assert len(raum.ausgang) == anzahl


def test_weg_zaehlt_in_fahrtrichtung_auch_quer_im_raum():
    raum = Raum()
    raum.ring = 40
    raum.yaw = 2.2
    raum.x, raum.y = -3.0, 7.0
    assert raum.fenster_zu_ende() == ('turned', 'forward')
    assert raum.step.moved == pytest.approx(0.30, abs=0.015)
    assert math.hypot(raum.x + 3.0, raum.y - 7.0) == pytest.approx(0.30, abs=0.015)


# ---------------------------------------------------------------------------
#  Abbruch
# ---------------------------------------------------------------------------
def _setze(feld, wert):
    return lambda raum: setattr(raum, feld, wert)


def _still(name):
    return lambda raum: raum.senden.__setitem__(name, False)


@pytest.mark.parametrize('stoerung,grund,hoechstens', [
    (_setze('estop', True), modul.REASON_ESTOP, TAKT),
    (_setze('ready', True), modul.REASON_READY, TAKT),
    (_setze('fenster', 0), modul.REASON_WINDOW_CLOSED, TAKT),
    (_setze('platz', 0.0), modul.REASON_LANE, TAKT),
    (_setze('platz', None), modul.REASON_LANE, TAKT),
    (_setze('sensoren', False), modul.REASON_DRIVE, TAKT),
    (_setze('gesperrt', modul.REASON_DRIVE_SILENT), modul.REASON_DRIVE_SILENT, TAKT),
    (_setze('gesperrt', modul.REASON_DRIVE_CANCELED), modul.REASON_DRIVE_CANCELED, TAKT),
    (_still('scan'), modul.REASON_SCAN_STALE, 0.9),
    (_still('odom'), modul.REASON_ODOM_STALE, 0.6),
    (_still('window'), modul.REASON_WINDOW_STALE, 0.6),
    (_still('ready'), modul.REASON_READY_STALE, 1.1),
    (_still('estop'), modul.REASON_ESTOP_STALE, 1.1),
    (_still('drive'), modul.REASON_DRIVE_STALE, 1.6),
    # ein Rad haengt: er zieht schief
    (_setze('schief', 4.0), modul.REASON_SKEW, 1.0),
    # er haengt fest: Raeder stehen
    (_setze('folgt', 0.0), modul.REASON_FORWARD_STALL, 2.6),
])
def test_abbruch_erst_null_dann_schweigen(stoerung, grund, hoechstens):
    raum = unterwegs(watch_drive=True)
    vorher = len(raum.ausgang)
    beginn = raum.now
    stoerung(raum)
    raum.bis(lambda: raum.step.result is not None, hoechstens=5.0)
    assert raum.step.result == 'aborted' and raum.step.reason == grund
    assert raum.now - beginn <= hoechstens + 2 * TAKT
    raum.laufe(5.0)
    danach = [wert for _, _, wert in raum.ausgang[vorher:]]
    null = danach.index(0.0)
    assert all(wert == 0.0 for wert in danach[null:])
    assert len(danach) - null <= int(modul.STOP_ZERO_S / TAKT) + 3
    anzahl = len(raum.ausgang)
    raum.laufe(3.0)
    assert len(raum.ausgang) == anzahl


def test_langsam_aber_nicht_blockiert_endet_an_der_frist():
    raum = Raum()
    raum.ring = 40
    raum.folgt = 0.30
    raum.oeffne()
    raum.bis(lambda: raum.step.result is not None, hoechstens=20.0)
    assert raum.step.reason == modul.REASON_FORWARD_STALL
    # knapp ueber der Haelfte: 0,29 m in 11 s, in der Frist fertig
    raum = Raum()
    raum.ring = 40
    raum.folgt = 0.55
    assert raum.fenster_zu_ende() == ('turned', 'forward')


def test_die_wand_kommt_naeher_als_gedacht():
    """Der Weg wird knapp, ehe der Schritt fertig ist: Halt bei 0,15 m."""
    raum = unterwegs()
    raum.platz = raum.weg + 0.20
    raum.bis(lambda: raum.step.result is not None, hoechstens=5.0)
    assert raum.step.reason == modul.REASON_LANE
    assert 0.14 <= raum.frei() <= turn_area.LANE_STOP_M


def test_scan_haelt_sofort_ohne_auf_den_takt_zu_warten():
    raum = unterwegs()
    assert raum.step.scan(raum.now, 40, free_ahead=0.15) is False
    assert raum.step.scan(raum.now, 40, free_ahead=0.149) is True
    assert raum.step.result == 'aborted' and raum.step.reason == modul.REASON_LANE


def _hand(raum, sekunden, *, w=0.0, v=0.0):
    """Jemand bewegt ihn, gleich was er selbst befiehlt (Kreisel und Raeder messen es)."""
    for _ in range(int(round(sekunden / TAKT))):
        raum.w, raum.v = w, v
        raum.schritt()


@pytest.mark.parametrize('w', [-0.6, 0.6])
def test_von_hand_gedreht_waehrend_er_sich_dreht(w):
    raum = Raum()
    raum.oeffne()
    raum.bis(lambda: raum.step.state == 'turning')
    raum.laufe(1.0)
    _hand(raum, 1.5, w=w)
    assert raum.step.pushed == 1
    assert (raum.step.result, raum.step.reason) == ('aborted', modul.REASON_PUSHED)
    raum.laufe(5.0)
    assert raum.step.pushed == 1 and raum.step.state == 'idle'


@pytest.mark.parametrize('v,sekunden', [(-0.3, 0.5), (0.3, 0.5)])
def test_geschoben_waehrend_er_vorwaerts_faehrt(v, sekunden):
    raum = unterwegs()
    raum.laufe(1.0)
    _hand(raum, sekunden, v=v)
    assert raum.step.pushed == 1
    assert (raum.step.result, raum.step.reason) == ('aborted', modul.REASON_PUSHED)


@pytest.mark.parametrize('art', ['turning', 'driving'])
@pytest.mark.parametrize('warten', [0.2, 0.7, 1.2])
def test_geschoben_nach_dem_letzten_befehl(art, warten):
    """Der Waechter zaehlt Bewegung erst 2 s nach dem letzten Befehl."""
    raum = Raum() if art == 'turning' else unterwegs()
    if art == 'turning':
        raum.oeffne()
        raum.bis(lambda: raum.step.state == art)
    raum.bis(lambda: raum.step.state == 'stopping')
    raum.laufe(warten)
    fertig = warten > 1.0                         # Schritt schon beruhigt und gemeldet
    assert raum.step.pushed == 0 and (raum.step.result is None) is not fertig
    _hand(raum, 0.6, w=0.6)
    assert raum.step.pushed == 1
    assert (raum.step.result, raum.step.reason) == (
        ('turned', '') if fertig else ('aborted', modul.REASON_PUSHED))


def test_geschoben_nach_einem_abgebrochenen_schritt():
    """Wer herankommt, loest den Abbruch aus; schiebt er dann, zaehlt es auch."""
    raum = Raum()
    raum.oeffne()
    raum.bis(lambda: raum.step.state == 'turning')
    raum.laufe(1.0)
    raum.ring = 50
    raum.bis(lambda: raum.step.state == 'idle')
    assert raum.step.reason == modul.REASON_RING
    stand = raum.step.revision
    _hand(raum, 0.6, w=0.6)
    assert raum.step.pushed == 1 == raum.step.status(raum.now, 0.0)['pushed']
    assert raum.step.revision == stand + 1        # die Huelle meldet es sofort
    assert raum.step.result == 'aborted' and raum.step.reason == modul.REASON_RING


def test_zwei_sekunden_nach_dem_letzten_befehl_zaehlt_der_waechter():
    raum = Raum()
    raum.oeffne()
    raum.bis(lambda: raum.step.state == 'stopping')
    raum.laufe(modul.PUSH_WATCH_S + 0.1)
    _hand(raum, 0.6, w=0.6)
    assert raum.step.pushed == 0 and raum.step.result == 'turned'
    assert modul.PUSH_WATCH_S > modul.UNBIDDEN_QUIET_S


def test_eigene_bewegung_klemmen_und_haengen_ist_kein_schieben():
    # ganze Schritte, auch traege, mit Nachlauf und Rechenstau
    for folgt in (0.6, 1.0):
        raum = Raum()
        raum.folgt = folgt
        for _ in range(3):
            assert raum.fenster_zu_ende()[0] == 'turned'
            raum.laufe(3.0)
        assert raum.step.pushed == 0
    # festgehalten: „Drehen blockiert“, niemand hat ihn bewegt
    raum = Raum()
    raum.oeffne()
    raum.bis(lambda: raum.step.state == 'turning')
    raum.folgt = 0.0
    raum.bis(lambda: raum.step.result is not None)
    raum.laufe(4.0)
    assert raum.step.reason == modul.REASON_STALL and raum.step.pushed == 0
    # ein Rad haengt beim Vorwaertsfahren: schief, Abbruch bei 6 Grad
    raum = unterwegs()
    raum.schief = 1.0 / 0.35
    raum.bis(lambda: raum.step.result is not None)
    raum.laufe(4.0)
    assert raum.step.reason == modul.REASON_SKEW and raum.step.pushed == 0


def test_ein_rad_haengt_beim_drehen_ist_kein_schieben():
    """Er dreht um das stehende Rad: Die Mitte wandert, Abbruch nach 4 cm."""
    wache = modul.OwnMotionWatch(modul.MAX_DRIFT_M)
    wache.begin(0.0, 'turn', 0.15, (0.0, 0.0, 0.0))
    halb = 0.175                                  # halbe Spurweite
    winkel, t, gestoppt = 0.0, 0.0, False
    while t < 6.0:
        t += TAKT
        if not gestoppt or t < 1.7 + 0.4:         # 0,4 s Nachlauf
            winkel += 0.15 * TAKT
        if not gestoppt and winkel * halb > modul.MAX_DRIFT_M:
            gestoppt = True
            wache.stop(t)
        assert not wache.odom(t, (halb * math.sin(winkel), halb * (1 - math.cos(winkel)),
                                  winkel)), t
    assert gestoppt


def test_pause_der_odometrie_ist_kein_schieben():
    """Waehrend eines Rechenstaus dreht er weiter; danach springt die Drehung."""
    wache = modul.OwnMotionWatch(modul.MAX_DRIFT_M)
    wache.begin(0.0, 'turn', 0.15, (0.0, 0.0, 0.0))
    assert not wache.odom(0.5, (0.0, 0.0, 0.07))
    assert not wache.odom(3.5, (0.0, 0.0, 0.52))
    # Hand in derselben Zeit: weiter, als der Befehl reicht
    wache.begin(0.0, 'turn', 0.15, (0.0, 0.0, 0.0))
    assert wache.odom(1.0, (0.0, 0.0, 0.15 + math.radians(modul.PUSH_ANGLE_DEG) + 0.01))
    assert not wache.odom(1.05, (0.0, 0.0, 1.0))  # einmal je Schritt


def test_abgebrochener_schritt_zaehlt():
    raum = unterwegs()
    raum.platz = 0.0
    raum.bis(lambda: raum.step.result is not None)
    assert raum.step.forward_steps == 1


# ---------------------------------------------------------------------------
#  Sensorstand des Fahrtors
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('stoerung,grund', [
    (_setze('sensoren', False), modul.REASON_DRIVE),
    (_setze('gesperrt', modul.REASON_DRIVE_SILENT), modul.REASON_DRIVE_SILENT),
    (_setze('gesperrt', modul.REASON_ESTOP_LATCHED), modul.REASON_ESTOP_LATCHED),
    (_still('drive'), modul.REASON_DRIVE_STALE),
])
def test_tor_zu_abgelehnt_ohne_befehl_und_ohne_verbrauch(stoerung, grund):
    raum = Raum(watch_drive=True)
    stoerung(raum)
    assert raum.fenster_zu_ende()[0] == 'declined'
    assert raum.step.reason == grund
    assert raum.ausgang == []
    assert (raum.step.turns, raum.step.forward_steps) == (0, 0)


def test_sperre_des_tors_steht_im_status():
    """Der Waechter kuendigt dann keine Bewegung an."""
    raum = Raum(watch_drive=True)
    raum.laufe(0.2)
    assert raum.step.status(raum.now, 0.0)['locked'] is None
    raum.gesperrt = modul.REASON_DRIVE_CANCELED
    raum.laufe(0.2)
    stand = raum.step.status(raum.now, 0.0)
    assert stand['locked'] == modul.REASON_DRIVE_CANCELED
    assert decode_look_around_status(json.dumps(stand))[0]['locked'] == (
        modul.REASON_DRIVE_CANCELED)
    assert 'locked' not in Raum(forward=False).step.status(0.0, 0.0)


def test_ohne_beobachtung_zaehlt_der_sensorstand_nicht():
    raum = Raum()
    raum.sensoren = False
    raum.senden['drive'] = False
    assert raum.fenster_zu_ende() == ('turned', 'turn')


def test_sensorstand_lesen():
    def lesen(**felder):
        return drive_status(json.dumps(felder))
    assert lesen(hwt_motion_ready=True) == (True, '')
    assert lesen(hwt_motion_ready=False, reason='x') == (False, '')
    assert lesen(hwt_motion_ready=True, umsehen_gesperrt=True) == (
        True, modul.REASON_DRIVE_SILENT)
    for grund, text in modul.DRIVE_LOCK_REASONS.items():
        assert lesen(hwt_motion_ready=True, umsehen_gesperrt=True,
                     umsehen_gesperrt_grund=grund) == (True, text)
        assert 'bis zum nächsten Auftrag' in text
    assert lesen(hwt_motion_ready=True, umsehen_gesperrt='ja') == (True, '')
    assert lesen(hwt_motion_ready=1) is None
    assert lesen() is None
    for falsch in (None, 5, '', '[]', '{', 'null', 'x' * 300000):
        assert drive_status(falsch) is None


# ---------------------------------------------------------------------------
#  ROS-Huelle
# ---------------------------------------------------------------------------
VORWAERTS = ('rear_unseen_confirmed:=true', 'forward_step:=true')


def test_echter_knoten_mit_schritt_vorwaerts(echter_knoten):  # noqa: F811
    node = echter_knoten(*VORWAERTS, f'drive_status_topic:={SENSOR_THEMA}')
    assert node.step.forward is True and node.step.watch_drive is True
    assert basis._themen(node.subscriptions) == sorted(
        basis.EMPFAENGER + [(SENSOR_THEMA, 'String')])
    assert basis._themen(node.publishers) == [
        ('/cmd_vel_localization_raw', 'Twist'),
        ('/localization/look_around_json', 'String')]
    for name in ('forward_step', 'drive_status_topic'):
        assert node.describe_parameter(name).read_only is True
    assert any(modul.START_LOG_FORWARD in line
               for _, line in echter_knoten.log.lines)


def test_echter_knoten_ohne_sensorstand(echter_knoten):  # noqa: F811
    """Simulation ohne HWT: leeres Thema, kein zusaetzlicher Empfaenger."""
    node = echter_knoten(*VORWAERTS)
    assert node.get_parameter('drive_status_topic').value == ''
    assert node.step.watch_drive is False
    assert basis._themen(node.subscriptions) == basis.EMPFAENGER


def test_echter_knoten_vorwaerts_nur_mit_bestaetigung(echter_knoten):  # noqa: F811
    with pytest.raises(ValueError, match='rear_unseen_confirmed'):
        echter_knoten('forward_step:=true')


def test_huelle_faehrt_vor_und_haelt_bei_sensorhalt(
        echter_knoten, monkeypatch):  # noqa: F811
    node = echter_knoten(*VORWAERTS, f'drive_status_topic:={SENSOR_THEMA}')
    zeit, befehle, stati = basis._huelle(node, monkeypatch)
    nah = [math.nan if index in basis.MAST else 3.0
           for index in range(basis.STRAHLEN)]
    for index in range(0, 10):            # links 0,40 m: kein Platz zum Drehen
        nah[index] = 0.40

    def takt(window, bereit=True):
        zeit.now += TAKT
        node._on_drive_status(String(data=json.dumps(
            {'hwt_motion_ready': bereit})))
        basis._eingaben(node, zeit, window=window, ranges=nah)
        node._on_tick()

    for _ in range(30):
        takt(0)
    takt(1)
    assert node.step.free_ahead == turn_area.LANE_REACH_M
    assert [(m.linear.x, m.angular.z) for m in befehle.nachrichten] == [
        (0.05, 0.0)]
    anzahl = len(befehle.nachrichten)
    node._on_drive_status(String(data='kaputt'))
    assert len(befehle.nachrichten) == anzahl
    node._on_drive_status(String(data=json.dumps({'hwt_motion_ready': False})))
    assert len(befehle.nachrichten) == anzahl + 1
    letzte = befehle.nachrichten[-1]
    assert (letzte.linear.x, letzte.angular.z) == (0.0, 0.0)
    gelesen, fehler = decode_look_around_status(stati.nachrichten[-1].data)
    assert fehler is None and gelesen['reason'] == modul.REASON_DRIVE

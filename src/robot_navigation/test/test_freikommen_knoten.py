"""Knoten freikommen (Paket Freikommen, Commit F3).

Entwurf Freikommen 3.3, 4, 7.1. Geprueft wird der ROS-freie Ablauf
``FreikommenAblauf`` in einer gespielten Welt (Fahrtor, Odometrie, Laser,
Missionsstatus, Regler; Zeit gespielt) und die ROS-Huelle mit echtem
``__init__`` lokal in der Testdomaene:

- jeder Weg aus Abschnitt 4 mit Ergebnis und Kennwort;
- ueber alle Wege: nie v > 0, nie w != 0 (Huelle), nie unter -0,036, kein
  Befehl vor bestandener Pruefung, Endstand mit dem Ergebnis;
- Abbruchwunsch: Nullen, CANCELED; zweites Ziel: ``belegt``;
- Stand im Schema freikommen.v1 (gleich mission_manager.freikommen_meldung);
- echter Knoten: Themen, Parameter, Aktion, Luecke im Befehlsstrom unter
  0,15 s, Endstand vor dem Ergebnis, Ergebnisfelder nur, wenn vorhanden.
"""
import json
import math
import os
from pathlib import Path
import sys
import threading
import time

import pytest
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO = PACKAGE_ROOT.parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(REPO / 'src' / 'mission_manager'))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import freikommen as modul  # noqa: E402
from robot_navigation import freikommen_befund as fb  # noqa: E402
from robot_navigation import freikommen_gleichlauf as gl  # noqa: E402
from robot_navigation import freikommen_spur as fs  # noqa: E402
from robot_navigation import turn_area  # noqa: E402
from robot_navigation.freikommen import FreikommenAblauf  # noqa: E402

DT = 0.01
LASER_TF = ((0.245, 0.0, 0.66), (0.0, 0.0, math.sin(math.pi / 4),
                                 math.cos(math.pi / 4)))


def fahrt_status(phase='fahre_zum_raum', room='kueche', cancel=False):
    return {'state': 'running', 'phase': phase, 'cancel_pending': cancel,
            'active_command': {'type': 'go_to_room', 'room': room}}


def leerlauf_status():
    return {'state': 'idle', 'phase': 'bereit', 'cancel_pending': False,
            'active_command': None}


# Welt: feste Punkte (Rahmen der Welt, Amadeus schaut in +x)
def tuer(y=0.32):
    """Engstelle: Pfosten links und rechts 7 cm neben der gepolsterten Kontur."""
    return [(x * 0.05, s * y) for x in range(-2, 7) for s in (1, -1)]


def tuer_vorn(y=0.30):
    """Engstelle vorn; nach 0,20 m zurueck ist der Drehring frei."""
    return [(0.30 + 0.02 * i, s * y) for i in range(6) for s in (1, -1)]


class Welt:
    """Gespielte Welt um FreikommenAblauf mit einem einfachen Fahrtor."""

    def __init__(self, punkte=None, **kwargs):
        self.t = 1000.0
        self.a = FreikommenAblauf(start='welt', **kwargs)
        self.x = self.y = self.yaw = 0.0
        self.v = 0.0
        self.welt_punkte = tuer() if punkte is None else punkte
        self.status = fahrt_status()
        self.folgt = 1.0              # Anteil des Befehls, dem Amadeus folgt
        self.nachlauf = 0.0           # bewegt sich nach Null so lange weiter
        self.drift_v = 0.0            # Bewegung ohne Befehl (kein Stillstand)
        self.tor = {'aktiv': False, 'zulaessig_m': 0.0, 'gefahren_m': 0.0,
                    'rueckfahrten': 0, 'sperrgrund': '', 'spur_grund': '',
                    'gleichlauf': False}
        # Anlauf-Sicherung des Tors (nachgestellt): Gleichlauf so lange nach
        # der Aktivierung (None: nie); im Anlauf schneller als 0,010: Ende anlauf
        self.gleichlauf_nach = 0.25
        self._tor_aktiv_seit = None
        self.anlauf_verletzt = 0      # schneller als 0,010 vor dem Gleichlauf
        self.tor_erlaubt = 0.40       # None: Tor lehnt mit tor_sperrgrund ab
        self.tor_sperrgrund = fs.GRUND_KEINE_SPUR
        self.tor_spur_grund = 'rueckfahrt'
        self.tor_ende = None          # (Strecke, Grund): Tor endet dort
        self.tor_abzug = 2 * fs.ANHALTEWEG_M    # Ziel des Tors vor dem Zulaessigen
        self._tor_start = None
        self._tor_versucht = False
        self._befehl = None           # (Zeit, v)
        self._null_seit = None
        self.befehle = []             # (Zeit, v) je Takt mit Befehl
        self.stand_beim_ende = None
        self.aus = set()              # 'scan', 'odom', 'tor', 'status'
        self.scan_unplausibel = False
        self._n = 0
        self._a_tor()

    # -- Eingaenge der Welt --------------------------------------------
    def _a_tor(self):
        self.a.tor_stand(self.t, dict(self.tor))

    def punkte_amadeus(self):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        punkte = []
        for wx, wy in self.welt_punkte:
            dx, dy = wx - self.x, wy - self.y
            bx, by = c * dx + s * dy, -s * dx + c * dy
            richtung = math.degrees(math.atan2(by, bx - 0.245)) % 360.0
            punkte.append((bx, by, richtung))
        # genug weitere Punkte fuer einen plausiblen Scan, weit weg
        punkte += [(3.0 * math.cos(k * 0.1), 3.0 * math.sin(k * 0.1), 0.0)
                   for k in range(5)]
        return punkte

    def regler(self, v, dauer, takt=0.05):
        ende = self.t + dauer
        while self.t < ende - 1e-9:
            self.a.regler(self.t, v, 0.0)
            self.a.tor_befehl(self.t + 0.001, v, 0.0)
            self.schritt(takt, ohne_tick=True)

    def halt_des_reglers(self, dauer=1.5):
        self.regler(0.08, 0.5)
        self.regler(0.0, dauer)

    def schritt(self, dauer=DT, ohne_tick=False):
        ende = self.t + dauer
        while self.t < ende - 1e-9:
            self.t = round(self.t + DT, 6)
            self._n += 1
            self._bewegen()
            if self._n % 2 == 0 and 'odom' not in self.aus:
                self.a.odom(self.t, self.x, self.y, self.yaw, abs(self.v), 0.0)
            if self._n % 10 == 0 and 'scan' not in self.aus:
                self.a.scan(self.t, None if self.scan_unplausibel
                            else self.punkte_amadeus())
            if self._n % 5 == 0 and not ohne_tick:
                self._tick()
            if self._n % 20 == 0:
                if 'tor' not in self.aus:
                    self._a_tor()
                if 'status' not in self.aus:
                    self.a.status(self.t, self.status)

    def _bewegen(self):
        aktiv = self.tor['aktiv'] and self._befehl is not None
        v = 0.0
        if aktiv and self._befehl[1] < 0.0 and self.t - self._befehl[0] <= 0.25:
            v = self._befehl[1] * self.folgt
        elif self.nachlauf > 0.0 and self._null_seit is not None and (
                self.t - self._null_seit < self.nachlauf):
            v = self.v
        v += self.drift_v
        self.v = v
        self.x += v * DT * math.cos(self.yaw)
        self.y += v * DT * math.sin(self.yaw)
        if (self.tor['aktiv'] and not self.tor['gleichlauf']
                and self.gleichlauf_nach is not None
                and self.t - self._tor_aktiv_seit >= self.gleichlauf_nach - 1e-9):
            self.tor['gleichlauf'] = True
        if self.tor['aktiv']:
            gefahren = math.hypot(self.x - self._tor_start[0],
                                  self.y - self._tor_start[1])
            self.tor['gefahren_m'] = round(gefahren, 3)
            if self.tor_ende is not None and gefahren >= self.tor_ende[0]:
                self._tor_aus(self.tor_ende[1])
            elif gefahren >= self.tor['zulaessig_m'] - self.tor_abzug:
                self._tor_aus('weg')

    def _tor_aus(self, grund):
        self.tor['aktiv'] = False
        self.tor['gleichlauf'] = False
        self.tor['sperrgrund'] = grund
        self._a_tor()

    def _tick(self):
        laeuft_vorher = self.a.laeuft
        befehl = self.a.tick(self.t)
        if laeuft_vorher and not self.a.laeuft:
            self.stand_beim_ende = self.a.stand()
        if befehl is None:
            if self._befehl is not None and self.t - self._befehl[0] > 0.25:
                self._tor_versucht = False
            return
        self.befehle.append((self.t, befehl, self.a.zustand))
        if befehl < -gl.ANLAUF_MAX_MPS - 1e-12 and not self.tor['gleichlauf']:
            self.anlauf_verletzt += 1
            if self.tor['aktiv']:
                self._tor_aus('anlauf')
        if befehl < 0.0:
            self._befehl = (self.t, befehl)
            self._null_seit = None
            if not self.tor['aktiv'] and not self._tor_versucht:
                self._tor_versucht = True
                if self.tor_erlaubt is not None:
                    self.tor.update(aktiv=True, zulaessig_m=self.tor_erlaubt,
                                    gefahren_m=0.0, sperrgrund='')
                    self.tor['rueckfahrten'] += 1
                    self._tor_start = (self.x, self.y)
                    self._tor_aktiv_seit = self.t
                else:
                    self.tor.update(sperrgrund=self.tor_sperrgrund,
                                    spur_grund=self.tor_spur_grund)
                self._a_tor()
        else:
            self._befehl = (self.t, 0.0)
            if self._null_seit is None:
                self._null_seit = self.t
            self._tor_versucht = False
            if self.tor['aktiv'] and abs(self.v) <= 1e-9:
                self._tor_aus('')

    # -- Ablauf --------------------------------------------------------
    def bereit(self, halt=True):
        """Eingaenge laufen, Amadeus steht, der Regler hielt selbst."""
        self.schritt(0.5, ohne_tick=True)
        if halt:
            self.halt_des_reglers()
        self.schritt(0.3, ohne_tick=True)

    def anfrage(self, ziel_x=0.40, tempo=0.05, max_s=20.0):
        anfrage = self.a.anfrage_beginnen(self.t, ziel_x, tempo)
        assert anfrage is not None
        self.befehle_vorher = len(self.befehle)
        ende = self.t + max_s
        while self.a.ergebnis(anfrage) is None and self.t < ende:
            self.schritt()
        ergebnis = self.a.ergebnis(anfrage)
        assert ergebnis is not None, f'kein Ergebnis, Zustand {self.a.zustand}'
        # Nachlauf der Nullen
        self.schritt(0.4)
        return ergebnis

    def befehle_der_anfrage(self):
        return self.befehle[self.befehle_vorher:]


def bis(welt, bedingung, max_s=30.0):
    """Schritte, bis die Bedingung gilt; nach max_s gespielter Zeit scheitert
    der Test (statt endlos zu laufen, etwa bei einem eingebauten Fehler)."""
    ende = welt.t + max_s
    while not bedingung():
        assert welt.t < ende, f'Bedingung nach {max_s} s nicht erreicht'
        welt.schritt()


def pruefe_befehle(welt):
    # Anlauf-Sicherung: nie schneller als der Anlauf, bevor das Tor
    # Gleichlauf meldet
    assert welt.anlauf_verletzt == 0
    for _t, v, _zustand in welt.befehle:
        assert v <= 0.0
        assert v >= -fs.RUECK_MAX_M        # Unsinn ausgeschlossen
        assert v >= -tor_modul.FREIKOMMEN_MAX_RUECK_MPS - 1e-12


def kein_befehl_vor_der_pruefung(welt):
    for _t, v, zustand in welt.befehle_der_anfrage():
        if v < 0.0:
            assert zustand == 'faehrt_zurueck'


# ---------------------------------------------------------------------------
#  Wege aus Abschnitt 4
# ---------------------------------------------------------------------------

def test_erfolg_erste_rueckfahrt_an_der_stelle():
    w = Welt()
    w.bereit()
    status, kennwort = w.anfrage()
    assert (status, kennwort) == ('succeeded', 'zurueckgesetzt')
    ziel = 0.40 - 2 * fs.ANHALTEWEG_M
    assert -w.x == pytest.approx(ziel, abs=0.01)
    stand = w.a.stand()
    assert stand['zustand'] == 'fertig'
    assert stand['kennwort'] == 'zurueckgesetzt'
    assert stand['rueckfahrten_fahrt'] == 1
    assert stand['rueckfahrten_stelle'] == 1
    assert stand['strecke_m'] == pytest.approx(ziel, abs=0.01)
    assert w.stand_beim_ende == stand
    pruefe_befehle(w)
    kein_befehl_vor_der_pruefung(w)
    # nach dem Ende hoechstens fuenf Nullen, dann Schweigen
    nach = [b for b in w.befehle_der_anfrage() if b[2] in ('haelt_an', 'fertig')]
    assert all(v == 0.0 for _t, v, _z in nach)
    assert 1 <= len(nach) <= 2 * modul.NULLEN


def test_befehl_anlauf_rampe_bis_zum_tempo_und_zwanzig_hertz():
    """Seit der Anlauf-Sicherung (KONZEPT 10.20 b): -0,008 bis das Tor
    Gleichlauf meldet, dann Rampe 0,04 m/s^2 bis -0,036 (vorher sofort
    -0,049; seit der Gegenpruefung F0 hoechstens 0,036); weiter 20 Hz ohne
    Luecke."""
    w = Welt()
    w.bereit()
    w.anfrage()
    rueck = [(t, v) for t, v, z in w.befehle_der_anfrage() if v < 0.0]
    voll = -modul.BEFEHL_MPS
    assert voll == -0.036
    assert rueck[0][1] == -gl.KNOTEN_ANLAUF_MPS
    assert rueck[-1][1] == voll
    assert min(v for _t, v in rueck) == voll
    assert sum(1 for _t, v in rueck if v == voll) > len(rueck) / 2
    stufen = [b[1] - a[1] for a, b in zip(rueck, rueck[1:])]
    # nie schneller als die Rampe, nie langsamer werdend (Gleichlauf bleibt)
    assert all(-gl.KNOTEN_RAMPE_MPS2 * 0.05 - 1e-9 <= d <= 1e-12 for d in stufen)
    luecken = [b[0] - a[0] for a, b in zip(rueck, rueck[1:])]
    assert max(luecken) <= 0.05 + 1e-6


def test_zweite_rueckfahrt_an_derselben_stelle_ist_die_letzte():
    w = Welt()
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    # neuer Anlauf auf derselben Linie bis zum Halt
    w.x, w.y = -0.02, 0.0
    w.bereit()
    assert w.anfrage() == ('aborted', 'letzte_rueckfahrt')
    assert w.a.stand()['rueckfahrten_stelle'] == 2
    assert w.a.stand()['rueckfahrten_fahrt'] == 2


def test_vierte_rueckfahrt_der_fahrt_ist_die_letzte():
    w = Welt()
    ergebnisse = []
    for stelle in range(4):
        w.x, w.y = stelle * 2.0, 0.0
        w.welt_punkte = [(stelle * 2.0 + px, py) for px, py in tuer()]
        w.bereit()
        ergebnisse.append(w.anfrage())
    assert ergebnisse == [('succeeded', 'zurueckgesetzt')] * 3 + [
        ('aborted', 'letzte_rueckfahrt')]
    assert w.a.stand()['rueckfahrten_fahrt'] == 4


def test_neue_fahrt_setzt_die_zaehler_zurueck():
    w = Welt()
    w.bereit()
    w.anfrage()
    fahrt = w.a.fahrt
    w.status = leerlauf_status()
    w.schritt(0.5)
    w.status = fahrt_status(room='bad')
    w.x, w.y = -0.02, 0.0
    w.schritt(0.5)
    assert w.a.fahrt == fahrt + 1
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    assert w.a.stand()['rueckfahrten_fahrt'] == 1


def test_nullfolge_der_vorigen_fahrt_ist_kein_anlass():
    w = Welt()
    w.bereit()                        # Halt des Reglers in Fahrt 1
    w.status = fahrt_status(room='bad')
    w.schritt(0.5, ohne_tick=True)    # neue Fahrt beginnt, Regler noch nicht
    status, kennwort = w.anfrage()
    assert (status, kennwort) == ('aborted', 'keine_engstelle')
    assert w.a.stand()['untergrund'] == 'kein_weg'
    assert not any(v < 0.0 for _t, v, _z in w.befehle)


@pytest.mark.parametrize('stoerung,kennwort,untergrund', [
    ('scan', 'eingang_alt', ''),
    ('odom', 'eingang_alt', ''),
    ('tor', 'eingang_alt', ''),
    ('status', 'eingang_alt', ''),
    ('unplausibel', 'eingang_alt', ''),
    ('mission_beendet', 'mission_beendet', ''),
    ('abbruch_angefordert', 'mission_beendet', ''),
    ('andere_phase', 'mission_beendet', ''),
    ('bewegt_sich', 'kein_stillstand', ''),
    ('haltebereich', 'haltebereich_belegt', ''),
    ('kein_regler', 'keine_engstelle', 'kein_weg'),
    ('tor_gesperrt_vorher', 'keine_engstelle', 'tor_gesperrt_vorher'),
    ('kein_laserhindernis', 'kein_laserhindernis', ''),
    ('kein_halt', 'keine_engstelle', 'kein_halt'),
    ('nichts_im_rand', 'keine_engstelle', 'nichts_im_rand'),
    ('versuche', 'versuche', ''),
    ('wuerde_belegt', 'haltebereich_belegt', 'wuerde_belegt'),
])
def test_pruefung_je_grund_ohne_fahrbefehl(stoerung, kennwort, untergrund):
    w = Welt()
    halt = True
    if stoerung in ('scan', 'odom', 'tor', 'status'):
        w.aus.add(stoerung)
    elif stoerung == 'unplausibel':
        w.scan_unplausibel = True
    elif stoerung == 'mission_beendet':
        w.status = leerlauf_status()
    elif stoerung == 'abbruch_angefordert':
        w.status = fahrt_status(cancel=True)
    elif stoerung == 'andere_phase':
        w.status = fahrt_status(phase='nav2_ziel_senden')
    elif stoerung == 'bewegt_sich':
        w.drift_v = 0.05
    elif stoerung == 'haltebereich':
        w.welt_punkte = tuer() + [(0.36, -0.1 + 0.05 * i) for i in range(4)]
    elif stoerung == 'kein_regler':
        halt = False
    elif stoerung == 'tor_gesperrt_vorher':
        halt = False
        w.schritt(0.5, ohne_tick=True)
        for _ in range(20):
            w.a.regler(w.t, 0.08, 0.0)
            w.a.tor_befehl(w.t + 0.001, 0.0, 0.0)
            w.schritt(0.05, ohne_tick=True)
    elif stoerung == 'kein_laserhindernis':
        halt = False
        w.schritt(0.5, ohne_tick=True)
        w.regler(0.08, 1.0)
    elif stoerung == 'kein_halt':
        halt = False
        w.schritt(0.5, ohne_tick=True)
        w.drift_v = 0.05
        w.regler(0.08, 3.0)
        w.drift_v = 0.0
    elif stoerung == 'nichts_im_rand':
        w.welt_punkte = []
    elif stoerung == 'versuche':
        w.tor['rueckfahrten'] = 4
    elif stoerung == 'wuerde_belegt':
        w.welt_punkte = tuer() + [(0.20 + 0.02 * i, 0.24) for i in range(4)]
    if stoerung in ('scan', 'odom', 'tor', 'status'):
        w.schritt(1.5, ohne_tick=True)
    else:
        w.bereit(halt=halt)
    status, wort = w.anfrage()
    assert (status, wort) == ('aborted', kennwort)
    assert w.a.stand()['untergrund'] == untergrund
    assert w.befehle_der_anfrage() == [], 'Fahrbefehl ohne bestandene Pruefung'
    assert w.a.stand()['rueckfahrten_fahrt'] == 0


def test_pfosten_an_der_flanke_kuerzt_das_ziel():
    w = Welt(punkte=tuer() + [(0.0 + 0.02 * i, 0.24) for i in range(4)])
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    # Vorschau 0,30 m, minus zwei Anhaltewege
    assert -w.x == pytest.approx(0.30 - 2 * fs.ANHALTEWEG_M, abs=0.01)


@pytest.mark.parametrize('grund,spur_grund,tor_grund', [
    (fs.GRUND_KEINE_SPUR, 'rueckfahrt', 'rueckfahrt'),
    (fs.GRUND_SPUR_ZU_KURZ, '', ''),
    (fs.GRUND_SPUR_ZU_ALT, '', ''),
])
def test_tor_lehnt_mit_spurgrund_ab(grund, spur_grund, tor_grund):
    w = Welt()
    w.tor_erlaubt = None
    w.tor_sperrgrund, w.tor_spur_grund = grund, spur_grund
    w.bereit()
    assert w.anfrage() == ('aborted', grund)
    assert w.a.stand()['tor_grund'] == tor_grund
    assert w.x == pytest.approx(0.0)
    # gesendet hat er nur bis zur Antwort des Tors (0,5 s), dann Nullen
    rueck = [b for b in w.befehle_der_anfrage() if b[1] < 0.0]
    assert 0 < len(rueck) <= modul.TOR_ANTWORT_S * modul.COMMAND_RATE_HZ + 1
    assert w.befehle_der_anfrage()[-1][1] == 0.0


def _gemeldete_zustaende(w, max_s=20.0):
    """Eine Anfrage; je Schritt (Zustand im Stand, Zaehler des Tors)."""
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    assert anfrage is not None
    folge = []
    ende = w.t + max_s
    while w.a.ergebnis(anfrage) is None and w.t < ende:
        w.schritt()
        folge.append((w.a.stand()['zustand'], w.tor['rueckfahrten'], w.a.zustand))
    return w.a.ergebnis(anfrage), folge


@pytest.mark.parametrize('grund', [fs.GRUND_SPUR_ZU_KURZ, fs.GRUND_KEINE_SPUR,
                                   'stetigkeit'])
def test_stand_nie_faehrt_zurueck_wenn_das_tor_ablehnt(grund):
    """Befund der Gegenpruefung (Lauf fk_g1_kammer_gedreht): Der Knoten bot
    dem Tor den Rueckwaertsbefehl an und meldete dabei schon faehrt_zurueck;
    der mission_manager zeigte „setzt kurz zurueck (1. Mal)“, obwohl das Tor
    ablehnte. Jetzt bleibt der Stand bis zur Freigabe auf prueft."""
    w = Welt()
    w.tor_erlaubt = None
    w.tor_sperrgrund, w.tor_spur_grund = grund, ''
    w.bereit()
    ergebnis, folge = _gemeldete_zustaende(w)
    assert ergebnis[0] == 'aborted'
    assert any(intern == 'faehrt_zurueck' for _z, _n, intern in folge), \
        'der Knoten hat das Tor gar nicht gefragt'
    assert all(zustand != 'faehrt_zurueck' for zustand, _n, _i in folge)
    assert {zustand for zustand, _n, _i in folge} <= {'prueft', 'fertig'}


def test_stand_faehrt_zurueck_erst_nach_freigabe_des_tors():
    w = Welt()
    w.bereit()
    ergebnis, folge = _gemeldete_zustaende(w)
    assert ergebnis == ('succeeded', 'zurueckgesetzt')
    gemeldet = [i for i, (zustand, _n, _i) in enumerate(folge)
                if zustand == 'faehrt_zurueck']
    assert gemeldet, 'die Rueckfahrt wurde nie gemeldet'
    # vorher hat der Knoten das Tor schon gefragt (intern faehrt_zurueck)
    assert folge[gemeldet[0] - 1][2] == 'faehrt_zurueck'
    assert folge[gemeldet[0] - 1][0] == 'prueft'
    # gemeldet erst, wenn der Zaehler des Tors gestiegen ist
    assert all(n >= 1 for _z, n, _i in folge[gemeldet[0]:])


def test_tor_gesperrt_mit_sperrgrund():
    w = Welt()
    w.tor_erlaubt = None
    w.tor_sperrgrund, w.tor_spur_grund = 'stetigkeit', ''
    w.bereit()
    assert w.anfrage() == ('aborted', 'tor_gesperrt')
    assert w.a.stand()['tor_grund'] == 'stetigkeit'


@pytest.mark.parametrize('grund,kennwort,tor_grund', [
    ('abweichung', 'abweichung', ''),
    ('haltebereich_belegt', 'haltebereich_belegt', ''),
    ('lage', 'tor_gesperrt', 'lage'),
    ('not_aus', 'tor_gesperrt', 'not_aus'),
    # seit der Gegenpruefung beendet das Tor selbst nach Frist und ohne
    # Fortschritt; der Knoten meldet das als eigenes Kennwort
    ('zeit', 'zeit', ''),
    ('ohne_fortschritt', 'ohne_fortschritt', ''),
])
def test_tor_beendet_die_rueckfahrt(grund, kennwort, tor_grund):
    w = Welt()
    w.tor_ende = (0.10, grund)
    w.bereit()
    assert w.anfrage() == ('aborted', kennwort)
    assert w.a.stand()['tor_grund'] == tor_grund
    assert w.a.stand()['rueckfahrten_fahrt'] == 1
    assert w.a.stand()['strecke_m'] == pytest.approx(0.10, abs=0.01)
    assert w.befehle_der_anfrage()[-1][1] == 0.0


def test_weg_des_tors_zaehlt_als_ziel_erreicht():
    w = Welt()
    w.tor_erlaubt = 0.30              # Tor endet bei 0,26 mit weg
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    assert -w.x == pytest.approx(0.30 - 2 * fs.ANHALTEWEG_M, abs=0.01)


def test_drehring_frei_beendet_frueh_aber_nicht_vor_0_15_m():
    w = Welt(punkte=tuer_vorn())
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    assert 0.15 <= -w.x < 0.36


def test_ohne_fortschritt_unter_0_15_m():
    w = Welt()
    w.folgt = 0.0                     # etwas steht dahinter
    w.bereit()
    beginn = w.t
    assert w.anfrage() == ('aborted', 'ohne_fortschritt')
    assert w.t - beginn < 0.3 + modul.TOR_ANTWORT_S + modul.OHNE_FORTSCHRITT_S + 1.5
    assert w.befehle_der_anfrage()[-1][1] == 0.0


def test_ohne_fortschritt_nach_0_15_m_wie_ziel():
    w = Welt()
    w.tor_ende = (0.18, None)         # ab hier steht Amadeus (Tor bleibt aktiv)

    def stecken():
        if -w.x >= 0.18:
            w.folgt = 0.0
    alt = w._bewegen

    def bewegen():
        stecken()
        alt()
    w._bewegen = bewegen
    w.tor_ende = None
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    assert -w.x == pytest.approx(0.18, abs=0.01)


def test_zeit_ueberschritten_bei_langsamer_fahrt():
    w = Welt()
    w.folgt = 0.15                    # 7 mm/s: Fortschritt, aber zu langsam
    w.bereit()
    assert w.anfrage(max_s=30.0) == ('aborted', 'zeit')


def test_eingang_alt_waehrend_der_rueckfahrt():
    w = Welt()
    w.tor_ende = None
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    bis(w, lambda: not (w.a.zustand != 'faehrt_zurueck' or -w.x < 0.05))
    w.aus.add('scan')
    bis(w, lambda: not (w.a.ergebnis(anfrage) is None))
    assert w.a.ergebnis(anfrage) == ('aborted', 'eingang_alt')
    w.schritt(0.4)
    assert w.befehle[-1][1] == 0.0


def test_raumfahrt_endet_waehrend_der_rueckfahrt():
    w = Welt()
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    bis(w, lambda: not (w.a.zustand != 'faehrt_zurueck' or -w.x < 0.05))
    w.status = leerlauf_status()
    bis(w, lambda: not (w.a.ergebnis(anfrage) is None))
    assert w.a.ergebnis(anfrage) == ('aborted', 'mission_beendet')
    w.schritt(0.4)
    nullen = [b for b in w.befehle if b[2] == 'fertig']
    assert len(nullen) == modul.NULLEN and all(v == 0.0 for _t, v, _z in nullen)


def test_abbruchwunsch_nullen_und_canceled():
    w = Welt()
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    bis(w, lambda: not (w.a.zustand != 'faehrt_zurueck' or -w.x < 0.05))
    w.a.abbrechen(w.t, anfrage)
    assert w.a.ergebnis(anfrage) == ('canceled', 'abgebrochen')
    assert w.a.stand()['zustand'] == 'fertig'
    w.schritt(0.4)
    nullen = [b for b in w.befehle if b[2] == 'fertig']
    assert len(nullen) == modul.NULLEN and all(v == 0.0 for _t, v, _z in nullen)


def test_abbruchwunsch_in_der_pruefung_ohne_befehl():
    w = Welt()
    w.drift_v = 0.05                  # wartet auf Stillstand
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    w.schritt(0.3)
    assert w.a.zustand == 'prueft'
    w.a.abbrechen(w.t, anfrage)
    assert w.a.ergebnis(anfrage) == ('canceled', 'abgebrochen')
    w.schritt(0.4)
    assert w.befehle == []


def test_zweites_ziel_ist_belegt_ohne_wirkung():
    w = Welt()
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    w.schritt(0.2)
    assert w.a.anfrage_beginnen(w.t, 0.40, 0.05) is None
    assert w.a.anfrage == anfrage
    bis(w, lambda: not (w.a.ergebnis(anfrage) is None))
    assert w.a.ergebnis(anfrage) == ('succeeded', 'zurueckgesetzt')


def test_kein_stillstand_nach_den_nullen():
    w = Welt()
    w.nachlauf = 5.0                  # rollt nach Null weiter
    # das Tor endet nicht vor dem Ziel des Knotens (sonst haelt die Welt mit
    # dem Ende des Tors an; seit der Rampe faellt der Takt anders)
    w.tor_erlaubt = 0.42
    w.bereit()
    assert w.anfrage() == ('aborted', 'kein_stillstand')


def test_ziel_der_aktion_nur_als_obergrenze():
    w = Welt()
    w.bereit()
    assert w.anfrage(ziel_x=0.25, tempo=0.03) == ('succeeded', 'zurueckgesetzt')
    assert -w.x == pytest.approx(0.25 - 2 * fs.ANHALTEWEG_M, abs=0.01)
    # Anlauf -0,008, Rampe, dann das Tempo des Ziels
    werte = [v for _t, v, _z in w.befehle if v < 0.0]
    assert min(werte) == -0.03 and werte[-1] == -0.03
    assert werte[0] == -gl.KNOTEN_ANLAUF_MPS
    # groessere Werte heben die Grenzen nicht an
    w2 = Welt()
    w2.bereit()
    w2.anfrage(ziel_x=5.0, tempo=1.0)
    assert min(v for _t, v, _z in w2.befehle if v < 0.0) == -modul.BEFEHL_MPS
    assert -w2.x <= 0.40


def test_fehler_im_ablauf_endet_mit_nullen():
    w = Welt()
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    bis(w, lambda: not (w.a.zustand != 'faehrt_zurueck' or -w.x < 0.05))
    w.a._start_pose = None            # eingespielter Fehler
    bis(w, lambda: not (w.a.ergebnis(anfrage) is None))
    assert w.a.ergebnis(anfrage) == ('aborted', 'eingang_alt')
    assert any(stufe == 'error' for stufe, _ in w.a.log)


# ---------------------------------------------------------------------------
#  Stand, Kennwoerter, Grenzen
# ---------------------------------------------------------------------------

def test_stand_im_schema_der_meldungen():
    from mission_manager import freikommen_meldung as fm
    assert modul.STAND_SCHEMA == fm.STAND_SCHEMA
    assert modul.STAND_FELDER == fm.STAND_FELDER
    assert modul.ZUSTAENDE == fm.ZUSTAENDE
    assert modul.LAUFEND == fm.LAUFENDE_ZUSTAENDE
    assert modul.KENNWOERTER == fm.KENNWOERTER
    assert modul.KENNWORT_ERFOLG == fm.KENNWORT_ERFOLG
    assert set(fb.UNTERGRUENDE) == set(fm.UNTERGRUENDE)
    assert tor_modul.FREIKOMMEN_MAX_JE_FAHRT == fm.RUECKFAHRTEN_JE_FAHRT
    assert tor_modul.FREIKOMMEN_MAX_JE_STELLE == fm.RUECKFAHRTEN_JE_STELLE
    w = Welt()
    w.bereit()
    w.anfrage()
    stand = w.a.stand()
    assert tuple(stand) == fm.STAND_FELDER
    assert fm.status_lesen(json.dumps(stand)) is not None


def test_jeder_endstand_ist_lesbar():
    from mission_manager import freikommen_meldung as fm
    for kennwort in modul.KENNWOERTER:
        a = FreikommenAblauf(start='x')
        a.anfrage_beginnen(0.0)
        a._ende(0.0, kennwort, untergrund=(
            'kein_weg' if kennwort == 'keine_engstelle' else ''),
            tor_grund='lage')
        assert fm.status_lesen(json.dumps(a.stand())) is not None, kennwort


def test_tempo_und_grenzen():
    """Gegenpruefung F0 (Befund 2): Der Knoten faehrt genau die Grenze des
    Fahrtors, mit der auch bei stehendem Rad keine Ecke ueber 0,050 m/s
    laeuft."""
    assert modul.BEFEHL_MPS == tor_modul.FREIKOMMEN_MAX_RUECK_MPS == gl.FAHRT_MAX_MPS
    assert modul.OHNE_FORTSCHRITT_S <= 3.0
    # Frist der ganzen Anfrage unter dem Waechter des mission_manager
    from mission_manager import freikommen_meldung as fm
    ziel = fs.RUECK_MAX_M - 2 * fs.ANHALTEWEG_M
    laengste = (modul.STILLSTAND_FRIST_S + modul.TOR_ANTWORT_S
                + ziel / modul.BEFEHL_MPS + modul.OHNE_FORTSCHRITT_S
                + modul.ZEIT_RESERVE_S + modul.NULLEN / modul.COMMAND_RATE_HZ
                + modul.HALT_RUHE_S + 0.2)
    assert laengste < fm.ANFRAGE_HOECHSTENS_S
    # Frist der Fahrt allein unter time_allowance des Baums
    assert (ziel / modul.BEFEHL_MPS + modul.OHNE_FORTSCHRITT_S
            + modul.ZEIT_RESERVE_S) < fm.BACKUP_ZEITRAHMEN_S


@pytest.mark.parametrize('kwargs,fehler', [
    ({'befehl_mps': 0.05}, 'befehl_mps'),
    ({'befehl_mps': 0.0}, 'befehl_mps'),
    ({'ohne_fortschritt_s': 3.5}, 'ohne_fortschritt_s'),
    ({'punkte_mehr_als': -1}, 'punkte_mehr_als'),
    ({'scan_alter_s': math.nan}, 'scan_alter_s'),
])
def test_ungueltige_werte(kwargs, fehler):
    with pytest.raises(ValueError, match=fehler):
        FreikommenAblauf(**kwargs)


def test_befehl_gerundet_unter_der_grenze():
    import yaml
    params = yaml.safe_load(
        (REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
        .read_text(encoding='utf-8'))
    p = next(iter(params.values()))['ros__parameters']
    radius, getriebe = p['wheel_radius_m'], p['gear_ratio']
    motor = round(modul.BEFEHL_MPS / (2 * math.pi * radius) * 60 * getriebe)
    rad = motor / getriebe / 60 * 2 * math.pi * radius
    assert rad <= 0.050
    # auch mit einem stehenden Rad keine Ecke ueber 0,050 m/s
    assert gl.eckentempo(-rad, 0.0) <= gl.TEMPO_MAX_MPS


def test_tor_stand_lesen():
    gut = {'schema': tor_modul.FREIKOMMEN_STAND_SCHEMA, 'aktiv': True,
           'zulaessig_m': 0.4, 'gefahren_m': 0.1, 'rueckfahrten': 1,
           'sperrgrund': '', 'spur_grund': ''}
    assert modul.tor_stand_lesen(json.dumps(gut))['aktiv'] is True
    for kaputt in ({**gut, 'schema': 'x'}, {**gut, 'aktiv': 1},
                   {**gut, 'rueckfahrten': -1}, {**gut, 'zulaessig_m': math.nan},
                   {**gut, 'sperrgrund': None}):
        assert modul.tor_stand_lesen(json.dumps(kaputt)) is None
    assert modul.tor_stand_lesen('kein json') is None
    assert modul.tor_stand_lesen(None) is None


def test_quelltext_sendet_nur_auf_den_eingang_des_tors():
    text = (PACKAGE_ROOT / 'robot_navigation' / 'freikommen.py').read_text(encoding='utf-8')
    assert modul.COMMAND_TOPIC == '/cmd_vel_freikommen_raw'
    assert text.count('create_publisher(Twist') == 1
    assert "'/cmd_vel_nav'," not in text
    # /cmd_vel nur gelesen und nur im Paket Annaeherung (KONZEPT 10.44)
    assert text.count("'/cmd_vel'") == 1
    assert "themen['monitor_aus_topic'] = parameter('monitor_aus_topic', '/cmd_vel')" in text
    assert "Twist, themen['monitor_aus_topic'], self._on_monitor_ausgang, 10)" in text


# ---------------------------------------------------------------------------
#  Echter Knoten (rclpy, lokal in der Testdomaene)
# ---------------------------------------------------------------------------

class _Log:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append(
            (level, str(message)))


@pytest.fixture
def ros():
    import rclpy
    assert os.environ.get('ROS_LOCALHOST_ONLY') == '1'
    assert os.environ.get('ROS_DOMAIN_ID', '0') not in ('', '0')
    zustand = {'knoten': [], 'executor': None, 'thread': None}

    def starten(*parameters, log=None):
        args = ['--ros-args']
        for parameter in parameters:
            args += ['-p', parameter]
        rclpy.init(args=args)
        node = modul.Freikommen()
        if log is not None:
            node.get_logger = lambda: log
        zustand['knoten'].append(node)
        return node

    def drehen(*nodes):
        from rclpy.executors import MultiThreadedExecutor
        executor = MultiThreadedExecutor(num_threads=4)
        for node in nodes:
            executor.add_node(node)
        zustand['executor'] = executor
        stop = threading.Event()
        zustand['stop'] = stop
        thread = threading.Thread(
            target=lambda: tor_modul.spin_passive_gate(executor, stop.is_set),
            daemon=True)
        thread.start()
        zustand['thread'] = thread

    starten.drehen = drehen
    starten.zustand = zustand
    yield starten
    if zustand['thread'] is not None:
        zustand['stop'].set()
        zustand['thread'].join(timeout=5.0)
        zustand['executor'].shutdown()
    for node in zustand['knoten']:
        node.destroy_node()
    if rclpy.ok():
        rclpy.shutdown()


def _themen(entities):
    return sorted((e.topic_name, e.msg_type.__name__) for e in entities
                  if e.topic_name not in ('/rosout', '/parameter_events'))


PARAMETER = {
    'befehl_mps': 0.036, 'rand_m': 0.15, 'punkte_mehr_als': 3,
    'regler_halt_s': 1.25, 'anfrage_frist_s': 3.0, 'gesperrt_ab_s': 0.25,
    'gesperrt_fenster_s': 10.0, 'bewegt_m': 0.10, 'bewegt_rad': 0.05,
    'scan_alter_s': 0.3, 'stand_alter_s': 0.5, 'stillstand_s': 0.3,
    'ohne_fortschritt_s': 2.5, 'fortschritt_m': 0.01, 'drehring_m': 0.55,
    'tor_status_topic': '/fahrtor/freikommen_json',
    'status_topic': '/freikommen/status_json', 'odom_topic': '/odom',
    'scan_topic': '/scan_normiert',
    'mission_status_topic': '/mission_manager/status_json',
    'regler_topic': '/cmd_vel_nav_raw', 'tor_topic': '/cmd_vel_nav',
    'scan_frame': 'laser_frame', 'base_frame': 'base_link',
    'scan_min_valid_points': 50,
    # Commit G4: gebogenes Freikommen, Vorgabe false (Themen nur mit true)
    'gebogen': False,
    # Paket Annaeherung (KONZEPT 10.44), Vorgabe false (Themen nur mit true)
    'annaeherung': False,
}
EMPFAENGER = [
    ('/cmd_vel_nav', 'Twist'), ('/cmd_vel_nav_raw', 'Twist'),
    ('/fahrtor/freikommen_json', 'String'),
    ('/mission_manager/status_json', 'String'), ('/odom', 'Odometry'),
    ('/scan_normiert', 'LaserScan'), ('/tf', 'TFMessage'),
    ('/tf_static', 'TFMessage'),
]


def test_echter_knoten_themen_parameter_aktion(ros):
    log = _Log()
    node = ros(log=log)
    assert node.get_name() == 'freikommen'
    assert _themen(node.publishers) == [
        ('/cmd_vel_freikommen_raw', 'Twist'), ('/freikommen/status_json', 'String')]
    stand = [p for p in node.publishers if p.topic_name == '/freikommen/status_json']
    assert stand[0].qos_profile.durability.name == 'TRANSIENT_LOCAL'
    assert stand[0].qos_profile.depth == 1
    assert _themen(node.subscriptions) == EMPFAENGER
    for name, wert in PARAMETER.items():
        assert node.get_parameter(name).value == wert, name
        assert node.describe_parameter(name).read_only is True, name
    names = {name for name in node._parameters
             if name not in ('use_sim_time', 'start_type_description_service')}
    assert names == set(PARAMETER)
    from rclpy.action import get_action_server_names_and_types_by_node
    ende = time.monotonic() + 3.0
    server = []
    while time.monotonic() < ende and not server:
        server = get_action_server_names_and_types_by_node(node, 'freikommen', '/')
        time.sleep(0.05)
    assert server == [('/freikommen', ['nav2_msgs/action/BackUp'])]
    assert sorted(round(t.timer_period_ns / 1e9, 3) for t in node.timers) == [0.05, 0.5]


@pytest.mark.parametrize('parameters,fehler', [
    (('befehl_mps:=0.06',), 'befehl_mps'),
    (('ohne_fortschritt_s:=4.0',), 'ohne_fortschritt_s'),
    (("status_topic:=' '",), 'status_topic'),
    (('scan_min_valid_points:=0',), 'scan_min_valid_points'),
])
def test_echter_knoten_startet_nicht(ros, parameters, fehler):
    with pytest.raises(ValueError, match=fehler):
        ros(*parameters)


def test_echter_knoten_lehnt_aenderung_zur_laufzeit_ab(ros):
    from rclpy.parameter import Parameter
    node = ros()
    for name, wert in (('befehl_mps', 0.01), ('status_topic', '/anders')):
        result, = node.set_parameters([Parameter(name, value=wert)])
        assert result.successful is False, name


def _scan_nachricht(punkte_bl, strahlen=720):
    """LaserScan (laser_frame) mit Punkten in base_link; sonst 3 m."""
    scan = LaserScan()
    scan.header.frame_id = 'laser_frame'
    scan.angle_min = -math.pi
    scan.angle_increment = 2 * math.pi / strahlen
    scan.angle_max = scan.angle_min + scan.angle_increment * (strahlen - 1)
    scan.range_min, scan.range_max = 0.02, 25.0
    ranges = [3.0] * strahlen
    lx, ly = LASER_TF[0][0], LASER_TF[0][1]
    for px, py in punkte_bl:
        winkel_bl = math.atan2(py - ly, px - lx)
        winkel = winkel_bl - math.pi / 2          # Laser um +90 Grad gedreht
        index = int(round((winkel - scan.angle_min) / scan.angle_increment)) % strahlen
        ranges[index] = math.hypot(px - lx, py - ly)
    scan.ranges = [float(r) for r in ranges]
    return scan


class Spielwelt:
    """Gespielte Welt fuer den echten Knoten: Fahrtor, Odometrie, Laser, Status."""

    def __init__(self, node_ros):
        from rclpy.action import ActionClient
        from nav2_msgs.action import BackUp
        from rclpy.qos import QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy
        self.n = node_ros
        self.BackUp = BackUp
        self.client = ActionClient(node_ros, BackUp, 'freikommen')
        self.p_tor = node_ros.create_publisher(String, '/fahrtor/freikommen_json', 10)
        self.p_odom = node_ros.create_publisher(Odometry, '/odom', 20)
        self.p_scan = node_ros.create_publisher(LaserScan, '/scan_normiert', 10)
        self.p_status = node_ros.create_publisher(
            String, '/mission_manager/status_json', 10)
        self.p_regler = node_ros.create_publisher(Twist, '/cmd_vel_nav_raw', 10)
        self.p_torbefehl = node_ros.create_publisher(Twist, '/cmd_vel_nav', 10)
        qos = QoSProfile(depth=1)
        qos.reliability = QoSReliabilityPolicy.RELIABLE
        qos.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
        self.lock = threading.Lock()
        self.befehle = []
        self.staende = []
        node_ros.create_subscription(Twist, '/cmd_vel_freikommen_raw', self._befehl, 50)
        node_ros.create_subscription(String, '/freikommen/status_json', self._stand, qos)
        self.x = 0.0
        self.tor = {'schema': tor_modul.FREIKOMMEN_STAND_SCHEMA, 'aktiv': False,
                    'zulaessig_m': 0.0, 'gefahren_m': 0.0, 'rueckfahrten': 0,
                    'sperrgrund': '', 'spur_grund': '', 'gleichlauf': False}
        self.letzter = None
        self.tor_start = None
        self.tor_seit = None
        self.stop = threading.Event()
        self.regler_v = 0.0
        self.regler_an = True
        self.thread = threading.Thread(target=self._lauf, daemon=True)

    def _befehl(self, message):
        with self.lock:
            self.befehle.append((time.monotonic(), message.linear.x, message.linear.y,
                                 message.angular.z))
            self.letzter = (time.monotonic(), message.linear.x)
            if message.linear.x < 0.0 and not self.tor['aktiv'] and self.tor_start is None:
                self.tor.update(aktiv=True, zulaessig_m=0.40, rueckfahrten=1)
                self.tor_start = self.x
                self.tor_seit = time.monotonic()

    def _stand(self, message):
        with self.lock:
            self.staende.append((time.monotonic(), json.loads(message.data)))

    def _lauf(self):
        n = 0
        while not self.stop.is_set():
            n += 1
            with self.lock:
                v = 0.0
                if (self.tor['aktiv'] and self.letzter is not None
                        and time.monotonic() - self.letzter[0] < 0.25
                        and self.letzter[1] < 0.0):
                    v = self.letzter[1]
                self.x += v * 0.02
                if self.tor['aktiv']:
                    # Anlauf-Sicherung nachgestellt: Gleichlauf nach 0,25 s
                    if time.monotonic() - self.tor_seit >= 0.25:
                        self.tor['gleichlauf'] = True
                    self.tor['gefahren_m'] = round(self.tor_start - self.x, 3)
                    if self.letzter is not None and self.letzter[1] == 0.0:
                        self.tor['aktiv'] = False
                tor = dict(self.tor)
            odom = Odometry()
            odom.pose.pose.position.x = self.x
            odom.pose.pose.orientation.w = 1.0
            odom.twist.twist.linear.x = v
            self.p_odom.publish(odom)
            if n % 5 == 0:
                self.p_scan.publish(_scan_nachricht(
                    [(px - self.x, py) for px, py in tuer()]))
                if self.regler_an:
                    message = Twist()
                    message.linear.x = self.regler_v
                    self.p_regler.publish(message)
                    self.p_torbefehl.publish(message)
            if n % 10 == 0:
                self.p_tor.publish(String(data=json.dumps(tor)))
                self.p_status.publish(String(data=json.dumps(fahrt_status())))
            time.sleep(0.02)

    def ziel(self, x=0.21, speed=0.05):
        goal = self.BackUp.Goal()
        goal.target.x = x
        goal.speed = speed
        return goal

    def senden(self, goal):
        assert self.client.wait_for_server(timeout_sec=5.0)
        future = self.client.send_goal_async(goal)
        ende = time.monotonic() + 5.0
        while not future.done() and time.monotonic() < ende:
            time.sleep(0.01)
        handle = future.result()
        assert handle.accepted
        return handle

    @staticmethod
    def warten(future, frist=20.0):
        ende = time.monotonic() + frist
        while not future.done() and time.monotonic() < ende:
            time.sleep(0.01)
        assert future.done(), 'kein Ergebnis'
        return future.result()


@pytest.fixture
def spielwelt(ros):
    import rclpy
    node = ros('regler_halt_s:=0.3', log=_Log())
    node._laser_pose = turn_area.laser_transform(LASER_TF)
    helfer = rclpy.create_node('freikommen_spielwelt')
    ros.zustand['knoten'].append(helfer)
    welt = Spielwelt(helfer)
    ros.drehen(node, helfer)
    welt.thread.start()
    yield node, welt
    welt.stop.set()
    welt.thread.join(timeout=2.0)


def _halt_des_reglers(welt):
    welt.regler_v = 0.08
    time.sleep(0.3)
    welt.regler_v = 0.0
    time.sleep(0.8)


def test_echter_knoten_rueckfahrt_ergebnis_und_luecken(spielwelt):
    from action_msgs.msg import GoalStatus
    node, welt = spielwelt
    _halt_des_reglers(welt)
    handle = welt.senden(welt.ziel())
    antwort = welt.warten(handle.get_result_async())
    ergebnis_zeit = time.monotonic()
    assert antwort.status == GoalStatus.STATUS_SUCCEEDED
    result = antwort.result
    assert hasattr(result, 'total_elapsed_time')
    assert result.total_elapsed_time.sec + result.total_elapsed_time.nanosec / 1e9 > 1.0
    if hasattr(result, 'error_msg'):
        assert result.error_msg == 'zurueckgesetzt'
    time.sleep(0.5)
    with welt.lock:
        befehle = list(welt.befehle)
        staende = list(welt.staende)
    rueck = [b for b in befehle if b[1] < 0.0]
    assert rueck, 'keine Rueckfahrt gesendet'
    assert all(b[1] >= -modul.BEFEHL_MPS - 1e-9 and b[1] <= 0.0 and b[2] == 0.0
               and b[3] == 0.0
               for b in befehle)
    luecken = [b[0] - a[0] for a, b in zip(rueck, rueck[1:])]
    assert max(luecken) < 0.15, max(luecken)
    assert befehle[-1][1] == 0.0
    ende = [t for t, s in staende if s['zustand'] == 'fertig'
            and s['kennwort'] == 'zurueckgesetzt']
    assert ende and ende[0] <= ergebnis_zeit, 'Endstand nicht vor dem Ergebnis'
    assert -welt.x == pytest.approx(0.21 - 2 * fs.ANHALTEWEG_M, abs=0.02)


def test_echter_knoten_abbruch_canceled_mit_nullen(spielwelt):
    from action_msgs.msg import GoalStatus
    node, welt = spielwelt
    _halt_des_reglers(welt)
    handle = welt.senden(welt.ziel(x=0.40))
    ende = time.monotonic() + 5.0
    while time.monotonic() < ende:
        with welt.lock:
            if any(b[1] < 0.0 for b in welt.befehle):
                break
        time.sleep(0.01)
    time.sleep(0.3)
    welt.warten(handle.cancel_goal_async(), frist=5.0)
    antwort = welt.warten(handle.get_result_async())
    assert antwort.status == GoalStatus.STATUS_CANCELED
    time.sleep(0.5)
    with welt.lock:
        befehle = list(welt.befehle)
        staende = list(welt.staende)
    assert befehle[-1][1] == 0.0
    assert staende[-1][1]['kennwort'] == 'abgebrochen'
    assert -welt.x < 0.36


def test_echter_knoten_zweites_ziel_belegt(spielwelt):
    from action_msgs.msg import GoalStatus
    node, welt = spielwelt
    welt.regler_an = False            # erstes Ziel wartet in der Pruefung? nein:
    welt.regler_an = True
    _halt_des_reglers(welt)
    erstes = welt.senden(welt.ziel())
    time.sleep(0.2)
    zweites = welt.senden(welt.ziel())
    antwort2 = welt.warten(zweites.get_result_async(), frist=5.0)
    assert antwort2.status == GoalStatus.STATUS_ABORTED
    if hasattr(antwort2.result, 'error_msg'):
        assert antwort2.result.error_msg == 'belegt'
    antwort1 = welt.warten(erstes.get_result_async())
    assert antwort1.status == GoalStatus.STATUS_SUCCEEDED


def test_echter_knoten_ohne_anlass_kein_befehl(spielwelt):
    from action_msgs.msg import GoalStatus
    node, welt = spielwelt
    welt.regler_an = False            # der Regler lief nicht: kein_weg
    time.sleep(0.8)
    handle = welt.senden(welt.ziel())
    antwort = welt.warten(handle.get_result_async(), frist=5.0)
    assert antwort.status == GoalStatus.STATUS_ABORTED
    time.sleep(0.3)
    with welt.lock:
        befehle = list(welt.befehle)
        staende = list(welt.staende)
    assert befehle == []
    assert staende[-1][1]['kennwort'] == 'keine_engstelle'
    assert staende[-1][1]['untergrund'] == 'kein_weg'


# ---------------------------------------------------------------------------
#  Anlauf-Sicherung (KONZEPT 10.20 b): Anlauf -0,008, Rampe erst nach dem
#  Gleichlauf laut Stand des Fahrtors
# ---------------------------------------------------------------------------

def test_tor_stand_mit_gleichlauf():
    stand = {'schema': tor_modul.FREIKOMMEN_STAND_SCHEMA, 'aktiv': True,
             'zulaessig_m': 0.4, 'gefahren_m': 0.1, 'rueckfahrten': 1,
             'sperrgrund': '', 'spur_grund': '', 'gleichlauf': True}
    assert modul.tor_stand_lesen(json.dumps(stand))['gleichlauf'] is True
    ohne = {k: v for k, v in stand.items() if k != 'gleichlauf'}
    assert modul.tor_stand_lesen(json.dumps(ohne))['gleichlauf'] is False
    for falsch in (1, 'ja', None):
        assert modul.tor_stand_lesen(json.dumps(dict(stand, gleichlauf=falsch))) is None


def test_ohne_gleichlauf_des_tors_nur_anlauf():
    """Meldet das Tor nie Gleichlauf, faehrt der Knoten nur -0,008 und endet
    mit seiner Frist."""
    w = Welt()
    w.gleichlauf_nach = None
    w.bereit()
    status, kennwort = w.anfrage(max_s=30.0)
    assert (status, kennwort) == ('aborted', 'zeit')
    rueck = {v for _t, v, _z in w.befehle_der_anfrage() if v < 0.0}
    assert rueck == {-gl.KNOTEN_ANLAUF_MPS}
    pruefe_befehle(w)


def test_rampe_beginnt_erst_mit_dem_gleichlauf_und_dauert_etwa_0_7_s():
    w = Welt()
    w.gleichlauf_nach = 0.8
    w.bereit()
    w.anfrage()
    rueck = [(t, v) for t, v, _z in w.befehle_der_anfrage() if v < 0.0]
    t0 = rueck[0][0]
    anlauf = [t for t, v in rueck if v == -gl.KNOTEN_ANLAUF_MPS]
    assert max(anlauf) - t0 >= 0.8 - 0.06
    voll = min(t for t, v in rueck if v == -modul.BEFEHL_MPS)
    rampe = (modul.BEFEHL_MPS - gl.KNOTEN_ANLAUF_MPS) / gl.KNOTEN_RAMPE_MPS2
    assert rampe == pytest.approx(0.7)
    assert rampe - 0.1 <= voll - max(anlauf) <= rampe + 0.25
    pruefe_befehle(w)


def test_gleichlauf_faellt_weg_wieder_anlauf():
    """Meldet das Tor den Gleichlauf nicht mehr, faehrt der Knoten sofort
    wieder -0,008; kommt er zurueck, beginnt die Rampe von vorn."""
    w = Welt()
    w.bereit()
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    bis(w, lambda: bool(w.befehle) and w.befehle[-1][1] == -modul.BEFEHL_MPS)
    w.gleichlauf_nach = None
    w.tor['gleichlauf'] = False
    w._a_tor()
    w.schritt(0.06)
    assert w.befehle[-1][1] == -gl.KNOTEN_ANLAUF_MPS
    w.gleichlauf_nach = 0.0
    w.schritt(0.3)
    letzte = [v for _t, v, _z in w.befehle[-4:]]
    assert -modul.BEFEHL_MPS < min(letzte) < -gl.KNOTEN_ANLAUF_MPS
    bis(w, lambda: not (w.a.ergebnis(anfrage) is None))
    pruefe_befehle(w)


def test_protokoll_mit_wechselnden_stufen_stuerzt_nicht_ab():
    """Befund der Freikommen-Reihe auf G4 (Simulation, 14.12.2026): Nach der ersten
    Rueckfahrt gab der Knoten an derselben Stelle erst 'warn', dann 'info' aus, und rclpy
    warf ValueError ('Logger severity cannot be changed between calls'; Humble und Jazzy
    pruefen das je Aufrufstelle). Mit einem echten Logger von rclpy und den Stufen in der
    Reihenfolge des Ablaufs darf nichts geworfen werden."""
    import rclpy.logging
    logger = rclpy.logging.get_logger('test_freikommen_protokoll_stufen')
    for stufe in ('warn', 'info', 'warn', 'error', 'info', 'warn', 'unbekannt'):
        modul.protokoll_schreiben(logger, stufe, f'Zeile mit Stufe {stufe}')


def test_knoten_gibt_das_protokoll_nur_ueber_eine_aufrufstelle_je_stufe_aus():
    """Kein getattr(logger, stufe)(...) mehr im Knoten; die Ausgabe des Ablaufs geht ueber
    protokoll_schreiben (je Stufe eine eigene Aufrufstelle)."""
    quelle = Path(modul.__file__).read_text(encoding='utf-8')
    assert 'getattr(self.get_logger()' not in quelle
    assert 'protokoll_schreiben(self.get_logger(), stufe, zeile)' in quelle

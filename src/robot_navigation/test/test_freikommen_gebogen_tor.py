"""Fahrtor: gebogenes Freikommen (Commit G2, Schutzbereich).

docs/handkartierung/ENTWURF_GEBOGEN.md 3 und 4. Der Unterschalter
allow_freikommen_gebogen (Vorgabe false, nur mit allow_freikommen) laesst
Amadeus seine eben gefahrene Bewegung rueckwaerts rueckgaengig machen, auch
Boegen und Drehen auf der Stelle. Ablauf: Der Knoten fragt an
(/fahrtor/freikommen_anfrage), das Tor friert den Weg ein und veroeffentlicht
ihn (/fahrtor/freikommen_weg), der erste gueltige Befehl binnen 1 s aktiviert
die Rueckfahrt; jeder Befehl wird gegen den Weg geprueft (Wert, Grenze je Rad,
Rampe, Richtung, Vorschau, Anlauf und Gleichlauf je Rad), jede Odometrie
gegen den Weg (Station) und Raeder gegen Kreisel.

Aufbau wie test_freikommen_tor.py (Tor ueber __new__, gespielte Zeit, eine
kleine Welt, in der Amadeus dem Ausgang ideal folgt; der Kreisel misst die
wahre Drehung, die Raeder den Ausgang). Echte Knoten nur in der Testdomaene.
"""
import json
import math
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace

import pytest
from geometry_msgs.msg import Twist
from rclpy.qos import QoSDurabilityPolicy
from std_msgs.msg import Bool, String

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import freikommen_gleichlauf as gl  # noqa: E402
from robot_navigation import freikommen_weg as fw  # noqa: E402
from robot_navigation.cmd_vel_mission_gate import (  # noqa: E402
    FREIKOMMEN_ANFRAGE_SCHEMA,
    FREIKOMMEN_ANFRAGE_THEMA,
    FREIKOMMEN_GEBOGEN_GRUENDE,
    FREIKOMMEN_GEBOGEN_MAX_W,
    FREIKOMMEN_GEBOGEN_STAND_SCHEMA,
    FREIKOMMEN_MODE,
    FREIKOMMEN_SPERRGRUENDE,
    FREIKOMMEN_STAND_SCHEMA,
    FREIKOMMEN_WEG_BEREIT_S,
    FREIKOMMEN_WEG_THEMA,
    CmdVelMissionGate,
    freikommen_anfrage_lesen,
    freikommen_gebogen_checked,
    freikommen_gebogen_values_valid,
)
from test_freikommen_tor import (  # noqa: E402
    EPOCHE, EPOCHE_2, IDLE, LASER_TF, MAST, RAUMFAHRT, ROOM, STRAHLEN, TAKT, Uhr,
    Welt, _echtes_tor, is_zero, laser_scan, make_gate, odom, twist, werte,
)


@pytest.fixture
def uhr(monkeypatch):
    clock = Uhr()
    monkeypatch.setattr(tor_modul, 'time', clock)
    return clock


def make_gebogen(uhr):
    """Tor wie im Start mit freikommen und freikommen_gebogen."""
    gate, output, log, stand = make_gate(uhr)
    gate._allow_freikommen_gebogen = True
    CmdVelMissionGate._init_freikommen_gebogen_state(gate)
    wege = []
    gate._freikommen_weg_pub = SimpleNamespace(publish=wege.append)
    return gate, output, log, stand, wege


def anfrage_text(nummer):
    return String(data=json.dumps({'schema': FREIKOMMEN_ANFRAGE_SCHEMA,
                                   'anfrage': nummer}))


class Knoten:
    """Knoten freikommen, gebogen, so einfach wie moeglich: anfragen, Weg
    lesen, der Wegrichtung rueckwaerts folgen (Anlauf 0,008 m/s Gehaeuse-
    tempo, nach dem Gleichlauf bis ziel, je Rad hoechstens rad_max, Rampe je
    Achse mit dem Anteil rampe der Grenze des Tors), am Anfang anhalten."""

    def __init__(self, nummer=7, ziel=0.045, rad_max=0.034, rampe=0.45,
                 ende_m=0.05):
        self.nummer = nummer
        self.ziel, self.rad_max, self.rampe, self.ende_m = ziel, rad_max, rampe, ende_m
        self.zustand = 'anfrage'
        self.weg = None
        self.s = None
        self.g = 0.0
        self.aus = (0.0, 0.0)
        self.halt_takte = 0
        self.stoerung = None   # Funktion (v, w) -> (v, w) fuer Fremdbefehle

    def takt(self, gate, wege, q):
        if self.zustand == 'anfrage':
            gate._on_freikommen_anfrage(anfrage_text(self.nummer))
            self.zustand = 'wartet'
            return None
        if self.zustand == 'wartet':
            for nachricht in reversed(wege):
                try:
                    self.weg = fw.Weg.aus_json(nachricht.data, self.nummer)
                except ValueError:
                    continue
                self.s = self.weg.laenge
                self.zustand = 'folgt'
                break
            else:
                return None
        if self.zustand == 'folgt':
            _d, s = self.weg.match(q, self.s - fw.FENSTER_RUECK_M,
                                   self.s + fw.FENSTER_VOR_M, bevorzugt=self.s)
            self.s = min(self.s, s)
            if self.s <= self.ende_m:
                self.zustand = 'halt'
                self.aus = (0.0, 0.0)
                return (0.0, 0.0)
            stand = gate._freikommen_stand()
            if stand['aktiv'] and stand['gleichlauf']:
                self.g = min(self.ziel, max(self.g, gl.KNOTEN_ANLAUF_MPS) + 0.002)
            else:
                self.g = gl.KNOTEN_ANLAUF_MPS
            vf, wf = self.weg.richtung(min(self.s, self.weg.laenge - 0.004))
            v, w = -self.g * vf, -self.g * wf
            rad = max(abs(r) for r in fw.raeder(v, w))
            if rad > self.rad_max:
                v, w = v * self.rad_max / rad, w * self.rad_max / rad
            dv, dw = fw.A_V * TAKT * self.rampe, fw.A_W * TAKT * self.rampe
            v = min(self.aus[0] + dv, max(self.aus[0] - dv, v))
            w = min(self.aus[1] + dw, max(self.aus[1] - dw, w))
            v = min(v, 0.0)
            if self.stoerung is not None:
                v, w = self.stoerung(v, w)
            self.aus = (v, w)
            return (v, w)
        if self.zustand == 'halt':
            self.halt_takte += 1
            return (0.0, 0.0) if self.halt_takte <= 5 else None
        return None


class WeltG:
    """Eingaenge ueber die echten Rueckrufe; Amadeus folgt dem Ausgang ideal
    (Kreisbogen je Takt). Kreisel = wahre Drehung, Raeder = Ausgang x
    rad_folgt; stoerung_w dreht von aussen (Hand, Rollen), stoerung_y schiebt
    seitlich (Welt-y)."""

    def __init__(self, uhr, gate, output, wege):
        self.uhr, self.gate, self.output, self.wege = uhr, gate, output, wege
        self.x = self.y = self.yaw = 0.0
        self.v = self.w = 0.0
        self.status = ROOM
        self.ready = True
        self.estop = False
        self.epoch = EPOCHE
        self.scan = laser_scan()
        self.nav = None
        self.knoten = None
        self.fremd = None        # (v, w) eines fremden Senders je Takt
        self.stoerung_w = 0.0
        self.stoerung_y = 0.0
        self.rad_folgt = 1.0
        self.lagen = []
        self.gesendet = []
        self.modi = []

    def takt(self, n=1):
        gate = self.gate
        for _ in range(n):
            self.uhr.now += TAKT
            last = self.output[-1] if self.output else Twist()
            self.v = last.linear.x
            self.w = last.angular.z + self.stoerung_w
            self.x, self.y, self.yaw = fw.bewege(
                (self.x, self.y, self.yaw), self.v, self.w, TAKT)
            self.y += self.stoerung_y * TAKT
            self.lagen.append((self.x, self.y, self.yaw))
            gate._on_status(String(data=json.dumps(self.status)))
            gate._on_localization(Bool(data=self.ready))
            gate._on_estop(Bool(data=self.estop))
            if self.epoch is not None:
                gate._on_continuity(String(data=self.epoch))
            if self.scan is not None:
                gate._on_explore_scan(self.scan)
            gate._on_odom(odom(self.x, self.y, self.yaw, self.v, self.w))
            gate._on_freikommen_rad(odom(v=last.linear.x * self.rad_folgt,
                                         w=last.angular.z * self.rad_folgt))
            if self.nav is not None:
                gate._on_command(twist(*self.nav))
            if self.knoten is not None:
                befehl = self.knoten.takt(gate, self.wege, (self.x, self.y, self.yaw))
                if befehl is not None:
                    gate._on_freikommen_command(twist(befehl[0], befehl[1]))
            if self.fremd is not None:
                gate._on_freikommen_command(twist(*self.fremd))
            gate._publish()
            self.gesendet.append(self.output[-1])
            self.modi.append(gate._mode)
        return self

    def fahren(self, sekunden, v=0.1, w=0.0):
        self.knoten = None
        self.nav = (v, w)
        self.takt(int(round(sekunden / TAKT)))
        return self

    def vorwaerts(self, strecke, tempo=0.1):
        return self.fahren(strecke / tempo, v=tempo)

    def drehen(self, grad, tempo=0.2):
        return self.fahren(abs(math.radians(grad)) / tempo, v=0.0,
                           w=math.copysign(tempo, grad))

    def halt(self, sekunden=0.6):
        self.nav = (0.0, 0.0)
        self.takt(3)
        self.nav = None
        self.takt(int(round(sekunden / TAKT)))
        return self

    def zurueck(self, knoten=None, sekunden=16.0):
        """Knoten fragt an und folgt; bis die Rueckfahrt endet."""
        self.nav = None
        self.knoten = knoten or Knoten()
        start = len(self.gesendet)
        aktiv_gesehen = False
        for _ in range(int(round(sekunden / TAKT))):
            self.takt()
            aktiv = self.gate._freikommen_active
            aktiv_gesehen = aktiv_gesehen or aktiv
            if aktiv_gesehen and not aktiv:
                break
            if self.knoten.zustand == 'wartet' and len(self.gesendet) - start > 25:
                break                      # kein Weg gekommen
        self.takt(8)
        self.knoten = None
        self.takt(4)
        return start


def bereit(uhr, *schritte):
    """Tor mit Unterschalter, Raumfahrt, gefahren nach ``schritte``, Halt."""
    gate, output, log, stand, wege = make_gebogen(uhr)
    welt = WeltG(uhr, gate, output, wege)
    welt.takt(4)
    for art, *werte_ in schritte:
        getattr(welt, art)(*werte_)
    welt.halt()
    return gate, welt, log, stand, wege


def max_abstand_zum_weg(weg, lagen):
    return max(weg.match(q, 0.0, weg.laenge)[0] for q in lagen)


# ---------------------------------------------------------------------------
# Reine Funktionen
# ---------------------------------------------------------------------------
def test_startpruefung_unterschalter():
    assert freikommen_gebogen_checked(False, False) is False
    assert freikommen_gebogen_checked(False, True) is False
    assert freikommen_gebogen_checked(True, True) is True
    with pytest.raises(ValueError, match='allow_freikommen:=true'):
        freikommen_gebogen_checked(True, False)
    for falsch in ('true', 1, None, 0.0):
        with pytest.raises(ValueError, match='true oder false'):
            freikommen_gebogen_checked(falsch, True)


def test_werte_rueckwaerts_mit_drehung():
    gut = [(-0.049, 0, 0, 0, 0, 0.0), (0.0, 0, 0, 0, 0, FREIKOMMEN_GEBOGEN_MAX_W),
           (0.0, 0, 0, 0, 0, -FREIKOMMEN_GEBOGEN_MAX_W), (-0.02, 0, 0, 0, 0, 0.05),
           (0.0,) * 6]
    for werte_ in gut:
        assert freikommen_gebogen_values_valid(werte_), werte_
    schlecht = [(0.001, 0, 0, 0, 0, 0), (-0.05, 0, 0, 0, 0, 0),
                (0.0, 0, 0, 0, 0, FREIKOMMEN_GEBOGEN_MAX_W + 0.001),
                (-0.01, 0.01, 0, 0, 0, 0), (-0.01, 0, 0, 0.01, 0, 0),
                (math.nan, 0, 0, 0, 0, 0), (-0.01, 0, 0, 0, 0, math.inf),
                (True, 0, 0, 0, 0, 0)]
    for werte_ in schlecht:
        assert not freikommen_gebogen_values_valid(werte_), werte_
    # Gehaeusetempo beim Drehen genau V_K
    assert fw.gtempo(0.0, FREIKOMMEN_GEBOGEN_MAX_W) == pytest.approx(fw.V_K)


def test_anfrage_lesen():
    assert freikommen_anfrage_lesen(anfrage_text(1).data) == 1
    assert freikommen_anfrage_lesen(anfrage_text(2 ** 31 - 1).data) == 2 ** 31 - 1
    for falsch in ('', '{', '[]', json.dumps({'anfrage': 3}),
                   json.dumps({'schema': 'x', 'anfrage': 3}),
                   json.dumps({'schema': FREIKOMMEN_ANFRAGE_SCHEMA, 'anfrage': 0}),
                   json.dumps({'schema': FREIKOMMEN_ANFRAGE_SCHEMA, 'anfrage': True}),
                   json.dumps({'schema': FREIKOMMEN_ANFRAGE_SCHEMA, 'anfrage': 2.0}),
                   json.dumps({'schema': FREIKOMMEN_ANFRAGE_SCHEMA, 'anfrage': 2 ** 31}),
                   'x' * 300, None, 5):
        assert freikommen_anfrage_lesen(falsch) is None, falsch


def test_neue_gruende_getrennt_von_den_heutigen():
    assert not set(FREIKOMMEN_GEBOGEN_GRUENDE) & set(FREIKOMMEN_SPERRGRUENDE)
    assert len(set(FREIKOMMEN_GEBOGEN_GRUENDE)) == len(FREIKOMMEN_GEBOGEN_GRUENDE)
    assert FREIKOMMEN_GEBOGEN_STAND_SCHEMA != FREIKOMMEN_STAND_SCHEMA


# ---------------------------------------------------------------------------
# Unterschalter aus = heute
# ---------------------------------------------------------------------------
def _gerade_rueckfahrt(uhr, gate, output):
    welt = Welt(uhr, gate, output)
    welt.takt(4).vorwaerts(0.8).halt()
    welt.zurueck()
    welt.vorwaerts(0.3).halt()
    welt.fk = -0.02
    welt.takt(10)
    return [werte(m) for m in output]


def test_differenztest_unterschalter_aus_gleich_ohne_attribut(uhr):
    """Gerade Rueckfahrt wie heute: ohne Attribut und mit false gleich."""
    start = uhr.now
    ohne, out_ohne, _, stand_ohne = make_gate(uhr)
    ergebnis_ohne = _gerade_rueckfahrt(uhr, ohne, out_ohne)
    uhr.now = start
    aus, out_aus, _, stand_aus = make_gate(uhr)
    aus._allow_freikommen_gebogen = False
    ergebnis_aus = _gerade_rueckfahrt(uhr, aus, out_aus)
    assert ergebnis_ohne == ergebnis_aus
    assert stand_ohne == stand_aus
    assert any(v[0] < 0.0 for v in ergebnis_aus)            # es fuhr wirklich
    assert all(json.loads(s.data)['schema'] == FREIKOMMEN_STAND_SCHEMA
               for s in stand_aus)
    assert not hasattr(aus, '_gebogen_aufnahme')


def test_unterschalter_aus_neue_rueckrufe_tun_nichts(uhr):
    gate, output, _, _ = make_gate(uhr)
    gate._allow_freikommen_gebogen = False
    gate._on_freikommen_anfrage(anfrage_text(3))
    assert not hasattr(gate, '_gebogen_anfrage')
    # Drehung im Eingang bleibt verworfen wie heute
    gate._on_freikommen_command(twist(0.0, 0.05))
    assert gate._freikommen_block == 'befehl_ungueltig'


# ---------------------------------------------------------------------------
# Rueckfahrten
# ---------------------------------------------------------------------------
def test_gerade_angefahren_folgt_dem_weg(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    start = welt.zurueck()
    assert len(wege) == 1
    weg = fw.Weg.aus_json(wege[0].data, 7)
    assert weg.laenge == pytest.approx(0.40, abs=0.002)
    gefahren = welt.lagen[start:]
    assert max_abstand_zum_weg(weg, gefahren) <= 0.005
    assert gate._freikommen_count == 1
    assert gate._freikommen_block in ('', 'weg')
    # zurueckgelegt bis kurz vor den Anfang des Wegs, nie darueber hinaus
    rest = weg.match(welt.lagen[-1], 0.0, weg.laenge)[1]
    assert 0.0 < rest <= 0.06
    gesendet = welt.gesendet[start:]
    assert all(m.linear.x <= 0.0 for m in gesendet)
    # kein Rad schneller als die Grenze, kein Gehaeuse schneller als V_K
    for m in gesendet:
        assert max(abs(r) for r in fw.raeder(m.linear.x, m.angular.z)) \
            <= fw.RAD_MAX_MPS + 1e-9
        assert fw.gtempo(m.linear.x, m.angular.z) <= fw.V_K + 1e-9
    assert FREIKOMMEN_MODE in welt.modi[start:]


def test_nach_drehen_zuerst_zurueckdrehen(uhr):
    """Halt nach 20 Grad Drehen: Die Rueckfahrt beginnt mit Zurueckdrehen
    (die gerade Regel haette hier nichts erlaubt)."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.5), ('drehen', 20))
    start = welt.zurueck()
    assert len(wege) == 1
    weg = fw.Weg.aus_json(wege[0].data, 7)
    erste = next(m for m in welt.gesendet[start:] if not is_zero(m))
    assert erste.angular.z < 0.0 and abs(erste.linear.x) < 1e-6
    gefahren = welt.lagen[start:]
    assert max_abstand_zum_weg(weg, gefahren) <= 0.005
    # die Drehung ist zurueckgenommen, danach gerade zurueck
    assert abs(welt.yaw) < math.radians(2.0)
    assert gate._freikommen_count == 1
    assert any('gebogen' in str(zeile) for zeile in log)


def test_im_bogen_folgt_dem_bogen(uhr):
    # 0,30 m im Bogen R 0,4 m (mit 0,20 m blieb die Achse seit dem Mindestweg
    # 0,20 m knapp darunter)
    gate, welt, log, stand, wege = bereit(uhr, ('fahren', 3.0, 0.1, 0.25))
    start = welt.zurueck()
    weg = fw.Weg.aus_json(wege[0].data, 7)
    assert max_abstand_zum_weg(weg, welt.lagen[start:]) <= 0.005
    assert any(abs(m.angular.z) > 0.01 for m in welt.gesendet[start:])
    assert gate._freikommen_count == 1


def test_stand_v2_waehrend_der_rueckfahrt(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.knoten = Knoten()
    welt.nav = None
    welt.takt(1)                       # Anfrage gesendet und im Takt gerechnet
    s = gate._freikommen_stand()
    assert s['schema'] == FREIKOMMEN_GEBOGEN_STAND_SCHEMA and s['gebogen'] is True
    assert s['anfrage'] == 7 and s['weg_bereit'] is True and s['weg_m'] > 0.3
    assert s['aktiv'] is False and s['station_m'] == 0.0
    welt.takt(10)
    s = gate._freikommen_stand()
    assert s['aktiv'] is True and s['weg_bereit'] is False
    assert 0.0 < s['station_m'] < s['weg_m'] and s['abstand_m'] <= 0.005
    for feld in ('zulaessig_m', 'gefahren_m', 'rueckfahrten', 'sperrgrund',
                 'spur_grund', 'gleichlauf'):
        assert feld in s
    # veroeffentlicht wird derselbe Stand
    assert json.loads(stand[-1].data)['schema'] == FREIKOMMEN_GEBOGEN_STAND_SCHEMA


# ---------------------------------------------------------------------------
# Anfrage und erster Befehl
# ---------------------------------------------------------------------------
def test_ohne_anfrage_kein_befehl(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.fremd = (-0.004, 0.0)
    welt.takt(10)
    assert all(is_zero(m) for m in welt.gesendet[-10:])
    assert gate._freikommen_block == 'keine_anfrage'
    assert gate._freikommen_count == 0 and wege == []


def test_weg_verfaellt_ohne_ersten_befehl(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert len(wege) == 1 and gate._freikommen_stand()['weg_bereit'] is True
    welt.takt(int(FREIKOMMEN_WEG_BEREIT_S / TAKT) + 2)
    assert gate._freikommen_block == 'weg_verfallen'
    assert gate._freikommen_stand()['weg_bereit'] is False
    welt.fremd = (-0.004, 0.0)
    welt.takt(5)
    assert all(is_zero(m) for m in welt.gesendet[-5:])
    # der spaete erste Befehl nennt den Grund des verworfenen Wegs (Befund der
    # Gegenpruefung vom 15.12.2026; vorher keine_anfrage)
    assert gate._freikommen_block == 'weg_verfallen'


def test_je_anfrage_hoechstens_eine_rechnung(uhr, monkeypatch):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    zahl = []
    original = fw.rueckweg

    def zaehlen(*args, **kwargs):
        zahl.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(tor_modul.freikommen_weg, 'rueckweg', zaehlen)
    for _ in range(3):
        gate._on_freikommen_anfrage(anfrage_text(9))
        welt.takt(1)
    assert len(zahl) == 1 and len(wege) == 1
    gate._on_freikommen_anfrage(anfrage_text(10))
    welt.takt(1)
    assert len(zahl) == 2 and len(wege) == 2


@pytest.mark.parametrize('schritte,grund', [
    ((), 'keine_spur'),
    ((('vorwaerts', 0.1),), 'spur_zu_kurz'),
    ((('vorwaerts', 0.5), ('drehen', 60)), 'spur_zu_kurz'),
])
def test_anfrage_abgelehnt(uhr, schritte, grund):
    gate, welt, log, stand, wege = bereit(uhr, *schritte)
    welt.zurueck(sekunden=2.0)
    assert wege == []
    assert gate._freikommen_block == grund
    assert gate._freikommen_count == 0
    assert all(is_zero(m) for m in welt.gesendet[-20:])


def test_anfrage_ohne_stillstand_abgelehnt(uhr):
    gate, output, log, stand, wege = make_gebogen(uhr)
    welt = WeltG(uhr, gate, output, wege)
    welt.takt(4).vorwaerts(0.6)
    gate._on_freikommen_anfrage(anfrage_text(5))
    welt.takt(1)
    assert wege == [] and gate._freikommen_block in ('kein_stillstand', 'konflikt')


def test_spur_zu_alt_nach_langem_halt(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.takt(int((fw.SPUR_ALTER_S + 1.0) / TAKT))
    welt.zurueck(sekunden=2.0)
    assert wege == [] and gate._freikommen_block == 'spur_zu_alt'


def test_erster_befehl_zu_schnell_anlauf_ohne_zaehlung(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(6))
    welt.takt(1)
    welt.fremd = (-0.012, 0.0)
    welt.takt(3)
    assert gate._freikommen_block == 'anlauf' and gate._freikommen_count == 0
    assert all(is_zero(m) for m in welt.gesendet[-3:])


def test_erster_befehl_falsche_richtung(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.5), ('drehen', 20))
    gate._on_freikommen_anfrage(anfrage_text(6))
    welt.takt(1)
    welt.fremd = (0.0, 0.006)            # weiter drehen statt zurueck
    welt.takt(3)
    assert gate._freikommen_block == 'richtung' and gate._freikommen_count == 0
    assert all(is_zero(m) for m in welt.gesendet[-3:])


def test_erster_befehl_sprung_rampe(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(6))
    welt.takt(1)
    welt.fremd = (-0.009, 0.0)           # unter dem Anlauf, ueber der Rampe
    welt.takt(3)
    assert gate._freikommen_block == 'rampe' and gate._freikommen_count == 0


def test_lage_seit_dem_einfrieren_verschoben(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(6))
    welt.takt(1)
    welt.x += 0.02                        # geschoben, ohne dass der Weg es weiss
    welt.fremd = (-0.004, 0.0)
    welt.takt(3)
    assert gate._freikommen_count == 0
    assert gate._freikommen_block in (fw.GRUND_LAGE_NEBEN_SPUR, 'odom_luecke',
                                      'kein_stillstand')


# ---------------------------------------------------------------------------
# Waehrend der Rueckfahrt
# ---------------------------------------------------------------------------
def _laufend(uhr, *schritte, takte=12):
    gate, welt, log, stand, wege = bereit(uhr, *schritte)
    welt.nav = None
    welt.knoten = Knoten()
    welt.takt(takte)
    assert gate._freikommen_active, gate._freikommen_block
    return gate, welt, log, stand, wege


def test_seitlich_geschoben_abweichung(uhr):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    welt.stoerung_y = 0.1
    welt.takt(8)
    assert not gate._freikommen_active
    assert gate._freikommen_block == 'abweichung'
    assert is_zero(welt.gesendet[-1])


def test_falsche_richtung_im_lauf(uhr):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.5), ('drehen', 20))
    welt.knoten.stoerung = lambda v, w: (v, abs(w))
    welt.takt(6)
    assert not gate._freikommen_active
    assert gate._freikommen_block in ('richtung', 'rampe')


def test_rad_zu_schnell_im_lauf(uhr):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6), takte=30)
    welt.knoten.rad_max = 0.045
    welt.knoten.ziel = 0.045
    welt.takt(40)
    assert not gate._freikommen_active
    assert gate._freikommen_block == 'rad_zu_schnell'
    assert all(max(abs(r) for r in fw.raeder(m.linear.x, m.angular.z))
               <= fw.RAD_MAX_MPS + 1e-9
               for m, modus in zip(welt.gesendet, welt.modi)
               if modus == FREIKOMMEN_MODE)


def test_sprung_im_lauf_rampe(uhr):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6), takte=10)
    welt.knoten.stoerung = lambda v, w: (v - 0.007, w)   # Rampe 0,006 je Takt
    welt.takt(2)
    assert not gate._freikommen_active
    assert gate._freikommen_block == 'rampe'


def test_drehung_von_aussen_im_lauf(uhr):
    """Der Kreisel misst Drehung, die die Raeder nicht kennen."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    welt.stoerung_w = 0.3
    welt.takt(10)
    assert not gate._freikommen_active
    assert gate._freikommen_block in (fw.GRUND_HAND, 'abweichung')


@pytest.mark.parametrize('name,grund', [
    ('estop', 'not_aus'), ('epoch', 'stetigkeit'), ('ready', 'lage'),
    ('status', 'fahrt'),
])
def test_sperren_im_lauf(uhr, name, grund):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    if name == 'estop':
        welt.estop = True
    elif name == 'epoch':
        welt.epoch = EPOCHE_2
    elif name == 'ready':
        welt.ready = False
    else:
        welt.status = IDLE
    welt.takt(2)
    assert not gate._freikommen_active
    assert gate._freikommen_block == grund
    assert all(is_zero(m) for m in welt.gesendet[-2:])


def test_frist_endet_auch_ohne_station(uhr, monkeypatch):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    gate._gebogen_frist = 0.0
    welt.takt(1)
    assert gate._freikommen_block == 'zeit' and not gate._freikommen_active


def test_ohne_fortschritt_endet(uhr):
    """Hinten blockiert: Amadeus folgt nicht, das Tor endet ohne Fortschritt
    (oder der Gleichlauf, weil die Raeder dann nicht folgen)."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.nav = None
    welt.knoten = Knoten()
    blockiert = []

    def nicht_bewegen(*_a):
        blockiert.append(1)
    welt.takt(3)
    x, y, yaw = welt.x, welt.y, welt.yaw
    for _ in range(120):
        welt.takt(1)
        welt.x, welt.y, welt.yaw = x, y, yaw
        if not gate._freikommen_active and gate._freikommen_count:
            break
    assert gate._freikommen_block in ('ohne_fortschritt', 'gleichlauf', 'anlauf')


def test_uhr_ohne_fortschritt_steht_im_anlauf(uhr, monkeypatch):
    """Im Anlauf (Beginn, nach einem Radwechsel; der Gleichlauf hat nicht beide
    Raeder bestaetigt) steht die Uhr ohne Fortschritt der Station; danach
    laeuft sie (Befund der Gegenpruefung: Bremsen, Ruhe, Wechselverzug und
    Bestaetigung summierten sich ueber 3,5 s)."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    station = gate._gebogen_station
    x, y, yaw = welt.x, welt.y, welt.yaw
    klasse = type(gate._freikommen_gleichlauf)
    monkeypatch.setattr(klasse, 'gleichlauf', property(lambda self: False))
    t0 = uhr.now
    for k in range(1, 101):                       # 5 s ohne Fortschritt im Anlauf
        gate._gebogen_on_odom(t0 + 0.05 * k, x, y, yaw, 0.0, 0.0)
    assert gate._freikommen_active and not station.grund
    monkeypatch.setattr(klasse, 'gleichlauf', property(lambda self: True))
    ende = None
    for k in range(101, 201):
        gate._gebogen_on_odom(t0 + 0.05 * k, x, y, yaw, 0.0, 0.0)
        if station.grund:
            ende = 0.05 * k
            break
    assert station.grund == fw.GRUND_OHNE_FORTSCHRITT
    assert ende == pytest.approx(5.0 + fw.OHNE_FORTSCHRITT_S, abs=0.11)


# ---------------------------------------------------------------------------
# Aufnahme: Raeder gegen Kreisel, Modus, Stetigkeit
# ---------------------------------------------------------------------------
def test_drehung_von_hand_im_stand_leert_die_spur(uhr):
    """Nav2 sendet null (Modus mission), Amadeus wird gedreht: keine eigene
    Drehung, Spur leer (hand_oder_schlupf), keine Rueckfahrt."""
    gate, output, log, stand, wege = make_gebogen(uhr)
    welt = WeltG(uhr, gate, output, wege)
    welt.takt(4).vorwaerts(0.6)
    welt.nav = (0.0, 0.0)
    welt.takt(10)
    welt.stoerung_w = 0.2
    welt.takt(5)
    welt.stoerung_w = 0.0
    welt.halt()
    assert gate._gebogen_aufnahme.spur.leer
    assert gate._freikommen_track_reason == fw.GRUND_HAND
    welt.zurueck(sekunden=2.0)
    assert wege == [] and gate._freikommen_count == 0


def test_drehung_im_stand_ohne_modus_mission_lage_neben_spur(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.stoerung_w = 0.2
    welt.takt(4)
    welt.stoerung_w = 0.0
    welt.takt(10)
    welt.zurueck(sekunden=2.0)
    assert wege == []
    assert gate._freikommen_block == fw.GRUND_LAGE_NEBEN_SPUR


def test_raeder_drehen_nicht_mit_schlupf(uhr):
    gate, output, log, stand, wege = make_gebogen(uhr)
    welt = WeltG(uhr, gate, output, wege)
    welt.takt(4).vorwaerts(0.5)
    welt.rad_folgt = 0.0
    welt.drehen(20)
    welt.rad_folgt = 1.0
    welt.halt()
    assert gate._freikommen_track_reason in (fw.GRUND_HAND, fw.GRUND_RAEDER_FEHLEN)


def test_neue_kennung_leert_aufnahme_und_weg(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(6))
    welt.takt(1)
    assert gate._freikommen_stand()['weg_bereit'] is True
    welt.epoch = EPOCHE_2
    welt.takt(1)
    assert gate._gebogen_weg is None and gate._gebogen_aufnahme.spur.leer


def test_rueckwaerts_ohne_rueckfahrt_leert(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_odom(odom(welt.x - 0.002, welt.y, welt.yaw, -0.05, 0.0))
    assert gate._gebogen_aufnahme.spur.leer
    assert gate._freikommen_track_reason == 'rueckwaerts'


def test_spur_ist_nach_der_rueckfahrt_verbraucht(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.zurueck()
    assert gate._freikommen_count == 1
    welt.zurueck(knoten=Knoten(nummer=8), sekunden=2.0)
    assert len(wege) == 1
    # wie das gerade Paket: keine_spur, der Leerungsgrund in spur_grund
    # (Befund der Gegenpruefung vom 15.12.2026: vorher sperrgrund rueckfahrt,
    # der Knoten meldete tor_gesperrt)
    assert gate._freikommen_block == 'keine_spur'
    s = gate._freikommen_stand()
    assert s['sperrgrund'] == 'keine_spur' and s['spur_grund'] == 'rueckfahrt'


def test_null_aus_anderem_rueckruf_ist_bezug_der_rampe(uhr):
    """Befund der Gegenpruefung vom 15.12.2026: Eine Null, die das Tor aus
    einem anderen Rueckruf sendet (hier ein Rueckwaertsbefehl von Nav2), ist
    der zuletzt ausgegebene Befehl. Der naechste Befehl der Rueckfahrt wird
    gegen sie geprueft (Ende rampe), statt ungeprueft auf das alte Tempo zu
    springen."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6), takte=40)
    assert welt.gesendet[-1].linear.x < -0.01        # nach dem Anlauf
    n = len(welt.output)
    welt.nav = (-0.02, 0.0)
    welt.takt(1)
    welt.nav = None
    welt.takt(2)
    assert not gate._freikommen_active
    assert gate._freikommen_block == 'rampe'
    neu = welt.output[n:]
    assert is_zero(neu[0])
    assert all(abs(b.linear.x - a.linear.x) <= fw.A_V * TAKT + 1e-6
               for a, b in zip(neu, neu[1:]))


def test_anfrage_waehrend_der_rueckfahrt_verworfen(uhr):
    """Befund der Gegenpruefung vom 15.12.2026: Eine Anfrage waehrend der
    Rueckfahrt wurde gehalten und nach dem Ende gerechnet; sie ueberschrieb
    Anfrage und Sperrgrund im Stand, bevor der Knoten das Ende las."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(99))
    assert gate._gebogen_anfrage is None
    assert any('Anfrage 99 verworfen' in str(zeile) for zeile in log)
    for _ in range(400):
        welt.takt()
        if not gate._freikommen_active:
            break
    assert not gate._freikommen_active
    welt.takt(5)
    s = gate._freikommen_stand()
    assert s['anfrage'] == 7 and s['sperrgrund'] in ('', 'weg'), s
    assert len(wege) == 1


def test_verworfener_weg_nennt_seinen_grund(uhr):
    """Befund der Gegenpruefung vom 15.12.2026: Verwirft die Aufnahme einen
    bereiten Weg (von Hand gedreht: der Kreisel misst Drehung, die Raeder
    nicht), steht der Grund im Stand, und der erste Befehl danach nennt ihn
    (vorher sperrgrund leer, dann keine_anfrage)."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.nav = (0.0, 0.0)                    # Modus mission: Aufnahme rechnet
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert gate._freikommen_stand()['weg_bereit'] is True
    welt.stoerung_w = 0.2
    welt.takt(5)
    welt.stoerung_w = 0.0
    s = gate._freikommen_stand()
    assert s['weg_bereit'] is False
    assert s['sperrgrund'] == fw.GRUND_HAND
    welt.nav = None
    welt.fremd = (-0.004, 0.0)
    welt.takt(3)
    assert gate._freikommen_count == 0
    assert all(is_zero(m) for m in welt.gesendet[-3:])
    assert gate._freikommen_block == fw.GRUND_HAND


def test_zwei_je_stelle(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.zurueck(Knoten(nummer=1))
    welt.vorwaerts(0.4).halt()
    welt.zurueck(Knoten(nummer=2))
    assert gate._freikommen_count == 2
    welt.vorwaerts(0.4).halt()
    welt.zurueck(Knoten(nummer=3), sekunden=2.0)
    assert gate._freikommen_count == 2
    assert gate._freikommen_block == 'versuche_stelle'
    # schon die Anfrage wird abgelehnt: kein dritter Weg
    assert len(wege) == 2


def test_bewegt_zwischen_anfrage_und_erstem_befehl(uhr):
    """Nach dem Einfrieren faehrt Amadeus wieder an (Nav2): Der erste
    Befehl aktiviert nicht (Stillstand oder Konflikt), der Weg ist weg."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(6))
    welt.takt(1)
    assert gate._freikommen_stand()['weg_bereit'] is True
    welt.nav = (0.05, 0.0)
    welt.takt(2)
    welt.nav = None
    welt.fremd = (-0.004, 0.0)
    welt.takt(2)
    assert gate._freikommen_count == 0
    assert gate._freikommen_block in ('kein_stillstand', 'konflikt',
                                      fw.GRUND_LAGE_NEBEN_SPUR)
    assert gate._gebogen_weg is None


def test_drehpruefung_im_lauf_vor_der_station(uhr):
    """Langsame Drehung von aussen waehrend gerader Rueckfahrt: Der Kreisel
    misst sie, die Raeder nicht. Die Drehpruefung endet, bevor eine Ecke
    15 mm neben dem Weg liegt (Station)."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6), takte=15)
    welt.stoerung_w = 0.05
    for _ in range(30):
        welt.takt(1)
        if not gate._freikommen_active:
            break
    assert gate._freikommen_block == fw.GRUND_HAND
    assert gate._freikommen_count == 1


# ---------------------------------------------------------------------------
# Eigenschaft: Ausgang ist Eingang oder null
# ---------------------------------------------------------------------------
def test_eigenschaft_ausgang_eingang_oder_null(uhr):
    rng = random.Random(31)
    for runde in range(6):
        gate, output, log, stand, wege = make_gebogen(uhr)
        welt = WeltG(uhr, gate, output, wege)
        welt.takt(4).vorwaerts(0.5)
        if runde % 2:
            welt.drehen(rng.choice((-25, 15, 30)))
        welt.halt()
        welt.knoten = Knoten(nummer=runde + 1)
        for _ in range(200):
            if rng.random() < 0.1:
                welt.fremd = (rng.uniform(-0.05, 0.01), rng.uniform(-0.2, 0.2))
            elif rng.random() < 0.3:
                welt.fremd = None
            welt.nav = rng.choice((None, None, None, (0.05, 0.0)))
            vorher_fk = gate._freikommen_command
            vorher_nav = gate._command
            welt.takt(1)
            aus = welt.gesendet[-1]
            erlaubt = [Twist(), gate._freikommen_command, vorher_fk,
                       gate._command, vorher_nav]
            assert any(werte(aus) == werte(e) for e in erlaubt)
            if welt.modi[-1] == FREIKOMMEN_MODE and not is_zero(aus):
                assert aus.linear.x <= 0.0
                assert max(abs(r) for r in fw.raeder(aus.linear.x, aus.angular.z)) \
                    <= fw.RAD_MAX_MPS + 1e-9


# ---------------------------------------------------------------------------
# Echte Knoten (Testdomaene)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('parameters', [
    RAUMFAHRT + ('allow_freikommen:=true', 'allow_freikommen_gebogen:=true'),
])
def test_echtes_tor_mit_unterschalter(monkeypatch, parameters):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._allow_freikommen_gebogen is True
        assert gate.describe_parameter('allow_freikommen_gebogen').read_only is True
        anfrage = [s for s in gate.subscriptions
                   if s.topic_name == FREIKOMMEN_ANFRAGE_THEMA]
        assert len(anfrage) == 1 and anfrage[0].msg_type is String
        assert anfrage[0].callback == gate._on_freikommen_anfrage
        weg = [p for p in gate.publishers if p.topic_name == FREIKOMMEN_WEG_THEMA]
        assert len(weg) == 1
        assert weg[0].qos_profile.durability == QoSDurabilityPolicy.TRANSIENT_LOCAL
        assert any('FREIKOMMEN GEBOGEN' in line for _, line in recorder.lines)
        assert gate._gebogen_aufnahme.spur.leer and gate._gebogen_weg is None
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters,fehler', [
    (RAUMFAHRT + ('allow_freikommen_gebogen:=true',), 'allow_freikommen:=true'),
    (RAUMFAHRT + ('allow_freikommen:=true', 'allow_freikommen_gebogen:=ja'), None),
])
def test_echtes_tor_startet_nicht_mit_unterschalter(monkeypatch, parameters, fehler):
    from rclpy.exceptions import InvalidParameterTypeException
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    try:
        if fehler is None:
            with pytest.raises(InvalidParameterTypeException):
                CmdVelMissionGate()
        else:
            with pytest.raises(ValueError, match=fehler):
                CmdVelMissionGate()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


@pytest.mark.parametrize('parameters', [
    RAUMFAHRT + ('allow_freikommen:=true',), RAUMFAHRT])
def test_echtes_tor_unterschalter_aus_keine_neuen_themen(monkeypatch, parameters):
    rclpy, recorder = _echtes_tor(monkeypatch, parameters)
    gate = None
    try:
        gate = CmdVelMissionGate()
        assert gate._allow_freikommen_gebogen is False
        assert gate.get_parameter('allow_freikommen_gebogen').value is False
        themen = {s.topic_name for s in gate.subscriptions} | {
            p.topic_name for p in gate.publishers}
        assert FREIKOMMEN_ANFRAGE_THEMA not in themen
        assert FREIKOMMEN_WEG_THEMA not in themen
        assert not hasattr(gate, '_gebogen_aufnahme')
        assert not any('GEBOGEN' in line for _, line in recorder.lines)
    finally:
        if gate is not None:
            gate.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


# ---------------------------------------------------------------------------
# Laser im Weg (Commit G3)
# ---------------------------------------------------------------------------
def scan_mit_punkten(punkte_base):
    """Gesunder Scan, dazu je Punkt (base_link) ein Strahl, der dort endet."""
    ranges = [math.nan if index in MAST else 3.0 for index in range(STRAHLEN)]
    (lx, ly, _lz), _q = LASER_TF
    gier_laser = math.pi / 2.0
    for px, py in punkte_base:
        r = math.hypot(px - lx, py - ly)
        winkel = (math.atan2(py - ly, px - lx) - gier_laser) % (2.0 * math.pi)
        ranges[int(round(winkel / (2.0 * math.pi / STRAHLEN))) % STRAHLEN] = r
    return laser_scan(ranges)


def _welt_in_base(welt_punkte, q):
    x, y, g = q
    c, s = math.cos(g), math.sin(g)
    return [(c * (wx - x) + s * (wy - y), -s * (wx - x) + c * (wy - y))
            for wx, wy in welt_punkte]


def _kiste(mitte, halb=0.03, n=3):
    mx, my = mitte
    return [(mx + dx, my + dy) for dx in (-halb, 0.0, halb)
            for dy in (-halb, 0.0, halb)][:n * n]


def test_scanpunkte_in_base_link_wie_gesetzt():
    punkte = [(0.40, 0.10), (-0.05, 0.35), (0.20, -0.30)]
    scan = scan_mit_punkten(punkte)
    gefunden = tor_modul.scan_punkte_base(
        scan.ranges, scan.angle_min, scan.angle_increment, scan.range_min,
        scan.range_max, LASER_TF, 0.8)
    for p in punkte:
        assert min(math.hypot(p[0] - g[0], p[1] - g[1]) for g in gefunden) < 0.003


def test_anfrage_abgelehnt_wenn_etwas_im_weg_steht(uhr):
    """Nach 20 Grad Drehen steht rechts neben dem Bug eine Kiste, wo er beim
    Zurueckdrehen hinschwenken wuerde: keine Rueckfahrt."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.5), ('drehen', 20))
    q = (welt.x, welt.y, welt.yaw)
    # Weltpunkte am Ort, wo die rechte Bugecke vor dem Drehen war
    c, s = math.cos(welt.yaw - math.radians(20)), math.sin(welt.yaw - math.radians(20))
    ecke = (welt.x + c * 0.28 - s * (-0.20), welt.y + s * 0.28 + c * (-0.20))
    punkte = _welt_in_base(_kiste(ecke), q)
    assert not any(fw.im_gehaeuse(*p) for p in punkte)
    welt.scan = scan_mit_punkten(punkte)
    welt.takt(2)
    welt.zurueck(sekunden=2.0)
    assert wege == []
    assert gate._freikommen_block == 'weg_belegt'
    assert gate._freikommen_stand()['weg_punkte'] > 3


def test_drei_punkte_im_weg_gehen_noch(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    q = (welt.x, welt.y, welt.yaw)
    hinten = (welt.x - 0.30 * math.cos(welt.yaw), welt.y - 0.30 * math.sin(welt.yaw))
    welt.scan = scan_mit_punkten(_welt_in_base(_kiste(hinten, n=3)[:3], q))
    welt.takt(2)
    welt.zurueck()
    assert len(wege) == 1 and gate._freikommen_count == 1


def test_etwas_tritt_waehrend_der_rueckfahrt_in_den_weg(uhr):
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    q = (welt.x, welt.y, welt.yaw)
    weiter_hinten = (welt.x - 0.35 * math.cos(welt.yaw) - 0.15 * math.sin(welt.yaw),
                     welt.y - 0.35 * math.sin(welt.yaw) + 0.15 * math.cos(welt.yaw))
    welt.scan = scan_mit_punkten(_welt_in_base(_kiste(weiter_hinten), q))
    welt.takt(2)
    assert not gate._freikommen_active
    assert gate._freikommen_block == 'weg_belegt'
    assert is_zero(welt.gesendet[-1])


def test_ohne_scanpunkte_gilt_der_weg_als_belegt(uhr):
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._gebogen_punkte = None
    assert gate._gebogen_im_weg(fw.Weg([(0, 0, 0), (0.1, 0, 0)], [0.0, 0.1]), 0.1) > 3


# ---------------------------------------------------------------------------
# Gezielte Tests aus der Mutationsprobe der Gegenpruefung vom 15.12.2026: je
# ein Ablauf, an dem ein eingebauter Fehler vorher unbemerkt blieb. Gleich-
# wertig und darum ohne eigenen Test: Kennungspruefung beim ersten Befehl und
# Kennung im Takt nur mit Spur (der Takt verwirft den Weg schon bei neuer
# Kennung; leer ohne Grund wird die Spur nur, wenn die monotone Uhr rueckwaerts
# liefe), Rampenbezug nur aus Ausgaengen des Freikommens (die Aktivierung
# verlangt Stillstand ohne Fahrwunsch von Nav2), kein Rampenbezug beim Ende
# (der naechste Ausgang im selben Takt setzt ihn).
# ---------------------------------------------------------------------------
def test_langsamer_sender_endet_an_der_frist(uhr):
    """Fehler 'Frist unendlich': Ein Sender, der stetig, aber zu langsam
    zurueckfaehrt (4 mm/s: Fortschritt ja, Anfang des Wegs erst nach 100 s),
    endet an der Frist des Tors mit zeit."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6), takte=6)
    welt.knoten = None
    welt.fremd = (-0.004, 0.0)
    beginn, frist = gate._freikommen_active_at, gate._gebogen_frist
    for _ in range(int((frist + 2.0) / TAKT)):
        welt.takt()
        if not gate._freikommen_active:
            break
    assert gate._freikommen_block == 'zeit'
    assert uhr.now - beginn == pytest.approx(frist, abs=2 * TAKT)


def test_abgelehnte_neue_anfrage_verwirft_den_alten_weg(uhr):
    """Fehler 'alter Weg bleibt': Nach einer abgelehnten zweiten Anfrage ist
    kein Weg der ersten mehr bereit, und kein Befehl aktiviert ihn."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert gate._freikommen_stand()['weg_bereit'] is True
    welt.nav = (0.0, 0.001)              # Nav2 will drehen: konflikt
    gate._on_freikommen_anfrage(anfrage_text(5))
    welt.takt(1)
    s = gate._freikommen_stand()
    assert s['anfrage'] == 5 and s['weg_bereit'] is False and s['sperrgrund']
    welt.nav = None
    welt.fremd = (-0.004, 0.0)
    welt.takt(3)
    assert gate._freikommen_count == 0
    assert all(is_zero(m) for m in welt.gesendet[-3:])


def test_anfrage_bei_fahrwunsch_von_nav2_konflikt(uhr):
    """Fehler 'Anfrage ohne Konflikt': Will Nav2 fahren (hier ganz langsam
    drehen, Amadeus steht noch), wird kein Weg eingefroren."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.nav = (0.0, 0.001)
    welt.takt(1)
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert wege == []
    assert gate._freikommen_block == 'konflikt'


def test_anfrage_ohne_frischen_laser_abgelehnt(uhr):
    """Fehler 'Anfrage ohne Sperrgruende': Ohne frischen Laser kein Weg (die
    Punkte des letzten Scans zeigten den Weg sonst frei)."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    welt.scan = None
    welt.takt(int(gate._explore_sensor_timeout / TAKT) + 2)
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert wege == []
    assert gate._freikommen_block == 'laser'


def test_erster_befehl_abgelehnt_wenn_inzwischen_etwas_im_weg_steht(uhr):
    """Fehler 'Aktivierung ohne Laser im Weg': Tritt zwischen Einfrieren und
    erstem Befehl etwas in den Weg, beginnt keine Rueckfahrt."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert gate._freikommen_stand()['weg_bereit'] is True
    q = (welt.x, welt.y, welt.yaw)
    hinten = (welt.x - 0.30 * math.cos(welt.yaw), welt.y - 0.30 * math.sin(welt.yaw))
    welt.scan = scan_mit_punkten(_welt_in_base(_kiste(hinten), q))
    welt.fremd = (-0.004, 0.0)
    welt.takt(2)
    assert gate._freikommen_count == 0
    assert gate._freikommen_block == 'weg_belegt'


def test_nav2_will_vorwaerts_waehrend_der_rueckfahrt_konflikt(uhr):
    """Fehler 'kein Konflikt im Lauf': Will Nav2 waehrend der Rueckfahrt
    fahren, endet sie mit konflikt."""
    gate, welt, log, stand, wege = _laufend(uhr, ('vorwaerts', 0.6))
    welt.nav = (0.05, 0.0)
    welt.takt(1)
    assert not gate._freikommen_active
    assert gate._freikommen_block == 'konflikt'


def test_nach_drehen_rechts_zuerst_zurueckdrehen(uhr):
    """Fehler 'Drehbefehl ohne Vorzeichen in der Aufnahme': Nach einer Drehung
    nach rechts dreht die Rueckfahrt zuerst nach links zurueck."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.5), ('drehen', -20))
    start = welt.zurueck()
    assert len(wege) == 1, gate._freikommen_block
    erste = next(m for m in welt.gesendet[start:] if not is_zero(m))
    assert erste.angular.z > 0.0 and abs(erste.linear.x) < 1e-6
    assert abs(welt.yaw) < math.radians(2.0)
    assert gate._freikommen_count == 1


def test_befehl_von_vor_der_hwt_freigabe_zaehlt_nicht(uhr):
    """Fehler 'HWT-Freigabe nicht beachtet': Ein Befehl, der vor der
    Freigabe des HWT-Waechters kam, aktiviert nichts; erst ein neuer."""
    gate, welt, log, stand, wege = bereit(uhr, ('vorwaerts', 0.6))
    gate._on_freikommen_anfrage(anfrage_text(4))
    welt.takt(1)
    assert gate._freikommen_stand()['weg_bereit'] is True
    gate._on_freikommen_command(twist(-0.004, 0.0))
    uhr.now += 0.01
    gate._hwt_resume_at = uhr.now
    uhr.now += 0.01
    gate._publish()
    assert gate._freikommen_count == 0 and not gate._freikommen_active
    uhr.now += TAKT                       # naechster Takt (Rampe gegen null)
    gate._on_freikommen_command(twist(-0.004, 0.0))
    gate._publish()
    assert gate._freikommen_count == 1 and gate._freikommen_active

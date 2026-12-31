"""Knoten freikommen, gebogen, mit dem echten Fahrtor (Commit G4).

ENTWURF_GEBOGEN.md 3 und 6, ROS-frei: FreikommenAblauf(gebogen=True) und
das Fahrtor mit allow_freikommen_gebogen (aus test_freikommen_gebogen_tor)
in einer kleinen Welt. Amadeus faehrt mit Nav2 an, der Regler haelt (Nullen,
Anlass ``regler``), der Baum ruft das Freikommen: Der Knoten fragt an, das
Fahrtor friert den Weg ein, der Knoten folgt ihm mit dem Rueckfolger, das
Fahrtor prueft. Der Laser sieht Pfosten neben Amadeus (Engstelle).
"""
import json
import math
from pathlib import Path
import sys

import pytest
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from robot_navigation import cmd_vel_mission_gate as tor_modul  # noqa: E402
from robot_navigation import freikommen as fk  # noqa: E402
from robot_navigation import freikommen_befund as fb  # noqa: E402
from robot_navigation import freikommen_weg as fw  # noqa: E402
from robot_navigation.freikommen import FreikommenAblauf, tor_stand_lesen  # noqa: E402
from test_freikommen_gebogen_tor import (  # noqa: E402
    anfrage_text, make_gebogen, scan_mit_punkten,
)
from test_freikommen_tor import (  # noqa: E402
    EPOCHE, ROOM, TAKT, Uhr, laser_scan, odom, twist,
)


@pytest.fixture
def uhr(monkeypatch):
    clock = Uhr()
    monkeypatch.setattr(tor_modul, 'time', clock)
    return clock


def pfosten(mitte_x, y=0.38, laenge=0.4):
    """Pfosten links und rechts neben Amadeus (Welt), Engstelle in Laserhoehe."""
    return [(mitte_x - laenge / 2 + 0.05 * i, s * y)
            for i in range(int(laenge / 0.05) + 1) for s in (1, -1)]


class WeltKG:
    """Fahrtor und Knoten (Ablauf) in einer Welt; Amadeus folgt dem Ausgang
    ideal, der Kreisel misst die wahre Drehung, die Raeder den Ausgang."""

    def __init__(self, uhr, welt_punkte=()):
        self.uhr = uhr
        self.gate, self.output, self.log, self.stand, self.wege = make_gebogen(uhr)
        self.a = FreikommenAblauf(start='welt', gebogen=True)
        self.x = self.y = self.yaw = 0.0
        self.welt_punkte = list(welt_punkte)
        self.nav = None
        self.befehl = None
        self.befehle = []
        self.anfrage = None
        self.kennwort = None
        self.modi = []
        self.lagen = []

    def punkte_base(self):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return [(c * (wx - self.x) + s * (wy - self.y),
                 -s * (wx - self.x) + c * (wy - self.y)) for wx, wy in self.welt_punkte]

    def takt(self, n=1):
        gate, a = self.gate, self.a
        for _ in range(n):
            self.uhr.now += TAKT
            t = self.uhr.now
            last = self.output[-1] if self.output else Twist()
            v, w = last.linear.x, last.angular.z
            self.x, self.y, self.yaw = fw.bewege((self.x, self.y, self.yaw), v, w, TAKT)
            self.lagen.append((self.x, self.y, self.yaw))
            # Fahrtor
            gate._on_status(String(data=json.dumps(ROOM)))
            gate._on_localization(Bool(data=True))
            gate._on_estop(Bool(data=False))
            gate._on_continuity(String(data=EPOCHE))
            basis = self.punkte_base()
            gate._on_explore_scan(scan_mit_punkten(basis) if basis else laser_scan())
            gate._on_odom(odom(self.x, self.y, self.yaw, v, w))
            gate._on_freikommen_rad(odom(v=v, w=w))
            if self.nav is not None:
                gate._on_command(twist(*self.nav))
            # Knoten
            a.tor_stand(t, tor_stand_lesen(json.dumps(gate._freikommen_stand())))
            a.odom(t, self.x, self.y, self.yaw, abs(v), w)
            a.raeder(t, *fk.freikommen_gleichlauf.rad_tempi(v, w))
            a.scan(t, [(px, py, math.degrees(math.atan2(py, px - 0.245)) % 360.0)
                       for px, py in basis]
                   + [(3.0 * math.cos(k * 0.1), 3.0 * math.sin(k * 0.1), 0.0)
                      for k in range(60)])
            a.status(t, ROOM)
            if self.nav is not None:
                a.regler(t, *self.nav)
            a.tor_befehl(t, v, w)
            if self.wege:
                a.weg_eingang(t, self.wege[-1].data)
            befehl = a.tick(t)
            if a.anfrage_ausgang is not None:
                gate._on_freikommen_anfrage(anfrage_text(a.anfrage_ausgang))
                a.anfrage_ausgang = None
            if befehl is not None:
                b = befehl if isinstance(befehl, tuple) else (befehl, 0.0)
                self.befehle.append((t, *b))
                gate._on_freikommen_command(twist(*b))
            gate._publish()
            self.modi.append(gate._mode)
            if self.anfrage is not None and self.kennwort is None:
                ergebnis = a.ergebnis(self.anfrage)
                if ergebnis is not None:
                    self.kennwort = ergebnis[1]
        return self

    def fahren(self, sekunden, v=0.1, w=0.0):
        self.nav = (v, w)
        return self.takt(int(round(sekunden / TAKT)))

    def regler_haelt(self):
        """Der Regler befiehlt null (collision ahead), 1,5 s."""
        self.nav = (0.0, 0.0)
        return self.takt(30)

    def freikommen(self, max_s=25.0):
        self.anfrage = self.a.anfrage_beginnen(self.uhr.now, 0.40, 0.05)
        assert self.anfrage is not None
        for _ in range(int(max_s / TAKT)):
            self.takt()
            if self.kennwort is not None:
                break
        self.nav = None
        self.takt(10)
        return self.kennwort


def test_gerade_angefahren_zurueckgesetzt(uhr):
    w = WeltKG(uhr, pfosten(0.6))
    w.takt(4).fahren(6.0)          # 0,6 m
    w.regler_haelt()
    kennwort = w.freikommen()
    assert kennwort == fk.KENNWORT_ERFOLG, (kennwort, w.a.tor_grund, w.gate._freikommen_block)
    assert len(w.wege) == 1 and w.gate._freikommen_count == 1
    assert w.a.strecke_m >= 0.15
    assert tor_modul.FREIKOMMEN_MODE in w.modi
    # nur rueckwaerts, nie schneller als die Grenzen
    for _t, v, om in w.befehle:
        assert v <= 0.0 and fw.gtempo(v, om) <= fw.V_K
        assert max(abs(r) for r in fw.raeder(v, om)) <= fw.RAD_MAX_MPS


def test_nach_drehen_zurueckgedreht_und_zurueckgesetzt(uhr):
    w = WeltKG(uhr, pfosten(0.5, y=0.40))
    w.takt(4).fahren(5.0)          # 0,5 m
    w.fahren(abs(math.radians(20)) / 0.2, v=0.0, w=0.2)
    w.regler_haelt()
    yaw_halt = w.yaw
    kennwort = w.freikommen()
    assert kennwort == fk.KENNWORT_ERFOLG, (kennwort, w.a.tor_grund, w.gate._freikommen_block)
    erste = next((v, om) for _t, v, om in w.befehle if abs(v) + abs(om) > 1e-6)
    assert erste[1] < 0.0 and abs(erste[0]) < 1e-3      # zuerst zurueckdrehen
    assert w.yaw < yaw_halt - math.radians(15)


def test_ohne_spur_keine_spur(uhr):
    w = WeltKG(uhr, pfosten(0.0))
    w.takt(4)
    w.nav = (0.08, 0.0)
    w.takt(2)
    w.regler_haelt()
    kennwort = w.freikommen()
    assert kennwort in ('keine_spur', 'weg_zu_kurz'), (kennwort, w.a.tor_grund)
    assert w.wege == [] and w.gate._freikommen_count == 0
    assert all(abs(v) + abs(om) < 1e-12 for _t, v, om in w.befehle)


def test_zweite_anfrage_ohne_vorwaertsfahrt_keine_spur(uhr):
    """Befund der Gegenpruefung vom 15.12.2026: Nach einer Rueckfahrt ist die
    Aufnahme leer (Grund rueckfahrt). Haelt Nav2 ohne neue Vorwaertsfahrt
    wieder, meldet das gebogene Paket wie das gerade keine_spur mit diesem
    Grund (vorher tor_gesperrt mit Grund rueckfahrt, ein anderer Klartext)."""
    w = WeltKG(uhr, pfosten(0.6))
    w.takt(4).fahren(6.0)
    w.regler_haelt()
    assert w.freikommen() == fk.KENNWORT_ERFOLG
    w.anfrage = w.kennwort = None
    w.regler_haelt()
    kennwort = w.freikommen()
    assert kennwort == 'keine_spur', (kennwort, w.a.tor_grund)
    assert w.a.tor_grund == 'rueckfahrt'
    assert len(w.wege) == 1 and w.gate._freikommen_count == 1


def _bis_zum_folgen(w, vorher=None):
    w.anfrage = w.a.anfrage_beginnen(w.uhr.now, 0.40, 0.05)
    if vorher is not None:
        vorher(w.a)
    for _ in range(40):
        w.takt()
        if w.a._phase == 'folgt':
            return w.uhr.now
    raise AssertionError((w.a.kennwort, w.a.tor_grund))


def test_frist_mit_den_stueckwechseln_des_tors(uhr):
    """Befund der Gegenpruefung vom 15.12.2026: Der Knoten rechnet seine
    Frist mit der Zahl der Stueckwechsel aus dem Stand des Fahrtors (hier
    kuenstlich um eins erhoeht), nicht mit einer eigenen Zaehlung."""
    w = WeltKG(uhr, pfosten(0.5, y=0.40))
    w.takt(4).fahren(5.0)
    w.fahren(abs(math.radians(10)) / 0.2, v=0.0, w=0.2)
    w.regler_haelt()
    echt = w.a.tor_stand

    def mehr(t, stand):
        if stand and stand.get('gebogen'):
            stand = dict(stand, stueckwechsel=stand['stueckwechsel'] + 1)
        return echt(t, stand)

    w.a.tor_stand = mehr
    t = _bis_zum_folgen(w)
    weg = w.a._folger.weg
    eigene = fw.stueckwechsel(weg.lagen)
    assert w.gate._gebogen_wechsel == eigene == 1
    erwartet = min(t + fw.frist_s(weg.laenge, eigene + 1) - fw.OHNE_FORTSCHRITT_S
                   + fk.OHNE_FORTSCHRITT_GEBOGEN_S,
                   w.a._anfrage_seit + fk.GEBOGEN_ANFRAGE_FRIST_S)
    assert w.a._zeit_grenze == pytest.approx(erwartet)


def test_gebogene_anfrage_bleibt_unter_dem_waechter(uhr):
    """Befund der Gegenpruefung vom 15.12.2026: laengste gebogene Anfrage
    19,8 s gegen 20 s ohne Test. Jetzt begrenzt GEBOGEN_ANFRAGE_FRIST_S ab
    Beginn der Anfrage; mit Anhalten, einem Takt und 0,2 s Spiel bleibt sie
    unter dem Waechter."""
    from mission_manager import freikommen_meldung as fm
    laengste = (fk.GEBOGEN_ANFRAGE_FRIST_S + fk.NULLEN / fk.COMMAND_RATE_HZ
                + fk.HALT_RUHE_S + 1.0 / fk.COMMAND_RATE_HZ + 0.2)
    assert laengste < fm.ANFRAGE_HOECHSTENS_S
    # Die Grenze kuerzt nur, wenn Stillstand und Antwort zusammen ueber
    # 2,4 s brauchen (Frist des Knotens hoechstens 16,0 s ab dem Weg)
    knoten_max = fw.FRIST_MAX_S - fw.OHNE_FORTSCHRITT_S + fk.OHNE_FORTSCHRITT_GEBOGEN_S
    assert fk.GEBOGEN_ANFRAGE_FRIST_S - knoten_max == pytest.approx(2.4)
    assert fk.GEBOGEN_ANFRAGE_FRIST_S - knoten_max > fk.TOR_ANTWORT_S + 1.0 / fk.COMMAND_RATE_HZ
    # Hat der Knoten lange gewartet, greift sie
    w = WeltKG(uhr, pfosten(0.6))
    w.takt(4).fahren(6.0)
    w.regler_haelt()

    def lange_gewartet(a):
        a._anfrage_seit -= 3.0

    _bis_zum_folgen(w, lange_gewartet)
    assert w.a._zeit_grenze == pytest.approx(w.a._anfrage_seit + fk.GEBOGEN_ANFRAGE_FRIST_S)


def test_tor_antwortet_nicht_keine_antwort(uhr):
    """Testluecke der Gegenpruefung vom 15.12.2026: Geht die Anfrage verloren
    (weder Weg noch Ablehnung), endet der Knoten nach TOR_ANTWORT_S mit
    tor_gesperrt und dem eigenen Grund keine_antwort; kein Befehl."""
    w = WeltKG(uhr, pfosten(0.6))
    w.takt(4).fahren(6.0)
    w.regler_haelt()
    w.gate._on_freikommen_anfrage = lambda nachricht: None     # verloren
    kennwort = w.freikommen()
    assert kennwort == 'tor_gesperrt' and w.a.tor_grund == 'keine_antwort'
    assert w.wege == [] and w.gate._freikommen_count == 0
    assert all(abs(v) + abs(om) < 1e-12 for _t, v, om in w.befehle)


def test_erster_befehl_abgelehnt_tor_gesperrt_mit_grund(uhr):
    """Testluecke der Gegenpruefung vom 15.12.2026: Lehnt das Tor den ersten
    Befehl ab (hier kuenstlich viermal zu schnell: anlauf), endet der Knoten
    mit tor_gesperrt und dem Grund des Tors; Amadeus faehrt nicht."""
    w = WeltKG(uhr, pfosten(0.6))
    w.takt(4).fahren(6.0)
    w.regler_haelt()
    echt = w.a.tick
    gesehen = []

    def zu_schnell(t):
        befehl = echt(t)
        if befehl is not None and not gesehen:
            b = befehl if isinstance(befehl, tuple) else (befehl, 0.0)
            if abs(b[0]) + abs(b[1]) > 1e-9:
                gesehen.append(b)
                return (4.0 * b[0], 4.0 * b[1])
        return befehl

    w.a.tick = zu_schnell
    n = len(w.output)
    kennwort = w.freikommen()
    assert gesehen, 'kein erster Befehl'
    assert kennwort == 'tor_gesperrt' and w.a.tor_grund == 'anlauf', (kennwort, w.a.tor_grund)
    assert w.gate._freikommen_count == 0
    assert all(abs(m.linear.x) + abs(m.angular.z) < 1e-12 for m in w.output[n:])


def test_zu_viel_gedreht_weg_zu_kurz(uhr):
    w = WeltKG(uhr)
    w.takt(4).fahren(5.0)
    w.fahren(abs(math.radians(60)) / 0.2, v=0.0, w=0.2)
    # Engstelle neben der jetzigen Lage (nicht vorn im Haltebereich)
    c, s = math.cos(w.yaw), math.sin(w.yaw)
    w.welt_punkte = [(w.x + c * bx - s * by, w.y + s * bx + c * by)
                     for bx in (-0.10, -0.05, 0.0, 0.05, 0.10, 0.15, 0.20)
                     for by in (0.33, -0.33)]
    w.regler_haelt()
    kennwort = w.freikommen()
    assert kennwort == 'weg_zu_kurz', (kennwort, w.a.tor_grund, w.gate._freikommen_block)
    assert w.wege == []


def test_etwas_im_weg_weg_belegt(uhr):
    """Nach 20 Grad Drehen steht rechts vor dem Bug etwas, wo er beim
    Zurueckdrehen hinschwenken wuerde."""
    w = WeltKG(uhr, pfosten(0.5, y=0.40))
    w.takt(4).fahren(5.0)
    w.fahren(abs(math.radians(20)) / 0.2, v=0.0, w=0.2)
    c, s = math.cos(w.yaw - math.radians(20)), math.sin(w.yaw - math.radians(20))
    ecke = (w.x + c * 0.28 - s * (-0.20), w.y + s * 0.28 + c * (-0.20))
    w.welt_punkte += [(ecke[0] + dx, ecke[1] + dy) for dx in (-0.03, 0.0, 0.03)
                      for dy in (-0.03, 0.0, 0.03)]
    w.regler_haelt()
    kennwort = w.freikommen()
    assert kennwort == 'weg_belegt', (kennwort, w.a.tor_grund, w.gate._freikommen_block)
    assert w.gate._freikommen_count == 0


def test_haltebereich_nach_drehen_belegt_keine_anfrage(uhr):
    """Nach 60 Grad Drehen stehen die Pfosten vor dem Bug im Haltebereich
    (StopVorne): Der Kollisionsmonitor hielte jede Bewegung, der Knoten fragt
    gar nicht erst an."""
    w = WeltKG(uhr, pfosten(0.5, y=0.40))
    w.takt(4).fahren(5.0)
    w.fahren(abs(math.radians(60)) / 0.2, v=0.0, w=0.2)
    w.regler_haelt()
    assert w.freikommen() == 'haltebereich_belegt'
    assert w.wege == [] and w.gate._gebogen_anfrage_n == 0


def test_tor_stand_lesen_v2():
    stand = {'schema': 'fahrtor_freikommen.v2', 'aktiv': False, 'zulaessig_m': 0.4,
             'gefahren_m': 0.0, 'rueckfahrten': 1, 'sperrgrund': '', 'spur_grund': '',
             'gleichlauf': False, 'gebogen': True, 'anfrage': 7, 'weg_bereit': True,
             'weg_m': 0.4, 'station_m': 0.0, 'abstand_m': 0.0, 'stueckwechsel': 1,
             'weg_punkte': 0}
    gelesen = tor_stand_lesen(json.dumps(stand))
    assert gelesen['gebogen'] is True and gelesen['anfrage'] == 7
    assert gelesen['weg_bereit'] is True and gelesen['stueckwechsel'] == 1
    for feld, falsch in (('anfrage', -1), ('weg_bereit', 1), ('weg_m', math.nan),
                         ('gebogen', False), ('stueckwechsel', True)):
        kaputt = dict(stand, **{feld: falsch})
        assert tor_stand_lesen(json.dumps(kaputt)) is None, feld
    # v1 bleibt lesbar (gerades Paket)
    v1 = {k: stand[k] for k in ('aktiv', 'zulaessig_m', 'gefahren_m', 'rueckfahrten',
                                'sperrgrund', 'spur_grund', 'gleichlauf')}
    v1['schema'] = 'fahrtor_freikommen.v1'
    assert tor_stand_lesen(json.dumps(v1))['gebogen'] is False


def test_gebogen_nur_als_wahrheitswert():
    with pytest.raises(ValueError, match='gebogen'):
        FreikommenAblauf(start='x', gebogen='true')
    assert FreikommenAblauf(start='x').gebogen is False


def test_ohne_gebogen_kein_neuer_zweig():
    """Vorgabe: kein Weg, keine Anfrage, Befehl wie bisher (Zahl, kein Paar)."""
    a = FreikommenAblauf(start='x')
    assert a.anfrage_ausgang is None
    a.weg_eingang(1.0, '{}')
    quelle = Path(fk.__file__).read_text(encoding='utf-8')
    assert 'if self.gebogen:' in quelle


from test_freikommen_knoten import _Log, _themen, ros  # noqa: E402,F401


def test_echter_knoten_gebogen_themen(ros):  # noqa: F811
    """Mit gebogen:=true: Anfrage an das Fahrtor und Weg des Fahrtors
    (dauerhaft, Tiefe 1); ohne: keins von beiden (test_freikommen_knoten)."""
    log = _Log()
    node = ros('gebogen:=true', log=log)
    assert node.get_parameter('gebogen').value is True
    assert node.describe_parameter('gebogen').read_only is True
    sender = _themen(node.publishers)
    assert (tor_modul.FREIKOMMEN_ANFRAGE_THEMA, 'String') in sender
    weg = [s for s in node.subscriptions if s.topic_name == tor_modul.FREIKOMMEN_WEG_THEMA]
    assert len(weg) == 1
    assert weg[0].qos_profile.durability.name == 'TRANSIENT_LOCAL'
    assert node.ablauf.gebogen is True
    # Anfrage wird als JSON im Schema des Fahrtors gesendet
    gesendet = []
    node._anfrage_publisher = type('P', (), {'publish': lambda self, m: gesendet.append(m)})()
    node.ablauf.anfrage_ausgang = 42
    node._anfrage_senden()
    assert tor_modul.freikommen_anfrage_lesen(gesendet[0].data) == 42
    assert node.ablauf.anfrage_ausgang is None


def test_haltebereich_unterwegs_belegt_keine_rueckfahrt(uhr):
    """Nach 20 Grad Drehen stehen vor der fruehen Blickrichtung Punkte, die
    StopVorne beim Zurueckdrehen fassen wuerde (heute frei): Der Knoten
    rechnet die Vorschau entlang des Wegs und faehrt nicht los."""
    w = WeltKG(uhr, pfosten(0.5, y=0.40))
    w.takt(4).fahren(5.0)
    w.fahren(abs(math.radians(20)) / 0.2, v=0.0, w=0.2)
    w.welt_punkte += [(0.84 + dx, -0.15 + dy) for dx in (0.0, 0.03, 0.06)
                      for dy in (0.0, 0.03)]
    w.regler_haelt()
    assert w.freikommen() == 'haltebereich_belegt'
    assert w.a.untergrund == 'wuerde_belegt'
    assert w.gate._freikommen_count == 0
    assert all(abs(v) + abs(om) < 1e-12 for _t, v, om in w.befehle)


def test_haltebereich_unterwegs_im_saum_keine_rueckfahrt(uhr):
    """Befund FG: Beim Zurueckdrehen kaeme eine Wand bis auf 1 cm an StopVorne
    heran, ohne hineinzureichen (das Rauschen des Lasers legte dort Punkte
    hinein). Mit dem Saum der Vorschau faehrt der Knoten nicht los."""
    w = WeltKG(uhr, pfosten(0.5, y=0.40))
    w.takt(4).fahren(5.0)
    w.fahren(abs(math.radians(20)) / 0.2, v=0.0, w=0.2)
    # nach dem Zurueckdrehen (Gier 0) 1 bis 1,5 cm rechts neben StopVorne
    w.welt_punkte += [(w.x + 0.35 + dx, w.y - 0.26 - dy) for dx in (0.0, 0.02, 0.04)
                      for dy in (0.0, 0.005)]
    assert all(fb.abstand_zum_polygon(x, y, tor_modul.FREIKOMMEN_HALTEBEREICH) > 0.05
               for x, y in w.punkte_base()[-6:])
    w.regler_haelt()
    assert w.freikommen() == 'haltebereich_belegt'
    assert w.a.untergrund == 'wuerde_belegt'
    assert w.gate._freikommen_count == 0
    assert all(abs(v) + abs(om) < 1e-12 for _t, v, om in w.befehle)


def test_rueckfolger_bekommt_frische_radtempi(uhr):
    """Der Knoten reicht die Radtempi (wie das Tor sie misst) an den
    Rueckfolger; aeltere als FREIKOMMEN_RAD_ALTER_S nicht (Folgegrenze aus)."""
    w = WeltKG(uhr, pfosten(0.5))
    w.takt(4).fahren(5.0)
    w.regler_haelt()
    gesehen = []
    original = fk.rueckfolger.Rueckfolger.befehl

    def befehl(self, *args, raeder=None, **kwargs):
        gesehen.append(raeder)
        return original(self, *args, raeder=raeder, **kwargs)

    fk.rueckfolger.Rueckfolger.befehl = befehl
    try:
        assert w.freikommen() == 'zurueckgesetzt'
    finally:
        fk.rueckfolger.Rueckfolger.befehl = original
    assert gesehen and all(r is not None and len(r) == 2 for r in gesehen)
    # Radtempi wie das Tor sie rechnet (Ausgang des Tors, ideal gefolgt)
    assert any(r[0] < 0.0 and r[1] < 0.0 for r in gesehen)
    a = FreikommenAblauf(start='x', gebogen=True)
    a.raeder(10.0, -0.02, -0.01)
    assert a._raeder == (-0.02, -0.01) and a._raeder_zeit == 10.0
    a.raeder(10.1, math.nan, -0.01)
    assert a._raeder is None and a._raeder_zeit is None


def test_rueckfolger_ohne_alte_radtempi(uhr):
    w = WeltKG(uhr, pfosten(0.5))
    w.takt(4).fahren(5.0)
    w.regler_haelt()
    w.a.raeder = lambda *_a, **_k: None          # keine neuen Radtempi mehr
    w.a._raeder, w.a._raeder_zeit = (-0.01, -0.01), w.uhr.now
    gesehen = []
    original = fk.rueckfolger.Rueckfolger.befehl

    def befehl(self, *args, raeder=None, **kwargs):
        gesehen.append((w.uhr.now - w.a._raeder_zeit, raeder))
        return original(self, *args, raeder=raeder, **kwargs)

    fk.rueckfolger.Rueckfolger.befehl = befehl
    try:
        w.freikommen(max_s=6.0)
    finally:
        fk.rueckfolger.Rueckfolger.befehl = original
    assert any(alter > tor_modul.FREIKOMMEN_RAD_ALTER_S for alter, _r in gesehen)
    assert all(r is None for alter, r in gesehen if alter > tor_modul.FREIKOMMEN_RAD_ALTER_S)
    assert all(r == (-0.01, -0.01) for alter, r in gesehen
               if alter <= tor_modul.FREIKOMMEN_RAD_ALTER_S)


def test_knoten_uhr_ohne_fortschritt_steht_im_anlauf(uhr):
    """Meldet das Tor Anlauf (kein Gleichlauf, etwa nach einem Radwechsel mit
    langem Servoverzug), steht die Uhr ohne Fortschritt auch im Knoten; mit
    Gleichlauf laeuft sie wieder (Befund der Gegenpruefung)."""
    w = WeltKG(uhr, pfosten(0.5))
    w.takt(4).fahren(5.0)
    w.regler_haelt()
    echt_stand, echt_odom = w.a.tor_stand, w.a.odom
    zustand = {'anlauf': True, 'lage': None}

    def stand(t, s):
        if s is not None and s.get('aktiv') and zustand['anlauf']:
            s = dict(s, gleichlauf=False)
        return echt_stand(t, s)

    def odom(t, x, y, yaw, v, om):
        # der Knoten sieht keinen Fortschritt mehr, sobald das Tor aktiv ist
        if w.gate._freikommen_active and zustand['lage'] is None:
            zustand['lage'] = (x, y, yaw)
        if zustand['lage'] is not None:
            x, y, yaw = zustand['lage']
        return echt_odom(t, x, y, yaw, v, om)

    w.a.tor_stand, w.a.odom = stand, odom
    w.anfrage = w.a.anfrage_beginnen(w.uhr.now, 0.40, 0.05)
    for _ in range(int(5.0 / TAKT)):                  # 5 s im Anlauf
        w.takt()
    assert w.kennwort is None, (w.kennwort, w.a.tor_grund)
    assert zustand['lage'] is not None
    zustand['anlauf'] = False                          # Gleichlauf: Uhr laeuft
    for _ in range(int(4.0 / TAKT)):
        w.takt()
        if w.kennwort is not None:
            break
    assert w.kennwort == 'ohne_fortschritt', (w.kennwort, w.a.tor_grund)


def test_weg_einer_anderen_anfrage_wird_nicht_benutzt():
    """Ein Weg mit anderer Nummer (alter Weg im dauerhaften Thema) gilt nicht:
    Der Knoten folgt ihm nicht und endet nach der Antwortfrist."""
    a = FreikommenAblauf(start='x', gebogen=True)
    weg = fw.Weg([(0.0, 0.0, 0.0), (0.3, 0.0, 0.0)], [0.0, fw.eckenabstand(
        (0.0, 0.0, 0.0), (0.3, 0.0, 0.0))])
    a._phase = 'wartet'
    a.zustand = 'faehrt_zurueck'
    a._anfrage_nr = 5
    a._seit = 0.0
    a.weg_eingang(0.0, weg.als_json(4))
    a._tor = {'aktiv': False, 'zulaessig_m': 0.0, 'gefahren_m': 0.0, 'rueckfahrten': 0,
              'sperrgrund': '', 'spur_grund': '', 'gleichlauf': False, 'gebogen': True,
              'anfrage': 5, 'weg_bereit': True}
    a._status = {'state': 'running', 'phase': 'fahre_zum_raum', 'cancel_pending': False,
                 'active_command': {'type': 'go_to_room', 'room': 'r'}}
    # Eingaenge frisch halten
    a._tor_zeit = a._odom_zeit = a._status_zeit = 0.1
    a._pose = (0.3, 0.0, 0.0)
    for t in (0.1, 0.12):
        a.scan(t, [(3.0, 0.0, 0.0)] * 60)
    a._zurueck_gebogen(0.2)
    assert a._phase == 'wartet' and a._folger is None and a._befehl is None
    a.weg_eingang(0.2, weg.als_json(5))
    a._tor_zeit = a._odom_zeit = a._status_zeit = 0.25
    a.scan(0.25, [(3.0, 0.0, 0.0)] * 60)
    a.scan(0.26, [(3.0, 0.0, 0.0)] * 60)
    a._zurueck_gebogen(0.3)
    assert a._phase == 'folgt' and a._folger is not None

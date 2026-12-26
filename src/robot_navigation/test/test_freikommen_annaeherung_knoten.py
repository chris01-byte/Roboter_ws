"""Knoten freikommen im Paket Annaeherung (KONZEPT 10.44).

Anlass „Kollisionsmonitor haelt, Nav2 will fahren“ (freikommen_befund.
MonitorHalt, KONZEPT 10.23), Erlaubnis des Tuerweg-Planers, Grenzen der
Flaechenregel (ART_FLAECHE), kein Haltebereich vor der Kontur. Gespielte Welt
wie in test_freikommen_knoten.py.
"""
import json
import math

import pytest

from test_freikommen_knoten import (  # noqa: I100
    DT, EMPFAENGER, PARAMETER, Welt, _Log, _themen, pruefe_befehle, ros, tuer)
from robot_navigation import freikommen as modul
from robot_navigation import freikommen_befund as bf
from robot_navigation import freikommen_gleichlauf as gl
from robot_navigation import freikommen_spur as fs

assert ros                                      # Vorrichtung aus test_freikommen_knoten
ART = gl.ART_FLAECHE


# ---------------------------------------------------------------------------
#  Kollisionsmonitor haelt, Nav2 will fahren
# ---------------------------------------------------------------------------

def spiele(m, dauer, ein=(0.05, 0.0), aus=(0.0, 0.0), v=0.0, w=0.0, t=0.0, lage=(0.0, 0.0)):
    """dauer Sekunden mit 20 Hz: Befehl vor dem Monitor, dahinter (None: er schweigt),
    Amadeus faehrt mit v, w. Gibt die Zeit am Ende zurueck."""
    x, g = lage
    for k in range(int(round(dauer / 0.05))):
        t = round(t + 0.05, 6)
        x, g = x + v * 0.05, g + w * 0.05
        m.lage(x, 0.0, g, t)
        e = ein(k) if callable(ein) else ein
        a = aus(k) if callable(aus) else aus
        m.eingang(e[0], e[1], t)
        if a is not None:
            m.ausgang(a[0], a[1], t + 0.002)
    return t


def test_monitor_haelt_nach_zwei_sekunden():
    m = bf.MonitorHalt()
    assert m.zuletzt_s(0.0) == math.inf
    t = spiele(m, 1.6)
    assert m.haelt(t) is False and m.zuletzt_s(t) == math.inf
    t = spiele(m, 0.6, t=t)
    assert m.haelt(t) is True and m.zuletzt_s(t) == 0.0
    # Nav2 hoert auf: nach einem Fuenftel des Fensters haelt er nicht mehr, der Halt
    # bleibt gemerkt
    t2 = spiele(m, 1.0, ein=(0.0, 0.0), t=t)
    assert m.haelt(t2) is False and m.zuletzt_s(t2) == pytest.approx(0.6, abs=0.1)
    m.neue_fahrt()
    assert m.zuletzt_s(t2) == math.inf and m.haelt(t2) is False


@pytest.mark.parametrize('ein, aus, haelt', [
    ((0.05, 0.0), (0.0, 0.0), True),
    ((0.05, 0.0), (0.0199, 0.0), True), ((0.05, 0.0), (0.0205, 0.0), False),
    ((0.05, 0.1), (0.01, 0.02), True), ((0.05, 0.1), (0.01, 0.05), False),
    ((0.0, 0.2), (0.0, 0.0), True), ((0.0, -0.2), (0.0, -0.07), True),
    ((0.0, 0.2), (0.0, 0.1), False),
    ((0.05, 0.0), None, True),                          # nach 2 s Stillstand schweigt er
    ((0.004, 0.0), (0.0, 0.0), False), ((0.0, 0.01), (0.0, 0.0), False),
    ((-0.0196, 0.0), (0.0, 0.0), False), ((-0.02, 0.1), (0.0, 0.0), False),
])
def test_monitor_was_als_halt_zaehlt(ein, aus, haelt):
    m = bf.MonitorHalt()
    t = spiele(m, 3.0, ein=ein, aus=aus)
    assert m.haelt(t) is haelt


def test_monitor_einzelne_scans_lassen_durch():
    for jeder, haelt in ((6, True), (4, False)):        # 17 oder 25 Prozent durch
        m = bf.MonitorHalt()
        t = spiele(m, 3.0, aus=lambda k, j=jeder: (0.05, 0.0) if k % j == 0 else (0.0, 0.0))
        assert m.haelt(t) is haelt, jeder


@pytest.mark.parametrize('v, w, haelt', [(0.010, 0.0, True), (0.016, 0.0, False),
                                         (0.0, 0.04, True), (0.0, 0.06, False)])
def test_monitor_kommt_amadeus_voran_ist_es_keine_klemme(v, w, haelt):
    m = bf.MonitorHalt()
    t = spiele(m, 3.0, v=v, w=w)
    assert m.haelt(t) is haelt


def test_monitor_ohne_frische_eingaenge_nichts():
    m = bf.MonitorHalt()
    t = spiele(m, 3.0)
    assert m.haelt(t) and not m.haelt(t + 0.3)          # alles schweigt
    m.lage(math.nan, 0.0, 0.0, t)
    assert not m.haelt(t)                               # Odometrie unlesbar
    m = bf.MonitorHalt()
    m.eingang(math.nan, 0.0, 1.0)
    m.ausgang(0.0, math.inf, 1.0)
    assert m.haelt(1.0) is False
    for falsch in (0.0, -1.0, math.nan):
        with pytest.raises(ValueError):
            bf.MonitorHalt(fenster_s=falsch)


# ---------------------------------------------------------------------------
#  Ablauf
# ---------------------------------------------------------------------------

def erlaubnis(erlaubt, schema=modul.RUECKZUG_SCHEMA):
    return json.dumps({'schema': schema, 'erlaubt': erlaubt, 'grund': ''})


class WeltA(Welt):
    """Fahrtor mit den Grenzen der Flaechenregel; Befehle vor und nach dem Monitor. Vor
    der Anfrage sagt der Tuerweg-Planer, ob er hier zuruecksetzen darf (``planer``)."""

    def __init__(self, punkte=None, annaeherung=True, planer=True, **kwargs):
        super().__init__(punkte, annaeherung=annaeherung, **kwargs)
        self.planer = planer
        if annaeherung:
            self.tor_erlaubt, self.tor_abzug = 0.20, 2 * ART.anhalteweg_m

    def anfrage(self, *args, **kwargs):
        if self.planer is not None:
            self.a.rueckzug(self.t, erlaubnis(self.planer))
        return super().anfrage(*args, **kwargs)

    def nav(self, dauer, v=0.05, durch=0.0):
        """Regler und Fahrtor befehlen v, der Monitor laesst den Anteil durch."""
        ende = self.t + dauer
        while self.t < ende - 1e-9:
            self.a.regler(self.t, v, 0.0)
            self.a.tor_befehl(self.t + 0.001, v, 0.0)
            self.a.monitor_eingang(self.t + 0.002, v, 0.0)
            self.a.monitor_ausgang(self.t + 0.003, v * durch, 0.0)
            self.schritt(0.05, ohne_tick=True)

    def klemme(self, dauer=3.0, danach=0.4):
        self.schritt(0.5, ohne_tick=True)
        self.nav(dauer)
        self.nav(danach, v=0.0)                          # der Baum nimmt den Weg zurueck


def vor_dem_bug(n=30):
    """Wandstueck vorn links: im Polster und dicht davor (wie in K-6w)."""
    return [(0.32 + 0.004 * (k % 25), 0.24 - 0.003 * k) for k in range(n)]


def test_klemme_setzt_zurueck():
    w = WeltA(vor_dem_bug())
    w.klemme()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    assert -w.x == pytest.approx(0.20 - 2 * ART.anhalteweg_m, abs=0.01)
    pruefe_befehle(w)
    rueck = [v for _t, v, _z in w.befehle_der_anfrage() if v < 0.0]
    assert min(rueck) == -ART.tempo_mps and rueck[0] == -gl.KNOTEN_ANLAUF_MPS


def test_erst_wenn_der_letzte_fahrbefehl_ausgelaufen_ist():
    """Der Monitor laesst kurz vor der Anfrage einen Befehl durch: Die Raeder ruehren sich
    erst 0,13 bis 0,3 s spaeter, die Odometrie zeigt so lange Stillstand. Begaenne die
    Rueckfahrt jetzt, beendete das Fahrtor sie mit „anlauf“ (in der Simulation gesehen)."""
    w = WeltA(vor_dem_bug())
    w.klemme()
    w.a.monitor_ausgang(w.t, 0.0, -0.2)
    los = w.t
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    rueck = [t for t, v, _z in w.befehle_der_anfrage() if v < 0.0]
    assert rueck[0] - los >= modul.RUHE_NACH_BEFEHL_S - 1e-6
    # ohne frischen Befehl beginnt sie wie bisher gleich
    w = WeltA(vor_dem_bug())
    w.klemme()
    los = w.t
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
    rueck = [t for t, v, _z in w.befehle_der_anfrage() if v < 0.0]
    assert rueck[0] - los < 0.3


@pytest.mark.parametrize('befehl, zaehlt', [((0.0, 0.0), False), ((0.0005, 0.004), False),
                                            ((0.002, 0.0), True), ((0.0, -0.2), True),
                                            ((-0.02, 0.0), True), ((math.nan, 0.0), True)])
def test_was_als_fahrbefehl_zaehlt(befehl, zaehlt):
    w = WeltA(vor_dem_bug())
    w.a.monitor_ausgang(10.0, *befehl)
    assert w.a._befehl_wirkt_noch(10.0 + modul.RUHE_NACH_BEFEHL_S - 0.01) is zaehlt
    assert w.a._befehl_wirkt_noch(10.0 + modul.RUHE_NACH_BEFEHL_S) is False


def test_faehrt_nav2_weiter_beginnt_keine_rueckfahrt():
    """Kommen immer neue Fahrbefehle durch, endet die Anfrage wie ohne Stillstand."""
    w = WeltA(vor_dem_bug())
    w.klemme()
    echt = w.schritt

    def schritt(*args, **kwargs):
        w.a.monitor_ausgang(w.t, 0.0, 0.1)
        return echt(*args, **kwargs)
    w.schritt = schritt
    assert w.anfrage() == ('aborted', 'kein_stillstand')
    assert not [v for _t, v, _z in w.befehle_der_anfrage() if v < 0.0]


def test_der_knoten_sieht_die_klemme_vor_dem_planer():
    """Der Planer meldet sie nach 2 s und ruft gleich das Freikommen: Dann muss der Knoten
    sie schon gesehen haben, auch wenn er die Befehle etwas spaeter bekommt."""
    assert bf.MONITOR_FENSTER_KNOTEN_S <= bf.MONITOR_FENSTER_S - 0.4
    for dauer, status in ((1.5, 'succeeded'), (1.1, 'aborted')):
        w = WeltA(vor_dem_bug())
        w.klemme(dauer=dauer, danach=0.0)
        assert w.anfrage()[0] == status, dauer


def test_ohne_das_paket_bleibt_es_wie_bisher():
    """Derselbe Halt ohne den Parameter: Der Haltebereich StopVorne ist belegt; waere er es
    nicht, haette der Regler bis zuletzt Fahrt befohlen (kein Anlass)."""
    w = WeltA(vor_dem_bug(), annaeherung=False)
    w.klemme()
    assert w.anfrage() == ('aborted', 'haltebereich_belegt')
    w = WeltA(tuer(), annaeherung=False)
    w.klemme()
    status, kennwort = w.anfrage()
    assert status == 'aborted' and kennwort in ('keine_engstelle', 'kein_laserhindernis')
    assert w.x == 0.0


def test_klemme_nur_wenn_der_monitor_eben_hielt():
    # der Monitor liess den Befehl durch (Amadeus steht aus einem anderen Grund)
    w = WeltA(vor_dem_bug())
    w.schritt(0.5, ohne_tick=True)
    w.nav(3.0, durch=1.0)
    w.nav(0.4, v=0.0)
    assert w.anfrage()[0] == 'aborted' and w.x == 0.0
    # zu lange her (seither kein Befehl)
    w = WeltA(vor_dem_bug())
    w.klemme(danach=0.1)
    w.schritt(bf.ANFRAGE_FRIST_S + 0.5, ohne_tick=True)
    assert w.anfrage() == ('aborted', 'keine_engstelle') and w.x == 0.0
    assert w.a.stand()['untergrund'] == bf.UNTERGRUND_KEIN_WEG
    # nichts in der Naehe: kein Hindernis, das der Laser zeigt
    w = WeltA([])
    w.klemme()
    assert w.anfrage() == ('aborted', 'keine_engstelle')
    assert w.a.stand()['untergrund'] == bf.UNTERGRUND_NICHTS_IM_RAND


def test_nur_mit_der_erlaubnis_des_planers():
    """Amadeus haengt nicht an einer engen Tuer, oder dort steht jemand: nicht zurueck."""
    for planer in (False, None):
        w = WeltA(vor_dem_bug(), planer=planer)
        w.klemme()
        assert w.anfrage() == ('aborted', 'keine_engstelle') and w.x == 0.0
        assert w.a.stand()['untergrund'] == bf.UNTERGRUND_KEINE_ENGE_TUER
        assert w.a.stellen.je_fahrt == 0                # zaehlt nicht als Versuch
    # ohne Anlass bleibt der Grund der des Anlasses
    w = WeltA(vor_dem_bug(), planer=False)
    w.schritt(bf.ANFRAGE_FRIST_S + 0.5, ohne_tick=True)
    assert w.anfrage() == ('aborted', 'keine_engstelle')
    assert w.a.stand()['untergrund'] == bf.UNTERGRUND_KEIN_WEG
    # ohne das Paket fragt ihn niemand
    w = WeltA(tuer(), annaeherung=False, planer=None)
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')


def test_die_erlaubnis_gilt_nur_kurz_und_nur_lesbar():
    # Baum: hoechstens ein Warten und ein Plan zwischen der Frage und dem Freikommen
    for alter, ergebnis in ((5.0, 'succeeded'), (7.0, 'aborted')):
        w = WeltA(vor_dem_bug(), planer=None, anfrage_frist_s=20.0)
        w.klemme()
        w.a.rueckzug(w.t, erlaubnis(True))
        w.schritt(alter, ohne_tick=True)
        assert w.anfrage()[0] == ergebnis, alter
    for text in ('', '{', '[]', 'null', '[' * 20000, erlaubnis(1), erlaubnis('ja'),
                 erlaubnis(True, 'fremd.v1'), '{"erlaubt": true}', None):
        assert modul.rueckzug_lesen(text) is None
        w = WeltA(vor_dem_bug(), planer=None)
        w.klemme()
        w.a.rueckzug(w.t, erlaubnis(True))
        w.a.rueckzug(w.t, text)                         # loescht die Erlaubnis
        assert w.anfrage() == ('aborted', 'keine_engstelle')
    assert modul.rueckzug_lesen(erlaubnis(True)) is True
    assert modul.rueckzug_lesen(erlaubnis(False)) is False


def test_ein_neuer_auftrag_vergisst_die_klemme():
    w = WeltA(vor_dem_bug())
    w.klemme(danach=0.2)
    assert w.a.monitor.zuletzt_s(w.t) < 1.0
    w.status = dict(w.status, active_command={'type': 'go_to_room', 'room': 'Anderswo'})
    w.schritt(0.3, ohne_tick=True)
    assert w.a.monitor.zuletzt_s(w.t) == math.inf


def test_regler_halt_ist_auch_hier_ein_anlass():
    w = WeltA(tuer())
    w.bereit()
    assert w.anfrage() == ('succeeded', 'zurueckgesetzt')


@pytest.mark.parametrize('anzahl, sperrt', [(3, False), (4, True)])
def test_punkte_im_gehaeuse_sperren(anzahl, sperrt):
    w = WeltA(vor_dem_bug() + [(0.30, -0.05 * k) for k in range(anzahl)])
    w.klemme()
    ergebnis = w.anfrage()
    assert (ergebnis == ('aborted', 'haltebereich_belegt')) is sperrt
    assert (w.x == 0.0) is sperrt


@pytest.mark.parametrize('dahinter, weit', [(0.10, 0.08), (0.06, None)])
def test_etwas_neben_dem_heck_begrenzt_die_rueckfahrt(dahinter, weit):
    """Der Laser sieht seitlich neben dem Heck (bis 146 Grad): Steht dort etwas, geht es nur
    bis dorthin, und unter 8 cm gar nicht."""
    x = -fs.HECK_M - dahinter
    w = WeltA(vor_dem_bug() + [(x, 0.20 - 0.002 * k) for k in range(6)])
    w.klemme()
    if weit is None:
        assert w.anfrage() == ('aborted', 'haltebereich_belegt') and w.x == 0.0
        assert w.a.stand()['untergrund'] == bf.UNTERGRUND_WUERDE_BELEGT
    else:
        assert w.anfrage() == ('succeeded', 'zurueckgesetzt')
        assert -w.x == pytest.approx(weit, abs=0.015)


@pytest.mark.parametrize('nach, ergebnis', [
    (0.06, ('succeeded', 'zurueckgesetzt')), (0.03, ('aborted', 'ohne_fortschritt'))])
def test_haengt_er_hinten_zaehlt_ab_5_cm_als_gelungen(nach, ergebnis):
    w = WeltA(vor_dem_bug())
    w.klemme()
    schritt = w._bewegen

    def bewegen():
        if -w.x >= nach:
            w.folgt = 0.0
        schritt()
    w._bewegen = bewegen
    assert w.anfrage() == ergebnis


@pytest.mark.parametrize('grund', ['kein_stillstand', 'konflikt'])
@pytest.mark.parametrize('annaeherung, frei_nach, ende, frist', [
    (True, 1.2, ('succeeded', 'zurueckgesetzt'), None),
    (True, 9.0, ('aborted', 'tor_gesperrt'), modul.STILLSTAND_FRIST_S),
    (False, 1.2, ('aborted', 'tor_gesperrt'), modul.TOR_ANTWORT_S)])
def test_tor_gleich_frei_dann_warten(grund, annaeherung, frei_nach, ende, frist):
    """Das Tor sieht Amadeus noch ausrollen oder den Regler noch befehlen: Im Paket wartet
    der Knoten hoechstens STILLSTAND_FRIST_S, statt nach 0,5 s aufzugeben."""
    w = WeltA(tuer(), annaeherung=annaeherung)
    erlaubt, w.tor_erlaubt, w.tor_sperrgrund = w.tor_erlaubt, None, grund
    w.bereit()
    w.a.rueckzug(w.t, erlaubnis(True))
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    while w.a.zustand != 'faehrt_zurueck':
        w.schritt()
    beginn = w.t
    while w.a.ergebnis(anfrage) is None and w.t < beginn + 20.0:
        if w.t - beginn >= frei_nach and w.tor_erlaubt is None:
            w.tor_erlaubt, w._tor_versucht = erlaubt, False
        w.schritt()
    assert w.a.ergebnis(anfrage) == ende
    if frist is not None:
        assert w.a.stand()['tor_grund'] == grund
        assert frist <= w.t - beginn <= frist + 0.2


@pytest.mark.parametrize('annaeherung, dauer, ende', [
    (True, 1.2, ('succeeded', 'zurueckgesetzt')), (True, 9.0, ('aborted', 'eingang_alt')),
    (False, 1.2, ('aborted', 'eingang_alt'))])
def test_stockt_der_rechner_kurz_wartet_der_knoten(annaeherung, dauer, ende):
    """Kommt bei der Anfrage gerade kein Scan, wartet er im Paket bis STILLSTAND_FRIST_S;
    Amadeus steht dabei nur."""
    w = WeltA(tuer(), annaeherung=annaeherung)
    w.bereit()
    w.aus.add('scan')
    w.schritt(1.0, ohne_tick=True)
    w.a.rueckzug(w.t, erlaubnis(True))
    beginn = w.t
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    while w.a.ergebnis(anfrage) is None and w.t < beginn + 25.0:
        if w.t - beginn >= dauer:
            w.aus.discard('scan')
        w.schritt()
    assert w.a.ergebnis(anfrage) == ende
    if ende[0] == 'aborted':
        assert w.x == 0.0 and w.t - beginn <= modul.STILLSTAND_FRIST_S + 0.2


def test_die_ganze_anfrage_bleibt_unter_dem_waechter():
    """Ausrollen, Warten am Tor und die laengste Rueckfahrt zusammen: Nach
    ANNAEHERUNG_ANFRAGE_FRIST_S haelt er an, statt dass der Waechter des mission_manager
    die Fahrt beendet."""
    import mission_manager.freikommen_meldung as fm
    assert modul.ANNAEHERUNG_ANFRAGE_FRIST_S + 1.5 < fm.ANFRAGE_HOECHSTENS_S
    w = WeltA(vor_dem_bug())
    erlaubt, w.tor_erlaubt, w.tor_sperrgrund = 0.24, None, 'kein_stillstand'
    w.klemme()
    w.a.rueckzug(w.t, erlaubnis(True))
    beginn = w.t
    anfrage = w.a.anfrage_beginnen(w.t, 0.40, 0.05)
    w.folgt, w.drift_v = 0.6, -0.02                     # langsamer als gedacht, rollt noch aus
    start = None
    while w.a.ergebnis(anfrage) is None and w.t < beginn + 30.0:
        if w.t - beginn > 1.5:
            w.drift_v = 0.0
            start = w.x if start is None else start
        if w.tor_erlaubt is None and w.a.zustand == 'faehrt_zurueck' and w.t - w.a._seit > 1.8:
            w.tor_erlaubt, w._tor_versucht = erlaubt, False
        w.schritt()
    assert w.a.ergebnis(anfrage) == ('succeeded', 'zurueckgesetzt')
    assert ART.gelungen_ab_m < start - w.x < 0.24 - 2 * ART.anhalteweg_m
    assert (modul.ANNAEHERUNG_ANFRAGE_FRIST_S - 0.1 <= w.t - beginn     # Anhalten 0,5 s
            <= modul.ANNAEHERUNG_ANFRAGE_FRIST_S + 0.7 < fm.ANFRAGE_HOECHSTENS_S - 0.5)


def test_grenzen_und_ausschluss():
    a = modul.FreikommenAblauf(start='x', annaeherung=True)
    assert a.art is ART and a.befehl_mps == ART.tempo_mps
    assert a.haltebereich == modul.FREIKOMMEN_KOERPER
    b = modul.FreikommenAblauf(start='x')
    assert b.art is gl.ART_SPUR and b.befehl_mps == modul.BEFEHL_MPS
    assert b.haltebereich == modul.FREIKOMMEN_HALTEBEREICH
    for falsch in ({'annaeherung': 1}, {'annaeherung': True, 'gebogen': True}):
        with pytest.raises(ValueError):
            modul.FreikommenAblauf(start='x', **falsch)
    assert DT > 0.0


# ---------------------------------------------------------------------------
#  Echter Knoten
# ---------------------------------------------------------------------------

def test_echter_knoten_liest_vor_und_nach_dem_monitor(ros):
    log = _Log()
    node = ros('annaeherung:=true', log=log)
    # sendet weiter nur auf den Eingang Freikommen des Fahrtors
    assert _themen(node.publishers) == [
        ('/cmd_vel_freikommen_raw', 'Twist'), ('/freikommen/status_json', 'String')]
    assert _themen(node.subscriptions) == sorted(
        EMPFAENGER + [('/cmd_vel', 'Twist'), ('/cmd_vel_smoothed', 'Twist'),
                      ('/tuerweg/rueckzug_json', 'String')])
    namen = {name for name in node._parameters
             if name not in ('use_sim_time', 'start_type_description_service')}
    assert namen == set(PARAMETER) | {'monitor_ein_topic', 'monitor_aus_topic'}
    assert node.ablauf.annaeherung is True and node.ablauf.art is ART

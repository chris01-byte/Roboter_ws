"""Knoten freikommen und echtes Fahrtor zusammen, Paket Annaeherung (KONZEPT 10.48, K-7.2).

Der Antrieb der Nachstellung folgt mit Laufzeit und Rampe (Fahrwerk aus
test_freikommen_tor) und haengt hinter dem Kollisionsmonitor. Anlass: In der
Simulation liess der Monitor 0,1 s vor der Rueckfahrt noch einen Drehbefehl
durch. Die Odometrie zeigte Stillstand, die Rueckfahrt begann, erst dann
zuckten die Raeder, und das Fahrtor beendete sie mit „anlauf“.
"""
import json
import math

import pytest

from test_freikommen_annaeherung_knoten import erlaubnis, vor_dem_bug  # noqa: I100
from test_freikommen_annaeherung_tor import WeltA, bereit
from test_freikommen_tor import ROOM, TAKT, Fahrwerk, twist, uhr
from robot_navigation import freikommen as fk

assert uhr                                      # Vorrichtung aus test_freikommen_tor
FERN = [(3.0 * math.cos(k * 0.1), 3.0 * math.sin(k * 0.1), 0.0) for k in range(60)]
VOR_M = 0.40                                    # so weit faehrt er vor der Klemme


class HinterMonitor(Fahrwerk):
    """Antrieb hinter dem Kollisionsmonitor (Welt.monitor); der Knoten hoert beide Seiten."""

    def schritt(self, welt, ausgang, dt):
        aus = welt.monitor(ausgang)
        t = welt.uhr.now
        welt.a.monitor_eingang(t, ausgang.linear.x, ausgang.angular.z)
        welt.a.monitor_ausgang(t, aus.linear.x, aus.angular.z)
        super().schritt(welt, aus, dt)


class WeltZusammen(WeltA):
    """Welt des Fahrtors (WeltA), dazu der Ablauf des Knotens; er befiehlt die Rueckfahrt."""

    def __init__(self, uhr_, gate, output):
        super().__init__(uhr_, gate, output)
        self.a = fk.FreikommenAblauf(start='welt', annaeherung=True)
        self.fahrwerk = HinterMonitor(self)
        self.fk_roh = True
        self.haelt = False              # der Monitor haelt vorwaerts und drehen an
        self.rest = 0                   # so viele Takte laesst er den Glaetter noch durch
        self.anfrage = self.ergebnis = None

    def laser(self):
        """Wandstueck vorn links am Ort der Klemme, sonst nichts in der Naehe."""
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        nah = []
        for wx, wy in vor_dem_bug():
            dx, dy = wx + VOR_M - self.x, wy - self.y
            x, y = c * dx + s * dy, -s * dx + c * dy
            nah.append((x, y, math.degrees(math.atan2(y, x - 0.245)) % 360.0))
        return nah + FERN

    def monitor(self, befehl):
        if self.rest > 0:
            self.rest -= 1
            return twist(0.0, -0.2)
        return twist() if self.haelt and befehl.linear.x >= 0.0 else befehl

    def takt(self, n=1, dt=TAKT):
        for _ in range(n):
            super().takt(1, dt)
            a, t, aus = self.a, self.uhr.now, self.output[-1]
            a.tor_stand(t, fk.tor_stand_lesen(json.dumps(self.gate._freikommen_stand())))
            a.odom(t, self.x, self.y, self.yaw, abs(self.v), self.w)
            a.raeder(t, *self.fahrwerk.gemessen())
            a.scan(t, self.laser())
            a.status(t, ROOM)
            a.rueckzug(t, erlaubnis(True))
            if self.nav is not None:
                a.regler(t, *self.nav)
            a.tor_befehl(t, aus.linear.x, aus.angular.z)
            self.fk = a.tick(t)
            if self.anfrage is not None and self.ergebnis is None:
                self.ergebnis = a.ergebnis(self.anfrage)
        return self

    def klemme(self):
        """VOR_M vorwaerts; dann haelt der Monitor, waehrend Nav2 weiter drehen will. Danach
        nimmt der Baum den Weg zurueck."""
        self.nav = (0.05, 0.0)
        self.takt(int(round(VOR_M / 0.05 / TAKT)))
        self.haelt = True
        self.nav = (0.0, -0.2)
        self.takt(int(round(3.0 / TAKT)))
        self.nav = (0.0, 0.0)
        self.takt(8)
        self.nav = None
        return self

    def freikommen(self, sekunden=25.0):
        self.anfrage = self.a.anfrage_beginnen(self.uhr.now, 0.40, 0.05)
        assert self.anfrage is not None
        for _ in range(int(sekunden / TAKT)):
            self.takt()
            if self.ergebnis is not None:
                break
        return self.ergebnis


def zusammen(uhr_):
    gate, welt, _log, _stand = bereit(uhr_, bahn=())
    neu = WeltZusammen(uhr_, gate, welt.output)
    return neu.takt(8)


@pytest.mark.parametrize('durch', [0, 1, 2, 3])
def test_letzter_drehbefehl_kurz_vor_der_rueckfahrt(uhr, durch):
    """Vor der Anfrage laesst der Monitor noch ``durch`` Takte des Glaetters durch."""
    w = zusammen(uhr).klemme()
    w.rest = durch
    w.takt(max(1, durch))
    x0 = w.x
    assert w.freikommen() == ('succeeded', fk.KENNWORT_ERFOLG), w.a.tor_grund
    assert w.gate._freikommen_count == 1 and x0 - w.x > 0.10


def test_ohne_das_warten_beendet_das_tor_mit_anlauf(uhr, monkeypatch):
    """Gegenprobe: Ohne K-7.2 scheitert dieselbe Anfrage wie in der Simulation. Die Raeder
    zucken erst, wenn das Tor die Rueckfahrt schon freigegeben hat."""
    monkeypatch.setattr(fk, 'RUHE_NACH_BEFEHL_S', 0.0)
    w = zusammen(uhr).klemme()
    w.takt(1)
    assert w.freikommen() == ('succeeded', fk.KENNWORT_ERFOLG)       # ohne Restbefehl
    w = zusammen(uhr).klemme()
    w.rest = 1
    w.takt(1)
    x0 = w.x
    assert w.freikommen() == ('aborted', 'tor_gesperrt')
    assert w.a.tor_grund == 'anlauf' and abs(x0 - w.x) < 0.005

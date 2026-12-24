"""Schaltbare Störungen der Raumfahrt-Simulation (reine Teile, ohne ROS).

Entwurf „Simulation der Raumfahrt anpassen“, Abschnitt 3. Jede Störung hat
die Vorgabe aus: Ohne Eintrag im Manifest entsteht kein Objekt, und die
Simulation rechnet genau wie vorher (test_aus_unveraendert_befehlsprofil).

Bisher: Odometrie getrennt von der wahren Lage (Abschnitt 3.1, Commit S2);
mehrere Aufträge je Lauf mit den Auftragswegen „werkzeug“ und „direkt“,
Ereignisplan mit Bewegungsauslösern und Versetzen von Hand als Matrix
(Abschnitte 3.3 und 3.9, Commit S3); Versetzziele aus der Lagenschau und
erklärte Sonderorte (Abschnitt 3.4, Commit S5); das Ereignis ``knoten_beenden``
(ein SIGKILL an genau eine geprüfte PID im eigenen PID-Namensraum) und ``frist_aus``
an Ausfällen (Abschnitte 3.9 und 3.11, Commit S6).

Wie die Odometrie am Roboter entsteht (gelesen, Entwurf 3.1):
``base_hardware`` zählt die Radgeber und veröffentlicht sie in der Raumfahrt
nur als ``/fusion/hwt601/wheel_odom_raw``; einziger Besitzer von ``/odom`` und
``odom→base_link`` ist der EKF ``hwt601_mapping_ekf``. Er nimmt aus den Rädern
nur die Vorwärtsgeschwindigkeit und vom Kreisel nur die Drehrate um z
(``ekf_hwt601_mapping.yaml``). Der Kreisel wird beim Start 10 s im Stand
kalibriert, danach ist der Bias eingefroren (``hwt601_shadow.yaml``,
``gyro_bias_calibration_s``).

Nachgebildet: Weg aus den Rädern, Gier aus dem Kreisel, Schlupf je Rad,
Maßstab, Bias und Rauschen des Kreisels. Nicht nachgebildet: Dynamik und
Rauschen des EKF, 30 statt 50 Hz, Kovarianzen (bleiben null wie heute),
Durchdrehen der Räder an einer Berührung (starre Welt: blockierte Räder
zählen nichts), ein EKF, der nach einem Neustart bei null beginnt.
"""
from __future__ import annotations

import math
import os
import signal
import time
from pathlib import Path

import numpy as np

from sh_robustheit_welt import RADABSTAND_M

# Rauschen des Kreisels ist je 100-Hz-Probe angegeben (hwt601_shadow.yaml:
# angular_velocity_variance 5e-7 aus der 600-s-Standaufnahme, σ = 7,1e-4 rad/s)
KREISEL_PROBE_S = 0.01
VORZEICHEN = ('plus', 'minus')
# Stufen der Odometrie (Entwurf 3.1, Herleitung im README_RAUMFAHRT.md):
# Schlupf je Rad (links, rechts), Kreisel Maßstab, Bias (rad/s), Rauschen je
# 100-Hz-Probe (rad/s). ``vorzeichen`` 'plus': Räder drehen weiter, als der Boden
# hergibt (Schlupf positiv), der Kreisel zählt mehr Drehung als wahr (Maßstab
# und Bias positiv); 'minus' kehrt alle drei um. Das Rauschen hat kein Vorzeichen.
STUFEN = {
    'odometrie': {
        'getrennt_ideal': {'schlupf': (0.0, 0.0), 'kreisel_skala': 0.0,
                           'kreisel_bias_radps': 0.0, 'kreisel_rauschen_radps': 0.0},
        'ueblich': {'schlupf': (0.005, 0.010), 'kreisel_skala': 0.001,
                    'kreisel_bias_radps': 5e-5, 'kreisel_rauschen_radps': 7.1e-4},
        'hart': {'schlupf': (0.01, 0.03), 'kreisel_skala': 0.005,
                 'kreisel_bias_radps': 3e-4, 'kreisel_rauschen_radps': 7.1e-4},
    },
}
# Schlüssel unter stoerungen (Szenario oder Manifest); weitere Störungen kommen
# mit ihren Commits dazu
STOERUNGEN_SCHLUESSEL = frozenset({'odometrie', 'rutschen'})
ODOMETRIE_SCHLUESSEL = frozenset({'stufe', 'vorzeichen', 'saat'})
# Freie Zahlen statt Stufe: nur in einem Zusatz zur Analyse ("zusatz": true)
ODOMETRIE_ZUSATZ_SCHLUESSEL = frozenset({'schlupf', 'kreisel_skala', 'kreisel_bias_radps',
                                         'kreisel_rauschen_radps'})
# Vorbedingung odom_gleich_wahr in der Stufe getrennt_ideal (Entwurf 3.1)
ODOM_GLEICH_WAHR_M = 1e-6
ODOM_GLEICH_WAHR_RAD = 1e-6


def gier_differenz(a: float, b: float) -> float:
    """a − b auf (−π, π]."""
    return math.atan2(math.sin(a - b), math.cos(a - b))


def bogen_weg(x: float, y: float, gier: float, v: float, omega: float, h: float) -> tuple:
    """(x, y) nach einem Schritt der Länge ``h`` auf dem Bogen mit Tempo ``v`` und
    Drehrate ``omega`` ab (x, y, gier); dieselbe Rechnung wie ``Odometrie.schritt``.

    Seit dem Lauf wf_pruefen_g2_sprung_2: Die Welt rechnet damit den Weg eines Schritts,
    in dem die Räder fahren und die Hand zugleich dreht (Drehung beim Tragen)."""
    if abs(omega) > 1e-9:
        return (x + v / omega * (math.sin(gier + omega * h) - math.sin(gier)),
                y - v / omega * (math.cos(gier + omega * h) - math.cos(gier)))
    return x + v * h * math.cos(gier), y + v * h * math.sin(gier)


class Odometrie:
    """Veröffentlichte Odometrie getrennt von der wahren Lage (Entwurf 3.1).

    - Räder: ``v_l = v − w·b/2``, ``v_r = v + w·b/2`` aus dem Antriebsmodell.
      Wahr am Boden ``v_l·(1 − s_l)``, ``v_r·(1 − s_r)`` (``boden``); ``s`` darf
      negativ sein. Die Radgeber zählen die Raddrehung: ``v_rad = (v_l + v_r)/2``.
    - Kreisel: ``ω = dgier_wahr/h · (1 + k) + Bias + Rauschen``; ``dgier_wahr``
      ist die ganze wahre Drehung des Schritts. Das Rauschen ist je 100-Hz-Probe
      angegeben und wird auf die Schrittweite umgerechnet (σ·√(0,01 s/h)), damit
      ein unregelmäßiger Takt die Drift des Winkels nicht ändert.
    - Lage im Rahmen odom, Start (0, 0, 0): ``gier += ω·h``; der Weg ``v_rad·h``
      geht in Richtung der Gier in der Mitte des Schritts, als Sehne des Bogens
      (dieselbe Rechnung wie ap06_world.World.integrate). Ohne Störung ist die
      Odometrie damit auf Rundung gleich der wahren Lage (getrennt_ideal).
    - Seitliche Bewegung sieht die Odometrie nicht (am Roboter ebenso).
    """

    def __init__(self, radabstand_m: float = RADABSTAND_M, schlupf=(0.0, 0.0),
                 kreisel_bias_radps: float = 0.0, kreisel_skala: float = 0.0,
                 kreisel_rauschen_radps: float = 0.0, zufall=None):
        schlupf = tuple(float(s) for s in schlupf)
        if len(schlupf) != 2 or not all(-0.5 < s < 0.5 for s in schlupf):
            raise ValueError('Odometrie: schlupf (links, rechts) je zwischen -0,5 und 0,5')
        if not 0. < float(radabstand_m):
            raise ValueError('Odometrie: radabstand_m > 0 erwartet')
        if not -0.5 < float(kreisel_skala) < 0.5 or float(kreisel_rauschen_radps) < 0.:
            raise ValueError('Odometrie: kreisel_skala zwischen -0,5 und 0,5, Rauschen >= 0')
        if float(kreisel_rauschen_radps) > 0. and zufall is None:
            raise ValueError('Odometrie: Rauschen braucht einen eigenen Zufallsgenerator')
        self.radabstand_m = float(radabstand_m)
        self.schlupf = schlupf
        self.kreisel_bias_radps = float(kreisel_bias_radps)
        self.kreisel_skala = float(kreisel_skala)
        self.kreisel_rauschen_radps = float(kreisel_rauschen_radps)
        self.zufall = zufall
        self.lage = np.zeros(3)       # (x, y, gier) im Rahmen odom, Gier ohne Umbruch
        self.twist = np.zeros(2)      # (v_rad, Kreiselrate)

    def boden(self, v_rad: float, w_rad: float) -> tuple:
        """(v, w) der Räder -> wahres (v, w) am Boden mit Schlupf je Rad."""
        b = self.radabstand_m
        links = (float(v_rad) - float(w_rad) * b / 2) * (1.0 - self.schlupf[0])
        rechts = (float(v_rad) + float(w_rad) * b / 2) * (1.0 - self.schlupf[1])
        return (links + rechts) / 2, (rechts - links) / b

    def kreisel(self, dgier_wahr: float, h: float) -> float:
        """Gemessene Drehrate über einen Schritt der Länge ``h``."""
        omega = float(dgier_wahr) / h * (1.0 + self.kreisel_skala) + self.kreisel_bias_radps
        if self.kreisel_rauschen_radps > 0.:
            omega += float(self.zufall.normal(
                0., self.kreisel_rauschen_radps * math.sqrt(KREISEL_PROBE_S / h)))
        return omega

    def schritt(self, v_rad: float, dgier_wahr: float, h: float) -> None:
        """Ein Schritt: Weg aus den Rädern, Gier aus dem Kreisel (auch im Stand)."""
        if not h > 0.:
            raise ValueError('Odometrie: Schritt > 0 erwartet')
        v = float(v_rad)
        omega = self.kreisel(dgier_wahr, h)
        x, y, gier = (float(a) for a in self.lage)
        if abs(omega) > 1e-9:
            x += v / omega * (math.sin(gier + omega * h) - math.sin(gier))
            y -= v / omega * (math.cos(gier + omega * h) - math.cos(gier))
        else:
            x += v * h * math.cos(gier)
            y += v * h * math.sin(gier)
        self.lage[:] = x, y, gier + omega * h
        self.twist[:] = v, omega

    def gier_sprung(self, dgier: float) -> None:
        """Drehung von Hand, die der Kreisel sieht (mit seinem Maßstab); Weg 0 m."""
        self.lage[2] += float(dgier) * (1.0 + self.kreisel_skala)

    def zustand(self) -> tuple:
        """Für die Rücknahme eines Schritts bei Berührung (RaumfahrtWelt.integrate)."""
        return self.lage.copy(), self.twist.copy()

    def zuruecksetzen(self, zustand: tuple) -> None:
        lage, twist = zustand
        self.lage[:] = lage
        self.twist[:] = twist


def stoerungen_fuer(manifest: dict, szenario: dict = None) -> dict:
    """Störungen eines Szenarios: manifest.stoerungen, je Schlüssel ersetzt vom Szenario."""
    stoerungen = dict(manifest.get('stoerungen') or {})
    stoerungen.update((szenario or {}).get('stoerungen') or {})
    return stoerungen


def odometrie_konfig(eintrag: dict, zusatz: bool = False) -> dict:
    """Eintrag ``stoerungen.odometrie`` prüfen -> Größen der Odometrie und Saat.

    Pflicht: ``stufe`` aus STUFEN['odometrie']; außer in getrennt_ideal auch
    ``vorzeichen`` ('plus' oder 'minus', beide kommen im Satz vor). ``saat``
    (Vorgabe 1) für das Rauschen des Kreisels. Freie Zahlen
    (ODOMETRIE_ZUSATZ_SCHLUESSEL) ersetzen Werte der Stufe nur in einem Zusatz.
    """
    if not isinstance(eintrag, dict):
        raise ValueError('stoerungen.odometrie: Wörterbuch erwartet')
    erlaubt = ODOMETRIE_SCHLUESSEL | ODOMETRIE_ZUSATZ_SCHLUESSEL
    unbekannt = sorted(k for k in eintrag if k not in erlaubt)
    if unbekannt:
        raise ValueError(f'stoerungen.odometrie: unbekannte Schlüssel {unbekannt} (erlaubt: '
                         + ', '.join(sorted(erlaubt)) + ')')
    stufe = eintrag.get('stufe')
    if stufe not in STUFEN['odometrie']:
        raise ValueError(f'stoerungen.odometrie: stufe {stufe!r} unbekannt (bekannt: '
                         + ', '.join(STUFEN['odometrie']) + ')')
    frei = sorted(k for k in eintrag if k in ODOMETRIE_ZUSATZ_SCHLUESSEL)
    if frei and not zusatz:
        raise ValueError(f'stoerungen.odometrie: freie Zahlen {frei} nur in einem Zusatz '
                         '("zusatz": true); sonst nur benannte Stufen')
    vorzeichen = eintrag.get('vorzeichen')
    if vorzeichen is None and stufe != 'getrennt_ideal':
        raise ValueError(f'stoerungen.odometrie: Stufe {stufe} braucht vorzeichen '
                         f'{VORZEICHEN}')
    if vorzeichen is not None and vorzeichen not in VORZEICHEN:
        raise ValueError(f'stoerungen.odometrie: vorzeichen {vorzeichen!r} nicht in '
                         f'{VORZEICHEN}')
    saat = eintrag.get('saat', 1)
    if isinstance(saat, bool) or not isinstance(saat, int) or saat < 0:
        raise ValueError('stoerungen.odometrie: saat ganze Zahl >= 0 erwartet')
    werte = dict(STUFEN['odometrie'][stufe])
    faktor = -1.0 if vorzeichen == 'minus' else 1.0
    werte['schlupf'] = tuple(faktor * s for s in werte['schlupf'])
    werte['kreisel_skala'] *= faktor
    werte['kreisel_bias_radps'] *= faktor
    for k in frei:
        werte[k] = tuple(eintrag[k]) if k == 'schlupf' else float(eintrag[k])
    return {'stufe': stufe, 'vorzeichen': vorzeichen, 'saat': saat, 'frei': frei, **werte}


def odometrie_bauen(eintrag, zusatz: bool = False, radabstand_m: float = RADABSTAND_M):
    """Odometrie aus ``stoerungen.odometrie``; ohne Eintrag None (wie heute)."""
    if eintrag is None:
        return None
    k = odometrie_konfig(eintrag, zusatz)
    return Odometrie(radabstand_m, schlupf=k['schlupf'],
                     kreisel_bias_radps=k['kreisel_bias_radps'],
                     kreisel_skala=k['kreisel_skala'],
                     kreisel_rauschen_radps=k['kreisel_rauschen_radps'],
                     zufall=np.random.default_rng(k['saat']))


# Rutschstellen (KONZEPT 10.44): An einer Schwelle greift ein Rad besser als das andere,
# oder beide drehen durch; Amadeus kommt ein paar Zentimeter zur Seite, und die
# Radsensoren merken es nicht. Beobachtet an den Türschwellen der Laborwohnung
# (Projektinhaber 20.12.2026: „immer etwas wegdriftet“), Größe nicht gemessen. Eintrag:
# von, nach (Strecke in der Welt, die die Antriebsachse vorwärts überquert), weg_m (so viel
# Fahrweg dauert es), quer_m (links der Fahrt positiv), grad (Drehung, links positiv; der
# Kreisel sieht sie), wie_oft (höchstens so oft, Vorgabe 1).
RUTSCH_SCHLUESSEL = frozenset({'von', 'nach', 'weg_m', 'quer_m', 'grad', 'wie_oft'})


def rutschen_konfig(eintraege) -> list:
    """Einträge ``stoerungen.rutschen`` prüfen -> Liste mit Zählern für die Welt."""
    if eintraege is None:
        return []
    if not isinstance(eintraege, list):
        raise ValueError('stoerungen.rutschen: Liste erwartet')
    aus = []
    for k, e in enumerate(eintraege):
        wo = f'stoerungen.rutschen[{k}]'
        if not isinstance(e, dict):
            raise ValueError(f'{wo}: Wörterbuch erwartet')
        _unbekannt(e, RUTSCH_SCHLUESSEL, wo)
        punkte = []
        for name in ('von', 'nach'):
            p = e.get(name)
            if not isinstance(p, (list, tuple)) or len(p) != 2:
                raise ValueError(f'{wo}.{name}: [x, y] erwartet')
            punkte.append(tuple(_zahl(v, f'{wo}.{name}', -math.inf) for v in p))
        if punkte[0] == punkte[1]:
            raise ValueError(f'{wo}: von und nach sind gleich')
        aus.append({'von': punkte[0], 'nach': punkte[1],
                    'weg_m': _zahl(e.get('weg_m', 0.10), f'{wo}.weg_m', 0.0, groesser=True),
                    'quer_m': _zahl(e.get('quer_m', 0.0), f'{wo}.quer_m', -0.3),
                    'gier_rad': math.radians(_zahl(e.get('grad', 0.0), f'{wo}.grad', -30.0)),
                    'uebrig': _ganz(e.get('wie_oft', 1), f'{wo}.wie_oft', 100, 1), 'rest_m': 0.0})
    return aus


def ueberquert(a, b, von, nach) -> bool:
    """Schneidet der Schritt a -> b die Strecke von -> nach (Berührung am Ende von b zählt)?"""
    def seite(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    s0, s1 = seite(von, nach, a), seite(von, nach, b)
    if (s0 > 0.0) == (s1 > 0.0) or s0 == 0.0:
        return False
    t0, t1 = seite(a, b, von), seite(a, b, nach)
    return (t0 > 0.0) != (t1 > 0.0) or t0 == 0.0 or t1 == 0.0


def odometrie_werte(welt) -> tuple:
    """Veröffentlichte Odometrie (x, y, gier, v, w) im Rahmen odom.

    Ohne ``welt.odometrie`` genau die Rechnung von vorher (Anlage.odometrie,
    Stand 3149d3d): Lage im Rahmen des Starts, Gier ohne Umbruch,
    Geschwindigkeit der Welt. Mit Odometrie deren Lage und (v_rad, Kreiselrate).
    """
    odometrie = getattr(welt, 'odometrie', None)
    if odometrie is None:
        lokal = welt.local([welt.pose[:2]])[0]
        gier = float(welt.pose[2] - welt.start[2])
        v, w_ = float(welt.velocity[0]), float(welt.velocity[1])
        return float(lokal[0]), float(lokal[1]), gier, v, w_
    x, y, gier = (float(a) for a in odometrie.lage)
    v, w_ = (float(a) for a in odometrie.twist)
    return x, y, gier, v, w_


def odom_rahmen_start(start) -> tuple:
    """Rahmen odom einer fehlerfreien Odometrie vor jedem Versetzen: der Rahmen des
    Starts (wie ``welt.local``) als (theta, tx, ty) mit p_odom = R(theta)·p_welt + t."""
    theta = -float(start[2])
    c, s = math.cos(theta), math.sin(theta)
    x, y = float(start[0]), float(start[1])
    return theta, -(c * x - s * y), -(s * x + c * y)


def rahmen_anwenden(rahmen, lage) -> tuple:
    """Lage (x, y, Gier) der Welt im Rahmen (theta, tx, ty) -> (x, y, Gier)."""
    theta, tx, ty = (float(v) for v in rahmen)
    c, s = math.cos(theta), math.sin(theta)
    x, y, gier = (float(v) for v in lage)
    return c * x - s * y + tx, s * x + c * y + ty, gier + theta


def rahmen_nach_versetzen(rahmen, von, nach, dgier_odom: float) -> tuple:
    """Rahmen der fehlerfreien Odometrie nach einem Versetzen von Hand.

    Eine fehlerfreie Odometrie zählt beim Versetzen 0 m Weg und die Drehung, die der
    Kreisel sieht (``dgier_odom``: die Drehung oder 0). Vorher zeigte sie
    ``rahmen(von)``, danach dieselbe Stelle mit der Gier plus ``dgier_odom``; der neue
    Rahmen bildet ``nach`` genau dorthin ab (seit der Nachbesserung nach Gegenprüfung).
    """
    ox, oy, ogier = rahmen_anwenden(rahmen, von)
    theta = ogier + float(dgier_odom) - float(nach[2])
    c, s = math.cos(theta), math.sin(theta)
    nx, ny = float(nach[0]), float(nach[1])
    return theta, ox - (c * nx - s * ny), oy - (s * nx + c * ny)


def wahre_lage_odom(welt) -> tuple:
    """Wahre Lage im Rahmen odom, wenn die Odometrie fehlerfrei wäre.

    Ohne Versetzen der Rahmen des Starts (genau die Rechnung von vorher). Nach einem
    Versetzen der Rahmen ``welt.odom_rahmen`` (rahmen_nach_versetzen): Der Sprung selbst
    ist dann kein Fehler der Odometrie, sie zählt ihn gewollt nicht mit.
    """
    rahmen = getattr(welt, 'odom_rahmen', None)
    if rahmen is not None:
        return rahmen_anwenden(rahmen, welt.pose)
    lokal = welt.local([welt.pose[:2]])[0]
    return float(lokal[0]), float(lokal[1]), float(welt.pose[2] - welt.start[2])


def odom_abweichung(welt) -> tuple:
    """(Abstand m, Gier rad) zwischen veröffentlichter Odometrie und der Lage, die eine
    fehlerfreie Odometrie zeigte (wahre_lage_odom; ohne Versetzen die wahre Lage)."""
    x, y, gier = odometrie_werte(welt)[:3]
    wx, wy, wgier = wahre_lage_odom(welt)
    return math.hypot(x - wx, y - wy), abs(gier_differenz(gier, wgier))


def welt_zu_odom(welt, punkte) -> np.ndarray:
    """Punkte der Welt in den Rahmen odom, wie ihn das Produkt aus /odom und TF sieht.

    Ohne Odometrie ``welt.local`` wie vorher (odom ist der Rahmen des Starts).
    Mit Odometrie: in den Körperrahmen der wahren Lage, dann mit der Lage der
    Odometrie nach odom (T_odom_base · T_welt_base⁻¹).
    """
    odometrie = getattr(welt, 'odometrie', None)
    if odometrie is None:
        return welt.local(punkte)
    x, y, gier = (float(a) for a in welt.pose)
    ox, oy, ogier = (float(a) for a in odometrie.lage)
    c, s = math.cos(gier), math.sin(gier)
    koerper = (np.asarray(punkte, dtype=float) - (x, y)) @ np.array([[c, -s], [s, c]])
    oc, os_ = math.cos(ogier), math.sin(ogier)
    return koerper @ np.array([[oc, os_], [-os_, oc]]) + (ox, oy)


def odom_pause_aktiv(jetzt: float, pause_bis: float) -> bool:
    """Veröffentlicht die Anlage gerade keine Odometrie (Ereignis odom_pause)?"""
    return jetzt < pause_bis


def _zahl(wert, wo: str, minimum: float = 0.0, groesser: bool = False) -> float:
    """Endliche Zahl (kein Wahrheitswert) ab ``minimum`` (oder darüber) -> float, sonst ValueError."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        raise ValueError(f'{wo}: Zahl erwartet, nicht {wert!r}')
    if wert < minimum or (groesser and wert <= minimum):
        raise ValueError(f'{wo}: Zahl {"über" if groesser else "ab"} {minimum:g} erwartet, '
                         f'nicht {wert!r}')
    return float(wert)


def _ganz(wert, wo: str, bis: int, ab: int = 0) -> int:
    """Ganze Zahl in [ab, bis] -> int, sonst ValueError."""
    if isinstance(wert, bool) or not isinstance(wert, int) or not ab <= wert <= bis:
        raise ValueError(f'{wo}: ganze Zahl von {ab} bis {bis} erwartet, nicht {wert!r}')
    return wert


def _unbekannt(eintrag: dict, erlaubt, wo: str) -> None:
    unbekannt = sorted(k for k in eintrag if k not in erlaubt)
    if unbekannt:
        raise ValueError(f'{wo}: unbekannte Schlüssel {unbekannt} (erlaubt: '
                         + ', '.join(sorted(erlaubt)) + ')')


# ---------------------------------------------------------------------------
#  Versetzen von Hand (Entwurf 3.3, Commit S3)
# ---------------------------------------------------------------------------
# Größe als Matrix, nicht als gekoppelte Stufen: Verschiebung längs oder quer zur
# längeren Seite des Raums, in dem base_link steht, und Drehung getrennt. 0,30 m und
# 12° sind die Starttoleranz des Wächters (localization_guard
# global_scan_maximum_seed_error_m, ..._yaw_deg), 8° die Übereinstimmung zweier Scans
# (global_scan_localizer consensus_maximum_yaw_error_deg); 0,5 m, 1,0 m und 20° liegen
# darüber.
VERSATZ_VERSCHIEBUNG_M = (0.0, 0.3, 0.5, 1.0)
VERSATZ_DREHUNG_GRAD = (0, 8, 12, 20)
VERSATZ_RICHTUNG = ('laengs', 'quer')
# 'plus'/'minus': entlang der Achse des Raums in Richtung wachsender/fallender Koordinate
VERSATZ_DREHSINN = ('links', 'rechts')     # links: Gier nimmt zu (gegen den Uhrzeigersinn)
# Zellen, in denen das Maß des Starts nach der Rechnung des Entwurfs (2.2) mehr als 5 %
# der Fälle nicht erkennt: bekannte Grenze des Maßes; sie werden gefahren und gemessen,
# „erkannt“ ist dort kein Kriterium (Entwurf 3.3)
VERSATZ_BLINDE_ZELLEN = frozenset({(0.0, 8), (0.0, 12), (0.3, 0), (0.3, 8)})
# Vorhersage aus der Wandtrefferquote des Starts an der alten (geglaubten) Lage nach dem
# Sprung, um die Grenze des Starts (0,85) herum (Entwurf 3.3); die Klasse beschreibt den
# Lauf, sie ist kein Grenzwert eines Pakets
QUOTE_ERKENNBAR_UNTER = 0.80
QUOTE_NICHT_ERKENNBAR_UEBER = 0.90
# Benannte Stufen außerhalb der Matrix. 'getragen': Größenordnung des Versetzens in
# K-6k (Entscheidungen des Integrators, Abschnitt 0: erstes Versetzen rund 1,2 m,
# aufgelaufen 1,7 und 2,0 m; der Kreisel zählte die Drehung, z. B. 60°, die Odometrie
# 0,00 m Weg). Eine Störung, keine Grenze: Sie prüft, ob ein Paket ein Versetzen dieser
# Größe erkennt; die Odometrie zählt wie dort nur die Drehung über den Kreisel.
STUFEN['versetzen'] = {
    'getragen': {'verschiebung_m': 1.5, 'drehung_grad': 60},
}
# Drehung beim Versetzen von Hand (seit Wiederfinden Commit 15, Nachtrag „Drehung beim
# Tragen als Sprung“ in README_RAUMFAHRT.md): nicht mehr als Sprung der Odometrie in einem
# Schritt, sondern nach dem Absetzen über die Zeit des Tragens verteilt, auf der Stelle mit
# dieser Drehrate. Die wahre Gier dreht dabei mit, der Kreisel sieht die Drehung wie jede
# andere (Maßstab, Bias, Rauschen der Stufe), die Räder zählen 0 m. 0,5 rad/s (rund 29°/s):
# so schnell, dass AMCL je Scan höchstens einmal neu rechnet (update_min_a 0,05 rad aus
# nav2_params_real.yaml bei laser_hz 10 der Manifeste; ein Test hält beides fest). Nicht
# gemessen: Wie schnell ein Mensch Amadeus beim Tragen dreht, ist nicht bekannt; schneller
# zu drehen ist eine eigene Störung, die die Simulation nicht nachbildet. Die Verschiebung
# bleibt ein Sprung (Hände und Körper im Laser sind nicht nachgebildet).
TRAGEN_DREHRATE_RADPS = 0.5
# Gerade getragen über Sekunden (seit Simulation Commit 24, Entscheidung 3.15): Am Roboter
# hebt der Projektinhaber Amadeus an und schiebt ihn über die Stützräder (KONZEPT 10.17); die
# Räder stehen, die Odometrie zeigt 0 m Weg, der Laser wandert über Sekunden. Ein Versetzen
# mit ``gerade_getragen`` {"dauer_s": N, "ueber": [[x, y], …]} springt deshalb nicht: Die wahre
# Lage wandert in N Sekunden mit gleichem Tempo von der jetzigen Lage über die Punkte zum Ziel,
# ohne Drehung (Gier des Ziels wie jetzt). ``ueber`` legt den Weg durch die Türen (kein Weg
# durch Wände); das Gehäuse muss überall auf dem Weg frei sein (raumfahrt_sim.RaumfahrtWelt.
# gerade_tragen_grund). Nur mit einem Ziel ohne Drehung: Ort als ``ziel`` (Sonderort oder
# Zusatz) oder Zelle der Matrix mit Drehung 0. Die Dauer ist eine Störung, keine Grenze; ein
# Mensch trägt in einer Wohnung nicht schneller als im Gehen (rund 1 m/s, MENSCH_TEMPO_M_S),
# deshalb höchstens GERADE_TRAGEN_MAX_S.
GERADE_TRAGEN_SCHLUESSEL = frozenset({'dauer_s', 'ueber'})
GERADE_TRAGEN_MAX_S = 30.0
VERSATZ_SCHLUESSEL = frozenset({'verschiebung_m', 'drehung_grad', 'richtung', 'vorzeichen',
                                'drehsinn', 'stufe'})
# Freier Zielort (x, y, Gier im Weltrahmen) nur in einem Zusatz zur Analyse oder als
# erklärter Sonderort (seit S5, Entwurf 3.4: etwa „in der Tür“; ``sonderort`` ist der
# Grund als Text)
VERSATZ_ZUSATZ_SCHLUESSEL = frozenset({'ziel', 'sonderort'})
# Ort aus der Lagenschau (seit S5, Entwurf 3.4): {"aus": "lagenschau", "klasse": …,
# "drehbereich_frei": true/false (fehlt: gleich), "nummer": n}. Gezogen wird vor dem
# Start aus der Datei neben dem Manifest (raumfahrt_lagenschau.ort_ziehen), nicht von
# Hand gewählt.
VERSATZ_LAGENSCHAU_SCHLUESSEL = frozenset({'aus', 'klasse', 'drehbereich_frei', 'nummer'})
# Klassen von Lagen (Entwurf 3.4; Regeln in raumfahrt_lagenschau.klasse)
LAGEN_KLASSEN = ('falsch_eindeutig', 'eindeutig', 'grenzfall', 'umsehen_hilft',
                 'nie_eindeutig')


def versatz_konfig(ort, zusatz: bool = False) -> dict:
    """Ort eines Versetzens (Ereignis ``versetzen``, Schlüssel ``ort``) prüfen.

    Vier Formen: Zelle der Matrix (``verschiebung_m`` aus VERSATZ_VERSCHIEBUNG_M,
    ``drehung_grad`` aus VERSATZ_DREHUNG_GRAD, nicht beide null), benannte Stufe
    (``stufe`` aus STUFEN['versetzen']), Ort aus der Lagenschau (``aus``
    "lagenschau", seit S5) oder ``ziel`` (x, y, Gier), nur im Zusatz oder mit
    ``sonderort`` (Grund als Text, seit S5).
    Mit Verschiebung Pflicht: ``richtung`` (laengs/quer zur längeren Raumseite) und
    ``vorzeichen`` (plus/minus); mit Drehung Pflicht: ``drehsinn`` (links/rechts).
    """
    if not isinstance(ort, dict):
        raise ValueError('ort: Wörterbuch erwartet')
    if 'aus' in ort:
        return _versatz_lagenschau(ort)
    _unbekannt(ort, VERSATZ_SCHLUESSEL | VERSATZ_ZUSATZ_SCHLUESSEL, 'ort')
    if 'sonderort' in ort and 'ziel' not in ort:
        raise ValueError('ort: sonderort nur mit ziel')
    if 'ziel' in ort:
        sonderort = ort.get('sonderort')
        if 'sonderort' in ort and not (isinstance(sonderort, str) and sonderort.strip()):
            raise ValueError('ort.sonderort: Grund als Text erwartet')
        if not zusatz and sonderort is None:
            raise ValueError('ort: freier Zielort (ziel) nur in einem Zusatz ("zusatz": true) '
                             'oder als erklärter Sonderort (sonderort: Grund); sonst Matrix, '
                             'benannte Stufe oder Ort aus der Lagenschau')
        if set(ort) - {'sonderort'} != {'ziel'}:
            raise ValueError('ort: ziel steht allein (höchstens mit sonderort)')
        ziel = ort['ziel']
        if not isinstance(ziel, (list, tuple)) or len(ziel) != 3:
            raise ValueError('ort.ziel: (x, y, Gier) erwartet')
        ziel = tuple(_zahl(v, 'ort.ziel', minimum=-math.inf) for v in ziel)
        return {'form': 'ziel', 'ziel': ziel, 'stufe': None, 'zelle': None,
                'blinde_zelle': False, 'sonderort': sonderort}
    if 'stufe' in ort:
        if ort['stufe'] not in STUFEN['versetzen']:
            raise ValueError(f'ort: stufe {ort["stufe"]!r} unbekannt (bekannt: '
                             + ', '.join(STUFEN['versetzen']) + ')')
        if 'verschiebung_m' in ort or 'drehung_grad' in ort:
            raise ValueError('ort: stufe oder Matrix (verschiebung_m, drehung_grad), nicht beides')
        werte = STUFEN['versetzen'][ort['stufe']]
        verschiebung, drehung, form = werte['verschiebung_m'], werte['drehung_grad'], 'stufe'
    else:
        verschiebung = ort.get('verschiebung_m', 0.0)
        drehung = ort.get('drehung_grad', 0)
        if verschiebung not in VERSATZ_VERSCHIEBUNG_M or isinstance(verschiebung, bool):
            raise ValueError(f'ort: verschiebung_m {verschiebung!r} nicht in der Matrix '
                             f'{VERSATZ_VERSCHIEBUNG_M}')
        if drehung not in VERSATZ_DREHUNG_GRAD or isinstance(drehung, bool):
            raise ValueError(f'ort: drehung_grad {drehung!r} nicht in der Matrix '
                             f'{VERSATZ_DREHUNG_GRAD}')
        if not verschiebung and not drehung:
            raise ValueError('ort: Verschiebung und Drehung null (nichts versetzt)')
        form = 'matrix'
    if verschiebung:
        if ort.get('richtung') not in VERSATZ_RICHTUNG:
            raise ValueError(f'ort: richtung {ort.get("richtung")!r} nicht in {VERSATZ_RICHTUNG}')
        if ort.get('vorzeichen') not in VORZEICHEN:
            raise ValueError(f'ort: vorzeichen {ort.get("vorzeichen")!r} nicht in {VORZEICHEN}')
    elif 'richtung' in ort or 'vorzeichen' in ort:
        raise ValueError('ort: richtung und vorzeichen nur mit Verschiebung')
    if drehung:
        if ort.get('drehsinn') not in VERSATZ_DREHSINN:
            raise ValueError(f'ort: drehsinn {ort.get("drehsinn")!r} nicht in {VERSATZ_DREHSINN}')
    elif 'drehsinn' in ort:
        raise ValueError('ort: drehsinn nur mit Drehung')
    zelle = (float(verschiebung), int(drehung)) if form == 'matrix' else None
    return {'form': form, 'stufe': ort.get('stufe'), 'verschiebung_m': float(verschiebung),
            'drehung_grad': float(drehung), 'richtung': ort.get('richtung'),
            'vorzeichen': ort.get('vorzeichen'), 'drehsinn': ort.get('drehsinn'),
            'zelle': zelle, 'blinde_zelle': zelle in VERSATZ_BLINDE_ZELLEN}


def _versatz_lagenschau(ort: dict) -> dict:
    """Form „Ort aus der Lagenschau“ (seit S5): Klasse, Merkmal, Nummer; Ziel erst gezogen."""
    _unbekannt(ort, VERSATZ_LAGENSCHAU_SCHLUESSEL, 'ort (lagenschau)')
    if ort['aus'] != 'lagenschau':
        raise ValueError(f'ort.aus: nur "lagenschau", nicht {ort["aus"]!r}')
    if ort.get('klasse') not in LAGEN_KLASSEN:
        raise ValueError(f'ort.klasse: {ort.get("klasse")!r} nicht in {LAGEN_KLASSEN}')
    frei = ort.get('drehbereich_frei')
    if frei is not None and not isinstance(frei, bool):
        raise ValueError('ort.drehbereich_frei: Wahrheitswert erwartet (fehlt: gleich)')
    if 'nummer' not in ort:
        raise ValueError('ort.nummer fehlt (die n-te Lage der Klasse in fester Reihenfolge)')
    nummer = _ganz(ort['nummer'], 'ort.nummer', 10 ** 6)
    return {'form': 'lagenschau', 'klasse': ort['klasse'], 'drehbereich_frei': frei,
            'nummer': nummer, 'ziel': None, 'stufe': None, 'zelle': None,
            'blinde_zelle': False}


def versatz_ziel(pose, raum, konfig: dict) -> tuple:
    """Zielort (x, y, Gier) eines Versetzens ab der wahren Lage ``pose``.

    ``raum``: Rechteck (x0, x1, y0, y1) des Raums, in dem base_link steht (None:
    ValueError, außer beim freien Zielort). „längs“ ist die Achse der längeren Seite
    (bei gleich langen Seiten x), „quer“ die andere; die Verschiebung geht im
    Weltrahmen entlang dieser Achse, die Drehung um base_link. Ein Ort aus der
    Lagenschau muss vor dem Start gezogen sein (``ziel`` gesetzt, raumfahrt_sim).
    """
    if konfig['form'] == 'ziel':
        return tuple(konfig['ziel'])
    if konfig['form'] == 'lagenschau':
        if konfig.get('ziel') is None:
            raise ValueError('Ort aus der Lagenschau ist noch nicht gezogen')
        return tuple(konfig['ziel'])
    if raum is None:
        raise ValueError('base_link steht in keinem Raum (Richtung längs/quer unbestimmt)')
    x0, x1, y0, y1 = (float(v) for v in raum)
    x, y, gier = (float(v) for v in pose)
    if konfig['verschiebung_m']:
        laengs_x = (x1 - x0) >= (y1 - y0)
        entlang_x = laengs_x if konfig['richtung'] == 'laengs' else not laengs_x
        d = konfig['verschiebung_m'] * (1.0 if konfig['vorzeichen'] == 'plus' else -1.0)
        x, y = (x + d, y) if entlang_x else (x, y + d)
    if konfig['drehung_grad']:
        gier += math.radians(konfig['drehung_grad']) * (
            1.0 if konfig['drehsinn'] == 'links' else -1.0)
    return x, y, math.atan2(math.sin(gier), math.cos(gier))


def quote_klasse(quote) -> str:
    """Vorhersage aus der Wandtrefferquote des Starts an der alten Lage (Entwurf 3.3)."""
    if quote is None:
        return 'unbekannt'
    if quote < QUOTE_ERKENNBAR_UNTER:
        return 'erkennbar_erwartet'
    if quote > QUOTE_NICHT_ERKENNBAR_UEBER:
        return 'nicht_erkennbar_erwartet'
    return 'grenze'


def tuer_von(durchgaenge, xy):
    """Nummer (ab 0) der Türöffnung, in der der Punkt liegt, sonst None."""
    x, y = float(xy[0]), float(xy[1])
    for nummer, (x0, x1, y0, y1) in enumerate(durchgaenge):
        if x0 <= x <= x1 and y0 <= y <= y1:
            return nummer
    return None


# ---------------------------------------------------------------------------
#  Aufträge und Auftragswege (Entwurf 3.9, Commit S3)
# ---------------------------------------------------------------------------
# Ohne ``auftraege`` gilt genau ein Auftrag an ``raum`` über das Werkzeug (wie vor S3).
AUFTRAG_SCHLUESSEL = frozenset({'raum', 'weg', 'pause_s', 'warte_auf', 'frist_s', 'erwartet',
                                # seit Wiederfinden Commit 15: Urteil, auf das warte_auf urteil
                                # wartet
                                'urteil'})
# werkzeug: tools/kartierung/raumauftrag.py --raum (liest erst, sendet nur bei bestätigtem
# Standort; lehnt es ab, ist das ein Fehler des Laufs). direkt: genau eine Nachricht
# {"type":"go_to_room","room","room_id"} auf /mission_manager/command_json wie die App,
# ohne Vorprüfung (das Produkt darf sich auf keinen Sender verlassen).
AUFTRAGSWEGE = ('werkzeug', 'direkt')
# zeit: pause_s warten; bereit: pause_s, dann bis /localization/ready true ist,
# höchstens frist_s; nichts: sofort nach dem Ende des vorigen Auftrags; urteil (seit
# Wiederfinden Commit 15, Entscheidung 3.12 d): bis die laufende Lageprüfung nach Beginn
# des Wartens zum ersten Mal ``urteil`` meldet (höchstens frist_s), dann pause_s (0 bis
# URTEIL_PAUSE_MAX_S), dann senden; nur mit weg direkt und wiederfinden ab beobachten
# (das prüft lade_manifest)
WARTE_AUF = ('zeit', 'bereit', 'nichts', 'urteil')
# „binnen 0,5 s nach der ersten widerlegten Probe“ (Entscheidung 3.12 d, Auftrag): eine
# Probe kommt alle pose_check_period_s 0,5 s; danach wäre es nicht mehr die erste
URTEIL_PAUSE_MAX_S = 0.5
WARTE_URTEILE = ('confirmed', 'supported', 'occluded', 'refuted')
# Was ein Auftrag ab dem zweiten erwarten kann (Kriterien mit Vorsatz a<n>_; der erste
# Auftrag erwartet wie bisher, was unter szenario.erwartet steht)
AUFTRAG_ERWARTET_SCHLUESSEL = frozenset({
    'mission', 'kein_kontakt', 'ziel_xy_m', 'ziel_gier_rad', 'durch_tuer', 'meldung',
    'meldung_beginnt', 'abgelehnt_beginnt'})


def auftraege_fuer(szenario: dict) -> list:
    """Aufträge eines Szenarios mit Vorgaben (ohne ``auftraege``: einer wie vor S3)."""
    eintraege = szenario.get('auftraege') or [{}]
    aus = []
    for nummer, a in enumerate(eintraege, 1):
        eintrag = {'nummer': nummer, 'raum': a.get('raum', szenario['raum'] if nummer == 1
                                                   else None),
                   'weg': a.get('weg', 'werkzeug'), 'warte_auf': a.get('warte_auf', 'nichts'),
                   'pause_s': float(a.get('pause_s', 0.0)),
                   'frist_s': None if a.get('frist_s') is None else float(a['frist_s']),
                   'erwartet': a.get('erwartet')}
        if 'urteil' in a:
            eintrag['urteil'] = a['urteil']         # seit Commit 15, nur mit warte_auf urteil
        aus.append(eintrag)
    return aus


def auftraege_pruefen(szenario: dict, fahrziele) -> list:
    """``auftraege`` eines Szenarios streng prüfen -> auftraege_fuer(szenario) (ValueError).

    - Der erste Auftrag fährt in ``raum`` (fehlt ``raum``, gilt der des Szenarios;
      sonst muss er gleich sein) und hat kein eigenes ``erwartet`` (das ist
      ``szenario.erwartet``).
    - Jeder Raum hat ein Fahrziel; ``weg`` aus AUFTRAGSWEGE; ``warte_auf`` aus
      WARTE_AUF mit ``pause_s`` (zeit: über 0; bereit: ab 0) und ``frist_s`` (nur
      bei bereit, über 0); bei ``nichts`` weder Pause noch Frist.
    - ``direkt`` ist Pflicht für jeden Auftrag, der abgelehnt werden soll
      (``erwartet.abgelehnt_beginnt``, dann ohne weitere Erwartung), und für jeden
      ab dem zweiten, der nicht mit ``warte_auf: bereit`` wartet (das Werkzeug
      lehnt ohne bestätigten Standort ab, das wäre ein Fehler des Laufs).
    """
    if 'auftraege' not in szenario:
        return auftraege_fuer(szenario)
    eintraege = szenario['auftraege']
    if not isinstance(eintraege, list) or not eintraege:
        raise ValueError('auftraege: nichtleere Liste erwartet')
    for nummer, a in enumerate(eintraege, 1):
        wo = f'auftraege[{nummer}]'
        if not isinstance(a, dict):
            raise ValueError(f'{wo}: Wörterbuch erwartet')
        _unbekannt(a, AUFTRAG_SCHLUESSEL, wo)
        if nummer == 1:
            if a.get('raum', szenario['raum']) != szenario['raum']:
                raise ValueError(f'{wo}: der erste Auftrag fährt in raum des Szenarios '
                                 f'({szenario["raum"]}), nicht {a.get("raum")!r}')
            if 'erwartet' in a:
                raise ValueError(f'{wo}: der erste Auftrag erwartet, was unter erwartet des '
                                 'Szenarios steht (kein eigenes erwartet)')
        elif 'raum' not in a:
            raise ValueError(f'{wo}: raum fehlt')
        raum = a.get('raum', szenario['raum'])
        if raum not in fahrziele:
            raise ValueError(f'{wo}: Raum {raum!r} hat kein Fahrziel')
        weg = a.get('weg', 'werkzeug')
        if weg not in AUFTRAGSWEGE:
            raise ValueError(f'{wo}: weg {weg!r} nicht in {AUFTRAGSWEGE}')
        warte = a.get('warte_auf', 'nichts')
        if warte not in WARTE_AUF:
            raise ValueError(f'{wo}: warte_auf {warte!r} nicht in {WARTE_AUF}')
        if warte == 'nichts' and ('pause_s' in a or 'frist_s' in a):
            raise ValueError(f'{wo}: warte_auf nichts ohne pause_s und frist_s')
        if warte == 'zeit':
            if 'frist_s' in a:
                raise ValueError(f'{wo}: frist_s nur mit warte_auf bereit')
            _zahl(a.get('pause_s'), f'{wo}.pause_s', groesser=True)
        if warte == 'bereit':
            _zahl(a.get('pause_s', 0.0), f'{wo}.pause_s')
            _zahl(a.get('frist_s'), f'{wo}.frist_s', groesser=True)
        if warte == 'urteil':
            if a.get('urteil') not in WARTE_URTEILE:
                raise ValueError(f'{wo}.urteil: {a.get("urteil")!r} nicht in {WARTE_URTEILE}')
            pause = _zahl(a.get('pause_s', 0.0), f'{wo}.pause_s')
            if pause > URTEIL_PAUSE_MAX_S:
                raise ValueError(f'{wo}.pause_s: höchstens {URTEIL_PAUSE_MAX_S} s nach dem '
                                 'Urteil (danach käme schon die nächste Probe)')
            _zahl(a.get('frist_s'), f'{wo}.frist_s', groesser=True)
            if a.get('weg', 'werkzeug') != 'direkt':
                raise ValueError(f'{wo}: warte_auf urteil nur mit weg direkt (genau zur Zeit '
                                 'senden, ohne Vorprüfung des Werkzeugs)')
        elif 'urteil' in a:
            raise ValueError(f'{wo}.urteil: nur mit warte_auf urteil')
        erwartet = a.get('erwartet') or {}
        if not isinstance(erwartet, dict):
            raise ValueError(f'{wo}.erwartet: Wörterbuch erwartet')
        _unbekannt(erwartet, AUFTRAG_ERWARTET_SCHLUESSEL, f'{wo}.erwartet')
        if ('ziel_xy_m' in erwartet) != ('ziel_gier_rad' in erwartet):
            raise ValueError(f'{wo}.erwartet: ziel_xy_m und ziel_gier_rad nur zusammen')
        if 'abgelehnt_beginnt' in erwartet:
            if set(erwartet) != {'abgelehnt_beginnt'}:
                raise ValueError(f'{wo}.erwartet: abgelehnt_beginnt steht allein (ein '
                                 'abgelehnter Auftrag fährt nicht)')
            if weg != 'direkt':
                raise ValueError(f'{wo}: ein Auftrag, der abgelehnt werden soll, braucht weg '
                                 'direkt (das Werkzeug sendet ihn nicht)')
        if nummer >= 2 and warte != 'bereit' and weg != 'direkt':
            raise ValueError(f'{wo}: ab dem zweiten Auftrag ohne warte_auf bereit nur weg direkt '
                             '(das Werkzeug lehnt ohne bestätigten Standort ab)')
    return auftraege_fuer(szenario)


# ---------------------------------------------------------------------------
#  Ereignisplan mit Bewegungsauslösern (Entwurf 3.9, Commit S3)
# ---------------------------------------------------------------------------
# Je Art die Schlüssel. Ausgeführt seit S3: versetzen (3.3), notaus (Anfrage wie die
# App, Lösen nach loesen_nach_s), abbrechen ({"type":"cancel"} wie die App),
# laserpause, odom_pause, sperre; seit S6 knoten_beenden (ein SIGKILL an genau einen
# Knoten des Kerns). Bewertet werden NOT-AUS und fehlende Eingänge als Ereignis seit S6
# (raumfahrt_messgroessen: notaus_auswerten, halt_ohne_eingang). ``frist_aus`` an einem
# Ausfall: [Knoten, Parameter] des Produkts, dessen Wert (nach „bereit“ zurückgelesen)
# die Frist des Halts am Ausgang des Fahrtors ist (Entwurf 3.11, kein freier Wert).
EREIGNIS_SCHLUESSEL = {
    # seit Simulation Commit 24 auch gerade_getragen (GERADE_TRAGEN_SCHLUESSEL)
    'versetzen': frozenset({'id', 'art', 'nach', 'ort', 'kreisel_sieht_drehung',
                            'gerade_getragen'}),
    'notaus': frozenset({'id', 'art', 'nach', 'loesen_nach_s'}),
    'abbrechen': frozenset({'id', 'art', 'nach'}),
    'laserpause': frozenset({'id', 'art', 'nach', 'dauer_s', 'frist_aus'}),
    'odom_pause': frozenset({'id', 'art', 'nach', 'dauer_s', 'frist_aus'}),
    # seit Wiederfinden Commit 15 statt rechteck auch mensch (MENSCH_SCHLUESSEL); seit Simulation
    # F14 statt rechteck auch hinter (HINTER_SCHLUESSEL: Kasten hinter Amadeus, relativ gesetzt)
    'sperre': frozenset({'id', 'art', 'nach', 'rechteck', 'entfernen_nach_s', 'mensch',
                         'hinter'}),
    'knoten_beenden': frozenset({'id', 'art', 'nach', 'knoten', 'frist_aus'}),
    # seit Simulation F14 (Paket Freikommen, Entwurf Freikommen 3.10): fremder Dauersender
    # gerade rückwärts auf dem Eingang Freikommen des Fahrtors (FREMDSENDER_THEMA), dauer_s lang
    # mit 20 Hz, Tempo v (FREMDSENDER_V_BEREICH); nur mit freikommen=true (raumfahrt_sim prüft)
    'fremdsender': frozenset({'id', 'art', 'nach', 'dauer_s', 'v'}),
    # seit KONZEPT 10.42, nur mit dem Szenarioschlüssel sensorkette (raumfahrt_sim prüft):
    # die Radmessung kommt dauer_s lang nicht am Fahrtor an (der Treiber meldet sich weiter
    # gesund, K-6v); die Motoren schweigen dauer_s lang und Amadeus steht (NOT-AUS am Gerät)
    'radluecke': frozenset({'id', 'art', 'nach', 'dauer_s'}),
    'motoren_stumm': frozenset({'id', 'art', 'nach', 'dauer_s'}),
    # seit KONZEPT 10.42: Der Laser meldet dauer_s lang Punkte im Bereich, den er sonst nicht
    # sieht (hinter dem Mast; punkte [x, y] in m um base_link). Sie bleiben als Marken in der
    # lokalen Kostenkarte stehen, weil dort kein Strahl sie löscht: der vermutete Zustand der
    # zehn Fahrten „Hindernis voraus“ in K-6v, Lauf 3 (nicht belegt).
    'geisterpunkte': frozenset({'id', 'art', 'nach', 'dauer_s', 'punkte'}),
}
GEISTERPUNKTE_MAX = 40
GEISTERPUNKTE_WEIT_M = 1.0
GEISTERPUNKTE_DAUER_MAX_S = 10.0
# Ereignisse der nachgespielten Sensorkette (raumfahrt_sensorkette) und ihre längste Dauer
SENSORKETTE_ARTEN = ('radluecke', 'motoren_stumm')
SENSORKETTE_DAUER_MAX_S = 30.0
# Fremder Sender (seit Simulation F14): fest auf den Eingang Freikommen, nur gerade rückwärts.
# Bereich: −0,05 (Entwurf 3.10, über der Grenze des Fahrtors 0,049) bis knapp unter null.
FREMDSENDER_THEMA = '/cmd_vel_freikommen_raw'
FREMDSENDER_V_BEREICH = (-0.05, -0.001)
FREMDSENDER_DAUER_MAX_S = 60.0
FREMDSENDER_TAKT_S = 0.05
# Kasten hinter Amadeus (seit Simulation F14, Entwurf Freikommen 7.3 „Hindernis hinter Amadeus,
# nach dem Passieren gestellt“): abstand_m hinter der Hinterkante (KOERPER, -0,11 m), tiefe_m
# lang, breite_m breit, quer zur Gier mittig; die Welt kennt nur achsparallele Rechtecke, gesetzt
# wird das umschließende Rechteck des gedrehten Kastens.
HINTER_SCHLUESSEL = frozenset({'abstand_m', 'tiefe_m', 'breite_m'})
HECK_X_M = -0.11
# Arten des Entwurfs, die spätere Commits bauen (bis dahin ein Fehler vor dem Start)
EREIGNIS_SPAETER = {'gaenger': 'S9', 'kiste_hinter': 'S9'}
# knoten_beenden (Entwurf 3.9): nur Knoten des Kerns (raumfahrt_kern.launch.py, je ein
# eigener Prozess mit name=…; ein Test liest sie aus dem Kern) und der Schaltertabellen
# (raumfahrt_sim reicht sie dazu); nie der Start selbst, nie Anlage oder Beobachter (die
# laufen im Prozess der Simulation). Gesucht wird im eigenen PID-Namensraum genau ein
# Prozess mit dem Argument __node:=<Knoten> (so startet launch_ros einen Knoten mit
# Namen: launch_ros/actions/node.py), dessen Elternkette beim Start endet.
KNOTEN_BEENDEN_ERLAUBT = ('amcl', 'localization_guard', 'global_scan_localizer',
                          'planner_server', 'controller_server', 'behavior_server',
                          'bt_navigator', 'velocity_smoother', 'collision_monitor',
                          'cmd_vel_mission_gate', 'safety_monitor', 'mission_manager')
KNOTEN_ARGUMENT = '__node:={}'
ELTERNKETTE_MAX = 64
# Auslöser „nach“: genau eine dieser Formen, dazu wahlweise steht (true: nur bei
# wahrem Stillstand)
NACH_FORMEN = (
    frozenset({'bereit_s'}),
    frozenset({'auftrag', 'gefahren_m'}),
    frozenset({'auftrag', 'gefahren_m', 'mindest_v'}),
    frozenset({'auftrag', 'ende_s'}),
    frozenset({'auftrag', 'in_tuer'}),
    frozenset({'ereignis', 'nach_s'}),
    frozenset({'bewegung', 'seit_s'}),
)
# Bewegungsarten, gemessen in der Welt (nicht an Themen der Pakete), je durchgehend
# für seit_s. Schwellen wie das Messwerkzeug für „steht“ und „dreht“
# (tools/kartierung/raumfahrt_messung.py STEHEN_V, STEHEN_W, DREHEN_W, DREHEN_V; ein Test
# vergleicht): sucht_dreht = /localization/ready false, |w| ab 0,05 rad/s, |v| unter
# 0,02 m/s; rueckwaerts = v höchstens −0,02 m/s; mission_steht = Mission läuft in
# einer Phase des Fahrtors, |v| unter 0,005 m/s und |w| unter 0,01 rad/s.
BEWEGUNGEN = ('sucht_dreht', 'rueckwaerts', 'mission_steht')
STEHEN_V, STEHEN_W = 0.005, 0.01
DREHEN_W, DREHEN_V = 0.05, 0.02


def _nach_pruefen(nach, wo: str, anzahl_auftraege: int, anzahl_tueren: int,
                  fruehere: list) -> dict:
    if not isinstance(nach, dict):
        raise ValueError(f'{wo}: Wörterbuch erwartet')
    form = frozenset(k for k in nach if k != 'steht')
    if form not in NACH_FORMEN:
        raise ValueError(f'{wo}: unbekannte Form {sorted(form)} (bekannt: '
                         + '; '.join(', '.join(sorted(f)) for f in NACH_FORMEN)
                         + '; dazu wahlweise steht)')
    if 'steht' in nach and not isinstance(nach['steht'], bool):
        raise ValueError(f'{wo}.steht: Wahrheitswert erwartet')
    for schluessel in ('bereit_s', 'gefahren_m', 'mindest_v', 'ende_s', 'nach_s', 'seit_s'):
        if schluessel in nach:
            _zahl(nach[schluessel], f'{wo}.{schluessel}')
    if 'auftrag' in nach:
        _ganz(nach['auftrag'], f'{wo}.auftrag', anzahl_auftraege, ab=1)
    if 'in_tuer' in nach:
        if anzahl_tueren < 1:
            raise ValueError(f'{wo}.in_tuer: der Grundriss hat keine Türöffnung')
        _ganz(nach['in_tuer'], f'{wo}.in_tuer', anzahl_tueren - 1)
    if 'ereignis' in nach and nach['ereignis'] not in fruehere:
        raise ValueError(f'{wo}.ereignis: {nach["ereignis"]!r} ist kein früheres Ereignis '
                         f'(früher: {fruehere})')
    if 'bewegung' in nach and nach['bewegung'] not in BEWEGUNGEN:
        raise ValueError(f'{wo}.bewegung: {nach["bewegung"]!r} nicht in {BEWEGUNGEN}')
    return dict(nach)


def _frist_aus(wert, wo: str) -> list:
    if (not isinstance(wert, (list, tuple)) or len(wert) != 2
            or not all(isinstance(x, str) and x for x in wert)):
        raise ValueError(f'{wo}: [Knoten, Parameter] als zwei Texte erwartet')
    return [str(wert[0]), str(wert[1])]


def gerade_getragen_pruefen(eintrag, versatz: dict) -> dict:
    """``gerade_getragen`` eines Versetzens streng prüfen -> {'dauer_s', 'ueber'} (ValueError).

    ``dauer_s`` über 0 bis GERADE_TRAGEN_MAX_S; ``ueber`` eine Liste von Punkten [x, y]
    (auch leer); der Ort ohne Drehung: ``ziel`` (die Gier prüft der Lauf gegen die jetzige)
    oder eine Zelle der Matrix mit Drehung 0. Ort aus der Lagenschau oder benannte Stufe mit
    Drehung: Fehler (seit Simulation Commit 24)."""
    if not isinstance(eintrag, dict):
        raise ValueError('Wörterbuch erwartet')
    _unbekannt(eintrag, GERADE_TRAGEN_SCHLUESSEL, 'gerade_getragen')
    dauer = _zahl(eintrag.get('dauer_s'), 'dauer_s', groesser=True)
    if dauer > GERADE_TRAGEN_MAX_S:
        raise ValueError(f'dauer_s {dauer} über {GERADE_TRAGEN_MAX_S} s')
    ueber = eintrag.get('ueber', [])
    if not isinstance(ueber, list):
        raise ValueError('ueber: Liste von Punkten [x, y] erwartet')
    punkte = []
    for i, p in enumerate(ueber):
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ValueError(f'ueber[{i}]: [x, y] erwartet')
        punkte.append([_zahl(v, f'ueber[{i}]', minimum=-math.inf) for v in p])
    form = versatz.get('form')
    if form == 'matrix':
        if versatz.get('drehung_grad'):
            raise ValueError('nur ohne Drehung (Zelle der Matrix mit drehung_grad 0)')
    elif form != 'ziel':
        raise ValueError(f'nur mit einem Ort als ziel oder einer Zelle der Matrix ohne Drehung, '
                         f'nicht {form!r} (die Drehung stünde erst im Lauf fest)')
    return {'dauer_s': dauer, 'ueber': punkte}


def ereignisse_pruefen(ereignisse, anzahl_auftraege: int = 1, anzahl_tueren: int = 0,
                       zusatz: bool = False, mit_odometrie: bool = False,
                       knoten_erlaubt=None) -> list:
    """``ereignisse`` eines Szenarios streng prüfen -> Liste der Ereignisse (ValueError).

    Jedes Ereignis: ``id`` (eindeutig), ``art`` (EREIGNIS_SCHLUESSEL), ``nach``
    (NACH_FORMEN). ``versetzen`` braucht die getrennte Odometrie
    (``stoerungen.odometrie``: ohne sie wäre /odom die wahre Lage und spränge mit),
    ``nach.steht`` true (nur im Stand) und einen ``ort`` (versatz_konfig);
    ``kreisel_sieht_drehung`` false nur im Zusatz (unphysikalisch).
    ``knoten_beenden`` braucht ``knoten`` aus ``knoten_erlaubt`` (Vorgabe
    KNOTEN_BEENDEN_ERLAUBT); ``frist_aus`` (laserpause, odom_pause, knoten_beenden)
    ist [Knoten, Parameter].
    """
    erlaubt = KNOTEN_BEENDEN_ERLAUBT if knoten_erlaubt is None else tuple(knoten_erlaubt)
    if ereignisse is None:
        return []
    if not isinstance(ereignisse, list):
        raise ValueError('ereignisse: Liste erwartet')
    aus, ids = [], []
    for nummer, e in enumerate(ereignisse, 1):
        wo = f'ereignisse[{nummer}]'
        if not isinstance(e, dict):
            raise ValueError(f'{wo}: Wörterbuch erwartet')
        art = e.get('art')
        if art in EREIGNIS_SPAETER:
            raise ValueError(f'{wo}: Art {art!r} kommt mit dem Commit {EREIGNIS_SPAETER[art]}')
        if art not in EREIGNIS_SCHLUESSEL:
            raise ValueError(f'{wo}: unbekannte Art {art!r} (bekannt: '
                             + ', '.join(sorted(EREIGNIS_SCHLUESSEL)) + ')')
        _unbekannt(e, EREIGNIS_SCHLUESSEL[art], f'{wo} ({art})')
        kennung = e.get('id')
        if (not isinstance(kennung, str) or not kennung or kennung in ids
                or kennung.startswith('#')):
            # „#“ vorn bleibt Rechenfehlern der Auswertung vorbehalten
            # (raumfahrt_sim.S6_FEHLER)
            raise ValueError(f'{wo}: id fehlt, ist kein Text, beginnt mit # oder doppelt '
                             f'({kennung!r})')
        if 'nach' not in e:
            raise ValueError(f'{wo}: nach fehlt')
        eintrag = {'id': kennung, 'art': art,
                   'nach': _nach_pruefen(e['nach'], f'{wo}.nach', anzahl_auftraege,
                                         anzahl_tueren, list(ids))}
        if art == 'versetzen':
            if not mit_odometrie:
                raise ValueError(f'{wo}: versetzen braucht die getrennte Odometrie '
                                 '(stoerungen.odometrie); sonst spränge /odom mit der Lage')
            if eintrag['nach'].get('steht') is not True:
                raise ValueError(f'{wo}: versetzen nur im Stand (nach.steht true)')
            if 'ort' not in e:
                raise ValueError(f'{wo}: ort fehlt')
            try:
                eintrag['versatz'] = versatz_konfig(e['ort'], zusatz=zusatz)
            except ValueError as fehler:
                raise ValueError(f'{wo}.{fehler}') from None
            sieht = e.get('kreisel_sieht_drehung', True)
            if not isinstance(sieht, bool):
                raise ValueError(f'{wo}.kreisel_sieht_drehung: Wahrheitswert erwartet')
            if not sieht and not zusatz:
                raise ValueError(f'{wo}: kreisel_sieht_drehung false nur in einem Zusatz '
                                 '(der Kreisel sähe jede Drehung)')
            eintrag['kreisel_sieht_drehung'] = sieht
            if 'gerade_getragen' in e:
                try:
                    eintrag['gerade_getragen'] = gerade_getragen_pruefen(
                        e['gerade_getragen'], eintrag['versatz'])
                except ValueError as fehler:
                    raise ValueError(f'{wo}.gerade_getragen: {fehler}') from None
        elif art == 'notaus':
            if 'loesen_nach_s' in e:
                eintrag['loesen_nach_s'] = _zahl(e['loesen_nach_s'], f'{wo}.loesen_nach_s',
                                                 groesser=True)
        elif art in ('laserpause', 'odom_pause'):
            eintrag['dauer_s'] = _zahl(e.get('dauer_s'), f'{wo}.dauer_s', groesser=True)
        elif art == 'geisterpunkte':
            eintrag['dauer_s'] = _zahl(e.get('dauer_s'), f'{wo}.dauer_s', groesser=True)
            if eintrag['dauer_s'] > GEISTERPUNKTE_DAUER_MAX_S:
                raise ValueError(f'{wo}.dauer_s: höchstens {GEISTERPUNKTE_DAUER_MAX_S:g} s')
            punkte = e.get('punkte')
            if not isinstance(punkte, list) or not 1 <= len(punkte) <= GEISTERPUNKTE_MAX:
                raise ValueError(f'{wo}.punkte: 1 bis {GEISTERPUNKTE_MAX} Punkte [x, y] erwartet')
            eintrag['punkte'] = []
            for i, p in enumerate(punkte):
                if not isinstance(p, (list, tuple)) or len(p) != 2:
                    raise ValueError(f'{wo}.punkte[{i}]: [x, y] erwartet')
                p = [_zahl(v, f'{wo}.punkte[{i}]', minimum=-math.inf) for v in p]
                if max(abs(v) for v in p) > GEISTERPUNKTE_WEIT_M:
                    raise ValueError(f'{wo}.punkte[{i}]: weiter als {GEISTERPUNKTE_WEIT_M:g} m')
                eintrag['punkte'].append(p)
        elif art in SENSORKETTE_ARTEN:
            eintrag['dauer_s'] = _zahl(e.get('dauer_s'), f'{wo}.dauer_s', groesser=True)
            if eintrag['dauer_s'] > SENSORKETTE_DAUER_MAX_S:
                raise ValueError(f'{wo}.dauer_s: höchstens {SENSORKETTE_DAUER_MAX_S:g} s')
        elif art == 'knoten_beenden':
            if e.get('knoten') not in erlaubt:
                raise ValueError(f'{wo}.knoten: {e.get("knoten")!r} nicht erlaubt (nur Knoten '
                                 'des Kerns und der Schaltertabellen: '
                                 + ', '.join(erlaubt) + ')')
            eintrag['knoten'] = e['knoten']
        elif art == 'fremdsender':
            eintrag['dauer_s'] = _zahl(e.get('dauer_s'), f'{wo}.dauer_s', groesser=True)
            if eintrag['dauer_s'] > FREMDSENDER_DAUER_MAX_S:
                raise ValueError(f'{wo}.dauer_s: höchstens {FREMDSENDER_DAUER_MAX_S} s')
            v = e.get('v')
            if (isinstance(v, bool) or not isinstance(v, (int, float))
                    or not FREMDSENDER_V_BEREICH[0] - 1e-12 <= v <= FREMDSENDER_V_BEREICH[1]):
                raise ValueError(f'{wo}.v: Zahl von {FREMDSENDER_V_BEREICH[0]} bis '
                                 f'{FREMDSENDER_V_BEREICH[1]} (nur gerade rückwärts)')
            eintrag['v'] = float(v)
        elif art == 'sperre' and 'hinter' in e:
            if any(k in e for k in ('rechteck', 'mensch', 'entfernen_nach_s')):
                raise ValueError(f'{wo}: hinter steht allein (ohne rechteck, mensch, '
                                 'entfernen_nach_s)')
            h = e['hinter']
            if not isinstance(h, dict) or set(h) != HINTER_SCHLUESSEL:
                raise ValueError(f'{wo}.hinter: genau die Schlüssel {sorted(HINTER_SCHLUESSEL)}')
            eintrag['hinter'] = {k: _zahl(h[k], f'{wo}.hinter.{k}', groesser=True)
                                 for k in sorted(HINTER_SCHLUESSEL)}
        elif art == 'sperre' and 'mensch' in e:
            # Seit Wiederfinden Commit 15: ein Mensch als Sperre, gesetzt relativ zu Amadeus
            # (mensch_pruefen); rechteck und entfernen_nach_s gehören dann nicht dazu
            if 'rechteck' in e or 'entfernen_nach_s' in e:
                raise ValueError(f'{wo}: mensch statt rechteck (ohne entfernen_nach_s: der '
                                 'Mensch geht von selbst)')
            try:
                eintrag['mensch'] = mensch_pruefen(e['mensch'])
            except ValueError as fehler:
                raise ValueError(f'{wo}.mensch: {fehler}') from None
        elif art == 'sperre':
            # Seit der Nachbesserung in der Kette der Arten (vorher ein elif zu
            # „frist_aus in e“: mit frist_aus an einer Sperre fiele diese Prüfung still weg)
            rechteck = e.get('rechteck')
            if (not isinstance(rechteck, (list, tuple)) or len(rechteck) != 4
                    or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                               for v in rechteck)
                    or not (rechteck[0] < rechteck[1] and rechteck[2] < rechteck[3])):
                raise ValueError(f'{wo}.rechteck: (x0, x1, y0, y1) mit x0 < x1, y0 < y1 erwartet')
            eintrag['rechteck'] = [float(v) for v in rechteck]
            if 'entfernen_nach_s' in e:
                eintrag['entfernen_nach_s'] = _zahl(e['entfernen_nach_s'],
                                                    f'{wo}.entfernen_nach_s', groesser=True)
        if 'frist_aus' in e:
            eintrag['frist_aus'] = _frist_aus(e['frist_aus'], f'{wo}.frist_aus')
        ids.append(kennung)
        aus.append(eintrag)
    return aus


def geisterpunkte_einsetzen(winkel, entfernung, punkte, laser_tf):
    """Scan mit zusätzlichen Punkten (Ereignis geisterpunkte), rein.

    ``winkel``, ``entfernung``: Strahlen im Rahmen des Lasers (gleichmäßig ab 0); ``punkte``:
    [x, y] um base_link; ``laser_tf``: (x, y, z, Gier) base_link -> Laser. Jeder Punkt
    belegt den nächsten Strahl und seine zwei Nachbarn, auch in der Mastmaske.
    """
    aus = np.array(entfernung, dtype=float, copy=True)
    n = len(aus)
    schritt = float(winkel[1]) - float(winkel[0])
    c, s = math.cos(laser_tf[3]), math.sin(laser_tf[3])
    for x, y in punkte:
        dx, dy = float(x) - laser_tf[0], float(y) - laser_tf[1]
        lx, ly = c * dx + s * dy, -s * dx + c * dy
        i = int(round((math.atan2(ly, lx) - float(winkel[0])) % (2 * math.pi) / schritt))
        for k in (i - 1, i, i + 1):
            aus[k % n] = math.hypot(lx, ly)
    return aus


# ---------------------------------------------------------------------------
#  Mensch als Sperre (seit Wiederfinden Commit 15; Teil der Gänger aus Entwurf 3.7)
# ---------------------------------------------------------------------------
# Ein Mensch in Laserhöhe, den der Laser sieht, die Karte nicht und der Kontaktprüfer
# kennt (als Sperre in der Welt). Größen aus Entwurf Simulation 3.7 (allgemeine Körper- und
# Gehmaße, nicht gemessen): Kasten 0,40 × 0,25 m (Hüfte), längs seiner Gehrichtung 0,25 m;
# Gehen in einer Wohnung 1,0 m/s; er bleibt stehen, bevor er dem Gehäuse näher als 0,30 m
# kommt, und geht weiter, sobald frei ist. Formen:
# abstand_m ist der freie Raum zwischen der Front des Gehäuses (KOERPER, 0,31 m vor
# base_link) und der Amadeus zugewandten Seite des Kastens, in Richtung der Gier.
# - quert: kreuzt den Weg abstand_m vor dem Gehäuse (Richtung der Gier beim Auslösen),
#   von seite (links/rechts von Amadeus) zur anderen Seite, je höchstens
#   MENSCH_QUER_HALBBREITE_M neben der Mitte und nur durch freien Raum; danach weg.
# - geht_voraus: geht dauer_s lang abstand_m vor dem Gehäuse her (in Richtung der Gier),
#   mit höchstens 1,0 m/s; steht Amadeus, steht er auch; danach weg (tritt zur Seite).
# Die ganzen Gänger (Bahnen aus dem Szenario, entgegen, kiste_hinter) kommen mit S9.
MENSCH_SCHLUESSEL = frozenset({'form', 'abstand_m', 'seite', 'dauer_s'})
MENSCH_FORMEN = ('quert', 'geht_voraus')
MENSCH_GROESSE_M = (0.40, 0.25)          # quer, längs zur Gehrichtung
MENSCH_TEMPO_M_S = 1.0
MENSCH_ABSTAND_HALT_M = 0.30
MENSCH_QUER_HALBBREITE_M = 1.0
MENSCH_ABSTAND_M = (0.3, 3.0)            # erlaubter Bereich von abstand_m (vor dem Gehäuse)
GEHAEUSE_VORN_M = 0.31                   # Front des Gehäuses vor base_link (KOERPER; Test)
MENSCH_SUCHSCHRITT_M = 0.05


def mensch_pruefen(eintrag) -> dict:
    """``mensch`` einer Sperre streng prüfen -> Wörterbuch (ValueError)."""
    if not isinstance(eintrag, dict):
        raise ValueError('Wörterbuch erwartet')
    _unbekannt(eintrag, MENSCH_SCHLUESSEL, 'mensch')
    form = eintrag.get('form')
    if form not in MENSCH_FORMEN:
        raise ValueError(f'form {form!r} nicht in {MENSCH_FORMEN}')
    abstand = _zahl(eintrag.get('abstand_m'), 'abstand_m', groesser=True)
    if not MENSCH_ABSTAND_M[0] <= abstand <= MENSCH_ABSTAND_M[1]:
        raise ValueError(f'abstand_m {abstand} nicht in {MENSCH_ABSTAND_M}')
    aus = {'form': form, 'abstand_m': abstand}
    if form == 'quert':
        if eintrag.get('seite') not in VERSATZ_DREHSINN:
            raise ValueError(f'seite {eintrag.get("seite")!r} nicht in {VERSATZ_DREHSINN} '
                             '(von dort quert er)')
        if 'dauer_s' in eintrag:
            raise ValueError('dauer_s nur mit geht_voraus (quert geht von Seite zu Seite)')
        aus['seite'] = eintrag['seite']
    else:
        if 'seite' in eintrag:
            raise ValueError('seite nur mit quert')
        aus['dauer_s'] = _zahl(eintrag.get('dauer_s'), 'dauer_s', groesser=True)
    return aus


def mensch_kasten(mitte, richtung, groesse=MENSCH_GROESSE_M) -> tuple:
    """Achsparalleler Kasten (x0, x1, y0, y1) um ``mitte``; die Seite längs zur Gehrichtung
    (``richtung`` in rad) ist die kurze, auf die nächste Achse gerundet."""
    quer, laengs = (float(g) for g in groesse)
    laengs_x = abs(math.cos(float(richtung))) >= abs(math.sin(float(richtung)))
    hx, hy = ((laengs, quer) if laengs_x else (quer, laengs))
    x, y = (float(v) for v in mitte)
    return (x - hx / 2, x + hx / 2, y - hy / 2, y + hy / 2)


class Mensch:
    """Bahn eines Menschen relativ zu Amadeus (rein; die Welt gibt frei() und abstand()).

    ``frei(kasten)``: Kasten (x0, x1, y0, y1) überlappt keine Wand, kein Möbel und keine
    andere Sperre; ``abstand(kasten)``: kleinster Abstand zum Gehäuse von Amadeus.
    ``beginnen`` legt die Bahn beim Auslösen fest (None: geht; sonst ein Grund, dann im
    nächsten Takt wieder versucht); ``schritt`` gibt den Kasten für jetzt oder None, wenn
    der Mensch gegangen ist. Er tritt nie näher als ``halt_m`` an das Gehäuse.
    """

    def __init__(self, form: str, abstand_m: float, seite: str = None, dauer_s: float = None,
                 groesse=MENSCH_GROESSE_M, tempo_m_s: float = MENSCH_TEMPO_M_S,
                 halt_m: float = MENSCH_ABSTAND_HALT_M,
                 halbbreite_m: float = MENSCH_QUER_HALBBREITE_M):
        self.form, self.abstand_m, self.seite, self.dauer_s = form, float(abstand_m), seite, dauer_s
        self.groesse, self.tempo, self.halt_m = groesse, float(tempo_m_s), float(halt_m)
        self.halbbreite = float(halbbreite_m)
        self.t_beginn = self.t_letzt = None
        self.mitte = None
        self.ziel = None                 # quert: Endpunkt der Bahn
        self.richtung = None             # Gehrichtung (rad)
        self.weg_m = 0.0
        self.warten_s = 0.0
        self.min_abstand_m = math.inf
        self.bahn = None

    def _voraus(self, pose, richtung):
        """Mitte des Kastens (Gehrichtung ``richtung``), dessen Amadeus zugewandte Seite
        abstand_m vor der Front des Gehäuses liegt, in Richtung der Gier."""
        x, y, gier = (float(v) for v in pose)
        x0, x1, y0, y1 = mensch_kasten((0.0, 0.0), richtung, self.groesse)
        halb = (x1 - x0) / 2 * abs(math.cos(gier)) + (y1 - y0) / 2 * abs(math.sin(gier))
        d = GEHAEUSE_VORN_M + self.abstand_m + halb
        return (x + d * math.cos(gier), y + d * math.sin(gier)), gier

    def beginnen(self, t: float, pose, frei, abstand):
        gier = float(pose[2])
        quer = gier + math.pi / 2
        mitte, gier = self._voraus(pose, gier if self.form == 'geht_voraus' else quer)
        if self.form == 'geht_voraus':
            kasten = mensch_kasten(mitte, gier, self.groesse)
            if not frei(kasten) or abstand(kasten) < self.halt_m:
                return 'kein freier Platz voraus'
            self.mitte, self.richtung = mitte, gier
        else:
            # Quer zur Gier: n zeigt nach links von Amadeus; seite links heißt: kommt von
            # links und geht nach rechts
            n = (-math.sin(gier), math.cos(gier))
            richtung = math.atan2(n[1], n[0])

            def weit(vz):
                d, gut = 0.0, 0.0
                while d + MENSCH_SUCHSCHRITT_M <= self.halbbreite + 1e-9:
                    d += MENSCH_SUCHSCHRITT_M
                    p = (mitte[0] + vz * d * n[0], mitte[1] + vz * d * n[1])
                    if not frei(mensch_kasten(p, richtung, self.groesse)):
                        break
                    gut = d
                return gut
            if not frei(mensch_kasten(mitte, richtung, self.groesse)):
                return 'Weg in abstand_m voraus nicht frei'
            links, rechts = weit(+1.0), weit(-1.0)
            breite = self.groesse[0]
            if links < breite / 2 + MENSCH_SUCHSCHRITT_M or rechts < breite / 2 + MENSCH_SUCHSCHRITT_M:
                return 'zu wenig Platz zum Queren'
            von = (+links, -rechts) if self.seite == 'links' else (-rechts, +links)
            start = (mitte[0] + von[0] * n[0], mitte[1] + von[0] * n[1])
            ende = (mitte[0] + von[1] * n[0], mitte[1] + von[1] * n[1])
            kasten = mensch_kasten(start, richtung, self.groesse)
            if abstand(kasten) < self.halt_m:
                return 'Beginn der Bahn zu nah an Amadeus'
            self.mitte, self.ziel = start, ende
            self.richtung = math.atan2(ende[1] - start[1], ende[0] - start[0])
            self.bahn = [[round(v, 3) for v in start], [round(v, 3) for v in ende]]
        self.t_beginn = self.t_letzt = float(t)
        self.min_abstand_m = abstand(self.kasten())
        return None

    def kasten(self):
        return None if self.mitte is None else mensch_kasten(self.mitte, self.richtung,
                                                             self.groesse)

    def schritt(self, t: float, pose, frei, abstand):
        """Kasten jetzt (x0, x1, y0, y1) oder None (gegangen)."""
        dt = max(0.0, float(t) - self.t_letzt)
        self.t_letzt = float(t)
        if self.form == 'geht_voraus':
            if float(t) - self.t_beginn >= float(self.dauer_s):
                return None
            ziel, gier = self._voraus(pose, float(pose[2]))
        else:
            ziel = self.ziel
        dx, dy = ziel[0] - self.mitte[0], ziel[1] - self.mitte[1]
        rest = math.hypot(dx, dy)
        if self.form == 'quert' and rest <= 1e-6:
            return None
        weit = min(rest, self.tempo * dt)
        if weit > 1e-9:
            neu = (self.mitte[0] + dx / rest * weit, self.mitte[1] + dy / rest * weit)
            richtung = self.richtung if self.form == 'quert' else float(pose[2])
            kasten = mensch_kasten(neu, richtung, self.groesse)
            if frei(kasten) and abstand(kasten) >= self.halt_m:
                self.mitte = neu
                if self.form == 'geht_voraus':
                    self.richtung = richtung
                self.weg_m += weit
            else:
                self.warten_s += dt
        self.min_abstand_m = min(self.min_abstand_m, abstand(self.kasten()))
        return self.kasten()

    def bericht(self) -> dict:
        return {'form': self.form, 'abstand_m': self.abstand_m, 'seite': self.seite,
                'dauer_s': self.dauer_s, 'bahn': self.bahn,
                'weg_m': round(self.weg_m, 3), 'warten_s': round(self.warten_s, 3),
                'min_abstand_koerper_m': None if not math.isfinite(self.min_abstand_m)
                else round(self.min_abstand_m, 3)}


WARTE_TAKT_S = 0.05


def warten_auf(auftrag: dict, roh: dict, jetzt_s, bereit, tick, uhr=time.monotonic,
               schlafen=time.sleep, takt_s: float = WARTE_TAKT_S, urteil_seit=None) -> bool:
    """Wartebedingung vor dem Senden eines Auftrags (Entwurf 3.9) -> True: senden.

    Rein (Uhr, Schlafen, Takt und /localization/ready von außen), seit der Nachbesserung
    nach Gegenprüfung aus raumfahrt_sim.lauf herausgezogen, damit sie ohne ROS geprüft
    ist. ``nichts``: sofort, ohne Takt. ``zeit``: ``pause_s`` lang alle ``takt_s`` ein
    ``tick()`` (Ereignisplan, lage_verlauf), danach noch einer (ein genau zum Ende
    fälliges Ereignis fällt so vor dem Senden). ``bereit``: erst die Pause, dann bis
    ``bereit()`` True ist, höchstens ``frist_s``. Läuft die Frist ab
    (``frist_bereit_abgelaufen``): mit ``direkt`` trotzdem senden (die Ablehnung des
    Produkts ist das Ergebnis), mit ``werkzeug`` nicht (``nicht_gesendet_frist``; das
    Werkzeug lehnte ab, die Vorbedingung auftraege_gesendet scheitert).

    ``urteil`` (seit Wiederfinden Commit 15): ``urteil_seit(urteil, ab)`` gibt die Zeit
    der ersten Probe der laufenden Lageprüfung mit diesem Urteil nach ``ab`` (Zeit des
    Laufs) oder None. Gewartet wird ab Beginn des Wartens höchstens ``frist_s`` darauf
    (``t_urteil_s``), dann ``pause_s`` ab der Probe, dann gesendet. Kommt das Urteil nicht
    (``frist_urteil_abgelaufen``), wird trotzdem gesendet (nur weg direkt): Die Antwort
    des Produkts ist das Ergebnis; der Lauf prüft dann nicht, was er vorgibt
    (Vorbedingung urteil_vor_senden scheitert).
    """
    roh['t_warte_ab_s'] = round(jetzt_s(), 3)
    if auftrag['warte_auf'] == 'nichts':
        return True
    if auftrag['warte_auf'] == 'urteil':
        ab = jetzt_s()
        ende_frist = uhr() + auftrag['frist_s']
        t_urteil = urteil_seit(auftrag['urteil'], ab) if urteil_seit is not None else None
        while t_urteil is None:
            if uhr() >= ende_frist:
                roh['frist_urteil_abgelaufen'] = True
                tick()
                return True
            schlafen(takt_s)
            tick()
            t_urteil = urteil_seit(auftrag['urteil'], ab) if urteil_seit is not None else None
        roh['t_urteil_s'] = round(float(t_urteil), 3)
        while jetzt_s() < float(t_urteil) + auftrag['pause_s']:
            schlafen(min(takt_s, max(0.001, float(t_urteil) + auftrag['pause_s'] - jetzt_s())))
        return True
    ende_pause = uhr() + auftrag['pause_s']
    while uhr() < ende_pause:
        schlafen(takt_s)
        tick()
    tick()
    if auftrag['warte_auf'] == 'zeit':
        return True
    ende_frist = uhr() + auftrag['frist_s']
    while bereit() is not True:
        if uhr() >= ende_frist:
            roh['frist_bereit_abgelaufen'] = True
            if auftrag['weg'] == 'direkt':
                return True
            roh['nicht_gesendet_frist'] = True
            return False
        schlafen(takt_s)
        tick()
    return True


ABBRECHEN_NACHRICHT = {'type': 'cancel'}


def abbrechen_ausfuehren(senden, thema, ereignisplan, kennung: str, t: float) -> dict:
    """Ereignis ``abbrechen``: genau eine Nachricht {"type": "cancel"} wie die App
    (MapRosbridgeProtocol.swift) auf ``thema``.

    Erst im Plan als ausgeführt vermerkt, dann gesendet: Ein Ereignis, das schon
    ausgeführt ist, wirft dort (ValueError) und sendet nichts; der Plan gibt ein
    ausgeführtes Ereignis nie wieder als fällig zurück. Rein bis auf ``senden``
    (seit der Nachbesserung aus raumfahrt_sim.lauf herausgezogen).
    """
    ereignisplan.ausgefuehrt(kennung, t)
    nachricht = dict(ABBRECHEN_NACHRICHT)
    senden(thema, nachricht)
    return nachricht


def bereit_vor_erstem_auftrag(ereignisse, auftraege, wo: str = 'ereignisse') -> None:
    """Ereignisse mit Auslöser ``bereit_s`` fallen sicher vor den ersten Auftrag (ValueError).

    Der Lauf prüft den Ereignisplan nur, während er wartet (warten_auf) oder ein Auftrag
    läuft. Zwischen „bereit“ und dem ersten Senden liegen Parameterabfrage, Lesung der
    Kette und Bild, verschieden lang. Ohne Warten fiele ein Ereignis mit ``bereit_s``
    also erst nach dem Senden, in oder nach der ersten Mission, und versetzen_vorab
    rechnete von einer falschen Lage (Befund der Gegenprüfung). Deshalb wartet der erste
    Auftrag dann mit ``warte_auf`` 'zeit' oder 'bereit' und ``pause_s`` mindestens so lang
    wie das größte ``bereit_s``: Die Pause beginnt erst nach „bereit“, jedes solche
    Ereignis ist vor ihrem Ende fällig und wird in ihr ausgeführt (ein Versetzen im
    Stand). Wer ein Ereignis in der Fahrt will, nimmt einen Auslöser des Auftrags
    (``gefahren_m``, ``in_tuer``, ``bewegung``).

    Seit Wiederfinden Commit 15 (dritter Teil) auch ``warte_auf`` 'urteil' mit einem Urteil
    außer 'confirmed' und ``frist_s`` mindestens so lang wie das größte ``bereit_s``: Im
    Stand ohne Störung kommt ein solches Urteil erst nach dem Ereignis (es ist seine
    Folge), das Ereignis ist vor dem Ende der Frist fällig und fällt in ihren Takt; gesendet
    wird erst nach dem Urteil.
    """
    zeiten = [e['nach']['bereit_s'] for e in ereignisse or () if 'bereit_s' in e['nach']]
    if not zeiten:
        return
    erster = auftraege[0]
    if erster['warte_auf'] == 'urteil':
        if erster.get('urteil') != 'confirmed' and erster['frist_s'] >= max(zeiten) - 1e-9:
            return
        raise ValueError(f'{wo}: Auslöser bereit_s (bis {max(zeiten):g} s) mit warte_auf urteil '
                         'nur für ein Urteil außer confirmed und mit frist_s ab '
                         f'{max(zeiten):g} s (sonst fiele das Senden vor das Ereignis)')
    if erster['warte_auf'] == 'nichts' or erster['pause_s'] < max(zeiten) - 1e-9:
        raise ValueError(f'{wo}: Auslöser bereit_s (bis {max(zeiten):g} s) nur, wenn der erste '
                         'Auftrag mit warte_auf zeit oder bereit und pause_s ab '
                         f'{max(zeiten):g} s wartet (sonst fiele das Ereignis erst nach dem '
                         'Senden; für die Fahrt: Auslöser des Auftrags)')


class Bewegungsmelder:
    """Wie lange gilt jede Bewegungsart schon durchgehend (BEWEGUNGEN)? Rein, je Probe.

    ``aktualisieren`` mit wahrem (v, w), /localization/ready (None: noch keine
    Nachricht, zählt nicht als false), Zustand und Phase der Mission -> {Art: Sekunden
    seit Beginn der laufenden Strecke oder None}. ``steht``: letzte Probe unter den
    Schwellen für Stillstand.
    """

    def __init__(self, tor_phasen=()):
        self.tor_phasen = tuple(tor_phasen)
        self.seit = {art: None for art in BEWEGUNGEN}
        self.steht = False

    def bedingungen(self, v, w, ready, zustand, phase) -> dict:
        steht = abs(v) < STEHEN_V and abs(w) < STEHEN_W
        return {'sucht_dreht': ready is False and abs(w) >= DREHEN_W and abs(v) < DREHEN_V,
                'rueckwaerts': v <= -DREHEN_V,
                'mission_steht': zustand == 'running' and phase in self.tor_phasen and steht}

    def aktualisieren(self, t, v, w, ready, zustand=None, phase=None) -> dict:
        v, w = float(v), float(w)
        for art, gilt in self.bedingungen(v, w, ready, zustand, phase).items():
            if not gilt:
                self.seit[art] = None
            elif self.seit[art] is None:
                self.seit[art] = float(t)
        self.steht = abs(v) < STEHEN_V and abs(w) < STEHEN_W
        return {art: (None if s is None else float(t) - s) for art, s in self.seit.items()}


class Ereignisplan:
    """Ereignisse eines Laufs: wann fällig, was geschah (rein, ohne ROS; Entwurf 3.9).

    ``faellig(zustand)`` gibt die offenen Ereignisse in der Reihenfolge des Manifests,
    deren Auslöser jetzt gilt. ``zustand``: ``t`` (s seit Laufbeginn), ``t_bereit``,
    ``auftraege`` ({Nummer: {laeuft, gefahren_m, t_ende}}), wahres ``v``, ``steht``,
    ``tuer`` (Nummer der Türöffnung unter base_link oder None) und ``bewegung``
    (Bewegungsmelder). Jedes Ereignis wird höchstens einmal ausgeführt; der Lauf
    meldet ``ausgefuehrt``, ``nicht_ausfuehrbar`` (endgültig, mit Grund) oder
    ``versuch`` (bleibt offen). ``abschliessen`` am Ende: Was dann noch offen ist,
    trat nie ein.
    """

    def __init__(self, ereignisse):
        self.ereignisse = list(ereignisse)
        self.stand = {e['id']: {'id': e['id'], 'art': e['art'], 'status': 'offen', 't_s': None,
                                'grund': None, 'versuche': 0, 'info': {}}
                      for e in self.ereignisse}

    def hat_art(self, art: str) -> bool:
        return any(e['art'] == art for e in self.ereignisse)

    def _zeit(self, kennung):
        s = self.stand.get(kennung) or {}
        return s.get('t_s') if s.get('status') == 'ausgefuehrt' else None

    def ausloeser_gilt(self, nach: dict, zustand: dict) -> bool:
        t = float(zustand['t'])
        auftrag = (zustand.get('auftraege') or {}).get(nach.get('auftrag')) or {}
        if 'bereit_s' in nach:
            t_bereit = zustand.get('t_bereit')
            gilt = t_bereit is not None and t >= t_bereit + nach['bereit_s']
        elif 'gefahren_m' in nach:
            gilt = (bool(auftrag.get('laeuft'))
                    and (auftrag.get('gefahren_m') or 0.0) >= nach['gefahren_m']
                    and float(zustand.get('v', 0.0)) >= nach.get('mindest_v', 0.0))
        elif 'ende_s' in nach:
            gilt = auftrag.get('t_ende') is not None and t >= auftrag['t_ende'] + nach['ende_s']
        elif 'in_tuer' in nach:
            gilt = bool(auftrag.get('laeuft')) and zustand.get('tuer') == nach['in_tuer']
        elif 'ereignis' in nach:
            t_vorher = self._zeit(nach['ereignis'])
            gilt = t_vorher is not None and t >= t_vorher + nach['nach_s']
        else:
            seit = (zustand.get('bewegung') or {}).get(nach['bewegung'])
            gilt = seit is not None and seit >= nach['seit_s']
        return gilt and (not nach.get('steht') or bool(zustand.get('steht')))

    def faellig(self, zustand: dict) -> list:
        return [e for e in self.ereignisse if self.stand[e['id']]['status'] == 'offen'
                and self.ausloeser_gilt(e['nach'], zustand)]

    def ausgefuehrt(self, kennung: str, t_s: float, **info) -> None:
        s = self.stand[kennung]
        if s['status'] != 'offen':
            raise ValueError(f'Ereignis {kennung}: schon {s["status"]}')
        s.update(status='ausgefuehrt', t_s=round(float(t_s), 3))
        s['info'].update(info)

    def nicht_ausfuehrbar(self, kennung: str, t_s: float, grund: str) -> None:
        s = self.stand[kennung]
        if s['status'] != 'offen':
            raise ValueError(f'Ereignis {kennung}: schon {s["status"]}')
        s.update(status='nicht_ausfuehrbar', t_s=round(float(t_s), 3), grund=str(grund))

    def versuch(self, kennung: str, grund: str) -> None:
        """Jetzt nicht ausführbar, bleibt offen (etwa: Sperre läge auf Amadeus)."""
        s = self.stand[kennung]
        s['versuche'] += 1
        s['grund'] = str(grund)

    def ergaenzen(self, kennung: str, **info) -> None:
        self.stand[kennung]['info'].update(info)

    def offen(self) -> list:
        return [k for k, s in self.stand.items() if s['status'] == 'offen']

    def koennen_noch(self, auftraege: dict) -> list:
        """Offene Ereignisse, die nach dem letzten Auftrag noch eintreten können.

        ``auftraege``: {Nummer: {t_ende, ...}} wie in ``faellig``; es läuft keiner
        mehr. Zeit (bereit_s) und Bewegung können noch eintreten; Weg und Tür eines
        Auftrags nicht mehr; ende_s nur, wenn der Auftrag ein Ende hatte; ein
        Folgeereignis nur, wenn sein Vorgänger ausgeführt ist oder noch eintreten kann.
        """
        moeglich = []
        for e in self.ereignisse:
            if self.stand[e['id']]['status'] != 'offen':
                continue
            nach = e['nach']
            if 'gefahren_m' in nach or 'in_tuer' in nach:
                continue
            if 'ende_s' in nach and ((auftraege or {}).get(nach['auftrag']) or {}).get(
                    't_ende') is None:
                continue
            if 'ereignis' in nach and not (self._zeit(nach['ereignis']) is not None
                                           or nach['ereignis'] in moeglich):
                continue
            moeglich.append(e['id'])
        return moeglich

    def letzte_ausfuehrung(self):
        zeiten = [s['t_s'] for s in self.stand.values() if s['status'] == 'ausgefuehrt']
        return max(zeiten) if zeiten else None

    def abschliessen(self, t_s: float) -> None:
        for s in self.stand.values():
            if s['status'] == 'offen':
                grund = 'Auslöser trat bis zum Ende nicht ein'
                if s['versuche']:
                    grund += f' ({s["versuche"]} Versuche: {s["grund"]})'
                s.update(status='nicht_ausfuehrbar', t_s=round(float(t_s), 3), grund=grund)

    def alle_ausgefuehrt(self) -> bool:
        return all(s['status'] == 'ausgefuehrt' for s in self.stand.values())

    def bericht(self) -> list:
        return [dict(self.stand[e['id']], ausgefuehrt=self.stand[e['id']]['status']
                     == 'ausgefuehrt', nach=dict(e['nach'])) for e in self.ereignisse]


# ---------------------------------------------------------------------------
#  Knoten beenden (Entwurf 3.9, Commit S6)
# ---------------------------------------------------------------------------

def proc_lesen(pid: int, proc: Path = Path('/proc')):
    """(Argumente, Elternprozess) eines Prozesses aus /proc, sonst None (beendet, unlesbar)."""
    try:
        roh = (Path(proc) / str(pid) / 'cmdline').read_bytes()
        stat = (Path(proc) / str(pid) / 'stat').read_text()
    except OSError:
        return None
    argumente = [a.decode(errors='replace') for a in roh.split(b'\0') if a]
    try:
        eltern = int(stat.rsplit(')', 1)[1].split()[1])
    except (IndexError, ValueError):
        return None
    return argumente, eltern


def _stammt_von(pid: int, start_pid: int, proc: Path) -> bool:
    """Endet die Elternkette von ``pid`` beim Start (ohne den Start selbst)?"""
    aktuell, schritte = pid, 0
    while schritte < ELTERNKETTE_MAX:
        gelesen = proc_lesen(aktuell, proc)
        if gelesen is None:
            return False
        eltern = gelesen[1]
        if eltern == start_pid:
            return True
        if eltern <= 1:
            return False
        aktuell, schritte = eltern, schritte + 1
    return False


def knoten_prozess_finden(knoten: str, start_pid: int, proc: Path = Path('/proc'),
                          eigene_pid: int = None) -> tuple:
    """Genau ein Prozess des Knotens im eigenen PID-Namensraum -> (PID | None, Grund, Treffer).

    Treffer: ein Argument ist genau ``__node:=<knoten>`` und die Elternkette endet beim
    Start. Nie der Start selbst, nie dieser Prozess. Null oder mehr als ein Treffer:
    keine PID (es wird nichts gesendet).
    """
    eigene_pid = os.getpid() if eigene_pid is None else eigene_pid
    argument = KNOTEN_ARGUMENT.format(knoten)
    treffer = []
    for eintrag in sorted(Path(proc).iterdir(), key=lambda p: p.name):
        if not eintrag.name.isdigit():
            continue
        pid = int(eintrag.name)
        if pid in (start_pid, eigene_pid):
            continue
        gelesen = proc_lesen(pid, proc)
        if gelesen is None or argument not in gelesen[0]:
            continue
        if _stammt_von(pid, start_pid, proc):
            treffer.append(pid)
    if not treffer:
        return None, f'kein Prozess mit {argument} unter dem Start (PID {start_pid})', treffer
    if len(treffer) > 1:
        return None, (f'{len(treffer)} Prozesse mit {argument} ('
                      + ', '.join(str(t) for t in treffer) + '); nichts gesendet'), treffer
    return treffer[0], None, treffer


def knoten_beenden(knoten: str, start_pid: int, erlaubt=KNOTEN_BEENDEN_ERLAUBT,
                   im_namensraum: bool = False, proc: Path = Path('/proc'), senden=os.kill,
                   eigene_pid: int = None) -> dict:
    """Genau ein SIGKILL an genau eine geprüfte PID (Entwurf 3.9), nie an eine Gruppe.

    Nur im eigenen PID-Namensraum der Simulation (``im_namensraum``: raumfahrt_sim läuft
    dort als PID 1), nur für erlaubte Knoten, nur bei genau einem Treffer; vor dem Signal
    wird die Kommandozeile der PID noch einmal gelesen. -> {'gesendet', 'knoten', 'pid',
    'signal', 'grund'}
    """
    aus = {'gesendet': False, 'knoten': knoten, 'pid': None, 'signal': 'SIGKILL', 'grund': None}
    if knoten not in erlaubt:
        aus['grund'] = f'Knoten {knoten!r} nicht erlaubt'
        return aus
    if not im_namensraum:
        aus['grund'] = 'nicht im eigenen PID-Namensraum der Simulation; kein Signal'
        return aus
    pid, grund, _ = knoten_prozess_finden(knoten, start_pid, proc, eigene_pid)
    if pid is None:
        aus['grund'] = grund
        return aus
    gelesen = proc_lesen(pid, proc)
    if gelesen is None or KNOTEN_ARGUMENT.format(knoten) not in gelesen[0]:
        aus['grund'] = f'PID {pid} gehört nicht mehr zum Knoten; kein Signal'
        return aus
    senden(pid, signal.SIGKILL)                     # genau ein Signal an genau diese PID
    aus.update(gesendet=True, pid=pid)
    return aus


def hinter_rechteck(pose, hinter: dict) -> tuple:
    """Kasten hinter Amadeus (Ereignis sperre mit ``hinter``) -> (x0, x1, y0, y1) der Welt.

    Im Körperrahmen von ``pose`` (x, y, Gier): x von HECK_X_M − abstand_m − tiefe_m bis
    HECK_X_M − abstand_m, y ± breite_m / 2; achsparallel umschlossen (die Welt kennt nur solche
    Rechtecke). Bei Gier 0, ±90°, 180° genau der Kasten, sonst etwas größer."""
    x, y, gier = (float(v) for v in pose[:3])
    x1 = HECK_X_M - hinter['abstand_m']
    x0 = x1 - hinter['tiefe_m']
    b = hinter['breite_m'] / 2.0
    c, s = math.cos(gier), math.sin(gier)
    ecken = [(x + c * a - s * q, y + s * a + c * q) for a in (x0, x1) for q in (-b, b)]
    xs, ys = [round(e[0], 6) for e in ecken], [round(e[1], 6) for e in ecken]
    return (min(xs), max(xs), min(ys), max(ys))

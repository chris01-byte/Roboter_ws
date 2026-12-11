"""Schaltbare Störungen der Raumfahrt-Simulation (reine Teile, ohne ROS).

Entwurf „Simulation der Raumfahrt anpassen“, Abschnitt 3. Jede Störung hat
die Vorgabe aus: Ohne Eintrag im Manifest entsteht kein Objekt, und die
Simulation rechnet genau wie vorher (test_aus_unveraendert_befehlsprofil).

Bisher (Commit S2): Odometrie getrennt von der wahren Lage (Abschnitt 3.1).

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
STOERUNGEN_SCHLUESSEL = frozenset({'odometrie'})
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


def wahre_lage_odom(welt) -> tuple:
    """Wahre Lage im Rahmen odom, wenn die Odometrie fehlerfrei wäre (Rahmen des Starts)."""
    lokal = welt.local([welt.pose[:2]])[0]
    return float(lokal[0]), float(lokal[1]), float(welt.pose[2] - welt.start[2])


def odom_abweichung(welt) -> tuple:
    """(Abstand m, Gier rad) zwischen veröffentlichter Odometrie und wahrer Lage."""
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

#!/usr/bin/env python3
r"""Messung der Raumfahrt: warum Amadeus neu plant und sich dreht (K-6f).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Stufe K-6, Abschnitt 2.16). In K-6e drehte sich Amadeus mit dem Laser in der
Planung etwa 80 % der Zeit auf der Stelle und plante 12- bis 24-mal neu; die
Simulation zeigte das nicht. Dieses Werkzeug misst, statt zu raten.

Zwei Teile, beide ohne Publisher, ohne Dienst- und Action-Aufruf; sie können
Amadeus nicht bewegen:

``aufzeichnen``
    ist ein eigener, nur lesender ROS-Knoten ``raumfahrt_messung_aufzeichnung``
    (rclpy, rosbag2_py als Schreiber, SQLite, Profil „resilient“; kein
    ``ros2 bag``). Er abonniert nur THEMEN (seit K-6i auch die Fahrbefehle
    der Kette und den Zustand von base_hardware, „best effort“; keine
    Action-Themen), sendet nichts und endet selbst, wenn die Höchstdauer um
    ist oder der beobachtete Start (``--solange-pid``) nicht mehr läuft.
    Danach eine Zusammenfassung ``<ausgabe>-aufzeichnung.json``.
    Die Aufzeichnung enthält Karte, Kostenkarte, Scans und Lage: Sie bleibt am
    Jetson (wie jede ROS-Aufzeichnung, AGENTS.md Regel 5) und gehört nie ins
    Repository, in den Chat oder in einen Bericht.

``auswerten``
    liest die fertige Aufzeichnung (nie während der Aufnahme: SQLite-Sperre,
    tools/kartierung/README.md) und gibt **nur Zahlen** aus: Fahrten, Drehen,
    neue Wege und warum der alte ungültig wurde, Sprünge der Lokalisierung,
    wie gut der Laser zur Karte passt (im Stand, beim Drehen, beim Fahren),
    den Zeitversatz zwischen Laser und Lage, die Drehskala der Odometrie,
    die Befehlskette (Auswertung 3, K-6i: was der Regler befiehlt, was davon
    an den Rädern ankommt und welches Glied zuerst in die falsche Richtung
    dreht), Warnungen. Seit Auswertung 4 (nach K-6j) außerdem: Abstand der
    Laserpunkte zur gepolsterten Kontur (wie Amadeus an einer Engstelle
    stand), die Wandtrefferquote über die Zeit (ab wann der Laser nicht mehr
    zur Karte passt), Bewegung ohne Befehl zwischen den Fahrten, die Zeilen
    des Wächters und zu jedem „kein Weg“ des Planers, ob die Kostenkarte
    wirklich zu war. Keine Koordinaten,
    keine Bilder; Richtungen nur relativ zu Amadeus.

Aufrufe (am Jetson, Humble; hier in der Cloud unter Jazzy getestet)::

    python3 tools/kartierung/raumfahrt_messung.py aufzeichnen \\
        --ausgabe DIR/aufzeichnung --hoechstens 3000 --solange-pid PID
    python3 tools/kartierung/raumfahrt_messung.py auswerten DIR/aufzeichnung

Was ein ungültiger Weg ist, folgt Nav2 Humble (planner_server isPathValid):
Ab der Wegstelle, die Amadeus am nächsten liegt, darf keine Zelle der
globalen Kostenkarte „tödlich“ (254, im Bild 100) oder „in der Kontur“
(253, im Bild 99) sein. Jede solche Prüfung, die scheitert, löst im Baum der
Raumfahrt (navigate_to_pose_raumfahrt.xml) eine neue Planung aus.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import signal
import sys
import time

import numpy as np

# --- feste Größen (aus den Profilen der Raumfahrt) -------------------------

# Ohne Action-Themen (…/_action/status): Ein Abonnent dort wäre für
# raumfahrt_pruefen.py ein fremder Kunde von /navigate_to_pose (mit Antrieb
# NICHT BEREIT). Seit K-6i mit der Fahrbefehlskette und dem Zustand von
# base_hardware: Als Empfänger von /cmd_vel* zählt dieser Knoten in
# raumfahrt_pruefen.py und raumauftrag.py als mitlesend (BEOBACHTER), nicht
# als zweiter Empfänger. Alle neuen Abos „best effort“: Sie können einen
# Sender nie bremsen.
KETTE = ('/cmd_vel_nav_raw', '/cmd_vel_nav', '/cmd_vel_smoothed', '/cmd_vel')
KETTE_NAMEN = {'/cmd_vel_nav_raw': 'Regler', '/cmd_vel_nav': 'Fahrtor',
               '/cmd_vel_smoothed': 'Glätter', '/cmd_vel': 'Kollisionsmonitor'}
BASIS_ZUSTAND = '/base_hardware/state_json'
TYPEN = {
    '/tf': 'tf2_msgs/msg/TFMessage', '/tf_static': 'tf2_msgs/msg/TFMessage',
    '/map': 'nav_msgs/msg/OccupancyGrid', '/global_costmap/costmap': 'nav_msgs/msg/OccupancyGrid',
    '/plan': 'nav_msgs/msg/Path', '/behavior_tree_log': 'nav2_msgs/msg/BehaviorTreeLog',
    '/scan_normiert': 'sensor_msgs/msg/LaserScan', '/odom': 'nav_msgs/msg/Odometry',
    '/amcl_pose': 'geometry_msgs/msg/PoseWithCovarianceStamped',
    '/lookahead_point': 'geometry_msgs/msg/PointStamped', '/rosout': 'rcl_interfaces/msg/Log',
    **{thema: 'geometry_msgs/msg/Twist' for thema in KETTE},
    BASIS_ZUSTAND: 'std_msgs/msg/String'}
THEMEN = tuple(TYPEN)
# Ohne Fahrt sendet niemand auf diesen Themen (Zwischenstand „Nach 10 s“).
ERST_BEI_FAHRT = ('/plan', '/behavior_tree_log', '/lookahead_point', '/cmd_vel_nav_raw',
                  '/cmd_vel')
# (verlässlich, dauerhaft, Tiefe); dauerhaft für Themen, die selten kommen
QOS = {'/tf': (True, False, 200), '/tf_static': (True, True, 100), '/map': (True, True, 1),
       '/global_costmap/costmap': (True, True, 2), '/plan': (True, False, 10),
       '/behavior_tree_log': (True, False, 100), '/scan_normiert': (False, False, 20),
       '/odom': (False, False, 50), '/amcl_pose': (True, True, 10),
       '/lookahead_point': (False, False, 20), '/rosout': (True, False, 1000),
       **{thema: (False, False, 50) for thema in KETTE}, BASIS_ZUSTAND: (False, False, 200)}
KNOTEN_NAME = 'raumfahrt_messung_aufzeichnung'   # raumfahrt_pruefen.BEOBACHTER
KARTE = 'map'
BASIS = 'base_link'
KONTUR_M = 0.28            # global_costmap robot_radius (nav2_params_real.yaml)
VORAUS_M = 0.4             # RPP lookahead_dist
DREH_SCHWELLE_RAD = 0.35   # RPP rotate_to_heading_min_angle
LASER_REICHWEITE_M = 2.5   # lidar_layer obstacle_max_range (nav2_raumfahrt.yaml)
KOSTEN_SPERRE = (99, 100)  # OccupancyGrid-Bild der Kostenkarte: 253 -> 99, 254 -> 100
KOSTEN_TOEDLICH = 100
KARTE_BELEGT = 65          # /map: belegt ab diesem Wert (map_server trinary: 100)
WAND_NAH_M = 0.06          # Lasermarke gilt als „an der Karte“ (zwei Zellen à 3 cm)
NEU_AB_M = 0.10            # Laserpunkt gilt als neu, wenn die Karte weiter weg ist
WAND_TREFFER_BIS_M = 0.15  # für die Passung: nur Punkte, die eine bekannte Wand treffen
AM_ROBOTER_M = 0.45        # Marke „am Roboter“ (Kontur 0,28 m, Ecken 0,39 m)
NAH_M = 1.0
BILD_HOECHSTENS_S = 1.5    # Kostenkartenbild höchstens so weit vom Ereignis
BESTAND_FENSTER_S = 2.0    # Scans vor dem Ereignis für „dauerhaft/flüchtig“
BESTAND_RADIUS_M = 0.05
VERSATZ_S = tuple(round(-0.30 + 0.02 * i, 2) for i in range(31))
STEHEN_V, STEHEN_W = 0.005, 0.01
DREHEN_W, DREHEN_V = 0.05, 0.02
SPRUNG_M, SPRUNG_RAD = 0.02, math.radians(1.0)
TF_SPIEL_S = 0.2           # so weit darf eine Lage über die letzte TF hinaus gelten
VERSATZ_DEUTLICH_M = 0.003  # Zeitversatz gilt als deutlich ab 3 mm und 15 % besserer Passung
VERSATZ_DREHEN_W = 0.1     # für den Zeitversatz nur Scans bei deutlichem Drehen (rad/s)


# --- kleine Rechenhilfen ----------------------------------------------------

def gier_aus(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def winkel_norm(a):
    return (np.asarray(a) + math.pi) % (2.0 * math.pi) - math.pi


def zeit_s(stamp) -> float:
    return stamp.sec + stamp.nanosec * 1e-9


def komma(wert, stellen: int = 2) -> str:
    if wert is None or (isinstance(wert, float) and not math.isfinite(wert)):
        return '–'
    return f'{wert:.{stellen}f}'.replace('.', ',')


def prozent(teil, ganz) -> str:
    return '–' if not ganz else f'{100.0 * teil / ganz:.0f} %'


def ohne_zahlen(text: str) -> str:
    """Logtext ohne Zahlen (Koordinaten!) und ohne Heimatpfad."""
    text = text.replace(os.path.expanduser('~'), '~')
    text = re.sub(r'-?\d+(?:[.,]\d+)?(?:e-?\d+)?', '#', text)
    return re.sub(r'\s+', ' ', text).strip()[:140]


# --- TF in der Ebene ----------------------------------------------------------

class TfBaum:
    """Rahmenbaum nur in der Ebene (x, y, Gier), wie tf2 nach Zeitstempel.

    Dynamische Kanten werden linear zwischen ihren Zeitstempeln
    interpoliert (Gier über den kürzeren Weg). Außerhalb ihrer Zeitspanne
    gilt eine Kante höchstens TF_SPIEL_S weit (sonst nan) – AMCL stempelt
    map->odom mit transform_tolerance in die Zukunft, das ist abgedeckt.
    """

    def __init__(self):
        self.eltern = {}
        self.statisch = {}
        self._roh = {}
        self.dynamisch = {}

    def statisch_setzen(self, eltern: str, kind: str, x, y, gier):
        self.eltern[kind] = eltern
        self.statisch[kind] = (float(x), float(y), float(gier))

    def dynamisch_dazu(self, eltern: str, kind: str, t, x, y, gier):
        self.eltern.setdefault(kind, eltern)
        self._roh.setdefault(kind, []).append((float(t), float(x), float(y), float(gier)))

    def fertig(self):
        for kind, reihe in self._roh.items():
            reihe.sort()
            a = np.array(reihe, dtype=float)
            # doppelte Zeitstempel: der letzte gilt
            _, idx = np.unique(a[:, 0][::-1], return_index=True)
            a = a[::-1][idx]
            self.dynamisch[kind] = tuple(np.ascontiguousarray(c) for c in
                                         (a[:, 0], a[:, 1], a[:, 2], np.unwrap(a[:, 3])))
        self._roh = {}
        return self

    def _kante(self, kind: str, zeiten: np.ndarray):
        if kind in self.statisch:
            x, y, g = self.statisch[kind]
            n = len(zeiten)
            return np.full(n, x), np.full(n, y), np.full(n, g)
        t, x, y, g = self.dynamisch[kind]
        xs = np.interp(zeiten, t, x)
        ys = np.interp(zeiten, t, y)
        gs = np.interp(zeiten, t, g)
        aus = (zeiten < t[0] - TF_SPIEL_S) | (zeiten > t[-1] + TF_SPIEL_S)
        xs[aus] = np.nan
        return xs, ys, gs

    def kette(self, ziel: str, quelle: str):
        kette, f = [], quelle
        for _ in range(32):
            if f == ziel:
                return kette
            if f not in self.eltern:
                return None
            kette.append(f)
            f = self.eltern[f]
        return None

    def lage(self, ziel: str, quelle: str, zeiten) -> np.ndarray:
        """(n, 3) Lage von ``quelle`` in ``ziel`` zu den Zeiten; nan, wo unbekannt."""
        zeiten = np.atleast_1d(np.asarray(zeiten, dtype=float))
        n = len(zeiten)
        kette = self.kette(ziel, quelle)
        if kette is None:
            return np.full((n, 3), np.nan)
        x, y, g = np.zeros(n), np.zeros(n), np.zeros(n)
        for kind in kette:            # von der Quelle aufwärts: T_ziel = T_e * T
            ex, ey, eg = self._kante(kind, zeiten)
            c, s = np.cos(eg), np.sin(eg)
            x, y, g = ex + c * x - s * y, ey + s * x + c * y, eg + g
        return np.stack([x, y, winkel_norm(g)], axis=1)


# --- Karten ------------------------------------------------------------------

class Gitter:
    """OccupancyGrid als Feld (ohne Drehung des Ursprungs, wie Nav2)."""

    def __init__(self, breite, hoehe, aufloesung, ox, oy, daten):
        self.breite, self.hoehe = int(breite), int(hoehe)
        self.aufloesung = float(aufloesung)
        self.ox, self.oy = float(ox), float(oy)
        self.feld = np.asarray(daten, dtype=np.int16).reshape(self.hoehe, self.breite)

    @classmethod
    def aus_nachricht(cls, m):
        o = m.info.origin.position
        return cls(m.info.width, m.info.height, m.info.resolution, o.x, o.y, m.data)

    def zellen(self, xy):
        xy = np.atleast_2d(np.asarray(xy, dtype=float))
        mx = np.floor((xy[:, 0] - self.ox) / self.aufloesung).astype(int)
        my = np.floor((xy[:, 1] - self.oy) / self.aufloesung).astype(int)
        drin = (mx >= 0) & (my >= 0) & (mx < self.breite) & (my < self.hoehe)
        return mx, my, drin

    def wert(self, xy, ausserhalb=-1):
        mx, my, drin = self.zellen(xy)
        aus = np.full(len(mx), ausserhalb, dtype=np.int16)
        aus[drin] = self.feld[my[drin], mx[drin]]
        return aus

    def mitte(self, mx, my):
        return np.stack([self.ox + (np.asarray(mx) + 0.5) * self.aufloesung,
                         self.oy + (np.asarray(my) + 0.5) * self.aufloesung], axis=1)


def abstandsfeld(belegt: np.ndarray, aufloesung: float, bis_m: float = 1.0) -> np.ndarray:
    """Abstand jeder Zelle zur nächsten belegten Zelle in m (höchstens bis_m)."""
    if not belegt.any():
        return np.full(belegt.shape, bis_m)
    try:
        from scipy.ndimage import distance_transform_edt
        return np.minimum(distance_transform_edt(~belegt) * aufloesung, bis_m)
    except ImportError:
        pass
    r = int(math.ceil(bis_m / aufloesung))
    feld = np.full(belegt.shape, bis_m)
    hoehe, breite = belegt.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            d = math.hypot(dx, dy) * aufloesung
            if d >= bis_m:
                continue
            quelle = belegt[max(0, -dy):hoehe - max(0, dy), max(0, -dx):breite - max(0, dx)]
            ziel = feld[max(0, dy):hoehe - max(0, -dy), max(0, dx):breite - max(0, -dx)]
            np.minimum(ziel, np.where(quelle, d, bis_m), out=ziel)
    return feld


class KartenAbstand:
    """Abstände zur gespeicherten Karte (/map).

    ``abstand``: Zelle zur nächsten belegten Zelle (Raster der Karte, 3 cm).
    ``kante``: Punkt zur nächsten Grenze zwischen frei und nicht frei auf
    einem feineren Raster (etwa 1 cm), damit die Passung des Lasers auch
    Verschiebungen unter einer Kartenzelle zeigt. Ohne scipy bleibt die
    Kante beim groben Raster (``fein`` ist dann False).
    """

    def __init__(self, karte: Gitter, fein_m: float = 0.01):
        self.karte = karte
        belegt = karte.feld >= KARTE_BELEGT
        self.feld = abstandsfeld(belegt, karte.aufloesung)
        self.fein = False
        frei = (karte.feld >= 0) & ~belegt
        bekannt = np.argwhere(karte.feld >= 0)
        if len(bekannt) == 0:
            self._kante = None
            return
        rand = 10
        (y0, x0), (y1, x1) = bekannt.min(0), bekannt.max(0)
        self._y0, self._x0 = max(0, y0 - rand), max(0, x0 - rand)
        y1, x1 = min(karte.hoehe, y1 + rand + 1), min(karte.breite, x1 + rand + 1)
        frei = frei[self._y0:y1, self._x0:x1]
        try:
            from scipy.ndimage import distance_transform_edt
            self._f = max(1, int(round(karte.aufloesung / fein_m)))
            fein = np.kron(frei, np.ones((self._f, self._f), dtype=bool))
            schritt = karte.aufloesung / self._f
            self._kante = ((distance_transform_edt(fein) + distance_transform_edt(~fein))
                           * schritt).astype(np.float32)
            self.fein = True
        except ImportError:
            self._f = 1
            self._kante = (abstandsfeld(~frei, karte.aufloesung, 0.5)
                           + abstandsfeld(frei, karte.aufloesung, 0.5)).astype(np.float32)

    def abstand(self, xy) -> np.ndarray:
        mx, my, drin = self.karte.zellen(xy)
        aus = np.full(len(mx), np.nan)
        aus[drin] = self.feld[my[drin], mx[drin]]
        return aus

    def kante(self, xy) -> np.ndarray:
        xy = np.atleast_2d(np.asarray(xy, dtype=float))
        aus = np.full(len(xy), np.nan)
        if self._kante is None:
            return aus
        g = self.karte
        schritt = g.aufloesung / self._f
        fx = np.floor((xy[:, 0] - g.ox) / schritt).astype(int) - self._x0 * self._f
        fy = np.floor((xy[:, 1] - g.oy) / schritt).astype(int) - self._y0 * self._f
        h, b = self._kante.shape
        drin = (fx >= 0) & (fy >= 0) & (fx < b) & (fy < h)
        aus[drin] = self._kante[fy[drin], fx[drin]]
        return aus


# --- Verhaltensbaum ---------------------------------------------------------

def fahrten_aus_baum(ereignisse):
    """Fahrten aus dem Baumlog: Wurzel „Raumfahrt“ läuft -> endet.

    ``ereignisse``: Liste (t, knoten, vorher, nachher) nach Zeit.
    Rückgabe: Liste dict(start, ende, ausgang).
    """
    fahrten, offen = [], None
    for t, knoten, vorher, nachher in ereignisse:
        if knoten != 'Raumfahrt':
            continue
        if nachher == 'RUNNING' and offen is None:
            offen = t
        elif vorher == 'RUNNING' and nachher != 'RUNNING' and offen is not None:
            fahrten.append({'start': offen, 'ende': t, 'ausgang': nachher})
            offen = None
    if offen is not None:
        fahrten.append({'start': offen, 'ende': None, 'ausgang': 'läuft'})
    return fahrten


def fahrten_aus_bewegung(zeiten, luecke_s: float = 5.0):
    """Ersatz ohne Baumlog: Abschnitte, in denen sich Amadeus bewegt."""
    fahrten = []
    for z in np.asarray(zeiten, dtype=float):
        if fahrten and z - fahrten[-1]['ende'] <= luecke_s:
            fahrten[-1]['ende'] = float(z)
        else:
            fahrten.append({'start': float(z), 'ende': float(z),
                            'ausgang': 'unbekannt (ohne Baumlog)'})
    return fahrten


def baum_ereignisse_ordnen(ereignisse):
    """Zählt die Ereignisse des Baums und ordnet jedes Scheitern von IsPathValid.

    Es gibt zwei IsPathValid ohne eigenen Namen: im Neuplanen
    (ReactiveSequence, danach ComputePathToPose) und vor dem Warten
    (NurWennWegVersperrt, danach WegVersperrtWarten). Welches gemeint war,
    zeigt der nächste der beiden Knoten, der anläuft.

    Nach „kein Weg“ (ComputePathToPose FAILURE, on_aborted) und nach einer
    abgebrochenen Planung (RUNNING -> IDLE, halt) setzt Nav2 Humble den Weg
    leer; ein Scheitern von IsPathValid danach liegt am leeren Weg, nicht an
    der Kostenkarte (``neuplanen_leer``).
    """
    neuplanen, warten_pruefung, leer = [], [], []
    weg_leer = False
    zaehler = {'neuer_weg_angefragt': 0, 'weg_gefunden': 0, 'kein_weg': 0,
               'fahren_gescheitert': 0, 'warten': 0, 'ziel_geaendert': 0,
               'laserebene_geleert': 0}
    offen = []
    for t, knoten, vorher, nachher in ereignisse:
        if knoten == 'IsPathValid' and nachher == 'FAILURE':
            offen.append(t)
            if weg_leer:
                leer.append(t)
        elif knoten == 'ComputePathToPose':
            if nachher == 'RUNNING' and vorher == 'IDLE':
                zaehler['neuer_weg_angefragt'] += 1
                neuplanen.extend(offen)
                offen = []
            elif nachher == 'SUCCESS':
                zaehler['weg_gefunden'] += 1
                weg_leer = False
            elif nachher == 'FAILURE':
                zaehler['kein_weg'] += 1
                weg_leer = True
            elif vorher == 'RUNNING' and nachher == 'IDLE':
                weg_leer = True               # halt() leert den Weg (Nav2 1.1.20)
        elif knoten == 'WegVersperrtWarten' and nachher == 'RUNNING' and vorher == 'IDLE':
            zaehler['warten'] += 1
            warten_pruefung.extend(offen)
            offen = []
        elif knoten == 'FollowPath' and nachher == 'FAILURE':
            zaehler['fahren_gescheitert'] += 1
        elif knoten == 'GlobalUpdatedGoal' and nachher == 'SUCCESS':
            zaehler['ziel_geaendert'] += 1
        elif knoten == 'GlobaleLaserebeneLeeren' and nachher == 'SUCCESS':
            zaehler['laserebene_geleert'] += 1
    return {'neuplanen': neuplanen, 'warten_pruefung': warten_pruefung,
            'ohne_folge': offen, 'zaehler': zaehler,
            'neuplanen_leer': [t for t in neuplanen if t in set(leer)]}


# --- Weg und Sperre ---------------------------------------------------------

def naechster_index(weg_xy: np.ndarray, xy) -> int:
    d = np.hypot(weg_xy[:, 0] - xy[0], weg_xy[:, 1] - xy[1])
    return int(np.argmin(d))


def weg_sperre(kosten: Gitter, weg_xy: np.ndarray, lage):
    """Wie isPathValid (Humble): erste gesperrte Wegstelle ab der nächsten.

    Rückgabe None (frei) oder dict(index, entlang_m, anzahl).
    """
    if len(weg_xy) == 0:
        return {'index': 0, 'entlang_m': 0.0, 'anzahl': 0, 'leer': True}
    i0 = naechster_index(weg_xy, lage[:2])
    rest = weg_xy[i0:]
    werte = kosten.wert(rest, ausserhalb=0)
    gesperrt = np.isin(werte, KOSTEN_SPERRE)
    if not gesperrt.any():
        return None
    erste = int(np.argmax(gesperrt))
    schritte = np.hypot(np.diff(rest[:erste + 1, 0]), np.diff(rest[:erste + 1, 1]))
    return {'index': i0 + erste, 'entlang_m': float(schritte.sum()),
            'anzahl': int(gesperrt.sum()), 'leer': False}


def toedlich_nahe(kosten: Gitter, punkt, radius: float):
    """Tödliche Zellen im Umkreis (Mittelpunkte, Abstände), nächste zuerst."""
    r = int(math.ceil(radius / kosten.aufloesung)) + 1
    mx, my, _ = kosten.zellen(punkt)
    x0, x1 = max(0, mx[0] - r), min(kosten.breite, mx[0] + r + 1)
    y0, y1 = max(0, my[0] - r), min(kosten.hoehe, my[0] + r + 1)
    if x0 >= x1 or y0 >= y1:
        return np.zeros((0, 2)), np.zeros(0)
    ys, xs = np.nonzero(kosten.feld[y0:y1, x0:x1] == KOSTEN_TOEDLICH)
    mitten = kosten.mitte(xs + x0, ys + y0)
    d = np.hypot(mitten[:, 0] - punkt[0], mitten[:, 1] - punkt[1])
    wahl = d <= radius + kosten.aufloesung * 0.75
    ordnung = np.argsort(d[wahl])
    return mitten[wahl][ordnung], d[wahl][ordnung]


def richtung_text(dx: float, dy: float, gier: float) -> str:
    """Richtung eines Punkts relativ zu Amadeus (vorn/hinten, links/rechts)."""
    c, s = math.cos(-gier), math.sin(-gier)
    vx, vy = c * dx - s * dy, s * dx + c * dy
    w = math.degrees(math.atan2(vy, vx))
    for grenze, text in ((22.5, 'vorn'), (67.5, 'vorn links'), (112.5, 'links'),
                         (157.5, 'hinten links')):
        if abs(w) <= grenze:
            return text.replace('links', 'rechts') if w < 0 else text
    return 'hinten'


def ursache_ordnen(kosten: Gitter, karte: KartenAbstand, weg_xy, lage, scans_nah=()):
    """Warum war der Weg ungültig? Eine Klasse je Ereignis.

    ``scans_nah``: Liste (n, 2) Laserpunkte in der Karte aus den Scans kurz
    vor dem Ereignis (für „dauerhaft“ oder „flüchtig“).
    """
    sperre = weg_sperre(kosten, weg_xy, lage)
    if sperre is None:
        return {'klasse': 'im Bild frei'}
    if sperre.get('leer'):
        return {'klasse': 'kein Weg da'}
    mitte_wert = int(kosten.wert(np.array([lage[:2]]), ausserhalb=0)[0])
    befund = {'entlang_m': sperre['entlang_m'], 'gesperrte_stellen': sperre['anzahl'],
              'unter_amadeus': mitte_wert in KOSTEN_SPERRE}
    p = weg_xy[sperre['index']]
    mitten, abst = toedlich_nahe(kosten, p, KONTUR_M)
    if len(mitten) == 0:
        befund['klasse'] = 'ohne tödliche Zelle'
        return befund
    m = mitten[0]
    d_karte = float(karte.abstand(np.array([m]))[0])
    d_amadeus = math.hypot(m[0] - lage[0], m[1] - lage[1])
    befund.update({'abstand_karte_m': d_karte, 'abstand_amadeus_m': d_amadeus,
                   'richtung': richtung_text(m[0] - lage[0], m[1] - lage[1], lage[2])})
    if scans_nah:
        treffer = sum(1 for pts in scans_nah if len(pts) and
                      np.min(np.hypot(pts[:, 0] - m[0], pts[:, 1] - m[1])) <= BESTAND_RADIUS_M)
        befund['bestand'] = treffer / len(scans_nah)
    else:
        befund['bestand'] = None
    if befund['unter_amadeus']:
        klasse = 'Amadeus steht in der Polsterung'
    elif not math.isfinite(d_karte):
        klasse = 'Marke außerhalb der Karte'
    elif d_karte < 0.5 * karte.karte.aufloesung:
        klasse = 'Wand der gespeicherten Karte'
    elif d_karte <= WAND_NAH_M:
        klasse = 'Laser an bekannter Wand'
    elif d_amadeus <= AM_ROBOTER_M:
        klasse = 'neu, am Roboter'
    else:
        dauer = befund['bestand']
        art = '' if dauer is None else (', dauerhaft' if dauer >= 0.5 else ', flüchtig')
        klasse = ('neu, nah' if d_amadeus <= NAH_M else 'neu, fern') + art
    befund['klasse'] = klasse
    return befund


def voraus_winkel(weg_xy: np.ndarray, lage, voraus_m: float = VORAUS_M):
    """Winkel vom Blick zu dem Punkt, auf den RPP (Humble, getLookAheadPoint)
    zielt: ab der nächsten Wegstelle der erste Punkt mindestens ``voraus_m``
    von Amadeus entfernt, zwischen ihm und seinem Vorgänger auf genau
    ``voraus_m`` gelegt; sonst der letzte Punkt. Über DREH_SCHWELLE_RAD
    dreht RPP auf der Stelle."""
    if len(weg_xy) < 2:
        return None
    i = naechster_index(weg_xy, lage[:2])
    rest = weg_xy[i:]
    if len(rest) < 2:
        return None
    d = np.hypot(rest[:, 0] - lage[0], rest[:, 1] - lage[1])
    weit = np.nonzero(d >= voraus_m)[0]
    if len(weit) == 0:
        ziel = rest[-1]
    elif weit[0] == 0:
        ziel = rest[0]
    else:
        a, b = rest[weit[0] - 1], rest[weit[0]]
        # Schnitt der Strecke a->b mit dem Kreis um Amadeus (Radius voraus_m)
        ax, ay, bx, by = a[0] - lage[0], a[1] - lage[1], b[0] - lage[0], b[1] - lage[1]
        dx, dy = bx - ax, by - ay
        qa, qb, qc = dx * dx + dy * dy, 2 * (ax * dx + ay * dy), ax * ax + ay * ay - voraus_m ** 2
        wurzel = math.sqrt(max(qb * qb - 4 * qa * qc, 0.0))
        u = min(max((-qb + wurzel) / (2 * qa), 0.0), 1.0) if qa > 0 else 1.0
        ziel = np.array([a[0] + u * dx, a[1] + u * dy])
    if math.hypot(ziel[0] - lage[0], ziel[1] - lage[1]) < 1e-6:
        return None
    return float(winkel_norm(math.atan2(ziel[1] - lage[1], ziel[0] - lage[0]) - lage[2]))


# --- Bewegung ---------------------------------------------------------------

def bewegung(t, v, w, start=None, ende=None):
    """Weg, Drehung und Zeitanteile aus der Odometrie (Geschwindigkeiten)."""
    t, v, w = (np.asarray(a, dtype=float) for a in (t, v, w))
    wahl = np.ones(len(t), dtype=bool)
    if start is not None:
        wahl &= t >= start
    if ende is not None:
        wahl &= t <= ende
    t, v, w = t[wahl], v[wahl], w[wahl]
    if len(t) < 2:
        return None
    dt = np.minimum(np.diff(t), 0.5)
    v, w = v[:-1], w[:-1]
    stehen = (np.abs(v) < STEHEN_V) & (np.abs(w) < STEHEN_W)
    drehen = (np.abs(w) >= DREHEN_W) & (np.abs(v) < DREHEN_V)
    fahren = np.abs(v) >= DREHEN_V
    return {
        'dauer_s': float(dt.sum()), 'weg_m': float(np.sum(np.abs(v) * dt)),
        'drehung_grad': float(np.degrees(np.sum(np.abs(w) * dt))),
        'drehen_s': float(dt[drehen].sum()), 'fahren_s': float(dt[fahren].sum()),
        'stehen_s': float(dt[stehen].sum()),
        'rechts_grad': float(np.degrees(np.sum(np.abs(w[drehen & (w < 0)]) * dt[drehen & (w < 0)]))),
        'links_grad': float(np.degrees(np.sum(w[drehen & (w > 0)] * dt[drehen & (w > 0)]))),
        'hoechstens_v': float(np.max(np.abs(v))) if len(v) else 0.0,
    }


def zustand_zu(t_odom, v, w, zeiten):
    """Bewegungszustand je Zeitpunkt: 'stehen', 'drehen', 'fahren' oder ''."""
    t_odom = np.asarray(t_odom)
    if len(t_odom) == 0:
        return [''] * len(zeiten)
    i = np.clip(np.searchsorted(t_odom, zeiten), 0, len(t_odom) - 1)
    vv, ww = np.abs(np.asarray(v)[i]), np.abs(np.asarray(w)[i])
    aus = []
    for a, b in zip(vv, ww):
        if a < STEHEN_V and b < STEHEN_W:
            aus.append('stehen')
        elif b >= DREHEN_W and a < DREHEN_V:
            aus.append('drehen')
        elif a >= DREHEN_V:
            aus.append('fahren')
        else:
            aus.append('')
    return aus


def lok_spruenge(t, x, y, g, fenster=None):
    """Änderungen von map->odom zwischen zwei Korrekturen der Lokalisierung."""
    t, x, y, g = (np.asarray(a, dtype=float) for a in (t, x, y, g))
    if fenster is not None:
        wahl = (t >= fenster[0]) & (t <= fenster[1])
        t, x, y, g = t[wahl], x[wahl], y[wahl], g[wahl]
    if len(t) < 2:
        return {'korrekturen': 0, 'spruenge': 0, 'max_m': 0.0, 'max_grad': 0.0,
                'zeiten': []}
    dm = np.hypot(np.diff(x), np.diff(y))
    dg = np.abs(winkel_norm(np.diff(g)))
    sprung = (dm > SPRUNG_M) | (dg > SPRUNG_RAD)
    # AMCL sendet map->odom mit jedem Scan neu; gezählt wird nur, was sich ändert
    return {'korrekturen': int(np.sum((dm > 1e-5) | (dg > 1e-6))), 'spruenge': int(sprung.sum()),
            'max_m': float(dm.max()), 'max_grad': float(np.degrees(dg.max())),
            'summe_m': float(dm.sum()), 'summe_grad': float(np.degrees(dg.sum())),
            'zeiten': [float(z) for z in t[1:][sprung]]}


# --- Laser ------------------------------------------------------------------

def scan_lokal(winkel_min, schritt, entfernungen, rmin, rmax, bis_m=LASER_REICHWEITE_M):
    r = np.asarray(entfernungen, dtype=float)
    a = winkel_min + schritt * np.arange(len(r))
    gut = np.isfinite(r) & (r >= max(rmin, 0.0)) & (r <= min(rmax, bis_m))
    return np.stack([r[gut] * np.cos(a[gut]), r[gut] * np.sin(a[gut])], axis=1)


def in_karte(punkte, lage):
    c, s = math.cos(lage[2]), math.sin(lage[2])
    return np.stack([lage[0] + c * punkte[:, 0] - s * punkte[:, 1],
                     lage[1] + s * punkte[:, 0] + c * punkte[:, 1]], axis=1)


def passung(punkte_karte, karte: KartenAbstand):
    """(mittlerer Abstand zur Kante der Karte für Punkte, die eine bekannte
    Wand treffen; Zahl neuer Punkte; Zahl der Punkte in der Karte).

    Mittelwert statt Median: Eine kleine Verschiebung (Drehung mit falscher
    Zeit) trifft nur einen Teil der Punkte quer zur Wand; der Median bliebe
    dann beim Raster stehen.
    """
    kante = karte.kante(punkte_karte)
    kante = kante[np.isfinite(kante)]
    wand = kante[kante <= WAND_TREFFER_BIS_M]
    d = karte.abstand(punkte_karte)
    d = d[np.isfinite(d)]
    return (float(np.mean(wand)) if len(wand) >= 20 else None,
            int(np.sum(d > NEU_AB_M)), int(len(d)))


def gierkorrektur(baum, punkte_odom_lokal, basis_lage, laser_in_basis, grob=0.12):
    """Gierwinkel um base_link, der den Scan am besten auf den Bezug legt.

    ``baum``: cKDTree der Bezugspunkte (odom); ``basis_lage``: base_link in
    odom (x, y, Gier) zum Scan; ``laser_in_basis``: Laser in base_link.
    Rückgabe (Winkel, Güte) oder None.
    """
    def guete(phi):
        g = basis_lage[2] + phi
        c, s_ = math.cos(g), math.sin(g)
        lx, ly, lg = laser_in_basis
        lage = (basis_lage[0] + c * lx - s_ * ly, basis_lage[1] + s_ * lx + c * ly, g + lg)
        d, _ = baum.query(in_karte(punkte_odom_lokal, lage), distance_upper_bound=0.10)
        return float(np.mean(np.minimum(d, 0.10)))
    stufen = np.arange(-grob, grob + 1e-9, 0.01)
    werte = [guete(p) for p in stufen]
    beste = float(stufen[int(np.argmin(werte))])
    fein = np.arange(beste - 0.01, beste + 0.01 + 1e-9, 0.002)
    werte_f = [guete(p) for p in fein]
    k = int(np.argmin(werte_f))
    if abs(float(fein[k])) >= grob - 1e-6:
        return None                       # am Rand: kein sicheres Minimum
    return float(fein[k]), werte_f[k]


def drehfehler_odom(tf, scans, bezuege, odom_t, odom_w, mindestens=8):
    """Zeitversatz Laser/Odometrie und Drehskala der Odometrie, getrennt.

    ``scans``: (Zeit, Rahmen, Punkte lokal, Bezugsnummer) beim Drehen,
    ``bezuege``: (Zeit, Rahmen, Punkte lokal) im Stand. Je Scan die
    Gierkorrektur phi (gierkorrektur); dann phi = a·w + b·dtheta (kleinste
    Quadrate, ohne festen Anteil: Scan und Bezug stehen beide nur in der
    Odometrie, bei dtheta = 0 und w = 0 gibt es nichts zu korrigieren;
    mit festem Anteil wären a und er bei gleichmäßiger Drehrate nicht zu
    trennen): a ist der Zeitversatz in s (positiv: der Laser ist
    zu früh gestempelt, wie ``bester_s`` gegen die Karte), -b der Anteil,
    um den die Odometrie zu viel Drehung zählt. Ein Skalenfehler sähe gegen
    einen alten Stand-Scan sonst wie ein Zeitversatz aus.
    """
    try:
        from scipy.spatial import cKDTree
    except ImportError:
        return {'fehlt': 'scipy'}
    odom_rahmen = tf.eltern.get(BASIS)
    if not odom_rahmen or BASIS not in tf.dynamisch or len(scans) < mindestens:
        return None
    t_b, _, _, g_b = tf.dynamisch[BASIS]
    baeume = {}
    zeilen = []
    for ts, rahmen, lokal, b in scans:
        if b not in baeume:
            tb, rb, pb = bezuege[b]
            lb = tf.lage(odom_rahmen, rb, [tb])[0]
            baeume[b] = cKDTree(in_karte(pb, lb)) if np.isfinite(lb).all() else None
        if baeume[b] is None:
            continue
        basis = tf.lage(odom_rahmen, BASIS, [ts])[0]
        laser = tf.lage(BASIS, rahmen, [ts])[0]
        if not (np.isfinite(basis).all() and np.isfinite(laser).all()):
            continue
        k = gierkorrektur(baeume[b], lokal, basis, laser)
        if k is None:
            continue
        i = min(int(np.searchsorted(odom_t, ts)), len(odom_t) - 1)
        dtheta = float(np.interp(ts, t_b, g_b) - np.interp(bezuege[b][0], t_b, g_b))
        zeilen.append((float(odom_w[i]), dtheta, k[0]))
    if len(zeilen) < mindestens:
        return {'scans': len(zeilen)}
    a = np.array(zeilen)
    X = np.column_stack([a[:, 0], a[:, 1]])
    try:
        koeff, *_ = np.linalg.lstsq(X, a[:, 2], rcond=None)
        rest = a[:, 2] - X @ koeff
        dof = max(len(a) - 2, 1)
        kov = np.linalg.inv(X.T @ X) * float(rest @ rest) / dof
    except np.linalg.LinAlgError:
        return {'scans': len(zeilen)}
    se = np.sqrt(np.maximum(np.diag(kov), 0.0))
    versatz, skala = float(koeff[0]), float(-koeff[1])
    return {'scans': len(zeilen), 'versatz_s': versatz, 'versatz_se_s': float(se[0]),
            'skala': skala, 'skala_se': float(se[1]),
            'drehung_max_grad': float(np.degrees(np.max(np.abs(a[:, 1])))),
            'versatz_deutlich': bool(abs(versatz) >= 0.03 and abs(versatz) >= 3 * se[0]),
            'skala_deutlich': bool(abs(skala) >= 0.01 and abs(skala) >= 3 * se[1])}


def versatz_kurve(scans, guete, mit_bezug=False):
    """Bester Zeitversatz: ``guete(ts + dt, rahmen, punkte[, bezug])`` je Scan,
    gemittelt je dt aus VERSATZ_S; kleiner ist besser."""
    fehler = []
    for dt in VERSATZ_S:
        werte = []
        for v in scans:
            g = guete(v[0] + dt, v[1], v[2], v[3]) if mit_bezug else guete(v[0] + dt, v[1], v[2])
            if g is not None:
                werte.append(g)
        fehler.append(float(np.mean(werte)) if werte else math.inf)
    if not np.isfinite(fehler).any():
        return None
    best = int(np.argmin(fehler))
    null = fehler[VERSATZ_S.index(0.0)]
    return {'bester_s': VERSATZ_S[best], 'bester_cm': fehler[best] * 100, 'null_cm': null * 100,
            'scans': len(scans),
            'deutlich': bool(null - fehler[best] >= VERSATZ_DEUTLICH_M
                             and null - fehler[best] >= 0.15 * null)}


BAHN_TAKT_S = 0.1
ZIEL_BEREICHE = ((1.0, math.inf, 'über 1 m'), (0.4, 1.0, '0,4 bis 1 m'), (0.0, 0.4, 'unter 0,4 m'))
ZIEL_TOLERANZ_M = 0.15     # SimpleGoalChecker xy_goal_tolerance (nav2_params_real.yaml)


def bahn_diagnose(tf, plaene, odom_t, odom_w, voraus, start, ende):
    """Wie Amadeus dem Weg folgt (K-6f: ein Weg, trotzdem viel Drehen).

    ``plaene``: (Zeit, Wegpunkte, Gier am Ende) bis zum Ende der Fahrt;
    ``voraus``: (Zeit, x, y) des Zielpunkts von RPP im Rahmen von Amadeus.
    Je 0,1 s aus der Lage (TF): Abstand zum gültigen Weg und zu seinem Ende
    (dem Ziel), Drehen auf der Stelle nach Abstand zum Ziel, ob Amadeus beim
    Drehen zum Zielpunkt hin dreht, und ob die Drehrate der Odometrie
    (/odom, die RPP für seine Beschleunigungsgrenzen nutzt) zur Lage passt.
    Nur Abstände und Winkel relativ zu Amadeus, keine Koordinaten.
    """
    zeiten = np.arange(start, ende, BAHN_TAKT_S)
    if len(zeiten) < 10 or not plaene:
        return None
    lagen = tf.lage(KARTE, BASIS, zeiten)
    ok = np.isfinite(lagen).all(axis=1)
    zeiten, lagen = zeiten[ok], lagen[ok]
    plan_t = np.array([p[0] for p in plaene])
    idx = np.searchsorted(plan_t, zeiten, side='right') - 1
    gilt = idx >= 0
    zeiten, lagen, idx = zeiten[gilt], lagen[gilt], idx[gilt]
    if len(zeiten) < 10:
        return None
    gier = np.unwrap(lagen[:, 2])
    w_lage = np.gradient(gier, zeiten)
    v_lage = np.hypot(np.gradient(lagen[:, 0], zeiten), np.gradient(lagen[:, 1], zeiten))
    dt = np.minimum(np.gradient(zeiten), 0.5)
    d_ziel = np.empty(len(zeiten))
    d_weg = np.empty(len(zeiten))
    gier_ziel = np.empty(len(zeiten))
    weg_richtung = np.full(len(zeiten), np.nan)   # Richtung des Wegs an der nächsten Stelle, zum Blick
    for k, i in enumerate(idx):
        xy = plaene[i][1]
        if len(xy) == 0:
            d_ziel[k] = d_weg[k] = gier_ziel[k] = math.nan
            continue
        d_ziel[k] = math.hypot(xy[-1, 0] - lagen[k, 0], xy[-1, 1] - lagen[k, 1])
        abst = np.hypot(xy[:, 0] - lagen[k, 0], xy[:, 1] - lagen[k, 1])
        n = int(np.argmin(abst))
        d_weg[k] = float(abst[n])
        a, b = (n, min(n + 3, len(xy) - 1)) if n < len(xy) - 1 else (max(n - 3, 0), n)
        if b > a:
            weg_richtung[k] = float(winkel_norm(math.atan2(xy[b, 1] - xy[a, 1], xy[b, 0] - xy[a, 0])
                                                - lagen[k, 2]))
        gier_ziel[k] = plaene[i][2]
    stelle = (np.abs(w_lage) >= DREHEN_W) & (v_lage < DREHEN_V)
    # Zielpunkt des Reglers je Probe (nächste Meldung höchstens 0,15 s entfernt)
    peil = np.full(len(zeiten), np.nan)
    if voraus:
        vt = np.array([v[0] for v in voraus])
        ordnung = np.argsort(vt)
        vt = vt[ordnung]
        va = np.array([math.atan2(v[2], v[1]) for v in voraus])[ordnung]
        j = np.clip(np.searchsorted(vt, zeiten), 1, len(vt) - 1)
        nah = np.where(np.abs(vt[j - 1] - zeiten) < np.abs(vt[j] - zeiten), j - 1, j)
        treffer = np.abs(vt[nah] - zeiten) <= 0.15
        peil[treffer] = va[nah][treffer]
    hinten = np.abs(peil) > math.pi / 2
    bereiche = []
    for unten, oben, name in ZIEL_BEREICHE:
        im = (d_ziel >= unten) & (d_ziel < oben)
        mit_peil = im & np.isfinite(peil)
        bereiche.append({
            'name': name, 'zeit_s': float(dt[im].sum()),
            'drehen_grad': float(np.degrees(np.sum(np.abs(w_lage[im & stelle]) * dt[im & stelle]))),
            'drehen_s': float(dt[im & stelle].sum()),
            'hinten_anteil': (float(np.mean(hinten[mit_peil])) if mit_peil.any() else None)})
    seitlich = stelle & np.isfinite(peil) & (np.abs(peil) > DREH_SCHWELLE_RAD)
    hin = np.sign(w_lage[seitlich]) == np.sign(peil[seitlich])
    innen_04 = d_ziel < 0.4
    innen_tol = d_ziel < ZIEL_TOLERANZ_M
    eintritte = (lambda m: int(np.sum(m[1:] & ~m[:-1]) + (1 if len(m) and m[0] else 0)))
    gueltig_peil = peil[np.isfinite(peil)]
    spruenge = int(np.sum(np.abs(winkel_norm(np.diff(gueltig_peil))) > math.pi / 2)) \
        if len(gueltig_peil) > 1 else 0
    # Drehrate der Odometrie (/odom) gegen die Drehrate der Lage
    zwilling = None
    if len(odom_t) > 10:
        dreht = np.abs(w_lage) >= DREHEN_W
        if dreht.sum() >= 10:
            w_odom = np.interp(zeiten, odom_t, odom_w)
            gleich = float(np.mean(np.sign(w_odom[dreht]) == np.sign(w_lage[dreht])))
            verh = float(np.median(np.abs(w_odom[dreht]) / np.abs(w_lage[dreht])))
            bester, beste_k = 0.0, -math.inf
            for tau in np.arange(-0.5, 0.501, 0.05):
                a = np.interp(zeiten + tau, odom_t, odom_w)
                if np.std(a) > 1e-9 and np.std(w_lage) > 1e-9:
                    k = float(np.corrcoef(a, w_lage)[0, 1])
                    if k > beste_k:
                        bester, beste_k = float(tau), k
            zwilling = {'vorzeichen_gleich': gleich, 'verhaeltnis': verh,
                        'verzug_s': round(bester, 2), 'korrelation': beste_k}
    # Drehphasen: zusammenhängendes Drehen auf der Stelle, mindestens 0,5 s
    phasen = []
    k = 0
    while k < len(stelle):
        if not stelle[k]:
            k += 1
            continue
        j = k
        while j < len(stelle) and stelle[j]:
            j += 1
        if zeiten[j - 1] - zeiten[k] >= 0.5:
            p0 = peil[k:j][np.isfinite(peil[k:j])]
            vorher = (zeiten >= zeiten[k] - 1.0) & (zeiten < zeiten[k]) & np.isfinite(peil)
            phasen.append((float(np.degrees(np.sum(np.abs(w_lage[k:j]) * dt[k:j]))),
                           float(np.degrees(abs(p0[0]))) if len(p0) else math.nan,
                           float(d_ziel[k]),
                           {'dauer_s': float(zeiten[j - 1] - zeiten[k]),
                            'drehung_grad': float(np.degrees(np.sum(w_lage[k:j] * dt[k:j]))),
                            'peil_vorher_grad': (float(np.degrees(np.median(peil[vorher])))
                                                 if vorher.any() else None),
                            'peil_anfang_grad': (float(np.degrees(p0[0])) if len(p0) else None),
                            'weg_abstand_cm': float(d_weg[k]) * 100,
                            'weg_richtung_grad': (float(np.degrees(weg_richtung[k]))
                                                  if math.isfinite(weg_richtung[k]) else None),
                            'ziel_m': float(d_ziel[k])}))
        k = j
    p_anfang = [p[1] for p in phasen if math.isfinite(p[1])]
    gier_fehler = (float(abs(winkel_norm(lagen[-1, 2] - gier_ziel[-1])))
                   if math.isfinite(gier_ziel[-1]) else None)
    return {
        'weg_median_cm': float(np.nanmedian(d_weg)) * 100,
        'weg_95_cm': float(np.nanpercentile(d_weg, 95)) * 100,
        'weg_max_cm': float(np.nanmax(d_weg)) * 100,
        'ziel_naechst_cm': float(np.nanmin(d_ziel)) * 100,
        'ziel_04_eintritte': eintritte(innen_04), 'ziel_tol_eintritte': eintritte(innen_tol),
        'ziel_04_s': float(dt[innen_04].sum()),
        'ende_ziel_cm': float(d_ziel[-1]) * 100,
        'ende_gier_grad': (math.degrees(gier_fehler) if gier_fehler is not None else None),
        'bereiche': bereiche,
        'seitlich_proben': int(seitlich.sum()),
        'zum_zielpunkt_hin': (float(np.mean(hin)) if len(hin) else None),
        'zielpunkt_spruenge': spruenge,
        'phasen': len(phasen),
        'phasen_einzeln': [p[3] for p in phasen[:12]],
        'gegen_weg_anteil': (float(np.mean(np.abs(weg_richtung[np.isfinite(weg_richtung)]) > math.pi / 2))
                             if np.isfinite(weg_richtung).any() else None),
        'phase_median_grad': (float(np.median([p[0] for p in phasen])) if phasen else None),
        'phase_max_grad': (float(max(p[0] for p in phasen)) if phasen else None),
        'phase_anfang_peil_median_grad': (float(np.median(p_anfang)) if p_anfang else None),
        'phasen_anfang_hinten': int(sum(1 for a in p_anfang if a > 90.0)),
        'odometrie': zwilling,
    }


# --- Auswertung 3: Befehlskette (K-6i) ---------------------------------------
# K-6h hat gezeigt: Der Servo wechselt die Richtung auch im Lauf. Was Nav2 in
# K-6f befahl, war nie gemessen. Hier: je 0,05 s der Drehbefehl jedes Glieds
# der Kette, Soll und Ist je Rad (Encoder) aus base_hardware, die Drehrate der
# Odometrie (/odom, gegen die RPP seine Beschleunigung begrenzt) und der Lage.

KETTE_TAKT_S = 0.05
BEFEHL_ALTER_S = 0.3        # älter: „kein Befehl“
BASIS_ALTER_S = 0.15        # state_json kommt mit 50 Hz
W_KLEIN = 0.02              # |w| darunter: kein Drehbefehl
WECHSEL_W = 0.05            # Drehrichtungswechsel erst ab diesem Betrag
WECHSEL_BIS_S = 5.0
KLEMME_RAD = 0.1            # RPP max_angular_accel 2,0 rad/s² × 0,05 s (20 Hz), Stand bis K-6i
REGLER_TAKT_HZ = 20.0       # controller_frequency (nav2_params_real.yaml)
# Die Grenze kann nicht greifen, wenn sie größer ist als jeder mögliche
# Abstand zwischen Befehl (höchstens 0,2) und /odom (höchstens 0,25 rad/s).
KLEMME_WIRKT_BIS = 0.45
NAV2_RAUMFAHRT = Path(__file__).resolve().parents[2] / 'src' / 'robot_bringup' / 'config' / \
    'nav2_raumfahrt.yaml'
NAV2_REAL = Path(__file__).resolve().parents[2] / 'src' / 'robot_navigation' / 'config' / \
    'nav2_params_real.yaml'
KLEMME_TOL = 0.012
RPP_DREH_RAD = 0.2          # rotate_to_heading_angular_vel
DREHMODUS_V = 0.005         # RPP dreht auf der Stelle: Vorwärtsbefehl genau 0
# RPP dreht am Ende auf die Zielrichtung statt zum Zielpunkt, sobald der
# Zielpunkt näher als goal_dist_tol liegt: diese Proben zählen nicht als „weg“.
# RPP übernimmt goal_dist_tol in jedem Takt aus dem Goal-Checker
# (general_goal_checker.xy_goal_tolerance in nav2_params_real.yaml, 0,15 m);
# ändert sich diese Toleranz, muss dieser Wert mit.
RPP_ZIEL_NAH_M = 0.15
SOLL_MIN_RPM = 3.0
IST_SPANNE_S = 0.2          # Encoder-Drehzahl über 0,2 s, mittig um die Zeit
MAX_MOTOR_RPM = 700.0       # base_hardware_params.yaml; Encoderschritte über das Doppelte: Ausreißer
# Verzug je Glied: Korrelation für jeden Versatz bis 4 s (K-6h: das Rad
# braucht unter der Rampe des Glätters bis 3 s). Gewählt wird die erste
# Spitze, deren Korrelation höchstens 0,01 unter der besten liegt; darunter
# 0,3 gilt der Verzug als unklar.
VERZUG_BIS_S = 4.0
VERZUG_BREITE_R = 0.01
VERZUG_MIN_R = 0.3
# Richtungswechsel: die alte Richtung höchstens so lange vorher befohlen
# (RPP gibt beim Wechsel unter der Beschleunigungsgrenze kleine Werte aus)
WECHSEL_ALT_S = 2.0
RAD_HALB = 0.5              # wie K-6h: Ist mit mindestens dem halben Sollwert
RAD_KURZ_S = 1.0            # Sollwert kürzer in der neuen Richtung: „zu kurz“
# Radgeometrie wie base_hardware_params.yaml (12.08.2026 kalibriert): nur, um
# aus Soll und Ist je Rad die Drehrate von Amadeus zu rechnen.
RAD_RADIUS_M, RAD_ABSTAND_M, GETRIEBE = 0.0624, 0.3845, 10.0


def halten(t_q, werte, zeiten, alter):
    """Letzter Wert vor jeder Zeit (höchstens ``alter`` s alt), sonst NaN."""
    zeiten = np.asarray(zeiten, dtype=float)
    aus = np.full(len(zeiten), np.nan)
    if len(t_q) == 0:
        return aus
    t_q = np.asarray(t_q, dtype=float)
    werte = np.asarray(werte, dtype=float)
    ordnung = np.argsort(t_q, kind='stable')
    t_q, werte = t_q[ordnung], werte[ordnung]
    i = np.searchsorted(t_q, zeiten, side='right') - 1
    ok = i >= 0
    ok[ok] = (zeiten[ok] - t_q[i[ok]]) <= alter
    aus[ok] = werte[i[ok]]
    return aus


def verzug(a, b, takt=KETTE_TAKT_S, bis_s=VERZUG_BIS_S, schwelle=W_KLEIN):
    """Um wie viele Sekunden ``b`` hinter ``a`` herläuft.

    Korrelation für jeden Versatz von 0 bis ``bis_s``, nur über Proben, in
    denen eines der beiden Glieder mindestens ``schwelle`` hat (lange Strecken
    ohne Drehen machen das Maximum sonst flach). Gewählt wird die erste
    Spitze mit höchstens 0,01 unter der besten Korrelation (eine Nebenspitze
    eine Periode später gewinnt so nicht); ``bereich`` ist das zusammen-
    hängende Stück um sie mit dieser Korrelation, ``am_rand``: es reicht bis
    zur Suchgrenze, der Verzug kann größer sein. Beste Korrelation unter 0,3:
    ``s`` None (unklar)."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    r = {}
    grenze = int(round(bis_s / takt))
    for k in range(grenze + 1):
        x = a[:len(a) - k] if k else a
        y = b[k:]
        m = np.isfinite(x) & np.isfinite(y) & ((np.abs(x) >= schwelle) | (np.abs(y) >= schwelle))
        if m.sum() < 20 or np.std(x[m]) < 1e-6 or np.std(y[m]) < 1e-6:
            continue
        r[k] = float(np.corrcoef(x[m], y[m])[0, 1])
    if not r:
        return None
    beste = max(r.values())
    if beste < VERZUG_MIN_R:
        return {'s': None, 'korrelation': beste, 'bereich': None, 'am_rand': False}
    nah = beste - VERZUG_BREITE_R
    k0 = min(k for k, c in r.items() if c >= nah)
    k1 = k0
    while k1 + 1 in r and r[k1 + 1] >= nah:
        k1 += 1
    spitze = max(range(k0, k1 + 1), key=lambda k: r[k])
    return {'s': round(spitze * takt, 2), 'korrelation': r[spitze],
            'bereich': (round(k0 * takt, 2), round(k1 * takt, 2)), 'am_rand': k1 >= grenze}


def verzug_text(v) -> str:
    if v is None:
        return 'Verzug –'
    if v['s'] is None:
        return f"Verzug unklar (Korrelation höchstens {komma(v['korrelation'], 2)})"
    von, bis = v['bereich']
    if v['am_rand']:
        return (f"Verzug ≥ {komma(von, 2)} s (bis zur Suchgrenze {komma(VERZUG_BIS_S, 1)} s, "
                f"r {komma(v['korrelation'], 2)})")
    spanne = '' if von == bis else f", {komma(von, 2)}–{komma(bis, 2)} s"
    return f"Verzug {komma(v['s'], 2)} s (r {komma(v['korrelation'], 2)}{spanne})"


def glied_vergleich(oben, unten):
    """Vorzeichen eines Glieds gegen das nächste, wo das obere dreht."""
    m = np.isfinite(oben) & np.isfinite(unten) & (np.abs(oben) >= W_KLEIN)
    n = int(m.sum())
    if not n:
        return {'proben': 0}
    gleich = (np.sign(unten[m]) == np.sign(oben[m])) & (np.abs(unten[m]) >= W_KLEIN)
    null = np.abs(unten[m]) < W_KLEIN
    v = verzug(oben, unten)
    return {'proben': n, 'gleich': float(gleich.mean()), 'null': float(null.mean()),
            'gegen': max(0.0, float(1.0 - gleich.mean() - null.mean())),
            'verzug': v, 'verzug_s': v['s'] if v else None}


def rad_drehrate(links_reg, rechts_reg):
    """Drehrate von Amadeus (rad/s, + links) aus Motordrehzahlen im Bezug des
    Registers (rechts gespiegelt, invert_right)."""
    umrechnung = 2 * math.pi * RAD_RADIUS_M / 60.0 / GETRIEBE
    return (-np.asarray(rechts_reg) - np.asarray(links_reg)) * umrechnung / RAD_ABSTAND_M


def encoder_drehzahl(t_q, zaehler_u32, zeiten, je_umdrehung, spanne=IST_SPANNE_S):
    """Motordrehzahl (U/min, Zählrichtung) aus der Encoderstellung, über
    ``spanne`` mittig um jede Zeit (ohne Nachlauf). Schritte über das Doppelte
    von MAX_MOTOR_RPM gelten als Ausreißer und zählen nicht."""
    aus = np.full(len(zeiten), np.nan)
    gut = [(t, z) for t, z in zip(t_q, zaehler_u32) if z is not None]
    if len(gut) < 3 or not je_umdrehung:
        return aus
    gut.sort(key=lambda x: x[0])
    t_arr = np.array([t for t, _ in gut])
    summe, vorher, fort = 0, None, []
    for t, z in gut:
        if vorher is not None:
            schritt = (z - vorher[1]) & 0xFFFFFFFF
            if schritt >= 2 ** 31:
                schritt -= 2 ** 32
            hoechstens = 2 * MAX_MOTOR_RPM / 60.0 * je_umdrehung * max(t - vorher[0], 0.02)
            if abs(schritt) <= hoechstens:
                summe += schritt
        vorher = (t, z)
        fort.append(summe)
    fort = np.array(fort, dtype=float)
    zeiten = np.asarray(zeiten, dtype=float)
    halb = spanne / 2
    innen = (zeiten - halb >= t_arr[0]) & (zeiten + halb <= t_arr[-1])
    vorn = np.interp(zeiten[innen] + halb, t_arr, fort)
    hinten = np.interp(zeiten[innen] - halb, t_arr, fort)
    aus[innen] = (vorn - hinten) / spanne * 60.0 / je_umdrehung
    return aus


def _erstes_erreichen(zeiten, w, ab, richtung, schwelle=WECHSEL_W, bis_s=WECHSEL_BIS_S):
    """Sekunden ab ``ab``, bis ``w`` in ``richtung`` mindestens ``schwelle`` erreicht."""
    m = (zeiten >= ab) & (zeiten <= ab + bis_s) & np.isfinite(w) & (richtung * w >= schwelle)
    return float(zeiten[m][0] - ab) if m.any() else None


def drehgrenze_aus_profil(raumfahrt: Path = NAV2_RAUMFAHRT, real: Path = NAV2_REAL):
    """FollowPath.max_angular_accel wie der Regler der Raumfahrt ihn lädt (das
    Profil der Raumfahrt über dem Realprofil); None, wenn nicht lesbar.
    Seit K-6j 20,0; K-6e bis K-6i fuhren mit 2,0 (für sie --drehgrenze 2.0)."""
    try:
        import yaml
    except ImportError:          # pragma: no cover
        return None
    wert = None
    for datei in (real, raumfahrt):
        try:
            daten = yaml.safe_load(Path(datei).read_text(encoding='utf-8')) or {}
            x = daten['controller_server']['ros__parameters']['FollowPath']['max_angular_accel']
            wert = float(x)
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return wert


def geklemmt_je_befehl(t_raw, v_raw, w_raw, odom_e, odom_w, peil_t=(), peil_w=(),
                       klemme=KLEMME_RAD):
    """Je Befehl des Reglers: hat RPP die Drehrate gegen /odom begrenzt?

    RPP (Humble) dreht auf der Stelle mit ±0,2 rad/s (Vorwärtsbefehl 0) und
    begrenzt das auf die Drehrate der letzten empfangenen /odom-Nachricht
    ± ``klemme`` (max_angular_accel / 20 Hz; mit 2,0 also ±0,1 rad/s). Ein
    Befehl genau null (der Halt des controller_server, etwa bei „collision
    ahead“) zählt nie; ist die Grenze größer als KLEMME_WIRKT_BIS, kann sie
    nicht greifen, und kein Befehl zählt. Verglichen wird darum jeder Befehl mit den /odom-Nachrichten,
    die bis zu seinem Empfang ankamen (die letzte, die beiden davor, soweit
    höchstens 0,15 s älter), nach Empfangszeit. Begrenzt heißt: der Befehl
    liegt genau 0,1 rad/s neben einer davon und ist nicht die gewollte
    Drehrate (Vorzeichen des Zielpunkts × 0,2; ohne Zielpunkt: Betrag nicht 0,2)."""
    t_raw = np.asarray(t_raw, dtype=float)
    aus = np.zeros(len(t_raw), dtype=bool)
    if not len(t_raw) or len(odom_e) == 0 or klemme is None or klemme > KLEMME_WIRKT_BIS:
        return aus
    odom_e = np.asarray(odom_e, dtype=float)
    odom_w = np.asarray(odom_w, dtype=float)
    ordnung = np.argsort(odom_e, kind='stable')
    odom_e, odom_w = odom_e[ordnung], odom_w[ordnung]
    peil = halten(peil_t, peil_w, t_raw, 0.15) if len(peil_t) else np.full(len(t_raw), np.nan)
    for i, (t, v, w) in enumerate(zip(t_raw, v_raw, w_raw)):
        if (not (math.isfinite(v) and math.isfinite(w)) or abs(v) >= DREHMODUS_V
                or (w == 0.0 and v == 0.0)):
            continue
        j = int(np.searchsorted(odom_e, t, side='right')) - 1
        nahe = [odom_w[k] for k in range(max(0, j - 2), j + 1) if t - odom_e[k] <= 0.15 or k == j]
        if not any(abs(abs(w - x) - klemme) <= KLEMME_TOL for x in nahe):
            continue
        if math.isfinite(peil[i]):
            aus[i] = abs(w - math.copysign(RPP_DREH_RAD, peil[i])) > 0.005
        else:
            aus[i] = abs(abs(w) - RPP_DREH_RAD) > 0.005
    return aus


def rad_wechsel(zeiten, soll, ist):
    """Richtungswechsel des Sollwerts eines Rads (je ab 3 U/min, die alte
    Richtung höchstens 2 s vorher) und wie lange das Ist (Encoder) braucht,
    bis es mit mindestens dem halben Sollwert in der neuen Richtung läuft
    (Kriterium wie K-6h, hier ab dem Vorzeichenwechsel des Sollwerts).
    Gesucht wird bis 5 s oder bis zum nächsten Wechsel; lag der Sollwert
    kürzer als 1 s in der neuen Richtung, zählt der Wechsel als „zu kurz“.
    Lief das Rad beim Wechsel schon in der neuen Richtung (der Sollwert kehrt
    zur Richtung zurück, in der das Rad noch läuft), musste es nicht umkehren:
    „schon“, ohne Zeit."""
    stellen = []
    letzte_s, letzte_t = 0, None
    for k, x in enumerate(soll):
        if not np.isfinite(x) or abs(x) < SOLL_MIN_RPM:
            continue
        s = 1 if x > 0 else -1
        if letzte_s and s != letzte_s and zeiten[k] - letzte_t <= WECHSEL_ALT_S:
            stellen.append((k, s))
        letzte_s, letzte_t = s, zeiten[k]
    zeiten_s, nie, kurz, schon = [], 0, 0, 0
    schritte = int(round(WECHSEL_BIS_S / KETTE_TAKT_S))
    for i, (k, s) in enumerate(stellen):
        if np.isfinite(ist[k]) and s * ist[k] >= RAD_HALB * abs(soll[k]):
            schon += 1
            continue
        ende = min(stellen[i + 1][0] if i + 1 < len(stellen) else len(zeiten), k + schritte + 1)
        neu = 0
        erreicht = None
        for j in range(k, ende):
            if not (np.isfinite(soll[j]) and s * soll[j] >= SOLL_MIN_RPM):
                continue
            neu += 1
            if np.isfinite(ist[j]) and s * ist[j] >= RAD_HALB * abs(soll[j]):
                erreicht = float(zeiten[j] - zeiten[k])
                break
        if erreicht is not None:
            zeiten_s.append(erreicht)
        elif neu * KETTE_TAKT_S < RAD_KURZ_S:
            kurz += 1
        else:
            nie += 1
    return {'anzahl': len(stellen),
            'median_s': float(np.median(zeiten_s)) if zeiten_s else None,
            'max_s': float(max(zeiten_s)) if zeiten_s else None,
            'nie': nie, 'kurz': kurz, 'schon': schon}


def befehlskette(kette, basis, odom_t, odom_w, tf, voraus, start, ende, odom_empfang=None,
                 klemme=KLEMME_RAD):
    """Auswertung 3 einer Fahrt. ``kette``: {Thema: (t, v, w)}; ``basis``: dict
    mit Listen ``t``, ``cmd_w``, ``soll_l``, ``soll_r``, ``enc_l``, ``enc_r``,
    ``aus``, ``ok`` und ``je_umdrehung``; ``voraus``: (t, x, y) des Zielpunkts
    im Rahmen von Amadeus; ``odom_empfang``: Empfangszeit jeder /odom-Nachricht
    (sonst ihr Zeitstempel). Alle Zeiten im Bezug der Zeitstempel."""
    zeiten = np.arange(start, ende, KETTE_TAKT_S)
    if len(zeiten) < 20 or not any(len(kette.get(k, ((),))[0]) for k in KETTE):
        return None
    w = {}
    for thema in KETTE:
        t_q, v_q, w_q = kette.get(thema, ([], [], []))
        w[thema] = halten(t_q, w_q, zeiten, BEFEHL_ALTER_S)
    t_raw, v_raw_q, _ = kette.get(KETTE[0], ([], [], []))
    v_raw = halten(t_raw, v_raw_q, zeiten, BEFEHL_ALTER_S)
    w_odom = (np.interp(zeiten, odom_t, odom_w, left=np.nan, right=np.nan)
              if len(odom_t) > 1 else np.full(len(zeiten), np.nan))
    lagen = tf.lage(KARTE, BASIS, zeiten)
    gier = lagen[:, 2].copy()
    ok_lage = np.isfinite(gier)
    w_lage = np.full(len(zeiten), np.nan)
    v_lage = np.full(len(zeiten), np.nan)
    if ok_lage.sum() > 5:
        zl = zeiten[ok_lage]
        w_lage[ok_lage] = np.gradient(np.unwrap(gier[ok_lage]), zl)
        v_lage[ok_lage] = np.hypot(np.gradient(lagen[ok_lage, 0], zl),
                                   np.gradient(lagen[ok_lage, 1], zl))
    peil = np.full(len(zeiten), np.nan)
    peil_m = np.full(len(zeiten), np.nan)
    if voraus:
        vt = np.array([v[0] for v in voraus])
        va = np.array([math.atan2(v[2], v[1]) for v in voraus])
        peil = halten(vt, va, zeiten, 0.15)
        peil_m = halten(vt, [math.hypot(v[1], v[2]) for v in voraus], zeiten, 0.15)
    # Am Ende dreht RPP auf die Zielrichtung (Zielpunkt näher als goal_dist_tol)
    am_ziel = np.isfinite(peil_m) & (peil_m < RPP_ZIEL_NAH_M)
    # Basis: Befehl, Soll und Ist je Rad
    bt = basis.get('t', [])
    w_basis = halten(bt, basis.get('cmd_w', []), zeiten, BASIS_ALTER_S)
    soll_l = halten(bt, basis.get('soll_l', []), zeiten, BASIS_ALTER_S)
    soll_r = halten(bt, basis.get('soll_r', []), zeiten, BASIS_ALTER_S)
    je_u = basis.get('je_umdrehung')
    ist_l = encoder_drehzahl(bt, basis.get('enc_l', []), zeiten, je_u)
    ist_r = encoder_drehzahl(bt, basis.get('enc_r', []), zeiten, je_u)
    w_soll = rad_drehrate(soll_l, soll_r)
    w_ist = rad_drehrate(ist_l, ist_r)
    aus = halten(bt, [1.0 if a else 0.0 for a in basis.get('aus', [])], zeiten, BASIS_ALTER_S)
    krank = halten(bt, [0.0 if o in (True, None) else 1.0 for o in basis.get('ok', [])],
                   zeiten, BASIS_ALTER_S)
    raw = w[KETTE[0]]
    # 1) Regler gegen Zielpunkt; begrenzt gegen /odom je Befehl (Empfangszeiten)
    seitlich = (np.isfinite(peil) & (np.abs(peil) > DREH_SCHWELLE_RAD) & np.isfinite(raw)
                & ~am_ziel)
    _, _, w_raw_q = kette.get(KETTE[0], ([], [], []))
    klemme_q = geklemmt_je_befehl(
        t_raw, v_raw_q, w_raw_q, odom_t if odom_empfang is None else odom_empfang, odom_w,
        [v[0] for v in voraus] if voraus else (),
        [math.atan2(v[2], v[1]) for v in voraus] if voraus else (), klemme=klemme)
    geklemmt = halten(t_raw, klemme_q.astype(float), zeiten, BEFEHL_ALTER_S) >= 0.5
    regler = {'proben': int(seitlich.sum()), 'klemme_rad': klemme,
              'am_ziel_s': float((am_ziel & np.isfinite(raw)).sum() * KETTE_TAKT_S)}
    if seitlich.any():
        hin = (np.sign(raw[seitlich]) == np.sign(peil[seitlich])) & (np.abs(raw[seitlich]) >= W_KLEIN)
        null = np.abs(raw[seitlich]) < W_KLEIN
        weg = ~hin & ~null
        regler.update({
            'hin': float(hin.mean()), 'weg': float(weg.mean()), 'null': float(null.mean()),
            'geklemmt': float(geklemmt[seitlich].mean()),
            'weg_geklemmt': (float(geklemmt[seitlich][weg].mean()) if weg.any() else None),
            'voll': float(np.mean(np.abs(np.abs(raw[seitlich]) - RPP_DREH_RAD) <= 0.005)),
            'v_median': float(np.nanmedian(np.abs(v_raw[seitlich])))})
    # 2) Glieder der Kette
    glieder = []
    folge = [(KETTE_NAMEN[t], w[t]) for t in KETTE] + [('Basis', w_basis), ('Sollwert der Räder', w_soll)]
    for (name_o, oben), (name_u, unten) in zip(folge, folge[1:]):
        glieder.append({'von': name_o, 'nach': name_u, **glied_vergleich(oben, unten)})
    glieder.append({'von': 'Sollwert der Räder', 'nach': 'Ist der Räder (Encoder)',
                    **glied_vergleich(w_soll, w_ist)})
    glieder.append({'von': 'Ist der Räder (Encoder)', 'nach': 'Lage',
                    **glied_vergleich(w_ist, w_lage)})
    glieder.append({'von': 'Regler', 'nach': 'Lage', **glied_vergleich(raw, w_lage)})
    # 3) je Rad Soll gegen Ist
    raeder = {}
    for name, soll, ist in (('links', soll_l, ist_l), ('rechts', soll_r, ist_r)):
        m = np.isfinite(soll) & np.isfinite(ist) & (np.abs(soll) >= SOLL_MIN_RPM)
        if m.sum() < 5:
            raeder[name] = {'proben': int(m.sum())}
            continue
        q = ist[m] / soll[m]
        v = verzug(soll, ist, schwelle=SOLL_MIN_RPM)
        raeder[name] = {'proben': int(m.sum()), 'gleich': float(np.mean(q >= 0.2)),
                        'gegen': float(np.mean(q <= -0.2)), 'steht': float(np.mean(np.abs(q) < 0.2)),
                        'verhaeltnis_median': float(np.median(q)),
                        'verzug': v, 'verzug_s': v['s'] if v else None}
    # 4) Wechsel der Drehrichtung im Regler beim Drehen auf der Stelle (RPP:
    #    Vorwärtsbefehl 0; Kurven mit Vorwärtsfahrt kehren kein Rad um): die
    #    alte Richtung höchstens 2 s vorher, die neue hält mindestens zwei
    #    Befehle. Wie lange braucht jedes Glied?
    wechsel = []
    letztes, letzte_t = 0, None
    drehmodus = np.isfinite(v_raw) & (np.abs(v_raw) < 2 * DREHMODUS_V)
    for k, x in enumerate(raw):
        if not drehmodus[k]:
            letztes = 0
            continue
        if not np.isfinite(x) or abs(x) < WECHSEL_W:
            continue
        s = 1 if x > 0 else -1
        haelt = (k + 1 < len(raw) and drehmodus[k + 1] and np.isfinite(raw[k + 1])
                 and s * raw[k + 1] >= WECHSEL_W)
        if letztes and s != letztes and zeiten[k] - letzte_t <= WECHSEL_ALT_S and haelt:
            t0 = float(zeiten[k])
            wechsel.append({'t': t0, 'richtung': s, **{
                name: _erstes_erreichen(zeiten, reihe, t0, s)
                for name, reihe in (('cmd_vel', w[KETTE[-1]]), ('soll', w_soll), ('ist', w_ist),
                                    ('lage', w_lage))}})
        if letztes == 0 or s != letztes and haelt or s == letztes:
            letztes, letzte_t = s, zeiten[k]
    def zusammen(name):
        werte = [x[name] for x in wechsel if x[name] is not None]
        return {'median_s': float(np.median(werte)) if werte else None,
                'max_s': float(max(werte)) if werte else None,
                'nie': sum(1 for x in wechsel if x[name] is None)}
    wechsel_zus = {'anzahl': len(wechsel), **{n: zusammen(n) for n in ('cmd_vel', 'soll', 'ist', 'lage')}}
    for name, soll, ist in (('links', soll_l, ist_l), ('rechts', soll_r, ist_r)):
        raeder.setdefault(name, {})['wechsel'] = rad_wechsel(zeiten, soll, ist)
    # 5) Drehen vom Zielpunkt weg: welches Glied dreht zuerst falsch?
    stelle = np.isfinite(w_lage) & (np.abs(w_lage) >= DREHEN_W) & (v_lage < DREHEN_V)
    falsch = stelle & np.isfinite(peil) & (np.abs(peil) > DREH_SCHWELLE_RAD) \
        & (np.sign(w_lage) != np.sign(peil)) & ~am_ziel
    klassen = {}
    # Die Basis sendet Stopp bei Watchdog (cmd_w bleibt auf dem letzten Befehl)
    # und bei kranken Radsensoren (HOLD; motor_rpm bleibt auf der Anforderung):
    # das zählt vor Soll und Ist der Räder.
    halt_watchdog = np.where(np.isfinite(aus), aus, 0.0) >= 0.5
    halt_hold = np.where(np.isfinite(krank), krank, 0.0) >= 0.5
    pruef = [('Regler', raw), ('Fahrtor', w[KETTE[1]]), ('Glätter', w[KETTE[2]]),
             ('Kollisionsmonitor', w[KETTE[3]]), ('Basis', w_basis),
             ('Basis: Watchdog (Stopp)', halt_watchdog),
             ('Basis: Radsensoren/HOLD (Stopp gesendet)', halt_hold),
             ('Sollwert der Räder', w_soll), ('Ist der Räder', w_ist)]
    zuordnung = np.array([''] * len(zeiten), dtype=object)
    for k in np.flatnonzero(falsch):
        richtung = np.sign(peil[k])
        klasse = 'keines (nur die Lage)'
        for name, reihe in pruef:
            if reihe.dtype == bool:
                if reihe[k]:
                    klasse = name
                    break
                continue
            x = reihe[k]
            if not np.isfinite(x):
                klasse = f'{name}: ohne Daten'
                break
            if not (np.sign(x) == richtung and abs(x) >= W_KLEIN):
                klasse = name
                if name == 'Regler' and geklemmt[k]:
                    klasse = 'Regler, durch die Beschleunigungsgrenze gegen /odom'
                break
        zuordnung[k] = klasse
        klassen[klasse] = klassen.get(klasse, 0.0) + KETTE_TAKT_S
    # 6) Drehphasen auf der Stelle mit den Befehlen
    phasen = []
    k = 0
    while k < len(stelle) and len(phasen) < 12:
        if not stelle[k]:
            k += 1
            continue
        j = k
        while j < len(stelle) and stelle[j]:
            j += 1
        if zeiten[j - 1] - zeiten[k] >= 0.5:
            sl = slice(k, j)
            meist = [z for z in zuordnung[sl] if z]
            phasen.append({
                'dauer_s': float(zeiten[j - 1] - zeiten[k]),
                'drehung_grad': float(np.degrees(np.nansum(w_lage[sl]) * KETTE_TAKT_S)),
                'peil_anfang_grad': (float(np.degrees(peil[k])) if np.isfinite(peil[k]) else None),
                'regler': _median(raw[sl]), 'cmd_vel': _median(w[KETTE[-1]][sl]),
                'soll_raeder': _median(w_soll[sl]), 'ist_raeder': _median(w_ist[sl]),
                'odom': _median(w_odom[sl]),
                'geklemmt': float(np.mean(geklemmt[sl])),
                'falsch_zuerst': (max(set(meist), key=meist.count) if meist else None)})
        k = j
    dauer = float(len(zeiten) * KETTE_TAKT_S)
    return {
        'regler': regler, 'glieder': glieder, 'raeder': raeder, 'wechsel': wechsel_zus,
        'falsch_s': float(falsch.sum() * KETTE_TAKT_S),
        'seitlich_stelle_s': float((stelle & np.isfinite(peil) & ~am_ziel
                                    & (np.abs(peil) > DREH_SCHWELLE_RAD)).sum() * KETTE_TAKT_S),
        'falsch_klassen': klassen, 'phasen': phasen,
        'basis': {'proben': len(bt), 'aus_s': float(np.nansum(aus) * KETTE_TAKT_S),
                  'krank_s': float(np.nansum(krank) * KETTE_TAKT_S), 'dauer_s': dauer,
                  'je_umdrehung': je_u},
        'ohne_befehl_s': {KETTE_NAMEN[t]: float(np.isnan(w[t]).sum() * KETTE_TAKT_S) for t in KETTE},
    }


def _klemme_wirkt(klemme) -> bool:
    return klemme is not None and klemme <= KLEMME_WIRKT_BIS


def _median(reihe):
    reihe = np.asarray(reihe, dtype=float)
    reihe = reihe[np.isfinite(reihe)]
    return float(np.median(reihe)) if len(reihe) else None


def _rad_s(wert) -> str:
    return '–' if wert is None else f"{wert:+.2f}".replace('.', ',')


def kette_zeilen(k) -> list:
    if not k:
        return ['  Befehlskette: keine Fahrbefehle aufgezeichnet']
    z = ['  Befehlskette (Auswertung 3, je 0,05 s; Drehrate + links):']
    r = k['regler']
    if r.get('proben'):
        z.append(f"    Regler (RPP, /cmd_vel_nav_raw) bei Zielpunkt über 20° seitlich ({r['proben']} "
                 f"Proben): dreht zum Zielpunkt {prozent(r['hin'], 1)}, davon weg "
                 f"{prozent(r['weg'], 1)}, kein Drehbefehl {prozent(r['null'], 1)}; volle "
                 f"Drehrate 0,2 rad/s {prozent(r['voll'], 1)}; "
                 + (f"durch die Beschleunigungsgrenze gegen /odom begrenzt "
                    f"{prozent(r['geklemmt'], 1)}"
                    + (f" (unter „davon weg“: {prozent(r['weg_geklemmt'], 1)})"
                       if r.get('weg_geklemmt') is not None else '')
                    if _klemme_wirkt(r.get('klemme_rad', KLEMME_RAD))
                    else f"Beschleunigungsgrenze ±{komma(r.get('klemme_rad'), 2)} rad/s je Takt "
                         f"(kann nicht greifen)")
                 + f"; vorwärts dabei Median {komma(r['v_median'], 3)} m/s; nicht gezählt: "
                 f"Zielpunkt näher als {komma(RPP_ZIEL_NAH_M, 2)} m (RPP dreht dann auf die "
                 f"Zielrichtung) "
                 f"{komma(r['am_ziel_s'], 1)} s")
    else:
        z.append('    Regler: kein Zielpunkt über 20° seitlich')
    teile = []
    for g in k['glieder']:
        if not g.get('proben'):
            teile.append(f"{g['von']} -> {g['nach']}: –")
            continue
        teile.append(f"{g['von']} -> {g['nach']}: gleich {prozent(g['gleich'], 1)}, null "
                     f"{prozent(g['null'], 1)}, gegen {prozent(g['gegen'], 1)}, "
                     f"{verzug_text(g.get('verzug'))}")
    z.append('    Kette (Vorzeichen des Drehbefehls, wo das obere Glied dreht):')
    z.extend(f'      {t}' for t in teile)
    o = k['ohne_befehl_s']
    z.append('    Ohne Befehl (älter als 0,3 s): ' + ', '.join(f"{n} {komma(s, 1)} s" for n, s in o.items()))
    for name, rad in k['raeder'].items():
        if rad.get('proben', 0) < 5:
            z.append(f"    Rad {name}: zu wenig Proben mit Sollwert")
        else:
            z.append(f"    Rad {name} (Soll ab 3 U/min, Ist aus dem Encoder, {rad['proben']} Proben): "
                     f"gleiche Richtung {prozent(rad['gleich'], 1)}, Gegenrichtung "
                     f"{prozent(rad['gegen'], 1)}, steht {prozent(rad['steht'], 1)}; Ist/Soll Median "
                     f"{komma(rad['verhaeltnis_median'])}; {verzug_text(rad.get('verzug'))}")
        rw = rad.get('wechsel')
        if rw is not None:
            z.append(f"    Rad {name}, Richtungswechsel des Sollwerts: {rw['anzahl']}"
                     + (f"; bis das Ist mit mindestens dem halben Sollwert in der neuen Richtung "
                        f"läuft: Median {komma(rw['median_s'], 2)} s, längste {komma(rw['max_s'], 2)} s, "
                        f"nie (5 s) {rw['nie']}, Sollwert zu kurz in der neuen Richtung {rw['kurz']}, "
                        f"Rad lief schon in der neuen Richtung {rw['schon']}"
                        if rw['anzahl'] else ''))
    w = k['wechsel']
    if w['anzahl']:
        def t(x):
            return (f"Median {komma(x['median_s'], 2)} s, längste {komma(x['max_s'], 2)} s"
                    + (f", nie (5 s) {x['nie']}" if x['nie'] else ''))
        z.append(f"    Wechsel der Drehrichtung im Regler (auf der Stelle): {w['anzahl']}; bis /cmd_vel {t(w['cmd_vel'])}; "
                 f"bis Sollwert der Räder {t(w['soll'])}; bis Ist der Räder {t(w['ist'])}; bis zur "
                 f"Lage {t(w['lage'])}")
    else:
        z.append('    Wechsel der Drehrichtung im Regler (auf der Stelle): keiner')
    z.append(f"    Drehen auf der Stelle vom Zielpunkt weg (Zielpunkt über 20° seitlich, "
             f"weiter als {komma(RPP_ZIEL_NAH_M, 2)} m): "
             f"{komma(k['falsch_s'], 1)} s von {komma(k['seitlich_stelle_s'], 1)} s")
    z.append('    erstes Glied, das dabei nicht zum Zielpunkt dreht: ' + (', '.join(
        f"{n} {komma(s, 1)} s" for n, s in sorted(k['falsch_klassen'].items(),
                                                 key=lambda kv: -kv[1]))
        if k['falsch_klassen'] else 'keines (0,0 s)'))
    if not k['phasen']:
        z.append('    Drehphasen auf der Stelle ab 0,5 s: keine')
    for i, p in enumerate(k['phasen'], 1):
        z.append(f"    Phase {i}: {komma(p['dauer_s'], 1)} s, {komma(p['drehung_grad'], 0)}°; Zielpunkt "
                 f"zu Beginn {komma(p['peil_anfang_grad'], 0)}°; Median rad/s: Regler "
                 f"{_rad_s(p['regler'])}, /cmd_vel {_rad_s(p['cmd_vel'])}, Soll Räder "
                 f"{_rad_s(p['soll_raeder'])}, Ist Räder {_rad_s(p['ist_raeder'])}, /odom "
                 f"{_rad_s(p['odom'])}; begrenzt {prozent(p['geklemmt'], 1)}; zuerst falsch: "
                 f"{p['falsch_zuerst'] or '–'}")
    b = k['basis']
    z.append(f"    Basis: {b['proben']} Zustände, Watchdog (timed_out) {komma(b['aus_s'], 1)} s, "
             f"Radsensoren nicht gesund {komma(b['krank_s'], 1)} s von {komma(b['dauer_s'], 0)} s; "
             f"Encoder je Umdrehung {komma(b['je_umdrehung'], 0)}")
    return z


def weg_form(xy, kosten=None):
    """Form eines Wegs, nur relativ: Länge, Luftlinie, Knicke (Richtungsänderung
    auf 0,2 m), Umkehren, und – mit einem Kostenkartenbild zur Planzeit – der
    Abstand der Wegpunkte zur nächsten tödlichen Zelle."""
    if xy is None or len(xy) < 3:
        return None
    seg = np.hypot(np.diff(xy[:, 0]), np.diff(xy[:, 1]))
    bogen = np.concatenate([[0.0], np.cumsum(seg)])
    knicke = []
    for i in range(len(xy)):
        j = int(np.searchsorted(bogen, bogen[i] + 0.1))
        k = int(np.searchsorted(bogen, bogen[i] + 0.2))
        if k >= len(xy):
            break
        h1 = math.atan2(xy[j, 1] - xy[i, 1], xy[j, 0] - xy[i, 0])
        h2 = math.atan2(xy[k, 1] - xy[j, 1], xy[k, 0] - xy[j, 0])
        knicke.append(abs(float(winkel_norm(h2 - h1))))
    knicke = np.array(knicke) if knicke else np.zeros(1)
    ueber45 = knicke > math.radians(45)
    form = {'laenge_m': float(bogen[-1]),
            'luftlinie_m': float(math.hypot(xy[-1, 0] - xy[0, 0], xy[-1, 1] - xy[0, 1])),
            'knick_max_grad': float(np.degrees(knicke.max())),
            'knicke_45': int(np.sum(ueber45[1:] & ~ueber45[:-1]) + (1 if ueber45[0] else 0)),
            'umkehren': int(np.sum(knicke > math.radians(120)) > 0)}
    if kosten is not None:
        try:
            from scipy.ndimage import distance_transform_edt
            feld = distance_transform_edt(kosten.feld != KOSTEN_TOEDLICH) * kosten.aufloesung
            mx, my, drin = kosten.zellen(xy)
            werte = feld[my[drin], mx[drin]]
            if len(werte):
                form['hindernis_median_m'] = float(np.median(werte))
                form['hindernis_min_m'] = float(np.min(werte))
                form['in_polsterung_anteil'] = float(np.mean(kosten.feld[my[drin], mx[drin]] >= 50))
        except ImportError:
            pass
    return form


def weg_zeile(w) -> str:
    if not w:
        return '  Form des Wegs: –'
    z = (f"  Form des Wegs: {komma(w['laenge_m'])} m lang (Luftlinie {komma(w['luftlinie_m'])} m), "
         f"stärkster Knick {komma(w['knick_max_grad'], 0)}° auf 0,2 m, Knicke über 45°: "
         f"{w['knicke_45']}, Umkehr über 120°: {'ja' if w['umkehren'] else 'nein'}")
    if 'hindernis_median_m' in w:
        z += (f"; Abstand zur nächsten tödlichen Zelle (Kostenkarte zur Planzeit): Median "
              f"{komma(w['hindernis_median_m'])} m, kleinster {komma(w['hindernis_min_m'])} m, "
              f"Wegpunkte in der Polsterung (Kosten ab 50) {prozent(w['in_polsterung_anteil'], 1)}")
    return z


def bahn_zeilen(b) -> list:
    if not b:
        return ['  Bahn: zu wenig Daten']
    z = [f"  Bahn: Abstand zum Weg Median {komma(b['weg_median_cm'], 1)} cm, 95 % "
         f"{komma(b['weg_95_cm'], 1)} cm, höchstens {komma(b['weg_max_cm'], 1)} cm; dem Ziel am "
         f"nächsten {komma(b['ziel_naechst_cm'], 0)} cm; näher als 0,4 m {b['ziel_04_eintritte']}-mal "
         f"gekommen ({komma(b['ziel_04_s'], 0)} s), näher als 0,15 m {b['ziel_tol_eintritte']}-mal; "
         f"am Ende {komma(b['ende_ziel_cm'], 0)} cm vom Ziel, Blick "
         f"{komma(b['ende_gier_grad'], 0)}° neben der Zielrichtung"]
    teile = []
    for x in b['bereiche']:
        teile.append(f"{x['name']}: {komma(x['drehen_grad'], 0)}° in {komma(x['drehen_s'], 0)} s "
                     f"von {komma(x['zeit_s'], 0)} s, Zielpunkt hinten "
                     f"{prozent(x['hinten_anteil'] or 0, 1) if x['hinten_anteil'] is not None else '–'}")
    z.append('  Drehen auf der Stelle nach Abstand zum Ziel (aus der Lage): ' + '; '.join(teile))
    if b.get('gegen_weg_anteil') is not None:
        z.append(f"  Blick mehr als 90° gegen die Richtung des Wegs (an der nächsten Stelle): "
                 f"{prozent(b['gegen_weg_anteil'], 1)} der Zeit")
    if b.get('phasen'):
        z.append(f"  Drehphasen auf der Stelle (ab 0,5 s): {b['phasen']}, je Phase Median "
                 f"{komma(b['phase_median_grad'], 0)}°, längste {komma(b['phase_max_grad'], 0)}°; "
                 f"Zielpunkt zu Beginn Median {komma(b['phase_anfang_peil_median_grad'], 0)}° neben "
                 f"dem Blick, {b['phasen_anfang_hinten']}-mal hinter Amadeus")
        for i, p in enumerate(b.get('phasen_einzeln') or [], 1):
            z.append(f"    Phase {i}: {komma(p['dauer_s'], 1)} s, {komma(p['drehung_grad'], 0)}° "
                     f"(+ links); Zielpunkt 1 s vorher {komma(p['peil_vorher_grad'], 0)}°, zu Beginn "
                     f"{komma(p['peil_anfang_grad'], 0)}°; Weg {komma(p['weg_abstand_cm'], 0)} cm "
                     f"daneben, Richtung des Wegs {komma(p['weg_richtung_grad'], 0)}° zum Blick; "
                     f"Ziel {komma(p['ziel_m'])} m entfernt")
    z.append(f"  Beim Drehen auf der Stelle mit Zielpunkt über 20° seitlich ({b['seitlich_proben']} "
             f"Proben) dreht Amadeus zum Zielpunkt hin: "
             f"{prozent(b['zum_zielpunkt_hin'] or 0, 1) if b['zum_zielpunkt_hin'] is not None else '–'}"
             f"; Zielpunkt sprang über 90°: {b['zielpunkt_spruenge']}-mal")
    o = b.get('odometrie')
    if o:
        z.append(f"  Drehrate der Odometrie (/odom) gegen die Lage: Vorzeichen gleich "
                 f"{prozent(o['vorzeichen_gleich'], 1)}, Verhältnis {komma(o['verhaeltnis'])}, "
                 f"Verzug {komma(o['verzug_s'])} s (Übereinstimmung {komma(o['korrelation'])})")
    return z


def passung_je_zustand(pass_werte, zustaende, start=-math.inf, ende=math.inf):
    """Mediane der Passung und der neuen Punkte je Bewegungszustand."""
    werte = {'stehen': [], 'drehen': [], 'fahren': []}
    neu = {'stehen': [], 'drehen': [], 'fahren': []}
    for (t, med, n_neu), zs in zip(pass_werte, zustaende):
        if start <= t <= ende and zs in werte:
            if med is not None:
                werte[zs].append(med)
            neu[zs].append(n_neu)
    return {**{f'{k}_cm': (float(np.median(v)) * 100 if v else None) for k, v in werte.items()},
            **{f'neu_{k}': (float(np.median(v)) if v else None) for k, v in neu.items()},
            **{f'scans_{k}': len(v) for k, v in neu.items()}}


def passung_zeile(p) -> str:
    return (f"stehen {komma(p['stehen_cm'], 1)} cm, drehen {komma(p['drehen_cm'], 1)} cm, "
            f"fahren {komma(p['fahren_cm'], 1)} cm; neue Punkte je Scan (über 10 cm von der "
            f"Karte, bis 2,5 m): stehen {komma(p['neu_stehen'], 0)}, drehen "
            f"{komma(p['neu_drehen'], 0)}, fahren {komma(p['neu_fahren'], 0)}")


# --- Bericht ----------------------------------------------------------------

# --- Auswertung 4: Stand an Hindernissen, Passung über die Zeit, „kein Weg“ ----
#
# Fragen nach K-6j (11.12.2026): Wie stand Amadeus, als der Regler an der
# Küchentür „collision ahead“ meldete? Ab wann passte der Laser nicht mehr zur
# Karte (Versetzen von Hand), und wie gut passt er in guten Fahrten? War die
# Kostenkarte bei „kein Weg“ wirklich zu, und lag es an der Karte oder an
# Lasermarken? Alles nur aus der Aufzeichnung; Abstände im Rahmen von Amadeus,
# keine Lagen auf der Karte.

# Gepolsterte Kontur der lokalen Kostenkarte (nav2_params_real.yaml: footprint
# x -0,11..0,31, y ±0,23, footprint_padding 0,02): hinten, vorn, halbe Breite [m]
KONTUR_RECHTECK = (-0.13, 0.33, 0.25)
SAUM_M = 0.05              # eine Zelle der lokalen Kostenkarte (resolution 0,05)
# StopVorne (kollisionsmonitor_raumfahrt.yaml): x von, bis, halbe Breite [m]; hält ab 4 Punkten
HALTEBEREICH = (0.31, 0.43, 0.25)
HALT_AB_PUNKTEN = 4
DURCHGANG_BIS_M = 0.30     # seitlicher Abstand je Seite, bis zu dem es als Durchgang zählt
STAND_ENDE_S = 1.0         # „am Ende“: Zählwerte über die letzte Sekunde der Fahrt
TREFFER_FENSTER_S = 2.0    # gleitendes Mittel der Wandtrefferquote
PAUSE_AB_S = 2.0           # Pausen zwischen Fahrten erst ab dieser Dauer berichten
PAUSE_RAND_S = (0.5, 0.2)  # so viel am Anfang und am Ende einer Pause zählt nicht mit
PLAN_TOLERANZ_M = 0.3      # GridBased tolerance (nav2_params_real.yaml)
PLANER_RADIUS_M = 0.28     # global_costmap robot_radius
# Nav2 macht aus robot_radius ein 16-Eck; gesperrt (253, im Bild 99) ist eine
# Zelle bis zum Inkreis dieses Vielecks von der nächsten tödlichen Zellmitte
PLANER_INKREIS_M = PLANER_RADIUS_M * math.cos(math.pi / 16)
START_GRENZE = 0.85        # minimum_endpoint_ratio des Starts (localization_guard)
OHNE_BEFEHL_UM_S = 0.5     # so nah an einem Fahrbefehl ≠ 0 zählt Bewegung nicht als „ohne Befehl“
NAVFN_PAAR_S = 0.5         # NavFn-Fehlerzeile so kurz vor dem „kein Weg“ gehört dazu
SPERRE_MARKEN_UM_M = 0.30  # Marken bis so weit vom Rand der Sperre zählen als Ursache
ORTE = ('Seite', 'Vorderecke', 'vorn', 'Heckecke', 'hinten')
# „kein Weg“ des Planers: Humble „… failed to generate a valid path to (x, y)“,
# Jazzy „… failed to plan from (x, y) to (x, y): …“; das Ziel ist das letzte Zahlenpaar
KEIN_WEG_TEXTE = ('failed to generate a valid path to', 'failed to plan from')
LOG_MUSTER = (('kollision', 'detected collision ahead'),
              ('geduld', 'Controller patience exceeded'),
              ('kein_weg', KEIN_WEG_TEXTE),
              ('navfn', 'legal potential was found'),
              ('halt', 'Robot to stop due to'))
LOG_INFO = ('Robot to stop due to',)          # INFO-Zeilen, die mitgelesen werden
WAECHTER = 'localization_guard'
ZIEL_IM_TEXT = re.compile(r'\((-?\d+(?:\.\d+)?), (-?\d+(?:\.\d+)?)\)')


def _ort(x: float, y: float, rechteck=KONTUR_RECHTECK) -> int:
    xh, xv, hb = rechteck
    if x > xv:
        return 2 if abs(y) <= hb else 1
    if x < xh:
        return 4 if abs(y) <= hb else 3
    return 0


def kontur_abstand(punkte, rechteck=KONTUR_RECHTECK, halt=HALTEBEREICH) -> tuple:
    """Laserpunkte im Rahmen von Amadeus gegen die gepolsterte Kontur.

    Liefert (links, ort, x, rechts, ort, x, seite_links, seite_rechts, vorn,
    in_kontur, im_saum, im_haltebereich): je Seite (y >= 0 links) den kleinsten
    Abstand eines Punkts außerhalb der Kontur, wo er liegt (ORTE) und wie weit
    vor der Achse; ``seite_*`` nur Punkte neben dem Aufbau (Breite eines
    Durchgangs); ``vorn`` gerade voraus; dazu Zählwerte. Fehlendes ist nan.
    """
    nan = math.nan
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    if len(p) == 0:
        return (nan, -1, nan, nan, -1, nan, nan, nan, nan, 0, 0, 0)
    xh, xv, hb = rechteck
    x, y = p[:, 0], p[:, 1]
    dx = np.maximum(np.maximum(xh - x, x - xv), 0.0)
    dy = np.maximum(np.abs(y) - hb, 0.0)
    d = np.hypot(dx, dy)
    innen = d <= 0.0
    aus = []
    for seite in (y >= 0, y < 0):
        wahl = np.flatnonzero(seite & ~innen)
        if len(wahl):
            i = int(wahl[np.argmin(d[wahl])])
            aus += [float(d[i]), _ort(x[i], y[i], rechteck), float(x[i])]
        else:
            aus += [nan, -1, nan]
    for seite in (y >= 0, y < 0):
        neben = seite & (x >= xh) & (x <= xv) & (np.abs(y) > hb)
        aus.append(float(np.min(np.abs(y[neben]) - hb)) if neben.any() else nan)
    davor = (x > xv) & (np.abs(y) <= hb)
    aus.append(float(np.min(x[davor] - xv)) if davor.any() else nan)
    aus += [int(innen.sum()), int(((d > 0.0) & (d <= SAUM_M)).sum()),
            int(((x >= halt[0]) & (x <= halt[1]) & (np.abs(y) <= halt[2])).sum())]
    return tuple(aus)


STAND_SPALTEN = ('t', 'links', 'ort_l', 'x_l', 'rechts', 'ort_r', 'x_r', 'seite_l', 'seite_r',
                 'vorn', 'kontur', 'saum', 'halt')


def stand_feld(zeilen) -> dict:
    """Liste von (t,) + kontur_abstand(...) als Spalten."""
    a = np.asarray(zeilen, dtype=float).reshape(-1, len(STAND_SPALTEN))
    ordnung = np.argsort(a[:, 0], kind='stable')
    return {name: a[ordnung, i] for i, name in enumerate(STAND_SPALTEN)}


def _seite(st, i, seite):
    k = 'l' if seite == 'links' else 'r'
    d = st[seite][i]
    if not math.isfinite(d):
        return None
    return {'abstand_m': float(d), 'ort': ORTE[int(st['ort_' + k][i])],
            'vor_achse_m': float(st['x_' + k][i])}


def stand_auswerten(st, start, ende) -> dict | None:
    """Stand an Hindernissen in einer Fahrt: am Ende, an der engsten Stelle,
    kleinster Abstand, und wie lange Punkte in Kontur, Saum und Haltebereich lagen."""
    if st is None or len(st['t']) == 0:
        return None
    t = st['t']
    wahl = np.flatnonzero((t >= start) & (t <= ende))
    if len(wahl) < 2:
        return None
    takt = float(np.median(np.diff(t[wahl])))
    letzter = int(wahl[-1])
    zuletzt = wahl[t[wahl] >= t[letzter] - STAND_ENDE_S]
    aus = {'ende': {'links': _seite(st, letzter, 'links'), 'rechts': _seite(st, letzter, 'rechts'),
                    'vorn_m': float(st['vorn'][letzter]) if math.isfinite(st['vorn'][letzter]) else None,
                    'in_kontur': int(np.max(st['kontur'][zuletzt])),
                    'im_saum': int(np.max(st['saum'][zuletzt])),
                    'halt': int(np.max(st['halt'][zuletzt]))},
           'saum_s': float(np.sum(st['saum'][wahl] > 0) * takt),
           'kontur_s': float(np.sum(st['kontur'][wahl] > 0) * takt),
           'halt_s': float(np.sum(st['halt'][wahl] >= HALT_AB_PUNKTEN) * takt),
           'engste': None, 'kleinster': None}
    beide = wahl[np.isfinite(st['seite_l'][wahl]) & np.isfinite(st['seite_r'][wahl])]
    beide = beide[(st['seite_l'][beide] <= DURCHGANG_BIS_M) & (st['seite_r'][beide] <= DURCHGANG_BIS_M)]
    if len(beide):
        i = int(beide[np.argmin(st['seite_l'][beide] + st['seite_r'][beide])])
        aus['engste'] = {'links_m': float(st['seite_l'][i]), 'rechts_m': float(st['seite_r'][i]),
                         'breite_m': float(st['seite_l'][i] + st['seite_r'][i]
                                           + 2 * KONTUR_RECHTECK[2]),
                         'nach_s': float(t[i] - start), 'scans': int(len(beide))}
    nah = np.fmin(st['links'][wahl], st['rechts'][wahl])
    if np.isfinite(nah).any():
        i = int(wahl[np.nanargmin(nah)])
        # nan-sicher: fehlt eine Seite (kein Punkt in Reichweite), zählt die andere
        seite = ('rechts' if not math.isfinite(st['links'][i])
                 or st['rechts'][i] < st['links'][i] else 'links')
        aus['kleinster'] = dict(_seite(st, i, seite), seite=seite, nach_s=float(t[i] - start))
    return aus


def treffer_auswerten(tr_t, tr_q, start, ende, fenster=TREFFER_FENSTER_S) -> dict | None:
    """Wandtrefferquote in einem Zeitraum: Anteil aller gültigen Laserpunkte,
    die höchstens 15 cm von einer belegten Kartenzelle liegen (Punkte außerhalb
    der Karte zählen als Fehltreffer, wie beim Vollscan-Abgleich). Median,
    5-%-Wert, das schlechteste gleitende Mittel über ``fenster`` und wie lange
    dieses Mittel unter der Grenze des Starts (START_GRENZE) lag."""
    wahl = (tr_t >= start) & (tr_t <= ende)
    t, q = tr_t[wahl], tr_q[wahl]
    if len(q) < 5:
        return None
    takt = float(np.median(np.diff(t)))
    n = max(1, int(round(fenster / takt))) if takt > 0 else 1
    if len(q) >= n:
        gleitend, zeit = np.convolve(q, np.ones(n) / n, mode='valid'), t[n - 1:]
    else:
        gleitend, zeit = np.array([q.mean()]), t[-1:]
    unter = gleitend < START_GRENZE
    return {'scans': int(len(q)), 'median': float(np.median(q)),
            'p05': float(np.percentile(q, 5)), 'schlechteste': float(gleitend.min()),
            'unter_s': float(unter.sum() * takt),
            'erst_nach_s': float(zeit[np.argmax(unter)] - t[0]) if unter.any() else None}


def wandtreffer(punkte_karte, karte: KartenAbstand) -> float | None:
    """Anteil der Laserpunkte höchstens 15 cm von einer belegten Kartenzelle.
    Punkte außerhalb der Karte zählen als Fehltreffer und bleiben im Nenner,
    wie in global_scan_matcher.MapScorer.score. None unter 20 Punkten."""
    if len(punkte_karte) < 20:
        return None
    d = np.nan_to_num(karte.abstand(punkte_karte), nan=np.inf)
    return float(np.mean(d <= WAND_TREFFER_BIS_M))


def bewegung_ohne_befehl(t, v, w, befehl_t, start, ende, um_s=OHNE_BEFEHL_UM_S) -> dict | None:
    """Weg und Drehung laut Odometrie, nur aus Abtastwerten über dem Totband
    (STEHEN_V, STEHEN_W; Rauschen und Restfehler des Kreisels zählen nicht)
    und nur, wo im Umkreis von ``um_s`` kein Fahrbefehl ≠ 0 lag: von Hand
    gedreht oder geschoben. Reines Verschieben mit stehenden Rädern sieht die
    Odometrie nicht."""
    t, v, w = (np.asarray(a, dtype=float) for a in (t, v, w))
    wahl = (t >= start) & (t <= ende)
    t, v, w = t[wahl], v[wahl], w[wahl]
    if len(t) < 2:
        return None
    dt = np.minimum(np.diff(t), 0.5)
    t, v, w = t[:-1], v[:-1], w[:-1]
    b = np.sort(np.asarray(befehl_t, dtype=float))
    if len(b):
        k = np.searchsorted(b, t)
        davor = np.abs(t - b[np.clip(k - 1, 0, len(b) - 1)])
        danach = np.abs(b[np.clip(k, 0, len(b) - 1)] - t)
        ruhig = np.minimum(davor, danach) > um_s
    else:
        ruhig = np.ones(len(t), dtype=bool)
    fahrt = (np.abs(v) >= STEHEN_V) & ruhig
    dreht = (np.abs(w) >= STEHEN_W) & ruhig
    return {'weg_m': float(np.sum(np.abs(v[fahrt]) * dt[fahrt])),
            'drehung_grad': float(np.degrees(np.sum(np.abs(w[dreht]) * dt[dreht]))),
            'dauer_s': float(dt[fahrt | dreht].sum())}


def _zelle_rund(bild: Gitter, xy):
    """Zelle wie NavfnPlanner::worldToMap (Humble): gerundet, nicht
    abgeschnitten wie in der Kostenkarte selbst. None außerhalb."""
    mx = int(math.floor((xy[0] - bild.ox) / bild.aufloesung + 0.5))
    my = int(math.floor((xy[1] - bild.oy) / bild.aufloesung + 0.5))
    return (mx, my) if 0 <= mx < bild.breite and 0 <= my < bild.hoehe else None


def _zielzellen(bild: Gitter, ziel, toleranz=PLAN_TOLERANZ_M) -> list:
    """Zellen, die NavFn um das Ziel probiert: ein Quadrat ± Toleranz in
    Schritten der Auflösung, jede Probe gerundet."""
    n = int(math.floor(2 * toleranz / bild.aufloesung + 1e-9)) + 1
    zellen = set()
    for iy in range(n):
        for ix in range(n):
            z = _zelle_rund(bild, (ziel[0] - toleranz + ix * bild.aufloesung,
                                   ziel[1] - toleranz + iy * bild.aufloesung))
            if z is not None:
                zellen.add(z)
    return sorted(zellen)


def _verbindung(frei, bild: Gitter, lage, ziel):
    """(Klasse, Nummernfeld der freien Bereiche, Nummern am Start, Zielzellen).

    Wie NavFn (Humble) rechnet: Die Zelle von Amadeus wird freigesetzt, die
    Ausbreitung beginnt bei ihren vier Nachbarn und läuft über freie Zellen
    (Kosten unter 253, nicht unbekannt) mit vier Nachbarn; das Ziel gilt als
    erreicht, wenn eine der Zielzellen ein Potential hat."""
    from scipy.ndimage import label
    marken, _ = label(frei)                    # 4er-Nachbarschaft
    start = _zelle_rund(bild, lage[:2])
    ziele = _zielzellen(bild, ziel)
    am_start = set()
    if start is not None:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = start[0] + dx, start[1] + dy
            if 0 <= x < bild.breite and 0 <= y < bild.hoehe and frei[y, x]:
                am_start.add(int(marken[y, x]))
    am_ziel = {int(marken[y, x]) for x, y in ziele if frei[y, x]}
    if start is not None and start in ziele and (am_start or frei[start[1], start[0]]):
        klasse = 'verbunden'                   # Amadeus steht schon in der Toleranz
    elif not am_ziel:
        klasse = 'Ziel gesperrt'
    elif not am_start:
        klasse = 'Start gesperrt'
    elif am_start & am_ziel:
        klasse = 'verbunden'
    else:
        klasse = 'getrennt'
    return klasse, marken, am_start, ziele


def kein_weg_befund(bild: Gitter, abstand: KartenAbstand, lage, ziel) -> dict:
    """Ein „kein Weg“ des Planers gegen ein Kostenkartenbild.

    ``bild``: verbunden (die Kostenkarte war offen, der Planer scheiterte
    trotzdem), getrennt, Start gesperrt, Ziel gesperrt. ``karte``: dasselbe für
    die gespeicherte Karte allein, gepolstert wie die Kostenkarte (Inkreis des
    Planerradius, unbekannt gesperrt). War die Karte allein offen, sperrten
    Marken des Lasers. Gesucht wird dann **die Sperre, die Amadeus vom Rest
    trennt**: zusammenhängende Stücke aus Zellen, die laut Karte frei und im
    Bild gesperrt sind und die sowohl an den Bereich von Amadeus als auch an
    einen anderen freien Bereich grenzen (ein Streifen vor einer Wand, die
    der Laser eine Zelle versetzt sieht, grenzt nur an einen Bereich und
    zählt nicht). ``sperre_m``: Abstand dieser Stücke zu Amadeus;
    ``marken_karte_m``: Abstand der tödlichen Zellen dort zur Karte.
    """
    try:
        from scipy.ndimage import binary_dilation, distance_transform_edt, label
    except ImportError:
        return {'bild': 'nicht berechnet (scipy fehlt)'}
    frei = (bild.feld >= 0) & (bild.feld < KOSTEN_SPERRE[0])
    klasse, marken, am_start, ziele = _verbindung(frei, bild, lage, ziel)
    aus = {'bild': klasse}
    karte = abstand.karte
    gleich = (karte.feld.shape == bild.feld.shape and abs(karte.aufloesung - bild.aufloesung) < 1e-6
              and abs(karte.ox - bild.ox) < 1e-6 and abs(karte.oy - bild.oy) < 1e-6)
    if klasse == 'verbunden' or not gleich:
        if not gleich:
            aus['karte'] = 'nicht vergleichbar (anderes Raster)'
        return aus
    frei_k = (karte.feld >= 0) & (karte.feld < KARTE_BELEGT) & (abstand.feld > PLANER_INKREIS_M)
    aus['karte'] = _verbindung(frei_k, bild, lage, ziel)[0]
    if aus['karte'] != 'verbunden':
        return aus
    acht = np.ones((3, 3), dtype=bool)
    zu = frei_k & ~frei                         # laut Karte frei, im Bild gesperrt
    stuecke, _ = label(zu, structure=acht)
    bereich = np.isin(marken, list(am_start)) if am_start else np.zeros(frei.shape, dtype=bool)
    start = _zelle_rund(bild, lage[:2])
    if start is not None:
        bereich[start[1], start[0]] = True
    kandidaten = set(np.unique(stuecke[binary_dilation(bereich, structure=acht) & zu]).tolist()) - {0}
    if klasse == 'Ziel gesperrt':               # die Sperre liegt am Ziel
        kandidaten = {int(stuecke[y, x]) for x, y in ziele if zu[y, x]}
    trennend = np.zeros(frei.shape, dtype=bool)
    for nr in sorted(kandidaten):
        stueck = stuecke == nr
        if klasse != 'Ziel gesperrt':
            nachbarn = set(np.unique(marken[binary_dilation(stueck, structure=acht) & frei]).tolist())
            if not (nachbarn - am_start - {0}):
                continue                        # grenzt nur an den Bereich von Amadeus
        trennend |= stueck
    if not trennend.any():
        return aus
    ty, tx = np.nonzero(trennend)
    mitte = bild.mitte(tx, ty)
    aus['sperre_m'] = float(np.min(np.hypot(mitte[:, 0] - lage[0], mitte[:, 1] - lage[1])))
    marke = (bild.feld >= KOSTEN_TOEDLICH) & (karte.feld < KARTE_BELEGT)
    nah = marke & (distance_transform_edt(~trennend) * bild.aufloesung <= SPERRE_MARKEN_UM_M)
    if nah.any():
        aus['marken'] = int(nah.sum())
        aus['marken_karte_m'] = float(np.median(abstand.feld[nah]))
        aus['marken_karte_max_m'] = float(np.max(abstand.feld[nah]))
    return aus


# Grenzen des Wächters und des Starts für einen Vollscan-Treffer
# (localization_guard.py, global_scan_localizer.py)
VOLLSCAN_GRENZEN = {'minimum_score': 0.85, 'minimum_endpoint_ratio': 0.85,
                    'minimum_score_ratio': 1.15}
VOLLSCAN_EINIG = {'maximum_position_error_m': 0.20, 'maximum_yaw_error_rad': math.radians(8.0)}
VOLLSCAN_PUNKTE = 400          # minimum_scan_points
VOLLSCAN_ABSTAND_S = 2.0       # retry_interval_s: zweiter Scan so viel früher
VOLLSCAN_SUCHFENSTER_S = 0.6   # Scan höchstens so weit vom gewünschten Zeitpunkt
VOLLSCAN_FREIRAUM_M = 0.40     # global_scan_matcher.ROBOT_CLEARANCE_M


def vollscan_suche(karte: Gitter, scans, laser_in_basis, lage, speicher=None) -> dict:
    """Die globale Suche des Starts (global_scan_matcher) auf aufgezeichneten
    Scans im Stand nachgerechnet. ``scans``: ein oder zwei Punktwolken im
    Laserrahmen (zeitlich geordnet, die letzte zählt für den Treffer). Wie
    beim Start gilt „eindeutig“ nur, wenn jeder Scan die Grenzen hält und zwei
    Scans dieselbe Lage liefern; mit nur einem Scan steht das dabei.
    ``abstand_m`` ist der Abstand des Treffers zur Lage, die Amadeus auf der
    Karte hatte (die gefundene Lage selbst bleibt intern); er ist nur bei
    „eindeutig“ als Versatz lesbar. ``freiraum_m``: Freiraum der Karte an der
    Lage; unter 0,40 m lässt die Suche diese Stelle gar nicht zu."""
    try:
        from robot_navigation.global_scan_matcher import (
            MapScorer, result_is_accepted, scan_candidates_consistent, search_global_pose)
    except ImportError:
        return {'fehlt': 'robot_navigation nicht geladen'}
    speicher = speicher if speicher is not None else {}
    try:
        if 'scorer' not in speicher:
            speicher['scorer'] = MapScorer(karte.feld, karte.aufloesung, karte.ox, karte.oy)
        scorer = speicher['scorer']
        beste, angenommen = [], []
        for punkte in scans:
            punkte = np.asarray(punkte, dtype=np.float64)
            if len(punkte) < VOLLSCAN_PUNKTE:
                return {'fehlt': f'nur {len(punkte)} Scanpunkte'}
            ergebnis = search_global_pose(
                scorer, punkte, laser_translation_x=float(laser_in_basis[0]),
                laser_translation_y=float(laser_in_basis[1]),
                laser_yaw_rad=float(laser_in_basis[2]))
            angenommen.append(bool(result_is_accepted(ergebnis, **VOLLSCAN_GRENZEN)[0]))
            beste.append(ergebnis.best)
        einig = (bool(scan_candidates_consistent(beste[0], beste[1], **VOLLSCAN_EINIG))
                 if len(beste) == 2 else None)
        zeilen, spalten, drin = scorer.world_to_grid_arrays(
            np.array([float(lage[0])]), np.array([float(lage[1])]))
        freiraum = float(scorer.clearance[zeilen[0], spalten[0]]) if drin[0] else None
    except (ValueError, RuntimeError) as fehler:
        return {'fehlt': ohne_zahlen(str(fehler))}
    bester = beste[-1]
    return {'scans': len(beste), 'einig': einig,
            'eindeutig': bool(all(angenommen) and einig is not False),
            'wertung': float(bester.score),
            'treffer': float(bester.endpoint_within_0_15_m_ratio),
            'bestenabstand': float(ergebnis.score_ratio),
            'abstand_m': float(math.hypot(bester.x_m - lage[0], bester.y_m - lage[1])),
            'winkel_grad': float(abs(math.degrees(winkel_norm(bester.yaw_rad - lage[2])))),
            'freiraum_m': freiraum}


def vollscan_text(v) -> str:
    if not v:
        return 'kein Scan im Stand'
    if v.get('fehlt'):
        return f"nicht berechnet ({v['fehlt']})"
    wie = ('zwei Scans einig' if v['einig'] else 'zwei Scans NICHT einig' if v['einig'] is False
           else 'nur ein Scan, der Start verlangt zwei einige')
    werte = (f"Wertung {komma(v['wertung'])}, Wandtrefferquote {prozent(v['treffer'], 1)}, "
             f"Bestenabstand {komma(v['bestenabstand'])}; verlangt 0,85 / 85 % / 1,15; {wie}")
    wo = f"{komma(v['abstand_m'] * 100, 0)} cm und {komma(v['winkel_grad'], 0)}°"
    text = (f"eindeutig ({werte}), Treffer {wo} neben der Lage auf der Karte" if v['eindeutig'] else
            f"NICHT eindeutig ({werte}); bester Kandidat {wo} neben der Lage auf der Karte – "
            f"nicht als Versatz lesbar")
    if v.get('freiraum_m') is not None:
        text += f"; Freiraum der Karte an dieser Lage {komma(v['freiraum_m'] * 100, 0)} cm"
        if v['freiraum_m'] < VOLLSCAN_FREIRAUM_M:
            text += (f" (unter {komma(VOLLSCAN_FREIRAUM_M * 100, 0)} cm: Die Suche lässt diese "
                     f"Stelle nicht zu, auch ohne Versetzen)")
    return text


def kein_weg_zusammen(befunde) -> dict:
    """Befunde am Bild vor und am Bild nach einem „kein Weg“ (die Kostenkarte
    wird nur einmal je Sekunde veröffentlicht): „verbunden“ gilt nur, wenn
    beide Bilder offen waren; sonst zählt das Bild mit der Sperre, und
    ``wechselt`` hält fest, dass das andere offen war."""
    zu = [b for b in befunde if b.get('bild') != 'verbunden']
    if not zu:
        return dict(befunde[0], bilder=len(befunde))
    return dict(zu[0], bilder=len(befunde), wechselt=len(zu) < len(befunde))


FEHLER_AUSWERTUNG_4 = []      # (Funktion, Fehlertext) aus _sicher, für den Bericht


def _sicher(funktion, *args):
    """Ruft einen Teil der Auswertung 4 auf; ein Fehler wird festgehalten und
    kostet nicht den ganzen Bericht (Auswertungen 1 bis 3 bleiben)."""
    try:
        return funktion(*args)
    except Exception as fehler:      # noqa: BLE001 - bewusst breit, nur lesende Rechnung
        name = getattr(funktion, '__name__', 'Teil')
        FEHLER_AUSWERTUNG_4.append((name, ohne_zahlen(f'{type(fehler).__name__}: {fehler}')))
        return None


def log_zaehlen(zeilen, start, ende) -> dict:
    """Zeilen (t, Text) eines Zeitraums [start, ende) nach LOG_MUSTER gezählt.
    „collision ahead“ zählt Zeilen des Reglers (20 je Sekunde), keine Ereignisse."""
    aus = {name: 0 for name, _ in LOG_MUSTER}
    for t, text in zeilen:
        if start <= t < ende:                  # halboffen: jede Zeile in genau einem Abschnitt
            for name, muster in LOG_MUSTER:
                if any(m in text for m in ((muster,) if isinstance(muster, str) else muster)):
                    aus[name] += 1
    return aus


_ZAHL_MIT_EINHEIT = re.compile(
    r'(?<![\w.])-?\d+(?:[.,]\d+)?(?!\d)(\s?(?:cm|mm|m|s|Hz|Grad|deg|rad|°|%|Versuch\w*|Mess\w*|Scan\w*|'
    r'Punkt\w*|Strahl\w*)(?![\w]))?')


def waechter_text(text: str) -> str:
    """Zeile des Wächters: Zahlen bleiben nur stehen, wenn direkt eine Einheit
    folgt (Abstände, Winkel, Zeiten, Anteile, Zählwerte). Alles andere,
    Zahlenpaare, „x=…“ und nackte Zahlen, wird ersetzt: Es könnte eine Lage
    auf der Karte sein. Ohne Heimatpfad."""
    text = text.replace(os.path.expanduser('~'), '~')
    text = ZIEL_IM_TEXT.sub('(#, #)', text)
    text = re.sub(r'\b([xy]|yaw)\s*=\s*-?\d+(?:[.,]\d+)?\s*\w*', r'\1=#', text)   # x=1.2 m bleibt nicht
    text = _ZAHL_MIT_EINHEIT.sub(lambda m: m.group(0) if m.group(1) else '#', text)
    return re.sub(r'\s+', ' ', text).strip()[:300]


def _cm(wert) -> str:
    return '–' if wert is None or not math.isfinite(wert) else f"{komma(wert * 100, 0)} cm"


def _seite_text(s) -> str:
    if not s:
        return '–'
    x = s['vor_achse_m'] * 100
    return (f"{_cm(s['abstand_m'])} ({s['ort']}, {komma(abs(x), 0)} cm "
            f"{'vor' if x >= 0 else 'hinter'} der Achse)")


def treffer_text(tr) -> str:
    if not tr:
        return '–'
    text = (f"Median {prozent(tr['median'], 1)}, 5 % der Scans unter {prozent(tr['p05'], 1)}, "
            f"schlechteste {komma(TREFFER_FENSTER_S, 0)} s {prozent(tr['schlechteste'], 1)}; unter "
            f"{prozent(START_GRENZE, 1)} (Grenze des Starts) im {komma(TREFFER_FENSTER_S, 0)}-s-Mittel "
            f"{komma(tr.get('unter_s', 0.0), 1)} s")
    if tr.get('erst_nach_s') is not None:
        text += f", zuerst nach {komma(tr['erst_nach_s'], 0)} s"
    return text


def kein_weg_zeile(liste) -> str | None:
    if not liste:
        return None
    def zaehlen(schluessel):
        z = {}
        for b in liste:
            if b.get(schluessel):
                z[b[schluessel]] = z.get(b[schluessel], 0) + 1
        return ', '.join(f"{k} {n}" for k, n in sorted(z.items(), key=lambda kv: -kv[1])) or '–'
    text = (f"  Kein Weg ({len(liste)}-mal) gegen das Kostenkartenbild des Augenblicks: "
            f"{zaehlen('bild')}")
    if any(b.get('karte') for b in liste):
        text += (f"; die gespeicherte Karte allein (gepolstert wie die Kostenkarte, Inkreis "
                 f"{komma(PLANER_INKREIS_M, 3)} m): {zaehlen('karte')}")
    sperre = [b['sperre_m'] for b in liste if 'sperre_m' in b]
    if sperre:
        text += (f"; trennende Sperre durch Lasermarken ab {komma(min(sperre))} m von Amadeus "
                 f"(Median {komma(float(np.median(sperre)))} m)")
    marken = [b['marken_karte_m'] for b in liste if 'marken_karte_m' in b]
    if marken:
        weit = [b['marken_karte_max_m'] for b in liste if 'marken_karte_max_m' in b]
        text += (f", Marken dort im Median {komma(float(np.median(marken)))} m neben der Karte, "
                 f"die weiteste {komma(max(weit))} m")
    paar = sum(1 for b in liste if b.get('navfn'))
    text += (f"; laut Log hatte NavFn dabei {paar}-mal das Ziel erreicht und scheiterte an der "
             f"Wegbildung („legal potential“), {len(liste) - paar}-mal fand er kein Potential")
    wechsel = sum(1 for b in liste if b.get('wechselt'))
    einzeln = sum(1 for b in liste if b.get('bilder') == 1)
    if wechsel:
        text += f"; {wechsel}-mal war nur eines der beiden Bilder (davor, danach) zu"
    if einzeln:
        text += f"; {einzeln}-mal gab es nur ein Bild"
    return text


def stand_zeilen(f) -> list:
    """Zeilen der Auswertung 4 zu einer Fahrt."""
    z = []
    st = f.get('stand')
    if st:
        e = st['ende']
        z.append(f"  Laserpunkte zur gepolsterten Kontur (Auswertung 4; Kontur "
                 f"{komma(KONTUR_RECHTECK[1] - KONTUR_RECHTECK[0])} × {komma(2 * KONTUR_RECHTECK[2])} m, "
                 f"Abstände im Rahmen von Amadeus): am Ende links {_seite_text(e['links'])}, rechts "
                 f"{_seite_text(e['rechts'])}, gerade voraus {_cm(e['vorn_m'])}; in der Kontur "
                 f"{e['in_kontur']} Punkte, im Saum bis {komma(SAUM_M * 100, 0)} cm (im Stand) {e['im_saum']}, "
                 f"im Haltebereich StopVorne {e['halt']} (hält ab {HALT_AB_PUNKTEN})")
        teile = []
        if st['engste']:
            g = st['engste']
            teile.append(f"engster Durchgang seitlich links {_cm(g['links_m'])}, rechts "
                         f"{_cm(g['rechts_m'])} (lichte Breite quer zu Amadeus etwa "
                         f"{_cm(g['breite_m'])}; schräg erscheint sie schmaler) nach "
                         f"{komma(g['nach_s'], 0)} s")
        else:
            teile.append(f"kein enger Durchgang (nie beidseitig näher als "
                         f"{komma(DURCHGANG_BIS_M * 100, 0)} cm)")
        if st['kleinster']:
            k = st['kleinster']
            teile.append(f"kleinster Abstand {k['seite']} {_seite_text(k)} nach {komma(k['nach_s'], 0)} s")
        teile.append(f"Punkte im Saum {komma(st['saum_s'], 1)} s, in der Kontur "
                     f"{komma(st['kontur_s'], 1)} s, StopVorne belegt {komma(st['halt_s'], 1)} s")
        z.append('  Während der Fahrt: ' + '; '.join(teile))
    if f.get('treffer'):
        z.append('  Wandtrefferquote (Laserpunkte bis 15 cm an einer Kartenwand, alle Reichweiten): '
                 + treffer_text(f['treffer']))
    lg = f.get('log')
    if lg:
        z.append(f"  Log der Fahrt: collision ahead {lg['kollision']}, Controller patience exceeded "
                 f"{lg['geduld']}, kein Weg {lg['kein_weg']}, NavFn „legal potential“ {lg['navfn']}, "
                 f"Halte des Kollisionsmonitors {lg['halt']}")
    zeile = kein_weg_zeile(f.get('kein_weg'))
    if zeile:
        z.append(zeile)
    return z


def pausen_zeilen(e) -> list:
    """Abschnitt „zwischen den Fahrten“ und die Zeilen des Wächters."""
    z = []
    pausen = e.get('pausen') or []
    if pausen:
        z.append('Zwischen den Fahrten (Auswertung 4; ohne Mission):')
        for p in pausen:
            b = p.get('bewegung')
            text = f"  {p['name']} ({komma(p['dauer_s'], 0)} s): "
            if b:
                text += (f"Odometrie Weg {komma(b['weg_m'])} m, Drehung {komma(b['drehung_grad'], 0)}°, "
                         + ('Fahrbefehle nicht aufgezeichnet' if p.get('befehle') is None
                            else f"Fahrbefehle ≠0 auf /cmd_vel {p['befehle']}"))
            o = p.get('ohne_befehl')
            if o:
                text += (f"; davon ohne Fahrbefehl in der Nähe und über dem Totband: Weg "
                         f"{komma(o['weg_m'])} m, Drehung {komma(o['drehung_grad'], 0)}° in "
                         f"{komma(o['dauer_s'], 0)} s")
                if o['weg_m'] > 0.02 or o['drehung_grad'] > 5.0:
                    text += ' – BEWEGT OHNE BEFEHL'
            text += '; Wandtrefferquote ' + treffer_text(p.get('treffer'))
            lg = p.get('log') or {}
            if any(lg.values()):
                text += (f"; Log: collision ahead {lg['kollision']}, kein Weg {lg['kein_weg']}, "
                         f"Halte {lg['halt']}")
            z.append(text)
            z.append('    Vollscan-Suche wie beim Start, am Ende der Pause: '
                     + vollscan_text(p.get('vollscan')))
    if e.get('treffer_gesamt'):
        z.append('Wandtrefferquote, ganze Aufzeichnung: ' + treffer_text(e['treffer_gesamt']))
    w = e.get('waechter')
    if w is not None:
        z.append(f"Wächter ({WAECHTER}) im Log: {len(w)} Zeile(n)")
        for zeile in w:
            z.append(f"  nach {komma(zeile['nach_s'], 0)} s ({zeile['wo']}): {zeile['text']}")
    fehler = e.get('fehler_auswertung_4') or []
    if fehler:
        z.append(f"FEHLER in der Auswertung 4 ({len(fehler)} Teil(e) nicht berechnet):")
        gezaehlt = {}
        for name, text in fehler:
            gezaehlt[(name, text)] = gezaehlt.get((name, text), 0) + 1
        for (name, text), n in sorted(gezaehlt.items(), key=lambda kv: -kv[1])[:10]:
            z.append(f"  {n}× {name}: {text}")
    return z


def bericht_text(e: dict) -> str:
    z = []
    a = e['aufzeichnung']
    z.append(f"Messung der Raumfahrt (nur Zahlen) – Aufzeichnung {a['name']}, "
             f"{komma(a['dauer_s'], 0)} s, Stand der Auswertung {e['werkzeug']}")
    z.append('Nachrichten: ' + ', '.join(f"{k} {v}" for k, v in sorted(a['nachrichten'].items())))
    fehlt = [t for t in THEMEN if not a['nachrichten'].get(t)]
    if fehlt:
        z.append('FEHLT in der Aufzeichnung: ' + ', '.join(fehlt))
    d = e.get('drehgrenze')
    if d:
        z.append(f"Drehgrenze des Reglers für Auswertung 3: max_angular_accel "
                 f"{komma(d['max_angular_accel'], 1)} rad/s² ({d['quelle']}), also "
                 f"±{komma(d['klemme_rad'], 2)} rad/s je Takt"
                 + ('' if _klemme_wirkt(d['klemme_rad']) else ' – kann nicht greifen'))
    z.append(f"Zeitbezug (Empfang minus Zeitstempel, Median): Baumlog "
             f"{komma(a['versatz_baum_s'], 3)} s, Odometrie {komma(a['versatz_lage_s'], 3)} s")
    z.append(f"Fahrten erkannt aus: {e.get('fahrten_quelle', '–')}")
    if not e['fahrten']:
        z.append('Keine Fahrt erkannt.')
    for f in e['fahrten']:
        z.append('')
        z.append(f"Fahrt {f['nr']}: {komma(f['dauer_s'], 1)} s, Ausgang {f['ausgang']}")
        b = f.get('bewegung')
        if b:
            z.append(f"  Bewegung (Odometrie): Weg {komma(b['weg_m'])} m, Drehung "
                     f"{komma(b['drehung_grad'], 0)}°, auf der Stelle drehen "
                     f"{komma(b['drehen_s'], 0)} s ({prozent(b['drehen_s'], b['dauer_s'])}), fahren "
                     f"{komma(b['fahren_s'], 0)} s, stehen {komma(b['stehen_s'], 0)} s; "
                     f"auf der Stelle rechts {komma(b['rechts_grad'], 0)}°, links "
                     f"{komma(b['links_grad'], 0)}°; höchstens {komma(b['hoechstens_v'])} m/s")
        k = f['baum']
        z.append(f"  Baum: Weg ungültig -> neu geplant {len(f['neuplanen'])} (davon am leeren Weg "
                 f"nach „kein Weg“ {f.get('neuplanen_leer', 0)}), neue Wege angefragt "
                 f"{k['neuer_weg_angefragt']}, gefunden {k['weg_gefunden']}, kein Weg "
                 f"{k['kein_weg']}, Regler gescheitert {k['fahren_gescheitert']}, gewartet "
                 f"{k['warten']}, Ziel neu (auch zu Beginn) {k['ziel_geaendert']}, Laserebene geleert "
                 f"{k['laserebene_geleert']}")
        if f['neuplanen']:
            abst = [p for p in f['neuplanen_abstaende'] if p is not None]
            z.append(f"  Abstand zwischen zwei Neuplanungen: Median "
                     f"{komma(float(np.median(abst)), 1) if abst else '–'} s, kürzester "
                     f"{komma(min(abst), 1) if abst else '–'} s")
        w = f['wege']
        z.append(f"  Neue Wege (/plan): {w['anzahl']}, davon Ziel des Reglers mehr als 20° "
                 f"neben dem Blick {w['dreh_anlass']} (dann dreht er auf der Stelle); "
                 f"Sprung des Zielpunkts gegen den vorigen Weg: Median "
                 f"{komma(w['sprung_median_grad'], 0)}°, über 20° {w['sprung_ueber']}")
        if w.get('drehung_nach_weg_grad') is not None:
            z.append(f"  Drehung bis 3 s nach einem neuen Weg mit Ziel über 20° neben dem Blick: "
                     f"{komma(w['drehung_nach_weg_grad'], 0)}° von "
                     f"{komma(b['drehung_grad'] if b else None, 0)}°")
        if f.get('regler') and f['regler']['voraus_anzahl']:
            r = f['regler']
            n = r['voraus_anzahl']
            z.append(f"  Zielpunkt des Reglers (lookahead_point, {n}): über 20° rechts "
                     f"{prozent(r['voraus_rechts'], n)}, über 20° links "
                     f"{prozent(r['voraus_links'], n)}, hinter Amadeus "
                     f"{prozent(r['voraus_hinten'], n)}")
        rt = f.get('regler_takt')
        if rt:
            z.append(f"  Takt des Reglers (Abstand der Zielpunkte beim Empfang): Median "
                     f"{komma(rt['median_s'], 3)} s, 95 % {komma(rt['p95_s'], 3)} s, längste Lücke "
                     f"{komma(rt['max_s'], 2)} s, Lücken über 0,1 s {prozent(rt['ueber_01_anteil'], 1)}")
        u = f['ursachen']
        if u:
            z.append('  Warum der Weg ungültig war (je Neuplanung eine Klasse):')
            for klasse, n in sorted(u['klassen'].items(), key=lambda kv: -kv[1]):
                z.append(f"    {klasse}: {n}")
            if u['entlang']:
                z.append(f"    erste gesperrte Stelle entlang des Wegs: Median "
                         f"{komma(float(np.median(u['entlang'])))} m, nächste "
                         f"{komma(min(u['entlang']))} m, fernste {komma(max(u['entlang']))} m")
            if u['amadeus']:
                z.append(f"    Abstand der sperrenden Marke zu Amadeus: Median "
                         f"{komma(float(np.median(u['amadeus'])))} m, nächste "
                         f"{komma(min(u['amadeus']))} m")
            if u['karte']:
                z.append(f"    Abstand der sperrenden Marke zur gespeicherten Karte: Median "
                         f"{komma(float(np.median(u['karte'])))} m")
            if u['richtungen']:
                z.append('    Richtung der Marke (von Amadeus aus): ' + ', '.join(
                    f"{r} {n}" for r, n in sorted(u['richtungen'].items(), key=lambda kv: -kv[1])))
            z.append(f"    Kostenkartenbild: vor dem Ereignis {u['bild_vorher']}, danach "
                     f"{u['bild_nachher']}, keines {u['bild_keines']}; "
                     f"Lokalisierung sprang in den 2 s davor: {u['nach_sprung']}")
        z.append(weg_zeile(f.get('weg_form')))
        z.extend(bahn_zeilen(f.get('bahn')))
        if any(a['nachrichten'].get(t) for t in KETTE):
            z.extend(kette_zeilen(f.get('kette')))
        L = f['lokalisierung']
        z.append(f"  Lokalisierung (map->odom): Korrekturen {L['korrekturen']}, Sprünge über 2 cm "
                 f"oder 1° {L['spruenge']}, größter {komma(L['max_m'] * 100, 1)} cm / "
                 f"{komma(L['max_grad'], 1)}°")
        z.append('  Laser zur Karte (mittlerer Abstand der Punkte an bekannten Wänden): '
                 + passung_zeile(f['passung']))
        z.extend(stand_zeilen(f))
    v = e.get('versatz')
    vo = e.get('drehfehler_odom')
    z.append('')
    nachlese = pausen_zeilen(e)
    if nachlese:
        z.extend(nachlese)
        z.append('')
    if e.get('passung_gesamt'):
        p = e['passung_gesamt']
        z.append('Laser zur Karte, ganze Aufzeichnung (Scans stehen/drehen/fahren '
                 f"{p['scans_stehen']}/{p['scans_drehen']}/{p['scans_fahren']}"
                 + ('' if e.get('kante_fein') else ', nur 3-cm-Raster') + '): ' + passung_zeile(p))
    if v and v.get('bester_s') is not None:
        urteil = ('DEUTLICH: Laser und Lage passen mit diesem Versatz besser zusammen'
                  if v.get('deutlich') else 'kein deutlicher Versatz')
        z.append(f"Zeitversatz Laser zu Lage beim Drehen: bester {komma(v['bester_s'])} s "
                 f"({komma(v['bester_cm'], 1)} cm), bei 0 s {komma(v['null_cm'], 1)} cm "
                 f"({v['scans']} Scans beim Drehen) – {urteil}")
    else:
        z.append('Zeitversatz Laser zu Lage: zu wenig Scans beim Drehen')
    if vo and 'versatz_s' in vo:
        mehr = 'zu viel' if vo['skala'] >= 0 else 'zu wenig'
        z.append(f"Laser gegen Odometrie (Scan beim Drehen gegen Scan im Stand davor, ohne AMCL; "
                 f"{vo['scans']} Scans, bis {komma(vo['drehung_max_grad'], 0)}° seit dem Stand): "
                 f"Zeitversatz {komma(vo['versatz_s'])} s (± {komma(vo['versatz_se_s'], 3)}) – "
                 + ('DEUTLICH' if vo['versatz_deutlich'] else 'nicht deutlich')
                 + f"; die Odometrie zählt beim Drehen {komma(abs(vo['skala']) * 100, 1)} % "
                 f"{mehr} (± {komma(vo['skala_se'] * 100, 1)} %) – "
                 + ('DEUTLICH' if vo['skala_deutlich'] else 'nicht deutlich'))
    else:
        grund = ('scipy fehlt' if vo and vo.get('fehlt') else
                 f"zu wenig Scans beim Drehen mit Stand davor ({(vo or {}).get('scans', 0)})")
        z.append(f'Laser gegen Odometrie: nicht berechnet ({grund})')
    s = e.get('scan')
    if s:
        z.append(f"Scan: {s['strahlen']} Strahlen, Zeit je Umlauf {komma(s['scan_time_s'], 3)} s, "
                 f"je Strahl {komma(s['time_increment_s'] * 1e6, 1)} µs, Takt "
                 f"{komma(s['takt_hz'], 1)} Hz, Alter beim Empfang Median "
                 f"{komma(s['alter_median_s'], 3)} s")
    if e.get('amcl'):
        m = e['amcl']
        z.append(f"AMCL-Unsicherheit (Median während der Fahrten): {komma(m['xy_cm'], 1)} cm, "
                 f"{komma(m['gier_grad'], 1)}°")
    if e['warnungen']:
        z.append('Warnungen und Fehler im Log (Zahlen durch # ersetzt), häufigste zuerst:')
        for w in e['warnungen'][:15]:
            z.append(f"  {w['anzahl']}× [{w['stufe']}] {w['knoten']}: {w['text']}")
    return '\n'.join(z) + '\n'


# --- Aufzeichnung lesen -----------------------------------------------------

def _leser(pfad: Path, themen):
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message
    meta = pfad / 'metadata.yaml'
    if not meta.exists():
        raise SystemExit(f'{pfad}: metadata.yaml fehlt – die Aufnahme lief nicht sauber zu Ende. '
                         f'Erst nach ihrem Ende „ros2 bag reindex {pfad} -s sqlite3“, dann erneut.')
    import yaml
    speicher = yaml.safe_load(meta.read_text())['rosbag2_bagfile_information']['storage_identifier']
    leser = rosbag2_py.SequentialReader()
    leser.open(rosbag2_py.StorageOptions(uri=str(pfad), storage_id=speicher),
               rosbag2_py.ConverterOptions(input_serialization_format='cdr',
                                           output_serialization_format='cdr'))
    typen = {t.name: t.type for t in leser.get_all_topics_and_types()}
    themen = [t for t in themen if t in typen]
    if not themen:
        return
    leser.set_filter(rosbag2_py.StorageFilter(topics=themen))
    klassen = {t: get_message(typen[t]) for t in themen}
    while leser.has_next():
        thema, daten, t_ns = leser.read_next()
        yield thema, deserialize_message(daten, klassen[thema]), t_ns * 1e-9


def auswerten(pfad: Path, drehgrenze=None, vollscan: bool = True) -> dict:
    """``drehgrenze``: FollowPath.max_angular_accel der aufgezeichneten Fahrt
    (rad/s²); None liest sie aus dem Profil der Raumfahrt dieses Stands.
    ``vollscan``: am Ende jeder Pause die globale Suche des Starts nachrechnen
    (einige Sekunden je Pause)."""
    FEHLER_AUSWERTUNG_4.clear()
    grenze_quelle = 'Angabe'
    if drehgrenze is None:
        drehgrenze, grenze_quelle = drehgrenze_aus_profil(), 'nav2_raumfahrt.yaml dieses Stands'
    klemme = None if drehgrenze is None else float(drehgrenze) / REGLER_TAKT_HZ
    tf = TfBaum()
    zaehler = {}
    baum, plaene, rosout, amcl, voraus, plan_gier = [], [], [], [], [], []
    rosout_info = []          # ausgewählte INFO-Zeilen (LOG_INFO) für Auswertung 4
    odom_t, odom_v, odom_w, odom_e = [], [], [], []
    karte = None
    versatz_baum, versatz_lage = [], []
    lok = {'t': [], 'x': [], 'y': [], 'g': []}
    kette_roh = {thema: ([], [], []) for thema in KETTE}
    basis_roh = {k: [] for k in ('t', 'cmd_w', 'soll_l', 'soll_r', 'enc_l', 'enc_r', 'aus', 'ok')}
    basis_roh['je_umdrehung'] = None
    basis_fehler = 0
    t_erst, t_letzt = math.inf, -math.inf
    erster_teil = [t for t in THEMEN if t not in ('/scan_normiert', '/global_costmap/costmap')]
    for thema, m, t in _leser(pfad, erster_teil):
        zaehler[thema] = zaehler.get(thema, 0) + 1
        t_erst, t_letzt = min(t_erst, t), max(t_letzt, t)
        if thema in ('/tf', '/tf_static'):
            for tr in m.transforms:
                q, p = tr.transform.rotation, tr.transform.translation
                eltern = tr.header.frame_id.lstrip('/')
                kind = tr.child_frame_id.lstrip('/')
                if thema == '/tf_static':
                    tf.statisch_setzen(eltern, kind, p.x, p.y, gier_aus(q))
                else:
                    ts = zeit_s(tr.header.stamp)
                    tf.dynamisch_dazu(eltern, kind, ts, p.x, p.y, gier_aus(q))
                    if eltern == KARTE:
                        # Zeitstempel: AMCL stempelt map->odom mit transform_tolerance
                        # in die Zukunft; tf2 (Kostenkarte, Lage des Roboters) nutzt
                        # eine Korrektur erst ab diesem Stempel
                        for k, wert in zip('txyg', (ts, p.x, p.y, gier_aus(q))):
                            lok[k].append(wert)
        elif thema == '/map':
            karte = Gitter.aus_nachricht(m)
        elif thema == '/odom':
            odom_t.append(zeit_s(m.header.stamp))
            odom_v.append(m.twist.twist.linear.x)
            odom_w.append(m.twist.twist.angular.z)
            odom_e.append(t)
            versatz_lage.append(t - odom_t[-1])
        elif thema == '/behavior_tree_log':
            for ev in m.event_log:
                ts = zeit_s(ev.timestamp)
                versatz_baum.append(t - ts)
                baum.append((ts, ev.node_name, ev.previous_status, ev.current_status))
        elif thema == '/plan':
            xy = np.array([[p.pose.position.x, p.pose.position.y] for p in m.poses]).reshape(-1, 2)
            plaene.append((t, xy))
            plan_gier.append(gier_aus(m.poses[-1].pose.orientation) if m.poses else math.nan)
        elif thema == '/rosout':
            if m.level >= 30:
                rosout.append((t, m.level, m.name, m.msg))
            elif any(muster in m.msg for muster in LOG_INFO):
                rosout_info.append((t, m.msg))
        elif thema == '/amcl_pose':
            c = m.pose.covariance
            amcl.append((t, math.sqrt(max(c[0], 0) + max(c[7], 0)), math.sqrt(max(c[35], 0))))
        elif thema == '/lookahead_point':
            voraus.append((t, m.point.x, m.point.y, m.header.frame_id))
        elif thema in kette_roh:
            for liste, wert in zip(kette_roh[thema], (t, m.linear.x, m.angular.z)):
                liste.append(wert)
        elif thema == BASIS_ZUSTAND:
            try:
                d = json.loads(m.data)
            except ValueError:
                basis_fehler += 1
                continue

            def zahl(schluessel):
                wert = d.get(schluessel)
                return (float(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool)
                        else math.nan)

            def zaehlerstand(schluessel):
                wert = d.get(schluessel)
                return (wert & 0xFFFFFFFF if isinstance(wert, int) and not isinstance(wert, bool)
                        else None)
            basis_roh['t'].append(t)
            basis_roh['cmd_w'].append(zahl('cmd_w_radps'))
            basis_roh['soll_l'].append(zahl('motor_rpm_left'))
            basis_roh['soll_r'].append(zahl('motor_rpm_right'))
            basis_roh['enc_l'].append(zaehlerstand('encoder_position_left_u32'))
            basis_roh['enc_r'].append(zaehlerstand('encoder_position_right_u32'))
            basis_roh['aus'].append(d.get('timed_out') is True)
            basis_roh['ok'].append(d.get('encoder_feedback_ok'))
            je_u = zahl('encoder_counts_per_motor_revolution')
            if math.isfinite(je_u) and je_u > 0:
                basis_roh['je_umdrehung'] = je_u
    tf.fertig()
    vb = float(np.median(versatz_baum)) if versatz_baum else 0.0
    vl = float(np.median(versatz_lage)) if versatz_lage else 0.0
    # alles auf die Zeit der Zeitstempel (wie TF) bringen
    baum.sort(key=lambda ev: ev[0])         # stabil: Reihenfolge im Log bleibt
    baum = [(t + vb - vl, k, a, b) for t, k, a, b in baum]
    plaene = [(t - vl, xy) for t, xy in plaene]
    rosout_s = [(t - vl, s, n, x) for t, s, n, x in rosout]
    # Auswertung 4: Logzeilen mit Zeit, „kein Weg“ des Planers mit seinem Ziel
    # (steht nur im Text der Warnung; bleibt intern), Zeilen des Wächters
    log_s = sorted([(t, x) for t, _, _, x in rosout_s] + [(t - vl, x) for t, x in rosout_info])
    kein_weg_roh = []
    navfn_t = np.array(sorted(t for t, _, _, text in rosout_s
                              if 'legal potential was found' in text))
    for t, _, knoten, text in rosout_s:
        paare = ZIEL_IM_TEXT.findall(text) if any(m in text for m in KEIN_WEG_TEXTE) else []
        if paare:
            kein_weg_roh.append((t, (float(paare[-1][0]), float(paare[-1][1]))))
    kein_weg_roh.sort()
    kw_t = np.array([t for t, _ in kein_weg_roh])
    kw_bild = {}              # (Index, 'vor' | 'nach') -> (Abstand in s, Kostenkartenbild)
    stand_roh, treffer_roh, laser_in_basis = [], [], {}
    kette_s = {thema: ([t - vl for t in tt], vv, ww) for thema, (tt, vv, ww) in kette_roh.items()}
    basis_s = dict(basis_roh, t=[t - vl for t in basis_roh['t']])
    order = np.argsort(odom_t)
    odom_t = np.asarray(odom_t)[order]
    odom_v = np.asarray(odom_v)[order]
    odom_w = np.asarray(odom_w)[order]
    odom_e = np.asarray(odom_e, dtype=float)[order] - vl     # Empfangszeit im Bezug der Stempel
    abstand = KartenAbstand(karte) if karte is not None else None

    # Fahrten aus dem Baumlog (Wurzel „Raumfahrt“); dessen letzte Zeilen einer
    # Fahrt schreibt bt_navigator erst bei der nächsten Fahrt – das Ende der
    # letzten Fahrt fehlt dann. Ohne Baumlog aus der Bewegung (Odometrie).
    aktiv_t = odom_t[(np.abs(odom_v) >= DREHEN_V) | (np.abs(odom_w) >= DREHEN_W)]
    fahrten, quelle = fahrten_aus_baum(baum), 'Baumlog'
    if not baum:
        fahrten, quelle = fahrten_aus_bewegung(aktiv_t), 'Bewegung (ohne Baumlog)'
    ende_aufz = t_letzt - vl
    ereignisse = []           # (t, fahrt_index) aller Neuplanungen
    for i, f in enumerate(fahrten):
        ende = f['ende']
        if ende is None:      # Ende nicht aufgezeichnet: letzte Spur der Fahrt
            naechste = fahrten[i + 1]['start'] if i + 1 < len(fahrten) else ende_aufz
            spur = [ev[0] for ev in baum if f['start'] <= ev[0] < naechste]
            spur += [float(z) for z in aktiv_t if f['start'] <= z < naechste]
            ende = min(naechste, max(spur, default=f['start']) + 1.0)
            f['ausgang'] = 'Ende nicht aufgezeichnet (letzte Spur + 1 s)'
        teil = [ev for ev in baum if f['start'] <= ev[0] <= ende]
        geordnet = baum_ereignisse_ordnen(teil)
        f.update({'nr': i + 1, 'dauer_s': ende - f['start'], 'ende_s': ende,
                  'baum': geordnet['zaehler'], 'neuplanen': geordnet['neuplanen']})
        leer_t = set(geordnet['neuplanen_leer'])
        ereignisse.extend((t, i) for t in geordnet['neuplanen'] if t not in leer_t)
        f['neuplanen_leer'] = len(leer_t)
    ereignisse.sort()

    # Auswertung 4: Pausen zwischen den Fahrten; am Ende jeder Pause ein Scan
    # im Stand für die Vollscan-Suche
    anfang = t_erst - vl
    grenzen = ([(anfang, fahrten[0]['start'], 'vor Fahrt 1')] if fahrten else [])
    for a, b in zip(fahrten, fahrten[1:]):
        grenzen.append((a['ende_s'], b['start'], f"nach Fahrt {a['nr']}"))
    if fahrten:
        grenzen.append((fahrten[-1]['ende_s'], ende_aufz,
                        f"nach Fahrt {fahrten[-1]['nr']} bis zum Ende"))
    grenzen = [g for g in grenzen if g[1] - g[0] >= PAUSE_AB_S]
    # Logfenster, halboffen, jede Zeile in genau einem Abschnitt: Eine Fahrt
    # reicht bis 0,5 s nach ihrem Ende, wenn danach eine berichtete Pause
    # folgt, sonst bis zum Start der nächsten Fahrt; die Pause von dort bis
    # zum nächsten Start.
    pause_nach = {a for a, _, _ in grenzen}
    for i, f in enumerate(fahrten):
        naechster = fahrten[i + 1]['start'] if i + 1 < len(fahrten) else math.inf
        f['log_bis'] = (min(f['ende_s'] + PAUSE_RAND_S[0], naechster)
                        if f['ende_s'] in pause_nach else naechster)
    # je Pause zwei Scans im Stand für die Suche, VOLLSCAN_ABSTAND_S auseinander
    such_ziel = []            # (Index der Pause, 0 früher | 1 später, gewünschte Zeit)
    for nr, (a, b, _) in enumerate(grenzen):
        spaet = b - PAUSE_RAND_S[1] - 0.3
        such_ziel.append((nr, 1, spaet))
        if spaet - VOLLSCAN_ABSTAND_S >= a + PAUSE_RAND_S[0]:
            such_ziel.append((nr, 0, spaet - VOLLSCAN_ABSTAND_S))
    such_t = np.array([t for _, _, t in such_ziel])
    such_scan = {}            # (Pause, 0 | 1) -> (Abstand in s, Zeit, Rahmen, Punkte im Laser)

    # zweiter Durchgang: Scans und Kostenkarten (nur, was gebraucht wird)
    ereignis_t = np.array([t for t, _ in ereignisse]) if ereignisse else np.zeros(0)
    bilder_vorher, bilder_nachher = {}, {}
    plan_bilder = {}          # erstes Kostenkartenbild bis 2 s nach jedem Weg
    plan_zeiten = [t for t, _ in plaene]
    scans_um = {i: [] for i in range(len(ereignisse))}
    pass_werte = []           # (t, zustand-Zeit, median, neu)
    versatz_scans = []        # (Zeit, Rahmen, Punkte lokal, Bezug) beim Drehen
    bezuege = []              # (Zeit, Rahmen, Punkte lokal) im Stand
    dreh_zaehler, dreh_schritt = 0, 1
    scan_info = None
    scan_alter = []
    scan_t = []
    n_scan = 0
    for thema, m, t in _leser(pfad, ('/scan_normiert', '/global_costmap/costmap')):
        zaehler[thema] = zaehler.get(thema, 0) + 1
        t_s = t - vl
        if thema == '/global_costmap/costmap':
            bild = None
            for k in np.flatnonzero(np.abs(kw_t - t_s) <= BILD_HOECHSTENS_S):
                # letztes Bild vor dem „kein Weg“ und erstes danach (das Bild kommt mit 1 Hz)
                schluessel = (int(k), 'vor' if t_s <= kw_t[k] else 'nach')
                if schluessel not in kw_bild or abs(kw_t[k] - t_s) < kw_bild[schluessel][0]:
                    bild = bild or Gitter.aus_nachricht(m)
                    kw_bild[schluessel] = (abs(float(kw_t[k]) - t_s), bild)
            for pi, tp in enumerate(plan_zeiten):
                if pi not in plan_bilder and tp <= t_s <= tp + 2.0:
                    bild = bild or Gitter.aus_nachricht(m)
                    plan_bilder[pi] = bild
            if len(ereignis_t) == 0:
                continue
            # letztes Bild vor jedem Ereignis, erstes danach
            j = int(np.searchsorted(ereignis_t, t_s))
            for k in range(j, len(ereignis_t)):
                if ereignis_t[k] - t_s > BILD_HOECHSTENS_S:
                    break
                bild = bild or Gitter.aus_nachricht(m)
                bilder_vorher[k] = bild
            for k in range(j - 1, -1, -1):
                if t_s - ereignis_t[k] > BILD_HOECHSTENS_S:
                    break
                if k not in bilder_nachher:
                    bild = bild or Gitter.aus_nachricht(m)
                    bilder_nachher[k] = bild
            continue
        n_scan += 1
        ts = zeit_s(m.header.stamp)
        scan_t.append(ts)
        scan_alter.append(t - ts)
        if scan_info is None:
            scan_info = {'strahlen': len(m.ranges), 'scan_time_s': m.scan_time,
                         'time_increment_s': m.time_increment, 'rahmen': m.header.frame_id}
        lokal = scan_lokal(m.angle_min, m.angle_increment, m.ranges, m.range_min, m.range_max)
        rahmen_scan = m.header.frame_id.lstrip('/')
        if rahmen_scan not in laser_in_basis:
            lb = tf.lage(BASIS, rahmen_scan, [ts])[0]
            if np.isfinite(lb).all():
                laser_in_basis[rahmen_scan] = lb
        if rahmen_scan in laser_in_basis:        # Auswertung 4: Stand an Hindernissen
            stand_roh.append((ts,) + kontur_abstand(in_karte(lokal, laser_in_basis[rahmen_scan])))
        if abstand is None:
            continue
        lage = tf.lage(KARTE, rahmen_scan, [ts])[0]
        if not np.isfinite(lage).all():
            continue
        # Auswertung 4, alle Reichweiten (vor der Abfrage auf nahe Punkte)
        voll = scan_lokal(m.angle_min, m.angle_increment, m.ranges, m.range_min, m.range_max,
                          bis_m=math.inf)
        for k in np.flatnonzero(np.abs(such_t - ts) <= VOLLSCAN_SUCHFENSTER_S):
            schluessel = such_ziel[int(k)][:2]
            if schluessel not in such_scan or abs(such_t[k] - ts) < such_scan[schluessel][0]:
                such_scan[schluessel] = (abs(float(such_t[k]) - ts), ts, rahmen_scan, voll)
        quote = wandtreffer(in_karte(voll, lage), abstand)
        if quote is not None:
            treffer_roh.append((ts, quote))
        if len(lokal) == 0:
            continue
        pkt = in_karte(lokal, lage)
        if n_scan % 2 == 0:
            pass_werte.append((ts,) + passung(pkt, abstand)[:2])
        for k in range(int(np.searchsorted(ereignis_t, ts)), len(ereignis_t)):
            if ereignis_t[k] - ts > BESTAND_FENSTER_S:
                break
            scans_um[k].append(pkt)
        if len(odom_t):
            k = min(int(np.searchsorted(odom_t, ts)), len(odom_t) - 1)
            rahmen = m.header.frame_id.lstrip('/')
            if abs(odom_v[k]) < STEHEN_V and abs(odom_w[k]) < STEHEN_W:
                if not bezuege or ts - bezuege[-1][0] > 5.0:
                    bezuege.append((ts, rahmen, lokal))
            elif abs(odom_w[k]) >= VERSATZ_DREHEN_W and abs(odom_v[k]) < DREHEN_V:
                dreh_zaehler += 1
                if dreh_zaehler % dreh_schritt == 0:
                    bezug = len(bezuege) - 1 if bezuege and ts - bezuege[-1][0] <= 30.0 else None
                    versatz_scans.append((ts, rahmen, lokal[::2], bezug))
                    if len(versatz_scans) >= 600:      # Speicher begrenzen: jeden zweiten behalten
                        versatz_scans = versatz_scans[::2]
                        dreh_schritt *= 2

    # Auswertung je Fahrt
    zustaende = zustand_zu(odom_t, odom_v, odom_w, [p[0] for p in pass_werte])
    stand = stand_feld(stand_roh) if stand_roh else None
    treffer_roh.sort()
    tr_t = np.array([t for t, _ in treffer_roh])
    tr_q = np.array([q for _, q in treffer_roh])
    kein_weg = []             # (Zeit, Befund) je „kein Weg“ mit Kostenkartenbild
    for k, (t, ziel) in enumerate(kein_weg_roh):
        lage = tf.lage(KARTE, BASIS, [t])[0]
        bilder = [kw_bild[(k, wann)][1] for wann in ('vor', 'nach') if (k, wann) in kw_bild]
        if not bilder or abstand is None or not np.isfinite(lage).all():
            kein_weg.append((t, {'bild': 'kein Kostenkartenbild', 'navfn': bool(np.any(
                (navfn_t <= t + 0.05) & (navfn_t >= t - NAVFN_PAAR_S)))}))
            continue
        befund = _sicher(lambda: kein_weg_zusammen(
            [kein_weg_befund(b, abstand, lage, ziel) for b in bilder])) or {
                'bild': 'nicht berechnet (Fehler in der Auswertung)'}
        # Gegenprobe ohne Bild: NavFn schreibt „legal potential“ genau dann, wenn
        # es das Ziel erreicht hat und nur die Wegbildung scheiterte
        befund['navfn'] = bool(np.any((navfn_t <= t + 0.05) & (navfn_t >= t - NAVFN_PAAR_S)))
        kein_weg.append((t, befund))
    for i, f in enumerate(fahrten):
        s, e = f['start'], f['ende_s']
        f['bewegung'] = bewegung(odom_t, odom_v, odom_w, s, e)
        # Auswertung 4: ein Fehler hier darf den übrigen Bericht nicht kosten
        f['stand'] = _sicher(stand_auswerten, stand, s, e)
        f['treffer'] = _sicher(treffer_auswerten, tr_t, tr_q, s, e) if len(tr_t) else None
        f['log'] = log_zaehlen(log_s, s, f['log_bis'])
        f['kein_weg'] = [b for t, b in kein_weg if s <= t < f['log_bis']]
        nps = f['neuplanen']
        f['neuplanen_abstaende'] = [b - a for a, b in zip(nps, nps[1:])]
        # Wege
        eigene = [(t, xy) for t, xy in plaene if s <= t <= e]
        winkel, spruenge = [], []
        vorig = None
        dreh_nach = 0.0
        naechste = [t for t, _ in eigene[1:]] + [e]
        for (t, xy), t_naechst in zip(eigene, naechste):
            lage = tf.lage(KARTE, BASIS, [t])[0]
            if not np.isfinite(lage).all():
                continue
            a = voraus_winkel(xy, lage)
            if a is not None:
                winkel.append(abs(a))
            if vorig is not None and a is not None:
                b = voraus_winkel(vorig, lage)
                if b is not None:
                    spruenge.append(abs(float(winkel_norm(a - b))))
            vorig = xy
            bw = bewegung(odom_t, odom_v, odom_w, t, min(t + 3.0, t_naechst, e))
            if bw and a is not None and abs(a) > DREH_SCHWELLE_RAD:
                dreh_nach += bw['drehung_grad']
        f['wege'] = {'anzahl': len(eigene),
                     'dreh_anlass': int(sum(1 for a in winkel if a > DREH_SCHWELLE_RAD)),
                     'sprung_median_grad': float(np.degrees(np.median(spruenge))) if spruenge else None,
                     'sprung_ueber': int(sum(1 for a in spruenge if a > DREH_SCHWELLE_RAD)),
                     'drehung_nach_weg_grad': dreh_nach if eigene else None}
        # Regler: Zielpunkt (RPP lookahead_point, im Rahmen von Amadeus)
        vor = [math.atan2(y, x) for t, x, y, rahmen in voraus
               if s <= t - vl <= e and rahmen.lstrip('/') == BASIS]
        takt = np.diff(sorted(t - vl for t, x, y, rahmen in voraus
                              if s <= t - vl <= e and rahmen.lstrip('/') == BASIS))
        f['regler_takt'] = ({'median_s': float(np.median(takt)), 'p95_s': float(np.percentile(takt, 95)),
                             'max_s': float(np.max(takt)), 'ueber_01_anteil': float(np.mean(takt > 0.1))}
                            if len(takt) >= 10 else None)
        f['regler'] = {'voraus_anzahl': len(vor),
                       'voraus_rechts': int(sum(1 for a in vor if a < -DREH_SCHWELLE_RAD)),
                       'voraus_links': int(sum(1 for a in vor if a > DREH_SCHWELLE_RAD)),
                       'voraus_hinten': int(sum(1 for a in vor if abs(a) > math.pi / 2))}
        # Ursachen
        ordnung = np.argsort(lok['t'])
        L = lok_spruenge(*(np.asarray(lok[k])[ordnung] for k in 'txyg'), fenster=(s, e))
        f['lokalisierung'] = {k: v for k, v in L.items() if k != 'zeiten'}
        u = {'klassen': {}, 'entlang': [], 'amadeus': [], 'karte': [], 'richtungen': {},
             'bild_vorher': 0, 'bild_nachher': 0, 'bild_keines': 0, 'nach_sprung': 0}
        for k, (t, fi) in enumerate(ereignisse):
            if fi != i:
                continue
            if any(0.0 <= t - z <= 2.0 for z in L['zeiten']):
                u['nach_sprung'] += 1
            weg = [xy for tp, xy in plaene if tp <= t]
            lage = tf.lage(KARTE, BASIS, [t])[0]
            if not weg or abstand is None or not np.isfinite(lage).all():
                klasse = 'ohne Daten'
                befund = {}
            else:
                befund = None
                for name, bilder in (('bild_vorher', bilder_vorher), ('bild_nachher', bilder_nachher)):
                    if k in bilder:
                        b = ursache_ordnen(bilder[k], abstand, weg[-1], lage, scans_um.get(k, ()))
                        if b['klasse'] != 'im Bild frei':
                            befund = b
                            u[name] += 1
                            break
                        befund = befund or b
                if befund is None:
                    befund = {'klasse': 'kein Kostenkartenbild'}
                if befund['klasse'] in ('im Bild frei', 'kein Kostenkartenbild'):
                    u['bild_keines'] += 1
                klasse = befund['klasse']
            u['klassen'][klasse] = u['klassen'].get(klasse, 0) + 1
            if 'entlang_m' in befund:
                u['entlang'].append(befund['entlang_m'])
            if 'abstand_amadeus_m' in befund:
                u['amadeus'].append(befund['abstand_amadeus_m'])
                if math.isfinite(befund['abstand_karte_m']):
                    u['karte'].append(befund['abstand_karte_m'])
                u['richtungen'][befund['richtung']] = u['richtungen'].get(befund['richtung'], 0) + 1
        if f.get('neuplanen_leer'):
            u['klassen']['Weg leer (vorher kein Weg gefunden)'] = f['neuplanen_leer']
        f['ursachen'] = u if nps else None
        f['passung'] = passung_je_zustand(pass_werte, zustaende, s, e)
        eigene_i = [i for i, (t, _) in enumerate(plaene) if s <= t <= e]
        f['weg_form'] = (weg_form(plaene[eigene_i[0]][1], plan_bilder.get(eigene_i[0]))
                         if eigene_i else None)
        f['bahn'] = bahn_diagnose(
            tf, [(t, xy, g) for (t, xy), g in zip(plaene, plan_gier) if t <= e],
            odom_t, odom_w,
            [(t - vl, x, y) for t, x, y, rahmen in voraus if rahmen.lstrip('/') == BASIS], s, e)
        f['kette'] = befehlskette(
            kette_s, basis_s, odom_t, odom_w, tf,
            [(t - vl, x, y) for t, x, y, rahmen in voraus if rahmen.lstrip('/') == BASIS], s, e,
            odom_empfang=odom_e, klemme=klemme)

    passung_gesamt = passung_je_zustand(pass_werte, zustaende)

    # Zeitversatz beim Drehen über alle Fahrten
    versatz = None
    schritt = max(1, len(versatz_scans) // 300)
    drehscans = versatz_scans[::schritt]
    if abstand is not None and len(drehscans) >= 5:
        # gegen die Karte, mit der ganzen Kette wie die Kostenkarte (map->odom von AMCL)
        def gegen_karte(ts, rahmen, lokal):
            lage = tf.lage(KARTE, rahmen, [ts])[0]
            return passung(in_karte(lokal, lage), abstand)[0] if np.isfinite(lage).all() else None
        versatz = versatz_kurve(drehscans, gegen_karte)
    # gegen einen Scan im Stand, nur über die Odometrie (ohne AMCL): je Scan
    # die Gierkorrektur, die ihn auf den Stand-Scan legt, dann zerlegt in
    # Zeitversatz (wächst mit der Drehrate) und Drehskala der Odometrie
    # (wächst mit der Drehung seit dem Stand)
    drehfehler = drehfehler_odom(tf, [v for v in drehscans if v[3] is not None], bezuege,
                                 odom_t, odom_w)
    # Warnungen
    gruppen = {}
    for t, stufe, knoten, text in rosout_s:
        schluessel = (stufe, knoten, ohne_zahlen(text))
        gruppen[schluessel] = gruppen.get(schluessel, 0) + 1
    stufen = {30: 'WARN', 40: 'ERROR', 50: 'FATAL'}
    warnungen = [{'anzahl': n, 'stufe': stufen.get(s, str(s)), 'knoten': k, 'text': x}
                 for (s, k, x), n in sorted(gruppen.items(), key=lambda kv: -kv[1])]
    amcl_f = [(xy, g) for t, xy, g in amcl
              if any(f['start'] <= t - vl <= f['ende_s'] for f in fahrten)]
    scan = None
    if scan_info:
        dt_scan = np.diff(np.sort(scan_t)) if len(scan_t) > 1 else np.array([math.nan])
        scan = {**scan_info, 'takt_hz': float(1.0 / np.median(dt_scan)) if len(scan_t) > 1 else None,
                'alter_median_s': float(np.median(scan_alter))}
    # Auswertung 4: zwischen den Fahrten (Bewegung ohne Befehl, Passung) und der Wächter
    cmd_t = np.asarray(kette_s['/cmd_vel'][0], dtype=float)
    cmd_an = ((np.abs(np.asarray(kette_s['/cmd_vel'][1], dtype=float)) > 1e-4)
              | (np.abs(np.asarray(kette_s['/cmd_vel'][2], dtype=float)) > 1e-4))
    log_von = {f['ende_s']: f['log_bis'] for f in fahrten}     # Pause beginnt, wo die Fahrt endet
    pausen = []
    such_speicher = {}
    for nr, (a, b, name) in enumerate(grenzen):
        # Ränder aussparen: Auslauf nach dem Ende der Fahrt, erste Befehle der nächsten
        a_in, b_in = a + PAUSE_RAND_S[0], b - PAUSE_RAND_S[1]
        suche = None
        if vollscan and karte is not None and (nr, 1) in such_scan:
            _, ts, rahmen, punkte = such_scan[(nr, 1)]
            lage = tf.lage(KARTE, BASIS, [ts])[0]
            if np.isfinite(lage).all() and rahmen in laser_in_basis:
                scans = ([such_scan[(nr, 0)][3]] if (nr, 0) in such_scan else []) + [punkte]
                suche = _sicher(vollscan_suche, karte, scans, laser_in_basis[rahmen], lage,
                                such_speicher) or {'fehlt': 'Fehler in der Auswertung'}
        elif not vollscan:
            suche = {'fehlt': 'abgeschaltet'}
        pausen.append({'name': name, 'dauer_s': b - a, 'vollscan': suche,
                       'bewegung': bewegung(odom_t, odom_v, odom_w, a_in, b_in),
                       # ohne aufgezeichnetes /cmd_vel (vor K-6i) keine Aussage über Befehle
                       'befehle': (int(np.sum(cmd_an & (cmd_t >= a_in) & (cmd_t <= b_in)))
                                   if len(cmd_t) else None),
                       'ohne_befehl': (bewegung_ohne_befehl(odom_t, odom_v, odom_w, cmd_t[cmd_an],
                                                            a_in, b_in) if len(cmd_t) else None),
                       'treffer': (_sicher(treffer_auswerten, tr_t, tr_q, a_in, b_in)
                                   if len(tr_t) else None),
                       # Logfenster ohne Ränder: vom Ende des Fensters der Fahrt davor
                       # (oder dem Anfang) bis zum Start der nächsten Fahrt
                       'log': log_zaehlen(log_s, log_von.get(a, -math.inf),
                                          math.inf if nr == len(grenzen) - 1 and b >= ende_aufz else b)})

    def wo(t):
        for f in fahrten:
            if f['start'] <= t <= f['ende_s']:
                return f"in Fahrt {f['nr']}"
        vorher = [f['nr'] for f in fahrten if f['ende_s'] < t]
        return f"nach Fahrt {vorher[-1]}" if vorher else 'vor Fahrt 1'
    waechter = [{'nach_s': t - anfang, 'wo': wo(t), 'text': waechter_text(text)}
                for t, _, knoten, text in rosout_s
                if knoten == WAECHTER and text.startswith('Lokalisierung')]
    for f in fahrten:
        for k in ('start', 'ende', 'ende_s', 'log_bis'):
            f.pop(k, None)
    return {
        'werkzeug': 'raumfahrt_messung 4',
        'fehler_auswertung_4': [list(x) for x in FEHLER_AUSWERTUNG_4],
        'pausen': pausen, 'waechter': waechter,
        'treffer_gesamt': (treffer_auswerten(tr_t, tr_q, -math.inf, math.inf)
                           if len(tr_t) else None),
        'drehgrenze': {'max_angular_accel': drehgrenze, 'klemme_rad': klemme,
                       'quelle': grenze_quelle},
        'aufzeichnung': {'name': pfad.name, 'dauer_s': max(0.0, t_letzt - t_erst),
                         'nachrichten': zaehler, 'versatz_baum_s': vb,
                         'versatz_lage_s': vl},
        'fahrten': fahrten, 'fahrten_quelle': quelle, 'versatz': versatz,
        'drehfehler_odom': drehfehler, 'scan': scan,
        'passung_gesamt': passung_gesamt,
        'kante_fein': bool(abstand.fein) if abstand is not None else None,
        'amcl': ({'xy_cm': float(np.median([a for a, _ in amcl_f])) * 100,
                  'gier_grad': float(np.degrees(np.median([b for _, b in amcl_f])))}
                 if amcl_f else None),
        'warnungen': warnungen,
        'basis_json_fehler': basis_fehler,
    }


# --- Aufzeichnen ------------------------------------------------------------

def _ist_aufzeichner(pid: int) -> bool:
    """Läuft unter dieser PID wirklich dieser Aufzeichner (nicht eine neu vergebene PID)?"""
    try:
        zeile = Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0', b' ').decode(errors='replace')
    except OSError:
        return False
    return 'raumfahrt_messung' in zeile and 'aufzeichnen' in zeile and _lebt(pid)


def _lebt(pid: int) -> bool:
    """Läuft der Prozess noch? Ein Zombie (beendet, nicht abgeholt) gilt als beendet."""
    try:
        stat = Path(f'/proc/{pid}/stat').read_text()
    except OSError:
        return False
    return stat[stat.rfind(')') + 2:][:1] not in ('Z', 'X')


def warten_bis_stopp(stopp: dict, hoechstens_s: float, solange_pid=None, drehen=None,
                     zwischenstand=None, pid_pruefen_s: float = 0.5) -> str:
    """Dreht ``drehen()``, bis die Höchstdauer um ist, der Start endet oder
    ein Signal ``stopp['grund']`` setzt. Gibt den Grund zurück."""
    beginn = time.monotonic()
    zuletzt_pid = beginn
    while stopp['grund'] is None:
        drehen()
        jetzt = time.monotonic()
        if zwischenstand is not None:
            zwischenstand(jetzt - beginn)
        if jetzt - beginn >= hoechstens_s:
            stopp['grund'] = 'Höchstdauer erreicht'
        elif solange_pid is not None and jetzt - zuletzt_pid >= pid_pruefen_s:
            zuletzt_pid = jetzt
            if not _lebt(solange_pid):
                stopp['grund'] = f'Start (PID {solange_pid}) beendet'
    return stopp['grund']


def _qos(thema: str):
    from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
    verlaesslich, dauerhaft, tiefe = QOS[thema]
    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST, depth=tiefe,
        reliability=ReliabilityPolicy.RELIABLE if verlaesslich else ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.TRANSIENT_LOCAL if dauerhaft else DurabilityPolicy.VOLATILE)


def aufzeichnen(ausgabe: Path, hoechstens_s: float, solange_pid=None) -> dict:
    """Eigener, nur lesender Aufzeichner (ein rclpy-Knoten, rosbag2_py als Schreiber).

    Kein ``ros2 bag record``: Dessen Knoten wäre für raumfahrt_pruefen.py
    unbekannt, und mit den Action-Themen wäre er ein fremder Kunde von
    /navigate_to_pose – beides hieße mit Antrieb NICHT BEREIT. Dieser Knoten
    heißt KNOTEN_NAME (in raumfahrt_pruefen.BEOBACHTER), abonniert nur
    THEMEN, sendet nichts (kein /rosout, keine Parameterdienste) und endet
    selbst. Keine Action-Themen; die Fahrbefehle (/cmd_vel*) nur mitlesend.
    """
    if ausgabe.exists():
        raise SystemExit(f'{ausgabe} gibt es schon – nichts überschreiben.')
    if solange_pid is not None and not _lebt(solange_pid):
        raise SystemExit(f'PID {solange_pid} läuft nicht – keine Aufzeichnung.')
    import rclpy
    import rosbag2_py
    from rclpy.node import Node
    from rosidl_runtime_py.utilities import get_message

    zusammenfassung = ausgabe.with_name(ausgabe.name + '-aufzeichnung.json')
    info = {'ausgabe': str(ausgabe), 'knoten': KNOTEN_NAME, 'themen': list(THEMEN),
            'beginn': time.time(), 'hoechstens_s': hoechstens_s, 'solange_pid': solange_pid,
            'pid': os.getpid()}
    zusammenfassung.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    stopp = {'grund': None}

    def anfrage(signum, _frame):
        stopp['grund'] = stopp['grund'] or f'Signal {signum} an die Aufzeichnung'

    try:
        from rclpy.signals import SignalHandlerOptions
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    except (ImportError, TypeError):
        rclpy.init()
    signal.signal(signal.SIGINT, anfrage)
    signal.signal(signal.SIGTERM, anfrage)
    halter = {'schreiber': rosbag2_py.SequentialWriter()}
    schreiber = halter['schreiber']
    optionen = rosbag2_py.StorageOptions(uri=str(ausgabe), storage_id='sqlite3')
    try:
        optionen.storage_preset_profile = 'resilient'   # SQLite-WAL wie hwt_diagnose_record
    except (AttributeError, TypeError):
        pass
    schreiber.open(optionen, rosbag2_py.ConverterOptions(
        input_serialization_format='cdr', output_serialization_format='cdr'))
    for i, (thema, typ) in enumerate(TYPEN.items()):
        try:
            meta = rosbag2_py.TopicMetadata(id=i, name=thema, type=typ, serialization_format='cdr')
        except TypeError:
            meta = rosbag2_py.TopicMetadata(name=thema, type=typ, serialization_format='cdr')
        schreiber.create_topic(meta)
    from rclpy.parameter import Parameter
    # Jazzy bietet sonst den Dienst get_type_description an (Humble kennt ihn nicht)
    ohne_dienst = [Parameter('start_type_description_service', Parameter.Type.BOOL, False)]
    try:
        knoten = Node(KNOTEN_NAME, enable_rosout=False, start_parameter_services=False,
                      parameter_overrides=ohne_dienst)
    except TypeError:
        knoten = Node(KNOTEN_NAME, start_parameter_services=False)
    zaehler = {t: 0 for t in THEMEN}
    fehler = []

    def rueckruf(thema):
        def schreiben(daten):
            try:
                halter['schreiber'].write(thema, daten, time.time_ns())
                zaehler[thema] += 1
            except Exception as f:  # noqa: BLE001 - als Befund festhalten
                if len(fehler) < 5:
                    fehler.append(f'{thema}: {type(f).__name__}: {f}')
        return schreiben

    for thema in THEMEN:
        knoten.create_subscription(get_message(TYPEN[thema]), thema, rueckruf(thema),
                                   _qos(thema), raw=True)
    print(f'Aufzeichnung gestartet: Knoten {KNOTEN_NAME}, PID {os.getpid()}, '
          f'{len(THEMEN)} Themen, höchstens {komma(hoechstens_s, 0)} s', flush=True)
    gemeldet = {'ja': False}

    def zwischenstand(sekunden):
        if not gemeldet['ja'] and sekunden >= 10.0:
            gemeldet['ja'] = True
            ohne = [t for t in THEMEN if knoten.count_publishers(t) == 0]
            print(f'Nach 10 s: {len(THEMEN) - len(ohne)} von {len(THEMEN)} Themen mit Sender'
                  + (f"; ohne Sender: {', '.join(ohne)}" if ohne else '')
                  + (f" (erst bei einer Fahrt: {', '.join(t for t in ohne if t in ERST_BEI_FAHRT)})"
                     if any(t in ERST_BEI_FAHRT for t in ohne) else ''), flush=True)

    try:
        info['grund'] = warten_bis_stopp(
            stopp, hoechstens_s, solange_pid,
            drehen=lambda: rclpy.spin_once(knoten, timeout_sec=0.1),
            zwischenstand=zwischenstand)
    finally:
        knoten.destroy_node()
        # Humble kennt kein close(): Der Schreiber schließt (metadata.yaml), wenn
        # der letzte Verweis fällt
        schliessen = getattr(schreiber, 'close', None)
        schreiber = None
        if callable(schliessen):
            schliessen()
        schliessen = None
        halter.clear()
        import gc
        gc.collect()
        try:
            rclpy.shutdown()
        except Exception:  # noqa: BLE001
            pass
    info.update({'ende': time.time(), 'nachrichten': zaehler, 'fehler': fehler,
                 'metadata': (ausgabe / 'metadata.yaml').exists()})
    groesse = sum(p.stat().st_size for p in ausgabe.glob('*')) if ausgabe.exists() else 0
    info['groesse_mb'] = round(groesse / 1e6, 1)
    zusammenfassung.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    leer = [t for t in THEMEN if not zaehler[t]]
    print(f"Aufzeichnung beendet: {info['grund']}; metadata "
          f"{'da' if info['metadata'] else 'FEHLT'}, {komma(info['groesse_mb'], 1)} MB, "
          f"Nachrichten {sum(zaehler.values())}"
          + (f"; ohne Nachricht: {', '.join(leer)}" if leer else '')
          + (f"; Schreibfehler: {'; '.join(fehler)}" if fehler else ''), flush=True)
    return info


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    unter = p.add_subparsers(dest='befehl', required=True)
    a = unter.add_parser('aufzeichnen', help='nur lesender Aufzeichner mit fester Themenliste')
    a.add_argument('--ausgabe', required=True, type=Path)
    a.add_argument('--hoechstens', type=float, default=3600.0, help='Sekunden')
    a.add_argument('--solange-pid', type=int, default=None,
                   help='endet, sobald dieser Prozess (der Start der Raumfahrt) endet')
    b = unter.add_parser('auswerten', help='fertige Aufzeichnung auswerten (nur Zahlen)')
    b.add_argument('aufzeichnung', type=Path)
    b.add_argument('--json', type=Path, default=None)
    b.add_argument('--drehgrenze', type=float, default=None,
                   help='FollowPath.max_angular_accel der Fahrt (rad/s²); ohne Angabe aus '
                        'nav2_raumfahrt.yaml dieses Stands (K-6e bis K-6i: 2.0)')
    b.add_argument('--ohne-vollscan', action='store_true',
                   help='die globale Suche am Ende jeder Pause nicht nachrechnen')
    args = p.parse_args(argv)
    if args.befehl == 'aufzeichnen':
        info = aufzeichnen(args.ausgabe, args.hoechstens, args.solange_pid)
        return 0 if info['metadata'] else 1
    pfad = args.aufzeichnung
    zus = pfad.with_name(pfad.name + '-aufzeichnung.json')
    if zus.exists():
        info = json.loads(zus.read_text(encoding='utf-8'))
        if 'ende' not in info:
            if info.get('pid') and _ist_aufzeichner(info['pid']):
                print('Die Aufzeichnung läuft noch – erst nach ihrem Ende auswerten.')
                return 2
            print('Die Aufzeichnung endete nicht sauber (keine Endangabe).')
            if not (pfad / 'metadata.yaml').exists():
                return 2
    elif not (pfad / 'metadata.yaml').exists():
        print('Die Aufzeichnung ist nicht fertig (metadata.yaml fehlt).')
        return 2
    e = auswerten(pfad, args.drehgrenze, vollscan=not args.ohne_vollscan)
    print(bericht_text(e), end='')
    if args.json:
        args.json.write_text(json.dumps(e, ensure_ascii=False, indent=1, default=float),
                             encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())

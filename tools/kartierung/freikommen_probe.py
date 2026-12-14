#!/usr/bin/env python3
"""Antriebsprobe rückwärts für das Paket Freikommen (FK-P aufgebockt, FK-L freies Labor).

ACHTUNG: Dieses Werkzeug bestromt den Antrieb, wenn der Start der Probe
(``freikommen_probe.launch.py antrieb:=true``) läuft. Es sendet nur mit
  * dem Freigabewort ``--freigabe FK-P`` bzw. ``--freigabe FK-L`` des
    gleichnamigen, festgehaltenen Auftrags (docs/handkartierung/AUFTRAG.md;
    LAB-1 deckt die Probe nicht; Entscheidung des Integrators 4.10) und
  * ``--aufgebockt`` (FK-P: beide Räder hängen frei; das Werkzeug bricht ab,
    sobald der Laser Bewegung sieht: FK-P fährt nur gerade, und gerade
    Fahrt auf dem Boden misst der Kreisel nicht, seit der Gegenprüfung)
    bzw. ``--freies-labor`` (FK-L: hinter
    Amadeus mindestens 1 m frei, niemand dahinter; nach hinten sieht er
    nichts).

Anlass (Entwurf Freikommen 3.9): Beide Räder rückwärts mit negativem Sollwert
durch Glätter und Kollisionsmonitor ist nie gefahren. Die Lehre aus KONZEPT
10.12 (a): eine Änderung an der Befehlsform mit genau dieser Form prüfen. Aus
der Probe kommen Anhalteweg (ANHALTEWEG_M), Frist ohne Fortschritt
(OHNE_FORTSCHRITT_S des Knotens) und der Beleg RUECKWAERTS_PROBE
(robot_navigation/freikommen_spur.py); bis dahin startet freikommen:=true mit
Antrieb nicht. Dieses Werkzeug ändert keine dieser Konstanten; es schlägt
Werte vor, ein eigener Commit setzt sie.

Aufbau (freikommen_probe.launch.py): Basis der Raumfahrt (Laser, Kreisel,
EKF, Antrieb mit 100 ms) und die echte Kette AB DEM GLÄTTER:
velocity_smoother mit nav2_params_real.yaml, nav2_raumfahrt.yaml und
nav2_freikommen.yaml (min_velocity x -0,05) und collision_monitor mit
kollisionsmonitor_raumfahrt.yaml. KEIN Regler, KEIN Fahrtor, kein Baum, kein
Knoten freikommen. Das Werkzeug sendet auf ``/cmd_vel_nav`` (Eingang des
Glätters, also HINTER dem Fahrtor; darum Freigabewort und fester Schritt)
mit 20 Hz, nur gerade: v aus {-0,036; 0; +0,05 (nur Phase V vorwärts)}, w = 0.

Programm FK-P (je Phase ``--wiederholungen``, Vorgabe 5; zwischen den Phasen
3 s Nullbefehl):
  S  aus dem Stand -0,036 m/s 4 s, dann Null 3 s
  V  vorwärts 0,05 m/s 2 s, Null 0,5 s, -0,036 m/s 4 s, Null 3 s
  K  -0,036 m/s 1,5 s, dann Null 3 s (Nachlauf aus voller Rückwärtsfahrt)
  A  -0,036 m/s 1,5 s, dann sendet das Werkzeug 3 s NICHTS (Halt über die
     Fristen: Glätter 0,5 s, Basis 0,25 s)
Programm FK-L (einmal, Vorgabe): L  -0,036 m/s, bis laut Odometrie 0,40 m
gefahren oder L_ZEIT_S (11,65 s) um, dann Null 3 s; gemessen werden Strecke,
Gier und seitlicher Versatz (die Spur gerade rückwärts). L_ZEIT_S ist so
gewählt, dass der BEFOHLENE Weg nie über L_ABBRUCH_M (0,42 m) liegt, auch wenn
die Odometrie falsch zählt (seit der Gegenprüfung; vorher 12 s = 0,59 m).

Gemessen je Phase (Auswertung ohne ROS, ``auswerten``): Verzug je Rad bis zur
Bewegung in der befohlenen Richtung (Encoderstellung, mindestens die Hälfte
des Sollwerts), Zeit bis 90 % des Sollwerts, Gleichlauf links/rechts,
Nachlauf nach Null (Weg am Rad und Zeit bis Stillstand), Rampe des Glätters
auf und ab (``/cmd_vel_smoothed``) und ob der Kollisionsmonitor ``v < 0``
durchreicht (``/cmd_vel``). Daraus Vorschläge: Anhalteweg = größter
Nachlauf nach einer gesendeten Null (S, V, K, L; nicht A, siehe
``vorschlaege``), auf 5 mm aufgerundet, mindestens der gerechnete Wert
0,02 m; Frist ohne Fortschritt = größter Verzug + 0,5 s (über 3,0 s oder ein
Rad ohne Bewegung: nicht fahren, neu entscheiden). Den Vorschlag, dieses
Archiv als Beleg der Antriebsprobe (RUECKWAERTS_PROBE) zu nehmen, gibt es nur,
wenn beide Räder gleich anlaufen: in jeder Phase Anlaufverzug je Rad gemessen
und links und rechts höchstens ANLAUF_UNTERSCHIED_MAX_S auseinander
(Anlauf-Sicherung, KONZEPT 10.19 Befund und 10.20 b).

Schutz: Vor dem ersten Befehl prüft das Werkzeug: base_hardware mit Antrieb
(dry_run aus, RS485 bereit, Radsensoren gesund, Anfahrzeit 100 ms), beide
Räder stehen, Kreisel frisch und ruhig, auf ``/cmd_vel_nav`` hört nur der
Glätter und sendet niemand (2 s gelauscht; ein Fahrtor wäre ein Sender), der
Glätter hat min_velocity x unter null (Overlay geladen), kein NOT-AUS. Ist
die Vorprüfung nicht frei, sendet es nichts. Abbruch mit Nullbefehlen bei
Kreiseldrehung (FK-P), FK-P: der Laser (/scan_normiert) fehlt, ist alt
oder sieht Bewegung (Versatz gegen den ersten Scan der Phase über 3 cm in
zwei Scans hintereinander, ``scan_versatz_m``: Amadeus steht nicht auf dem
Bock), Zustand oder Kreisel alt, Radsensoren nicht gesund,
fremdem Sender, NOT-AUS, SIGINT/SIGTERM, Odometrie (/odom) fehlt oder ist
älter als 0,3 s oder die Startlage einer Phase fehlt (jede Phase; ohne
frische Odometrie sendet FK-L keinen Rückwärtsbefehl, seit der
Gegenprüfung), FK-L: Strecke über 0,42 m oder seitlich mehr als 5 cm. Die
Vorprüfung verlangt frische Odometrie, bei FK-P auch einen frischen,
beurteilbaren Laser. Fällt das Werkzeug aus, hält der Glätter nach 0,5 s
und die Basis nach 0,25 s. Physisch halten der Funk-Not-Halt und der
Not-Halt am Roboter.

Ohne Roboter: ``--modell`` fährt das Programm gegen ein einfaches Modell
(Verzug, Rampe, Nachlauf; ohne ROS), ``--neu-auswerten DATEI`` wertet
gespeicherte Proben neu aus. Proben und Ergebnis bleiben lokal (nie ins
Repository): Sie enthalten keine Karte, aber Lagen der Odometrie.
"""

import argparse
import json
import math
import os
import re
import signal
import sys
import time
from collections import deque
from pathlib import Path

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'src' / 'robot_navigation'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import antriebsprobe_richtung as basis  # noqa: E402
from robot_navigation import freikommen_gleichlauf  # noqa: E402
from robot_navigation import freikommen_spur  # noqa: E402

KNOTEN = 'freikommen_probe'
SCHEMA = 1
WERKZEUG = 'freikommen_probe 1'
# Fest, kein Parameter: Eingang des Glätters (hinter dem Fahrtor)
BEFEHL_TOPIC = '/cmd_vel_nav'
GLAETTER_TOPIC = '/cmd_vel_smoothed'
MONITOR_TOPIC = '/cmd_vel'
ODOM_TOPIC = '/odom'
# Laser der Basis der Raumfahrt (scan_vereinheitlichen: feste Strahlenzahl,
# Strahl i hat in jedem Scan dieselbe Richtung)
SCAN_TOPIC = '/scan_normiert'
GLAETTER = 'velocity_smoother'
BASIS = basis.BASIS
STUFEN = {'FK-P': 'aufgebockt', 'FK-L': 'freies Labor'}

RATE_HZ = 20.0
# Wie der Knoten freikommen (BEFEHL_MPS): Seit der Gegenprüfung F0 höchstens
# 0,036 m/s (vorher 0,049): Läuft ein Rad verzögert an, schwenkt Amadeus um
# das stehende Rad; mit 0,036 bleibt auch dann jede Ecke bei 0,050 m/s oder
# darunter (freikommen_gleichlauf.FAHRT_MAX_MPS).
V_RUECK = -0.036
V_VOR = 0.05
PAUSE_S = 3.0
WIEDERHOLUNGEN = 5
L_STRECKE_M = freikommen_spur.RUECK_MAX_M      # FK-L: 0,40 m
L_ABBRUCH_M = 0.42           # FK-L: darüber Abbruch (Nachlauf eingeschlossen)
L_SEITE_M = 0.05             # FK-L: seitlich darüber Abbruch
# FK-L: Dauer des Rückwärtsabschnitts, auf ganze Takte abgerundet, so dass
# der befohlene Weg (Befehle x Tempo x Takt) nie über L_ABBRUCH_M liegt, auch
# wenn die Odometrie falsch zählt (Gegenprüfung): 233 Takte = 11,65 s, 0,419 m.
L_ZEIT_S = math.floor(L_ABBRUCH_M / abs(V_RUECK) * RATE_HZ) / RATE_HZ
# /odom (EKF mit 30 Hz): älter als das heißt Lage unbekannt; dieselbe Frist
# wie für den Zustand von base_hardware (ZUSTAND_MAX_ALTER_S).
ODOM_MAX_ALTER_S = 0.3
# FK-P, Schutz „nicht aufgebockt“ (seit der Gegenprüfung): FK-P fährt nur
# gerade; das sieht auf dem Boden nur der Laser (der Kreisel misst keine
# Drehung). scan_versatz_m schätzt die Verschiebung des Lasers gegen den
# ersten Scan der Phase (in Ruhe aufgenommen), Punkt zu Fläche über alle
# Strahlen, deren Fläche die Richtung trägt (Flächen längs der Fahrt tragen
# nichts), ohne TF und unabhängig von der Einbaurichtung des Lasers. Ruhend
# auf dem Bock bleibt sie beim Rauschen des Lasers (wenige mm), ein Mensch im
# Blick fällt als Ausreißer heraus. Grenze 3 cm in zwei Scans hintereinander:
# Abbruch nach wenigen cm, lange vor dem Programmweg (Phase S allein 0,2 m).
# Sieht der Laser nicht in beiden Richtungen genug Flächen (etwa nur zwei
# Flurwände), ist die Bewegung nicht erkennbar: FK-P startet dann nicht.
SCAN_MAX_ALTER_S = 0.3        # drei Scanperioden (10 Hz)
SCAN_BEWEGT_M = 0.03
SCAN_BEWEGT_SCANS = 2
SCAN_NACHBAR_SPRUNG_M = 0.05  # Nachbarstrahlen auf derselben Fläche
# Normale der Fläche: Gerade durch die Punkte eines Fensters von etwa 0,20 m
# quer zum Strahl (so viele Strahlen, wie dafür nötig sind, höchstens ±60):
# Nachbarn allein lägen im Rauschen des Lasers. Näher als etwa 0,6 m reicht
# das Fenster nicht; solche Strahlen zählen nicht.
SCAN_FENSTER_M = 0.20
SCAN_FENSTER_MAX = 60
SCAN_STREIFEND = 0.3          # |cos| zwischen Strahl und Flächennormale mindestens
SCAN_AUSREISSER_M = (0.20, 0.05)   # zwei Durchgänge: Reste darüber fallen heraus
SCAN_MIN_GEWICHT = 20.0       # kleinster Eigenwert von Σ n nᵀ (≈ 20 voll tragende Strahlen)
STEHEN_RPM = basis.STEHEN_RPM
RICHTUNG_AB = basis.RICHTUNG_AB
GLEITEND_S = basis.GLEITEND_S
NACHLAUF_BIS_S = 3.0         # so lange nach der Null wird der Nachlauf gemessen
ANHALTEWEG_RASTER_M = 0.005
OHNE_FORTSCHRITT_ZUSCHLAG_S = 0.5
OHNE_FORTSCHRITT_HOECHSTENS_S = 3.0
# Gleicher Anlauf (Anlauf-Sicherung, KONZEPT 10.20 b): Laufen die Räder
# höchstens so weit nacheinander an, sind sie gleich angelaufen. Grenze: die
# Bestätigungszeit des Fahrtors (freikommen_gleichlauf.BESTAETIGUNG_S, 0,2 s):
# Ein Rad, das später als ein bestätigtes anläuft, hält dort den Anlauf auf.
# Am Roboter gemessen: Richtungswechsel am Rad meist 0,15 s, einmal 1,05 s
# (K-6j), mit der Rampe des Glätters 1,25 bis 3 s (K-6h). Ungleicher Anlauf:
# kein Vorschlag für den Beleg der Probe, neu entscheiden.
ANLAUF_UNTERSCHIED_MAX_S = freikommen_gleichlauf.BESTAETIGUNG_S
# /cmd_vel mindestens so weit rückwärts: Monitor reicht durch (80 % des
# Befehls; bis zur Gegenprüfung F0 fest 0,04 bei 0,049 m/s)
MONITOR_DURCH_AB = 0.8 * abs(V_RUECK)
GLAETTER_FRIST_S = 0.5       # nur Modell: velocity_timeout (nav2_params_real.yaml)

# Phase: Kennung -> (Beschreibung, Abschnitte [(Dauer s, v oder None = nichts senden, Name)])
PHASEN = {
    'S': ('aus dem Stand rückwärts, dann Null',
          ((4.0, V_RUECK, 'rückwärts'), (PAUSE_S, 0.0, 'Null'))),
    'V': ('nach Vorwärtsfahrt rückwärts',
          ((2.0, V_VOR, 'vorwärts'), (0.5, 0.0, 'Null'), (4.0, V_RUECK, 'rückwärts'),
           (PAUSE_S, 0.0, 'Null'))),
    'K': ('Nachlauf aus voller Rückwärtsfahrt',
          ((1.5, V_RUECK, 'rückwärts'), (PAUSE_S, 0.0, 'Null'))),
    'A': ('Halt über die Fristen (Befehl bleibt aus)',
          ((1.5, V_RUECK, 'rückwärts'), (PAUSE_S, None, 'ohne Befehl'))),
    'L': ('freies Labor: 0,40 m gerade rückwärts',
          ((L_ZEIT_S, V_RUECK, 'rückwärts bis 0,40 m'), (PAUSE_S, 0.0, 'Null'))),
}
PROGRAMME = {'FK-P': ('S', 'V', 'K', 'A'), 'FK-L': ('L',)}
# Phasen, in denen nach dem Rückwärtsabschnitt nichts gesendet wird
OHNE_BEFEHL = tuple(k for k, (_text, teile) in PHASEN.items()
                    if any(v is None for _d, v, _n in teile))


def _versatz_loesen(zeilen):
    """Kleinste Quadrate n·d = -c·dr in 2D -> (dx, dy) oder None (nicht in
    beiden Richtungen getragen: kleinster Eigenwert unter SCAN_MIN_GEWICHT)."""
    a = sum(nx * nx for nx, _ny, _c, _dr in zeilen)
    b = sum(nx * ny for nx, ny, _c, _dr in zeilen)
    d = sum(ny * ny for _nx, ny, _c, _dr in zeilen)
    mitte, halb = 0.5 * (a + d), math.hypot(0.5 * (a - d), b)
    if mitte - halb < SCAN_MIN_GEWICHT:
        return None
    bx = -sum(nx * c * dr for nx, _ny, c, dr in zeilen)
    by = -sum(ny * c * dr for _nx, ny, c, dr in zeilen)
    det = a * d - b * b
    return (d * bx - b * by) / det, (a * by - b * bx) / det


def scan_versatz_m(referenz, aktuell, range_min, range_max, angle_min, angle_increment):
    """Verschiebung des Lasers (m) zwischen zwei Scans gleicher Strahlenzahl.

    Punkt zu Fläche: Für jeden Strahl, der in beiden Scans gültig ist und
    dessen Fenster (etwa SCAN_FENSTER_M quer) im ersten Scan eine
    zusammenhängende Fläche zeigt, gibt die Normale n dieser Fläche (Gerade
    durch die Punkte des Fensters) und die Abstandsänderung dr die Gleichung
    n·d = -(n·u)·dr (u Strahlrichtung; genau für ebene Flächen, ohne
    Drehung). Gelöst in 2D mit kleinsten Quadraten, Ausreißer (Menschen,
    bewegte Dinge, Ecken) in zwei Durchgängen entfernt. None: nicht
    beurteilbar (Strahlenzahl, Werte, zu wenig tragende Flächen in einer
    Richtung).
    """
    if referenz is None or aktuell is None or len(referenz) != len(aktuell):
        return None
    try:
        r_min, r_max = float(range_min), float(range_max)
        start, schritt = float(angle_min), float(angle_increment)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(start) and math.isfinite(schritt) and schritt != 0.0):
        return None
    anzahl = len(referenz)

    def gueltig(r):
        return math.isfinite(r) and r_min <= r <= r_max

    # Punkte des ersten Scans und Summen für die Fenster (Präfixsummen)
    cosinus = [math.cos(start + i * schritt) for i in range(anzahl)]
    sinus = [math.sin(start + i * schritt) for i in range(anzahl)]
    summen = [(0, 0.0, 0.0, 0.0, 0.0, 0.0)]
    for i in range(anzahl):
        r = referenz[i]
        bruch = (not gueltig(r) or (i > 0 and not (
            gueltig(referenz[i - 1])
            and abs(r - referenz[i - 1]) <= SCAN_NACHBAR_SPRUNG_M)))
        x, y = (r * cosinus[i], r * sinus[i]) if gueltig(r) else (0.0, 0.0)
        b, sx, sy, sxx, sxy, syy = summen[-1]
        summen.append((b + bruch, sx + x, sy + y, sxx + x * x, sxy + x * y, syy + y * y))
    zeilen = []
    for i in range(anzahl):
        r0, r1 = referenz[i], aktuell[i]
        if not (gueltig(r0) and gueltig(r1)) or r0 <= 0.0:
            continue
        k = max(3, math.ceil(0.5 * SCAN_FENSTER_M / (r0 * abs(schritt))))
        if k > SCAN_FENSTER_MAX or i - k < 0 or i + k >= anzahl:
            continue
        n_fenster = 2 * k + 1
        oben, unten = summen[i + k + 1], summen[i - k]
        # Brüche im Fenster: der erste Strahl darf zum Vorgänger springen
        if oben[0] - summen[i - k + 1][0] > 0 or not gueltig(referenz[i - k]):
            continue
        mx, my = (oben[1] - unten[1]) / n_fenster, (oben[2] - unten[2]) / n_fenster
        cxx = (oben[3] - unten[3]) / n_fenster - mx * mx
        cxy = (oben[4] - unten[4]) / n_fenster - mx * my
        cyy = (oben[5] - unten[5]) / n_fenster - my * my
        richtung = 0.5 * math.atan2(2.0 * cxy, cxx - cyy)   # Richtung der Geraden
        nx, ny = -math.sin(richtung), math.cos(richtung)
        c = nx * cosinus[i] + ny * sinus[i]
        if abs(c) < SCAN_STREIFEND:
            continue
        zeilen.append((nx, ny, c, r1 - r0))
    versatz = _versatz_loesen(zeilen)
    for grenze in SCAN_AUSREISSER_M:
        if versatz is None:
            return None
        dx, dy = versatz
        zeilen = [z for z in zeilen if abs(z[0] * dx + z[1] * dy + z[2] * z[3]) <= grenze]
        versatz = _versatz_loesen(zeilen)
    return None if versatz is None else math.hypot(*versatz)


def befehl(kennung, t):
    """(Befehl v oder None, Name des Abschnitts) zur Zeit t seit Phasenbeginn."""
    von = 0.0
    for dauer, v, name in PHASEN[kennung][1]:
        if von - 1e-9 <= t < von + dauer - 1e-9:
            return v, name
        von += dauer
    return None, 'Ende'


def dauer(kennung):
    return sum(d for d, _v, _n in PHASEN[kennung][1])


def rueck_abschnitt(kennung):
    """(Beginn, Ende) des Abschnitts rückwärts einer Phase."""
    von = 0.0
    for d, v, _name in PHASEN[kennung][1]:
        if v is not None and v < 0.0:
            return von, von + d
        von += d
    return None


# --------------------------------------------------------------------------
# Auswertung (ohne ROS)
# --------------------------------------------------------------------------

def _rad_rpm_reihe(proben, index, zaehler, spanne=GLEITEND_S, schritt=0.05):
    """[(t, U/min)] je Rad aus der Encoderstellung, gleitend über ``spanne``."""
    if not proben or not zaehler:
        return []
    reihe = []
    t = proben[0]['t'] + spanne
    while t <= proben[-1]['t'] + 1e-9:
        rpm = basis.encoder_rpm(proben, t - spanne, t, index, zaehler, mindestens_s=spanne * 0.6)
        if rpm is not None:
            reihe.append((round(t, 3), rpm))
        t += schritt
    return reihe


def _soll_rpm(proben, von, bis, index):
    """Sollwert des Rads am Ende des Rückwärtsabschnitts (letzte Probe davor)."""
    werte = [p['soll'][index] for p in proben
             if von <= p['t'] < bis - 1e-6 and p['soll'][index] is not None]
    return werte[-1] if werte else None


def _meter_je_zaehlwert(parameter, zaehler):
    try:
        radius = float(parameter['wheel_radius_m'])
        getriebe = float(parameter['gear_ratio'])
    except (KeyError, TypeError, ValueError):
        return None
    if not (zaehler and radius > 0 and getriebe > 0):
        return None
    return 2.0 * math.pi * radius / (getriebe * zaehler)


def _weg_am_rad(proben, von, bis, index, je_zaehlwert):
    teil = [p['enc'][index] for p in proben if von <= p['t'] <= bis
            and p['enc'][index] is not None]
    if len(teil) < 2 or je_zaehlwert is None:
        return None
    gezaehlt = basis.entfalten(teil)
    return abs(gezaehlt[-1] - gezaehlt[0]) * je_zaehlwert


def _rampe(werte, von, bis, ziel):
    """Mittlere Rampe [m/s²] von 10 % bis 90 % des Ziels im Fenster, oder None."""
    teil = [(t, v) for t, v in werte if von <= t <= bis]
    if not teil or ziel == 0.0:
        return None
    t10 = next((t for t, v in teil if v / ziel >= 0.1), None)
    t90 = next((t for t, v in teil if v / ziel >= 0.9), None)
    if t10 is None or t90 is None or t90 <= t10:
        return None
    return abs(0.8 * ziel / (t90 - t10))


def auswerten_phase(kennung, proben, zaehler, parameter, glaetter=(), monitor=(), odom=(),
                    gesendet=()):
    """Kennzahlen einer Phase aus gespielten oder echten Proben.

    ``proben``: Zustand von base_hardware (antriebsprobe_richtung.probe_aus_zustand,
    t seit Phasenbeginn); ``glaetter``/``monitor``: [(t, v)]; ``odom``: [(t, x,
    y, gier)]; ``gesendet``: [(t, v)] des Werkzeugs (None: nichts gesendet).
    """
    abschnitt = rueck_abschnitt(kennung)
    ergebnis = {'phase': kennung, 'proben': len(proben)}
    if abschnitt is None or not proben:
        ergebnis['auswertbar'] = False
        return ergebnis
    von, bis = abschnitt
    # Ende des Befehls: erste gesendete Null bzw. Ende des Abschnitts
    ende_befehl = bis
    if kennung == 'L':
        rueck = [t for t, v in gesendet if v is not None and v < 0.0]
        ende_befehl = (max(rueck) + 1.0 / RATE_HZ) if rueck else von
    je_zaehlwert = _meter_je_zaehlwert(parameter, zaehler)
    raeder = {}
    for index, rad in enumerate(basis.RAD):
        reihe = _rad_rpm_reihe(proben, index, zaehler)
        soll = _soll_rpm(proben, von, ende_befehl, index)
        info = {'soll_rpm': soll}
        if soll is None or abs(soll) < basis.MIN_SOLL_RPM or not reihe:
            info['auswertbar'] = False
            raeder[rad] = info
            continue
        zeichen = 1.0 if soll > 0 else -1.0
        bewegt = next((t for t, rpm in reihe if t >= von
                       and rpm * zeichen >= RICHTUNG_AB * abs(soll)), None)
        neunzig = next((t for t, rpm in reihe if t >= von and rpm * zeichen >= 0.9 * abs(soll)),
                       None)
        steht = next((t for t, rpm in reihe if t >= ende_befehl + GLEITEND_S
                      and abs(rpm) < STEHEN_RPM), None)
        info.update(
            auswertbar=True,
            verzug_s=None if bewegt is None else round(bewegt - von, 3),
            bis_90_s=None if neunzig is None else round(neunzig - von, 3),
            ist_rpm=basis.encoder_rpm(proben, max(von, ende_befehl - 1.5), ende_befehl, index,
                                      zaehler),
            nachlauf_s=None if steht is None else round(max(0.0, steht - ende_befehl), 3),
            nachlauf_m=_weg_am_rad(proben, ende_befehl,
                                   (steht if steht is not None else ende_befehl + NACHLAUF_BIS_S),
                                   index, je_zaehlwert))
        raeder[rad] = info
    ergebnis['raeder'] = raeder
    verzug = [raeder[r].get('verzug_s') for r in basis.RAD]
    ergebnis['anlauf_unterschied_s'] = (round(abs(verzug[0] - verzug[1]), 3)
                                        if all(v is not None for v in verzug) else None)
    ist = [raeder[r].get('ist_rpm') for r in basis.RAD]
    ergebnis['gleichlauf'] = (round(abs(ist[0]) / abs(ist[1]), 3)
                              if all(i is not None for i in ist) and abs(ist[1]) > 1e-6 else None)
    ergebnis['rampe_auf_mps2'] = _rampe(glaetter, von, ende_befehl, V_RUECK)
    nach = [(t, v) for t, v in glaetter if t >= ende_befehl]
    if nach:
        start = nach[0][1]
        ergebnis['rampe_ab_mps2'] = _rampe([(t, start - v) for t, v in nach], ende_befehl,
                                           ende_befehl + NACHLAUF_BIS_S, start)
    else:
        ergebnis['rampe_ab_mps2'] = None
    rueck_monitor = [v for t, v in monitor if von <= t <= ende_befehl + 1.0]
    ergebnis['monitor_reicht_durch'] = (min(rueck_monitor) <= -MONITOR_DURCH_AB
                                        if rueck_monitor else None)
    if odom:
        x0, y0, g0 = next(((x, y, g) for t, x, y, g in odom if t >= von), odom[0][1:])
        x1, y1, g1 = odom[-1][1:]
        c, s = math.cos(g0), math.sin(g0)
        laengs = c * (x1 - x0) + s * (y1 - y0)
        quer = -s * (x1 - x0) + c * (y1 - y0)
        ergebnis['odom'] = {'strecke_m': round(-laengs, 4), 'seitlich_m': round(quer, 4),
                            'gier_grad': round(math.degrees(
                                math.atan2(math.sin(g1 - g0), math.cos(g1 - g0))), 2)}
    ergebnis['auswertbar'] = all(raeder[r].get('auswertbar') for r in basis.RAD)
    return ergebnis


def _nachlaeufe(phasen, mit_befehl):
    return [rad.get('nachlauf_m') for p in phasen if (p['phase'] not in OHNE_BEFEHL) == mit_befehl
            for rad in (p.get('raeder') or {}).values() if rad.get('nachlauf_m') is not None]


def vorschlaege(phasen):
    """Vorschläge für Anhalteweg und Frist ohne Fortschritt.

    Anhalteweg aus dem Nachlauf nach einer gesendeten Null (S, V, K, L): Am
    Ende der Rückfahrt sendet das Fahrtor selbst Nullen. Phase A (Befehl
    bleibt aus, Halt über die Fristen von Glätter und Basis) gibt es mit dem
    Fahrtor nicht, es sendet bei altem Eingang sofort null; ihr Nachlauf
    steht getrennt im Bericht. Verzug aus allen Phasen."""
    nachlauf = _nachlaeufe(phasen, True)
    ohne_befehl = _nachlaeufe(phasen, False)
    verzug = [rad.get('verzug_s') for p in phasen for rad in (p.get('raeder') or {}).values()
              if rad.get('verzug_s') is not None]
    fehlt_verzug = any(rad.get('auswertbar') and rad.get('verzug_s') is None
                       for p in phasen for rad in (p.get('raeder') or {}).values())
    anhalteweg = None
    if nachlauf:
        gerastert = math.ceil(max(nachlauf) / ANHALTEWEG_RASTER_M - 1e-9) * ANHALTEWEG_RASTER_M
        anhalteweg = round(max(gerastert, freikommen_spur.ANHALTEWEG_M), 4)
    frist = None if not verzug else round(max(verzug) + OHNE_FORTSCHRITT_ZUSCHLAG_S, 3)
    monitor = [p.get('monitor_reicht_durch') for p in phasen
               if p.get('monitor_reicht_durch') is not None]
    nicht_fahren = (frist is None or fehlt_verzug
                    or frist > OHNE_FORTSCHRITT_HOECHSTENS_S)
    # Gleicher Anlauf: jede Phase mit Rädern hat für beide einen Verzug, und
    # sie liegen höchstens ANLAUF_UNTERSCHIED_MAX_S auseinander
    mit_raedern = [p for p in phasen if p.get('raeder')]
    unterschiede = [p.get('anlauf_unterschied_s') for p in mit_raedern]
    gemessen = [u for u in unterschiede if u is not None]
    gleicher_anlauf = bool(mit_raedern) and len(gemessen) == len(unterschiede) and all(
        u <= ANLAUF_UNTERSCHIED_MAX_S + 1e-9 for u in gemessen)
    return {
        'anhalteweg_m': anhalteweg,
        'ohne_fortschritt_s': frist,
        'nicht_fahren': nicht_fahren,
        'groesster_nachlauf_m': max(nachlauf) if nachlauf else None,
        'groesster_verzug_s': max(verzug) if verzug else None,
        'nachlauf_ohne_befehl_m': max(ohne_befehl) if ohne_befehl else None,
        'monitor_reicht_durch': all(monitor) if monitor else None,
        'groesster_anlauf_unterschied_s': max(gemessen) if gemessen else None,
        'gleicher_anlauf': gleicher_anlauf,
        # Vorschlag: dieses Archiv als Beleg der Antriebsprobe rückwärts; nur
        # bei gleichem Anlauf und wenn nichts gegen das Fahren spricht
        'beleg_vorschlag': gleicher_anlauf and not nicht_fahren,
    }


def auswerten(ergebnis):
    """Alle Phasen und Vorschläge aus einem gespeicherten oder gespielten Lauf."""
    phasen = []
    for lauf in ergebnis.get('laeufe') or []:
        proben = [dict(p, soll=tuple(p['soll']), reg=tuple(p['reg']), enc=tuple(p['enc']),
                       cmd=tuple(p['cmd'])) for p in lauf.get('proben') or []]
        phasen.append(auswerten_phase(
            lauf['phase'], proben, ergebnis.get('zaehler_je_umdrehung'),
            ergebnis.get('parameter_basis') or {}, [tuple(x) for x in lauf.get('glaetter', [])],
            [tuple(x) for x in lauf.get('monitor', [])], [tuple(x) for x in lauf.get('odom', [])],
            [tuple(x) for x in lauf.get('gesendet', [])]))
    return phasen, vorschlaege(phasen)


def _zahl(wert, stellen=2, einheit=''):
    if wert is None:
        return '–'
    return f'{wert:.{stellen}f}'.replace('.', ',') + einheit


def zeilen(phasen, gesamt):
    """Bericht (nur Zahlen, keine Lagen)."""
    z = []
    for p in phasen:
        kopf = f"Phase {p['phase']} ({PHASEN[p['phase']][0]})"
        if not p.get('raeder'):
            z.append(f'{kopf}: nicht auswertbar')
            continue
        teile = []
        for rad, info in p['raeder'].items():
            if not info.get('auswertbar'):
                teile.append(f'{rad} nicht auswertbar')
                continue
            teile.append(f"{rad} Verzug {_zahl(info['verzug_s'])} s, 90 % nach "
                         f"{_zahl(info['bis_90_s'])} s, Nachlauf {_zahl(info['nachlauf_m'], 3)} m "
                         f"in {_zahl(info['nachlauf_s'])} s")
        teile.append(f"Anlaufunterschied {_zahl(p.get('anlauf_unterschied_s'))} s")
        teile.append(f"Gleichlauf {_zahl(p.get('gleichlauf'))}")
        teile.append(f"Rampe des Glätters auf {_zahl(p.get('rampe_auf_mps2'))} m/s², ab "
                     f"{_zahl(p.get('rampe_ab_mps2'))} m/s²")
        teile.append('Monitor reicht rückwärts durch' if p.get('monitor_reicht_durch')
                     else 'Monitor reicht NICHT rückwärts durch'
                     if p.get('monitor_reicht_durch') is False else 'Monitor nicht gemessen')
        if p.get('odom'):
            o = p['odom']
            teile.append(f"Strecke {_zahl(o['strecke_m'], 3)} m, seitlich "
                         f"{_zahl(o['seitlich_m'], 3)} m, Gier {_zahl(o['gier_grad'], 1)} Grad")
        z.append(f'{kopf}: ' + '; '.join(teile))
    z.append(f"Vorschlag Anhalteweg (ANHALTEWEG_M): {_zahl(gesamt['anhalteweg_m'], 3)} m "
             f"(größter Nachlauf {_zahl(gesamt['groesster_nachlauf_m'], 3)} m, auf 5 mm "
             f"aufgerundet, mindestens {_zahl(freikommen_spur.ANHALTEWEG_M, 3)} m)")
    if gesamt.get('nachlauf_ohne_befehl_m') is not None:
        z.append(f"Nachlauf ohne Befehl (Phase A, Fristen von Glätter und Basis): "
                 f"{_zahl(gesamt['nachlauf_ohne_befehl_m'], 3)} m (nicht im Vorschlag: mit "
                 'Fahrtor gibt es diesen Fall nicht)')
    z.append(f"Vorschlag Frist ohne Fortschritt: {_zahl(gesamt['ohne_fortschritt_s'])} s "
             f"(größter Verzug {_zahl(gesamt['groesster_verzug_s'])} s + 0,5 s)"
             + (' – NICHT FAHREN, neu entscheiden (über 3,0 s oder ein Rad bewegte sich nicht)'
                if gesamt['nicht_fahren'] else ''))
    grenze = _zahl(ANLAUF_UNTERSCHIED_MAX_S)
    unterschied = _zahl(gesamt.get('groesster_anlauf_unterschied_s'))
    if gesamt.get('beleg_vorschlag'):
        z.append(f'Vorschlag Beleg (RUECKWAERTS_PROBE): dieses Archiv – beide Räder liefen '
                 f'gleich an (größter Anlaufunterschied {unterschied} s, Grenze {grenze} s)')
    elif not gesamt.get('gleicher_anlauf'):
        z.append(f'KEIN Vorschlag Beleg (RUECKWAERTS_PROBE): die Räder liefen nicht gleich an '
                 f'(größter Anlaufunterschied {unterschied} s, Grenze {grenze} s, oder ein Rad '
                 'ohne gemessenen Anlauf) – neu entscheiden')
    else:
        z.append('KEIN Vorschlag Beleg (RUECKWAERTS_PROBE): nicht fahren (siehe Frist)')
    z.append('Die Konstanten setzt ein eigener Commit mit diesem Archiv als Beleg '
             '(RUECKWAERTS_PROBE); dieses Werkzeug ändert nichts.')
    return z


# --------------------------------------------------------------------------
# Modell (ohne Roboter, ohne ROS)
# --------------------------------------------------------------------------

ZAEHLER_MODELL = basis.ZAEHLER_MODELL      # nur Modell: Zählwerte je Motorumdrehung
BASIS_PARAMETER = REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml'


def modell_parameter():
    """Radius und Getriebe aus base_hardware_params.yaml (nur für das Modell)."""
    try:
        text = BASIS_PARAMETER.read_text(encoding='utf-8')
    except OSError:
        return None
    werte = {}
    for name in ('wheel_radius_m', 'gear_ratio'):
        treffer = re.search(rf'^\s*{name}:\s*([0-9.]+)', text, re.M)
        if treffer is None:
            return None
        werte[name] = float(treffer.group(1))
    return werte


def modell_lauf(kennung, verzug_s=0.15, nachlauf_s=0.2, rampe=0.12, zaehler=ZAEHLER_MODELL,
                parameter=None, strecke_m=None, links_faktor=1.0, links_anlauf_s=0.0):
    """Ein Lauf gegen ein einfaches Modell: Glätter mit Rampe und Frist, Rad
    folgt nach ``verzug_s``, beim Langsamerwerden verzögert (nach
    ``nachlauf_s`` auf 5 %). ``links_faktor`` (nur Tests): Anteil, mit dem das
    linke Rad folgt; ``links_anlauf_s`` (nur Tests): so lange steht das linke
    Rad zu Beginn des Rückwärtsabschnitts noch (läuft verzögert an)."""
    parameter = parameter or modell_parameter()
    if parameter is None:
        raise RuntimeError(f'Modell braucht {BASIS_PARAMETER}')
    umfang = 2 * math.pi * parameter['wheel_radius_m']
    proben, glaetter, monitor, gesendet, odom = [], [], [], [], []
    v_glatt, enc, x = 0.0, [0.0, 0.0], 0.0
    verlauf = deque()
    verzoegert, rad_v = 0.0, 0.0
    letzter, letzter_t = 0.0, 0.0
    gesamt = dauer(kennung)
    k = 0
    while k / RATE_HZ < gesamt:
        t = k / RATE_HZ
        v, _name = befehl(kennung, t)
        if kennung == 'L' and v is not None and v < 0.0 and -x >= (
                (strecke_m or L_STRECKE_M) - freikommen_spur.ANHALTEWEG_M):
            v = 0.0
        gesendet.append((round(t, 3), v))
        if v is not None:
            letzter, letzter_t = v, t
        # Glätter: ohne neuen Befehl gilt der letzte bis velocity_timeout
        ziel = v if v is not None else (
            letzter if t - letzter_t < GLAETTER_FRIST_S else 0.0)
        schritt = rampe / RATE_HZ
        v_glatt += max(-schritt, min(schritt, ziel - v_glatt))
        glaetter.append((round(t, 3), v_glatt))
        monitor.append((round(t, 3), v_glatt))
        verlauf.append((t, v_glatt))
        while verlauf and verlauf[0][0] <= t - verzug_s:
            verzoegert = verlauf.popleft()[1]
        if abs(verzoegert) >= abs(rad_v) or verzoegert * rad_v < 0.0:
            rad_v = verzoegert
        else:
            # langsamer werden: das Rad folgt verzögert (nach nachlauf_s auf 5 %)
            rad_v += (verzoegert - rad_v) * min(1.0, 3.0 / (nachlauf_s * RATE_HZ))
            if abs(rad_v) < 1e-4:
                rad_v = 0.0
        rpm = rad_v / umfang * 60 * parameter['gear_ratio']
        rueck = rueck_abschnitt(kennung)
        links = links_faktor * (0.0 if rueck is not None
                                and rueck[0] <= t < rueck[0] + links_anlauf_s else 1.0)
        enc[0] += links * rpm / 60 / RATE_HZ * zaehler
        enc[1] -= rpm / 60 / RATE_HZ * zaehler          # rechts gespiegelt
        x += rad_v / RATE_HZ
        soll = v_glatt / umfang * 60 * parameter['gear_ratio']
        proben.append({'t': round(t, 4), 'soll': (soll, -soll),
                       'reg': (links * rpm, -rpm),
                       'enc': (int(round(enc[0])) & 0xFFFFFFFF, int(round(enc[1])) & 0xFFFFFFFF),
                       'cmd': (ziel, 0.0), 'aus': False, 'ok': True, '_v': rad_v})
        odom.append((round(t, 3), x, 0.0, 0.0))
        k += 1
    for p in proben:
        p.pop('_v')
    return {'phase': kennung, 'proben': proben, 'glaetter': glaetter, 'monitor': monitor,
            'gesendet': gesendet, 'odom': odom}


def modell_ergebnis(stufe='FK-P', wiederholungen=1, **modell):
    """Ein ganzer Lauf gegen das Modell, im Format von ``ros_lauf``."""
    return {'schema': SCHEMA, 'werkzeug': WERKZEUG, 'stufe': stufe, 'modell': True,
            'zaehler_je_umdrehung': modell.get('zaehler', ZAEHLER_MODELL),
            'parameter_basis': modell.get('parameter') or modell_parameter(),
            'abbruch': None,
            'laeufe': [modell_lauf(k, **modell) for k in PROGRAMME[stufe]
                       for _ in range(wiederholungen)]}


# --------------------------------------------------------------------------
# ROS (nur mit Freigabewort)
# --------------------------------------------------------------------------

def ros_lauf(args, programm, nur_vorpruefung=False):
    """Vorprüfung und (ohne ``nur_vorpruefung``) das Programm am Roboter.

    Getestet ohne ROS und ohne Antrieb gegen ein nachgebildetes rclpy
    (test_freikommen_probe_ros.py, seit der Gegenprüfung)."""
    stopp = {'grund': None}

    def anfrage(signum, _frame):
        stopp['grund'] = stopp['grund'] or f'Signal {signum}'

    import rclpy
    from geometry_msgs.msg import Twist
    from nav_msgs.msg import Odometry
    from rcl_interfaces.srv import GetParameters
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
    from sensor_msgs.msg import Imu, LaserScan
    from std_msgs.msg import Bool, String

    try:
        from rclpy.signals import SignalHandlerOptions
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    except (ImportError, TypeError):
        rclpy.init()
    signal.signal(signal.SIGINT, anfrage)
    signal.signal(signal.SIGTERM, anfrage)
    node = rclpy.create_node(KNOTEN, start_parameter_services=False)
    z = {'daten': None, 'zeit': None, 'kreisel': deque(), 'kreisel_zeit': None,
         'notaus': None, 'empfangen': 0, 'gesendet': 0, 'lauf': None, 'beginn': None,
         'gestartet': False, 'stand': None, 'odom': None, 'odom_zeit': None,
         'scan': None, 'scan_zeit': None, 'scan_grenzen': None, 'scan_ref': None,
         'scan_versatz': None, 'scan_ueber': 0}

    def jetzt_rel():
        return time.monotonic() - z['beginn']

    def on_zustand(msg):
        try:
            daten = json.loads(msg.data)
        except ValueError:
            return
        z['daten'], z['zeit'] = daten, time.monotonic()
        if z['lauf'] is not None:
            z['lauf']['proben'].append(basis.probe_aus_zustand(daten, jetzt_rel()))
        if z['stand'] is not None:
            z['stand'].append(basis.probe_aus_zustand(daten, time.monotonic()))

    def on_kreisel(msg):
        jetzt = time.monotonic()
        z['kreisel'].append((jetzt, float(msg.angular_velocity.z)))
        while z['kreisel'] and z['kreisel'][0][0] < jetzt - 2.0:
            z['kreisel'].popleft()
        z['kreisel_zeit'] = jetzt

    def on_twist(feld):
        def rueckruf(msg):
            if z['lauf'] is not None:
                z['lauf'][feld].append((round(jetzt_rel(), 4), float(msg.linear.x)))
        return rueckruf

    def on_odom(msg):
        p = msg.pose.pose
        q = p.orientation
        gier = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        if not all(math.isfinite(w) for w in (p.position.x, p.position.y, gier)):
            z['odom'], z['odom_zeit'] = None, None
            return
        z['odom'], z['odom_zeit'] = (p.position.x, p.position.y, gier), time.monotonic()
        if z['lauf'] is not None:
            z['lauf']['odom'].append((round(jetzt_rel(), 4), p.position.x, p.position.y, gier))

    def on_scan(msg):
        try:
            ranges = tuple(float(r) for r in msg.ranges)
            grenzen = (float(msg.range_min), float(msg.range_max),
                       float(msg.angle_min), float(msg.angle_increment))
        except (TypeError, ValueError):
            return
        z['scan'], z['scan_zeit'], z['scan_grenzen'] = ranges, time.monotonic(), grenzen
        if z['lauf'] is None:
            return
        if z['scan_ref'] is None:
            z['scan_ref'] = ranges        # erster Scan der Phase, Amadeus in Ruhe
            return
        versatz = scan_versatz_m(z['scan_ref'], ranges, *grenzen)
        z['scan_versatz'] = versatz
        if versatz is None or versatz > SCAN_BEWEGT_M:
            z['scan_ueber'] += 1
        else:
            z['scan_ueber'] = 0

    def on_befehl(_):
        z['empfangen'] += 1

    latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
    node.create_subscription(String, basis.ZUSTAND_TOPIC, on_zustand, 50)
    node.create_subscription(Imu, basis.KREISEL_TOPIC, on_kreisel, qos_profile_sensor_data)
    node.create_subscription(Bool, basis.NOTAUS_TOPIC,
                             lambda m: z.update(notaus=bool(m.data)), latched)
    node.create_subscription(Twist, BEFEHL_TOPIC, on_befehl, 50)
    node.create_subscription(Twist, GLAETTER_TOPIC, on_twist('glaetter'), 50)
    node.create_subscription(Twist, MONITOR_TOPIC, on_twist('monitor'), 50)
    node.create_subscription(Odometry, ODOM_TOPIC, on_odom, 50)
    if args.stufe == 'FK-P':
        node.create_subscription(LaserScan, SCAN_TOPIC, on_scan, qos_profile_sensor_data)
    pub = node.create_publisher(Twist, BEFEHL_TOPIC, 10)

    def sende(v):
        if v is None:
            return
        msg = Twist()
        msg.linear.x = float(v)                    # nur gerade: w und alles andere null
        pub.publish(msg)
        z['gesendet'] += 1

    def takt():
        ende = time.monotonic() + 1.0 / RATE_HZ
        while True:
            rest = ende - time.monotonic()
            if rest <= 0:
                return
            rclpy.spin_once(node, timeout_sec=rest)

    def halt(sekunden):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            sende(0.0)
            takt()

    def parameter(knoten, namen):
        client = node.create_client(GetParameters, f'/{knoten}/get_parameters')
        if not client.wait_for_service(timeout_sec=3.0):
            return None
        werte = {}
        for name in namen:
            anfrage_p = GetParameters.Request()
            anfrage_p.names = [name]
            zukunft = client.call_async(anfrage_p)
            rclpy.spin_until_future_complete(node, zukunft, timeout_sec=3.0)
            antwort = zukunft.result() if zukunft.done() else None
            if antwort is not None and len(antwort.values) == 1:
                wert = antwort.values[0]
                werte[name] = (list(wert.double_array_value) if wert.type == 8
                               else basis._parameterwert(wert))
            else:
                werte[name] = None
        return werte

    def odom_frisch(jetzt):
        return (z['odom'] is not None and z['odom_zeit'] is not None
                and 0.0 <= jetzt - z['odom_zeit'] <= ODOM_MAX_ALTER_S)

    def laser_frisch(jetzt):
        return (z['scan'] is not None and z['scan_zeit'] is not None
                and 0.0 <= jetzt - z['scan_zeit'] <= SCAN_MAX_ALTER_S)

    def stoerung(kennung, start_lage):
        jetzt = time.monotonic()
        if stopp['grund']:
            return stopp['grund']
        if z['notaus'] is True:
            return 'NOT-AUS gemeldet'
        if z['zeit'] is None or jetzt - z['zeit'] > basis.ZUSTAND_MAX_ALTER_S:
            return 'Zustand von base_hardware fehlt oder ist veraltet'
        gruende = basis.zustand_gruende(z['daten'])
        if gruende:
            return 'base_hardware: ' + '; '.join(gruende)
        if z['kreisel_zeit'] is None or jetzt - z['kreisel_zeit'] > basis.KREISEL_MAX_ALTER_S:
            return 'Kreisel fehlt oder ist veraltet'
        mittel = basis.kreisel_mittel(z['kreisel'], jetzt)
        if mittel is not None and abs(mittel) > basis.KREISEL_GRENZE:
            return (f'Kreisel misst Drehung ({mittel:+.3f} rad/s)'
                    + (': Amadeus ist nicht aufgebockt' if args.stufe == 'FK-P' else ''))
        if args.stufe == 'FK-P':
            if not laser_frisch(jetzt):
                return f'Laser ({SCAN_TOPIC}) fehlt oder ist veraltet'
            if z['scan_ueber'] >= SCAN_BEWEGT_SCANS:
                versatz = z['scan_versatz']
                return ('Laser sieht Bewegung ('
                        + ('nicht beurteilbar' if versatz is None
                           else f'Versatz {versatz:.3f} m')
                        + '): Amadeus ist nicht aufgebockt')
        fremd = max(0, z['empfangen'] - z['gesendet'])
        if fremd > basis.FREMD_MAX:
            return f'fremder Sender auf {BEFEHL_TOPIC} ({fremd} Nachrichten über den eigenen)'
        if not odom_frisch(jetzt):
            return f'Odometrie ({ODOM_TOPIC}) fehlt oder ist älter als {ODOM_MAX_ALTER_S:.1f} s'
        if start_lage is None:
            return 'Startlage der Phase fehlt (keine Odometrie zu Beginn)'
        if kennung == 'L':
            x0, y0, g0 = start_lage
            x1, y1, _ = z['odom']
            c, s = math.cos(g0), math.sin(g0)
            laengs = c * (x1 - x0) + s * (y1 - y0)
            quer = -s * (x1 - x0) + c * (y1 - y0)
            if -laengs > L_ABBRUCH_M:
                return f'Strecke über {L_ABBRUCH_M:.2f} m'
            if abs(quer) > L_SEITE_M:
                return f'seitlich mehr als {L_SEITE_M:.2f} m'
        return None

    ergebnis = {'schema': SCHEMA, 'werkzeug': WERKZEUG, 'stufe': args.stufe,
                'freigabe': args.freigabe, 'zeit': time.strftime('%Y-%m-%dT%H:%M:%S'),
                'programm': list(programm), 'vorpruefung': [], 'abbruch': None,
                'laeufe': [], 'zaehler_je_umdrehung': None}
    try:
        frist = time.monotonic() + basis.WARTEN_S
        while (time.monotonic() < frist and not stopp['grund']
               and (z['daten'] is None or z['kreisel_zeit'] is None or z['odom'] is None)):
            rclpy.spin_once(node, timeout_sec=0.1)
        gruende = []
        werte = parameter(BASIS, ('accel_ms', 'decel_ms', 'gear_ratio', 'wheel_radius_m'))
        ergebnis['parameter_basis'] = werte
        if werte is None:
            gruende.append(f'Parameter von {BASIS} nicht lesbar')
        elif werte.get('accel_ms') != basis.ANFAHR_MS:
            gruende.append(f"Anfahrzeit {werte.get('accel_ms')} ms statt {basis.ANFAHR_MS} ms")
        glaetter = parameter(GLAETTER, ('min_velocity',))
        ergebnis['glaetter_min_velocity'] = None if glaetter is None else glaetter.get(
            'min_velocity')
        mv = ergebnis['glaetter_min_velocity']
        if not (isinstance(mv, list) and len(mv) == 3 and mv[0] < 0.0):
            gruende.append(f'{GLAETTER} lässt rückwärts nicht durch (min_velocity {mv}): '
                           'nav2_freikommen.yaml nicht geladen')
        z['empfangen'], z['stand'] = 0, []
        frist = time.monotonic() + basis.LAUSCHEN_S
        while time.monotonic() < frist and not stopp['grund']:
            rclpy.spin_once(node, timeout_sec=0.05)
        stand, z['stand'] = z['stand'], None
        if z['empfangen']:
            gruende.append(f"auf {BEFEHL_TOPIC} sendet schon jemand ({z['empfangen']} "
                           'Nachrichten; ein Fahrtor oder Regler darf nicht laufen)')
        hoerer = [i.node_name for i in node.get_subscriptions_info_by_topic(BEFEHL_TOPIC)]
        sender = [i.node_name for i in node.get_publishers_info_by_topic(BEFEHL_TOPIC)]
        ergebnis['befehl_hoerer'], ergebnis['befehl_sender'] = sorted(hoerer), sorted(sender)
        if GLAETTER not in hoerer:
            gruende.append(f'{GLAETTER} hört nicht auf {BEFEHL_TOPIC}')
        if basis.fremde_teilnehmer(hoerer, {GLAETTER, KNOTEN}):
            gruende.append(f'fremde Empfänger auf {BEFEHL_TOPIC}: '
                           f'{basis.fremde_teilnehmer(hoerer, {GLAETTER, KNOTEN})}')
        if basis.fremde_teilnehmer(sender, {KNOTEN}):
            gruende.append(f'fremde Sender auf {BEFEHL_TOPIC}: '
                           f'{basis.fremde_teilnehmer(sender, {KNOTEN})}')
        zaehler = basis.zaehler_aus_zustand(z['daten'])
        ergebnis['zaehler_je_umdrehung'] = zaehler
        jetzt = time.monotonic()
        if z['zeit'] is None or jetzt - z['zeit'] > basis.ZUSTAND_MAX_ALTER_S:
            gruende.append('Zustand von base_hardware fehlt oder ist veraltet')
        else:
            gruende += basis.zustand_gruende(z['daten'])
            for i, rad in enumerate(basis.RAD):
                rpm = (basis.encoder_rpm(stand, stand[0]['t'], stand[-1]['t'], i, zaehler)
                       if stand else None)
                if rpm is None:
                    gruende.append(f'Rad {rad}: Stillstand nicht messbar (Encoder)')
                elif abs(rpm) > STEHEN_RPM:
                    gruende.append(f'Rad {rad} dreht schon ({rpm:+.1f} U/min)')
        if z['kreisel_zeit'] is None or jetzt - z['kreisel_zeit'] > basis.KREISEL_MAX_ALTER_S:
            gruende.append('Kreisel fehlt oder ist veraltet')
        if not odom_frisch(jetzt):
            gruende.append(f'Odometrie ({ODOM_TOPIC}) fehlt oder ist veraltet')
        if args.stufe == 'FK-P':
            if not laser_frisch(jetzt):
                gruende.append(f'Laser ({SCAN_TOPIC}) fehlt oder ist veraltet '
                               '(FK-P erkennt „nicht aufgebockt“ nur am Laser)')
            elif scan_versatz_m(z['scan'], z['scan'], *z['scan_grenzen']) is None:
                gruende.append(f'Laser ({SCAN_TOPIC}) nicht beurteilbar (zu wenig '
                               'Flächen in einer Richtung: Bewegung nicht erkennbar)')
        if z['notaus'] is True:
            gruende.append('NOT-AUS gemeldet')
        if stopp['grund']:
            gruende.append(f"{stopp['grund']} vor dem Start")
        ergebnis['vorpruefung'] = gruende
        if gruende:
            ergebnis['abbruch'] = 'vor dem Start: ' + '; '.join(gruende)
        elif nur_vorpruefung:
            print('Vorprüfung frei (nur Vorprüfung: kein Befehl gesendet).', flush=True)
        else:
            print(f'Vorprüfung frei; Probe {args.stufe} beginnt.', flush=True)
            z['gestartet'] = True
            halt(1.0)
            for kennung in programm:
                for nr in range(args.wiederholungen):
                    print(f'Phase {kennung} ({nr + 1}/{args.wiederholungen}): '
                          f'{PHASEN[kennung][0]}', flush=True)
                    lauf = {'phase': kennung, 'nr': nr + 1, 'proben': [], 'glaetter': [],
                            'monitor': [], 'odom': [], 'gesendet': []}
                    ergebnis['laeufe'].append(lauf)
                    z['beginn'] = time.monotonic()
                    z['scan_ref'], z['scan_versatz'], z['scan_ueber'] = None, None, 0
                    z['lauf'] = lauf
                    start_lage = z['odom'] if odom_frisch(time.monotonic()) else None
                    grund = None
                    while True:
                        t = jetzt_rel()
                        if t >= dauer(kennung):
                            break
                        grund = stoerung(kennung, start_lage)
                        if grund:
                            break
                        v, _name = befehl(kennung, t)
                        if kennung == 'L' and v is not None and v < 0.0:
                            # ohne Startlage oder Lage nie rückwärts (fail-closed)
                            if start_lage is None or z['odom'] is None:
                                v = 0.0
                            else:
                                x0, y0, g0 = start_lage
                                laengs = (math.cos(g0) * (z['odom'][0] - x0)
                                          + math.sin(g0) * (z['odom'][1] - y0))
                                if -laengs >= L_STRECKE_M - freikommen_spur.ANHALTEWEG_M:
                                    v = 0.0
                        sende(v)
                        lauf['gesendet'].append((round(t, 4), v))
                        takt()
                    z['lauf'] = None
                    if grund:
                        ergebnis['abbruch'] = f'Phase {kennung} ({nr + 1}): {grund}'
                        halt(1.0)
                        break
                    halt(PAUSE_S)
                if ergebnis['abbruch'] or stopp['grund']:
                    ergebnis['abbruch'] = ergebnis['abbruch'] or f"nach Phase {kennung}: " \
                        f"{stopp['grund']}"
                    break
    except Exception as fehler:  # noqa: BLE001 - erst Nullbefehle, dann melden
        ergebnis['abbruch'] = f'Fehler: {type(fehler).__name__}: {fehler}'
    finally:
        try:
            if z['gestartet']:
                halt(1.0)
        finally:
            node.destroy_node()
            rclpy.try_shutdown()
    return ergebnis


# --------------------------------------------------------------------------

def _schreiben(pfad, ergebnis):
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    with open(pfad, 'w', encoding='utf-8') as handle:
        json.dump(ergebnis, handle, ensure_ascii=False, indent=1)


def _zeigen(ergebnis):
    phasen, gesamt = auswerten(ergebnis)
    ergebnis['phasen'], ergebnis['vorschlaege'] = phasen, gesamt
    if ergebnis.get('abbruch'):
        print(f"ABBRUCH: {ergebnis['abbruch']}")
    for zeile in zeilen(phasen, gesamt):
        print(zeile)
    return gesamt


def freigabe_gruende(args):
    """Gründe, aus denen das Werkzeug nicht sendet (leer: es darf)."""
    gruende = []
    if args.stufe not in STUFEN:
        gruende.append(f'unbekannte Stufe {args.stufe!r} (FK-P oder FK-L)')
        return gruende
    if args.freigabe != args.stufe:
        gruende.append(f'--freigabe {args.stufe} fehlt (Freigabewort des Auftrags)')
    if args.stufe == 'FK-P' and not args.aufgebockt:
        gruende.append('--aufgebockt fehlt (FK-P: beide Räder hängen frei)')
    if args.stufe == 'FK-L' and not args.freies_labor:
        gruende.append('--freies-labor fehlt (FK-L: hinter Amadeus mindestens 1 m frei, '
                       'niemand dahinter)')
    if args.stufe == 'FK-P' and args.freies_labor:
        gruende.append('--freies-labor gehört zu FK-L, nicht zu FK-P')
    if args.stufe == 'FK-L' and args.aufgebockt:
        gruende.append('--aufgebockt gehört zu FK-P, nicht zu FK-L')
    if not args.json:
        gruende.append('--json fehlt (die Proben müssen gespeichert werden)')
    return gruende


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--stufe', choices=tuple(STUFEN), default='FK-P',
                        help='FK-P (aufgebockt, Phasen S, V, K, A) oder FK-L (freies Labor, L)')
    parser.add_argument('--freigabe', default='', help='muss genau gleich der Stufe sein')
    parser.add_argument('--aufgebockt', action='store_true',
                        help='FK-P: Amadeus steht aufgebockt, beide Räder hängen frei')
    parser.add_argument('--freies-labor', action='store_true',
                        help='FK-L: hinter Amadeus mindestens 1 m frei, niemand dahinter '
                             '(nach hinten sieht er nichts)')
    parser.add_argument('--wiederholungen', type=int, default=None,
                        help=f'je Phase (FK-P Vorgabe {WIEDERHOLUNGEN}, FK-L 1)')
    parser.add_argument('--json', help='Ergebnis mit Proben (lokal, nie ins Repository)')
    parser.add_argument('--modell', action='store_true',
                        help='ohne Roboter: gegen ein einfaches Modell (kein ROS, kein Antrieb)')
    parser.add_argument('--neu-auswerten', metavar='DATEI',
                        help='gespeicherte Proben eines Laufs neu auswerten (ohne Roboter)')
    parser.add_argument('--nur-vorpruefung', action='store_true',
                        help='nur die Prüfungen vor dem Start, sendet keinen Befehl')
    args = parser.parse_args(argv)
    if args.wiederholungen is None:
        args.wiederholungen = WIEDERHOLUNGEN if args.stufe == 'FK-P' else 1
    if not 1 <= args.wiederholungen <= 10:
        print('--wiederholungen von 1 bis 10.', file=sys.stderr)
        return 2
    programm = PROGRAMME[args.stufe]
    if args.neu_auswerten:
        with open(args.neu_auswerten, encoding='utf-8') as handle:
            _zeigen(json.load(handle))
        return 0
    if args.modell:
        ergebnis = modell_ergebnis(args.stufe, args.wiederholungen)
        print('Modell (ohne Roboter, ohne Antrieb)')
        _zeigen(ergebnis)
        if args.json:
            _schreiben(args.json, ergebnis)
        return 0
    if args.nur_vorpruefung:
        ergebnis = ros_lauf(args, programm, nur_vorpruefung=True)
        print(f"Vorprüfung: {'; '.join(ergebnis['vorpruefung']) or 'frei'}")
        return 0 if not ergebnis['vorpruefung'] else 1
    gruende = freigabe_gruende(args)
    if gruende:
        print('Keine Bewegung: ' + '; '.join(gruende) + '.', file=sys.stderr)
        return 2
    ergebnis = ros_lauf(args, programm)
    try:
        _zeigen(ergebnis)
    except Exception as fehler:  # noqa: BLE001 - die Proben werden trotzdem gespeichert
        print(f'Auswertung fehlgeschlagen: {type(fehler).__name__}: {fehler}')
    finally:
        _schreiben(args.json, ergebnis)
    return 0 if ergebnis['abbruch'] is None else 1


if __name__ == '__main__':
    sys.exit(main())

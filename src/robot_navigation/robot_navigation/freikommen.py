#!/usr/bin/env python3
"""Knoten freikommen: kurz gerade rueckwaerts an einer Engstelle (Commit F3).

Paket Freikommen (Entwurf Freikommen 3.3 und 4, Entscheidungen des
Integrators 4.1 bis 4.9). Der Baum der Raumfahrt mit Freikommen
(``navigate_to_pose_raumfahrt_freikommen.xml``) ruft diesen Knoten als
Aktionsserver ``freikommen`` (``nav2_msgs/action/BackUp``), wenn der heutige
Teilbaum scheitert. Der Knoten entscheidet, ob eine Rueckfahrt **sinnvoll**
ist (Halt des Reglers an einer Engstelle, die der Laser zeigt); ob sie
**zulaessig** ist, entscheidet allein das Fahrtor (eigene Spur, Lage,
Stetigkeit, Zaehler, Haltebereich, NOT-AUS). Er sendet nur auf
``/cmd_vel_freikommen_raw`` (Eingang Freikommen des Fahrtors, nie hinter das
Tor) und nur gerade rueckwaerts: v zwischen -0,036 m/s und 0, w = 0.

Amadeus setzt dabei selbst kurz zurueck. Nach hinten sieht er nichts
(Mastschatten): Hinter ihm nichts abstellen, solange er an einer Engstelle
steht. Dass dort frei ist, nimmt nur die Spurregel des Fahrtors an (eben
selbst vorwaerts befahren).

Ablauf je Anfrage (``FreikommenAblauf``, ROS-frei, unten; Entwurf 4):

1. ``prueft`` (kein Fahrbefehl): Eingaenge frisch (Stand des Fahrtors,
   Odometrie, zwei Scans plausibel, Missionsstatus), sonst ``eingang_alt``;
   Raumfahrt laeuft in fahre_zum_raum, sonst ``mission_beendet``; 0,3 s
   Stillstand binnen 2 s, sonst ``kein_stillstand``; Haltebereich StopVorne
   belegt (in einem der zwei Scans), sonst weiter: ``haltebereich_belegt``;
   Anlass ``regler`` (freikommen_befund.anlass), sonst ``keine_engstelle``
   mit Untergrund oder ``kein_laserhindernis``; Laserpunkte im Rand um die
   Kontur in beiden Scans, sonst ``keine_engstelle``/``nichts_im_rand``;
   Zaehler (2 je Stelle, 4 je Fahrt), sonst ``versuche``; Vorschau des
   Haltebereichs mindestens ZUL_MIN_M, sonst
   ``haltebereich_belegt``/``wuerde_belegt``.
2. ``faehrt_zurueck``: 20 Hz gerade rueckwaerts, im Anlauf v = -0,008
   (Anlauf-Sicherung, KONZEPT 10.20 b, ``freikommen_gleichlauf``): erst
   wenn der Stand des Fahrtors ``gleichlauf`` meldet (beide Raeder folgen),
   Rampe mit 0,04 m/s^2 bis -0,036; meldet das Tor den Gleichlauf nicht
   mehr, wieder -0,008. Meldet das Fahrtor binnen 0,5 s
   keine Freigabe (``aktiv``), endet die Anfrage mit seinem Grund
   (``keine_spur``, ``spur_zu_alt``, ``spur_zu_kurz``, sonst
   ``tor_gesperrt``). Bis zur Freigabe meldet der Stand weiter ``prueft``
   (seit der Gegenpruefung; ``gemeldeter_zustand``). Ende der Fahrt: Ziel
   (zulaessig laut Tor, Vorschau, Ziel der Aktion; minus zwei Anhaltewege)
   oder ``weg`` des Fahrtors
   erreicht, oder nach mindestens 0,15 m der Drehring in drei Scans frei.
   Abbruch: Fahrtor beendet (``abweichung``, ``haltebereich_belegt``,
   ``zeit``, ``ohne_fortschritt``, sonst ``tor_gesperrt``), kein
   Fortschritt unter 0,15 m
   (``ohne_fortschritt``), Frist (``zeit``), alte Eingaenge
   (``eingang_alt``), Raumfahrt vorbei (``mission_beendet``),
   Abbruchwunsch (``abgebrochen``, CANCELED).
3. ``haelt_an``: fuenf Nullen, hoechstens 1 s auf Stillstand warten, dann
   SUCCEEDED ``zurueckgesetzt`` (eine weitere Rueckfahrt waere erlaubt)
   oder ABORTED ``letzte_rueckfahrt`` (die Fahrt endet, Amadeus steht frei).

Im Paket Annaeherung (Parameter ``annaeherung``, KONZEPT 10.44) ist der Anlass
auch ``monitor``: Der Kollisionsmonitor hielt Nav2 an, obwohl es fahren wollte
(``freikommen_befund.MonitorHalt``), hoechstens ``anfrage_frist_s`` her. Einen
Haltebereich vor der Kontur gibt es dort nicht; gesperrt ist nur mit mehr als
drei Laserpunkten im Gehaeuse selbst (``FREIKOMMEN_KOERPER``). Zurueck darf er
nur, wenn der Tuerweg-Planer es kurz vorher erlaubt hat (Thema
``/tuerweg/rueckzug_json``): Amadeus steht an einer engen Tuer seines Wegs, und
vor ihm steht nichts, das nicht zur Karte gehoert (etwa eine Person); sonst
``keine_engstelle``/``keine_enge_tuer``. Grenzen der
Rueckfahrt: ``freikommen_gleichlauf.ART_FLAECHE`` (0,0196 m/s, hoechstens
0,24 m, Regel des Fahrtors: nur dorthin, wo das Gehaeuse eben war).

Der Endstand wird **vor** dem Ergebnis veroeffentlicht. Der Knoten wartet
auf niemanden: Bei Abbruchwunsch, Ende der Raumfahrt und jedem Fehler
sendet er Nullen und veroeffentlicht seinen Endstand, gleich ob der Baum
noch zuhoert. Ein zweites Ziel waehrend einer Anfrage endet sofort ABORTED
(``belegt``) ohne Wirkung auf die laufende.

Ausfuehrung wie das Fahrtor am Jetson ohne Antrieb (Entwurf 3.3, P10):
``MultiThreadedExecutor`` mit zwei Straengen und ``spin_passive_gate``.
Abos und Zeitgeber laufen in der Vorgabegruppe nacheinander; der
Aktionsserver hat eine eigene, wiedereintretende Gruppe. Sein
``execute_callback`` ist eine gewoehnliche Funktion (keine wartende
Koroutine): Er gibt den Auftrag ueber ein Schloss an den Ablauf, wartet in
Scheiben von 50 ms auf dessen Ende und setzt das Ergebnis; er sendet nie
selbst.
"""

from collections import deque
import json
import math
import secrets
import threading
import time
from typing import Optional

import rclpy
from geometry_msgs.msg import Twist
from nav2_msgs.action import BackUp
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import ParameterDescriptor
from rclpy._rclpy_pybind11 import RCLError
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy,
    qos_profile_sensor_data,
)
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from robot_navigation import freikommen_befund as befund
from robot_navigation import freikommen_gleichlauf
from robot_navigation import freikommen_rueckfolger as rueckfolger
from robot_navigation import freikommen_spur
from robot_navigation import freikommen_weg
from robot_navigation import turn_area
from robot_navigation.cmd_vel_mission_gate import (
    FREIKOMMEN_ANFRAGE_SCHEMA,
    FREIKOMMEN_ANFRAGE_THEMA,
    FREIKOMMEN_GEBOGEN_STAND_SCHEMA,
    FREIKOMMEN_WEG_THEMA,
    FREIKOMMEN_HALT_MEHR_ALS,
    FREIKOMMEN_HALTEBEREICH,
    FREIKOMMEN_KOERPER,
    FREIKOMMEN_MAX_JE_FAHRT,
    FREIKOMMEN_MAX_JE_STELLE,
    FREIKOMMEN_MAX_RUECK_MPS,
    FREIKOMMEN_ODOM_ALTER_S,
    FREIKOMMEN_RAD_ALTER_S,
    FREIKOMMEN_RAD_THEMA,
    FREIKOMMEN_RUHE_MPS,
    FREIKOMMEN_RUHE_RADPS,
    FREIKOMMEN_STAND_SCHEMA,
    FREIKOMMEN_STELLE_M,
    ROOM_SCAN_MIN_VALID_POINTS,
    fahrt_beendet,
    freikommen_room_status,
    room_scan_plausible,
    spin_passive_gate,
)

NODE_NAME = 'freikommen'
ACTION_NAME = 'freikommen'
# Fest, kein Parameter: einziger Sender auf den Eingang Freikommen des
# Fahrtors (nie hinter das Tor). Eine Umbenennung setzt keine Startdatei.
COMMAND_TOPIC = '/cmd_vel_freikommen_raw'
COMMAND_RATE_HZ = 20.0                 # wie publish_rate_hz des Fahrtors
STATUS_RATE_HZ = 2.0                   # Stand: bei Aenderung und mit 2 Hz

# Schema des Stands (mission_manager.freikommen_meldung; ein Vertragstest
# vergleicht Felder, Zustaende und Kennwoerter).
STAND_SCHEMA = 'freikommen.v1'
STAND_FELDER = (
    'schema', 'start', 'fahrt', 'anfrage', 'zustand', 'kennwort',
    'untergrund', 'rueckfahrten_fahrt', 'rueckfahrten_stelle', 'strecke_m',
    'tor_grund')
ZUSTAENDE = ('bereit', 'prueft', 'faehrt_zurueck', 'haelt_an', 'fertig')
LAUFEND = ('prueft', 'faehrt_zurueck', 'haelt_an')
KENNWORT_ERFOLG = 'zurueckgesetzt'
KENNWORT_ABGEBROCHEN = 'abgebrochen'
# ``belegt`` traegt nur das Ergebnis eines zweiten, gleichzeitigen Ziels; der
# Stand der laufenden Anfrage bleibt davon unberuehrt.
KENNWORT_BELEGT = 'belegt'
KENNWOERTER = (
    KENNWORT_ERFOLG, 'letzte_rueckfahrt', 'keine_spur', 'spur_zu_kurz',
    'spur_zu_alt', 'haltebereich_belegt', 'kein_laserhindernis',
    'ohne_fortschritt', 'versuche', 'abweichung', 'zeit', 'eingang_alt',
    'tor_gesperrt', 'kein_stillstand', 'keine_engstelle', 'mission_beendet',
    KENNWORT_BELEGT, KENNWORT_ABGEBROCHEN,
    # gebogenes Freikommen (Commit G5/G4): Weg reicht nicht; Laser im Weg
    'weg_zu_kurz', 'weg_belegt')
# Gruende des Fahrtors, die als eigenes Kennwort enden (sonst tor_gesperrt)
TOR_SPURGRUENDE = (freikommen_spur.GRUND_KEINE_SPUR,
                   freikommen_spur.GRUND_SPUR_ZU_ALT,
                   freikommen_spur.GRUND_SPUR_ZU_KURZ)
# Gruende, mit denen das Fahrtor eine laufende Rueckfahrt beendet und die
# der Knoten als eigenes Kennwort meldet (zeit und ohne_fortschritt setzt das
# Tor seit der Gegenpruefung selbst durch; sonst tor_gesperrt)
TOR_EIGENE_KENNWOERTER = ('abweichung', 'haltebereich_belegt', 'zeit',
                          'ohne_fortschritt')

# Vorgaben der Parameter (Entwurf 3.3, je hergeleitet)
# Befohlenes Tempo rueckwaerts nach dem Gleichlauf: die Grenze des Fahrtors
# (freikommen_gleichlauf.FAHRT_MAX_MPS; mit stehendem Rad bleibt jede Ecke
# bei 0,050 m/s oder darunter). base_hardware rundet auf ganze Motor-U/min,
# 0,036 m/s ergibt 55 U/min = 0,0359 m/s (Vertragstest mit wheel_radius_m und
# gear_ratio). Bis zur Gegenpruefung F0 waren es 0,049 m/s.
BEFEHL_MPS = 0.036
# Drei Scanperioden; zwei Scans hintereinander muessen den Befund tragen.
SCAN_ALTER_S = 0.3
# Stand des Fahrtors kommt mit 5 Hz: zweieinhalb Perioden.
STAND_ALTER_S = 0.5
# Wie die Aktivierung im Fahrtor (FREIKOMMEN_RUHE_S).
STILLSTAND_S = 0.3
# Einzige Erkennung eines Hindernisses hinter Amadeus ist das Ausbleiben von
# Fortschritt. VORLAEUFIG: laengste in K-6j gemessene Reaktion eines Rades
# (Richtungswechsel 1,80 s) + Rampe 0,42 s + Reserve. Endgueltig aus der
# Antriebsprobe rueckwaerts (freikommen_probe.py, Entwurf 3.9): groesster
# Verzug rueckwaerts aus dem Stand + 0,5 s; ueber 3,0 s wird nicht gefahren.
OHNE_FORTSCHRITT_S = 2.5
# Halbes Spurraster.
FORTSCHRITT_M = 0.01

# Feste Groessen des Ablaufs
STILLSTAND_FRIST_S = 2.0       # so lange wird auf 0,3 s Stillstand gewartet
# Nach dem letzten Fahrbefehl an den Antrieb (/cmd_vel) laufen die Raeder erst an: Laufzeit
# 0,13 s, Schreibtakt bis 0,07 s, Rampe 0,1 s, dazu Rand (KONZEPT 10.48). Vorher zeigt die
# Odometrie noch Stillstand, und das Fahrtor beendete die Rueckfahrt gleich mit „anlauf“.
RUHE_NACH_BEFEHL_S = 0.4
BEFEHL_FAEHRT_MPS = 0.001      # darunter bewegt sich kein Rad (1 Motor-U/min: 0,65 mm/s)
BEFEHL_FAEHRT_RADPS = 0.005
TOR_ANTWORT_S = 0.5            # so lange wartet der Knoten auf ``aktiv``
# Gruende des Tors, die sich von selbst erledigen, sobald Amadeus ausgerollt ist
# und der Regler schweigt: dann wartet er STILLSTAND_FRIST_S. In der Simulation
# gab das Tor frei, waehrend der Knoten nach 0,5 s gerade aufgab.
TOR_GLEICH_VORBEI = ('kein_stillstand', 'konflikt')
# Erlaubnis des Tuerweg-Planers (tuerweg_planer.RUECKZUG_THEMA und -SCHEMA, ein
# Test vergleicht). Er sendet sie mit jeder Antwort auf die Frage nach dem Weg;
# der Baum ruft das Freikommen gleich danach oder nach hoechstens einem Warten
# (3 s) und einem Plan (2 s).
RUECKZUG_THEMA = '/tuerweg/rueckzug_json'
RUECKZUG_SCHEMA = 'tuerweg_rueckzug.v1'
RUECKZUG_ALTER_S = 6.0
NULLEN = 5                     # Nullbefehle nach jedem Senden
HALT_RUHE_S = 1.0              # nach den Nullen hoechstens so lange auf Ruhe
DREHRING_SCANS = 3             # so viele Scans hintereinander frei
ZEIT_RESERVE_S = 1.5           # Frist = Ziel / Tempo + ohne_fortschritt_s + Reserve
STATUS_ALTER_S = 1.0           # Missionsstatus (status_timeout_s des Fahrtors)
BEWEGT_ABSTAND_S = 0.1         # Odometrie fuer „bewegt“ hoechstens so dicht merken

# Gebogenes Freikommen (Commit G4, ENTWURF_GEBOGEN.md 3 und 6): Ohne
# Fortschritt endet der Knoten erst nach so langer Zeit. Um einen
# Richtungswechsel eines Rads faehrt der Rueckfolger bewusst langsam (halbes
# Anlauftempo, Servoverzug); 1 cm dauert dann bis 2,5 s. Unter der Grenze des
# Fahrtors (freikommen_weg.OHNE_FORTSCHRITT_S 3,5 s), damit der Knoten zuerst
# und mit eigenem Grund endet.
OHNE_FORTSCHRITT_GEBOGEN_S = 3.0
# Die ganze gebogene Anfrage (Warten auf Stillstand, Antwort des Fahrtors,
# Folgen) endet spaetestens so lange nach ihrem Beginn. Mit dem Anhalten
# (NULLEN / COMMAND_RATE_HZ + HALT_RUHE_S) und einem Takt bleibt sie unter dem
# Waechter des mission_manager (ANFRAGE_HOECHSTENS_S 20 s, ein Test haelt das
# fest). Befund der Gegenpruefung vom 15.12.2026: sonst bis 19,8 s; die Grenze
# kuerzt nur, wenn Stillstand und Antwort zusammen ueber 2,4 s dauern.
GEBOGEN_ANFRAGE_FRIST_S = 18.4
# Dieselbe Grenze fuer das Paket Annaeherung (dort wartet er am Tor laenger)
ANNAEHERUNG_ANFRAGE_FRIST_S = GEBOGEN_ANFRAGE_FRIST_S
# Gruende des Fahrtors bei einer abgelehnten Anfrage, die ein eigenes
# Kennwort ergeben (sonst tor_gesperrt mit Grund).
GEBOGEN_ANFRAGE_KENNWORT = {
    freikommen_weg.GRUND_KEINE_SPUR: 'keine_spur',
    freikommen_weg.GRUND_SPUR_ZU_ALT: 'spur_zu_alt',
    freikommen_weg.GRUND_SPUR_ZU_KURZ: 'weg_zu_kurz',
    freikommen_weg.GRUND_LAGE_NEBEN_SPUR: 'keine_spur',
    freikommen_weg.GRUND_WEG_BELEGT: 'weg_belegt',
    'haltebereich_belegt': 'haltebereich_belegt',
}
START_LOG_GEBOGEN = (
    'FREIKOMMEN GEBOGEN: Amadeus macht an einer Engstelle seine eben gefahrene '
    'Bewegung rueckwaerts rueckgaengig, auch Boegen und Drehen auf der Stelle '
    '(hoechstens {strecke:.2f} m Gehaeuseweg, Gehaeuse {tempo:.3f} m/s, jedes Rad '
    '{rad:.3f} m/s, nur ueber den Eingang Freikommen des Fahrtors {thema}, Weg '
    'vom Fahrtor). Nach hinten sieht er nichts: hinter ihm nichts abstellen, '
    'solange er an einer Engstelle steht.')

START_LOG_ANNAEHERUNG = (
    'FREIKOMMEN (Annaeherung): Haelt der Kollisionsmonitor Amadeus an einer '
    'engen Tuer an, setzt er selbst kurz zurueck (gerade, hoechstens {strecke:.2f} m, '
    '{tempo:.3f} m/s, nur wo sein Gehaeuse eben war, nur mit Erlaubnis des '
    'Tuerweg-Planers, nur ueber den Eingang Freikommen des Fahrtors {thema}). Nach '
    'hinten sieht er nichts: nicht hinter ihm stehen, nichts hinter ihm abstellen.')
START_LOG = (
    'FREIKOMMEN: Amadeus setzt an einer Engstelle selbst kurz zurueck (gerade, '
    'hoechstens {strecke:.2f} m, {tempo:.3f} m/s, nur ueber den Eingang '
    'Freikommen des Fahrtors {thema}). Nach hinten sieht er nichts: hinter ihm '
    'nichts abstellen, solange er an einer Engstelle steht.')


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{label} muss eine Zahl sein')
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f'{label} muss endlich sein')
    return value


def _positive(value, label):
    value = _number(value, label)
    if value <= 0.0:
        raise ValueError(f'{label} muss > 0 sein')
    return value


def _fresh(stamp, now, timeout_s):
    return stamp is not None and 0.0 <= now - stamp <= timeout_s


def protokoll_schreiben(logger, stufe, zeile):
    """Eine Zeile des Ablaufs mit ihrer Stufe ausgeben ('error', 'warn', 'info').

    rclpy merkt sich je Aufrufstelle (Datei und Zeile des Aufrufers) die Stufe und
    wirft beim naechsten Aufruf mit anderer Stufe ValueError ('Logger severity
    cannot be changed between calls'; unter Humble wie unter Jazzy). Darum hat
    jede Stufe ihre eigene Aufrufstelle. Vorher gab ein einziges
    getattr(logger, stufe)(zeile) nach der ersten Rueckfahrt erst 'warn', dann
    'info' aus, und der Knoten stuerzte ab (Befund der Freikommen-Reihe auf G4
    in der Simulation, 14.12.2026). Unbekannte Stufen als Warnung.
    """
    if stufe == 'error':
        logger.error(zeile)
    elif stufe == 'info':
        logger.info(zeile)
    else:
        logger.warn(zeile)


def _wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def tor_stand_lesen(text) -> Optional[dict]:
    """Stand des Fahrtors (fahrtor_freikommen.v1) oder None (fail-closed)."""
    if not isinstance(text, str) or len(text) > 4096:
        return None
    try:
        stand = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(stand, dict) or stand.get('schema') not in (
            FREIKOMMEN_STAND_SCHEMA, FREIKOMMEN_GEBOGEN_STAND_SCHEMA):
        return None
    aktiv = stand.get('aktiv')
    rueckfahrten = stand.get('rueckfahrten')
    werte = [stand.get('zulaessig_m'), stand.get('gefahren_m')]
    if not isinstance(aktiv, bool):
        return None
    if (isinstance(rueckfahrten, bool) or not isinstance(rueckfahrten, int)
            or rueckfahrten < 0):
        return None
    if not all(not isinstance(w, bool) and isinstance(w, (int, float))
               and math.isfinite(w) and w >= 0.0 for w in werte):
        return None
    sperrgrund, spur_grund = stand.get('sperrgrund'), stand.get('spur_grund')
    if not (isinstance(sperrgrund, str) and isinstance(spur_grund, str)
            and len(sperrgrund) <= 64 and len(spur_grund) <= 64):
        return None
    # Anlauf-Sicherung: ohne das Feld (aelteres Tor) kein Gleichlauf, der
    # Knoten bleibt im Anlauf; kein Wahrheitswert: unlesbar
    gleichlauf = stand.get('gleichlauf', False)
    if not isinstance(gleichlauf, bool):
        return None
    ergebnis = {'aktiv': aktiv, 'zulaessig_m': float(werte[0]),
                'gefahren_m': float(werte[1]), 'rueckfahrten': rueckfahrten,
                'sperrgrund': sperrgrund, 'spur_grund': spur_grund,
                'gleichlauf': gleichlauf, 'gebogen': False}
    if stand.get('schema') == FREIKOMMEN_GEBOGEN_STAND_SCHEMA:
        # Gebogenes Freikommen (Commit G2, G4): Anfrage und Weg
        ganz = [stand.get(n) for n in ('anfrage', 'stueckwechsel', 'weg_punkte')]
        meter = [stand.get(n) for n in ('weg_m', 'station_m', 'abstand_m')]
        if (stand.get('gebogen') is not True
                or not isinstance(stand.get('weg_bereit'), bool)
                or not all(not isinstance(z, bool) and isinstance(z, int) and z >= 0
                           for z in ganz)
                or not all(not isinstance(m, bool) and isinstance(m, (int, float))
                           and math.isfinite(m) and m >= 0.0 for m in meter)):
            return None
        ergebnis.update({'gebogen': True, 'anfrage': ganz[0],
                         'weg_bereit': stand['weg_bereit'],
                         'stueckwechsel': ganz[1], 'weg_punkte': ganz[2],
                         'weg_m': float(meter[0]), 'station_m': float(meter[1]),
                         'abstand_m': float(meter[2])})
    return ergebnis


def rueckzug_lesen(text) -> Optional[bool]:
    """Erlaubnis des Tuerweg-Planers; None bei jedem Formfehler."""
    try:
        daten = json.loads(text)
    except (ValueError, TypeError, RecursionError):
        return None
    if (not isinstance(daten, dict) or daten.get('schema') != RUECKZUG_SCHEMA
            or not isinstance(daten.get('erlaubt'), bool)):
        return None
    return daten['erlaubt']


class _Scan:
    __slots__ = ('zeit', 'gueltig', 'punkte', 'halt', 'rand', 'ring')

    def __init__(self, zeit, punkte, rand_m, drehring_m,
                 haltebereich=FREIKOMMEN_HALTEBEREICH):
        self.zeit = zeit
        self.gueltig = punkte is not None
        self.punkte = punkte or []
        if self.gueltig:
            self.halt = befund.punkte_im_haltebereich(self.punkte, haltebereich)
            self.rand = befund.punkte_im_rand(self.punkte, rand_m=rand_m)
            self.ring = befund.punkte_im_drehring(self.punkte, ring_m=drehring_m)
        else:
            self.halt = self.rand = self.ring = None


class FreikommenAblauf:
    """ROS-freier Ablauf einer Anfrage (Entwurf 4); Zeit monoton in s.

    Eingaben mit Zeit: ``tor_stand`` (gelesener Stand des Fahrtors oder
    None), ``odom``, ``scan`` (Punkte aus ``freikommen_befund.laserpunkte``
    oder None, wenn der Scan nicht plausibel ist), ``status`` (Missionsstatus
    als dict oder None), ``regler`` und ``tor_befehl`` (nur gelesen).
    ``anfrage_beginnen`` nimmt ein Ziel an (None: belegt), ``abbrechen``
    beendet es. ``tick`` liefert je Takt den Befehl v [m/s] (negativ oder
    0.0) oder None (nichts senden). ``ergebnis`` liefert nach dem Ende
    (Status, Kennwort); ``stand`` den Stand fuer den mission_manager.
    """

    def __init__(self, *, start=None, befehl_mps=BEFEHL_MPS,
                 rand_m=befund.RAND_M, punkte_mehr_als=befund.PUNKTE_MEHR_ALS,
                 regler_halt_s=befund.REGLER_HALT_S,
                 anfrage_frist_s=befund.ANFRAGE_FRIST_S,
                 gesperrt_ab_s=befund.GESPERRT_AB_S,
                 gesperrt_fenster_s=befund.GESPERRT_FENSTER_S,
                 bewegt_m=befund.BEWEGT_M, bewegt_rad=befund.BEWEGT_RAD,
                 scan_alter_s=SCAN_ALTER_S, stand_alter_s=STAND_ALTER_S,
                 stillstand_s=STILLSTAND_S,
                 ohne_fortschritt_s=OHNE_FORTSCHRITT_S,
                 fortschritt_m=FORTSCHRITT_M, drehring_m=befund.DREHRING_M,
                 gebogen=False, annaeherung=False):
        if not isinstance(gebogen, bool):
            raise ValueError('gebogen muss true oder false sein')
        if not isinstance(annaeherung, bool):
            raise ValueError('annaeherung muss true oder false sein')
        if gebogen and annaeherung:
            raise ValueError('annaeherung nur mit gerader Rueckfahrt (gebogen false)')
        self.gebogen = gebogen
        # Paket Annaeherung (KONZEPT 10.44): eigene Grenzen, eigener Anlass
        self.annaeherung = annaeherung
        self.art = (freikommen_gleichlauf.ART_FLAECHE if annaeherung
                    else freikommen_gleichlauf.ART_SPUR)
        self.haltebereich = FREIKOMMEN_KOERPER if annaeherung else FREIKOMMEN_HALTEBEREICH
        self.monitor = befund.MonitorHalt(befund.MONITOR_FENSTER_KNOTEN_S)
        self._faehrt_zeit = None        # letzter Fahrbefehl nach dem Kollisionsmonitor
        self._rueckzug_seit = None          # letzte Erlaubnis des Tuerweg-Planers
        self.befehl_mps = _positive(befehl_mps, 'befehl_mps')
        if self.befehl_mps > FREIKOMMEN_MAX_RUECK_MPS + 1e-12:
            raise ValueError(
                f'befehl_mps hoechstens {FREIKOMMEN_MAX_RUECK_MPS} m/s (Grenze des '
                'Fahrtors)')
        self.befehl_mps = min(self.befehl_mps, self.art.tempo_mps)
        self.rand_m = _positive(rand_m, 'rand_m')
        if (isinstance(punkte_mehr_als, bool) or not isinstance(punkte_mehr_als, int)
                or punkte_mehr_als < 0):
            raise ValueError('punkte_mehr_als muss eine ganze Zahl >= 0 sein')
        self.punkte_mehr_als = punkte_mehr_als
        self.regler_halt_s = _positive(regler_halt_s, 'regler_halt_s')
        self.anfrage_frist_s = _positive(anfrage_frist_s, 'anfrage_frist_s')
        self.gesperrt_ab_s = _positive(gesperrt_ab_s, 'gesperrt_ab_s')
        self.gesperrt_fenster_s = _positive(gesperrt_fenster_s, 'gesperrt_fenster_s')
        self.bewegt_m = _positive(bewegt_m, 'bewegt_m')
        self.bewegt_rad = _positive(bewegt_rad, 'bewegt_rad')
        self.scan_alter_s = _positive(scan_alter_s, 'scan_alter_s')
        self.stand_alter_s = _positive(stand_alter_s, 'stand_alter_s')
        self.stillstand_s = _positive(stillstand_s, 'stillstand_s')
        self.ohne_fortschritt_s = _positive(ohne_fortschritt_s, 'ohne_fortschritt_s')
        if self.ohne_fortschritt_s > 3.0:
            raise ValueError('ohne_fortschritt_s hoechstens 3,0 s (Entwurf 3.3)')
        self.fortschritt_m = _positive(fortschritt_m, 'fortschritt_m')
        self.drehring_m = _positive(drehring_m, 'drehring_m')
        self.start = start if isinstance(start, str) and start else secrets.token_hex(8)

        self.fahrt = 0
        self.anfrage = 0
        self.zustand = 'bereit'
        self.kennwort = ''
        self.untergrund = ''
        self.tor_grund = ''
        self.strecke_m = 0.0
        self.verlauf = befund.Befehlsverlauf(tor_frist_s=self.gesperrt_ab_s)
        self.stellen = befund.Stellen(
            FREIKOMMEN_MAX_JE_STELLE, FREIKOMMEN_MAX_JE_FAHRT, FREIKOMMEN_STELLE_M)
        # Eingaenge
        self._tor = None
        self._tor_zeit = None
        self._pose = None
        self._odom_zeit = None
        self._steht_seit = None
        self._bahn = deque()
        self._scans = deque(maxlen=2)
        self._status = None
        self._status_zeit = None
        self._in_fahrt = False
        self._fahrt_kommando = None
        # Anfrage
        self._ergebnisse = {}
        self._nullen = 0
        self._seit = None
        self._anfrage_seit = None
        self._ziel_obergrenze = freikommen_spur.RUECK_MAX_M
        self._tempo = self.befehl_mps
        self._vorschau_m = 0.0
        self._tor_vorher = 0
        self._aktiv = False
        self._start_pose = None
        self._fortschritt = None
        self._ziel_m = 0.0
        self._zeit_grenze = None
        self._ring_frei = 0
        self._gleichlauf_seit = None
        # Gebogenes Freikommen (Commit G4)
        self._v_ist = 0.0
        self._w_ist = 0.0
        # Radtempi (links, rechts) laut Radsensoren wie im Fahrtor, fuer die
        # Folgegrenze des Rueckfolgers
        self._raeder = None
        self._raeder_zeit = None
        self._anfrage_nr = secrets.randbelow(2 ** 30) + 1
        self.anfrage_ausgang = None    # vom Knoten zu senden (Nummer)
        self._weg_text = None
        self._phase = None             # anfrage, wartet, folgt
        self._folger = None
        self._befehl = None            # (v, w) dieses Takts oder None
        self.log = []

    # -- Eingaben -------------------------------------------------------
    def tor_stand(self, now, stand):
        self._tor = stand
        self._tor_zeit = now if stand is not None else None

    def raeder(self, now, links, rechts):
        """Gemessene Radtempi [m/s] (FREIKOMMEN_RAD_THEMA, wie das Fahrtor sie
        fuer den Gleichlauf rechnet); nicht endlich: keine."""
        try:
            werte = (float(links), float(rechts))
        except (TypeError, ValueError):
            werte = (math.nan, math.nan)
        if all(math.isfinite(wert) for wert in werte):
            self._raeder, self._raeder_zeit = werte, now
        else:
            self._raeder = self._raeder_zeit = None

    def odom(self, now, x, y, yaw, v, w):
        if not all(math.isfinite(value) for value in (x, y, yaw, v, w)):
            self._pose = None
            self._odom_zeit = None
            self._steht_seit = None
            return
        self._pose = (x, y, yaw)
        self._odom_zeit = now
        self._v_ist, self._w_ist = v, w
        if abs(v) <= FREIKOMMEN_RUHE_MPS and abs(w) <= FREIKOMMEN_RUHE_RADPS:
            if self._steht_seit is None:
                self._steht_seit = now
        else:
            self._steht_seit = None
        if not self._bahn or now - self._bahn[-1][0] >= BEWEGT_ABSTAND_S:
            self._bahn.append((now, x, y, yaw))
        while self._bahn and now - self._bahn[0][0] > self.gesperrt_fenster_s + 1.0:
            self._bahn.popleft()
        if self.annaeherung:
            self.monitor.lage(x, y, yaw, now)
        if self._in_fahrt:
            self.stellen.fortschritt(x, y)

    def scan(self, now, punkte):
        """Punkte eines plausiblen Scans (base_link) oder None (nicht plausibel)."""
        eintrag = _Scan(now, punkte, self.rand_m, self.drehring_m, self.haltebereich)
        self._scans.append(eintrag)
        if self.zustand == 'faehrt_zurueck' and self._aktiv:
            self._ring_frei = self._ring_frei + 1 if eintrag.ring == 0 else 0

    def status(self, now, status):
        """Missionsstatus; ein beobachteter Fahrtbeginn loescht Verlauf und Zaehler."""
        self._status = status
        self._status_zeit = now if isinstance(status, dict) else None
        if not isinstance(status, dict):
            return
        laeuft = not fahrt_beendet(status)
        kommando = status.get('active_command') if laeuft else None
        if laeuft and (not self._in_fahrt or kommando != self._fahrt_kommando):
            self.fahrt += 1
            self.verlauf.neue_fahrt()
            self.monitor.neue_fahrt()
            self.stellen.neue_fahrt()
            self._bahn.clear()
        self._in_fahrt = laeuft
        self._fahrt_kommando = kommando

    def regler(self, now, v, w):
        self.verlauf.regler(v, w, now)

    def tor_befehl(self, now, v, w):
        self.verlauf.tor(v, w, now)

    def rueckzug(self, now, text):
        """Erlaubnis des Tuerweg-Planers; ein Nein oder Unlesbares loescht sie."""
        self._rueckzug_seit = now if rueckzug_lesen(text) is True else None

    def _rueckzug_erlaubt(self, now):
        return (self._rueckzug_seit is not None
                and 0.0 <= now - self._rueckzug_seit <= RUECKZUG_ALTER_S)

    def monitor_eingang(self, now, v, w):
        """Befehl vor dem Kollisionsmonitor (/cmd_vel_smoothed)."""
        self.monitor.eingang(v, w, now)

    def monitor_ausgang(self, now, v, w):
        """Befehl nach dem Kollisionsmonitor (/cmd_vel)."""
        self.monitor.ausgang(v, w, now)
        # nicht lesbar zaehlt als Fahrt: dann lieber warten
        if not (abs(v) <= BEFEHL_FAEHRT_MPS and abs(w) <= BEFEHL_FAEHRT_RADPS):
            self._faehrt_zeit = now

    def weg_eingang(self, now, text):
        """Eingefrorener Weg des Fahrtors (Text; gelesen erst zur Anfrage)."""
        self._weg_text = text if isinstance(text, str) else None

    # -- Anfrage --------------------------------------------------------
    @property
    def laeuft(self):
        return self.zustand in LAUFEND

    def anfrage_beginnen(self, now, ziel_x=None, tempo=None):
        """Neues Ziel; None, wenn eine Anfrage laeuft (``belegt``).

        ``ziel_x`` und ``tempo`` des Ziels wirken nur als zusaetzliche
        Obergrenzen (Betrag, nur wenn endlich und > 0), und nur beim geraden
        Zuruecksetzen: Gebogen begrenzen der Weg des Fahrtors (hoechstens
        0,40 m Gehaeuseweg) und die Grenzen des Rueckfolgers; der Baum setzt
        0,40 m und 0,05 m/s (Befund der Gegenpruefung vom 15.12.2026).
        """
        if self.laeuft:
            return None
        self.anfrage += 1
        self.zustand = 'prueft'
        self.kennwort = self.untergrund = self.tor_grund = ''
        self.strecke_m = 0.0
        self._seit = now
        self._anfrage_seit = now
        self._ziel_obergrenze = freikommen_spur.RUECK_MAX_M
        if _gueltig_positiv(ziel_x):
            self._ziel_obergrenze = min(self._ziel_obergrenze, abs(float(ziel_x)))
        self._tempo = self.befehl_mps
        if _gueltig_positiv(tempo):
            self._tempo = min(self._tempo, abs(float(tempo)))
        self._aktiv = False
        self._start_pose = None
        self._ring_frei = 0
        self._gleichlauf_seit = None
        self._phase = None
        self._folger = None
        self._befehl = None
        return self.anfrage

    def abbrechen(self, now, anfrage):
        if anfrage == self.anfrage and self.laeuft:
            self._ende(now, KENNWORT_ABGEBROCHEN)

    def ergebnis(self, anfrage):
        return self._ergebnisse.get(anfrage)

    # -- Pruefungen -----------------------------------------------------
    def _scans_frisch(self, now, anzahl):
        scans = list(self._scans)[-anzahl:]
        return (len(scans) == anzahl
                and all(s.gueltig and _fresh(s.zeit, now, self.scan_alter_s)
                        for s in scans))

    def _eingaenge_frisch(self, now, scans):
        return (self._tor is not None
                and _fresh(self._tor_zeit, now, self.stand_alter_s)
                and self._pose is not None
                and _fresh(self._odom_zeit, now, FREIKOMMEN_ODOM_ALTER_S)
                and self._scans_frisch(now, scans)
                and _fresh(self._status_zeit, now, STATUS_ALTER_S))

    def _fahrt_laeuft(self):
        return freikommen_room_status(self._status)

    def _steht(self, now):
        return (self._steht_seit is not None
                and now - self._steht_seit >= self.stillstand_s)

    def _befehl_wirkt_noch(self, now):
        """Kann der letzte Fahrbefehl die Raeder noch bewegen (RUHE_NACH_BEFEHL_S)?"""
        return (self._faehrt_zeit is not None
                and now - self._faehrt_zeit < RUHE_NACH_BEFEHL_S)

    def _bewegt(self):
        if self._pose is None:
            return True
        x, y, yaw = self._pose
        return any(math.hypot(px - x, py - y) >= self.bewegt_m
                   or abs(_wrap(pyaw - yaw)) >= self.bewegt_rad
                   for _t, px, py, pyaw in self._bahn)

    def _tor_rueckfahrten(self):
        return self._tor['rueckfahrten'] if self._tor is not None else 0

    # -- Takt -----------------------------------------------------------
    def tick(self, now):
        """Befehl dieses Takts: v (negativ), 0.0 (Null) oder None (nichts)."""
        try:
            if self.zustand == 'prueft':
                self._pruefen(now)
            elif self.zustand == 'faehrt_zurueck':
                if self.gebogen:
                    self._zurueck_gebogen(now)
                else:
                    self._zurueck(now)
            elif self.zustand == 'haelt_an':
                self._anhalten(now)
        except Exception as fehler:  # noqa: BLE001 - jeder Fehler: Nullen, Ende
            self.log.append(('error', f'Freikommen: Fehler im Ablauf '
                                      f'({type(fehler).__name__}: {fehler}).'))
            if self.laeuft:
                self._ende(now, 'eingang_alt', nullen=True)
        if self.zustand == 'faehrt_zurueck':
            if self.gebogen:
                return self._befehl
            return -self.befehl_tempo(now)
        if self._nullen > 0:
            self._nullen -= 1
            return 0.0
        return None

    def befehl_tempo(self, now):
        """Betrag des Rueckwaertsbefehls: Anlauf, nach Gleichlauf die Rampe."""
        seit = (None if self._gleichlauf_seit is None
                else now - self._gleichlauf_seit)
        return freikommen_gleichlauf.knoten_tempo_mps(self._tempo, seit)

    def _pruefen(self, now):
        if not self._eingaenge_frisch(now, 2):
            if self.annaeherung and now - self._seit <= STILLSTAND_FRIST_S:
                return None                 # stockt der Rechner kurz, steht Amadeus nur
            return self._ende(now, 'eingang_alt')
        if not self._fahrt_laeuft():
            return self._ende(now, 'mission_beendet')
        if not self._steht(now) or self._befehl_wirkt_noch(now):
            if now - self._seit > STILLSTAND_FRIST_S:
                return self._ende(now, 'kein_stillstand')
            return None
        scans = list(self._scans)
        # Haltebereich belegt in einem der zwei Scans: keine Rueckfahrt
        if any(s.halt > FREIKOMMEN_HALT_MEHR_ALS for s in scans):
            return self._ende(now, 'haltebereich_belegt')
        art, untergrund = befund.anlass(
            self.verlauf.null_s(now), self.verlauf.alter_s(now),
            self.verlauf.gesperrt_s(now, self.gesperrt_fenster_s),
            self._bewegt(), self.verlauf.zuletzt_fahrt,
            regler_halt_s=self.regler_halt_s,
            anfrage_frist_s=self.anfrage_frist_s,
            gesperrt_ab_s=self.gesperrt_ab_s)
        if self.annaeherung and self.monitor.zuletzt_s(now) <= self.anfrage_frist_s:
            # „Kollisionsmonitor haelt vorn, Nav2 will fahren“ (KONZEPT 10.23)
            art = befund.ANLASS_MONITOR
        if art not in (befund.ANLASS_REGLER, befund.ANLASS_MONITOR):
            return self._ende(now, art, untergrund=untergrund)
        if self.annaeherung and not self._rueckzug_erlaubt(now):
            return self._ende(now, befund.ANLASS_KEINE_ENGSTELLE,
                              untergrund=befund.UNTERGRUND_KEINE_ENGE_TUER)
        # Engstelle in Laserhoehe: in beiden Scans
        if not all(s.rand > self.punkte_mehr_als for s in scans):
            return self._ende(now, befund.ANLASS_KEINE_ENGSTELLE,
                              untergrund=befund.UNTERGRUND_NICHTS_IM_RAND)
        x, y, _yaw = self._pose
        self.stellen.halt(x, y)
        if not self.stellen.rueckfahrt_erlaubt(self._tor_rueckfahrten()):
            return self._ende(now, 'versuche')
        if self.gebogen:
            # Vorschau entlang des Wegs erst, wenn das Tor den Weg schickt
            self._tor_vorher = self._tor_rueckfahrten()
            self.zustand = 'faehrt_zurueck'
            self._phase = 'anfrage'
            self._seit = now
            self._aktiv = False
            self._ring_frei = 0
            return None
        vorschau = min(
            befund.haltebereich_vorschau_m(
                s.punkte, self.haltebereich, FREIKOMMEN_HALT_MEHR_ALS,
                freikommen_spur.RUECK_MAX_M)
            for s in scans)
        if vorschau < self.art.min_m - 1e-9:
            return self._ende(now, 'haltebereich_belegt',
                              untergrund=befund.UNTERGRUND_WUERDE_BELEGT)
        self._vorschau_m = vorschau
        self._tor_vorher = self._tor_rueckfahrten()
        self.zustand = 'faehrt_zurueck'
        self._seit = now
        self._aktiv = False
        self._ring_frei = 0
        return None

    def _zurueck(self, now):
        if not self._fahrt_laeuft() and _fresh(self._status_zeit, now, STATUS_ALTER_S):
            return self._ende(now, 'mission_beendet', nullen=True)
        if not self._eingaenge_frisch(now, 1):
            return self._ende(now, 'eingang_alt', nullen=True)
        tor = self._tor
        if not self._aktiv:
            grund = tor['sperrgrund']
            if tor['rueckfahrten'] > self._tor_vorher:
                self._freigegeben(now, tor)
            elif now - self._seit >= (
                    STILLSTAND_FRIST_S if self.annaeherung and grund in TOR_GLEICH_VORBEI
                    else TOR_ANTWORT_S):
                if grund in TOR_SPURGRUENDE:
                    return self._ende(
                        now, grund, nullen=True,
                        tor_grund=(tor['spur_grund']
                                   if grund == freikommen_spur.GRUND_KEINE_SPUR
                                   else ''))
                return self._ende(now, 'tor_gesperrt', nullen=True, tor_grund=grund)
            else:
                return None
        # Anlauf-Sicherung: schneller als im Anlauf erst, solange das Tor
        # Gleichlauf meldet (Stand des Tors)
        if tor['aktiv'] and tor.get('gleichlauf') is True:
            if self._gleichlauf_seit is None:
                self._gleichlauf_seit = now
        else:
            self._gleichlauf_seit = None
        x, y, _yaw = self._pose
        gefahren = math.hypot(x - self._start_pose[0], y - self._start_pose[1])
        self.strecke_m = gefahren
        if not tor['aktiv']:
            grund = tor['sperrgrund']
            if grund in ('weg', ''):
                return self._anhalten_beginnen(now)
            if grund in TOR_EIGENE_KENNWOERTER:
                return self._ende(now, grund, nullen=True)
            return self._ende(now, 'tor_gesperrt', nullen=True, tor_grund=grund)
        if gefahren >= self._ziel_m - 1e-9:
            return self._anhalten_beginnen(now)
        if (gefahren >= self.art.gelungen_ab_m - 1e-9
                and self._ring_frei >= DREHRING_SCANS):
            return self._anhalten_beginnen(now)
        fx, fy, ft = self._fortschritt
        if math.hypot(x - fx, y - fy) >= self.fortschritt_m:
            self._fortschritt = (x, y, now)
        elif now - ft > self.ohne_fortschritt_s:
            if gefahren >= self.art.gelungen_ab_m - 1e-9:
                return self._anhalten_beginnen(now)
            letzter = self._scans[-1]
            if letzter.halt is not None and letzter.halt > FREIKOMMEN_HALT_MEHR_ALS:
                return self._ende(now, 'haltebereich_belegt', nullen=True)
            return self._ende(now, 'ohne_fortschritt', nullen=True)
        if now > self._zeit_grenze:
            if self.annaeherung and gefahren >= self.art.gelungen_ab_m - 1e-9:
                return self._anhalten_beginnen(now)
            return self._ende(now, 'zeit', nullen=True)
        return None

    def _zurueck_gebogen(self, now):
        """Gebogen (Commit G4): anfragen, Weg lesen, folgen (ENTWURF_GEBOGEN.md 3)."""
        self._befehl = None
        if not self._fahrt_laeuft() and _fresh(self._status_zeit, now, STATUS_ALTER_S):
            return self._ende(now, 'mission_beendet', nullen=True)
        if not self._eingaenge_frisch(now, 1):
            return self._ende(now, 'eingang_alt', nullen=True)
        tor = self._tor
        if self._phase == 'anfrage':
            self._anfrage_nr = self._anfrage_nr % (2 ** 31 - 2) + 1
            self.anfrage_ausgang = self._anfrage_nr
            self._phase = 'wartet'
            self._seit = now
            return None
        if self._phase == 'wartet':
            weg = None
            if self._weg_text is not None:
                try:
                    weg = freikommen_weg.Weg.aus_json(self._weg_text, self._anfrage_nr)
                except ValueError:
                    weg = None
            if weg is None:
                if (tor.get('gebogen') and tor.get('anfrage') == self._anfrage_nr
                        and not tor.get('weg_bereit') and not tor['aktiv']
                        and tor['sperrgrund']):
                    return self._gebogen_abgelehnt(now, tor)
                if now - self._seit >= TOR_ANTWORT_S:
                    return self._ende(now, 'tor_gesperrt', nullen=True,
                                      tor_grund=tor['sperrgrund'] or 'keine_antwort')
                return None
            return self._gebogen_folgen_beginnen(now, weg)
        # folgt
        if not self._aktiv:
            if tor['rueckfahrten'] > self._tor_vorher:
                self._aktiv = True
                self.stellen.rueckfahrt()
                self.log.append(('warn', (
                    f'Freikommen (gebogen): Rueckfahrt {self.stellen.je_fahrt} in dieser '
                    f'Fahrt, Weg {self._folger.weg.laenge:.2f} m Gehaeuseweg, bis Station '
                    f'{self._folger.s_ende:.2f} m.')))
            elif (not tor['aktiv'] and tor['sperrgrund']
                  and now - self._seit >= TOR_ANTWORT_S):
                return self._gebogen_tor_ende(now, tor)
        elif not tor['aktiv']:
            if tor['sperrgrund'] in ('weg', ''):
                return self._anhalten_beginnen(now)
            return self._gebogen_tor_ende(now, tor)
        # Anlauf-Sicherung: Gleichlauf laut Stand des Tors
        if tor['aktiv'] and tor.get('gleichlauf') is True:
            if self._gleichlauf_seit is None:
                self._gleichlauf_seit = now
        else:
            self._gleichlauf_seit = None
        x, y, _yaw = self._pose
        self.strecke_m = math.hypot(x - self._start_pose[0], y - self._start_pose[1])
        folger = self._folger
        # Folgegrenze nur mit frischen Radtempi (sonst endet das Tor ohnehin:
        # raeder_alt)
        raeder = (self._raeder if self._raeder_zeit is not None
                  and 0.0 <= now - self._raeder_zeit <= FREIKOMMEN_RAD_ALTER_S else None)
        befehl = folger.befehl(now, self._pose,
                               freikommen_weg.gtempo(self._v_ist, self._w_ist),
                               self._gleichlauf_seit, raeder=raeder)
        if befehl is None:
            return self._anhalten_beginnen(now)
        gefahren = folger.weg.laenge - folger.s
        if (self._aktiv and gefahren >= freikommen_spur.RUECK_MIN_M - 1e-9
                and self._ring_frei >= DREHRING_SCANS):
            return self._anhalten_beginnen(now)
        s_f, t_f = self._fortschritt
        if tor['aktiv'] and tor.get('gleichlauf') is not True:
            # wie das Fahrtor: im Anlauf (Beginn, nach einem Radwechsel) steht die
            # Uhr ohne Fortschritt; den Anlauf begrenzt das Fahrtor (anlauf)
            t_f = now
            self._fortschritt = (s_f, now)
        if s_f - folger.s >= self.fortschritt_m:
            self._fortschritt = (folger.s, now)
        elif now - t_f > OHNE_FORTSCHRITT_GEBOGEN_S:
            if gefahren >= freikommen_spur.RUECK_MIN_M - 1e-9:
                return self._anhalten_beginnen(now)
            letzter = self._scans[-1]
            if letzter.halt is not None and letzter.halt > FREIKOMMEN_HALT_MEHR_ALS:
                return self._ende(now, 'haltebereich_belegt', nullen=True)
            return self._ende(now, 'ohne_fortschritt', nullen=True)
        if now > self._zeit_grenze:
            return self._ende(now, 'zeit', nullen=True)
        self._befehl = befehl
        return None

    def _gebogen_folgen_beginnen(self, now, weg):
        """Weg da: Vorschau des Haltebereichs entlang des Wegs, dann folgen."""
        scans = [s for s in self._scans if s.gueltig]
        if not scans:
            return self._ende(now, 'eingang_alt', nullen=True)
        # mit Saum: auch ein Punkt, der unterwegs bis auf HALTEBEREICH_SAUM_M an
        # StopVorne herankommt, zaehlt (Rauschen des Lasers, Befund FG)
        vorschau = min(befund.haltebereich_vorschau_weg(
            s.punkte, weg, weg.laenge, self._pose, FREIKOMMEN_HALTEBEREICH,
            FREIKOMMEN_HALT_MEHR_ALS, saum_m=befund.HALTEBEREICH_SAUM_M)
            for s in scans)
        s_min = 0.0
        if vorschau < weg.laenge - 1e-9:
            # Haltebereich waere unterwegs belegt: nur bis dorthin, mit zwei
            # Anhaltewegen Abstand; reicht die Achse dann nicht mehr fuer den
            # Mindestweg, keine Rueckfahrt
            s_min = weg.laenge - vorschau + 2.0 * freikommen_spur.ANHALTEWEG_M
            stellen = [s_min] + [weg.laenge - k * 0.01
                                 for k in range(int(weg.laenge / 0.01) + 1)
                                 if weg.laenge - k * 0.01 > s_min]
            x, y, _g = self._pose
            achs = max(math.hypot(p[0] - x, p[1] - y)
                       for p in (weg.lage_bei(s) for s in stellen))
            if achs < freikommen_weg.ACHS_MIN_M - 1e-9:
                return self._ende(now, 'haltebereich_belegt', nullen=True,
                                  untergrund=befund.UNTERGRUND_WUERDE_BELEGT)
        self._folger = rueckfolger.Rueckfolger(weg, s_min=s_min)
        self._vorschau_m = vorschau
        self._phase = 'folgt'
        self._seit = now
        self._start_pose = self._pose
        self._fortschritt = (weg.laenge, now)
        self._gleichlauf_seit = None
        wechsel = freikommen_weg.stueckwechsel(weg.lagen)
        tor = self._tor
        wechsel_tor = tor.get('stueckwechsel')
        if (tor.get('gebogen') and tor.get('anfrage') == self._anfrage_nr
                and isinstance(wechsel_tor, int) and not isinstance(wechsel_tor, bool)):
            # Zahl des Fahrtors fuer diesen Weg (Befund der Gegenpruefung vom
            # 15.12.2026: in 0,5 % der Wege zaehlte der Knoten einen Wechsel
            # weniger, seine Frist lag dann 1,5 statt 0,5 s unter der des Tors)
            wechsel = wechsel_tor
        # Frist unter der des Fahrtors (dort OHNE_FORTSCHRITT_S, hier kuerzer)
        # und die ganze Anfrage unter dem Waechter des mission_manager
        beginn = self._anfrage_seit if self._anfrage_seit is not None else now
        self._zeit_grenze = min(
            now + freikommen_weg.frist_s(weg.laenge, wechsel)
            - freikommen_weg.OHNE_FORTSCHRITT_S + OHNE_FORTSCHRITT_GEBOGEN_S,
            beginn + GEBOGEN_ANFRAGE_FRIST_S)
        return None

    def _gebogen_abgelehnt(self, now, tor):
        """Das Fahrtor hat die Anfrage abgelehnt (kein Weg)."""
        grund = tor['sperrgrund']
        kennwort = GEBOGEN_ANFRAGE_KENNWORT.get(grund)
        if kennwort is None:
            return self._ende(now, 'tor_gesperrt', nullen=True, tor_grund=grund)
        tor_grund = ''
        if kennwort == 'keine_spur':
            tor_grund = (grund if grund == freikommen_weg.GRUND_LAGE_NEBEN_SPUR
                         else tor['spur_grund'])
        return self._ende(now, kennwort, nullen=True, tor_grund=tor_grund)

    def _gebogen_tor_ende(self, now, tor):
        """Das Fahrtor hat den ersten Befehl abgelehnt oder die Rueckfahrt beendet."""
        grund = tor['sperrgrund']
        if grund in TOR_EIGENE_KENNWOERTER or grund == freikommen_weg.GRUND_WEG_BELEGT:
            return self._ende(now, grund, nullen=True)
        return self._ende(now, 'tor_gesperrt', nullen=True, tor_grund=grund)

    def _freigegeben(self, now, tor):
        """Das Fahrtor hat diese Rueckfahrt freigegeben (Zaehler gestiegen)."""
        self._aktiv = True
        self._start_pose = self._pose
        self._fortschritt = (self._pose[0], self._pose[1], now)
        self._ring_frei = 0
        self.stellen.rueckfahrt()
        self._ziel_m = (min(tor['zulaessig_m'], self._vorschau_m, self._ziel_obergrenze)
                        - 2.0 * self.art.anhalteweg_m)
        self._zeit_grenze = (now + max(self._ziel_m, 0.0) / self._tempo
                             + self.ohne_fortschritt_s + ZEIT_RESERVE_S)
        if self.annaeherung and self._anfrage_seit is not None:
            # die ganze Anfrage unter dem Waechter des mission_manager
            self._zeit_grenze = min(self._zeit_grenze,
                                    self._anfrage_seit + ANNAEHERUNG_ANFRAGE_FRIST_S)
        self.log.append(('warn', (
            f'Freikommen: Rueckfahrt {self.stellen.je_fahrt} in dieser Fahrt, '
            f'Ziel {self._ziel_m:.2f} m (zulaessig laut Fahrtor '
            f'{tor["zulaessig_m"]:.2f} m, Vorschau {self._vorschau_m:.2f} m).')))

    def _anhalten_beginnen(self, now):
        self.zustand = 'haelt_an'
        self._seit = now
        self._nullen = NULLEN

    def _anhalten(self, now):
        if not self._fahrt_laeuft() and _fresh(self._status_zeit, now, STATUS_ALTER_S):
            return self._ende(now, 'mission_beendet', nullen=True)
        if self._pose is not None and self._start_pose is not None:
            self.strecke_m = math.hypot(self._pose[0] - self._start_pose[0],
                                        self._pose[1] - self._start_pose[1])
        if self._nullen > 0:
            return None
        if (self._steht_seit is not None
                and _fresh(self._odom_zeit, now, FREIKOMMEN_ODOM_ALTER_S)):
            if self.stellen.ist_letzte(self._tor_rueckfahrten()):
                return self._ende(now, 'letzte_rueckfahrt')
            return self._ende(now, KENNWORT_ERFOLG)
        if now - self._seit > NULLEN / COMMAND_RATE_HZ + HALT_RUHE_S:
            return self._ende(now, 'kein_stillstand')
        return None

    def _ende(self, now, kennwort, *, untergrund='', tor_grund='', nullen=False):
        # Nach dem Senden fuenf Nullen; aus haelt_an sind sie schon gesendet
        # oder laufen noch.
        if nullen and self.zustand != 'haelt_an' or self.zustand == 'faehrt_zurueck':
            self._nullen = NULLEN
        self.zustand = 'fertig'
        self.kennwort = kennwort
        self.untergrund = untergrund
        self.tor_grund = tor_grund
        if kennwort == KENNWORT_ERFOLG:
            status = 'succeeded'
        elif kennwort == KENNWORT_ABGEBROCHEN:
            status = 'canceled'
        else:
            status = 'aborted'
        self._ergebnisse[self.anfrage] = (status, kennwort)
        while len(self._ergebnisse) > 32:
            self._ergebnisse.pop(min(self._ergebnisse))
        self.log.append(('info' if status == 'succeeded' else 'warn', (
            f'Freikommen Anfrage {self.anfrage}: {kennwort}'
            + (f' ({untergrund})' if untergrund else '')
            + (f' (Fahrtor: {tor_grund})' if tor_grund else '')
            + f', {self.strecke_m:.2f} m zurueck.')))
        return None

    # -- Stand ----------------------------------------------------------
    def gemeldeter_zustand(self):
        """Zustand im Stand: ``prueft``, bis das Fahrtor die Rueckfahrt
        freigegeben hat (Zaehler des Tors gestiegen).

        Intern sendet der Knoten schon ab ``faehrt_zurueck`` den
        Rueckwaertsbefehl, denn nur so fragt er das Tor (bis 0,5 s). Gemeldet
        wird „faehrt zurueck“ erst, wenn Amadeus wirklich darf; sonst zeigte
        der mission_manager „setzt kurz zurueck“, obwohl das Tor ablehnt
        (Gegenpruefung, Lauf fk_g1_kammer_gedreht).
        """
        if self.zustand == 'faehrt_zurueck' and not self._aktiv:
            return 'prueft'
        return self.zustand

    def stand(self):
        return {
            'schema': STAND_SCHEMA,
            'start': self.start,
            'fahrt': self.fahrt,
            'anfrage': self.anfrage,
            'zustand': self.gemeldeter_zustand(),
            'kennwort': self.kennwort,
            'untergrund': self.untergrund,
            'rueckfahrten_fahrt': min(self.stellen.je_fahrt, FREIKOMMEN_MAX_JE_FAHRT),
            'rueckfahrten_stelle': min(self.stellen.je_stelle, FREIKOMMEN_MAX_JE_STELLE),
            'strecke_m': round(float(self.strecke_m), 2),
            'tor_grund': self.tor_grund,
        }


def _gueltig_positiv(wert):
    return (not isinstance(wert, bool) and isinstance(wert, (int, float))
            and math.isfinite(wert) and abs(wert) > 0.0)


class Freikommen(Node):
    """ROS-Huelle um FreikommenAblauf (Entwurf 3.3)."""

    def __init__(self):
        super().__init__(NODE_NAME)
        read_only = ParameterDescriptor(read_only=True)

        def parameter(name, value):
            return self.declare_parameter(name, value, descriptor=read_only).value

        werte = {
            'befehl_mps': parameter('befehl_mps', BEFEHL_MPS),
            'rand_m': parameter('rand_m', befund.RAND_M),
            'punkte_mehr_als': parameter('punkte_mehr_als', befund.PUNKTE_MEHR_ALS),
            'regler_halt_s': parameter('regler_halt_s', befund.REGLER_HALT_S),
            'anfrage_frist_s': parameter('anfrage_frist_s', befund.ANFRAGE_FRIST_S),
            'gesperrt_ab_s': parameter('gesperrt_ab_s', befund.GESPERRT_AB_S),
            'gesperrt_fenster_s': parameter(
                'gesperrt_fenster_s', befund.GESPERRT_FENSTER_S),
            'bewegt_m': parameter('bewegt_m', befund.BEWEGT_M),
            'bewegt_rad': parameter('bewegt_rad', befund.BEWEGT_RAD),
            'scan_alter_s': parameter('scan_alter_s', SCAN_ALTER_S),
            'stand_alter_s': parameter('stand_alter_s', STAND_ALTER_S),
            'stillstand_s': parameter('stillstand_s', STILLSTAND_S),
            'ohne_fortschritt_s': parameter('ohne_fortschritt_s', OHNE_FORTSCHRITT_S),
            'fortschritt_m': parameter('fortschritt_m', FORTSCHRITT_M),
            'drehring_m': parameter('drehring_m', befund.DREHRING_M),
            # Gebogenes Freikommen (Commit G4); Vorgabe false: wie bisher
            'gebogen': parameter('gebogen', False),
            # Paket Annaeherung (KONZEPT 10.44); Vorgabe false: wie bisher
            'annaeherung': parameter('annaeherung', False),
        }
        themen = {
            'tor_status_topic': parameter('tor_status_topic', '/fahrtor/freikommen_json'),
            'status_topic': parameter('status_topic', '/freikommen/status_json'),
            'odom_topic': parameter('odom_topic', '/odom'),
            'scan_topic': parameter('scan_topic', '/scan_normiert'),
            'mission_status_topic': parameter(
                'mission_status_topic', '/mission_manager/status_json'),
            'regler_topic': parameter('regler_topic', '/cmd_vel_nav_raw'),
            'tor_topic': parameter('tor_topic', '/cmd_vel_nav'),
        }
        if werte['annaeherung'] is True:
            themen['monitor_ein_topic'] = parameter('monitor_ein_topic', '/cmd_vel_smoothed')
            themen['monitor_aus_topic'] = parameter('monitor_aus_topic', '/cmd_vel')
        self._scan_frame = parameter('scan_frame', 'laser_frame')
        self._base_frame = parameter('base_frame', 'base_link')
        self._min_valid_points = parameter(
            'scan_min_valid_points', ROOM_SCAN_MIN_VALID_POINTS)
        for name, value in (*themen.items(), ('scan_frame', self._scan_frame),
                            ('base_frame', self._base_frame)):
            if (not isinstance(value, str) or not value.strip()
                    or any(zeichen.isspace() for zeichen in value.strip())):
                raise ValueError(f'{name} muss ein Name sein')
        if (isinstance(self._min_valid_points, bool)
                or not isinstance(self._min_valid_points, int)
                or self._min_valid_points < 1):
            raise ValueError('scan_min_valid_points muss eine ganze Zahl >= 1 sein')
        self.ablauf = FreikommenAblauf(**werte)
        self._lock = threading.Lock()
        self._laser_pose = None
        self._letzter_stand = None

        self._command_publisher = self.create_publisher(Twist, COMMAND_TOPIC, 10)
        dauerhaft = QoSProfile(depth=1)
        dauerhaft.reliability = QoSReliabilityPolicy.RELIABLE
        dauerhaft.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
        self._status_publisher = self.create_publisher(
            String, themen['status_topic'], dauerhaft)
        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)
        self.create_subscription(
            String, themen['tor_status_topic'], self._on_tor_stand, 10)
        self.create_subscription(Odometry, themen['odom_topic'], self._on_odom, 20)
        self.create_subscription(
            LaserScan, themen['scan_topic'], self._on_scan, qos_profile_sensor_data)
        self.create_subscription(
            String, themen['mission_status_topic'], self._on_status, 10)
        self.create_subscription(
            Twist, themen['regler_topic'], self._on_regler, 10)
        self.create_subscription(Twist, themen['tor_topic'], self._on_tor_befehl, 10)
        if self.ablauf.annaeherung:
            # nur gelesen: was der Kollisionsmonitor bekommt und durchlaesst
            self.create_subscription(
                Twist, themen['monitor_ein_topic'], self._on_monitor_eingang, 10)
            self.create_subscription(
                Twist, themen['monitor_aus_topic'], self._on_monitor_ausgang, 10)
            self.create_subscription(String, RUECKZUG_THEMA, self._on_rueckzug, 10)
        self._anfrage_publisher = None
        if self.ablauf.gebogen:
            # Anfrage an das Fahrtor und eingefrorener Weg (dauerhaft, Tiefe 1)
            self._anfrage_publisher = self.create_publisher(
                String, FREIKOMMEN_ANFRAGE_THEMA, 10)
            self.create_subscription(
                String, FREIKOMMEN_WEG_THEMA, self._on_weg, dauerhaft)
            # Radtempi wie im Fahrtor (Folgegrenze des Rueckfolgers)
            self.create_subscription(
                Odometry, FREIKOMMEN_RAD_THEMA, self._on_raeder, 10)
        self.create_timer(1.0 / COMMAND_RATE_HZ, self._on_tick)
        self.create_timer(1.0 / STATUS_RATE_HZ, self._on_status_timer)
        self._action_server = ActionServer(
            self, BackUp, ACTION_NAME,
            execute_callback=self._execute,
            goal_callback=lambda _goal: GoalResponse.ACCEPT,
            cancel_callback=lambda _handle: CancelResponse.ACCEPT,
            callback_group=ReentrantCallbackGroup())
        if self.ablauf.gebogen:
            self.get_logger().warn(START_LOG_GEBOGEN.format(
                strecke=freikommen_weg.WEG_MAX_M, tempo=rueckfolger.ZIEL_MPS,
                rad=rueckfolger.RAD_ZIEL_MPS, thema=COMMAND_TOPIC))
        else:
            text = START_LOG_ANNAEHERUNG if self.ablauf.annaeherung else START_LOG
            self.get_logger().warn(text.format(
                strecke=self.ablauf.art.max_m, tempo=self.ablauf.befehl_mps,
                thema=COMMAND_TOPIC))
        with self._lock:
            self._veroeffentlichen(immer=True)

    # -- Ausgaben -------------------------------------------------------
    def _senden(self, befehl):
        """v (gerade) oder (v, w) (gebogen) auf den Eingang Freikommen."""
        message = Twist()
        if isinstance(befehl, tuple):
            message.linear.x, message.angular.z = float(befehl[0]), float(befehl[1])
        else:
            message.linear.x = float(befehl)
        self._command_publisher.publish(message)

    def _anfrage_senden(self):
        nummer = self.ablauf.anfrage_ausgang
        if nummer is None or self._anfrage_publisher is None:
            return
        self.ablauf.anfrage_ausgang = None
        self._anfrage_publisher.publish(String(data=json.dumps(
            {'schema': FREIKOMMEN_ANFRAGE_SCHEMA, 'anfrage': int(nummer)})))

    def _veroeffentlichen(self, immer=False):
        """Stand bei Aenderung (und mit ``immer``); Log des Ablaufs ausgeben."""
        for stufe, zeile in self.ablauf.log:
            protokoll_schreiben(self.get_logger(), stufe, zeile)
        self.ablauf.log.clear()
        stand = self.ablauf.stand()
        if immer or stand != self._letzter_stand:
            self._status_publisher.publish(
                String(data=json.dumps(stand, ensure_ascii=False, sort_keys=True)))
            self._letzter_stand = stand

    # -- Eingaben -------------------------------------------------------
    def _on_tick(self):
        with self._lock:
            befehl = self.ablauf.tick(time.monotonic())
            self._anfrage_senden()
            if befehl is not None:
                self._senden(befehl)
            self._veroeffentlichen()

    def _on_status_timer(self):
        with self._lock:
            self._veroeffentlichen(immer=True)

    def _on_tor_stand(self, message):
        with self._lock:
            self.ablauf.tor_stand(time.monotonic(), tor_stand_lesen(message.data))

    def _on_status(self, message):
        try:
            status = json.loads(message.data)
        except (ValueError, TypeError):
            status = None
        with self._lock:
            self.ablauf.status(time.monotonic(),
                               status if isinstance(status, dict) else None)
            self._veroeffentlichen()

    def _on_regler(self, message):
        with self._lock:
            self.ablauf.regler(time.monotonic(), message.linear.x, message.angular.z)

    def _on_weg(self, message):
        with self._lock:
            self.ablauf.weg_eingang(time.monotonic(), message.data)

    def _on_tor_befehl(self, message):
        with self._lock:
            self.ablauf.tor_befehl(time.monotonic(), message.linear.x,
                                   message.angular.z)

    def _on_rueckzug(self, message):
        with self._lock:
            self.ablauf.rueckzug(time.monotonic(), message.data)

    def _on_monitor_eingang(self, message):
        with self._lock:
            self.ablauf.monitor_eingang(time.monotonic(), message.linear.x,
                                        message.angular.z)

    def _on_monitor_ausgang(self, message):
        with self._lock:
            self.ablauf.monitor_ausgang(time.monotonic(), message.linear.x,
                                        message.angular.z)

    def _on_raeder(self, message):
        twist = message.twist.twist
        try:
            links, rechts = freikommen_gleichlauf.rad_tempi(
                float(twist.linear.x), float(twist.angular.z))
        except (TypeError, ValueError):
            links = rechts = math.nan
        with self._lock:
            self.ablauf.raeder(time.monotonic(), links, rechts)

    def _on_odom(self, message):
        pose = message.pose.pose
        twist = message.twist.twist
        q = pose.orientation
        try:
            yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                             1.0 - 2.0 * (q.y * q.y + q.z * q.z))
            speed = math.hypot(twist.linear.x, twist.linear.y)
        except (TypeError, ValueError):
            yaw = speed = math.nan
        with self._lock:
            self.ablauf.odom(time.monotonic(), pose.position.x, pose.position.y,
                             yaw, speed, twist.angular.z)

    def _on_scan(self, message):
        now = time.monotonic()
        punkte = None
        if room_scan_plausible(message, self._scan_frame, self._min_valid_points):
            laser = self._laser()
            if laser is not None:
                try:
                    punkte = befund.laserpunkte(
                        message.ranges, message.angle_min, message.angle_increment,
                        message.range_min, message.range_max, laser)
                except (AttributeError, TypeError, ValueError):
                    punkte = None
        with self._lock:
            self.ablauf.scan(now, punkte)

    def _laser(self):
        """Lage des Lasers base_link <- scan_frame, einmal aus TF."""
        if self._laser_pose is not None:
            return self._laser_pose
        try:
            transform = self._tf_buffer.lookup_transform(
                self._base_frame, self._scan_frame, Time())
            t = transform.transform.translation
            r = transform.transform.rotation
            pose = turn_area.laser_transform(((t.x, t.y, t.z), (r.x, r.y, r.z, r.w)))
        except (TransformException, AttributeError, ValueError):
            return None
        self._laser_pose = pose
        return pose

    # -- Aktion ---------------------------------------------------------
    def _execute(self, goal_handle):
        """Gewoehnliche Funktion: Auftrag an den Ablauf, warten, Ergebnis setzen."""
        beginn = time.monotonic()
        ziel = goal_handle.request
        with self._lock:
            anfrage = self.ablauf.anfrage_beginnen(
                beginn, getattr(ziel.target, 'x', None), getattr(ziel, 'speed', None))
            self._veroeffentlichen()
        if anfrage is None:
            self.get_logger().warn(
                'Freikommen: zweites Ziel waehrend einer Anfrage abgelehnt (belegt).')
            goal_handle.abort()
            return self._ergebnis(beginn, KENNWORT_BELEGT)
        while True:
            with self._lock:
                ergebnis = self.ablauf.ergebnis(anfrage)
                if ergebnis is None and goal_handle.is_cancel_requested:
                    self.ablauf.abbrechen(time.monotonic(), anfrage)
                    self._veroeffentlichen()
                    ergebnis = self.ablauf.ergebnis(anfrage)
            if ergebnis is not None:
                break
            if not rclpy.ok():
                goal_handle.abort()
                return self._ergebnis(beginn, 'eingang_alt')
            time.sleep(0.05)
        status, kennwort = ergebnis
        if status == 'succeeded':
            goal_handle.succeed()
        elif status == 'canceled' and goal_handle.is_cancel_requested:
            goal_handle.canceled()
        else:
            goal_handle.abort()
        return self._ergebnis(beginn, kennwort)

    @staticmethod
    def _ergebnis(beginn, kennwort):
        """Ergebnis; Felder nur setzen, wenn es sie gibt (Humble: nur die Zeit)."""
        result = BackUp.Result()
        dauer = max(0.0, time.monotonic() - beginn)
        if hasattr(result, 'total_elapsed_time'):
            result.total_elapsed_time.sec = int(dauer)
            result.total_elapsed_time.nanosec = int((dauer - int(dauer)) * 1e9)
        if hasattr(result, 'error_code') and kennwort != KENNWORT_ERFOLG:
            # UNKNOWN; welcher Grund, steht im Kennwort (error_msg, Stand)
            result.error_code = 710
        if hasattr(result, 'error_msg'):
            result.error_msg = kennwort
        return result


def main(args=None):
    rclpy.init(args=args)
    node = Freikommen()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        spin_passive_gate(executor)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        # Humble kann beim globalen SIGINT waehrend take_message() einen
        # RuntimeError statt ExternalShutdownException werfen.
        if rclpy.ok():
            raise
    finally:
        executor.shutdown()
        # Nur wenn er gerade Fahrbefehle sendete: zum Schluss eine Null.
        if rclpy.ok() and node.ablauf.zustand in ('faehrt_zurueck', 'haelt_an'):
            try:
                node._senden(0.0)
            except RCLError:
                pass
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

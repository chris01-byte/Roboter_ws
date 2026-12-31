"""ROS-frei: gebogene Spur rueckwaerts fuer das Paket Freikommen (Commit G1).

Folgepaket "Spur rueckwaerts" (KONZEPT 10.19, Entwurf vom 13.12.2026 nach der
Gegenpruefung, Abschnitte 2 und 6.2). Bedingung des Projektinhabers: nur
rueckwaerts, wo Amadeus eben selbst war, hoechstens 0,4 m, hoechstens
0,05 m/s. Leitidee "Bewegung rueckgaengig machen": Jede Lage der Rueckfahrt
liegt mit allen vier Ecken hoechstens ``D_ABBRUCH_M`` neben derselben Ecke
einer Lage des eingefrorenen Wegs; dann liegt jeder Punkt des Gehaeuses
hoechstens ``D_ABBRUCH_M`` (< ``RAND_M``) ausserhalb der Flaeche, die das
Gehaeuse auf diesem Weg vorwaerts ueberstrichen hat (Satz 1 und 2 des
Entwurfs; im Odometrierahmen).

**Wirkung:** Das Fahrtor laedt dieses Modul (seit Commit G2) und rechnet
damit nur mit dem Unterschalter ``allow_freikommen_gebogen`` (Vorgabe aus);
der Knoten ``freikommen`` und der Rueckfolger laden es (G4), ebenso das
Werkzeug ``tools/kartierung/raumfahrt_messung.py`` (Auswertung 6 Teil B).
Welche Dateien es laden duerfen, haelt ein Test fest (NUTZER_IM_PRODUKT).
Schutzbereich: eigener Commit, eigene Tests, jede Zahl mit Grund.

Was es enthaelt:

- ``Lagenspur``: Lagen (x, y, Gier) im Odometrierahmen aus Vorwaertsfahrt
  **und** Drehen auf der Stelle, ein Punkt je ``PUNKT_M`` Eckenabstand;
  ``abschnitt`` friert den juengsten Abschnitt ein: hoechstens ``WEG_MAX_M``
  Gehaeuseweg (Weg der schnellsten Ecke, Lesart A des Entwurfs 2.4), endet
  bei Alter, Luecke und vor dem dritten Stueckwechsel.
- ``Aufnahme`` mit ``Drehpruefung``: Aufnahmeregel 2.6 (Drehlagen nur mit
  befohlener Drehung gleichen Vorzeichens; Raeder gegen Kreisel ueber die
  Lebensdauer der Spur, sonst leer mit ``hand_oder_schlupf``).
- ``rueckweg``: wie weit waere zurueckzusetzen erlaubt (Abschnitt, Achsweg
  mindestens ``ACHS_MIN_M``, Kuerzung fuer die Frist des Baums).
- ``Weg`` (eingefroren, als JSON), ``Station`` (Zuordnung nur rueckwaerts im
  Fenster, Abweichung, Umkehr, Ende, Fortschritt), ``befehl_grund``
  (Wert, Gehaeusetempo, Grenze je Rad seit Commit G1b, Rampe, Richtung,
  Vorschau bis zum Stillstand).
- Gehaeusetempo ``gtempo`` und seine Rundung auf ganze Motor-U/min.

Nicht hier: Anlauf, Gleichlauf und gemessenes Tempo je Rad (eigenes Modul
``freikommen_gleichlauf``, Entwurf F0a), Laser im Weg (G3), Folgeregler (G4).

Alle Werte sind Masse von Amadeus, Rampen, Takte, Latenz, Antrieb und Kreisel
(KONZEPT 10.14: keine Werte einer Wohnung). Vorlaeufig, bis die Pruefungen am
Jetson sie belegen (Entwurf 7.2/7.3): ``T_LAT_S``, ``ANHALTEWEG_M``, die
Drehpruefung (``DREH_TOL_REL``, ``DREH_TOL_ABS_RAD``), ``SPUR_ALTER_S`` gegen
die Gierdrift.
"""

from collections import deque, namedtuple
import json
import math
from typing import Optional, Sequence, Tuple

# Eine Quelle fuer Kontur, Rand, Anhalteweg, Mindestweg und Alter: das
# gerade Paket (Entwurf 4, Zeile freikommen_weg.py).
from robot_navigation.freikommen_spur import (  # noqa: F401 (weitergereicht)
    ANHALTEWEG_M, BUG_M, HALBE_BREITE_M, HECK_M, RAND_M, RUECK_MIN_M,
    SPUR_ALTER_S, ZUL_MIN_M)
# Grenze je Rad aus der Anlauf-Sicherung des geraden Pakets (Commit G1b).
from robot_navigation.freikommen_gleichlauf import FAHRT_MAX_MPS

Lage = Tuple[float, float, float]

# ---------------------------------------------------------------------------
#  Geometrie (footprint der lokalen Kostenkarte ohne Polster, base_link)
# ---------------------------------------------------------------------------
# Ecken: vorn links, vorn rechts, hinten rechts, hinten links.
ECKEN = ((BUG_M, HALBE_BREITE_M), (BUG_M, -HALBE_BREITE_M),
         (-HECK_M, -HALBE_BREITE_M), (-HECK_M, HALBE_BREITE_M))
# Abstand der Bugecke von base_link (0,386 m): sie ist beim Drehen und im
# Bogen die schnellste Ecke.
R_BUG_M = math.hypot(BUG_M, HALBE_BREITE_M)
R_HECK_M = math.hypot(HECK_M, HALBE_BREITE_M)

# ---------------------------------------------------------------------------
#  Grenzen der Regel (Entwurf 2.3)
# ---------------------------------------------------------------------------
# Was die Pruefung im Odometrierahmen nicht sieht oder nur geschaetzt
# vorhersagt (Aufstellung 2.3): Bewegung zwischen zwei Odometrienachrichten
# 1,6 mm, ungleiches Bremsen der Raeder 1,2 mm, Zwischenlagen 0,03 mm,
# Rauschen im Stand 0,5 mm, Gierdrift GIERDRIFT_BUDGET_M 1,85 mm; zusammen
# 5,18 mm. (Bis 15.12.2026 5,0 mm mit 1,5 mm Gierdrift; seit Commit G1b
# laeuft die Frist bis 16,5 s, dazu bis 1 s bis zum ersten Befehl und 1 s
# Auslauf: Befund der Gegenpruefung.)
RESERVE_M = 0.0052
# Eckenabstand einer Lage zum Weg, ab dem die Rueckfahrt endet.
D_ABBRUCH_M = RAND_M - RESERVE_M
# Eckenabstand zweier Spurpunkte: halber Spurabstand des geraden Pakets;
# Drehen auf der Stelle ergibt so alle 1,5 Grad einen Punkt.
PUNKT_M = 0.01
# Groesserer Eckenabstand zweier Spurpunkte: eine Zelle der lokalen
# Kostenkarte, die Kette endet dort (wie freikommen_spur.LUECKE_M).
LUECKE_M = 0.05
# Hoechstens so viel Gehaeuseweg (Weg der schnellsten Ecke, auch beim
# Drehen auf der Stelle; Lesart A, Entwurf 2.4): kein Teil von Amadeus
# faehrt mehr als 0,40 m ueber Boden, den er nur aus der Erinnerung kennt.
WEG_MAX_M = 0.40
# Der Rueckfolger (Commit G4) endet so weit vor dem Anfang des Wegs: zwei
# Anhaltewege des Tors plus 1 cm.
ENDE_RUECKFOLGER_M = 2.0 * ANHALTEWEG_M + 0.01
# So weit muss die Achse mindestens zurueck koennen: 0,15 m (RUECK_MIN_M des
# geraden Pakets, kuerzer loest den Halt des Reglers nicht) plus das Ende des
# Rueckfolgers; Zurueckdrehen allein loest den Halt nicht, der Drehring liegt
# um base_link. (Bis 15.12.2026 ZUL_MIN_M 0,19 m: Die Achse kam dann nur
# 0,147 m zurueck; Befund der Gegenpruefung.)
ACHS_MIN_M = RUECK_MIN_M + ENDE_RUECKFOLGER_M
# Station (Gehaeuseweg vom aeltesten Punkt): Zuordnung nur im Fenster
# [s - FENSTER_RUECK_M, s + FENSTER_VOR_M]; mehr als UMKEHR_TOL_M vor s
# heisst Umkehr. Das Fenster reicht 1 cm ueber die Umkehrschwelle, damit eine
# Umkehr ueberhaupt gesehen wird (Gegenpruefung K3).
UMKEHR_TOL_M = 0.005
FENSTER_RUECK_M = 0.05
FENSTER_VOR_M = UMKEHR_TOL_M + 0.01
# Zwei Stellen im Fenster gelten als gleich gut, wenn ihr Eckenabstand
# hoechstens so weit auseinander liegt (ein Zehntel des Spurpunkts); dann
# zaehlt die, die am wenigsten vor- oder zurueckspringt (Pendeln, siehe
# Weg.match).
GLEICH_GUT_M = 0.001
# Stueckwechsel: Richtung von (v, R_Bug * w) aendert sich auf einem
# Spurpunkt um mehr als 45 Grad (Drehen <-> Fahren, Umkehr der Drehrichtung,
# Beginn eines Bogens unter etwa 0,4 m Halbmesser). Jeder kostet Bremsen und
# Anlauf; der Abschnitt endet vor dem dritten (Nutzen und Frist, keine
# Geometrie).
STUECKWECHSEL_GRAD = 45.0
STUECKWECHSEL_MAX = 2
# Gehaeusetempo des Befehls: bestaetigt 0,05 m/s, nach Rundung auf ganze
# Motor-U/min hoechstens 0,0496 m/s (Entwurf 2.5).
V_K = 0.049
# Grenze je Rad (Commit G1b, ENTWURF_GEBOGEN.md 2.4; wie das gerade Paket seit
# der Gegenpruefung F0, Befund 2): Bleibt ein Rad stehen, dreht Amadeus um
# dessen Aufstandspunkt, und die schnellste Ecke laeuft 1,362-mal so schnell
# wie das laufende Rad. Mit hoechstens 0,036 m/s je Rad bleibt sie auch dann
# bei 0,049 m/s. Gerade Stuecke werden damit 27 % langsamer; beim Drehen mit
# V_K laufen die Raeder ohnehin nur 0,024 m/s.
RAD_MAX_MPS = FAHRT_MAX_MPS
# Anhalten (Entwurf 2.2): Latenz bis zum Antrieb 0,13 s (Schaetzung,
# kollisionsmonitor_raumfahrt.yaml), eine Periode der Odometrie (30 Hz,
# ekf_hwt601_mapping.yaml), ein Takt des Tors (20 Hz). Vorlaeufig.
T_LAT_S = 0.13 + 1.0 / 30.0 + 0.05
# Bremszeit des Antriebs in der Raumfahrt (BREMSEN_MS,
# raumfahrt_basis.launch.py); im Anhalteweg zur Haelfte.
T_BREMS_S = 0.10
# Kleinste Rampen des Glaetters (max_accel 0,12 / 0,30, max_decel 0,30 /
# 0,60 in nav2_params_real.yaml): unguenstig fuer den Anhalteweg und Grenze
# der Rampenpruefung.
A_V = 0.12
A_W = 0.30
# Rampenpruefung im Takt gegen den zuletzt ausgegebenen Wert: dt hoechstens
# so lang, keine Untergrenze (Gegenpruefung W3).
RAMPE_DT_MAX_S = 0.1
RAMPE_TOL = 1e-4
# Vorschau: so viele Punkte auf dem Bogen bis zum Stand; die Zuordnung darf
# dabei bis Anhalteweg + 2 cm zurueckreichen.
VORSCHAU_PUNKTE = 4
VORSCHAU_RUECK_M = 0.02
# Ohne Fortschritt (1 cm Station) endet die Rueckfahrt nach so langer Zeit:
# wie das gerade Paket im Fahrtor (FREIKOMMEN_OHNE_FORTSCHRITT_S 3,5 s); die
# einzige Erkennung eines Hindernisses hinter Amadeus.
OHNE_FORTSCHRITT_S = 3.5
FORTSCHRITT_M = 0.01

# ---------------------------------------------------------------------------
#  Aufnahme (Entwurf 2.6)
# ---------------------------------------------------------------------------
# Vorwaertsfahrt laut Raedern (wie das gerade Paket im Fahrtor).
AUFNAHME_V = 0.01
# Drehen auf der Stelle: |w| darueber, v nicht rueckwaerts.
AUFNAHME_W = 0.03
RUECKWAERTS_V = -0.01
# So lange nach einer befohlenen Drehung gleichen Vorzeichens gilt eine
# gemessene Drehung als eigene: laengster gemessener Wechsel am Rad (K-6h
# 3,05 s) plus Latenz; eine befohlene Drehung laeuft rund 2 s nach.
DREH_BEFEHL_S = 3.2
# Raeder gegen Kreisel, gleitend ueber die Lebensdauer der Spur: Unterschied
# hoechstens DREH_TOL_REL x gedrehter Winkel (Schrubben der Raeder beim
# Drehen) plus DREH_TOL_ABS_RAD (Drift ueber 25 s). Vorlaeufig, P-G3 misst.
DREH_FENSTER_S = SPUR_ALTER_S
DREH_TOL_REL = 0.3
DREH_TOL_ABS_RAD = 0.02

# ---------------------------------------------------------------------------
#  Frist und Baum (Entwurf 4, Zeile Baum)
# ---------------------------------------------------------------------------
# Frist einer Rueckfahrt: Gehaeuseweg mit V_FRIST, 1,0 s je Stueckwechsel
# (Median aus K-6j), Frist ohne Fortschritt 3,5 s und Reserve 1,5 s wie das
# gerade Paket. Sie bleibt unter time_allowance des Baums (18 s seit der
# Gegenpruefung F0, navigate_to_pose_raumfahrt_freikommen.xml; ein Test liest
# ihn) minus 1,5 s; sonst kuerzt das Tor den Abschnitt (Commit G1b: vorher
# 15 s und V_K).
FRIST_JE_WECHSEL_S = 1.0
FRIST_FEST_S = OHNE_FORTSCHRITT_S + 1.5
BAUM_ZEITRAHMEN_S = 18.0
FRIST_MAX_S = BAUM_ZEITRAHMEN_S - 1.5
# Langsamstes Hoechsttempo, das das Tor zulaesst: gerade zurueck (jedes Rad
# RAD_MAX_MPS); im Bogen und beim Drehen laesst es mehr zu. Der Rueckfolger
# faehrt langsamer (je Rad 0,034 m/s, Anlauf, um einen Radwechsel 4 mm/s);
# fuer ihn reicht die Frist mit dem festen Anteil, weil er hoechstens einen
# Radwechsel je Rueckfahrt faehrt (gemessen im Modell mit dem Servo:
# hoechstens 0,98 der Frist; mit 1,5 s Standzeit beim Umkehren endet er
# knapp vor dem Ende mit zeit). Befund der Gegenpruefung: die fruehere
# Begruendung „rechnet unguenstig“ galt nur gegen die Grenze des Tors.
V_FRIST = RAD_MAX_MPS

# ---------------------------------------------------------------------------
#  Antrieb: Rundung auf ganze Motor-U/min (base_hardware_params.yaml)
# ---------------------------------------------------------------------------
RAD_RADIUS_M = 0.0624
SPURWEITE_M = 0.3845
GETRIEBE = 10.0
UPM_JE_MPS = 60.0 * GETRIEBE / (2.0 * math.pi * RAD_RADIUS_M)
# Bremsen (einzige Ausnahme der Richtungspruefung, Entwurf 2.2): Der Befehl
# verkleinert den zuletzt ausgegebenen verhaeltnisgleich, und das schnellere
# Rad wird dabei um mindestens eine Stufe der Rundung langsamer (1 Motor-U/min,
# 0,65 mm/s); dann kommt am Antrieb sicher ein kleinerer Sollwert an. Derselbe
# Befehl (Faktor 1) oder ein kaum kleinerer ist kein Bremsen und wird an der
# jetzigen Station geprueft (Gegenpruefung vom 13.12.2026).
BREMSEN_MIN_MPS = 1.0 / UPM_JE_MPS

# ---------------------------------------------------------------------------
#  Gierdrift (Entwurf 2.3, 9.1 Nr. 11)
# ---------------------------------------------------------------------------
# Budget der Reserve fuer Gierdrift zwischen Aufnahme und Rueckfahrt und ihr
# Hebel (Rueckweg plus Bugecke): hoechstens 0,00235 rad Drift. Mit der in
# den Pausen gemessenen Drift (K-6l, 53,9 urad/s) reicht das fuer
# SPUR_ALTER_S 25 s plus Frist 16,5 s plus bis 1 s bis zum ersten Befehl
# plus 1 s Auslauf (43,5 s: 1,84 mm).
GIERDRIFT_BUDGET_M = 0.00185
GIERDRIFT_HEBEL_M = WEG_MAX_M + R_BUG_M
GIERDRIFT_RAD_MAX = GIERDRIFT_BUDGET_M / GIERDRIFT_HEBEL_M
# Zeiten im Fahrtor um die Frist: bis zum ersten Befehl nach dem Einfrieren
# (cmd_vel_mission_gate.FREIKOMMEN_WEG_BEREIT_S) und Auslauf nach dem Ende
# (FREIKOMMEN_AUSLAUF_S); ein Test haelt sie gleich.
ZEIT_BIS_BEFEHL_S = 1.0
AUSLAUF_S = 1.0
# Unter so viel Alter nicht kuerzen, sondern Reserve vergroessern
# (D_ABBRUCH_M kleiner, nicht unter 10 mm); reicht das nicht, kein
# gebogenes Freikommen.
SPUR_ALTER_MIN_S = 5.0

# Antriebsprobe des gebogenen Pakets (FK-PG/FK-LG, Entwurf 7.3). None heisst
# ausdruecklich "nicht belegt": ohne Beleg kein gebogenes Freikommen mit
# Antrieb.
RUECKWAERTS_PROBE_GEBOGEN: Optional[str] = None

# Weg, den das Tor einmal je Aktivierung veroeffentlicht (Entwurf 3.2).
WEG_SCHEMA = 'fahrtor_freikommen_weg.v1'
# Jetzige Lage, juengster Punkt, 40 volle und der gemischte: Liegen die Punkte
# knapp unter PUNKT_M auseinander, sind es 43 (Befund der Gegenpruefung: mit +2
# lehnte der Knoten einen solchen Weg ab).
WEG_PUNKTE_MAX = int(round(WEG_MAX_M / PUNKT_M)) + 3

# Gruende (Stand des Fahrtors, Meldungen; Werte wie freikommen_spur)
GRUND_KEINE_SPUR = 'keine_spur'
GRUND_SPUR_ZU_ALT = 'spur_zu_alt'
GRUND_SPUR_ZU_KURZ = 'spur_zu_kurz'
GRUND_LAGE_UNGUELTIG = 'lage_ungueltig'
GRUND_LAGE_NEBEN_SPUR = 'lage_neben_spur'
GRUND_HAND = 'hand_oder_schlupf'
GRUND_RAEDER_FEHLEN = 'raeder_fehlen'
GRUND_RUECKWAERTS = 'rueckwaerts'
GRUND_ZEIT_RUECKWAERTS = 'zeit_rueckwaerts'
# Rueckfahrt
GRUND_ABWEICHUNG = 'abweichung'
GRUND_UMKEHR = 'umkehr'
GRUND_WEG = 'weg'
GRUND_OHNE_FORTSCHRITT = 'ohne_fortschritt'
# Befehl
GRUND_BEFEHL_UNGUELTIG = 'befehl_ungueltig'
GRUND_RAD_ZU_SCHNELL = 'rad_zu_schnell'
GRUND_RAMPE = 'rampe'
GRUND_RICHTUNG = 'richtung'
GRUND_VORSCHAU = 'vorschau'


def _endlich(*werte) -> bool:
    return all(
        not isinstance(wert, bool) and isinstance(wert, (int, float))
        and math.isfinite(wert) for wert in werte)


def wickeln(winkel: float) -> float:
    """Winkel nach (-pi, pi]."""
    return math.atan2(math.sin(winkel), math.cos(winkel))


# ---------------------------------------------------------------------------
#  Ecken, Eckenabstand, Gehaeusetempo
# ---------------------------------------------------------------------------

def ecken(lage: Sequence[float]) -> Tuple[Tuple[float, float], ...]:
    """Weltpunkte der vier Ecken einer Lage (x, y, Gier)."""
    x, y, gier = lage
    c, s = math.cos(gier), math.sin(gier)
    return tuple((x + c * ex - s * ey, y + s * ex + c * ey) for ex, ey in ECKEN)


def eckenabstand(p: Sequence[float], q: Sequence[float]) -> float:
    """Groesster Abstand derselben Ecke in zwei Lagen (Entwurf 2.2).

    Satz 1: Ist er hoechstens r, liegt jeder Punkt des Gehaeuses in q
    hoechstens r neben dem Gehaeuse in p.
    """
    return max(math.hypot(a[0] - b[0], a[1] - b[1])
               for a, b in zip(ecken(p), ecken(q)))


def gtempo(v: float, w: float) -> float:
    """Gehaeusetempo: groesstes Tempo einer Ecke bei (v, w).

    Die Ecke (cx, cy) bewegt sich mit (v - w cy, w cx); das Maximum ueber
    die vier Ecken liegt an einer Bugecke: sqrt((|v| + 0,23 |w|)^2 +
    (0,31 w)^2).
    """
    return math.hypot(abs(v) + HALBE_BREITE_M * abs(w), BUG_M * abs(w))


def raeder(v: float, w: float) -> Tuple[float, float]:
    """Radtempo links, rechts [m/s] (wie base_hardware: v -/+ w b/2)."""
    return v - w * SPURWEITE_M / 2.0, v + w * SPURWEITE_M / 2.0


def radsollwerte_upm(v: float, w: float) -> Tuple[int, int]:
    """Motor-U/min je Rad, auf ganze Zahlen gerundet wie base_hardware."""
    links, rechts = raeder(v, w)
    return int(round(links * UPM_JE_MPS)), int(round(rechts * UPM_JE_MPS))


def nach_rundung(v: float, w: float) -> Tuple[float, float]:
    """(v, w), das nach der Rundung auf ganze Motor-U/min wirklich ankommt."""
    links, rechts = (u / UPM_JE_MPS for u in radsollwerte_upm(v, w))
    return 0.5 * (links + rechts), (rechts - links) / SPURWEITE_M


def gtempo_nach_rundung(v: float, w: float) -> float:
    """Gehaeusetempo nach der Rundung auf ganze Motor-U/min."""
    return gtempo(*nach_rundung(v, w))


def anhalteweg_vw(v: float, w: float) -> float:
    """Gehaeuseweg vom Befehl bis zum Stand (Entwurf 2.2).

    Latenz und halbe Bremszeit des Antriebs mit vollem Tempo, dann die
    kleinste Rampe des Glaetters bis null (unguenstig).
    """
    g = gtempo(v, w)
    t_stop = max(abs(v) / A_V, abs(w) / A_W)
    return g * (T_LAT_S + 0.5 * T_BREMS_S) + 0.5 * g * t_stop


def bewege(lage: Sequence[float], v: float, w: float, dt: float) -> Lage:
    """Lage nach dt mit festem (v, w) (Kreisbogen)."""
    x, y, gier = lage
    if abs(w) < 1e-9:
        return (x + v * dt * math.cos(gier), y + v * dt * math.sin(gier), gier)
    neu = gier + w * dt
    r = v / w
    return (x + r * (math.sin(neu) - math.sin(gier)),
            y - r * (math.cos(neu) - math.cos(gier)), neu)


def _schrittrichtung(a: Sequence[float], b: Sequence[float]) -> float:
    """Richtung des Schritts a -> b als Winkel von (vorwaerts, R_Bug x Gier)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    laengs = math.cos(a[2]) * dx + math.sin(a[2]) * dy
    return math.atan2(R_BUG_M * wickeln(b[2] - a[2]), laengs)


def ausduennen(lagen: Sequence[Sequence[float]]) -> Tuple[Lage, ...]:
    """Lagen (alt -> neu) im Abstand der Spur: eine Lage, sobald ihre Ecken
    mindestens ``PUNKT_M`` von der zuletzt behaltenen liegen (wie
    ``Lagenspur.aufnehmen``); die juengste bleibt immer."""
    aus = []
    for p in lagen:
        p = (float(p[0]), float(p[1]), float(p[2]))
        if not aus or eckenabstand(aus[-1], p) >= PUNKT_M - 1e-12:
            aus.append(p)
    if lagen and aus[-1] != tuple(float(v) for v in lagen[-1][:3]):
        aus.append(tuple(float(v) for v in lagen[-1][:3]))
    return tuple(aus)


def stueckwechsel(lagen: Sequence[Sequence[float]]) -> int:
    """Zahl der Stueckwechsel in einer Lagenfolge (alt -> neu), ohne Grenze.

    Gezaehlt wie ``Lagenspur.abschnitt`` an den Lagen im Abstand der Spur
    (``ausduennen``): Schritte mit mehr als halbem ``PUNKT_M`` Eckenweg;
    Wechsel, wenn sich die Richtung zwischen zwei solchen Schritten um mehr
    als ``STUECKWECHSEL_GRAD`` aendert.
    """
    lagen = ausduennen(lagen)
    zahl, vorher = 0, None
    for a, b in zip(lagen, lagen[1:]):
        if eckenabstand(a, b) <= 0.5 * PUNKT_M:
            continue
        r = _schrittrichtung(a, b)
        if vorher is not None and math.degrees(abs(wickeln(r - vorher))) > STUECKWECHSEL_GRAD:
            zahl += 1
        vorher = r
    return zahl


def achsweg_m(lagen: Sequence[Sequence[float]]) -> float:
    """Groesster Abstand der Achse von der juengsten Lage (alt -> neu)."""
    if not lagen:
        return 0.0
    q = lagen[-1]
    return max(math.hypot(p[0] - q[0], p[1] - q[1]) for p in lagen)


def drehanteil_m(lagen: Sequence[Sequence[float]]) -> float:
    """Gehaeuseweg der Schritte, in denen die Achse kaum mitlaeuft (Drehen
    auf der Stelle: Achsweg unter einem Fuenftel des Eckenwegs)."""
    summe = 0.0
    for a, b in zip(lagen, lagen[1:]):
        d = eckenabstand(a, b)
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.2 * d:
            summe += d
    return summe


# ---------------------------------------------------------------------------
#  Lagenspur und eingefrorener Abschnitt
# ---------------------------------------------------------------------------

Abschnitt = namedtuple('Abschnitt', 'lagen sigma grund stueckwechsel t_alt')
Abschnitt.__doc__ = ('Eingefrorener Abschnitt: Lagen alt -> neu (die juengste ist die '
                     'jetzige), Gehaeuseweg sigma je Lage ab der aeltesten, Grund (leer: '
                     'gebildet), Stueckwechsel (hoechstens STUECKWECHSEL_MAX), Zeit der '
                     'aeltesten Lage.')


class Lagenspur:
    """Lagen (x, y, Gier, Zeit) im Odometrierahmen, ein Punkt je PUNKT_M.

    Welche Lagen hinein duerfen, entscheidet ``Aufnahme`` (Regel 2.6); die
    Spur selbst prueft nur Endlichkeit, Zeitfolge und Abstand.
    """

    def __init__(self, punkte_max: int = 200):
        if isinstance(punkte_max, bool) or not isinstance(punkte_max, int) or punkte_max < 2:
            raise ValueError('punkte_max muss eine ganze Zahl >= 2 sein')
        self._punkte = deque(maxlen=punkte_max)
        self._juengste_zeit: Optional[float] = None
        self._letzter_grund = GRUND_KEINE_SPUR

    @property
    def leer(self) -> bool:
        return not self._punkte

    @property
    def punkte(self) -> Tuple[Tuple[float, float, float, float], ...]:
        return tuple(self._punkte)

    @property
    def juengste_zeit(self) -> Optional[float]:
        return self._juengste_zeit

    def vor_dem_juengsten(self, x: float, y: float, gier: float) -> bool:
        """Liegt die Lage mindestens ``PUNKT_M`` (Ecken) vom juengsten Punkt und
        die Achse vor ihm (in seiner Blickrichtung)?"""
        if not self._punkte:
            return False
        jx, jy, jg, _t = self._punkte[-1]
        if eckenabstand((jx, jy, jg), (x, y, gier)) < PUNKT_M - 1e-12:
            return False
        return (x - jx) * math.cos(jg) + (y - jy) * math.sin(jg) > 0.0

    @property
    def letzter_grund(self) -> str:
        """Grund des letzten Leerens (vor der ersten Aufnahme keine_spur)."""
        return self._letzter_grund

    def leeren(self, grund: str) -> None:
        self._punkte.clear()
        self._juengste_zeit = None
        self._letzter_grund = str(grund)

    def aufnehmen(self, x: float, y: float, gier: float, zeit: float) -> bool:
        """Eine Lage; ein Punkt kommt dazu, wenn seine Ecken mindestens
        ``PUNKT_M`` vom juengsten Punkt liegen. Zeit nie rueckwaerts."""
        if not _endlich(x, y, gier, zeit):
            return False
        if self._juengste_zeit is not None and zeit < self._juengste_zeit:
            self.leeren(GRUND_ZEIT_RUECKWAERTS)
            return False
        lage = (float(x), float(y), wickeln(float(gier)))
        if not self._punkte or eckenabstand(self._punkte[-1][:3], lage) >= PUNKT_M - 1e-12:
            self._punkte.append(lage + (float(zeit),))
        self._juengste_zeit = float(zeit)
        return True

    def abschnitt(self, q: Sequence[float], jetzt: float,
                  weg_max_m: float = WEG_MAX_M) -> Abschnitt:
        """Den juengsten Abschnitt bis ``weg_max_m`` Gehaeuseweg einfrieren.

        ``q``: jetzige Lage (wird der juengste Punkt). Von hinten nach vorn
        endet die Kette bei einem Punkt aelter als ``SPUR_ALTER_S``, einer
        Luecke ueber ``LUECKE_M``, beim Erreichen von ``weg_max_m`` (der
        letzte Punkt wird dorthin gemischt) oder vor dem dritten
        Stueckwechsel. Liegt q mehr als ``PUNKT_M`` neben dem juengsten
        Punkt: Grund ``lage_neben_spur``.
        """
        if not self._punkte:
            return Abschnitt((), (), self._letzter_grund or GRUND_KEINE_SPUR, 0, None)
        if not (len(q) == 3 and _endlich(*q, jetzt, weg_max_m)):
            return Abschnitt((), (), GRUND_LAGE_UNGUELTIG, 0, None)
        q = (float(q[0]), float(q[1]), wickeln(float(q[2])))
        if eckenabstand(self._punkte[-1][:3], q) > PUNKT_M:
            return Abschnitt((), (), GRUND_LAGE_NEBEN_SPUR, 0, None)
        kette = [q]
        weg = 0.0
        t_alt = float(jetzt)
        wechsel = 0
        r_alt = None
        for x, y, g, t in reversed(self._punkte):
            if jetzt - t > SPUR_ALTER_S:
                break
            p = (x, y, g)
            d = eckenabstand(kette[-1], p)
            if d > LUECKE_M:
                break
            if d > 0.5 * PUNKT_M:
                r = _schrittrichtung(p, kette[-1])
                if r_alt is not None and math.degrees(abs(wickeln(r - r_alt))) > STUECKWECHSEL_GRAD:
                    wechsel += 1
                    if wechsel > STUECKWECHSEL_MAX:
                        wechsel = STUECKWECHSEL_MAX
                        break
                r_alt = r
            if weg + d >= weg_max_m:
                f = (weg_max_m - weg) / d if d > 0.0 else 0.0
                a = kette[-1]
                kette.append((a[0] + f * (p[0] - a[0]), a[1] + f * (p[1] - a[1]),
                              wickeln(a[2] + f * wickeln(p[2] - a[2]))))
                t_alt = t
                break
            kette.append(p)
            t_alt = t
            weg += d
        kette.reverse()                       # alt -> neu
        sigma = [0.0]
        for a, b in zip(kette, kette[1:]):
            sigma.append(sigma[-1] + eckenabstand(a, b))
        return Abschnitt(tuple(kette), tuple(sigma), '', wechsel, t_alt)


class Drehpruefung:
    """Raeder gegen Kreisel und befohlene Drehung (Entwurf 2.6, Punkte 2, 3).

    ``odom`` summiert gleitend ueber ``DREH_FENSTER_S`` die Drehung laut
    Kreisel (/odom, EKF) und laut Raedern; ein kurzes Fenster liesse eine
    langsame Drehung von Hand durch. ``befehl`` merkt, wann das Tor zuletzt
    eine Drehung je Vorzeichen ausgegeben hat.
    """

    def __init__(self, fenster_s: float = DREH_FENSTER_S,
                 tol_rel: float = DREH_TOL_REL, tol_abs_rad: float = DREH_TOL_ABS_RAD):
        if not (_endlich(fenster_s, tol_rel, tol_abs_rad) and fenster_s > 0.0
                and tol_rel >= 0.0 and tol_abs_rad >= 0.0):
            raise ValueError('Fenster und Toleranzen muessen endlich und >= 0 sein')
        self.fenster_s = float(fenster_s)
        self.tol_rel = float(tol_rel)
        self.tol_abs = float(tol_abs_rad)
        self._verlauf = deque()             # (t, dth_kreisel, dth_raeder)
        self.kreisel = 0.0
        self.raeder = 0.0
        self.betrag = 0.0
        self._befohlen = {1: -math.inf, -1: -math.inf}

    def befehl(self, zeit: float, w: float) -> None:
        """Ausgang des Tors im Modus mission (nur das Vorzeichen von w zaehlt)."""
        if _endlich(zeit, w) and abs(w) > 1e-6:
            self._befohlen[1 if w > 0.0 else -1] = float(zeit)

    def drehung_befohlen(self, zeit: float, w: float) -> bool:
        """Hat das Tor in den letzten DREH_BEFEHL_S eine Drehung gleichen
        Vorzeichens ausgegeben?"""
        if not _endlich(zeit, w) or w == 0.0:
            return False
        return 0.0 <= zeit - self._befohlen[1 if w > 0.0 else -1] <= DREH_BEFEHL_S

    def unterschied(self) -> Tuple[float, float]:
        """(|Kreisel - Raeder|, erlaubt) im Fenster [rad]."""
        return (abs(self.kreisel - self.raeder),
                self.tol_rel * self.betrag + self.tol_abs)

    def odom(self, zeit: float, dth_kreisel: float, dth_raeder: float) -> bool:
        """Drehung seit der letzten Nachricht; falsch heisst hand_oder_schlupf."""
        if not _endlich(zeit, dth_kreisel, dth_raeder):
            return False
        self._verlauf.append((float(zeit), float(dth_kreisel), float(dth_raeder)))
        self.kreisel += dth_kreisel
        self.raeder += dth_raeder
        self.betrag += abs(dth_kreisel)
        while self._verlauf and self._verlauf[0][0] < zeit - self.fenster_s:
            _t, a, b = self._verlauf.popleft()
            self.kreisel -= a
            self.raeder -= b
            self.betrag -= abs(a)
        self.betrag = max(self.betrag, 0.0)
        abstand, erlaubt = self.unterschied()
        return abstand <= erlaubt


def aufnahme_art(v: float, w: float) -> str:
    """'fahrt', 'drehen', 'rueckwaerts' oder '' (Stand), Entwurf 2.6.

    ``v`` laut Raedern (/odom linear.x), ``w`` laut Kreisel (/odom
    angular.z).
    """
    if not _endlich(v, w):
        return ''
    if v > AUFNAHME_V:
        return 'fahrt'
    if v < RUECKWAERTS_V:
        return 'rueckwaerts'
    if abs(w) > AUFNAHME_W:
        return 'drehen'
    return ''


class Aufnahme:
    """Aufnahmeregel 2.6: Lagenspur und Drehpruefung zusammen.

    Der Aufrufer (Fahrtor, Auswertung) ruft ``odom`` nur im Modus mission mit
    frischer, gleicher Kennung der Stetigkeit und ``befehl`` mit jedem
    Ausgang des Tors in diesem Modus. ``ohne_raeder``: ohne Drehung laut
    Raedern weiter aufnehmen (nur fuer Auswertungen von Aufzeichnungen ohne
    Radthema, dort ausdruecklich vermerkt); sonst leert eine fehlende
    Raddrehung die Spur (fail-closed).
    """

    def __init__(self, ohne_raeder: bool = False, punkte_max: int = 200):
        self.spur = Lagenspur(punkte_max)
        self.dreh = Drehpruefung()
        self.ohne_raeder = bool(ohne_raeder)
        self.geleert = {}                  # Grund -> Zahl (fuer Auswertungen)

    def _leeren(self, grund: str) -> str:
        if not self.spur.leer or self.spur.letzter_grund != grund:
            self.geleert[grund] = self.geleert.get(grund, 0) + 1
        self.spur.leeren(grund)
        return grund

    def befehl(self, zeit: float, w: float) -> None:
        self.dreh.befehl(zeit, w)

    def odom(self, zeit: float, x: float, y: float, gier: float, v: float,
             w: float, dth_kreisel: float, dth_raeder: Optional[float] = None) -> str:
        """Eine Odometrienachricht; gibt '' oder den Grund des Leerens zurueck."""
        if not _endlich(zeit, x, y, gier, v, w, dth_kreisel):
            return self._leeren(GRUND_LAGE_UNGUELTIG)
        if dth_raeder is None:
            if not self.ohne_raeder:
                return self._leeren(GRUND_RAEDER_FEHLEN)
        elif not self.dreh.odom(zeit, dth_kreisel, dth_raeder):
            return self._leeren(GRUND_HAND)
        art = aufnahme_art(v, w)
        if art == 'fahrt':
            self.spur.aufnehmen(x, y, gier, zeit)
        elif art == 'drehen':
            if not self.dreh.drehung_befohlen(zeit, w):
                return self._leeren(GRUND_HAND)
            self.spur.aufnehmen(x, y, gier, zeit)
        elif art == 'rueckwaerts':
            return self._leeren(GRUND_RUECKWAERTS)
        elif v >= 0.0 and self.spur.vor_dem_juengsten(x, y, gier):
            # Kriechen unter AUFNAHME_V vor dem Halt (Befund der Gegenpruefung
            # vom 15.12.2026, Reihe FG): Ohne diese Lagen lag die jetzige Lage
            # nach einem langsamen Auslauf mehr als PUNKT_M neben dem juengsten
            # Punkt (lage_neben_spur), das gerade Paket haette zurueckgesetzt.
            # Nur vorwaerts und nur, wenn Amadeus wirklich weiter ist: Im Stand
            # mit Rauschen kommt kein Punkt und keine Zeit dazu.
            self.spur.aufnehmen(x, y, gier, zeit)
        return ''


# ---------------------------------------------------------------------------
#  Wie weit waere zurueckzusetzen erlaubt?
# ---------------------------------------------------------------------------

def frist_s(laenge_m: float, wechsel: int) -> float:
    """Frist einer Rueckfahrt ueber laenge_m Gehaeuseweg mit Stueckwechseln."""
    return laenge_m / V_FRIST + FRIST_JE_WECHSEL_S * wechsel + FRIST_FEST_S


def laenge_fuer_frist(wechsel: int) -> float:
    """Laengster Gehaeuseweg, dessen Frist hoechstens FRIST_MAX_S ist."""
    return max(0.0, min(WEG_MAX_M, (FRIST_MAX_S - FRIST_FEST_S
                                    - FRIST_JE_WECHSEL_S * wechsel) * V_FRIST))


Rueckweg = namedtuple('Rueckweg', 'zulaessig grund gehaeuseweg_m achsweg_m drehanteil_m '
                                  'stueckwechsel lagen sigma frist_s gekuerzt')
Rueckweg.__doc__ = ('Ergebnis von rueckweg: zulaessig (bool), Grund (leer: zulaessig), '
                    'Gehaeuseweg, Achsweg und Drehanteil des Abschnitts [m], '
                    'Stueckwechsel, Lagen (alt -> neu) und sigma, Frist [s], ob fuer die '
                    'Frist gekuerzt wurde.')


def rueckweg(spur: Lagenspur, q: Sequence[float], jetzt: float,
             mit_frist: bool = True) -> Rueckweg:
    """Wie weit waere aus der jetzigen Lage q zurueckzusetzen erlaubt?

    Abschnitt nach ``Lagenspur.abschnitt``; mit ``mit_frist`` wie das Tor
    gekuerzt, bis die Frist hoechstens ``FRIST_MAX_S`` ist. Zulaessig nur,
    wenn die Achse mindestens ``ACHS_MIN_M`` zurueck kann. Ohne Stetigkeit,
    Lage, Laser und Zaehler (das prueft das Tor zusaetzlich).
    """
    leer = Rueckweg(False, '', 0.0, 0.0, 0.0, 0, (), (), None, False)
    try:
        if len(q) != 3 or not _endlich(*q, jetzt):
            return leer._replace(grund=GRUND_LAGE_UNGUELTIG)
    except TypeError:
        return leer._replace(grund=GRUND_LAGE_UNGUELTIG)
    if spur.leer:
        return leer._replace(grund=spur.letzter_grund or GRUND_KEINE_SPUR)
    if not 0.0 <= jetzt - spur.juengste_zeit <= SPUR_ALTER_S:
        return leer._replace(grund=GRUND_SPUR_ZU_ALT)
    ab = spur.abschnitt(q, jetzt)
    if ab.grund:
        return leer._replace(grund=ab.grund)
    gekuerzt = False
    laenge = ab.sigma[-1] if ab.sigma else 0.0
    if mit_frist and frist_s(laenge, ab.stueckwechsel) > FRIST_MAX_S + 1e-9:
        ab = spur.abschnitt(q, jetzt, weg_max_m=laenge_fuer_frist(ab.stueckwechsel))
        gekuerzt = True
        laenge = ab.sigma[-1] if ab.sigma else 0.0
    achs = achsweg_m(ab.lagen)
    zul = len(ab.lagen) >= 2 and achs >= ACHS_MIN_M - 1e-9
    return Rueckweg(zul, '' if zul else GRUND_SPUR_ZU_KURZ, laenge, achs,
                    drehanteil_m(ab.lagen), ab.stueckwechsel, ab.lagen, ab.sigma,
                    frist_s(laenge, ab.stueckwechsel), gekuerzt)


# ---------------------------------------------------------------------------
#  Der eingefrorene Weg
# ---------------------------------------------------------------------------

def _seg_abstand(qe, ea, eb, t_von: float, t_bis: float) -> Tuple[float, float]:
    """min ueber t in [t_von, t_bis] von max_k |qe_k - (ea_k + t (eb_k - ea_k))|.

    Die Ecken zwischen zwei Spurpunkten werden linear gemischt (die wahre
    Zwischenlage weicht hoechstens R dtheta^2 / 8 ab, 0,03 mm). Der Abstand
    ist in t konvex (Maximum konvexer Funktionen): Dreiteilung genuegt.
    """
    def f(t):
        return max(math.hypot(q[0] - a[0] - t * (b[0] - a[0]),
                              q[1] - a[1] - t * (b[1] - a[1]))
                   for q, a, b in zip(qe, ea, eb))
    lo, hi = t_von, t_bis
    for _ in range(25):
        m1, m2 = lo + (hi - lo) / 3.0, hi - (hi - lo) / 3.0
        if f(m1) <= f(m2):
            hi = m2
        else:
            lo = m1
    t = 0.5 * (lo + hi)
    return f(t), t


def _ecke_zur_strecke(q, a, b, t_von, t_bis) -> float:
    """Abstand eines Punkts von der Teilstrecke a + t (b - a), t in [t_von, t_bis]."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    t = t_von if l2 == 0.0 else min(t_bis, max(t_von, ((q[0] - a[0]) * vx
                                                       + (q[1] - a[1]) * vy) / l2))
    return math.hypot(q[0] - a[0] - t * vx, q[1] - a[1] - t * vy)


class Weg:
    """Eingefrorener Abschnitt: Lagen alt -> neu mit Station sigma."""

    def __init__(self, lagen: Sequence[Sequence[float]], sigma: Sequence[float]):
        if len(lagen) < 2 or len(lagen) != len(sigma):
            raise ValueError('ein Weg braucht mindestens zwei Lagen und je ein sigma')
        lagen = tuple((float(p[0]), float(p[1]), float(p[2])) for p in lagen)
        sigma = tuple(float(s) for s in sigma)
        if not all(_endlich(*p) for p in lagen) or not _endlich(*sigma):
            raise ValueError('Weg nicht endlich')
        if abs(sigma[0]) > 1e-9 or any(b < a for a, b in zip(sigma, sigma[1:])):
            raise ValueError('sigma muss bei 0 beginnen und steigen')
        self.lagen = lagen
        self.sigma = sigma
        self.laenge = sigma[-1]
        self._ecken = tuple(ecken(p) for p in lagen)

    def match(self, q: Sequence[float], s_von: float, s_bis: float,
              bevorzugt: Optional[float] = None) -> Tuple[float, float]:
        """(Eckenabstand, sigma) der besten Stelle mit sigma in [s_von, s_bis].

        Mit ``bevorzugt`` (jetzige Station): Der Abstand bleibt der kleinste
        im Fenster; als sigma gilt unter den fast gleich guten Stellen
        (hoechstens ``GLEICH_GUT_M`` schlechter) die groesste, die nicht mehr
        als ``UMKEHR_TOL_M`` vor ``bevorzugt`` liegt, sonst die kleinste.
        Beim Pendeln (10 Grad hin, 10 Grad her) gibt es dieselbe Lage zweimal;
        die Station springt dann weder nach vorn (keine falsche Umkehr) noch
        weiter zurueck als noetig (kein Abkuerzen).
        """
        qe = ecken(q)
        best_d = math.inf
        kandidaten = []
        grenze = 0.0 if bevorzugt is None else GLEICH_GUT_M
        for i in range(len(self.lagen) - 1):
            s0, s1 = self.sigma[i], self.sigma[i + 1]
            if s1 < s_von - 1e-12 or s0 > s_bis + 1e-12:
                continue
            ds = s1 - s0
            t_von = 0.0 if ds <= 0.0 else min(1.0, max(0.0, (s_von - s0) / ds))
            t_bis = 1.0 if ds <= 0.0 else min(1.0, max(0.0, (s_bis - s0) / ds))
            ea, eb = self._ecken[i], self._ecken[i + 1]
            # untere Schranke: jede Ecke einzeln an ihre Teilstrecke
            schranke = max(_ecke_zur_strecke(qk, ak, bk, t_von, t_bis)
                           for qk, ak, bk in zip(qe, ea, eb))
            if schranke > best_d + grenze:
                continue
            d, t = _seg_abstand(qe, ea, eb, t_von, t_bis)
            kandidaten.append((d, s0 + t * ds))
            best_d = min(best_d, d)
        if not kandidaten:
            i = min(range(len(self.sigma)), key=lambda k: abs(self.sigma[k] - s_von))
            return eckenabstand(q, self.lagen[i]), self.sigma[i]
        if bevorzugt is None:
            return min(kandidaten)
        gut = [s for d, s in kandidaten if d <= best_d + grenze]
        nicht_vor = [s for s in gut if s <= bevorzugt + UMKEHR_TOL_M]
        return best_d, (max(nicht_vor) if nicht_vor else min(gut))

    def lage_bei(self, s: float) -> Lage:
        s = min(max(s, 0.0), self.laenge)
        for i in range(len(self.sigma) - 1):
            if self.sigma[i] <= s <= self.sigma[i + 1] + 1e-12:
                d = self.sigma[i + 1] - self.sigma[i]
                t = 0.0 if d <= 0.0 else (s - self.sigma[i]) / d
                a, b = self.lagen[i], self.lagen[i + 1]
                return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]),
                        wickeln(a[2] + t * wickeln(b[2] - a[2])))
        return self.lagen[-1]

    def richtung(self, s: float) -> Tuple[float, float]:
        """Vorwaertsrichtung des Wegs bei s als (v, w) mit Gehaeusetempo 1."""
        a = self.lage_bei(max(s - 0.004, 0.0))
        b = self.lage_bei(min(s + 0.004, self.laenge))
        dx, dy = b[0] - a[0], b[1] - a[1]
        laengs = math.cos(a[2]) * dx + math.sin(a[2]) * dy
        dth = wickeln(b[2] - a[2])
        g = gtempo(laengs, dth)
        if g <= 1e-12:
            return 0.0, 0.0
        return laengs / g, dth / g

    def als_json(self, aktivierung: int) -> str:
        """Schema fahrtor_freikommen_weg.v1 (Lagen alt -> neu, je x, y, Gier, sigma)."""
        return json.dumps({'schema': WEG_SCHEMA, 'aktivierung': int(aktivierung),
                           'lagen': [[p[0], p[1], p[2], s]
                                     for p, s in zip(self.lagen, self.sigma)]})

    @classmethod
    def aus_json(cls, text: str, aktivierung: Optional[int] = None) -> 'Weg':
        """Weg aus dem Thema; alles Unlesbare: ValueError (fail-closed).

        sigma muss zum Eckenabstand der Lagen passen; ein Sender kann den
        Weg so nicht strecken.
        """
        try:
            d = json.loads(text)
            if d.get('schema') != WEG_SCHEMA:
                raise ValueError('Schema falsch')
            akt = d.get('aktivierung')
            if isinstance(akt, bool) or not isinstance(akt, int):
                raise ValueError('Aktivierung unlesbar')
            if aktivierung is not None and akt != aktivierung:
                raise ValueError('Aktivierung passt nicht')
            roh = d['lagen']
            if not isinstance(roh, list) or not 2 <= len(roh) <= WEG_PUNKTE_MAX:
                raise ValueError('Zahl der Lagen')
            if not all(isinstance(e, list) and len(e) == 4 and _endlich(*e) for e in roh):
                raise ValueError('Lage unlesbar')
        except (TypeError, KeyError, AttributeError, json.JSONDecodeError) as fehler:
            raise ValueError(f'Weg unlesbar: {fehler}') from None
        weg = cls([e[:3] for e in roh], [e[3] for e in roh])
        for (a, b), (sa, sb) in zip(zip(weg.lagen, weg.lagen[1:]),
                                    zip(weg.sigma, weg.sigma[1:])):
            if abs((sb - sa) - eckenabstand(a, b)) > 1e-6:
                raise ValueError('sigma passt nicht zum Weg')
        if weg.laenge > WEG_MAX_M + 1e-6:
            raise ValueError('Weg laenger als WEG_MAX_M')
        return weg


# ---------------------------------------------------------------------------
#  Pruefungen je Befehl und je Odometrienachricht
# ---------------------------------------------------------------------------

def richtung_ok(weg: Weg, s: float, v: float, w: float,
                vorher: Optional[Sequence[float]] = None) -> bool:
    """Zeigt (v, R_Bug w) rueckwaerts entlang des Wegs bei s (hoechstens 90 Grad)?

    Ausnahme (Entwurf 2.2): ein Befehl, der den zuletzt ausgegebenen
    ``vorher`` nur verhaeltnisgleich verkleinert (Bremsen), setzt eine
    schon gepruefte Richtung langsamer fort. Verkleinert heisst: Faktor
    lam >= 0 und das schnellere Rad mindestens ``BREMSEN_MIN_MPS`` langsamer;
    derselbe Befehl (lam = 1) wird an der jetzigen Station geprueft. Null
    geht immer.
    """
    if v == 0.0 and w == 0.0:
        return True
    if vorher is not None and _endlich(*vorher) and (vorher[0] != 0.0 or vorher[1] != 0.0):
        v0, w0 = vorher
        n0 = v0 * v0 + (R_BUG_M * w0) ** 2
        lam = (v * v0 + (R_BUG_M ** 2) * w * w0) / n0
        rad0 = max(abs(r) for r in raeder(v0, w0))
        if (lam >= -1e-9 and (1.0 - lam) * rad0 >= BREMSEN_MIN_MPS - 1e-12
                and math.hypot(v - lam * v0, R_BUG_M * (w - lam * w0)) <= 1e-6):
            return True
    vf, wf = weg.richtung(min(s, weg.laenge - 0.004))
    return v * (-vf) + (R_BUG_M * w) * (-R_BUG_M * wf) >= -1e-12


def vorschau_ok(weg: Weg, q: Sequence[float], s_jetzt: float, v: float, w: float,
                d_max: float = D_ABBRUCH_M) -> Tuple[bool, float]:
    """Bleibt der Bogen mit (v, w) bis zum Stand nah am Weg (Entwurf 2.2)?

    Vier Punkte auf dem Bogen ueber den Anhalteweg; jeder hoechstens d_max
    vom Weg, rueckwaerts im Fenster und nicht hinter dem Anfang des
    Abschnitts. (ok, groesster Abstand).
    """
    g = gtempo(v, w)
    if g <= 1e-9:
        return True, 0.0
    s = anhalteweg_vw(v, w)
    tau = s / g
    schlecht = 0.0
    for j in range(1, VORSCHAU_PUNKTE + 1):
        p = bewege(q, v, w, tau * j / VORSCHAU_PUNKTE)
        d, sp = weg.match(p, s_jetzt - s - VORSCHAU_RUECK_M, s_jetzt + UMKEHR_TOL_M)
        schlecht = max(schlecht, d)
        if d > d_max:
            return False, d
        if sp <= 1e-6 and eckenabstand(p, weg.lagen[0]) > 1e-3:
            return False, d               # ueber den Anfang des Abschnitts hinaus
    return True, schlecht


def rampe_ok(v: float, w: float, v_aus: float, w_aus: float, dt: float) -> bool:
    """Rampe gegen den zuletzt AUSGEGEBENEN Wert, dt = echter Abstand
    (hoechstens RAMPE_DT_MAX_S, keine Untergrenze). Null geht immer."""
    if v == 0.0 and w == 0.0:
        return True
    if not _endlich(v, w, v_aus, w_aus, dt) or dt < 0.0:
        return False
    dt = min(dt, RAMPE_DT_MAX_S)
    return (abs(v - v_aus) <= A_V * dt + RAMPE_TOL
            and abs(w - w_aus) <= A_W * dt + RAMPE_TOL)


def befehl_grund(weg: Weg, q: Sequence[float], s: float, v: float, w: float,
                 aus: Sequence[float] = (0.0, 0.0), dt: float = 0.05) -> str:
    """'' wenn das Tor diesen Befehl durchliesse, sonst der Grund des Endes.

    Reihenfolge wie im Modell des Entwurfs: Wert (v <= 0, Gehaeusetempo
    hoechstens V_K, jedes Rad hoechstens RAD_MAX_MPS, Commit G1b), Rampe,
    Richtung, Vorschau. Anlauf und Gleichlauf je Rad prueft ein eigenes Modul
    (F0a).
    """
    if not _endlich(v, w) or v > 0.0:
        return GRUND_BEFEHL_UNGUELTIG
    if v == 0.0 and w == 0.0:
        return ''
    if gtempo(v, w) > V_K + 1e-9:
        return GRUND_BEFEHL_UNGUELTIG
    if max(abs(r) for r in raeder(v, w)) > RAD_MAX_MPS + 1e-9:
        return GRUND_RAD_ZU_SCHNELL
    if not rampe_ok(v, w, aus[0], aus[1], dt):
        return GRUND_RAMPE
    if not richtung_ok(weg, s, v, w, aus):
        return GRUND_RICHTUNG
    if not vorschau_ok(weg, q, s, v, w)[0]:
        return GRUND_VORSCHAU
    return ''


class Station:
    """Zuordnung der jetzigen Lage zum Weg, nur rueckwaerts (Entwurf 2.2).

    Je Odometrienachricht: beste Stelle im Fenster [s - FENSTER_RUECK_M,
    s + FENSTER_VOR_M]; Eckenabstand ueber D_ABBRUCH_M: abweichung; mehr als
    UMKEHR_TOL_M vor s: umkehr; sonst s = min(s, beste). Ende ``weg``, wenn
    die Station hoechstens zwei Anhaltewege vor dem Anfang liegt oder der
    gefahrene Gehaeuseweg die Laenge bis auf zwei Anhaltewege erreicht;
    ``ohne_fortschritt``, wenn s OHNE_FORTSCHRITT_S lang nicht um
    FORTSCHRITT_M faellt. Nach einem Ende bleibt der Grund.
    """

    def __init__(self, weg: Weg, zeit: Optional[float] = None):
        self.weg = weg
        self.s = weg.laenge
        self.abstand = 0.0
        self.max_abstand = 0.0
        self.gehaeuseweg = 0.0
        self.grund = ''
        self._q_alt = weg.lagen[-1]
        self._fortschritt = (self.s, zeit)

    def _ende(self, grund: str) -> str:
        if not self.grund:
            self.grund = grund
        return self.grund

    def odom(self, q: Sequence[float], zeit: Optional[float] = None) -> str:
        if self.grund:
            return self.grund
        if len(q) != 3 or not _endlich(*q) or (zeit is not None and not _endlich(zeit)):
            return self._ende(GRUND_LAGE_UNGUELTIG)
        self.gehaeuseweg += eckenabstand(self._q_alt, q)
        self._q_alt = tuple(q)
        d, s = self.weg.match(q, self.s - FENSTER_RUECK_M, self.s + FENSTER_VOR_M,
                              bevorzugt=self.s)
        self.abstand = d
        self.max_abstand = max(self.max_abstand, d)
        if d > D_ABBRUCH_M:
            return self._ende(GRUND_ABWEICHUNG)
        if s > self.s + UMKEHR_TOL_M:
            return self._ende(GRUND_UMKEHR)
        self.s = min(self.s, s)
        if (self.s <= 2.0 * ANHALTEWEG_M
                or self.gehaeuseweg >= self.weg.laenge - 2.0 * ANHALTEWEG_M):
            return self._ende(GRUND_WEG)
        if zeit is not None:
            s_f, t_f = self._fortschritt
            if t_f is None or s_f - self.s >= FORTSCHRITT_M:
                self._fortschritt = (self.s, zeit)
            elif zeit - t_f > OHNE_FORTSCHRITT_S:
                return self._ende(GRUND_OHNE_FORTSCHRITT)
        return ''

    def uhr_anhalten(self, zeit: Optional[float]) -> None:
        """Die Uhr ohne Fortschritt steht (Bezugszeit ruckt mit, die Bezugsstelle
        bleibt): Das Fahrtor ruft das waehrend eines Anlaufs im Gleichlauf
        (Beginn und nach jedem Radwechsel, bis beide Raeder folgen), den
        ANLAUF_FRIST_S begrenzt. Sonst summierten sich am Radwechsel Bremsen,
        Ruhe, Wechselverzug des Servos (bis 3 s, K-6h) und Bestaetigung ueber
        OHNE_FORTSCHRITT_S (Befund der Gegenpruefung vom 15.12.2026)."""
        if self.grund or zeit is None or not _endlich(zeit):
            return
        s_f, t_f = self._fortschritt
        if t_f is not None:
            self._fortschritt = (s_f, max(t_f, float(zeit)))


# ---------------------------------------------------------------------------
#  Laser im Weg (Commit G3, ENTWURF_GEBOGEN.md 5)
# ---------------------------------------------------------------------------
# Mehr als so viele Laserpunkte im Gehaeuse an noch zu fahrenden Lagen: keine
# Rueckfahrt oder ihr Ende (wie der Haltebereich des Kollisionsmonitors,
# max_points 3, kollisionsmonitor_raumfahrt.yaml).
WEG_BELEGT_MEHR_ALS = 3
GRUND_WEG_BELEGT = 'weg_belegt'
# Weiter als so weit von base_link liegt kein Punkt je im Gehaeuse einer Lage
# des Wegs: groesster Achsweg (hoechstens WEG_MAX_M) plus Abstand der Bugecke.
WEG_BELEGT_REICHWEITE_M = WEG_MAX_M + R_BUG_M
_R_GEHAEUSE_2 = max(R_BUG_M, R_HECK_M) ** 2


def im_gehaeuse(x: float, y: float) -> bool:
    """Punkt (base_link) im Rechteck der Kontur ohne Polster."""
    return -HECK_M <= x <= BUG_M and abs(y) <= HALBE_BREITE_M


def lagen_bis_zum_anfang(weg: Weg, s_jetzt: float) -> Tuple[Lage, ...]:
    """Noch zu fahrende Lagen: vom Stand s_jetzt bis zum Anfang des Wegs im
    Abstand PUNKT_M (Gehaeuseweg), der Anfang selbst immer dabei."""
    s = min(max(float(s_jetzt), 0.0), weg.laenge)
    lagen = []
    while s > 0.0:
        lagen.append(weg.lage_bei(s))
        s -= PUNKT_M
    lagen.append(weg.lagen[0])
    return tuple(lagen)


def weg_belegt_punkte(weg: Weg, s_jetzt: float, q: Sequence[float],
                      punkte_base: Sequence[Sequence[float]]) -> int:
    """Laserpunkte, die im Gehaeuse an einer noch zu fahrenden Lage laegen.

    ``punkte_base``: (x, y) in base_link der jetzigen Lage ``q`` (Rahmen des
    Wegs). Punkte im jetzigen Gehaeuse zaehlen nicht (eigene Punkte; K-6l:
    keine). Gehaeuse: Kontur ohne Polster. Jeder Punkt zaehlt hoechstens
    einmal. Hinter Amadeus sieht der Laser nichts (Mastschatten); dort gilt
    nur die Spurregel.
    """
    lagen = [(x, y, math.cos(g), math.sin(g))
             for x, y, g in lagen_bis_zum_anfang(weg, s_jetzt)]
    x0, y0, g0 = q
    c0, s0 = math.cos(g0), math.sin(g0)
    zahl = 0
    for px, py in punkte_base:
        if im_gehaeuse(px, py):
            continue
        wx, wy = x0 + c0 * px - s0 * py, y0 + s0 * px + c0 * py
        for xk, yk, ck, sk in lagen:
            dx, dy = wx - xk, wy - yk
            if dx * dx + dy * dy > _R_GEHAEUSE_2:
                continue
            if im_gehaeuse(ck * dx + sk * dy, -sk * dx + ck * dy):
                zahl += 1
                break
    return zahl


def spur_alter_vorschlag_s(drift_rad_s: float, frist: float = FRIST_MAX_S,
                           drift_max_rad: float = GIERDRIFT_RAD_MAX) -> Optional[float]:
    """Vorschlag fuer SPUR_ALTER_S aus der gemessenen Gierdrift (Entwurf 2.3).

    min(SPUR_ALTER_S, drift_max_rad / Drift - frist - ZEIT_BIS_BEFEHL_S -
    AUSLAUF_S). Kein Wert (None) bei
    unlesbarer Drift; ohne Drift SPUR_ALTER_S. Unter SPUR_ALTER_MIN_S
    (auch negativ) gilt der Entwurf: Reserve vergroessern statt kuerzen,
    reicht das nicht, kein gebogenes Freikommen.
    """
    if not _endlich(drift_rad_s, frist, drift_max_rad) or drift_rad_s < 0.0:
        return None
    if drift_rad_s == 0.0:
        return SPUR_ALTER_S
    return min(SPUR_ALTER_S, drift_max_rad / drift_rad_s - frist
               - ZEIT_BIS_BEFEHL_S - AUSLAUF_S)

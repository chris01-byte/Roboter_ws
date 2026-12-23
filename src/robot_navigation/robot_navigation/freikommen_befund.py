"""ROS-frei: Befund des Knotens freikommen (Paket Freikommen, Commit F3).

Entwurf Freikommen 3.3, Entscheidungen des Integrators 4.2 bis 4.9. Der
Knoten ``freikommen`` entscheidet, ob eine Rueckfahrt **sinnvoll** ist; ob sie
**zulaessig** ist, entscheidet allein das Fahrtor (Spur, Zaehler, Sperren).
Dieses Modul haelt die Rechnungen dafuer ohne ROS, damit sie einzeln testbar
sind und das Werkzeug ``raumfahrt_messung.py`` (Auswertung 5) dieselben
Regeln nutzen kann:

- Laserpunkte wie die Scan-Quelle des Kollisionsmonitors (jeder endliche
  Strahl in [range_min, range_max], per Lage des Lasers nach base_link);
  dieselbe Rechnung wie ``turn_area`` und ``raumfahrt_pruefen``.
- Punkte im Haltebereich StopVorne (Regel ``Polygon::isPointInside``, keine
  Ausnahme fuer den Mastsektor, wie der Monitor), im Rand um die gepolsterte
  Kontur und im Drehring (je ausserhalb des Mastsektors), Vorschau des
  Haltebereichs fuer die Rueckfahrt.
- ``Befehlsverlauf``: was Regler (/cmd_vel_nav_raw) und Fahrtor
  (/cmd_vel_nav) zuletzt befahlen; daraus der Anlass (``anlass``).
- ``MonitorHalt``: „Kollisionsmonitor haelt, Nav2 will fahren“ (KONZEPT
  10.23, 10.44), der Anlass im Paket Annaeherung.
- ``Stellen``: Zaehler je Stelle und je Fahrt (2 und 4, Entscheidung 4.3);
  die zweite Rueckfahrt an einer Stelle und die vierte einer Fahrt sind die
  letzten (danach endet die Fahrt, Amadeus steht frei).

Nach hinten sieht der Laser nichts (Mastschatten): Kein Befund hier sagt
etwas ueber den Bereich hinter Amadeus. Dass dort frei ist, nimmt nur die
Spurregel des Fahrtors an (eben selbst vorwaerts befahren).
"""

from collections import deque
import math
from typing import Iterable, List, Optional, Sequence, Tuple

from robot_navigation import freikommen_spur
from robot_navigation import turn_area

Punkt = Tuple[float, float, float]          # x, y [m] in base_link, Richtung [Grad]

# Gepolsterte eigene Kontur (hinten, vorn, halbe Breite): footprint plus
# footprint_padding des Realprofils, eine Quelle mit Fahrtor und Umsehen.
KONTUR = turn_area.BODY
# Rand um die Kontur, in dem Laserpunkte eine Engstelle zeigen: Vorausschau
# des Reglers (0,10 m/s x 1,0 s) plus eine Zelle der lokalen Kostenkarte
# (0,05 m); beim Drehen 0,2 rad x 0,41 m + 0,05 = 0,13 m, der groessere gilt.
RAND_M = 0.15
# Ausreisser zaehlen nicht: mehr als so viele Punkte sind ein Befund (wie
# StopVorne.max_points und EIGEN_HOECHSTENS im Pruefwerkzeug).
PUNKTE_MEHR_ALS = 3
# Drehring: weiteste Ecke von StopVorne (0,50 m, turn_area.RING_M) plus eine
# Zelle der lokalen Kostenkarte. Frei heisst: Amadeus kann drehen, der Regler
# ausrichten, das Paket Wiederfinden sich umsehen.
DREHRING_M = turn_area.RING_M + 0.05
# Schrittweite der Vorschau des Haltebereichs (wie die Spurregel).
VORSCHAU_SCHRITT_M = freikommen_spur.SCHRITT_M

# Anlass (Entwurf 3.3, Herleitungen; Vertragstests rechnen nach):
# failure_tolerance des Reglers (1,5 s, nav2_params_real.yaml) minus die
# Befehlsfrist des Fahrtors (command_timeout_s 0,25 s): Eine Nullfolge, die
# den Regler aufgeben liess, ist mindestens so lang.
REGLER_HALT_S = 1.25
# Dienstfrist des Baums (default_server_timeout 2 s) plus 1 s (Zielannahme
# unter Last 0,59 s gemessen, aufgerundet): so frisch muss der letzte
# Reglerbefehl sein, sonst lief der Regler nicht (kein_weg).
ANFRAGE_FRIST_S = 3.0
# Befehlsfrist des Fahrtors: laenger haelt das Tor einen freigegebenen Befehl
# nie zurueck; laenger gesperrt heisst, eine Schutzbedingung fehlte.
GESPERRT_AB_S = 0.25
# Fenster des Fortschrittspruefers der Raumfahrt (movement_time_allowance
# 10 s, nav2_raumfahrt.yaml).
GESPERRT_FENSTER_S = 10.0
# Mass des Fortschrittspruefers (required_movement_radius 0,10 m,
# required_movement_angle 0,05 rad, nav2_params_real.yaml).
BEWEGT_M = 0.10
BEWEGT_RAD = 0.05

# Anlaesse und Untergruende (Schema freikommen.v1 im mission_manager)
ANLASS_REGLER = 'regler'
ANLASS_MONITOR = 'monitor'
ANLASS_KEINE_ENGSTELLE = 'keine_engstelle'
ANLASS_KEIN_LASERHINDERNIS = 'kein_laserhindernis'
UNTERGRUND_KEIN_WEG = 'kein_weg'
UNTERGRUND_TOR_VORHER = 'tor_gesperrt_vorher'
UNTERGRUND_KEIN_HALT = 'kein_halt'
UNTERGRUND_NICHTS_IM_RAND = 'nichts_im_rand'
UNTERGRUND_KEINE_ENGE_TUER = 'keine_enge_tuer'
UNTERGRUND_WUERDE_BELEGT = 'wuerde_belegt'
UNTERGRUENDE = (UNTERGRUND_KEIN_WEG, UNTERGRUND_TOR_VORHER, UNTERGRUND_KEIN_HALT,
                UNTERGRUND_NICHTS_IM_RAND, UNTERGRUND_WUERDE_BELEGT,
                UNTERGRUND_KEINE_ENGE_TUER)


def _endlich(*werte) -> bool:
    return all(
        not isinstance(wert, bool) and isinstance(wert, (int, float))
        and math.isfinite(wert) for wert in werte)


# ---------------------------------------------------------------------------
#  Laser
# ---------------------------------------------------------------------------

def laserpunkte(ranges: Sequence[float], angle_min: float,
                angle_increment: float, range_min: float, range_max: float,
                laser_lage) -> List[Punkt]:
    """Gueltige Strahlen als Punkte in base_link mit Richtung vom Laser aus.

    Wie die Scan-Quelle des Kollisionsmonitors und ``raumfahrt_pruefen.
    laserpunkte``: nur range_min <= r <= range_max (NaN und unendlich fallen
    weg), Punkt (r cos a, r sin a, 0) im Laserrahmen, mit der vollen Lage des
    Lasers (``turn_area.laser_transform``) nach base_link. Richtung des
    Strahls in der Ausrichtung von base_link, 0..360 Grad. Unlesbare Lage:
    ValueError (fail-closed).
    """
    (lx, ly, _lz), q = turn_area.laser_transform(laser_lage)
    r_min, r_max = float(range_min), float(range_max)
    start, schritt = float(angle_min), float(angle_increment)
    punkte = []
    for index, wert in enumerate(ranges):
        r = float(wert)
        if not (math.isfinite(r) and r_min <= r <= r_max):
            continue
        winkel = start + index * schritt
        ux, uy, _ = turn_area.rotate(q, (math.cos(winkel), math.sin(winkel), 0.0))
        punkte.append((lx + r * ux, ly + r * uy,
                       math.degrees(math.atan2(uy, ux)) % 360.0))
    return punkte


def punkte_im_haltebereich(punkte: Iterable[Punkt],
                           polygon: Sequence[Tuple[float, float]]) -> int:
    """Punkte, die der Kollisionsmonitor im Polygon zaehlen wuerde (ohne Mastsektor)."""
    return sum(1 for x, y, _ in punkte if turn_area.inside_polygon(x, y, polygon))


def abstand_zur_kontur(x: float, y: float,
                       kontur: Tuple[float, float, float] = KONTUR) -> float:
    """Abstand eines Punkts von der (achsparallelen) Kontur; 0 innen und am Rand."""
    hinten, vorn, halbe_breite = kontur
    dx = max(hinten - x, 0.0, x - vorn)
    dy = max(abs(y) - halbe_breite, 0.0)
    return math.hypot(dx, dy)


def _in_kontur(x, y, kontur) -> bool:
    hinten, vorn, halbe_breite = kontur
    return hinten <= x <= vorn and abs(y) <= halbe_breite


def punkte_im_rand(punkte: Iterable[Punkt],
                   kontur: Tuple[float, float, float] = KONTUR,
                   rand_m: float = RAND_M,
                   mast_grad: Sequence[float] = turn_area.MAST_SECTOR_DEG) -> int:
    """Punkte ausserhalb der Kontur, hoechstens ``rand_m`` von ihr, nicht im Mast."""
    return sum(
        1 for x, y, richtung in punkte
        if not _in_kontur(x, y, kontur)
        and abstand_zur_kontur(x, y, kontur) <= rand_m
        and not turn_area.in_mast_sector(richtung, mast_grad))


def punkte_im_drehring(punkte: Iterable[Punkt],
                       kontur: Tuple[float, float, float] = KONTUR,
                       ring_m: float = DREHRING_M,
                       mast_grad: Sequence[float] = turn_area.MAST_SECTOR_DEG) -> int:
    """Punkte bis ``ring_m`` um base_link, ausserhalb der Kontur und des Masts.

    Wie ``turn_area.near_points`` (zweite Zahl) mit groesserem Ring.
    """
    return sum(
        1 for x, y, richtung in punkte
        if not _in_kontur(x, y, kontur)
        and math.hypot(x, y) <= ring_m
        and not turn_area.in_mast_sector(richtung, mast_grad))


def haltebereich_vorschau_m(punkte: Sequence[Punkt],
                            polygon: Sequence[Tuple[float, float]],
                            mehr_als: int, hoechstens_m: float,
                            schritt_m: float = VORSCHAU_SCHRITT_M) -> float:
    """Wie weit Amadeus zurueckfahren kann, bevor StopVorne belegt waere.

    Faehrt Amadeus s Meter gerade zurueck, liegt ein fester Punkt um s weiter
    vorn (x + s). Je Schritt wird gezaehlt, ob StopVorne dann mehr als
    ``mehr_als`` Punkte haette (ein Pfosten an der Flanke laeuft bei der
    Rueckfahrt durch den Haltebereich). Ergebnis: groesste Strecke (Vielfaches
    von ``schritt_m``, hoechstens ``hoechstens_m``), bis zu der jeder Schritt
    frei bleibt; 0, wenn der Haltebereich schon jetzt belegt ist.
    """
    if not (_endlich(hoechstens_m, schritt_m) and schritt_m > 0.0):
        raise ValueError('hoechstens_m und schritt_m muessen endlich sein, Schritt > 0')
    punkte = list(punkte)
    if punkte_im_haltebereich(punkte, polygon) > mehr_als:
        return 0.0
    # Nur Punkte, die in Reichweite kommen koennen, werden verschoben.
    xs = [p[0] for p in polygon]
    ys = [p[1] for p in polygon]
    nah = [(x, y) for x, y, _ in punkte
           if min(ys) <= y <= max(ys) and min(xs) - hoechstens_m - schritt_m <= x <= max(xs)]
    bester = 0.0
    schritt = 1
    while schritt * schritt_m <= hoechstens_m + 1e-9:
        s = schritt * schritt_m
        if sum(1 for x, y in nah if turn_area.inside_polygon(x + s, y, polygon)) > mehr_als:
            break
        bester = s
        schritt += 1
    return bester


# Saum um StopVorne in der Vorschau entlang des Wegs (Befund der Reihe FG,
# 15.12.2026): Die Vorschau zaehlte nur Punkte im Polygon. Beim Zurueckdrehen
# kam eine Wand bis auf 1-2 cm an StopVorne heran, ohne hineinzureichen; das
# Rauschen des Lasers legte dann mehr als drei Punkte hinein, und das Fahrtor
# beendete die Rueckfahrt nach 8 cm (haltebereich_belegt). Mit dem Saum zaehlt
# auch ein Punkt, der unterwegs naeher als HALTEBEREICH_SAUM_M an StopVorne
# herankommt, als er beim Start war. Zwei Zentimeter: zweimal die Streuung des
# Lasers in der Simulation (laser_rauschen_m 0,01; am Roboter nicht gemessen),
# die Abweichung vom Weg (Achse und Gehaeuse in FG hoechstens 3 mm) liegt
# darin. Ein Punkt, der schon beim Start im Saum liegt und sich beim
# Zuruecksetzen entfernt (das Hindernis vor dem Bug), zaehlt nicht.
HALTEBEREICH_SAUM_M = 0.02
# So viel naeher als beim Start muss ein Punkt im Saum sein, damit er zaehlt
# (Rundung bei Lagen, in denen Amadeus kaum gefahren ist).
SAUM_NAEHER_M = 0.001


def abstand_zum_polygon(x: float, y: float,
                        polygon: Sequence[Tuple[float, float]]) -> float:
    """0 im Polygon (wie turn_area.inside_polygon), sonst kuerzester Abstand
    zu einer Kante."""
    if turn_area.inside_polygon(x, y, polygon):
        return 0.0
    bester = math.inf
    ecken = list(polygon)
    for (ax, ay), (bx, by) in zip(ecken, ecken[1:] + ecken[:1]):
        dx, dy = bx - ax, by - ay
        laenge2 = dx * dx + dy * dy
        t = 0.0 if laenge2 <= 0.0 else max(
            0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / laenge2))
        bester = min(bester, math.hypot(x - (ax + t * dx), y - (ay + t * dy)))
    return bester


def haltebereich_vorschau_weg(punkte: Sequence[Punkt], weg, s_jetzt: float,
                              q: Sequence[float],
                              polygon: Sequence[Tuple[float, float]],
                              mehr_als: int, schritt_m: float = 0.01,
                              saum_m: float = 0.0) -> float:
    """Wie weit Amadeus dem eingefrorenen Weg rueckwaerts folgen kann, bevor
    StopVorne belegt waere (gebogenes Freikommen, Commit G4).

    ``punkte``: Laserpunkte in base_link der jetzigen Lage ``q`` (Rahmen des
    Wegs, eingefrorener Weg des Fahrtors). Je Lage des Wegs vom Stand ``s_jetzt``
    rueckwaerts im Abstand ``schritt_m`` (Gehaeuseweg) werden die Punkte in
    diese Lage umgerechnet und im Polygon gezaehlt; beim Zurueckdrehen
    schwenkt der Haltebereich seitlich und kann einen Pfosten fassen. Mit
    ``saum_m`` zaehlt auch ein Punkt ausserhalb, der hoechstens ``saum_m``
    vom Polygon entfernt und dabei mindestens SAUM_NAEHER_M naeher ist als in
    der jetzigen Lage (er kommt beim Zuruecksetzen heran; ein Punkt, der sich
    entfernt, zaehlt nicht).
    Ergebnis: groesster Gehaeuseweg (Vielfaches von ``schritt_m`` oder
    ``s_jetzt``, wenn auch der Anfang des Wegs frei ist), bis zu dem jede Lage
    hoechstens ``mehr_als`` Punkte hat; 0, wenn der Haltebereich schon jetzt
    belegt ist.
    """
    if not (_endlich(s_jetzt, schritt_m, saum_m) and schritt_m > 0.0 and s_jetzt >= 0.0
            and saum_m >= 0.0):
        raise ValueError('s_jetzt, schritt_m und saum_m muessen endlich sein, '
                         'Schritt > 0, Saum >= 0')
    punkte = list(punkte)
    if punkte_im_haltebereich(punkte, polygon) > mehr_als:
        return 0.0
    x0, y0, g0 = (float(v) for v in q)
    c0, s0 = math.cos(g0), math.sin(g0)
    reichweite = max(math.hypot(px, py) for px, py in polygon) + s_jetzt + saum_m
    xs = [p[0] for p in polygon]
    ys = [p[1] for p in polygon]
    kasten = (min(xs) - saum_m, max(xs) + saum_m, min(ys) - saum_m, max(ys) + saum_m)
    welt = []
    for p in punkte:
        px, py = p[0], p[1]
        if math.hypot(px, py) <= reichweite:
            # Abstand in der jetzigen Lage (nur mit Saum gebraucht)
            d0 = abstand_zum_polygon(px, py, polygon) if saum_m > 0.0 else math.inf
            welt.append((x0 + c0 * px - s0 * py, y0 + s0 * px + c0 * py, d0))
    bester = 0.0
    schritt = 1
    while True:
        # Schritte von schritt_m, der letzte bis genau zum Anfang des Wegs
        s = max(0.0, s_jetzt - schritt * schritt_m)
        xk, yk, gk = weg.lage_bei(s)
        ck, sk = math.cos(gk), math.sin(gk)
        zahl = 0
        for wx, wy, d0 in welt:
            dx, dy = wx - xk, wy - yk
            bx, by = ck * dx + sk * dy, -sk * dx + ck * dy
            if turn_area.inside_polygon(bx, by, polygon):
                zahl += 1
            elif (saum_m > 0.0 and kasten[0] <= bx <= kasten[1]
                  and kasten[2] <= by <= kasten[3]):
                d = abstand_zum_polygon(bx, by, polygon)
                if d <= saum_m and d < d0 - SAUM_NAEHER_M:
                    zahl += 1
        if zahl > mehr_als:
            break
        bester = s_jetzt - s
        if s <= 0.0:
            break
        schritt += 1
    return bester


# ---------------------------------------------------------------------------
#  Befehle und Anlass
# ---------------------------------------------------------------------------

def _null(v, w) -> bool:
    """Nullbefehl; nicht Endliches gilt als Fahrt (kein falscher Anlass)."""
    return _endlich(v, w) and abs(v) <= 1e-9 and abs(w) <= 1e-9


class Befehlsverlauf:
    """Liest mit, was Regler und Fahrtor zuletzt befahlen (nur lesend).

    ``regler`` je Nachricht auf /cmd_vel_nav_raw, ``tor`` je Nachricht auf
    /cmd_vel_nav. ``neue_fahrt`` loescht alles: Eine Nullfolge der vorigen
    Fahrt kann kein Anlass sein.
    """

    def __init__(self, tor_frist_s: float = GESPERRT_AB_S, laenge: int = 4000):
        if not (_endlich(tor_frist_s) and tor_frist_s > 0.0):
            raise ValueError('tor_frist_s muss endlich und > 0 sein')
        self._tor_frist = float(tor_frist_s)
        self._gesperrt = deque(maxlen=laenge)
        self.neue_fahrt()

    def neue_fahrt(self) -> None:
        self._regler_zeit: Optional[float] = None
        self._regler_fahrt = False
        self._null_seit: Optional[float] = None
        self._null_letzt: Optional[float] = None
        self._tor_zeit: Optional[float] = None
        self._gesperrt.clear()

    def regler(self, v, w, zeit: float) -> None:
        if not _endlich(zeit):
            return
        if _null(v, w):
            if self._null_seit is None:
                self._null_seit = zeit
            self._null_letzt = zeit
            self._regler_fahrt = False
        else:
            self._null_seit = self._null_letzt = None
            self._regler_fahrt = True
        self._regler_zeit = zeit

    def tor(self, v, w, zeit: float) -> None:
        """Regler befahl frisch Fahrt, das Tor gab null: diese Zeit war gesperrt."""
        if not _endlich(zeit):
            return
        if (self._tor_zeit is not None and self._regler_zeit is not None
                and self._regler_fahrt
                and 0.0 <= zeit - self._regler_zeit <= self._tor_frist
                and _null(v, w)):
            dauer = min(zeit - self._tor_zeit, self._tor_frist)
            if dauer > 0.0:
                self._gesperrt.append((zeit, dauer))
        self._tor_zeit = zeit

    def null_s(self, jetzt: float) -> float:
        """Dauer der Nullfolge am Ende des Reglerstroms (0: zuletzt Fahrt)."""
        if self._null_seit is None or self._null_letzt is None:
            return 0.0
        return max(0.0, self._null_letzt - self._null_seit)

    def alter_s(self, jetzt: float) -> float:
        """Alter des letzten Reglerbefehls (unendlich: keiner in dieser Fahrt)."""
        if self._regler_zeit is None:
            return math.inf
        return max(0.0, jetzt - self._regler_zeit)

    @property
    def zuletzt_fahrt(self) -> bool:
        """Der letzte Reglerbefehl war ungleich null."""
        return self._regler_fahrt

    def gesperrt_s(self, jetzt: float, fenster_s: float = GESPERRT_FENSTER_S) -> float:
        """Zeit in den letzten ``fenster_s``, in der das Tor Fahrt zurueckhielt."""
        return sum(dauer for zeit, dauer in self._gesperrt
                   if jetzt - fenster_s <= zeit <= jetzt)


def anlass(null_s: float, alter_s: float, gesperrt_s: float, bewegt: bool,
           zuletzt_fahrt: bool, regler_halt_s: float = REGLER_HALT_S,
           anfrage_frist_s: float = ANFRAGE_FRIST_S,
           gesperrt_ab_s: float = GESPERRT_AB_S) -> Tuple[str, str]:
    """Warum die Fahrt stand: (Anlass, Untergrund).

    - ``('regler', '')``: Der Regler hat im Stand selbst null befohlen
      (Nullfolge mindestens ``regler_halt_s``, frisch); nur das ist ein
      Halt an einer Engstelle („collision ahead“).
    - ``('keine_engstelle', 'kein_weg')``: seit ``anfrage_frist_s`` kein
      Reglerbefehl (der Regler lief nicht, etwa kein Weg).
    - ``('keine_engstelle', 'tor_gesperrt_vorher')``: Das Fahrtor hielt
      laenger als ``gesperrt_ab_s`` Fahrt zurueck (eine Schutzbedingung fehlte).
    - ``('kein_laserhindernis', '')``: Der Regler befahl bis zuletzt Fahrt,
      das Tor liess sie durch, Amadeus bewegte sich nicht (geschoben ohne
      Fortschritt; moeglicherweise etwas Niedriges).
    - ``('keine_engstelle', 'kein_halt')``: sonst.
    """
    if not _endlich(null_s, gesperrt_s) or (
            isinstance(alter_s, bool) or not isinstance(alter_s, (int, float))
            or math.isnan(alter_s)):
        return ANLASS_KEINE_ENGSTELLE, UNTERGRUND_KEIN_HALT
    if alter_s > anfrage_frist_s:
        return ANLASS_KEINE_ENGSTELLE, UNTERGRUND_KEIN_WEG
    if null_s >= regler_halt_s and not zuletzt_fahrt:
        return ANLASS_REGLER, ''
    if gesperrt_s > gesperrt_ab_s:
        return ANLASS_KEINE_ENGSTELLE, UNTERGRUND_TOR_VORHER
    if zuletzt_fahrt and not bewegt:
        return ANLASS_KEIN_LASERHINDERNIS, ''
    return ANLASS_KEINE_ENGSTELLE, UNTERGRUND_KEIN_HALT


# ---------------------------------------------------------------------------
#  Kollisionsmonitor haelt, Nav2 will fahren (Paket Annaeherung)
# ---------------------------------------------------------------------------

# Der Monitor bremst den Befehl auf t / 2 s, wenn die Kontur nach t Sekunden
# ein Hindernis erreichte (kollisionsmonitor_annaeherung.yaml). Laesst er
# hoechstens diesen Anteil durch, laege der Kontakt weniger als 0,8 s voraus.
MONITOR_ANTEIL = 0.4
# So lange wird zurueckgeschaut. Kuerzer hiesse auch ein Zoegern in der Tuer
# (Rauschen des Lasers an der Laibung) Klemme; laenger kroeche Amadeus noch
# naeher heran: Mit 0,05 m/s kommt er in 2 s von 4 cm auf 1,5 cm an die
# gepolsterte Kontur.
MONITOR_FENSTER_S = 2.0
# Der Knoten freikommen schaut kuerzer zurueck als der Tuerweg-Planer, der die
# Klemme meldet: Er wird erst danach gefragt und muss den Halt dann schon
# kennen (in der Simulation kam er mit demselben Fenster einmal zu spaet).
MONITOR_FENSTER_KNOTEN_S = 1.5
# In so viel des Fensters muss der Monitor halten (einzelne Scans lassen einen
# Befehl durch), und so wenig darf Amadeus dabei vorangekommen sein.
MONITOR_HAELT_ANTEIL = 0.8
MONITOR_WEG_M = 0.025
MONITOR_WINKEL_RAD = 0.10
# Kleiner zaehlt ein Befehl nicht als Fahrt (Auslauf des Glaetters).
MONITOR_BEFEHL_MPS = 0.005
MONITOR_BEFEHL_RADPS = 0.02
# Ein- und Ausgang des Monitors kommen mit 20 Hz. Nach 2 s Stillstand schweigt
# er (stop_pub_timeout); kein Ausgang heisst also: nichts durchgelassen.
MONITOR_ALTER_S = 0.25


class MonitorHalt:
    """Haelt der Kollisionsmonitor Nav2 an? (nur lesend)

    ``eingang`` je Befehl vor dem Monitor (/cmd_vel_smoothed), ``ausgang`` je
    Befehl dahinter (/cmd_vel), ``lage`` je Odometrie. ``haelt`` sagt, ob im
    Fenster bis jetzt Fahrt befohlen war, der Monitor fast alles zurueckhielt
    und Amadeus nicht vorankam; ``zuletzt_s``, wie lange das her ist.
    Rueckwaertsbefehle (das Freikommen selbst) zaehlen nicht als Fahrt.
    """

    def __init__(self, fenster_s: float = MONITOR_FENSTER_S):
        if not (_endlich(fenster_s) and fenster_s > 0.0):
            raise ValueError('fenster_s muss endlich und > 0 sein')
        self.fenster_s = float(fenster_s)
        self.neue_fahrt()

    def neue_fahrt(self) -> None:
        self._ein = None                    # (Zeit, v, w), noch nicht gewertet
        self._aus = None
        self._proben = deque()              # (Zeit, gehalten)
        self._lagen = deque()               # (Zeit, x, y, Gier)
        self._zuletzt: Optional[float] = None

    def eingang(self, v, w, zeit: float) -> None:
        if not _endlich(zeit, v, w):
            return
        if self._ein is not None:
            # der vorige Befehl ist jetzt durch den Monitor gelaufen
            self._proben.append((self._ein[0], self._gehalten()))
        self._ein = (zeit, v, w)
        while self._proben and zeit - self._proben[0][0] > self.fenster_s:
            self._proben.popleft()
        if self.haelt(zeit):
            self._zuletzt = zeit

    def ausgang(self, v, w, zeit: float) -> None:
        if _endlich(zeit, v, w):
            self._aus = (zeit, v, w)

    def lage(self, x, y, gier, zeit: float) -> None:
        if not _endlich(zeit, x, y, gier):
            self._lagen.clear()
            return
        self._lagen.append((zeit, x, y, gier))
        while self._lagen and zeit - self._lagen[0][0] > self.fenster_s:
            self._lagen.popleft()

    def _gehalten(self) -> bool:
        zeit, v, w = self._ein
        faehrt = v >= MONITOR_BEFEHL_MPS
        dreht = abs(w) >= MONITOR_BEFEHL_RADPS and v > -MONITOR_BEFEHL_MPS
        if not (faehrt or dreht):
            return False
        if self._aus is None or self._aus[0] < zeit - MONITOR_ALTER_S:
            return True
        anteile = ([abs(self._aus[1]) / v] if faehrt else []) + (
            [abs(self._aus[2]) / abs(w)] if dreht else [])
        return max(anteile) <= MONITOR_ANTEIL

    def haelt(self, jetzt: float) -> bool:
        """Haelt der Monitor Nav2 seit dem ganzen Fenster an?"""
        spiel = 0.15 * self.fenster_s
        for reihe in (self._proben, self._lagen):
            # beide Reihen decken das Fenster bis jetzt ab
            if (not reihe or jetzt - reihe[-1][0] > MONITOR_ALTER_S
                    or jetzt - reihe[0][0] < self.fenster_s - spiel):
                return False
        if (sum(1 for _t, gehalten in self._proben if gehalten)
                < MONITOR_HAELT_ANTEIL * len(self._proben)):
            return False
        _t, x, y, gier = self._lagen[-1]
        return all(math.hypot(px - x, py - y) <= MONITOR_WEG_M
                   and abs(math.atan2(math.sin(pg - gier), math.cos(pg - gier)))
                   <= MONITOR_WINKEL_RAD
                   for _z, px, py, pg in self._lagen)

    def zuletzt_s(self, jetzt: float) -> float:
        """So lange ist der letzte Halt her (unendlich: keiner in dieser Fahrt)."""
        return math.inf if self._zuletzt is None else max(0.0, jetzt - self._zuletzt)


# ---------------------------------------------------------------------------
#  Zaehler je Stelle und je Fahrt
# ---------------------------------------------------------------------------

class Stellen:
    """Zaehler der Rueckfahrten je Stelle und je Fahrt (Entscheidung 4.3).

    Eine Stelle ist die Lage des Halts; erst ``stelle_m`` (gepolsterte
    Konturlaenge) davon entfernt gilt sie als passiert. Eine Rueckfahrt
    (hoechstens 0,40 m) setzt den Zaehler der Stelle nie zurueck. Die
    ``je_stelle``-te Rueckfahrt einer Stelle und die ``je_fahrt``-te einer
    Fahrt sind die letzten: Danach endet die Fahrt, Amadeus steht frei.
    """

    def __init__(self, je_stelle: int, je_fahrt: int, stelle_m: float):
        for name, wert in (('je_stelle', je_stelle), ('je_fahrt', je_fahrt)):
            if isinstance(wert, bool) or not isinstance(wert, int) or wert < 1:
                raise ValueError(f'{name} muss eine ganze Zahl >= 1 sein')
        if not (_endlich(stelle_m) and stelle_m > 0.0):
            raise ValueError('stelle_m muss endlich und > 0 sein')
        self.max_stelle, self.max_fahrt = je_stelle, je_fahrt
        self.stelle_m = float(stelle_m)
        self.neue_fahrt()

    def neue_fahrt(self) -> None:
        self._stelle: Optional[Tuple[float, float]] = None
        self.je_stelle = 0
        self.je_fahrt = 0

    def halt(self, x: float, y: float) -> None:
        """Halt an (x, y): neue Stelle, wenn keine gilt oder die alte passiert ist."""
        if not _endlich(x, y):
            return
        if self._stelle is None or math.hypot(
                x - self._stelle[0], y - self._stelle[1]) >= self.stelle_m:
            self._stelle = (float(x), float(y))
            self.je_stelle = 0

    def fortschritt(self, x: float, y: float) -> None:
        """Lage waehrend der Fahrt: weit genug von der Stelle, ist sie passiert."""
        if self._stelle is None or not _endlich(x, y):
            return
        if math.hypot(x - self._stelle[0], y - self._stelle[1]) >= self.stelle_m:
            self._stelle = None
            self.je_stelle = 0

    def rueckfahrt(self) -> None:
        """Das Fahrtor hat eine Rueckfahrt an dieser Stelle freigegeben."""
        self.je_stelle += 1
        self.je_fahrt += 1

    def _fahrt(self, rueckfahrten_tor) -> int:
        tor = (rueckfahrten_tor if not isinstance(rueckfahrten_tor, bool)
               and isinstance(rueckfahrten_tor, int) and rueckfahrten_tor >= 0 else 0)
        return max(self.je_fahrt, tor)

    def rueckfahrt_erlaubt(self, rueckfahrten_tor: int = 0) -> bool:
        """Eine weitere Rueckfahrt an dieser Stelle und in dieser Fahrt."""
        return (self.je_stelle < self.max_stelle
                and self._fahrt(rueckfahrten_tor) < self.max_fahrt)

    def ist_letzte(self, rueckfahrten_tor: int = 0) -> bool:
        """Nach der eben gefahrenen Rueckfahrt ist keine weitere erlaubt."""
        return not self.rueckfahrt_erlaubt(rueckfahrten_tor)

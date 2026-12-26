"""ROS-frei: Anlauf und Gleichlauf der Raeder beim geraden Freikommen.

KONZEPT 10.19 (Befund am gebauten geraden Freikommen) und 10.20 (b). Teil
des Schutzbereichs Fahrtor: Das Fahrtor (``cmd_vel_mission_gate.py``) legt
je Rueckfahrt einen ``Gleichlauf`` an, gibt ihm jeden durchgelassenen
Befehl (``befehl``) und jede gemessene Raddrehung (``rad``) und beendet die
Rueckfahrt mit dem Grund, den er liefert. Der Knoten ``freikommen`` liest
von hier nur sein Tempo im Anlauf und die Rampe (``knoten_tempo_mps``).

Befund: Laeuft beim Zuruecksetzen ein Rad verzoegert an (am Roboter
gemessen: Richtungswechsel am Rad meist 0,15 s, einmal 1,05 s, in K-6h und
K-6j bis 1,25 bis 3 s), schwenkt Amadeus um das stehende Rad. Mit sofort
0,049 m/s kam in einer Modellrechnung eine Ecke 17 bis 57 mm aus der eben
ueberstrichenen Flaeche und bis 0,067 m/s schnell. Bestaetigte Grenze: kein
Punkt des Gehaeuses schneller als 0,05 m/s; Rand 2 cm.

Regel (je Rueckfahrt):

1. **Anlauf:** Das Tor laesst hoechstens ``ANLAUF_MAX_MPS`` Gehaeusetempo
   durch (schnellste Ecke aus den Sollwerten beider Raeder), bis beide Raeder
   bestaetigt sind. Ein schnellerer Befehl im Anlauf beendet die Rueckfahrt
   (``anlauf``), ebenso ein Anlauf laenger als ``ANLAUF_FRIST_S``.
2. **Ein Rad folgt**, wenn es in die Richtung seines Sollwerts dreht und
   mindestens ``FOLGT_UNTEN`` x den kleinsten und hoechstens ``FOLGT_OBEN``
   x den groessten Sollwert der letzten ``SOLL_VERZUG_S`` plus
   ``FOLGT_ZUSCHLAG_MPS`` erreicht. Der Zuschlag gilt nur nach oben
   (Rundung der Encoder bei kleinem Sollwert); nach unten keiner, damit ein
   kaum anlaufendes Rad nicht als folgend gilt.
3. **Bestaetigung je Rad:** Ein Rad ist bestaetigt, wenn es
   ``BESTAETIGUNG_S`` ohne Unterbrechung folgt. Ein noch nicht bestaetigtes
   Rad, das nicht folgt, darf hoechstens ``UNBESTAETIGT_MAX_MPS`` laufen
   (es steht noch oder laeuft eben an); schneller (falsche Richtung oder
   weit zu schnell): ``anlauf``.
4. **Gleichlauf:** beide Raeder bestaetigt. Folgt danach ein bestaetigtes
   Rad laenger als ``GLEICHLAUF_FRIST_S`` nicht: ``gleichlauf``.
5. **Tempo:** Liegt das gemessene Gehaeusetempo (schnellste Ecke der Kontur
   aus beiden Radgeschwindigkeiten) laenger als ``TEMPO_FRIST_S`` ueber
   ``TEMPO_MAX_MPS``: ``tempo`` (immer, auch im Anlauf; mit einem Sollwert
   ungleich null enden ``anlauf`` und ``gleichlauf`` dort nie spaeter, allein
   entscheidet es im Auslauf und vor dem ersten Befehl).
6. **Richtungswechsel** eines Rads (Vorzeichen seines Sollwerts kehrt um)
   startet einen neuen Anlauf: beide Raeder wieder unbestaetigt.

Beim geraden Zuruecksetzen haben beide Raeder denselben Sollwert (den
Befehl des Tors); die Regel ist fuer zwei Sollwerte geschrieben.

Alle Werte sind benannte, VORLAEUFIGE Konstanten: endgueltig erst aus der
Antriebsprobe rueckwaerts (``tools/kartierung/freikommen_probe.py``, FK-P und
FK-L). Ein Ende ist endgueltig (der erste Grund bleibt).
"""

from dataclasses import dataclass
import math
from typing import Optional, Sequence, Tuple

from robot_navigation import freikommen_spur

# Spurweite der Raeder (wheel_separation_m in base_hardware_params.yaml und
# encoder_shadow.yaml; ein Vertragstest liest beide Dateien). Aus ihr rechnet
# das Tor die Radgeschwindigkeiten aus /fusion/hwt601/wheel_odom_raw zurueck.
SPURWEITE_M = 0.3845
# Kontur des Gehaeuses in base_link (footprint der lokalen Kostenkarte,
# nav2_params_real.yaml, ohne Polster; dieselben Masse wie freikommen_spur).
KONTUR = (
    (-freikommen_spur.HECK_M, freikommen_spur.HALBE_BREITE_M),
    (-freikommen_spur.HECK_M, -freikommen_spur.HALBE_BREITE_M),
    (freikommen_spur.BUG_M, freikommen_spur.HALBE_BREITE_M),
    (freikommen_spur.BUG_M, -freikommen_spur.HALBE_BREITE_M),
)

# --- Anlauf (VORLAEUFIG) ----------------------------------------------------
# Gehaeusetempo, das das Tor im Anlauf hoechstens durchlaesst. Steht ein Rad
# 2,4 s, waehrend das andere mit dem Anlaufbefehl des Knotens laeuft
# (0,008 m/s, gerundet 0,0078), schwenkt die Bugecke um etwa 14 mm aus der
# eben ueberstrichenen Flaeche (Nachstellung im Test des Fahrtors); mit
# 0,010 m/s waeren es 18 mm, dann beendet die Eckenpruefung des Tors (15 mm).
ANLAUF_MAX_MPS = 0.010
# So lange darf der Anlauf hoechstens dauern: laengster gemessene Verzug am
# Rad (K-6h/K-6j bis 3 s); gleich der Obergrenze ohne Fortschritt des Tors
# (FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S).
ANLAUF_FRIST_S = 3.0
# Ein Rad folgt 0,2 s ohne Unterbrechung: bestaetigt (vier Takte der
# Radsensoren mit 20 Hz).
BESTAETIGUNG_S = 0.2
# Folgen: Faktoren auf den Sollwert und Zuschlag nach oben (eine Stufe der
# Encoder je 50 ms sind 0,78 mm/s; Rundung auf ganze Motor-U/min 0,65 mm/s).
FOLGT_UNTEN = 0.5
FOLGT_OBEN = 1.5
FOLGT_ZUSCHLAG_MPS = 0.003
# Der Sollwert eines Rads ist ein Band: kleinster und groesster Befehl der
# letzten 0,3 s (zweimal der in K-6j gemessene Verzug der Raeder 0,15 s).
SOLL_VERZUG_S = 0.3
# Ein noch nicht bestaetigtes Rad, das nicht folgt, darf hoechstens so
# schnell laufen (es steht oder laeuft eben an; Anlaufbefehl 0,008 m/s).
UNBESTAETIGT_MAX_MPS = 0.006
# Ein bestaetigtes Rad folgt laenger nicht: Ende gleichlauf.
GLEICHLAUF_FRIST_S = 0.1
# --- Tempo (bestaetigte Grenze, KONZEPT 10.15) --------------------------------
TEMPO_MAX_MPS = 0.050
TEMPO_FRIST_S = 0.1

# --- Hoechsttempo der Rueckfahrt (Gegenpruefung F0, Befund 2) ----------------
# Steht ein Rad (haengt, rutscht durch), dreht Amadeus um dessen Aufstandspunkt
# (0, +-Spurweite/2 in base_link). Die schnellste Ecke laeuft dann so viel
# schneller als das laufende Rad: Abstand vom stehenden Rad bis zur
# gegenueberliegenden Bugecke (0,524 m) / Spurweite = 1,362. Das Tor kann das
# nur beenden; verhindern laesst es sich nur mit dem Tempo.
HEBEL_STEHENDES_RAD = max(
    math.hypot(x, y - seite * SPURWEITE_M / 2.0)
    for x, y in KONTUR for seite in (1, -1)) / SPURWEITE_M
# Damit bleibt auch mit einem stehenden Rad jede Ecke bei TEMPO_MAX_MPS oder
# darunter: hoechstens 0,0367 m/s. 0,036 ergibt 55 Motor-U/min = 0,0359 m/s
# (Ecke dann 0,0490 m/s). Vorher 0,049: mit stehendem Rad Ecke 0,0668 m/s.
# Das Fahrtor laesst hoechstens dieses Tempo durch, der Knoten befiehlt es
# nach dem Gleichlauf; ein Test haelt Tor und Knoten gleich.
FAHRT_MAX_MPS = 0.036

# --- Eckenabstand (Gegenpruefung F0, Befund 1) -------------------------------
# Anhalteweg eines Rads ab der Pruefung, VORLAEUFIG wie Entwurf 2.2 und das
# gebogene Paket (T_LAT_S, T_BREMS_S, A_V; ein Test haelt sie gleich), bis die
# Antriebsprobe ihn misst: Latenz bis zum Antrieb 0,13 s, eine Periode der
# Odometrie (30 Hz; das Tor prueft die Ecke je /odom) und ein Takt des Tors
# (20 Hz) mit vollem Tempo, dazu die halbe Bremszeit des Antriebs (100 ms in
# der Raumfahrt) und die kleinste Rampe des Glaetters bis null (0,12 m/s^2,
# unguenstig).
ANHALTE_LATENZ_S = 0.13 + 1.0 / 30.0 + 0.05
ANHALTE_BREMS_S = 0.10
ANHALTE_RAMPE_MPS2 = 0.12
# Dreht Amadeus um ein stehendes Rad, wandert eine Bugecke seitlich zu ihrer
# Spur BUG_M / Spurweite so weit, wie das laufende Rad faehrt (0,806).
QUER_HEBEL_BUG = freikommen_spur.BUG_M / SPURWEITE_M


# --- Knoten freikommen (F0c): Anlauf und Rampe ------------------------------
# Unter ANLAUF_MAX_MPS mit Abstand fuer Rundung (0,008 m/s ergibt 12 Motor-U/min
# = 0,0078 m/s).
KNOTEN_ANLAUF_MPS = 0.008
# Nach dem Gleichlauf: Rampe bis zum Ziel (0,036 m/s in etwa 0,7 s), flacher als
# die Rampe des Glaetters (max_accel 0,12 m/s^2, nav2_params_real.yaml): So
# kommt die Rampe vom Knoten, und das Tor sieht sie als Sollwert.
KNOTEN_RAMPE_MPS2 = 0.04

GRUND_ANLAUF = 'anlauf'
GRUND_GLEICHLAUF = 'gleichlauf'
GRUND_TEMPO = 'tempo'
GRUENDE = (GRUND_ANLAUF, GRUND_GLEICHLAUF, GRUND_TEMPO)

_NULL_MPS = 1e-9
_ZEIT_SPIEL_S = 1e-9


def _zahl(wert, name):
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        raise ValueError(f'{name} muss eine Zahl sein')
    wert = float(wert)
    if not math.isfinite(wert):
        raise ValueError(f'{name} muss endlich sein')
    return wert


def _vorzeichen(wert):
    if wert > _NULL_MPS:
        return 1
    if wert < -_NULL_MPS:
        return -1
    return 0


def anhalteweg_m(tempo_mps: float) -> float:
    """Weg eines Rads von der Pruefung bis zum Stand [m] (Modell oben)."""
    v = abs(_zahl(tempo_mps, 'tempo_mps'))
    return (v * (ANHALTE_LATENZ_S + 0.5 * ANHALTE_BREMS_S)
            + v * v / (2.0 * ANHALTE_RAMPE_MPS2))


# Eckenpruefung im Fahrtor: Sie endet so frueh, dass das Gehaeuse auch nach
# dem Anhalten hoechstens RAND_M ausserhalb der eben ueberstrichenen Flaeche
# liegt, auch wenn ein Rad durchrutscht und die Radsensoren Gleichlauf melden
# (dann greift nur sie): RAND_M minus Querweg der Bugecke im Anhalteweg aus
# FAHRT_MAX_MPS (20 - 12,0 = 8,0 mm). Vorher 15 mm: In der Nachstellung mit
# Bremskette kam das Gehaeuse damit bei 0,049 m/s 23 bis 27 mm hinaus.
ECKE_MAX_M = (freikommen_spur.RAND_M
              - QUER_HEBEL_BUG * anhalteweg_m(FAHRT_MAX_MPS))


# --- Arten der geraden Rueckfahrt (KONZEPT 10.44) ------------------------------
@dataclass(frozen=True)
class Rueckfahrtart:
    """Grenzen einer geraden Rueckfahrt, dieselben fuer Fahrtor und Knoten.

    ``flaeche``: Flaechenregel statt Kette (freikommen_spur). ``tempo_mps``: so
    schnell hoechstens. ``ecke_m``: weicht eine Ecke so weit ab, endet die
    Rueckfahrt. ``rand_m``: so weit darf die geplante Heckkante neben der eben
    ueberstrichenen Flaeche liegen (nur Flaechenregel). ``min_m``/``max_m``:
    zulaessiger Weg. ``anhalteweg_m``: das Ziel liegt zwei davon vor dem
    zulaessigen Weg. ``gelungen_ab_m``: ein Ende ohne Fortschritt gilt ab hier
    als gelungene Rueckfahrt."""

    name: str
    flaeche: bool
    tempo_mps: float
    ecke_m: float
    rand_m: float
    min_m: float
    max_m: float
    anhalteweg_m: float
    gelungen_ab_m: float

    def rueckweg(self, spur, x, y, gier, jetzt):
        """(zulaessig_m, Grund, Lagen) fuer eine Rueckfahrt aus dieser Lage."""
        if self.flaeche:
            return spur.rueckweg_flaeche_m(x, y, gier, jetzt, rand_m=self.rand_m,
                                           min_m=self.min_m, max_m=self.max_m)
        return spur.rueckweg_m(x, y, gier, jetzt, ecke_max_m=self.ecke_m)


# Wie seit der Gegenpruefung F0 (Haltebereich StopVorne, Kettenregel)
ART_SPUR = Rueckfahrtart(
    name='spur', flaeche=False, tempo_mps=FAHRT_MAX_MPS, ecke_m=ECKE_MAX_M,
    rand_m=freikommen_spur.RAND_M, min_m=freikommen_spur.ZUL_MIN_M,
    max_m=freikommen_spur.RUECK_MAX_M, anhalteweg_m=freikommen_spur.ANHALTEWEG_M,
    gelungen_ab_m=freikommen_spur.RUECK_MIN_M)

# Paket Annaeherung: Klemme an einer engen Tuer. Die geplante Heckkante darf hier
# selbst etwas neben der eben ueberstrichenen Flaeche liegen (Amadeus kam mit
# kleinen Drehungen). Damit das Gehaeuse trotzdem hoechstens RAND_M (2 cm)
# hinauskommt, auch wenn ein Rad steht oder rutscht, faehrt er langsamer:
# geplanter Rand + Abbruch der Eckenpruefung + Querweg der Bugecke im
# Anhalteweg = RAND_M. 0,0196 m/s sind genau 30 Motor-U/min; damit bleiben
# 6 mm fuer die Eckenpruefung (K-6s: 2 mm und 0,5 Grad auf 0,39 m) und 8,5 mm
# geplanter Rand. Mit weniger Rand griffe die Regel im Rechenmodell seltener
# (4 mm: 32 bis 56 % der Klemmen, 8 mm: 71 bis 88 %, 12 mm: 77 bis 96 %).
FLAECHE_FAHRT_MPS = 0.0196
FLAECHE_ECKE_M = 0.006
ART_FLAECHE = Rueckfahrtart(
    name='flaeche', flaeche=True, tempo_mps=FLAECHE_FAHRT_MPS, ecke_m=FLAECHE_ECKE_M,
    rand_m=(freikommen_spur.RAND_M - FLAECHE_ECKE_M
            - QUER_HEBEL_BUG * anhalteweg_m(FLAECHE_FAHRT_MPS)),
    # Ab 6 cm (8 cm minus zwei Anhaltewege) kann er wieder drehen und versetzt neu
    # ansetzen; hoechstens so weit, wie die Zeit des Baums reicht (time_allowance
    # 18 s: 0,24 m sind 12,2 s, dazu Anlauf und Reserve des Fahrtors 5 s).
    min_m=0.08, max_m=0.24,
    # Anhalteweg aus 0,0196 m/s: gerechnet 6,8 mm, gemessen aus 0,036 m/s 7 bis 8 mm
    anhalteweg_m=0.01, gelungen_ab_m=0.05)


def rad_tempi(v: float, w: float, spurweite_m: float = SPURWEITE_M
              ) -> Tuple[float, float]:
    """(links, rechts) in m/s aus Vorwaertstempo und Drehrate (base_link).

    Linkes Rad bei +y: links = v - w * b/2, rechts = v + w * b/2 (so rechnet
    base_hardware die Odometrie: w = (rechts - links) / b).
    """
    v, w = _zahl(v, 'v'), _zahl(w, 'w')
    halb = 0.5 * _zahl(spurweite_m, 'spurweite_m')
    return v - w * halb, v + w * halb


def eckentempo(links: float, rechts: float, spurweite_m: float = SPURWEITE_M,
               kontur: Sequence[Tuple[float, float]] = KONTUR) -> float:
    """Tempo der schnellsten Ecke der Kontur [m/s] aus beiden Radtempi.

    Differentialantrieb: v = (l + r) / 2, w = (r - l) / b; ein Punkt (x, y)
    in base_link bewegt sich mit (v - w y, w x). Das Quadrat ist in (x, y)
    konvex, das Maximum ueber das Rechteck liegt an einer Ecke.
    """
    links, rechts = _zahl(links, 'links'), _zahl(rechts, 'rechts')
    v = 0.5 * (links + rechts)
    w = (rechts - links) / _zahl(spurweite_m, 'spurweite_m')
    return max(math.hypot(v - w * y, w * x) for x, y in kontur)


def knoten_tempo_mps(ziel_mps: float, gleichlauf_seit_s: Optional[float]) -> float:
    """Betrag des Befehls des Knotens: Anlauf, nach dem Gleichlauf Rampe.

    ``gleichlauf_seit_s``: so lange meldet das Tor Gleichlauf (None: nicht).
    Hoechstens ``ziel_mps``.
    """
    ziel = abs(_zahl(ziel_mps, 'ziel_mps'))
    if gleichlauf_seit_s is None:
        return min(ziel, KNOTEN_ANLAUF_MPS)
    seit = max(0.0, _zahl(gleichlauf_seit_s, 'gleichlauf_seit_s'))
    return min(ziel, KNOTEN_ANLAUF_MPS + KNOTEN_RAMPE_MPS2 * seit)


class Gleichlauf:
    """Anlauf, Gleichlauf und Tempo einer Rueckfahrt (Regel im Modulkopf).

    Zeit monoton in s. ``befehl`` je durchgelassenem Befehl (Sollwerte beider
    Raeder), ``rad`` je Messung, ``pruefen`` je Takt (Fristen ohne neue
    Messung). Jede Methode liefert den Grund des Endes oder ''. Unlesbare
    Werte und rueckwaerts laufende Zeit: ValueError (das Tor endet dann mit
    ``fehler``).
    """

    def __init__(self, beginn_s: float):
        self._jetzt = _zahl(beginn_s, 'beginn_s')
        self.grund = ''
        self.anlaeufe = 0
        self._richtung = [0, 0]
        self._soll = []          # (Zeit, links, rechts)
        self._neuer_anlauf(self._jetzt)
        self._ueber_seit = None
        self.hoechstes_eckentempo = 0.0

    # -- Zustand --------------------------------------------------------
    @property
    def gleichlauf(self) -> bool:
        """Beide Raeder bestaetigt (und kein Ende)."""
        return not self.grund and all(self._bestaetigt)

    @property
    def bestaetigt(self) -> Tuple[bool, bool]:
        return tuple(self._bestaetigt)

    @property
    def anlauf_seit_s(self) -> float:
        return self._anlauf_seit

    def _neuer_anlauf(self, jetzt):
        self.anlaeufe += 1
        self._anlauf_seit = jetzt
        self._bestaetigt = [False, False]
        self._folgt_seit = [None, None]
        self._nicht_seit = [None, None]
        self._soll = []

    def _zeit(self, jetzt):
        jetzt = _zahl(jetzt, 'jetzt')
        if jetzt < self._jetzt - _ZEIT_SPIEL_S:
            raise ValueError('Zeit laeuft rueckwaerts')
        self._jetzt = max(self._jetzt, jetzt)
        return jetzt

    def _ende(self, grund):
        if not self.grund:
            self.grund = grund
        return self.grund

    # -- Eingaben -------------------------------------------------------
    def befehl(self, jetzt: float, soll_links: float, soll_rechts: float) -> str:
        """Durchgelassener Befehl; im Anlauf hoechstens ANLAUF_MAX_MPS."""
        jetzt = self._zeit(jetzt)
        soll = (_zahl(soll_links, 'soll_links'), _zahl(soll_rechts, 'soll_rechts'))
        if self.grund:
            return self.grund
        for i, wert in enumerate(soll):
            zeichen = _vorzeichen(wert)
            if zeichen and self._richtung[i] and zeichen != self._richtung[i]:
                self._neuer_anlauf(jetzt)
            if zeichen:
                self._richtung[i] = zeichen
        self._soll.append((jetzt, soll[0], soll[1]))
        # Fenster: Eintraege der letzten SOLL_VERZUG_S und der davor gueltige
        while len(self._soll) > 1 and self._soll[1][0] <= jetzt - SOLL_VERZUG_S:
            self._soll.pop(0)
        if (not all(self._bestaetigt)
                and eckentempo(*soll) > ANLAUF_MAX_MPS + _NULL_MPS):
            return self._ende(GRUND_ANLAUF)
        return self.pruefen(jetzt)

    def _band(self, i, jetzt):
        """(Vorzeichen, unten, oben) des Sollwerts von Rad i oder None."""
        if not self._soll:
            return None
        zeichen = _vorzeichen(self._soll[-1][1 + i])
        if not zeichen:
            return None
        # Ein Eintrag gilt bis zum naechsten; zaehlt, wenn er in den letzten
        # SOLL_VERZUG_S galt. Null oder Gegenrichtung zaehlen als 0.
        grenze = jetzt - SOLL_VERZUG_S
        werte = []
        for k, eintrag in enumerate(self._soll):
            bis = self._soll[k + 1][0] if k + 1 < len(self._soll) else math.inf
            if bis > grenze:
                wert = eintrag[1 + i]
                werte.append(abs(wert) if _vorzeichen(wert) == zeichen else 0.0)
        return (zeichen, FOLGT_UNTEN * min(werte),
                FOLGT_OBEN * max(werte) + FOLGT_ZUSCHLAG_MPS)

    @staticmethod
    def folgt(ist: float, band) -> bool:
        """Rad dreht in Richtung des Sollwerts, im Band (unten bis oben)."""
        if band is None:
            return False
        zeichen, unten, oben = band
        return (_vorzeichen(ist) == zeichen
                and unten - _NULL_MPS <= abs(ist) <= oben + _NULL_MPS)

    def rad(self, jetzt: float, ist_links: float, ist_rechts: float) -> str:
        """Gemessene Radtempi [m/s] (Vorzeichen wie die Sollwerte)."""
        jetzt = self._zeit(jetzt)
        ist = (_zahl(ist_links, 'ist_links'), _zahl(ist_rechts, 'ist_rechts'))
        if self.grund:
            return self.grund
        tempo = eckentempo(*ist)
        self.hoechstes_eckentempo = max(self.hoechstes_eckentempo, tempo)
        if tempo > TEMPO_MAX_MPS + _NULL_MPS:
            if self._ueber_seit is None:
                self._ueber_seit = jetzt
        else:
            self._ueber_seit = None
        for i in (0, 1):
            band = self._band(i, jetzt)
            if band is None:
                # kein Sollwert (Halt): kein Anlauf, kein Fehler dieses Rads
                self._folgt_seit[i] = None
                self._nicht_seit[i] = None
                continue
            if self.folgt(ist[i], band):
                self._nicht_seit[i] = None
                if self._folgt_seit[i] is None:
                    self._folgt_seit[i] = jetzt
                if (not self._bestaetigt[i] and jetzt - self._folgt_seit[i]
                        >= BESTAETIGUNG_S - _ZEIT_SPIEL_S):
                    self._bestaetigt[i] = True
                continue
            self._folgt_seit[i] = None
            if self._bestaetigt[i]:
                if self._nicht_seit[i] is None:
                    self._nicht_seit[i] = jetzt
            elif abs(ist[i]) > UNBESTAETIGT_MAX_MPS + _NULL_MPS:
                return self._ende(GRUND_ANLAUF)
        return self.pruefen(jetzt)

    def pruefen(self, jetzt: float) -> str:
        """Fristen: Gleichlauf, Tempo, Anlauf (auch ohne neue Messung)."""
        jetzt = self._zeit(jetzt)
        if self.grund:
            return self.grund
        for i in (0, 1):
            if (self._bestaetigt[i] and self._nicht_seit[i] is not None
                    and jetzt - self._nicht_seit[i] > GLEICHLAUF_FRIST_S + _ZEIT_SPIEL_S):
                return self._ende(GRUND_GLEICHLAUF)
        if (self._ueber_seit is not None
                and jetzt - self._ueber_seit > TEMPO_FRIST_S + _ZEIT_SPIEL_S):
            return self._ende(GRUND_TEMPO)
        if (not all(self._bestaetigt)
                and jetzt - self._anlauf_seit > ANLAUF_FRIST_S + _ZEIT_SPIEL_S):
            return self._ende(GRUND_ANLAUF)
        return ''

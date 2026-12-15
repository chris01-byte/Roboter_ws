"""ROS-frei: Rueckfolger des gebogenen Freikommens (Commit G4).

docs/handkartierung/ENTWURF_GEBOGEN.md 3 und 6. Der Knoten ``freikommen``
folgt mit diesem Baustein dem Weg, den das Fahrtor eingefroren hat
(``freikommen_weg.Weg``), rueckwaerts vom jetzigen Stand bis kurz vor den
Anfang. Das Fahrtor prueft jeden Befehl (Wert, Grenze je Rad, Rampe,
Richtung, Vorschau, Anlauf und Gleichlauf je Rad) und jede Odometrie
(Station); der Rueckfolger soll so fahren, dass keine dieser Pruefungen
anschlaegt, und haelt dafuer Abstand zu jeder Grenze:

- **Richtung:** je Takt die Richtung (v, R_Bug x w), die Amadeus nach
  ``VORAUS_M`` Gehaeuseweg am naechsten am Weg haelt; geprueft werden die
  Rueckwaertsrichtung des Wegs und Abweichungen bis 30 Grad, kleine
  Abweichungen bevorzugt. Nie vorwaerts.
- **Tempo:** im Anlauf ``KNOTEN_ANLAUF_MPS`` Gehaeusetempo (wie das gerade
  Paket), nach dem Gleichlauf, den das Tor meldet, die Rampe bis
  ``ZIEL_MPS``; jedes Rad hoechstens ``RAD_ZIEL_MPS``; vor dem Ende des Wegs
  und vor einem Richtungswechsel eines Rads langsamer.
- **Richtungswechsel eines Rads** (Drehen <-> Fahren): Das Tor beginnt dann
  einen neuen Anlauf (hoechstens 0,010 m/s, bis beide Raeder wieder folgen;
  ein noch nicht bestaetigtes Rad darf hoechstens 0,006 m/s in die falsche
  Richtung laufen). Darum bremst der Rueckfolger vorher auf das Anlauftempo,
  wartet, bis Amadeus laut Odometrie langsam ist, wechselt dann und bleibt
  langsam, bis das Tor nach dem Wechsel neu Gleichlauf meldet.
- **Rampe** je Achse mit ``RAMPE_ANTEIL`` der Grenze des Tors je Takt (zwei
  Befehle des Knotens koennen zwischen zwei Takten des Tors liegen).
- **Folgegrenze** (Befund der Reihe FG, 15.12.2026): Der Servo folgt feinen
  20-Hz-Stufen beim Bremsen und Beschleunigen nur mit halber Rate (er
  verteilt jede Aenderung ab dem vorigen Sollwert auf 100 ms, die naechste
  Stufe kommt nach 50 ms). Bremste der Rueckfolger vor einem Wechsel so
  schnell, wie die Rampe des Tors erlaubt, lief das Rad dem Band des Tors
  davon (hoechstens 1,5 x Sollwert + 3 mm/s ueber 0,3 s): Ende gleichlauf.
  Darum bekommt kein Rad einen Sollwert, zu dem sein gemessenes Tempo nicht
  im Band laege (Band umgekehrt: nicht unter (ist - 3 mm/s + Rand) / 1,5,
  nicht ueber (ist - Rand) / 0,5, aber immer bis 1,5 mm/s ueber ist; ein
  stehendes Rad und eines vor dem Wechsel sind frei, dort gilt der Anlauf
  des Tors), und ein Rad
  wird nur alle ``STUFE_S`` langsamer: Dann erreicht der Servo jede Stufe,
  bevor die naechste kommt, und bremst mit der ganzen Stufe statt mit der
  halben.
- **Ende:** bei Station ``ENDE_M`` (zwei Anhaltewege des Tors plus 1 cm),
  an einer Grenze ``s_min`` (Vorschau des Haltebereichs entlang des Wegs)
  oder vor dem zweiten Radwechsel des Wegs (``ZWEITER_WECHSEL_VORHER_M``
  davor): Jeder Wechsel kostet mit dem Servo rund 3 s (Bremsen, Ruhe,
  Anlauf), zwei passten nicht mehr in die Frist (Befund der Gegenpruefung
  vom 15.12.2026).

Alle Werte sind Masse von Amadeus und Grenzen des Fahrtors, keine Werte
einer Wohnung (KONZEPT 10.14).
"""

import math
from typing import Optional, Sequence, Tuple

from robot_navigation import freikommen_gleichlauf as gl
from robot_navigation import freikommen_weg as fw

# Gehaeusetempo nach dem Gleichlauf: unter V_K (0,049) mit Abstand fuer
# Rundung auf Motor-U/min und Regelfehler.
ZIEL_MPS = 0.045
# Jedes Rad hoechstens so schnell: unter RAD_MAX_MPS (0,036) mit Abstand.
RAD_ZIEL_MPS = 0.034
# Anlauf wie der Knoten des geraden Pakets (unter ANLAUF_MAX_MPS 0,010).
ANLAUF_MPS = gl.KNOTEN_ANLAUF_MPS
# Takt des Knotens (COMMAND_RATE_HZ 20).
TAKT_S = 0.05
# Rampe je Takt: Anteil der Grenze des Tors (A_V, A_W). Unter der Haelfte:
# Zwischen zwei Takten des Tors (dt bis 0,05 s) koennen zwei Befehle liegen.
RAMPE_ANTEIL = 0.45
# Der Befehl aendert sich hoechstens alle AENDERUNG_MIN_S: rclpy-Timer
# bleiben im Raster (auf 73 ms folgen 24 ms), der Knoten holt einen
# verspaeteten Takt nach, und das Tor prueft gegen seinen eigenen Takt ohne
# Untergrenze fuer dt. Zwei Schritte in einem Takt des Tors, der 6 ms zu
# frueh kam, endeten mit rampe (Befund der Gegenpruefung vom 15.12.2026);
# so kommt hoechstens ein Schritt je Takt, und der passt, bis ein Takt des
# Tors 28 ms zu frueh kommt. Am Jetson wird der Taktverzug gemessen (P-G4).
AENDERUNG_MIN_S = 0.045
# Ende: zwei Anhaltewege des Tors (Station endet bei 2 x ANHALTEWEG_M) plus 1 cm.
ENDE_M = 2.0 * fw.ANHALTEWEG_M + 0.01
# Bremsweg vor dem Ende und vor einem Richtungswechsel: Verzoegerung, mit
# der geplant wird, und Latenz bis zum Antrieb. Stufen schaffen bis 0,027
# m/s^2 (Stufe RAMPE_ANTEIL x A_V x TAKT_S = 2,7 mm/s je STUFE_S), die
# Folgegrenze und der Verzug der Raeder weniger: Im Modell mit dem Servo
# ueberfuhr Amadeus mit 0,025 m/s^2 Wechselstellen (Ende vorschau), mit
# 0,015 und WECHSEL_VORAUS_M 0,12 nicht. Bis 15.12.2026 die Rampe des
# Knotens 0,04 m/s^2, die der Servo nur halb fuhr.
BREMS_MPS2 = 0.015
# Hoechstens alle STUFE_S wird ein Rad langsamer: Bremszeit des Servos in
# der Raumfahrt (raumfahrt_basis.launch.py BREMSEN_MS 100); er verteilt
# jede Aenderung auf diese Zeit, eine fruehere Stufe ersetzt seine Rate.
STUFE_S = 0.10
# Folgegrenze: so viel Abstand zum Band des Tors (eine Stufe der Encoder
# je 50 ms ist 0,78 mm/s).
FOLGE_RAND_MPS = 0.001
# Schneller werden darf ein Rad auch bei kleinem Tempo hoechstens so viel ueber
# dem gemessenen (darunter laege die halbe Decke des Bands schon ueber dem
# Rad). Bis zur Gegenpruefung durfte es bis zum Anlauftempo springen: von 2
# auf 8 mm/s, das Rad mit 0,36 s Verzug blieb unter dem Band (Ende gleichlauf).
DECKE_ZUSCHLAG_MPS = 0.0015
LATENZ_S = fw.T_LAT_S
# Richtungswahl: Vorausschau in Gehaeuseweg und gepruefte Abweichungen.
VORAUS_M = 0.03
KANDIDATEN_GRAD = (0.0, -5.0, 5.0, -10.0, 10.0, -20.0, 20.0, -30.0, 30.0)
# Kleine Abweichung von der Wegrichtung bevorzugt: 1 mm je 10 Grad.
WINKEL_GEWICHT_M_JE_RAD = 0.001 / math.radians(10.0)
# Ein Rad gilt als stehend unter diesem Sollwert (eine Stufe der Rundung
# auf Motor-U/min ist 0,65 mm/s).
RAD_NULL_MPS = 0.001
# Keine Richtung, in der ein Rad fast steht (Drehen um ein Rad): Nach einem
# Richtungswechsel bestaetigt das Tor ein Rad nur, wenn es laeuft; ein Rad
# unter RAD_NULL_MPS wird null gesendet, und der Anlauf endete nach 3 s
# (anlauf). Das langsamere Rad laeuft beim Tempo, mit dem die Richtung
# mindestens gefahren wird, mindestens so schnell (anderthalb Nullgrenzen).
# Bis 15.12.2026 galt ein festes Verhaeltnis (0,3 des schnelleren): Im
# Anlauftempo nach einem Wechsel lief das langsame Rad damit 0,99 mm/s und
# wurde null (Ende anlauf), und Boegen, deren inneres Rad langsamer als 0,3
# des aeusseren laeuft, fuhr der Rueckfolger im Zickzack mit Radwechseln
# (Befunde der Gegenpruefung und der Reihe FG).
RAD_MIN_MPS = 1.5 * RAD_NULL_MPS
# Vor einem Richtungswechsel: Befehl hoechstens im Anlauftempo und laut
# Odometrie (Gehaeusetempo) hoechstens so schnell, so lange (dann laeuft das
# wechselnde Rad hoechstens etwa 0,004 m/s, unter den 0,006 m/s, die das Tor
# einem noch nicht bestaetigten Rad in der falschen Richtung erlaubt).
# Angehalten wird dafuer nicht: Null beendet im Tor die Rueckfahrt, und ein
# stehendes, bestaetigtes Rad gilt dort als „folgt nicht“ (gleichlauf).
# Nach dem Wechsel Anlauf, bis das Tor fruehestens so lange danach wieder
# Gleichlauf meldet (sein Stand kommt bei Aenderung, sonst mit 5 Hz).
# Um einen Wechsel herum: halbes Anlauftempo, bis das Tor danach wieder
# Gleichlauf meldet (neu, nicht ein Stand von vor dem Wechsel). Steht das wechselnde Rad noch (Servo: meist 0,15 s, bis
# 1 s und mehr), dreht das andere Amadeus um das stehende Rad; die Bugecke
# wandert dabei 1,362-mal so weit wie das laufende Rad
# (freikommen_gleichlauf.HEBEL_STEHENDES_RAD), bei 0,004 m/s und 1 s etwa
# 5 mm. Vor dem Wechsel haelt es das Ueberfahren der Wechselstelle klein.
# Eine Stufe der Rundung auf Motor-U/min ist 0,65 mm/s; 0,004 m/s sind
# 6 U/min.
NACH_WECHSEL_MPS = 0.004
WECHSEL_RUHE_MPS = NACH_WECHSEL_MPS + 0.002
WECHSEL_RUHE_S = 0.2
# Das Anlauftempo ist schon so weit vor der Wechselstelle erreicht: Bei
# kleinem Tempo bremst Amadeus mit Folgegrenze und Verzug der Raeder langsamer
# als geplant und lief sonst mit 12 mm/s ueber die Stelle (Ende vorschau oder
# abweichung im Modell mit dem Servo).
WECHSEL_VORLAUF_M = 0.005
# Hoechstens ein Radwechsel je Rueckfahrt: Sie endet so weit vor dem zweiten
# (zwei Anhaltewege; dann hat Amadeus sicher vor ihm angehalten).
ZWEITER_WECHSEL_VORHER_M = 2.0 * fw.ANHALTEWEG_M
# Vorausschau auf einen Richtungswechsel eines Rads entlang des Wegs: so weit
# reicht der Bremsweg von ZIEL_MPS auf das Anlauftempo sicher
# (bremsgrenze(WECHSEL_VORAUS_M) liegt ueber ZIEL_MPS, ein Test prueft es).
WECHSEL_VORAUS_M = 0.12


def _vorzeichen(wert: float) -> int:
    if wert > RAD_NULL_MPS:
        return 1
    if wert < -RAD_NULL_MPS:
        return -1
    return 0


def rad_zeichen(v: float, w: float) -> Tuple[int, int]:
    """Vorzeichen der Sollwerte beider Raeder (0: steht)."""
    links, rechts = fw.raeder(v, w)
    return _vorzeichen(links), _vorzeichen(rechts)


def tor_zeichen(v: float, w: float) -> Tuple[int, int]:
    """Vorzeichen der Radsollwerte, wie das Fahrtor sie zaehlt (Gleichlauf:
    jeder Wert ueber 1e-9)."""
    return tuple(1 if r > 1e-9 else (-1 if r < -1e-9 else 0) for r in fw.raeder(v, w))


def nullen(v: float, w: float) -> Tuple[float, float]:
    """Radsollwerte unter RAD_NULL_MPS auf genau null (dann zaehlt das Tor fuer
    dieses Rad keine Richtung; kein Pendeln um null loest einen Wechsel aus).
    Stuenden damit beide Raeder, bleibt der Befehl (Null hiesse im Tor Ende)."""
    links, rechts = fw.raeder(v, w)
    l0 = 0.0 if abs(links) < RAD_NULL_MPS else links
    r0 = 0.0 if abs(rechts) < RAD_NULL_MPS else rechts
    if l0 == 0.0 and r0 == 0.0:
        return v, w
    return 0.5 * (l0 + r0), (r0 - l0) / fw.SPURWEITE_M


def _zusammen(alt: Sequence[int], neu: Sequence[int]) -> Tuple[int, int]:
    """Neue Vorzeichen, wo ungleich null, sonst die alten."""
    return tuple(n if n else a for n, a in zip(neu, alt))


def wechselt(alt: Sequence[int], neu: Sequence[int]) -> bool:
    """Kehrt ein Rad sein Vorzeichen (beide Werte ungleich null)?"""
    return any(a and n and a != n for a, n in zip(alt, neu))


def auf_gtempo(v: float, w: float, g: float) -> Tuple[float, float]:
    """(v, w) in derselben Richtung mit Gehaeusetempo g."""
    g0 = fw.gtempo(v, w)
    if g0 <= 1e-12 or g <= 0.0:
        return 0.0, 0.0
    return v * g / g0, w * g / g0


def rad_begrenzt(v: float, w: float, rad_max: float = RAD_ZIEL_MPS) -> Tuple[float, float]:
    """(v, w) verkleinert, bis kein Rad schneller als rad_max ist."""
    rad = max(abs(r) for r in fw.raeder(v, w))
    if rad <= rad_max or rad <= 1e-12:
        return v, w
    return v * rad_max / rad, w * rad_max / rad


def rampe(v: float, w: float, aus: Sequence[float],
          anteil: float = RAMPE_ANTEIL, takt_s: float = TAKT_S) -> Tuple[float, float]:
    """Vom letzten Befehl hoechstens anteil x Grenze des Tors je Takt und Achse.

    Die ganze Aenderung wird gleichmaessig verkuerzt (wie der Glaetter mit
    scale_velocities), nicht jede Achse fuer sich: So ist der Befehl eine
    Mischung aus altem Befehl und Ziel, und ein Rad wechselt seine Richtung
    nur, wenn auch das Ziel sie wechselt (jeder Radsollwert ist linear in v
    und w).
    """
    dv, dw = fw.A_V * takt_s * anteil, fw.A_W * takt_s * anteil
    av, aw = abs(v - aus[0]), abs(w - aus[1])
    eta = min(1.0, dv / av if av > 1e-12 else 1.0, dw / aw if aw > 1e-12 else 1.0)
    return aus[0] + eta * (v - aus[0]), aus[1] + eta * (w - aus[1])


def bremsgrenze(rest_m: float) -> float:
    """Hoechstes Gehaeusetempo, mit dem auf rest_m noch auf null gebremst wird."""
    if rest_m <= 0.0:
        return 0.0
    # rest = g * LATENZ + g^2 / (2 a)  ->  g
    a = BREMS_MPS2
    return max(0.0, -a * LATENZ_S + math.sqrt((a * LATENZ_S) ** 2 + 2.0 * a * rest_m))


class Rueckfolger:
    """Folgt einem eingefrorenen Weg rueckwaerts (Zeit monoton in s).

    ``befehl`` je Takt mit der jetzigen Lage (Odometrierahmen des Wegs), dem
    gemessenen Gehaeusetempo und der Zeit, seit der das Tor ohne
    Unterbrechung Gleichlauf meldet (None: meldet keinen). Liefert (v, w)
    oder None, sobald der Weg zu Ende ist (dann sendet der Knoten Nullen).
    """

    def __init__(self, weg: fw.Weg, s_min: float = 0.0):
        self.weg = weg
        self.s = weg.laenge
        self.s_ende = max(ENDE_M, float(s_min))
        zweiter = self._zweiter_wechsel()
        if zweiter is not None:
            self.s_ende = max(self.s_ende, zweiter + ZWEITER_WECHSEL_VORHER_M)
        self.abstand = 0.0
        self.aus = (0.0, 0.0)
        self.zeichen_soll = (0, 0)     # Vorzeichen der Raeder der letzten Richtung
        self.rad_richtung = (0, 0)     # Vorzeichen der Raeder, wie das Tor sie sah
        self.wechsel_at = None         # Zeit des letzten Richtungswechsels
        self.anlauf_gesehen = True     # nach dem letzten Wechsel kein Gleichlauf gesehen
        self.ruhig_seit = None
        self.ende = False
        self.wechsel = 0
        self.stufe_at = None           # Zeit, zu der zuletzt ein Rad langsamer wurde
        self.geaendert_at = None       # Zeit der letzten Aenderung des Befehls
        self.raeder = None             # gemessene Radtempi (links, rechts) oder None

    # -- Station ---------------------------------------------------------
    def station(self, q: Sequence[float]) -> float:
        """Stelle des Wegs, nur rueckwaerts (Fenster wie freikommen_weg.Station)."""
        d, s = self.weg.match(q, self.s - fw.FENSTER_RUECK_M,
                              self.s + fw.FENSTER_VOR_M, bevorzugt=self.s)
        self.abstand = d
        self.s = min(self.s, s)
        return self.s

    # -- Richtung --------------------------------------------------------
    def _rueckrichtung(self, s: float) -> Tuple[float, float]:
        """Rueckwaertsrichtung des Wegs bei s als (v, w), Gehaeusetempo 1."""
        vf, wf = self.weg.richtung(min(max(s - 0.004, 0.004), self.weg.laenge - 0.004))
        return -vf, -wf

    def richtung(self, q: Sequence[float], g: Optional[float] = None) -> Tuple[float, float]:
        """Beste Richtung (v, w) mit Gehaeusetempo 1 (Abschnitt Richtung).

        ``g``: Gehaeusetempo, mit dem die Richtung mindestens gefahren wird
        (ohne: NACH_WECHSEL_MPS, das langsamste). Liefe dabei ein Rad langsamer
        als RAD_MIN_MPS, faellt die Richtung aus; gibt es keine andere, die mit
        dem schnellsten langsamen Rad. (Die Grenze je Rad deckelt das Tempo
        einer solchen Richtung nicht: Laeuft das langsame Rad unter 0,05 des
        schnellen, laeuft das schnelle hoechstens 0,75 x Gehaeusetempo, unter
        RAD_ZIEL_MPS / ZIEL_MPS; ein Test prueft es.)"""
        g = NACH_WECHSEL_MPS if g is None else max(float(g), 1e-6)
        v0, w0 = self._rueckrichtung(self.s)
        phi0 = math.atan2(fw.R_BUG_M * w0, v0)
        bester = None
        ersatz = None
        for grad in KANDIDATEN_GRAD:
            phi = phi0 + math.radians(grad)
            v, w = math.cos(phi), math.sin(phi) / fw.R_BUG_M
            if v > 1e-9:
                continue                               # nie vorwaerts
            v, w = auf_gtempo(v, w, 1.0)
            langsam = min(abs(r) for r in fw.raeder(v, w)) * g
            if langsam < RAD_MIN_MPS:
                if ersatz is None or langsam > ersatz[0]:
                    ersatz = (langsam, v, w)
                continue                               # ein Rad stuende fast
            p = fw.bewege(q, v, w, VORAUS_M)           # VORAUS_M Gehaeuseweg
            d, _s = self.weg.match(p, self.s - VORAUS_M - fw.FENSTER_RUECK_M,
                                   self.s + fw.FENSTER_VOR_M)
            kosten = d + WINKEL_GEWICHT_M_JE_RAD * abs(math.radians(grad))
            if bester is None or kosten < bester[0]:
                bester = (kosten, v, w)
        if bester is None:
            return (ersatz[1], ersatz[2]) if ersatz is not None else (v0, w0)
        return bester[1], bester[2]

    # -- Befehl ----------------------------------------------------------
    def _zweiter_wechsel(self) -> Optional[float]:
        """Station des zweiten Radwechsels entlang des Wegs rueckwaerts (im
        Raster 5 mm, wie _wechsel_abstand) oder None."""
        zeichen = rad_zeichen(*self._rueckrichtung(self.weg.laenge))
        wechsel = 0
        s = self.weg.laenge - 0.005
        while s > 0.0:
            neu = rad_zeichen(*self._rueckrichtung(s))
            if wechselt(zeichen, neu):
                wechsel += 1
                if wechsel == 2:
                    return s
            zeichen = _zusammen(zeichen, neu)
            s -= 0.005
        return None

    def _wechsel_abstand(self) -> float:
        """Gehaeuseweg bis zum naechsten Richtungswechsel eines Rads entlang des
        Wegs (bis WECHSEL_VORAUS_M voraus; sonst unendlich)."""
        jetzt = rad_zeichen(*self._rueckrichtung(self.s))
        s = self.s - 0.005
        while s > max(self.s - WECHSEL_VORAUS_M, self.s_ende):
            if wechselt(jetzt, rad_zeichen(*self._rueckrichtung(s))):
                return self.s - s
            s -= 0.005
        return math.inf

    def befehl(self, jetzt: float, q: Sequence[float], tempo_gemessen: float,
               gleichlauf_seit: Optional[float],
               raeder: Optional[Sequence[float]] = None) -> Optional[Tuple[float, float]]:
        """``raeder``: gemessene Radtempi (links, rechts) wie im Fahrtor
        (freikommen_gleichlauf.rad_tempi der Radsensoren) oder None (ohne
        Folgegrenze)."""
        self.raeder = None if raeder is None else (float(raeder[0]), float(raeder[1]))
        if self.ende:
            return None
        self.station(q)
        rest = self.s - self.s_ende
        if rest <= 0.0:
            self.ende = True
            self.aus = (0.0, 0.0)
            return None
        # Tempo: Anlauf, Rampe nach dem Gleichlauf, Bremsen vor Ende und Wechsel
        # Nach einem Wechsel zaehlt nur ein Gleichlauf, den das Tor danach neu
        # meldet: Der Knoten sah ihn erst nach dem Wechsel (dazwischen meldete
        # das Tor den neuen Anlauf, mindestens BESTAETIGUNG_S lang); ein
        # Gleichlauf von vorher (Stand mit Verzug) beginnt vor dem Wechsel.
        # Erst ein Gleichlauf, vor dem der Knoten nach dem Wechsel mindestens
        # einmal keinen sah, ist neu (sonst konnte ein Gleichlauf von vorher, den
        # der Knoten wegen Verzug erst nach dem Wechsel sah, als neu gelten;
        # Befund der Gegenpruefung).
        if self.wechsel_at is not None and gleichlauf_seit is None:
            self.anlauf_gesehen = True
        nach_wechsel = (self.wechsel_at is None or (
            self.anlauf_gesehen and gleichlauf_seit is not None
            and gleichlauf_seit > self.wechsel_at))
        if not nach_wechsel:
            g = NACH_WECHSEL_MPS
        elif gleichlauf_seit is None:
            g = ANLAUF_MPS
        else:
            g = gl.knoten_tempo_mps(ZIEL_MPS, max(0.0, jetzt - gleichlauf_seit))
        g = min(g, max(ANLAUF_MPS, bremsgrenze(rest)) if rest > 0.005 else ANLAUF_MPS)
        # vor einem Richtungswechsel eines Rads bis dorthin auf das Anlauftempo
        bis_wechsel = self._wechsel_abstand()
        if math.isfinite(bis_wechsel):
            g = min(g, NACH_WECHSEL_MPS + bremsgrenze(max(0.0, bis_wechsel - WECHSEL_VORLAUF_M)))
        # Richtung fuer das Tempo, das dieser Befehl mindestens hat (beim
        # Beschleunigen das bisherige, beim Bremsen das Ziel)
        v, w = self.richtung(q, min(g, max(fw.gtempo(*self.aus), NACH_WECHSEL_MPS)))
        neu = rad_zeichen(v, w)
        if wechselt(self.zeichen_soll, neu):
            # Richtungswechsel eines Rads: erst im Anlauftempo und langsam
            langsam = (fw.gtempo(*self.aus) <= NACH_WECHSEL_MPS + 1e-9
                       and tempo_gemessen <= WECHSEL_RUHE_MPS)
            if not langsam:
                self.ruhig_seit = None
            elif self.ruhig_seit is None:
                self.ruhig_seit = jetzt
            if not langsam or jetzt - self.ruhig_seit < WECHSEL_RUHE_S:
                # in der alten Richtung weiter, hoechstens halbes Anlauftempo
                v, w = auf_gtempo(*self.aus, min(fw.gtempo(*self.aus), NACH_WECHSEL_MPS))
                return self._senden(jetzt, *self._folgen(jetzt, *rampe(v, w, self.aus)))
            self.ruhig_seit = None
            g = min(g, NACH_WECHSEL_MPS)
            # Wechsel auf Ebene der Richtung: Bis das Tor danach Gleichlauf
            # meldet, bleibt der Rueckfolger im Anlauftempo, auch wenn das Tor
            # den Wechsel erst einen Takt spaeter sieht (ein Rad kurz null);
            # sonst rampte er hoch und der spaete Wechsel sprang in einem Takt
            # auf das Anlauftempo (Ende rampe; Befund der Gegenpruefung)
            self._wechsel_merken(jetzt)
        else:
            self.ruhig_seit = None
        self.zeichen_soll = _zusammen(self.zeichen_soll, neu)
        v, w = rad_begrenzt(*auf_gtempo(v, w, g))
        # Rampe je Achse, danach noch einmal die Grenze je Rad (die Rampe kann
        # das Verhaeltnis der Achsen verschieben), dann Folgegrenze und Stufen
        return self._senden(jetzt, *self._folgen(jetzt, *rad_begrenzt(*rampe(v, w, self.aus))))

    def _wechsel_merken(self, jetzt: float) -> None:
        """Ein Wechsel (Richtung oder Tor): erst ein danach neu gemeldeter
        Gleichlauf, vor dem der Knoten einen Anlauf sah, erlaubt mehr Tempo."""
        self.wechsel_at = jetzt
        self.anlauf_gesehen = False

    def _folgen(self, jetzt: float, v: float, w: float) -> Tuple[float, float]:
        """Folgegrenze und Stufen (Abschnitt Folgegrenze): Der Befehl geht vom
        letzten nur so weit, dass jedes Rad mit seinem gemessenen Tempo im
        Band des Tors laege; ein Rad wird hoechstens alle STUFE_S langsamer
        (sonst bleibt der letzte Befehl)."""
        aus = self.aus
        alt = fw.raeder(*aus)
        neu = fw.raeder(v, w)
        eta = 1.0
        if self.raeder is not None:
            for i in (0, 1):
                ist = self.raeder[i]
                if abs(ist) <= 1e-9 or neu[i] * ist <= 0.0:
                    continue                  # steht, oder Wechsel: Anlauf im Tor
                # nicht so tief, dass das Rad ueber dem Band liefe
                boden = (abs(ist) - gl.FOLGT_ZUSCHLAG_MPS + FOLGE_RAND_MPS) / gl.FOLGT_OBEN
                if abs(neu[i]) < boden:
                    if alt[i] * ist <= 0.0 or abs(alt[i]) <= boden:
                        eta = 0.0
                    else:
                        eta = min(eta, (abs(alt[i]) - boden) / (abs(alt[i]) - abs(neu[i])))
                # nicht so hoch, dass es unter dem Band liefe; mindestens
                # DECKE_ZUSCHLAG_MPS ueber dem gemessenen Tempo, sonst haelt ein
                # langsames Rad (Drehen: 2 mm/s) jedes Schnellerwerden auf
                decke = max((abs(ist) - FOLGE_RAND_MPS) / gl.FOLGT_UNTEN,
                            abs(ist) + DECKE_ZUSCHLAG_MPS)
                if abs(neu[i]) > decke:
                    if alt[i] * ist <= 0.0 or abs(alt[i]) >= decke:
                        eta = 0.0
                    else:
                        eta = min(eta, (decke - abs(alt[i])) / (abs(neu[i]) - abs(alt[i])))
        v, w = aus[0] + eta * (v - aus[0]), aus[1] + eta * (w - aus[1])
        neu = fw.raeder(v, w)
        if (v, w) != tuple(aus):
            if (self.geaendert_at is not None
                    and jetzt - self.geaendert_at < AENDERUNG_MIN_S - 1e-6):
                return aus
        if any(abs(n) < abs(a) - 1e-6 for a, n in zip(alt, neu)):
            if self.stufe_at is not None and jetzt - self.stufe_at < STUFE_S - 1e-6:
                return aus
            self.stufe_at = jetzt
        if (v, w) != tuple(aus):
            self.geaendert_at = jetzt
        return v, w

    def _senden(self, jetzt: float, v: float, w: float) -> Tuple[float, float]:
        """Letzter Schritt jedes Befehls: nie vorwaerts, winzige Radsollwerte null,
        und jeder Richtungswechsel eines Rads, wie das Tor ihn sieht, nur im
        Anlauftempo (danach Anlauf, bis das Tor wieder Gleichlauf meldet)."""
        v, w = nullen(min(v, 0.0), w)
        zeichen = tor_zeichen(v, w)
        # Sicherung: ein Wechsel, den die Richtung nicht vorsah, wird null statt
        # Gegenrichtung (sonst begaenne im Tor ein Anlauf, der nicht abgewartet ist)
        links, rechts = fw.raeder(v, w)
        rad = [links, rechts]
        for i in (0, 1):
            if (zeichen[i] and self.rad_richtung[i] and zeichen[i] != self.rad_richtung[i]
                    and self.zeichen_soll[i] != zeichen[i]):
                rad[i] = 0.0
        if rad != [links, rechts] and (rad[0] or rad[1]):
            v, w = 0.5 * (rad[0] + rad[1]), (rad[1] - rad[0]) / fw.SPURWEITE_M
            zeichen = tor_zeichen(v, w)
        if wechselt(self.rad_richtung, zeichen):
            if fw.gtempo(v, w) > ANLAUF_MPS + 1e-9:
                v, w = auf_gtempo(v, w, ANLAUF_MPS)
            self._wechsel_merken(jetzt)
            self.wechsel += 1
        self.rad_richtung = _zusammen(self.rad_richtung, zeichen)
        self.aus = (v, w)
        return v, w

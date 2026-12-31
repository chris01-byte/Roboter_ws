"""ROS-frei: Spur fuer das Paket Freikommen (kurz rueckwaerts auf der eigenen Spur).

Entwurf Freikommen 3.1 und 2.2, Entscheidungen des Integrators 4.1 bis 4.3
und 4.8. Teil des Schutzbereichs Fahrtor: Das Fahrtor
(``cmd_vel_mission_gate.py``) nimmt die Spur auf, prueft mit ihr, ob eine
Rueckfahrt zulaessig ist, und friert dafuer die Kette ein. Werkzeuge und der
Knoten ``freikommen`` lesen dieselbe Regel aus diesem Modul; die Vorlage
``TrackRecorder`` (explore/self_healing.py) wird weder geaendert noch
importiert (die Raumfahrt laedt ``explore`` nicht), nur ihre Kettenregel ist
uebernommen.

Bedingung des Projektinhabers (KONZEPT 10.15): nur rueckwaerts fahren, wo
Amadeus eben vorwaerts gefahren ist und deshalb weiss, dass dort frei war.
Daraus zwei Bedingungen, beide noetig (Entwurf 2.2):

1. **Kette** (Raeder nur dorthin, wo Raeder waren): Von der juengsten
   Spurlage rueckwaerts zaehlt ein Spurpunkt, solange er im Koerperrahmen der
   jetzigen Lage hinter Amadeus liegt (laengs hoechstens ``RAND_M``),
   hoechstens ``RAND_M`` neben der Rueckfahrlinie, mit Gier hoechstens
   ``GIER_GRENZE_RAD`` von der jetzigen, ohne Umkehr, ohne Luecke ueber
   ``LUECKE_M`` und juenger als ``SPUR_ALTER_S``. Der erste Punkt, der eine
   Bedingung verletzt, beendet die Kette. Die Rueckfahrt reicht hoechstens so
   weit, wie die Kette nach hinten reicht.
2. **Flaeche** (Heck nur dorthin, wo das Gehaeuse war): Fuer jeden Schritt
   (``SCHRITT_M``) liegen fuenf Punkte der Heckkante in einem Gehaeuse-
   rechteck **einer Kettenlage**, um ``RAND_M`` vergroessert.

Nach einer Wende, nach mehr als etwa 3 Grad Drehen auf der Stelle oder aus
einem Bogen unter etwa 2 m Halbmesser bleibt deshalb keine Rueckfahrt
(Tabelle 2.2). Das ist gewollt und als Frage an den Projektinhaber
festgehalten (Rand und Strenge, Entscheidung 4.2): darum ist ``RAND_M`` eine
einzige benannte Konstante, aus der die Giergrenze hergeleitet ist.

Im Paket Annaeherung (KONZEPT 10.44) gilt statt der Kette die **Flaechenregel**
(``Spur.rueckweg_flaeche_m``). Sie prueft dieselben zwei Bedingungen, aber
direkt: Achse hoechstens ``RAND_M`` neben der eigenen Spur, Heckkante nur dort,
wo das Gehaeuse in den letzten ``SPUR_ALTER_S`` war. Die Kette verlangt dazu,
dass Amadeus schon vorwaerts gerade fuhr (jede Ecke hoechstens 8 mm neben
derselben Ecke der Spurlagen). An einer engen Tuer lenkt er vorher auf die
Mittellinie; in 127 nachgerechneten Klemmen davor liess die Kette 25-mal eine
Rueckfahrt zu, die Flaechenregel 117-mal (KONZEPT 2.50).

Aufnahmeregel (im Fahrtor durchgesetzt, hier nur angenommen): Spurpunkte
entstehen nur aus Vorwaertsfahrt in einer freigegebenen Raumfahrt bei
gueltiger Kennung der Stetigkeit; Drehen auf der Stelle erzeugt keinen.
Die Spur gilt nur innerhalb derselben Fahrt und derselben Epoche der
Stetigkeit (Entscheidung 2.7); das Fahrtor leert sie sonst.
"""

from collections import deque
import math
from typing import Optional, Sequence, Tuple

# Fussabdruck in base_link [m]: hinten, vorn, halbe Breite (footprint der
# lokalen Kostenkarte, nav2_params_real.yaml). Ein Vertragstest haelt das gleich.
HECK_M, BUG_M, HALBE_BREITE_M = 0.11, 0.31, 0.23
# Ein Mass fuer Achse und Heck: footprint_padding des Realprofils. Die
# Vorwaertsfahrt war gegen Laserpunkte mit Gehaeuse plus diesem Rand geprueft;
# fuer Niedriges gibt es diesen Nachweis nicht (Frage an den Projektinhaber,
# Entscheidung 4.2). Mit 0 bliebe praktisch nichts: 0,2 Grad Gierrauschen
# schwenkt die Heckecke bei 0,40 m schon um 1,8 mm aus.
RAND_M = 0.02
# Abstand zweier Spurpunkte (gleich dem Rand).
PUNKT_ABSTAND_M = 0.02
# Eine Zelle der lokalen Kostenkarte: fehlt mehr, ist die Spur nicht
# lueckenlos belegt, die Kette endet dort.
LUECKE_M = 0.05
# Schrittweite der Flaechenpruefung.
SCHRITT_M = 0.02
# Hoechstens so weit zurueck (KONZEPT 10.15, bestaetigt).
RUECK_MAX_M = 0.40
# Kuerzer loest die Rueckfahrt den Halt des Reglers nicht: Vorausschau des
# Reglers (0,10 m/s x 1,0 s) plus eine Zelle der lokalen Kostenkarte.
RUECK_MIN_M = 0.15
# Anhalteweg aus 0,05 m/s, vorlaeufig gerechnet (Entwurf 2.2: Latenz 0,65 cm,
# Bremsrampe des Glaetters im unguenstigen Fall 1,04 cm, halbe Bremszeit des
# Antriebs 0,25 cm, zusammen 1,9 cm). Endgueltig erst aus der Antriebsprobe
# rueckwaerts (Entwurf 3.9, Entscheidung 4.10).
ANHALTEWEG_M = 0.02
# Das Fahrtor oeffnet nur, wenn das Ziel (zulaessig minus zwei Anhaltewege)
# mindestens RUECK_MIN_M weit ist; darunter keine statt einer zu kurzen
# Rueckfahrt.
ZUL_MIN_M = RUECK_MIN_M + 2.0 * ANHALTEWEG_M
# Kein neuer freier Wert: Ein gerader Rueckweg der Mindestlaenge folgt einem
# Bogen nur, wenn der Bogen auf dieser Laenge hoechstens um diesen Winkel
# dreht (2 x Rand / Mindestlaenge, 0,267 rad). Sperrt Wende und Querlage.
GIER_GRENZE_RAD = 2.0 * RAND_M / RUECK_MIN_M
# Gemerkte Spur: 0,40 m Rueckfahrt + 0,42 m Gehaeuse + Reserve.
SPUR_LAENGE_M = 1.0
# "Eben befahren" (KONZEPT 10.15) braucht eine Zeit; die Spur altert auch im
# Stand (Entscheidung 4.8). Aus Profilwerten (ein Vertragstest rechnet nach):
# 0,40 m mit dem kleinsten geregelten Tempo (regulated_linear_scaling_min_speed
# 0,04 m/s, nav2_params_real.yaml) = 10 s, Frist des Reglers ohne Fortschritt
# (movement_time_allowance 10 s, nav2_raumfahrt.yaml), Dienstfrist des Baums
# (default_server_timeout 2 s, nav2_params_real.yaml) und 3 s fuer Stillstand
# und Befund.
SPUR_ALTER_S = 25.0
# Eine Umkehr der Spur (ein aelterer Punkt liegt weiter vorn als ein
# juengerer) beendet die Kette; so viel gilt als Rauschen der Odometrie.
UMKEHR_TOLERANZ_M = 0.001
# Punkte der Heckkante je Schritt (gegen 47 Punkte geprueft: Unterschied
# hoechstens ein Schritt).
HECK_PUNKTE = 5
# Antriebsprobe rueckwaerts (Entwurf 3.9, Entscheidung 4.10): Pfad des
# Archivs, das ANHALTEWEG_M und die Fristen belegt. K-6r (aufgebockt) und K-6s
# (am Boden, 19.12.2026): 0,389 m gerade zurueck mit 0,036 m/s, 2 mm Versatz,
# 0,5 Grad Drehung, beide Raeder liefen gleich an, Verzug 0,56 s, Nachlauf 7
# und 8 mm. None hiesse ausdruecklich "Probe nicht belegt"; dann startet die
# Raumfahrt Freikommen mit Antrieb nicht.
RUECKWAERTS_PROBE: Optional[str] = (
    'docs/handkartierung/archiv/20261219-k6s-zuruecksetzen-am-boden')

# Eckenabstand (Anlauf-Sicherung, KONZEPT 10.19 Befund und 10.20 b): Waehrend
# der Rueckfahrt liegt jede Ecke des Gehaeuses hoechstens
# freikommen_gleichlauf.ECKE_MAX_M neben derselben Ecke einer Spurlage (Linie
# durch die Ecke an der Startlage und an den eingefrorenen Kettenlagen;
# eckenabstand_m). auf_kette prueft Achse und Heckkante; laeuft ein Rad
# verzoegert an, schwenkt aber die Bugecke am weitesten aus (Hebel 0,31 m vor
# der Achse). Die Grenze (8,0 mm) ist aus Rand und Anhalteweg hergeleitet;
# bis zur Gegenpruefung F0 stand hier fest 15 mm, und das Gehaeuse kam nach
# dem Anhalten bis 27 mm hinaus.
GRUND_ECKE = 'ecke'

# Gruende, aus denen keine Rueckfahrt zulaessig ist (Stand des Fahrtors,
# Meldungen des mission_manager).
GRUND_KEINE_SPUR = 'keine_spur'
GRUND_SPUR_ZU_ALT = 'spur_zu_alt'
GRUND_SPUR_ZU_KURZ = 'spur_zu_kurz'
GRUND_LAGE_UNGUELTIG = 'lage_ungueltig'

Lage = Tuple[float, float, float]


def _endlich(*werte) -> bool:
    return all(
        not isinstance(wert, bool) and isinstance(wert, (int, float))
        and math.isfinite(wert) for wert in werte)


def wickeln(winkel: float) -> float:
    """Winkel nach (-pi, pi]."""
    return math.atan2(math.sin(winkel), math.cos(winkel))


def im_gehaeuse(px: float, py: float, lage: Sequence[float],
                rand_m: float = RAND_M) -> bool:
    """Punkt im Gehaeuserechteck der Lage (x, y, Gier), um rand_m vergroessert."""
    x, y, gier = lage
    dx, dy = px - x, py - y
    c, s = math.cos(gier), math.sin(gier)
    laengs, quer = c * dx + s * dy, -s * dx + c * dy
    return (-HECK_M - rand_m <= laengs <= BUG_M + rand_m
            and abs(quer) <= HALBE_BREITE_M + rand_m)


def heckpunkte(x: float, y: float, gier: float, zurueck_m: float,
               anzahl: int = HECK_PUNKTE) -> Tuple[Tuple[float, float], ...]:
    """Punkte der Heckkante (y von -0,23 bis 0,23), zurueck_m hinter der Lage."""
    if isinstance(anzahl, bool) or not isinstance(anzahl, int) or anzahl < 2:
        raise ValueError('anzahl muss eine ganze Zahl >= 2 sein')
    c, s = math.cos(gier), math.sin(gier)
    laengs = -HECK_M - zurueck_m
    punkte = []
    for i in range(anzahl):
        quer = -HALBE_BREITE_M + 2.0 * HALBE_BREITE_M * i / (anzahl - 1)
        punkte.append((x + c * laengs - s * quer, y + s * laengs + c * quer))
    return tuple(punkte)


def _abstand_strecke(px, py, ax, ay, bx, by) -> float:
    vx, vy = bx - ax, by - ay
    laenge2 = vx * vx + vy * vy
    t = 0.0 if laenge2 == 0.0 else max(
        0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / laenge2))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


def abstand_kettenlinie(kette: Sequence[Sequence[float]],
                        start: Sequence[float], x: float, y: float) -> float:
    """Abstand der Achse (x, y) von der Kettenlinie (Startlage, Kettenpunkte).

    Die Linie endet am aeltesten Kettenpunkt: dahinter waechst der Abstand.
    Ohne Kette: unendlich.
    """
    if not kette:
        return math.inf
    punkte = [(start[0], start[1])] + [(p[0], p[1]) for p in kette]
    return min(
        _abstand_strecke(x, y, *punkte[i], *punkte[i + 1])
        for i in range(len(punkte) - 1))


def auf_kette(kette: Sequence[Sequence[float]], start: Sequence[float],
              x: float, y: float, gier: float,
              rand_m: float = RAND_M) -> bool:
    """Liegt die jetzige Lage waehrend der Rueckfahrt noch auf der Kette?

    ``kette`` und ``start`` sind bei der Aktivierung eingefroren. Wahr nur,
    wenn die Achse hoechstens rand_m von der Kettenlinie liegt, die Gier
    hoechstens ``GIER_GRENZE_RAD`` von der Startlage abweicht und alle fuenf
    Heckpunkte in einem Kettenrechteck (plus rand_m) liegen. Weicht Amadeus
    beim Rueckwaertsfahren ab (Schwelle, ungleicher Lauf der Raeder), endet
    die Aktivierung. Unlesbares: falsch (fail-closed).
    """
    try:
        if not kette or len(start) != 3:
            return False
        if not _endlich(x, y, gier, *start):
            return False
        if abs(wickeln(gier - start[2])) > GIER_GRENZE_RAD:
            return False
        if abstand_kettenlinie(kette, start, x, y) > rand_m:
            return False
        return all(
            any(im_gehaeuse(px, py, glied, rand_m) for glied in kette)
            for px, py in heckpunkte(x, y, gier, 0.0))
    except (TypeError, ValueError, IndexError):
        return False


def ecken(x: float, y: float, gier: float) -> Tuple[Tuple[float, float], ...]:
    """Die vier Ecken des Gehaeuses (Fussabdruck ohne Polster) in der Lage.

    Reihenfolge: hinten links, hinten rechts, vorn links, vorn rechts.
    """
    c, s = math.cos(gier), math.sin(gier)
    return tuple(
        (x + c * laengs - s * quer, y + s * laengs + c * quer)
        for laengs, quer in ((-HECK_M, HALBE_BREITE_M), (-HECK_M, -HALBE_BREITE_M),
                             (BUG_M, HALBE_BREITE_M), (BUG_M, -HALBE_BREITE_M)))


def eckenabstand_m(kette: Sequence[Sequence[float]], start: Sequence[float],
                   x: float, y: float, gier: float) -> float:
    """Groesster Abstand einer Ecke von derselben Ecke der Spurlagen [m].

    Fuer jede Ecke: Abstand der Ecke in der jetzigen Lage von der Linie
    durch dieselbe Ecke an der Startlage und an den Kettenlagen (neu nach
    alt, wie bei der Aktivierung eingefroren); zurueck kommt der groesste.
    Ohne Kette oder bei Unlesbarem: unendlich (fail-closed).
    """
    try:
        if not kette or len(start) != 3 or not _endlich(x, y, gier, *start):
            return math.inf
        lagen = [tuple(start)] + [tuple(glied[:3]) for glied in kette]
        if not all(len(lage) == 3 and _endlich(*lage) for lage in lagen):
            return math.inf
        linien = [ecken(*lage) for lage in lagen]
        jetzt = ecken(x, y, gier)
        groesster = 0.0
        for i, (px, py) in enumerate(jetzt):
            punkte = [linie[i] for linie in linien]
            if len(punkte) == 1:
                abstand = math.hypot(px - punkte[0][0], py - punkte[0][1])
            else:
                abstand = min(
                    _abstand_strecke(px, py, *punkte[k], *punkte[k + 1])
                    for k in range(len(punkte) - 1))
            groesster = max(groesster, abstand)
        return groesster
    except (TypeError, ValueError, IndexError):
        return math.inf


class Spur:
    """Juengste Vorwaertsfahrt im Odometrierahmen (Punkte x, y, Gier, Zeit).

    Das Fahrtor nimmt nur Lagen aus Vorwaertsfahrt auf (Aufnahmeregel oben)
    und leert die Spur bei jedem Verwerfgrund mit ``leeren(grund)``.
    """

    def __init__(self, abstand_m: float = PUNKT_ABSTAND_M,
                 laenge_m: float = SPUR_LAENGE_M):
        if not (_endlich(abstand_m, laenge_m) and abstand_m > 0.0
                and laenge_m >= abstand_m):
            raise ValueError('abstand_m und laenge_m muessen endlich und > 0 sein')
        self._abstand = float(abstand_m)
        self._punkte = deque(maxlen=int(round(laenge_m / abstand_m)) + 1)
        self._juengste_zeit: Optional[float] = None
        self._letzter_grund = GRUND_KEINE_SPUR
        self._geleert_um: Optional[float] = None

    @property
    def leer(self) -> bool:
        return not self._punkte

    @property
    def punkte(self) -> Tuple[Tuple[float, float, float, float], ...]:
        return tuple(self._punkte)

    @property
    def juengste_zeit(self) -> Optional[float]:
        return self._juengste_zeit

    @property
    def letzter_grund(self) -> str:
        """Grund des letzten Leerens (vor der ersten Aufnahme keine_spur)."""
        return self._letzter_grund

    def aufnehmen(self, x: float, y: float, gier: float, zeit: float) -> bool:
        """Eine Lage aus Vorwaertsfahrt; nur endliche Werte, Zeit nie rueckwaerts.

        Ein Punkt kommt dazu, wenn er mindestens ``abstand_m`` vom juengsten
        liegt; die Zeit der juengsten Beobachtung zaehlt in jedem Fall.
        """
        if not _endlich(x, y, gier, zeit):
            return False
        if self._juengste_zeit is not None and zeit < self._juengste_zeit:
            self.leeren('zeit_rueckwaerts', zeit)
            return False
        if (not self._punkte or math.hypot(
                x - self._punkte[-1][0], y - self._punkte[-1][1])
                >= self._abstand - 1e-12):
            self._punkte.append((float(x), float(y), wickeln(gier), float(zeit)))
        self._juengste_zeit = float(zeit)
        return True

    def leeren(self, grund: str, zeit: Optional[float] = None) -> None:
        """Spur verwerfen und den Grund merken."""
        self._punkte.clear()
        self._juengste_zeit = None
        self._letzter_grund = str(grund)
        self._geleert_um = zeit

    def kette(self, x: float, y: float, gier: float,
              jetzt: float) -> Tuple[Tuple[Lage, ...], float, str]:
        """(Kettenlagen neu nach alt, Achsweg nach hinten, Grund).

        Grund leer, wenn eine Kette gebildet wurde (sie kann trotzdem leer
        sein); sonst keine_spur, spur_zu_alt oder lage_ungueltig.
        """
        if not self._punkte:
            return (), 0.0, GRUND_KEINE_SPUR
        if not _endlich(x, y, gier, jetzt):
            return (), 0.0, GRUND_LAGE_UNGUELTIG
        if not 0.0 <= jetzt - self._juengste_zeit <= SPUR_ALTER_S:
            return (), 0.0, GRUND_SPUR_ZU_ALT
        c, s = math.cos(gier), math.sin(gier)
        glieder = []
        vorher_laengs = RAND_M
        vorher_x, vorher_y = x, y
        achsweg = 0.0
        for px, py, pg, pt in reversed(self._punkte):
            # aeltere Punkte beenden nur die Kette
            if not 0.0 <= jetzt - pt <= SPUR_ALTER_S:
                break
            dx, dy = px - x, py - y
            laengs, quer = c * dx + s * dy, -s * dx + c * dy
            if laengs > RAND_M or abs(quer) > RAND_M:
                break
            if abs(wickeln(pg - gier)) > GIER_GRENZE_RAD:
                break
            if laengs > vorher_laengs + UMKEHR_TOLERANZ_M:
                break
            if math.hypot(px - vorher_x, py - vorher_y) > LUECKE_M:
                break
            glieder.append((px, py, pg))
            vorher_laengs = min(vorher_laengs, laengs)
            vorher_x, vorher_y = px, py
            achsweg = max(achsweg, -laengs)
        return tuple(glieder), achsweg, ''

    def rueckweg_m(self, x: float, y: float, gier: float, jetzt: float, *,
                   heck_punkte: int = HECK_PUNKTE,
                   ecke_max_m: Optional[float] = None
                   ) -> Tuple[float, str, Tuple[Lage, ...]]:
        """(zulaessig_m, Grund, Kette) fuer eine gerade Rueckfahrt aus (x, y, Gier).

        Unter ``ZUL_MIN_M`` ist nichts zulaessig (0, Grund spur_zu_kurz);
        hoechstens ``RUECK_MAX_M``. Grund leer heisst zulaessig.

        Mit ``ecke_max_m`` (das Fahrtor gibt freikommen_gleichlauf.ECKE_MAX_M)
        reicht die Rueckfahrt nur so weit, wie auf der geraden Rueckfahrt jede
        Ecke hoechstens so weit neben derselben Ecke der Spurlagen liegt
        (eckenabstand_m), wie das Fahrtor waehrend der Fahrt prueft. Sonst liess
        die Kette (Gier bis GIER_GRENZE_RAD) eine Strecke zu, die die
        Eckenpruefung dann abbrach, obwohl Amadeus gerade fuhr: nach einem
        Bogen liegt der Weg derselben Ecke neben der geraden Rueckfahrt
        (Befund der Freikommen-Reihe auf G4, 14.12.2026: zulaessig 0,36 m,
        Abbruch ecke nach 0,307 m mit 8,7 mm, Ausschwenken 0,0 mm). Nur
        strenger, nie lockerer; die Pruefung waehrend der Fahrt bleibt.
        """
        glieder, achsweg, grund = self.kette(x, y, gier, jetzt)
        if grund:
            return 0.0, grund, glieder
        if not glieder:
            return 0.0, GRUND_SPUR_ZU_KURZ, glieder
        grenze = min(RUECK_MAX_M, achsweg)
        c, s = math.cos(gier), math.sin(gier)
        bester = 0.0
        schritt = 1
        while schritt * SCHRITT_M <= grenze + 1e-9:
            zurueck = schritt * SCHRITT_M
            if not all(
                    any(im_gehaeuse(px, py, glied, RAND_M) for glied in glieder)
                    for px, py in heckpunkte(x, y, gier, zurueck, heck_punkte)):
                break
            if ecke_max_m is not None and not (eckenabstand_m(
                    glieder, (x, y, gier), x - c * zurueck, y - s * zurueck, gier)
                    <= ecke_max_m):
                break
            bester = zurueck
            schritt += 1
        if bester < ZUL_MIN_M - 1e-9:
            return 0.0, GRUND_SPUR_ZU_KURZ, glieder
        return bester, '', glieder

    def rueckweg_flaeche_m(self, x: float, y: float, gier: float, jetzt: float, *,
                           rand_m: float, min_m: float, max_m: float,
                           heck_punkte: int = HECK_PUNKTE
                           ) -> Tuple[float, str, Tuple[Lage, ...]]:
        """(zulaessig_m, Grund, Lagen des Rueckwegs) nach der Flaechenregel (Kopf).

        Gerade zurueck aus (x, y, Gier), so weit wie in jedem Schritt die Achse
        hoechstens ``RAND_M`` neben der lueckenlosen eigenen Spur liegt und alle
        Punkte der Heckkante hoechstens ``rand_m`` ausserhalb eines Gehaeuses
        liegen, das auf dieser Spur stand (die jetzige Lage zaehlt mit). Der
        Rest des Gehaeuses kommt bei gerader Rueckfahrt nur dorthin, wo es
        jetzt schon steht. Unter ``min_m`` nichts (0, spur_zu_kurz),
        hoechstens ``max_m``. Die Lagen des Rueckwegs (jetzige zuerst, dann
        gerade nach hinten) sind fuer ``auf_kette`` und ``eckenabstand_m``
        waehrend der Fahrt.
        """
        if not self._punkte:
            return 0.0, GRUND_KEINE_SPUR, ()
        if not _endlich(x, y, gier, jetzt):
            return 0.0, GRUND_LAGE_UNGUELTIG, ()
        if not 0.0 <= jetzt - self._juengste_zeit <= SPUR_ALTER_S:
            return 0.0, GRUND_SPUR_ZU_ALT, ()
        lagen = [(float(x), float(y), float(gier))]
        for px, py, pg, pt in reversed(self._punkte):
            if (not 0.0 <= jetzt - pt <= SPUR_ALTER_S
                    or math.hypot(px - lagen[-1][0], py - lagen[-1][1]) > LUECKE_M):
                break
            lagen.append((px, py, pg))
        c, s = math.cos(gier), math.sin(gier)
        rueckweg = [lagen[0]]
        while len(rueckweg) * SCHRITT_M <= max_m + 1e-9:
            zurueck = len(rueckweg) * SCHRITT_M
            ax, ay = x - c * zurueck, y - s * zurueck
            if len(lagen) < 2 or min(
                    _abstand_strecke(ax, ay, a[0], a[1], b[0], b[1])
                    for a, b in zip(lagen, lagen[1:])) > RAND_M:
                break
            if not all(
                    any(im_gehaeuse(px, py, lage, rand_m) for lage in lagen)
                    for px, py in heckpunkte(x, y, gier, zurueck, heck_punkte)):
                break
            rueckweg.append((ax, ay, float(gier)))
        zulaessig = (len(rueckweg) - 1) * SCHRITT_M
        if zulaessig < min_m - 1e-9:
            return 0.0, GRUND_SPUR_ZU_KURZ, ()
        return zulaessig, '', tuple(rueckweg)

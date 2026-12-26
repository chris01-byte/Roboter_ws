"""Einparken vor engen Türen (KONZEPT 10.32). Regel ohne ROS.

Gemessen (Prüfbericht 5.10): Kommt Amadeus mittig und gerade vor einer engen
Tür an, fährt er fast immer durch; er kommt aber fast nie so an, auch nicht,
wenn der Weg gerade durch die Tür geplant ist. Der Regler zielt 0,40 m voraus
und schneidet die Ecke vor der Tür ab. Darum fährt er hier in Etappen:

1. **Bis zum Parkpunkt:** auf der Achse der Engstelle, mit Platz zum Drehen.
   Der Weg endet dort, darum zieht ihn keine Ecke vorzeitig zur Tür. Der
   letzte Wegpunkt liegt um die Zieltoleranz des Reglers hinter dem
   Parkpunkt, in Ankunftsrichtung (der Regler hält an, sobald er so nah ist)
   und zeigt entlang der Achse: Dort dreht der Regler auf der Stelle zur Tür.
2. **Gerade hindurch:** vom Parkpunkt auf der Achse bis hinter die
   Engstelle, dann wieder der Planer (bis zum nächsten Parkpunkt oder zum
   Ziel).

Der Knoten ``tuerweg_planer`` (Betriebsart ``einparken``) fragt den Planer,
gibt dessen Weg an diese Regel und setzt die Teilstücke zusammen. Der Baum
fährt Etappe um Etappe, bis Amadeus am echten Ziel steht.

Grundsätze wie beim Türweg (``robot_navigation.tuerweg``):

- **Nur die gespeicherte Karte bestimmt, was eine Engstelle ist.**
- **Im Zweifel der Weg des Planers.** Eingeparkt wird nur, wenn am Parkpunkt
  frei ist, was Amadeus beim Drehen zur Tür überstreicht (gespeicherte Karte
  und neue Hindernisse der aktuellen Kostenkarte), und die gerade Strecke
  durch die Engstelle frei ist.
- **Allgemein (KONZEPT 10.14):** kein Wert einer Wohnung; jede Grenze nennt
  ihren Grund aus Amadeus' Maßen, dem Regler oder dem Kollisionsmonitor.

Was diese Regel nicht tut: Sie sendet keinen Fahrbefehl und ändert keine
Schutzprüfung. Regler, Fahrtor und Kollisionsmonitor prüfen jede Etappe wie
jede andere Fahrt.
"""
from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from robot_navigation import tuerweg
from robot_navigation.tuerweg import Gitter

Punkt = Tuple[float, float]

# --- Grenzen und ihr Grund -----------------------------------------------------
# Eingeparkt wird vor Engstellen unter dieser lichten Breite: Amadeus ist mit
# Polster 2 x KONTUR_HALB_M = 0,50 m breit; darunter bleiben je Seite weniger
# als 0,15 m. Schräg oder versetzt kam er dort meist nicht durch, ab 0,78 m
# fast immer (Prüfbericht 5.10).
SPIEL_JE_SEITE_M = 0.15
BREITE_MAX_M = 2 * tuerweg.KONTUR_HALB_M + 2 * SPIEL_JE_SEITE_M

# Drehkreis am Parkpunkt: Der weiteste Punkt, der sich beim Drehen auf der
# Stelle bewegt, ist die Ecke des Haltebereichs vorn des Kollisionsmonitors
# (x bis 0,43 m, y +-0,25 m: 0,497 m vom Drehpunkt; die Kontur selbst reicht
# 0,39 m). Läge dort beim Drehen eine Wand, hielte der Kollisionsmonitor
# Amadeus mitten in der Drehung an. Dazu Laserrauschen wie beim Türweg.
# Ein Vertragstest hält die Ecke am Kollisionsmonitor fest.
HALTEBEREICH_ECKE_M = (0.43, 0.25)
DREH_RADIUS_M = math.hypot(*HALTEBEREICH_ECKE_M) + tuerweg.LASER_RAUSCHEN_M

# Was sich beim Drehen auf der Stelle wirklich bewegt (K-6q, KONZEPT 2.38,
# 10.34): ein Rechteck um den Drehpunkt, nach vorn bis zum Ende des
# Haltebereichs (0,43 m), nach hinten nur bis zur gepolsterten Kontur (0,11 m
# + 0,02 m), je Seite 0,25 m. Der volle Kreis mit DREH_RADIUS_M verlangt
# rundum 0,53 m, also gut 1,10 m Breite; das Rechteck braucht quer zur Tür
# etwa 0,85 m und neben der Achse nur dort Platz, wo es beim Drehen von der
# Ankunftsrichtung zur Achse entlangstreicht. Vor Türen mit einem offenen
# Türblatt oder einem Möbel neben der Öffnung fand der Kreis nie einen
# Parkpunkt. Geprüft wird der Winkelbereich von der Ankunft bis zur Achse,
# auf dem kurzen Weg (so dreht der Regler). Am Anfang um SEKTOR_RAND_RAD
# weiter: Bei der Ankunft blickt Amadeus nicht genau entlang des letzten
# Wegstücks. Am Ende um SEKTOR_RAND_ZIEL_RAD weiter: Der Regler hört in seiner
# Drehtoleranz auf (0,15 rad im Einparken), dazu etwas Nachlauf. Ab
# SEKTOR_VOLL_RAD ist die Drehrichtung nicht sicher; dann und ohne bekannte
# Ankunftsrichtung gilt der volle Kreis.
DREH_VORN_M = HALTEBEREICH_ECKE_M[0]
DREH_HINTEN_M = 0.11 + 0.02
DREH_HALB_M = HALTEBEREICH_ECKE_M[1]
SEKTOR_RAND_RAD = math.radians(20.0)
SEKTOR_RAND_ZIEL_RAD = math.radians(10.0)
SEKTOR_SCHRITT_RAD = math.radians(2.0)
SEKTOR_VOLL_RAD = math.radians(150.0)

# Kontur vorn ab dem Drehpunkt mit Polster (0,31 m + 0,02 m): so weit muss
# hinter dem letzten Wegpunkt frei sein, wenn der Regler ihn als Ziel prüft.
KONTUR_VORN_M = 0.33


@dataclass(frozen=True)
class Drehform:
    """Was beim Drehen auf der Stelle frei sein muss: ein Rechteck um den Drehpunkt
    (vorn, hinten, je Seite halb) und für den vollen Kreis dessen weiteste Ecke plus
    Laserrauschen (radius). name: 'haltebereich' oder 'kontur'."""
    name: str
    vorn: float
    hinten: float
    halb: float

    @property
    def radius(self) -> float:
        return math.hypot(self.vorn, self.halb) + tuerweg.LASER_RAUSCHEN_M


# Heute: Der Kollisionsmonitor hält mit dem Haltebereich vorn (bis 0,43 m) jede
# Bewegung an, auch das Drehen; also muss beim Drehen der Haltebereich frei bleiben.
DREHFORM_HALTEBEREICH = Drehform('haltebereich', DREH_VORN_M, DREH_HINTEN_M, DREH_HALB_M)
# Paket Annäherung (KONZEPT 10.40, Schalter annaeherung): Der Kollisionsmonitor bremst
# nur, was die gepolsterte Kontur in ein Hindernis führt (Aktion approach); einen
# Haltebereich vor ihr gibt es nicht. Beim Drehen muss dann nur die gepolsterte
# Kontur frei bleiben: vorn 0,33 m, hinten 0,13 m, je Seite 0,25 m (Kreis 0,41 m
# plus Laserrauschen statt 0,50 m plus Laserrauschen).
DREHFORM_KONTUR = Drehform('kontur', KONTUR_VORN_M, DREH_HINTEN_M, tuerweg.KONTUR_HALB_M)

# Punkt hinter der Engstelle im Paket Annäherung: Statt eines Felds außerhalb der
# Aufblähung (tuerweg.VORLAUF_KOSTEN_MAX, etwa 0,45 m Abstand zu allem) genügt, dass
# die gepolsterte Kontur dort entlang der Achse frei steht und der Planer dort einen
# Weg beginnen kann: Kosten unter „im Umkreis“ (Kostenkarte 99 = inscribed).
DAHINTER_KOSTEN_MAX_KONTUR = 98
# Und er liegt bevorzugt dort, wo Amadeus wieder Platz hat (KONZEPT 2.46): Danach
# übernimmt der Regler FollowPath, prüft die gepolsterte Kontur selbst gegen die Felder der
# Kostenkarte und biegt ab; im engen Gang (etwa neben einem Wandstück hinter der Tür)
# bräche er ab. Platz heißt: Amadeus kann sich dort frei drehen (platz_bei mindestens der
# Kreis von DREHFORM_KONTUR), am Punkt und dort, wo der Regler um die Zieltoleranz früher
# anhält. Gesucht ab tuerweg.VORLAUF_M hinter dem Rand bis DAHINTER_WEIT_M, solange die
# gerade Strecke ab der Engstelle frei ist; sonst wie ohne diese Bedingung.
DAHINTER_WEIT_M = 1.20
ZIEL_TOLERANZ_M = 0.15          # xy_goal_tolerance im Realprofil (ein Test hält sie gleich)

# Paket Annäherung, Mittellinie des Durchgangs (KONZEPT 2.46): Eine enge Tür mit einer
# Laibung oder einem Wandstück daneben ist ein kurzer Gang. Die Mitte seiner engsten Stelle
# ist dann nicht die beste gerade Linie hindurch (Simulation auf der Karte der
# Laborwohnung: an drei von vier Durchfahrten zweier enger Türen streifte die Kontur auf
# der Achse ein Wandstück, mit 1 bis 5 cm Versatz nicht). Gesucht wird die Linie quer zur
# Achse in Schritten von VERSATZ_SCHRITT_M, höchstens so weit, wie die Engstelle breiter ist
# als die gepolsterte Kontur.
VERSATZ_SCHRITT_M = 0.01
# Aus dem Laser (Knoten tuerweg_planer, gerade Strecke): je Seite der Linie mindestens so
# viele Punkte im Gang, sonst misst der Laser den Gang nicht; die gemessene Mitte höchstens
# so weit neben der Linie der Karte: Ortung und Wände der Karte weichen um einige
# Zentimeter ab (gemessen 2 bis 7 cm); rutscht er an einer Schwelle zur Seite, merken es
# die Räder nicht, und die Ortung liegt noch einmal so weit daneben (Simulation, 6 cm
# gerutscht: 16 cm). Eine andere Tür ist das nie: Eine Lücke, durch die Amadeus passt, ist
# breiter als 0,50 m. Diese Grenze gilt für die Mitte, nicht für die Ränder der
# Lücke: Gesucht wird bis LASER_FENSTER_M neben der Linie der Karte, also um den
# Spielraum der breitesten Engstelle weiter, vor der eingeparkt wird. Mit der Grenze an den
# Rändern (bis K-6w) fiel die Messung gerade dann weg, wenn die Tür breiter war als auf der
# Karte oder die Ortung daneben lag, und Amadeus fuhr auf der Linie der Karte auf die Zarge
# zu (KONZEPT 2.49).
LASER_PUNKTE_JE_SEITE_MIN = 3
LASER_VERSATZ_MAX_M = 0.20
LASER_FENSTER_M = LASER_VERSATZ_MAX_M + SPIEL_JE_SEITE_M
# Auf der gemessenen Linie gilt der Laser, nicht die Karte (KONZEPT 10.44): Liegt die Ortung
# daneben oder ist die Tür breiter als auf der Karte, streift die Linie die Zarge der Karte,
# obwohl der Laser die Lücke frei misst, und die wirkliche Zarge sähe wie ein neues
# Hindernis aus. Als neu gilt dort deshalb erst, was weiter als so von jeder Wand der Karte
# liegt (Grenze der Mitte wie oben); eine Person in der Tür liegt darüber.
NEU_AN_DER_LINIE_M = LASER_VERSATZ_MAX_M
# Ob in der Tür etwas steht, sagt am sichersten ihre gemessene Breite (Klasse Lichte); die
# Ortung spielt dabei keine Rolle. An 27 leeren Türen dreier Grundrisse maß der Laser sie am
# Parkpunkt höchstens 6 cm schmaler als die Karte und auf der ganzen Anfahrt höchstens 6 cm
# schmaler als am Parkpunkt (KONZEPT 2.50). Mehr als LICHTE_SCHMALER_M schmaler heißt: Dort
# steht etwas, etwa eine Person an der Zarge; dann wartet er. Passt er noch hindurch und
# bleibt es LICHTE_FRIST_S so, gilt die Tür, wie sie jetzt ist. Passt er nicht mehr hindurch,
# wartet er ohne Frist (an leeren Türen kam das nie vor). Breiter als LICHTE_BREITER_M über
# der Karte misst der Laser nicht die Tür (jemand davor verdeckt eine Zarge): keine Messung.
LICHTE_SCHMALER_M = 0.08
LICHTE_FRIST_S = 20.0
LICHTE_BREITER_M = 0.12
# Gründe, aus denen der Laser die Mittellinie nicht misst (Protokoll des Knotens)
MESSUNG_PUNKTE = 'zu wenig Laserpunkte neben der Linie'
MESSUNG_KEINE_LUECKE = 'keine Lücke, durch die die Kontur passt'
MESSUNG_OFFEN = 'kein enger Gang'
MESSUNG_WEIT = 'Mitte zu weit neben der Karte'
MESSUNG_BREIT = 'breiter als die Tür'
# Erst auf die Linie, dann gerade hindurch: Steht Amadeus mehr als ANSETZ_AB_M neben der
# Linie, führt der Weg über ANSETZ_M auf sie (wie der Vorausblick des Reglers „Gerade“).
ANSETZ_M = 0.20
ANSETZ_AB_M = 0.015
# Im Durchgang: gegenlenken oder gerade weiter (KONZEPT 10.44)? Rutscht er an der Schwelle
# zur Seite, muss er sofort gegenlenken. Dabei dreht er sich, und was hinter der Achse liegt,
# schwenkt zur nahen Zarge (Heck der Kontur, 8 Grad: 1,8 cm). Solange die Zarge noch neben
# dem Bug liegt, macht das nichts, danach klemmt es. Darum rechnet er mit den Laserpunkten
# nach, wie viel Luft die Kontur dabei behält (luft_entlang), und lenkt so weit, wie
# LUFT_GENUG_M bleiben (so viel rauscht der Laser etwa), sonst so weit, wie am meisten bleibt.
# Ab GEGENLENKEN_AB_M zielt er doppelt so weit, wie er daneben steht: Unter 6 Grad dreht der
# Regler „Gerade“ nicht auf der Stelle, und das sind bei 20 cm Vorausblick 2 cm; einfach
# gezielt, lenkte er bei 1 bis 2 cm kaum. Ist er zurück, zielt er wieder auf die Mitte.
# Im Rechenmodell (KONZEPT 2.50, Tür 9 cm breiter als die Kontur) kam er bei 4 cm Rutschen in
# der Tür so zu 88 bis 100 % durch, einfach gezielt zu 35 bis 85, geradeaus zu 5 bis 65.
GEGENLENKEN_AB_M = 0.01
GEGENLENKEN_FAKTOR = 2.0
LUFT_GENUG_M = 0.01
LUFT_ANTEILE = (1.0, 0.75, 0.5, 0.25, 0.0)
LUFT_GLEICH_M = 0.001
LUFT_SCHRITT_M = 0.02
LUFT_SCHRITT_RAD = math.radians(2.0)
# So viele Laserpunkte in der Kontur lässt der Kollisionsmonitor im Stand zu (max_points 3:
# ab dem dritten hält er)
LUFT_PUNKTE_FREI = 2

# Klemme auf der geraden Strecke (Paket Annäherung mit Zurücksetzen, KONZEPT 10.44): Danach
# setzt Amadeus versetzt neu an, weg von der Seite, an der er anstieß. Fuhr er dieselbe
# Linie noch einmal, half das Zurücksetzen im Rechenmodell kaum (59 auf 59 bis 69 %),
# versetzt dagegen viel (auf 82 bis 100 %). Gezählt werden Laserpunkte in der gepolsterten
# Kontur und bis KLEMME_VORAUS_M vor ihr; versetzt wird um so viel, dass die Kontur dort
# vorbeikäme, je Klemme 1 bis 4 cm, zusammen höchstens 8 cm, und nie weiter als bis
# KLEMME_RAND_M an den Rand der gemessenen Lücke. Liegt auf beiden Seiten mehr als der
# größte Versatz im Weg, steht etwas quer davor: dann kein Versatz.
KLEMME_VORAUS_M = 0.05
KLEMME_VERSATZ_MIN_M = 0.01
KLEMME_VERSATZ_MAX_M = 0.04
KLEMME_VERSATZ_GESAMT_M = 0.08
KLEMME_RAND_M = 0.01

# Paket Annäherung: Durch Engstellen, die laut Karte schmaler sind als so, fährt Amadeus nur
# gerade auf der Mittellinie (Regler „Gerade“), nicht auf dem Weg des Planers mit dem
# normalen Regler. Mit dem kam er in der Simulation durch Türen von 0,66 m nie und durch
# 0,69 m 4-mal von 10, ab 0,72 m durch jede erreichte (KONZEPT 2.28, 2.32); in K-6w stand
# er so mit 2 und 5 cm Luft gerade in der Küchentür und fuhr nicht weiter (2.49).
# Findet die Regel keinen Parkpunkt, nennt der Befund dort eine Sperre (SPERRE_*).
NUR_GERADE_M = 0.72
# Es liegt an etwas, das nicht zur Karte gehört (etwa einer Person neben der Tür): warten.
SPERRE_NEUES = 'neues_hindernis'
# Amadeus steht selbst zu nah: Der Knoten entscheidet, ob es von hier gerade weitergeht
# (ab_hier), sonst ob er zu einem Parkpunkt weiter weg fährt.
SPERRE_NAH = 'zu_nah'
# Was die Regel nah am Start tut (Parameter nah): wie bisher (nur ein Parkpunkt, der nicht
# hinter Amadeus liegt), die Sperre melden, oder jeden Parkpunkt nehmen.
NAH_FEST, NAH_MELDEN, NAH_FREI = 'fest', 'melden', 'frei'
# Schon in der Tür oder dicht davor: von hier gerade hindurch, wenn er höchstens so schräg
# zur Achse steht (darüber dreht auch der normale Regler auf der Stelle,
# rotate_to_heading_min_angle 0,35 rad) und mit dem Gehäuse in die gemessene Lücke passt
# (sie ist mit der gepolsterten Kontur gerechnet: höchstens das Polster daneben).
AB_HIER_RAD = 0.35
AB_HIER_RAND_M = 0.02

# Tiefe des Parkpunkts vor der Mitte der Engstelle (entlang der Achse):
# mindestens so weit, dass die Kontur (0,39 m Drehkreis) aus dem Rahmen ist;
# höchstens TIEFE_WEIT_M vor dem Rand der Engstelle: ein offenes Türblatt
# steht bis etwa 1,0 m in den Raum (übliche Türblätter bis 1,01 m), davor
# braucht der Haltebereich beim Drehen 0,43 m und etwas Rand. Die Suche endet
# früher, sobald der Streifen der Kontur zwischen Punkt und Engstelle die
# gespeicherte Karte streift (dann läge der Punkt hinter einer Wand, in einem
# anderen Raum). Gesucht wird in Schritten des Kartenrasters; genommen wird
# der Punkt mit dem meisten Platz, bei Gleichstand der nähere.
TIEFE_MIN_M = 0.30
TIEFE_WEIT_M = 1.50
TIEFE_SCHRITT_M = 0.025

# Ankunftsrichtung, solange der Weg zum Parkpunkt noch nicht geplant ist:
# geschätzt aus dem Weg des Planers, von dem Punkt, der so weit vor dem
# Parkpunkt liegt. Der Knoten prüft mit der tatsächlichen Ankunft nach.
ANKUNFT_SCHAETZ_M = 0.60

# Ankunftsrichtung: aus dem letzten Stück des Wegs zum Parkpunkt.
ANKUNFT_STUECK_M = 0.30

# Start nah an der Tür (näher als tuerweg.ABSTAND_MIN_M): eingeparkt wird nur,
# wenn Amadeus davor steht, nicht im Rahmen (mindestens TIEFE_MIN_M vor der
# Mitte) und nicht weit seitlich (höchstens tuerweg.QUER_MAX_M); der Parkpunkt
# liegt dann nie hinter ihm (sonst müsste er wenden).

GRUND_BREIT = 'breit genug ohne Einparken'
GRUND_NAH = tuerweg.GRUND_NAH
GRUND_DICHT = tuerweg.GRUND_DICHT
GRUND_KEIN_PARKPUNKT = 'kein Platz zum Drehen davor'
GRUND_DAHINTER = 'kein freier Punkt dahinter'
GRUND_KARTE = tuerweg.GRUND_KARTE
GRUND_BELEGT = tuerweg.GRUND_BELEGT
GRUND_AUSGESCHLOSSEN = 'Ankunft am Parkpunkt nicht frei'
# Unterwegs neu nachsehen (KONZEPT 10.48): Ging das Einparken vor einer Tuer nur von der
# Stelle aus nicht, an der der Weg entstand, prueft der Knoten waehrend der Fahrt wieder.
# Sonst faehrt der normale Regler bis dicht vor die Tuer und steht dort fest (in der
# Simulation bis zu drei Minuten).
NACHSEHEN_GRUENDE = (GRUND_AUSGESCHLOSSEN, GRUND_KEIN_PARKPUNKT)
NACHSEHEN_WEG_M = 0.30          # so weit gefahren seit dem letzten Plan
NACHSEHEN_AB_M = 1.0            # naeher an der Tuer nicht mehr: dort muesste er zurueck


def platz_bei(karte: Gitter, neu: Gitter, punkt: Punkt) -> float:
    """Platz um den Punkt: Abstand vom Punkt selbst zum nächsten belegten Feld der
    gespeicherten Karte oder neuen Hindernis, bis zu dessen Rand (Mitte minus
    halbes Feld; an einer Wand längs des Rasters genau). Gesucht wird bis
    UMKREIS_MAX_M; nichts darin: so viel. Außerhalb der Karte: 0."""
    x, y = punkt
    platz = tuerweg.UMKREIS_MAX_M
    for g in (karte, neu):
        mitten = g.belegte_mitten_um(x, y, tuerweg.UMKREIS_MAX_M)
        if mitten is None:
            return 0.0
        dx, dy = mitten
        if len(dx):
            platz = min(platz, float(np.hypot(dx, dy).min()) - g.aufl / 2)
    return platz


def _winkel(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def drehung_frei(karte: Gitter, neu: Gitter, punkt: Punkt, gier_von: Optional[float],
                 gier_nach: float, form: Drehform = DREHFORM_HALTEBEREICH) -> bool:
    """Ist frei, was Amadeus überstreicht, wenn er am Punkt von gier_von auf dem
    kurzen Weg nach gier_nach dreht (Rechteck der Drehform, am Anfang um
    SEKTOR_RAND_RAD, am Ende um SEKTOR_RAND_ZIEL_RAD weiter)? Ohne gier_von
    oder ab SEKTOR_VOLL_RAD: der volle Kreis (form.radius). Rand:
    Laserrauschen und ein halbes Feld."""
    delta = None if gier_von is None else _winkel(gier_nach - gier_von)
    if delta is None or abs(delta) >= SEKTOR_VOLL_RAD:
        return platz_bei(karte, neu, punkt) >= form.radius
    # Drehung nach links (delta >= 0): Anfang unten, Ziel oben; nach rechts umgekehrt
    if delta >= 0.0:
        lo, hi = -SEKTOR_RAND_RAD, delta + SEKTOR_RAND_ZIEL_RAD
    else:
        lo, hi = delta - SEKTOR_RAND_ZIEL_RAD, SEKTOR_RAND_RAD
    schritte = int(math.ceil((hi - lo) / SEKTOR_SCHRITT_RAD)) + 1
    blicke = gier_von + np.linspace(lo, hi, schritte)
    return rechteck_frei(karte, neu, punkt, blicke, form)


def rechteck_frei(karte: Gitter, neu: Gitter, punkt: Punkt, blicke, form: Drehform,
                  rauschen: float = tuerweg.LASER_RAUSCHEN_M) -> bool:
    """Liegt bei keinem der Blicke (Gier, Feld) ein belegtes Feld der gespeicherten
    Karte oder ein neues Hindernis im Rechteck der Drehform um den Punkt? Rand:
    rauschen und ein halbes Feld."""
    blicke = np.atleast_1d(np.asarray(blicke, dtype=float))
    c, s = np.cos(blicke)[:, None], np.sin(blicke)[:, None]
    for g in (karte, neu):
        rand = rauschen + g.aufl / 2
        mitten = g.belegte_mitten_um(punkt[0], punkt[1], form.radius + g.aufl)
        if mitten is None:
            return False
        dx, dy = mitten
        if not len(dx):
            continue
        vor = dx[None, :] * c + dy[None, :] * s          # im Rahmen von Amadeus
        quer = -dx[None, :] * s + dy[None, :] * c
        drin = ((vor <= form.vorn + rand) & (vor >= -form.hinten - rand)
                & (np.abs(quer) <= form.halb + rand))
        if bool(drin.any()):
            return False
    return True


def dahinter_kontur(kosten: Gitter, karte: Gitter, neu: Gitter, mitte: Punkt, achse: Punkt,
                    ausdehnung: float, toleranz: float = ZIEL_TOLERANZ_M) -> Optional[Punkt]:
    """Paket Annäherung: Punkt auf der Achse hinter der Engstelle (achse zeigt in
    Fahrrichtung), an dem die gepolsterte Kontur mit Blick entlang der Achse frei
    steht (rechteck_frei mit DREHFORM_KONTUR, ohne Drehung) und der Planer einen Weg
    beginnen kann (Kosten höchstens DAHINTER_KOSTEN_MAX_KONTUR, gespeicherte Karte
    frei). Bevorzugt der erste ab tuerweg.VORLAUF_M hinter dem Rand nach außen (bis
    DAHINTER_WEIT_M), an dem Amadeus wieder Platz hat (DAHINTER_WEIT_M, Kopf); sonst
    tuerweg.VORLAUF_M hinter dem Rand und näher bis tuerweg.VORLAUF_MIN_M. Sonst None."""
    gier = gier_der_achse(achse)

    def bei(a):
        return mitte[0] + a * achse[0], mitte[1] + a * achse[1]

    def steht(a):
        x, y = bei(a)
        return (0 <= kosten.wert(x, y) <= DAHINTER_KOSTEN_MAX_KONTUR
                and not bool(karte.belegt_bei(x, y))
                and rechteck_frei(karte, neu, (x, y), gier, DREHFORM_KONTUR, rauschen=0.0))

    def platz(a):
        return all(platz_bei(karte, neu, bei(b)) >= DREHFORM_KONTUR.radius
                   for b in (a - toleranz, a))

    rand = bei(ausdehnung)
    a = ausdehnung + tuerweg.VORLAUF_M
    while a <= ausdehnung + DAHINTER_WEIT_M + 1e-9:
        # nur so weit, wie die gerade Strecke ab der Engstelle frei ist (sonst liegt
        # dahinter eine Wand oder ein Hindernis)
        if not (tuerweg.kontur_frei(karte, rand, bei(a))
                and tuerweg.kontur_frei(neu, rand, bei(a))):
            break
        if steht(a) and platz(a):
            return bei(a)
        a += tuerweg.VORLAUF_SCHRITT_M
    a = ausdehnung + tuerweg.VORLAUF_M
    while a >= ausdehnung + tuerweg.VORLAUF_MIN_M - 1e-9:
        if steht(a):
            return bei(a)
        a -= tuerweg.VORLAUF_SCHRITT_M
    return None


def versetzt(mitte: Punkt, achse: Punkt, versatz: float) -> Punkt:
    """Punkt um versatz quer zur Achse neben der Mitte (links der Fahrrichtung positiv)."""
    return mitte[0] - versatz * achse[1], mitte[1] + versatz * achse[0]


def durchgang_bereich(vor: float, hinter: float) -> Tuple[float, float]:
    """(davor, dahinter) entlang der Achse ab der Mitte der Engstelle: was die gepolsterte
    Kontur beim geraden Durchfahren überstreicht, vom nächsten möglichen Parkpunkt
    (TIEFE_MIN_M vor der Mitte, Heck DREH_HINTEN_M dahinter) bis zum nächsten möglichen
    Punkt hinter der Engstelle (tuerweg.VORLAUF_MIN_M hinter ihrem Rand, Kontur vorn
    KONTUR_VORN_M davor)."""
    return (max(TIEFE_MIN_M, vor) + DREH_HINTEN_M,
            hinter + tuerweg.VORLAUF_MIN_M + KONTUR_VORN_M)


def durchgang_versaetze(karte: Gitter, mitte: Punkt, achse: Punkt, vor: float,
                        hinter: float, breite: float) -> List[float]:
    """Paket Annäherung: seitliche Versätze der Achse, der beste zuerst.

    Frei ist ein Versatz, wenn der Streifen der Kontur (tuerweg.kontur_frei) auf der
    versetzten Linie über den ganzen Durchgang (durchgang_bereich) frei ist. Der beste ist
    die Mitte des breitesten freien Bereichs (gleich weit von beiden Seiten); danach die
    übrigen freien nach dem Abstand zu ihr, zuletzt die nicht freien (die Etappe prüft
    jeden noch einmal). Gesucht höchstens so weit, wie die Engstelle breiter ist als die
    Kontur; ohne Spielraum nur 0."""
    k_max = int(math.floor(max(0.0, breite / 2 - tuerweg.KONTUR_HALB_M) / VERSATZ_SCHRITT_M
                           + 1e-9))
    kandidaten = [k * VERSATZ_SCHRITT_M for k in range(-k_max, k_max + 1)]
    davor, dahinter = durchgang_bereich(vor, hinter)
    frei = []
    for d in kandidaten:
        m = versetzt(mitte, achse, d)
        a = (m[0] - davor * achse[0], m[1] - davor * achse[1])
        b = (m[0] + dahinter * achse[0], m[1] + dahinter * achse[1])
        frei.append(tuerweg.kontur_frei(karte, a, b))
    # breitester zusammenhängender freier Bereich
    beste, i = None, 0
    while i < len(kandidaten):
        if not frei[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(kandidaten) and frei[j + 1]:
            j += 1
        if beste is None or j - i > beste[1] - beste[0]:
            beste = (i, j)
        i = j + 1
    mitte_frei = 0.0 if beste is None else (kandidaten[beste[0]] + kandidaten[beste[1]]) / 2
    return [d for _f, _a, _b, d in sorted(
        (not f, round(abs(d - mitte_frei), 9), round(abs(d), 9), d)
        for d, f in zip(kandidaten, frei))]


def versatz_aus_punkten(punkte, mitte: Punkt, achse: Punkt, vor: float, hinter: float,
                        bezug: float = 0.0, halb: float = tuerweg.KONTUR_HALB_M,
                        befund: Optional[Dict] = None,
                        breite: Optional[float] = None) -> Optional[Tuple[float, float]]:
    """Paket Annäherung: freier Bereich (unten, oben) der seitlichen Versätze der Achse nach
    Laserpunkten (im Rahmen der Karte).

    Ein Punkt im Durchgang (durchgang_bereich) an der Querlage q sperrt die Versätze
    zwischen q - halb und q + halb. Gesucht bis LASER_FENSTER_M neben ``bezug`` (der Linie
    der Karte); genommen wird die Lücke, in der ``bezug`` liegt, sonst die nächste. None,
    wenn auf einer Seite der Linie weniger als LASER_PUNKTE_JE_SEITE_MIN Punkte im
    Durchgang liegen, wenn keine Lücke bleibt, wenn die Lücke nur an der Grenze der Suche
    endet (dann misst der Laser keinen engen Gang), wenn ihre Mitte mehr als
    LASER_VERSATZ_MAX_M neben ``bezug`` liegt oder wenn sie mehr als LICHTE_BREITER_M
    breiter ist als die Tür der Karte (``breite``). In ``befund`` steht dann der Grund
    (``messung``, MESSUNG_*)."""
    def nicht(grund):
        if befund is not None:
            befund['messung'] = grund

    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    if p.size == 0:
        return nicht(MESSUNG_PUNKTE)
    davor, dahinter = durchgang_bereich(vor, hinter)
    dx, dy = p[:, 0] - mitte[0], p[:, 1] - mitte[1]
    laengs = dx * achse[0] + dy * achse[1]
    quer = -dx * achse[1] + dy * achse[0]
    unten, oben = bezug - LASER_FENSTER_M, bezug + LASER_FENSTER_M
    nah = np.abs(quer - bezug) < LASER_FENSTER_M + halb
    im = (laengs >= -davor) & (laengs <= dahinter) & nah
    q = quer[im]
    if int((q > bezug).sum()) < LASER_PUNKTE_JE_SEITE_MIN or \
            int((q < bezug).sum()) < LASER_PUNKTE_JE_SEITE_MIN:
        return nicht(MESSUNG_PUNKTE)
    luecken, a = [], unten
    for s0, s1 in sorted(zip(q - halb, q + halb)):
        if s1 <= a:
            continue
        if s0 > a:
            luecken.append((a, min(s0, oben)))
        a = max(a, s1)
        if a >= oben:
            break
    if a < oben:
        luecken.append((a, oben))
    luecken = [(x, y) for x, y in luecken if y > x]
    if not luecken:
        return nicht(MESSUNG_KEINE_LUECKE)
    luecke = min(luecken, key=lambda lu: 0.0 if lu[0] <= bezug <= lu[1]
                 else min(abs(bezug - lu[0]), abs(bezug - lu[1])))
    if luecke[0] <= unten or luecke[1] >= oben:
        return nicht(MESSUNG_OFFEN)
    if abs((luecke[0] + luecke[1]) / 2 - bezug) > LASER_VERSATZ_MAX_M:
        return nicht(MESSUNG_WEIT)
    if breite is not None and luecke[1] - luecke[0] + 2 * halb > breite + LICHTE_BREITER_M:
        return nicht(MESSUNG_BREIT)
    return luecke


class Lichte:
    """Steht in einer Tür etwas, das nicht dorthin gehört? Nach den gemessenen Breiten ihrer
    Lücke während einer Anfahrt (Kopf der Konstanten LICHTE_*).

    ``schmaler``: Er wartet. ``etwas_da``: Dort steht etwas, auch wenn er nach der Frist
    trotzdem fährt; dann ist ein Halt des Kollisionsmonitors keine Klemme, und er setzt nicht
    zurück. Verglichen wird mit der breitesten Lücke dieser Anfahrt, bis zur ersten mit der
    Tür der Karte: So fällt auch auf, wer schon dasteht. Gemerkt wird nur vor der Mitte der
    Tür (dahinter misst der Laser sie bis 9 cm zu breit)."""

    def __init__(self, breite: float):
        self._karte = float(breite) - 2 * tuerweg.KONTUR_HALB_M
        self._gilt: Optional[float] = None       # breiteste Lücke; nach der Frist neu
        self._leer: Optional[float] = None       # breiteste Lücke, ohne Frist
        self._seit: Optional[float] = None       # seit wann schmaler
        self.schmaler = False
        self.etwas_da = False

    def messung(self, luecke: Optional[Sequence[float]], jetzt: float, laengs: float) -> None:
        """Eine Messung: die Lücke (unten, oben) oder None, wenn die Kontur durch keine mehr
        passt; ``laengs``: Lage entlang der Achse ab der Mitte (negativ: davor)."""
        if self._seit is None:
            self._seit = jetzt
        if luecke is None:
            self.schmaler = self.etwas_da = True
            return
        weit = float(luecke[1] - luecke[0])
        self.etwas_da = weit < (self._karte if self._leer is None
                                else self._leer) - LICHTE_SCHMALER_M
        self.schmaler = weit < (self._karte if self._gilt is None
                                else self._gilt) - LICHTE_SCHMALER_M
        if self.schmaler:
            if jetzt - self._seit <= LICHTE_FRIST_S:
                return
            self.schmaler, self._gilt = False, weit
        self._seit = None
        if laengs <= 0.0:
            self._gilt = weit if self._gilt is None else max(self._gilt, weit)
            if not self.etwas_da:
                self._leer = weit if self._leer is None else max(self._leer, weit)

    def ohne_messung(self) -> None:
        """Der Laser sieht die Tür gerade nicht: kein Grund zu warten; was er zuletzt sah,
        bleibt gemerkt."""
        self.schmaler = False


def klemme_versatz(punkte) -> float:
    """Paket Annäherung: Nach einer Klemme so weit neben der bisherigen Linie neu ansetzen
    (links positiv, in Metern). ``punkte``: Laserpunkte im Rahmen des Roboters. 0 ohne
    klare Seite (KLEMME_*)."""
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    halb = tuerweg.KONTUR_HALB_M
    x, y = p[:, 0], p[:, 1]
    nah = (x > -DREH_HINTEN_M) & (x < KONTUR_VORN_M + KLEMME_VORAUS_M) & (np.abs(y) < halb)
    ueber = []
    for seite in (y[nah & (y > 0.0)], -y[nah & (y < 0.0)]):
        ueber.append(halb - float(seite.min()) if len(seite) >= LASER_PUNKTE_JE_SEITE_MIN
                     else 0.0)
    links, rechts = ueber
    if links == rechts or min(links, rechts) > KLEMME_VERSATZ_MAX_M:
        return 0.0
    weit = min(KLEMME_VERSATZ_MAX_M, max(KLEMME_VERSATZ_MIN_M, max(links, rechts)))
    return -weit if links > rechts else weit


def linie_versetzt(mitte: float, zusatz: float,
                   luecke: Optional[Sequence[float]] = None) -> float:
    """Versatz der Linie nach einer Klemme: ``zusatz`` neben der Mitte, höchstens bis
    KLEMME_RAND_M an den Rand der gemessenen Lücke (unten, oben)."""
    if not zusatz:
        return mitte
    ziel = mitte + zusatz
    if luecke is None:
        return ziel
    unten, oben = luecke[0] + KLEMME_RAND_M, luecke[1] - KLEMME_RAND_M
    return mitte if unten > oben else min(max(ziel, unten), oben)


def im_durchgang(laengs: float, vor: float) -> bool:
    """Ragt die gepolsterte Kontur vorn schon in die Engstelle? ``laengs``: Lage entlang der
    Achse ab ihrer Mitte, ``vor``: so weit davor beginnt sie."""
    return laengs + KONTUR_VORN_M >= -vor


def linie_ecken(jetzt: Punkt, linie: Punkt, achse: Punkt, ende_laengs: float) -> List[Punkt]:
    """Paket Annäherung: Ecken des Wegs der geraden Etappe. Steht Amadeus mehr als
    ANSETZ_AB_M neben der Linie (durch ``linie`` entlang der Achse), führt der Weg zuerst
    über ANSETZ_M auf sie, dann auf ihr bis ``ende_laengs`` (entlang der Achse ab
    ``linie``); sonst gleich gerade zum Ende."""
    dx, dy = jetzt[0] - linie[0], jetzt[1] - linie[1]
    laengs = dx * achse[0] + dy * achse[1]
    quer = -dx * achse[1] + dy * achse[0]
    ende = (linie[0] + ende_laengs * achse[0], linie[1] + ende_laengs * achse[1])
    if abs(quer) <= ANSETZ_AB_M or laengs + ANSETZ_M >= ende_laengs:
        return [tuple(jetzt), ende]
    auf = laengs + ANSETZ_M
    return [tuple(jetzt), (linie[0] + auf * achse[0], linie[1] + auf * achse[1]), ende]


def luft_entlang(punkte, gier_achse: float, quer: float, bis: float) -> float:
    """So viel Luft behält die gepolsterte Kontur zu den Laserpunkten, wenn Amadeus von hier
    auf die Linie ``quer`` neben sich (links positiv) lenkt und ``bis`` weit entlang der
    Achse fährt (Ecken aus linie_ecken; an jeder dreht er auf der Stelle, wie es der Regler
    „Gerade“ ab 6 Grad tut). ``punkte`` im Rahmen des Roboters, ``gier_achse``: Richtung der
    Achse darin. Wie beim Kollisionsmonitor zählen LUFT_PUNKTE_FREI Punkte nicht. Negativ: So
    tief liegen die übrigen in der Kontur."""
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    p = p[np.hypot(p[:, 0], p[:, 1]) <= abs(quer) + bis + 0.6]
    if len(p) <= LUFT_PUNKTE_FREI:
        return math.inf
    ex, ey = math.cos(gier_achse), math.sin(gier_achse)
    ecken = linie_ecken((0.0, 0.0), (-quer * ey, quer * ex), (ex, ey), bis)
    lagen, gier = [(0.0, 0.0, 0.0)], 0.0
    for (ax, ay), (bx, by) in zip(ecken, ecken[1:]):
        soll = math.atan2(by - ay, bx - ax)
        dreh = _winkel(soll - gier)
        n = max(1, int(math.ceil(abs(dreh) / LUFT_SCHRITT_RAD)))
        lagen += [(ax, ay, gier + dreh * k / n) for k in range(1, n + 1)]
        weit = math.hypot(bx - ax, by - ay)
        n = max(1, int(math.ceil(weit / LUFT_SCHRITT_M)))
        lagen += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n, soll)
                  for k in range(1, n + 1)]
        gier = soll
    wenigste = math.inf
    for x, y, g in lagen:
        c, s = math.cos(g), math.sin(g)
        dx, dy = p[:, 0] - x, p[:, 1] - y
        vor, seit = c * dx + s * dy, -s * dx + c * dy
        ausserhalb = np.maximum(np.maximum(vor - KONTUR_VORN_M, -DREH_HINTEN_M - vor),
                                np.abs(seit) - tuerweg.KONTUR_HALB_M)
        wenigste = min(wenigste, float(np.partition(ausserhalb, LUFT_PUNKTE_FREI)[
            LUFT_PUNKTE_FREI]))
    return wenigste


def quer_im_durchgang(punkte, gier_achse: float, quer: float, bis: float) -> float:
    """So weit zur Seite (links positiv) lenkt Amadeus im Durchgang, wenn die Mitte ``quer``
    neben ihm liegt: ab GEGENLENKEN_AB_M doppelt so weit. Davon den größten Teil
    (LUFT_ANTEILE), bei dem die Kontur LUFT_GENUG_M Luft behält; gibt es keinen, den mit der
    meisten Luft."""
    if abs(quer) >= GEGENLENKEN_AB_M:
        quer = GEGENLENKEN_FAKTOR * quer
    bester, beste = quer, -math.inf
    for anteil in LUFT_ANTEILE:
        luft = luft_entlang(punkte, gier_achse, anteil * quer, bis)
        if luft >= LUFT_GENUG_M:
            return anteil * quer
        if luft > beste + LUFT_GLEICH_M:
            bester, beste = anteil * quer, luft
    return bester


def punkte_der_ecken(ecken: Sequence[Punkt]) -> List[Punkt]:
    """Punkte (tuerweg.gerade) entlang der Stücke zwischen den Ecken."""
    punkte: List[Punkt] = []
    for a, b in zip(ecken, ecken[1:]):
        stueck = tuerweg.gerade(a, b)
        punkte += stueck if not punkte else stueck[1:]
    return punkte


def gerade_auf_linie(jetzt: Punkt, linie: Punkt, achse: Punkt, ende_laengs: float) -> List[Punkt]:
    """Paket Annäherung: Punkte des Wegs der geraden Etappe entlang linie_ecken."""
    return punkte_der_ecken(linie_ecken(jetzt, linie, achse, ende_laengs))


def linie_frei(karte: Gitter, neu: Gitter, ecken: Sequence[Punkt]) -> Optional[str]:
    """None, wenn der Streifen der Kontur entlang aller Stücke frei ist (gerade_frei)."""
    for a, b in zip(ecken, ecken[1:]):
        grund = gerade_frei(karte, neu, a, b)
        if grund is not None:
            return grund
    return None


def linie_ohne_neues(neu: Gitter, mitte: Punkt, achse: Punkt, versatz: float, von: float,
                     bis: float) -> bool:
    """Paket Annäherung: Liegt im Streifen der Kontur um die Linie (``versatz`` neben der
    Mitte des Durchgangs) nichts Neues, zwischen den Lagen ``von`` und ``bis`` entlang der
    Achse ab der Mitte?"""
    if bis <= von:
        return True
    x, y = versetzt(mitte, achse, versatz)
    a, b = ((x + s * achse[0], y + s * achse[1]) for s in (von, bis))
    return tuerweg.kontur_frei(neu, a, b)


def ankunft_geschaetzt(weg: Sequence[Punkt], weg_m: float, punkt: Punkt) -> Optional[float]:
    """Blickrichtung, mit der Amadeus voraussichtlich am Punkt ankommt: vom Weg des
    Planers her, von der Stelle ANKUNFT_SCHAETZ_M vor dem Punkt (weg_m: Lage des
    Punkts auf dem Weg). None, wenn der Weg dafür zu kurz ist."""
    p = tuerweg.neu_abtasten(weg)
    if len(p) < 2:
        return None
    bogen = np.concatenate([[0.0], np.cumsum([math.hypot(b[0] - a[0], b[1] - a[1])
                                              for a, b in zip(p, p[1:])])])
    k = int(np.searchsorted(bogen, max(0.0, weg_m - ANKUNFT_SCHAETZ_M)))
    k = min(k, len(p) - 1)
    dx, dy = punkt[0] - p[k][0], punkt[1] - p[k][1]
    if math.hypot(dx, dy) < ANKUNFT_STUECK_M:
        return None
    return math.atan2(dy, dx)


def parkpunkt(karte: Gitter, neu: Gitter, mitte: Punkt, achse: Punkt, vor: float,
              tiefe_max: Optional[float] = None, weg: Optional[Sequence[Punkt]] = None,
              weg_m: float = 0.0, befund: Optional[Dict] = None,
              gier_ankunft: Optional[float] = None,
              form: Drehform = DREHFORM_HALTEBEREICH) -> Optional[Punkt]:
    """Parkpunkt vor der Engstelle auf der Achse (achse zeigt in Fahrrichtung):
    der mit dem meisten Platz, an dem die Drehung von der Ankunft zur Achse frei
    ist (drehung_frei; ohne weg der volle Kreis), höchstens TIEFE_WEIT_M vor dem
    Rand der Engstelle und höchstens tiefe_max vor der Mitte; sonst None. In
    befund steht dann, wie viel Platz der beste geprüfte Punkt hatte (platz_m).
    gier_ankunft: die tatsächliche Ankunftsrichtung aus einem schon geplanten
    Weg (der Knoten prüft nach); sonst wird sie je Punkt aus weg geschätzt."""
    gier_achse = gier_der_achse(achse)
    beste, beste_platz, meist = None, -1.0, 0.0
    t = max(TIEFE_MIN_M, vor)
    ende = vor + TIEFE_WEIT_M if tiefe_max is None else min(tiefe_max, vor + TIEFE_WEIT_M)
    rand = (mitte[0] - vor * achse[0], mitte[1] - vor * achse[1])
    while t <= ende + 1e-9:
        p = (mitte[0] - t * achse[0], mitte[1] - t * achse[1])
        if t > vor and not tuerweg.kontur_frei(karte, p, rand):
            break                                   # dahinter liegt eine Wand
        platz = platz_bei(karte, neu, p)
        meist = max(meist, platz)
        gier_an = (gier_ankunft if gier_ankunft is not None
                   else None if weg is None else ankunft_geschaetzt(weg, weg_m - t, p))
        if platz > beste_platz + 1e-9 and drehung_frei(karte, neu, p, gier_an, gier_achse,
                                                       form):
            beste, beste_platz = p, platz
        t += TIEFE_SCHRITT_M
    if beste is None and befund is not None:
        befund['platz_m'] = round(meist, 2)
    return beste


def gerade_frei(karte: Gitter, neu: Gitter, a: Punkt, b: Punkt) -> Optional[str]:
    """None, wenn der Streifen der Kontur von a nach b frei ist; sonst der Grund."""
    if not tuerweg.kontur_frei(karte, a, b):
        return GRUND_KARTE
    if not tuerweg.kontur_frei(neu, a, b):
        return GRUND_BELEGT
    return None


def ankunft(punkte: Sequence[Punkt], gier: float) -> Punkt:
    """Ankunftsrichtung am Ende des Wegs (Einheitsvektor) aus seinem letzten
    Stück; ist der Weg kürzer als ein Raster, die Blickrichtung (gier)."""
    ende = punkte[-1]
    for p in reversed(punkte[:-1]):
        d = math.hypot(ende[0] - p[0], ende[1] - p[1])
        if d >= ANKUNFT_STUECK_M:
            return ((ende[0] - p[0]) / d, (ende[1] - p[1]) / d)
    if len(punkte) >= 2:
        p = punkte[0]
        d = math.hypot(ende[0] - p[0], ende[1] - p[1])
        if d >= tuerweg.SCHRITT_M:
            return ((ende[0] - p[0]) / d, (ende[1] - p[1]) / d)
    return (math.cos(gier), math.sin(gier))


def zielpunkt(park: Punkt, richtung: Punkt, toleranz: float) -> Punkt:
    """Letzter Wegpunkt der Etappe: um die Zieltoleranz des Reglers hinter dem
    Parkpunkt. Der Regler hält an, sobald er näher als die Toleranz ist, also
    am Parkpunkt, und dreht dort zur Blickrichtung des letzten Wegpunkts."""
    return (park[0] + toleranz * richtung[0], park[1] + toleranz * richtung[1])


def ankunft_frei(karte: Gitter, neu: Gitter, park: Punkt, richtung: Punkt,
                 toleranz: float) -> bool:
    """Ist vom Parkpunkt in Ankunftsrichtung frei bis zur Kontur vorn am letzten
    Wegpunkt? Der Regler prüft die Kontur bis dorthin."""
    ende = zielpunkt(park, richtung, toleranz + KONTUR_VORN_M)
    return gerade_frei(karte, neu, park, ende) is None


def ankunft_ohne_neues_frei(karte: Gitter, neu: Gitter, park: Dict, richtung: Punkt,
                            toleranz: float, form: Drehform) -> bool:
    """Wäre die Ankunft am Parkpunkt (weiter in Ankunftsrichtung, Drehung zur Achse) ohne die
    neuen Hindernisse frei?"""
    leer = _leer(neu)
    return (ankunft_frei(karte, leer, park['park'], richtung, toleranz)
            and drehung_frei(karte, leer, park['park'], math.atan2(richtung[1], richtung[0]),
                             gier_der_achse(park['achse']), form))


# Steckt die Drehung am Parkpunkt fest (etwa weil der Kollisionsmonitor hält) und
# steht Amadeus still, gilt die Etappe auch mit größerem Restwinkel als erledigt,
# solange der Regler danach nicht auf der Stelle drehen müsste
# (rotate_to_heading_min_angle 0,35 rad im Realprofil, mit Rand): Er fährt dann
# mit einem Bogen auf die gerade Strecke.
GIER_OHNE_DREHEN_RAD = 0.30


def ist_geparkt(lage: Tuple[float, float, float], ziel_etappe: Punkt, gier_achse: float,
                toleranz_xy: float, toleranz_gier: float, rand: float = 0.05) -> bool:
    """Hat der Regler die Etappe zum Parkpunkt beendet? Gleicher Bereich wie seine
    Zielprüfung (Abstand zum letzten Wegpunkt, Winkel zur Achse), mit Rand."""
    x, y, gier = lage
    weit = math.hypot(x - ziel_etappe[0], y - ziel_etappe[1])
    winkel = abs((gier - gier_achse + math.pi) % (2 * math.pi) - math.pi)
    return weit <= toleranz_xy + rand and winkel <= toleranz_gier + rand


# Noch auf der geraden Strecke vom Parkpunkt (oder Haltepunkt) durch die Tür: so weit
# neben der Achse und so weit hinter dem Parkpunkt (Zieltoleranz des Reglers mit Rand);
# ab HINDURCH_ENDE_M vor dem Punkt dahinter gilt die Strecke als gefahren.
HINDURCH_RAND_M = 0.30
HINDURCH_ENDE_M = 0.05


def noch_hindurch(punkt: Punkt, park: Dict) -> bool:
    """Ist Amadeus noch auf der geraden Strecke vom Parkpunkt durch die Tür (park wie
    von einparken_plan): zwischen Parkpunkt (bis HINDURCH_RAND_M dahinter) und dem Punkt
    hinter der Tür, höchstens HINDURCH_RAND_M neben der Achse? Dann geht es bei neuer
    Planung von hier gerade weiter, nicht zurück zum Parkpunkt."""
    ax, ay = park['achse']
    px, py = park['park']
    dx, dy = punkt[0] - px, punkt[1] - py
    laengs = dx * ax + dy * ay
    quer = abs(dx * ay - dy * ax)
    ende = (park['hinter'][0] - px) * ax + (park['hinter'][1] - py) * ay
    return -HINDURCH_RAND_M <= laengs < ende - HINDURCH_ENDE_M and quer <= HINDURCH_RAND_M


def an_der_mitte_vorbei(punkt: Punkt, park: Dict, weit: float = 0.0) -> bool:
    """Ist Amadeus auf der geraden Strecke durch die Tür (noch_hindurch) mindestens ``weit``
    hinter ihrer Mitte? Dann beginnt sein Weg hinter der engsten Stelle, und die Tür fehlt
    darauf; das Heck steckt aber noch im Rahmen."""
    (mx, my), (ax, ay) = park['mitte'], park['achse']
    return noch_hindurch(punkt, park) and (punkt[0] - mx) * ax + (punkt[1] - my) * ay >= weit


def _engstellen_zusammengefasst(karte: Gitter, weg: Sequence[Punkt]):
    """Engstellen wie beim Türweg; dicht folgende in einer Linie als eine, und
    die Nummern derer, die dann noch dicht folgen."""
    alle = []
    for st in tuerweg.engstellen(karte, weg):
        if alle and tuerweg.dicht_folgend(alle[-1], st):
            eine = tuerweg.zusammenfassen(alle[-1], st)
            if eine is not None:
                alle[-1] = eine
                continue
        alle.append(st)
    dicht = set()
    for k in range(len(alle) - 1):
        if tuerweg.dicht_folgend(alle[k], alle[k + 1]):
            dicht.update((k, k + 1))
    return alle, dicht


def _nah(a: Punkt, b: Punkt, grenze: float = tuerweg.ABSTAND_MIN_M) -> bool:
    return math.hypot(a[0] - b[0], a[1] - b[1]) < grenze


def vor_der_tuer(start: Punkt, mitte: Punkt, achse: Punkt) -> Optional[float]:
    """Tiefe des Starts vor der Mitte (entlang der Achse), wenn er davor steht:
    mindestens TIEFE_MIN_M davor und höchstens tuerweg.QUER_MAX_M seitlich;
    sonst None (im Rahmen, dahinter oder daneben)."""
    dx, dy = start[0] - mitte[0], start[1] - mitte[1]
    tiefe = -(dx * achse[0] + dy * achse[1])
    quer = abs(dx * achse[1] - dy * achse[0])
    if tiefe >= TIEFE_MIN_M and quer <= tuerweg.QUER_MAX_M:
        return tiefe
    return None


def _leer(g: Gitter) -> Gitter:
    """Gitter mit denselben Maßen ohne ein belegtes Feld."""
    hoehe, breite = g.d.shape
    return Gitter(np.zeros(hoehe * breite, dtype=np.int16), breite, hoehe, g.aufl, g.ox, g.oy,
                  belegt_ab=100)


def _loesung(karte: Gitter, kosten: Gitter, neu: Gitter, st: Dict, tiefe_max: Optional[float],
             weg: Sequence[Punkt], gier_ankunft: Optional[float], form: Drehform):
    """Parkpunkt und Punkt dahinter für eine Engstelle: (Grund oder None, Parkpunkt, Punkt
    dahinter, Versatz der Achse, was der Befund bei einem Grund dazu nennt)."""
    m = st['mitte']
    kontur = form.name == DREHFORM_KONTUR.name
    # Paket Annäherung: die Mittellinie des Durchgangs (beste zuerst); sonst nur die
    # Mitte der engsten Stelle. Gelingt keine, gilt der Befund ohne Versatz.
    versaetze = (durchgang_versaetze(karte, m, st['achse'], st['vor'], st['hinter'],
                                     st['breite']) if kontur else [0.0])
    ergebnisse = {}
    for versatz in versaetze:
        mm = versetzt(m, st['achse'], versatz)
        e: Dict = {}
        park = parkpunkt(karte, neu, mm, st['achse'], st['vor'], tiefe_max, weg, st['weg_m'],
                         e, gier_ankunft, form)
        if kontur:
            hinter = dahinter_kontur(kosten, karte, neu, mm, st['achse'], st['hinter'])
        else:
            hinter = tuerweg.vorlaufpunkt(kosten, karte, mm, st['achse'], 1.0, st['hinter'])
        if park is None:
            grund = GRUND_KEIN_PARKPUNKT
        elif hinter is None:
            grund = GRUND_DAHINTER
        else:
            grund = gerade_frei(karte, neu, park, hinter)
        if grund is None:
            return None, park, hinter, versatz, {}
        ergebnisse[versatz] = (grund, e)
    # keiner gelingt: Grund und Platz wie an der Mitte der engsten Stelle (der Versatz 0 ist
    # immer dabei)
    grund, e = ergebnisse[0.0]
    return grund, None, None, 0.0, e


def sperre(befund: Sequence[Dict]) -> Optional[Dict]:
    """Die Engstelle des Befunds, vor der die Regel eine Sperre nennt (SPERRE_*), sonst
    None. Es ist immer die letzte: Dahinter sucht die Regel nicht weiter."""
    return befund[-1] if befund and befund[-1].get('sperre') else None


# An einer engen Tür (Zurücksetzen, KONZEPT 10.44): so weit vor und hinter ihrer Mitte und so
# weit neben ihrer Achse; weiter weg klemmt er nicht an ihr.
AN_DER_TUER_VOR_M = 1.10
AN_DER_TUER_HINTER_M = 0.60
AN_DER_TUER_QUER_M = 0.45


def an_enger_tuer(lage: Sequence[float], befund: Sequence[Dict]) -> bool:
    """Steht Amadeus an einer Tür seines Wegs, die schmaler ist als NUR_GERADE_M (``befund``
    von einparken_plan)?"""
    for e in befund:
        if e['breite_m'] >= NUR_GERADE_M:
            continue
        (mx, my), (ax, ay) = e['mitte'], e['achse']
        dx, dy = lage[0] - mx, lage[1] - my
        if (-AN_DER_TUER_VOR_M <= dx * ax + dy * ay <= AN_DER_TUER_HINTER_M
                and abs(dx * ay - dy * ax) <= AN_DER_TUER_QUER_M):
            return True
    return False


# So weit vor seiner Front darf nichts Neues stehen, damit er zurücksetzt
NEUES_VORAUS_M = 0.35


def neues_voraus(neu: Gitter, lage: Sequence[float]) -> bool:
    """Steht vor Amadeus (Streifen der Kontur in Blickrichtung, ab seiner Achse bis
    NEUES_VORAUS_M vor die Front) etwas, das nicht zur Karte gehört, etwa eine Person?"""
    weit = KONTUR_VORN_M + NEUES_VORAUS_M
    x, y, g = lage
    return not tuerweg.kontur_frei(neu, (x, y), (x + weit * math.cos(g), y + weit * math.sin(g)))


def im_rahmen(lage: Sequence[float], st: Dict) -> bool:
    """Steht Amadeus im Rahmen der Engstelle (st: mitte, achse, breite), also weniger als
    TIEFE_MIN_M vor ihrer Mitte oder dahinter und zwischen ihren Seiten? Dort kann er nicht
    wenden, um noch einmal davor einzuparken."""
    dx, dy = lage[0] - st['mitte'][0], lage[1] - st['mitte'][1]
    ax, ay = st['achse']
    return bool(dx * ax + dy * ay > -TIEFE_MIN_M
                and abs(dx * ay - dy * ax) <= st['breite'] / 2)


def ab_hier(karte: Gitter, kosten: Gitter, weg: Sequence[Punkt],
            lage: Tuple[float, float, float], ziel: Punkt) -> Optional[Dict]:
    """Paket Annäherung: Steht Amadeus schon in einer engen Tür seines Wegs (schmaler als
    NUR_GERADE_M) oder so dicht davor, dass er nicht mehr einparkt, und blickt höchstens
    AB_HIER_RAD schräg zu ihrer Achse, geht es von hier gerade hindurch: Beschreibung wie
    park von einparken_plan mit der jetzigen Lage als Parkpunkt. Sonst None. Ob er zwischen
    den Seiten des Durchgangs steht, misst der Knoten mit dem Laser (in_der_luecke)."""
    neu = tuerweg.neue_hindernisse(kosten, karte)
    alle, dicht = _engstellen_zusammengefasst(karte, weg)
    for k, st in enumerate(alle):
        m, achse = st['mitte'], st['achse']
        if (st['breite'] >= NUR_GERADE_M or k in dicht or _nah(m, ziel)
                or not _nah(m, lage[:2])):
            continue
        if abs(_winkel(lage[2] - gier_der_achse(achse))) > AB_HIER_RAD:
            return None
        for versatz in durchgang_versaetze(karte, m, achse, st['vor'], st['hinter'],
                                           st['breite']):
            mm = versetzt(m, achse, versatz)
            hinter = dahinter_kontur(kosten, karte, neu, mm, achse, st['hinter'])
            if hinter is not None:
                return {'park': (float(lage[0]), float(lage[1])), 'achse': tuple(achse),
                        'mitte': mm, 'breite': st['breite'], 'hinter': hinter,
                        'mitte_karte': m, 'versatz': versatz, 'vor_m': st['vor'],
                        'hinter_m': st['hinter']}
        return None
    return None


def in_der_luecke(lage: Sequence[float], park: Dict, luecke: Sequence[float]) -> bool:
    """Passt Amadeus dort, wo er quer zur Achse steht, gerade durch die gemessene Lücke
    (versatz_aus_punkten), höchstens AB_HIER_RAND_M daneben?"""
    m, (ax, ay) = park['mitte_karte'], park['achse']
    quer = -(lage[0] - m[0]) * ay + (lage[1] - m[1]) * ax
    return bool(luecke[0] - AB_HIER_RAND_M <= quer <= luecke[1] + AB_HIER_RAND_M)


def einparken_plan(karte: Gitter, kosten: Gitter, weg: Sequence[Punkt], start: Punkt,
                   ziel: Punkt, geparkt: Optional[Dict] = None,
                   ausschliessen: Sequence[Punkt] = (), unterwegs: Optional[Punkt] = None,
                   gier_ankunft: Optional[float] = None, haltepunkte: Sequence[Dict] = (),
                   durchfahrten: Sequence[Dict] = (), form: Drehform = DREHFORM_HALTEBEREICH,
                   nah: str = NAH_FEST):
    """Teilstücke der nächsten Etappe und, was dabei entschieden wurde.

    Rückgabe (teile, befund, park). teile ist eine Liste aus ('planer', von,
    nach) und ('gerade', von, nach); von = None heißt jetzige Lage, nach = None
    heißt Fahrziel. Endet die Etappe an einem Parkpunkt, beschreibt park ihn
    (Parkpunkt, Achse, Mitte, Breite, Punkt dahinter); das letzte Teilstück
    führt dann zum Parkpunkt, den letzten Wegpunkt setzt der Knoten
    (zielpunkt, mit der tatsächlichen Ankunftsrichtung). Ohne Etappe und ohne
    Einparken ist teile None: Der Weg des Planers bleibt.

    geparkt: der Parkpunkt, an dem Amadeus die vorige Etappe beendet hat
    (park der vorigen Etappe); dann geht es von hier gerade durch diese
    Engstelle, mit DREHFORM_KONTUR auch dann noch, wenn er an ihrer Mitte schon
    vorbei ist (an_der_mitte_vorbei). ausschliessen: Mitten von Engstellen, vor
    denen nicht eingeparkt wird (der Knoten fand die Ankunft nicht frei).

    Nah am Start wird nur eingeparkt, wenn Amadeus vor der Tür steht
    (vor_der_tuer), mit dem Parkpunkt nie hinter ihm. Außer für die Tür, zu
    deren Parkpunkt er schon fährt (unterwegs: ihre Mitte; der Knoten plant neu,
    etwa weil der Weg kurz versperrt war): Dort bleibt der Parkpunkt der mit dem
    meisten Platz. Sonst rückte er mit jedem neuen Plan näher an die Tür, bis
    der Platz zum Drehen nur noch knapp reichte.

    gier_ankunft: Mit dieser Blickrichtung kam der schon geplante Weg am
    Parkpunkt an (der Knoten fand die Drehung von dort nicht frei); die Suche
    rechnet dann mit ihr statt mit der Schätzung aus dem Weg.

    haltepunkte (KONZEPT 10.35): vom Menschen gesetzte Punkte mit Blickrichtung
    (haltepunkt.laden). Blickt einer auf eine Engstelle des Wegs (haltepunkt.
    zuordnen), endet die Etappe dort statt am Parkpunkt der Regel, auch vor
    Engstellen ab BREITE_MAX_M und dicht folgenden; mit einem Wendepunkt
    (haltepunkt.einfahrt) führt das letzte Stück gerade auf ihn zu. Taugt er
    gerade nicht (haltepunkt.etappe), gilt für diese Engstelle die Regel, und der
    Befund nennt den Grund (haltepunkt_grund).

    durchfahrten (KONZEPT 10.37): angelernte Wege (durchfahrt.laden). Führt einer durch
    eine Engstelle des Wegs (durchfahrt.zuordnen), endet die Etappe an seinem Anfang;
    park trägt dann den Weg (``weg``) und die Kennung (``durchfahrt``), und den Weg
    hindurch setzt der Knoten als eigene Etappe. Eine Durchfahrt geht dem Haltepunkt
    vor. Taugt sie gerade nicht (durchfahrt.etappe), gelten Haltepunkt und Regel, und
    der Befund nennt den Grund (durchfahrt_grund).

    form: was beim Drehen am Parkpunkt frei sein muss (DREHFORM_HALTEBEREICH heute,
    DREHFORM_KONTUR im Paket Annäherung); mit DREHFORM_KONTUR gilt auch für den Punkt
    hinter der Engstelle die gepolsterte Kontur (dahinter_kontur) statt der
    Aufblähung.

    Mit DREHFORM_KONTUR gehört eine Engstelle unter NUR_GERADE_M nicht dem normalen Regler.
    Gelingt das Einparken dort nicht, endet die Suche, und der Befund nennt eine Sperre
    (sperre): SPERRE_NEUES, wenn es ohne die neuen Hindernisse gelänge; SPERRE_NAH, wenn
    Amadeus nah davor steht (nur mit nah=NAH_MELDEN; NAH_FREI nimmt dann auch einen
    Parkpunkt hinter ihm, NAH_FEST lässt es wie ohne das Paket). Nur wo auch die Karte
    allein kein Einparken zulässt, bleibt der Weg des Planers."""
    if nah not in (NAH_FEST, NAH_MELDEN, NAH_FREI):
        raise ValueError(f'nah={nah!r} unbekannt')
    neu = tuerweg.neue_hindernisse(kosten, karte)
    kontur = form.name == DREHFORM_KONTUR.name
    if geparkt is not None and geparkt.get('weg'):
        geparkt = None      # die angelernte Etappe setzt der Knoten selbst
    alle, dicht = _engstellen_zusammengefasst(karte, weg)
    befund: List[Dict] = []
    teile: List[Tuple] = []
    von: Optional[Punkt] = None
    anfang = 0
    if geparkt is not None:
        k = next((i for i, st in enumerate(alle)
                  if _nah(st['mitte'], geparkt['mitte'], 0.25)), None)
        if k is not None:
            teile.append(('gerade', None, tuple(geparkt['hinter'])))
            von = tuple(geparkt['hinter'])
            anfang = k + 1
            m = alle[k]['mitte']
            befund.append({'breite_m': round(alle[k]['breite'], 3),
                           'mitte': [round(m[0], 3), round(m[1], 3)],
                           'achse': [round(v, 4) for v in alle[k]['achse']], 'durch': True})
        elif kontur and an_der_mitte_vorbei(start, geparkt):
            # Paket Annäherung: gerade weiter bis zum Punkt dahinter. Übergäbe man hier schon
            # an den normalen Regler, wollte er mit dem Heck im Rahmen drehen und verweigerte
            # (in der Simulation Küche -> Labor bis zu zwei Minuten lang).
            teile.append(('gerade', None, tuple(geparkt['hinter'])))
            von = tuple(geparkt['hinter'])
            m = geparkt.get('mitte_karte', geparkt['mitte'])
            befund.append({'breite_m': round(geparkt['breite'], 3),
                           'mitte': [round(m[0], 3), round(m[1], 3)],
                           'achse': [round(v, 4) for v in geparkt['achse']], 'durch': True})
    for k in range(anfang, len(alle)):
        st = alle[k]
        m = st['mitte']
        eintrag = {'breite_m': round(st['breite'], 3), 'mitte': [round(m[0], 3), round(m[1], 3)],
                   'achse': [round(v, 4) for v in st['achse']]}
        befund.append(eintrag)
        if durchfahrten and not _nah(m, ziel):
            from robot_navigation import durchfahrt     # hier: durchfahrt nutzt dieses Modul
            df = durchfahrt.zuordnen(durchfahrten, st)
            if df is not None:
                eintrag['durchfahrt'] = str(df.get('id', ''))
            if df is not None and any(_nah(m, a, 0.25) for a in ausschliessen):
                eintrag['durchfahrt_grund'] = 'Ankunft am Anfang nicht frei'
            elif df is not None:
                park, grund_d = durchfahrt.etappe(karte, neu, df, st, start)
                if park is not None:
                    eintrag['park'] = [round(park['park'][0], 3), round(park['park'][1], 3)]
                    eintrag['hinter'] = [round(park['hinter'][0], 3), round(park['hinter'][1], 3)]
                    teile.append(('planer', von, park['park']))
                    return teile, befund, park
                eintrag['durchfahrt_grund'] = grund_d
        if haltepunkte and not _nah(m, ziel):
            from robot_navigation import haltepunkt     # hier: haltepunkt nutzt dieses Modul
            halt = haltepunkt.zuordnen(haltepunkte, st)
            if halt is not None:
                eintrag['haltepunkt'] = str(halt.get('id', ''))
            if halt is not None and any(_nah(m, a, 0.25) for a in ausschliessen):
                eintrag['haltepunkt_grund'] = 'Ankunft am Haltepunkt nicht frei'
            elif halt is not None:
                park, grund_h = haltepunkt.etappe(karte, neu, halt, st, start, gier_ankunft)
                if park is not None:
                    eintrag['park'] = [round(park['park'][0], 3), round(park['park'][1], 3)]
                    eintrag['hinter'] = [round(park['hinter'][0], 3), round(park['hinter'][1], 3)]
                    wende = park['einfahrt']
                    if wende is not None:
                        eintrag['einfahrt'] = [round(wende[0], 3), round(wende[1], 3)]
                        teile += [('planer', von, wende), ('gerade', wende, park['park'])]
                    else:
                        teile.append(('planer', von, park['park']))
                    return teile, befund, park
                eintrag['haltepunkt_grund'] = grund_h
        grund = None
        tiefe_max = None
        if st['breite'] >= BREITE_MAX_M:
            grund = GRUND_BREIT
        elif k in dicht:
            grund = GRUND_DICHT
        elif _nah(m, ziel):
            grund = GRUND_NAH
        # nur gerade hindurch (Paket Annäherung): Gelingt das Einparken nicht, nennt der
        # Befund eine Sperre
        nur_gerade = kontur and grund is None and st['breite'] < NUR_GERADE_M
        zu_nah = grund is None and nah != NAH_FREI and _nah(m, start)
        if zu_nah:
            # nah am Start: nur, wenn er davor steht; Parkpunkt nicht hinter ihm
            tiefe = vor_der_tuer(start, m, st['achse'])
            if tiefe is None:
                grund = GRUND_NAH
            elif unterwegs is None or not _nah(m, unterwegs, 0.25):
                tiefe_max = tiefe + TIEFE_SCHRITT_M
        if grund is None and any(_nah(m, a, 0.25) for a in ausschliessen):
            grund = GRUND_AUSGESCHLOSSEN
            nur_gerade = False          # der Knoten hat schon entschieden
        versatz = 0.0
        if grund is None:
            grund, park, hinter, versatz, e = _loesung(karte, kosten, neu, st, tiefe_max, weg,
                                                       gier_ankunft, form)
            eintrag.update(e)
        if grund is not None and nur_gerade and not (zu_nah and nah == NAH_MELDEN):
            # Liegt die Ortung daneben, sehen die Wände selbst wie etwas Neues aus. Warten
            # hülfe dagegen nicht: Gelingt es, wenn neu erst ist, was weiter weg von jeder
            # Wand der Karte liegt (eine Person), dann so.
            weit = tuerweg.neue_hindernisse(kosten, karte, NEU_AN_DER_LINIE_M)
            nochmal = _loesung(karte, kosten, weit, st, tiefe_max, weg, gier_ankunft, form)
            if grund != GRUND_NAH and nochmal[0] is None:
                grund, park, hinter, versatz, _e = nochmal
        if grund is not None:
            eintrag['bleibt'] = grund
            if nur_gerade:
                if zu_nah and nah == NAH_MELDEN:
                    eintrag['sperre'] = SPERRE_NAH
                    eintrag['im_rahmen'] = im_rahmen(start, st)
                elif grund != GRUND_NAH and _loesung(karte, _leer(kosten), _leer(neu), st,
                                                     tiefe_max, weg, gier_ankunft,
                                                     form)[0] is None:
                    eintrag['sperre'] = SPERRE_NEUES
                if 'sperre' in eintrag:
                    return teile or None, befund, None
            continue
        eintrag['park'] = [round(park[0], 3), round(park[1], 3)]
        eintrag['hinter'] = [round(hinter[0], 3), round(hinter[1], 3)]
        teile.append(('planer', von, park))
        ergebnis = {'park': park, 'achse': tuple(st['achse']), 'mitte': m,
                    'breite': st['breite'], 'hinter': hinter}
        if kontur:
            # Paket Annäherung: Linie durch den Durchgang (Mitte der Karte plus Versatz) und
            # sein Bereich entlang der Achse (für die Messung mit dem Laser)
            eintrag['versatz_m'] = round(versatz, 3)
            ergebnis.update({'mitte': versetzt(m, st['achse'], versatz), 'mitte_karte': m,
                             'versatz': versatz, 'vor_m': st['vor'],
                             'hinter_m': st['hinter']})
        return teile, befund, ergebnis
    if not teile:
        return None, befund, None
    teile.append(('planer', von, None))
    return teile, befund, None


def spaeter_einparken(befund: Sequence[Dict]) -> Optional[Punkt]:
    """Mitte der ersten Engstelle, an der das Einparken nur von hier aus nicht ging
    (NACHSEHEN_GRUENDE) und die noch vor ihm liegt, sonst None."""
    for eintrag in befund or ():
        if not eintrag.get('durch') and eintrag.get('bleibt') in NACHSEHEN_GRUENDE:
            return tuple(eintrag['mitte'])
    return None


def nachsehen(tuer: Optional[Punkt], ab: Punkt, jetzt: Punkt) -> bool:
    """Neu planen, weil das Einparken an ``tuer`` jetzt gelingen kann? Erst wieder nach
    NACHSEHEN_WEG_M Fahrt seit ``ab`` und nur, solange die Tuer NACHSEHEN_AB_M weg ist."""
    return (tuer is not None and math.dist(ab, jetzt) >= NACHSEHEN_WEG_M
            and math.dist(tuer, jetzt) >= NACHSEHEN_AB_M)


def gier_der_achse(achse: Punkt) -> float:
    return math.atan2(achse[1], achse[0])


def als_liste(park: Optional[Dict]) -> Optional[Dict]:
    """park für JSON (Stand des Knotens)."""
    if park is None:
        return None

    def wert(v):
        if v is None or isinstance(v, str):
            return v
        if isinstance(v, (tuple, list, np.ndarray)):
            return [round(float(x), 3) for x in v]
        return round(float(v), 3)
    # der angelernte Weg einer Durchfahrt (weg) steht nur mit seiner Länge im Stand, ihr
    # Laserbild (bild) und die gemessene Breite der Tür (lichte) gar nicht
    return {('wegpunkte' if k == 'weg' else k): (len(v) if k == 'weg' else wert(v))
            for k, v in park.items() if k not in ('bild', 'lichte')}

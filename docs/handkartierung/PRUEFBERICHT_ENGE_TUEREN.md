# Prüfbericht: enge Türen (Simulation, 15./16.12.2026)

Auftrag: KONZEPT 10.30. Christopher: „evaluiere die beide Optionen
gegeneinander, überprüfe noch Alternativen und Kombinationen und erstelle
einen entsprechenden Prüfbericht und führe entsprechende Tests und
Simulationen durch, um das optimale Ergebnis zu finden.“

Alles hier stammt aus der Simulation in der Cloud, auf lokalen
Versuchszweigen. Im Produkt und am Roboter ist nichts geändert.

**Stand 16.12.2026, abgeschlossen:** Zwei unabhängige Prüfer haben den
ersten Stand gegengelesen; die Zahlen stimmten, mehrere Schlüsse waren zu
stark und sind berichtigt (Abschnitt 8.4). Die Nachprüfungen, die sie
verlangt haben, sind gefahren (Abschnitt 5.8), dazu der neu gebaute Türweg
(Entscheidung KONZEPT 10.31, Abschnitt 5.9). Insgesamt 37 Reihen, 868
gültige Fahrten auf zwölf erfundenen Grundrissen, keine Berührung.

## 1. Ergebnis in Kürze

- **Feine Felder sind besser als heute, und das ist gesichert.** Auf allen
  zwölf Grundrissen zusammen kommt Amadeus 34- statt 18-mal von 70 an, auf
  elf der zwölf Grundrisse öfter als heute. Auch auf den vier Grundrissen,
  die an keiner Auswahl beteiligt waren, liegen sie vorn (15 gegen 9 von
  24).
- **Eine zweite Stufe hält der Nachprüfung nicht stand.**
  - Die **Regler-Einstellung** (Zielpunkt näher, früher drehen) kam auf den
    ersten acht Grundrissen auf 29 gegen 19 von 46, auf den vier unbenutzten
    aber genau so oft an wie die feinen Felder allein (15 gegen 15). Über
    alle zwölf: +10 von 70, nicht gesichert. Sie kostet je Fahrt rund 20 s
    und 90 bis 150° Drehen auf der Stelle.
  - Der **Türweg**, nach der Entscheidung vom 16.12.2026 neu gebaut (nur
    Türen der gespeicherten Karte, im Zweifel der Weg des Planers), bringt
    gegen die feinen Felder allein nichts: über alle zwölf Grundrisse +2 von
    70, auf den vier unbenutzten 11 gegen 15. Der Versuch aus der
    Prüfreihe (30 von 46) ließ sich so nicht wiederholen; er hatte keine der
    Sicherungen des Neubaus.
- **Sicher in den Störszenarien:** Mit feinen Feldern bestehen alle
  Szenarien zum Schutz (NOT-AUS, Laserausfall, Kiste im Haltebereich,
  versperrter Weg) wie heute. Die Kiste, die mitten in der Fahrt auf dem Weg
  erscheint, umfährt Amadeus mit feinen Feldern und mit dem neuen Türweg wie
  heute (5 bis 6 von 6); mit dem Versuch aus der Prüfreihe blieb er davor
  stehen (1 bis 3 von 6).
- **Keine einzige Berührung** in allen 868 gültigen Fahrten. Mit feinen
  Feldern kommt Amadeus Wänden an der engsten Stelle aber bis rund 1 cm
  näher als heute (Abschnitt 5.6).
- **Was bleibt:** Auch mit feinen Feldern scheitert gut die Hälfte der
  Fahrten dieser bewusst schwierigen Grundrisse, meist an Türen von 66 und
  69 cm.
- **Warum die gerade Durchfahrt nichts brachte** (Abschnitt 5.10): Kommt
  Amadeus mittig und gerade vor einer engen Tür an, fährt er fast immer
  durch (33 von 37). Er kommt aber fast nie so an (37 von 217), auch nicht
  mit dem Türweg: Der Regler schneidet die Ecke vor der Tür ab und fährt
  schräg hinein. Der Hebel liegt beim Fahren, nicht beim Planen.
- **Einparken vor engen Türen** (Abschnitt 5.11, gebaut nach KONZEPT
  10.32): vor der Tür auf der Achse halten, zur Tür drehen, gerade
  hindurch. Mit feinen Feldern kommt Amadeus auf den zwölf Grundrissen
  46- statt 33-mal von 69 an (gesichert), durch 66-cm-Türen 15- statt
  6-mal von 21, keine Berührung. Als Schalter `einparken` fertig, am
  Roboter nach K-6p.
- **Empfehlung** (Abschnitt 7): nur die feinen Felder an den Roboter, als
  eigene Stufe nach dem Bericht zu K-6p. Den Türweg nicht verdrahten und
  ruhen lassen; die Regler-Einstellung nicht als nächste Stufe. Was danach
  kommt, sollte die erste Fahrt mit feinen Feldern am Roboter zeigen.

## 2. Verfahren

**Begriffe.** Der *Planer* sucht auf der Karte einen Weg zum Ziel. Der
*Regler* fährt diesen Weg ab; er hält an, wenn er auf seiner eigenen kleinen
Karte der Umgebung ein Hindernis in seinem Umriss sieht. Der
*Kollisionsmonitor* ist die Notbremse direkt vor dem Antrieb. Ein *Knoten*
ist ein eigenes Programm im Roboter. Ein *Grundriss* ist hier eine erfundene
Wohnung in der Simulation.

- **Simulation der Raumfahrt** wie in KONZEPT 2.28: ganzer Stapel des
  Produkts (Nav2, Fahrtor, Kollisionsmonitor, Lokalisierung) gegen eine
  gespielte Wohnung mit Antriebsmodell und Laserrauschen (1 cm). Alle
  Schalter auf Vorgabe (kein Zurücksetzen, kein Wiederfinden).
- **Grundrisse:** Familie G4 „Flurwohnung“ (erfunden; enge Türen von 66 bis
  72 cm im Bogen, Garderobe im Flur, Gang zwischen Möbeln). Je Grundriss
  sechs Fahrten.
  - Grundrisse 1 bis 4 (24 Fahrten): hier wurde gemessen und verglichen.
  - Grundrisse 5, 6, 7 und 9 (22 gemeinsame gültige Fahrten): neu erzeugt,
    **nie zum Einstellen benutzt**, nur als Gegenprobe (KONZEPT 10.14,
    10.25). Grundriss 8 lieferte keinen Startplatz. Von einem Startplatz in
    Grundriss 7 kam der Start fast nie zustande (Abschnitt 8.3); die beiden
    Fahrten von dort fehlen darum in den gemeinsamen Fahrten.
  - Grundrisse 10 bis 13 (24 Fahrten): erst nach der Gegenprüfung erzeugt
    und an keiner Auswahl beteiligt; nur zur Bestätigung (Abschnitt 5.8).
- **Je Variante eine Reihe je Grundriss-Satz.** Eine ungültige Fahrt (der
  Stapel wurde nicht rechtzeitig bereit) wird genau einmal wiederholt, wie
  die Manifeste es vorgeben.
- **Reihenfolge und Last:** Die Reihen liefen nacheinander vom 14.12., 21:51
  Uhr, bis 15.12., 22:50 Uhr, je zwei Fahrten zugleich. Die Last des
  Rechners war nicht in allen Reihen gleich (Abschnitt 8.2).
- **Messgrößen:** angekommen; Berührung; kleinster Abstand des Gehäuses zu
  Wänden; Fahrten, in denen der Kollisionsmonitor halten musste; wie eine
  Fehlfahrt endet; Durchfahrten je Türbreite; Fahrzeit und Drehweg;
  Rechenzeit von Regler und Planer.
- **Wie eine Fehlfahrt endet,** ist nach dem Endtext der Fahrt gezählt:
  „Weg versperrt“ meldet Amadeus, wenn er mindestens einmal gewartet und neu
  geplant hat; sonst endet die Fahrt mit einem Abbruch des Reglers. „Weg
  versperrt“ heißt nicht immer, dass der Planer keinen Weg fand: Nach den
  Protokollen kam in 45 der 119 solchen Fahrten der letzte Abbruch vom
  Regler, und in 11 meldete der Planer nie einen Fehler. Die Tabellen nennen
  darum beide Zählweisen.

**Wie die Zahlen zu lesen sind.**

- Dieselbe Reihe dreimal mit heutigem Stand ergab 6, 5 und 6 Ankünfte;
  einzelne Fahrten kippen von Lauf zu Lauf (5 der 24 Strecken). Die drei
  Reihen liefen mit unverändertem Produktstand, aber mit drei Ständen der
  Simulation; eine reine Wiederholung ist erst die Nachprüfung in 5.8.
  Unterschiede von 1 bis 3 Ankünften zwischen zwei einzelnen Reihen bedeuten
  nichts.
- Der **Bereich** hinter einem Unterschied ist die Spanne, in der der wahre
  Unterschied sehr wahrscheinlich liegt (95 %). Enthält er die Null, ist ein
  Unterschied nicht belegt. „Gesichert“ heißt in diesem Bericht nur: Die
  Null liegt außerhalb, und zwar auch dann, wenn je Grundriss gerechnet
  wird.
- Es gibt zwei Rechnungen. *Je Fahrt:* Jede Fahrt zählt für sich. *Je
  Grundriss:* Die sechs Fahrten eines Grundrisses hängen zusammen (gleiche
  Türen), darum wird je Grundriss zusammengezählt und nur über die acht
  Grundrisse gerechnet. Die zweite Rechnung ist die vorsichtigere.
- Im **Versuchsplan** (5.2) ist jede Stellgröße in der Hälfte der Reihen an
  und in der anderen aus; so lässt sich ihre Wirkung einzeln ablesen.
- Der Bericht zeigt rund 20 solche Bereiche, jeder für sich gerechnet. Bei
  so vielen Vergleichen liegt der eine oder andere zufällig neben der Null;
  einzelne knappe Ergebnisse sind darum mit Vorsicht zu lesen.

## 3. Woran es heute scheitert

Aus der Türmessung (KONZEPT 2.32): Der Regler hält vor engen Stellen an,
obwohl die Kontur noch 4,5 bis 10,5 cm Platz hat, weil seine Karte aus
5-cm-Feldern besteht und das Laserrauschen Felder vor der Wand belegt. Dazu
kommt Amadeus schräg und versetzt an.

Neu aus dieser Prüfreihe: **Mit feinen Feldern wiegt der Planer schwerer.**
Der Regler scheitert seltener (15 statt 24 von 46 Fahrten); die Zahl der
Fahrten, die mit „Weg versperrt“ enden, bleibt fast gleich (12, heute 13).
Vier davon finden schon vom Start keinen Weg, acht bleiben unterwegs stehen.
Nach dem letzten Abbruch im Protokoll gezählt sind es 9 Fahrten, an denen
zuletzt der Planer scheiterte (heute 6). Der Planer rechnet Amadeus als
Kreis mit 28 cm Radius; durch eine 66-cm-Tür bleiben in der 5-cm-Karte dann
null bis zwei Felder.

## 4. Geprüfte Stellgrößen

| Kürzel | Name im Bericht | Was Amadeus dadurch anders macht | Wert | Aufwand |
|---|---|---|---|---|
| F | feine Felder | Der Regler rechnet Hindernisse in Kästchen von 2,5 statt 5 cm. | Auflösung der lokalen Kostenkarte | ein Wert |
| N | ohne Polster | Der Regler rechnet ohne die 2 cm Rand um das Gehäuse. | `footprint_padding` 0 statt 0,02 m (lokal) | ein Wert |
| G | Planer-Grenze | Der Planer rechnet Amadeus schmaler und hält darum engere Durchgänge für befahrbar. | `robot_radius` der globalen Kostenkarte 0,25 statt 0,28 m (halbe Breite 23 cm plus 2 cm Rand wie beim Regler) | ein Wert |
| P | Türweg | Ein neues Programm vor dem Planer sucht auf dem Weg Engstellen unter 0,90 m und legt den Weg 0,5 m davor auf die Mittelachse und gerade hindurch. | neuer Knoten, im Verhaltensbaum und im Start eingehängt | neuer Code (Versuch: 300 Zeilen) |
| L | Zielpunkt näher | Der Regler zielt auf einen Punkt 25 statt 40 cm voraus auf dem Weg und schneidet Kurven weniger. | `lookahead_dist` 0,25 statt 0,40 m | zwei Werte |
| R | früher drehen | Zeigt Amadeus mehr als 7° (statt 20°) neben den Weg, hält er an und dreht erst auf der Stelle. | `rotate_to_heading_min_angle` 0,12 statt 0,35 rad | ein Wert |

Alle Werte außer P stehen in `nav2_raumfahrt.yaml`. **Regler-Einstellung**
heißt im Bericht: L und R zusammen. (L ist nicht die „Vorausschau des
Reglers auf Hindernisse“ aus KONZEPT 10.27; die blieb unverändert.)

Die beiden Ausgangsoptionen waren „feinere Felder“ (F) und „Türanflug“ (P
mit L und R; KONZEPT 2.33, 2.34).

## 5. Ergebnisse

### 5.1 Die beiden Ausgangsoptionen (Grundrisse 1 bis 4, je 24 Fahrten)

| | heute (3 Reihen) | feinere Felder | Türanflug | beides |
|---|---|---|---|---|
| angekommen | 6, 5, 6 | 11 | 6 | 13 |
| Berührung | 0 | 0 | 0 | 0 |
| kleinster Abstand [cm] | 5,2 / – / 4,9 | 5,3 | 5,7 | 6,0 |
| endet mit „Weg versperrt“ | 6, 6, 8 | 7 | 6 | 8 |
| endet mit Abbruch des Reglers | 12, 13, 10 | 6 | 12 | 3 |
| Fahrten mit Halt des Kollisionsmonitors | 8, 3, 6 | 7 | 4 | 3 |
| durch 66 cm (geschafft von nötig) | 0 von 8 | 2 von 8 | 0 von 8 | 3 von 8 |
| durch 69 cm (geschafft von nötig) | 4 von 16 | 8 von 16 | 4 von 16 | 7 von 16 |
| Fahrzeit angekommen, Median [s] | 125 bis 133 | 122 | 161 | 152 |
| Drehweg angekommen, Median [°] | 384 bis 390 | 399 | 532 | 540 |

Die zweite Reihe „heute“ hat keine Wegaufzeichnung (Fehler der Simulation
von damals, KONZEPT 2.30), darum dort kein Abstand, keine Durchfahrten und
kein Drehweg.

Feinere Felder gegen Türanflug: +5 von 24 (Bereich je Fahrt 0 bis +10), in
jedem der vier Grundrisse 1 bis 2 Ankünfte mehr. Der Türanflug ohne feine
Felder lief nie auf den neuen Grundrissen.

### 5.2 Vollständiger Versuchsplan (alle mit feinen Feldern, Grundrisse 1 bis 4)

Acht Reihen, 192 Fahrten: Planer-Grenze × Türweg × Regler-Einstellung.
Angekommen von 24:

| | ohne Regler-Einstellung | mit Regler-Einstellung |
|---|---|---|
| nur feine Felder | 11 | 13 |
| + Planer-Grenze | 9 | 8 |
| + Türweg | 11 | 13 |
| + Planer-Grenze + Türweg | 16 | 15 |

Wirkung je Stellgröße (mit minus ohne, je 24 Fahrten; in Klammern der
Bereich je Fahrt):

| Stellgröße | angekommen | je Grundriss 1 / 2 / 3 / 4 | Fahrten mit Halt des Kollisionsmonitors |
|---|---|---|---|
| Planer-Grenze | 0,0 (−3,2 bis +3,5) | +1,2 / −0,5 / −0,2 / −0,5 | +3,8 (+0,5 bis +7,0) |
| Türweg | +3,5 (+0,8 bis +6,5) | +1,2 / +0,5 / −0,2 / +2,0 | −3,8 (−6,5 bis −0,8) |
| Regler-Einstellung | +0,5 (−1,8 bis +2,8) | −0,8 / +0,5 / +0,2 / +0,5 | −0,2 (−2,8 bis +2,2) |
| Planer-Grenze ohne Türweg | −3,5 (−7,0 bis 0,0) | −1,0 / −1,0 / −0,5 / −1,0 | |
| Planer-Grenze mit Türweg | +3,5 (−1,5 bis +8,5) | +3,5 / 0 / 0 / 0 | |
| Türweg ohne Planer-Grenze | 0,0 (−4,5 bis +4,0) | −1,0 / 0 / −0,5 / +1,5 | |
| Türweg mit Planer-Grenze | +7,0 (+3,5 bis +10,5) | +3,5 / +1,0 / 0 / +2,5 | |

- **Die Planer-Grenze ohne Türweg** brachte in beiden Reihen weniger
  Ankünfte (9 und 8 gegen 11 und 13), in jedem der vier Grundrisse, und mehr
  Halte des Kollisionsmonitors: Der Planer schickt Amadeus dann durch Türen,
  an deren Pfosten der Regler hängen bleibt (so schon V1 in KONZEPT 2.30).
  Diese beiden Reihen liefen unter der höchsten Rechnerlast (8.2); auf den
  neuen Grundrissen sind sie nicht gefahren.
- **Mit dem Türweg schadet die Planer-Grenze nicht mehr.** Einen Gewinn
  zeigte sie aber nur in einem der vier Grundrisse (Grundriss 1), dort auf
  Strecken, für die der Planer sonst keinen Weg findet. Auf den neuen
  Grundrissen ist kein Gewinn zu sehen (5.3). Ob die Planer-Grenze zum
  Türweg gehören muss, ist damit offen.
- **Die Regler-Einstellung** sah auf diesen vier Grundrissen wirkungslos
  aus (+2 von 24 gegen „nur feine Felder“), auf den neuen stark (+8 von 22).
  Ob das an den Grundrissen liegt oder Streuung ist, ist offen; der
  Unterschied zwischen den beiden Sätzen ist selbst nicht gesichert.

### 5.3 Gegenprobe auf neuen Grundrissen und Gesamtbild

46 gemeinsame gültige Fahrten (24 + 22). „Regler“ steht für die
Regler-Einstellung, „Planer“ für die Planer-Grenze.

| | heute | Felder | Felder + Zielpunkt näher | Felder + Regler | Felder + Türweg | Felder + Türweg + Regler | Felder + Türweg + Planer | alles |
|---|---|---|---|---|---|---|---|---|
| angekommen Grundrisse 1–4 (von 24) | 6 | 11 | 10 | 13 | 11 | 13 | 16 | 15 |
| angekommen neue Grundrisse (von 22) | 3 | 8 | 15 | 16 | 12 | 17 | 14 | 15 |
| **angekommen gesamt (von 46)** | **9** | **19** | **25** | **29** | **23** | **30** | **30** | **30** |
| Berührung | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| kleinster Abstand [cm] | 4,9 | 4,4 | 4,4 | 3,8 | 3,8 | 5,0 | 3,9 | 4,0 |
| Abstand je Fahrt, Median [cm] | 7,8 | 8,1 | 8,7 | 8,1 | 8,3 | 8,4 | 7,5 | 7,4 |
| Fahrten unter 5 cm Abstand | 1 | 5 | 1 | 3 | 3 | 1 | 3 | 3 |
| Fahrten mit Halt des Kollisionsmonitors | 11 | 12 | 19 | 9 | 14 | 9 | 9 | 9 |
| endet mit „Weg versperrt“ | 13 | 12 | 9 | 7 | 7 | 10 | 6 | 7 |
| endet mit Abbruch des Reglers | 24 | 15 | 12 | 9 | 16 | 6 | 10 | 9 |
| Lokalisierung verloren | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| Fehlfahrten, letzter Abbruch vom Planer | 6 | 9 | 6 | 6 | 3 | 7 | 4 | 4 |
| durch 66 cm (geschafft von nötig) | 0 von 14 | 3 von 14 | 3 von 14 | 5 von 14 | 5 von 14 | 6 von 14 | 7 von 14 | 7 von 14 |
| durch 69 cm (geschafft von nötig) | 5 von 24 | 11 von 24 | 13 von 24 | 18 von 24 | 11 von 24 | 14 von 24 | 19 von 24 | 14 von 24 |
| durch 72 cm (geschafft von nötig) | 5 von 18 | 12 von 18 | 15 von 18 | 15 von 18 | 13 von 18 | 16 von 18 | 13 von 18 | 17 von 18 |
| Fahrzeit gegen „Felder“ (beide angekommen) | 0 % | – | +3 % | +13 % | +2 % | +26 % | +3 % | +24 % |
| Drehweg gegen „Felder“ (beide angekommen) | −4 % | – | +20 % | +27 % | −1 % | +44 % | −2 % | +34 % |

Je Grundriss angekommen (von 6; Grundriss 7 von 4):

| Grundriss | heute | Felder | Felder + Zielpunkt näher | Felder + Regler | Felder + Türweg | Felder + Türweg + Regler | Felder + Türweg + Planer | alles |
|---|---|---|---|---|---|---|---|---|
| 1 | 2 | 4 | 2 | 2 | 2 | 2 | 5 | 6 |
| 2 | 1 | 2 | 2 | 4 | 3 | 3 | 3 | 3 |
| 3 | 1 | 2 | 2 | 3 | 1 | 3 | 3 | 1 |
| 4 | 2 | 3 | 4 | 4 | 5 | 5 | 5 | 5 |
| 5 | 1 | 2 | 4 | 4 | 6 | 6 | 4 | 5 |
| 6 | 1 | 2 | 5 | 5 | 2 | 5 | 6 | 4 |
| 7 | 1 | 2 | 3 | 3 | 1 | 3 | 1 | 4 |
| 9 | 0 | 2 | 3 | 4 | 3 | 3 | 3 | 2 |

Vergleiche (Unterschied der Ankünfte von 46):

| Vergleich | Unterschied | Bereich je Fahrt | Bereich je Grundriss | besser / gleich / schlechter in … Grundrissen |
|---|---|---|---|---|
| Felder gegen heute | +10 | +5 bis +16 | +6,9 bis +13,1 | 8 / 0 / 0 |
| Felder + Regler gegen Felder | +10 | +3 bis +17 | 0,0 bis +20,0 | 7 / 0 / 1 |
| Felder + Türweg + Planer gegen Felder | +11 | +3 bis +18 | +1,6 bis +20,4 | 7 / 0 / 1 |
| Felder + Türweg + Regler gegen Felder | +11 | +3 bis +19 | −0,8 bis +22,8 | 7 / 0 / 1 |
| alles gegen Felder | +11 | +4 bis +18 | +2,3 bis +19,7 | 6 / 1 / 1 |
| Felder + Zielpunkt näher gegen Felder | +6 | −1 bis +13 | −4,0 bis +16,0 | 5 / 2 / 1 |
| Felder + Türweg gegen Felder | +4 | −4 bis +12 | −8,9 bis +16,9 | 4 / 1 / 3 |
| Felder + Türweg + Planer gegen Felder + Regler | +1 | −6 bis +8 | −9,4 bis +11,4 | 3 / 2 / 3 |
| Felder + Türweg + Planer gegen Felder + Türweg + Regler | 0 | −9 bis +9 | −10,7 bis +10,7 | 2 / 4 / 2 |
| alles gegen Felder + Türweg + Planer | 0 | −8 bis +8 | −11,3 bis +11,3 | 3 / 2 / 3 |
| Felder + Türweg + Planer gegen Felder + Türweg | +7 | −1 bis +15 | −6,1 bis +20,1 | 3 / 4 / 1 |

- **Feine Felder gegen heute: gesichert besser,** in jedem der acht
  Grundrisse, und gegen die gepaarte Reihe „heute“ in keiner Fahrt
  schlechter (gegen die beiden anderen Reihen „heute“ in je einer).
- **Die vier Kombinationen gegen „nur feine Felder“: ein deutlicher Hinweis
  (+10 bis +11), aber nicht gesichert.** Je Fahrt gerechnet liegt die Null
  außerhalb, je Grundriss gerechnet an der Grenze; am schwächsten belegt ist
  die Regler-Einstellung (0,0 bis +20,0). Die vier Kombinationen fielen auf
  den Grundrissen 1 bis 4 auf, die in der Summe mitzählen; auf den neuen
  allein gewinnen sie +6 bis +9 von 22. Alle diese Vergleiche hängen an
  einer einzigen Reihe „nur feine Felder“. Darum die Nachprüfungen in 5.8.
- **Die vier Kombinationen untereinander: in dieser Prüfreihe nicht zu
  unterscheiden.** Das heißt nicht „gleich gut“: Ein Unterschied bis etwa 8
  von 46 ist in beide Richtungen möglich.
- **Sie lösen zum Teil verschiedene Strecken.** Auf den Grundrissen 1 bis 4
  lösen die vier Reihen mit Planer-Grenze und Türweg drei Strecken fast
  immer (11 von 12 Fahrten), die sechs Reihen mit feinen Feldern ohne
  Planer-Grenze fast nie (1 von 18). Welche Ergänzung in einer bestimmten
  Wohnung mehr bringt, sagt die Summe nicht. Vier der 46 Strecken löst keine
  Variante, acht lösen alle.
- „Zielpunkt näher“ allein und der Türweg allein liegen dazwischen und sind
  gegen „nur feine Felder“ nicht belegt.

### 5.4 Welcher Teil der Regler-Einstellung wirkt?

Neue Grundrisse, 22 gemeinsame Fahrten:

| | Felder | + Zielpunkt näher | + früher drehen | + beides |
|---|---|---|---|---|
| angekommen | 8 | 15 | 12 | 16 |
| gegen „Felder“ (Bereich je Fahrt) | – | +7 (+3 bis +11) | +4 (+1 bis +8) | +8 |
| Fahrten mit Halt des Kollisionsmonitors | 5 | 7 | 3 | 6 |
| Fahrzeit angekommen, Median [s] | 97 | 109 | 124 | 130 |
| Drehweg angekommen, Median [°] | 330 | 402 | 359 | 482 |

Auf den neuen Grundrissen trägt „Zielpunkt näher“ den größeren Teil. Über
beide Sätze kommt er allein aber nur auf 25 von 46 (Grundrisse 1 bis 4:
kein Gewinn, 10 gegen 11), und der Kollisionsmonitor musste in 19 von 46
Fahrten halten (mit beiden Teilen in 9). Dieser Unterschied stammt aus den
Grundrissen 1 bis 4 (12 gegen 3 Fahrten; auf den neuen 7 gegen 6). „Früher
drehen“ allein lief nur auf den neuen Grundrissen. Dass die beiden Teile
zusammengehören, ist damit ein Hinweis, kein gesichertes Ergebnis.

### 5.5 Weitere Alternativen (nur Grundrisse 1 bis 4, je eine Reihe von 24 Fahrten)

| Alternative | Ergebnis | Urteil |
|---|---|---|
| Türanflug mit Regler-Einstellung **ohne** feine Felder | 6; heute 6, 5, 6 | bringt nichts, belastbar |
| Planer-Grenze + Türweg **ohne** feine Felder | 6; heute 6, 5, 6 | bringt nichts |
| feine Felder + Planer-Grenze, ohne Türweg | 9 (ohne Planer-Grenze 11) | nicht weiterverfolgt |
| feine Felder + Planer-Grenze + Regler-Einstellung | 8; Kollisionsmonitor hielt in 15 Fahrten | nicht weiterverfolgt |
| feine Felder ohne Polster | 13 (mit Polster 11, in der Streuung); Abstand bis 3,5 cm, 7 Fahrten unter 5 cm | verworfen: kein belegter Gewinn, weniger Abstand |
| beste Kombination ohne Polster | 16 (mit Polster 16); Abstand bis 2,9 cm | verworfen |
| Feldgröße 2,0 cm (mit Planer-Grenze und Türweg) | 14 (2,5 cm: 16, in der Streuung) | kein Gewinn |
| Feldgröße 3,5 cm (mit Planer-Grenze und Türweg) | 9 (2,5 cm: 16), nie durch 66 cm, in allen vier Grundrissen schlechter | zu grob, belastbar |
| nur Planer enger, oder Weg zur Türmitte über die Polsterung (V1, V2, KONZEPT 2.30) | 2 und 3 | verworfen |

Diese Urteile stehen auf einem Satz Grundrisse und einer Reihe. Belastbar
sind davon zwei: 3,5-cm-Felder sind schlechter als 2,5 cm (−7 von 24,
Bereich −13 bis −1), und der Türanflug ohne feine Felder ist so gut wie
heute. Die übrigen sind Hinweise; wenn eine Entscheidung daran hängt,
gehören sie auf den neuen Grundrissen nachgefahren.

Nicht geprüft: ein anderer Regler (etwa MPPI), ein Filter gegen das
Laserrauschen vor der Kostenkarte, das Zusammenspiel mit dem Zurücksetzen
(`freikommen`) und mit dem Wiederfinden (hier in allen Reihen aus).

### 5.6 Sicherheit und Rechenlast

- **Berührung:** keine, in keiner der 632 gültigen Fahrten.
- **Abstand zu Wänden:** Mit feinen Feldern kommt Amadeus Wänden an der
  engsten Stelle bis rund 1 cm näher als heute (kleinster Abstand 3,8 bis
  5,0 statt 4,9 cm; 1 bis 5 statt 1 Fahrt von 46 unter 5 cm), ohne Polster
  bis 2,9 cm. Im Median je Fahrt ändert sich nichts (7,4 bis 8,7 cm, heute
  7,8 cm). Der Grund liegt in der Sache: Feine Felder wirken gerade dadurch,
  dass der Regler Wände nicht mehr 5 bis 10 cm näher sieht, als sie sind.
  Diese unbeabsichtigte Reserve entfällt. Seitlich schützt nur die
  Konturprüfung des Reglers; der Haltebereich des Kollisionsmonitors liegt
  nur vorn.
- **Kollisionsmonitor:** Bei den vier Kombinationen musste er in 9 von 46
  Fahrten mindestens einmal halten, heute in 11. Er bleibt in allen Varianten
  unverändert die harte Grenze.
- **Rechenlast (Cloud-Rechner, nicht Jetson):** Der Regler-Prozess braucht
  mit 2,5-cm-Feldern rund 4,4 bis 5,2 % eines Kerns (heute rund 4,3 %, eine
  Messung), der Türanflug-Knoten 1 bis 2,5 %. In 632 Fahrten meldete der
  Regler viermal, seinen Takt verfehlt zu haben. Auf dem Jetson ist das zu
  messen, bevor gefahren wird.

### 5.7 Was übrig bleibt

Mit den vier Kombinationen scheitern noch 16 bis 17 von 46 Fahrten. Wo sie
enden:

| | heute | Felder | Felder + Regler | Felder + Türweg + Regler | Felder + Türweg + Planer | alles |
|---|---|---|---|---|---|---|
| Fehlfahrten | 37 | 27 | 17 | 16 | 16 | 16 |
| an einer Tür von 66 cm | 12 | 6 | 8 | 5 | 6 | 5 |
| an einer Tür von 69 cm | 9 | 7 | 1 | 4 | 1 | 6 |
| an einer Tür von 72 cm | 8 | 5 | 2 | 1 | 3 | 1 |
| an einer breiteren Tür | 1 | 1 | 0 | 0 | 0 | 0 |
| nicht an einer Tür (im Raum vor dem Möbelgang, im Flur) | 4 | 4 | 4 | 4 | 4 | 2 |
| ohne Fahrt (der Planer findet vom Start keinen Weg) | 3 | 4 | 2 | 2 | 2 | 2 |

Knapp die Hälfte bis gut zwei Drittel der übrigen Fehlfahrten enden an Türen
von 66 und 69 cm (7 bis 11 von 16 bis 17), der Rest an 72-cm-Türen, im Raum
vor dem Gang zwischen Möbeln, im Flur oder schon am Start.

Fahrten nach den Türen, durch die sie müssen (angekommen von Anzahl):

| | heute | Felder | Felder + Regler | Felder + Türweg + Regler | Felder + Türweg + Planer | alles |
|---|---|---|---|---|---|---|
| braucht eine 66-cm-Tür | 0 von 14 | 2 von 14 | 5 von 14 | 6 von 14 | 7 von 14 | 6 von 14 |
| braucht eine 69-cm-Tür (keine 66) | 3 von 20 | 8 von 20 | 14 von 20 | 13 von 20 | 14 von 20 | 12 von 20 |
| nur Türen ab 72 cm | 6 von 12 | 9 von 12 | 10 von 12 | 11 von 12 | 9 von 12 | 12 von 12 |

Bei 66 cm bleiben der gepolsterten Kontur rechnerisch 8 cm je Seite; das
ist nahe an dem, was Feldgröße und Laserrauschen zusammen verbrauchen. Die
echten Türen zu Bad und Küche liegen mit 68 cm (KONZEPT 10.24) zwischen den
beiden schwächsten Klassen.

### 5.8 Nachprüfungen nach der Gegenprüfung

Vorab festgelegt, bevor die erste Fahrt lief: die vorhandenen Szenarien mit
den neuen Werten, eine Bestätigung auf vier unbenutzten Grundrissen und eine
Wiederholung der Reihe „nur feine Felder“. Die Wiederholung ist zugunsten
des neu gebauten Türwegs (5.9) und einer Reihe „heute“ auf den unbenutzten
Grundrissen entfallen; wie stark einzelne Reihen streuen, zeigt dort schon
derselbe Stand zweimal (Abschnitt 8.2).

**Vorhandene Szenarien** (gespielte Laborwohnung, Grundrisse g1 und g2; je
24 Szenarien, je ein Lauf; KONZEPT 10.25 Nr. 2):

| | heute | Felder | Felder + Regler | Felder + Türweg + Planer (Versuch) | Felder + Türweg (erster Bau) |
|---|---|---|---|---|---|
| bestanden | 16 | 17 | 20 | 18 | 17 (von 21 gültigen) |
| angekommen | 11 | 12 | 15 | 13 | 12 |
| Szenarien zum Schutz (NOT-AUS, NOT-AUS nur Tor, Laserausfall, Kiste im Haltebereich, versperrter Weg, Sperre geht weg) | alle bestanden | alle bestanden | alle bestanden | alle bestanden | alle bestanden (NOT-AUS nur Tor ungültig) |
| Berührung | nur „niedrige Kiste“ (bekannte Grenze) | ebenso | ebenso | ebenso | ebenso |

Einzelne Fahrten kippen zwischen den Varianten (je ein Lauf); keine Variante
verschlechtert eine Schutzfunktion. Die „niedrige Kiste“ unter der
Laserebene berührt Amadeus in jeder Variante, wie bekannt (KONZEPT 10.11).

**Kiste erscheint auf dem Weg** (`hindernis_laserhoehe`, je 6 Läufe):

| | heute | Felder | Felder + Planer | Felder + Türweg (Versuch) | Felder + Türweg + Planer (Versuch) | Felder + Türweg (Neubau) | Felder + Türweg + Planer (Neubau) |
|---|---|---|---|---|---|---|---|
| angekommen | 6 von 6 | 5 von 5 | 6 von 6 | 1 von 6 | 3 von 6 | 5 von 6 | 5 von 6 |
| Halt des Kollisionsmonitors | 1 | 1 | 1 | 5 | 3 | 1 | 1 |

Nicht die Planer-Grenze ließ Amadeus vor der Kiste stehen, sondern der
Versuch des Türwegs: Er rechnete je Plan rund 0,7 s, so lange fuhr Amadeus
weiter auf die Kiste zu. Der Neubau rechnet in 6 ms. Keine Berührung.

**Bestätigung auf vier unbenutzten Grundrissen** (10 bis 13, 24 Fahrten):

| | heute | Felder | Felder + Regler | Felder + Türweg + Planer (Neubau) |
|---|---|---|---|---|
| angekommen (von 24) | 9 | 15 | 15 | 11 |
| je Grundriss 10 / 11 / 12 / 13 | 2 / 1 / 2 / 4 | 4 / 3 / 5 / 3 | 3 / 3 / 4 / 5 | 4 / 1 / 2 / 4 |
| Berührung | 0 | 0 | 0 | 0 |
| kleinster Abstand [cm] | 3,6 | 4,4 | 4,1 | 4,3 |
| Fahrzeit, Drehweg gegen „Felder“ (beide angekommen) | – | – | +18 %, +39 % (+23 s, +146°) | +1 %, +1 % |

**Alle zwölf Grundrisse zusammen** (70 Fahrten, je eine Reihe):

| Vergleich | Unterschied | Bereich je Grundriss | besser / gleich / schlechter in … Grundrissen |
|---|---|---|---|
| Felder gegen heute | +16 (34 gegen 18) | +8,5 bis +23,5 | 11 / 0 / 1 |
| Felder + Regler gegen Felder | +10 (44 gegen 34) | −1,6 bis +21,6 | 8 / 1 / 3 |
| Felder + Türweg + Planer (Neubau) gegen Felder | +2 (36 gegen 34) | −10,9 bis +14,9 | 6 / 2 / 4 |

- **Feine Felder: bestätigt.** Auf den unbenutzten Grundrissen vorn (15
  gegen 9, in drei von vier Grundrissen), über alle zwölf gesichert.
- **Regler-Einstellung: nicht bestätigt.** Auf den unbenutzten Grundrissen
  kein Gewinn (15 gegen 15) bei den bekannten Kosten; über alle zwölf ein
  Hinweis (+10), der je Grundriss gerechnet die Null einschließt.
- **Türweg (Neubau): kein Gewinn** (5.9).

### 5.9 Der neu gebaute Türweg

Nach der Entscheidung vom 16.12.2026 (KONZEPT 10.31) neu gebaut: Er liest
Engstellen nur aus der gespeicherten Karte, misst Mitte und Achse am engsten
Paar aus Wand links und rechts, und legt die gerade Strecke nur, wenn sie
frei ist; sonst bleibt der Weg des Planers. Regel und Knoten liegen im
Paket `robot_navigation` (`tuerweg.py`, `tuerweg_planer.py`, 95 Tests,
Gegenprobe mit 42 Mutanten), verdrahtet ist er in keinem Start.

| (Grundrisse 1 bis 9, 46 Fahrten) | Felder | Felder + Türweg | Felder + Türweg + Planer | ebenso, berichtigt | Versuch aus der Prüfreihe (Türweg + Planer) |
|---|---|---|---|---|---|
| angekommen | 19 | 21 | 22 | 25 | 30 |
| Halt des Kollisionsmonitors | 12 | 17 | 17 | 8 | 9 |

- **Berichtigt** heißt: Was der Laser an den Pfosten markiert, gilt nicht
  mehr als Hindernis auf der geraden Strecke, und zwei Engstellen in einer
  Linie werden eine. Der Befund je Plan (seither im Protokoll des Knotens)
  hatte gezeigt, dass die Regel gerade die engen Türen verwarf.
- **Auf den unbenutzten Grundrissen** kam die berichtigte Fassung auf 11
  von 24 (Felder allein 15). Über alle zwölf: +2 von 70.
- **Warum der Versuch besser abschnitt, ist offen.** Er hatte keine der
  Sicherungen des Neubaus (er nahm auch Hindernisse, die nur der Laser sah,
  als Tür, legte die gerade Strecke auch durch zwei dicht folgende
  Engstellen und prüfte nicht, ob sie frei ist) und wurde nie auf den
  unbenutzten Grundrissen gefahren. Dass sein Gewinn fast ganz aus einem
  Grundriss stammt, hatte schon die Gegenprüfung gezeigt (8.4). Und
  einzelne Reihen streuen stark: Dieselbe Fassung kam auf Grundriss 1
  einmal 2-, einmal 5-mal von 6 an, auf Grundriss 4 einmal 4-, einmal
  2-mal (8.2).

### 5.10 Kommt er wirklich gerade an? (Nachauswertung, 16.12.2026)

Frage von Christopher: Warum bringt die gerade Durchfahrt nichts? Ohne neue
Fahrt an den gefahrenen Wegen nachgemessen: je Fahrt und je Tür bis 80 cm
auf dem Weg die letzte Anfahrt, und dort, wo der Drehpunkt 45 cm vor der
Türebene war (die Front ist dann rund 14 cm vor der Tür), der Versatz zur
Türmitte und der Winkel zur Durchfahrtsrichtung. **Gut ausgerichtet** heißt
höchstens 5 cm neben der Mitte und höchstens 10° schräg. 507 Anfahrten,
davon 217 an Türen von 66 und 69 cm. Es fehlen die 10 von 72 Szenarien, in
denen keine Variante ankam (dort ist nicht belegt, welche Türen auf dem Weg
liegen).

| enge Türen (66/69 cm) | Anfahrten | durch | Versatz (Median) | Winkel (Median) | gut ausgerichtet | davon durch |
|---|---|---|---|---|---|---|
| heute | 30 | 5 | 15 cm | 25° | 1 von 24 | 0 |
| feine Felder | 34 | 19 | 13 cm | 29° | 3 von 32 | 3 |
| + Regler-Einstellung | 39 | 29 | 9 cm | 22° | 7 von 35 | 6 |
| + Türweg | 25 | 16 | 14 cm | 29° | 6 von 23 | 6 |
| + Türweg + Planer, berichtigt | 35 | 25 | 12 cm | 23° | 5 von 33 | 4 |
| Versuch aus der Prüfreihe (Türweg + Planer) | 28 | 24 | 9 cm | 25° | 6 von 27 | 6 |

(„gut ausgerichtet“ von den Anfahrten, die 45 cm vor der Tür überhaupt
erreichten.)

1. **Gerade und mittig wirkt.** Gut ausgerichtet kam Amadeus an den engen
   Türen in 33 von 37 Anfahrten durch (35 cm vor der Tür gemessen: 46 von
   48), sonst in 112 von 180 (alle acht gemessenen Varianten zusammen).
2. **Aber er kommt fast nie so an:** 37 von 217, selbst in der besten
   Variante nur gut jedes vierte Mal. Typisch sind 9 bis 15 cm neben der Mitte und 22 bis
   29° schräg; bei 66 cm Tür und 46 cm Körper sind je Seite 10 cm frei.
3. **Der Türweg plant gerade, gefahren wird es nicht.** An den 19 engen
   Türen, für die der berichtigte Türweg im ersten Plan der Fahrt die
   gerade Strecke gelegt hatte, kam Amadeus im Median 16 cm neben der Mitte
   und 33° schräg an, gut ausgerichtet nur 2-mal. Die Wege zeigen, warum:
   Der Regler zielt 40 cm voraus auf den Weg. Aus dem Flur kommend sieht er
   die Ecke vor der Tür zu früh, dreht sich schon 30 bis 60 cm vor der
   Türachse zur Tür und fährt schräg hinein. Die gerade Strecke ist im
   Flur von 1,1 m höchstens 50 cm lang und reicht nicht, das auszugleichen.
   Beispiel (berichtigter Türweg, Grundriss 1, West nach NordB, 69 cm):
   Drehen auf der Stelle 38 cm vor der Achse, 45 cm vor der Tür 23 cm
   daneben und 43° schräg; er kam durch, weil er sich bis zur Türebene auf
   2 cm und 12° heranzog.
4. **Mittiger macht am ehesten das kürzere Vorausschauen:** Mit der
   Regler-Einstellung (Zielpunkt 25 cm, Drehen ab 7°) kam er am mittigsten
   und am häufigsten durch die engen Türen, aber wie in 5.4 nicht bestätigt
   und mit mehr Drehen auf der Stelle.

Folgerung: Die Idee „gerade und mittig hindurch“ stimmt; sie scheitert am
Fahren, nicht am Planen. Wer daran weiterarbeitet, muss dafür sorgen, dass
Amadeus vor einer engen Tür auf der Türachse ankommt (dort halten, auf der
Stelle zur Tür drehen, dann gerade fahren), statt einen geraderen Weg zu
planen. Das wäre eine Änderung am Ablauf der Fahrt, nicht am Planer, und
ist nicht gebaut. Auswertung:
[anfahrt.py](archiv/20261215-pruefreihe-enge-tueren/anfahrt.py), Ausgabe
[anfahrt.txt](archiv/20261215-pruefreihe-enge-tueren/anfahrt.txt), je
Anfahrt
[anfahrten.json](archiv/20261215-pruefreihe-enge-tueren/anfahrten.json).

### 5.11 Einparken vor engen Türen (KONZEPT 10.32, 16.12.2026)

Gebaut nach 5.10 (Entscheidung KONZEPT 10.32): Vor Engstellen der
gespeicherten Karte unter 0,80 m endet die Etappe am **Parkpunkt** auf der
Türachse (freier Drehkreis 0,53 m: Haltebereich vorn des Kollisionsmonitors
plus Rauschen; genommen wird der Punkt mit dem meisten Platz). Der Regler
hält dort und dreht auf der Stelle zur Tür; der Knoten wartet, bis Amadeus
still steht (der Antrieb läuft nach), dann geht die nächste Etappe gerade
hindurch. Der Baum fährt Etappe um Etappe bis zum echten Ziel; ein
Parkpunkt zählt nie als Ziel. Regel `robot_navigation/einparken.py`, Knoten
`tuerweg_planer` mit `art einparken`, Bäume
`navigate_to_pose_raumfahrt_einparken.xml` (und mit Freikommen); Tests mit
Gegenprobe (Regel 42, Knoten 19 Mutanten gefangen).

Vier Fassungen, je eine Reihe auf allen zwölf Grundrissen (69 gemeinsame
gültige Fahrten; F = feine Felder, E = Einparken):

| | heute | F | F+LR | F+G+T neu | F+E1 | F+E2 | **F+E4** | F+E5 |
|---|---|---|---|---|---|---|---|---|
| angekommen (von 69) | 18 | 33 | 44 | 36 | 48 | 44 | **46** | 41 |
| unbenutzte Grundrisse 10 bis 13 (von 24) | 9 | 15 | 15 | 11 | 18 | 19 | **17** | 13 |
| durch 0,66 m (von 21) | 0 | 6 | 7 | 9 | 16 | 15 | **15** | 11 |
| durch 0,69 m (von 29) | 6 | 13 | 23 | 16 | 18 | 17 | **18** | 18 |
| gegen F, Bereich je Grundriss | | | −0,9 bis +22,9 | −9,6 bis +15,6 | +6,3 bis +23,7 | −0,5 bis +22,5 | **+2,5 bis +23,5** | −2,5 bis +18,5 |
| Fahrten unter 5 cm Abstand | 4 | 7 | 4 | 7 | 1 | 4 | **1** | 4 |

- **E1:** erste Fassung (mit dem Warten auf Stillstand, das der erste
  Probelauf verlangte: Der Antrieb drehte nach der Drehung am Parkpunkt gut
  2 s weiter auf 15° und blieb vor der Tür stehen).
- **E2:** dazu „geparkt hindurch ohne den Planer“ (der Planer fand mit
  seinem Kreis oft keinen Weg durch die Tür, vor der Amadeus schon stand)
  und „Start nah vor der Tür“.
- **E4, maßgeblich:** dazu bleibt der Parkpunkt beim Neuplanen (in E2
  rückte er mit jedem neuen Plan näher an die Tür, bis der Haltebereich
  beim Drehen die Laibung streifte; Grundriss 7 fiel auf 0 von 4), und eine
  festgesteckte Drehung unter 0,30 rad gilt als erledigt, wenn Amadeus still
  steht.
- **E5, zurückgenommen:** Die gerade Strecke prüfte der Knoten selbst statt
  des Planers. Das verhinderte Neuplanen mitten in der Tür, nahm aber den
  zweiten Versuch, wenn der Regler in der Tür anhält (11 statt 15 durch
  0,66 m).

**Was es bewirkt:** An den engen Türen kommt Amadeus mit Einparken im
Median 2 cm neben der Mitte und 1 bis 2° schräg an (ohne: 9 bis 15 cm und
22 bis 29°), gut ausgerichtet 28 von 39 Anfahrten (ohne: höchstens jede
vierte), durch 32 von 41. **Gegen feine Felder allein: +13 von 69**, auf
keinem Grundriss mehr als eine Fahrt schlechter, im Bereich je Grundriss
gesichert (+2,5 bis +23,5); auf den unbenutzten Grundrissen 17 gegen 15.
Gegen die Regler-Einstellung (F+LR) +2, nicht unterscheidbar, aber mit
weniger Drehen (−105°, −9 s je Fahrt). **Kosten gegen F:** rund +12 s und
+29° Drehen je Fahrt.

**Sicherheit:** In allen 282 gültigen Fahrten mit Einparken keine
Berührung, kleinster Abstand 4,2 cm (E4: 4,8 cm). Die Szenarien zum Schutz (NOT-AUS, auch nur am
Tor, Laserausfall, Hindernis im Haltebereich, versperrter Weg, Sperre geht
weg) bestehen wie bisher; die Kiste auf dem Weg umfährt Amadeus in 5 von 6
Läufen (einmal steht er 11 cm davor). Von den Fahrszenarien bestehen 19
von 24 (F 17).

**Über den echten Start geprüft:** Der Schalter `einparken:=true` im Start
(lokaler Zweig, Abschnitt 7) fuhr in der Simulation die Grundrisse 5 und
10 mit 10 von 12 (so oft wie der Versuchsstand); in allen 12 Fahrten war
der Schalter nachweislich wirksam und die Befehlskette wie verlangt.

**Grenzen:**

- **Neuplanen mitten in der Tür:** Der Baum prüft den Weg zweimal je
  Sekunde mit dem Kreis des Planers; an 66 cm kann er die gerade Strecke
  dann ungültig nennen und mitten in der Tür neu planen (Szenario
  durch_tuer). Die Gegenmaßnahme (E5) kostete mehr, als sie half; am
  Roboter beobachten (Küchentür 66 cm).
- **Ohne Platz zum Drehen kein Einparken:** In Fluren unter rund 1,10 m,
  in engen Räumen oder an Möbelstellen fährt Amadeus wie ohne Schalter.
- **„Weg versperrt“ bleibt,** wenn der Planer schon die nächste enge Tür
  mit seinem Kreis für zu hält; die Planer-Grenze (G) ist mit Einparken
  nicht geprüft.
- **Streuung:** Zwischen den Fassungen wechselt das Ergebnis in 25 von 69
  Fahrten; Unterschiede von wenigen Fahrten zwischen E1, E2 und E4 sind
  nicht zu deuten. Alle vier Fassungen liegen über F (+8 bis +15).

Daten: Reihen E1, N-E1, B-E1 bis E5 in
[fahrten.json](archiv/20261215-pruefreihe-enge-tueren/fahrten.json),
Tabelle „Einparken“ in
[tabellen.md](archiv/20261215-pruefreihe-enge-tueren/tabellen.md),
Anfahrten in
[anfahrt.txt](archiv/20261215-pruefreihe-enge-tueren/anfahrt.txt),
Szenarien in
[szenarien.json](archiv/20261215-pruefreihe-enge-tueren/szenarien.json),
Kiste in [kiste.json](archiv/20261215-pruefreihe-enge-tueren/kiste.json).

## 6. Bewertung der Wege

| | nur feine Felder | + Regler-Einstellung | + Türweg + Planer-Grenze (Neubau) |
|---|---|---|---|
| angekommen, zwölf Grundrisse (von 70) | 34 (heute 18) | 44 | 36 |
| angekommen, vier unbenutzte Grundrisse (von 24) | 15 (heute 9) | 15 | 11 |
| belegt | gesichert besser als heute | nicht bestätigt | kein Gewinn |
| Fahrzeit / Drehen | – | rund +20 s und +90 bis 150° je Fahrt | wie Felder |
| Änderung | ein Wert | drei weitere Werte | ein neuer Knoten und ein Wert |
| Risiko am Roboter | Rechenlast am Jetson; an der engsten Stelle bis rund 1 cm weniger Abstand als heute | mehr Drehen auf der Stelle, die Schwachstelle am echten Antrieb (K-6e bis K-6j) | neuer Code zwischen Baum und Planer |

## 7. Empfehlung

1. **Feine Felder an den Roboter**, als eigene Stufe mit eigener Freigabe,
   frühestens nach dem Bericht zu K-6p (das Profil liegt im Startpaket, das
   K-6p unverändert prüft). Vorher am Jetson ohne Antrieb messen, ob der
   Regler seinen Takt hält. Die Änderung ist fertig (ein Wert, Vertragstest),
   liegt aber nur auf einem lokalen Zweig, bis K-6p berichtet ist.
2. **Keine zweite Stufe jetzt.** Weder die Regler-Einstellung noch der
   Türweg haben die Bestätigung auf unbenutzten Grundrissen bestanden.
3. **Den Türweg ruhen lassen.** Der Neubau bleibt im Paket
   `robot_navigation` (getestet, nicht verdrahtet); der Schalter im Start,
   im Startskript, in der Prüfung und in der Simulation liegt fertig auf
   einem lokalen Zweig und wird nicht übernommen, solange der Türweg keinen
   Gewinn zeigt.
4. **Nachtrag 16.12.2026 (5.11): Einparken als zweiter Schalter.** Das
   Einparken ist die erste zweite Stufe, die gegen die feinen Felder allein
   gesichert gewinnt und auch auf den unbenutzten Grundrissen vorn liegt.
   Am Roboter mit den feinen Feldern als Schalter `einparken` (Vorgabe
   aus), wie Christopher entschieden hat (KONZEPT 10.32): dieselben Ziele
   abwechselnd mit und ohne Schalter, besonders durch die Küchentür.
   Start, Startskript, Prüfung und Simulation liegen fertig auf dem
   lokalen Zweig `bau/einparken-start` (darunter die feinen Felder) und
   kommen nach dem Bericht zu K-6p auf den Branch.
5. **Was danach kommt, sollte der Roboter zeigen.** Die erste Fahrt mit
   feinen Feldern sagt, wo Amadeus in der echten Wohnung noch scheitert:
   ob schräg vor Türen (dann lohnt es, am Einfahren vor der Tür zu
   arbeiten, nicht am Weg; Abschnitt 5.10), ob mit
   „Weg versperrt“ (dann am Planer) oder anderswo.
6. **Nicht weiterverfolgen:** ohne Polster fahren, nur am Planer drehen,
   gröbere oder noch feinere Felder.

Welche Stufe wann an den Roboter geht, entscheidet der Projektinhaber; jede
Sitzung mit Antrieb braucht wie bisher ihre eigene festgehaltene Freigabe.

## 8. Grenzen und Nebenbefunde

### 8.1 Grenzen der Simulation

- **Andere Fassung von ROS und Nav2:** Die Simulation läuft unter ROS 2
  Jazzy mit Nav2 1.3, der Roboter unter Humble mit Nav2 1.1.20. Alle Stufen
  ändern Werte von Regler, Kostenkarte oder Planer; Abweichungen im Detail
  sind möglich.
- **Ideale Messung:** Odometrie ideal, Laser ideal bis auf 1 cm Rauschen,
  Karte fehlerfrei aus der gespielten Welt gerechnet. Der Gewinn der feinen
  Felder hängt am Verhältnis von Rauschen zu Feldgröße (KONZEPT 2.32); der
  echte Laser rauscht anders.
- **Ebene Welt:** Was nur unter oder über der Laserebene vorsteht
  (Sockelleisten, Zargen, Türblätter), gibt es in der Simulation nicht.
  „Keine Berührung“ gilt für diese Welt.
- **Nichts unter 66 cm:** Die engste Stelle aller Grundrisse ist 66 cm.
- **Ein Tempo, Schalter auf Vorgabe:** Alle Fahrten mit 0,10 m/s, ohne
  Wiederfinden und ohne Zurücksetzen. Am Roboter liefen die letzten Fahrten
  mit Wiederfinden.
- **Der echte Antrieb dreht träger;** die Zahlen vergleichen Varianten, sie
  sagen nicht vorher, wie oft Amadeus in der Wohnung ankommt.

### 8.2 Grenzen der Auswertung

- **Eine Familie von Grundrissen:** acht erfundene Flurwohnungen mit
  derselben Raumfolge und denselben sechs Strecken; Wandstärke und Türlage
  wiederholen sich. Große Räume, andere Engstellen und Hindernisse, die
  nicht in der Karte stehen, sind nicht geprüft.
- **Je Variante eine Reihe je Grundriss-Satz.** Unterschiede unter etwa 8
  Ankünften von 46 sind nicht gesichert.
- **Viele Vergleiche, eine Bezugsreihe:** rund 20 Bereiche ohne Korrektur
  für die Zahl der Vergleiche; alle Vergleiche „gegen feine Felder“ hängen
  an derselben einen Reihe je Grundriss-Satz.
- **Einzelne Reihen streuen stark:** Derselbe Stand (Türweg mit
  Planer-Grenze, erster Bau) kam auf Grundriss 1 einmal 2-, einmal 5-mal
  von 6 an, auf Grundriss 4 einmal 4-, einmal 2-mal. Unterschiede unter
  etwa 4 von 24 in einer Reihe sagen darum wenig; erst die Summe über
  viele Grundrisse trägt.
- **Rechnerlast:** In den sechs Reihen des Versuchsplans vom Mittag des
  15.12. kamen Nachrichten öfter verspätet an als in den übrigen (im Median
  240 bis 410 Verspätungen über 30 ms je 100 s gegen 70 bis 240), am
  häufigsten in den beiden Reihen „Planer-Grenze ohne Türweg“. Ein Einfluss
  auf das Ankommen ist nicht belegt (die beste Reihe hatte 289), aber auch
  nicht ausgeschlossen.
- **Der Türanflug-Knoten ist ein Versuch**, kein Produktcode: Nahe vor einer
  Tür (unter 0,6 m) fällt er auf den Weg des Planers zurück.

### 8.3 Nebenbefunde

- **Startlokalisierung:** In Grundriss 7 kommt die Lokalisierung am
  Startplatz „West“ fast nie hoch (33 von 35 Versuchen scheitern, kein
  `map`-Rahmen binnen 120 s), obwohl die Startplatzsuche den Platz als
  eindeutig bewertet. Der Ausfall ist nicht fest, sondern schwankt. Das
  betrifft nicht die Türen, gehört aber angesehen.
- **Eine Fahrt endete wegen verlorener Lokalisierung** (Felder +
  Regler-Einstellung, Grundriss 7, nach 10,6 m): Der Wächter entzog die
  Freigabe. Sie ist die einzige solche unter 632 Fahrten.

### 8.4 Was die Gegenprüfung geändert hat

Zwei unabhängige Prüfer haben den ersten Stand des Berichts gegengelesen.
Der eine hat alle Tabellen aus den Rohdaten nachgerechnet (ohne die
Auswertung des Berichts zu benutzen), der andere Schlüsse und Statistik
geprüft. Die Zahlen stimmten bis auf drei Rundungen. Berichtigt wurden:

- „Gesichert besser“ gilt nur für feine Felder gegen heute; für die vier
  Kombinationen steht jetzt „deutlicher Hinweis“.
- „Gleich wirksam“ ist gestrichen; die Kombinationen sind nicht zu
  unterscheiden und lösen zum Teil verschiedene Strecken.
- Das Zusammenwirken von Planer-Grenze und Türweg stammt aus einem einzigen
  Grundriss; es steht jetzt als offen da.
- Die Kosten der Regler-Einstellung waren mit dem kleinsten von vier Werten
  angegeben; jetzt steht die Spanne da.
- „Scheitert am Planer“ war nach dem Endtext gezählt, nicht nach der
  Ursache; die Zeilen heißen jetzt, wie sie gezählt sind.
- „Fast immer an Türen von 66 und 69 cm“ stimmte nicht (knapp die Hälfte bis
  gut zwei Drittel); Nenner und Orte stehen jetzt in 5.7.
- Mit feinen Feldern sinkt der kleinste Abstand; die Zeile „Fahrten unter
  5 cm“ ist wieder da.
- Die Reihenfolge der Empfehlung folgte aus dem Aufwand, nicht aus den
  Daten; die zweite Stufe ist jetzt offen.
- Grenzen der Simulation ergänzt (8.1), Nachprüfungen angesetzt (5.8).

## 9. Nachvollziehen

- Je Fahrt: [fahrten.json](archiv/20261215-pruefreihe-enge-tueren/fahrten.json)
  (37 Reihen der Prüfreihe, seit 5.11 dazu zwölf des Einparkens; angekommen,
  Ende, Abstand, Halte, Durchfahrten, Dauer, Drehweg), alle Tabellen daraus mit
  [auswertung.py](archiv/20261215-pruefreihe-enge-tueren/auswertung.py),
  Ausgabe in
  [tabellen.md](archiv/20261215-pruefreihe-enge-tueren/tabellen.md). Dort
  heißen die Reihen nach Kürzeln (V3 = F, V9 = F+L+R, V11 = F+G+P, T1 =
  F+Türweg, T5 = F+G+Türweg berichtigt und so weiter; die Liste steht im
  [README](archiv/20261215-pruefreihe-enge-tueren/README.md)).
- Vorhandene Szenarien je Variante:
  [szenarien.json](archiv/20261215-pruefreihe-enge-tueren/szenarien.json),
  Tabelle mit
  [szenarien_tabelle.py](archiv/20261215-pruefreihe-enge-tueren/szenarien_tabelle.py);
  Kiste auf dem Weg:
  [kiste.json](archiv/20261215-pruefreihe-enge-tueren/kiste.json).
- Wie gerade er an den Türen ankam (5.10):
  [anfahrt.py](archiv/20261215-pruefreihe-enge-tueren/anfahrt.py) über die
  Laufordner, je Anfahrt in
  [anfahrten.json](archiv/20261215-pruefreihe-enge-tueren/anfahrten.json),
  Tabellen in
  [anfahrt.txt](archiv/20261215-pruefreihe-enge-tueren/anfahrt.txt).
- Versuchsänderungen als Patch unter `tools/simulation/experimente/`:
  `versuch_v3_feinere_felder.patch` (F), `versuch_v5_tueranflug.patch`
  (P, L, R), `versuch_v11_felder_planer_tueranflug.patch` (F, G, P). Die
  übrigen Varianten sind dieselben Werte aus Abschnitt 4 in anderer
  Zusammenstellung. Der neue Türweg: `src/robot_navigation/robot_navigation/
  tuerweg.py` und `tuerweg_planer.py` (in den Versuchen wie P vor den
  Planer gesetzt).
- Neue Grundrisse: `raumfahrt_familie.manifest(nummer)` für die Nummern 5,
  6, 7, 9 und 10 bis 13 (rechnet jedes Mal dasselbe).

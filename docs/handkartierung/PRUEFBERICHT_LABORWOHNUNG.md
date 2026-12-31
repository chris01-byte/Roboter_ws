# Prüfbericht: Haltepunkt, Einparken und Zurücksetzen auf der Karte der Laborwohnung (Simulation, 19.12.2026)

Auftrag (Christopher, 19.12.2026): „baue jetzt noch was fehlt für den
Haltepunkt und dann simuliere einmal in der originalen Karte, die du jetzt
hast, zurücksetzen und einparken und validiere dann die Ergebnisse. Und dann
kannst du noch einmal Haltepunkte in der gesamten Karte simulieren und dann
erwarte ich einen ausführlichen Bericht und alle Ergebnisse.“

Alles hier stammt aus der Simulation in der Cloud (ROS 2 Jazzy, Nav2 wie am
Roboter eingestellt, Antriebsmodell aus den Messungen am Roboter). Gefahren
wurde auf der gespeicherten Karte der Laborwohnung (Entscheidung 10.36). Die
Karte, Bilder und Koordinaten liegen nur im Arbeitsordner der Sitzung, nicht im
Repository; hier stehen nur Abstände, Zählwerte und Raumnamen.

**Stand 19.12.2026, abgeschlossen.** 143 gültige Fahrten (103 auf der Karte
der Laborwohnung, 40 auf zwei erfundenen Grundrissen), keine Berührung.
Gebaut und getestet: der Haltepunkt in der Fahrt, die Simulation auf einer
gespeicherten Karte und drei Korrekturen, die erst die Fahrten zeigten. Am
Roboter ist nichts geändert; kein Auftrag mit Antrieb.

## 1. Ergebnis in Kürze

- **Der Haltepunkt funktioniert, wie er gedacht ist.** Amadeus fährt hin,
  dreht und steht genau auf der Linie durch die Tür: bei 43 Ankünften seitlich
  im Median 2,4 cm daneben (höchstens 6,2 cm), im Blick 1,6° (höchstens 5°).
  Für alle zehn engen Stellen der Wohnung fand die Regel einen guten
  Vorschlag; sieben davon sind aus jeder Richtung anfahrbar.
- **Durch die beiden engen Türen dieser Wohnung bringt er Amadeus in der
  Simulation trotzdem nicht öfter.** Küche und Bad (je beide Richtungen,
  zwei Rauschmuster, 8 Fahrten je Variante): heute 2 von 8, Einparken 1 von
  8, Zurücksetzen 1 von 8, Haltepunkte 1 von 8, die Kombinationen 1 von 4.
  Labor und Wohnzimmer gelingen in jeder Variante (je 4 von 4).
- **Warum:** Auf der geraden Linie hat der Körper an der Küche 8,0 cm Luft
  je Seite, am Bad 6,8 cm (Labor und Wohnzimmer 12 bis 14,5 cm). Beim
  Anfahren schwenkt Amadeus bis 9° und läuft bis 5,6 cm neben die Linie;
  dann meldet der Regler „collision ahead“ und hält. In die Küche kommt der
  Haltepunkt gar nicht zum Zug: Der Haltebereich des Kollisionsmonitors
  braucht beim Drehen 0,53 m Radius, vor der Nische gibt es höchstens
  0,43 m. Ohne diesen Haltebereich beim Drehen wäre der Haltepunkt der Küche
  aus jeder Richtung anfahrbar.
- **Zurücksetzen:** In 29 Anfragen fuhr Amadeus einmal zurück (0,19 m
  gerade, sauber), sonst „Haltebereich belegt“, „keine Engstelle“ oder
  „Spur zu kurz“ – wie am Roboter in K-6q (0 von 22).
- **Die Simulation trifft den Roboter** (Abschnitt 4): dieselben Türen
  scheitern, mit denselben Meldungen, in ähnlicher Häufigkeit.
- **Gegen Overfitting:** Auf zwei erfundenen Grundrissen kam Amadeus mit
  dem Einparken allein 9- von 11-mal an, mit Haltepunkten an allen engen
  Stellen nur 5- von 12-mal. Ein Haltepunkt vor einer Tür, die er ohnehin
  schafft, kann ihn in eine Ecke führen. **Haltepunkte gehören nur an
  Stellen, die sonst scheitern, und nur, wo die gerade Linie genug Luft
  hat.**
- **Drei Fehler im neuen Code** fand erst die Simulation; alle behoben, mit
  Tests (Abschnitt 2.2). Der wichtigste betraf auch das Einparken ohne
  Haltepunkte: Eine Neuplanung während „gerade hindurch“ schickte Amadeus
  zurück zum Parkpunkt.
- **Empfehlung** (Abschnitt 9): Den Haltepunkt behalten und die App dafür
  bauen, ihn aber nicht als Lösung für Küche und Bad ansehen. Für diese beiden
  Türen liegt der Hebel in der Schutzkette (Haltebereich beim Drehen,
  Kollisionsprüfung des Reglers in der geraden Durchfahrt); das ist eine
  eigene Entscheidung mit eigener Prüfung.

## 2. Was gebaut wurde

### 2.1 Haltepunkt in der Fahrt (KONZEPT 10.35)

Ein Haltepunkt ist ein vom Menschen gesetzter Punkt mit Blickrichtung vor
einer schwierigen Durchfahrt. Amadeus fährt zuerst dorthin, dreht auf der
Stelle in die Blickrichtung und fährt dann gerade hindurch. Das Wissen über
die Wohnung steht in den Daten der Wohnung, nicht im Code.

- **Regel** (`robot_navigation/haltepunkt.py`, ohne ROS): prüfen (steht frei,
  Durchfahrt voraus, gerade Strecke frei, seitliches Spiel, aus welchen
  Richtungen er ankommen und drehen kann), einrasten (grob getippten Punkt
  mittig rücken und ausrichten), zuordnen (welcher Haltepunkt blickt auf eine
  enge Stelle des Wegs), Etappe bis zum Haltepunkt, Einfahrt (Wendepunkt mit
  Platz für eine ganze Drehung, von dort gerade heran), Vorschlag (für App und
  Simulation).
- **Ablage**: eine Datei je Karte, benannt nach dem Fingerabdruck der Karte
  (`~/.local/share/amadeus/haltepunkte/<Fingerabdruck>.json`), geprüft und
  atomar geschrieben. Eine Datei einer anderen Karte gilt nie.
- **Knoten** `tuerweg_planer` (nur mit `einparken:=true`): lädt die Datei der
  gebundenen Karte, prüft sie bei jeder Planung auf Änderungen, beendet die
  Etappe am Haltepunkt statt am Parkpunkt der Regel (auch vor Durchgängen ab
  0,80 m), meldet „Einparken: Etappe bis zum Haltepunkt …“. Taugt ein
  Haltepunkt gerade nicht, gilt die Regel des Einparkens, und die Meldung nennt
  den Grund.
- **Start**: Parameter `haltepunkte_ordner`, Stand-Prüfung des Moduls.

Nicht gebaut: das Setzen in der App (Xcode ist hier nicht verfügbar). Die
Regel `vorschlagen`/`einrasten` und die Ablage sind dafür fertig.

### 2.2 Was die Simulation an Fehlern fand (behoben, je mit Test)

Die Fahrten auf der echten Karte und die Gegenprobe auf erfundenen
Grundrissen fanden drei Fehler im neuen Code. Alle drei sind behoben und durch
Tests festgehalten, die am alten Code fehlschlagen:

| | Befund | Wirkung vorher | Behebung |
|---|---|---|---|
| 1 | Haltepunkt nah am Start (Fahrziel Flur 0,27 m vor dem Haltepunkt der Küche), Ankunft 65° schräg, frei 60° | keine Einfahrt gesucht; Tür ausgeschlossen, Meldung ohne Grund | Einfahrt auch nah am Start, wenn er sonst nicht drehen kann; Meldung „Ankunft am Haltepunkt nicht frei“ |
| 2 | Vorgeschlagene Blickrichtung 3,1444 (über π) | Ablage lehnte die ganze Datei ab, keine Fahrt startete | Richtung beim Einrasten und in der Ablage auf -π..π |
| 3 | Neuplanung während „gerade hindurch“ (Planer hielt den Weg in der engen Tür für ungültig) | Knoten schickte Amadeus zurück zum Haltepunkt; die Fahrt pendelte bis zum Ende der Fahrzeit | Die Etappe merkt sich die Tür; bis hinter die Tür geht es gerade weiter |

Befund 3 betrifft auch das Einparken ohne Haltepunkte. Er trat in der
Gegenprobe (zwei Haltepunkte hintereinander, 4,35 m in 270 s) und an der
Küchentür der Laborwohnung auf.

### 2.3 Simulation auf einer gespeicherten Karte (RasterWelt)

Die Simulation baut die Welt jetzt auch aus einer gespeicherten Karte: belegt
und unbekannt sind fest, auf feinen Feldern von 1 cm; dünne Teile behalten
ihren Grat. Jede Wandfläche weicht um 2 cm zurück, weil die Handkarte Wände
eine Zelle zu weit im Raum zeigt (Küchentür gemessen 0,68 m, auf der Karte
0,61 bis 0,62 m; mit 2 cm hat die Küchentür auf der Fahrlinie 0,685 m). Das
Produkt bekommt die gespeicherte Karte selbst, wie am Roboter.

## 3. Verfahren

- **Welt**: RasterWelt aus der gespeicherten Karte (Fassung vom 07.12.2026,
  Raster 3 cm), Wandversatz 2 cm. Laser mit 1 cm Rauschen, zwei verschiedene
  Rauschmuster (Saat 7 und 11). Antrieb wie K-6j (Anfahr- und Bremszeit
  100 ms), Odometrie ideal.
- **Routen**: acht Fahrten zwischen den Fahrzielen der App, die zusammen alle
  zehn engen Stellen je Richtung enthalten: Flur ↔ Küche, Flur ↔ Bad,
  Flur ↔ Labor, Flur ↔ Wohnzimmer. Das Schlafzimmer hat keine Route: Der Planer
  findet mit seinem Kreis von 0,28 m keinen Weg hinein (wie 10.24).
- **Varianten**, je mit dem Start wie am Roboter:
  - a **heute**: feine Felder, keine Schalter;
  - b **Einparken** (`einparken:=true`, Regel 10.34);
  - c **Zurücksetzen** (`freikommen:=true` mit Wiederfinden `suchen` und
    `wiederfinden_bewegung_scharf`, wie in den Reihen auf G4);
  - d **Einparken und Zurücksetzen**;
  - e **Haltepunkte**: Einparken mit je einem Haltepunkt an allen zehn engen
    Stellen (Vorschlag der Regel, ohne Handarbeit);
  - f **Haltepunkte und Zurücksetzen**.
- **Umfang**: Saat 7 alle acht Routen, Saat 11 nur die vier Routen durch die
  engen Türen (Küche, Bad). Mit dem korrigierten Knoten (Befund 3)
  wiederholt: b und e (beide Saaten), d und f (Saat 7, enge Türen). Je Fahrt
  ein Lauf; kein Lauf wurde wiederholt, um eine Zahl zu erreichen.
- **Ungültige Läufe**, gekennzeichnet und genau einmal wiederholt:
  - Am Fahrziel Bad war der Vollscan der Simulation nicht eindeutig
    (1,146 < 1,15). Festgelegt vor der Wiederholung: Start dort mit 15° nach
    rechts gedrehtem Blick (1,174), der Ort bleibt.
  - Zwei Fahrten unterbrach ein Neustart der Sitzung; eine weitere wurde nicht
    bereit (Start nach 120 s).
- **Gültig** ist eine Fahrt, wenn der Stapel bereit war (Vorbedingung der
  Simulation). Gezählt: angekommen, woran gescheitert (Weg versperrt = der
  Planer fand wiederholt keinen Weg; Regler = Nav2 brach ab), Berührung,
  kleinster Abstand des Körpers, Halte des Kollisionsmonitors, „collision
  ahead“ des Reglers, Anfragen und Rückfahrten des Zurücksetzens, Etappen am
  Haltepunkt oder Parkpunkt.

## 4. Trifft die Simulation den Roboter?

Bevor die Varianten bewertet werden: Zeigt die Simulation auf dieser Karte,
was am Roboter in K-6j, K-6o und K-6q gemessen wurde? Verglichen mit dem Stand
„heute“ (feine Felder) und den Schaltern, wie sie in K-6q liefen:

| | Roboter (K-6q, 18./19.12.) | Simulation (diese Reihen) |
|---|---|---|
| Küche mit feinen Feldern | 2 von 8 Starts angekommen; vier Fahrten endeten an der Tür im Regler, bis 155-mal „collision ahead“ | 1 von 4 (heute, beide Richtungen, zwei Rauschmuster); die anderen enden an der Tür, 42- bis 63-mal „collision ahead“ |
| Kollisionsmonitor in der Tür | hielt 7-mal (Durchgang 1), Laserpunkte im Haltebereich | hielt in 1 bis 5 Fahrten je Variante, an Küche und Bad |
| Planer fand keinen Weg | 3-mal | an den engen Türen 5 bis 14 Meldungen je Variante und Saat, an den breiten nie |
| Einparken vor den engen Türen | nie („kein Platz zum Drehen davor“, „kein freier Punkt dahinter“) | nie vor Küche und Bad, mit denselben Gründen; vor der Labortür einige Male (neue Regel 10.34, wie in 2.39 berechnet) |
| Zurücksetzen | in 0 von 22 Halten zugelassen: meist keine Spur, oder der Haltebereich belegt | 29 Anfragen, 1 Rückfahrt: 16-mal Haltebereich belegt, 9-mal keine Engstelle, 3-mal Spur zu kurz |
| Labor und Wohnzimmer | durchfahren (K-6j, K-6q) | in allen gültigen Fahrten aller Varianten angekommen |
| Berührung | keine | keine (kleinster Abstand des Körpers 4,5 cm) |

**Ja, die Simulation trifft den Roboter**, in der Richtung und in der Größe:
Die beiden engen Türen (Küche, Bad) scheitern meist, an denselben Stellen und
mit denselben Meldungen; die breiten Türen gehen. Das Zurücksetzen greift in
dieser Wohnung so selten wie am Roboter.

Zwei Unterschiede sind bekannt: Die Simulation hat keine Sensor-Aussetzer
(K-6q: 7 von 22 Fahrten endeten daran), und an der Badtür ist ihre Welt
enger als die Wirklichkeit wohl ist (Abschnitt 8.3).

## 5. Ergebnisse der Fahrten

### 5.1 Alle Varianten (Karte der Laborwohnung)

Angekommen von gültigen Fahrten; b und e mit dem korrigierten Knoten (beide
Saaten), d und f mit dem korrigierten Knoten nur Saat 7 an den engen Türen,
dazu in Klammern der Stand vor Befund 3:

| | heute | Einparken | Zurücksetzen | Einparken + Zurücksetzen | Haltepunkte | Haltepunkte + Zurücksetzen |
|---|---|---|---|---|---|---|
| Küche und Bad (je 2 Richtungen, 2 Saaten) | 2/8 | 1/8 (alt 1/8) | 1/8 | 1/4 (alt 0/7) | 1/8 (alt 1/8) | 1/4 (alt 0/8) |
| Labor und Wohnzimmer (Saat 7) | 4/4 | 4/4 | 4/4 | (alt 4/4) | 4/4 | (alt 4/4) |
| Berührung | 0 | 0 | 0 | 0 | 0 | 0 |
| kleinster Abstand des Körpers | 5,2 cm | 4,5 cm | 5,8 cm | 6,5 cm | 5,6 cm | 5,3 cm |
| Rückfahrten des Zurücksetzens (Anfragen) | – | – | 0 (7) | 0 (3, alt 0 von 7) | – | 1 (4, alt 0 von 8) |
| „Planer fand keinen Weg“ an Küche und Bad (d, f: nur Saat 7) | 21 | 21 | 26 | 14 | 17 | 5 |
| dasselbe an Labor und Wohnzimmer | 0 | 0 | 0 | 0 | 0 | 0 |

Je Route (an = angekommen; v = Weg versperrt; r = Regler hielt;
korrigierter Stand für b und e):

| Route | Saat | heute | Einparken | Zurücksetzen | Haltepunkte |
|---|---|---|---|---|---|
| Flur → Küche | 7 | v | r | r | v |
| Küche → Flur | 7 | r | **an** | r | r |
| Flur → Bad | 7 | **an** | v | r | v |
| Bad → Flur | 7 | v | v | v | v |
| Flur → Küche | 11 | **an** | v | r | v |
| Küche → Flur | 11 | r | r | **an** | **an** |
| Flur → Bad | 11 | v | v | v | v |
| Bad → Flur | 11 | v | v | v | v |
| Flur → Labor | 7 | an | an | an | an |
| Labor → Flur | 7 | an | an | an | an |
| Flur → Wohnzimmer | 7 | an | an | an | an |
| Wohnzimmer → Flur | 7 | an | an | an | an |

Jede Variante kommt an den engen Türen in einer bis zwei von acht Fahrten
durch, aber nie in derselben: Das ist Zufall des Rauschens, kein
Unterschied der Varianten. **Keine Variante macht die engen Türen dieser
Wohnung verlässlich.**

### 5.2 Einparken

Vor Küche und Bad parkte die Regel nie ein: 98-mal „kein Platz zum Drehen
davor“, 17-mal „nah an Start oder Ziel“ (das Fahrziel Flur liegt 0,3 bis
0,6 m vor beiden Türen), 11-mal „kein freier Punkt dahinter“. Vor der
Labortür parkte sie in drei Fahrten und kam jedes Mal an. Das deckt sich
mit K-6q und mit der Rechnung in 2.39.

### 5.3 Zurücksetzen

29 Anfragen in allen Fahrten mit `freikommen` (16-mal Haltebereich belegt,
9-mal keine Engstelle, 3-mal Spur zu kurz), eine Rückfahrt (Haltepunkte
und Zurücksetzen, Flur → Bad): 0,194 m gerade zurück, höchstens 3,6 cm/s,
3 mm neben der Spur, 5 mm Überstand. Danach fuhr Amadeus wieder gerade auf
die Badtür zu und hielt an derselben Stelle. Die übrigen Anfragen wurden
abgelehnt: Haltebereich belegt (der Kollisionsmonitor sieht direkt vor
Amadeus etwas), keine Engstelle (der Laser zeigt dort keine), Spur zu kurz
(er hatte vor dem Halt gedreht). Eine Rückwärtsbewegung außerhalb des
Zurücksetzens gab es nicht (eine Drift von 3 cm beim Drehen auf der Stelle
ist keine Fahrt).

### 5.4 Haltepunkte in der Fahrt

- 43 Ankünfte an einem Haltepunkt mit anschließender gerader Durchfahrt,
  14 davon über eine Einfahrt (alter und korrigierter Stand zusammen).
- **Ankunft:** seitlich im Median 2,4 cm, höchstens 6,2 cm; Blick im Median
  1,6°, höchstens 5,0°.
- **Abgelehnt** wurden Haltepunkte, wo die Rechnung es vorhersagt: H8 (aus
  dem Bad) 60-mal „Ankunft am Haltepunkt nicht frei“, H4 (in die Küche)
  10-mal; „Start zwischen Haltepunkt und Engstelle“ nur nach einer
  gescheiterten geraden Durchfahrt.
- **Gerade Durchfahrt:** Labor und Wohnzimmer jedes Mal; Küche (hinaus) in
  zwei von drei Fahrten mit korrigiertem Knoten, Bad (hinein) nie. Wo es
  scheitert, hält der Regler mit „collision ahead“ (Abschnitt 8).
- **Dauer:** Angekommene Fahrten mit Haltepunkten dauern im Median 95 s,
  heute 77 s (Halt und Drehen an jeder Tür).

## 6. Haltepunkte auf der ganzen Karte

Für jede der zehn engen Stellen (je Richtung) hat die Regel `vorschlagen`
einen Haltepunkt mit dem Urteil „gut“ gefunden (auf der Linie durch die
Engstelle, 0,6 bis 2,0 m davor, eingerastet). Gerechnet auf der gespeicherten
Karte, mit der Drehprüfung wie im Knoten (Kontur plus Haltebereich des
Kollisionsmonitors, mit Rand):

| | Stelle (Fahrtrichtung) | Breite Karte [m] | Haltepunkt vor der Mitte [m] | Drehen frei links / rechts [°] | ganze Drehung | Einfahrt | ohne Haltebereich links / rechts [°] |
|---|---|---|---|---|---|---|---|
| H0 | Wohnzimmertür, aus dem Wohnzimmer | 0,73 | 1,10 | 120 / 20 | nein | nein | 125 / 30 |
| H1 | Durchgang Labor/Wohnzimmer → Flur | 0,89 | 0,68 | 180 / 180 | ja | ja | 180 / 180 |
| H2 | Labortür, ins Labor | 0,75 | 0,70 | 180 / 180 | ja | ja | 180 / 180 |
| H3 | Flur → Bad | 0,61 | 0,60 | 180 / 180 | ja | ja | 180 / 180 |
| H4 | Flur → Küche | 0,61 | 1,10 | 145 / 60 | nein | nein | 180 / 180 |
| H5 | Durchgang Flur → Labor/Wohnzimmer | 0,89 | 1,30 | 180 / 180 | ja | nein | 180 / 180 |
| H6 | Wohnzimmertür, ins Wohnzimmer | 0,73 | 0,90 | 180 / 180 | ja | nein | 180 / 180 |
| H7 | Labortür, aus dem Labor | 0,75 | 1,30 | 180 / 180 | ja | ja | 180 / 180 |
| H8 | Bad → Flur | 0,61 | 0,80 | 0 / 145 | nein | nein | 0 / 145 |
| H9 | Küche → Flur | 0,62 | 1,39 | 180 / 180 | ja | ja | 180 / 180 |

„Drehen frei links 145“ heißt: Er darf mit dem Blick bis 145° nach links
gedreht ankommen und dreht dann zur Durchfahrt. „Ganze Drehung“: Am
Haltepunkt geht jede Ankunft. „Einfahrt“: Es gibt einen Wendepunkt mit Platz
für eine ganze Drehung, von dem er gerade und drehbar heranfährt. Die letzte
Spalte rechnet ohne den Haltebereich vorn (nur gepolsterte Kontur).

Was daraus folgt:

- **Sieben von zehn Haltepunkten sind uneingeschränkt nutzbar**: Dort kann
  Amadeus sich ganz drehen; woher er kommt, ist gleich.
- **Drei sind eingeschränkt**, alle an Stellen mit einer Wand oder Ecke direkt
  neben der Anfahrt:
  - **H4 (in die Küche)**: Den Flur entlang kommt er gut 70° nach rechts
    gedreht an, frei sind 60°; vom Fahrziel Labor oder Wohnzimmer 110 bis 120°.
    Einen Wendepunkt mit ganzer Drehung gibt es auf der ganzen Türlinie
    nicht (höchstens 0,43 statt 0,53 m Radius frei). Nur vom Bad her (Ankunft
    100° links) geht es. **Ohne den Haltebereich vorn wäre H4 voll drehbar.**
  - **H8 (aus dem Bad)**: Nach links ist gar keine Drehung frei; vom Fahrziel
    im Bad (0,38 m entfernt) kommt er 35° nach links gedreht an. Daran ändert
    auch der Haltebereich nichts: Das Bad ist für eine Drehung vor der Tür zu
    klein.
  - **H0 (aus dem Wohnzimmer)**: rechts nur 20° frei; vom Fahrziel im
    Wohnzimmer kommt er 74° nach rechts gedreht an. Dort ist die Tür aber
    0,73 m breit und wird ohnehin durchfahren (Abschnitt 5).
- **Am Haltepunkt steht Amadeus genau.** Gemessen in 43 Etappen:
  seitlich im Median 2,4 cm (höchstens 6,2 cm), im Blick im Median
  1,6° (höchstens 5,0°). Die Zieltoleranz des Reglers (0,15 m,
  0,15 rad) wird also bei weitem nicht ausgeschöpft; die Frage aus 2.39
  (Folgerung 4) ist damit für die Simulation beantwortet.

## 7. Gegenprobe auf erfundenen Grundrissen

Gegen Overfitting (10.14, 10.25): dieselben Haltepunkte, von derselben
Regel vorgeschlagen, auf zwei erfundenen Grundrissen der Familie G4
(Saaten 5 und 10, je sechs Fahrten, Türen 0,66 bis 0,87 m). Beide mit dem
korrigierten Knoten; 15 enge Stellen je Grundriss, an jeder ein Haltepunkt.

| | Einparken allein | Haltepunkte an allen engen Stellen |
|---|---|---|
| gültige Fahrten | 11 | 12 |
| angekommen | **9** | **5** |
| Berührung | 0 | 0 |
| kleinster Abstand des Körpers | 3,9 cm | 5,3 cm |

Die Haltepunkt-Fahrten scheiterten nicht an den engsten Türen, sondern an
Haltepunkten vor breiten Durchgängen (0,78 bis 0,87 m), die das Einparken
ohne Halt durchfährt: Der Weg zum Wendepunkt der Einfahrt führte direkt
hinter der vorigen Tür in eine Ecke, oder der Haltepunkt selbst lag so,
dass der Regler nicht hinkam. Vor dem korrigierten Knoten pendelte die
Fahrt bei zwei Haltepunkten hintereinander (Befund 3; 4,35 m in 270 s).

**Folgerung:** Ein Haltepunkt ist ein gezieltes Werkzeug. Überall gesetzt,
schadet er. Die App soll ihn nur für eine Stelle anbieten, an der Amadeus
scheitert, und vor dem Speichern zeigen, ob die gerade Linie genug Luft hat
(Abschnitt 9).

## 8. Warum die engen Türen dieser Wohnung scheitern

### 8.1 Küche, hinein: kein Platz zum Drehen vor der Nische

Die Küchentür liegt am Ende einer kurzen Nische, direkt daneben eine Wand.
Auf der ganzen Türlinie (0,6 bis 2,0 m vor der Tür) gibt es keine Lage, in der
sich Amadeus mit dem Haltebereich des Kollisionsmonitors (0,43 m nach vorn,
also 0,53 m Radius) ganz drehen kann; der beste Wendepunkt hat 0,43 m. Am
Haltepunkt darf er höchstens 60° nach rechts gedreht ankommen, den Flur
entlang kommt er gut 70° gedreht an. Die Fahrt zum Haltepunkt wird darum nie
freigegeben („Ankunft am Haltepunkt nicht frei“), und es bleibt der Weg des
Planers, der wie heute schräg in die Nische führt.

Rechnet man die Drehung nur mit der gepolsterten Kontur (ohne den Haltebereich
vorn), ist derselbe Haltepunkt aus jeder Richtung drehbar (180°/180°).
**Hier ist der Haltebereich des Kollisionsmonitors die Grenze, nicht die
Wohnung.**

### 8.2 Küche, hinaus: gerade auf der Linie, und der Regler hält trotzdem

Aus der Küche kommt Amadeus über die Einfahrt genau auf den Haltepunkt
(0,1 cm seitlich, 2° im Blick), dreht und fährt gerade los. Quer gemessen
ist die Nische auf der Linie 0,685 m breit; rechnet man die Kontur von
Amadeus (0,42 × 0,46 m) die Linie entlang, bleiben an der engsten Stelle
**8,0 cm** zur Wand (Ecke am Ende der Nische). Beim Anfahren schwenkt er bis
9° aus und läuft bis 5,6 cm neben die Linie (der Antrieb folgt kleinen
Lenkbefehlen träge, wie in K-6i gemessen), dann lenkt er zurück. 0,35 bis
0,4 m vor der Türmitte meldet der Regler „collision ahead“ (bis 153-mal) und
hält, 7 bis 8 cm von der Wand. Vor der Korrektur des Knotens (Befund 3)
schickte ihn danach die Neuplanung zurück zum Haltepunkt; jetzt bleibt er
auf der Linie und kommt in zwei von drei Fahrten durch.

Die Kollisionsprüfung des Reglers rechnet mit der Kontur plus 2 cm Polster
gegen die Felder der lokalen Kostenkarte (2,5 cm), in denen der Laser etwas
gesehen hat. Laserrauschen markiert Felder auch etwas vor der Wand; entlang
einer 0,5 m tiefen Nische trifft das irgendwann die gepolsterte Kontur. Das
ist derselbe Mechanismus wie in den Grundrissen G4 (Prüfbericht enge Türen,
5.10), nur dass dort die Türen in dünnen Wänden lagen: „mittig und gerade
→ fast immer durch“ gilt für eine Tür in einer dünnen Wand, nicht für eine
tiefe Nische.

### 8.3 Bad, hinein: die Linie hat nur 0,64 m

Am Bad steht Amadeus am Haltepunkt sehr genau (1,6 cm seitlich, 1° im Blick)
und fährt gerade los; der Regler hält mit „collision ahead“, 6,5 cm vor einer
Kante. Die engste Stelle der Fahrlinie ist dort nicht der Türrahmen, sondern
eine Ecke im Flur davor: in der Simulationswelt quer 0,64 m breit (Karte
0,62 m); die Kontur hat dort 6,8 cm Abstand zur Wand. Ob die Wirklichkeit dort so eng ist, ist nicht
gemessen; Christopher maß den Türrahmen mit 68 cm.

### 8.4 Bad, hinaus: kein Platz im Bad

Vom Fahrziel im Bad (0,38 m vor dem Haltepunkt) kommt Amadeus 35° nach links
gedreht an; nach links ist am Haltepunkt gar keine Drehung frei, auch nicht
ohne Haltebereich. Das Bad ist für Halt und Drehung vor der Tür zu klein.

### 8.5 Der Planer und die engen Türen

Auf der gespeicherten Karte sind Küche und Bad 0,61 bis 0,62 m breit. Der
Planer rechnet mit einem Kreis von 0,28 m; in der Tür bleiben ihm ein bis zwei
Felder von 3 cm. Markiert das Laserrauschen in der globalen Kostenkarte ein
Feld am Rand, ist die Tür für ihn zu: „Planer fand keinen Weg“, „Weg
versperrt“. Das erklärt die vielen Meldungen an den engen Türen (und keine an
den breiten). Nach dem Parken umgeht der Knoten das schon: Die gerade Strecke
durch die Tür prüft er selbst, der Planer plant erst ab hinter der Tür (seit
Befund 3 auch nach einer Neuplanung unterwegs).

## 9. Bewertung und Empfehlung

1. **Haltepunkt behalten, App dafür bauen** (Punkt tippen, einrasten,
   Urteil zeigen, speichern). Er ist allgemein, steht in den Daten der
   Wohnung und funktioniert dort, wo die gerade Linie Luft hat. Die App
   sollte zusätzlich anzeigen:
   - die Luft je Seite auf der Linie (Labor und Wohnzimmer 12 bis 14,5 cm:
     gut; Küche 8,0 cm, Bad 6,8 cm: „zu eng für eine gerade Durchfahrt“);
   - aus welchen Richtungen er ankommen darf, und ob es eine Einfahrt gibt;
   - einen Hinweis, Haltepunkte nur an Stellen zu setzen, an denen Amadeus
     scheitert.
   Die Grenze für „genug Luft“ (in der Simulation um 12 cm je Seite) ist
   eine Messgröße, kein Wert dieser Wohnung; sie muss am Roboter bestätigt
   werden.
2. **Für Küche und Bad dieser Wohnung reicht kein Haltepunkt.** Die Grenze
   liegt in der Schutzkette, an zwei Stellen, die schon in K-6q auffielen
   (Folgerung 2 in 2.38):
   - **Haltebereich beim Drehen.** Der Kollisionsmonitor hält auch, wenn
     Amadeus sich auf der Stelle dreht und etwas in den 12 cm vor seiner
     Kontur liegt. Mit dem Verfahren „Annäherung“ (Weg B, 10.23) prüfte er
     nur, was die Bewegung wirklich trifft. Dann wäre der Haltepunkt der
     Küche aus jeder Richtung anfahrbar, und das Einparken fände mehr
     Parkpunkte.
   - **Kollisionsprüfung des Reglers in der geraden Durchfahrt.** Bei 7 bis
     8 cm Luft meldet er „collision ahead“, weil Polster (2 cm), Felder
     (2,5 cm), Laserrauschen und die Abweichung beim Anfahren (bis 5,6 cm)
     zusammen mehr sind.
   Beides ändert Schutzbereiche und braucht eine eigene Entscheidung, einen
   eigenen Commit und eine eigene Prüfung (AGENTS.md, Regel 7). Die
   Simulation auf dieser Karte ist dafür jetzt der Prüfstand.
3. **Korrekturen an den Roboter.** Befund 3 (gerade weiter nach
   Neuplanung) betrifft jede Fahrt mit `einparken:=true`. Vor der nächsten
   Fahrt mit Einparken gehört der korrigierte Stand auf den Jetson (neuer
   Build, Prüfung ohne Antrieb wie K-6q Teil A).
4. **Zurücksetzen:** Der Auslöser greift in dieser Wohnung fast nie (wie
   K-6q). Ohne einen Auslöser, der auch aus dem Stand an der Tür greift, und
   ohne `RUECKWAERTS_PROBE` bringt der Schalter dort nichts.
5. **Der Planer und die engen Türen** (8.5): Solange die Karte die Türen
   0,61 m breit zeigt, schließt Laserrauschen sie für den Planer. Eine
   Nachkartierung mit sauberen Türrahmen oder ein Planer, der dort mit der
   Kontur statt mit dem Kreis rechnet, wären eigene Schritte.

**Nächster Schritt (Vorschlag):** Christopher entscheidet, ob (a) die App
für den Haltepunkt gebaut wird, (b) „Annäherung“ im Kollisionsmonitor in der
Simulation auf dieser Karte geprüft wird (nur Simulation, kein Roboter), und
(c) der korrigierte Stand mit einem neuen Build an den Jetson geht.

## 10. Grenzen

- **Wenige Fahrten.** Je Route und Variante eine bis zwei Fahrten. Das
  reicht, um Muster zu sehen (an den engen Türen scheitert jede Variante
  meist, an den breiten keine), nicht, um kleine Unterschiede zwischen den
  Varianten zu belegen. Unterschiede von einer Fahrt sind Rauschen.
- **Welt aus der Karte.** Die Wände der Simulation sind die Wände der
  Handkarte, um 2 cm zurückgesetzt. Wo die Karte falsch ist (offene oder
  geschlossene Türblätter, Möbel, die inzwischen anders stehen), ist es auch
  die Welt. An der Küchentür trifft die Breite die Messung (0,685 gegen
  0,68 m), am Bad ist die Fahrlinie mit 0,64 m vielleicht enger als in
  Wirklichkeit.
- **Keine Sensor-Aussetzer, ideale Odometrie, ideale Lokalisierung im Mittel.**
  Am Roboter beendeten Aussetzer in K-6q 7 von 22 Fahrten; das fehlt hier.
- **Laser mit 1 cm Rauschen.** Wie stark der echte Laser an diesen Wänden
  rauscht, ist nicht gemessen; davon hängt ab, wie oft der Regler „collision
  ahead“ meldet und wie oft der Planer die Tür für zu hält.
- **Alter und neuer Stand gemischt:** heute (a) und Zurücksetzen (c) liefen
  nur mit dem Stand vor Befund 3; sie benutzen den betroffenen Knoten nicht
  (ohne `einparken`). Einparken und Haltepunkte (b, e) liefen mit dem
  korrigierten Stand; d und f mit beiden (Tabellen getrennt).
- **Haltepunkte an allen engen Stellen** ist der äußerste Fall. Ein Mensch
  setzt sie nur dort, wo es nötig ist; Abschnitt 7 zeigt, dass ein unnötiger
  Haltepunkt schaden kann.

## 11. Nachvollziehen

Alles Folgende liegt im Arbeitsordner der Cloud-Sitzung, nicht im
Repository (die Karte ist echt):

- Karte und Räume aus dem Export der App (`tools/kartierung/karte_export.py`);
- Manifeste je Variante und Saat, erzeugt aus einer Vorlage (Routen,
  Schalter, Haltepunkte aus `haltepunkt.vorschlagen`);
- Auswertung je Reihe (Ankunft, Meldungen, Zähler aus `ergebnis.json`,
  Meldungen des Knotens aus `launch.log`), Messung der Lage am Haltepunkt,
  statische Rechnung der zehn Haltepunkte (mit und ohne Haltebereich).

Im Repository: die Simulation (`tools/simulation/raumfahrt_sim.py`, Schlüssel
`welt.raster` und `welt.haltepunkte`), die Regel und der Knoten mit ihren
Tests. Mit einer eigenen Karte lässt sich jede Fahrt so nachstellen:
`welt.raster.karte` auf die `map.yaml` zeigen lassen, Räume als Vielecke unter
`grundriss.polygone`, Fahrziele unter `welt.fahrziele`.

Commits dieses Auftrags: `23d6dae` (Haltepunkt in der Fahrt), `72e6a90`
(RasterWelt), `0a786d6` (Befund 1), `d67e565` (Befund 2), `f562a77`
(Befund 3).

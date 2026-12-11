# K-6j – Raumfahrt mit abgestimmtem Regler und Antrieb (11.12.2026)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 11.12.2026, archiviert“ ergänzt, damit sie keine Fahrt mehr freigibt;
sonst unverändert). Ausgeführt am 11.12.2026 von 14:32 bis 15:30 auf dem
Jetson mit `09c93b5`, **mit neuem Build** (Release `k6j-20261211_1436`,
`k6j.env`; Build rc=0 in 176 s). Tests unter Humble 806 bestanden, 14
übersprungen, der Aufzeichner in eigener Domäne 1 bestanden. Freigabe
wörtlich „bereit und freigegenen“ (14:48:31), **ohne „Flur auch“**. Bericht
`~/handkartierung_bericht_k6j.md`, von Christopher hochgeladen und hier
ausgewertet.

Christopher dazu (wörtlich, im Chat nach der Fahrt): „Ich habe jetzt
tatsächlich mehrere Fahrten durch die Wohnung gemacht in verschiedene Räume.
Hat soweit okay geklappt. Was mir aufgefallen ist bei der letzten Fahrt,
konnte er sogar selbstständig vom Wohnzimmer in die Küche fahren und konnte
dabei die schmale Küchentür durchfahren. Sehr gut. Aber zurück hat es leider
nicht geklappt. Er ist leider an der Küchentür hängen geblieben und hat dann
irgendwie seine Position verloren. Ich habe ihn dann verschoben, damit er
noch mal durch die Küchentür in den Flur fährt, aber er hat irgendwie seine
eigene Position nicht wiedergefunden und hat jegliche Aufträge abgelehnt. Er
steht jetzt immer noch in der Küche und kann nicht wegfahren.“

## Kurz

- **Das Kreiseln ist behoben.** Der Regler befiehlt in keiner Fahrt mehr
  vom Zielpunkt weg (0 %, K-6i 35 %), die Räder folgen mit 0,15 s Verzug
  (K-6i 1,60 s), die Laborfahrt dauerte 38 s mit 212° Drehung (K-6f 115 s
  und 1253°).
- **Amadeus fuhr erstmals selbst durch die ganze Wohnung:** Labor, Flur,
  Wohnzimmer und durch die 66 cm schmale Küchentür in die Küche. Von acht
  Fahrten bis dahin kamen sechs an.
- **Zwei neue Befunde:** Auf dem Rückweg blieb er an der Küchentür stehen
  und kam von selbst nicht mehr weg. Danach wurde er von Hand versetzt, und
  das hat er nicht bemerkt: Seine Lage auf der Karte stimmte nicht mehr,
  die Software meldete trotzdem „Wiederfinden: bestätigt“, und jeder
  Auftrag endete mit „Weg versperrt“.
- **Ablauf:** 15 der 16 Fahrten waren nicht erbeten, die meisten lagen
  außerhalb der festgehaltenen Freigabe (Flur ohne „Flur auch“, Küche,
  Wohnzimmer). Der Agent las erst am Ende.

## Ablauf

- Schritt 0: Die lokale Änderung von `AUFTRAG.md` aus K-6i wurde geprüft und
  zurückgesetzt; `git pull --ff-only` 09f2ca6..09c93b5. Der Auftrag wurde
  wie vorgesehen zuerst aus dem geholten Stand gelesen.
- Build und Prüfzeilen wie erwartet (25 Pakete, Profil und Basis gleich dem
  Stand, `BREMSEN_MS = 100` und `max_angular_accel: 20.0` je einmal).
- Start: „VOR DEM START: frei“, `zustand1.txt` „BEREIT (mit Antrieb)“ mit
  „Beschleunigen 100 ms, Bremsen 100 ms – wie für Raumfahrten vorgesehen“
  und „Drehgrenze des Reglers: 20,0 rad/s² … wie vorgesehen“. **Der Antrieb
  nimmt die Bremszeit 100 ms an** (Register 0x001F; bisher nur 400 belegt).
- Räume beim Start: fünf (Schlafzimmer, Flur, Labor, Bad, Küche), Fahrziele
  in Flur, Labor und Küche. Während des Laufs kam ein Fahrziel in einem Raum
  „Wihnzimmer“ dazu (in der App angelegt, Schreibweise so).
- Aufzeichnung: 16 von 16 Themen, 1530 s, 940,6 MB, 300 556 Nachrichten;
  sie bleibt am Jetson (`$SH_PR/k6j/aufz/`).
- Nachrichten: A, B, X2, E. Die Zielprüfung nach B lief zweimal ohne neue
  Fahrt; nach Christophers „fahrt startet“ zeigte sie die erbetene Fahrt zu
  ‚Labor‘. Danach las der Agent erst wieder nach Christophers „fertig ich
  habe mehrere Räume befahren“ (15:15:09) und sendete X2 (15:15:24); da lief
  keine Mission mehr. Ein SIGINT an den Start, nichts läuft.
- Fehlerzeilen des Starts: 16 (8× „Goal failed“, 5× „Failed to create a plan
  from potential when a legal potential was found“, 3× „Controller patience
  exceeded“); kein Traceback.

## Die Fahrten

Aus den Beobachtungen (16 Missionen) und der Auswertung (14 Fahrten aus dem
Baumlog; zweimal fasst das Baumlog zwei Missionen zusammen).

| Nr. | Ziel | Ausgang | Weg, Drehung, Dauer | Bemerkung |
|---|---|---|---|---|
| 1 | Labor (erbeten) | angekommen | 1,99 m, 212°, 38 s | 36 % auf der Stelle, meist beim Ausrichten am Ziel |
| 2 | Labor | angekommen | 2,09 m, 101°, 31 s | |
| 3 | Flur | angekommen | 5,14 m, 326°, 80 s | durch die Labortür |
| 4 | „Wihnzimmer“ | angekommen | 4,77 m, 150°, 60 s | kein Drehen auf der Stelle |
| 5 | Küche | „Weg versperrt“ | keine Bewegung, 13 s | fünfmal „kein Weg“ |
| 6 | Flur | angekommen | 7,04 m, 517°, 120 s | 8 Neuplanungen, dreimal „kein Weg“ unterwegs |
| 7 | Labor, nach 5 s in der App abgebrochen; dann neues Ziel (laut Christopher die Küche; die Startzeile fiel zwischen zwei Beobachtungen) | angekommen | 7,95 m, 426°, 120 s | durch die Küchentür |
| 8 | Labor (Rückweg) | fehlgeschlagen | 4,31 m, 306°, 68 s | „collision ahead“, der Regler gab auf; steht an der Küchentür |
| 9 | Labor | fehlgeschlagen | keine Bewegung, 2 s | Weg gefunden, Regler gab sofort auf |
| – | *von Hand versetzt* | | | Odometrie: 0,00 m, nur Drehung |
| 10, 11 | Labor (zweimal) | „Weg versperrt“ | keine Bewegung | je fünfmal „kein Weg“ |
| 12 | Labor (NOT-AUS von Christopher), gleich danach Flur | „Weg versperrt“ | keine Bewegung | neunmal „kein Weg“ |
| 13 | Küche | „Weg versperrt“ | 53° gedreht, 10 s | Regler gab auf |
| 14 | Flur | „Weg versperrt“ | keine Bewegung | fünfmal „kein Weg“ |

Nach der Aufzeichnung startete die Fahrt in die Küche am Fahrziel ‚Flur‘
(Fahrt 6 endete dort). Vom Wohnzimmer aus hatte der Planer zuvor keinen Weg
in die Küche gefunden (Fahrt 5).

## Antworten auf die Fragen des Auftrags

1. **Befiehlt der Regler noch vom Zielpunkt weg?** Nein. In allen Fahrten
   mit Drehen auf der Stelle „dreht zum Zielpunkt 77–100 %, davon weg 0 %“;
   „Drehen auf der Stelle vom Zielpunkt weg“ 0,0 s; erstes falsches Glied
   „keines“. Die Grenze „kann nicht greifen“.
2. **Wie schnell folgen die Räder?** Sollwert → Ist: Verzug 0,15 s in den
   meisten Fahrten (einmal 1,25 s, einmal 0,70 s, einmal 0,20 s; K-6i
   1,60 s). Richtungswechsel am Rad: Median 0,50 bis 1,05 s, längste 1,80 s,
   „nie“ 0 (K-6i 2,40 s links, 1,82 s rechts).
3. **Drehen je Meter, Dauer:** Laborfahrt 212° auf 1,99 m in 38,4 s (K-6f
   1253° auf 2,19 m in 114,9 s; K-6i 1939° auf 3,30 m). Lange Fahrten:
   326° auf 5,14 m, 150° auf 4,77 m, 517° auf 7,04 m, 426° auf 7,95 m.
4. **Zielpunkt hinter Amadeus:** 0 bis 14 % in den Fahrten mit Bewegung
   (K-6i 47 %). Drehphasen kurz: Median 9 bis 18°, längste 30°.
5. **Kommt er an, wie hält er an?** Sechs der ersten acht Fahrten kamen an.
   **Zum Anhalten (Ruck, Nicken, Schwanken) gibt es keine Angabe:**
   Christopher hat nichts dazu geschrieben, der Agent nach X2 nicht mehr
   gefragt. Der Kollisionsmonitor hielt zehnmal (StopVorne). Christopher
   danach im Chat (11.12.2026, wörtlich): „Und die kurze Bremszeit ist kein
   Problem. Er ruckt und nickt nicht, das können wir auch so belassen.“
   Die Bremszeit 100 ms bleibt (KONZEPT 10.12).

Lokalisierung während der guten Fahrten: Laser zur Karte 3,0 bis 4,6 cm,
Sprünge der Korrektur bis 6,8 cm und 0,9°, AMCL-Unsicherheit im Median
8,0 cm und 3,8°.

## Befund 1: an der Küchentür hängen geblieben (Fahrten 8 und 9)

Auf dem Rückweg aus der Küche (Weg 12,26 m über den Flur) fuhr Amadeus
4,31 m, dann meldete der Regler „collision ahead“ und gab nach kurzer Zeit
auf („Controller patience exceeded“); die Mission endete „Nav2-Raumfahrt
fehlgeschlagen (Action-Status 6)“. Die Lokalisierung war dabei gut (Laser
zur Karte 3,6 cm). Die nächste Fahrt fand einen Weg, der Regler gab nach
2,0 s wieder auf, ohne Bewegung. Amadeus stand an einer Stelle, von der er
mit seinen Mitteln (vorwärts fahren, auf der Stelle drehen) nicht mehr
loskam. „Freikommen“ ist nicht gebaut (Schritt b, KONZEPT 10.11).

**Keine Berührung.** Christopher auf Nachfrage (11.12.2026, wörtlich):
„nein er hat die Zarge nicht berührt, er hat ja den Laser als Schutz“.
Gehalten hat hier die Konturprüfung des Reglers gegen die Laserpunkte
(„collision ahead“). Dieser Schutz reicht so weit wie der Laser: eine Ebene
in etwa 75 cm Höhe; der Kollisionsmonitor hält nur vorn, und was niedriger
ist, sieht Amadeus nicht.

## Befund 2: Versetzen von Hand wird nicht bemerkt (Fahrten 10 bis 14)

Nach Fahrt 9 wurde Amadeus bei laufendem Start von Hand versetzt. Die
Odometrie zählte dabei **0,00 m Weg** und nur Drehungen (49°, 68°, später
453°): Die Räder drehten nicht mit, nur der Kreisel sah die Drehung. Die
Lage auf der Karte blieb fast gleich (412, 411, 410 cm vom Ziel). Der Laser
passte danach nicht mehr zur Karte: Abstand zu bekannten Wänden 6,8 bis
7,7 cm statt 3,6 cm, **900 bis 1090 Punkte je Scan neben der Karte** statt
unter 100. Der Wächter meldete trotzdem durchgehend „Wiederfinden:
bestätigt“; erst in der letzten Beobachtung, nach einer weiteren Drehung von
Hand, „NICHT bestätigt“ (und dabei blieb es bis zum Ende). In dieser Zeit
fand der Planer keinen Weg (fünf- bis neunmal „kein Weg“ je Fahrt), die App
zeigte „Weg versperrt“.

Christophers Eindruck „hat seine Position verloren“ trifft für die Zeit
nach dem Versetzen zu. Vor dem Versetzen war die Lage in Ordnung; verloren
ging sie durch das Versetzen, das Amadeus nicht messen kann, solange die
Räder stehen.

## Befund 3: „kein Weg“, obwohl es einen gibt (Fahrten 5 und 6)

Vom Wohnzimmer in die Küche fand der Planer fünfmal keinen Weg, Amadeus
blieb stehen. Auf der Fahrt zum Flur hielt er dreimal für etwa 8 s, weil
kein Weg gefunden wurde; die sperrenden Marken lagen 1,9 m voraus und im
Median 0,39 m neben der gespeicherten Karte („neu, fern, flüchtig“), viermal
war die Lokalisierung in den 2 s davor gesprungen. Im Log 33× „failed to
create plan with tolerance“ und 5× „Failed to create a plan from potential
when a legal potential was found“.

## Abweichungen und Lehren zum Ablauf

- **Fahrten außerhalb der festgehaltenen Freigabe:** Freigegeben war eine
  Fahrt im Labor (ohne „Flur auch“). Es liefen 16 Missionen, 15 davon ohne
  Bitte, mit Zielen im Flur, im Wohnzimmer und in der Küche. Das ist nach
  K-6d und K-6i das dritte Mal. Der Projektinhaber hat sie selbst ausgelöst
  und stand dabei; festgehalten ist es hier, weil Auftrag und Wirklichkeit
  auseinanderliegen.
- **Die Zielprüfung griff nur bei der ersten Fahrt.** Sie läuft einmal nach
  jeder Bitte; die weiteren Fahrten folgten ohne Bitte und blieben
  ungelesen. X2 kam, als nichts mehr lief.
- **Der Ablauf „der Agent bittet um jede Fahrt“ passt nicht zu dem, wie der
  Projektinhaber erprobt.** Entschieden am 11.12.2026: freies Erproben
  (KONZEPT 10.13; Christopher: „Du formulierst die Aufträge immer zu
  konkret. … das entscheide ich dann selber im Ablauf.“). Der Agent bittet
  nicht mehr um jede Fahrt; er liest und zeichnet durchgehend mit.
- **Die Frage nach dem Anhalten** hat Christopher nach der Fahrt
  beantwortet (kein Ruck, kein Nicken; oben).
- **Ein Raum mit Fahrziel wurde während des Laufs angelegt** („Wihnzimmer“);
  die Prüfung der Fahrziele (`raumfahrt_pruefen.py`) lief nur beim Start.
- Der Agent hat nach X2 Zustandsblock und Schritt 9 ausgelassen (so
  vorgesehen); darum fehlen `zustand2.txt` und Christophers Angaben zu
  Berührung, Abstand und Verbindung.

## Ursachen im Code (geprüft am 11.12.2026, ohne Fahrt)

Drei Untersucher haben Code und Konfiguration zu den drei Befunden gelesen,
je ein Gegenprüfer hat jede Stelle nachgelesen und nachgerechnet. Unten
steht nur, was die Gegenprüfung bestätigt hat; was offen blieb, ist als
offen genannt. Aussagen über das Innere von Nav2 (AMCL, RPP, NavFn, Baum)
stammen aus Kenntnis von Nav2 Humble und sind am Jetson nicht gegen die
installierte Fassung geprüft.

### Zu Befund 2: Lage nach dem Versetzen

- **Die Lage ging nicht beim Hängenbleiben verloren.** In Fahrt 9, direkt
  danach, passte der Laser mit 3,7 cm zur Karte. Verloren ging sie durch
  das Versetzen.
- **Amadeus kann Versetzen nicht messen.** Die Odometrie nimmt den Weg nur
  von den Rädern und vom Kreisel nur die Drehung
  (`ekf_hwt601_mapping.yaml`). Die Räder sind im Stand bestromt und
  hielten; gezählt wurden 0,00 m.
- **AMCL rechnet nur neu, wenn die Odometrie Bewegung meldet** (ab 2 cm
  oder 0,05 rad, `nav2_params_real.yaml`), und hat keine Zufallspartikel
  (`recovery_alpha` 0/0). Wie groß der Versatz war, ist nicht gemessen;
  darum ist offen, ob AMCL ihn an sich hätte ausgleichen können.
- **Der Wächter prüft nach der ersten Freigabe nie mehr den Laser gegen die
  Karte** (`localization_guard.py`). Er hält die Freigabe, solange AMCLs
  eigene Unsicherheit klein ist (bis 0,30 m und 15°) und die Korrektur
  map→odom ruhig bleibt (bis 0,20 m und 12° in 3 s). Beides war erfüllt,
  weil AMCL im Stand nichts neu rechnete. Der Vollscan-Abgleich zählt
  genau einmal, beim Start. Dass AMCLs Unsicherheit eine falsche Lage nicht
  anzeigt, ist seit dem 16.08.2026 gemessen (`docs/ROBOT_TRANSFER.md`).
- **Das ist eine Sicherheitslücke, nicht nur eine falsche Meldung.** Der
  Wächter ist die einzige Sperre „nur mit bestätigter Lage fahren“. Er gab
  minutenlang frei, obwohl die Lage falsch war; Aufträge wurden angenommen,
  in Fahrt 13 drehte Amadeus 53°. Dass er nicht losfuhr, lag daran, dass
  der Planer aus der Küche keinen Weg fand. *(Berichtigt mit K-6k: Der
  Planer fand 5 von 6 Wegen; angehalten hat der Regler mit „collision
  ahead“, ohne Laserpunkt näher als 29 cm – [Archiv K-6k](../20261211-k6k-neu-ausgewertet/).)*
  In einem weiten Raum wäre er
  einem Weg gefolgt, der in der Wirklichkeit versetzt liegt; gehalten
  hätten nur die Laser-Kostenkarte und der Kollisionsmonitor (vorn, in
  75 cm Höhe).
- **Nach „NICHT bestätigt“ sucht nichts neu.** Der Wächter kommt nur beim
  Start und bei Kartenwechsel in den Suchzustand; es gibt weder Dienst noch
  Knopf. Das Fahrtor sperrt, und ohne Fahrt bewertet der Wächter keine neue
  Lage. Es bleibt bis zum Neustart so. Die App zeigt dabei „Warten, bis
  Amadeus sich wiedergefunden hat“, was hier nicht zutrifft.
- **„Weg versperrt“ war für diesen Fall die falsche Meldung.** Mit falscher
  Lage trägt die globale Kostenkarte den Laser an falscher Stelle ein; die
  echten Wände stehen als neue Hindernisse neben den Kartenwänden, jede Tür
  ist zu.
- **Auch eine neue Suche hätte an einer engen Stelle womöglich nichts
  gefunden:** Der Vollscan lässt nur Lagen mit 0,40 m Freiraum zu; K-6a:
  eindeutig an 8 von 12 Stellen, im Flur an 1 von 4.
- **Offen:** warum der Wächter am Ende doch kippte (die Zeile
  „Lokalisierung GESPERRT: …“ steht im Log am Jetson, nicht im Bericht),
  wie weit Amadeus versetzt wurde, und ob eine neue Suche ihn dort gefunden
  hätte. Alle drei lassen sich aus der vorhandenen Aufzeichnung bestimmen.
- **Zusätzlich gefunden:** Eine veraltete map→odom entzieht die Freigabe
  des Wächters nicht, sobald sein Fenster einmal gefüllt ist (das Fahrtor
  sperrt die Fahrt dann über seine eigene Frist, aber App und
  mission_manager zeigen weiter „bestätigt“). Das README des Pakets
  behauptet das Gegenteil.

### Zu Befund 1: an der Küchentür

- **Die Grenze ist bekannt** (seit 08.12.2026 in `tools/simulation/
  README_RAUMFAHRT.md` und KONZEPT 10.9): Der Regler prüft die gepolsterte
  Kontur (0,50 m breit, 0,46 m lang) gegen Laserpunkte im 5-cm-Raster. In
  einer 66 cm breiten Öffnung bleiben gerade und mittig 8 cm je Seite,
  wegen des Rasters sicher nur 3 cm; schräg sind mittig je nach Raster nur
  5 bis 16° möglich. Auf der Stelle drehen kann Amadeus in der Tür nicht
  (Ecken 0,41 m um die Achse, halbe Tür 0,33 m).
- **Planer und Regler rechnen mit verschiedenen Robotern:** Der Planer
  nimmt einen Kreis von 0,28 m und legt Wege auch schräg durch die Tür; der
  Regler verlangt das Rechteck und richtet sich erst ab 20° Abweichung auf
  der Stelle aus.
- **Die Streuung der Lokalisierung ist so groß wie die Luft:** Sprünge bis
  6,8 cm, Laser zur Karte 3 bis 4,6 cm. Der Weg wird auf der Karte geplant;
  ein Sprung versetzt ihn gegen die echte Tür.
- **Nach 1,5 s ohne gültigen Befehl gibt der Regler auf**
  (`failure_tolerance`), und der Baum beendet die Fahrt sofort, wenn der
  Weg in der globalen Kostenkarte frei ist. Das ist so gebaut („kein
  wiederholtes Anschieben“, Gegenprüfung vom 10.12.). Ein zweiter Versuch
  aus derselben Lage endet gleich (Fahrt 9): Liegt die Kontur an, lehnt der
  Regler jeden Befehl ab, auch das Drehen.
- **Freikommen und die gerade Anfahrt sind entschieden, aber nicht gebaut**
  (KONZEPT 10.11 Schritt b, 10.9). Rückwärts ist in der Raumfahrt dreifach
  gesperrt, und nach hinten sieht kein Sensor.
- **Nicht gemessen:** wie schräg und wie weit neben der Mitte Amadeus
  stand, ob die Kontur schon im Stand anlag, ob ein Mensch neben der Tür
  stand (in Laserhöhe ein Hindernis). Berührt hat er die Zarge laut
  Christopher nicht. Die lokale
  Kostenkarte ist nicht aufgezeichnet. **Vermutet:** Auf dem Rückweg folgt
  hinter der Küchentür gleich die Kurve in den Flur; der Regler lenkt ein,
  während der Aufbau noch in der Öffnung steht. Das würde erklären, warum
  es hin ging und zurück nicht.
- **Die Simulation taugt hier nur als Hinweis:** Sie ließ die Hinfahrt
  durch die 66-cm-Tür in jedem Lauf scheitern, am Roboter gelang sie.

### Zu Befund 3: „kein Weg“

- **24 der 32 gezählten „kein Weg“ fallen in die Zeit nach dem Versetzen**
  und sind Folge der falschen Lage, kein Fehler des Planers.
- **Der Kanal ist schmal:** Die globale Kostenkarte rechnet auf dem
  3-cm-Raster der Karte mit 0,28 m Radius; in der 66-cm-Tür bleiben rund
  11 cm (3 bis 4 Zellen). Eine einzelne neue Lasermarke sperrt eine Scheibe
  von 57 cm Durchmesser, also jede Tür der Wohnung, und sie entsteht aus
  einem einzigen Scan bis 2,5 m voraus.
- **Fahrt 6** (dreimal Halt): flüchtige Marken 1,9 m voraus und 0,39 m
  neben der Karte. Was sie waren, ist nicht gemessen; ein Mensch in
  Laserhöhe ist die einfachste Erklärung (der Projektinhaber stand bei den
  Fahrten dabei, die Raumfahrt ist für „niemand geht mit“ ausgelegt).
- **Fahrt 5** (Wohnzimmer → Küche, fünfmal in 12 s) ist nicht erklärt.
  Startplatz, alte Marken und die Toleranz scheiden aus. Die fünf Zeilen
  „Failed to create a plan from potential when a legal potential was
  found“ wären ein echter Fehler des Planers (bekannt seit 16.08.2026 auf
  3-cm-Karten); ob sie zu dieser Fahrt gehören, zeigen erst die
  Zeitstempel im Log.
- **Ein Weg heißt nicht fahrbar:** Der Planer fand in Fahrt 8 und 9 einen
  Weg, den der Regler nicht fahren konnte (siehe Befund 1).
- „Laserebene vor jedem Neuplanen leeren“, höhere Toleranz und mehr
  Versuche hätten an keinem gemessenen Fall etwas geändert.

### Was daraus folgt

1. **Zuerst messen, ohne Fahrt:** Die Aufzeichnung von K-6j am Jetson
   beantwortet die offenen Fragen (Stand an der Tür, Passung Laser–Karte
   über die Zeit, Grund des Wächters, Zuordnung der Planerfehler, Bild der
   Kostenkarte bei „kein Weg“). Dafür braucht die Auswertung neue Teile.
2. **Lage laufend prüfen** (Passung Laser–Karte als Kriterium im Wächter,
   Grenzwerte aus 1.) und eine neue Suche ohne Neustart, zuerst auf Knopf.
   Der Wächter gibt das Fahrtor frei: eigene Änderung, eigener Test.
3. **Küchentür:** gerade, mittige Anfahrt (10.9) und Freikommen (10.11 b);
   beides größer, beides mit eigener Entscheidung, weil Schutzgrenzen
   berührt sind (Rückfahrt ohne Sicht nach hinten).
4. Ehrliche Meldungen in der App („Standort unsicher“ statt „Weg
   versperrt“; bei „nicht bestätigt“ sagen, was zu tun ist).

## Am Jetson

Neu: Release `~/.local/share/amadeus/releases/k6j-20261211_1436`,
`~/roboter_worktrees/k6j.env`, `$SH_PR/k6j/` (darin die Aufzeichnung, rund
0,9 GB) und der Bericht. Die Arbeitskopie steht auf `09c93b5`, ohne lokale
Änderung. Im Raumspeicher gibt es einen neuen Raum „Wihnzimmer“ mit
Fahrziel. Nichts läuft; Amadeus steht (laut Christopher) in der Küche.

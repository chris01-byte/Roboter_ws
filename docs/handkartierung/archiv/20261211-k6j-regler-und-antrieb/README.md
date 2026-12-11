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
   gefragt. Der Kollisionsmonitor hielt zehnmal (StopVorne). Die Frage ist
   offen.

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
  Projektinhaber erprobt.** Für die nächste Fahrt braucht es entweder eine
  Freigabe, die das freie Erproben in einem benannten Bereich deckt (mit
  durchgehend mitlesendem Agenten), oder es bleibt bei einzelnen erbetenen
  Fahrten. Das entscheidet der Projektinhaber.
- **Die Frage nach dem Anhalten ist unbeantwortet** (härterer Halt mit
  100 ms Bremszeit, KONZEPT 10.12).
- **Ein Raum mit Fahrziel wurde während des Laufs angelegt** („Wihnzimmer“);
  die Prüfung der Fahrziele (`raumfahrt_pruefen.py`) lief nur beim Start.
- Der Agent hat nach X2 Zustandsblock und Schritt 9 ausgelassen (so
  vorgesehen); darum fehlen `zustand2.txt` und Christophers Angaben zu
  Berührung, Abstand und Verbindung.

## Am Jetson

Neu: Release `~/.local/share/amadeus/releases/k6j-20261211_1436`,
`~/roboter_worktrees/k6j.env`, `$SH_PR/k6j/` (darin die Aufzeichnung, rund
0,9 GB) und der Bericht. Die Arbeitskopie steht auf `09c93b5`, ohne lokale
Änderung. Im Raumspeicher gibt es einen neuen Raum „Wihnzimmer“ mit
Fahrziel. Nichts läuft; Amadeus steht (laut Christopher) in der Küche.

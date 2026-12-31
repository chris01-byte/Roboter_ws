# K-6i – Messfahrt mit Fahrbefehlen: die Stelle des Drehens (11.12.2026)

Auftrag: diese `AUFTRAG.md` (Überschrift beim Archivieren um „– ausgeführt
am 11.12.2026, archiviert“ ergänzt, damit sie keine Fahrt mehr freigibt;
sonst unverändert). Ausgeführt am 11.12.2026 von 11:30 bis 12:00 auf dem
Jetson mit `09f2ca6`, **ohne Build** (Release `k6e-20261210_2326`, `k6e.env`
unverändert); Tests unter Humble 802 bestanden, 13 übersprungen, der
Aufzeichner in eigener Domäne 1 bestanden. Freigabe wörtlich „freigegeben
und bereit“ (11:41:02) und für den zweiten Start „bereit und freigegeben“
(11:44:26), **ohne „Flur auch“**. Bericht `~/handkartierung_bericht_k6i.md`,
von Christopher hochgeladen und hier ausgewertet. Christopher dazu: „es muss
an der Software liegen, der roboter dreht sich nur noch ohne sein ziel zu
erreichen, finde Die Stelle/Problem welches das verursacht“.

## Ablauf

- **Erster Start abgebrochen (Fehler des Auftrags):** Die Überschrift hieß
  „… (mit Antrieb)“ ohne „freigegeben am TT.MM.JJJJ“. Die Vorprüfung mit
  Antrieb meldete darum „NICHT FREI“, der Agent sendete F. Auf Christophers
  Anweisung „wiederhole mit heutigem datum ich brauche die messergebnisse“
  ergänzte der Agent die Überschrift **lokal** (nicht committet) um
  „freigegeben am 11.12.2026“. Das war eine Abweichung vom Auftrag; die
  Arbeitskopie am Jetson ist seitdem in dieser einen Datei geändert.
- **Zweiter Start:** BEREIT (mit Antrieb), Aufzeichnung 16 von 16 Themen,
  214,5 MB, 73 851 Nachrichten; Last nach dem Start 9,85 (1 min).
- **Fahrt 1 ging zum Fahrziel ‚Flur‘**, erbeten war ‚Labor‘ (in der App
  ausgelöst; von wem, wurde nicht erfragt). Ohne „Flur auch“ lag diese
  Fahrt **außerhalb der festgehaltenen Freigabe**, und sie lief 188,9 s,
  ohne dass der Agent mitlas: Er las sie erst nach Christophers „fertig“
  und sendete dann nach der Regel „Ungebetene Fahrt“ X2; die Mission war da
  schon beendet, Amadeus stand. Dasselbe geschah schon in K-6d. Ein SIGINT, „Nichts läuft.“, SIGTERM 0,
  SIGKILL 0, Traceback 0. Nicht erfragt: Berührung, Abstand, Bewegung.
- **Die Fahrt:** fehlgeschlagen nach 188,9 s („Failed to make progress“),
  3,30 m Weg laut Odometrie (Beobachtung 3,55 m), **1939° Drehung**, 125 s
  (66 %) auf der Stelle (rechts 534°, links 856°), höchstens 0,08 m/s,
  StopVorne 2, kein „Weg versperrt“; am Ende 2,62 m vom Ziel, Blick 173°
  neben der Zielrichtung.
- **Woran die Fahrt endete:** wahrscheinlich an einem Halt des
  Kollisionsmonitors, nicht am Kreiseln selbst. Der Kollisionsmonitor gab
  14,0 s lang keinen Befehl aus, der Glätter nur 5,6 s; die letzte Meldung
  „Noch … m“ kam 13 s vor dem Ende; StopVorne hielt zweimal. Steht Amadeus
  länger als 10 s, bricht der Regler ab („Failed to make progress“). Was
  im Haltebereich stand, ist nicht gemessen. Auch ohne Kreiseln kann eine
  Fahrt so enden.

## Was die Aufzeichnung zeigt

- **Nicht die Ursache:** Neuplanung (3 Neuplanungen, 4 Wege; nach neuen Wegen
  105° von 1939°), Lokalisierung (577 Korrekturen, ein Sprung von 2,1 cm /
  0,8°; Laser zur Karte 3,2 bis 3,9 cm), Takt des Reglers (Median 0,050 s).
- **Die Kette ist treu:** Regler → Fahrtor → Glätter → Kollisionsmonitor →
  Basis → Sollwert der Räder haben zu 99–100 % dasselbe Vorzeichen, Verzug
  0,00 bis 0,10 s.
- **Die Räder folgen langsam:** Sollwert → Ist (Encoder) gleich 87 %, gegen
  10 %, **Verzug 1,60 s**. Je Rad vom Richtungswechsel des Sollwerts bis zum
  halben Sollwert in der neuen Richtung: links Median 2,40 s (längste
  4,80 s, viermal nie in 5 s), rechts Median 1,82 s (längste 4,10 s). Das
  passt zu K-6h (aufgebockt 1,25–3,05 s).
- **Der Regler befiehlt in die falsche Richtung:** Bei seitlichem Zielpunkt
  (2973 Proben, 149 s) dreht sein Befehl zu 59 % zum Zielpunkt, zu **35 %
  davon weg**. Unter „davon weg“ ist er zu **100 %** durch seine
  Beschleunigungsgrenze gegen `/odom` begrenzt (insgesamt 55 %).
- **Erstes falsches Glied:** Von 27,9 s Drehen auf der Stelle vom Zielpunkt
  weg entfallen **27,1 s auf „Regler, durch die Beschleunigungsgrenze gegen
  /odom“**, 0,7 s auf das Ist der Räder.
- **Die Grenze ist in den Phasen direkt zu sehen** (Median je Phase, rad/s;
  Regler gegen `/odom`): +0,09 gegen +0,19, +0,02 gegen +0,12, −0,13 gegen
  −0,23, −0,11 gegen −0,20, −0,04 gegen −0,14, −0,03 gegen −0,13, −0,01
  gegen −0,11. Der Befehl liegt jedes Mal etwa 0,10 rad/s (0,09 bis 0,10)
  neben der gemessenen Drehrate. In diesen Phasen sank die Drehrate nur
  langsam: **aus den Phasenmedianen abgeschätzt** etwa 0,015 bis 0,04 rad/s²
  (die Auswertung gibt keine Verzögerung aus; je nachdem, wie groß die
  Lücken zwischen den Phasen waren).
- **Der Zielpunkt wandert hinter Amadeus:** 47 % der Zeit lag er hinter
  ihm; 50 % der Zeit blickte Amadeus mehr als 90° gegen den Weg.

## Die Stelle

`src/robot_navigation/config/nav2_params_real.yaml`, Regler `FollowPath`:
`max_angular_accel: 2.0`.

Der Regler von Nav2 (RPP, Humble 1.1.20, `rotateToHeading`) dreht auf der
Stelle mit ±0,2 rad/s und begrenzt diesen Befehl in jedem Takt auf die
**gemessene** Drehrate (letzte `/odom`-Nachricht) ± `max_angular_accel` ×
0,05 s. Mit 2,0 sind das ±0,1 rad/s. Der Regler nimmt damit an, dass
Amadeus seine Drehrate in 0,05 s um 0,1 rad/s ändern kann (2,0 rad/s²).

Der Antrieb kann das nicht. Der ESS23-RS verteilt jede Sollwertänderung auf
eine feste Rampenzeit, gerechnet ab dem vorigen Sollwert (AT-1b,
15.11.2026); `base_hardware` schreibt alle 0,05 s kleine Schritte, und beim
Bremsen stehen 400 ms im Register. Aus feinen Schritten wird so eine sehr
langsame Änderung (K-6h: 1,25–3 s für einen Richtungswechsel).

Zusammen sperren sich beide. **Auslöser** ist der träge Antrieb: Amadeus
dreht über die Wegrichtung hinaus (in Phase 2 drehte er noch mit
+0,19 rad/s, als der Zielpunkt schon bei −111° lag). **Die Grenze macht
daraus Runden:** Soll Amadeus die Drehrichtung wechseln, darf
der Befehl nur 0,1 rad/s unter der gemessenen Drehrate liegen. Die Schritte
an den Antrieb sind darum winzig, der Antrieb bremst noch langsamer, und
der Befehl bleibt auf der falschen Seite. Abgeschätzt: etwa 0,015 bis
0,04 rad/s² statt der angenommenen 2,0. Gerechnet (Modell mit 0,03 rad/s²)
steht die Drehung damit erst nach 6,4 s und 37° in die falsche Richtung,
ohne die Grenze nach 2,0 s und 12°; bremst Amadeus noch langsamer, wird der
Unterschied größer.

**Wie sicher die Zuordnung ist:** Dass die Auswertung den Regler als erstes
falsches Glied nennt (27,1 von 27,9 s), folgt zum Teil aus ihrem Aufbau:
Dreht Amadeus schneller als 0,08 rad/s falsch herum, liegt der begrenzte
Befehl zwangsläufig auch auf der falschen Seite. Belegt ist deshalb vor
allem, dass die Grenze **während** des Falschdrehens wirkte; die Bremsrate
lag dabei abgeschätzt (nicht gemessen) bei 0,015 bis 0,04 rad/s². Dass sie
das Drehen **auslöst**, ist nicht belegt (das tut der träge Antrieb). Die Simulation zeigt dieselbe
Richtung (mit der Grenze doppelt so viel Drehen). Dabei wandert der Zielpunkt
hinter Amadeus; ab 180° ist die alte Drehrichtung wieder die kürzere, und
er dreht eine ganze Runde.

Der Kommentar an dieser Zeile nannte die Falle schon („Nicht als zweite
geschlossene Rampe gegen die gemessene Odometrie wirken lassen“). Der Wert
wurde im August von 0,3 auf 2,0 gehoben und ohne Motoren geprüft; für einen
Richtungswechsel reicht 2,0 nicht.

**Was dazukommt (nicht der Regler):** Auch ohne diese Grenze folgen die
Räder langsam. Nach jedem Drehen auf der Stelle läuft ein Rad noch
rückwärts, wenn Amadeus schon vorwärts fahren soll; er dreht dabei über den
Weg hinaus. Das erzeugt die Richtungswechsel erst, an denen die Grenze dann
greift.

## Warum erst jetzt

- **Es trat vorher auf, wurde aber falsch gedeutet.** Bis zum 08.11.2026
  kroch der Antrieb (2000 ms Anfahrzeit: feine Rampen nur zu 11–22 %
  umgesetzt, AT-1b); Amadeus drehte real mit etwa 0,03 bis 0,05 rad/s, und
  die Grenze des Reglers (± 0,1 rad/s) erlaubt dann jederzeit die
  Gegenrichtung. Am 15.11.2026 wurde 100 ms Standard, der Regler nicht
  nachgezogen. Schon W-1 (15.11., etwa 20 Umdrehungen auf 13 m) und SH-9
  (19.11., etwa 15 auf 8,7 m, „Rückschritt gegenüber dem 08.11.“) kreiselten;
  die Ursache wurde in der Ziel- und Suchwahl gesucht. Für diese Fahrten ist
  das sehr wahrscheinlich, ohne Fahrbefehle aber nicht gemessen.
- Die Fahrten der KI-Linie nutzten diesen Regler nicht, die Handkartierung
  fuhr mit der Fernbedienung; in der Raumfahrt fiel es ab K-6d wieder auf
  (Lauf 1: 222° auf 0,72 m).
- **Nicht erklärt:** K-6d Lauf 3 (4,40 m durch die Labortür, 186°) lief gut.
  Vermutung: Amadeus stand beim Start schon in Fahrtrichtung. In der
  Simulation bleibt ein gerader Weg dann ruhig (ein Lauf, 49°); ob er in
  K-6d so stand, ist nicht aufgezeichnet, und für den Weg durch die Tür ist
  es nicht simuliert.
- **Die Simulation hatte den Fehler am 10.12.2026 gezeigt.** Mit der reinen
  AT-1b-Regel auch beim Bremsen drehte sie in `gleicher_raum` etwa 500° und
  nannte genau diesen Mechanismus (`README_RAUMFAHRT.md`, „Woher die
  Bremsannahme kommt“). Die Regel wurde damals durch eine Annahme ersetzt,
  weil sie den Weg von K-6c nicht traf. Mit der Annahme zeigte die
  Simulation 121°, während Amadeus kreiselte. K-6i widerlegt die Annahme:
  Beim Richtungswechsel mit der Grenze des Reglers rechnet sie zwischen 0,19
  und 0,11 rad/s mit 0,18 rad/s², die reine AT-1b-Regel mit 0,009;
  abgeschätzt aus K-6i sind 0,015 bis 0,04.

## Simulation mit angepasster Bremsrate (Cloud, Jazzy)

Neuer Schalter im Antriebsmodell (`bremsen_ist_anteil`): 1,0 ist die Annahme
aus K-6c, 0,0 die reine AT-1b-Regel. 0,12 gibt 0,029 rad/s² (im Bereich der
Abschätzung aus K-6i, eher an ihrem oberen Rand; 0,06 gäbe 0,015) und ohne
Regler-Grenze den Wert aus K-6h (Rad läuft etwa 2 s in der alten Richtung). Alle Läufe mit 0,12,
je ein frischer Stapel mit Aufzeichnung:

| Fall | mit Grenze 2,0 (Stand K-6e) | ohne Grenze (20,0) |
|---|---|---|
| `gleicher_raum` (Labor, Start 40° neben dem Weg) | angekommen nach 132 / 116 / 124 s; **879° / 747° / 813°** | angekommen nach 50 / 49 / 56 s; **378° / 375° / 499°** |
| derselbe Fall, Start in Fahrtrichtung | angekommen nach 30 s; 49° | angekommen nach 25 s; 72° |
| `wohnzimmer` (durch die Labortür in den Flur und weiter) | zweimal fehlgeschlagen nach 160 / 154 s, 3,4 m; 974° / 999° („Failed to make progress“, „Controller patience exceeded“) | einmal angekommen (140 s, 8,1 m, 715°); zweimal an der Labortür stehen geblieben („collision ahead“, dann „Controller patience exceeded“; 67 / 66 s, 2,4 m, 575° / 579°) |
| `gleicher_raum_2000ms` | fehlgeschlagen (127 s, 558°, „Failed to make progress“) | fehlgeschlagen (192 s, 780°, „Failed to make progress“) |

Am Roboter zum Vergleich: K-6e 1165° auf 2,24 m, K-6f 1253° auf 2,19 m in
114,9 s (Labor); K-6i 1939° auf 3,30 m, fehlgeschlagen nach 188,9 s (Flur).

- Die Simulation dreht jetzt in derselben Größenordnung wie der Roboter
  (Labor 750–880° statt 121°), aber mit anderem Bild (siehe Grenzen).
- Ohne die Grenze halbiert sich in diesen Läufen das Drehen, die
  Laborfahrt dauert weniger als halb so lang. Sie ist damit nicht geheilt: 375–500° bleiben viel, und an der
  Labortür bleibt er zweimal von dreimal stehen.
- **Grenzen des Modells:** Der Anteil 0,12 ist an einer abgeschätzten
  Größe aus K-6i angepasst. Die Simulation trifft die **Größenordnung** der
  Drehung, nicht das **Bild**: Am Roboter dreht Amadeus ganze Runden, der
  Zielpunkt liegt 47 % der Zeit hinter ihm, und der Regler befiehlt 35 %
  „davon weg“; in der Simulation pendelt er um die Wegrichtung (Zielpunkt
  hinten 6 %, „davon weg“ 0–2 %). Den Fall mit 2000 ms trifft das Modell
  nicht: Es fährt dort Schleifen wie mit der reinen Regel, während Amadeus
  in K-6c fast gerade ankam (dazu kommt die Frist ohne Fortschritt, 10 s
  statt 30 s). Auch mit der Grenze enden beide Läufe von `wohnzimmer` kurz
  vor der Labortür; die Tür ist ein eigenes Problem. Einzelne Läufe
  streuen. Die Simulation stützt den Mechanismus und die Richtung der
  Abhilfe; **keine ihrer Zahlen ist eine Erwartung für den Roboter**.

## Abhilfe, gebaut und noch nicht am Roboter

`src/robot_bringup/config/nav2_raumfahrt.yaml`: `FollowPath.max_angular_accel:
20.0` (nur Raumfahrt; das Realprofil bleibt bei 2,0). Mit ±1,0 rad/s je Takt
greift die Grenze bei 0,2 rad/s Drehrate nie. Die Rampe bleibt der Glätter
(0,30 rad/s² auf, 0,60 ab, höchstens 0,25 rad/s); Tempo, Halten und
Kollisionsmonitor ändern sich durch diese Änderung nicht. Vertragstest
`test_ueberlage_auf_dem_realprofil`. Rückfall: die zwei Zeilen entfernen
und `REGLER_DREHGRENZE` im Prüfwerkzeug samt Tests zurücksetzen (Commit aus
der Cloud, neuer Build). **Seit K-6j dazu:** Bremszeit des Antriebs 100
statt 400 ms, nur Raumfahrt (`raumfahrt_basis.launch.py`, `BREMSEN_MS`);
damit wird jeder Halt ohne Rampe härter (KONZEPT 10.12).
Die Änderung braucht einen Build am Jetson und eine eigene freigegebene
Fahrt.

**Neu auswerten:** Seit K-6j rechnet `raumfahrt_messung.py auswerten` mit
der Drehgrenze aus `nav2_raumfahrt.yaml` (20,0). Die Aufzeichnungen von K-6e
bis K-6i fuhren mit 2,0: für sie `--drehgrenze 2.0` angeben, sonst zeigt
die Auswertung die Grenze als „kann nicht greifen“.

## Lehren

- Eine Modellannahme, die einen in der Simulation gesehenen Fehler
  beseitigt, braucht eine Messung, bevor ihre Ergebnisse zählen. Die
  Bremsannahme vom 10.12. war als Annahme gekennzeichnet, ihre Läufe
  wurden trotzdem als Vergleich genommen („Simulation 121°“).
- Eine Begrenzung gegen eine gemessene Größe muss mit dem echten Antrieb
  geprüft werden; der Test ohne Motoren (August) sagt darüber nichts.
- Drei Hypothesen in Folge (Neuplanung, Zeitversatz, Servo) fielen durch
  Messung; die Aufzeichnung der Fahrbefehle fand die Stelle in einer Fahrt.
- Ein Auftrag mit Antrieb braucht die datierte Freigabe in der Überschrift.
  Neu prüft das ein Test in der Cloud
  (`test_aktueller_auftrag_mit_antrieb_traegt_die_datierte_freigabe`).
- Die Simulation lädt die Reglerdatei aus dem Arbeitsstand, nicht aus der
  Installation. Vier Läufe waren darum zuerst falsch beschriftet; welche
  Datei galt, steht je Lauf in `ergebnis.json` (`sha256_benutzt`).

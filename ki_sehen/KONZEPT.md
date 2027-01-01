# Sehen, anfahren, greifen – Konzept

Entwurf 0.2, Stand 24.12.2026 (neu: Abschnitte 14 und 15; der Grundstock ist
vom 17.12.2026). Eigene Linie `ki_sehen/`, Fortsetzung von
`ki_auftraege/` (dort Stufen P-4 „Gegenstand suchen“ und P-5 „Greifen“).
Stand der Linie: [STATUS.md](STATUS.md). Bedienung: [README.md](README.md).

Geprüft gegen `claude/blissful-pasteur-s1eivj` (`3e3faff`, 16.12.2026) und
den Arm-Branch `claude/nifty-curie-urvhlm` (`bd111f5`, 12.11.2026).

## 1. Ziel

Amadeus bekommt einen Auftrag in Worten („Hol die Tasse aus der Küche“),
findet den Gegenstand mit der Mastkamera, fährt bis auf Greifabstand heran
und greift ihn später mit dem Arm und der Armkamera.

Kurzfassung des Vorschlags:

- **Alle Modelle laufen auf dem KI-Rechner** (RTX 3090, 24 GB). In der App,
  in der Kamera und auf dem Jetson läuft kein Modell.
- **Ein schnelles Modell sucht, ein genaues prüft.** Der Sucher sieht jedes
  Bild. Der Prüfer schaut nur hin, wenn der Sucher etwas meldet, und bevor
  Amadeus deswegen fährt oder greift.
- **Aus der Ferne sehen, hinfahren, aus der Nähe nachsehen.** Die
  Mastkamera findet und schätzt den Ort. Den Griff misst die Armkamera.
- **Die Schutzkette bleibt im Code** und arbeitet ohne KI und ohne WLAN.

## 2. Ablauf in zehn Schritten

| Nr. | Schritt | Ort | Was geschieht | Stand 17.12. |
|---|---|---|---|---|
| 1 | Auftrag in Worten | App | „Hol die Tasse aus der Küche.“ Jeder Vorschlag wird bestätigt. | fehlt (P-2) |
| 2 | Planer | KI-Rechner | Sprachmodell macht daraus Raum und Suchwort. | Gerüst: `ki_auftraege/`, kein Lauf mit echtem Modell |
| 3 | Raumfahrt | Jetson | Wie heute: Nav2, 0,10 m/s, nur Laser. | läuft; Küche und Bad hängen an K-6q |
| 4 | Sucher | KI-Rechner | llmdet base (seit S-1), etwa ein Bild je Sekunde. Er hört nur zu, solange jemand fragt, und hält ein langsames WLAN aus (`zuhoeren.py`). | läuft: `semantic_perception` mit `yolov8s-worldv2.pt` |
| 5 | Prüfer | KI-Rechner | Grounding DINO oder ein Verwandter: zweiter Blick, später die Fläche des Gegenstands. | fehlt |
| 6 | Ort merken | KI-Rechner | Tiefe über die Fläche → Punkt auf der Karte, mit Zeit und Raum. | Gerüst: Tiefe nur in der Rahmenmitte, Speicher nur im Arbeitsspeicher |
| 7 | Fund bestätigen | App | „Tasse gefunden, Küche. Hinfahren?“ mit Bildausschnitt. | fehlt |
| 8 | Heranfahren | Jetson | Zum Standplatz 0,5 m vor dem Tisch, dann Stillstand. | Gerüst: Baum `pick_and_place`, Dienst nur als Attrappe |
| 9 | Nachsehen | KI-Rechner | Bild der Armkamera: Gegenstand neu finden, Greifpunkt. | Gerüst: Attrappe |
| 10 | Greifen | Jetson | MoveIt führt den Arm, die Basis ist gesperrt. | Arm in Einzelteilen |

## 3. Wo läuft was

| Ort | Was dort läuft | Was dort nicht läuft | Grund |
|---|---|---|---|
| App (iPhone) | Auftrag, Bestätigung, Bildausschnitt des Fundes, NOT-AUS | kein Modell | Die App bleibt Bedienung und Bestätigung. |
| OAK-D-S2 am Mast | Farbbild und Tiefe | vorerst kein Modell (`i_nn_type: none`) | Der Chip schafft nur kleine Modelle mit fester Wortliste. Luxonis führt YOLOE dafür: spätere Möglichkeit, wenn die Liste feststeht. |
| Jetson | Kameratreiber (verkleinert die Bilder selbst und sendet nur, wenn der Sucher zuhört; seit 27.12.2026 ohne `semantic_stream_relay`, 5 Farb- und 2 Tiefenbilder je Sekunde), Nav2, Anfahrpunkt prüfen, Arm führen, Schutzkette | kein Modell | Schon ausgelastet (Last 11 im Stand mit Kamera, `ki_erkundung/STATUS.md`). Fahren und Schützen hängen nicht am WLAN. |
| KI-Rechner | Planer, Sucher, Prüfer, Objektspeicher, Feinerkennung | keine Fahr- und Armbefehle | Er rechnet und meldet. |
| Gemini 305 am Handgelenk | Nahbild und Tiefe, 4 bis 100 cm | kein Modell | Reiner Sensor. |

## 4. Was schon im Repository steht

- `src/semantic_perception/`: YOLO-World über `ultralytics` auf dem
  KI-Rechner, Dienst `/world_model/get_object_pose` (deutsche Klasse →
  Pose auf der Karte). Am 26.08.2026 motorlos abgenommen: echte Tasse mit
  Treffsicherheit 0,694. Ohne Bezug zur Karte meldet der Knoten
  „nicht gefunden“. Deutsche Namen werden auf englische Suchwörter
  abgebildet („cup“ 0,396, „Tasse“ 0,029; `docs/ROBOT_TRANSFER.md`).
- `semantic_stream_relay`: Farbbild als JPEG und Tiefe als 16-Bit-PNG,
  2-mal je Sekunde, vom Jetson zum KI-Rechner. Die Bildgröße folgt dem
  Profil der Kamera: 320 × 180 mit `oak_params.yaml` (Vorgabe, für die
  Navigation), 640 × 360 mit `oak_params_slam.yaml`.
- `src/bt_orchestrator/bt_xml/pick_and_place.xml`: Suchen, Anfahrpunkt mit
  0,50 m Abstand, Fahren, Feinerkennung, Greifen. Nur die Suche hat einen
  echten Dienst; der Rest läuft gegen `mock_servers`.
- App: Auftragsarten Raum, Greifen, Bringen, Erkunden. Keine Bilder.
- Arm (Branch `claude/nifty-curie-urvhlm`): Eigenbau mit Hubachse und sechs
  Gelenken, in Einzelteilen. Greifer nicht konstruiert, MoveIt nicht
  eingerichtet. Armkamera Orbbec Gemini 305 zwischen J5 und J6 gewählt
  (12.11.2026), nicht montiert. Ablauf dort schon: „Sehen, fahren, nachsehen“.

## 5. Mastkamera: fester Winkel, kein Antrieb

Entscheidung E-S2 und E-S6 (Abschnitt 10): Die Kamera wird fest so geneigt,
dass sie Gegenstände auf Tischhöhe am besten findet.

Gerechnet wie in `docs/ARM_KONTEXT.md` (Arm-Branch): Kamera 1,35 m hoch,
42° Bildwinkel in der Höhe bei 16:9, Entfernungen ab Gehäusefront.
Greifplatz heißt: Gehäusefront 0,5 m vor der Tischkante, Tasse 15 cm
hinter der Kante.

| Neigung | Tisch 0,75 m im Bild ab | Tasse am Greifplatz | Bild reicht in 3 m bis | Bewertung |
|---|---|---|---|---|
| 4° (Stand 28.11.) | 1,17 m | nicht im Bild | 2,30 m | gut für Türen, schlecht für Tische |
| 15° | 0,70 m | nur der obere Teil | 1,68 m | für den Greifplatz zu flach |
| 19° (früher 18,94°) | 0,60 m | ganz, am unteren Rand | 1,46 m | bester Wert für Tische; geparkter Arm außerhalb des Bildes |
| 25° | 0,46 m | ganz | 1,13 m | Armgehäuse ragt ins Bild; ferne Arbeitsplatten fallen oben heraus |
| 30° | 0,36 m | ganz | 0,86 m | zu steil |
| 15° mit 4:3-Bild (55°) | 0,53 m | ganz | 2,04 m | Tische und fast ganze Türen, ohne Mechanik; ungetestet |

Folgerungen:

- **Etwa 19° ist der Zielwert.** Der genaue Wert wird in S-2 am Roboter
  gemessen (Bodenebene wie am 27.07.2026, Werkzeug
  `werkzeuge/neigung_messen.py`). In S-2 gilt er nur als Startargument
  `cam_pitch:=…`. In `oak.launch.py` kommt er erst nach bestandenem B3, als
  eigener, getesteter Sensor-Schritt.
- **Heute passen Kamera und Software nicht zusammen.** Laut `AGENTS.md`
  steht die Kamera waagerecht (gemessen 3 bis 5° nach unten),
  `oak.launch.py` veröffentlicht ohne Angabe 18,94°. Das verschiebt einen
  berechneten Ort auf 2 m um etwa einen halben Meter, vor allem in der Höhe;
  waagerecht sind es etwa 20 cm.
- **Ein Antrieb ist nicht nötig.** Er brächte nur den waagerechten Blick
  für Türen zurück (geparkte KI-Erkundung). Über 1,4 m reicht der Arm
  nicht, den Greifraum sieht die Armkamera. Er kostet Genauigkeit: 1°
  Winkelfehler sind auf 2 m 3,5 cm in der Höhe, waagerecht auf Tischhöhe
  aber nur etwa 1 cm (nachgerechnet am 24.12.2026).
- **Für die Navigation bringt die Neigung nichts.** Die Raumfahrt startet
  die Kamera nicht, und sie ist seit dem 04.11.2026 nicht für Hindernisse
  vorgesehen.
- **Selbstprüfung der Neigung** (Vorschlag, nach S-2): Der Sucher misst beim
  Start die Bodenebene im Tiefenbild und vergleicht sie mit dem
  eingestellten Winkel. Sie soll eine verrutschte Kamera bemerken, wie im
  November 2026 (3 bis 5°), nicht das letzte Grad: S-2 hat gezeigt, dass Boden,
  Farbbild und Wasserwaage um 1 bis 2° auseinanderliegen dürfen. Die Grenze ist
  darum 3° (Entwurf bis 27.12.2026: 1°). In S-2 misst dafür ein eigenes Werkzeug;
  in den Knoten kommt die Prüfung erst, wenn B3 bestanden ist.
- **Tiefe und Farbe aus derselben Sicht** (27.12.2026): Die OAK hat drei
  Linsen und rechnet die Tiefe für eine davon. Für den Sucher muss das die
  Farbkamera sein (`stereo.i_board_socket_id: 0`), sonst liest er die Tiefe
  neben dem Gegenstand. Werkzeug und Knoten prüfen das bei jedem Bild. Liegen in
  S-2 die seitlichen Maße umso mehr daneben, je weiter die Tasse am Bildrand
  steht, ist der nächste Verdächtige ein Autofokus der Farbkamera: Er ändert die
  Brennweite.
- **Maßstab der Tiefe** (27.12.2026): Jede OAK kann etwas zu weit oder zu nah
  messen, unsere 3,6 % zu weit. Der Wert folgt aus dem Boden: Höhe laut Maßband
  geteilt durch Höhe laut Kamera. `neigung_messen.py` nennt ihn, der Sucher nimmt
  ihn als `depth_scale`. Er gehört zur Kamera, nicht zur Wohnung, und wird je
  Roboter einmal gemessen.
- **Möglichkeit ohne Mechanik:** Der Farbsensor liefert auch 4:3 mit 55°
  in der Höhe (Luxonis: 69° × 55°). Nicht Teil von S-2 (21.12.2026): Ein
  anderes Bildformat bräuchte einen neuen Bildsatz und eine neue Lastmessung
  der Weitergabe. Offen.

## 6. Modelle

| Modell | Rolle | Stärke | Schwäche | Stand |
|---|---|---|---|---|
| YOLO-World | Sucher | schnell; schon eingebaut | schwächer bei kleinen Gegenständen; englische Suchwörter nötig | läuft |
| YOLOE, YOLOE-26 | Sucher, Anwärter | gleiche Tempoklasse; laut Veröffentlichung besser als YOLO-World v2; liefert die Fläche; nimmt auch ein Beispielbild | bei uns ungetestet; AGPL | S-1 |
| Grounding DINO, LLMDet | Prüfer | genauer; versteht Beschreibungen | langsamer; empfindlich für die Wortwahl | S-1 |
| SAM 3 | Prüfer und Fläche | findet zu einem Wort alle Exemplare mit genauer Fläche | groß; Gewichte nur nach Freischaltung | noch nicht angebunden |
| Sprachmodell mit Bild | Rückfrage im Zweifel | versteht Zusammenhang | Sekunden je Antwort; in der Türen-Reihe 25 bis 27 von 50 | noch nicht angebunden |

Die neueren Grounding-DINO-Fassungen 1.5 und 1.6 gibt es nach heutigem
Wissen nur als Cloud-Dienst. Sie scheiden aus: Bilder der Wohnung
verlassen das Haus nicht (MASTERPLAN 10.1, Punkt 6).

**Fläche statt Rahmenmitte:** Heute nimmt der Sucher die Tiefe in der Mitte
des Rahmens. Bei einer Tasse mit Henkel liegt dort oft der Hintergrund.
`ki_erkundung/KONZEPT.md` verlangt für KI-5 schon „Tiefe über die Fläche“
und „nicht gefunden statt erfundener Lage“.

**Erwartung vor der Messung:** S-1 misst mit 640 × 360 (Profil
`oak_params_slam.yaml`). Eine 9 cm breite Tasse ist darin gerechnet etwa
42 Bildpunkte breit auf 1 m, 21 auf 2 m und 14 auf 3 m. Ob das für „fern“
reicht, zeigt S-1. Mit dem Vorgabeprofil 320 × 180 wären es halb so viele.
Welches Profil die Kamera beim Suchen nutzt, ist für S-3 zu entscheiden
(Last auf dem Jetson). Größere Bilder als 640 × 360 wären eine eigene
Änderung an Kamera und Weitergabe.

## 7. Nahbereich

**Zuerst ein fester Standplatz** (Entscheidung E-S3): Christopher setzt in
der App einen Platz vor dem Tisch, so wie heute ein Fahrziel. Amadeus
fährt zum Greifen nur dorthin. Dafür ist kein neuer Sensor nötig.

**Später wählt Amadeus den Platz selbst.** Dafür fehlt Sicht im letzten
halben Meter:

- Der Laser misst auf 0,705 m (10.11.2026, in S-2 am 27.12.2026 bestätigt). Er
  läuft knapp unter einer 75 cm hohen Tischplatte durch. Hat der Tisch darunter
  einen Rahmen, trifft er den: beim Tisch aus S-2 1,6 cm hinter der Kante. Ohne
  Rahmen sieht er nur Beine, und was niedriger ist, gar nicht: Stühle, Hocker,
  Couchtische. Der Abstand zur Kante muss also von der Kamera kommen. Die
  Fahrsoftware rechnet noch mit 0,75 m (`stl27l.launch.py`); auf der ebenen Karte
  ändert das nichts.
- In Armhöhe überwacht vorn nichts (Arm-Konzept: Arbeitsplatten,
  Fensterbänke und Regalböden träfen zuerst den Arm).
- Die VL53 sind seit dem 07.12.2026 für Raumfahrten aus. Am 15.11.2026
  stand die linke vordere Ecke 0 bis 2 cm vor einem Eimer: schmales
  Sichtfeld, Seiten nie gesehen.

**Benewake Nova 20** (Unterlagen vom Projektinhaber: Datenblatt V2.2,
Handbuch V1.0): 20 Messpunkte in einem senkrechten Fächer von 40°,
Reichweite 1 m bei 10 % Rückstrahlung, Genauigkeit 3 cm bis 0,3 m und 5 cm
bis 0,5 m, 10 Hz (einstellbar bis 50), 5 V, seriell, 25 × 21 × 14 mm.
Bewertung ohne Test:

- Sie misst entlang einer Linie, nicht über eine Fläche. Was neben dem
  Fächer steht, sieht sie nicht.
- Brauchbare Aufgaben: Bodenwächter auf der Fahrlinie (Fächer schräg nach
  unten), Kantenwächter in Tisch- und Armhöhe am Mast, Eckenwächter mit
  liegendem Fächer an den vorderen Ecken.
- Offen in den Unterlagen: Blindbereich (10 cm oder 5 cm), Breite des
  Fächers quer, Genauigkeit über 0,5 m, Verhalten an Chrom, Glas und
  schwarzen Möbeln, gegenseitige Störung, Treiber für Linux und ROS.
- Der Hersteller schreibt: keine eigenständige Sicherheitsfunktion.

Zur Wahl für später stehen ein Satz Nova 20, die vorhandenen VL53 oder ein
zweiter, niedrig montierter Laser (Entscheidung E-S7, offen). Jeder
Nahsensor ist eine eigene Sicherheitsänderung mit eigenem Test
(AGENTS.md, Regel 7).

## 8. Stufen

| Stufe | Was geschieht | Fahrt | Hängt ab von |
|---|---|---|---|
| S-1 Vergleichen | Sucher und Prüfer am Schreibtisch auf Fotos der Mastkamera vergleichen. Ergebnis: ein Sucher, ein Prüfer, gemessener Speicher. | keine | nichts |
| S-2 Sehen im Stand | llmdet base im Knoten `semantic_perception` (zweite Instanz `ki_sehen_sucher`), Tiefe über die Fläche des Rahmens. Kamera auf etwa 19°, an der Bodenebene nachmessen. Berechneten Ort einer Tasse gegen das Maßband prüfen (B3). Der Speicher kennt die Zeit des letzten Sehens; den Raum bekommt er erst in S-3 (braucht Karte und Lokalisierung). 4:3-Bild verschoben. | keine | S-1 |
| S-3a Last messen | Kamera und Fahrsoftware laufen zusammen auf dem Jetson, ohne Antrieb: Reicht die Rechenzeit, bleiben die Sensoren pünktlich? Auftrag: `AUFTRAG_S3A.md`. | keine | S-2; **bestanden am 31.12.2026** (Teil 3, `AUFTRAG_S3A3.md`) |
| S-3b Fund auf der Karte | Der Sucher merkt sich Gegenstand, Ort auf der Karte, Raum und Zeit (Abschnitt 17); die App zeigt den Fund. Im Stand. | keine | S-3a; gebaut am 31.12.2026, am Roboter noch nicht, Anzeige in der App fehlt |
| S-3 Suchen mit Fahrt | Christopher tippt Räume an, und der Sucher meldet an jedem Halt, was er sieht. Später: Umsehen an festen Standplätzen, und die App meldet den Fund mit Bildausschnitt. | wie in K-7 | S-3a, Fahrsoftware K-7; erster Auftrag vorbereitet am 01.01.2027 (`AUFTRAG_S3.md`, `AUFTRAG_S3_JETSON.md`) |
| S-4 Heranfahren | Zum Standplatz 0,5 m vor dem Tisch fahren und stillstehen. Ohne Arm. | neu | Standplatz in der App |
| S-4b Platz selbst wählen | Tischkante und freien Platz selbst finden. | neu | Nahsensor (E-S7), Prüfung der Fläche aus dem Tiefenbild, eigene Sicherheitsänderung |
| S-5 Greifen im Stand | Arm, Greifer, Gemini 305, MoveIt. Basis gesperrt. Entspricht M8 im Arm-Plan. | keine | Arm gebaut und eingemessen |
| S-6 Alles zusammen | Finden, hinfahren, greifen, bringen. Entspricht M9. | ja | S-4 und S-5 |

## 9. Messen (S-1)

Wie beim Fallsatz für den Planer: fester Bildsatz und feste Grenzen, bevor
ein Modell in den Roboter kommt.

**Bildsatz:** etwa 200 Fotos aus der Mastkamera, wie der Sucher sie
bekommt. Zuerst Tassen und Becher auf dem Tisch (E-S5), je Entfernung von
1 bis 3,5 m, dazu mindestens 50 Fotos ohne Tasse. Die Fotos bleiben auf dem
KI-Rechner. Im Repository liegen nur die Werkzeuge und zwölf erfundene
Bilder.

| Kriterium | Frage | Grenze |
|---|---|---|
| B1 Gefunden | Der Gegenstand ist im Bild. Wird er gefunden? | mindestens 90 %, getrennt für nah (bis 2 m) und fern |
| B2 Nichts erfunden | Der Gegenstand ist nicht im Bild. Bleibt es dabei? | höchstens 1 von 50 Bildern mit falschem Treffer; belegt erst ab 50 solchen Bildern |
| B3 Ort | Wie weit liegt der berechnete Ort neben dem Maßband? | 10 cm aus 2 bis 3 m, 5 cm aus 1,5 m (ab S-2) |
| B4 Zeit | Wie lange dauert ein Bild? | Sucher 0,5 s, Prüfer 3 s |
| B5 Speicher | Passen Planer, Sucher und Prüfer zugleich auf die Karte? | zusammen 20 GB (Planer `qwen3.5:9b` 5,6 GB, gemessen in P-1 am 26.12.2026) |

Der Projektinhaber hat diese Grenzen am 17.12.2026 bestätigt (E-S8).

Seit E-S9 (21.12.2026) zählen Tassen-Treffer auf einem eingezeichneten Glas
weder als Fund noch als Fehler: Auswertung immer mit `--grau Glas`.

Ein Treffer zählt, wenn er denselben Namen trägt und den eingezeichneten
Rahmen genug überdeckt (IoU ab 0,3). Die Schwelle eines Modells wird
gesucht, nicht geraten: die kleinste, die B2 einhält.

**B3 in S-2 (Werkzeug `werkzeuge/ort_pruefen.py`):** Amadeus steht still,
auf dem Jetson läuft nur die Kamera. Gemessen wird mit dem Maßband nur, was
ohne Winkel genau geht, denn Amadeus aufs Grad gerade hinzustellen ist im
Alltag nicht machbar (Christopher, 21.12.2026). An der Tischkante liegen drei
Marken im Abstand von 30 cm; die Tasse steht mit der Vorderkante an der
Kante. Je Standplatz (etwa 1,5, 2, 2,5 und 3 m) ein Maß auf dem Boden: Mitte
der Gehäusefront bis unter die mittlere Marke. Wie schräg Amadeus steht und
in welcher Richtung die Mitte liegt, wird aus den drei Tassen geschätzt
(kleinste Quadrate). Was dann noch abweicht, zählt: die Entfernung gegen das
Maß und die Abstände der Tassen gegen 30 cm. Je Tasse der Median aus
mindestens 3 frischen Erkennungen des Suchers in `base_link`. B3 ist
erfüllt, wenn jede der 12 Tassen in ihrer Grenze liegt (ein Maß bis 1,75 m
zählt als nah).

Grenzen dieser Prüfung: Ein fester seitlicher Drehfehler der Kamera sieht aus
wie schräges Hinstellen und bleibt unentdeckt. Ein seitlicher Fehler einer
einzelnen Tasse verteilt sich zum Teil auf die anderen zwei. Der Bericht
nennt als Hinweis, was eine Abweichung nahelegt (berichtigt am 24.12.2026):

- Die Tasse erscheint mit dem Abstand höher oder tiefer: falsche Neigung
  (1,7 cm je Grad und Meter).
- Der Entfernungsfehler wächst mit dem Abstand: Maßstab der Tiefe.
- Die Entfernung ist überall gleich falsch: Lage von Gehäusefront oder
  Kamera, dazu etwa 1 cm je Grad falscher Neigung.
- Die Abstände der Tassen stimmen nicht: Bildwinkel.

B3 prüft nur den Ort in der Ebene. Eine um einige Grad falsche Neigung kann
B3 bestehen; darum zählt der Hinweis zur Höhe auch bei „erfüllt“.

## 10. Entscheidungen des Projektinhabers

Im Gespräch vom 17.12.2026, spätere mit Datum.

| Nr. | Frage | Entscheidung | Wortlaut |
|---|---|---|---|
| E-S1 | Modelle nur auf dem KI-Rechner? | ja | „Ja, Modelle nur auf dem KI-Rechner.“ |
| E-S2 | Stellung der Mastkamera | für Tischhöhe neigen | „Die Mastkamera können wir so neigen, dass sie am optimalsten Gegenstände auf normaler Tischhöhe finden und detektieren kann.“ |
| E-S3 | Heranfahren an Möbel | zuerst fester Standplatz | „Da wir vom Einfachen ins Schwierige gehen, wollen wir am Anfang einen festen Standplatz setzen. […] Später muss er ja aber selber Standplätze finden, weil die Gegenstände ja dann nicht immer an derselben Stelle stehen.“ |
| E-S4 | Darf die App ein Bild des Fundes zeigen? | ja | „Die App darf ein Bild des Fundes zeigen“ |
| E-S5 | Erster Gegenstand, erste Fläche | Tisch, Tasse oder Becher | „als Fläche und Gegenstand gerne Tisch und eine normale Tasse oder Becher als erstes.“ |
| E-S6 | Kamera fest oder mit Antrieb? | fest | „ich bestätige, dass wir die OAK auf einen festen Winkel fixieren.“ |
| E-S7 | Welcher Nahsensor für selbst gewählte Plätze? | offen | Vorschlag des Projektinhabers: „Vielleicht hilft auch dieser Sensor der Nova 20.“ Ein Testwerkzeug dafür ist nicht gewünscht („Nein, kein Testwerkzeug.“). |
| E-S8 | Gelten die Grenzen B1 bis B5 aus Abschnitt 9? | ja | „Grenzen gelten“ |
| E-S9 | Zählt ein Glas, das als Tasse erkannt wird, als Fehler? | nein: Glas ist Grauklasse (`--grau Glas`) | „Glas ist kein Fehler“ (21.12.2026). Jeder Fund wird mit Bild in der App bestätigt (E-S4); ein Glas lehnt Christopher dort ab. |
| E-S10 | Gelten Finden und Anfahren auch für HomeMY? | ja; der gemeinsame Teil wird einmal für beide gebaut (Abschnitt 14) | „Mit der OAK Gegenstände finden und anfahren wird nicht nur das Ziel von dem Roboter Amadeus sein, sondern gleichzeitig auch von dem zweiten Roboterprojekt HomeMY. […] Aber das Gegenstände finden und anfahren bleibt gleich, nur dass halt die Fahrsoftware dann bei Homie anders ist.“ (24.12.2026) |
| E-S11 | Ist S-2 bestanden? 9 von 12 Tassen lagen in der Grenze; mit der umgerechneten Entfernung (Kamera misst 3,6 % zu weit) alle 12, gerechnet und nicht neu gemessen. | ja | „S-2 ist bestanden“ (27.12.2026) |
| E-S12 | Darf die Fahrsoftware einmal ohne Antrieb zusammen mit der Kamera laufen (S-3a), und wann? | ja, vor K-7 | „ich will erst s-3a und später k-7“ (27.12.2026) |
| E-S13 | Wird die erste Suche mit Fahrt vorbereitet? | ja, nur der Auftrag; die Fahrt gibt Christopher erst vor Ort frei | „Und du kannst der anderen Session sagen, dass sie den ersten Auftrag für die Suche nach Gegenständen vorbereiten kann.“ (nach K-7, an die Session der Fahrsoftware) |

Folge von E-S4: `AGENTS.md` sagt heute „Kamerabilder der Wohnung bleiben
auf Jetson und KI-Rechner“. Der Satz wird mit Stufe S-3 um die Anzeige in
der App ergänzt, wenn die App das Bild wirklich zeigt. Bis dahin gilt er
unverändert.

Offen bleibt außerdem, ob für S-4b das Tiefenbild der OAK die freie Fläche
vor dem Tisch einmalig im Stand prüfen darf. Das berührt die Entscheidung
vom 04.11.2026 (OAK nicht für Hindernisse).

## 11. Grenzen und Risiken

- Kleine Gegenstände auf große Entfernung sind bei 640 × 360 nur wenige
  Bildpunkte groß (Abschnitt 6).
- Der Laser sieht Möbel unter 0,7 m nicht; die Fahrplanung kennt den
  Überstand des Arms nicht. Darum fährt die Basis nur mit geparktem Arm.
- Die Gemini 305 misst ohne eigenes Lichtmuster. Durchsichtige oder
  glänzende Flaschen ergeben Lücken. Darum zuerst eine matte Tasse.
- Der Arm hat keine Bremsen; der NOT-AUS nimmt die ganze Spannung
  (Arm-Konzept). Greifen bleibt bis M8 eine eigene Linie.
- WLAN-Ausfall: Sucher und Prüfer melden dann nichts. Fahren und Schützen
  laufen auf dem Jetson weiter.

## 12. Rückfall

`ki_sehen/` ändert nichts am Roboter, an der App und an
`semantic_perception`. Rückfall: den Ordner nicht benutzen oder den Commit
zurücknehmen. Fotos und Ergebnisse liegen außerhalb des Repositorys und
werden von Hand gelöscht.

## 13. Quellen

- YOLOE: <https://arxiv.org/abs/2503.07465>, YOLOE-26: <https://arxiv.org/abs/2602.00168>
- Grounding DINO und YOLO-World im Vergleich: <https://playground.roboflow.com/models/compare/grounding-dino-vs-yolo-world>
- Empfindlichkeit für die Wortwahl (LexiDet-OVD): <https://arxiv.org/pdf/2611.29851>
- LLMDet: <https://huggingface.co/iSEE-Laboratory/llmdet_large>
- SAM 3: <https://ai.meta.com/blog/segment-anything-model-3/>
- Luxonis, KI auf der Kamera: <https://docs.luxonis.com/overview/toplevel-features/ai_capabilities.md>
- OAK-D S2: <https://docs.luxonis.com/hardware/products/OAK-D%20S2>
- Orbbec Gemini 305: <https://store.orbbec.com/products/gemini-305>
- Benewake Nova 20: Datenblatt V2.2 und Handbuch V1.0 (26.09.2026), vom Projektinhaber übergeben, nicht im Repository

## 14. Zwei Roboter, ein gemeinsamer Teil

Seit E-S10 (24.12.2026) gilt das Finden und Anfahren für Amadeus und HomeMY.
HomeMY bekommt laut Christopher dieselbe Kamera, eine andere Fahrgeometrie,
eine eigene Fahrsoftware und einen deutlich stärkeren Linux-Rechner.

| Teil | gemeinsam, einmal gebaut | je Roboter eigen |
|---|---|---|
| Erkennen | Modell, Wortliste, Schwelle (`semantic_perception`) | kurze Probe aus der eigenen Kamerahöhe |
| Ort berechnen | Bildpunkt und Tiefe → Punkt; Tiefe aus Sicht der Farbkamera (`stereo.i_board_socket_id: 0`) | Höhe, Neigung, Rollwinkel und Lage der Kamera, Maßstab der Tiefe, gemessen mit S-2 |
| Merken (S-3) | Gegenstand, Ort auf der Karte, Raum, Zeit | Karte und Lokalisierung |
| Auftrag und Ergebnis | „Suche X, vielleicht in Raum Y“ (Abschnitt 15) | – |
| Anfahren (S-4) | Übergabe: Gegenstand, Ort auf der Karte, Alter | Standplatz, Abstand zum Möbel, Weg, Schutzkette |
| Rechenlast | Modelle auf dem KI-Rechner (E-S1) | Amadeus: Kamera und Fahrt zusammen messen, bevor S-3 fährt. HomeMY: vermutlich unkritisch, ungemessen |

Regeln:

- Der gemeinsame Teil meldet Orte, er berechnet keinen Weg und sendet keinen
  Fahrbefehl.
- Maße eines Roboters stehen nie fest im gemeinsamen Teil. Der Knoten hält das
  ein (er nimmt die Lage der Kamera aus TF). In den Werkzeugen stehen noch
  vier Werte von Amadeus: `FRONT_X_M` und `BASE_LINK_HOEHE_M` in
  `sehen/ort.py`, `KAMERAHOEHE_M` und `CAM_PITCH_EINGETRAGEN` in
  `sehen/neigung.py`; die beiden wichtigen lassen sich mit `--front-x` und
  `--kamerahoehe` ändern. Der Rest wird getrennt, wenn HomeMY an der Reihe ist.
- Karten, Fotos und Maße wandern nie von einem Roboter zum anderen.
- Zuerst Amadeus. Bis dahin bleibt alles in diesem Repository; nach HomeMY wird
  nichts kopiert.

**Wohin der gemeinsame Teil umzieht** (Plan der Session „HomeMY Roboter
Fahrsimulation“, dort von Christopher am 26.12.2026 freigegeben: „Ja, du hast
die Freigabe von mir, den Plan, den du erstellt hast, durchzuführen.“):

1. Nach K-7 kommt zuerst die Hauptlinie nach `main` (PR 108), dann
   `claude/ki-auftraege`, dann dieser Zweig, immer als Merge-Commit. Das macht
   die Session „Amadeus_Cloud“.
2. Nach S-2 und dem Modellvergleich P-1 ziehen „Gegenstände finden“ und
   „Aufträge in Worten“ in ein gemeinsames Repository um, wie beim Arm. Jeder
   Roboter bindet es in einer festen Version ein.

**Über HomeMY bekannt** (Angaben derselben Session, hier nicht geprüft):

- Kamera oben am Roboter, mittig, Blick nach vorn, laut CAD 1,20 bis 1,29 m
  über dem Boden. Am echten Roboter ist das noch nicht gemessen. Die Neigung
  stellt Christopher von Hand ein; gemessen wird sie dann wie in S-2.
- ROS 2 Jazzy (Amadeus: Humble).
- Seine Fahrsoftware nimmt Ziele als Auftrag an (`go_to_room`, `go_to_table`).

Vor dem Umzug zu lösen: `semantic_perception` braucht heute `robot_interfaces`,
das Nachrichtenpaket von Amadeus.

## 15. Aufteilung und Schnittstelle mit `ki_auftraege/`

Am 24.12.2026 auf Christophers Bitte zwischen den Sessions „OAK“ und
„KI-Integration“ abgesprochen („… wer was macht, damit es keine Doppelungen
gibt“):

| Wer | Was |
|---|---|
| OAK (`claude/oak-gegenstaende`) | `ki_sehen/` und `src/semantic_perception/` ganz: S-2 mit Auswertung, S-3, S-4, S-4b. Nach bestandenem B3 und mit Christophers Ja: Neigung in `oak.launch.py`, Dienst `amadeus-ki` auf llmdet samt Netzwerkprofil. In der App nur Anzeige und Bestätigung eines Fundes |
| KI-Integration (`claude/ki-auftraege`) | `ki_auftraege/` ganz: P-1 bis P-3b, dazu Aufträge in Worten in der App. Von P-4 nur die Auswahl im Planer und die Fälle dazu |
| keine von beiden | Arm und Greifen (S-5, S-6, P-5), eingefrorene Fahrsoftware |

- `claude/ki-sehen-s2` ist abgelöst, dort schreibt niemand mehr.
- Die Kopie von `ki_auftraege/` in diesem Zweig wird hier nicht geändert.
- Wer im Reiter „Karte“ der App Dateien ändern will, die beide brauchen, sagt
  es dem anderen vorher.
  Seit dem 24.12.2026 arbeitet „KI-Integration“ nach eigener Angabe an P-2 und
  ändert dafür in der App `RobotMapView.swift`, das Xcode-Projekt,
  `Package.swift`, `Info.plist`, `mock_rosbridge.py` und die README, dazu
  `.github/workflows/semantic-map-offline.yml`. Diese Dateien hier nicht
  anfassen, bis P-2 fertig ist.
- `amadeus-ki` startet neben dem Sucher auch den `llm_planner`; beim Umstellen
  beachten. Für alle Modelle zusammen gilt B5.

**Schnittstelle „suche“ (P-4), im Grundsatz abgesprochen.** Maßgeblich wird
`ki_auftraege/auftrag/vertrag.py`; gebaut wird sie erst, wenn S-3 so weit ist.

- Anfrage: neues Feld `gegenstaende` mit `id` und `name`, gebaut wie `raeume`.
  Die App liefert die Liste; der Auftragsdienst fragt weder Roboter noch Sucher.
- Entscheidung: neue Art `suche` mit Gegenstand und `raum_id`. Nur hier darf
  `raum_id` leer sein (Raum unbekannt).
- Ergebnis: `gefunden` (erst nach Christophers Bestätigung), `fund_abgelehnt`
  (etwa ein Glas), `nicht_gefunden`, `fehlgeschlagen`, `beendet`, `abgelehnt`
  (schon den Vorschlag abgelehnt), dazu `raum_id` und ein Meldungstext.
- Keine Koordinaten und keine Bilder an den Planer.
- Bis P-4 behandelt die App eine unbekannte Art als Fehler und schlägt dann
  keine Fahrt vor.

## 16. Was der Arm später braucht

Angabe der Arm-Sitzung vom 30.12.2026, hier nicht geprüft; maßgeblich ist deren
Repository `chris01-byte/roboterarm-robstride` (`contracts/auftrag.md`,
`contracts/flaeche.md`, Stand `a882237`). Alles lief dort nur in der Simulation, die Maße
gelten für den HomeMY. Beschlossen ist davon hier nichts.

- **Form** statt Klasse: `dose` (rund, oben zu, auch Flasche), `becher` (rund, oben offen,
  auch Glas und Tasse) oder `schachtel` (eckig).
- **Ort:** die Mitte des Gegenstands, auf 5 cm genau, wenn der Roboter steht. Als Höhe
  zählt die Tischfläche. Auf der Karte rechnet der Sucher auf die Mitte hoch (Abschnitt
  17), im Stand zum Roboter misst er die nahe Seite. Die Tischfläche misst er nicht.
- **Standplatz:** 28 cm vor der Tischkante. Dort sieht die Mastkamera von Amadeus den
  Gegenstand nicht mehr (Abschnitt 5: Tisch im Bild ab 0,60 m). Der Ort muss also vorher
  gemessen und auf dem letzten Stück mit den Rädern mitgenommen werden.
- **Nachtrag der Arm-Sitzung vom 31.12.2026** (Stand `992cbab`, hier nicht geprüft): Er greift
  bis 81 mm Breite, braucht vor der Tischkante 1,05 m gerade Anfahrt, und die Kamera an der Hand
  hat kein eigenes Licht.
- **Nachtrag vom 01.01.2027** (Stand `a187039`, hier nicht geprüft), neu ist ein Akku-Schutz:
  - Der Arm gibt sich erst frei, wenn man ihm zwei Spannungen nennt: ab wann er warnt und ab wann er
    ablegt (`akku_warnung_v`, `akku_ablegen_v`). Für Amadeus hängen sie von seinem Akku ab und müssen
    deutlich über dessen Abschaltspannung liegen. Noch nicht festgelegt.
  - `holen`, `abstellen` und `haltung` können mit `akku_leer` enden; dann braucht es einen Menschen.
  - **Solange der Arm „senkt“ meldet, darf Amadeus nicht fahren.** Das muss die Fahrsoftware später
    beachten (S-5, S-6).
- **Ohne vermessene Tischkante** (Lage, Drehung, Höhe, freier Platz daneben) greift der Arm
  nicht. Am HomeMY misst sie ein eigener Laser. Womit Amadeus sie messen soll, ist offen und
  Christophers Entscheidung (S-4b, E-S7).

## 17. Fundbuch: Funde auf der Karte (S-3b)

Gebaut am 31.12.2026 in `semantic_perception/fundbuch.py`, gemeinsamer Teil für beide
Roboter. Schalter `find_log`, Vorgabe aus.

| Frage | Regel | Grund |
|---|---|---|
| Wann zählt ein Bild? | Die Fahrsoftware meldete ihren Standort vor und nach der Aufnahme als sicher (Lücken bis 3 s erlaubt, die macht das WLAN), Räume und Standort gehören zur selben Karte, und Amadeus stand in der Sekunde davor (2 cm, 1°). | Ein falscher Standort ergibt einen falschen Raum. In der Fahrt verwischt das Bild. |
| Wann hört er der Kamera zu? | Nur wenn jemand sucht und ein Bild zählen würde, und dann ein Bildpaar nach dem anderen auf Abruf (`bilder_auf_abruf.py`, seit 01.01.2027). | In der Fahrt bleibt die Kamera still, wie in S-3a gemessen. Auch im langsamen WLAN staut sich nichts, das die Fahrsoftware oder die App aufhält. |
| Wann ist es ein Fund? | Nach drei Bildern. Was in zehn Minuten nicht dazu wird, fällt weg. | Ein einzelner Fehltreffer soll nichts melden. |
| Wann ist es derselbe Gegenstand? | Gleiche Klasse, höchstens 25 cm daneben und 30 cm höher oder tiefer. | Standort (etwa 5 cm und 2°) und Kamera zusammen; Tassen im Abstand von 30 cm bleiben getrennt. |
| Wo liegt er? | Median der letzten 15 Bilder. Von der Vorderseite eine halbe Breite weiter, höchstens 10 cm. | Sonst läge dieselbe Tasse von zwei Seiten aus an zwei Orten. |
| In welchem Raum? | In den Grenzen aus der App. Liegt er bis 50 cm daneben, der Raum, in dem Amadeus steht, sonst der nächste. An Türen, wo sie überlappen, der, in dem er tiefer liegt. | Die Grenzen sind von Hand gezeichnet und lassen Möbel an der Wand oft aus. Hinten auf der Arbeitsplatte wäre der nächste Raum manchmal der hinter der Wand. |
| Wo liegt es ab? | Eine Datei je Karte unter `~/.local/share/amadeus/funde` auf dem KI-Rechner. | Orte der Wohnung verlassen das Haus nicht. |

Der Dienst `/ki_sehen/get_object_pose` antwortet dann mit dem jüngsten Fund, das Thema
`/ki_sehen/funde_json` nennt alle, mit Raum, Zeit und dem Grund, falls gerade keiner möglich
ist. Dazu, wie viele Bilder er ausgewertet und auf wie vielen er den Gegenstand erkannt hat, auch
ohne brauchbaren Ort. Fahrbefehle sendet der Knoten nicht.

**Was HomeMY dafür liefern muss:** TF von der Karte bis zur Kamera, eine Standortmeldung
(`ready`, `map_fingerprint`, `time`) und die Räume als Vielecke. Die Namen der Themen sind
Parameter.

**Bild zum Fund** (seit 01.01.2027, für E-S4): Sobald ein Fund bestätigt ist, legt der Sucher einen
Ausschnitt mit etwas Umgebung daneben ab, und einen neuen nur, wenn er deutlich sicherer ist. Das
Bild bleibt auf dem KI-Rechner und verschwindet mit dem Fund. So kann ein Mensch nachsehen, ob es
wirklich die Tasse war.

Noch nicht drin: die Anzeige in der App, und dass er einen weggeräumten Gegenstand von selbst
streicht.

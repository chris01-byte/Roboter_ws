# ki_sehen – Gegenstände finden (Stufen S-1 und S-2)

Werkzeuge, um am Schreibtisch zu messen, welches Erkennungsmodell Tassen
auf Fotos der Mastkamera findet (S-1), und um im Stand zu prüfen, wie genau
der Sucher den Ort einer Tasse kennt (S-2). Kein Roboter fährt, nichts am
Roboter ändert sich. Warum und wie es weitergeht: [KONZEPT.md](KONZEPT.md). Stand:
[STATUS.md](STATUS.md).

## Was hier liegt

| Datei | Zweck |
|---|---|
| `werkzeuge/aufnehmen.py` | Seite mit Live-Bild der Mastkamera, Fotoplan und Auslöser, auch fürs Handy (braucht ROS 2 auf dem KI-Rechner) |
| `werkzeuge/beschriften.py` | Seite im Browser: Rahmen um jede Tasse ziehen, Entfernung wählen |
| `werkzeuge/vergleichen.py` | Modelle über die Fotos laufen lassen, Kriterien B1, B2, B4, B5 messen |
| `werkzeuge/neigung_messen.py` | S-2: Neigung, Rollwinkel und Höhe der Mastkamera aus dem Boden im Tiefenbild (braucht ROS 2, numpy, OpenCV) |
| `werkzeuge/ort_pruefen.py` | S-2: Seite, die den Sucher nach der Tasse fragt und den Ort mit dem Maßband vergleicht, Kriterium B3 (braucht ROS 2 und `robot_interfaces`) |
| `werkzeuge/funde.py` | S-3b: Wo ist die Tasse? Funde auf der Karte zeigen, suchen und von mehreren Standplätzen vergleichen |
| `werkzeuge/last_messen.py` | S-3a: Rechenlast des Jetson und Pünktlichkeit wichtiger Meldungen, eine Datei zum Kopieren, nur lesend |
| `kamera/oak_sehen.yaml` | Kameraprofil dieser Linie: Tiefe aus Sicht der Farbkamera, 5 Farb- und 2 Tiefenbilder je Sekunde, vom Treiber selbst verkleinert |
| `werkzeuge/s3_suche.sh` | S-3, auf dem Jetson: Fahrsoftware, Kamera und Mitschrift starten, lesen und beenden; schickt keine Raumaufträge |
| `werkzeuge/kamera_jetson.sh` | S-3: Mastkamera und `bilder_auf_abruf.py` auf dem Jetson in eigener Umgebung starten und beenden |
| `werkzeuge/bilder_auf_abruf.py` | S-3, auf dem Jetson: schickt dem Sucher auf jede Anfrage genau ein Bildpaar; sonst schweigt die Kamera |
| `werkzeuge/suche_mitlesen.py` | S-3: je Halt eine Zeile, was der Sucher gesehen hat; eine Datei, läuft auf beiden Rechnern, sendet keine Fahrbefehle |
| `sehen/` | Bildsatz-Format, Zuordnung, Kennzahlen, Anbindung der Modelle |
| `beispiel/` | zwölf erfundene Bilder (farbige Rechtecke), um den Ablauf zu zeigen |
| `umgebung/` | auf Vorrat: KI-Rechner und Jetson von null an einrichten, falls einer neu aufgesetzt werden muss ([EINRICHTEN.md](umgebung/EINRICHTEN.md)). S-2 benutzt die Umgebung aus S-1 |
| `probe/` | nachgestellte Mastkamera, Fahrsoftware und Sucher ohne Modell, um S-2 und S-3b mit echtem ROS ohne Roboter durchzuspielen |
| `tests/` | Tests ohne Grafikkarte, ohne Netz, ohne ROS |
| `AUFTRAG.md` | Auftrag S-1 für den lokalen KI-Agenten: richtet alles ein, du klickst nur |
| `AUFTRAG_S2.md` | Auftrag S-2 für den lokalen KI-Agenten: Kamera einmessen, Sucher starten, B3 prüfen |
| `AUFTRAG_S2N.md` | zurückgezogen, nicht ausführen |
| `AUFTRAG_S3A.md` | Auftrag S-3a: Kamera und Fahrsoftware zusammen, ohne Antrieb (ausgeführt am 27.12.2026) |
| `AUFTRAG_S3A2.md` | S-3a, Teil 2: Kommen die Bilder neben der Fahrsoftware an? (ausgeführt am 27.12.2026, nicht bestanden) |
| `AUFTRAG_S3A3.md` | S-3a, Teil 3: Findet der Sucher die Tasse fünf Minuten lang ohne Aussetzer? (ausgeführt am 31.12.2026, bestanden) |
| `AUFTRAG_S3.md` | S-3, erste Suche mit Fahrt: der Teil für den KI-Rechner (noch nicht ausgeführt) |
| `AUFTRAG_S3_JETSON.md` | S-3, der Teil für den Jetson (K-6z), hier nur die Abschrift. Maßgeblich ist `docs/handkartierung/AUFTRAG.md` auf dem Zweig der Fahrsoftware; die Fahrt gibt Christopher vor Ort frei |

## Auf dem KI-Rechner

Alle Befehle im Ordner des Repositorys. Am einfachsten in einer eigenen
Kopie neben der Arbeitskopie, damit dort nichts umgeschaltet wird:

```bash
git fetch origin claude/ki-sehen-s1
git worktree add ~/roboter_ws_sehen origin/claude/ki-sehen-s1
cd ~/roboter_ws_sehen
```

### 1. Probe ohne Fotos

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ki_sehen/beispiel --sucher attrappe --ablage /tmp/ki_sehen_probe
```

Das zeigt nur, wie der Bericht aussieht. `attrappe` ist kein Modell, sie
liest die Lösung aus dem Bildsatz.

### 2. Kamera stellen

Die Mastkamera fest auf etwa 19° nach unten stellen (Entscheidung E-S6).
Für S-1 reicht das Augenmaß mit Winkelmesser. Genau eingemessen wird in S-2.

### 3. Fotos aufnehmen

**Welche Kamera:** nur die OAK-D-S2 am Mast, über `aufnehmen.py`. Kein
Handy und keine andere Kamera. Gemessen werden soll genau das Bild, das
der Sucher später bekommt: dieselbe Linse, dieselbe Höhe und Neigung,
dieselbe Bildgröße, dasselbe JPEG.

**Achtung, Bildgröße:** Der Kamerastart ohne Angabe nutzt das Profil für
die Navigation und liefert nur 320 × 180. Für die Fotos das Profil dieser Linie
mit 640 × 360 angeben (`ki_sehen/kamera/oak_sehen.yaml`, vorher auf den Jetson
kopieren). `aufnehmen.py` zeigt bei jedem Foto die Größe an.

Vorbereiten:

1. Mastkamera fest auf etwa 19° nach unten stellen, Linse abwischen.
2. Eine Tassenstelle auf dem Tisch festlegen, etwa 15 cm hinter der Kante.
   Von dort mit dem Maßband sechs Plätze für die Gehäusefront auf dem
   Boden markieren: 1 / 1,5 / 2 / 2,5 / 3 / 3,5 m.
3. Drei bis fünf verschiedene Tassen und Becher bereitlegen (hell, dunkel,
   gemustert, mit und ohne Henkel), dazu Ähnliches für die Fotos ohne
   Tasse: Schüssel, Glas, Dose, Vase.
4. Amadeus an den ersten Platz stellen, Blick auf den Tisch. Es läuft kein
   Fahrstart, nur die Kamera. Auf dem Jetson:

```bash
ros2 launch robot_bringup oak.launch.py pointcloud:=false semantic_relay:=false external_rectifier:=false params_file:=$HOME/oak_sehen.yaml
```

5. Auf dem KI-Rechner prüfen, dass die Bilder ankommen:

```bash
timeout -s INT 12 ros2 topic hz /oak/rgb/image_raw/compressed
```

6. Auf dem KI-Rechner, in der ROS-Umgebung:

```bash
python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --adresse 0.0.0.0
```

Die angezeigte Adresse im Browser öffnen, am besten auf dem Handy im selben
WLAN (`<Adresse dieses Rechners>` durch die Adresse des KI-Rechners
ersetzen). Die Seite zeigt das Live-Bild der Mastkamera mit Raster und
gelbem Rahmen, den Fotoplan und einen großen Knopf mit Selbstauslöser. Ein
Foto in falscher Größe speichert sie nicht. Der Dienst `amadeus-ki` darf
dabei weiterlaufen; die Seite hört nur zusätzlich zu (so noch nicht
erprobt).

Wer das nicht von Hand machen will: [AUFTRAG.md](AUFTRAG.md) ist der
Auftrag für den lokalen KI-Agenten. Er richtet Kamera und Seite ein und
gibt den Link.

7. Drei Probefotos machen: Tisch und Tasse im gelben Rahmen, scharf, unter
   dem Bild steht 640 × 360? Ein falsches Foto löscht „Letztes Foto löschen“.

Aufnehmen, je Platz 20 Fotos mit Tasse (die Seite zählt mit):

1. Auf der Seite den Platz antippen, auf dem Amadeus steht (zuerst 1 m).
2. Tasse hinstellen, den Hinweis der Seite befolgen („Tasse nach links
   schieben“, „andere Tasse nehmen“ …), auf „Foto in 3 s“ tippen und aus dem
   Bild gehen. Die Seite speichert das erste Bild, das nach dem Countdown
   ankommt.
3. Ist ein Platz voll, nennt die Seite den nächsten. Amadeus dorthin
   schieben (kein Fahrstart läuft; AGENTS.md: bei laufendem Start nicht von
   Hand versetzen) und die Meldung antippen.
4. Einmal unterwegs sagt der Hinweis „Licht ändern“: Lampe an oder aus,
   Vorhang auf oder zu.

Fotos ohne Tasse, 60 Stück:

1. Nach dem letzten Platz führt die Seite zu „ohne Tasse“.
2. Dieselben Blicke ohne Tasse, auch mit Ähnlichem auf dem Tisch, dazu
   andere Blicke im Raum. Die Hinweise der Seite sagen, was als Nächstes.
3. Es darf nirgends im Bild eine Tasse stehen, auch nicht im Regal oder an
   der Spüle. Steht doch eine da, wird sie beim Beschriften eingerahmt.

Ist alles voll, zeigt die Seite „Alle Fotos sind da“. Dann im Terminal mit
Strg+C beenden und die Kamera auf dem Jetson beenden. Den Stand gibt es
jederzeit auch als Text:

```bash
python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --stand
```

Ohne Browser geht es auch im Terminal (`--terminal`): Eingabe speichert
ein Foto, eine Zahl setzt die Entfernung, `0` heißt ohne Tasse, `q` beendet.

Häufige Fehler: die Hand noch an der Tasse; nach dem Umsetzen den neuen
Platz nicht angetippt; eine vergessene Tasse im Hintergrund. Ohne 50 Fotos
ohne Tasse gilt B2 nicht als belegt.

### 4. Fotos beschriften

```bash
python3 ki_sehen/werkzeuge/beschriften.py ~/amadeus_bilder/s1
```

Die angezeigte Adresse im Browser öffnen. Je Foto: mit gedrückter
Maustaste einen Rahmen eng um jede Tasse ziehen, Entfernung prüfen,
Eingabe. Fotos ohne Tasse mit „Foto ohne Gegenstand“ bestätigen.

Hat der KI-Rechner keinen Bildschirm, die Seite mit `--adresse 0.0.0.0`
starten und vom Laptop im WLAN öffnen. Die Fotos gehen dann
unverschlüsselt durch das eigene WLAN.

### 5. Modelle vergleichen

Für die Prüfer einmalig, in der Umgebung, in der `ultralytics` liegt:

```bash
pip install transformers
```

Zuerst der Sucher von heute:

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --grau Glas --sucher yoloworld:yolov8s-worldv2.pt
```

Dann die Anwärter. Jedes Paar aus Sucher und Prüfer wird mit ausgewertet:

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --grau Glas \
  --sucher yoloworld:yolov8s-worldv2.pt --sucher yoloworld:yolov8l-worldv2.pt \
  --sucher yoloe:yoloe-26s-seg.pt --sucher yoloe:yoloe-26l-seg.pt \
  --pruefer gdino:tiny --pruefer gdino:base --pruefer llmdet:base \
  --ergebnis ~/amadeus_bilder/s1_ergebnis.json
```

Beim ersten Lauf lädt jedes Modell seine Gewichte aus dem Netz (GitHub und
Hugging Face). Dabei gehen keine Fotos hinaus. Die Läufe werden im
Bildsatz unter `laeufe/` gespeichert; ein zweiter Aufruf rechnet nur neue
Fotos nach. `--neu` rechnet alles neu.

Weitere Angaben: `yoloe:yoloe-26l-seg.pt@1280` rechnet mit größerem Bild,
`yoloworld:yolov8s-worldv2.pt@320` mit kleinerem. Das Zweite zeigt in etwa,
was beim Profil für die Navigation (320 × 180) übrig bliebe.
`--nur-auswerten` startet kein Modell und liest die gespeicherten Läufe.

### 6. Bericht lesen

Je Modell steht da, bei welcher Schwelle es B2 einhält und wie viele Tassen
es dann findet, getrennt für nah und fern und je Entfernung. Am Ende steht
das Ergebnis. Der Bericht enthält nur Zahlen und Modellnamen, keine Fotos.


Finden alle Modelle kaum etwas und stehen die Schwellen um 0,9, liegt es oft
an der Beschriftung: ein Foto ohne eingezeichnete Tasse, in dem doch eine
steht. Diese Fotos nennt der Vergleich ohne neuen Modelllauf:

```bash
python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --grau Glas --nur-auswerten --nachpruefen 15 \
  --sucher yoloworld:yolov8s-worldv2.pt --sucher yoloworld:yolov8l-worldv2.pt \
  --sucher yoloe:yoloe-26s-seg.pt --sucher yoloe:yoloe-26l-seg.pt \
  --pruefer gdino:tiny --pruefer gdino:base --pruefer llmdet:base
```

In `beschriften.py` springt das Feld „Zu Foto“ zu einem genannten Foto
(oder die Adresse mit `&datei=b_0042.jpg`). Nach dem Korrigieren denselben
Befehl noch einmal: Die gespeicherten Läufe bleiben gültig, ausgewertet wird
in Sekunden.

Zwei Auswerteregeln, ebenfalls ohne Modelllauf (an denselben Befehl mit
`--nur-auswerten` anhängen):

- `--eine-klasse-je-ort`: Je Ort zählt nur der stärkste Treffer, gleich
  welcher Klasse. Hält ein Modell ein Glas eher für „drinking glass“ als für
  „cup“, zählt dort keine Tasse.
- `--grau Glas`: Tassen-Treffer auf einem eingezeichneten Glas zählen weder
  als Fund noch als Fehler. Seit E-S9 (21.12.2026) gilt das immer; die
  Befehle oben enthalten es schon.

Der Bericht nennt in der Zeile „Regeln“, was gegolten hat.
## S-2: Sehen im Stand

Der Sucher aus S-1 (llmdet base, 14 Suchwörter, Schwelle 0,34) steckt jetzt
im Knoten `semantic_perception` (Backend `grounding`). Für S-2 läuft er als
zweite Instanz mit eigener Parameterdatei, eigenem Dienst
`/ki_sehen/get_object_pose` und Ort in `base_link`; der Dienst `amadeus-ki`
bleibt, wie er ist. Den ganzen Ablauf richtet der lokale Agent nach
[AUFTRAG_S2.md](AUFTRAG_S2.md) ein. Die Werkzeuge einzeln:

```bash
# Neigung messen: Amadeus steht, davor ein Streifen Boden frei (1 m breit, 1,5 bis 3 m), auf dem Jetson nur die Kamera
python3 ki_sehen/werkzeuge/neigung_messen.py            # Zahlen nach ~/amadeus_bilder/s2_neigung.json
python3 ki_sehen/werkzeuge/neigung_messen.py --zeigen   # noch einmal zeigen, ohne ROS

# Ort prüfen: Kamera mit cam_pitch:=<gemessen> cam_roll:=<gemessen>, Sucher-Instanz ki_sehen_sucher (Maßstab der Tiefe steht in ihrer Parameterdatei)
python3 ki_sehen/werkzeuge/ort_pruefen.py --adresse 0.0.0.0
python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht     # Bericht B3, ohne ROS
python3 ki_sehen/werkzeuge/ort_pruefen.py --einmal 2.96 # eine Tasse gegen das Maßband, ohne Seite
```

Die Kamera muss die Tiefe für die Farbkamera rechnen
(`stereo.i_board_socket_id: 0`). In den Profilen der Fahrsoftware steht noch 2;
diese Linie startet sie darum mit `kamera/oak_sehen.yaml`. Andernfalls
bricht `neigung_messen.py` ab, und der Sucher meldet keinen Ort.

Für `ort_pruefen.py` muss Amadeus nicht genau ausgerichtet sein. Je
Standplatz zählt ein Maß auf dem Boden (Mitte der Gehäusefront bis senkrecht
unter die mittlere Marke an der Tischkante) und drei Tassen auf Marken im
Abstand von 30 cm; wie schräg Amadeus steht, schätzt das Werkzeug aus den
Tassen. Je Tasse zählen nur Erkennungen, die nach dem Tippen auf „Messen“
entstanden sind: Der Knoten antwortet sonst aus seinem Gedächtnis, also
womöglich mit dem Ort von vorhin. Die Gehäusefront liegt 0,27 m vor
`base_link` (URDF); abweichend mit `--front-x`. Andere Standplätze mit
`--plaetze`, anderer Abstand der Marken mit `--abstand-marken`.

## Funde auf der Karte (S-3b)

Gebaut, am Roboter noch nicht gelaufen. Auf dem Jetson laufen Fahrsoftware und Kamera, der
Sucher startet mit **zwei** Parameterdateien:

```bash
$(ros2 pkg prefix semantic_perception)/lib/semantic_perception/semantic_perception --ros-args -r __node:=ki_sehen_sucher \
  --params-file src/semantic_perception/config/semantic_perception_s2_params.yaml \
  --params-file src/semantic_perception/config/semantic_perception_karte_params.yaml
```

```bash
python3 ki_sehen/werkzeuge/funde.py                          # was im Fundbuch steht, ohne ROS
python3 ki_sehen/werkzeuge/funde.py --suche Tasse            # jetzt nachsehen
python3 ki_sehen/werkzeuge/funde.py --suche Tasse --frist 1800   # während Amadeus durch die Räume fährt
python3 ki_sehen/werkzeuge/funde.py --suche Tasse --platz 1  # Ort von diesem Standplatz merken, dann vom nächsten
python3 ki_sehen/werkzeuge/funde.py --vergleich              # liegt sie von überall aus gleich?
```

Findet er nichts, steht der Grund dabei, etwa „Standort nicht sicher“ oder „Amadeus bewegt
sich“. Die Regeln stehen in [KONZEPT.md](KONZEPT.md), Abschnitt 17. Zu jedem Fund liegt ein
kleiner Bildausschnitt auf dem KI-Rechner, die Liste nennt die Datei. Ansehen darf ihn nur ein
Mensch, kein Agent.

## Suchen, während Amadeus fährt (S-3)

Den Ablauf regeln zwei Aufträge, `AUFTRAG_S3.md` und `AUFTRAG_S3_JETSON.md`. Das Kernstück ist
die Mitschrift, auf beiden Rechnern dieselbe:

```bash
python3 ki_sehen/werkzeuge/suche_mitlesen.py mitlesen --datei halte.txt --fragen Tasse   # KI-Rechner, hält den Sucher wach
python3 suche_mitlesen.py mitlesen --datei halte.txt                                      # Jetson, liest nur
```

```text
14:02:44 FAHRT ZU ENDE: Küche, angekommen nach 203 s
14:02:47 steht seit 3 s in Küche, bisher 3 Bilder
14:02:47 gefunden: Tasse, Raum Küche, 0,8 m hoch (Nr. 1), nach 3 s
14:02:56 GENUG GESEHEN am Ziel: Küche, 12 s, 12 Bilder, Tasse Nr. 1 12-mal, 7 cm neben dem ersten Halt
14:05:31 ZU WENIG GESEHEN unterwegs: Flur, 90 s, 2 Bilder, keine Tasse
```

„Keine Tasse“ gilt erst nach zehn ausgewerteten Bildern. Ohne diese Zahl sähe ein zu langsames
WLAN genauso aus wie ein leerer Tisch.

**Bilder auf Abruf.** Der Kameratreiber schickt 5 Farb- und 2 Tiefenbilder je Sekunde, gut 4 Mbit/s,
ob sie durchpassen oder nicht. Mit beiden Parameterdateien holt sich der Sucher die Bilder
stattdessen einzeln: Er fragt auf `/ki_sehen/bilder/anfordern`, `bilder_auf_abruf.py` auf dem Jetson
antwortet mit einem frischen Bildpaar, und erst dann fragt er wieder. Nachgestellt bei 1 Mbit/s: 20
statt 5 Bildpaare in 40 Sekunden. Die Probe im Stand (S-2, nur die erste Parameterdatei) hört weiter
direkt der Kamera zu.

**Die Zustandszeile der Fahrsoftware** meldet mit Antrieb jeden Knoten, den sie nicht kennt, als
Grund für „NICHT BEREIT“, also auch Kamera und Sucher. `suche_mitlesen.py zustand` nimmt genau
deren Namen heraus; jeder andere Grund bleibt stehen. Wer Fahrbefehle oder Ziele sendet, prüft
die Fahrsoftware weiter selbst.

## Probe ohne Roboter

Vor jeder Änderung an S-2 oder am Auftrag lohnt sich ein Durchlauf ohne
Roboter: echter Knoten, echte Werkzeuge, nur Kamera und Modell sind
nachgestellt. Nie im Netz des Roboters starten: Die Probe benutzt
dieselben Namen wie die echte Kamera. Darum eine eigene `ROS_DOMAIN_ID` und
CycloneDDS nur auf `lo`.

```bash
colcon build --packages-select robot_interfaces semantic_perception --cmake-args -DPython_EXECUTABLE=$(which python3)
source install/setup.bash; export ROS_DOMAIN_ID=77
echo '{"szene": "tisch", "abstand": 1.52, "marke": 0, "neigung_grad": 20.6}' > /tmp/szene.json
python3 ki_sehen/probe/kamera.py /tmp/szene.json &
# angenommene Neigung (wie cam_pitch) in rad:
ros2 run tf2_ros static_transform_publisher --x 0.15 --z 1.25 --pitch 0.3595 --frame-id base_link --child-frame-id oak &
ros2 run tf2_ros static_transform_publisher --roll -1.5707963 --yaw -1.5707963 --frame-id oak --child-frame-id oak_rgb_camera_optical_frame &
python3 ki_sehen/probe/sucher.py --ros-args -r __node:=ki_sehen_sucher --params-file src/semantic_perception/config/semantic_perception_s2_params.yaml &
python3 ki_sehen/werkzeuge/ort_pruefen.py --ablage /tmp/s2_probe.json
```

Für die Neigung `"szene": "zimmer"` (mit Möbeln) nehmen, dazu gern
`"roll_grad": 2`. `"tiefe_aus": "rechts"` stellt den Fehler vom 27.12.2026 nach:
`neigung_messen.py` muss dann abbrechen. Die nachgestellte Kamera misst sonst
richtig, der Sucher rechnet aber mit dem Maßstab von Amadeus: der Szene
`"massstab": 1.036` geben oder den Sucher mit `-p depth_scale:=0.001` starten.

Für die Funde auf der Karte ersetzt `probe/welt.py` die Fahrsoftware: Es liest dieselbe
Szene und sendet Standort, Räume und TF. Die beiden `static_transform_publisher` entfallen
dann, und der Sucher bekommt beide Parameterdateien (oben):

```bash
echo '{"szene": "tisch", "abstand": 1.8, "marke": 0, "schraeg_grad": -7, "richtung_grad": 25, "neigung_grad": 18, "roll_grad": 2.09, "massstab": 1.036}' > /tmp/szene.json
python3 ki_sehen/probe/kamera.py /tmp/szene.json & python3 ki_sehen/probe/welt.py /tmp/szene.json &
python3 ki_sehen/werkzeuge/funde.py --suche Tasse --ordner /tmp/funde    # Sucher mit -p find_log_directory:=/tmp/funde
```

Was neben der Fahrsoftware laufen soll, auch mit deren Bedingungen proben: der kleine
Empfangspuffer des Jetson (`sudo sysctl -w net.core.rmem_max=212992`, danach den alten
Wert zurückstellen) und Last durch viele weitere ROS-Teilnehmer. Ohne beides blieb der
Ausfall aus S-3a in jeder Probe unsichtbar.

Dazu gehört ein **langsames WLAN**. Zwei Netzräume (`ip netns`) sind die zwei Rechner, ein
`veth`-Paar ist die Leitung, `tc qdisc … tbf rate 5.5mbit` bremst sie, und eine Regel in
`nft` (`numgen random mod 1000 < 5 drop`) verliert Pakete. Beim Nachstellen zuerst die Leitung ohne
Kamera messen: Mit festen Gegenstellen und `MaxAutoParticipantIndex` 120 suchten sich 34
Teilnehmer mit 1,4 Mbit/s je Richtung, am echten Jetson sind es 0,1. Die nachgestellte Kamera muss
dann wie der Treiber je Strom in einem Faden senden, mit bis zu 28 wartenden Bildern.
`test_zuhoeren.py` spielt dasselbe ohne ROS in Sekunden durch.

## Sicherheit und Daten

- Fotos, Beschriftung und Ergebnisse liegen außerhalb des Repositorys. Die
  Werkzeuge lehnen einen Ordner im Repository ab (AGENTS.md, Regel 5).
- Gewichte der Modelle liegen in `~/.cache/amadeus_ki_sehen/gewichte` und
  im Zwischenspeicher von Hugging Face, nicht im Repository.
- Die Beschriftungsseite ist ohne Angabe nur auf dem eigenen Rechner
  erreichbar und verlangt den Schlüssel aus dem Terminal.
- Kein Werkzeug sendet an den Roboter. `aufnehmen.py` und
  `neigung_messen.py` hören nur zu; `ort_pruefen.py` fragt nur den Sucher
  auf dem KI-Rechner.
- `neigung_messen.py` und `ort_pruefen.py` legen nur Zahlen ab, keine
  Bilder, und lehnen eine Ablage im Repository ab.

## Tests

```bash
python3 -m unittest discover -s ki_sehen/tests
```

## Rückfall

Den Ordner nicht benutzen oder den Commit zurücknehmen. Fotos und
Ergebnisse unter `~/amadeus_bilder` von Hand löschen. Am Roboter ist
nichts zurückzunehmen: Die Neigung geht in S-2 nur als Startargument in die
Kamera; ohne `cam_pitch:=…` gilt wieder der Wert aus `oak.launch.py`. Die
zweite Instanz des Knotens beenden genügt; `amadeus-ki` war nie berührt.

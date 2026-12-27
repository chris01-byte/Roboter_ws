# Auftrag S-2n: Nachmessen – sitzt die Kamera fest, und stimmt der Maßstab?

> **Zurückgezogen am 27.12.2026, nicht ausführen.** Christopher wertet S-2 mit der
> umgerechneten Entfernung als bestanden. Der Maßstab wird in S-3a an einer Tasse
> nachgemessen.

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 27.12.2026 nach
dem Bericht zum zweiten Anlauf von S-2 ([STATUS.md](STATUS.md)).

**Freigabe:** dieselbe wie für S-2 ([AUFTRAG_S2.md](AUFTRAG_S2.md), 24.12.2026):
auf dem Jetson nur die Kamera mit ihrer Bildweitergabe. Kein Antrieb, keine Fahrt.
Alle acht Regeln von dort gelten hier genauso, auch „nie gleichzeitig mit K-7“.

**Warum noch einmal?** Zwei Dinge sind nach S-2 offen:

1. Die Kamera misst 3,6 % zu weit. Das sagt ihre eigene Höhe (1,388 m statt
   1,34 m), und es erklärt die Entfernungen: Mit dem Maßstab 0,965 lägen alle 12
   Tassen in der Grenze. Das ist gerechnet und soll einmal gemessen werden.
2. Aus dem Farbbild folgt eine Neigung von rund 17°, der Boden sagte vorher 18°.
   Entweder hat sich dazwischen etwas verstellt, oder Farb- und Tiefenbild sind
   in der Höhe gegeneinander verschoben. Drei Messungen am Boden klären das.

Für Christopher sind das etwa 5 Minuten, mit den Tassen etwa 15.

## Schritt 1: Stand holen

```bash
cd ~/roboter_ws && git fetch origin claude/oak-gegenstaende:refs/remotes/origin/claude/oak-gegenstaende
git -C ~/roboter_ws_sehen status --short
git -C ~/roboter_ws_sehen checkout --detach origin/claude/oak-gegenstaende
```

Auschecken nur, wenn `status --short` leer ist. Gebaut werden muss nichts, der
Knoten ist derselbe wie in S-2. Umgebung, `install/setup.bash` und Netzwerk wie in
S-2, Schritt 1.

## Schritt 2: Kamera

Läuft sie noch mit dem Profil aus S-2, benutze sie. Sonst auf dem Jetson starten,
wie in S-2, Schritt 2 (vorher `ros2 node list`: kein Fahrstart):

```bash
nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
  params_file:=$HOME/amadeus_kamera_s2/oak_params_s2.yaml cam_pitch:=0.3142 cam_roll:=0.0365 \
  > ~/amadeus_kamera_s2/oak.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s2/oak.pid
```

Danach dieselbe Prüfung wie dort (Punkt 6): `oak_rgb_camera_optical_frame`,
`ready` wahr, 640 × 360.

## Schritt 3: Boden dreimal messen

Im Ordner `~/roboter_ws_sehen`. Vor Amadeus muss jedes Mal ein Streifen Boden frei
sein, etwa 1 m breit und von 1,5 bis 3 m vor seiner Front; ein Tisch dahinter stört
nicht.

1. Genau so, wie er gerade steht:

   ```bash
   python3 ki_sehen/werkzeuge/neigung_messen.py --ablage ~/amadeus_bilder/s2n_neigung_1.json
   ```

2. Christopher bitten: „Prüf bitte vorsichtig, ob die Kamera fest in der Halterung
   sitzt, und zieh sie an, falls sie nachgibt. Zieh Amadeus dann einen Meter zurück
   und schieb ihn vorwärts wieder an seinen Platz.“ Frag, ob etwas locker war.

   ```bash
   python3 ki_sehen/werkzeuge/neigung_messen.py --ablage ~/amadeus_bilder/s2n_neigung_2.json
   ```

3. Christopher bitten: „Schieb ihn jetzt einen Meter vor und zieh ihn rückwärts
   wieder an seinen Platz.“ So zeigt sich, ob er je nach Richtung anders auf seinen
   Rädern steht.

   ```bash
   python3 ki_sehen/werkzeuge/neigung_messen.py --ablage ~/amadeus_bilder/s2n_neigung_3.json
   ```

Meldet das Werkzeug „Kein Boden erkannt“, gilt S-2, Schritt 3. Die drei Werte nur
berichten, nicht selbst deuten. Für Schritt 4 zählen die Angaben der dritten Messung.

## Schritt 4: Sechs Tassen, nur wenn der Tisch mit den Marken noch steht

Ist er abgebaut, weiter mit Schritt 5.

1. Kamera beenden (`kill -INT`, warten) und mit `cam_pitch:=… cam_roll:=…` aus der
   dritten Messung neu starten, Prüfung wie in Schritt 2.
2. Sucher starten wie in S-2, Schritt 4, aber mit dem Maßstab aus der dritten
   Messung. In die letzte Angabe vor `>` gehört die Zahl aus der Zeile „Sucher für
   S-2 so starten“:

   ```bash
   nohup env --default-signal=INT "$(ros2 pkg prefix semantic_perception)/lib/semantic_perception/semantic_perception" \
     --ros-args -r __node:=ki_sehen_sucher \
     --params-file ~/roboter_ws_sehen/src/semantic_perception/config/semantic_perception_s2_params.yaml \
     -p depth_scale:=0.000965 \
     > ~/amadeus_bilder/s2n_sucher.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s2_sucher.pid
   ```

   Nach etwa 30 Sekunden prüfen; die zweite Zeile muss deine Zahl nennen:

   ```bash
   grep -E "bereit|Grounding-Modell|nicht ladbar" ~/amadeus_bilder/s2n_sucher.log
   ros2 param get /ki_sehen_sucher depth_scale
   ```

3. Seite starten, mit nur zwei Standplätzen und eigener Ablage:

   ```bash
   nohup env --default-signal=INT python3 ki_sehen/werkzeuge/ort_pruefen.py --adresse 0.0.0.0 \
     --plaetze "1.5 3" --ablage ~/amadeus_bilder/s2n_ort.json \
     > ~/amadeus_bilder/s2n_ort.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s2_ort.pid
   sleep 3; cat ~/amadeus_bilder/s2n_ort.log
   ```

   Link fertig machen wie in S-2 und Christopher geben. Er macht dasselbe wie
   vorher, nur an zwei Plätzen: etwa 1,5 m und etwa 3 m, je drei Tassen.
4. Christopher fragen: „Wie hoch ist die Tasse, in Zentimetern?“

## Schritt 5: Beenden und Bericht

1. Berichte holen:

   ```bash
   cd ~/roboter_ws_sehen
   for i in 1 2 3; do python3 ki_sehen/werkzeuge/neigung_messen.py --zeigen --ablage ~/amadeus_bilder/s2n_neigung_$i.json; echo; done
   [ -f ~/amadeus_bilder/s2n_ort.json ] && python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht --ablage ~/amadeus_bilder/s2n_ort.json
   ```

2. Seite, Sucher und Kamera mit `kill -INT` beenden, soweit sie laufen, und nach 10
   Sekunden mit `ps -p` prüfen.
3. Christopher den Bericht als Text geben: die Ausgaben unverändert, dazu den Inhalt
   der JSON-Dateien aus diesem Auftrag, die Höhe der Tasse, ob an der Halterung etwas
   locker war, und was sonst auffiel.

Danach ist Schluss. Nichts verstellen, nichts eintragen, nichts wiederholen, was
hier nicht steht.

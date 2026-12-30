# Auftrag S-3a: Hat der Jetson Platz für die Kamera?

> **Ausgeführt am 27.12.2026.** Nicht noch einmal ausführen. S-3a ist mit
> [Teil 3](AUFTRAG_S3A3.md) seit dem 31.12.2026 abgeschlossen. Zwei Angaben hier stimmten nicht: Die Kamera startet aus dem
> Release `we1-10e1858074e7-r1`, nicht aus `~/roboter_ws`, und über SSH müssen
> `ROS_DOMAIN_ID`, `RMW_IMPLEMENTATION` und `CYCLONEDDS_URI` gesetzt werden.

Kamera und Fahrsoftware laufen einmal zusammen, **ohne Antrieb**. Für den lokalen
KI-Agenten auf dem KI-Rechner, der den Jetson erreicht wie in S-2.

**Freigabe:** Auf die Frage „Darf nach K-7 die Fahrsoftware einmal zusammen mit der
Kamera laufen, ohne Antrieb?“ hat Christopher am 27.12.2026 geantwortet: „ich will erst
s-3a und später k-7“. Freigegeben ist damit genau das: ein Start der Fahrsoftware ohne
Antrieb, zusammen mit der Kamera, **vor K-7** und mit dem Stand, der am Roboter liegt
(K-6x). Dass dieser Stand eingefroren ist (`AGENTS.md`), bleibt gewahrt: Es wird nichts
gebaut und nichts geändert. Keine Fahrt.

## Warum

Beim Fahren ist der Jetson schon stark ausgelastet, und die Fahrsoftware hält an, wenn
eine Radmessung mehr als 0,18 s ausbleibt. Bevor Amadeus mit der Kamera sucht, muss
klar sein, ob die Kamera das verschlimmert:

1. Darf sie beim Fahren anbleiben, wenn sie nichts sendet? (Phase C gegen B)
2. Darf sie senden, während er steht und sucht? (Phase D gegen A)

Nebenbei wird eine Tasse mit dem Maßstab aus S-2 nachgemessen.

| Phase | Fahrsoftware | Kamera |
|---|---|---|
| A | steht, ohne Auftrag | aus |
| B | Raumaufträge ohne Antrieb: rechnet wie in der Fahrt | aus |
| C | Raumaufträge ohne Antrieb | an, sendet nicht |
| D | steht, ohne Auftrag | sendet, der Sucher sucht |

## Regeln

1. **Ohne Antrieb.** An der Fahrsoftware nur das Skript `s3a_fahrsoftware.sh`
   benutzen. Es kennt keinen Antrieb und schickt Raumaufträge nur, wenn nachweislich
   keiner läuft. Kein `start_raumfahrt.sh` von Hand, kein `--antrieb`.
2. **Amadeus wird nicht bewegt,** solange die Fahrsoftware läuft.
3. Es gelten die Regeln 2 bis 8 aus [AUFTRAG_S2.md](AUFTRAG_S2.md): keine Bilder
   ansehen, nichts ins Repository, nichts am Roboter ändern, nichts installieren, nur
   eigene Prozesse beenden. Neu am Jetson ist nur der Ordner `~/amadeus_kamera_s3/`.
4. Kein anderer Auftrag am Roboter, auch nicht K-7. K-7 kommt danach.
5. Läuft etwas anders als erwartet: nicht reparieren. Schritt 6, berichten.
6. **Zwei getrennte Shells auf dem Jetson:** eine frische für das Skript, eine mit der
   Umgebung aus S-2 (`~/roboter_ws`) für Kamera und Bildweitergabe. Das Skript lehnt
   ab, wenn die falsche geladen ist.

## Schritt 1: Vorbereiten

1. KI-Rechner: Arbeitskopie auf den neuen Stand bringen und Umgebung laden wie in S-2,
   Schritt 1 (Punkte 1, 2 und 6). Neu bauen ist nicht nötig, der Knoten ist derselbe.
   Dann prüfen:

   ```bash
   cd ~/roboter_ws_sehen && for t in test_last test_s3a test_ort; do python3 -m unittest discover -s ki_sehen/tests -p "$t.py" 2>&1 | tail -n 1; done
   ```

   Erwartet: dreimal `OK`.
2. Zwei Dateien zum Jetson kopieren (`<jetson>` wie in S-2):

   ```bash
   ssh <jetson> 'mkdir -p ~/amadeus_kamera_s3'
   scp ~/roboter_ws_sehen/ki_sehen/werkzeuge/{last_messen.py,s3a_fahrsoftware.sh} <jetson>:amadeus_kamera_s3/
   ```

3. Jetson, frische Shell:

   ```bash
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh vorher
   ```

   Erwartet als letzte Zeile: „Stand K-6x, nichts läuft, alle Dateien da.“ Bei
   „ABGELEHNT“ anhalten und die Zeile berichten.

## Schritt 2: Aufstellen

Christopher bitten:

> „Stell Amadeus bitte etwa 3 m vor den Tisch, Front zur Tischmitte, rundum möglichst
> 1 m frei. Der Not-Halt am Roboter bleibt gelöst, sonst schweigen die Radsensoren.
> Fahren kann er heute trotzdem nicht. Stell eine Tasse mitten an die Tischkante, keine
> zweite ins Bild. Miss auf dem Boden von der Mitte seiner Front bis senkrecht unter die
> Kante und schreib mir die Zahl. Öffne die App, Reiter ‚Karte‘, und lass sie offen; du
> musst nichts antippen. Danach bitte nicht mehr anfassen, bis ich ‚fertig‘ schreibe.“

## Schritt 3: Fahrsoftware ohne Kamera (Phasen A und B)

Jetson, frische Shell:

```bash
bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh start wohnung/20261207T140133130753Z-2a35c5c2672e
```

Das dauert 1,5 bis 4 Minuten. Erwartet: „VOR DEM START: frei“ und am Ende „BEREIT (ohne
Antrieb)“. Die Zeile „Raumfahrt möglich nach“ nennt die Räume; nimm für `<RAUM>` unten
einen, in dem Amadeus **nicht** steht, und in B und C denselben.

```bash
bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh messen A "steht, ohne Kamera"
bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh rechnen B "Raumaufträge, ohne Kamera" "<RAUM>"
```

`rechnen` schickt 90 Sekunden lang Raumaufträge. Ohne Antrieb endet jeder nach etwa 10
bis 40 Sekunden mit „Amadeus soll fahren, kommt aber nicht vom Fleck“; das ist richtig
so.

**Wird er nicht BEREIT:** `… ende`, Christopher bitten, ihn im selben Raum an eine freiere
Stelle vor dem Tisch zu schieben, neu messen lassen, noch einmal `… start`. Klappt es
wieder nicht: B und C auslassen, A und D trotzdem messen.

## Schritt 4: Kamera an, aber still (Phase C)

Jetson, Shell mit der Umgebung aus S-2:

```bash
nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
  semantic_relay:=false external_rectifier:=false \
  params_file:=$HOME/amadeus_kamera_s2/oak_params_s2.yaml cam_pitch:=0.3142 cam_roll:=0.0365 \
  > ~/amadeus_kamera_s3/oak.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s3/oak.pid
```

Nach 25 Sekunden, frische Shell:

```bash
bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh rechnen C "Raumaufträge, Kamera still" "<RAUM>"
```

## Schritt 5: Im Stand suchen (Phase D)

1. Bildweitergabe, Jetson, Shell mit der Umgebung aus S-2:

   ```bash
   P=$(ros2 pkg prefix semantic_perception)
   nohup env --default-signal=INT "$P/lib/semantic_perception/semantic_stream_relay" --ros-args \
     --params-file "$P/share/semantic_perception/config/semantic_stream_relay_params.yaml" \
     > ~/amadeus_kamera_s3/relay.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s3/relay.pid
   ```

2. Sucher auf dem KI-Rechner starten und prüfen wie in S-2, Schritt 4. Der Maßstab der
   Tiefe steht jetzt in der Parameterdatei; `ros2 param get /ki_sehen_sucher
   depth_scale` muss 0.000965 nennen.
3. Jetson, frische Shell:

   ```bash
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh messen D "steht, Kamera und Sucher"
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh zustand d
   ```

   Erwartet: wieder „BEREIT (ohne Antrieb)“.
4. Die Tasse, KI-Rechner, mit Christophers Maß in Metern statt 2.96:

   ```bash
   cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/ort_pruefen.py --einmal 2.96
   ```

## Schritt 6: Beenden und Bericht

1. Sucher (KI-Rechner), dann auf dem Jetson Bildweitergabe und Kamera mit `kill -INT` auf
   die gemerkten Nummern beenden, 10 Sekunden warten, mit `ps -p` prüfen.
2. Jetson, frische Shell:

   ```bash
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh ende
   bash ~/amadeus_kamera_s3/s3a_fahrsoftware.sh bericht
   ```

   Erwartet: „Nichts läuft.“ Läuft nach 90 Sekunden noch etwas: kein weiteres Signal,
   Christopher bitten, den Not-Halt am Roboter zu drücken, und berichten.
3. Christopher „fertig“ schreiben und ihm den Bericht als Text geben: die Ausgabe von
   `bericht` unverändert, die Zeile zur Tasse, welcher Raum genommen wurde, ob die App
   offen war, und was auffiel. Keine Koordinaten, keine Kartenbilder.

## Wann es bestanden ist

Vorab festgelegt:

- **Kamera darf beim Fahren anbleiben,** wenn in C alle Fristen eingehalten sind, die auch
  in B eingehalten waren, und C höchstens einen halben Kern mehr braucht als B.
- **Suchen im Stand geht,** wenn in D alle Fristen eingehalten sind, der Zustand „BEREIT
  (ohne Antrieb)“ bleibt und der Jetson unter 85 °C bleibt.
- **Der Maßstab stimmt,** wenn die Tasse „passt“.

Ist das erste nicht erfüllt, geht die Kamera erst an, wenn Amadeus steht. Das verhindert
die Suche nicht, kostet aber je Halt etwa eine halbe Minute. Ob sie wirklich mitlaufen
darf, zeigt endgültig erst eine Fahrt.

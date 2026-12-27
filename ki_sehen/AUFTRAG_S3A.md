# Auftrag S-3a: Hat der Jetson Platz für die Kamera?

Kamera und Fahrsoftware laufen einmal zusammen, **ohne Antrieb**. Für den lokalen
KI-Agenten auf dem KI-Rechner, der den Jetson erreicht wie in S-2. Entworfen am
27.12.2026.

**Freigabe: noch offen.** Dieser Auftrag gilt erst, wenn hier Christophers Freigabe
mit Datum steht **und** K-7 am Roboter abgeschlossen ist. Vorher nichts davon
ausführen. Nach K-7 gleicht die OAK-Session die Angaben zur Fahrsoftware (Schritte
3 und 7) noch einmal mit dem Bericht ab.

## Warum

Beim Fahren ist der Jetson schon stark ausgelastet, und das Fahrtor hält an, wenn
eine Radmessung mehr als 0,18 s ausbleibt. Bevor Amadeus mit der Kamera sucht, muss
klar sein, ob die Kamera das verschlimmert. Zwei Fragen:

1. Darf sie beim Fahren anbleiben, wenn sie nichts sendet? (Phase C gegen B)
2. Darf sie senden, während er steht und sucht? (Phase D gegen A)

Dazu wird eine Tasse mit dem Maßstab aus S-2 nachgemessen.

| Phase | Fahrsoftware | Kamera |
|---|---|---|
| A | steht, ohne Auftrag | aus |
| B | Raumauftrag ohne Antrieb: rechnet wie in der Fahrt | aus |
| C | Raumauftrag ohne Antrieb | an, sendet nicht |
| D | steht, ohne Auftrag | sendet, der Sucher sucht |

## Regeln

1. **Ohne Antrieb.** `start_raumfahrt.sh` nie mit `--antrieb`. Kein Programm
   schickt den Motoren Fahrbefehle; ein Raumauftrag lässt nur rechnen. Meldet das
   Startskript etwas vom Antrieb: beenden, berichten.
2. Amadeus wird nach dem Start nicht mehr bewegt, bis alles beendet ist.
3. Es gelten die Regeln 2 bis 8 aus [AUFTRAG_S2.md](AUFTRAG_S2.md): keine Bilder
   ansehen, nichts ins Repository, nichts am Roboter ändern, nichts installieren,
   nur eigene Prozesse beenden. Neu am Jetson ist nur der Ordner
   `~/amadeus_kamera_s3/`.
4. Es läuft kein anderer Auftrag am Roboter, auch kein App-Betrieb mit Kartierung.
5. Meldet die Zustandsprüfung etwas anderes als unten erwartet: nicht reparieren,
   Schritt 7, berichten.

## Schritt 1: Vorbereiten

Auf dem KI-Rechner Arbeitskopie, Umgebung, Bau und Tests wie in S-2, Schritt 1. Dann
das Messwerkzeug zum Jetson kopieren (`<jetson>` wie in S-2):

```bash
ssh <jetson> 'mkdir -p ~/amadeus_kamera_s3'
scp ~/roboter_ws_sehen/ki_sehen/werkzeuge/last_messen.py <jetson>:amadeus_kamera_s3/
```

Auf dem Jetson nachsehen, dass nichts läuft und der Stand von K-7 da ist:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls ~/amadeus_kamera_s2/oak_params_s2.yaml ~/amadeus_kamera_s3/last_messen.py
```

Erwartet: „Keine Amadeus-Knoten aktiv.“, exit=0, beide Dateien da.

## Schritt 2: Aufstellen

Christopher bitten:

> „Stell Amadeus bitte etwa 3 m vor den Tisch, Front zur Tischmitte, rundum möglichst
> frei, in einen Raum, den er aus der Karte kennt. Der Not-Halt am Roboter bleibt
> gelöst, sonst schweigen die Radsensoren; fahren kann er heute trotzdem nicht. Stell
> eine Tasse mitten an die Tischkante, keine zweite ins Bild. Miss auf dem Boden von
> der Mitte seiner Front bis senkrecht unter die Kante und schreib mir die Zahl.
> Danach bitte nicht mehr anfassen, bis ich ‚fertig‘ schreibe. Öffne die App, Reiter
> ‚Karte‘, und tippe erst, wenn ich es sage.“

## Schritt 3: Fahrsoftware ohne Antrieb, Phase A

Auf dem Jetson, in einem Block:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D=~/amadeus_kamera_s3
E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start $E | tail -n 2 | cut -c1-300
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still $E \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; sleep 75
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb $E > "$D/zustand_a.txt" 2>&1; tail -n 1 "$D/zustand_a.txt" | cut -c1-300
```

Erwartet: „VOR DEM START: frei“ und „BEREIT (ohne Antrieb)“. Ist er nicht bereit, die
letzte Zeile bis zu viermal im Abstand von 30 s wiederholen. Dann messen:

```bash
source ~/roboter_worktrees/k7.env; M="python3 $HOME/amadeus_kamera_s3/last_messen.py"
F="--frist /fusion/hwt601/wheel_odom_raw=0.18 --frist /scan_normiert=0.75 --frist /odom=0.5"
$M --phase A --name "steht, ohne Kamera" --sekunden 90 $F
```

Die Fristen sind die der Fahrsoftware selbst: Ab dort hält sie an.

## Schritt 4: Phase B, Raumauftrag ohne Kamera

Christopher bitten: „Tippe jetzt in der App einen anderen Raum an. Amadeus bewegt sich
nicht.“ Sobald er es getan hat:

```bash
source ~/roboter_worktrees/k7.env; M="python3 $HOME/amadeus_kamera_s3/last_messen.py"
F="--frist /fusion/hwt601/wheel_odom_raw=0.18 --frist /scan_normiert=0.75 --frist /odom=0.5"
$M --phase B --name "Raumauftrag, ohne Kamera" --sekunden 90 $F
```

Danach: „Bitte ‚Fahrt abbrechen‘ tippen.“ Endete die Fahrt schon vorher von selbst, ist
das in Ordnung; die ungefähre Dauer notieren.

## Schritt 5: Phase C, Raumauftrag mit stiller Kamera

Auf dem Jetson in der Umgebung aus S-2 (`~/roboter_ws`, nicht `k7.env`):

```bash
nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
  semantic_relay:=false external_rectifier:=false \
  params_file:=$HOME/amadeus_kamera_s2/oak_params_s2.yaml cam_pitch:=0.3142 cam_roll:=0.0365 \
  > ~/amadeus_kamera_s3/oak.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s3/oak.pid
```

Nach 25 Sekunden bittet der Agent noch einmal um denselben Raum und misst:

```bash
source ~/roboter_worktrees/k7.env; M="python3 $HOME/amadeus_kamera_s3/last_messen.py"
F="--frist /fusion/hwt601/wheel_odom_raw=0.18 --frist /scan_normiert=0.75 --frist /odom=0.5"
$M --phase C --name "Raumauftrag, Kamera still" --sekunden 90 $F
```

Danach wieder: „Bitte ‚Fahrt abbrechen‘ tippen.“

## Schritt 6: Phase D, im Stand suchen

1. Bildweitergabe auf dem Jetson, wieder in der Umgebung aus S-2:

   ```bash
   P=$(ros2 pkg prefix semantic_perception)
   nohup env --default-signal=INT "$P/lib/semantic_perception/semantic_stream_relay" --ros-args \
     --params-file "$P/share/semantic_perception/config/semantic_stream_relay_params.yaml" \
     > ~/amadeus_kamera_s3/relay.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s3/relay.pid
   ```

2. Sucher auf dem KI-Rechner wie in S-2, Schritt 4. Der Maßstab der Tiefe steht seit
   dem 27.12.2026 in der Parameterdatei; eine Angabe `-p depth_scale` ist nicht mehr
   nötig.
3. Läuft der Sucher, auf dem Jetson messen:

   ```bash
   source ~/roboter_worktrees/k7.env; M="python3 $HOME/amadeus_kamera_s3/last_messen.py"
   F="--frist /fusion/hwt601/wheel_odom_raw=0.18 --frist /scan_normiert=0.75 --frist /odom=0.5"
   $M --phase D --name "steht, Kamera und Sucher" --sekunden 90 $F
   ```

4. Zustand der Fahrsoftware (Jetson) und die Tasse (KI-Rechner, Christophers Maß in m):

   ```bash
   cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D=~/amadeus_kamera_s3
   E="--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung --freikommen --sensorheilung --weiterfahren"
   python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb $E > "$D/zustand_d.txt" 2>&1
   grep -E "^HINWEIS|BEREIT" "$D/zustand_d.txt" | cut -c1-300
   ```

   ```bash
   cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/ort_pruefen.py --einmal 2.96
   ```

   Erwartet: „BEREIT (ohne Antrieb)“. Der Hinweis auf unbekannte Knoten (Kamera,
   Weitergabe, Sucher) ist richtig so. Bei der Tasse „passt“.

## Schritt 7: Beenden und Bericht

1. Sucher (KI-Rechner), dann auf dem Jetson Weitergabe und Kamera mit `kill -INT` auf
   die gemerkten Nummern beenden, 10 Sekunden warten, mit `ps -p` prüfen. Danach die
   Fahrsoftware:

   ```bash
   cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k7.env; D=~/amadeus_kamera_s3
   P=$(cat "$D/raumfahrt.pid")
   if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
     kill -INT "$P"; echo "SIGINT an $P"; else echo "PID $P ist nicht der Start – kein Signal"; fi
   sleep 30; python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
   ```

   Erwartet: „Nichts läuft.“ Sonst alle 15 s noch einmal nachsehen, bis 90 s, ohne
   weiteres Signal.
2. Christopher „fertig“ schreiben.
3. Bericht als Text:

   ```bash
   python3 ~/amadeus_kamera_s3/last_messen.py --bericht
   echo "Sensorprüfung hielt an: $(grep -c 'Sensorpruefung haelt an' ~/amadeus_kamera_s3/raumfahrt.log)-mal"
   grep "^Nebenprogramme" ~/amadeus_kamera_s3/start.txt | cut -c1-300
   ```

   Dazu: die Zeile zur Tasse, die letzten Zeilen von `zustand_a.txt` und
   `zustand_d.txt`, wie lange die Raumaufträge in B und C liefen, was auffiel. Keine
   Koordinaten, keine Kartenbilder.

## Wann es bestanden ist

Vorab festgelegt:

- **Kamera darf beim Fahren anbleiben,** wenn in C alle Fristen eingehalten sind, die
  auch in B eingehalten waren, und C höchstens einen halben Kern mehr braucht als B.
- **Suchen im Stand geht,** wenn in D alle Fristen eingehalten sind, der Zustand
  „BEREIT (ohne Antrieb)“ bleibt und der Jetson unter 85 °C bleibt.
- **Maßstab stimmt,** wenn die Tasse „passt“.

Ist das erste nicht erfüllt, geht die Kamera erst an, wenn Amadeus steht. Das ist kein
Hindernis für die Suche, kostet aber je Halt etwa eine halbe Minute. Ob sie wirklich
mitlaufen darf, zeigt endgültig erst eine Fahrt.

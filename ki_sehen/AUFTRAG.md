# Auftrag S-1: Fotos der Mastkamera aufnehmen, beschriften, vergleichen

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 20.12.2026.
Christopher bat am 20.12.2026 um einen Ablauf, bei dem er „immer nur klicken
und bestätigen“ muss, mit einem Sichtfenster der Kamera während der ganzen
Zeit. Hintergrund und Grenzen: [KONZEPT.md](KONZEPT.md), Abschnitt 9.
Bedienung der Werkzeuge: [README.md](README.md).

## Was erreicht werden soll

Etwa 180 Fotos der Mastkamera liegen beschriftet unter `~/amadeus_bilder/s1`,
und der Bericht von `vergleichen.py` steht im Chat. Christopher stellt nur
Tassen hin, schiebt Amadeus von Markierung zu Markierung und tippt auf seinem
Handy. Alles andere machst du.

## Regeln, die immer gelten

1. **Kein Antrieb, keine Fahrt, kein Arm.** Auf dem Jetson läuft nur die
   Kamera. Starte keinen Start der Raumfahrt, der Kartierung oder der
   Erkundung. Läuft einer, beende ihn nicht selbst: melde es Christopher und
   warte. Christopher schiebt Amadeus zwischen den Plätzen von Hand; dabei darf
   kein Fahrstart laufen (AGENTS.md: bei laufendem Start nicht von Hand
   versetzen).
2. **Du siehst keine Fotos an.** Öffne, lies oder zeige keine Bilddatei und
   nicht das Live-Bild: kein Bildbetrachter, kein Screenshot, kein
   Browser-Werkzeug auf den Seiten, kein `cat`, `base64` oder `xxd` auf Bildern,
   und lies `bildsatz.json` nicht. Du arbeitest nur mit Textausgaben der
   Werkzeuge (Zahlen, Dateinamen, Meldungen). Grund: Dein Modell läuft nicht im
   Haus, und Bilder der Wohnung verlassen das Haus nicht (MASTERPLAN 10.1,
   Punkt 6).
3. **Nichts ins Repository.** Nichts committen, nichts pushen, keine Fotos,
   Logs oder Ergebnisse im Repository ablegen. Alles liegt unter
   `~/amadeus_bilder/`.
4. **Nichts am Roboter ändern.** Keine Parameterdatei, kein `oak.launch.py`,
   keine Neigung per Software. Das Kameraprofil wird nur beim Start als
   Argument gewählt.
5. **Beende nur, was du selbst gestartet hast**, über die gemerkte
   Prozessnummer. Den Dienst `amadeus-ki` lässt du laufen.
6. **Nichts installieren**, außer Christopher sagt es. Einzige Ausnahme in
   Schritt 5: `pip install transformers` in der Umgebung, in der
   `ultralytics` schon liegt.
7. **Fragen nur, wenn nötig.** Christopher will klicken und bestätigen. Stell
   eine Frage nur, wenn du eine Entscheidung oder einen Handgriff von ihm
   brauchst, und dann als Ja-Nein-Frage oder mit einer kurzen Wahl.

## Schritt 1: Arbeitskopie und Umgebung auf dem KI-Rechner

1. Eigene Arbeitskopie, damit an `~/roboter_ws` nichts umgeschaltet wird:

   ```bash
   cd ~/roboter_ws && git fetch origin claude/ki-sehen-s1
   git worktree add ~/roboter_ws_sehen origin/claude/ki-sehen-s1
   ```

   Gibt es `~/roboter_ws_sehen` schon, dort `git status` prüfen und nur bei
   sauberem Stand `git checkout --detach origin/claude/ki-sehen-s1`.
2. ROS-Umgebung des KI-Rechners laden, so wie sie in
   `src/robot_bringup/README.md` beschrieben ist (Pixi/RoboStack Humble,
   `ROS_DOMAIN_ID=42`, CycloneDDS mit dem Profil). Prüfen:

   ```bash
   python3 -c "import rclpy, sensor_msgs; print('ROS ok')"
   ```

3. Tests der Werkzeuge, im Ordner `~/roboter_ws_sehen`:

   ```bash
   python3 -m unittest discover -s ki_sehen/tests
   ```

   Erwartet: `OK`. Sonst anhalten und berichten. Danach geht es mit
   Schritt 2 weiter, nicht mit Schritt 5: Ohne Fotos gibt es nichts zu
   vergleichen.

## Schritt 2: Kamera auf dem Jetson

1. Wie du den Jetson erreichst, steht in `docs/ROBOT_TRANSFER.md` und in
   deiner Einrichtung. Rate keine Adressen. Braucht `ssh` ein Passwort, öffne
   ein Terminal, in dem Christopher es selbst eintippt; schreib es nirgends
   hin. Kommst du gar nicht hin, gib Christopher die Befehle dieses Schritts
   zum Abtippen. Ein `scp` ist nicht nötig: Die Fotos kommen über ROS direkt
   auf den KI-Rechner (Schritt 3).
2. Auf dem Jetson nachsehen, ob ein Fahrstart läuft:

   ```bash
   ros2 node list
   ```

   Stehen dort Knoten von Nav2, des Fahrtors oder des Antriebs, ist ein
   Fahrstart aktiv: Regel 1.
3. Christopher fragen: „Steht die Mastkamera fest auf etwa 19° nach unten,
   und ist die Linse sauber?“ Weiter erst nach seinem Ja. Du prüfst das nicht
   selbst am Bild (Regel 2).
4. Kamera mit dem Profil für 640 × 360 starten, ohne Punktwolke. Die
   Prozessnummer merken:

   ```bash
   mkdir -p ~/amadeus_kamera_s1
   nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
     params_file:=$(ros2 pkg prefix robot_bringup)/share/robot_bringup/config/oak_params_slam.yaml \
     > ~/amadeus_kamera_s1/oak.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s1/oak.pid
   ```

5. Nach etwa 25 Sekunden prüfen:

   ```bash
   ros2 topic echo /oak/semantic/stream_status_json --once
   timeout -s INT 12 ros2 topic hz /oak/semantic/rgb/compressed
   ```

   Erwartet: `ready` wahr, Bildform 640 × 360, `codec_errors` 0, etwa 2
   Bilder je Sekunde. Zeigt der Status 320 × 180, hat das Profil nicht
   gegriffen: Kamera beenden (Prozessnummer), Befehl prüfen, einmal neu
   starten. Klappt es dann nicht: anhalten und berichten.

## Schritt 3: Aufnahmeseite starten

Auf dem KI-Rechner, in der ROS-Umgebung, im Ordner `~/roboter_ws_sehen`:

```bash
mkdir -p ~/amadeus_bilder
nohup python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --adresse 0.0.0.0 \
  > ~/amadeus_bilder/s1_aufnahme.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s1_aufnahme.pid
sleep 3; cat ~/amadeus_bilder/s1_aufnahme.log
```

1. Im Log steht eine Adresse mit `<Adresse dieses Rechners>`. Ersetze das
   durch die Adresse des KI-Rechners im WLAN (`hostname -I`, die erste
   Adresse aus dem Heimnetz).
2. Gib Christopher den fertigen Link. Ist `qrencode` schon installiert, zeig
   ihn zusätzlich als QR-Code fürs Handy:

   ```bash
   qrencode -t ansiutf8 "<fertiger Link>"
   ```

   Der Link enthält einen Schlüssel. Gib ihn nur Christopher, schreib ihn
   nirgends sonst hin.
3. Sag Christopher in fünf Zeilen, wie es geht:
   - Link auf dem Handy öffnen. Oben ist das Live-Bild mit gelbem Rahmen.
   - Amadeus auf die Markierung stellen, die die Seite nennt (zuerst 1 m).
   - Tasse hinstellen, den Hinweis der Seite befolgen, auf „Foto in 3 s“
     tippen und aus dem Bild gehen.
   - Ist ein Platz voll, sagt die Seite, wohin Amadeus als Nächstes kommt.
     Ein Tippen bestätigt das.
   - Danach die Fotos ohne Tasse. Ein falsches Foto löscht „Letztes Foto
     löschen“. Am Ende „fertig“ in den Chat schreiben.

Danach wartest du. Fragt Christopher nach dem Stand, zeig ihn als Text:

```bash
python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --stand
```

Meldet die Seite „Kein neues Bild“ oder eine falsche Bildgröße: Schritt 2,
Punkt 5 wiederholen und die Kamera bei Bedarf wie dort neu starten.

## Schritt 4: Beenden und beschriften

1. Nach Christophers „fertig“: `--stand` zeigen. Ist der Fotoplan nicht
   erfüllt, fragen: „Es fehlen noch … Weitermachen oder so lassen?“
2. Aufnahmeseite beenden (`kill -INT` auf die gemerkte Nummer), dann die
   Kamera auf dem Jetson (`kill -INT` auf `~/amadeus_kamera_s1/oak.pid`).
3. Beschriftungsseite starten und den Link wie in Schritt 3 geben:

   ```bash
   nohup python3 ki_sehen/werkzeuge/beschriften.py ~/amadeus_bilder/s1 --adresse 0.0.0.0 \
     > ~/amadeus_bilder/s1_beschriften.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s1_beschriften.pid
   sleep 2; cat ~/amadeus_bilder/s1_beschriften.log
   ```

   Erklärung für Christopher: je Foto einen Rahmen eng um jede Tasse ziehen,
   Entfernung prüfen, „Speichern und weiter“. Fotos ohne Tasse mit „Foto ohne
   Gegenstand“ bestätigen. Am Ende „fertig“ schreiben. Am großen Bildschirm
   geht das schneller als am Handy.
4. Nach „fertig“: Beschriftungsseite beenden.

## Schritt 5: Vergleichen

1. Erst der Sucher von heute:

   ```bash
   python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --grau Glas --sucher yoloworld:yolov8s-worldv2.pt
   ```

   Meldet das Werkzeug, dass noch Fotos unbeschriftet sind, Christopher
   fragen, ob er sie nachholen will.
2. Fehlt `transformers`, einmal `pip install transformers` in derselben
   Umgebung (Regel 6). Dann alle Anwärter:

   ```bash
   python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --grau Glas \
     --sucher yoloworld:yolov8s-worldv2.pt --sucher yoloworld:yolov8l-worldv2.pt \
     --sucher yoloe:yoloe-26s-seg.pt --sucher yoloe:yoloe-26l-seg.pt \
     --pruefer gdino:tiny --pruefer gdino:base --pruefer llmdet:base \
     --ergebnis ~/amadeus_bilder/s1_ergebnis.json
   ```

   Beim ersten Lauf lädt jedes Modell seine Gewichte aus dem Netz. Dabei gehen
   keine Fotos hinaus. Das kann eine Weile dauern.

## Schritt 6: Bericht

Schreib Christopher kurz:

- Fotos je Platz und ohne Tasse (Ausgabe von `--stand`).
- Den Bericht von `vergleichen.py` aus Schritt 5 als Text, unverändert.
- Was nicht lief oder auffiel (Neustarts der Kamera, gelöschte Fotos,
  Fehlermeldungen).
- Dass Kamera und Seiten beendet sind und nichts im Repository liegt
  (`git -C ~/roboter_ws_sehen status --short` leer).

Keine Fotos, keine Bildausschnitte, keine Inhalte von `bildsatz.json`.

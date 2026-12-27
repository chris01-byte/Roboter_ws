# Auftrag S-2: Sehen im Stand – Neigung einmessen, Ort gegen das Maßband prüfen

> **Abgeschlossen am 27.12.2026** (Christopher: „S-2 ist bestanden“). Nicht noch einmal
> ausführen. Andere Aufträge verweisen auf die Schritte hier.

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 21.12.2026,
nach Christophers Auftrag „S-2 bauen“. Hintergrund: [KONZEPT.md](KONZEPT.md),
Abschnitte 5, 8 und 9. Ablauf von S-1 zum Vergleich: [AUFTRAG.md](AUFTRAG.md).

**Freigabe:** Christopher hat am 24.12.2026 auf die Frage „Darf für S-2 die
Kamera auf dem Jetson laufen, während der Antrieb aus bleibt?“ geantwortet:
„S-2 freigeben“. Freigegeben ist genau das: auf dem Jetson nur die Kamera mit
ihrer Bildweitergabe. Kein Antrieb, keine Fahrt. Dass die Fahrsoftware
eingefroren ist (`AGENTS.md`), berührt diesen Auftrag nicht: Von ihr wird
nichts gestartet.

Seit dem 24.12.2026 gilt diese Fassung auf dem Zweig
`claude/oak-gegenstaende`; `claude/ki-sehen-s2` ist abgelöst. Den Bericht
bekommt die Session „OAK – Gegenstände finden und anfahren“.

**Stand 26.12.2026:** Auf dem Jetson und dem KI-Rechner ist alles aus S-1 noch
da (Christopher, 26.12.2026). S-2 benutzt es, wie es ist, und installiert
nichts.

**Zweiter Anlauf, Fassung vom 27.12.2026.** Der erste hielt am 27.12.2026 in
Schritt 3 zu Recht an: Die OAK rechnete die Tiefe aus Sicht der rechten
Seitenkamera, die Kenndaten gehören aber zur Farbkamera. Der Quelltext des
Treibers bestätigt das ([STATUS.md](STATUS.md), 27.12.2026). Neu sind:

- ein eigenes Kameraprofil für S-2, in genau einer Zeile anders (Schritt 2);
- ein Messwerkzeug, dem ein freier Streifen Boden in einem normal möblierten Raum
  genügt und das fremde Tiefe erkennt (Schritt 3);
- der Rollwinkel wird mit ausgeglichen (`cam_roll`).

Zahlen aus dem ersten Anlauf gelten nicht. Der Knoten hat sich geändert, darum
Schritt 1 noch einmal ganz.

## Was erreicht werden soll

1. Neigung und Rollwinkel der Mastkamera sind aus dem Boden gemessen, und die
   Kamera läuft mit genau diesen Werten.
2. Der neue Sucher läuft auf dem KI-Rechner: llmdet base im Knoten
   `semantic_perception`, als zweite Instanz `ki_sehen_sucher` neben allem,
   was es schon gibt.
3. An 4 Standplätzen mit je 3 Tassen ist der Ort gegen das Maßband geprüft
   (Kriterium B3). Der Bericht steht im Chat.
4. Drei Höhen sind notiert (Tischplatte oben und unten, Laser), für das
   spätere Heranfahren.

Christopher stellt die Tasse hin, schiebt Amadeus grob von Standplatz zu
Standplatz, nimmt dort je ein Maß und tippt auf seinem Handy. Alles andere
machst du.

## Regeln, die immer gelten

1. **Kein Antrieb, keine Fahrt, kein Arm.** Auf dem Jetson läuft nur die
   Kamera. Starte keinen Start der Raumfahrt, der Kartierung oder der
   Erkundung. Läuft einer, beende ihn nicht selbst: melde es Christopher und
   warte. Christopher schiebt Amadeus von Hand; dabei darf kein Fahrstart
   laufen (AGENTS.md).

   **Nie gleichzeitig mit K-7.** Seit dem 25.12.2026 gibt es auf dem Jetson
   auch den Auftrag K-7 (`docs/handkartierung/AUFTRAG.md`, dort K-6y). Baut,
   prüft oder fährt dort gerade jemand dafür, warte, bis diese Sitzung zu Ende
   ist. Kamera und Sucher würden seine Prüfung vor der Fahrt stören.
2. **Du siehst keine Bilder an,** auch keine Tiefenbilder und nicht das
   Live-Bild der Seite: kein Bildbetrachter, kein Screenshot, kein
   Browser-Werkzeug auf der Seite, kein `ros2 topic echo` auf Bildthemen.
   Die Werkzeuge geben nur Zahlen und Meldungen aus; damit arbeitest du.
   Grund: Dein Modell läuft nicht im Haus, und Bilder der Wohnung verlassen
   das Haus nicht (MASTERPLAN 10.1, Punkt 6).
3. **Nichts ins Repository.** Nichts committen, nichts pushen. Messwerte und
   Logs liegen unter `~/amadeus_bilder/`. Die Bauordner `build/`, `install/`
   und `log/` in `~/roboter_ws_sehen` sind von git ausgenommen.
4. **Nichts am Roboter ändern.** Keine vorhandene Datei auf dem Jetson, kein
   `oak.launch.py`, keine installierte Parameterdatei. Neu angelegt wird nur der
   Ordner `~/amadeus_kamera_s2/` mit Log, Prozessnummer und dem eigenen
   Kameraprofil aus Schritt 2. Neigung und Rollwinkel gehen nur als
   Startangaben `cam_pitch:=… cam_roll:=…` in den Start der Kamera.
5. **`amadeus-ki` und `~/roboter_ws` bleiben, wie sie sind.** Den Dienst
   nicht starten, nicht beenden, nicht umstellen, auch nicht sein
   Netzwerkprofil. In `~/roboter_ws` nichts bauen und nichts umschalten.
   Gebaut wird nur in `~/roboter_ws_sehen`.
6. **Beende nur, was du selbst gestartet hast**, über die gemerkte
   Prozessnummer.
7. **Nichts installieren und die Server-Umgebung nicht ändern.**
   `transformers` ist seit S-1 darin. Fehlt etwas: anhalten und berichten.
8. **Fragen nur, wenn nötig,** als Ja-Nein-Frage oder mit einer kurzen Wahl.

## Schritt 1: Arbeitskopie, Tests, Bau

Zuerst nur nachsehen, ob aus S-1 noch alles da ist:

```bash
ls -d ~/roboter_ws ~/roboter_ws_sehen ~/.config/amadeus/cyclonedds_lotse.xml \
  ~/.cache/huggingface/hub/models--iSEE-Laboratory--llmdet_base
```

Fehlen `~/roboter_ws`, das Netzwerkprofil, die Pixi-Umgebung oder der Zugang
zum Jetson: anhalten und Christopher sagen, was fehlt. Nichts davon selbst neu
aufsetzen; wie das ginge, steht in [umgebung/EINRICHTEN.md](umgebung/EINRICHTEN.md),
und dafür braucht es sein Ja. `~/roboter_ws_sehen` legt Punkt 1 an, und fehlende
Gewichte lädt Schritt 4 einmalig nach (etwa 0,9 GB).

1. Arbeitskopie auf den Stand von S-2 bringen:

   ```bash
   cd ~/roboter_ws && git fetch origin claude/oak-gegenstaende:refs/remotes/origin/claude/oak-gegenstaende
   git -C ~/roboter_ws_sehen status --short
   git -C ~/roboter_ws_sehen checkout --detach origin/claude/oak-gegenstaende
   ```

   Das Auschecken nur, wenn `status --short` leer ist. Gibt es
   `~/roboter_ws_sehen` nicht, stattdessen
   `git worktree add --detach ~/roboter_ws_sehen origin/claude/oak-gegenstaende`.
   Auch wenn im ersten Anlauf schon alles gebaut war: Die Punkte 2 bis 5
   gehören danach noch einmal dazu.
2. Server-Umgebung laden wie in S-1 (Pixi, RoboStack Humble, Python 3.12;
   `src/robot_bringup/README.md`, Abschnitt „Aktueller Ubuntu-26.04-Server
   ueber Pixi“). Bei `pixi run` oder `pixi shell` die Optionen setzen, die
   weder Umgebung noch Sperrdatei ändern (`--frozen --no-install`; heißen
   sie in der installierten Fassung anders: `pixi run --help`). Prüfen:

   ```bash
   python3 -c "import rclpy, cv2, numpy, transformers; print('Umgebung ok')"
   ```

3. Tests der Werkzeuge, im Ordner `~/roboter_ws_sehen`:

   ```bash
   python3 -m unittest discover -s ki_sehen/tests
   ```

4. Nur die zwei nötigen Pakete bauen, nur in der Arbeitskopie:

   ```bash
   cd ~/roboter_ws_sehen && colcon build --packages-select robot_interfaces semantic_perception \
     --cmake-args -DPython_EXECUTABLE=$(which python3)
   source ~/roboter_ws_sehen/install/setup.bash
   ```

   Erwartet: beide Pakete fertig, keine Fehler. Ohne die Angabe zu Python
   scheiterte der Bau in der Probe mit „Could NOT find Python“, weil auf dem
   Rechner noch andere Python-Fassungen liegen.
5. Tests des Knotens, jetzt mit echtem ROS:

   ```bash
   python3 -m unittest discover -s src/semantic_perception/test -t src/semantic_perception -p test_erkennung.py
   python3 -m unittest discover -s src/semantic_perception/test -t src/semantic_perception -p test_knoten_s2.py
   ```

   Jeder Testlauf muss `OK` melden. Sonst anhalten und die Ausgabe
   berichten.
6. Netzwerk für ROS wie in S-1: `ROS_DOMAIN_ID=42`,
   `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp` und als `CYCLONEDDS_URI` das
   Profil für das WLAN, das du in S-1 benutzt hast (damals
   `~/.config/amadeus/cyclonedds_lotse.xml`). Nicht das Profil von
   `amadeus-ki`: das nennt die Kabelkarte `enp4s0`, der KI-Rechner hängt im
   WLAN. Diese drei Angaben gelten für jeden ROS-Befehl unten.

## Schritt 2: Kamera auf dem Jetson

1. Den Jetson erreichst du wie in S-1. Rate keine Adressen, schreib kein
   Passwort hin.
2. `ros2 node list` auf dem Jetson: Stehen dort Knoten von Nav2, des
   Fahrtors oder des Antriebs, läuft ein Fahrstart: Regel 1.
3. Christopher fragen: „Steht die Mastkamera noch fest auf etwa 19° nach
   unten wie in S-1, ist die Linse sauber, und ist vor Amadeus ein Streifen
   Boden frei, etwa 1 m breit und von 1,5 bis 3 m vor seiner Front?“ Möbel
   links, rechts und dahinter stören nicht. Der Tisch kommt erst in Schritt 5.
   Weiter erst nach seinem Ja.
4. Läuft noch deine Kamera aus dem ersten Anlauf, beende sie (`kill -INT` auf
   `~/amadeus_kamera_s2/oak.pid`, warten, bis der Prozess weg ist). Dann auf dem
   Jetson das Kameraprofil für S-2 anlegen, als Kopie der vorhandenen Datei mit
   einer anderen Zeile:

   ```bash
   mkdir -p ~/amadeus_kamera_s2
   VORLAGE=$(ros2 pkg prefix robot_bringup)/share/robot_bringup/config/oak_params_slam.yaml
   sed 's/i_board_socket_id: 2/i_board_socket_id: 0/' "$VORLAGE" > ~/amadeus_kamera_s2/oak_params_s2.yaml
   diff "$VORLAGE" ~/amadeus_kamera_s2/oak_params_s2.yaml
   ```

   Erwartet: Genau eine Zeile ist anders, `i_board_socket_id` steht auf 0 statt
   auf 2. Damit rechnet die OAK die Tiefe für die Farbkamera (0) statt für die
   rechte Seitenkamera (2). Zeigt `diff` etwas anderes: anhalten und berichten.
5. Kamera damit starten (640 × 360, ohne Punktwolke), Prozessnummer merken:

   ```bash
   nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
     params_file:=$HOME/amadeus_kamera_s2/oak_params_s2.yaml \
     > ~/amadeus_kamera_s2/oak.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s2/oak.pid
   ```

6. Nach etwa 25 Sekunden auf dem KI-Rechner prüfen:

   ```bash
   ros2 topic echo /oak/stereo/camera_info --once --field header.frame_id
   ros2 topic echo /oak/semantic/stream_status_json --once --full-length
   timeout -s INT 12 ros2 topic hz /oak/semantic/depth/compressed
   ```

   Erwartet:
   - Die erste Zeile nennt `oak_rgb_camera_optical_frame`. Steht dort
     `oak_right_camera_optical_frame`, läuft die Kamera nicht mit dem Profil aus
     Punkt 4.
   - `ready` wahr, 640 × 360, `codec_errors` 0. Der Jetson sendet knapp 2 Bilder
     je Sekunde. Im WLAN kamen am 27.12. nur 0,5 bis 1,3 an, mit Lücken bis 5 s;
     das genügt, die Werkzeuge warten dann länger.

   Sonst wie in S-1 einmal neu starten, dann anhalten und berichten.

## Schritt 3: Neigung messen

Auf dem KI-Rechner, im Ordner `~/roboter_ws_sehen`:

```bash
mkdir -p ~/amadeus_bilder
python3 ki_sehen/werkzeuge/neigung_messen.py
```

Das Werkzeug liest 10 Tiefenbilder, sucht den Boden und gibt Neigung,
Rollwinkel und Kamerahöhe aus, dazu eine Zeile `cam_pitch:=… cam_roll:=…`. Es
legt nur Zahlen ab (`~/amadeus_bilder/s2_neigung.json`). Als Boden zählt nur
eine Fläche, die 1,24 bis 1,44 m unter der Kamera liegt (Maßband: 1,34 m).
Kommt also ein Ergebnis, passen Tiefe und Kenndaten zusammen.

- **„… aus Sicht einer anderen Kamera“:** Die Kamera läuft nicht mit dem Profil
  aus Schritt 2. Beenden, richtig starten, einmal wiederholen.
- **„Kein Boden erkannt“:** Die Meldung sagt, woran es liegt. Ist es zu wenig
  Boden, Christopher bitten, Amadeus zu einer freieren Stelle zu drehen oder zu
  schieben; höchstens zwei neue Versuche. Passt die Höhe nicht zum Maßband,
  gleich anhalten. In beiden Fällen die Meldung im Wortlaut berichten, keine
  eigenen Rechnungen als Ergebnis verwenden.
- **Neigung unter 12° oder über 26°:** anhalten. Die Kamera steht nicht bei
  etwa 19°. Christopher die Zahl nennen und fragen, ob er sie richten will.
- **Eine Zeile „Achtung“** (stark verkippt, Höhe weicht ab, Werte schwanken):
  Christopher die Zeile zeigen und fragen: „Halterung prüfen und neu messen,
  oder so weitermachen?“ Ein Rollwinkel von wenigen Grad ist in Ordnung, die
  Startangabe gleicht ihn aus.

Danach die Kamera mit den gemessenen Werten neu starten: eigene Kamera
beenden (`kill -INT` auf `~/amadeus_kamera_s2/oak.pid`, warten, bis der
Prozess weg ist), dann denselben Befehl wie in Schritt 2, Punkt 5, mit
`cam_pitch:=… cam_roll:=…` aus der Ausgabe direkt hinter `params_file:=…`,
Prozessnummer wieder merken, Prüfung aus Schritt 2, Punkt 6 wiederholen. Für den
ganzen Rest von S-2 läuft die Kamera mit diesen Werten.

Zum Schluss auf dem KI-Rechner nachsehen, ob die Lage der Kamera dort ankommt:

```bash
timeout -s INT 8 ros2 run tf2_ros tf2_echo base_link oak_rgb_camera_optical_frame
```

Erwartet: `Translation: [0.150, 0.000, 1.250]`. Eine Meldung „frame does not
exist“ in der ersten Sekunde ist normal.

## Schritt 4: Sucher starten

Vorher mit `nvidia-smi` nachsehen: Rechnet dort gerade der Modellvergleich P-1
(`ki_auftraege/`), Christopher fragen, ob du warten sollst. Beides zugleich
verfälscht beide Messungen.

In der Umgebung aus Schritt 1 (mit `install/setup.bash`), Prozessnummer
merken. Das Programm direkt starten, nicht mit `ros2 run`: Das gibt ein
`kill -INT` nicht weiter, der Sucher liefe dann unbemerkt weiter.

```bash
nohup env --default-signal=INT "$(ros2 pkg prefix semantic_perception)/lib/semantic_perception/semantic_perception" \
  --ros-args -r __node:=ki_sehen_sucher \
  --params-file ~/roboter_ws_sehen/src/semantic_perception/config/semantic_perception_s2_params.yaml \
  > ~/amadeus_bilder/s2_sucher.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s2_sucher.pid
```

Nach etwa 30 Sekunden prüfen:

```bash
grep -E "bereit|Grounding-Modell|nicht ladbar" ~/amadeus_bilder/s2_sucher.log
ros2 service list | grep /ki_sehen/get_object_pose
```

Erwartet: „Grounding-Modell geladen: iSEE-Laboratory/llmdet_base auf cuda“
und der Dienst in der Liste. Die Gewichte liegen seit S-1 im
Zwischenspeicher von Hugging Face. Steht dort „nicht ladbar“ oder „auf
cpu“: anhalten und die Zeile berichten. Der Dienst `amadeus-ki` wird dabei
nicht gebraucht und nicht berührt.

## Schritt 5: Ort prüfen

Im Ordner `~/roboter_ws_sehen` die Seite starten:

```bash
nohup env --default-signal=INT python3 ki_sehen/werkzeuge/ort_pruefen.py --adresse 0.0.0.0 \
  > ~/amadeus_bilder/s2_ort.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s2_ort.pid
sleep 3; cat ~/amadeus_bilder/s2_ort.log
```

Den Link wie in S-1 fertig machen (`<Adresse dieses Rechners>` durch die
WLAN-Adresse ersetzen) und nur Christopher geben. Ist `qrencode` installiert,
zusätzlich als QR-Code fürs Handy: `qrencode -t ansiutf8 "<fertiger Link>"`.

Sag Christopher, wie es geht:

- **Gerade ausrichten ist nicht nötig.** Amadeus steht nur grob mit der
  Front zum Tisch. Wie schräg er steht, rechnet die Seite aus den drei
  Messungen derselben Tasse heraus.
- **Aufbau, einmal:** drei Marken an der Tischkante, links, Mitte, rechts,
  je 30 cm auseinander (auf dem Tisch messen). Die Tasse steht immer mit der
  Vorderkante an der Tischkante, mittig auf der Marke.
- **Bodenmarke, einmal:** Das Maßband an der mittleren Marke über die
  Tischkante hängen und bis zum Boden herunterlassen. Wo es den Boden
  berührt, ein Stück Klebeband als Bodenmarke. Dazu ein kleines Stück
  Klebeband unten an die Mitte der Gehäusefront (die gerade Stirnfläche ist
  36 cm breit, die Mitte liegt also bei 18 cm).
- **Im Bild nur diese eine Tasse:** andere Tassen, Becher und Gläser im
  Blickfeld wegräumen. Der Sucher meldet sonst womöglich die falsche, und
  ein Glas hält er für eine Tasse.
- **Je Standplatz** (etwa 1,5, 2, 2,5 und 3 m; genau ist egal): Amadeus
  hinschieben, Front ungefähr zur Mitte des Tisches. Dann auf dem Boden
  messen: von der Marke unten an der Gehäusefront bis zur Bodenmarke, auf
  1 cm genau. Das Maß in die Seite tippen.
- **Messen:** Die Seite nennt die Marke. Tasse hinstellen, „Messen in 3 s“
  tippen, aus dem Bild gehen, kurz warten. Danach kommt die nächste Marke,
  nach drei Marken der nächste Standplatz.
- Eine Messung dauert meist wenige Sekunden, bei langsamem WLAN bis 30.
- Wird Amadeus zwischendurch verschoben: „Standplatz neu beginnen“. Eine
  einzelne falsche Messung lässt sich verwerfen.
- **Drei Höhen, einmal,** über dem Boden und auf einen halben Zentimeter:
  Oberkante der Tischplatte, Unterkante der Tischplatte, Mitte der
  Sichtscheibe des Lasers. Einfach in den Chat schreiben.
- Am Ende „fertig“ in den Chat schreiben.

Danach wartest du. Meldet die Seite „Keine Tasse gemeldet“, obwohl die Tasse im
Bild steht, sieh in `~/amadeus_bilder/s2_sucher.log` nach. Steht dort „Tiefe kommt
aus Sicht von …“, läuft die Kamera mit dem falschen Profil (Schritt 2).

Fragt Christopher nach dem Stand:

```bash
cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht
```

## Schritt 6: Beenden und Bericht

1. Nach „fertig“: beide Berichte holen.

   ```bash
   cd ~/roboter_ws_sehen
   python3 ki_sehen/werkzeuge/neigung_messen.py --zeigen
   python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht
   ```

2. In dieser Reihenfolge beenden, jeweils mit `kill -INT` auf die gemerkte
   Nummer: Seite (`s2_ort.pid`), Sucher (`s2_sucher.pid`), Kamera
   (`~/amadeus_kamera_s2/oak.pid`). Nach 10 Sekunden mit `ps -p` prüfen, dass
   alle drei weg sind.
3. Christopher kurz berichten:
   - beide Berichte als Text, unverändert, dazu den Inhalt von
     `~/amadeus_bilder/s2_neigung.json` und `~/amadeus_bilder/s2_ort.json`
     (nur Zahlen, gemessen vom Roboter aus);
   - die drei Höhen. Beim Laser gibt es zwei alte Maße, 0,75 m (11.08.2026)
     und 0,705 m (10.11.2026). Davon hängt ab, ob er eine Tischplatte sieht;
   - welche Werte für `cam_pitch` und `cam_roll` galten;
   - was nicht lief oder auffiel (Neustarts, verworfene Messungen,
     Fehlermeldungen aus `s2_sucher.log`, nur Textzeilen);
   - dass Kamera, Sucher und Seite beendet sind, `amadeus-ki` unberührt ist
     und nichts im Repository liegt (`git -C ~/roboter_ws_sehen status --short`
     leer).

Ist B3 nicht erfüllt, nichts verstellen und nichts wiederholen, was nicht
in diesem Auftrag steht. Die Hinweise im Bericht gehen an Christopher; was
folgt, entscheidet er.

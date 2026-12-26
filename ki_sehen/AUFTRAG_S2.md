# Auftrag S-2: Sehen im Stand – Rechner einrichten, Neigung einmessen, Ort gegen das Maßband prüfen

Für den lokalen KI-Agenten auf dem KI-Rechner. Festgehalten am 21.12.2026,
nach Christophers Auftrag „S-2 bauen“, neu gefasst am 26.12.2026. Hintergrund:
[KONZEPT.md](KONZEPT.md), Abschnitte 5, 8 und 9.

**Freigaben von Christopher:**

- **Kamera auf dem Jetson, ohne Antrieb:** ja, 24.12.2026. Auf die Frage „Darf
  für S-2 die Kamera auf dem Jetson laufen, während der Antrieb aus bleibt?“
  hat er geantwortet: „S-2 freigeben“. Dass die Fahrsoftware eingefroren ist
  (`AGENTS.md`), berührt diesen Auftrag nicht: Von ihr wird nichts gestartet.
- **Einrichten der Rechner (Schritte 1 und 2): steht noch aus.** Solange hier
  kein Ja mit Datum steht, nur den Teil „Schritt 0“ ausführen.

**Stand 26.12.2026:** Christopher hat geschrieben, dass Mac, Jetson und
KI-Rechner leer sind. Dieser Auftrag setzt darum nichts aus S-1 voraus. Was
doch noch da ist, wird benutzt. Er gilt auf dem Zweig
`claude/oak-gegenstaende`; den Bericht bekommt die Session „OAK – Gegenstände
finden und anfahren“.

## Was erreicht werden soll

1. Beide Rechner haben, was S-2 braucht, und nichts darüber hinaus.
2. Die Neigung der Mastkamera ist aus dem Boden gemessen, und die Kamera
   läuft mit genau dieser Neigung.
3. Der Sucher läuft auf dem KI-Rechner: llmdet base im Knoten
   `semantic_perception`, unter dem Namen `ki_sehen_sucher`.
4. An 4 Standplätzen mit je 3 Tassen ist der Ort gegen das Maßband geprüft
   (Kriterium B3). Der Bericht steht im Chat.
5. Drei Höhen sind notiert (Tischplatte oben und unten, Laser), für das
   spätere Heranfahren.

Christopher stellt die Tasse hin, schiebt Amadeus grob von Standplatz zu
Standplatz, nimmt dort je ein Maß und tippt auf seinem Handy. Passwörter tippt
auch er. Alles andere machst du.

## Regeln, die immer gelten

1. **Kein Antrieb, keine Fahrt, kein Arm.** Auf dem Jetson läuft nur die
   Kamera. Starte keinen Start der Raumfahrt, der Kartierung oder der
   Erkundung. Läuft einer, beende ihn nicht selbst: melde es Christopher und
   warte. Christopher schiebt Amadeus von Hand; dabei darf kein Fahrstart
   laufen (AGENTS.md).

   **Nie gleichzeitig mit K-7** (`docs/handkartierung/AUFTRAG.md`, dort K-6y).
   Baut, prüft oder fährt dafür gerade jemand auf dem Jetson, warte, bis diese
   Sitzung zu Ende ist. Kamera und Sucher würden seine Prüfung vor der Fahrt
   stören.
2. **Du siehst keine Bilder an,** auch keine Tiefenbilder und nicht das
   Live-Bild der Seite: kein Bildbetrachter, kein Screenshot, kein
   Browser-Werkzeug auf der Seite, kein `ros2 topic echo` auf Bildthemen.
   Die Werkzeuge geben nur Zahlen und Meldungen aus; damit arbeitest du.
   Grund: Dein Modell läuft nicht im Haus, und Bilder der Wohnung verlassen
   das Haus nicht (MASTERPLAN 10.1, Punkt 6).
3. **Nichts ins Repository.** Nichts committen, nichts pushen. Messwerte und
   Logs liegen unter `~/amadeus_bilder/`.
4. **Nur einrichten, was hier steht.** Auf beiden Rechnern gehört dir nur der
   Ordner `~/roboter_ws_sehen`, dazu das Netzwerkprofil unter
   `~/.config/amadeus/`. Andere Ordner, etwa `~/roboter_ws` oder die von K-7,
   und den Dienst `amadeus-ki` nicht anfassen, auch nicht, wenn sie fehlen.
   Kein Grafiktreiber, keine Systemaktualisierung, keine Firewall. Fehlt so
   etwas: anhalten und berichten.
5. **`sudo` nur für die Zeilen, die hier stehen.** Gib sie Christopher zum
   Eintippen in ein Terminal. Frag nie nach einem Passwort und schreib keines
   hin.
6. **Nichts an der Kameraeinstellung im Code ändern.** Kein `oak.launch.py`,
   keine Parameterdatei. Die gemessene Neigung geht nur als Startargument
   `cam_pitch:=…` in den Start der Kamera.
7. **Beende nur, was du selbst gestartet hast**, über die gemerkte
   Prozessnummer.
8. **Fragen nur, wenn nötig,** einzeln, als Ja-Nein-Frage oder mit einer kurzen
   Wahl. Christopher programmiert nicht.

Adressen und Benutzernamen gehören nicht in den Bericht.

## Schritt 0: Nachsehen, was da ist

Das ändert nichts außer einem neuen Ordner. Auf dem KI-Rechner:

```bash
git clone --depth 1 --branch claude/oak-gegenstaende https://github.com/chris01-byte/Roboter_ws.git ~/roboter_ws_sehen
bash ~/roboter_ws_sehen/ki_sehen/umgebung/pruefen.sh ki-rechner
```

Gibt es den Ordner schon, stattdessen den neuesten Stand holen; zeigt
`status --short` etwas an, vorher anhalten und berichten:

```bash
cd ~/roboter_ws_sehen && git status --short
git fetch --depth 1 origin claude/oak-gegenstaende && git checkout --detach FETCH_HEAD
```

Fehlt `git`: Christopher tippt `sudo apt install git curl`.

**Anhalten und berichten,** wenn das Prüfskript den Grafiktreiber oder den
Platz bemängelt. Alles andere, was dort fehlt, richtet Schritt 1 ein.

## Schritt 1: KI-Rechner einrichten

1. Pixi, falls es fehlt (nur im eigenen Benutzerordner), dann die Umgebung. Das
   lädt etwa 5 GB und belegt 9 GB:

   ```bash
   [ -x ~/.pixi/bin/pixi ] || curl -fsSL https://pixi.sh/install.sh | PIXI_NO_PATH_UPDATE=1 PIXI_NO_TELEMETRY=1 bash
   ~/.pixi/bin/pixi install --frozen --manifest-path ~/roboter_ws_sehen/ki_sehen/umgebung/pixi.toml
   ```

2. Prüfen. Vor jedem Befehl mit ROS oder Python steht ab jetzt diese erste
   Zeile, denn deine Shell merkt sich die Umgebung nicht. Dass das
   Netzwerkprofil noch fehlt, meldet sie bis Schritt 2:

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
   python3 -c "import rclpy, cv2, transformers, torch; print('Umgebung ok, Grafikkarte:', torch.cuda.is_available())"
   ```

   Erwartet: `Umgebung ok, Grafikkarte: True`. Bei `False` anhalten und
   berichten.
3. Die zwei nötigen Pakete bauen:

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
   cd ~/roboter_ws_sehen && colcon build --packages-select robot_interfaces semantic_perception \
     --cmake-args -DPython_EXECUTABLE=$(which python3)
   ```

   Erwartet: „2 packages finished“, keine Fehler.
4. Tests, die letzten zwei mit echtem ROS:

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
   cd ~/roboter_ws_sehen && python3 -m unittest discover -s ki_sehen/tests
   python3 -m unittest discover -s src/semantic_perception/test -t src/semantic_perception -p test_erkennung.py
   python3 -m unittest discover -s src/semantic_perception/test -t src/semantic_perception -p test_knoten_s2.py
   ```

   Jeder Lauf muss `OK` melden. Sonst anhalten und die Ausgabe berichten.
5. Das Modell einmal laden (beim ersten Mal 0,9 GB aus dem Netz, dabei gehen
   keine Bilder hinaus):

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
   python3 -c "from semantic_perception.erkennung import GroundingErkenner as G; g = G('iSEE-Laboratory/llmdet_base', ['cup'], 0.34); g.laden(); print('Modell geladen auf', g.geraet)"
   ```

   Erwartet: `Modell geladen auf cuda`.

## Schritt 2: Jetson einrichten, nur für die Kamera

Die Grundeinrichtung des Jetson macht die Session „Amadeus_Cloud“ für K-7.
Frag darum zuerst: „Ist der Jetson wieder eingerichtet, und läuft dort gerade
nichts von K-7?“ Weiter erst nach Christophers Ja. Sonst hier aufhören, kurz
berichten, was auf dem KI-Rechner fertig ist, und später mit diesem Schritt
weitermachen. Du arbeitest vom KI-Rechner aus über `ssh`.

1. **Zugang.** Frag Christopher nach Benutzername und Adresse des Jetson, falls
   du sie nicht kennst. Klappt `ssh -o BatchMode=yes <Benutzer>@<Adresse> true`
   nicht, tippt Christopher auf dem KI-Rechner einmal in ein Terminal (die erste
   Zeile nur, wenn es noch keinen Schlüssel gibt):

   ```bash
   ssh-keygen -t ed25519
   ssh-copy-id <Benutzer>@<Adresse>
   ```

   Geht `ssh` gar nicht, gib ihm die Befehle dieses Schritts zum Abtippen auf
   dem Jetson.
2. **Auf dem Jetson** den Ordner holen und nachsehen, was fehlt (gibt es den
   Ordner schon: wie in Schritt 0):

   ```bash
   git clone --depth 1 --branch claude/oak-gegenstaende https://github.com/chris01-byte/Roboter_ws.git ~/roboter_ws_sehen
   bash ~/roboter_ws_sehen/ki_sehen/umgebung/pruefen.sh jetson
   ```

   - **Fehlt ROS 2 Humble oder Ubuntu 22.04:** anhalten und berichten. Die
     Grundeinrichtung des Jetson gehört zu K-7.
   - **Läuft dort schon etwas:** Regel 1.
   - **Fehlen Pakete:** Christopher tippt `sudo apt update` und dann genau die
     Zeile, die das Prüfskript nennt.
   - **Fehlt die Zugriffsregel für die OAK:** Christopher tippt diese Zeilen und
     steckt danach das USB-Kabel der Kamera einmal aus und wieder ein:

     ```bash
     echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="03e7", MODE="0666"' | sudo tee /etc/udev/rules.d/80-movidius.rules
     sudo udevadm control --reload-rules && sudo udevadm trigger
     ```

3. **Auf dem Jetson** bauen:

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
   cd ~/roboter_ws_sehen && colcon build --base-paths src/robot_interfaces src/semantic_perception src/robot_bringup
   ```

   Erwartet: „3 packages finished“. Genau so aufrufen: Mit `--packages-select`
   verlangt colcon auch alle übrigen Pakete des Roboters, und die gibt es hier
   nicht.
4. **Netzwerkprofil auf beiden Rechnern.** `ip -br addr` zeigt die
   WLAN-Schnittstelle (oft `wlo1`, `wlan0` oder `wlP1p1s0`) und die eigene
   Adresse. Dann auf jedem Rechner einmal, mit der Adresse des **anderen**:

   ```bash
   bash ~/roboter_ws_sehen/ki_sehen/umgebung/netz.sh <WLAN-Schnittstelle> <Adresse des anderen Rechners>
   ```

   Hängt einer der beiden am Kabel, dort die Kabel-Schnittstelle nehmen. Mit
   `ping -c 3 <Adresse>` prüfen, ob sie sich erreichen.
5. Das Prüfskript auf beiden Rechnern noch einmal: Es muss `Bereit: nichts
   fehlt.` melden.

## Schritt 3: Kamera auf dem Jetson

1. Christopher fragen: „Steht die Mastkamera fest auf etwa 19° nach unten, ist
   die Linse sauber, und ist der Boden vor Amadeus bis etwa 4 m frei und eben,
   ohne Tisch, Stühle oder Teppichkante?“ Der Tisch kommt erst in Schritt 6; bis
   dahin steht Amadeus davon weggedreht. Weiter erst nach seinem Ja.
2. **Auf dem Jetson** die Kamera starten (640 × 360, ohne Punktwolke),
   Prozessnummer merken:

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh; mkdir -p ~/amadeus_kamera_s2
   nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
     params_file:=$(ros2 pkg prefix robot_bringup)/share/robot_bringup/config/oak_params_slam.yaml \
     > ~/amadeus_kamera_s2/oak.log 2>&1 < /dev/null & echo $! > ~/amadeus_kamera_s2/oak.pid
   ```

3. Nach etwa 25 Sekunden **auf dem KI-Rechner** prüfen:

   ```bash
   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
   ros2 topic echo /oak/semantic/stream_status_json --once --full-length
   timeout -s INT 12 ros2 topic hz /oak/semantic/depth/compressed
   ```

   Erwartet: `ready` wahr, 640 × 360, `codec_errors` 0, etwa 2 Bilder je
   Sekunde. Kommt gar nichts an, zuerst denselben Befehl auf dem Jetson
   versuchen: Klappt er dort, liegt es am Netz (Schritt 2.4), sonst an der
   Kamera (`tail ~/amadeus_kamera_s2/oak.log`). Einmal neu starten, dann
   anhalten und berichten.

## Schritt 4: Neigung messen

Auf dem KI-Rechner:

```bash
source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
cd ~/roboter_ws_sehen && mkdir -p ~/amadeus_bilder
python3 ki_sehen/werkzeuge/neigung_messen.py
```

Das Werkzeug liest 10 Tiefenbilder, sucht den Boden und gibt Neigung,
Rollwinkel und Kamerahöhe aus, dazu eine Zeile `cam_pitch:=…`. Es legt nur
Zahlen ab (`~/amadeus_bilder/s2_neigung.json`).

- **„Kein Boden erkannt“:** Christopher bitten, den Boden vor Amadeus frei
  zu räumen, dann einmal wiederholen.
- **Neigung unter 12° oder über 26°:** anhalten. Die Kamera steht nicht bei
  etwa 19°. Christopher die Zahl nennen und fragen, ob er sie richten will.
- **Eine Zeile „Achtung“** (seitlich verkippt, Höhe weicht ab, Werte
  schwanken): Christopher die Zeile zeigen und fragen: „Halterung prüfen und
  neu messen, oder so weitermachen?“

Danach die Kamera mit der gemessenen Neigung neu starten: eigene Kamera
beenden (`kill -INT` auf `~/amadeus_kamera_s2/oak.pid`, warten, bis der
Prozess weg ist), dann denselben Befehl wie in Schritt 3 mit
`cam_pitch:=<Wert aus der Ausgabe>` am Ende, Prozessnummer wieder merken,
Prüfung aus Schritt 3, Punkt 3 wiederholen. Für den ganzen Rest von S-2
läuft die Kamera mit diesem Wert.

## Schritt 5: Sucher starten

Vorher mit `nvidia-smi` nachsehen: Rechnet dort gerade der Modellvergleich P-1
(`ki_auftraege/`), Christopher fragen, ob du warten sollst. Beides zugleich
verfälscht beide Messungen.

Prozessnummer merken. Das Programm direkt starten, nicht mit `ros2 run`: Das
gibt ein `kill -INT` nicht weiter, der Sucher liefe dann unbemerkt weiter.

```bash
source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
nohup env --default-signal=INT "$(ros2 pkg prefix semantic_perception)/lib/semantic_perception/semantic_perception" \
  --ros-args -r __node:=ki_sehen_sucher \
  --params-file ~/roboter_ws_sehen/src/semantic_perception/config/semantic_perception_s2_params.yaml \
  > ~/amadeus_bilder/s2_sucher.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s2_sucher.pid
```

Nach etwa 30 Sekunden prüfen:

```bash
source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
grep -E "bereit|Grounding-Modell|nicht ladbar" ~/amadeus_bilder/s2_sucher.log
ros2 service list | grep /ki_sehen/get_object_pose
```

Erwartet: „Grounding-Modell geladen: iSEE-Laboratory/llmdet_base auf cuda“
und der Dienst in der Liste. Steht dort „nicht ladbar“ oder „auf cpu“:
anhalten und die Zeile berichten.

## Schritt 6: Ort prüfen

Die Seite starten:

```bash
source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh; cd ~/roboter_ws_sehen
nohup env --default-signal=INT python3 ki_sehen/werkzeuge/ort_pruefen.py --adresse 0.0.0.0 \
  > ~/amadeus_bilder/s2_ort.log 2>&1 < /dev/null & echo $! > ~/amadeus_bilder/s2_ort.pid
sleep 3; cat ~/amadeus_bilder/s2_ort.log
```

Im Log steht ein Link. Darin `<Adresse dieses Rechners>` durch die
WLAN-Adresse des KI-Rechners ersetzen und ihn nur Christopher geben, am besten
als QR-Code fürs Handy (gleiches WLAN):

```bash
source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh; segno --compact "<fertiger Link>"
```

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
- Wird Amadeus zwischendurch verschoben: „Standplatz neu beginnen“. Eine
  einzelne falsche Messung lässt sich verwerfen.
- **Drei Höhen, einmal,** über dem Boden und auf einen halben Zentimeter:
  Oberkante der Tischplatte, Unterkante der Tischplatte, Mitte der
  Sichtscheibe des Lasers. Einfach in den Chat schreiben.
- Am Ende „fertig“ in den Chat schreiben.

Danach wartest du. Fragt Christopher nach dem Stand:

```bash
cd ~/roboter_ws_sehen && python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht
```

## Schritt 7: Beenden und Bericht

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
   - welcher `cam_pitch` galt;
   - was nicht lief oder auffiel (Neustarts, verworfene Messungen,
     Fehlermeldungen aus `s2_sucher.log`, nur Textzeilen);
   - was in den Schritten 1 und 2 auf welchem Rechner eingerichtet wurde;
   - dass Kamera, Sucher und Seite beendet sind und nichts im Repository liegt
     (`git -C ~/roboter_ws_sehen status --short` leer).

Ist B3 nicht erfüllt, nichts verstellen und nichts wiederholen, was nicht
in diesem Auftrag steht. Die Hinweise im Bericht gehen an Christopher; was
folgt, entscheidet er.

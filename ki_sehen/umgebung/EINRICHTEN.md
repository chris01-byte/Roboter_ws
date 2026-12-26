# KI-Rechner und Jetson für ki_sehen von null an einrichten

**Nur für den Fall, dass einer der Rechner neu aufgesetzt werden muss.** Am
26.12.2026 war das nicht nötig: Alles aus S-1 ist noch da, und S-2 benutzt es
([AUFTRAG_S2.md](../AUFTRAG_S2.md)). Wer hiernach einrichtet, braucht vorher
Christophers Ja.

Geprobt am 26.12.2026 mit zwei nachgestellten leeren Rechnern, alle Befehle im
Wortlaut. Nicht geprüft: Grafikkarte, echte Kamera, WLAN und Ubuntu 22.04 auf
dem Jetson.

Regeln: Nur einrichten, was hier steht. Auf beiden Rechnern entstehen der Ordner
`~/roboter_ws_sehen` und das Netzwerkprofil unter `~/.config/amadeus/`, auf dem
KI-Rechner dazu `~/.pixi`. Andere Ordner und den Dienst `amadeus-ki` nicht
anfassen. Kein Grafiktreiber, keine Systemaktualisierung, keine Firewall. `sudo`
nur für die Zeilen hier, und Passwörter tippt nur Christopher.

## 1. Nachsehen, was da ist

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
Platz bemängelt. Alles andere, was dort fehlt, richtet Abschnitt 2 ein.

## 2. KI-Rechner einrichten

1. Pixi, falls es fehlt (nur im eigenen Benutzerordner), dann die Umgebung. Das
   lädt etwa 5 GB und belegt 9 GB:

   ```bash
   [ -x ~/.pixi/bin/pixi ] || curl -fsSL https://pixi.sh/install.sh | PIXI_NO_PATH_UPDATE=1 PIXI_NO_TELEMETRY=1 bash
   ~/.pixi/bin/pixi install --frozen --manifest-path ~/roboter_ws_sehen/ki_sehen/umgebung/pixi.toml
   ```

2. Prüfen. Vor jedem Befehl mit ROS oder Python steht ab jetzt diese erste
   Zeile, denn deine Shell merkt sich die Umgebung nicht. Dass das
   Netzwerkprofil noch fehlt, meldet sie bis Abschnitt 3:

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

## 3. Jetson einrichten, nur für die Kamera

Voraussetzung sind Ubuntu 22.04 und ROS 2 Humble; diese Grundeinrichtung gehört
zur Fahrsoftware (`docs/handkartierung/`). Nie, während dort etwas anderes läuft.
Du arbeitest vom KI-Rechner aus über `ssh`.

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
   Ordner schon: wie in Abschnitt 1):

   ```bash
   git clone --depth 1 --branch claude/oak-gegenstaende https://github.com/chris01-byte/Roboter_ws.git ~/roboter_ws_sehen
   bash ~/roboter_ws_sehen/ki_sehen/umgebung/pruefen.sh jetson
   ```

   - **Fehlt ROS 2 Humble oder Ubuntu 22.04:** anhalten und berichten.
   - **Läuft dort schon etwas:** nichts beenden, melden und warten.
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

Wer so eingerichtet hat, lädt vor jedem Befehl aus dem Auftrag S-2 diese
Umgebung, auf beiden Rechnern, statt der aus S-1:

```bash
source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
```

Auf dem Jetson kommt die Kamera dann aus `~/roboter_ws_sehen/install`. Den Link
zur Messseite gibt es als QR-Code mit `segno --compact "<fertiger Link>"`.

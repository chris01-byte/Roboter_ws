# Aktueller Auftrag der Handkartierung: K-6b – Raumfahrt-Start am Roboter prüfen (ohne Antrieb)

**Erteilt am 08.12.2026** im Rahmen der Entscheidung vom 07.12.2026
(„Die Nahbereichssensoren bleiben erstmal deaktiviert. …“, KONZEPT 10.6). Er
wird aktiv, sobald der Projektinhaber ihn übergibt. Er läuft auf dem
**Jetson**, **ohne Antrieb**: Es läuft der neue Start der Raumfahrt mit
`antrieb:=false` – der Antriebsknoten läuft nie, die Radsensoren werden nur
gelesen, **niemand nimmt `/cmd_vel` ab** (geprüft). **Amadeus fährt nicht.**

**Warum es ihn gibt:** Für die Raumfahrten ohne Nahbereichssensoren ist neu
gebaut (Branch `claude/blissful-pasteur-s1eivj`): eigener Start
(`raumfahrt.launch.py` = Basis mit Laser, Kreisel, Radsensoren, EKF + Kern mit
gespeicherter Karte, Wiederfinden, Nav2 mit dem Laser für neue Hindernisse,
Kollisionsmonitor nur mit dem Laser, Fahrtor mit Raumfahrt-Schalter,
`safety_monitor`, `mission_manager`, App-Verbindung im Modus `raumfahrt`), die
Werkzeuge `start_raumfahrt.sh`, `raumfahrt_pruefen.py`, `raumauftrag.py` und
in der App: Amadeus als Punkt, Fahrziele für die vorhandenen Räume (60 cm
Freiraum), „Hinfahren“ und NOT-AUS im Reiter Karte. Hier in der Cloud ist
alles unter Jazzy getestet, und eine Simulation mit dem echten Start ist
gefahren (STATUS, 08.12.2026). Bevor Amadeus selbst fährt (K-6c), wird alles
am echten Roboter unter Humble geprüft, soweit es ohne Bewegung geht.

**Was ohne Antrieb nicht geht (bewusst):** Ohne Antrieb sperrt das Fahrtor
jede Ausgabe (`readonly_preflight_no_motion` der Kreisel-Prüfung). Ob das
Fahrtor eine Raumfahrt ohne Nahbereichssensoren durchlässt, zeigen nur die
Simulation und die erste Fahrt (K-6c). Den Kollisionsmonitor prüft dieser
Auftrag mit einem Testbefehl direkt vor ihm (Schritt 8), nur wenn `/cmd_vel`
nachweislich keinen Abnehmer hat.

**Fragen dieses Auftrags:**
1. Baut der neue Stand unter Humble, und bestehen die neuen Tests dort?
2. Startet die Raumfahrt ohne Antrieb vollständig (alle Knoten aktiv,
   Kreisel gesund, Radsensoren gelesen, Laser plausibel), und meldet
   `raumfahrt_pruefen.py --zustand --ohne-antrieb` BEREIT?
3. Findet sich Amadeus im Labor wieder, und zeigt die App den Punkt an der
   richtigen Stelle mit der richtigen Blickrichtung (Christopher)?
4. Sieht der Laser Amadeus selbst (Punkte im Haltebereich, im Drehbereich,
   in der eigenen Kontur)?
5. Lassen sich Fahrziele in der App setzen (Labor, Küche, Wohnzimmer; Bad und
   Schlafzimmer, wenn möglich), und haben sie 60 cm Freiraum?
6. Wirkt der NOT-AUS der App (Zustand, Raumauftrag beendet, Lösen setzt
   nichts fort)?
7. Hält der Kollisionsmonitor mit dem Laser, wenn Christopher direkt vor
   Amadeus steht?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6b (Abschnitte 9, 10.6), MASTERPLAN §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält. **Neuer Build** in einen neuen Release-Ordner `k6b-<STAMP>` mit eigener Umgebungsdatei `~/roboter_worktrees/k6b.env` (Kopie von `kif8.env`); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e` mit sechs Räumen; die App neu aus dem Branch gebaut (Christopher, Xcode) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6b.md` |
| Nicht-Ziele | keine Fahrt, kein `--antrieb`, kein `base_hardware`; keine Änderung an Code, an `kif8-…` und `kif8.env`; Fahrziele in der App setzen ist Zweck des Auftrags, sonst keine Änderung an Räumen oder Kartenfassungen |
| Rückfall | Neu am Jetson: Release `k6b-<STAMP>`, `~/roboter_worktrees/k6b.env`, `$SH_PR/k6b/`, der Bericht, die Fahrziele in den Räumen (in der App entfernbar). `kif8.env` und `kif8-20261123_2138` bleiben unverändert und sind der Rückweg |
| Bereich und Freigabe | ohne Aktoren: Der Not-Halt ist gelöst, damit die Radsensoren antworten, aber kein Prozess steuert den Antrieb (nur Lesebefehle; LAB-1 §3, rein lesender Vorlauf). Testbefehl in Schritt 8 nur bei nachgewiesen null Abnehmern von `/cmd_vel`. Keine Fahrfreigabe |

## Regeln

- **Nur die Befehle unten.** Kein `--antrieb`, kein `base_hardware`, kein
  App-Betrieb (`app_betrieb.launch.py`), kein `systemctl start/stop`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein (die Werkzeuge geben nur solche aus).
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe.
- Starts nur im Hintergrund ohne Terminal (`nohup … < /dev/null &`), wie
  unten.
- An Christopher nur die Nachrichten A bis E.
- **Abbruch sofort** (Schritt 10, berichten): bewegt sich Amadeus, hat
  `/cmd_vel` einen Abnehmer, meldet ein Werkzeug etwas Unerwartetes zum
  Antrieb, oder Christopher sagt „Stopp“.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls ~/.local/share/amadeus/releases/ | tail -5; ls -d ~/.local/share/amadeus/releases/kif8-20261123_2138 ~/roboter_worktrees/kif8.env
ls -d ~/roboter_worktrees/k6b.env 2>/dev/null && echo "K6B.ENV GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Fehlt
`kif8-20261123_2138` oder `kif8.env`, oder gibt es `k6b.env` schon:
berichten, Ende.

## Schritt 1 – Stand holen, neuer Release-Ordner, Umgebungsdatei

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
git diff --stat d61453c HEAD -- src/ | tail -3
mkdir -p ~/.local/share/amadeus/releases/k6b-$STAMP/pruefung
cp ~/roboter_worktrees/kif8.env ~/roboter_worktrees/k6b.env
```

In `~/roboter_worktrees/k6b.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6b-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6b.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/kif8.env ~/roboter_worktrees/k6b.env
mkdir -p "$SH_PR/k6b"
```

Erwartet: `rc=0`, Zähler `0`, `diff` zeigt genau die eine Zeile. **Jeder
ROS-Befehl dieses Auftrags beginnt mit `source ~/roboter_worktrees/k6b.env`.**

## Schritt 2 – Build (wie in KI-F7)

```bash
source ~/roboter_worktrees/k6b.env && cd "$SH_SRC" && \
export MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 && \
SECONDS=0 && colcon --log-base "$SH_REL/product-log" build --executor sequential \
  --base-paths src/amadeus_map_identity src/base_hardware src/robot_interfaces \
    src/bt_orchestrator src/mission_manager src/robot_state_estimation src/explore \
    src/robot_navigation src/robot_map_manager src/vl53_near_field \
    src/safety_monitor src/amadeus_lidar_bringup src/robot_bringup src/semantic_map_manager \
  --build-base "$SH_REL/product-build" --install-base "$SH_REL/product-install" \
  --cmake-args \
    -Dbehaviortree_cpp_DIR=/home/p/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  2>&1 | tee "$SH_PR/k6b/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der neue Stand drin ist:

```bash
source ~/roboter_worktrees/k6b.env; I="$SH_REL/product-install"
ls "$I" | wc -l
G="$(find "$I/robot_navigation" -name cmd_vel_mission_gate.py | head -1)"; M="$(find "$I/mission_manager" -name mission_manager_node.py | head -1)"
grep -c room_motion_without_near_field "$G"; grep -c "if not was_ready" "$G"
grep -c cancel_go_to_room_on_estop "$M"; grep -c ESTOP_CANCEL_FAILED_REASON "$M"
ls "$I/robot_bringup/share/robot_bringup/config/" | grep -E "kollisionsmonitor_raumfahrt|nav2_raumfahrt"
python3 -c "import mission_manager.mission_manager_node as m, robot_navigation.cmd_vel_mission_gate as g; print(m.__file__); print(g.__file__)" | sed "s|$HOME|~|g"
```

Erwartet: `rc=0`; `25`; alle vier Zähler größer als 0; beide Dateinamen;
beide Pfade unter `k6b-<STAMP>/product-install`. Jede Abweichung,
Build-Fehler oder fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 3 – Tests unter Humble

```bash
source ~/roboter_worktrees/k6b.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6b/tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 619 bestanden,
7 übersprungen; übersprungen sind Werkzeugtests mit eigenem DDS-Verkehr,
die nur auf Wunsch laufen).
Schlägt etwas fehl: Ausgabe ganz in den Bericht, nichts starten, Ende.

## Schritt 4 – Vorbereitung bei Christopher (Nachricht A)

**A:** „Heute fährt Amadeus nicht. Wir prüfen den neuen Start der Raumfahrt
und die App am Roboter, ohne Antrieb. Bitte:
1. Die App aus dem Branch neu bauen (Xcode) und aufs iPhone spielen. Wenn
   der Build in Xcode einen Fehler meldet: mir den Fehlertext schicken, dann
   hören wir hier auf.
2. Amadeus im Labor an eine Stelle schieben, an der rundum mindestens 60 cm
   frei sind (in Hüfthöhe gemessen), mit Blick in den Raum.
3. Den Not-Halt lösen (die Radsensoren antworten nur dann; kein Programm
   steuert den Antrieb) und in Reichweite lassen.
4. Dich mindestens einen Meter von Amadeus entfernt hinstellen und ihn nicht
   bewegen, bis ich ‚bereit‘ schreibe; der Kreisel misst beim Start etwa eine
   halbe Minute seinen Nullpunkt.
Schreib ‚bereit‘, wenn die App drauf ist und Amadeus steht.“

## Schritt 5 – Start ohne Antrieb

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 15
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed "s|$HOME|~|g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: `vor_start.txt` ohne Abbruchgrund, `rc=0`; `start.txt` mit der
Fassung und „PID …“; keine Fehlerzeile; `zustand1.txt` endet mit „BEREIT
(ohne Antrieb)“, `rc=0`. Hinweise auf unbekannte Knoten sperren ohne Antrieb
nicht: nichts beenden, die Namen in den Bericht. Steht dort „NICHT BEREIT“:
nach 30 s einmal wiederholen (Wiederfinden braucht bis etwa eine Minute).
Nennt der Grund dann einen Knoten, der nicht aktiv ist (etwa `amcl`; in der
Simulation brach dessen Start einmal in 18 Starts ab): Schritt 10 ohne
Nachricht E, Christopher kurz Bescheid geben („Ich starte neu, Amadeus bitte
nicht bewegen“), dann Schritt 5 **genau einmal** wiederholen. Sonst, oder
wenn es wieder so ist: Gründe in den Bericht, Schritt 10, Ende. **Hat
`/cmd_vel` einen Abnehmer: sofort Schritt 10.**

## Schritt 6 – Punkt und Fahrziele in der App (Nachricht B)

**B:** „Bereit. Amadeus fährt nicht. Bitte in der App den Reiter ‚Karte‘
öffnen:
1. Siehst du Amadeus als Punkt? Stimmen Ort und Blickrichtung, und steht dabei
   ‚Standort bestätigt‘? Schreib mir, was du siehst.
2. Dann für die Räume Fahrziele setzen: ‚Fahrziel setzen‘ → ‚Auf der Karte
   wählen‘, eine Stelle mit mindestens 60 cm Freiraum antippen und die
   Blickrichtung einstellen. Zuerst Labor (mindestens 1,5 m vom jetzigen
   Platz), dann Küche und Wohnzimmer; Bad und Schlafzimmer, wenn es Platz hat.
   Lehnt die App eine Stelle ab (‚zu nah‘), eine freiere wählen.
3. Ganz unten muss der rote NOT-AUS-Knopf stehen. Noch nicht drücken.
Schreib ‚fertig‘, wenn die Fahrziele gesetzt sind.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | tee "$D/zustand2.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: je Raum mit Fahrziel „genug“ Freiraum; Laserpunkte im
Haltebereich, im Drehbereich und in der eigenen Kontur je 0 (oder die Zahl,
die das Werkzeug nennt).

## Schritt 7 – NOT-AUS und Raumauftrag ohne Antrieb (Nachricht C)

**C:** „Jetzt der NOT-AUS und ein Raumauftrag – Amadeus fährt nicht, es gibt
keinen Antrieb.
1. Den NOT-AUS in der App drücken und mir schreiben, was die App zeigt.
2. Dann lösen (zweimal tippen, Rückfrage bestätigen).
3. Danach bei ‚Labor‘ auf ‚Hinfahren‘ tippen und bestätigen. Die App zeigt
   ‚läuft‘. Nach etwa einer halben Minute bricht Nav2 ab, weil sich Amadeus
   nicht bewegt – das ist erwartet.
4. Noch einmal ‚Hinfahren‘ (Labor), und nach etwa 10 Sekunden den NOT-AUS
   drücken. Dann wieder lösen.
Schreib mir nach jedem Punkt kurz, was du siehst.“

Während Punkt 1 bis 4 beobachten (ein Fenster für alles):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
python3 tools/kartierung/raumauftrag.py --beobachten 240 --ohne-antrieb | tee "$D/auftrag.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet in `auftrag.txt`: „NOT-AUS: AKTIV (Halt)“, nach dem Lösen
„NOT-AUS: frei“. Erste Raumfahrt „Mission: läuft (running)“; in den Zeilen
„Fahrbefehle je s (alle/≠0)“ hat `/cmd_vel_nav_raw` Befehle ungleich null,
`/cmd_vel_nav` und `/cmd_vel` nur null (`…/0`; das Fahrtor sperrt ohne
Antrieb); „Empfänger /cmd_vel: 0“; Ende „Mission: fehlgeschlagen (failed)“.
Zweite Raumfahrt nach dem NOT-AUS „Mission: abgebrochen (canceled)“ mit
„NOT-AUS: Raumfahrt beendet.“; nach dem Lösen keine neue Mission und keine
Befehle ungleich null.

## Schritt 8 – Kollisionsmonitor mit dem Laser (Nachricht D)

Nur wenn `/cmd_vel` keinen Abnehmer hat:

```bash
source ~/roboter_worktrees/k6b.env; ros2 topic info /cmd_vel | tee "$SH_PR/k6b/cmd_vel_info.txt"
```

Erwartet: `Subscription count: 0`. Sonst: kein Testbefehl, Schritt 10.

**D:** „Letzter Test: Bitte stell dich direkt vor Amadeus, die Knie höchstens
eine Handbreit vor seiner Vorderkante, und bleib dort stehen, bis ich
‚weiter‘ schreibe. Amadeus fährt nicht.“

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
( timeout 12 ros2 topic pub -r 10 /cmd_vel_smoothed geometry_msgs/msg/Twist "{linear: {x: 0.05}}" > /dev/null 2>&1 & )
python3 tools/kartierung/raumauftrag.py --beobachten 10 --ohne-antrieb | tee "$D/monitor_davor.txt"
grep -c "StopVorne" "$D/raumfahrt.log"
```

Dann: „weiter – bitte mindestens einen Meter zur Seite gehen.“ Nach 5 s:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
( timeout 12 ros2 topic pub -r 10 /cmd_vel_smoothed geometry_msgs/msg/Twist "{linear: {x: 0.05}}" > /dev/null 2>&1 & )
python3 tools/kartierung/raumauftrag.py --beobachten 10 --ohne-antrieb | tee "$D/monitor_frei.txt"
```

Erwartet: mit Christopher davor auf `/cmd_vel` nur null (`…/0`) und im Log die Zeile
„Robot to stop due to StopVorne polygon“; ohne ihn auf `/cmd_vel` ein Teil
der Befehle ungleich null (der Glätter sendet dazwischen weiter Nullen, weil
das Fahrtor ohne Antrieb sperrt). In beiden Fällen `/cmd_vel` ohne Abnehmer.

## Schritt 9 – Zustand am Ende

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | tee "$D/zustand3.txt"; echo "rc=${PIPESTATUS[0]}"
```

## Schritt 10 – Ende (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b"
P=$(cat "$D/raumfahrt.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/raumfahrt.log")"; done
echo "Traceback: $(grep -c Traceback "$D/raumfahrt.log")  ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem SIGINT;
bleibt etwas übrig: berichten.

**E:** „Fertig, danke. Du kannst den Not-Halt wieder drücken. Die Fahrziele
bleiben gespeichert.“

## Bericht

Datei `~/handkartierung_bericht_k6b.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritt 0, Release-Name, `diff` der Umgebungsdatei,
   Build-Ergebnis und Dauer, die Prüfungen aus Schritt 2, `tests.txt`.
2. Christophers Antworten auf A bis E wörtlich.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1.txt`, `zustand2.txt`, `zustand3.txt` ganz**.
4. **`auftrag.txt` ganz**; **`cmd_vel_info.txt`, `monitor_davor.txt`,
   `monitor_frei.txt` ganz**, die Zahl der StopVorne-Zeilen.
5. Schritt 10: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Traceback, ERROR.
6. Alles, was nicht lief oder abwich, und jede Meldung Christophers außer
   der Reihe.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

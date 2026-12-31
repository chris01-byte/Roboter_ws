# Aktueller Auftrag der Handkartierung: K-6t – Anlernen vorbereiten: neuer Build, Tests unter Humble, Führung am Laserbild im Stand messen, Aufnahme im Stand (ohne Antrieb) – nicht ausgeführt, aufgegangen in K-6u, archiviert

**Festgehalten am 20.12.2026.** Christopher hat am 19.12.2026 entschieden
(KONZEPT 10.38, wörtlich): „Anlernen am Roboter“. Dies ist der Schritt
davor: Er läuft auf dem **Jetson**, **ohne Antrieb** (nichts kann fahren),
mit **neuem Build**. Er wird aktiv, sobald Christopher ihn übergibt.

**Warum es ihn gibt:** In der Cloud sind die angelernte Durchfahrt (Stufen
D-1 und D-2a, KONZEPT 2.41 und 2.42), die Aufnahme beim Anlernen, die
Vorschau des Schutzes und eine Messung im Stand gebaut (KONZEPT 2.43). Am
Roboter ist davon nichts gelaufen. Bevor jemand eine Durchfahrt anlernt,
muss feststehen:

1. Baut der Stand unter Humble, und laufen seine Tests?
2. Startet die Raumfahrt mit Einparken noch (der Baum wählt jetzt den
   Regler, der Regler-Server hat zwei Regler)?
3. **Wie ruhig ist die Führung am Laserbild mit dem echten Laser?** In der
   Simulation lag Amadeus damit 0,1 bis 0,5 cm neben dem angelernten Weg.
   Gemessen wird im Stand an drei Stellen: im Labor, im Flur vor der
   Küchentür, im Flur vor der Badtür.
4. Läuft die Aufnahme am Roboter (Dienste, Karte, Standort, Laser)?

**Was dabei passiert:** Amadeus fährt nicht. Christopher schiebt ihn
dreimal an eine Stelle, **immer nur, wenn nichts läuft**; der Agent startet
jeweils ohne Antrieb, misst etwa eine halbe Minute und beendet den Start.
Zusammen etwa 30 bis 40 Minuten, davon der Build etwa 10.

**Nicht-Ziele:** keine Fahrt, kein Antrieb, kein Anlernen (dafür fehlt der
Anlern-Start, und die Handfahrt braucht eine eigene Freigabe), keine
Änderung an Code, Parametern oder Karte.

**Rückfall:** Das Release `k6q-20261218_2332` mit `k6q.env` bleibt
unverändert liegen; dieser Auftrag legt daneben `k6t-<STAMP>` und `k6t.env`
an und überschreibt nichts.

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub`, kein `ros2 topic echo`,
  kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, kein
  `raumauftrag.py`, kein App-Betrieb, kein `systemctl start/stop`, kein
  `colcon` außer dem Build in Schritt 2, kein `ros2 service call` außer den
  drei in Schritt 6. **Nie `--antrieb`.**
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist; nichts
  weglassen, nichts ergänzen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände, Streuungen und Zählwerte
  dürfen hinein. Die Ausgabe von `laserbild_messen.py` enthält nur
  Streuungen und Anteile und kommt **ganz** in den Bericht.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 7)
  und an die geprüfte Aufnahme (Schritt 6); kein `pkill -f`, kein
  `killall`, kein `kill -9`, nie an die Prozessgruppe.
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Amadeus wird nur bewegt, wenn nichts läuft** (nach „Nichts läuft.“ in
  Schritt 7). Während ein Start läuft, steht er.
- **Nachrichten an Christopher** nur diese, im Wortlaut: S, A, B, C, E
  (unten) und Rückfragen in den Fällen dieser Regeln und Schritte. Nach S,
  A, B, C und jeder Rückfrage auf seine Antwort warten; nach E nicht. Seine
  Antworten wörtlich mit der Uhrzeit (`date +%T`) in den Bericht.
- **Schreibt Christopher „Stopp“:** sofort Schritt 7 für einen laufenden
  Start, dann Bericht, Ende.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6q-20261218_2332 ~/roboter_worktrees/k6q.env \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6t.env ~/.local/share/amadeus/releases/k6t-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
python3 -c "import scipy, numpy; from scipy.spatial import cKDTree; print('scipy', scipy.__version__, 'numpy', numpy.__version__)"; echo "scipy_rc=$?"
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle drei Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; mindestens **10** GB frei;
`git status` gibt nichts aus; eine Zeile „scipy … numpy …“ und `scipy_rc=0`.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt ein Pfad, steht eine Zeile „GIBT ES SCHON“ da, oder zeigt
  `git status` etwas: berichten, Christopher fragen, ohne seine Antwort
  nichts bauen, nichts starten.
- Weniger als 10 GB frei: berichten, Ende.
- **`scipy_rc` ist nicht 0** (das Laserbild braucht `scipy`): an Christopher
  **S:** „Auf dem Jetson fehlt das Python-Paket scipy; die Führung am
  Laserbild braucht es. Bitte in einem Terminal am Jetson ausführen:
  `sudo apt-get install -y python3-scipy` und mir ‚installiert‘ schreiben.“
  Nach seiner Antwort die letzte Zeile des Blocks noch einmal; bleibt
  `scipy_rc` ungleich 0: berichten, Ende.

## Schritt 1 – Stand holen

Diesen Auftrag zuerst aus dem geholten Stand lesen, ohne die Arbeitskopie
zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6t.md && head -n 1 /tmp/auftrag_k6t.md
```

Erwartet: die Überschrift dieses Auftrags (K-6t). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6q: $(git diff --name-only 3e3faff HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -cF "'durchfahrt_aufnahme = '" src/robot_navigation/setup.py
grep -cF 'controller_plugins: ["FollowPath", "Durchfahrt"]' src/robot_bringup/config/nav2_einparken.yaml
grep -c "ControllerSelector" src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml
ls src/robot_navigation/robot_navigation/durchfahrt.py src/robot_navigation/robot_navigation/laserbild.py \
  src/robot_navigation/robot_navigation/durchfahrt_aufnahme.py tools/kartierung/laserbild_messen.py
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6q: mission_manager robot_bringup
robot_navigation“, dreimal `1` und die vier Dateien. Jede Abweichung:
nichts bauen, nichts starten, berichten, Ende.

## Schritt 2 – Neues Release und Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6t-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6t.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6q.env ~/roboter_worktrees/k6t.env && echo angelegt
```

In `~/roboter_worktrees/k6t.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6t-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6t.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6q.env ~/roboter_worktrees/k6t.env
mkdir -p "$SH_PR/k6t"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6t-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6t.env`.**

Build (wie in K-6q, dieselben 14 Pakete, einige Minuten):

```bash
source ~/roboter_worktrees/k6t.env && cd "$SH_SRC" && \
export MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 && \
SECONDS=0 && colcon --log-base "$SH_REL/product-log" build --executor sequential \
  --base-paths src/amadeus_map_identity src/base_hardware src/robot_interfaces \
    src/bt_orchestrator src/mission_manager src/robot_state_estimation src/explore \
    src/robot_navigation src/robot_map_manager src/vl53_near_field \
    src/safety_monitor src/amadeus_lidar_bringup src/robot_bringup src/semantic_map_manager \
  --build-base "$SH_REL/product-build" --install-base "$SH_REL/product-install" \
  --cmake-args \
    -Dbehaviortree_cpp_DIR=$HOME/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON \
  2>&1 | tee "$SH_PR/k6t/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6t.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.einparken robot_navigation.haltepunkt \
    robot_navigation.durchfahrt robot_navigation.laserbild robot_navigation.tuerweg_planer \
    robot_navigation.durchfahrt_aufnahme mission_manager.mission_manager_node; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/config/nav2_raumfahrt.yaml \
    robot_bringup/config/nav2_einparken.yaml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen_einparken.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
ls "$I/robot_navigation/lib/robot_navigation/tuerweg_planer" "$I/robot_navigation/lib/robot_navigation/durchfahrt_aufnahme" | sed "s|$I/||"
```

Erwartet: `rc=0`; `25` (wie in K-6q); acht Zeilen „gleich, im Release: …“,
vier Zeilen „gleich: …“ und die zwei Zeilen
`robot_navigation/lib/robot_navigation/tuerweg_planer` und
`…/durchfahrt_aufnahme`. Jede Abweichung, ein Build-Fehler oder ein
fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 3 – Tests unter Humble (nach dem Build)

**3a – Bestand** (Fahrtor, Freikommen aus, Startverträge, Prüfwerkzeug):

```bash
source ~/roboter_worktrees/k6t.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_hwt_freigabe_raumfahrt.py src/robot_navigation/test/test_hwt601_gate_integration.py \
  src/robot_navigation/test/test_hwt601_gate_source_callbacks.py \
  src/robot_navigation/test/test_referenz_stand_navigation.py src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/robot_navigation/test/test_umsehen_tor.py src/robot_navigation/test/test_freikommen_tor.py \
  src/robot_navigation/test/test_freikommen_gebogen_tor.py \
  src/robot_navigation/test/test_freikommen_gleichlauf.py src/robot_navigation/test/test_freikommen_knoten.py \
  src/mission_manager/test/test_freikommen_meldung.py src/mission_manager/test/test_baum_freikommen.py \
  src/mission_manager/test/test_freikommen_waechter.py src/mission_manager/test/test_referenz_stand_missionsdienst.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py src/mission_manager/test/test_weg_versperrt.py \
  src/robot_bringup/test/test_raumfahrt_wiederfinden_contract.py src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_freikommen_contract.py src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6t/tests_pakete.txt"
```

Erwartet: keine Fehlschläge. Schlägt etwas fehl: Ausgabe ganz in den
Bericht, nichts starten, Ende.

**3b – Einparken, Haltepunkt, Durchfahrt, Laserbild, Aufnahme** (die
letzten vier zum ersten Mal unter Humble; dauert einige Minuten, drei der
Dateien starten echte Knoten):

```bash
source ~/roboter_worktrees/k6t.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_tuerweg.py src/robot_navigation/test/test_tuerweg_planer.py \
  src/robot_navigation/test/test_einparken.py src/robot_navigation/test/test_haltepunkt.py \
  src/robot_navigation/test/test_durchfahrt.py src/robot_navigation/test/test_laserbild.py \
  src/robot_navigation/test/test_einparken_knoten.py src/robot_navigation/test/test_durchfahrt_aufnahme.py \
  src/mission_manager/test/test_baum_einparken.py src/robot_bringup/test/test_raumfahrt_einparken_contract.py \
  tools/kartierung/test_raumfahrt_pruefen_einparken.py tools/kartierung/test_einparken_start.py \
  tools/kartierung/test_laserbild_messen.py \
  2>&1 | tail -25 | tee "$SH_PR/k6t/tests_durchfahrt.txt"
```

Erwartet: keine Fehlschläge; genau ein Test steht als `xfailed` da (eine
bekannte Grenze der Führung, KONZEPT 2.43). Schlägt etwas fehl: Ausgabe
ganz in den Bericht, dann **denselben Block einmal wiederholen** mit
`tests_durchfahrt2.txt` (die Knotentests hängen an der Rechenzeit). Schlägt
beim zweiten Mal wieder etwas fehl: auch diese Ausgabe ganz in den Bericht,
nichts starten, Ende.

## Schritt 4 – Vorbereitung (Nachricht A)

**A:** „Heute fährt Amadeus nicht, der Antrieb bleibt aus. Ich prüfe den
neuen Stand für das Anlernen von Durchfahrten und messe an drei Stellen im
Stand, wie ruhig er sich am Laser ausrichtet. Dafür schiebst du ihn dreimal
an eine Stelle – **immer nur, wenn ich dich darum bitte** (dann läuft
nichts). An jeder Stelle steht er etwa zwei bis drei Minuten; bitte in
dieser Zeit nicht berühren, und es soll niemand durchs Bild des Lasers
gehen (etwa 75 cm Höhe, 3 m rundum). **Jetzt bitte Stelle 1:** Amadeus in
die **Mitte des Labors**, Blick in den Raum, rundum mindestens 60 cm frei.
Die Türen zu Küche und Bad bitte **ganz** öffnen und so lassen, wie sie beim
Fahren stehen. Schreib ‚steht‘, wenn er steht.“

Auf seine Antwort warten.

## Schritt 5 – Start ohne Antrieb, Zustand und Messung

Dieser Schritt und Schritt 7 laufen **dreimal**: mit `N=1` (Labor, dazu
Schritt 6), `N=2` (Flur vor der Küchentür) und `N=3` (Flur vor der Badtür).
`N` steht in der ersten Zeile jedes Blocks.

```bash
N=1
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6t.env
D="$SH_PR/k6t/stelle$N"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf --einparken | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf --einparken \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 75
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 14
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/raumfahrt.log")"
echo "Regler FollowPath: $(grep -c 'Created controller : FollowPath' "$D/raumfahrt.log"); Regler Durchfahrt: $(grep -c 'Created controller : Durchfahrt' "$D/raumfahrt.log")"
grep -E "Controller Server has .* controllers available" "$D/raumfahrt.log" | sed -E 's/^.*\]: //' | head -n 1
echo "Baum nicht ladbar: $(grep -c -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/raumfahrt.log")"
grep -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/^.*\]: //" | cut -c1-200 | head -n 4
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf --einparken | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^Wiederfinden \(|^Wächter|^HWT-Prüfung|^Startplatz|^Umfahren|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | sed 's/; /\n    /g'
```

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“ und nennt
„Einparken: verlangt (…)“; `start.txt` nennt keinen Start mit Antrieb;
keine Fehlerzeile; „Meldung Einparken-Knoten: 1“; **„Regler FollowPath: 1;
Regler Durchfahrt: 1“** und eine Zeile „Controller Server has …
controllers available.“, die „FollowPath Durchfahrt“ nennt; **„Baum nicht
ladbar: 0“**; in `zustand.txt` „Einparken an: …“.

- **„VOR DEM START“ nicht frei, ein Start mit Antrieb, „Regler Durchfahrt:
  0“ oder „Baum nicht ladbar“ größer als 0:** die Zeilen in den Bericht,
  Schritt 7, dann Bericht, Ende (das ist der wichtigste Befund dieses
  Auftrags; nichts umgehen).
- **Letzte Zeile „BEREIT (ohne Antrieb)“:** weiter.
- **„NICHT BEREIT“:** nach 30 s nur die letzten zwei Zeilen des Blocks
  einmal wiederholen (mit `zustand_b.txt` statt `zustand.txt`; nie den Start
  noch einmal). Bleibt es „NICHT BEREIT“: die Gründe wörtlich in den
  Bericht. Mit `N=1` und dem ersten Grund „HWT-Prüfung nicht bereit (…)“:
  Schritt 7, dann fragen „Ist der Not-Halt am Roboter gelöst?“, auf Antwort
  warten und Schritt 5 mit `N=1` einmal ganz wiederholen (vorher die Dateien
  nach `$D/start1/` verschieben). **Sonst trotzdem messen** (im Flur findet
  sich Amadeus im Stand nicht immer; auch das ist ein Befund), aber
  Schritt 6 entfällt, wenn es mit `N=1` nicht BEREIT ist.

Messung (liest nur; etwa 40 s):

```bash
N=1
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6t.env; D="$SH_PR/k6t/stelle$N"
python3 tools/kartierung/laserbild_messen.py --dauer 30 --ausgabe "$D/laserbild.json" 2>&1 | tee "$D/laserbild.txt"; echo "rc=${PIPESTATUS[0]}"
```

Die Ausgabe kommt **ganz** in den Bericht (Frage 3). Steht dort „UNGÜLTIG:
Amadeus hat sich während der Messung bewegt“, den Block einmal wiederholen
(mit `laserbild_b.json` und `laserbild_b.txt`). Jedes andere Ergebnis gilt,
auch „UNGÜLTIG“ mit einem anderen Grund.

## Schritt 6 – Aufnahme im Stand (nur mit `N=1`, nur wenn BEREIT)

Die Aufnahme hört nur zu und hat keinen Ausgang für Fahrbefehle. Sie
schreibt hier in den Prüfordner, nicht in die Ablage der Wohnung.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6t.env; D="$SH_PR/k6t/stelle1"
nohup env --default-signal=INT ros2 run robot_navigation durchfahrt_aufnahme --ros-args -p kennung:=probe -p name:=Probe \
  -p durchfahrten_ordner:="$D/durchfahrten" > "$D/aufnahme.log" 2>&1 < /dev/null &
echo $! > "$D/aufnahme.pid"; sleep 8
grep -c "Aufnahme einer Durchfahrt bereit" "$D/aufnahme.log"
ros2 service call /durchfahrt_aufnahme/fertig std_srvs/srv/Trigger 2>&1 | tail -n 1 | tee "$D/dienst1.txt"
ros2 service call /durchfahrt_aufnahme/beginnen std_srvs/srv/Trigger 2>&1 | tail -n 1 | tee "$D/dienst2.txt"
sleep 5
ros2 service call /durchfahrt_aufnahme/fertig std_srvs/srv/Trigger 2>&1 | tail -n 1 | tee "$D/dienst3.txt"
ls "$D/durchfahrten" 2>/dev/null | wc -l
P=$(cat "$D/aufnahme.pid")
for Q in $(pgrep -P "$P") "$P"; do
  if tr '\0' ' ' < "/proc/$Q/cmdline" 2>/dev/null | grep -q 'durchfahrt_aufnahme'; then kill -INT "$Q"; echo "SIGINT an $Q"; break; fi
done
sleep 5; grep -c Traceback "$D/aufnahme.log"
```

Erwartet: `1`; in `dienst1.txt` „success=False“ und „Es läuft keine
Aufnahme.“; in `dienst2.txt` **„success=True“ und „Aufnahme läuft. Langsam
hindurchfahren.“**; in `dienst3.txt` „success=False“ und „Nicht
gespeichert: Amadeus wurde nicht bewegt.“; `0` (nichts gespeichert); eine
Zeile „SIGINT an …“; `0` Tracebacks. Die drei Antworten wörtlich in den
Bericht (Frage 4). Lehnt `beginnen` ab, ist der genannte Grund der Befund
(etwa „Der Standort ist nicht sicher“); nichts wiederholen. Steht keine
Zeile „SIGINT an …“ da: berichten, Christopher fragen.

## Schritt 7 – Start beenden

```bash
N=1
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6t.env; D="$SH_PR/k6t/stelle$N"
P=$(cat "$D/raumfahrt.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
echo "Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
grep -E "^\[(localization_guard|tuerweg_planer)-[0-9]+\]" "$D/raumfahrt.log" | grep -A 40 "Traceback" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 | tee "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, dann „Nichts läuft.“ (sonst `--laeuft` alle 15 s
bis 90 s nach dem SIGINT; bleibt etwas übrig: berichten, nichts mehr
starten, Ende). Der Text eines Tracebacks kommt ganz in den Bericht; ein
Traceback beim Beenden ist kein Grund zum Aufhören.

Danach, **erst nach „Nichts läuft.“**:

- nach `N=1` an Christopher **B:** „Stelle 1 ist gemessen, jetzt läuft
  nichts. **Bitte Stelle 2:** Amadeus in den **Flur vor die Küchentür**,
  etwa einen Meter davor, **so wie du mit der Fernbedienung in die Küche
  einfahren würdest** (Blick zur Tür, wenn dort Platz ist; sonst Blick den
  Flur entlang), rundum eine Handbreit frei. Schreib ‚steht‘.“ Nach seiner
  Antwort Schritt 5 mit `N=2`, dann Schritt 7 mit `N=2`.
- nach `N=2` an Christopher **C:** „Stelle 2 ist gemessen, jetzt läuft
  nichts. **Bitte Stelle 3:** dasselbe im **Flur vor der Badtür**, etwa
  einen Meter davor. Schreib ‚steht‘.“ Nach seiner Antwort Schritt 5 mit
  `N=3`, dann Schritt 7 mit `N=3`.
- nach `N=3` an Christopher **E:** „Fertig, es läuft nichts mehr. Du kannst
  Amadeus wieder hinstellen, wo du magst. Den Bericht schreibe ich jetzt.“

## Bericht

Kurz, in dieser Reihenfolge, ohne Koordinaten:

1. **Build und Tests:** Commit (`git rev-parse HEAD`), Name des Releases,
   Dauer des Builds, die letzten Zeilen von `tests_pakete.txt` und
   `tests_durchfahrt.txt` (und der Wiederholung, falls es eine gab),
   Version von scipy und numpy.
2. **Start mit Einparken unter Humble:** je Stelle die Zeilen „Meldung
   Einparken-Knoten“, „Regler …“, „Controller Server has …“, „Baum nicht
   ladbar“ und die letzte Zeile von `zustand.txt` (bei „NICHT BEREIT“ die
   Gründe wörtlich).
3. **Messung im Stand:** je Stelle `laserbild.txt` **ganz**.
4. **Aufnahme:** `dienst1.txt`, `dienst2.txt`, `dienst3.txt` wörtlich, die
   Zahl der gespeicherten Dateien, Tracebacks.
5. **Auffälliges:** Fehlerzeilen, Tracebacks, Rückfragen und Christophers
   Antworten mit Uhrzeit.

## Ende

Es läuft nichts mehr. Das Release `k6t-<STAMP>` und `k6t.env` bleiben
liegen; `k6q` bleibt unverändert. Kein weiterer Start, keine Fahrt. Den
Bericht gibt Christopher in die Cloud; dort wird entschieden, wie es
weitergeht (KONZEPT 10.38).

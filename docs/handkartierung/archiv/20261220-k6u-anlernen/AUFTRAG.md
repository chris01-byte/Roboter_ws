# Aktueller Auftrag der Handkartierung: K-6u – Durchfahrten anlernen: neuer Build, Prüfung im Stand, dann Anlernen mit dem Controller an Labor-, Küchen- und Badtür (mit Antrieb, freigegeben am 20.12.2026) – dreimal begonnen, abgelöst durch K-6v, archiviert

**Festgehalten am 20.12.2026.** Christopher hat entschieden (KONZEPT 10.38,
wörtlich): „Anlernen am Roboter“. Den Bereich und die Bedingungen für die
Handfahrt hat er am 20.12.2026 freigegeben (KONZEPT 10.39, wörtlich:
„bedingungen passen, schreibe die Prompts jetzt“):

- **Bereich:** Laborwohnung, nur Labor, Flur, Küche und Bad; zuerst an der
  breiteren Labortür, erst danach Küche und Bad.
- **Nur Christopher fährt**, mit dem Controller in der Hand; der
  Funk-Not-Halt ist in seiner Reichweite.
- **Höchstens 0,12 m/s** (der Start lässt nicht mehr zu: Schnellgang wie
  normaler Gang).
- **Niemand sonst** auf dem Weg.
- **Der Agent liest die ganze Zeit mit** und sendet nie Fahrbefehle.

Der Auftrag läuft auf dem **Jetson**, mit **neuem Build**, zuerst **ohne
Antrieb**, dann **mit Antrieb**. Er enthält alles aus K-6t (nicht
ausgeführt, archiviert): Build, Tests unter Humble, Raumfahrt-Start mit
Einparken, Messung der Führung am Laserbild im Stand, Aufnahme im Stand.

**Warum es ihn gibt:** In der Cloud sind die angelernte Durchfahrt (Stufen
D-1, D-2a), die Aufnahme, die Vorschau des Schutzes und der Anlern-Start
gebaut (KONZEPT 2.41 bis 2.44). In der Simulation lief einmal die ganze
Kette: anlernen, speichern, selbst fahren. Am Roboter ist nichts davon
gelaufen. Heute fährt Christopher die schwierigen Stellen einmal vor, und
Amadeus speichert sie. **Selbst fährt Amadeus heute nicht** (keine
Raumfahrt mit Antrieb).

**Was beim Anlernen läuft:** Der Anlern-Start (`start_anlernen.sh`) startet
Laser, Kreisel, Radsensoren, Antrieb, die gespeicherte Karte, die Ortung
(AMCL, Wächter, Vollscan) und die Aufnahme; der Controller fährt **direkt**
an den Antrieb, wie in der Kartiersitzung. **Kein Nav2, kein Fahrtor, kein
Kollisionsmonitor, keine Nahbereichssensoren: Nichts bremst von selbst.
Christopher mit dem Controller ist die Sicherung.** Stick loslassen hält an.

**Nicht-Ziele:** keine Raumfahrt mit Antrieb, keine Fahrt auf einem
angelernten Weg, keine Änderung an Code, Parametern oder Karte.

**Erster Versuch (20.12.2026, 11:38):** in Schritt 1 richtig beendet, weil
die Zählung von `ControllerSelector` 2 statt 1 ergab. Der Fehler lag im
Auftrag: Das Wort steht im Baum einmal im Kommentar und einmal als Knoten.
Die Zeile zählt jetzt nur den Knoten (`<ControllerSelector `). Sonst ist der
Auftrag unverändert; nichts wurde gebaut oder gestartet.

**Zweiter Versuch (20.12.2026, 11:54 bis 12:30):** Build und Tests unter
Humble bestanden (1808 und 347 bestanden, 1 erwartet fehlgeschlagen), die
Raumfahrt mit Einparken ohne Antrieb war bereit (beide Regler, Baum
ladbar). Der Anlern-Start ohne Antrieb blieb „NICHT BEREIT: die Aufnahme
hat keine Karte gebunden“, und der Agent hörte richtig auf. Ursache (in der
Cloud nachgestellt): Die Aufnahme meldete ihren Stand nur beim Start und bei
Aufnahmen; die Karte kam danach, die Meldung „keine Karte“ blieb stehen. Die
Aufnahme meldet jetzt neu, sobald die Karte da ist. Darum ein neuer Build in
ein neues Release `k6u3-<STAMP>` mit `k6u3.env`; Release
`k6u-20261220_1154` und `k6u.env` aus dem zweiten Versuch bleiben
unverändert liegen. Sonst ist der Auftrag unverändert.

**Rückfall:** Das Release `k6q-20261218_2332` mit `k6q.env` bleibt
unverändert liegen; dieser Auftrag legt daneben `k6u3-<STAMP>` und `k6u3.env`
an. Gespeicherte Durchfahrten liegen in `~/.local/share/amadeus/durchfahrten/`
(eine Datei je Karte) und wirken nur mit `--einparken`.

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub`, kein `ros2 topic echo`,
  kein `ros2 param set`, kein `ros2 service call`, kein `ros2 action
  send_goal`, kein `ros2 bag`, kein `raumauftrag.py`, kein App-Betrieb,
  kein `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 2.
  **`--antrieb` nur in Schritt 7.**
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist; nichts
  weglassen, nichts ergänzen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände, Streuungen und Zählwerte
  dürfen hinein. Die Ausgaben von `anlernen.py` und `laserbild_messen.py`
  enthalten keine Koordinaten und kommen wie verlangt in den Bericht. Die
  Dateien unter `~/.local/share/amadeus/durchfahrten/` werden nie geöffnet,
  kopiert oder angezeigt.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt S);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe.
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Amadeus wird nie von Hand geschoben, solange ein Start läuft.** Ohne
  Antrieb wird er nur bewegt, wenn nichts läuft; mit Antrieb fährt nur
  Christopher mit dem Controller.
- **Nachrichten an Christopher** nur diese, im Wortlaut: S, A, C, D, P, R,
  N, Z, L, E, X (unten) und Rückfragen in den Fällen dieser Regeln und
  Schritte. Nach jeder außer E und X auf seine Antwort warten. Seine
  Antworten wörtlich mit der Uhrzeit (`date +%T`) in den Bericht.
- **Abbruch X** (danach sofort Schritt S, ohne auf Antwort zu warten):
  „Bitte sofort den Funk-Not-Halt drücken und den Controller loslassen.“ –
  wenn Christopher meldet, dass Amadeus etwas berührt, fährt, ohne dass er
  den Stick bewegt, nach dem Loslassen weiterrollt oder jemand in den Weg
  tritt; oder wenn eine Zustandsausgabe „fremder Sender“ enthält. Danach
  keine Fahrt mehr in diesem Auftrag; weiter mit dem Bericht.
- **Schreibt Christopher „Stopp“:** kein X, sofort Schritt S für den
  laufenden Start, dann Bericht, Ende.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6q-20261218_2332 ~/roboter_worktrees/k6q.env \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6u3.env ~/.local/share/amadeus/releases/k6u3-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
ls ~/.local/share/amadeus/durchfahrten 2>/dev/null | wc -l
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
python3 -c "import scipy, numpy; from scipy.spatial import cKDTree; print('scipy', scipy.__version__, 'numpy', numpy.__version__)"; echo "scipy_rc=$?"
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle drei Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; die Zahl der vorhandenen
Durchfahrten-Dateien (vermutlich `0`, nur in den Bericht); mindestens
**10** GB frei; `git status` gibt nichts aus; eine Zeile „scipy … numpy …“
und `scipy_rc=0`.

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
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6u.md && head -n 1 /tmp/auftrag_k6u.md
```

Erwartet: die Überschrift dieses Auftrags (K-6u). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Pakete seit dem Build von K-6q: $(git diff --name-only 3e3faff HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
grep -cF "'durchfahrt_aufnahme = '" src/robot_navigation/setup.py
grep -cF 'controller_plugins: ["FollowPath", "Durchfahrt"]' src/robot_bringup/config/nav2_einparken.yaml
grep -c "<ControllerSelector " src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml
grep -cF "STUFE = 'pruefen'" src/robot_bringup/launch/anlernen.launch.py
grep -cF "Karte empfangen, aber ihr Fingerabdruck" src/robot_navigation/robot_navigation/durchfahrt_aufnahme.py
ls src/robot_navigation/robot_navigation/durchfahrt.py src/robot_navigation/robot_navigation/laserbild.py \
  src/robot_navigation/robot_navigation/durchfahrt_aufnahme.py tools/kartierung/laserbild_messen.py \
  tools/kartierung/anlernen.py tools/kartierung/start_anlernen.sh
python3 -c "
import sys; sys.path.insert(0, 'tools/kartierung')
import raumfahrt_pruefen as rf
print('Freigabe im Auftrag:', rf.auftrag_gruende(rf.auftrag_titel()) or 'in Ordnung')"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Pakete seit dem Build von K-6q: mission_manager robot_bringup
robot_navigation“, fünfmal `1`, die sechs Dateien und „Freigabe im
Auftrag: in Ordnung“. Jede Abweichung: nichts bauen, nichts starten,
berichten, Ende. (Steht dort statt „in Ordnung“ ein Grund mit dem Datum,
geht die Uhr des Jetson falsch oder die Freigabe ist älter als 14 Tage:
berichten, Ende.)

## Schritt 2 – Neues Release und Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6u3-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6u3.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6q.env ~/roboter_worktrees/k6u3.env && echo angelegt
```

In `~/roboter_worktrees/k6u3.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6u3-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6u3.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6q.env ~/roboter_worktrees/k6u3.env
mkdir -p "$SH_PR/k6u"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6u3-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6u3.env`.**

Build (wie in K-6q, dieselben 14 Pakete, einige Minuten):

```bash
source ~/roboter_worktrees/k6u3.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6u/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht:

```bash
source ~/roboter_worktrees/k6u3.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.cmd_vel_mission_gate robot_navigation.einparken robot_navigation.haltepunkt \
    robot_navigation.durchfahrt robot_navigation.laserbild robot_navigation.tuerweg_planer \
    robot_navigation.durchfahrt_aufnahme robot_navigation.localization_guard \
    mission_manager.mission_manager_node; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/launch/raumfahrt_kern.launch.py robot_bringup/launch/anlernen.launch.py \
    robot_bringup/config/nav2_einparken.yaml robot_bringup/config/teleop_joy.yaml \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
ls "$I/robot_navigation/lib/robot_navigation/tuerweg_planer" "$I/robot_navigation/lib/robot_navigation/durchfahrt_aufnahme" | sed "s|$I/||"
```

Erwartet: `rc=0`; `25` (wie in K-6q); neun Zeilen „gleich, im Release: …“,
fünf Zeilen „gleich: …“ und die zwei Zeilen
`robot_navigation/lib/robot_navigation/tuerweg_planer` und
`…/durchfahrt_aufnahme`. Jede Abweichung, ein Build-Fehler oder ein
fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 3 – Tests unter Humble (nach dem Build)

**3a – Bestand** (Fahrtor, Freikommen aus, Startverträge, Prüfwerkzeug):

```bash
source ~/roboter_worktrees/k6u3.env && cd "$SH_SRC" && \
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
  tools/kartierung/test_karte_ansehen_pruefen.py tools/kartierung/test_kartiersitzung.py \
  2>&1 | tail -5 | tee "$SH_PR/k6u/tests_pakete.txt"
```

Erwartet: keine Fehlschläge. Schlägt etwas fehl: Ausgabe ganz in den
Bericht, nichts starten, Ende.

**3b – Einparken, Durchfahrt, Laserbild, Aufnahme, Anlern-Start** (die
meisten zum ersten Mal unter Humble; dauert einige Minuten, drei der
Dateien starten echte Knoten):

```bash
source ~/roboter_worktrees/k6u3.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_tuerweg.py src/robot_navigation/test/test_tuerweg_planer.py \
  src/robot_navigation/test/test_einparken.py src/robot_navigation/test/test_haltepunkt.py \
  src/robot_navigation/test/test_durchfahrt.py src/robot_navigation/test/test_laserbild.py \
  src/robot_navigation/test/test_einparken_knoten.py src/robot_navigation/test/test_durchfahrt_aufnahme.py \
  src/mission_manager/test/test_baum_einparken.py src/robot_bringup/test/test_raumfahrt_einparken_contract.py \
  src/robot_bringup/test/test_anlernen_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen_einparken.py tools/kartierung/test_einparken_start.py \
  tools/kartierung/test_laserbild_messen.py tools/kartierung/test_anlernen.py \
  2>&1 | tail -25 | tee "$SH_PR/k6u/tests_durchfahrt.txt"
```

Erwartet: keine Fehlschläge; genau ein Test steht als `xfailed` da (eine
bekannte Grenze der Führung, KONZEPT 2.43). Schlägt etwas fehl: Ausgabe
ganz in den Bericht, dann **denselben Block einmal wiederholen** mit
`tests_durchfahrt2.txt` (die Knotentests hängen an der Rechenzeit). Schlägt
beim zweiten Mal wieder etwas fehl: auch diese Ausgabe ganz in den Bericht,
nichts starten, Ende.

## Schritt 4 – Vorbereitung (Nachricht A)

**A:** „Heute lernen wir Durchfahrten an. Zuerst prüfe ich den neuen Stand
ohne Antrieb (Amadeus fährt nicht, etwa 10 Minuten). Danach startest du mit
dem Controller: Du fährst Amadeus durch die Labortür (hin und zurück), dann
durch Küchen- und Badtür, und ich nehme jede Durchfahrt auf. Dabei läuft
kein Kollisionsmonitor, nichts bremst von selbst – wie beim Kartieren bist
du die Sicherung. **Jetzt bitte:** Amadeus in die **Mitte des Labors**,
Blick in den Raum, rundum mindestens 60 cm frei. Die Türen zu Labor, Küche
und Bad **ganz** öffnen und so lassen, wie sie beim Fahren stehen; nichts
Niedriges im Weg; außer dir niemand in Labor, Flur, Küche und Bad. Bis ich
dich bitte, ihn zu fahren, Amadeus bitte nicht berühren. Schreib ‚steht‘,
wenn er steht.“

Auf seine Antwort warten.

## Schritt 5 – Raumfahrt ohne Antrieb mit Einparken (Labor)

Prüft, dass der Baum mit der Wahl des Reglers lädt und der Regler-Server
beide Regler hat (Grundlage für das spätere Fahren auf den angelernten
Wegen).

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
D="$SH_PR/k6u/raumfahrt1"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen --bewegung-scharf --einparken | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf --einparken \
  --fassung "$K" --log "$D/start.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/start.pid"; cat "$D/start.pid"; sleep 75
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 14
grep -E "\[ERROR\]|Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Einparken-Knoten: $(grep -c 'Türweg bereit (einparken)' "$D/start.log")"
echo "Regler FollowPath: $(grep -c 'Created controller : FollowPath' "$D/start.log"); Regler Durchfahrt: $(grep -c 'Created controller : Durchfahrt' "$D/start.log")"
grep -E "Controller Server has .* controllers available" "$D/start.log" | sed -E 's/^.*\]: //' | head -n 1
echo "Baum nicht ladbar: $(grep -c -E 'Error loading XML|Exception when loading BT|BT file not found' "$D/start.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf --einparken | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "^Wiederfinden \(|^HWT-Prüfung|^Startplatz|^Umfahren|^Einparken|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/zustand.txt" | sed 's/; /\n    /g'
```

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“; `start.txt`
nennt keinen Start mit Antrieb; keine Fehlerzeile; „Meldung
Einparken-Knoten: 1“; **„Regler FollowPath: 1; Regler Durchfahrt: 1“**,
eine Zeile „Controller Server has … controllers available.“, die
„FollowPath Durchfahrt“ nennt; **„Baum nicht ladbar: 0“**; letzte Zeile von
`zustand.txt` „BEREIT (ohne Antrieb)“ (bei „NICHT BEREIT“ nach 30 s nur die
letzten zwei Zeilen des Blocks einmal, mit `zustand_b.txt`).

Dann Schritt S mit `D="$SH_PR/k6u/raumfahrt1"` und `MUSTER=raumfahrt`.

- **„VOR DEM START“ nicht frei, ein Start mit Antrieb, „Regler Durchfahrt:
  0“ oder „Baum nicht ladbar“ größer als 0:** die Zeilen in den Bericht;
  nach Schritt S **trotzdem weiter mit Schritt 6** (das Anlernen braucht
  Nav2 nicht), aber Schritt 10 entfällt.
- **Bleibt es „NICHT BEREIT“** mit dem ersten Grund „HWT-Prüfung nicht
  bereit (…)“: nach Schritt S fragen „Ist der Not-Halt am Roboter
  gelöst?“, auf Antwort warten, die Dateien nach `$D/start1/` verschieben
  und Schritt 5 einmal ganz wiederholen. Andere Gründe: wörtlich in den
  Bericht, weiter mit Schritt S und Schritt 6.

## Schritt S – Start beenden (wird mehrfach gebraucht)

`D` und `MUSTER` wie im aufrufenden Schritt angegeben (`raumfahrt` oder
`anlernen`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
D="<D>"; MUSTER=<MUSTER>
P=$(cat "$D/start.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q "launch .*$MUSTER.launch.py"; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
echo "Traceback: $(grep -c Traceback "$D/start.log")"
grep -B2 -A30 "Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 45 > "$D/traceback.txt"; wc -l < "$D/traceback.txt"
```

Erwartet: „SIGINT an …“, dann „Nichts läuft.“ (sonst `--laeuft` alle 15 s
bis 90 s nach dem SIGINT; bleibt etwas übrig: berichten, nichts mehr
starten, Ende). Der Text eines Tracebacks (`traceback.txt`) kommt ganz in
den Bericht; ein Traceback beim Beenden ist kein Grund zum Aufhören. Steht
„PID … ist nicht der Start“ da: berichten, Christopher fragen.

## Schritt 6 – Anlern-Start ohne Antrieb (Labor)

Amadeus steht noch in der Mitte des Labors.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
D="$SH_PR/k6u/anlernen_ohne"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
nohup env --default-signal=INT bash tools/kartierung/start_anlernen.sh --steht-still --fassung "$K" \
  --log "$D/start.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/start.pid"; cat "$D/start.pid"; sleep 75
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 12
grep -E "\[ERROR\]|Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
grep -E "Anlernen OHNE Antrieb|Anlernen: Ortung|Aufnahme einer Durchfahrt bereit" "$D/start.log" | sed -E 's/^.*\]: //; s/^\[INFO\] \[launch.user\]: //' | cut -c1-160
python3 tools/kartierung/anlernen.py --zustand --ohne-antrieb | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: in `start.txt` „VOR DEM START: frei“, „Start Anlernen OHNE
Antrieb“ und eine Zeile „PID … (ros2 launch).“; keine Fehlerzeile; die drei
Meldungen „Anlernen OHNE Antrieb …“, „Anlernen: Ortung auf der
gespeicherten Karte, Wiederfinden Stufe pruefen …“ und „Aufnahme einer
Durchfahrt bereit …“; letzte Zeile von `zustand.txt` „BEREIT (ohne
Antrieb)“, die Zeile davor „Aufnahme: bereit, Karte gebunden“.

Bei „NICHT BEREIT“: 30 s warten und nur die letzte Zeile des Blocks einmal
(mit `zustand_b.txt`). Bleibt es „NICHT BEREIT“: Gründe wörtlich in den
Bericht, Schritt S (`MUSTER=anlernen`), dann **Bericht, Ende** (ohne
bereiten Anlern-Start keine Fahrt). Startet er gar nicht (keine Zeile
„PID … (ros2 launch).“): `start.txt` ganz in den Bericht, Ende.

Wenn BEREIT – Messung im Stand (Stelle 1, Labor; liest nur, etwa 40 s) und
Aufnahme im Stand (speichert nichts, weil Amadeus sich nicht bewegt):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env; D="$SH_PR/k6u/anlernen_ohne"
python3 tools/kartierung/laserbild_messen.py --dauer 30 --ausgabe "$D/laserbild_labor.json" 2>&1 | tee "$D/laserbild_labor.txt"; echo "rc=${PIPESTATUS[0]}"
python3 tools/kartierung/anlernen.py --fertig 2>&1 | tail -n 1 | tee "$D/dienst1.txt"
python3 tools/kartierung/anlernen.py --beginnen --kennung probe --name Probe 2>&1 | tail -n 1 | tee "$D/dienst2.txt"
sleep 5
python3 tools/kartierung/anlernen.py --fertig 2>&1 | tail -n 1 | tee "$D/dienst3.txt"
python3 tools/kartierung/anlernen.py --liste 2>&1 | tee "$D/liste.txt"
```

Erwartet: `laserbild_labor.txt` beginnt mit „Messung Laserbild im Stand:
gültig“ (sonst einmal wiederholen mit `laserbild_labor_b`); `dienst1.txt`
„fertig: nein – Es läuft keine Aufnahme.“; `dienst2.txt` „beginnen: ja –
Aufnahme läuft. Langsam hindurchfahren.“; `dienst3.txt` „fertig: nein –
Nicht gespeichert: Amadeus wurde nicht bewegt.“; `liste.txt` mit der Zeile
„Karte 2a35c5c2672e“.

Dann Schritt S mit `D="$SH_PR/k6u/anlernen_ohne"` und `MUSTER=anlernen`.

**Weiter mit Antrieb nur, wenn:** Schritt 6 war BEREIT, `dienst2.txt` sagt
„beginnen: ja“, `dienst3.txt` sagt „Amadeus wurde nicht bewegt“, und nach
Schritt S steht „Nichts läuft.“ Sonst: Bericht, Ende.

## Schritt 7 – Anlern-Start mit Antrieb (Nachricht C)

**C:** „Die Prüfung ohne Antrieb ist bestanden. Jetzt starte ich mit
Antrieb. **Ab dem Start fährt Amadeus nur über deinen Controller, ohne
Kollisionsmonitor – nichts bremst von selbst.** Bitte: Controller in die
Hand (eingeschaltet und mit Amadeus verbunden), Sticks loslassen; Funk-Not-Halt in Reichweite; außer dir niemand in
Labor, Flur, Küche und Bad; Amadeus steht noch in der Mitte des Labors.
Nach dem Start misst der Kreisel etwa eine halbe Minute seinen Nullpunkt –
**bis ich ‚bereit‘ schreibe, den Stick nicht bewegen.** Schreib ‚los‘, wenn
alles so ist.“

Auf „los“ warten. Bei jeder anderen Antwort: nachfragen, was fehlt; ohne
„los“ kein Start mit Antrieb.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
N=1; D="$SH_PR/k6u/anlernen_mit$N"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
nohup env --default-signal=INT bash tools/kartierung/start_anlernen.sh --antrieb --steht-still --fassung "$K" \
  --log "$D/start.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/start.pid"; cat "$D/start.pid"; sleep 75
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 16
grep -E "\[ERROR\]|Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
grep -E "Anlernen MIT Antrieb|Anfahrverhalten|Aufnahme einer Durchfahrt bereit" "$D/start.log" | sed -E 's/^.*\]: //' | cut -c1-160
python3 tools/kartierung/anlernen.py --zustand --mit-antrieb | tee "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
```

(`N=1` beim ersten Start; nach einem Neustart in Schritt 8 `N=2`, dann
`N=3`.)

Erwartet: in `start.txt` „WARNUNG: --antrieb bestromt den Antrieb …“,
„Auftrag: Freigabe mit Antrieb festgehalten“, „VOR DEM START: frei“, „Start
Anlernen MIT Antrieb“ und „PID … (ros2 launch).“; keine Fehlerzeile; im
Protokoll „Anlernen MIT Antrieb …“, eine Zeile „Anfahrverhalten
bestaetigt: …“ und „Aufnahme einer Durchfahrt bereit …“; letzte Zeile von
`zustand.txt` „BEREIT (mit Antrieb: Halt in Reichweite, dann fahren)“.

- **Startet er nicht** (keine Zeile „PID … (ros2 launch).“, etwa „VOR DEM
  START: NICHT FREI“): `start.txt` ganz in den Bericht, an Christopher
  **E** (unten), Ende.
- **„NICHT BEREIT“:** 30 s warten, nur die letzte Zeile des Blocks einmal
  (mit `zustand_b.txt`). Steht dort „fremder Sender“: **X**. Bleibt es aus
  einem anderen Grund „NICHT BEREIT“ (etwa Radsensoren: Not-Halt gelöst?):
  Schritt S (`MUSTER=anlernen`), Gründe wörtlich in den Bericht; beim
  ersten Start mit dem Grund Radsensoren fragen „Ist der Not-Halt am
  Roboter gelöst?“, auf Antwort warten und Schritt 7 einmal mit `N=2`
  wiederholen; sonst **E**, Ende.
- **BEREIT:** an Christopher **D** (unten), dann Schritt 8.

**D:** „Bereit – du kannst fahren. **So bitte fahren:** langsam; vor der
Tür dort einbiegen, wo Platz ist, und dann **gerade und mittig** durch die
Tür; dahinter noch etwa einen halben Meter geradeaus, dann anhalten.
Während einer Aufnahme nicht rückwärts fahren und nicht auf der Stelle
drehen. Zwischen den Stellen fährst du frei (dann nehme ich nichts auf).
Amadeus nie von Hand schieben, immer mit dem Controller. Ich nenne dir jede
Stelle einzeln.“ Dann gleich **P** für die erste Stelle.

## Schritt 8 – Anlernen

Die Stellen, in dieser Reihenfolge (Kennung, Name, wo die Aufnahme beginnt
und endet):

| Nr. | Kennung | Name | Anfang | Ende |
|---|---|---|---|---|
| 1 | `labor_hinaus` | Labor hinaus | im Labor, etwa 1 m vor der Labortür, Blick zur Tür | im Flur, etwa ½ m hinter der Tür |
| 2 | `labor_hinein` | Labor hinein | im Flur vor der Labortür, dort wo Platz zum Einbiegen ist | im Labor, etwa ½ m hinter der Tür |
| 3 | `kueche_hinein` | Küche hinein | im Flur vor der Küchentür, dort wo Platz zum Einbiegen ist | in der Küche, etwa ½ m hinter der Tür (wenn dort Platz ist) |
| 4 | `kueche_hinaus` | Küche hinaus | in der Küche vor der Tür, so weit zurück, wie Platz ist | im Flur, etwa ½ m hinter der Tür |
| 5 | `bad_hinein` | Bad hinein | im Flur vor der Badtür, dort wo Platz zum Einbiegen ist | im Bad, etwa ½ m hinter der Tür (wenn dort Platz ist) |
| 6 | `bad_hinaus` | Bad hinaus | im Bad vor der Tür, so weit zurück, wie Platz ist | im Flur, etwa ½ m hinter der Tür |

**Küche und Bad (Nr. 3 bis 6) nur, wenn an der Labortür (Nr. 1 und 2)
mindestens eine Durchfahrt gespeichert wurde** und nichts berührt wurde;
sonst nach Nr. 2 weiter mit Schritt 9.

Je Stelle:

1. An Christopher **P:** „Stelle Nr. <Nr.>: **<Name>**. Fahr Amadeus bitte
   zum Anfang: <Anfang>. Er soll schon in die Richtung zeigen, in die er
   losfährt. Dann Stick loslassen und ‚steht‘ schreiben.“ (Bei Nr. 3 und
   Nr. 5 dazu: „Hier messe ich vorher eine halbe Minute; bitte nicht
   bewegen, bis ich ‚Aufnahme läuft‘ schreibe.“)
2. Auf „steht“ warten, dann (`NR`, `KENNUNG`, `NAME` und `MESSEN` – `ja`
   nur bei Nr. 3 und Nr. 5, sonst `nein` – einsetzen; `N` wie beim
   laufenden Start; `V` je Aufnahme an dieser Stelle 1, 2, 3):

   ```bash
   cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
   N=1; D="$SH_PR/k6u/anlernen_mit$N"; NR=1; KENNUNG=labor_hinaus; NAME="Labor hinaus"; MESSEN=nein; V=1
   if [ "$MESSEN" = ja ]; then
     python3 tools/kartierung/laserbild_messen.py --dauer 30 --ausgabe "$D/laserbild_$KENNUNG.json" 2>&1 | tee "$D/laserbild_$KENNUNG.txt"; echo "rc=${PIPESTATUS[0]}"
   fi
   python3 tools/kartierung/anlernen.py --zustand --mit-antrieb > "$D/zustand_${NR}_$V.txt" 2>&1; echo "rc=$?"; tail -n 1 "$D/zustand_${NR}_$V.txt"
   grep -E "fremder Sender|Standort " "$D/zustand_${NR}_$V.txt"
   python3 tools/kartierung/anlernen.py --beginnen --kennung "$KENNUNG" --name "$NAME" 2>&1 | tail -n 1 | tee "$D/beginnen_${NR}_$V.txt"
   ```

   - Steht „fremder Sender“ da: **X**.
   - `beginnen_….txt` sagt „beginnen: ja – Aufnahme läuft …“: an
     Christopher „**Aufnahme läuft.** Fahr jetzt langsam hindurch bis
     <Ende> und schreib ‚fertig‘, wenn er steht.“
   - `beginnen_….txt` sagt „beginnen: nein – Der Standort ist nicht sicher
     …“ (oder `zustand` nennt „Standort nicht bestätigt“): 20 s warten und
     den Block einmal mit `V` um eins höher wiederholen (ohne Messung).
     Bleibt es so: an Christopher **L** (unten).
   - Ein anderer Grund: an Christopher wörtlich, was dort steht, und
     fragen, ob er die Stelle überspringen will („weiter“) oder es noch
     einmal versuchen („nochmal“).
3. Auf „fertig“ warten (während des Wartens etwa alle 60 s den Leseblock W
   unten). Schreibt Christopher statt „fertig“ „abbrechen“ oder „nochmal“
   mitten in der Aufnahme: `python3 tools/kartierung/anlernen.py
   --verwerfen` (mit `source …k6u3.env` und `cd` davor), Antwort in den
   Bericht, dann wie bei „nochmal“ unten. Dann:

   ```bash
   cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
   N=1; D="$SH_PR/k6u/anlernen_mit$N"; NR=1; V=1
   python3 tools/kartierung/anlernen.py --fertig 2>&1 | tail -n 1 | tee "$D/fertig_${NR}_$V.txt"
   grep -E "\[ERROR\]|Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-160 | sort | uniq -c | head -n 8
   ```

4. An Christopher **R:** „Ergebnis: <die Antwort aus fertig_….txt
   wörtlich, ohne das Wort ‚fertig:‘>. Schreib ‚weiter‘ für die nächste
   Stelle oder ‚nochmal‘, um diese Stelle noch einmal aufzunehmen.“ Steht
   in der Antwort „nein“ oder „Hinweis:“, dazu: „Ich empfehle ‚nochmal‘:
   <der Satz nach ‚Nicht gespeichert‘ bzw. nach ‚Hinweis:‘>.“
5. „nochmal“: P für dieselbe Stelle, `V` um eins höher; **höchstens drei
   Aufnahmen je Stelle** (dieselbe Kennung ersetzt die vorige). „weiter“:
   nächste Stelle. „Ende“: Schritt 9.

**Leseblock W** (während Christopher fährt oder wartet, etwa alle 60 s, `W`
hochzählen; nach einer Nachricht von Christopher sofort, ohne zu warten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
N=1; D="$SH_PR/k6u/anlernen_mit$N"; W=1
python3 tools/kartierung/anlernen.py --zustand --mit-antrieb --sekunden 3 > "$D/lesen$W.txt" 2>&1; echo "rc=$?"
grep -E "^/cmd_vel|^Standort|^Aufnahme|^Kreisel|^NICHT BEREIT|^BEREIT" "$D/lesen$W.txt" | cut -c1-200
P=$(cat "$D/start.pid"); [ -d "/proc/$P" ] && echo "Start läuft (PID $P)" || echo "START LÄUFT NICHT"
echo "Fehler $(grep -c -E '\[ERROR\]' "$D/start.log"), Traceback $(grep -c Traceback "$D/start.log"); $(date +%T)"
```

- „fremder Sender“ in `lesen….txt`: **X**.
- „START LÄUFT NICHT“: an Christopher **N:** „Der Start ist ausgefallen;
  Amadeus fährt jetzt nicht mehr. Bitte den Controller loslassen.“ Dann
  `start.log` (Fehlerzeilen, Traceback) in den Bericht, Schritt S
  (`MUSTER=anlernen`) nur zur Prüfung, dass nichts läuft, dann Bericht,
  Ende.
- „Standort nicht bestätigt“ während einer Aufnahme: nichts tun (die
  Aufnahme wird dann nicht gespeichert und sagt warum); nach „fertig“ wie
  oben.

**L** (Standort an dieser Stelle nicht sicher): „Amadeus ist sich seines
Standorts nicht sicher, hier kann ich nicht aufnehmen. Fahr ihn bitte
zurück in die **Mitte des Labors**, Blick in den Raum, lass den Stick los
und schreib ‚steht‘ – dann starte ich neu (etwa 2 Minuten, nicht bewegen
bis ‚bereit‘).“ Nach „steht“: Schritt S (`D` des laufenden Starts,
`MUSTER=anlernen`), dann Schritt 7 mit `N` um eins höher (Nachricht C
entfällt; stattdessen „Ich starte neu, bitte nicht bewegen.“), danach mit
derselben Stelle weiter. **Höchstens zwei Neustarts** (also `N` bis 3);
danach Schritt 9.

**Zeitgrenze:** 60 Minuten nach „bereit“ in Schritt 7 keine neue Stelle
mehr; weiter mit Schritt 9.

## Schritt 9 – Anlernen beenden

An Christopher **Z:** „Danke, das Anlernen ist fertig. Fahr Amadeus bitte
in die **Mitte des Labors**, Blick in den Raum, lass den Stick los und
schreib ‚steht‘.“ Nach „steht“:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
N=1; D="$SH_PR/k6u/anlernen_mit$N"
python3 tools/kartierung/anlernen.py --liste 2>&1 | tee "$D/liste.txt"
```

Dann Schritt S mit diesem `D` und `MUSTER=anlernen`. `liste.txt` kommt
ganz in den Bericht.

## Schritt 10 – Probe im Stand: findet die Raumfahrt die Durchfahrten?

Nur, wenn Schritt 5 wie erwartet war und `liste.txt` mindestens eine
Durchfahrt nennt; sonst weiter mit E. Der Antrieb bleibt aus.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env
D="$SH_PR/k6u/raumfahrt2"; mkdir -p "$D"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen --bewegung-scharf --einparken \
  --fassung "$K" --log "$D/start.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/start.pid"; cat "$D/start.pid"; sleep 75
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf --einparken > "$D/zustand.txt" 2>&1; echo "rc=$?"; tail -n 1 "$D/zustand.txt"
```

Bei „BEREIT (ohne Antrieb)“ an Christopher **T:** „Letzte Probe, im Stand:
Der Antrieb ist aus, Amadeus fährt nicht. Tippe bitte in der App **Küche**
an und ‚Hinfahren‘ (und bestätigen). Die Fahrt endet nach etwa einer
halben bis einer Minute von selbst mit einer Fehlermeldung – das ist
erwartet. Sobald die Leiste das Ende zeigt, dasselbe mit **Bad**. Schreib
‚getippt‘, wenn beide zu Ende sind.“ Sonst (NICHT BEREIT) keine Probe,
Schritt S, dann E.

Nach „getippt“:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6u3.env; D="$SH_PR/k6u/raumfahrt2"
grep -E "\[tuerweg_planer\]: " "$D/start.log" | sed -E 's/^.*\[tuerweg_planer\]: //' | cut -c1-300 | tee "$D/einparken_probe.txt"
echo "Durchfahrten geladen: $(grep -c 'angelernte Durchfahrt(en) für diese Karte' "$D/start.log"); Etappe bis zum Anfang: $(grep -c 'Etappe bis zum Anfang der Durchfahrt' "$D/start.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen --bewegung-scharf --einparken > "$D/zustand_nach_probe.txt" 2>&1; echo "rc=$?"
grep -E "^Mission:" "$D/zustand_nach_probe.txt" | cut -c1-200
```

Beginnt „Mission:“ mit „Mission: running“: 30 s warten und den Block
wiederholen, höchstens viermal. `einparken_probe.txt` kommt ganz in den
Bericht (die Zeilen nennen Kennungen, Breiten und Gründe, keine
Koordinaten). Dann Schritt S mit `D="$SH_PR/k6u/raumfahrt2"` und
`MUSTER=raumfahrt`, dann E.

**E:** „Fertig, es läuft nichts mehr. Du kannst Amadeus wieder hinstellen,
wo du magst. Den Bericht schreibe ich jetzt.“

## Bericht

Kurz, in dieser Reihenfolge, ohne Koordinaten:

1. **Build und Tests:** Commit (`git rev-parse HEAD`), Release, Dauer des
   Builds, letzte Zeilen von `tests_pakete.txt` und `tests_durchfahrt.txt`
   (und der Wiederholung), Version von scipy und numpy, Zahl der
   Durchfahrten-Dateien vor dem Auftrag.
2. **Raumfahrt mit Einparken ohne Antrieb (Schritt 5):** „Meldung
   Einparken-Knoten“, „Regler …“, „Controller Server has …“, „Baum nicht
   ladbar“, letzte Zeile von `zustand.txt`.
3. **Anlern-Start ohne Antrieb (Schritt 6):** letzte Zeile von
   `zustand.txt`, `laserbild_labor.txt` **ganz**, `dienst1` bis `dienst3`
   wörtlich, `liste.txt`.
4. **Anlernen mit Antrieb:** je Start (`anlernen_mit1`, …) die Zeilen aus
   `start.txt` und dem Protokoll wie in Schritt 7 erwartet und die letzte
   Zeile von `zustand.txt`; je Stelle und Aufnahme: Uhrzeit, `beginnen_…`
   und `fertig_…` wörtlich; `laserbild_kueche_hinein.txt` und
   `laserbild_bad_hinein.txt` **ganz**; Neustarts mit Grund; `liste.txt`
   aus Schritt 9 **ganz**.
5. **Probe im Stand (Schritt 10):** „Durchfahrten geladen …“,
   `einparken_probe.txt` ganz.
6. **Auffälliges:** Fehlerzeilen, Tracebacks, Leseblöcke mit Auffälligem,
   Rückfragen und Christophers Antworten mit Uhrzeit, was er über das
   Fahren sagt (etwa wie gut er ‚gerade und mittig‘ hinbekam).

## Ende

Es läuft nichts mehr. Das Release `k6u3-<STAMP>` und `k6u3.env` bleiben
liegen; `k6q` bleibt unverändert. Die angelernten Durchfahrten bleiben in
`~/.local/share/amadeus/durchfahrten/` und wirken nur in einer Raumfahrt
mit `--einparken`. Keine weitere Fahrt. Den Bericht gibt Christopher in die
Cloud; dort wird entschieden, wie es weitergeht (Fahren auf den angelernten
Wegen braucht einen eigenen Auftrag und eine eigene Freigabe).

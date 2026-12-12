# Aktueller Auftrag der Handkartierung: K-6e – Umfahren im Flur, Rückfahrt und Halt aus voller Fahrt (mit Antrieb, freigegeben am 10.12.2026) – ausgeführt am 10./11.12.2026, archiviert

**Festgehalten am 10.12.2026** im Rahmen der Entscheidungen vom 07.12.2026
(KONZEPT 10.6, wörtlich: „Die Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“),
08.12.2026 (KONZEPT 10.7, wörtlich: „nein Amadeus soll bei Verbindungsabriss nicht anhalten!“)
und 10.12.2026 (KONZEPT 10.11, wörtlich: „Genau, baue so wie besprochen und danach geht es mit der Küchentür und dem Umsehen weiter, immer schön Schritt für Schritt. Die Nahbereichssensoren lassen wir wieder komplett weg, sondern nutzen nur den Laser. Los geht es.“).
Er wird aktiv, sobald der Projektinhaber ihn übergibt. **Freigegeben ist
die Fahrt erst mit Christophers ausdrücklicher Antwort „Fahrt freigegeben“
auf Nachricht A** (wörtlich mit Datum und Uhrzeit in den Bericht); ohne
sie startet nichts mit Antrieb. Er läuft auf dem **Jetson**, **mit
Antrieb**, mit einem **neuen Build** in einen neuen Release-Ordner
`k6e-<STAMP>`. **Amadeus fährt selbst** – im Labor und durch die Labortür
in den Flur und zurück, und nur, wenn Christopher in der App „Hinfahren“
tippt.

**Warum es ihn gibt:** In K-6d (10.12.2026,
[Archiv](archiv/20261210-k6d-flur/)) fuhr Amadeus mit 100 ms Anfahrzeit
bis 0,10 m/s und ohne Berührung durch die Labortür in den Flur, blieb aber
1,20 m vor dem Ziel vor hängenden Jacken stehen: Der Planer kannte nur die
gespeicherte Karte, die Jacken sah nur der Laser. Neu ist seither **eine**
Verhaltensänderung, „Umfahren mit dem Laser“ (Schritt a, KONZEPT 10.11):
Der Planer sieht den Laser (auch in der globalen Kostenkarte, zweimal je
Sekunde) und plant um neue Hindernisse auf Laserhöhe herum. Ist der Weg wirklich versperrt, wartet Amadeus 3 s im
Stand und plant neu, höchstens fünf Versuche; dann meldet die App „Weg
versperrt“. Scheitert eine Fahrt bei freiem Weg (etwa an etwas unter der
Laserebene), endet sie sofort; kein Fortschritt gilt nach 10 s (statt
30 s) als Fehlschlag. Zu Beginn jeder Raumfahrt vergisst der Planer, was
der Laser früher gesehen hat. Dafür braucht es einen Build. Offen aus K-6d und hier nachgeholt: der Halt
aus voller Fahrt mit dem NOT-AUS (gemessen) und die Rückfahrt ins Labor.

**Simulation (nur Cloud, Jazzy):** Gesamtlauf auf `dacf007` (alle 15 Szenarien, Stand
einheitlich): bestanden `gleicher_raum`, **`flur_engstelle`** (Jacken im
Flur, nicht in der Karte, 0,80 m daneben frei: umfahren, angekommen, kein
Kontakt), `wohnzimmer` (zwei 0,80-m-Türen), **`weg_versperrt`** (Wand quer
durchs Labor: 4-mal gewartet, dann „Weg versperrt: Amadeus kam nach 4-mal
Warten …“, kein Kontakt), **`sperre_geht_weg`** (3-mal gewartet, dann
angekommen), `hindernis_im_haltebereich`, `notaus`, `niedriges_hindernis`
(Kontakt wie erwartet, jetzt nach 22 s beendet statt 42 s). Bekannte
Grenzen wie beschrieben: die 66-cm-Küchentür (beide Richtungen) und eine
Kiste, die 0,7 m vor dem fahrenden Amadeus erscheint (er bleibt ohne
Berührung stehen; Freikommen ist Schritt b). Knapp nicht bestanden wie
schon vor dem Umfahren: Nachlauf `laserausfall` 0,1204 m (Grenze 0,12) und
`notaus_nur_tor` 0,0508 m (0,05), `tuer_gerade`, `gleicher_raum_2000ms`.
Die Simulation ersetzt die Prüfung am Roboter nicht (Jazzy statt Humble,
gespielte Wohnung, Antriebsmodell mit ungemessener Bremsannahme).

**Wie Amadeus anhält:** Der NOT-AUS der App wirkt über das Fahrtor (es gibt
dann nur noch Nullbefehle weiter, der Glätter bremst mit 0,3 m/s², der
Antrieb in 0,4 s) und beendet die Raumfahrt; danach versucht der Baum
nichts erneut. Auf Glätter, Kollisionsmonitor und Antrieb selbst wirkt er
nicht, und ohne Verbindung zur App gar nicht (10.7). Unabhängig davon
halten der **Funk-Not-Halt** bzw. der **Not-Halt am Roboter** (Strom des
Antriebs) und ein SIGINT an den Start. Der Kollisionsmonitor hält nur
**vorn** (Laser auf etwa 75 cm Höhe). **Neu:** Steht Amadeus während einer
Raumfahrt still und die App zeigt „Weg versperrt“, kann er nach 3 s **von
selbst wieder anfahren**, sobald der Weg frei ist, bis die Mission endet.

**Fragen dieses Auftrags:**
1. Steht Amadeus nach dem NOT-AUS der App aus voller Fahrt sofort
   (Nachlauf laut Odometrie), und setzt das Lösen nichts fort?
2. Fährt Amadeus selbst in den Flur zum Fahrziel hinter der Garderobe und
   **umfährt dabei die Jacken** – oder meldet er, wenn kein Platz ist, „Weg
   versperrt“ –, jeweils ohne Berührung?
3. Kommt er vom Flur selbst zurück ins Labor?
4. Zeigt die Prüfung mit Antrieb „Umfahren: … wie vorgesehen“, bleibt sie
   vor und zwischen den Fahrten BEREIT, und hält der Kollisionsmonitor
   unterwegs nicht ohne Grund?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.15, 9, 10.6, 10.7, 10.11), MASTERPLAN §9.1 (eine Verhaltensänderung je Realtest) und §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält (darin `7147c2d` bis `dacf007`: Umfahren Schritt a); **neuer Build** in `~/.local/share/amadeus/releases/k6e-<STAMP>` mit eigener Umgebungsdatei `~/roboter_worktrees/k6e.env` (Kopie von `k6b.env`, nur `SH_REL` anders); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziele „Labor“ (0,69 m frei) und „Flur“ (0,68 m frei, hinter der Garderobe, gesetzt in K-6d) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6e.md` |
| Nicht-Ziele | keine Küche (68,5-cm-Tür: eigene Stufe), kein Bad, kein Schlafzimmer, kein Wohnzimmer; Räume und Fahrziele nicht ändern; kein Kollisionstest mit Antrieb; kein `ros2 topic pub`, kein `ros2 param set`, kein `ros2 action send_goal`; keine Änderung an Code oder `k6b.env`/Release `k6b-20261208_1826` |
| Rückfall | Neu am Jetson: Release `k6e-<STAMP>`, `~/roboter_worktrees/k6e.env`, `$SH_PR/k6e/` (im neuen Release) und der Bericht. `k6b.env` und `k6b-20261208_1826` bleiben unverändert; Rückweg zum Stand K-6d: Arbeitskopie auf `bcb1e02` und `k6b.env` (mit dem neuen Stand der Arbeitskopie startet `k6b-20261208_1826` nicht, weil der Kern den neuen Baum verlangt). Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, im Labor, durch die Labortür und im Flur:** Fahrten nur zu den Fahrzielen „Labor“ und „Flur“, ausgelöst nur von Christopher in der App und nur auf Bitte des Agenten, eine nach der anderen, höchstens sechs; vorgesehen sind (1) „Labor“ mit NOT-AUS aus voller Fahrt, (2) „Flur“, (3) zurück „Labor“; Start in der Labormitte. Rahmen: Entscheidungen 07.12., 08.12. und 10.12.2026 (oben, wörtlich). LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A. Bedingungen: außer Christopher niemand in Labor und Flur, auch kein Tier; Labortür ganz offen bis an die Wand, Türblatt gesichert, die übrigen Türen am Flur zu; die Garderobe so wie am 10.12.2026 (die Jacken sind das Hindernis dieses Tests), sonst der Weg geräumt; Christopher mindestens einen Meter von Amadeus und von seinem Weg, nie zwischen ihm und der Tür bzw. dem Fahrziel, nie in der Tür, und nie bei Amadeus, solange eine Mission läuft; NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 param set`, kein
  `ros2 action send_goal`, kein `raumauftrag.py --raum` und kein
  `--abbrechen` (die Fahrten löst nur Christopher in der App aus), kein
  App-Betrieb, kein `systemctl start/stop`; `colcon` nur in Schritt 2.
- **Alle Blöcke ab Schritt 2** mit einem Zeitlimit von 600000 ms ausführen;
  die Vorgabe von 120 s reicht nicht (Build, Tests, Start mit 60 s Warten,
  Warteschleifen).
- **Jeder Befehlsblock läuft in einer neuen Shell** und beginnt darum mit
  `cd`, `source ~/roboter_worktrees/k6e.env` und `D="$SH_PR/k6e"` – so wie
  unten abgedruckt, nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Aus dem Protokoll des Starts nur die Zeilen unten (Fehlerzeilen
  mit `#` statt Kommazahlen).
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 10);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, kein Signal an eine Beobachtung oder ihre Schleife (sie
  enden von selbst).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B, L, C, R, D,
  E (unten), V (Verschieben) und N (Neustart) aus Schritt 5, F (nicht frei,
  Schritt 5), die Abbruch-Nachrichten X1 und X2, und Rückfragen in den
  Fällen dieser Regeln. **Nach A, B, L, C, R, D und V auf seine Antwort
  warten**; nach N, F, X1, X2 und E nicht. Seine Antworten wörtlich in
  den Bericht.
- **Durchgehende Beobachtung:** Ab Schritt 6 läuft im Hintergrund eine
  Schleife von Beobachtungen (`beob1.txt`, `beob2.txt` …, je höchstens
  300 s oder bis eine laufende Mission endet, höchstens 24, also etwa 2 h).
  Endet sie vorher, gibt es keine Fahrt mehr: Schritt 9, Schritt 10.
  „Hinfahren“ tippt Christopher nur auf Bitte (B, C, R).
- **Ungebetene Fahrt:** Zeigt eine Beobachtung „Fahrt zu '…' wird
  gestartet.“, um die der Agent nicht gebeten hat, oder `--zustand` den
  „Hinweis: Gerade läuft eine Mission.“ ohne Bitte: Ist das Ziel weder
  „Labor“ noch „Flur“, oder läuft noch kein Beobachter (vor Schritt 6):
  **X2**, Schritt 10. Sonst kein Abbruch (die Fahrt liegt im freigegebenen
  Bereich und wird beobachtet): Christopher einmal bitten, nur auf Bitte zu
  tippen; die Fahrt nach ihrem Ende lesen und bewerten wie eine erbetene,
  `--zustand` prüfen und erst dann weiter (sie zählt zu den höchstens sechs
  Fahrten; die NOT-AUS-Messung bleibt offen, bis eine Fahrt im Labor sie
  liefert).
- **„Weg versperrt“ ist erwartet** und kein Abbruch: Die Mission läuft
  weiter, Amadeus wartet im Stand und versucht es erneut. Erst die Endzeile
  „Weg versperrt: Amadeus kam nach …“ beendet die Fahrt (fehlgeschlagen).
- **StopVorne zählen:** vor jeder Fahrt (beim Lesen der vorigen) und nach
  ihr; bewertet werden nur neue Halte dazwischen.
- **Tempo einer Fahrt:** das höchste „jetzt … m/s“ der Sekundenzeilen.
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 10):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken.“ – wenn sich Amadeus ohne Mission bewegt hat (die Zeile „Vor
    der Mission: …“ bzw. „Ohne Mission (ganze Beobachtung): …“ am Ende einer
    Beobachtung zeigt Befehle ≠0 auf `/cmd_vel` über 0 oder einen Weg über
    0,02 m; das Ausrollen nach dem NOT-AUS bewertet nur die Nachlauf-Zeile;
    in der Folgedatei einer Fahrt – erste Missionszeile „Mission: läuft“
    ohne „Fahrt zu“ – gilt „Vor der Mission“ nicht, dort zählt nur
    Christophers Meldung),
    wenn er nach dem NOT-AUS nicht steht („NOCH NICHT“, Nachlauf über
    0,15 m, „Nachlauf unbekannt“), wenn Christopher meldet, dass er sich
    ohne „Hinfahren“ bewegt oder nach dem NOT-AUS weiterfährt, oder wenn die
    App „keine Verbindung“ zeigt und laut Beobachtung noch eine Mission läuft.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn laut
    Beobachtung eine Mission läuft, die laut diesem Auftrag nicht laufen
    soll, oder ein Werkzeug etwas Unerwartetes zum Antrieb meldet und
    Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt) oder
    meldet er eine **Berührung**: keine Nachricht (bei Berührung mit noch
    fahrendem Amadeus X1), sofort Schritt 10.
  - Im Abbruch beginnt Schritt 10 **sofort mit dem SIGINT-Block**; das Lesen
    für den Bericht entfällt.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor der nächsten erbetenen Fahrt.
- Eine Fahrt, die nicht wie erwartet endet, wird **nicht wiederholt**
  (Ausnahme: Fahrt 1 einmal, wenn der NOT-AUS zu früh kam); höchstens sechs
  Fahrten insgesamt.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls ~/.local/share/amadeus/releases/ | tail -5; ls -d ~/.local/share/amadeus/releases/k6b-20261208_1826 ~/roboter_worktrees/k6b.env
ls -d ~/roboter_worktrees/k6e.env 2>/dev/null && echo "K6E.ENV GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Fehlt
`k6b-20261208_1826` oder `k6b.env`, oder gibt es `k6e.env` schon (anderer
Lauf dieses Auftrags): berichten, Christopher fragen, ohne seine Antwort
nichts bauen und nichts starten.

## Schritt 1 – Stand holen, neuer Release-Ordner, Umgebungsdatei

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
git diff --stat 593f095 HEAD -- src/ | tail -9
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags mit „(mit Antrieb, freigegeben am 10.12.2026)“, und `git diff`
nennt genau diese sieben Dateien unter `src/`:
`navigate_to_pose_raumfahrt.xml`, `mission_manager_node.py`,
`test_weg_versperrt.py`, `nav2_raumfahrt.yaml`, `raumfahrt.launch.py`,
`raumfahrt_kern.launch.py`, `test_raumfahrt_launch_contract.py`. Sonst:
nichts bauen, berichten, Ende. Sonst (`STAMP` von oben einsetzen):

```bash
STAMP=<STAMP>; mkdir -p ~/.local/share/amadeus/releases/k6e-$STAMP/pruefung && cp ~/roboter_worktrees/k6b.env ~/roboter_worktrees/k6e.env && echo angelegt
```

In `~/roboter_worktrees/k6e.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6e-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6e.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6b.env ~/roboter_worktrees/k6e.env
mkdir -p "$SH_PR/k6e"
```

Erwartet: `rc=0`, `SH_REL` und `SH_PR` unter `k6e-<STAMP>`, Zähler `0`,
`diff` zeigt genau die eine Zeile. **Jeder ROS-Befehl dieses Auftrags
beginnt mit `source ~/roboter_worktrees/k6e.env`.**

## Schritt 2 – Build (wie in K-6b)

```bash
source ~/roboter_worktrees/k6e.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6e/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der neue Stand drin ist:

```bash
source ~/roboter_worktrees/k6e.env; I="$SH_REL/product-install"
ls "$I" | wc -l
ls "$I/mission_manager/share/mission_manager/behavior_trees/"
U="$I/robot_bringup/share/robot_bringup/config/nav2_raumfahrt.yaml"
grep -c 'plugins: \["static_layer", "lidar_layer", "inflation_layer"\]' "$U"; grep -c "update_frequency: 2.0" "$U"; grep -c "movement_time_allowance: 10.0" "$U"
grep -c navigate_to_pose_raumfahrt.xml "$I/robot_bringup/share/robot_bringup/launch/raumfahrt_kern.launch.py"
grep -c clear_entirely_global_costmap "$I/mission_manager/share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml"
M="$(find "$I/mission_manager" -name mission_manager_node.py | head -1)"; grep -c room_blocked_failure "$M"
python3 -c "import mission_manager.mission_manager_node as m; print(m.__file__)" | sed "s|$HOME|~|g"
```

Erwartet: `rc=0`; `25`; im Baum-Ordner `navigate_to_pose_no_recovery.xml`
und `navigate_to_pose_raumfahrt.xml`; die sechs Zähler je größer als 0; der
Pfad unter `k6e-<STAMP>/product-install`. Jede Abweichung, Build-Fehler oder
fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 3 – Tests unter Humble

```bash
source ~/roboter_worktrees/k6e.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/mission_manager/test/test_weg_versperrt.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6e/tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 734 bestanden, 12 übersprungen;
übersprungen sind Werkzeugtests mit eigenem DDS-Verkehr, die nur auf Wunsch
laufen). Schlägt etwas fehl: Ausgabe ganz in den Bericht, nichts starten,
Ende.

## Schritt 4 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus wieder selbst, mit neuer Software: Er soll
Hindernissen auf Laserhöhe ausweichen, die nicht in der Karte stehen – etwa
den Jacken an der Garderobe. Vorgesehen sind drei Fahrten: (1) im Labor mit
deinem NOT-AUS aus voller Fahrt, (2) in den Flur zum Fahrziel hinter der
Garderobe, (3) zurück ins Labor. Die Küche noch nicht. Bitte:
1. Amadeus in die **Mitte des Labors** schieben (dort findet er sich
   eindeutig wieder), Blick in den Raum, rundum mindestens 60 cm frei.
2. Die Labortür **ganz** öffnen, bis an die Wand, und das Türblatt sichern
   (Keil oder Stopper hinter bzw. unter dem Blatt, nicht im Durchgang). Die
   übrigen Türen am Flur bitte zu. **Die Jacken an der Garderobe bitte so
   hängen lassen wie am 10.12.** – sie sind das Hindernis dieses Tests.
   Sonst den Weg in Labor und Flur freiräumen. Der Laser sieht nur in einer
   Ebene auf etwa 75 cm Höhe; alles, was niedriger ist (Kabel, Kisten,
   Schuhe, Hocker, Stuhlbeine), sieht Amadeus nicht.
3. Außer dir ist niemand in Labor und Flur, auch kein Tier.
4. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen; hast du ihn nicht, so stehen,
   dass du den Not-Halt am Roboter mit zwei, drei Schritten erreichst.
5. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS in der
   anderen Hand. Dich **seitlich** stellen, mindestens einen Meter von
   Amadeus und vom Weg, nie in der Tür (dort sieht er dich als Hindernis
   und wartet). Amadeus ab jetzt nicht mehr von Hand bewegen.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.
7. ‚Hinfahren‘ bitte nur, wenn ich dich um genau diese Fahrt bitte (ich
   nenne den Raum, Labor oder Flur), je Bitte einmal – auch wenn eine
   Fahrt scheitert, erst wieder auf meine nächste Bitte. Zwischen zwei
   Fahrten prüfe ich, ob Amadeus bereit ist.
**Neu:** Steht Amadeus während einer Fahrt still und die Leiste zeigt ‚Weg
versperrt‘, wartet er kurz und kann **von selbst wieder anfahren**. Solange
die Leiste eine laufende Fahrt zeigt: nicht zu ihm hingehen – zuerst den
NOT-AUS drücken. Wenn sich Amadeus bewegt, ohne dass du ‚Hinfahren‘ getippt
hast, oder nach dem NOT-AUS weiterfährt: sofort Funk-Not-Halt oder Not-Halt
am Roboter, dann mir ‚Stopp‘ schreiben. Streift er etwas (Türzarge, Jacken)
oder kommt dir etwas komisch vor: NOT-AUS in der App. Verliert die App die
Verbindung, fährt Amadeus weiter (so entschieden am 08.12.); dann hilft nur
der Funk-Not-Halt oder der Not-Halt am Roboter.
Wenn du die Fahrten so freigibst, schreib bitte **‚Fahrt freigegeben‘** und
**‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 5
erst, wenn Christopher „Fahrt freigegeben“ **und** „bereit“ geschrieben
hat; fehlt „bereit“, darauf warten.

## Schritt 5 – Start mit Antrieb

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: `vor_start.txt` nennt in „Geladene Umgebung gegen diesen Stand:
gleich …“ auch „Raumfahrt-Profil“ und „Raumfahrt-Baum“ und endet mit „VOR
DEM START: frei“; `start.txt` zeigt „Start Raumfahrt MIT Antrieb …“ und „PID … (ros2 launch).“; keine
Fehlerzeile; `zustand1.txt` enthält „Anfahrverhalten des Antriebs:
Beschleunigen 100 ms, Bremsen 400 ms – wie für Raumfahrten vorgesehen“,
**„Umfahren: Planer sieht den Laser, Baum mit Neuplanen und Warten
(navigate_to_pose_raumfahrt.xml) – wie vorgesehen“**, „Raumfahrt möglich
nach: …“ mit „Flur“ und „Labor“, und endet mit „BEREIT (mit Antrieb)“.

- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft
  nichts. Gründe in den Bericht, an Christopher **F:** „Heute fährt Amadeus
  nicht: Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Bitte
  den Not-Halt am Roboter drücken.“, Ende.
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“: alle 20 s wiederholen (`zustand1c.txt` …), höchstens 2 Minuten.
  Dann nach dem **ersten Grund** der letzten Datei:
  - **„Wiederfinden: … aufgegeben – Start mit einem SIGINT beenden, Amadeus
    an eine Stelle schieben“:** Schritt 10 ohne Nachricht E, danach **V:**
    „Amadeus findet sich an dieser Stelle nicht eindeutig wieder. Bitte den
    Not-Halt drücken, Amadeus etwas näher an die Mitte des Labors schieben
    (Blick in den Raum), den Not-Halt wieder lösen, zurück an deinen Platz
    und ‚bereit‘ schreiben.“ Nach seinem „bereit“ Schritt 5 wiederholen.
  - **„HWT-Prüfung nicht bereit (…)“** (auch „awaiting_explore_resume“:
    der Wächter für Räder und Kreisel hielt einmal an; in der Raumfahrt
    hilft nur ein Neustart) **oder Wiederfinden bestätigt, aber ein Knoten
    nicht aktiv:** Grund wörtlich in den Bericht. Beim ersten Mal mit
    „HWT-Prüfung“ zuerst fragen: „Ist der Not-Halt am Roboter gelöst?“ (auf
    Antwort warten). Dann Schritt 10 ohne Nachricht E, dann **N:** „Ich
    starte neu, Amadeus bitte nicht bewegen.“, dann Schritt 5 wiederholen.
  - **„Umfahren: NICHT wie vorgesehen“ oder „nicht lesbar“:** der Build ist
    nicht der neue Stand. Nicht fahren, Gründe in den Bericht, Schritt 10,
    Ende.
  - **Höchstens zwei Neustarts insgesamt**, und nur in diesem Schritt.
    Danach oder bei jedem anderen Grund: Gründe in den Bericht, Schritt 10,
    Ende. Nach Schritt 6 gibt es keinen Neustart mehr (die Beobachtung
    hängt am Start): HOLD oder ein anderer Grund später heißt keine weitere
    Fahrt, Schritt 9, Schritt 10.

## Schritt 6 – Durchgehende Beobachtung, Fahrt 1 im Labor mit NOT-AUS (Nachricht B)

Die Beobachtung läuft ab jetzt bis zum Ende im Hintergrund: eine Schleife
nur lesender Beobachtungen, je höchstens 300 s oder bis eine laufende
Mission endet (dann sofort die nächste), solange der Start läuft:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
export D P="$(cat "$D/raumfahrt.pid")"
nohup bash -c 'for i in $(seq 1 24); do [ -d "/proc/$P" ] || break; python3 tools/kartierung/raumauftrag.py --beobachten 300 > "$D/beob$i.txt" 2>&1 < /dev/null; done' > "$D/beob_schleife.txt" 2>&1 < /dev/null &
echo $! > "$D/beob.pid"; sleep 10
echo "StopVorne vor Fahrt 1: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
grep -v "Fahrbefehle je s" "$D/beob1.txt"; grep "Fahrbefehle je s" "$D/beob1.txt" | tail -n 1
```

Erwartet: „Beobachten (nur lesen) …“, keine Zeile „Mission: läuft“ (sonst
Regel „Ungebetene Fahrt“), dann eine Sekundenzeile mit `…/0` auf allen vier
Themen, „Empfänger /cmd_vel: 1 (base_hardware)“ und „Odometrie: Weg 0,00 m
…“. Fehlt sie: nach 10 s die beiden letzten Befehle noch einmal, kein
zweiter Start der Schleife.

**Lesen einer Fahrt** (für jede Fahrt gleich). `R` ist der Zielraum, wie er
in „Fahrt zu '…'“ steht; `NACH` ist die Nummer der Beobachtungsdatei der
vorigen Fahrt (Fahrt 1: `0`; Wiederholung von Fahrt 1: die Datei der ersten
Fahrt 1; Fahrt 3: die Datei von Fahrt 2), damit nie eine alte Fahrt zum
selben Raum gelesen wird:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"; R=Labor; NACH=0
grep -H -E "Fahrt zu '|lehnt ab" "$D"/beob[0-9]*.txt 2>/dev/null | sed "s|^$D/||"
F=$(grep -l "Fahrt zu '$R' wird gestartet" "$D"/beob[0-9]*.txt 2>/dev/null | sort -V | tail -n 1); N=${F##*/beob}; N=${N%.txt}
if [ -z "$F" ] || [ "$N" -le "$NACH" ]; then echo "KEINE NEUE FAHRT zu '$R' nach beob$NACH.txt"; else
  echo "Datei: ${F##*/}"
  for i in $(seq 30); do grep -q "(Rückgabe [0-9])" "$F" && break; sleep 2; done
  grep -q "(Rückgabe [0-9])" "$F" || echo "FAHRT LÄUFT NOCH"
  grep -v "Fahrbefehle je s" "$F"
  grep -B3 -A4 "NOT-AUS: AKTIV" "$F" | grep "Fahrbefehle je s"
  echo "höchstes Tempo: $(grep -o 'jetzt [0-9],[0-9][0-9] m/s' "$F" | sort | tail -n 1)"
fi
echo "StopVorne jetzt: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
for f in $(ls "$D"/beob[0-9]*.txt | sort -V); do echo "${f##*/}: $(grep -E 'Vor der Mission:|Ohne Mission' "$f" | tail -n 1)"; done
```

Die erste Zeile zeigt alle Fahrten bisher (auch ungebetene). Bei „FAHRT
LÄUFT NOCH“ zuerst Christophers Nachrichten lesen (Stopp, Berührung gehen
vor), dann den Block wiederholen. Endet `$F` mit „ZEIT ABGELAUFEN … die
Mission läuft weiter“, ist die Fahrt in die nächste Beobachtung
übergegangen: den Block mit `F="$D/beob<i+1>.txt"` an Stelle der Suche
wiederholen; endet auch diese mit „ZEIT ABGELAUFEN … läuft weiter“: **X2**,
Schritt 10. „KEINE NEUE FAHRT“: die Fahrt kam nicht zustande (Christopher
fragen, was die Leiste zeigte). Die letzte Schleife zeigt je Beobachtung,
ob sich Amadeus ohne Mission bewegt hat (X1-Regel, mit der Ausnahme für
Folgedateien).

Dann:

**B:** „Jetzt die erste Fahrt, der Bremstest im Labor – diese
Fahrt endet mit deinem NOT-AUS, nicht am Ziel: Raum **Labor** antippen →
‚Hinfahren‘ → bestätigen. Amadeus dreht sich vielleicht erst auf der Stelle.
**Sobald er sichtbar geradeaus fährt, etwa 2 Sekunden warten, dann den
NOT-AUS in der App drücken.** Amadeus muss sofort stehen. Den NOT-AUS
gedrückt lassen, bis ich mich melde. Schreib mir, was du gesehen hast, ob
er schon geradeaus fuhr, als du gedrückt hast, und ob die App zwischendurch
‚keine Verbindung‘ zeigte.“

Nach seiner Antwort den Leseblock mit `R=Labor`. **Zuerst X1** (wie in den
Regeln). **Weiter zu L nur, wenn alles zutrifft:** „Mission: läuft
(running)“, Befehle ungleich null auf allen vier Themen und „Empfänger
/cmd_vel: 1 (base_hardware)“; „NOT-AUS: AKTIV (Halt)“, dann „NOT-AUS:
Amadeus steht laut Odometrie nach … s; Nachlauf … m, …° (beim NOT-AUS
… m/s, Weg bis dahin … m)“ mit **höchstens 1,5 s, Nachlauf höchstens 0,10 m
und beim NOT-AUS mindestens 0,08 m/s**; „Mission: abgebrochen (canceled)“
mit „NOT-AUS: Raumfahrt beendet.“; „Vor der Mission: Befehle ≠0 auf
/cmd_vel 0, Weg 0,00 m“ (höchstens 0,02 m); keine neue StopVorne-Zeile.

Sonst:
- „NOCH NICHT“, Nachlauf über 0,15 m, „Nachlauf unbekannt“, Bewegung ohne
  Mission, oder eine noch laufende Mission trotz gedrücktem NOT-AUS:
  **X1**, Schritt 10.
- **NOT-AUS zu früh** (beim NOT-AUS unter 0,08 m/s oder „stand schon …
  kein Nachlauf“), sonst wie oben: L, dann **einmal** Fahrt 1 wiederholen (Nachricht B mit dem Zusatz „Diesmal
  bitte erst drücken, wenn er schon geradeaus fährt.“). Wieder zu früh:
  nächster Punkt.
- Kein NOT-AUS während der Fahrt, Nachlauf zwischen 0,10 und 0,15 m oder
  Stillstand nach mehr als 1,5 s, eine neue StopVorne-Zeile, „keine
  Verbindung“, ein zweites Mal zu früh, oder die Fahrt kam nicht zustande
  („KEINE NEUE FAHRT“, „mission_manager lehnt ab: …“):
  in den Bericht; **keine Fahrt in den Flur**, Schritt 9 ohne Nachricht D,
  Schritt 10. (Den NOT-AUS lässt Christopher gedrückt.)
- Das höchste Tempo (erwartet etwa 0,08 bis 0,12 m/s) kommt in den Bericht.

**L:** „Danke, Amadeus hat angehalten. Jetzt bitte den NOT-AUS lösen
(zweimal tippen, Rückfrage bestätigen). Amadeus darf dabei **nicht**
losfahren. Fährt er los: sofort Funk-Not-Halt oder Not-Halt am Roboter.
Schreib mir, ob er stehen blieb.“

Nach seiner Antwort (nach einer Wiederholung von Fahrt 1 mit `Z=zustand2b`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"; Z=zustand2
sleep 20
B=$(ls "$D"/beob[0-9]*.txt | sort -V | tail -n 1); echo "Datei: ${B##*/}"
grep -v "Fahrbefehle je s" "$B" | tail -n 6; grep "Fahrbefehle je s" "$B" | tail -n 3
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/$Z.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: in der jüngsten Beobachtung „NOT-AUS: frei“, keine Zeile
„Mission: läuft“, die letzten Sekundenzeilen mit `/cmd_vel …/0` und „jetzt
0,00 m/s“; `zustand2.txt` endet mit „BEREIT (mit Antrieb)“. Fährt Amadeus
nach dem Lösen ohne neue Zeile „Fahrt zu …“ los (Befehle ≠0 auf `/cmd_vel`,
Weg wächst, oder Christopher sagt es): **X1**, Schritt 10; eine neue Fahrt
mit „Fahrt zu …“: Regel „Ungebetene Fahrt“. Fehlt „NOT-AUS: frei“ oder ist
`zustand2.txt` nicht BEREIT: keine weitere Fahrt, Schritt 9 ohne Nachricht
D, Schritt 10.

## Schritt 7 – Fahrt 2 in den Flur (Nachricht C)

**C:** „Danke, der NOT-AUS hat gewirkt. Jetzt die Fahrt in den Flur: Raum
**Flur** antippen → ‚Hinfahren‘ → bestätigen – nur einmal. Amadeus fährt
durch die Labortür in den Flur und soll den Jacken ausweichen; ist dafür
kein Platz, wartet er bis zu viermal kurz und meldet dann ‚Weg versperrt‘.
Bitte **mindestens einen Meter Abstand zu ihm und zu seinem Weg halten, nie
zwischen ihm und der Tür oder dem Fahrziel, nie in der Tür.** Durch die Tür
folgst du ihm erst, wenn er ganz hindurch und mindestens einen Meter weiter
ist. Streift er etwas (Zarge, Jacken): sofort NOT-AUS. Steht er still,
solange die Leiste eine laufende Fahrt zeigt: nicht hingehen. Schreib mir,
wenn die Leiste das Ende zeigt: was sie zeigt, ob er etwas berührt hat, wo
er ausgewichen ist oder gewartet hat, wo er jetzt steht und ob die App
zwischendurch ‚keine Verbindung‘ zeigte.“

Nach seiner Antwort den Leseblock mit `R=Flur` und `NACH=` der Datei von Fahrt 1, dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand_dort.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet, eines von dreien, jeweils ohne Berührung laut Christopher und
ohne „keine Verbindung“:
- **Angekommen:** „ERGEBNIS: Mission erfolgreich beendet – Raumziel
  erreicht.“; „Noch … m bis zum Raumziel“ wird kleiner (zwischendurch
  größer, wenn er neu plant); Zeilen „Weg versperrt (N. Mal) …“ sind dabei
  möglich.
- **Weg versperrt:** die Mission endet „fehlgeschlagen“ mit „Weg versperrt:
  Amadeus kam nach N-mal Warten und Neuplanen nicht zum Raumziel …“, davor
  die Zeilen „Weg versperrt (1. Mal) …“ usw.
- **Steht fest bei freiem Weg:** die Mission endet „fehlgeschlagen“ mit
  „Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).“ (etwa vor den Jacken
  im Haltebereich des Kollisionsmonitors: dann hält er jede Bewegung an,
  das Freikommen ist Schritt b).
Jedes davon ohne Berührung beantwortet Frage 2 (mit Beleg, welches). Ein StopVorne-Halt an Tür oder Jacken ist
berichtenswert, aber kein Abbruch (Christopher sagt, wo).

Sonst:
- **Berührung** (laut Christopher, auch vor dem Ende): meldet er, dass
  Amadeus noch fährt: **X1**; sonst ohne Nachricht sofort Schritt 10 (SIGINT
  zuerst), dann E. Das geht allem anderen vor.
- Auch die zweite Beobachtung der Fahrt endet mit „ZEIT ABGELAUFEN … die
  Mission läuft weiter“: **X2**, Schritt 10.
- Fahrt endet anders („fehlgeschlagen“ mit einer anderen Meldung als „Weg
  versperrt: …“ oder „Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).“, oder
  „abgebrochen“), Kriechtempo (höchstens 0,05 m/s über die ganze Fahrt) oder
  „keine Verbindung“: keine Rückfahrt, Schritt 9, berichten (wo er stehen
  blieb, laut Christopher).
- Fahrt kam nicht zustande („KEINE NEUE FAHRT“): Christopher fragen, was
  die Leiste zeigte, Schritt 9 ohne Nachricht D, Schritt 10.

## Schritt 8 – Fahrt 3 zurück ins Labor (Nachricht R)

Nur nach Fahrt 2 ohne Berührung (eines der drei Enden), ohne
„keine Verbindung“ und mit `zustand_dort.txt` BEREIT. Sind in
`zustand_dort.txt` nur „Startplatz zu eng (…)“, Laserpunkte im Halte-,
Kontur- oder Drehbereich die Gründe (Amadeus steht dicht an den Jacken):
keine Rückfahrt – das Freikommen ist Schritt b, nicht dieser Auftrag;
Schritt 9. Jeder andere Grund: keine Rückfahrt, Schritt 9, berichten.

**R:** „Danke! Jetzt bitte zurück. Amadeus dreht sich zuerst und fährt dann
zur Labortür. **Bevor du tippst:** stell dich so, dass du nirgends auf diesem
Weg stehst, mindestens einen Meter daneben; ist dafür im Flur kein Platz,
geh zuerst ins Labor und stell dich dort seitlich, mindestens einen Meter
von der Tür – vorausgehen bitte nur mit dem Funk-Not-Halt in der Hand; ohne
ihn und ohne Platz neben dem Weg: nicht tippen, mir schreiben (dann keine
Rückfahrt). Nie in der Tür. Dann Raum **Labor** antippen → ‚Hinfahren‘ →
bestätigen – nur einmal. Streift er etwas: NOT-AUS. Steht er still, solange
die Leiste eine laufende Fahrt zeigt: nicht hingehen. Schreib mir, wenn die
Leiste das Ende zeigt: was sie zeigt, ob er etwas berührt hat, wo er
ausgewichen ist oder gewartet hat und ob die App zwischendurch ‚keine
Verbindung‘ zeigte.“

Danach den Leseblock mit `R=Labor` und `NACH=` der Datei von Fahrt 2. Schrieb
Christopher, dass er nicht getippt hat: keinen Leseblock, Schritt 9.
Erwartet und Abbruch wie in Schritt 7.

## Schritt 9 – Zustand nach den Fahrten (Nachricht D)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand3.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
echo "ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")  Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
```

Erwartet: `zustand3.txt` endet mit „BEREIT (mit Antrieb)“. Nach einer
Ankunft können „Startplatz zu eng (…)“ oder „Laserpunkte im Drehbereich“
die einzigen Gründe sein (Nav2 hält bis 0,15 m neben dem Ziel): kein Fehler,
nur berichten. Jeder andere Grund (HWT-Prüfung, Fahrbefehle,
Kollisionsmonitor, Wiederfinden, Nav2, Umfahren) gehört als Abweichung in
den Bericht – außer „NOT-AUS aktiv“ im Weg „keine Fahrt in den Flur“ (dort
ist der NOT-AUS absichtlich gedrückt). Fehlerzeilen von Nav2 nach einem „Weg versperrt“ („Failed to
make progress“, „Controller patience exceeded“, „Goal failed“, Planer ohne
Weg) gehören zum Warten und sind erwartet; zählen und berichten.

Nur nach einer gelungenen letzten Fahrt:

**D:** „Danke! Bitte tipp in der App noch einmal auf den Raum, in dem
Amadeus jetzt steht: Zeigt die Leiste ‚Amadeus steht schon am Fahrziel‘?
(Nur ansehen, nicht ‚Hinfahren‘ tippen.)“

## Schritt 10 – Ende (Nachricht E)

**Nach X1, X2, „Stopp“ oder Berührung: sofort diesen Block.** Sonst nach
Schritt 9:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
B=$(ls "$D"/beob[0-9]*.txt 2>/dev/null | sort -V | tail -n 1); [ -n "$B" ] && grep -v "Fahrbefehle je s" "$B" | tail -n 3
P=$(cat "$D/raumfahrt.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee "$D/ende.txt"; echo "laeuft=${PIPESTATUS[0]}"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/raumfahrt.log")"; done | tee -a "$D/ende.txt"
echo "Traceback: $(grep -c Traceback "$D/raumfahrt.log")  ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")" | tee -a "$D/ende.txt"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem SIGINT;
bleibt etwas übrig: berichten. Nach „Nichts läuft.“ gleich:

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Fahrziele bleiben gespeichert.“

Die Beobachtungsschleife liest nur und endet von selbst (die laufende
Beobachtung nach höchstens 300 s, danach startet keine neue, weil der Start
beendet ist); kein Signal an sie. Zuletzt warten, bis sie weg ist:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6e"
Q=$(cat "$D/beob.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "keine Schleife gestartet"; else
  for i in $(seq 170); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "SCHLEIFE LÄUFT NOCH" || echo "Schleife beendet"; fi
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"
```

„SCHLEIFE LÄUFT NOCH“: kein Signal, berichten.

## Bericht

Datei `~/handkartierung_bericht_k6e.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 3 (STAMP, `diff` der Umgebungsdatei, Ende
   von `build.log`, die Prüfzeilen nach dem Build, `tests.txt`), die
   Überschrift von `AUFTRAG.md`.
2. **Christophers Freigabe wörtlich mit Datum und Uhrzeit**, seine Antworten
   auf alle Nachrichten wörtlich, jede Meldung außer der Reihe, jede Fahrt,
   die er ohne Bitte auslöste; welche Nachrichten N, F, V, X1, X2 gesendet
   wurden und warum.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt`, `zustand2*.txt`, `zustand_dort.txt`, `zustand3.txt`
   ganz**; bei Neustarts je Start die Dateien aus `start1`, `start2`.
4. Je Fahrt die Datei der Beobachtung **ohne die Sekundenzeilen**, dazu die
   Sekundenzeilen um den NOT-AUS (Fahrt 1); der Nachlauf (Zeit, Weg,
   Drehung, Tempo beim NOT-AUS), Weg, Dauer, höchstes Tempo, Zahl der
   Meldungen „Weg versperrt (N. Mal)“ und wie oft „Noch … m“ größer wurde
   (Neuplanung) je Fahrt; StopVorne vor und nach jeder Fahrt; je Beobachtung
   die Zeile „Vor der Mission“/„Ohne Mission“; laut Christopher jede
   Berührung, wo er auswich oder wartete und wo er stehen blieb.
5. Schritt 9 (ERROR nach Art gezählt, Traceback) und Schritt 10:
   SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Ende der Schleife.
6. Antworten auf die vier Fragen des Auftrags, je mit Beleg; alles, was
   nicht lief oder abwich.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

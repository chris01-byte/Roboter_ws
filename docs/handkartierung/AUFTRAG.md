# Aktueller Auftrag der Handkartierung: K-6b2 – Wiederholung: Fahrziele und NOT-AUS mit der neuen App nachprüfen (ohne Antrieb)

**Erteilt am 09.12.2026** (Wiederholung) im Rahmen der Entscheidungen vom 07.12.2026
(„Die Nahbereichssensoren bleiben erstmal deaktiviert. …“, KONZEPT 10.6) und
08.12.2026 („nein Amadeus soll bei Verbindungsabriss nicht anhalten!“,
KONZEPT 10.7). Er wird aktiv, sobald der Projektinhaber ihn übergibt. Er
läuft auf dem **Jetson**, **ohne Antrieb**, mit dem vorhandenen Release
`k6b-20261208_1826` (kein Build): Der Antriebsknoten läuft nie, die
Radsensoren werden nur gelesen, **niemand nimmt `/cmd_vel` ab** (geprüft).
**Amadeus fährt nicht.**

**Warum es ihn gibt:** K-6b (08.12.2026) hat die Kette der Raumfahrt am
Roboter bestätigt, aber drei Dinge blieben offen
([Archiv](archiv/20261208-k6b-raumfahrt-start/)): Fahrziele kamen in der App
nicht an (Bedienung und Rückmeldung standen über der Karte, getippt wird auf
der Karte), darum lief nie eine Raumfahrt, also blieb der NOT-AUS während
einer laufenden Fahrt ungeprüft; und der Gegentest des Kollisionsmonitors
ohne Hindernis fehlt. Neu seit K-6b: In der App eine Leiste direkt unter der
Karte (Anleitung, Fehler, Speichern mit Fortschritt und Bestätigung,
Knöpfe des angetippten Raums, Fortschritt und Ergebnis einer Raumfahrt,
Hinweis „steht schon am Fahrziel“); strengere Prüfwerkzeuge
(`raumfahrt_pruefen.py`). Produktcode unter `src/` ist seit dem K-6b-Build
unverändert.

**Erster Versuch (09.12.2026 früh,
[Archiv](archiv/20261209-k6b2-wiederfinden-abgelehnt/)):** endete in Schritt
4. An Christophers Platz im Labor fand sich Amadeus nicht eindeutig wieder
(Abstand zum Zweitbesten 1,12 statt mindestens 1,15). Ohne Wiederfinden
schaltet sich Nav2 bewusst nicht ein: Der `planner_server` wartet auf die
Lage `map` → `base_link` („Timed out waiting for transform …“), und
`behavior_server`, `bt_navigator`, `velocity_smoother` bleiben inaktiv. Das
ist kein eigener Fehler. Diese Wiederholung stellt Amadeus an eine erprobte
Stelle und regelt den Neustart an einer anderen Stelle.

**Fragen dieses Auftrags:**
1. Lassen sich mit der neuen App Fahrziele setzen (Labor mindestens 1,5 m
   von Amadeus entfernt, Küche, Wohnzimmer; Bad und Schlafzimmer, wenn es
   Platz hat), und zeigt die Leiste unter der Karte Anleitung, Fehler und
   „gespeichert“ verständlich (Christopher)?
2. Zeigt die App eine laufende Raumfahrt mit Fortschritt, und beendet der
   NOT-AUS der App eine **laufende** Raumfahrt („NOT-AUS: Raumfahrt
   beendet.“), ohne dass das Lösen etwas fortsetzt?
3. Endet eine Raumfahrt ohne Bewegung nach etwa 30 s mit „fehlgeschlagen“,
   und zeigt die App das?
4. Gehen ohne Hindernis vor Amadeus Testbefehle durch den
   Kollisionsmonitor, und hält er mit Hindernis (Gegentest)?
5. Melden die strengeren Prüfwerkzeuge am echten Stapel BEREIT (ohne
   Antrieb)?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.11, 9, 10.6, 10.7), MASTERPLAN §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; **kein Build**: Release `k6b-20261208_1826` über `~/roboter_worktrees/k6b.env` (gebaut aus `593f095`; `src/` seither unverändert, Schritt 1 prüft das); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; die App neu aus dem Branch gebaut (Christopher, Xcode) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6b2w.md` |
| Nicht-Ziele | keine Fahrt, kein `--antrieb`, kein `base_hardware`, kein Build; keine Änderung an Code, Releases oder Umgebungsdateien; kein `ros2 param set`; Fahrziele setzen ist Zweck des Auftrags, sonst keine Änderung an Räumen oder Kartenfassungen |
| Rückfall | Neu am Jetson: `$SH_PR/k6b2w/`, der Bericht, die Fahrziele (in der App entfernbar). Release, `k6b.env` und `$SH_PR/k6b2/` (erster Versuch) bleiben unverändert |
| Bereich und Freigabe | ohne Aktoren: Der Not-Halt ist gelöst, damit die Radsensoren antworten, aber kein Prozess steuert den Antrieb (nur Lesebefehle; LAB-1 §3, rein lesender Vorlauf). Testbefehle in Schritt 7 nur bei nachgewiesen null Abnehmern von `/cmd_vel`. Keine Fahrfreigabe |

## Regeln

- **Nur die Befehle unten.** Kein `--antrieb`, kein `base_hardware`, kein
  App-Betrieb (`app_betrieb.launch.py`), kein `systemctl start/stop`, kein
  `colcon`, kein `ros2 param set`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein (die Werkzeuge geben nur solche aus).
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe.
- Starts nur im Hintergrund ohne Terminal (`nohup env --default-signal=INT
  … < /dev/null &`), wie unten.
- `raumauftrag.py --beobachten S` **ohne** `--ohne-antrieb` (das gibt es nur
  mit `--raum`).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- An Christopher nur die Nachrichten A, B, C1, C2, D1, D2, E und die
  Nachricht zum Verschieben aus Schritt 4. **Warte
  nach jeder Nachricht auf seine Antwort**; seine Antworten wörtlich in den
  Bericht.
- **Abbruch sofort** (Schritt 9, berichten): bewegt sich Amadeus, hat
  `/cmd_vel` einen Abnehmer, meldet ein Werkzeug etwas Unerwartetes zum
  Antrieb, oder Christopher sagt „Stopp“.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6b-20261208_1826 ~/roboter_worktrees/k6b.env
source ~/roboter_worktrees/k6b.env; ls -d "$SH_PR/k6b2w" 2>/dev/null && echo "K6B2W GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Fehlt der Release
oder `k6b.env`, oder gibt es `$SH_PR/k6b2w` schon (anderer Lauf dieses
Auftrags): berichten, Christopher fragen, ohne seine Antwort nichts starten.

## Schritt 1 – Stand holen, ohne Build

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
git diff --stat 593f095 HEAD -- src/ | tail -3; echo "(leer erwartet)"
source ~/roboter_worktrees/k6b.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
mkdir -p "$SH_PR/k6b2w"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die `diff`-Zeile **leer**
(sonst: nichts starten, berichten, Ende – dann braucht es einen Build),
`rc=0`, `SH_REL` zeigt auf `k6b-20261208_1826`. **Jeder ROS-Befehl dieses
Auftrags beginnt mit `source ~/roboter_worktrees/k6b.env`.**

## Schritt 2 – Tests unter Humble

```bash
source ~/roboter_worktrees/k6b.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6b2w/tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 640 bestanden,
9 übersprungen; übersprungen sind Werkzeugtests mit eigenem DDS-Verkehr,
die nur auf Wunsch laufen).
Schlägt etwas fehl: Ausgabe ganz in den Bericht, nichts starten, Ende.

## Schritt 3 – Vorbereitung bei Christopher (Nachricht A)

**A:** „Heute fährt Amadeus wieder nicht. Wir prüfen die neue App und den
NOT-AUS während einer Raumfahrt, ohne Antrieb. Bitte:
1. Die App aus dem Branch neu bauen (Xcode) und aufs iPhone spielen. Meldet
   Xcode einen Fehler: mir den Fehlertext schicken, dann hören wir hier auf.
2. Amadeus im Labor an die Stelle schieben, an der er am 08.12. abends
   (K-6b) stand – dort fand er sich sofort wieder –, oder in die Mitte des
   Labors; Blick in den Raum, nicht in eine Ecke und nicht dicht an eine
   Wand, rundum mindestens 60 cm frei. (Beim ersten Versuch heute früh fand
   er sich an seiner Stelle nicht eindeutig wieder.)
3. Den Not-Halt lösen (die Radsensoren antworten nur dann; kein Programm
   steuert den Antrieb) und in Reichweite lassen.
4. Mindestens einen Meter zur Seite gehen, nicht vor Amadeus, und ihn nicht
   bewegen, bis ich ‚bereit‘ schreibe.
5. Bitte nur diesen einen Agenten am Jetson laufen lassen.
Schreib ‚bereit‘, wenn die App drauf ist und Amadeus steht.“

## Schritt 4 – Start ohne Antrieb

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 15
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed "s|$HOME|~|g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
grep -E "Vollscan" "$D/raumfahrt.log" | sed "s|$HOME|~|g" | cut -c1-200 | tail -n 8 | tee "$D/wiederfinden.txt"
```

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“; `start.txt` mit
der Fassung und „PID …“; keine Fehlerzeile; `zustand1.txt` endet mit
„BEREIT (ohne Antrieb)“ (das Labor hat seit K-6b ein Fahrziel). Hinweise
(„HINWEIS: …“) sperren ohne Antrieb nicht: nichts beenden, in den Bericht.
Steht dort „NICHT BEREIT“: nach 30 s einmal wiederholen (mit der
`grep`-Zeile). Dann:

- **Wiederfinden nicht bestätigt, und `wiederfinden.txt` zeigt „Globaler
  Vollscan-Treffer abgelehnt: Bestenabstand … < 1.150“:** Die Stelle ist
  nicht eindeutig. „Nav2 nicht vollständig aktiv“ (`planner_server` ohne
  Antwort, die übrigen inaktiv) ist dann die Folge, kein eigener Fehler.
  Schritt 9 ohne Nachricht E, danach an Christopher: „Amadeus findet sich an
  dieser Stelle nicht eindeutig wieder. Bitte den Not-Halt drücken, Amadeus
  in die Mitte des Labors schieben (Blick in den Raum), den Not-Halt wieder
  lösen, zur Seite gehen und ‚bereit‘ schreiben.“ Nach seinem „bereit“
  Schritt 4 wiederholen.
- **Wiederfinden bestätigt, aber ein Knoten nicht aktiv:** Schritt 9 ohne
  Nachricht E, Christopher kurz Bescheid geben („Ich starte neu, Amadeus
  bitte nicht bewegen“), dann Schritt 4 wiederholen.
- **Höchstens zwei Neustarts insgesamt.** Danach oder bei jedem anderen
  Grund: Gründe in den Bericht, Schritt 9, Ende.

**Hat `/cmd_vel` einen Abnehmer: sofort Schritt 9.**

## Schritt 5 – Fahrziele mit der neuen App (Nachricht B)

**B:** „Bereit. Amadeus fährt nicht. Bitte im Reiter ‚Karte‘:
1. In der Liste ‚Räume‘ bei **Labor** auf ‚Fahrziel setzen‘ und dann ‚Auf
   der Karte wählen‘ tippen. Die App springt zur Karte; unter der Karte
   steht jetzt, was zu tun ist.
2. Auf eine freie Stelle im Labor tippen, **mindestens 1,5 m von Amadeus
   entfernt**. Ist sie zu eng, steht der Grund direkt unter der Karte; dann
   eine freiere Stelle wählen. Blickrichtung einstellen, ‚Fahrziel
   speichern‘ tippen. Unter der Karte muss erscheinen, dass es gespeichert
   ist.
   Das Labor hat schon ein Fahrziel von gestern; das neue ersetzt es. Steht
   Amadeus genau auf dem alten, zeigt die App beim Labor vielleicht
   ‚Amadeus steht schon am Fahrziel‘ – das ist richtig so, bitte kurz
   melden.
3. Dasselbe für **Küche** und **Wohnzimmer**, wenn es Platz hat auch für
   **Bad** und **Schlafzimmer**. Du kannst einen Raum auch direkt auf der
   Karte antippen; seine Knöpfe erscheinen dann unter der Karte.
Schreib mir bitte kurz, was die Leiste unter der Karte jeweils gezeigt hat
(auch Fehlermeldungen), und ‚fertig‘, wenn die Fahrziele gesetzt sind.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | tee "$D/zustand2.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: je Raum mit Fahrziel „Fahrziel da, im eigenen Raum, Freiraum …
– genug“; mindestens Labor, Küche und Wohnzimmer; letzte Zeile „BEREIT
(ohne Antrieb)“. Fehlt ein Fahrziel, das Christopher gesetzt haben will:
einmal nachfragen, was die Leiste zeigte, und in den Bericht.

## Schritt 6 – Laufende Raumfahrt, NOT-AUS, Abbruch ohne Bewegung (Nachrichten C1, C2)

Zuerst die Beobachtung starten (nur lesen; sie endet, sobald eine laufende
Mission endet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
python3 tools/kartierung/raumauftrag.py --beobachten 300 | tee "$D/auftrag1.txt"; echo "rc=${PIPESTATUS[0]}"
```

**C1:** „Jetzt eine Raumfahrt ohne Antrieb – Amadeus fährt nicht.
1. Den Raum **Labor** auf der Karte antippen und unter der Karte auf
   ‚Hinfahren‘ tippen, dann bestätigen. Die Leiste zeigt, dass die Fahrt
   läuft.
2. Etwa 10 Sekunden warten, dann den **NOT-AUS** drücken. Was zeigt die
   Leiste? Dann den NOT-AUS lösen (zweimal tippen, Rückfrage bestätigen).
Schreib mir, was du gesehen hast, und warte dann auf meine nächste
Nachricht.“

Erwartet in `auftrag1.txt`: „Mission: läuft (running)“, Fahrbefehle auf
`/cmd_vel_nav_raw` ungleich null, `/cmd_vel_nav` und `/cmd_vel` nur null
(`…/0`), „Empfänger /cmd_vel: 0“, nach dem NOT-AUS „NOT-AUS: AKTIV (Halt)“
und „Mission: abgebrochen (canceled)“ mit „NOT-AUS: Raumfahrt beendet.“.
Endet die Raumfahrt sofort mit „Noch 0.00 m bis zum Raumziel“, lag das
Fahrziel am Platz von Amadeus: in den Bericht, Christopher bitten, das
Labor-Fahrziel mindestens 1,5 m entfernt neu zu setzen, dann diesen Schritt
einmal wiederholen.

Nach Christophers Antwort (der NOT-AUS ist gelöst) die zweite Beobachtung
starten und erst dann C2 senden:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
python3 tools/kartierung/raumauftrag.py --beobachten 120 | tee "$D/auftrag2.txt"; echo "rc=${PIPESTATUS[0]}"
```

**C2:** „Noch einmal **Labor** → ‚Hinfahren‘ → bestätigen, und diesmal
**nichts drücken**: Nach etwa einer halben Minute bricht die Fahrt ab, weil
sich Amadeus nicht bewegt. Was zeigt die Leiste dann?“

Erwartet in `auftrag2.txt`: zuerst keine Mission und keine Befehle ungleich
null (das Lösen des NOT-AUS setzt nichts fort), dann „Mission: läuft
(running)“, nach etwa 30 s „Mission: fehlgeschlagen (failed)“.

## Schritt 7 – Kollisionsmonitor: Halt und Gegentest (Nachricht D)

Nur wenn `/cmd_vel` keinen Abnehmer hat:

```bash
source ~/roboter_worktrees/k6b.env; ros2 topic info /cmd_vel | tee "$SH_PR/k6b2w/cmd_vel_info.txt"
```

Erwartet: `Subscription count: 0`. Sonst: kein Testbefehl, Schritt 9.

**D1:** „Bitte stell dich direkt vor Amadeus, die Knie höchstens eine
Handbreit vor seiner Vorderkante, bleib stehen und schreib ‚stehe davor‘.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
( timeout 12 ros2 topic pub -r 10 /cmd_vel_smoothed geometry_msgs/msg/Twist "{linear: {x: 0.05}}" > /dev/null 2>&1 & )
python3 tools/kartierung/raumauftrag.py --beobachten 10 | tee "$D/monitor_davor.txt"
grep -c "Robot to stop due to StopVorne" "$D/raumfahrt.log"
```

**D2:** „Danke. Jetzt bitte mindestens einen Meter **zur Seite** gehen, nicht
vor Amadeus und nicht hinter ihm, und ‚bin weg‘ schreiben.“

Nach seiner Antwort erst prüfen, dass vorne frei ist:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | grep -E "Laserpunkte im Haltebereich" | tee "$D/vorne_frei.txt"
```

Steht dort nicht „Laserpunkte im Haltebereich: 0“: Christopher noch einmal
bitten, zur Seite zu gehen, und wiederholen (höchstens zweimal). Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
( timeout 12 ros2 topic pub -r 10 /cmd_vel_smoothed geometry_msgs/msg/Twist "{linear: {x: 0.05}}" > /dev/null 2>&1 & )
python3 tools/kartierung/raumauftrag.py --beobachten 10 | tee "$D/monitor_frei.txt"
```

Erwartet: mit Christopher davor auf `/cmd_vel` keine Befehle ungleich null
(`…/0`) und eine neue Zeile „Robot to stop due to StopVorne polygon“; ohne
ihn auf `/cmd_vel` Befehle ungleich null (etwa 10 je Sekunde; dazwischen
Nullen des Glätters). In beiden Fällen `/cmd_vel` ohne Abnehmer.

## Schritt 8 – Zustand am Ende

Erst wenn der Testbefehl vorbei ist (12 s):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb | tee "$D/zustand3.txt"; echo "rc=${PIPESTATUS[0]}"
```

## Schritt 9 – Ende (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6b2w"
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

Datei `~/handkartierung_bericht_k6b2w.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 2, `tests.txt`.
2. Christophers Antworten auf A bis E wörtlich, besonders was die Leiste
   unter der Karte jeweils zeigte.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1.txt`, `wiederfinden.txt`, `zustand2.txt`, `zustand3.txt`
   ganz**; bei Neustarts je Start dieselben Dateien (vorher umbenennen).
4. **`auftrag1.txt` und `auftrag2.txt` ganz**; **`cmd_vel_info.txt`,
   `monitor_davor.txt`, `vorne_frei.txt`, `monitor_frei.txt` ganz**, die Zahl
   der StopVorne-Zeilen vorher und nachher.
5. Schritt 9: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Traceback, ERROR.
6. Alles, was nicht lief oder abwich, und jede Meldung Christophers außer
   der Reihe.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

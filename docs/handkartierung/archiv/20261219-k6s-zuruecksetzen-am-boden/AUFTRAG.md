# Aktueller Auftrag der Handkartierung: K-6s – Zurücksetzen am Boden: 40 cm gerade rückwärts im freien Labor (mit Antrieb, freigegeben am 19.12.2026) – ausgeführt am 19.12.2026, archiviert

Das Datum in der Überschrift ist der Tag, an dem der Auftrag festgehalten
wurde. Freigegeben ist die Probe erst mit Christophers Antwort auf
Nachricht A.

**Festgehalten am 19.12.2026.** Nach K-6r schrieb Christopher wörtlich
(KONZEPT 10.35): „Schreibe mir erst den Prompt fürs Probefahren mit
zurücksetzen und danach bauen wir das mit dem Haltepunkt.“ Dies ist der
nächste Schritt des roten Fadens aus KONZEPT 10.24: nach der Probe auf dem
Bock (FK-P, K-6r) die Probe am Boden (FK-L). Er wird aktiv, sobald
Christopher ihn übergibt. **Freigegeben ist die Probe erst mit Christophers
ausdrücklicher Antwort „Probe freigegeben“ auf Nachricht A** (wörtlich mit
Datum und Uhrzeit in den Bericht); ohne sie startet nichts mit Antrieb. Er
läuft auf dem **Jetson**, **mit Antrieb**, **am Boden im freien Labor**,
**ohne Build** (Release `k6q-20261218_2332` mit `k6q.env`; an den Teilen,
die die Probe nutzt, hat sich seit dem Build von K-6q, `3e3faff`, nichts
geändert. Schritt 1 prüft das).

**Warum es ihn gibt:** Das Zurücksetzen fährt gerade rückwärts, höchstens
0,40 m mit 0,036 m/s. Auf dem Bock (K-6r) liefen beide Räder in 15
Wiederholungen gleich an (Unterschied höchstens 0,05 s, Grenze 0,20 s), der
Nachlauf lag bei höchstens 0,010 m, und der Kollisionsmonitor ließ die
Rückwärtsfahrt durch. **Der Durchgang brach aber in der letzten Phase ab**
(der Laser konnte zweimal nichts beurteilen) und ist nach dem Auftrag kein
Beleg. Ob Amadeus am Boden gerade zurücksetzt, hat noch niemand gemessen.
Diese Probe misst es: Strecke, seitlicher Versatz und Drehung auf 0,40 m.
Erst danach setzt ein Commit in der Cloud den Beleg (`RUECKWAERTS_PROBE`),
ohne den keine Raumfahrt mit `--freikommen` und Antrieb startet. **Dieser
Auftrag ändert keine Konstante.**

**Was heute noch nicht kommt:** Das selbständige Zurücksetzen an einer Tür.
So wie es gebaut ist, hätte es bei den 22 Halten aus K-6q kein einziges Mal
ausgelöst (KONZEPT 2.38); der Umbau dafür steht aus. Heute fährt Amadeus
nur auf Befehl des Werkzeugs gerade zurück.

**Was dabei passiert:** Amadeus steht am Boden im freien Labor und fährt je
Durchgang einmal **gerade rückwärts, 40 cm, langsam** (3,6 cm in der
Sekunde, etwa 11 Sekunden), dann steht er. Höchstens drei Durchgänge, jeder
erst nach Christophers „los“. Kein Regler, kein Fahrtor, keine Karte: Nach
hinten sieht Amadeus nichts; den Platz hinter ihm sichert Christopher.

**Fragen dieses Auftrags** (beantwortet die Ausgabe des Werkzeugs, nicht der
Agent durch Deuten):
1. Wie weit fuhr er je Durchgang, wie weit seitlich, wie viel Drehung
   (Zeile „Phase L …: … Strecke … m, seitlich … m, Gier … Grad“)?
2. Laufen beide Räder am Boden gleich an, wie groß sind Verzug und
   Nachlauf?
3. Reicht der Kollisionsmonitor rückwärts durch?
4. Gibt das Werkzeug den Vorschlag „Beleg (RUECKWAERTS_PROBE): dieses
   Archiv“?
5. Gab es Aussetzer von Kreisel oder Radsensoren (Abbruch mit „Radsensoren
   nicht gesund“, „Kreisel fehlt“, „Zustand … veraltet“)?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.38, 10.16, 10.19, 10.20, 10.24, 10.34, 10.35), MASTERPLAN §9.1 (dieser Realtest ändert kein Verhalten, er misst) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; die Teile der Probe (`src/robot_bringup`, `src/base_hardware`, `src/amadeus_lidar_bringup`, `src/robot_state_estimation`, `freikommen_gleichlauf.py`, `tools/kartierung/freikommen_probe.py`, `antriebsprobe_richtung.py`) gleich `3e3faff` (Build von K-6q); Release `~/.local/share/amadeus/releases/k6q-20261218_2332` mit `~/roboter_worktrees/k6q.env` (unverändert) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6s.md` mit der ganzen Ausgabe der Probe und Christophers Beobachtungen |
| Nicht-Ziele | keine Raumfahrt, kein `--freikommen`, kein Nav2, kein App-Betrieb, kein selbständiges Zurücksetzen an einer Tür; keine andere Bewegung als das Programm FK-L (gerade rückwärts, höchstens 0,42 m je Durchgang); kein Build, keine Änderung an Code, Parametern, Konstanten, `k6q.env` oder Releases außer dem neuen Prüfordner `$SH_PR/k6s`; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 bag`; die Proben (`fkl*.json`) nicht hochladen, nicht in den Bericht (sie enthalten Lagen der Odometrie) |
| Rückfall | Neu am Jetson nur `$SH_PR/k6s/` (Prüfordner von `k6q.env`) und der Bericht; löschen genügt. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter |
| Bereich und Freigabe | **Nur im freien Labor, nur gerade rückwärts:** Amadeus steht am Boden, **hinter ihm mindestens 2 m frei** (drei Durchgänge zu je höchstens 0,42 m und Reserve), vor ihm mindestens 0,5 m und je Seite mindestens 0,5 m frei, der Boden eben, keine Schwelle, kein Kabel, kein Teppichrand in seinem Weg; höchstens drei Durchgänge des Programms FK-L. LAB-1 deckt das nicht (das Werkzeug sendet hinter dem Fahrtor in den Glätter, und nach hinten sieht Amadeus nichts); freigegeben wird es durch Christophers Antwort „Probe freigegeben“ auf Nachricht A. Bedingungen: außer Christopher niemand im Labor, auch kein Tier; Christopher steht **seitlich**, mindestens einen Meter entfernt, nie hinter Amadeus und nie in seinem Weg; Funk-Not-Halt in Christophers Hand (sonst der Not-Halt am Roboter in zwei Schritten erreichbar, ohne hinter Amadeus zu treten); nur dieser eine Agent am Jetson |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (jeder Befehl auf
  `/cmd_vel*` führe den Antrieb), kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, keine
  Raumfahrt, kein App-Betrieb, kein `systemctl start/stop`, kein `colcon`.
- **Alle Blöcke ab Schritt 2** mit einem Zeitlimit von 600000 ms ausführen.
- **Jeder Befehlsblock läuft in einer neuen Shell** und wird genau so
  ausgeführt, wie er unten steht (ab Schritt 4 beginnt jeder mit `cd`,
  `source ~/roboter_worktrees/k6q.env` und `D="$SH_PR/k6s"`); nichts
  weglassen, nichts ergänzen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- Signale nur als **genau ein** SIGINT je Start an den geprüften Start
  (Schritt 7); kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe. Das Werkzeug selbst endet von allein (oder über sein
  `timeout`).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B1, B2, D, E,
  F, N (unten) und die Abbruch-Nachricht X, und Rückfragen in den Fällen
  dieser Regeln und Schritte (auch „Ist der Not-Halt am Roboter gelöst?“
  und die Bitte zum Umstellen in Schritt 4). **Nach A, B1, B2, D, N und
  jeder Rückfrage auf seine Antwort warten**; nach E, F und X nicht. Seine
  Antworten wörtlich mit der Uhrzeit, zu der der Agent sie liest
  (`date +%T`), in den Bericht.
- **Abbruch-Nachricht X** (danach sofort, ohne auf Antwort zu warten,
  Schritt 7): „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
  drücken.“ – wenn eine Ausgabe des Werkzeugs (Vorprüfung, Probe oder
  Nachprüfung) eines dieser Wörter enthält: „Kreisel misst Drehung“,
  „Laser sieht Bewegung“, „dreht schon“, „fremder Sender“, „fremde Sender“,
  „fremde Empfänger“, „sendet schon jemand“; oder wenn Christopher meldet,
  dass Amadeus schief fährt, etwas berührt, weiter als etwa einen halben
  Meter fährt, nach dem Halt weiterrollt oder jemand hinter ihn tritt.
- **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt): kein X,
  keine Frage D, kein weiterer Durchgang, sofort Schritt 7.
- Ein Durchgang, der mit „ABBRUCH“ endet, wird **nicht wiederholt**; dann
  gibt es auch keinen weiteren Durchgang. Höchstens drei Durchgänge.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6q-20261218_2332 ~/roboter_worktrees/k6q.env 2>&1 | sed "s|$HOME|~|g"
(source ~/roboter_worktrees/k6q.env; [ -e "$SH_PR/k6s" ] && echo "GIBT ES SCHON: k6s" || echo "k6s frei")
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); beide Pfade aus `ls`
vorhanden; „k6s frei“; mindestens **2** GB frei; `git status` gibt nichts
aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt das Release oder `k6q.env`, steht „GIBT ES SCHON: k6s“ da, oder
  zeigt `git status` etwas: berichten, Christopher fragen, ohne seine
  Antwort nichts starten.
- Weniger als 2 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6s.md && head -n 1 /tmp/auftrag_k6s.md
```

Erwartet: die Überschrift dieses Auftrags (K-6s). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Teile der Probe seit dem Build von K-6q: $(git diff --stat 3e3faff HEAD -- src/robot_bringup src/base_hardware src/amadeus_lidar_bringup src/robot_state_estimation src/robot_navigation/robot_navigation/freikommen_gleichlauf.py tools/kartierung/freikommen_probe.py tools/kartierung/antriebsprobe_richtung.py | wc -l) Zeilen"
grep -cF "RUECK_MAX_M = 0.40" src/robot_navigation/robot_navigation/freikommen_spur.py
grep -cF "ANHALTEWEG_M = 0.02" src/robot_navigation/robot_navigation/freikommen_spur.py
grep -cF "STUFEN = {'FK-P': 'aufgebockt', 'FK-L': 'freies Labor'}" tools/kartierung/freikommen_probe.py
grep -cF "V_RUECK = -0.036" tools/kartierung/freikommen_probe.py
grep -cF "RUECKWAERTS_PROBE: Optional[str] = None" src/robot_navigation/robot_navigation/freikommen_spur.py
grep -cF "ARGUMENTE = ('antrieb', 'stillstand_bestaetigt')" src/robot_bringup/launch/freikommen_probe.launch.py
(source ~/roboter_worktrees/k6q.env; I="$SH_REL/product-install/robot_bringup/share/robot_bringup"
 for d in launch/freikommen_probe.launch.py config/nav2_freikommen.yaml config/kollisionsmonitor_raumfahrt.yaml launch/raumfahrt_basis.launch.py; do
   cmp -s "$I/$d" "src/robot_bringup/$d" && echo "gleich: $d" || echo "ANDERS: $d"; done)
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Teile der Probe seit dem Build von K-6q: 0 Zeilen“ (dann passt
das Release; andere Teile dürfen sich geändert haben, die Probe startet
sie nicht), sechsmal `1` und viermal „gleich: …“. Jede Abweichung:
nichts starten, berichten, Ende.

## Schritt 2 – Tests unter Humble und Probelauf am Modell

```bash
source ~/roboter_worktrees/k6q.env && cd "$SH_SRC" && mkdir -p "$SH_PR/k6s" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=228 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_freikommen_probe.py tools/kartierung/test_freikommen_probe_ros.py \
  2>&1 | tail -3 | tee "$SH_PR/k6s/tests.txt"
python3 tools/kartierung/freikommen_probe.py --modell --stufe FK-L 2>&1 | tail -n 4 | tee "$SH_PR/k6s/modell.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 64 bestanden; die
Zahl ist nur ein Anhalt); der Probelauf am Modell (ohne Roboter, ohne
Antrieb) zeigt eine Zeile „Phase L (freies Labor: 0,40 m gerade
rückwärts): … Strecke 0,391 m, seitlich 0,000 m, Gier 0,0 Grad“ und endet mit „Vorschlag Beleg (RUECKWAERTS_PROBE): dieses Archiv – …“
und „Die Konstanten setzt ein eigener Commit …“. Schlägt etwas fehl:
Ausgabe ganz in den Bericht, nichts starten, Ende.

## Schritt 3 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute probieren wir das Zurücksetzen am Boden: Amadeus fährt im
Labor **gerade rückwärts, 40 cm, langsam** (etwa 11 Sekunden), dann steht
er. Das ist die letzte Messung, bevor er sich an engen Stellen selbst durch
Zurücksetzen befreien darf. **Dazu musst du wissen:** Die Probe auf dem Bock
von heute Mittag lief in 15 Wiederholungen sauber (beide Räder gleich,
Nachlauf höchstens 1 cm), brach aber in der letzten Phase ab, weil der
Laser nichts beurteilen konnte; nach dem Auftrag zählt sie damit nicht als
Beleg. Mit deiner Freigabe lässt du die Probe am Boden trotzdem zu.
**Nach hinten sieht Amadeus nichts** – den Platz hinter ihm sicherst du.
Das selbständige Zurücksetzen an einer Tür kommt heute noch nicht; dafür
baue ich danach in der Cloud noch um. Bitte:
1. Amadeus im Labor so auf den Boden stellen, dass **hinter ihm mindestens
   2 m frei** sind, vor ihm mindestens 50 cm und links und rechts je
   mindestens 50 cm. Der Boden in seinem Weg ist eben: keine Schwelle, kein
   Kabel, kein Teppichrand.
2. Außer dir ist niemand im Labor, auch kein Tier.
3. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen und dich **seitlich** stellen,
   mindestens einen Meter entfernt, **nie hinter Amadeus**; hast du den
   Funk-Not-Halt nicht, so stehen, dass du den Not-Halt am Roboter mit zwei
   Schritten erreichst, ohne hinter ihn zu treten.
4. Amadeus ab jetzt nicht mehr berühren: Beim Start misst der Kreisel
   seinen Nullpunkt. Ich starte zuerst nur die Basis (etwa 1 Minute, er
   bewegt sich dabei nicht) und frage dich vor jedem Durchgang.
5. Geplant sind bis zu drei Durchgänge, jeder erst nach deinem ‚los‘. Er
   setzt jedes Mal dort an, wo er gerade steht; bitte zwischen den
   Durchgängen nicht verschieben.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.

**Fährt er schief, weiter als etwa einen halben Meter, rollt er nach dem
Halt weiter, berührt er etwas oder tritt jemand hinter ihn: sofort
Funk-Not-Halt bzw. Not-Halt am Roboter, erst dann mir ‚Stopp‘ schreiben.**
Während eines Durchgangs lese ich deine Nachrichten erst danach. Der NOT-AUS
der App wirkt heute nicht (kein App-Betrieb). Schau bitte hin, ob er gerade
fährt und sauber anhält; ich frage dich danach. Wenn du die Probe so
freigibst, schreib bitte **‚Probe freigegeben‘** und **‚bereit‘**, sobald
Amadeus steht und du an deinem Platz bist.“

Ohne die ausdrückliche Antwort „Probe freigegeben“ (oder eindeutig
gleichbedeutend, etwa „freigegeben“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 4
erst, wenn Christopher „Probe freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 4 – Kette der Probe mit Antrieb starten

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"; mkdir -p "$D"
if python3 tools/kartierung/roboterknoten.py --still && python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft > /dev/null; then
  nohup env --default-signal=INT ros2 launch robot_bringup freikommen_probe.launch.py \
    antrieb:=true stillstand_bestaetigt:=true > "$D/start.log" 2>&1 < /dev/null &
  echo $! > "$D/start.pid"; echo "PID $(cat "$D/start.pid")"; sleep 60
  grep -E "Antriebsprobe rückwärts MIT Antrieb|Raumfahrt-Basis MIT Antrieb|Anfahrverhalten bestaetigt" "$D/start.log" | sed -E "s|$HOME|~|g" | cut -c1-200
  grep -E "\[ERROR\]|Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
  python3 tools/kartierung/freikommen_probe.py --stufe FK-L --nur-vorpruefung 2>&1 | tee "$D/vorpruefung1.txt"; echo "rc=${PIPESTATUS[0]}"
else
  echo "LÄUFT SCHON – nichts gestartet"
fi
```

Erwartet: kein „LÄUFT SCHON“. Im Protokoll stehen „Antriebsprobe rückwärts
MIT Antrieb: Kette ab dem Glätter ohne Fahrtor. …“, „Raumfahrt-Basis MIT
Antrieb …“ und „Anfahrverhalten bestaetigt: Beschleunigen 100 ms, Bremsen
100 ms, …“; keine Fehlerzeile. `vorpruefung1.txt` endet mit „Vorprüfung:
frei“, Rückgabe 0.

- **„LÄUFT SCHON“:** nichts starten, nichts beenden; Christopher fragen,
  was da läuft (Regel „nur dieser eine Agent“), Frage und Antwort in den
  Bericht; dann **F** (unten), Ende.
- **Nicht frei, und alle Gründe sind „Kreisel fehlt oder ist veraltet“,
  „Zustand von base_hardware fehlt oder ist veraltet“, „Odometrie … fehlt
  oder ist veraltet“, „Laser … fehlt oder ist veraltet“ oder „… hört nicht
  auf /cmd_vel_nav“ (die Kette kommt nach 10 s, der Antrieb nach 24 s):**
  alle 20 s diesen Block wiederholen (`vorpruefung1b.txt`,
  `vorpruefung1c.txt` …), höchstens 2 Minuten:

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"; V=vorpruefung1b
  grep -E "Antriebsprobe rückwärts MIT Antrieb|Raumfahrt-Basis MIT Antrieb|Anfahrverhalten bestaetigt" "$D/start.log" | sed -E "s|$HOME|~|g" | cut -c1-200
  python3 tools/kartierung/freikommen_probe.py --stufe FK-L --nur-vorpruefung 2>&1 | tee "$D/$V.txt"; echo "rc=${PIPESTATUS[0]}"
  ```

- **Nicht frei mit „Basis gesperrt bis Neustart“, „RS485 nicht bereit“,
  „Radsensoren nicht gesund“, „encoder_position_… fehlt“, „Stillstand nicht
  messbar“, „Anfahrzeit … ms statt 100 ms“, „Parameter von base_hardware
  nicht lesbar“ oder „Laser … nicht beurteilbar“** (und sonst nur Gründe
  aus dem Punkt davor): Das heilt nicht durch Warten, oft aber durch einen
  Neustart (etwa wenn der Not-Halt am Roboter beim Start gedrückt war).
  Schritt 7 **ohne Nachricht E**; läuft danach noch etwas: kein Neustart,
  **F**, Ende. Sonst einmal fragen und auf die Antwort warten – bei „Laser …
  nicht beurteilbar“: „Bitte stell Amadeus mitten ins Labor, hinter
  ihm mindestens 2 m und vor ihm mindestens 50 cm frei.“, sonst: „Ist
  der Not-Halt am Roboter gelöst?“ (wenn nicht: bitten, ihn zu lösen).
  Dann **N:** „Ich starte die Basis neu, Amadeus bitte nicht berühren.
  Schreib ‚bereit‘, wenn du wieder an deinem Platz stehst.“, auf „bereit“
  warten, die Dateien beiseitelegen und Schritt 4 **einmal** wiederholen:

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"
  mkdir "$D/start1" && mv "$D"/start.log "$D"/start.pid "$D"/vorpruefung1*.txt "$D"/ende.txt "$D/start1/" 2>/dev/null; ls "$D/start1"
  ```

  Nach dem Neustart gelten dieselben Punkte, aber ohne weiteren Neustart
  (statt dessen **F**).
- **Ein Grund mit einem Wort aus der Regel zu X:** **X**, Schritt 7.
- **„Vorprüfung: frei“, aber eine der drei Startzeilen fehlt, in der
  dritten steht nicht „Beschleunigen 100 ms, Bremsen 100 ms“, oder es gibt
  eine Fehlerzeile von `velocity_smoother`, `collision_monitor` oder
  `lifecycle_manager_freikommen_probe`:** Die Vorprüfung sieht nicht, ob
  Glätter und Kollisionsmonitor wirklich arbeiten. Nicht weitermachen,
  Zeilen in den Bericht, Schritt 7 **ohne Nachricht E**, dann **F**, Ende.
  Fehlerzeilen anderer Knoten: in den Bericht; weiter, wenn die Vorprüfung
  frei ist.
- **„… lässt rückwärts nicht durch (min_velocity …)“, „NOT-AUS gemeldet“
  (in diesem Start sendet niemand einen NOT-AUS), jeder andere Grund, oder
  nach 2 Minuten nicht frei:** Gründe in den Bericht, Schritt 7 **ohne
  Nachricht E**, dann **F:** „Die Probe findet heute nicht statt (Gründe im
  Bericht). Bitte den Not-Halt am Roboter drücken.“, Ende.

## Schritt 5 – Erster Durchgang (Nachricht B1)

**B1:** „Die Basis läuft, die Prüfung ist frei. Gleich fährt Amadeus etwa
11 Sekunden lang langsam **gerade rückwärts**, 40 cm, und hält dann an.
Bitte seitlich bleiben, niemand hinter ihm, Funk-Not-Halt in der Hand.
Während dieser Zeit lese ich keine Nachrichten: Bei jedem Problem zuerst
den Funk-Not-Halt drücken, dann schreiben. Schreib **‚los‘**, wenn ich
anfangen soll.“

Nach „los“ (oder eindeutig gleichbedeutend):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"
timeout -s INT 120 python3 tools/kartierung/freikommen_probe.py --stufe FK-L --freigabe FK-L --freies-labor \
  --json "$D/fkl1.json" 2>&1 | tee "$D/fkl1.txt"; echo "rc=${PIPESTATUS[0]}"
sleep 2
python3 tools/kartierung/freikommen_probe.py --stufe FK-L --nur-vorpruefung 2>&1 | tee "$D/nach1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: „Vorprüfung frei; Probe FK-L beginnt.“, eine Zeile „Phase L
(1/1): …“, danach die Auswertungszeile „Phase L (freies Labor: 0,40 m
gerade rückwärts): links Verzug … s, 90 % nach … s, Nachlauf … m in … s;
rechts Verzug …; Anlaufunterschied … s; Gleichlauf …; Rampe des Glätters
auf … m/s², ab … m/s²; Monitor reicht rückwärts durch; Strecke … m,
seitlich … m, Gier … Grad“, dazu „Vorschlag Anhalteweg (ANHALTEWEG_M): …“,
„Vorschlag Frist ohne Fortschritt: …“, „Vorschlag Beleg
(RUECKWAERTS_PROBE): …“ oder „KEIN Vorschlag Beleg …“ und „Die Konstanten
setzt ein eigener Commit …“; Rückgabe 0; danach `nach1.txt` mit
„Vorprüfung: frei“ (Amadeus steht wieder).

- **Ein Wort aus der Regel zu X** in `fkl1.txt` oder `nach1.txt`: **X**,
  Schritt 7.
- **Jeder andere „ABBRUCH“** (auch „vor dem Start“, „Signal“, „Strecke
  über …“, „seitlich …“ oder „base_hardware: …“, etwa nach einem
  Funk-Not-Halt) oder eine andere Rückgabe als 0: kein weiterer Durchgang; hat Christopher „Stopp“
  geschrieben, gilt die Regel dazu, sonst Frage D; dann Schritt 7.
- **Eine Auswertungszeile mit „nicht auswertbar“, „Monitor reicht NICHT
  rückwärts durch“ oder „Monitor nicht gemessen“:** Die Räder liefen dort
  nicht wie geplant (etwa weil vor Amadeus etwas im Haltebereich stand).
  Das ist ein Ergebnis, kein Abbruch: so in den Bericht, Frage D, kein
  weiterer Durchgang, dann Schritt 7.
- Steht „KEIN Vorschlag Beleg“ oder „NICHT FAHREN“ da: so in den Bericht;
  das ist ein Ergebnis, kein Abbruch.

## Schritt 6 – Beobachtung (Nachricht D) und höchstens zwei weitere Durchgänge (Nachricht B2)

**D:** „Danke, der Durchgang ist fertig. Was hast du gesehen: Fuhr er
gerade zurück oder zog er zur Seite, hat er sich gedreht, hielt er sauber
an oder ruckte oder nickte er, lief ein Rad später an? Kurz beschreiben
oder ‚alles gut‘. Und: Sind hinter ihm noch mindestens 1 m frei, und soll
ich noch einen Durchgang fahren? Schreib ‚noch einer‘ oder ‚fertig‘.“ Die
Antwort wörtlich in den Bericht.

Einen weiteren Durchgang nur, wenn der vorige ohne „ABBRUCH“ mit Rückgabe 0
endete, sein `nach*.txt` mit „Vorprüfung: frei“ endet, keine
Auswertungszeile „nicht auswertbar“, „Monitor reicht NICHT rückwärts durch“
oder „Monitor nicht gemessen“ enthält, Christopher nichts Auffälliges
meldet (schief, Ruck, Nicken, Berührung) **und** „noch einer“ schreibt;
höchstens drei Durchgänge zusammen. Dann **B2:** „Gut, noch ein Durchgang:
wieder etwa 11 Sekunden gerade rückwärts, 40 cm. Bitte seitlich bleiben,
niemand hinter ihm, Funk-Not-Halt in der Hand. Schreib **‚los‘**, wenn ich
anfangen soll.“ Nach „los“ (für den dritten Durchgang überall `2` durch `3`
ersetzen: `fkl3.json`, `fkl3.txt`, `nach3.txt`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"
timeout -s INT 120 python3 tools/kartierung/freikommen_probe.py --stufe FK-L --freigabe FK-L --freies-labor \
  --json "$D/fkl2.json" 2>&1 | tee "$D/fkl2.txt"; echo "rc=${PIPESTATUS[0]}"
sleep 2
python3 tools/kartierung/freikommen_probe.py --stufe FK-L --nur-vorpruefung 2>&1 | tee "$D/nach2.txt"; echo "rc=${PIPESTATUS[0]}"
```

Dieselben Regeln wie in Schritt 5 (mit den Dateien des Durchgangs); danach
noch einmal **D** (außer nach X oder „Stopp“; nach dem dritten Durchgang
ohne die Frage nach einem weiteren), dann je nach Antwort noch ein
Durchgang oder Schritt 7.

## Schritt 7 – Ende (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"
P=$(cat "$D/start.pid" 2>/dev/null)
if [ -n "$P" ] && tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*freikommen_probe.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID ${P:-?} ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee "$D/ende.txt"; echo "laeuft=${PIPESTATUS[0]}"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/start.log" 2>/dev/null)"; done | tee -a "$D/ende.txt"
echo "Traceback: $(grep -c Traceback "$D/start.log" 2>/dev/null)  ERROR: $(grep -c '\[ERROR\]' "$D/start.log" 2>/dev/null)" | tee -a "$D/ende.txt"
grep -E "\[ERROR\]" "$D/start.log" 2>/dev/null | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; diesen Block alle 15 s wiederholen, bis 90 s nach dem
SIGINT; bleibt etwas übrig: in den Bericht.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6q.env; D="$SH_PR/k6s"
sleep 15; python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"; echo "laeuft=${PIPESTATUS[0]}"
```

Danach – außer in den Fällen „ohne Nachricht E“ aus Schritt 4 – **E:**
„Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Den Bericht
bekommst du gleich.“

## Schritt 8 – Bericht

Datei `~/handkartierung_bericht_k6s.md`, ohne Karten, Koordinaten und
Adressen, Pfade mit `~`, nur Texte der Werkzeuge:

1. Stand (HEAD), Schritte 0 bis 2 (Ausgaben, `tests.txt`, `modell.txt`);
   Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. Schritt 4: die Zeilen aus `start.log`, Fehlerzeilen,
   `vorpruefung1*.txt` ganz; bei einem Neustart auch die Dateien aus
   `start1/`, die Frage, Christophers Antwort und der Grund.
3. **`fkl1.txt` ganz** (und `fkl2.txt`, `fkl3.txt`, falls es weitere
   Durchgänge gab), `nach1.txt` (`nach2.txt`, `nach3.txt`), Christophers
   Antworten auf D wörtlich.
4. Schritt 7: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art,
   Traceback.
5. Antworten auf die Fragen 1 bis 5, **jeweils nur mit den Zahlen und
   Sätzen des Werkzeugs** (keine eigene Deutung). **Nach einem „ABBRUCH“**
   heißt die Antwort auf die Fragen dieses Durchgangs „nicht vollständig gemessen
   (ABBRUCH: …)“; die Vorschlagszeilen stehen dann nur in `fkl*.txt`, ein
   Durchgang mit ABBRUCH ist kein Beleg. Dazu alles, was nicht lief oder
   abwich, und welche Nachrichten F, N, X gesendet wurden und warum.

Die Proben (`$SH_PR/k6s/fkl*.json`) bleiben am Jetson liegen; nicht
löschen, nicht kopieren, nicht in den Bericht.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6s fertig, Bericht
unter ~/handkartierung_bericht_k6s.md.“

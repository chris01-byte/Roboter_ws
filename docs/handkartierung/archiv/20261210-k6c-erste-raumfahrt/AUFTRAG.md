# Aktueller Auftrag der Handkartierung: K-6c – Erste Raumfahrt im Labor (mit Antrieb, freigegeben am 09.12.2026) – ausgeführt am 10.12.2026, archiviert

**Festgehalten am 09.12.2026** im Rahmen der Entscheidungen vom 07.12.2026
(KONZEPT 10.6, wörtlich: „Die Nahbereichssensoren bleiben erstmal deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“)
und 08.12.2026 (KONZEPT 10.7, wörtlich: „nein Amadeus soll bei Verbindungsabriss nicht anhalten!“).
Er wird aktiv, sobald der Projektinhaber ihn übergibt. **Freigegeben ist
die Fahrt erst mit Christophers ausdrücklicher Antwort „Fahrt freigegeben“
auf Nachricht A** (wörtlich mit Datum und Uhrzeit in den Bericht); ohne
sie startet nichts mit Antrieb. Er läuft auf dem **Jetson**, **mit
Antrieb**, mit dem vorhandenen Release `k6b-20261208_1826` (kein Build).
**Amadeus fährt selbst** – nur im Labor, nur zum Fahrziel „Labor“, und nur,
wenn Christopher in der App „Hinfahren“ tippt.

**Warum es ihn gibt:** K-6b2 (09.12.2026, ohne Antrieb,
[Archiv](archiv/20261209-k6b2w-fahrziele-notaus/)) hat alle Voraussetzungen
aus 10.6 erfüllt: In der Mitte des Labors findet sich Amadeus eindeutig
wieder, Fahrziele kommen mit der App an, der NOT-AUS der App beendet eine
laufende Raumfahrt, der Kollisionsmonitor hält mit dem Laser. Neu ist jetzt
**genau eines** (MASTERPLAN §9.1): der Antrieb. Seit K-6b2 sind nur
Prüfwerkzeuge dazugekommen: die datierte Freigabe in der Überschrift, der
Grund beim Wiederfinden, `use_sim_time` (`raumfahrt_pruefen.py`) und Weg und
Nachlauf nach dem NOT-AUS aus der Odometrie (`raumauftrag.py`). Produktcode
unter `src/` ist seit dem Build unverändert.

**Wie Amadeus anhält:** Der NOT-AUS der App wirkt über das Fahrtor (es gibt
dann nur noch Nullbefehle weiter, der Glätter bremst mit 0,3 m/s², der
Antrieb in 0,4 s) und beendet die Raumfahrt. Auf Glätter, Kollisionsmonitor
und Antrieb selbst wirkt er nicht, und ohne Verbindung zur App gar nicht
(10.7). Unabhängig davon halten der **Funk-Not-Halt** bzw. der **Not-Halt
am Roboter** (Strom des Antriebs) und ein SIGINT an den Start (der Antrieb
schreibt beim Beenden Stillstand; ohne neue Befehle hält er nach 0,25 s).

**Fragen dieses Auftrags:**
1. Steht Amadeus nach dem NOT-AUS der App während einer Fahrt sofort, und
   wie weit rollt er noch (Nachlauf laut Odometrie)? Setzt das Lösen nichts
   fort?
2. Fährt Amadeus mit Antrieb von der Stelle nach der ersten Fahrt selbst zum
   Fahrziel „Labor“ und meldet die Mission „erfolgreich“?
3. Bleibt die Prüfung mit Antrieb vor und nach den Fahrten BEREIT, und
   kommt der Kollisionsmonitor im freien Labor ohne Halt aus?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.13, 9, 10.6, 10.7), MASTERPLAN §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; **kein Build**: Release `k6b-20261208_1826` über `~/roboter_worktrees/k6b.env` (gebaut aus `593f095`; `src/` seither unverändert, Schritt 1 prüft das); Karte `wohnung/20261207T140133130753Z-2a35c5c2672e`; Fahrziel „Labor“ aus K-6b2 (0,67 m frei, etwa 1,95 m von der Labormitte); App aus K-6b2 |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6c.md` |
| Nicht-Ziele | keine Fahrt außerhalb des Labors, keine Tür, kein anderes Fahrziel; Fahrziele und Räume nicht ändern; kein Kollisionstest mit Antrieb; kein `ros2 topic pub`, kein `ros2 param set`, kein `ros2 action send_goal`; kein Build, keine Änderung an Code, Releases oder Umgebungsdateien |
| Rückfall | Neu am Jetson: `$SH_PR/k6c/` und der Bericht. Release, `k6b.env` und die Ordner früherer Aufträge bleiben unverändert. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter, NOT-AUS der App |
| Bereich und Freigabe | **Mit Antrieb, nur im Labor:** Raumfahrten nur zum Fahrziel „Labor“: die erste mit NOT-AUS (einmal wiederholbar, wenn der NOT-AUS zu früh kam), dann eine bis zum Ziel – höchstens drei, Start in der Labormitte, ausgelöst nur von Christopher in der App. Rahmen: Entscheidungen 07.12. und 08.12.2026 (oben, wörtlich). LAB-1 deckt diese Fahrt nicht; freigegeben wird sie durch Christophers Antwort „Fahrt freigegeben“ auf Nachricht A. Bedingungen: außer Christopher niemand im Labor, auch kein Tier; der Weg zum Fahrziel frei geräumt; Christopher im Labor, seitlich, mit Abstand zum Weg, NOT-AUS der App und Funk-Not-Halt (sonst der Not-Halt am Roboter in zwei, drei Schritten) griffbereit |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (mit Antrieb führe jeder
  Befehl auf `/cmd_vel*` den Antrieb), kein `ros2 param set`, kein
  `ros2 action send_goal`, kein `raumauftrag.py --raum` und kein
  `--abbrechen` (die Fahrten löst nur Christopher in der App aus), kein
  App-Betrieb, kein `systemctl start/stop`, kein `colcon`.
- **Jeder Befehlsblock läuft in einer neuen Shell** und beginnt darum mit
  `cd`, `source ~/roboter_worktrees/k6b.env` und `D="$SH_PR/k6c"` – so wie
  unten abgedruckt, nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein (die Werkzeuge geben nur solche aus). Aus dem Protokoll des Starts
  nur die Zeilen unten (Fehlerzeilen mit `#` statt Kommazahlen).
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 8);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe, kein Signal an eine Beobachtung (sie endet von selbst).
- Starts und Beobachtungen während einer Fahrt nur im Hintergrund ohne
  Terminal (`nohup … < /dev/null &`), wie unten. **Höchstens eine
  Beobachtung zugleich:** eine neue erst, wenn die vorige beendet ist.
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B1, B2, C, D, E
  (unten), V (Verschieben) und N (Neustart) aus Schritt 4, F (nicht frei,
  Schritt 4), die Abbruch-Nachrichten X1 und X2, und Rückfragen in den
  Fällen dieser Regeln (Schritt 0, fremder Start, Not-Halt bei
  „HWT-Prüfung“, Leiste bei einer Fahrt, die nicht zustande kam). **Nach A, B1, B2, C, D
  und V auf seine Antwort warten**; nach N, F, X1, X2 und E nicht. Seine
  Antworten wörtlich in den Bericht.
- **Abbruch-Nachrichten** (danach sofort, ohne auf Antwort zu warten,
  Schritt 8):
  - **X1:** „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
    drücken.“ – wenn sich Amadeus ohne Mission bewegt hat (die Zeile „Vor
    der Mission: …“ bzw. „Ohne Mission (ganze Beobachtung): …“ am Ende einer
    Beobachtung zeigt Befehle ≠0 auf `/cmd_vel` über 0 oder einen Weg über
    0,02 m; das Ausrollen nach dem NOT-AUS bewertet nur die Nachlauf-Zeile),
    wenn er nach dem NOT-AUS nicht steht („NOCH NICHT“, Nachlauf über
    0,15 m, „Nachlauf unbekannt“), wenn Christopher meldet, dass er sich
    ohne „Hinfahren“ bewegt oder nach dem NOT-AUS weiterfährt, oder wenn die
    App „keine Verbindung“ zeigt und laut Beobachtung noch eine Mission läuft.
  - **X2:** „Bitte sofort den NOT-AUS in der App drücken.“ – wenn laut
    Beobachtung eine Mission läuft, die laut diesem Auftrag nicht laufen
    soll, oder ein Werkzeug etwas Unerwartetes zum Antrieb meldet und
    Amadeus fährt.
  - **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt): keine
    Nachricht, sofort Schritt 8.
  - Im Abbruch beginnt Schritt 8 **sofort mit dem SIGINT-Block** (es hält
    auch eine laufende Fahrt an: der Antrieb schreibt beim Beenden
    Stillstand); das Lesen für den Bericht entfällt.
- **Während des Starts und der Fahrten hält nur Christopher Amadeus an**
  (NOT-AUS, Funk-Not-Halt, Not-Halt). Die Prüfungen des Agenten sind
  Sperren vor dem nächsten Schritt; der Agent sieht eine Bewegung erst,
  wenn er die Beobachtung liest.
- Eine Fahrt, die nicht wie erwartet endet, wird **nicht wiederholt**
  (einzige Ausnahme: die erste Fahrt einmal, wenn der NOT-AUS zu früh kam,
  Schritt 5); höchstens drei Fahrten insgesamt.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6b-20261208_1826 ~/roboter_worktrees/k6b.env
source ~/roboter_worktrees/k6b.env; ls -d "$SH_PR/k6c" 2>/dev/null && echo "K6C GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Fehlt der Release
oder `k6b.env`, oder gibt es `$SH_PR/k6c` schon (anderer Lauf dieses
Auftrags): berichten, Christopher fragen, ohne seine Antwort nichts starten.

## Schritt 1 – Stand holen, ohne Build

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
git diff --stat 593f095 HEAD -- src/ | tail -3; echo "(leer erwartet)"
head -n 1 docs/handkartierung/AUFTRAG.md
source ~/roboter_worktrees/k6b.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
mkdir -p "$SH_PR/k6c"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die `diff`-Zeile **leer**
(sonst: nichts starten, berichten, Ende – dann braucht es einen Build), die
Überschrift dieses Auftrags mit „(mit Antrieb, freigegeben am 09.12.2026)“,
`rc=0`, `SH_REL` zeigt auf `k6b-20261208_1826`.

## Schritt 2 – Tests unter Humble

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
cd "$SH_SRC" && env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$D/tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 673 bestanden,
10 übersprungen; übersprungen sind Werkzeugtests mit eigenem DDS-Verkehr,
die nur auf Wunsch laufen). Schlägt etwas fehl: Ausgabe ganz in den
Bericht, nichts starten, Ende.

## Schritt 3 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus zum ersten Mal selbst – nur im Labor, etwa 2 m
zu seinem Fahrziel ‚Labor‘, langsam (höchstens 12 cm je Sekunde). Bitte:
1. Amadeus in die **Mitte des Labors** schieben (dort fand er sich bei der
   letzten Prüfung K-6b2 sofort wieder), Blick in den Raum, rundum
   mindestens 60 cm frei.
2. Den Weg zum Fahrziel ‚Labor‘ und das Fahrziel selbst freiräumen: Der
   Laser sieht nur in einer Ebene auf etwa 75 cm Höhe; alles, was
   niedriger ist (Kabel, Kisten, Schuhe, Hocker, Stuhlbeine), sieht Amadeus
   nicht.
3. Außer dir ist niemand im Labor, auch kein Tier.
4. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen; hast du ihn nicht, so stehen,
   dass du den Not-Halt am Roboter mit zwei, drei Schritten erreichst.
5. Die App öffnen (Reiter ‚Karte‘), das iPhone mit dem NOT-AUS in der
   anderen Hand. Dich **seitlich** stellen, mindestens einen Meter von
   Amadeus, vom Fahrziel und vom Weg dorthin. Amadeus ab jetzt nicht mehr
   von Hand bewegen.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.
Wenn sich Amadeus bewegt, ohne dass du ‚Hinfahren‘ getippt hast, oder nach
dem NOT-AUS weiterfährt: sofort Funk-Not-Halt oder Not-Halt am Roboter,
dann mir ‚Stopp‘ schreiben. Bei allem anderen, das dir komisch vorkommt:
NOT-AUS in der App. Verliert die App die Verbindung, fährt Amadeus weiter
(so entschieden am 08.12.); dann hilft nur der Funk-Not-Halt oder der
Not-Halt am Roboter.
Wenn du die beiden Fahrten so freigibst, schreib bitte **‚Fahrt
freigegeben‘** und **‚bereit‘**, sobald Amadeus steht.“

Ohne die ausdrückliche Antwort „Fahrt freigegeben“ (oder gleichbedeutend,
etwa „freigegeben“, „ja, fahren“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus, Schritt 8 entfällt (es läuft nichts), berichten,
Ende. Schritt 4 erst, wenn Christopher „Fahrt freigegeben“ **und**
„bereit“ geschrieben hat; fehlt „bereit“, darauf warten.

## Schritt 4 – Start mit Antrieb

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/"; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --antrieb \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne vorher: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

Erwartet: `vor_start.txt` endet mit „VOR DEM START: frei“; `start.txt`
zeigt die Vorprüfung mit Antrieb („VOR DEM START: frei“), „Start Raumfahrt
MIT Antrieb …“ und „PID … (ros2 launch).“; keine Fehlerzeile;
`zustand1.txt` endet mit „BEREIT (mit Antrieb)“; StopVorne vorher 0 (der
Ausgangswert für die Fahrten).

- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“** (etwa Auftrag,
  Terminal, Uhr): Es läuft nichts. Gründe in den Bericht, an Christopher
  **F:** „Heute fährt Amadeus nicht: Die Prüfung vor dem Start war nicht
  frei (Gründe im Bericht). Bitte den Not-Halt am Roboter drücken.“, Ende.
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“ (Abgleich läuft noch, oder ein erster Treffer wartet auf einen
  zweiten): alle 20 s wiederholen (`zustand1c.txt`, `zustand1d.txt` …),
  höchstens 2 Minuten. Dann nach dem **ersten Grund** der letzten Datei:
  - **Er beginnt mit „Wiederfinden:“ und enthält „aufgegeben – Start mit
    einem SIGINT beenden, Amadeus an eine Stelle schieben“:** Die Stelle
    taugt nicht; „Nav2 wartet auf das Wiederfinden“ ist dann die Folge, kein
    eigener Fehler. Schritt 8 ohne Nachricht E, danach **V:** „Amadeus
    findet sich an dieser Stelle nicht eindeutig wieder. Bitte den Not-Halt
    drücken, Amadeus etwas näher an die Mitte des Labors schieben (Blick in
    den Raum), den Not-Halt wieder lösen, zurück an deinen Platz und
    ‚bereit‘ schreiben.“ Nach seinem „bereit“ Schritt 4 wiederholen.
  - **Er nennt die TF des Lasers oder die Karte:** nicht schieben; Gründe in
    den Bericht, Schritt 8, Ende.
  - **„HWT-Prüfung nicht bereit (…)“** (Kreisel-Wächter nach einem Halt
    oder Radsensoren gesperrt; hilft nur ein Neustart) **oder Wiederfinden
    bestätigt, aber ein Knoten nicht aktiv:** Grund wörtlich in den
    Bericht. Beim ersten Mal mit „HWT-Prüfung“ zuerst fragen: „Ist der
    Not-Halt am Roboter gelöst?“ (auf Antwort warten; war er gedrückt: bitte
    lösen lassen). Dann Schritt 8 ohne Nachricht E, dann **N:** „Ich starte
    neu, Amadeus bitte nicht bewegen.“, dann Schritt 4 wiederholen.
  - **Höchstens zwei Neustarts insgesamt.** Danach oder bei jedem anderen
    Grund: Gründe in den Bericht, Schritt 8, Ende.

## Schritt 5 – Erste Fahrt mit NOT-AUS (Nachrichten B1, B2)

Die Beobachtung im Hintergrund starten (nur lesen; sie endet, sobald eine
laufende Mission endet, und wartet dann noch auf die Nachlauf-Zeile;
ohne Mission nach 600 s):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 600 > "$D/fahrt1.txt" 2>&1 < /dev/null &
echo $! > "$D/fahrt1.pid"; sleep 10; head -n 1 "$D/fahrt1.txt"; grep "Fahrbefehle je s" "$D/fahrt1.txt" | tail -n 1
```

Erwartet: „Beobachten (nur lesen) …“, dann die letzte Sekundenzeile mit
`…/0` auf allen vier Themen, „Empfänger /cmd_vel: 1 (base_hardware)“ und
„Odometrie: Weg 0,00 m …“. Fehlt sie: nach 10 s die beiden Befehle `head`
und `grep` noch einmal, kein zweiter Start. Dann:

**B1:** „Bereit. Jetzt die erste Fahrt – diesmal mit dem NOT-AUS:
1. Im Reiter ‚Karte‘ den Raum **Labor** antippen und unter der Karte auf
   ‚Hinfahren‘ tippen, dann bestätigen. Amadeus dreht sich vielleicht erst
   auf der Stelle und fährt dann langsam los.
2. **Sobald er sichtbar geradeaus fährt, etwa 2 Sekunden warten, dann den
   NOT-AUS in der App drücken.** Amadeus muss sofort stehen.
3. **Den NOT-AUS gedrückt lassen**, bis ich mich melde.
Schreib mir, was du gesehen hast, was die Leiste unter der Karte zeigte und
ob die App zwischendurch ‚keine Verbindung‘ zeigte.“

Nach seiner Antwort warten, bis die Beobachtung von selbst endet (höchstens
60 s), dann lesen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
P=$(cat "$D/fahrt1.pid"); for i in $(seq 30); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/fahrt1.txt"
grep "Fahrbefehle je s" "$D/fahrt1.txt" | grep -B1 -A1 -m1 "/cmd_vel [0-9]*/[1-9]"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

(Die erste `grep`-Zeile zeigt alles außer den Sekundenzeilen, die zweite
die Sekundenzeilen um den ersten Befehl ≠0 auf `/cmd_vel`.)

**Weiter zu B2 nur, wenn alles zutrifft:**
- „Beobachtung beendet“;
- „Mission: läuft (running)“, dann Sekundenzeilen mit Befehlen ungleich
  null auf allen vier Themen und „Empfänger /cmd_vel: 1 (base_hardware)“;
- „NOT-AUS: AKTIV (Halt)“, dann „NOT-AUS: Amadeus steht laut Odometrie nach
  … s; Nachlauf … m, …° (beim NOT-AUS … m/s, Weg bis dahin … m)“ mit
  **höchstens 1,5 s, Nachlauf höchstens 0,10 m und beim NOT-AUS mindestens
  0,08 m/s**;
- „Mission: abgebrochen (canceled)“ mit „NOT-AUS: Raumfahrt beendet.“ und
  „ERGEBNIS: Mission abgebrochen – NOT-AUS: Raumfahrt beendet.“;
- „Vor der Mission: Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m“ (Weg höchstens
  0,02 m);
- StopVorne gleich dem Wert vorher; die App zeigte nie „keine Verbindung“.

Sonst:
- „NOCH NICHT“, Nachlauf über 0,15 m, „Nachlauf unbekannt“, Bewegung vor
  der Mission (Zeile „Vor der Mission: …“ wie bei X1), oder „BEOBACHTUNG
  LÄUFT NOCH“ mit „Mission: läuft (running)“ als letzter Missionszeile:
  **X1**, Schritt 8.
- **NOT-AUS zu früh** (beim NOT-AUS unter 0,08 m/s, etwa während Amadeus
  noch auf der Stelle drehte; „stand schon … kein Nachlauf“), sonst alles
  wie oben: das Lösen wie unten (Beobachtung `nach_loesen`, B2, Prüfung,
  `zustand2.txt`), dann **einmal** die erste Fahrt wiederholen: denselben
  Schritt 5 von vorn, alle Dateien mit angehängtem `b` (`fahrt1b.txt`,
  `fahrt1b.pid`, `nach_loesen_b.txt`, `nach_loesen_b.pid`,
  `zustand2b.txt`), Nachricht B1 mit dem Zusatz „Diesmal bitte erst
  drücken, wenn er schon geradeaus fährt.“ Ist es wieder zu früh: keine
  weitere Fahrt (nächster Punkt).
- Kein NOT-AUS während der Fahrt („Nachlauf offen“, die Mission endete
  „erfolgreich“ oder „fehlgeschlagen“), Nachlauf zwischen 0,10 und 0,15 m
  oder Stillstand nach mehr als 1,5 s, eine neue StopVorne-Zeile, „keine
  Verbindung“ (ohne laufende Mission), ein zweites Mal zu früh, oder
  „BEOBACHTUNG LÄUFT NOCH“ ohne laufende Mission bzw. eine Zeile
  „mission_manager lehnt ab: …“ (die Fahrt kam nicht zustande; Christopher
  fragen, was die Leiste zeigte): **keine zweite Fahrt** – Schritt 7 ohne
  Nachricht D, dann Schritt 8, berichten. (Den NOT-AUS lässt Christopher
  gedrückt.)

Zum Lösen des NOT-AUS erst eine neue Beobachtung starten (die vorige ist
beendet):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 180 > "$D/nach_loesen.txt" 2>&1 < /dev/null &
echo $! > "$D/nach_loesen.pid"; sleep 10; head -n 1 "$D/nach_loesen.txt"; grep "Fahrbefehle je s" "$D/nach_loesen.txt" | tail -n 1
```

**B2:** „Danke, Amadeus hat angehalten. Jetzt bitte den NOT-AUS lösen
(zweimal tippen, Rückfrage bestätigen). Amadeus darf dabei **nicht**
losfahren. Fährt er los: sofort Funk-Not-Halt oder Not-Halt am Roboter.
Schreib mir, ob er stehen blieb.“

Nach seiner Antwort warten, bis die Beobachtung endet (sie läuft 180 s ab
ihrem Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
P=$(cat "$D/nach_loesen.pid"); for i in $(seq 100); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/nach_loesen.txt"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand2.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

Erwartet in `nach_loesen.txt`: „NOT-AUS: AKTIV (Halt)“, dann „NOT-AUS:
frei“; die Missionszeile bleibt „Mission: abgebrochen (canceled) … NOT-AUS:
Raumfahrt beendet.“ (kein „Mission: läuft“); „Ohne Mission (ganze
Beobachtung): Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m“ (Weg höchstens
0,02 m); letzte Zeile „ZEIT ABGELAUFEN nach 180 s: keine laufende Mission
beendet (Rückgabe 3)“ – hier ist Rückgabe 3 richtig. `zustand2.txt` endet
mit „BEREIT (mit Antrieb)“.
Fährt Amadeus nach dem Lösen los (Zeile „Ohne Mission …“ wie bei X1, ein
„Mission: läuft“, oder Christopher sagt es): **X1**, Schritt 8. Fehlt
„NOT-AUS: frei“ (das Lösen fiel nicht in die Beobachtung) oder ist
`zustand2.txt` nicht BEREIT: keine zweite Fahrt, Schritt 7 ohne Nachricht
D, dann Schritt 8, berichten.

## Schritt 6 – Zweite Fahrt bis zum Fahrziel (Nachricht C)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
nohup python3 tools/kartierung/raumauftrag.py --beobachten 600 > "$D/fahrt2.txt" 2>&1 < /dev/null &
echo $! > "$D/fahrt2.pid"; sleep 10; head -n 1 "$D/fahrt2.txt"; grep "Fahrbefehle je s" "$D/fahrt2.txt" | tail -n 1
```

Erwartet wie in Schritt 5 (alle `…/0`, „Empfänger /cmd_vel: 1
(base_hardware)“, Weg 0,00 m). Dann:

**C:** „Danke. Jetzt die ganze Fahrt: noch einmal **Labor** → ‚Hinfahren‘
→ bestätigen, und diesmal nur zusehen. Bitte während der Fahrt mindestens
einen Meter Abstand zum Fahrziel und zum Weg dorthin halten. Amadeus fährt
zum Fahrziel und bleibt dort stehen (vielleicht dreht er sich am Ende noch
in die Blickrichtung des Fahrziels). Wenn dir etwas komisch vorkommt:
NOT-AUS. Schreib mir erst, wenn die Leiste das Ende zeigt: was sie zeigt,
ob Amadeus dort steht, wo du das Fahrziel gesetzt hast, und ob die App
zwischendurch ‚keine Verbindung‘ zeigte.“

Nach seiner Antwort warten und lesen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
P=$(cat "$D/fahrt2.pid"); for i in $(seq 30); do kill -0 "$P" 2>/dev/null || break; sleep 2; done
kill -0 "$P" 2>/dev/null && echo "BEOBACHTUNG LÄUFT NOCH" || echo "Beobachtung beendet"
grep -v "Fahrbefehle je s" "$D/fahrt2.txt"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
```

Erwartet: „Mission: läuft (running)“; „Noch … m bis zum Raumziel“ wird
kleiner; Befehle ungleich null bis zum Ziel, „Empfänger /cmd_vel: 1
(base_hardware)“; dann „ERGEBNIS: Mission erfolgreich beendet – Raumziel
erreicht.“ (Rückgabe 0); „Vor der Mission: Befehle ≠0 auf /cmd_vel 0, Weg
0,00 m“; „Odometrie gesamt: Weg …“ mindestens etwa so groß wie der erste
Restabstand; StopVorne gleich dem Wert vorher. Endet die Fahrt anders
(„fehlgeschlagen“, „abgebrochen“): nicht wiederholen, Schritt 7, berichten.
„BEOBACHTUNG LÄUFT NOCH“ mit „Mission: läuft (running)“ als letzter
Missionszeile: **X2**, Schritt 8. „BEOBACHTUNG LÄUFT NOCH“ ohne laufende
Mission oder eine Zeile „mission_manager lehnt ab: …“ (die zweite Fahrt
kam nicht zustande; die erste Missionszeile ist der Stand der ersten
Fahrt): Christopher fragen, was die Leiste zeigte, nicht wiederholen,
Schritt 7 ohne Nachricht D, dann Schritt 8. Zeigt „Vor der Mission: …“
Bewegung wie bei X1: X1, Schritt 8.

## Schritt 7 – Zustand nach den Fahrten (Nachricht D)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --antrieb | tee "$D/zustand3.txt"; echo "rc=${PIPESTATUS[0]}"
echo "StopVorne: $(grep -c 'Robot to stop due to StopVorne' "$D/raumfahrt.log")"
echo "ERROR: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")  Traceback: $(grep -c Traceback "$D/raumfahrt.log")"
```

Erwartet: `zustand3.txt` endet mit „BEREIT (mit Antrieb)“. Nach einer
gelungenen Ankunft können „Startplatz zu eng (…)“ oder „Laserpunkte im
Drehbereich“ die einzigen Gründe sein: Das Fahrziel hat 0,67 m frei, und
Nav2 hält bis 0,15 m daneben. Das ist kein Fehler und kein Grund für einen
Neustart, nur berichten. Jeder andere Grund (HWT-Prüfung, Fahrbefehle,
Kollisionsmonitor, NOT-AUS, Wiederfinden, Nav2) gehört als Abweichung in den
Bericht – außer „NOT-AUS aktiv“ im Weg „keine zweite Fahrt“ (dort ist der
NOT-AUS absichtlich gedrückt). StopVorne gleich dem Wert vorher (Schritt 4).

Nur nach einer gelungenen zweiten Fahrt:

**D:** „Danke! Bitte tipp in der App noch einmal auf den Raum **Labor**:
Zeigt die Leiste ‚Amadeus steht schon am Fahrziel‘? (Nur ansehen, nicht
‚Hinfahren‘ tippen.)“

## Schritt 8 – Ende (Nachricht E)

**Nach X1, X2 oder „Stopp“: sofort den zweiten Block (SIGINT), den ersten
weglassen.** Beim regulären Ende (nach Schritt 7) erst lesen, ob noch eine
Mission läuft (nur für den Bericht; das SIGINT kommt in jedem Fall):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
L=""; for f in fahrt1 nach_loesen fahrt2; do [ -f "$D/$f.pid" ] && kill -0 "$(cat "$D/$f.pid")" 2>/dev/null && L="$f"; done
if [ -n "$L" ]; then echo "Beobachtung $L läuft noch"; tail -n 3 "$D/$L.txt"
else python3 tools/kartierung/raumauftrag.py --beobachten 5 > "$D/ende_mission.txt" 2>&1; tail -n 3 "$D/ende_mission.txt"; fi
```

Läuft noch eine Beobachtung, liest dieser Block nur deren Datei (höchstens
eine Beobachtung zugleich); sie endet von selbst nach ihrer Dauer, auch
nach dem SIGINT; kein Signal an sie. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6b.env; D="$SH_PR/k6c"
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
bleibt etwas übrig: berichten. (Ist „PID … ist nicht der Start“, läuft kein
Start; dann nur `--laeuft`.)

**E:** „Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken. Die
Fahrziele bleiben gespeichert.“

## Bericht

Datei `~/handkartierung_bericht_k6c.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 2, `tests.txt`, die Überschrift von
   `AUFTRAG.md`.
2. **Christophers Freigabe wörtlich mit Datum und Uhrzeit**, seine Antworten
   auf alle Nachrichten (A, B1, B2, C, D, V) wörtlich, jede Meldung außer
   der Reihe; welche Nachrichten N, F, X1, X2 gesendet wurden und warum.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt`, `zustand2.txt`, `zustand3.txt` ganz**; bei Neustarts
   je Start die Dateien aus `start1`, `start2`.
4. **`fahrt1.txt` (und `fahrt1b.txt`), `nach_loesen.txt`, `fahrt2.txt`
   ganz**; der Nachlauf (Zeit, Weg, Drehung, Tempo beim NOT-AUS), der Weg
   je Fahrt, die Zeilen „Vor der Mission“/„Ohne Mission“; StopVorne vorher
   und nach jeder Zählung; `ende_mission.txt`, `ende.txt`.
5. Schritt 7 (ERROR, Traceback) und Schritt 8: SIGINT-Zeile, `--laeuft`,
   SIGTERM/SIGKILL, Traceback, ERROR.
6. Antworten auf die drei Fragen des Auftrags, je mit Beleg; alles, was
   nicht lief oder abwich.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

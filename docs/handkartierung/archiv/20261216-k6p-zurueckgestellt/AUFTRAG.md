# Aktueller Auftrag der Handkartierung: K-6p – Antriebsprobe rückwärts am aufgebockten Amadeus (mit Antrieb, freigegeben am 14.12.2026) – zurückgestellt am 16.12.2026, nicht ausgeführt

> **Zurückgestellt am 16.12.2026** (Christopher: „Wir ziehen einparken vor!“,
> KONZEPT 10.33). Dieser Text ist kein aktueller Auftrag und wird so nicht
> ausgeführt: Er verlangt „ohne Build“ das Release von K-6o und prüft in
> Schritt 1, dass sich `src/robot_bringup` seit `23b2492` nicht geändert hat.
> Das stimmt seit den feinen Feldern und dem Schalter `einparken` nicht mehr.
> Die Probe wird für den Build von K-6q neu geschrieben (siehe README.md).

Das Datum in der Überschrift ist der Tag, an dem der Auftrag festgehalten
wurde. Freigegeben ist die Probe erst mit Christophers Antwort auf
Nachricht A.

**Festgehalten am 14.12.2026.** Nach K-6o fragte die Cloud-Sitzung: „Soll
ich den Auftrag K-6p für die Probe am aufgebockten Amadeus schreiben?“
Christopher antwortete wörtlich: „Ja, schreibe K-6p“. Rahmen: KONZEPT 10.24
(roter Faden: erst gerades Freikommen am Roboter prüfen, dann das gebogene
Zurücksetzen; das Schlafzimmer bleibt außen vor). Er wird aktiv, sobald
Christopher ihn übergibt. **Freigegeben ist die Probe erst mit Christophers
ausdrücklicher Antwort „Probe freigegeben“ auf Nachricht A** (wörtlich mit
Datum und Uhrzeit in den Bericht); ohne sie startet nichts mit Antrieb. Er
läuft auf dem **Jetson**, **mit Antrieb**, **nur aufgebockt** (beide
Antriebsräder frei in der Luft), **ohne Build** (Release
`k6o-20261214_1943` mit `k6o.env`; an den Teilen, die die Probe nutzt –
Basis, Laser, Glätter, Kollisionsmonitor, EKF, Startdateien und Werkzeuge
der Probe –, hat sich seit dem Build von K-6o, `23b2492`, nichts geändert.
Geändert sind seither nur Fahrtor, Freikommen-Knoten und Spurrechnung der
Raumfahrt, die die Probe nicht startet. Schritt 1 prüft das).

**Warum es ihn gibt:** Das gerade Freikommen (kurz gerade zurück auf der
eigenen Spur, höchstens 0,40 m, höchstens 0,036 m/s) ist gebaut und
eingespielt, der Schalter steht aus. Sein Auslöser hätte an der Küchentür
in K-6j gegriffen (Teil C: Anlass „regler“, gerade Spur 0,40 m; KONZEPT
10.24), die Sicherung beim Anlauf der Räder ist eingespielt. **Beide Räder
rückwärts mit negativem Sollwert durch Glätter und Kollisionsmonitor ist
aber nie gefahren.** Bis die Antriebsprobe rückwärts belegt ist
(`RUECKWAERTS_PROBE` in `freikommen_spur.py`), startet die Raumfahrt mit
`--freikommen` und Antrieb nicht. Diese Probe misst am aufgebockten Amadeus,
ob beide Räder gleich rückwärts anlaufen, wie weit sie nach einem Halt
nachlaufen und ob der Kollisionsmonitor rückwärts durchreicht. Aus ihr
kommen Vorschläge für den Anhalteweg, die Frist ohne Fortschritt und den
Beleg; die setzt danach ein eigener Commit in der Cloud. **Dieser Auftrag
ändert keine Konstante.** `freikommen_probe.launch.py` startet dabei zum
ersten Mal am Jetson.

**Was dabei passiert:** Die Räder drehen in der Luft. Ein Durchgang dauert
etwa 3 Minuten, davon drehen die Räder gut 1 Minute: langsam rückwärts
(0,036 m/s, am Rad etwa 5 bis 6 Umdrehungen je Minute), dazwischen kurz
vorwärts (0,05 m/s, knapp 8 je Minute), jedes Mal weniger als eine halbe
Umdrehung, mit Halten dazwischen. Amadeus fährt nicht.

**Fragen dieses Auftrags** (beantwortet die Ausgabe des Werkzeugs, nicht der
Agent durch Deuten):
1. Laufen beide Räder rückwärts gleich an (Anlaufunterschied je Phase,
   Grenze 0,20 s)?
2. Wie groß ist der Nachlauf nach einem Halt (Vorschlag Anhalteweg), wie
   lang der Verzug (Vorschlag Frist ohne Fortschritt)?
3. Reicht der Kollisionsmonitor rückwärts durch?
4. Gibt das Werkzeug den Vorschlag „Beleg (RUECKWAERTS_PROBE): dieses
   Archiv“?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 10.16, 10.19, 10.20, 10.24), MASTERPLAN §9.1 (dieser Realtest ändert kein Verhalten, er misst) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; die Teile der Probe (`src/robot_bringup`, `src/base_hardware`, `src/amadeus_lidar_bringup`, `src/robot_state_estimation`, `freikommen_gleichlauf.py`, `tools/kartierung/freikommen_probe.py`, `antriebsprobe_richtung.py`) gleich `23b2492` (Build von K-6o); Release `~/.local/share/amadeus/releases/k6o-20261214_1943` mit `~/roboter_worktrees/k6o.env` (unverändert) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6p.md` mit der ganzen Ausgabe der Probe |
| Nicht-Ziele | keine Fahrt am Boden (FK-L kommt in einem eigenen Auftrag), keine Raumfahrt, kein `--freikommen`, kein Nav2, kein App-Betrieb; kein Build, keine Änderung an Code, Parametern, Konstanten, `k6o.env` oder Releases außer dem neuen Prüfordner `$SH_PR/k6p`; kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 bag`; die Proben (`fkp*.json`) nicht hochladen, nicht in den Bericht (sie enthalten Lagen der Odometrie) |
| Rückfall | Neu am Jetson nur `$SH_PR/k6p/` (Prüfordner von `k6o.env`) und der Bericht; löschen genügt. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter |
| Bereich und Freigabe | **Nur aufgebockt:** beide Antriebsräder frei in der Luft, Amadeus fest auf dem Bock, mitten in einem Raum (nicht im Flur), vor ihm mindestens etwa 1 m frei; höchstens zwei Durchgänge des Programms FK-P. LAB-1 deckt das nicht (das Werkzeug sendet hinter dem Fahrtor in den Glätter); freigegeben wird es durch Christophers Antwort „Probe freigegeben“ auf Nachricht A. Bedingungen: niemand berührt die Räder, nichts liegt an ihnen (Kabel, Kleidung, Finger); niemand steht vor Amadeus; Funk-Not-Halt in Christophers Hand (sonst der Not-Halt am Roboter in Reichweite, aber nicht an den Rädern); nur dieser eine Agent am Jetson |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (jeder Befehl auf
  `/cmd_vel*` führe den Antrieb), kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, keine
  Raumfahrt, kein App-Betrieb, kein `systemctl start/stop`, kein `colcon`.
- **Alle Blöcke ab Schritt 2** mit einem Zeitlimit von 600000 ms ausführen.
- **Jeder Befehlsblock läuft in einer neuen Shell** und wird genau so
  ausgeführt, wie er unten steht (ab Schritt 4 beginnt jeder mit `cd`,
  `source ~/roboter_worktrees/k6o.env` und `D="$SH_PR/k6p"`); nichts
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
  dass Amadeus wackelt, rutscht, ein Rad den Boden berührt oder etwas an
  ein Rad kommt.
- **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt): kein X,
  keine Frage D, kein weiterer Durchgang, sofort Schritt 7.
- Ein Durchgang, der mit „ABBRUCH“ endet, wird **nicht wiederholt**; dann
  gibt es auch keinen zweiten Durchgang.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6o-20261214_1943 ~/roboter_worktrees/k6o.env 2>&1 | sed "s|$HOME|~|g"
(source ~/roboter_worktrees/k6o.env; [ -e "$SH_PR/k6p" ] && echo "GIBT ES SCHON: k6p" || echo "k6p frei")
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); beide Pfade aus `ls`
vorhanden; „k6p frei“; mindestens **2** GB frei; `git status` gibt nichts
aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt das Release oder `k6o.env`, steht „GIBT ES SCHON: k6p“ da, oder
  zeigt `git status` etwas: berichten, Christopher fragen, ohne seine
  Antwort nichts starten.
- Weniger als 2 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6p.md && head -n 1 /tmp/auftrag_k6p.md
```

Erwartet: die Überschrift dieses Auftrags (K-6p). Scheitert `git fetch` an
der Namensauflösung, den Block einmal nach 30 s wiederholen. Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "Teile der Probe seit dem Build von K-6o: $(git diff --stat 23b2492 HEAD -- src/robot_bringup src/base_hardware src/amadeus_lidar_bringup src/robot_state_estimation src/robot_navigation/robot_navigation/freikommen_gleichlauf.py tools/kartierung/freikommen_probe.py tools/kartierung/antriebsprobe_richtung.py | wc -l) Zeilen"
grep -cF "RUECK_MAX_M = 0.40" src/robot_navigation/robot_navigation/freikommen_spur.py
grep -cF "ANHALTEWEG_M = 0.02" src/robot_navigation/robot_navigation/freikommen_spur.py
grep -cF "STUFEN = {'FK-P': 'aufgebockt', 'FK-L': 'freies Labor'}" tools/kartierung/freikommen_probe.py
grep -cF "V_RUECK = -0.036" tools/kartierung/freikommen_probe.py
grep -cF "RUECKWAERTS_PROBE: Optional[str] = None" src/robot_navigation/robot_navigation/freikommen_spur.py
grep -cF "ARGUMENTE = ('antrieb', 'stillstand_bestaetigt')" src/robot_bringup/launch/freikommen_probe.launch.py
(source ~/roboter_worktrees/k6o.env; I="$SH_REL/product-install/robot_bringup/share/robot_bringup"
 for d in launch/freikommen_probe.launch.py config/nav2_freikommen.yaml config/kollisionsmonitor_raumfahrt.yaml launch/raumfahrt_basis.launch.py; do
   cmp -s "$I/$d" "src/robot_bringup/$d" && echo "gleich: $d" || echo "ANDERS: $d"; done)
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „Teile der Probe seit dem Build von K-6o: 0 Zeilen“ (dann passt
das Release), sechsmal `1` und viermal „gleich: …“. Jede Abweichung:
nichts starten, berichten, Ende.

## Schritt 2 – Tests unter Humble und Probelauf am Modell

```bash
source ~/roboter_worktrees/k6o.env && cd "$SH_SRC" && mkdir -p "$SH_PR/k6p" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=228 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_freikommen_probe.py tools/kartierung/test_freikommen_probe_ros.py \
  2>&1 | tail -3 | tee "$SH_PR/k6p/tests.txt"
python3 tools/kartierung/freikommen_probe.py --modell --stufe FK-P 2>&1 | tail -n 4 | tee "$SH_PR/k6p/modell.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 64 bestanden; die
Zahl ist nur ein Anhalt); der Probelauf am Modell (ohne Roboter, ohne
Antrieb) endet mit „Vorschlag Beleg (RUECKWAERTS_PROBE): dieses Archiv – …“
und „Die Konstanten setzt ein eigener Commit …“. Schlägt etwas fehl:
Ausgabe ganz in den Bericht, nichts starten, Ende.

## Schritt 3 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus nicht. Ich möchte mit einer **Antriebsprobe
rückwärts** messen, ob beide Räder beim Rückwärtsfahren gleich anlaufen und
wie weit sie nach einem Halt nachlaufen – das ist die letzte Prüfung, bevor
er sich an engen Stellen selbst durch Zurücksetzen befreien darf. Dafür muss
Amadeus **aufgebockt** sein, wie bei der Probe am 11.12. Bitte:
1. Amadeus so aufbocken, dass **beide Antriebsräder frei in der Luft**
   hängen (mindestens etwa 1 cm über dem Boden). Abstützen unter dem
   Fahrgestell, nicht unter den Rädern. Er muss fest stehen und darf weder
   kippen noch rutschen, auch wenn die Räder anlaufen und anhalten.
2. Den Bock **mitten in einen Raum** stellen (zum Beispiel ins Labor),
   nicht in den Flur: Der Laser muss ringsum Wände oder Möbel sehen. **Vor
   Amadeus mindestens etwa 1 m frei lassen**, auch du stehst nicht davor –
   sonst hält der Kollisionsmonitor die Räder an, und die Probe misst
   nichts.
3. Nichts darf die Räder berühren: Kabel, Kleidung, Finger weg.
4. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen und dich **seitlich** von
   Amadeus hinstellen; hast du ihn nicht, so stehen, dass du den Not-Halt
   am Roboter erreichst, aber nicht an die Räder kommst.
5. Amadeus ab jetzt nicht mehr berühren und nicht anstoßen: Beim Start
   misst der Kreisel seinen Nullpunkt, und wackelt Amadeus auf dem Bock,
   bricht die Probe ab. Ich starte zuerst nur die Basis (etwa 1 Minute, die
   Räder drehen dabei nicht) und frage dich vor jedem Durchgang.
6. Ein Durchgang dauert etwa 3 Minuten: Die Räder drehen langsam rückwärts
   (etwa 5 bis 6 Umdrehungen je Minute), dazwischen kurz vorwärts, jedes
   Mal weniger als eine halbe Umdrehung, mit Halten dazwischen. Geplant ist
   ein Durchgang, höchstens zwei.
7. Bitte nur diesen einen Agenten am Jetson laufen lassen.

**Bei jedem Problem an den Rädern – Amadeus wackelt oder rutscht, ein Rad
berührt den Boden, ein Kabel oder Stoff kommt an ein Rad, ein komisches
Geräusch: sofort Funk-Not-Halt bzw. Not-Halt am Roboter, erst dann mir
‚Stopp‘ schreiben.** Während eines Durchgangs lese ich deine Nachrichten
erst danach. Der NOT-AUS der App wirkt heute nicht (kein App-Betrieb).
Wenn du die Probe so freigibst, schreib bitte **‚Probe freigegeben‘** und
**‚bereit‘**, sobald Amadeus aufgebockt ist und du an deinem Platz stehst.“

Ohne die ausdrückliche Antwort „Probe freigegeben“ (oder eindeutig
gleichbedeutend, etwa „freigegeben“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 4
erst, wenn Christopher „Probe freigegeben“ **und** „bereit“ geschrieben hat;
fehlt „bereit“, darauf warten.

## Schritt 4 – Kette der Probe mit Antrieb starten

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"; mkdir -p "$D"
if python3 tools/kartierung/roboterknoten.py --still && python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft > /dev/null; then
  nohup env --default-signal=INT ros2 launch robot_bringup freikommen_probe.launch.py \
    antrieb:=true stillstand_bestaetigt:=true > "$D/start.log" 2>&1 < /dev/null &
  echo $! > "$D/start.pid"; echo "PID $(cat "$D/start.pid")"; sleep 60
  grep -E "Antriebsprobe rückwärts MIT Antrieb|Raumfahrt-Basis MIT Antrieb|Anfahrverhalten bestaetigt" "$D/start.log" | sed -E "s|$HOME|~|g" | cut -c1-200
  grep -E "\[ERROR\]|Traceback" "$D/start.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
  python3 tools/kartierung/freikommen_probe.py --stufe FK-P --nur-vorpruefung 2>&1 | tee "$D/vorpruefung1.txt"; echo "rc=${PIPESTATUS[0]}"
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
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"; V=vorpruefung1b
  grep -E "Antriebsprobe rückwärts MIT Antrieb|Raumfahrt-Basis MIT Antrieb|Anfahrverhalten bestaetigt" "$D/start.log" | sed -E "s|$HOME|~|g" | cut -c1-200
  python3 tools/kartierung/freikommen_probe.py --stufe FK-P --nur-vorpruefung 2>&1 | tee "$D/$V.txt"; echo "rc=${PIPESTATUS[0]}"
  ```

- **Nicht frei mit „Basis gesperrt bis Neustart“, „RS485 nicht bereit“,
  „Radsensoren nicht gesund“, „encoder_position_… fehlt“, „Stillstand nicht
  messbar“, „Anfahrzeit … ms statt 100 ms“, „Parameter von base_hardware
  nicht lesbar“ oder „Laser … nicht beurteilbar“** (und sonst nur Gründe
  aus dem Punkt davor): Das heilt nicht durch Warten, oft aber durch einen
  Neustart (etwa wenn der Not-Halt am Roboter beim Start gedrückt war).
  Schritt 7 **ohne Nachricht E**; läuft danach noch etwas: kein Neustart,
  **F**, Ende. Sonst einmal fragen und auf die Antwort warten – bei „Laser …
  nicht beurteilbar“: „Bitte stell Amadeus mit dem Bock mitten in einen
  Raum, nicht in den Flur, vor ihm mindestens etwa 1 m frei.“, sonst: „Ist
  der Not-Halt am Roboter gelöst?“ (wenn nicht: bitten, ihn zu lösen).
  Dann **N:** „Ich starte die Basis neu, Amadeus bitte nicht berühren.
  Schreib ‚bereit‘, wenn du wieder an deinem Platz stehst.“, auf „bereit“
  warten, die Dateien beiseitelegen und Schritt 4 **einmal** wiederholen:

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"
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

**B1:** „Die Basis läuft, die Prüfung ist frei. Gleich drehen die Räder
etwa 3 Minuten lang langsam, meist rückwärts. Bitte seitlich Abstand
halten, nichts vor Amadeus, Funk-Not-Halt in der Hand. Während dieser Zeit
lese ich keine Nachrichten: Bei jedem Problem zuerst den Funk-Not-Halt
drücken, dann schreiben. Schreib **‚los‘**, wenn ich anfangen soll.“

Nach „los“ (oder eindeutig gleichbedeutend):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"
timeout -s INT 420 python3 tools/kartierung/freikommen_probe.py --stufe FK-P --freigabe FK-P --aufgebockt \
  --json "$D/fkp1.json" 2>&1 | tee "$D/fkp1.txt"; echo "rc=${PIPESTATUS[0]}"
sleep 2
python3 tools/kartierung/freikommen_probe.py --stufe FK-P --nur-vorpruefung 2>&1 | tee "$D/nach1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: „Vorprüfung frei; Probe FK-P beginnt.“, die Phasen S, V, K, A je
fünfmal („Phase S (1/5): …“), danach je Wiederholung eine Auswertungszeile
(zusammen 20) der Form „Phase S (…): links Verzug … s, 90 % nach … s,
Nachlauf … m in … s; rechts Verzug …; Anlaufunterschied … s; Gleichlauf …;
Rampe des Glätters auf … m/s², ab … m/s²; Monitor reicht rückwärts durch;
…“, dazu „Vorschlag Anhalteweg (ANHALTEWEG_M): …“, „Nachlauf ohne Befehl
(Phase A, …): …“, „Vorschlag Frist ohne Fortschritt: …“, „Vorschlag Beleg
(RUECKWAERTS_PROBE): …“ oder „KEIN Vorschlag Beleg …“ und „Die Konstanten
setzt ein eigener Commit …“; Rückgabe 0; danach `nach1.txt` mit
„Vorprüfung: frei“ (die Räder stehen wieder).

- **Ein Wort aus der Regel zu X** in `fkp1.txt` oder `nach1.txt`: **X**,
  Schritt 7.
- **Jeder andere „ABBRUCH“** (auch „vor dem Start“, „Signal“ oder
  „base_hardware: …“, etwa nach einem Funk-Not-Halt) oder eine andere
  Rückgabe als 0: kein zweiter Durchgang; hat Christopher „Stopp“
  geschrieben, gilt die Regel dazu, sonst Frage D; dann Schritt 7.
- **Eine Auswertungszeile mit „nicht auswertbar“, „Monitor reicht NICHT
  rückwärts durch“ oder „Monitor nicht gemessen“:** Die Räder liefen dort
  nicht wie geplant (etwa weil vor Amadeus etwas stand). Das ist ein
  Ergebnis, kein Abbruch: so in den Bericht, Frage D, kein zweiter
  Durchgang, dann Schritt 7.
- Steht „KEIN Vorschlag Beleg“ oder „NICHT FAHREN“ da: so in den Bericht;
  das ist ein Ergebnis, kein Abbruch.

## Schritt 6 – Beobachtung (Nachricht D) und höchstens ein zweiter Durchgang (Nachricht B2)

**D:** „Danke, der Durchgang ist fertig. Ist dir an den Rädern etwas
aufgefallen – lief ein Rad später an als das andere, lief eines nach, ein
Ruck oder Geräusch, hat Amadeus auf dem Bock gewackelt, stand etwas oder
jemand vor ihm? Kurz beschreiben oder ‚nein‘.“ Die Antwort wörtlich in den
Bericht.

Einen zweiten Durchgang nur, wenn der erste ohne „ABBRUCH“ mit Rückgabe 0
endete, `nach1.txt` mit „Vorprüfung: frei“ endet, keine Auswertungszeile
„nicht auswertbar“, „Monitor reicht NICHT rückwärts durch“ oder „Monitor
nicht gemessen“ enthält, **und** Christopher von sich aus noch einen
möchte. Dann **B2:** „Gut, noch ein Durchgang, wieder etwa 3 Minuten.
Bitte seitlich Abstand halten, nichts vor Amadeus, Funk-Not-Halt in der
Hand. Schreib **‚los‘**, wenn ich anfangen soll.“ Nach „los“:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"
timeout -s INT 420 python3 tools/kartierung/freikommen_probe.py --stufe FK-P --freigabe FK-P --aufgebockt \
  --json "$D/fkp2.json" 2>&1 | tee "$D/fkp2.txt"; echo "rc=${PIPESTATUS[0]}"
sleep 2
python3 tools/kartierung/freikommen_probe.py --stufe FK-P --nur-vorpruefung 2>&1 | tee "$D/nach2.txt"; echo "rc=${PIPESTATUS[0]}"
```

Dieselben Regeln wie in Schritt 5 (mit `fkp2.txt` und `nach2.txt`); danach
noch einmal **D** (außer nach X oder „Stopp“), dann Schritt 7.

## Schritt 7 – Ende (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"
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
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6o.env; D="$SH_PR/k6p"
sleep 15; python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"; echo "laeuft=${PIPESTATUS[0]}"
```

Danach – außer in den Fällen „ohne Nachricht E“ aus Schritt 4 – **E:**
„Fertig, danke. Bitte jetzt den Not-Halt am Roboter drücken und Amadeus
erst danach vom Bock nehmen. Den Bericht bekommst du gleich.“

## Schritt 8 – Bericht

Datei `~/handkartierung_bericht_k6p.md`, ohne Karten, Koordinaten und
Adressen, Pfade mit `~`, nur Texte der Werkzeuge:

1. Stand (HEAD), Schritte 0 bis 2 (Ausgaben, `tests.txt`, `modell.txt`);
   Christophers Antwort auf A wörtlich mit Datum und Uhrzeit.
2. Schritt 4: die Zeilen aus `start.log`, Fehlerzeilen,
   `vorpruefung1*.txt` ganz; bei einem Neustart auch die Dateien aus
   `start1/`, die Frage, Christophers Antwort und der Grund.
3. **`fkp1.txt` ganz** (und `fkp2.txt`, falls es einen zweiten Durchgang
   gab), `nach1.txt` (`nach2.txt`), Christophers Antworten auf D wörtlich.
4. Schritt 7: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art,
   Traceback.
5. Antworten auf die Fragen 1 bis 4, **jeweils nur mit den Zahlen und
   Sätzen des Werkzeugs** (keine eigene Deutung). **Nach einem „ABBRUCH“**
   heißt die Antwort auf alle vier Fragen „nicht vollständig gemessen
   (ABBRUCH: …)“; die Vorschlagszeilen stehen dann nur in `fkp*.txt`, ein
   Durchgang mit ABBRUCH ist kein Beleg. Dazu alles, was nicht lief oder
   abwich, und welche Nachrichten F, N, X gesendet wurden und warum.

Die Proben (`$SH_PR/k6p/fkp*.json`) bleiben am Jetson liegen; nicht
löschen, nicht kopieren, nicht in den Bericht.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6p fertig, Bericht
unter ~/handkartierung_bericht_k6p.md.“

# Aktueller Auftrag der Handkartierung: K-6l – Wiederfinden ohne Antrieb am Roboter und Nachrechnung an K-6i/K-6j – ausgeführt am 13.12.2026, archiviert

**Festgehalten am 13.12.2026.** Er wird aktiv, sobald Christopher ihn
übergibt. Er läuft auf dem **Jetson**, **ohne Antrieb**: Der Start läuft nie
mit `--antrieb`, `base_hardware` läuft nie, niemand nimmt `/cmd_vel` ab.
**Amadeus fährt nicht.** Bewegt wird er nur von Christopher, von Hand: leicht
angehoben und auf den Stützrädern geschoben oder getragen. Die
Antriebsmotoren sind dabei gesperrt; die Odometrie sieht 0 m, nur der Kreisel
sieht die Drehung. Der Auftrag hat einen **neuen Build** (Release
`k6l-<STAMP>` mit `k6l.env`); die Releases aus K-6e und K-6j bleiben liegen.

Teile des Auftrags: Bestand und Stand (Schritte 0 und 1), Tests (Schritte 2
und 5), Nachrechnung an K-6j und K-6i ohne Start (Schritt 3), neuer Build
(Schritt 4), Start ohne Antrieb mit Standaufnahme und freiem Erproben
(Schritte 6 bis 11), Bericht. Die Tests der Pakete laufen erst nach dem
Build (Schritt 5): Sie brauchen den Install dieses Stands.

**Warum es ihn gibt:**
1. **Wiederfinden am Roboter.** In K-6j wurde Amadeus bei laufendem Start
   versetzt, und die Software bemerkte es nicht (KONZEPT 2.22, 2.23).
   Seither ist das Paket Wiederfinden gebaut und in der Simulation geprüft
   (STATUS, Blöcke vom 12.12.2026). Am Roboter lief es noch nie. Am Roboter
   beginnt die Reihenfolge mit der Stufe `suchen` ohne Antrieb (STATUS
   12.12.2026 spät). Was die Simulation nur gespielt hat, wird hier gezählt:
   gerades Tragen (dort bemerkte es nur die Lageprüfung, nach 0,4 bis
   0,8 s), Auslösungen des Schattens „Bewegung ohne Befehl“ und die
   Rechenzeit der Lageprüfung (KONZEPT 10.17, Nachtrag).
2. **Nachrechnung für `bewegung_scharf`.** Dieser Zusatz kommt erst an den
   Roboter, wenn an Aufzeichnungen echter Missionen nachgerechnet ist, ob er
   bei befohlener Fahrt nie auslöst (KONZEPT 10.17, STATUS 12.12.2026
   abends). Das rechnet Auswertung 5 an K-6i und K-6j nach, ohne Start.
3. **Erst messen für das Freikommen** (KONZEPT 10.19): Hätten die gerade und
   die gebogene Spurregel die echten Halte in K-6i und K-6j befreit
   (Auswertung 6 Teil A und B, P-G1)? Wie stark driftet der Kreisel im
   Stand, und passt die Drehung laut Rädern zum Kreisel (Auswertung 7,
   P-G3)? Wie viele eigene Laserpunkte sieht der Laser im Stand bei freier
   Umgebung (P-G7)? Die Drift ohne Berührung und P-G7 belegt nur eine neue
   Standaufnahme (`tools/kartierung/README.md`, Abschnitt
   `raumfahrt_messung`).

**Versetzen bei laufendem Start ist hier der Zweck der Messung.** Ohne
Antrieb kann Amadeus mit einer falschen Lage nicht fahren. Für jeden Start
mit Antrieb gilt unverändert: Amadeus bei laufendem Start nicht von Hand
versetzen, außer bei „braucht Hilfe“ in einem Stand mit `suchen` (AGENTS.md,
KONZEPT 10.13, 10.17). Dieser Auftrag ändert daran nichts.

**Freies Erproben (KONZEPT 10.13):** Christopher entscheidet im Ablauf, wohin
und wie oft er Amadeus schiebt oder trägt, gerade oder mit Drehen, auch in
einen anderen Raum. Der Agent bittet nicht um jeden Schritt. Er zeichnet
durchgehend auf, liest mit und meldet sich nur, wenn etwas gefährlich ist
oder die Messung nicht mehr läuft. Raumaufträge („Hinfahren“) sind nicht
nötig: Ohne Antrieb fährt Amadeus nicht.

**Allgemein bleiben (KONZEPT 10.14):** Dieser Auftrag ändert keinen Code und
keinen Wert. Die Zahlen dienen dazu, Fehler zu finden und die allgemeinen
Regeln zu prüfen, nicht dazu, Werte an diese Wohnung anzupassen.

**Fragen dieses Auftrags** (beantworten die Werkzeuge mit Zahlen, nicht der
Agent durch Deuten):
1. Hätte die Regel „Bewegung ohne Befehl“ in K-6i und K-6j bei befohlener
   Fahrt ausgelöst? (Auswertung 5: die Zeile „Bewegung ohne Befehl (Regel des
   Pakets, aus /odom und /cmd_vel_nav): … davon in Fahrten …“ und je Fahrt
   die Zeile „Bewegung ohne Befehl (Regel des Pakets Wiederfinden, aus /odom
   und /cmd_vel_nav nachgerechnet): …“.)
2. Hätte die laufende Lageprüfung in K-6i und K-6j die Freigabe entzogen,
   ohne dass vorher jemand Amadeus bewegt hatte? (Auswertung 5: „Fahrten ohne
   Anlass …“.)
3. Hätten die gerade und die gebogene Spurregel die echten Halte befreit?
   (Auswertung 6 Teil A: „Rückfahrt zugelassen …“; Teil B: „Bei Anlass
   Regler – gerade Regel: …; gebogene Regel: …; nur mit der gebogenen
   zugelassen: …“ und „Danach die gewollte Drehung frei – …“.)
4. Kreisel und Räder: Gierdrift im Stand und der Vorschlag daraus
   (Auswertung 7 a, belastbar nur aus der Standaufnahme), Drehung laut Rädern
   gegen Kreisel (Auswertung 7 b; an K-6i und K-6j aus den Encoderständen).
5. Eigene Laserpunkte im Stand bei freier Umgebung (Auswertung 7 d der
   Standaufnahme).
6. Stufe `suchen` am Roboter: Wie viele Suchaufträge gab es, und wie viele
   begannen, während Amadeus getragen wurde? Wie oft löste der Schatten aus,
   auch im Stand ohne Berührung? Ob und wann (nur als obere Schranke)
   bemerkte die Lageprüfung ein gerades Schieben? Wie lange rechnet die
   Lageprüfung am Roboter? Wie oft war die Sicht verdeckt? Fand er sich nach jedem Absetzen wieder, und wie
   lange dauerte es? Wie oft meldete er „braucht Hilfe“?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.22, 2.23, 10.13, 10.14, 10.16 bis 10.19); [STATUS.md](STATUS.md) „Genau ein nächster Schritt“ und die Reihenfolge am Roboter (Block 12.12.2026 spät); MASTERPLAN §9.1 (je Realtest eine Verhaltensänderung: hier nur die Stufe `suchen`, ohne Antrieb) und §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; unter `src/` und in den Werkzeugen (`tools/kartierung/*.py`, `*.sh`) unverändert seit `0c44897` (Schritt 1 prüft das); gegenüber dem Build von K-6j (`09c93b5`) geändert nur die Pakete `mission_manager`, `robot_bringup` und `robot_navigation`. Am Jetson: Release `k6j-20261211_1436` mit `k6j.env` und der Aufzeichnung `$SH_PR/k6j/aufz/`; Release `k6e-20261210_2326` mit `k6e.env` und der Aufzeichnung `$SH_PR/k6i/aufz/`; neu das Release `k6l-<STAMP>` mit `k6l.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e` |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6l.md`: Nachrechnung an K-6j und K-6i (Auswertungen 5, 6 Teil A und B, 7), die Zahlen der Stufe `suchen` am Roboter (Standaufnahme und freies Erproben) und Antworten auf die sechs Fragen, nur mit Zahlen der Werkzeuge |
| Nicht-Ziele | kein `--antrieb`, kein `base_hardware`, keine Fahrt; keine andere Stufe als `suchen`; kein `--bewegung-scharf`, kein `--heck-bestaetigt`, kein `--freikommen` (Einführungsreihenfolge im STATUS); keine Änderung an Code, Parametern, `k6e.env`, `k6j.env`, vorhandenen Dateien der alten Releases, Räumen oder Fahrzielen (neu in den alten Releases sind nur die Dateien `messung_k6l*` in deren Prüfordnern `$SH_PR/k6j` und `$SH_PR/k6i`, Schritte 2 und 3); kein `ros2 topic pub`, kein `ros2 topic echo`, kein `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`; die Aufzeichnungen nie öffnen, kopieren, anzeigen, ändern oder löschen (nur `auswerten`); keine Bewertung „bestanden“ |
| Rückfall | Neu am Jetson: das Release `k6l-<STAMP>` (darin `pruefung/k6l/` mit den beiden neuen Aufzeichnungen), `k6l.env`, `$SH_PR/k6j/messung_k6l*` (Prüfordner von `k6j.env`), `$SH_PR/k6i/messung_k6l*` (Prüfordner von `k6e.env`) und der Bericht; löschen genügt. Hinweis: Mit der Arbeitskopie auf diesem Stand besteht ein Start mit `k6j.env` die Vorprüfung nicht mehr (Fahrtor und Missionsdienst sind seit K-6j geändert); ein späterer Start nimmt `k6l.env` |
| Bereich und Freigabe | **Ohne Aktoren** (LAB-1 §3, rein lesender Vorlauf): Der Not-Halt am Roboter ist gelöst, damit die Radsensoren antworten; kein Prozess steuert den Antrieb (Start ohne `--antrieb`, es läuft nur der Leser der Radsensoren). Keine Fahrfreigabe, keine Fahrt. Amadeus bewegt nur Christopher von Hand, in den Räumen der Wohnung, wohin und wie oft er will |

## Regeln

- **Nur die Befehle unten.** `start_raumfahrt.sh` nur wie in Schritt 7, nie
  mit `--antrieb`. Kein `ros2 topic pub`, kein `ros2 topic echo`, kein
  `ros2 param set`, kein `ros2 action send_goal`, kein `ros2 bag`, kein
  `raumauftrag.py --raum` und kein `--abbrechen`, kein App-Betrieb, kein
  `systemctl start/stop`, kein `colcon` außer dem Build in Schritt 4.
- **Alle Blöcke** mit einem Zeitlimit von 600000 ms ausführen. **Jeder Block
  läuft in einer neuen Shell** und beginnt so, wie er abgedruckt ist (`cd`,
  `source …env`, `D=…`); nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit, kein Push.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Zustände, Zeiten, Abstände und Zählwerte dürfen
  hinein. Aus dem Protokoll des Starts nur die Zeilen der Blöcke unten. Die
  Aufzeichnungen (`aufz/`, `stand/`) werden nie geöffnet, kopiert oder
  angezeigt; aus ihnen kommt nur, was `auswerten` ausgibt. Die Dateien
  `*.json` der Auswertung bleiben am Jetson und kommen nicht in den Bericht.
- **Nie zwei Auswertungen zugleich, und keine Auswertung, solange der Start
  läuft** (die Rechenzeit der Lageprüfung ist ein Messwert). Eine
  Aufzeichnung erst auswerten, wenn sie beendet ist (SQLite-Sperre,
  `tools/kartierung/README.md`).
- **Signale nur als genau ein SIGINT an den geprüften Start** (Schritt 10;
  bei einem Neustart in Schritt 7 an den jeweiligen Start). Kein `pkill -f`,
  kein `killall`, kein `kill -9`, nie an die Prozessgruppe, kein Signal an
  Aufzeichnung, Beobachtung oder Auswertung (sie enden von selbst).
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B, V, N, F, W,
  M, X, E und die Ende-Nachricht, dazu Rückfragen in den Fällen dieser
  Regeln. Nach A, V und W auf seine Antwort warten. **Jede Nachricht von
  Christopher** wörtlich in den Bericht, mit der Uhrzeit, zu der der Agent
  sie liest (`date +%T`); im freien Erproben stattdessen mit dem Fenster,
  in dem er sie schrieb (Schritt 9, „Zeit seiner Nachrichten“).
- **Ohne Antrieb heißt ohne Antrieb:** Zeigt ein Werkzeug `base_hardware` im
  Netz oder einen Empfänger von `/cmd_vel` (außer dem mitlesenden
  Aufzeichner), oder meldet Christopher, dass sich ein Rad von selbst dreht:
  sofort **X**, dann Schritt 10.
- **„NICHT BEREIT“ während des freien Erprobens ist erwartet** (Amadeus ist
  versetzt, der Wächter sucht) und kein Abbruch.
- **Tippt Christopher doch „Hinfahren“:** kein Abbruch (ohne Antrieb fährt
  nichts); die Zeilen der Mission aus der Beobachtung in den Bericht.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/k6j-20261211_1436 ~/.local/share/amadeus/releases/k6e-20261210_2326 \
  ~/roboter_worktrees/k6j.env ~/roboter_worktrees/k6e.env \
  ~/.local/share/amadeus/releases/ap06-20261010T070231Z/native-install/behaviortree_cpp/share/behaviortree_cpp/cmake \
  2>&1 | sed "s|$HOME|~|g"
for p in ~/roboter_worktrees/k6l.env ~/.local/share/amadeus/releases/k6l-*; do
  [ -e "$p" ] && echo "GIBT ES SCHON: $p" | sed "s|$HOME|~|g"; done
(source ~/roboter_worktrees/k6j.env; ls -d "$SH_PR/k6j/aufz/metadata.yaml" 2>&1 | sed "s|$HOME|~|g"
 grep -c '"ende"' "$SH_PR/k6j/aufz-aufzeichnung.json"; ls "$SH_PR/k6j" | grep -c '^messung_k6l')
(source ~/roboter_worktrees/k6e.env; ls -d "$SH_PR/k6i/aufz/metadata.yaml" 2>&1 | sed "s|$HOME|~|g"
 grep -c '"ende"' "$SH_PR/k6i/aufz-aufzeichnung.json"; ls "$SH_PR/k6i" | grep -c '^messung_k6l')
df -B1G --output=avail ~ | tail -n 1; free -m | sed -n 2p
git status --short
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0); alle fünf Pfade aus `ls`
vorhanden; keine Zeile „GIBT ES SCHON“; je Aufzeichnung (erst K-6j, dann
K-6i) der Pfad zu `metadata.yaml`, dann `1` und `0`; mindestens **10** GB
frei (Build und zwei Aufzeichnungen); `git status` gibt nichts aus.

- Läuft ein Robotik-Stack: nichts beenden, berichten, Ende.
- Fehlt ein Release, eine env-Datei, eine Aufzeichnung oder der Ordner von
  `behaviortree_cpp` (der Build braucht ihn), steht eine Zeile „GIBT ES
  SCHON“ da (anderer Lauf dieses Auftrags), ist eine Zahl `messung_k6l`
  größer als `0`, oder zeigt `git status` etwas: berichten, Christopher
  fragen, ohne seine Antwort nichts bauen, nichts auswerten, nichts starten.
- Weniger als 10 GB frei: berichten, Ende.

## Schritt 1 – Stand holen

**Woher dieser Auftrag gelesen wird:** Bis zum `git pull` liegt in der
Arbeitskopie ein älterer Stand. Darum diesen Auftrag zuerst aus dem geholten
Stand lesen, ohne die Arbeitskopie zu ändern (wie in K-6j):

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git fetch origin claude/blissful-pasteur-s1eivj && git show origin/claude/blissful-pasteur-s1eivj:docs/handkartierung/AUFTRAG.md > /tmp/auftrag_k6l.md && head -n 1 /tmp/auftrag_k6l.md
```

Erwartet: die Überschrift dieses Auftrags (K-6l). Dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "src und Werkzeuge seit 0c44897: $(git diff --stat 0c44897 HEAD -- src/ 'tools/kartierung/*.py' 'tools/kartierung/*.sh' | wc -l) Zeilen"
echo "Pakete seit dem Build von K-6j: $(git diff --name-only 09c93b5 HEAD -- src/ | cut -d/ -f2 | sort -u | tr '\n' ' ')"
for t in 'Stand der Auswertung raumfahrt_messung 7' 'ganze Aufzeichnung (Auswertung 5, Paket' \
    'Freikommen, was wäre gewesen (Auswertung 6, Teil A' 'Freikommen, beide Regeln (Auswertung 6, Teil B' \
    'Kreisel, Räder und eigene Laserpunkte (Auswertung 7'; do
  echo "$(grep -cF "$t" tools/kartierung/raumfahrt_messung.py) $t"; done
grep -cF 'Wiederfinden: Stufe $WIEDERFINDEN (wiederfinden:=$WIEDERFINDEN)' tools/kartierung/start_raumfahrt.sh
grep -cF "WIEDERFINDEN_GEBAUT = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen')" src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -cF 'Wiederfinden: Stufe suchen – wie pruefen' src/robot_bringup/launch/raumfahrt_kern.launch.py
grep -cF "RELOCALIZATION_ORDER_LOG = 'Wiederfinden: Suchauftrag'" src/robot_navigation/robot_navigation/localization_guard.py
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „src und Werkzeuge seit 0c44897: 0 Zeilen“, „Pakete seit dem Build
von K-6j: mission_manager robot_bringup robot_navigation“, fünf Zeilen, die
mit `1` beginnen (Auswertungen 5, 6 Teil A, 6 Teil B und 7 im Werkzeug),
dann viermal `1` (Stufe `suchen` in Startskript und Kern, Meldung im Log,
Suchauftrag im Wächter). Jede Abweichung: nichts bauen, nichts starten,
berichten, Ende.

## Schritt 2 – Tests der Auswertung (vor der Nachrechnung)

Mit geladener ROS-Umgebung (ohne sie fehlen `rosbag2_py` und die
Nachrichtentypen); die Auswertung lädt die Bausteine aus dem Quelltext
dieses Stands, darum genügt hier `k6j.env`:

```bash
source ~/roboter_worktrees/k6j.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_raumfahrt_messung.py tools/kartierung/test_raumfahrt_messung_spur.py \
  tools/kartierung/test_raumfahrt_messung_freikommen.py src/robot_navigation/test/test_freikommen_weg.py \
  2>&1 | tail -3 | tee "$SH_PR/k6j/messung_k6l_tests.txt"
```

Erwartet: keine Fehlschläge, genau 1 übersprungen (der echte Aufzeichner,
nur mit `RAUMFAHRT_ROS_TEST=1`; in der Cloud unter Jazzy: 260 bestanden, 1
übersprungen; die Zahlen sind nur ein Anhalt). Die Tests bauen kleine
Aufzeichnungen in einem Temp-Verzeichnis und starten keinen ROS-Knoten.
Schlägt etwas fehl: Ausgabe ganz in den Bericht, nichts auswerten, nichts
bauen, Ende.

## Schritt 3 – Nachrechnung an K-6j und K-6i (ohne Start)

Die volle Auswertung, also mit Auswertung 4 (Vollscan-Suche am Ende jeder
Pause), 5 (Lageprüfung nachgerechnet, Bewegung ohne Befehl), 6 Teil A und B
und 7. **Nacheinander, nie zwei zugleich:** erst K-6j (rund 0,9 GB
Aufzeichnung), dann K-6i (rund 0,2 GB). Die Lageprüfung rechnet alle 0,5 s
der Aufzeichnung eine Probe; das kann am Jetson länger dauern als in K-6k.

**K-6j** im Hintergrund starten:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung_k6l.json" \
  > "$D/messung_k6l_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung_k6l.pid"; echo "Auswertung PID $(cat "$D/messung_k6l.pid")"
```

Dann abfragen, bis sie fertig ist (den Block höchstens viermal; kein zweiter
Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
Q=$(cat "$D/messung_k6l.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_k6l_roh.txt" | sed "s|$HOME|~|g" > "$D/messung_k6l.txt"; wc -l < "$D/messung_k6l.txt"
  grep -E "^Messung der Raumfahrt|^FEHLT|^Drehgrenze|^Lageprüfung und Bewegung|^  (Lageprüfung des Lokalisierers|Nachgerechnet mit|Lageprüfung nicht nachgerechnet|Fahrten ohne Anlass|Bewegung ohne Befehl \(Regel des Pakets[,)])|^Freikommen, |^  Bei Anlass Regler|^  Danach die gewollte|^Kreisel, Räder|^  \((a|b|d)\)|^FEHLER|^Traceback" \
    "$D/messung_k6l.txt" | cut -c1-600; fi
```

Erwartet:
- Die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung 7“;
  „Drehgrenze des Reglers für Auswertung 3: max_angular_accel 20,0 rad/s²
  (nav2_raumfahrt.yaml dieses Stands), also ±1,00 rad/s je Takt – kann nicht
  greifen“.
- In `messung_k6l.txt` je Fahrt die Zeilen „Lageprüfung nachgerechnet
  (Auswertung 5, …“ und „Bewegung ohne Befehl (Regel des Pakets
  Wiederfinden, aus /odom und /cmd_vel_nav nachgerechnet): …“.
- Der Abschnitt „Lageprüfung und Bewegung ohne Befehl, ganze Aufzeichnung
  (Auswertung 5, Paket Wiederfinden):“ mit „Lageprüfung des Lokalisierers
  (/localization/pose_check_json) nicht aufgezeichnet: Sie sendet nur mit
  wiederfinden ab beobachten.“ (K-6j lief ohne Wiederfinden), „Nachgerechnet
  mit pose_check (Quelltext dieses Stands): …“, „Fahrten ohne Anlass …“ und
  „Bewegung ohne Befehl (Regel des Pakets, aus /odom und /cmd_vel_nav): …
  Bewegung(en), davon in Fahrten …“.
- „Freikommen, was wäre gewesen (Auswertung 6, Teil A; …“, „Freikommen,
  beide Regeln (Auswertung 6, Teil B, P-G1; …“ mit „Drehung laut Rädern aus
  …“ (die Encoderstände), bei Halten mit Anlass Regler die Zeilen „Bei Anlass
  Regler – gerade Regel: …“ und „Danach die gewollte Drehung frei – …“.
- „Kreisel, Räder und eigene Laserpunkte (Auswertung 7, P-G3 und P-G7):“
  mit den Teilen (a), (b), (d). **Vorbehalte an K-6i und K-6j** (so in den
  Bericht): Den Kreisel roh haben diese Aufzeichnungen nicht („(a) Thema
  fehlt in der Aufzeichnung: /shadow/hwt601/imu/yaw_rate (Kreisel roh; Drift
  nur aus /odom)“). Ein Stand in (a) ist ein Stück ohne Fahrbefehl, in dem
  `/odom` steht; in K-6j wurde Amadeus zwischen den Fahrten auch von Hand
  bewegt. Belastbar für die Drift ohne Berührung ist nur die Standaufnahme
  (Schritt 8). In (d) können im
  Polster fremde Punkte liegen (die Zeile sagt es); verlässlich ist dort nur
  „im Umriss ohne Polster“.

Steht „FEHLER in der Auswertung 4 …“ oder „nicht nachgerechnet (…)“ da: so
in den Bericht, nicht wiederholen. Endet die Auswertung mit einem Fehler
(Traceback): Ausgabe ganz in den Bericht, weiter mit K-6i.

**Läuft sie nach vier Abfragen noch:** kein Signal, keine zweite
Auswertung, K-6i nicht starten. An Christopher **W:** „Die Nachrechnung an
K-6j läuft nach gut einer halben Stunde noch. Soll ich weiter warten
(höchstens noch eine halbe Stunde) oder hören wir für heute auf?“ Bei
„weiter warten“ den Abfrageblock noch höchstens viermal; läuft sie dann noch
oder sagt er „aufhören“: berichten (die Auswertung läuft im Hintergrund
weiter, kein Signal), Ende.

**K-6i** erst, wenn K-6j fertig ist (Prüfordner des K-6e-Stands; damals fuhr
der Regler mit der Drehgrenze 2,0, sie zählt nur für Auswertung 3):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6i"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --drehgrenze 2.0 --json "$D/messung_k6l.json" \
  > "$D/messung_k6l_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung_k6l.pid"; echo "Auswertung PID $(cat "$D/messung_k6l.pid")"
```

Abfragen wie oben, aber mit `source ~/roboter_worktrees/k6e.env;
D="$SH_PR/k6i"` am Anfang (sonst derselbe Block, höchstens viermal):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6i"
Q=$(cat "$D/messung_k6l.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_k6l_roh.txt" | sed "s|$HOME|~|g" > "$D/messung_k6l.txt"; wc -l < "$D/messung_k6l.txt"
  grep -E "^Messung der Raumfahrt|^FEHLT|^Drehgrenze|^Lageprüfung und Bewegung|^  (Lageprüfung des Lokalisierers|Nachgerechnet mit|Lageprüfung nicht nachgerechnet|Fahrten ohne Anlass|Bewegung ohne Befehl \(Regel des Pakets[,)])|^Freikommen, |^  Bei Anlass Regler|^  Danach die gewollte|^Kreisel, Räder|^  \((a|b|d)\)|^FEHLER|^Traceback" \
    "$D/messung_k6l.txt" | cut -c1-600; fi
```

Erwartet wie bei K-6j, aber „Drehgrenze des Reglers für Auswertung 3:
max_angular_accel 2,0 rad/s² (Angabe), also ±0,10 rad/s je Takt“ (ohne „kann
nicht greifen“). Läuft sie nach vier Abfragen noch: wie bei K-6j, mit
Nachricht W, darin „K-6i“ statt „K-6j“; nichts bauen, solange sie läuft.

## Schritt 4 – Neues Release und Build

```bash
STAMP=$(date +%Y%m%d_%H%M); echo "STAMP=$STAMP"
```

Dann (`STAMP` von oben einsetzen; nichts Vorhandenes wird überschrieben):

```bash
STAMP=<STAMP>; R=~/.local/share/amadeus/releases/k6l-$STAMP
[ ! -e "$R" ] && [ ! -e ~/roboter_worktrees/k6l.env ] && mkdir -p "$R/pruefung" && \
  cp ~/roboter_worktrees/k6j.env ~/roboter_worktrees/k6l.env && echo angelegt
```

In `~/roboter_worktrees/k6l.env` mit dem Datei-Werkzeug nur die Zeile
`export SH_REL=…` auf `$HOME/.local/share/amadeus/releases/k6l-<STAMP>`
ändern. Prüfen:

```bash
source ~/roboter_worktrees/k6l.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR" | sed "s|$HOME|~|g"
printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -c "roboter_ws/install"
diff ~/roboter_worktrees/k6j.env ~/roboter_worktrees/k6l.env
mkdir -p "$SH_PR/k6l"
```

Erwartet: „angelegt“; `rc=0`; `SH_SRC` ist
`~/roboter_worktrees/selbstheilung-v2`, `SH_REL` und `SH_PR` liegen unter
`k6l-<STAMP>`; Zähler `0`; `diff` zeigt genau die eine Zeile. Fehlt
„angelegt“: nichts bauen, berichten, Ende. **Jeder ROS-Befehl ab hier
beginnt mit `source ~/roboter_worktrees/k6l.env`.**

Build (wie in K-6j, dieselben 14 Pakete, einige Minuten):

```bash
source ~/roboter_worktrees/k6l.env && cd "$SH_SRC" && \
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
  2>&1 | tee "$SH_PR/k6l/build.log" | tail -25; echo "rc=${PIPESTATUS[0]} dauer_s=$SECONDS"
```

Danach prüfen, dass der Install diesem Stand entspricht (die geänderten
Module und Dateien der drei Pakete, je aus der geladenen Umgebung gegen den
Quelltext):

```bash
source ~/roboter_worktrees/k6l.env; I="$SH_REL/product-install"; cd "$SH_SRC"
ls "$I" | wc -l
for m in robot_navigation.localization_guard robot_navigation.global_scan_localizer robot_navigation.pose_check \
    robot_navigation.localization_contract robot_navigation.relocalization_policy robot_navigation.cmd_vel_mission_gate \
    mission_manager.mission_manager_node mission_manager.execution_policy; do
  f=$(python3 -c "import importlib.util, sys; print(importlib.util.find_spec(sys.argv[1]).origin)" "$m" 2>/dev/null)
  case "$f" in "$I"/*) w="im Release";; *) w="NICHT IM RELEASE";; esac
  cmp -s "$f" "src/${m%%.*}/${m//.//}.py" && echo "gleich, $w: $m" || echo "ANDERS, $w: $m"
done
for d in robot_bringup/config/nav2_raumfahrt.yaml robot_bringup/launch/raumfahrt_kern.launch.py \
    mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml; do
  cmp -s "$I/${d%%/*}/share/$d" "src/$d" && echo "gleich: $d" || echo "ANDERS: $d"
done
```

Erwartet: `rc=0`; `25` (wie in K-6j); acht Zeilen „gleich, im Release: …“
und drei Zeilen „gleich: …“. Jede Abweichung, ein Build-Fehler oder ein
fehlendes Paket: nichts starten, berichten, Ende.

## Schritt 5 – Tests der Pakete unter Humble (nach dem Build)

```bash
source ~/roboter_worktrees/k6l.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  src/robot_navigation/test/test_localization_guard_node.py \
  src/robot_navigation/test/test_localization_contract.py \
  src/robot_navigation/test/test_pose_check.py \
  src/robot_navigation/test/test_global_scan_localizer_pose_check.py \
  src/robot_navigation/test/test_relocalization_policy.py \
  src/robot_navigation/test/test_referenz_stand_navigation.py \
  src/robot_navigation/test/test_raumfahrt_ohne_nahbereich_tor.py \
  src/mission_manager/test/test_standort_meldungen.py \
  src/mission_manager/test/test_execution_policy.py \
  src/mission_manager/test/test_referenz_stand_missionsdienst.py \
  src/mission_manager/test/test_notaus_beendet_raumfahrt.py \
  src/mission_manager/test/test_weg_versperrt.py \
  src/robot_bringup/test/test_raumfahrt_wiederfinden_contract.py \
  src/robot_bringup/test/test_raumfahrt_launch_contract.py \
  src/robot_bringup/test/test_raumfahrt_kollisionsmonitor.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py \
  tools/kartierung/test_raumfahrt_pruefen.py tools/kartierung/test_raumauftrag.py \
  2>&1 | tail -5 | tee "$SH_PR/k6l/tests_pakete.txt"
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=229 ROS_LOCALHOST_ONLY=1 RAUMFAHRT_ROS_TEST=1 RAUMFAHRT_TEST_DOMAENE=229 \
  python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_raumfahrt_messung.py -k MitRos \
  2>&1 | tail -5 | tee "$SH_PR/k6l/tests_aufzeichner.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 1432 bestanden, 16
übersprungen; der zweite Aufruf: 1 bestanden; die Zahlen sind nur ein
Anhalt). Die Tests decken Wächter, Lageprüfung, Wiederfinden-Ablauf,
Missionsregeln, die Startverträge der Stufe `suchen`, das Prüfwerkzeug und
die Beobachtung ab. Der zweite Aufruf startet den Aufzeichner kurz in einer
eigenen Domäne (229, nur lokal) und prüft, dass er nur liest. Schlägt etwas
fehl: Ausgabe ganz in den Bericht, nichts starten, Ende.

## Schritt 6 – Vorbereitung bei Christopher (Nachricht A)

**A:** „Heute fährt Amadeus nicht, der Antrieb bleibt aus. Wir prüfen, wie
er sich selbst wiederfindet, wenn du ihn versetzt (Stufe ‚suchen‘). Bitte:
1. Amadeus an eine freie Stelle schieben, an der er sich schon
   wiedergefunden hat (etwa die Mitte des Labors), Blick in den Raum, rundum
   mindestens 60 cm frei.
2. Den Not-Halt am Roboter lösen (die Radsensoren antworten nur dann; kein
   Programm steuert den Antrieb).
3. Mindestens einen Meter zur Seite gehen, nicht direkt vor oder hinter
   Amadeus, und ihn nicht berühren, bis ich ‚Stand fertig‘ schreibe. Zuerst
   misst er beim Start den Nullpunkt des Kreisels, danach nehme ich eine
   Minute Stand auf. Das dauert zusammen einige Minuten.
4. Die App kannst du öffnen (Reiter ‚Karte‘); ‚Hinfahren‘ ist heute nicht
   nötig.
5. Bitte nur diesen einen Agenten am Jetson laufen lassen.
Schreib ‚bereit‘, wenn Amadeus steht.“

Schritt 7 erst nach „bereit“.

## Schritt 7 – Start ohne Antrieb mit `--wiederfinden suchen`

Vor einem **wiederholten** Start (nach V oder N) zuerst die Dateien des
vorigen Starts beiseitelegen:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
N=$(ls -d "$D"/start[0-9] 2>/dev/null | wc -l); mkdir "$D/start$((N+1))" && \
  mv "$D"/vor_start.txt "$D"/start.txt "$D"/raumfahrt.log "$D"/raumfahrt.pid "$D"/zustand1*.txt "$D"/ende.txt "$D/start$((N+1))/" 2>/dev/null; ls "$D/start$((N+1))"
```

Dann (auch beim ersten Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
K=wohnung/20261207T140133130753Z-2a35c5c2672e
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start --wiederfinden suchen | tee "$D/vor_start.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still --wiederfinden suchen \
  --fassung "$K" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"; cat "$D/raumfahrt.pid"; sleep 60
sed "s|$HOME|~|g" "$D/start.txt" | tail -n 20
grep -E "\[ERROR\]|Traceback" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
echo "Meldung Stufe suchen: $(grep -c 'Wiederfinden: Stufe suchen – wie pruefen' "$D/raumfahrt.log")"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen | tee "$D/zustand1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet:
- `vor_start.txt`: „Geladene Umgebung gegen diesen Stand: gleich …“ nennt
  auch „Wächter“, „Lokalisierer“, „Lageprüfung“, „Lokalisierungsvertrag“,
  „Wiederfinden-Ablauf“ und „Missionsregeln“; keine Zeile „ANDERS als in
  diesem Stand: …“; die letzte Zeile ist „VOR DEM START: frei“.
- `start.txt`: „Start Raumfahrt OHNE Antrieb (niemand nimmt /cmd_vel ab);
  Karte: …“, „Wiederfinden: Stufe suchen (wiederfinden:=suchen)“ und „PID …
  (ros2 launch).“; **keine** Zeile „WARNUNG: --antrieb …“.
- keine Fehlerzeile; „Meldung Stufe suchen: 1“.
- `zustand1.txt`: „Wiederfinden-Stufe: suchen wie verlangt (…)“,
  „Lageprüfung (Stufe suchen, Freigabebedingung des Wächters): …“, „Wächter
  (Stufe suchen): Phase …“, „Wiederfinden laut Ausgabe des Starts
  (Zeilen des Wächters, Stufe suchen): …“, „Fahrbefehle /cmd_vel: Sender …;
  Empfänger keiner“; die letzte Zeile ist „BEREIT (ohne Antrieb)“. Hinweise
  („HINWEIS: …“) sperren ohne Antrieb nicht; in den Bericht.

Sonst:
- **`start.txt` endet mit „VOR DEM START: NICHT FREI – …“:** Es läuft nichts.
  Gründe in den Bericht, an Christopher **F:** „Heute geht es nicht weiter:
  Die Prüfung vor dem Start war nicht frei (Gründe im Bericht). Du kannst den
  Not-Halt am Roboter wieder drücken.“, Ende.
- **„NICHT BEREIT“:** nach 30 s einmal wiederholen (dieselbe Zeile mit
  `zustand1b.txt`). Enthält der erste Grund „kurz warten und noch einmal
  prüfen“: alle 20 s wiederholen (`zustand1c.txt` …), höchstens 2 Minuten.
  Dann nach dem **ersten Grund** der letzten Datei:
  - **„… Start mit einem SIGINT beenden, Amadeus an eine Stelle schieben …“,
    „der Wächter braucht Hilfe (Stufe suchen): …“ oder „Startplatz zu eng
    (…)“:** Schritt 10 ohne Nachricht E und ohne Auswertung, danach **V:**
    „Amadeus findet sich an dieser Stelle nicht eindeutig wieder oder steht
    zu eng. Bitte Amadeus etwas näher an die Mitte des Raums schieben (Blick
    in den Raum, rundum 60 cm frei), wieder mindestens einen Meter zur Seite
    gehen und ‚bereit‘ schreiben.“ Nach seinem „bereit“ Schritt 7
    wiederholen. (Für die Standaufnahme braucht es einen sauberen Start; die
    Ausnahme „braucht Hilfe“ gilt erst im freien Erproben.)
  - **„HWT-Prüfung nicht bereit (…)“ oder Wiederfinden bestätigt, aber ein
    Knoten nicht aktiv:** Grund wörtlich in den Bericht. Beim ersten Mal mit
    „HWT-Prüfung“ zuerst fragen: „Ist der Not-Halt am Roboter gelöst?“ (auf
    Antwort warten). Dann Schritt 10 ohne Nachricht E und ohne Auswertung,
    dann **N:** „Ich starte neu, Amadeus bitte nicht bewegen.“, dann
    Schritt 7 wiederholen.
  - **Ein Grund zu `/cmd_vel` oder `base_hardware`:** sofort **X**
    (Regel „Ohne Antrieb heißt ohne Antrieb“), Schritt 10, Ende.
  - **Höchstens zwei Neustarts insgesamt.** Danach oder bei jedem anderen
    Grund: Gründe in den Bericht, Schritt 10, Ende.

## Schritt 8 – Standaufnahme (60 s, niemand berührt Amadeus)

Amadeus steht frei (nichts im Umriss und im Polster), Christopher steht
mindestens einen Meter entfernt. Die Standaufnahme belegt P-G3 (Drift im
Stand ohne Berührung) und P-G7 (eigene Laserpunkte); Ablauf wie im README
(`tools/kartierung/README.md`, Abschnitt `raumfahrt_messung`, Standaufnahme):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
P="$(cat "$D/raumfahrt.pid")"
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/stand" \
    --hoechstens 60 --solange-pid "$P" > "$D/stand.txt" 2>&1 < /dev/null &
  echo $! > "$D/stand.pid"; echo "Standaufnahme PID $(cat "$D/stand.pid")"
else
  echo "PID $P ist nicht der Start – keine Aufzeichnung"
fi
sleep 75
grep -v "^\[" "$D/stand.txt" | sed "s|$HOME|~|g"
Q=$(cat "$D/stand.pid" 2>/dev/null); [ -n "$Q" ] && [ -d "/proc/$Q" ] && echo "STANDAUFNAHME LÄUFT NOCH" || echo "Standaufnahme nicht mehr aktiv"
```

Erwartet in `stand.txt`: „Aufzeichnung gestartet: Knoten
raumfahrt_messung_aufzeichnung, PID …, 19 Themen, höchstens 60 s“, dann
„Nach 10 s: N von 19 Themen mit Sender“ und am Ende „Aufzeichnung beendet:
Höchstdauer erreicht; metadata da, …“, dazu „Standaufnahme nicht mehr
aktiv“. Ohne Sender sein dürfen nur die Fahrt-Themen in der Klammer „(erst
bei einer Fahrt: …)“ und `/base_hardware/state_json` (nur mit Antrieb). Mit
Sender **müssen** `/fusion/hwt601/wheel_odom_raw` (ohne Antrieb vom
motorlosen Encoderleser), `/shadow/hwt601/imu/yaw_rate`, `/odom`,
`/scan_normiert` und, mit der Stufe `suchen`, `/localization/pose_check_json`
sein (steht dort die Klammer „(nur mit wiederfinden ab beobachten: …)“, fehlt
der Lageprüfung der Sender).

- „STANDAUFNAHME LÄUFT NOCH“: 15 s warten, die letzten beiden Zeilen des
  Blocks noch einmal; kein Signal.
- „PID … ist nicht der Start“, eine Fehlermeldung (Traceback), „metadata
  FEHLT“ oder eines der Pflicht-Themen ohne Sender: berichten, nicht
  wiederholen; Schritt 9 trotzdem (die Standaufnahme fehlt dann im Bericht).

Dann gleich Schritt 9; dass der Stand fertig ist, erfährt Christopher mit
Nachricht B.

## Schritt 9 – Aufzeichnung, Beobachtung und freies Erproben (Nachricht B)

Aufzeichnung und Beobachtung laufen ab jetzt im Hintergrund, bis der Start
endet (die Aufzeichnung höchstens 3000 s, die Beobachtung höchstens 24-mal
300 s):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
P="$(cat "$D/raumfahrt.pid")"
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'; then
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/aufz" \
    --hoechstens 3000 --solange-pid "$P" > "$D/aufz.txt" 2>&1 < /dev/null &
  echo $! > "$D/aufz.pid"; echo "Aufzeichnung PID $(cat "$D/aufz.pid")"
else
  echo "PID $P ist nicht der Start – keine Aufzeichnung"
fi
for i in $(seq 40); do grep -q "^Nach 10 s:" "$D/aufz.txt" 2>/dev/null && break; sleep 2; done
grep -v "^\[" "$D/aufz.txt" | sed "s|$HOME|~|g"
export D P
nohup bash -c 'for i in $(seq 1 24); do [ -d "/proc/$P" ] || break; python3 tools/kartierung/raumauftrag.py --beobachten 300 > "$D/beob$i.txt" 2>&1 < /dev/null; done' > "$D/beob_schleife.txt" 2>&1 < /dev/null &
echo $! > "$D/beob.pid"; sleep 10
grep -v "Fahrbefehle je s" "$D/beob1.txt"; grep "Fahrbefehle je s" "$D/beob1.txt" | tail -n 1
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
A0=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" 2>/dev/null | head -n 1)
{ [ -n "$A0" ] && printf 'Vor B: %s = %+d s der Aufzeichnung\n' "$(date +%T)" $(( $(date +%s) - A0 ))
  echo "Bis B laut Protokoll: Schatten $(grep -c 'Bewegung ohne Befehl erkannt (nur Schatten' "$D/raumfahrt.log"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$D/raumfahrt.log")"; } | tee "$D/vor_b.txt"
```

Erwartet: „Aufzeichnung gestartet: … 19 Themen, höchstens 3000 s“, „Nach
10 s: …“ mit denselben Themen ohne Sender wie in der Standaufnahme;
„Beobachten (nur lesen), höchstens 300 s …“ und eine Sekundenzeile mit
„Empfänger /cmd_vel: 0; mitlesend: raumfahrt_messung_aufzeichnung“; dann
„Vor B: … = +… s der Aufzeichnung“ und „Bis B laut Protokoll: Schatten …,
Freigabe entzogen …“. Bis hier hat niemand Amadeus berührt (Start,
Nullpunkt des Kreisels, Standaufnahme): Jede Zahl über 0 in dieser Zeile ist
ein Fehlalarm, so in den Bericht (Frage 6).

- Keine Zeile „Aufzeichnung gestartet“, „PID … ist nicht der Start“, nach
  80 s keine Zeile „Nach 10 s: …“ oder ein Traceback: kein freies Erproben
  (ohne Aufzeichnung ist es sinnlos), Gründe in den Bericht, Schritt 10.
- Steht hinter „Empfänger /cmd_vel:“ eine andere Zahl als 0: **X**,
  Schritt 10.

Dann **B:** „Stand fertig, danke. Jetzt darfst du Amadeus frei versetzen –
der Antrieb bleibt aus, er fährt nicht. So wie immer: leicht anheben und auf
den Stützrädern schieben oder tragen, an Stellen deiner Wahl, auch in einen
anderen Raum. Bitte beides: gerade, ohne zu drehen, und mit Drehen. Der
Not-Halt am Roboter bleibt gelöst. Nach jedem Absetzen bitte mindestens einen
Meter zur Seite gehen, damit der Laser freie Sicht hat, und in der App
schauen, was er meldet; er sucht dann von selbst neu. Meldet die App ‚braucht
Hilfe‘: an eine freie Stelle schieben und dabei etwas drehen. ‚Hinfahren‘ ist
heute nicht nötig. Wenn es dir passt, schreib mir kurz vor dem Anheben
‚gerade‘ oder ‚drehen‘, nach dem Absetzen ‚steht‘, und ob der Punkt in der
App danach an der richtigen Stelle ist. Nötig ist das nicht, ich lese alles
mit. Die Aufzeichnung läuft höchstens 50 Minuten. Schreib ‚fertig‘, wenn du
aufhören willst.“

**Lesen während des freien Erprobens** (nur lesen; `Z` je Lesung neu:
`lesen1`, `lesen2` …; `S=30` zwischen zwei Lesungen, nach einer Nachricht
von Christopher sofort mit `S=0`; `S` nicht größer wählen, Grund unten bei
„Zeit seiner Nachrichten“):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"; Z=lesen1; S=30
sleep "$S"
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden suchen > "$D/$Z.txt" 2>&1; echo "rc=$?"
grep -E "^Wiederfinden \(|^Lageprüfung \(Stufe suchen|^Wächter \(Stufe suchen\)|^Wiederfinden laut Ausgabe des Starts \(Zeilen|^Fahrbefehle /cmd_vel|^Unbekannte Knoten|^NICHT BEREIT|^BEREIT" "$D/$Z.txt" | cut -c1-500
Q=$(cat "$D/aufz.pid"); [ -d "/proc/$Q" ] && echo "Aufzeichnung läuft (PID $Q)" || echo "AUFZEICHNUNG LÄUFT NICHT"
echo "Traceback $(grep -c Traceback "$D/aufz.txt")"
B=$(ls "$D"/beob[0-9]*.txt 2>/dev/null | sort -V | tail -n 1); echo "${B##*/}"
grep -v "Fahrbefehle je s" "$B" | tail -n 4; grep "Fahrbefehle je s" "$B" | tail -n 1
L="$D/raumfahrt.log"
echo "Schatten $(grep -c 'Bewegung ohne Befehl erkannt (nur Schatten' "$L"), Freigabe entzogen $(grep -c 'Wiederfinden: Freigabe entzogen' "$L"), Suchaufträge $(grep -c 'Wiederfinden: Suchauftrag' "$L"), wiedergefunden $(grep -c 'Wiederfinden: Standort wiedergefunden' "$L"), braucht Hilfe $(grep -c 'Wiederfinden: braucht Hilfe' "$L")"
echo "Last: $(cut -d' ' -f1-3 /proc/loadavg)"
A0=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" 2>/dev/null | head -n 1)
[ -n "$A0" ] && printf 'Ende der Lesung %s: %s = %+d s der Aufzeichnung\n' "$Z" "$(date +%T)" $(( $(date +%s) - A0 ))
```

Was die Zeilen zeigen: „Wächter (Stufe suchen): Phase …“ mit dem Grund, dem
Fall, „gescheiterte Suchaufträge … von …“ und „Bewegung ohne Befehl (entzieht
nie die Freigabe, beginnt einen neuen Fall): … erkannt“ (der Schatten);
„Lageprüfung (Stufe suchen, …): zuletzt …“ mit Grund und Rechenzeit (bei
verdeckter Sicht „Sicht verdeckt: nur … Treffer gegen … verdeckte Strahlen“);
die Zählerzeile aus dem Protokoll des Starts; zuletzt „Ende der Lesung …: …
= +… s der Aufzeichnung“. Die Lesungen sind Stichproben; die Zahlen für den
Bericht kommen aus Schritt 11.

**Zeit seiner Nachrichten:** Eine Nachricht, die während eines Blocks
eintrifft, sieht der Agent erst nach dem Block. Wann Christopher sie schrieb,
ist darum nur als Fenster bekannt: von der vorigen Zeile „Ende der Lesung …“
(vor `lesen1`: „Vor B: …“) bis zur Zeile „Ende der Lesung …“ des Blocks, nach
dem der Agent sie sieht. Beide Grenzen stehen schon in Sekunden der
Aufzeichnung da, derselben Zeitbasis wie in Schritt 11. So in den Bericht:
Wortlaut, „geschrieben zwischen +… s und +… s der Aufzeichnung“. Mit `S=30`
ist ein Fenster etwa eine Minute breit; das Fenster ist die Genauigkeit
jeder Zeit, die aus seinen Nachrichten kommt.

Regeln in diesem Schritt:
- **„NICHT BEREIT“** mit einem Grund zum Wiederfinden, zur Lageprüfung oder
  zur HWT-Prüfung ist erwartet: weiter lesen, kein Neustart, nichts sagen.
- **„AUFZEICHNUNG LÄUFT NICHT“ oder „Traceback“ größer als 0** (etwa nach
  50 Minuten): an Christopher **M:** „Die Aufzeichnung ist zu Ende. Ich
  beende jetzt den Start; Amadeus bitte nicht mehr versetzen.“, dann
  Schritt 10.
- **„Fahrbefehle /cmd_vel: …; Empfänger“ nicht „keiner“, `base_hardware` im
  Netz oder „Empfänger /cmd_vel:“ ungleich 0:** **X:** „Bitte sofort den
  Not-Halt am Roboter drücken.“, sofort Schritt 10.
- **Christopher schreibt „fertig“ oder „Stopp“:** gleich Schritt 10.
- Sonst keine Nachricht an Christopher. Seine Nachrichten wörtlich mit dem
  Fenster festhalten („Zeit seiner Nachrichten“).

## Schritt 10 – Ende des Starts (Nachricht E)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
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
grep -E "\[ERROR\]" "$D/raumfahrt.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g; s/\[[0-9]+\]//g" | cut -c1-160 | sort | uniq -c | head -n 12
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem
SIGINT; bleibt etwas übrig: berichten. Nach „Nichts läuft.“ gleich (außer in
den Fällen „ohne Nachricht E“ aus Schritt 7 und nach X):

**E:** „Fertig, danke. Amadeus kann stehen bleiben; den Not-Halt am Roboter
kannst du wieder drücken.“

Aufzeichnung und Beobachtung enden von selbst (die Aufzeichnung etwa 1 s nach
dem Ende des Starts, die laufende Beobachtung nach höchstens 300 s); kein
Signal an sie:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
for f in aufz stand; do Q=$(cat "$D/$f.pid" 2>/dev/null)
  if [ -z "$Q" ]; then echo "$f: keine Aufzeichnung gestartet"; else
    for i in $(seq 60); do [ -d "/proc/$Q" ] || break; sleep 2; done
    [ -d "/proc/$Q" ] && echo "$f: AUFZEICHNUNG LÄUFT NOCH" || echo "$f: beendet (PID $Q)"; fi
  grep -v "^\[" "$D/$f.txt" 2>/dev/null | sed "s|$HOME|~|g" | tail -n 1; done
Q=$(cat "$D/beob.pid" 2>/dev/null)
if [ -z "$Q" ]; then echo "keine Schleife gestartet"; else
  for i in $(seq 170); do [ -d "/proc/$Q" ] || break; sleep 2; done
  [ -d "/proc/$Q" ] && echo "SCHLEIFE LÄUFT NOCH" || echo "Schleife beendet"; fi
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"
```

Erwartet: je Aufzeichnung „beendet“ und als letzte Zeile „Aufzeichnung
beendet: …; metadata da, …“; „Schleife beendet“; „Nichts läuft.“ Bei „LÄUFT
NOCH“: kein Signal, berichten, die betroffene Aufzeichnung **nicht**
auswerten.

## Schritt 11 – Auswertung der neuen Aufzeichnungen

Nacheinander, erst die Standaufnahme, dann die Aufzeichnung des freien
Erprobens; je im Hintergrund, je höchstens vier Abfragen, kein zweiter
Start.

**Läuft eine Auswertung nach vier Abfragen noch** (die Aufzeichnung des
freien Erprobens kann so groß werden wie die von K-6j): kein Signal, keine
zweite Auswertung, keine weitere Auswertung starten. An Christopher **W** wie
in Schritt 3, darin „Die Auswertung der Aufzeichnung von heute“ statt „Die
Nachrechnung an K-6j“. Bei „weiter warten“ den Abfrageblock noch höchstens
viermal. Läuft sie dann noch oder sagt er „aufhören“: Sie läuft im
Hintergrund weiter (kein Signal); eine noch nicht begonnene Auswertung wird
nicht mehr gestartet. Den Block „Zeiten der Wächterzeilen“ unten trotzdem
ausführen (er liest nur das Protokoll des Starts und die Dateien
`*-aufzeichnung.json`, keine Auswertung). Im Bericht vermerken, welche
Auswertung noch läuft und dass ihre Ausgabe (`messung_stand_roh.txt` oder
`messung_roh.txt`) erst später fertig wird; was nur aus ihr käme (Auswertung
5 und 7 dieser Aufzeichnung, die Bewegungen für Frage 6), als „nicht
ausgewertet“ führen. Dann Bericht und Ende.

Die Standaufnahme:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/stand" --json "$D/messung_stand.json" \
  > "$D/messung_stand_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung_stand.pid"; echo "Auswertung PID $(cat "$D/messung_stand.pid")"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
Q=$(cat "$D/messung_stand.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_stand_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung_stand.txt" | \
    sed -n '1p; /^Fahrten erkannt aus/p; /^Keine Fahrt erkannt/p; /^Lageprüfung und Bewegung ohne Befehl/,/^$/p; /^Kreisel, Räder und eigene Laserpunkte/,/^$/p'; fi
```

Erwartet: Die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung
7“; der Abschnitt „Lageprüfung und Bewegung ohne Befehl, ganze Aufzeichnung
(Auswertung 5, Paket Wiederfinden):“ mit „Lageprüfung des Lokalisierers
aufgezeichnet: … Proben: …“ (mit „Rechenzeit am Roboter Median … ms,
höchstens … ms“) und der Zeile „Bewegung ohne Befehl (Regel des Pakets, aus
/odom und /cmd_vel_nav): …“ (im Stand ohne Berührung ist jede Bewegung dort
ein Fehlalarm des Schattens); der Abschnitt „Kreisel, Räder und eigene
Laserpunkte (Auswertung 7, P-G3 und P-G7):“ mit „(a) Stand 1: …“, „(a)
VORSCHLAG (nicht übernommen, …“ und „(d) Laserpunkte im eigenen Umriss je
Scan im Stand (…“. Steht bei (a) „kein Stand von mindestens 40 s ohne
Fahrbefehl in der Aufzeichnung“ oder bei einem Teil „Thema fehlt in der
Aufzeichnung“: so in den Bericht, nicht wiederholen. Erwartet ist auch
„Keine Fahrt erkannt.“; steht dort eine Fahrt („Fahrten erkannt aus:
Bewegung (ohne Baumlog)“ und „Fahrt 1: …“), hat sich Amadeus laut Odometrie
gedreht: so in den Bericht.

Dann das freie Erproben:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung.json" \
  > "$D/messung_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung.pid"; echo "Auswertung PID $(cat "$D/messung.pid")"
du -sh "$D/aufz" "$D/stand" | sed "s|$HOME|~|g"
```

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
Q=$(cat "$D/messung.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung.txt" | \
    sed -n '1p; /^Fahrten erkannt aus/p; /^Wandtrefferquote, ganze Aufzeichnung/p; /^Wächter (localization_guard) im Log/,/^$/p; /^Lageprüfung und Bewegung ohne Befehl/,/^$/p; /^Kreisel, Räder und eigene Laserpunkte/,/^$/p'; fi
```

Erwartet: die erste Zeile wie oben; „Fahrten erkannt aus: Bewegung (ohne
Baumlog)“: Ohne Raumauftrag schreibt Nav2 kein Baumlog, und die Auswertung
bildet „Fahrten“ aus der Bewegung laut Odometrie. Im freien Erproben sind
das die Stücke, in denen Christopher Amadeus **mit Drehen** bewegte (gerades
Tragen sieht die Odometrie nicht); „Zwischen den Fahrten“ sind dann die
Zeiten dazwischen, je mit der Vollscan-Suche am Ende. Dazu „Wächter
(localization_guard) im Log: N Zeile(n)“ mit je einer Zeile „nach … s (…):
Lokalisierung …“; der Abschnitt zu Auswertung 5 (die Lageprüfung des
Lokalisierers aufgezeichnet und nachgerechnet, mit Rechenzeit, und je
Bewegung ohne Befehl „…, ab … s der Aufzeichnung, … s: Drehung …°, Weg … m;
nachgerechnet: erste widerlegte Probe …“); der Abschnitt zu Auswertung 7
(dort ist (a) wegen des Versetzens nicht belastbar, und (b) kann Drehen von
Hand enthalten). Steht „Fahrten erkannt aus: Baumlog“, hat Christopher doch
„Hinfahren“ getippt: so in den Bericht.

**Zeiten der Wächterzeilen** (nur aus dem Protokoll des Starts; die Uhrzeit
als Sekunden seit dem Beginn der Aufzeichnung, dieselbe Zeitbasis wie „ab … s
der Aufzeichnung“ oben; Zahlen hinter dem Text werden abgeschnitten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6l.env; D="$SH_PR/k6l"
B=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/aufz-aufzeichnung.json" | head -n 1); echo "Beginn der Aufzeichnung: $(date -d "@$B" +%T)"
grep -E '\] \[localization_guard\]: (Wiederfinden: |Bewegung ohne Befehl erkannt|Lokalisierung (FREIGEGEBEN|GESPERRT)|Lokale Kostenkarte|AMCL hat den eindeutigen|Kartenfeste Vollscan)' "$D/raumfahrt.log" \
  | sed -E 's/^.*\] \[([0-9]{10})\.[0-9]+\] \[localization_guard\]: ([^0-9(;:]*(: [A-Za-z_ ]*[A-Za-z_])?).*$/\1 \2/' \
  | awk -v b="$B" '$1 ~ /^[0-9]+$/ { t = $1; $1 = ""; printf "%+d s der Aufzeichnung:%s\n", t - b, $0 }' | tee "$D/waechter_zeiten.txt"
for t in 'Bewegung ohne Befehl erkannt (nur Schatten' 'Wiederfinden: Freigabe entzogen' 'Wiederfinden: Suchauftrag' \
    'Wiederfinden: Standort wiedergefunden' 'Wiederfinden: braucht Hilfe' 'Lokale Kostenkarte geleert' 'Lokale Kostenkarte nicht geleert'; do
  echo "$(grep -cF "$t" "$D/raumfahrt.log") $t"; done | tee "$D/waechter_zaehler.txt"
S0=$(sed -n 's/^ *"beginn": \([0-9]*\).*/\1/p' "$D/stand-aufzeichnung.json" 2>/dev/null | head -n 1)
S1=$(sed -n 's/^ *"ende": \([0-9]*\).*/\1/p' "$D/stand-aufzeichnung.json" 2>/dev/null | head -n 1)
if [ -n "$B" ] && [ -n "$S0" ] && [ -n "$S1" ]; then
  awk -v a=$((S0 - B)) -v e=$((S1 - B)) '$1 + 0 >= a && $1 + 0 <= e { if (/Bewegung ohne Befehl erkannt/) s++; if (/Wiederfinden: Freigabe entzogen/) f++ }
    END { printf "Standaufnahme von %+d s bis %+d s der Aufzeichnung: Schatten %d, Freigabe entzogen %d\n", a, e, s, f }' "$D/waechter_zeiten.txt"
else echo "Standaufnahme: Zeiten fehlen"; fi | tee "$D/waechter_stand.txt"
cat "$D/vor_b.txt"
```

Erwartet: Zeilen wie „+86 s der Aufzeichnung: Wiederfinden: Suchauftrag“
(negative Werte liegen vor der Aufzeichnung, im Start und in der
Standaufnahme), sieben Zählzeilen, „Standaufnahme von -… s bis -… s der
Aufzeichnung: Schatten …, Freigabe entzogen …“ (die Zeilen des Wächters in
diesem Fenster; „Standaufnahme: Zeiten fehlen“, wenn sie nicht lief oder
nicht endete) und die beiden Zeilen aus `vor_b.txt` (Schritt 9).
Daraus für Frage 6, nur durch Zählen und Vergleichen der Zeiten. Ein
**Versetzen mit Nachricht** reicht von der unteren Grenze des Fensters von
Christophers „gerade“ oder „drehen“ bis zur oberen Grenze des Fensters
seines folgenden „steht“ (Schritt 9, „Zeit seiner Nachrichten“); kam
„gerade“ und „steht“ nach derselben Lesung, ist es dieses eine Fenster.
- **Suchaufträge** gesamt (Zählzeile). **Sicher während eines Tragens**
  begonnen sind die, deren Zeit in einer Bewegung ohne Befehl aus Auswertung
  5 liegt (von „ab … s“ bis „ab … s“ plus Dauer; das sieht nur Drehen).
  **Möglicherweise während eines Tragens** begonnen sind die übrigen, deren
  Zeit in einem Versetzen mit Nachricht liegt (Genauigkeit so grob wie das
  Fenster, im Bericht nennen). Ohne Nachrichten gibt es nur die sicheren.
- **Schatten:** Zählzeile gesamt; „Bis B laut Protokoll: Schatten …“ (bis
  dahin berührte niemand Amadeus, jede Auslösung dort ist ein Fehlalarm),
  davon in der Standaufnahme laut `waechter_stand.txt`; daneben die
  nachgerechnete Zeile „Bewegung ohne Befehl (Regel des Pakets, aus /odom und
  /cmd_vel_nav): …“ aus `messung_stand.txt`; dazu je Bewegung in Auswertung 5
  der Aufzeichnung des freien Erprobens.
- **Gerades Schieben bemerkt** (zuerst ohne Christophers Nachrichten): Jede
  Zeile „Wiederfinden: Freigabe entzogen“ in `waechter_zeiten.txt`, an der
  keine Bewegung ohne Befehl aus Auswertung 5 näher als 10 s liegt (davor oder
  danach; 10 s ist nur eine Lesegrenze dieses Auftrags, kein Wert der
  Software; im Zweifel zählt die Zeile zur Drehung), zählt als „ohne Drehung
  bemerkt“. Davon: bis „Vor B“ ein **Fehlalarm** (niemand berührte Amadeus);
  in einem Versetzen mit „gerade“ ein **gerades Schieben bemerkt**, dazu
  „spätestens … s nach dem Anheben“ = Zeit der Zeile minus untere Grenze des
  Fensters von „gerade“ (nur eine obere Schranke: er schrieb „gerade“ vor dem
  Anheben); sonst **„gerades Schieben oder Fehlalarm“** (ohne Nachricht nicht
  zu trennen). **Nicht bemerkt:** ein Versetzen mit „gerade“ ohne Zeile
  „Wiederfinden: Freigabe entzogen“ darin, vor dem in `waechter_zeiten.txt`
  von den Zeilen „Lokalisierung FREIGEGEBEN“ und „Lokalisierung GESPERRT“
  zuletzt „Lokalisierung FREIGEGEBEN“ stand; dazu, wenn Christopher es
  schrieb, ob der Punkt in der App danach stimmte. Stand dort zuletzt
  „Lokalisierung GESPERRT“, gab es nichts zu entziehen: „nicht prüfbar
  (vorher keine Freigabe)“.
- **Rechenzeit der Lageprüfung:** „Rechenzeit am Roboter Median … ms,
  höchstens … ms“ (Auswertung 5, beide Aufzeichnungen).
- **Verdeckte Sicht:** Einen Anteil je Strahl gibt kein Werkzeug dieses
  Stands aus. In den Bericht: die Urteile der aufgezeichneten Lageprüfung
  („gestützt“ und „nicht prüfbar“ gegen alle Proben, Auswertung 5) und die
  Gründe „Sicht verdeckt: …“ aus den Lesungen.
- **Wiederfinden nach jedem Absetzen:** je Versetzen die Zeit von „Freigabe
  entzogen“ bis „Standort wiedergefunden“ (oder „braucht Hilfe“) und, wenn
  Christopher es schrieb, ob der Punkt in der App danach stimmte.

## Bericht

Datei `~/handkartierung_bericht_k6l.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`, nur Zahlen und Texte der
Werkzeuge:

1. Stand (HEAD), Schritte 0 und 1 (Ausgaben), `messung_k6l_tests.txt`,
   `STAMP`, Build (`rc`, Dauer, letzte Zeilen, die Prüfzeilen des Install),
   `tests_pakete.txt`, `tests_aufzeichner.txt`, freier Platz.
2. **`messung_k6l.txt` von K-6j und von K-6i ganz**, mit den Vorbehalten aus
   Schritt 3; Antwort auf W, falls gestellt.
3. `vor_start.txt`, die letzten Zeilen von `start.txt`, Fehlerzeilen,
   **`zustand1*.txt` ganz**; bei Neustarts je Start die Dateien aus
   `start1`, `start2` und der Grund.
4. Standaufnahme: `stand.txt` (ohne Zeilen, die mit `[` beginnen),
   **`messung_stand.txt` ganz**, `waechter_stand.txt` und `vor_b.txt`.
5. Freies Erproben: `aufz.txt` (ohne Zeilen, die mit `[` beginnen), alle
   Nachrichten von Christopher wörtlich mit ihrem Fenster („geschrieben
   zwischen +… s und +… s der Aufzeichnung“), aus jeder Lesung
   (`lesen*.txt`) die Zeilen des Lese-Blocks samt „Ende der Lesung …“, je
   Beobachtung die Zeilen ohne die Sekundenzeilen (Wiederfinden, Mission,
   „Ohne Mission …“), die Zeilen „Last: …“, **`messung.txt` ganz**,
   `waechter_zeiten.txt`, `waechter_zaehler.txt` und die Größe der
   Aufzeichnungen; läuft eine Auswertung noch (Schritt 11), das statt ihrer
   Ausgabe.
6. Schritt 10: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, ERROR nach Art
   gezählt, Traceback, Ende von Aufzeichnungen und Schleife.
7. Antworten auf die Fragen 1 bis 6, **jeweils nur mit den Zahlen der
   Werkzeuge** (keine eigene Deutung der Ursache); alles, was nicht lief oder
   abwich, und welche Nachrichten F, V, N, W, M, X gesendet wurden und warum.

Die Aufzeichnungen (`$SH_PR/k6l/stand/`, `$SH_PR/k6l/aufz/`) bleiben am
Jetson liegen (für spätere Auswertungen); nicht löschen, nicht kopieren.

## Ende

Kein Commit, kein Push. An Christopher zuletzt nur: „K-6l fertig, Bericht
unter ~/handkartierung_bericht_k6l.md.“

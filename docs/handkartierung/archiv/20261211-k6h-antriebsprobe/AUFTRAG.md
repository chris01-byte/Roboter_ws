# Aktueller Auftrag der Handkartierung: K-6h – Antriebsprobe Richtungswechsel, aufgebockt (mit Antrieb, Räder frei) – ausgeführt am 11.12.2026, archiviert

**Festgehalten am 11.12.2026.** Christopher antwortete auf die Frage „Kannst
du Amadeus so aufbocken, dass beide Räder frei in der Luft drehen, oder
machen wir die Probe am Boden?“ wörtlich „aufgebockt“. Der Auftrag wird
aktiv, sobald der Projektinhaber ihn übergibt. **Freigegeben ist die Probe
erst mit Christophers ausdrücklicher Antwort „Probe freigegeben“ auf
Nachricht A** (wörtlich mit Datum und Uhrzeit in den Bericht); ohne sie
startet nichts mit Antrieb. Er läuft auf dem **Jetson**, **mit Antrieb**,
**ohne Build** (es gilt das Release `k6e-20261210_2326` aus K-6e; neu ist nur
ein Werkzeug unter `tools/kartierung/`). **Amadeus fährt nicht:** Er steht
aufgebockt, nur die Räder drehen in der Luft.

**Warum es ihn gibt:** In der Messfahrt K-6f drehte Amadeus auf der Stelle
nur links herum, auch wenn Nav2 rechts herum wollte (Neuauswertung K-6g,
[Archiv](archiv/20261211-k6g-neu-ausgewertet/)). Verdacht: Der ESS23-RS
übernimmt einen Vorzeichenwechsel des Sollwerts nicht, solange der Motor
läuft. `base_hardware` sendet den Startimpuls seit dem 16.08.2026 nur aus
dem Stillstand. Dokumentiert ist seit dem 24.07.2026 nur, dass die Richtung
im Vorzeichen von Register 0x001D steckt; der Diagnosebericht von damals ist
nicht mehr auffindbar (Christopher, 11.12.2026). Gemessen hat den
Richtungswechsel im Lauf nie jemand: Die Antriebsproben AT-1/AT-2 hielten
zwischen ihren Phasen an. Dieser Auftrag **misst nur** und ändert weder
Software noch Parameter; eine Korrektur in `base_hardware` käme danach
getrennt (Motorsteuerung, eigener Test).

**Was neu ist (nur ein Werkzeug, kein Build):**
- `tools/kartierung/antriebsprobe_richtung.py` sendet auf `/cmd_vel`
  Befehle mit 20 Hz (das ist der Eingang von `base_hardware`; es läuft kein
  Kollisionsmonitor, kein Fahrtor, kein Nav2). Es liest je Rad Soll- und
  Ist-Drehzahl aus `/base_hardware/state_json`: Soll aus dem Befehl, Ist aus
  der **Encoderstellung** (sie maß auch in K-6g die wirkliche Bewegung).
  Register 0x000C läuft nur zur Kontrolle mit, weil es in AP-06 lange den
  Sollwert zeigte, während die Räder kaum liefen. Ohne
  `--freigabe K-6h --aufgebockt` sendet es nichts. Programm, etwa 80 s je
  Durchgang; dazwischen jeweils 3 s Halt:
  - H, Kontrolle mit Halt: links drehen, Halt, rechts drehen.
  - W: links drehen, dann ohne Halt in einem Schritt rechts drehen.
  - U: links drehen, dann ohne Halt in einem Schritt vorwärts.
  - F: vorwärts, dann ohne Halt in einem Schritt links drehen.
  - R und A: wie W und U, aber mit der Rampe des Glätters, also so, wie Nav2
    es sendet. Diese beiden dauern länger.

  Die Räder drehen dabei höchstens mit etwa 8 Umdrehungen je Minute.
- Vor dem ersten Befehl prüft das Werkzeug:
  - `base_hardware` läuft mit Antrieb, RS485 bereit, Radsensoren gesund,
    Anfahrzeit 100 ms;
  - beide Räder stehen (Encoder über 2 s);
  - die Basis ist nicht „gesperrt bis Neustart“;
  - der Kreisel ist frisch und ruhig;
  - auf `/cmd_vel` hört nur `base_hardware`, und niemand sendet dort
    (2 s gelauscht).

  Ist die Vorprüfung nicht frei, sendet es gar nichts. Es bricht mit
  Nullbefehlen ab, wenn der Kreisel eine Drehung von Amadeus misst (dann
  steht er nicht frei), wenn Zustand oder Kreisel veralten, die Radsensoren
  ausfallen, ein fremder Sender auftaucht, und bei SIGINT oder SIGTERM
  (Strg-C, `timeout`). Auch dann speichert es die Proben.
  `--nur-vorpruefung` macht nur die Prüfungen und sendet nichts.
- Das Urteil ist vorab festgelegt (Kopf des Werkzeugs):
  - `richtungswechsel_im_lauf` (aus W, U, F): `bestaetigt` (Form
    `alte_richtung`: das Rad läuft in der alten Richtung weiter; Form
    `steht`: das Rad bleibt stehen), `widerlegt`, `teilweise`,
    `kontrolle_fehlgeschlagen`, `widerspruechlich`, `gestoert` oder
    `nicht_auswertbar`;
  - dazu `WIE NAV2` aus R und A, und je Rad, nach wie vielen Sekunden es
    wieder in die befohlene Richtung läuft;
  - eine Phase zählt nicht, wenn die Basis nach dem Wechsel anhielt, das
    Werkzeug länger als 0,2 s nicht sendete oder sie abgebrochen wurde; ein
    Rad zählt nur, wenn es vor dem Wechsel folgte.
- In der Cloud gegen das Antriebsmodell der Simulation und über ROS gegen
  eine nachgebildete Basis geprüft: Die drei Formen (Richtung folgt / alte
  Richtung / bleibt stehen) werden richtig erkannt, auch wenn 0x000C den
  Sollwert statt der Bewegung zeigt. Steht Amadeus am Boden, bricht das
  Werkzeug in Phase H nach etwa 1 s ab. Mit 2000 ms Anfahrzeit sendet es
  nichts. Ein SIGINT mitten in einer Phase endet mit Nullbefehlen und
  gespeicherten Proben.

**Wie Amadeus anhält:** Der **Funk-Not-Halt** und der **Not-Halt am
Roboter** nehmen dem Antrieb den Strom; dann bricht das Werkzeug von selbst
ab. SIGINT (Strg-C, `timeout`) oder das Ende des Werkzeugs senden
Nullbefehle. Kommt 0,25 s lang kein Befehl, hält `base_hardware` von selbst
an. Der NOT-AUS der App wirkt hier nicht: Es läuft kein App-Betrieb.
**Während eines Durchgangs (etwa 80 s) kann der Agent nicht eingreifen**;
dann hält nur Christopher mit dem Funk-Not-Halt.

**Fragen dieses Auftrags** (beantwortet das Werkzeug, nicht der Agent durch
Deuten):
1. Läuft ein Rad, das im Lauf das Vorzeichen wechseln soll, in die neue
   Richtung, in der alten weiter oder bleibt es stehen (W, U, F)?
2. Wie verhält es sich, wenn der Wechsel so kommt wie unter Nav2 (R, A), und
   nach wie vielen Sekunden läuft es in der befohlenen Richtung?
3. Ist das Ergebnis in zwei Durchgängen gleich?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitt 2.18), MASTERPLAN §9.1 (dieser Realtest ändert kein Verhalten, er misst) und §11 mit Nachtrag 07.12.2026 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; unter `src/` gleich `f303a4b` (Stand von K-6e); Release `~/.local/share/amadeus/releases/k6e-20261210_2326` mit `~/roboter_worktrees/k6e.env` (unverändert) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6h.md` mit der ganzen Ausgabe beider Durchgänge |
| Nicht-Ziele | keine Fahrt am Boden, keine Raumfahrt, kein Nav2, kein App-Betrieb; kein Build, keine Änderung an Code, Parametern, `k6e.env` oder Releases außer dem neuen Prüfordner `$SH_PR/k6h`; kein `ros2 topic pub`, kein `ros2 param set`, kein `ros2 bag`; keine Korrektur in `base_hardware` (kommt getrennt nach dem Ergebnis) |
| Rückfall | Neu am Jetson nur `$SH_PR/k6h/` und der Bericht; löschen genügt. Halt jederzeit: Funk-Not-Halt, Not-Halt am Roboter |
| Bereich und Freigabe | **Nur aufgebockt:** beide Antriebsräder frei in der Luft, Amadeus fest auf dem Bock; höchstens zwei Durchgänge des Programms. LAB-1 deckt das nicht (direkte Befehle an die Basis ohne Kollisionsmonitor); freigegeben wird es durch Christophers Antwort „Probe freigegeben“ auf Nachricht A. Bedingungen: niemand berührt die Räder, nichts liegt an ihnen (Kabel, Kleidung, Finger); Funk-Not-Halt in Christophers Hand (sonst der Not-Halt am Roboter in Reichweite); nur dieser eine Agent am Jetson |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 topic pub` (jeder Befehl auf
  `/cmd_vel` führe den Antrieb), kein `ros2 param set`, kein
  `ros2 action send_goal`, kein `ros2 bag`, keine Raumfahrt, kein
  App-Betrieb, kein `systemctl start/stop`, kein `colcon`.
- **Alle Blöcke ab Schritt 2** mit einem Zeitlimit von 600000 ms ausführen.
- **Jeder Befehlsblock läuft in einer neuen Shell** und beginnt darum mit
  `cd`, `source ~/roboter_worktrees/k6e.env` und `D="$SH_PR/k6h"` – so wie
  unten abgedruckt, nichts weglassen.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push.
- Signale nur als **genau ein** SIGINT an den geprüften Start (Schritt 7);
  kein `pkill -f`, kein `killall`, kein `kill -9`, nie an die
  Prozessgruppe.
- **Am Roboter läuft nur dieser eine Agent.** Taucht ein anderer Start, ein
  anderer Agent oder eine fremde Datei im eigenen Prüfordner auf: nichts
  beenden, nichts starten, Christopher fragen, die Antwort in den Bericht.
- **Nachrichten an Christopher** nur diese, im Wortlaut: A, B1, B2, D, E,
  F, N (unten) und die Abbruch-Nachricht X, und Rückfragen in den Fällen
  dieser Regeln. **Nach A, B1, B2 und D auf seine Antwort warten**; nach E,
  F, N und X nicht. Seine Antworten wörtlich in den Bericht.
- **Abbruch-Nachricht X** (danach sofort, ohne auf Antwort zu warten,
  Schritt 7): „Bitte sofort den Funk-Not-Halt oder den Not-Halt am Roboter
  drücken.“ – wenn eine Ausgabe des Werkzeugs (auch „vor dem Start“ oder
  eine Nachprüfung) eines dieser Wörter enthält: „Kreisel“, „dreht schon“,
  „fremder Sender“, „fremde Sender“, „fremde Empfänger“, „sendet schon
  jemand“; oder wenn Christopher meldet, dass Amadeus wackelt, rutscht, ein
  Rad den Boden berührt oder etwas an ein Rad kommt.
- **Schreibt Christopher „Stopp“** (er hat einen Halt gedrückt): keine
  Nachricht, kein weiterer Durchgang, sofort Schritt 7.
- Ein Durchgang, der mit „ABBRUCH“ endet, wird **nicht wiederholt**; dann
  gibt es auch keinen zweiten Durchgang.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
ls -d ~/.local/share/amadeus/releases/k6e-20261210_2326 ~/roboter_worktrees/k6e.env
source ~/roboter_worktrees/k6e.env; ls -d "$SH_PR/k6h" 2>/dev/null && echo "K6H GIBT ES SCHON"
```

Meldet eine der beiden Prüfungen etwas (Rückgabe nicht 0): nichts beenden,
berichten, Ende. Fehlt das Release
oder `k6e.env`, oder gibt es `$SH_PR/k6h` schon: berichten, Christopher
fragen, ohne seine Antwort nichts starten.

## Schritt 1 – Stand holen

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "src seit K-6e: $(git diff --stat f303a4b HEAD -- src/ | wc -l) Zeilen"
git diff --stat f303a4b HEAD -- tools/kartierung/ | tail -n 9
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags mit „(mit Antrieb, Räder frei)“, „src seit K-6e: 0 Zeilen“ und unter
`tools/kartierung/` genau `README.md`, `antriebsprobe_richtung.py`,
`test_antriebsprobe_richtung.py`, `raumfahrt_messung.py`,
`test_raumfahrt_messung.py`, `raumfahrt_pruefen.py`,
`test_raumfahrt_pruefen.py`. Sonst: nichts starten, berichten, Ende.

## Schritt 2 – Tests unter Humble

```bash
source ~/roboter_worktrees/k6e.env && cd ~/roboter_worktrees/selbstheilung-v2 && mkdir -p "$SH_PR/k6h" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=228 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_antriebsprobe_richtung.py 2>&1 | tail -5 | tee "$SH_PR/k6h/tests.txt"
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=228 ROS_LOCALHOST_ONLY=1 ANTRIEBSPROBE_ROS_TEST=1 ANTRIEBSPROBE_TEST_DOMAENE=228 \
  python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_antriebsprobe_richtung.py -k ros_ \
  2>&1 | tail -5 | tee "$SH_PR/k6h/tests_ros.txt"
```

Erwartet: keine Fehlschläge. Der erste Aufruf: in der Cloud 31 bestanden und
6 übersprungen (die ROS-Tests); fehlt am Jetson `scipy`, werden zusätzlich
die sieben Tests mit dem Antriebsmodell übersprungen (24 bestanden, 13
übersprungen) – das ist in Ordnung. Der zweite Aufruf: 6 bestanden. Er
startet das Werkzeug gegen eine nachgebildete Basis in einer eigenen Domäne
(228, nur lokal, kein Gerät) und dauert etwa 3 Minuten.
Schlägt etwas fehl: Ausgabe ganz in den Bericht, nichts starten, Ende.

## Schritt 3 – Vorbereitung und Freigabe (Nachricht A)

**A:** „Heute fährt Amadeus nicht. Ich möchte mit einer kurzen
**Antriebsprobe** messen, ob ein Rad die Richtung wechselt, wenn es das
mitten im Lauf soll – das ist der Verdacht hinter dem Drehen auf der
Stelle. Dafür muss Amadeus **aufgebockt** sein, so wie du es gewählt hast.
Bitte:
1. Amadeus so aufbocken, dass **beide Antriebsräder frei in der Luft**
   hängen (mindestens etwa 1 cm über dem Boden). Abstützen unter dem
   Fahrgestell, nicht unter den Rädern. Er muss fest stehen und darf weder
   kippen noch rutschen, auch wenn die Räder ruckartig die Richtung
   wechseln.
2. Nichts darf die Räder berühren: Kabel, Kleidung, Finger weg.
3. Den Not-Halt am Roboter **lösen** (die Radsensoren antworten nur dann).
   Den **Funk-Not-Halt** in die Hand nehmen; hast du ihn nicht, so stehen,
   dass du den Not-Halt am Roboter erreichst, aber nicht an die Räder
   kommst.
4. Amadeus ab jetzt nicht mehr berühren. Ich starte zuerst nur die Basis
   (etwa 1 Minute, die Räder drehen dabei nicht) und frage dich dann vor
   jedem Durchgang.
5. Je Durchgang drehen die Räder etwa 80 Sekunden: langsam (höchstens etwa
   8 Umdrehungen je Minute), in beide Richtungen, manchmal mit einem Ruck
   beim Wechsel. Geplant sind zwei Durchgänge.
6. Bitte nur diesen einen Agenten am Jetson laufen lassen.

**Bei jedem Problem an den Rädern – Amadeus wackelt oder rutscht, ein Rad
berührt den Boden, ein Kabel oder Stoff kommt an ein Rad, ein komisches
Geräusch: sofort Funk-Not-Halt bzw. Not-Halt am Roboter, erst dann mir
‚Stopp‘ schreiben.** Während eines Durchgangs (etwa 80 Sekunden) lese ich
deine Nachrichten erst danach. Der NOT-AUS der App wirkt heute nicht (kein
App-Betrieb).
Wenn du die Probe so freigibst, schreib bitte **‚Probe freigegeben‘** und
**‚bereit‘**, sobald Amadeus aufgebockt ist und du an deinem Platz stehst.“

Ohne die ausdrückliche Antwort „Probe freigegeben“ (oder eindeutig
gleichbedeutend, etwa „freigegeben“): nichts mit Antrieb starten, einmal
nachfragen; bleibt sie aus: berichten, Ende (es läuft nichts). Schritt 4
erst, wenn Christopher „Probe freigegeben“ **und** „bereit“ geschrieben hat.

## Schritt 4 – Basis mit Antrieb starten

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6h"
if python3 tools/kartierung/roboterknoten.py --still && python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft > /dev/null; then
  nohup env --default-signal=INT ros2 launch robot_bringup raumfahrt_basis.launch.py \
    antrieb:=true stillstand_bestaetigt:=true hwt601_accel_ms:=100 > "$D/basis.log" 2>&1 < /dev/null &
  echo $! > "$D/basis.pid"; echo "PID $(cat "$D/basis.pid")"; sleep 50
  grep -E "Anfahrverhalten bestaetigt|Raumfahrt-Basis MIT Antrieb" "$D/basis.log" | sed -E "s|$HOME|~|g" | cut -c1-200
  grep -E "\[ERROR\]|Traceback" "$D/basis.log" | sed -E "s|$HOME|~|g; s/-?[0-9]+\.[0-9]+/#/g" | cut -c1-200 | head -n 10
  python3 tools/kartierung/antriebsprobe_richtung.py --nur-vorpruefung 2>&1 | tee "$D/vorpruefung1.txt"; echo "rc=${PIPESTATUS[0]}"
else
  echo "LÄUFT SCHON – nichts gestartet"
fi
```

Erwartet: kein „LÄUFT SCHON“ (sonst: nichts starten, nichts beenden,
berichten, Ende). Im Protokoll steht „Raumfahrt-Basis MIT Antrieb …“ und
„Anfahrverhalten bestaetigt: Beschleunigen 100 ms, Bremsen 400 ms, …“, und es
gibt keine Fehlerzeile. `vorpruefung1.txt` zeigt „Vorprüfung: frei“, dazu
`'accel_ms': 100`, auf `/cmd_vel` als Empfänger nur `antriebsprobe_richtung`
und `base_hardware` und als Sender nur `antriebsprobe_richtung`, „Räder im
Stand“ mit `encoder_rpm` nahe 0; Rückgabe 0.

- **Nicht frei, und alle Gründe sind „Kreisel fehlt …“ oder „Zustand …
  fehlt …“:** alle 20 s wiederholen (dieselbe Zeile mit
  `vorpruefung1b.txt`, `vorpruefung1c.txt` …), höchstens 2 Minuten.
- **Nicht frei mit „Basis gesperrt bis Neustart“, „RS485 nicht bereit“,
  „Radsensoren nicht gesund“, „… fehlt“ oder „Stillstand nicht messbar“**
  (und sonst nur Gründe aus dem Punkt davor): Das heilt nicht durch Warten.
  Einmal fragen: „Ist der Not-Halt am Roboter gelöst?“ (auf Antwort warten).
  Dann Schritt 7 ohne Nachricht E, dann **N:** „Ich starte die Basis neu,
  Amadeus bitte nicht berühren.“, die Dateien beiseitelegen
  (`mkdir "$D/start1" && mv "$D"/basis.log "$D"/basis.pid "$D"/vorpruefung1*.txt "$D"/ende.txt "$D/start1/"`)
  und Schritt 4 **einmal** wiederholen. Danach nicht frei: wie der nächste
  Punkt.
- **Ein Grund mit „Kreisel meldet Drehung“, „dreht schon“, „fremde“ oder
  „sendet schon jemand“:** **X**, Schritt 7.
- **Jeder andere Grund, oder nach 2 Minuten bzw. nach dem Neustart nicht
  frei:** Gründe in den Bericht, Schritt 7, dann **F:** „Die Probe findet
  heute nicht statt: Die Prüfung vor dem Start war nicht frei (Gründe im
  Bericht). Bitte den Not-Halt am Roboter drücken.“, Ende.

## Schritt 5 – Erster Durchgang (Nachricht B1)

**B1:** „Die Basis läuft, die Prüfung ist frei. Gleich drehen die Räder
etwa 80 Sekunden lang. Bitte Abstand halten, Funk-Not-Halt in der Hand.
Während dieser Zeit lese ich keine Nachrichten: Bei jedem Problem zuerst
den Funk-Not-Halt drücken, dann schreiben. Schreib **‚los‘**, wenn ich
anfangen soll.“

Nach „los“ (oder eindeutig gleichbedeutend):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6h"
timeout -s INT 180 python3 tools/kartierung/antriebsprobe_richtung.py --freigabe K-6h --aufgebockt \
  --json "$D/lauf1.json" 2>&1 | tee "$D/lauf1.txt"; echo "rc=${PIPESTATUS[0]}"
sleep 2
python3 tools/kartierung/antriebsprobe_richtung.py --nur-vorpruefung 2>&1 | tee "$D/nach1.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: „Vorprüfung frei; Probe beginnt.“, die Phasen H, W, U, F, R, A
mit ihren Zeilen, „URTEIL Richtungswechsel im Lauf: …“ und „WIE NAV2 …“,
Rückgabe 0; danach `nach1.txt` mit „Vorprüfung: frei“ (die Räder stehen
wieder). Die Nachprüfung läuft im selben Block, damit sie gleich nach dem
Durchgang zeigt, ob die Räder stehen.

- **Ein Wort aus der Regel zu X** in `lauf1.txt` oder `nach1.txt` (etwa
  „Kreisel misst Drehung“, „dreht schon“, „fremder Sender“): **X**,
  Schritt 7.
- **Jeder andere „ABBRUCH“** (auch „vor dem Start“, „Signal“ oder
  „base_hardware: …“, etwa nach einem Funk-Not-Halt) oder eine andere
  Rückgabe als 0: kein zweiter Durchgang, Schritt 6 (nur die Frage D),
  dann Schritt 7.

## Schritt 6 – Zweiter Durchgang (Nachricht B2) und Beobachtung (Nachricht D)

Nur, wenn der erste Durchgang ohne „ABBRUCH“ endete und `nach1.txt` frei
ist.

**B2:** „Der erste Durchgang ist durch. Zum Vergleich gleich derselbe noch
einmal, wieder etwa 80 Sekunden, wieder ohne dass ich Nachrichten lese –
bei einem Problem zuerst den Funk-Not-Halt. Schreib **‚los‘**, wenn ich
anfangen soll.“

Nach „los“:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6h"
timeout -s INT 180 python3 tools/kartierung/antriebsprobe_richtung.py --freigabe K-6h --aufgebockt \
  --json "$D/lauf2.json" 2>&1 | tee "$D/lauf2.txt"; echo "rc=${PIPESTATUS[0]}"
sleep 2
python3 tools/kartierung/antriebsprobe_richtung.py --nur-vorpruefung 2>&1 | tee "$D/nach2.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet und Abbrüche wie in Schritt 5.

Danach (auch nach einem Abbruch aus Schritt 5, außer nach X oder „Stopp“):

**D:** „Fertig mit der Probe. Ist dir dabei etwas aufgefallen – zum Beispiel
ein Rad, das in eine andere Richtung lief als das andere, Ruckeln,
Geräusche, oder dass Amadeus auf dem Bock wackelte? Eine kurze Antwort
genügt.“

## Schritt 7 – Ende (Nachricht E)

**Nach X oder „Stopp“: sofort diesen Block.** Sonst nach Schritt 6:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6h"
P=$(cat "$D/basis.pid" 2>/dev/null)
if [ -n "$P" ] && tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt_basis.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 20
python3 tools/kartierung/roboterknoten.py | tee "$D/ende.txt"; echo "exit=${PIPESTATUS[0]}"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee -a "$D/ende.txt"; echo "laeuft=${PIPESTATUS[0]}"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/basis.log")"; done | tee -a "$D/ende.txt"
echo "Traceback: $(grep -c Traceback "$D/basis.log")  ERROR: $(grep -c '\[ERROR\]' "$D/basis.log")" | tee -a "$D/ende.txt"
```

Erwartet: „SIGINT an …“, danach melden `roboterknoten.py` und
`karte_ansehen_pruefen.py --laeuft` nichts mehr (beide Rückgabe 0, „Nichts
läuft.“). Läuft noch etwas: kein weiteres Signal; beide alle 15 s
wiederholen, bis 90 s nach dem SIGINT; bleibt etwas übrig: berichten.
Nach dem Ende gleich:

**E:** „Fertig, danke. Der Antrieb ist aus. Bitte jetzt den Not-Halt am
Roboter drücken; danach kann Amadeus vom Bock.“

(Beim Neustart aus Schritt 4 und in den Fällen mit F entfällt E.)

## Schritt 8 – Bericht

`~/handkartierung_bericht_k6h.md`, mit diesen Teilen:
- **Kurz:** Urteil je Durchgang (`richtungswechsel_im_lauf` mit Form und
  `WIE NAV2`), ob beide gleich sind, und Abbrüche.
- Ausgaben der Schritte 0–2 (Tests: die letzten Zeilen).
- Christophers Antworten auf A, B1, B2 und D wörtlich, mit Uhrzeit.
- Aus Schritt 4 die beiden Protokollzeilen, die Fehlerzeilen (mit `#`) und
  die Vorprüfungen ganz (auch die eines Neustarts in `start1/`).
- **`lauf1.txt` und `lauf2.txt` ganz** (nur Zahlen und Klassen), dazu
  `nach1.txt`, `nach2.txt` und `ende.txt`.
- Was nicht wie erwartet lief, ohne Deutung.

Die Dateien `lauf1.json` und `lauf2.json` bleiben in `$SH_PR/k6h` (sie
enthalten nur Drehzahlen und Zählerstände, keine Wohnungsdaten). Mit
`antriebsprobe_richtung.py --neu-auswerten DATEI` lassen sie sich später
ohne Roboter neu auswerten. Nicht deuten, keine Folgerungen über die
Ursache, keine Vorschläge zur Korrektur; die Auswertung macht der
Projektinhaber mit der Cloud-Sitzung.

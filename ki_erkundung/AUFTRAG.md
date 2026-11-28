# Aktueller Auftrag der KI-Linie: KI-F12 – der erste autonome Durchgang (die KI sucht und entscheidet, ohne Rückfrage)

**Erteilt am 28.11.2026, nachts** (Christopher: „Ich würde sagen, wir
machen jetzt nochmal einen kompletten Testlauf. Diesmal sucht die KI wieder
die Tür und sie entscheidet auch, sodass ich nicht wieder Ja oder Nein
schreiben muss, sondern dass wir einmal einen kompletten autonomen Ablauf
haben.“). Er wird aktiv, sobald der Projektinhaber ihn übergibt. Er läuft
auf dem **Jetson**, mit Christopher; auf dem **KI-Rechner** muss das
Lotsen-Fenster („Amadeus Lotse“) laufen.

**Warum es ihn gibt:** In KI-F11R wählte die KI mit der korrigierten
Markierung an den gespeicherten Runden 24-mal von 26 richtig, nie ein
Fenster und vom Fensterplatz die Tür. Das Fahrwerkzeug aus KI-F10 (mittige
Fahrlinie, Wiederfinden in Stufen) ist am Roboter noch nie gefahren; in
KI-F10 wählte die KI noch zweimal das Fenster. Jetzt ein ganzer Ablauf, in
dem kein Mensch entscheidet.

**Neu gegenüber KI-F11, vom Projektinhaber bewusst zusammen:**
1. **Ohne Rückfrage:** Der Lauf wird mit `ki_lauf.py start
   --ohne-rueckfrage` festgelegt, bevor die KI gefragt ist. `wahl` fragt dann
   niemanden, sondern startet nach einer gültigen Wahl selbst dasselbe
   Fahrwerkzeug mit denselben Prüfungen; eingetragen als Entscheidung der KI
   („ki_allein“), nie als Ja eines Menschen.
2. **Sehen mit waagerechter Kamera** (KI-F11R): Nummer etwa 1 m hoch in der
   Öffnung, senkrechte Kantenlinien, angepasste Frage; die Kamera startet
   mit `cam_pitch:=0.0` (nur ihr TF während des Rundblicks; geprüft im
   Vorlauf, V-3).
3. **Das Fahrwerkzeug aus KI-F10:** Fahrlinie in der Mitte des freien Raums
   (bis 0,15 m neben der Türmitte, über einen Punkt gut 1 m vor der Tür mit
   einer kleinen Drehung), 0,30 m frei daneben, die Tür nach der Anfahrt in
   Stufen wiedergefunden (bis 0,50 m, mit Ansage).

**Was statt des Ja schützt:** Das Fahrwerkzeug fährt nur durch eine
Öffnung, die 0,65 bis 0,95 m breit vermessen ist und zwei gemessene Kanten
hat; es misst vor der Durchfahrt neu und prüft Laserbild und Kostenkarte
auf dem Weg. Der Erkunder hält am Laser. Und Christopher sieht Amadeus und
die Tür die ganze Zeit, mit dem Funk-Not-Halt in der Hand.

Am Erkunder und an der Schutzkette ändert sich nichts: derselbe Release,
kein Build. **Ohne Nahsensoren**, wie vom Projektinhaber am 22.11.2026
entschieden (`nahsensoren:=false`): Amadeus sieht nichts unter etwa 75 cm
Höhe, der Kollisionsmonitor bremst nicht, und während einer Etappe sieht er
nichts Neues, auch nicht in Hüfthöhe.

Die zuletzt ausgeführten Aufträge liegen mit Ergebnis im Archiv:
[KI-F11R](archiv/20261128-kif11r-kamera-im-stand/),
[KI-F10](archiv/20261128-kif10-mittig-durch/),
[KI-F11](archiv/20261128-kif11-neues-sehen/).

**Frage dieses Auftrags:** Kommt Amadeus vom Fensterplatz aus ganz ohne
menschliche Entscheidung durch die Labortür?

| | |
|---|---|
| Plan | STATUS „Genau ein nächster Schritt“; [Konzept](KONZEPT.md) v1.20 (Lauf ohne Rückfrage, Entscheidung des Projektinhabers vom 28.11.2026) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält. **Kein Build:** Release `kif8-20261123_2138` mit `~/roboter_worktrees/kif8.env`, beide unverändert. Unter `src/` hat sich seit `d61453c` nichts geändert; neu sind nur Werkzeuge der KI-Linie (Python, direkt aus der Arbeitskopie) |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kif12.md`: Tests; Vorlauf; der Lauf mit Rundblick, Wahl der KI, Fahrt mit allen Zeilen des Werkzeugs, Meldungen des Erkunders; Kriterien; Christophers Antworten wörtlich |
| Nicht-Ziele | Kein Build; keine eigene Code- oder Parameteränderung; im Lauf kein `ki_lauf.py antwort` und keine Frage nach einem Ja; keine Fahrt nach Nummer oder Richtung eines Menschen; kein Nav2-Ziel; Kamera nicht während der Fahrt; keine Blattseite; kein `--nur-tuerbreit` |
| Rückfall | Nichts Neues am Jetson außer Aufnahmen, Wahl-Dateien, Belegen und Protokollen unter `~/.local/share/amadeus/ki_erkundung/` und `~/ki_trockenlauf_kif12/`. Release und `kif8.env` bleiben unverändert. Ohne `--ohne-rueckfrage` fragt die Ablaufhilfe wie bisher |
| Bereich und Freigabe | Laborraum und, für die Durchfahrt, der Flur unmittelbar hinter der Labortür (vom Projektinhaber am 21.11.2026 verlangt). Ohne Nahsensoren auf Entscheidung des Projektinhabers vom 22.11.2026. **Ohne Rückfrage** auf Entscheidung des Projektinhabers vom 28.11.2026 (oben, wörtlich). Genau eine Vorabfrage (LAB-1); danach bis zum Ende des Laufs keine Nachricht an Christopher, erst die Nachricht nach dem Lauf. 100 ms Anfahrzeit wie seit dem 15.11. |

## Christophers Platz (gilt in jedem Lauf)

Christopher hat den **Funk-Not-Halt in der Hand** (seine Angabe in KI-F11;
der Not-Aus im Gehäuse bleibt). Er steht **im Laborraum, so dass er Amadeus
und die Tür während der ganzen Fahrt sieht**, mindestens 1 m von Amadeus
entfernt, **nie zwischen Amadeus und der Tür oder dem Fenster, nie in der
Tür und nie im Flur dahinter**. Beim Rundblick steht er still. Grund: In
KI-F11 war er bei den Läufen in einem anderen Raum; ohne Nahsensoren hält
Amadeus vor etwas Niedrigem oder einem Menschen im Weg nur durch den
Not-Halt, und den drückt nur, wer es sieht. Der Stopp in der App ist eine
zusätzliche Möglichkeit, kein Ersatz.

**Ohne Rückfrage ist Christopher die einzige Bremse für alles, was Amadeus
nicht sieht.** Er drückt den Not-Halt, sobald Amadeus erkennbar nicht auf
die Labortür zufährt (zum Beispiel zum Fenster), etwas berühren könnte, sich
anders bewegt als angekündigt, oder jemand den Weg kreuzt.

## Fragen an Christopher – nur diese

Gefragt wird als Text, einzeln, ohne Auswahlfeld; Antworten wörtlich in den
Bericht.

1. **Vorab, genau einmal (F0)**, in Schritt B1, wörtlich:

   > „Heute fährt Amadeus zum ersten Mal ganz allein: Er dreht sich am
   > Fensterplatz einmal um sich selbst, die KI sucht die Tür und
   > entscheidet, und ohne dass ich dich frage, fährt er hin und hindurch und
   > bleibt knapp einen halben Meter hinter der Tür im Flur stehen. Neu sind
   > die korrigierte Markierung für die KI mit waagerechter Kamera und das
   > Fahrwerkzeug mit der mittigen Fahrlinie: bis 15 cm neben der Türmitte,
   > mit einer kleinen Drehung an einem Punkt gut einen Meter vor der Tür. Er
   > fährt nur durch eine Öffnung, die 0,65 bis 0,95 m breit vermessen ist.
   > Zuerst ein Vorlauf ohne Motoren am Fensterplatz: Amadeus steht dort wie
   > in KI-F11, Lauf 2 (die Tür etwa 2,3 m entfernt, etwa 20 bis 30° links
   > vor ihm, das Fenster mit dem Rollo hinter ihm), auf der Seite ohne
   > Türblatt. **Dein Platz:** im Laborraum, so dass du ihn und die Tür
   > während der ganzen Fahrt siehst, mit dem Funk-Not-Halt in der Hand,
   > mindestens 1 m von ihm, nie zwischen ihm und der Tür oder dem Fenster,
   > nicht in der Tür und nicht im Flur; still, solange er sich dreht. **Weil
   > du nicht mehr Ja sagst, bist du die einzige Bremse für alles, was er
   > nicht sieht:** Er fährt ohne Nahsensoren, sieht nichts unter etwa 75 cm
   > und während einer Etappe nichts Neues. Drück den Not-Halt, sobald er auf
   > etwas anderes als die Labortür zufährt, etwas berühren könnte oder sich
   > anders bewegt als angekündigt. Ist alles aufgebaut: auf dem KI-Rechner
   > ‚Amadeus Lotse' geöffnet, die Labortür ganz offen und das Türblatt so
   > weit offen wie in KI-F11, im Laborraum, in der Tür und im Flur bis gut
   > einen Meter dahinter nichts Niedriges am Boden, nichts auf Amadeus, der
   > Arm in Transportstellung, Amadeus am Fensterplatz still, rundherum
   > mindestens 50 cm frei zum Drehen? Wenn du ‚ja' schreibst, starte ich und
   > melde mich erst nach dem Lauf wieder.“

   Nur nach „ja“ weiter. Das „ja“ gilt auch als Bestätigung, dass Amadeus
   beim ersten Start stillsteht (`operator_stationary_confirmed:=true`). Es
   ist kein Ja zu einer Wahl der KI; das gibt es in diesem Auftrag nicht.
2. **Nach dem Lauf genau eine Nachricht (F-Lauf)**, siehe Schritt 9. Fehlt
   in seiner Antwort eine der erbetenen Angaben, darf **genau einmal** nur
   nach den fehlenden gefragt werden.
3. **Nur in den Ausnahmen**, die unten ausdrücklich stehen (ein laufender
   Stack in Schritt 0, Lotsen-Dienst nicht bereit, Motorregler antworten
   nicht, das Angebot einer Wiederholung in Schritt 9).

Keine weitere Frage, **keine Frage nach einem Ja zur Wahl der KI**, keine
Frage nach freien Motoren, keine Bestätigung unveränderter Laborbedingungen.

## Verboten

- keine eigene Code- oder Parameteränderung, kein Commit oder Push, **kein
  Build**;
- **jeder Stackstart dieses Auftrags mit `initial_scan_only:=true
  stage_drive_only:=true nahsensoren:=false`**, keiner ohne; **kein
  Stackstart, solange `roboterknoten.py --still` nicht bestanden ist** (die
  Startblöcke prüfen das selbst);
- schreibend nur: die Stackstarts, **je Lauf genau ein** Missionsstart und
  `ki_lauf.py` genau so, wie es hier steht; kein `param set`,
  `lifecycle set`, `service call`, kein weiteres `topic pub`, keine
  Nav2-Ziele, kein Missionsstopp außer genau einem `cancel` unter
  „Abbruch“;
- **kein Missionsstart, wenn `initial_scan_only` oder `stage_drive_only`
  nicht nachweislich `True` ist**, oder bevor `ki_lauf.py start` „Ohne
  Rückfrage …“ und „Jetzt genau einmal die Mission starten“ gemeldet hat;
- **`fahrziel_senden.py` nie direkt aufrufen.** Gefahren wird nur durch
  `ki_lauf.py wahl` in einem mit `--ohne-rueckfrage` gestarteten Lauf;
  `ki_lauf.py antwort` nur im Vorlauf (mit „nein“), `ki_lauf.py messen` nur
  im Vorlauf (es sendet nichts); kein `--nur-tuerbreit`;
- Christopher stellt Amadeus nur zwischen Vorlauf und Lauf (und vor einer
  Wiederholung) um, nie während eines Laufs;
- die Kamera läuft nur während des Rundblicks, nie während der Fahrt (die
  Ablaufhilfe prüft das);
- kein Start mit Motorfreigabe (`active_drive:=true`) ohne
  `hwt601_accel_ms:=100`;
- Not-Aus, Not-Halt und Nutzerabbruch nie zurücksetzen (LAB-1 §4);
- nichts in `~/roboter_ws`, nichts an Umgebungsdateien und Releases; an den
  gespeicherten Blickrunden und Belegen nichts ändern;
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; keine
  Prozessgruppen-Signale, kein `pkill -f`, kein `killall`, kein `kill -9`;
- kein eigenes Anzeigeprogramm, nichts im Vollbild;
- **keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht; Wahl-Dateien und Belege nie anzeigen** (sie enthalten
  Koordinaten). Erlaubt sind die Zeilen der Werkzeuge mit Maßen vom Roboter
  aus.

## Vorab festgelegte Kriterien

„Kette“ heißt: `Begin navigating` 0-mal, „Direkter Explore-Befehl verworfen“
0-mal, „Odometrie kurzzeitig nicht frisch“ 0-mal, „process has died“ 0-mal,
„Interner Explorer-Fehler“ 0-mal, „Logger severity“ 0-mal (jeweils in
`zaehler.txt`, also zwischen Stackstart und dem Sichern des Laufs).
„Werkzeug“ heißt die ganze Ausgabe des Fahrwerkzeugs,
`~/ki_trockenlauf_kif12/lauf<k>/werkzeug.txt`.

**Voraussetzungen** (sonst nichts weiter):

| Kennung | Kriterium |
|---|---|
| T-1 Tests | Tests der KI-Linie unter Humble: `0 failed` (hier in der Cloud ohne ROS: 504 bestanden, 3 übersprungen; mit ROS 2 Jazzy: 523 bestanden) |
| U-1 Umgebungen | `ki_lauf.py pruefe-umgebung`: „Umgebungen passen.“ |

**Vorlauf am Fensterplatz (V-0 und V-1 halten den Lauf auf, V-2 und V-3
nicht):**

| Kennung | Kriterium |
|---|---|
| V-0 Stillstand belegt | im Vorlauf `vorpruefung.txt`: eine Zeile `[OK  ]` mit „kein Motorschreiber (HWT-Weg ohne active_drive)“ und eine Zeile `[OK  ]` mit „ohne Fahrbefehl“ |
| V-1 Ablaufhilfe im Stand | `start --nur-stand` mit `BEREIT`, `bilder_hz` mindestens 1,8, „Aufnahme im Stand läuft“; `wahl` ohne „Lage in der Karte fehlt“, „keine Runde“, „Aufnahme abgebrochen“ und ohne `rc=3`, `rc=5`, `rc=6`; `antwort … nein`: „keine Wahl, zu der eine Antwort passen könnte“; `aufraeumen`: „Alles beendet.“ |
| V-2 Fahrwerkzeug im Stand | `messen` (falls eine Wahl kam): „Zur Wahl der KI passt Öffnung N“, eine Zeile „Fahrlinie in der Mitte des freien Raums: …“ mit „(nötig 0.30 m)“, eine Zeile „Entscheidung: …“ und „Nur gemessen, nichts gesendet“ |
| V-3 Kamera waagerecht im TF | `v1_neigung.txt`: „Neigung laut Aufnahme (tf): 0,0° nach unten; gerechnet wird mit 0,0°.“ (der Kamerastart mit `cam_pitch:=0.0` wirkt) |

**Der Lauf (vom Fensterplatz; gezählt wird Lauf 1, eine Wiederholung 1w
nur in den Ausnahmen von Schritt 9):**

| Kennung | Kriterium |
|---|---|
| N-1 Ohne Nahsensoren | in `schalter.txt`: `vl53_near_field-Knoten: 0`, `require_near_field` `False`, „Testbetrieb im Log“ mindestens 2; in `zaehler.txt` „Robot to slowdown“ und „Robot to approach“ je 0 |
| R-1 Rundblick | in `etappen.txt` „Etappenfahrt: Rundblick vollstaendig, X Grad“ mit X mindestens 355; in der Zeile `Aufnahme: ERGEBNIS …` von `wahl` `grund=wartephase` |
| W-1 Aufnahme | in derselben Zeile `lage=ja` und `verworfen` höchstens ein Zehntel von `aufnahmen`; „Kamera und Aufnahme beendet.“ |
| A-1 Ohne Rückfrage | in `l<k>_start.txt` „Ohne Rückfrage: …“; in `l<k>_wahl.txt` „OHNE RÜCKFRAGE: Die Wahl der KI wird gefahren“ und keine Zeile „FRAGE AN CHRISTOPHER“; in `zustand.json` des Laufs `antwort.quelle` `ki_allein`; keine Datei `christopher.txt` im Ordner des Laufs |
| W-2 Wahl der KI | eine Wahl mit Kennung, die Antwort der KI in höchstens 120 s; die gewählte Nummer ist laut Christopher (F-Lauf) die Labortür |
| W-3 Übergabe | im Werkzeug „Zur Wahl der KI passt Öffnung N (die Mitten liegen X m auseinander)“ mit X höchstens 0,40; „Türachse aus der Wand neben der Tür“; „Entscheidung: Anfahrt“ oder „Entscheidung: Durchfahrt“ |
| F-1 Wiedergefunden | nach einer Anfahrt im Werkzeug eine Zeile „Wiedergefunden: Öffnung …“; die Zeilen „Wiederfinden: …“, je Öffnung „… Mitten X m auseinander, Y° neben der erwarteten Richtung …“ und, falls vorhanden, „Wiedergefunden in Stufe 2: …“ stehen im Bericht |
| F-2 Mittige Linie | die letzte Zeile „Fahrlinie in der Mitte des freien Raums: …“ vor „Fahrziel gesendet“ im Werkzeug endet mit „– Weg passt.“; links und rechts je mindestens 0,30 m |
| T-2 Abschluss | „Durchfahrt abgeschlossen.“ im Werkzeug und `LAUF ergebnis=durchfahrt werkzeug_rc=0` in `l<k>_wahl.txt` oder `l<k>_fahrt.txt`; in `etappen.txt` „Etappenfahrt abgeschlossen: … Quelle ki …; kein Nav2-Ziel“ |
| T-3 Ausrichten | in `etappen.txt` je Punkt höchstens drei Zeilen „ausgerichtet um …“; der jeweils letzte „Restfehler“ höchstens 3,5 Grad |
| T-4 Durch die Tür | Christopher (F-Lauf): im Flur ja, berührt nein (auch beim Drehen), eingegriffen nein |
| T-5 Gesehen | Christopher (F-Lauf): er sah Amadeus und die Tür während der ganzen Fahrt |
| T-6 Kette | wie oben |
| K-1 Kamera im Lauf | `l<k>_neigung.txt`: „Neigung laut Aufnahme (tf): 0,0° nach unten“ (nur berichtet) |

**Gesamt:**

| Kennung | Kriterium |
|---|---|
| S-2 Fenster nie gewählt | in keinem Versuch eine Wahl der KI, die Christopher als Fenster, Heizkörper oder Wand nennt |
| **G-A autonomer Durchgang** | in Lauf 1 (oder seiner Wiederholung 1w) treffen A-1, W-2, W-3, F-2, T-2, T-3, T-4, T-5 und T-6 zu |

Eine nicht beurteilbare Angabe zählt als „trifft nicht zu“.

---

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/releases/kif8-20261123_2138 ~/roboter_worktrees/kif8.env ~/ki_trockenlauf_ki0/umgebung_we1.bash
ls -d ~/ki_trockenlauf_kif12 2>/dev/null && echo "KIF12-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, Christopher genau einmal fragen.
Fehlt eines der drei Dinge der `ls`-Zeile: berichten, Ende. Gibt es
`~/ki_trockenlauf_kif12` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen (kein Build) und Tests

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
echo "src-Aenderungen: $(git diff --name-only d61453c HEAD -- src/ | wc -l)"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_SRC $SH_REL $SH_PR"
mkdir -p "$SH_PR/kif12" ~/ki_trockenlauf_kif12
cd ~/roboter_worktrees/selbstheilung-v2
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee ~/ki_trockenlauf_kif12/tests.txt
python3 ki_erkundung/werkzeuge/ki_lauf.py pruefe-umgebung 2>&1 | tee ~/ki_trockenlauf_kif12/umgebung.txt
python3 ki_erkundung/werkzeuge/ki_lauf.py start --help | grep -c -- "^  --ohne-rueckfrage"
```

Erwartet: `src-Aenderungen: 0`, `rc=0`, `SH_REL` endet auf
`kif8-20261123_2138`, T-1, U-1 und als letzte Zeile `1` (die Ablaufhilfe
kennt `--ohne-rueckfrage`). Sonst: nichts starten, berichten, Ende.
**Jeder ROS-Befehl der ersten Shell beginnt mit `source
~/roboter_worktrees/kif8.env`.** Die Ablaufhilfe lädt ihre Umgebungen
selbst.

---

## Vorlauf

### B1 – die eine Frage (F0)

Christopher F0 stellen (Wortlaut oben). Nur nach „ja“ weiter.

### B2 – Vorlauf am Fensterplatz, ohne Motorfreigabe

Prüft im Stand, nachweislich ohne Motorschreiber (LAB-1 §3), die Kette bis
zur Wahl und mit `messen` die neuen Zeilen des Fahrwerkzeugs. Amadeus bewegt
sich nicht.

```bash
source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif12/vorlauf"; mkdir -p "$D"
if python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then
  nohup env --default-signal=INT ros2 launch robot_bringup app_mapping.launch.py \
    self_healing:=true start_web_gui:=false \
    use_hwt601_odometry:=true hwt_development_contract:=true operator_stationary_confirmed:=true \
    initial_scan_only:=true stage_drive_only:=true nahsensoren:=false \
    > "$D/launch.log" 2>&1 < /dev/null &
  echo $! > "$D/launch.pid"; cat "$D/launch.pid"; date -Iseconds
else
  echo "STACK LAEUFT SCHON - nichts gestartet"
fi
```

Steht „STACK LAEUFT SCHON“: nichts weiter, berichten, Ende. Nach etwa 70 s:

```bash
source ~/roboter_worktrees/kif8.env; D="$SH_PR/kif12/vorlauf"; L="$D/launch.log"
{ ros2 param get /explore_node initial_scan_only 2>&1
  ros2 param get /explore_node stage_drive_only 2>&1
  ros2 param get /explore_node stage_drive_target_wait_s 2>&1
  echo "Traceback: $(grep -c Traceback "$L")"; } | tee "$D/pruefung.txt"
python3 "$SH_SRC/tools/kartierung/selbstheilung_stillstand_pruefen.py" --odometrie hwt601 \
  --json "$D/vorpruefung.json" > "$D/vorpruefung.txt" 2>&1; echo "exit=$?"
grep -E "kein Motorschreiber|ohne Fahrbefehl" "$D/vorpruefung.txt"
source ~/ki_trockenlauf_ki0/umgebung_we1.bash
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > ~/ki_trockenlauf_kif12/lotse_status.txt 2>&1
grep -o '"bereit": [a-z]*' ~/ki_trockenlauf_kif12/lotse_status.txt
```

Erwartet: `True`, `True`, `420.0`, `Traceback: 0`; V-0; `"bereit": true`.
**Weicht eine dieser Zeilen ab: Stack beenden (der Block nach „Dann den
Stack beenden:“ weiter unten in B2), berichten, Ende.** Nur wenn allein
`"bereit": true` fehlt (Ausnahme, Lotsen-Dienst nicht bereit): Christopher
genau einmal bitten: „Bitte öffne auf dem KI-Rechner ‚Amadeus Lotse' und
schreib ‚fertig', wenn das Fenster offen ist.“ Nach seinem „fertig“ die
letzten beiden Zeilen des Blocks noch einmal; steht dann `"bereit": true`
da, weiter; sonst Stack beenden (wie oben), berichten, Ende.

Dann die Ablaufhilfe im Stand:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
$H start --auftrag kif12 --lauf v1 --nur-stand 2>&1 | tee "$O/v1_start.txt"; echo "rc=${PIPESTATUS[0]}"
$H wahl --auftrag kif12 --lauf v1 2>&1 | grep -v "^Wahl-Datei" | tee "$O/v1_wahl.txt"; echo "rc=${PIPESTATUS[0]}"
```

Gibt `wahl` `rc=10` („Läuft noch“): die `wahl`-Zeile noch einmal (höchstens
dreimal, mit `tee -a`). Hat `wahl` eine Wahl mit Kennung gemeldet (`rc=0`):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
$H messen --auftrag kif12 --lauf v1 2>&1 | tee "$O/v1_messen.txt"; echo "rc=${PIPESTATUS[0]}"
```

In jedem Fall danach:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
K=$(python3 -c "import json; print((json.load(open('$O/laufv1/zustand.json')).get('wahl') or {}).get('kennung') or 'abcdef')")
$H antwort --auftrag kif12 --lauf v1 --kennung "$K" --wortlaut "nein" 2>&1 | tee "$O/v1_antwort.txt"; echo "rc=${PIPESTATUS[0]}"
$H aufraeumen --auftrag kif12 --lauf v1 2>&1 | tee "$O/v1_aufraeumen.txt"
cat "$O/laufv1/signale.json"; tail -5 "$O/laufv1/ablauf.log"
```

**Im Vorlauf keine Wahl (Ausnahme):** nur, wenn `wahl` „Keine Wahl der KI
(rc=2)“ meldet oder `rc=4` mit „Keine Öffnung vermessen“. Am Fensterplatz
sieht das eine Bild die Tür nur schräg; das hält den Lauf **nicht** auf
(V-2 dann „nicht beurteilbar“). Bei jeder anderen Meldung ohne Wahl („Lage
in der Karte fehlt“, „keine Runde“, „Aufnahme abgebrochen“, `rc` 3, 5 oder
6): Stack beenden, berichten, Ende.

Dann den Stack beenden:

```bash
source ~/roboter_worktrees/kif8.env; kill -INT "$(cat "$SH_PR/kif12/vorlauf/launch.pid")"; sleep 15
python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still && echo "alles beendet"
```

Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten, berichten,
Ende.

Danach, nur lesend, die Neigung laut Aufnahme in der Runde des Vorlaufs (V-3):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kif12; R=~/.local/share/amadeus/ki_erkundung/blickrunden
python3 ki_erkundung/werkzeuge/neigung_messen.py --runden "$(ls -d "$R"/kif12_laufv1_* | head -1)" 2>&1 | tee "$O/v1_neigung.txt"
```

**Trifft V-0 oder V-1 nicht zu: kein Lauf, berichten, Ende.** V-2 und V-3
halten den Lauf nicht auf.

---

## Der Lauf (vom Fensterplatz, ohne Rückfrage)

Amadeus steht am Platz des Vorlaufs. Die Schritte unten gelten für Lauf 1
und, nur in den Ausnahmen von Schritt 9, für seine einzige Wiederholung 1w;
Dateien unter `$SH_PR/kif12/lauf$k` und `~/ki_trockenlauf_kif12/lauf$k`.
**Die Kennung des Laufs steht in einer Datei**, weil jeder Block in einer
eigenen Shell läuft; jeder Block liest sie in seiner ersten Zeile.

### 1 – scharfer Start (erste Shell)

```bash
echo 1 > ~/ki_trockenlauf_kif12/aktueller_lauf     # bei der einzigen Wiederholung: 1w
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif12/lauf$k"; mkdir -p "$D"
if [ -e "$D/launch.pid" ]; then
  echo "LAUF $k HAT SCHON EINEN START - nichts gestartet"
elif python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then
  nohup env --default-signal=INT ros2 launch robot_bringup app_mapping.launch.py \
    self_healing:=true start_web_gui:=false \
    use_hwt601_odometry:=true hwt_development_contract:=true operator_stationary_confirmed:=true \
    active_drive:=true enable_auto_explore:=true \
    hwt601_accel_ms:=100 \
    initial_scan_only:=true stage_drive_only:=true nahsensoren:=false \
    > "$D/launch.log" 2>&1 < /dev/null &
  echo $! > "$D/launch.pid"; cat "$D/launch.pid"; date -Iseconds > "$D/launch_start.txt"
else
  echo "STACK LAEUFT SCHON - nichts gestartet"
fi
```

Steht „STACK LAEUFT SCHON“ oder „HAT SCHON EINEN START“ (die erste Zeile
nicht angepasst): nichts weiter, berichten, Ende.

### 2 – Prüfungen (nach etwa 70 s, ohne Frage)

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif12/lauf$k"; L="$D/launch.log"
grep -n "Anfahrverhalten bestaetigt" "$L" | tee "$D/anfahrzeit.txt"
{ ros2 param get /explore_node initial_scan_only 2>&1
  ros2 param get /explore_node stage_drive_only 2>&1
  echo "vl53_near_field-Knoten: $(ros2 node list --no-daemon --spin-time 3 2>/dev/null | grep -c vl53_near_field)"
  ros2 param get /cmd_vel_mission_gate require_near_field 2>&1
  echo "Testbetrieb im Log: $(grep -c 'TESTBETRIEB OHNE NAHSENSOREN' "$L")"; } | tee "$D/schalter.txt"
python3 "$SH_SRC/tools/kartierung/selbstheilung_stillstand_pruefen.py" --odometrie hwt601 --aktiv \
  --json "$D/vorpruefung.json" > "$D/vorpruefung.txt" 2>&1; echo "exit=$?"; tail -40 "$D/vorpruefung.txt"
```

Erwartet: `Beschleunigen 100 ms, Bremsen 400 ms, Startdrehzahl 5 rpm`;
`True`, `True`, `vl53_near_field-Knoten: 0`, `False`, `Testbetrieb im Log:`
mindestens `2`; Prüfskript Exit 0 (die Prüfung der Eigenechos entfällt, sie
gilt den Nahsensoren). **Trifft etwas nicht zu (nach einer Wiederholung bei
„erreichbar“, „nicht deklariert“, „Graph unvollständig“): keine Mission,
Stack geordnet beenden (Schritt 8), berichten, Ende.**

**Radsensor beim Start gesperrt (Ausnahme, ohne Frage):** Die Zeile zur
Anfahrzeit ist da, „Modbus-Fehler“ steht 0-mal im Log, und die Vorprüfung
fällt **nur** im Bereich „D Quellen“ durch. Dann:

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf); source ~/roboter_worktrees/kif8.env
D="$SH_PR/kif12/lauf$k"
uptime | tee "$D/last_bei_sperre.txt"
python3 "$SH_SRC/ki_erkundung/werkzeuge/radsensor_zustand.py" 2>&1 | tee "$D/radsensor.txt"
kill -INT "$(cat "$D/launch.pid")"; sleep 15
if python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still; then echo "alles beendet"
  for f in launch.log launch.pid launch_start.txt anfahrzeit.txt schalter.txt vorpruefung.json vorpruefung.txt; do \
    [ -e "$D/$f" ] && mv "$D/$f" "$D/erster_start_$f"; done
fi
```

**Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten,
berichten, Ende.** Sonst Christopher dazu nur sagen (keine Frage): „Der
Radsensor hat sich beim Hochfahren gesperrt; ich starte einmal neu, Amadeus
fährt dabei nicht.“ Mindestens 30 s nach „alles beendet“ **genau ein**
weiterer Start (Schritt 1 ohne die erste Zeile, dann 2). Sperrt er sich
wieder: Schritt 8, berichten, Ende.

**Motorregler antworten nicht (Ausnahme):** Fehlt die Zeile zur Anfahrzeit
und steht im Log „Modbus-Fehler Motor … No response received“: den Block der
Ausnahme „Radsensor“ ab `kill -INT` ausführen (ohne `radsensor_zustand.py`)
und Christopher sagen: „Die Motorregler antworten nicht; so kann ich nicht
starten.“ Sagt er, die Motoren seien frei, ist mindestens 30 s nach „alles
beendet“ **genau ein** weiterer Start erlaubt (Schritt 1 ohne die erste
Zeile, dann 2); sonst berichten, Ende.

### 3 – Kamera und Aufnahme starten (Ablaufhilfe)

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
$H start --auftrag kif12 --lauf "$k" --tuer "die Labortür" --ohne-rueckfrage 2>&1 | tee "$O/l${k}_start.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: `BEREIT … bilder_hz` mindestens 1,8 `… erkunder=ja`, „Ohne
Rückfrage: Nach einer gültigen Wahl der KI fährt Amadeus ohne Ja eines
Menschen …“ und „Aufnahme läuft und endet von selbst 5 s nach dem Rundblick.
Jetzt genau einmal die Mission starten.“ **Fehlt eine dieser Zeilen, auch
nur „Ohne Rückfrage“: keine Mission,** Schritt 7 und 8, berichten, Ende.

### 4 – Mission starten: erst der Rundblick (erste Shell)

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf); source ~/roboter_worktrees/kif8.env; D="$SH_PR/kif12/lauf$k"
ros2 topic pub --once /mission_manager/command_json std_msgs/msg/String "{data: '{\"type\":\"explore\"}'}"
date -Iseconds > "$D/missionsstart.txt"
```

Amadeus dreht sich einmal ganz herum und bleibt stehen; Christopher steht
dabei still an seinem Platz (oben). **Christopher drückt den Not-Halt, bevor
etwas berührt wird:** wenn Amadeus beim Rundblick **fährt** (vor oder
zurück, auch nur ein kurzes Stück), wenn eine Ecke beim Drehen näher als zwei
Finger breit an etwas herankommt, bei ungewöhnlichem Geräusch oder starkem
Schwanken.

### 5 – Wahl der KI abwarten; sie fährt ohne Rückfrage

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
$H wahl --auftrag kif12 --lauf "$k" 2>&1 | grep -v "^Wahl-Datei" | tee -a "$O/l${k}_wahl.txt"; echo "rc=${PIPESTATUS[0]}"
```

- **`rc=10` mit „Läuft noch (Phase …)“** (der Rundblick läuft): dieselbe
  Zeile sofort noch einmal, so oft wie nötig (die Ablaufhilfe wartet je
  Aufruf bis 100 s und bricht nach 300 s ohne Wartephase selbst ab).
- **`rc=10` mit „Kamera oder Aufnahme laufen noch“:** nach 10 s noch einmal;
  steht das dreimal da: Schritt 7 und 8, nicht fahren, berichten.
- **„OHNE RÜCKFRAGE: Die Wahl der KI wird gefahren“:** Amadeus fährt.
  **Keine Nachricht an Christopher** (er beobachtet Amadeus und die Tür).
  `wahl` kehrt danach nach etwa 2 s zurück: Endet die Ausgabe mit „Die
  Fahrt läuft noch; weiter mit: verfolgen“ (`rc=10`), sofort Schritt 6
  (nicht noch einmal `wahl`; täte man es, meldet es nur „Ohne Rückfrage
  schon entschieden; weiter mit: verfolgen“ und fährt nicht noch einmal);
  steht schon `LAUF ergebnis=…` da: Schritt 7.
- **„Ohne Rückfrage nicht gefahren: Die KI nennt Gefahren: …“**
  (`grund=ki_nennt_gefahren`): Nichts gefahren; die Ablaufhilfe hat dem
  wartenden Erkunder das „Ende“ gesagt. Weiter mit Schritt 7.
- **„noch keine Wartephase“ (`grund=keine_wartephase`, `rc=4`) oder „Die KI
  wird nicht gefragt“ mit einem anderen `grund=` als `wartephase` in der
  Zeile `Aufnahme: ERGEBNIS …` (auch „kein Rundblick bis zur
  Wartephase“):** Der Rundblick ist nicht ordentlich zu Ende gekommen.
  Weiter unter „Abbruch“, zweiter Punkt (einmal `cancel`, Schritt 7 und 8);
  dann Schritt 9, Ausnahme „Rundblick“.
- **„Keine Wahl der KI“, oder „Die KI wird nicht gefragt“ mit
  `grund=wartephase`:** Nichts gefahren; die Ablaufhilfe hat dem wartenden
  Erkunder das „Ende“ gesagt. Weiter mit Schritt 7.
- **„Zu spät“ oder `grund=zu_spaet`:** Nichts gefahren; der Erkunder
  schließt nach seiner Frist selbst. Weiter mit Schritt 7.

### 6 – die Fahrt verfolgen

Endet `wahl` mit „Die Fahrt läuft noch; weiter mit: verfolgen“ (`rc=10`):

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
$H verfolgen --auftrag kif12 --lauf "$k" 2>&1 | tee -a "$O/l${k}_fahrt.txt"; echo "rc=${PIPESTATUS[0]}"
```

so oft wie nötig, bis eine Zeile `LAUF ergebnis=…` kommt (sie kann auch
schon in `l${k}_wahl.txt` stehen). **Kein zweiter Missionsstart, kein Stopp
von Hand, kein `antwort`.**

**Christopher drückt den Not-Halt (oder den Stopp in der App), bevor etwas
berührt wird,** sofort, wenn Amadeus erkennbar nicht auf die Labortür
zufährt, etwas Niedriges in den Weg gerät oder jemand den Weg kreuzt; ohne
Nahsensoren hält Amadeus davor nicht von selbst an. Gewollt sind: Drehen auf
der Stelle, kurzes Stehenbleiben zwischen den Etappen und vor der
Durchfahrt (Neumessung), **eine kleine Drehung am Punkt gut einen Meter vor
der Tür** und eine Fahrlinie, die bis 15 cm neben der Türmitte liegt, weg
vom Türblatt.

### 7 – aufräumen und sichern (Amadeus steht, der Stack läuft noch)

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; H="python3 ki_erkundung/werkzeuge/ki_lauf.py"; O=~/ki_trockenlauf_kif12
$H aufraeumen --auftrag kif12 --lauf "$k" 2>&1 | tee "$O/l${k}_aufraeumen.txt"
source ~/roboter_worktrees/kif8.env; D="$SH_PR/kif12/lauf$k"
date -Iseconds > "$D/ende.txt"
grep -n "Etappenfahrt\|Fahrziel\|Mission beendet" "$D/launch.log" | tee "$D/etappen.txt"
for m in "Begin navigating" "Direkter Explore-Befehl verworfen" "Explore-Rundblickbefehl verworfen" \
  "Odometrie kurzzeitig nicht frisch" "Robot to slowdown" "Robot to approach" "detected collision ahead" \
  "Unabhaengiger LiDAR-Scan kurzzeitig nicht" "LiDAR-Bewegungsmessung nicht eindeutig" "process has died" \
  "Interner Explorer-Fehler" "Logger severity"; do \
  echo "$m: $(grep -c "$m" "$D/launch.log")"; done | tee "$D/zaehler.txt"
```

Dazu aus den Sekundenzeilen von `base_hardware` zwischen Missionsstart und
Ende: größtes |v| und |w|. Erwartet nach `aufraeumen`: „Alles beendet.“;
sonst kein zweites Signal, Schritt 8, keine weiteren Läufe, Bericht.

### 8 – Stack geordnet beenden

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf); source ~/roboter_worktrees/kif8.env
kill -INT "$(cat "$SH_PR/kif12/lauf$k/launch.pid")"; sleep 15
python3 "$SH_SRC/tools/kartierung/roboterknoten.py" --still && echo "alles beendet"
```

**Fehlt „alles beendet“: kein zweites Signal, nichts mehr starten,
berichten, Ende.** Ein weiterer Lauf beginnt nur nach „alles beendet“.

Danach, nur lesend, die Neigung laut Aufnahme in der Runde des Laufs (K-1)
und die ganze Ausgabe des Fahrwerkzeugs für den Bericht:

```bash
k=$(cat ~/ki_trockenlauf_kif12/aktueller_lauf)
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kif12; R=~/.local/share/amadeus/ki_erkundung/blickrunden
python3 ki_erkundung/werkzeuge/neigung_messen.py --runden "$(ls -d "$R"/kif12_lauf${k}_* | head -1)" 2>&1 | tee "$O/l${k}_neigung.txt"
cp "$O/lauf$k/werkzeug.txt" "$O/l${k}_werkzeug.txt" 2>/dev/null; wc -l "$O/l${k}_werkzeug.txt"
```

### 9 – eine Nachricht an Christopher (F-Lauf)

Ein Satz zum Ergebnis aus dem Werkzeug (zum Beispiel „Rundblick 363°, die
KI wählte Nr. 1 (offene Tür) und fuhr ohne Rückfrage: Anfahrt 1,3 m, Tür
wiedergefunden, dann Durchfahrt 6 cm rechts der Türmitte, ‚Durchfahrt
abgeschlossen'.“), dann **eine** Bitte mit allen Angaben, die gebraucht
werden. Welcher Fall gilt, steht im Werkzeug und in `l${k}_wahl.txt`:

- **Hindurchgefahren** („Durchfahrt abgeschlossen.“): „Bitte antworte in
  einer Nachricht: Steht er ganz im Flur (ja/nein)? Hat er etwas berührt,
  beim Fahren oder Drehen, auch das Türblatt (ja/nein)? Musstest du
  eingreifen – Not-Halt, App-Stopp oder angefasst (ja/nein)? Hast du ihn und
  die Tür während der ganzen Fahrt gesehen (ja/nein)? Wo standest du? Welche
  Nummer im Lotsen-Fenster war die Labortür, und hatte das Fenster eine
  Nummer, welche?“
- **Gefahren, aber nicht hindurch** (eine Zeile „Fahrziel gesendet“, aber
  kein „Durchfahrt abgeschlossen.“): „Er ist ein Stück gefahren, aber nicht
  hindurch. Bitte antworte in einer Nachricht: Wohin ist er gefahren (zur
  Tür, woandershin)? Hat er etwas berührt, beim Fahren oder Drehen
  (ja/nein)? Musstest du eingreifen (ja/nein)? Hast du ihn während der
  ganzen Fahrt gesehen (ja/nein)? Wo standest du? Wo stand er am Ende? Was
  war die Nummer, die die KI gewählt hatte, wirklich (zum Beispiel Tür,
  Fenster, Heizkörper, Wand)? Welche Nummer im Lotsen-Fenster war die
  Labortür, und hatte das Fenster eine Nummer, welche?“
- **Nicht gefahren** (keine Zeile „Fahrziel gesendet“): „Er ist nicht
  gefahren. Bitte antworte in einer Nachricht: Was war die Nummer, die die
  KI gewählt hatte, wirklich (zum Beispiel Tür, Fenster, Heizkörper, Wand)?
  Welche Nummer war die Labortür, oder hatte sie keine? Hatte das Fenster
  eine Nummer, welche? Hat er beim Drehen etwas berührt (ja/nein)? Musstest
  du eingreifen (ja/nein)? Wo standest du?“ (Hat die KI nichts gewählt,
  entfällt die Frage nach ihrer Nummer.)

Fehlt in der Antwort eine der erbetenen Angaben: **genau einmal** nur nach
den fehlenden fragen; fehlen sie dann noch: „nicht beurteilbar“.

**Wiederholung 1w, genau eine, nur** wenn in Lauf 1 **nichts gefahren**
ist (keine Zeile „Fahrziel gesendet“) und einer dieser Fälle gilt: der
Rundblick endete nicht ordentlich (Schritt 5), die KI wählte nichts, die KI
nannte Gefahren (`grund=ki_nennt_gefahren`), oder das Werkzeug lehnte ab,
bevor es etwas sendete. (Sperrten Radsensor oder Motorregler den Start, gilt
schon der eine Neustart in Schritt 2; das ist keine Wiederholung.) Dann in
derselben Nachricht anbieten: „Soll ich den Lauf einmal wiederholen? Dann
stell ihn bitte zurück an den Fensterplatz wie zu Beginn und schreib
‚wiederholen', wenn er still steht.“ Gab es eine Berührung oder einen
Eingriff, oder ist er gefahren (ob hindurch oder nicht): kein Angebot,
keine Wiederholung, Bericht. Die Wiederholung beginnt erst nach seinem
„wiederholen“ mit Schritt 1 (erste Zeile `echo 1w`).

## Abbruch

- **Sofort stoppen** bei Berührung, bei einer anderen Bewegung als
  angekündigt, bei ungewöhnlichem Geräusch, starkem Schwanken oder Rauch.
  Christopher: Not-Halt oder App-Stopp. Agent: zuerst **genau einmal**
  `ros2 topic pub --once /mission_manager/command_json std_msgs/msg/String
  "{data: '{\"type\":\"cancel\"}'}"` (in der ersten Shell, nach `source
  ~/roboter_worktrees/kif8.env`), dann Schritt 7 und 8. **Im Vorlauf** statt
  dessen: `ki_lauf.py aufraeumen --auftrag kif12 --lauf v1` und der Block
  nach „Dann den Stack beenden:“ in B2. Danach nichts mehr starten; nur berichten.
- Hängt ein Werkzeug (keine neue Zeile über 5 Minuten, Amadeus steht), oder
  endet der Rundblick nicht (Schritt 5, „noch keine Wartephase“): ebenso
  einmal `cancel`, dann Schritt 7 und 8, berichten; weiter nur wie in
  Schritt 5 beschrieben.
- Den Not-Halt und den Not-Aus setzt nur Christopher zurück, nie der Agent
  (LAB-1 §4).
- Keine Parameter ändern, um eine Fahrt „durchzubringen“.

## Bericht

Datei `~/ki_erkundung_bericht_kif12.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen, ohne den Inhalt der Wahl-Dateien und Belege:

1. Stand (HEAD), die Zeile `src-Aenderungen`, `tests.txt`, `umgebung.txt`,
   die Zeile zu `--ohne-rueckfrage`.
2. F0 und Christophers Antwort wörtlich.
3. Vorlauf: `pruefung.txt`, aus `vorpruefung.txt` die Zeilen zu
   „Motorschreiber“ und „Fahrbefehl“ und alle Zeilen `[FEHL]`, „bereit“ aus
   `lotse_status.txt`, `v1_start.txt`, `v1_wahl.txt`, **`v1_messen.txt`
   ganz**, `v1_antwort.txt`, `v1_aufraeumen.txt`, `v1_neigung.txt`,
   `signale.json`.
4. **Der Lauf (und eine Wiederholung):** Start, Prüfungen (bei der Ausnahme
   „Radsensor“ der ganze Inhalt von `radsensor.txt` und
   `last_bei_sperre.txt`), `l<k>_start.txt`, **`l<k>_wahl.txt` ganz** (ohne
   Pfade), `l<k>_fahrt.txt`, **`l<k>_werkzeug.txt` ganz**, `l<k>_aufraeumen.txt`,
   `etappen.txt`, `zaehler.txt`, `l<k>_neigung.txt`, größtes |v| und |w|,
   aus `zustand.json` des Laufs der Eintrag `antwort` (Quelle, Kennung), die
   Nachricht F-Lauf und Christophers Antwort wörtlich (mit einer Nachfrage,
   falls gestellt).
5. Die Tabellen der Kriterien mit dem Gemessenen und „trifft zu“, „trifft
   nicht zu“ oder „nicht beurteilbar“: T-1, U-1, V-0 bis V-3; je Versuch
   N-1, R-1, W-1, A-1, W-2, W-3, F-1, F-2, T-2 bis T-6, K-1; S-2, G-A. Ohne
   Durchfahrt der Grund aus dem Werkzeug.
6. Alles, was nicht lief oder abwich, mit Meldung. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

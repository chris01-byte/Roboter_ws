# Aktueller Auftrag der KI-Linie: KI-R0Z2 – warum der Zweitblick nichts fand (nur rechnen)

**Erteilt am 30.11.2026** nach dem Bericht zu KI-R0Z
([Archiv](archiv/20261130-kir0z-zweitblick/)). Er wird aktiv, sobald der
Projektinhaber ihn übergibt. Er läuft auf dem **Jetson**, **ohne Stack, ohne
Sensoren, ohne Motoren**. Teil 1 braucht keine KI. Teil 2 liest die
Antworten aus KI-R0Z und fragt die KI noch einmal an den sieben Runden von
KI-R0; dafür muss das Lotsen-Fenster laufen. Keine Frage an Christopher
außer der Ausnahme „Lotse nicht bereit“.

**Warum es ihn gibt:** In KI-R0Z blieb die erste Frage unberührt (Wahl 34
von 34 gleich, Einordnung 27 statt 25 von 50 richtig). Die eigene
Hinweisfrage brachte aber nur einen Hinweis (Flur), und dort fand das
Nachmessen nichts. An p2, p4 und p5 kam kein Hinweis, obwohl die KI dort in
KI-R0S Teil B Tür A und die Küchentür nannte. Zwei Ursachen sind offen,
jede mit einer eigenen Messung:
- **Teil 1, Laser:** Würde das Nachmessen die Tür finden, wenn der Hinweis
  richtig ist? Dazu werden die Hinweise aus KI-R0S Teil B ohne KI
  nachgerechnet (neues Werkzeug `zweitblick_nachrechnen.py`).
- **Teil 2, KI:** Was schrieb die KI als Begründung zur Hinweisfrage, und
  antwortet sie bei Wiederholung anders?

| | |
|---|---|
| Plan | Konzept §8 „Neue Funktionen erst prüfen, dann einbinden“; AGENTS.md §3 „Erst messen, dann erklären“ |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; neu nur `ki_erkundung/werkzeuge/zweitblick_nachrechnen.py` (nur lesen und rechnen) |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kir0z2.md`: Tests; Ausgabe von Teil 1 ganz; Begründungen und Hinweise aus KI-R0Z und aus drei Wiederholungen |
| Nicht-Ziele | kein Stack, keine Kamera, kein Motor; keine Frage an Christopher außer der Ausnahme; keine Code- oder Parameteränderung; keine Deutung im Bericht |
| Rückfall | Nichts Neues am Jetson außer `~/ki_trockenlauf_kir0z2/`; das Werkzeug ändert nichts an Runden oder Einstellungen |
| Bereich und Freigabe | nur Rechnen an gespeicherten Runden; keine Aktoren |

## Regeln

- **Nichts starten außer den Befehlen unten.** Kein `ros2 launch`, kein
  `topic pub`, kein `param set`, `lifecycle set` oder `service call`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push, kein
  Build; nichts in `~/roboter_ws`, an Umgebungsdateien, Releases oder an den
  gespeicherten Runden.
- **Keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht**; Wahl-Dateien nie anzeigen. Die Ausgaben unten enthalten nur
  Maße vom Roboter aus, Arten und die kurzen Begründungen der KI; sie
  dürfen in den Bericht.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`.

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls ~/ki_trockenlauf_kir0z/ki_mit/ergebnis.json
ls -d ~/ki_trockenlauf_kir0z2 2>/dev/null && echo "KIR0Z2-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, nichts starten, weiter (dieser
Auftrag braucht keinen). Fehlt `ergebnis.json` aus KI-R0Z: Teil 2a
auslassen, berichten. Gibt es `~/ki_trockenlauf_kir0z2` schon: nicht
löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
O=~/ki_trockenlauf_kir0z2; mkdir -p "$O"
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee "$O/tests.txt"
```

Erwartet: `0 failed` (hier in der Cloud ohne ROS 527 bestanden, 3
übersprungen; mit ROS 546). Schlagen Tests fehl: nicht rechnen, berichten,
Ende.

## Teil 1 – die Hinweise aus KI-R0S Teil B ohne KI nachrechnen

Die vier Hinweise, die die KI in KI-R0S Teil B gab (Tür A an p2, Küchentür
an p4 und p5) und in KI-R0Z (Flur):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kir0z2
R=~/.local/share/amadeus/ki_erkundung/blickrunden
python3 ki_erkundung/werkzeuge/zweitblick_nachrechnen.py --runden "$R" \
  --hinweis kir0_laufp2_20261129_134206:1:mitte --hinweis kir0_laufp4_20261129_141739:1:links \
  --hinweis kir0_laufp5_20261129_151720:1:mitte --hinweis flur_20261121_163739:1:links \
  > "$O/nachrechnen.txt" 2>&1
echo "rc=$?" >> "$O/nachrechnen.txt"; cat "$O/nachrechnen.txt"
```

Erwartet: vier Abschnitte `=== …`, `rc=0`. Steht bei einem „Runde nicht
gefunden“: berichten, weiter.

## Teil 2 – was die KI zur Hinweisfrage schrieb

**2a, aus KI-R0Z (ohne neue Frage):**

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kir0z2
cat > "$O/begruendung.py" <<'PY'
import json, sys
e = json.load(open(sys.argv[1], encoding='utf-8'))
for r in e['runden']:
    if not (r['name'].startswith('kir0_') or r['name'].startswith('flur')):
        continue
    for a in r['antworten']:
        z = a.get('zweitblick') or {}
        p = z.get('hinweis_pruefung') or {}
        f = z.get('hinweisfrage') or {}
        print(f"{r['name']} #{(a.get('wiederholung') or 0) + 1}: Hinweise {p.get('ohne_nummer')}, "
              f"Fehler {f.get('fehler') or p.get('fehler')}, {f.get('dauer_s')} s, "
              f"Begründung: {p.get('begruendung')!r}")
PY
python3 "$O/begruendung.py" ~/ki_trockenlauf_kir0z/ki_mit/ergebnis.json | tee "$O/begruendung_kir0z.txt"
```

**2b, drei Wiederholungen an den sieben Runden von KI-R0.** Zuerst: Lotse
bereit?

```bash
source ~/ki_trockenlauf_ki0/umgebung_we1.bash; O=~/ki_trockenlauf_kir0z2
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > "$O/lotse_status.txt" 2>&1
grep -o '"bereit": [a-z]*' "$O/lotse_status.txt"
```

Fehlt `"bereit": true` (Ausnahme): Christopher genau einmal bitten: „Bitte
öffne auf dem KI-Rechner ‚Amadeus Lotse' und schreib ‚fertig', wenn das
Fenster offen ist.“ Danach die Zeilen noch einmal; sonst 2b auslassen,
berichten.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/ki_trockenlauf_ki0/umgebung_we1.bash
O=~/ki_trockenlauf_kir0z2; R=~/.local/share/amadeus/ki_erkundung/blickrunden
mkdir -p "$O/auswahl"; for r in "$R"/kir0_lauf*/; do r=${r%/}; ln -s "$r" "$O/auswahl/$(basename "$r")"; done
ls "$O/auswahl" | wc -l
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$O/auswahl" --ausgabe "$O/ki_wdh" \
  --ueber-ros --denken aus --zweitblick --wiederholungen 3 > "$O/ki_wdh.txt" 2>&1
echo "rc=$?" >> "$O/ki_wdh.txt"; tail -n 2 "$O/ki_wdh.txt"
python3 "$O/begruendung.py" "$O/ki_wdh/ergebnis.json" | tee "$O/begruendung_wdh.txt"
grep "Zweitblick:" "$O/ki_wdh.txt" | sort | uniq -c | tee "$O/zweitblick_zeilen.txt"
```

Erwartet: `7`, `rc=0`, 21 Zeilen in `begruendung_wdh.txt`.

## Abbruch

- Hängt das Werkzeug (keine neue Zeile über 5 Minuten): genau ein SIGINT an
  seine PID, kein zweites; berichten.

## Bericht

Datei `~/ki_erkundung_bericht_kir0z2.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen:

1. Stand (HEAD), `tests.txt`.
2. **`nachrechnen.txt` ganz.**
3. **`begruendung_kir0z.txt` ganz**; „bereit“; die letzten Zeilen von
   `ki_wdh.txt`; **`begruendung_wdh.txt` und `zweitblick_zeilen.txt` ganz.**
4. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

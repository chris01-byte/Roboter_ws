# Aktueller Auftrag der KI-Linie: KI-R0S – die still verworfenen Kanten (nur rechnen)

**Erteilt am 29.11.2026, abends** (Christopher: „ja schreibe das“, auf die
Frage, warum die Küchentür nicht erkannt wurde). Er wird aktiv, sobald der
Projektinhaber ihn übergibt. Er läuft auf dem **Jetson**, **ohne Stack, ohne
Sensoren, ohne Motoren, ohne KI-Rechner**, ohne Frage an Christopher.

**Warum es ihn gibt:** In KI-R0N standen Tür A (p2) und die Küchentür (p4,
p5) gar nicht im Protokoll der Vermessung, auch nicht als verworfen
([Archiv](archiv/20261129-kir0n-nachgerechnet/)). Die Vermessung verwarf
dort Kanten ohne Zeile: wenn jede Gegenkante zu schmal (unter 0,55 m) oder
zu breit war oder keine Gegenkante gefunden wurde. Neu gibt
`vermessung_pruefen.py --still` diese Kanten mit Grund aus. **An dem, was
angeboten wird, ändert sich nichts** (Tests: gleiches Angebot, gleiches
Protokoll mit und ohne Diagnose).

**Frage dieses Auftrags:** Warum bekamen Tür A und die Küchentür keine
Nummer?

| | |
|---|---|
| Plan | [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) 3.10 (ein Filter, der etwas verwirft, schreibt eine Zeile) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; neu nur `ki_erkundung/lotse/kandidaten.py` (Diagnose `stumm`, Vorgabe aus) und `werkzeuge/vermessung_pruefen.py` (`--still`) |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kir0s.md`: Tests; die ganze Ausgabe von `vermessung_pruefen.py --alle --still` für die sieben Runden von KI-R0 |
| Nicht-Ziele | kein Stack, keine Kamera, kein Motor, keine KI-Frage, keine Frage an Christopher; keine Code- oder Parameteränderung; keine Deutung im Bericht |
| Rückfall | Nichts Neues am Jetson außer `~/ki_trockenlauf_kir0s/`; ohne `--still` gibt das Werkzeug aus wie bisher |
| Bereich und Freigabe | nur Rechnen an gespeicherten Runden; keine Aktoren |

## Regeln

- **Nichts starten außer den Befehlen unten.** Kein `ros2 launch`, kein
  `topic pub`, kein `param set`, `lifecycle set` oder `service call`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push, kein
  Build; nichts in `~/roboter_ws`, an Umgebungsdateien, Releases oder an den
  gespeicherten Runden.
- **Keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht**; Wahl-Dateien nie anzeigen. Die Ausgabe von
  `vermessung_pruefen.py` enthält nur Maße einzelner Kanten und Lücken vom
  Roboter aus und darf in den Bericht.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`.

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/ki_erkundung/blickrunden/kir0_lauf* | wc -l
ls -d ~/ki_trockenlauf_kir0s 2>/dev/null && echo "KIR0S-ORDNER GIBT ES SCHON"
```

Erwartet: 7 Runden. Läuft ein Robotik-Stack: nichts beenden, nichts
starten, weiter (dieser Auftrag braucht keinen). Gibt es
`~/ki_trockenlauf_kir0s` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests, rechnen

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
O=~/ki_trockenlauf_kir0s; mkdir -p "$O"; R=~/.local/share/amadeus/ki_erkundung/blickrunden
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee "$O/tests.txt"
for r in "$R"/kir0_lauf*; do
  echo "=== $(basename "$r")"
  python3 ki_erkundung/werkzeuge/vermessung_pruefen.py --runden "$r" --alle --still 2>&1
done > "$O/vermessung.txt"; grep -c "^===" "$O/vermessung.txt"; grep -c "^Ohne Lücke" "$O/vermessung.txt"
```

Erwartet: Tests `0 failed` (hier in der Cloud ohne ROS 507 bestanden, 3
übersprungen), dann `7` und `7`. Schlagen Tests fehl: nicht rechnen,
berichten, Ende. Fehlt eine Runde oder bricht das Werkzeug ab: berichten,
mit den übrigen weiter.

## Abbruch

- Hängt das Werkzeug (keine neue Zeile über 5 Minuten): genau ein SIGINT an
  seine PID, kein zweites; berichten.

## Bericht

Datei `~/ki_erkundung_bericht_kir0s.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen:

1. Stand (HEAD), `tests.txt`, Zahl der Runden.
2. **`vermessung.txt` ganz.**
3. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

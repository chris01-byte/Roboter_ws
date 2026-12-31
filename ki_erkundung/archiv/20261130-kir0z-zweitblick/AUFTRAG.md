# Aktueller Auftrag der KI-Linie: KI-R0Z – der Zweitblick an den gespeicherten Runden (nur rechnen)

**Erteilt am 30.11.2026** (Christopher: „ja“ auf den Vorschlag, Laser und
Foto zusammenzubringen). Er wird aktiv, sobald der Projektinhaber ihn
übergibt. Er läuft auf dem **Jetson**, **ohne Stack, ohne Sensoren, ohne
Motoren**; die KI auf dem KI-Rechner wird an gespeicherten Runden gefragt
(das Lotsen-Fenster muss laufen). Keine Frage an Christopher außer der
Ausnahme „Lotse nicht bereit“.

**Warum es ihn gibt:** In KI-R0S Teil B fand die KI mit einem Zusatzfeld in
der ersten Frage drei von vier Türen ohne Nummer, aber ihre Einordnung der
Nummern wurde schlechter (16 statt 27 von 50 richtig). Der Laser allein
trennt eine Tür mit Schrank dahinter nicht von einer Lücke zwischen
Möbeln. Neu ist deshalb der **Zweitblick** (Schalter `--zweitblick`,
Vorgabe aus):
1. Die erste Frage bleibt Zeichen für Zeichen, wie sie ist.
2. Danach eine **eigene, kurze Frage**: Siehst du offene Türen ohne Nummer
   (Foto, Seite)?
3. **Nur in diesen Richtungen** misst die Vermessung noch einmal mit dem
   Baustein `tuer_belegt` (türbreite Lücke in einer geraden Wand, dahinter
   belegt).
4. Nur zu dort **neu** gefundenen Öffnungen eine **dritte Frage**: Was ist
   das (Tür, Nische, Möbel …)?
5. Wahl, Wahl-Datei und Fahrwerkzeug bekommen davon nichts. Neue Öffnungen
   sind nie wählbar.

**Frage dieses Auftrags:** Bleiben Wahl und Einordnung der ersten Frage
gleich, und bekommen die Türen ohne Nummer (Tür A, Küche, Schlafzimmer) mit
dem Zweitblick eine vermessene Öffnung, die die KI als Tür einordnet, ohne
dass an anderen Stellen falsche Türen entstehen?

| | |
|---|---|
| Plan | [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) 3.10; Konzept §8 „Neue Funktionen erst prüfen, dann einbinden“ |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; neu nur in `ki_erkundung/lotse/` (`ablauf.py`, `frage.py`, `antwort.py`) und der Schalter `--zweitblick` in `werkzeuge/trockenlauf.py` und `werkzeuge/ki_tuer_waehlen.py` |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kir0z.md`: Tests; je Runde die Wahl ohne und mit Schalter, die Hinweise der KI, die neu vermessenen Öffnungen mit Einordnung; beide Auswertungen |
| Nicht-Ziele | kein Stack, keine Kamera, kein Motor; KI-Fragen nur an gespeicherten Runden; keine Frage an Christopher außer der Ausnahme; keine Code- oder Parameteränderung; keine Deutung im Bericht |
| Rückfall | Nichts Neues am Jetson außer `~/ki_trockenlauf_kir0z/`; ohne `--zweitblick` arbeiten die Werkzeuge wie bisher |
| Bereich und Freigabe | nur Rechnen an gespeicherten Runden; keine Aktoren |

## Regeln

- **Nichts starten außer den Befehlen unten.** Kein `ros2 launch`, kein
  `topic pub`, kein `param set`, `lifecycle set` oder `service call`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push, kein
  Build; nichts in `~/roboter_ws`, an Umgebungsdateien, Releases oder an den
  gespeicherten Runden.
- **Keine Bilder, Scans, Karten, Koordinaten oder Adressen im Chat oder im
  Bericht**; Wahl-Dateien nie anzeigen. Die Zeilen „Zweitblick: …“ und
  „Tür ohne Nummer laut KI: …“ enthalten nur Maße vom Roboter aus und Arten
  und dürfen in den Bericht.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`.

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/.local/share/amadeus/ki_erkundung/blickrunden/kir0_lauf* | wc -l
ls -d ~/ki_trockenlauf_kir0z 2>/dev/null && echo "KIR0Z-ORDNER GIBT ES SCHON"
```

Erwartet: 7 Runden von KI-R0. Läuft ein Robotik-Stack: nichts beenden,
nichts starten, weiter (dieser Auftrag braucht keinen). Gibt es
`~/ki_trockenlauf_kir0z` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
O=~/ki_trockenlauf_kir0z; mkdir -p "$O"
( source /opt/ros/humble/setup.bash; env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 \
  python3 -m pytest -q -p no:cacheprovider ki_erkundung/tests 2>&1 | tail -3 ) | tee "$O/tests.txt"
```

Erwartet: `0 failed` (hier in der Cloud ohne ROS 526 bestanden, 3
übersprungen; mit ROS 545). Schlagen Tests fehl: nicht rechnen, berichten, Ende.

## Schritt 2 – Lotse bereit?

```bash
source ~/ki_trockenlauf_ki0/umgebung_we1.bash; O=~/ki_trockenlauf_kir0z
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > "$O/lotse_status.txt" 2>&1
grep -o '"bereit": [a-z]*' "$O/lotse_status.txt"
```

Fehlt `"bereit": true` (Ausnahme): Christopher genau einmal bitten: „Bitte
öffne auf dem KI-Rechner ‚Amadeus Lotse' und schreib ‚fertig', wenn das
Fenster offen ist.“ Danach die Zeilen noch einmal; sonst Schritt 3
auslassen, berichten, Ende.

## Schritt 3 – alle Runden ohne und mit Zweitblick

Dieselbe Auswahl wie in KI-R0S Teil B: alle Runden mit Angaben des Menschen
und die sieben Runden von KI-R0 (je Runde einige Sekunden, mit Zweitblick
etwas länger).

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/ki_trockenlauf_ki0/umgebung_we1.bash
O=~/ki_trockenlauf_kir0z; R=~/.local/share/amadeus/ki_erkundung/blickrunden
mkdir -p "$O/auswahl"
for r in "$R"/*/; do r=${r%/}; n=$(basename "$r")
  if [ -f "$r/wahrheit.json" ] || [[ "$n" == kir0_* ]]; then ln -s "$r" "$O/auswahl/$n"; fi
done; ls "$O/auswahl" | tee "$O/auswahl.txt" | wc -l
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$O/auswahl" --ausgabe "$O/ki_ohne" \
  --ueber-ros --denken aus > "$O/ki_ohne.txt" 2>&1; echo "rc=$?" >> "$O/ki_ohne.txt"
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$O/auswahl" --ausgabe "$O/ki_mit" \
  --ueber-ros --denken aus --zweitblick > "$O/ki_mit.txt" 2>&1; echo "rc=$?" >> "$O/ki_mit.txt"
tail -n 2 "$O/ki_ohne.txt" "$O/ki_mit.txt"; grep -c "Zweitblick: neu vermessen" "$O/ki_mit.txt"
```

Gegenüberstellung je Runde (nur Nummern, Arten und Maße vom Roboter aus):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kir0z
PYTHONPATH=ki_erkundung python3 - "$O/ki_ohne/ergebnis.json" "$O/ki_mit/ergebnis.json" <<'PY' | tee "$O/vergleich.txt"
import json, sys
from lotse.ablauf import zweitblick_zeilen
ohne, mit = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:])
def erste(r):
    a = (r.get('antworten') or [None])[0] or {}
    return a.get('pruefung') or {}, a
gleich = arten_gleich = 0
mit_je = {r['name']: r for r in mit['runden']}
for r in ohne['runden']:
    p_ohne, _ = erste(r)
    p_mit, a_mit = erste(mit_je.get(r['name'], {}))
    same = p_ohne.get('wahl') == p_mit.get('wahl') and p_ohne.get('gueltig') == p_mit.get('gueltig')
    gleich += same
    arten_gleich += p_ohne.get('arten') == p_mit.get('arten')
    print(f"## {r['name']}: Wahl ohne {p_ohne.get('wahl')} (gültig {p_ohne.get('gueltig')}), "
          f"mit {p_mit.get('wahl')} (gültig {p_mit.get('gueltig')}){'' if same else '  <- ANDERS'}")
    for z in zweitblick_zeilen(a_mit.get('zweitblick')):
        print('  ' + z)
print(f'Wahl gleich in {gleich}, Einordnung gleich in {arten_gleich} von {len(ohne["runden"])} Runden')
PY
R=~/.local/share/amadeus/ki_erkundung/blickrunden
for art in ohne mit; do
  python3 ki_erkundung/werkzeuge/trockenlauf_auswerten.py --ergebnis "$O/ki_$art/ergebnis.json" \
    --runden "$R" --bericht "$O/auswertung_$art.md" --json "$O/auswertung_$art.json" > /dev/null
done; cat "$O/auswertung_ohne.md" "$O/auswertung_mit.md"
```

## Abbruch

- Hängt das Werkzeug (keine neue Zeile über 5 Minuten): genau ein SIGINT an
  seine PID, kein zweites; berichten.

## Bericht

Datei `~/ki_erkundung_bericht_kir0z.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen:

1. Stand (HEAD), `tests.txt`, Zahl der Runden.
2. „bereit“, `auswahl.txt`, die letzten Zeilen von `ki_ohne.txt` und
   `ki_mit.txt`, die Zahl der neu vermessenen Öffnungen.
3. **`vergleich.txt` ganz**, `auswertung_ohne.md` und `auswertung_mit.md`
   ganz.
4. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

# Aktueller Auftrag der KI-Linie: KI-R0S – still verworfene Kanten und der Hinweis „Tür ohne Nummer“ (nur rechnen)

**Erteilt am 29.11.2026, abends** (Christopher: „ja schreibe das“, auf die
Frage, warum die Küchentür nicht erkannt wurde). Er wird aktiv, sobald der
Projektinhaber ihn übergibt. Er läuft auf dem **Jetson**, **ohne Stack, ohne
Sensoren, ohne Motoren**; Teil B fragt die KI auf dem KI-Rechner an
gespeicherten Runden (das Lotsen-Fenster muss laufen). Keine Frage an
Christopher außer der Ausnahme „Lotse nicht bereit“.

**Teil B, ergänzt am 29.11.2026, spät** (Christopher zum Hinweis „Tür ohne
Nummer“: „Das klingt gut das machen wir als nächstes“): Die KI darf mit dem
Schalter `--tuer-ohne-nummer` zusätzlich offene Türen nennen, an denen keine
Nummer steht (Foto und Seite). Das ist nur ein Hinweis, nie ein Fahrziel;
die Vermessung nennt, was sie dort sah. Teil B misst an allen gespeicherten
Runden mit Angaben des Menschen, ob die KI so die Türen ohne Nummer findet,
wie oft sie Türen sieht, die keine sind, und ob sich ihre Wahl durch das
neue Feld ändert. Ist Teil A schon gelaufen, nur Teil B ausführen.

**Stand 29.11.2026, abends: Teil A ist gelaufen** (ab 19:15 auf `6f50a0e`,
Ergebnis im STATUS unter „KI-R0S Teil A“). **Jetzt nur noch Teil B:**
Schritt 0, aus Schritt 1 nur die erste Zeile (`git pull`) und die Tests in
einen neuen Ordner `~/ki_trockenlauf_kir0s_b` (statt `~/ki_trockenlauf_kir0s`
überall in Teil B `O=~/ki_trockenlauf_kir0s_b`), dann Teil B; Bericht
`~/ki_erkundung_bericht_kir0s_b.md`.

**Warum es ihn gibt:** In KI-R0N standen Tür A (p2) und die Küchentür (p4,
p5) gar nicht im Protokoll der Vermessung, auch nicht als verworfen
([Archiv](archiv/20261129-kir0n-nachgerechnet/)). Die Vermessung verwarf
dort Kanten ohne Zeile: wenn jede Gegenkante zu schmal (unter 0,55 m) oder
zu breit war oder keine Gegenkante gefunden wurde. Neu gibt
`vermessung_pruefen.py --still` diese Kanten mit Grund aus. **An dem, was
angeboten wird, ändert sich nichts** (Tests: gleiches Angebot, gleiches
Protokoll mit und ohne Diagnose).

**Fragen dieses Auftrags:** (A) Warum bekamen Tür A und die Küchentür keine
Nummer? (B) Findet die KI mit dem neuen Feld die Türen ohne Nummer, ohne
dass sich ihre Wahl ändert?

| | |
|---|---|
| Plan | [RAUM_FUER_RAUM.md](RAUM_FUER_RAUM.md) 3.10 (ein Filter, der etwas verwirft, schreibt eine Zeile) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; neu nur `ki_erkundung/lotse/kandidaten.py` (Diagnose `stumm`, Vorgabe aus) und `werkzeuge/vermessung_pruefen.py` (`--still`) |
| Erwartetes Ergebnis | Bericht `~/ki_erkundung_bericht_kir0s.md`: Tests; die ganze Ausgabe von `vermessung_pruefen.py --alle --still` für die sieben Runden von KI-R0; Teil B: je Runde die Wahl der KI ohne und mit dem Schalter, ihre Hinweise mit der Erklärung der Vermessung, beide Auswertungen |
| Nicht-Ziele | kein Stack, keine Kamera, kein Motor; KI-Fragen nur an gespeicherten Runden; keine Frage an Christopher außer der Ausnahme; keine Code- oder Parameteränderung; keine Deutung im Bericht |
| Rückfall | Nichts Neues am Jetson außer `~/ki_trockenlauf_kir0s/`; ohne `--still` und ohne `--tuer-ohne-nummer` arbeiten die Werkzeuge wie bisher |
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

Erwartet: Tests `0 failed` (hier in der Cloud ohne ROS 516 bestanden, 3
übersprungen), dann `7` und `7`. Schlagen Tests fehl: nicht rechnen,
berichten, Ende. Fehlt eine Runde oder bricht das Werkzeug ab: berichten,
mit den übrigen weiter.

## Teil B – der Hinweis „Tür ohne Nummer“ an den gespeicherten Runden

Zuerst: Lotse bereit?

```bash
source ~/ki_trockenlauf_ki0/umgebung_we1.bash; O=~/ki_trockenlauf_kir0s
timeout 15 ros2 topic echo --once --full-length /ki_erkundung/lotse_status_json > "$O/lotse_status.txt" 2>&1
grep -o '"bereit": [a-z]*' "$O/lotse_status.txt"
```

Fehlt `"bereit": true` (Ausnahme): Christopher genau einmal bitten: „Bitte
öffne auf dem KI-Rechner ‚Amadeus Lotse' und schreib ‚fertig', wenn das
Fenster offen ist.“ Danach die Zeilen noch einmal; sonst Teil B auslassen,
berichten.

Dann alle Runden mit Angaben des Menschen und die sieben Runden von KI-R0
zweimal fragen, ohne und mit Schalter (dauert je Runde einige Sekunden):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/ki_trockenlauf_ki0/umgebung_we1.bash
O=~/ki_trockenlauf_kir0s; R=~/.local/share/amadeus/ki_erkundung/blickrunden
mkdir -p "$O/auswahl"
for r in "$R"/*/; do r=${r%/}; n=$(basename "$r")
  if [ -f "$r/wahrheit.json" ] || [[ "$n" == kir0_* ]]; then ln -s "$r" "$O/auswahl/$n"; fi
done; ls "$O/auswahl" | tee "$O/auswahl.txt" | wc -l
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$O/auswahl" --ausgabe "$O/ki_ohne" \
  --ueber-ros --denken aus > "$O/ki_ohne.txt" 2>&1; echo "rc=$?" >> "$O/ki_ohne.txt"
python3 ki_erkundung/werkzeuge/trockenlauf.py --runden "$O/auswahl" --ausgabe "$O/ki_mit" \
  --ueber-ros --denken aus --tuer-ohne-nummer > "$O/ki_mit.txt" 2>&1; echo "rc=$?" >> "$O/ki_mit.txt"
tail -n 2 "$O/ki_ohne.txt" "$O/ki_mit.txt"; grep -c "Tür ohne Nummer laut KI" "$O/ki_mit.txt"
```

Gegenüberstellung je Runde (nur Nummern, Arten und Maße vom Roboter aus):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/ki_trockenlauf_kir0s
PYTHONPATH=ki_erkundung python3 - "$O/ki_ohne/ergebnis.json" "$O/ki_mit/ergebnis.json" <<'PY' | tee "$O/vergleich.txt"
import json, sys
from lotse.ablauf import hinweis_text
ohne, mit = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:])
def erste(r):
    a = (r.get('antworten') or [None])[0]
    return (a or {}).get('pruefung') or {}, a or {}
gleich = 0
mit_je = {r['name']: r for r in mit['runden']}
for r in ohne['runden']:
    p_ohne, _ = erste(r)
    p_mit, a_mit = erste(mit_je.get(r['name'], {}))
    same = p_ohne.get('wahl') == p_mit.get('wahl') and p_ohne.get('gueltig') == p_mit.get('gueltig')
    gleich += same
    print(f"## {r['name']}: Wahl ohne {p_ohne.get('wahl')} (gültig {p_ohne.get('gueltig')}), "
          f"mit {p_mit.get('wahl')} (gültig {p_mit.get('gueltig')}){'' if same else '  <- ANDERS'}")
    for h in a_mit.get('ohne_nummer') or []:
        print('  ' + hinweis_text(h))
print(f'Wahl gleich in {gleich} von {len(ohne["runden"])} Runden')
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

Datei `~/ki_erkundung_bericht_kir0s.md`, ohne Bilder, Scans, Karten,
Koordinaten und Adressen:

1. Stand (HEAD), `tests.txt`, Zahl der Runden.
2. **`vermessung.txt` ganz.**
3. Teil B: „bereit“, `auswahl.txt`, die letzten Zeilen von `ki_ohne.txt` und
   `ki_mit.txt`, die Zahl der Hinweise, **`vergleich.txt` ganz**,
   `auswertung_ohne.md` und `auswertung_mit.md` ganz.
4. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

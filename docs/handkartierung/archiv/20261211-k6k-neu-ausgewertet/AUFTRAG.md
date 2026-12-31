# Aktueller Auftrag der Handkartierung: K-6k – Aufzeichnung von K-6j neu auswerten (ohne Antrieb) – ausgeführt am 11.12.2026, archiviert

**Festgehalten am 11.12.2026.** Er wird aktiv, sobald der Projektinhaber
ihn übergibt. Er läuft auf dem **Jetson**, **ohne Antrieb und ohne Start**:
kein Robotik-Stack, kein ROS-Knoten am Roboter, keine Fahrt, kein Build,
keine Nachricht an Christopher außer dem Ende. Er rechnet nur die
vorhandene Aufzeichnung aus K-6j (`$SH_PR/k6j/aufz/`) mit der erweiterten
Auswertung neu. Wo Amadeus steht und ob sein Not-Halt gedrückt ist, spielt
dafür keine Rolle.

**Warum es ihn gibt:** In K-6j
([Archiv](archiv/20261211-k6j-regler-und-antrieb/)) fuhr Amadeus erstmals
selbst durch die ganze Wohnung. Auf dem Rückweg blieb er an der Küchentür
stehen; danach wurde er von Hand versetzt, die Software bemerkte das nicht,
und jeder Auftrag endete mit „Weg versperrt“. Die Ursachen sind im Code
geprüft, aber vier Dinge sind nicht gemessen. Die Auswertung („Stand der
Auswertung raumfahrt_messung 4“, `tools/kartierung/raumfahrt_messung.py`)
liest sie aus der vorhandenen Aufzeichnung, nur mit Zahlen:

1. **Wie stand Amadeus an der Küchentür?** Je Fahrt die Abstände der
   Laserpunkte zur gepolsterten Kontur (links, rechts, voraus, mit Ort),
   Punkte in Kontur, Saum und Haltebereich, der engste Durchgang.
2. **Wie gut passt der Laser zur Karte, und ab wann nicht mehr?** Die
   Wandtrefferquote je Fahrt und je Pause. Sie zeigt, ob eine laufende
   Prüfung der Lage mit der Grenze des Starts in guten Fahrten ruhig bliebe
   und das Versetzen bemerkt hätte.
3. **Wie weit wurde Amadeus versetzt, und hätte er sich dort
   wiedergefunden?** Am Ende jeder Pause dieselbe globale Suche wie beim
   Start; dazu Bewegung ohne Fahrbefehl und die Zeilen des Wächters.
4. **War die Kostenkarte bei „kein Weg“ wirklich zu?** Zu jedem „kein Weg“
   das Kostenkartenbild davor und danach, und zu welcher Fahrt die Fehler
   des Planers gehören.

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitt 2.22) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; die Auswertung (`raumfahrt_messung.py` und ihr Test) unverändert seit `c8c0385`; Aufzeichnung `$SH_PR/k6j/aufz/` aus K-6j (mit `k6j.env`, Release `k6j-20261211_1436`). Der Branch kann darüber hinaus schon Commits für die nächsten Pakete enthalten (auch unter `src/` und `tools/simulation/`); sie werden in K-6k weder gebaut noch gestartet und ändern am Jetson nichts, solange niemand baut |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6k.md` mit der ganzen neuen Auswertung |
| Nicht-Ziele | kein Start, kein Build, keine Fahrt, kein ROS-Knoten am Roboter; die Aufzeichnung nicht öffnen, kopieren, anzeigen, ändern oder löschen (nur `auswerten`); keine Änderung an Code, Parametern, `k6j.env`, Release oder den Dateien aus K-6j (die alte `messung.txt` bleibt) |
| Rückfall | Neu am Jetson nur `$SH_PR/k6j/messung4*` und der Bericht; löschen genügt |

## Regeln

- **Nur die Befehle unten**, jeder Block in einer neuen Shell mit dem
  abgedruckten Anfang; Zeitlimit je Block 600000 ms.
- Kein `ros2 launch`, kein Start eines Werkzeugs außer den Tests und
  `raumfahrt_messung.py auswerten`; kein Signal an irgendeinen Prozess.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht**; aus der Aufzeichnung nur, was `auswerten` ausgibt. Die Datei
  `messung4.json` bleibt am Jetson und kommt nicht in den Bericht.
- Läuft am Jetson ein Robotik-Stack oder ein anderer Agent: nichts beenden,
  nichts starten, berichten, Ende.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
source ~/roboter_worktrees/k6j.env; ls -d "$SH_PR/k6j/aufz" "$SH_PR/k6j/aufz/metadata.yaml"
grep -c '"ende"' "$SH_PR/k6j/aufz-aufzeichnung.json"; ls "$SH_PR/k6j" | grep -c '^messung4'
df -BG --output=avail "$SH_PR" | tail -n 1
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0), beide Pfade vorhanden,
`1`, `0`, mindestens 2 GB frei. Sonst: berichten, Ende.

## Schritt 1 – Stand holen

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
grep -c 'Stand der Auswertung raumfahrt_messung 4' tools/kartierung/raumfahrt_messung.py
echo "Auswertung seit c8c0385: $(git diff --stat c8c0385 HEAD -- tools/kartierung/raumfahrt_messung.py tools/kartierung/test_raumfahrt_messung.py | wc -l) Zeilen"
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, eine Zahl ab `1` und „Auswertung seit c8c0385: 0 Zeilen“.
Sonst: berichten, Ende.

Der Branch kann seit diesem Auftrag weitere Commits enthalten (Simulation
und die nächsten Pakete, auch unter `src/`). Das ist für K-6k ohne Belang:
Dieser Auftrag baut nichts und startet nichts; am Jetson läuft weiter der
Build von K-6j, und die Auswertung rechnet mit `k6j.env`. **Nicht bauen.**

## Schritt 2 – Tests

```bash
source ~/roboter_worktrees/k6j.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_raumfahrt_messung.py 2>&1 | tail -3 | tee "$SH_PR/k6j/messung4_tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 99 bestanden, 1
übersprungen). Die Tests bauen kleine Aufzeichnungen in einem
Temp-Verzeichnis und starten keinen ROS-Knoten. Schlägt etwas fehl:
Ausgabe ganz in den Bericht, Ende.

## Schritt 3 – Auswerten

Im Hintergrund starten (die Auswertung von K-6j dauerte wenige Minuten; neu
dazu kommen bis zu 32 globale Suchen von je einigen Sekunden):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung4.json" \
  > "$D/messung4_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung4.pid"; echo "Auswertung PID $(cat "$D/messung4.pid")"
```

Dann abfragen, bis sie fertig ist (den Block höchstens viermal; kein
zweiter Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
Q=$(cat "$D/messung4.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung4_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung4.txt"; fi
```

Erwartet: Die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung
4“. In jedem Block „Fahrt N“ stehen am Ende die neuen Zeilen
„Laserpunkte zur gepolsterten Kontur (Auswertung 4 …“, „Während der
Fahrt: …“, „Wandtrefferquote …“ und „Log der Fahrt: …“; bei Fahrten mit
„kein Weg“ zusätzlich „Kein Weg (N-mal) gegen das Kostenkartenbild …“.
Danach der Abschnitt „Zwischen den Fahrten (Auswertung 4; ohne Mission):“
mit je einer Zeile je Pause und darunter „Vollscan-Suche wie beim Start,
am Ende der Pause: …“, dann „Wächter (localization_guard) im Log: N
Zeile(n)“. Steht bei der Vollscan-Suche „nicht berechnet (robot_navigation
nicht geladen)“ oder am Ende „FEHLER in der Auswertung 4 …“: so in den
Bericht, nicht wiederholen. Endet die Auswertung mit einem Fehler
(Traceback): Ausgabe ganz in den Bericht. Läuft sie nach vier Abfragen
noch: berichten (kein Signal).

## Bericht

Datei `~/handkartierung_bericht_k6k.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 2 (Ausgaben).
2. **`messung4.txt` ganz**, auch die Befehlskette je Fahrt.
3. Alles, was nicht lief oder abwich.

Keine eigene Deutung der Ursache nötig.

## Ende

Kein Commit, kein Push. An Christopher nur: „K-6k fertig, Bericht unter
~/handkartierung_bericht_k6k.md.“

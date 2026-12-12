# Aktueller Auftrag der Handkartierung: K-6g – Aufzeichnung von K-6f neu auswerten (ohne Antrieb) – ausgeführt am 11.12.2026, archiviert

**Festgehalten am 11.12.2026.** Er wird aktiv, sobald der Projektinhaber
ihn übergibt. Er läuft auf dem **Jetson**, **ohne Antrieb und ohne Start**:
Kein Robotik-Stack, kein ROS-Knoten am Roboter, keine Fahrt, keine
Nachricht an Christopher außer dem Ende. Er rechnet nur die vorhandene
Aufzeichnung aus K-6f (`$SH_PR/k6f/aufz/`) mit der erweiterten Auswertung
neu.

**Warum es ihn gibt:** In K-6f ([Archiv](archiv/20261211-k6f-messfahrt/))
drehte sich Amadeus im Labor 1253° auf gut 2 m, 66 % der Zeit auf der
Stelle, obwohl es **keine einzige Neuplanung** gab; der Zielpunkt des
Reglers lag 40 % der Zeit hinter ihm. Die Ursache liegt beim Folgen des
Wegs. Die erweiterte Auswertung (`tools/kartierung/raumfahrt_messung.py`,
„Stand der Auswertung raumfahrt_messung 2“) zeigt zusätzlich, nur mit
Zahlen: die Form des Wegs und seinen Abstand zu Hindernissen, wie weit
Amadeus vom Weg abkam, je Drehphase den Zielpunkt vorher und zu Beginn und
die Richtung des Wegs zum Blick, das Drehen nach Abstand zum Ziel, ob er
zum Zielpunkt hin dreht, ob die Drehrate der Odometrie zur Lage passt, und
den Takt des Reglers.

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (Abschnitte 2.16, 2.17) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; unter `src/` gleich `2787c2b`; Aufzeichnung `$SH_PR/k6f/aufz/` aus K-6f (mit `k6e.env`) |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6g.md` mit der ganzen neuen Auswertung |
| Nicht-Ziele | kein Start, kein Build, keine Fahrt, kein ROS-Knoten am Roboter; die Aufzeichnung nicht öffnen, kopieren, anzeigen, ändern oder löschen (nur `auswerten`); keine Änderung an Code, Parametern, `k6e.env`, Release oder den Dateien aus K-6f (die alte `messung.txt` bleibt) |
| Rückfall | Neu am Jetson nur `$SH_PR/k6f/messung2*` und der Bericht; löschen genügt |

## Regeln

- **Nur die Befehle unten**, jeder Block in einer neuen Shell mit dem
  abgedruckten Anfang; Zeitlimit je Block 600000 ms.
- Kein `ros2 launch`, kein Start eines Werkzeugs außer den Tests und
  `raumfahrt_messung.py auswerten`; kein Signal an irgendeinen Prozess.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht**; aus der Aufzeichnung nur, was `auswerten` ausgibt.
- Läuft am Jetson ein Robotik-Stack oder ein anderer Agent: nichts beenden,
  nichts starten, berichten, Ende.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
source ~/roboter_worktrees/k6e.env; ls -d "$SH_PR/k6f/aufz" "$SH_PR/k6f/aufz/metadata.yaml"
grep -c '"ende"' "$SH_PR/k6f/aufz-aufzeichnung.json"; ls "$SH_PR/k6f" | grep -c '^messung2' 
```

Erwartet: „Keine Amadeus-Knoten aktiv.“ (exit=0), beide Pfade vorhanden,
`1`, `0`. Sonst: berichten, Ende.

## Schritt 1 – Stand holen

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
head -n 1 docs/handkartierung/AUFTRAG.md
echo "src seit K-6f: $(git diff --stat 2787c2b HEAD -- src/ | wc -l) Zeilen"
git diff --stat 2787c2b HEAD -- tools/kartierung/ | tail -n 4
```

Erwartet: `git status` leer, `pull` ohne Fehler, die Überschrift dieses
Auftrags, „src seit K-6f: 0 Zeilen“ und unter `tools/kartierung/` genau
`README.md`, `raumfahrt_messung.py`, `test_raumfahrt_messung.py`. Sonst:
berichten, Ende.

## Schritt 2 – Tests

```bash
source ~/roboter_worktrees/k6e.env && cd "$SH_SRC" && \
env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q -p no:cacheprovider \
  tools/kartierung/test_raumfahrt_messung.py 2>&1 | tail -3 | tee "$SH_PR/k6f/messung2_tests.txt"
```

Erwartet: keine Fehlschläge (in der Cloud unter Jazzy: 51 bestanden, 1
übersprungen). Sonst: Ausgabe ganz in den Bericht, Ende.

## Schritt 3 – Auswerten

Im Hintergrund starten (die Auswertung von K-6f dauerte wenige Minuten):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6f"
nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung2.json" \
  > "$D/messung2_roh.txt" 2>&1 < /dev/null &
echo $! > "$D/messung2.pid"; echo "Auswertung PID $(cat "$D/messung2.pid")"
```

Dann abfragen, bis sie fertig ist (den Block höchstens viermal; kein
zweiter Start):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6f"
Q=$(cat "$D/messung2.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
  grep -v "^\[" "$D/messung2_roh.txt" | sed "s|$HOME|~|g" | tee "$D/messung2.txt"; fi
```

Erwartet: die erste Zeile endet mit „Stand der Auswertung raumfahrt_messung
2“; im Block „Fahrt 1“ stehen die neuen Zeilen „Takt des Reglers“, „Form
des Wegs“, „Bahn“, „Drehen auf der Stelle nach Abstand zum Ziel“, „Blick
mehr als 90° gegen die Richtung des Wegs“, „Drehphasen auf der Stelle“ mit
„Phase 1: …“ usw., „Beim Drehen auf der Stelle … dreht Amadeus zum
Zielpunkt hin“ und „Drehrate der Odometrie (/odom) gegen die Lage“. Endet
die Auswertung mit einem Fehler (Traceback): Ausgabe ganz in den Bericht.
Läuft sie nach vier Abfragen noch: berichten (kein Signal).

## Bericht

Datei `~/handkartierung_bericht_k6g.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritte 0 bis 2 (Ausgaben).
2. **`messung2.txt` ganz.**
3. Alles, was nicht lief oder abwich.

Keine eigene Deutung der Ursache nötig.

## Ende

Kein Commit, kein Push. An Christopher nur: „K-6g fertig, Bericht unter
~/handkartierung_bericht_k6g.md.“

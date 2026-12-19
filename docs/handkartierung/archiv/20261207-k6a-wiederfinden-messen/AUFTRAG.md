# Aktueller Auftrag der Handkartierung: K-6a – Wiederfinden auf der Wohnungskarte messen (ohne Antrieb)

**Erteilt am 07.12.2026** (Christopher: „Die Karte sieht gut aus, wir können
weitermachen!“). Er wird aktiv, sobald der Projektinhaber ihn übergibt. Er
läuft auf dem **Jetson**, **ohne Antrieb**: Es laufen nur der Laser und
„Karte ansehen“ (Kartenserver, Kartenspeicher, Raumspeicher). Kein
Antriebsknoten, keine Fahrbefehle, kein SLAM, kein AMCL, kein Nav2.
**Amadeus fährt nicht**; Christopher schiebt ihn bei gedrücktem Not-Halt von
Stelle zu Stelle.

**Warum es ihn gibt:** Die nächste Stufe K-6 heißt: Amadeus findet sich auf
der gespeicherten Karte wieder und fährt selbst in einen benannten Raum. Das
größte Risiko ist das Wiederfinden: Der einzige Versuch mit berichtigtem
Laser auf einer Wohnungskarte (28.08.2026) wurde als mehrdeutig abgelehnt.
Bevor irgendetwas nach Karte fährt, wird deshalb gemessen, ob sich Amadeus
auf der Karte vom 07.12. in jedem Raum eindeutig wiederfindet, und ob die
Räume Fahrziele haben. Gebaut: `src/robot_bringup/launch/wiederfinden_messen.launch.py`,
`tools/kartierung/start_karte_ansehen.sh --laser`,
`tools/kartierung/wiederfinden_messen.py` (nur lesen, derselbe Abgleich und
dieselben Grenzen wie die automatische Initialisierung; gibt keine
Koordinaten aus, nur den Raum des besten Treffers und Gütewerte),
`tools/kartierung/wiederfinden_messen_probe.py`.

**Fragen dieses Auftrags:**
1. Läuft die Probe unter Humble?
2. Würde die Initialisierung an zwei Stellen je Raum freigeben (bis zu 5
   Versuche, zwei einige Treffer, wie `global_scan_localizer`), liegt der
   Treffer im richtigen Raum, und lag kein angenommener Treffer in einem
   anderen Raum? Wo nicht, mit welchen Werten?
3. Wie lange dauert eine Suche auf dem Jetson?
4. Welche Räume haben ein Fahrziel, liegt es im eigenen Raum, und ist um es
   genug Platz (Roboterradius 0,28 m)?

| | |
|---|---|
| Plan | [KONZEPT.md](KONZEPT.md) Stufe K-6 (erster, motorloser Teil), MASTERPLAN §11 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; Release `kif8-20261123_2138` über `~/roboter_worktrees/kif8.env`; Karte `wohnung/20261207T140133130753Z-2a35c5c2672e` mit sechs Räumen |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k6a.md` |
| Nicht-Ziele | kein Antrieb, keine Fahrt, kein Nav2, kein AMCL, kein `/initialpose`, kein Build, keine Änderung an Code, Releases, Umgebungsdateien, Kartenfassungen oder Räumen |
| Rückfall | Neu am Jetson: `~/handkartierung_k6a/` und der Bericht; sonst nichts |
| Bereich und Freigabe | ohne Aktoren (nur Laser und Kartenserver; LAB-1 §3, rein lesend). Christopher schiebt Amadeus bei gedrücktem Not-Halt. Keine Fahrfreigabe |

## Regeln

- **Nur die Befehle unten.** Kein `base_hardware`, kein `--mit-antrieb`,
  kein App-Betrieb mit Antrieb, kein Nav2, kein `colcon`, kein
  `systemctl start/stop`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push; nichts an
  `~/roboter_ws`, Releases, Umgebungsdateien, Kartenfassungen oder Räumen
  ändern.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen, Gütewerte, Zeiten und Abstände dürfen hinein (das
  Werkzeug gibt nur solche aus).
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe.
- Starts nur im Hintergrund ohne Terminal (`nohup … < /dev/null &`), wie
  unten.
- An Christopher nur die Nachrichten A bis D und je Stelle die kurze Antwort
  aus Schritt 5.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/handkartierung_k6a 2>/dev/null && echo "K6A-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Gibt es
`~/handkartierung_k6a` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests (kein Build)

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
D=~/handkartierung_k6a; mkdir -p "$D"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_REL" | sed "s|$HOME|~|"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
python3 -c "import scipy; print('scipy', scipy.__version__)"
python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_karte_ansehen_pruefen.py \
  tools/kartierung/test_kartiersitzung.py tools/kartierung/test_kartierdienst.py \
  tools/kartierung/test_wiederfinden_messen.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py 2>&1 | tail -3 | tee "$D/tests.txt"
bash tools/kartierung/start_karte_ansehen.sh --liste | grep '^wohnung/2026120' | tee "$D/liste.txt"
```

Erwartet: `rc=0`, `SH_REL` endet auf `kif8-20261123_2138`, „Nichts läuft.“
mit `laeuft=0`, scipy vorhanden, Tests `112 passed` (in der Cloud), in der
Liste `wohnung/20261207T140133130753Z-2a35c5c2672e … 6 Räume`. Weicht etwas
ab: berichten, Ende.

## Schritt 2 – Probe, abgeschirmt (keine echten Daten, kein Gerät)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k6a
timeout --foreground 600 python3 tools/kartierung/wiederfinden_messen_probe.py 2>&1 | grep -v '^\[WARN\]' \
  | sed "s|$HOME|~|g" | tee "$D/probe.txt" | tail -n 12; echo "rc=${PIPESTATUS[0]}"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
```

Erwartet: letzte Zeile „ERGEBNIS: wie erwartet“, `rc=0`, danach „Nichts
läuft.“ Sonst: berichten (Datei ganz), Ende.

## Schritt 3 – Vorbereitung bei Christopher (Nachricht A)

**A:** „Heute fährt Amadeus nicht. Wir messen nur, ob er sich auf der neuen
Wohnungskarte wiederfindet. Bitte:
1. Den Not-Halt am Roboter drücken (der Antrieb bleibt ohne Strom, so kannst
   du Amadeus schieben).
2. Die Türen so stellen wie beim Kartieren am 07.12. (offen, wo du
   durchgefahren bist).
3. Amadeus in den Laborraum schieben, etwa in die Mitte, und dort stehen
   lassen.
Schreib ‚bereit‘, wenn er dort steht.“

## Schritt 4 – Karte mit Laser starten, Fahrziele prüfen

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k6a
K=wohnung/20261207T140133130753Z-2a35c5c2672e
nohup env --default-signal=INT bash tools/kartierung/start_karte_ansehen.sh --laser "$K" \
  "$D/messen.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/messen.pid"; cat "$D/messen.pid"; sleep 25
sed "s|$HOME|~|g" "$D/start.txt" | grep -E "^Fassung|^Größe|^Fingerabdruck|^Räume|^Start|^PID|ABBRUCH"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft | tee "$D/laeuft.txt"
grep -E "\[ERROR\]|Traceback" "$D/messen.log" | sed "s|$HOME|~|g" | cut -c1-200 | head -n 10
python3 tools/kartierung/wiederfinden_messen.py --fahrziele | tee "$D/fahrziele.txt"; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: „Fingerabdruck: 2a35c5c2672e – der Kartenserver veröffentlicht
genau diese Fassung.“, „Räume: 6 (…)“, „Start „Karte ansehen“ mit Laser …“
und „PID …“; `--laeuft` nennt den Start `wiederfinden_messen`, den Laser
(`ldlidar_stl_ros2`), `tf2_ros`, `amadeus_lidar_bringup`, Kartenserver,
Kartenspeicher, Raumspeicher, rosbridge – **kein** `base_hardware`; keine
Fehlerzeile. `fahrziele.txt`: erste Zeile mit „Karte 395 × 436 Zellen,
Raster 3,0 cm“, gleichem Fingerabdruck bei Kartenspeicher und Raumspeicher,
„bearbeitbar True“ und den sechs Räumen; danach je Raum eine Zeile (Fahrziel
ja/nein, im eigenen Raum, Abstand). Bricht der Start ab oder fehlen Daten
(`DATEN FEHLEN`): Schritt 6, berichten, Ende.

## Schritt 5 – Messrunde (Nachricht B, dann je Stelle)

**B:** „Jetzt die Messrunde, zwei Stellen je Raum, zwölf Stellen insgesamt.
Für jede Stelle: Amadeus dorthin schieben, ganz loslassen, dich direkt
hinter ihn stellen (dort verdeckt sein Mast den Laser) oder aus dem Raum
gehen, nicht neben oder vor ihm stehen, und mir schreiben, wo er steht,
z. B. ‚Labor Mitte‘. Ich messe bis zu etwa einer Minute; bitte so lange
nicht bewegen. Dann schreibe ich ‚gemessen, weiter‘. Die Stellen:
1. Labor Mitte (dort steht er schon), 2. Labor nahe der Tür,
3. Flur an einem Ende, 4. Flur am anderen Ende,
5. Wohnzimmer Mitte, 6. Wohnzimmer in einer Ecke (etwa 1 m von den Wänden;
   näher als etwa 40 cm an Wand oder Möbeln findet die Suche keinen Platz),
7. Schlafzimmer Mitte, 8. Schlafzimmer nahe der Tür,
9. Küche Mitte, 10. Küche nahe der Tür,
11. Bad Mitte, 12. Bad nahe der Tür.
Wenn eine Stelle nicht geht (zu eng): überspringen und es mir schreiben.“

Je Stelle, nach Christophers Nachricht (RAUM ist der Raumname aus seiner
Nachricht, so wie die Räume im Raumspeicher heißen: Labor, Flur, Wohnzimmer,
Schlafzimmer, Küche, Bad; N die laufende Nummer):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k6a
N=1; RAUM=Labor
{ echo "== Stelle $N, laut Christopher: <seine Worte>"; date +%H:%M:%S
  python3 tools/kartierung/wiederfinden_messen.py --raum "$RAUM"; echo "rc=$?"; } 2>&1 \
  | grep -v '^\[WARN\]' | tee -a "$D/messung.txt"
```

Danach Christopher: „gemessen, weiter“. Kommt `DATEN FEHLEN`: einmal
wiederholen, sonst vermerken und weiter. Jede Ausgabe gehört ganz in
`messung.txt`; nichts anderes rechnen oder ausgeben.

## Schritt 6 – Ende (Nachricht C)

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k6a
P=$(cat "$D/messen.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*wiederfinden_messen.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 30
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/messen.log")"; done
echo "Traceback: $(grep -c Traceback "$D/messen.log")  ERROR: $(grep -c '\[ERROR\]' "$D/messen.log")"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: kein
weiteres Signal; `--laeuft` alle 15 s wiederholen, bis 90 s nach dem SIGINT;
bleibt etwas übrig: berichten, Ende.

**C:** „Fertig, danke. Amadeus kann stehen bleiben; der Not-Halt darf
gedrückt bleiben.“

## Bericht

Datei `~/handkartierung_bericht_k6a.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritt 0, `tests.txt`, `liste.txt`, scipy-Fassung.
2. **`probe.txt` ganz.**
3. Christophers Antwort auf A; aus `start.txt` die Zeilen von Schritt 4,
   `laeuft.txt`, Fehlerzeilen, **`fahrziele.txt` ganz**.
4. **`messung.txt` ganz** (mit Christophers Worten je Stelle).
5. Eine Tabelle: Stelle, Raum laut Christopher, Freigabe bei Versuch (oder
   keine), Raum laut Karte, Ergebnis (EINDEUTIG / NICHT EINDEUTIG und
   Grund), Score, Wandtreffer und Abstand zum Zweitbesten des letzten
   Versuchs, Suchzeiten. Nur Werte aus `messung.txt`, keine Deutung.
6. Schritt 6: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Traceback, ERROR.
7. Alles, was nicht lief oder abwich, und jede Meldung Christophers außer
   der Reihe.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

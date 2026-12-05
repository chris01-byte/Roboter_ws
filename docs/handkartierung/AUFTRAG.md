# Aktueller Auftrag der Handkartierung: K-2b – Kartiersitzung ohne Antrieb: Karte in der App, speichern, bereitstellen, Raum über einen Neustart, Funkabriss

**Erteilt am 05.12.2026** (Christopher: „ja baue sie so wie du vorgeschlagen
hast!“ auf den Vorschlag, die Kartierfahrt zu bauen, zuerst am Jetson ohne
Fahrt zu prüfen und erst danach mit eigener Freigabe im Laborraum zu
fahren). Er wird aktiv, sobald der Projektinhaber ihn übergibt. Er läuft auf
dem **Jetson**, **ohne Antrieb**: Der Antrieb wird nicht bestromt, die
Radsensoren werden nur gelesen. **Amadeus fährt nicht.** Ohne
Nahbereichssensoren, ohne Kamera, ohne Build.

**Warum es ihn gibt:** K-2a zeigte, dass Karte → App → Räume am Jetson
läuft; die Augustkarte taugt laut Christopher nicht. Die Wohnung wird neu von
Hand kartiert. Dafür ist die Kartiersitzung gebaut (K-1 Teil B):
`src/robot_bringup/launch/kartiersitzung.launch.py`,
`src/robot_bringup/config/slam_toolbox_handkartierung.yaml` (3 cm),
`tools/kartierung/start_kartiersitzung.sh`, `tools/kartierung/kartiersitzung.py`,
`tools/kartierung/kartiersitzung_probe.py`. Vor der ersten Fahrt (K-3) läuft
alles einmal ohne Fahrt am Jetson. Laser, Kreisel, Radsensoren, EKF und
`slam_toolbox` kommen unverändert aus dem Release `kif8-20261123_2138`
(`slam_lidar_hwt601.launch.py`), die Fernbedienung unverändert
(`teleop_joy.launch.py`, `teleop_joy.yaml`).

**Fragen dieses Auftrags:**
1. Läuft die Kette mit echtem `slam_toolbox` unter Humble (Probe)?
2. Startet die Sitzung ohne Antrieb sauber, und meldet `--zustand` BEREIT
   (Fernbedienung als einzige Quelle, kein Empfänger der Fahrbefehle, Kreisel
   bereit, Laser, Lage, Karte 3 cm von `slam_toolbox`)? Wie lange braucht der
   Kreisel?
3. Zeigt die App die Karte, und speichert „Karte für Räume speichern“ sie?
4. Hören die Fahrbefehle auf, wenn die Fernbedienung bei gedrückter Taste
   ausgeschaltet wird (Funkabriss)?
5. Lässt sich die gespeicherte Fassung bereitstellen, ein Raum anlegen, und
   ist er nach einem Neustart noch da (an einer echten Karte)?

| | |
|---|---|
| Plan | MASTERPLAN §11, [KONZEPT.md](KONZEPT.md) Stufe K-2 (zweiter Teil) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; Release `kif8-20261123_2138` über `~/roboter_worktrees/kif8.env` |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k2b.md` |
| Nicht-Ziele | kein Antrieb (nie `--mit-antrieb`), keine Fahrt, kein Nav2, kein Build, keine Änderung an Code, Releases, Umgebungsdateien oder vorhandenen Kartenfassungen |
| Rückfall | Neu am Jetson: `~/handkartierung_k2b/`, der Bericht, eine neue Kartenfassung `wohnung/…` (Laborkarte von einem Standpunkt) mit dem Raum „Test“ (Raum in der App löschbar); Bluetooth eingeschaltet (vorher aus: `bluetoothctl power off` stellt es wieder her) |
| Bereich und Freigabe | ohne Aktoren; die Handgriffe von Christopher (DualShock, App) sind Zweck des Auftrags. Keine Fahrfreigabe |

## Regeln

- **Nur die Befehle unten.** Nie `--mit-antrieb`, kein `base_hardware` von
  Hand, kein Nav2, kein `colcon`, kein `systemctl start/stop`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push; nichts an
  `~/roboter_ws`, Releases, Umgebungsdateien oder vorhandenen Kartenfassungen
  ändern.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen und Zahlen (Größe, Fläche, Raten, Revision) dürfen
  hinein.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe.
- Starts nur im Hintergrund ohne Terminal (`nohup … < /dev/null &`), wie
  unten.
- An Christopher nur die vier Nachrichten unten (A bis D).

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/handkartierung_k2b 2>/dev/null && echo "K2B-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Gibt es
`~/handkartierung_k2b` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests (kein Build)

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
D=~/handkartierung_k2b; mkdir -p "$D"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_REL" | sed "s|$HOME|~|"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_karte_ansehen_pruefen.py \
  tools/kartierung/test_kartiersitzung.py src/robot_bringup/test/test_handkartierung_launch_contract.py \
  2>&1 | tail -3 | tee "$D/tests.txt"
```

Erwartet: `rc=0`, `SH_REL` endet auf `kif8-20261123_2138`, „Nichts läuft.“
mit `laeuft=0`, Tests `0 failed` (in der Cloud 53 bestanden). Weicht etwas
ab: berichten, Ende.

## Schritt 2 – Proben, abgeschirmt (keine echten Daten, kein Gerät)

Eigene Domäne, nur lokal, eigenes temporäres Heimatverzeichnis, ohne App,
ohne Antrieb, gespielte Geräte (Einzelheiten im Kopf der beiden Dateien).
Die erste dauert etwa vier Minuten, die zweite etwa eine.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
timeout --foreground 1200 python3 tools/kartierung/kartiersitzung_probe.py 2>&1 | grep -v '^\[WARN\]' \
  | sed "s|$HOME|~|g" | tee "$D/probe.txt" | tail -n 40; echo "rc=${PIPESTATUS[0]}"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
timeout --foreground 300 python3 tools/kartierung/karte_ansehen_probe.py 2>&1 | grep -v '^\[WARN\]' \
  | sed "s|$HOME|~|g" | tee "$D/probe_a.txt" | tail -n 12; echo "rc=${PIPESTATUS[0]}"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
```

Erwartet: beide Male letzte Zeile „ERGEBNIS: wie erwartet“, `rc=0`, danach
„Nichts läuft.“ Sonst: nicht weiter, berichten (mit beiden Dateien ganz),
Ende.

## Schritt 3 – Fernbedienung verbinden (Nachricht A)

```bash
bluetoothctl show | grep -E "Powered|Pairable" | tee "$D/bluetooth.txt"
```

Steht `Powered: no`: `bluetoothctl power on`, dann noch einmal
`bluetoothctl show | grep Powered`. Dann Christopher schreiben:

**A:** „Amadeus fährt in diesem Auftrag nicht (Antrieb aus). Bitte schalte
den DualShock ein (PS-Taste drücken, bis das Licht ruhig leuchtet) und lass
Amadeus während des ganzen Auftrags stehen, nicht schieben oder drehen (der
Kreisel misst beim Start seinen Nullpunkt). Schreib ‚an‘, wenn das Licht
leuchtet.“

Auf seine Antwort warten, dann:

```bash
ls /dev/input/js* 2>&1 | tee -a "$D/bluetooth.txt"
```

Erwartet: `/dev/input/js0`. Fehlt es nach einer Minute: im Bericht
vermerken und ohne Fernbedienung weiter; Schritt 6 entfällt dann.

## Schritt 4 – Vorprüfung, Start ohne Antrieb, Zustand

Amadeus steht (Antrieb aus, Christopher bewegt ihn nicht, Nachricht A); damit
gilt `--steht-still`.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
python3 tools/kartierung/kartiersitzung.py --vorpruefung --ohne-antrieb | sed "s|$HOME|~|g" \
  | tee "$D/vorpruefung.txt"; echo "rc=${PIPESTATUS[0]}"
nohup env --default-signal=INT bash tools/kartierung/start_kartiersitzung.sh --ohne-antrieb --steht-still \
  "$D/sitzung.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/sitzung.pid"; cat "$D/sitzung.pid"; date -Iseconds; sleep 45
sed "s|$HOME|~|g" "$D/start.txt"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
ps -eo pid,args | grep '[l]ib/base_hardware/' | sed "s|$HOME|~|g" | cut -c1-120
echo "Traceback: $(grep -c Traceback "$D/sitzung.log")"
python3 tools/kartierung/kartiersitzung.py --zustand --ohne-antrieb | tee -a "$D/zustand.txt"; echo "rc=${PIPESTATUS[0]}"
ps -eo pid,pcpu,rss,etimes,args | grep '[a]sync_slam_toolbox_node' | cut -c1-80 | tee "$D/last.txt"
```

Erwartet: Vorprüfung „in Ordnung“ (`rc=0`); `start.txt` mit „VOR DEM START:
frei“, den beiden Zeilen „Laser/Kreisel/SLAM …“ und „Fernbedienung …“
(gleich oder ANDERS, beides berichten), „Start Kartiersitzung OHNE Antrieb“
und „PID …“. Bricht das Skript ab (Rückgabe 2 oder 3, dann läuft nichts):
`start.txt` berichten, Ende. In `--laeuft` (Rückgabe 2) die Knoten der
Sitzung; die `ps`-Zeile nennt nur `…/lib/base_hardware/encoder_shadow_reader`
(der Leser der Radsensoren), **nicht** `…/lib/base_hardware/base_hardware`
(der Antrieb). Steht dort der Antrieb: sofort Schritt 7, berichten, Ende.
`Traceback: 0`.

`--zustand` soll „BEREIT (ohne Antrieb)“ melden. Steht dort „Kreisel noch
nicht bereit“: 30 s warten und `--zustand` wiederholen, höchstens dreimal;
die Uhrzeit der ersten BEREIT-Meldung notieren. Bleibt es NICHT BEREIT:
Schritt 7 (Beenden), berichten, Ende.

## Schritt 5 – Karte in der App, speichern (Nachricht B)

**B:** „Die Kartiersitzung läuft ohne Antrieb, Amadeus fährt nicht. Bitte
öffne in der App den Reiter ‚Karte‘ (Verbindung wie gewohnt): Du solltest die
Karte sehen, die Amadeus von seinem Platz aus misst. Tippe dann ‚Karte für
Räume speichern‘. Schreib danach ‚gespeichert‘ und in einem Satz, was du
siehst und ob etwas nicht ging.“

Auf seine Antwort warten (seine Sätze wörtlich in den Bericht), dann:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
python3 tools/kartierung/kartiersitzung.py --speicherstand | tee -a "$D/speicherstand.txt"
bash tools/kartierung/start_karte_ansehen.sh --liste | grep '^wohnung/' | tail -n 3 | tee "$D/liste.txt"
grep -c "Client connected" "$D/sitzung.log"
```

Die neueste Zeile `wohnung/…` von heute ist die gespeicherte Fassung; ihren
Namen `wohnung/VERSION` für Schritt 8 notieren. Hat die App nicht
gespeichert (keine neue Zeile): einmal
`python3 tools/kartierung/kartiersitzung.py --speichern` und dessen Ausgabe
berichten.

## Schritt 6 – Probe Funkabriss (Nachricht C)

Zuerst die Beobachtung starten (nur lesen), dann sofort Christopher
schreiben:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
nohup python3 tools/kartierung/kartiersitzung.py --fahrbefehle 120 > "$D/fahrbefehle.txt" 2>&1 < /dev/null &
```

**C:** „Amadeus fährt nicht (Antrieb aus). Bitte jetzt am DualShock:
1. Steuerkreuz ‚hoch‘ 5 Sekunden halten, loslassen.
2. 10 Sekunden warten.
3. Steuerkreuz ‚hoch‘ wieder halten und, während du es hältst, den DualShock
   ausschalten (PS-Taste etwa 10 Sekunden halten, bis das Licht ausgeht).
4. Erst dann das Steuerkreuz loslassen und ‚fertig‘ schreiben.“

Nach seiner Antwort warten, bis die Beobachtung nach 120 s endet, dann:

```bash
cat ~/handkartierung_k2b/fahrbefehle.txt; ls /dev/input/js* 2>&1
```

Die Tabelle ganz in den Bericht (je Sekunde Fahrbefehle, davon ≠ 0, `/joy`,
letzter Befehl). Keine Deutung nötig; wenn erkennbar, die Sekunden mit
„hoch gehalten“, „losgelassen“, „ausgeschaltet“ markieren.

## Schritt 7 – Sitzung beenden

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
P=$(cat "$D/sitzung.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*kartiersitzung.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 25
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
for s in SIGTERM SIGKILL; do echo "$s: $(grep -c "escalating to '$s'" "$D/sitzung.log")"; done
echo "Traceback: $(grep -c Traceback "$D/sitzung.log")  ERROR: $(grep -c '\[ERROR\]' "$D/sitzung.log")"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Läuft noch etwas: genau ein
SIGINT an die von `--laeuft` genannte PID des `ros2 launch`, 20 s, erneut
prüfen; bleibt etwas übrig: berichten, Ende. Die `[ERROR]`-Zeilen (ohne
Adressen) in den Bericht.

## Schritt 8 – Bereitstellen, Raum anlegen (Nachricht D), Neustart

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
K=wohnung/VERSION    # aus Schritt 5
nohup env --default-signal=INT bash tools/kartierung/start_karte_ansehen.sh "$K" "$D/ansehen.log" \
  > "$D/ansehen.txt" 2>&1 < /dev/null &
echo $! > "$D/ansehen.pid"; sleep 20
sed "s|$HOME|~|g" "$D/ansehen.txt"
python3 tools/kartierung/kartiersitzung.py --speicherstand | tee -a "$D/speicherstand.txt"
```

Erwartet: „Fingerabdruck: … – der Kartenserver veröffentlicht genau diese
Fassung.“ Bricht die Vorprüfung ab: `ansehen.txt` berichten, Ende.

**D:** „Die eben gespeicherte Karte ist bereit. Bitte lege in der App einen
Raum an (‚Raum hinzufügen‘, Ecken antippen, Name ‚Test‘) und schreib
‚fertig‘.“

Nach seiner Antwort:

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2b
python3 tools/kartierung/kartiersitzung.py --speicherstand | tee -a "$D/speicherstand.txt"
P=$(cat "$D/ansehen.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*karte_ansehen.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 20; python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
K=wohnung/VERSION    # dieselbe
nohup env --default-signal=INT bash tools/kartierung/start_karte_ansehen.sh "$K" "$D/ansehen2.log" \
  > "$D/ansehen2.txt" 2>&1 < /dev/null &
echo $! > "$D/ansehen2.pid"; sleep 20
grep -E "^Räume|^Fingerabdruck|^ABBRUCH" "$D/ansehen2.txt"
python3 tools/kartierung/kartiersitzung.py --speicherstand | tee -a "$D/speicherstand.txt"
P=$(cat "$D/ansehen2.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*karte_ansehen.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 20; python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
```

Erwartet: nach „fertig“ Raumspeicher `bearbeitbar True`, Räume `['Test']`;
nach dem Neustart in `ansehen2.txt` „Räume: 1 (Test)“ und im Speicherstand
wieder `['Test']`, bearbeitbar; am Ende „Nichts läuft.“

## Bericht

Datei `~/handkartierung_bericht_k2b.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen, Pfade mit `~`:

1. Stand (HEAD), Schritt 0, `tests.txt`.
2. **`probe.txt` und `probe_a.txt` ganz.**
3. `bluetooth.txt`, Christophers Antwort auf A.
4. `vorpruefung.txt`, `start.txt`, `--laeuft`, `Traceback`, **`zustand.txt`
   ganz** mit Uhrzeiten (Start, erste BEREIT-Meldung), `last.txt`.
5. **Christophers Antwort auf B wörtlich**, `speicherstand.txt`, `liste.txt`,
   Zahl der App-Verbindungen.
6. **`fahrbefehle.txt` ganz**, `ls /dev/input/js*` danach.
7. Schritt 7: SIGINT-Zeile, `--laeuft`, SIGTERM/SIGKILL, Traceback, ERROR.
8. Schritt 8: `ansehen.txt`, `ansehen2.txt` (Zeilen Räume/Fingerabdruck),
   `speicherstand.txt` ganz, Ende „Nichts läuft.“
9. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

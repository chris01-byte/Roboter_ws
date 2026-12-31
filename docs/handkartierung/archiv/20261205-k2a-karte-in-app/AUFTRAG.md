# Aktueller Auftrag der Handkartierung: K-2a – die Wohnungskarte in der App, Räume benennen (ohne Antrieb)

**Erteilt am 05.12.2026** (Christopher: „ja baue so“ auf den Vorschlag, zuerst
den Teil ohne Fahrt zu bauen). Er wird aktiv, sobald der Projektinhaber ihn
übergibt. Er läuft auf dem **Jetson**, **ohne Antrieb, ohne Laser, ohne
Kamera, ohne Nahbereichssensoren, ohne Build**. Gestartet werden nur der
Kartenserver mit einer gespeicherten Karte, Kartenspeicher, Raumspeicher und
die Verbindung zur App. Kein Knoten sendet Fahrbefehle.

**Warum es ihn gibt:** K-0 fand die Wohnungskarte vom 24.08.2026, am 28.08.
in den Kartenspeicher übernommen (`amadeus/20260828T132746575589Z-0f8c38e2c9ad`).
Mit ihr lässt sich die Kette Karte → App → Räume an einer echten Wohnung
prüfen, ohne dass sich etwas bewegt. Neu dafür (K-1, Teil ohne Fahrt):
`src/robot_bringup/launch/app_dienste.launch.py`,
`src/robot_bringup/launch/karte_ansehen.launch.py`,
`tools/kartierung/karte_ansehen_pruefen.py`,
`tools/kartierung/start_karte_ansehen.sh`,
`tools/kartierung/karte_ansehen_probe.py`. Die Startdatei wird über ihren
Pfad gestartet; Kartenspeicher und Raumspeicher kommen unverändert aus dem
Release `kif8-20261123_2138`.

**Wichtig für Christopher:** Die Räume hängen an genau dieser Kartenfassung.
Entsteht später mit der neuen Kartierfahrt eine neue Karte, müssen die Räume
dort neu angelegt werden (eine Übertragung gibt es noch nicht).

**Fragen dieses Auftrags:**
1. Läuft die Kette mit dem echten Kartenserver unter Humble (Probe)?
2. Zeigt die App die Wohnungskarte, und lassen sich Räume anlegen?
3. Sind die Räume nach einem Neustart wieder da und bearbeitbar?
4. Wie sieht die Karte für Christopher aus?

| | |
|---|---|
| Plan | MASTERPLAN §11, [KONZEPT.md](KONZEPT.md) Stufe K-2 (erster Teil) |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build; Release `kif8-20261123_2138` über `~/roboter_worktrees/kif8.env` |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k2a.md` |
| Nicht-Ziele | kein Antrieb, kein Laser, kein SLAM, kein Nav2, kein Build, keine Änderung an Code, Releases oder Kartenfassungen; keine Fahrt |
| Rückfall | Neu am Jetson nur `~/handkartierung_k2a/`, der Bericht und die Räume, die Christopher anlegt (Raumablage zum Fingerabdruck `0f8c38e2c9ad…`, mit Revisionen; Räume lassen sich in der App löschen) |
| Bereich und Freigabe | ohne Aktoren; die Bedienung der App durch Christopher ist der Zweck des Auftrags |

## Regeln

- **Nur die Befehle unten.** Kein `base_hardware`, kein Laser, kein
  `slam_toolbox`, kein Nav2, kein `colcon`, kein `systemctl start/stop`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push; nichts an
  `~/roboter_ws`, Releases, Umgebungsdateien oder Kartenfassungen ändern.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen im Chat oder im
  Bericht.** Raumnamen und Zahlen (Größe, Fläche, Revision) dürfen hinein.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`, nie an die Prozessgruppe.
- Fragen an Christopher nur die eine in Schritt 4.

## Schritt 0 – Bestand

```bash
date -Iseconds
cd ~/roboter_worktrees/selbstheilung-v2
python3 tools/kartierung/roboterknoten.py; echo "exit=$?"
ls -d ~/handkartierung_k2a 2>/dev/null && echo "K2A-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, berichten, Ende. Gibt es
`~/handkartierung_k2a` schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen, Tests (kein Build)

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
D=~/handkartierung_k2a; mkdir -p "$D"
source ~/roboter_worktrees/kif8.env; echo "rc=$?"; echo "$SH_REL" | sed "s|$HOME|~|"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
python3 -m pytest -q -p no:cacheprovider tools/kartierung/test_karte_ansehen_pruefen.py \
  src/robot_bringup/test/test_handkartierung_launch_contract.py 2>&1 | tail -3 | tee "$D/tests.txt"
```

Erwartet: `rc=0`, `SH_REL` endet auf `kif8-20261123_2138`, „Nichts läuft.“
mit `laeuft=0`, Tests `0 failed` (in der Cloud 12 + 4 bestanden). Weicht
etwas ab: berichten, Ende.

## Schritt 2 – Probe der Kette, abgeschirmt (keine echten Daten)

Eigene Domäne, nur lokal, eigenes temporäres Heimatverzeichnis, ohne App,
ohne Antrieb (Einzelheiten im Kopf von `karte_ansehen_probe.py`); dauert
etwa eine Minute.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2a
timeout --foreground 300 python3 tools/kartierung/karte_ansehen_probe.py 2>&1 | grep -v '^\[WARN\]' \
  | sed "s|$HOME|~|g" | tee "$D/probe.txt" | tail -n 12; echo "rc=${PIPESTATUS[0]}"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
```

Erwartet: letzte Zeile „ERGEBNIS: wie erwartet“, `rc=0`, danach „Nichts
läuft.“ Sonst: nicht weiter, berichten (mit `probe.txt` ganz), Ende. Läuft
nach der Probe noch etwas: genau ein SIGINT an die von `--laeuft` genannte
PID „Start karte_ansehen“, 20 s warten, erneut prüfen, berichten, Ende.

## Schritt 3 – Liste und Start mit der Wohnungskarte

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2a
bash tools/kartierung/start_karte_ansehen.sh --liste | tee "$D/liste.txt"
K=amadeus/20260828T132746575589Z-0f8c38e2c9ad
nohup env --default-signal=INT bash tools/kartierung/start_karte_ansehen.sh "$K" "$D/launch.log" \
  > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/launch.pid"; cat "$D/launch.pid"; sleep 20
sed "s|$HOME|~|g" "$D/start.txt"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
echo "Traceback: $(grep -c Traceback "$D/launch.log")"
```

Erwartet in `start.txt`: „Fingerabdruck: 0f8c38e2c9ad – der Kartenserver
veröffentlicht genau diese Fassung.“, „Räume: 0“, die Zeile „Start „Karte
ansehen“ ohne Antrieb“; in `--laeuft` (Rückgabe 2, weil jetzt etwas läuft)
genau `nav2_map_server`, `nav2_lifecycle_manager`, `robot_map_manager`,
`semantic_map_manager`, `rosbridge_server` und `ros2 launch`; kein
`base_hardware`; `Traceback: 0`. Bricht die Vorprüfung ab (Rückgabe 1, 2
oder 3, dann läuft nichts): `start.txt` berichten, Ende.

Zustand lesen (nur Zahlen, Namen und Fingerabdruck; diesen Block nach jedem
Schritt unten wieder verwenden):

```bash
source ~/roboter_worktrees/kif8.env
cat > ~/handkartierung_k2a/zustand.py <<'PY'
import json, time, rclpy
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
from std_msgs.msg import String
rclpy.init(); n = rclpy.create_node('k2a_zustand'); werte = {}
q = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)
for t in ('/robot_map_manager/status_json', '/semantic_map/status_json'):
    n.create_subscription(String, t, lambda m, t=t: werte.__setitem__(t, json.loads(m.data)), q)
ende = time.time() + 10
while time.time() < ende and len(werte) < 2:
    rclpy.spin_once(n, timeout_sec=0.5)
k = werte.get('/robot_map_manager/status_json') or {}
s = (k.get('map') or {}).get('summary') or {}
print('Kartenspeicher: ok', k.get('ok'), '| Karte', s.get('width'), 'x', s.get('height'),
      '| Fingerabdruck', str(s.get('fingerprint'))[:12])
r = (werte.get('/semantic_map/status_json') or {}).get('semantic_map') or {}
print('Raumspeicher: bearbeitbar', r.get('editable'), '| Revision', r.get('revision'),
      '| Räume', [x.get('name') for x in r.get('rooms') or []],
      '| Karte', str((r.get('map_ref') or {}).get('fingerprint'))[:12],
      '| Sperrgrund', r.get('edit_block_reason'))
n.destroy_node(); rclpy.shutdown()
fehlt = [t for t in ('/robot_map_manager/status_json', '/semantic_map/status_json') if t not in werte]
if fehlt:
    print('KEIN STATUS von', ', '.join(fehlt)); raise SystemExit(1)
PY
python3 ~/handkartierung_k2a/zustand.py | tee -a ~/handkartierung_k2a/zustand.txt; echo "rc=${PIPESTATUS[0]}"
```

Erwartet: `rc=0`, Kartenspeicher `ok True`, Fingerabdruck `0f8c38e2c9ad`;
Raumspeicher `bearbeitbar True`, Revision `0`, Räume `[]`, Karte
`0f8c38e2c9ad`. Steht „KEIN STATUS“, einmal nach 20 s wiederholen. Weicht
es dann noch ab: trotzdem Schritt 4 (Christopher sieht, was die App
meldet), im Bericht vermerken.

## Schritt 4 – Christopher benennt die Räume (die eine Frage)

Christopher genau einmal schreiben:

„Die Wohnungskarte vom 24.08. ist bereit, Amadeus fährt nicht. Bitte öffne
in der App den Reiter ‚Karte‘ (Verbindung zum Roboter wie gewohnt) und lege
die Räume an: ‚Raum hinzufügen‘, Ecken antippen, Name, wenn du magst ein
Fahrziel. Schreib danach ‚fertig‘ und in ein, zwei Sätzen, wie die Karte für
dich aussieht (stimmen die Räume, sind die Wände sauber, wie sehen Küche und
Bad aus) und was in der App nicht ging.“

Auf seine Antwort warten. Seine Sätze wörtlich in den Bericht.

Danach:

```bash
source ~/roboter_worktrees/kif8.env
python3 ~/handkartierung_k2a/zustand.py | tee -a ~/handkartierung_k2a/zustand.txt
```

## Schritt 5 – Beenden, Neustart, Räume noch da?

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2a
P=$(cat "$D/launch.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*karte_ansehen.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 20
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
echo "SIGTERM-Eskalationen: $(grep -c "escalating to 'SIGTERM'" "$D/launch.log")"
```

Erwartet: „SIGINT an …“, danach „Nichts läuft.“ Im Protokoll stehen bis zu
fünf Zeilen „failed to terminate '5' seconds after receiving 'SIGINT',
escalating to 'SIGTERM'“: Das ist normal (der Start reicht ein SIGINT von
außen nicht an die Knoten weiter und beendet sie nach 5 s selbst). Läuft
noch etwas: genau ein SIGINT an die von `--laeuft` genannte PID des `ros2
launch`, 20 s, erneut prüfen; bleibt etwas übrig: berichten, Ende.

```bash
cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/kif8.env; D=~/handkartierung_k2a
K=amadeus/20260828T132746575589Z-0f8c38e2c9ad
nohup env --default-signal=INT bash tools/kartierung/start_karte_ansehen.sh "$K" "$D/launch2.log" \
  > "$D/start2.txt" 2>&1 < /dev/null &
echo $! > "$D/launch2.pid"; sleep 20
grep -E "^Räume|^Fingerabdruck|^ABBRUCH" "$D/start2.txt"
python3 ~/handkartierung_k2a/zustand.py | tee -a ~/handkartierung_k2a/zustand.txt
P=$(cat "$D/launch2.pid")
if tr '\0' ' ' < "/proc/$P/cmdline" 2>/dev/null | grep -q 'launch .*karte_ansehen.launch.py'; then
  kill -INT "$P"; echo "SIGINT an $P"
else
  echo "PID $P ist nicht der Start – kein Signal"
fi
sleep 20
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft; echo "laeuft=$?"
```

Erwartet: In `start2.txt` „Räume: N (…)“ mit Christophers Räumen; im Zustand
dieselben Räume, `bearbeitbar True`; am Ende „Nichts läuft.“

## Bericht

Datei `~/handkartierung_bericht_k2a.md`, ohne Kartenbilder, Scans,
Koordinaten und Adressen:

1. Stand (HEAD), Schritt 0, `tests.txt`.
2. **`probe.txt` ganz.**
3. `liste.txt`, `start.txt` (beide mit `sed "s|$HOME|~|g"`), die
   `--laeuft`-Ausgabe, `Traceback`.
4. **`zustand.txt` ganz.**
5. **Christophers Antwort wörtlich.**
6. Schritt 5: die SIGINT-Zeilen, `SIGTERM-Eskalationen`, `start2.txt`
   (Zeilen Räume/Fingerabdruck), Ende „Nichts läuft.“
7. Alles, was nicht lief oder abwich. Keine Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

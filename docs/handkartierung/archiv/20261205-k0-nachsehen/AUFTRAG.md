# Aktueller Auftrag der Handkartierung: K-0 – Nachsehen am Jetson (nur lesen)

**Erteilt am 02.12.2026** (Christopher: „Beginne nun mit K-0.“). Er läuft auf
dem **Jetson**, **ohne Stack, ohne Sensoren, ohne Motoren, ohne Build**. Es
wird nur gelesen und aufgelistet. Keine Frage an Christopher.

**Warum es ihn gibt:** Das Werkzeug „Wohnung kartografieren“
([KONZEPT.md](KONZEPT.md)) soll auf dem aufbauen, was im August am Roboter
funktioniert hat. Karten, Protokolle und Einstellungen dieser Fahrten liegen
nur auf dem Jetson; im Repository steht nicht, wie die Karte der Wohnung
entstand. Außerdem ist unklar, welcher Softwarestand installiert ist, ob die
Fernbedienung gekoppelt ist und welche Pakete vorhanden sind.

**Fragen dieses Auftrags:**
1. Welche Karten und Protokolle der Handfahrten gibt es, von wann, wie groß?
2. Mit welchen Befehlen und Einstellungen wurde damals kartiert?
3. Ist die Fernbedienung gekoppelt, laufen dazu Dienste?
4. Welche Pakete und Softwarestände sind installiert, und mit welcher
   Laser-Drehrichtung?
5. Wie ist ROS im Netzwerk eingestellt?

| | |
|---|---|
| Plan | MASTERPLAN §11, [KONZEPT.md](KONZEPT.md) Stufe K-0 |
| Istbasis | Branch `claude/blissful-pasteur-s1eivj`, mindestens der Commit, der diesen Auftrag enthält; kein Build, keine Codeänderung seit KI-R0Z2 außer Unterlagen |
| Erwartetes Ergebnis | Bericht `~/handkartierung_bericht_k0.md` mit der Ausgabe der Schritte 0 bis 6 |
| Nicht-Ziele | kein Stack, kein `ros2 launch`, kein `ros2 node`/`topic`/`service`, keine Kamera, kein Motor, kein Build, kein Bluetooth-Koppeln oder -Trennen, keine Frage an Christopher; nichts löschen, verschieben oder ändern; keine Deutung im Bericht |
| Rückfall | Nichts Neues am Jetson außer `~/handkartierung_k0/` und dem Bericht |
| Bereich und Freigabe | nur Lesen; keine Aktoren |

## Regeln

- **Nur die Befehle unten.** Kein `ros2 launch`, `ros2 run`, `ros2 node`,
  `ros2 topic`, `ros2 service`, kein `colcon`, kein `systemctl start/stop`,
  kein `bluetoothctl connect/pair/remove`.
- Keine eigene Code- oder Parameteränderung, kein Commit oder Push; nichts in
  `~/roboter_ws`, an Karten, Releases, Umgebungsdateien oder Diensten ändern.
- **Keine Kartenbilder, Scans, Koordinaten, Adressen oder Geräteadressen
  (MAC, IP) im Chat oder im Bericht.** Die Befehle unten geben nur Namen,
  Daten, Größen, Zellenzahlen und Flächen aus und maskieren Adressen; dabei
  bleibt es. Keine Datei mit Karteninhalt öffnen oder anzeigen.
- Keine Passwörter, Schlüssel oder WLAN-Daten in den Bericht. Taucht in einer
  Ausgabe etwas davon auf: diese Zeile weglassen und im Bericht vermerken,
  dass eine Zeile entfernt wurde.
- Signale nur als **genau ein** SIGINT an eine einzelne, geprüfte PID; kein
  `pkill -f`, kein `killall`, kein `kill -9`. (Dieser Auftrag startet nichts,
  was beendet werden müsste.)

## Schritt 0 – Bestand

```bash
date -Iseconds
python3 ~/roboter_worktrees/selbstheilung-v2/tools/kartierung/roboterknoten.py; echo "exit=$?"
df -h ~ | tail -1
ls -d ~/handkartierung_k0 2>/dev/null && echo "K0-ORDNER GIBT ES SCHON"
```

Läuft ein Robotik-Stack: nichts beenden, nichts starten, weiter (dieser
Auftrag braucht keinen; im Bericht vermerken). Gibt es `~/handkartierung_k0`
schon: nicht löschen, berichten, Ende.

## Schritt 1 – Stand holen (kein Build)

```bash
cd ~/roboter_worktrees/selbstheilung-v2 && git status --short && git pull --ff-only && git rev-parse HEAD
mkdir -p ~/handkartierung_k0
```

## Schritt 2 – Karten und Protokolle (nur Namen, Daten, Größen)

```bash
O=~/handkartierung_k0; A=~/.local/share/amadeus
{
  for d in ~/maps "$A/lidar_maps" "$A/maps" "$A/semantic_maps" "$A/logs" "$A/overlays"; do
    echo "=== $d"
    [ -d "$d" ] || { echo "(fehlt)"; continue; }
    find "$d" -mindepth 1 -maxdepth 2 -printf '%TY-%Tm-%Td %TH:%TM  %10s  %y  %P\n' 2>/dev/null | sort | tail -n 150
    echo "Anzahl Einträge: $(find "$d" -mindepth 1 | wc -l)"
  done
  echo "=== Graphdateien von slam_toolbox irgendwo unter ~"
  find ~ -xdev \( -name '*.posegraph' -o -name '*.data' -path '*map*' \) \
    -printf '%TY-%Tm-%Td %TH:%TM  %10s  %p\n' 2>/dev/null | sed "s|$HOME|~|" | sort | tail -n 40
  echo "=== Kartenbilder (*.pgm, nur Name und Größe) unter ~"
  find ~ -xdev -name '*.pgm' -size +10k -printf '%TY-%Tm-%Td %TH:%TM  %10s  %p\n' 2>/dev/null \
    | grep -vE '/releases/|/install/|/build/|/src/|/roboter_worktrees/|/roboter_ws/' | sed "s|$HOME|~|" | sort | tail -n 60
} 2>&1 | sed "s|$HOME|~|g" | tee "$O/karten_liste.txt" | tail -n 40
```

Danach je Kartendatei die Prüfung der Schwellwerte und die Größe (gibt nur
Zellenzahlen und Flächen aus):

```bash
cd ~/roboter_worktrees/selbstheilung-v2; O=~/handkartierung_k0
find ~ -xdev -name '*.yaml' -size -4k 2>/dev/null \
  | grep -vE '/releases/|/install/|/build/|/src/|/roboter_worktrees/|/roboter_ws/|/\.cache/|/\.ros/' \
  | while read -r y; do grep -q '^image:' "$y" 2>/dev/null || continue
      echo "=== $(echo "$y" | sed "s|$HOME|~|")  ($(date -r "$y" '+%Y-%m-%d %H:%M'))"
      grep -E '^(resolution|free_thresh|occupied_thresh|mode|negate):' "$y"
      python3 tools/kartierung/karte_fuer_nav2_pruefen.py "$y" 2>&1 | tail -n 1
    done 2>&1 | tee "$O/karten_pruefung.txt" | tail -n 60
```

Räume (nur Anzahl, Namen und an welcher Kartenfassung sie hängen; keine
Flächen, keine Fahrziele):

```bash
O=~/handkartierung_k0
python3 - <<'PY' 2>&1 | tee "$O/raeume.txt"
import json, pathlib
wurzel = pathlib.Path.home() / '.local/share/amadeus/semantic_maps'
if not wurzel.is_dir():
    print('(keine Raumablage)')
for f in sorted(wurzel.glob('*/current.json')):
    try:
        d = json.loads(f.read_text(encoding='utf-8'))
    except Exception as fehler:
        print(f'{f.parent.name[:12]}: unlesbar ({type(fehler).__name__})'); continue
    ref = d.get('map_ref') or {}
    raeume = d.get('rooms') or []
    print(f"{f.parent.name[:12]}  Karte {ref.get('name')}/{ref.get('version')}  "
          f"Revision {d.get('revision')}  Stand {d.get('updated_at')}  "
          f"{len(raeume)} Räume: {', '.join(str(r.get('name')) for r in raeume)}")
PY
```

## Schritt 3 – Wie wurde damals kartiert?

Befehle aus dem Shellverlauf, nur Zeilen zum Kartieren (Zeilen mit
Passwörtern oder Schlüsseln werden ausgefiltert):

```bash
O=~/handkartierung_k0
for h in ~/.bash_history ~/.zsh_history; do
  [ -f "$h" ] || continue
  echo "=== $(basename "$h") ($(wc -l < "$h") Zeilen, geändert $(date -r "$h" '+%Y-%m-%d'))"
  grep -nE 'slam_lidar|start_lidar_slam|start_stationaere|stationary_slam|save_stationaere|teleop_joy|map_saver|serialize_map|save_map|robot_map_manager|AMADEUS_OHNE_NAHBEREICH|hwt601' "$h" \
    | grep -viE 'pass|psk|token|secret|key=|apikey' | tail -n 80
done 2>&1 | tee "$O/verlauf.txt" | tail -n 60
```

Zu den gefundenen Protokolldateien vom August (Schritt 2, `logs`): nur die
ersten Zeilen mit dem Startbefehl und die Zahl der Warnungen, kein Inhalt
sonst:

```bash
O=~/handkartierung_k0
find ~/.local/share/amadeus/logs ~/maps -maxdepth 2 -type f -newermt 2026-08-01 ! -newermt 2026-09-15 2>/dev/null \
  | sort | head -n 40 | while read -r f; do
      echo "=== $(echo "$f" | sed "s|$HOME|~|")  $(stat -c %s "$f") Bytes"
      grep -m 3 -E 'ros2 launch|launch\.py|Startbefehl|active_drive|manual_teleop' "$f" 2>/dev/null | cut -c1-200
      echo "Warnungen: $(grep -c -E 'WARN|ERROR' "$f" 2>/dev/null)"
    done 2>&1 | tee "$O/protokolle.txt" | tail -n 60
```

Das Overlay des Stop-and-go-Versuchs, falls vorhanden:

```bash
ls -la ~/.local/share/amadeus/overlays 2>/dev/null; ls ~/.local/share/amadeus/overlays/*/ 2>/dev/null | head -n 20
```

## Schritt 4 – Fernbedienung und Geräte

```bash
O=~/handkartierung_k0
{
  echo "=== Eingabegeräte"; ls -l /dev/input/js* 2>&1
  echo "=== Bluetooth (Adressen maskiert)"
  timeout 10 bluetoothctl show 2>&1 | grep -E 'Powered|Discoverable|Pairable' 
  for mac in $(timeout 10 bluetoothctl devices 2>/dev/null | awk '{print $2}'); do
    timeout 10 bluetoothctl info "$mac" 2>/dev/null | grep -E 'Name:|Paired:|Trusted:|Connected:|Battery'
    echo "--"
  done
  echo "=== Dienste"
  systemctl list-unit-files --no-pager 2>/dev/null | grep -iE 'amadeus|dualshock|joy|ros|bluetooth'
  systemctl list-units --all --no-pager 2>/dev/null | grep -iE 'amadeus|dualshock|joy' 
  systemctl --user list-units --all --no-pager 2>/dev/null | grep -iE 'amadeus|dualshock|joy'
  echo "=== serielle Geräte (Namen)"
  ls -l /dev/ttyUSB* /dev/ttyACM* 2>&1
  ls /dev/serial/by-id 2>/dev/null
} 2>&1 | sed -E 's/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/<MAC>/g' | tee "$O/geraete.txt"
```

## Schritt 5 – Pakete und Softwarestände

```bash
O=~/handkartierung_k0
{
  echo "=== ROS-Pakete im System"
  for p in joy teleop_twist_joy rosbridge_server nav2_map_server slam_toolbox ldlidar_stl_ros2; do
    printf '%-20s ' "$p"; [ -d "/opt/ros/humble/share/$p" ] && echo "in /opt/ros/humble" || echo "nicht in /opt/ros/humble"
  done
  dpkg -l 2>/dev/null | grep -E 'ros-humble-(joy|teleop-twist-joy|rosbridge-server|nav2-map-server|slam-toolbox) ' | awk '{print $2, $3}'
  ls -d ~/amadeus_slam_toolbox_ws/install/slam_toolbox 2>&1
  echo "=== ~/roboter_ws"
  git -C ~/roboter_ws log -1 --format='%h %ci %s' 2>&1
  echo "uncommittete Dateien: $(git -C ~/roboter_ws status --short 2>/dev/null | wc -l)"
  ls ~/roboter_ws/install 2>&1 | tr '\n' ' '; echo
  echo "=== Laser-Drehrichtung in jedem installierten Stand (true = berichtigt am 16.08.)"
  for f in ~/roboter_ws/install/amadeus_lidar_bringup/share/amadeus_lidar_bringup/config/stl27l.yaml \
           ~/.local/share/amadeus/releases/*/*/amadeus_lidar_bringup/share/amadeus_lidar_bringup/config/stl27l.yaml \
           ~/.local/share/amadeus/overlays/*/*/amadeus_lidar_bringup/share/amadeus_lidar_bringup/config/stl27l.yaml; do
    [ -f "$f" ] && echo "$(echo "$f" | sed "s|$HOME|~|"): $(grep -E '^\s*laser_scan_dir:' "$f" | tr -d ' ')"
  done
  echo "=== Releases (neueste zuerst)"
  ls -1t ~/.local/share/amadeus/releases 2>&1 | head -n 15
  echo "=== Umgebung des letzten Laufs"
  ( source ~/roboter_worktrees/kif8.env >/dev/null 2>&1; echo "SH_REL=$SH_REL" | sed "s|$HOME|~|" )
  echo "=== Startdateien im zuletzt genutzten Release"
  ( source ~/roboter_worktrees/kif8.env >/dev/null 2>&1
    ls "$SH_REL"/*/amadeus_lidar_bringup/share/amadeus_lidar_bringup/launch/ 2>&1
    ls -d "$SH_REL"/*/robot_map_manager "$SH_REL"/*/semantic_map_manager 2>&1 | sed "s|$HOME|~|" )
} 2>&1 | tee "$O/software.txt"
```

## Schritt 6 – ROS im Netzwerk (IP-Adressen maskiert)

```bash
O=~/handkartierung_k0
{
  grep -nE 'ROS_DOMAIN_ID|ROS_LOCALHOST_ONLY|RMW_IMPLEMENTATION|CYCLONEDDS_URI|FASTRTPS' \
    ~/.bashrc ~/.profile ~/roboter_worktrees/kif8.env ~/ki_trockenlauf_ki0/umgebung_we1.bash 2>/dev/null | sed "s|$HOME|~|"
  for x in $(grep -hoE 'CYCLONEDDS_URI=[^ ]+' ~/.bashrc ~/roboter_worktrees/kif8.env ~/ki_trockenlauf_ki0/umgebung_we1.bash 2>/dev/null \
             | sed -E 's/CYCLONEDDS_URI=//; s/^"?file:\/\///; s/"$//' | sort -u); do
    f=${x/#\~/$HOME}; f=${f//\$HOME/$HOME}; echo "=== $(echo "$f" | sed "s|$HOME|~|")"
    [ -f "$f" ] && grep -nE 'NetworkInterface|Interfaces|AllowMulticast|Peer|MaxAutoParticipantIndex|DontRoute' "$f"
  done
} 2>&1 | sed -E 's/([0-9]{1,3}\.){3}[0-9]{1,3}/<IP>/g' | tee ~/handkartierung_k0/netzwerk.txt
```

## Bericht

Datei `~/handkartierung_bericht_k0.md`, ohne Kartenbilder, Scans,
Koordinaten, Adressen, Passwörter oder Schlüssel:

1. Stand (HEAD), Ausgabe von Schritt 0.
2. **`karten_liste.txt`, `karten_pruefung.txt`, `raeume.txt` ganz.**
3. **`verlauf.txt`, `protokolle.txt` ganz,** dazu die Overlay-Liste.
4. **`geraete.txt`, `software.txt`, `netzwerk.txt` ganz.**
5. Alles, was nicht lief, abwich oder aus Vorsicht weggelassen wurde. Keine
   Deutung.

## Ende

Kein Commit, kein Push. Bericht an Christopher.

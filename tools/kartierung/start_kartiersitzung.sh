#!/usr/bin/env bash
# =====================================================================
#  start_kartiersitzung.sh  -  Wohnung von Hand kartieren (Kartiersitzung)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“
#  (docs/handkartierung/KONZEPT.md). Startet Laser, Kreisel, Radsensoren,
#  slam_toolbox mit 3 cm, die Fernbedienung (DualShock, Fahrbefehle direkt
#  an den Antrieb), Kartenspeicher, Raumspeicher und die Verbindung zur App.
#  KEINE Nahbereichssensoren, KEIN Kollisionsmonitor, KEIN Nav2.
#
#  --ohne-antrieb: motorlos, die Radsensoren werden nur gelesen.
#  --mit-antrieb:  der Antrieb wird bestromt. NUR mit der festgehaltenen
#                  Freigabe aus dem Auftrag (docs/handkartierung/AUFTRAG.md);
#                  LAB-1 deckt diese Handfahrt nicht. Halt in Reichweite.
#  --steht-still:  Pflicht. Der Kreisel misst nach dem Start seinen Nullpunkt
#                  (etwa 25-30 s); Amadeus darf so lange nicht bewegt werden,
#                  erst wenn `kartiersitzung.py --zustand` BEREIT meldet.
#
#  Vorher die ROS-Umgebung laden, auf dem Jetson zum Beispiel:
#      source ~/roboter_worktrees/kif8.env
#
#  Aufruf (im Hintergrund, ohne Terminal; so ueberlebt die Sitzung einen
#  Abbruch der SSH-Verbindung, und ros2 launch reicht das SIGINT selbst an
#  die Knoten weiter):
#      nohup env --default-signal=INT bash tools/kartierung/start_kartiersitzung.sh \
#          --ohne-antrieb --steht-still "$D/sitzung.log" > "$D/start.txt" 2>&1 < /dev/null &
#      echo $! > "$D/sitzung.pid"
#  (--mit-antrieb statt --ohne-antrieb nur mit Freigabe.) Neben dem laufenden
#  App-Betrieb (app_betrieb.launch.py, z. B. gestartet vom Kartierdienst) vor
#  LOGDATEI zusätzlich --dauerteil: dann ohne eigene App-Dienste. Im Vordergrund
#  einer SSH-Sitzung NICHT mit Antrieb starten: Bricht die Verbindung ab,
#  beendet SIGHUP den Antrieb ohne Stoppbefehl.
#
#  Das Skript ersetzt sich am Ende durch `ros2 launch` (exec): Seine PID
#  ist die des Starts. Beenden mit GENAU EINEM SIGINT an diese PID, nie an
#  die Prozessgruppe (tools/kartierung/README.md). Danach mit
#      python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
#  prüfen, dass nichts übrig ist.
#
#  Vor jeder Fahrt (erst Stillstand, dann Bewegung, AGENTS.md §2.2):
#      python3 tools/kartierung/kartiersitzung.py --zustand --mit-antrieb
#  Fertig: in der App „Karte für Räume speichern“ oder
#      python3 tools/kartierung/kartiersitzung.py --speichern
#
#  Rückgabe vor dem Start: 2 belegt, es läuft etwas oder im Netz sendet
#  schon jemand, 3 Aufruf, Gerät oder Umgebung fehlt.
# =====================================================================
set -euo pipefail
# Ein SIGINT vor dem exec (Prüfungen laufen noch) bricht ab: bash führt die
# Falle nach dem laufenden Prüfschritt aus und startet dann NICHT mehr. Das
# exec setzt die Falle zurück; danach gilt das SIGINT ros2 launch.
trap 'echo "ABBRUCH: SIGINT vor dem Start – nichts gestartet." >&2; exit 130' INT

HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HIER/../.." && pwd)"
WERKZEUG="$HIER/kartiersitzung.py"
START="$REPO/src/robot_bringup/launch/kartiersitzung.launch.py"

AUFRUF="Aufruf: $0 --ohne-antrieb|--mit-antrieb --steht-still [--dauerteil] LOGDATEI"
if [ $# -lt 3 ] || [ $# -gt 4 ]; then
    echo "$AUFRUF" >&2
    exit 3
fi
case "$1" in
    --ohne-antrieb) ANTRIEB=false; MODUS=--ohne-antrieb ;;
    --mit-antrieb)  ANTRIEB=true;  MODUS=--mit-antrieb ;;
    *) echo "$AUFRUF" >&2; exit 3 ;;
esac
if [ "$2" != "--steht-still" ]; then
    echo "ABBRUCH: Der Kreisel misst beim Start seinen Nullpunkt. Erst prüfen, dass" >&2
    echo "Amadeus stillsteht und während des Starts nicht bewegt wird, dann" >&2
    echo "--steht-still angeben." >&2
    exit 3
fi
# --dauerteil: Der App-Betrieb (app_betrieb.launch.py: Verbindung zur App,
# Kartenspeicher, Raumspeicher, Kartierdienst) läuft und bleibt; die Sitzung
# startet dann ohne eigene App-Dienste.
DAUERTEIL=()
APP_DIENSTE=true
if [ $# -eq 4 ]; then
    if [ "$3" != "--dauerteil" ]; then
        echo "$AUFRUF" >&2
        exit 3
    fi
    DAUERTEIL=(--dauerteil)
    APP_DIENSTE=false
    LOG=$4
else
    LOG=$3
fi

if ! command -v ros2 >/dev/null 2>&1; then
    echo "ABBRUCH: ros2 nicht gefunden; zuerst die ROS-Umgebung laden." >&2
    exit 3
fi
for paket in amadeus_lidar_bringup robot_state_estimation base_hardware \
             ldlidar_stl_ros2 slam_toolbox robot_localization joy teleop_twist_joy \
             robot_bringup robot_map_manager semantic_map_manager rosbridge_server; do
    if ! ros2 pkg prefix "$paket" >/dev/null 2>&1; then
        echo "ABBRUCH: Paket $paket fehlt in der geladenen Umgebung." >&2
        exit 3
    fi
done

python3 "$WERKZEUG" --vorpruefung "$MODUS" "${DAUERTEIL[@]}"
# Im ganzen Netz (Domäne) darf niemand Fahrbefehle senden oder empfangen
python3 "$WERKZEUG" --vor-start "${DAUERTEIL[@]}"

# Was tatsächlich läuft: Laser- und Kreiselstart sowie die Einstellung der
# Fernbedienung kommen aus der geladenen Umgebung, nicht aus diesem Stand.
vergleich() {
    if cmp -s "$1" "$2"; then echo "gleich"; else echo "ANDERS als in diesem Stand"; fi
}
LIDAR_START="$(ros2 pkg prefix amadeus_lidar_bringup)/share/amadeus_lidar_bringup/launch/slam_lidar_hwt601.launch.py"
TELEOP_DATEI="$(ros2 pkg prefix robot_bringup)/share/robot_bringup/config/teleop_joy.yaml"
echo "Laser/Kreisel/SLAM: $LIDAR_START ($(vergleich "$LIDAR_START" "$REPO/src/amadeus_lidar_bringup/launch/slam_lidar_hwt601.launch.py"))"
echo "Fernbedienung:      $TELEOP_DATEI ($(vergleich "$TELEOP_DATEI" "$REPO/src/robot_bringup/config/teleop_joy.yaml"))"
if [ "$ANTRIEB" = "true" ]; then
    echo "Start Kartiersitzung MIT Antrieb (Fahrbefehle direkt, ohne Nahbereichssensoren);"
    echo "App-Verbindung begrenzt (keine Fahrbefehle über sie); Protokoll: $LOG"
else
    echo "Start Kartiersitzung OHNE Antrieb; Protokoll: $LOG"
fi
echo "PID $$ (ros2 launch). Amadeus nicht bewegen, bis 'kartiersitzung.py --zustand' BEREIT meldet."
exec ros2 launch "$START" antrieb:="$ANTRIEB" stillstand_bestaetigt:=true \
    app_dienste:="$APP_DIENSTE" > "$LOG" 2>&1

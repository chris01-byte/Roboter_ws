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
#  --steht-still:  Pflicht. Der Kreisel misst beim Start seinen Nullpunkt;
#                  Amadeus muss dabei stillstehen und darf nicht bewegt werden.
#
#  Vorher die ROS-Umgebung laden, auf dem Jetson zum Beispiel:
#      source ~/roboter_worktrees/kif8.env
#
#  Aufruf:
#      bash tools/kartierung/start_kartiersitzung.sh --ohne-antrieb --steht-still LOGDATEI
#      bash tools/kartierung/start_kartiersitzung.sh --mit-antrieb  --steht-still LOGDATEI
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
#  Rückgabe vor dem Start: 2 belegt oder es läuft etwas, 3 Aufruf, Gerät
#  oder Umgebung fehlt.
# =====================================================================
set -euo pipefail

HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HIER/../.." && pwd)"
WERKZEUG="$HIER/kartiersitzung.py"
START="$REPO/src/robot_bringup/launch/kartiersitzung.launch.py"

AUFRUF="Aufruf: $0 --ohne-antrieb|--mit-antrieb --steht-still LOGDATEI"
if [ $# -ne 3 ]; then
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
LOG=$3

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

python3 "$WERKZEUG" --vorpruefung "$MODUS"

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
    echo "Start Kartiersitzung MIT Antrieb (Fahrbefehle direkt, ohne Nahbereichssensoren); Protokoll: $LOG"
else
    echo "Start Kartiersitzung OHNE Antrieb; Protokoll: $LOG"
fi
exec ros2 launch "$START" antrieb:="$ANTRIEB" stillstand_bestaetigt:=true > "$LOG" 2>&1

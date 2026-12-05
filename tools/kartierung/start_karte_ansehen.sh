#!/usr/bin/env bash
# =====================================================================
#  start_karte_ansehen.sh  -  gespeicherte Karte in der App zeigen,
#                             Räume benennen; OHNE Antrieb
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“
#  (docs/handkartierung/KONZEPT.md). Startet den Kartenserver mit einer
#  Fassung aus dem Kartenspeicher, dazu Kartenspeicher, Raumspeicher und
#  die Verbindung zur App. Kein Antrieb, kein Laser, kein SLAM, kein Nav2,
#  keine Fahrbefehle.
#
#  Vorher die ROS-Umgebung mit robot_map_manager und semantic_map_manager
#  laden, auf dem Jetson zum Beispiel:
#      source ~/roboter_worktrees/kif8.env
#
#  Aufruf:
#      bash tools/kartierung/start_karte_ansehen.sh --liste
#      bash tools/kartierung/start_karte_ansehen.sh AUSWAHL LOGDATEI
#      bash tools/kartierung/start_karte_ansehen.sh --dauerteil AUSWAHL LOGDATEI
#  (--dauerteil: neben dem laufenden App-Betrieb, ohne eigene App-Dienste)
#  AUSWAHL: NAME/VERSION, Pfad zur Fassung oder Anfang des Fingerabdrucks
#  (mindestens 8 Zeichen); siehe karte_ansehen_pruefen.py.
#
#  Das Skript ersetzt sich am Ende durch `ros2 launch` (exec): Seine PID
#  ist die des Starts. Beenden mit GENAU EINEM SIGINT an diese PID, nie an
#  die Prozessgruppe (tools/kartierung/README.md). Danach mit
#      python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
#  prüfen, dass nichts übrig ist.
#
#  Rückgabe vor dem Start: 1 Karte ungeeignet, 2 anderer Start läuft,
#  3 Aufruf oder Umgebung falsch.
# =====================================================================
set -euo pipefail
# Ein SIGINT vor dem exec (Prüfungen laufen noch) bricht ab: bash führt die
# Falle nach dem laufenden Prüfschritt aus und startet dann NICHT mehr. Das
# exec setzt die Falle zurück; danach gilt das SIGINT ros2 launch.
trap 'echo "ABBRUCH: SIGINT vor dem Start – nichts gestartet." >&2; exit 130' INT

HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HIER/../.." && pwd)"
PRUEFEN="$HIER/karte_ansehen_pruefen.py"
START="$REPO/src/robot_bringup/launch/karte_ansehen.launch.py"

if [ "${1:-}" = "--liste" ]; then
    exec python3 "$PRUEFEN" --liste
fi
# --dauerteil: Der App-Betrieb (app_betrieb.launch.py) läuft und bleibt; dann
# ohne eigene App-Dienste.
DAUERTEIL=()
APP_DIENSTE=true
if [ "${1:-}" = "--dauerteil" ]; then
    DAUERTEIL=(--dauerteil)
    APP_DIENSTE=false
    shift
fi
if [ $# -ne 2 ]; then
    echo "Aufruf: $0 --liste | [--dauerteil] AUSWAHL LOGDATEI" >&2
    exit 3
fi
AUSWAHL=$1
LOG=$2

if ! command -v ros2 >/dev/null 2>&1; then
    echo "ABBRUCH: ros2 nicht gefunden; zuerst die ROS-Umgebung laden." >&2
    exit 3
fi
for paket in robot_map_manager semantic_map_manager nav2_map_server \
             nav2_lifecycle_manager rosbridge_server; do
    if ! ros2 pkg prefix "$paket" >/dev/null 2>&1; then
        echo "ABBRUCH: Paket $paket fehlt in der geladenen Umgebung." >&2
        exit 3
    fi
done

set +e
AUSGABE="$(python3 "$PRUEFEN" "${DAUERTEIL[@]}" "$AUSWAHL")"
RC=$?
set -e
printf '%s\n' "$AUSGABE"
if [ "$RC" -ne 0 ]; then
    exit "$RC"
fi
KARTE="$(printf '%s\n' "$AUSGABE" | sed -n 's/^KARTE //p' | tail -n 1)"
if [ -z "$KARTE" ] || [ ! -f "$KARTE" ]; then
    echo "ABBRUCH: keine Kartendatei ermittelt." >&2
    exit 1
fi

echo "Start „Karte ansehen“ ohne Antrieb; Protokoll: $LOG"
# Der Kartierdienst wartet auf diese Zeile (danach ist diese PID ros2 launch).
echo "PID $$ (ros2 launch)."
exec ros2 launch "$START" karte:="$KARTE" app_dienste:="$APP_DIENSTE" > "$LOG" 2>&1

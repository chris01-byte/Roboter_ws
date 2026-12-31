#!/usr/bin/env bash
# =====================================================================
#  start_anlernen.sh  -  Durchfahrt anlernen (Stufe D-3c)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/
#  KONZEPT.md 10.37, 10.38; ENTWURF_DURCHFAHRT.md 3.1). Startet
#  anlernen.launch.py mit einer gespeicherten Fassung: Laser, Kreisel,
#  Radsensoren, EKF, Kartenserver, Ortung (AMCL, Wächter, Vollscan, Stufe
#  pruefen), die Fernbedienung (DualShock, Fahrbefehle direkt an den
#  Antrieb, wie in der Kartiersitzung), die Aufnahme der Durchfahrt und
#  die App-Dienste (Modus handkartierung, ohne Fahrbefehle).
#  KEINE Nahbereichssensoren, KEIN Kollisionsmonitor, KEIN Nav2, KEIN
#  Fahrtor: Der Mensch mit der Fernbedienung ist die Sicherung.
#
#  Vorgabe OHNE Antrieb: Nur der Leser der Radsensoren läuft (liest das
#  RS485, schreibt nichts); Fahrbefehle der Fernbedienung erreichen
#  niemanden.
#  --antrieb:     der Antrieb wird bestromt; die Fernbedienung fährt
#                 Amadeus direkt. NUR mit der festgehaltenen Freigabe des
#                 aktuellen Auftrags (docs/handkartierung/AUFTRAG.md, erste
#                 Überschrift „… (mit Antrieb, freigegeben am TT.MM.JJJJ)“,
#                 höchstens 14 Tage alt; dieselbe Regel wie die Raumfahrt).
#                 LAB-1 deckt diese Handfahrt nicht. Halt in Reichweite.
#                 Nur im Hintergrund starten (nohup … < /dev/null &): Bricht
#                 ein Terminal ab, endete der Antrieb ohne Stoppbefehl.
#  --steht-still: Pflicht. Der Kreisel misst nach dem Start seinen
#                 Nullpunkt (etwa 25-30 s); Amadeus darf so lange nicht
#                 bewegt werden, erst wenn `anlernen.py --zustand` BEREIT
#                 meldet.
#  --fassung AUSWAHL: Pflicht. Fassung aus dem Kartenspeicher (NAME/VERSION,
#                 Pfad oder Anfang des Fingerabdrucks); keine stille Wahl.
#  --log DATEI:   Ausgabe von ros2 launch in diese Datei (sonst hierher).
#  --ordner DIR:  Ablage der Durchfahrten (absolut); Vorgabe die der
#                 Raumfahrt (~/.local/share/amadeus/durchfahrten).
#
#  Aufruf (im Hintergrund; ros2 launch reicht das SIGINT selbst weiter):
#      nohup env --default-signal=INT bash tools/kartierung/start_anlernen.sh \
#          --steht-still --fassung NAME/VERSION --log "$D/anlernen.log" \
#          > "$D/start.txt" 2>&1 < /dev/null &
#      echo $! > "$D/anlernen.pid"
#
#  Das Skript ersetzt sich am Ende durch `ros2 launch` (exec): Seine PID
#  ist die des Starts. Beenden mit GENAU EINEM SIGINT an diese PID, nie an
#  die Prozessgruppe (tools/kartierung/README.md). Danach mit
#      python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
#  prüfen, dass nichts übrig ist.
#
#  Während des Starts (tools/kartierung/anlernen.py):
#      --zustand --ohne-antrieb|--mit-antrieb   vor jeder Fahrt
#      --beginnen --kennung K --name N          am Anfang der Stelle
#      --fertig | --verwerfen                   hinter der Stelle
#      --liste                                  was zu dieser Karte gespeichert ist
#
#  Rückgabe vor dem Start: 1 Karte ungeeignet, 2 nicht frei (auch: SIGINT
#  ignoriert), 3 Aufruf, Umgebung, Kartenprüfung oder Vorprüfung
#  gescheitert, 130 SIGINT vor dem Start.
# =====================================================================
set -euo pipefail
SIGIGN="$(sed -n 's/^SigIgn:[[:space:]]*//p' "/proc/$$/status" 2>/dev/null || true)"
if ! [[ "$SIGIGN" =~ ^[0-9a-fA-F]+$ ]]; then
    echo "ABBRUCH: Signale dieses Starts nicht prüfbar (/proc/$$/status); nichts gestartet." >&2
    exit 2
fi
if (( 16#${SIGIGN: -1} & 2 )); then
    echo "ABBRUCH: Dieser Start ignoriert SIGINT (geerbt, etwa von „nohup … &“ aus einem" >&2
    echo "Skript). Dann wirkte das eine SIGINT zum Beenden nicht, ros2 launch liefe weiter." >&2
    echo "So starten: nohup env --default-signal=INT bash tools/kartierung/start_anlernen.sh … < /dev/null &" >&2
    echo "Nichts gestartet (nicht frei)." >&2
    exit 2
fi
trap 'echo "ABBRUCH: SIGINT vor dem Start – nichts gestartet." >&2; exit 130' INT

HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HIER/../.." && pwd)"
WERKZEUG="$HIER/anlernen.py"
KARTE_PRUEFEN="$HIER/karte_ansehen_pruefen.py"
START="$REPO/src/robot_bringup/launch/anlernen.launch.py"

AUFRUF="Aufruf: $0 --steht-still --fassung AUSWAHL [--antrieb] [--log DATEI] [--ordner DIR]"

STEHT_STILL=false
ANTRIEB=false
AUSWAHL=""
LOG=""
ORDNER=""
while [ $# -gt 0 ]; do
    case "$1" in
        --steht-still)
            STEHT_STILL=true ;;
        --antrieb)
            ANTRIEB=true ;;
        --fassung|--log|--ordner)
            if [ $# -lt 2 ] || [ -z "$2" ] || [ "${2#-}" != "$2" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            case "$1" in
                --fassung) [ -z "$AUSWAHL" ] || { echo "$AUFRUF" >&2; exit 3; }; AUSWAHL=$2 ;;
                --log)     [ -z "$LOG" ] || { echo "$AUFRUF" >&2; exit 3; }; LOG=$2 ;;
                --ordner)  [ -z "$ORDNER" ] || { echo "$AUFRUF" >&2; exit 3; }; ORDNER=$2 ;;
            esac
            shift ;;
        *)
            echo "ABBRUCH: unbekanntes Argument „$1“; nichts gestartet." >&2
            echo "$AUFRUF" >&2
            exit 3 ;;
    esac
    shift
done

if [ "$STEHT_STILL" != "true" ]; then
    echo "ABBRUCH: Der Kreisel misst beim Start seinen Nullpunkt. Erst prüfen, dass" >&2
    echo "Amadeus stillsteht und während des Starts nicht bewegt wird, dann" >&2
    echo "--steht-still angeben." >&2
    exit 3
fi
if [ -z "$AUSWAHL" ]; then
    echo "ABBRUCH: --fassung AUSWAHL fehlt (NAME/VERSION, wie im Auftrag genannt); keine" >&2
    echo "stille Wahl der neuesten Fassung. Alle zeigt: start_karte_ansehen.sh --liste" >&2
    exit 3
fi
if [ -n "$ORDNER" ] && [ "${ORDNER#/}" = "$ORDNER" ]; then
    echo "ABBRUCH: --ordner braucht einen absoluten Pfad, nicht „$ORDNER“." >&2
    exit 3
fi
if [ -n "$LOG" ] && { [ -d "$LOG" ] || [ ! -d "$(dirname -- "$LOG")" ]; }; then
    echo "ABBRUCH: Protokolldatei $LOG: Ordner fehlt, oder der Name ist ein Ordner." >&2
    exit 3
fi
if ! command -v ros2 >/dev/null 2>&1; then
    echo "ABBRUCH: ros2 nicht gefunden; zuerst die ROS-Umgebung laden." >&2
    exit 3
fi
if [ ! -f "$START" ]; then
    echo "ABBRUCH: Startdatei fehlt: $START" >&2
    exit 3
fi
for paket in amadeus_lidar_bringup robot_state_estimation base_hardware ldlidar_stl_ros2 \
             robot_localization joy teleop_twist_joy robot_bringup robot_navigation \
             nav2_amcl nav2_map_server nav2_lifecycle_manager robot_map_manager \
             semantic_map_manager rosbridge_server; do
    if ! ros2 pkg prefix "$paket" >/dev/null 2>&1; then
        echo "ABBRUCH: Paket $paket fehlt in der geladenen Umgebung." >&2
        exit 3
    fi
done

if [ "$ANTRIEB" = "true" ]; then
    echo "WARNUNG: --antrieb bestromt den Antrieb. Die Fernbedienung fährt Amadeus dann direkt,"
    echo "ohne Nahbereichssensoren und ohne Kollisionsmonitor; nichts bremst von selbst. Eine"
    echo "Fahrt braucht die festgehaltene Freigabe des aktuellen Auftrags in"
    echo "docs/handkartierung/AUFTRAG.md (Bereich und Bedingungen). Halt in Reichweite."
fi

# Fassung prüfen (dieselbe Prüfung wie Raumfahrt und Kartenansicht)
set +e
AUSGABE="$(python3 "$KARTE_PRUEFEN" "$AUSWAHL")"
RC=$?
set -e
if [ -n "$AUSGABE" ]; then
    printf '%s\n' "$AUSGABE"
fi
LETZTE="${AUSGABE##*$'\n'}"
if [ "$RC" -ne 0 ]; then
    echo "ABBRUCH: Kartenprüfung fehlgeschlagen (Rückgabe $RC); nichts gestartet." >&2
    case "$RC" in 1|2) exit "$RC" ;; *) exit 3 ;; esac
fi
KARTE="${LETZTE#KARTE }"
if [ "$KARTE" = "$LETZTE" ] || [ -z "$KARTE" ] || [ ! -f "$KARTE" ]; then
    echo "ABBRUCH: keine Kartendatei ermittelt; nichts gestartet." >&2
    exit 1
fi

if [ "$ANTRIEB" = "true" ]; then
    MODUS=--mit-antrieb
else
    MODUS=--ohne-antrieb
fi
python3 "$WERKZEUG" --vorpruefung "$MODUS"
# Im ganzen Netz darf niemand Fahrbefehle, Karte oder Standort senden; mit
# Antrieb dazu Freigabe im Auftrag und kein Start im Vordergrund.
VOR_START=(--vor-start --start-pid "$$")
if [ "$ANTRIEB" = "true" ]; then
    VOR_START+=(--antrieb)
fi
set +e
VOR_START_AUSGABE="$(python3 "$WERKZEUG" "${VOR_START[@]}")"
RC=$?
set -e
printf '%s\n' "$VOR_START_AUSGABE"
LETZTE="$(printf '%s\n' "$VOR_START_AUSGABE" | tail -n 1)"
if [ "$RC" -ne 0 ] || [ "$LETZTE" != "VOR DEM START: frei" ]; then
    echo "ABBRUCH: Vorprüfung im Netz nicht frei (Rückgabe $RC); nichts gestartet." >&2
    if [ "$RC" -eq 2 ]; then exit 2; fi
    exit 3
fi

ARGUMENTE=(karte:="$KARTE" antrieb:="$ANTRIEB" stillstand_bestaetigt:=true)
if [ -n "$ORDNER" ]; then
    ARGUMENTE+=(durchfahrten_ordner:="$ORDNER")
fi
if [ "$ANTRIEB" = "true" ]; then
    echo "Start Anlernen MIT Antrieb (Fernbedienung fährt direkt; ohne Nahbereichssensoren,"
    echo "ohne Kollisionsmonitor); Karte: $KARTE"
else
    echo "Start Anlernen OHNE Antrieb (Fahrbefehle erreichen niemanden); Karte: $KARTE"
fi
if [ -n "$LOG" ]; then
    echo "Protokoll: $LOG"
fi
echo "Amadeus nicht bewegen, bis 'python3 tools/kartierung/anlernen.py --zustand $MODUS'"
echo "BEREIT meldet."
echo "PID $$ (ros2 launch)."
if [ -n "$LOG" ]; then
    exec ros2 launch "$START" "${ARGUMENTE[@]}" > "$LOG" 2>&1
fi
exec ros2 launch "$START" "${ARGUMENTE[@]}"

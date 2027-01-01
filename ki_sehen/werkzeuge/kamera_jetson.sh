#!/usr/bin/env bash
# =====================================================================
#  kamera_jetson.sh  -  Mastkamera auf dem Jetson für die Suche (S-3)
# ---------------------------------------------------------------------
#    bash kamera_jetson.sh start      starten, warten bis sie bereit ist
#    bash kamera_jetson.sh zustand    läuft sie?
#    bash kamera_jetson.sh ende       mit genau einem SIGINT beenden
#
#  Dazu gehört bilder_auf_abruf.py: Es reicht dem Sucher ein Bildpaar nach dem
#  anderen, jeweils erst auf seine Anfrage. Fragt niemand, schweigt die Kamera.
#  Neben der Fahrsoftware, in eigener Umgebung: Sie lädt ihr Release selbst,
#  gleich was die aufrufende Shell geladen hat. Die Fahrsoftware braucht beide
#  nicht; sie lassen sich jederzeit beenden.
#
#  Erst starten, wenn die Fahrsoftware läuft: Deren Prüfung vor dem Start lehnt
#  jedes andere „ros2 launch“ ab. Vor dem Ende der Fahrsoftware beenden.
#
#  Rückgabe: 0 gut, 1 nicht bereit oder nicht beendet, 3 abgelehnt.
# =====================================================================
HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
D="${KAMERA_ORDNER:-$HOME/amadeus_suche}"
RELEASE="${KAMERA_RELEASE:-$HOME/.local/share/amadeus/releases/we1-10e1858074e7-r1}"
ROS="${KAMERA_ROS:-/opt/ros/humble/setup.bash}"
PROFIL="${KAMERA_PROFIL:-$HIER/oak_sehen.yaml}" BOTE="$HIER/bilder_auf_abruf.py"
# Lage dieser Kamera an diesem Roboter, gemessen in S-2 (18,0° nach unten, 2,1° gerollt)
NEIGUNG="${KAMERA_NEIGUNG:-0.3142}" ROLLEN="${KAMERA_ROLLEN:-0.0365}"
FRIST="${KAMERA_FRIST:-40}"

ablehnen() { echo "ABGELEHNT: $1" >&2; exit 3; }
pid() { cat "$D/$1.pid" 2>/dev/null; }
lebt() { local p; p=$(pid "$1") && [ -n "$p" ] && { tr '\0' ' ' < "/proc/$p/cmdline"; } 2>/dev/null | grep -q "$2"; }
laeuft() { lebt kamera oak.launch.py; }
bote() { lebt abruf bilder_auf_abruf.py; }

case "${1:-}" in
    start)
        for v in ROS_DOMAIN_ID RMW_IMPLEMENTATION CYCLONEDDS_URI; do       # über SSH lädt niemand die .bashrc
            [ -n "${!v:-}" ] || eval "$(grep -E "^[[:space:]]*export $v=" "$HOME/.bashrc" 2>/dev/null | tail -n 1)"
            [ -n "${!v:-}" ] || ablehnen "$v ist nicht gesetzt; die Kamera wäre sonst in einem anderen Netz"
            export "${v?}"; done
        for f in "$ROS" "$RELEASE/install/local_setup.bash" "$PROFIL" "$BOTE"; do [ -f "$f" ] || ablehnen "$f fehlt"; done
        { laeuft || bote; } && ablehnen "die Kamera läuft schon"
        mkdir -p "$D"
        unset AMENT_PREFIX_PATH CMAKE_PREFIX_PATH COLCON_PREFIX_PATH PYTHONPATH LD_LIBRARY_PATH
        # shellcheck disable=SC1090,SC1091
        source "$ROS" && source "$RELEASE/install/local_setup.bash" || ablehnen "Umgebung nicht ladbar"
        nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
            semantic_relay:=false external_rectifier:=false params_file:="$PROFIL" \
            cam_pitch:="$NEIGUNG" cam_roll:="$ROLLEN" > "$D/kamera.log" 2>&1 < /dev/null &
        echo $! > "$D/kamera.pid"
        nohup env --default-signal=INT python3 "$BOTE" > "$D/abruf.log" 2>&1 < /dev/null &
        echo $! > "$D/abruf.pid"
        for ((i = 0; i < FRIST; i++)); do
            grep -qs 'Camera ready!' "$D/kamera.log" && break
            laeuft || [ "$i" -lt 3 ] || break
            sleep 1; done
        exec bash "$0" zustand ;;
    zustand)
        laeuft || { echo "Die Kamera läuft nicht."; [ ! -f "$D/kamera.log" ] || tail -n 2 "$D/kamera.log" | cut -c1-200; exit 1; }
        grep -q 'Camera ready!' "$D/kamera.log" || { echo "Die Kamera läuft, ist aber nicht bereit."; exit 1; }
        bote || { echo "Die Kamera läuft, ist aber ohne bilder_auf_abruf.py:"; tail -n 2 "$D/abruf.log" | cut -c1-200; exit 1; }
        echo "Die Kamera ist bereit (Fehlerzeilen: $(grep -ciE '\[error\]|\[fatal\]' "$D/kamera.log"))." ;;
    ende)
        laeuft || bote || { echo "Die Kamera läuft nicht (mehr)."; exit 0; }
        bote && kill -INT "$(pid abruf)"
        laeuft && kill -INT "$(pid kamera)"
        for _ in $(seq 30); do laeuft || bote || { echo "Die Kamera ist beendet."; exit 0; }; sleep 1; done
        echo "Die Kamera läuft nach 30 s noch; kein weiteres Signal." >&2; exit 1 ;;
    *)
        sed -n '5,7s/^#  *//p' "$0" >&2; exit 3 ;;
esac

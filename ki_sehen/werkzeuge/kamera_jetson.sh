#!/usr/bin/env bash
# =====================================================================
#  kamera_jetson.sh  -  Mastkamera auf dem Jetson für die Suche (S-3)
# ---------------------------------------------------------------------
#    bash kamera_jetson.sh start      starten, warten bis sie bereit ist
#    bash kamera_jetson.sh zustand    läuft sie?
#    bash kamera_jetson.sh ende       mit genau einem SIGINT beenden
#
#  Neben der Fahrsoftware, in eigener Umgebung: Sie lädt ihr Release selbst,
#  gleich was die aufrufende Shell geladen hat. Sie sendet nur Bilder, und nur
#  wenn der Sucher zuhört. Die Fahrsoftware braucht sie nicht; sie lässt sich
#  jederzeit beenden.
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
PROFIL="${KAMERA_PROFIL:-$HIER/oak_sehen.yaml}"
# Lage dieser Kamera an diesem Roboter, gemessen in S-2 (18,0° nach unten, 2,1° gerollt)
NEIGUNG="${KAMERA_NEIGUNG:-0.3142}" ROLLEN="${KAMERA_ROLLEN:-0.0365}"
FRIST="${KAMERA_FRIST:-40}"

ablehnen() { echo "ABGELEHNT: $1" >&2; exit 3; }
pid() { cat "$D/kamera.pid" 2>/dev/null; }
laeuft() { local p; p=$(pid) && [ -n "$p" ] && tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | grep -q 'oak.launch.py'; }

case "${1:-}" in
    start)
        for v in ROS_DOMAIN_ID RMW_IMPLEMENTATION CYCLONEDDS_URI; do
            [ -n "${!v:-}" ] || ablehnen "$v ist nicht gesetzt; die Kamera wäre sonst in einem anderen Netz"; done
        for f in "$ROS" "$RELEASE/install/local_setup.bash" "$PROFIL"; do [ -f "$f" ] || ablehnen "$f fehlt"; done
        laeuft && ablehnen "die Kamera läuft schon"
        mkdir -p "$D"
        unset AMENT_PREFIX_PATH CMAKE_PREFIX_PATH COLCON_PREFIX_PATH PYTHONPATH LD_LIBRARY_PATH
        # shellcheck disable=SC1090,SC1091
        source "$ROS" && source "$RELEASE/install/local_setup.bash" || ablehnen "Umgebung nicht ladbar"
        nohup env --default-signal=INT ros2 launch robot_bringup oak.launch.py pointcloud:=false \
            semantic_relay:=false external_rectifier:=false params_file:="$PROFIL" \
            cam_pitch:="$NEIGUNG" cam_roll:="$ROLLEN" > "$D/kamera.log" 2>&1 < /dev/null &
        echo $! > "$D/kamera.pid"
        for ((i = 0; i < FRIST; i++)); do
            grep -q 'Camera ready!' "$D/kamera.log" && break
            laeuft || [ "$i" -lt 3 ] || break
            sleep 1; done
        exec bash "$0" zustand ;;
    zustand)
        laeuft || { echo "Die Kamera läuft nicht."; [ ! -f "$D/kamera.log" ] || tail -n 2 "$D/kamera.log" | cut -c1-200; exit 1; }
        grep -q 'Camera ready!' "$D/kamera.log" || { echo "Die Kamera läuft, ist aber nicht bereit."; exit 1; }
        echo "Die Kamera ist bereit (Fehlerzeilen: $(grep -ciE '\[error\]|\[fatal\]' "$D/kamera.log"))." ;;
    ende)
        laeuft || { echo "Die Kamera läuft nicht (mehr)."; exit 0; }
        p=$(pid); kill -INT "$p"
        for _ in $(seq 30); do laeuft || { echo "Die Kamera ist beendet."; exit 0; }; sleep 1; done
        echo "Die Kamera läuft nach 30 s noch; kein weiteres Signal." >&2; exit 1 ;;
    *)
        sed -n '5,7s/^#  *//p' "$0" >&2; exit 3 ;;
esac

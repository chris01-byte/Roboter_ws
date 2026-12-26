#!/usr/bin/env bash
# Nur nachsehen, was auf diesem Rechner für ki_sehen noch fehlt. Ändert nichts.
# Gehört zu EINRICHTEN.md (Rechner von null an einrichten).
#
#   bash ki_sehen/umgebung/pruefen.sh ki-rechner
#   bash ki_sehen/umgebung/pruefen.sh jetson
#
# Rückgabe 0: nichts fehlt. Die Ausgabe enthält keine Adressen und keine Namen.
set -u
rolle=${1:-}
wurzel=${PRUEFEN_WURZEL:-}      # nur für die Tests: ein nachgestelltes Dateisystem
sehen="$(cd "$(dirname "$0")/../.." && pwd)"
fehlt=0

ok()      { printf 'ok      %s\n' "$1"; }
fehlt()   { printf 'FEHLT   %s\n' "$1"; fehlt=$((fehlt + 1)); }
hinweis() { printf 'Hinweis %s\n' "$1"; }
da()      { command -v "$1" > /dev/null 2>&1; }

gemeinsam() {
    frei=$(df -Pk "$HOME" | awk 'NR==2 {print int($4 / 1048576)}')
    if [ "$frei" -ge "$1" ]; then ok "Platz: $frei GB frei"; else fehlt "Platz: nur $frei GB frei, nötig sind $1 GB"; fi
    if da git; then ok "git"; else fehlt "git (sudo apt install git)"; fi
    if [ -d "$sehen/install/semantic_perception" ]; then ok "Pakete gebaut"; else fehlt "Pakete noch nicht gebaut"; fi
    if [ -f "$HOME/.config/amadeus/cyclonedds_sehen.xml" ]; then
        ok "Netzwerkprofil"
    else
        fehlt "Netzwerkprofil (netz.sh)"
        funk=$(for n in /sys/class/net/*; do [ -d "$n/wireless" ] && basename "$n"; done | tr '\n' ' ')
        hinweis "WLAN-Schnittstelle hier: ${funk:-keine gefunden}"
    fi
}

ki_rechner() {
    if da nvidia-smi && karte=$(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2> /dev/null | head -1) \
        && [ -n "$karte" ]; then
        treiber=$(printf '%s' "$karte" | sed 's/.*, *//; s/\..*//')
        if [ "$treiber" -ge 580 ] 2> /dev/null; then
            ok "Grafikkarte: $karte"
        else
            fehlt "Grafiktreiber ab Fassung 580 (hier: $karte)"
        fi
    else
        fehlt "Grafiktreiber: nvidia-smi antwortet nicht"
    fi
    if da curl; then ok "curl"; else fehlt "curl (sudo apt install curl)"; fi
    if da pixi || [ -x "$HOME/.pixi/bin/pixi" ]; then ok "Pixi"; else fehlt "Pixi"; fi
    if [ -d "$sehen/ki_sehen/umgebung/.pixi/envs/default" ]; then ok "ROS-Umgebung"; else fehlt "ROS-Umgebung (pixi install)"; fi
    if [ -d "${HF_HOME:-$HOME/.cache/huggingface}/hub/models--iSEE-Laboratory--llmdet_base" ]; then
        ok "Modell llmdet base"
    else
        hinweis "Modell llmdet base wird beim ersten Start geladen (0,9 GB)"
    fi
    gemeinsam "$([ -d "$sehen/ki_sehen/umgebung/.pixi" ] && echo 3 || echo 25)"
}

jetson() {
    system=$(. "$wurzel/etc/os-release" 2> /dev/null; echo "${VERSION_ID:-unbekannt}")
    if [ "$system" = 22.04 ]; then ok "Ubuntu 22.04"; else fehlt "Ubuntu 22.04 (hier: $system)"; fi
    if [ -f "$wurzel/opt/ros/humble/setup.bash" ]; then ok "ROS 2 Humble"; else fehlt "ROS 2 Humble (Grundeinrichtung)"; fi
    pakete=()
    for p in ros-humble-depthai-ros-driver ros-humble-depth-image-proc ros-humble-cv-bridge \
        ros-humble-rmw-cyclonedds-cpp python3-colcon-common-extensions python3-numpy python3-opencv; do
        [ "$(dpkg-query -W -f '${Status}' "$p" 2> /dev/null)" = "install ok installed" ] || pakete+=("$p")
    done
    if [ ${#pakete[@]} -eq 0 ]; then ok "Kamera-Treiber und Werkzeuge"; else fehlt "sudo apt install ${pakete[*]}"; fi
    if grep -qs 03e7 "$wurzel"/etc/udev/rules.d/*.rules "$wurzel"/lib/udev/rules.d/*.rules; then
        ok "Zugriffsregel für die OAK"
    else
        fehlt "Zugriffsregel für die OAK (EINRICHTEN.md, Abschnitt 3)"
    fi
    if da lsusb && lsusb -d 03e7: > /dev/null 2>&1; then ok "OAK am USB"; else fehlt "OAK am USB nicht zu sehen: Kabel und Strom prüfen"; fi
    if laeuft=$(pgrep -a -f 'ros2 launch|component_container|base_hardware|controller_server|colcon build'); then
        hinweis "Hier läuft schon etwas, nichts davon beenden:"
        printf '%s\n' "$laeuft" | cut -c1-110 | sed 's/^/          /'
    else
        ok "kein anderer Start läuft"
    fi
    gemeinsam 5
}

case $rolle in
    ki-rechner) ki_rechner ;;
    jetson) jetson ;;
    *) sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
if [ "$fehlt" -eq 0 ]; then echo "Bereit: nichts fehlt."; else echo "Noch offen: $fehlt"; exit 1; fi

# ROS-Umgebung für ki_sehen laden, auf dem KI-Rechner und auf dem Jetson. Nur für
# Rechner, die nach EINRICHTEN.md eingerichtet sind:
#
#   source ~/roboter_ws_sehen/ki_sehen/umgebung/umgebung.sh
#
# KI-Rechner: ROS 2 Humble und Python aus Pixi (pixi.toml daneben). Jetson: das
# installierte ROS 2 Humble. Dazu Netzwerkprofil (netz.sh) und die gebauten Pakete.
# Vor jedem Befehl neu laden, wenn die Shell sich nichts merkt.
_sehen="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
_netz="$HOME/.config/amadeus/cyclonedds_sehen.xml"
export PATH="$HOME/.pixi/bin:$PATH"
if [ -d "$_sehen/ki_sehen/umgebung/.pixi/envs/default" ]; then
    eval "$(pixi shell-hook --shell bash --frozen --no-install --manifest-path "$_sehen/ki_sehen/umgebung/pixi.toml")"
elif [ -f /opt/ros/humble/setup.bash ]; then
    source /opt/ros/humble/setup.bash
else
    echo "umgebung.sh: kein ROS 2 Humble gefunden (EINRICHTEN.md)" >&2
fi
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-42}" RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
if [ -f "$_netz" ]; then
    export CYCLONEDDS_URI="file://$_netz"
else
    echo "umgebung.sh: noch kein Netzwerkprofil (netz.sh)" >&2
fi
[ -f "$_sehen/install/setup.bash" ] && source "$_sehen/install/setup.bash"
unset _sehen _netz

#!/usr/bin/env bash
# Netzwerkprofil für ROS über WLAN schreiben, auf jedem der beiden Rechner einmal:
#
#   bash ki_sehen/umgebung/netz.sh <WLAN-Schnittstelle> <Adresse des anderen Rechners>
#
# Schnittstelle und eigene Adresse zeigt: ip -br addr
# Das Profil liegt außerhalb des Repositorys, denn es enthält Adressen aus dem Heimnetz.
set -eu
if [ $# -ne 2 ]; then
    sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//' >&2
    exit 2
fi
schnittstelle=$1 gegenstelle=$2
if [ ! -e "/sys/class/net/$schnittstelle" ]; then
    echo "Die Schnittstelle $schnittstelle gibt es hier nicht. Vorhanden: $(ls /sys/class/net | tr '\n' ' ')" >&2
    exit 1
fi
if ! [[ $gegenstelle =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
    echo "$gegenstelle ist keine Adresse der Form 192.168.x.y" >&2
    exit 1
fi
ziel="$HOME/.config/amadeus/cyclonedds_sehen.xml"
mkdir -p "$(dirname "$ziel")"
cat > "$ziel" <<XML
<?xml version="1.0" encoding="UTF-8"?>
<!-- Erzeugt von ki_sehen/umgebung/netz.sh. Gehört nicht ins Repository. -->
<CycloneDDS xmlns="https://cdds.io/config">
  <Domain id="any">
    <General>
      <Interfaces><NetworkInterface name="$schnittstelle"/></Interfaces>
      <AllowMulticast>spdp</AllowMulticast>
    </General>
    <Discovery>
      <ParticipantIndex>auto</ParticipantIndex>
      <MaxAutoParticipantIndex>120</MaxAutoParticipantIndex>
      <Peers><Peer address="$gegenstelle"/></Peers>
    </Discovery>
    <Internal><Watermarks><WhcHigh>500kB</WhcHigh></Watermarks></Internal>
  </Domain>
</CycloneDDS>
XML
echo "Geschrieben: $ziel"

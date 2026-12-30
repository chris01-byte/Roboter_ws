#!/usr/bin/env bash
# =====================================================================
#  s3a_fahrsoftware.sh  -  Fahrsoftware OHNE ANTRIEB für die Versuche S-3a, S-3b
# ---------------------------------------------------------------------
#  Läuft auf dem Jetson; Ablauf: ki_sehen/AUFTRAG_S3A3.md. Benutzt nur die
#  vorhandenen Werkzeuge des Stands, der am Roboter liegt (K-6x), und ändert
#  dort nichts. Dieses Skript kennt kein --antrieb. Raumaufträge gehen nur mit
#  --ohne-antrieb hinaus: raumauftrag.py lehnt ab, sobald base_hardware läuft
#  oder jemand /cmd_vel empfängt. So rechnet die Software wie in der Fahrt, und
#  Amadeus bleibt stehen.
#
#    bash s3a_fahrsoftware.sh vorher                   nur nachsehen
#    bash s3a_fahrsoftware.sh start FASSUNG            starten, bis BEREIT
#    bash s3a_fahrsoftware.sh messen PHASE NAME        90 s im Stand messen
#    bash s3a_fahrsoftware.sh rechnen PHASE NAME RAUM  90 s mit Raumaufträgen
#    bash s3a_fahrsoftware.sh zustand KÜRZEL           bereit?
#    bash s3a_fahrsoftware.sh ende                     mit einem SIGINT beenden
#    bash s3a_fahrsoftware.sh bericht                  alles für den Bericht
#
#  Eine frische Shell nehmen, nicht die der Kamera (~/roboter_ws).
#  Rückgabe: 0 gut, 1 nicht bereit oder nicht beendet, 3 abgelehnt.
# =====================================================================
D="${S3A_ORDNER:-$HOME/amadeus_kamera_s3}"
STAND="$HOME/roboter_worktrees/selbstheilung-v2"
UMGEBUNG="$HOME/roboter_worktrees/k6x.env"
BAU="${S3A_BAU:-45d8e82}"                 # Commit, aus dem K-6x gebaut ist
SEKUNDEN="${S3A_SEKUNDEN:-90}"
HOCHFAHREN="${S3A_HOCHFAHREN:-75}"
PAUSE="${S3A_PAUSE:-30}"
VORLAUF="${S3A_VORLAUF:-10}"               # so lange rechnen, bevor gemessen wird
T=tools/kartierung
SCHALTER=(--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung
          --freikommen --sensorheilung --weiterfahren)
# Ab diesen Lücken hält die Fahrsoftware selbst an: Radsensoren
# (encoder_stale_timeout_s), Laser und Odometrie (localization_guard).
FRISTEN=(--frist /fusion/hwt601/wheel_odom_raw=0.18 --frist /scan_normiert=0.75 --frist /odom=0.5)

ablehnen() { echo "ABGELEHNT: $1" >&2; exit 3; }

laden() {
    [ -d "$STAND" ] && [ -f "$UMGEBUNG" ] || ablehnen "Stand K-6x fehlt ($STAND, $UMGEBUNG)"
    printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -q '/roboter_ws/install' &&
        ablehnen "in dieser Shell ist ~/roboter_ws geladen; eine frische Shell nehmen"
    mkdir -p "$D" && cd "$STAND" || exit 3
    # shellcheck disable=SC1090
    source "$UMGEBUNG"
    local v
    for v in ROS_DOMAIN_ID RMW_IMPLEMENTATION CYCLONEDDS_URI; do    # sonst misst man ins Leere (S-3a, D2)
        [ -n "${!v:-}" ] || ablehnen "$v ist nicht gesetzt; über SSH wird die .bashrc nicht geladen"; done
}

laeuft() {                                # der eigene Start, an seiner Befehlszeile erkannt
    local p; p=$(cat "$D/raumfahrt.pid" 2>/dev/null) || return 1
    tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | grep -q 'raumfahrt'
}

gruende() {                               # letzte Zeile ganz, jeder Grund für sich (S-3a, Teil 3)
    tail -n 1 "$1" | sed 's/; /;\n    /g'
    ! tail -n 1 "$1" | grep -q 'encoderkonfiguration_ungueltig' ||
        echo "    -> Die Radsensoren antworten nicht. Ist der Not-Halt am Roboter gedrückt?"
}

zustand() {
    python3 "$T/raumfahrt_pruefen.py" --zustand --ohne-antrieb "${SCHALTER[@]}" > "$D/zustand_$1.txt" 2>&1
    grep '^Raumfahrt möglich nach' "$D/zustand_$1.txt" | cut -c1-300
    gruende "$D/zustand_$1.txt"
    tail -n 1 "$D/zustand_$1.txt" | grep -q '^BEREIT (ohne Antrieb)'
}

bis_bereit() {                            # KÜRZEL VERSUCHE; nach einem Auftrag dauert es manchmal kurz
    local v
    for ((v = 1; v <= $2; v++)); do
        zustand "$1" && return 0
        [ "$v" = "$2" ] || sleep "$PAUSE"; done
    return 1
}

messen() {
    python3 "$D/last_messen.py" --ablage "$D/last.json" --phase "$1" --name "$2" \
        --sekunden "$SEKUNDEN" "${FRISTEN[@]}"
}

auftraege() {                             # Raumaufträge hintereinander, bis die Zeit um ist
    local ende=$((SECONDS + SEKUNDEN + VORLAUF + 5)) beginn
    while [ "$SECONDS" -lt "$ende" ]; do
        beginn=$SECONDS
        python3 "$T/raumauftrag.py" --raum "$1" --ohne-antrieb --dauer 40
        echo "DAUER $((SECONDS - beginn))"
        sleep 1
    done
}

case "${1:-}" in
    vorher)
        laden
        python3 "$T/roboterknoten.py" || ablehnen "es laufen schon Knoten von Amadeus"
        [ -z "$(git status --short)" ] || ablehnen "die Arbeitskopie $STAND ist verändert"
        git diff --quiet "$BAU" -- src "$T" || ablehnen "der Stand in $STAND ist nicht K-6x ($BAU)"
        for f in "$D/last_messen.py" "$HOME/amadeus_kamera_s2/oak_params_s2.yaml"; do
            [ -f "$f" ] || ablehnen "$f fehlt"; done
        echo "Stand K-6x, nichts läuft, alle Dateien da." ;;
    start)
        [ -n "${2:-}" ] || ablehnen "start braucht die Fassung der Karte"
        laden
        laeuft && ablehnen "die Fahrsoftware läuft schon"
        python3 "$T/raumfahrt_pruefen.py" --vor-start "${SCHALTER[@]}" > "$D/vor_start.txt" 2>&1
        tail -n 1 "$D/vor_start.txt" | cut -c1-400
        nohup env --default-signal=INT bash "$T/start_raumfahrt.sh" --steht-still "${SCHALTER[@]}" \
            --fassung "$2" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
        echo $! > "$D/raumfahrt.pid"
        sleep "$HOCHFAHREN"
        laeuft || { tail -n 3 "$D/start.txt" | cut -c1-300; echo "Nicht gestartet." >&2; exit 1; }
        bis_bereit a 5 || exit 1 ;;
    zustand)
        laden; zustand "${2:-x}" ;;
    messen)
        [ -n "${3:-}" ] || ablehnen "messen braucht PHASE und NAME"
        laden; messen "$2" "$3" ;;
    rechnen)
        [ -n "${4:-}" ] || ablehnen "rechnen braucht PHASE, NAME und RAUM"
        laden
        bis_bereit "$2" 3 || { echo "Nicht bereit, kein Raumauftrag geschickt." >&2; exit 1; }
        auftraege "$4" > "$D/auftraege_$2.txt" 2>&1 &
        sleep "$VORLAUF"
        messen "$2" "$3"
        wait
        python3 "$T/raumauftrag.py" --abbrechen > /dev/null 2>&1
        {
            awk -v p="$2" '/GESENDET \(genau einmal\)/ { g = 1 } /ABGELEHNT|DATEN FEHLEN/ { a = 1 }
                /^DAUER/ { n++; s += $2; gn += g; an += a; g = a = 0 }
                END { printf "Phase %s: %d Raumaufträge gesendet, %d abgelehnt, im Mittel %.0f s\n", p, gn, an, n ? s / n : 0 }' \
                "$D/auftraege_$2.txt"
            grep -oE 'Raumfahrt beendet: [^.]*|ABGELEHNT[^(]*|DATEN FEHLEN[^(]*' "$D/auftraege_$2.txt" |
                cut -c1-160 | sort | uniq -c | sort -rn | head -n 3
        } | tee "$D/zahl_$2.txt" ;;
    ende)
        laden
        laeuft || { echo "Die Fahrsoftware läuft nicht (mehr)."; exit 0; }
        kill -INT "$(cat "$D/raumfahrt.pid")"
        for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18; do
            sleep 5
            if python3 "$T/karte_ansehen_pruefen.py" --laeuft > "$D/ende.txt" 2>&1; then
                tail -n 1 "$D/ende.txt"; exit 0; fi; done
        echo "Nach 90 s läuft noch etwas; kein weiteres Signal:" >&2
        cut -c1-200 "$D/ende.txt" >&2; exit 1 ;;
    bericht)
        python3 "$D/last_messen.py" --bericht --ablage "$D/last.json"
        cat "$D"/zahl_*.txt 2>/dev/null
        for f in "$D"/zustand_*.txt; do
            [ -f "$f" ] && { printf '%s: ' "$(basename "$f" .txt)"; gruende "$f"; }; done
        [ -f "$D/raumfahrt.log" ] &&
            echo "Sensorprüfung hielt an: $(grep -c 'Sensorpruefung haelt an' "$D/raumfahrt.log")-mal; Fehlerzeilen: $(grep -c '\[ERROR\]' "$D/raumfahrt.log")"
        exit 0 ;;
    *)
        sed -n '12,18s/^#  *//p' "$0" >&2; exit 3 ;;
esac

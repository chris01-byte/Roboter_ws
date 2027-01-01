#!/usr/bin/env bash
# =====================================================================
#  s3_suche.sh  -  Erste Suche mit Fahrt (S-3): alles, was auf dem Jetson läuft
# ---------------------------------------------------------------------
#  Ablauf, Regeln und Freigabe stehen im Auftrag K-6z
#  (docs/handkartierung/AUFTRAG.md). Benutzt die vorhandenen Werkzeuge der
#  Fahrsoftware im Stand K-7 und ändert dort nichts. Es schickt keine
#  Raumaufträge und keine Fahrbefehle: Fahrten tippt nur Christopher in der App.
#  Mit Antrieb startet start_raumfahrt.sh nur, wenn in der Überschrift des
#  Auftrags die Freigabe mit Datum steht; das prüft es selbst.
#
#    bash s3_suche.sh pruefen                  nur nachsehen
#    bash s3_suche.sh start ohne FASSUNG       Fahrsoftware ohne Antrieb, bis BEREIT
#    bash s3_suche.sh start antrieb FASSUNG    dasselbe mit Antrieb
#    bash s3_suche.sh suche                    Kamera und Mitschrift dazu
#    bash s3_suche.sh lesen                    bis zu 45 s auf Neues warten, dann eine Lesung
#    bash s3_suche.sh ende                     Fahrsoftware und Kamera beenden
#    bash s3_suche.sh bericht                  Mitschrift und Zähler aller Starts
#
#  Rückgabe: 0 gut, 1 nicht bereit oder nicht beendet, 3 abgelehnt.
# =====================================================================
HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STAND="$HOME/roboter_worktrees/selbstheilung-v2"
UMGEBUNG="${S3_UMGEBUNG:-$HOME/roboter_worktrees/k7.env}"
BAU="${S3_BAU:-abcb649e}"                  # Commit, aus dem K-7 gebaut ist
HOCHFAHREN="${S3_HOCHFAHREN:-60}" VERSUCHE="${S3_VERSUCHE:-8}" PAUSE="${S3_PAUSE:-20}"
WARTEN="${S3_WARTEN:-45}"
STARTS=3                                   # so oft höchstens mit Antrieb
T=tools/kartierung
SCHALTER=(--wiederfinden selbst --heck-bestaetigt --bewegung-scharf --einparken --annaeherung
          --freikommen --sensorheilung --weiterfahren)
SUCHER="$HIER/suche_mitlesen.py" KAMERA="$HIER/kamera_jetson.sh"
export KAMERA_ORDNER="$HIER"

ablehnen() { echo "ABGELEHNT: $1" >&2; exit 3; }
ohne_heim() { sed "s|$HOME|~|g"; }

laden() {
    [ -d "$STAND" ] && [ -f "$UMGEBUNG" ] || ablehnen "Stand K-7 fehlt ($STAND, $UMGEBUNG)"
    printenv AMENT_PREFIX_PATH | tr ':' '\n' | grep -q '/roboter_ws/install' &&
        ablehnen "in dieser Shell ist ~/roboter_ws geladen; eine frische Shell nehmen"
    # shellcheck disable=SC1090
    source "$UMGEBUNG"
    local v
    for v in ROS_DOMAIN_ID RMW_IMPLEMENTATION CYCLONEDDS_URI; do    # sonst sähe der Sucher Amadeus nicht
        [ -n "${!v:-}" ] || eval "$(grep -E "^[[:space:]]*export $v=" "$HOME/.bashrc" 2>/dev/null | tail -n 1)"
        [ -n "${!v:-}" ] || ablehnen "$v ist nicht gesetzt und steht nicht in ~/.bashrc"; done
    [ -n "${SH_PR:-}" ] || ablehnen "$UMGEBUNG nennt keinen Prüfordner (SH_PR)"
    PR="$SH_PR/k6z"
    mkdir -p "$PR" && cd "$STAND" || exit 3
}

aktuell() {                               # der Ordner des letzten Starts
    D=$(cat "$PR/aktuell" 2>/dev/null) && [ -d "$D" ] || ablehnen "noch kein Start in dieser Sitzung"
    ART=$(cat "$D/art"); [ "$ART" = antrieb ] && WIE=--antrieb || WIE=--ohne-antrieb
}

laeuft() {                                # der eigene Start, an seiner Befehlszeile erkannt
    local p; p=$(cat "$D/raumfahrt.pid" 2>/dev/null) || return 1
    tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | grep -q 'launch .*raumfahrt.launch.py'
}

zustand() {                               # DATEI; Kamera und Sucher daneben sind erlaubt
    local v rc
    for v in 1 2; do                      # Ernstes wird gleich noch einmal gelesen
        python3 "$T/raumfahrt_pruefen.py" --zustand "$WIE" "${SCHALTER[@]}" > "$D/$1" 2>&1
        python3 "$SUCHER" zustand "$D/$1" "$WIE" > "$D/$1.kurz"; rc=$?
        grep -q '^NICHT BEREIT, ERNST' "$D/$1.kurz" || return $rc; done
    return $rc
}

zaehle() { cat "$D/raumfahrt.log" 2>/dev/null | grep -c -- "$1"; }          # auch ohne Datei eine Zahl
fahrten_zu_ende() { cat "$D"/beob[0-9]*.txt 2>/dev/null | grep -cE 'ERGEBNIS: (Mission|Raumfahrt)'; }
halte() { cat "$D/halte.txt" 2>/dev/null | grep -cE -- "$1"; }
URTEIL=' GESEHEN: ' SONST='gefunden: |KEIN SUCHER|wieder da'

zaehler() {
    echo "Seit dem Start: Rückfahrten $(grep -E 'Freikommen Anfrage [0-9]+: ' "$D/raumfahrt.log" 2>/dev/null | grep -vc ', 0\.00 m zurueck'), \
klemmt $(zaehle 'Einparken: klemmt in der engen Tür'), wartet vor einer Tür $(zaehle 'Einparken: wartet, kein Weg'), \
Halte der Radsensoren $(zaehle 'Sensorpruefung haelt an'), von selbst weiter $(zaehle 'Raumfahrt geht von selbst weiter'), \
Standort entzogen $(zaehle 'Wiederfinden: Freigabe entzogen'); Last $(cut -d' ' -f1-3 /proc/loadavg)"
}

case "${1:-}" in
    pruefen)
        laden
        python3 "$T/roboterknoten.py" || ablehnen "es laufen schon Knoten von Amadeus"
        python3 "$T/karte_ansehen_pruefen.py" --laeuft || ablehnen "es läuft noch etwas (auch eine Kamera zählt)"
        [ -z "$(git status --short)" ] || ablehnen "die Arbeitskopie $STAND ist verändert"
        git diff --quiet "$BAU" -- src "$T" || ablehnen "der Code in $STAND ist nicht K-7 ($BAU)"
        for f in "$SUCHER" "$KAMERA" "$HIER/oak_sehen.yaml"; do [ -f "$f" ] || ablehnen "$f fehlt"; done
        frei=$(df -B1G --output=avail "$PR" | tail -n 1 | tr -d ' ')
        [ "$frei" -ge 5 ] || ablehnen "nur $frei GB frei"
        python3 "$SUCHER" warten "${S3_SUCHER_S:-30}" ||
            ablehnen "ohne Sucher keine Suche (hier Netz $ROS_DOMAIN_ID, ${CYCLONEDDS_URI##*/})"
        echo "Alles da: Stand K-7 ($(basename "$SH_REL")), nichts läuft, der Sucher ist da, $frei GB frei." ;;
    start)
        ART="${2:-}"; [ "$ART" = ohne ] || [ "$ART" = antrieb ] || ablehnen "start ohne FASSUNG oder start antrieb FASSUNG"
        [ -n "${3:-}" ] || ablehnen "start braucht die Fassung der Karte"
        laden
        if [ -f "$PR/aktuell" ]; then D=$(cat "$PR/aktuell"); laeuft && ablehnen "die Fahrsoftware läuft schon"; fi
        bash "$KAMERA" zustand > /dev/null 2>&1 && ablehnen "die Kamera läuft schon; sie kommt nach der Fahrsoftware"
        n=1; while [ -e "$PR/$ART$n" ]; do n=$((n + 1)); done
        [ "$ART" = ohne ] || [ "$n" -le "$STARTS" ] || ablehnen "schon $STARTS Starts mit Antrieb in dieser Sitzung"
        D="$PR/$ART$n"; mkdir "$D" && echo "$ART" > "$D/art" && echo "$D" > "$PR/aktuell" && aktuell
        ANTRIEB=(); [ "$ART" = ohne ] || ANTRIEB=(--antrieb)
        python3 "$T/raumfahrt_pruefen.py" --vor-start "${SCHALTER[@]}" > "$D/vor_start.txt" 2>&1 ||
            { tail -n 1 "$D/vor_start.txt" | ohne_heim | sed 's/; /\n    /g'; echo "Nichts gestartet."; exit 1; }
        grep '^Nebenprogramme' "$D/vor_start.txt" | cut -c1-300
        nohup env --default-signal=INT bash "$T/start_raumfahrt.sh" --steht-still "${ANTRIEB[@]}" "${SCHALTER[@]}" \
            --fassung "$3" --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
        echo $! > "$D/raumfahrt.pid"
        sleep "$HOCHFAHREN"
        laeuft || { tail -n 3 "$D/start.txt" | ohne_heim | cut -c1-600; echo "Nicht gestartet, es läuft nichts."; exit 1; }
        for ((v = 1; v <= VERSUCHE; v++)); do
            zustand "zustand_start$v.txt" && break
            [ "$v" = "$VERSUCHE" ] || sleep "$PAUSE"; done
        cat "$D/zustand_start$((v > VERSUCHE ? VERSUCHE : v)).txt.kurz"
        grep '^Raumfahrt möglich nach' "$D/zustand_start$((v > VERSUCHE ? VERSUCHE : v)).txt" | cut -c1-300
        [ "$v" -le "$VERSUCHE" ] || { echo "Die Fahrsoftware läuft noch ($(basename "$D"))."; exit 1; } ;;
    suche)
        laden; aktuell
        laeuft || ablehnen "die Fahrsoftware läuft nicht"
        bash "$KAMERA" start || { echo "KEINE KAMERA; die Fahrsoftware läuft noch."; exit 1; }
        python3 "$SUCHER" warten 30 || { echo "KEIN SUCHER; Fahrsoftware und Kamera laufen noch."; exit 1; }
        nohup python3 "$SUCHER" mitlesen --datei "$D/halte.txt" > "$D/mitlesen.txt" 2>&1 < /dev/null &
        echo $! > "$D/mitlesen.pid"
        if [ "$ART" = antrieb ]; then     # beides endet von selbst mit dem Start
            P=$(cat "$D/raumfahrt.pid"); export D P T
            nohup python3 "$T/raumfahrt_messung.py" aufzeichnen --ausgabe "$D/aufz" --hoechstens 3600 \
                --solange-pid "$P" > "$D/aufz.txt" 2>&1 < /dev/null &
            echo $! > "$D/aufz.pid"
            nohup bash -c 'for i in $(seq 1 60); do [ -d "/proc/$P" ] || break
                python3 "$T/raumauftrag.py" --beobachten 120 > "$D/beob$i.txt" 2>&1 < /dev/null; done' \
                > /dev/null 2>&1 < /dev/null &
            echo $! > "$D/beob.pid"
        fi
        for ((i = 0; i < ${S3_ERSTER_HALT:-120}; i += 2)); do [ "$(halte "$URTEIL")" -gt 0 ] && break; sleep 2; done
        cat "$D/halte.txt"
        echo "0 $(halte "$URTEIL") $(halte "$SONST") $(halte .) 0" > "$D/merker"
        [ "$ART" = ohne ] || { zustand zustand_suche.txt; cat "$D/zustand_suche.txt.kurz"; }
        grep -q 'GENUG GESEHEN' "$D/halte.txt" || { echo "Der Sucher hat noch nicht genug gesehen; alles läuft noch."; exit 1; } ;;
    lesen)
        laden; aktuell
        laeuft || { echo "DIE FAHRSOFTWARE LÄUFT NICHT MEHR."; tail -n 2 "$D/start.txt" | ohne_heim | cut -c1-300; exit 1; }
        read -r f0 u0 s0 z0 n < <(cat "$D/merker" 2>/dev/null || echo 0 0 0 0 0)
        ende=$((SECONDS + WARTEN)) neu=
        while [ "$SECONDS" -lt "$ende" ] && [ "$(halte "$URTEIL")" = "$u0" ] && laeuft; do
            # Nach einer Ankunft oder einem Fund fehlt meist nur noch das Ergebnis des Halts.
            [ -n "$neu" ] || { [ "$(fahrten_zu_ende)" = "$f0" ] && [ "$(halte "$SONST")" = "$s0" ]; } ||
                { neu=ja; [ $((SECONDS + 15)) -ge "$ende" ] || ende=$((SECONDS + 15)); }
            sleep 2; done
        n=$((n + 1)); f=$(fahrten_zu_ende) u=$(halte "$URTEIL") s=$(halte "$SONST") z=$(halte .)
        echo "== $(date +%T), $(basename "$D"), Lesung $n"
        [ "$f" = "$f0" ] || echo "FAHRT ZU ENDE ($f in diesem Start)"
        grep -hE "Fahrt zu '|lehnt ab|ERGEBNIS: (Mission|Raumfahrt)" /dev/null $(ls "$D"/beob[0-9]*.txt 2>/dev/null | sort -V) |
            tail -n 3 | cut -c1-240
        [ "$u" = "$u0" ] || echo "HALT AUSGEWERTET"
        tail -n "+$((z0 + 1))" "$D/halte.txt" 2>/dev/null | tail -n 8 | cut -c1-260
        zustand "zustand_lesen$n.txt"; cat "$D/zustand_lesen$n.txt.kurz"
        grep '^Mission:' "$D/zustand_lesen$n.txt" | cut -c1-200
        grep '^HWT-Verlauf' "$D/zustand_lesen$n.txt" | grep 'verriegelt' | grep -v 'verriegelt nein' | sed 's/^/SENSOREN GESPERRT: /' | cut -c1-300
        zaehler
        echo "$f $u $s $z $n" > "$D/merker" ;;
    ende)
        laden; aktuell
        if laeuft; then kill -INT "$(cat "$D/raumfahrt.pid")"; echo "SIGINT an die Fahrsoftware"
        else echo "Die Fahrsoftware läuft nicht (mehr)."; fi
        bash "$KAMERA" ende
        M=$(cat "$D/mitlesen.pid" 2>/dev/null)
        [ -n "$M" ] && tr '\0' ' ' < "/proc/$M/cmdline" 2>/dev/null | grep -q 'suche_mitlesen.py mitlesen' && kill -INT "$M"
        for ((i = 0; i < 90; i += 3)); do
            python3 "$T/karte_ansehen_pruefen.py" --laeuft > "$D/ende.txt" 2>&1 && break; sleep 3; done
        ohne_heim < "$D/ende.txt" | cut -c1-200
        grep -q '^Nichts läuft' "$D/ende.txt" || { echo "NACH 90 S LÄUFT NOCH ETWAS; kein weiteres Signal."; exit 1; }
        for w in aufz beob; do Q=$(cat "$D/$w.pid" 2>/dev/null) || continue
            for ((i = 0; i < 150; i += 2)); do [ -d "/proc/$Q" ] || break; sleep 2; done
            [ -d "/proc/$Q" ] && echo "$w: LÄUFT NOCH"; done
        echo "Beendet. Fehlerzeilen $(zaehle '\[ERROR\]'), Traceback $(zaehle Traceback)" ;;
    bericht)
        laden
        for D in $(ls -d "$PR"/ohne[0-9]* "$PR"/antrieb[0-9]* 2>/dev/null | sort -V); do
            echo "== $(basename "$D")"
            grep '^Nebenprogramme' "$D/vor_start.txt" | cut -c1-300
            cat "$D/halte.txt" 2>/dev/null
            [ ! -f "$D/raumfahrt.log" ] || { zaehler | sed 's/; Last .*//'
                echo "Fehlerzeilen $(zaehle '\[ERROR\]'), Traceback $(zaehle Traceback), collision ahead $(zaehle 'collision ahead'), Motoren stumm $(zaehle 'Motoren haben laenger als')"; }
        done
        echo "== Kamera"; grep -iE 'error|warn' "$HIER/kamera.log" 2>/dev/null | cut -c1-160 | sort | uniq -c | sort -rn | head -n 5 ;;
    *)
        sed -n '13,19s/^#  *//p' "$0" >&2; exit 3 ;;
esac

#!/usr/bin/env bash
# =====================================================================
#  start_raumfahrt.sh  -  Raumfahrt auf der Handkarte starten (Stufe K-6b)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/
#  KONZEPT.md, Abschnitte 9 und 10.6). Startet raumfahrt.launch.py mit
#  einer gespeicherten Fassung: Laser, Kreisel, Radsensoren, EKF,
#  Kartenserver, Wiederfinden (AMCL mit Wächter und Vollscan), Nav2 mit
#  dem Laser für neue Hindernisse, Kollisionsmonitor NUR mit dem Laser,
#  Fahrtor, NOT-AUS-Wächter, mission_manager (go_to_room), Kartenspeicher,
#  Raumspeicher und die Verbindung zur App (Modus raumfahrt).
#  KEINE Nahbereichssensoren, KEINE Kamera, kein SLAM, kein Erkunder.
#
#  Vorgabe OHNE Antrieb: Nur der Leser der Radsensoren läuft (liest das
#  RS485, schreibt nichts); Nav2 und Kollisionsmonitor rechnen, aber
#  niemand nimmt /cmd_vel ab.
#  --antrieb:     der Antrieb wird bestromt; ein Raumauftrag fährt Amadeus
#                 selbst, ohne Nahbereichssensoren (der Laser sieht nur
#                 etwa 75 cm über dem Boden), niemand geht mit. NUR mit der
#                 festgehaltenen Freigabe des aktuellen Auftrags
#                 (docs/handkartierung/AUFTRAG.md) und nachdem die Prüfung
#                 ohne Antrieb bestanden ist; der NOT-AUS der App muss
#                 wirken. Die Vorprüfung startet nur, wenn die erste
#                 Überschrift von AUFTRAG.md genau so heißt:
#                   # Aktueller Auftrag der Handkartierung: K-6… – TITEL
#                     (mit Antrieb, freigegeben am TT.MM.JJJJ)
#                 (eine Zeile; genau eine Stufe K-6… am Anfang, die
#                 datierte Freigabe genau einmal und ganz am Ende). Das
#                 Datum gilt höchstens 14 Tage und darf nicht in der Zukunft
#                 liegen, gemessen am lokalen Datum dieses Rechners, ohne
#                 Toleranz für eine falsch gehende Uhr (dann die Uhr
#                 richten). Nie „ohne Antrieb“, „motorlos“, „nur lesen“ oder
#                 eine starke Sperre (etwa „nicht freigegeben“, „widerrufen“);
#                 die ganze Regel steht in tools/kartierung/README.md
#                 („Raumfahrt auf der Handkarte“). Außerdem läuft der
#                 Start nicht im Vordergrund eines Terminals (Strg+C träfe
#                 alle Knoten zugleich), und ein Abbruch des Terminals
#                 (SIGHUP) kann den Antrieb nicht ohne Stoppbefehl beenden.
#  --steht-still: Pflicht. Der Kreisel misst nach dem Start seinen
#                 Nullpunkt (etwa 25-30 s); Amadeus darf so lange nicht
#                 bewegt werden, erst wenn
#                 `raumfahrt_pruefen.py --zustand` BEREIT meldet.
#  --fassung AUSWAHL: Pflicht. Fassung aus dem Kartenspeicher (NAME/VERSION,
#                 Pfad oder Anfang des Fingerabdrucks, wie bei
#                 start_karte_ansehen.sh); der Auftrag nennt sie. Keine
#                 stille Wahl der neuesten Fassung.
#  --log DATEI:   Ausgabe von ros2 launch in diese Datei (sonst hierher).
#  --wiederfinden STUFE: Schalter des Pakets Wiederfinden (KONZEPT 10.15),
#                 als wiederfinden:=STUFE an raumfahrt.launch.py; ohne die
#                 Option wird das Argument nicht übergeben (Vorgabe der
#                 Startdatei: aus, wie vor dem Paket). In diesem Stand
#                 startbar: aus, beobachten (laufende Lageprüfung nur als
#                 Status, niemand handelt danach), pruefen (die
#                 Lageprüfung ist Freigabebedingung des Wächters; nach einem
#                 Standortverlust hält das Fahrtor bis zum Neustart) und
#                 suchen (dazu sucht der Wächter nach einem Verlust im Stand
#                 von selbst neu, ohne Neustart) und umsehen (dazu darf der
#                 Wächter nach einem erschöpften Suchauftrag ein
#                 Umsehen-Fenster öffnen; ohne --heck-bestaetigt lehnt der
#                 Umsehen-Knoten jedes Fenster ab, Amadeus dreht nicht;
#                 auch mit --antrieb) und selbst (KONZEPT 10.42; nur mit
#                 --heck-bestaetigt, auch mit --antrieb: Kennt Amadeus
#                 seinen Standort nicht, sucht er ihn mit kurzen Bewegungen
#                 – Drehen auf der Stelle, höchstens 0,30 m vorwärts – auch
#                 GLEICH NACH DEM START und ohne Raumauftrag, und gibt nicht
#                 auf; im Stand rückt er den Standort nach) – pruefen
#                 NUR OHNE --antrieb: Entscheidung des Integrators 3.8
#                 (KONZEPT 10.16), pruefen geht nur zusammen mit suchen mit
#                 Antrieb an den Roboter; mit --antrieb also --wiederfinden
#                 suchen, das pruefen einschließt
#                 (WIEDERFINDEN_NUR_OHNE_ANTRIEB): Abbruch mit Rückgabe 3,
#                 nichts gestartet.
#                 Die Stufen stehen in raumfahrt_kern.launch.py
#                 (WIEDERFINDEN_STUFEN, WIEDERFINDEN_GEBAUT); Kern und
#                 raumfahrt.launch.py prüfen sie noch einmal.
#                 Dieselbe Stufe geht an die Vorprüfung
#                 (raumfahrt_pruefen.py --vor-start --wiederfinden STUFE),
#                 und die Zeile zum Zustand nennt sie für --zustand.
#  --bewegung-scharf: Zusatz des Pakets Wiederfinden (Kern:
#                 WIEDERFINDEN_ZUSAETZE, gebaut: WIEDERFINDEN_ZUSAETZE_GEBAUT),
#                 als wiederfinden_bewegung_scharf:=true an raumfahrt.launch.py;
#                 ohne die Option wird das Argument nicht übergeben (Vorgabe
#                 false). Nur mit --wiederfinden pruefen, suchen, umsehen oder
#                 selbst (sonst Abbruch mit Rückgabe 3, nichts gestartet); die Regel
#                 „pruefen nur ohne --antrieb“ gilt weiter. Wirkung: Bewegung
#                 ohne Fahrbefehl entzieht die Standortfreigabe des Wächters
#                 (mit suchen und umsehen sucht er nach Stillstand neu, mit
#                 pruefen bleibt
#                 das Fahrtor bis zum Neustart zu). Gerades Schieben ohne
#                 Drehung bemerkt er nicht (die Odometrie zeigt beim Anheben
#                 und Schieben über die Stützräder 0 m Weg). Die Option geht
#                 auch an die Vorprüfung und in die Zeile zum Zustand.
#  --heck-bestaetigt: Zusatz des Pakets Wiederfinden (Kern:
#                 WIEDERFINDEN_ZUSAETZE_GEBAUT, WIEDERFINDEN_ZUSATZ_WEITERE),
#                 als wiederfinden_heck_bestaetigt:=true an raumfahrt.launch.py;
#                 ohne die Option wird das Argument nicht übergeben (Vorgabe
#                 false). Nur mit --wiederfinden umsehen oder selbst (dort
#                 Pflicht; sonst Abbruch mit
#                 Rückgabe 3, nichts gestartet). Wirkung: Beim Umsehen dreht
#                 Amadeus von selbst auf der Stelle (Fahrtor
#                 allow_look_around_unseen_rear, Umsehen-Knoten
#                 rear_unseen_confirmed), obwohl der Laser den Bereich direkt
#                 hinter ihm nie sieht; der Projektinhaber hat dem zugestimmt
#                 (KONZEPT 10.18). Nach dem Absetzen nicht direkt hinter ihm
#                 stehen bleiben. Die Option geht auch an die Vorprüfung und
#                 in die Zeile zum Zustand.
#  --freikommen:  Schalter des Pakets Freikommen (KONZEPT 10.15), als
#                 freikommen:=true an raumfahrt.launch.py; ohne die Option
#                 wird das Argument nicht übergeben (Vorgabe false). Amadeus
#                 setzt an einer Engstelle selbst kurz zurück: gerade,
#                 höchstens 0,40 m, nur auf der eben vorwärts gefahrenen
#                 Spur, nur mit bestätigter Lage. Nach hinten sieht er
#                 nichts: hinter ihm nichts abstellen, solange er an einer
#                 Engstelle steht. Nur mit --wiederfinden pruefen, suchen,
#                 umsehen oder selbst (sonst Abbruch mit Rückgabe 3, nichts
#                 gestartet). Mit --antrieb abgelehnt (Rückgabe 3), solange
#                 die Antriebsprobe rückwärts nicht belegt ist
#                 (robot_navigation.freikommen_spur.RUECKWAERTS_PROBE in der
#                 geladenen Umgebung; Entscheidung des Integrators 4.10); der
#                 Kern prüft das noch einmal. Die Option geht auch an die
#                 Vorprüfung (raumfahrt_pruefen.py --vor-start --freikommen)
#                 und in die Zeile zum Zustand. Zusammen mit --annaeherung
#                 (KONZEPT 10.44): Klemmt er an einer engen Tür, setzt er
#                 höchstens 0,24 m mit 2 cm/s zurück, nur wo sein Gehäuse eben
#                 war, und setzt versetzt neu an; an anderen Stellen nicht.
#  --einparken:   Einparken (KONZEPT 10.32), als einparken:=true an
#                 raumfahrt.launch.py; ohne die Option wird das Argument nicht
#                 übergeben (Vorgabe false). Vor engen Türen der gespeicherten
#                 Karte hält Amadeus auf der Türachse, dreht auf der Stelle zur
#                 Tür und fährt gerade hindurch; ohne Platz zum Drehen oder mit
#                 Hindernis bleibt der Weg des Planers. Mit jeder Stufe des
#                 Wiederfindens und mit und ohne --antrieb; Dateien und Stand
#                 der Knoten prüft der Kern. Die Option geht auch an die
#                 Vorprüfung (raumfahrt_pruefen.py --vor-start --einparken) und
#                 in die Zeile zum Zustand.
#  --annaeherung: Paket Annäherung (KONZEPT 10.40), nur zusammen mit
#                 --einparken (sonst Abbruch, Rückgabe 3), als
#                 annaeherung:=true an raumfahrt.launch.py; ohne die Option
#                 wird das Argument nicht übergeben (Vorgabe false). Der
#                 Kollisionsmonitor bremst vor Hindernissen an der gepolsterten
#                 Kontur, statt 12 cm davor jede Bewegung anzuhalten (Drehen und
#                 Zurückweichen bleiben möglich); Planer-Kreis und Einparken
#                 rechnen mit der Kontur. Dateien und Stand der Knoten prüft der
#                 Kern. Die Option geht auch an die Vorprüfung
#                 (raumfahrt_pruefen.py --vor-start --annaeherung: Laserpunkte in
#                 der Kontur) und in die Zeile zum Zustand.
#  --sensorheilung: Selbstheilung der Sensoren (KONZEPT 10.42), als
#                 sensorheilung:=true an raumfahrt.launch.py; ohne die Option
#                 wird das Argument nicht übergeben (Vorgabe false). Setzen
#                 Kreisel oder Radsensoren aus, hält Amadeus wie bisher sofort
#                 an; sind sie wieder gesund, geht die laufende Raumfahrt von
#                 selbst weiter, statt bis zum Neustart zu sperren. Nach einem
#                 NOT-AUS am Gerät (Motoren stumm) fährt nur ein neuer Auftrag.
#                 Mit und ohne --antrieb. Stand der Knoten prüfen Kern und
#                 Basis. Die Option geht auch an die Vorprüfung
#                 (raumfahrt_pruefen.py --vor-start --sensorheilung) und in die
#                 Zeile zum Zustand.
#  --weiterfahren: Von selbst weiterfahren (KONZEPT 10.42), nur zusammen mit
#                 --sensorheilung, --bewegung-scharf und --wiederfinden
#                 pruefen, suchen, umsehen oder selbst (sonst Abbruch,
#                 Rückgabe 3), als
#                 weiterfahren:=true an raumfahrt.launch.py; ohne die Option
#                 wird das Argument nicht übergeben (Vorgabe false). Hält eine
#                 Person, ein Hindernis oder ein Sensor Amadeus an, wartet er
#                 im Stand und fährt dieselbe Raumfahrt von selbst weiter,
#                 sobald es geht. NOT-AUS und „Fahrt abbrechen“ beenden sie
#                 endgültig. Stand der Knoten prüft der Kern. Die Option geht
#                 auch an die Vorprüfung und in die Zeile zum Zustand.
#  Simulationsparameter (zusatz_ in der Startdatei) gibt dieses Skript
#  nie weiter.
#
#  Anfahrzeit des Antriebs: Das Skript gibt immer hwt601_accel_ms:=100
#  weiter (raumfahrt.launch.py hat als Vorgabe noch 2000; ohne Antrieb
#  bleibt der Wert ungenutzt, die Basis prüft ihn trotzdem auf 100..2000).
#  Warum (docs/PROJECT_MEMORY.md, Nachträge 15.11.2026 zu AT-1b und AT-2):
#  Der ESS23-RS verteilt jede Sollwertänderung auf seine Anfahrzeit. Mit
#  2000 ms folgt er den 20-Hz-Rampen von Nav2 nur zu 11–22 %, mit 100 ms zu
#  96–103 %. K-6c (10.12.2026) lief ohne dieses Argument mit 2000 ms und
#  kroch (1,79 m in 169 s, Drehungen etwa viermal langsamer als befohlen).
#  Entscheidung des Projektinhabers vom 15.11.2026: eine Rampe statt zwei –
#  Nav2 (Glätter) fährt sanft an und bremst, der Antrieb folgt dem Befehl
#  möglichst direkt; 100 ms ist der Standard für autonome Fahrten. Seit
#  K-6j (11.12.2026) bremst der Antrieb in der Raumfahrt ebenfalls mit
#  100 ms (raumfahrt_basis.launch.py, BREMSEN_MS; die anderen Starts
#  behalten 400 ms aus base_hardware_params.yaml). Mit Antrieb verlangt
#  `raumfahrt_pruefen.py --zustand` die Zeile „Anfahrverhalten bestaetigt:
#  Beschleunigen 100 ms, Bremsen 100 ms, …“ von base_hardware in der
#  Ausgabe des Starts.
#
#  Vorher die ROS-Umgebung laden, auf dem Jetson die des K-6b-Stands:
#      source ~/roboter_worktrees/k6b.env
#  (Mit einem älteren Stand wie kif8 bricht der Kern ab: Fahrtor und
#  mission_manager müssen den Stand von K-6b haben.)
#
#  Aufruf (im Hintergrund, ohne Terminal; so überlebt der Start einen
#  Abbruch der SSH-Verbindung, und ros2 launch reicht das SIGINT selbst an
#  die Knoten weiter):
#      nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh \
#          --steht-still --fassung wohnung/VERSION --log "$D/raumfahrt.log" \
#          > "$D/start.txt" 2>&1 < /dev/null &
#      echo $! > "$D/raumfahrt.pid"
#      python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb   # BEREIT?
#  (--antrieb nur mit Freigabe, dann --zustand --antrieb. Mit --antrieb lehnt
#  die Vorprüfung einen Start im Vordergrund eines Terminals ab.)
#  env --default-signal=INT ist Pflicht: Ein „nohup … &“ aus einem Skript
#  oder Werkzeugaufruf (Shell ohne Jobsteuerung) vererbt SIGINT als
#  ignoriert. Dann setzte bash die Falle unten nicht, ros2 launch übergänge
#  SIGINT, und das eine SIGINT zum Beenden wirkte nicht. Ein solcher Start
#  bricht ganz oben ab (Rückgabe 2), die Vorprüfung prüft es noch einmal.
#
#  Das Skript ersetzt sich am Ende durch `ros2 launch` (exec): Seine PID
#  ist die des Starts. Beenden mit GENAU EINEM SIGINT an diese PID, nie an
#  die Prozessgruppe (tools/kartierung/README.md). Danach mit
#      python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
#  prüfen, dass nichts übrig ist.
#
#  Rückgabe vor dem Start: 1 Karte ungeeignet (die Kartenprüfung meldet
#  „ABBRUCH: …“), 2 nicht frei (anderer Start, Netz, Gerät, Paket, Auftrag,
#  Terminal, ignoriertes SIGINT; die Vorprüfung meldet das in ihrer letzten
#  Zeile „VOR DEM START: NICHT FREI – …“, die Kartenprüfung mit „ABBRUCH: Es
#  läuft schon ein anderer Start …“), 3 Aufruf, Fassung oder Umgebung
#  falsch oder Kartenprüfung bzw. Vorprüfung selbst gescheitert („ABBRUCH:
#  Kartenprüfung fehlgeschlagen“ bzw. „ABBRUCH: Vorprüfung fehlgeschlagen“,
#  auch bei Rückgabe 1 oder 2 ohne die Zeile des Werkzeugs, etwa wenn
#  python3 das Werkzeug nicht findet oder es mit einem Fehler abbricht),
#  130 SIGINT vor dem Start.
# =====================================================================
set -euo pipefail
# Vor allem anderen: Ignoriert dieser Start SIGINT (SigIgn Bit 1, geerbt),
# kann bash die Falle unten nicht setzen, und das eine SIGINT zum Beenden
# wirkte auch auf ros2 launch nicht. Dann nicht starten.
SIGIGN="$(sed -n 's/^SigIgn:[[:space:]]*//p' "/proc/$$/status" 2>/dev/null || true)"
if ! [[ "$SIGIGN" =~ ^[0-9a-fA-F]+$ ]]; then
    echo "ABBRUCH: Signale dieses Starts nicht prüfbar (/proc/$$/status); nichts gestartet." >&2
    exit 2
fi
if (( 16#${SIGIGN: -1} & 2 )); then
    echo "ABBRUCH: Dieser Start ignoriert SIGINT (geerbt, etwa von „nohup … &“ aus einem" >&2
    echo "Skript). Dann wirkte das eine SIGINT zum Beenden nicht, ros2 launch liefe weiter." >&2
    echo "So starten: nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh … < /dev/null &" >&2
    echo "Nichts gestartet (nicht frei)." >&2
    exit 2
fi
# Ein SIGINT vor dem exec (Prüfungen laufen noch) bricht ab: bash führt die
# Falle nach dem laufenden Prüfschritt aus und startet dann NICHT mehr. Das
# exec setzt die Falle zurück; danach gilt das SIGINT ros2 launch.
trap 'echo "ABBRUCH: SIGINT vor dem Start – nichts gestartet." >&2; exit 130' INT

HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HIER/../.." && pwd)"
PRUEFEN="$HIER/raumfahrt_pruefen.py"
KARTE_PRUEFEN="$HIER/karte_ansehen_pruefen.py"
START="$REPO/src/robot_bringup/launch/raumfahrt.launch.py"

AUFRUF="Aufruf: $0 --steht-still --fassung AUSWAHL [--antrieb] [--log DATEI] [--wiederfinden STUFE] [--bewegung-scharf] [--heck-bestaetigt] [--freikommen] [--einparken] [--annaeherung] [--sensorheilung] [--weiterfahren]   (-h: Hilfe)"

hilfe() {
    cat <<'TEXT'
start_raumfahrt.sh – Raumfahrt auf der Handkarte starten (Stufe K-6b)

  --steht-still       Pflicht: Amadeus steht still und wird während des
                      Starts nicht bewegt (der Kreisel misst seinen Nullpunkt).
  --antrieb           Antrieb bestromen; Raumaufträge fahren Amadeus selbst.
                      NUR mit der festgehaltenen Freigabe des aktuellen
                      Auftrags in docs/handkartierung/AUFTRAG.md. Vorgabe:
                      ohne Antrieb (nur der Leser der Radsensoren läuft).
  --fassung AUSWAHL   Pflicht: Fassung aus dem Kartenspeicher (NAME/VERSION,
                      Pfad oder Anfang des Fingerabdrucks); der Auftrag nennt
                      sie. Alle zeigt: start_karte_ansehen.sh --liste
  --log DATEI         Ausgabe von ros2 launch in diese Datei.
  --wiederfinden STUFE
                      Paket Wiederfinden: aus (wie ohne die Option),
                      beobachten (laufende Lageprüfung nur als Status,
                      niemand handelt danach), pruefen (Lageprüfung ist
                      Freigabebedingung des Wächters; nur ohne --antrieb)
                      suchen (dazu neue Suche im Stand nach einem Verlust;
                      mit --antrieb statt pruefen), umsehen (dazu
                      Umsehen-Fenster des Wächters; ohne --heck-bestaetigt
                      lehnt der Umsehen-Knoten jedes Fenster ab, Amadeus
                      dreht nicht; auch mit --antrieb) oder selbst (nur mit
                      --heck-bestaetigt, auch mit --antrieb: Kennt Amadeus
                      seinen Standort nicht, dreht er sich und fährt kurze
                      Stücke vor, bis er ihn findet, auch gleich nach dem
                      Start; KONZEPT 10.42).
  --bewegung-scharf   Zusatz des Pakets Wiederfinden, nur mit --wiederfinden
                      pruefen, suchen, umsehen oder selbst: Bewegung ohne Fahrbefehl
                      entzieht die Standortfreigabe des Wächters (gerades
                      Schieben ohne Drehung bemerkt er nicht).
  --heck-bestaetigt   Zusatz des Pakets Wiederfinden, nur mit --wiederfinden
                      umsehen oder selbst (dort Pflicht): Beim Umsehen
                      dreht Amadeus von selbst auf der Stelle; nach dem
                      Absetzen nicht direkt hinter ihm stehen bleiben
                      (KONZEPT 10.18). Den Bereich direkt hinter ihm sieht
                      der Laser nicht.
  --freikommen        Paket Freikommen, nur mit --wiederfinden pruefen, suchen,
                      umsehen oder selbst: Amadeus setzt an einer Engstelle selbst
                      kurz zurück (gerade, höchstens 0,40 m, nur auf der eben
                      gefahrenen Spur). Nach hinten sieht er nichts: hinter
                      ihm nichts abstellen, solange er an einer Engstelle
                      steht. Mit --antrieb erst nach der Antriebsprobe
                      rückwärts (sonst Abbruch).
                      Mit --annaeherung: nur aus einer Klemme an einer engen
                      Tür, höchstens 0,24 m mit 2 cm/s, dann versetzt neu
                      (KONZEPT 10.44).
  --einparken         Einparken: vor engen Türen der gespeicherten Karte hält
                      Amadeus auf der Türachse, dreht zur Tür und fährt gerade
                      hindurch; ohne Platz zum Drehen oder mit Hindernis
                      bleibt der Weg des Planers (KONZEPT 10.32).
  --annaeherung       Annäherung, nur mit --einparken: Der Kollisionsmonitor
                      bremst an der gepolsterten Kontur, statt 12 cm davor
                      jede Bewegung anzuhalten; Drehen und Zurückweichen
                      bleiben möglich (KONZEPT 10.40).
  --sensorheilung     Selbstheilung der Sensoren: Setzen Kreisel oder
                      Radsensoren aus, hält Amadeus an und fährt von selbst
                      weiter, sobald sie wieder gesund sind, statt bis zum
                      Neustart zu sperren (KONZEPT 10.42).
  --weiterfahren      Von selbst weiterfahren, nur mit --sensorheilung,
                      --bewegung-scharf und --wiederfinden pruefen, suchen,
                      umsehen oder selbst:
                      Hält eine Person oder ein Hindernis Amadeus an, wartet
                      er und fährt dieselbe Raumfahrt weiter, sobald es geht;
                      NOT-AUS und „Fahrt abbrechen“ beenden sie (KONZEPT 10.42).
  -h, --hilfe         Diese Hilfe.

Vor dem Start: Fassung prüfen (karte_ansehen_pruefen.py), dann
raumfahrt_pruefen.py --vor-start (anderer Start, Netz, Geräte, Pakete; mit
--antrieb auch Auftrag und Terminal: nur im Hintergrund, nohup … < /dev/null &).
Danach ersetzt sich das Skript durch ros2 launch (Zeile „PID … (ros2
launch).“). Beenden mit genau einem SIGINT an diese PID. Zustand:
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb
(mit Antrieb: --zustand --antrieb).

Immer mit env --default-signal=INT starten: Ein Start, der SIGINT ignoriert
(geerbt von „nohup … &“ aus einem Skript), bricht ab.

Rückgabe vor dem Start: 1 Karte ungeeignet, 2 nicht frei (auch: SIGINT
ignoriert), 3 Aufruf, Umgebung, Kartenprüfung oder Vorprüfung gescheitert,
130 SIGINT vor dem Start.
TEXT
}

STEHT_STILL=false
ANTRIEB=false
AUSWAHL=""
LOG=""
WIEDERFINDEN=""
BEWEGUNG_SCHARF=false
HECK_BESTAETIGT=false
FREIKOMMEN=false
EINPARKEN=false
ANNAEHERUNG=false
SENSORHEILUNG=false
WEITERFAHREN=false
while [ $# -gt 0 ]; do
    case "$1" in
        -h|--hilfe|--help)
            hilfe
            exit 0 ;;
        --steht-still)
            STEHT_STILL=true ;;
        --antrieb)
            ANTRIEB=true ;;
        --fassung)
            if [ $# -lt 2 ] || [ -z "$2" ] || [ "${2#-}" != "$2" ] || [ -n "$AUSWAHL" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            AUSWAHL=$2
            shift ;;
        --log)
            if [ $# -lt 2 ] || [ -z "$2" ] || [ "${2#-}" != "$2" ] || [ -n "$LOG" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            LOG=$2
            shift ;;
        --wiederfinden)
            if [ $# -lt 2 ] || [ -z "$2" ] || [ "${2#-}" != "$2" ] || [ -n "$WIEDERFINDEN" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            WIEDERFINDEN=$2
            shift ;;
        --bewegung-scharf)
            # Zusatz des Pakets Wiederfinden (raumfahrt_kern.launch.py,
            # WIEDERFINDEN_ZUSAETZE_GEBAUT); zweimal ist ein Aufruffehler
            if [ "$BEWEGUNG_SCHARF" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            BEWEGUNG_SCHARF=true ;;
        --heck-bestaetigt)
            # Zusatz des Pakets Wiederfinden (raumfahrt_kern.launch.py,
            # WIEDERFINDEN_ZUSAETZE_GEBAUT); zweimal ist ein Aufruffehler
            if [ "$HECK_BESTAETIGT" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            HECK_BESTAETIGT=true ;;
        --freikommen)
            # Paket Freikommen (raumfahrt_kern.launch.py, FREIKOMMEN_STUFEN);
            # zweimal ist ein Aufruffehler
            if [ "$FREIKOMMEN" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            FREIKOMMEN=true ;;
        --einparken)
            # Einparken (raumfahrt_kern.launch.py, EINPARKEN); zweimal ist ein
            # Aufruffehler
            if [ "$EINPARKEN" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            EINPARKEN=true ;;
        --annaeherung)
            # Paket Annäherung (raumfahrt_kern.launch.py, ANNAEHERUNG); zweimal
            # ist ein Aufruffehler
            if [ "$ANNAEHERUNG" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            ANNAEHERUNG=true ;;
        --sensorheilung)
            # Selbstheilung (raumfahrt_kern.launch.py, SENSORHEILUNG); zweimal
            # ist ein Aufruffehler
            if [ "$SENSORHEILUNG" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            SENSORHEILUNG=true ;;
        --weiterfahren)
            # Weiterfahren (raumfahrt_kern.launch.py, WEITERFAHREN); zweimal ist
            # ein Aufruffehler
            if [ "$WEITERFAHREN" = "true" ]; then
                echo "$AUFRUF" >&2
                exit 3
            fi
            WEITERFAHREN=true ;;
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
    echo "$AUFRUF" >&2
    exit 3
fi
# Paket Wiederfinden: Stufen wie raumfahrt_kern.launch.py (WIEDERFINDEN_STUFEN,
# WIEDERFINDEN_GEBAUT); startbar nur die gebauten, pruefen nur ohne Antrieb
# (WIEDERFINDEN_NUR_OHNE_ANTRIEB, Entscheidung des Integrators 3.8; mit
# Antrieb gilt dafür suchen, das pruefen einschließt).
case "$WIEDERFINDEN" in
    ""|aus|beobachten|suchen|umsehen) ;;
    selbst)
        # Kern: WIEDERFINDEN_VERLANGT
        if [ "$HECK_BESTAETIGT" != "true" ]; then
            echo "ABBRUCH: --wiederfinden selbst nur mit --heck-bestaetigt: Amadeus bewegt sich" >&2
            echo "dann von selbst, auch gleich nach dem Start (KONZEPT 10.42); nichts gestartet." >&2
            exit 3
        fi ;;
    pruefen)
        if [ "$ANTRIEB" = "true" ]; then
            echo "ABBRUCH: --wiederfinden pruefen nur ohne --antrieb: pruefen geht nur zusammen" >&2
            echo "mit suchen mit Antrieb an den Roboter (Entscheidung des Integrators 3.8); mit" >&2
            echo "--antrieb also --wiederfinden suchen (schließt pruefen ein); nichts gestartet." >&2
            exit 3
        fi ;;
    *)
        echo "ABBRUCH: --wiederfinden „$WIEDERFINDEN“ gibt es nicht (Stufen: aus, beobachten," >&2
        echo "pruefen, suchen, umsehen, selbst); nichts gestartet." >&2
        exit 3 ;;
esac
WIEDERFINDEN_ARG=()
if [ -n "$WIEDERFINDEN" ]; then
    WIEDERFINDEN_ARG=("wiederfinden:=$WIEDERFINDEN")
fi
# Zusatz bewegung_scharf: nur mit pruefen, suchen, umsehen oder selbst (Kern:
# WIEDERFINDEN_ZUSAETZE_GEBAUT); ohne die Option kein Argument (Vorgabe false).
if [ "$BEWEGUNG_SCHARF" = "true" ]; then
    case "$WIEDERFINDEN" in
        pruefen|suchen|umsehen|selbst) ;;
        *)
            echo "ABBRUCH: --bewegung-scharf nur mit --wiederfinden pruefen, suchen, umsehen oder selbst" >&2
            echo "(Zusatz des Pakets Wiederfinden: Bewegung ohne Fahrbefehl entzieht die" >&2
            echo "Standortfreigabe der laufenden Lageprüfung); nichts gestartet." >&2
            exit 3 ;;
    esac
    WIEDERFINDEN_ARG+=("wiederfinden_bewegung_scharf:=true")
fi
# Zusatz heck_bestaetigt: nur mit umsehen oder selbst (Kern:
# WIEDERFINDEN_ZUSAETZE_GEBAUT); ohne die Option kein Argument (Vorgabe false).
if [ "$HECK_BESTAETIGT" = "true" ]; then
    if [ "$WIEDERFINDEN" != "umsehen" ] && [ "$WIEDERFINDEN" != "selbst" ]; then
        echo "ABBRUCH: --heck-bestaetigt nur mit --wiederfinden umsehen oder selbst (Zusatz des Pakets" >&2
        echo "Wiederfinden: Amadeus dreht beim Umsehen von selbst auf der Stelle); nichts" >&2
        echo "gestartet." >&2
        exit 3
    fi
    WIEDERFINDEN_ARG+=("wiederfinden_heck_bestaetigt:=true")
fi
# Paket Freikommen: nur mit pruefen, suchen, umsehen oder selbst (Kern:
# FREIKOMMEN_STUFEN); ohne die Option kein Argument (Vorgabe false).
if [ "$FREIKOMMEN" = "true" ]; then
    case "$WIEDERFINDEN" in
        pruefen|suchen|umsehen|selbst) ;;
        *)
            echo "ABBRUCH: --freikommen nur mit --wiederfinden pruefen, suchen, umsehen oder selbst" >&2
            echo "(Paket Freikommen: Rückwärtsfahren nur mit laufender Lageprüfung, Entscheidung" >&2
            echo "des Integrators 4.4); nichts gestartet." >&2
            exit 3 ;;
    esac
    WIEDERFINDEN_ARG+=("freikommen:=true")
fi
# Einparken: ohne die Option kein Argument (Vorgabe false)
if [ "$EINPARKEN" = "true" ]; then
    WIEDERFINDEN_ARG+=("einparken:=true")
fi
# Annäherung: nur mit --einparken (der Kern bricht sonst ab); ohne die Option kein
# Argument (Vorgabe false)
if [ "$ANNAEHERUNG" = "true" ]; then
    if [ "$EINPARKEN" != "true" ]; then
        echo "ABBRUCH: --annaeherung nur zusammen mit --einparken (Drehkreis, Punkt hinter" >&2
        echo "der Tür und Regler „Gerade“ gehören zum Einparken); nichts gestartet." >&2
        exit 3
    fi
    WIEDERFINDEN_ARG+=("annaeherung:=true")
fi
# Selbstheilung der Sensoren: ohne die Option kein Argument (Vorgabe false)
if [ "$SENSORHEILUNG" = "true" ]; then
    WIEDERFINDEN_ARG+=("sensorheilung:=true")
fi
# Von selbst weiterfahren: nur mit --sensorheilung und einer Stufe ab pruefen
# (Kern: WEITERFAHREN_STUFEN); ohne die Option kein Argument (Vorgabe false)
if [ "$WEITERFAHREN" = "true" ]; then
    if [ "$SENSORHEILUNG" != "true" ]; then
        echo "ABBRUCH: --weiterfahren nur zusammen mit --sensorheilung (sonst bleibt das Fahrtor" >&2
        echo "nach einem Sensorhalt zu, solange die Raumfahrt wartet); nichts gestartet." >&2
        exit 3
    fi
    case "$WIEDERFINDEN" in
        pruefen|suchen|umsehen|selbst) ;;
        *)
            echo "ABBRUCH: --weiterfahren nur mit --wiederfinden pruefen, suchen, umsehen oder selbst" >&2
            echo "(es fährt nur mit streng bestätigtem Standort weiter); nichts gestartet." >&2
            exit 3 ;;
    esac
    if [ "$BEWEGUNG_SCHARF" != "true" ]; then
        echo "ABBRUCH: --weiterfahren nur zusammen mit --bewegung-scharf (sonst merkt Amadeus" >&2
        echo "nicht, dass ihn jemand bewegt hat, und führe danach weiter); nichts gestartet." >&2
        exit 3
    fi
    WIEDERFINDEN_ARG+=("weiterfahren:=true")
fi
if ! command -v ros2 >/dev/null 2>&1; then
    echo "ABBRUCH: ros2 nicht gefunden; zuerst die ROS-Umgebung laden." >&2
    exit 3
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "ABBRUCH: python3 nicht gefunden." >&2
    exit 3
fi
if [ ! -f "$START" ]; then
    echo "ABBRUCH: Startdatei fehlt: $START" >&2
    exit 3
fi
# Paket Freikommen mit Antrieb erst nach der Antriebsprobe rückwärts
# (Entscheidung des Integrators 4.10): RUECKWAERTS_PROBE des Moduls, das
# Fahrtor und Knoten in der geladenen Umgebung laden. Nur „belegt“ als
# letzte Zeile zählt; jede andere Ausgabe oder Rückgabe heißt nicht belegt.
if [ "$FREIKOMMEN" = "true" ] && [ "$ANTRIEB" = "true" ]; then
    set +e
    PROBE="$(python3 -c '
import importlib.util
spec = importlib.util.find_spec("robot_navigation.freikommen_spur")
modul = importlib.util.module_from_spec(spec)
spec.loader.exec_module(modul)
probe = getattr(modul, "RUECKWAERTS_PROBE", None)
print("belegt" if isinstance(probe, str) and probe.strip() else "nicht belegt")
' 2>/dev/null)"
    set -e
    if [ "${PROBE##*$'\n'}" != "belegt" ]; then
        echo "ABBRUCH: --freikommen mit --antrieb erst nach der Antriebsprobe rückwärts" >&2
        echo "(aufgebockt, dann freies Labor; tools/kartierung/freikommen_probe.py," >&2
        echo "Entscheidung des Integrators 4.10): RUECKWAERTS_PROBE ist nicht belegt;" >&2
        echo "nichts gestartet." >&2
        exit 3
    fi
fi
if [ -n "$LOG" ]; then
    if [ -d "$LOG" ] || [ ! -d "$(dirname -- "$LOG")" ]; then
        echo "ABBRUCH: Protokolldatei $LOG: Ordner fehlt, oder der Name ist ein Ordner." >&2
        exit 3
    fi
fi

if [ "$ANTRIEB" = "true" ]; then
    echo "WARNUNG: --antrieb bestromt den Antrieb. Ein Raumauftrag fährt Amadeus dann selbst,"
    echo "ohne Nahbereichssensoren (der Laser sieht nur etwa 75 cm über dem Boden), und"
    echo "niemand geht mit. Eine Fahrt braucht die festgehaltene Freigabe des aktuellen"
    echo "Auftrags in docs/handkartierung/AUFTRAG.md (Bereich und Bedingungen). Ohne sie:"
    echo "nicht starten. Vorher muss die Prüfung ohne Antrieb bestanden sein."
    if [ "$WIEDERFINDEN" = "selbst" ]; then
        echo "WARNUNG: Mit --wiederfinden selbst bewegt sich Amadeus GLEICH NACH DEM START von"
        echo "selbst, wenn er seinen Standort nicht erkennt: Er dreht auf der Stelle oder fährt"
        echo "bis zu 30 cm vor. Vorher: Ladekabel abziehen, nichts Niedriges und niemanden dicht"
        echo "um ihn (der Laser sieht nur etwa 75 cm über dem Boden), 1 m Abstand halten."
    fi
fi

# Fassung: ausdrücklich gewählt (der Auftrag nennt sie); geprüft wie bei
# „Karte ansehen“ (aus dem Kartenspeicher, gleicher Fingerabdruck nach dem
# Laden, kein anderer Start). Die Rückgabe gilt nur zusammen mit der
# Ausgabe des Werkzeugs (karte_ansehen_pruefen.py, main): 0 nur mit der
# letzten Zeile „KARTE <pfad>“; sonst beginnt seine Ausgabe mit
# „ABBRUCH: “ (1 Karte ungeeignet, 3 Auswahl falsch), bei 2 (ein anderer
# Start läuft) genau mit „ABBRUCH: Es läuft schon ein anderer Start; nichts
# gestartet:“. python3 selbst endet ohne diese Zeile auch mit 2 („can't open
# file“) oder 1 (ein unbehandelter Fehler, etwa ein fehlendes Modul): Dann
# „ABBRUCH: Kartenprüfung fehlgeschlagen“, nichts gestartet, Rückgabe 3.
set +e
AUSGABE="$(python3 "$KARTE_PRUEFEN" "$AUSWAHL")"
RC=$?
set -e
if [ -n "$AUSGABE" ]; then
    printf '%s\n' "$AUSGABE"
fi
ERSTE="${AUSGABE%%$'\n'*}"
LETZTE="${AUSGABE##*$'\n'}"
KARTE_GESCHEITERT="ABBRUCH: Kartenprüfung fehlgeschlagen (Rückgabe $RC); nichts gestartet."
case "$RC" in
    0)
        if [ "${LETZTE#KARTE }" = "$LETZTE" ]; then
            echo "$KARTE_GESCHEITERT" >&2
            exit 3
        fi ;;
    1|3)
        if [ "${ERSTE#ABBRUCH: }" = "$ERSTE" ]; then
            echo "$KARTE_GESCHEITERT" >&2
            exit 3
        fi
        exit "$RC" ;;
    2)
        if [ "$ERSTE" != "ABBRUCH: Es läuft schon ein anderer Start; nichts gestartet:" ]; then
            echo "$KARTE_GESCHEITERT" >&2
            exit 3
        fi
        exit 2 ;;
    *)
        echo "$KARTE_GESCHEITERT" >&2
        exit 3 ;;
esac
KARTE="${LETZTE#KARTE }"
if [ -z "$KARTE" ] || [ ! -f "$KARTE" ]; then
    echo "ABBRUCH: keine Kartendatei ermittelt." >&2
    exit 1
fi

# Unmittelbar vor dem Start: kein anderer Start, im ganzen Netz Ruhe,
# Geräte und Pakete da, SIGINT nicht ignoriert; mit Antrieb auch Auftrag
# und Terminal. Rückgabe 2 heißt nur dann „nicht frei“ (2), wenn die
# letzte Zeile der Vorprüfung mit „VOR DEM START: NICHT FREI“ beginnt;
# python3 („can't open file“) und argparse enden auch mit 2. Ebenso gilt 0
# nur mit der letzten Zeile „VOR DEM START: frei“. Alles andere startet
# nichts und endet mit 3.
VOR_START=(--vor-start --start-pid "$$")
if [ "$ANTRIEB" = "true" ]; then
    VOR_START+=(--antrieb)
fi
# Paket Wiederfinden: dieselbe Stufe an die Vorprüfung (nur mit der Option)
if [ -n "$WIEDERFINDEN" ]; then
    VOR_START+=(--wiederfinden "$WIEDERFINDEN")
fi
if [ "$BEWEGUNG_SCHARF" = "true" ]; then
    VOR_START+=(--bewegung-scharf)
fi
if [ "$HECK_BESTAETIGT" = "true" ]; then
    VOR_START+=(--heck-bestaetigt)
fi
if [ "$FREIKOMMEN" = "true" ]; then
    VOR_START+=(--freikommen)
fi
if [ "$EINPARKEN" = "true" ]; then
    VOR_START+=(--einparken)
fi
if [ "$ANNAEHERUNG" = "true" ]; then
    VOR_START+=(--annaeherung)
fi
if [ "$SENSORHEILUNG" = "true" ]; then
    VOR_START+=(--sensorheilung)
fi
if [ "$WEITERFAHREN" = "true" ]; then
    VOR_START+=(--weiterfahren)
fi
set +e
VOR_START_AUSGABE="$(python3 "$PRUEFEN" "${VOR_START[@]}")"
RC=$?
set -e
if [ -n "$VOR_START_AUSGABE" ]; then
    printf '%s\n' "$VOR_START_AUSGABE"
fi
LETZTE="$(printf '%s\n' "$VOR_START_AUSGABE" | tail -n 1)"
if [ "$RC" -eq 2 ] && [ "${LETZTE#VOR DEM START: NICHT FREI}" != "$LETZTE" ]; then
    exit 2
fi
if [ "$RC" -ne 0 ] || [ "$LETZTE" != "VOR DEM START: frei" ]; then
    echo "ABBRUCH: Vorprüfung fehlgeschlagen (Rückgabe $RC); nichts gestartet." >&2
    exit 3
fi

if [ "$ANTRIEB" = "true" ]; then
    echo "Start Raumfahrt MIT Antrieb (Raumaufträge fahren Amadeus; ohne Nahbereichssensoren,"
    echo "Kollisionsmonitor nur mit dem Laser, NOT-AUS über die App); Karte: $KARTE"
    ZUSTAND="--zustand --antrieb"
else
    echo "Start Raumfahrt OHNE Antrieb (niemand nimmt /cmd_vel ab); Karte: $KARTE"
    ZUSTAND="--zustand --ohne-antrieb"
fi
if [ -n "$LOG" ]; then
    echo "Protokoll: $LOG"
fi
if [ -n "$WIEDERFINDEN" ]; then
    echo "Wiederfinden: Stufe $WIEDERFINDEN (wiederfinden:=$WIEDERFINDEN)"
    ZUSTAND="$ZUSTAND --wiederfinden $WIEDERFINDEN"
fi
if [ "$BEWEGUNG_SCHARF" = "true" ]; then
    echo "Wiederfinden: Zusatz bewegung_scharf (wiederfinden_bewegung_scharf:=true) – Bewegung"
    echo "ohne Fahrbefehl entzieht die Standortfreigabe; gerades Schieben ohne Drehung bemerkt"
    echo "der Wächter nicht."
    ZUSTAND="$ZUSTAND --bewegung-scharf"
fi
if [ "$HECK_BESTAETIGT" = "true" ]; then
    echo "Wiederfinden: Zusatz heck_bestaetigt (wiederfinden_heck_bestaetigt:=true) – Beim"
    echo "Umsehen dreht Amadeus von selbst auf der Stelle; nach dem Absetzen nicht direkt"
    echo "hinter ihm stehen bleiben (KONZEPT 10.18). Den Bereich direkt hinter ihm sieht der"
    echo "Laser nicht."
    ZUSTAND="$ZUSTAND --heck-bestaetigt"
fi
if [ "$FREIKOMMEN" = "true" ] && [ "$ANNAEHERUNG" = "true" ]; then
    echo "Freikommen (freikommen:=true) mit Annäherung – klemmt Amadeus an einer engen Tür,"
    echo "setzt er selbst gerade zurück (höchstens 0,24 m, 2 cm/s, nur wo sein Gehäuse eben"
    echo "war) und setzt versetzt neu an; an anderen Stellen nicht. Steht etwas Neues in der"
    echo "Tür, etwa eine Person, wartet er. Nach hinten sieht er nichts: nicht hinter ihm"
    echo "stehen, hinter ihm nichts abstellen."
    ZUSTAND="$ZUSTAND --freikommen"
elif [ "$FREIKOMMEN" = "true" ]; then
    echo "Freikommen (freikommen:=true) – an einer Engstelle setzt Amadeus selbst kurz zurück"
    echo "(gerade, höchstens 0,40 m, nur auf der eben gefahrenen Spur). Nach hinten sieht er"
    echo "nichts: hinter ihm nichts abstellen, solange er an einer Engstelle steht."
    ZUSTAND="$ZUSTAND --freikommen"
fi
if [ "$EINPARKEN" = "true" ]; then
    echo "Einparken (einparken:=true) – vor engen Türen der gespeicherten Karte hält Amadeus"
    echo "auf der Türachse, dreht zur Tür und fährt gerade hindurch (sonst der Weg des Planers)."
    ZUSTAND="$ZUSTAND --einparken"
fi
if [ "$ANNAEHERUNG" = "true" ]; then
    echo "Annäherung (annaeherung:=true) – der Kollisionsmonitor bremst vor Hindernissen an der"
    echo "gepolsterten Kontur statt 12 cm davor anzuhalten; Drehen und Zurückweichen bleiben"
    echo "möglich. Liegt etwas näher als etwa 2 cm am Gehäuse, hält er jede Bewegung an."
    echo "Angelernte Durchfahrten bleiben dabei ungenutzt."
    ZUSTAND="$ZUSTAND --annaeherung"
fi
if [ "$SENSORHEILUNG" = "true" ]; then
    echo "Selbstheilung der Sensoren (sensorheilung:=true) – setzen Kreisel oder Radsensoren"
    echo "aus, hält Amadeus an und fährt von selbst weiter, sobald sie wieder gesund sind."
    ZUSTAND="$ZUSTAND --sensorheilung"
fi
if [ "$WEITERFAHREN" = "true" ]; then
    echo "Von selbst weiterfahren (weiterfahren:=true) – hält ihn eine Person oder ein Hindernis"
    echo "an, wartet Amadeus und fährt dieselbe Raumfahrt weiter, sobald es geht; NOT-AUS und"
    echo "„Fahrt abbrechen“ beenden sie endgültig."
    ZUSTAND="$ZUSTAND --weiterfahren"
fi
echo "Amadeus nicht bewegen, bis 'python3 tools/kartierung/raumfahrt_pruefen.py $ZUSTAND'"
echo "BEREIT meldet."
# Wer den Start überwacht, wartet auf diese Zeile (danach ist diese PID ros2 launch).
echo "PID $$ (ros2 launch)."
# Anfahrzeit 100 ms immer (Kopf: „Anfahrzeit des Antriebs“, AT-1b/AT-2).
# wiederfinden:= nur mit --wiederfinden (sonst kein Argument, wie vor dem Paket),
# wiederfinden_bewegung_scharf:=true nur mit --bewegung-scharf,
# wiederfinden_heck_bestaetigt:=true nur mit --heck-bestaetigt,
# freikommen:=true nur mit --freikommen, einparken:=true nur mit --einparken,
# annaeherung:=true nur mit --annaeherung (und --einparken),
# sensorheilung:=true nur mit --sensorheilung,
# weiterfahren:=true nur mit --weiterfahren (und --sensorheilung).
if [ -n "$LOG" ]; then
    exec ros2 launch "$START" karte:="$KARTE" antrieb:="$ANTRIEB" \
        stillstand_bestaetigt:=true hwt601_accel_ms:=100 \
        ${WIEDERFINDEN_ARG[@]+"${WIEDERFINDEN_ARG[@]}"} > "$LOG" 2>&1
fi
exec ros2 launch "$START" karte:="$KARTE" antrieb:="$ANTRIEB" stillstand_bestaetigt:=true \
    hwt601_accel_ms:=100 ${WIEDERFINDEN_ARG[@]+"${WIEDERFINDEN_ARG[@]}"}

# Werkzeuge für Kartierung und Lokalisierung

## Feste LAB-Diagnose nach einer realen Bewegung

Die bestehende Stage-3-Diagnose nutzt ausschließlich ihren Diagnoseeingang in
der vorhandenen Fahrtor-/Smoother-/Collision-Monitor-Kette. Fester 25-cm-/±15°-
Test, frische Quellen, bestätigte Zwischenstillstände und vollständige gepaddete
Anhaltehülle bleiben erforderlich. Eine erfolgreiche Komponentendiagnose ist
keine autonome Explorer- oder AP-06-Gesamtabnahme.

Bei einem einmal real gemessenen festen Scope-/Radanker darf Kartenwachstum
den physischen LAB-Bereich nicht verschieben. Dieselbe Ausgangskartenepoche
und Session bleiben verbindlich, aktuelle Map-Quelle und Revision müssen frisch
sein. Nach Bewegung keinen neuen roboterrelativen Scope als Ersatz erzeugen.
Die Diagnose benötigt keine erfundenen Portale für ihre feste Sequenz.

Nach erfolgreich behobenem HOLD kann ausschließlich im expliziten Diagnose-
Opt-in `/stage3_motion_test/acknowledge_recovered_hold` die Fortsetzung quittieren.
Es prüft aktuelle echte Quellen, gesundes Recovery, gemessenen Stillstand,
inaktive Diagnose, Idle-Mission, TF, Nahfeld und Haltkette. Fehlerbudgets und
Historie bleiben erhalten; die Quittierung fährt nicht. Der separate Start-
Trigger bleibt notwendig. Direkte installierte Node-PIDs geordnet stoppen;
ein `ros2 run`-Wrapper ist kein Nachweis, dass dessen Kind beendet wurde.

## Kontinuierlichen Startkandidaten offline vergleichen

`metric_start_geometrie_pruefen.py` enthält zusätzlich
`continuous_start_candidate`: ideale 25-cm-Gerade und derselbe Korridor mit
deklarierter 20-mm-/0,05-rad-Abweichung, getrennt auf gespeichertem Roh- und
Kostenraster. Der neue `metric_start_sweep` berechnet kontinuierliche
Überdeckung und exakte Zellpolygone. Ein positives Geometrieergebnis ist
ausdrücklich keine Reglerqualifikation oder Fahrfreigabe; die aktive Prüfung
wird dadurch nicht ersetzt. Originalquellen und tatsächliche Messfristen
bleiben maßgeblich. Ausgabe privater Realgeometrie weiterhin außerhalb Git.

Gezielte gerätefreie Prüfung:
`python3 -m pytest src/explore/test/test_metric_start_sweep.py`.

Am 27.07.2026 auf dem echten Roboter benutzt und dort verifiziert. Die Skripte
setzen voraus, dass `~/roboter_ws/install/setup.bash` existiert.

## Aktuellen metrischen LAB-Scope lesend vorbereiten

`metric_scope_vorbereiten.py` bindet ein ausdrücklich lokal geprüftes Polygon
an die Rohkarte des **bereits laufenden** passiven Stacks. Es erzeugt außerhalb
jedes Git-Checkouts eine neue Datei mit Modus `0600` für den vorhandenen
ExploreNode. Es startet weder Explorer noch Mission oder Aktoren. Es nutzt
die vorhandenen Scope-, Fingerprint- und MapManager-Korrelationsfunktionen;
fehlende Kartenwerte werden nicht ergänzt. Der einzige eigene Kindprozess
ist der vorhandene rein lesende native TF-Herkunftsbeobachter.

In der geprüften Releaseumgebung den bestehenden `app_mapping`-Start um
`start_explorer:=false` ergänzen; `active_drive:=false` und
`enable_auto_explore:=false` beibehalten. Erst nach aktuellen MapManager-
Daten das private Scope-JSON erstellen. Es muss genau diese Felder enthalten:
`schema_version` (1), `session_id`, `scope_id`, `frame_id`,
`map_fingerprint` (aktueller Wert aus `/robot_map_manager/status_json`),
`accessible_scope_verified` (bool `true`) und `vertices` (das tatsächlich
geprüfte lokale Polygon als `[[x,y], ...]` im angegebenen Frame). Sichtbare
Kartenränder sind keine automatische Scopefreigabe. Reale Koordinaten und
Karten bleiben außerhalb Git.

Der vorhandene native TF-Beobachter muss einmal im gleichen Release gebaut
sein; er verknüpft den tatsächlichen DDS-Sender jeder TF-Kante mit dem
aktuellen ROS-Graphen:

```bash
cmake -S "$AP06_SOURCE/tools/simulation/tf_ownership_probe" \
  -B "$AP06_RELEASE/tf-probe-build"
cmake --build "$AP06_RELEASE/tf-probe-build" -j2
python3 "$AP06_SOURCE/tools/kartierung/metric_scope_vorbereiten.py" \
  --scope "$AP06_PRIVATE/lab-scope.json" \
  --output "$AP06_PRIVATE/metric-current.yaml" \
  --install-root "$AP06_RELEASE/product-install" \
  --tf-probe "$AP06_RELEASE/tf-probe-build/tf_ownership_probe"
```

`AP06_SOURCE`, `AP06_RELEASE` und das vorhandene private Verzeichnis
`AP06_PRIVATE` bezeichnen die konkret geprüften lokalen Pfade. `--install-root`
verhindert still gemischte Python-Overlays: tatsächlich aufgelöste Module,
Runtime und beide installierten Profile müssen aus dieser Installation
stammen. Ihre Pfade/SHA-256 stehen im privaten Bindungsnachweis, ebenso
Scope/Probe-SHA, Quellenbesitzer, Karte und Pose. Änderungen während der
Beobachtung verwerfen die Bindung. Scope und vorhandene Ausgabe werden nie
überschrieben. Alternative Knotennamen müssen ausdrücklich über
`--map-owner`, `--manager-owner`, `--odom-owner` angegeben werden.

**Fallen:** Das Ergebnis ist eine aktuelle Momentaufnahme, keine zukünftige
Startgarantie. Der erste Kartenempfang des anschließend gestarteten Explorers
muss noch denselben Fingerprint haben; nach Karten-/Stackwechsel neu binden.
Ein bereits vorhandener Explorer oder ExploreArea-Endpunkt verhindert die
Ausgabe. Rohkarte/Status brauchen exakten Fingerprint, Frame und Quellstempel;
zwei Statusbeobachtungen prüfen auch den Verlauf. Nutzdatenalter, Transport-
und Empfangsalter sowie die gemeinsame reale TF-Zeit werden separat geprüft.
Humble-Python liefert für Map-/Statuscallbacks keinen DDS-Sender-GID: dort
ist der Nachweis ein einzelner aktueller Graphbesitzer mit festgehaltenem
GID plus korreliertem Verlauf, keine Herkunftsbestätigung jeder einzelnen
Nachricht. TF nutzt deshalb den vorhandenen nativen Beobachter.

Das ausgegebene Startkommando startet ausschließlich den vorhandenen
Explorer mit `hwt601_active_drive:=false` und konservativer Pfadprüfung.
Es erteilt keine Bewegung und keinen Modell-RPP-Vertrag; die im Modell
angenommenen 20 mm/0,05 rad werden nicht auf Hardware übertragen. Der
passive Stack läuft dabei weiter. Das Werkzeug selbst führt das angezeigte
Kommando nicht aus.

Offline-Verhaltensprüfung (synthetische Fixtures, keine ROS-Prozesse):
`python3 -m unittest -v tools/kartierung/test_metric_scope_vorbereiten.py`.
Der CI-Lauf prüft zusätzlich den separaten CLI-Import mit `--help` gegen die
frisch gebaute Installation. Dies ersetzt keinen lesenden Jetson-Probelauf.

## Gerätefreie WE-M2-Lastprüfer

`passive_kette_lasttest.py` prüft die vollständige passive Softwarekette aus
synthetischer Rohkarte, Exaktjoin, Frontier-/Portalereignissen und
Regions-/Aufgabenverwaltung. Es startet keine ROS-Knoten, liest keine reale
Karte und greift auf keine Geräte zu. Der Standardlauf umfasst 60 Revisionen;
der dokumentierte längere Prüfpunkt lautet:

```bash
source /opt/ros/humble/setup.bash
source /pfad/zum/geprueften_overlay/install/setup.bash
python3 tools/kartierung/passive_kette_lasttest.py \
  --revisionen 240 --wachstumsintervall 10 --max-polsterzellen 24
```

Die Ausgabe bezeichnet RSS ausdrücklich als Prozess-RSS. Sie belegt weder
Jetsonlast noch Hardwareeignung. `rohkarten_schatten_lasttest.py` bleibt der
separate synthetische DDS-/Node-Lastprüfer der Rohkartennaht. Beide Werkzeuge
senden keine Action, keinen Twist und keine Gerätekommandos.

## Encoderposition strikt read-only prüfen

`encoder_position_pruefen.py` liest ausschließlich Holding-Register mit FC03.
Es sendet keine FC06/FC16-Schreibzugriffe, keine Motorbefehle und keine
ROS-Kommandos. Die Probe ist H1/H2-Diagnose und **keine Fahrfreigabe**.

Vor dem Aufruf den vollständigen Amadeus-Stack über dessen regulären
Stoppmechanismus beenden. Danach prüfen, dass keine Roboterknoten mehr laufen
und `/dev/ttyUSB_BASE` exklusiv frei ist; niemals parallel zu
`base_hardware` oder einem anderen seriellen Client öffnen:

```bash
cd ~/roboter_ws
python3 -m pip install -r src/base_hardware/requirements-modbus.txt
python3 tools/kartierung/roboterknoten.py --still
python3 tools/kartierung/encoder_position_pruefen.py \
  --confirm-stack-stopped --samples 20
```

`--confirm-stack-stopped` beendet selbst keinen Prozess. Das Werkzeug bricht
zusätzlich ab, wenn es bereits einen Besitzer des seriellen Ports findet.

Für eine markierte Radumdrehung eines einzelnen Motors, nur unter den
mechanischen und elektrischen Sicherheitsbedingungen aus H2:

```bash
python3 tools/kartierung/encoder_position_pruefen.py \
  --confirm-stack-stopped --measure-wheel 1 --turns 1 --gear-ratio 10
```

Die Messung in beiden Richtungen und für Motor 1 und 2 wiederholen. Der genaue
Akzeptanzvertrag, insbesondere Counts, `0x0011` und `0x0101`, steht in
`docs/ENCODER_ODOMETRIE_FIX.md`.

## Selbstheilenden Betrieb motorlos prüfen

`selbstheilung_stillstand_pruefen.py` prüft einen bereits laufenden Stack mit
`self_healing:=true` ([Konzept](../../docs/wohnungserkundung/KONZEPT_SELBSTHEILUNG.md)).
Das Skript publiziert nichts, sendet keine Aktion und ruft nur
`GetParameters`/`ListParameters` auf. Es ist **keine Fahrfreigabe**.

| Bereich | Prüft |
|---|---|
| A Explorer | jeder Wert aus `self_healing_params.yaml` ist live gesetzt, Baum `navigate_to_pose_self_healing.xml` |
| B Nav2-Overlay | jeder Wert aus `nav2_params_self_healing.yaml` (Unbekanntes planbar, −0,05 m/s, `simulate_ahead_time`) |
| C Verdrahtung | Behavior-Server an `cmd_vel_nav_raw` statt `cmd_vel_recovery_blocked`, `/backup` vorhanden, Fahrtor liest mit, `controller_server` hört auf `/speed_limit`, `/cmd_vel` vom `collision_monitor` |
| D Stillstand | `base_hardware` mit `dry_run=true` und `allow_rs485=false`, auf `/cmd_vel` kein Befehl ungleich null |
| E VL53 (optional) | Höhe der VL53-Treffer über dem Boden und welche davon die Höhenfilter von Kostenkarten und `collision_monitor` verwerfen |

Bau und Start auf dem Jetson: nicht auf `~/roboter_ws/install` aufbauen. Das
ist dort der August-Stand ohne `amadeus_map_identity`. Stattdessen wie bei den
AP06-Kandidaten v11–v17 einen 14-Paket-Build in einem eigenen Release-Ordner
mit den Unterbauten des v17-Releases anlegen. Die vollständigen Befehle stehen
im Auftrag SH-1 ([AGENTENAUFTRAG](../../docs/wohnungserkundung/AGENTENAUFTRAG.md)).

In einer Shell mit dieser Umgebung:

```bash
# Terminal 1: Stack motorlos, active_drive und enable_auto_explore bleiben false
python3 tools/kartierung/roboterknoten.py --still
ros2 launch robot_bringup app_mapping.launch.py self_healing:=true start_web_gui:=false

# Terminal 2: nach etwa 30 s
python3 tools/kartierung/selbstheilung_stillstand_pruefen.py \
  --json ~/.local/share/amadeus/pruefungen/selbstheilung_stillstand.json
```

Ohne `active_drive` liefert die Basis keine gemessene Odometrie; Karte und aktive
Nav2-Kinder sind für A–D nicht nötig (LAB-1 §3). Exitcode 0 = bestanden,
1 = mindestens ein `FEHL`, 2 = Explorer nicht erreichbar.

Niedrige Hindernisse (Bereich E): Stack wie oben, Testobjekt mittig vor den
Roboter legen, Höhe und Abstand ab Fahrzeugfront notieren, dann je Lage

```bash
python3 tools/kartierung/selbstheilung_stillstand_pruefen.py \
  --vl53-s 10 --notiz "Klotz 6 cm, 0,35 m" \
  --json ~/.local/share/amadeus/pruefungen/vl53_06cm_035.json
```

Messreihe: einmal ohne Objekt (Bodenreflexe?), dann 3, 6, 10 und 15 cm hoch bei
0,30 m und 0,38 m ab Fahrzeugfront (Geometrie-Erwartung im Auftrag SH-1). `verworfen` zählt Treffer unter dem wirksamen Filter
(`min_obstacle_height`/`min_height` 0,05 m über `base_link` = etwa 0,14 m über
Boden); `zeilen` zeigt, welche Sensorzeile das Objekt trifft. Die JSON-Dateien
bleiben lokal.

## Fahrtprotokoll für Laborfahrten im Selbstheilungsbetrieb

`selbstheilung_lauf_protokoll.py` wird vor dem Missionsstart gestartet und
endet von selbst kurz nach dem Missionsende. Es abonniert nur Status- und
Messtopics und publiziert nichts. Die JSON-Zusammenfassung enthält:
- Zustandsfolge und Heilungsverlauf;
- HWT-, Not-Aus- und Tempolimit-Wechsel;
- maximale Fahrbefehle und die Strecke laut `/odom`;
- VL53-Lücken;
- die automatisch prüfbaren Kriterien der Abnahmestufe 1.

```bash
python3 tools/kartierung/selbstheilung_lauf_protokoll.py \
  --json ~/.local/share/amadeus/pruefungen/lauf1_protokoll.json
```

Exit 0 heißt, die automatischen Kriterien sind erfüllt. Kontakt, Eingriffe,
Nav2-Zustand und Absturzfreiheit bleiben manuell zu bestätigen. Der vollständige
Ablauf steht im Auftrag SH-3
([AGENTENAUFTRAG](../../docs/wohnungserkundung/AGENTENAUFTRAG.md), aktiv seit 02.11.2026).

## Automatische LiDAR-Raumkartierung

Die automatische Kartierung arbeitet bewusst in drei Phasen:

1. kontrollierter 360-Grad-Rundblick mit 0,12 rad/s; der tatsaechliche Winkel,
   Fortschritt, Drehrichtung und anschliessende Stillstand kommen aus der
   Encoder-Odometrie;
2. Frontier-Exploration auf der laufend aktualisierten SLAM-Karte. Ziele
   liegen im bereits bekannten Freiraum vor den Grenzen zu unbekanntem Raum,
   besitzen Sicherheitsabstand und werden nach jedem Fahrabschnitt neu
   bewertet. Vor einem groesseren Richtungswechsel richtet sich der Roboter
   mit einem konstanten, encodergeprueften Drehkommando aus und bestaetigt den
   Stillstand; erst danach erhaelt Nav2 das eigentliche Fahrziel.
3. adaptive Flaechenabdeckung. Sobald keine sichere Frontier mehr uebrig ist,
   wird die tatsaechlich gemessene Fahrspur mit der zusammenhaengenden, um
   0,40 m erodierten Freiflaeche verglichen. Der geodaetisch am weitesten
   entfernte noch nicht abgedeckte sichere Punkt wird zum Folgeziel. Dadurch
   erzeugen groessere oder verwinkelte Raeume automatisch mehr Ziele.

Die Kartenaufloesung bleibt bei 3 cm. Das ist fuer den rund 18-m2-Raum ein
guter Kompromiss aus Wanddetail, stabiler Frontier-Erkennung und Rechenlast
auf dem Jetson. Eine feinere Zellgroesse behebt weder Odometriefehler noch
dynamische Hindernisse und wuerde die Navigation unnoetig verteuern.

Der verifizierte Sensorframe-Vertrag lautet `laser_scan_dir: true` und
`tf_yaw: +1.5708`. Der Treiber publiziert damit ROS-konform gegen den
Uhrzeigersinn; der Montage-TF bildet den physischen Vorwaertsstrahl korrekt
auf `base_link +X` ab. Beide Werte sind gekoppelt und duerfen nie einzeln
geaendert werden.

Motorloser Gesamttest:

```bash
cd ~/roboter_ws
bash tools/kartierung/start_automatische_kartierung.sh \
  active_drive:=false enable_auto_explore:=true
```

Fuer iOS-/Web-App, Live-Karte, Raumeditor und Erkundung stattdessen den
einzigen gemeinsamen App-Launch verwenden:

```bash
cd ~/roboter_ws
bash tools/kartierung/start_app_erkundung.sh \
  active_drive:=false enable_auto_explore:=true
```

Dieser Starter nimmt Kartenmanager, Semantikmanager und rosbridge mit. Er
bricht ab, falls einer davon oder ein alter Missions-/Explorer-Stack bereits
laeuft. Den alten Einzelstart zuerst in seinem Terminal sauber mit Strg-C
beenden; nie `robot.launch.py`, `smartphone_gui.launch.py` oder
`nav_mapping.launch.py` parallel starten.

Scharfer Start nur nach persoenlicher Freigabe, freiem Raum und erreichbarem
Hard-Not-Aus:

```bash
cd ~/roboter_ws
AMADEUS_FAHRFREIGABE=JA \
  bash tools/kartierung/start_app_erkundung.sh \
  active_drive:=true enable_auto_explore:=true
```

Der Launch startet absichtlich noch keine Mission. Erst wenn Basisstillstand,
LiDAR, beide VL53, Odometrie, SLAM-Karte, Kollisionsmonitor und Nav2 bereit
sind, genau einen Auftrag senden:

```bash
ros2 topic pub --once /mission_manager/command_json std_msgs/msg/String \
  "{data: '{\"type\":\"explore\"}'}"
```

Ein laufender Auftrag wird fail-closed abgebrochen mit:

```bash
ros2 topic pub --once /mission_manager/command_json std_msgs/msg/String \
  "{data: '{\"type\":\"cancel\"}'}"
```

Der Rundblick beendet sich ausserdem selbst, wenn nach 15 Sekunden im Mittel
weniger als 0,01 rad/s erreicht werden, die Odometrie ausfaellt, der Roboter in
die falsche Richtung dreht, acht Sekunden keinen Fortschritt macht oder das
210-Sekunden-Limit erreicht. Das Zeitbudget beruecksichtigt, dass der aktive
Kollisionsmonitor die Drehung in seiner SlowZone auf 30 % reduziert. Die
gesamte Mission endet spaetestens nach 20 Minuten; ein einzelnes Nav2-Ziel
nach 150 Sekunden. Erfolgreich bediente Frontier-Umfelder werden im Radius
von 0,60 m nicht erneut angefahren; 20 Frontier-Ziele sind die zusaetzliche
fail-closed Obergrenze. Recovery-Drehungen und -Rueckwaertsfahrten von Nav2
sind nicht mit der Hardware verbunden.

Ein beendeter Frontier-Abschnitt ist noch keine vollstaendige Raumabdeckung.
Standardmaessig meldet der Explorer erst Erfolg, wenn mindestens 85 % der
sicher befahrbaren Flaeche innerhalb von 0,65 m zur real gemessenen Fahrspur
liegen. Hoechstens 14 Abdeckungsziele begrenzen die dritte Phase. Zeitlimit
oder fehlendes sicheres Ziel unterhalb 85 % bleiben Fehler. Der 1-Hz-Status
auf `/explore/status_json` liefert `coverage_percent` und setzt
`map_ready_to_save:true` nur nach bestaetigtem Abschluss.

Seit dem Wohnungsbefund vom 18.08.2026 verwendet die lokale Costmap die
gemessene asymmetrische Rechteckhuelle `x=-0,11..+0,31 m`, `y=+/-0,23 m` plus
0,02 m Padding. Die Front schliesst die VL53-Montage ein. NavFn plant global
mit 0,28 m Radius; der lokale Regler und `collision_monitor` pruefen die volle
Kontur. Der Explorer erodiert Ziel- und Abdeckungsflaeche kreisfoermig um
0,28 m statt quadratisch um 0,40 m. Die schmalste gemessene Tuer ist 0,68 m
breit; fuer den lokal gepaddeten Footprint bleiben 0,09 m je Seite.
Ein motorloser NavFn-Test plante auf einer 3-cm-Synthetikkarte geradlinig
durch eine 0,69-m-Oeffnung (`ComputePathToPose: SUCCEEDED`).
Fuer die einzelne reale Tuerabnahme muss der App-Launch den Overlay
`install/explore/share/explore/config/door_test_params.yaml` erhalten. Er
begrenzt auf Rundblick/Vorausrichtung plus maximal ein Frontier-Ziel, schaltet
Coverage aus und bricht nach hoechstens 300 s ab. Vor dem Explore-Kommando
beide VL53-Punktwolken und die aktiven Parameter auslesen.
Die Mehrraumstrategie und Abnahmereihenfolge stehen in
`docs/WOHNUNGSERKUNDUNG_STRATEGIE.md`.

Die Karte zwischendurch rendern und ansehen. Erst eine plausible Karte ueber
den Kartenmanager speichern. Danach Auftrag abbrechen, Nullkommando und 0 rpm
pruefen und ausschliesslich den Launch-Prozess einmal mit Strg-C beenden.
Wohnungsgeometrie, Bags und Diagnosebilder bleiben lokal.

## Reihenfolge einer kompletten Kartenaufnahme

```bash
# 1) SLAM starten - Motoren werden SCHARF, Not-Aus bereithalten
./start_slam.sh /pfad/zum/slam.log

# 2) Kartierfahrt (Zeitbudget in Sekunden)
python3 kartierfahrt.py 900

# 3) Karte sichern, SOLANGE SLAM noch läuft
ros2 service call /robot_map_manager/save_map std_srvs/srv/Trigger

# 4) sauber beenden - prüft selbst, ob das Wörterbuch geschrieben wurde
./stop_slam.sh
```

## Manuelle Räume nach der Kartenaufnahme

Die Raumebene verändert weder RTAB-Map noch das OccupancyGrid. Sie darf erst
nach einem bestätigten Save derselben Karte bearbeitet werden und wird unter
deren SHA-256-Fingerabdruck separat gespeichert:

```text
~/.local/share/amadeus/semantic_maps/<fingerprint>/
```

Die sichere Reihenfolge ohne Fahrbefehl lautet:

1. `/robot_map_manager/status_json` zeigt die erwartete Live-Karte.
2. In der Amadeus-App **Karte für Räume speichern** bewusst auslösen.
3. Warten, bis `/semantic_map/status_json` denselben Fingerabdruck und
   `editable:true` meldet.
4. Raum als Polygon zeichnen, Zielpunkt strikt innerhalb setzen und speichern.

Ein Kartenwechsel sperrt das alte Overlay. Es wird nicht automatisch auf eine
neue Wohnungskarte übertragen. Details und Negativtests stehen in
`docs/SEMANTIC_MAP_INTEGRATION.md` und `docs/ROBOT_TRANSFER.md`.

### Gespeicherte Karte zeigen und Räume benennen, ohne Antrieb (seit 05.12.2026)

Für das Werkzeug „Wohnung kartografieren“ (`docs/handkartierung/KONZEPT.md`):

```bash
source ~/roboter_worktrees/kif8.env          # ROS-Umgebung mit beiden Managern
bash tools/kartierung/start_karte_ansehen.sh --liste
bash tools/kartierung/start_karte_ansehen.sh NAME/VERSION /pfad/launch.log
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft   # danach: nichts übrig?
```

Gestartet werden nur Kartenserver (mit der gewählten Fassung),
Kartenspeicher, Raumspeicher und die Verbindung zur App; kein Antrieb, kein
Laser, keine Fahrbefehle. Die Vorprüfung nimmt nur Fassungen aus dem
Kartenspeicher, sagt den Fingerabdruck voraus, mit dem der Kartenserver die
Fassung veröffentlichen wird (Rasterweite als float32 wie in
`nav_msgs/MapMetaData`), und bricht ab, wenn er nicht der gespeicherte ist;
sonst hingen die Räume nicht an der Karte. Beenden mit genau einem SIGINT an
die PID des Skripts (es ersetzt sich durch `ros2 launch`). Danach mit
`--laeuft` prüfen, dass nichts übrig ist. Ob `ros2 launch` das SIGINT selbst
an die Knoten weiterreicht, hängt davon ab, ob er an einem Terminal hängt:
Ohne Terminal (stdin aus `/dev/null`, wie in den Aufträgen mit `nohup … <
/dev/null &`) gilt er als nicht interaktiv und reicht es weiter (K-2a: zweimal
ohne Nachhilfe). Interaktiv nimmt er an, das Terminal habe die Knoten schon
erreicht, und hilft nach 5 s mit SIGTERM nach („failed to terminate …
escalating to 'SIGTERM'“; so in den Proben bis 05.12.2026). Beides endet
sauber, beide Speicher schreiben atomar.
`karte_ansehen_probe.py` prüft die ganze Kette abgeschirmt mit einer
künstlichen Karte (eigene Domäne, nur lokal, temporäres Heimatverzeichnis).

### Wohnung von Hand kartieren: Kartiersitzung (seit 05.12.2026)

Der Mensch fährt mit dem DualShock, Amadeus misst nur; die App zeigt die
wachsende Karte. Gestartet werden Laser, Kreisel, Radsensoren, EKF und
`slam_toolbox` (unverändert `slam_lidar_hwt601.launch.py`, dazu die eigene
Einstellung `src/robot_bringup/config/slam_toolbox_handkartierung.yaml` mit
3 cm), die Fernbedienung (unverändert `teleop_joy.launch.py`, Fahrbefehle
direkt auf `/cmd_vel`) und die App-Dienste. **Keine Nahbereichssensoren,
kein Kollisionsmonitor, kein Nav2** (Entscheidung des Projektinhabers vom
02.12.2026). Mit Antrieb nur mit der festgehaltenen Freigabe aus
`docs/handkartierung/AUFTRAG.md`; LAB-1 deckt diese Handfahrt nicht.

```bash
source ~/roboter_worktrees/kif8.env; D=~/sitzung; mkdir -p "$D"
python3 tools/kartierung/kartiersitzung.py --vorpruefung --ohne-antrieb
nohup env --default-signal=INT bash tools/kartierung/start_kartiersitzung.sh \
    --ohne-antrieb --steht-still "$D/sitzung.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/sitzung.pid"
python3 tools/kartierung/kartiersitzung.py --zustand --ohne-antrieb   # BEREIT?
python3 tools/kartierung/kartiersitzung.py --fahrbefehle 30           # nur lesen
python3 tools/kartierung/kartiersitzung.py --speichern                # wie die App
P=$(cat "$D/sitzung.pid")               # genau ein SIGINT, nur wenn die PID noch der Start ist
tr '\0' ' ' < "/proc/$P/cmdline" | grep -q 'launch .*kartiersitzung.launch.py' && kill -INT "$P"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft
bash tools/kartierung/start_karte_ansehen.sh wohnung/VERSION /pfad/ansehen.log
python3 tools/kartierung/kartiersitzung.py --speicherstand            # Räume?
```

- Im Hintergrund ohne Terminal starten (wie oben): Dann reicht `ros2
  launch` das eine SIGINT selbst weiter, und ein Abbruch der SSH-Verbindung
  beendet die Sitzung nicht. Im Vordergrund einer SSH-Sitzung **nicht mit
  Antrieb**: SIGHUP beendet den Antrieb ohne Stoppbefehl.
- Vor dem Start prüft das Skript ohne ROS (Geräte da und von keinem eigenen
  Prozess geöffnet, Fernbedienung, kein anderer Start, kein `ros2 run` oder
  `ros2 topic pub`) und mit ROS im ganzen Netz (`--vor-start`: niemand sendet
  oder empfängt `/cmd_vel`, `/joy`, `/cmd_vel_smoothed` oder `/map`, kein
  Knoten einer Sitzung läuft).
- `--steht-still` ist Pflicht: Der Kreisel misst nach dem Start seinen
  Nullpunkt (etwa 25–30 s, `operator_stationary_confirmed`). **Amadeus
  nicht bewegen, bis `--zustand` BEREIT meldet.**
- `--zustand` vor jeder Fahrt (erst Stillstand, dann Bewegung): Die
  Fernbedienung ist die einzige Quelle (`/joy` nur von `joy_node` an
  `teleop_twist_joy_node`, `/cmd_vel` nur von dort), mit Antrieb genau ein
  Empfänger (`base_hardware`), ohne Antrieb keiner; mitlesende Werkzeuge
  (`kartiersitzung_*`, `ros2 topic echo`) sind erlaubt. Der Kreisel ist
  bereit, Laser, Radsensoren (`/fusion/hwt601/wheel_odom_raw`) und Lage
  laufen, die Karte kommt nur von `slam_toolbox` und hat 3 cm. `/odom` allein
  beweist die Radsensoren nicht: Der EKF gibt es auch nur mit dem Kreisel aus
  (K-2b: Antrieb antwortete über RS485 nicht, `/odom` lief weiter).
- Die Verbindung zur App ist begrenzt (seit 05.12.2026, Bereich Netzwerk):
  Die App liest nur Karte und Status und sendet nur an Kartenspeicher,
  Raumspeicher und Kartierdienst; keine Fahrbefehle, keine Aktionen; Dienste
  nur unter `/rosapi/*`, das rosbridge immer anhängt (`--vor-start` meldet
  einen rosapi-Knoten als nicht frei). Der Start prüft vorher, dass rosbridge die Begrenzung kennt (ab
  2.0.7), sonst startet nichts. Mit Antrieb lehnt die Startdatei eine
  unbegrenzte App-Verbindung ab. Probe: `app_verbindung_probe.py`.
- Die Laser- und Kreiselstarts und `teleop_joy.yaml` kommen aus der
  geladenen Umgebung (Release); das Startskript zeigt, ob sie diesem Stand
  gleichen.
- Speichern legt die Karte unter dem Namen `wohnung` ab, wie die App. Die
  Räume werden danach auf der bereitgestellten Fassung benannt; auf der
  wachsenden Karte bindet der Raumspeicher nicht.
- `kartiersitzung_probe.py` prüft die Kette ohne Roboter: gespielte Wohnung
  (zwei Räume, eine Tür), gespielte Fernbedienung und gespielter Laser mit
  wechselnder Strahlenzahl, dahinter echte Scan-Vereinheitlichung, echtes
  `slam_toolbox` mit derselben Einstellung, echter Kartenspeicher, danach
  „Karte ansehen“ mit gleichem Fingerabdruck. Zahlen gelten nur für die
  gespielte Wohnung.

### Knopf „Wohnung kartografieren“: App-Betrieb mit Kartierdienst (seit 05.12.2026)

Statt von Hand startet man einmal den App-Betrieb; den Rest macht man in der
App (Reiter „Karte“, Bereich „Wohnung kartografieren“):

```bash
source ~/roboter_worktrees/kif8.env; cd ~/roboter_worktrees/selbstheilung-v2; D=~/app_betrieb; mkdir -p "$D"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft            # nichts darf laufen
nohup env --default-signal=INT ros2 launch "$PWD/src/robot_bringup/launch/app_betrieb.launch.py" \
    antrieb_erlaubt:=false > "$D/app_betrieb.log" 2>&1 < /dev/null &
echo $! > "$D/app_betrieb.pid"
python3 tools/kartierung/kartierdienst.py --beobachten 3600          # nur lesen
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft --dauerteil  # neben dem App-Betrieb
P=$(cat "$D/app_betrieb.pid")           # genau ein SIGINT, nur an den geprüften Start;
tr '\0' ' ' < "/proc/$P/cmdline" | grep -q 'launch .*app_betrieb.launch.py' && kill -INT "$P"
# (beendet auch eine laufende Sitzung oder Karte mit genau einem SIGINT)
```

- **App-Betrieb** (`app_betrieb.launch.py`): begrenzte Verbindung zur App,
  Kartenspeicher, Raumspeicher, Kartierdienst. Startet keinen Antrieb.
  Über den Pfad aus dem Arbeitsstand starten (der Kartierdienst liegt unter
  `tools/`).
- **Kartierdienst** (`kartierdienst.py`): reiner Prozessstarter. „Starten“
  (nur mit bestätigtem Stillstand) ruft `start_kartiersitzung.sh --dauerteil`
  auf, also dieselben Prüfungen wie von Hand; „Bereit zum Fahren“ meldet er
  erst, wenn `--zustand` BEREIT sagt. „Fertig“ speichert (Name `wohnung`),
  verlangt dabei, dass die gespeicherte Fassung die gezeigte Karte ist,
  beendet die Sitzung mit genau einem SIGINT und stellt die Fassung über
  `start_karte_ansehen.sh --dauerteil` bereit. „Abbrechen“ beendet ohne
  Speichern; „Karte schließen“ beendet „Karte ansehen“.
- **Antrieb:** Ob der Knopf mit Antrieb startet, bestimmt nur
  `antrieb_erlaubt` beim Start des App-Betriebs (Vorgabe false), nie die
  App; `true` nur mit der festgehaltenen Freigabe aus dem Auftrag.
- **Neben dem App-Betrieb** gelten die Prüfungen mit `--dauerteil`: Er muss
  vollständig laufen, jeder seiner Teile genau einmal; alles andere wird
  weiter gemeldet. Die Proben (`*_probe.py`) laufen nur ohne App-Betrieb.
- Nach einem Neustart startet der Kartierdienst nie von selbst; läuft beim
  Start schon etwas, meldet er einen Fehler. Beim eigenen Ende beendet er
  eine laufende Sitzung oder Karte mit genau einem SIGINT; ein weiteres
  SIGINT an ihn bricht dieses Aufräumen nicht ab. Jeder Start bekommt höchstens
  ein SIGINT; reagiert er nicht, meldet der Dienst das und wartet, bis er von
  selbst endet (nach „Fertig“ stellt er die Karte dann noch bereit).
- Ein SIGINT an die Startskripte, solange sie noch prüfen, bricht sie ab
  („ABBRUCH: SIGINT vor dem Start“); danach wird nichts mehr gestartet.
- Der App-Betrieb begrenzt die App-Verbindung immer (`themen_begrenzen` ist
  dort fest `true`, auch gegen die Kommandozeile). `app_dienste.launch.py`
  begrenzt, außer bei ausdrücklich `false`/`0`.
- Der Beobachter (`kartierdienst.py --beobachten`) liest nur und zählt in den
  Prüfungen nicht als zweiter Kartierdienst.
- `kartierdienst_probe.py` prüft den ganzen Ablauf ohne Roboter: echter
  App-Betrieb und Kartierdienst, gespielte Geräte und App.

### Raumfahrt auf der Handkarte (K-6b, seit 08.12.2026)

Amadeus findet sich auf einer gespeicherten Fassung wieder und fährt auf
Auftrag in einen benannten Raum, ohne Nahbereichssensoren (Entscheidung vom
07.12.2026, `docs/handkartierung/KONZEPT.md` Abschnitte 9 und 10.6). Vorgabe
ist **ohne Antrieb**; mit Antrieb nur mit der **datierten Freigabe** eines
Auftrags, dessen erste Überschrift in `docs/handkartierung/AUFTRAG.md` genau
dieses Muster hat:

```text
# Aktueller Auftrag der Handkartierung: K-6c – TITEL (mit Antrieb, freigegeben am TT.MM.JJJJ)
```

Hauptregel ist diese positive Freigabe mit Datum, keine Liste verbotener
Wörter. Der Titel beginnt mit genau einer Stufe K-6, K-6a, K-6b … und endet
genau mit „(mit Antrieb, freigegeben am TT.MM.JJJJ)“ (Tag und Monat
zweistellig, Jahr vierstellig); danach steht nichts mehr (auch kein „–
erledigt“), und die Überschrift nennt keine weitere Stufe K-… und keine
zweite Freigabe („freigegeben am“ genau einmal). Nach der
Stufe folgt Leerraum oder ein Doppelpunkt („K-6c–Raumfahrt“, „K-6c.“ oder
„K-6.3“ sind keine Stufe). Das Datum muss ein gültiges Datum sein, darf nicht
in der Zukunft liegen und höchstens 14 Tage alt sein; verglichen wird mit dem
lokalen Datum des Rechners, auf dem die Prüfung läuft. Es gibt **keine
Toleranz** für eine falsch gehende Uhr: Geht die Uhr des Jetson nach, liegt
eine Freigabe von heute „in der Zukunft“ und sperrt – dann die Uhr richten,
nicht das Datum. Eine ältere Freigabe wird mit neuem Datum neu festgehalten.
Das alte Muster „(mit Antrieb)“ ohne Datum gibt nichts mehr frei.

Gibt Christopher erst vor Ort frei (seit K-6x), endet die Überschrift bis dahin
mit „(mit Antrieb, Freigabe folgt vor Ort)“ und sperrt jeden Start mit Antrieb.
Der Auftrag enthält dann den Schritt, der nach seiner Antwort das Datum dieses
Tages einträgt, und den, der es am Ende des Tages wieder herausnimmt.

Zusätzlich sperren weiterhin „ohne Antrieb“, „motorlos“, „nur lesen“ und diese
starken Sperren (ganze Wörter, Groß/klein egal, auch vor der Freigabe):
kein, keine, keiner, keinen, keinem, keines; „nicht“ vor einem Verb der
Freigabe mit höchstens drei Wörtern dazwischen (nicht … freigegeben,
freigeben, freigeschaltet, übergeben, erteilt, aktiv/aktiviert, starten,
fahren, gültig, erlaubt, genehmigt, bestätigt, zugelassen – etwa „noch nicht
von Christopher freigegeben“, „Freigabe nicht mehr gültig“); gilt (…) nicht;
ohne (…) Freigabe; wartet auf (…) Freigabe; Freigabe … folgt, offen oder
ausstehend (höchstens drei Wörter dazwischen, etwa „Freigabe durch
Christopher folgt“, „Freigabe noch offen“); erst nach (…) Freigabe;
ungültig, storniert, verboten, widerrufen, entzogen, abgebrochen,
zurückgezogen, ausgesetzt, Entwurf, abgeschlossen, beendet, erledigt,
ausgeführt, aufgehoben, abgesagt, pausiert, unterbrochen, gestoppt, gesperrt,
stromlos, verschoben, vertagt, durchgeführt, zurückgenommen, verweigert,
abgelaufen, Vorschlag („(…)“ = höchstens ein Wort dazwischen). Mehrdeutige
Einzelwörter sperren nicht allein: noch, nicht, offen, folgt, gefahren,
inaktiv, ausstehend. Frei ist darum etwa „K-6c – Erste Raumfahrt im Labor, Gefahren
beachten (mit Antrieb, freigegeben am 09.12.2026)“ – an einem Tag, an dem
diese Freigabe höchstens 14 Tage alt ist. Ein Titel mit einer starken Sperre
(„K-6d – Raumfahrt, keine Kisten im Weg (mit Antrieb, freigegeben am …)“)
sperrt; dann anders formulieren.

```bash
source ~/roboter_worktrees/k6b.env; cd "$SH_SRC"; D="$SH_PR/k6b"; mkdir -p "$D"
python3 tools/kartierung/raumfahrt_pruefen.py --vor-start                  # frei?
nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still \
    --fassung wohnung/VERSION --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/raumfahrt.pid"                       # PID des Starts (exec auf ros2 launch)
python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb     # BEREIT?
python3 tools/kartierung/raumauftrag.py --raum Labor --ohne-antrieb        # ein Auftrag
python3 tools/kartierung/raumauftrag.py --abbrechen                        # Auftrag beenden
python3 tools/kartierung/raumauftrag.py --beobachten 120                  # nur lesen
P=$(cat "$D/raumfahrt.pid")                        # genau ein SIGINT, nur an den geprüften Start
tr '\0' ' ' < "/proc/$P/cmdline" | grep -q 'launch .*raumfahrt.launch.py' && kill -INT "$P"
python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft                 # nichts übrig?
```

- **Start** (`raumfahrt.launch.py`): Basis mit Laser, Kreisel,
  Radsensoren und EKF (`raumfahrt_basis.launch.py`; den Antrieb nur mit
  `antrieb:=true`), Kern mit Fassung, Kartenspeicher, Raumspeicher,
  Wiederfinden, Nav2 (`nav2_raumfahrt.yaml`: Laser in der lokalen
  Kostenkarte, keine Ausweichmanöver), Kollisionsmonitor nur mit dem Laser
  (`kollisionsmonitor_raumfahrt.yaml`), Fahrtor mit Raumfahrt-Schalter,
  `safety_monitor`, `mission_manager` (`raumfahrt_kern.launch.py`), App-
  Verbindung im Modus `raumfahrt`. Die Startdatei nimmt nur ihre eigenen
  Argumente an; Argumente der eingebundenen Dateien (etwa die Montage des
  Lasers) lehnt sie ab. Der Kern bricht ab, wenn Fahrtor oder
  `mission_manager` älter sind als K-6b.
- **Wiederfinden** (`start_raumfahrt.sh --wiederfinden STUFE`, Paket
  Wiederfinden, KONZEPT 10.15): geht als `wiederfinden:=STUFE` an
  `raumfahrt.launch.py`; ohne die Option kein Argument, Vorgabe `aus` (wie
  vor dem Paket). Startbar sind `aus`, `beobachten`, `pruefen`, `suchen` und
  `umsehen`:
  `beobachten` schaltet im `global_scan_localizer` die laufende Lageprüfung
  ein (Urteile auf `/localization/pose_check_json`), niemand handelt danach;
  Wächter, Fahrtor und `mission_manager` bleiben wie mit `aus`. `pruefen`
  schaltet dazu im Wächter die Lageprüfung als Freigabebedingung und den
  Schatten „Bewegung ohne Befehl“ ein (`continuous_pose_check`,
  `unbidden_motion_watch`) und im `mission_manager` die Standortmeldung
  (`report_localization_state`); nach einem Standortverlust hält das Fahrtor
  bis zum Neustart. `suchen` schaltet dazu im Wächter die neue Suche im
  Stand ein (`auto_relocalization`): Nach einem Verlust wartet er auf
  Stillstand und startet selbst einen Vollscan-Auftrag wie beim Start, leert
  die lokale Kostenkarte und sendet nie Fahrbefehle; nach gescheiterten
  Aufträgen „braucht Hilfe“, Schieben oder Drehen von Hand beginnt neu. Eine
  beendete Raumfahrt bleibt beendet (neu beauftragen). `umsehen` (Wiederfinden
  Commits 28–30) schaltet dazu im Wächter das Umsehen-Fenster ein
  (`allow_look_around`) und startet den Umsehen-Knoten
  `localization_look_around` (bei 12 s mit der Schutzkette): Nach einem
  erschöpften Suchauftrag darf der Wächter ein Fenster öffnen, in dem der
  Knoten auf der Stelle drehen dürfte. Ohne den Zusatz `--heck-bestaetigt`
  legt der Knoten keinen Sender für Fahrbefehle an und lehnt jedes Fenster
  ab („Bereich hinter Amadeus nicht einsehbar“): **Amadeus dreht nicht**,
  danach „braucht Hilfe“ mit diesem Grund. `umsehen` geht wie `suchen` auch
  mit `--antrieb`. **`pruefen` nur ohne
  `--antrieb`:** Entscheidung des Integrators 3.8 (KONZEPT 10.16), `pruefen`
  geht nur zusammen mit `suchen` mit Antrieb an den Roboter; mit `--antrieb`
  also `--wiederfinden suchen` (schließt `pruefen` ein). Skript und
  `raumfahrt.launch.py` brechen `pruefen` mit Antrieb ab (Rückgabe 3).
  **Zusatz `--heck-bestaetigt`** (Wiederfinden Commits 31–33,
  `wiederfinden_heck_bestaetigt:=true`, Vorgabe false): nur mit
  `--wiederfinden umsehen` (sonst Rückgabe 3). Dann bekommt das Fahrtor
  `allow_look_around_unseen_rear` und der Umsehen-Knoten
  `rear_unseen_confirmed` (je `true`): **Beim Umsehen dreht Amadeus von
  selbst auf der Stelle; nach dem Absetzen nicht direkt hinter ihm stehen
  bleiben (KONZEPT 10.18).** Den Bereich direkt hinter ihm sieht der Laser
  nie; eine Berührung der Heckecke (etwa 4 cm/s) ist möglich, der Abbruch
  kommt erst danach. Der Projektinhaber hat dem zugestimmt; gesetzt wird
  der Zusatz nur in einem Auftrag. Das Skript gibt `--heck-bestaetigt` an
  `raumfahrt_pruefen.py --vor-start` weiter und nennt es in der Zeile zum
  Zustand. Das Werkzeug fragt `allow_look_around_unseen_rear` des Fahrtors
  immer einzeln ab (`TOR_SOLL` bleibt ohne den Zusatz wie vor dem Paket):
  mit dem Zusatz muss er `true` sein, ohne ihn „nicht deklariert oder
  false“ (`true` ohne den Zusatz ist ein Grund, auch ohne Antrieb); mit
  `umsehen` ebenso `rear_unseen_confirmed` des Umsehen-Knotens. Nur mit dem
  Zusatz sendet auf `/cmd_vel_localization_raw` (Sucheingang des Fahrtors)
  genau der Umsehen-Knoten; fehlt er dann, sendet ein zweiter oder ein
  fremder: NICHT BEREIT. Ohne den Zusatz ist jeder Sender dort ein Grund
  (auch der Umsehen-Knoten). **Zusatz `--bewegung-scharf`**
  (Wiederfinden Commits 21–23, `wiederfinden_bewegung_scharf:=true`, Vorgabe
  false): nur mit `--wiederfinden pruefen`, `suchen` oder `umsehen` (sonst Rückgabe 3;
  „`pruefen` nur ohne `--antrieb`“ gilt weiter). Dann entzieht Bewegung ohne
  Fahrbefehl (Drehung laut Kreisel oder Weg laut Radsensoren, während das
  Fahrtor null ausgibt; Nachlauf unter 2,0 s zählt nicht) die
  Standortfreigabe des Wächters sofort (`unbidden_motion_loss`); mit
  `suchen` und `umsehen` sucht er nach 1,0 s Stillstand neu, mit `pruefen` bleibt das
  Fahrtor bis zum Neustart zu. Gerades Schieben ohne Drehung bemerkt er
  nicht (beim Anheben und Schieben über die Stützräder zeigt die Odometrie
  0 m Weg, K-6k); das bleibt Aufgabe der Lageprüfung. Der Zusatz entzieht
  nur nach einer Freigabe aus dem letzten Suchauftrag: Vor der ersten
  Freigabe nach dem Start (Erststart) wertet weder er noch der Ablauf der
  Stufe `suchen` eine Bewegung von Hand, dort bleibt nur die Lageprüfung.
  Deshalb gilt weiter: bei laufendem Start nicht versetzen. Das Skript gibt
  `--bewegung-scharf` an `raumfahrt_pruefen.py --vor-start` weiter und nennt
  es in der Zeile zum Zustand; das Werkzeug prüft dann
  `unbidden_motion_loss` des Wächters (true) und `affects_release` in seinem
  Status. Ohne die Option ist `unbidden_motion_loss true` ein Grund. Am
  Roboter erst nach der Nachrechnung in Missionen (Entscheidung 3.14). Ab
  `beobachten`
  bricht der Kern ab, wenn Lokalisierer oder Lageprüfung älter sind als das
  Paket, ab `pruefen` auch bei altem Wächter oder `mission_manager`, ab
  `suchen` auch bei einem Wächter oder Wiederfinden-Ablauf
  (`relocalization_policy`) vor der Stufe `suchen`
  (`STAND_WIEDERFINDEN`). Das Skript gibt dieselbe Stufe
  an `raumfahrt_pruefen.py --vor-start` weiter und nennt sie in der Zeile zum
  Zustand: `raumfahrt_pruefen.py --zustand --ohne-antrieb --wiederfinden
  beobachten` (bzw. `pruefen`; mit `suchen` und Antrieb `--zustand --antrieb
  --wiederfinden suchen`). Das Werkzeug prüft, dass genau die verlangte Stufe läuft
  (Schalter `continuous_pose_check` des Lokalisierers und Sender von
  `/localization/pose_check_json`); mit `aus` (Vorgabe) gelten „nicht
  deklariert oder false“ und kein Sender, die Ausgabe bleibt wie vor dem
  Paket. Antwortet der Lokalisierer mit `aus` nicht binnen der Frist (etwa
  während einer Vollscan-Suche), ist das nur ein HINWEIS, kein Grund; eine
  höhere Stufe zeigt dann der Sender der Lageprüfung. Mit `beobachten` zeigt eine Zeile die letzte Probe (Urteil,
  Rechenzeit, Alter, nie eine Lage); sie ist nie ein Grund, denn niemand
  handelt danach. Mit `pruefen` verlangt das Werkzeug dazu die Schalter von
  Wächter (`continuous_pose_check`, `unbidden_motion_watch`) und
  `mission_manager` (`report_localization_state`), genau
  `localization_guard` als Sender von `/localization/continuity_epoch`, den
  Wächter als mitlesenden Empfänger von `/cmd_vel_nav` (die
  Fahrbefehlskette erwartet ihn dann zusätzlich, darunter ist er ein Grund)
  und den `mission_manager` als Empfänger von `/localization/status_json`;
  eine Zeile nennt Phase, Art der Freigabe und Grund des Wächters (nach
  einem Verlust: nur ein Neustart gibt wieder frei) und die Zahl der
  Bewegungen ohne Befehl im Schatten (nie ein Grund). Ohne den
  Standortzustand des Wächters im Status, mit Antrieb (verlangt oder im
  Netz; Entscheidung 3.8) oder mit einer niedrigeren, höheren oder
  gemischten Einstellung: NICHT BEREIT. Vor dem Start sind ab `pruefen`
  Wächter, Lokalisierungsvertrag (`localization_contract.py`, Halteregel
  der Freigabe), Lageprüfung (`pose_check.py`, Urteile der Proben),
  Lokalisierer (`global_scan_localizer.py`, bildet und sendet die Proben)
  und Missionsregeln (`execution_policy.py`, Annahmeregel des
  Missionsdienstes) Pflicht: anders gebaut als dieser Stand heißt NICHT
  FREI; ab `suchen` auch `relocalization_policy.py`. Mit `aus` und
  `beobachten` bleiben sie Hinweise.
  `--vor-start --antrieb --wiederfinden pruefen` ist NICHT FREI (der Grund
  nennt `--wiederfinden suchen` als Weg). Mit `suchen` verlangt das
  Werkzeug dazu `auto_relocalization` des Wächters und im Status des
  Wächters den Block des Wiederfinden-Ablaufs (fehlt er: NICHT BEREIT);
  die Zeile zum Wächter nennt dann auch Fall, gescheiterte Suchaufträge und
  den Rat je Phase. Eine weitere Zeile zählt die Zeilen des Wächters in der
  Ausgabe des Starts (`WAECHTER_ZAEHLER`: „Wiederfinden: Freigabe
  entzogen“, „Wiederfinden: Suchauftrag“, „Wiederfinden: Standort
  wiedergefunden“, „Wiederfinden: braucht Hilfe“, „Lokale Kostenkarte
  geleert“, „Lokale Kostenkarte nicht geleert“); sie ist nie ein Grund, eine
  nicht geleerte Kostenkarte ist ein HINWEIS. Den Neustart nach fünf
  Versuchen rät das Werkzeug mit `suchen` nicht mehr, wenn wirklich ein
  Wächter der Stufe `suchen` läuft (`auto_relocalization` als `true`
  gelesen, Block des Ablaufs ohne Fehler im Status): Der Wächter startet
  den nächsten Suchauftrag selbst („kurz warten und noch einmal prüfen“);
  läuft keiner (etwa Stufe `pruefen`), bleibt der Rat der Neustart;
  braucht er Hilfe (Phase `needs_help`), heißt der Rat: Amadeus bei
  laufendem Start an eine freie Stelle schieben und dabei etwas drehen, der
  Wächter sucht dann selbst neu; sucht er nicht neu, Start beenden und neu
  starten (Entscheidung vom 12.12.2026, KONZEPT 10.17; die Odometrie sieht
  beim Schieben nur die Drehung). Vor dem Start ist ab `suchen` auch der
  Wiederfinden-Ablauf (`relocalization_policy.py`) Pflicht; `suchen` mit
  `--antrieb` ist frei. Mit `umsehen` verlangt das Werkzeug dazu
  `allow_look_around` des Wächters, den Knoten `localization_look_around`
  genau mit dieser Stufe (läuft er mit einer niedrigeren Stufe oder fehlt er
  mit `umsehen`: NICHT BEREIT, auch ohne Antrieb), genau den Wächter als
  Sender von `/localization/look_around_window` und genau den Knoten als
  Sender von `/localization/look_around_json` (darunter niemand) und im
  Status des Wächters den Block `look_around`; eine Zeile „Umsehen (Stufe
  umsehen)“ nennt Fenster, Schritte und das letzte Ergebnis des Knotens mit
  Grund (ein abgelehntes Fenster ist ohne `--heck-bestaetigt` der
  Normalfall, kein Grund). Fehlt der Block oder meldet sich der Knoten
  beim Wächter nicht frisch: NICHT BEREIT. Vor dem Start sind ab `umsehen`
  auch Umsehen-Knoten (`localization_look_around.py`) und Drehbereich
  (`turn_area.py`) Pflicht. Mit `aus`
  fragt das Werkzeug auch Wächter und `mission_manager` nach ihren
  Schaltern; „nicht lesbar“ ist dort ebenfalls nur ein HINWEIS (Beleg einer
  höheren Stufe: Sender der Kennung, Empfänger `/cmd_vel_nav` bzw.
  `/localization/status_json`).
- **Anfahrzeit 100 ms (seit K-6c, 10.12.2026):** `start_raumfahrt.sh` gibt
  immer `hwt601_accel_ms:=100` weiter (die Startdatei hat als Vorgabe noch
  2000 ms; ohne Antrieb bleibt der Wert ungenutzt). Der ESS23-RS verteilt
  jede Sollwertänderung auf seine Anfahrzeit: Mit 2000 ms folgt er den
  20-Hz-Rampen von Nav2 nur zu 11–22 % (AT-1b), mit 100 ms zu 96–103 %
  (AT-2). Die erste Raumfahrt mit Antrieb (K-6c) lief ohne das Argument und
  kroch (1,79 m in 169 s, Drehungen etwa viermal langsamer als befohlen).
  Eine Rampe statt zwei (Entscheidung vom 15.11.2026): Nav2 (Glätter) fährt
  sanft an und bremst, der Antrieb folgt direkt. Seit K-6j (11.12.2026)
  bremst der Antrieb in der Raumfahrt auch mit 100 ms
  (`raumfahrt_basis.launch.py`, `BREMSEN_MS`; Grund: K-6i, die Räder folgten
  mit 400 ms nur träge). Die anderen Starts behalten 400 ms
  (`base_hardware_params.yaml`). Jeder Halt ohne Rampe (Kollisionsmonitor,
  Watchdog) ist damit härter; am Roboter gemessen wird das erst mit K-6j.
- **Immer `nohup env --default-signal=INT …`:** Ein Start, der SIGINT
  ignoriert (etwa `nohup … &` aus einem Skript ohne Terminal), ließe sich mit
  genau einem SIGINT nicht beenden; das Skript bricht dann ganz oben ab
  (Rückgabe 2), die Vorprüfung meldet es. Mit `--antrieb` lehnt die
  Vorprüfung auch einen Start im Vordergrund eines Terminals ab.
- **Rückgabe vor dem Start:** 1 Karte ungeeignet, 2 nicht frei (anderer
  Start, Netz, Gerät, Paket, Auftrag, Terminal, ignoriertes SIGINT), 3
  Aufruf, Fassung oder Umgebung falsch oder die Vorprüfung selbst
  gescheitert, 130 SIGINT vor dem Start.
- **Vorprüfung** (`--vor-start`): sperrt auch, wenn Fahrtor oder
  `mission_manager` anders gebaut sind als der Arbeitsstand, aus dem das
  Werkzeug läuft; also immer aus dem Arbeitsstand des Builds aufrufen
  (`$SH_SRC`).
- **`--zustand`** meldet BEREIT nur, wenn alle Knoten aktiv sind, die
  Lokalisierung frei ist, Kreisel und Radsensoren gesund sind, Laser und
  Montage stimmen, Kollisionsmonitor und Glätter die vorgesehenen Werte
  haben (Halteflächen eingeschaltet, höchstens 0,12 m/s, der Takt des
  Glätters genau wie im Produkt, 20 Hz, ohne jede Toleranz; sonst „nicht
  genau wie im Produkt (… Hz statt … Hz)“), `use_sim_time` bei
  `velocity_smoother`, `collision_monitor`, `cmd_vel_mission_gate` und
  `controller_server` aus ist (nicht deklariert ist zulässig; mit
  Simulationszeit stünde am Roboter die Uhr, denn niemand sendet `/clock`,
  und Befehlsfristen liefen nie ab), jedes Thema genau einen Sender hat,
  die App genau die vorgesehenen Themen senden darf, der Startplatz ringsum
  0,20 m frei ist (KONZEPT 10.21) und die Ausgabe des Starts seit dem Start keine abgelehnte
  Änderung am Glätter zeigt (übernächster Punkt). Ohne Antrieb sind unbekannte
  Knoten und eine nicht lesbare Ausgabe des Starts nur ein Hinweis, mit
  Antrieb ein Grund. Es gibt keine Koordinaten aus.
- **Anfahrverhalten des Antriebs** (`--zustand` mit Antrieb, also mit
  `--antrieb` oder wenn `base_hardware` im Netz ist): Die letzte Zeile
  „Anfahrverhalten bestaetigt: Beschleunigen N ms, Bremsen M ms, …“ von
  `base_hardware` in der Ausgabe des Starts (seit der Zeile „PID … (ros2
  launch).“, gelesen wie beim Glätter) muss N = 100 und M höchstens 100
  nennen (seit K-6j; vorher höchstens 400); dann steht in der Ausgabe
  „Anfahrverhalten des Antriebs: Beschleunigen 100 ms, Bremsen 100 ms – wie
  für Raumfahrten vorgesehen“. Mit 400 ms nennt der Grund „Bremszeit des
  Antriebs 400 ms statt höchstens 100 ms“ (Arbeitskopie vor K-6j: Startdatei
  und Profil liest der Start aus der Arbeitskopie, nicht aus dem Release).
  Sonst NICHT BEREIT, etwa „Anfahrzeit des Antriebs 2000 ms statt 100 ms –
  der Antrieb folgt Nav2 dann nur zu 11–22 % (AT-1b); Start mit einem SIGINT
  beenden und mit start_raumfahrt.sh neu starten“. Ebenso ohne diese Zeile
  („Anfahrverhalten des Antriebs nicht bestätigt …“; `base_hardware` startet
  24 s nach dem Start), wenn zuletzt „Anfahrparameter Motor …, Reg …
  nicht bestaetigt“ kam, oder wenn die Ausgabe nicht lesbar ist. Ein
  Fehlschlag, nach dem beim Neuaufbau der Verbindung doch bestätigt wurde,
  steht nur in der Zeile. Ohne Antrieb nur die Zeile „ohne Antrieb nicht
  geprüft“, nie ein Grund.
- **Wiederfinden nicht bestätigt:** Dann steht dieser Grund in NICHT BEREIT
  an erster Stelle, mit der Ursache aus der Ausgabe des Starts (seit der
  Zeile „PID … (ros2 launch).“, gelesen wie beim Glätter; laufen zwei
  Starts, der neueste). `global_scan_localizer` versucht es je Auftrag
  höchstens 5-mal (`maximum_attempts_per_reset`), mindestens 2 s
  auseinander, und gibt dann auf, bis neu gestartet wird. Den Neustart rät
  `--zustand` erst danach, etwa „Wiederfinden: Stelle nicht eindeutig
  (zuletzt Bestenabstand 1,13 < 1,15, 5 Ablehnungen), Abgleich nach 5 von 5
  Versuchen aufgegeben – Start mit einem SIGINT beenden, Amadeus an eine
  Stelle schieben, an der er sich schon wiedergefunden hat (etwa die Mitte
  des Raums), neu starten“; vorher „…, Abgleich läuft noch (2 von 5
  Versuchen) – kurz warten und noch einmal prüfen“. Ein neuer Auftrag des
  Wächters („Kartenfeste Vollscan-Initialisierung gestartet“) zählt von
  vorn. Weitere Arten: „Laserbild passt nicht genug zur Karte“ (Gesamtscore
  oder Wandtrefferquote zu klein), „Treffer widersprechen sich“ (der neue
  Treffer wartet dann wie ein erster auf einen zweiten), „Vollscan-Abgleich
  fehlgeschlagen“ (etwa zu wenige Laserpunkte). Scheitert der Abgleich an
  einem TF-Fehler (Lage des Lasers zu base_link fehlt) oder an der Karte,
  hilft Schieben nicht: `--zustand` nennt, was zu prüfen ist (TF des Lasers
  bzw. Karte), und rät erst nach dem letzten Versuch zum Neustart. Ohne
  eindeutigen Treffer bekommt AMCL keine Startlage, es gibt kein map →
  base_link, und Nav2 Humble bleibt beim Einschalten von `planner_server`
  stehen (die globale Kostenkarte wartet ohne Frist; `behavior_server`,
  `bt_navigator`, `velocity_smoother` bleiben inaktiv). Das ist gewollt
  (fail closed). `--zustand` nennt Nav2 dann als Folge: „Nav2 wartet auf das
  Wiederfinden (planner_server schaltet erst mit map → base_link ein): …“,
  aber nur, wenn `planner_server` nicht antwortet oder die Zeile „Timed out
  waiting for transform from base_link to map“ in der Ausgabe steht (dann
  mit ihr als Beleg). Antwortet er „inactive“ ohne diese Zeile, heißt es
  „Nav2 nicht vollständig aktiv“. Es bleibt immer ein Grund. So am
  09.12.2026 (K-6b2): Bestenabstand 1,120 bis 1,128, Grenze 1,150.
- **Kein `ros2 param set` an einer laufenden Raumfahrt**, auch nicht „nur zum
  Ausprobieren“. Nav2 Humble (1.1.20) lehnt einen negativen Wert in
  `max_accel` oder einen positiven in `max_decel` des Glätters zwar ab
  (Warnung „Negative values set of acceleration! …“ bzw. „Positive values set
  of deceleration! …“), übernimmt ihn aber intern; `ros2 param get` und
  `--zustand` sehen weiter den alten Wert. Mit falschem Vorzeichen gibt der
  Glätter auch bei einem Nullbefehl Fahrt aus. Nach jedem Versuch, auch einem
  abgelehnten, den Start mit genau einem SIGINT beenden und neu starten.
  `--zustand` sucht diese Warnungen (und die übrigen Ablehnungen des Glätters)
  in der Ausgabe des laufenden Starts (`ros2 launch … raumfahrt.launch.py`,
  gelesen über `/proc/<pid>/fd/1`: die Datei von `--log`, sonst die
  Umleitung von nohup ab der Zeile „PID … (ros2 launch).“). Gefunden: NICHT
  BEREIT („Nav2 hat einen abgelehnten Grenzwert des Glätters intern
  übernommen (…) – Start mit einem SIGINT beenden und neu starten“). Läuft
  kein solcher Start oder geht seine Ausgabe nicht in eine Datei, ist das mit
  Antrieb ein Grund („nicht prüfbar“), ohne Antrieb ein Hinweis. Darum immer
  mit `--log` starten, wie oben.
- **Regel 50 cm** (Entscheidung des Projektinhabers vom 10.12.2026, vorher
  60 cm): Fahrziele brauchen ringsum 0,50 m Freiraum; ein Halt des
  Kollisionsmonitors sperrt auch das Drehen (überstrichener Ring bis
  0,50 m, Nav2 hält bis 0,15 m neben dem Ziel). App und `raumauftrag.py`
  lehnen engere Fahrziele ab.
- **Startplatz 20 cm** (Entscheidung des Projektinhabers vom 14.12.2026,
  KONZEPT 10.21): Am Startplatz genügen 0,20 m auf der Karte; Laserpunkte
  im Drehbereich (bis 0,50 m) sind nur ein Hinweis. Unter 0,50 m kann der
  Kollisionsmonitor das Drehen auf der Stelle sperren, unter 0,39 m bzw.
  0,26 m können vordere bzw. hintere Ecken beim Drehen anstoßen.
- **HWT-Verlauf** (`--zustand`, seit 14.12.2026): Zustand der HWT-Prüfung,
  Zahl der HOLDs, erster und letzter Fehler mit Verstößen, Zustand des
  Kreiseltreibers und Merkmale der Räder. Ein HOLD seit dem Start ist nur
  ein Hinweis; in der Raumfahrt gibt das Fahrtor danach nach 1 s Stillstand
  ohne Fahrt wieder frei (KONZEPT 10.22, Grund solange
  `awaiting_idle_at_rest`).
- **Umfahren (Schritt a, seit 10.12.2026; KONZEPT 10.11):** Der Planer
  sieht den Laser (auch die globale Kostenkarte, 2 Hz) und plant um neue
  Hindernisse auf Laserhöhe herum. Der Baum `navigate_to_pose_raumfahrt.xml`
  leert zu Beginn jeder Fahrt die Laserebene der Planung, wartet bei
  **versperrtem** Weg 3 s im Stand und plant neu (höchstens fünf Versuche)
  und beendet eine gescheiterte Fahrt bei freiem Weg sofort (kein
  wiederholtes Anschieben gegen Unsichtbares). Die App zeigt währenddessen
  „Weg versperrt (N. Mal): Amadeus wartet kurz und plant neu.“ und am Ende
  „Weg versperrt: Amadeus kam nach N-mal Warten und Neuplanen nicht zum
  Raumziel …“; sonst wie bisher „Nav2-Raumfahrt fehlgeschlagen (Action-Status
  6).“ Während „Weg versperrt“ kann Amadeus **von selbst wieder anfahren**,
  sobald der Weg frei ist. `--zustand` zeigt „Umfahren: Planer sieht den
  Laser, Baum mit Neuplanen und Warten (navigate_to_pose_raumfahrt.xml) – wie
  vorgesehen“; `--vor-start` vergleicht `nav2_raumfahrt.yaml` und den Baum
  mit dem Arbeitsstand („Raumfahrt-Profil“, „Raumfahrt-Baum“; anders gebaut
  ist NICHT FREI). Grenze: Gerät ein Hindernis in den Haltebereich vorn
  (StopVorne), hält der Kollisionsmonitor jede Bewegung an, auch das
  Drehen; Amadeus bleibt ohne Berührung stehen (Freikommen: Schritt b).
- **Drehgrenze des Reglers (seit K-6i, 11.12.2026):** `nav2_raumfahrt.yaml`
  setzt `FollowPath.max_angular_accel: 20.0` (Realprofil 2,0). Mit 2,0
  begrenzte RPP beim Drehen auf der Stelle seinen Befehl auf die gemessene
  Drehrate ± 0,1 rad/s; der Antrieb folgt feinen Schritten langsam, beim
  Richtungswechsel lief der Befehl der alten Drehung hinterher, und Amadeus
  drehte ganze Runden (Archiv K-6i). `--zustand` liest den Wert am
  `controller_server` (`REGLER_DREHGRENZE`) und zeigt „Drehgrenze des
  Reglers: 20,0 rad/s² (bremst sich nicht an der gemessenen Drehrate aus,
  K-6i) – wie vorgesehen“; ein anderer Wert oder keine Antwort ist NICHT
  BEREIT (ein Release vor K-6j). Die Auswertung 3 erkennt die Bremse an
  ± 0,1 rad/s neben `/odom`; mit 20,0 zeigt „… gegen /odom begrenzt“ 0 %.
- **Ohne Antrieb** sperrt das Fahrtor jede Ausgabe
  (`readonly_preflight_no_motion`); Nav2 rechnet, bricht aber nach etwa 10 s
  ab (seit Umfahren a; vorher 30 s), weil sich Amadeus nicht bewegt. Das ist
  erwartet.
- **NOT-AUS** (App oder `/safety/estop_request`) beendet eine laufende
  Raumfahrt („NOT-AUS: Raumfahrt beendet.“); Lösen setzt nichts fort.
  Solange er gedrückt oder unbekannt ist, nimmt `mission_manager` keinen
  Auftrag an.
- **Beobachten** (`raumauftrag.py`, nach `--raum` oder mit `--beobachten S`;
  `--ohne-antrieb` gibt es nur mit `--raum`): je Sekunde die Fahrbefehle
  der Kette, die Empfänger von `/cmd_vel` und die Odometrie (`/odom`: Weg
  und Drehung seit Beginn, Tempo jetzt; nur Beträge, nie eine Lage). Wird
  der NOT-AUS während der Beobachtung aktiv, meldet eine Zeile den
  Nachlauf: „NOT-AUS: Amadeus steht laut Odometrie nach … s; Nachlauf … m,
  …°“ (steht = höchstens 0,01 m/s und 1 °/s für 0,5 s), sonst nach 5 s
  „… NOCH NICHT …“; dazu das Tempo beim NOT-AUS und der Weg bis dahin. Die
  Beobachtung wartet darauf, auch wenn die Mission vorher endet. Am Ende
  sagt eine Zeile, ob sich Amadeus ohne Mission bewegt hat: „Vor der
  Mission: Befehle ≠0 auf /cmd_vel N, Weg … m“ (bis eine laufende Mission
  zu sehen war) oder „Ohne Mission (ganze Beobachtung): …“.
- **Enge Türen:** `--einparken` (KONZEPT 10.32) und `--annaeherung` (nur
  damit, KONZEPT 10.40); beide Vorgabe aus, Texte und Prüfungen wie bei den
  Schaltern oben.
- **Selbst heilen, selbst weiterfahren, Standort selbst suchen** (seit
  22.12.2026, KONZEPT 10.42; drei Schalter, Vorgabe aus, mit und ohne
  `--antrieb`; Prüfwerkzeug und Startskript nehmen dieselben Optionen):
  - `--sensorheilung`: Setzen Kreisel oder Radsensoren aus, hält das Fahrtor
    wie bisher sofort an. Sind sie 1 s gesund (ab dem dritten Halt in 60 s:
    5 s), geht die laufende Raumfahrt weiter; keine Sperre bis zum Neustart.
    Schwiegen die Motoren länger als 3 s (Not-Halt am Gerät), auch schon
    beim Start, fährt nur ein neuer Auftrag. Ohne die Option gilt weiter:
    Beim dritten Halt der Radsensoren hilft nur ein Neustart.
    `--zustand` zeigt „Selbstheilung der Sensoren: seit dem Start N-mal von
    selbst erholt; …“ und „letzter Halt …“.
  - `--weiterfahren` (nur mit `--sensorheilung`, `--bewegung-scharf` und
    Wiederfinden ab `pruefen`): Gibt Nav2 auf, bleibt der Raumauftrag
    bestehen, außer jemand bewegt Amadeus von Hand. Er
    wartet im Stand (Phase `wartet`, das Tor lässt dann nichts durch), löscht
    alte Marken im Umkreis von 0,6 m aus der lokalen Kostenkarte und schickt
    dasselbe Ziel wieder los, höchstens 3 min ohne Fortschritt. **Bleibt er
    in einer laufenden Fahrt stehen, kann er jederzeit wieder losfahren.**
    NOT-AUS und „Fahrt abbrechen“ beenden sie. `--zustand` zeigt
    „Weiterfahren: …“. Der mission_manager liest dafür `/cmd_vel` nur mit;
    die Werkzeuge kennen ihn dort als Mitlesenden.
  - `--wiederfinden selbst --heck-bestaetigt`: Kennt Amadeus seinen Standort
    nicht, dreht er sich um 90° oder fährt 0,15 bis 0,30 m gerade vor und
    sucht neu, **auch gleich nach dem Start und ohne Auftrag** (höchstens
    dreimal von jeder Art, nie rückwärts; neue Bewegungen gibt es erst, wenn
    der Standort danach 30 s am Stück bestätigt war); danach sucht er im
    Stand alle 30 s weiter. Der Laser sieht nur eine Ebene etwa 75 cm über dem
    Boden: nichts Niedriges und niemand dicht um ihn, Ladekabel abgezogen.
    **Nach NOT-AUS, „Fahrt abbrechen“ oder Not-Halt am Gerät bewegt er sich
    erst wieder mit einem neuen Raumauftrag;** bis dahin sucht er nur im
    Stand (`--zustand`: „Hinweis: Nach … sucht Amadeus seinen Standort nur
    im Stand“). Mit dieser Stufe läuft der Glätter schon vor dem ersten
    Standort (sonst käme keine dieser Bewegungen an).
- **Nach einem Halt des Kreisel-Wächters (HOLD)** hilft ohne
  `--sensorheilung` oft nur ein Neustart.
- **Simulation:** `tools/simulation/README_RAUMFAHRT.md` (echter Kern unter
  Jazzy, synthetische Wohnung).

## Lokalisierung prüfen

Fuer die LiDAR-/AMCL-Lokalisierung immer den Starthelfer verwenden. Er prueft
vor jedem Start, ob die PGM-Schwellwerte unbekannte Kartenzellen erhalten:

```bash
bash tools/kartierung/start_lidar_lokalisierung.sh \
  /absoluter/pfad/zur/map.yaml oak:=false
```

Der Aufruf ist ohne `active_drive:=true` motorlos. Ein scharfer Start verlangt
weiterhin die separate persoenliche Fahrfreigabe und
`AMADEUS_FAHRFREIGABE=JA`. Die Pruefung kann auch einzeln laufen:

```bash
python3 tools/kartierung/karte_fuer_nav2_pruefen.py /absoluter/pfad/map.yaml
```

Seit dem Vollscan-Fix vom 16.08.2026 ist keine Suchfahrt fuer den Normalstart
erforderlich: `global_scan_localizer` vergleicht den stationaeren kompletten
LiDAR-Scan mit allen freien Kartenpositionen und Blickrichtungen. Nur wenn

- Gesamtscore mindestens 0,85,
- mindestens 85 % der Endpunkte hoechstens 15 cm von einer Kartenwand liegen,
- der beste Treffer mindestens Faktor 1,15 vor der zweitbesten raeumlich oder
  winklig getrennten Hypothese liegt und
- AMCL genau diesen Treffer fuer die aktuelle Karte und einmalige
  Initialisierungs-ID
  uebernimmt,

wird `/localization/ready=true`. AMCL-Kovarianz allein ist kein
Wahrheitsnachweis. Der Matcher publiziert keine Fahrbefehle; bei einem
mehrdeutigen Scan bleibt das Fahrtor geschlossen.

Zwei rein lesende Diagnosewerkzeuge erzeugen Bilder ausschliesslich unter
`~/.local/share/amadeus/diagnostics/`:

```bash
python3 tools/kartierung/globale_scan_pose.py
python3 tools/kartierung/scan_karten_abgleich.py
```

Das erste zeigt die getrennten globalen Hypothesen, das zweite legt den Scan
ueber die aktuell von AMCL gemeldete Pose. Beide besitzen weder einen
`/initialpose`- noch einen `cmd_vel`-Publisher.

Der alte begrenzte Suchhelfer bleibt nur fuer beaufsichtigte Diagnose und
Vergleichsmessungen erhalten. Er fuehrt nach scharfem Start und persoenlicher
Freigabe eine volle Drehung, hoechstens 0,25 m Vorwaertsfahrt und danach im
garantierten Stillstand bis zu 20 AMCL-No-motion-Updates aus:

```bash
AMADEUS_FAHRFREIGABE=JA python3 \
  tools/kartierung/amcl_lokalisierungsdrehung.py \
  --degrees 360 --forward-meters 0.25
```

Die stationaeren Updates senden keine Fahrbefehle. Sie veranlassen AMCL nur,
weitere aktuelle LiDAR-Scans auszuwerten, bis die unveraenderte
Lokalisierungsgrenze erreicht ist. Der separate Fahrtor-Vertrag begrenzt die
Suche weiterhin auf 0,04 m/s, 0,15 rad/s, 0,35 m Odometrieweg und 110 s.

Sie lehnt insbesondere eine von ROS `map_saver` erzeugte Karte ab, wenn deren
Grauwert 205 durch einen zu hohen `free_thresh` beim Laden zu freiem Raum
wuerde. Reine binaere Testkarten ohne unbekannte Region sind weiterhin
zulaessig. Fuer die alte RTAB-Map-Lokalisierung gilt separat:

```bash
./start_lokalisierung.sh /pfad/zum/lok.log     # delete_db:=false, localization:=true
python3 lokalisierung_test2.py                 # dreht 360° und zählt Lokalisierungen
./stop_slam.sh
```

## Auswertung

```bash
python3 karte_ansehen.py ~/.local/share/amadeus/maps/amadeus/<version>/
python3 merkmale_messen.py                     # Bildmerkmale + Tiefenabdeckung
```

---

## Vier Fallen, die hier real zugeschlagen haben

**1. Das visuelle Wörterbuch geht beim Beenden verloren.** Dann ist die Karte
geometrisch intakt, aber Lokalisierung unmöglich. Ursache ist *nicht* nur
`kill -9`: Ein `kill -INT -<PGID>` an die Prozessgruppe trifft rtabmap doppelt
(direkt vom Kernel und weitergereicht von launch) und bricht das Speichern
genauso ab — der Prozess stirbt mit `exit code -2`. Deshalb schickt
`stop_slam.sh` SIGINT **nur an den Launch-Prozess** und wartet, bis rtabmap von
selbst verschwunden ist. Zusätzlich setzt `start_slam.sh`
`sigterm_timeout:=120 sigkill_timeout:=180`, weil launch sonst nach 5 s
nachtritt. Kontrolle:

```bash
sqlite3 ~/.local/share/amadeus/rtabmap.db "SELECT COUNT(*) FROM Word;"   # muss > 0 sein
```

**2. Der collision_monitor kennt keine Fluchtbewegung.** Seine StopZone-Aktion
nullt *jede* Twist, auch reine Drehungen. Ein Roboter, der einmal in der
StopZone steht, kommt aus eigener Kraft nicht mehr heraus. `kartierfahrt.py`
hält deshalb selbst schon bei 0,35 m an (StopZone beginnt bei 0,26 m vor dem
Sensor), hat für jede Bewegung eine Frist und fährt zur Not rückwärts frei —
höchstens so weit, wie es gerade vorwärts kam, weil dort eben noch freier Raum
war. Rückwärts geht nur direkt auf `/cmd_vel`, weil der Monitor im
Stoppzustand auch das sperren würde.

**3. „map→odom ist nicht die Identität" beweist keine Lokalisierung.**
RTAB-Map lädt beim Start die zuletzt gespeicherte Pose aus der Datenbank und
setzt map→odom danach — ganz ohne Wiedererkennung. Belastbar ist allein
`/localization_pose`: darauf wird nur nach bestätigter Lokalisierung
publiziert. Und der Roboter muss sich bewegen, sonst verarbeitet RTAB-Map wegen
`RGBD/AngularUpdate` überhaupt keine Bilder.

**4. Ein YAML-Schwellwert kann die Karte beim Laden zerstoeren.** Die
LiDAR-Karte vom 14.08. enthielt in der PGM-Datei 29.320 unbekannte Zellen mit
Grauwert 205. Mit `free_thresh: 0.25` interpretierte Nav2 alle davon als frei:
aus 18,49 m² bekannter Freiflaeche wurden 44,88 m² und AMCL suchte auch
ausserhalb des realen Raums. Fuer genau diese Datei erhaelt
`free_thresh: 0.196` die 26,39 m² unbekannte Region. Schwellenwerte nie blind
uebernehmen; vor AMCL immer `karte_fuer_nav2_pruefen.py` ausfuehren.

## Was das Log nicht verrät

Erfolgreiche Wiedererkennungen stehen dort nicht in derselben Form wie die
Ablehnungen — `grep "Loop closure"` findet fast nur `... rejected!`. Die
Wahrheit steht in der Datenbank:

```bash
rtabmap-info ~/.local/share/amadeus/rtabmap.db | sed -n '/^Info:/,$p'
```


### Messung der Raumfahrt: warum Amadeus neu plant und sich dreht (K-6f, 11.12.2026)

`raumfahrt_messung.py` misst, statt zu raten (Anlass: K-6e, Amadeus drehte
sich mit dem Laser in der Planung etwa 80 % der Zeit auf der Stelle; die
Simulation zeigte das nicht).

```bash
# während der Raumfahrt (nach BEREIT): endet selbst, wenn der Start endet
python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe DIR/aufz \
    --hoechstens 3000 --solange-pid PID_DES_STARTS
# nach dem Ende der Aufzeichnung: nur Zahlen
python3 tools/kartierung/raumfahrt_messung.py auswerten DIR/aufz --json DIR/messung.json
```

- **Aufzeichnen** ist ein eigener rclpy-Knoten `raumfahrt_messung_aufzeichnung`
  mit rosbag2_py als Schreiber (SQLite, Profil „resilient“). Er abonniert nur
  `/tf`, `/tf_static`, `/map`, `/global_costmap/costmap`, `/plan`,
  `/behavior_tree_log`, `/scan_normiert`, `/odom`, `/amcl_pose`,
  `/lookahead_point`, `/rosout`, sendet nichts (kein `/rosout`, keine
  Parameterdienste) und endet selbst (Höchstdauer, Ende des Starts, SIGINT).
  **Kein `ros2 bag record`:** Dessen Knoten wäre für `raumfahrt_pruefen.py`
  unbekannt, und mit den Action-Themen (`…/_action/status`) ein fremder
  Kunde von `/navigate_to_pose` – mit Antrieb beides NICHT BEREIT (in der
  Simulation am 11.12.2026 so gesehen). Darum auch keine `/cmd_vel*`.
  `raumfahrt_pruefen.py` führt `raumfahrt_messung_` bei den mitlesenden
  Werkzeugen (`BEOBACHTER`); als Sender oder Kunde einer Aktion zählt er
  weiter als fremd. Die Aufzeichnung enthält Karte, Scans und Lage: **nur
  lokal**, nie ins Repository.
  Seit K-6v holt er die Nachrichten alle 20 ms ohne Executor ab, läuft mit
  Priorität „nice 10“ und legt sie mit der **Zeit des Senders** ab (vorher
  Zeit des Empfangs). Mit den Raten aus K-6v braucht er hier 4 statt 19 %
  eines Kerns (Cloud-Rechner; am Jetson noch zu messen), und sein eigener
  Rückstand erscheint nicht mehr als Lücke der Befehlskette. Was vor seinem
  Beginn gesendet wurde (`/map`, `/tf_static`), zählt ab Empfang.
- **Lücken und Selbsthilfe (Stand „raumfahrt_messung 11“, 21.12.2026).**
  Im Kopf steht je Glied der Befehlskette, wie oft über 0,2 s nichts kam und
  ob dabei die Aufzeichnung hing (`/odom` kam ebenfalls verspätet an) oder
  der Sender stockte; das gilt auch für alte Aufzeichnungen. Darunter steht
  der **Nachlauf nach einem Halt des Fahrtors**: wie lange `/cmd_vel` noch
  fährt, nachdem das Tor auf null ging (Median, 90 %, größter Wert, Zahl über
  0,6 s). In der Simulation 0,3 s, auf dem überlasteten Rechner dreimal bis zu
  1,1 s. Dazu, gezählt
  aus den Logzeilen (KONZEPT 10.42): warum eine Raumfahrt wartete, wie oft
  sie von selbst wieder losfuhr, Sensorhalte und ihre Lösung, Umsehen
  (gedreht, vorgefahren). Eine Fahrt von Nav2, die denselben Auftrag
  fortsetzt, trägt „Fortsetzung desselben Auftrags (Versuch n)“. Berichtigt:
  Ein Abschnitt kürzer als 4 s brach die Auswertung ab (K-6v, Lauf 3).
- **Auswerten** liest die fertige Aufzeichnung zweimal (erst TF, Odometrie,
  Baumlog, Wege; dann Scans und Kostenkarten nur, wo nötig). Je Fahrt
  (aus dem Baumlog, Wurzel „Raumfahrt“; das Ende der letzten Fahrt schreibt
  bt_navigator erst bei der nächsten, dann gilt die letzte Spur + 1 s):
  Weg und Drehung aus der Odometrie, Neuplanungen und ihre Ursache, wohin
  der Regler zielt (`lookahead_point`), Sprünge von map->odom, Passung des
  Lasers zur Karte (stehen/drehen/fahren) und Warnungen ohne Zahlen.
  - **Ursache eines ungültigen Wegs** wie Nav2 Humble (`isPathValid`): ab
    der nächsten Wegstelle die erste Zelle mit 253/254 (im Bild 99/100) im
    Kostenkartenbild vor (sonst nach) dem Ereignis, höchstens 1,5 s
    entfernt (die globale Kostenkarte erscheint nur mit 1 Hz). Die
    nächste tödliche Zelle bestimmt die Klasse: „Amadeus steht in der
    Polsterung“, „Wand der gespeicherten Karte“, „Laser an bekannter Wand“
    (bis 6 cm von der Karte), „neu, am Roboter“ (bis 0,45 m), „neu, nah“
    (bis 1 m) bzw. „neu, fern“, jeweils „dauerhaft“ oder „flüchtig“ (in den
    2 s davor mindestens die Hälfte der Scans mit einem Punkt bis 5 cm);
    „im Bild frei“ heißt: zwischen zwei Bildern gesperrt.
  - **Zeitversatz gegen die Karte** mit der ganzen Kette wie die
    Kostenkarte (map->odom von AMCL): nur Scans bei deutlichem Drehen (ab
    0,1 rad/s), Versatz −0,30 bis +0,30 s; „deutlich“ ab 3 mm und 15 %
    besserer Passung. AMCL gleicht einen Versatz teilweise aus.
  - **Laser gegen Odometrie** (ohne AMCL): je Drehscan die Gierkorrektur
    um base_link, die ihn auf den letzten Scan im Stand legt (KD-Baum,
    scipy), dann `phi = a·w + b·dtheta` (kleinste Quadrate, ohne festen
    Anteil): `a` ist der Zeitversatz, `−b` der Anteil, um den die
    Odometrie beim Drehen zu viel zählt. Getrennt, weil ein Skalenfehler
    gegen einen alten Stand-Scan sonst wie ein Zeitversatz aussieht
    (Gegenprüfung 11.12.2026). „Deutlich“ ab 0,03 s bzw. 1 % und dem
    Dreifachen des Standardfehlers. Gebaute Aufzeichnung: Versatz 0,10 s →
    0,11 s; Skala 2 % → 1,9 % ohne Versatz. Simulation mit
    `laser_zeitversatz_s` 0,15 s (Manifest, nur Analyse): −0,15/−0,16 s;
    ohne Versatz −0,01 s.
  - Nach „kein Weg“ oder einer abgebrochenen Planung ist der Weg in Nav2
    Humble leer; ein Scheitern von IsPathValid daran zählt als „Weg leer
    (vorher kein Weg gefunden)“, ohne Kostenkartenbild. Sprünge der
    Lokalisierung zählen ab ihrem Zeitstempel (ab dann nutzt tf2 sie; AMCL
    stempelt 1 s in die Zukunft). Der Zielpunkt des Reglers wie RPP:
    erster Wegpunkt mindestens 0,4 m entfernt, auf 0,4 m gelegt.
  - **Sprünge von map->odom** heißen seit Auswertung 5 so (vorher
    „Sprünge der Lokalisierung“): Sie wachsen mit dem Abstand vom Ursprung
    der Odometrie, auch bei reiner Gierkorrektur (K-6k). Daneben steht jede
    Änderung umgerechnet auf die Lage von Amadeus (dieselbe
    odom->base_link beim Empfang mit der alten und der neuen map->odom);
    „Lage von Amadeus sprang in den 2 s davor“ zählt diese umgerechneten
    Sprünge.
- **Auswertung 2 (11.12.2026, nach K-6f: ein Weg, keine Neuplanung, trotzdem
  1253° Drehen):** je Fahrt zusätzlich die Form des ersten Wegs (Länge,
  Luftlinie, Knicke auf 0,2 m, Umkehr; Abstand zur nächsten tödlichen Zelle
  im Kostenkartenbild bis 2 s nach dem Weg), die Bahn aus der Lage alle
  0,1 s (Abstand zum gültigen Weg, zum Ziel, Eintritte unter 0,4 und
  0,15 m, Ende: Abstand und Blick zur Zielrichtung), Drehen auf der Stelle
  nach Abstand zum Ziel, Blick gegen die Wegrichtung, Drehphasen (ab 0,5 s)
  mit Zielpunkt 1 s vorher und zu Beginn, Abstand und Richtung des Wegs,
  ob Amadeus zum Zielpunkt hin dreht, Drehrate von `/odom` gegen die Lage
  (Vorzeichen, Verhältnis, Verzug; RPP begrenzt seine Beschleunigung mit
  `/odom`) und den Takt des Reglers (Abstand der `lookahead_point` beim
  Empfang). Alles relativ zu Amadeus oder zum Weg, keine Koordinaten.
  Seit Auswertung 5 rechnen Bahn und Ziel nur mit den eigenen Wegen der
  Fahrt (K-6k: ohne eigenen Weg nahmen sie den der vorigen Fahrt): Ohne
  eigenen Weg steht „Bahn und Ziel: kein eigener Weg in dieser Fahrt“, und
  die Sekunden vor dem ersten eigenen Weg zählen nicht (steht dabei).
- **Auswertung 3 – Befehlskette (11.12.2026, nach K-6h: der Servo wechselt
  die Richtung auch im Lauf; was Nav2 befahl, war nie gemessen):** Der
  Aufzeichner liest dafür zusätzlich `/cmd_vel_nav_raw` (Regler),
  `/cmd_vel_nav` (Fahrtor), `/cmd_vel_smoothed` (Glätter), `/cmd_vel`
  (Kollisionsmonitor) und `/base_hardware/state_json` mit, alle „best
  effort“ (16 Themen). Als Empfänger von `/cmd_vel*` zählt er nicht:
  `raumfahrt_pruefen.py` und `raumauftrag.py` führen ihn als mitlesend
  (`BEOBACHTER`); die Sekundenzeile der Beobachtung heißt dann
  „Empfänger /cmd_vel: 1 (base_hardware); mitlesend:
  raumfahrt_messung_aufzeichnung“.
  Je Fahrt, alle 0,05 s, Drehrate + links:
  - Regler gegen Zielpunkt: Anteil zum Zielpunkt hin, davon weg, ohne
    Drehbefehl, mit voller Drehrate 0,2 rad/s, und wie oft ihn seine
    Beschleunigungsgrenze bremst. RPP (Humble) dreht auf der Stelle
    (Vorwärtsbefehl 0) mit ±0,2 rad/s und begrenzt das auf die Drehrate der
    letzten empfangenen `/odom` ± 0,1 rad/s (`max_angular_accel` 2,0 ×
    0,05 s). Verglichen wird darum jeder Befehl mit den `/odom`-Nachrichten,
    die bis zu seinem Empfang ankamen (nach Empfangszeit, nicht
    interpoliert); „gebremst“ auch, wenn der Befehl über 0,2 liegt (Amadeus
    dreht schneller als 0,3 rad/s gegen den Zielpunkt). Liegt der Zielpunkt
    näher als 0,15 m, dreht RPP auf die Zielrichtung; das zählt nicht als
    „weg“. Die 0,15 m sind `goal_dist_tol`, das RPP in jedem Takt aus dem
    Goal-Checker übernimmt (`general_goal_checker.xy_goal_tolerance`);
    ändert sich die Toleranz, muss `RPP_ZIEL_NAH_M` mit.
  - Glieder Regler → Fahrtor → Glätter → Kollisionsmonitor → Basis
    (`cmd_w_radps`) → Sollwert der Räder (`motor_rpm_*`) → Ist der Räder
    (Encoder, mittig über 0,2 s, Sprünge über 2 × 700 U/min verworfen) →
    Lage: Vorzeichen gleich/null/gegen und Verzug. Der Verzug ist die erste
    Spitze der Korrelation bis 4 s (nur Proben, in denen eines der Glieder
    dreht) mit Korrelation r und dem Bereich, in dem r höchstens 0,01
    darunter liegt; reicht der Bereich bis 4 s, steht „≥ … (bis zur
    Suchgrenze)“, unter r 0,3 „unklar“. Über eine ganze Fahrt ist das
    Maximum oft flach; genauer sind die Zeiten der Wechsel.
  - Je Rad Soll gegen Ist, dazu je Richtungswechsel des Sollwerts (ab
    3 U/min, die alte Richtung höchstens 2 s vorher) die Zeit, bis das Ist
    mit mindestens dem halben Sollwert in der neuen Richtung läuft
    (Kriterium wie K-6h, aber ab dem Vorzeichenwechsel des Sollwerts, nicht
    ab Beginn der Rampe); „nie (5 s)“, „zu kurz“ (Sollwert unter 1 s in der
    neuen Richtung) und „lief schon in der neuen Richtung“ getrennt.
  - Je Wechsel der Drehrichtung im Regler beim Drehen auf der Stelle
    (Vorwärtsbefehl 0, die alte Richtung höchstens 2 s vorher, die neue hält
    zwei Befehle) die Zeit bis `/cmd_vel`, Soll, Ist und Lage. Kurven mit
    Vorwärtsfahrt zählen nicht (dort kehrt kein Rad um).
  - Beim Drehen auf der Stelle vom Zielpunkt weg (Zielpunkt über 20°
    seitlich): welches Glied zuerst nicht zum Zielpunkt dreht; vor Soll und
    Ist der Räder stehen „Basis: Watchdog (Stopp)“ und „Basis:
    Radsensoren/HOLD (Stopp gesendet)“. Die Zeile steht immer da, ohne
    falsches Drehen mit „keines (0,0 s)“.
  - Drehphasen mit den Medianen aller Glieder (ohne Phase ab 0,5 s:
    „keine“).

  Die Radgeometrie (0,0624 m, 0,3845 m, Getriebe 10, rechts gespiegelt) ist
  aus `base_hardware_params.yaml` übernommen; die Encoder sind dort wie die
  Register gespiegelt (`EncoderOdometry`, `invert_right`), Soll und Ist
  haben also dasselbe Vorzeichen. Tests: `BefehlsketteTest` (Räder in alter
  Richtung, Regler gebremst auch über 0,2 rad/s, Bremsen nach Empfangszeit,
  Monitor hält, Watchdog und HOLD, Wechsel mit Verzug je Glied und je Rad,
  Kurvenwechsel, Verzug bis 4 s und am Rand, Zielrichtung am Ende und
  0,2 m), die gebaute Aufzeichnung enthält die Kette und den Zustand der
  Basis. In der Simulation veröffentlicht die Anlage dafür einen Zustand wie
  `base_hardware`.
- **Auswertung 4 – Stand an Hindernissen, Passung über die Zeit, „kein
  Weg“ (11.12.2026, nach K-6j):** Fragen der Fahrt K-6j, in der Amadeus an
  der Küchentür stehen blieb und danach von Hand versetzt wurde. Alles aus
  den schon aufgezeichneten Themen; eine alte Aufzeichnung lässt sich damit
  neu auswerten (ohne Start, ohne Fahrt). Ein Fehler in einem Teil der
  Auswertung 4 kostet nicht den Bericht: Der Teil fehlt dann, am Ende steht
  „FEHLER in der Auswertung 4 …“ mit dem Grund.
  - **Laserpunkte zur gepolsterten Kontur** (je Fahrt): Abstand der
    nächsten Laserpunkte zur Kontur der lokalen Kostenkarte (0,46 × 0,50 m
    mit Polster, `KONTUR_RECHTECK`), links und rechts getrennt, mit dem Ort
    (Seite, Vorderecke, vorn, Heckecke, hinten) und wie weit vor oder
    hinter der Achse; dazu Punkte in der Kontur, im Saum bis 5 cm (eine
    Zelle der lokalen Kostenkarte) und im Haltebereich StopVorne (hält ab
    4). „Am Ende“ ist der letzte Scan der Fahrt, die Zählwerte das Höchste
    der letzten Sekunde. Der Saum gilt für die Lage im Stand; der Regler
    prüft auch die bis zu 1 s vorausgerechnete Lage, „im Saum 0“ schließt
    „collision ahead“ also nicht aus. „Engster Durchgang“ ist der Scan mit
    der kleinsten Summe der seitlichen Abstände neben dem Aufbau (nur wenn
    beide unter 30 cm liegen). Die lichte Breite gilt quer zu Amadeus:
    Steht er schräg, erscheint die Tür schmaler, etwa um Breite × (1 −
    Kosinus) plus Wanddicke × Sinus der Schräglage (links zählt die vordere,
    rechts die hintere Kante der Laibung); aus der Breite allein lässt sich
    die Schräglage darum nicht zurückrechnen. Gerechnet wird nur aus dem
    Scan (bis 2,5 m) und der festen Lage des Lasers am Roboter, ohne Karte
    und ohne Lokalisierung; die lokale Kostenkarte selbst ist nicht
    aufgezeichnet.
  - **Wandtrefferquote** (je Fahrt, je Pause, gesamt): Anteil aller
    gültigen Laserpunkte (alle Reichweiten), die mit der Lage aus `map →
    odom → base_link` höchstens 15 cm von einer belegten Kartenzelle
    liegen; Punkte außerhalb der Karte zählen als Fehltreffer. Das ist das
    Maß des Vollscan-Abgleichs (`global_scan_matcher.MapScorer.score`,
    dort mit 720 statt allen Strahlen). Median, 5-%-Wert, das schlechteste
    Mittel über 2 s und wie lange dieses Mittel unter 85 % lag (die Grenze
    des Starts), mit dem Zeitpunkt des ersten Unterschreitens. **Die Quote
    trennt eine falsche Lage nicht von Neuem im Blick:** Steht etwas
    Großes vor dem Laser, das nicht in der Karte ist, fällt sie auch bei
    richtiger Lage (Simulation mit versperrtem Weg: 47 %).
  - **Zwischen den Fahrten:** je Pause ab 2 s Weg und Drehung laut
    Odometrie und die Zahl der Fahrbefehle ≠ 0 auf `/cmd_vel` (die erste
    halbe Sekunde und die letzten 0,2 s zählen nicht). „Ohne Fahrbefehl“
    zählt nur Abtastwerte über dem Totband (0,005 m/s, 0,01 rad/s; Rauschen
    und Restfehler des Kreisels summieren sich sonst über Minuten), in deren
    Nähe (± 0,5 s) kein Fahrbefehl ≠ 0 lag. Mehr als 2 cm oder 5°: „BEWEGT
    OHNE BEFEHL“ (von Hand gedreht; reines Verschieben mit stehenden Rädern
    sieht die Odometrie nicht). Ohne aufgezeichnetes `/cmd_vel` (vor K-6i)
    steht „Fahrbefehle nicht aufgezeichnet“, ohne Urteil. Seit Auswertung 5
    mit Zeitpunkt (erster bis letzter solcher Abtastwert, in Sekunden der
    Aufzeichnung und nach Beginn der Pause).
  - **Log je Fahrt:** Zeilen „collision ahead“ (der Regler schreibt 20 je
    Sekunde, es sind keine Ereignisse), „Controller patience exceeded“,
    „kein Weg“ des Planers, NavFn „legal potential“ und die Halte des
    Kollisionsmonitors (INFO-Zeile „Robot to stop due to …“). Jede Zeile
    zählt in genau einem Abschnitt: Eine Fahrt reicht bis 0,5 s nach ihrem
    Ende (oder bis zum Start der nächsten), die Pause von dort bis zum
    nächsten Start. Dazu alle Zeilen des Wächters (`localization_guard`);
    Zahlen bleiben dort nur stehen, wenn direkt eine Einheit folgt, alles
    andere wird ersetzt (könnte eine Lage sein). Seit Auswertung 5 auch die
    NOT-AUS-Zeilen (`mission_manager`, „NOT-AUS: …“) je Fahrt in der
    Logzeile und als eigener Abschnitt „NOT-AUS im Log“ mit Ort („in Fahrt
    N, … s nach ihrem Start“, nach denselben Logfenstern); jede Gruppe der
    Warnungsliste nennt, wo sie auftrat (bis drei Zeilen einzeln, sonst
    „in Fahrten …, zwischen den Fahrten …“).
  - **Kein Weg gegen das Kostenkartenbild:** Zu jeder Warnung „failed to
    generate a valid path to (x, y)“ (Humble; unter Jazzy „failed to plan
    from … to (x, y)“; das Ziel bleibt intern) das letzte Bild der globalen
    Kostenkarte davor und das erste danach (je höchstens 1,5 s entfernt; sie
    kommt nur mit 1 Hz, „verbunden“ gilt darum nur, wenn beide Bilder offen
    waren). Gerechnet wird wie NavFn unter Humble: Zellen gerundet (nicht
    abgeschnitten), die Zelle von Amadeus freigesetzt, Ausbreitung ab ihren
    vier Nachbarn über freie Zellen (Kosten unter 99, nicht unbekannt), das
    Ziel als Quadrat ± 0,3 m. „verbunden“ heißt: Die Kostenkarte war offen,
    der Planer scheiterte trotzdem. Sonst „getrennt“, „Start gesperrt“ oder
    „Ziel gesperrt“, und dasselbe für die gespeicherte Karte allein
    (gepolstert wie die Kostenkarte bis zum Inkreis 0,275 m des 16-Ecks,
    unbekannt gesperrt). War die Karte allein offen, sperrten Lasermarken.
    Gesucht wird dann die **trennende** Sperre: Stücke aus Zellen, die laut
    Karte frei und im Bild gesperrt sind und sowohl an den Bereich von
    Amadeus als auch an einen anderen freien Bereich grenzen (ein Streifen
    vor einer Wand, die der Laser eine Zelle versetzt sieht, zählt nicht).
    Ausgegeben werden ihr Abstand zu Amadeus und der Abstand der tödlichen
    Zellen dort zur Karte (Median und die weiteste: Marken an bekannten
    Wänden liegen bis etwa 6 cm daneben, ein frei stehendes Hindernis
    weiter). **Gegenprobe ohne Bild:** NavFn schreibt „legal potential“
    genau dann, wenn es das Ziel erreicht hat und nur die Wegbildung
    scheiterte; die Zeile wird je „kein Weg“ gepaart (bis 0,5 s davor).
    Braucht scipy.
  - **Vollscan-Suche am Ende jeder Pause:** die globale Suche des Starts
    (`robot_navigation.global_scan_matcher`) auf zwei aufgezeichneten Scans
    im Stand, 2 s auseinander. „Eindeutig“ wie beim Start: jeder Scan hält
    die Grenzen (0,85 / 85 % / 1,15), und beide liefern dieselbe Lage
    (0,20 m, 8°); die Bestätigung durch AMCL, die der Start danach noch
    verlangt, fehlt hier. Bei „eindeutig“ ist der Abstand des Treffers zur
    Lage auf der Karte der Versatz; bei „NICHT eindeutig“ steht nur „bester
    Kandidat … nicht als Versatz lesbar“. Dazu der Freiraum der Karte an
    der geglaubten Lage: Unter 40 cm lässt die Suche diese Stelle gar nicht
    zu (steht Amadeus wirklich dort, etwa in einer Tür, findet sie ihn dort
    nicht). Nach einem Versetzen sagt die geglaubte Lage nichts über den
    wahren Ort; darum steht seit Auswertung 5 auch der Freiraum am Treffer
    (am besten Kandidaten) dabei, und die Werte beider Scans mit ihrem
    Urteil („nicht eindeutig“ mit bestandenen Werten des letzten Scans hieß
    in K-6k: der frühere Scan bestand nicht). Die gefundene Lage selbst wird
    nicht ausgegeben. Braucht die Bausteine aus `src/robot_navigation`
    dieses Stands (seit Auswertung 5 aus dem Quelltext, wie
    `raumfahrt_pruefen.py`); `--ohne-vollscan` lässt es weg.
- **Auswertung 5 – Lageprüfung nachgerechnet, Bewegung ohne Befehl
  (11.12.2026, nach K-6k, Paket Wiederfinden):** Die Regel der laufenden
  Lageprüfung lässt sich so an einer Aufzeichnung prüfen, ohne dass etwas
  fährt (Entscheidung des Integrators 3.7). Kopfzeile „Stand der
  Auswertung raumfahrt_messung 5“ (steht wörtlich im Quelltext).
  - **Nachgerechnet** mit `robot_navigation.pose_check` und der Halteregel
    `localization_contract.PoseCheckHold` aus diesem Stand, genau wie der
    Lokalisierer mit `continuous_pose_check` (Vorgaben gleich, ein Test
    vergleicht sie mit `global_scan_localizer.py`): alle 0,5 s (Zeit des
    Empfangs) die jüngste empfangene map->odom (nie interpoliert; Stempel
    höchstens 1,5 s neben der Zeit) und die jüngste `/amcl_pose` mit der
    Odometrie zu ihrem Stempel; eine Probe nur, wenn map->odom zu dieser
    Pose gehört (`pose_basis_agrees`), sonst „ausgesetzt“ mit Grund; dann
    der jüngste Scan oder, fehlt die Odometrie zu seinem Stempel, der
    vorige (je höchstens 0,75 s alt, Stempel größer als der zuletzt
    geprüfte). Odometrie nur, wie tf2 sie zur Taktzeit hätte (Abtastwerte
    bis zur Taktzeit, Empfang ≈ Stempel, nie aus der Zukunft), Karte mit
    der Gier ihres Ursprungs. Ein Test spielt dieselben Eingänge in den
    Lokalisierer und in die Nachrechnung und verlangt je Takt dasselbe
    Urteil. **Berichtigt mit Stand 8 (14.12.2026):** Liegt der Stempel der
    jüngsten AMCL-Pose vor der ersten aufgezeichneten Odometrie (AMCL sendet
    nur nach Bewegung; im Stand kommt die jüngste Pose oft nur als dauerhafte
    Nachricht beim Abonnieren), gilt die Odometrie, aus der AMCL map->odom
    gebildet hat: map->odom⁻¹ ∘ Pose, mit der ersten nach der Pose
    empfangenen map->odom. So rechnet auch der Lokalisierer, der die
    Odometrie beim Empfang der Pose aufgelöst hat und bis zur nächsten Pose
    behält. Vorher setzte die Nachrechnung dort aus („Odometrie zum Stempel
    der AMCL-Pose fehlt“: Standaufnahme K-6l 117 von 117, Erproben 2223 von
    3088, K-6j 722 von 3061). Weiter ausgesetzt bleibt eine Probe, wo es auch
    der Lokalisierer wäre: map->odom änderte sich seit der Pose („gehört
    nicht zur jüngsten AMCL-Pose“), nach der Pose kam noch keine map->odom,
    oder der Stempel einer Pose aus der Aufzeichnung ist neuer als die
    Odometrie. Die Zusammenfassung nennt „Odometrie zum Stempel der
    AMCL-Pose aus map->odom zurückgerechnet …: N Proben, davon gewertet M“.
    Ein zweiter Test spielt die Pose nur dem Lokalisierer vor der
    Aufzeichnung zu und verlangt je Takt dasselbe Urteil. Grenzen des
    Starts 0,85 / 85 % / 400 Punkte, Toleranz 0,30 m / 12°. Je Fahrt und
    Pause: Urteile (bestätigt, davon direkt, gestützt, nicht prüfbar,
    widerlegt, ausgesetzt), die Halteregel (frei, gesperrt nach Art,
    verloren ab), Verluste (zwei widerlegte Proben in Folge; ausgesetzt und
    nicht prüfbar beenden die Folge nicht) und die häufigsten Gründe. Die
    Halteregel beginnt mit der Aufzeichnung (zwei bestätigte Proben geben
    frei) und bleibt nach einem Verlust gesperrt wie Stufe a allein; die
    Verluste zählen dagegen jede neue Folge, damit Fehlalarme auch nach
    einem ersten Verlust sichtbar bleiben. Rechenzeit je Probe auf dem
    Rechner der Auswertung (Median, 95 %, höchstens; bei falscher Lage bis
    etwa 0,1 s je Probe, hier gemessen); `--ohne-lagepruefung` lässt es weg.
  - **Bewegung ohne Befehl** mit der Regel des Pakets
    (`relocalization_policy.UnbiddenMotion`) aus `/odom` (Lage und
    Geschwindigkeit, Zeit des Empfangs) und dem Ausgang des Fahrtors
    (`/cmd_vel_nav`, auch Nullen), über die ganze Aufzeichnung, **auch
    während der Fahrten** (dort fehlte die Nachrechnung nach K-6k).
    Auslösungen bis zur Ruhezeit der Regel (2,0 s) auseinander sind eine
    Bewegung. Je Bewegung: Ort, Zeitpunkt, Drehung, Weg und die Zeit bis
    zur ersten widerlegten Probe und bis zum Verlust, gerechnet ab der
    letzten bestätigten Probe vor der Auslösung (Tragen sieht die
    Odometrie nicht; „widerlegt“ kann darum vor der Auslösung liegen).
  - **Fehlalarme:** Fahrten und Pausen „ohne Anlass“ (vor ihnen keine
    Bewegung ohne Befehl zwischen den Fahrten) mit Verlust. Den wahren Ort
    kennt das Werkzeug nicht; Wandtrefferquote und Vollscan-Suche stehen
    daneben. Reines Verschieben ohne Drehung bei stehenden Rädern bleibt
    unsichtbar und kann eine Fahrt fälschlich „ohne Anlass“ lassen.
  - **Aufgezeichnet:** Lief der Lokalisierer mit `wiederfinden` ab
    `beobachten`, liest die Auswertung `/localization/pose_check_json`
    mit: Urteile, Verluste und Rechenzeit am Roboter je Abschnitt und der
    Vergleich mit der Nachrechnung an denselben Scans (gleicher
    Scanstempel; die Takte sind nicht gleich, darum nur ein Teil der
    Proben). Gelesen werden nur Urteil, Weg, Grund, Rechenzeit, Stempel und
    Generation, nie `pose` oder `best`. Der Aufzeichner liest das Thema
    seit Auswertung 5 mit („best effort“, flüchtig; 17 Themen); ohne
    Sender (Stufe `aus`) steht im Bericht „nicht aufgezeichnet: Sie sendet
    nur mit wiederfinden ab beobachten“, kein „FEHLT“.
  - Ein Fehler in einem Teil der Auswertung 5 kostet wie in Auswertung 4
    nicht den Bericht; er steht unter „FEHLER in der Auswertung 4 …“ mit
    dem Namen des Teils.
- **Auswertung 6 – Freikommen, was wäre gewesen (Teil A, Paket
  Freikommen):** je Halt in einer Fahrt (Stillstand ab 1 s) der Rückweg
  nach der geraden Spurregel (`freikommen_spur`), der Anlass wie der Knoten
  `freikommen`, Laserpunkte im Haltebereich und im Rand, Vorschau; ohne
  Stetigkeit und Lage gerechnet, also eine obere Schranke.
- **Auswertung 6 Teil B – beide Regeln an echten Halten (13.12.2026,
  Folgepaket „Spur rückwärts“, Entwurf 7.2 P-G1):** Je Halt zusätzlich die
  gebogene Spur aus `robot_navigation/freikommen_weg.py` (dieses Stands,
  aus dem Quelltext; im Produkt lädt sie noch niemand): Abschnitt
  (Gehäuseweg bis 0,40 m, Lesart A; für die Frist des Baums gekürzt),
  Drehanteil, Achsweg, Stückwechsel und das Ergebnis mit denselben
  Vorbedingungen wie Teil A plus StopVorne und Punkte im Gehäuse entlang
  des Wegs (`wuerde_belegt`, `weg_belegt`). Dazu wie Amadeus vor dem Halt
  fuhr: auf der Stelle gedreht seit dem letzten Fahrstück (gerade oder
  Bogen, ab 5 cm Achsweg; Entwurf 4 „gedreht seit dem letzten geraden
  Stück“; eine Drehung vor einer geraden Anfahrt zählt hier nicht, kurzes
  Vorrücken beim Ausrichten schon), und in den letzten 0,4 m Gehäuseweg
  auf der Stelle gedreht (Grad, auch netto; auch vor einer geraden
  Anfahrt), Bogenhalbmesser beim Fahren, Pendeln (Wechsel der
  Drehrichtung ab 1°) und Stückwechsel; und ob die Drehung, die der Regler
  wollte (auf seinen Zielpunkt), nach dem erlaubten Rückweg frei wäre: jede
  Rasterstelle (3 cm) des Drehbereichs der gepolsterten Kontur nach der
  jüngsten Auskunft aus den Scans der letzten 10 s (Punkt: belegt; ein
  Strahl reicht weiter, nicht im Mastsektor: frei) oder, ohne Auskunft,
  frei, wenn das Gehäuse eben dort war. Mehr als 3 Punkte: „nein“; eine
  Stelle ohne jede Auskunft: „nicht bestimmbar“ (mit Anteil). Die Spur
  nimmt jede Odometrienachricht einer Fahrt auf, Drehlagen nur nach einer
  Drehung des Fahrtors (`/cmd_vel_nav`) gleichen Vorzeichens; Räder gegen
  Kreisel aus `/fusion/hwt601/wheel_odom_raw` oder den Encoderständen in
  `/base_hardware/state_json` (K-6i, K-6j), sonst ohne Drehprüfung (steht
  im Bericht). Ohne `/cmd_vel_nav`: „Thema fehlt in der Aufzeichnung“.
  Zusammenfassung als Zählungen (Ergebnisse je Regel, „nur mit der
  gebogenen zugelassen“, Drehung danach frei, Klassen des Drehwinkels
  seit dem letzten Fahrstück, Bogenhalbmesser, Pendeln, Stückwechsel).
  Stand „raumfahrt_messung 6“.
- **Auswertung 7 – Kreisel, Räder, eigene Laserpunkte (13.12.2026,
  Entwurf 7.2 P-G3, P-G7):** (a) Gierdrift von `/odom` in Ständen ab 40 s
  ohne Fahrbefehl (Ausgleichsgerade; größte über 40 s gleitend; Kreisel
  roh im Mittel, wenn aufgezeichnet) und daraus ausdrücklich als
  **Vorschlag** `SPUR_ALTER_S = min(25 s; 0,0019 rad / Drift − Frist)` für
  die gebogene (Frist 16,5 s seit G1b, vorher 13,5 s) und die gerade Spur (16,1 s seit G1b, vorher 13,2 s); unter 5 s der
  Hinweis aus Entwurf 2.3 (Reserve statt Kürzen). Übernommen wird nichts.
  (b) Je Drehen auf der Stelle (ab 1 s und 5°) Kreisel, Räder, Verhältnis,
  Unterschied, Weg von base_link in `/odom` je Grad, ob die vorläufige
  Drehprüfung (0,3 × Drehung + 0,02 rad) ausgelöst hätte, und über die
  Fahrten, wie oft sie die Spur geleert hätte. (c) Rauschen der Gier im
  Stand und der Radgeschwindigkeiten im Stand und bei kleinem,
  gleichbleibendem Befehl je Rad (`/cmd_vel`, bis 0,06 m/s, nach 0,5 s
  Anlauf). (d) Laserpunkte je Scan im Stand im Umriss ohne Polster und im
  Polster (2 cm), je auch ohne Mastsektor: größter Wert, Median, Anteil
  der Scans mit mindestens einem Punkt. Ob die Umgebung dabei frei war,
  prüft die Auswertung nicht, und die Zeile sagt das: Eigene Punkte
  (P-G7) belegt nur die Standaufnahme bei freier Umgebung; an K-6i/K-6j
  (Halte vor Türen und Wänden) können im Polster fremde Punkte liegen, im
  Umriss ohne Polster nicht. Fehlt ein Thema, sagt der Teil
  „Thema fehlt in der Aufzeichnung“. Stand „raumfahrt_messung 7“.
- **Aufzeichner seit Auswertung 7:** 19 Themen; neu (nur hinzugefügt)
  `/fusion/hwt601/wheel_odom_raw` (Räder, mit und ohne Antrieb) und
  `/shadow/hwt601/imu/yaw_rate` (Kreisel roh, 100 Hz), beide „best effort“
  und flüchtig. Die Kopfzeile „FEHLT“ nennt die beiden nicht (ältere
  Aufzeichnungen haben sie nicht); die Auswertungen 6 Teil B und 7 sagen
  es je Teil.
- **Auswertung 6 Teil C – wann und woraus der Anlass entsteht (14.12.2026,
  nach K-6l, KONZEPT 2.24 und 10.20 a; Prüfung P5 des Entwurfs
  Freikommen):** An der Küchentür (K-6j, Ende Fahrt 8) hätte die gerade
  Spurregel 0,40 m erlaubt, Teil A fand aber „keine_engstelle
  (kein_halt)“. Teil A rechnet den Anlass 2 s nach Beginn des Stillstands;
  der Knoten `freikommen` rechnet ihn, wenn der Baum ihn fragt: FollowPath
  scheitert („Controller patience exceeded“), der Weg ist gültig, der
  innere RecoveryNode `RaumfahrtMitWarten` scheitert, und der äußere ruft
  BackUp (`navigate_to_pose_raumfahrt_freikommen.xml`). Dann ruft der
  Knoten im Takt von 20 Hz `freikommen_befund.anlass`, sobald Amadeus
  0,3 s steht (bis zum ersten Takt nach 2 s), mit seinem Befehlsverlauf (Zeit des
  Empfangs je Nachricht auf `/cmd_vel_nav_raw` und `/cmd_vel_nav`,
  gelöscht bei einem Fahrtbeginn) und „bewegt“ aus der Odometrie (alle
  0,1 s gemerkt, Fenster 10 s + 1 s). Teil C bildet genau das nach
  (`FreikommenLesung`; ein Test spielt dieselben Eingänge in
  `FreikommenAblauf` und verlangt denselben Anlass zum selben Takt) und
  ruft Befehlsverlauf und `anlass()` des Befunds dieses Stands selbst auf.
  Ereignisse: jede Zeile „Controller patience exceeded“ (mit dem nächsten
  Scheitern von FollowPath im Baumlog, −0,5 bis +2 s), jedes Scheitern von
  FollowPath ohne Zeile (etwa am Fortschrittsprüfer) und jede Frage des
  Baums ohne beides (etwa nach „kein Weg“); die Frage des Baums ist das
  Scheitern von `RaumfahrtMitWarten` bis 1 s danach (kommt sie nicht,
  wartete der Baum bei ungültigem Weg). Je Ereignis:
  - Regler (`/cmd_vel_nav_raw`) in den 4 s davor: Nachrichten, davon
    null, Nullfolge am Ende (Anzahl, Dauer von der ersten bis zur letzten
    Null wie `null_s`), längste Nullfolge, Lücken über 0,1 s mit Beginn und
    Länge („bis zum Ereignis“, wenn danach nichts kam), Alter der letzten
    Nachricht und der letzten ungleich null; Klasse: „sendete null“,
    „schwieg nach Null“, „fuhr bis zuletzt“, „schwieg nach Fahrt“ (letzte
    Nachricht älter als 0,3 s wie in der Befehlskette), „kein Befehl in
    4 s“; dazu die Reglerbefehle bis 1 s danach. Null der Aufgabe: Gibt der
    Regler auf, schreibt Nav2 Humble (controller_server) zuerst die
    Fehlerzeile, sendet dann genau eine Null und beendet erst danach
    FollowPath. Diese Null liegt also vor dem Scheitern im Baum und, je nach
    Empfang, kurz vor oder nach der Zeile. Eine einzelne Null höchstens
    0,1 s vor dem Ereignis, davor Fahrt (oder nichts) oder eine Lücke über
    0,3 s, zählt nicht zur Klasse; die Zeile heißt dann etwa „schwieg nach
    Fahrt, dann Null der Aufgabe“ und nennt das Alter der Nachricht davor.
    Folgt sie auf eine Nullfolge, gehört sie zur Folge. Zählung, Nullfolgen,
    Lücken und Alter bleiben roh (mit ihr), ebenso der Anlass: Der Knoten
    liest die Null mit (zuletzt null);
  - Fahrtor (`/cmd_vel_nav`) im selben Fenster, gleich gezählt;
  - Bewegung laut `/odom` (Weg, Drehung), Stillstand wie der Knoten,
    Zeilen „collision ahead“ im Fenster;
  - Anlass zum Ereignis und 0,2 / 0,5 / 1,0 s danach, je mit seinen
    Eingängen (Nullfolge, Alter, Tor gesperrt, bewegt, zuletzt Fahrt), und
    „wie der Knoten“ zum ersten Takt nach der Frage mit 0,3 s Stillstand
    (sonst „kein_stillstand“ im ersten Takt nach 2 s, also bei 2,05 s: Der
    Knoten gibt erst auf, wenn mehr als 2 s vergangen sind, und prüft in
    diesem Takt zuerst noch den Stillstand);
  - der Anlass, den Teil A am selben Halt rechnete (mit Beginn des Halts
    und Zeitpunkt relativ zum Ereignis), und die gerade Spurregel wie in
    Teil A zum Ereignis.
  Zusammenfassung als Zählung (Quellen, Klassen ohne die Null der Aufgabe,
  wie oft sie vor dem Ereignis abgetrennt wurde, Nullfolgen ab 1,25 s,
  Anlässe je Zeitpunkt, wie der Knoten, wie Teil A, Spurregel erlaubt).
  Nicht nachgebaut: Frische der Eingänge, Stand des Fahrtors, Haltebereich
  und Rand (die zeigt Teil A). Den Fahrtbeginn erkennt der Knoten am
  Missionsstatus, Teil C am Baumlog (der Missionsstatus ist nicht
  aufgezeichnet). Ohne Baumlog nur die Zeilen, Takt ab der Zeile. Ohne
  `/cmd_vel_nav_raw` und `/cmd_vel_nav`: „Thema fehlt in der
  Aufzeichnung“. Nur Zahlen, keine Uhrzeiten. Stand „raumfahrt_messung 8“.
- **Rückweg wie das berichtigte Fahrtor (Stand „raumfahrt_messung 10“, 14.12.2026).**
  Teil C rechnet die gerade Rückfahrt seit f62ed4b wie das Fahrtor: nur so weit, wie die
  Eckenprüfung auf der geraden Rückfahrt jede Ecke innerhalb
  `freikommen_gleichlauf.ECKE_MAX_M` hält (`rueckweg_m(..., ecke_max_m=...)`). Aus einem
  Bogen kommend ist der Rückweg damit kürzer oder null (spur_zu_kurz); gerade angefahren
  unverändert. Befund dazu: Freikommen-Reihe auf G4 (KONZEPT 2.29).
- **Neuer Auslöser je Halt (Stand „raumfahrt_messung 9“, KONZEPT 10.23).**
  Teil A nennt je Halt „neuer Auslöser ja/nein/nicht beurteilbar (Monitor
  hält vorn: …, Nav2 will fahren: …, letzter Reglerbefehl vor … s)“ und in
  der Kopfzeile „neuer Auslöser (Kollisionsmonitor hält vorn, Nav2 will
  fahren; KONZEPT 10.23) erfüllt N“. Monitor hält vorn: mehr als 3 Punkte
  im Haltebereich; Nav2 will fahren: letzter Reglerbefehl ungleich null,
  höchstens 1 s alt. Nur nachgerechnet; der Knoten freikommen nutzt ihn
  noch nicht.
- **Teil D: Annäherung statt Halt (Weg B, KONZEPT 10.23).** Je Halt, was
  der Kollisionsmonitor durchgelassen hätte, wenn vorn statt des
  Haltebereichs StopVorne (Aktion `stop`, jede Bewegung null) die Aktion
  `approach` mit der gepolsterten Kontur wirkte: für den letzten Befehl von
  Nav2, links und rechts drehen (0,2 rad/s), gerade zurück (0,036 m/s) und
  vorwärts (0,05 m/s) je „frei“, „Halt“ oder „gebremst auf … %“.
  Nachgerechnet wie `nav2_collision_monitor` 1.1.20 (Humble, Stand des
  Roboters): `Polygon::getCollisionTime`, `projectState`, `transformPoints`
  und `isPointInside` Zeile für Zeile, Vorgaben 2,0 s voraus, Schritt
  0,1 s, ab 3 Punkten (statisch) bzw. mehr als 3 (unterwegs). Kopfzeile
  „Freikommen, Annäherung statt Halt (Auswertung 6, Teil D; …)“. Nur
  nachgerechnet.
- **Aufrufe am Jetson für Teil C und die Berichtigung (K-6j, K-6i; ohne
  Antrieb, kein Start).** Kein Build nötig: Die Auswertung lädt Befund
  und Spurregel aus dem Quelltext (`src/robot_navigation`); der Test gegen
  den Knoten lädt `robot_navigation.freikommen` (braucht die geladene
  ROS-Umgebung). Kein Fahrziel, kein Antrieb. K-6j und K-6i nacheinander,
  nie zwei Auswertungen zugleich.

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2 && git pull --ff-only
  grep -c 'Stand der Auswertung raumfahrt_messung 11' tools/kartierung/raumfahrt_messung.py  # 1

  # Tests MIT geladener ROS-Umgebung (ohne sie fehlen rosbag2_py und die
  # Nachrichtentypen – dann nicht weiter)
  source ~/roboter_worktrees/k6j.env && cd ~/roboter_worktrees/selbstheilung-v2 && \
  env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q \
      -p no:cacheprovider tools/kartierung/test_raumfahrt_messung.py \
      tools/kartierung/test_raumfahrt_messung_freikommen.py \
      tools/kartierung/test_raumfahrt_messung_teilc.py 2>&1 | tail -3
  # erwartet: keine Fehlschläge, genau 1 übersprungen (der echte Aufzeichner,
  # nur mit RAUMFAHRT_ROS_TEST=1); in der Cloud unter Jazzy 178 bestanden.
  # 3 übersprungen heißt: robot_navigation.freikommen ließ sich nicht laden
  # (Test gegen den Knoten fehlt) – berichten, Auswertung trotzdem rechnen.

  # Teil C und Auswertung 5 an K-6j (mit Lageprüfung: zeigt die Berichtigung)
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
  nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" \
      --json "$D/messung8.json" --ohne-vollscan \
      > "$D/messung8_roh.txt" 2>&1 < /dev/null &
  echo $! > "$D/messung8.pid"
  # warten (diesen Block höchstens viermal; kein zweiter Start), dann nur
  # Kopfzeile, Teil A, Teil C und die Zusammenfassung der Auswertung 5 lesen
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
  Q=$(cat "$D/messung8.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
  if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
    grep -v "^\[" "$D/messung8_roh.txt" | sed "s|$HOME|~|g" | sed -n '1p;
      /^Freikommen, was wäre gewesen/,/^$/p; /^Freikommen, wann der Anlass entsteht/,/^$/p;
      /^Lageprüfung und Bewegung ohne Befehl, ganze Aufzeichnung/,/^$/p'; fi

  # erst wenn K-6j fertig ist: dasselbe an K-6i (Drehgrenze damals 2,0 – nur
  # für Auswertung 3; Prüfordner des K-6e-Stands)
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6i"
  nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --drehgrenze 2.0 \
      --json "$D/messung8.json" --ohne-vollscan \
      > "$D/messung8_roh.txt" 2>&1 < /dev/null &
  echo $! > "$D/messung8.pid"
  # warten (höchstens viermal), dann dieselben Teile aus K-6i lesen
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6i"
  Q=$(cat "$D/messung8.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
  if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
    grep -v "^\[" "$D/messung8_roh.txt" | sed "s|$HOME|~|g" | sed -n '1p;
      /^Freikommen, was wäre gewesen/,/^$/p; /^Freikommen, wann der Anlass entsteht/,/^$/p;
      /^Lageprüfung und Bewegung ohne Befehl, ganze Aufzeichnung/,/^$/p'; fi
  ```

  Erwartung: Die erste Zeile endet mit „Stand der Auswertung
  raumfahrt_messung 11“ (seit 21.12.2026; vorher 10, davor 9). Teil C beginnt mit „Freikommen, wann der Anlass
  entsteht (Auswertung 6, Teil C; …): N Ereignis(se): …“ und hat je
  Ereignis sieben Zeilen („Ereignis k (Fahrt …)“, „Regler
  (/cmd_vel_nav_raw) …“, „Fahrtor (/cmd_vel_nav) …“, „Bewegung (/odom) …“,
  „Anlass: …“, „Wie der Knoten: …“, „Teil A: …“). In K-6j gehört der
  Halt an der Küchentür zu Fahrt 8 (laut Auswertung 4 „collision ahead“
  61, „Controller patience exceeded“ 1); dessen Klasse des Reglers
  beantwortet, ob er null sendete oder schwieg, und „Teil A: … gerechnet
  bei …“ neben „Wie der Knoten: Takt …“, ob Teil A zum falschen Zeitpunkt
  rechnete. Die Klasse steht ohne die Null der Aufgabe (die eine Null,
  die Humble beim Aufgeben sendet); kam diese vor dem Ereignis an, heißt
  die Klasse etwa „schwieg nach Fahrt, dann Null der Aufgabe“, und die
  Zusammenfassung zählt sie unter „Null der Aufgabe vor dem Ereignis
  abgetrennt“. In der Zusammenfassung der Auswertung 5 soll „Odometrie zum
  Stempel der AMCL-Pose fehlt“ unter „Ausgesetzt“ nicht mehr (oder nur
  noch selten) stehen; die Zeile „… aus map->odom zurückgerechnet …: N
  Proben, davon gewertet M“ nennt, wie viele Proben die Berichtigung
  betrifft (K-6j vorher 722 ausgesetzt). Läuft die Auswertung nach vier
  Abfragen noch: kein Signal, berichten. Die Aufzeichnungen bleiben am
  Jetson; in den Bericht kommen nur die Zeilen der Auswertung.
- **Aufrufe am Jetson für die Prüfung ohne Antrieb (P-G1, P-G3, P-G7).**
  Ausgeführt in K-6l (13.12.2026) mit Stand 7; heute steht im Quelltext
  Stand 8 (die Zeile `grep -c` unten ergibt dann 0, die übrigen Aufrufe
  gelten weiter). Kein Build nötig: Die Auswertung lädt `freikommen_weg`
  aus dem Quelltext (`src/robot_navigation`). Kein Fahrziel, kein Antrieb.

  ```bash
  cd ~/roboter_worktrees/selbstheilung-v2 && git pull --ff-only
  grep -c 'Stand der Auswertung raumfahrt_messung 7' tools/kartierung/raumfahrt_messung.py  # 1

  # Tests MIT geladener ROS-Umgebung (ohne sie fehlen rosbag2_py und die
  # Nachrichtentypen: 1 Fehlschlag, 37 übersprungen – dann nicht weiter)
  source ~/roboter_worktrees/k6j.env && cd ~/roboter_worktrees/selbstheilung-v2 && \
  env -u CYCLONEDDS_URI ROS_DOMAIN_ID=227 ROS_LOCALHOST_ONLY=1 python3 -m pytest -q \
      -p no:cacheprovider tools/kartierung/test_raumfahrt_messung.py \
      tools/kartierung/test_raumfahrt_messung_spur.py src/robot_navigation/test/test_freikommen_weg.py \
      2>&1 | tail -3
  # erwartet: keine Fehlschläge, genau 1 übersprungen (der echte Aufzeichner,
  # nur mit RAUMFAHRT_ROS_TEST=1); in der Cloud unter Jazzy 245 bestanden

  # P-G1 und P-G3 an K-6j (Fahrten mit Antrieb, Räder aus den Encoderständen).
  # K-6j und K-6i NACHEINANDER, nie zwei Auswertungen zugleich (rund 0,9 GB
  # und 0,2 GB Aufzeichnung).
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
  nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" \
      --json "$D/messung7.json" --ohne-vollscan --ohne-lagepruefung \
      > "$D/messung7_roh.txt" 2>&1 < /dev/null &
  echo $! > "$D/messung7.pid"
  # warten (diesen Block höchstens viermal; kein zweiter Start), dann nur die
  # Teile 6, 6B und 7 aus K-6j lesen
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env; D="$SH_PR/k6j"
  Q=$(cat "$D/messung7.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
  if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
    sed -n '/^Freikommen, was wäre gewesen/,/^$/p; /^Freikommen, beide Regeln/,/^$/p;
            /^Kreisel, Räder und eigene Laserpunkte/,/^$/p' "$D/messung7_roh.txt"; fi

  # erst wenn K-6j fertig ist: P-G1 und P-G3 an K-6i (Drehgrenze damals 2,0 –
  # nur für Auswertung 3; Prüfordner des K-6e-Stands)
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6i"
  nohup python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --drehgrenze 2.0 \
      --json "$D/messung7.json" --ohne-vollscan --ohne-lagepruefung \
      > "$D/messung7_roh.txt" 2>&1 < /dev/null &
  echo $! > "$D/messung7.pid"
  # warten (höchstens viermal), dann nur die Teile 6, 6B und 7 aus K-6i lesen
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6e.env; D="$SH_PR/k6i"
  Q=$(cat "$D/messung7.pid"); for i in $(seq 270); do [ -d "/proc/$Q" ] || break; sleep 2; done
  if [ -d "/proc/$Q" ]; then echo "AUSWERTUNG LÄUFT NOCH"; else
    sed -n '/^Freikommen, was wäre gewesen/,/^$/p; /^Freikommen, beide Regeln/,/^$/p;
            /^Kreisel, Räder und eigene Laserpunkte/,/^$/p' "$D/messung7_roh.txt"; fi

  # P-G3/P-G7: neue Standaufnahme, Start OHNE Antrieb, Amadeus steht frei
  # (nichts im Umriss und im Polster), niemand berührt ihn, kein Raumauftrag
  cd ~/roboter_worktrees/selbstheilung-v2; source ~/roboter_worktrees/k6j.env
  D="$SH_PR/stand7"; mkdir -p "$D"
  python3 tools/kartierung/raumfahrt_pruefen.py --vor-start               # frei?
  nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh --steht-still \
      --fassung wohnung/VERSION --log "$D/raumfahrt.log" > "$D/start.txt" 2>&1 < /dev/null &
  echo $! > "$D/raumfahrt.pid"
  python3 tools/kartierung/raumfahrt_pruefen.py --zustand --ohne-antrieb   # erst bei BEREIT weiter
  nohup python3 tools/kartierung/raumfahrt_messung.py aufzeichnen --ausgabe "$D/aufz" \
      --hoechstens 60 --solange-pid "$(cat "$D/raumfahrt.pid")" > "$D/aufz.txt" 2>&1 < /dev/null &
  sleep 75; cat "$D/aufz.txt"          # Erwartung unten
  P=$(cat "$D/raumfahrt.pid")          # genau ein SIGINT, nur an den geprüften Start
  tr '\0' ' ' < "/proc/$P/cmdline" | grep -q 'launch .*raumfahrt.launch.py' && kill -INT "$P"
  python3 tools/kartierung/karte_ansehen_pruefen.py --laeuft              # nichts übrig?
  python3 tools/kartierung/raumfahrt_messung.py auswerten "$D/aufz" --json "$D/messung7.json" \
      --ohne-vollscan --ohne-lagepruefung | sed -n '/^Kreisel, Räder und eigene Laserpunkte/,/^$/p'
  ```

  Erwartung der Standaufnahme in `aufz.txt`: „Aufzeichnung gestartet: …
  19 Themen …“, dann „Nach 10 s: N von 19 Themen mit Sender“ und am Ende
  „Aufzeichnung beendet: Höchstdauer erreicht; metadata da“. Ohne Sender
  sein dürfen dort nur: die Fahrt-Themen in der Klammer „(erst bei einer
  Fahrt: …)“ (höchstens `/plan`, `/behavior_tree_log`, `/lookahead_point`,
  `/cmd_vel_nav_raw`, `/cmd_vel`), `/base_hardware/state_json` (nur mit
  Antrieb, raumfahrt_basis.launch.py) und `/localization/pose_check_json`
  (Klammer „nur mit wiederfinden ab beobachten“). Mit Sender **müssen**
  `/fusion/hwt601/wheel_odom_raw` (ohne Antrieb vom motorlosen
  Encoderleser), `/shadow/hwt601/imu/yaw_rate`, `/odom` und
  `/scan_normiert` sein; fehlt eines davon, fehlt Teil 7 die Grundlage:
  berichten, nicht wiederholen. 60 s Aufzeichnung, weil Teil (a) einen
  Stand von mindestens 40 s ohne Fahrbefehl braucht; die ersten Sekunden
  nach dem Abonnieren zählen mit. Nur diese Standaufnahme belegt P-G7
  (eigene Punkte bei freier Umgebung); an K-6i/K-6j sagt Teil 7 (d) nur
  „im Umriss ohne Polster“ verlässlich. Die Aufzeichnungen bleiben am
  Jetson; in den Bericht kommen nur die Zeilen der Auswertung.
- **Grenzen:** Die globale Kostenkarte kommt nur mit 1 Hz; eine Sperre
  zwischen zwei Bildern bleibt „im Bild frei“. Beide IsPathValid des Baums
  heißen gleich; welches scheiterte, zeigt der nächste Knoten
  (ComputePathToPose oder WegVersperrtWarten). Die Passung ist ein
  Mittelwert bis 15 cm Abstand und hängt vom Rauschen des Lasers ab;
  vergleichbar sind nur Werte derselben Aufzeichnung.
- Tests der Auswertungen 6 Teil B und 7: `test_raumfahrt_messung_spur.py`
  (gespielte Reihen: Halt nach gerader Anfahrt, nach 10 und 45 Grad, nach
  Drehen und danach gerader Anfahrt, aus dem Bogen R 0,8 m, nach Pendeln,
  Drehen mit Schlupf und von Hand, ohne Radthema; Drift im Stand, Drehen
  mit Schlupf, Rauschen, eigene Punkte, fehlende Themen; gebaute Aufzeichnungen mit und ohne Rad-, Kreisel- und
  Laserthema); die Regel selbst `src/robot_navigation/test/test_freikommen_weg.py`.
- Tests der Auswertung 6 Teil C: `test_raumfahrt_messung_teilc.py`
  (gespielte Aufzeichnungen: Regler sendet 1,5 s null vor der Aufgabe,
  Regler schweigt 1,6 s, Regler fährt bis zuletzt und FollowPath scheitert
  am Fortschritt, je mit der Null der Aufgabe in der Reihenfolge von Humble
  und mit umgekehrtem Empfang, kein Weg und der Regler lief nicht,
  Stillstand erst nach der Frage, kein Stillstand, Stillstand erst im
  Takt nach der Frist von 2 s; Grenzen der Null der
  Aufgabe; Paaren der Ereignisse; der Knoten
  `FreikommenAblauf` an denselben Eingängen; eine gebaute Aufzeichnung mit
  `/rosout` und Baumlog).
- Tests: `test_raumfahrt_messung.py` (Rechnung, eine gebaute Aufzeichnung
  mit Zeitversatz, Ende ohne letzte Baumzeile; seit Auswertung 5 gute
  Fahrt mit AMCL-Posen, Versetzen mit Drehung von Hand und mitgeschriebener
  Lageprüfung, drei Fahrten mit und ohne eigenen Weg, Lageprüfung an einem
  erfundenen Raum ohne ROS; seit Stand 8 die Standaufnahme mit einer
  AMCL-Pose von vor der Aufzeichnung, ohne ROS, als gebaute Aufzeichnung
  und gegen den Lokalisierer); mit
  `RAUMFAHRT_ROS_TEST=1 RAUMFAHRT_TEST_DOMAENE=…` zusätzlich der echte
  Aufzeichner in eigener Domäne (liest nur, keine Dienste, `/cmd_vel` nur
  mitlesend „best effort“, die dauerhaft gesendete Karte kommt an).

### Laserbild im Stand messen (K-6t, 20.12.2026)

`laserbild_messen.py` misst, bevor jemand eine Durchfahrt anlernt (KONZEPT
2.43, 10.38), wie ruhig die Führung am Laserbild mit dem echten Laser ist.
Es liest nur (Laser und TF), sendet nichts und schreibt nur die
Ergebnisdatei. Amadeus steht; aus den ersten fünf Scans entsteht ein
Laserbild der Stelle, jeder weitere wird darauf ausgerichtet. Was dabei als
Korrektur herauskommt, ist Zittern.

```bash
python3 tools/kartierung/laserbild_messen.py --dauer 30 --ausgabe DIR/laserbild.json
```

Ausgabe (nur Streuungen und Anteile, keine Koordinaten): Rate, Strahlen und
Rauschen des Lasers; Zittern der Führung vor, quer und in der Drehung und
ob es über der Grenze fürs Nachführen des Knotens liegt (1 cm); Rechenzeit;
Fangbereich (dieselben Scans mit absichtlich falscher Schätzung); Schwanken
der Ortung auf der Karte und der Odometrie. „UNGÜLTIG“, wenn sich Amadeus
laut Odometrie bewegt hat oder zu wenig Wand in 3 m liegt. Braucht
`robot_navigation` aus dem geladenen Release (und `scipy`).

Die Aufnahme selbst ist der Knoten `durchfahrt_aufnahme` (Paket
`robot_navigation`): Dienste `durchfahrt_aufnahme/beginnen`, `fertig`,
`verwerfen` (std_srvs/Trigger), Parameter `kennung`, `name`,
`durchfahrten_ordner`. Er hat keinen Ausgang für Fahrbefehle. Gestartet wird
er mit dem Anlern-Start (nächster Abschnitt).

### Durchfahrt anlernen (Anlern-Start, D-3c, 20.12.2026)

`start_anlernen.sh` startet `anlernen.launch.py`: Basis der Raumfahrt (Laser,
Kreisel, Radsensoren, EKF, Antrieb nur mit `--antrieb`), die gespeicherte
Fassung als `/map` mit den App-Diensten im Modus handkartierung, die Ortung
wie in der Raumfahrt (AMCL, Wächter, Vollscan, Stufe pruefen), die
Fernbedienung **direkt auf /cmd_vel** wie in der Kartiersitzung (Schnellgang
so schnell wie der normale Gang, 0,12 m/s) und die Aufnahme
`durchfahrt_aufnahme`. Kein Nav2, kein Fahrtor, kein Kollisionsmonitor: Der
Mensch mit der Fernbedienung ist die Sicherung. **Mit `--antrieb` nur mit der
datierten Freigabe im Auftrag** (dieselbe Regel wie die Raumfahrt; LAB-1
deckt diese Handfahrt nicht).

```bash
D=…/pruefung/anlernen; mkdir -p "$D"
nohup env --default-signal=INT bash tools/kartierung/start_anlernen.sh --steht-still \
    --fassung NAME/VERSION --log "$D/anlernen.log" > "$D/start.txt" 2>&1 < /dev/null &
echo $! > "$D/anlernen.pid"
python3 tools/kartierung/anlernen.py --zustand --ohne-antrieb   # bis BEREIT
python3 tools/kartierung/anlernen.py --beginnen --kennung kueche_hinein --name "Küche hinein"
#   … langsam hindurchfahren (mit Antrieb) …
python3 tools/kartierung/anlernen.py --fertig        # prüfen und, wenn gut, speichern
python3 tools/kartierung/anlernen.py --liste         # Durchfahrten der Karte, ohne Koordinaten
kill -INT "$(cat "$D/anlernen.pid")"                 # genau ein SIGINT
```

- Die Aufnahme beginnt nur mit bestätigtem Standort; war er unterwegs
  einmal nicht sicher (Lageprüfung widerlegt, Lage fehlt), speichert sie
  nicht und nennt, wie oft und wie lange. Nach einem Verlust sucht der
  Wächter nicht neu (Stufe pruefen): Start beenden, neu starten.
- Die Antwort auf `--fertig` nennt das Urteil (zu kurz, Kurve zu eng,
  streift, Platz am Anfang oder Ende …) und die Vorschau des Schutzes („hier
  hielte der Kollisionsmonitor“); dann gerader und mittiger noch einmal.
- Dieselbe Kennung ersetzt eine gespeicherte Durchfahrt. Je Richtung eine
  eigene Kennung.
- Ohne `--antrieb` lässt sich alles im Stand prüfen (Fahrbefehle erreichen
  niemanden).

### Enge Türen in einer Aufzeichnung nachmessen (KONZEPT 10.44, 23.12.2026)

`tuer_messung.py` liest eine fertige Aufzeichnung von `raumfahrt_messung.py
aufzeichnen` und nennt je Anfahrt einer engen Tür (laut Karte unter 0,80 m)
**nur Zahlen, keine Koordinaten**. Kein Knoten, kein Antrieb, kein Build
nötig, nur die geladene ROS-Umgebung (`rosbag2_py`):

```bash
python3 tools/kartierung/tuer_messung.py "$D/aufz" --json "$D/tueren.json"
```

Mehrere Aufzeichnungen hintereinander angeben geht auch. Am Ende steht je
Klasse von Türen (unter 0,72 m laut Karte und darüber) eine Zeile
„Zusammen, Türen …“: Anfahrten, wie viele hindurch, Anteil der gemessenen
Scans (über alle Scans und als Median je Anfahrt), Rutschen im Mittel und
höchstens. Wer daran etwas entscheidet, nimmt den Median je Anfahrt: Eine lange
Klemme mit jemandem in der Tür verzerrt sonst die Summe. Die Regel lädt das Werkzeug immer aus
diesem Quellbaum, auch wenn noch die Umgebung eines älteren Builds geladen ist.

| Zeile | Was sie beantwortet |
|---|---|
| Mittellinie gemessen: bis K-6w … %, heute … % | Hätte die berichtigte Messung an denselben Scans getragen? |
| Breite der Tür laut Laser …, „dort steht etwas“ bei … Scans | Hätte er an einer **leeren** Tür fälschlich gewartet? Erwartet: 0 |
| Schwelle: Räder … cm, laut Karte … cm | Drehen die Räder durch? |
| seitlich gerutscht … cm, höchstens … cm je Sekunde | Wie weit schiebt ihn die Schwelle zur Seite? In der Simulation kommt er bis 4 cm fast immer durch, bei 5 cm selten |

Gedacht für die Aufzeichnungen von K-6v und K-6w, bevor das Türpaket am
Roboter fährt, und danach zum Vergleich vor und nach dem Gummi auf der
Schwelle. Getestet mit gespielten Aufzeichnungen
(`test_tuer_messung.py`) und an einer Aufzeichnung der vollen Simulation
(84 MB in wenigen Sekunden); an denen vom Roboter noch nicht.

### Antriebsprobe Richtungswechsel, aufgebockt (K-6h, 11.12.2026)

`antriebsprobe_richtung.py` misst, ob ein ESS23-RS einen Vorzeichenwechsel
seines Sollwerts (0x001D) übernimmt, **solange der Motor läuft**. Anlass:
K-6f/K-6g (Amadeus drehte auf der Stelle nie rechts herum). `base_hardware`
sendet den Startimpuls seit dem 16.08.2026 nur aus dem Stillstand; die
Antriebsproben AT-1/AT-2 hielten zwischen ihren Phasen immer an.

```bash
# nur aufgebockt (Räder frei), Basis wie in der Raumfahrt, sonst nichts:
ros2 launch robot_bringup raumfahrt_basis.launch.py antrieb:=true \
    stillstand_bestaetigt:=true hwt601_accel_ms:=100
python3 tools/kartierung/antriebsprobe_richtung.py --nur-vorpruefung   # sendet nichts
python3 tools/kartierung/antriebsprobe_richtung.py --freigabe K-6h --aufgebockt --json DIR/lauf1.json
# ohne Roboter: gegen das Antriebsmodell der Simulation bzw. gespeicherte Proben
python3 tools/kartierung/antriebsprobe_richtung.py --modell betrag
python3 tools/kartierung/antriebsprobe_richtung.py --neu-auswerten DIR/lauf1.json
```

- Sendet direkt auf `/cmd_vel` (Eingang von `base_hardware`) mit 20 Hz und
  liest je Rad aus `/base_hardware/state_json`: Soll (`motor_rpm_*`), Ist aus
  der **Encoderstellung** (`encoder_position_*_u32`, umgerechnet mit
  `encoder_counts_per_motor_revolution`). Register 0x000C
  (`meas_motor_rpm_*`) läuft nur zur Kontrolle mit: Es zeigte in AP-06 R17
  lange den Sollwert, während die Räder kaum liefen
  (`JETSON_VORLAUF_AP06_20261010.md`), und trägt kein Urteil (Gegenprüfung
  11.12.2026).
  Programm (etwa 75 s): **H** Kontrolle mit Halt (links, Halt, rechts) –
  eicht das Vorzeichen Ist zu Soll je Rad; **W, U, F** Wechsel ohne Halt als
  Sprung (links→rechts, links→vorwärts, vorwärts→links); **R, A** dieselben
  Wechsel mit der Rampe des Glätters wie unter Nav2, je 8 s. Drehrate
  0,2 rad/s wie RPP, vorwärts 0,05 m/s, nie rückwärts.
- **Warum Sprünge:** Nach dem Antriebsmodell aus AT-1b holt ein Rad nach
  einer feinen Rampe nur mit der Rate des letzten kleinen Schritts auf; auch
  bei richtigem Wechsel dauerte es im Modell nach der Glätter-Rampe 2–6 s,
  bis das Rad wieder mit vollem Tempo lief. Ein Sprung trennt
  „folgt“, „alte Richtung“ und „bleibt stehen“ nach weniger als 1 s
  eindeutig; R und A zeigen den Fall wie unter Nav2 und die Zeit, bis das
  Rad in der befohlenen Richtung läuft.
- **Urteil vorab festgelegt** (Kopf der Datei): je Rad über die letzten
  1,5 s eines Abschnitts `folgt` (Ist/Soll 0,8–1,2), `alte_richtung`
  (≤ −0,5), `steht` (|…| < 0,2), sonst `unklar`; weicht 0x000C ab, steht
  das nur daneben. `richtungswechsel_im_lauf` aus W, U, F: `bestaetigt`
  (Form `alte_richtung`/`steht`/`gemischt`), `widerlegt`, `teilweise`,
  `kontrolle_fehlgeschlagen`, `gestoert` (Befehl an der Basis ≠ gesendet),
  `nicht_auswertbar`; dazu `WIE NAV2` aus R, A, mit der Zeit bis zur
  befohlenen Richtung (Encoder über 0,3 s). Eine Phase zählt nicht, wenn
  zwischen Wechsel und Fensterende die Basis anhielt (beide Sollwerte null,
  `timed_out` oder Radsensoren krank – danach käme ein neuer Startimpuls),
  das Werkzeug länger als 0,2 s nicht sendete, das Fenster nicht von
  Proben abgedeckt ist oder sie abgebrochen wurde; ein Rad zählt nur, wenn
  es vor dem Wechsel folgte.
- **Schutz:** Ohne `--freigabe K-6h --aufgebockt` sendet es nichts. Vor dem
  ersten Befehl: Antrieb an (dry_run aus, RS485 bereit, Radsensoren
  gesund, nicht „gesperrt bis Neustart“), Anfahrzeit 100 ms (Parameter von
  `base_hardware`, je Name einzeln gefragt), Räder stehen (Encoder über
  2 s), Kreisel frisch und ruhig, auf `/cmd_vel` hört nur `base_hardware`
  und sendet niemand (2 s gelauscht). Ist die Vorprüfung nicht frei, sendet
  es gar nichts (auch keine Nullbefehle). Abbruch mit Nullbefehlen, wenn der
  **Kreisel eine Drehung misst** (dann steht Amadeus nicht frei), bei
  veraltetem Zustand oder Kreisel, kranken Radsensoren, fremdem Sender,
  gemeldetem NOT-AUS und bei SIGINT/SIGTERM: eigene Signalbehandlung
  (`SignalHandlerOptions.NO`), sonst beendet rclpy den Kontext und die
  Nullbefehle scheitern; die Proben werden auch dann gespeichert. Der
  Watchdog der Basis hält nach 0,25 s.
- Tests: `test_antriebsprobe_richtung.py` (Programm ohne Halt mit den echten
  Radparametern; Auswertung mit gebauten Proben: Eichung bei umgekehrter
  Zählrichtung, Register zeigt den Sollwert, Halt/Watchdog nach dem
  Wechsel, Sendelücke, Abbruch, Fenster ohne Proben, blockiertes Rad;
  Modell frei/betrag/null mit beiden Registerformen, wenn die Simulation
  importierbar ist); mit `ANTRIEBSPROBE_ROS_TEST=1
  ANTRIEBSPROBE_TEST_DOMAENE=…` zusätzlich über ROS gegen eine nachgebildete
  Basis (eigenes kleines Antriebsmodell, ohne scipy): alte Richtung
  erkannt, ganzes Programm mit folgendem Antrieb „widerlegt“, am Boden
  Abbruch in H, mit 2000 ms und mit `--nur-vorpruefung` keine einzige
  Nachricht, SIGINT mitten in H endet mit Nullbefehl und gespeicherten
  Proben.

### Laufenden SQLite-Bag nicht direkt auswerten (29.09.2026)

Auch eine `mode=ro`-Verbindung kann bei einer langen Abfrage den SQLite-Writer
blockieren. Im realen Lauf `fe75576` endete rosbag2 mit `database is locked`;
der Schlussabschnitt fehlte. Erst Recorder geordnet stoppen, dann auswerten.
Livebeobachtung über vorhandene Topics/Beobachterprotokolle, nicht über den
aktiven DB-Dateipfad. Ausfall des Recorders beendet einen Nachweislauf.

### Adaptiver metrischer Start und Timing-HOLD (01.10.2026)

`exploration_strategy` bleibt standardmäßig `existing`; das explizite
`metric_frontier_params.yaml` wählt `metric_frontier` mit
`metric_start_strategy: adaptive` (auch dessen Deklarationsdefault).
`configured_scan` erhält den bisherigen Scanablauf für Regressionen.
Die Strategie ist beim Start unveränderlich; ein Parameterwechsel im laufenden
Auftrag wird abgelehnt. `initial_scan_enabled` bedeutet im adaptiven Modus
Verfügbarkeit, keine Pflichtrotation. Ein zulässiger nützlicher voller Sweep,
sonst ein aus aktuellen Frontierdaten berechnetes erreichbares Beobachtungsziel,
sonst ein begründeter Warte-/Teilstand wird gewählt. Ein erfolgloser optionaler
Scan darf erst nach Quellenprüfung und bestätigtem Stillstand zurückgestellt
werden; er zählt als ein Aufgabenversuch, HOLD setzt seine Frist nicht zurück.

Geometrie prüft Rohkarte und tatsächliche Costmap einschließlich Ausgangskontur,
aller Vorausrichtungen, vollständiger Route und Zielorientierung. Vor Bewegung
liest derselbe Explorer `ComputePathToPose`; die bestehende NavigateToPose-
Action bleibt alleiniger Fahrbesitzer. Tatsächliche `/plan`-Änderungen werden
nachgeprüft. Die Prüfung ist an live gelesene RPP-Parameter gebunden:
`use_rotate_to_heading=true`, `rotate_to_heading_min_angle=0.35`,
`lookahead_dist=0.4`, `use_velocity_scaled_lookahead_dist=false`,
`allow_reversing=false`, `use_collision_detection=true`,
`use_interpolation=true`, einziger `general_goal_checker` mit XY-Toleranz 0,15 m
und Yaw-Toleranz 0,40 rad. Genau ein FollowPath-Controller mit RPP-Klasse
und ein SimpleGoalChecker sind erforderlich. Der Kreisbogen liegt innerhalb der Sehnenhülle plus
`0.4/2*tan(0.35/2)` = 0,03536 m Mittelpunktreserve; der Lookahead-Punkt folgt
der euklidischen 0,4-m-Kreis-/Pfadschnittstelle. Zielrotation benötigt den
gesamten Positions-Toleranzbereich. Das wird bereits bei der Annäherungsauswahl
geprüft, damit ein gültiges Ziel nicht erst in der Ausführung abgewiesen wird.
Herleitung am [installierten RPP 1.1.20](https://github.com/ros-navigation/navigation2/blob/1.1.20/nav2_regulated_pure_pursuit_controller/src/regulated_pure_pursuit_controller.cpp). Ein Pfad ohne Wegpunkt innerhalb des Lookahead-Radius wird als
`nav2_plan_controller_carrot_unbounded` gesperrt; dadurch kann ein grober
Plan keine weiter entfernte erste Controllerposition verstecken.
Abweichungen sperren;
Headingkorrekturen und Lookahead-Ecken werden mit geprüft. Die 127 Winkel des
Vollsweeps werden gemeinsam gegen denselben reservierten Zellumfang gerechnet.

Privater Eigenkörperbeleg betrifft nur ganze anfangs unbekannte Zellen innerhalb
der gemessenen ungepaddeten Kontur. Er bleibt an der ersten physischen Fläche,
wächst nicht mit dem Roboter und wird durch neue Belegung/Beobachtung nur kleiner.
Änderung des Karten-/Odometriebezugs oder Raster-/Sitzungskontexts lässt ihn
permanent erlöschen; keine Neuverankerung. Unbekanntes Padding, Rasterreserve
und Außenraum bleiben gesperrt. Mast-NaN und Montage-TF bleiben erhalten.
`metric_start_geometrie_pruefen.py` wertet gespeicherte lokale Raster mit derselben
adaptiven Auswahl aus; Zellkoordinaten/Flächenberichte ausschließlich außerhalb
Git. Manuelles Umsetzen oder Vorkartieren gilt nicht als autonomer Kaltstart.

Encodervertrag und wirksame passive/aktive HWT-Auflösung stehen in
[ENCODER_ODOMETRIE_FIX](../../docs/ENCODER_ODOMETRIE_FIX.md).
Reader-Diagnosefrist 2 s / zwei Versuche und Fusion-HOLD 5 s / zwei Versuche je
Quelle verlängern weder 120-ms-Paargrenze noch 180-ms-Frische/Kontinuität.
Ungültige Diagnosepaare werden nicht publiziert; echte >180-ms-Lücke heilt
nicht durch zwei spätere Nullgeschwindigkeitspaare. Gesamt-/Aufgabenbudgets
bleiben über Kindwechsel, Bootstrap und HOLD erhalten.

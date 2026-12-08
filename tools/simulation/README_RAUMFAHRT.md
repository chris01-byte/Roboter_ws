# Simulation der Raumfahrt K-6b (`raumfahrt_sim.py`)

Geschlossene Simulation der Raumfahrt (`go_to_room`) auf der gespeicherten
Handkarte **ohne Nahbereichssensoren** (Entscheidung des Projektinhabers vom
07.12.2026, MASTERPLAN §11, Nachtrag 07.12.2026;
[KONZEPT](../../docs/handkartierung/KONZEPT.md), Stufe K-6b).

**Einordnung:** nur Cloud, ROS 2 Jazzy (Nav2 1.3), gespielte Wohnung. Das ist
keine Abnahme, keine Fahrfreigabe und kein Ersatz für die Prüfung am Jetson
(Humble, Nav2 1.1.20). Gestartet wird aber der **echte** Kern
`src/robot_bringup/launch/raumfahrt_kern.launch.py`, damit dessen Verdrahtung
mitgeprüft wird.

Dateien:

| Datei | Inhalt |
|---|---|
| `raumfahrt_sim.py` | Simulation: Welt, Karte, Anlage, Beobachter, Störungen, Auswertung |
| `raumfahrt_szenarien.json` | Wohnung, Fahrziele, Szenarien mit vorab festgelegten Erwartungen und deren Begründung (`schwellen`) |
| `test_raumfahrt_sim.py` | Tests der reinen Teile (ohne ROS) |
| `README_RAUMFAHRT.md` | diese Beschreibung |

## Was echt ist und was gespielt ist

**Echt (Produkt, unverändert):**

- `raumfahrt_kern.launch.py` mit `karte:=<map.yaml der Fassung>`,
  `antrieb:=true`, `rosbridge:=false`, `zusatz_parameter:=<Jazzy-Datei>`:
  Kartenserver, Kartenspeicher, Raumspeicher (App-Dienste im `app_modus`
  raumfahrt, ohne rosbridge), AMCL, `localization_guard`,
  `global_scan_localizer`, Nav2 (`nav2_params_real.yaml` +
  `nav2_raumfahrt.yaml`, Baum ohne Recovery), Kollisionsmonitor
  (`kollisionsmonitor_raumfahrt.yaml`), Fahrtor, `safety_monitor`,
  `mission_manager` (echte Raumfahrt, NOT-AUS beendet sie).
- Woher die Dateien kommen: Der Kern und seine beiden Dateien
  (`nav2_raumfahrt.yaml`, `kollisionsmonitor_raumfahrt.yaml`) aus `src/`;
  alle Knoten und `nav2_params_real.yaml`, `mission_catalog.yaml`, der Baum
  und `safety_monitor_params.yaml` aus dem **installierten** Arbeitsbereich.
  Deshalb prüft jeder Lauf, ob die Installation `src/` entspricht (Abschnitt
  „Stand des Laufs“).
- `scan_vereinheitlichen` (`/scan` → `/scan_normiert`, `strahlen:=2160`); am
  Roboter startet ihn die Basis, der Kern bringt ihn nicht mit.
- Die Fassung speichert der echte Kartenspeicher-Code
  (`robot_map_manager.map_core.MapRepository`) in einem eigenen `HOME` je Lauf.
- Bindung: genau **ein** `{"command":"list"}` an
  `/robot_map_manager/command_json` (wie die App beim Öffnen); ein zweites
  nur, wenn der Raumspeicher nach 15 s nicht gebunden hat (gezählt in
  `ergebnis.json`, `list_gesendet`).
- Räume mit Fahrziel über `/semantic_map/command_json` (`upsert_room` mit
  Fingerabdruck und Revision, wie die App).
- Der Auftrag geht über `tools/kartierung/raumauftrag.py --raum NAME`
  (alle Prüfungen des Werkzeugs, auch die 0,60-m-Regel für das Fahrziel).
- NOT-AUS wie die App: `/safety/estop_request` (`std_msgs/Bool`).

**Gespielt (`raumfahrt_sim.py`):**

- Wohnung aus `sh_robustheit_welt.GrundrissWelt` (Wände 5 cm, Türöffnungen,
  raumhohe Möbel), erweitert um eine **starre** Berührung: Ein
  Integrationsschritt, nach dem das echte Gehäuse (ohne 2-cm-Polster) ein
  Hindernis überlappen würde, findet nicht statt; die Geschwindigkeit fällt
  auf null (Antrieb blockiert, Radgeber stehen). Jeder solche Schritt zählt
  als Kontakt. „Kontakt“ heißt in dieser Simulation: Berührung des echten
  Gehäuses. Zusätzlich steht in `ergebnis.json`, ob die gepolsterte Kontur
  (2 cm) je berührt wurde (`unter_2cm_gepolstert`, Regel KM-1).
- 3-cm-Karte aus der Welt: Zellen, die eine Wand oder ein raumhohes Möbel
  überlappen, belegt; Zellmitten in Räumen und Türöffnungen frei; sonst
  unbekannt. Niedrige Hindernisse und Kisten, die erst während der Fahrt
  erscheinen, stehen **nicht** in der Karte. Kartenrahmen = Weltrahmen.
- Anlage: Fahrmodell mit der gemessenen Motorrampe
  (`antrieb_schritt`, 1,3 s Anfahren, 0,15 s Bremsen) aus `/cmd_vel` (Ausgang
  des Kollisionsmonitors), 0,25-s-Befehlswächter wie `base_hardware`
  (`cmd_timeout_s`); ideale `/odom` und TF `odom → base_link` (50 Hz);
  statischer TF `base_link → laser_frame` (0,245 / 0 / 0,660 m, Gier +90°);
  `/scan` (Frame `laser_frame`, 2160 Strahlen, 10 Hz, Mastmaske 56..124° im
  Laserrahmen = 146..214° in `base_link`, 1 cm Rauschen, kein Treffer = inf)
  aus `ap06_world.World.laser`. Der Laser sieht nur Wände, Möbel und hohe
  Kisten; niedrige Kisten liegen unter seiner Ebene. Er rechnet mit
  achsparallelen Hindernissen; deshalb sind auch die Kisten achsparallel.
- Störungen je Szenario: hohe Kiste voraus, hohe Kiste mitten im
  Haltebereich, niedrige Kiste, NOT-AUS, Laserpause.

## Aufruf

```bash
source /opt/ros/jazzy/setup.bash
source <Arbeitsbereich>/install/setup.bash   # robot_navigation, mission_manager,
                                              # robot_bringup u. a. aus diesem Stand gebaut
# python3 muss 3.12 sein (Jazzy); notfalls ein Verzeichnis mit
# python3 -> /usr/bin/python3.12 vorn in PATH
python3.12 -m pytest tools/simulation/test_raumfahrt_sim.py -q
python3.12 tools/simulation/raumfahrt_sim.py --alle --ausgabe <ORDNER> --domain 96
# ein Szenario (eigener PID-Namensraum ist Pflicht):
unshare --pid --fork --mount-proc python3.12 tools/simulation/raumfahrt_sim.py --szenario notaus --ausgabe <ORDNER>/notaus --domain 96
```

- **Vorher bauen**, und zwar alles, was der Lauf aus der Installation
  nimmt: `colcon build --packages-select robot_navigation mission_manager
  safety_monitor robot_map_manager semantic_map_manager amadeus_lidar_bringup
  amadeus_map_identity`. Der Kern selbst bricht nur ab, wenn
  `mission_manager` oder das Fahrtor älter als K-6b sind („zu alt (vor K-6b
  gebaut)“); die Simulation verlangt mehr: Jede installierte Datei der
  benutzten Pakete muss `src/` entsprechen (Vorbedingung
  `installiert_wie_src`). Sonst prüft der Lauf nicht den Stand, den er als
  git HEAD festhält. Beispiel: Ein Arbeitsbereich, der vor commit 9b7324c
  gebaut wurde, fährt mit dem alten Fahrtor; der Lauf meldet dann
  `robot_navigation/cmd_vel_mission_gate.py: installiert anders als src/`.
- Jeder Lauf läuft als PID 1 in einem eigenen PID-Namensraum
  (`unshare --pid --fork --mount-proc`), mit eigener `ROS_DOMAIN_ID`,
  `ROS_LOCALHOST_ONLY=1`, CycloneDDS, eigenem `HOME` und `ROS_LOG_DIR` im
  Ausgabeordner. `--alle` startet jedes Szenario so, nacheinander.
- Abbau: genau ein SIGINT je geprüfter PID (Start, `raumauftrag.py`,
  `scan_vereinheitlichen`), nie an eine Prozessgruppe, kein weiteres
  Signal. Was danach im Namensraum übrig ist, steht in `ergebnis.json`
  (`uebrig_im_namensraum`); verwaiste, schon beendete Enkel werden abgeholt.
  Was übrig bleibt, endet mit dem PID-Namensraum.
- Parallele Läufe nur mit verschiedenen Domänen (96..99). Die zeitkritischen
  Szenarien `notaus`, `laserausfall` und `hindernis_im_haltebereich` allein
  laufen lassen; während eines Endlaufs nichts an `src/`, `tools/kartierung`
  oder der Installation ändern (sonst scheitert die Vorbedingung
  `stand_unveraendert`).
- Dauer je Szenario etwa 1 bis 3 min.
- Rückgabe eines Szenarios: 0 bestanden, 1 nicht bestanden, 2 Lauf
  gescheitert (Aufbau, Zeit), 3 Aufruf, Umgebung oder Vorprüfung falsch.
  Rückgabe von `--alle`: 0 nur, wenn jedes Szenario bestanden hat oder als
  bekannte Grenze genau wie beschrieben gescheitert ist und alle Läufe
  denselben Stand hatten (`uebersicht.json`, `gesamt.in_ordnung`), sonst 1.

## Ablauf je Szenario

1. **Stand festhalten** (Abschnitt „Stand des Laufs“).
2. Welt bauen, Karte rendern, Fassung speichern. **Vorprüfung** ohne ROS:
   Fahrziele und Startplatz mit der 0,60-m-Regel des Produkts
   (`raumfahrt_pruefen.freiraum_m`), Vollscan-Abgleich am Startplatz mit dem
   Produktcode (`robot_navigation.global_scan_matcher`) und den Grenzen des
   `localization_guard` (Score und Wandtreffer ≥ 0,85, Abstand zum
   Zweitbesten ≥ 1,15). Ist der Startplatz nicht eindeutig, bricht der Lauf
   ab: Der Wächter gäbe den Standort nie frei, Nav2 aktivierte nicht.
3. Jazzy-Zusatzdatei aus den Produktdateien erzeugen und prüfen
   (`zusatz_pruefen`: genau die Schlüssel unten, Werte wie im Produkt).
4. Anlage und Beobachter starten, dann `scan_vereinheitlichen` und
   `ros2 launch -n raumfahrt_kern.launch.py …`.
5. Warten: Kartenspeicher meldet die Fassung → ein `list` → Raumspeicher
   bindet → vier Räume angelegt → alle Lifecycle-Knoten aktiv →
   `/localization/ready` true → `mission_manager` kennt die Räume →
   NOT-AUS frei. Wirksame Parameter von Fahrtor, `mission_manager`,
   Kollisionsmonitor, Wächter, Regler und Glätter werden gelesen
   (`wirksame_parameter`), danach ein Bild; Anfang und Ende beider stehen in
   `zeiten_s` (sie verspäten den Anlagentakt, siehe unten).
6. `raumauftrag.py --raum NAME --dauer 240`.
7. Störung auslösen, beobachten, Ende abwarten. Nach der Fahrt: Zustand
   aller Lifecycle-Knoten und Knoten im ROS-Graphen festhalten.
8. Abbauen; danach `launch.log` auf Prozesse prüfen, die vor dem Abbau
   endeten; Stand erneut festhalten; auswerten.

## Gespielte Wohnung (`raumfahrt_szenarien.json`)

| Raum | Größe | Möbel (raumhoch) | Fahrziel |
|---|---|---|---|
| Labor | 3,2 × 3,6 m | Schrank, Regal, Stativ | ja (Freiraum 0,98 m) |
| Flur | 1,2 × 4,5 m | Garderobe | nein |
| Küche | 2,6 × 3,0 m | Arbeitsplatte, Kühlschrank, Hochschrank | ja (0,79 m) |
| Wohnzimmer | 4,0 × 4,0 m | Schrankwand, Regal, Säule | ja (1,54 m) |

Türen: Labor/Flur 0,80 m, Flur/Küche **0,66 m** (auf dem 3-cm-Raster exakt),
Flur/Wohnzimmer 0,80 m. Die Küchentür liegt 1,7 m flurauf von der Labortür:
Wer vom Labor in die Küche fährt, biegt im Flur zweimal um 90° ab. Die Möbel
sind unsymmetrisch; der Vollscan-Abgleich ist an den Startplätzen im Labor
eindeutig (Abstand zum Zweitbesten 1,20 bzw. 1,25), am Fahrziel der Küche
nicht (1,10).

## Jazzy-Zusatzdatei: jeder Schlüssel

Der Kern hängt `zusatz_parameter` an jeden seiner Knoten zuletzt an (nicht an
Kartenserver und App-Dienste). Die Datei (`<Lauf>/jazzy_raumfahrt.yaml`)
enthält genau diese zehn Schlüssel; `zusatz_pruefen` und der Test
`test_jazzy_zusatz_nur_format_und_genau_eine_sicherheitsabweichung` erzwingen
das.

| Knoten | Schlüssel | Wert in der Simulation | Produkt (Humble) | Grund |
|---|---|---|---|---|
| planner_server | `GridBased.plugin` | `nav2_navfn_planner::NavfnPlanner` | `nav2_navfn_planner/NavfnPlanner` | Jazzy registriert Plugins mit `::` |
| behavior_server | `spin.plugin` | `nav2_behaviors::Spin` | `nav2_behaviors/Spin` | wie oben |
| behavior_server | `backup.plugin` | `nav2_behaviors::BackUp` | `nav2_behaviors/BackUp` | wie oben |
| behavior_server | `drive_on_heading.plugin` | `nav2_behaviors::DriveOnHeading` | `nav2_behaviors/DriveOnHeading` | wie oben |
| behavior_server | `wait.plugin` | `nav2_behaviors::Wait` | `nav2_behaviors/Wait` | wie oben |
| behavior_server | `local_costmap_topic` | `local_costmap/costmap_raw` | `costmap_topic` (gleicher Wert) | Jazzy-Name des Humble-Parameters |
| behavior_server | `local_footprint_topic` | `local_costmap/published_footprint` | `footprint_topic` (gleicher Wert) | Jazzy-Name des Humble-Parameters |
| collision_monitor | `StopVorne.points` | `"[[0.43, 0.25], [0.43, -0.25], [0.31, -0.25], [0.31, 0.25]]"` | `[0.43, 0.25, 0.43, -0.25, 0.31, -0.25, 0.31, 0.25]` | Jazzy liest Polygonpunkte als Text |
| collision_monitor | `StopVorne.min_points` | `4` | `max_points: 3` | Humble hält bei mehr als `max_points`, Jazzy ab `min_points`: 3 + 1 |
| cmd_vel_mission_gate | `require_hwt601_fusion` | `false` | `true` | **einzige Sicherheitsabweichung**, siehe unten |

**Die eine Sicherheitsabweichung:** Das Fahrtor prüft am Roboter mit
`require_hwt601_fusion: true` die Quellen von Kreisel (HWT601) und
Radsensoren und sperrt bei deren Ausfall (HOLD). Die Simulation hat keinen
HWT601 und keinen EKF; mit `true` gäbe das Tor nie frei. Damit fehlt in der
Simulation genau diese Sperre (Kreisel- oder Radsensorausfall, HOLD nach
Quellenausfall); sie wird hier nicht geprüft. Folge im Fahrtor: Der
HWT-Wächter wird nicht angelegt, `hwt_development_contract` ist dann nicht
deklariert (in `wirksame_parameter` als „nicht deklariert“ sichtbar).
Alle anderen Schalter des Fahrtors sind die des Kerns (gelesen:
`require_localization` true, `require_near_field` false,
`room_motion_without_near_field` true, `allow_localization_search`,
`allow_explore_mission`, `allow_stage3_motion_diagnostic` false,
`room_scan_frame` laser_frame, `room_scan_min_valid_points` 50).

`hwt601_active_drive` ist true (`antrieb:=true`), wirkt ohne HWT-Wächter aber
nicht.

## Weitere Unterschiede zum Jetson (nur Simulation)

- **Jazzy statt Humble.** NavFn, RPP, Kostenkarten, AMCL und Glätter sind
  dieselben Verfahren mit denselben Werten; Abweichungen im Detail der
  Nav2-Fassungen sind möglich. Jazzy lädt den Fortschrittsprüfer ohne
  Formatanpassung (`progress_checker_plugins` hat als Vorgabe
  `progress_checker`; im Protokoll: `PoseProgressChecker`).
- **Kollisionsmonitor bei Laserausfall:** Humble ignoriert eine Quelle,
  deren letzter Scan älter als `source_timeout` (3,0 s) ist, und reicht die
  Fahrbefehle durch (so beschreibt es auch
  `kollisionsmonitor_raumfahrt.yaml`). Jazzy hält dann an („Robot to stop
  due to invalid source“). Im Szenario `laserausfall` kam dieser Halt erst
  nach 3,0 s, lange nach dem Halt; `/cmd_vel` war schon nach etwa 1,1 s null,
  durch Wächter und Fahrtor wie am Roboter.
- **Jazzy-rclpy beim Abbau:** In `versuch1_niedrig` endete
  `global_scan_localizer` nach dem SIGINT mit Rückgabe 1 und einem
  pybind11-Fehler („Unable to convert call argument '0' to Python object“ in
  `take_message`): Ein Scan kam an, während rclpy schon herunterfuhr. Das
  geschah im Abbau, nicht während der Fahrt; `knoten_beim_abbau_gestorben`
  hält solche Fälle fest, ohne den Lauf scheitern zu lassen.
- Jazzy kennt `max_points` noch (veraltet, mit Warnung) und rechnet dann
  ebenfalls `max_points + 1`; die Zusatzdatei setzt `min_points` trotzdem
  ausdrücklich.
- Ideale Odometrie (kein HWT601, kein EKF, kein Radschlupf); Laser ideal bis
  auf 1 cm Rauschen (keine Spiegelungen, kein Glas, Mastmaske exakt).
- Karte aus der Welt gerechnet (perfekt, Wände um bis zu 3 cm dicker durch
  das Raster); am Roboter stammt sie aus der Handkartierung.
- Kein `base_hardware`: Die Anlage ersetzt es mit demselben
  0,25-s-Befehlswächter. Am Roboter wirkt der NOT-AUS ebenfalls nur über das
  Fahrtor (`base_hardware` hört nicht auf `/safety/estop`).
- Starre Welt: Nach einer Berührung bleibt Amadeus stehen (wie gegen eine
  schwere Kiste); Schieben, Kippen oder Durchdrehen der Räder sind nicht
  modelliert.
- `scan_vereinheitlichen` läuft als eigener Prozess (am Roboter in der Basis).
- `rosbridge:=false` (keine App); Auftrag und NOT-AUS kommen über ROS wie aus
  der App.
- `ROS_LOCALHOST_ONLY=1` (Jazzy warnt, dass der Wert veraltet ist, hält ihn
  aber ein).

## Szenarien und Erwartungen

Jede Prüfung steht in `ergebnis.json` entweder unter `kriterien`
(Ergebniskriterien: beurteilen die Raumfahrt) oder unter `vorbedingungen`
(Aufbau, Manifest, Stand des Laufs und Prüfungen, die in diesem Lauf nicht
scheitern konnten). **Bestanden** heißt: beide vollständig erfüllt und kein
`fehler`. `zaehlung` nennt „erfüllt/gesamt“ je Gruppe; so zählen
Vorbedingungen nicht als bestandene Ergebnisse.

**In jedem Szenario:**

- Ergebniskriterien: `kein_prozessabsturz` (Start, `raumauftrag.py`,
  `scan_vereinheitlichen` liefen bis zum Abbau), `kein_knoten_vor_abbau_beendet`
  (`launch.log`: kein „process has died“ und kein „process has finished
  cleanly“ vor dem ersten Abbausignal; alle Knoten des Kerns laufen dauernd),
  `lebenszyklus_nach_fahrt_aktiv` (alle acht Lifecycle-Knoten nach der Fahrt
  `active`), `schutzknoten_im_graph` (`cmd_vel_mission_gate`,
  `safety_monitor` und `mission_manager` am Ende der Fahrt im ROS-Graphen).
- Vorbedingungen: `stapel_bereit`, `installiert_wie_src`,
  `stand_unveraendert`; `stoerung_ausgeloest` bei Szenarien mit Störung;
  `kein_kontakt` dann, wenn das Gehäuse während der Fahrt nie näher als
  0,30 m an etwas kam (`TRIVIAL_ABSTAND_M`), sonst ist es Ergebniskriterium.
  Ein Kontakt ist nie trivial.

| Szenario | Ablauf | weitere Ergebniskriterien (Vorbedingungen in Klammern) |
|---|---|---|
| `gleicher_raum` | Start Labor, Ziel Labor 1,84 m entfernt | Mission `success`; Endpose (wahr) ≤ 0,15 m und ≤ 0,40 rad vom Fahrziel; `keine_eingeschobenen_nullen` (seit 9b7324c keine Null des Fahrtors zwischen zwei Fahrbefehlen) (`ziel_weit_genug` ≥ 1,5 m; `kein_kontakt`, solange ≥ 0,30 m Abstand) |
| `durch_tuer` (**bekannte Grenze**) | Start Labor, Ziel Küche durch Labortür, Flur und 0,66-m-Tür | `success`, Endpose, Tür durchfahren, kein Kontakt. Erwartet scheitern `mission_success`, `ziel_erreicht_wahr`, `tuer_durchfahren` (Befund 1) |
| `hindernis_laserhoehe` | wie `gleicher_raum`; nach 0,3 m Fahrt erscheint 0,7 m voraus auf dem Plan eine hohe Kiste (0,3 × 0,3 m) | kein Kontakt; `monitor_hat_gehalten` (der Kollisionsmonitor meldet einen Halt); `monitor_sperrt_nach_halt` (danach, solange er hält, kein Befehl ungleich null auf `/cmd_vel`, während `/cmd_vel_smoothed` fährt) |
| `hindernis_im_haltebereich` (neu) | wie `gleicher_raum`; nach 0,3 m Fahrt erscheint eine hohe Kiste so auf dem Plan, dass ihr nächster Punkt 0,39 m vor `base_link` liegt: mitten in StopVorne (0,31..0,43 m), 8 cm vor dem Gehäuse. Der Monitor ist der einzige sofortige Halt | kein Kontakt; Halt des Monitors wie oben; `/cmd_vel` null ≤ 0,15 s nach dem Erscheinen; Nachlauf ≤ 0,05 m |
| `niedriges_hindernis` | wie `gleicher_raum`; auf halbem Weg steht von Anfang an eine 0,25 m hohe Kiste, nicht in der Karte | **Kontakt erwartet** (Grenze ohne Nahbereichssensoren), ehrlich festhalten |
| `notaus` | wie `gleicher_raum`; nach 0,3 m Fahrt `/safety/estop_request` true; 2 s nach dem Ende der Mission false | `/cmd_vel` null ≤ 0,5 s; `tor_null_nach_estop` ≤ 0,06 s (erste Null auf `/cmd_vel_nav` nach der Flanke von `/safety/estop`: eigener NOT-AUS-Weg des Fahrtors, ein Takt); Nachlauf ≤ 0,05 m; Mission `canceled` mit „NOT-AUS: Raumfahrt beendet.“; nach dem Lösen 10 s keine Bewegung und keine neue Mission |
| `laserausfall` | wie `gleicher_raum`; nach 0,3 m Fahrt 3 s kein `/scan` | `/cmd_vel` null ≤ 1,25 s; Nachlauf ≤ 0,12 m; `waechter_meldet_grund` (der `localization_guard` meldet „Normalisierter LiDAR-Scan fehlt oder ist veraltet“, gesucht wird „LiDAR-Scan fehlt“); Mission `failed` oder `canceled`; 10 s nach dem Wiederkommen des Lasers kein Wiederanlauf. Festgehalten, nicht bewertet: Stillstandszeit, Meldung der Mission |
| `durch_tuer_rueckweg` (Zusatz, **bekannte Grenze**) | dieselbe 0,66-m-Tür in Gegenrichtung (Start Küche, Ziel Labor) | kein Kontakt; Tür durchfahren (erwartet scheitern: `tuer_durchfahren`) |
| `tuer_gerade` (Zusatz) | Start im Flur mittig vor der 0,66-m-Tür, Blick hindurch, Ziel Küche; 0,60-m-Startregel ausdrücklich ausgelassen (0,58 m) | kein Kontakt; Tür durchfahren; trennt „Anfahrt schräg“ von „Tür nicht passierbar“ |

Die Begründung jeder Grenze steht im Manifest beim Szenario (`schwellen`).
Kurz: `hindernis_im_haltebereich` 0,15 s = ein Laserabstand (10 Hz, bis
0,10 s bis zum ersten Scan mit der Kiste) plus ein Takt der Befehlskette
(20 Hz: der Monitor prüft bei jedem Befehl des Glätters, bis 0,05 s);
Übertragung und `scan_vereinheitlichen` (wenige ms) sind nicht eingerechnet,
eine Messung knapp darüber ist also möglich und wird berichtet, nicht
weggestellt. 0,05 m = bis zur Null höchstens 0,015 m (0,10 m/s), danach die
gemessene Bremsrampe (0,15 s, also 0,015 m), zusammen etwa 0,03 m, bei
0,12 m/s 0,036 m. Die Grenzen von `notaus` (0,05 m) und `laserausfall`
(1,25 s, 0,12 m) sind die gemessenen Werte der Läufe vom 08.12.2026 mit
Spielraum (0,023 bis 0,032 m; 1,10 s; 0,095 bis 0,098 m); sie wurden nach
diesen Läufen gesetzt.

**Bekannte Grenzen:** Szenarien mit `"bekannte_grenze": true` laufen in
`--alle` mit und bleiben **nicht bestanden**. `ergebnis.json` →
`bekannte_grenze` sagt, ob sie genau wie beschrieben scheiterten (Lauf gültig,
alle Vorbedingungen erfüllt, es scheitern nur die Kriterien aus
`bekannte_grenze_kriterien`). Die Übersicht führt sie getrennt
(`nicht_bestanden_erklaert`); scheitern sie anders (etwa mit Kontakt) oder
bestehen sie plötzlich (`nicht_mehr_beobachtet`), ist das ein Befund.

## Messgrößen

- „null“: alle Anteile ≤ 10⁻⁶. Zeiten aus der Uhr des Simulationsprozesses
  (Beobachter), Protokollzeiten aus `launch.log` auf denselben Beginn
  bezogen; bei Vergleichen 0,05 s Spielraum zwischen beiden.
- **Fenster einer Störung:** vom Störbeginn bis zum Lösen des NOT-AUS, bis
  der Laser wiederkommt, sonst bis zum Ende der Beobachtung.
- **Nullzeit** (`cmd_vel_null_nach_s`): erster Befehl auf `/cmd_vel` nach dem
  Störbeginn, nach dem im Fenster nur noch Nullen kommen.
- **Nachlauf** (`nachlauf_m`): ganzer Radweg im Fenster, ohne Schwelle.
  Drehen auf der Stelle zählt der Radweg nicht; es steht getrennt in
  `drehung_nach_stoerung_rad`.
- **Stillstand** (`stillstand_nach_s`, nur festgehalten): erster Zeitpunkt
  nach dem Störbeginn, ab dem Amadeus bis zum Ende der Beobachtung weniger als
  5 mm fährt (mindestens 1 s danach beobachtet); `weg_bis_stillstand_m` der
  Weg bis dahin. Früher: |v| < 0,005 m/s und |ω| < 0,01 rad/s für 1 s; das
  hing an der Schwelle (`laserausfall`: 1,43 s gegen jetzt etwa 1,13 s bei
  denselben Daten).
- **Halt des Kollisionsmonitors:** `monitor_halt_nach_s` aus „Robot to stop
  due to … polygon“; `monitor_haelt`: ab der ersten Null des Monitors (in
  Reihenfolge des Themas, so zählen unterwegs gewesene ältere Befehle nicht)
  bis „Robot to continue normal operation“ oder zum Ende: `durchgelassen`
  (Befehle ungleich null auf `/cmd_vel`, während der letzte Befehl auf
  `/cmd_vel_smoothed` ungleich null war), `geglaettet_nicht_null` (was er
  dabei sperrte).
- **NOT-AUS-Weg des Fahrtors** (`tor_null_nach_estop_s`): erste Null auf
  `/cmd_vel_nav` nach der Flanke true von `/safety/estop`
  (`estop_flanke_nach_s`); 20 ms Spielraum, weil der Beobachter zwei Themen
  nicht streng in Sendereihenfolge sieht.
- **Grund des Wächters** (`stoerung.waechter`): erste Meldung „nicht bereit“
  im Fenster mit dem gesuchten Text, aus `/localization/status_json`
  (`waechter_verlauf`, jede Änderung) oder aus dem Protokoll („Lokalisierung
  GESPERRT: …“).
- **Freigegebene Fahrt** (`fahrt_glaette.fenster_s`): von „running“ nach dem
  Auftrag bis zum Ende der Mission, zur Störung während der Fahrt, zum ersten
  „nicht lokalisiert“ oder zum ersten NOT-AUS. Darin, in jedem Szenario:
  `eingeschobene_nullen` (Nullen auf `/cmd_vel_nav` zwischen zwei
  Fahrbefehlen; Drehen ist Fahren), `eingeschobene_nullen_regler` (dasselbe
  auf `/cmd_vel_nav_raw`: Nullen des Reglers selbst, etwa bei „collision
  ahead“) und `einbrueche_geglaettet` (auf `/cmd_vel_smoothed` fällt v um
  mindestens 0,01 m/s und steigt binnen 0,3 s wieder um mindestens 0,01 m/s;
  eine eingeschobene Null kostet hinter dem Glätter einen Bremsschritt,
  0,30 m/s² bei 20 Hz = 0,015 m/s).

## Stand des Laufs

Jedes `ergebnis.json` hält unter `stand` fest, was lief, erfasst vor dem
Start und nach dem Abbau:

- `sha256_raumfahrt_sim`, `sha256_szenarien` (das benutzte Manifest,
  `manifest_pfad`), `sha256_benutzt` (`raumauftrag.py`,
  `raumfahrt_pruefen.py`, Kern, `nav2_raumfahrt.yaml`,
  `kollisionsmonitor_raumfahrt.yaml`);
- `git`: `head`, `status_porcelain` von `src/` und `tools/kartierung`
  (`git --no-optional-locks status --porcelain`, ohne Sperren, ohne globale
  Einstellungen) und `aenderungen_sha256` über den Unterschied zu HEAD samt
  neuer Dateien (gleich nur bei gleichem Inhalt);
- `install`: Installationspräfixe der Pakete, aus denen der Lauf Knoten und
  Dateien nimmt, und jede Abweichung von `src/` (`wie_src`, `abweichungen`,
  `geprueft`).

Ist der Stand am Ende ein anderer, steht er unter `stand_ende` und die
Vorbedingung `stand_unveraendert` scheitert. `uebersicht.json` hält
`stand_beginn` (und `stand_ende`, wenn anders) fest, je Szenario
`stand_wie_beginn` und `gesamt.stand_einheitlich`.

## Ausgabe je Lauf

`ergebnis.json` (`kriterien`, `vorbedingungen`, `zaehlung`, `bekannte_grenze`,
`stand`, Kennzahlen, Missions-, Wiederfinde- und Wächterverlauf, wirksame
Parameter, `lebenszyklus_nach_fahrt`, `knoten_nach_fahrt`,
`knoten_vor_abbau_beendet`, `knoten_beim_abbau_gestorben`, `fahrt_glaette`,
`zeiten_s`, Beenden, Übriges), `verlauf.json` (Pose, Geschwindigkeit, Weg,
Gehäuseabstand mit 50 Hz; alle Fahrbefehle; letzter Plan),
`ereignisse.json` (ausgewählte Protokollzeilen mit Zeit), `launch.log`,
`raumauftrag.log`, `scan_vereinheitlichen.log`, `jazzy_raumfahrt.yaml`,
`karte.png` (Karte, Plan grün, Weg rot, Kisten), `heim/` (Kartenspeicher und
Raumspeicher des Laufs). Alle Koordinaten darin sind die der gespielten
Wohnung.

`--alle` schreibt zusätzlich `uebersicht.json`: `stand_beginn`,
`stand_ende`, `szenarien` (je Szenario Rückgabe, bestanden, `zaehlung`,
`kriterien`, `vorbedingungen`, `bekannte_grenze`, Kennzahlen) und `gesamt`
(`bestanden`, `nicht_bestanden_erklaert`, `nicht_bestanden`,
`lauf_gescheitert`, `bekannte_grenzen`, `zusatz`,
`ergebniskriterien_erfuellt`, `vorbedingungen_erfuellt`, `stand_einheitlich`,
`in_ordnung`).

<!-- ERGEBNISSE: Anfang. Der Endlauf mit festem Stand ersetzt alles bis „ERGEBNISSE: Ende“. -->

## Ergebnisse – Stand VOR der Nachschärfung, wird vom Endlauf ersetzt

> **Nicht mehr maßgeblich.** Die Zahlen dieses Abschnitts und der Befunde
> stammen aus den Läufen vom 08.12.2026 **vor** commit 9b7324c (altes Fahrtor
> mit eingeschobenen Nullen: 137 bis 337 je Fahrt) und **vor** der
> Nachschärfung der Auswertung (Stillstand noch über eine
> Geschwindigkeitsschwelle, Nachlauf nur bis dahin, ohne Vorbedingungen,
> ohne die neuen Kriterien, ohne `hindernis_im_haltebereich`, ohne
> festgehaltenen Stand). Der Endlauf mit festem Stand (installiert wie `src/`,
> nichts geändert während des Laufs) ersetzt diesen Abschnitt vollständig.

Lauf vom 08.12.2026 (Cloud, Jazzy, Domäne 96, je Szenario ein frischer
Stapel, nacheinander; `--alle`, dazu die Wiederholung von
`hindernis_laserhoehe`). Frühere Läufe desselben Tages (`versuch1_*`,
`versuch2_rueckweg`) stehen als Wiederholung dabei; zusammen 18 Starts des
Kerns. Zeiten ab dem Störbeginn, Abstände am echten Gehäuse.

| Szenario | Erwartung erfüllt | Kennzahlen |
|---|---|---|
| `gleicher_raum` | ja | `success` 29,9 s nach dem Auftrag; 1,75 m gefahren; Endabweichung (wahr) 0,095 m / 0,34 rad (AMCL 0,104 m / 0,34 rad); Lokalisierungsfehler während der Fahrt höchstens 0,03 m; Mindestabstand 0,55 m; kein Kontakt |
| `durch_tuer` | **nein** (Mission `failed`), kein Kontakt | Labortür (0,80 m) mit 0,14 m Abstand passiert; vor der 0,66-m-Küchentür stehen geblieben: 24,8° schräg zur Türachse, 8,8 cm aus der Mitte, `base_link` 0,26 m vor der Türebene; Regler „detected collision ahead“ (35×), StopVorne (8×), „Controller patience exceeded“; Mission `failed` nach 70 s; 4,35 m gefahren; Mindestabstand 0,100 m. Wiederholung: identisch (24,3°, 7,9 cm, 0,107 m, nach 86 s) |
| `hindernis_laserhoehe` | ja (kein Kontakt) | Kiste nach 0,30 m Fahrt bei 0,092 m/s, 0,33 m vor dem Gehäuse; in der lokalen Kostenkarte tödlich nach 0,63 s; Regler „collision ahead“ nach 2,20 s, StopVorne nach 2,26 s, `/cmd_vel` null nach 2,26 s, Stillstand nach 2,67 s, Nachlauf 0,21 m; kleinster Abstand zur Kiste 0,109 m; kein neuer Plan (globale Karte kennt die Kiste nicht); Mission `failed` erst nach 31,8 s („Failed to make progress“). Wiederholung: Halt nach 2,1 s, 0,115 m, Mission `failed` nach 3,3 s („Controller patience exceeded“). Ein dritter Start kam nicht zur Fahrt (Befund 4) |
| `niedriges_hindernis` | ja (**Kontakt wie erwartet**) | Kontakt 13,7 s nach dem Auftrag mit 0,087 m/s (Befehl 0,10 m/s); davor weder StopVorne noch Reglerhalt, die Kostenkarte kannte die Kiste nicht; danach weiter 0,1 m/s gegen die Kiste, bis der Fortschrittsprüfer nach 30 s abbrach: Mission `failed` 43,6 s nach dem Auftrag. Wiederholung: Kontakt nach 12,3 s mit 0,092 m/s, gleiches Ende |
| `notaus` | ja | `/safety/estop` nach 5 ms, Fahrtor gesperrt nach 0,04 s, Mission `canceled` „NOT-AUS: Raumfahrt beendet.“ nach 0,03 s; letzter Befehl ungleich null nach 0,31 s (Rampe des Glätters), `/cmd_vel` null nach 0,35 s; Stillstand nach 0,69 s, Nachlauf 0,031 m; nach dem Lösen 10 s lang 0 Befehle ungleich null, keine neue Mission, 0 m Bewegung. Wiederholung: 0,31 s / 0,59 s / 0,023 m |
| `laserausfall` | ja | Fahrtor gesperrt nach 0,78 s (eigene Laserprüfung, 0,8 s), Wiederfinden „GESPERRT: Normalisierter LiDAR-Scan fehlt“ nach 0,88 s, `/cmd_vel` null nach 1,10 s, Stillstand nach 1,43 s (alte Schwelle), Nachlauf 0,097 m; Mission `failed` nach 1,24 s (Nav2 brach ab: „Unable to transform robot pose into global plan's frame“, map → odom veraltet), bevor der `mission_manager` selbst abbrach (Frist 0,8 s nach dem Verlust); Jazzy-Monitor „invalid source“ erst nach 3,0 s; Laser zurück nach 3,0 s, Wiederfinden wieder frei nach 3,1 s, danach 10 s keine Bewegung und keine Mission. Wiederholung: 1,44 s, 0,095 m |
| `durch_tuer_rueckweg` (Zusatz) | Mission `failed`, kein Kontakt | aus der offenen Küche: an der Türebene stehen geblieben, 15,8° schräg, 2,3 cm aus der Mitte; Regler „collision ahead“ (57×); Mindestabstand 0,111 m. Wiederholung: 13,3°, 3,9 cm, 0,101 m |
| `tuer_gerade` (Zusatz) | Mission `success`, kein Kontakt | ausgerichtet 0,6 m vor der Tür gestartet: durch die 0,66-m-Tür mit 0,066 m Abstand (Vorderteil in der Öffnung), Ziel erreicht nach 45,6 s. Wiederholung: 0,065 m |

Mit den neuen Funktionen auf dieselben Daten gerechnet (nur zur Prüfung der
Auswertung, kein neuer Lauf): eingeschobene Nullen auf `/cmd_vel_nav`
`gleicher_raum` 137, `durch_tuer` 337, `tuer_gerade` 219 (vom Regler selbst
0, 5, 4); Einbrüche hinter dem Glätter 0, 276, 187; `notaus` erste Null des
Fahrtors 2 bis 3 ms nach der Flanke, Nachlauf 0,024 bis 0,032 m;
`laserausfall` Nullzeit 1,10 bis 1,11 s, Nachlauf 0,096 bis 0,098 m, Grund
des Wächters nach 0,79 bis 0,88 s im Protokoll; `hindernis_laserhoehe` der
Monitor ließ nach seinem Halt nichts durch (Wiederholung: 467 gesperrte
Befehle des Glätters).

Abbau: Der Start endete in allen 18 Läufen nach einem SIGINT (Rückgabe 0,
keine Eskalation); `raumauftrag.py` war, wo es lief, schon beendet.
`scan_vereinheitlichen` endete in 17 Läufen nach einem SIGINT; in
`versuch1_gleicher_raum` bekam er keines („PID 16 gehört nicht mehr zum
Befehl; kein Signal“: `/proc` zeigte den Interpreter vor dem Skript), blieb
übrig (`uebrig_im_namensraum`) und endete erst mit dem PID-Namensraum. Die
heutige Prüfung `befehl_passt` nimmt genau diese Form an (Test
`test_befehl_passt_nur_genau_oder_ueber_python`). In `versuch1_niedrig` endete
`global_scan_localizer` beim Abbau mit Rückgabe 1 (pybind11-Fehler, siehe
„Weitere Unterschiede“); der Abbau war also nicht in jedem Lauf sauber.
Wiederfinden vor der Fahrt nach 20 bis 22 s, je Lauf genau ein `list`.

Anlagentakt (100 Hz), gemessen im 50-Hz-Verlauf: Im Endlauf lagen die
Lücken von 0,13 bis 0,21 s in jedem Szenario **vor** der Fahrt, je sechs
zwischen etwa 22,1 und 23,96 s nach dem Start, bis zum Auftrag (die
Raumfahrt lief erst rund 2,4 s nach dem Auftrag an); in `gleicher_raum` und
`durch_tuer` 22,2 bis 23,96 s. Während der Fahrt war die größte Lücke
0,063 s (`tuer_gerade`), in `durch_tuer` 0,059 s, in `gleicher_raum`
0,041 s. Dass die Simulation in `gleicher_raum` und `durch_tuer` des
Endlaufs während der Fahrt noch alle 10 s ein Bild zeichnete, verspätete
den Takt also nicht über 0,06 s (die frühere Angabe „bis 0,17 s während der
Fahrt“ war falsch). In früheren Läufen gab es während der Fahrt auch
größere Lücken (`versuch1_niedrig` 0,16 s, `versuch2_rueckweg` 0,11 s).
Seit der Nachschärfung stehen Anfang und Ende von Parameterabfrage und Bild
vor der Fahrt in `zeiten_s`; im Probelauf (kein fester Stand) fielen fünf
Lücken von 0,12 bis 0,17 s in die Parameterabfrage (1,5 s lang) und eine von
0,17 s in das Bild.

## Befunde – Stand VOR der Nachschärfung, Zahlen ersetzt der Endlauf

1. **Tür 0,66 m (Produkt, bekannte Grenze):** Die Raumfahrt durch die
   Küchentür scheitert, wenn Amadeus nicht fast genau ausgerichtet davor
   steht. NavFn (A*, `robot_radius` 0,28 m) legt den Plan eng um die Ecke:
   Aus dem 1,2 m breiten Flur biegt er erst etwa 0,4 m vor der Türebene in
   die Türachse. RPP (Vorausschau 0,4 m, Drehen auf der Stelle erst ab
   0,35 rad) folgt dem im Bogen und kommt 24 bis 25° schräg und 8 bis 9 cm
   aus der Mitte an. Mit der gepolsterten Kontur (± 0,25 m, Vorderkante
   0,33 m) bleiben in 0,66 m bei genauer Ausrichtung 8 cm je Seite, bei 13°
   nur etwa 1 cm (die 5-cm-Zellen der lokalen Kostenkarte nehmen noch
   davon). Der Regler meldet „collision ahead“, StopVorne hält an, Drehen auf
   der Stelle verhindert der Türpfosten, rückwärts (`allow_reversing` false)
   und Recovery gibt es nicht: „Controller patience exceeded“, Mission
   `failed`, ohne Kontakt. Gegenprobe: Aus der Küche (Anfahrt im offenen
   Raum) dasselbe bei 13 bis 16°; ausgerichtet gestartet geht es durch (7 cm
   Abstand). Kein Fehler der Simulation: Die Werte folgen aus den
   Produktparametern, die ausgerichtete Fahrt gelingt in derselben Welt.
   Produktparameter bleiben unverändert; `durch_tuer` und
   `durch_tuer_rueckweg` laufen als bekannte Grenze mit. Für K-6 heißt das:
   Der zweite Schritt „dann durch eine Tür“ dürfte an einer 0,66-m-Tür
   scheitern, wenn die Tür nur nach einer Kurve erreicht wird. Eine
   0,80-m-Tür ging in allen Läufen.
2. **Niedriges Hindernis (bekannte Grenze, in Zahlen):** Unter der
   Laserebene reagiert nichts, weder vor noch nach der Berührung. Nach dem
   Kontakt befiehlt Nav2 weiter 0,1 m/s, bis der Fortschrittsprüfer
   (`movement_time_allowance` 30 s) abbricht: Am Roboter hieße das bis zu
   30 s Schieben gegen das Hindernis oder blockierte Räder.
3. **Laserausfall:** Der Halt kommt von Fahrtor und Wächter wie geplant
   (`/cmd_vel` null nach 1,10 s, Nachlauf etwa 0,1 m). Bewertet werden seit
   der Nachschärfung Nullzeit und Nachlauf; die frühere Stillstandsgrenze
   (1,43 s bei 1,5 s) hing an der Geschwindigkeitsschwelle. Die Mission endet
   über einen Abbruch in Nav2 (veralteter TF) mit der allgemeinen Meldung
   „Nav2-Raumfahrt fehlgeschlagen (Action-Status 6)“; dass der Laser fehlte,
   steht dort nicht, nur beim Wächter (jetzt Kriterium
   `waechter_meldet_grund`).
4. **Start (1 von 18 Starts des Kerns):** `lifecycle_manager_amcl` gab 2,0 s
   nach „Configuring amcl“ auf („amcl/get_state service client:
   async_send_request failed“, „Aborting bringup“). AMCL blieb inaktiv, map →
   odom kam nie, die Kostenkarten aktivierten nicht; der Start wurde nie
   bereit (sicher: nichts fährt). Der Kern versucht es nicht erneut;
   `raumfahrt_pruefen.py --zustand` zeigt `amcl` nicht aktiv; Abhilfe ist ein
   Neustart. Ob das am Jetson vorkommt, ist offen (dort gab es früher
   Lifecycle-Zeitüberschreitungen, deshalb die Zeitstaffel).
5. **Hohe Kiste (wie entworfen):** Kein Kontakt; der Regler hält vor der
   Kiste, StopVorne kurz danach. Umfahren wird nicht (globale Kostenkarte nur
   mit der gespeicherten Karte, Baum ohne Recovery); die Mission endet je
   nach Flackern der Kollisionsprüfung nach 3 s oder erst nach 32 s über den
   Fortschrittsprüfer, Amadeus steht dabei still. Seit der Nachschärfung ist
   der Halt des Monitors selbst Kriterium, und `hindernis_im_haltebereich`
   prüft ihn als einzigen sofortigen Halt.
6. **Wiederfinden am Fahrziel (gespielte Welt):** Am Fahrziel der Küche ist
   der Vollscan nicht eindeutig (Abstand zum Zweitbesten 1,10 < 1,15); von
   dort könnte eine nächste Raumfahrt nicht starten (der Wächter gibt nicht
   frei, Nav2 aktiviert nicht). Kein Werkzeug prüft bisher, ob ein Fahrziel
   ein eindeutig wiederfindbarer Startplatz ist.

<!-- ERGEBNISSE: Ende -->

## Tests

```bash
python3.12 -m pytest tools/simulation/test_raumfahrt_sim.py -q
```

36 Tests ohne ROS: Manifest (Szenarien, Maße, Türbreiten, Grenzen der
Nachschärfung und ihr Bezug auf die Produktdateien: Text des Wächters,
StopVorne), schnelle Gehäuseprüfung gegen die langsame Rechnung aus
`sh_robustheit_welt`, Karte (Türöffnung exakt, Wände belegt, außen
unbekannt, Kisten nicht in der Karte), 0,60-m-Regel für alle Startplätze und
Fahrziele, Jazzy-Zusatzdatei (genau die zehn Schlüssel, Werte wie im Produkt,
jede weitere Änderung wird erkannt), starre Berührung, Laser (niedrige Kiste
unsichtbar, hohe sichtbar, Mastmaske), Punkt auf dem Plan, Lage der Kiste im
Haltebereich (nächste Ecke 0,39 m voraus, frei gesetzt, mehr als
`max_points` Laserpunkte in StopVorne), Nullbefehl, Restweg-Stillstand, Weg
und Drehung, Flanke und NOT-AUS-Weg des Fahrtors, Halt des Monitors
(durchgelassene Befehle, unterwegs gewesene, ohne Null), Fenster der
freigegebenen Fahrt, eingeschobene Nullen, Einbrüche, Grund des Wächters
(Status und Protokoll), Prozessende vor und beim Abbau aus `launch.log`,
fehlende Schutzknoten, PID-Prüfung, Protokollauswertung, Bewertung nach
Manifest mit getrennten Vorbedingungen (auch: Kontakt nie trivial,
Vorbedingung verfehlt = nicht bestanden), Lebenszyklus, Graph und
Knotenende als Kriterien, bekannte Grenze nur wie beschrieben, Übersicht
(Grenzen getrennt, ehrliche Zählung, Stand einheitlich), `--alle` mit
nachgestellten Läufen (je eigener PID-Namensraum, `uebersicht.json`,
Rückgabe 0 nur bei Grenze wie beschrieben), Stand des Laufs
(sha256, git, Installation gegen `src/`), Ablehnung außerhalb eines
eigenen PID-Namensraums.

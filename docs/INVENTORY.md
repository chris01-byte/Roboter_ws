# Inventar

**Hardwarestand:** 17.08.2026 · Erfasst auf dem Jetson (`~/roboter_ws`)
**Softwaredelta:** 27.09.2026 · `feature/parity-reset` enthält den real
bewährten Mehrraum-Scan-/Portalpfad und kanalgetrennte VL53-Recovery; ein
Realversuch erreichte den Rundblick, stoppte danach am gelatchten HWT-Rohstatus
(Details: `docs/WE_PARITY_RESET.md`, aktueller WE-Stand: `docs/wohnungserkundung/STATUS.md`)

**Softwaredelta 01.10.2026 / PR #105:** HWT-Entwicklungsopt-in ergänzt
kompatible Transport-/Daten-/HOLD-Diagnose an bestehenden Status-Topics;
50/300 ms und zwei echte HOLDs je 60 s ausdrücklich profilgebunden.
Metrisches Start-Egress benötigt festen Körperanker und tatsächlichen
reservierten RPP-Sweep. Software geprüft, reale Stufe 3 weiter offen.
[Nachweise und Rückfall](wohnungserkundung/STATUS.md#aktueller-abschluss-hwt-entwicklungsvertrag-und-start-egress-01102026).

**Softwaredelta 03.10.2026 / AP-03:** Gerätefreier echter Nav2-Prüfstand
`tools/simulation/ap03_nav2_closed_loop.py` und getrenntes metrisches
Simulationsprofil ergänzen vorhandene Bewegung/Startprüfung. 68-/80-cm-
Komponentenfälle und autonome erste Beobachtung synthetisch geprüft;
kein neuer Hardware-Reifegrad, keine Jetson-Aktivierung. Einzige aktuelle
WE-Abnahme/Grenzen: [STATUS](wohnungserkundung/STATUS.md).

**Softwaredelta 03.10.2026 / AP-04:** Im vorhandenen Explorer echte metrische
Randproben und endliche aktuelle LiDAR-Sicht; gepinnter Fremdkern geprüft und
nach belegten Gegenfällen die ausdrücklich erlaubte Eigenkorrektur gewählt.
Kandidaten-/Adaptersoftware und echte Nav2-Planbarkeit geprüft, keine neue
Hardware-/Wohnungsreife oder Jetson-Aktivierung. Missionserledigung bleibt
AP-05; aktuelle Nachweise/Grenzen ausschließlich im [STATUS](wohnungserkundung/STATUS.md).

**Softwaredelta 03.10.2026 / AP-05:** Vorhandener Explorer ergänzt belegten
metrischen Beobachtungsfortschritt, begrenzte Wiederbeobachtung und ehrlichen
Abschluss/Teilstand. Bestehende Map-/Sidecar-Persistenz hält Aufgaben und Budgets;
Resume nur mit explizitem Auftrag und aktueller verifizierter Lokalisierung.
ROS-Verbraucherverträge software_geprüft; native App-Quellen angepasst,
Apple-Build/Laufzeit unter WE-M7 offen. Kein neuer Hardware-Reifegrad oder
Jetson-Installwechsel; aktuelle Nachweise/Grenzen ausschließlich im
[STATUS](wohnungserkundung/STATUS.md).

**Softwaredelta 19.11.2026 / KI-Erkundung:** Neue, getrennte
Entwicklungslinie im Ordner `ki_erkundung/` (Entscheidung des
Projektinhabers, MASTERPLAN §10): Eine KI auf dem vorhandenen KI-Rechner soll
die Ziel- und Suchwahl übernehmen. Eigenes Konzept, eigener Status, eigene
Software ohne ROS-Paket; kein bestehendes Paket, Profil oder Werkzeug
geändert, keine Jetson-Wirkung, kein neuer Hardware-Reifegrad. Stand
ausschließlich in [ki_erkundung/STATUS.md](../ki_erkundung/STATUS.md).
Seit 21.11.2026 am Roboter erstmals gelaufen (im Stand, nur Kamera und
LiDAR): Aufnahme, Verbindung zum KI-Rechner und Antwortprüfung arbeiten;
die Vermessung der Öffnungen ist nachgebessert und an echten Aufnahmen noch
nicht bestätigt.

**Softwaredelta 21.11.2026 / Erkunder:** neues Startargument
`initial_scan_only` (`app_mapping.launch.py`, `nav_mapping.launch.py`,
`explore.launch.py`; Vorgabe `false`). Mit `true` macht der Erkunder nur den
Rundblick (360° auf der Stelle) und endet ohne Ziel. Anschlussstelle für
die KI-Linie, vom Projektinhaber freigegeben; ohne das Argument unverändert.
Am Roboter gelaufen am 21.11.2026 (Auftrag KI-1 der KI-Linie: 363,2° in
81,3 s, kein Nav2-Ziel).

**Softwaredelta 21.11.2026 (nachts) / Erkunder:** zweites Startargument
`stage_drive_only` (dieselben drei Startdateien; Vorgabe `false`),
„Etappenfahrt“. Mit `true` wartet der Erkunder auf genau ein Fahrziel auf
`/ki_erkundung/fahrziel_json` und fährt es ohne Nav2 in kurzen geraden,
vom Laser gemessenen Etappen an (neues Modul
`src/explore/explore/stage_drive.py`, sonst vorhandene Bausteine). Ohne
Ziel bewegt sich nichts. Zweite Anschlussstelle für die KI-Linie, vom
Projektinhaber freigegeben; ohne das Argument unverändert. Nur in Tests und
Simulation gelaufen, am Roboter nicht.

**Softwaredelta 22.11.2026 / Fahrtor, Startdateien, Kollisionsmonitor:**
Laborschalter `nahsensoren` (`app_mapping.launch.py`, `nav_mapping.launch.py`;
Vorgabe `true`). Mit `false`: VL53-Knoten startet nicht
(`vl53_near_field.launch.py start_vl53`), neues Profil
`collision_monitor_ohne_nahsensoren.yaml` schaltet beide VL53-Quellen des
Kollisionsmonitors ab, Fahrtorparameter `require_near_field` false gibt nur
die Dreh- und Direktbefehle des Erkunders ohne VL53 frei. Dritte
Anschlussstelle für die KI-Linie, vom Projektinhaber verlangt; ohne das
Argument unverändert. Nur in Tests und Simulation gelaufen.

Reifegrade: **produktiv** = am echten Roboter getestet · **erprobt** = läuft,
aber nicht abschließend abgenommen · **Entwurf** = vorhanden, ungetestet

---

## 1. Umgebung

| | |
|---|---|
| Rechner | Jetson (`p-desktop`), Kernel 5.15.199-tegra |
| Betriebssystem | Ubuntu 22.04.5 LTS |
| ROS | 2 Humble |
| Arbeitskopie | `~/roboter_ws` — **maßgeblich** |
| Zweitkopie | `/media/p/64GB/roboter_ws` (USB-Stick, älterer Stand) |
| Freier Speicher | ~91 GB |

---

## 2. ROS-2-Pakete

| Paket | Zweck | Reifegrad |
|---|---|---|
| `base_hardware` | Antrieb über RS485/Modbus; Encoderpositions-Odometrie H0–H4 real bestanden, H5 offen | **erprobt (Encoder)** |
| `vl53_near_field` | 2× VL53L7CX über CH341A (Treiber gepinnt in `vendor_ch34x_mphsi.repos`, per DKMS kernelupdate-fest), Nahbereichsschutz, `collision_monitor` | **produktiv** (15.08.2026 in realer Nav2-Kette mit frischen Daten überwacht) |
| `robot_bringup` | Startdateien für Roboter, SLAM, Kamera, Handsteuerung und einzelner App-Kartierungsstack; OAK-Entzerrer ohne Exact-Sync | **produktiv** (App-Erkundungsstack real; OAK-Entzerrer motorlos dauergetestet) |
| `amadeus_map_identity` | gemeinsame ROS-unabhängige Zellnormalisierung und Inhaltsidentität validierter Kartenmomentaufnahmen | **Entwurf** (bytegleiche Schnell-/Fallbackpfade, bekannte Digestvektoren und Kartenmanager-/Explorer-Cross-Contracts softwaregeprüft; kein Deployment) |
| `robot_map_manager` | versionierte Kartenablage, Schnittstelle zur App | **produktiv** |
| `semantic_map_manager` | manuelle Raum-Overlays, fest an gespeicherte Kartenfingerprints gebunden | **produktiv** (App-/Jetson-Persistenz und reales Raumziel abgenommen) |
| `robot_description` | URDF/Xacro, Sensor-Frames | erprobt |
| `robot_navigation` | Nav2-Realprofil mit globalem Zwei-Scan-Lokalisierer, fail-closed Missions-Gate, Glättung und VL53-Kollisionskette | **erprobt** (drei Kaltstarts an bestaetigter Pose und anschliessendes Raumziel real bestanden) |
| `robot_interfaces` | eigene Nachrichten (u. a. `NearFieldStatus`) | **produktiv** |
| `safety_monitor` | Sicherheitsüberwachung | erprobt |
| `semantic_perception` | Objekterkennung auf gedrosseltem, komprimiertem OAK-RGB-D-Stream mit frischem Pairing und Endpoint-Watchdog | **erprobt** (33:49-min OAK, 17:31-min Relay und frische positive RTX-3D-Pose; echter Karten-TF offen) |
| `mission_manager` | Auftragsverwaltung; Raumziel standardmäßig simuliert, reale Nav2-Fahrt nur per explizitem Opt-in | **erprobt** (ein beaufsichtigtes Raumziel real erreicht) |
| `bt_orchestrator` | Behavior-Tree-Ablaufsteuerung mit reaktiver Not-Aus-Bedingung und sicherem Subscription-Vorlauf | **erprobt** (in realer Explore-Kette abgenommen) |
| `llm_planner` | Sprachgestützte Auftragsplanung | **erprobt** (Qwen/Ollama→validiertes Missions-JSON live; Ausführung bleibt onboard gegated) |
| `smartphone_gui` | Weboberfläche | erprobt |
| `robot_face` | Gesichtsanzeige | erprobt |
| `explore` | Dreistufige Erkundung: Rundblick, sichere Frontier-Ziele und adaptive Abdeckung aus realer Fahrspur | **produktiv** (88,30 % im historischen Test); Parity-Realversuch am 27.09. erreichte 361,7° Rundblick, danach HWT-Sperre vor Frontierziel; kein neuer Mehrraumnachweis |
| `handeye_calibration` | Kamera-Arm-Kalibrierung | Entwurf |
| `mock_servers` | Testgegenstellen ohne Hardware | erprobt |
| `behaviortree_ros2` | **Submodul** → github.com/BehaviorTree/BehaviorTree.ROS2 (humble) | extern |

---

## 3. Startbefehle

| Zweck | Befehl | Hardware aktiv? |
|---|---|---|
| Kamera allein | `ros2 launch robot_bringup oak.launch.py` | nein |
| SLAM/Kartierung | `ros2 launch robot_bringup slam.launch.py active_drive:=true` | **ja, Motoren bestromt** |
| SLAM ohne Nahbereichsschutz | zusätzlich `safety:=false` | **ja, ohne Notbremse** |
| Lokalisierung | `slam.launch.py delete_db:=false localization:=true start_at_origin:=true` | **ja** |
| Globale LiDAR-Lokalisierung, Preflight | `bash tools/kartierung/start_lidar_lokalisierung.sh /absolut/map.yaml oak:=false` | nein (`dry_run`) |
| Globale LiDAR-Lokalisierung, scharf | `AMADEUS_FAHRFREIGABE=JA bash tools/kartierung/start_lidar_lokalisierung.sh /absolut/map.yaml active_drive:=true oak:=false` | **ja, Motoren bestromt** |
| Automatische LiDAR-Kartierung, Preflight | `bash tools/kartierung/start_automatische_kartierung.sh active_drive:=false enable_auto_explore:=true` | nein (`dry_run`) |
| Automatische LiDAR-Kartierung, scharf | `AMADEUS_FAHRFREIGABE=JA bash tools/kartierung/start_automatische_kartierung.sh active_drive:=true enable_auto_explore:=true` | **ja, autonom fahrend** |
| App-Kartierung, Preflight | `bash tools/kartierung/start_app_erkundung.sh active_drive:=false enable_auto_explore:=true` | nein (`dry_run`) |
| App-Kartierung, scharf | `AMADEUS_FAHRFREIGABE=JA bash tools/kartierung/start_app_erkundung.sh active_drive:=true enable_auto_explore:=true` | **ja, autonom fahrend** |
| Handsteuerung | `ros2 launch robot_bringup teleop_joy.launch.py` | fährt über `cmd_vel_smoothed` |
| Handsteuerung ohne Monitor | zusätzlich `cmd_topic:=/cmd_vel` | **ja, ohne Notbremse** |

Die Befehle mit `active_drive:=true` beschreiben die vorhandenen Launchpfade,
sind aber keine Fahrfreigabe. Im aktuellen Encoderbranch verhindern
`counts=0`, `encoder_expected_segment=0` oder
`encoder_expected_resolution=0` den echten Positionsmodus, bis H2/H3 aus
`docs/ENCODER_ODOMETRIE_FIX.md` bestanden, alle drei Werte bestätigt und die
konkrete Bewegungsphase ausdrücklich freigegeben ist.

Bequemer über die Skripte in `tools/kartierung/` — sie beenden RTAB-Map korrekt
und kontrollieren, ob das Wörterbuch geschrieben wurde.

---

## 4. Werkzeuge

| Datei | Zweck |
|---|---|
| `tools/kartierung/start_slam.sh` / `stop_slam.sh` | SLAM starten; **sauber** beenden mit Wörterbuch-Kontrolle |
| `tools/kartierung/start_automatische_kartierung.sh` | dreistufige SLAM-/Nav2-/Explore-Kette ohne App-Dienste; scharf nur mit zwei Opt-ins |
| `tools/kartierung/start_app_erkundung.sh` | einzelner dreistufiger Kartierungs-, App-, rosbridge- und Kartenmanager-Stack; Doppelstartschutz |
| `tools/kartierung/start_lokalisierung.sh` | Lokalisierungsmodus, wahlweise ohne Vorwissen |
| `tools/kartierung/kartierfahrt.py` | autonome Fahrt, hält selbst vor Hindernissen |
| `tools/kartierung/erkundungsfahrt.py` | Ziele an der Grenze bekannt/unbekannt |
| `tools/kartierung/lokalisierung_kidnapped.py` | **belastbarer** Lokalisierungstest |
| `tools/kartierung/karte_bereinigen.py` | entfernt Strahlartefakte |
| `tools/kartierung/karte_ansehen.py` | rendert Karte mit Maßstabsraster |
| `tools/kartierung/merkmale_messen.py` | Bildmerkmale und Tiefenabdeckung |
| `tools/kartierung/encoder_position_pruefen.py` | strikt read-only: Position, Wortfolge und Counts/Umdrehung bestimmen |
| `docs/82-ftdi-latency.rules` | udev-Regel, senkt FTDI-Latenz 16 ms → 1 ms |

---

## 5. Hardware und Gerätepfade

| Gerät | Pfad / Kennung | Bemerkung |
|---|---|---|
| Antrieb RS485 | `/dev/ttyUSB_BASE` → ttyUSB0 | FTDI FT232, udev-Alias, `latency_timer=1` |
| VL53L7CX (2×) | I²C über CH341A | Busnummer **wechselt**, Node sucht sie selbst |
| OAK-D-S2 | USB, 03e7:2485 | udev-Regel `80-movidius.rules` |
| Controller | `/dev/input/js0` | DualShock über Bluetooth |

**Motorregister** (ESS23-RS, über Modbus FC03 lesen / FC06 schreiben; auf FC04
antwortet der Antrieb **nicht**):

| Register | Bedeutung | Wert |
|---|---|---|
| `0x000A` / `0x000B` | absolute Position high/low (nur lesen, signed 32 Bit) | Wortfolge über `0x0019` |
| `0x000C` | Ist-Drehzahl (nur lesen, signed) | Diagnose |
| `0x0011` | Segment/Subdivision | typ. 1000; nur als Kandidat lesen |
| `0x0019` | 32-Bit-Wortfolge | 0 high-low, 1 low-high |
| `0x0101` | Encoderauflösung, 4 x Linienzahl | typ. 4000; nur als Kandidat lesen |
| `0x001D` | Solldrehzahl, **Vorzeichen = Richtung** | ±3000 |
| `0x001E` / `0x001F` | Beschleunigen / Bremsen [ms] | 2000 / 400 |
| `0x0020` | **Startdrehzahl** | 5 rpm |
| `0x0027` | Kommando | `0x0002` Start, `0x0100` Stop |

---

## 6. Daten außerhalb des Repositories

Diese Daten liegen **bewusst nur lokal** — sie enthalten Wohnungsgeometrie:

| Was | Wo |
|---|---|
| RTAB-Map-Datenbank | `~/.local/share/amadeus/rtabmap.db` (~258 MB) |
| Geprüfte Sicherung | `~/.local/share/amadeus/rtabmap_20260728_lokalisierung_ok.db` |
| Karten-Schnappschüsse | `~/.local/share/amadeus/maps/amadeus/<version>/` |
| Manuelle Raumkarten | `~/.local/share/amadeus/semantic_maps/<fingerprint>/` |
| Protokoll der Lokalisierungsläufe | `~/.local/share/amadeus/lokalisierungstests.log` |

Im Repository liegen nur **synthetische** Testkarten
(`src/robot_navigation/maps/`) — erkennbar daran, dass sie keine unbekannten
Bereiche enthalten.

---

## 7. Weitere Komponenten

| Komponente | Pfad | Reifegrad |
|---|---|---|
| iOS-App „Amadeus" | `ios/Robotersteuerung/` | Raumeditor und Raumwahl am realen ROS-System abgenommen |
| Übergabeprotokolle | `integration/` | Dokumentation |
| KI-Erkundung (getrennte Linie) | `ki_erkundung/` | Entwurf (Konzept v1.3; am 21.11.2026 zweimal im Stand mit Kamera, LiDAR und KI-Rechner gelaufen, noch kein Urteil nach den Kriterien; nichts fährt) |
| Handkartierung in der App | `docs/handkartierung/` | **Seit 24.12.2026 eingefroren (KONZEPT 10.47), mit K-7 als letztem Softwarestand (10.48; am Jetson noch K-6x).** Entwurf (Konzept 0.20 vom 10.12.2026); gebaut: Karte ansehen ohne Antrieb (`karte_ansehen.launch.py`, `app_dienste.launch.py`, `tools/kartierung/start_karte_ansehen.sh`), hier und am Jetson unter Humble geprüft (K-2a); Kartiersitzung gebaut (`kartiersitzung.launch.py`, `slam_toolbox_handkartierung.yaml` 3 cm, `tools/kartierung/start_kartiersitzung.sh`, `kartiersitzung.py`), hier mit gespielten Geräten und echtem `slam_toolbox` geprüft, am Jetson ohne Antrieb geprüft (K-2b); Knopf „Wohnung kartografieren“ gebaut (`app_betrieb.launch.py`, `tools/kartierung/kartierdienst.py`, begrenzte App-Verbindung, Bereich in der App), am Jetson und mit dem iPhone ohne Antrieb geprüft (K-2c); die ganze Wohnung am 07.12.2026 mit dem Knopf von Hand kartiert, sechs Räume (K-3); Wiederfinden messen ohne Antrieb gebaut (`wiederfinden_messen.launch.py`, `tools/kartierung/wiederfinden_messen.py`), am Jetson gemessen (K-6a: 8 von 12 Stellen eindeutig, nie im falschen Raum); Raumfahrt ohne Nahbereichssensoren gebaut (`raumfahrt.launch.py`, `raumfahrt_basis.launch.py`, `raumfahrt_kern.launch.py`, `nav2_raumfahrt.yaml`, `kollisionsmonitor_raumfahrt.yaml`, `tools/kartierung/start_raumfahrt.sh`, `raumfahrt_pruefen.py`, `raumauftrag.py`; in der App Punkt, Fahrziele, „Hinfahren“, NOT-AUS), hier mit dem echten Start in der Simulation geprüft (`tools/simulation/raumfahrt_sim.py`), am Jetson ohne Antrieb geprüft (K-6b: Kette bestätigt, Fahrziele kamen in der App nicht an; App mit Kartenleiste nachgebessert, K-6b2 ohne Antrieb bestanden); am 10.12.2026 erste Raumfahrten mit Antrieb im Labor (K-6c: dreimal zum Fahrziel, NOT-AUS hielt; Kriechtempo wegen 2000 ms Anfahrzeit), danach mit 100 ms bis 0,10 m/s durch die Labortür in den Flur ohne Berührung, vor der Garderobe stehen geblieben (K-6d); Umfahren mit dem Laser gebaut (Schritt a: Laser im Planer, `navigate_to_pose_raumfahrt.xml` mit Neuplanen und Warten bei versperrtem Weg), in der Simulation geprüft; am Roboter (K-6e) fast nur Drehen auf der Stelle, im Flur nicht angekommen, Ursache wird gemessen (Messwerkzeug `tools/kartierung/raumfahrt_messung.py`: nur lesender Aufzeichner und Auswertung nur mit Zahlen, in der Simulation geprüft; Messfahrt K-6f am 11.12.2026: Drehen ohne Neuplanen; K-6g: Verdacht Richtungswechsel im Antrieb; K-6h: Verdacht widerlegt; K-6i: zwei Ursachen gemessen, träger Antrieb und Drehgrenze des Reglers; K-6j mit Drehgrenze 20,0 und Bremszeit 100 ms nur für die Raumfahrt am 11.12.2026 gefahren: Kreiseln behoben, erstmals selbst durch die ganze Wohnung und die 66-cm-Küchentür; offen: Hängenbleiben an der Küchentür, unbemerktes Versetzen von Hand, „kein Weg“) |
| Prüfplan | `Roboter_Pruefplan.md`, `pruefplan_jetson.sh` | produktiv genutzt |

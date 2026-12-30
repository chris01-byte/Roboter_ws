# semantic_perception — Open-Vocabulary-Wahrnehmung (WP-5, Baustein B)

Erkennt Objekte per **Text-Anfrage** ("finde die Tasse") **ohne Neutraining** und liefert
ihre 3D-Pose über den **bestehenden** Service `GetObjectPose`. Dadurch bleibt der
Behavior-Tree **unverändert**. Optional publiziert der Node ausschließlich einen
getrennten Wahrnehmungs-Diagnosekatalog; er füllt den Missionskatalog nicht.

> Läuft **offboard** (RTX-3090-Server) oder perspektivisch auf der **OAK-NPU**.
> Ersetzt/ergänzt das `object_world_model` aus der Gesamtdoku.

## Schnittstellen

| Rolle | Name | Typ |
|---|---|---|
| Service | `<service_name>` (`/world_model/get_object_pose`) | `robot_interfaces/GetObjectPose` |
| Subscribe | `/oak/semantic/rgb/compressed` | `sensor_msgs/CompressedImage` (JPEG) |
| Subscribe | `/oak/semantic/depth/compressed` | `sensor_msgs/CompressedImage` (verlustfreies 16UC1-PNG) |
| Subscribe | `/oak/semantic/camera_info` | `sensor_msgs/CameraInfo` |
| Publish (opt) | `<catalog_topic>` (`/semantic/perception_catalog_json`) | `std_msgs/String` |
| TF | `<camera_frame>` → `<global_frame>` | für 3D-Projektion |

## Modell-Backend

| `model_backend` | Verhalten |
|---|---|
| `stub` (Standard) | Simulierte Erkennung – feste Pose für bekannte `class_queries`. Für den Trockentest. |
| `yoloworld` | **Implementiert**: YOLO-World (open-vocabulary) via `ultralytics` + 3D-Projektion aus Tiefe. |
| `grounding` | **Implementiert (S-2)**: Grounding-DINO-Familie über `transformers`, Vorgabe `model_id: iSEE-Laboratory/llmdet_base`. In S-1 als Sucher gemessen (`ki_sehen/STATUS.md`). Ein Lauf je Bild für das ganze Vokabular. |
| `owlvit` | Platzhalter (OWL-ViT / NanoOWL) – in `_detect_with_model()` analog einhängen. |

### YOLO-World aktivieren
```bash
pip install ultralytics          # auf dem Server (RTX 3090)
```
Dann in `config/semantic_perception_params.yaml`:
```yaml
model_backend: "yoloworld"
model_path: "yolov8s-worldv2.pt"   # wird beim ersten Lauf geladen
compressed_input: true
rgb_topic: "/oak/semantic/rgb/compressed"
depth_topic: "/oak/semantic/depth/compressed"
camera_info_topic: "/oak/semantic/camera_info"
```
Ablauf: RGB-Bild → YOLO-World mit dem Text-Query → beste 2D-Box → Tiefe an der Box-Mitte
+ Kamera-Intrinsics → 3D-Punkt → TF in den `map`-Frame. Fehlt eine Voraussetzung
(Bibliothek/Bild/Tiefe/Intrinsics/TF), meldet der Node fail-closed `found: false`.
Eine simulierte Pose wird ausschließlich mit dem ausdrücklich konfigurierten
`model_backend: "stub"` erzeugt; ein reales Backend fällt niemals auf den Stub zurück.
Die App- und Servicebegriffe aus `class_queries` bleiben deutsch. Die parallel
konfigurierten `model_class_prompts` bilden sie positionsgleich auf robuste
englische YOLO-World-/CLIP-Prompts ab, zum Beispiel `Tasse` auf `cup`. Dieses
Modellvokabular wird vor dem ersten CUDA-Lauf einmalig gesetzt. Antworten werden
danach anhand des zugeordneten tatsächlichen Modell-Prompts gefiltert; unbekannte
Serviceanfragen oder eine mehrdeutige Prompt-Konfiguration liefern keinen Treffer
beziehungsweise verhindern den Node-Start.

### Grounding-Backend und Tiefe über die Fläche (Stufe S-2)

```yaml
model_backend: "grounding"
model_id: "iSEE-Laboratory/llmdet_base"   # Gewichte aus dem Zwischenspeicher von Hugging Face
confidence_threshold: 0.34                # gilt nur mit genau dieser Wortliste (S-1)
text_threshold: 0.25
depth_mode: "flaeche"                     # "mitte" = bisher: Tiefe am Mittelpunkt der Box
depth_area_fraction: 0.5                  # innere Hälfte der Box
depth_percentile: 25.0                    # nahe Seite des Gegenstands
```

`model_class_prompts` darf mehrere Wörter je Klasse mit `|` verbinden
(`"cup|mug"` für `Tasse`). Ein Wort darf nur in einer Klasse stehen. Das
Vokabular für das Modell ist die Liste aller Wörter in dieser Reihenfolge.

Mit `depth_mode: flaeche` kommt die Tiefe nicht mehr aus einem einzigen Pixel,
sondern aus dem 25-%-Perzentil aller gültigen Tiefen im inneren Teil der Box.
So trifft eine Tasse mit Henkel oder Lücke in der Mitte nicht die Wand
dahinter. Ohne gültige Tiefe in der Fläche bleibt es bei `found: false`.

Für den Test im Stand gibt es eine eigene Datei,
[config/semantic_perception_s2_params.yaml](config/semantic_perception_s2_params.yaml):
zweite Instanz `ki_sehen_sucher`, eigener Dienst `/ki_sehen/get_object_pose`,
Ort in `base_link`, kein Katalog. Der Dienst `amadeus-ki` und seine
Parameterdatei bleiben unverändert (YOLO-World, Tiefe an der Mitte). Ablauf:
`ki_sehen/AUFTRAG_S2.md`.

**Funde auf der Karte (S-3b, `find_log`).** Als zweite Parameterdatei dazu:
[config/semantic_perception_karte_params.yaml](config/semantic_perception_karte_params.yaml).
Statt des einfachen Gedaechtnisses fuehrt der Knoten dann ein Fundbuch (`fundbuch.py`):
Gegenstand, Ort auf der Karte, Raum und Zeit, abgelegt je Karte in `find_log_directory`.
Es zaehlt nur, was er im Stand sieht, waehrend `/localization/status_json` den Standort als
sicher meldet; Raeume kommen aus `/semantic_map/status_json`. Ausgabe auf
`/ki_sehen/funde_json`, der Dienst antwortet mit dem juengsten Fund. Braucht
`listen_on_demand`, damit die Kamera in der Fahrt schweigt. Regeln und Gruende:
`ki_sehen/KONZEPT.md`, Abschnitt 17.

## OAK-Transport zum KI-Server

`robot_bringup/oak.launch.py` startet auf dem Jetson standardmaessig den
`semantic_stream_relay`. Er liest die OAK-Rohbilder ausschliesslich lokal mit
Best-Effort/KEEP_LAST(1), gleicht RGB und Tiefe in einem kleinen begrenzten
Zeitstempelpuffer ab und sendet nur 2 Hz komprimiert zum Server. Das Tiefen-PNG
bleibt 16 Bit und damit fuer die 3D-Projektion verlustfrei. Der Server darf
`/oak/rgb/image_raw`, `/oak/rgb/image_rect` oder `/oak/stereo/image_raw` nicht
direkt abonnieren; solche Offboard-Abonnenten erzeugten im A/B-Test Rueckstau
bis in `image_proc` und liessen RGB unter 1 Hz fallen.

**Neben der Fahrsoftware reicht dieser Weg nicht (S-3a, 27.12.2026).** Der Relay
empfaengt rohe Bilder (691 kB) ueber UDP, `net.core.rmem_max` ist auf dem Jetson
212 kB. Unter Last kam fast kein Bild mehr an. Der Sucher der Linie `ki_sehen`
liest darum direkt die Bilder, die der Treiber selbst verkleinert
(`/oak/rgb/image_raw/compressed`, `/oak/stereo/image_raw/compressed` als
16-Bit-PNG; Profil `ki_sehen/kamera/oak_sehen.yaml`).

**Langsames WLAN (S-3a Teil 2, 27.12.2026).** Der Treiber verschickt jedes Bild in
dem Faden, der die Kamera ausliest. Ist das WLAN langsamer als die Kamera, stauen
sich davor bis zu etwa 28 Bilder, und die Tiefe kommt Sekunden nach der Farbe.
Dagegen drei Schalter des Knotens, Vorgabe aus, an in
`semantic_perception_s2_params.yaml`:

| Parameter | Wirkung |
|---|---|
| `listen_on_demand` | Bilder nur abonnieren, solange jemand den Dienst fragt (danach noch `listen_hold_s`, 10 s). Kommen sie mehr als `listen_max_lag_s` (2 s) spaeter als am Anfang, 2 s weghoeren: Ohne Zuhoerer verschickt der Treiber nichts, der Stau ist leer. Regeln und Zahlen: `zuhoeren.py`, `test_zuhoeren.py` |
| `reliable_images` | verlorene Pakete eines Bildes nachfordern; sonst verdirbt eines das ganze Bild |
| `max_input_age_s`, `input_pair_queue_size` | so lange und so viele Bilder aufheben, bis Farbe und Tiefe zusammenpassen |

**Tiefe und Farbe muessen aus derselben Sicht kommen.** Die OAK rechnet die Tiefe
fuer die Kamera, die `stereo.i_board_socket_id` nennt: 0 ist die Farbkamera, 2 die
rechte Seitenkamera. Der Relay gibt die Tiefe zusammen mit der CameraInfo der
Farbkamera weiter, also muss dort 0 stehen. Sind die Rahmen verschieden, meldet
der Knoten einen Fehler und berechnet keinen Ort (27.12.2026; in
`oak_params.yaml` und `oak_params_slam.yaml` steht noch 2).

DepthAIs geraeteinterne Pipeline-Synchronisierung bleibt bewusst aus: Sie
reduzierte den Mittelwert zwar, erzeugte im Realtest aber wiederholt bis zu
10 s lange RGB-Luecken. Stattdessen haelt der Relay hoechstens 80 lokale
Frames beziehungsweise 2 s vor und ordnet die spaeter eintreffende Tiefe ueber
den originalen Quellzeitstempel dem passenden RGB-Bild zu.

Die RGB-Entzerrung laeuft als eigener `robot_bringup/oak_rectifier`-Prozess.
Der DepthAI-Unterlaunch bekommt absichtlich `rectify_rgb=false`, damit kein
Rectifier im single-threaded OAK-Komponentencontainer laeuft. Der Standard-
`image_proc`-CameraSubscriber verlor im A/B-Dauertest spaeter ebenfalls nur
seine RGB-Zustellung, waehrend dasselbe Rohbild-Topic weiter 10,0 Hz lieferte.
Der eigene Node liest Bild und CameraInfo deshalb unabhaengig mit
Best-Effort/KEEP_LAST(1) und verwendet die jeweils letzte gueltige Kalibrierung.
Er verweigert abweichende Bild-/Kalibrierungsaufloesungen fail-closed.
`/oak/rgb/image_rect` bleibt fuer RTAB-Map unveraendert erhalten; sein Zustand
steht zusaetzlich unter `/oak/rgb/rectifier_status_json`. Ein ueber 3 s stiller
lokaler Bildeingang wird wie beim Relay durch einen begrenzten, im Status
gezaehlten Neuaufbau genau dieser Subscription geheilt.

Der Status ist unter `/oak/semantic/stream_status_json` sichtbar. Fuer einen
bewussten lokalen Kameratest ohne Relay:

Bleibt trotz laufendem OAK-Publisher nur ein lokaler RGB- oder Tiefen-Endpunkt
laenger als 3 s still, baut der Relay ausschliesslich diese Best-Effort-
Subscription neu auf. Alte Bilder bleiben durch die 2-s-Frischegrenze gesperrt;
`subscription_restarts` im Status macht jede Selbstheilung sichtbar.

```bash
ros2 launch robot_bringup oak.launch.py semantic_relay:=false
```

## Start & Test

```bash
ros2 launch semantic_perception semantic_perception.launch.py
```
Objekt abfragen (Stub liefert eine Pose für bekannte Objekte):
```bash
ros2 service call /world_model/get_object_pose robot_interfaces/srv/GetObjectPose \
  "{class_name: 'Tasse'}"
```
Dynamischen Wahrnehmungskatalog beobachten:
```bash
ros2 topic echo /semantic/perception_catalog_json
```

Der kanonische Raumkatalog `/semantic/catalog_json` wird vom
`semantic_map_manager` publiziert. `semantic_perception` verwendet bewusst ein
eigenes Diagnose-Topic, damit fluechtige beziehungsweise simulierte
Objekterkennung keine manuell bestaetigten Raeume ueberschreibt.

## Parameter

Alle in [config/semantic_perception_params.yaml](config/semantic_perception_params.yaml)
(mit Index). `class_queries`/`known_rooms` betreffen nur Wahrnehmung und das getrennte
Diagnose-Topic; `service_name` entspricht dem, was der Behavior-Tree aufruft
(`bt_params.yaml`).

## Grenzen / offen

- Die positive OAK-3D-Projektion ist mit einem motorlosen Test-TF abgenommen.
  Eine positive Pose im echten `map`-Frame bleibt an die separat bestaetigte
  Roboterlokalisierung gebunden. Ohne diesen TF antwortet das reale Backend
  absichtlich `found: false`.
- `cv_bridge`, OpenCV und `ultralytics` müssen installiert sein;
  Tiefe/CameraInfo müssen zur Kamera passen.
- Die Abnahme lief mit 640 x 360. Ein dauerhaftes hochaufloesendes
  Semantikprofil braucht eine eigene Messung von WLAN-Datenrate, Latenz und
  GPU-Last; das 320-x-180-Navigationsprofil bleibt davon getrennt.
- Für `owlvit`/NanoOWL analog `_detect_with_model()` erweitern.
- Der Transport bleibt auf 640 x 360 und 2 Hz begrenzt. Das ist das volle
  Kamerabild, nicht ein asymmetrischer Ausschnitt; hoehere Pixelaufloesung ist
  eine getrennte, noch nicht freigegebene Lastmessung.

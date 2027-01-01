#!/usr/bin/env python3
# ============================================================================
#  semantic_perception_node.py  -  Open-Vocabulary-Wahrnehmung (WP-5 Baustein B)
#  ---------------------------------------------------------------------------
#  ZWECK:
#    Erkennt Objekte per TEXT-Anfrage ("finde die Tasse") ohne Neutraining und
#    liefert ihre 3D-Pose ueber den BESTEHENDEN Service GetObjectPose. Damit
#    bleibt der Behavior-Tree UNVERAENDERT - er ruft weiter get_object_pose auf.
#    Optional publiziert der Node einen getrennten Wahrnehmungs-Diagnosekatalog;
#    er darf den manuellen Raumkatalog nicht ueberschreiben.
#
#  ARCHITEKTUR:
#    - Kann OFFBOARD (RTX-3090-Server) oder perspektivisch auf der OAK-NPU laufen.
#    - Ersetzt/ergaenzt das object_world_model aus der Gesamtdoku.
#
#  MODELL-BACKEND (Parameter model_backend):
#    "stub"      -> simulierte Erkennung fuer den Trockentest (Standard).
#    "yoloworld" -> YOLO-World (open-vocabulary) via ultralytics, IMPLEMENTIERT.
#    "grounding" -> LLMDet / Grounding DINO via transformers (model_id), seit
#                   Stufe S-2 der Linie ki_sehen. In S-1 erfuellte llmdet_base
#                   allein alle Kriterien (ki_sehen/STATUS.md, 21.12.2026).
#    "owlvit"    -> Platzhalter fuer OWL-ViT / NanoOWL; meldet keine Treffer.
#    yoloworld benoetigt: pip install ultralytics + RGB/Depth/CameraInfo-Topics.
#    grounding benoetigt: pip install transformers + dieselben Topics.
#
#  WORTGRUPPEN: model_class_prompts darf je Klasse mehrere Suchwoerter haben,
#    "cup|mug". Alle Woerter zusammen sind das Vokabular des Modells.
#  TIEFE: depth_mode "mitte" (bisher) nimmt das Pixel in der Rahmenmitte,
#    "flaeche" ein niedriges Perzentil im inneren Teil des Rahmens.
#    WICHTIG: Nur das explizite Backend "stub" darf simulierte Posen liefern.
#
#  SCHNITTSTELLEN:
#    Service : <service_name> (Standard /world_model/get_object_pose)  GetObjectPose
#    Subscribe: komprimiertes RGB, 16-Bit-Tiefen-PNG und CameraInfo
#    Publish : <catalog_topic> (std_msgs/String)  dynamischer Katalog (optional)
#    TF      : <camera_frame> -> <global_frame>    [fuer echte 3D-Projektion]
#    Nur mit find_log (S-3b, fundbuch.py):
#    Subscribe: /localization/status_json, /semantic_map/status_json
#    Publish : /ki_sehen/funde_json (std_msgs/String)  Funde mit Raum und Zeit
#
#  ALLE PARAMETER -> config/semantic_perception_params.yaml.
# ============================================================================

from collections import deque
import json
import time
from typing import Optional, Tuple

import rclpy
from rclpy.node import Node
from rclpy.duration import Duration
from rclpy.time import Time
from rclpy.qos import (
    QoSHistoryPolicy,
    QoSProfile,
    QoSDurabilityPolicy,
    QoSReliabilityPolicy,
)

from sensor_msgs.msg import CameraInfo, CompressedImage, Image
from geometry_msgs.msg import PoseStamped, PointStamped
from std_msgs.msg import Empty, String
from robot_interfaces.srv import GetObjectPose

import tf2_ros
import tf2_geometry_msgs  # noqa: F401  (registriert do_transform fuer PointStamped)

from .erkennung import (
    GroundingErkenner,
    alle_treffer,
    baue_prompt_map,
    bester_treffer,
    flaechen_tiefe,
    vokabular,
)
from .fundbuch import Fundbuch, Standort, raeume_lesen, zur_mitte
from .stream_codec import (
    decode_depth_png,
    decode_rgb_jpeg,
    select_freshest_pair,
    stamp_seconds,
)
from .zuhoeren import Abruf, Zuhoeren


DEFAULT_CLASS_QUERIES = [
    'Tasse', 'Flasche', 'Fernbedienung', 'Werkzeug', 'Schluessel']
DEFAULT_MODEL_CLASS_PROMPTS = [
    'cup', 'bottle', 'remote control', 'tool', 'key']
MODELL_BACKENDS = ('yoloworld', 'grounding')
BEWEGT = 'Amadeus bewegt sich'
TIEFEN_ARTEN = ('mitte', 'flaeche')


class SemanticPerception(Node):
    def __init__(self):
        super().__init__('semantic_perception')

        # -------------------------------------------------------------------
        #  Parameter
        # -------------------------------------------------------------------
        self._backend        = self.declare_parameter('model_backend', 'stub').value
        self._service_name   = self.declare_parameter('service_name', '/world_model/get_object_pose').value
        # [KORRIGIERT 27.07.2026] Defaults auf die real vom depthai_ros_driver
        # gelieferten Namen. Frueher '/oak/rgb' bzw. camera_rgb_optical_frame -
        # beides existiert im Betrieb nicht.
        self._compressed_input = bool(self.declare_parameter(
            'compressed_input', True).value)
        self._rgb_topic      = self.declare_parameter(
            'rgb_topic', '/oak/semantic/rgb/compressed').value
        self._global_frame   = self.declare_parameter('global_frame', 'map').value
        self._camera_frame   = self.declare_parameter('camera_frame', 'oak_rgb_camera_optical_frame').value
        self._conf_threshold = float(self.declare_parameter('confidence_threshold', 0.35).value)
        self._class_queries  = list(self.declare_parameter(
            'class_queries', DEFAULT_CLASS_QUERIES).value)
        self._model_class_prompts = list(self.declare_parameter(
            'model_class_prompts', DEFAULT_MODEL_CLASS_PROMPTS).value)
        self._model_prompt_by_class = self._build_model_prompt_map(
            self._class_queries, self._model_class_prompts)
        self._model_vocabulary = vokabular(self._model_class_prompts)
        self._publish_catalog = bool(self.declare_parameter('publish_catalog', True).value)
        self._catalog_topic = self.declare_parameter(
            'catalog_topic', '/semantic/perception_catalog_json').value
        self._catalog_period  = float(self.declare_parameter('catalog_period_s', 5.0).value)
        self._known_rooms     = list(self.declare_parameter(
            'known_rooms', ['Wohnzimmer', 'Kueche', 'Flur']).value)
        self._stub_position   = list(self.declare_parameter('stub_position', [1.0, 0.0, 0.5]).value)
        self._stub_confidence = float(self.declare_parameter('stub_confidence', 0.8).value)
        # --- Echtes Modell (YOLO-World) + 3D-Projektion ---
        self._depth_topic     = self.declare_parameter(
            'depth_topic', '/oak/semantic/depth/compressed').value
        self._caminfo_topic   = self.declare_parameter(
            'camera_info_topic', '/oak/semantic/camera_info').value
        self._model_path      = self.declare_parameter('model_path', 'yolov8s-worldv2.pt').value
        # --- Backend 'grounding' (LLMDet / Grounding DINO, transformers) ---
        self._model_id        = self.declare_parameter(
            'model_id', 'iSEE-Laboratory/llmdet_base').value
        self._text_threshold  = float(self.declare_parameter('text_threshold', 0.25).value)
        # --- Tiefe des Gegenstands ---
        self._depth_mode      = str(self.declare_parameter('depth_mode', 'mitte').value)
        self._depth_area_fraction = float(self.declare_parameter(
            'depth_area_fraction', 0.5).value)
        self._depth_percentile = float(self.declare_parameter('depth_percentile', 25.0).value)
        if self._depth_mode not in TIEFEN_ARTEN:
            raise ValueError(f"depth_mode muss eines von {TIEFEN_ARTEN} sein")
        if not 0.0 < self._depth_area_fraction <= 1.0 or not 0.0 <= self._depth_percentile <= 100.0:
            raise ValueError('depth_area_fraction oder depth_percentile ausserhalb des Bereichs')
        self._depth_scale     = float(self.declare_parameter('depth_scale', 0.001).value)  # mm -> m
        self._max_input_age_s = float(self.declare_parameter(
            'max_input_age_s', 2.0).value)
        self._max_rgb_depth_skew_s = float(self.declare_parameter(
            'max_rgb_depth_skew_s', 0.20).value)
        self._input_pair_queue_size = int(self.declare_parameter(
            'input_pair_queue_size', 10).value)
        if self._max_input_age_s <= 0.0 or self._max_rgb_depth_skew_s < 0.0:
            raise ValueError('Zeitgrenzen der Wahrnehmung sind ungueltig')
        if not 2 <= self._input_pair_queue_size <= 120:
            raise ValueError('input_pair_queue_size muss zwischen 2 und 120 liegen')
        # --- Nur zuhoeren, solange jemand sucht (zuhoeren.py, seit S-3a) ---
        # False: Bilder dauernd abonniert, wie bisher. True: Erst eine Anfrage
        # an den Dienst schaltet den Bildstrom ein.
        self._zuhoeren: Optional[Zuhoeren] = None
        if bool(self.declare_parameter('listen_on_demand', False).value):
            halten_s = float(self.declare_parameter('listen_hold_s', 10.0).value)
            self._zuhoeren = Zuhoeren(
                halten_s=halten_s, verzug_s=float(self.declare_parameter('listen_max_lag_s', 2.0).value))
            # Nicht leer: Bilder nicht vom Treiber, sondern einzeln auf Abruf
            # (bilder_auf_abruf.py auf dem Rechner der Kamera, seit S-3).
            self._abruf_thema = str(self.declare_parameter('image_request_topic', '').value)
            if self._abruf_thema:
                self._zuhoeren = Abruf(halten_s=halten_s)
        # --- Fundbuch auf der Karte (fundbuch.py, seit S-3b) ---
        # False: Gedaechtnis wie bisher. True: Nur was im Stand und bei sicherem
        # Standort gesehen wurde, wird mit Raum und Zeit gemerkt und abgelegt.
        self._fundbuch: Optional[Fundbuch] = None
        if bool(self.declare_parameter('find_log', False).value):
            if self._global_frame == 'base_link' or self._backend == 'stub':
                raise ValueError('find_log braucht ein echtes Modell und global_frame map')
            if self._zuhoeren is None:
                raise ValueError('find_log braucht listen_on_demand, sonst sendet die Kamera auch in der Fahrt')
            # base_link liegt auf der Karte bei z = 0, am Roboter aber hoeher.
            self._fundbuch = Fundbuch(
                self.declare_parameter('find_log_directory', '~/.local/share/amadeus/funde').value,
                boden_z=-float(self.declare_parameter('robot_frame_height_m', 0.0).value))
            self._standort = Standort()
            self._robot_frame = self.declare_parameter('robot_frame', 'base_link').value
            self._fund_meldung = None       # zuletzt gemeldeter Inhalt
            self._fund_neu = True           # die Raeume haben sich geaendert
            self._fund_gewarnt = -60.0
            self._fund_bilder = 0           # so viele Bilder hat er ausgewertet
            self._fund_erkannt = {}         # auf so vielen davon war der Gegenstand, auch ohne brauchbaren Ort
            self._fund_lage = None          # Ort des Roboters, solange er steht
        # --- Objekt-Gedaechtnis / semantische Karte (Befund K2) ---
        # Ein Hintergrund-Scan erkennt laufend und merkt sich Objekte im map-Frame.
        # So findet get_object_pose ein Objekt auch, wenn es GERADE nicht im Bild
        # ist (z.B. nach dem Erkunden) - GetObjectPose ist als Weltmodell definiert.
        self._scan_period_s = float(self.declare_parameter('scan_period_s', 2.0).value)
        self._memory_ttl_s  = float(self.declare_parameter('memory_ttl_s', 0.0).value)  # 0 = nie verfallen
        self._live_fallback = bool(self.declare_parameter('live_fallback', True).value)

        # -------------------------------------------------------------------
        #  Laufzeit-Zustand
        # -------------------------------------------------------------------
        self._last_image: Optional[Image] = None
        self._last_depth: Optional[Image] = None
        self._camera_info: Optional[CameraInfo] = None
        self._last_image_received_s = 0.0
        self._last_depth_received_s = 0.0
        self._image_frames = deque(maxlen=self._input_pair_queue_size)
        self._depth_frames = deque(maxlen=self._input_pair_queue_size)
        self._model = None            # lazy geladenes YOLO-World-Modell
        self._model_failed = False    # True, wenn Laden fehlschlug (kein Retry-Spam)
        # Objekt-Gedaechtnis: name.lower() -> {'name', 'pose'(map), 'conf', 'stamp'}
        self._memory = {}

        # TF fuer die 3D-Projektion (Kamera -> map) bei echten Modellen.
        self._tf_buffer = tf2_ros.Buffer()
        self._tf_listener = tf2_ros.TransformListener(self._tf_buffer, self)

        # -------------------------------------------------------------------
        #  ROS-Schnittstellen
        # -------------------------------------------------------------------
        sensor_qos = QoSProfile(
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            durability=QoSDurabilityPolicy.VOLATILE,
        )
        self._sensor_qos = self._bild_qos = sensor_qos
        if bool(self.declare_parameter('reliable_images', False).value):
            # Verlorene Stuecke eines Bildes nachfordern. Ohne das verdirbt ein
            # einziges verlorenes Paket das ganze Bild (Tiefe: etwa 110 Pakete).
            # Die winzigen Kenndaten nicht: So passen sie zu jeder Kamera.
            self._bild_qos = QoSProfile(
                history=QoSHistoryPolicy.KEEP_LAST, depth=1,
                reliability=QoSReliabilityPolicy.RELIABLE,
                durability=QoSDurabilityPolicy.VOLATILE)
        self._bild_abos = []
        if self._zuhoeren is None:
            self._bilder_abonnieren()
        else:
            if self._abruf_thema:
                self._abruf_pub = self.create_publisher(Empty, self._abruf_thema, QoSProfile(
                    depth=1, reliability=QoSReliabilityPolicy.RELIABLE, durability=QoSDurabilityPolicy.VOLATILE))
                self._bilder_abonnieren()       # dauerhaft; es kommt nur, was er anfordert
            self.create_timer(0.2, self._zuhoer_takt)
            # Das Modell gleich laden, nicht erst bei der ersten Suche.
            self._vorladen = self.create_timer(0.1, self._modell_vorladen)
        self._service = self.create_service(
            GetObjectPose, self._service_name, self._on_get_object_pose)
        if self._fundbuch is not None:
            fest = QoSProfile(depth=1)
            fest.reliability = QoSReliabilityPolicy.RELIABLE
            fest.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
            self._funde_pub = self.create_publisher(String, self.declare_parameter(
                'find_log_topic', '/ki_sehen/funde_json').value, fest)
            self.create_subscription(String, self.declare_parameter(
                'localization_status_topic', '/localization/status_json').value,
                self._on_standort, fest)
            self.create_subscription(String, self.declare_parameter(
                'semantic_map_status_topic', '/semantic_map/status_json').value, self._on_raeume, fest)

        # Hintergrund-Scan fuellt das Objekt-Gedaechtnis (K2).
        self.create_timer(self._scan_period_s, (
            self._scan_cb if self._fundbuch is None else self._karten_scan))

        if self._publish_catalog:
            latched = QoSProfile(depth=1)
            latched.reliability = QoSReliabilityPolicy.RELIABLE
            latched.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
            self._catalog_pub = self.create_publisher(String, self._catalog_topic, latched)
            self.create_timer(self._catalog_period, self._publish_catalog_cb)

        self.get_logger().info(
            f"semantic_perception bereit (Backend='{self._backend}'). "
            f"Service '{self._service_name}', erkennbar: {self._class_queries}")
        if self._backend in MODELL_BACKENDS:
            modell = self._model_path if self._backend == 'yoloworld' else self._model_id
            self.get_logger().info(
                f"Backend '{self._backend}' aktiv ({modell}) - benoetigt die Bibliothek, "
                "Gewichte und Kamera (RGB/Depth/CameraInfo). Fehlende Voraussetzungen "
                "liefern keinen Treffer. "
                f"Eingang={'komprimiert' if self._compressed_input else 'roh'}, "
                f"Schwelle={self._conf_threshold}, Tiefe={self._depth_mode}, "
                f"Vokabular: {self._model_vocabulary}")
        elif self._backend != 'stub':
            self.get_logger().warn(
                f"Backend '{self._backend}' ist nicht implementiert "
                "(nur stub/yoloworld/grounding). Erkennung bleibt fail-closed.")

    # ======================= Kamera-Eingang =============================
    def _bilder_abonnieren(self):
        image_type = CompressedImage if self._compressed_input else Image
        self._bild_abos = [self.create_subscription(typ, thema, rueckruf, qos)
                           for typ, thema, rueckruf, qos in (
                               (image_type, self._rgb_topic, self._on_image, self._bild_qos),
                               (image_type, self._depth_topic, self._on_depth, self._bild_qos),
                               (CameraInfo, self._caminfo_topic, self._on_caminfo, self._sensor_qos))]

    def _zuhoer_takt(self):
        jetzt = time.monotonic()
        if self._fundbuch is None:
            soll = self._zuhoeren.takt(jetzt)
        else:                   # auf der Karte nur im Stand und bei sicherem Standort
            grund = self._hindernis_jetzt(jetzt)
            if (self._fund_neu or grund != self._fund_meldung['standort_grund']
                    or self._zuhoeren.gesucht(jetzt) != self._fund_meldung['gesucht']):
                self._funde_melden(grund)
            soll = self._zuhoeren.takt(jetzt, darf=not grund)
        if isinstance(self._zuhoeren, Abruf):
            if soll:
                self._abruf_pub.publish(Empty())
        elif soll and not self._bild_abos:
            self._image_frames.clear()
            self._depth_frames.clear()
            self._bilder_abonnieren()
        elif not soll and self._bild_abos:
            for abo in self._bild_abos:
                self.destroy_subscription(abo)
            self._bild_abos = []
        fertig = self._zuhoeren.fertig(jetzt)
        if fertig:
            self.get_logger().info(f'Suche beendet: {fertig}.')

    def _modell_vorladen(self):
        self._vorladen.cancel()
        if self._backend in MODELL_BACKENDS:
            self._ensure_model()

    def _on_image(self, msg: Image):
        self._bild_merken('farbe', self._image_frames, msg)

    def _on_depth(self, msg: Image):
        self._bild_merken('tiefe', self._depth_frames, msg)

    def _bild_merken(self, strom, frames, msg):
        jetzt, aufnahme = time.monotonic(), stamp_seconds(msg.header.stamp)
        frames.append((msg, jetzt, aufnahme))
        if self._zuhoeren is not None:
            self._zuhoeren.bild(strom, aufnahme, jetzt)
        self._refresh_input_pair()

    def _on_caminfo(self, msg: CameraInfo):
        self._camera_info = msg  # Kamera-Intrinsics (K-Matrix)

    # ======================= Service: GetObjectPose =====================
    def _on_get_object_pose(self, request, response):
        query = (request.class_name or '').strip()
        self.get_logger().info(f"GetObjectPose angefragt: '{query}'")
        response.pose = PoseStamped()
        response.pose.header.frame_id = self._global_frame
        if self._zuhoeren is not None:
            self._zuhoeren.anfrage(time.monotonic())

        # 1) Aus dem Gedaechtnis (Weltmodell): auch wenn das Objekt gerade
        #    NICHT im Bild ist, aber vorher schon einmal gesehen wurde.
        recalled = self._recall(query) if query else None
        if recalled is not None:
            pose, conf, age = recalled
            response.found = True
            response.pose = pose
            response.confidence = float(conf)
            # Auf der Karte ohne Ort im Protokoll: Es wandert in Berichte.
            wo = ('' if self._fundbuch is not None else
                  f' bei ({pose.pose.position.x:.2f}, {pose.pose.position.y:.2f})')
            self.get_logger().info(
                f"'{query}' aus Gedaechtnis{wo}, conf={conf:.2f}, zuletzt vor {age:.1f}s.")
            return response

        # 2) Cache-Miss -> aktuelles Bild live pruefen und das Ergebnis merken.
        #    Mit Fundbuch nicht: Dort zaehlt erst, was mehrere Bilder zeigen.
        det = self._detect(query) if (
            query and self._live_fallback and self._fundbuch is None) else None
        if det is not None:
            pose, conf = det
            self._remember(query, pose, conf)
            response.found = True
            response.pose = pose
            response.confidence = float(conf)
            self.get_logger().info(
                f"'{query}' live erkannt + gemerkt bei ({pose.pose.position.x:.2f}, "
                f"{pose.pose.position.y:.2f}), conf={conf:.2f}.")
            return response

        response.found = False
        response.confidence = 0.0
        self.get_logger().info(f"'{query}' nicht gefunden (weder Gedaechtnis noch aktuell).")
        return response

    # ======================= Objekt-Gedaechtnis (K2) ====================
    def _scan_cb(self):
        """Hintergrund-Scan: erkennt die bekannten Klassen im aktuellen Bild
        und merkt sich Treffer im map-Frame. Baut so die semantische Karte auf,
        waehrend der Roboter faehrt/erkundet."""
        if self._backend in MODELL_BACKENDS:
            results = self._predict_current_image()
            if results is None:
                return
            for cls in self._class_queries:
                det = self._detection_from_results(cls, results)
                if det is not None:
                    self._remember(cls, det[0], det[1])
            return
        for cls in self._class_queries:
            det = self._detect(cls)
            if det is not None:
                self._remember(cls, det[0], det[1])

    def _remember(self, name: str, pose: PoseStamped, conf: float):
        self._memory[name.lower()] = {
            'name': name, 'pose': pose, 'conf': float(conf),
            'stamp': self.get_clock().now()}

    def _recall(self, query: str):
        """Bestes (konfidentestes, frisches) Gedaechtnis-Objekt zur Anfrage.
        Rueckgabe (pose, conf, alter_s) oder None. Tolerant/teilstring."""
        if self._fundbuch is not None:
            return self._fund_als_pose(query)
        q = query.lower()
        now = self.get_clock().now()
        best = None
        for key, e in self._memory.items():
            if key not in q and q not in key:
                continue
            age = (now - e['stamp']).nanoseconds * 1e-9
            if self._memory_ttl_s > 0.0 and age > self._memory_ttl_s:
                continue   # veraltet -> ignorieren
            if best is None or e['conf'] > best[1]:
                best = (e['pose'], e['conf'], age)
        return best

    # ======================= Fundbuch auf der Karte (S-3b) ==============
    def _karten_scan(self):
        results = self._predict_current_image()
        if results is not None:
            self._funde_eintragen(results)

    def _on_standort(self, msg: String):
        self._standort.meldung(msg.data, time.monotonic())

    def _on_raeume(self, msg: String):
        karte, name, raeume = raeume_lesen(msg.data)
        if karte is None:
            return
        self._fund_neu = self._fundbuch.karte_setzen(karte, name, raeume) or self._fund_neu
        if self._fundbuch.hinweis:
            self.get_logger().error(self._fundbuch.hinweis)
            self._fundbuch.hinweis = ''

    def _hindernis_jetzt(self, jetzt: float) -> str:
        """Warum ein Bild gerade keinen Fund ergaebe; leer: Es lohnt sich hinzusehen."""
        grund = self._standort.hindernis(jetzt)
        if grund and not self._standort.frisch(jetzt):
            return grund                # die Fahrsoftware ist nicht da, ihre letzte Lage sagt nichts
        try:
            neueste = self._tf_buffer.get_latest_common_time(self._global_frame, self._robot_frame).nanoseconds
            bewegung = self._bewegung(neueste)
        except Exception:
            self._fund_lage, bewegung = None, 'Lage des Roboters auf der Karte fehlt'
        if bewegung == BEWEGT:          # auch wenn er sich nur zur Standortsuche dreht
            return bewegung
        if grund:
            return grund
        if self._fundbuch.karte is None:
            return 'noch keine Karte mit Raeumen empfangen'
        if self._fundbuch.karte != self._standort.karte:
            return 'Raeume und Standort gehoeren nicht zur selben Karte'
        return bewegung

    def _fund_hindernis(self, stempel) -> str:
        """Warum dieses Bild keinen Fund auf der Karte ergibt; leer: Es darf zaehlen."""
        grund = self._hindernis_jetzt(time.monotonic())
        if grund:
            return grund
        if not self._standort.gilt(stamp_seconds(stempel)):
            return 'Bild und sicherer Standort passen zeitlich nicht zusammen'
        return self._bewegung(stempel.sec * 10**9 + stempel.nanosec)

    def _bewegung(self, zeit_ns: int) -> str:
        """Leer, wenn der Roboter in der Sekunde vor ``zeit_ns`` stand.

        In ganzen Nanosekunden: Als Kommazahl gerundet laege die neueste Lage
        manchmal knapp in der Zukunft, und TF lehnte sie ab.
        """
        try:
            lagen = [self._tf_buffer.lookup_transform(
                self._global_frame, self._robot_frame, Time(nanoseconds=ns)).transform
                for ns in (zeit_ns, zeit_ns - 10**9)]
        except Exception:
            self._fund_lage = None
            return 'Lage des Roboters auf der Karte fehlt'
        self._fund_lage = (lagen[0].translation.x, lagen[0].translation.y)
        (a, b), (p, q) = [(t.translation, t.rotation) for t in lagen]
        weg = ((a.x - p.x) ** 2 + (a.y - p.y) ** 2) ** 0.5
        gleich = abs(b.x * q.x + b.y * q.y + b.z * q.z + b.w * q.w)     # cos(Drehwinkel / 2)
        return BEWEGT if weg > 0.02 or gleich < 0.99996 else ''         # 2 cm, 1 Grad in 1 s

    def _funde_eintragen(self, results):
        grund = self._fund_hindernis(self._last_depth.header.stamp)
        if not grund:
            self._fund_bilder += 1
            sichtungen, ausschnitte = [], []
            for klasse in self._class_queries:
                gruppe = self._model_prompt_for_class(klasse)
                if self._backend == 'grounding':
                    rahmen = alle_treffer(results, gruppe)
                else:
                    bester = self._best_rect(results, gruppe)
                    rahmen = [] if bester is None else [(bester[:4], bester[4])]
                if rahmen:
                    self._fund_erkannt[klasse] = self._fund_erkannt.get(klasse, 0) + 1
                for rect, conf in rahmen:
                    ort = self._ort_auf_karte(rect)
                    if ort is not None:
                        sichtungen.append((klasse, *ort, conf))
                        ausschnitte.append(rect)
            gesehen = self._fundbuch.bild(sichtungen, time.time(), self._fund_lage)
            for nr, i in gesehen.items():
                if self._fundbuch.bild_noetig(nr, sichtungen[i][4]):
                    self._fund_bild(self._fundbuch.bilddatei(nr), ausschnitte[i])
            if gesehen:
                self._fundbuch.speichern()
        self._funde_melden(grund)

    def _fund_bild(self, datei, rect):
        """Den Gegenstand mit etwas Umgebung ablegen, damit ein Mensch nachsehen kann. Bleibt hier."""
        try:
            import cv2
            bild = self._rgb_array().copy()
            x1, y1, x2, y2 = (int(round(v)) for v in rect)
            cv2.rectangle(bild, (x1, y1), (x2, y2), (0, 200, 0), 1)
            rand = max(80, x2 - x1, y2 - y1)
            datei.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            cv2.imwrite(str(datei), bild[max(0, y1 - rand):y2 + rand, max(0, x1 - rand):x2 + rand])
        except Exception as exc:
            self.get_logger().warn(f'Bild zum Fund nicht abgelegt ({exc}).')

    def _ort_auf_karte(self, rect) -> Optional[Tuple[float, float, float]]:
        """Mitte des Gegenstands im Rahmen ``rect``, in Metern auf der Karte."""
        punkt = self._pixel_to_3d(0.5 * (rect[0] + rect[2]), 0.5 * (rect[1] + rect[3]), rect)
        if punkt is None:
            return None
        auge = PointStamped()
        auge.header = punkt.header
        vorn, kamera = self._to_global(punkt), self._to_global(auge)
        if vorn is None or kamera is None:
            return None
        vorn, kamera = vorn.pose.position, kamera.pose.position
        breite = (rect[2] - rect[0]) * punkt.point.z / self._camera_info.k[0]
        x, y = zur_mitte((kamera.x, kamera.y), (vorn.x, vorn.y), breite)
        return x, y, vorn.z

    def _funde_melden(self, grund: str):
        self._fund_neu = False
        meldung = self._fundbuch.meldung(time.time(), grund, self._fund_lage, self._fund_bilder, self._fund_erkannt,
                                         self._zuhoeren.gesucht(time.monotonic()))
        inhalt = {k: w for k, w in meldung.items() if k != 'zeit'}
        if inhalt == self._fund_meldung:
            return
        vorher = self._fund_meldung
        if vorher is not None and vorher['karte'] == inhalt['karte']:
            bekannt = {f['nr'] for f in vorher['funde']}
            for fund in meldung['funde']:
                if fund['nr'] not in bekannt:
                    self.get_logger().info(
                        f"Fund {fund['nr']}: {fund['gegenstand']}, Raum {fund['raum'] or 'unbekannt'}.")
        jetzt = time.monotonic()
        if grund and jetzt - self._fund_gewarnt >= 30.0:    # die Gruende wechseln staendig ihre Zahlen
            self._fund_gewarnt = jetzt
            self.get_logger().warn(f'Zurzeit kein Fund moeglich: {grund}.')
        self._fund_meldung = inhalt
        self._funde_pub.publish(String(data=json.dumps(meldung, ensure_ascii=False)))

    def _fund_als_pose(self, query: str):
        klasse = self._canonical_class(query)
        funde = self._fundbuch.funde(klasse) if klasse else []
        if not funde:
            return None
        fund, pose = funde[0], PoseStamped()
        pose.header.frame_id = self._global_frame
        pose.header.stamp = Time(nanoseconds=int(fund['zuletzt'] * 1e9)).to_msg()
        pose.pose.position.x, pose.pose.position.y = fund['x'], fund['y']
        pose.pose.position.z = fund['z']
        pose.pose.orientation.w = 1.0
        return pose, fund['sicherheit'], time.time() - fund['zuletzt']

    # ======================= Detektions-Dispatch ========================
    def _detect(self, query: str) -> Optional[Tuple[PoseStamped, float]]:
        if not query:
            return None
        if self._backend == 'stub':
            return self._detect_stub(query)
        if self._backend in MODELL_BACKENDS:
            return self._detect_with_model(query)
        # Ein reales oder unbekanntes Backend darf nie eine simulierte Pose
        # ausgeben. Fehlende Bilder, Tiefe, TF, Gewichte oder Implementierung
        # bedeuten deshalb immer "nicht gefunden".
        return None

    def _detect_stub(self, query: str) -> Optional[Tuple[PoseStamped, float]]:
        """Simulierte Erkennung fuer den Trockentest ohne echtes Modell.

        Liefert eine feste Pose (aus stub_position), wenn die Anfrage zu den
        bekannten class_queries passt (tolerant, case-insensitive).
        """
        if not self._matches_known(query):
            return None
        pose = PoseStamped()
        pose.header.frame_id = self._global_frame
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = float(self._stub_position[0])
        pose.pose.position.y = float(self._stub_position[1])
        pose.pose.position.z = float(self._stub_position[2])
        pose.pose.orientation.w = 1.0
        return pose, self._stub_confidence

    def _matches_known(self, query: str) -> bool:
        return self._canonical_class(query) is not None

    @staticmethod
    def _build_model_prompt_map(class_queries, model_class_prompts):
        """Fail-closed UI-class -> model-prompt map; one class may own a word
        group like "cup|mug", but every single word belongs to one class."""
        return baue_prompt_map(class_queries, model_class_prompts)

    def _canonical_class(self, query: str) -> Optional[str]:
        q = query.strip().casefold()
        if not q:
            return None
        for item in self._class_queries:
            normalized = item.strip().casefold()
            if normalized and (normalized in q or q in normalized):
                return item
        return None

    def _model_prompt_for_class(
            self, canonical_class: Optional[str]) -> Optional[str]:
        if not canonical_class:
            return None
        return self._model_prompt_by_class.get(
            canonical_class.strip().casefold())

    # ------------------------------------------------------------------
    #  ECHTE MODELL-INTEGRATION - YOLO-World (open-vocabulary)
    #  Alle schweren Importe sind LAZY -> Node laeuft auch ohne die
    #  Bibliotheken (dann fail-closed ohne Treffer). In ROS/GPU NICHT getestet;
    #  API-Stand: ultralytics YOLOWorld.
    # ------------------------------------------------------------------
    def _ensure_model(self):
        """Laedt das Modell einmalig (lazy). None bei Fehler."""
        if self._model is not None or self._model_failed:
            return self._model
        if self._backend == 'grounding':
            try:
                model = GroundingErkenner(
                    self._model_id, self._model_vocabulary, self._conf_threshold,
                    self._text_threshold)
                model.laden()
                self._model = model
                self.get_logger().info(
                    f"Grounding-Modell geladen: {self._model_id} auf {model.geraet}")
            except Exception as exc:
                self._model_failed = True
                self.get_logger().error(
                    f"Grounding-Modell nicht ladbar ({exc}) - 'pip install transformers' "
                    "und Netz fuer die Gewichte pruefen. Erkennung bleibt fail-closed.")
            return self._model
        try:
            from ultralytics import YOLOWorld   # pip install ultralytics
            model = YOLOWorld(self._model_path)
            # Einmal vor dem ersten predict() setzen. Ultralytics cached dabei
            # sein CLIP-Modell auf dem aktuellen Device. Wiederholtes
            # set_classes() nach dem automatischen CUDA-Wechsel mischt sonst
            # CPU-Tokens und GPU-Gewichte.
            model.set_classes(list(self._model_vocabulary))
            self._model = model
            self.get_logger().info(f"YOLO-World geladen: {self._model_path}")
        except Exception as exc:
            self._model_failed = True
            self.get_logger().error(
                f"YOLO-World nicht ladbar ({exc}) - 'pip install ultralytics' + Gewichte "
                "pruefen. Erkennung bleibt fail-closed.")
        return self._model

    def _input_is_fresh(self, received_s: float) -> bool:
        return (
            received_s > 0.0 and
            time.monotonic() - received_s <= self._max_input_age_s
        )

    def _refresh_input_pair(self) -> bool:
        """Atomically select matching RGB/depth messages from the WLAN stream."""
        pair = select_freshest_pair(
            self._image_frames,
            self._depth_frames,
            now_s=time.monotonic(),
            max_age_s=self._max_input_age_s,
            max_skew_s=self._max_rgb_depth_skew_s,
        )
        if pair is None:
            return False
        image_sample, depth_sample = pair
        self._last_image = image_sample[0]
        self._last_image_received_s = image_sample[1]
        self._last_depth = depth_sample[0]
        self._last_depth_received_s = depth_sample[1]
        return True

    def _rgb_array(self):
        if self._last_image is None:
            return None
        if self._compressed_input:
            return decode_rgb_jpeg(self._last_image.data)
        from cv_bridge import CvBridge
        return CvBridge().imgmsg_to_cv2(
            self._last_image, desired_encoding='bgr8')

    def _depth_array(self):
        if self._last_depth is None:
            return None
        if self._compressed_input:
            return decode_depth_png(self._last_depth.data)
        from cv_bridge import CvBridge
        return CvBridge().imgmsg_to_cv2(
            self._last_depth, desired_encoding='passthrough')

    def _predict_current_image(self):
        """Run YOLO exactly once for the newest fresh RGB frame."""
        if (
                not self._refresh_input_pair() or
                not self._input_is_fresh(self._last_image_received_s)):
            return None
        if self._zuhoeren is not None and not self._zuhoeren.paar(
                stamp_seconds(self._last_image.header.stamp), time.monotonic()):
            return None     # jedes Bild nur einmal auswerten
        model = self._ensure_model()
        if model is None:
            return None
        try:
            rgb = self._rgb_array()
        except Exception as exc:
            self.get_logger().warn(f"Bildkonvertierung fehlgeschlagen ({exc}).")
            return None
        if rgb is None:
            return None
        try:
            if self._backend == 'grounding':
                return model.erkenne(rgb)
            return model.predict(
                rgb, conf=self._conf_threshold, verbose=False)
        except Exception as exc:
            self.get_logger().warn(f"Inferenz ({self._backend}) fehlgeschlagen ({exc}).")
            return None

    def _detection_from_results(
            self, canonical_class: str, results
            ) -> Optional[Tuple[PoseStamped, float]]:
        target_prompt = self._model_prompt_for_class(canonical_class)
        if target_prompt is None:
            return None
        if self._backend == 'grounding':
            best = bester_treffer(results, target_prompt)
            if best is None:
                return None
            rect, conf = best
        else:
            best = self._best_rect(results, target_prompt)
            if best is None:
                return None
            rect, conf = best[:4], best[4]
        u, v = 0.5 * (rect[0] + rect[2]), 0.5 * (rect[1] + rect[3])
        point_cam = self._pixel_to_3d(u, v, rect)
        if point_cam is None:
            return None
        pose = self._to_global(point_cam)
        return (pose, conf) if pose is not None else None

    def _detect_with_model(self, query: str) -> Optional[Tuple[PoseStamped, float]]:
        """Open-Vocabulary-Erkennung: Text-Query -> 2D-Box -> 3D-Pose (map)."""
        if self._backend not in MODELL_BACKENDS:
            return None   # owlvit / NanoOWL hier separat einhaengen
        canonical_class = self._canonical_class(query)
        if canonical_class is None:
            return None
        results = self._predict_current_image()
        if results is None:
            return None
        return self._detection_from_results(canonical_class, results)

    @staticmethod
    def _best_box(results, target_prompt: str):
        """Beste Box der angefragten Klasse als (u_mitte, v_mitte, conf)."""
        best = SemanticPerception._best_rect(results, target_prompt)
        if best is None:
            return None
        x1, y1, x2, y2, conf = best
        return (0.5 * (x1 + x2), 0.5 * (y1 + y2), conf)

    @staticmethod
    def _best_rect(results, target_prompt: str):
        """Beste ultralytics-Box der Wortgruppe als (x1, y1, x2, y2, conf)."""
        best = None
        wanted = {w.strip().casefold() for w in str(target_prompt).split('|') if w.strip()}
        try:
            for r in results:
                if r.boxes is None:
                    continue
                for b in r.boxes:
                    class_index = int(b.cls[0])
                    if isinstance(r.names, dict):
                        detected_class = r.names.get(class_index, '')
                    else:
                        detected_class = r.names[class_index]
                    if str(detected_class).strip().casefold() not in wanted:
                        continue
                    conf = float(b.conf[0])
                    x1, y1, x2, y2 = b.xyxy[0].tolist()
                    if best is None or conf > best[4]:
                        best = (x1, y1, x2, y2, conf)
        except Exception:
            return None
        return best

    def _pixel_to_3d(self, u: float, v: float, rect=None):
        """Pixel + Tiefe -> PointStamped im Kamera-Frame (Pinhole-Modell).

        Mit depth_mode 'flaeche' und Rahmen kommt die Tiefe aus dem inneren
        Teil des Rahmens, sonst aus dem Pixel (u, v)."""
        if (
                self._last_depth is None or self._camera_info is None or
                not self._input_is_fresh(self._last_depth_received_s)):
            self.get_logger().warn("Tiefe/CameraInfo fehlt - keine 3D-Projektion.")
            return None
        try:
            import math
            if self._last_image is None:
                return None
            rgb_stamp = stamp_seconds(self._last_image.header.stamp)
            depth_stamp = stamp_seconds(self._last_depth.header.stamp)
            if abs(rgb_stamp - depth_stamp) > self._max_rgb_depth_skew_s:
                self.get_logger().warn(
                    "RGB/Tiefe zeitlich zu weit auseinander - keine 3D-Projektion.")
                return None
            # Die OAK rechnet die Tiefe fuer die Farbkamera oder fuer eine
            # Seitenkamera (stereo.i_board_socket_id). Nur aus derselben Sicht
            # gehoert zum Bildpunkt auch die richtige Tiefe.
            sicht_farbe = self._camera_info.header.frame_id
            sicht_tiefe = self._last_depth.header.frame_id
            if sicht_farbe and sicht_tiefe and sicht_farbe != sicht_tiefe:
                self.get_logger().error(
                    f"Tiefe kommt aus Sicht von {sicht_tiefe}, Farbe aus {sicht_farbe} - keine "
                    "3D-Projektion. Im Kameraprofil stereo.i_board_socket_id auf 0 setzen.")
                return None
            depth = self._depth_array()
            if depth is None:
                return None
            di, dj = int(round(v)), int(round(u))
            if di < 0 or dj < 0 or di >= depth.shape[0] or dj >= depth.shape[1]:
                return None
            if self._depth_mode == 'flaeche' and rect is not None:
                roh = flaechen_tiefe(
                    depth, rect, self._depth_area_fraction, self._depth_percentile)
                if roh is None:
                    return None
                z = roh * self._depth_scale
            else:
                z = float(depth[di, dj]) * self._depth_scale
            if z <= 0.0 or not math.isfinite(z):
                return None
            k = self._camera_info.k          # 3x3 Intrinsics, row-major
            fx, fy, cx, cy = k[0], k[4], k[2], k[5]
            p = PointStamped()
            p.header.frame_id = self._camera_info.header.frame_id or self._camera_frame
            p.header.stamp = self._last_depth.header.stamp
            p.point.x = (u - cx) * z / fx
            p.point.y = (v - cy) * z / fy
            p.point.z = z
            return p
        except Exception as exc:
            self.get_logger().warn(f"3D-Projektion fehlgeschlagen ({exc}).")
            return None

    def _to_global(self, point_cam) -> Optional[PoseStamped]:
        """Transformiert einen Kamera-Punkt in den global_frame -> PoseStamped."""
        try:
            tp = self._tf_buffer.transform(
                point_cam, self._global_frame, timeout=Duration(seconds=0.5))
        except Exception as exc:
            self.get_logger().warn(
                f"TF {point_cam.header.frame_id}->{self._global_frame} fehlt ({exc}).")
            return None
        pose = PoseStamped()
        pose.header.frame_id = self._global_frame
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = tp.point.x
        pose.pose.position.y = tp.point.y
        pose.pose.position.z = tp.point.z
        pose.pose.orientation.w = 1.0
        return pose

    # ======================= Dynamischer Katalog ========================
    def _publish_catalog_cb(self):
        """Publiziert die aktuell 'bekannten' Objekte/Raeume fuer den mission_manager.

        Im Stub sind das die konfigurierten Listen. Mit echtem Modell hier die
        tatsaechlich in der Szene erkannten Objekte/Raeume einsetzen.
        """
        seen = sorted({e['name'] for e in self._memory.values()})
        payload = {
            'objects': sorted(set(self._class_queries) | set(seen)),
            'seen': seen,                       # tatsaechlich erkannte Objekte (K2)
            'rooms': self._known_rooms,
            'source': f'semantic_perception:{self._backend}',
        }
        self._catalog_pub.publish(String(data=json.dumps(payload, ensure_ascii=False)))


def main(args=None):
    from rclpy.executors import ExternalShutdownException

    rclpy.init(args=args)
    node = SemanticPerception()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

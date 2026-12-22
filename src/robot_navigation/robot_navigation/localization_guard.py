#!/usr/bin/env python3
"""Globale AMCL-Initialisierung und fail-closed Lokalisierungsfreigabe."""

from collections import deque
import json
import math
import time
import uuid

from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String, UInt32
from tf2_ros import Buffer, TransformException, TransformListener

from robot_navigation.localization_contract import (
    Continuity,
    PoseCheckHold,
    continuity_epoch_text,
    covariance_hysteresis_limits,
    covariance_quality,
    decode_global_scan_match,
    decode_map_manager_binding,
    decode_pose_check,
    decode_semantic_binding,
    global_scan_exhaustion,
    initialization_matches_bindings,
    matching_bindings,
    pose_matches_global_scan,
    transform_stability_hysteresis_limits,
    transform_window_motion,
    transform_window_stable,
)
from robot_navigation.relocalization_policy import (
    EPISODE_RESET_DISTANCE_M,
    HOLD_PHASES,
    LOOK_AROUND_RESULTS,
    LOOK_AROUND_STEPS,
    LOOK_AROUND_TIMEOUT_S,
    ORDER_TIMEOUT_S,
    ORDERS_WITHOUT_TURN,
    PAUSE_S,
    PERSISTENT_STEPS,
    STANDSTILL_LINEAR_MPS,
    STANDSTILL_TIME_S,
    PolicyInputs,
    RelocalizationPolicy,
    UnbiddenMotion,
)
from robot_navigation.search_proof import proof_holds


# Paket Wiederfinden, Stufe pruefen (continuous_pose_check): Logzeilen
# woertlich, damit Auftraege sie mit grep finden.
POSE_CHECK_ACTIVE_LOG = (
    'Laufende Lagepruefung ist Freigabebedingung: Freigabe nur, solange '
    'die Lage frisch bestaetigt ist')
POSE_CHECK_LOST_LOG = (
    'Laufende Lagepruefung: Standort verloren; Freigabe bleibt gesperrt '
    'bis zu einem neuen Suchauftrag (Neustart oder Kartenwechsel)')
# Verlust "unconfirmed" (Neues im Blick, Lage nicht widerlegt): nicht
# "verloren" (Entscheidung 3.12 a).
POSE_CHECK_UNCONFIRMED_LOG = (
    'Laufende Lagepruefung: Standort nicht mehr streng bestaetigt; Freigabe '
    'bleibt gesperrt bis zu einem neuen Suchauftrag (Neustart oder '
    'Kartenwechsel)')
# Bewegung ohne Befehl (unbidden_motion_watch): nur Schatten.
UNBIDDEN_SHADOW_ACTIVE_LOG = (
    'Bewegung ohne Befehl wird nur beobachtet (Schatten): Die Freigabe '
    'beruehrt das nicht')
UNBIDDEN_SHADOW_LOG = (
    'Bewegung ohne Befehl erkannt (nur Schatten, Freigabe unveraendert)')
UNBIDDEN_INTERRUPTION = 'Bewegung ohne Befehl'
# Zusatz "Bewegung scharf" (unbidden_motion_loss, Entwurf 2.5 letzte Zeile der
# Tabelle "Bewegung ohne Befehl"): Bewegung ohne Befehl entzieht die Freigabe
# (Verlust der Art unbidden, Phase lost); mit Stufe suchen folgt die neue
# Suche nach Stillstand. Gerades Schieben ohne Drehung bemerkt das nicht: Beim
# Anheben und Schieben ueber die Stuetzraeder zeigt die Odometrie 0 m Weg
# (K-6k), nur die Drehung ueber den Kreisel; das bleibt Aufgabe der
# Lagepruefung.
UNBIDDEN_LOSS_KIND = 'unbidden'
UNBIDDEN_LOSS_REASON = 'Amadeus wurde ohne Fahrbefehl bewegt: Standort verloren'
# Startzeile ohne "verloren": "verloren" steht im Log nur bei einem echten
# Verlust (Entscheidung 3.12 a), damit Auswertungen und Leser des Logs keinen
# Verlust zaehlen, wo nur der Zusatz eingeschaltet ist.
UNBIDDEN_LOSS_ACTIVE_LOG = (
    'Bewegung ohne Befehl entzieht die Freigabe (Zusatz bewegung_scharf): '
    'danach Freigabe erst nach einem neuen Suchauftrag; gerades '
    'Schieben ohne Drehung sieht die Odometrie nicht')
UNBIDDEN_DETECTED_LOG = 'Bewegung ohne Befehl erkannt (Zusatz bewegung_scharf)'
# Ohne Stufe suchen fuehrt nur ein neuer Suchauftrag (Neustart oder
# Kartenwechsel) aus diesem Verlust.
UNBIDDEN_LOSS_LOG = (
    'Bewegung ohne Befehl: Standort verloren; Freigabe bleibt gesperrt bis zu '
    'einem neuen Suchauftrag (Neustart oder Kartenwechsel)')
# Ein Befehl liegt an, sobald ein Anteil des Fahrtor-Ausgangs darueber liegt
# (wie die Nachrechnung in raumfahrt_messung, ohne_befehl_regel).
GATE_OUTPUT_NONZERO = 1e-4
# Paket Wiederfinden, Stufe suchen (auto_relocalization): Logzeilen
# woertlich, damit Auftraege sie mit grep finden.
RELOCALIZATION_ACTIVE_LOG = (
    'Wiederfinden aktiv: nach einem Verlust sucht Amadeus im Stand von selbst '
    'neu (Stufe suchen); der Waechter sendet nie Fahrbefehle')
RELOCALIZATION_LOSS_LOG = (
    'Wiederfinden: Freigabe entzogen; neue Suche im Stand, sobald Amadeus '
    'steht')
RELOCALIZATION_ORDER_LOG = 'Wiederfinden: Suchauftrag'
RELOCALIZATION_PHASE_LOG = 'Wiederfinden: Phase'
RELOCALIZATION_RECOVERED_LOG = 'Wiederfinden: Standort wiedergefunden'
RELOCALIZATION_NEEDS_HELP_LOG = 'Wiederfinden: braucht Hilfe'
RELOCALIZATION_MAP_CHANGE_LOG = (
    'Wiederfinden: Kartenwechsel, waehrend ein Suchauftrag auf seinen Start '
    'wartet')
# Lokale Kostenkarte nach erkanntem Verlust leeren (Entscheidung 3.12 b,
# KONZEPT 10.16): vorhandener Dienst von Nav2, kein neuer Mechanismus.
LOCAL_COSTMAP_CLEAR_SERVICE = '/local_costmap/clear_entirely_local_costmap'
COSTMAP_CLEAR_LOG = 'Lokale Kostenkarte wird geleert'
COSTMAP_CLEARED_LOG = 'Lokale Kostenkarte geleert'
COSTMAP_CLEAR_FAILED_LOG = 'Lokale Kostenkarte nicht geleert'
# Arten aus der Halteregel, die der Ablauf als Verlust mit neuer Suche kennt
# (unbidden nur mit dem Zusatz "Bewegung scharf").
_RELOCALIZATION_LOSS_KINDS = ('refuted', 'unconfirmed', UNBIDDEN_LOSS_KIND)
# Phasen des Ablaufs, in denen er Bewegung ohne Befehl selbst wertet
# (laufender Auftrag verworfen, neuer Fall, neue Suche nach Stillstand) oder
# die erste Suche wie heute laeuft: dort entzieht der Zusatz nichts. Darin
# auch looking_around (HOLD_PHASES): Die eigene Drehung beim Umsehen ist
# befohlen (Ausgang des Fahrtors ungleich null) und loest nichts aus; eine
# Bewegung von Hand im Fenster wertet der Ablauf (neuer Fall, Fenster zu).
_RELOCALIZATION_OWN_PHASES = ('start', 'searching', *HOLD_PHASES)
# Paket Wiederfinden, Stufe umsehen (allow_look_around, W4c): Der Waechter
# oeffnet Umsehen-Fenster (Nummer auf look_around_window_topic, 0 = keins)
# und liest den Status des Umsehen-Knotens. Er sendet nie Fahrbefehle.
LOOK_AROUND_ACTIVE_LOG = (
    'Wiederfinden mit Umsehen: zwischen zwei Suchauftraegen darf der '
    'Umsehen-Knoten im Fenster des Waechters auf der Stelle drehen; der '
    'Waechter sendet nie Fahrbefehle')
LOOK_AROUND_WINDOW_LOG = 'Umsehen-Fenster'
# Beharrliche Suche (persistent_search, KONZEPT 10.42).
PERSISTENT_SEARCH_LOG = (
    'Beharrliche Standortsuche: Amadeus sucht nach jeder erfolglosen Suche '
    'mit einem kleinen Schritt weiter, auch vor der ersten Freigabe; "braucht '
    'Hilfe" beendet die Suche nicht')
LOOK_AROUND_STATUS_SCHEMA = 1
LOOK_AROUND_STATUS_MAX_BYTES = 16 * 1024


def decode_look_around_status(data):
    """Status des Umsehen-Knotens (/localization/look_around_json) lesen.

    Verlangt: ``schema_version`` 1, ``available`` als Wahrheitswert,
    ``window`` als ganze Zahl >= 0, ``result`` None oder eines aus
    LOOK_AROUND_RESULTS, ``reason`` None oder Text. ``state`` (Text),
    ``estop_latched`` (Wahrheitswert) und ``pushed`` (Zaehler: so oft wurde
    Amadeus waehrend der eigenen Bewegung von Hand bewegt) und ``locked``
    (Text: warum er sich gerade nicht selbst bewegen darf) werden
    mitgelesen, wenn vorhanden.
    -> (dict, None) oder (None, Fehler); jeder Formfehler: kein Status
    (fail-closed: Umsehen nicht verfuegbar).
    """
    if not isinstance(data, str) or len(
            data.encode('utf-8', 'replace')) > LOOK_AROUND_STATUS_MAX_BYTES:
        return None, 'Status des Umsehen-Knotens ist kein Text oder zu gross'
    try:
        payload = json.loads(data)
    except (ValueError, TypeError, RecursionError):
        return None, 'Status des Umsehen-Knotens ist kein JSON'
    if not isinstance(payload, dict):
        return None, 'Status des Umsehen-Knotens ist kein Objekt'
    version = payload.get('schema_version')
    if isinstance(version, bool) or version != LOOK_AROUND_STATUS_SCHEMA:
        return None, 'Status des Umsehen-Knotens: falsche schema_version'
    available = payload.get('available')
    window = payload.get('window')
    result = payload.get('result')
    reason = payload.get('reason')
    state = payload.get('state')
    latched = payload.get('estop_latched', False)
    pushed = payload.get('pushed', 0)
    locked = payload.get('locked')
    if (
            not isinstance(available, bool)
            or isinstance(window, bool) or not isinstance(window, int)
            or window < 0
            or (result is not None and result not in LOOK_AROUND_RESULTS)
            or (reason is not None and not isinstance(reason, str))
            or (state is not None and not isinstance(state, str))
            or isinstance(pushed, bool) or not isinstance(pushed, int)
            or (locked is not None and not isinstance(locked, str))
            or not isinstance(latched, bool)):
        return None, 'Status des Umsehen-Knotens: Formfehler'
    return {
        'available': available, 'window': window, 'result': result,
        'reason': (reason or '').strip(), 'state': state,
        'estop_latched': latched, 'pushed': pushed,
        'locked': (locked or '').strip(),
    }, None


class LocalizationGuard(Node):
    def __init__(self):
        super().__init__('localization_guard')
        self.declare_parameter('amcl_pose_topic', '/amcl_pose')
        self.declare_parameter('scan_topic', '/scan_normiert')
        self.declare_parameter(
            'map_manager_status_topic', '/robot_map_manager/status_json')
        self.declare_parameter(
            'semantic_map_status_topic', '/semantic_map/status_json')
        self.declare_parameter(
            'global_scan_match_status_topic',
            '/localization/global_scan_match_json')
        self.declare_parameter('ready_topic', '/localization/ready')
        self.declare_parameter('status_topic', '/localization/status_json')
        self.declare_parameter('auto_global_localization', True)
        self.declare_parameter('require_global_scan_match', True)
        self.declare_parameter('global_scan_match_timeout_s', 2.0)
        self.declare_parameter('global_scan_minimum_score', 0.85)
        self.declare_parameter('global_scan_minimum_endpoint_ratio', 0.85)
        self.declare_parameter('global_scan_minimum_score_ratio', 1.15)
        self.declare_parameter('global_scan_maximum_seed_error_m', 0.30)
        self.declare_parameter('global_scan_maximum_seed_yaw_deg', 12.0)
        self.declare_parameter('status_timeout_s', 5.0)
        self.declare_parameter('scan_timeout_s', 0.75)
        self.declare_parameter('tf_timeout_s', 1.5)
        self.declare_parameter('maximum_position_stddev_m', 0.20)
        self.declare_parameter('maximum_yaw_stddev_deg', 10.0)
        self.declare_parameter('release_position_stddev_m', 0.30)
        self.declare_parameter('release_yaw_stddev_deg', 15.0)
        self.declare_parameter('stability_window_s', 3.0)
        self.declare_parameter('stability_minimum_samples', 10)
        self.declare_parameter('stability_maximum_translation_m', 0.08)
        self.declare_parameter('stability_maximum_yaw_deg', 5.0)
        self.declare_parameter(
            'stability_release_maximum_translation_m', 0.20)
        self.declare_parameter('stability_release_maximum_yaw_deg', 12.0)
        self.declare_parameter('publish_rate_hz', 5.0)
        # Paket Wiederfinden, Stufe pruefen: laufende Lagepruefung als
        # zusaetzliche Freigabebedingung. Mit false (Vorgabe) abonniert,
        # sendet und entscheidet der Waechter wie vor dem Paket; neu ist dann
        # nur dieser Parameter.
        self.declare_parameter('continuous_pose_check', False)
        # Paket Wiederfinden, Stufe pruefen: "Bewegung ohne Befehl" nur als
        # Schatten (Status, Ende der Stetigkeit); entzieht nie die Freigabe.
        self.declare_parameter('unbidden_motion_watch', False)
        # Paket Wiederfinden, Stufe suchen: nach einem Verlust im Stand neu
        # suchen (Vollscan-Auftrag wie beim Start), nie Fahrbefehle.
        self.declare_parameter('auto_relocalization', False)
        # Paket Wiederfinden, Zusatz bewegung_scharf: Bewegung ohne Befehl
        # entzieht die Freigabe (Verlust, mit Stufe suchen neue Suche nach
        # Stillstand). Mit false (Vorgabe) bleibt sie ein Schatten.
        self.declare_parameter('unbidden_motion_loss', False)
        # Paket Wiederfinden, Stufe umsehen (W4c): zwischen zwei
        # Suchauftraegen Umsehen-Fenster oeffnen (der Umsehen-Knoten dreht,
        # das Fahrtor begrenzt). Mit false (Vorgabe) wie vorher.
        self.declare_parameter('allow_look_around', False)

        self._pose_topic = self._string_parameter('amcl_pose_topic')
        scan_topic = self._string_parameter('scan_topic')
        map_status_topic = self._string_parameter('map_manager_status_topic')
        semantic_status_topic = self._string_parameter(
            'semantic_map_status_topic')
        global_scan_status_topic = self._string_parameter(
            'global_scan_match_status_topic')
        ready_topic = self._string_parameter('ready_topic')
        status_topic = self._string_parameter('status_topic')
        self._auto_global = bool(
            self.get_parameter('auto_global_localization').value)
        self._require_global_scan_match = bool(
            self.get_parameter('require_global_scan_match').value)
        self._continuous_pose_check = self.get_parameter(
            'continuous_pose_check').value
        if not isinstance(self._continuous_pose_check, bool):
            raise ValueError('continuous_pose_check muss true oder false sein')
        self._unbidden_motion_watch = self.get_parameter(
            'unbidden_motion_watch').value
        if not isinstance(self._unbidden_motion_watch, bool):
            raise ValueError('unbidden_motion_watch muss true oder false sein')
        if self._unbidden_motion_watch and not self._continuous_pose_check:
            # Der Schatten beendet nur die Epoche der Stetigkeit und nutzt
            # deren Odometrie; ohne Lagepruefung gibt es beides nicht.
            raise ValueError(
                'unbidden_motion_watch verlangt continuous_pose_check true')
        self._auto_relocalization = self.get_parameter(
            'auto_relocalization').value
        if not isinstance(self._auto_relocalization, bool):
            raise ValueError('auto_relocalization muss true oder false sein')
        if self._auto_relocalization and not self._unbidden_motion_watch:
            # Der Ablauf braucht den Verlust aus der Lagepruefung und, um aus
            # "braucht Hilfe" herauszufinden, die Bewegung ohne Befehl
            # (Stufe suchen schliesst pruefen ein).
            raise ValueError(
                'auto_relocalization verlangt continuous_pose_check und '
                'unbidden_motion_watch true')
        self._unbidden_motion_loss = self.get_parameter(
            'unbidden_motion_loss').value
        if not isinstance(self._unbidden_motion_loss, bool):
            raise ValueError('unbidden_motion_loss muss true oder false sein')
        if self._unbidden_motion_loss and not self._unbidden_motion_watch:
            # Die Regel ist die des Schattens (Ausgang des Fahrtors, /odom),
            # der Verlust der der Lagepruefung (Halteregel, Phase lost).
            raise ValueError(
                'unbidden_motion_loss verlangt continuous_pose_check und '
                'unbidden_motion_watch true')
        self._allow_look_around = self.get_parameter('allow_look_around').value
        if not isinstance(self._allow_look_around, bool):
            raise ValueError('allow_look_around muss true oder false sein')
        if self._allow_look_around and not self._auto_relocalization:
            # Umsehen gibt es nur zwischen zwei Suchauftraegen (Stufe umsehen
            # schliesst suchen ein).
            raise ValueError(
                'allow_look_around verlangt auto_relocalization true')
        # Nur mit several_views (_setup_pose_check) nicht None.
        self._proof_holds = None

        self._status_timeout = self._positive_parameter('status_timeout_s')
        self._global_scan_timeout = self._positive_parameter(
            'global_scan_match_timeout_s')
        self._global_scan_minimum_score = self._positive_parameter(
            'global_scan_minimum_score')
        self._global_scan_minimum_endpoint_ratio = self._positive_parameter(
            'global_scan_minimum_endpoint_ratio')
        for name, value in (
                ('global_scan_minimum_score', self._global_scan_minimum_score),
                ('global_scan_minimum_endpoint_ratio',
                 self._global_scan_minimum_endpoint_ratio)):
            if value > 1.0:
                raise ValueError(f'{name} darf hoechstens 1 sein')
        self._global_scan_minimum_score_ratio = self._positive_parameter(
            'global_scan_minimum_score_ratio')
        if self._global_scan_minimum_score_ratio <= 1.0:
            raise ValueError(
                'global_scan_minimum_score_ratio muss groesser als 1 sein')
        self._global_scan_maximum_seed_error = self._positive_parameter(
            'global_scan_maximum_seed_error_m')
        self._global_scan_maximum_seed_yaw = math.radians(
            self._positive_parameter('global_scan_maximum_seed_yaw_deg'))
        self._scan_timeout = self._positive_parameter('scan_timeout_s')
        self._tf_timeout = self._positive_parameter('tf_timeout_s')
        self._maximum_position_stddev = self._positive_parameter(
            'maximum_position_stddev_m')
        self._maximum_yaw_stddev = math.radians(
            self._positive_parameter('maximum_yaw_stddev_deg'))
        self._release_position_stddev = self._positive_parameter(
            'release_position_stddev_m')
        self._release_yaw_stddev = math.radians(
            self._positive_parameter('release_yaw_stddev_deg'))
        # Konfigurationsfehler schon beim Start erkennen, nicht erst nach der
        # ersten AMCL-Pose.
        covariance_hysteresis_limits(
            False,
            acquire_position_stddev_m=self._maximum_position_stddev,
            acquire_yaw_stddev_rad=self._maximum_yaw_stddev,
            release_position_stddev_m=self._release_position_stddev,
            release_yaw_stddev_rad=self._release_yaw_stddev)
        self._stability_window = self._positive_parameter('stability_window_s')
        self._stability_minimum_samples = int(
            self.get_parameter('stability_minimum_samples').value)
        if self._stability_minimum_samples < 2:
            raise ValueError('stability_minimum_samples muss mindestens 2 sein')
        self._stability_maximum_translation = self._positive_parameter(
            'stability_maximum_translation_m')
        self._stability_maximum_yaw = math.radians(
            self._positive_parameter('stability_maximum_yaw_deg'))
        self._stability_release_maximum_translation = self._positive_parameter(
            'stability_release_maximum_translation_m')
        self._stability_release_maximum_yaw = math.radians(
            self._positive_parameter('stability_release_maximum_yaw_deg'))
        transform_stability_hysteresis_limits(
            False,
            acquire_translation_m=self._stability_maximum_translation,
            acquire_yaw_rad=self._stability_maximum_yaw,
            release_translation_m=self._stability_release_maximum_translation,
            release_yaw_rad=self._stability_release_maximum_yaw)
        publish_rate = self._positive_parameter('publish_rate_hz')

        transient_qos = QoSProfile(depth=1)
        transient_qos.reliability = ReliabilityPolicy.RELIABLE
        transient_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL

        self._ready_publisher = self.create_publisher(Bool, ready_topic, 1)
        self._status_publisher = self.create_publisher(
            String, status_topic, transient_qos)
        self.create_subscription(
            PoseWithCovarianceStamped, self._pose_topic, self._on_pose, 10)
        self.create_subscription(
            LaserScan, scan_topic, self._on_scan, qos_profile_sensor_data)
        self.create_subscription(
            String, map_status_topic, self._on_map_status, transient_qos)
        self.create_subscription(
            String, semantic_status_topic, self._on_semantic_status,
            transient_qos)
        self.create_subscription(
            String, global_scan_status_topic, self._on_global_scan_status,
            transient_qos)

        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)

        self._map_binding = None
        self._map_error = 'Noch kein Kartenmanager-Status empfangen'
        self._map_received = None
        self._semantic_binding = None
        self._semantic_error = 'Noch kein Semantik-Status empfangen'
        self._semantic_received = None
        self._scan_received = None
        self._scan_valid_rays = 0
        self._pose_received = None
        self._pose_quality = None
        self._pose_error = 'Noch keine AMCL-Pose empfangen'
        self._pose_xy_yaw = None
        self._pose_limit_mode = 'acquire'
        self._pose_position_limit = self._maximum_position_stddev
        self._pose_yaw_limit = self._maximum_yaw_stddev
        self._global_state = 'waiting'
        self._global_generation = 0
        self._global_fingerprint = None
        self._global_initialization_id = None
        self._global_request_time = None
        self._global_scan_status_data = None
        self._global_scan_received = None
        self._global_scan_match = None
        self._global_scan_error = 'Noch kein Vollscan-Status empfangen'
        self._global_scan_verified_id = None
        self._tf_samples = deque()
        self._tf_error = 'Noch kein map->odom nach globaler Initialisierung'
        self._tf_stamp_age = None
        self._stability_limit_mode = 'acquire'
        self._stability_translation_limit = self._stability_maximum_translation
        self._stability_yaw_limit = self._stability_maximum_yaw
        self._tf_window_duration = 0.0
        self._tf_window_translation = 0.0
        self._tf_window_yaw = 0.0
        self._last_ready = False
        # Freigabe, Gruende und AMCL-Sender des letzten Takts (fuer den
        # Status direkt nach einer Probe, _publish_status_after_sample).
        self._last_status_inputs = None

        self.create_timer(1.0 / publish_rate, self._tick)
        self.get_logger().warn(
            'Lokalisierungswaechter aktiv: Fahrt bleibt bis zur globalen '
            'AMCL-Konvergenz gesperrt.')
        if self._continuous_pose_check:
            self._setup_pose_check(transient_qos)
        if self._unbidden_motion_watch:
            self._setup_unbidden_motion_watch()
        if self._auto_relocalization:
            self._setup_relocalization()
        if self._allow_look_around:
            self._setup_look_around()

    def _look_around_policy_parameters(self):
        """Grenzen des Umsehens fuer den Ablauf (nur mit allow_look_around)."""
        # Beharrlich weitersuchen (KONZEPT 10.42), nur beim Start waehlbar.
        self.declare_parameter(
            'persistent_search', False, ParameterDescriptor(read_only=True))
        persistent = self.get_parameter('persistent_search').value
        if not isinstance(persistent, bool):
            raise ValueError('persistent_search muss true oder false sein')
        # Je Verlust wie das Budget des Fahrtors (3 Fenster, beharrlich 6);
        # zurueck nur mit einer Freigabe.
        self.declare_parameter(
            'look_around_steps_per_loss',
            PERSISTENT_STEPS if persistent else LOOK_AROUND_STEPS)
        # Budget des Fahrtors je Fenster (20 s) plus Beruhigen; danach gilt
        # der Schritt als gescheitert.
        self.declare_parameter('look_around_timeout_s', LOOK_AROUND_TIMEOUT_S)
        return {
            'persistent': persistent,
            'look_around_steps': self._count_parameter(
                'look_around_steps_per_loss'),
            'look_around_timeout_s': self._positive_parameter(
                'look_around_timeout_s'),
        }

    def _setup_look_around(self):
        """Stufe umsehen (Entwurf 2.8, 3.3; W4c), nur mit Schalter.

        Der Waechter veroeffentlicht nur die Fenster-Nummer (UInt32, 5 Hz,
        0 = kein Fenster) und liest den Status des Umsehen-Knotens. Ein
        Fenster gibt es nur aus dem Ablauf (nach einem erschoepften Auftrag,
        vor der ersten Freigabe nur mit persistent_search, hoechstens
        look_around_steps_per_loss je Verlust) und nur, solange der Status des
        Knotens frisch ist. Er sendet nie Fahrbefehle.
        """
        # Wie die uebrigen Statusfristen des Pakets.
        self.declare_parameter('look_around_status_timeout_s', 2.0)
        self.declare_parameter(
            'look_around_window_topic', '/localization/look_around_window')
        self.declare_parameter(
            'look_around_status_topic', '/localization/look_around_json')
        self._look_around_status_timeout = self._positive_parameter(
            'look_around_status_timeout_s')
        window_topic = self._string_parameter('look_around_window_topic')
        status_topic = self._string_parameter('look_around_status_topic')
        self._look_around_status = None
        self._look_around_pushed = None
        self._look_around_status_received = None
        self._look_around_status_error = 'Noch kein Status des Umsehen-Knotens'
        self._look_around_published = 0
        self._look_around_windows_opened = 0
        self._look_around_window_publisher = self.create_publisher(
            UInt32, window_topic, 10)
        self.create_subscription(
            String, status_topic, self._on_look_around_status, 10)
        self.get_logger().warn(
            f'{LOOK_AROUND_ACTIVE_LOG} (Fenster auf {window_topic}, '
            f'hoechstens {self._relocalization.look_around_steps} je Verlust, '
            f'Status des Knotens auf {status_topic}).')
        if self._relocalization.persistent:
            self.get_logger().warn(f'{PERSISTENT_SEARCH_LOG}.')

    def _on_look_around_status(self, message):
        status, error = decode_look_around_status(message.data)
        self._look_around_status = status
        self._look_around_status_error = error
        self._look_around_status_received = (
            time.monotonic() if status is not None else None)
        if status is None:
            return
        seen, self._look_around_pushed = self._look_around_pushed, status['pushed']
        if seen is not None and status['pushed'] > seen:
            # Waehrend der eigenen Bewegung merkt es nur der Knoten.
            self._unbidden_detected(
                self._look_around_status_received, None, None)

    def _look_around_status_fresh(self, now):
        return self._look_around_status is not None and self._fresh(
            self._look_around_status_received,
            self._look_around_status_timeout, now)

    def _look_around_inputs(self, now):
        """Felder des Umsehens fuer PolicyInputs (nur mit Schalter)."""
        if not self._allow_look_around:
            return {}
        fields = {'look_around_enabled': True, 'look_around_available': False}
        if not self._look_around_status_fresh(now):
            return fields
        status = self._look_around_status
        fields['look_around_available'] = status['available']
        fields['look_around_locked'] = status['locked']
        if status['result'] is not None:
            fields.update(
                look_around_result=status['result'],
                look_around_result_window=status['window'],
                look_around_reason=status['reason'])
        return fields

    def _publish_look_around_window(self, now):
        """Fenster-Nummer je Takt: nur in looking_around und nur bei frischem
        Status des Umsehen-Knotens; sonst 0."""
        output = self._relocalization_output
        window = 0
        if (
                output is not None and self._relocalization_error is None
                and output.phase == 'looking_around' and output.window_id > 0
                and self._look_around_status_fresh(now)):
            window = output.window_id
        if window != self._look_around_published:
            if window:
                self._look_around_windows_opened += 1
                self.get_logger().warn(
                    f'{LOOK_AROUND_WINDOW_LOG} {window} offen (Schritt '
                    f'{output.look_around_step} von '
                    f'{self._relocalization.look_around_steps}).')
            else:
                self.get_logger().warn(
                    f'{LOOK_AROUND_WINDOW_LOG} {self._look_around_published} '
                    'geschlossen.')
        self._look_around_published = window
        self._look_around_window_publisher.publish(UInt32(data=window))

    def _look_around_status_block(self, now):
        status = self._look_around_status
        output = self._relocalization_output
        return {
            'window': self._look_around_published,
            'windows_opened': self._look_around_windows_opened,
            'steps_used': None if output is None else output.look_around_step,
            'steps_max': self._relocalization.look_around_steps,
            'node': {
                'fresh': self._look_around_status_fresh(now),
                'age_seconds': (
                    None if self._look_around_status_received is None
                    else max(0.0, now - self._look_around_status_received)),
                'available': None if status is None else status['available'],
                'state': None if status is None else status['state'],
                'window': None if status is None else status['window'],
                'result': None if status is None else status['result'],
                'reason': None if status is None else (status['reason'] or None),
                'estop_latched': (
                    None if status is None else status['estop_latched']),
                'error': self._look_around_status_error,
            },
            'status_timeout_s': self._look_around_status_timeout,
            'timeout_s': self._relocalization.look_around_timeout_s,
        }

    def _setup_relocalization(self):
        """Stufe suchen: im Stand neu suchen (Entwurf 2.5, 3.2; W4b).

        Der ROS-freie Ablauf relocalization_policy entscheidet; der Waechter
        fuettert ihn je Takt und fuehrt nur zwei Aktionen aus: einen neuen
        Vollscan-Auftrag (_restart_global_initialization, Versuche wie beim
        Start) und das Leeren der lokalen Kostenkarte ueber den vorhandenen
        Dienst von Nav2. Er sendet nie Fahrbefehle. Der Ablauf kann die
        Freigabe nur zusaetzlich halten, nie erteilen.
        """
        # Nur mit Schalter: Ohne Stufe suchen bleibt der Waechter ohne
        # Abhaengigkeit von nav2_msgs.
        from nav2_msgs.srv import ClearEntireCostmap
        # Aus derselben Lage sieht ein zweiter Auftrag dasselbe Bild; eine
        # Wiederholung nur fuer Fluechtiges (Mensch im Bild).
        self.declare_parameter(
            'relocalization_orders_without_turn', ORDERS_WITHOUT_TURN)
        # Vorhandene Statusfrist des Waechters (status_timeout_s); in der
        # Pause bewegt sich nichts.
        self.declare_parameter('relocalization_pause_s', PAUSE_S)
        # Laenger als ein ganzer Auftrag: fuenf Versuche zu hoechstens 4,6 s
        # (K-6a) plus vier Abstaende von 2,0 s, also 31 s.
        self.declare_parameter('relocalization_order_timeout_s', ORDER_TIMEOUT_S)
        # Halt aus 0,12 m/s: Glaetter 0,4 s, Verzug 0,15 s, Bremsen 0,1 s.
        self.declare_parameter('standstill_time_s', STANDSTILL_TIME_S)
        # Mehr als das Dreifache der Starttoleranz, rund zwei Roboterlaengen.
        self.declare_parameter(
            'episode_reset_distance_m', EPISODE_RESET_DISTANCE_M)
        self.declare_parameter(
            'local_costmap_clear_service', LOCAL_COSTMAP_CLEAR_SERVICE)
        self._costmap_service = self._string_parameter(
            'local_costmap_clear_service')
        # Stufe umsehen (allow_look_around): Schritte und Frist des Umsehens.
        look_around = (
            self._look_around_policy_parameters()
            if self._allow_look_around else {})
        # Rueckfallzeit = Frist der Lagepruefung (Entwurf 2.5).
        self._relocalization = RelocalizationPolicy(
            **look_around,
            orders_without_turn=self._count_parameter(
                'relocalization_orders_without_turn'),
            pause_s=self._positive_parameter('relocalization_pause_s'),
            order_timeout_s=self._positive_parameter(
                'relocalization_order_timeout_s'),
            standstill_time_s=self._positive_parameter('standstill_time_s'),
            relapse_time_s=self._pose_check_timeout,
            episode_reset_distance_m=self._positive_parameter(
                'episode_reset_distance_m'))
        self._relocalization_output = None
        self._relocalization_inputs = None
        self._relocalization_order_result = None
        self._relocalization_error = None
        self._released_since_binding = False
        self._commanded_since_release = False
        self._unbidden_pending = False
        self._relocalization_fingerprint = None
        self._odom_standing = False
        self._costmap_request_type = ClearEntireCostmap.Request
        self._costmap_client = self.create_client(
            ClearEntireCostmap, self._costmap_service)
        self._costmap_requests = 0
        self._costmap_failures = 0
        self._costmap_clear = None
        self._costmap_clear_due = None
        self._costmap_cleared_generation = None
        self.get_logger().warn(
            f'{RELOCALIZATION_ACTIVE_LOG} (hoechstens '
            f'{self._relocalization.orders_without_turn} gescheiterte '
            f'Suchauftraege je Fall, dann "braucht Hilfe"; lokale Kostenkarte '
            f'nach Verlust ueber {self._costmap_service}).')

    def _setup_unbidden_motion_watch(self):
        """Schatten "Bewegung ohne Befehl" (Entwurf 2.4, 2.5; Entscheidung 3.5).

        Liest nur den Ausgang des Fahrtors und /odom. Eine Ausloesung steht im
        Status und beendet die Epoche der Stetigkeit; die Freigabe beruehrt
        sie nicht. Dieselbe Klasse rechnet raumfahrt_messung nach.
        """
        # Ausgang des Fahrtors (20 Hz, auch Nullen): liegt ein Befehl an?
        self.declare_parameter('gate_output_topic', '/cmd_vel_nav')
        # Ab dieser Bewegung rechnet AMCL selbst neu (update_min_d,
        # update_min_a in nav2_params_real.yaml).
        self.declare_parameter('unbidden_motion_m', 0.02)
        self.declare_parameter('unbidden_motion_rad', 0.05)
        # Totband der Odometrie (raumfahrt_messung STEHEN_V, STEHEN_W).
        self.declare_parameter('standstill_linear_mps', 0.005)
        self.declare_parameter('standstill_angular_radps', 0.01)
        # Nach dem letzten Befehl ungleich null gilt Bewegung so lange als
        # befohlen: Glaetter bis 0,42 s, Verzug der Raeder (K-6j meist 0,15 s,
        # einmal 1,25 s), Bremszeit 0,1 s; zusammen bis 1,8 s. Der Halt mit
        # 100 ms Bremszeit ist am Roboter nicht gemessen.
        self.declare_parameter('unbidden_quiet_s', 2.0)
        gate_output_topic = self._string_parameter('gate_output_topic')
        self._unbidden = UnbiddenMotion(
            motion_m=self._positive_parameter('unbidden_motion_m'),
            motion_rad=self._positive_parameter('unbidden_motion_rad'),
            quiet_s=self._positive_parameter('unbidden_quiet_s'),
            standstill_linear_mps=self._positive_parameter(
                'standstill_linear_mps'),
            standstill_angular_radps=self._positive_parameter(
                'standstill_angular_radps'))
        self._gate_output_received = None
        self._unbidden_last = None
        self._unbidden_movements = 0
        if self._unbidden_motion_loss:
            # Zusatz bewegung_scharf: freigegeben seit dem letzten Suchauftrag
            # (vorher laeuft die Suche wie heute) und Zahl der Verluste.
            self._released_since_check_reset = False
            self._unbidden_losses = 0
        # Nur lesend; der Waechter sendet nie Fahrbefehle.
        self.create_subscription(
            Twist, gate_output_topic, self._on_gate_output, 10)
        active_log = (
            UNBIDDEN_LOSS_ACTIVE_LOG if self._unbidden_motion_loss
            else UNBIDDEN_SHADOW_ACTIVE_LOG)
        self.get_logger().warn(
            f'{active_log} (Ausgang des Fahrtors '
            f'{gate_output_topic}, Schwellen {self._unbidden.motion_m:.2f} m '
            f'und {self._unbidden.motion_rad:.2f} rad).')

    def _setup_pose_check(self, transient_qos):
        """Stufe pruefen: laufende Lagepruefung als zusaetzliche Bedingung.

        Entwurf Wiederfinden 2.4 (W3). Die Bedingung kann die Freigabe nur
        entziehen oder verweigern; jeder heutige Grund bleibt und geht vor.
        Zwei widerlegte Proben in Folge sind ein Verlust: Die Freigabe bleibt
        weg, bis ein neuer Suchauftrag beginnt (Neustart, Kartenwechsel;
        Entscheidung 3.2). Eine nicht pruefbare Lage (Sicht verdeckt) entzieht
        sie nur nach der Frist und ist nie ein Verlust (Entscheidung 3.12 a).
        """
        self.declare_parameter(
            'pose_check_status_topic', '/localization/pose_check_json')
        # Ohne Bestaetigung hoechstens so weit fahren, wie der Start als
        # Abweichung zulaesst: gewaehlt die Frist des Vollscan-Status
        # (global_scan_match_timeout_s), 2,0 s x 0,12 m/s = 0,24 m < 0,30 m.
        self.declare_parameter('pose_check_timeout_s', 2.0)
        # Zwei uebereinstimmende Scans wie beim Start (LOC
        # required_consistent_matches), fuer Verlust und Erwerb.
        self.declare_parameter('pose_check_refuted_count', 2)
        self.declare_parameter('pose_check_confirm_count', 2)
        # "Gestuetzt" ueberbrueckt hoechstens die Toleranz des Starts
        # (global_scan_maximum_seed_error_m); nie mehr.
        self.declare_parameter('pose_check_bridge_distance_m', 0.30)
        # Weg fuer die Bruecke; Frist wie die Odometriefrist der Suche im
        # Fahrtor (localization_search_odom_timeout_s).
        self.declare_parameter('odom_topic', '/odom')
        self.declare_parameter('odom_timeout_s', 0.5)
        # Kennung der Stetigkeit (Entwurf 2.13) fuer das Paket Freikommen.
        self.declare_parameter(
            'continuity_topic', '/localization/continuity_epoch')
        # Suchtreffer mit Belegen aus mehreren Ansichten oder vom letzten
        # bestaetigten Ort annehmen (KONZEPT 10.42). Mit false (Vorgabe) zaehlt
        # wie bisher nur der Bestenabstand.
        self.declare_parameter('several_views', False)
        several_views = self.get_parameter('several_views').value
        if not isinstance(several_views, bool):
            raise ValueError('several_views muss true oder false sein')
        if several_views:
            self._proof_holds = proof_holds
        pose_check_topic = self._string_parameter('pose_check_status_topic')
        odom_topic = self._string_parameter('odom_topic')
        continuity_topic = self._string_parameter('continuity_topic')
        self._pose_check_timeout = self._positive_parameter(
            'pose_check_timeout_s')
        self._pose_check_refuted_count = self._count_parameter(
            'pose_check_refuted_count')
        self._pose_check_confirm_count = self._count_parameter(
            'pose_check_confirm_count')
        self._pose_check_bridge = self._positive_parameter(
            'pose_check_bridge_distance_m')
        if self._pose_check_bridge > self._global_scan_maximum_seed_error:
            raise ValueError(
                'pose_check_bridge_distance_m darf hoechstens '
                'global_scan_maximum_seed_error_m sein (Toleranz des Starts)')
        self._odom_timeout = self._positive_parameter('odom_timeout_s')

        self._pose_check_hold = PoseCheckHold(
            refuted_count=self._pose_check_refuted_count)
        self._continuity = Continuity()
        self._pose_stamp_ns = None
        self._pose_check_minimum_stamp_ns = None
        self._pose_check_received = None
        self._pose_check_rejected = None
        self._pose_check_result = None
        self._pose_check_other_reasons = False
        # Juengste angenommene Probe (auch ausgesetzt) mit Empfangszeit; liest
        # nur der Ablauf der Stufe suchen.
        self._pose_check_last_sample = None
        self._pose_check_last_at = None
        self._odom_xy = None
        self._odom_received = None
        self._odom_path_m = 0.0
        self._published_epoch = None

        # Kennung: fluechtig (volatile), damit ein spaeter Empfaenger keine
        # alte Kennung als frisch empfaengt; gesendet im Takt und bei jeder
        # Aenderung.
        self._continuity_publisher = self.create_publisher(
            String, continuity_topic, 1)
        self.create_subscription(
            String, pose_check_topic, self._on_pose_check, transient_qos)
        self.create_subscription(Odometry, odom_topic, self._on_odom, 20)
        self.get_logger().warn(
            f'{POSE_CHECK_ACTIVE_LOG} (Frist {self._pose_check_timeout:.1f} s, '
            f'{self._pose_check_refuted_count} Widerlegungen in Folge = '
            f'Verlust, Quelle {pose_check_topic}).')

    def _count_parameter(self, name):
        value = self.get_parameter(name).value
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f'{name} muss eine ganze Zahl >= 1 sein')
        return value

    def _string_parameter(self, name):
        value = self.get_parameter(name).value
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'{name} muss eine nichtleere Zeichenkette sein')
        return value.strip()

    def _positive_parameter(self, name):
        value = self.get_parameter(name).value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f'{name} muss eine Zahl sein')
        value = float(value)
        if not math.isfinite(value) or value <= 0.0:
            raise ValueError(f'{name} muss endlich und > 0 sein')
        return value

    def _on_map_status(self, message):
        self._map_binding, self._map_error = decode_map_manager_binding(
            message.data)
        self._map_received = time.monotonic()
        self._reset_global_initialization_for_binding_change()

    def _on_semantic_status(self, message):
        self._semantic_binding, self._semantic_error = decode_semantic_binding(
            message.data)
        self._semantic_received = time.monotonic()
        self._reset_global_initialization_for_binding_change()

    def _on_global_scan_status(self, message):
        self._global_scan_status_data = message.data
        self._global_scan_received = time.monotonic()

    def _on_scan(self, message):
        valid = sum(
            1 for value in message.ranges
            if math.isfinite(value)
            and value >= message.range_min
            and value <= message.range_max
        )
        if valid >= 50:
            self._scan_received = time.monotonic()
            self._scan_valid_rays = valid

    def _on_pose(self, message):
        pose = message.pose.pose
        values = (
            pose.position.x, pose.position.y, pose.position.z,
            pose.orientation.x, pose.orientation.y,
            pose.orientation.z, pose.orientation.w,
        )
        if message.header.frame_id != 'map' or not all(
                math.isfinite(value) for value in values):
            self._pose_quality = None
            self._pose_xy_yaw = None
            self._pose_error = 'AMCL-Pose ist ungueltig oder nicht im map-Frame'
            if self._continuous_pose_check:
                self._pose_stamp_ns = None
            return
        if self._continuous_pose_check:
            # Stempel der Pose, mit der der Suchtreffer bestaetigt wird: ab
            # ihm zaehlen Proben der Lagepruefung. Ohne Stempel keine Probe.
            stamp_ns = (
                int(message.header.stamp.sec) * 1_000_000_000
                + int(message.header.stamp.nanosec))
            self._pose_stamp_ns = stamp_ns if stamp_ns > 0 else None
        maintaining = self._last_ready is True
        position_limit, yaw_limit = covariance_hysteresis_limits(
            maintaining,
            acquire_position_stddev_m=self._maximum_position_stddev,
            acquire_yaw_stddev_rad=self._maximum_yaw_stddev,
            release_position_stddev_m=self._release_position_stddev,
            release_yaw_stddev_rad=self._release_yaw_stddev)
        self._pose_limit_mode = 'maintain' if maintaining else 'acquire'
        self._pose_position_limit = position_limit
        self._pose_yaw_limit = yaw_limit
        self._pose_quality, self._pose_error = covariance_quality(
            message.pose.covariance,
            maximum_position_stddev_m=position_limit,
            maximum_yaw_stddev_rad=yaw_limit)
        self._pose_xy_yaw = (
            float(pose.position.x),
            float(pose.position.y),
            math.atan2(
                2.0 * (
                    pose.orientation.w * pose.orientation.z
                    + pose.orientation.x * pose.orientation.y),
                1.0 - 2.0 * (
                    pose.orientation.y * pose.orientation.y
                    + pose.orientation.z * pose.orientation.z)))
        self._pose_received = time.monotonic()

    def _fresh(self, received, timeout, now):
        return (
            received is not None
            and 0.0 <= now - received <= timeout
        )

    # ------------------------------------------------------------------
    # Paket Wiederfinden, Stufe pruefen (nur mit continuous_pose_check)
    # ------------------------------------------------------------------
    def _on_odom(self, message):
        """Weg der Odometrie fuer die Bruecke "gestuetzt" (nur aufsummiert)."""
        now = time.monotonic()
        if self._unbidden_motion_watch:
            self._watch_unbidden_motion(now, message)
        x = message.pose.pose.position.x
        y = message.pose.pose.position.y
        twist = message.twist.twist
        if not all(
                math.isfinite(value)
                for value in (x, y, twist.linear.x, twist.linear.y)):
            # Nicht messbar: Odometrie gilt sofort als nicht frisch; der
            # letzte gueltige Ort bleibt Bezug, damit Weg in der Luecke zaehlt.
            self._odom_received = None
            return
        gap = not self._fresh(self._odom_received, self._odom_timeout, now)
        speed = math.hypot(twist.linear.x, twist.linear.y)
        if self._auto_relocalization:
            # Stillstand fuer den Ablauf (Totband wie der Schatten); ohne
            # messbare Drehrate kein Stillstand.
            rate = twist.angular.z
            self._odom_standing = (
                speed < self._unbidden.standstill_linear_mps
                and math.isfinite(rate)
                and abs(rate) < self._unbidden.standstill_angular_radps)
        if self._odom_xy is not None and (gap or speed >= STANDSTILL_LINEAR_MPS):
            # Ueber dem Totband der Odometrie (raumfahrt_messung STEHEN_V);
            # im Stand summiert sich kein Rauschen auf. Nach einer Luecke
            # zaehlt der ganze Sprung.
            self._odom_path_m += math.hypot(
                x - self._odom_xy[0], y - self._odom_xy[1])
        self._odom_xy = (x, y)
        self._odom_received = now

    def _on_gate_output(self, message):
        """Ausgang des Fahrtors (nur lesend): liegt ein Befehl an?"""
        values = (message.linear.x, message.linear.y, message.linear.z,
                  message.angular.x, message.angular.y, message.angular.z)
        if not all(math.isfinite(value) for value in values):
            # Kein gueltiger Ausgang: kein Befehl; nach unbidden_quiet_s gilt
            # jede Bewegung als ohne Befehl.
            return
        now = time.monotonic()
        self._gate_output_received = now
        nonzero = any(abs(value) > GATE_OUTPUT_NONZERO for value in values)
        self._unbidden.command(now=now, nonzero=nonzero)
        if self._auto_relocalization and nonzero:
            # Seit der letzten Freigabe mit Befehl gefahren (Ablauf: ein
            # Verlust im Stand nach laengerer Freigabe ist ein neuer Fall).
            self._commanded_since_release = True

    def _watch_unbidden_motion(self, now, message):
        """Schatten: Ausloesung in den Status, Ende der Epoche, sonst nichts.

        Mit dem Zusatz bewegung_scharf (unbidden_motion_loss) entzieht eine
        Ausloesung danach die Freigabe (_lose_by_unbidden_motion).
        """
        pose = message.pose.pose
        twist = message.twist.twist
        q = pose.orientation
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        moved = self._unbidden.odom(
            now=now, x=pose.position.x, y=pose.position.y, yaw=yaw,
            v=math.hypot(twist.linear.x, twist.linear.y), w=twist.angular.z)
        if moved is not None:
            self._unbidden_detected(now, *moved)

    def _unbidden_detected(self, now, distance, rotation):
        """Jemand hat Amadeus bewegt (Weg und Drehung None: beim Umsehen)."""
        if self._auto_relocalization:
            # Stufe suchen: Jemand hat Amadeus bewegt; der Ablauf wertet das
            # im naechsten Takt (neuer Fall, laufender Auftrag zaehlt nicht).
            self._unbidden_pending = True
        new_movement = (
            self._unbidden_last is None
            or now - self._unbidden_last[0] > self._unbidden.quiet_s)
        if new_movement:
            # Ausloesungen hoechstens die Ruhezeit auseinander sind eine
            # Bewegung (wie die Nachrechnung in raumfahrt_messung).
            self._unbidden_movements += 1
            line = (
                UNBIDDEN_DETECTED_LOG if self._unbidden_motion_loss
                else UNBIDDEN_SHADOW_LOG)
            self.get_logger().warn(
                f'{line}: waehrend der eigenen Bewegung beim Umsehen.'
                if distance is None else
                f'{line}: {distance:.3f} m, '
                f'{math.degrees(rotation):.1f} Grad.')
        self._unbidden_last = (now, distance, rotation)
        self._continuity.step(
            now=now, ready=self._last_ready is True,
            odom_fresh=self._odom_path(now) is not None,
            interrupted=UNBIDDEN_INTERRUPTION,
            timeout_s=self._pose_check_timeout)
        self._publish_continuity(only_on_change=True)
        if self._unbidden_motion_loss and self._unbidden_loss_applies():
            self._lose_by_unbidden_motion(now)

    def _unbidden_loss_applies(self):
        """Zusatz bewegung_scharf: entzieht diese Ausloesung die Freigabe?

        Ja, solange die Lage aus dem letzten Suchauftrag gilt: Treffer
        bestaetigt, seither einmal freigegeben, kein Verlust. Das ist die
        Phase localized und, nach einer Freigabe, auch unchecked und
        occluded (dort ist die Freigabe schon weg; der Verlust verhindert,
        dass zwei Proben confirmed an der falschen Stelle wieder freigeben).
        Nicht vor der ersten Freigabe eines Auftrags (die Suche laeuft wie
        heute) und nicht in den Phasen, in denen der Ablauf der Stufe suchen
        Bewegung ohne Befehl selbst wertet.
        """
        if (
                self._pose_check_hold.lost
                or self._global_state != 'completed'
                or not self._released_since_check_reset):
            return False
        if self._auto_relocalization:
            output = self._relocalization_output
            if output is None or output.phase in _RELOCALIZATION_OWN_PHASES:
                return False
        return True

    def _lose_by_unbidden_motion(self, now):
        """Verlust der Art unbidden: wie zwei Widerlegungen, sofort im Callback.

        ready false sofort (wie beim Verlust der Lagepruefung), bleibend bis
        zum naechsten Suchauftrag; mit Stufe suchen sucht der Ablauf nach
        Stillstand neu und leert die lokale Kostenkarte. Der Status geht
        sofort hinaus (Phase lost), damit der Missionsdienst keinen Auftrag
        auf die alte Lage annimmt. Der Waechter sendet nie Fahrbefehle.
        """
        self._pose_check_hold.lose(UNBIDDEN_LOSS_KIND, UNBIDDEN_LOSS_REASON)
        self._pose_check_result = (False, UNBIDDEN_LOSS_REASON, UNBIDDEN_LOSS_KIND)
        self._unbidden_losses += 1
        self._on_pose_check_lost(now)
        self._publish_continuity(only_on_change=True)
        if self._last_status_inputs is None:
            return
        _, reasons, pose_publishers = self._last_status_inputs
        self._publish_status(
            now, False, [*reasons, UNBIDDEN_LOSS_REASON], pose_publishers,
            loss_now=True)

    def _unbidden_motion_status(self, now):
        distance, rotation = self._unbidden.accumulated
        last = self._unbidden_last
        return {
            # Nur mit dem Zusatz bewegung_scharf true (entzieht die Freigabe).
            'affects_release': self._unbidden_motion_loss,
            'triggers': self._unbidden.triggers,
            'movements': self._unbidden_movements,
            'last': None if last is None else {
                'age_seconds': max(0.0, now - last[0]),
                'distance_m': last[1],
                'rotation_deg': (
                    None if last[2] is None else math.degrees(last[2])),
            },
            'accumulated': {
                'distance_m': distance, 'rotation_deg': math.degrees(rotation)},
            'commanded': self._unbidden.commanded(now),
            'gate_output_age_seconds': (
                None if self._gate_output_received is None
                else max(0.0, now - self._gate_output_received)),
        }

    def _odom_path(self, now):
        """Aufsummierter Weg, nur wenn die Odometrie frisch ist; sonst None."""
        if not self._fresh(self._odom_received, self._odom_timeout, now):
            return None
        return self._odom_path_m

    def _reset_pose_check(self, now, reason):
        """Neuer Suchauftrag oder Kartenwechsel: einziger Weg aus dem Verlust."""
        self._pose_check_hold.reset()
        self._pose_stamp_ns = None
        self._pose_check_minimum_stamp_ns = None
        self._pose_check_result = None
        self._pose_check_last_sample = None
        self._pose_check_last_at = None
        if self._unbidden_motion_loss:
            # Neue Lage: Bewegung ohne Befehl entzieht erst nach deren Freigabe.
            self._released_since_check_reset = False
        self._continuity.step(
            now=now, ready=False, odom_fresh=False, interrupted=reason,
            timeout_s=self._pose_check_timeout)
        self._publish_continuity(only_on_change=True)

    def _release_pose_check(self, now):
        """(frei, Grund, Art) der Halteregel; fail-closed bei Rechenfehler."""
        odom_path = self._odom_path(now)
        try:
            return self._pose_check_hold.release(
                now=now, odom_path_m=odom_path,
                previously_ready=self._last_ready is True,
                timeout_s=self._pose_check_timeout,
                bridge_distance_m=self._pose_check_bridge,
                refuted_count=self._pose_check_refuted_count,
                confirm_count=self._pose_check_confirm_count)
        except ValueError as error:
            return False, f'Lagepruefung nicht auswertbar: {error}', 'unchecked'

    def _on_pose_check(self, message):
        """Eine Probe der laufenden Lagepruefung (Lokalisierer, 2 Hz)."""
        now = time.monotonic()
        self._pose_check_received = now
        sample, error = decode_pose_check(
            message.data,
            expected_fingerprint=self._global_fingerprint,
            expected_generation=self._global_generation,
            expected_initialization_id=self._global_initialization_id,
            minimum_amcl_pose_stamp_ns=self._pose_check_minimum_stamp_ns)
        if sample is None:
            # Gehoert nicht zum Auftrag, zu alte AMCL-Pose oder Formfehler:
            # keine Probe; nach der Frist sperrt die Halteregel.
            self._pose_check_rejected = error
            return
        self._pose_check_rejected = None
        odom_path = self._odom_path(now)
        was_lost = self._pose_check_hold.lost
        previous_verdict = self._pose_check_hold.newest_verdict
        try:
            self._pose_check_hold.update(sample, now=now, odom_path_m=odom_path)
        except ValueError as error:
            self._pose_check_rejected = f'Probe nicht auswertbar: {error}'
            return
        self._pose_check_last_sample = sample
        self._pose_check_last_at = now
        # Direkt nach jeder Probe werten, nicht erst im naechsten Takt.
        self._pose_check_result = self._release_pose_check(now)
        free = self._pose_check_result[0]
        self._continuity.sample(
            sample.verdict, now=now,
            ready=self._last_ready is True and free,
            odom_fresh=odom_path is not None,
            timeout_s=self._pose_check_timeout)
        if self._pose_check_hold.lost and not was_lost:
            self._on_pose_check_lost(now)
        self._publish_continuity(only_on_change=True)
        newest = self._pose_check_hold.newest_verdict
        if newest != previous_verdict and newest != 'confirmed':
            self._publish_status_after_sample(now)

    def _publish_status_after_sample(self, now):
        """Status sofort nach einem Urteilswechsel senden (Entscheidung 3.12 d).

        Sonst sendet der Waechter nur im Takt (publish_rate_hz), und der
        Missionsdienst nahm bis zu einem Takt nach einer Probe refuted noch
        einen Auftrag an; Fahrbefehle erreichten den Antrieb bis zur zweiten
        Probe (Simulation wf_pruefen). Gesendet wird mit Freigabe und Gruenden
        des letzten Takts und den frischen Feldern der Lagepruefung; der
        Ablauf wird hier nicht weitergeschaltet (das bleibt dem Takt). Nur,
        solange die Halteregel weiter freigibt: Sperrt sie, hat der Callback
        schon ready false gesendet, und der naechste Takt meldet den Verlust
        mit der Phase des Ablaufs. Diese Meldung erteilt nie eine Freigabe.

        Nur fuer Wechsel, die die Annahme einschraenken (refuted, skipped,
        supported, occluded), nie fuer einen Wechsel zu confirmed: Freigabe
        und Gruende stammen aus dem letzten Takt, und Streuung, map->odom und
        Kartenstatus prueft nur der Takt. Ein frisches confirmed mit alter
        Freigabe liesse sonst einen Auftrag zu, den der Takt davor und der
        Takt danach ablehnen (Gegenpruefung 1af7d62). Der Wechsel zu
        confirmed wartet hoechstens einen Takt.
        """
        if self._last_status_inputs is None:
            return
        result = self._pose_check_result
        if result is None or not result[0]:
            return
        ready, reasons, pose_publishers = self._last_status_inputs
        self._publish_status(now, ready, list(reasons), pose_publishers)

    def _loss_clear_reason(self):
        # "verloren" nur, wenn die Lage widerlegt ist (Entscheidung 3.12 a)
        # oder Amadeus ohne Fahrbefehl bewegt wurde (Zusatz bewegung_scharf).
        if self._pose_check_hold.lost_kind == 'refuted':
            return 'Standort verloren'
        if self._pose_check_hold.lost_kind == UNBIDDEN_LOSS_KIND:
            return 'Standort verloren, ohne Fahrbefehl bewegt'
        return 'Standort nicht mehr streng bestaetigt'

    def _log_pose_check_lost(self, reason):
        # Mit Stufe suchen fuehrt nicht nur der Neustart aus dem Verlust.
        # "verloren" nur, wenn die Lage widerlegt ist (Entscheidung 3.12 a).
        if self._auto_relocalization:
            line = RELOCALIZATION_LOSS_LOG
        elif self._pose_check_hold.lost_kind == 'refuted':
            line = POSE_CHECK_LOST_LOG
        elif self._pose_check_hold.lost_kind == UNBIDDEN_LOSS_KIND:
            line = UNBIDDEN_LOSS_LOG
        else:
            line = POSE_CHECK_UNCONFIRMED_LOG
        self.get_logger().warn(f'{line}: {reason}')

    def _on_pose_check_lost(self, now):
        """Verlust: Freigabe sofort weg (wie beim Kartenwechsel), bleibend."""
        reason = self._pose_check_hold.lost_reason
        self._log_pose_check_lost(reason)
        if self._last_ready is True:
            self._ready_publisher.publish(Bool(data=False))
            self._last_ready = False
            self.get_logger().warn('Lokalisierung GESPERRT: ' + reason)
        self._continuity.step(
            now=now, ready=False, odom_fresh=False,
            interrupted='Standort verloren',
            timeout_s=self._pose_check_timeout)
        if self._auto_relocalization:
            # Erst der Halt (oben), dann die Kostenkarte; asynchron.
            self._clear_local_costmap(now, self._loss_clear_reason())

    def _evaluate_pose_check(self, now):
        """Grund aus der Halteregel oder None; nur im Zustand completed."""
        was_lost = self._pose_check_hold.lost
        free, reason, kind = self._release_pose_check(now)
        if kind == 'stale' and self._pose_check_rejected:
            reason = f'{reason} (zuletzt verworfen: {self._pose_check_rejected})'
        self._pose_check_result = (free, reason, kind)
        if self._pose_check_hold.lost and not was_lost:
            self._log_pose_check_lost(reason)
            if self._auto_relocalization:
                # Erst nach dem Senden von ready false in diesem Takt.
                self._costmap_clear_due = self._loss_clear_reason()
        return None if free else reason

    def _publish_continuity(self, *, only_on_change=False):
        text = continuity_epoch_text(self._continuity.epoch)
        if only_on_change and text == self._published_epoch:
            return
        self._continuity_publisher.publish(String(data=text))
        self._published_epoch = text

    def _pose_check_status(self, now, ready, reasons):
        """Neue Statusbloecke der Stufe pruefen (nur mit Schalter)."""
        hold = self._pose_check_hold
        result = self._pose_check_result
        kind = None if result is None else result[2]
        if ready:
            phase, loss_kind, loss_reason = 'localized', 'none', None
        elif hold.lost:
            phase, loss_kind, loss_reason = 'lost', hold.lost_kind, hold.lost_reason
        elif self._global_state != 'completed':
            phase, loss_kind = 'start', 'other'
            loss_reason = reasons[0] if reasons else None
        elif self._pose_check_other_reasons or result is None or result[0]:
            # Ein heutiger Grund sperrt (er geht vor): Lage nicht widerlegt.
            phase, loss_kind = 'unchecked', 'other'
            loss_reason = reasons[0] if reasons else None
        else:
            phase = 'occluded' if kind == 'occluded' else 'unchecked'
            loss_kind, loss_reason = kind, result[1]
        latest = hold.latest
        odom_path = self._odom_path(now)
        distance = hold.distance_since_confirmed(odom_path)

        def age(stamp):
            return None if stamp is None else max(0.0, now - stamp)

        return {
            'phase': phase,
            'loss': {'kind': loss_kind, 'reason': loss_reason},
            'pose_check': {
                'kind': kind,
                'reason': None if result is None else result[1],
                'lost': hold.lost,
                'lost_kind': hold.lost_kind,
                'verdict': None if latest is None else latest.verdict,
                'sequence': None if latest is None else latest.sequence,
                'age_seconds': age(hold.latest_at),
                # Juengste Probe ueberhaupt, auch "skipped": Ein neuer
                # Auftrag nur, wenn sie bestaetigt (mission_manager).
                'newest_verdict': hold.newest_verdict,
                'newest_age_seconds': age(hold.newest_at),
                'endpoint_within_0_15_m_ratio': (
                    None if latest is None else latest.endpoint_ratio),
                'supported_ratio': (
                    None if latest is None else latest.supported_ratio),
                'informative_points': (
                    None if latest is None else latest.informative_points),
                'confirmed_run': hold.confirmed_run,
                'refuted_run': hold.refuted_run,
                'last_confirmed_age_seconds': age(hold.last_confirmed_at),
                'distance_since_confirmed_m': distance,
                'last_skipped_reason': hold.last_skipped_reason,
                'rejected': self._pose_check_rejected,
                'message_age_seconds': age(self._pose_check_received),
                'bound_to_amcl_pose': self._pose_check_minimum_stamp_ns is not None,
                'odom_fresh': odom_path is not None,
                'odom_path_m': self._odom_path_m,
                'timeout_s': self._pose_check_timeout,
                'bridge_distance_m': self._pose_check_bridge,
            },
            'continuity': {
                'epoch': self._continuity.epoch,
                'started': self._continuity.started,
                'ended_reason': self._continuity.ended_reason,
            },
        }

    # ------------------------------------------------------------------
    # Paket Wiederfinden, Stufe suchen (nur mit auto_relocalization)
    # ------------------------------------------------------------------
    def _order_exhaustion(self):
        """no_fit, ambiguous, unknown oder None fuer den laufenden Auftrag."""
        return global_scan_exhaustion(
            self._global_scan_status_data,
            expected_fingerprint=self._global_fingerprint,
            expected_generation=self._global_generation,
            expected_initialization_id=self._global_initialization_id,
            minimum_score=self._global_scan_minimum_score,
            minimum_endpoint_ratio=self._global_scan_minimum_endpoint_ratio)

    def _relocalization_step_inputs(self, now, pre_ready):
        """Was der Waechter in diesem Takt weiss (PolicyInputs)."""
        hold = self._pose_check_hold
        result = self._pose_check_result
        if pre_ready:
            loss = 'none'
        elif hold.lost:
            loss = (
                hold.lost_kind if hold.lost_kind in _RELOCALIZATION_LOSS_KINDS
                else 'other')
        elif (
                not self._pose_check_other_reasons and result is not None
                and result[2] == 'occluded'):
            loss = 'occluded'
        else:
            loss = 'other'
        exhaustion = None
        if self._global_state == 'completed':
            order = 'accepted'
        elif self._global_state == 'scan_matching':
            exhaustion = self._order_exhaustion()
            order = 'running' if exhaustion is None else 'exhausted'
        else:
            order = 'none'
        self._relocalization_order_result = exhaustion
        # Urteil der juengsten frischen Probe zum aktuellen Auftrag (auch
        # ausgesetzt); "Suche hier moeglich" nur aus einer gewerteten Probe.
        latest = self._pose_check_last_sample
        if latest is None or not self._fresh(
                self._pose_check_last_at, self._pose_check_timeout, now):
            latest = None
        judged = hold.latest
        if judged is None or not self._fresh(
                hold.latest_at, self._pose_check_timeout, now):
            judged = None
        standing = self._odom_standing is True
        if self._unbidden_motion_loss and self._unbidden_pending:
            # Zusatz bewegung_scharf: Ein Takt mit eben erkannter Bewegung ohne
            # Befehl ist nie Stillstand, auch wenn das Schieben zwischen zwei
            # Takten begann und endete; die neue Suche wartet so die volle
            # Stillstandszeit nach der Bewegung ab.
            standing = False
        return PolicyInputs(
            now=now, ready=pre_ready, loss=loss,
            initial_start=not self._released_since_binding,
            order=order, order_no_fit=exhaustion == 'no_fit',
            check_verdict=None if latest is None else latest.verdict,
            search_possible_here=(
                None if judged is None else judged.search_possible_here),
            odom_fresh=self._odom_path(now) is not None,
            standing=standing,
            odom_path_m=self._odom_path_m,
            commanded_motion=self._commanded_since_release,
            unbidden=self._unbidden_pending,
            **self._look_around_inputs(now))

    def _step_relocalization(self, now, reasons):
        """Ablauf je Takt; Grund, der die Freigabe zusaetzlich haelt, oder None.

        Haelt der Ablauf seit dem vorigen Takt (Phasen lost, view_blocked,
        pausing, looking_around, needs_help), sieht er keine Freigabe: Eine
        spaete Annahme eines verworfenen Auftrags gibt nie frei und haelt den
        Ablauf nie an. Aus diesen Phasen fuehrt nur ein neuer Suchauftrag.
        """
        previous = self._relocalization_output
        held = previous is not None and previous.hold
        pre_ready = not reasons and not held
        inputs = self._relocalization_step_inputs(now, pre_ready)
        self._unbidden_pending = False
        self._relocalization_inputs = inputs
        try:
            output = self._relocalization.step(inputs)
        except ValueError as error:
            # fail-closed: der Ablauf ist nicht auswertbar, die Freigabe bleibt
            # weg; der vorige Stand bleibt im Status.
            self._relocalization_error = f'Wiederfinden nicht auswertbar: {error}'
            return self._relocalization_error
        self._relocalization_error = None
        self._relocalization_output = output
        self._log_relocalization_change(previous, output)
        if output.start_order:
            self._start_relocalization_order(output)
            return output.reason
        # In "braucht Hilfe" sucht nur die beharrliche Suche (hold false).
        searching = output.phase == 'searching' or (
            output.phase == 'needs_help' and not output.hold)
        if (
                searching
                and self._global_state == 'completed'
                and self._costmap_cleared_generation != self._global_generation):
            # Der neue Suchtreffer ist bestaetigt: Marken, die seit dem
            # Verlust an der falschen Stelle entstanden (etwa beim Schieben),
            # vor der Freigabe verwerfen (Entscheidung 3.12 b).
            self._costmap_cleared_generation = self._global_generation
            self._costmap_clear_due = 'Suchtreffer bestaetigt'
        if output.hold:
            return output.reason
        return None

    def _start_relocalization_order(self, output):
        """Neuer Vollscan-Auftrag im Stand (Entwurf 3.2 Schritt 2)."""
        self._restart_global_initialization(
            scan_error='Wiederfinden verlangt neuen Vollscan-Abgleich',
            pose_error='Wiederfinden verlangt eine neue Vollscan-Startpose',
            tf_error='Wiederfinden verlangt eine neue Vollscan-Startpose',
            log=(
                f'{RELOCALIZATION_ORDER_LOG} {output.failed_orders + 1} von '
                f'{output.orders_max} (Fall {output.episode}): globale '
                'AMCL-Initialisierung wird im Stand fail-closed wiederholt.'),
            interruption='Neuer Suchauftrag')

    def _log_relocalization_change(self, previous, output):
        if previous is not None and previous.phase == output.phase:
            return
        logger = self.get_logger()
        logger.warn(
            f'{RELOCALIZATION_PHASE_LOG} {output.phase}: '
            f'{output.reason or "Standort bestaetigt"}')
        if output.phase == 'needs_help':
            logger.warn(f'{RELOCALIZATION_NEEDS_HELP_LOG}: {output.reason}')
        elif output.phase == 'localized' and output.reason:
            logger.warn(f'{RELOCALIZATION_RECOVERED_LOG}.')

    def _clear_local_costmap(self, now, reason):
        """Lokale Kostenkarte leeren (Nav2-Dienst), asynchron.

        Ein Fehlschlag wird gemeldet (Log, Status) und blockiert nie den
        Halt: ready false ist vorher gesendet, hier wird nie gewartet, und
        keine Ausnahme verlaesst diese Funktion.
        """
        previous = self._costmap_clear
        if previous is not None and previous['result'] == 'pending':
            self._finish_costmap_clear(
                previous, now, False, 'keine Antwort bis zur naechsten Anfrage')
        self._costmap_requests += 1
        entry = {
            'request': self._costmap_requests, 'reason': reason,
            'requested_at': now, 'result': 'pending', 'detail': None,
            'finished_at': None,
        }
        self._costmap_clear = entry
        self.get_logger().warn(
            f'{COSTMAP_CLEAR_LOG} ({reason}) ueber {self._costmap_service}.')
        try:
            if not self._costmap_client.service_is_ready():
                self._finish_costmap_clear(
                    entry, now, False, 'Dienst nicht verfuegbar')
                return
            future = self._costmap_client.call_async(
                self._costmap_request_type())
            future.add_done_callback(
                lambda done, entry=entry: self._on_costmap_cleared(entry, done))
        except Exception as error:  # noqa: BLE001 - nie den Waechter anhalten
            self._finish_costmap_clear(
                entry, now, False, f'Aufruf fehlgeschlagen: {error}')

    def _on_costmap_cleared(self, entry, future):
        if entry is not self._costmap_clear or entry['result'] != 'pending':
            return  # spaete Antwort einer schon gewerteten Anfrage
        now = time.monotonic()
        try:
            if future.cancelled():
                self._finish_costmap_clear(entry, now, False, 'Aufruf abgebrochen')
                return
            future.result()
        except Exception as error:  # noqa: BLE001
            self._finish_costmap_clear(entry, now, False, f'Fehler: {error}')
            return
        self._finish_costmap_clear(entry, now, True, None)

    def _finish_costmap_clear(self, entry, now, ok, detail):
        entry['result'] = 'ok' if ok else 'failed'
        entry['detail'] = detail
        entry['finished_at'] = now
        if ok:
            self.get_logger().info(f'{COSTMAP_CLEARED_LOG} ({entry["reason"]}).')
            return
        self._costmap_failures += 1
        self.get_logger().warn(
            f'{COSTMAP_CLEAR_FAILED_LOG} ({entry["reason"]}): {detail}. '
            'Der Halt bleibt davon unberuehrt.')

    def _after_ready_published(self, now, ready):
        """Stufe suchen, nach dem Senden von ready in diesem Takt."""
        if ready and self._last_ready is not True:
            self._released_since_binding = True
            self._commanded_since_release = False
        due, self._costmap_clear_due = self._costmap_clear_due, None
        if due is not None:
            self._clear_local_costmap(now, due)
        entry = self._costmap_clear
        if (
                entry is not None and entry['result'] == 'pending'
                and now - entry['requested_at'] > self._status_timeout):
            self._finish_costmap_clear(
                entry, now, False,
                f'keine Antwort in {self._status_timeout:.1f} s')

    def _relocalization_status(self, now):
        """Block relocalization (nur mit Schalter); Felder fuer den
        mission_manager: failed_orders, orders_max, look_around_step,
        look_around_steps, help_text."""
        output = self._relocalization_output
        inputs = self._relocalization_inputs
        entry = self._costmap_clear

        def age(stamp):
            return None if stamp is None else max(0.0, now - stamp)

        help_text = None
        if output is not None and output.phase == 'needs_help':
            help_text = output.reason.removeprefix('Braucht Hilfe: ')
        persistent = {
            'persistent': True,
            'step_follows': output is not None and output.step_follows,
        } if self._relocalization.persistent else {}
        return {
            **persistent,
            'phase': None if output is None else output.phase,
            'cause': None if output is None else (output.cause or None),
            'reason': None if output is None else (output.reason or None),
            'episode': None if output is None else output.episode,
            'failed_orders': None if output is None else output.failed_orders,
            'orders_max': None if output is None else output.orders_max,
            'look_around_step': (
                None if output is None else output.look_around_step),
            'look_around_steps': (
                self._relocalization.look_around_steps
                if self._allow_look_around else None),
            'help_reason': None if output is None else (output.help_reason or None),
            'help_text': help_text,
            'hold': None if output is None else output.hold,
            'displacement_suspected': (
                None if output is None else output.displacement_suspected),
            'order': None if inputs is None else inputs.order,
            'order_result': self._relocalization_order_result,
            'check_verdict': None if inputs is None else inputs.check_verdict,
            'search_possible_here': (
                None if inputs is None else inputs.search_possible_here),
            'standing': None if inputs is None else inputs.standing,
            'initial_start': not self._released_since_binding,
            'error': self._relocalization_error,
            'local_costmap_clear': {
                'service': self._costmap_service,
                'requests': self._costmap_requests,
                'failures': self._costmap_failures,
                'result': None if entry is None else entry['result'],
                'reason': None if entry is None else entry['reason'],
                'detail': None if entry is None else entry['detail'],
                'age_seconds': None if entry is None else age(entry['requested_at']),
            },
        }

    def _current_fingerprints(self):
        return {
            binding.fingerprint
            for binding in (self._map_binding, self._semantic_binding)
            if binding is not None
        }

    def _reset_global_initialization_for_binding_change(self):
        if self._global_fingerprint is None:
            if self._auto_relocalization:
                self._reset_relocalization_while_waiting()
            return
        current_fingerprints = self._current_fingerprints()
        if not any(
                fingerprint != self._global_fingerprint
                for fingerprint in current_fingerprints):
            return
        self._restart_global_initialization(
            scan_error='Kartenwechsel verlangt neuen Vollscan-Abgleich',
            pose_error='Kartenwechsel verlangt eine neue Vollscan-Startpose',
            tf_error='Kartenwechsel verlangt eine neue Vollscan-Startpose',
            log=(
                'Kartenfingerabdruck geaendert: globale AMCL-Initialisierung '
                'wird fail-closed wiederholt.'),
            interruption='Kartenwechsel')
        if self._auto_relocalization:
            self._reset_relocalization_case()

    def _reset_relocalization_case(self):
        """Kartenwechsel: neuer Fall, Ablauf wie nach dem Start (Entwurf 3.2)."""
        self._relocalization.reset()
        self._relocalization_output = None
        self._released_since_binding = False
        self._commanded_since_release = False
        self._unbidden_pending = False
        # Der Fall gehoert erst wieder zu einer Karte, wenn der naechste
        # Auftrag startet (_maybe_start_global_localization).
        self._relocalization_fingerprint = None

    def _reset_relocalization_while_waiting(self):
        """Kartenwechsel zwischen Suchauftrag und dessen Start (waiting).

        Der Suchauftrag des Ablaufs verwirft den Fingerabdruck
        (_restart_global_initialization); der heutige Vergleich oben sieht
        einen Kartenwechsel in diesem Fenster nicht. Gemessen wird deshalb
        an der Karte des Falls: Weicht eine Bindung von ihr ab, beginnt ein
        neuer Fall wie nach dem Start (Entwurf 3.2), statt gescheiterte
        Auftraege und "schon freigegeben" der alten Karte mitzunehmen
        (Gegenpruefung W5). Der Auftrag selbst ist schon verworfen.
        """
        case_fingerprint = self._relocalization_fingerprint
        if case_fingerprint is None:
            return
        if not any(
                fingerprint != case_fingerprint
                for fingerprint in self._current_fingerprints()):
            return
        self.get_logger().warn(
            f'{RELOCALIZATION_MAP_CHANGE_LOG}: neuer Fall wie nach dem Start.')
        self._reset_relocalization_case()

    def _restart_global_initialization(
            self, *, scan_error, pose_error, tf_error, log, interruption):
        """Bisherigen Suchauftrag verwerfen, fail-closed (Entwurf W2).

        Einzige Ruecksetzroutine: neue Generation, Zustand ``waiting``,
        Treffer, AMCL-Pose und map->odom-Fenster verworfen, ``ready false``
        sofort gesendet. Der naechste Takt startet den neuen Vollscan-Auftrag
        (_maybe_start_global_localization), sobald seine Voraussetzungen
        gelten. Mit Lagepruefung beginnt die Halteregel von vorn
        (``interruption`` beendet die Epoche der Stetigkeit).
        """
        self._global_generation += 1
        self._global_state = 'waiting'
        self._global_fingerprint = None
        self._global_initialization_id = None
        self._global_request_time = None
        self._global_scan_match = None
        self._global_scan_error = scan_error
        self._global_scan_verified_id = None
        self._pose_received = None
        self._pose_quality = None
        self._pose_xy_yaw = None
        self._pose_error = pose_error
        self._tf_samples.clear()
        self._tf_error = tf_error
        self._tf_stamp_age = None
        self._ready_publisher.publish(Bool(data=False))
        self._last_ready = False
        self.get_logger().warn(log)
        if self._continuous_pose_check:
            self._reset_pose_check(time.monotonic(), interruption)

    def _maybe_start_global_localization(self, now):
        if not self._auto_global or self._global_state != 'waiting':
            return
        prerequisites = (
            self._fresh(self._map_received, self._status_timeout, now)
            and self._fresh(self._semantic_received, self._status_timeout, now)
            and matching_bindings(self._map_binding, self._semantic_binding)
            and self._fresh(self._scan_received, self._scan_timeout, now)
            and self.count_publishers(self._pose_topic) == 1
        )
        if not prerequisites:
            return
        # Nav2 Humble bietet den Dienst schon an, bevor AMCL seine Karte
        # zwingend empfangen hat. Sein globaler Callback dereferenziert die
        # interne Karte ohne Nullpruefung. Deshalb wird hier kein nativer
        # Partikelreset mehr aufgerufen: Der kartenfeste Vollscan erzeugt die
        # einzige Startpose und AMCL muss sie anschliessend rueckbestaetigen.
        self._global_state = 'scan_matching'
        self._global_generation += 1
        self._global_fingerprint = self._map_binding.fingerprint
        if self._auto_relocalization:
            # Karte des laufenden Falls (fuer einen Kartenwechsel, waehrend
            # ein Suchauftrag auf seinen Start wartet).
            self._relocalization_fingerprint = self._global_fingerprint
        self._global_initialization_id = uuid.uuid4().hex
        self._global_request_time = now
        self._global_scan_match = None
        self._global_scan_error = 'Warte auf kartenfesten Vollscan-Abgleich'
        self._global_scan_verified_id = None
        self._pose_received = None
        self._pose_quality = None
        self._pose_xy_yaw = None
        self._pose_error = 'Warte auf die von AMCL bestaetigte Vollscan-Startpose'
        self._tf_samples.clear()
        self.get_logger().warn(
            'Kartenfeste Vollscan-Initialisierung gestartet; AMCL erhaelt '
            'erst nach eindeutigem Treffer eine Startpose.')
        if self._continuous_pose_check:
            self._reset_pose_check(now, 'Neuer Suchauftrag')

    def _sample_map_to_odom(self, now):
        if (
                self._global_state != 'completed'
                or self._pose_received is None
                or self._global_request_time is None
                or self._pose_received < self._global_request_time):
            return
        try:
            transform = self._tf_buffer.lookup_transform('map', 'odom', Time())
        except TransformException as error:
            self._tf_error = f'map->odom nicht verfuegbar: {error}'
            return
        translation = transform.transform.translation
        rotation = transform.transform.rotation
        values = (
            translation.x, translation.y,
            rotation.x, rotation.y, rotation.z, rotation.w)
        if not all(math.isfinite(value) for value in values):
            self._tf_error = 'map->odom enthaelt nicht-endliche Werte'
            return
        stamp_ns = (
            int(transform.header.stamp.sec) * 1_000_000_000
            + int(transform.header.stamp.nanosec)
        )
        if stamp_ns <= 0:
            self._tf_error = (
                'map->odom hat keinen dynamischen Zeitstempel; statischer '
                'Platzhalter oder ungueltiger Transform')
            self._tf_stamp_age = None
            return
        ros_now_ns = self.get_clock().now().nanoseconds
        stamp_age = (ros_now_ns - stamp_ns) / 1_000_000_000.0
        # AMCL datiert den Transform um transform_tolerance in die Zukunft.
        # Ein alter Cache oder ein statischer Nullstempel darf aber nie als
        # laufende Lokalisierung gelten.
        if stamp_age > self._tf_timeout or stamp_age < -self._tf_timeout:
            self._tf_error = (
                f'map->odom-Zeitstempel ist unplausibel ({stamp_age:.2f} s)')
            self._tf_stamp_age = stamp_age
            return
        self._tf_stamp_age = stamp_age
        yaw = math.atan2(
            2.0 * (rotation.w * rotation.z + rotation.x * rotation.y),
            1.0 - 2.0 * (rotation.y * rotation.y + rotation.z * rotation.z))
        self._tf_samples.append((now, translation.x, translation.y, yaw))
        cutoff = now - self._stability_window
        while self._tf_samples and self._tf_samples[0][0] < cutoff:
            self._tf_samples.popleft()
        self._tf_error = ''

    def _evaluate_global_scan(self, now):
        if not self._require_global_scan_match:
            self._global_scan_error = 'Vollscan-Abgleich ist deaktiviert'
            return None
        if not self._fresh(
                self._global_scan_received, self._global_scan_timeout, now):
            self._global_scan_match = None
            self._global_scan_error = 'Vollscan-Status fehlt oder ist veraltet'
            return self._global_scan_error
        match, error = decode_global_scan_match(
            self._global_scan_status_data,
            expected_fingerprint=self._global_fingerprint,
            expected_generation=self._global_generation,
            expected_initialization_id=self._global_initialization_id,
            minimum_score=self._global_scan_minimum_score,
            minimum_endpoint_ratio=self._global_scan_minimum_endpoint_ratio,
            minimum_score_ratio=self._global_scan_minimum_score_ratio,
            proof_holds=self._proof_holds)
        self._global_scan_match = match
        self._global_scan_error = error or ''
        if error:
            return error
        if self._global_scan_verified_id == self._global_initialization_id:
            self._global_state = 'completed'
            return None
        if self._pose_xy_yaw is None:
            self._global_scan_error = (
                'AMCL-Pose zur Bestaetigung des Vollscan-Treffers fehlt')
            return self._global_scan_error
        confirmed, reason = pose_matches_global_scan(
            *self._pose_xy_yaw, match,
            maximum_position_error_m=self._global_scan_maximum_seed_error,
            maximum_yaw_error_rad=self._global_scan_maximum_seed_yaw)
        if not confirmed:
            self._global_scan_error = reason
            return reason
        self._global_scan_verified_id = self._global_initialization_id
        self._global_state = 'completed'
        self._global_scan_error = ''
        if self._continuous_pose_check:
            # Proben zaehlen erst ab der AMCL-Pose, die den Treffer eben
            # bestaetigt hat; eine aeltere Pose wertet noch die alte Lage.
            self._pose_check_minimum_stamp_ns = self._pose_stamp_ns
        self.get_logger().warn(
            'AMCL hat den eindeutigen globalen Vollscan-Treffer bestaetigt.')
        return None

    def _evaluate(self, now):
        reasons = []
        if not self._fresh(self._map_received, self._status_timeout, now):
            reasons.append('Kartenmanager-Status fehlt oder ist veraltet')
        elif self._map_binding is None:
            reasons.append(self._map_error)
        if not self._fresh(self._semantic_received, self._status_timeout, now):
            reasons.append('Semantik-Status fehlt oder ist veraltet')
        elif self._semantic_binding is None:
            reasons.append(self._semantic_error)
        if not matching_bindings(self._map_binding, self._semantic_binding):
            reasons.append('Metrische und semantische Karte stimmen nicht ueberein')
        if not self._fresh(self._scan_received, self._scan_timeout, now):
            reasons.append('Normalisierter LiDAR-Scan fehlt oder ist veraltet')
        pose_publishers = self.count_publishers(self._pose_topic)
        if pose_publishers != 1:
            reasons.append(
                f'AMCL braucht genau einen Pose-Publisher; gefunden: {pose_publishers}')
        global_scan_reason = self._evaluate_global_scan(now)
        if global_scan_reason:
            reasons.append(global_scan_reason)
        if self._global_state != 'completed':
            reasons.append(
                f'Globale AMCL-Initialisierung ist nicht abgeschlossen '
                f'({self._global_state})')
        elif not initialization_matches_bindings(
                self._map_binding,
                self._semantic_binding,
                self._global_fingerprint):
            reasons.append(
                'Globale AMCL-Initialisierung gehoert nicht zur aktuellen Karte')
        if (
                self._pose_received is None
                or self._global_request_time is None
                or self._pose_received < self._global_request_time):
            reasons.append('AMCL-Pose nach Vollscan-Initialisierung fehlt')
        elif self._pose_error:
            reasons.append(self._pose_error)
        maintaining = self._last_ready is True
        (
            self._stability_translation_limit,
            self._stability_yaw_limit,
        ) = transform_stability_hysteresis_limits(
            maintaining,
            acquire_translation_m=self._stability_maximum_translation,
            acquire_yaw_rad=self._stability_maximum_yaw,
            release_translation_m=self._stability_release_maximum_translation,
            release_yaw_rad=self._stability_release_maximum_yaw)
        self._stability_limit_mode = 'maintain' if maintaining else 'acquire'
        (
            self._tf_window_duration,
            self._tf_window_translation,
            self._tf_window_yaw,
        ) = transform_window_motion(tuple(self._tf_samples))
        stable, stability_reason = transform_window_stable(
            tuple(self._tf_samples),
            minimum_duration_s=self._stability_window * 0.8,
            minimum_samples=self._stability_minimum_samples,
            maximum_translation_m=self._stability_translation_limit,
            maximum_yaw_rad=self._stability_yaw_limit)
        if not stable:
            reasons.append(self._tf_error or stability_reason)
        if self._continuous_pose_check:
            # Zusaetzliche Bedingung (Stufe pruefen): kann die Freigabe nur
            # entziehen; jeder heutige Grund steht davor und geht vor.
            self._pose_check_other_reasons = bool(reasons)
            self._pose_check_result = None
            if self._global_state == 'completed':
                pose_check_reason = self._evaluate_pose_check(now)
                if pose_check_reason:
                    reasons.append(pose_check_reason)
        if self._auto_relocalization:
            # Stufe suchen: Der Ablauf kann die Freigabe nur zusaetzlich
            # halten; jeder Grund davor geht vor.
            relocalization_reason = self._step_relocalization(now, reasons)
            if relocalization_reason:
                reasons.append(relocalization_reason)
        return not reasons, reasons, pose_publishers

    def _tick(self):
        now = time.monotonic()
        self._maybe_start_global_localization(now)
        self._sample_map_to_odom(now)
        ready, reasons, pose_publishers = self._evaluate(now)
        self._ready_publisher.publish(Bool(data=ready))
        if self._auto_relocalization:
            self._after_ready_published(now, ready)
        if self._allow_look_around:
            self._publish_look_around_window(now)
        if self._unbidden_motion_loss and ready:
            self._released_since_check_reset = True
        self._last_status_inputs = (ready, tuple(reasons), pose_publishers)
        if self._continuous_pose_check:
            self._continuity.step(
                now=now, ready=ready,
                odom_fresh=self._odom_path(now) is not None,
                interrupted=None, timeout_s=self._pose_check_timeout)
            self._publish_continuity()
        self._publish_status(now, ready, reasons, pose_publishers)
        if ready != self._last_ready:
            self.get_logger().warn(
                'Lokalisierung FREIGEGEBEN'
                if ready else (
                    'Lokalisierung GESPERRT: '
                    + '; '.join(reasons)))
            self._last_ready = ready

    def _publish_status(self, now, ready, reasons, pose_publishers, *,
                        loss_now=False):
        """Status senden; ``loss_now``: Verlust eben im Callback (Zusatz
        bewegung_scharf), der Ablauf hat ihn noch nicht gewertet: Phase der
        Stufe pruefen (lost), nicht die des letzten Takts."""
        quality = None
        if self._pose_quality is not None:
            quality = {
                'x_stddev_m': self._pose_quality.x_stddev_m,
                'y_stddev_m': self._pose_quality.y_stddev_m,
                'yaw_stddev_deg': math.degrees(
                    self._pose_quality.yaw_stddev_rad),
            }
        payload = {
            'schema_version': 1,
            'ready': ready,
            'state': 'localized' if ready else 'converging',
            'reasons': reasons,
            'map_fingerprint': (
                None if self._map_binding is None
                else self._map_binding.fingerprint),
            'global_initialization': self._global_state,
            'global_initialization_fingerprint': self._global_fingerprint,
            'global_initialization_generation': self._global_generation,
            'global_initialization_id': self._global_initialization_id,
            'global_scan_match': {
                'required': self._require_global_scan_match,
                'verified': (
                    self._global_scan_verified_id is not None
                    and self._global_scan_verified_id
                    == self._global_initialization_id),
                'error': self._global_scan_error or None,
                'age_seconds': (
                    None if self._global_scan_received is None
                    else max(0.0, now - self._global_scan_received)),
                'score': (
                    None if self._global_scan_match is None
                    else self._global_scan_match.score),
                'endpoint_within_0_15_m_ratio': (
                    None if self._global_scan_match is None
                    else self._global_scan_match.endpoint_ratio),
                'score_ratio': (
                    None if self._global_scan_match is None
                    else self._global_scan_match.score_ratio),
            },
            'scan_valid_rays': self._scan_valid_rays,
            'amcl_pose_publishers': pose_publishers,
            'covariance': quality,
            'amcl_pose_age_seconds': (
                None if self._pose_received is None
                else max(0.0, now - self._pose_received)),
            'covariance_limits': {
                'mode': self._pose_limit_mode,
                'position_stddev_m': self._pose_position_limit,
                'yaw_stddev_deg': math.degrees(self._pose_yaw_limit),
            },
            'map_to_odom_samples': len(self._tf_samples),
            'map_to_odom_stamp_age_seconds': self._tf_stamp_age,
            'map_to_odom_window': {
                'duration_seconds': self._tf_window_duration,
                'translation_m': self._tf_window_translation,
                'yaw_deg': math.degrees(self._tf_window_yaw),
            },
            'transform_stability_limits': {
                'mode': self._stability_limit_mode,
                'translation_m': self._stability_translation_limit,
                'yaw_deg': math.degrees(self._stability_yaw_limit),
            },
            'time': time.time(),
        }
        if self._continuous_pose_check:
            payload.update(self._pose_check_status(now, ready, reasons))
        if self._auto_relocalization:
            # Phase des Ablaufs (Entwurf Abschnitt 3); localized genau mit
            # ready, wie in Stufe pruefen. Ist der Ablauf nicht auswertbar,
            # bleibt die Phase der Stufe pruefen (ready ist dann false).
            if (
                    not loss_now
                    and self._relocalization_output is not None
                    and self._relocalization_error is None):
                payload['phase'] = self._relocalization_output.phase
            payload['relocalization'] = self._relocalization_status(now)
        if self._unbidden_motion_watch:
            payload['unbidden_motion'] = self._unbidden_motion_status(now)
        if self._allow_look_around:
            payload['look_around'] = self._look_around_status_block(now)
        self._status_publisher.publish(
            String(data=json.dumps(payload, ensure_ascii=False)))


def main(args=None):
    rclpy.init(args=args)
    node = LocalizationGuard()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        # Humble kann beim globalen SIGINT waehrend take_message() statt der
        # vorgesehenen ExternalShutdownException einen RuntimeError werfen
        # (K-6v zweimal). Im laufenden Kontext bleibt er sichtbar.
        if rclpy.ok():
            raise
    finally:
        if rclpy.ok():
            try:
                node._ready_publisher.publish(Bool(data=False))
            except RCLError:
                pass
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

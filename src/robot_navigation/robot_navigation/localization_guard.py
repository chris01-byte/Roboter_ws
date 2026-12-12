#!/usr/bin/env python3
"""Globale AMCL-Initialisierung und fail-closed Lokalisierungsfreigabe."""

from collections import deque
import json
import math
import time
import uuid

from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from nav_msgs.msg import Odometry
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
from std_msgs.msg import Bool, String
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
    initialization_matches_bindings,
    matching_bindings,
    pose_matches_global_scan,
    transform_stability_hysteresis_limits,
    transform_window_motion,
    transform_window_stable,
)
from robot_navigation.relocalization_policy import (
    STANDSTILL_LINEAR_MPS,
    UnbiddenMotion,
)


# Paket Wiederfinden, Stufe pruefen (continuous_pose_check): Logzeilen
# woertlich, damit Auftraege sie mit grep finden.
POSE_CHECK_ACTIVE_LOG = (
    'Laufende Lagepruefung ist Freigabebedingung: Freigabe nur, solange '
    'die Lage frisch bestaetigt ist')
POSE_CHECK_LOST_LOG = (
    'Laufende Lagepruefung: Standort verloren; Freigabe bleibt gesperrt '
    'bis zu einem neuen Suchauftrag (Neustart oder Kartenwechsel)')
# Bewegung ohne Befehl (unbidden_motion_watch): nur Schatten.
UNBIDDEN_SHADOW_ACTIVE_LOG = (
    'Bewegung ohne Befehl wird nur beobachtet (Schatten): Die Freigabe '
    'beruehrt das nicht')
UNBIDDEN_SHADOW_LOG = (
    'Bewegung ohne Befehl erkannt (nur Schatten, Freigabe unveraendert)')
UNBIDDEN_INTERRUPTION = 'Bewegung ohne Befehl'
# Ein Befehl liegt an, sobald ein Anteil des Fahrtor-Ausgangs darueber liegt
# (wie die Nachrechnung in raumfahrt_messung, ohne_befehl_regel).
GATE_OUTPUT_NONZERO = 1e-4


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

        self.create_timer(1.0 / publish_rate, self._tick)
        self.get_logger().warn(
            'Lokalisierungswaechter aktiv: Fahrt bleibt bis zur globalen '
            'AMCL-Konvergenz gesperrt.')
        if self._continuous_pose_check:
            self._setup_pose_check(transient_qos)
        if self._unbidden_motion_watch:
            self._setup_unbidden_motion_watch()

    def _setup_unbidden_motion_watch(self):
        """Schatten "Bewegung ohne Befehl" (Entwurf 2.4, 2.5; Entscheidung 3.5).

        Liest nur den Ausgang des Fahrtors und /odom. Eine Ausloesung steht im
        Status und beendet die Epoche der Stetigkeit; die Freigabe beruehrt
        sie nicht. Dieselbe Klasse rechnet raumfahrt_messung nach.
        """
        # Ausgang des Fahrtors (20 Hz, auch Nullen): liegt ein Befehl an?
        self.declare_parameter('gate_output_topic', '/cmd_vel_nav')
        # Ohne frischen Ausgang gilt jede Bewegung als ohne Befehl; Frist wie
        # odom_timeout_s.
        self.declare_parameter('gate_output_timeout_s', 0.5)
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
        self._gate_output_timeout = self._positive_parameter(
            'gate_output_timeout_s')
        self._unbidden = UnbiddenMotion(
            motion_m=self._positive_parameter('unbidden_motion_m'),
            motion_rad=self._positive_parameter('unbidden_motion_rad'),
            quiet_s=self._positive_parameter('unbidden_quiet_s'),
            standstill_linear_mps=self._positive_parameter(
                'standstill_linear_mps'),
            standstill_angular_radps=self._positive_parameter(
                'standstill_angular_radps'),
            gate_output_timeout_s=self._gate_output_timeout)
        self._gate_output_received = None
        self._unbidden_last = None
        self._unbidden_movements = 0
        # Nur lesend; der Waechter sendet nie Fahrbefehle.
        self.create_subscription(
            Twist, gate_output_topic, self._on_gate_output, 10)
        self.get_logger().warn(
            f'{UNBIDDEN_SHADOW_ACTIVE_LOG} (Ausgang des Fahrtors '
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
            # Kein gueltiger Ausgang: zaehlt nicht als frisch; nach der Frist
            # gilt jede Bewegung als ohne Befehl.
            return
        now = time.monotonic()
        self._gate_output_received = now
        self._unbidden.command(
            now=now,
            nonzero=any(abs(value) > GATE_OUTPUT_NONZERO for value in values))

    def _watch_unbidden_motion(self, now, message):
        """Schatten: Ausloesung in den Status, Ende der Epoche, sonst nichts."""
        pose = message.pose.pose
        twist = message.twist.twist
        q = pose.orientation
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        moved = self._unbidden.odom(
            now=now, x=pose.position.x, y=pose.position.y, yaw=yaw,
            v=math.hypot(twist.linear.x, twist.linear.y), w=twist.angular.z)
        if moved is None:
            return
        distance, rotation = moved
        new_movement = (
            self._unbidden_last is None
            or now - self._unbidden_last[0] > self._unbidden.quiet_s)
        if new_movement:
            # Ausloesungen hoechstens die Ruhezeit auseinander sind eine
            # Bewegung (wie die Nachrechnung in raumfahrt_messung).
            self._unbidden_movements += 1
            self.get_logger().warn(
                f'{UNBIDDEN_SHADOW_LOG}: {distance:.3f} m, '
                f'{math.degrees(rotation):.1f} Grad.')
        self._unbidden_last = (now, distance, rotation)
        self._continuity.step(
            now=now, ready=self._last_ready is True,
            odom_fresh=self._odom_path(now) is not None,
            interrupted=UNBIDDEN_INTERRUPTION,
            timeout_s=self._pose_check_timeout)
        self._publish_continuity(only_on_change=True)

    def _unbidden_motion_status(self, now):
        distance, rotation = self._unbidden.accumulated
        last = self._unbidden_last
        return {
            'affects_release': False,
            'triggers': self._unbidden.triggers,
            'movements': self._unbidden_movements,
            'last': None if last is None else {
                'age_seconds': max(0.0, now - last[0]),
                'distance_m': last[1],
                'rotation_deg': math.degrees(last[2]),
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
        try:
            self._pose_check_hold.update(sample, now=now, odom_path_m=odom_path)
        except ValueError as error:
            self._pose_check_rejected = f'Probe nicht auswertbar: {error}'
            return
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

    def _on_pose_check_lost(self, now):
        """Verlust: Freigabe sofort weg (wie beim Kartenwechsel), bleibend."""
        reason = self._pose_check_hold.lost_reason
        self.get_logger().warn(f'{POSE_CHECK_LOST_LOG}: {reason}')
        if self._last_ready is True:
            self._ready_publisher.publish(Bool(data=False))
            self._last_ready = False
            self.get_logger().warn('Lokalisierung GESPERRT: ' + reason)
        self._continuity.step(
            now=now, ready=False, odom_fresh=False,
            interrupted='Standort verloren',
            timeout_s=self._pose_check_timeout)

    def _evaluate_pose_check(self, now):
        """Grund aus der Halteregel oder None; nur im Zustand completed."""
        was_lost = self._pose_check_hold.lost
        free, reason, kind = self._release_pose_check(now)
        if kind == 'stale' and self._pose_check_rejected:
            reason = f'{reason} (zuletzt verworfen: {self._pose_check_rejected})'
        self._pose_check_result = (free, reason, kind)
        if self._pose_check_hold.lost and not was_lost:
            self.get_logger().warn(f'{POSE_CHECK_LOST_LOG}: {reason}')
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

    def _reset_global_initialization_for_binding_change(self):
        if self._global_fingerprint is None:
            return
        current_fingerprints = {
            binding.fingerprint
            for binding in (self._map_binding, self._semantic_binding)
            if binding is not None
        }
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
            minimum_score_ratio=self._global_scan_minimum_score_ratio)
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
        return not reasons, reasons, pose_publishers

    def _tick(self):
        now = time.monotonic()
        self._maybe_start_global_localization(now)
        self._sample_map_to_odom(now)
        ready, reasons, pose_publishers = self._evaluate(now)
        self._ready_publisher.publish(Bool(data=ready))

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
            self._continuity.step(
                now=now, ready=ready,
                odom_fresh=self._odom_path(now) is not None,
                interrupted=None, timeout_s=self._pose_check_timeout)
            self._publish_continuity()
            payload.update(self._pose_check_status(now, ready, reasons))
        if self._unbidden_motion_watch:
            payload['unbidden_motion'] = self._unbidden_motion_status(now)
        self._status_publisher.publish(
            String(data=json.dumps(payload, ensure_ascii=False)))
        if ready != self._last_ready:
            self.get_logger().warn(
                'Lokalisierung FREIGEGEBEN'
                if ready else (
                    'Lokalisierung GESPERRT: '
                    + '; '.join(reasons)))
            self._last_ready = ready


def main(args=None):
    rclpy.init(args=args)
    node = LocalizationGuard()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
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

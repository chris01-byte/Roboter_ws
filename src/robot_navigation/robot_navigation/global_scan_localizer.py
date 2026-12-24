#!/usr/bin/env python3
"""Motorloser globaler Vollscan-Abgleich als AMCL-Initialisierungsstufe."""

import json
import math
import time

from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid
import numpy as np
import rclpy
from rclpy.duration import Duration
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
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from robot_navigation.global_scan_matcher import (
    CONTOUR_SLACK_M,
    ROBOT_CONTOUR_M,
    MapScorer,
    contour_points,
    result_is_accepted,
    scan_candidates_consistent,
    search_global_pose,
)
from robot_navigation.localization_contract import (
    decode_global_initialization_target,
)
from robot_navigation.multi_view_match import (
    LastPlace,
    View,
    ViewMemory,
    decide_last_place,
    decide_views,
    search_views,
)
from robot_navigation.pose_check import (
    check_pose,
    compose,
    nearest_good_pose,
    normalize_angle,
    pose_basis_agrees,
)
from robot_navigation.pose_settle import (
    SETTLE_POSITION_STDDEV_M,
    SETTLE_YAW_STDDEV_RAD,
    PoseSettle,
    mission_at_rest,
)


def yaw_from_quaternion(quaternion) -> float:
    return math.atan2(
        2.0 * (
            quaternion.w * quaternion.z
            + quaternion.x * quaternion.y),
        1.0 - 2.0 * (
            quaternion.y * quaternion.y
            + quaternion.z * quaternion.z))


def transform_pose(transform) -> tuple:
    """(x, y, Gier) eines TransformStamped."""
    translation = transform.transform.translation
    return (
        float(translation.x), float(translation.y),
        yaw_from_quaternion(transform.transform.rotation))


def stamp_ns(stamp) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def stamp_dict(stamp) -> dict:
    return {'sec': int(stamp.sec), 'nanosec': int(stamp.nanosec)}


def search_admits_pose(scorer: MapScorer, x: float, y: float,
                       yaw: float = 0.0, contour=None) -> tuple:
    """(Suche hier moeglich, Freiraum der Karte in m) an einer Lage.

    Die Vollscan-Suche nimmt nur Lagen in freien Zellen mit mindestens
    ROBOT_CLEARANCE_M Freiraum an (MapScorer.valid_base_poses, dieselbe
    Grenze wie die Suche), mit ``contour`` jede, an der der Umriss Platz hat.
    Liegt die Lage nicht in einer freien Zelle (belegt, unbekannt,
    ausserhalb der Karte), sagt sie nichts ueber den Ort, an dem Amadeus
    steht: (None, None).
    """
    xs = np.asarray([float(x)], dtype=np.float64)
    ys = np.asarray([float(y)], dtype=np.float64)
    rows, columns, inside = scorer.world_to_grid_arrays(xs, ys)
    if not inside[0] or scorer.grid[rows[0], columns[0]] != 0:
        return None, None
    if contour is None:
        possible = bool(scorer.valid_base_poses(xs, ys)[0])
    else:
        possible = scorer.contour_free((x, y, yaw), contour_points(
            contour, CONTOUR_SLACK_M, scorer.resolution))
    return possible, float(scorer.clearance[rows[0], columns[0]])


def unbidden_movements(data):
    """Zaehler "Bewegung ohne Befehl" aus dem Status des Waechters oder None."""
    try:
        value = json.loads(data)['unbidden_motion']['movements']
    except (KeyError, TypeError, ValueError):
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def scan_points(message: LaserScan) -> np.ndarray:
    ranges = np.asarray(message.ranges, dtype=np.float64)
    angles = (
        float(message.angle_min)
        + np.arange(ranges.size, dtype=np.float64)
        * float(message.angle_increment))
    valid = (
        np.isfinite(ranges)
        & (ranges >= float(message.range_min))
        & (ranges <= float(message.range_max)))
    return np.column_stack((
        ranges[valid] * np.cos(angles[valid]),
        ranges[valid] * np.sin(angles[valid])))


class GlobalScanLocalizer(Node):
    """Setzt ``/initialpose`` nur nach einem eindeutigen Kartenabgleich."""

    def __init__(self):
        super().__init__('global_scan_localizer')
        self.declare_parameter('map_topic', '/map')
        self.declare_parameter('scan_topic', '/scan_normiert')
        self.declare_parameter(
            'guard_status_topic', '/localization/status_json')
        self.declare_parameter(
            'match_status_topic', '/localization/global_scan_match_json')
        self.declare_parameter('initialpose_topic', '/initialpose')
        self.declare_parameter('scan_timeout_s', 0.75)
        self.declare_parameter('minimum_scan_points', 400)
        self.declare_parameter('minimum_score', 0.85)
        self.declare_parameter('minimum_endpoint_ratio', 0.85)
        self.declare_parameter('minimum_score_ratio', 1.15)
        self.declare_parameter('initial_position_stddev_m', 0.15)
        self.declare_parameter('initial_yaw_stddev_deg', 5.0)
        self.declare_parameter('required_consistent_matches', 2)
        self.declare_parameter('consensus_maximum_position_error_m', 0.20)
        self.declare_parameter('consensus_maximum_yaw_error_deg', 8.0)
        self.declare_parameter('maximum_attempts_per_reset', 5)
        self.declare_parameter('retry_interval_s', 2.0)
        self.declare_parameter('publish_rate_hz', 5.0)
        # Paket Wiederfinden, Stufe a: laufende Lagepruefung nach der eigenen
        # Annahme. Vorgabe false: der Knoten rechnet, abonniert und sendet
        # wie bisher; die uebrigen Parameter der Pruefung werden dann gar
        # nicht erst deklariert.
        self.declare_parameter('continuous_pose_check', False)

        map_topic = self._string_parameter('map_topic')
        scan_topic = self._string_parameter('scan_topic')
        guard_topic = self._string_parameter('guard_status_topic')
        status_topic = self._string_parameter('match_status_topic')
        initialpose_topic = self._string_parameter('initialpose_topic')
        self._scan_timeout = self._positive_parameter('scan_timeout_s')
        self._minimum_scan_points = int(
            self.get_parameter('minimum_scan_points').value)
        if self._minimum_scan_points < 50:
            raise ValueError('minimum_scan_points muss mindestens 50 sein')
        self._minimum_score = self._ratio_parameter('minimum_score')
        self._minimum_endpoint_ratio = self._ratio_parameter(
            'minimum_endpoint_ratio')
        self._minimum_score_ratio = self._positive_parameter(
            'minimum_score_ratio')
        if self._minimum_score_ratio <= 1.0:
            raise ValueError('minimum_score_ratio muss groesser als 1 sein')
        self._position_stddev = self._positive_parameter(
            'initial_position_stddev_m')
        self._yaw_stddev = math.radians(
            self._positive_parameter('initial_yaw_stddev_deg'))
        self._required_consistent_matches = int(
            self.get_parameter('required_consistent_matches').value)
        if self._required_consistent_matches < 2:
            raise ValueError('required_consistent_matches muss mindestens 2 sein')
        self._consensus_maximum_position_error = self._positive_parameter(
            'consensus_maximum_position_error_m')
        self._consensus_maximum_yaw_error = math.radians(
            self._positive_parameter('consensus_maximum_yaw_error_deg'))
        self._maximum_attempts = int(
            self.get_parameter('maximum_attempts_per_reset').value)
        if (
                self._maximum_attempts < self._required_consistent_matches
                or self._maximum_attempts > 10):
            raise ValueError(
                'maximum_attempts_per_reset muss mindestens so gross wie '
                'required_consistent_matches und hoechstens 10 sein')
        self._retry_interval = self._positive_parameter('retry_interval_s')
        publish_rate = self._positive_parameter('publish_rate_hz')
        self._continuous_pose_check = self.get_parameter(
            'continuous_pose_check').value
        if not isinstance(self._continuous_pose_check, bool):
            # bool('false') waere True: nur echte Wahrheitswerte zulassen.
            raise ValueError('continuous_pose_check muss true oder false sein')
        # Nur mit der Lagepruefung (_setup_pose_check); der Umriss gehoert zu
        # several_views.
        self._several_views = False
        self._contour = None
        self._settle = None

        transient_qos = QoSProfile(depth=1)
        transient_qos.reliability = ReliabilityPolicy.RELIABLE
        transient_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self._status_publisher = self.create_publisher(
            String, status_topic, transient_qos)
        self._initialpose_publisher = self.create_publisher(
            PoseWithCovarianceStamped, initialpose_topic, 10)
        self.create_subscription(
            OccupancyGrid, map_topic, self._on_map, transient_qos)
        self.create_subscription(
            LaserScan, scan_topic, self._on_scan, qos_profile_sensor_data)
        self.create_subscription(
            String, guard_topic, self._on_guard_status, transient_qos)

        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)
        self._map_message = None
        self._scan_message = None
        self._scan_received = None
        self._target = None
        self._attempted_scan_stamp = None
        self._attempts = 0
        self._last_attempt = None
        self._state = 'waiting'
        self._reason = 'Warte auf kartenfesten Vollscan-Auftrag'
        self._accepted_payload = None
        self._latest_result = None
        # Versuch, aus dem _latest_result stammt (Stufe suchen: Ein letzter
        # Versuch mit Ausnahme liefert kein Ergebnis; die Werte im Status
        # stammen dann von einem frueheren Versuch).
        self._latest_result_attempt = None
        self._consensus_candidate = None
        self._consistent_matches = 0
        self.create_timer(1.0 / publish_rate, self._tick)
        self.get_logger().warn(
            'Globaler Vollscan-Abgleich aktiv: keine Fahrbefehle, '
            'AMCL-Freigabe nur nach eindeutigem Kartentreffer.')
        if self._continuous_pose_check:
            self._setup_pose_check(transient_qos)

    def _setup_pose_check(self, transient_qos):
        """Laufende Lagepruefung: nur Status, keine Fahrbefehle."""
        self.declare_parameter(
            'pose_check_status_topic', '/localization/pose_check_json')
        # Zwei Proben in 1,0 s (Entwurf Wiederfinden 2.3).
        self.declare_parameter('pose_check_period_s', 0.5)
        self.declare_parameter('pose_check_amcl_pose_topic', '/amcl_pose')
        # Toleranz des Starts: global_scan_maximum_seed_error_m und
        # global_scan_maximum_seed_yaw_deg des Lokalisierungswaechters.
        self.declare_parameter('pose_check_tolerance_m', 0.30)
        self.declare_parameter('pose_check_tolerance_yaw_deg', 12.0)
        # Plausibler Stempel von map->odom wie tf_timeout_s des Waechters.
        self.declare_parameter('pose_check_tf_timeout_s', 1.5)
        status_topic = self._string_parameter('pose_check_status_topic')
        period = self._positive_parameter('pose_check_period_s')
        amcl_topic = self._string_parameter('pose_check_amcl_pose_topic')
        self._pose_check_tolerance = self._positive_parameter(
            'pose_check_tolerance_m')
        self._pose_check_tolerance_yaw = math.radians(
            self._positive_parameter('pose_check_tolerance_yaw_deg'))
        self._pose_check_tf_timeout = self._positive_parameter(
            'pose_check_tf_timeout_s')
        self._pose_check_publisher = self.create_publisher(
            String, status_topic, transient_qos)
        self.create_subscription(
            PoseWithCovarianceStamped, amcl_topic, self._on_amcl_pose, 10)
        self._pose_check_scorer = None
        self._pose_check_scorer_map = None
        self._previous_scan = None
        # KONZEPT 10.42, je mit eigenem Schalter, Vorgabe aus: weitere Belege
        # fuer die Suche und das Nachruecken im Stand.
        self.declare_parameter('several_views', False)
        self.declare_parameter('settle_pose', False)
        self._several_views = self._switch_parameter('several_views')
        if self._several_views:
            # Zulaessig ist jeder Ort, an dem der Umriss Platz hat, auch nah
            # an Waenden und in Tueren.
            self._contour = ROBOT_CONTOUR_M
            self._views = ViewMemory()
            self._last_place = None
            self._last_place_path_m = 0.0
            self._last_place_odom = None
            self._unbidden_movements = None
            self.get_logger().warn(
                'Standortsuche nutzt mehrere Ansichten und den letzten '
                'bestaetigten Ort.')
        if self._switch_parameter('settle_pose'):
            self._setup_settle()
        self._reset_pose_check()
        self.create_timer(period, self._pose_check_tick)
        self.get_logger().warn(
            'Laufende Lagepruefung aktiv: nach eigener Annahme alle '
            f'{period:.2f} s ein Urteil auf {status_topic}; keine Fahrbefehle.')

    def _setup_settle(self):
        """Nachruecken im Stand (pose_settle): nur /initialpose, nie Fahrt."""
        self.declare_parameter(
            'settle_mission_status_topic', '/mission_manager/status_json')
        # Frist wie die des Fahrtors fuer den Missionsstatus.
        self.declare_parameter('settle_mission_timeout_s', 1.0)
        topic = self._string_parameter('settle_mission_status_topic')
        self._mission_timeout = self._positive_parameter(
            'settle_mission_timeout_s')
        self._settle = PoseSettle()
        self._mission_rests = False
        self._mission_received = None
        self.create_subscription(String, topic, self._on_mission_status, 1)
        self.get_logger().warn(
            'Standort wird im Stand nachgerueckt, solange nichts faehrt.')

    def _on_mission_status(self, message):
        self._mission_rests = mission_at_rest(message.data)
        self._mission_received = time.monotonic()

    def _nothing_drives(self, now):
        return (
            self._mission_rests and self._mission_received is not None
            and 0.0 <= now - self._mission_received <= self._mission_timeout)

    def _reset_pose_check(self):
        self._pose_check_sequence = 0
        self._amcl_sample = None
        self._checked_scan_stamp = None
        if self._settle is not None:
            self._settle.reset()

    def _switch_parameter(self, name):
        value = self.get_parameter(name).value
        if not isinstance(value, bool):
            raise ValueError(f'{name} muss true oder false sein')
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

    def _ratio_parameter(self, name):
        value = self._positive_parameter(name)
        if value > 1.0:
            raise ValueError(f'{name} darf hoechstens 1 sein')
        return value

    def _on_map(self, message):
        self._map_message = message
        if self._several_views:
            self._forget_places()

    def _on_scan(self, message):
        if self._continuous_pose_check:
            # Fehlt TF zum juengsten Scan noch, prueft die Lagepruefung den
            # vorigen.
            self._previous_scan = (self._scan_message, self._scan_received)
        self._scan_message = message
        self._scan_received = time.monotonic()

    def _on_amcl_pose(self, message):
        """Merkt sich die juengste AMCL-Pose mit Odometrie zu ihrem Stempel."""
        pose = message.pose.pose
        values = (
            pose.position.x, pose.position.y, pose.orientation.x,
            pose.orientation.y, pose.orientation.z, pose.orientation.w)
        if message.header.frame_id != 'map' or not all(
                math.isfinite(value) for value in values):
            self._amcl_sample = None
            return
        self._amcl_sample = {
            'stamp': message.header.stamp,
            'pose': (
                float(pose.position.x), float(pose.position.y),
                yaw_from_quaternion(pose.orientation)),
            'odom_to_base': None,
        }
        self._resolve_amcl_odometry()

    def _resolve_amcl_odometry(self):
        sample = self._amcl_sample
        if sample is None or sample['odom_to_base'] is not None:
            return
        try:
            # Ohne Wartezeit: einstraengiger Knoten. Fehlt die Odometrie zum
            # Stempel noch, folgt der naechste Versuch im naechsten Takt.
            transform = self._tf_buffer.lookup_transform(
                'odom', 'base_link', Time.from_msg(sample['stamp']))
        except TransformException:
            return
        sample['odom_to_base'] = transform_pose(transform)

    # ------------------------------------------------------------------
    # Weitere Belege fuer die Suche (nur mit several_views)
    # ------------------------------------------------------------------
    def _forget_places(self):
        """Ansichten und letzter Ort gelten nicht mehr (Karte, Schieben)."""
        self._views.clear()
        self._last_place = None

    def _watch_unbidden_motion(self, data):
        """Wurde Amadeus ohne Fahrbefehl bewegt, sagen Raeder und Kreisel
        nicht mehr sicher, wo er steht."""
        movements = unbidden_movements(data)
        if movements is None or movements == self._unbidden_movements:
            return
        if self._unbidden_movements is not None or movements > 0:
            self._forget_places()
        self._unbidden_movements = movements

    def _track_path(self, odom_to_base):
        """Weg seit dem letzten bestaetigten Ort (aufsummiert)."""
        if self._last_place_odom is not None:
            self._last_place_path_m += math.hypot(
                odom_to_base[0] - self._last_place_odom[0],
                odom_to_base[1] - self._last_place_odom[1])
        self._last_place_odom = odom_to_base

    def _odom_to_base(self, stamp):
        try:
            return transform_pose(self._tf_buffer.lookup_transform(
                'odom', 'base_link', Time.from_msg(stamp)))
        except TransformException:
            return None

    def _search_scan(self, now):
        """(Scan, Odometrie dazu oder None): der juengste mit Odometrie."""
        newest = self._scan_message
        if not self._several_views:
            return newest, None
        candidates = [(newest, self._scan_received)]
        if self._previous_scan is not None:
            candidates.append(self._previous_scan)
        for message, received in candidates:
            if (
                    message is None or received is None
                    or now - received > self._scan_timeout):
                continue
            pose = self._odom_to_base(message.header.stamp)
            if pose is not None:
                return message, pose
        return newest, None

    def _further_proof(self, now, scorer, result, points, laser, odom_to_base):
        """(Ergebnis, Entscheidung oder None, Gruende) der weiteren Belege.

        Der Vollscan allein war nicht eindeutig. Zuerst zaehlt der letzte
        bestaetigte Ort, dann die gemeinsame Suche ueber alle Ansichten.
        """
        if odom_to_base is None:
            return result, None, ['Odometrie zum Scan fehlt']
        self._track_path(odom_to_base)
        self._views.add(View(points, odom_to_base, now))
        reasons = []
        limits = dict(
            minimum_score=self._minimum_score,
            minimum_endpoint_ratio=self._minimum_endpoint_ratio)
        if self._last_place is not None:
            decision = decide_last_place(
                result, self._last_place.expected(odom_to_base),
                path_m=self._last_place_path_m, **limits)
            if decision.accepted:
                return result, decision, []
            reasons.extend(decision.reasons)
        if self._views.usable():
            views = self._views.relative()
            joint = search_views(scorer, views, laser, self._contour)
            decision = decide_views(
                scorer, joint, views, laser, turn_rad=self._views.turn_rad(),
                minimum_score_ratio=self._minimum_score_ratio, **limits)
            if decision.accepted:
                return joint, decision, []
            reasons.extend(
                f'{len(views)} Ansichten: {reason}'
                for reason in decision.reasons)
        return result, None, reasons

    def _on_guard_status(self, message):
        if self._several_views:
            self._watch_unbidden_motion(message.data)
        decoded, _ = decode_global_initialization_target(message.data)
        target = None if decoded is None else (
            decoded.fingerprint,
            decoded.generation,
            decoded.initialization_id)
        if target == self._target:
            return
        self._target = target
        self._attempted_scan_stamp = None
        self._attempts = 0
        self._last_attempt = None
        self._accepted_payload = None
        self._latest_result = None
        self._latest_result_attempt = None
        self._consensus_candidate = None
        self._consistent_matches = 0
        self._state = 'waiting'
        self._reason = (
            'Warte auf kartenfesten Vollscan-Auftrag'
            if target is None else 'Warte auf frischen Vollscan')
        if self._continuous_pose_check:
            # Neue Bindung: Folge und gemerkte AMCL-Pose von vorn.
            self._reset_pose_check()

    def _map_scorer(self):
        message = self._map_message
        if message is None or message.header.frame_id != 'map':
            raise RuntimeError('Gueltige Karte im map-Frame fehlt')
        width = int(message.info.width)
        height = int(message.info.height)
        if width <= 0 or height <= 0 or len(message.data) != width * height:
            raise RuntimeError('Kartenabmessungen oder Kartendaten sind ungueltig')
        grid = np.asarray(message.data, dtype=np.int16).reshape(height, width)
        origin = message.info.origin
        return MapScorer(
            grid,
            float(message.info.resolution),
            float(origin.position.x),
            float(origin.position.y),
            yaw_from_quaternion(origin.orientation))

    def _attempt_match(self, now):
        if self._target is None or self._accepted_payload is not None:
            return
        if self._attempts >= self._maximum_attempts:
            self._state = 'rejected'
            self._reason = (
                f'Kein eindeutiger Treffer nach {self._attempts} Versuchen')
            return
        if (
                self._last_attempt is not None
                and now - self._last_attempt < self._retry_interval):
            return
        if (
                self._scan_received is None
                or now - self._scan_received > self._scan_timeout):
            self._state = 'waiting'
            self._reason = 'Frischer normalisierter LiDAR-Scan fehlt'
            return
        if self._map_message is None:
            self._state = 'waiting'
            self._reason = 'Geladene Karte fehlt noch'
            return
        scan, odom_to_base = self._search_scan(now)
        stamp = (int(scan.header.stamp.sec), int(scan.header.stamp.nanosec))
        if stamp == self._attempted_scan_stamp:
            return
        self._attempted_scan_stamp = stamp
        self._attempts += 1
        self._last_attempt = now
        self._state = 'searching'
        self._reason = f'Bewerte Vollscan, Versuch {self._attempts}'
        self._publish_status()
        started = time.monotonic()
        decision, further_reasons = None, []
        try:
            points = scan_points(scan)
            if points.shape[0] < self._minimum_scan_points:
                raise RuntimeError(
                    f'Nur {points.shape[0]} gueltige Scanpunkte; '
                    f'mindestens {self._minimum_scan_points} erforderlich')
            laser = transform_pose(self._tf_buffer.lookup_transform(
                'base_link', scan.header.frame_id, Time(),
                timeout=Duration(seconds=0.5)))
            scorer = (
                self._cached_map_scorer() if self._several_views
                else self._map_scorer())
            single = result = search_global_pose(
                scorer, points,
                laser_translation_x=laser[0], laser_translation_y=laser[1],
                laser_yaw_rad=laser[2], contour=self._contour)
            accepted, reasons = result_is_accepted(
                result,
                minimum_score=self._minimum_score,
                minimum_endpoint_ratio=self._minimum_endpoint_ratio,
                minimum_score_ratio=self._minimum_score_ratio)
            if self._several_views and not accepted:
                result, decision, further_reasons = self._further_proof(
                    now, scorer, result, points, laser, odom_to_base)
                accepted = decision is not None
        except (RuntimeError, ValueError, TransformException) as error:
            self._state = 'rejected'
            self._reason = str(error)
            self.get_logger().error(
                f'Globaler Vollscan-Abgleich fehlgeschlagen: {error}')
            return

        elapsed = time.monotonic() - started
        # Fuer den Status und den Waechter (no_fit) zaehlt der Vollscan allein.
        self._latest_result = single
        self._latest_result_attempt = self._attempts
        if not accepted:
            self._state = 'rejected'
            self._reason = '; '.join([*reasons, *further_reasons])
            self.get_logger().warn(
                'Globaler Vollscan-Treffer abgelehnt: ' + self._reason)
            return

        best = result.best
        if self._consensus_candidate is None:
            self._consensus_candidate = best
            self._consistent_matches = 1
            self._state = 'waiting'
            self._reason = (
                'Erster gueltiger Treffer; warte auf unabhaengige '
                'Vollscan-Bestaetigung')
            self.get_logger().warn(
                'Erster Vollscan-Treffer noch nicht freigegeben: '
                f'x={best.x_m:.3f} m, y={best.y_m:.3f} m, '
                f'yaw={math.degrees(best.yaw_rad):.1f} Grad. Warte auf '
                'zweiten konsistenten Scan.')
            return
        if not scan_candidates_consistent(
                self._consensus_candidate, best,
                maximum_position_error_m=(
                    self._consensus_maximum_position_error),
                maximum_yaw_error_rad=self._consensus_maximum_yaw_error):
            previous = self._consensus_candidate
            self._consensus_candidate = best
            self._consistent_matches = 1
            self._state = 'waiting'
            self._reason = (
                'Vollscan-Hypothesen widersprechen sich; neuer '
                'Konsensversuch erforderlich')
            self.get_logger().warn(
                'Vollscan-Konsens verworfen: vorher '
                f'({previous.x_m:.3f}, {previous.y_m:.3f}, '
                f'{math.degrees(previous.yaw_rad):.1f} Grad), jetzt '
                f'({best.x_m:.3f}, {best.y_m:.3f}, '
                f'{math.degrees(best.yaw_rad):.1f} Grad).')
            return
        self._consistent_matches += 1
        self._consensus_candidate = best
        if self._consistent_matches < self._required_consistent_matches:
            self._state = 'waiting'
            self._reason = (
                f'{self._consistent_matches}/'
                f'{self._required_consistent_matches} konsistente Treffer')
            return

        self._publish_initialpose(
            (best.x_m, best.y_m, best.yaw_rad), self._position_stddev,
            self._yaw_stddev)

        fingerprint, generation, request_id = self._target
        self._accepted_payload = {
            'schema_version': 1,
            'ok': True,
            'state': 'accepted',
            'map_fingerprint': fingerprint,
            'global_initialization_generation': generation,
            'global_initialization_id': request_id,
            'pose': {
                'x_m': best.x_m,
                'y_m': best.y_m,
                'yaw_rad': best.yaw_rad,
            },
            'score': best.score,
            'endpoint_within_0_15_m_ratio': (
                best.endpoint_within_0_15_m_ratio),
            'score_ratio': result.score_ratio,
            'valid_scan_points': result.valid_scan_points,
            'search_seconds': elapsed,
            'attempt': self._attempts,
            'consistent_matches': self._consistent_matches,
        }
        if decision is not None:
            # Beleg statt Bestenabstand; der Waechter prueft ihn nach.
            self._accepted_payload.update(
                rule=decision.rule, proof=dict(decision.proof))
        if self._several_views:
            self._views.clear()
        self._state = 'accepted'
        self._reason = 'Eindeutiger globaler Vollscan-Treffer'
        self.get_logger().warn(
            'Globaler Vollscan-Treffer akzeptiert und an AMCL uebergeben: '
            f'x={best.x_m:.3f} m, y={best.y_m:.3f} m, '
            f'yaw={math.degrees(best.yaw_rad):.1f} Grad, '
            f'Score={best.score:.3f}, Abstand={result.score_ratio:.3f}'
            + (f', Beleg={decision.rule}.' if decision is not None else '.'))

    def _publish_initialpose(self, base, position_stddev, yaw_stddev):
        pose = PoseWithCovarianceStamped()
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.header.frame_id = 'map'
        pose.pose.pose.position.x = base[0]
        pose.pose.pose.position.y = base[1]
        pose.pose.pose.orientation.z = math.sin(base[2] / 2.0)
        pose.pose.pose.orientation.w = math.cos(base[2] / 2.0)
        pose.pose.covariance[0] = position_stddev ** 2
        pose.pose.covariance[7] = position_stddev ** 2
        pose.pose.covariance[35] = yaw_stddev ** 2
        self._initialpose_publisher.publish(pose)

    def _publish_status(self):
        if self._accepted_payload is not None:
            payload = dict(self._accepted_payload)
        else:
            payload = {
                'schema_version': 1,
                'ok': False,
                'state': self._state,
                'reason': self._reason,
                'attempt': self._attempts,
                'consistent_matches': self._consistent_matches,
            }
            if self._target is not None:
                payload.update({
                    'map_fingerprint': self._target[0],
                    'global_initialization_generation': self._target[1],
                    'global_initialization_id': self._target[2],
                })
            if self._latest_result is not None:
                payload.update({
                    'score': self._latest_result.best.score,
                    'endpoint_within_0_15_m_ratio': (
                        self._latest_result.best.endpoint_within_0_15_m_ratio),
                    'score_ratio': self._latest_result.score_ratio,
                })
            if self._continuous_pose_check:
                # Versuche dieses Auftrags ohne eindeutigen Treffer verbraucht,
                # und zwar erst mit dem Ergebnis des letzten Versuchs: Waehrend
                # er rechnet ('searching'), kann er noch angenommen werden.
                payload['exhausted'] = (
                    self._target is not None
                    and self._attempts >= self._maximum_attempts
                    and self._state != 'searching')
                # Aus welchem Versuch score und Wandtrefferquote stammen
                # (None: noch kein Ergebnis in diesem Auftrag). Scheitert ein
                # Versuch mit einer Ausnahme (zu wenige Punkte, TF fehlt),
                # bleiben die Werte des vorigen stehen; nur mit gleichem
                # Versuch gehoeren sie zum letzten (Stufe suchen).
                payload['result_attempt'] = self._latest_result_attempt
            if self._several_views:
                payload['views'] = len(self._views)
                payload['views_turn_deg'] = math.degrees(self._views.turn_rad())
                payload['last_place_path_m'] = (
                    None if self._last_place is None
                    else self._last_place_path_m)
        payload['time'] = time.time()
        self._status_publisher.publish(
            String(data=json.dumps(payload, ensure_ascii=False)))

    def _tick(self):
        now = time.monotonic()
        self._attempt_match(now)
        self._publish_status()

    def _cached_map_scorer(self):
        """MapScorer fuer die Lagepruefung, je Kartennachricht einmal gebaut."""
        if (
                self._pose_check_scorer is None
                or self._pose_check_scorer_map is not self._map_message):
            self._pose_check_scorer = None
            self._pose_check_scorer_map = self._map_message
            self._pose_check_scorer = self._map_scorer()
        return self._pose_check_scorer

    def _pose_check_scan(self, now):
        """(Scan, odom->base_link zum Scanstempel) oder (None, Grund)."""
        candidates = [(self._scan_message, self._scan_received)]
        if self._previous_scan is not None:
            candidates.append(self._previous_scan)
        reason = 'Frischer normalisierter LiDAR-Scan fehlt'
        for message, received in candidates:
            if (
                    message is None or received is None
                    or now - received > self._scan_timeout):
                continue
            stamp = message.header.stamp
            if (
                    self._checked_scan_stamp is not None
                    and (int(stamp.sec), int(stamp.nanosec))
                    <= self._checked_scan_stamp):
                # Nur Scans mit neuerem Stempel als dem zuletzt geprueften:
                # nie nach einem neueren Scan wieder einen aelteren.
                reason = 'Kein neuer Scan seit der letzten Pruefung'
                continue
            try:
                transform = self._tf_buffer.lookup_transform(
                    'odom', 'base_link', Time.from_msg(stamp))
            except TransformException:
                reason = 'odom->base_link zum Scanstempel fehlt'
                continue
            return message, transform_pose(transform)
        return None, reason

    def _pose_check_payload(self, now):
        fingerprint, generation, request_id = self._target
        self._pose_check_sequence += 1
        payload = {
            'schema_version': 1,
            'ok': False,
            'sequence': self._pose_check_sequence,
            'map_fingerprint': fingerprint,
            'global_initialization_generation': generation,
            'global_initialization_id': request_id,
            'verdict': 'skipped',
        }

        def skipped(reason):
            payload['reason'] = reason
            return payload

        if self._map_message is None:
            return skipped('Geladene Karte fehlt noch')
        try:
            scorer = self._cached_map_scorer()
        except (RuntimeError, ValueError) as error:
            return skipped(f'Karte nicht nutzbar: {error}')
        # Lagegrundlage: die juengste map->odom, nie interpoliert (AMCL
        # datiert sie um transform_tolerance voraus), mit der Odometrie zum
        # Scanstempel; so rechnen auch Regler und Fahrtor.
        try:
            map_to_odom = self._tf_buffer.lookup_transform('map', 'odom', Time())
        except TransformException as error:
            return skipped(f'map->odom nicht verfuegbar: {error}')
        map_to_odom_stamp = stamp_ns(map_to_odom.header.stamp)
        payload['map_to_odom_stamp'] = stamp_dict(map_to_odom.header.stamp)
        if map_to_odom_stamp <= 0:
            return skipped('map->odom hat keinen dynamischen Zeitstempel')
        age = (self.get_clock().now().nanoseconds - map_to_odom_stamp) / 1e9
        if not abs(age) <= self._pose_check_tf_timeout:
            return skipped(f'map->odom-Zeitstempel ist unplausibel ({age:.2f} s)')
        map_to_odom_pose = transform_pose(map_to_odom)
        self._resolve_amcl_odometry()
        sample = self._amcl_sample
        if sample is None:
            return skipped('AMCL-Pose fehlt')
        payload['amcl_pose_stamp'] = stamp_dict(sample['stamp'])
        if sample['odom_to_base'] is None:
            return skipped('Odometrie zum Stempel der AMCL-Pose fehlt')
        if not pose_basis_agrees(
                map_to_odom_pose, sample['odom_to_base'], sample['pose']):
            return skipped('map->odom gehoert nicht zur juengsten AMCL-Pose')
        message, odom_to_base = self._pose_check_scan(now)
        if message is None:
            return skipped(odom_to_base)
        payload['scan_stamp'] = stamp_dict(message.header.stamp)
        try:
            laser = self._tf_buffer.lookup_transform(
                'base_link', message.header.frame_id, Time())
        except TransformException as error:
            return skipped(f'Laserlage nicht verfuegbar: {error}')
        pose = compose(map_to_odom_pose, odom_to_base)
        payload['pose'] = {'x_m': pose[0], 'y_m': pose[1], 'yaw_rad': pose[2]}
        laser_x, laser_y, laser_yaw = transform_pose(laser)
        try:
            result = check_pose(
                scorer, pose, scan_points(message),
                laser_translation_x=laser_x, laser_translation_y=laser_y,
                laser_yaw_rad=laser_yaw, minimum_score=self._minimum_score,
                minimum_endpoint_ratio=self._minimum_endpoint_ratio,
                minimum_scan_points=self._minimum_scan_points,
                tolerance_m=self._pose_check_tolerance,
                tolerance_yaw_rad=self._pose_check_tolerance_yaw)
        except ValueError as error:
            return skipped(f'Lagepruefung nicht berechenbar: {error}')
        stamp = message.header.stamp
        self._checked_scan_stamp = (int(stamp.sec), int(stamp.nanosec))
        if self._several_views:
            self._track_path(odom_to_base)
            if result.verdict == 'confirmed':
                self._last_place = LastPlace(result.best, odom_to_base)
                self._last_place_path_m = 0.0
        if self._settle is not None:
            payload['settled'] = self._settle_pose(
                now, scorer, result, pose, odom_to_base, scan_points(message),
                (laser_x, laser_y, laser_yaw))
            payload['settle_moves'] = self._settle.moves
        # Liesse die Vollscan-Suche diese Lage zu (Freiraum der Karte
        # mindestens ihre Grenze)? Fuer Stufe suchen: An einer engen Stelle
        # (etwa in einer Tuer) ist keine Suche moeglich (Entscheidung 3.11);
        # mit several_views zaehlt der Umriss, dann auch dort.
        search_possible, search_clearance = search_admits_pose(
            scorer, *pose, contour=self._contour)
        payload.update({
            'search_possible_here': search_possible,
            'search_clearance_m': search_clearance,
        })
        payload.update({
            'ok': True,
            'verdict': result.verdict,
            'path': result.path,
            'reason': result.reason,
            'valid_scan_points': result.valid_scan_points,
            'rays': result.rays,
            'score_at_pose': result.score_at_pose,
            'endpoint_within_0_15_m_ratio': result.endpoint_ratio_at_pose,
            'score_best': result.score_best,
            'hits': result.hits,
            'occluded': result.occluded,
            'contradicting': result.contradicting,
            'supported_ratio': result.supported_ratio,
            'informative_points': result.informative_points,
            'best': None if result.best is None else {
                'x_m': result.best[0], 'y_m': result.best[1],
                'yaw_rad': result.best[2]},
            'offset_m': result.offset_m,
            'offset_yaw_deg': math.degrees(result.offset_yaw_rad),
            'at_window_edge': result.at_window_edge,
            'edge_margin': result.edge_margin,
        })
        return payload

    def _settle_pose(self, now, scorer, result, pose, odom_to_base, points,
                     laser):
        """Standort im Stand nachruecken (pose_settle); True, wenn gesendet."""
        target = self._settle.step(
            now=now,
            allowed=(
                result.verdict == 'confirmed' and result.path == 'window'
                and not result.at_window_edge and self._nothing_drives(now)),
            odom_to_base=odom_to_base, believed=pose, offset_m=result.offset_m,
            offset_yaw_rad=result.offset_yaw_rad,
            propose=lambda: nearest_good_pose(
                scorer, pose, points, laser_translation_x=laser[0],
                laser_translation_y=laser[1], laser_yaw_rad=laser[2],
                tolerance_m=self._pose_check_tolerance,
                tolerance_yaw_rad=self._pose_check_tolerance_yaw))
        if target is None:
            return False
        self._publish_initialpose(
            target, SETTLE_POSITION_STDDEV_M, SETTLE_YAW_STDDEV_RAD)
        self.get_logger().warn(
            'Standort im Stand nachgerueckt um '
            f'{math.hypot(target[0] - pose[0], target[1] - pose[1]):.2f} m und '
            f'{math.degrees(abs(normalize_angle(target[2] - pose[2]))):.1f} '
            'Grad.')
        return True

    def _pose_check_tick(self):
        """Ein Urteil je Takt, nur nach der eigenen Annahme dieses Auftrags."""
        if self._target is None or self._accepted_payload is None:
            return
        started = time.monotonic()
        payload = self._pose_check_payload(started)
        payload['compute_ms'] = (time.monotonic() - started) * 1000.0
        payload['time'] = time.time()
        self._pose_check_publisher.publish(
            String(data=json.dumps(payload, ensure_ascii=False)))


def main(args=None):
    rclpy.init(args=args)
    node = GlobalScanLocalizer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        # Humble kann beim globalen SIGINT waehrend take_message() statt der
        # vorgesehenen ExternalShutdownException einen RuntimeError werfen.
        # Im laufenden Kontext bleibt er sichtbar.
        if rclpy.ok():
            raise
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

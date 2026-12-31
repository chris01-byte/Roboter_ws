"""ROS-unabhaengiger Vertrag fuer eine belastbare Kartenlokalisierung."""

from dataclasses import dataclass, field
import json
import math
import re
from typing import Any, Callable, Optional, Sequence, Tuple
import uuid


MAXIMUM_STATUS_BYTES = 1024 * 1024
_FINGERPRINT_RE = re.compile(r"[0-9a-f]{64}")
_INITIALIZATION_ID_RE = re.compile(r"[0-9a-f]{32}")


@dataclass(frozen=True)
class MapBinding:
    fingerprint: str
    frame_id: str


@dataclass(frozen=True)
class CovarianceQuality:
    x_stddev_m: float
    y_stddev_m: float
    yaw_stddev_rad: float


@dataclass(frozen=True)
class GlobalScanMatch:
    fingerprint: str
    generation: int
    initialization_id: str
    x_m: float
    y_m: float
    yaw_rad: float
    score: float
    endpoint_ratio: float
    score_ratio: float


@dataclass(frozen=True)
class GlobalInitializationTarget:
    fingerprint: str
    generation: int
    initialization_id: str


def _decode_json_status(data: Any, label: str) -> Tuple[Optional[dict], Optional[str]]:
    if not isinstance(data, str):
        return None, f"{label} muss Text sein"
    try:
        size = len(data.encode("utf-8"))
    except UnicodeError:
        return None, f"{label} enthaelt ungueltiges Unicode"
    if size > MAXIMUM_STATUS_BYTES:
        return None, f"{label} ist groesser als {MAXIMUM_STATUS_BYTES} Bytes"
    try:
        payload = json.loads(data)
    except (json.JSONDecodeError, TypeError, RecursionError, UnicodeError):
        return None, f"{label} enthaelt kein gueltiges JSON"
    if not isinstance(payload, dict):
        return None, f"{label} muss ein JSON-Objekt sein"
    if payload.get("schema_version") != 1:
        return None, f"{label} hat keine unterstuetzte schema_version"
    if payload.get("ok") is not True:
        return None, f"{label} bestaetigt den Zustand nicht mit ok=true"
    return payload, None


def _binding(fingerprint: Any, frame_id: Any, label: str):
    if not isinstance(fingerprint, str) or _FINGERPRINT_RE.fullmatch(fingerprint) is None:
        return None, f"{label} enthaelt keinen gueltigen Karten-Fingerprint"
    if not isinstance(frame_id, str) or frame_id.strip() != "map":
        return None, f"{label} verwendet nicht den Frame 'map'"
    return MapBinding(fingerprint=fingerprint, frame_id="map"), None


def decode_map_manager_binding(data: Any):
    """Liest den Fingerprint einer eindeutig publizierten metrischen Karte."""
    payload, error = _decode_json_status(data, "Kartenmanager-Status")
    if error:
        return None, error
    map_status = payload.get("map")
    if not isinstance(map_status, dict):
        return None, "Kartenmanager-Status enthaelt kein map-Objekt"
    if map_status.get("snapshot_available", map_status.get("available")) is not True:
        return None, "Kartenmanager hat keinen Karten-Snapshot"
    publisher_count = map_status.get("publisher_count")
    if isinstance(publisher_count, bool) or publisher_count != 1:
        return None, (
            "Die metrische Karte braucht genau einen Publisher; "
            f"gemeldet sind {publisher_count!r}"
        )
    summary = map_status.get("summary")
    if not isinstance(summary, dict):
        return None, "Kartenmanager-Status enthaelt keine map.summary"
    return _binding(
        summary.get("fingerprint"), summary.get("frame_id"),
        "Kartenmanager-Status")


def decode_semantic_binding(data: Any):
    """Liest nur einen editierbaren, vom Kartenmanager bestaetigten Bezug."""
    payload, error = _decode_json_status(data, "Semantik-Status")
    if error:
        return None, error
    semantic_map = payload.get("semantic_map")
    if not isinstance(semantic_map, dict):
        return None, "Semantik-Status enthaelt keine semantic_map"
    if semantic_map.get("editable") is not True:
        return None, "Semantische Karte ist nicht freigegeben/editierbar"
    map_ref = semantic_map.get("map_ref")
    if not isinstance(map_ref, dict):
        return None, "Semantik-Status enthaelt keine map_ref"
    binding, error = _binding(
        map_ref.get("fingerprint"), map_ref.get("frame_id"),
        "Semantik-Status")
    if error:
        return None, error
    manager = payload.get("map_manager")
    if not isinstance(manager, dict):
        return None, "Semantik-Status enthaelt keinen Kartenmanager-Bezug"
    if manager.get("observed_fingerprint") != binding.fingerprint:
        return None, "Semantik und beobachtete metrische Karte stimmen nicht ueberein"
    return binding, None


def matching_bindings(
        map_binding: Optional[MapBinding],
        semantic_binding: Optional[MapBinding]) -> bool:
    return (
        map_binding is not None
        and semantic_binding is not None
        and map_binding == semantic_binding
    )


def initialization_matches_bindings(
        map_binding: Optional[MapBinding],
        semantic_binding: Optional[MapBinding],
        initialized_fingerprint: Optional[str]) -> bool:
    """Bindet einen globalen AMCL-Reset unverwechselbar an seine Karte."""
    return (
        matching_bindings(map_binding, semantic_binding)
        and isinstance(initialized_fingerprint, str)
        and map_binding.fingerprint == initialized_fingerprint
    )


def decode_global_initialization_target(data: Any):
    """Liest einen kartenfesten Vollscan-Auftrag aus dem Guard-Status.

    ``scan_matching`` ist der sichere Ersatz fuer den nativen globalen
    AMCL-Reset: Erst der eindeutige Vollscan publiziert ``/initialpose``.
    ``completed`` bleibt fuer spaet beitretende Subscriber gueltig, solange
    Karte, Generation und einmalige ID identisch sind.
    """
    if not isinstance(data, str):
        return None, "Lokalisierungsstatus muss Text sein"
    try:
        size = len(data.encode("utf-8"))
    except UnicodeError:
        return None, "Lokalisierungsstatus enthaelt ungueltiges Unicode"
    if size > MAXIMUM_STATUS_BYTES:
        return None, (
            f"Lokalisierungsstatus ist groesser als {MAXIMUM_STATUS_BYTES} Bytes")
    try:
        payload = json.loads(data)
    except (json.JSONDecodeError, TypeError, RecursionError, UnicodeError):
        return None, "Lokalisierungsstatus enthaelt kein gueltiges JSON"
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        return None, "Lokalisierungsstatus hat kein unterstuetztes Schema"
    if payload.get("global_initialization") not in (
            "scan_matching", "completed"):
        return None, "Noch kein Vollscan-Auftrag"
    fingerprint = payload.get("map_fingerprint")
    if (
            not isinstance(fingerprint, str)
            or _FINGERPRINT_RE.fullmatch(fingerprint) is None):
        return None, "Vollscan-Auftrag hat keinen gueltigen Karten-Fingerprint"
    generation = payload.get("global_initialization_generation")
    if (
            isinstance(generation, bool)
            or not isinstance(generation, int)
            or generation <= 0):
        return None, "Vollscan-Auftrag hat keine gueltige Generation"
    initialization_id = payload.get("global_initialization_id")
    if (
            not isinstance(initialization_id, str)
            or _INITIALIZATION_ID_RE.fullmatch(initialization_id) is None):
        return None, "Vollscan-Auftrag hat keine gueltige Initialisierungs-ID"
    return GlobalInitializationTarget(
        fingerprint=fingerprint,
        generation=generation,
        initialization_id=initialization_id), None


def _finite_number(value: Any, label: str):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, f"{label} muss eine Zahl sein"
    number = float(value)
    if not math.isfinite(number):
        return None, f"{label} muss endlich sein"
    return number, None


def decode_global_scan_match(
        data: Any, *, expected_fingerprint: Optional[str],
        expected_generation: int, expected_initialization_id: Optional[str],
        minimum_score: float, minimum_endpoint_ratio: float,
        minimum_score_ratio: float, proof_holds=None):
    """Prueft einen Vollscan-Treffer gegen Karte und konkreten Global-Reset.

    ``proof_holds`` (search_proof, nur mit dem Schalter several_views des
    Waechters): Nennt der Treffer eine Regel, gilt deren Beleg statt des
    Bestenabstands. Ohne ``proof_holds`` zaehlt allein der Bestenabstand.
    """
    payload, error = _decode_json_status(data, "Vollscan-Status")
    if error:
        return None, error
    if payload.get("state") != "accepted":
        return None, "Vollscan-Status ist nicht akzeptiert"
    fingerprint = payload.get("map_fingerprint")
    if (
            not isinstance(fingerprint, str)
            or _FINGERPRINT_RE.fullmatch(fingerprint) is None):
        return None, "Vollscan-Status enthaelt keinen gueltigen Karten-Fingerprint"
    generation = payload.get("global_initialization_generation")
    if (
            isinstance(generation, bool)
            or not isinstance(generation, int)
            or generation <= 0):
        return None, "Vollscan-Status enthaelt keine gueltige Reset-Generation"
    initialization_id = payload.get("global_initialization_id")
    if (
            not isinstance(initialization_id, str)
            or _INITIALIZATION_ID_RE.fullmatch(initialization_id) is None):
        return None, "Vollscan-Status enthaelt keine gueltige Reset-ID"
    if fingerprint != expected_fingerprint:
        return None, "Vollscan-Treffer gehoert nicht zur aktuellen Karte"
    if generation != expected_generation:
        return None, "Vollscan-Treffer gehoert nicht zur aktuellen Reset-Generation"
    if initialization_id != expected_initialization_id:
        return None, "Vollscan-Treffer gehoert nicht zum aktuellen Global-Reset"

    pose = payload.get("pose")
    if not isinstance(pose, dict):
        return None, "Vollscan-Status enthaelt keine Pose"
    numbers = {}
    for key, label in (
            ("x_m", "Vollscan-x"),
            ("y_m", "Vollscan-y"),
            ("yaw_rad", "Vollscan-Winkel")):
        numbers[key], error = _finite_number(pose.get(key), label)
        if error:
            return None, error
    for key, label in (
            ("score", "Vollscan-Score"),
            ("endpoint_within_0_15_m_ratio", "Vollscan-Wandtrefferquote"),
            ("score_ratio", "Vollscan-Bestenabstand")):
        numbers[key], error = _finite_number(payload.get(key), label)
        if error:
            return None, error
    if not (0.0 <= numbers["score"] <= 1.0):
        return None, "Vollscan-Score liegt nicht zwischen 0 und 1"
    if not (0.0 <= numbers["endpoint_within_0_15_m_ratio"] <= 1.0):
        return None, "Vollscan-Wandtrefferquote liegt nicht zwischen 0 und 1"
    if numbers["score_ratio"] < 1.0:
        return None, "Vollscan-Bestenabstand ist ungueltig"
    limits = (minimum_score, minimum_endpoint_ratio, minimum_score_ratio)
    if not all(math.isfinite(limit) and limit > 0.0 for limit in limits):
        raise ValueError("Vollscan-Grenzen muessen endlich und positiv sein")
    if numbers["score"] < minimum_score:
        return None, "Vollscan-Gesamtscore ist zu klein"
    if numbers["endpoint_within_0_15_m_ratio"] < minimum_endpoint_ratio:
        return None, "Vollscan-Wandtrefferquote ist zu klein"
    if proof_holds is not None and "rule" in payload:
        holds, reason = proof_holds(
            payload["rule"], payload.get("proof"),
            score_ratio=numbers["score_ratio"],
            minimum_score_ratio=minimum_score_ratio)
        if not holds:
            return None, reason
    elif numbers["score_ratio"] < minimum_score_ratio:
        return None, "Vollscan-Treffer ist nicht eindeutig genug"
    return GlobalScanMatch(
        fingerprint=fingerprint,
        generation=generation,
        initialization_id=initialization_id,
        x_m=numbers["x_m"],
        y_m=numbers["y_m"],
        yaw_rad=numbers["yaw_rad"],
        score=numbers["score"],
        endpoint_ratio=numbers["endpoint_within_0_15_m_ratio"],
        score_ratio=numbers["score_ratio"]), None


def pose_matches_global_scan(
        x_m: float, y_m: float, yaw_rad: float,
        match: GlobalScanMatch, *, maximum_position_error_m: float,
        maximum_yaw_error_rad: float):
    """Bestaetigt, dass AMCL den akzeptierten LiDAR-Startwert annahm."""
    values = (
        x_m, y_m, yaw_rad, maximum_position_error_m,
        maximum_yaw_error_rad)
    if not all(math.isfinite(value) for value in values):
        return False, "AMCL/Vollscan-Vergleich enthaelt ungueltige Werte"
    if maximum_position_error_m <= 0.0 or maximum_yaw_error_rad <= 0.0:
        raise ValueError("AMCL/Vollscan-Grenzen muessen positiv sein")
    position_error = math.hypot(x_m - match.x_m, y_m - match.y_m)
    yaw_error = angular_distance(yaw_rad, match.yaw_rad)
    if position_error > maximum_position_error_m:
        return False, (
            f'AMCL ist {position_error:.3f} m vom Vollscan-Treffer entfernt')
    if yaw_error > maximum_yaw_error_rad:
        return False, (
            'AMCL-Winkel ist '
            f'{math.degrees(yaw_error):.1f} Grad vom Vollscan-Treffer entfernt')
    return True, "bestaetigt"


def covariance_quality(
        covariance: Any,
        *,
        maximum_position_stddev_m: float,
        maximum_yaw_stddev_rad: float):
    """Prueft die drei fuer den ebenen Roboter relevanten AMCL-Varianzen."""
    if isinstance(covariance, (str, bytes, bytearray)):
        return None, "AMCL-Kovarianz muss genau 36 Werte enthalten"
    try:
        covariance_length = len(covariance)
    except (TypeError, AttributeError):
        covariance_length = -1
    if covariance_length != 36:
        return None, "AMCL-Kovarianz muss genau 36 Werte enthalten"
    limits = (maximum_position_stddev_m, maximum_yaw_stddev_rad)
    if not all(math.isfinite(value) and value > 0.0 for value in limits):
        return None, "Kovarianzgrenzen muessen endlich und positiv sein"
    variances = []
    for index in (0, 7, 35):
        value = covariance[index]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, "AMCL-Kovarianz enthaelt keinen Zahlenwert"
        value = float(value)
        if not math.isfinite(value) or value < 0.0:
            return None, "AMCL-Kovarianz enthaelt eine ungueltige Varianz"
        variances.append(value)
    quality = CovarianceQuality(*(math.sqrt(value) for value in variances))
    if (
            quality.x_stddev_m > maximum_position_stddev_m
            or quality.y_stddev_m > maximum_position_stddev_m):
        return quality, "AMCL-Positionsunsicherheit ist noch zu gross"
    if quality.yaw_stddev_rad > maximum_yaw_stddev_rad:
        return quality, "AMCL-Winkelunsicherheit ist noch zu gross"
    return quality, None


def covariance_hysteresis_limits(
        previously_ready: bool,
        *,
        acquire_position_stddev_m: float,
        acquire_yaw_stddev_rad: float,
        release_position_stddev_m: float,
        release_yaw_stddev_rad: float) -> Tuple[float, float]:
    """Waehlt strengere Eintritts- und weitere Verlustgrenzen.

    Die weiteren Grenzen gelten nur, solange die Lokalisierung im unmittelbar
    vorherigen Guard-Tick freigegeben war. Jeder andere harte Fehler setzt den
    Guard auf die strengen Eintrittsgrenzen zurueck.
    """
    limits = (
        acquire_position_stddev_m,
        acquire_yaw_stddev_rad,
        release_position_stddev_m,
        release_yaw_stddev_rad,
    )
    if not all(math.isfinite(value) and value > 0.0 for value in limits):
        raise ValueError('Hysteresegrenzen muessen endlich und positiv sein')
    if (
            release_position_stddev_m < acquire_position_stddev_m
            or release_yaw_stddev_rad < acquire_yaw_stddev_rad):
        raise ValueError(
            'Verlustgrenzen duerfen nicht strenger als Eintrittsgrenzen sein')
    if previously_ready is True:
        return release_position_stddev_m, release_yaw_stddev_rad
    return acquire_position_stddev_m, acquire_yaw_stddev_rad


def transform_stability_hysteresis_limits(
        previously_ready: bool,
        *,
        acquire_translation_m: float,
        acquire_yaw_rad: float,
        release_translation_m: float,
        release_yaw_rad: float) -> Tuple[float, float]:
    """Waehlt strenge Erwerbs- und gemessene Fahrgrenzen fuer map->odom."""
    limits = (
        acquire_translation_m,
        acquire_yaw_rad,
        release_translation_m,
        release_yaw_rad,
    )
    if not all(math.isfinite(value) and value > 0.0 for value in limits):
        raise ValueError('TF-Stabilitaetsgrenzen muessen endlich und positiv sein')
    if (
            release_translation_m < acquire_translation_m
            or release_yaw_rad < acquire_yaw_rad):
        raise ValueError(
            'TF-Verlustgrenzen duerfen nicht strenger als Erwerbsgrenzen sein')
    if previously_ready is True:
        return release_translation_m, release_yaw_rad
    return acquire_translation_m, acquire_yaw_rad


def angular_distance(left: float, right: float) -> float:
    return abs(math.atan2(math.sin(left - right), math.cos(left - right)))


def transform_window_stable(
        samples: Sequence[Tuple[float, float, float, float]],
        *,
        minimum_duration_s: float,
        minimum_samples: int,
        maximum_translation_m: float,
        maximum_yaw_rad: float):
    """Prueft, ob map->odom ueber ein echtes Zeitfenster ruhig geblieben ist."""
    if len(samples) < minimum_samples:
        return False, "Noch zu wenige map->odom-Messpunkte"
    first = samples[0]
    last = samples[-1]
    if last[0] - first[0] < minimum_duration_s:
        return False, "map->odom ist noch nicht lange genug stabil"
    x0, y0, yaw0 = first[1], first[2], first[3]
    maximum_translation = max(
        math.hypot(sample[1] - x0, sample[2] - y0)
        for sample in samples
    )
    maximum_yaw = max(angular_distance(sample[3], yaw0) for sample in samples)
    if maximum_translation > maximum_translation_m:
        return False, "map->odom korrigiert die Position noch zu stark"
    if maximum_yaw > maximum_yaw_rad:
        return False, "map->odom korrigiert den Winkel noch zu stark"
    return True, "stabil"


def transform_window_motion(
        samples: Sequence[Tuple[float, float, float, float]]) -> Tuple[float, float, float]:
    """Liefert Dauer, maximale Translation und maximalen Winkel zum Fensterstart."""
    if not samples:
        return 0.0, 0.0, 0.0
    first = samples[0]
    last = samples[-1]
    maximum_translation = max(
        math.hypot(sample[1] - first[1], sample[2] - first[2])
        for sample in samples
    )
    maximum_yaw = max(
        angular_distance(sample[3], first[3]) for sample in samples)
    return max(0.0, last[0] - first[0]), maximum_translation, maximum_yaw


# ---------------------------------------------------------------------------
# Paket Wiederfinden: laufende Lagepruefung im Waechter (Entwurf Wiederfinden
# 2.4 und 2.13, Entscheidungen des Integrators 3.11 und 3.12). Reine
# Bausteine; noch nutzt sie kein Knoten. Der Waechter bekommt die Vorgaben
# spaeter als Parameter mit genau diesen Werten (eigene Aenderung).
# ---------------------------------------------------------------------------

# Ohne Bestaetigung hoechstens so weit fahren, wie der Start als Abweichung
# zulaesst (global_scan_maximum_seed_error_m 0,30 m bei 0,12 m/s: 2,5 s);
# gewaehlt die vorhandene Frist des Vollscan-Status im Waechter
# (global_scan_match_timeout_s 2,0 s), also hoechstens 0,24 m.
POSE_CHECK_TIMEOUT_S = 2.0
# Zwei uebereinstimmende Scans wie beim Start (required_consistent_matches),
# fuer den Verlust wie fuer den Erwerb.
POSE_CHECK_REFUTED_COUNT = 2
POSE_CHECK_CONFIRM_COUNT = 2
# "Gestuetzt" ueberbrueckt hoechstens die Toleranz des Starts
# (global_scan_maximum_seed_error_m).
POSE_CHECK_BRIDGE_DISTANCE_M = 0.30

POSE_CHECK_VERDICTS = ('confirmed', 'supported', 'occluded', 'refuted')
POSE_CHECK_KINDS = (
    'confirmed', 'supported', 'refuted', 'unconfirmed', 'stale', 'occluded',
    'unchecked', 'unbidden')
_REFUTED_LOSS_REASON = "Laser passt nicht mehr zur Karte: Standort verloren"
# Verlust von aussen (PoseCheckHold.lose), nur mit dem Zusatz "Bewegung
# scharf" des Waechters (unbidden_motion_loss): Amadeus wurde ohne Fahrbefehl
# bewegt. Gerades Schieben ohne Drehung sieht die Odometrie nicht (K-6k:
# 0,00 m Weg beim Anheben und Schieben ueber die Stuetzraeder); das bleibt
# Aufgabe der Lagepruefung.
POSE_CHECK_EXTERNAL_LOSS_KINDS = ('unbidden',)
# Weg je Urteil, wie pose_check.check_pose ihn setzt.
_POSE_CHECK_PATHS = {
    'confirmed': ('direct', 'window'),
    'supported': ('supported',),
    'occluded': ('none',),
    'refuted': ('none',),
}

# Kennung der Stetigkeit (Entwurf 2.13): Thema mit der Kennung der laufenden
# Epoche oder leer, im Takt des Waechters (publish_rate_hz 5,0) und bei jeder
# Aenderung. Ein Empfaenger wertet eine Kennung hoechstens fuenf Perioden.
CONTINUITY_EPOCH_TOPIC = '/localization/continuity_epoch'
CONTINUITY_EPOCH_PERIOD_S = 0.2
CONTINUITY_EPOCH_MAX_AGE_S = 1.0
_EPOCH_RE = re.compile(r"[0-9a-f]{32}")


@dataclass(frozen=True)
class PoseCheckSample:
    """Eine Probe der laufenden Lagepruefung, gebunden an den Suchauftrag.

    ``skipped`` heisst ausgesetzt (kein Urteil): Eine solche Probe bestaetigt
    nie etwas, zaehlt nicht als Probe fuer die Frist und beendet die
    Stetigkeit. Nur dann fehlen Stempel und Quote.

    ``search_possible_here``: Liesse die Vollscan-Suche die gepruefte Lage zu
    (Freiraum der Karte mindestens die Grenze der Suche)? None, wenn der
    Lokalisierer es nicht meldet oder die Lage nicht in einer freien Zelle
    liegt (dann sagt sie nichts ueber den Standort); nie bei ``skipped``.
    """
    sequence: int
    scan_stamp_ns: Optional[int]
    amcl_pose_stamp_ns: Optional[int]
    verdict: str
    endpoint_ratio: Optional[float]
    supported_ratio: Optional[float]
    informative_points: float
    reason: str
    search_possible_here: Optional[bool] = None


def _load_json_object(data: Any, label: str) -> Tuple[Optional[dict], Optional[str]]:
    if not isinstance(data, str):
        return None, f"{label} muss Text sein"
    try:
        size = len(data.encode("utf-8"))
    except UnicodeError:
        return None, f"{label} enthaelt ungueltiges Unicode"
    if size > MAXIMUM_STATUS_BYTES:
        return None, f"{label} ist groesser als {MAXIMUM_STATUS_BYTES} Bytes"
    try:
        payload = json.loads(data)
    except (json.JSONDecodeError, TypeError, RecursionError, UnicodeError):
        return None, f"{label} enthaelt kein gueltiges JSON"
    if not isinstance(payload, dict):
        return None, f"{label} muss ein JSON-Objekt sein"
    if payload.get("schema_version") != 1:
        return None, f"{label} hat keine unterstuetzte schema_version"
    return payload, None


def _order_binding_error(
        payload: dict, label: str, *, expected_fingerprint: Optional[str],
        expected_generation: int,
        expected_initialization_id: Optional[str]) -> Optional[str]:
    """Fehlertext, wenn der Status nicht zum aktuellen Suchauftrag gehoert."""
    fingerprint = payload.get("map_fingerprint")
    if (
            not isinstance(fingerprint, str)
            or _FINGERPRINT_RE.fullmatch(fingerprint) is None):
        return f"{label} enthaelt keinen gueltigen Karten-Fingerprint"
    generation = payload.get("global_initialization_generation")
    if (
            isinstance(generation, bool)
            or not isinstance(generation, int)
            or generation <= 0):
        return f"{label} enthaelt keine gueltige Reset-Generation"
    initialization_id = payload.get("global_initialization_id")
    if (
            not isinstance(initialization_id, str)
            or _INITIALIZATION_ID_RE.fullmatch(initialization_id) is None):
        return f"{label} enthaelt keine gueltige Reset-ID"
    if fingerprint != expected_fingerprint:
        return f"{label} gehoert nicht zur aktuellen Karte"
    if generation != expected_generation:
        return f"{label} gehoert nicht zur aktuellen Reset-Generation"
    if initialization_id != expected_initialization_id:
        return f"{label} gehoert nicht zum aktuellen Global-Reset"
    return None


def _stamp_ns(value: Any, label: str) -> Tuple[Optional[int], Optional[str]]:
    if not isinstance(value, dict):
        return None, f"{label} fehlt"
    sec = value.get("sec")
    nanosec = value.get("nanosec")
    for number in (sec, nanosec):
        if isinstance(number, bool) or not isinstance(number, int):
            return None, f"{label} ist ungueltig"
    if sec < 0 or not 0 <= nanosec < 1_000_000_000:
        return None, f"{label} ist ungueltig"
    stamp = sec * 1_000_000_000 + nanosec
    if stamp <= 0:
        return None, f"{label} hat keinen Zeitstempel"
    return stamp, None


def _optional_ratio(value: Any, label: str) -> Tuple[Optional[float], Optional[str]]:
    if value is None:
        return None, None
    number, error = _finite_number(value, label)
    if error:
        return None, error
    if not 0.0 <= number <= 1.0:
        return None, f"{label} liegt nicht zwischen 0 und 1"
    return number, None


def decode_pose_check(
        data: Any, *, expected_fingerprint: Optional[str],
        expected_generation: int, expected_initialization_id: Optional[str],
        minimum_amcl_pose_stamp_ns: Optional[int],
) -> Tuple[Optional[PoseCheckSample], Optional[str]]:
    """Liest eine Probe von /localization/pose_check_json, fail-closed.

    Gebunden wie ``decode_global_scan_match`` an Karte, Generation und ID des
    Suchauftrags. Eine gewertete Probe zaehlt nur, wenn ihre AMCL-Pose nicht
    aelter ist als die, mit der der Waechter den Suchtreffer bestaetigt hat
    (``minimum_amcl_pose_stamp_ns``); ohne diesen Mindeststempel gibt es gar
    keine Probe. Jeder Formfehler: keine Probe. Eine ausgesetzte Probe
    (``ok`` false, Urteil ``skipped``) kommt als ``skipped`` zurueck: Sie
    kann nur sperren und die Stetigkeit beenden, nie freigeben.
    """
    label = "Lagepruefung"
    if minimum_amcl_pose_stamp_ns is None:
        return None, (
            f"{label}: Mindeststempel der AMCL-Pose fehlt "
            "(Suchtreffer noch nicht bestaetigt)")
    if (
            isinstance(minimum_amcl_pose_stamp_ns, bool)
            or not isinstance(minimum_amcl_pose_stamp_ns, int)
            or minimum_amcl_pose_stamp_ns <= 0):
        raise ValueError(
            "Mindeststempel der AMCL-Pose muss eine positive ganze Zahl sein")
    payload, error = _load_json_object(data, label)
    if error:
        return None, error
    ok = payload.get("ok")
    if not isinstance(ok, bool):
        return None, f"{label} enthaelt kein ok"
    error = _order_binding_error(
        payload, label, expected_fingerprint=expected_fingerprint,
        expected_generation=expected_generation,
        expected_initialization_id=expected_initialization_id)
    if error:
        return None, error
    sequence = payload.get("sequence")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence <= 0:
        return None, f"{label} enthaelt keine gueltige Folgenummer"
    reason = payload.get("reason", "")
    if not isinstance(reason, str):
        return None, f"{label} enthaelt keinen Grund als Text"
    verdict = payload.get("verdict")
    stamps = {}
    if not ok:
        if verdict != "skipped":
            return None, f"{label} ohne ok=true muss ausgesetzt (skipped) sein"
        for key, name in (
                ("scan_stamp", "Scanstempel"),
                ("amcl_pose_stamp", "Stempel der AMCL-Pose")):
            stamps[key] = None
            if key in payload:
                stamps[key], error = _stamp_ns(payload[key], f"{label}: {name}")
                if error:
                    return None, error
        return PoseCheckSample(
            sequence=sequence, scan_stamp_ns=stamps["scan_stamp"],
            amcl_pose_stamp_ns=stamps["amcl_pose_stamp"], verdict="skipped",
            endpoint_ratio=None, supported_ratio=None, informative_points=0.0,
            reason=reason or "Lagepruefung ausgesetzt"), None
    if verdict not in POSE_CHECK_VERDICTS:
        return None, f"{label} enthaelt kein gueltiges Urteil"
    if payload.get("path") not in _POSE_CHECK_PATHS[verdict]:
        return None, f"{label}: Weg der Pruefung passt nicht zum Urteil"
    for key, name in (
            ("scan_stamp", "Scanstempel"),
            ("amcl_pose_stamp", "Stempel der AMCL-Pose")):
        stamps[key], error = _stamp_ns(payload.get(key), f"{label}: {name}")
        if error:
            return None, error
    if stamps["amcl_pose_stamp"] < minimum_amcl_pose_stamp_ns:
        return None, (
            f"{label} wertet eine AMCL-Pose von vor dem bestaetigten "
            "Suchtreffer")
    endpoint_ratio, error = _optional_ratio(
        payload.get("endpoint_within_0_15_m_ratio"),
        f"{label}: Wandtrefferquote")
    if error:
        return None, error
    if endpoint_ratio is None and verdict in ("confirmed", "supported"):
        return None, f"{label}: Wandtrefferquote fehlt"
    supported_ratio, error = _optional_ratio(
        payload.get("supported_ratio"), f"{label}: Anteil Treffer")
    if error:
        return None, error
    informative, error = _finite_number(
        payload.get("informative_points"), f"{label}: Punkte mit Aussage")
    if error:
        return None, error
    if informative < 0.0:
        return None, f"{label}: Punkte mit Aussage sind negativ"
    # Fuer Stufe suchen (Entscheidung 3.11); ein aelterer Lokalisierer sendet
    # das Feld nicht (None: unbekannt). Etwas anderes als ein Wahrheitswert
    # ist ein Formfehler.
    search_possible = payload.get("search_possible_here")
    if search_possible is not None and not isinstance(search_possible, bool):
        return None, f"{label}: search_possible_here ist kein Wahrheitswert"
    return PoseCheckSample(
        sequence=sequence, scan_stamp_ns=stamps["scan_stamp"],
        amcl_pose_stamp_ns=stamps["amcl_pose_stamp"], verdict=verdict,
        endpoint_ratio=endpoint_ratio, supported_ratio=supported_ratio,
        informative_points=informative, reason=reason,
        search_possible_here=search_possible), None


def _check_finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} muss eine Zahl sein")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{label} muss endlich sein")
    return number


def _check_positive(value: Any, label: str) -> float:
    number = _check_finite(value, label)
    if number <= 0.0:
        raise ValueError(f"{label} muss positiv sein")
    return number


def _check_count(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{label} muss eine ganze Zahl >= 1 sein")
    return value


def _optional_path(value: Any) -> Optional[float]:
    """Aufsummierter Weg der Odometrie; None heisst: nicht frisch."""
    if value is None:
        return None
    return _check_finite(value, "Weg der Odometrie")


@dataclass
class PoseCheckHold:
    """Halteregel der Freigabe aus der laufenden Lagepruefung (Entwurf 2.4).

    ``update`` je Probe, ``release`` je Takt und direkt nach jeder Probe.
    ``refuted_count`` Proben ``refuted`` in Folge setzen ``lost`` schon in
    ``update``, ob ``release`` dazwischen gerufen wird oder nicht. Aus
    ``lost`` fuehrt nur ``reset()`` (neuer Suchauftrag, Kartenwechsel,
    Neustart); Proben ``confirmed`` aendern daran nichts. Aus "veraltet" und
    "nicht pruefbar" fuehren zwei Proben ``confirmed`` in Folge heraus.
    Strahlen, die im kartierten Freiraum an etwas Neuem enden, wertet schon
    pose_check nicht gegen die Lage (Entscheidung 3.12 a); deshalb fuehrt
    ``occluded`` hier nie zum Verlust und ``supported`` nur nach mehr als
    der Toleranz des Starts gefahrenem Weg.
    """
    # Zwei uebereinstimmende Scans wie beim Start; Wert des Konstruktors,
    # damit schon ``update`` den Verlust setzt.
    refuted_count: int = POSE_CHECK_REFUTED_COUNT
    lost: bool = False
    lost_kind: Optional[str] = None
    lost_reason: Optional[str] = None
    latest: Optional[PoseCheckSample] = None
    latest_at: Optional[float] = None
    last_skipped_reason: Optional[str] = None
    last_skipped_at: Optional[float] = None
    last_confirmed_at: Optional[float] = None
    last_confirmed_path_m: Optional[float] = None
    # Urteil der wirklich juengsten Probe, auch "skipped" (``latest`` ist die
    # juengste gewertete). Fuer die Annahme eines neuen Auftrags: Nach dem
    # Schieben setzen die Proben oft erst aus (Gegenpruefung der
    # Nachbesserungen, Befund A).
    newest_verdict: Optional[str] = None
    newest_at: Optional[float] = None
    refuted_run: int = 0
    confirmed_run: int = 0
    _last_key: Optional[tuple] = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.refuted_count = _check_count(
            self.refuted_count, "Zahl der Widerlegungen")

    def reset(self) -> None:
        """Nur bei neuem Suchauftrag, Kartenwechsel oder Neustart."""
        self.lost = False
        self.lost_kind = None
        self.lost_reason = None
        self.latest = None
        self.latest_at = None
        self.last_skipped_reason = None
        self.last_skipped_at = None
        self.last_confirmed_at = None
        self.last_confirmed_path_m = None
        self.newest_verdict = None
        self.newest_at = None
        self.refuted_run = 0
        self.confirmed_run = 0
        self._last_key = None

    def update(self, sample: PoseCheckSample, *, now: float,
               odom_path_m: Optional[float]) -> None:
        if not isinstance(sample, PoseCheckSample):
            raise ValueError("Probe muss eine PoseCheckSample sein")
        if sample.verdict not in (*POSE_CHECK_VERDICTS, "skipped"):
            raise ValueError("Probe hat kein gueltiges Urteil")
        now = _check_finite(now, "Zeit")
        odom_path_m = _optional_path(odom_path_m)
        key = (
            sample.sequence, sample.scan_stamp_ns, sample.amcl_pose_stamp_ns,
            sample.verdict)
        if key == self._last_key:
            return  # dieselbe Nachricht noch einmal: nicht doppelt zaehlen
        self._last_key = key
        self.newest_verdict = sample.verdict
        self.newest_at = now
        if sample.verdict != "confirmed":
            self.confirmed_run = 0
        if sample.verdict == "skipped":
            # Kein Urteil: zaehlt nicht, setzt die Folge "refuted" nicht
            # zurueck und erneuert die Frist nicht.
            self.last_skipped_reason = sample.reason
            self.last_skipped_at = now
            return
        self.latest = sample
        self.latest_at = now
        if sample.verdict == "confirmed":
            self.confirmed_run += 1
            self.refuted_run = 0
            self.last_confirmed_at = now
            self.last_confirmed_path_m = odom_path_m
        elif sample.verdict == "supported":
            self.refuted_run = 0
        elif sample.verdict == "refuted":
            self.refuted_run += 1
            if self.refuted_run >= self.refuted_count and not self.lost:
                # Hier und nicht erst in release(): Folgen zwei Proben
                # confirmed, bevor release() gerufen wird, gaeben sie sonst
                # wieder frei (Befund 3 der Gegenpruefung).
                self._set_lost("refuted", _REFUTED_LOSS_REASON)
        # occluded: zaehlt nicht und setzt die Folge "refuted" nicht zurueck

    def distance_since_confirmed(
            self, odom_path_m: Optional[float]) -> Optional[float]:
        """Weg seit der letzten Probe ``confirmed``; None, wenn unbekannt."""
        odom_path_m = _optional_path(odom_path_m)
        if odom_path_m is None or self.last_confirmed_path_m is None:
            return None
        travelled = odom_path_m - self.last_confirmed_path_m
        return travelled if travelled >= 0.0 else None

    def _set_lost(self, kind: str, reason: str) -> Tuple[bool, str, str]:
        self.lost = True
        self.lost_kind = kind
        self.lost_reason = reason
        return False, reason, kind

    def lose(self, kind: str, reason: str) -> None:
        """Verlust von aussen (Art aus POSE_CHECK_EXTERNAL_LOSS_KINDS).

        Wirkt wie zwei Widerlegungen: ``lost`` bleibt bis ``reset()``, Proben
        ``confirmed`` aendern daran nichts. Ein schon bestehender Verlust
        bleibt, wie er ist (erste Ursache gilt). Nur der Waechter mit dem
        Zusatz "Bewegung scharf" ruft das (Bewegung ohne Fahrbefehl).
        """
        if kind not in POSE_CHECK_EXTERNAL_LOSS_KINDS:
            raise ValueError("Art eines Verlusts von aussen ist ungueltig")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Grund eines Verlusts von aussen fehlt")
        if self.lost:
            return
        self._set_lost(kind, reason.strip())

    def release(self, *, now: float, odom_path_m: Optional[float],
                previously_ready: bool, timeout_s: float,
                bridge_distance_m: float, refuted_count: int,
                confirm_count: int) -> Tuple[bool, Optional[str], str]:
        """(frei, Grund, Art). Art ist eine aus ``POSE_CHECK_KINDS``."""
        now = _check_finite(now, "Zeit")
        odom_path_m = _optional_path(odom_path_m)
        timeout_s = _check_positive(timeout_s, "Frist der Lagepruefung")
        bridge_distance_m = _check_positive(
            bridge_distance_m, "Bruecke der Lagepruefung")
        refuted_count = _check_count(refuted_count, "Zahl der Widerlegungen")
        if refuted_count != self.refuted_count:
            raise ValueError(
                "Zahl der Widerlegungen muss der des Konstruktors gleichen")
        confirm_count = _check_count(confirm_count, "Zahl der Bestaetigungen")
        if self.lost:
            return False, self.lost_reason, self.lost_kind
        if self.refuted_run >= refuted_count:
            return self._set_lost("refuted", _REFUTED_LOSS_REASON)
        latest = self.latest
        fresh = (
            latest is not None
            and 0.0 <= now - self.latest_at <= timeout_s)
        travelled = self.distance_since_confirmed(odom_path_m)
        if (
                previously_ready is True and fresh
                and latest.verdict == "supported"
                and travelled is not None and travelled > bridge_distance_m):
            return self._set_lost("unconfirmed", (
                f"Standort seit {bridge_distance_m:.2f} m nicht mehr streng "
                "bestaetigt: Neues im Blick"))
        if not fresh:
            reason = "Laufende Lagepruefung fehlt oder ist veraltet"
            if (
                    self.last_skipped_reason
                    and (self.latest_at is None
                         or self.last_skipped_at >= self.latest_at)):
                reason += f" (zuletzt ausgesetzt: {self.last_skipped_reason})"
            return False, reason, "stale"
        if (
                self.last_confirmed_at is not None
                and 0.0 <= now - self.last_confirmed_at <= timeout_s
                and (previously_ready is True
                     or self.confirmed_run >= confirm_count)):
            return True, None, "confirmed"
        if (
                previously_ready is True and latest.verdict == "supported"
                and travelled is not None):
            # travelled <= bridge_distance_m, sonst oben verloren
            return True, None, "supported"
        if latest.verdict == "occluded":
            return False, "Standort nicht pruefbar: Sicht verdeckt", "occluded"
        if latest.verdict == "supported":
            return False, (
                "Standort nur gestuetzt, noch nicht streng bestaetigt"), "unchecked"
        if latest.verdict == "refuted":
            return False, "Standort nicht bestaetigt", "unchecked"
        return False, (
            f"Standort erst {self.confirmed_run}-mal in Folge bestaetigt; "
            f"{confirm_count} noetig"), "unchecked"


class Continuity:
    """Kennung der Stetigkeit der Lage (Entwurf 2.4 und 2.13).

    Positiv festgelegt: Eine Epoche beginnt mit einer Probe ``confirmed`` bei
    gegebener Freigabe und frischer Odometrie und gilt nur, solange alles
    zutrifft: Freigabe gegeben, jede Probe seither ``confirmed`` oder
    ``supported``, kein Abstand zwischen zwei solchen Proben ueber der Frist,
    Odometrie frisch, keine Unterbrechung von aussen (Bewegung ohne Befehl,
    Umsehen-Fenster, Suchauftrag, Kartenwechsel). Was nicht aufgezaehlt ist,
    bricht die Epoche trotzdem, weil jede Probe sie neu tragen muss. Die
    naechste Epoche bekommt eine neue, zufaellige Kennung; ein Neustart des
    Waechters erzeugt ohnehin neue.

    ``sample`` je Probe (auch ``skipped``), ``step`` je Takt.
    """

    def __init__(self, *, new_id: Optional[Callable[[], str]] = None):
        self._new_id = new_id if new_id is not None else (
            lambda: uuid.uuid4().hex)
        self._epoch: Optional[str] = None
        self._previous: Optional[str] = None
        self._last_good_at: Optional[float] = None
        self.ended_reason: Optional[str] = None
        self.started = 0

    @property
    def epoch(self) -> Optional[str]:
        return self._epoch

    def _end(self, reason: str) -> None:
        if self._epoch is not None:
            self.ended_reason = reason
        self._epoch = None
        self._last_good_at = None

    def _start(self, now: float) -> None:
        candidate = self._new_id()
        if (
                not isinstance(candidate, str)
                or _EPOCH_RE.fullmatch(candidate) is None
                or candidate == self._previous):
            # fail-closed: lieber keine Epoche als eine wiederholte Kennung
            self.ended_reason = "Keine neue gueltige Kennung"
            return
        self._epoch = candidate
        self._previous = candidate
        self._last_good_at = now
        self.started += 1

    def _gap(self, now: float, timeout_s: float) -> bool:
        return (
            self._epoch is not None
            and not 0.0 <= now - self._last_good_at <= timeout_s)

    def sample(self, verdict: str, *, now: float, ready: bool,
               odom_fresh: bool, timeout_s: float) -> Optional[str]:
        """Je Probe, nachdem die Freigabe fuer diese Probe gewertet ist."""
        if verdict not in (*POSE_CHECK_VERDICTS, "skipped"):
            raise ValueError("Probe hat kein gueltiges Urteil")
        now = _check_finite(now, "Zeit")
        timeout_s = _check_positive(timeout_s, "Frist der Stetigkeit")
        if verdict not in ("confirmed", "supported"):
            self._end(f"Probe {verdict}")
        elif ready is not True:
            self._end("Freigabe fehlt")
        elif odom_fresh is not True:
            self._end("Odometrie fehlt oder ist veraltet")
        elif self._gap(now, timeout_s):
            self._end("Luecke zwischen zwei Proben")
            if verdict == "confirmed":
                self._start(now)
        elif self._epoch is not None:
            self._last_good_at = now
        elif verdict == "confirmed":
            self._start(now)
        return self._epoch

    def step(self, *, now: float, ready: bool, odom_fresh: bool,
             interrupted: Optional[str], timeout_s: float) -> Optional[str]:
        """Je Takt; ``interrupted`` nennt eine Unterbrechung von aussen."""
        now = _check_finite(now, "Zeit")
        timeout_s = _check_positive(timeout_s, "Frist der Stetigkeit")
        if interrupted:
            self._end(str(interrupted))
        elif ready is not True:
            self._end("Freigabe fehlt")
        elif odom_fresh is not True:
            self._end("Odometrie fehlt oder ist veraltet")
        elif self._gap(now, timeout_s):
            self._end("Luecke zwischen zwei Proben")
        return self._epoch


def continuity_epoch_text(epoch: Optional[str]) -> str:
    """Inhalt von /localization/continuity_epoch: Kennung oder leer."""
    if epoch is None:
        return ""
    if not isinstance(epoch, str) or _EPOCH_RE.fullmatch(epoch) is None:
        raise ValueError("Kennung der Stetigkeit ist ungueltig")
    return epoch


def decode_continuity_epoch(data: Any) -> Optional[str]:
    """Kennung aus dem Thema; leer, fremd oder ungueltig: keine Epoche."""
    if isinstance(data, str) and _EPOCH_RE.fullmatch(data) is not None:
        return data
    return None


def current_continuity_epoch(
        data: Any, received_at: Optional[float], now: float, *,
        max_age_s: float = CONTINUITY_EPOCH_MAX_AGE_S) -> Optional[str]:
    """Jetzt gueltige Kennung; leer, aelter als ``max_age_s`` oder kaputt: None."""
    max_age_s = _check_positive(max_age_s, "Hoechstalter der Kennung")
    now = _check_finite(now, "Zeit")
    if received_at is None:
        return None
    received_at = _check_finite(received_at, "Empfangszeit der Kennung")
    if not 0.0 <= now - received_at <= max_age_s:
        return None
    return decode_continuity_epoch(data)


def continuity_epoch_matches(
        track_epoch: Any, data: Any, received_at: Optional[float],
        now: float, *, max_age_s: float = CONTINUITY_EPOCH_MAX_AGE_S) -> bool:
    """Gilt eine gemerkte Kennung (etwa eines Spurpunkts) jetzt noch?"""
    current = current_continuity_epoch(
        data, received_at, now, max_age_s=max_age_s)
    return current is not None and decode_continuity_epoch(track_epoch) == current


def _exhausted_search_status(
        data: Any, *, expected_fingerprint: Optional[str],
        expected_generation: int,
        expected_initialization_id: Optional[str]) -> Optional[dict]:
    payload, error = _load_json_object(data, "Vollscan-Status")
    if error:
        return None
    # Waehrend ein Versuch rechnet ('searching'), ist der Auftrag nie
    # erschoepft: Auch der letzte Versuch kann noch angenommen werden.
    if (
            payload.get("ok") is not False
            or payload.get("state") in ("accepted", "searching")):
        return None
    if _order_binding_error(
            payload, "Vollscan-Status",
            expected_fingerprint=expected_fingerprint,
            expected_generation=expected_generation,
            expected_initialization_id=expected_initialization_id):
        return None
    if payload.get("exhausted") is not True:
        return None
    return payload


def global_scan_exhausted(
        data: Any, *, expected_fingerprint: Optional[str],
        expected_generation: int,
        expected_initialization_id: Optional[str]) -> bool:
    """Wahr nur, wenn der gebundene Suchauftrag seine Versuche verbraucht hat.

    Jeder Form- oder Bindungsfehler ist falsch: Der Ablauf wartet dann auf
    seine Frist, statt einen Auftrag vorschnell als gescheitert zu zaehlen.
    """
    return _exhausted_search_status(
        data, expected_fingerprint=expected_fingerprint,
        expected_generation=expected_generation,
        expected_initialization_id=expected_initialization_id) is not None


def global_scan_exhaustion(
        data: Any, *, expected_fingerprint: Optional[str],
        expected_generation: int, expected_initialization_id: Optional[str],
        minimum_score: float, minimum_endpoint_ratio: float) -> Optional[str]:
    """Warum der gebundene Suchauftrag ohne eindeutigen Treffer endete.

    None: nicht erschoepft (oder nicht gebunden, nicht lesbar).
    ``no_fit``: Der beste Kandidat des letzten Versuchs verfehlt Score oder
    Wandtrefferquote des Starts; der Scan passt nirgends gut genug zur Karte,
    etwa weil etwas Neues dicht vor dem Laser steht (Entscheidung 3.12 a).
    ``ambiguous``: Die Grenzen gelten, eindeutig war der Treffer nicht.
    ``unknown``: kein Kandidat des letzten Versuchs gemeldet. Das gilt auch,
    wenn der letzte Versuch mit einer Ausnahme scheiterte (zu wenige Punkte,
    TF fehlt): Dann stammen score und Quote im Status von einem frueheren
    Versuch (``result_attempt`` ungleich ``attempt``, oder ein Lokalisierer
    ohne ``result_attempt``), und darauf stuetzt sich keine Einordnung.
    """
    for value, label in (
            (minimum_score, "Mindestscore"),
            (minimum_endpoint_ratio, "Mindestquote")):
        number = _check_positive(value, label)
        if number > 1.0:
            raise ValueError(f"{label} darf hoechstens 1 sein")
    payload = _exhausted_search_status(
        data, expected_fingerprint=expected_fingerprint,
        expected_generation=expected_generation,
        expected_initialization_id=expected_initialization_id)
    if payload is None:
        return None
    attempt = payload.get("attempt")
    result_attempt = payload.get("result_attempt")
    if (
            isinstance(attempt, bool) or not isinstance(attempt, int)
            or isinstance(result_attempt, bool)
            or not isinstance(result_attempt, int)
            or result_attempt != attempt):
        return "unknown"
    score, score_error = _finite_number(payload.get("score"), "Vollscan-Score")
    ratio, ratio_error = _finite_number(
        payload.get("endpoint_within_0_15_m_ratio"), "Vollscan-Wandtrefferquote")
    if score_error or ratio_error:
        return "unknown"
    if score < minimum_score or ratio < minimum_endpoint_ratio:
        return "no_fit"
    return "ambiguous"

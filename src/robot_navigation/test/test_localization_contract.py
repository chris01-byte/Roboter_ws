import json
import math
from array import array
from pathlib import Path
import re

import pytest
import yaml

from robot_navigation import localization_contract as contract
from robot_navigation.localization_contract import (
    CONTINUITY_EPOCH_MAX_AGE_S,
    CONTINUITY_EPOCH_PERIOD_S,
    CONTINUITY_EPOCH_TOPIC,
    POSE_CHECK_BRIDGE_DISTANCE_M,
    POSE_CHECK_CONFIRM_COUNT,
    POSE_CHECK_REFUTED_COUNT,
    POSE_CHECK_TIMEOUT_S,
    Continuity,
    PoseCheckHold,
    PoseCheckSample,
    continuity_epoch_matches,
    continuity_epoch_text,
    covariance_hysteresis_limits,
    covariance_quality,
    current_continuity_epoch,
    decode_continuity_epoch,
    decode_global_initialization_target,
    decode_global_scan_match,
    decode_map_manager_binding,
    decode_pose_check,
    decode_semantic_binding,
    global_scan_exhausted,
    global_scan_exhaustion,
    initialization_matches_bindings,
    matching_bindings,
    pose_matches_global_scan,
    transform_stability_hysteresis_limits,
    transform_window_motion,
    transform_window_stable,
)
from robot_navigation.search_proof import proof_holds


FINGERPRINT = 'a' * 64
INITIALIZATION_ID = '1' * 32


def map_status(*, publisher_count=1, fingerprint=FINGERPRINT, ok=True):
    return json.dumps({
        'schema_version': 1,
        'ok': ok,
        'map': {
            'snapshot_available': True,
            'publisher_count': publisher_count,
            'summary': {'fingerprint': fingerprint, 'frame_id': 'map'},
        },
    })


def semantic_status(*, fingerprint=FINGERPRINT, observed=FINGERPRINT):
    return json.dumps({
        'schema_version': 1,
        'ok': True,
        'semantic_map': {
            'editable': True,
            'map_ref': {'fingerprint': fingerprint, 'frame_id': 'map'},
        },
        'map_manager': {'observed_fingerprint': observed},
    })


def global_scan_status(**overrides):
    payload = {
        'schema_version': 1,
        'ok': True,
        'state': 'accepted',
        'map_fingerprint': FINGERPRINT,
        'global_initialization_generation': 3,
        'global_initialization_id': INITIALIZATION_ID,
        'pose': {'x_m': 1.25, 'y_m': -1.15, 'yaw_rad': 0.7},
        'score': 0.98,
        'endpoint_within_0_15_m_ratio': 0.99,
        'score_ratio': 1.28,
    }
    payload.update(overrides)
    return json.dumps(payload)


def guard_status(**overrides):
    payload = {
        'schema_version': 1,
        'global_initialization': 'scan_matching',
        'map_fingerprint': FINGERPRINT,
        'global_initialization_generation': 3,
        'global_initialization_id': INITIALIZATION_ID,
    }
    payload.update(overrides)
    return json.dumps(payload)


def decode_scan(data):
    return decode_global_scan_match(
        data,
        expected_fingerprint=FINGERPRINT,
        expected_generation=3,
        expected_initialization_id=INITIALIZATION_ID,
        minimum_score=0.85,
        minimum_endpoint_ratio=0.85,
        minimum_score_ratio=1.15)


def test_matching_live_map_and_semantics_are_bound_by_fingerprint():
    metric, metric_error = decode_map_manager_binding(map_status())
    semantic, semantic_error = decode_semantic_binding(semantic_status())
    assert metric_error is None
    assert semantic_error is None
    assert matching_bindings(metric, semantic)


def test_duplicate_map_publishers_and_cross_map_semantics_fail_closed():
    binding, error = decode_map_manager_binding(
        map_status(publisher_count=2))
    assert binding is None
    assert 'genau einen Publisher' in error

    semantic, error = decode_semantic_binding(
        semantic_status(observed='b' * 64))
    assert semantic is None
    assert 'stimmen nicht ueberein' in error

    metric, _ = decode_map_manager_binding(map_status())
    semantic, _ = decode_semantic_binding(
        semantic_status(fingerprint='b' * 64, observed='b' * 64))
    assert not matching_bindings(metric, semantic)


def test_global_initialization_is_bound_to_the_current_map_fingerprint():
    metric, _ = decode_map_manager_binding(map_status())
    semantic, _ = decode_semantic_binding(semantic_status())
    assert initialization_matches_bindings(metric, semantic, FINGERPRINT)
    assert not initialization_matches_bindings(metric, semantic, 'b' * 64)
    assert not initialization_matches_bindings(metric, semantic, None)

    changed_semantic, _ = decode_semantic_binding(
        semantic_status(fingerprint='b' * 64, observed='b' * 64))
    assert not initialization_matches_bindings(
        metric, changed_semantic, FINGERPRINT)


def test_global_scan_target_accepts_only_a_bound_seed_cycle():
    target, error = decode_global_initialization_target(guard_status())
    assert error is None
    assert target.fingerprint == FINGERPRINT
    assert target.generation == 3
    assert target.initialization_id == INITIALIZATION_ID

    target, error = decode_global_initialization_target(
        guard_status(global_initialization='completed'))
    assert error is None
    assert target.generation == 3

    for changed in (
            {'global_initialization': 'waiting'},
            {'global_initialization': 'requested'},
            {'map_fingerprint': 'ungueltig'},
            {'global_initialization_generation': True},
            {'global_initialization_id': 'zu-kurz'}):
        target, error = decode_global_initialization_target(
            guard_status(**changed))
        assert target is None
        assert error


def test_global_scan_match_is_bound_to_map_generation_and_unique_reset():
    match, error = decode_scan(global_scan_status())
    assert error is None
    assert match.fingerprint == FINGERPRINT
    assert match.generation == 3

    for changed, expected_reason in (
            ({'map_fingerprint': 'b' * 64}, 'aktuellen Karte'),
            ({'global_initialization_generation': 4}, 'Reset-Generation'),
            ({'global_initialization_id': '2' * 32}, 'Global-Reset')):
        match, error = decode_scan(global_scan_status(**changed))
        assert match is None
        assert expected_reason in error


def test_global_scan_quality_and_amcl_seed_confirmation_are_fail_closed():
    for changed, expected_reason in (
            ({'score': 0.84}, 'Gesamtscore'),
            ({'endpoint_within_0_15_m_ratio': 0.84}, 'Wandtrefferquote'),
            ({'score_ratio': 1.14}, 'nicht eindeutig')):
        match, error = decode_scan(global_scan_status(**changed))
        assert match is None
        assert expected_reason in error

    match, error = decode_scan(global_scan_status())
    assert error is None
    confirmed, reason = pose_matches_global_scan(
        1.27, -1.16, 0.72, match,
        maximum_position_error_m=0.30,
        maximum_yaw_error_rad=math.radians(12.0))
    assert confirmed, reason

    confirmed, reason = pose_matches_global_scan(
        0.70, 0.38, math.radians(-123.0), match,
        maximum_position_error_m=0.30,
        maximum_yaw_error_rad=math.radians(12.0))
    assert not confirmed
    assert 'entfernt' in reason


def test_covariance_uses_planar_standard_deviations():
    covariance = array('d', [0.0] * 36)
    covariance[0] = 0.01
    covariance[7] = 0.0225
    covariance[35] = math.radians(5.0) ** 2
    quality, error = covariance_quality(
        covariance,
        maximum_position_stddev_m=0.20,
        maximum_yaw_stddev_rad=math.radians(10.0))
    assert error is None
    assert quality.x_stddev_m == 0.1
    assert math.isclose(quality.y_stddev_m, 0.15)

    covariance[0] = 0.25
    quality, error = covariance_quality(
        covariance,
        maximum_position_stddev_m=0.20,
        maximum_yaw_stddev_rad=math.radians(10.0))
    assert quality is not None
    assert 'Positionsunsicherheit' in error


def test_covariance_hysteresis_is_strict_to_acquire_and_wider_to_release():
    acquire = covariance_hysteresis_limits(
        False,
        acquire_position_stddev_m=0.20,
        acquire_yaw_stddev_rad=math.radians(10.0),
        release_position_stddev_m=0.30,
        release_yaw_stddev_rad=math.radians(15.0))
    maintain = covariance_hysteresis_limits(
        True,
        acquire_position_stddev_m=0.20,
        acquire_yaw_stddev_rad=math.radians(10.0),
        release_position_stddev_m=0.30,
        release_yaw_stddev_rad=math.radians(15.0))
    assert acquire == (0.20, math.radians(10.0))
    assert maintain == (0.30, math.radians(15.0))

    # Im Realtest erreichte AMCL waehrend korrekter Fahrt kurz 0,202 m und
    # 10,76 Grad. Das darf eine zuvor bestaetigte Pose nicht flappend sperren.
    covariance = array('d', [0.0] * 36)
    covariance[0] = 0.1975 ** 2
    covariance[7] = 0.2024 ** 2
    covariance[35] = math.radians(10.76) ** 2
    _, acquire_error = covariance_quality(
        covariance,
        maximum_position_stddev_m=acquire[0],
        maximum_yaw_stddev_rad=acquire[1])
    _, maintain_error = covariance_quality(
        covariance,
        maximum_position_stddev_m=maintain[0],
        maximum_yaw_stddev_rad=maintain[1])
    assert acquire_error
    assert maintain_error is None


def test_covariance_hysteresis_rejects_inverted_or_invalid_limits():
    for release_position, release_yaw in (
            (0.19, math.radians(15.0)),
            (0.30, math.radians(9.0)),
            (float('nan'), math.radians(15.0))):
        try:
            covariance_hysteresis_limits(
                False,
                acquire_position_stddev_m=0.20,
                acquire_yaw_stddev_rad=math.radians(10.0),
                release_position_stddev_m=release_position,
                release_yaw_stddev_rad=release_yaw)
        except ValueError:
            pass
        else:
            raise AssertionError('ungueltige Hysteresegrenzen akzeptiert')


def test_map_to_odom_must_cover_a_stable_real_time_window():
    stable = [
        (index * 0.4, 1.0 + index * 0.002, -0.5, math.radians(179.0))
        for index in range(9)
    ]
    ok, reason = transform_window_stable(
        stable,
        minimum_duration_s=3.0,
        minimum_samples=8,
        maximum_translation_m=0.08,
        maximum_yaw_rad=math.radians(5.0))
    assert ok, reason

    unstable = list(stable)
    unstable[-1] = (3.2, 1.20, -0.5, math.radians(-179.0))
    ok, reason = transform_window_stable(
        unstable,
        minimum_duration_s=3.0,
        minimum_samples=8,
        maximum_translation_m=0.08,
        maximum_yaw_rad=math.radians(5.0))
    assert not ok
    assert 'Position' in reason


def test_transform_stability_hysteresis_allows_measured_motion_corrections():
    acquire = transform_stability_hysteresis_limits(
        False,
        acquire_translation_m=0.08,
        acquire_yaw_rad=math.radians(5.0),
        release_translation_m=0.20,
        release_yaw_rad=math.radians(12.0))
    maintain = transform_stability_hysteresis_limits(
        True,
        acquire_translation_m=0.08,
        acquire_yaw_rad=math.radians(5.0),
        release_translation_m=0.20,
        release_yaw_rad=math.radians(12.0))
    assert acquire == (0.08, math.radians(5.0))
    assert maintain == (0.20, math.radians(12.0))

    # Realfahrt vom 15.08.2026: langsamer begrenzter Bogen, 640 TF-Messpunkte.
    # Normaler AMCL-Ausgleich erreichte in drei Sekunden 0,1601 m / 8,32 Grad.
    measured = [(0.0, 0.0, 0.0, 0.0),
                (3.0, 0.1601, 0.0, math.radians(8.32))]
    _, acquire_reason = transform_window_stable(
        measured, minimum_duration_s=2.4, minimum_samples=2,
        maximum_translation_m=acquire[0], maximum_yaw_rad=acquire[1])
    maintain_ok, maintain_reason = transform_window_stable(
        measured, minimum_duration_s=2.4, minimum_samples=2,
        maximum_translation_m=maintain[0], maximum_yaw_rad=maintain[1])
    assert 'Position' in acquire_reason
    assert maintain_ok, maintain_reason
    assert transform_window_motion(measured) == (
        3.0, 0.1601, math.radians(8.32))


def test_transform_stability_hysteresis_rejects_bad_limits():
    for release_translation, release_yaw in (
            (0.07, math.radians(12.0)),
            (0.20, math.radians(4.0)),
            (float('nan'), math.radians(12.0))):
        try:
            transform_stability_hysteresis_limits(
                False,
                acquire_translation_m=0.08,
                acquire_yaw_rad=math.radians(5.0),
                release_translation_m=release_translation,
                release_yaw_rad=release_yaw)
        except ValueError:
            pass
        else:
            raise AssertionError('ungueltige TF-Hysteresegrenzen akzeptiert')


def test_malformed_and_error_statuses_never_create_bindings():
    for payload in ('not json', json.dumps({'schema_version': 1, 'ok': False})):
        binding, error = decode_map_manager_binding(payload)
        assert binding is None
        assert error


# ---------------------------------------------------------------------------
# Paket Wiederfinden: laufende Lagepruefung im Waechter (Entwurf 2.4, 2.13)
# ---------------------------------------------------------------------------
PAKET = Path(__file__).resolve().parents[1]
AMCL_SEC = 1_700_000_000
MINDESTSTEMPEL = AMCL_SEC * 1_000_000_000


def pose_check_status(**overrides):
    """Probe mit den Schluesseln von global_scan_localizer._pose_check_payload."""
    payload = {
        'schema_version': 1, 'ok': True, 'sequence': 12,
        'map_fingerprint': FINGERPRINT,
        'global_initialization_generation': 3,
        'global_initialization_id': INITIALIZATION_ID,
        'verdict': 'confirmed',
        'map_to_odom_stamp': {'sec': AMCL_SEC + 1, 'nanosec': 0},
        'amcl_pose_stamp': {'sec': AMCL_SEC, 'nanosec': 0},
        'scan_stamp': {'sec': AMCL_SEC, 'nanosec': 400_000_000},
        'pose': {'x_m': 1.0, 'y_m': 2.0, 'yaw_rad': 0.3},
        'path': 'direct', 'reason': '', 'valid_scan_points': 1752,
        'rays': 720, 'score_at_pose': 0.95,
        'endpoint_within_0_15_m_ratio': 0.97, 'score_best': None,
        'hits': 698, 'occluded': 20, 'contradicting': 2,
        'supported_ratio': 0.997, 'informative_points': 1703.0,
        'best': {'x_m': 1.0, 'y_m': 2.0, 'yaw_rad': 0.3},
        'offset_m': 0.0, 'offset_yaw_deg': 0.0, 'at_window_edge': False,
        'edge_margin': None, 'compute_ms': 7.2, 'time': 0.0,
    }
    payload.update(overrides)
    return json.dumps(payload)


def skipped_status(**overrides):
    payload = {
        'schema_version': 1, 'ok': False, 'sequence': 13,
        'map_fingerprint': FINGERPRINT,
        'global_initialization_generation': 3,
        'global_initialization_id': INITIALIZATION_ID,
        'verdict': 'skipped', 'reason': 'AMCL-Pose fehlt',
        'compute_ms': 0.1, 'time': 0.0,
    }
    payload.update(overrides)
    return json.dumps(payload)


def decode_check(data, minimum=MINDESTSTEMPEL):
    return decode_pose_check(
        data, expected_fingerprint=FINGERPRINT, expected_generation=3,
        expected_initialization_id=INITIALIZATION_ID,
        minimum_amcl_pose_stamp_ns=minimum)


def test_lagepruefung_gebunden_an_karte_generation_und_id():
    sample, error = decode_check(pose_check_status())
    assert error is None
    assert sample == PoseCheckSample(
        sequence=12, scan_stamp_ns=MINDESTSTEMPEL + 400_000_000,
        amcl_pose_stamp_ns=MINDESTSTEMPEL, verdict='confirmed',
        endpoint_ratio=0.97, supported_ratio=0.997,
        informative_points=1703.0, reason='')
    for changed, text in (
            ({'map_fingerprint': 'b' * 64}, 'aktuellen Karte'),
            ({'global_initialization_generation': 4}, 'Reset-Generation'),
            ({'global_initialization_id': '2' * 32}, 'Global-Reset'),
            ({'map_fingerprint': 'A' * 64}, 'Fingerprint'),
            ({'global_initialization_generation': True}, 'Reset-Generation'),
            ({'global_initialization_id': None}, 'Reset-ID')):
        for status in (pose_check_status, skipped_status):
            sample, error = decode_check(status(**changed))
            assert sample is None
            assert text in error


@pytest.mark.parametrize('verdict,path', [
    ('confirmed', 'direct'), ('confirmed', 'window'),
    ('supported', 'supported'), ('occluded', 'none'), ('refuted', 'none')])
def test_jedes_urteil_mit_seinem_weg(verdict, path):
    sample, error = decode_check(pose_check_status(verdict=verdict, path=path))
    assert error is None and sample.verdict == verdict
    if verdict in ('occluded', 'refuted'):
        # Zu wenige Punkte oder Lage in belegter Zelle: Quote nicht gerechnet.
        sample, error = decode_check(pose_check_status(
            verdict=verdict, path=path, endpoint_within_0_15_m_ratio=None,
            supported_ratio=None, informative_points=0.0))
        assert error is None and sample.endpoint_ratio is None


def _riesig():
    return json.dumps({'schema_version': 1, 'ok': True,
                       'pad': 'x' * (1024 * 1024)})


@pytest.mark.parametrize('data', [
    None, b'{}', 5, 'kein json', '[]', _riesig(),
    pose_check_status(schema_version=2),
    pose_check_status(ok=None), pose_check_status(ok='true'),
    pose_check_status(ok=1),
    pose_check_status(sequence=True), pose_check_status(sequence=0),
    pose_check_status(sequence=-1), pose_check_status(sequence=1.5),
    pose_check_status(sequence=None), pose_check_status(reason=5),
    pose_check_status(verdict='skipped', path='none'),
    pose_check_status(verdict='gut'), pose_check_status(verdict=None),
    skipped_status(verdict='confirmed'), skipped_status(verdict=None),
    pose_check_status(path='none'), pose_check_status(path=None),
    pose_check_status(verdict='supported', path='direct'),
    pose_check_status(verdict='refuted', path='window'),
    pose_check_status(verdict='occluded', path='supported'),
    pose_check_status(scan_stamp=None),
    pose_check_status(amcl_pose_stamp=None),
    pose_check_status(scan_stamp={'sec': -1, 'nanosec': 0}),
    pose_check_status(scan_stamp={'sec': AMCL_SEC, 'nanosec': 1_000_000_000}),
    pose_check_status(scan_stamp={'sec': True, 'nanosec': 0}),
    pose_check_status(scan_stamp={'sec': float(AMCL_SEC), 'nanosec': 0}),
    pose_check_status(amcl_pose_stamp={'sec': 0, 'nanosec': 0}),
    pose_check_status(endpoint_within_0_15_m_ratio=float('nan')),
    pose_check_status(endpoint_within_0_15_m_ratio=1.2),
    pose_check_status(endpoint_within_0_15_m_ratio=-0.1),
    pose_check_status(endpoint_within_0_15_m_ratio='0.9'),
    pose_check_status(endpoint_within_0_15_m_ratio=None),
    pose_check_status(verdict='supported', path='supported',
                      endpoint_within_0_15_m_ratio=None),
    pose_check_status(supported_ratio=1.5),
    pose_check_status(supported_ratio=float('inf')),
    pose_check_status(informative_points=None),
    pose_check_status(informative_points=-1.0),
    pose_check_status(informative_points=float('inf')),
    skipped_status(amcl_pose_stamp={'sec': -1, 'nanosec': 0}),
    skipped_status(reason=None),
])
def test_jeder_formfehler_ergibt_keine_probe(data):
    sample, error = decode_check(data)
    assert sample is None
    assert error


def test_suche_hier_moeglich_wird_gelesen_nur_als_wahrheitswert():
    """Entscheidung 3.11: Angabe des Lokalisierers fuer Stufe suchen."""
    for wert in (True, False, None):
        for verdict, path in (('confirmed', 'direct'), ('refuted', 'none')):
            sample, error = decode_check(pose_check_status(
                verdict=verdict, path=path, search_possible_here=wert))
            assert error is None and sample.search_possible_here is wert
    # Aelterer Lokalisierer ohne das Feld: unbekannt.
    sample, error = decode_check(pose_check_status())
    assert error is None and sample.search_possible_here is None
    for falsch in ('true', 1, 0, 'false', [True]):
        sample, error = decode_check(pose_check_status(search_possible_here=falsch))
        assert sample is None and 'search_possible_here' in error
    # Eine ausgesetzte Probe sagt nie etwas darueber.
    sample, error = decode_check(skipped_status(search_possible_here=True))
    assert error is None and sample.search_possible_here is None


def test_nur_proben_ab_dem_mindeststempel_der_amcl_pose():
    sample, error = decode_check(pose_check_status(), minimum=MINDESTSTEMPEL + 1)
    assert sample is None
    assert 'vor dem bestaetigten Suchtreffer' in error
    for status in (pose_check_status(), skipped_status()):
        sample, error = decode_check(status, minimum=None)
        assert sample is None and 'Mindeststempel' in error
    sample, _ = decode_check(pose_check_status(
        amcl_pose_stamp={'sec': AMCL_SEC, 'nanosec': 5}))
    assert sample.amcl_pose_stamp_ns == MINDESTSTEMPEL + 5
    for minimum in (0, -5, True, 1.5):
        with pytest.raises(ValueError):
            decode_check(pose_check_status(), minimum=minimum)


def test_ausgesetzte_probe_kommt_als_skipped_und_kann_nur_sperren():
    sample, error = decode_check(skipped_status())
    assert error is None
    assert (sample.verdict, sample.scan_stamp_ns, sample.amcl_pose_stamp_ns) == (
        'skipped', None, None)
    assert sample.reason == 'AMCL-Pose fehlt'
    assert sample.endpoint_ratio is None and sample.informative_points == 0.0
    # Auch zu einer aelteren AMCL-Pose: ausgesetzt ist nie eine Bestaetigung.
    sample, error = decode_check(skipped_status(
        scan_stamp={'sec': AMCL_SEC, 'nanosec': 1},
        amcl_pose_stamp={'sec': AMCL_SEC - 5, 'nanosec': 0}))
    assert error is None and sample.verdict == 'skipped'
    assert sample.amcl_pose_stamp_ns == MINDESTSTEMPEL - 5_000_000_000
    sample, _ = decode_check(skipped_status(reason=''))
    assert sample.reason == 'Lagepruefung ausgesetzt'


def probe(verdict, sequence):
    return PoseCheckSample(
        sequence=sequence, scan_stamp_ns=MINDESTSTEMPEL + sequence,
        amcl_pose_stamp_ns=MINDESTSTEMPEL, verdict=verdict,
        endpoint_ratio=None if verdict == 'skipped' else 0.9,
        supported_ratio=None, informative_points=0.0,
        reason='TF fehlt' if verdict == 'skipped' else '')


class Halten:
    """Halteregel mit den Vorgaben; Proben alle 0,5 s, Freigabe je Probe."""

    def __init__(self):
        self.hold = PoseCheckHold()
        self.now = 100.0
        self.path = 0.0
        self.odom = True
        self.ready = False
        self.sequence = 0

    def release(self):
        free, reason, kind = self.hold.release(
            now=self.now, odom_path_m=self.path if self.odom else None,
            previously_ready=self.ready, timeout_s=POSE_CHECK_TIMEOUT_S,
            bridge_distance_m=POSE_CHECK_BRIDGE_DISTANCE_M,
            refuted_count=POSE_CHECK_REFUTED_COUNT,
            confirm_count=POSE_CHECK_CONFIRM_COUNT)
        assert kind in contract.POSE_CHECK_KINDS
        assert free == (reason is None)
        self.ready = free
        return free, reason, kind

    def probe(self, verdict, *, dt=0.5, path_step=0.0):
        self.now += dt
        self.path += path_step
        self.sequence += 1
        self.hold.update(probe(verdict, self.sequence), now=self.now,
                         odom_path_m=self.path if self.odom else None)
        return self.release()

    def warten(self, dt):
        self.now += dt
        return self.release()

    def erwerben(self):
        self.probe('confirmed')
        assert self.probe('confirmed') == (True, None, 'confirmed')


def test_erwerb_braucht_zwei_bestaetigte_proben_in_folge():
    halten = Halten()
    assert halten.release() == (
        False, 'Laufende Lagepruefung fehlt oder ist veraltet', 'stale')
    free, reason, kind = halten.probe('confirmed')
    assert (free, kind) == (False, 'unchecked') and '1-mal' in reason
    assert halten.probe('confirmed') == (True, None, 'confirmed')
    for zwischen in ('skipped', 'occluded', 'supported', 'refuted'):
        halten = Halten()
        halten.probe('confirmed')
        halten.probe(zwischen)
        assert halten.probe('confirmed')[0] is False, zwischen
        assert halten.probe('confirmed') == (True, None, 'confirmed')


def test_zwei_widerlegte_in_folge_setzen_lost_eine_nicht():
    halten = Halten()
    halten.erwerben()
    assert halten.probe('refuted') == (True, None, 'confirmed')
    assert not halten.hold.lost
    assert halten.probe('refuted') == (
        False, 'Laser passt nicht mehr zur Karte: Standort verloren', 'refuted')
    assert halten.hold.lost and halten.hold.lost_kind == 'refuted'
    # Auch vor jeder Freigabe (angenommen und gleich widerlegt).
    halten = Halten()
    halten.probe('refuted')
    assert halten.probe('refuted')[2] == 'refuted' and halten.hold.lost


@pytest.mark.parametrize('zwischen,verloren', [
    ('occluded', True), ('skipped', True), ('supported', False),
    ('confirmed', False)])
def test_folge_reisst_nur_durch_bestaetigt_oder_gestuetzt(zwischen, verloren):
    halten = Halten()
    halten.erwerben()
    halten.probe('refuted')
    halten.probe(zwischen)
    halten.probe('refuted')
    assert halten.hold.lost is verloren


def test_aus_lost_fuehren_bestaetigte_proben_nicht_heraus_nur_reset():
    halten = Halten()
    halten.erwerben()
    halten.probe('refuted')
    halten.probe('refuted')
    for _ in range(20):
        assert halten.probe('confirmed')[:1] == (False,)
    assert halten.release()[2] == 'refuted'
    halten.hold.reset()
    assert halten.release()[2] == 'stale' and not halten.hold.lost
    halten.erwerben()


def test_ohne_probe_nach_der_frist_gesperrt_zwei_bestaetigte_geben_frei():
    halten = Halten()
    halten.erwerben()
    assert halten.warten(1.9) == (True, None, 'confirmed')
    assert halten.warten(0.2) == (
        False, 'Laufende Lagepruefung fehlt oder ist veraltet', 'stale')
    halten.erwerben()
    # Nur ausgesetzte Proben: nach der Frist veraltet, mit dem Grund.
    for _ in range(4):
        assert halten.probe('skipped')[0] is True
    free, reason, kind = halten.probe('skipped')
    assert (free, kind) == (False, 'stale')
    assert reason.endswith('(zuletzt ausgesetzt: TF fehlt)')
    halten.erwerben()


def test_verdeckt_haelt_hoechstens_die_frist_und_fuehrt_nie_zum_verlust():
    halten = Halten()
    halten.erwerben()
    for _ in range(4):                         # bis 2,0 s nach der Bestaetigung
        assert halten.probe('occluded') == (True, None, 'confirmed')
    for _ in range(20):
        assert halten.probe('occluded') == (
            False, 'Standort nicht pruefbar: Sicht verdeckt', 'occluded')
    assert not halten.hold.lost
    halten.erwerben()


def test_gestuetzt_haelt_bis_zur_bruecke_erwirbt_nie_und_nie_ohne_odometrie():
    halten = Halten()
    halten.erwerben()
    arten = [halten.probe('supported', path_step=0.04)[2] for _ in range(7)]
    assert arten == ['confirmed'] * 4 + ['supported'] * 3   # 0,28 m
    free, reason, kind = halten.probe('supported', path_step=0.04)   # 0,32 m
    assert (free, kind) == (False, 'unconfirmed') and halten.hold.lost
    assert reason == (
        'Standort seit 0.30 m nicht mehr streng bestaetigt: Neues im Blick')
    # Entscheidung 3.12 a: etwas Neues im Blick heisst nicht "verloren".
    assert 'verloren' not in reason
    # Im Stand haelt "gestuetzt" beliebig lange.
    halten = Halten()
    halten.erwerben()
    assert {halten.probe('supported')[2] for _ in range(120)} == {
        'confirmed', 'supported'}
    assert halten.release() == (True, None, 'supported')
    # Erwirbt nie.
    halten = Halten()
    for _ in range(10):
        assert halten.probe('supported') == (
            False, 'Standort nur gestuetzt, noch nicht streng bestaetigt',
            'unchecked')
    # Ohne frische Odometrie haelt es nicht, ist aber kein Verlust.
    halten = Halten()
    halten.erwerben()
    halten.odom = False
    arten = [halten.probe('supported')[2] for _ in range(6)]
    assert arten[-1] == 'unchecked' and not halten.hold.lost
    # Weg seit der letzten Bestaetigung unbekannt (Odometrie fehlte dort).
    halten = Halten()
    halten.odom = False
    halten.erwerben()
    halten.odom = True
    arten = [halten.probe('supported', path_step=0.5)[2] for _ in range(6)]
    assert arten[-1] == 'unchecked' and not halten.hold.lost
    assert halten.hold.distance_since_confirmed(1.0) is None


def test_einzelne_widerlegte_probe_sperrt_ohne_freigabe_nur_vorlaeufig():
    halten = Halten()
    halten.probe('refuted')
    assert halten.release() == (False, 'Standort nicht bestaetigt', 'unchecked')
    halten.probe('confirmed')
    assert halten.probe('confirmed') == (True, None, 'confirmed')


def test_juengste_probe_auch_ausgesetzt():
    """Gegenpruefung der Nachbesserungen, Befund A: ``latest`` ist die
    juengste gewertete Probe; ``newest_verdict`` ist die juengste ueberhaupt,
    auch "skipped". Doppelte Nachrichten aendern sie nicht, reset() leert sie."""
    hold = PoseCheckHold()
    assert (hold.newest_verdict, hold.newest_at) == (None, None)
    hold.update(probe('confirmed', 1), now=100.0, odom_path_m=0.0)
    assert (hold.newest_verdict, hold.newest_at) == ('confirmed', 100.0)
    hold.update(probe('skipped', 2), now=100.5, odom_path_m=0.0)
    assert hold.latest.verdict == 'confirmed'
    assert (hold.newest_verdict, hold.newest_at) == ('skipped', 100.5)
    # dieselbe Nachricht noch einmal: unveraendert
    hold.update(probe('skipped', 2), now=101.0, odom_path_m=0.0)
    assert hold.newest_at == 100.5
    hold.update(probe('refuted', 3), now=101.5, odom_path_m=0.0)
    assert (hold.latest.verdict, hold.newest_verdict) == ('refuted', 'refuted')
    hold.reset()
    assert (hold.newest_verdict, hold.newest_at) == (None, None)


def test_verlust_entsteht_in_update_auch_ohne_release_dazwischen():
    # Befund 3 der Gegenpruefung: refuted, refuted, confirmed, confirmed
    # ohne release() dazwischen gab frueher wieder frei.
    hold = PoseCheckHold()
    for nummer, urteil in enumerate(
            ('refuted', 'refuted', 'confirmed', 'confirmed'), start=1):
        hold.update(probe(urteil, nummer), now=100.0 + 0.5 * nummer,
                    odom_path_m=0.0)
        if nummer == 2:
            assert hold.lost and hold.lost_kind == 'refuted'
    assert hold.release(
        now=102.0, odom_path_m=0.0, previously_ready=False,
        timeout_s=POSE_CHECK_TIMEOUT_S,
        bridge_distance_m=POSE_CHECK_BRIDGE_DISTANCE_M,
        refuted_count=POSE_CHECK_REFUTED_COUNT,
        confirm_count=POSE_CHECK_CONFIRM_COUNT) == (
        False, 'Laser passt nicht mehr zur Karte: Standort verloren', 'refuted')
    assert hold.lost
    # Eine einzelne widerlegte Probe setzt nichts; die Zahl kommt aus dem
    # Konstruktor und reset() behaelt sie.
    drei = PoseCheckHold(refuted_count=3)
    for nummer in (1, 2):
        drei.update(probe('refuted', nummer), now=float(nummer), odom_path_m=0.0)
    assert not drei.lost
    drei.update(probe('refuted', 3), now=3.0, odom_path_m=0.0)
    assert drei.lost
    drei.reset()
    assert drei.refuted_count == 3 and not drei.lost


def test_zahl_der_widerlegungen_aus_dem_konstruktor_gilt_auch_in_release():
    for falsch in (0, True, 1.5, None):
        with pytest.raises(ValueError):
            PoseCheckHold(refuted_count=falsch)
    with pytest.raises(ValueError):
        PoseCheckHold().release(
            now=1.0, odom_path_m=0.0, previously_ready=False, timeout_s=2.0,
            bridge_distance_m=0.3, refuted_count=3, confirm_count=2)


def test_dieselbe_probe_zaehlt_nicht_doppelt():
    hold = PoseCheckHold()
    sample = probe('refuted', 1)
    for _ in range(3):
        hold.update(sample, now=1.0, odom_path_m=0.0)
    assert hold.refuted_run == 1


def test_verlust_von_aussen_wirkt_wie_zwei_widerlegungen():
    """Zusatz bewegung_scharf (Waechter Commit 21): Bewegung ohne Fahrbefehl
    setzt den Verlust der Art unbidden; nur reset() fuehrt heraus."""
    assert contract.POSE_CHECK_EXTERNAL_LOSS_KINDS == ('unbidden',)
    assert 'unbidden' in contract.POSE_CHECK_KINDS
    grund = 'Amadeus wurde ohne Fahrbefehl bewegt: Standort verloren'
    halten = Halten()
    halten.erwerben()
    halten.hold.lose('unbidden', grund)
    assert (halten.hold.lost, halten.hold.lost_kind, halten.hold.lost_reason) == (
        True, 'unbidden', grund)
    assert halten.release() == (False, grund, 'unbidden')
    for _ in range(6):
        assert halten.probe('confirmed') == (False, grund, 'unbidden')
    halten.hold.reset()
    assert not halten.hold.lost and halten.hold.lost_kind is None
    halten.erwerben()
    # Ein bestehender Verlust bleibt, wie er ist (erste Ursache gilt)
    halten.probe('refuted')
    halten.probe('refuted')
    halten.hold.lose('unbidden', grund)
    assert halten.hold.lost_kind == 'refuted'
    assert halten.release()[2] == 'refuted'


@pytest.mark.parametrize('art, grund', [
    ('refuted', 'x'), ('unconfirmed', 'x'), ('', 'x'), (None, 'x'),
    ('unbidden', ''), ('unbidden', '  '), ('unbidden', None)])
def test_verlust_von_aussen_nur_mit_art_und_grund(art, grund):
    halten = Halten()
    halten.erwerben()
    with pytest.raises(ValueError):
        halten.hold.lose(art, grund)
    assert not halten.hold.lost


def test_halteregel_wirft_bei_ungueltigen_eingaben():
    hold = PoseCheckHold()
    gueltig = dict(
        now=1.0, odom_path_m=0.0, previously_ready=False, timeout_s=2.0,
        bridge_distance_m=0.3, refuted_count=2, confirm_count=2)
    for changed in (
            {'timeout_s': 0.0}, {'timeout_s': float('nan')},
            {'bridge_distance_m': -0.1}, {'refuted_count': 0},
            {'confirm_count': True}, {'now': float('inf')},
            {'odom_path_m': float('nan')}):
        with pytest.raises(ValueError):
            hold.release(**{**gueltig, **changed})
    with pytest.raises(ValueError):
        hold.update('confirmed', now=1.0, odom_path_m=0.0)
    with pytest.raises(ValueError):
        hold.update(probe('gut', 1), now=1.0, odom_path_m=0.0)


class Kennungen:
    def __init__(self, *werte):
        self.werte = list(werte)
        self.zaehler = 0

    def __call__(self):
        if self.werte:
            return self.werte.pop(0)
        self.zaehler += 1
        return f'{self.zaehler:032x}'


def stetig(continuity, verdict, now, *, ready=True, odom=True):
    return continuity.sample(
        verdict, now=now, ready=ready, odom_fresh=odom,
        timeout_s=POSE_CHECK_TIMEOUT_S)


def takt(continuity, now, *, ready=True, odom=True, interrupted=None):
    return continuity.step(
        now=now, ready=ready, odom_fresh=odom, interrupted=interrupted,
        timeout_s=POSE_CHECK_TIMEOUT_S)


def test_epoche_beginnt_nur_mit_bestaetigter_probe_bei_freigabe():
    continuity = Continuity(new_id=Kennungen())
    assert stetig(continuity, 'supported', 0.0) is None
    assert stetig(continuity, 'confirmed', 0.5, ready=False) is None
    assert stetig(continuity, 'confirmed', 1.0, odom=False) is None
    epoche = stetig(continuity, 'confirmed', 1.5)
    assert epoche == f'{1:032x}' and continuity.epoch == epoche
    assert stetig(continuity, 'supported', 2.0) == epoche
    assert takt(continuity, 2.2) == epoche
    assert stetig(continuity, 'confirmed', 2.5) == epoche


UNTERBRECHUNGEN = {
    'refuted': lambda c, t: stetig(c, 'refuted', t),
    'occluded': lambda c, t: stetig(c, 'occluded', t),
    'skipped': lambda c, t: stetig(c, 'skipped', t),
    'luecke_im_takt': lambda c, t: takt(c, t + POSE_CHECK_TIMEOUT_S),
    'luecke_bei_der_probe': lambda c, t: stetig(
        c, 'supported', t + POSE_CHECK_TIMEOUT_S),
    'sperre': lambda c, t: takt(c, t, ready=False),
    'sperre_bei_der_probe': lambda c, t: stetig(c, 'supported', t, ready=False),
    'odometrie_alt': lambda c, t: takt(c, t, odom=False),
    'bewegung_ohne_befehl': lambda c, t: takt(
        c, t, interrupted='Bewegung ohne Befehl'),
    'umsehen_fenster': lambda c, t: takt(c, t, interrupted='Umsehen-Fenster'),
    'neuer_suchauftrag': lambda c, t: takt(c, t, interrupted='Suchauftrag'),
    'kartenwechsel': lambda c, t: takt(c, t, interrupted='Kartenwechsel'),
}


@pytest.mark.parametrize('art', sorted(UNTERBRECHUNGEN))
def test_jede_unterbrechung_beendet_die_epoche_neue_kennung_danach(art):
    continuity = Continuity()
    stetig(continuity, 'confirmed', 10.0)
    erste = stetig(continuity, 'supported', 10.5)
    assert erste is not None
    assert UNTERBRECHUNGEN[art](continuity, 11.0) is None
    assert continuity.epoch is None and continuity.ended_reason
    assert takt(continuity, 13.5) is None              # bleibt leer
    assert stetig(continuity, 'supported', 14.0) is None
    zweite = stetig(continuity, 'confirmed', 14.5)
    assert zweite is not None and zweite != erste


def test_luecke_vor_einer_bestaetigten_probe_beginnt_neue_epoche():
    continuity = Continuity(new_id=Kennungen())
    erste = stetig(continuity, 'confirmed', 0.0)
    zweite = stetig(continuity, 'confirmed', 2.1)
    assert erste != zweite and zweite is not None
    assert continuity.ended_reason == 'Luecke zwischen zwei Proben'


def test_kennungen_wiederholen_sich_nicht():
    continuity = Continuity()
    gesehen = []
    for index in range(1000):
        gesehen.append(stetig(continuity, 'confirmed', index * 1.0))
        stetig(continuity, 'occluded', index * 1.0 + 0.5)
    assert len(set(gesehen)) == 1000
    assert all(re.fullmatch('[0-9a-f]{32}', kennung) for kennung in gesehen)
    # Eine Quelle, die sich wiederholt oder Unsinn liefert: keine Epoche.
    continuity = Continuity(new_id=Kennungen('a' * 32, 'a' * 32, 'nicht hex'))
    assert stetig(continuity, 'confirmed', 0.0) == 'a' * 32
    stetig(continuity, 'refuted', 0.5)
    assert stetig(continuity, 'confirmed', 1.0) is None
    assert stetig(continuity, 'confirmed', 1.5) is None
    assert stetig(continuity, 'confirmed', 2.0) == f'{1:032x}'
    # Ein neuer Waechter (Neustart) beginnt mit eigenen Kennungen.
    assert stetig(Continuity(), 'confirmed', 0.0) not in gesehen
    with pytest.raises(ValueError):
        stetig(continuity, 'gut', 3.0)


def test_thema_der_stetigkeit_kennung_oder_leer_hoechstens_eine_sekunde():
    kennung = '0123456789abcdef' * 2
    assert CONTINUITY_EPOCH_TOPIC == '/localization/continuity_epoch'
    assert continuity_epoch_text(None) == ''
    assert continuity_epoch_text(kennung) == kennung
    for falsch in ('', 'x', kennung.upper(), 5):
        with pytest.raises(ValueError):
            continuity_epoch_text(falsch)
    assert decode_continuity_epoch(kennung) == kennung
    for falsch in ('', None, kennung.upper(), kennung + ' ', kennung[:-1], 7):
        assert decode_continuity_epoch(falsch) is None
    assert current_continuity_epoch(kennung, 10.0, 11.0) == kennung
    assert current_continuity_epoch(kennung, 10.0, 11.01) is None
    assert current_continuity_epoch(kennung, 10.0, 9.9) is None
    assert current_continuity_epoch(kennung, None, 11.0) is None
    assert current_continuity_epoch('', 10.0, 10.1) is None
    assert continuity_epoch_matches(kennung, kennung, 10.0, 10.5)
    assert not continuity_epoch_matches('f' * 32, kennung, 10.0, 10.5)
    assert not continuity_epoch_matches(kennung, '', 10.0, 10.5)
    assert not continuity_epoch_matches(kennung, kennung, 10.0, 11.5)
    assert not continuity_epoch_matches(None, kennung, 10.0, 10.5)
    with pytest.raises(ValueError):
        current_continuity_epoch(kennung, 10.0, 10.5, max_age_s=0.0)


def search_status(**overrides):
    payload = {
        'schema_version': 1, 'ok': False, 'state': 'rejected',
        'reason': 'Kein eindeutiger Treffer nach 5 Versuchen', 'attempt': 5,
        'consistent_matches': 0, 'map_fingerprint': FINGERPRINT,
        'global_initialization_generation': 3,
        'global_initialization_id': INITIALIZATION_ID,
        'score': 0.91, 'endpoint_within_0_15_m_ratio': 0.93,
        'score_ratio': 1.05, 'exhausted': True, 'result_attempt': 5,
        'time': 0.0,
    }
    payload.update(overrides)
    return json.dumps(payload)


def exhaustion(data):
    return global_scan_exhaustion(
        data, expected_fingerprint=FINGERPRINT, expected_generation=3,
        expected_initialization_id=INITIALIZATION_ID, minimum_score=0.85,
        minimum_endpoint_ratio=0.85)


def exhausted(data):
    return global_scan_exhausted(
        data, expected_fingerprint=FINGERPRINT, expected_generation=3,
        expected_initialization_id=INITIALIZATION_ID)


def test_erschoepfter_suchauftrag_nicht_eindeutig_oder_passt_nirgends():
    assert exhaustion(search_status()) == 'ambiguous'
    assert exhaustion(search_status(score=0.6)) == 'no_fit'
    assert exhaustion(search_status(endpoint_within_0_15_m_ratio=0.81)) == 'no_fit'
    ohne = json.loads(search_status())
    for key in ('score', 'endpoint_within_0_15_m_ratio', 'score_ratio'):
        ohne.pop(key)
    assert exhaustion(json.dumps(ohne)) == 'unknown'
    assert exhaustion(search_status(score=float('nan'))) == 'unknown'
    for data in (search_status(), search_status(score=0.6), json.dumps(ohne)):
        assert exhausted(data) is True


@pytest.mark.parametrize('data', [
    search_status(exhausted=False), search_status(exhausted='true'),
    search_status(exhausted=1), search_status(exhausted=None),
    search_status(state='accepted'), search_status(ok=True),
    # Befund 2 der Gegenpruefung: der letzte Versuch rechnet noch und kann
    # angenommen werden; ein Stand, der dabei exhausted meldet, zaehlt nicht.
    search_status(state='searching', reason='Bewerte Vollscan, Versuch 5'),
    search_status(ok=None), search_status(map_fingerprint='b' * 64),
    search_status(global_initialization_generation=4),
    search_status(global_initialization_id='2' * 32),
    search_status(schema_version=2), 'kein json', None, '[]',
])
def test_nicht_erschoepft_nicht_gebunden_oder_kaputt_zaehlt_nicht(data):
    assert exhaustion(data) is None
    assert exhausted(data) is False


@pytest.mark.parametrize('aenderung', [
    {'result_attempt': 4},                # letzter Versuch ohne Ergebnis
    {'result_attempt': 1},
    {'result_attempt': None},
    {'result_attempt': True},
    {'result_attempt': '5'},
    {'result_attempt': 5.0},
    {'attempt': True, 'result_attempt': True},
])
def test_einordnung_nur_am_ergebnis_des_letzten_versuchs(aenderung):
    """Offener Punkt der Nachbesserung: Scheitert der letzte Versuch mit
    einer Ausnahme (zu wenige Punkte, TF fehlt), stuetzt sich no_fit oder
    ambiguous nie auf die Werte eines frueheren Versuchs."""
    for werte in ({}, {'score': 0.6}, {'endpoint_within_0_15_m_ratio': 0.81}):
        data = search_status(**werte, **aenderung)
        assert exhaustion(data) == 'unknown'
        assert exhausted(data) is True        # erschoepft bleibt erschoepft
    # Ein Lokalisierer ohne das Feld (vor dieser Aenderung): keine Einordnung.
    ohne = json.loads(search_status(score=0.6))
    ohne.pop('result_attempt')
    assert exhaustion(json.dumps(ohne)) == 'unknown'
    # Mit dem Ergebnis des letzten Versuchs wie bisher.
    assert exhaustion(search_status(score=0.6)) == 'no_fit'
    assert exhaustion(search_status()) == 'ambiguous'


def test_echter_lokalisierer_letzter_versuch_ohne_ergebnis_ist_unbekannt():
    """Eingefrorener Ablauf (Commit 1), mit Schalter: Im zweiten Auftrag hat
    nur Versuch 1 ein Ergebnis (Score 0,988), die Versuche 2 bis 5 scheitern
    mit zu wenigen Punkten. Frueher galt der Auftrag als 'ambiguous'."""
    import sys
    sys.path.insert(0, str(PAKET / 'test'))
    import referenz_werkzeug as R
    with R.EchterKnoten('global_scan_localizer',
                        ('continuous_pose_check:=true',)) as node:
        schritte = R.lokalisierer_ablauf(node)
    erschoepft = [
        payload for schritt in schritte for payload in schritt['status']
        if payload.get('exhausted') is True]
    assert erschoepft
    for payload in erschoepft:
        data = json.dumps(payload)
        kwargs = dict(
            expected_fingerprint=payload['map_fingerprint'],
            expected_generation=payload['global_initialization_generation'],
            expected_initialization_id=payload['global_initialization_id'])
        assert global_scan_exhausted(data, **kwargs) is True
        assert payload['score'] >= 0.85 and payload['result_attempt'] == 1
        assert global_scan_exhaustion(
            data, minimum_score=0.85, minimum_endpoint_ratio=0.85,
            **kwargs) == 'unknown'
        gleicher_versuch = dict(payload, result_attempt=payload["attempt"])
        assert global_scan_exhaustion(
            json.dumps(gleicher_versuch), minimum_score=0.85,
            minimum_endpoint_ratio=0.85, **kwargs) == 'ambiguous'


def test_grenzen_der_erschoepfung_muessen_gueltig_sein():
    for score, ratio in ((0.0, 0.85), (0.85, 1.2), (float('nan'), 0.85)):
        with pytest.raises(ValueError):
            global_scan_exhaustion(
                search_status(), expected_fingerprint=FINGERPRINT,
                expected_generation=3,
                expected_initialization_id=INITIALIZATION_ID,
                minimum_score=score, minimum_endpoint_ratio=ratio)


def _referenz_parameter(knoten):
    daten = json.loads(
        (PAKET / 'test' / 'referenz' / 'knoten_schnittstellen.json')
        .read_text(encoding='utf-8'))
    return {name: eintrag['wert']
            for name, eintrag in daten[f'{knoten}/vorgabe']['parameter'].items()}


def test_vorgaben_folgen_aus_den_grenzen_des_starts():
    waechter = _referenz_parameter('localization_guard')
    lokalisierer = _referenz_parameter('global_scan_localizer')
    nav2 = yaml.safe_load(
        (PAKET / 'config' / 'nav2_params_real.yaml').read_text(encoding='utf-8'))
    hoechsttempo = nav2['velocity_smoother']['ros__parameters']['max_velocity'][0]
    assert POSE_CHECK_BRIDGE_DISTANCE_M == waechter['global_scan_maximum_seed_error_m']
    assert POSE_CHECK_TIMEOUT_S == waechter['global_scan_match_timeout_s']
    # Ohne Bestaetigung nie weiter als die Toleranz des Starts.
    assert POSE_CHECK_TIMEOUT_S * hoechsttempo <= (
        waechter['global_scan_maximum_seed_error_m'])
    assert POSE_CHECK_REFUTED_COUNT == lokalisierer['required_consistent_matches']
    assert POSE_CHECK_CONFIRM_COUNT == lokalisierer['required_consistent_matches']
    assert CONTINUITY_EPOCH_PERIOD_S == pytest.approx(
        1.0 / waechter['publish_rate_hz'])
    assert CONTINUITY_EPOCH_MAX_AGE_S == pytest.approx(5 * CONTINUITY_EPOCH_PERIOD_S)


def test_vertrag_bleibt_ros_frei_und_sendet_nichts():
    quelle = (PAKET / 'robot_navigation' / 'localization_contract.py').read_text(
        encoding='utf-8')
    assert 'rclpy' not in quelle and 'create_publisher' not in quelle


# ---------------------------------------------------------------------------
# Belege statt Bestenabstand (several_views, KONZEPT 10.42)
# ---------------------------------------------------------------------------
VIEWS_PROOF = {
    'views': 2, 'turn_deg': 90.0, 'contradiction_max': 0.01,
    'occluded_max': 0.05, 'rival_margin': 0.04}
RATIO_PROOF = {**VIEWS_PROOF, 'contradiction_max': 0.04, 'rival_margin': 0.0}
LAST_PLACE_PROOF = {
    'last_place_distance_m': 0.2, 'last_place_yaw_deg': 5.0,
    'last_place_path_m': 1.2}


def decode_scan_with_proof(**overrides):
    return decode_global_scan_match(
        global_scan_status(**overrides), expected_fingerprint=FINGERPRINT,
        expected_generation=3, expected_initialization_id=INITIALIZATION_ID,
        minimum_score=0.85, minimum_endpoint_ratio=0.85,
        minimum_score_ratio=1.15, proof_holds=proof_holds)


@pytest.mark.parametrize('rule, proof, ratio', [
    ('views', VIEWS_PROOF, 1.02), ('last_place', LAST_PLACE_PROOF, 1.0),
    ('ratio', RATIO_PROOF, 1.15)])
def test_a_rule_counts_only_with_the_switch(rule, proof, ratio):
    changed = dict(rule=rule, proof=proof, score_ratio=ratio)
    match, error = decode_scan_with_proof(**changed)
    assert error is None and match.generation == 3
    # Ohne Schalter zaehlt allein der Bestenabstand, wie bisher.
    match, error = decode_scan(global_scan_status(**changed))
    assert (match is None) == (ratio < 1.15)
    # Die uebrigen Grenzen und die Bindung gelten unveraendert.
    for limit, reason in (
            ({'score': 0.84}, 'Gesamtscore'),
            ({'endpoint_within_0_15_m_ratio': 0.84}, 'Wandtrefferquote'),
            ({'map_fingerprint': 'b' * 64}, 'aktuellen Karte'),
            ({'global_initialization_id': '2' * 32}, 'Global-Reset')):
        match, error = decode_scan_with_proof(**{**changed, **limit})
        assert match is None and reason in error


@pytest.mark.parametrize('rule, proof, change', [
    ('views', VIEWS_PROOF, {'views': 1}),
    ('views', VIEWS_PROOF, {'turn_deg': 59.0}),
    ('views', VIEWS_PROOF, {'contradiction_max': 0.031}),
    ('views', VIEWS_PROOF, {'contradiction_max': -0.01}),
    ('views', VIEWS_PROOF, {'occluded_max': 0.16}),
    ('views', VIEWS_PROOF, {'rival_margin': 0.029}),
    ('ratio', RATIO_PROOF, {'contradiction_max': 0.051}),
    ('ratio', RATIO_PROOF, {'views': 1}),
    ('last_place', LAST_PLACE_PROOF, {'last_place_distance_m': 0.51}),
    ('last_place', LAST_PLACE_PROOF, {'last_place_yaw_deg': 15.1}),
    ('last_place', LAST_PLACE_PROOF, {'last_place_path_m': 5.1}),
    ('last_place', LAST_PLACE_PROOF, {'last_place_path_m': -0.1})])
def test_a_missed_or_missing_number_of_the_proof_refuses(rule, proof, change):
    (name, value), = change.items()
    good = dict(rule=rule, proof=proof, score_ratio=1.2)
    assert decode_scan_with_proof(**good)[1] is None
    without = {key: number for key, number in proof.items() if key != name}
    for broken in (
            {**proof, name: value}, without, {**proof, name: None},
            {**proof, name: True}, {**proof, name: '1'},
            {**proof, name: float('nan')}):
        match, error = decode_scan_with_proof(**{**good, 'proof': broken})
        assert match is None and error, broken


@pytest.mark.parametrize('changed', [
    {'rule': 'neu', 'proof': VIEWS_PROOF}, {'rule': None}, {'rule': ['views']},
    {'rule': 'views'}, {'rule': 'views', 'proof': [1]},
    {'rule': 'views', 'proof': LAST_PLACE_PROOF},
    {'rule': 'last_place', 'proof': VIEWS_PROOF}])
def test_unknown_rule_or_wrong_proof_refuses_even_with_a_good_ratio(changed):
    match, error = decode_scan_with_proof(score_ratio=1.5, **changed)
    assert match is None and error


def test_without_a_rule_the_ratio_counts_with_and_without_the_switch():
    assert decode_scan_with_proof()[1] is None
    match, error = decode_scan_with_proof(score_ratio=1.14)
    assert match is None and 'nicht eindeutig' in error


def test_ratio_rule_needs_the_ratio():
    match, error = decode_scan_with_proof(
        rule='ratio', proof=RATIO_PROOF, score_ratio=1.14)
    assert match is None and 'Bestenabstand' in error


def test_the_guard_loads_no_numpy_for_the_proof():
    source = (
        Path(contract.__file__).with_name('search_proof.py')).read_text(
            encoding='utf-8')
    assert re.findall(r'^(?:from|import) (\w+)', source, re.M) == [
        'math', 'typing']

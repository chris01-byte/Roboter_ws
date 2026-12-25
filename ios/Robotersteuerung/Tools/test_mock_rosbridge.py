#!/usr/bin/env python3
"""Offline contract checks for the semantic rosbridge simulator mock."""

import re
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mock_raumfahrt  # noqa: E402
import mock_rosbridge as mock  # noqa: E402


class SemanticMockTests(unittest.TestCase):
    def setUp(self):
        self.state = mock.RobotState()

    def test_explorer_mock_exposes_real_backend_and_complete_status_contract(self):
        mission = self.state.snapshot()
        explore = self.state.explore_snapshot()

        self.assertEqual(mission['explore_execution'], 'bt_explicit_opt_in')
        self.assertTrue(explore['backend_ready'])
        self.assertEqual(
            explore['strategy'], 'frontier_then_adaptive_coverage')
        self.assertEqual(explore['target_coverage_percent'], 85.0)
        self.assertFalse(explore['map_ready_to_save'])
        self.assertIn('time', explore)

        self.state.start_mission({'type': 'explore'})
        running = self.state.explore_snapshot()
        self.assertEqual(running['state'], 'running')
        self.assertEqual(running['phase'], 'initial_scan')

    def test_mock_map_fingerprint_is_stable_and_content_sensitive(self):
        initial = self.state.map_summary()['fingerprint']
        self.assertEqual(
            initial,
            '80c5498f9a8241fee01141dc04189ad814451d284a2f9c8aeaf597e94af9fa55',
        )
        self.state.advance_map()
        self.assertNotEqual(self.state.map_summary()['fingerprint'], initial)

    def test_save_creates_exact_persisted_semantic_reference(self):
        initial = self.state.semantic_status()
        self.assertFalse(initial['ok'])
        self.assertIsNone(initial['semantic_map']['map_ref'])
        response = self.state.save_map_for_rooms({
            'command': 'save',
            'name': 'wohnung',
            'request_id': 'ios-map-1',
        })
        self.assertTrue(response['ok'])
        self.assertEqual(response['event'], 'save_result')
        saved = self.state.last_saved_map
        semantic_reference = self.state.semantic_map['map_ref']
        self.assertEqual(saved['fingerprint'], semantic_reference['fingerprint'])
        self.assertEqual(saved['name'], semantic_reference['name'])
        self.assertEqual(saved['version'], semantic_reference['version'])
        self.assertRegex(
            saved['version'],
            re.compile(
                r'^[0-9]{8}T[0-9]{12}Z-[0-9a-f]{12}(?:-[0-9]{2})?$'
            ),
        )
        self.assertTrue(saved['version'].endswith(saved['fingerprint'][:12]))
        self.assertTrue(self.state.semantic_map['editable'])

    def test_save_request_is_idempotent_but_reuse_conflicts(self):
        command = {
            'command': 'save',
            'name': 'wohnung',
            'request_id': 'ios-map-1',
        }
        first = self.state.save_map_for_rooms(command)
        cached_signature, cached_outcome = self.state.map_request_cache['ios-map-1']
        self.assertRegex(cached_signature, r'^[0-9a-f]{64}$')
        self.assertEqual(set(cached_outcome), {'event', 'ok', 'message'})
        saved_fingerprint = first['storage']['last_saved']['fingerprint']
        self.state.advance_map()
        second = self.state.save_map_for_rooms(dict(command))
        current_fingerprint = self.state.map_summary()['fingerprint']
        self.assertNotEqual(current_fingerprint, saved_fingerprint)
        self.assertEqual(second['event'], first['event'])
        self.assertEqual(second['ok'], first['ok'])
        self.assertEqual(second['message'], first['message'])
        self.assertEqual(second['map']['summary']['fingerprint'], current_fingerprint)
        self.assertEqual(
            second['storage']['last_saved']['fingerprint'],
            saved_fingerprint,
        )
        self.assertNotEqual(second, first)
        conflict = self.state.save_map_for_rooms({
            'command': 'save',
            'name': 'falsch',
            'request_id': 'ios-map-1',
        })
        self.assertFalse(conflict['ok'])

    def test_boundary_only_room_is_saved_but_not_exposed_as_mission_room(self):
        self.state.save_map_for_rooms({
            'command': 'save',
            'name': 'wohnung',
            'request_id': 'ios-map-boundary-only',
        })
        fingerprint = self.state.semantic_map['map_ref']['fingerprint']
        room = {
            'id': 'room-boundary-only',
            'name': 'Abstellraum',
            'polygon': [
                {'x': -2.0, 'y': -1.0},
                {'x': 0.0, 'y': -1.0},
                {'x': 0.0, 'y': 1.0},
            ],
        }
        created = self.state.apply_semantic_command({
            'command': 'upsert_room',
            'request_id': 'ios-room-boundary-only',
            'map_fingerprint': fingerprint,
            'base_revision': 0,
            'room': room,
        })
        self.assertTrue(created['ok'])
        self.assertEqual(created['semantic_map']['rooms'], [room])
        self.assertEqual(self.state.status['rooms'], list(self.state.DEFAULT_ROOMS))

        rejected = self.state.apply_semantic_command({
            'command': 'upsert_room',
            'request_id': 'ios-room-null-goal',
            'map_fingerprint': fingerprint,
            'base_revision': 1,
            'room': dict(room, navigation_goal=None),
        })
        self.assertFalse(rejected['ok'])
        self.assertEqual(rejected['event'], 'validation_error')

    def test_room_upsert_silent_revision_conflict_and_delete(self):
        self.state.save_map_for_rooms({
            'command': 'save',
            'name': 'wohnung',
            'request_id': 'ios-map-1',
        })
        fingerprint = self.state.semantic_map['map_ref']['fingerprint']
        room = {
            'id': 'room-1',
            'name': 'Wohnzimmer',
            'color': '#4FB3A5',
            'polygon': [
                {'x': -2.0, 'y': -1.0},
                {'x': 0.0, 'y': -1.0},
                {'x': 0.0, 'y': 1.0},
            ],
            'navigation_goal': {'x': -1.0, 'y': -0.5, 'yaw': 0.0},
        }
        upsert_command = {
            'command': 'upsert_room',
            'request_id': 'ios-room-1',
            'map_fingerprint': fingerprint,
            'base_revision': 0,
            'room': room,
        }
        upsert = self.state.apply_semantic_command(upsert_command)
        cached_signature, cached_outcome = self.state.semantic_request_cache['ios-room-1']
        self.assertRegex(cached_signature, r'^[0-9a-f]{64}$')
        self.assertEqual(set(cached_outcome), {'event', 'ok', 'message'})
        self.assertTrue(upsert['ok'])
        self.assertEqual(upsert['event'], 'room_created')
        self.assertEqual(self.state.semantic_map['revision'], 1)
        self.assertEqual(self.state.semantic_map['rooms'], [room])
        self.assertEqual(self.state.status['rooms'], ['Wohnzimmer'])

        # The HTTP endpoint /semantic-bump-silent performs the same state
        # transition without a status push. The client still believes the
        # acknowledged revision is 1 while the mock has advanced to 2.
        self.assertEqual(self.state.bump_semantic_revision(), 2)
        replay = self.state.apply_semantic_command(dict(upsert_command))
        self.assertEqual(replay['event'], upsert['event'])
        self.assertEqual(replay['ok'], upsert['ok'])
        self.assertEqual(replay['message'], upsert['message'])
        self.assertEqual(replay['semantic_map']['revision'], 2)
        self.assertNotEqual(replay, upsert)

        changed_payload = dict(upsert_command)
        changed_payload['room'] = dict(room, name='Anderer Name')
        conflict = self.state.apply_semantic_command(changed_payload)
        self.assertFalse(conflict['ok'])
        self.assertEqual(conflict['event'], 'request_id_conflict')
        self.assertEqual(conflict['semantic_map']['revision'], 2)

        stale = self.state.apply_semantic_command({
            'command': 'delete_room',
            'request_id': 'ios-room-stale',
            'map_fingerprint': fingerprint,
            'base_revision': 1,
            'room_id': 'room-1',
        })
        self.assertFalse(stale['ok'])
        self.assertEqual(stale['event'], 'revision_conflict')

        deleted = self.state.apply_semantic_command({
            'command': 'delete_room',
            'request_id': 'ios-room-2',
            'map_fingerprint': fingerprint,
            'base_revision': 2,
            'room_id': 'room-1',
        })
        self.assertTrue(deleted['ok'])
        self.assertEqual(deleted['event'], 'room_deleted')
        self.assertEqual(self.state.semantic_map['revision'], 3)
        self.assertEqual(self.state.semantic_map['rooms'], [])
        self.assertEqual(
            self.state.status['rooms'], list(self.state.DEFAULT_ROOMS))

        invalid = self.state.apply_semantic_command({
            'command': 'delete_room',
            'request_id': '../unsafe',
            'map_fingerprint': fingerprint,
            'base_revision': 3,
            'room_id': 'room-1',
        })
        self.assertFalse(invalid['ok'])
        self.assertEqual(invalid['event'], 'validation_error')

    def test_polygon_complexity_matches_backend_contract(self):
        self.state.save_map_for_rooms({
            'command': 'save',
            'name': 'wohnung',
            'request_id': 'ios-map-complexity',
        })
        fingerprint = self.state.semantic_map['map_ref']['fingerprint']

        def room(room_id, points):
            return {
                'id': room_id,
                'name': room_id,
                'color': '#4FB3A5',
                'polygon': [
                    {
                        'x': -0.5 + 0.4 * math.cos(2 * math.pi * index / points),
                        'y': -0.2 + 0.4 * math.sin(2 * math.pi * index / points),
                    }
                    for index in range(points)
                ],
                'navigation_goal': {'x': -0.5, 'y': -0.2, 'yaw': 0.0},
            }

        too_complex = self.state.apply_semantic_command({
            'command': 'upsert_room',
            'request_id': 'ios-room-65-points',
            'map_fingerprint': fingerprint,
            'base_revision': 0,
            'room': room('room-65-points', 65),
        })
        self.assertFalse(too_complex['ok'])

        self.state.semantic_map['rooms'] = [
            room(f'room-existing-{index}', 17) for index in range(240)
        ]
        total_too_complex = self.state.apply_semantic_command({
            'command': 'upsert_room',
            'request_id': 'ios-room-total-complexity',
            'map_fingerprint': fingerprint,
            'base_revision': 0,
            'room': room('room-new', 17),
        })
        self.assertFalse(total_too_complex['ok'])
        self.assertIn('4096', total_too_complex['message'])


class RoomDriveMockTests(unittest.TestCase):
    """``--raumfahrt``: für die App wie der mission_manager in der Raumfahrt."""

    def setUp(self):
        self.now = 100.0
        self.state = mock.RobotState()
        self.state.record = lambda *_: None
        self.state.enable_room_drive()
        self.drive = self.state.room_drive
        self.drive.uhr = lambda: self.now

    def go(self, room_id, name=None):
        name = mock_raumfahrt.RAEUME[room_id][0] if name is None else name
        self.state.start_mission({'type': 'go_to_room', 'room': name, 'room_id': room_id})
        return self.state.snapshot()

    def position(self):
        position = self.drive.pose()['pose']['position']
        return position['x'], position['y']

    def goal(self, room_id):
        goal = mock_raumfahrt.raum_daten(room_id)['navigation_goal']
        return goal['x'], goal['y']

    def test_off_by_default(self):
        state = mock.RobotState()
        self.assertIsNone(state.room_drive)
        self.assertEqual(state.map_snapshot()['info']['width'], mock.MAP_WIDTH)
        state.record = lambda *_: None
        state.start_mission({'type': 'go_to_room', 'room': 'Wohnzimmer'})
        self.assertEqual(state.snapshot()['message'], 'Mission gestartet: go_to_room')

    def test_rooms_are_stored_and_every_goal_has_half_a_metre_of_space(self):
        semantic = self.state.semantic_status()
        self.assertTrue(semantic['ok'] and semantic['semantic_map']['editable'])
        rooms = {room['id']: room for room in semantic['semantic_map']['rooms']}
        self.assertEqual(set(rooms), set(mock_raumfahrt.RAEUME))
        self.assertNotIn('navigation_goal', rooms['flur'])
        self.assertEqual(
            self.state.snapshot()['rooms'],
            [r[0] for r in mock_raumfahrt.RAEUME.values() if r[3]])
        info = self.state.map_snapshot()['info']
        cells = self.state.map_snapshot()['data']
        self.assertEqual(len(cells), info['width'] * info['height'])
        for room_id, room in rooms.items():
            if 'navigation_goal' not in room:
                continue
            x = (room['navigation_goal']['x'] - info['origin']['position']['x']) / info['resolution']
            y = (room['navigation_goal']['y'] - info['origin']['position']['y']) / info['resolution']
            nearest = min(
                math.hypot(max(cx - x, 0, x - cx - 1), max(cy - y, 0, y - cy - 1))
                for index, value in enumerate(cells) if value != 0
                for cx, cy in ((index % info['width'], index // info['width']),))
            self.assertGreaterEqual(nearest * info['resolution'], 0.5, room_id)

    def test_drive_runs_to_the_goal_with_the_messages_of_the_robot(self):
        status = self.go('bad')
        self.assertEqual(status['state'], 'running')
        self.assertEqual(status['active_command'],
                         {'type': 'go_to_room', 'room': 'Bad', 'room_id': 'bad'})
        self.now += 1.0
        status = self.state.snapshot()
        self.assertEqual(status['phase'], 'fahre_zum_raum')
        self.assertRegex(status['message'], r'^Noch [0-9.]+ m bis zum Raumziel\.$')
        self.assertGreater(status['progress'], 0)
        # Eine zweite Fahrt wird abgelehnt, die erste läuft weiter.
        status = self.go('kueche')
        self.assertEqual(status['last_rejection'], 'Es laeuft bereits eine Mission')
        self.assertEqual(status['active_command']['room_id'], 'bad')
        self.now += 60
        status = self.state.snapshot()
        self.assertEqual((status['state'], status['message']), ('success', 'Raumziel erreicht.'))
        self.assertAlmostEqual(math.dist(self.position(), self.goal('bad')), 0)
        # Weiter von dort in den nächsten Raum.
        self.assertEqual(self.go('kueche')['state'], 'running')
        self.now += 60
        self.assertEqual(self.state.snapshot()['state'], 'success')
        self.assertAlmostEqual(math.dist(self.position(), self.goal('kueche')), 0)

    def test_cancel_stops_on_the_way(self):
        self.go('gaestezimmer')
        self.now += 2.0
        self.state.cancel_mission()
        self.assertTrue(self.state.snapshot()['cancel_pending'])
        stopped = self.position()
        self.now += 5.0
        status = self.state.snapshot()
        self.assertEqual((status['state'], status['message']), ('canceled', 'Raumfahrt abgebrochen.'))
        self.assertFalse(status['cancel_pending'])
        self.assertAlmostEqual(math.dist(self.position(), stopped), 0)
        self.state.cancel_mission()
        self.assertEqual(self.state.snapshot()['last_rejection'], 'Keine laufende Mission')

    def test_emergency_stop_ends_the_drive_and_refuses_new_ones(self):
        self.go('wohnzimmer')
        self.now += 1.0
        self.drive.notaus_setzen(True)
        # Er steht sofort; das Ende gilt erst mit der Bestätigung von Nav2.
        stopped = self.position()
        status = self.state.snapshot()
        self.assertEqual((status['state'], status['cancel_pending']), ('running', True))
        self.assertEqual(status['message'],
                         'NOT-AUS: Raumfahrt wird beendet; warte auf Action-Bestaetigung ...')
        self.now += 1.0
        self.assertAlmostEqual(math.dist(self.position(), stopped), 0)
        self.assertEqual(self.state.snapshot()['message'], 'NOT-AUS: Raumfahrt beendet.')
        self.assertEqual(self.state.snapshot()['state'], 'canceled')
        self.assertEqual(self.go('bad')['last_rejection'], mock_raumfahrt.NOTAUS_ABGELEHNT)
        self.drive.notaus_setzen(False)
        self.assertEqual(self.state.snapshot()['state'], 'canceled')
        self.assertEqual(self.go('bad')['state'], 'running')

    def test_blocked_way_and_wrong_rooms(self):
        self.drive.versperrt['kueche'] = 1
        self.go('kueche')
        self.now += 60
        status = self.state.snapshot()
        self.assertEqual((status['state'], status['message']), ('failed', mock_raumfahrt.VERSPERRT))
        self.assertEqual(self.go('kueche')['state'], 'running')
        self.now += 60
        self.assertEqual(self.state.snapshot()['state'], 'success')
        for room_id, name in (('flur', None), ('kueche', 'Bad'), ('bad', 'Küche')):
            self.assertNotEqual(self.go(room_id, name)['last_rejection'], '', room_id)
            self.assertEqual(self.state.snapshot()['state'], 'success')

    def test_reset_returns_to_the_start(self):
        self.go('bad')
        self.now += 60
        self.state.reset()
        self.assertIsNot(self.state.room_drive, self.drive)
        status = self.state.snapshot()
        self.assertEqual((status['state'], status['active_command']), ('idle', {}))
        self.assertEqual(self.state.room_drive.standort, mock_raumfahrt.START)
        self.assertEqual(self.state.semantic_status()['semantic_map']['revision'],
                         len(mock_raumfahrt.RAEUME))


if __name__ == '__main__':
    unittest.main()

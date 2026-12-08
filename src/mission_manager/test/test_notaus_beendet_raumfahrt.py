"""K-6b: Ein NOT-AUS beendet eine Raumfahrt endgueltig (LAB-1 §4).

Die Tests bauen den echten MissionManager ohne ROS-Graph: Parameter,
Publisher, Abos, Timer, Logger, Uhr und die Action-Clients sind Attrappen,
die nur mitschreiben. So laufen dieselben Callbacks wie im Betrieb, aber
ohne DDS-Teilnehmer (keine Stoerung paralleler Tests).
"""

import ast
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock


PACKAGE_DIR = Path(__file__).resolve().parents[1]
LAUNCH_FILE = PACKAGE_DIR / 'launch' / 'mission_manager.launch.py'
GATE_SOURCE = (
    PACKAGE_DIR.parent / 'robot_navigation' / 'robot_navigation'
    / 'cmd_vel_mission_gate.py')
# Rueckfall, falls das Fahrtor nicht im Quellbaum liegt.
FALLBACK_GATE_ROOM_PHASES = frozenset({'nav2_ziel_senden', 'fahre_zum_raum'})

ROS_AVAILABLE = all(
    importlib.util.find_spec(name) is not None
    for name in (
        'rclpy', 'std_msgs', 'action_msgs', 'nav2_msgs', 'robot_interfaces',
        'unique_identifier_msgs', 'builtin_interfaces'))

REAL_ROOM = {
    'enable_real_go_to_room': True,
    'go_to_room_behavior_tree': 'navigate_to_pose_no_recovery.xml',
}
GO_TO_ROOM = {'type': 'go_to_room', 'room': 'Wohnzimmer'}


def gate_room_phases():
    """Fahrphasen, in denen das Fahrtor eine Raumfahrt durchlaesst."""
    try:
        tree = ast.parse(GATE_SOURCE.read_text(encoding='utf-8'))
    except OSError:
        return FALLBACK_GATE_ROOM_PHASES
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name)
                and target.id == 'AUTHORIZED_PHASES'
                for target in node.targets):
            return frozenset(ast.literal_eval(node.value))
    return FALLBACK_GATE_ROOM_PHASES


GATE_ROOM_PHASES = gate_room_phases()


def gate_allows_room_motion(status):
    """Nachbau von room_motion_authorized() aus cmd_vel_mission_gate."""
    command = status.get('active_command')
    return (
        status.get('state') == 'running'
        and status.get('phase') in GATE_ROOM_PHASES
        and isinstance(command, dict)
        and command.get('type') == 'go_to_room')


def semantic_status_json():
    return json.dumps({
        'schema_version': 1,
        'ok': True,
        'semantic_map': {
            'map_ref': {'fingerprint': 'a' * 64, 'frame_id': 'map'},
            'revision': 7,
            'rooms': [{
                'id': 'room-wohnzimmer',
                'name': 'Wohnzimmer',
                'polygon': [
                    {'x': 0.0, 'y': 0.0},
                    {'x': 4.0, 'y': 0.0},
                    {'x': 4.0, 'y': 3.0},
                    {'x': 0.0, 'y': 3.0},
                ],
                'navigation_goal': {'x': 2.0, 'y': 1.5, 'yaw': 1.57},
            }],
            'editable': True,
        },
    })


# ----------------------------------------------------------------------
# Attrappen ohne ROS-Graph
# ----------------------------------------------------------------------
class FakeLogger:
    def __init__(self):
        self.records = []

    def _log(self, level, message):
        self.records.append((level, str(message)))

    def debug(self, message):
        self._log('debug', message)

    def info(self, message):
        self._log('info', message)

    def warn(self, message):
        self._log('warn', message)

    def warning(self, message):
        self._log('warn', message)

    def error(self, message):
        self._log('error', message)


class FakePublisher:
    def __init__(self, topic):
        self.topic = topic
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg)


class FakeFuture:
    """Ersatz fuer rclpy.task.Future: Callbacks laufen bei set_result."""

    def __init__(self):
        self._done = False
        self._result = None
        self._callbacks = []

    def done(self):
        return self._done

    def add_done_callback(self, callback):
        if self._done:
            callback(self)
        else:
            self._callbacks.append(callback)

    def result(self):
        return self._result

    def set_result(self, result):
        self._result = result
        self._done = True
        callbacks, self._callbacks = self._callbacks, []
        for callback in callbacks:
            callback(self)


class FakeGoalHandle:
    def __init__(self, accepted=True, uuid_byte=7):
        from unique_identifier_msgs.msg import UUID
        self.accepted = accepted
        self.goal_id = UUID(uuid=[uuid_byte] * 16)
        self.result_future = FakeFuture()
        self.cancel_futures = []

    def get_result_async(self):
        return self.result_future

    def cancel_goal_async(self):
        future = FakeFuture()
        self.cancel_futures.append(future)
        return future


class FakeActionClient:
    def __init__(self, action_type, action_name):
        self.action_type = action_type
        self.action_name = action_name
        self.ready = True
        self.sent = []

    def server_is_ready(self):
        return self.ready

    def send_goal_async(self, goal, feedback_callback=None):
        request = SimpleNamespace(
            goal=goal, feedback_callback=feedback_callback,
            future=FakeFuture())
        self.sent.append(request)
        return request.future


class FakeParameter:
    def __init__(self, value):
        self.value = value


class FakeClock:
    def now(self):
        from builtin_interfaces.msg import Time
        return SimpleNamespace(to_msg=Time)


_OFFLINE_CLASS = None


def offline_manager_class():
    """MissionManager mit Node-Methoden, die nur mitschreiben."""
    global _OFFLINE_CLASS
    if _OFFLINE_CLASS is not None:
        return _OFFLINE_CLASS
    from mission_manager.mission_manager_node import MissionManager

    class OfflineMissionManager(MissionManager):
        def declare_parameter(
                self, name, value=None, descriptor=None,
                ignore_override=False):
            if name in self._test_overrides:
                value = self._test_overrides[name]
            self._test_parameters[name] = FakeParameter(value)
            return self._test_parameters[name]

        def get_parameter(self, name):
            return self._test_parameters[name]

        def create_publisher(self, msg_type, topic, qos_profile, **kwargs):
            publisher = FakePublisher(topic)
            self._test_publishers[topic] = publisher
            return publisher

        def create_subscription(
                self, msg_type, topic, callback, qos_profile, **kwargs):
            subscription = SimpleNamespace(
                msg_type=msg_type, topic=topic, callback=callback,
                qos=qos_profile)
            self._test_subscriptions.append(subscription)
            return subscription

        def create_timer(self, period, callback, **kwargs):
            return SimpleNamespace(period=period, callback=callback)

        def get_logger(self):
            return self._test_logger

        def get_clock(self):
            return FakeClock()

    _OFFLINE_CLASS = OfflineMissionManager
    return _OFFLINE_CLASS


def make_manager(**overrides):
    """Echten MissionManager-Konstruktor ohne rclpy.init() ausfuehren."""
    from rclpy.node import Node
    from mission_manager import mission_manager_node as module

    cls = offline_manager_class()
    manager = cls.__new__(cls)
    manager._test_overrides = dict(overrides)
    manager._test_parameters = {}
    manager._test_publishers = {}
    manager._test_subscriptions = []
    manager._test_logger = FakeLogger()
    with mock.patch.object(Node, '__init__', lambda self, *a, **k: None), \
            mock.patch.object(
                module, 'ActionClient',
                lambda node, action_type, name: FakeActionClient(
                    action_type, name)):
        module.MissionManager.__init__(manager)
    return manager


def statuses(manager):
    publisher = manager._test_publishers['/mission_manager/status_json']
    return [json.loads(message.data) for message in publisher.messages]


def subscriptions_on(manager, topic):
    return [sub for sub in manager._test_subscriptions if sub.topic == topic]


@unittest.skipUnless(ROS_AVAILABLE, 'ROS-Pakete werden gebraucht')
class NotausBeendetRaumfahrtTests(unittest.TestCase):
    # ------------------------------------------------------------------
    # Helfer
    # ------------------------------------------------------------------
    def setUp(self):
        from std_msgs.msg import Bool, String
        from action_msgs.msg import GoalInfo, GoalStatus
        from action_msgs.srv import CancelGoal
        from nav2_msgs.action import NavigateToPose
        from mission_manager import mission_manager_node as module
        self.Bool = Bool
        self.String = String
        self.GoalInfo = GoalInfo
        self.GoalStatus = GoalStatus
        self.CancelGoal = CancelGoal
        self.NavigateToPose = NavigateToPose
        self.module = module

    def ready_manager(self, estop=False, **overrides):
        params = dict(REAL_ROOM, cancel_go_to_room_on_estop=True)
        params.update(overrides)
        manager = make_manager(**params)
        manager._on_semantic_map_status(
            self.String(data=semantic_status_json()))
        manager._on_localization_ready(self.Bool(data=True))
        if estop is not None:
            manager._on_estop(self.Bool(data=estop))
        return manager

    def command(self, manager, payload):
        manager._on_localization_ready(self.Bool(data=True))
        manager._on_command(self.String(data=json.dumps(payload)))

    def estop(self, manager, active):
        manager._on_estop(self.Bool(data=active))

    def accept(self, manager, accepted=True, request=None):
        request = request or manager.navigation_client.sent[-1]
        handle = FakeGoalHandle(accepted=accepted)
        request.future.set_result(handle)
        return handle

    def feedback(self, manager, remaining, request=None):
        request = request or manager.navigation_client.sent[-1]
        feedback = self.NavigateToPose.Feedback()
        feedback.distance_remaining = remaining
        request.feedback_callback(SimpleNamespace(feedback=feedback))

    def answer_cancel(self, handle, accepted=True):
        response = self.CancelGoal.Response()
        if accepted:
            response.return_code = self.CancelGoal.Response.ERROR_NONE
            response.goals_canceling = [self.GoalInfo(goal_id=handle.goal_id)]
        else:
            response.return_code = self.CancelGoal.Response.ERROR_REJECTED
        handle.cancel_futures[-1].set_result(response)

    def finish_goal(self, handle, status):
        handle.result_future.set_result(SimpleNamespace(
            status=status, result=self.NavigateToPose.Result()))

    def running_drive(self, manager):
        self.command(manager, GO_TO_ROOM)
        handle = self.accept(manager)
        self.feedback(manager, 2.0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        self.assertTrue(gate_allows_room_motion(statuses(manager)[-1]))
        return handle

    def assert_gate_blocked_since(self, manager, index):
        published = statuses(manager)[index:]
        self.assertTrue(published)
        for status in published:
            self.assertFalse(
                gate_allows_room_motion(status),
                f"Fahrtor wuerde freigeben: phase={status.get('phase')}")

    # ------------------------------------------------------------------
    # (a) Vorgabe AUS: kein Abo, Verhalten wie bisher
    # ------------------------------------------------------------------
    def test_gate_phases_were_read(self):
        self.assertIn('fahre_zum_raum', GATE_ROOM_PHASES)
        self.assertNotIn('abbruch_angefordert', GATE_ROOM_PHASES)

    def test_default_off_creates_no_estop_subscription(self):
        manager = make_manager()
        self.assertIs(manager.cancel_go_to_room_on_estop, False)
        self.assertIsNone(manager.estop_sub)
        self.assertEqual(subscriptions_on(manager, '/safety/estop'), [])
        self.assertEqual(
            subscriptions_on(manager, self.module.ESTOP_TOPIC), [])

    def test_default_off_room_drive_ignores_estop_as_before(self):
        manager = make_manager(**REAL_ROOM)
        manager._on_semantic_map_status(
            self.String(data=semantic_status_json()))
        # Ohne Opt-in braucht go_to_room kein NOT-AUS-Signal.
        handle = self.running_drive(manager)
        self.assertEqual(manager.last_rejection, '')
        # Selbst ein direkter Aufruf aendert nichts (es gibt kein Abo).
        self.estop(manager, True)
        self.feedback(manager, 1.0)
        self.assertEqual(manager.phase, 'fahre_zum_raum')
        self.assertEqual(handle.cancel_futures, [])
        self.assertIsNone(manager._estop_active)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.message, 'Raumfahrt abgebrochen.')

    def test_parameter_must_be_a_real_bool(self):
        for bad in ('false', 'true', 1, 0, None):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    make_manager(cancel_go_to_room_on_estop=bad)

    def test_opt_in_subscribes_estop_with_safety_monitor_qos(self):
        from rclpy.qos import QoSDurabilityPolicy, QoSReliabilityPolicy
        manager = make_manager(cancel_go_to_room_on_estop=True)
        self.assertIs(manager.cancel_go_to_room_on_estop, True)
        subscriptions = subscriptions_on(manager, '/safety/estop')
        self.assertEqual(len(subscriptions), 1)
        subscription = subscriptions[0]
        self.assertIs(subscription.msg_type, self.Bool)
        self.assertEqual(
            subscription.qos.reliability, QoSReliabilityPolicy.RELIABLE)
        self.assertEqual(
            subscription.qos.durability,
            QoSDurabilityPolicy.TRANSIENT_LOCAL)
        self.assertEqual(subscription.qos.depth, 1)
        self.assertEqual(
            subscription.callback.__func__,
            self.module.MissionManager._on_estop)

    # ------------------------------------------------------------------
    # (b) NOT-AUS waehrend der Fahrt: Abbruch wie aus der App
    # ------------------------------------------------------------------
    def test_estop_during_running_drive_cancels_via_cancel_path(self):
        manager = self.ready_manager()
        handle = self.running_drive(manager)
        before = len(statuses(manager))

        original = self.module.MissionManager._cancel_current
        with mock.patch.object(
                self.module.MissionManager, '_cancel_current',
                autospec=True, side_effect=original) as cancel_path:
            self.estop(manager, True)
        cancel_path.assert_called_once_with(
            manager, self.module.ESTOP_STOP_REASON)

        self.assertEqual(len(handle.cancel_futures), 1)
        self.assertTrue(manager._cancel_requested)
        self.assertEqual(manager.state, 'running')
        self.assertEqual(manager.phase, 'abbruch_angefordert')
        self.assertTrue(manager.message.startswith('NOT-AUS: Raumfahrt beendet'))
        self.assertIn(
            'cancel_requested',
            [event['event'] for event in manager.history])

        # safety_monitor wiederholt estop=true alle 0,2 s: kein zweiter
        # Abbruch, keine Ablehnungsmeldung.
        self.estop(manager, True)
        self.estop(manager, True)
        self.assertEqual(len(handle.cancel_futures), 1)
        self.assertEqual(manager.last_rejection, '')

        self.answer_cancel(handle, accepted=True)
        self.assertIn('NOT-AUS', manager.message)
        self.feedback(manager, 1.5)
        self.assertEqual(manager.phase, 'abbruch_angefordert')

        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.phase, 'abgebrochen')
        self.assertEqual(manager.message, 'NOT-AUS: Raumfahrt beendet.')
        self.assertFalse(manager._real_goal_pending)
        self.assertIsNone(manager._goal_handle)
        self.assert_gate_blocked_since(manager, before)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_estop_ends_simulated_go_to_room(self):
        manager = self.ready_manager(enable_real_go_to_room=False)
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.state, 'running')
        self.assertEqual(manager.mode, 'sim')
        self.estop(manager, True)
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.message, self.module.ESTOP_STOP_REASON)
        self.estop(manager, False)
        manager._timer_tick()
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.navigation_client.sent, [])

    def test_estop_after_app_cancel_requests_no_second_cancel(self):
        manager = self.ready_manager()
        handle = self.running_drive(manager)
        self.command(manager, {'type': 'cancel'})
        self.assertEqual(len(handle.cancel_futures), 1)
        self.estop(manager, True)
        self.assertEqual(len(handle.cancel_futures), 1)
        self.assertEqual(manager.phase, 'abbruch_angefordert')
        self.assertTrue(manager.message.startswith('NOT-AUS: Raumfahrt beendet'))
        self.answer_cancel(handle, accepted=True)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.message, 'NOT-AUS: Raumfahrt beendet.')

    # ------------------------------------------------------------------
    # (c) NOT-AUS, waehrend das Ziel noch gesendet wird
    # ------------------------------------------------------------------
    def test_estop_while_goal_is_sent_cancels_late_acceptance(self):
        manager = self.ready_manager()
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.phase, 'nav2_ziel_senden')
        self.assertTrue(manager._real_goal_pending)
        before = len(statuses(manager))

        self.estop(manager, True)
        self.assertEqual(manager.phase, 'abbruch_angefordert')
        self.assertTrue(manager._cancel_requested)
        # NOT-AUS wird geloest, bevor Nav2 antwortet: aendert nichts.
        self.estop(manager, False)

        handle = self.accept(manager)
        self.assertEqual(len(handle.cancel_futures), 1)
        self.assertEqual(manager.phase, 'abbruch_angefordert')
        self.feedback(manager, 2.5)
        self.assertEqual(manager.phase, 'abbruch_angefordert')
        self.assert_gate_blocked_since(manager, before)

        self.answer_cancel(handle, accepted=True)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.message, 'NOT-AUS: Raumfahrt beendet.')
        self.assertIsNone(manager._goal_handle)
        self.assert_gate_blocked_since(manager, before)
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_estop_while_goal_is_sent_and_nav2_rejects_goal(self):
        manager = self.ready_manager()
        self.command(manager, GO_TO_ROOM)
        self.estop(manager, True)
        handle = self.accept(manager, accepted=False)
        self.assertEqual(handle.cancel_futures, [])
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.phase, 'abgebrochen')
        self.assertEqual(
            manager.message,
            'NOT-AUS: Raumfahrt beendet (vor der Zielannahme).')
        self.assertFalse(manager._real_goal_pending)

    # ------------------------------------------------------------------
    # (d) estop=false danach: nichts laeuft wieder an
    # ------------------------------------------------------------------
    def test_estop_release_after_end_resumes_nothing(self):
        manager = self.ready_manager()
        handle = self.running_drive(manager)
        self.estop(manager, True)
        self.answer_cancel(handle, accepted=True)
        self.finish_goal(handle, self.GoalStatus.STATUS_CANCELED)
        before = len(statuses(manager))

        self.estop(manager, False)
        manager._timer_tick()
        manager._timer_tick()
        self.assertEqual(manager.state, 'canceled')
        self.assertEqual(manager.message, 'NOT-AUS: Raumfahrt beendet.')
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.assertEqual(len(handle.cancel_futures), 1)
        self.assert_gate_blocked_since(manager, before)

    def test_estop_release_with_rejected_cancel_never_reopens_drive(self):
        manager = self.ready_manager()
        handle = self.running_drive(manager)
        before = len(statuses(manager))
        self.estop(manager, True)
        # Nav2 nimmt den Abbruch nicht an, das Ziel laeuft dort weiter.
        self.answer_cancel(handle, accepted=False)
        self.assertFalse(manager._cancel_requested)
        self.assertEqual(manager.phase, 'abschluss_ausstehend')
        self.assertIn('NOT-AUS', manager.message)

        self.estop(manager, False)
        self.feedback(manager, 1.0)
        manager._timer_tick()
        self.assertNotEqual(manager.phase, 'fahre_zum_raum')
        self.assert_gate_blocked_since(manager, before)
        # Ein erneutes estop=true fordert fuer diese Fahrt nichts mehr an.
        self.estop(manager, True)
        self.assertEqual(len(handle.cancel_futures), 1)

        self.finish_goal(handle, self.GoalStatus.STATUS_ABORTED)
        self.assertEqual(manager.state, 'failed')
        self.assertTrue(manager.message.startswith(
            'NOT-AUS: Raumfahrt beendet; Nav2-Raumfahrt fehlgeschlagen'))
        self.assertEqual(len(manager.navigation_client.sent), 1)
        self.assert_gate_blocked_since(manager, before)

    # ------------------------------------------------------------------
    # (e) Neue Raumfahrt bei NOT-AUS aktiv oder unbekannt abgelehnt
    # ------------------------------------------------------------------
    def test_go_to_room_rejected_while_estop_unknown(self):
        manager = self.ready_manager(estop=None)
        self.assertIsNone(manager._estop_active)
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.state, 'idle')
        self.assertEqual(
            manager.last_rejection,
            'NOT-AUS aktiv oder unbekannt - keine Raumfahrt')
        self.assertEqual(manager.navigation_client.sent, [])
        self.assertIsNone(manager.resolved_room_goal)

    def test_go_to_room_rejected_while_estop_active(self):
        manager = self.ready_manager(estop=True)
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.state, 'idle')
        self.assertEqual(
            manager.last_rejection, self.module.ESTOP_REJECT_REASON)
        self.assertEqual(manager.navigation_client.sent, [])

    def test_simulated_go_to_room_is_also_rejected(self):
        manager = self.ready_manager(
            estop=None, enable_real_go_to_room=False)
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.state, 'idle')
        self.assertEqual(
            manager.last_rejection, self.module.ESTOP_REJECT_REASON)

    # ------------------------------------------------------------------
    # (f) Nach frischem estop=false wieder angenommen
    # ------------------------------------------------------------------
    def test_go_to_room_accepted_after_fresh_estop_false(self):
        manager = self.ready_manager(estop=True)
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.navigation_client.sent, [])
        self.estop(manager, False)
        self.command(manager, GO_TO_ROOM)
        self.assertEqual(manager.state, 'running')
        self.assertEqual(manager.phase, 'nav2_ziel_senden')
        self.assertEqual(manager.last_rejection, '')
        self.assertEqual(len(manager.navigation_client.sent), 1)

    def test_new_order_after_estop_end_drives_normally(self):
        manager = self.ready_manager()
        first = self.running_drive(manager)
        self.estop(manager, True)
        self.answer_cancel(first, accepted=True)
        self.finish_goal(first, self.GoalStatus.STATUS_CANCELED)
        self.estop(manager, False)

        # Neuer Auftrag: die Sperre der alten Fahrt gilt nicht mehr.
        second = self.running_drive(manager)
        self.assertEqual(len(manager.navigation_client.sent), 2)
        self.assertEqual(second.cancel_futures, [])
        self.finish_goal(second, self.GoalStatus.STATUS_SUCCEEDED)
        self.assertEqual(manager.state, 'success')
        self.assertEqual(manager.message, 'Raumziel erreicht.')

    # ------------------------------------------------------------------
    # (g) Andere Auftragstypen bleiben unberuehrt
    # ------------------------------------------------------------------
    def test_simulated_missions_unaffected_by_estop(self):
        for payload in (
                {'type': 'pick_object', 'object': 'Tasse'},
                {'type': 'explore'}):
            for estop in (None, True):
                with self.subTest(payload=payload, estop=estop):
                    manager = self.ready_manager(estop=estop)
                    self.command(manager, payload)
                    self.assertEqual(manager.state, 'running')
                    self.assertEqual(manager.mode, 'sim')
                    self.assertEqual(manager.last_rejection, '')
                    phase = manager.phase
                    self.estop(manager, True)
                    self.assertEqual(manager.state, 'running')
                    self.assertEqual(manager.phase, phase)
                    self.assertFalse(manager._cancel_requested)

    def test_real_behavior_tree_mission_unaffected_by_estop(self):
        manager = self.ready_manager(estop=True)
        self.command(manager, {
            'type': 'pick_and_place', 'object': 'Tasse',
            'room': 'Wohnzimmer', 'target': 'Tisch'})
        self.assertEqual(manager.mode, 'real')
        self.assertEqual(len(manager.mission_client.sent), 1)
        handle = FakeGoalHandle()
        manager.mission_client.sent[-1].future.set_result(handle)
        self.estop(manager, True)
        self.estop(manager, False)
        self.assertEqual(manager.state, 'running')
        self.assertFalse(manager._cancel_requested)
        self.assertEqual(handle.cancel_futures, [])
        self.assertEqual(manager.navigation_client.sent, [])


class LaunchArgumentTests(unittest.TestCase):
    def launch_tree(self):
        return ast.parse(LAUNCH_FILE.read_text(encoding='utf-8'))

    def test_launch_declares_argument_default_false(self):
        defaults = []
        for node in ast.walk(self.launch_tree()):
            if (
                    isinstance(node, ast.Call)
                    and getattr(node.func, 'id', None)
                    == 'DeclareLaunchArgument'
                    and ast.literal_eval(node.args[0])
                    == 'cancel_go_to_room_on_estop'):
                keywords = {kw.arg: kw.value for kw in node.keywords}
                defaults.append(ast.literal_eval(keywords['default_value']))
        self.assertEqual(defaults, ['false'])

    def test_launch_passes_argument_as_real_bool(self):
        for node in ast.walk(self.launch_tree()):
            if not isinstance(node, ast.Dict):
                continue
            for key, value in zip(node.keys, node.values):
                if (
                        isinstance(key, ast.Constant)
                        and key.value == 'cancel_go_to_room_on_estop'):
                    self.assertEqual(value.func.id, 'ParameterValue')
                    configuration = value.args[0]
                    self.assertEqual(
                        configuration.func.id, 'LaunchConfiguration')
                    self.assertEqual(
                        ast.literal_eval(configuration.args[0]),
                        'cancel_go_to_room_on_estop')
                    keywords = {kw.arg: kw.value for kw in value.keywords}
                    self.assertEqual(keywords['value_type'].id, 'bool')
                    return
        self.fail('cancel_go_to_room_on_estop fehlt in den Node-Parametern')

    def test_launch_evaluates_to_bool(self):
        if importlib.util.find_spec('launch_ros') is None:
            self.skipTest('launch_ros fehlt')
        from ament_index_python.packages import (
            PackageNotFoundError, get_package_share_directory)
        try:
            get_package_share_directory('mission_manager')
        except PackageNotFoundError:
            self.skipTest('mission_manager ist nicht installiert')
        from launch import LaunchContext
        from launch.actions import DeclareLaunchArgument
        from launch_ros.actions import Node
        from launch_ros.utilities import evaluate_parameters

        spec = importlib.util.spec_from_file_location(
            'mission_manager_launch_under_test', LAUNCH_FILE)
        launch_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launch_module)

        for given, expected in ((None, False), ('true', True),
                                ('false', False)):
            with self.subTest(given=given):
                description = launch_module.generate_launch_description()
                context = LaunchContext()
                if given is not None:
                    context.launch_configurations[
                        'cancel_go_to_room_on_estop'] = given
                node = None
                for entity in description.entities:
                    if isinstance(entity, DeclareLaunchArgument):
                        entity.execute(context)
                    elif isinstance(entity, Node):
                        node = entity
                self.assertIsNotNone(node)
                evaluated = evaluate_parameters(
                    context, node._Node__parameters)
                overrides = [item for item in evaluated
                             if isinstance(item, dict)]
                self.assertEqual(len(overrides), 1)
                value = overrides[0]['cancel_go_to_room_on_estop']
                self.assertIs(type(value), bool)
                self.assertIs(value, expected)
                # Die anderen Schalter behalten ihre Vorgabe.
                self.assertIs(overrides[0]['enable_real_go_to_room'], False)


if __name__ == '__main__':
    unittest.main()

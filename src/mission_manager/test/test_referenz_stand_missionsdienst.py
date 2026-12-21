"""Referenz des heutigen Stands: Schnittstelle des mission_manager.

Paket Wiederfinden, Commit 1: eingefroren aus dem Stand vor der ersten
Codeaenderung des Pakets. Der echte Konstruktor laeuft ohne ROS-Graph
(Parameter, Sender, Empfaenger, Timer und Action-Clients schreiben nur mit,
wie in test_notaus_beendet_raumfahrt.py). Festgehalten je Fall: Parameter
mit Vorgabe, Sender und Empfaenger mit QoS, Action-Clients, Timer und der
erste Status auf /mission_manager/status_json.

Spaetere Commits pruefen damit, dass mit ausgeschalteten Schaltern alles
wie heute bleibt; neue Schalter (Vorgabe false) stehen dann ausdruecklich
in NEUE_SCHALTER_AUS.

Neu schreiben (nur wenn der heutige Stand bewusst geaendert wird, nie um
einen gescheiterten Vergleich gruen zu machen)::

    python3 test_referenz_stand_missionsdienst.py --schreiben
"""

import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

REFERENZ = Path(__file__).resolve().parent / 'referenz' / 'knoten_mission_manager.json'
PACKAGE_DIR = Path(__file__).resolve().parents[1]
if str(PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(PACKAGE_DIR))

ROS_AVAILABLE = all(
    importlib.util.find_spec(name) is not None
    for name in (
        'rclpy', 'std_msgs', 'action_msgs', 'nav2_msgs', 'robot_interfaces',
        'unique_identifier_msgs', 'builtin_interfaces'))

# Startparameter je Fall; 'raumfahrt' wie raumfahrt_kern.launch.py (_knoten),
# ohne die Katalogdatei.
FAELLE = {
    'vorgabe': {},
    'raumfahrt': {
        'enable_real_explore': False,
        'enable_real_go_to_room': True,
        'navigate_to_pose_action': '/navigate_to_pose',
        'go_to_room_behavior_tree': 'navigate_to_pose_raumfahrt.xml',
        'require_localization_for_real_go_to_room': True,
        'cancel_go_to_room_on_estop': True,
    },
}
# Neue Schalter, die mit Vorgabe false hinzukommen duerfen (Name -> False).
NEUE_SCHALTER_AUS = {
    # Paket Wiederfinden, Commit 12: Standortzustand melden, Annahme nur bei
    # streng bestaetigter Lage.
    'report_localization_state': False,
    # Paket Freikommen, Commit F4: Meldungen zum kurzen Zuruecksetzen; das
    # Thema des Stands nur mit true.
    'report_freikommen': False,
    # KONZEPT 10.42: nach einem Halt von selbst weiterfahren; Themen und
    # Dienst dafuer nur mit true. Status bei Rueckmeldungen seltener senden.
    'weiterfahren': False,
    'status_sparsam': False,
}


def _typname(cls):
    return f'{cls.__module__.split(".")[0]}/{cls.__name__}'


def _qos(profile):
    if isinstance(profile, int):
        return {'depth': profile}
    return {
        'depth': int(profile.depth),
        'history': profile.history.name,
        'reliability': profile.reliability.name,
        'durability': profile.durability.name,
    }


def _json(value):
    if isinstance(value, tuple):
        value = list(value)
    if isinstance(value, list):
        return [_json(item) for item in value]
    return value


def schnittstelle(overrides):
    """Echter Konstruktor ohne ROS-Graph; alles Angelegte wird mitgeschrieben."""
    from rclpy.node import Node
    from mission_manager import mission_manager_node as module

    record = {
        'parameter': {}, 'sender': [], 'empfaenger': [], 'aktionen': [],
        'dienste': [], 'kunden': [], 'timer_s': []}
    published = []

    class Aufzeichner(module.MissionManager):
        def declare_parameter(self, name, value=None, descriptor=None,
                              ignore_override=False):
            effective = overrides.get(name, value)
            record['parameter'][name] = {
                'wert': _json(value),
                'read_only': bool(getattr(descriptor, 'read_only', False)),
                'dynamic_typing': bool(
                    getattr(descriptor, 'dynamic_typing', False)),
            }
            parameter = SimpleNamespace(value=effective)
            self._referenz_parameter[name] = parameter
            return parameter

        def get_parameter(self, name):
            return self._referenz_parameter[name]

        def create_publisher(self, msg_type, topic, qos_profile, **kwargs):
            record['sender'].append({
                'thema': topic, 'typ': _typname(msg_type), 'qos': _qos(qos_profile)})
            return SimpleNamespace(publish=published.append)

        def create_subscription(self, msg_type, topic, callback, qos_profile,
                                **kwargs):
            record['empfaenger'].append({
                'thema': topic, 'typ': _typname(msg_type), 'qos': _qos(qos_profile)})
            return SimpleNamespace(topic=topic)

        def create_service(self, srv_type, name, callback, **kwargs):
            record['dienste'].append({'dienst': name, 'typ': _typname(srv_type)})
            return SimpleNamespace()

        def create_client(self, srv_type, name, **kwargs):
            record['kunden'].append({'dienst': name, 'typ': _typname(srv_type)})
            return SimpleNamespace()

        def create_timer(self, period, callback, **kwargs):
            record['timer_s'].append(float(period))
            return SimpleNamespace(period=period, callback=callback)

        def get_logger(self):
            return SimpleNamespace(**{
                level: (lambda *a, **k: None)
                for level in ('debug', 'info', 'warn', 'warning', 'error')})

        def get_clock(self):
            from builtin_interfaces.msg import Time
            return SimpleNamespace(now=lambda: SimpleNamespace(to_msg=Time))

    def action_client(node, action_type, name, **kwargs):
        record['aktionen'].append({'aktion': name, 'typ': _typname(action_type)})
        return SimpleNamespace(server_is_ready=lambda: False)

    manager = Aufzeichner.__new__(Aufzeichner)
    manager._referenz_parameter = {}
    with mock.patch.object(Node, '__init__', lambda self, *a, **k: None), \
            mock.patch.object(module, 'ActionClient', action_client):
        module.MissionManager.__init__(manager)
    for key in ('sender', 'empfaenger', 'aktionen', 'dienste', 'kunden'):
        record[key] = sorted(
            record[key], key=lambda item: json.dumps(item, sort_keys=True))
    record['timer_s'].sort()
    first = json.loads(published[0].data)
    first.pop('time', None)  # Wanduhr
    record['erster_status'] = first
    return record


def schnittstelle_vergleichen(ist, soll, neue_schalter):
    """Abweichungen als Text; neue Schalter nur mit Vorgabe false."""
    fehler = []
    parameter = dict(ist['parameter'])
    for name, value in neue_schalter.items():
        if name in soll['parameter']:
            fehler.append(f'{name} ist kein neuer Parameter')
        entry = parameter.pop(name, None)
        if entry is None:
            continue
        if entry['wert'] is not False or value is not False:
            fehler.append(f'neuer Schalter {name} hat nicht die Vorgabe false')
    if parameter != soll['parameter']:
        for name in sorted(set(parameter) | set(soll['parameter'])):
            if parameter.get(name) != soll['parameter'].get(name):
                fehler.append(
                    f'Parameter {name}: ist {parameter.get(name)!r}, '
                    f'heute {soll["parameter"].get(name)!r}')
    for key in ('sender', 'empfaenger', 'aktionen', 'dienste', 'kunden',
                'timer_s', 'erster_status'):
        if ist[key] != soll[key]:
            fehler.append(f'{key}: ist {ist[key]!r}, heute {soll[key]!r}')
    return fehler


def referenz_bauen():
    return {fall: schnittstelle(overrides) for fall, overrides in FAELLE.items()}


@unittest.skipUnless(ROS_AVAILABLE, 'ROS-Nachrichten fehlen')
class ReferenzStandMissionsdienst(unittest.TestCase):
    def test_referenz_deckt_beide_faelle(self):
        soll = json.loads(REFERENZ.read_text(encoding='utf-8'))
        self.assertEqual(set(soll), set(FAELLE))
        # Der NOT-AUS wird nur mit cancel_go_to_room_on_estop abonniert.
        themen = {
            fall: {entry['thema'] for entry in soll[fall]['empfaenger']}
            for fall in soll}
        self.assertNotIn('/safety/estop', themen['vorgabe'])
        self.assertIn('/safety/estop', themen['raumfahrt'])

    def test_schnittstelle_und_erster_status_wie_heute(self):
        soll = json.loads(REFERENZ.read_text(encoding='utf-8'))
        for fall, overrides in FAELLE.items():
            with self.subTest(fall=fall):
                fehler = schnittstelle_vergleichen(
                    schnittstelle(overrides), soll[fall], NEUE_SCHALTER_AUS)
                self.assertEqual(fehler, [])

    def test_vergleich_meldet_jede_abweichung(self):
        soll = json.loads(REFERENZ.read_text(encoding='utf-8'))['vorgabe']
        ist = json.loads(json.dumps(soll))
        ist['parameter']['neuer_schalter'] = {
            'wert': False, 'read_only': False, 'dynamic_typing': False}
        self.assertTrue(schnittstelle_vergleichen(ist, soll, {}))
        self.assertEqual(
            schnittstelle_vergleichen(ist, soll, {'neuer_schalter': False}), [])
        ist['parameter']['neuer_schalter']['wert'] = True
        self.assertTrue(
            schnittstelle_vergleichen(ist, soll, {'neuer_schalter': False}))
        ist = json.loads(json.dumps(soll))
        ist['empfaenger'].append({'thema': '/neu', 'typ': 'std_msgs/String'})
        self.assertTrue(schnittstelle_vergleichen(ist, soll, {}))
        ist = json.loads(json.dumps(soll))
        ist['erster_status']['message'] = 'anders'
        self.assertTrue(schnittstelle_vergleichen(ist, soll, {}))


if __name__ == '__main__':
    if sys.argv[1:] != ['--schreiben']:
        print(__doc__)
        sys.exit(2)
    REFERENZ.parent.mkdir(exist_ok=True)
    REFERENZ.write_text(json.dumps(
        referenz_bauen(), ensure_ascii=False, indent=1, sort_keys=True) + '\n',
        encoding='utf-8')

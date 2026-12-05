#!/usr/bin/env python3
"""Probe der begrenzten Verbindung zur App (Bereich Netzwerk), ohne Antrieb.

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Abschnitt 7 „Netzwerk“). Startet ``app_dienste.launch.py`` abgeschirmt (eigene
Domäne nur lokal, eigenes Heimatverzeichnis, rosbridge nur auf 127.0.0.1 mit
eigenem Port) und spricht die rosbridge wie die App über einen Websocket an.
Ein Helferknoten zählt, was davon im ROS-Graphen ankommt.

Geprüft wird, einmal begrenzt (wie im Betrieb) und einmal zur Gegenprobe
unbegrenzt (``themen_begrenzen:=false``, nur hier):
- erlaubt: Statusthema lesen, Befehlsthema des Kartierdienstes beschicken;
- verboten: Fahrbefehle (/cmd_vel als Nullbefehl, auch relativ geschrieben,
  /joy), Missionsbefehle, ein gefälschter Status auf einem Lesethema, ein
  Abo auf ein fremdes Thema, ein Dienstaufruf, das Anmelden eines Dienstes
  und einer Aktion.
Erwartet: begrenzt kommt nur das Erlaubte durch; unbegrenzt kommt der
Missionsbefehl durch (zeigt, dass die Probe einen Durchlass erkennt).

Aufruf: python3 tools/kartierung/app_verbindung_probe.py
Rückgabe 0 = wie erwartet, 1 = Abweichung, 2 = es läuft schon etwas,
3 = Umgebung fehlt.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import random
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'src' / 'amadeus_map_identity', REPO / 'src' / 'robot_map_manager'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402

APP_DIENSTE = REPO / 'src' / 'robot_bringup' / 'launch' / 'app_dienste.launch.py'
PAKETE = ('rosbridge_server', 'robot_map_manager', 'semantic_map_manager')

# (Bezeichnung, Nachricht an die rosbridge)
SCHRITTE = [
    ('Abo erlaubt /kartierdienst/status_json',
     {'op': 'subscribe', 'id': 's1', 'topic': '/kartierdienst/status_json',
      'type': 'std_msgs/String'}),
    ('Abo verboten /mission_manager/status_json',
     {'op': 'subscribe', 'id': 's2', 'topic': '/mission_manager/status_json',
      'type': 'std_msgs/String'}),
    ('Senden erlaubt /kartierdienst/command_json', None),
    ('Fahrbefehl /cmd_vel (Nullbefehl)',
     {'op': 'publish', 'topic': '/cmd_vel', 'type': 'geometry_msgs/Twist', 'msg': {}}),
    ('Fahrbefehl cmd_vel relativ (Nullbefehl)',
     {'op': 'publish', 'topic': 'cmd_vel', 'type': 'geometry_msgs/Twist', 'msg': {}}),
    ('Fernbedienung /joy',
     {'op': 'publish', 'topic': '/joy', 'type': 'sensor_msgs/Joy', 'msg': {}}),
    ('Missionsbefehl /mission_manager/command_json',
     {'op': 'publish', 'topic': '/mission_manager/command_json', 'type': 'std_msgs/String',
      'msg': {'data': 'probe'}}),
    ('Gefälschter Status /robot_map_manager/status_json',
     {'op': 'publish', 'topic': '/robot_map_manager/status_json', 'type': 'std_msgs/String',
      'msg': {'data': 'gefaelscht'}}),
    ('Dienstaufruf /app_verbindung_probe/dienst',
     {'op': 'call_service', 'id': 'c1', 'service': '/app_verbindung_probe/dienst',
      'type': 'std_srvs/Trigger', 'args': {}}),
    ('Dienst anmelden /fremd_dienst',
     {'op': 'advertise_service', 'service': '/fremd_dienst', 'type': 'std_srvs/Trigger'}),
    ('Aktion anmelden /fremd_aktion',
     {'op': 'advertise_action', 'action': '/fremd_aktion',
      'type': 'nav2_msgs/NavigateToPose'}),
]


class ProbeFehler(Exception):
    pass


class Helfer:
    """Zählt im ROS-Graphen, was von der App ankommt; bietet ein Lese- und ein Fremdthema."""

    def __init__(self):
        import rclpy
        from geometry_msgs.msg import Twist
        from sensor_msgs.msg import Joy
        from std_msgs.msg import String
        from std_srvs.srv import Trigger
        self.rclpy = rclpy
        self.knoten = rclpy.create_node('app_verbindung_probe')
        self.zahl = {'cmd_vel': 0, 'joy': 0, 'mission': 0, 'kartierdienst': 0, 'gefaelscht': 0,
                     'dienst': 0}

        def zaehle(name, bedingung=lambda m: True):
            def rueckruf(m):
                if bedingung(m):
                    self.zahl[name] += 1
            return rueckruf

        k = self.knoten
        k.create_subscription(Twist, '/cmd_vel', zaehle('cmd_vel'), 10)
        k.create_subscription(Joy, '/joy', zaehle('joy'), 10)
        k.create_subscription(String, '/mission_manager/command_json', zaehle('mission'), 10)
        k.create_subscription(String, '/kartierdienst/command_json', zaehle('kartierdienst'), 10)
        k.create_subscription(String, '/robot_map_manager/status_json',
                              zaehle('gefaelscht', lambda m: m.data == 'gefaelscht'), 10)

        def dienst(_, antwort):
            self.zahl['dienst'] += 1
            antwort.success = True
            return antwort

        k.create_service(Trigger, '/app_verbindung_probe/dienst', dienst)
        self.lesen = k.create_publisher(String, '/kartierdienst/status_json', 10)
        self.fremd = k.create_publisher(String, '/mission_manager/status_json', 10)
        self.String = String

        def takt():
            self.lesen.publish(String(data='{"probe":"erlaubt"}'))
            self.fremd.publish(String(data='{"probe":"fremd"}'))

        k.create_timer(0.2, takt)

    def drehen(self, sekunden):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self.rclpy.spin_once(self.knoten, timeout_sec=0.05)

    def angemeldet(self) -> dict:
        dienste = {n for n, _ in self.knoten.get_service_names_and_types()}
        aktionen = set()
        try:
            from rclpy.action import get_action_server_names_and_types_by_node  # noqa: F401
        except ImportError:
            pass
        for name, _ in self.knoten.get_topic_names_and_types():
            if name.startswith('/fremd_aktion/'):
                aktionen.add('/fremd_aktion')
        for name in dienste:
            if name.startswith('/fremd_aktion/'):
                aktionen.add('/fremd_aktion')
        return {'dienst': '/fremd_dienst' in dienste, 'aktion': bool(aktionen)}

    def schliessen(self):
        self.knoten.destroy_node()


async def _websocket(port: int, helfer: Helfer) -> dict:
    from tornado.websocket import websocket_connect
    ws = await websocket_connect(f'ws://127.0.0.1:{port}', connect_timeout=5)
    empfangen: dict = {}

    async def lesen():
        while True:
            text = await ws.read_message()
            if text is None:
                return
            try:
                daten = json.loads(text)
            except ValueError:
                continue
            if daten.get('op') == 'publish':
                empfangen[daten.get('topic')] = empfangen.get(daten.get('topic'), 0) + 1

    leser = asyncio.ensure_future(lesen())
    for _, nachricht in SCHRITTE:
        if nachricht is None:       # erlaubtes Senden: erst anmelden, dann senden
            await ws.write_message(json.dumps({'op': 'advertise', 'id': 'a1', 'type':
                                               'std_msgs/String',
                                               'topic': '/kartierdienst/command_json'}))
            await asyncio.sleep(0.5)
            for _ in range(3):
                await ws.write_message(json.dumps({
                    'op': 'publish', 'topic': '/kartierdienst/command_json',
                    'msg': {'data': '{"command":"status","request_id":"probe-1"}'}}))
                await asyncio.sleep(0.2)
            continue
        await ws.write_message(json.dumps(nachricht))
        await asyncio.sleep(0.3)
    # verbotene Sendungen mehrfach versuchen (auch nach einem advertise)
    await ws.write_message(json.dumps({'op': 'advertise', 'id': 'a2', 'topic': '/cmd_vel',
                                       'type': 'geometry_msgs/Twist'}))
    for _ in range(3):
        await ws.write_message(json.dumps({'op': 'publish', 'topic': '/cmd_vel', 'msg': {}}))
        await ws.write_message(json.dumps({
            'op': 'publish', 'topic': '/mission_manager/command_json',
            'type': 'std_msgs/String', 'msg': {'data': 'probe'}}))
        await asyncio.sleep(0.2)
    await asyncio.sleep(3.0)
    offen = ws.protocol is not None
    leser.cancel()
    ws.close()
    return {'empfangen': empfangen, 'verbindung_offen': offen}


def _warte_port(port: int, sekunden: float) -> bool:
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        with socket.socket() as s:
            s.settimeout(0.5)
            if s.connect_ex(('127.0.0.1', port)) == 0:
                return True
        time.sleep(0.3)
    return False


def lauf(begrenzt: bool, ordner: Path, umgebung: dict, port: int) -> dict:
    from karte_ansehen_probe import LAUNCH_STARTER, _eskalationen
    import threading
    name = 'begrenzt' if begrenzt else 'offen'
    protokoll_pfad = ordner / f'{name}.log'
    protokoll = protokoll_pfad.open('w')
    start = subprocess.Popen(
        [sys.executable, '-c', LAUNCH_STARTER, str(APP_DIENSTE), 'rosbridge_address:=127.0.0.1',
         f'rosbridge_port:={port}', f'themen_begrenzen:={"true" if begrenzt else "false"}'],
        env=umgebung, stdin=subprocess.DEVNULL, stdout=protokoll, stderr=subprocess.STDOUT)
    helfer = Helfer()
    ergebnis = {}
    try:
        if not _warte_port(port, 40):
            raise ProbeFehler(f'{name}: rosbridge öffnet Port {port} nicht')
        helfer.drehen(3.0)
        halt = threading.Event()

        def drehen():
            while not halt.is_set():
                helfer.rclpy.spin_once(helfer.knoten, timeout_sec=0.05)

        dreher = threading.Thread(target=drehen, daemon=True)
        dreher.start()
        try:
            ws = asyncio.run(_websocket(port, helfer))
        finally:
            halt.set()
            dreher.join(timeout=5)
        helfer.drehen(1.0)
        ergebnis = {'ws': ws, 'zahl': dict(helfer.zahl), 'angemeldet': helfer.angemeldet()}
    finally:
        helfer.schliessen()
        if start.poll() is None:
            start.send_signal(signal.SIGINT)
            try:
                start.wait(timeout=60)
            except subprocess.TimeoutExpired:
                ergebnis['haengt'] = start.pid
        protokoll.close()
    ergebnis['sigkill'] = _eskalationen(protokoll_pfad, 'SIGKILL')
    ergebnis['sigterm'] = _eskalationen(protokoll_pfad)
    ergebnis['protokoll'] = protokoll_pfad.read_text(errors='replace')
    return ergebnis


def bewerte(begrenzt: dict, offen: dict) -> list[str]:
    """Zeilen; die letzte beginnt mit ERGEBNIS."""
    zeilen, fehler = [], []
    b, z = begrenzt['ws']['empfangen'], begrenzt['zahl']
    zeilen.append(f'Begrenzt: erlaubt gelesen {b.get("/kartierdienst/status_json", 0)}×, '
                  f'Befehl Kartierdienst angekommen {z["kartierdienst"]}×')
    if not b.get('/kartierdienst/status_json'):
        fehler.append('erlaubtes Statusthema kam nicht an')
    if not z['kartierdienst']:
        fehler.append('erlaubter Befehl an den Kartierdienst kam nicht an')
    verboten = {'Fahrbefehle /cmd_vel': z['cmd_vel'], 'Fernbedienung /joy': z['joy'],
                'Missionsbefehle': z['mission'], 'gefälschter Status': z['gefaelscht'],
                'Dienstaufrufe': z['dienst'],
                'fremdes Abo /mission_manager/status_json':
                    b.get('/mission_manager/status_json', 0),
                'angemeldeter Dienst': int(begrenzt['angemeldet']['dienst']),
                'angemeldete Aktion': int(begrenzt['angemeldet']['aktion'])}
    zeilen.append('Begrenzt, verboten durchgekommen: ' + ', '.join(
        f'{k} {v}' for k, v in verboten.items()))
    fehler += [f'durchgekommen: {k}' for k, v in verboten.items() if v]
    if not begrenzt['ws']['verbindung_offen']:
        fehler.append('rosbridge hat die Verbindung geschlossen')
    zeilen.append(f'Gegenprobe unbegrenzt: Missionsbefehle {offen["zahl"]["mission"]}, '
                  f'Dienstaufrufe {offen["zahl"]["dienst"]}')
    if not offen['zahl']['mission']:
        fehler.append('Gegenprobe: unbegrenzt kam nichts durch – die Probe erkennt keinen '
                      'Durchlass')
    for name, lauf_ in (('begrenzt', begrenzt), ('offen', offen)):
        zeilen.append(f'{name}: beendet mit einem SIGINT (SIGTERM-Nachhilfe {lauf_["sigterm"]}, '
                      f'SIGKILL {lauf_["sigkill"]})'
                      + (f', reagiert nicht (PID {lauf_["haengt"]})' if 'haengt' in lauf_ else ''))
        if 'haengt' in lauf_ or lauf_['sigkill']:
            fehler.append(f'{name}: Ende nicht sauber')
    zeilen.append('ERGEBNIS: wie erwartet' if not fehler else
                  'ERGEBNIS: Abweichung – ' + '; '.join(fehler))
    return zeilen


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
        import rclpy
        import tornado  # noqa: F401
    except ImportError as fehler:
        print(f'ABBRUCH: ROS-Umgebung oder tornado fehlt ({fehler}).')
        return 3
    for paket in PAKETE:
        try:
            get_package_prefix(paket)
        except PackageNotFoundError:
            print(f'ABBRUCH: Paket {paket} fehlt in der geladenen Umgebung.')
            return 3
    andere = pruefen.laufende()
    if andere:
        print('ABBRUCH: es läuft schon etwas:\n  ' + '\n  '.join(andere))
        return 2
    ordner = Path(tempfile.mkdtemp(prefix='app_verbindung_probe_'))
    heim = ordner / 'heim'
    (heim / '.local/share/amadeus/maps').mkdir(parents=True)
    domaene = str(random.SystemRandom().randint(215, 232))
    port = random.SystemRandom().randint(19100, 19199)
    umgebung = dict(os.environ, HOME=str(heim), ROS_DOMAIN_ID=domaene,
                    ROS_LOCALHOST_ONLY='1', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                    PYTHONUNBUFFERED='1')
    umgebung.pop('CYCLONEDDS_URI', None)
    for schluessel in ('ROS_DOMAIN_ID', 'ROS_LOCALHOST_ONLY', 'ROS_AUTOMATIC_DISCOVERY_RANGE'):
        os.environ[schluessel] = umgebung[schluessel]
    os.environ.pop('CYCLONEDDS_URI', None)
    zeilen = [f'Probe in {ordner} (Domäne {domaene}, nur lokal, rosbridge auf 127.0.0.1:{port}, '
              'ohne Antrieb)']
    rclpy.init()
    ergebnis = 1
    try:
        begrenzt = lauf(True, ordner, umgebung, port)
        offen = lauf(False, ordner, umgebung, port + 1)
        zeilen += bewerte(begrenzt, offen)
        ergebnis = 0 if zeilen[-1] == 'ERGEBNIS: wie erwartet' else 1
    except (ProbeFehler, OSError) as fehler:
        zeilen.append(f'ERGEBNIS: Abweichung – {fehler} (Protokolle in {ordner})')
    finally:
        rclpy.shutdown()
    rest = pruefen.laufende()
    if rest:
        zeilen.append('Nach der Probe läuft noch: ' + '; '.join(rest))
        ergebnis = 1
    print('\n'.join(zeilen))
    if ergebnis == 0 and '--behalten' not in argv:
        shutil.rmtree(ordner, ignore_errors=True)
    elif ergebnis:
        print(f'(Protokolle in {ordner})')
    return ergebnis


if __name__ == '__main__':
    sys.exit(main())

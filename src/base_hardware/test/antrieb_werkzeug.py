"""Simulierter RS485-Bus mit zwei Antrieben am echten Knoten base_hardware.

Die Zeit laeuft nur, wenn der Test sie stellt (Uhr); jeder Buszugriff kostet
ANTWORT_S, ein unbeantworteter die eingestellte Wartezeit. Ein Motor dreht mit
dem letzten Sollwert weiter, bis ihn ein Stopp erreicht - wie das ESS23-RS.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip('rclpy', reason='der Knoten braucht ROS 2')

import rclpy  # noqa: E402
from geometry_msgs.msg import Twist  # noqa: E402

from base_hardware import base_hardware_node as knotenmodul  # noqa: E402

PARAMETER = Path(__file__).resolve().parents[1] / 'config' / 'base_hardware_params.yaml'
ANTWORT_S = 0.003
START, STOPP = 0x0002, 0x0100


class Uhr:
    def __init__(self):
        self.t = 100.0
        self.motoren = {}

    def monotonic(self):
        return self.t

    def vor(self, dt):
        self.t += dt
        for motor in self.motoren.values():
            if motor.laeuft:
                motor.position += motor.sollwert / 60.0 * 1000.0 * dt


class Bus:
    def __init__(self, uhr):
        self.uhr = uhr
        self.motoren = uhr.motoren = {
            n: SimpleNamespace(sollwert=0, laeuft=False, position=0.0, rampen={})
            for n in (1, 2)}
        self.register = {0x0011: 1000, 0x0019: 0, 0x0101: 4000}
        self.stoerung = None        # (motor, art, adresse, wert) -> None | 'verloren' | 'antwort_fehlt'
        self.port_da = True
        self.schreiben = []         # (zeit, motor, adresse, wert), was hinausging
        self.clients = []

    def zugriff(self, motor, art, adresse, wert=None):
        if art == 'w':
            self.schreiben.append((self.uhr.t, motor, adresse, wert))
        fehler = self.stoerung and self.stoerung(motor, art, adresse, wert)
        if fehler != 'verloren' and art == 'w':
            m = self.motoren[motor]
            if adresse == 0x001D:
                m.sollwert = wert - 0x10000 if wert >= 0x8000 else wert
            elif adresse == 0x0027:
                m.laeuft = wert == START
            else:
                m.rampen[adresse] = wert
        if fehler:
            self.uhr.vor(0.1)
            raise RuntimeError('No response received')
        self.uhr.vor(ANTWORT_S)

    def dreht(self):
        return any(m.laeuft and m.sollwert for m in self.motoren.values())

    def stopps(self):
        return [e for e in self.schreiben if e[2] == 0x0027 and e[3] == STOPP]

    def client(self, **_kwargs):
        client = SimpleNamespace(offen=False)

        def connect():
            client.offen = self.port_da
            return self.port_da

        def lesen(adresse, count=1, device_id=None):
            assert client.offen
            self.zugriff(device_id, 'r', adresse)
            if adresse == 0x000A:
                m = self.motoren[device_id]
                z = int(m.position) & 0xFFFFFFFF
                u = (m.sollwert if m.laeuft else 0) & 0xFFFF
                worte = [z >> 16, z & 0xFFFF, u]
            else:
                worte = [self.register[adresse]]
            return SimpleNamespace(registers=worte[:count], isError=lambda: False)

        def schreiben(adresse, wert, device_id=None):
            assert client.offen
            self.zugriff(device_id, 'w', adresse, wert)
            return SimpleNamespace(isError=lambda: False)

        client.connect = connect
        client.close = lambda: setattr(client, 'offen', False)
        client.read_holding_registers = lesen
        client.write_register = schreiben
        self.clients.append(client)
        return client


class Antrieb:
    """Echter Knoten am simulierten Bus."""

    def __init__(self, monkeypatch, *parameter):
        self.uhr = Uhr()
        self.bus = Bus(self.uhr)
        self.adapter_ok = True
        monkeypatch.setattr(knotenmodul, 'time', self.uhr)
        monkeypatch.setattr(knotenmodul, 'ModbusSerialClient', self.bus.client)

        def pruefen(*_args, **_kwargs):
            if not self.adapter_ok:
                raise knotenmodul.EncoderShadowError('Basisalias ist nicht der abgenommene FTDI-Adapter')
            return '/dev/ttyUSB7'

        monkeypatch.setattr(knotenmodul, 'validate_base_usb_identity', pruefen)
        monkeypatch.setattr(knotenmodul, 'CheckedBaseAliases', lambda *_a: pruefen)
        monkeypatch.setattr(knotenmodul, 'CheckedUsbIdentity', lambda *_a: pruefen)
        argumente = ['--ros-args', '--params-file', str(PARAMETER)]
        for eintrag in ('dry_run:=false', 'allow_rs485:=true', 'publish_tf:=false',
                        'decel_ms:=100', 'accel_ms:=100',
                        'encoder_timing_recovery_enabled:=true',
                        'encoder_stale_timeout_s:=0.18',
                        'encoder_max_recovery_gap_s:=0.18') + parameter:
            argumente += ['-p', eintrag]
        rclpy.init(args=argumente)
        try:
            self.knoten = knotenmodul.BaseHardware()
        except Exception:
            rclpy.shutdown()
            raise
        self.zustaende, self.odometrie = [], []
        self.knoten.state_pub = SimpleNamespace(
            publish=lambda m: self.zustaende.append(json.loads(m.data)))
        self.knoten.odom_pub = SimpleNamespace(
            publish=lambda m: self.odometrie.append((self.uhr.t, m)))

    def takt(self, dauer, v=0.0, w=0.0, befehl=True, bis=None):
        """So lange laufen lassen; Befehl kommt mit jedem Takt frisch."""
        ende = self.uhr.t + dauer
        while self.uhr.t < ende:
            if befehl:
                nachricht = Twist()
                nachricht.linear.x, nachricht.angular.z = float(v), float(w)
                self.knoten._on_cmd_vel(nachricht)
            self.uhr.vor(0.02)
            self.knoten._update()
            if bis is not None and bis():
                return True
        return bis is None

    @property
    def zustand(self):
        return self.zustaende[-1]

    def beenden(self):
        self.knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


@pytest.fixture
def antrieb_bauen(monkeypatch):
    offen = []

    def bauen(*parameter):
        antrieb = Antrieb(monkeypatch, *parameter)
        offen.append(antrieb)
        return antrieb

    yield bauen
    for antrieb in offen:
        antrieb.beenden()

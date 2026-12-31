"""Radmessung fällt aus: Wie weit rechnet der echte EKF weiter (KONZEPT 10.42)?

Startet den echten ``ekf_node`` mit dem Profil des Produkts und der zweiten
Quelle aus ``raumfahrt_basis.launch.py`` (EKF_STILLSTAND). Ohne die Meldung
„Stillstand“ läuft /odom mit dem letzten Tempo weiter, mit ihr nicht.
Braucht robot_localization, sonst übersprungen; dauert etwa 10 s.
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import threading
import time

import pytest
import yaml

pytest.importorskip('rclpy', reason='braucht ROS 2')
pytest.importorskip('launch_ros', reason='braucht die Startdateien')

from ament_index_python.packages import (  # noqa: E402
    PackageNotFoundError, get_package_prefix)
from nav_msgs.msg import Odometry  # noqa: E402
import rclpy  # noqa: E402
from sensor_msgs.msg import Imu  # noqa: E402

SRC = Path(__file__).resolve().parents[2]
PROFIL = SRC / 'robot_state_estimation' / 'config' / 'ekf_hwt601_mapping.yaml'
BASIS = SRC / 'robot_bringup' / 'launch' / 'raumfahrt_basis.launch.py'
TEMPO = 0.10
# Zeiten der Meldungen nach der letzten Radmessung [s] bei stummen Motoren, aus
# base_hardware mit simuliertem Bus (jeder Versuch der Heilung hält 0,2 s auf)
MELDUNGEN = (0.38, 0.58, 0.64, 0.70, 0.90, 0.96, 1.02, 1.22, 1.28, 1.34)


def _basis():
    spec = importlib.util.spec_from_file_location('raumfahrt_basis', BASIS)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


class Fahrt:
    """Spielt Räder und Kreisel und liest /odom des Filters."""

    def __init__(self, knoten, basis, profil):
        self.knoten = knoten
        self.rad = knoten.create_publisher(Odometry, profil['odom0'], 10)
        self.still = knoten.create_publisher(Odometry, basis.STILLSTAND_THEMA, 10)
        self.kreisel = knoten.create_publisher(Imu, profil['imu0'], 10)
        self.x = None
        knoten.create_subscription(Odometry, '/odometry/filtered', self._lage, 10)

    def _lage(self, msg):
        self.x = msg.pose.pose.position.x

    def _tempo(self, pub, v):
        msg = Odometry()
        msg.header.stamp = self.knoten.get_clock().now().to_msg()
        msg.header.frame_id, msg.child_frame_id = 'odom', 'base_link'
        msg.twist.twist.linear.x = v
        msg.twist.covariance[0] = 0.01          # odom_twist_linear_variance
        pub.publish(msg)

    def _gier(self):
        msg = Imu()
        msg.header.stamp = self.knoten.get_clock().now().to_msg()
        msg.header.frame_id = 'base_link'
        msg.angular_velocity_covariance[8] = 0.0004
        self.kreisel.publish(msg)

    def laufen(self, dauer, v=None, meldungen=()):
        """``v``: Radmessung alle 0,06 s (None: fehlt); Rückgabe: Weg laut /odom."""
        von, beginn = self.x, time.monotonic()
        rad = gier = 0.0
        offen = list(meldungen)
        while (jetzt := time.monotonic() - beginn) < dauer:
            if jetzt >= gier:
                self._gier()
                gier = jetzt + 0.01
            if v is not None and jetzt >= rad:
                self._tempo(self.rad, v)
                rad = jetzt + 0.06
            if offen and jetzt >= offen[0]:
                offen.pop(0)
                self._tempo(self.still, 0.0)
            time.sleep(0.002)
        return None if von is None else self.x - von


@pytest.fixture
def fahrt(tmp_path):
    try:
        programm = Path(get_package_prefix('robot_localization'),
                        'lib', 'robot_localization', 'ekf_node')
    except PackageNotFoundError:
        pytest.skip('robot_localization fehlt')
    basis = _basis()
    profil = yaml.safe_load(PROFIL.read_text(encoding='utf-8'))
    (name, inhalt), = profil.items()
    zusatz = tmp_path / 'stillstand.yaml'
    zusatz.write_text(yaml.safe_dump(
        {name: {'ros__parameters': basis.EKF_STILLSTAND}}), encoding='utf-8')
    ekf = subprocess.Popen(
        [str(programm), '--ros-args', '-r', f'__node:={name}',
         '--params-file', str(PROFIL), '--params-file', str(zusatz)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=os.environ.copy())
    context = rclpy.context.Context()
    rclpy.init(context=context)
    knoten = rclpy.create_node('ekf_stillstand_test', context=context)
    executor = rclpy.executors.SingleThreadedExecutor(context=context)
    executor.add_node(knoten)
    faden = threading.Thread(target=executor.spin, daemon=True)
    faden.start()
    try:
        lauf = Fahrt(knoten, basis, inhalt['ros__parameters'])
        for _ in range(20):
            lauf.laufen(0.5, 0.0)
            if lauf.x is not None:
                break
        assert lauf.x is not None, 'der EKF meldet keine Odometrie'
        yield lauf
    finally:
        ekf.terminate()
        ekf.wait(timeout=10)
        executor.shutdown()
        rclpy.shutdown(context=context)
        faden.join(timeout=5)


def test_ohne_radmessung_bleibt_odom_mit_der_meldung_stehen(fahrt):
    dauer = 1.5
    assert fahrt.laufen(2.0, TEMPO) == pytest.approx(0.2, abs=0.08)
    # Der Fehler, um den es geht: Der Filter fährt mit dem letzten Tempo weiter.
    ohne = fahrt.laufen(dauer)
    assert ohne > 0.8 * dauer * TEMPO
    fahrt.laufen(1.5, 0.0)
    fahrt.laufen(2.0, TEMPO)
    mit = fahrt.laufen(dauer, meldungen=MELDUNGEN)
    danach = fahrt.laufen(1.0, 0.0)                 # Messung wieder da: kein Sprung
    assert -0.01 < mit < 0.06, (ohne, mit)
    assert -0.03 < danach < 0.03, danach

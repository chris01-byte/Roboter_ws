#!/usr/bin/env python3
"""Probe der Kartiersitzung: kartieren → speichern → bereitstellen, ohne Roboter.

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Stufe K-1 Teil B). Läuft vollständig abgeschirmt wie karte_ansehen_probe.py:
eigenes temporäres Heimatverzeichnis, eigene ROS-Domäne nur lokal, ohne
Verbindung zur App, ohne Antrieb, ohne Laser.

Gespielt werden nur die Geräte: eine kleine Wohnung (zwei Räume, eine Tür,
Möbel), ein Laser mit wechselnder Strahlenzahl wie der STL-27L, eine
Odometrie mit 1 % Fehler und eine „Fernbedienung“, die eine Runde durch
beide Räume fährt. Die Stellvertreter heißen wie die echten Knoten
(``teleop_twist_joy_node`` sendet, ``base_hardware`` empfängt), damit
``kartiersitzung.py --zustand`` den Graphen wie am Roboter sieht.

Echt sind: die Scan-Vereinheitlichung, slam_toolbox mit genau den
Einstellungen der Kartiersitzung (Basis + slam_toolbox_handkartierung.yaml),
die App-Dienste (Kartenspeicher, Raumspeicher), ``kartiersitzung.py``
(Zustand, Speichern), die Vorprüfung und „Karte ansehen“ mit dem echten
Kartenserver.

Ablauf: Netz frei (--vor-start) → Sitzung starten → Zustand meldet „Kreisel
noch nicht bereit“, solange der gespielte Kreisel misst → --vor-start erkennt
die laufende Sitzung → Zustand BEREIT → Runde fahren → speichern (Name
„wohnung“ wie die App) → Sitzung mit je einem SIGINT beenden, nichts übrig →
Vorprüfung der Fassung → mit der Welt vergleichen (Wände, Abdeckung, Tür) →
Karte ansehen: gleicher Fingerabdruck, Raumspeicher bindet, Raum anlegen.

Aufruf (ROS-Umgebung mit slam_toolbox, amadeus_lidar_bringup,
robot_map_manager, semantic_map_manager, nav2_map_server geladen):
    python3 tools/kartierung/kartiersitzung_probe.py
Rückgabe 0 = wie erwartet, 1 = Abweichung, 2 = es läuft schon etwas,
3 = Umgebung fehlt. Die Zahlen gelten nur für die gespielte Wohnung.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'tools' / 'simulation', REPO / 'src' / 'amadeus_map_identity',
              REPO / 'src' / 'robot_map_manager'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402

WERKZEUG = HIER / 'kartiersitzung.py'
APP_DIENSTE = REPO / 'src' / 'robot_bringup' / 'launch' / 'app_dienste.launch.py'
BASIS = REPO / 'src' / 'amadeus_lidar_bringup' / 'config' / 'slam_toolbox_amadeus.yaml'
EINSTELLUNG = REPO / 'src' / 'robot_bringup' / 'config' / 'slam_toolbox_handkartierung.yaml'
PAKETE = ('slam_toolbox', 'amadeus_lidar_bringup', 'robot_map_manager',
          'semantic_map_manager', 'nav2_map_server', 'nav2_lifecycle_manager')

# --- Die gespielte Wohnung (Meter) ------------------------------------------
RAEUME = {'Wohnzimmer': (0.0, 3.6, 0.0, 3.0), 'Küche': (3.7, 6.5, 0.4, 3.6)}
TUER = (3.55, 3.75, 1.2, 2.0)                  # 0,8 m breit, durch beide Wände
MOEBEL = ((0.3, 1.0, 2.3, 2.9), (2.4, 2.9, 0.3, 0.7),
          (5.6, 6.3, 0.6, 1.4), (4.6, 4.8, 3.0, 3.3))
WAND_M = 0.05
START = (1.2, 1.2, 0.0)
# Wegpunkte der „Fernbedienung“; 'drehe' = einmal ganz herum auf der Stelle
RUNDE = ('drehe', (3.0, 1.6), (4.3, 1.6), (5.0, 2.3), 'drehe', (4.4, 1.2),
         (4.3, 1.6), (3.0, 1.6), (1.8, 1.9))
V_MS, W_RADS = 0.12, 0.40                       # wie teleop_joy.yaml (ohne Schnellgang)
STRAHLEN = (2146, 2152, 2160, 2163, 2171, 2176)  # STL-27L schwankt (gemessen 12.08.)
LASER_X = 0.245                                 # wie ap06_world.World.laser
ODOMETRIE_FEHLER = (1.01, 1.005)                # Weg, Drehung
KREISEL_S = 12.0                                # gespielte Nullpunktmessung nach dem Start


class ProbeFehler(Exception):
    pass


def rechteck_minus(rechteck, oeffnung):
    """Achsparalleles Rechteck ohne die Öffnung (wie sh_robustheit_welt)."""
    x0, x1, y0, y1 = rechteck
    ox0, ox1, oy0, oy1 = oeffnung
    if ox0 >= x1 or ox1 <= x0 or oy0 >= y1 or oy1 <= y0:
        return [tuple(rechteck)]
    reste = [(x0, min(x1, ox0), y0, y1), (max(x0, ox1), x1, y0, y1),
             (max(x0, ox0), min(x1, ox1), y0, min(y1, oy0)),
             (max(x0, ox0), min(x1, ox1), max(y0, oy1), y1)]
    return [r for r in reste if r[1] - r[0] > 1e-9 and r[3] - r[2] > 1e-9]


def hindernisse():
    """Wände (Streifen um jeden Raum, ohne Räume und Tür) und Möbel als Rechtecke."""
    t = WAND_M
    streifen = []
    for x0, x1, y0, y1 in RAEUME.values():
        streifen += [(x0 - t, x0, y0 - t, y1 + t), (x1, x1 + t, y0 - t, y1 + t),
                     (x0 - t, x1 + t, y0 - t, y0), (x0 - t, x1 + t, y1, y1 + t)]
    for frei in list(RAEUME.values()) + [TUER]:
        streifen = [rest for wand in streifen for rest in rechteck_minus(wand, frei)]
    return streifen + [tuple(m) for m in MOEBEL]


# ---------------------------------------------------------------------------
#  Vergleich der gespeicherten Karte mit der gespielten Wohnung
# ---------------------------------------------------------------------------

def vergleiche(ordner: Path) -> dict:
    """Wände, Abdeckung und Tür der gespeicherten Fassung gegen die Welt."""
    import numpy as np
    meta = json.loads((ordner / 'metadata.json').read_text())
    breite, hoehe = int(meta['width']), int(meta['height'])
    raster = float(meta['resolution'])
    o = meta['origin']
    zellen = np.frombuffer((ordner / 'occupancy.bin').read_bytes(), dtype=np.int8)
    zellen = zellen.reshape(hoehe, breite)
    gier = 2 * math.atan2(o['orientation']['z'], o['orientation']['w'])
    c, s = math.cos(gier), math.sin(gier)

    def welt(zeilen, spalten):
        # Zellmitte im Kartenrahmen; Kartenrahmen = Odometrie beim Start = START
        lx = (spalten + .5) * raster
        ly = (zeilen + .5) * raster
        mx = o['position']['x'] + c * lx - s * ly
        my = o['position']['y'] + s * lx + c * ly
        cs, ss = math.cos(START[2]), math.sin(START[2])
        return START[0] + cs * mx - ss * my, START[1] + ss * mx + cs * my

    rechtecke = np.array(hindernisse())

    def abstand(x, y):
        # Abstand zum nächsten Rechteck (0 innerhalb)
        dx = np.maximum(np.maximum(rechtecke[:, 0][None] - x[:, None], 0.0),
                        x[:, None] - rechtecke[:, 1][None])
        dy = np.maximum(np.maximum(rechtecke[:, 2][None] - y[:, None], 0.0),
                        y[:, None] - rechtecke[:, 3][None])
        return np.sqrt(dx ** 2 + dy ** 2).min(axis=1)

    zb, sb = np.nonzero(zellen >= 65)
    xb, yb = welt(zb, sb)
    nah = abstand(xb, yb) <= 2.5 * raster if len(xb) else np.array([])
    # Abdeckung: Rasterpunkte der Innenräume ohne Möbel, in der Karte frei?
    punkte, gesehen = 0, 0
    inv = np.array([[c, s], [-s, c]])
    cs, ss = math.cos(START[2]), math.sin(START[2])
    for x0, x1, y0, y1 in RAEUME.values():
        xs, ys = np.meshgrid(np.arange(x0 + .1, x1 - .1, .1), np.arange(y0 + .1, y1 - .1, .1))
        xs, ys = xs.ravel(), ys.ravel()
        frei = abstand(xs, ys) > .1
        xs, ys = xs[frei], ys[frei]
        # Welt -> Kartenrahmen -> Zelle
        mx = cs * (xs - START[0]) + ss * (ys - START[1])
        my = -ss * (xs - START[0]) + cs * (ys - START[1])
        lokal = inv @ np.vstack((mx - o['position']['x'], my - o['position']['y']))
        sp = np.floor(lokal[0] / raster).astype(int)
        ze = np.floor(lokal[1] / raster).astype(int)
        drin = (sp >= 0) & (sp < breite) & (ze >= 0) & (ze < hoehe)
        punkte += len(xs)
        gesehen += int((zellen[ze[drin], sp[drin]] == 0).sum())
    # Tür: Mittellinie quer durch die Wand
    ty = (TUER[2] + TUER[3]) / 2
    txs = np.arange(TUER[0], TUER[1] + 1e-9, raster / 2)
    mx = cs * (txs - START[0]) + ss * (ty - START[1])
    my = -ss * (txs - START[0]) + cs * (ty - START[1])
    lokal = inv @ np.vstack((mx - o['position']['x'], my - o['position']['y']))
    sp = np.floor(lokal[0] / raster).astype(int)
    ze = np.floor(lokal[1] / raster).astype(int)
    tuer_frei = all(0 <= a < breite and 0 <= b < hoehe and zellen[b, a] == 0
                    for a, b in zip(sp, ze))
    return {'belegt': int(len(xb)), 'wandnah': float(nah.mean()) if len(xb) else 0.0,
            'abdeckung': gesehen / max(punkte, 1), 'tuer_frei': tuer_frei,
            'raster': raster, 'breite': breite, 'hoehe': hoehe}


# ---------------------------------------------------------------------------
#  Die gespielten Geräte (eigener Prozess: --welt ORDNER)
# ---------------------------------------------------------------------------

def welt_prozess(ordner: Path) -> int:
    import numpy as np
    import rclpy
    from geometry_msgs.msg import TransformStamped, Twist
    from nav_msgs.msg import Odometry
    from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Joy, LaserScan
    from std_msgs.msg import String
    import tf2_ros

    from ap06_world import World, rectangle

    welt = World(.8, START)
    welt.obstacles = [rectangle(*r) for r in hindernisse()]
    rclpy.init()
    # Stellvertreter mit den Namen der echten Knoten: DualShock-Empfang (joy_node)
    # -> /joy -> Umsetzung (teleop_twist_joy_node) -> /cmd_vel -> Antrieb
    # (base_hardware); dazu der Kreisel, der erst nach KREISEL_S seinen
    # Nullpunkt gemessen hat.
    antrieb = rclpy.create_node('base_hardware')
    joy = rclpy.create_node('joy_node')
    teleop = rclpy.create_node('teleop_twist_joy_node')
    kreisel = rclpy.create_node('hwt601_shadow')
    eltern = os.getppid()
    stand = {'befehl': (0.0, 0.0), 'zeit': -1.0, 'odom': [0.0, 0.0, 0.0],
             'letzt': time.monotonic(), 'ziel': 0, 'gedreht': None, 'fertig': False,
             'scan': 0, 'beginn': None, 'start': time.monotonic()}

    def befehl(m):
        stand['befehl'] = (m.linear.x, m.angular.z)
        stand['zeit'] = time.monotonic()

    antrieb.create_subscription(Twist, '/cmd_vel', befehl, 10)
    tf = tf2_ros.TransformBroadcaster(antrieb)
    tf_fest = tf2_ros.StaticTransformBroadcaster(antrieb)
    scan_pub = antrieb.create_publisher(LaserScan, '/scan', qos_profile_sensor_data)
    odom_pub = antrieb.create_publisher(Odometry, '/odom', 10)
    rad_pub = antrieb.create_publisher(Odometry, '/fusion/hwt601/wheel_odom_raw', 10)
    joy_pub = joy.create_publisher(Joy, '/joy', 10)
    cmd_pub = teleop.create_publisher(Twist, '/cmd_vel', 10)
    kreisel_pub = kreisel.create_publisher(String, '/shadow/hwt601/status_json', 10)

    def umsetzen(m):
        # wie teleop_twist_joy mit teleop_joy.yaml: Achse 7 fahren, Achse 6 drehen
        t = Twist()
        t.linear.x, t.angular.z = float(m.axes[7]) * V_MS, float(m.axes[6]) * W_RADS
        cmd_pub.publish(t)

    teleop.create_subscription(Joy, '/joy', umsetzen, 10)

    def kreisel_melden():
        bereit = time.monotonic() - stand['start'] >= KREISEL_S
        kreisel_pub.publish(String(data=json.dumps({
            'ready': bereit, 'reason': 'shadow_yaw_bereit' if bereit else 'gyro_bias_einlaufzeit',
            'latched_fault': None,
            'bias': {'calibrated': bereit, 'stable': bereit,
                     'reason': 'gyro_bias_eingefroren' if bereit else 'gyro_bias_einlaufzeit'}})))

    laser = TransformStamped()
    laser.header.stamp = antrieb.get_clock().now().to_msg()
    laser.header.frame_id, laser.child_frame_id = 'base_link', 'laser_frame'
    laser.transform.translation.x = LASER_X
    laser.transform.translation.z = 0.66
    laser.transform.rotation.z = math.sin(math.pi / 4)
    laser.transform.rotation.w = math.cos(math.pi / 4)
    tf_fest.sendTransform(laser)

    def schritt():
        jetzt = time.monotonic()
        dt, stand['letzt'] = jetzt - stand['letzt'], jetzt
        soll = stand['befehl'] if jetzt - stand['zeit'] <= 0.25 else (0.0, 0.0)  # Wächter
        while dt > 1e-6:
            h = min(dt, 0.02)
            welt.integrate(np.array(soll), h)
            v, w = welt.velocity
            x, y, g = stand['odom']
            v_m, w_m = v * ODOMETRIE_FEHLER[0], w * ODOMETRIE_FEHLER[1]
            stand['odom'] = [x + v_m * h * math.cos(g), y + v_m * h * math.sin(g),
                             math.atan2(math.sin(g + w_m * h), math.cos(g + w_m * h))]
            dt -= h
        x, y, g = stand['odom']
        zeit = antrieb.get_clock().now().to_msg()
        t = TransformStamped()
        t.header.stamp, t.header.frame_id, t.child_frame_id = zeit, 'odom', 'base_link'
        t.transform.translation.x, t.transform.translation.y = x, y
        t.transform.rotation.z, t.transform.rotation.w = math.sin(g / 2), math.cos(g / 2)
        tf.sendTransform(t)
        o = Odometry()
        o.header.stamp, o.header.frame_id, o.child_frame_id = zeit, 'odom', 'base_link'
        o.pose.pose.position.x, o.pose.pose.position.y = x, y
        o.pose.pose.orientation = t.transform.rotation
        o.twist.twist.linear.x = float(welt.velocity[0])
        o.twist.twist.angular.z = float(welt.velocity[1])
        odom_pub.publish(o)
        rad_pub.publish(o)                      # gespielte Radsensoren (Eingang des EKF)

    def scan():
        n = STRAHLEN[stand['scan'] % len(STRAHLEN)]
        stand['scan'] += 1
        inkrement = 2 * math.pi / (n - 1)      # wie der Treiber: (N-1)·Schritt = 360°
        winkel = np.arange(n) * inkrement
        gier = welt.pose[2]
        ursprung = welt.pose[:2] + np.array([math.cos(gier), math.sin(gier)]) * LASER_X
        weiten = welt.raycast(ursprung, winkel + gier + math.pi / 2)
        # Mast hinter dem Laser (stl27l.yaml): kein Echo
        weiten[(winkel >= math.radians(56)) & (winkel <= math.radians(124))] = np.nan
        m = LaserScan()
        m.header.stamp = antrieb.get_clock().now().to_msg()
        m.header.frame_id = 'laser_frame'
        m.angle_min, m.angle_max, m.angle_increment = 0.0, 2 * math.pi, inkrement
        m.scan_time, m.range_min, m.range_max = 0.1, 0.03, 25.0
        m.ranges = weiten.astype(float).tolist()
        scan_pub.publish(m)

    def fahren():
        if os.getppid() != eltern:              # Probe weg: nicht verwaist weiterlaufen
            raise ExternalShutdownException()
        v = w = 0.0
        if stand['beginn'] is None and (ordner / 'los').exists():
            stand['beginn'] = time.monotonic()
        if stand['beginn'] is not None and not stand['fertig']:
            ziel = RUNDE[stand['ziel']]
            if ziel == 'drehe':
                if stand['gedreht'] is None:
                    stand['gedreht'] = [welt.pose[2], 0.0]
                alt, summe = stand['gedreht']
                d = math.atan2(math.sin(welt.pose[2] - alt), math.cos(welt.pose[2] - alt))
                stand['gedreht'] = [welt.pose[2], summe + abs(d)]
                if summe + abs(d) >= 2 * math.pi:
                    stand['gedreht'] = None
                    stand['ziel'] += 1
                else:
                    w = W_RADS
            else:
                dx, dy = ziel[0] - welt.pose[0], ziel[1] - welt.pose[1]
                if math.hypot(dx, dy) < 0.06:
                    stand['ziel'] += 1
                else:
                    fehler = math.atan2(dy, dx) - welt.pose[2]
                    fehler = math.atan2(math.sin(fehler), math.cos(fehler))
                    if abs(fehler) > 0.08:
                        w = math.copysign(W_RADS, fehler)
                    else:
                        v, w = V_MS, max(-W_RADS, min(W_RADS, 2.0 * fehler))
            if stand['ziel'] >= len(RUNDE):
                stand['fertig'] = True
                (ordner / 'welt_fertig.json').write_text(json.dumps({
                    'kollision': bool(welt.collision),
                    'kleinster_abstand_m': float(welt.minimum_clearance),
                    'weg_m': float(welt.travel),
                    'dauer_s': time.monotonic() - stand['beginn']}))
        m = Joy()
        m.header.stamp = joy.get_clock().now().to_msg()
        m.axes = [0.0] * 8
        m.axes[7], m.axes[6] = v / V_MS, w / W_RADS
        m.buttons = [0] * 13
        joy_pub.publish(m)                      # 20 Hz wie autorepeat_rate

    antrieb.create_timer(0.02, schritt)
    antrieb.create_timer(0.1, scan)
    joy.create_timer(0.05, fahren)
    kreisel.create_timer(0.5, kreisel_melden)
    knoten = (antrieb, joy, teleop, kreisel)
    ausfuehrer = SingleThreadedExecutor()
    for k in knoten:
        ausfuehrer.add_node(k)
    try:
        ausfuehrer.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        ausfuehrer.shutdown()
        for k in knoten:
            k.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


# ---------------------------------------------------------------------------
#  Ablauf der Probe
# ---------------------------------------------------------------------------

class Sitzung:
    """Die Prozesse der gespielten Kartiersitzung; Ende mit genau einem SIGINT je Prozess."""

    def __init__(self, ordner: Path, umgebung: dict):
        self.ordner, self.umgebung, self.prozesse = ordner, umgebung, []

    def starte(self, name, befehl):
        protokoll = (self.ordner / f'{name}.log').open('w')
        self.prozesse.append((name, protokoll, subprocess.Popen(
            befehl, env=self.umgebung, stdout=protokoll, stderr=subprocess.STDOUT)))

    def beenden(self) -> list[str]:
        haengt = []
        for name, protokoll, prozess in reversed(self.prozesse):
            if prozess.poll() is None:
                prozess.send_signal(signal.SIGINT)
                try:
                    prozess.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    haengt.append(f'{name} (PID {prozess.pid})')
            protokoll.close()
        return haengt


def _programm(paket, name):
    from ament_index_python.packages import get_package_prefix
    return str(Path(get_package_prefix(paket)) / 'lib' / paket / name)


def _lebenszyklus(umgebung):
    """Jazzy: slam_toolbox ist ein Lebenszyklus-Knoten (configure, activate); Humble nicht."""
    import rclpy
    from lifecycle_msgs.srv import ChangeState
    knoten = rclpy.create_node('kartiersitzung_probe_lebenszyklus')
    try:
        dienst = knoten.create_client(ChangeState, '/slam_toolbox/change_state')
        warten = 20.0 if umgebung.get('ROS_DISTRO') != 'humble' else 3.0
        if not dienst.wait_for_service(timeout_sec=warten):
            return 'ohne Lebenszyklus'
        for uebergang in (1, 3):
            anfrage = ChangeState.Request()
            anfrage.transition.id = uebergang
            zukunft = dienst.call_async(anfrage)
            rclpy.spin_until_future_complete(knoten, zukunft, timeout_sec=20.0)
            if not zukunft.done() or not zukunft.result().success:
                raise ProbeFehler(f'slam_toolbox lehnt Übergang {uebergang} ab')
        return 'Lebenszyklus configure/activate'
    finally:
        knoten.destroy_node()


def _werkzeug(argumente, umgebung, sekunden=90) -> tuple[int, str]:
    """kartiersitzung.py aufrufen; zurück kommt nur seine Ausgabe (ohne ROS-Warnungen)."""
    lauf = subprocess.run([sys.executable, str(WERKZEUG), *argumente], env=umgebung,
                          capture_output=True, text=True, timeout=sekunden)
    text = lauf.stdout.strip()
    if not text:
        fehler = [z for z in lauf.stderr.splitlines() if not z.startswith('[WARN]')]
        text = '\n'.join(fehler[-5:]) or f'(keine Ausgabe, Rückgabe {lauf.returncode})'
    return lauf.returncode, text


def _warte(bedingung, sekunden, was):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        wert = bedingung()
        if wert:
            return wert
        time.sleep(0.2)
    raise ProbeFehler(f'Zeit abgelaufen: {was}')


def _beenden_zaehlen(ordner: Path, namen) -> tuple[int, int]:
    """SIGTERM- und SIGKILL-Nachhilfe der Starts in den Protokollen."""
    from karte_ansehen_probe import _eskalationen
    return (sum(_eskalationen(ordner / f'{n}.log') for n in namen),
            sum(_eskalationen(ordner / f'{n}.log', 'SIGKILL') for n in namen))


def kartieren(ordner: Path, umgebung: dict, zeilen: list) -> str:
    """Sitzung, Zustand, Runde, Speichern, Beenden. Gibt NAME/VERSION zurück."""
    from karte_ansehen_probe import LAUNCH_STARTER
    code, text = _werkzeug(['--vor-start', '--sekunden', '3'], umgebung)
    zeilen.append('Vor dem Start: ' + text.splitlines()[-1])
    if code != 0:
        raise ProbeFehler('vor dem Start ist das Netz der Probe nicht frei')
    sitzung = Sitzung(ordner, umgebung)
    unterwegs = None
    try:
        sitzung.starte('scan_vereinheitlichen',
                       [_programm('amadeus_lidar_bringup', 'scan_vereinheitlichen')])
        sitzung.starte('slam_toolbox', [
            _programm('slam_toolbox', 'async_slam_toolbox_node'), '--ros-args',
            '-r', '__node:=slam_toolbox', '--params-file', str(BASIS),
            '--params-file', str(EINSTELLUNG), '-p', 'scan_topic:=/scan_normiert'])
        sitzung.starte('app_dienste', [sys.executable, '-c', LAUNCH_STARTER, str(APP_DIENSTE),
                                       'rosbridge:=false'])
        zeilen.append(f'Sitzung gestartet (slam_toolbox: {_lebenszyklus(umgebung)})')
        # Geräte zuletzt: Der gespielte Kreisel misst ab jetzt KREISEL_S lang
        sitzung.starte('welt', [sys.executable, str(Path(__file__).resolve()), '--welt',
                                str(ordner)])
        code, text = _werkzeug(['--zustand', '--mit-antrieb', '--sekunden', '2'], umgebung)
        zeilen.append('Zustand früh: ' + text.splitlines()[-1])
        if code == 0 or 'Kreisel noch nicht bereit' not in text:
            raise ProbeFehler('Zustand meldet nicht „Kreisel noch nicht bereit“, solange der '
                              'gespielte Kreisel misst')
        code, text = _werkzeug(['--vor-start', '--sekunden', '3'], umgebung)
        zeilen.append('Vor-Start-Prüfung während der Sitzung: ' + text.splitlines()[-1])
        if code != 2:
            raise ProbeFehler('die Prüfung vor dem Start erkennt die laufende Sitzung nicht')
        ende = time.monotonic() + 90
        while True:
            code, text = _werkzeug(['--zustand', '--mit-antrieb', '--sekunden', '5'], umgebung)
            if code == 0 or time.monotonic() > ende:
                break
        zeilen += ['Zustand: ' + z for z in text.splitlines()]
        if code != 0:
            raise ProbeFehler('Zustand vor der Fahrt nicht BEREIT')
        (ordner / 'los').write_text('')
        _warte(lambda: (ordner / 'welt_fertig.json').exists(), 420, 'Runde gefahren')
        runde = json.loads((ordner / 'welt_fertig.json').read_text())
        zeilen.append(f'Runde: {runde["weg_m"]:.1f} m in {runde["dauer_s"]:.0f} s, kleinster '
                      f'Abstand {runde["kleinster_abstand_m"]:.2f} m'
                      + (', KOLLISION' if runde['kollision'] else ''))
        if runde['kollision']:
            raise ProbeFehler('die Runde der Probe stößt an (Fehler der Probe)')
        time.sleep(4.0)                        # letzte Kartenaktualisierung abwarten
        code, text = _werkzeug(['--speichern', '--name', 'wohnung'], umgebung)
        zeilen += ['Speichern: ' + z for z in text.splitlines()]
        treffer = re.search(r'^GESPEICHERT (\S+/\S+)$', text, re.M)
        if code != 0 or not treffer:
            raise ProbeFehler('Speichern fehlgeschlagen')
        if 'gerade gezeigt' not in text:
            raise ProbeFehler('gespeicherte Fassung ist nicht die gezeigte Karte')
        return treffer.group(1)
    except BaseException as fehler:
        unterwegs = fehler
        raise
    finally:
        haengt = sitzung.beenden()
        rest = pruefen.laufende()
        sigterm, sigkill = _beenden_zaehlen(ordner, ('app_dienste',))
        text = None
        if haengt:
            text = 'reagiert nicht auf SIGINT (kein weiteres Signal gesendet): ' + ', '.join(haengt)
        elif rest:
            text = 'nach dem Beenden laufen noch: ' + '; '.join(rest)
        elif sigkill:
            text = f'der Start der App-Dienste musste {sigkill} Knoten per SIGKILL beenden'
        if text and unterwegs is None:
            raise ProbeFehler(text)
        zeilen.append(('Außerdem: ' + text) if text else
                      'Sitzung beendet mit je einem SIGINT, nichts übrig (SIGTERM-Nachhilfe '
                      f'des Starts: {sigterm})')


def bereitstellen(auswahl: str, kartenspeicher: Path, raumspeicher: Path, umgebung: dict,
                  ordner: Path, zeilen: list) -> None:
    import karte_ansehen_probe as teil_a
    vor = pruefen.pruefe(auswahl, kartenspeicher, raumspeicher)
    zeilen += ['Vorprüfung: ' + z for z in vor[:-1]]
    fassung = pruefen.waehle(auswahl, kartenspeicher)
    erwartet = fassung.fingerabdruck
    v = vergleiche(fassung.ordner)
    zeilen.append(f'Vergleich mit der gespielten Wohnung: {v["belegt"]} belegte Zellen, davon '
                  f'{v["wandnah"] * 100:.1f} % höchstens 2,5 Zellen von einer Wand/einem Möbel; '
                  f'Abdeckung der Räume {v["abdeckung"] * 100:.1f} %; Tür '
                  + ('frei' if v['tuer_frei'] else 'NICHT frei'))
    if abs(v['raster'] - pruefen.als_float32(0.03)) > 1e-6:
        raise ProbeFehler(f'Raster {v["raster"]} statt 3 cm')
    if v['wandnah'] < 0.9 or v['abdeckung'] < 0.8 or not v['tuer_frei']:
        raise ProbeFehler('die Karte gleicht der gespielten Wohnung nicht genug')

    def lauf(beob):
        beob.warte(lambda: beob.zusammenfassung().get('fingerprint'), 40,
                   'Kartenspeicher meldet eine Karte')
        beob.warte(lambda: beob.karte is not None, 10, '/map empfangen')
        gemeldet = beob.zusammenfassung()['fingerprint']
        eigen = beob.veroeffentlichter_abdruck()
        zeilen.append(f'Karte ansehen: gespeichert {erwartet[:12]}, Kartenspeicher sieht '
                      f'{gemeldet[:12]}, aus /map berechnet {eigen[:12]}')
        if not gemeldet == eigen == erwartet:
            raise ProbeFehler('Fingerabdruck nach dem Bereitstellen weicht ab')
        if not beob.semantik().get('editable'):
            beob.warte(lambda: beob.karten_antworten.get('probe-liste'), 20,
                       'Liste des Kartenspeichers',
                       lambda: beob.sende(beob.karten_befehl,
                                          {'command': 'list', 'name': fassung.name,
                                           'request_id': 'probe-liste'}))
        sem = beob.warte(lambda: beob.semantik() if beob.semantik().get('editable') and (
            beob.semantik().get('map_ref') or {}).get('fingerprint') == erwartet else None,
            20, 'Raumspeicher bindet die Karte')
        befehl = teil_a._upsert(erwartet, sem.get('revision'), 1)
        beob.warte(lambda: any(r.get('name') == 'Probe' for r in beob.semantik().get(
            'rooms') or []), 20, 'Raum angelegt', lambda: beob.sende(beob.raum_befehl, befehl))
        zeilen.append('Karte ansehen: Raumspeicher bindet die neue Karte, Raum angelegt '
                      f'(Revision {beob.semantik().get("revision")})')

    teil_a._lauf(fassung.karte, umgebung, ordner / 'karte_ansehen.log', lauf)
    zeilen.append('Karte ansehen beendet mit einem SIGINT, nichts übrig (SIGTERM-Nachhilfe '
                  f'des Starts: {_beenden_zaehlen(ordner, ("karte_ansehen",))[0]})')


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == '--welt':
        return welt_prozess(Path(argv[1]))
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
        import launch  # noqa: F401
        import numpy  # noqa: F401
        import rclpy
    except ImportError as fehler:
        print(f'ABBRUCH: ROS-Umgebung oder numpy fehlt ({fehler}).')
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

    ordner = Path(tempfile.mkdtemp(prefix='kartiersitzung_probe_'))
    heim = ordner / 'heim'
    kartenspeicher = heim / '.local/share/amadeus/maps'
    raumspeicher = heim / '.local/share/amadeus/semantic_maps'
    kartenspeicher.mkdir(parents=True)
    domaene = str(random.SystemRandom().randint(215, 232))
    umgebung = dict(os.environ, HOME=str(heim), ROS_DOMAIN_ID=domaene,
                    ROS_LOCALHOST_ONLY='1', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                    PYTHONUNBUFFERED='1')
    umgebung.pop('CYCLONEDDS_URI', None)
    for schluessel in ('ROS_DOMAIN_ID', 'ROS_LOCALHOST_ONLY', 'ROS_AUTOMATIC_DISCOVERY_RANGE'):
        os.environ[schluessel] = umgebung[schluessel]
    os.environ.pop('CYCLONEDDS_URI', None)

    zeilen = [f'Probe in {ordner} (Domäne {domaene}, nur lokal, ohne App, ohne Antrieb, '
              'gespielte Geräte)']
    rclpy.init()
    ergebnis = 0
    try:
        auswahl = kartieren(ordner, umgebung, zeilen)
        bereitstellen(auswahl, kartenspeicher, raumspeicher, umgebung, ordner, zeilen)
        zeilen.append('ERGEBNIS: wie erwartet')
    except (ProbeFehler, pruefen.Abbruch, subprocess.TimeoutExpired) as fehler:
        zeilen.append(f'ERGEBNIS: Abweichung – {fehler} (Protokolle in {ordner})')
        ergebnis = 1
    except Exception as fehler:  # noqa: BLE001 - Probe meldet jeden Fehler lesbar
        zeilen.append(f'ERGEBNIS: Abweichung – {type(fehler).__name__}: {fehler} '
                      f'(Protokolle in {ordner})')
        ergebnis = 1
    finally:
        rclpy.shutdown()
    print('\n'.join(zeilen))
    if ergebnis == 0 and '--behalten' not in argv:
        shutil.rmtree(ordner, ignore_errors=True)
    return ergebnis


if __name__ == '__main__':
    sys.exit(main())

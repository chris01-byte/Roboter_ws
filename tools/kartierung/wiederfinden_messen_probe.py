#!/usr/bin/env python3
"""Probe von „Wiederfinden messen“ (Stufe K-6a) ohne Roboter und ohne echte Daten.

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md).
Läuft abgeschirmt wie karte_ansehen_probe.py: eigenes temporäres
Heimatverzeichnis, eigene ROS-Domäne nur lokal, ohne App, ohne Antrieb.

Echt sind: Kartenspeicher (speichern der gespielten Wohnung), „Karte ansehen“
(karte_ansehen.launch.py mit echtem Kartenserver, Kartenspeicher und
Raumspeicher), das Anlegen von Räumen und tools/kartierung/wiederfinden_messen.py.
Gespielt sind die Wohnung (zwei Räume, Tür, Möbel; 3 cm) und der Laser: Ein
eigener Prozess veröffentlicht /scan_normiert aus einem festen Standort und
den statischen TF base_link -> laser_frame (90° gedreht wie am Roboter).

Erwartet: Am Standort im Bad meldet das Werkzeug „EINDEUTIG, Raum laut Karte:
Bad“ (Rückgabe 0); mit der falschen Angabe „Wohnzimmer“ NICHT EINDEUTIG
(Rückgabe 1); die Fahrziele werden geprüft (eines eng, eines fehlt); in keiner
Ausgabe stehen Koordinaten; der Start endet mit einem SIGINT, nichts übrig.

Aufruf (ROS-Umgebung mit robot_map_manager und semantic_map_manager geladen):
    python3 tools/kartierung/wiederfinden_messen_probe.py
Rückgabe 0 = wie erwartet, 1 = Abweichung, 2 = es läuft schon etwas,
3 = Umgebung fehlt.
"""
from __future__ import annotations

import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'src' / 'amadeus_map_identity', REPO / 'src' / 'robot_map_manager'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402
import karte_ansehen_probe as ansehprobe  # noqa: E402

AUFLOESUNG = 0.03
LASER_GIER = math.pi / 2               # wie stl27l.launch.py (tf_yaw 1.5708)
STRAHLEN = 2160
# Standort der gespielten Messung (im kleinen Raum „Bad“)
STANDORT = (5.6, 1.3, -2.0)


def gespielte_wohnung(moebel_im_kleinen_raum: bool = True) -> np.ndarray:
    """Zwei unterschiedlich große Räume mit Tür und Möbeln (asymmetrisch); 3 cm."""
    breite, hoehe = int(7.2 / AUFLOESUNG), int(4.2 / AUFLOESUNG)
    g = np.full((hoehe, breite), -1, dtype=np.int16)

    def zelle(x, y):
        return int(y / AUFLOESUNG), int(x / AUFLOESUNG)

    for (x0, y0, x1, y1) in ((0.1, 0.1, 4.0, 4.0), (4.1, 0.1, 7.0, 2.6)):
        r0, c0 = zelle(x0, y0)
        r1, c1 = zelle(x1, y1)
        g[r0:r1, c0:c1] = 0
    waende = [(0.0, 0.0, 7.1, 0.1), (0.0, 0.0, 0.1, 4.1), (0.0, 4.0, 4.1, 4.1),
              (4.0, 2.6, 4.1, 4.1), (4.0, 0.0, 4.1, 1.0), (4.0, 1.9, 4.1, 2.7),
              (4.0, 2.6, 7.1, 2.7), (7.0, 0.0, 7.1, 2.7),
              (1.0, 3.0, 2.2, 3.4)]                          # Möbel im großen Raum
    if moebel_im_kleinen_raum:
        waende.append((6.3, 1.9, 6.9, 2.5))                  # bricht dessen Symmetrie
    for (x0, y0, x1, y1) in waende:
        r0, c0 = zelle(x0, y0)
        r1, c1 = zelle(x1, y1)
        g[r0:r1 + 1, c0:c1 + 1] = 100
    return g


def gespielter_scan(grid: np.ndarray, x: float, y: float, gier: float,
                    strahlen: int = STRAHLEN, reichweite: float = 12.0):
    """Entfernungen je Strahl im Laserrahmen (Laser mittig, um LASER_GIER gedreht)."""
    inkrement = 2 * math.pi / strahlen
    winkel = gier + LASER_GIER + (-math.pi + np.arange(strahlen) * inkrement)
    ranges = np.full(strahlen, np.inf)
    offen = np.ones(strahlen, dtype=bool)
    for schritt in np.arange(0.05, reichweite, AUFLOESUNG / 2):
        px = x + schritt * np.cos(winkel)
        py = y + schritt * np.sin(winkel)
        r = np.floor(py / AUFLOESUNG).astype(int)
        c = np.floor(px / AUFLOESUNG).astype(int)
        drin = (r >= 0) & (r < grid.shape[0]) & (c >= 0) & (c < grid.shape[1])
        offen &= drin
        treffer = np.zeros(strahlen, dtype=bool)
        treffer[drin] = grid[r[drin], c[drin]] >= 65
        neu = offen & treffer
        ranges[neu] = schritt
        offen &= ~treffer
        if not offen.any():
            break
    return ranges, -math.pi, inkrement


def laser_spielen(x: float, y: float, gier: float) -> int:
    """Eigener Prozess: /scan_normiert (10/s) und TF base_link -> laser_frame."""
    import rclpy
    from geometry_msgs.msg import TransformStamped
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    from tf2_ros import StaticTransformBroadcaster

    ranges, amin, inc = gespielter_scan(gespielte_wohnung(), x, y, gier)
    rclpy.init()
    knoten = rclpy.create_node('wiederfinden_probe_laser')
    tf = StaticTransformBroadcaster(knoten)
    t = TransformStamped()
    t.header.stamp = knoten.get_clock().now().to_msg()
    t.header.frame_id, t.child_frame_id = 'base_link', 'laser_frame'
    t.transform.rotation.z = math.sin(LASER_GIER / 2)
    t.transform.rotation.w = math.cos(LASER_GIER / 2)
    tf.sendTransform(t)
    kanal = knoten.create_publisher(LaserScan, '/scan_normiert', qos_profile_sensor_data)

    def senden():
        m = LaserScan()
        m.header.stamp = knoten.get_clock().now().to_msg()
        m.header.frame_id = 'laser_frame'
        m.angle_min, m.angle_increment = float(amin), float(inc)
        m.angle_max = float(amin + inc * (len(ranges) - 1))
        m.range_min, m.range_max = 0.05, 25.0
        m.ranges = [float(v) for v in ranges]
        kanal.publish(m)

    knoten.create_timer(0.1, senden)
    eltern = os.getppid()
    try:
        while rclpy.ok() and os.getppid() == eltern:      # Probe weg: nicht verwaist weiter
            rclpy.spin_once(knoten, timeout_sec=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


def speichere(kartenspeicher: Path):
    from robot_map_manager.map_core import MapOrigin, MapRepository, MapSnapshot
    g = gespielte_wohnung()
    karte = MapSnapshot.from_values(
        width=g.shape[1], height=g.shape[0], resolution=pruefen.als_float32(AUFLOESUNG),
        frame_id='map', origin=MapOrigin(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0),
        cells=[int(v) for v in g.ravel()])
    gespeichert = MapRepository(kartenspeicher, default_name='wohnung').save(
        karte, now=datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc))
    return gespeichert, karte.fingerprint


def raum(nummer, name, x0, y0, x1, y1, ziel):
    return {'id': f'probe-{nummer}', 'name': name, 'color': '#31A8FF',
            'polygon': [{'x': x0, 'y': y0}, {'x': x1, 'y': y0}, {'x': x1, 'y': y1},
                        {'x': x0, 'y': y1}],
            **({'navigation_goal': ziel} if ziel else {})}


def werkzeug(umgebung: dict, *argumente) -> tuple[int, str]:
    lauf = subprocess.run([sys.executable, str(HIER / 'wiederfinden_messen.py'), *argumente],
                          env=umgebung, capture_output=True, text=True, timeout=180)
    return lauf.returncode, lauf.stdout.strip()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 4 and argv[0] == '--laser':
        return laser_spielen(float(argv[1]), float(argv[2]), float(argv[3]))
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
        import rclpy
    except ImportError as fehler:
        print(f'ABBRUCH: ROS-Umgebung nicht geladen ({fehler}).')
        return 3
    for paket in ansehprobe.PAKETE:
        try:
            get_package_prefix(paket)
        except PackageNotFoundError:
            print(f'ABBRUCH: Paket {paket} fehlt in der geladenen Umgebung.')
            return 3
    andere = pruefen.laufende()
    if andere:
        print('ABBRUCH: es läuft schon etwas:\n  ' + '\n  '.join(andere))
        return 2

    ordner = Path(tempfile.mkdtemp(prefix='wiederfinden_probe_'))
    heim = ordner / 'heim'
    kartenspeicher = heim / '.local/share/amadeus/maps'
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
              'gespielte Wohnung und gespielter Laser)']
    gespeichert, abdruck = speichere(kartenspeicher)
    karte = kartenspeicher / 'wohnung' / gespeichert.version / 'map.yaml'
    rclpy.init()
    laser = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--laser',
                              *(str(v) for v in STANDORT)], env=umgebung,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ergebnis = 0
    ausgaben = []
    try:
        def arbeit(beob):
            beob.warte(lambda: beob.zusammenfassung().get('fingerprint') == abdruck, 40,
                       'Kartenspeicher meldet die Karte')
            if not beob.semantik().get('editable'):
                beob.warte(lambda: beob.karten_antworten.get('probe-liste'), 20,
                           'Liste des Kartenspeichers',
                           lambda: beob.sende(beob.karten_befehl,
                                              {'command': 'list', 'name': 'wohnung',
                                               'request_id': 'probe-liste'}))
            for nummer, r in enumerate((
                    raum(1, 'Wohnzimmer', 0.1, 0.1, 4.0, 4.0, {'x': 2.45, 'y': 1.5, 'yaw': 0.0}),
                    raum(2, 'Bad', 4.1, 0.1, 7.0, 2.6, {'x': 6.95, 'y': 1.3, 'yaw': 0.0}),
                    raum(3, 'Flur', 4.2, 2.8, 7.0, 4.1, None)), 1):
                sem = beob.warte(lambda: beob.semantik() if beob.semantik().get('editable')
                                 else None, 20, 'Raumspeicher bindet die Karte')
                befehl = {'command': 'upsert_room', 'request_id': f'probe-raum-{nummer}',
                          'map_fingerprint': abdruck, 'base_revision': sem.get('revision'),
                          'room': r}
                beob.warte(lambda n=r['name']: any(x.get('name') == n for x in
                                                   beob.semantik().get('rooms') or []),
                           20, f'Raum „{r["name"]}“ angelegt',
                           lambda b=befehl: beob.sende(beob.raum_befehl, b))
            zeilen.append('Drei Räume angelegt (Wohnzimmer, Bad, Flur ohne Fahrziel)')
            for name, argumente, erwartet_code, erwartet_text in (
                    ('Bad', ('--raum', 'Bad'), 0, 'ERGEBNIS: EINDEUTIG, Raum laut Karte: Bad'),
                    ('falsch', ('--raum', 'Wohnzimmer'), 1, 'anderer Raum als genannt'),
                    ('Fahrziele', ('--fahrziele',), 0, 'Flur: kein Fahrziel')):
                code, text = werkzeug(umgebung, *argumente)
                ausgaben.append(text)
                letzte = [z for z in text.splitlines() if z.strip()]
                zeilen.append(f'Werkzeug ({name}): Rückgabe {code}; '
                              + ' | '.join(letzte[-3:] if name != 'Fahrziele' else letzte[1:]))
                if code != erwartet_code or erwartet_text not in text:
                    raise ansehprobe.ProbeFehler(f'Werkzeug ({name}) nicht wie erwartet')
            if 'ENG' not in ausgaben[-1]:
                raise ansehprobe.ProbeFehler('das enge Fahrziel im Bad wurde nicht gemeldet')

        ansehprobe._lauf(karte, umgebung, ordner / 'ansehen.log', arbeit)
        zeilen.append('Karte ansehen beendet mit einem SIGINT, nichts übrig (SIGTERM-Nachhilfe '
                      f'des Starts: {ansehprobe._eskalationen(ordner / "ansehen.log")})')
        zeilen.append('ERGEBNIS: wie erwartet')
    except (ansehprobe.ProbeFehler, pruefen.Abbruch) as fehler:
        zeilen.append(f'ERGEBNIS: Abweichung – {fehler} (Protokolle in {ordner})')
        ergebnis = 1
    finally:
        if laser.poll() is None:
            laser.send_signal(2)
            try:
                laser.wait(timeout=10)
            except subprocess.TimeoutExpired:
                zeilen.append(f'gespielter Laser (PID {laser.pid}) reagiert nicht auf SIGINT')
                ergebnis = 1
        rclpy.shutdown()
    print('\n'.join(zeilen))
    if ergebnis == 0:
        shutil.rmtree(ordner, ignore_errors=True)
    return ergebnis


if __name__ == '__main__':
    sys.exit(main())

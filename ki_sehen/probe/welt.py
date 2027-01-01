#!/usr/bin/env python3
"""Nachgestellte Fahrsoftware für die Probe S-3b (braucht ROS 2).

Meldet, was der Sucher für einen Fund auf der Karte braucht, wie die echte
Software: den Standort (``/localization/status_json``), die Räume aus der App
(``/semantic_map/status_json``) und TF von der Karte bis zur Kamera. Liest
dieselbe Datei wie ``kamera.py``, dort steht, wo Amadeus wirklich steht::

    python3 ki_sehen/probe/welt.py szene.json

    {"szene": "tisch", "abstand": 1.8, "marke": 0, "schraeg_grad": -7,
     "richtung_grad": 25, "neigung_grad": 18, "roll_grad": 2.09, "massstab": 1.036,
     "bereit": true, "standort_fehler": [0.05, -0.03, 1.5]}

``standort_fehler`` ist, wie weit sich die Fahrsoftware irrt (vorwärts, links in
m, Grad), ``bereit`` false heißt: Sie findet ihren Standort nicht eindeutig.
``"fahrt": "Labor"`` meldet eine laufende Raumfahrt dorthin
(``/mission_manager/status_json``); fällt es weg, ist sie angekommen.
Der Tisch steht im „Labor“, daneben liegt der „Flur“.
"""
import json
import math
import sys
import time
from pathlib import Path

TISCH_AUF_KARTE = (3.0, 5.0, math.radians(130))         # Tischkante auf der Karte, absichtlich verdreht
RAEUME = (('labor', 'Labor', ((-4, -2), (0.6, -2), (0.6, 2), (-4, 2))),       # im Rahmen des Tisches, ihn selbst nur halb
          ('flur', 'Flur', ((-4, 2), (0.6, 2), (0.6, 5), (-4, 5))))
KARTE = 'probe' * 12 + 'abcd'
KAMERA_UEBER_BASE = 1.25


def verketten(a, b):
    """Lage b im Rahmen a -> Lage im Rahmen von a; jeweils (x, y, Drehung)."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2]


def roboter_am_tisch(s, front_x):
    """Lage von base_link im Rahmen des Tisches, aus den Angaben von ``kamera.szene``."""
    r, d = math.radians(s.get('richtung_grad', 0)), math.radians(s.get('schraeg_grad', 0))
    return (-s['abstand'] * math.cos(r) - front_x * math.cos(d), -s['abstand'] * math.sin(r) - front_x * math.sin(d), d)


def tasse_auf_karte(marke, abstand_marken, radius):
    return verketten(TISCH_AUF_KARTE, (radius, marke * abstand_marken, 0.0))[:2]


def raeume_status():
    ecken = {k: [dict(zip('xy', verketten(TISCH_AUF_KARTE, (x, y, 0.0)))) for x, y in e] for k, _, e in RAEUME}
    return json.dumps({'ok': True, 'semantic_map': {
        'map_ref': {'name': 'probe', 'version': '1', 'fingerprint': KARTE},
        'rooms': [{'id': k, 'name': n, 'polygon': ecken[k]} for k, n, _ in RAEUME]}})


def main():
    import rclpy
    from geometry_msgs.msg import TransformStamped
    from rclpy.duration import Duration
    from rclpy.executors import ExternalShutdownException
    from rclpy.qos import QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy
    from std_msgs.msg import String
    from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from kamera import FRONT_X, KAMERA_X

    rclpy.init()
    knoten, datei = rclpy.create_node('welt_probe'), Path(sys.argv[1])
    fest = QoSProfile(depth=1, reliability=QoSReliabilityPolicy.RELIABLE, durability=QoSDurabilityPolicy.TRANSIENT_LOCAL)
    standort, raeume, mission = (knoten.create_publisher(String, t, fest) for t in (
        '/localization/status_json', '/semantic_map/status_json', '/mission_manager/status_json'))
    tf, tf_fest = TransformBroadcaster(knoten), StaticTransformBroadcaster(knoten)

    def lage(von, nach, x=0.0, y=0.0, z=0.0, roll=0.0, nick=0.0, gier=0.0, voraus_s=0.0):
        m = TransformStamped()
        m.header.frame_id, m.child_frame_id = von, nach
        m.header.stamp = (knoten.get_clock().now() + Duration(seconds=voraus_s)).to_msg()
        m.transform.translation.x, m.transform.translation.y, m.transform.translation.z = float(x), float(y), float(z)
        (cr, sr), (cn, sn), (cg, sg) = ((math.cos(w / 2), math.sin(w / 2)) for w in (roll, nick, gier))
        q = m.transform.rotation
        q.x, q.y = sr * cn * cg - cr * sn * sg, cr * sn * cg + sr * cn * sg
        q.z, q.w = cr * cn * sg - sr * sn * cg, cr * cn * cg + sr * sn * sg
        return m

    tf_fest.sendTransform([
        lage('base_link', 'oak', KAMERA_X, 0.0, KAMERA_UEBER_BASE, 0.0365, 0.3142),
        lage('oak', 'oak_rgb_camera_optical_frame', roll=-math.pi / 2, gier=-math.pi / 2)])

    def takt():
        s = json.loads(datei.read_text(encoding='utf-8') or '{}')
        if not s:
            return
        wahr = verketten(TISCH_AUF_KARTE, roboter_am_tisch(s, FRONT_X))
        dx, dy, grad = s.get('standort_fehler', (0.0, 0.0, 0.0))
        x, y, w = verketten(wahr, (dx, dy, math.radians(grad)))
        # AMCL datiert seine Lage eine Sekunde voraus (gemessen mit dem echten Fahrkern in der Simulation).
        tf.sendTransform([lage('map', 'odom', 0.3, -0.2, voraus_s=1.0), lage('odom', 'base_link', x - 0.3, y + 0.2, gier=w)])
        takt.nr += 1
        if takt.nr % 4 == 0:
            bereit = s.get('bereit', True)
            standort.publish(String(data=json.dumps({'time': time.time(), 'ready': bereit, 'map_fingerprint': KARTE if bereit else None,
                                                     'reasons': [] if bereit else ['Stelle nicht eindeutig']})))
            takt.raum, zustand = s.get('fahrt') or takt.raum, 'running' if s.get('fahrt') else 'success' if takt.raum else 'idle'
            mission.publish(String(data=json.dumps({'state': zustand, 'message': 'Raumziel erreicht.' if zustand == 'success' else '', 'active_command':
                                                    {'type': 'go_to_room', 'room': takt.raum} if takt.raum else {}})))
        if takt.nr % 40 == 0:
            raeume.publish(String(data=raeume_status()))
    takt.nr, takt.raum = 0, None
    raeume.publish(String(data=raeume_status()))
    knoten.create_timer(0.05, takt)
    try:
        rclpy.spin(knoten)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except Exception:
        if rclpy.ok():                                      # sonst traf das Beenden mitten ins Senden
            raise


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main()

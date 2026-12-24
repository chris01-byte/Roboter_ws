#!/usr/bin/env python3
"""Nachgestellte Mastkamera für eine Probe ohne Roboter (braucht ROS 2, numpy).

Sendet rohe Bilder unter denselben Namen wie der Treiber der OAK. Alles
dahinter (Bildweitergabe, Sucher, Werkzeuge) ist die echte Software. Die Szene
ist erfunden: Boden, Wand, ein Tisch, darauf ein roter Zylinder als Tasse. Die
Tiefe rauscht wie bei der OAK und hat Lücken.

    python3 ki_sehen/probe/kamera.py szene.json

Die Datei wird laufend neu gelesen, so lässt sich umstellen, während alles
läuft::

    {"szene": "tisch", "abstand": 1.52, "marke": 0,
     "schraeg_grad": -7, "richtung_grad": 4, "neigung_grad": 20.6}

``szene`` ist „boden“ (Neigung messen) oder „tisch“ (Ort prüfen), ``abstand``
das Maß auf dem Boden wie in S-2, ``marke`` 1, 0, -1 oder null (keine Tasse),
``neigung_grad`` die wahre Neigung der Kamera. Welche Neigung die Software
annimmt, bestimmt dagegen die TF von base_link zur Kamera. Ablauf: README,
„Probe ohne Roboter“.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

BREITE, HOEHE = 640, 360
FX = BREITE / 2 / math.tan(math.radians(69) / 2)     # OAK-D-S2, 69° in der Breite
CX, CY = BREITE / 2 - 0.5, HOEHE / 2 - 0.5
KAMERA_X, KAMERA_HOEHE, FRONT_X = 0.15, 1.34, 0.27   # wie Amadeus (oak.launch.py, URDF)
TISCH, PLATTE, RADIUS, TASSE, MARKEN = 0.75, 0.03, 0.0425, 0.095, 0.30
RAUSCHEN_PX, LUECKEN = 0.2, 0.08


def szene(s):
    """(Tiefe in m entlang der Blickachse, BGR-Bild). Tischkante bei x = 0, Tisch in +x."""
    neigung, dreh = math.radians(s['neigung_grad']), math.radians(s.get('schraeg_grad', 0))
    richtung, abstand = math.radians(s.get('richtung_grad', 0)), s.get('abstand', 3.0)
    vor_achse = FRONT_X - KAMERA_X
    kx = -abstand * math.cos(richtung) - vor_achse * math.cos(dreh)
    ky = -abstand * math.sin(richtung) - vor_achse * math.sin(dreh)
    v, u = np.mgrid[0:HOEHE, 0:BREITE]
    rechts, unten = (u - CX) / FX, (v - CY) / FX
    vorn = math.cos(neigung) - unten * math.sin(neigung)
    hoch = -math.sin(neigung) - unten * math.cos(neigung)
    dx = vorn * math.cos(dreh) + rechts * math.sin(dreh)
    dy = vorn * math.sin(dreh) - rechts * math.cos(dreh)
    tiefe, farbe = np.full((HOEHE, BREITE), np.inf), np.zeros((HOEHE, BREITE, 3), np.uint8)

    def setze(t, wo, bgr):
        naeher = (t > 0) & wo & (t < tiefe)
        tiefe[naeher], farbe[naeher] = t[naeher], bgr

    with np.errstate(divide='ignore', invalid='ignore'):
        def ebene(z):
            t = (z - KAMERA_HOEHE) / hoch
            return t, kx + t * dx, ky + t * dy

        setze(ebene(0.0)[0], True, (120, 150, 170))
        setze(((kx + 5.5 if s['szene'] == 'boden' else 2.2) - kx) / dx, True, (200, 200, 195))
        if s['szene'] == 'tisch':
            t, x, y = ebene(TISCH)
            setze(t, (x >= 0) & (x <= 0.8) & (abs(y) <= 0.8), (150, 190, 215))
            t = -kx / dx
            z = KAMERA_HOEHE + t * hoch
            setze(t, (abs(ky + t * dy) <= 0.8) & (z <= TISCH) & (z >= TISCH - PLATTE), (110, 150, 180))
        if s['szene'] == 'tisch' and s.get('marke') is not None:
            ox, oy = kx - RADIUS, ky - MARKEN * s['marke']        # Vorderkante auf der Tischkante
            a, b, c = dx**2 + dy**2, 2 * (ox * dx + oy * dy), ox**2 + oy**2 - RADIUS**2
            t = (-b - np.sqrt(b * b - 4 * a * c)) / (2 * a)       # NaN neben der Tasse
            z = KAMERA_HOEHE + t * hoch
            setze(t, (z >= TISCH) & (z <= TISCH + TASSE), (30, 30, 210))
            t, x, y = ebene(TISCH + TASSE)
            setze(t, (x - RADIUS)**2 + (y - MARKEN * s['marke'])**2 <= RADIUS**2, (20, 20, 180))
    return np.where(np.isfinite(tiefe), tiefe, 0.0), farbe


def main():
    import rclpy
    from rclpy.duration import Duration
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import CameraInfo, Image

    class Kamera(Node):
        def __init__(self, datei):
            super().__init__('oak_probe')
            self.datei, self.text, self.zufall = Path(datei), None, np.random.default_rng(3)
            self.farbbild = self.create_publisher(Image, '/oak/rgb/image_raw', qos_profile_sensor_data)
            self.tiefenbild = self.create_publisher(Image, '/oak/stereo/image_raw', qos_profile_sensor_data)
            self.angaben = self.create_publisher(CameraInfo, '/oak/rgb/camera_info', qos_profile_sensor_data)
            self.create_timer(0.1, self.senden)

        def kopf(self, nachricht, stempel):
            nachricht.header.frame_id = 'oak_rgb_camera_optical_frame'
            nachricht.header.stamp = stempel.to_msg()
            nachricht.width, nachricht.height = BREITE, HOEHE
            return nachricht

        def bild(self, sender, feld, kodierung, bytes_je_punkt, stempel):
            m = self.kopf(Image(), stempel)
            m.encoding, m.step, m.data = kodierung, BREITE * bytes_je_punkt, feld.tobytes()
            sender.publish(m)

        def senden(self):
            text = self.datei.read_text(encoding='utf-8')
            if text and text != self.text:
                self.text = text
                self.tiefe, self.farbe = szene(json.loads(text))
                self.get_logger().info('Szene: ' + text.strip())
            z = self.tiefe + self.tiefe**2 / (880 * 0.075) * self.zufall.normal(0, RAUSCHEN_PX, self.tiefe.shape)
            z = np.where(self.zufall.random(z.shape) < LUECKEN, 0, z)
            jetzt = self.get_clock().now()
            angaben = self.kopf(CameraInfo(), jetzt)
            angaben.k = [FX, 0.0, CX, 0.0, FX, CY, 0.0, 0.0, 1.0]
            self.angaben.publish(angaben)
            self.bild(self.farbbild, self.farbe, 'bgr8', 3, jetzt)
            self.bild(self.tiefenbild, np.clip(z * 1000, 0, 65000).astype('<u2'), '16UC1', 2,
                      jetzt + Duration(nanoseconds=20_000_000))

    rclpy.init()
    knoten = Kamera(sys.argv[1])
    try:
        rclpy.spin(knoten)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main()

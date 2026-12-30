#!/usr/bin/env python3
"""Nachgestellte Mastkamera für eine Probe ohne Roboter (braucht ROS 2, numpy).

Sendet wie der Treiber der OAK mit ``kamera/oak_sehen.yaml``: roh und
verkleinert (JPEG, 16-Bit-PNG), jede Form nur, wenn jemand zuhört. Alles
dahinter (Sucher, Werkzeuge) ist die echte Software. Die Szene
ist erfunden: Boden, Wand, ein Tisch, darauf ein roter Zylinder als Tasse. Die
Tiefe rauscht wie bei der OAK und hat Lücken.

    python3 ki_sehen/probe/kamera.py szene.json

Die Datei wird laufend neu gelesen, so lässt sich umstellen, während alles
läuft::

    {"szene": "tisch", "abstand": 1.52, "marke": 0,
     "schraeg_grad": -7, "richtung_grad": 4, "neigung_grad": 20.6}

``szene`` ist „boden“ (Neigung messen, leerer Raum), „zimmer“ (dasselbe mit
Möbeln links und rechts) oder „tisch“ (Ort prüfen), ``abstand`` das Maß auf dem
Boden wie in S-2, ``marke`` 1, 0, -1 oder null (keine Tasse), ``neigung_grad``
und ``roll_grad`` die wahre Lage der Kamera (Rollen wie ``cam_roll``). Welche
Lage die Software annimmt, bestimmt dagegen die TF von base_link zur Kamera.

``"massstab": 1.036`` lässt die Kamera alles 3,6 % zu weit messen.
``"tiefe_aus": "rechts"`` stellt den Fehler vom 27.12.2026 nach: Das Tiefenbild
kommt aus Sicht der rechten Seitenkamera (``stereo.i_board_socket_id: 2``)
statt aus Sicht der Farbkamera. Ablauf: README, „Probe ohne Roboter“.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

BREITE, HOEHE = 640, 360
FX = 513.5                                           # OAK-D-S2, Farbkamera bei 640 × 360
RECHTS_FX, RECHTS_M = 392.3, 0.0375                  # rechte Seitenkamera: weiterer Blick, 3,75 cm daneben
CX, CY = BREITE / 2 - 0.5, HOEHE / 2 - 0.5
KAMERA_X, KAMERA_HOEHE, FRONT_X = 0.15, 1.34, 0.27   # wie Amadeus (oak.launch.py, URDF)
TISCH, PLATTE, RADIUS, TASSE, MARKEN = 0.75, 0.03, 0.0425, 0.095, 0.30
RAUSCHEN_PX, LUECKEN = 0.2, 0.08


def szene(s, kamera='farbe'):
    """(Tiefe in m entlang der Blickachse, BGR-Bild). Tischkante bei x = 0, Tisch in +x."""
    neigung, dreh = math.radians(s['neigung_grad']), math.radians(s.get('schraeg_grad', 0))
    roll = math.radians(s.get('roll_grad', 0))
    richtung, abstand = math.radians(s.get('richtung_grad', 0)), s.get('abstand', 3.0)
    vor_achse = FRONT_X - KAMERA_X
    kx = -abstand * math.cos(richtung) - vor_achse * math.cos(dreh)
    ky = -abstand * math.sin(richtung) - vor_achse * math.sin(dreh)

    def in_den_raum(rechts, unten, voraus):
        """Richtung der Kamera -> Raum: erst Rollen, dann Neigung, dann Drehung (wie die URDF)."""
        r, w = (rechts * math.cos(roll) - unten * math.sin(roll), rechts * math.sin(roll) + unten * math.cos(roll))
        vorn = voraus * math.cos(neigung) - w * math.sin(neigung)
        return (vorn * math.cos(dreh) + r * math.sin(dreh), vorn * math.sin(dreh) - r * math.cos(dreh),
                -voraus * math.sin(neigung) - w * math.cos(neigung))

    kz, fx = KAMERA_HOEHE, FX
    if kamera == 'rechts':
        ex, ey, ez = in_den_raum(RECHTS_M, 0.0, 0.0)
        kx, ky, kz, fx = kx + ex, ky + ey, kz + ez, RECHTS_FX
    v, u = np.mgrid[0:HOEHE, 0:BREITE]
    dx, dy, hoch = in_den_raum((u - CX) / fx, (v - CY) / fx, 1.0)
    tiefe, farbe = np.full((HOEHE, BREITE), np.inf), np.zeros((HOEHE, BREITE, 3), np.uint8)

    def setze(t, wo, bgr):
        naeher = (t > 0) & wo & (t < tiefe)
        tiefe[naeher], farbe[naeher] = t[naeher], bgr

    with np.errstate(divide='ignore', invalid='ignore'):
        def ebene(z):
            t = (z - kz) / hoch
            return t, kx + t * dx, ky + t * dy

        def kasten(x0, x1, y0, y1, z1, bgr):
            ein, aus = np.full(dx.shape, -np.inf), np.full(dx.shape, np.inf)
            for o, d, unten, oben in ((kx, dx, x0, x1), (ky, dy, y0, y1), (kz, hoch, 0.0, z1)):
                a, b = (unten - o) / d, (oben - o) / d
                ein, aus = np.maximum(ein, np.minimum(a, b)), np.minimum(aus, np.maximum(a, b))
            setze(ein, ein < aus, bgr)

        setze(ebene(0.0)[0], True, (120, 150, 170))
        wand = {'boden': kx + 5.5, 'zimmer': kx + 3.9}.get(s['szene'], 2.2)
        setze((wand - kx) / dx, True, (200, 200, 195))
        if s['szene'] == 'zimmer':                            # Sofa links, Schrank rechts, Kiste hinten
            kasten(kx + 1.5, kx + 3.4, ky + 0.55, ky + 1.5, 0.45, (90, 110, 90))
            kasten(kx + 2.1, kx + 3.9, ky - 1.7, ky - 0.6, 1.30, (100, 120, 140))
            kasten(kx + 3.3, kx + 3.9, ky - 0.2, ky + 0.5, 0.35, (140, 100, 90))
        if s['szene'] == 'tisch':
            t, x, y = ebene(TISCH)
            setze(t, (x >= 0) & (x <= 0.8) & (abs(y) <= 0.8), (150, 190, 215))
            t = -kx / dx
            z = kz + t * hoch
            setze(t, (abs(ky + t * dy) <= 0.8) & (z <= TISCH) & (z >= TISCH - PLATTE), (110, 150, 180))
        if s['szene'] == 'tisch' and s.get('marke') is not None:
            ox, oy = kx - RADIUS, ky - MARKEN * s['marke']        # Vorderkante auf der Tischkante
            a, b, c = dx**2 + dy**2, 2 * (ox * dx + oy * dy), ox**2 + oy**2 - RADIUS**2
            t = (-b - np.sqrt(b * b - 4 * a * c)) / (2 * a)       # NaN neben der Tasse
            z = kz + t * hoch
            setze(t, (z >= TISCH) & (z <= TISCH + TASSE), (30, 30, 210))
            t, x, y = ebene(TISCH + TASSE)
            setze(t, (x - RADIUS)**2 + (y - MARKEN * s['marke'])**2 <= RADIUS**2, (20, 20, 180))
    return np.where(np.isfinite(tiefe), tiefe, 0.0), farbe


def main():
    import rclpy
    from rclpy.duration import Duration
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from sensor_msgs.msg import CameraInfo, CompressedImage, Image

    class Kamera(Node):
        def __init__(self, datei):
            super().__init__('oak_probe')
            self.datei, self.text, self.zufall = Path(datei), None, np.random.default_rng(3)
            self.bilder = {(linse, art): self.create_publisher(typ, f'/oak/{linse}/image_raw{ende}', 10)
                           for linse in ('rgb', 'stereo')
                           for art, typ, ende in (('roh', Image, ''), ('klein', CompressedImage, '/compressed'))}
            self.angaben = self.create_publisher(CameraInfo, '/oak/rgb/camera_info', 10)      # wie der Treiber
            self.angaben_tiefe = self.create_publisher(CameraInfo, '/oak/stereo/camera_info', 10)
            self.create_timer(0.2, self.senden)

        def kopf(self, nachricht, stempel, linse='rgb'):
            nachricht.header.frame_id = f'oak_{linse}_camera_optical_frame'
            nachricht.header.stamp = stempel.to_msg()
            return nachricht

        def bild(self, name, feld, kodierung, bytes_je_punkt, stempel, linse='rgb'):
            if self.bilder[name, 'roh'].get_subscription_count():
                m = self.kopf(Image(), stempel, linse)
                m.width, m.height = BREITE, HOEHE
                m.encoding, m.step, m.data = kodierung, BREITE * bytes_je_punkt, feld.tobytes()
                self.bilder[name, 'roh'].publish(m)
            if self.bilder[name, 'klein'].get_subscription_count():
                import cv2
                m = self.kopf(CompressedImage(), stempel, linse)
                m.format, endung, wie = (('bgr8; jpeg compressed bgr8', '.jpg', [cv2.IMWRITE_JPEG_QUALITY, 80])
                                         if name == 'rgb' else
                                         ('16UC1; png compressed ', '.png', [cv2.IMWRITE_PNG_COMPRESSION, 1]))
                m.data = cv2.imencode(endung, feld, wie)[1].tobytes()
                self.bilder[name, 'klein'].publish(m)

        def kenndaten(self, sender, fx, stempel, linse='rgb'):
            m = self.kopf(CameraInfo(), stempel, linse)
            m.width, m.height = BREITE, HOEHE
            m.k = [fx, 0.0, CX, 0.0, fx, CY, 0.0, 0.0, 1.0]
            sender.publish(m)

        def senden(self):
            text = self.datei.read_text(encoding='utf-8')
            if text and text != self.text:
                self.text = text
                s = json.loads(text)
                self.rechts = s.get('tiefe_aus') == 'rechts'
                self.tiefe, self.farbe = szene(s)
                if self.rechts:
                    self.tiefe = szene(s, 'rechts')[0]
                self.tiefe = self.tiefe * s.get('massstab', 1.0)
                self.get_logger().info('Szene: ' + text.strip())
            z = self.tiefe + self.tiefe**2 / (880 * 0.075) * self.zufall.normal(0, RAUSCHEN_PX, self.tiefe.shape)
            z = np.where(self.zufall.random(z.shape) < LUECKEN, 0, z)
            jetzt, spaeter = self.get_clock().now(), self.get_clock().now() + Duration(nanoseconds=20_000_000)
            linse = 'right' if self.rechts else 'rgb'
            self.kenndaten(self.angaben, FX, jetzt)
            self.kenndaten(self.angaben_tiefe, RECHTS_FX if self.rechts else FX, spaeter, linse)
            self.bild('rgb', self.farbe, 'bgr8', 3, jetzt)
            self.bild('stereo', np.clip(z * 1000, 0, 65000).astype('<u2'), '16UC1', 2, spaeter, linse)

    rclpy.init()
    knoten = Kamera(sys.argv[1])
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

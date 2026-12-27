"""Themen der Mastkamera, und einen ROS-Knoten im Hintergrund laufen lassen.

Nur für die Werkzeuge auf dem KI-Rechner. Bei Strg+C (``kill -INT``) beendet
rclpy seinen Kontext schon selbst; ein zweites ``rclpy.shutdown()`` endete
deshalb mit einer Fehlermeldung, und ein noch laufender Hintergrundfaden riss
das Programm am Schluss mit „terminate called“ ab.
"""
from __future__ import annotations

import threading
from typing import Callable

# So schickt der Kameratreiber mit ki_sehen/kamera/oak_sehen.yaml, direkt und
# nur, wenn jemand zuhört (seit 27.12.2026 ohne semantic_stream_relay).
FARBE = '/oak/rgb/image_raw/compressed'         # JPEG
TIEFE = '/oak/stereo/image_raw/compressed'      # 16-Bit-PNG in Millimetern
KENNDATEN = '/oak/rgb/camera_info'


def im_hintergrund(knoten) -> Callable[[], None]:
    """Den Knoten in einem eigenen Faden bedienen. Gibt das Beenden zurück."""
    import rclpy
    from rclpy.executors import ExternalShutdownException

    def bedienen() -> None:
        try:
            rclpy.spin(knoten)
        except (KeyboardInterrupt, ExternalShutdownException):
            pass

    faden = threading.Thread(target=bedienen, daemon=True)
    faden.start()

    def beenden() -> None:
        rclpy.try_shutdown()
        faden.join(timeout=3.0)
        knoten.destroy_node()

    return beenden

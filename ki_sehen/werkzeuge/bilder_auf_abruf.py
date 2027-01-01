#!/usr/bin/env python3
"""Kamerabilder nur auf Abruf verschicken, immer ein Bildpaar (Jetson, seit S-3).

Der Kameratreiber schickt, was er hat: 5 Farb- und 2 Tiefenbilder je Sekunde,
zusammen gut 4 Mbit/s. Ist das WLAN langsamer, staut es sich, und hinter den
Bildern stecken auch Standort und TF der Fahrsoftware fest. Nachgestellt mit
2 Mbit/s kam nach dem Anhalten kein Bild mehr rechtzeitig an.

Dieses Programm läuft auf dem Jetson neben der Kamera und hört ihr dort zu, wo
es kein WLAN gibt. Auf jede Anfrage des Suchers schickt es genau ein Farb- und
ein Tiefenbild vom selben Augenblick, aufgenommen nach der Anfrage. Der Sucher
fragt erst wieder, wenn sie da sind. Fragt niemand, hört es nicht zu, und die
Kamera schweigt.

Eine einzelne Datei ohne eigene Module. Sie sendet keine Fahrbefehle und
legt keine Bilder ab. ``kamera_jetson.sh`` startet und beendet sie mit der Kamera.

    python3 bilder_auf_abruf.py

Anfrage: ``/ki_sehen/bilder/anfordern`` (std_msgs/Empty)
Antwort: ``/ki_sehen/bilder/farbe`` und ``/ki_sehen/bilder/tiefe`` (CompressedImage)
"""
from __future__ import annotations

import sys
import time
from collections import deque
from typing import Any, Dict, Optional, Tuple

QUELLEN = {'farbe': '/oak/rgb/image_raw/compressed', 'tiefe': '/oak/stereo/image_raw/compressed'}
ZIEL = '/ki_sehen/bilder/'
NAH_S = 0.11                # bei 5 Farbbildern je Sekunde liegt eines höchstens 0,1 s neben der Tiefe
WEIT_S, GEDULD_S = 0.20, 0.3    # kommt kein näheres, nach kurzer Zeit auch dieses
RUHE_S = 5.0                # so lange nach der letzten Anfrage noch zuhören


class Bote:
    """Welches Bildpaar geht auf eine Anfrage hin los? Ohne ROS. ``jetzt`` in Sekunden."""

    def __init__(self) -> None:
        self._da: Dict[str, deque] = {'farbe': deque(maxlen=12), 'tiefe': deque(maxlen=4)}
        self._offen: Optional[float] = None         # seit wann eine Anfrage wartet
        self._zuletzt = -RUHE_S
        self.verschickt = 0

    def anfrage(self, jetzt: float) -> None:
        self._offen = self._zuletzt = jetzt

    def zuhoeren(self, jetzt: float) -> bool:
        an = jetzt - self._zuletzt < RUHE_S
        if not an:
            self._offen = None
            for bilder in self._da.values():
                bilder.clear()
        return an

    def wartet_s(self, jetzt: float) -> float:
        return 0.0 if self._offen is None else jetzt - self._offen

    def bild(self, strom: str, aufnahme: float, nachricht: Any, jetzt: float) -> Optional[Tuple[Any, Any]]:
        """Ein Bild der Kamera. Zurück kommt (Farbe, Tiefe), sobald ein passendes Paar losgehen soll."""
        self._da[strom].append((aufnahme, jetzt, nachricht))
        if self._offen is None:
            return None
        # Die Tiefe muss nach der Anfrage gekommen sein: Vorher fuhr Amadeus vielleicht noch.
        paare = [(abs(f[0] - t[0]), -t[0], f, t) for t in self._da['tiefe'] if t[1] >= self._offen for f in self._da['farbe']]
        if not paare:
            return None
        versatz, _, farbe, tiefe = min(paare, key=lambda p: p[:2])
        if versatz > NAH_S and not (versatz <= WEIT_S and jetzt - tiefe[1] >= GEDULD_S):
            return None
        self._offen = None
        self.verschickt += 1
        return farbe[2], tiefe[2]


def main() -> int:
    try:
        import rclpy
        from rclpy.executors import ExternalShutdownException
        from rclpy.qos import QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy
        from sensor_msgs.msg import CompressedImage
        from std_msgs.msg import Empty
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}).', file=sys.stderr)
        return 3
    rclpy.init()
    knoten, bote, abos = rclpy.create_node('ki_sehen_bilder'), Bote(), []
    # Nachfordern, sonst verdirbt ein verlorenes Paket das Bild. Tiefe 1: Ein neues Paar ersetzt das alte.
    sicher = QoSProfile(depth=1, reliability=QoSReliabilityPolicy.RELIABLE, durability=QoSDurabilityPolicy.VOLATILE)
    hinaus = {strom: knoten.create_publisher(CompressedImage, ZIEL + strom, sicher) for strom in QUELLEN}
    gewarnt = False

    def angekommen(strom: str, m: CompressedImage) -> None:
        stempel = m.header.stamp
        paar = bote.bild(strom, stempel.sec + stempel.nanosec * 1e-9, m, time.monotonic())
        if paar is not None:
            for name, bild in zip(('farbe', 'tiefe'), paar):
                hinaus[name].publish(bild)

    def takt() -> None:
        nonlocal gewarnt
        jetzt = time.monotonic()
        if bote.zuhoeren(jetzt) and not abos:
            abos.extend(knoten.create_subscription(CompressedImage, thema, lambda m, s=strom: angekommen(s, m), sicher)
                        for strom, thema in QUELLEN.items())
        elif not bote.zuhoeren(jetzt) and abos:
            while abos:
                knoten.destroy_subscription(abos.pop())
        stumm = bote.wartet_s(jetzt) > 4.0
        if stumm and not gewarnt:
            knoten.get_logger().warn('Die Kamera liefert seit 4 s kein Bildpaar.')
        gewarnt = stumm

    def anfrage(_: Empty) -> None:
        bote.anfrage(time.monotonic())
        takt()

    knoten.create_subscription(Empty, ZIEL + 'anfordern', anfrage, sicher)
    knoten.create_timer(0.5, takt)
    knoten.get_logger().info('Bilder auf Abruf bereit.')
    try:
        rclpy.spin(knoten)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    print(f'{bote.verschickt} Bildpaare verschickt.', flush=True)
    rclpy.try_shutdown()
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Kommen die Bilder der Mastkamera beim Sucher an? (KI-Rechner, S-3a)

Zählt eine Weile lang Farb- und Tiefenbilder, wie der Sucher sie bekommt, und
nennt die längste Lücke. Der Sucher braucht beides zusammen: Farbe und Tiefe,
höchstens 0,2 s auseinander. Die Bilder werden nicht ausgepackt, nicht gezeigt
und nicht abgelegt.

    python3 ki_sehen/werkzeuge/bilder_zaehlen.py --sekunden 60

Rückgabe 0, wenn es dem Sucher genügt: im Mittel mindestens ein Paar je Sekunde
und keine Lücke über 5 s.
"""
from __future__ import annotations

import argparse
import bisect
import sys
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.ros import FARBE, KENNDATEN, TIEFE, im_hintergrund  # noqa: E402

VERSATZ_S = 0.2             # wie max_rgb_depth_skew_s im Knoten semantic_perception
MIN_PAARE_JE_S = 1.0        # der Sucher wertet jede Sekunde ein Bild aus
MAX_LUECKE_S = 5.0


def de(x: float, n: int = 1) -> str:
    return f'{x:.{n}f}'.replace('.', ',')


class Zaehler:
    """Merkt sich je Bild Aufnahmezeit und Ankunft; mehr nicht."""

    def __init__(self, uhr: Callable[[], float] = time.monotonic):
        self.uhr = uhr
        self.beginn = uhr()
        self.bilder: dict = {'farbe': [], 'tiefe': []}     # (Aufnahme, Ankunft, Bytes)
        self.rahmen: dict = {}

    def bild(self, art: str, aufnahme: float, umfang: int, rahmen: str = '') -> None:
        self.bilder[art].append((aufnahme, self.uhr(), umfang))
        self.rahmen[art] = rahmen

    def kenndaten(self, rahmen: str) -> None:
        self.rahmen['kenndaten'] = rahmen

    def paare(self) -> List[float]:
        """Ankunft jedes vollständigen Paars."""
        tiefe = sorted(self.bilder['tiefe'])
        zeiten = [t[0] for t in tiefe]
        ankunft = []
        for aufnahme, an, _ in self.bilder['farbe']:
            i = bisect.bisect_left(zeiten, aufnahme)
            nah = [tiefe[j] for j in (i - 1, i) if 0 <= j < len(tiefe)]
            passend = [t for t in nah if abs(t[0] - aufnahme) <= VERSATZ_S]
            if passend:
                ankunft.append(max(an, min(t[1] for t in passend)))
        return sorted(ankunft)

    def ergebnis(self) -> dict:
        ende = self.uhr()
        dauer = max(ende - self.beginn, 1e-6)
        paare = self.paare()
        punkte = [self.beginn, *paare, ende]
        return {'sekunden': dauer, 'farbe': len(self.bilder['farbe']) / dauer,
                'tiefe': len(self.bilder['tiefe']) / dauer, 'paare': len(paare) / dauer,
                'luecke': max(b - a for a, b in zip(punkte, punkte[1:])),
                'mbit': 8e-6 * sum(b[2] for art in self.bilder.values() for b in art) / dauer}


def urteil(z: Zaehler) -> Tuple[bool, str]:
    e = z.ergebnis()
    text = (f'Bilder über {de(e["sekunden"], 0)} s: Farbe {de(e["farbe"])} je s, Tiefe {de(e["tiefe"])} je s, '
            f'zusammen {de(e["paare"])} je s, längste Lücke {de(e["luecke"])} s, {de(e["mbit"])} Mbit/s. ')
    if z.rahmen.get('tiefe') and z.rahmen.get('kenndaten') and z.rahmen['tiefe'] != z.rahmen['kenndaten']:
        return False, text + (f'FEHLER: Die Tiefe kommt aus einer anderen Sicht ({z.rahmen["tiefe"]}). Läuft die '
                              'Kamera mit oak_sehen.yaml?')
    gut = e['paare'] >= MIN_PAARE_JE_S and e['luecke'] <= MAX_LUECKE_S
    return gut, text + ('Das genügt dem Sucher.' if gut else 'Das genügt dem Sucher NICHT.')


def ros_zaehlen(sekunden: float) -> Zaehler:
    import rclpy
    from rclpy.qos import QoSProfile, QoSReliabilityPolicy
    from sensor_msgs.msg import CameraInfo, CompressedImage

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_bilder_zaehlen')
    qos = QoSProfile(depth=1, reliability=QoSReliabilityPolicy.BEST_EFFORT)
    halter: List[Optional[Zaehler]] = [None]

    def neu(art):
        def merken(m):
            if halter[0] is not None:
                halter[0].bild(art, m.header.stamp.sec + m.header.stamp.nanosec * 1e-9, len(m.data), m.header.frame_id)
        return merken
    knoten.create_subscription(CompressedImage, FARBE, neu('farbe'), qos)
    knoten.create_subscription(CompressedImage, TIEFE, neu('tiefe'), qos)
    knoten.create_subscription(
        CameraInfo, KENNDATEN, lambda m: halter[0] is not None and halter[0].kenndaten(m.header.frame_id), qos)
    beenden = im_hintergrund(knoten)
    try:
        time.sleep(3.0)                     # erst müssen sich die Rechner finden
        halter[0] = Zaehler()
        time.sleep(sekunden)
        return halter[0]
    finally:
        beenden()


def main(argv=None, zaehlen: Callable[[float], Zaehler] = ros_zaehlen) -> int:
    p = argparse.ArgumentParser(description='Zählen, ob Farbe und Tiefe der Mastkamera ankommen.')
    p.add_argument('--sekunden', type=float, default=60.0, help='Vorgabe 60')
    a = p.parse_args(argv)
    if not 5 <= a.sekunden <= 3600:
        print('Fehler: --sekunden: 5 bis 3600', file=sys.stderr)
        return 2
    print(f'Zähle {a.sekunden:g} s lang …', flush=True)
    try:
        gut, text = urteil(zaehlen(a.sekunden))
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name})', file=sys.stderr)
        return 2
    print(text)
    return 0 if gut else 1


if __name__ == '__main__':
    sys.exit(main())

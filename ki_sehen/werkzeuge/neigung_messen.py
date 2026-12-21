#!/usr/bin/env python3
"""Neigung der Mastkamera aus dem Boden messen (Stufe S-2), auf dem KI-Rechner.

Amadeus steht still auf ebenem Boden. Vor ihm ist der Boden etwa 1,5 bis
4 m weit frei. Das Werkzeug liest einige Tiefenbilder der Bildweitergabe
(``/oak/semantic/depth/compressed`` und ``/oak/semantic/camera_info``),
sucht darin die Bodenebene und gibt Neigung, Rollwinkel und Kamerahöhe aus.

    # in der ROS-Umgebung des KI-Rechners; auf dem Jetson läuft nur die Kamera
    python3 ki_sehen/werkzeuge/neigung_messen.py

    # Ergebnis noch einmal zeigen (ohne ROS)
    python3 ki_sehen/werkzeuge/neigung_messen.py --zeigen

Die Tiefenbilder bleiben im Speicher und werden nicht abgelegt. Abgelegt
werden nur die Zahlen (Vorgabe ``~/amadeus_bilder/s2_neigung.json``).

Die gemessene Neigung gilt für S-2 nur als Startangabe der Kamera
(``cam_pitch:=…``). Die Datei oak.launch.py bleibt unverändert, bis B3
bestanden ist.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.bildsatz import im_repository  # noqa: E402
from sehen.neigung import (CAM_PITCH_EINGETRAGEN, KAMERAHOEHE_M, bericht, ein_bild,  # noqa: E402
                           zusammenfassen)

TIEFE_THEMA = '/oak/semantic/depth/compressed'
INFO_THEMA = '/oak/semantic/camera_info'
STANDARD_ABLAGE = Path('~/amadeus_bilder/s2_neigung.json')
STANDARD_BILDER = 10


def tiefe_aus_png(daten: bytes):
    """16-bit-PNG der Weitergabe (Millimeter) -> numpy-Feld."""
    import cv2
    import numpy as np

    tiefe = cv2.imdecode(np.frombuffer(bytes(daten), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if tiefe is None or tiefe.ndim != 2 or tiefe.dtype != np.uint16:
        raise ValueError('kein 16-bit-Tiefenbild')
    return tiefe


def auswerten(bilder: Sequence[Tuple[object, Sequence[float]]]) -> dict:
    """Je Bild die Bodenebene, danach der Median über alle guten Bilder."""
    return zusammenfassen([ein_bild(tiefe, k) for tiefe, k in bilder])


def ablage_pruefen(pfad: Path) -> None:
    if im_repository(pfad.parent):
        raise ValueError(f'{pfad} liegt im Repository. Messwerte der Wohnung bleiben außerhalb, '
                         'etwa in ~/amadeus_bilder/.')


def speichern(pfad: Path, ergebnis: dict) -> None:
    """Nur Zahlen, ganz oder gar nicht."""
    daten = {'schema_version': 1, 'zeit': time.time(), **ergebnis}
    pfad.parent.mkdir(parents=True, exist_ok=True)
    fd, vorlaeufig = tempfile.mkstemp(prefix='.neigung-', suffix='.json', dir=str(pfad.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as datei:
            json.dump(daten, datei, ensure_ascii=False, indent=1)
        os.replace(vorlaeufig, pfad)
    except BaseException:
        try:
            os.unlink(vorlaeufig)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------- ROS

class Sammler:
    """Hält Tiefenbilder mit verschiedenen Zeitstempeln, bis genug da sind."""

    def __init__(self, anzahl: int):
        self.anzahl = anzahl
        self.k: Optional[List[float]] = None
        self.bilder: List[Tuple[object, List[float]]] = []
        self.fehler = 0
        self._stempel = set()
        self._fertig = threading.Event()

    def info(self, k: Sequence[float]) -> None:
        self.k = [float(v) for v in k]

    def tiefe(self, daten: bytes, stempel: float) -> None:
        if self._fertig.is_set() or self.k is None or stempel in self._stempel:
            return
        try:
            tiefe = tiefe_aus_png(daten)
        except ValueError:
            self.fehler += 1
            return
        self._stempel.add(stempel)
        self.bilder.append((tiefe, list(self.k)))
        if len(self.bilder) >= self.anzahl:
            self._fertig.set()

    def warten(self, frist_s: float) -> bool:
        return self._fertig.wait(frist_s)


def ros_sammeln(sammler: Sammler, frist_s: float, tiefe_thema: str = TIEFE_THEMA,
                info_thema: str = INFO_THEMA) -> None:
    import rclpy
    from rclpy.qos import QoSDurabilityPolicy, QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
    from sensor_msgs.msg import CameraInfo, CompressedImage

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_neigung')
    qos = QoSProfile(history=QoSHistoryPolicy.KEEP_LAST, depth=1,
                     reliability=QoSReliabilityPolicy.BEST_EFFORT,
                     durability=QoSDurabilityPolicy.VOLATILE)
    knoten.create_subscription(CameraInfo, info_thema, lambda m: sammler.info(m.k), qos)
    knoten.create_subscription(
        CompressedImage, tiefe_thema,
        lambda m: sammler.tiefe(m.data, m.header.stamp.sec + m.header.stamp.nanosec * 1e-9), qos)
    faden = threading.Thread(target=rclpy.spin, args=(knoten,), daemon=True)
    faden.start()
    try:
        sammler.warten(frist_s)
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


# ---------------------------------------------------------------- Start

def main(argv=None, sammeln: Optional[Callable[[Sammler, float], None]] = None) -> int:
    p = argparse.ArgumentParser(description='Neigung der Mastkamera aus dem Boden messen (Stufe S-2).')
    p.add_argument('--bilder', type=int, default=STANDARD_BILDER, help='so viele Tiefenbilder (Vorgabe 10)')
    p.add_argument('--frist', type=float, default=30.0, help='höchstens so lange warten, in s (Vorgabe 30)')
    p.add_argument('--kamerahoehe', type=float, default=KAMERAHOEHE_M,
                   help=f'eingetragene Kamerahöhe über dem Boden in m (Vorgabe {KAMERAHOEHE_M})')
    p.add_argument('--ablage', default=str(STANDARD_ABLAGE), help=f'Zahlen hierhin (Vorgabe {STANDARD_ABLAGE})')
    p.add_argument('--zeigen', action='store_true', help='nur das abgelegte Ergebnis zeigen (ohne ROS)')
    a = p.parse_args(argv)
    ablage = Path(a.ablage).expanduser()
    try:
        ablage_pruefen(ablage)
        if not 3 <= a.bilder <= 100:
            raise ValueError('--bilder: 3 bis 100')
    except ValueError as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    if a.zeigen:
        try:
            daten = json.loads(ablage.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as fehler:
            print(f'Fehler: {ablage} nicht lesbar ({fehler})', file=sys.stderr)
            return 2
        print(bericht(daten, a.kamerahoehe))
        return 0 if daten.get('gute') else 1
    sammler = Sammler(a.bilder)
    try:
        if sammeln is None:
            print(f'Lese {a.bilder} Tiefenbilder von {TIEFE_THEMA} …', flush=True)
            ros_sammeln(sammler, a.frist)
        else:
            sammeln(sammler, a.frist)
    except ImportError as fehler:
        print(f'Fehler: ROS 2 oder OpenCV fehlt in dieser Umgebung ({fehler.name}). Bitte in der '
              'ROS-Umgebung des KI-Rechners starten.', file=sys.stderr)
        return 2
    if sammler.k is None:
        print(f'Fehler: Keine Kameradaten von {INFO_THEMA}. Läuft die Kamera auf dem Jetson, '
              'und kommt die Weitergabe hier an?', file=sys.stderr)
        return 2
    if not sammler.bilder:
        print(f'Fehler: Kein Tiefenbild von {TIEFE_THEMA} in {a.frist:g} s.', file=sys.stderr)
        return 2
    ergebnis = auswerten(sammler.bilder)
    if len(sammler.bilder) < a.bilder:
        print(f'Nur {len(sammler.bilder)} von {a.bilder} Tiefenbildern in {a.frist:g} s.')
    print(bericht(ergebnis, a.kamerahoehe))
    ergebnis.update({'kamerahoehe_eingetragen': a.kamerahoehe, 'cam_pitch_eingetragen': CAM_PITCH_EINGETRAGEN,
                     'unterschied_grad': (ergebnis['neigung_grad'] - math.degrees(CAM_PITCH_EINGETRAGEN)
                                          if ergebnis.get('gute') else None)})
    try:
        speichern(ablage, ergebnis)
        print(f'Zahlen abgelegt: {ablage}')
    except OSError as fehler:
        print(f'Achtung: Zahlen nicht abgelegt ({fehler})', file=sys.stderr)
    return 0 if ergebnis.get('gute') else 1


if __name__ == '__main__':
    sys.exit(main())

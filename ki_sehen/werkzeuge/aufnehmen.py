#!/usr/bin/env python3
"""Fotos der Mastkamera aufnehmen (Stufe S-1), auf dem KI-Rechner.

Speichert Bilder genau so, wie der Sucher sie bekommt: das JPEG, das die
Bildweitergabe des Jetson 2-mal je Sekunde schickt
(``/oak/semantic/rgb/compressed``). Dafür muss auf dem Jetson nur die Kamera
laufen; kein Antrieb, keine Fahrt.

Die Bildgröße hängt vom Profil der Kamera ab: 320 × 180 ohne Angabe
(``oak_params.yaml``, für die Navigation), 640 × 360 mit
``oak_params_slam.yaml``. Für S-1 das Zweite nehmen (README, Schritt 3). Das
Werkzeug zeigt die Größe jedes Fotos an.

    # in der ROS-Umgebung des KI-Rechners
    python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1

Bedienung im Terminal:
    Eingabe         ein Foto speichern
    2,5 + Eingabe   Entfernung zum Gegenstand auf 2,5 m setzen und speichern
    0 + Eingabe     Foto ohne Gegenstand (keine Entfernung) speichern
    q + Eingabe     beenden

Die Fotos bleiben auf diesem Rechner. Der Ordner darf nicht im Repository
liegen. Beschriftet werden die Fotos danach mit ``beschriften.py``.

Dieses Werkzeug braucht ROS 2 (rclpy, sensor_msgs). Alle anderen Werkzeuge
von ki_sehen laufen ohne ROS.
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.bildsatz import (MAX_ENTFERNUNG_M, MIN_ENTFERNUNG_M, Bildsatz, BildsatzFehler,  # noqa: E402
                            bild_hinzufuegen, lesen_oder_neu, schreibbar_pruefen)

STANDARD_THEMA = '/oak/semantic/rgb/compressed'
MAX_ALTER_S = 2.0            # wie max_input_age_s im Knoten semantic_perception


class Eingang:
    """Hält das neueste Bild der Weitergabe mit seiner Ankunftszeit."""

    def __init__(self):
        self._sperre = threading.Lock()
        self._daten: Optional[bytes] = None
        self._zeit = 0.0
        self.anzahl = 0

    def neu(self, daten: bytes, jetzt: Optional[float] = None) -> None:
        with self._sperre:
            self._daten = bytes(daten)
            self._zeit = time.monotonic() if jetzt is None else jetzt
            self.anzahl += 1

    def frisch(self, max_alter_s: float = MAX_ALTER_S, jetzt: Optional[float] = None) -> Optional[bytes]:
        """Das neueste Bild, wenn es jung genug ist; sonst None."""
        with self._sperre:
            if self._daten is None:
                return None
            alter = (time.monotonic() if jetzt is None else jetzt) - self._zeit
            return self._daten if alter <= max_alter_s else None


def eingabe_deuten(zeile: str, bisher: Optional[float]) -> Tuple[str, Optional[float]]:
    """Eine Terminalzeile deuten: ('ende' | 'foto' | 'fehler', Entfernung)."""
    text = zeile.strip().lower().replace(',', '.')
    if text in ('q', 'quit', 'ende'):
        return 'ende', bisher
    if not text:
        return 'foto', bisher
    if text.endswith('m'):
        text = text[:-1].strip()
    try:
        zahl = float(text)
    except ValueError:
        return 'fehler', bisher
    if zahl == 0:
        return 'foto', None
    if not MIN_ENTFERNUNG_M <= zahl <= MAX_ENTFERNUNG_M:
        return 'fehler', bisher
    return 'foto', round(zahl, 2)


def foto_ablegen(bildsatz: Bildsatz, eingang: Eingang, entfernung_m: Optional[float]) -> str:
    """Neuestes Bild speichern und eintragen. Gibt die Meldung fürs Terminal zurück."""
    daten = eingang.frisch()
    if daten is None:
        return ('Kein frisches Bild. Läuft die Kamera auf dem Jetson, und kommt '
                f'{STANDARD_THEMA} hier an?')
    bild = bild_hinzufuegen(bildsatz, daten, entfernung_m)
    wo = f'{entfernung_m:g} m'.replace('.', ',') if entfernung_m else 'ohne Gegenstand'
    return f'gespeichert: {bild.datei} ({bild.breite} × {bild.hoehe}, {wo}); {len(bildsatz.bilder)} Fotos im Ordner'


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Fotos aus der Bildweitergabe speichern (Stufe S-1).')
    p.add_argument('bildsatz', help='Zielordner außerhalb des Repositorys, z. B. ~/amadeus_bilder/s1')
    p.add_argument('--thema', default=STANDARD_THEMA, help=f'Vorgabe {STANDARD_THEMA}')
    p.add_argument('--entfernung', type=float, help='Entfernung für die ersten Fotos in m')
    a = p.parse_args(argv)
    ordner = Path(a.bildsatz).expanduser()
    try:
        schreibbar_pruefen(ordner)
        bildsatz = lesen_oder_neu(ordner)
        zeichen, entfernung = eingabe_deuten('' if a.entfernung is None else str(a.entfernung), None)
        if zeichen == 'fehler':
            raise BildsatzFehler(f'--entfernung: {MIN_ENTFERNUNG_M} bis {MAX_ENTFERNUNG_M} m erwartet')
    except BildsatzFehler as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    try:
        import rclpy
        from rclpy.qos import (QoSDurabilityPolicy, QoSHistoryPolicy, QoSProfile,
                               QoSReliabilityPolicy)
        from sensor_msgs.msg import CompressedImage
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}). Bitte in der ROS-Umgebung '
              'des KI-Rechners starten.', file=sys.stderr)
        return 2

    eingang = Eingang()
    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_aufnehmen')
    # Wie die Weitergabe sendet: nur das neueste Bild, ohne Nachlieferung.
    qos = QoSProfile(history=QoSHistoryPolicy.KEEP_LAST, depth=1,
                     reliability=QoSReliabilityPolicy.BEST_EFFORT,
                     durability=QoSDurabilityPolicy.VOLATILE)
    knoten.create_subscription(CompressedImage, a.thema, lambda nachricht: eingang.neu(nachricht.data), qos)
    faden = threading.Thread(target=rclpy.spin, args=(knoten,), daemon=True)
    faden.start()
    print(f'Höre auf {a.thema}. Zielordner: {ordner}')
    print('Eingabe = Foto · Zahl + Eingabe = Entfernung in m setzen und Foto · 0 = ohne Gegenstand · q = Ende')
    try:
        while True:
            wo = f'{entfernung:g} m'.replace('.', ',') if entfernung else 'ohne Gegenstand'
            try:
                zeile = input(f'[{wo}] > ')
            except EOFError:
                break
            zeichen, entfernung = eingabe_deuten(zeile, entfernung)
            if zeichen == 'ende':
                break
            if zeichen == 'fehler':
                print(f'Nicht verstanden. Entfernung zwischen {MIN_ENTFERNUNG_M} und {MAX_ENTFERNUNG_M} m, '
                      '0 für ohne Gegenstand, q für Ende.')
                continue
            try:
                print(foto_ablegen(bildsatz, eingang, entfernung))
            except (BildsatzFehler, OSError) as fehler:
                print(f'Nicht gespeichert: {fehler}')
    except KeyboardInterrupt:
        pass
    finally:
        knoten.destroy_node()
        rclpy.shutdown()
    print(f'{len(bildsatz.bilder)} Fotos in {ordner}. Weiter mit: python3 ki_sehen/werkzeuge/beschriften.py {ordner}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

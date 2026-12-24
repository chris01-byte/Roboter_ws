"""Erfundene Bilder für das Beispiel und die Tests (PNG, nur Standardbibliothek).

Die Bilder zeigen farbige Rechtecke: einen „Tisch“ und darauf helle
„Tassen“. Sie dienen nur dazu, den Ablauf ohne Fotos der Wohnung zu zeigen.
Ein echtes Modell erkennt darauf nichts.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import List, Sequence, Tuple

from .bildsatz import Bild, Bildsatz, Objekt, standard_klassen

Farbe = Tuple[int, int, int]
Rechteck = Tuple[int, int, int, int, Farbe]     # x1, y1, x2, y2, Farbe


def png_bytes(breite: int, hoehe: int, rechtecke: Sequence[Rechteck] = (),
              hintergrund: Farbe = (205, 210, 205)) -> bytes:
    zeilen = [bytearray(hintergrund * breite) for _ in range(hoehe)]
    for x1, y1, x2, y2, farbe in rechtecke:
        x1, x2 = max(0, x1), min(breite, x2)
        for y in range(max(0, y1), min(hoehe, y2)):
            zeilen[y][x1 * 3:x2 * 3] = bytes(farbe) * max(0, x2 - x1)
    roh = b''.join(b'\x00' + bytes(zeile) for zeile in zeilen)

    def stueck(art: bytes, daten: bytes) -> bytes:
        return (struct.pack('>I', len(daten)) + art + daten
                + struct.pack('>I', zlib.crc32(art + daten) & 0xFFFFFFFF))

    return (b'\x89PNG\r\n\x1a\n'
            + stueck(b'IHDR', struct.pack('>IIBBBBB', breite, hoehe, 8, 2, 0, 0, 0))
            + stueck(b'IDAT', zlib.compress(roh, 9))
            + stueck(b'IEND', b''))


# Entfernung in m, Zahl der Tassen. 0 Tassen: Bild ohne Gegenstand.
BEISPIEL_PLAN: List[Tuple[float, int]] = [
    (1.0, 1), (1.0, 2), (1.5, 1), (2.0, 1), (2.0, 2), (2.5, 1), (3.0, 1), (3.5, 1),
    (0.0, 0), (0.0, 0), (0.0, 0), (0.0, 0),
]


def beispiel_bauen(ordner: Path, breite: int = 320, hoehe: int = 180,
                   plan: Sequence[Tuple[float, int]] = BEISPIEL_PLAN) -> Bildsatz:
    """Erfundenen Bildsatz in ``ordner`` schreiben (Bilder und Einträge)."""
    ordner.mkdir(parents=True, exist_ok=True)
    bildsatz = Bildsatz(ordner=ordner, klassen=standard_klassen(),
                        kamera='erfundene Bilder, kein Foto')
    tisch: Farbe = (120, 85, 60)
    tasse: Farbe = (245, 245, 240)
    for nummer, (entfernung, anzahl) in enumerate(plan, 1):
        rechtecke: List[Rechteck] = [(0, hoehe * 2 // 3, breite, hoehe * 2 // 3 + 12, tisch)]
        objekte: List[Objekt] = []
        for k in range(anzahl):
            kante = max(8, int(round(46 / entfernung)))         # weiter weg: kleiner
            x1 = 60 + k * 120 + (nummer * 7) % 30
            y2 = hoehe * 2 // 3
            rechtecke.append((x1, y2 - kante, x1 + kante, y2, tasse))
            objekte.append(Objekt('Tasse', (float(x1), float(y2 - kante), float(x1 + kante), float(y2))))
        if anzahl == 0 and nummer % 2 == 0:                      # etwas anderes auf dem Tisch
            rechtecke.append((150, hoehe * 2 // 3 - 30, 162, hoehe * 2 // 3, (60, 110, 70)))
        name = f'b_{nummer:04d}.png'
        (ordner / name).write_bytes(png_bytes(breite, hoehe, rechtecke))
        bildsatz.bilder.append(Bild(datei=name, breite=breite, hoehe=hoehe,
                                    entfernung_m=entfernung if anzahl else None,
                                    geprueft=True, objekte=objekte,
                                    notiz='erfunden'))
    return bildsatz

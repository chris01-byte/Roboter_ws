"""Gemeinsame Hilfen der Tests: Pfad, erfundene Bildsätze, kleine Bilddateien.

Alles läuft ohne Netz, ohne Grafikkarte und ohne ROS. Bildsätze entstehen in
einem Ordner außerhalb des Repositorys und verschwinden nach dem Test.
"""
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ORDNER = Path(__file__).resolve().parents[1]
for _pfad in (ORDNER, ORDNER / 'werkzeuge'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

from sehen.beispielbilder import beispiel_bauen, png_bytes  # noqa: E402
from sehen.bildsatz import speichern  # noqa: E402

# 30 Bilder nah, 30 fern, 60 ohne Gegenstand: genug, um B1 und B2 zu belegen.
GROSSER_PLAN = [(1.0, 1)] * 15 + [(2.0, 1)] * 15 + [(2.5, 1)] * 15 + [(3.5, 1)] * 15 + [(0.0, 0)] * 60


def jpeg_kopf(breite: int, hoehe: int) -> bytes:
    """Kleinstes JPEG-Gerüst mit lesbarer Größe (kein vollständiges Bild)."""
    return (b'\xff\xd8' + b'\xff\xe0' + struct.pack('>H', 16) + b'JFIF\x00' + bytes(9)
            + b'\xff\xc0' + struct.pack('>HBHHB', 17, 8, hoehe, breite, 3) + bytes(9) + b'\xff\xd9')


class MitOrdner(unittest.TestCase):
    """Legt je Test einen leeren Ordner außerhalb des Repositorys an."""

    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp(prefix='ki_sehen_test_'))
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def satz(self, plan=None, name='satz'):
        """Erfundenen Bildsatz schreiben und zurückgeben."""
        bildsatz = beispiel_bauen(self.ordner / name, **({'plan': plan} if plan is not None else {}))
        speichern(bildsatz)
        return bildsatz


__all__ = ['ORDNER', 'GROSSER_PLAN', 'MitOrdner', 'jpeg_kopf', 'png_bytes']

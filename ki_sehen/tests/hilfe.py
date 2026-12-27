"""Gemeinsame Hilfen der Tests: Pfad, erfundene Bildsätze, kleine Bilddateien.

Alles läuft ohne Netz, ohne Grafikkarte und ohne ROS. Bildsätze entstehen in
einem Ordner außerhalb des Repositorys und verschwinden nach dem Test.
"""
import contextlib
import importlib.util
import shutil
import struct
import sys
import tempfile
import threading
import types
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


def probe_kamera():
    """Die nachgestellte Mastkamera (``probe/kamera.py``) als Modul; braucht numpy."""
    angabe = importlib.util.spec_from_file_location('probe_kamera', ORDNER / 'probe' / 'kamera.py')
    modul = importlib.util.module_from_spec(angabe)
    angabe.loader.exec_module(modul)
    return modul


FEHLT = object()       # für module_ersetzen: diesen Eintrag während des Tests entfernen


@contextlib.contextmanager
def module_ersetzen(ersatz):
    """Genau die genannten Einträge in ``sys.modules`` tauschen und genau sie
    danach zurücksetzen.

    Nicht ``mock.patch.dict`` auf die Modulliste: Das setzt beim Verlassen die
    ganze Modulliste zurück und entfernt dabei auch, was während des Tests zum
    ersten Mal geladen wurde. torch lässt sich in einem Prozess nur einmal
    laden; danach scheiterte jedes weitere Laden mit SystemError (Befund vom
    KI-Rechner, 20.12.2026).
    """
    vorher = {name: sys.modules.get(name, FEHLT) for name in ersatz}
    try:
        for name, modul in ersatz.items():
            if modul is FEHLT:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = modul
        yield
    finally:
        for name, alt in vorher.items():
            if alt is FEHLT:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = alt


def ohne_grafikkarte():
    """``torch`` nachstellen, wie auf einem Rechner ohne Grafikkarte."""
    return module_ersetzen({'torch': types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))})


def grafikkarte_nachgestellt(spitze_mib: float = 0.0, aufrufe=None):
    """``torch`` mit einer Grafikkarte nachstellen, wie auf dem KI-Rechner.

    Ohne diese Hilfe liefen die Tests nur so, wie es auf einem Rechner ohne
    Grafikkarte aussieht. Auf dem KI-Rechner (RTX 3090) wäre dann ungeprüft,
    was die Werkzeuge dort tun.
    """
    aufrufe = [] if aufrufe is None else aufrufe
    cuda = types.SimpleNamespace(
        is_available=lambda: True, get_device_name=lambda n: 'RTX 3090 (nachgestellt)',
        empty_cache=lambda: aufrufe.append('leeren'),
        reset_peak_memory_stats=lambda: aufrufe.append('zurücksetzen'),
        max_memory_reserved=lambda: int(spitze_mib * 1024 * 1024),
        synchronize=lambda: aufrufe.append('warten'))
    return module_ersetzen({'torch': types.SimpleNamespace(cuda=cuda)})


class Kamera:
    """Schickt wie die echte Bildweitergabe laufend Bilder, bis ``halt``.

    ``bild`` bekommt die laufende Nummer und gibt die Bilddaten zurück.
    """

    def __init__(self, eingang, bild, takt_s: float = 0.02):
        self.eingang, self.bild, self.takt_s = eingang, bild, takt_s
        self.gesendet = []
        self._halt = threading.Event()
        self._faden = threading.Thread(target=self._laufen, daemon=True)

    def _laufen(self):
        nummer = 0
        while not self._halt.wait(self.takt_s):
            nummer += 1
            daten = self.bild(nummer)
            self.gesendet.append(daten)
            self.eingang.neu(daten)

    def __enter__(self):
        self._faden.start()
        return self

    def __exit__(self, *_):
        self._halt.set()
        self._faden.join()
        return False


__all__ = ['FEHLT', 'ORDNER', 'GROSSER_PLAN', 'Kamera', 'MitOrdner', 'grafikkarte_nachgestellt',
           'jpeg_kopf', 'module_ersetzen', 'ohne_grafikkarte', 'png_bytes', 'probe_kamera']

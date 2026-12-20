"""Erkennungsmodelle hinter einer gemeinsamen Schnittstelle.

Angaben auf der Kommandozeile:

    yoloworld:GEWICHT[@GRÖSSE]   YOLO-World über ultralytics, z. B. yoloworld:yolov8s-worldv2.pt
    yoloe:GEWICHT[@GRÖSSE]       YOLOE über ultralytics, z. B. yoloe:yoloe-26l-seg.pt@1280
    gdino:tiny | gdino:base      Grounding DINO über transformers (oder gdino:NAME-AUF-HUGGINGFACE)
    llmdet:tiny | base | large   LLMDet über transformers
    attrappe[:TREFF[:FALSCH]]    kein Modell: liest die Lösung aus dem Bildsatz (nur für Tests)

Die schweren Bibliotheken werden erst in ``vorbereiten`` geladen. So laufen
Auswertung und Tests auch auf einem Rechner ohne Grafikkarte.

Gewichte liegen außerhalb des Repositorys: ultralytics in
``~/.cache/amadeus_ki_sehen/gewichte``, transformers im üblichen
Hugging-Face-Zwischenspeicher. Beim ersten Lauf werden sie aus dem Netz
geladen. Dabei gehen keine Bilder hinaus.
"""
from __future__ import annotations

import contextlib
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from .bildsatz import Bildsatz, Rahmen

GEWICHTE_ORDNER = Path(os.environ.get('AMADEUS_KI_SEHEN_GEWICHTE',
                                      '~/.cache/amadeus_ki_sehen/gewichte')).expanduser()
# Beim Lauf werden alle Treffer ab diesem Wert gespeichert; die eigentliche
# Schwelle sucht die Auswertung danach.
MIN_WERT = 0.05
TEXT_SCHWELLE = 0.25

Rohtreffer = Tuple[str, float, Rahmen]      # Suchwort, Wert, Rahmen

GDINO_KURZ = {'tiny': 'IDEA-Research/grounding-dino-tiny', 'base': 'IDEA-Research/grounding-dino-base'}
LLMDET_KURZ = {'tiny': 'iSEE-Laboratory/llmdet_tiny', 'base': 'iSEE-Laboratory/llmdet_base',
               'large': 'iSEE-Laboratory/llmdet_large'}
_GEWICHT = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.\-]{0,79}\.pt$')
_HF_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.\-]{0,79}/[A-Za-z0-9][A-Za-z0-9_.\-]{0,99}$')


class ModellFehler(RuntimeError):
    """Das Modell lässt sich nicht laden oder nicht ausführen."""


class Modell:
    art = ''
    name = ''
    angabe = ''
    # Rechnet das Modell auf der Grafikkarte? Nur dann werden Speicher gemessen
    # und die Karte vor dem Stoppen der Zeit abgewartet.
    nutzt_grafikkarte = True

    def vorbereiten(self, woerter: Sequence[str]) -> None:
        """Gewichte laden und das Vokabular einmal setzen."""

    def erkenne(self, bild: Path) -> List[Rohtreffer]:
        raise NotImplementedError

    def schliessen(self) -> None:
        """Speicher freigeben, bevor das nächste Modell lädt."""

    def beschreibung(self) -> dict:
        return {'art': self.art, 'name': self.name, 'angabe': self.angabe}


# ---------------------------------------------------------------- Grafikspeicher

def _torch():
    """Das schon geladene torch, sonst None. Lädt torch nie selbst.

    Hat noch kein Modell torch geladen, lief auch nichts auf der Grafikkarte;
    dann gibt es nichts zu messen. Selbst laden wäre schädlich: Das erste Laden
    dauert Sekunden, und torch lässt sich in einem Prozess nur einmal laden
    (Befund KI-Rechner, 20.12.2026).
    """
    return sys.modules.get('torch')


def grafikkarte() -> Optional[str]:
    torch = _torch()
    if torch is None or not torch.cuda.is_available():
        return None
    return torch.cuda.get_device_name(0)


def speicher_ruecksetzen() -> None:
    torch = _torch()
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()


def speicher_spitze_mib() -> Optional[float]:
    """Höchster vom Modell belegter Grafikspeicher seit dem Rücksetzen."""
    torch = _torch()
    if torch is None or not torch.cuda.is_available():
        return None
    return round(torch.cuda.max_memory_reserved() / (1024 * 1024), 1)


def _warten_bis_fertig() -> None:
    # Nur ein schon geladenes torch fragen: torch erst hier zu laden, dauert
    # beim ersten Mal Sekunden und landete sonst in der gemessenen Zeit.
    torch = _torch()
    if torch is not None and torch.cuda.is_available():
        torch.cuda.synchronize()


def gemessen(modell: Modell, bild: Path) -> Tuple[List[Rohtreffer], float]:
    """Ein Bild erkennen und die Zeit dafür messen (mit Bild laden)."""
    start = time.perf_counter()
    treffer = modell.erkenne(bild)
    if modell.nutzt_grafikkarte:
        _warten_bis_fertig()
    return treffer, time.perf_counter() - start


# ---------------------------------------------------------------- Attrappe

class Attrappe(Modell):
    """Kein Modell: liest die eingezeichneten Gegenstände und verrauscht sie.

    ``treffquote`` ist der Anteil gefundener Gegenstände, ``falschquote`` der
    Anteil der Bilder mit einem erfundenen Treffer. Gleiche Angabe, gleiches
    Ergebnis.
    """

    art = 'attrappe'
    nutzt_grafikkarte = False

    def __init__(self, bildsatz: Bildsatz, treffquote: float = 1.0, falschquote: float = 0.0,
                 kern: int = 1):
        self.bildsatz = bildsatz
        self.treffquote = treffquote
        self.falschquote = falschquote
        self.kern = kern
        self.name = f'{treffquote:g}/{falschquote:g}'
        self.angabe = f'attrappe:{treffquote:g}:{falschquote:g}'
        self._woerter: List[str] = []

    def vorbereiten(self, woerter: Sequence[str]) -> None:
        self._woerter = list(woerter)

    def erkenne(self, bild: Path) -> List[Rohtreffer]:
        eintrag = self.bildsatz.bild(bild.name)
        if eintrag is None:
            return []
        zufall = random.Random(f'{self.kern}:{bild.name}')
        treffer: List[Rohtreffer] = []
        for objekt in eintrag.objekte:
            if zufall.random() >= self.treffquote:
                continue
            klasse = self.bildsatz.klasse(objekt.klasse)
            x1, y1, x2, y2 = objekt.rahmen
            dx, dy = (x2 - x1) * 0.04, (y2 - y1) * 0.04
            rahmen = (x1 + zufall.uniform(-dx, dx), y1 + zufall.uniform(-dy, dy),
                      x2 + zufall.uniform(-dx, dx), y2 + zufall.uniform(-dy, dy))
            treffer.append((klasse.woerter[0], round(zufall.uniform(0.55, 0.95), 3), rahmen))
        if zufall.random() < self.falschquote:
            ziel = self.bildsatz.klasse(self.bildsatz.ziele()[0])
            b, h = eintrag.breite, eintrag.hoehe
            # weit weg von allem Eingezeichneten: unten rechts in die Ecke
            treffer.append((ziel.woerter[0], round(zufall.uniform(0.30, 0.60), 3),
                            (b * 0.90, h * 0.90, b * 0.99, h * 0.99)))
        return treffer


# ---------------------------------------------------------------- ultralytics

def _gewichtspfad(gewicht: str) -> str:
    """Gewichte außerhalb des Repositorys ablegen. ultralytics lädt eine
    fehlende Datei beim ersten Lauf genau an diesen Ort."""
    pfad = Path(gewicht).expanduser()
    if pfad.is_absolute() or pfad.exists():
        return str(pfad.resolve())
    return str(GEWICHTE_ORDNER / pfad.name)          # nur der Dateiname, kein fremder Ordner


@contextlib.contextmanager
def _im_gewichte_ordner():
    """ultralytics legt Hilfsdateien (Textmodell, ``weights/``) im
    Arbeitsordner ab. Während des Ladens ist das der Gewichte-Ordner, damit
    nichts davon im Repository landet."""
    GEWICHTE_ORDNER.mkdir(parents=True, exist_ok=True)
    vorher = os.getcwd()
    os.chdir(GEWICHTE_ORDNER)
    try:
        yield
    finally:
        os.chdir(vorher)


def _aus_ultralytics(ergebnisse, woerter: Sequence[str]) -> List[Rohtreffer]:
    treffer: List[Rohtreffer] = []
    for ergebnis in ergebnisse:
        if ergebnis.boxes is None:
            continue
        for box in ergebnis.boxes:
            nummer = int(box.cls[0])
            if not 0 <= nummer < len(woerter):
                continue
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
            treffer.append((woerter[nummer], float(box.conf[0]), (x1, y1, x2, y2)))
    return treffer


class _Ultralytics(Modell):
    klasse_in_ultralytics = ''

    def __init__(self, gewicht: str, groesse: Optional[int] = None):
        self.gewicht = gewicht
        self.groesse = groesse
        self.name = gewicht + (f'@{groesse}' if groesse else '')
        self.angabe = f'{self.art}:{self.name}'
        self._modell = None
        self._woerter: List[str] = []

    def _laden(self, pfad: str):
        try:
            import ultralytics
        except ImportError:
            raise ModellFehler('Die Bibliothek ultralytics fehlt: pip install ultralytics') from None
        try:
            return getattr(ultralytics, self.klasse_in_ultralytics)(pfad)
        except AttributeError:
            raise ModellFehler(f'Diese ultralytics-Fassung kennt {self.klasse_in_ultralytics} nicht: '
                               'pip install --upgrade ultralytics') from None
        except Exception as fehler:                      # Netz, Datei, Format
            raise ModellFehler(f'{self.gewicht} lässt sich nicht laden: {fehler}') from None

    def _vokabular_setzen(self, modell, woerter: List[str]) -> None:
        raise NotImplementedError

    def vorbereiten(self, woerter: Sequence[str]) -> None:
        pfad = _gewichtspfad(self.gewicht)            # vor dem Ordnerwechsel auflösen
        self._woerter = list(woerter)
        with _im_gewichte_ordner():
            modell = self._laden(pfad)
            try:
                # Einmal vor dem ersten predict(), wie im Knoten semantic_perception.
                self._vokabular_setzen(modell, self._woerter)
            except Exception as fehler:
                raise ModellFehler(f'{self.name}: Vokabular lässt sich nicht setzen: {fehler}') from None
        self._modell = modell

    def erkenne(self, bild: Path) -> List[Rohtreffer]:
        if self._modell is None:
            raise ModellFehler(f'{self.name}: nicht vorbereitet')
        zusatz = {'imgsz': self.groesse} if self.groesse else {}
        ergebnisse = self._modell.predict(str(Path(bild).resolve()), conf=MIN_WERT, verbose=False, **zusatz)
        return _aus_ultralytics(ergebnisse, self._woerter)

    def schliessen(self) -> None:
        self._modell = None
        speicher_ruecksetzen()


class YoloWelt(_Ultralytics):
    art = 'yoloworld'
    klasse_in_ultralytics = 'YOLOWorld'

    def _vokabular_setzen(self, modell, woerter: List[str]) -> None:
        modell.set_classes(woerter)


class Yoloe(_Ultralytics):
    art = 'yoloe'
    klasse_in_ultralytics = 'YOLOE'

    def _vokabular_setzen(self, modell, woerter: List[str]) -> None:
        modell.set_classes(woerter, modell.get_text_pe(woerter))


# ---------------------------------------------------------------- transformers

def wort_zuordnen(text: str, woerter: Sequence[str]) -> Optional[str]:
    """Antworttext des Modells einem Suchwort zuordnen.

    Grounding DINO gibt manchmal mehrere Wörter in einem Text zurück
    („cup mug“). Dann zählt das längste Suchwort, das darin vorkommt.
    """
    text = ' '.join(str(text).lower().split())
    if text in woerter:
        return text
    passende = [w for w in woerter if re.search(r'(^| )' + re.escape(w) + r'( |$)', text)]
    return max(passende, key=len) if passende else None


class GroundingDino(Modell):
    """Grounding DINO und Verwandte (MM Grounding DINO, LLMDet) über transformers."""

    art = 'gdino'

    def __init__(self, modell_id: str, art: str = 'gdino', kurz: str = ''):
        self.modell_id = modell_id
        self.art = art
        self.name = modell_id
        self.angabe = f'{art}:{kurz or modell_id}'
        self._modell = None
        self._prozessor = None
        self._geraet = 'cpu'
        self._woerter: List[str] = []

    def vorbereiten(self, woerter: Sequence[str]) -> None:
        try:
            import torch
            from PIL import Image  # noqa: F401
            from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        except ImportError as fehler:
            raise ModellFehler(f'Für {self.art} fehlt eine Bibliothek ({fehler.name}): '
                               'pip install transformers pillow') from None
        self._geraet = 'cuda' if torch.cuda.is_available() else 'cpu'
        try:
            self._prozessor = AutoProcessor.from_pretrained(self.modell_id)
            modell = AutoModelForZeroShotObjectDetection.from_pretrained(self.modell_id)
        except Exception as fehler:
            raise ModellFehler(f'{self.modell_id} lässt sich nicht laden: {fehler}') from None
        self._modell = modell.to(self._geraet).eval()
        self._woerter = list(woerter)

    def erkenne(self, bild: Path) -> List[Rohtreffer]:
        if self._modell is None:
            raise ModellFehler(f'{self.name}: nicht vorbereitet')
        import torch
        from PIL import Image
        with Image.open(bild) as roh:
            foto = roh.convert('RGB')
        eingabe = self._prozessor(images=foto, text=[self._woerter], return_tensors='pt').to(self._geraet)
        with torch.no_grad():
            ausgabe = self._modell(**eingabe)
        ergebnis = self._prozessor.post_process_grounded_object_detection(
            ausgabe, eingabe.input_ids, threshold=MIN_WERT, text_threshold=TEXT_SCHWELLE,
            target_sizes=[(foto.height, foto.width)])[0]
        texte = ergebnis.get('text_labels')
        if texte is None:
            texte = ergebnis.get('labels', [])
        treffer: List[Rohtreffer] = []
        for wert, rahmen, text in zip(ergebnis['scores'].tolist(), ergebnis['boxes'].tolist(), texte):
            wort = wort_zuordnen(text, self._woerter)
            if wort is None:
                continue
            treffer.append((wort, float(wert), tuple(float(v) for v in rahmen)))
        return treffer

    def schliessen(self) -> None:
        self._modell = None
        self._prozessor = None
        speicher_ruecksetzen()


# ---------------------------------------------------------------- Angabe

def _gewicht_und_groesse(rest: str, vorgabe: str) -> Tuple[str, Optional[int]]:
    gewicht, _, groesse_text = (rest or vorgabe).partition('@')
    gewicht = gewicht or vorgabe
    if not _GEWICHT.match(Path(gewicht).name):
        raise SystemExit(f'Gewicht {gewicht!r}: Dateiname auf .pt erwartet, z. B. {vorgabe}')
    groesse = None
    if groesse_text:
        if not groesse_text.isdigit() or not 160 <= int(groesse_text) <= 2560 or int(groesse_text) % 32:
            raise SystemExit(f'Bildgröße {groesse_text!r}: Vielfaches von 32 zwischen 160 und 2560 erwartet')
        groesse = int(groesse_text)
    return gewicht, groesse


def _quote(text: str, name: str) -> float:
    try:
        wert = float(text)
    except ValueError:
        raise SystemExit(f'attrappe: {name} {text!r} ist keine Zahl') from None
    if not 0.0 <= wert <= 1.0:
        raise SystemExit(f'attrappe: {name} zwischen 0 und 1 erwartet')
    return wert


def modell_aus_angabe(angabe: str, bildsatz: Optional[Bildsatz] = None) -> Modell:
    art, _, rest = angabe.strip().partition(':')
    art = art.lower()
    if art == 'yoloworld':
        return YoloWelt(*_gewicht_und_groesse(rest, 'yolov8s-worldv2.pt'))
    if art == 'yoloe':
        return Yoloe(*_gewicht_und_groesse(rest, 'yoloe-11s-seg.pt'))
    if art in ('gdino', 'llmdet'):
        kurz = GDINO_KURZ if art == 'gdino' else LLMDET_KURZ
        rest = rest or 'tiny'
        modell_id = kurz.get(rest.lower(), rest)
        if not _HF_NAME.match(modell_id):
            raise SystemExit(f'{art}: {rest!r} unbekannt. Möglich: {", ".join(kurz)} '
                             'oder ein Name der Form besitzer/modell')
        return GroundingDino(modell_id, art=art, kurz=rest.lower() if rest.lower() in kurz else '')
    if art == 'attrappe':
        if bildsatz is None:
            raise SystemExit('attrappe braucht einen Bildsatz')
        teile = rest.split(':') if rest else []
        if len(teile) > 2:
            raise SystemExit('attrappe: höchstens attrappe:TREFF:FALSCH')
        treff = _quote(teile[0], 'TREFF') if teile else 1.0
        falsch = _quote(teile[1], 'FALSCH') if len(teile) > 1 else 0.0
        return Attrappe(bildsatz, treff, falsch)
    raise SystemExit(f'Modell {angabe!r} unbekannt. Möglich: yoloworld:GEWICHT, yoloe:GEWICHT, '
                     'gdino:tiny|base, llmdet:tiny|base|large, attrappe')

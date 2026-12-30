# ============================================================================
#  erkennung.py  -  Erkennung ohne ROS (Stufe S-2 der Linie ki_sehen)
#  ---------------------------------------------------------------------------
#  Was der Knoten semantic_perception fuer das in S-1 gewaehlte Modell braucht,
#  ohne ROS und damit ueberall testbar:
#
#    - Wortgruppen: eine Objektklasse darf mehrere Suchwoerter haben,
#      geschrieben "cup|mug". Die Reihenfolge aller Woerter ist das Vokabular
#      des Modells; sie muss der Messung aus S-1 entsprechen, weil die
#      Schwelle dort mit genau dieser Liste bestimmt wurde.
#    - Tiefe ueber die Flaeche: statt eines Pixels in der Rahmenmitte ein
#      niedriges Perzentil der gueltigen Tiefen im inneren Teil des Rahmens.
#      Bei einer Tasse mit Henkel liegt in der Mitte sonst oft der Hintergrund.
#    - GroundingErkenner: LLMDet und Grounding DINO ueber transformers. Der
#      Aufruf entspricht ki_sehen/sehen/modelle.py (GroundingDino), mit dem
#      S-1 gemessen hat: dieselbe Wortliste, Textschwelle 0,25, Werte als
#      Schwelle auf den Treffer.
#
#  Schwere Bibliotheken (torch, transformers, PIL, numpy) laedt nur, wer sie
#  braucht, und erst beim ersten Gebrauch.
# ============================================================================
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

Rahmen = Tuple[float, float, float, float]          # x1, y1, x2, y2 in Bildpunkten
Treffer = Tuple[str, float, Rahmen]                  # Suchwort, Wert, Rahmen

TRENNER = '|'


# ---------------------------------------------------------------- Wortgruppen

def prompt_gruppe(text: object) -> List[str]:
    """'cup|mug' -> ['cup', 'mug']. Leere Teile sind ein Fehler."""
    teile = [t.strip() for t in str(text).split(TRENNER)]
    if not teile or any(not t for t in teile):
        raise ValueError(f'Leeres Suchwort in {text!r}')
    return teile


def baue_prompt_map(class_queries: Sequence[object],
                    model_class_prompts: Sequence[object]) -> Dict[str, str]:
    """Objektklasse (klein) -> Wortgruppe, eindeutig und vollstaendig.

    Positionsgleiche Listen. Jede Klasse und jedes einzelne Suchwort darf nur
    einmal vorkommen; sonst ist nicht klar, welche Klasse ein Treffer meint.
    """
    if len(class_queries) != len(model_class_prompts):
        raise ValueError('class_queries und model_class_prompts muessen gleich lang sein')
    mapping: Dict[str, str] = {}
    gesehen = set()
    for klasse, gruppe in zip(class_queries, model_class_prompts):
        schluessel = str(klasse).strip().casefold()
        text = str(gruppe).strip()
        if not schluessel or not text:
            raise ValueError('class_queries und model_class_prompts duerfen nicht leer sein')
        if schluessel in mapping:
            raise ValueError(f'Doppelte Objektklasse: {klasse}')
        woerter = prompt_gruppe(text)
        for wort in woerter:
            if wort.casefold() in gesehen:
                raise ValueError(f'Doppelter Modell-Prompt: {wort}')
            gesehen.add(wort.casefold())
        mapping[schluessel] = TRENNER.join(woerter)
    return mapping


def vokabular(model_class_prompts: Iterable[object]) -> List[str]:
    """Alle Suchwoerter in fester Reihenfolge: das, was das Modell bekommt."""
    return [wort for gruppe in model_class_prompts for wort in prompt_gruppe(gruppe)]


def wort_zuordnen(text: str, woerter: Sequence[str]) -> Optional[str]:
    """Antworttext des Modells einem Suchwort zuordnen (wie in ki_sehen).

    Grounding DINO gibt manchmal mehrere Woerter in einem Text zurueck
    („cup mug“). Dann zaehlt das laengste Suchwort, das darin vorkommt.
    """
    text = ' '.join(str(text).lower().split())
    klein = [w.lower() for w in woerter]
    if text in klein:
        return woerter[klein.index(text)]
    passende = [w for w, k in zip(woerter, klein) if re.search(r'(^| )' + re.escape(k) + r'( |$)', text)]
    return max(passende, key=len) if passende else None


def bester_treffer(treffer: Iterable[Treffer], gruppe: str) -> Optional[Tuple[Rahmen, float]]:
    """Staerkster Treffer, dessen Suchwort zur Gruppe gehoert."""
    gesucht = {w.casefold() for w in prompt_gruppe(gruppe)}
    bester: Optional[Tuple[Rahmen, float]] = None
    for wort, wert, rahmen in treffer:
        if str(wort).strip().casefold() not in gesucht:
            continue
        if bester is None or wert > bester[1]:
            bester = (tuple(float(v) for v in rahmen), float(wert))
    return bester


def alle_treffer(treffer: Iterable[Treffer], gruppe: str, doppelt_ab: float = 0.5) -> List[Tuple[Rahmen, float]]:
    """Alle Treffer der Gruppe, der staerkste zuerst; stark ueberdeckte Rahmen zaehlen als derselbe Gegenstand."""
    gesucht = {w.casefold() for w in prompt_gruppe(gruppe)}
    offen = sorted(((tuple(float(v) for v in rahmen), float(wert)) for wort, wert, rahmen in treffer
                    if str(wort).strip().casefold() in gesucht), key=lambda t: -t[1])
    behalten: List[Tuple[Rahmen, float]] = []
    for rahmen, wert in offen:
        if all(ueberdeckung(rahmen, anderer) < doppelt_ab for anderer, _ in behalten):
            behalten.append((rahmen, wert))
    return behalten


def ueberdeckung(a: Rahmen, b: Rahmen) -> float:
    """Gemeinsame Flaeche, geteilt durch die kleinere der beiden: Eine Tasse im groesseren Rahmen zaehlt mit."""
    breite, hoehe = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    kleiner = min((r[2] - r[0]) * (r[3] - r[1]) for r in (a, b))
    return breite * hoehe / kleiner if breite > 0 and hoehe > 0 and kleiner > 0 else 0.0


# ---------------------------------------------------------------- Tiefe

def flaechen_tiefe(tiefe, rahmen: Rahmen, anteil: float = 0.5, perzentil: float = 25.0,
                   mindestens: int = 5) -> Optional[float]:
    """Tiefe eines Gegenstands aus dem inneren Teil seines Rahmens.

    ``tiefe`` ist das Tiefenbild (Rohwerte, 0 = ungueltig). Genommen wird der
    mittlere Ausschnitt mit ``anteil`` der Breite und Hoehe und darin das
    ``perzentil`` der gueltigen Werte: niedrig, damit die Vorderseite des
    Gegenstands zaehlt und nicht der Hintergrund, der zwischen Henkel und
    Tasse durchscheint. Rueckgabe in Rohwerten, None bei zu wenig Werten.
    """
    import numpy as np

    if not 0.0 < anteil <= 1.0 or not 0.0 <= perzentil <= 100.0:
        raise ValueError('anteil oder perzentil ausserhalb des Bereichs')
    hoehe, breite = tiefe.shape[:2]
    x1, y1, x2, y2 = rahmen
    cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    halb_b = max(1.0, 0.5 * anteil * (x2 - x1))
    halb_h = max(1.0, 0.5 * anteil * (y2 - y1))
    a = max(0, int(round(cx - halb_b)))
    b = min(breite, int(round(cx + halb_b)) + 1)
    c = max(0, int(round(cy - halb_h)))
    d = min(hoehe, int(round(cy + halb_h)) + 1)
    if a >= b or c >= d:
        return None
    werte = np.asarray(tiefe[c:d, a:b], dtype=float).ravel()
    werte = werte[np.isfinite(werte) & (werte > 0)]
    if werte.size < mindestens:
        return None
    return float(np.percentile(werte, perzentil))


# ---------------------------------------------------------------- Modell

class GroundingErkenner:
    """LLMDet oder Grounding DINO ueber transformers (lazy geladen)."""

    def __init__(self, modell_id: str, woerter: Sequence[str], schwelle: float,
                 text_schwelle: float = 0.25, geraet: Optional[str] = None):
        if not woerter:
            raise ValueError('Mindestens ein Suchwort noetig')
        self.modell_id = modell_id
        self.woerter = list(woerter)
        self.schwelle = float(schwelle)
        self.text_schwelle = float(text_schwelle)
        self.geraet = geraet
        self._modell = None
        self._prozessor = None

    def laden(self) -> None:
        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        if self.geraet is None:
            self.geraet = 'cuda' if torch.cuda.is_available() else 'cpu'
        self._prozessor = AutoProcessor.from_pretrained(self.modell_id)
        modell = AutoModelForZeroShotObjectDetection.from_pretrained(self.modell_id)
        self._modell = modell.to(self.geraet).eval()

    @property
    def geladen(self) -> bool:
        return self._modell is not None

    def erkenne(self, bgr) -> List[Treffer]:
        """Treffer auf einem BGR-Bild (wie decode_rgb_jpeg es liefert)."""
        if self._modell is None:
            self.laden()
        import torch
        from PIL import Image

        foto = Image.fromarray(bgr[:, :, ::-1].copy())        # BGR -> RGB
        eingabe = self._prozessor(images=foto, text=[self.woerter], return_tensors='pt').to(self.geraet)
        with torch.no_grad():
            ausgabe = self._modell(**eingabe)
        ergebnis = self._prozessor.post_process_grounded_object_detection(
            ausgabe, eingabe.input_ids, threshold=self.schwelle, text_threshold=self.text_schwelle,
            target_sizes=[(foto.height, foto.width)])[0]
        texte = ergebnis.get('text_labels')
        if texte is None:
            texte = ergebnis.get('labels', [])
        treffer: List[Treffer] = []
        for wert, rahmen, text in zip(ergebnis['scores'].tolist(), ergebnis['boxes'].tolist(), texte):
            wort = wort_zuordnen(text, self.woerter)
            if wort is not None:
                treffer.append((wort, float(wert), tuple(float(v) for v in rahmen)))
        return treffer

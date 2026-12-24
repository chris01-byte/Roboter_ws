"""Treffer zuordnen und Kennzahlen rechnen (Kriterien B1 bis B5).

Ein Modell liefert je Bild Treffer: Klasse, Wert zwischen 0 und 1, Rahmen.
Ein Treffer gilt als richtig, wenn er einen eingezeichneten Gegenstand
derselben Klasse ausreichend überdeckt (IoU, Vorgabe 0,3).

Kriterien (KONZEPT, Abschnitt „Messen“; Grenzen vor dem Lauf festgelegt):
    B1  Gegenstand im Bild: gefunden            mindestens 90 %, nah und fern getrennt
    B2  Gegenstand nicht im Bild: kein Treffer  höchstens 1 Bild von 50 mit falschem Treffer
    B4  Zeit je Bild                            Sucher bis 0,5 s, Prüfer bis 3 s
    B5  Grafikspeicher                          Planer, Sucher und Prüfer zusammen bis 20 GB
B3 (Ort gegen das Maßband) braucht den Roboter und folgt in Stufe S-2.

Die Schwelle eines Modells wird nicht geraten, sondern gesucht: die kleinste
Schwelle, die B2 einhält. Kleiner bringt mehr falsche Treffer, größer
verliert Gegenstände.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .bildsatz import Bild, Bildsatz, Rahmen


@dataclass(frozen=True)
class Treffer:
    klasse: str
    wert: float
    rahmen: Rahmen


@dataclass(frozen=True)
class Grenzen:
    b1_mindestens: float = 0.90
    b2_hoechstens: float = 0.02        # 1 von 50
    b2_mindestbilder: int = 50         # darunter ist B2 nicht belegt
    b4_sucher_s: float = 0.5
    b4_pruefer_s: float = 3.0
    b5_gb: float = 20.0
    planer_gb: float = 7.6             # qwen3.5:9b laut ki_erkundung/KONZEPT
    iou_mindestens: float = 0.3
    nah_bis_m: float = 2.0


BAENDER = ('nah', 'fern', 'ohne_angabe')


def flaeche(r: Rahmen) -> float:
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def iou(a: Rahmen, b: Rahmen) -> float:
    """Überdeckung zweier Rahmen: Schnittfläche durch Vereinigungsfläche."""
    schnitt = flaeche((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
    if schnitt <= 0.0:
        return 0.0
    return schnitt / (flaeche(a) + flaeche(b) - schnitt)


def zuordnen(objekte: Sequence[Rahmen], treffer: Sequence[Treffer],
             iou_mindestens: float) -> Tuple[List[bool], int]:
    """Treffer einer Klasse den Gegenständen zuordnen, stärkster Treffer zuerst.

    Gibt zurück: je Gegenstand „gefunden“, und die Zahl der Treffer ohne
    Gegenstand (Fehltreffer).
    """
    gefunden = [False] * len(objekte)
    fehltreffer = 0
    for t in sorted(treffer, key=lambda t: -t.wert):
        bester, beste_iou = -1, iou_mindestens
        for i, rahmen in enumerate(objekte):
            if gefunden[i]:
                continue
            wert = iou(rahmen, t.rahmen)
            if wert >= beste_iou:
                bester, beste_iou = i, wert
        if bester >= 0:
            gefunden[bester] = True
        elif not any(iou(rahmen, t.rahmen) >= iou_mindestens for rahmen in objekte):
            fehltreffer += 1          # ein zweiter Rahmen auf demselben Gegenstand zählt nicht
    return gefunden, fehltreffer


def band(bild: Bild, nah_bis_m: float) -> str:
    if bild.entfernung_m is None:
        return 'ohne_angabe'
    return 'nah' if bild.entfernung_m <= nah_bis_m else 'fern'


@dataclass
class Zaehlung:
    """Zählung bei einer Schwelle über alle Zielklassen."""
    schwelle: float
    gefunden: Dict[str, int] = field(default_factory=lambda: {b: 0 for b in BAENDER})
    vorhanden: Dict[str, int] = field(default_factory=lambda: {b: 0 for b in BAENDER})
    bilder_ohne: int = 0               # Bilder ohne die Klasse
    bilder_ohne_falsch: int = 0        # davon mit falschem Treffer
    fehltreffer_mit: int = 0           # Fehltreffer in Bildern mit der Klasse
    je_entfernung: Dict[float, List[int]] = field(default_factory=dict)   # m → [gefunden, vorhanden]

    def anteil(self, name: str) -> Optional[float]:
        return self.gefunden[name] / self.vorhanden[name] if self.vorhanden[name] else None

    def gefunden_gesamt(self) -> int:
        return sum(self.gefunden.values())

    def vorhanden_gesamt(self) -> int:
        return sum(self.vorhanden.values())

    def falschquote(self) -> Optional[float]:
        return self.bilder_ohne_falsch / self.bilder_ohne if self.bilder_ohne else None

    def als_daten(self) -> dict:
        return {
            'schwelle': round(self.schwelle, 3),
            'gefunden': dict(self.gefunden), 'vorhanden': dict(self.vorhanden),
            'bilder_ohne': self.bilder_ohne, 'bilder_ohne_falsch': self.bilder_ohne_falsch,
            'fehltreffer_mit': self.fehltreffer_mit,
            'je_entfernung': {f'{m:g}': v for m, v in sorted(self.je_entfernung.items())},
        }


TrefferJeBild = Dict[str, List[Treffer]]


def zaehlen(bildsatz: Bildsatz, treffer: TrefferJeBild, schwelle: float,
            grenzen: Grenzen = Grenzen()) -> Zaehlung:
    z = Zaehlung(schwelle)
    ziele = bildsatz.ziele()
    for bild in bildsatz.gepruefte():
        im_bild = [t for t in treffer.get(bild.datei, ()) if t.wert >= schwelle]
        b = band(bild, grenzen.nah_bis_m)
        for klasse in ziele:
            objekte = [o.rahmen for o in bild.objekte if o.klasse == klasse]
            der_klasse = [t for t in im_bild if t.klasse == klasse]
            if not objekte:
                z.bilder_ohne += 1
                if der_klasse:
                    z.bilder_ohne_falsch += 1
                continue
            gefunden, fehl = zuordnen(objekte, der_klasse, grenzen.iou_mindestens)
            z.vorhanden[b] += len(objekte)
            z.gefunden[b] += sum(gefunden)
            z.fehltreffer_mit += fehl
            if bild.entfernung_m is not None:
                eintrag = z.je_entfernung.setdefault(bild.entfernung_m, [0, 0])
                eintrag[0] += sum(gefunden)
                eintrag[1] += len(objekte)
    return z


def b2_eingehalten(z: Zaehlung, grenzen: Grenzen) -> bool:
    quote = z.falschquote()
    return quote is None or quote <= grenzen.b2_hoechstens


def b2_belegt(z: Zaehlung, grenzen: Grenzen) -> bool:
    """B2 gilt erst als belegt, wenn genug Bilder ohne den Gegenstand dabei waren."""
    return z.bilder_ohne >= grenzen.b2_mindestbilder and b2_eingehalten(z, grenzen)


def b1_eingehalten(z: Zaehlung, grenzen: Grenzen) -> Dict[str, Optional[bool]]:
    """Je Band: True/False, oder None, wenn das Band keine Bilder hat."""
    ergebnis: Dict[str, Optional[bool]] = {}
    for name in ('nah', 'fern'):
        anteil = z.anteil(name)
        ergebnis[name] = None if anteil is None else anteil >= grenzen.b1_mindestens
    return ergebnis


def raster(von: float = 0.05, bis: float = 0.95, schritt: float = 0.01) -> List[float]:
    anzahl = int(round((bis - von) / schritt)) + 1
    return [round(von + i * schritt, 4) for i in range(anzahl)]


def schwelle_suchen(bildsatz: Bildsatz, treffer: TrefferJeBild, grenzen: Grenzen = Grenzen(),
                    schwellen: Optional[Iterable[float]] = None) -> Zaehlung:
    """Kleinste Schwelle, die B2 einhält. Hält keine B2 ein: die mit den
    wenigsten falschen Bildern, bei Gleichstand die kleinere."""
    beste: Optional[Zaehlung] = None
    for schwelle in (raster() if schwellen is None else schwellen):
        z = zaehlen(bildsatz, treffer, schwelle, grenzen)
        if b2_eingehalten(z, grenzen):
            return z
        if beste is None or z.bilder_ohne_falsch < beste.bilder_ohne_falsch:
            beste = z
    assert beste is not None
    return beste


# ---------------------------------------------------------------- Auswerteregeln

def eine_klasse_je_ort(treffer: Sequence[Treffer], iou_grenze: float = 0.5) -> List[Treffer]:
    """Je Ort nur der stärkste Treffer, gleich welcher Klasse.

    Ein Modell meldet an derselben Stelle oft „drinking glass“ und „cup“.
    Mit dieser Regel zählt nur das, was es dort für am wahrscheinlichsten hält.
    """
    behalten: List[Treffer] = []
    for t in sorted(treffer, key=lambda t: -t.wert):
        if all(iou(t.rahmen, b.rahmen) < iou_grenze for b in behalten):
            behalten.append(t)
    return behalten


def grau_entfernen(bild: Bild, treffer: Sequence[Treffer], grau: Iterable[str], ziele: Iterable[str],
                   iou_mindestens: float) -> List[Treffer]:
    """Treffer der Zielklassen auf eingezeichneten Rahmen einer Grauklasse
    (etwa „Glas“) entfernen: Sie zählen weder als Fund noch als Fehler."""
    grau, ziele = set(grau), set(ziele)
    rahmen = [o.rahmen for o in bild.objekte if o.klasse in grau]
    if not rahmen:
        return list(treffer)
    return [t for t in treffer
            if t.klasse not in ziele or all(iou(t.rahmen, r) < iou_mindestens for r in rahmen)]


def treffer_regeln(bildsatz: Bildsatz, treffer: Dict[str, List[Treffer]], grau: Sequence[str] = (),
                   eine_klasse: bool = False, grenzen: Grenzen = Grenzen()) -> Dict[str, List[Treffer]]:
    """Beide Regeln auf alle Bilder anwenden. Ohne Regel bleibt alles, wie es ist."""
    if not grau and not eine_klasse:
        return treffer
    ziele = bildsatz.ziele()
    ergebnis: Dict[str, List[Treffer]] = {}
    for datei, liste in treffer.items():
        bild = bildsatz.bild(datei)
        neu = eine_klasse_je_ort(liste) if eine_klasse else list(liste)
        if grau and bild is not None:
            neu = grau_entfernen(bild, neu, grau, ziele, grenzen.iou_mindestens)
        ergebnis[datei] = neu
    return ergebnis


# ---------------------------------------------------------------- Paar Sucher + Prüfer

def bestaetigen(sucher: TrefferJeBild, pruefer: TrefferJeBild, schwelle_sucher: float,
                schwelle_pruefer: float, iou_mindestens: float,
                ziele: Sequence[str]) -> Tuple[TrefferJeBild, int]:
    """Nur Treffer des Suchers behalten, die der Prüfer an derselben Stelle
    mit derselben Klasse bestätigt. Gibt auch zurück, auf wie vielen Bildern
    der Prüfer überhaupt gefragt würde (Bilder mit Sucher-Treffer)."""
    ergebnis: TrefferJeBild = {}
    aufrufe = 0
    for datei, liste in sucher.items():
        kandidaten = [t for t in liste if t.wert >= schwelle_sucher and t.klasse in ziele]
        if not kandidaten:
            continue
        aufrufe += 1
        gegen = [p for p in pruefer.get(datei, ()) if p.wert >= schwelle_pruefer]
        behalten = [t for t in kandidaten
                    if any(p.klasse == t.klasse and iou(p.rahmen, t.rahmen) >= iou_mindestens
                           for p in gegen)]
        if behalten:
            ergebnis[datei] = behalten
    return ergebnis, aufrufe


@dataclass
class PaarErgebnis:
    schwelle_sucher: float
    schwelle_pruefer: float
    zaehlung: Zaehlung
    aufrufe: int                       # Bilder, auf denen der Prüfer gefragt wird


def paar_suchen(bildsatz: Bildsatz, sucher: TrefferJeBild, pruefer: TrefferJeBild,
                grenzen: Grenzen = Grenzen(),
                schwellen: Optional[Sequence[float]] = None) -> PaarErgebnis:
    """Bestes Schwellenpaar: B2 eingehalten, dann möglichst viele gefunden,
    bei Gleichstand möglichst wenige Prüfer-Aufrufe."""
    schwellen = list(raster(0.05, 0.90, 0.05) if schwellen is None else schwellen)
    ziele = bildsatz.ziele()
    bestes: Optional[PaarErgebnis] = None
    bester_rang: Optional[Tuple] = None
    for ts in schwellen:
        for tp in schwellen:
            bestaetigt, aufrufe = bestaetigen(sucher, pruefer, ts, tp, grenzen.iou_mindestens, ziele)
            z = zaehlen(bildsatz, bestaetigt, 0.0, grenzen)
            z.schwelle = ts
            rang = (b2_eingehalten(z, grenzen), z.gefunden_gesamt() if b2_eingehalten(z, grenzen)
                    else -z.bilder_ohne_falsch, -aufrufe)
            if bester_rang is None or rang > bester_rang:
                bester_rang, bestes = rang, PaarErgebnis(ts, tp, z, aufrufe)
    assert bestes is not None
    return bestes


# ---------------------------------------------------------------- Zeit

def zeit_kennzahlen(sekunden: Sequence[float]) -> Optional[dict]:
    """Mittel (Median) und 95-%-Wert; das erste Bild zählt als Anlauf nicht mit."""
    werte = list(sekunden[1:]) if len(sekunden) > 5 else list(sekunden)
    if not werte:
        return None
    werte.sort()
    p95 = werte[min(len(werte) - 1, int(round(0.95 * (len(werte) - 1))))]
    return {'mittel_s': round(statistics.median(werte), 4), 'p95_s': round(p95, 4),
            'bilder': len(werte)}

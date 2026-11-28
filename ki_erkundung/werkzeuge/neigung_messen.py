#!/usr/bin/env python3
"""Neigung messen: Wie ist die Kamera wirklich geneigt? Aus gespeicherten Runden, ohne Roboter.

Anlass (28.11.2026): Die Kamera sitzt waagerecht, seit die KI-Linie Türen im
Bild erkennen lässt; die Startdatei der Hauptlinie veröffentlichte aber weiter
18,94° nach unten, und mit diesem Wert wurden die Nummern in die Fotos
gezeichnet. Dieses Werkzeug misst die Neigung aus den Tiefenbildern, die die
Aufnahme neben jedem Foto speichert (an den Farbbildern ausgerichtet, 16 Bit,
Millimeter):

Wände und Schrankfronten sind große ebene Flächen, und sie stehen senkrecht.
In jedem Tiefenbild werden die größten Ebenen gesucht (RANSAC, dann
ausgeglichen); eine Wand mit Tausenden Punkten gibt ihre Richtung auch bei
verrauschter Tiefe auf Bruchteile eines Grads. Gesucht ist dann die Neigung
(und eine kleine Verkippung zur Seite), bei der diese Ebenen senkrecht
stehen; waagerechte Ebenen (Boden, Tischplatten) zählen dabei nicht. Weil
sich Amadeus nur um die Hochachse dreht, gilt dieselbe Neigung für alle
Bilder einer Runde.

Je Runde außerdem: welche Neigung die Aufnahme aus dem TF gelesen hat und mit
welcher die KI-Linie rechnet.

Ausgegeben werden nur Winkel und Anteile, keine Bilder, keine Punkte, keine
Koordinaten. Es wird nichts gestartet und nichts gefahren.

Aufruf:
    python3 neigung_messen.py --runden ORDNER [--runden ORDNER ...]
"""
from __future__ import annotations

import argparse
import io
import math
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotse.blickrunde import Blickrunde, runden_finden  # noqa: E402
from lotse.geometrie import KAMERA_NEIGUNG_HAUPTLINIE_RAD, Kamera  # noqa: E402

# Abstände, in denen die Tiefe der Kamera brauchbar ist.
TIEFE_MIN_M, TIEFE_MAX_M = 0.3, 6.0
# So viele Punkte je Bild gehen in die Ebenensuche.
PUNKTE_JE_BILD = 8000
RANSAC_VERSUCHE = 300
# Ein Punkt gehört zu einer Ebene, wenn er höchstens so weit von ihr liegt
# (fest plus mit der Entfernung wachsend, wie das Rauschen der Tiefe).
NAH_FEST_M, NAH_ANTEIL = 0.01, 0.015
# Kleinere Ebenen zählen nicht (Anteil der Punkte des Bildes, mindestens so viele).
EBENE_MIN_ANTEIL, EBENE_MIN_PUNKTE = 0.04, 150
EBENEN_JE_BILD = 8
# Eine Ebene gilt als senkrecht, wenn ihre Richtung höchstens so weit von der
# Waagerechten abweicht; weiter weg zählt sie nicht mehr für die Neigung.
SENKRECHT_GRAD = 3.0
KAPPE_GRAD = 10.0
NEIGUNGEN_GRAD = np.arange(-15.0, 35.0 + 1e-9, 0.1)
SEITE_GRAD = np.arange(-5.0, 5.0 + 1e-9, 0.1)
# Urteil: so nah muss die Schätzung an einem der beiden Werte liegen, und so
# viel der Ebenenpunkte muss bei ihr senkrecht stehen.
PASST_GRAD = 2.0
DEUTLICH_ANTEIL = 0.3
# Mindestens so stark müssen die Ebenen im Mittel (Quadrat) auf die Neigung
# antworten (und für die Seite in beiden Richtungen), sonst gilt sie als nicht
# bestimmt: 0,05 heißt etwa eine Wand, die höchstens 77° schräg gesehen wird.
BESTIMMT = 0.05


def tiefe_lesen(daten: bytes) -> np.ndarray:
    """16-Bit-PNG (Millimeter) als HxW-Feld in Metern."""
    bild = Image.open(io.BytesIO(daten))
    feld = np.asarray(bild)
    if feld.ndim != 2:
        raise ValueError('Tiefenbild ist kein Einkanalbild')
    return feld.astype(np.float64) / 1000.0


def punktwolke(tiefe_m: np.ndarray, kamera: Kamera) -> np.ndarray:
    """Gültige Punkte im Kamerarahmen (x rechts, y unten, z vorn), Nx3.

    Passt die Bildgröße der Tiefe nicht zur Kamera, wird die Kamera mitskaliert
    (die Tiefe ist am Farbbild ausgerichtet). Die Verzeichnung bleibt außen vor.
    """
    hoehe, breite = tiefe_m.shape
    sx, sy = breite / kamera.breite, hoehe / kamera.hoehe
    fx, fy, cx, cy = kamera.fx * sx, kamera.fy * sy, kamera.cx * sx, kamera.cy * sy
    v, u = np.mgrid[0:hoehe, 0:breite].astype(np.float64)
    z = np.asarray(tiefe_m, dtype=np.float64)
    gut = np.isfinite(z) & (z >= TIEFE_MIN_M) & (z <= TIEFE_MAX_M)
    return np.column_stack([((u - cx) / fx * z)[gut], ((v - cy) / fy * z)[gut], z[gut]])


def _ausgleichen(punkte: np.ndarray) -> Tuple[np.ndarray, float]:
    """Ebene durch Punkte (kleinster Eigenvektor): Richtung und Abstand."""
    mitte = punkte.mean(axis=0)
    _, vektoren = np.linalg.eigh((punkte - mitte).T @ (punkte - mitte))
    n = vektoren[:, 0]
    return n, -float(n @ mitte)


def ebenen(tiefe_m: np.ndarray, kamera: Kamera,
           zufall: Optional[np.random.Generator] = None) -> List[Tuple[np.ndarray, int]]:
    """Die größten Ebenen eines Tiefenbilds: (Richtung im Kamerarahmen, Punkte)."""
    zufall = zufall or np.random.default_rng(0)
    p = punktwolke(tiefe_m, kamera)
    if len(p) > PUNKTE_JE_BILD:
        p = p[zufall.choice(len(p), PUNKTE_JE_BILD, replace=False)]
    gesamt = len(p)
    mindest = max(EBENE_MIN_PUNKTE, int(EBENE_MIN_ANTEIL * gesamt))
    gefunden: List[Tuple[np.ndarray, int]] = []
    rest = p
    while len(gefunden) < EBENEN_JE_BILD and len(rest) >= mindest:
        nah = NAH_FEST_M + NAH_ANTEIL * rest[:, 2]
        wahl = zufall.integers(0, len(rest), size=(RANSAC_VERSUCHE, 3))
        a, b, c = rest[wahl[:, 0]], rest[wahl[:, 1]], rest[wahl[:, 2]]
        n = np.cross(b - a, c - a)
        laenge = np.linalg.norm(n, axis=1)
        brauchbar = laenge > 1e-9
        if not brauchbar.any():
            break
        n = n[brauchbar] / laenge[brauchbar, None]
        d = -np.einsum('ij,ij->i', n, a[brauchbar])
        treffer = np.abs(rest @ n.T + d) < nah[:, None]
        beste = int(np.argmax(treffer.sum(axis=0)))
        drin = treffer[:, beste]
        for _ in range(2):
            if drin.sum() < 3:
                break
            richtung, abstand = _ausgleichen(rest[drin])
            drin = np.abs(rest @ richtung + abstand) < nah
        anzahl = int(drin.sum())
        if anzahl < mindest:
            break
        richtung, _ = _ausgleichen(rest[drin])
        gefunden.append((richtung, anzahl))
        rest = rest[~drin]
    return gefunden


def oben_im_kamerarahmen(neigung_rad, seite_rad) -> np.ndarray:
    """Die Richtung „oben“ im Kamerarahmen (x rechts, y unten, z vorn) bei einer
    Neigung nach unten und einer Verkippung zur Seite; Felder ergeben ...x3."""
    neigung = np.asarray(neigung_rad, dtype=float)
    seite = np.asarray(seite_rad, dtype=float)
    return np.stack(np.broadcast_arrays(np.sin(seite), -np.cos(seite) * np.cos(neigung),
                                        -np.cos(seite) * np.sin(neigung)), axis=-1)


def anteil_senkrecht(richtungen: np.ndarray, gewichte: np.ndarray, neigung_rad: float,
                     seite_rad: float = 0.0) -> float:
    """Anteil der Ebenenpunkte, deren Ebene bei dieser Neigung senkrecht steht."""
    if len(richtungen) == 0 or float(np.sum(gewichte)) <= 0:
        return 0.0
    oben = oben_im_kamerarahmen(neigung_rad, seite_rad)
    senkrecht = np.abs(richtungen @ oben) < math.sin(math.radians(SENKRECHT_GRAD))
    return float(np.sum(gewichte[senkrecht]) / np.sum(gewichte))


def _mass(richtungen: np.ndarray, gewichte: np.ndarray, oben: np.ndarray) -> np.ndarray:
    """Je Kandidat für „oben“ das gekappte, gewichtete Maß; in Blöcken gerechnet,
    damit der Speicher nicht mit der Zahl der Ebenen wächst."""
    kappe = math.sin(math.radians(KAPPE_GRAD)) ** 2
    mass = np.zeros(len(oben))
    for anfang in range(0, len(richtungen), 32):      # je Block etwa 13 MB
        teil = richtungen[anfang:anfang + 32]
        mass += np.minimum((teil @ oben.T) ** 2, kappe).T @ gewichte[anfang:anfang + 32]
    return mass / float(np.sum(gewichte))


def _bestes(richtungen: np.ndarray, gewichte: np.ndarray, seiten_grad: np.ndarray):
    """(Neigung, Seite) in rad mit dem kleinsten Maß über das Raster."""
    w, s = np.meshgrid(np.radians(NEIGUNGEN_GRAD), np.radians(seiten_grad), indexing='ij')
    i = int(np.argmin(_mass(richtungen, gewichte, oben_im_kamerarahmen(w, s).reshape(-1, 3))))
    return float(w.reshape(-1)[i]), float(s.reshape(-1)[i])


def _bestimmtheit(richtungen: np.ndarray, gewichte: np.ndarray, neigung: float) -> np.ndarray:
    """2x2: wie stark die (fast) senkrechten Ebenen auf Neigung und Seite antworten.

    Eintrag [0, 0] klein: nur Ebenen von der Seite, die Neigung ist nicht
    bestimmt. Kleinster Eigenwert klein: alle Ebenen zeigen in dieselbe
    Richtung, Neigung und Seite lassen sich nicht trennen.
    """
    nah = np.abs(richtungen @ oben_im_kamerarahmen(neigung, 0.0)) \
        < math.sin(math.radians(KAPPE_GRAD))
    g = gewichte[nah]
    if len(g) == 0 or float(np.sum(g)) <= 0:
        return np.zeros((2, 2))
    n = richtungen[nah]
    ableitungen = np.column_stack([n @ np.array([0.0, math.sin(neigung), -math.cos(neigung)]),
                                   n[:, 0]])
    return (ableitungen.T * g) @ ableitungen / float(np.sum(g))


def neigung_schaetzen(richtungen: np.ndarray, gewichte: np.ndarray) -> dict:
    """Die Neigung, bei der die Ebenen am besten senkrecht stehen.

    Maß je Kandidat: Summe der Punkte je Ebene mal dem Quadrat ihrer Abweichung
    von senkrecht, gekappt bei ``KAPPE_GRAD`` (so stören Boden und Tischplatten
    nicht). Gerechnet wird zuerst ohne Verkippung zur Seite (die KI-Linie
    nimmt keine an). Nur wenn Ebenen aus zwei Richtungen sie festlegen, werden
    Neigung und Seite gemeinsam gesucht (Gegenprüfung 28.11.2026: zeigen alle
    Ebenen in dieselbe Richtung, liefert die gemeinsame Suche ein eindeutiges,
    aber falsches Paar).

    Rückgabe: ``neigung_grad`` (nach unten positiv), ``seite_grad`` (``None``,
    wenn nicht bestimmt), ``bestimmt`` (die Neigung ist durch Ebenen von vorn
    festgelegt), ``anteil`` (Ebenenpunkte senkrecht bei der Schätzung),
    ``anteil_waagerecht`` (bei 0°), ``anteil_alt`` (bei 18,94°), ``deutlich``,
    ``ebenen``.
    """
    richtungen = np.asarray(richtungen, dtype=float).reshape(-1, 3)
    gewichte = np.asarray(gewichte, dtype=float).reshape(-1)
    ergebnis = {'ebenen': int(len(richtungen))}
    if len(richtungen) == 0 or float(np.sum(gewichte)) <= 0:
        return {**ergebnis, 'neigung_grad': None, 'seite_grad': None, 'bestimmt': False,
                'anteil': 0.0, 'anteil_waagerecht': 0.0, 'anteil_alt': 0.0,
                'deutlich': False}
    neigung, _ = _bestes(richtungen, gewichte, np.array([0.0]))
    feld = _bestimmtheit(richtungen, gewichte, neigung)
    bestimmt = bool(feld[0, 0] >= BESTIMMT)
    seite: Optional[float] = None
    if bestimmt and float(np.linalg.eigvalsh(feld)[0]) >= BESTIMMT:
        neigung, seite = _bestes(richtungen, gewichte, SEITE_GRAD)
    anteil = anteil_senkrecht(richtungen, gewichte, neigung, seite or 0.0)
    return {**ergebnis,
            'neigung_grad': math.degrees(neigung),
            'seite_grad': None if seite is None else math.degrees(seite),
            'bestimmt': bestimmt, 'anteil': anteil,
            'anteil_waagerecht': anteil_senkrecht(richtungen, gewichte, 0.0),
            'anteil_alt': anteil_senkrecht(richtungen, gewichte, KAMERA_NEIGUNG_HAUPTLINIE_RAD),
            'deutlich': bool(bestimmt and anteil >= DEUTLICH_ANTEIL)}


def urteil(schaetzung: dict) -> str:
    w = schaetzung.get('neigung_grad')
    if w is None:
        return 'nicht messbar (keine brauchbaren Tiefenbilder)'
    if not schaetzung.get('bestimmt', True):
        return 'nicht bestimmbar (nur Flächen von der Seite gesehen)'
    if not schaetzung['deutlich']:
        return 'kein deutliches Ergebnis (zu wenige senkrechte Flächen im Bild)'
    alt = math.degrees(KAMERA_NEIGUNG_HAUPTLINIE_RAD)
    if abs(w) <= PASST_GRAD:
        return f'passt zu waagerecht (Abweichung unter {PASST_GRAD:.0f}°)'
    if abs(w - alt) <= PASST_GRAD:
        return f'passt zur alten Neigung {_grad(alt, 2)}'
    return f'weder waagerecht noch {_grad(alt, 2)}, sondern {_grad(w)} nach unten'


def _grad(wert: Optional[float], stellen: int = 1) -> str:
    if wert is None:
        return 'unbekannt'
    return f'{round(wert, stellen) + 0.0:.{stellen}f}°'.replace('.', ',')   # ohne „-0,0“


def _seite(wert: Optional[float]) -> str:
    if wert is None:
        return 'zur Seite nicht bestimmt'
    return f'zur Seite {_grad(wert)}'


def _prozent(anteil: float) -> str:
    return f'{100 * anteil:.0f} %'


def runde_messen(runde: Blickrunde) -> dict:
    kamera = runde.kamera()
    richtungen, gewichte, mit_tiefe, fehler = [], [], 0, 0
    for eintrag in runde.aufnahmen:
        name = eintrag.get('tiefe')
        if not name:
            continue
        try:
            tiefe = tiefe_lesen((runde.ordner / name).read_bytes())
        except (OSError, ValueError, SyntaxError):   # PIL meldet kaputte PNG auch so
            fehler += 1
            continue
        mit_tiefe += 1
        for richtung, anzahl in ebenen(tiefe, kamera):
            richtungen.append(richtung)
            gewichte.append(anzahl)
    richtungen = np.array(richtungen).reshape(-1, 3)
    gewichte = np.array(gewichte, dtype=float)
    return {'name': runde.name, 'aufnahmen': len(runde.aufnahmen), 'mit_tiefe': mit_tiefe,
            'unlesbar': fehler, 'tf': runde.kamera_neigung(), 'richtungen': richtungen,
            'gewichte': gewichte, 'schaetzung': neigung_schaetzen(richtungen, gewichte)}


def zeilen(messung: dict) -> List[str]:
    tf = messung['tf']
    if tf['aufnahme_grad'] is None:
        laut = f'Neigung laut Aufnahme: keine gespeichert (Vorgabe {_grad(tf["gerechnet_grad"])})'
    else:
        laut = f'Neigung laut Aufnahme ({tf["quelle"]}): {_grad(tf["aufnahme_grad"])} nach unten'
    if tf['ersetzt']:
        laut += (f'; gerechnet wird mit {_grad(tf["gerechnet_grad"])} '
                 '(alte Vorgabe der Hauptlinie ersetzt).')
    else:
        laut += f'; gerechnet wird mit {_grad(tf["gerechnet_grad"])}.'
    s = messung['schaetzung']
    text = [f'## {messung["name"]}', laut,
            f'Tiefenbilder: {messung["mit_tiefe"]} von {messung["aufnahmen"]} Aufnahmen'
            + (f', {messung["unlesbar"]} unlesbar' if messung['unlesbar'] else '')
            + f'; {s["ebenen"]} Ebenen gefunden.']
    if s['neigung_grad'] is not None:
        text += [f'Aus den Tiefenbildern: Die Ebenen stehen am besten senkrecht bei '
                 f'{_grad(s["neigung_grad"])} nach unten ({_seite(s["seite_grad"])}); '
                 f'dann {_prozent(s["anteil"])} der Ebenenpunkte senkrecht.',
                 f'Zum Vergleich: waagerecht {_prozent(s["anteil_waagerecht"])}, mit 18,94° '
                 f'{_prozent(s["anteil_alt"])} senkrecht.']
    text.append(f'Urteil: {urteil(s)}.')
    return text


def main(argv: Optional[Sequence[str]] = None) -> int:
    eingabe = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    eingabe.add_argument('--runden', required=True, action='append',
                         help='Ordner einer Blickrunde oder darüber (mehrmals möglich)')
    wahl = eingabe.parse_args(argv)
    ordner: List[Path] = []
    for wurzel in wahl.runden:
        ordner += runden_finden(Path(wurzel).expanduser())
    if not ordner:
        print('Keine Blickrunde gefunden.')
        return 2
    richtungen, gewichte, rc = [], [], 0
    for pfad in ordner:
        try:
            messung = runde_messen(Blickrunde.lade(pfad))
        except (OSError, ValueError, KeyError) as fehler:
            print(f'## {pfad.name}\nNicht lesbar: {fehler}\n')
            rc = 2
            continue
        richtungen.append(messung['richtungen'])
        gewichte.append(messung['gewichte'])
        print('\n'.join(zeilen(messung)) + '\n')
    if len(richtungen) > 1:
        gesamt = neigung_schaetzen(np.vstack(richtungen), np.concatenate(gewichte))
        print(f'## Alle {len(richtungen)} Runden zusammen')
        if gesamt['neigung_grad'] is not None:
            print(f'Am besten senkrecht bei {_grad(gesamt["neigung_grad"])} nach unten '
                  f'({_seite(gesamt["seite_grad"])}): {_prozent(gesamt["anteil"])} '
                  f'der Ebenenpunkte; waagerecht {_prozent(gesamt["anteil_waagerecht"])}, '
                  f'mit 18,94° {_prozent(gesamt["anteil_alt"])}.')
        print(f'Urteil: {urteil(gesamt)}.')
    return rc


if __name__ == '__main__':
    sys.exit(main())

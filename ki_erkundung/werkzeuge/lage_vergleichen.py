#!/usr/bin/env python3
"""Lage vergleichen: Stand Amadeus beim Rundblick so wie bei einer Messung vorher?

Anlass: KI-F11, Lauf 1. Im Vorlauf lag die Labortür 2,5 m geradeaus; im
Rundblick vom selben Platz, kurz danach, bot die Vermessung sie laut
Christopher 1,7 m entfernt und 170° daneben an. Entweder stand Amadeus beim
Rundblick anders, oder der Rundblick wurde falsch zusammengesetzt. Dieses
Werkzeug trennt die beiden Fälle an den gespeicherten Daten:

Es legt die Laserpunkte der ersten Aufnahme einer Blickrunde (vor dem
Drehen) auf die Laserpunkte einer Messung im Stand (Beleg ``messung_N.json``
des Fahrwerkzeugs) und sucht die Drehung und den Versatz, mit denen sie am
besten zusammenpassen. Passen sie ohne Drehung und ohne Versatz, stand er
gleich; dann liegt die Abweichung im Zusammensetzen des Rundblicks
(``vermessung_pruefen.py`` vergleicht dessen Drehwinkel mit der Odometrie).

Ausgegeben werden nur Winkel, Abstände und Anteile vom Roboter aus, keine
Punkte, keine Karte. Es wird nichts gestartet und nichts gefahren.

Aufruf:
    python3 lage_vergleichen.py --beleg BELEGORDNER/messung_1.json --runde RUNDENORDNER
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lotse.blickrunde import Blickrunde, _Raster, scan_punkte  # noqa: E402

# So nah muss ein Punkt an einem Punkt der anderen Messung liegen, um zu
# treffen (eine Zelle von 5 cm daneben zählt noch).
ZELLE_M = 0.05
# Ab hier gilt „er stand gleich“.
GLEICH_GRAD = 5.0
GLEICH_M = 0.15
GLEICH_TREFFER = 0.60


def _punkte(scans: Sequence[dict], boden_lidar: np.ndarray) -> np.ndarray:
    teile = [scan_punkte(s, boden_lidar) for s in scans if s]
    teile = [t for t in teile if len(t)]
    return np.vstack(teile) if teile else np.zeros((0, 2))


def abgleich(bezug: np.ndarray, probe: np.ndarray, *,
             drehung_grad: Sequence[float] = tuple(range(-180, 180, 3)),
             versatz_m: float = 1.0, schritt_m: float = 0.10) -> dict:
    """Drehung und Versatz, mit denen ``probe`` am besten auf ``bezug`` fällt.

    Beide Punktwolken im Bodenrahmen ihres Roboters (Antriebsmitte, x voraus,
    y links). Gesucht ist die Lage des Probe-Roboters im Bezugsrahmen:
    ``bezug ≈ R(drehung) · probe + (vor, links)``. Erst grob, dann fein.
    Rückgabe: ``drehung_grad``, ``vor_m``, ``links_m``, ``versatz_m``,
    ``treffer`` (Anteil der Probe-Punkte höchstens eine Zelle neben einem
    Bezugspunkt) und ``treffer_ohne`` (dasselbe ohne Drehung und Versatz).
    """
    raster = _Raster(zelle_m=ZELLE_M)
    raster.eintragen(bezug)
    stufe = raster.abstandsstufen(1)
    auswahl = probe[::max(1, len(probe) // 400)]

    def treffer(drehungen: np.ndarray, versaetze: np.ndarray) -> np.ndarray:
        """Anteil der Treffer je (Drehung, Versatz): Feld D x V."""
        ergebnis = np.zeros((len(drehungen), len(versaetze)))
        for i, w in enumerate(drehungen):
            c, s = math.cos(w), math.sin(w)
            gedreht = auswahl @ np.array([[c, s], [-s, c]])
            feld = gedreht[None, :, :] + versaetze[:, None, :]
            ix, iy, ok = raster.index(feld)
            ix, iy = np.clip(ix, 0, raster.n - 1), np.clip(iy, 0, raster.n - 1)
            nah = np.where(ok, stufe[iy, ix], 2) <= 1
            ergebnis[i] = nah.mean(axis=1)
        return ergebnis

    def gitter(mitte: Tuple[float, float], halb: float, schritt: float) -> np.ndarray:
        werte = np.arange(-halb, halb + 1e-9, schritt)
        return np.array([(mitte[0] + a, mitte[1] + b) for a in werte for b in werte])

    def beste(feld: np.ndarray, drehungen: np.ndarray, versaetze: np.ndarray):
        """Höchster Anteil; bei (fast) Gleichstand die kleinste Drehung und der kleinste
        Versatz, damit „stand gleich“ nicht zufällig ein paar Zentimeter daneben landet."""
        strafe = (np.abs(np.degrees(drehungen))[:, None] * 1e-4
                  + np.hypot(versaetze[:, 0], versaetze[:, 1])[None, :] * 1e-3)
        return np.unravel_index(int(np.argmax(feld - strafe)), feld.shape)

    ohne = float(treffer(np.array([0.0]), np.zeros((1, 2)))[0, 0])
    if len(auswahl) == 0 or len(bezug) == 0:
        return {'drehung_grad': 0.0, 'vor_m': 0.0, 'links_m': 0.0, 'versatz_m': 0.0,
                'treffer': 0.0, 'treffer_ohne': 0.0}
    grob_w = np.radians(np.asarray(drehung_grad, dtype=float))
    grob_v = gitter((0.0, 0.0), versatz_m, schritt_m)
    feld = treffer(grob_w, grob_v)
    i, j = beste(feld, grob_w, grob_v)
    fein_w = grob_w[i] + np.radians(np.arange(-3.0, 3.0 + 1e-9, 0.5))
    fein_v = gitter(tuple(grob_v[j]), schritt_m, 0.02)
    feld = treffer(fein_w, fein_v)
    i, j = beste(feld, fein_w, fein_v)
    vor, links = (float(v) for v in fein_v[j])
    return {'drehung_grad': math.degrees(math.atan2(math.sin(fein_w[i]), math.cos(fein_w[i]))),
            'vor_m': vor, 'links_m': links, 'versatz_m': math.hypot(vor, links),
            'treffer': float(feld[i, j]), 'treffer_ohne': ohne}


def zeilen(ergebnis: dict, n_bezug: int, n_probe: int) -> List[str]:
    e = ergebnis
    gleich = (abs(e['drehung_grad']) <= GLEICH_GRAD and e['versatz_m'] <= GLEICH_M
              and e['treffer'] >= GLEICH_TREFFER)
    vor = f'{abs(e["vor_m"]):.2f} m {"vor" if e["vor_m"] >= 0 else "hinter"}'
    links = f'{abs(e["links_m"]):.2f} m {"links" if e["links_m"] >= 0 else "rechts"}'
    text = [f'Messung im Stand: {n_bezug} Laserpunkte; erste Aufnahme des Rundblicks: '
            f'{n_probe} Laserpunkte.',
            f'Ohne Drehung und Versatz treffen {100 * e["treffer_ohne"]:.0f} % der Punkte.',
            f'Am besten passen sie, wenn Amadeus beim Rundblick um {e["drehung_grad"]:+.0f}° '
            f'gedreht und {e["versatz_m"]:.2f} m versetzt stand ({vor}, {links} vom Platz der '
            f'Messung): dann treffen {100 * e["treffer"]:.0f} %.']
    if e['treffer'] < GLEICH_TREFFER:
        text.append('Kein eindeutiger Abgleich (weniger als 60 % Treffer): Er stand '
                    'vermutlich weiter weg oder sah etwas anderes.')
    elif gleich:
        text.append('Er stand beim Rundblick so wie bei der Messung. Liegt die Tür im '
                    'Rundblick trotzdem woanders, ist der Rundblick falsch zusammengesetzt '
                    '(vermessung_pruefen.py: Drehwinkel gegen die Odometrie).')
    else:
        text.append('Er stand beim Rundblick anders als bei der Messung (umgestellt oder '
                    'gedreht).')
    return text


def main(argv: Optional[Sequence[str]] = None) -> int:
    eingabe = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    eingabe.add_argument('--beleg', required=True, help='messung_N.json des Fahrwerkzeugs')
    eingabe.add_argument('--runde', required=True, help='Ordner der Blickrunde')
    wahl = eingabe.parse_args(argv)
    try:
        with open(Path(wahl.beleg).expanduser(), encoding='utf-8') as datei:
            beleg = json.load(datei)
        bezug = _punkte(beleg['scans'], np.asarray(beleg['boden_lidar'], dtype=float))
        runde = Blickrunde.lade(Path(wahl.runde).expanduser())
        erste = runde.scan(0)
        probe = _punkte([erste] if erste else [], runde.boden_lidar())
    except (OSError, ValueError, KeyError, TypeError) as fehler:
        print(f'Nicht lesbar: {fehler}')
        return 2
    if len(bezug) < 30 or len(probe) < 30:
        print(f'Zu wenige Laserpunkte (Messung {len(bezug)}, Rundblick {len(probe)}).')
        return 2
    for zeile in zeilen(abgleich(bezug, probe), len(bezug), len(probe)):
        print(zeile)
    return 0


if __name__ == '__main__':
    sys.exit(main())

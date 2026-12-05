#!/usr/bin/env python3
"""Beleg nachrechnen: Was hätte das heutige Fahrwerkzeug an gespeicherten Messungen entschieden?

Ein Belege-Ordner von ``fahrziel_senden.py --zur-tuer`` enthält je Messung im
Stand eine ``messung_N.json`` (Scans, Montage des LiDAR, Lage in der Karte).
Bei einem Ablauf mit Anfahrt ist ``messung_1`` die erste Messung und
``messung_2`` die nach der Anfahrt. Dieses Werkzeug rechnet beide mit dem
heutigen Stand nach, ohne Roboter und ohne ROS:

- erste Messung: die türbreiten Öffnungen, die gewählte (``--nr``, sonst die
  einzige), Türachse und Fahrlinie;
- zweite Messung (falls da): das Wiederfinden in Stufen, Aufstellung, Türachse
  (wie im Werkzeug, notfalls aus der ersten Messung) und die Fahrlinie in der
  Mitte des freien Raums; zum Vergleich die alte gerade Linie durch die
  Türmitte und wie viel neben ihr frei war (geplant und so, wie der Erkunder
  sie gefahren wäre).

Nicht nachgerechnet werden die Kostenkarte (sie ist nicht im Beleg) und eine
Tür, die das Werkzeug hinter einem offenen Türblatt nur geschätzt hat.

Ausgegeben werden nur Maße vom Roboter aus, keine Scans, keine Karte, keine
Koordinaten. Es wird nichts gesendet und nichts gestartet.

Aufruf:
    python3 beleg_nachrechnen.py --ordner BELEGORDNER [--nr N]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fahrziel_senden import (  # noqa: E402
    GESCHAETZT_TEXT, lage_text, nur_geschaetzt, tabelle, vermesse, weg_text,
)
from lotse.fahrziel import (  # noqa: E402
    FREI_NEBEN_DER_LINIE_M, HINTER_DER_TUER_M, TUER_MAX_M, TUER_MIN_M, VOR_DER_TUER_M,
    achse_aus_karte, achse_text, erkunder_frei, freiraum, gerade_linie, stufe2_text,
    tuer_merken, tuerachse, wiederfinden_stufen, wiederfinden_zeilen,
)


def lies(pfad: Path):
    with open(pfad, encoding='utf-8') as datei:
        beleg = json.load(datei)
    hindernisse: List = []
    gefunden = vermesse(beleg['scans'], np.asarray(beleg['boden_lidar'], dtype=float),
                        [], hindernisse, {})
    tueren = [o for o in gefunden if o.befahrbar and TUER_MIN_M <= o.breite_m <= TUER_MAX_M]
    pose = beleg.get('pose_karte')
    return gefunden, tueren, hindernisse, (None if pose is None else tuple(map(float, pose)))


def alte_linie(o, hindernisse, achse, vor_m, hinter_m) -> str:
    """Die Linie vor KI-F10: gerade durch die Türmitte, damals 0,26 m verlangt."""
    try:
        linie = gerade_linie(o.pfosten, vor_m=vor_m, hinter_m=hinter_m, achse=achse['normal'])
    except ValueError as grund:
        return f'Alte Linie (gerade durch die Türmitte): {grund}.'
    geplant = freiraum(hindernisse, linie[-1])
    gefahren = erkunder_frei(hindernisse, linie)
    return (f'Alte Linie (gerade durch die Türmitte, vor KI-F10 verlangt 0.26 m): geplant links '
            f'{geplant["links_m"]:.2f} m, rechts {geplant["rechts_m"]:.2f} m; so, wie der '
            f'Erkunder sie fährt, links {gefahren["links_m"]:.2f} m, rechts '
            f'{gefahren["rechts_m"]:.2f} m (heute nötig {FREI_NEBEN_DER_LINIE_M:.2f} m).')


def nachrechnen(ordner: Path, nr: Optional[int] = None, vor_m: float = VOR_DER_TUER_M,
                hinter_m: float = 0.45) -> List[str]:
    dateien = sorted(ordner.glob('messung_*.json'),
                     key=lambda p: int(p.stem.split('_')[-1]))
    if not dateien:
        return [f'{ordner.name}: keine messung_N.json.']
    zeilen = [f'## {ordner.name}', '']
    gefunden, tueren, hindernisse, pose = lies(dateien[0])
    zeilen += [f'Erste Messung ({dateien[0].name}): {len(gefunden)} Öffnung(en), '
               f'{len(tueren)} türbreit.', tabelle(gefunden)]
    if nr is not None:
        wahl = [o for o in tueren if o.nr == nr]
    else:
        wahl = tueren if len(tueren) == 1 else []
    if not wahl:
        zeilen.append('Keine Tür gewählt (keine oder mehrere türbreite Öffnungen; mit --nr '
                      'eine nennen).')
        return zeilen
    o = wahl[0]
    if nur_geschaetzt(o):
        zeilen.append(GESCHAETZT_TEXT + ' (Das Werkzeug fährt hier höchstens erst davor.)')
    achse = tuerachse(o.pfosten, hindernisse)
    zeilen += [lage_text(o, achse=achse), achse_text(achse),
               weg_text(o, hindernisse, vor_m, hinter_m, achse)[0],
               alte_linie(o, hindernisse, achse, vor_m, hinter_m)]
    if len(dateien) < 2:
        return zeilen
    if pose is None:
        zeilen.append('Die erste Messung hat keine Lage in der Karte; kein Wiederfinden.')
        return zeilen
    gemerkt = tuer_merken(o.pfosten, achse, pose, breite_m=o.breite_m, schluss=o.schluss)
    gefunden2, tueren2, hindernisse2, pose2 = lies(dateien[1])
    zeilen += ['', f'Zweite Messung ({dateien[1].name}, nach der Anfahrt): {len(gefunden2)} '
               f'Öffnung(en), {len(tueren2)} türbreit.', tabelle(gefunden2)]
    if pose2 is None:
        zeilen.append('Die zweite Messung hat keine Lage in der Karte; kein Wiederfinden.')
        return zeilen
    zeilen += wiederfinden_zeilen(tueren2, gemerkt, pose2)
    fund = wiederfinden_stufen(tueren2, gemerkt, pose2)
    o2 = fund['oeffnung']
    if o2 is None:
        zeilen.append(f'Nicht wiedergefunden ({fund["grund"]}).')
        return zeilen
    if fund['stufe'] == 2:
        zeilen.append(stufe2_text(fund))
    if nur_geschaetzt(o2):
        # wie durchfahrt_nach_anfahrt: durch so eine Öffnung sendet das Werkzeug nichts
        zeilen.append('Nichts gesendet: Nach der Anfahrt ist der zweite Pfosten weiter nur '
                      'geschätzt (Lot); durch so eine Öffnung fährt er nicht.')
        return zeilen
    achse2 = tuerachse(o2.pfosten, hindernisse2)
    if achse2['quelle'] != 'wand' and gemerkt['quelle'] == 'wand':
        achse2 = achse_aus_karte(gemerkt, pose2)
    zeilen += [lage_text(o2, achse=achse2), achse_text(achse2),
               weg_text(o2, hindernisse2, vor_m, hinter_m, achse2)[0],
               alte_linie(o2, hindernisse2, achse2, vor_m, hinter_m)]
    return zeilen


def main(argv: Optional[Sequence[str]] = None) -> int:
    eingabe = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    eingabe.add_argument('--ordner', required=True, action='append',
                         help='Belege-Ordner (mehrmals möglich)')
    eingabe.add_argument('--nr', type=int, help='die Nummer der Tür in der ersten Messung')
    eingabe.add_argument('--vor', type=float, default=VOR_DER_TUER_M)
    eingabe.add_argument('--hinter', type=float, default=0.45,
                         help=f'wie die Ablaufhilfe (0,45 m; Vorgabe des Werkzeugs '
                              f'{HINTER_DER_TUER_M:.2f} m)')
    wahl = eingabe.parse_args(argv)
    rc = 0
    for name in wahl.ordner:
        ordner = Path(name).expanduser()
        try:
            for zeile in nachrechnen(ordner, wahl.nr, wahl.vor, wahl.hinter):
                print(zeile)
        except (OSError, ValueError, KeyError, TypeError) as fehler:
            print(f'{ordner.name}: nicht lesbar ({fehler})')
            rc = 2
        print()
    return rc


if __name__ == '__main__':
    sys.exit(main())

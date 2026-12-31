#!/usr/bin/env python3
"""Zweitblick ohne KI nachrechnen: Was findet das Nachmessen, wenn ein Hinweis
„Tür ohne Nummer“ auf eine bestimmte Stelle zeigt?

Für jeden Hinweis (Runde, Foto, Seite) den Richtungsbereich bestimmen, dort
mit ``tuer_belegt`` nachmessen wie ``ablauf.nachmessen_im_bereich`` und
ausgeben, was dort neu gefunden und was mit Grund verworfen wurde. Nur Maße
vom Roboter aus; keine Bilder, Scans oder Koordinaten. Ohne ROS, ohne
KI-Rechner.

    python3 zweitblick_nachrechnen.py --runden ORDNER \\
        --hinweis kir0_laufp4:1:links --hinweis kir0_laufp5:1:mitte
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

WURZEL = Path(__file__).resolve().parents[1]
if str(WURZEL) not in sys.path:
    sys.path.insert(0, str(WURZEL))

from lotse.ablauf import (_im_bereich, bereite_vor, hinweis_erklaeren,  # noqa: E402
                          hinweis_text, nachmessen_im_bereich)
from lotse.blickrunde import Blickrunde  # noqa: E402
from lotse.frage import SEITEN  # noqa: E402
from lotse.kandidaten import MITTEN_GLEICH_M, oeffnungen  # noqa: E402


def _komma(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def lies_hinweis(text: str):
    teile = text.rsplit(':', 2)
    if len(teile) != 3 or not teile[1].isdecimal() or teile[2] not in SEITEN:
        raise argparse.ArgumentTypeError(
            f'Hinweis {text!r}: Form RUNDE:FOTO:SEITE, Seite {"/".join(SEITEN)}')
    return teile[0], int(teile[1]), teile[2]


def finde_runde(ordner: Path, name: str) -> Optional[Path]:
    """Genau passender Ordner oder einziger, der mit ``name_`` beginnt."""
    if (ordner / name / 'meta.json').is_file():
        return ordner / name
    treffer = sorted(p for p in ordner.glob(f'{name}_*') if (p / 'meta.json').is_file())
    return treffer[0] if len(treffer) == 1 else None


def rechne(runde: Blickrunde, bild: int, seite: str, anzahl_bilder: int = 8) -> List[str]:
    v = bereite_vor(runde, anzahl_bilder=anzahl_bilder)
    h = hinweis_erklaeren(v, {'bild': bild, 'seite': seite})
    if h is None:
        return [f'  B{bild} gibt es in dieser Runde nicht.']
    zeilen = ['  ' + hinweis_text(h)]
    neu, _, sichtbar = nachmessen_im_bereich(v, [h])
    for o in neu:
        zeilen.append(
            f'  Nachgemessen neu Nr. {o.nr}: {_komma(o.breite_m)} m breit, '
            f'{_komma(o.entfernung_m, 1)} m entfernt, {o.richtung_grad:+.0f}°, frei dahinter '
            f'{_komma(o.tiefe_m)} m' + (' (belegt)' if o.belegt else '')
            + ', in ' + (', '.join(f'B{b}' for b in sichtbar.get(int(o.nr), [])) or 'keinem Foto'))
    if not neu:
        zeilen.append('  Nachgemessen: nichts Neues im Bereich.')
    # was das Nachmessen im Bereich verwarf (mit dem Baustein), je Lücke einmal
    d = v.nachmessbar
    protokoll: List[dict] = []
    oeffnungen(d['winkel'], d['entfernung'], ursprung=d['ursprung'],
               mitten_gleich_m=MITTEN_GLEICH_M, tuer_belegt=True, max_anzahl=10_000,
               protokoll=protokoll)
    gesehen = set()
    for z in sorted(protokoll, key=lambda z: z.get('entfernung_m') or 0.0):
        if (z.get('ergebnis') == 'angeboten' or z.get('richtung_grad') is None
                or not _im_bereich(z['richtung_grad'], h['von_grad'], h['bis_grad'])):
            continue
        schluessel = (round(z['richtung_grad'] / 2.0), round(z['breite_m'], 1), z['ergebnis'])
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        tiefe = z.get('tiefe_m')
        zeilen.append(f'  Mit Baustein verworfen: {_komma(z["breite_m"])} m breit in '
                      f'{_komma(z["entfernung_m"], 1)} m, {z["richtung_grad"]:+.0f}° '
                      f'({z["ergebnis"]}' + (f', frei {_komma(tiefe)} m' if tiefe is not None
                                             else '') + ')')
    return zeilen


def main(argv=None) -> int:
    eingabe = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    eingabe.add_argument('--runden', required=True, type=Path,
                         help='Ordner mit gespeicherten Blickrunden')
    eingabe.add_argument('--hinweis', action='append', type=lies_hinweis, required=True,
                         metavar='RUNDE:FOTO:SEITE')
    eingabe.add_argument('--bilder', type=int, default=8, help='Anzahl Fotos je Blickrunde')
    wahl = eingabe.parse_args(argv)
    fehlt = 0
    for name, bild, seite in wahl.hinweis:
        pfad = finde_runde(wahl.runden, name)
        print(f'=== {name}: B{bild} {seite}')
        if pfad is None:
            print('  Runde nicht gefunden (oder nicht eindeutig).')
            fehlt += 1
            continue
        try:
            for zeile in rechne(Blickrunde.lade(pfad), bild, seite, wahl.bilder):
                print(zeile)
        except ValueError as grund:
            print(f'  Nicht gerechnet: {grund}')
            fehlt += 1
    return 1 if fehlt else 0


if __name__ == '__main__':
    sys.exit(main())

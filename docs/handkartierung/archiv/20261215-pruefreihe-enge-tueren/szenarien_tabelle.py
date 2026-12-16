#!/usr/bin/env python3
"""Vorhandene Szenarien je Variante als Tabelle (aus szenarien.json).

Aufruf: python3 szenarien_tabelle.py [szenarien.json]."""
import json
import sys
from pathlib import Path

DATEI = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('szenarien.json')
V = json.loads(DATEI.read_text(encoding='utf-8'))['varianten']
namen = list(V)
szen = []
for n in namen:
    szen += [s for s in V[n] if s not in szen]


def zelle(x):
    if x is None:
        return '–'
    if not x['gueltig']:
        return 'ungültig'
    teile = ['bestanden' if x['bestanden'] else 'nicht bestanden']
    if x['kriterien_nicht']:
        teile.append('(' + ', '.join(x['kriterien_nicht']) + ')')
    if x['vorbedingungen_nicht']:
        teile.append('[' + ', '.join(x['vorbedingungen_nicht']) + ']')
    teile.append(x['endzustand'] or '–')
    if x['dauer_s']:
        teile.append(f"{x['dauer_s']:.0f} s")
    if x['abstand_m'] is not None:
        teile.append(f"{x['abstand_m'] * 100:.1f} cm")
    if x['kontakt']:
        teile.append('Kontakt')
    if x['monitor']:
        teile.append(f"{x['monitor']} Halte")
    return ' '.join(teile)


print('| Szenario | ' + ' | '.join(namen) + ' |')
print('|---|' + '---|' * len(namen))
for s in szen:
    print(f'| {s} | ' + ' | '.join(zelle(V[n].get(s)) for n in namen) + ' |')
print()
for n in namen:
    L = V[n].values()
    g = [x for x in L if x['gueltig']]
    print(f"- {n}: {len(g)} gültige Läufe, bestanden {sum(x['bestanden'] for x in g)}, "
          f"angekommen {sum(x['endzustand'] == 'success' for x in g)}, "
          f"Kontakt {sum(bool(x['kontakt']) for x in g)}, "
          f"Läufe mit Halt des Kollisionsmonitors {sum(x['monitor'] > 0 for x in g)}")
print()
if 'heute' in V:
    for n in namen:
        if n == 'heute':
            continue
        anders = [s for s in szen if V['heute'].get(s) and V[n].get(s)
                  and V['heute'][s]['gueltig'] and V[n][s]['gueltig']
                  and (V['heute'][s]['bestanden'] != V[n][s]['bestanden']
                       or bool(V['heute'][s]['kontakt']) != bool(V[n][s]['kontakt']))]
        print(f'- {n} anders als heute (bestanden oder Kontakt): ' + (', '.join(anders) or 'keines'))

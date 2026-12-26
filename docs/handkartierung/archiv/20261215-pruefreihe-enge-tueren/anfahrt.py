#!/usr/bin/env python3
"""Wie mittig und wie gerade kam Amadeus an den engen Türen an? (nur lesen)

Je gültiger Fahrt und je Tür bis 0,80 m, die auf dem Weg der Fahrt liegt
(in irgendeiner gelungenen Fahrt desselben Szenarios durchfahren):
- letzte Anfahrt vor der ersten Querung (oder bis zum Ende, wenn nie gequert)
- Versatz quer zur Türmitte und Winkel zur Durchfahrtsrichtung, als der
  Drehpunkt (base_link) 0,60 / 0,45 / 0,35 m vor der Türebene war
- Drehpunkt der Einfahrt: Versatz, als die Fahrtrichtung erstmals bis auf 25 Grad
  zur Durchfahrtsrichtung stand (in der letzten Annäherung)
- durch die Tür: ja/nein

Liest die Laufordner der Prüfreihe (Arbeitsordner der Cloud-Sitzung, nicht
abgelegt). Aufruf: python3 anfahrt.py [anfahrten.json] > anfahrt.txt
Ergebnis abgelegt in anfahrt.txt (PRUEFBERICHT_ENGE_TUEREN.md, Abschnitt 5.10).
"""
import glob
import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

# Ordner, in dem die Laufordner laeufe_* liegen (in der Sitzung der Arbeitsordner)
S = os.environ.get('LAEUFE_ORDNER', '.')
VARIANTEN = {
    'heute': ['gl3', 'n_basis', 'b_heute'],
    'F': ['v3', 'n_v3', 'b_v3'],
    'F+LR': ['v9', 'n_v9', 'b_v9'],
    'F+T': ['a_tw1', 'n_tw1'],
    'F+G+T neu': ['a_tw5', 'n_tw5', 'b_tw5'],
    'F+G+T 1.Bau': ['a_tw2', 'n_tw2'],
    'F+P alt': ['v10', 'n_v10'],
    'F+G+P alt': ['v11', 'n_v11'],
    'F+E': ['a_e1', 'n_e1', 'b_e1'],
    'F+E2': ['a_e2', 'n_e2', 'b_e2'],
    'F+E4': ['a_e4', 'n_e4', 'b_e4'],
}
ABSTAENDE = (0.60, 0.45, 0.35)
NAH_QUER = 0.6
NAH_LAENGS = 1.0
BREITE_MAX = 0.80


def tuer_bezug(tuer, pose):
    """Wie tools/simulation/raumfahrt_tuermessung.tuer_bezug: (Breite, quer,
    längs <= 0 vor der Ebene, Winkel zur Richtung auf die Ebene zu)."""
    x0, x1, y0, y1 = (float(v) for v in tuer)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if x1 - x0 >= y1 - y0:
        u, n0, breite = (1.0, 0.0), (0.0, 1.0), x1 - x0
    else:
        u, n0, breite = (0.0, 1.0), (1.0, 0.0), y1 - y0
    dx, dy = pose[0] - cx, pose[1] - cy
    seite = 1 if dx * n0[0] + dy * n0[1] > 0 else -1
    n = (-n0[0], -n0[1]) if seite > 0 else n0
    laengs = dx * n[0] + dy * n[1]
    quer = dx * u[0] + dy * u[1]
    winkel = (pose[2] - math.atan2(n[1], n[0]) + math.pi) % (2 * math.pi) - math.pi
    return breite, quer, laengs, winkel, seite


def gueltig(ordner):
    try:
        e = json.load(open(ordner + '/ergebnis.json'))
    except (OSError, ValueError):
        return None
    if 'kriterien' not in e or not (e.get('vorbedingungen') or {}).get('stapel_bereit'):
        return None
    return e


def laeufe():
    """(variante, szenario, ordner, ergebnis) je gültiger Fahrt; die Wiederholung
    ersetzt den ungültigen Erstlauf (der dann nicht gültig ist)."""
    for var, reihen in VARIANTEN.items():
        for r in reihen:
            for o in sorted(glob.glob(f'{S}/laeufe_{r}/s*/g4s*')):
                if not os.path.isdir(o):
                    continue
                e = gueltig(o)
                if e is None:
                    continue
                yield var, os.path.basename(o), o, e


def anfahrt(werte, tuer):
    b, *_ = tuer_bezug(tuer, werte[0][1:4])
    z = []
    for w in werte:
        _b, q, l, wi, s = tuer_bezug(tuer, w[1:4])
        z.append((w[0], q, -l, wi, s))
    # erste Querung innerhalb der Öffnung
    ix = None
    for i in range(1, len(z)):
        if z[i][4] != z[i - 1][4] and abs(z[i][1]) < b / 2:
            ix = i
            break
    ende = ix if ix is not None else len(z)
    nah = [i for i in range(ende) if abs(z[i][1]) < NAH_QUER and z[i][2] < NAH_LAENGS]
    if not nah:
        return None
    if ix is not None:
        seite = z[ix - 1][4]
    else:
        # Seite an der nächsten Stelle zur Türmitte
        k = min(nah, key=lambda i: math.hypot(z[i][1], z[i][2]))
        seite = z[k][4]
    nah = [i for i in nah if z[i][4] == seite]
    if not nah:
        return None
    # letzte zusammenhängende Annäherung
    strecke = [nah[-1]]
    for i in reversed(nah[:-1]):
        if strecke[-1] - i > 25:  # Lücke > 0,5 s
            break
        strecke.append(i)
    strecke.reverse()
    aus = {'breite': round(b, 2), 'durch': ix is not None}
    for d in ABSTAENDE:
        treffer = None
        for i in strecke:
            if i + 1 < ende and z[i][2] >= d > z[i + 1][2]:
                treffer = i
        if treffer is not None:
            aus[d] = (z[treffer][1], math.degrees(abs(z[treffer][3])))
    am = min(strecke, key=lambda i: z[i][2])
    aus['naechst'] = (z[am][2], z[am][1], math.degrees(abs(z[am][3])))
    for i in strecke:
        if abs(math.degrees(z[i][3])) <= 25:
            aus['einlenk'] = (z[i][2], z[i][1])
            break
    if ix is not None:
        aus['ebene'] = (z[ix][1], math.degrees(min(abs(z[ix][3]), math.pi - abs(z[ix][3]))))
    return aus


def main():
    alle = list(laeufe())
    noetig = defaultdict(set)
    for _v, sz, _o, e in alle:
        if (e.get('mission') or {}).get('endzustand') == 'success':
            for t in e.get('tueren_durchfahren') or []:
                if t['durchfahren']:
                    noetig[sz].add(t['tuer'])
    szen = {sz for _v, sz, _o, _e in alle}
    ohne = sorted(szen - set(noetig))
    zeilen = []
    for var, sz, o, e in alle:
        if sz not in noetig:
            continue
        try:
            man = json.load(open(o + '/manifest.json'))
            werte = json.load(open(o + '/verlauf.json'))['werte']
        except (OSError, ValueError):
            continue
        t0 = e.get('t_auftrag_s') or 0.0
        werte = [w for w in werte if w[0] >= t0]
        tueren = man['welt']['grundriss']['durchgaenge']
        for k in sorted(noetig[sz]):
            tuer = tueren[k]
            if max(tuer[1] - tuer[0], tuer[3] - tuer[2]) > BREITE_MAX:
                continue
            a = anfahrt(werte, tuer)
            if a is None:
                continue
            a.update({'var': var, 'sz': sz, 'tuer': k,
                      'an': (e.get('mission') or {}).get('endzustand') == 'success'})
            zeilen.append(a)
    if len(sys.argv) > 1:
        json.dump(zeilen, open(sys.argv[1], 'w'), default=str)
    print(f'Szenarien ohne gelungene Fahrt (Tür unbekannt, ausgelassen): {len(ohne)} {ohne}')
    print(f'Anfahrten gesamt: {len(zeilen)}')

    def med(xs):
        return f'{st.median(xs):5.2f}' if xs else '   - '

    for D in ABSTAENDE:
        print(f'\n== Drehpunkt {D:.2f} m vor der Türebene: Versatz |quer| m / Winkel Grad '
              '(Median, Anteil gut = Versatz <= 5 cm und Winkel <= 10 Grad) ==')
        print(f'{"Variante":13s} {"n":>4s} {"durch":>6s} {"|quer|":>6s} {"p80":>5s} '
              f'{"Winkel":>6s} {"p80":>5s} {"gut":>5s} {"durch|gut":>10s} {"durch|sonst":>11s} '
              f'{"nicht erreicht":>14s}')
        for var in VARIANTEN:
            zz = [z for z in zeilen if z['var'] == var]
            m = [z for z in zz if D in z]
            q = sorted(abs(z[D][0]) for z in m)
            w = sorted(z[D][1] for z in m)
            gut = [z for z in m if abs(z[D][0]) <= 0.05 and z[D][1] <= 10]
            sonst = [z for z in m if z not in gut]
            p80 = (lambda xs: f'{xs[int(0.8 * (len(xs) - 1))]:5.2f}' if xs else '   - ')
            print(f'{var:13s} {len(zz):4d} {sum(z["durch"] for z in zz):6d} {med(q)} {p80(q)} '
                  f'{med(w)} {p80(w)} {len(gut):5d} '
                  f'{sum(z["durch"] for z in gut):4d}/{len(gut):<5d} '
                  f'{sum(z["durch"] for z in sonst):5d}/{len(sonst):<5d} '
                  f'{len(zz) - len(m):14d}')

    print('\n== Nach Türbreite (alle Varianten), Drehpunkt 0,45 m ==')
    for b in sorted({z['breite'] for z in zeilen}):
        zz = [z for z in zeilen if z['breite'] == b]
        m = [z for z in zz if 0.45 in z]
        print(f'{b:.2f} m: {len(zz)} Anfahrten, durch {sum(z["durch"] for z in zz)}, '
              f'|quer| Median {med([abs(z[0.45][0]) for z in m])}, '
              f'Winkel Median {med([z[0.45][1] for z in m])}')

    print('\n== Durch die Tür je Fach (alle Varianten, Drehpunkt 0,45 m) ==')
    fq = [(0, .03), (.03, .06), (.06, .10), (.10, .15), (.15, 9)]
    fw = [(0, 5), (5, 10), (10, 20), (20, 40), (40, 181)]
    m = [z for z in zeilen if 0.45 in z]
    print('Versatz:', ' | '.join(
        f'{a:.2f}-{b:.2f}: {sum(z["durch"] for z in m if a <= abs(z[0.45][0]) < b)}'
        f'/{sum(1 for z in m if a <= abs(z[0.45][0]) < b)}' for a, b in fq))
    print('Winkel: ', ' | '.join(
        f'{a}-{b}: {sum(z["durch"] for z in m if a <= z[0.45][1] < b)}'
        f'/{sum(1 for z in m if a <= z[0.45][1] < b)}' for a, b in fw))
    print('Getrennt nach Breite (Versatz-Fächer):')
    for b in sorted({z['breite'] for z in m}):
        mb = [z for z in m if z['breite'] == b]
        print(f'  {b:.2f}:', ' | '.join(
            f'{lo:.2f}-{hi:.2f}: {sum(z["durch"] for z in mb if lo <= abs(z[0.45][0]) < hi)}'
            f'/{sum(1 for z in mb if lo <= abs(z[0.45][0]) < hi)}' for lo, hi in fq))

    print('\n== Einlenken (Fahrtrichtung erstmals bis 25 Grad zur Tür): Abstand vor der '
          'Ebene und Versatz, Median ==')
    for var in VARIANTEN:
        e = [z['einlenk'] for z in zeilen if z['var'] == var and 'einlenk' in z]
        print(f'{var:13s} n={len(e):3d} Abstand {med([x[0] for x in e])} m, '
              f'|Versatz| {med([abs(x[1]) for x in e])} m')

    print('\n== Nicht durchgekommen: nächste Stelle '
          '(Abstand vor Ebene, |Versatz|, Winkel), Median ==')
    for var in VARIANTEN:
        e = [z['naechst'] for z in zeilen if z['var'] == var and not z['durch']]
        print(f'{var:13s} n={len(e):3d} Abstand {med([x[0] for x in e])} m, '
              f'|Versatz| {med([abs(x[1]) for x in e])} m, Winkel {med([x[2] for x in e])}')

    enge_tueren(zeilen)
    tuerweg_gerade(zeilen)


def gut(z, d):
    return d in z and abs(z[d][0]) <= 0.05 and z[d][1] <= 10


def enge_tueren(zeilen):
    eng = [z for z in zeilen if z['breite'] <= 0.69]
    print('\n== Enge Türen (66/69 cm), Drehpunkt 0,45 m vor der Türebene ==')
    print(f'{"Variante":13s} {"n":>3s} {"durch":>5s} {"|quer|":>6s} {"Winkel":>6s} {"gut":>7s} '
          f'{"durch|gut":>9s} {"durch|sonst":>11s}')
    for var in VARIANTEN:
        a = [z for z in eng if z['var'] == var]
        m = [z for z in a if 0.45 in z]
        g = [z for z in m if gut(z, 0.45)]
        s_ = [z for z in m if not gut(z, 0.45)]
        print(f'{var:13s} {len(a):3d} {sum(z["durch"] for z in a):5d} '
              f'{st.median([abs(z[0.45][0]) for z in m]):6.2f} '
              f'{st.median([z[0.45][1] for z in m]):6.1f} '
              f'{len(g):3d}/{len(m):<3d} {sum(z["durch"] for z in g):4d}/{len(g):<4d} '
              f'{sum(z["durch"] for z in s_):5d}/{len(s_):<5d}')
    for d in (0.45, 0.35):
        m = [z for z in eng if d in z]
        g = [z for z in m if gut(z, d)]
        s_ = [z for z in m if not gut(z, d)]
        print(f'alle Varianten, {d:.2f} m: gut {len(g)}/{len(m)}, davon durch '
              f'{sum(z["durch"] for z in g)}; sonst durch {sum(z["durch"] for z in s_)}/{len(s_)}')


def tuerweg_gerade(zeilen):
    """F+G+T neu: Anfahrten an engen Türen, für die der erste Plan der Fahrt laut
    Befund des Türwegs die gerade Strecke hatte (Zuordnung über die Breite +-2 cm)."""
    import re
    reihen = VARIANTEN['F+G+T neu']
    aus = []
    for z in zeilen:
        if z['var'] != 'F+G+T neu' or z['breite'] > 0.69:
            continue
        for r in reihen:
            for o in glob.glob(f'{S}/laeufe_{r}/s*/{z["sz"]}'):
                if gueltig(o) is None:
                    continue
                plaene = []
                for zeile in open(o + '/launch.log', errors='replace'):
                    plan = 'mittig und gerade' in zeile or 'Weg des Planers' in zeile
                    if 'Türweg:' in zeile and plan:
                        m = re.search(r'\((.*)\)\.?\s*$', zeile)
                        plaene.append([] if not m else [
                            (float(t.group(1) + '.' + t.group(2)), t.group(3))
                            for t in (re.match(r'(\d),(\d\d) m (.*)', x.strip())
                                      for x in m.group(1).split(';')) if t])
                if plaene:
                    erst = [g for b, g in plaene[0] if abs(b - z['breite']) <= 0.02]
                    if erst and erst[0] == 'gerade':
                        aus.append(z)
    print('\n== F+G+T neu: enge Türen, für die der Türweg gerade geplant hatte ==')
    for d in (0.45, 0.35):
        m = [z for z in aus if d in z]
        g = [z for z in m if gut(z, d)]
        print(f'{d:.2f} m: n={len(aus)}, durch {sum(z["durch"] for z in aus)}, '
              f'|quer| Median {st.median([abs(z[d][0]) for z in m]):.2f} m, '
              f'Winkel Median {st.median([z[d][1] for z in m]):.1f} Grad, gut {len(g)}/{len(m)}')


if __name__ == '__main__':
    sys.exit(main())

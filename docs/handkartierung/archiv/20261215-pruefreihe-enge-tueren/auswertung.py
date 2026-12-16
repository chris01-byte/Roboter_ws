#!/usr/bin/env python3
"""Prüfreihe enge Türen (KONZEPT 10.30): alle Tabellen des Prüfberichts aus fahrten.json.

Aufruf: python3 auswertung.py [fahrten.json]. Braucht nur numpy.

Zwei Arten von Bereichen (95 %):
- je Fahrt: Ziehen der Fahrten mit Zurücklegen, fester Samen;
- je Grundriss: Die Unterschiede werden je Grundriss summiert; daraus ein
  t-Bereich und ein exakter Vorzeichentest (alle Vorzeichenwechsel der
  Grundriss-Summen). Fahrten desselben Grundrisses hängen zusammen (gleiche
  Türen); die Rechnung je Grundriss ist darum die vorsichtigere."""
import itertools
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

DATEI = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('fahrten.json')
R = json.loads(DATEI.read_text(encoding='utf-8'))['reihen']
SAMEN = 20261215
# Reihenfolge der sechs Türen je Fahrt in fahrten.json (wie in den Manifesten)
RAEUME = ['west', 'norda', 'nordb', 'sueda', 'suedb', 'ost']
T975 = {2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 11: 2.201, 12: 2.179}
SATZ = {'alt': (1, 2, 3, 4), 'neu': (5, 6, 7, 9), 'best': (10, 11, 12, 13)}


def grundriss(szen):
    return int(re.match(r'g4s(\d+)_', szen).group(1))


def noetige_tueren(szen):
    """Türen, durch die die Fahrt muss: die des Startraums und die des Zielraums."""
    a, b = szen.split('_')[1:]
    return RAEUME.index(a), RAEUME.index(b)


def med(werte, stellen=1):
    werte = [w for w in werte if w is not None]
    return round(float(np.median(werte)), stellen) if werte else None


def kennzahlen(laeufe):
    """laeufe: {Fahrt: Zeile aus fahrten.json}"""
    L = list(laeufe.values())
    an = [x for x in L if x['an']]
    fehl = [x for x in L if not x['an']]
    abst = [x['abstand_m'] for x in L if x['abstand_m'] is not None]
    k = Counter(x['klasse'] for x in L)
    dreh = med([x['drehweg_grad'] for x in an], 0)
    noetig, geschafft = Counter(), Counter()
    for s, x in laeufe.items():
        if len(x['tueren']) != 6:
            continue
        for i in noetige_tueren(s):
            breite, durch = x['tueren'][i]
            noetig[breite] += 1
            geschafft[breite] += int(durch)
    aus = {
        'gültige Fahrten': len(L), 'angekommen': len(an),
        'Berührung': sum(x['kontakt'] for x in L),
        'kleinster Abstand [cm]': round(min(abst) * 100, 1) if abst else '–',
        'Abstand je Fahrt, Median [cm]': round(float(np.median(abst)) * 100, 1) if abst else '–',
        'Fahrten unter 5 cm Abstand': sum(1 for a in abst if a < 0.05) if abst else '–',
        'endet mit „Weg versperrt“': k.get('planer', 0),
        'endet mit Abbruch des Reglers': k.get('regler', 0),
        'Lokalisierung verloren': k.get('standort', 0),
        'Fehlfahrten, letzter Abbruch vom Planer': sum(
            1 for x in fehl if x.get('letzter_abbruch') == 'planer'),
        'Fehlfahrten ganz ohne Fahrt (unter 0,1 m)': sum(
            1 for x in fehl if (x['strecke_m'] or 0) < 0.1),
        'Fahrten mit Halt des Kollisionsmonitors': sum(1 for x in L if x['monitor'] > 0),
        'Fahrten mit „collision ahead“': sum(1 for x in L if x['rpp'] > 0),
        'Fahrzeit angekommen, Median [s]': med([x['dauer_s'] for x in an]),
        'Drehweg angekommen, Median [°]': int(dreh) if dreh is not None else '–',
        'Regler-Takt verfehlt (Meldungen)': sum(x.get('regler_takt_verfehlt', 0) for x in L),
    }
    for b in (0.66, 0.69, 0.72):
        aus[f'durch {b:.2f} m (geschafft von nötig)'.replace('.', ',')] = (
            f'{geschafft[b]} von {noetig[b]}' if noetig[b] else '–')
    return aus


ZEILEN = ['gültige Fahrten', 'angekommen', 'Berührung', 'kleinster Abstand [cm]',
          'Abstand je Fahrt, Median [cm]', 'Fahrten unter 5 cm Abstand',
          'Fahrten mit Halt des Kollisionsmonitors', 'Fahrten mit „collision ahead“',
          'endet mit „Weg versperrt“', 'endet mit Abbruch des Reglers', 'Lokalisierung verloren',
          'Fehlfahrten, letzter Abbruch vom Planer', 'Fehlfahrten ganz ohne Fahrt (unter 0,1 m)',
          'durch 0,66 m (geschafft von nötig)', 'durch 0,69 m (geschafft von nötig)',
          'durch 0,72 m (geschafft von nötig)', 'Fahrzeit angekommen, Median [s]',
          'Drehweg angekommen, Median [°]', 'Regler-Takt verfehlt (Meldungen)']


def tabelle(spalten, zeilen=None):
    """spalten: [(Kopf, {Fahrt: Zeile})]"""
    K = [(kopf, kennzahlen(laeufe)) for kopf, laeufe in spalten]
    print('| | ' + ' | '.join(k for k, _ in K) + ' |')
    print('|---|' + '---|' * len(K))
    for z in zeilen or ZEILEN:
        print(f'| {z} | ' + ' | '.join(str(k[z]) for _, k in K) + ' |')
    print()


def bereich(diff, rng, faktor=1.0):
    zieh = [diff[rng.integers(0, len(diff), len(diff))].sum() * faktor for _ in range(5000)]
    return float(np.quantile(zieh, .025)), float(np.quantile(zieh, .975))


def je_grundriss(diff_je_fahrt):
    """{Fahrt: Unterschied} -> (Summen je Grundriss, t-Bereich der Gesamtsumme, p des
    exakten Vorzeichentests, zweiseitig)."""
    g = defaultdict(float)
    for s, d in diff_je_fahrt.items():
        g[grundriss(s)] += d
    v = np.array([g[k] for k in sorted(g)])
    n = len(v)
    halb = T975[n - 1] * v.std(ddof=1) * math.sqrt(n)
    beob = abs(v.sum())
    treffer = sum(1 for z in itertools.product((1, -1), repeat=n)
                  if abs(float((v * np.array(z)).sum())) >= beob - 1e-9)
    return v, v.sum() - halb, v.sum() + halb, treffer / 2 ** n


def zahl(x):
    return f'{x:+.0f}' if abs(x - round(x)) < 1e-9 else f'{x:+.1f}'.replace('.', ',')


def vergleiche(G, szen, paare, rng):
    print('| Vergleich | Unterschied | Bereich je Fahrt | nur die erste kam an | '
          'nur die zweite kam an | je Grundriss | Bereich je Grundriss | p je Grundriss |')
    print('|---|---|---|---|---|---|---|---|')
    for a, b in paare:
        if a not in G or b not in G:
            continue
        d = {s: float(G[a][s]['an']) - float(G[b][s]['an']) for s in szen}
        dv = np.array(list(d.values()))
        u, o = bereich(dv, rng)
        v, gu, go, p = je_grundriss(d)
        print(f'| {a} gegen {b} | {zahl(dv.sum())} | {zahl(u)} bis {zahl(o)} | '
              f'{int((dv > 0).sum())} | {int((dv < 0).sum())} | '
              f'{" ".join(zahl(x) for x in v)} | {gu:+.1f} bis {go:+.1f} | {p:.3f} |'
              .replace('.', ','))
    print()


def kosten(G, szen, a, b):
    """Fahrzeit und Drehweg von a gegen b an den Fahrten, die in beiden ankamen."""
    beide = [s for s in szen if G[a][s]['an'] and G[b][s]['an']
             and G[a][s]['drehweg_grad'] and G[b][s]['drehweg_grad']]
    if not beide:
        return None
    zeit = np.array([G[a][s]['dauer_s'] / G[b][s]['dauer_s'] for s in beide])
    dreh = np.array([G[a][s]['drehweg_grad'] / G[b][s]['drehweg_grad'] for s in beide])
    dz = np.median([G[a][s]['dauer_s'] - G[b][s]['dauer_s'] for s in beide])
    dd = np.median([G[a][s]['drehweg_grad'] - G[b][s]['drehweg_grad'] for s in beide])
    return (len(beide), (np.median(zeit) - 1) * 100, (zeit.mean() - 1) * 100,
            (np.median(dreh) - 1) * 100, (dreh.mean() - 1) * 100, dz, dd)


# --- 1. Alle Reihen auf den Grundrissen 1 bis 4 -------------------------------
print('### Alle Reihen auf den Grundrissen 1 bis 4\n')
alt = [n for n, r in R.items() if r['satz'] == 'alt']
kopf = lambda n: f"{n} ({R[n]['schalter'] or 'heute'}{'' if R[n]['feld_cm'] in (2.5, 5.0) else ', ' + str(R[n]['feld_cm']).replace('.', ',') + ' cm'})"  # noqa: E731
tabelle([(kopf(n), R[n]['laeufe']) for n in alt])

# --- 2. Versuchsplan G x P x LR (alle mit F) ----------------------------------
ZELLEN = ['V3', 'V9', 'V10', 'V6', 'V7', 'V12', 'V11', 'V8']
print('### Versuchsplan: Wirkung je Stellgröße (Ankünfte je 24 Fahrten, mit minus ohne)\n')
szen = sorted(set.intersection(*[set(R[n]['laeufe']) for n in ZELLEN]))
rng = np.random.default_rng(SAMEN)


def wirkung(zellen, schalter, groesse):
    mit = [n for n in zellen if schalter in R[n]['schalter']]
    ohne = [n for n in zellen if schalter not in R[n]['schalter']]
    f = (lambda x: float(x['an'])) if groesse == 'an' else (lambda x: float(x[groesse] > 0))
    M = np.array([[f(R[n]['laeufe'][s]) for s in szen] for n in mit]).mean(axis=0)
    O = np.array([[f(R[n]['laeufe'][s]) for s in szen] for n in ohne]).mean(axis=0)
    d = M - O
    u, o = bereich(d, rng, 24 / len(szen))
    text = f'{d.sum() * 24 / len(szen):+.1f} ({u:+.1f} bis {o:+.1f})'
    if groesse == 'an':
        v = je_grundriss(dict(zip(szen, d)))[0]
        text += ' | ' + ' '.join(f'{x:+.1f}' for x in v)
    return text


print('| Stellgröße | angekommen | je Grundriss 1 bis 4 | Fahrten mit Halt des Kollisionsmonitors |')
print('|---|---|---|---|')
for s, name in (('G', 'Planer-Grenze'), ('P', 'Türanflug-Weg'), ('L', 'Regler-Einstellung (L und R)')):
    print(f"| {name} | {wirkung(ZELLEN, s, 'an')} | {wirkung(ZELLEN, s, 'monitor')} |")
for mit_p in (False, True):
    teil = [n for n in ZELLEN if ('P' in R[n]['schalter']) == mit_p]
    print(f"| Planer-Grenze {'mit' if mit_p else 'ohne'} Türanflug-Weg | {wirkung(teil, 'G', 'an')} | |")
for mit_g in (False, True):
    teil = [n for n in ZELLEN if ('G' in R[n]['schalter']) == mit_g]
    print(f"| Türanflug-Weg {'mit' if mit_g else 'ohne'} Planer-Grenze | {wirkung(teil, 'P', 'an')} | |")
print()
for s, name in (('G', 'Planer-Grenze'), ('P', 'Türanflug-Weg'), ('L', 'Regler-Einstellung')):
    for g, einheit in (('dauer_s', 's'), ('drehweg_grad', '°')):
        w = {True: [], False: []}
        for n in ZELLEN:
            w[s in R[n]['schalter']] += [x[g] for x in R[n]['laeufe'].values() if x['an'] and x[g]]
        print(f"- {name}, {g}: mit {np.median(w[True]):.1f} {einheit} (n={len(w[True])}), "
              f"ohne {np.median(w[False]):.1f} {einheit} (n={len(w[False])})")
print()

print('Strecken der Grundrisse 1 bis 4, die die Reihen mit feinen Feldern, Planer-Grenze und '
      'Türanflug-Weg (V11, V8, V14, V15) deutlich anders lösen als die mit feinen Feldern ohne '
      'Planer-Grenze (V3, V4, V9, V10, V6, V17):\n')
MIT_GP, OHNE_G = ['V11', 'V8', 'V14', 'V15'], ['V3', 'V4', 'V9', 'V10', 'V6', 'V17']
for s in sorted(set.intersection(*[set(R[n]['laeufe']) for n in MIT_GP + OHNE_G])):
    a = sum(R[n]['laeufe'][s]['an'] for n in MIT_GP)
    b = sum(R[n]['laeufe'][s]['an'] for n in OHNE_G)
    if abs(a / len(MIT_GP) - b / len(OHNE_G)) >= 0.6:
        print(f'- {s}: {a} von {len(MIT_GP)} gegen {b} von {len(OHNE_G)}')
print()

# --- 3. Gesamt über beide Grundriss-Sätze --------------------------------------
PAARE = [('heute', 'GL3', 'N-heute'), ('F', 'V3', 'N-V3'), ('F+L', 'V17', 'N-V17'),
         ('F+LR', 'V9', 'N-V9'),
         ('F+P', 'V10', 'N-V10'), ('F+P+LR', 'V6', 'N-V6'), ('F+G+P', 'V11', 'N-V11'),
         ('F+G+P+LR', 'V8', 'N-V8')]
G = {}
for name, a, b in PAARE:
    if a in R and b in R:
        G[name] = dict(R[a]['laeufe'])
        G[name].update(R[b]['laeufe'])
szen = sorted(set.intersection(*[set(v) for v in G.values()]))
alt_s = [s for s in szen if grundriss(s) in SATZ['alt']]
neu_s = [s for s in szen if grundriss(s) in SATZ['neu']]
print(f'### Gesamt über beide Grundriss-Sätze ({len(szen)} gemeinsame gültige Fahrten: '
      f'{len(alt_s)} + {len(neu_s)})\n')
namen = list(G)
print('| | ' + ' | '.join(namen) + ' |')
print('|---|' + '---|' * len(namen))
print(f'| angekommen Grundrisse 1–4 (von {len(alt_s)}) | '
      + ' | '.join(str(sum(G[n][s]['an'] for s in alt_s)) for n in namen) + ' |')
print(f'| angekommen neue Grundrisse (von {len(neu_s)}) | '
      + ' | '.join(str(sum(G[n][s]['an'] for s in neu_s)) for n in namen) + ' |')
K = {n: kennzahlen({s: G[n][s] for s in szen}) for n in namen}
for z in ZEILEN[1:]:
    titel = f'angekommen gesamt (von {len(szen)})' if z == 'angekommen' else z
    print(f'| {titel} | ' + ' | '.join(str(K[n][z]) for n in namen) + ' |')
print('\nJe Grundriss angekommen (von 6; Grundriss 7 von 4):\n')
print('| Grundriss | ' + ' | '.join(namen) + ' |')
print('|---|' + '---|' * len(namen))
for nr in sorted({grundriss(s) for s in szen}):
    print(f'| {nr} | ' + ' | '.join(
        str(sum(G[n][s]['an'] for s in szen if grundriss(s) == nr)) for n in namen) + ' |')

print('\nFahrten nach den Türen, durch die sie müssen (angekommen von Anzahl):\n')
gruppen = {'braucht eine 0,66-m-Tür': [], 'braucht eine 0,69-m-Tür (keine 0,66)': [],
           'nur Türen ab 0,72 m': []}
for s in szen:
    breiten = {G['F'][s]['tueren'][i][0] for i in noetige_tueren(s)}
    schluessel = ('braucht eine 0,66-m-Tür' if 0.66 in breiten else
                  'braucht eine 0,69-m-Tür (keine 0,66)' if 0.69 in breiten else
                  'nur Türen ab 0,72 m')
    gruppen[schluessel].append(s)
print('| | ' + ' | '.join(namen) + ' |')
print('|---|' + '---|' * len(namen))
for titel, liste in gruppen.items():
    print(f'| {titel} | ' + ' | '.join(
        f"{sum(G[n][s]['an'] for s in liste)} von {len(liste)}" for n in namen) + ' |')

print('\nWo die Fehlfahrten enden (nächste Türmitte bis 0,8 m; „ohne Fahrt“ unter 0,1 m Strecke):\n')
orte = ['Tür 0,66 m', 'Tür 0,69 m', 'Tür 0,72 m', 'breitere Tür', 'nicht an einer Tür', 'ohne Fahrt']
zaehl = {n: Counter() for n in namen}
for n in namen:
    for s in szen:
        x = G[n][s]
        if x['an']:
            continue
        e = x.get('ende_naechste_tuer')
        if (x['strecke_m'] or 0) < 0.1:
            zaehl[n]['ohne Fahrt'] += 1
        elif not e or e[1] > 0.8:
            zaehl[n]['nicht an einer Tür'] += 1
        elif e[0] in (0.66, 0.69, 0.72):
            zaehl[n][f'Tür {e[0]:.2f} m'.replace('.', ',')] += 1
        else:
            zaehl[n]['breitere Tür'] += 1
print('| | ' + ' | '.join(namen) + ' |')
print('|---|' + '---|' * len(namen))
print('| Fehlfahrten | ' + ' | '.join(str(sum(zaehl[n].values())) for n in namen) + ' |')
for o in orte:
    print(f'| {o} | ' + ' | '.join(str(zaehl[n][o]) for n in namen) + ' |')

mit_f = [n for n in namen if n != 'heute']
keine = [s for s in szen if not any(G[n][s]['an'] for n in mit_f)]
alle = [s for s in szen if all(G[n][s]['an'] for n in mit_f)]
print(f'\nVon {len(szen)} Strecken löst keine der {len(mit_f)} Varianten mit feinen Feldern: '
      f'{len(keine)} ({", ".join(keine)}); alle lösen: {len(alle)}.')

print(f'\nVergleiche (Unterschied der Ankünfte von {len(szen)}):\n')
rng = np.random.default_rng(SAMEN)
vergleiche(G, szen, (('F', 'heute'), ('F+L', 'F'), ('F+LR', 'F'), ('F+P', 'F'), ('F+P+LR', 'F'),
                     ('F+G+P', 'F'), ('F+LR', 'F+L'), ('F+G+P', 'F+L'), ('F+G+P+LR', 'F'),
                     ('F+G+P', 'F+LR'), ('F+G+P', 'F+P+LR'), ('F+P+LR', 'F+LR'),
                     ('F+G+P+LR', 'F+G+P'), ('F+G+P', 'F+P'), ('F+G+P+LR', 'F+P+LR')), rng)

print('Fahrzeit und Drehweg (nur Fahrten, die in beiden ankamen):\n')
print('| Vergleich | Fahrten | Fahrzeit Median | Fahrzeit Mittel | Drehweg Median | Drehweg Mittel | '
      'Median des Unterschieds |')
print('|---|---|---|---|---|---|---|')
for a, b in ([(n, 'F') for n in namen if n != 'F']
             + [('F+P+LR', 'F+P'), ('F+G+P+LR', 'F+G+P')]):
    k = kosten(G, szen, a, b)
    if k:
        print(f'| {a} gegen {b} | {k[0]} | {k[1]:+.0f} % | {k[2]:+.0f} % | {k[3]:+.0f} % | '
              f'{k[4]:+.0f} % | {k[5]:+.0f} s, {k[6]:+.0f}° |')
print()

# --- 4. Regler-Einstellung aufgeteilt (neue Grundrisse) -------------------------
TEILE = [('F', 'N-V3'), ('F+L', 'N-V17'), ('F+R', 'N-V18'), ('F+L+R', 'N-V9')]
if all(n in R for _, n in TEILE):
    szen4 = sorted(set.intersection(*[set(R[n]['laeufe']) for _, n in TEILE]))
    print(f'### Regler-Einstellung aufgeteilt (neue Grundrisse, {len(szen4)} gemeinsame Fahrten)\n')
    tabelle([(k, {s: R[n]['laeufe'][s] for s in szen4}) for k, n in TEILE])
    rng = np.random.default_rng(SAMEN)
    for a, b in (('N-V17', 'N-V3'), ('N-V18', 'N-V3'), ('N-V9', 'N-V17'), ('N-V9', 'N-V18')):
        d = np.array([float(R[a]['laeufe'][s]['an']) - float(R[b]['laeufe'][s]['an']) for s in szen4])
        u, o = bereich(d, rng)
        print(f'- {a} gegen {b}: {d.sum():+.0f} ({u:+.0f} bis {o:+.0f})')
    print('\nFahrten mit Halt des Kollisionsmonitors, F+L gegen F+LR, je Grundriss-Satz: '
          + '; '.join(f"{t}: {sum(G['F+L'][s]['monitor'] > 0 for s in liste)} gegen "
                      f"{sum(G['F+LR'][s]['monitor'] > 0 for s in liste)}"
                      for t, liste in (('Grundrisse 1 bis 4', alt_s), ('neue', neu_s))))
    print()

# --- 5. Nachprüfungen (nach der Gegenprüfung des Berichts) -----------------------
# Türweg neu (KONZEPT 10.31): T1 = feine Felder + Türweg, T2 = dazu Planer-Grenze
TUERWEG = [('F+T', 'T1', 'N-T1'), ('F+G+T', 'T2', 'N-T2'), ('F+G+T neu', 'T5', 'N-T5')]
T = {}
if any(a in R and b in R for _, a, b in TUERWEG):
    T = {n: G[n] for n in ('heute', 'F', 'F+LR', 'F+P', 'F+G+P')}
    for name, a, b in TUERWEG:
        if a in R and b in R:
            T[name] = dict(R[a]['laeufe'])
            T[name].update(R[b]['laeufe'])
    szen_t = sorted(set.intersection(*[set(v) for v in T.values()]))
    alt_t = [s for s in szen_t if grundriss(s) in SATZ['alt']]
    neu_t = [s for s in szen_t if grundriss(s) in SATZ['neu']]
    print(f'### Neuer Türweg auf den Grundrissen 1 bis 9 ({len(szen_t)} gemeinsame gültige '
          f'Fahrten: {len(alt_t)} + {len(neu_t)})\n')
    namen_t = list(T)
    print('| | ' + ' | '.join(namen_t) + ' |')
    print('|---|' + '---|' * len(namen_t))
    for titel, liste in ((f'angekommen Grundrisse 1–4 (von {len(alt_t)})', alt_t),
                         (f'angekommen neue Grundrisse (von {len(neu_t)})', neu_t)):
        print(f'| {titel} | ' + ' | '.join(
            str(sum(T[n][s]['an'] for s in liste)) for n in namen_t) + ' |')
    K_t = {n: kennzahlen({s: T[n][s] for s in szen_t}) for n in namen_t}
    for z in ZEILEN[1:]:
        titel = f'angekommen gesamt (von {len(szen_t)})' if z == 'angekommen' else z
        print(f'| {titel} | ' + ' | '.join(str(K_t[n][z]) for n in namen_t) + ' |')
    print('\nJe Grundriss angekommen:\n')
    print('| Grundriss | ' + ' | '.join(namen_t) + ' |')
    print('|---|' + '---|' * len(namen_t))
    for nr in sorted({grundriss(s) for s in szen_t}):
        print(f'| {nr} | ' + ' | '.join(
            str(sum(T[n][s]['an'] for s in szen_t if grundriss(s) == nr)) for n in namen_t) + ' |')
    print()
    rng = np.random.default_rng(SAMEN)
    neue = [n for n in ('F+T', 'F+G+T', 'F+G+T neu') if n in T]
    paare_t = [(n, 'F') for n in neue]
    paare_t += [(n, m) for n in neue for m in ('F+LR', 'F+G+P', 'heute')]
    vergleiche(T, szen_t, paare_t, rng)
    print('Fahrzeit und Drehweg (nur Fahrten, die in beiden ankamen):\n')
    for a, b in [(n, 'F') for n in neue]:
        k = kosten(T, szen_t, a, b)
        if k:
            print(f'- {a} gegen {b}: {k[0]} Fahrten, Fahrzeit {k[1]:+.0f} % (Mittel {k[2]:+.0f} %), '
                  f'Drehweg {k[3]:+.0f} % (Mittel {k[4]:+.0f} %), Median des Unterschieds '
                  f'{k[5]:+.0f} s und {k[6]:+.0f}°')
    print()

BEST = [('heute', 'B-heute'), ('F', 'B-V3'), ('F+LR', 'B-V9'), ('F+G+T neu', 'B-T5')]
BEST = [(k, n) for k, n in BEST if n in R]
if len(BEST) >= 2:
    szen5 = sorted(set.intersection(*[set(R[n]['laeufe']) for _, n in BEST]))
    print(f'### Bestätigung auf vier unbenutzten Grundrissen (10 bis 13, {len(szen5)} gemeinsame '
          'gültige Fahrten)\n')
    B = {k: {s: R[n]['laeufe'][s] for s in szen5} for k, n in BEST}
    tabelle(list(B.items()))
    print('Je Grundriss angekommen:\n')
    print('| Grundriss | ' + ' | '.join(B) + ' |')
    print('|---|' + '---|' * len(B))
    for nr in sorted({grundriss(s) for s in szen5}):
        print(f'| {nr} | ' + ' | '.join(
            f"{sum(B[n][s]['an'] for s in szen5 if grundriss(s) == nr)} von "
            f"{sum(1 for s in szen5 if grundriss(s) == nr)}" for n in B) + ' |')
    print()
    rng = np.random.default_rng(SAMEN)
    vergleiche(B, szen5, [(k, 'F') for k in B if k != 'F']
               + [(a, b) for a in ('F+G+T neu',) for b in ('F+LR',) if a in B and b in B], rng)
    print('Fahrzeit und Drehweg (nur Fahrten, die in beiden ankamen):\n')
    for a in B:
        if a in ('F', 'heute'):
            continue
        k = kosten(B, szen5, a, 'F')
        if k:
            print(f'- {a} gegen F: {k[0]} Fahrten, Fahrzeit {k[1]:+.0f} % (Mittel {k[2]:+.0f} %), '
                  f'Drehweg {k[3]:+.0f} % (Mittel {k[4]:+.0f} %), Median des Unterschieds '
                  f'{k[5]:+.0f} s und {k[6]:+.0f}°')
    print()

WDH = [('V3', 'W-V3'), ('N-V3', 'WN-V3')]
if all(b in R for _, b in WDH):
    F1, F2 = {}, {}
    for a, b in WDH:
        F1.update(R[a]['laeufe'])
        F2.update(R[b]['laeufe'])
    gem = sorted(s for s in szen if s in F2)
    print(f'### Wiederholung „feine Felder“ auf den gemeinsamen Fahrten ({len(gem)} in beiden '
          'Reihen gültig)\n')
    tabelle([('F, erste Reihe', {s: F1[s] for s in gem}), ('F, zweite Reihe', {s: F2[s] for s in gem})])
    kipp = [s for s in gem if F1[s]['an'] != F2[s]['an']]
    print(f'In {len(kipp)} von {len(gem)} Fahrten unterscheiden sich die beiden Reihen '
          f"(nur erste kam an: {sum(F1[s]['an'] for s in kipp)}, nur zweite: "
          f"{sum(F2[s]['an'] for s in kipp)}).\n")
    print('Vergleiche gegen das Mittel beider Reihen „feine Felder“ (Unterschied der Ankünfte '
          f'von {len(gem)}):\n')
    M = {n: {s: {'an': float(G[n][s]['an'])} for s in gem} for n in namen}
    M['F (Mittel)'] = {s: {'an': (float(F1[s]['an']) + float(F2[s]['an'])) / 2} for s in gem}
    rng = np.random.default_rng(SAMEN)
    vergleiche(M, gem, (('F (Mittel)', 'heute'), ('F+LR', 'F (Mittel)'), ('F+G+P', 'F (Mittel)'),
                        ('F+P+LR', 'F (Mittel)'), ('F+G+P+LR', 'F (Mittel)'),
                        ('F+L', 'F (Mittel)'), ('F+P', 'F (Mittel)')), rng)
# --- 5b. Alle zwölf Grundrisse zusammen (Grundrisse 1 bis 9 und 10 bis 13) -----------------
if len(BEST) >= 2:
    if all(b in R for _, b in WDH):
        F_acht = M['F (Mittel)']
        gem = sorted(F_acht)
        titel_f = '„F“ auf den ersten acht als Mittel beider Reihen'
    else:
        gem = list(szen)
        F_acht = {s: {'an': float(G['F'][s]['an'])} for s in gem}
        titel_f = 'je eine Reihe'
    print(f'### Alle zwölf Grundrisse zusammen ({len(gem)} + {len(szen5)} Fahrten; {titel_f})\n')
    Z = {}
    for n, quelle in (('heute', G), ('F+LR', G), ('F+G+T neu', T)):
        if n not in quelle or n not in B:
            continue
        Z[n] = {s: {'an': float(quelle[n][s]['an'])} for s in gem if s in quelle[n]}
        Z[n].update({s: {'an': float(B[n][s]['an'])} for s in szen5})
    Z['F'] = dict(F_acht)
    Z['F'].update({s: {'an': float(B['F'][s]['an'])} for s in szen5})
    alle12 = sorted(set.intersection(*[set(v) for v in Z.values()]))
    for n in Z:
        print(f"- {n}: {zahl(sum(Z[n][s]['an'] for s in alle12))[1:]} von {len(alle12)}")
    print()
    rng = np.random.default_rng(SAMEN)
    vergleiche(Z, alle12, [(n, 'F') for n in Z if n != 'F']
               + [(n, 'F+LR') for n in ('F+G+T neu',) if n in Z], rng)

# --- 5c. Einparken (KONZEPT 10.32), alle zwölf Grundrisse ----------------------------
EINPARKEN = [('heute', ('GL3', 'N-heute', 'B-heute')), ('F', ('V3', 'N-V3', 'B-V3')),
             ('F+LR', ('V9', 'N-V9', 'B-V9')), ('F+G+T neu', ('T5', 'N-T5', 'B-T5')),
             ('F+E', ('E1', 'N-E1', 'B-E1')), ('F+E2', ('E2', 'N-E2', 'B-E2')),
             ('F+E4', ('E4', 'N-E4', 'B-E4')), ('F+E5', ('E5', 'N-E5', 'B-E5'))]
EINPARKEN = [(k, r) for k, r in EINPARKEN if all(n in R for n in r)]
if any(k.startswith('F+E') for k, _ in EINPARKEN):
    E = {}
    for k, reihen in EINPARKEN:
        E[k] = {}
        for n in reihen:
            E[k].update(R[n]['laeufe'])
    szen_e = sorted(set.intersection(*[set(v) for v in E.values()]))
    print(f'### Einparken: alle zwölf Grundrisse ({len(szen_e)} gemeinsame gültige Fahrten, '
          'je eine Reihe)\n')
    tabelle([(k, {s: E[k][s] for s in szen_e}) for k in E])
    print('Je Grundriss angekommen:\n')
    print('| Grundriss | ' + ' | '.join(E) + ' |')
    print('|---|' + '---|' * len(E))
    for nr in sorted({grundriss(s) for s in szen_e}):
        print(f'| {nr} | ' + ' | '.join(
            f"{sum(E[k][s]['an'] for s in szen_e if grundriss(s) == nr)} von "
            f"{sum(1 for s in szen_e if grundriss(s) == nr)}" for k in E) + ' |')
    print()
    for teil, nummern in (('Grundrisse 1 bis 9', set(range(1, 10))),
                          ('unbenutzte Grundrisse 10 bis 13', set(range(10, 14)))):
        auswahl = [s for s in szen_e if grundriss(s) in nummern]
        print(f'- {teil} (von {len(auswahl)}): ' + ', '.join(
            f"{k} {sum(E[k][s]['an'] for s in auswahl)}" for k in E))
    print()
    rng = np.random.default_rng(SAMEN)
    vergleiche(E, szen_e, [(k, 'F') for k in E if k != 'F']
               + [(k, 'F+LR') for k in E if k.startswith('F+E')], rng)
    print('Fahrzeit und Drehweg (nur Fahrten, die in beiden ankamen):\n')
    for k in E:
        if not k.startswith('F+E'):
            continue
        for b in ('F', 'F+LR'):
            ko = kosten(E, szen_e, k, b)
            if ko:
                print(f'- {k} gegen {b}: {ko[0]} Fahrten, Fahrzeit {ko[1]:+.0f} % (Mittel '
                      f'{ko[2]:+.0f} %), Drehweg {ko[3]:+.0f} % (Mittel {ko[4]:+.0f} %), '
                      f'Median des Unterschieds {ko[5]:+.0f} s und {ko[6]:+.0f}°')
    print()

# --- 6. Summen ------------------------------------------------------------------
print('### Summen\n')
print('Reihen:', len(R), '| gültige Fahrten:', sum(len(r['laeufe']) for r in R.values()),
      '| Berührungen:', sum(x['kontakt'] for r in R.values() for x in r['laeufe'].values()),
      '| Regler-Takt verfehlt:', sum(x.get('regler_takt_verfehlt', 0) for r in R.values()
                                     for x in r['laeufe'].values()))
fehl = [x for r in R.values() for x in r['laeufe'].values() if not x['an']]
wv = [x for x in fehl if x['klasse'] == 'planer']
print(f'Fehlfahrten: {len(fehl)}; davon enden mit „Weg versperrt“: {len(wv)}, darunter letzter '
      f"Abbruch vom Regler: {sum(1 for x in wv if x.get('letzter_abbruch') == 'regler')}, ganz ohne "
      f"Abbruch des Planers: {sum(1 for x in wv if not x.get('planer_abbrueche'))}.")
print('Rechenzeit (Anteil eines Kerns, Cloud; je Prozess ab 60 s Laufzeit CPU-Zeit durch Laufzeit, '
      'gemittelt; die CPU-Zeit liegt nur in ganzen Sekunden vor):')
for n, r in R.items():
    if r['rechenzeit_kern']:
        print(f"  {n:8} {r['schalter'] or 'heute':6} {r['rechenzeit_kern']}")

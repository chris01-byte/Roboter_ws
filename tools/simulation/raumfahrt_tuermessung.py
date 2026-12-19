#!/usr/bin/env python3
"""Türmessung (KONZEPT 10.27, 2.32): Woran hält der Regler vor engen Stellen an?

Liest eine Reihe der Raumfahrt-Simulation mit Mitschrift des Reglers
(``regler.npz``, seit Commit „sim: Mitschrift der Kollisionsprüfung …“) und
rechnet jede Meldung „detected collision ahead“ von RPP nach:

- Fall ``jetzt``: zur Meldung gibt es keine Vorausschau; RPP veröffentlicht
  keine, wenn schon die jetzige Lage belegt ist. Fall ``voraus``: die
  Vorausschau endet an der belegten Lage.
- Im letzten Abzug der lokalen Kostenkarte davor (2 Hz, bis 0,5 s alt): welche
  tödlichen Zellen liegen unter dem Umriss der gepolsterten Kontur. Wie
  nav2_costmap_2d::FootprintCollisionChecker zählt nur der Umriss (Bresenham
  zwischen den Eckzellen), nicht das Innere.
- Je solche Zelle: liegt in ihr eine echte Hindernisfläche (``wand``) oder
  nicht (``rauschen``: der Laser hat einen Treffer vor die Fläche gelegt), und
  wie weit ist sie von der nächsten Fläche entfernt.
- Echter Abstand der Kontur mit und ohne 2-cm-Polster, Lage zur nächsten Tür
  (lichte Breite, Versatz zur Türmitte, Abstand vor der Türebene, Winkel zur
  Durchfahrtsrichtung).

Dazu die gelungenen Durchfahrten von Türen bis 0,80 m: kleinster Abstand der
gepolsterten Kontur, Versatz und Winkel beim Queren der Türebene.

Nur lesen; Koordinaten sind die der gespielten Wohnung. Aufruf:
    python3 tools/simulation/raumfahrt_tuermessung.py <Ordner der Reihe> [--json Datei]
"""
import argparse
import importlib.util
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
_spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
rs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rs)
from raumfahrt_stoerungen import odom_rahmen_start, rahmen_anwenden  # noqa: E402

# Kontur wie im Produkt (nav2_params_real.yaml footprint) und Polster der lokalen
# Kostenkarte (footprint_padding 0,02; nav2_costmap_2d::padFootprint)
KOERPER = ((-.11, -.23), (.31, -.23), (.31, .23), (-.11, .23))
POLSTER_M = 0.02
KOLLISION = re.compile(r'detected collision ahead')
# Eine Engstelle: so wenig echter Abstand der gepolsterten Kontur
ENG_M = 0.12
# Tür, wenn ihre Mitte so nah an base_link liegt
TUER_NAH_M = 0.8
# Meldungen mit weniger Abstand gehören zu einem Halt
EPISODE_LUECKE_S = 1.5
DURCHFAHRT_BREITE_MAX_M = 0.80


def gepolstert(ecken=KOERPER, polster=POLSTER_M):
    """Wie padFootprint: jede Koordinate um das Polster nach außen."""
    return tuple((x + math.copysign(polster, x), y + math.copysign(polster, y))
                 for x, y in ecken)


GEPOLSTERT = gepolstert()


def bresenham(x0, y0, x1, y1):
    """Zellen einer Linie wie nav2_util::LineIterator (Bresenham), beide Enden dabei."""
    zellen = []
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        zellen.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
    return zellen


def umriss_zellen(pose, kopf, ecken=GEPOLSTERT):
    """Zellen (Spalte, Zeile) des Umrisses im Gitter eines Abzugs (pose im Rahmen
    odom; kopf = (t, Ursprung x, Ursprung y, Auflösung, Breite, Höhe)); worldToMap
    rundet wie Costmap2D ab (int nach der Division)."""
    _t, ox, oy, aufl, _b, _h = kopf
    x, y, g = pose
    c, s = math.cos(g), math.sin(g)
    z = [(int((x + c * a - s * b - ox) / aufl), int((y + s * a + c * b - oy) / aufl))
         for a, b in ecken]
    aus = []
    for i in range(len(z)):
        aus += bresenham(*z[i], *z[(i + 1) % len(z)])
    return set(aus)


def tuer_bezug(tuer, pose):
    """(lichte Breite, Versatz quer zur Türmitte, Abstand längs (< 0: vor der
    Türebene), Winkel zur Durchfahrtsrichtung) einer Türöffnung [x0, x1, y0, y1]."""
    x0, x1, y0, y1 = (float(v) for v in tuer)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if x1 - x0 >= y1 - y0:
        u, n0, breite = (1.0, 0.0), (0.0, 1.0), x1 - x0
    else:
        u, n0, breite = (0.0, 1.0), (1.0, 0.0), y1 - y0
    dx, dy = pose[0] - cx, pose[1] - cy
    n = (-n0[0], -n0[1]) if dx * n0[0] + dy * n0[1] > 0 else n0
    laengs = dx * n[0] + dy * n[1]
    quer = dx * u[0] + dy * u[1]
    winkel = (pose[2] - math.atan2(n[1], n[0]) + math.pi) % (2 * math.pi) - math.pi
    return breite, quer, laengs, winkel


def nach_welt(rahmen, x, y):
    """Punkt im Rahmen odom -> Welt (Umkehrung von p_odom = R(th) p_welt + t)."""
    th, tx, ty = rahmen
    c, s = math.cos(-th), math.sin(-th)
    x, y = x - tx, y - ty
    return c * x - s * y, s * x + c * y


def lage_nach_welt(rahmen, pose):
    """Lage (x, y, Gier) im Rahmen odom -> Welt."""
    x, y = nach_welt(rahmen, pose[0], pose[1])
    return x, y, (pose[2] - rahmen[0] + math.pi) % (2 * math.pi) - math.pi


def zelle_art(zelle, kopf, rahmen, hindernisse):
    """('wand', 0.0), wenn in der Zelle eine Hindernisfläche liegt, sonst
    ('rauschen', Abstand der Zelle zur nächsten Fläche)."""
    _t, ox, oy, aufl, _b, _h = kopf
    mx, my = nach_welt(rahmen, ox + (zelle[0] + 0.5) * aufl, oy + (zelle[1] + 0.5) * aufl)
    halb = aufl / 2
    quadrat = ((-halb, -halb), (halb, -halb), (halb, halb), (-halb, halb))
    abstand = rs.kontur_freiraum((mx, my, -rahmen[0]), hindernisse, quadrat)
    return ('wand', 0.0) if abstand <= 0.0 else ('rauschen', round(abstand, 3))


def _lage_bei(werte, t):
    ts = np.asarray([w[0] for w in werte])
    i = int(np.clip(np.searchsorted(ts, t), 1, len(werte) - 1))
    return werte[i - 1] if abs(ts[i - 1] - t) < abs(ts[i] - t) else werte[i]


def _welt_manifest(ordner: Path) -> dict:
    for name in ('welt_aus.json', 'manifest.json'):
        if (ordner / name).exists():
            m = json.loads((ordner / name).read_text(encoding='utf-8'))
            if 'welt' in m:
                return m
    raise FileNotFoundError(f'{ordner}: keine Welt (welt_aus.json oder manifest.json)')


def _gueltig(ordner: Path):
    erg = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    if 'kriterien' not in erg or not (erg.get('vorbedingungen') or {}).get('stapel_bereit'):
        return None
    return erg


def halte_eines_laufs(ordner: Path):
    """Je Meldung „detected collision ahead“ eine Zeile; None ohne gültigen Lauf oder
    ohne Mitschrift."""
    ordner = Path(ordner)
    erg = _gueltig(ordner)
    if erg is None or not (ordner / rs.REGLER_DATEI).exists():
        return None
    verlauf = json.loads((ordner / 'verlauf.json').read_text(encoding='utf-8'))
    man = _welt_manifest(ordner)
    werte = verlauf['werte']
    start = werte[0][1:4]
    welt = rs.welt_bauen(man, start)
    hindernisse = welt.alle_hindernisse()
    rahmen = odom_rahmen_start(start)
    mit = rs.regler_mitschrift_lesen(ordner / rs.REGLER_DATEI)
    boegen, karten = mit['boegen'], mit['karten']
    kt = np.asarray([k[0][0] for k in karten])
    bt = boegen[:, 0] if len(boegen) else np.zeros(0)
    zeiten = []
    for zeile in (ordner / 'launch.log').read_text(encoding='utf-8', errors='replace').splitlines():
        m = rs.LOG_ZEILE.match(zeile.strip())
        if m and KOLLISION.search(m.group('text')):
            zeiten.append(float(m.group('zeit')) - erg['beginn_wand'])
    befehle = verlauf['befehle'].get('/cmd_vel_nav_raw') or []
    tueren = man['welt']['grundriss']['durchgaenge']
    r_max = max(math.hypot(*p) for p in GEPOLSTERT)
    halte = []
    for t in zeiten:
        z = _lage_bei(werte, t)
        pose_w = tuple(z[1:4])
        pose_o = rahmen_anwenden(rahmen, pose_w)
        i = int(np.searchsorted(kt, t)) - 1
        if i < 0:
            continue
        kopf, zellen = karten[i]
        breite = int(kopf[4])
        toedlich = {(int(c % breite), int(c // breite)) for c in zellen}
        j = np.flatnonzero((bt <= t + 0.01) & (bt >= t - 0.04))
        bogen = boegen[j[-1]] if len(j) else None
        treffer = set()
        geprueft = None
        if bogen is None:
            fall = 'jetzt'
            treffer = umriss_zellen(pose_o, kopf) & toedlich
        else:
            fall = 'voraus'
            if bogen[1] > 0:
                xl, yl = float(bogen[8]), float(bogen[9])
                bef = [b for b in befehle if b[0] <= t]
                v, w = (bef[-1][1], bef[-1][2]) if bef else (0.0, 0.0)
                if math.hypot(xl - pose_o[0], yl - pose_o[1]) < 0.01:
                    dth = 2.0 * math.sin((kopf[3] / 2) / r_max)
                    kand = [(xl, yl, pose_o[2] + dth), (xl, yl, pose_o[2] - dth)]
                else:
                    dt = kopf[3] / max(abs(v), 1e-3)
                    kand = [(xl, yl, pose_o[2] + w * dt * float(bogen[1]))]
                geprueft = kand[0]
                for k in kand:
                    treffer = umriss_zellen(k, kopf) & toedlich
                    if treffer:
                        geprueft = k
                        break
        arten = [zelle_art(c, kopf, rahmen, hindernisse) for c in sorted(treffer)]
        tuer = min(tueren, key=lambda d: math.hypot(pose_w[0] - (d[0] + d[1]) / 2,
                                                   pose_w[1] - (d[2] + d[3]) / 2))
        b_, quer, laengs, winkel = tuer_bezug(tuer, pose_w)
        halte.append({
            't': round(t, 2), 'fall': fall, 'zellen': arten,
            'abzug_alter_s': round(t - kopf[0], 2),
            'frei_gepolstert_m': round(rs.kontur_freiraum(pose_w, hindernisse, GEPOLSTERT), 3),
            'frei_koerper_m': round(rs.kontur_freiraum(pose_w, hindernisse, KOERPER), 3),
            # echter Abstand an der vorausgeschauten Lage (nur Fall voraus)
            'frei_voraus_gepolstert_m': (None if geprueft is None else round(
                rs.kontur_freiraum(lage_nach_welt(rahmen, geprueft), hindernisse, GEPOLSTERT), 3)),
            'tuer_m': round(b_, 2), 'tuer_abstand_m': round(math.hypot(quer, laengs), 2),
            'quer_m': round(quer, 3), 'laengs_m': round(laengs, 3),
            'winkel_grad': round(math.degrees(winkel), 1)})
    return {'lauf': ordner.name, 'ende': (erg.get('mission') or {}).get('endzustand'),
            'start_gier_grad': round(math.degrees(start[2]), 1), 'halte': halte}


def episoden(halte, luecke=EPISODE_LUECKE_S):
    """Meldungen mit weniger als ``luecke`` Abstand -> ein Halt (Liste von Listen)."""
    aus = []
    for h in halte:
        if aus and h['t'] - aus[-1][-1]['t'] <= luecke:
            aus[-1].append(h)
        else:
            aus.append([h])
    return aus


def durchfahrten_eines_laufs(ordner: Path):
    """Je Querung einer Türebene (Tür bis DURCHFAHRT_BREITE_MAX_M) innerhalb der
    Öffnung: Breite, Versatz, Winkel zur Durchfahrtsrichtung und kleinster echter
    Abstand der gepolsterten Kontur in ±0,45 m um die Türebene."""
    ordner = Path(ordner)
    if _gueltig(ordner) is None:
        return []
    verlauf = json.loads((ordner / 'verlauf.json').read_text(encoding='utf-8'))
    man = _welt_manifest(ordner)
    werte = verlauf['werte']
    welt = rs.welt_bauen(man, werte[0][1:4])
    hindernisse = welt.alle_hindernisse()
    aus = []
    for tuer in man['welt']['grundriss']['durchgaenge']:
        breite = rs.tuer_breite(tuer)
        if breite > DURCHFAHRT_BREITE_MAX_M:
            continue
        entlang_x = tuer[1] - tuer[0] >= tuer[3] - tuer[2]
        mitte = (tuer[2] + tuer[3]) / 2 if entlang_x else (tuer[0] + tuer[1]) / 2
        vorher = None
        for z in werte[::2]:
            _b, quer, _l, winkel = tuer_bezug(tuer, z[1:4])
            seite = math.copysign(1.0, (z[2] if entlang_x else z[1]) - mitte)
            if vorher is not None and seite != vorher and abs(quer) < breite / 2:
                fenster = [w for w in werte if abs(w[0] - z[0]) <= 4.0
                           and abs(tuer_bezug(tuer, w[1:4])[2]) <= 0.45]
                frei = [rs.kontur_freiraum(w[1:4], hindernisse, GEPOLSTERT)
                        for w in fenster[::3]]
                # Winkel zur Durchfahrtsrichtung beim Queren (die Richtung kippt an
                # der Ebene, darum Abweichung von 0 oder 180 Grad)
                abw = min(abs(winkel), math.pi - abs(winkel))
                aus.append({'lauf': ordner.name, 'tuer_m': round(breite, 2),
                            'quer_m': round(quer, 3), 'winkel_grad': round(math.degrees(abw), 1),
                            'min_gepolstert_m': round(min(frei), 3) if frei else None})
            vorher = seite
    return aus


def bericht(reihe: Path) -> dict:
    """Halte an Engstellen und Durchfahrten einer Reihe zusammengefasst."""
    reihe = Path(reihe)
    laeufe, durch = [], []
    for ordner in sorted(p.parent for p in reihe.glob('**/ergebnis.json')):
        r = halte_eines_laufs(ordner)
        if r is not None:
            laeufe.append(r)
            durch += durchfahrten_eines_laufs(ordner)
    halte, stat = [], Counter()
    for r in laeufe:
        for ep in episoden(r['halte']):
            h = ep[0]
            if h['frei_gepolstert_m'] > ENG_M:
                stat['halt_nicht_eng'] += 1
                continue
            ort = (f"tuer_{h['tuer_m']:.2f}" if h['tuer_abstand_m'] <= TUER_NAH_M
                   else 'sonst_eng')
            stat[ort] += 1
            for x in ep:
                stat['meldung_' + x['fall']] += 1
                stat['meldung_ohne_zelle'] += not x['zellen']
                for art, _d in x['zellen']:
                    stat['zelle_' + art] += 1
            halte.append(dict(h, lauf=r['lauf'], ende=r['ende'], meldungen=len(ep), ort=ort))
    rausch = [d for r in laeufe for ep in episoden(r['halte'])
              if ep[0]['frei_gepolstert_m'] <= ENG_M
              for x in ep for art, d in x['zellen'] if art == 'rauschen']
    return {'laeufe': len(laeufe),
            'angekommen': sum(1 for r in laeufe if r['ende'] == 'success'),
            'halte_eng': halte, 'zaehler': dict(stat),
            'rauschen_abstand_m': (np.round(np.quantile(rausch, [0, .5, .9, 1]), 3).tolist()
                                   if rausch else []),
            'durchfahrten': durch}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('reihe', type=Path)
    p.add_argument('--json', type=Path, default=None)
    a = p.parse_args(argv)
    b = bericht(a.reihe)
    if a.json:
        a.json.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"Läufe {b['laeufe']}, angekommen {b['angekommen']}; {b['zaehler']}")
    frei = [h['frei_gepolstert_m'] for h in b['halte_eng']]
    if frei:
        print('Halte an Engstellen: %d; echter Abstand gepolstert min %.3f Median %.3f max %.3f'
              % (len(frei), min(frei), float(np.median(frei)), max(frei)))
    print('Rauschzellen, Abstand zur Fläche (min, Median, 90 %, max):', b['rauschen_abstand_m'])
    for h in b['halte_eng']:
        print(f"  {h['lauf']:18} {h['ort']:10} {h['fall']:6} n={h['meldungen']:3d} "
              f"gepolstert {h['frei_gepolstert_m']:.3f} voraus {h['frei_voraus_gepolstert_m']} "
              f"quer {h['quer_m']:+.3f} "
              f"winkel {h['winkel_grad']:+6.1f} {h['ende']}")
    for d in b['durchfahrten']:
        print(f"  Durchfahrt {d['lauf']:18} Tür {d['tuer_m']:.2f} quer {d['quer_m']:+.3f} "
              f"winkel {d['winkel_grad']:4.1f} gepolstert min {d['min_gepolstert_m']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())

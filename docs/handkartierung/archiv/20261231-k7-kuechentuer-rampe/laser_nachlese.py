#!/usr/bin/env python3
"""Nachlese zu K-7: Messfehler des Lasers zählen und zwei Stellen aus Fahrt 2 ansehen.

Liest nur eine vorhandene Fahraufzeichnung (/scan_normiert, /odom, /tf_static, dazu, was
tuer_messung.py braucht). Startet nichts, sendet nichts, schreibt nichts. Ausgabe: nur Zahlen,
keine Koordinaten.

Aufruf im Ordner der Arbeitskopie, mit geladener ROS-Umgebung:

    python3 docs/handkartierung/archiv/20261231-k7-kuechentuer-rampe/laser_nachlese.py AUFZEICHNUNG

1) Messfehler im Stand: verlorene Strahlen und Punkte „in der Luft“ neben Kanten.
   „Regel HomeMy“ rechnet wie measuring_faults in HomeMy (lidar_check_core.py): jeder Wert
   zwischen der nahen und der fernen Fläche. Sie zählt auch echte Flächen mit, etwa die Laibung
   einer Tür. „Springend“ zählt nur Punkte ohne Nachbarstrahl näher als 10 cm und lässt Strahlen
   aus, die ruhig immer denselben Zwischenwert messen (dort ist eine Fläche). Beide Anteile
   gelten für vier Strahlen je Kante. Geprüft im erfundenen Raum mit bekannter Wahrheit (0; 2,5;
   5; 12,5 und 25 %): Regel HomeMy 6; 8; 10; 17 und 29 %, „springend“ 0,1; 2; 5; 11 und 24 %. In
   einer Aufnahme unserer Simulation, die keine solchen Punkte kennt: 41 % und 0,0 %.
2) Enge Türen: Scans, in denen dort etwas stand (ab 8 cm schmaler als die Karte), nach Zeit
   gruppiert. Ein Mensch gibt eine lange Gruppe, ein Messfehler einzelne Scans.
3) Was näher als 3 cm an die gepolsterte Kontur kam, ebenso gruppiert, mit seiner Größe.
"""
import functools
import math
import sys
import warnings
from pathlib import Path

sys.dont_write_bytecode = True
ARBEITSKOPIE = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ARBEITSKOPIE / 'tools' / 'kartierung'))

import numpy as np  # noqa: E402

print = functools.partial(print, flush=True)

SPRUNG_M = 0.30        # so weit liegen beide Flächen an einer Kante mindestens auseinander
FREI_M = 0.08          # so weit weg von beiden Flächen hängt ein Punkt in der Luft
EIGEN_M = 0.30         # näher stehen nur eigene Teile
NACHBAR_M = 0.10       # ein Nachbarstrahl so nah: eine Fläche, kein einzelner Punkt
RUHIG_ANTEIL = 0.30    # misst ein Strahl so oft einen Zwischenwert ...
RUHIG_M = 0.08         # ... und streut dabei weniger als so viel, ist dort eine Fläche
STEHT_MPS = 0.005
PHASE_S = 12.0
HOECHSTENS = 600
GRUPPE_S = 0.35


def messfehler(feld, rmin, rmax) -> dict:
    """feld: eine Zeile je Umdrehung, alle auf demselben Raster, Roboter steht."""
    feld = np.asarray(feld, dtype=float)
    da = np.isfinite(feld) & (feld >= rmin) & (feld <= rmax)
    werte = np.where(da, feld, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        mitte = np.where(da.mean(0) >= 0.5, np.nanmedian(werte, 0), np.nan)
    n, sah = feld.shape[1], np.isfinite(mitte)
    with np.errstate(invalid='ignore'):
        weit = np.abs(np.roll(mitte, 2) - np.roll(mitte, -3)) > SPRUNG_M
        allein = (~(np.abs(werte - np.roll(werte, 1, 1)) < NACHBAR_M)
                  & ~(np.abs(werte - np.roll(werte, -1, 1)) < NACHBAR_M))
    alle, einzeln = [], []
    for start in np.flatnonzero(weit & ~np.roll(weit, 1) & ~np.roll(weit, 2)
                                & ~np.roll(weit, 3)):
        laenge = 1
        while laenge <= 10 and weit[np.arange(start + laenge, start + laenge + 3) % n].any():
            laenge += 1
        fenster = np.arange(start - 2, start + laenge + 3) % n
        nah, fern = sorted(mitte[fenster[[0, -1]]])
        if laenge > 10 or not math.isfinite(nah + fern) or nah < EIGEN_M or fern - nah <= SPRUNG_M:
            continue
        luft = da[:, fenster] & (feld[:, fenster] > nah + FREI_M) & (feld[:, fenster] < fern - FREI_M)
        norm = 4 * len(feld) * da[:, fenster].mean() * (fern - nah - 2 * FREI_M) / (fern - nah)
        alle.append(luft.sum() / norm)
        for spalte in np.flatnonzero(luft.mean(0) >= RUHIG_ANTEIL):
            unten, oben = np.percentile(feld[luft[:, spalte], fenster[spalte]], [10, 90])
            if oben - unten < RUHIG_M:
                luft[:, spalte] = False
        einzeln.append((luft & allein[:, fenster]).sum() / norm)
    return {'verloren': float(1 - da[:, sah].mean()) if sah.any() else math.nan,
            'luft': float(np.mean(alle)) if alle else math.nan,
            'luft_springend': float(np.mean(einzeln)) if einzeln else math.nan,
            'kanten': len(alle), 'umdrehungen': len(feld)}


def gruppen(zeiten) -> list:
    aus = []
    for t in zeiten:
        if aus and t - aus[-1][-1] <= GRUPPE_S:
            aus[-1].append(t)
        else:
            aus.append([t])
    return aus


def main() -> int:
    import raumfahrt_messung as rm
    import tuer_messung as tm
    pfad = Path(sys.argv[1])
    erste, odom_t, odom_v, scans, tf = math.inf, [], [], [], rm.TfBaum()
    for thema, m, t in rm._leser(pfad, ['/tf_static', '/odom', '/scan_normiert']):
        erste = min(erste, t)
        if thema == '/odom':
            v = m.twist.twist
            odom_t.append(rm.zeit_s(m.header.stamp))
            odom_v.append(math.hypot(v.linear.x, v.linear.y) + 0.2 * abs(v.angular.z))
        elif thema == '/tf_static':
            for r in m.transforms:
                p = r.transform.translation
                tf.statisch_setzen(r.header.frame_id.lstrip('/'), r.child_frame_id.lstrip('/'),
                                   p.x, p.y, rm.gier_aus(r.transform.rotation))
        else:
            scans.append((rm.zeit_s(m.header.stamp), np.asarray(m.ranges, np.float32), m))
            m.ranges, m.intensities = [], []
    tf.fertig()
    zeit = np.array([s[0] for s in scans])
    steht = np.interp(zeit, odom_t, odom_v) < STEHT_MPS
    print(f'Laser-Nachlese 1: {len(scans)} Umdrehungen in {zeit[-1] - zeit[0]:.0f} s, '
          f'{len(scans[0][1])} Strahlen')

    print(f'1) Messfehler im Stand (Phasen ab {PHASE_S:.0f} s, je höchstens {HOECHSTENS} Umdrehungen)')
    kanten = np.flatnonzero(np.diff(np.concatenate([[0], steht.astype(int), [0]])))
    alle = []
    for a, b in zip(kanten[::2], kanten[1::2]):
        if zeit[b - 1] - zeit[a] < PHASE_S:
            continue
        a, b = a + 10, min(b - 5, a + 10 + HOECHSTENS)
        e = messfehler(np.stack([s[1] for s in scans[a:b]]), scans[a][2].range_min,
                       scans[a][2].range_max)
        alle.append(e)
        print(f"  ab {zeit[a] - erste:5.0f} s: {e['umdrehungen']} Umdrehungen, {e['kanten']} Kanten; "
              f"verloren {100 * e['verloren']:.2f} %; in der Luft nach Regel HomeMy "
              f"{100 * e['luft']:.1f} %, springend {100 * e['luft_springend']:.1f} %")
    if alle:
        u = np.array([e['umdrehungen'] for e in alle], float)
        k = u * np.array([e['kanten'] for e in alle], float)

        def mittel(name, gewicht):
            w = np.array([e[name] for e in alle])
            ok = np.isfinite(w) & (gewicht > 0)
            return 100 * float(np.average(w[ok], weights=gewicht[ok])) if ok.any() else math.nan
        print(f"  zusammen: verloren {mittel('verloren', u):.2f} %; in der Luft nach Regel HomeMy "
              f"{mittel('luft', k):.1f} %, springend {mittel('luft_springend', k):.1f} %; "
              f"{int(sum(e['kanten'] for e in alle))} Kanten")

    print('2) Enge Türen: Scans, in denen dort etwas stand (ab 8 cm schmaler als die Karte)')
    reihen, vorher = [], tm.anfahrt_auswerten

    def merken(tuer, zeilen, *rest):
        reihen.append((tuer, zeilen))
        return vorher(tuer, zeilen, *rest)
    tm.JE_SEKUNDE, tm.anfahrt_auswerten = 20.0, merken
    tm.auswerten(pfad)
    for tuer, zeilen in sorted(reihen, key=lambda x: x[1][0]['t']):
        neu = [z['t'] for z in zeilen if z['neu'] >= 0.08]
        teile = [f'{g[0] - erste:.1f} s ({len(g)} Scans, {g[-1] - g[0]:.1f} s)' for g in gruppen(neu)]
        print(f"  ab {zeilen[0]['t'] - erste:5.0f} s, Tür {tuer['breite']:.2f} m: {len(neu)} von "
              f"{len(zeilen)} Scans, {len(teile)} Gruppe(n): " + (', '.join(teile[:16]) or '–'))

    print('3) Näher als 3 cm an der gepolsterten Kontur, in Fahrt oder kurz danach')
    laser = tf.lage(rm.BASIS, scans[0][2].header.frame_id.lstrip('/'), scans[0][0])[0]
    hinten, vorn, halb = rm.KONTUR_RECHTECK
    nah = []
    for (t, r, m), s in zip(scans, steht):
        if not ((r >= m.range_min) & (r < 0.7)).any():
            continue
        p = rm.in_karte(rm.scan_lokal(m.angle_min, m.angle_increment, r, m.range_min, m.range_max,
                                      0.7), laser)
        if not len(p):
            continue
        d = np.maximum(np.maximum(hinten - p[:, 0], p[:, 0] - vorn), np.abs(p[:, 1]) - halb)
        q = p[d < 0.03]
        if len(q):
            nah.append((t, len(q), int((d < 0).sum()), float(np.ptp(q[:, 0])),
                        float(np.ptp(q[:, 1])), q[:, 1].mean() > 0, bool(s)))
    gezeigt = 0
    for g in gruppen([x[0] for x in nah]):
        z = [x for x in nah if g[0] <= x[0] <= g[-1]]
        if len(z) < 5 and not any(x[2] for x in z):
            continue
        gezeigt += 1
        print(f"  {g[0] - erste:7.1f} s: {len(z)} Scans in {g[-1] - g[0]:.1f} s, "
              f"{'links' if np.mean([x[5] for x in z]) > 0.5 else 'rechts'}; Punkte je Scan im Mittel "
              f"{np.mean([x[1] for x in z]):.1f}, davon in der Kontur {np.mean([x[2] for x in z]):.1f}; "
              f"Ausdehnung längs {100 * np.median([x[3] for x in z]):.0f} cm, quer "
              f"{100 * np.median([x[4] for x in z]):.0f} cm; {sum(x[6] for x in z)} Scans im Stand")
    if not gezeigt:
        print('  nichts')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

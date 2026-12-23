#!/usr/bin/env python3
r"""Enge Türen in einer Aufzeichnung nachmessen (KONZEPT 10.44).

Liest eine fertige Aufzeichnung von ``raumfahrt_messung.py aufzeichnen`` und
gibt je Anfahrt einer engen Tür **nur Zahlen** aus, keine Koordinaten:

- Hätte der Laser die Mittellinie des Durchgangs gemessen? Mit der Regel bis
  K-6w (Rand der Lücke höchstens 10 cm neben der Karte) und mit der heutigen
  (``robot_navigation.einparken``), an denselben Scans.
- Wie breit maß er die Tür, und bei wie vielen Scans hätte er geglaubt, dort stehe
  etwas (deutlich schmaler als eben noch), und gewartet? Bei leerer Tür: keinem.
- Kam er hindurch, wie lange stand er dabei, wie dicht vor der Tür?
- Rutschen an der Schwelle: seitlich, was sich seine Lage zur gemessenen
  Mitte ändert, ohne dass die Odometrie es weiß; längs, wie viel Weg die Räder
  zählten und wie viel er laut Karte vorankam.

Nur lesend, kein ROS-Knoten; braucht rosbag2_py und die Pakete dieses Stands
(robot_navigation im PYTHONPATH). Aufruf am Jetson::

    source /opt/ros/humble/setup.bash && source install/setup.bash
    python3 tools/kartierung/tuer_messung.py "$D/aufz" --json "$D/tueren.json"

Mehrere Aufzeichnungen nacheinander gehen auch; am Ende steht dann die Summe über alle.
"""

import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

HIER = Path(__file__).resolve().parent
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))

import raumfahrt_messung as rm  # noqa: E402

STAND = 'Stand der Auswertung tuer_messung 1'
SCAN_THEMA = '/scan_normiert'
# Regel bis K-6w (KONZEPT 2.49): kein Rand der Lücke weiter als so neben der Karte
ALT_RAND_M = 0.10
# Anfahrt: so weit vor (negativ) und hinter der Mitte, höchstens so weit daneben und so
# schräg zur Achse; zählt nur, wenn er näher als NAH_VOR_M herankam
ANFAHRT_VON_M, ANFAHRT_BIS_M = -1.2, 0.45
DANEBEN_M, SCHRAEG_RAD = 0.40, 0.60
NAH_VOR_M = -0.80
PAUSE_S = 5.0                  # so lange ohne passenden Scan: neue Anfahrt
JE_SEKUNDE = 4.0               # so viele Scans je Sekunde rechnen
SCHWELLE_M = 0.25              # Antriebsachse so weit um die Türmitte: dort liegt die Schwelle
STEHT_MPS = 0.005
PUNKTE_BIS_M = 3.0


def einparken():
    """robot_navigation.einparken und tuerweg aus dem Quellbaum oder der Installation."""
    try:
        from robot_navigation import einparken as ep, tuerweg as tw
    except ImportError:
        sys.path.insert(0, str(HIER.parents[1] / 'src' / 'robot_navigation'))
        from robot_navigation import einparken as ep, tuerweg as tw
    return ep, tw


def tueren_aus_wegen(karte, wege) -> list:
    """Enge Türen der Karte, durch die einer der Wege führt, je Richtung einmal. Der Planer
    schickt unterwegs denselben Weg immer wieder: gerechnet wird einer je Start (auf 1 m) und
    Ziel (auf 0,3 m)."""
    ep, tw = einparken()
    aus, bekannt = [], set()
    for weg in wege:
        if len(weg) < 3:
            continue
        art = (tuple(round(v) for v in weg[0]), tuple(round(v / 0.3) for v in weg[-1]))
        if art in bekannt:
            continue
        bekannt.add(art)
        for st in tw.engstellen(karte, [tuple(p) for p in weg]):
            if st['breite'] >= ep.BREITE_MAX_M:
                continue
            if any(math.hypot(t['mitte'][0] - st['mitte'][0], t['mitte'][1] - st['mitte'][1])
                   < 0.25 and t['achse'][0] * st['achse'][0] + t['achse'][1] * st['achse'][1]
                   > 0.7 for t in aus):
                continue
            versatz = ep.durchgang_versaetze(karte, st['mitte'], st['achse'], st['vor'],
                                             st['hinter'], st['breite'])[0]
            aus.append(dict(st, versatz=versatz))
    return aus


def zur_tuer(tuer, lage) -> tuple:
    """(längs, quer, Winkel) der Lage zur Mitte und Achse der Tür; links positiv."""
    (mx, my), (ax, ay) = tuer['mitte'], tuer['achse']
    dx, dy = lage[0] - mx, lage[1] - my
    winkel = lage[2] - math.atan2(ay, ax)
    return (dx * ax + dy * ay, -dx * ay + dy * ax,
            math.atan2(math.sin(winkel), math.cos(winkel)))


def passt(laengs, quer, winkel) -> bool:
    return (ANFAHRT_VON_M <= laengs <= ANFAHRT_BIS_M and abs(quer) <= DANEBEN_M
            and abs(winkel) <= SCHRAEG_RAD)


def linie(tuer, punkte_karte) -> dict:
    """Gemessene Mitte neben der Linie der Karte, mit alter und heutiger Regel."""
    ep, _tw = einparken()
    befund = {}
    bezug = tuer['versatz']
    luecke = ep.versatz_aus_punkten(punkte_karte, tuer['mitte'], tuer['achse'], tuer['vor'],
                                    tuer['hinter'], bezug, befund=befund,
                                    breite=float(tuer['breite']))
    if luecke is None:
        return {'neu': None, 'alt': False, 'grund': befund.get('messung', ''), 'luecke': None}
    return {'neu': (luecke[0] + luecke[1]) / 2 - bezug,
            'mitte': (luecke[0] + luecke[1]) / 2, 'grund': '',
            'luecke': (float(luecke[0]), float(luecke[1])),
            'alt': luecke[0] > bezug - ALT_RAND_M and luecke[1] < bezug + ALT_RAND_M}


def anfahrten_teilen(zeilen) -> list:
    """Zeilen (Zeit, …) an Pausen über PAUSE_S teilen."""
    aus = []
    for z in zeilen:
        if not aus or z['t'] - aus[-1][-1]['t'] > PAUSE_S:
            aus.append([])
        aus[-1].append(z)
    return aus


def rutschen(zeilen, rad_t, rad_weg) -> dict:
    """Rutschen im Bereich der Schwelle. Je Zeile: t, laengs, mitte (gemessen, oder None),
    quer und quer_odo (Querweg laut Odometrie, beide im Rahmen der Tür)."""
    nah = [z for z in zeilen if abs(z['laengs']) <= SCHWELLE_M]
    if len(nah) < 2:
        return {}
    von, bis = nah[0], nah[-1]
    aus = {'karte_m': bis['laengs'] - von['laengs'], 'dauer_s': bis['t'] - von['t']}
    if len(rad_t) >= 2:
        weg = np.interp([von['t'], bis['t']], rad_t, rad_weg)
        aus['raeder_m'] = float(weg[1] - weg[0])
    gemessen = [z for z in nah if z['mitte'] is not None]
    if len(gemessen) >= 2:
        # Lage zur wirklichen Tür minus das, was die Odometrie davon weiß
        rest = np.array([(z['quer'] - z['mitte']) - z['quer_odo'] for z in gemessen])
        zeit = np.array([z['t'] for z in gemessen])
        aus['quer_m'] = float(np.median(rest[-3:]) - np.median(rest[:3]))
        sprung = [abs(float(np.median(rest[(zeit > t) & (zeit <= t + 1.0)])
                            - np.median(rest[(zeit > t - 1.0) & (zeit <= t)])))
                  for t in zeit if ((zeit > t) & (zeit <= t + 1.0)).any()]
        aus['quer_je_s_m'] = max(sprung) if sprung else 0.0
    return aus


def breite_der_luecke(breite, zeilen) -> dict:
    """Gemessene Breite der Tür (Lücke plus Kontur): am Anfang der Anfahrt, unterwegs höchstens
    um so viel schmaler, und bei wie vielen Scans der Planer gewartet hätte
    (einparken.Lichte)."""
    ep, tw = einparken()
    lichte = ep.Lichte(breite)
    breiten, wartet, schmaler = [], 0, 0.0
    for z in zeilen:
        lu = z['luecke']
        if lu is not None or z['grund'] == ep.MESSUNG_KEINE_LUECKE:
            lichte.messung(lu, z['t'], z['laengs'])
            wartet += lichte.schmaler
        if lu is not None:
            if breiten:
                schmaler = max(schmaler, max(breiten) - (lu[1] - lu[0]))
            if z['laengs'] <= 0.0:
                breiten.append(lu[1] - lu[0])
    if not breiten:
        return {}
    return {'anfang_m': float(np.median(breiten[:5])) + 2 * tw.KONTUR_HALB_M,
            'schmaler_m': float(schmaler), 'haette_gewartet': wartet,
            'wartet_ab_m': ep.LICHTE_SCHMALER_M}


def anfahrt_auswerten(tuer, zeilen, rad_t, rad_weg) -> dict:
    neu = [z['neu'] for z in zeilen if z['neu'] is not None]
    dauer = zeilen[-1]['t'] - zeilen[0]['t']
    laengs = np.array([z['laengs'] for z in zeilen])
    gruende = {}
    for z in zeilen:
        if z['grund']:
            gruende[z['grund']] = gruende.get(z['grund'], 0) + 1
    ende = laengs[-1]
    aus = {
        'breite_m': round(float(tuer['breite']), 3), 'scans': len(zeilen),
        'dauer_s': dauer, 'hindurch': bool(laengs.max() > tuer['hinter'] + 0.25),
        'steht_s': float(sum(b['t'] - a['t'] for a, b in zip(zeilen, zeilen[1:])
                             if b['t'] - a['t'] <= 1.0 and a['tempo'] < STEHT_MPS)),
        'gemessen_alt': sum(z['alt'] for z in zeilen) / len(zeilen),
        'gemessen_neu': len(neu) / len(zeilen), 'gruende': gruende,
        'ende_vor_mitte_m': float(-ende)}
    if neu:
        aus['neben_karte_m'] = [float(np.median(neu)), float(min(neu)), float(max(neu))]
    aus['luecke'] = breite_der_luecke(float(tuer['breite']), zeilen)
    aus['schwelle'] = rutschen(zeilen, rad_t, rad_weg)
    return aus


def auswerten(pfad: Path) -> dict:
    _ep, tw = einparken()
    tf = rm.TfBaum()
    karte, wege, erste = None, [], None
    odom_t, odom_v, rad_t, rad_v = [], [], [], []
    themen = ['/tf', '/tf_static', '/map', '/odom', '/plan', rm.RAD_ODOM]
    for thema, m, t in rm._leser(pfad, themen):
        erste = t if erste is None else min(erste, t)
        if thema in ('/tf', '/tf_static'):
            for tr in m.transforms:
                q, p = tr.transform.rotation, tr.transform.translation
                eltern, kind = tr.header.frame_id.lstrip('/'), tr.child_frame_id.lstrip('/')
                if thema == '/tf_static':
                    tf.statisch_setzen(eltern, kind, p.x, p.y, rm.gier_aus(q))
                else:
                    tf.dynamisch_dazu(eltern, kind, rm.zeit_s(tr.header.stamp), p.x, p.y,
                                      rm.gier_aus(q))
        elif thema == '/map':
            i, o = m.info, m.info.origin.position
            karte = tw.Gitter(m.data, i.width, i.height, i.resolution, o.x, o.y)
        elif thema == '/plan':
            wege.append([(q.pose.position.x, q.pose.position.y) for q in m.poses])
        elif thema == '/odom':
            odom_t.append(rm.zeit_s(m.header.stamp))
            odom_v.append(math.hypot(m.twist.twist.linear.x, m.twist.twist.linear.y))
        else:
            rad_t.append(rm.zeit_s(m.header.stamp))
            rad_v.append(m.twist.twist.linear.x)
    if karte is None or not wege:
        return {'fehler': 'Karte oder Wege fehlen in der Aufzeichnung', 'tueren': 0,
                'anfahrten': []}
    tf.fertig()
    odom_rahmen = tf.eltern.get(rm.BASIS)
    tueren = tueren_aus_wegen(karte, wege)
    reihen = [[] for _ in tueren]
    letzter = -math.inf
    for _thema, m, _t in rm._leser(pfad, [SCAN_THEMA]):
        ts = rm.zeit_s(m.header.stamp)
        if ts - letzter < 1.0 / JE_SEKUNDE - 0.01:
            continue
        letzter = ts
        lage = tf.lage(rm.KARTE, rm.BASIS, ts)[0]
        if not np.isfinite(lage).all():
            continue
        dabei = [(k, tuer, zur_tuer(tuer, lage)) for k, tuer in enumerate(tueren)]
        dabei = [(k, tuer, z) for k, tuer, z in dabei if passt(*z)]
        if not dabei:
            continue
        laser = tf.lage(rm.KARTE, m.header.frame_id.lstrip('/'), ts)[0]
        punkte = rm.in_karte(rm.scan_lokal(m.angle_min, m.angle_increment, m.ranges,
                                           m.range_min, m.range_max, PUNKTE_BIS_M), laser)
        odo = tf.lage(odom_rahmen, rm.BASIS, ts)[0]
        dreh = tf.lage(rm.KARTE, odom_rahmen, ts)[0][2]
        tempo = float(np.interp(ts, odom_t, odom_v)) if odom_t else math.nan
        for k, tuer, (laengs, quer, winkel) in dabei:
            ax, ay = tuer['achse']
            c, s = math.cos(dreh), math.sin(dreh)
            wx, wy = c * odo[0] - s * odo[1], s * odo[0] + c * odo[1]
            li = linie(tuer, punkte)
            reihen[k].append({'t': ts, 'laengs': laengs, 'quer': quer, 'winkel': winkel,
                              'tempo': tempo, 'quer_odo': -wx * ay + wy * ax,
                              'mitte': li.get('mitte'), 'neu': li['neu'], 'alt': li['alt'],
                              'grund': li['grund'], 'luecke': li['luecke']})
    ordnung = np.argsort(rad_t) if rad_t else []
    rt = np.asarray(rad_t, dtype=float)[ordnung] if rad_t else np.zeros(0)
    rv = np.asarray(rad_v, dtype=float)[ordnung] if rad_t else np.zeros(0)
    rad_weg = (np.concatenate([[0.0], np.cumsum(np.diff(rt) * (rv[1:] + rv[:-1]) / 2)])
               if len(rt) else rt)
    aus = []
    for k, (tuer, zeilen) in enumerate(zip(tueren, reihen)):
        for teil in anfahrten_teilen(zeilen):
            if len(teil) < 3 or max(z['laengs'] for z in teil) < NAH_VOR_M:
                continue
            aus.append(dict(anfahrt_auswerten(tuer, teil, rt, rad_weg), tuer=k + 1,
                            nach_s=teil[0]['t'] - erste))
    aus.sort(key=lambda a: a['nach_s'])
    return {'tueren': len(tueren), 'anfahrten': aus}


def _cm(wert) -> str:
    return f'{wert * 100:+.0f}'.replace('+0', '0').replace('-0', '0') + ' cm'


def bericht_text(e: dict) -> str:
    z = [f'{STAND}: enge Türen in der Aufzeichnung (KONZEPT 10.44), nur Zahlen']
    if e.get('fehler'):
        return '\n'.join(z + [f"  FEHLER: {e['fehler']}"]) + '\n'
    z.append(f"  {e['tueren']} enge Tür(en) samt Richtung auf den Wegen, "
             f"{len(e['anfahrten'])} Anfahrt(en)")
    for n, a in enumerate(e['anfahrten'], 1):
        teile = [f"  Anfahrt {n} (nach {a['nach_s']:.0f} s): Tür {a['tuer']}, laut Karte "
                 f"{a['breite_m']:.2f} m".replace('.', ','),
                 'hindurch' if a['hindurch'] else
                 f"NICHT hindurch, Ende {a['ende_vor_mitte_m'] * 100:.0f} cm vor der Mitte",
                 f"{a['dauer_s']:.0f} s, davon {a['steht_s']:.0f} s im Stand"]
        z.append('; '.join(teile))
        zeile = (f"    Mittellinie gemessen: bis K-6w {a['gemessen_alt'] * 100:.0f} %, heute "
                 f"{a['gemessen_neu'] * 100:.0f} % von {a['scans']} Scans")
        if a.get('neben_karte_m'):
            m, lo, hi = a['neben_karte_m']
            zeile += f'; neben der Karte {_cm(m)} ({_cm(lo)} bis {_cm(hi)})'
        if a['gruende']:
            zeile += '; ohne Messung: ' + ', '.join(
                f'{k} {v}-mal' for k, v in sorted(a['gruende'].items()))
        z.append(zeile)
        b = a['luecke']
        if b:
            z.append((f"    Breite der Tür laut Laser {b['anfang_m']:.2f} m, unterwegs höchstens "
                      f"{b['schmaler_m'] * 100:.0f} cm schmaler; „dort steht etwas“ (ab "
                      f"{b['wartet_ab_m'] * 100:.0f} cm) bei {b['haette_gewartet']} von "
                      f"{a['scans']} Scans").replace('.', ','))
        s = a['schwelle']
        if s:
            zeile = f"    Schwelle (Achse ±{SCHWELLE_M * 100:.0f} cm um die Mitte): "
            if 'raeder_m' in s:
                zeile += f"Räder {s['raeder_m'] * 100:.0f} cm, "
            zeile += f"laut Karte {s['karte_m'] * 100:.0f} cm in {s['dauer_s']:.0f} s"
            if 'quer_m' in s:
                zeile += (f"; seitlich gerutscht {_cm(s['quer_m'])}, höchstens "
                          f"{s['quer_je_s_m'] * 100:.1f} cm je Sekunde".replace('.', ','))
            z.append(zeile)
    if not e['anfahrten']:
        z.append('  keine Anfahrt einer engen Tür')
    return '\n'.join(z) + '\n'


def zusammen(anfahrten) -> list:
    """Je Klasse von Türen (unter NUR_GERADE_M laut Karte und darüber) eine Summe.

    Die Anteile über alle Scans hängen an den langen Anfahrten: Eine Klemme von drei Minuten,
    bei der jemand in der Tür stand, zählt so viel wie viele Durchfahrten. Darum dazu der
    Median je Anfahrt; an ihm macht ein Auftrag seine Entscheidung fest."""
    ep, _tw = einparken()
    aus = []
    for name, dazu in ((f'unter {ep.NUR_GERADE_M:.2f} m', lambda b: b < ep.NUR_GERADE_M),
                       (f'ab {ep.NUR_GERADE_M:.2f} m', lambda b: b >= ep.NUR_GERADE_M)):
        teil = [a for a in anfahrten if dazu(a['breite_m'])]
        if not teil:
            continue
        scans = sum(a['scans'] for a in teil)
        quer = [abs(a['schwelle']['quer_m']) for a in teil if 'quer_m' in a['schwelle']]
        leer = [a['schwelle']['raeder_m'] - a['schwelle']['karte_m'] for a in teil
                if 'raeder_m' in a['schwelle']]
        aus.append({
            'name': name, 'anfahrten': len(teil), 'hindurch': sum(a['hindurch'] for a in teil),
            'scans': scans,
            'gemessen_alt': sum(a['gemessen_alt'] * a['scans'] for a in teil) / scans,
            'gemessen_neu': sum(a['gemessen_neu'] * a['scans'] for a in teil) / scans,
            'haette_gewartet': sum(a['luecke'].get('haette_gewartet', 0) for a in teil) / scans,
            'je_anfahrt_neu': float(np.median([a['gemessen_neu'] for a in teil])),
            'je_anfahrt_gewartet': float(np.median(
                [a['luecke'].get('haette_gewartet', 0) / a['scans'] for a in teil])),
            'quer_m': [float(np.median(quer)), float(max(quer))] if quer else None,
            'raeder_zu_viel_m': float(max(leer)) if leer else None})
    return aus


def zusammen_text(summen) -> str:
    z = []
    for s in summen:
        zeile = (f"Zusammen, Türen {s['name']} laut Karte: {s['anfahrten']} Anfahrt(en), "
                 f"{s['hindurch']} hindurch; Mittellinie gemessen: bis K-6w "
                 f"{s['gemessen_alt'] * 100:.0f} %, heute {s['gemessen_neu'] * 100:.0f} % von "
                 f"{s['scans']} Scans; „dort steht etwas“ bei {s['haette_gewartet'] * 100:.1f} %; "
                 f"je Anfahrt im Mittel (Median) heute {s['je_anfahrt_neu'] * 100:.0f} % gemessen, "
                 f"„dort steht etwas“ bei {s['je_anfahrt_gewartet'] * 100:.1f} %")
        if s['quer_m']:
            zeile += (f"; seitlich gerutscht im Mittel (Median) {s['quer_m'][0] * 100:.1f} cm, "
                      f"höchstens {s['quer_m'][1] * 100:.1f} cm")
        if s['raeder_zu_viel_m'] is not None:
            zeile += ('; Räder zählten an der Schwelle höchstens '
                      f"{s['raeder_zu_viel_m'] * 100:.0f} cm zu viel")
        z.append(zeile.replace('.', ','))
    return ''.join(x + '\n' for x in z)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('aufzeichnung', type=Path, nargs='+')
    p.add_argument('--json', type=Path, default=None)
    args = p.parse_args(argv)
    rueckgabe, alle = 0, []
    for n, pfad in enumerate(args.aufzeichnung, 1):
        if len(args.aufzeichnung) > 1:
            print(f'== Aufzeichnung {n} von {len(args.aufzeichnung)}: '
                  f"{'/'.join(pfad.resolve().parts[-3:])}", flush=True)
        if not (pfad / 'metadata.yaml').exists():
            print('Die Aufzeichnung ist nicht fertig (metadata.yaml fehlt).', flush=True)
            rueckgabe = 2
            continue
        e = auswerten(pfad)
        print(bericht_text(e), end='', flush=True)
        rueckgabe = max(rueckgabe, 1 if e.get('fehler') else 0)
        alle.append(e)
    summen = zusammen([a for e in alle for a in e['anfahrten']])
    print(zusammen_text(summen), end='')
    if args.json:
        inhalt = alle[0] if len(args.aufzeichnung) == 1 and alle else {
            'aufzeichnungen': alle, 'zusammen': summen}
        args.json.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1, default=float),
                             encoding='utf-8')
    return rueckgabe


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Misst im Stand, wie ruhig die Führung am Laserbild mit dem echten Laser ist.

Hintergrund (KONZEPT 10.37, Stufe D-3): In einer angelernten Durchfahrt richtet
Amadeus seinen Standort am Laserbild vom Anlernen aus (laserbild.ausrichten).
In der Simulation folgte er damit auf 0,1 bis 0,5 cm. Ob das mit dem echten
Laser trägt, zeigt diese Messung, bevor jemand anlernt oder fährt.

Verfahren, alles im Stand und nur lesend (kein Fahrbefehl, kein Schreiben außer
der Ergebnisdatei):

1. Laser: Rate, Strahlen, Dauer eines Umlaufs, Rauschen je Strahl.
2. Führung: Aus den ersten Scans entsteht ein Laserbild der Stelle; jeder
   weitere Scan wird darauf ausgerichtet. Amadeus steht, also wäre die
   richtige Korrektur null: Was herauskommt, ist das Zittern der Führung.
3. Fangbereich: Dieselben Scans mit einer absichtlich falschen Schätzung
   (einige Zentimeter, einige Grad): Wie genau findet die Führung zurück?
4. Ortung: Wie stark schwankt die Lage auf der Karte (TF map -> base_link)?

Ausgabe: Zahlen ohne Koordinaten (Streuungen, Anteile, Zeiten), als Text und
wahlweise als JSON.

Aufruf (Stack läuft, Amadeus steht frei, niemand geht durchs Bild):
    python3 laserbild_messen.py [--dauer 30] [--scan /scan_normiert]
                                [--ausgabe ~/amadeus_logs/<lauf>/laserbild.json]
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

try:
    from robot_navigation import laserbild
except ImportError:                                           # aus dem Quellbaum (Tests)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src' / 'robot_navigation'))
    from robot_navigation import laserbild
try:
    from robot_navigation.tuerweg_planer import NACHFUEHR_M, NACHFUEHR_RAD
except ImportError:            # ohne ROS: dieselben Werte (der Test prüft die Gleichheit)
    NACHFUEHR_M, NACHFUEHR_RAD = 0.01, 0.01

SCHEMA = 'laserbild_messung.v1'
BILD_SCANS = 5                 # so viele Scans bilden das Laserbild der Stelle
SCANS_MIN = BILD_SCANS + 10
# Im Stand darf sich die Odometrie nicht bewegen, sonst misst man die Fahrt mit.
STILL_M = 0.005
STILL_RAD = math.radians(0.5)
# Absichtlich falsche Schätzungen für den Fangbereich: (vor, quer, Drehung)
VERSATZ = ((0.05, 0.0, 0.0), (0.0, 0.05, 0.0), (0.0, 0.0, math.radians(3.0)),
           (0.04, -0.04, math.radians(-3.0)), (-0.10, 0.08, math.radians(6.0)))
RAUSCH_ANTEIL_MIN = 0.8        # ein Strahl zählt fürs Rauschen, wenn er so oft gültig war


def punkte_aus(entfernungen, winkel_min, winkel_schritt, entf_min, entf_max, lage_laser):
    """Gültige Strahlen eines Scans als Punkte im Rahmen des Roboters."""
    r = np.asarray(entfernungen, dtype=float)
    w = winkel_min + winkel_schritt * np.arange(len(r))
    gut = (np.isfinite(r) & (r >= max(float(entf_min), 0.05))
           & (r <= min(float(entf_max), laserbild.BILD_REICHWEITE_M)))
    return laserbild.in_welt(np.column_stack((r[gut] * np.cos(w[gut]),
                                              r[gut] * np.sin(w[gut]))), lage_laser)


def _streuung(werte):
    w = np.asarray(werte, dtype=float)
    if not len(w):
        return None
    return {'mittel': float(w.mean()), 'streuung': float(w.std()),
            'betrag_max': float(np.abs(w).max())}


def _mm(wert):
    return None if wert is None else round(1000.0 * wert, 1)


def laser_auswerten(scans):
    """scans: Liste aus dict(zeit, entfernungen, entf_min, entf_max, umlauf_s, strahl_s)."""
    zeiten = np.asarray([s['zeit'] for s in scans], dtype=float)
    lang = min(len(s['entfernungen']) for s in scans)
    r = np.asarray([np.asarray(s['entfernungen'], dtype=float)[:lang] for s in scans])
    gut = (np.isfinite(r) & (r >= scans[0]['entf_min'])
           & (r <= min(scans[0]['entf_max'], laserbild.BILD_REICHWEITE_M)))
    oft = gut.mean(axis=0) >= RAUSCH_ANTEIL_MIN
    rausch = None
    if oft.any():
        werte = np.where(gut[:, oft], r[:, oft], np.nan)
        rausch = np.nanstd(werte, axis=0)
    dauer = float(zeiten[-1] - zeiten[0]) if len(zeiten) > 1 else 0.0
    return {
        'scans': len(scans),
        'rate_hz': round((len(scans) - 1) / dauer, 2) if dauer > 0 else None,
        'strahlen': int(lang),
        'gueltig_anteil': round(float(gut.mean()), 3),
        'umlauf_s': round(float(np.median([s['umlauf_s'] for s in scans])), 4),
        'strahl_s': float(np.median([s['strahl_s'] for s in scans])),
        'rauschen_mm': None if rausch is None else {
            'strahlen': int(oft.sum()), 'median': _mm(float(np.median(rausch))),
            'p95': _mm(float(np.percentile(rausch, 95)))},
    }


def fuehrung_auswerten(punkte_je_scan):
    """Zittern und Fangbereich der Führung; punkte_je_scan: Punkte im Rahmen des Roboters."""
    stelle = (0.0, 0.0, 0.0)                                 # Amadeus steht: sein Rahmen ist fest
    roh = laserbild.bild_bauen([(stelle, p) for p in punkte_je_scan[:BILD_SCANS]])
    aus = {'bild_punkte': int(len(roh)), 'scans': len(punkte_je_scan) - BILD_SCANS}
    if len(roh) < laserbild.BILD_PUNKTE_MIN:
        aus['grund'] = (f'Laserbild zu dünn ({len(roh)} Punkte, mindestens '
                        f'{laserbild.BILD_PUNKTE_MIN}): zu wenig Wand in '
                        f'{laserbild.BILD_REICHWEITE_M:.0f} m.')
        return aus
    bild = laserbild.Bild(roh)
    rest = punkte_je_scan[BILD_SCANS:]
    vor, quer, dreh, anteil, rest_m, paare, zeit_ms, gilt = [], [], [], [], [], [], [], 0
    for p in rest:
        t = time.perf_counter()
        e = laserbild.ausrichten(bild, p, stelle)
        zeit_ms.append(1000.0 * (time.perf_counter() - t))
        anteil.append(e['anteil'])
        paare.append(e['paare'])
        if e['gilt']:
            gilt += 1
            vor.append(e['lage'][0])
            quer.append(e['lage'][1])
            dreh.append(e['lage'][2])
            rest_m.append(e['rest_m'])
    aus.update({
        'gilt_anteil': round(gilt / len(rest), 3),
        'passt_anteil_median': round(float(np.median(anteil)), 3),
        'paare_median': int(np.median(paare)),
        'rest_mm_median': _mm(float(np.median(rest_m))) if rest_m else None,
        'rechenzeit_ms': {'median': round(float(np.median(zeit_ms)), 1),
                          'max': round(float(np.max(zeit_ms)), 1)},
        'zittern': None, 'fang': []})
    if vor:
        z = {'vor': _streuung(vor), 'quer': _streuung(quer), 'dreh': _streuung(dreh)}
        aus['zittern'] = {
            'vor_mm': {k: _mm(v) for k, v in z['vor'].items()},
            'quer_mm': {k: _mm(v) for k, v in z['quer'].items()},
            'dreh_grad': {k: round(math.degrees(v), 3) for k, v in z['dreh'].items()}}
        weit = max(z['vor']['betrag_max'], z['quer']['betrag_max'])
        aus['zittern']['ueber_nachfuehr_grenze'] = bool(
            weit > NACHFUEHR_M or z['dreh']['betrag_max'] > NACHFUEHR_RAD)
    # Fangbereich: jeder fünfte Scan mit falscher Schätzung
    for dx, dy, dth in VERSATZ:
        fehler_m, fehler_rad, ok, n = [], [], 0, 0
        for p in rest[::5]:
            n += 1
            e = laserbild.ausrichten(bild, p, (dx, dy, dth))
            if e['gilt']:
                ok += 1
                fehler_m.append(math.hypot(e['lage'][0], e['lage'][1]))
                fehler_rad.append(abs(e['lage'][2]))
        aus['fang'].append({
            'versatz_cm': round(100.0 * math.hypot(dx, dy), 1),
            'vor_cm': round(100.0 * dx, 1), 'quer_cm': round(100.0 * dy, 1),
            'versatz_grad': round(math.degrees(dth), 1),
            'gilt_anteil': round(ok / n, 3) if n else None,
            'rest_fehler_mm_max': _mm(max(fehler_m)) if fehler_m else None,
            'rest_fehler_grad_max': (round(math.degrees(max(fehler_rad)), 2)
                                     if fehler_rad else None)})
    return aus


def lage_auswerten(lagen):
    """Schwanken einer Lage im Stand; lagen: Liste aus (x, y, gier). Ohne Koordinaten."""
    if len(lagen) < 2:
        return None
    a = np.asarray(lagen, dtype=float)
    x, y = a[:, 0] - a[:, 0].mean(), a[:, 1] - a[:, 1].mean()
    g = np.unwrap(a[:, 2])
    g = g - g.mean()
    return {'proben': len(a),
            'streuung_mm': _mm(float(np.sqrt((x * x + y * y).mean()))),
            'spanne_mm': _mm(float(np.hypot(a[:, 0] - a[0, 0], a[:, 1] - a[0, 1]).max())),
            'dreh_streuung_grad': round(math.degrees(float(g.std())), 3),
            'dreh_spanne_grad': round(math.degrees(float(np.abs(g - g[0]).max())), 3)}


def auswerten(scans, punkte_je_scan, lagen_karte, lagen_odom):
    """Befund der Messung -> dict (nur Zahlen, keine Koordinaten)."""
    aus = {'schema': SCHEMA, 'gueltig': False, 'grund': '',
           'grenzen': {'nachfuehren_mm': _mm(NACHFUEHR_M),
                       'nachfuehren_grad': round(math.degrees(NACHFUEHR_RAD), 2)}}
    if len(scans) < SCANS_MIN:
        aus['grund'] = f'zu wenige Scans ({len(scans)}, mindestens {SCANS_MIN})'
        return aus
    aus['laser'] = laser_auswerten(scans)
    aus['odometrie'] = lage_auswerten(lagen_odom)
    aus['ortung'] = lage_auswerten(lagen_karte)
    bewegt = aus['odometrie'] is not None and (
        aus['odometrie']['spanne_mm'] > 1000.0 * STILL_M
        or aus['odometrie']['dreh_spanne_grad'] > math.degrees(STILL_RAD))
    aus['fuehrung'] = fuehrung_auswerten(punkte_je_scan)
    if bewegt:
        aus['grund'] = 'Amadeus hat sich während der Messung bewegt (Odometrie)'
    elif 'grund' in aus['fuehrung']:
        aus['grund'] = aus['fuehrung']['grund']
    else:
        aus['gueltig'] = True
    return aus


def text(b):
    """Der Befund in Sätzen für das Protokoll."""
    z = [f'Messung Laserbild im Stand: {"gültig" if b["gueltig"] else "UNGÜLTIG: " + b["grund"]}']
    la = b.get('laser')
    if la:
        r = la['rauschen_mm']
        z.append(f'Laser: {la["scans"]} Scans, {la["rate_hz"]} Hz, {la["strahlen"]} Strahlen, '
                 f'{100 * la["gueltig_anteil"]:.0f} % gültig bis '
                 f'{laserbild.BILD_REICHWEITE_M:.0f} m, Umlauf {la["umlauf_s"]} s'
                 + (f', Rauschen je Strahl Median {r["median"]} mm, 95 % unter {r["p95"]} mm'
                    if r else ''))
    f = b.get('fuehrung')
    if f and 'grund' not in f:
        z.append(f'Führung: Laserbild {f["bild_punkte"]} Punkte, {f["scans"]} Scans, gilt bei '
                 f'{100 * f["gilt_anteil"]:.0f} %, {100 * f["passt_anteil_median"]:.0f} % der '
                 f'Punkte passen, Rest {f["rest_mm_median"]} mm, Rechenzeit Median '
                 f'{f["rechenzeit_ms"]["median"]} ms (höchstens {f["rechenzeit_ms"]["max"]} ms)')
        zi = f['zittern']
        if zi:
            z.append(f'Zittern der Führung im Stand: vor ±{zi["vor_mm"]["streuung"]} mm '
                     f'(höchstens {zi["vor_mm"]["betrag_max"]}), quer '
                     f'±{zi["quer_mm"]["streuung"]} mm (höchstens '
                     f'{zi["quer_mm"]["betrag_max"]}), Drehung '
                     f'±{zi["dreh_grad"]["streuung"]}° (höchstens '
                     f'{zi["dreh_grad"]["betrag_max"]}°); über der Grenze fürs Nachführen '
                     f'({b["grenzen"]["nachfuehren_mm"]} mm): '
                     f'{"JA" if zi["ueber_nachfuehr_grenze"] else "nein"}')
        for g in f['fang']:
            z.append(f'Fangbereich: Schätzung {g["vor_cm"]} cm vor, {g["quer_cm"]} cm quer und '
                     f'{g["versatz_grad"]}° falsch -> gilt bei '
                     f'{100 * (g["gilt_anteil"] or 0):.0f} %, Restfehler höchstens '
                     f'{g["rest_fehler_mm_max"]} mm und {g["rest_fehler_grad_max"]}°')
    for name, schluessel in (('Ortung auf der Karte', 'ortung'), ('Odometrie', 'odometrie')):
        o = b.get(schluessel)
        z.append(f'{name}: keine Lage empfangen' if o is None else
                 f'{name} im Stand: Streuung {o["streuung_mm"]} mm, Spanne {o["spanne_mm"]} mm, '
                 f'Drehung ±{o["dreh_streuung_grad"]}° (Spanne {o["dreh_spanne_grad"]}°), '
                 f'{o["proben"]} Proben')
    return '\n'.join(z)


def sammeln(dauer_s, scan_thema, karte_rahmen, odom_rahmen, roboter_rahmen):
    """Hört dauer_s lang zu (Laser und TF) -> (scans, punkte_je_scan, lagen_karte, lagen_odom)."""
    import rclpy
    from rclpy.duration import Duration
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    import tf2_ros

    def gier(q):
        return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))

    rclpy.init()
    knoten = Node('laserbild_messen')
    puffer = tf2_ros.Buffer()
    tf2_ros.TransformListener(puffer, knoten)
    roh = []
    knoten.create_subscription(LaserScan, scan_thema, roh.append, qos_profile_sensor_data)

    def lage(von, nach):
        try:
            t = puffer.lookup_transform(von, nach, Time(), timeout=Duration(seconds=0.0))
        except tf2_ros.TransformException:
            return None
        return (t.transform.translation.x, t.transform.translation.y, gier(t.transform.rotation))

    lagen_karte, lagen_odom = [], []
    ende = time.monotonic() + dauer_s
    naechste = 0.0
    try:
        while time.monotonic() < ende and rclpy.ok():
            rclpy.spin_once(knoten, timeout_sec=0.05)
            if time.monotonic() >= naechste:
                naechste = time.monotonic() + 0.1
                for liste, rahmen in ((lagen_karte, karte_rahmen), (lagen_odom, odom_rahmen)):
                    jetzt = lage(rahmen, roboter_rahmen)
                    if jetzt is not None:
                        liste.append(jetzt)
        scans, punkte = [], []
        lage_laser = None
        for m in roh:
            if lage_laser is None:
                lage_laser = lage(roboter_rahmen, m.header.frame_id)
                if lage_laser is None:
                    break
            scans.append({'zeit': m.header.stamp.sec + 1e-9 * m.header.stamp.nanosec,
                          'entfernungen': list(m.ranges), 'entf_min': m.range_min,
                          'entf_max': m.range_max, 'umlauf_s': m.scan_time,
                          'strahl_s': m.time_increment})
            punkte.append(punkte_aus(m.ranges, m.angle_min, m.angle_increment, m.range_min,
                                     m.range_max, lage_laser))
    finally:
        knoten.destroy_node()
        rclpy.try_shutdown()
    return scans, punkte, lagen_karte, lagen_odom


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--dauer', type=float, default=30.0, help='Sekunden (Vorgabe 30)')
    p.add_argument('--scan', default='/scan_normiert')
    p.add_argument('--karte-rahmen', default='map')
    p.add_argument('--odom-rahmen', default='odom')
    p.add_argument('--roboter-rahmen', default='base_link')
    p.add_argument('--ausgabe', default='', help='Ergebnis als JSON in diese Datei')
    a = p.parse_args(argv)
    print(f'Höre {a.dauer:.0f} s zu ({a.scan}); Amadeus steht, niemand geht durchs Bild ...',
          flush=True)
    befund = auswerten(*sammeln(a.dauer, a.scan, a.karte_rahmen, a.odom_rahmen,
                                a.roboter_rahmen))
    print(text(befund))
    if a.ausgabe:
        ziel = Path(a.ausgabe).expanduser()
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(json.dumps(befund, ensure_ascii=False, indent=1) + '\n')
        print(f'Ergebnis: {ziel}')
    return 0 if befund['gueltig'] else 1


if __name__ == '__main__':
    sys.exit(main())

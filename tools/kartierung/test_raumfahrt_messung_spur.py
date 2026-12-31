"""Auswertungen 6 Teil B und 7 von raumfahrt_messung.py (Folgepaket „Spur rückwärts“).

Auswertung 6 Teil B: beide Regeln an Halten (P-G1).

Folgepaket „Spur rückwärts“ (Entwurf 7.2, P-G1; Commit G10). Gespielte,
erfundene Reihen: Halt nach gerader Anfahrt, nach 10 und 45 Grad Drehen, nach
20 Grad Drehen und danach 0,30 m gerade (Klasse „gedreht seit dem letzten
Fahrstück“, Gegenprüfung 13.12.2026), aus dem Bogen R 0,8 m, nach Pendeln,
Drehen mit Schlupf der Räder (und von Hand), ohne Radthema; die Drehung danach frei, belegt oder nicht bestimmbar. Dazu
ein Durchlauf mit einer gebauten Aufzeichnung (mit Radthema und Zielpunkt)
und einer ohne Ausgang des Fahrtors. Der Bericht nennt nur Zahlen.

Auswertung 7 (P-G3, P-G7): Drift im Stand (mit Vorschlag für SPUR_ALTER_S),
Drehen mit Schlupf (Räder gegen Kreisel), Rauschen bei kleinem Tempo, eigene
Laserpunkte im Stand, fehlende Themen; gespielte Reihen und zwei gebaute
Aufzeichnungen (mit und ohne Rad-, Kreisel- und Laserthema).
"""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

import raumfahrt_messung as rm  # noqa: E402
import test_raumfahrt_messung_freikommen as fk  # noqa: E402

BS = rm.freikommen_bausteine()
FW = rm.freikommen_weg_baustein()
X0, Y0 = fk.X0, fk.Y0
LASER = fk.LASER                       # (0,245, 0, pi/2) in base_link
N_STRAHLEN = 720


def strahlen(waende, laser_odom, n=N_STRAHLEN, bis_m=8.0):
    """Entfernungen eines erfundenen Scans: Wände als Strecken im
    Odometrierahmen, Laser mit Lage ``laser_odom``; Mastsektor NaN."""
    a = -math.pi + 2 * math.pi * np.arange(n) / n
    rich = laser_odom[2] + a
    dx, dy = np.cos(rich), np.sin(rich)
    r = np.full(n, np.inf)
    for (ax, ay), (bx, by) in waende:
        ex, ey = bx - ax, by - ay
        nenner = dx * ey - dy * ex
        ok = np.abs(nenner) > 1e-12
        wx, wy = ax - laser_odom[0], ay - laser_odom[1]
        s = np.where(ok, (wx * ey - wy * ex) / np.where(ok, nenner, 1.0), np.inf)
        u = np.where(ok, (wx * dy - wy * dx) / np.where(ok, nenner, 1.0), -1.0)
        treffer = ok & (s > 0.0) & (u >= 0.0) & (u <= 1.0) & (s < r)
        r[treffer] = s[treffer]
    r[r > bis_m] = np.inf
    basis = np.degrees(a + LASER[2]) % 360.0
    r[(basis >= 146.0) & (basis <= 214.0)] = np.nan
    return r


def scan_dict(ranges):
    return {'ranges': np.asarray(ranges, dtype=np.float32), 'angle_min': -math.pi,
            'angle_increment': 2 * math.pi / len(ranges), 'range_min': 0.05,
            'range_max': 25.0}


def im_rahmen(q, punkte):
    """Punkte (im Rahmen der Lage q) in den Odometrierahmen."""
    c, s = math.cos(q[2]), math.sin(q[2])
    return [(q[0] + c * x - s * y, q[1] + s * x + c * y) for x, y in punkte]


def waende_am_halt(q, art='pfosten'):
    """Erfundene Wände im Rahmen der Lage am Halt.

    pfosten: ein Pfosten 5 cm neben der gepolsterten Kontur links vorn (für
    Teil A genug Punkte im Rand); gasse: Wände links und rechts 7 cm neben
    der Kontur über die ganze Länge (Drehen dort nicht frei).
    """
    if art == 'pfosten':
        teile = [((0.20, 0.30), (0.45, 0.30)), ((0.45, 0.30), (0.45, 0.45))]
    else:
        teile = [((-1.0, 0.32), (0.40, 0.32)), ((-1.0, -0.32), (0.40, -0.32))]
    return [tuple(im_rahmen(q, seg)) for seg in teile]


def rechnen_b(odom, regler, tor, fahrten, waende='pfosten', raeder=1.0, ziel=(0.6, 0.6),
              raeder_reihe=None):
    """Teil A und Teil B wie auswerten(): Spur, Scans (Rohstrahlen aus Wänden
    am Halt, je 0,5 s über 10 s), Entscheidung, Zusammenfassung.

    ``raeder``: Faktor der Raddrehung beim Drehen auf der Stelle (None: kein
    Radthema); ``ziel``: Zielpunkt des Reglers im Rahmen der Lage am Halt
    (None: keiner aufgezeichnet).
    """
    t, x, y, g, v, w = odom
    halte = rm.freikommen_halte(t, v, w, fahrten)
    rm.freikommen_teil_a(BS, t, x, y, g, v, w, regler, tor, fahrten, halte)
    if raeder is None:
        raeder_dth = None
    else:
        w_r = np.where((np.abs(v) <= 0.01) & (np.abs(w) > 0.03), raeder * w, w)
        reihe = raeder_reihe or (t, w_r)
        raeder_dth = rm.drehung_je_intervall(t, reihe)
    voraus = []
    for h in halte:
        if ziel is not None:
            voraus.append((h['beginn'] + 0.1, *ziel))
    rm.freikommen_teil_b(FW, t, x, y, g, v, w, tor, raeder_dth, fahrten, halte, voraus)
    for h in halte:
        q = rm._lage_bei(t, x, y, g, h['t'])
        welt = waende_am_halt(q, waende) if isinstance(waende, str) else waende
        for k in range(2):
            ts = h['t'] - 0.05 * k
            lage = rm._lage_bei(t, x, y, g, ts)
            laser = rm._verknuepfen(lage, LASER)
            r = strahlen(welt, laser)
            punkte = rm.scan_lokal(-math.pi, 2 * math.pi / N_STRAHLEN, r, 0.05, 25.0)
            rm.freikommen_scan(BS, h, ts, rm.in_karte(punkte, LASER), LASER)
        for k in range(21):
            ts = h['t'] - 10.0 + 0.5 * k
            lage = rm._lage_bei(t, x, y, g, ts)
            if lage is None:
                continue
            r = strahlen(welt, rm._verknuepfen(lage, LASER))
            rm.freikommen_b_scan(h, ts, scan_dict(r), LASER, lage)
    rm.freikommen_entscheiden(BS, halte)
    rm.freikommen_b_entscheiden(BS, FW, halte)
    return halte, rm.freikommen_b_zusammenfassen(halte)


def fahrt(abschnitte, halt=4.0):
    """1 s stehen, dann Abschnitte (dauer, v, w), dann Halt; Regler wie die
    Odometrie, danach 1,6 s null; Fahrtor gibt dasselbe aus."""
    teile = [(1.0, 0.0, 0.0)] + list(abschnitte) + [(halt, 0.0, 0.0)]
    odom = fk.reihen(teile)
    regler = fk.befehle([(1.0, None, 0.0)] + list(abschnitte) + [(1.6, 0.0, 0.0)])
    tor = fk.befehle(teile)
    dauer = sum(d for d, _, _ in teile)
    return odom, regler, tor, [{'nr': 1, 'start': 0.9, 'ende_s': dauer}]


def drehen(grad, w=0.2):
    return (abs(math.radians(grad)) / w, 0.0, math.copysign(w, grad))


class TeilBRechnungTest(unittest.TestCase):

    def test_gerade_angefahren_beide_regeln(self):
        halte, z = rechnen_b(*fahrt([(8.0, 0.1, 0.0)]))
        h = halte[0]
        self.assertEqual((h['anlass'], h['ergebnis']), ('regler', 'zugelassen'))
        b = h['b']
        self.assertEqual((b['grund'], b['ergebnis']), ('', 'zugelassen'))
        self.assertAlmostEqual(b['gehaeuseweg_m'], 0.40, delta=0.002)
        self.assertAlmostEqual(b['achsweg_m'], 0.40, delta=0.002)
        self.assertEqual(b['stueckwechsel_abschnitt'], 0)
        self.assertGreater(b['achse_zurueck_m'], 0.30)
        v = b['vorher']
        self.assertLess(v['dreh_stelle_grad'], 0.5)
        self.assertIsNone(v['bogen_m'])
        self.assertEqual((v['pendeln'], v['stueckwechsel']), (0, 0))
        self.assertEqual(z['gerade'], {'zugelassen': 1})
        self.assertEqual(z['gebogen'], {'zugelassen': 1})
        self.assertEqual(z['nur_gebogen'], 0)
        # Pfosten vorn links: nach dem Zurücksetzen ist die Drehung nach links frei
        self.assertEqual(b['danach_gebogen']['frei'], 'ja', b['danach_gebogen'])
        self.assertEqual(b['danach_gerade']['frei'], 'ja', b['danach_gerade'])
        self.assertAlmostEqual(b['danach_gebogen']['ungesehen_anteil'], 0.0)

    def test_halt_nach_10_grad(self):
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(10)]))
        h = halte[0]
        self.assertEqual(h['ergebnis'], 'spur_zu_kurz')        # gerade: höchstens 3 Grad
        b = h['b']
        self.assertEqual(b['ergebnis'], 'zugelassen')
        self.assertTrue(b['gekuerzt'])                         # ein Stückwechsel: Frist
        # ein Stückwechsel: Frist kürzt auf 0,378 m (seit G1b; vorher 0,3675)
        self.assertAlmostEqual(b['gehaeuseweg_m'], FW.laenge_fuer_frist(1), delta=0.003)
        self.assertAlmostEqual(b['drehanteil_m'], FW.R_BUG_M * math.radians(10), delta=0.012)
        self.assertAlmostEqual(b['achsweg_m'], 0.30, delta=0.012)
        self.assertEqual(b['stueckwechsel_abschnitt'], 1)
        v = b['vorher']
        self.assertAlmostEqual(v['dreh_stelle_grad'], 10.0, delta=1.6)
        self.assertAlmostEqual(v['dreh_stelle_netto_grad'], 10.0, delta=1.6)
        self.assertEqual((v['pendeln'], v['stueckwechsel']), (0, 1))
        self.assertEqual(z['nur_gebogen'], 1)
        self.assertAlmostEqual(v['dreh_seit_fahrt_grad'], 10.0, delta=1.6)
        self.assertTrue(v['fahrstueck'])
        self.assertEqual(z['dreh_klassen'], {'3–10°': 1} if v['dreh_seit_fahrt_grad'] < 10
                         else {'10–26°': 1})

    def test_drehen_dann_gerade_zaehlt_nicht_als_gedreht(self):
        """Klassen „gedreht seit dem letzten Fahrstück“ (Entwurf 4): 20 Grad
        drehen, dann 0,30 m gerade, Halt ist eine gerade Anfahrt (bis 3°), auch
        wenn im Fenster der 0,4 m noch ein Teil der Drehung liegt; 10 Grad
        drehen und sofort Halt bleibt 3–26°."""
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(20), (3.0, 0.1, 0.0)]))
        v = halte[0]['b']['vorher']
        self.assertGreater(v['dreh_stelle_grad'], 10.0)       # im Fenster der 0,4 m
        self.assertLess(v['dreh_seit_fahrt_grad'], 0.5)
        self.assertTrue(v['fahrstueck'])
        self.assertEqual(z['dreh_klassen'], {'bis 3°': 1})
        self.assertEqual(z['nur_gebogen'], 0)
        text = '\n'.join(rm.freikommen_b_zeilen(z))
        self.assertIn('auf der Stelle gedreht seit dem letzten Fahrstück (gerade oder Bogen, '
                      'ab 5 cm Achsweg): bis 3° 1', text)
        self.assertIn(', seit dem letzten Fahrstück 0°', text)
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(10)]))
        self.assertIn(next(iter(z['dreh_klassen'])), ('3–10°', '10–26°'))
        self.assertEqual(z['nur_gebogen'], 1)

    def test_seit_dem_fahrstueck_kleines_vorruecken_zaehlt_nicht(self):
        """10 Grad drehen, 2 cm vor (kein Fahrstück), 5 Grad drehen: 15 Grad
        seit dem letzten Fahrstück; mit 6 cm vor nur noch die 5 Grad. Ohne
        Fahrstück zählt ab Beginn der Lagen."""
        def lagen(bausteine):
            """('g', m) gerade, ('d', Grad) auf der Stelle, ('b', m, Grad) Bogen."""
            p, aus = (0.0, 0.0, 0.0), [(0.0, 0.0, 0.0)]
            for b in bausteine:
                weg = b[1] if b[0] in 'gb' else 0.0
                grad = b[1] if b[0] == 'd' else (b[2] if b[0] == 'b' else 0.0)
                for _ in range(200):
                    p = (p[0] + weg / 200 * math.cos(p[2]), p[1] + weg / 200 * math.sin(p[2]),
                         p[2] + math.radians(grad) / 200)
                    aus.append(p)
            return aus
        v = rm.letzte_bewegung(FW, lagen([('g', 0.5), ('d', 10), ('g', 0.02), ('d', 5)]))
        self.assertAlmostEqual(v['dreh_seit_fahrt_grad'], 15.0, delta=1.6)
        self.assertTrue(v['fahrstueck'])
        v = rm.letzte_bewegung(FW, lagen([('g', 0.5), ('d', 10), ('g', 0.06), ('d', 5)]))
        self.assertAlmostEqual(v['dreh_seit_fahrt_grad'], 5.0, delta=1.6)
        # zwei kurze Stücke zusammen sind kein Fahrstück (jedes für sich)
        v = rm.letzte_bewegung(FW, lagen([('g', 0.5), ('d', 10), ('g', 0.03), ('d', 5),
                                          ('g', 0.03), ('d', 5)]))
        self.assertAlmostEqual(v['dreh_seit_fahrt_grad'], 20.0, delta=1.6)
        v = rm.letzte_bewegung(FW, lagen([('d', 30), ('g', 0.03), ('d', -10)]))
        self.assertAlmostEqual(v['dreh_seit_fahrt_grad'], 40.0, delta=2.0)
        self.assertFalse(v['fahrstueck'])
        # ein kurzer Bogen am Beginn (4 cm, 10 Grad) zählt mit seiner Drehung
        v = rm.letzte_bewegung(FW, lagen([('b', 0.04, 10), ('d', 20)]))
        self.assertAlmostEqual(v['dreh_seit_fahrt_grad'], 30.0, delta=1.6)
        self.assertFalse(v['fahrstueck'])
        z = {'anzahl': 1, 'anlass_regler': 1, 'ohne_drehpruefung': False, 'raeder': 'x',
             'gerade': {}, 'gebogen': {}, 'gebogen_grund': {}, 'nur_gebogen': 0,
             'danach_gerade': {}, 'danach_gebogen': {}, 'dreh_klassen': {'31–45°': 1},
             'ohne_fahrstueck': 1, 'bogen_klassen': {}, 'pendeln': {}, 'stueckwechsel': {},
             'halte': []}
        self.assertIn('31–45° 1 (davon 1 ohne Fahrstück in der Fahrt, ab ihrem Beginn)',
                      '\n'.join(rm.freikommen_b_zeilen(z)))

    def test_halt_nach_45_grad(self):
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(-45)]))
        b = halte[0]['b']
        self.assertEqual((b['grund'], b['ergebnis']), ('spur_zu_kurz', 'spur_zu_kurz'))
        self.assertFalse(b['zulaessig_ohne_frist'])
        self.assertAlmostEqual(b['vorher']['dreh_stelle_grad'], 45.0, delta=1.6)
        self.assertLess(b['vorher']['dreh_stelle_netto_grad'], -43.0)
        self.assertEqual(z['dreh_klassen'], {'31–45°': 1} if b['vorher']['dreh_stelle_grad'] < 45
                         else {'über 45°': 1})
        self.assertEqual(z['gebogen'], {'spur_zu_kurz': 1})
        self.assertEqual(b['danach_gebogen'], {'frei': 'keine Rückfahrt'})

    def test_halt_aus_dem_bogen_r_0_8(self):
        halte, z = rechnen_b(*fahrt([(2.0, 0.1, 0.0), (4.0, 0.1, 0.125)]))
        h = halte[0]
        self.assertEqual(h['ergebnis'], 'spur_zu_kurz')        # gerade: Bogen unter 2 m
        b = h['b']
        self.assertEqual(b['ergebnis'], 'zugelassen')
        self.assertFalse(b['gekuerzt'])
        self.assertAlmostEqual(b['achsweg_m'], 0.296, delta=0.01)
        self.assertAlmostEqual(b['vorher']['bogen_m'], 0.8, delta=0.03)
        self.assertLess(b['vorher']['dreh_stelle_grad'], 0.5)
        self.assertEqual(z['bogen_klassen'], {'0,8–1,5 m': 1} if b['vorher']['bogen_m'] >= 0.8
                         else {'0,4–0,8 m': 1})

    def test_pendeln_vor_dem_halt(self):
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(8), drehen(-8), drehen(8),
                                     drehen(-8)]))
        b = halte[0]['b']
        self.assertEqual(b['vorher']['pendeln'], 3)
        self.assertGreaterEqual(b['vorher']['stueckwechsel'], 4)
        self.assertLess(abs(b['vorher']['dreh_stelle_netto_grad']), 1.6)
        self.assertGreater(b['vorher']['dreh_stelle_grad'], 28.0)
        # der Abschnitt endet vor dem dritten Stückwechsel: nur Drehen, keine Rückfahrt
        self.assertEqual(b['stueckwechsel_abschnitt'], 2)
        self.assertEqual(b['ergebnis'], 'spur_zu_kurz')
        self.assertEqual(z['pendeln'], {2: 1})
        self.assertIn('Pendeln: 2 und mehr 1', '\n'.join(rm.freikommen_b_zeilen(z)))

    def test_drehen_mit_schlupf_und_von_hand(self):
        # Räder zeigen beim Drehen 20 % weniger: Schrubben, bleibt zulässig
        halte, _ = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(10)]), raeder=0.8)
        self.assertEqual(halte[0]['b']['ergebnis'], 'zugelassen')
        # Räder stehen, der Kreisel dreht 10 Grad: hand_oder_schlupf
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(10)]), raeder=0.0)
        b = halte[0]['b']
        self.assertEqual((b['grund'], b['ergebnis']), ('hand_oder_schlupf', 'hand_oder_schlupf'))
        self.assertGreaterEqual(b['geleert'].get('hand_oder_schlupf', 0), 1)
        self.assertEqual(z['gebogen_grund'], {'hand_oder_schlupf': 1})

    def test_drehung_ohne_befehl_des_tors(self):
        odom, regler, _tor, fahrten = fahrt([(6.0, 0.1, 0.0), drehen(10)])
        # das Fahrtor gab nie eine Drehung aus (gedreht ohne Befehl)
        tor = fk.befehle([(1.0, 0.0, 0.0), (6.0, 0.1, 0.0), (5.0, 0.0, 0.0)])
        halte, _ = rechnen_b(odom, regler, tor, fahrten)
        self.assertEqual(halte[0]['b']['grund'], 'hand_oder_schlupf')

    def test_ohne_radthema_ohne_drehpruefung(self):
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(10)]), raeder=None)
        self.assertEqual(halte[0]['b']['ergebnis'], 'zugelassen')
        self.assertTrue(z['ohne_drehpruefung'])
        text = '\n'.join(rm.freikommen_b_zeilen(z))
        self.assertIn('ohne Drehprüfung (Thema fehlt in der Aufzeichnung: '
                      '/fusion/hwt601/wheel_odom_raw', text)

    def test_danach_belegt_und_nicht_bestimmbar(self):
        # Gasse: Wände über die ganze Länge 7 cm neben der Kontur, Drehen nicht frei
        halte, z = rechnen_b(*fahrt([(8.0, 0.1, 0.0)]), waende='gasse')
        b = halte[0]['b']
        self.assertEqual(b['ergebnis'], 'zugelassen')
        self.assertEqual(b['danach_gebogen']['frei'], 'nein')
        self.assertGreater(b['danach_gebogen']['punkte'], 3)
        self.assertEqual(z['danach_gebogen'], {'nein': 1})
        # kurze Anfahrt, nichts eben gesehen hinten links: nicht bestimmbar
        halte, _ = rechnen_b(*fahrt([(3.0, 0.1, 0.0)]), ziel=(-0.2, 0.6))
        d = halte[0]['b']['danach_gebogen']
        self.assertEqual(d['frei'], 'nicht bestimmbar', d)
        self.assertGreater(d['ungesehen_anteil'], 0.0)
        # ohne Zielpunkt
        halte, _ = rechnen_b(*fahrt([(8.0, 0.1, 0.0)]), ziel=None)
        self.assertEqual(halte[0]['b']['danach_gebogen'],
                         {'frei': 'nicht bestimmbar', 'grund': 'kein Zielpunkt'})

    def test_ziel_vorn_keine_drehung_noetig(self):
        halte, _ = rechnen_b(*fahrt([(8.0, 0.1, 0.0)]), ziel=(1.0, 0.05))
        d = halte[0]['b']['danach_gebogen']
        self.assertEqual((d['frei'], d['grund'], d['drehung_grad']),
                         ('ja', 'keine Drehung nötig', 0.0))

    def test_weg_belegt_hinten_auf_dem_gebogenen_weg(self):
        """Ein Gegenstand steht jetzt dort, wo Amadeus eben gedreht hat (im
        Laser sichtbar): weg_belegt; die eigenen Punkte am Halt zählen nicht."""
        odom, regler, tor, fahrten = fahrt([(6.0, 0.1, 0.0), drehen(25)])
        t, x, y, g = odom[:4]
        q = rm._lage_bei(t, x, y, g, 9.0)
        # rechts vorn, wo die Bugecke vor dem Drehen stand (nicht im Haltebereich)
        welt = waende_am_halt(q) + [tuple(im_rahmen(q, ((0.12, -0.29), (0.18, -0.29))))]
        halte, _ = rechnen_b(odom, regler, tor, fahrten, waende=welt)
        h = halte[0]
        self.assertEqual(h['ergebnis'], 'spur_zu_kurz')
        self.assertEqual(h['b']['ergebnis'], 'weg_belegt')
        self.assertGreater(h['b']['weg_belegt'], 3)
        # ohne den Gegenstand: zugelassen
        halte, _ = rechnen_b(odom, regler, tor, fahrten)
        self.assertEqual(halte[0]['b']['ergebnis'], 'zugelassen')
        self.assertLessEqual(halte[0]['b']['weg_belegt'], 3)

    def test_zusammenfassung_und_zeilen_ohne_koordinaten(self):
        halte, z = rechnen_b(*fahrt([(6.0, 0.1, 0.0), drehen(10)]))
        text = '\n'.join(rm.freikommen_b_zeilen(z))
        self.assertIn('Freikommen, beide Regeln (Auswertung 6, Teil B, P-G1', text)
        self.assertIn('gerade Regel: spur_zu_kurz 1; gebogene Regel: zugelassen 1', text)
        self.assertIn('nur mit der gebogenen zugelassen: 1', text)
        self.assertIn('Halt 1 (Fahrt 1, ', text)
        roh = json.dumps(z, ensure_ascii=False)
        for wert in (X0, Y0):
            for stellen in (1, 2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), text)
                self.assertNotIn(f'{wert:.{stellen}f}', text)
                self.assertNotIn(f'{wert:.{stellen}f}', roh)
        for schluessel in ('_q', '_lagen', '_ueber', '_ziel', '_scan', '_sicht', 'lage'):
            self.assertNotIn(f'"{schluessel}"', roh)
        self.assertIn('nicht berechnet (x)', '\n'.join(
            rm.freikommen_b_zeilen(rm.freikommen_b_zusammenfassen([], 'x'))))

    def test_letzte_bewegung_fenster_0_4_m(self):
        lagen = [(0.01 * k, 0.0, 0.0) for k in range(100)]
        v = rm.letzte_bewegung(FW, lagen)
        self.assertAlmostEqual(v['gehaeuseweg_m'], 0.40, delta=0.011)
        self.assertAlmostEqual(v['achsweg_m'], 0.40, delta=0.011)
        self.assertIsNone(v['bogen_m'])

    def test_drehung_je_intervall(self):
        t = np.arange(0.0, 2.0, 1 / 30)
        dth = rm.drehung_je_intervall(t, (np.arange(0.0, 2.0, 0.02), np.full(100, 0.3)))
        self.assertTrue(np.allclose(dth[1:-2], 0.3 / 30, atol=1e-9))
        # Lücke im Radthema: NaN
        tr = np.concatenate([np.arange(0.0, 0.8, 0.02), np.arange(1.2, 2.0, 0.02)])
        dth = rm.drehung_je_intervall(t, (tr, np.full(len(tr), 0.3)))
        self.assertTrue(np.isnan(dth[30]))
        self.assertTrue(np.isfinite(dth[10]))


try:
    import rosbag2_py
    from rclpy.serialization import serialize_message
    from geometry_msgs.msg import PointStamped, TransformStamped, Twist
    from nav2_msgs.msg import BehaviorTreeLog, BehaviorTreeStatusChange
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import Imu, LaserScan
    from tf2_msgs.msg import TFMessage
    import test_raumfahrt_messung as basis
    ROS = True
except ImportError:          # pragma: no cover
    ROS = False


def aufzeichnung_bauen(pfad, odom, tor=None, regler=None, radodom=None, kreisel=None,
                       voraus=None, fahrten=(), welt=None, t0=3000.0, scan_bis=None,
                       mit_scan=True, cmd_vel=None):
    """Erfundene Aufzeichnung: Odometrie und TF 50 Hz, Befehle 20 Hz, Scans 10 Hz
    aus Wänden (Odometrierahmen), Radthema und Kreisel nach Wunsch."""
    t, x, y, g, v, w = odom
    schreiber = rosbag2_py.SequentialWriter()
    schreiber.open(rosbag2_py.StorageOptions(uri=str(pfad), storage_id='sqlite3'),
                   rosbag2_py.ConverterOptions('cdr', 'cdr'))
    typen = {'/tf': 'tf2_msgs/msg/TFMessage', '/tf_static': 'tf2_msgs/msg/TFMessage',
             '/odom': 'nav_msgs/msg/Odometry', '/behavior_tree_log': 'nav2_msgs/msg/BehaviorTreeLog'}
    if mit_scan:
        typen['/scan_normiert'] = 'sensor_msgs/msg/LaserScan'
    if tor is not None:
        typen['/cmd_vel_nav'] = 'geometry_msgs/msg/Twist'
    if regler is not None:
        typen['/cmd_vel_nav_raw'] = 'geometry_msgs/msg/Twist'
    if cmd_vel is not None:
        typen['/cmd_vel'] = 'geometry_msgs/msg/Twist'
    if radodom is not None:
        typen[rm.RAD_ODOM] = 'nav_msgs/msg/Odometry'
    if kreisel is not None:
        typen[rm.KREISEL_ROH] = 'sensor_msgs/msg/Imu'
    if voraus is not None:
        typen['/lookahead_point'] = 'geometry_msgs/msg/PointStamped'
    for i, (name, typ) in enumerate(typen.items()):
        try:
            meta = rosbag2_py.TopicMetadata(id=i, name=name, type=typ, serialization_format='cdr')
        except TypeError:
            meta = rosbag2_py.TopicMetadata(name=name, type=typ, serialization_format='cdr')
        schreiber.create_topic(meta)
    nachrichten = []

    def tr(eltern, kind, zeit, px, py, pg):
        m = TransformStamped()
        m.header.frame_id, m.child_frame_id = eltern, kind
        m.header.stamp = basis.zeit(zeit)
        m.transform.translation.x, m.transform.translation.y = px, py
        m.transform.rotation = basis.quat(pg)
        return m
    nachrichten.append((t0, '/tf_static', TFMessage(transforms=[
        tr('base_link', 'laser_frame', t0, LASER[0], LASER[1], LASER[2])])))
    for k in range(len(t)):
        o = Odometry()
        o.header.stamp = basis.zeit(t0 + t[k])
        o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
        o.pose.pose.position.x, o.pose.pose.position.y = float(x[k]), float(y[k])
        o.pose.pose.orientation = basis.quat(float(g[k]))
        o.twist.twist.linear.x, o.twist.twist.angular.z = float(v[k]), float(w[k])
        nachrichten.append((t0 + t[k] + 0.01, '/odom', o))
        nachrichten.append((t0 + t[k] + 0.01, '/tf', TFMessage(transforms=[
            tr('odom', 'base_link', t0 + t[k], float(x[k]), float(y[k]), float(g[k]))])))
    for thema, reihe in (('/cmd_vel_nav', tor), ('/cmd_vel_nav_raw', regler),
                         ('/cmd_vel', cmd_vel)):
        if reihe is None:
            continue
        for tt, vv, ww in zip(*reihe):
            tw = Twist()
            tw.linear.x, tw.angular.z = float(vv), float(ww)
            nachrichten.append((t0 + tt + 0.011, thema, tw))
    if radodom is not None:
        for tt, vv, ww in zip(*radodom):
            o = Odometry()
            o.header.stamp = basis.zeit(t0 + tt)
            o.twist.twist.linear.x, o.twist.twist.angular.z = float(vv), float(ww)
            nachrichten.append((t0 + tt + 0.012, rm.RAD_ODOM, o))
    if kreisel is not None:
        for tt, ww in zip(*kreisel):
            m = Imu()
            m.header.stamp = basis.zeit(t0 + tt)
            m.angular_velocity.z = float(ww)
            nachrichten.append((t0 + tt + 0.005, rm.KREISEL_ROH, m))
    if voraus is not None:
        for tt, vx, vy in voraus:
            p = PointStamped()
            p.header.frame_id = 'base_link'
            p.header.stamp = basis.zeit(t0 + tt)
            p.point.x, p.point.y = float(vx), float(vy)
            nachrichten.append((t0 + tt + 0.01, '/lookahead_point', p))
    if mit_scan:
        ende = scan_bis if scan_bis is not None else float(t[-1])
        for k in range(int(ende / 0.1)):
            s = 0.05 + 0.1 * k
            lage = rm._lage_bei(np.asarray(t), x, y, g, s)
            r = strahlen(welt or [], rm._verknuepfen(lage, LASER))
            scan = LaserScan()
            scan.header.frame_id = 'laser_frame'
            scan.header.stamp = basis.zeit(t0 + s)
            scan.angle_min = -math.pi
            scan.angle_increment = 2 * math.pi / N_STRAHLEN
            scan.angle_max = scan.angle_min + scan.angle_increment * (N_STRAHLEN - 1)
            scan.range_min, scan.range_max = 0.05, 25.0
            scan.scan_time, scan.time_increment = 0.1, 0.1 / N_STRAHLEN
            scan.ranges = [float(r_) for r_ in r]
            nachrichten.append((t0 + s + 0.02, '/scan_normiert', scan))
    for f in fahrten:
        for tt, a, b in ((f['start'], 'IDLE', 'RUNNING'), (f['ende_s'], 'RUNNING', 'FAILURE')):
            log = BehaviorTreeLog()
            log.timestamp = basis.zeit(t0 + tt + 0.02)
            ev = BehaviorTreeStatusChange()
            ev.timestamp, ev.node_name, ev.previous_status, ev.current_status = \
                basis.zeit(t0 + tt), 'Raumfahrt', a, b
            log.event_log = [ev]
            nachrichten.append((t0 + tt + 0.02, '/behavior_tree_log', log))
    nachrichten.sort(key=lambda m: m[0])
    for zeit, thema, msg in nachrichten:
        schreiber.write(thema, serialize_message(msg), int(zeit * 1e9))
    del schreiber


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class DurchlaufTeilBTest(unittest.TestCase):
    """Gebaute Aufzeichnung: gerade Anfahrt, 10 Grad Drehen, Halt an einem
    Pfosten; Radthema /fusion/hwt601/wheel_odom_raw und Zielpunkt vorhanden."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        odom, regler, tor, fahrten = fahrt([(6.0, 0.1, 0.0), drehen(10)], halt=8.0)
        t, x, y, g, v, w = odom
        q = rm._lage_bei(t, x, y, g, t[-1])
        cls.pfad = cls.tmp / 'mit'
        aufzeichnung_bauen(cls.pfad, odom, tor=tor, regler=regler,
                           radodom=(t[::2], v[::2], w[::2]),
                           voraus=[(8.0, 0.6, 0.6)], fahrten=fahrten,
                           welt=waende_am_halt(q))
        cls.e = rm.auswerten(cls.pfad, drehgrenze=20.0, vollscan=False, lagepruefung=False)
        cls.text = rm.bericht_text(cls.e)
        cls.ohne = cls.tmp / 'ohne'
        aufzeichnung_bauen(cls.ohne, odom, tor=None, regler=regler, fahrten=fahrten,
                           welt=waende_am_halt(q))
        cls.e_ohne = rm.auswerten(cls.ohne, drehgrenze=20.0, vollscan=False, lagepruefung=False)

    def test_halt_mit_beiden_regeln(self):
        z = self.e['freikommen_b']
        self.assertEqual(z.get('fehlt'), None, z)
        self.assertEqual(z['raeder'], rm.RAD_ODOM)
        self.assertFalse(z['ohne_drehpruefung'])
        self.assertEqual(z['anlass_regler'], 1)
        self.assertEqual(z['gerade'], {'spur_zu_kurz': 1})
        self.assertEqual(z['gebogen'], {'zugelassen': 1})
        h = z['halte'][0]
        self.assertAlmostEqual(h['vorher']['dreh_stelle_grad'], 10.0, delta=1.6)
        self.assertIn(h['gebogen']['danach']['frei'], ('ja', 'nicht bestimmbar'))

    def test_bericht_nur_zahlen(self):
        self.assertIn('Freikommen, beide Regeln (Auswertung 6, Teil B, P-G1', self.text)
        self.assertIn('Drehung laut Rädern aus /fusion/hwt601/wheel_odom_raw', self.text)
        roh = json.dumps(self.e['freikommen_b'], ensure_ascii=False, default=float)
        for wert in (X0, Y0):
            for stellen in (2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), self.text)
                self.assertNotIn(f'{wert:.{stellen}f}', self.text)
                self.assertNotIn(f'{wert:.{stellen}f}', roh)

    def test_fehlendes_thema_wird_genannt(self):
        z = self.e_ohne['freikommen_b']
        self.assertEqual(z, {'fehlt': 'Thema fehlt in der Aufzeichnung: /cmd_vel_nav '
                                      '(Ausgang des Fahrtors)'})
        self.assertIn('Teil B, P-G1; gerade Spur und gebogene Spur dieses Stands, ohne '
                      'Stetigkeit und Lage – obere Schranke): nicht berechnet (Thema fehlt in '
                      'der Aufzeichnung: /cmd_vel_nav', rm.bericht_text(self.e_ohne))



# --- Auswertung 7 --------------------------------------------------------------

def stand_reihe(dauer, drift=0.0, rauschen=0.0, takt=0.02, samen=7, g0=0.0):
    """Odometrie im Stand: Gier driftet mit ``drift`` rad/s (plus Rauschen)."""
    rng = np.random.default_rng(samen)
    t = np.arange(0.0, dauer, takt)
    g = g0 + drift * t + rng.normal(0.0, rauschen, len(t))
    w = np.full(len(t), drift) + rng.normal(0.0, rauschen * 5, len(t))
    return [t, np.full(len(t), X0), np.full(len(t), Y0), g, np.zeros(len(t)), w]


class KreiselImStandTest(unittest.TestCase):

    def test_drift_und_vorschlag(self):
        drift = math.radians(0.004)                     # 14,4 Grad je Stunde
        t, x, y, g, v, w = stand_reihe(60.0, drift, rauschen=2e-5)
        a = rm.kreisel_im_stand(t, v, w, g, np.zeros(0), {'t': [], 'w': []}, False)
        self.assertEqual(len(a['fenster']), 1)
        d = a['fenster'][0]
        self.assertAlmostEqual(d['dauer_s'], 60.0, delta=0.05)
        self.assertAlmostEqual(d['drift_rad_s'], drift, delta=2e-6)
        self.assertAlmostEqual(a['drift_max_rad_s'], drift, delta=3e-6)
        # Frist des gebogenen Pakets seit G1b 16,5 s (Baum 18 s), vorher 13,5 s;
        # seit dem 15.12.2026 (Befund der Gegenpruefung) dazu bis 1 s bis zum
        # ersten Befehl und 1 s Auslauf, Drift hoechstens 1,85 mm / 0,786 m
        # statt 0,0019 rad
        zugabe = FW.ZEIT_BIS_BEFEHL_S + FW.AUSLAUF_S
        self.assertEqual(zugabe, 2.0)
        self.assertAlmostEqual(FW.GIERDRIFT_RAD_MAX, 0.00235, delta=1e-5)
        self.assertAlmostEqual(
            a['vorschlag_gebogen_s'],
            FW.GIERDRIFT_RAD_MAX / a['drift_max_rad_s'] - FW.FRIST_MAX_S - zugabe, delta=1e-6)
        self.assertEqual(FW.FRIST_MAX_S, 16.5)
        self.assertAlmostEqual(
            a['vorschlag_gerade_s'],
            min(25.0, FW.GIERDRIFT_RAD_MAX / a['drift_max_rad_s'] - rm.FK_FRIST_GERADE_S
                - zugabe), delta=1e-6)
        self.assertAlmostEqual(a['vorschlag_gebogen_s'], 15.2, delta=1.5)
        zeilen = '\n'.join(rm.auswertung_7_zeilen({'a': a}))
        self.assertIn('VORSCHLAG (nicht übernommen, Entwurf 2.3)', zeilen)
        self.assertNotIn('Reserve vergrößern', zeilen)
        self.assertIn('Thema fehlt in der Aufzeichnung: /shadow/hwt601/imu/yaw_rate', zeilen)

    def test_starke_drift_reserve_statt_kuerzen(self):
        t, x, y, g, v, w = stand_reihe(45.0, math.radians(1.0) / 35.0)
        a = rm.kreisel_im_stand(t, v, w, g, np.zeros(0), {'t': [], 'w': []}, False)
        self.assertLess(a['vorschlag_gebogen_s'], 5.0)
        self.assertIn('Reserve vergrößern', '\n'.join(rm.auswertung_7_zeilen({'a': a})))

    def test_fahrbefehl_unterbricht_den_stand(self):
        t, x, y, g, v, w = stand_reihe(90.0, 1e-5)
        befehle = np.array([30.0])                       # ein Befehl ungleich null
        a = rm.kreisel_im_stand(t, v, w, g, befehle, {'t': [], 'w': []}, False)
        self.assertEqual(len(a['fenster']), 1)           # 30,5 bis 90 s
        self.assertAlmostEqual(a['fenster'][0]['dauer_s'], 59.5, delta=0.05)
        a = rm.kreisel_im_stand(t, v, w, g, np.array([30.0, 60.0]), {'t': [], 'w': []}, False)
        self.assertTrue(a.get('kein_stand'))
        self.assertIn('kein Stand von mindestens 40 s ohne Fahrbefehl',
                      '\n'.join(rm.auswertung_7_zeilen({'a': a})))

    def test_kreisel_roh_im_mittel(self):
        t, x, y, g, v, w = stand_reihe(50.0, 2e-5)
        roh = {'t': list(t), 'w': [2e-5] * len(t)}
        a = rm.kreisel_im_stand(t, v, w, g, np.zeros(0), roh, False)
        self.assertAlmostEqual(a['fenster'][0]['kreisel_roh_mittel_rad_s'], 2e-5, delta=1e-9)


def drehen_reihe(raeder_faktor=1.2, w=0.2, dauer=3.0, takt=0.02, versatz=0.0):
    """1 s stehen, auf der Stelle drehen, 1 s stehen; Räder zeigen den Faktor."""
    t = np.arange(0.0, dauer + 2.0, takt)
    dreht = (t >= 1.0) & (t < 1.0 + dauer)
    ww = np.where(dreht, w, 0.0)
    g = np.concatenate([[0.0], np.cumsum(ww[:-1] * takt)])
    x = X0 + versatz * np.sin(g)                       # base_link wandert beim Drehen
    y = Y0 + versatz * (1 - np.cos(g))
    v = np.zeros(len(t))
    radodom = {'t': list(t), 'v': [0.0] * len(t), 'w': list(ww * raeder_faktor)}
    return t, v, ww, x, y, g, radodom


class DrehenRaederKreiselTest(unittest.TestCase):

    def test_drehen_mit_schlupf(self):
        t, v, w, x, y, g, radodom = drehen_reihe(1.2, versatz=0.01)
        raeder = (np.asarray(radodom['t']), np.asarray(radodom['w']))
        b = rm.drehen_raeder_kreisel(t, v, w, x, y, g, raeder, {'t': [], 'w': []},
                                     [{'start': 0.0, 'ende_s': 6.0}])
        self.assertEqual(len(b['stuecke']), 1)
        e = b['stuecke'][0]
        self.assertAlmostEqual(e['kreisel_grad'], math.degrees(0.6), delta=0.5)
        self.assertAlmostEqual(e['verhaeltnis'], 1.2, delta=0.02)
        self.assertAlmostEqual(e['unterschied_grad'], 0.2 * math.degrees(0.6), delta=0.6)
        self.assertFalse(e['pruefung_loest_aus'])         # 20 % liegt in 0,3 x + 0,02
        # base_link wandert 1 cm Halbmesser: Weg je Grad = 0,01 m x pi/180
        self.assertAlmostEqual(e['weg_mm_je_grad'], 10.0 * math.pi / 180, delta=0.02)
        self.assertEqual(b['drehpruefung_ausloesungen'], 0)
        # Räder halb so viel: die vorläufige Drehprüfung löste aus
        t, v, w, x, y, g, radodom = drehen_reihe(0.5)
        raeder = (np.asarray(radodom['t']), np.asarray(radodom['w']))
        b = rm.drehen_raeder_kreisel(t, v, w, x, y, g, raeder, {'t': [], 'w': []},
                                     [{'start': 0.0, 'ende_s': 6.0}])
        self.assertTrue(b['stuecke'][0]['pruefung_loest_aus'])
        self.assertEqual(b['drehpruefung_ausloesungen'], 1)
        zeilen = '\n'.join(rm.auswertung_7_zeilen({'b': b}))
        self.assertIn('Räder/Kreisel Median 0,500', zeilen)
        self.assertIn('hätte 1-mal die Spur geleert', zeilen)

    def test_ohne_radthema(self):
        t, v, w, x, y, g, _ = drehen_reihe()
        b = rm.drehen_raeder_kreisel(t, v, w, x, y, g, None, {'t': [], 'w': []})
        self.assertTrue(b['raeder_fehlen'])
        self.assertNotIn('verhaeltnis', b['stuecke'][0])
        self.assertIn('(b) Thema fehlt in der Aufzeichnung: /fusion/hwt601/wheel_odom_raw '
                      'oder Encoderstände', '\n'.join(rm.auswertung_7_zeilen({'b': b})))


class RauschenTest(unittest.TestCase):

    def test_kleines_tempo_und_stand(self):
        rng = np.random.default_rng(3)
        takt = 0.02
        t = np.arange(0.0, 30.0, takt)
        faehrt = (t >= 10.0) & (t < 20.0)
        soll = np.where(faehrt, 0.03, 0.0)
        links = soll + rng.normal(0.0, 0.001, len(t))
        rechts = soll + rng.normal(0.0, 0.002, len(t))
        radodom = {'t': list(t), 'v': list(0.5 * (links + rechts)),
                   'w': list((rechts - links) / rm.RAD_ABSTAND_M)}
        tempo = rm.rad_tempo(radodom, {})
        ct = np.arange(9.9, 20.0, 0.05)
        kette = {'/cmd_vel': (ct, np.full(len(ct), 0.03), np.zeros(len(ct)))}
        v = np.where(faehrt, 0.03, 0.0)
        w = np.zeros(len(t))
        g = np.zeros(len(t))
        c = rm.rauschen(t, v, w, g, rm.befehl_zeiten(kette), tempo, kette)
        k = c['raeder']['klein']
        self.assertEqual((k['thema'], k['stuecke']), ('/cmd_vel', 1))
        self.assertAlmostEqual(k['links_std'], 0.001, delta=0.0003)
        self.assertAlmostEqual(k['rechts_std'], 0.002, delta=0.0005)
        self.assertGreater(c['stand']['staende'], 0)
        self.assertIn('stand', c['raeder'])
        zeilen = '\n'.join(rm.auswertung_7_zeilen({'c': c}))
        self.assertIn('(c) Radgeschwindigkeiten bei kleinem Tempo (1 Stücke', zeilen)

    def test_ohne_befehlsthema_und_ohne_raeder(self):
        t, x, y, g, v, w = stand_reihe(20.0)
        c = rm.rauschen(t, v, w, g, np.zeros(0), None, {})
        self.assertEqual(c['raeder'], {'fehlt': 'Thema fehlt in der Aufzeichnung: '
                                                '/fusion/hwt601/wheel_odom_raw oder '
                                                'Encoderstände in /base_hardware/state_json'})
        radodom = {'t': list(t), 'v': [0.0] * len(t), 'w': [0.0] * len(t)}
        c = rm.rauschen(t, v, w, g, np.zeros(0), rm.rad_tempo(radodom, {}), {})
        self.assertEqual(c['raeder']['klein'],
                         {'fehlt': 'Thema fehlt in der Aufzeichnung: /cmd_vel oder '
                                   '/cmd_vel_smoothed'})


class EigenePunkteTest(unittest.TestCase):

    def test_umriss_polster_mast(self):
        punkte = np.array([(0.0, 0.0), (0.30, 0.22), (0.32, 0.0), (0.0, 0.24), (-0.12, 0.0),
                           (0.5, 0.0)])
        richtung = np.array([90.0, 90.0, 90.0, 90.0, 180.0, 0.0])
        self.assertEqual(rm.eigene_punkte(punkte, richtung), (2, 3, 2, 2))
        z = rm.eigene_punkte_zusammen([(2, 3, 2, 2), (0, 0, 0, 0)])
        self.assertEqual(z['scans'], 2)
        self.assertEqual(z['ohne_polster']['max'], 2)
        self.assertAlmostEqual(z['polster']['anteil_mit_punkt'], 0.5)
        self.assertEqual(rm.eigene_punkte_zusammen([]), {'scans': 0})

    def test_konturen_wie_realprofil(self):
        import yaml
        p = yaml.safe_load(rm.NAV2_REAL.read_text(encoding='utf-8'))
        lc = p['local_costmap']['local_costmap']['ros__parameters']
        roh = yaml.safe_load(lc['footprint'])
        hinten, vorn, halb = rm.EIGEN_OHNE_POLSTER
        self.assertEqual((-hinten, vorn, halb), (-min(x for x, _ in roh), max(x for x, _ in roh),
                                                  max(y for _, y in roh)))
        rand = lc['footprint_padding']
        self.assertEqual(rm.EIGEN_MIT_POLSTER, (round(hinten - rand, 3), round(vorn + rand, 3),
                                                round(halb + rand, 3)))

    def test_frist_gerade_wie_fahrtor(self):
        tor = (rm.REPO / 'src' / 'robot_navigation' / 'robot_navigation'
               / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
        self.assertIn('FREIKOMMEN_MAX_RUECK_MPS = 0.036\n', tor)
        self.assertIn('FREIKOMMEN_FRIST_RESERVE_S = 1.5\n', tor)
        self.assertIn('FREIKOMMEN_OHNE_FORTSCHRITT_HOECHSTENS_S = 3.0\n', tor)
        self.assertAlmostEqual(rm.FK_FRIST_GERADE_S, BS.spur.RUECK_MAX_M / 0.036 + 3.5 + 1.5)


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class DurchlaufAuswertung7Test(unittest.TestCase):
    """Gebaute Aufzeichnungen: 45 s Stand mit Drift, dann Drehen mit Schlupf,
    dann kleines Tempo; mit Rad-, Kreisel- und Laserthema und ohne."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        takt = 0.02
        t = np.arange(0.0, 62.0, takt)
        drift = math.radians(0.003)
        dreht = (t >= 46.0) & (t < 49.0)
        faehrt = (t >= 52.0) & (t < 58.0)
        w = np.where(dreht, 0.2, drift)
        v = np.where(faehrt, 0.03, 0.0)
        g = np.concatenate([[0.0], np.cumsum(w[:-1] * takt)])
        x = X0 + np.concatenate([[0.0], np.cumsum((v * np.cos(g))[:-1] * takt)])
        y = Y0 + np.concatenate([[0.0], np.cumsum((v * np.sin(g))[:-1] * takt)])
        odom = [t, x, y, g, v, w]
        w_rad = np.where(dreht, 0.24, 0.0)
        radodom = (t[::2], v[::2], w_rad[::2])
        kreisel = (t[::2], w[::2])
        ct = np.arange(46.0, 58.0, 0.05)
        cmd = (ct, np.where((ct >= 52.0), 0.03, 0.0), np.where(ct < 49.0, 0.2, 0.0))
        welt = [((X0 + 0.20, Y0 + 0.10), (X0 + 0.22, Y0 + 0.10)),
                ((X0 + 0.32, Y0 - 0.05), (X0 + 0.32, Y0 + 0.05))]
        cls.mit = cls.tmp / 'mit'
        aufzeichnung_bauen(cls.mit, odom, radodom=radodom, kreisel=kreisel, cmd_vel=cmd,
                           tor=cmd, welt=welt, scan_bis=44.0,
                           fahrten=[{'start': 45.5, 'ende_s': 61.0}])
        cls.e = rm.auswerten(cls.mit, drehgrenze=20.0, vollscan=False, lagepruefung=False)
        cls.text = rm.bericht_text(cls.e)
        cls.ohne = cls.tmp / 'ohne'
        aufzeichnung_bauen(cls.ohne, odom, mit_scan=False)
        cls.e_ohne = rm.auswerten(cls.ohne, drehgrenze=20.0, vollscan=False, lagepruefung=False)
        cls.text_ohne = rm.bericht_text(cls.e_ohne)

    def test_alle_teile(self):
        z = self.e['auswertung_7']
        a = z['a']
        self.assertEqual(len(a['fenster']), 1)
        self.assertAlmostEqual(a['fenster'][0]['drift_rad_s'], math.radians(0.003), delta=2e-6)
        self.assertAlmostEqual(a['fenster'][0]['kreisel_roh_mittel_rad_s'],
                               math.radians(0.003), delta=1e-7)
        self.assertFalse(a['kreisel_roh_fehlt'])
        e = z['b']['stuecke'][0]
        self.assertAlmostEqual(e['verhaeltnis'], 1.2, delta=0.03)
        self.assertAlmostEqual(e['kreisel_roh_grad'], math.degrees(0.6), delta=1.0)
        k = z['c']['raeder']['klein']
        # Drehen (je Rad 0,038 m/s) und Fahren mit 0,03 m/s: zwei Stücke
        self.assertEqual((k['thema'], k['stuecke']), ('/cmd_vel', 2))
        d = z['d']
        self.assertGreater(d['scans'], 300)
        self.assertGreaterEqual(d['ohne_polster']['max'], 1)
        self.assertGreaterEqual(d['polster']['max'], 1)
        self.assertAlmostEqual(d['ohne_polster']['anteil_mit_punkt'], 1.0)

    def test_bericht_nur_zahlen_und_stand(self):
        self.assertIn('Stand der Auswertung raumfahrt_messung 11', self.text.splitlines()[0])
        self.assertIn('Kreisel, Räder und eigene Laserpunkte (Auswertung 7, P-G3 und P-G7):',
                      self.text)
        self.assertIn('(a) VORSCHLAG (nicht übernommen', self.text)
        self.assertIn('(d) Laserpunkte im eigenen Umriss je Scan im Stand (', self.text)
        # P-G7 verlangt freie Umgebung; die Auswertung prüft sie nicht und sagt es
        zeile = next(z for z in self.text.splitlines() if '(d) Laserpunkte im eigenen' in z)
        self.assertIn('ob die Umgebung frei war, prüft die Auswertung nicht: eigene Punkte '
                      'belegt nur eine Standaufnahme bei freier Umgebung (P-G7); im Polster '
                      'können sonst fremde liegen', zeile)
        self.assertNotIn('Eigene Laserpunkte', self.text)
        for wert in (X0, Y0):
            for stellen in (2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), self.text)
                self.assertNotIn(f'{wert:.{stellen}f}', self.text)

    def test_fehlende_themen_je_teil(self):
        z = self.e_ohne['auswertung_7']
        self.assertTrue(z['a']['befehle_fehlen'])
        self.assertTrue(z['a']['kreisel_roh_fehlt'])
        self.assertTrue(z['b']['raeder_fehlen'])
        self.assertIn('fehlt', z['c']['raeder'])
        self.assertEqual(z['d'], {'fehlt': 'Thema fehlt in der Aufzeichnung: /scan_normiert'})
        for zeile in ('(a) Thema fehlt in der Aufzeichnung: /cmd_vel_nav und /cmd_vel',
                      '(a) Thema fehlt in der Aufzeichnung: /shadow/hwt601/imu/yaw_rate',
                      '(b) Thema fehlt in der Aufzeichnung: /fusion/hwt601/wheel_odom_raw',
                      '(c) Radgeschwindigkeiten: Thema fehlt in der Aufzeichnung',
                      '(d) Laserpunkte im eigenen Umriss: Thema fehlt in der Aufzeichnung: '
                      '/scan_normiert'):
            self.assertIn(zeile, self.text_ohne)


if __name__ == '__main__':
    unittest.main()

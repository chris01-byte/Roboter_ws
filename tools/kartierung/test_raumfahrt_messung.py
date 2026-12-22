"""Tests für tools/kartierung/raumfahrt_messung.py (K-6f, Messung des Drehens).

Reine Rechnung ohne ROS; der Durchlauf mit einer gebauten Aufzeichnung läuft
nur, wenn rosbag2_py und die Nachrichtentypen vorhanden sind.
"""
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raumfahrt_messung as rm  # noqa: E402


def gitter(breite=200, hoehe=200, aufl=0.03, ox=0.0, oy=0.0, wert=0):
    return rm.Gitter(breite, hoehe, aufl, ox, oy, np.full(breite * hoehe, wert, dtype=np.int16))


def setzen(g, x, y, wert):
    mx, my, drin = g.zellen(np.array([[x, y]]))
    assert drin[0]
    g.feld[my[0], mx[0]] = wert


def polstern(g, quellen_xy, radius=rm.KONTUR_M):
    """Kostenkarte wie die Polsterung: tödlich an den Quellen, 99 im Radius."""
    ys, xs = np.mgrid[0:g.hoehe, 0:g.breite]
    mitten = np.stack([g.ox + (xs + 0.5) * g.aufloesung, g.oy + (ys + 0.5) * g.aufloesung], -1)
    for qx, qy in quellen_xy:
        d = np.hypot(mitten[..., 0] - qx, mitten[..., 1] - qy)
        g.feld[(d <= radius) & (g.feld < 99)] = 99
    for qx, qy in quellen_xy:
        setzen(g, qx, qy, 100)


class TfTest(unittest.TestCase):
    def baum(self):
        tf = rm.TfBaum()
        tf.statisch_setzen('base_link', 'laser_frame', 0.245, 0.0, math.pi / 2)
        tf.dynamisch_dazu('odom', 'base_link', 0.0, 0.0, 0.0, 0.0)
        tf.dynamisch_dazu('odom', 'base_link', 1.0, 1.0, 0.0, 0.0)
        tf.dynamisch_dazu('map', 'odom', 0.0, 2.0, 3.0, math.pi / 2)
        tf.dynamisch_dazu('map', 'odom', 1.0, 2.0, 3.0, math.pi / 2)
        return tf.fertig()

    def test_kette_und_interpolation(self):
        lage = self.baum().lage('map', 'laser_frame', [0.5])[0]
        np.testing.assert_allclose(lage[:2], [2.0, 3.745], atol=1e-9)
        self.assertAlmostEqual(abs(lage[2]), math.pi, places=9)

    def test_ausserhalb_nan(self):
        tf = self.baum()
        self.assertTrue(np.isnan(tf.lage('map', 'base_link', [1.0 + rm.TF_SPIEL_S + 0.05])[0][0]))
        self.assertFalse(np.isnan(tf.lage('map', 'base_link', [1.0 + rm.TF_SPIEL_S - 0.05])[0][0]))
        self.assertTrue(np.isnan(tf.lage('map', 'unbekannt', [0.5])).all())

    def test_gier_ueber_den_sprung(self):
        tf = rm.TfBaum()
        tf.dynamisch_dazu('map', 'base_link', 0.0, 0, 0, math.pi - 0.1)
        tf.dynamisch_dazu('map', 'base_link', 1.0, 0, 0, -math.pi + 0.1)
        tf.fertig()
        self.assertAlmostEqual(abs(tf.lage('map', 'base_link', [0.5])[0][2]), math.pi, places=6)


class KartenTest(unittest.TestCase):
    def test_abstand_ersatz_wie_scipy(self):
        belegt = np.zeros((60, 60), dtype=bool)
        belegt[30, 10:50] = True
        belegt[5, 5] = True
        a = rm.abstandsfeld(belegt, 0.03, bis_m=0.5)
        import importlib
        echt = importlib.import_module
        try:
            echt('scipy.ndimage')
        except ImportError:
            self.skipTest('scipy fehlt')
        sys.modules['scipy.ndimage_sperre'] = None
        orig = sys.modules.get('scipy.ndimage')
        sys.modules['scipy.ndimage'] = None
        try:
            b = rm.abstandsfeld(belegt, 0.03, bis_m=0.5)
        finally:
            if orig is not None:
                sys.modules['scipy.ndimage'] = orig
            else:
                del sys.modules['scipy.ndimage']
        np.testing.assert_allclose(a, b, atol=1e-9)

    def test_karten_abstand(self):
        k = gitter(100, 100)
        k.feld[50, :] = 100
        ka = rm.KartenAbstand(k)
        d = ka.abstand(np.array([[1.5, 1.515], [1.5, 1.665], [9.0, 9.0]]))
        self.assertAlmostEqual(d[0], 0.0)
        self.assertAlmostEqual(d[1], 0.15, places=6)
        self.assertTrue(np.isnan(d[2]))


class BaumTest(unittest.TestCase):
    EREIGNISSE = [
        (1.0, 'Raumfahrt', 'IDLE', 'RUNNING'),
        (1.0, 'GlobaleLaserebeneLeeren', 'IDLE', 'SUCCESS'),
        (1.1, 'IsPathValid', 'IDLE', 'FAILURE'),            # leerer Weg zu Beginn
        (1.1, 'ComputePathToPose', 'IDLE', 'RUNNING'),
        (1.2, 'ComputePathToPose', 'RUNNING', 'SUCCESS'),
        (3.0, 'IsPathValid', 'IDLE', 'FAILURE'),
        (3.0, 'ComputePathToPose', 'IDLE', 'RUNNING'),
        (3.1, 'ComputePathToPose', 'RUNNING', 'FAILURE'),
        (3.1, 'FollowPath', 'RUNNING', 'FAILURE'),
        (3.1, 'IsPathValid', 'IDLE', 'FAILURE'),
        (3.1, 'WegVersperrtWarten', 'IDLE', 'RUNNING'),
        (6.1, 'GlobalUpdatedGoal', 'IDLE', 'SUCCESS'),
        (9.0, 'Raumfahrt', 'RUNNING', 'FAILURE'),
        (20.0, 'Raumfahrt', 'IDLE', 'RUNNING'),
    ]

    def test_fahrten(self):
        f = rm.fahrten_aus_baum(self.EREIGNISSE)
        self.assertEqual(len(f), 2)
        self.assertEqual((f[0]['start'], f[0]['ende'], f[0]['ausgang']), (1.0, 9.0, 'FAILURE'))
        self.assertIsNone(f[1]['ende'])

    def test_rollen_der_pruefungen(self):
        o = rm.baum_ereignisse_ordnen(self.EREIGNISSE)
        self.assertEqual(o['neuplanen'], [1.1, 3.0])
        self.assertEqual(o['warten_pruefung'], [3.1])
        z = o['zaehler']
        self.assertEqual((z['neuer_weg_angefragt'], z['weg_gefunden'], z['kein_weg']), (2, 1, 1))
        self.assertEqual((z['warten'], z['fahren_gescheitert'], z['ziel_geaendert']), (1, 1, 1))
        self.assertEqual(z['laserebene_geleert'], 1)

    def test_leerer_weg_nach_kein_weg(self):
        ereignisse = [
            (1.0, 'IsPathValid', 'IDLE', 'FAILURE'), (1.0, 'ComputePathToPose', 'IDLE', 'RUNNING'),
            (1.1, 'ComputePathToPose', 'RUNNING', 'FAILURE'),
            (1.1, 'IsPathValid', 'IDLE', 'FAILURE'), (1.1, 'WegVersperrtWarten', 'IDLE', 'RUNNING'),
            (4.1, 'IsPathValid', 'IDLE', 'FAILURE'), (4.1, 'ComputePathToPose', 'IDLE', 'RUNNING'),
            (4.2, 'ComputePathToPose', 'RUNNING', 'SUCCESS'),
            (6.0, 'IsPathValid', 'IDLE', 'FAILURE'), (6.0, 'ComputePathToPose', 'IDLE', 'RUNNING')]
        o = rm.baum_ereignisse_ordnen(ereignisse)
        self.assertEqual(o['neuplanen'], [1.0, 4.1, 6.0])
        self.assertEqual(o['neuplanen_leer'], [4.1])
        self.assertEqual(o['warten_pruefung'], [1.1])
        # abgebrochene Planung (halt) leert den Weg ebenso
        o = rm.baum_ereignisse_ordnen([
            (1.0, 'ComputePathToPose', 'IDLE', 'RUNNING'), (1.1, 'ComputePathToPose', 'RUNNING', 'IDLE'),
            (2.0, 'IsPathValid', 'IDLE', 'FAILURE'), (2.0, 'ComputePathToPose', 'IDLE', 'RUNNING')])
        self.assertEqual(o['neuplanen_leer'], [2.0])

    def test_ersatz_ohne_baum(self):
        f = rm.fahrten_aus_bewegung([1, 2, 3, 11])
        self.assertEqual([(a['start'], a['ende']) for a in f], [(1.0, 3.0), (11.0, 11.0)])


class WegTest(unittest.TestCase):
    def setUp(self):
        self.k = gitter()
        self.weg = np.stack([np.linspace(1.0, 5.0, 81), np.full(81, 3.0)], 1)
        self.lage = np.array([2.0, 3.0, 0.0])

    def test_frei(self):
        self.assertIsNone(rm.weg_sperre(self.k, self.weg, self.lage))

    def test_hinter_amadeus_zaehlt_nicht(self):
        setzen(self.k, 1.2, 3.0, 99)
        self.assertIsNone(rm.weg_sperre(self.k, self.weg, self.lage))

    def test_vorn_gesperrt(self):
        setzen(self.k, 3.0, 3.0, 99)
        setzen(self.k, 4.0, 3.0, 100)
        s = rm.weg_sperre(self.k, self.weg, self.lage)
        self.assertAlmostEqual(s['entlang_m'], 1.0, delta=0.06)
        self.assertGreaterEqual(s['anzahl'], 2)

    def test_hohe_kosten_unter_99_sperren_nicht(self):
        self.k.feld[:, :] = 98
        self.assertIsNone(rm.weg_sperre(self.k, self.weg, self.lage))

    def test_voraus_winkel(self):
        self.assertAlmostEqual(rm.voraus_winkel(self.weg, self.lage), 0.0, places=6)
        hoch = np.stack([np.full(30, 2.0), np.linspace(3.0, 4.0, 30)], 1)
        self.assertAlmostEqual(rm.voraus_winkel(hoch, self.lage), math.pi / 2, places=6)
        self.assertGreater(abs(rm.voraus_winkel(hoch, self.lage)), rm.DREH_SCHWELLE_RAD)

    def test_voraus_wie_rpp(self):
        # Weg knickt 0,2 m vor Amadeus um 90° nach links: RPP zielt auf den
        # Punkt im Abstand 0,4 m (euklidisch), nicht nach 0,4 m Bogenlänge
        weg = np.array([[2.0, 3.0], [2.1, 3.0], [2.2, 3.0], [2.2, 3.1], [2.2, 3.2],
                        [2.2, 3.3], [2.2, 3.4], [2.2, 3.5]])
        a = rm.voraus_winkel(weg, self.lage)
        erwartet = math.atan2(math.sqrt(0.4 ** 2 - 0.2 ** 2), 0.2)
        self.assertAlmostEqual(a, erwartet, places=6)

    def test_richtung(self):
        self.assertEqual(rm.richtung_text(1.0, 0.0, 0.0), 'vorn')
        self.assertEqual(rm.richtung_text(0.0, -1.0, 0.0), 'rechts')
        self.assertEqual(rm.richtung_text(-1.0, 0.1, 0.0), 'hinten')
        self.assertEqual(rm.richtung_text(1.0, 1.0, 0.0), 'vorn links')
        self.assertEqual(rm.richtung_text(0.0, 1.0, math.pi / 2), 'vorn')


class UrsacheTest(unittest.TestCase):
    def setUp(self):
        self.karte = gitter()
        self.karte.feld[150, :] = 100          # Wand bei y = 4,515
        self.ka = rm.KartenAbstand(self.karte)
        self.weg = np.stack([np.linspace(1.0, 5.0, 81), np.full(81, 3.0)], 1)
        self.lage = np.array([1.0, 3.0, 0.0])

    def kosten(self, quellen):
        k = gitter()
        k.feld[150, :] = 100
        polstern(k, quellen)
        return k

    def test_im_bild_frei(self):
        self.assertEqual(rm.ursache_ordnen(self.kosten([]), self.ka, self.weg, self.lage)['klasse'],
                         'im Bild frei')

    def test_neu_fern_dauerhaft_und_fluechtig(self):
        k = self.kosten([(2.5, 3.0)])
        voll = [np.array([[2.5, 3.0]])] * 10
        b = rm.ursache_ordnen(k, self.ka, self.weg, self.lage, voll)
        self.assertEqual(b['klasse'], 'neu, fern, dauerhaft')
        self.assertAlmostEqual(b['abstand_amadeus_m'], 1.5, delta=0.03)
        self.assertEqual(b['richtung'], 'vorn')
        selten = [np.array([[2.5, 3.0]])] + [np.array([[0.2, 0.2]])] * 9
        self.assertEqual(rm.ursache_ordnen(k, self.ka, self.weg, self.lage, selten)['klasse'],
                         'neu, fern, flüchtig')
        self.assertEqual(rm.ursache_ordnen(k, self.ka, self.weg, self.lage)['klasse'], 'neu, fern')

    def test_neu_nah(self):
        k = self.kosten([(1.8, 3.1)])
        self.assertTrue(rm.ursache_ordnen(k, self.ka, self.weg, self.lage)['klasse']
                        .startswith('neu, nah'))

    def test_am_roboter(self):
        k = self.kosten([(1.4, 2.95)])
        self.assertEqual(rm.ursache_ordnen(k, self.ka, self.weg, self.lage)['klasse'],
                         'neu, am Roboter')

    def test_polsterung_unter_amadeus(self):
        k = self.kosten([(1.0, 3.25)])
        b = rm.ursache_ordnen(k, self.ka, self.weg, self.lage)
        self.assertEqual(b['klasse'], 'Amadeus steht in der Polsterung')
        self.assertTrue(b['unter_amadeus'])

    def test_laser_an_bekannter_wand(self):
        k = self.kosten([(3.0, 4.485)])           # Marke eine Zelle vor der Wand (4,515)
        weg = np.stack([np.linspace(1.0, 5.0, 81), np.full(81, 4.22)], 1)
        b = rm.ursache_ordnen(k, self.ka, weg, self.lage)
        self.assertEqual(b['klasse'], 'Laser an bekannter Wand')
        self.assertLessEqual(b['abstand_karte_m'], rm.WAND_NAH_M)

    def test_wand_der_karte(self):
        k = gitter()
        polstern(k, [(3.0, 3.2)])
        karte = gitter()
        setzen(karte, 3.0, 3.2, 100)
        b = rm.ursache_ordnen(k, rm.KartenAbstand(karte), self.weg, self.lage)
        self.assertEqual(b['klasse'], 'Wand der gespeicherten Karte')


class BewegungTest(unittest.TestCase):
    def test_drehen_rechts(self):
        t = np.arange(0, 10.01, 0.05)
        b = rm.bewegung(t, np.zeros_like(t), np.full_like(t, -0.2))
        self.assertAlmostEqual(b['drehung_grad'], math.degrees(2.0), delta=1.0)
        self.assertAlmostEqual(b['drehen_s'], 10.0, delta=0.1)
        self.assertAlmostEqual(b['rechts_grad'], b['drehung_grad'], places=6)
        self.assertEqual(b['links_grad'], 0.0)

    def test_fenster_und_fahren(self):
        t = np.arange(0, 20.01, 0.1)
        v = np.where(t < 10, 0.1, 0.0)
        b = rm.bewegung(t, v, np.zeros_like(t), 5.0, 15.0)
        self.assertAlmostEqual(b['weg_m'], 0.5, delta=0.02)
        self.assertAlmostEqual(b['fahren_s'], 5.0, delta=0.15)
        self.assertAlmostEqual(b['stehen_s'], 5.0, delta=0.15)
        self.assertIsNone(rm.bewegung(t, v, v, 30, 40))

    def test_zustand(self):
        self.assertEqual(rm.zustand_zu([0, 1, 2], [0, 0, .1], [0, .2, 0], [0.0, 1.0, 2.0]),
                         ['stehen', 'drehen', 'fahren'])

    def test_lokalisierung_zaehlt_nur_aenderungen(self):
        t = np.arange(10.0)
        x = np.array([0, 0, 0, .001, .001, .04, .04, .04, .04, .04])
        L = rm.lok_spruenge(t, x, np.zeros(10), np.zeros(10))
        self.assertEqual((L['korrekturen'], L['spruenge']), (2, 1))
        self.assertAlmostEqual(L['max_m'], 0.039, places=6)
        self.assertEqual(L['zeiten'], [5.0])


class BahnTest(unittest.TestCase):
    """bahn_diagnose: Kreisen nahe am Ziel, Drehrichtung, Odometrie verkehrt."""

    def kreisen(self, w_odom_faktor=1.0, zum_ziel=True):
        tf = rm.TfBaum()
        t = np.arange(0.0, 31.4, 0.05)
        gier = 0.2 * t                                # 360° links auf der Stelle
        for ti, g in zip(t, gier):
            tf.dynamisch_dazu('map', 'base_link', ti, 0.0, 0.0, g)
        tf.fertig()
        weg = np.stack([np.linspace(-1.0, 0.3, 60), np.zeros(60)], 1)   # Ziel 0,3 m vor dem Start
        voraus = []
        for ti, g in zip(t, gier):
            # Zielpunkt = Ziel (0,3; 0) im Rahmen von Amadeus
            c, s_ = math.cos(-g), math.sin(-g)
            x, y = c * 0.3, s_ * 0.3
            voraus.append((ti, x, y if zum_ziel else -y))
        return rm.bahn_diagnose(tf, [(-1.0, weg, 0.0)], t, np.full(len(t), 0.2 * w_odom_faktor),
                                voraus, 0.0, 31.0)

    def test_kreisen_nahe_am_ziel(self):
        b = self.kreisen()
        nah = [x for x in b['bereiche'] if x['name'] == 'unter 0,4 m'][0]
        self.assertAlmostEqual(nah['drehen_grad'], 355, delta=8)
        self.assertAlmostEqual(nah['hinten_anteil'], 0.5, delta=0.05)
        self.assertAlmostEqual(sum(x['drehen_grad'] for x in b['bereiche']), nah['drehen_grad'])
        self.assertAlmostEqual(b['ende_ziel_cm'], 30, delta=1)
        self.assertLess(b['weg_median_cm'], 1)
        self.assertEqual(b['ziel_tol_eintritte'], 0)
        self.assertEqual(b['ziel_04_eintritte'], 1)
        o = b['odometrie']
        self.assertAlmostEqual(o['vorzeichen_gleich'], 1.0)
        self.assertAlmostEqual(o['verhaeltnis'], 1.0, delta=0.02)
        # Zielpunkt links (bis 180°): hin; rechts (über 180°): weg -> etwa die Hälfte
        self.assertAlmostEqual(b['zum_zielpunkt_hin'], 0.5, delta=0.1)
        self.assertEqual(b['phasen'], 1)
        self.assertAlmostEqual(b['phase_max_grad'], 355, delta=8)
        self.assertAlmostEqual(b['phase_anfang_peil_median_grad'], 0, delta=3)
        text = '\n'.join(rm.bahn_zeilen(b))
        self.assertIn('unter 0,4 m: 35', text)
        self.assertNotRegex(text, r'\d+[.,]\d+ ?, ?\d+[.,]\d+')   # keine Koordinatenpaare

    def test_odometrie_verkehrt(self):
        o = self.kreisen(w_odom_faktor=-1.0)['odometrie']
        self.assertAlmostEqual(o['vorzeichen_gleich'], 0.0)

    def test_weg_form(self):
        gerade = np.stack([np.linspace(1.0, 3.0, 67), np.full(67, 3.0)], 1)
        w = rm.weg_form(gerade)
        self.assertAlmostEqual(w['laenge_m'], 2.0, places=3)
        self.assertLess(w['knick_max_grad'], 1)
        self.assertEqual((w['knicke_45'], w['umkehren']), (0, 0))
        ecke = np.concatenate([gerade[:34], np.stack([np.full(30, 2.0), np.linspace(3.03, 3.9, 30)], 1)])
        w = rm.weg_form(ecke)
        self.assertGreater(w['knick_max_grad'], 60)
        self.assertEqual(w['knicke_45'], 1)
        hin_zurueck = np.concatenate([gerade, gerade[::-1][1:] + [0.0, 0.03]])
        self.assertEqual(rm.weg_form(hin_zurueck)['umkehren'], 1)
        k = gitter()
        setzen(k, 2.0, 3.3, 100)
        w = rm.weg_form(gerade, k)
        self.assertAlmostEqual(w['hindernis_min_m'], 0.3, delta=0.035)
        self.assertIn('kleinster 0,3', rm.weg_zeile(w))
        self.assertIsNone(rm.weg_form(gerade[:2]))

    def test_phasen_einzeln(self):
        b = self.kreisen()
        p = b['phasen_einzeln'][0]
        self.assertAlmostEqual(p['drehung_grad'], 355, delta=8)
        self.assertAlmostEqual(p['ziel_m'], 0.3, delta=0.01)
        self.assertIn('    Phase 1:', '\n'.join(rm.bahn_zeilen(b)))

    def test_ohne_daten(self):
        self.assertIsNone(rm.bahn_diagnose(rm.TfBaum().fertig(), [], [], [], [], 0.0, 1.0))
        self.assertEqual(rm.bahn_zeilen(None), ['  Bahn: zu wenig Daten'])


class TextTest(unittest.TestCase):
    def test_ohne_zahlen(self):
        t = rm.ohne_zahlen('Planner loop missed its desired rate of 5.0000 Hz. '
                           'Current loop rate is 3.1 Hz at (1.25, -3.5)')
        self.assertNotRegex(t, r'\d')
        self.assertIn('#', t)
        self.assertEqual(rm.ohne_zahlen(os.path.expanduser('~') + '/x 1e-05'), '~/x #')

    def test_komma(self):
        self.assertEqual(rm.komma(1.234), '1,23')
        self.assertEqual(rm.komma(None), '–')
        self.assertEqual(rm.komma(float('nan')), '–')


class WartenTest(unittest.TestCase):
    """Wann der Aufzeichner endet (ohne ROS)."""

    def test_hoechstdauer(self):
        stopp = {'grund': None}
        t0 = time.monotonic()
        g = rm.warten_bis_stopp(stopp, 0.3, drehen=lambda: time.sleep(0.01))
        self.assertEqual(g, 'Höchstdauer erreicht')
        self.assertLess(time.monotonic() - t0, 2)

    def test_endet_mit_dem_start_auch_als_zombie(self):
        schlaeft = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
        try:
            import threading
            threading.Timer(0.3, schlaeft.terminate).start()   # bleibt Zombie (kein wait)
            stopp = {'grund': None}
            t0 = time.monotonic()
            g = rm.warten_bis_stopp(stopp, 30, schlaeft.pid, drehen=lambda: time.sleep(0.01),
                                    pid_pruefen_s=0.05)
            self.assertLess(time.monotonic() - t0, 5)
            self.assertIn('beendet', g)
        finally:
            schlaeft.wait()
        self.assertFalse(rm._lebt(schlaeft.pid))
        self.assertTrue(rm._lebt(os.getpid()))
        self.assertFalse(rm._ist_aufzeichner(os.getpid()))   # lebt, ist aber kein Aufzeichner

    def test_signal_setzt_grund(self):
        stopp = {'grund': None}
        zaehler = {'n': 0}

        def drehen():
            zaehler['n'] += 1
            if zaehler['n'] == 3:
                stopp['grund'] = 'Signal 2 an die Aufzeichnung'
        self.assertEqual(rm.warten_bis_stopp(stopp, 30, drehen=drehen),
                         'Signal 2 an die Aufzeichnung')
        self.assertEqual(zaehler['n'], 3)

    def test_zwischenstand(self):
        stopp = {'grund': None}
        gesehen = []
        rm.warten_bis_stopp(stopp, 0.2, drehen=lambda: time.sleep(0.02),
                            zwischenstand=gesehen.append)
        self.assertTrue(gesehen and gesehen[-1] >= 0.19)

    def test_ueberschreibt_nichts_und_braucht_laufenden_start(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / 'c').mkdir()
        with self.assertRaises(SystemExit):
            rm.aufzeichnen(tmp / 'c', 1)
        tot = subprocess.Popen([sys.executable, '-c', 'pass'])
        tot.wait()
        with self.assertRaises(SystemExit):
            rm.aufzeichnen(tmp / 'd', 1, solange_pid=tot.pid)
        self.assertFalse((tmp / 'd').exists())

    def test_themen_ohne_aktionen_fahrbefehle_nur_mitlesend(self):
        """raumfahrt_pruefen.py/raumauftrag.py: Kunden einer Aktion sind fremd;
        Empfänger von /cmd_vel* nur als mitlesender Knoten (seit K-6i)."""
        for t in rm.THEMEN:
            self.assertNotIn('/_action/', t)
            if t.startswith('/cmd_vel'):
                self.assertIn(t, rm.KETTE)
        self.assertEqual(set(rm.THEMEN), set(rm.QOS))
        # die neuen Abos nie „verlässlich“: Sie dürfen keinen Sender bremsen
        for t in rm.KETTE + (rm.BASIS_ZUSTAND, rm.RAD_ODOM, rm.KREISEL_ROH):
            self.assertFalse(rm.QOS[t][0], t)
            self.assertFalse(rm.QOS[t][1], t)
        self.assertEqual(rm.KETTE, ('/cmd_vel_nav_raw', '/cmd_vel_nav', '/cmd_vel_smoothed',
                                    '/cmd_vel'))
        import raumfahrt_pruefen as rp
        import raumauftrag as ra
        self.assertTrue(rp.ist_beobachter(rm.KNOTEN_NAME))
        self.assertTrue(ra.ist_beobachter(rm.KNOTEN_NAME))


# --- Befehlskette (Auswertung 3, K-6i) ---------------------------------------

class _LageAusGier:
    """Ersatz für TfBaum: Amadeus steht, dreht nur mit gier(t)."""

    def __init__(self, gier):
        self.gier = gier

    def lage(self, eltern, kind, zeiten):
        return np.array([[0.0, 0.0, self.gier(t)] for t in zeiten])


def _kette_bauen(dauer=10.0, takt=0.05, regler=None, ab_glaetter=None, monitor=None,
                 ist_rad=None, peil=None, odom_w=None):
    """Bausteine für befehlskette(): Funktionen der Zeit für den Drehbefehl des
    Reglers, ein Glätter als 0,1 s Verzug, der Kollisionsmonitor (Faktor),
    die wirkliche Drehrate aus dem Ist der Räder und der Zielpunkt (rad)."""
    zeiten = np.arange(0.0, dauer, takt)
    regler = regler or (lambda t: 0.2)
    ab_glaetter = ab_glaetter or (lambda t: regler(max(0.0, t - 0.1)))
    monitor = monitor or (lambda t: 1.0)
    ist_rad = ist_rad or ab_glaetter
    kette = {}
    for thema, f in (('/cmd_vel_nav_raw', regler), ('/cmd_vel_nav', regler),
                     ('/cmd_vel_smoothed', ab_glaetter),
                     ('/cmd_vel', lambda t: ab_glaetter(t) * monitor(t))):
        kette[thema] = (list(zeiten), [0.0] * len(zeiten), [f(t) for t in zeiten])
    umfang, b = 2 * math.pi * 0.0624, 0.3845
    basis = {k: [] for k in ('t', 'cmd_w', 'soll_l', 'soll_r', 'enc_l', 'enc_r', 'aus', 'ok')}
    basis['je_umdrehung'] = 1000.0
    zaehl = [0.0, 0.0]
    tb = np.arange(0.0, dauer, 0.02)
    for t in tb:
        w_cmd = ab_glaetter(t) * monitor(t)
        w_ist = ist_rad(t)
        soll = (-w_cmd * b / 2 / umfang * 600, -(w_cmd * b / 2) / umfang * 600)
        ist = (-w_ist * b / 2 / umfang * 600, -(w_ist * b / 2) / umfang * 600)
        zaehl[0] += ist[0] * 0.02 / 60 * 1000
        zaehl[1] += ist[1] * 0.02 / 60 * 1000
        for k, wert in (('t', t), ('cmd_w', w_cmd), ('soll_l', soll[0]), ('soll_r', soll[1]),
                        ('enc_l', int(round(zaehl[0])) & 0xFFFFFFFF),
                        ('enc_r', int(round(zaehl[1])) & 0xFFFFFFFF), ('aus', False), ('ok', True)):
            basis[k].append(wert)
    # Lage aus dem Ist der Räder integrieren
    feine = np.arange(0.0, dauer + 0.01, 0.01)
    gier_reihe = np.cumsum([ist_rad(t) * 0.01 for t in feine])

    def gier(t):
        return float(np.interp(t, feine, gier_reihe))
    odom_w = odom_w or ist_rad
    odom_t = list(np.arange(0.0, dauer, 0.02))
    peil = peil or (lambda t: 1.0)
    voraus = [(t, math.cos(peil(t)), math.sin(peil(t))) for t in zeiten]
    return dict(kette=kette, basis=basis, odom_t=np.array(odom_t),
                odom_w=np.array([odom_w(t) for t in odom_t]), tf=_LageAusGier(gier),
                voraus=voraus, start=0.5, ende=dauer - 0.1)


class BefehlsketteTest(unittest.TestCase):
    def test_alles_folgt(self):
        k = rm.befehlskette(**_kette_bauen())
        self.assertEqual(k['regler']['hin'], 1.0)
        self.assertEqual(k['falsch_s'], 0.0)
        glieder = {(g['von'], g['nach']): g for g in k['glieder']}
        self.assertEqual(glieder[('Regler', 'Fahrtor')]['gleich'], 1.0)
        self.assertEqual(glieder[('Sollwert der Räder', 'Ist der Räder (Encoder)')]['gleich'], 1.0)
        self.assertAlmostEqual(glieder[('Fahrtor', 'Glätter')]['verzug_s'] or 0.0, 0.0, delta=0.15)
        for rad in ('links', 'rechts'):
            self.assertGreater(k['raeder'][rad]['gleich'], 0.95)
        text = '\n'.join(rm.kette_zeilen(k))
        self.assertIn('Befehlskette (Auswertung 3', text)
        # die Zeile zum ersten falschen Glied steht immer da
        self.assertIn('erstes Glied, das dabei nicht zum Zielpunkt dreht: keines (0,0 s)', text)

    def test_ohne_drehen_alle_zeilen(self):
        k = rm.befehlskette(**_kette_bauen(regler=lambda t: 0.0, ist_rad=lambda t: 0.0))
        text = '\n'.join(rm.kette_zeilen(k))
        self.assertIn('erstes Glied, das dabei nicht zum Zielpunkt dreht: keines (0,0 s)', text)
        self.assertIn('Drehphasen auf der Stelle ab 0,5 s: keine', text)
        self.assertIn('Wechsel der Drehrichtung im Regler (auf der Stelle): keiner', text)

    def test_raeder_laufen_in_alter_richtung(self):
        """Regler und Kette wollen ab 3 s rechts, die Räder drehen weiter links."""
        k = rm.befehlskette(**_kette_bauen(
            regler=lambda t: 0.2 if t < 3 else -0.2, peil=lambda t: 1.0 if t < 3 else -1.0,
            ist_rad=lambda t: 0.2))
        self.assertGreater(k['falsch_s'], 5.0)
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Ist der Räder')
        self.assertGreater(k['raeder']['links']['gegen'], 0.5)
        self.assertEqual(k['wechsel']['anzahl'], 1)
        self.assertEqual(k['wechsel']['ist']['nie'], 1)
        self.assertLess(k['wechsel']['cmd_vel']['median_s'], 0.3)

    def test_regler_durch_die_beschleunigungsgrenze_gebremst(self):
        """Zielpunkt rechts, Amadeus dreht links (0,2); RPP darf nur 0,1 unter /odom."""
        k = rm.befehlskette(**_kette_bauen(
            regler=lambda t: 0.1, peil=lambda t: -1.0, ist_rad=lambda t: 0.2,
            odom_w=lambda t: 0.2))
        self.assertEqual(k['regler']['weg'], 1.0)
        self.assertEqual(k['regler']['geklemmt'], 1.0)
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Regler, durch die Beschleunigungsgrenze gegen /odom')

    def test_kollisionsmonitor_haelt(self):
        """Zielpunkt rechts, alles bis zum Glätter rechts, der Monitor gibt 0 aus;
        Amadeus dreht noch links (Nachlauf)."""
        k = rm.befehlskette(**_kette_bauen(
            regler=lambda t: -0.2, peil=lambda t: -1.0, monitor=lambda t: 0.0,
            ist_rad=lambda t: 0.15))
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Kollisionsmonitor')
        glieder = {(g['von'], g['nach']): g for g in k['glieder']}
        self.assertEqual(glieder[('Glätter', 'Kollisionsmonitor')]['null'], 1.0)

    def test_wechsel_mit_verzug_am_rad(self):
        """Wie K-6h R: Das Rad braucht 2 s, bis es wechselt."""
        def ist(t):
            return 0.2 if t < 5 else max(-0.2, 0.2 - 0.2 * (t - 5))
        k = rm.befehlskette(**_kette_bauen(
            regler=lambda t: 0.2 if t < 3 else -0.2, peil=lambda t: 1.0 if t < 3 else -1.0,
            ist_rad=ist))
        w = k['wechsel']
        self.assertEqual(w['anzahl'], 1)
        # Rad erreicht −0,05 rad/s bei 6,25 s, der Regler wechselte bei 3,0 s
        # (Encoder-Drehzahl mittig über 0,2 s: ohne Nachlauf)
        self.assertAlmostEqual(w['ist']['median_s'], 3.25, delta=0.1)
        self.assertLess(w['soll']['median_s'], 0.3)
        # je Rad: Sollwert wechselt bei 3,1 s (Glätter 0,1 s), das Ist erreicht
        # den halben Sollwert (−0,1 rad/s) bei 6,5 s
        for rad in ('links', 'rechts'):
            rw = k['raeder'][rad]['wechsel']
            self.assertEqual((rw['anzahl'], rw['nie'], rw['kurz'], rw['schon']), (1, 0, 0, 0))
            self.assertAlmostEqual(rw['median_s'], 3.4, delta=0.1)
        text = '\n'.join(rm.kette_zeilen(k))
        self.assertIn('Rad links, Richtungswechsel des Sollwerts: 1; bis das Ist', text)

    def test_rad_wechsel_zurueck_und_nie(self):
        """Sollwert links → rechts → links, das Rad läuft immer links: der erste
        Wechsel erreicht nie, der zweite musste nicht umkehren."""
        z = np.arange(0.0, 20.0, 0.05)
        soll = np.where(z < 5, 50.0, np.where(z < 12, -50.0, 50.0))
        ist = np.full(len(z), 50.0)
        rw = rm.rad_wechsel(z, soll, ist)
        self.assertEqual((rw['anzahl'], rw['nie'], rw['schon'], rw['kurz']), (2, 1, 1, 0))
        self.assertIsNone(rw['median_s'])

    def test_verzug_ueber_1_5_s_und_am_rand(self):
        """Verzug wird bis 4 s gesucht; am Rand steht „Suchgrenze“, ohne
        Zusammenhang „unklar“."""
        t = np.arange(0.0, 40.0, 0.05)
        a = np.where((t // 4) % 2 == 0, 0.2, -0.2)
        for wahr in (1.0, 2.5):
            b = np.interp(t - wahr, t, a, left=0.2)
            v = rm.verzug(a, b)
            self.assertFalse(v['am_rand'])
            self.assertAlmostEqual(v['s'], wahr, delta=0.06)
        rand = rm.verzug(a, np.interp(t - 3.0, t, a, left=0.2), bis_s=2.0)
        # 3 s Verzug, gesucht nur bis 2 s: die Korrelation ist am Rand am größten
        self.assertTrue(rand['am_rand'])
        self.assertIn('Suchgrenze', rm.verzug_text(rand))
        rauschen = np.random.default_rng(1).normal(0, 0.1, len(t))
        unklar = rm.verzug(a, rauschen)
        self.assertIsNone(unklar['s'])
        self.assertIn('unklar', rm.verzug_text(unklar))

    def test_verzug_kurzer_abschnitt(self):
        """K-6v, Lauf 3: Ein Abschnitt kürzer als die Suchgrenze (4 s) brach die
        ganze Auswertung ab. Gesucht wird, so weit die Proben reichen."""
        t = np.arange(0.0, 3.0, 0.05)
        a = 0.3 + 0.1 * np.sin(2.0 * np.pi * t / 1.5)
        for n in (60, 50, 21, 20, 1, 0):
            v = rm.verzug(a[:n], a[:n])
            self.assertEqual(None if v is None else v['s'], 0.0 if n >= 20 else None, n)
        b = np.interp(t - 0.3, t, a, left=0.3)
        self.assertAlmostEqual(rm.verzug(a, b)['s'], 0.3, delta=0.06)
        # reicht es bis ans Ende der prüfbaren Verschiebungen: am Rand
        rampe = np.linspace(0.1, 0.4, 40)
        self.assertTrue(rm.verzug(rampe, rampe)['am_rand'])

    def test_stockungen_aufzeichnung_oder_sender(self):
        """Kam /odom in der Lücke verspätet an, hing die Aufzeichnung."""
        t = np.arange(0.0, 10.0, 0.05)
        empfang = t.copy()
        haengt = (t > 2.0) & (t < 2.5)               # Empfang erst bei 2,5 s
        empfang[haengt] = 2.5
        regler = [x for x in t if not haengt[int(round(x / 0.05))]
                  and not 6.0 < x < 6.4]             # Sender schweigt 0,4 s
        kette = {'/cmd_vel_nav_raw': (regler, None, None),
                 '/cmd_vel_nav': (list(t[t < 3.0]) + [9.5], None, None),   # Pause
                 '/cmd_vel': ([], None, None)}
        s = rm.stockungen(t, empfang, kette)
        glied, = s['glieder']
        self.assertEqual((glied['thema'], glied['luecken'], glied['aufzeichnung'],
                          glied['sender'], glied['unklar']), ('/cmd_vel_nav_raw', 2, 1, 1, 0))
        self.assertAlmostEqual(glied['groesste_s'], 0.5, delta=0.051)
        self.assertAlmostEqual(s['odom_spaet_max_s'], 0.45, delta=0.01)
        text = rm.stockungen_text(s)
        self.assertIn('Regler 2 (größte 0,50 s; Aufzeichnung hing 1, Sender stockte 1', text)
        # ohne /odom in der Lücke: unklar; ohne /odom: keine Aussage
        ohne = t[(t < 5.9) | (t > 6.5)]
        glied, = rm.stockungen(ohne, ohne, {'/cmd_vel_nav_raw': kette['/cmd_vel_nav_raw']})[
            'glieder']
        self.assertEqual((glied['sender'], glied['unklar']), (1, 1))
        self.assertIsNone(rm.stockungen([], [], kette))
        self.assertIn('keine', rm.stockungen_text(rm.stockungen(t, t, {})))

    def test_nachlauf_nach_einem_halt_des_fahrtors(self):
        """Zeit vom Nullbefehl des Fahrtors, bis /cmd_vel null ist (Glätter dahinter)."""
        def kette(null_ab_tor, null_ab_cmd, bis=12.0):
            t = np.arange(0.0, bis, 0.05)
            tor = np.where([any(a <= x < b for a, b in null_ab_tor) for x in t], 0.0, 0.1)
            cmd = np.where([any(a <= x < b for a, b in null_ab_cmd) for x in t], 0.0, 0.1)
            leer = np.zeros(len(t))
            return {'/cmd_vel_nav': (t, tor, leer), '/cmd_vel': (t + 0.01, leer, cmd)}
        s = rm.tor_nachlauf(kette([(2.0, 4.0), (6.0, 8.0)], [(2.3, 4.2), (7.1, 8.2)]))
        self.assertEqual((s['halte'], s['offen'], s['lang']), (2, 0, 1))
        self.assertAlmostEqual(s['median_s'], 0.71, delta=0.03)
        self.assertAlmostEqual(s['max_s'], 1.11, delta=0.03)
        text = rm.tor_nachlauf_text(s)
        self.assertIn('2 Halt(e) aus der Fahrt', text)
        self.assertIn('höchstens 1,11 s; über 0,6 s: 1', text)
        # kurze Null (0,5 s) ist kein Halt; stand /cmd_vel schon, zählt es nicht
        s = rm.tor_nachlauf(kette([(2.0, 2.5), (6.0, 8.0)], [(5.5, 8.2)]))
        self.assertEqual((s['halte'], s['median_s']), (0, None))
        self.assertIn('kein Halt', rm.tor_nachlauf_text(s))
        # /cmd_vel wird gar nicht null
        s = rm.tor_nachlauf(kette([(2.0, 8.0)], []))
        self.assertEqual((s['halte'], s['offen'], s['max_s']), (1, 1, None))
        self.assertIn('ohne Null binnen 3 s: 1', rm.tor_nachlauf_text(s))
        self.assertIsNone(rm.tor_nachlauf({'/cmd_vel_nav': ((), (), ())}))

    def test_selbst_behoben_aus_den_logzeilen(self):
        """Die Zeilen kommen wörtlich aus Fahrtor und Missionsdienst."""
        quellen = ''.join(
            (Path(rm.__file__).resolve().parents[2] / 'src' / pfad).read_text(encoding='utf-8')
            for pfad in ('robot_navigation/robot_navigation/cmd_vel_mission_gate.py',
                         'mission_manager/mission_manager/mission_manager_node.py'))
        for muster in ('Sensorpruefung haelt an: {', 'Sensoren wieder gesund: Die laufende',
                       'HWT-Sperre ohne Erkunder geloest', "f'(Fenster {",
                       "f'gerade vorwaerts (Schritt '", "beginnt '",
                       "WEITERFAHREN_WARTET_LOG = 'Raumfahrt wartet im Stand'",
                       "{WEITERFAHREN_WARTET_LOG} (Grund {grund}, Versuch '",
                       "WEITERFAHREN_SENDET_LOG = 'Raumfahrt geht von selbst weiter'",
                       "{WEITERFAHREN_SENDET_LOG} (Versuch {fahrt.versuche})."):
            self.assertIn(muster, quellen)
        zeilen = [
            (1.0, 'Sensorpruefung haelt an: wheel_stale'),
            (2.4, 'Sensoren wieder gesund: Die laufende Raumfahrt geht weiter (Halt 1.1 s, …)'),
            (3.0, 'Raumfahrt wartet im Stand (Grund weg, Versuch 1, seit 4 s ohne Fortschritt).'),
            (3.5, 'Raumfahrt wartet im Stand: Der Weg ist frei.'),
            (5.0, 'Raumfahrt geht von selbst weiter (Versuch 2).'),
            (6.0, 'Raumfahrt wartet im Stand (Grund standort, Versuch 2, seit 1 s ohne …).'),
            (6.5, 'HWT-Sperre ohne Erkunder geloest: Quellen gesund, die Raumfahrt wartet, …'),
            (7.0, 'Umsehen-Fenster 1 beginnt (Fenster 1 von 3 in diesem Verlust).'),
            (8.0, 'Umsehen-Fenster 2 beginnt gerade vorwaerts (Schritt 1 von 3 in …).'),
            (9.0, 'detected collision ahead')]
        s = rm.selbst_zaehlen(zeilen, 0.0, 9.0)
        self.assertEqual(s, {'sensorhalte': 1, 'sensor_weiter': 1, 'sperre_geloest': 1,
                             'weiter': 1, 'gedreht': 1, 'vorgefahren': 1,
                             'gewartet': {'weg': 1, 'standort': 1}})
        self.assertEqual(rm.selbst_zaehlen(zeilen, 5.0, 6.0)['weiter'], 1)
        text = rm.selbst_zeile(s)
        self.assertIn('gewartet 2 (standort 1, weg 1), wieder losgefahren 1', text)
        self.assertIn('gedreht 1, vorgefahren 1', text)
        self.assertIsNone(rm.selbst_zeile(rm.selbst_zaehlen(zeilen, 9.0, 10.0)))
        self.assertIsNone(rm.selbst_zeile(None))
        # INFO-Zeilen kommen nur mit, wenn der Leser sie auswählt
        for zeile in ('Raumfahrt geht von selbst weiter (Versuch 2).',
                      'HWT-Sperre ohne Erkunder geloest: Quellen gesund'):
            self.assertTrue(any(m in zeile for m in rm.LOG_INFO))

    def test_regler_ueber_0_2_begrenzt(self):
        """Amadeus dreht mit 0,42 rad/s links, der Zielpunkt liegt rechts: RPP will
        −0,2, darf aber nur 0,1 unter /odom – der Befehl ist +0,32 (über 0,2)."""
        k = rm.befehlskette(**_kette_bauen(
            regler=lambda t: 0.32, peil=lambda t: -1.0, ist_rad=lambda t: 0.42,
            odom_w=lambda t: 0.42))
        self.assertEqual(k['regler']['weg'], 1.0)
        self.assertEqual(k['regler']['geklemmt'], 1.0)
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Regler, durch die Beschleunigungsgrenze gegen /odom')

    def test_klemme_folgt_der_drehgrenze(self):
        """K-6j: Mit 20,0 (±1,0 rad/s je Takt) kann die Grenze nicht greifen; ein
        Befehl ohne Drehung (Halt bei „collision ahead“) zählt nie als begrenzt."""
        f = rm.geklemmt_je_befehl
        self.assertTrue(f([1.0], [0.0], [0.32], [0.97], [0.42], [1.0], [-1.0], klemme=0.1)[0])
        self.assertFalse(f([1.0], [0.0], [0.32], [0.97], [0.42], [1.0], [-1.0], klemme=1.0)[0])
        # Halt des controller_server (genau null), /odom zufällig 0,1 neben null
        self.assertFalse(f([1.0], [0.0], [0.0], [0.97], [0.1], [1.0], [-1.0])[0])
        # begrenzt auf fast null (/odom 0,103): zählt
        self.assertTrue(f([1.0], [0.0], [0.003], [0.97], [0.103], [1.0], [-1.0])[0])
        self.assertAlmostEqual(rm.drehgrenze_aus_profil(), 20.0)
        k = rm.befehlskette(**_kette_bauen(
            regler=lambda t: 0.1, peil=lambda t: -1.0, ist_rad=lambda t: 0.2,
            odom_w=lambda t: 0.2), klemme=1.0)
        self.assertEqual(k['regler']['geklemmt'], 0.0)
        text = '\n'.join(rm.kette_zeilen(k))
        self.assertIn('Beschleunigungsgrenze ±1,00 rad/s je Takt (kann nicht greifen)', text)
        self.assertNotIn('gegen /odom begrenzt', text)
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Regler')

    def test_klemme_nach_empfangszeit(self):
        """Verglichen wird mit /odom, wie es bis zum Befehl ankam."""
        f = rm.geklemmt_je_befehl
        self.assertTrue(f([1.0], [0.0], [0.32], [0.97], [0.42], [1.0], [-1.0])[0])
        # /odom kam erst nach dem Befehl an: nicht vergleichbar
        self.assertFalse(f([1.0], [0.0], [0.32], [1.02], [0.42], [1.0], [-1.0])[0])
        # ungebremst (gewollte −0,2) und mit Vorwärtsanteil (kein Drehen auf der Stelle)
        self.assertFalse(f([1.0], [0.0], [-0.2], [0.97], [-0.1], [1.0], [-1.0])[0])
        self.assertFalse(f([1.0], [0.05], [0.32], [0.97], [0.42], [1.0], [-1.0])[0])
        # RPP will −0,2, /odom 0,3: begrenzt auf +0,2 – Betrag 0,2, aber falsches Vorzeichen
        self.assertTrue(f([1.0], [0.0], [0.2], [0.97], [0.3], [1.0], [-1.0])[0])
        # ohne Zielpunkt: Betrag 0,2 gilt als ungebremst
        self.assertFalse(f([1.0], [0.0], [0.2], [0.97], [0.3])[0])

    def test_watchdog_vor_den_raedern(self):
        """Kette dreht rechts zum Zielpunkt, Basis im Watchdog: Amadeus läuft
        links nach – zuerst falsch ist die Basis (Stopp), nicht das Rad."""
        bausteine = _kette_bauen(regler=lambda t: -0.2, peil=lambda t: -1.0,
                                 ist_rad=lambda t: 0.15)
        bausteine['basis']['aus'] = [True] * len(bausteine['basis']['aus'])
        k = rm.befehlskette(**bausteine)
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Basis: Watchdog (Stopp)')
        bausteine['basis']['aus'] = [False] * len(bausteine['basis']['aus'])
        bausteine['basis']['ok'] = [False] * len(bausteine['basis']['ok'])
        k = rm.befehlskette(**bausteine)
        haupt = max(k['falsch_klassen'], key=k['falsch_klassen'].get)
        self.assertEqual(haupt, 'Basis: Radsensoren/HOLD (Stopp gesendet)')

    def test_kurvenwechsel_ist_kein_richtungswechsel(self):
        """Kurve links, dann rechts mit 0,1 m/s vorwärts: kein Rad kehrt um, also
        kein Wechsel auf der Stelle."""
        bausteine = _kette_bauen(regler=lambda t: 0.06 if t < 5 else -0.06)
        for thema, (tt, vv, ww) in bausteine['kette'].items():
            bausteine['kette'][thema] = (tt, [0.1] * len(tt), ww)
        k = rm.befehlskette(**bausteine)
        self.assertEqual(k['wechsel']['anzahl'], 0)

    def test_am_ziel_dreht_rpp_auf_die_zielrichtung(self):
        """Zielpunkt näher als 0,25 m: RPP dreht auf die Zielrichtung, nicht zum
        Zielpunkt – das zählt weder als „weg“ noch als falsches Drehen."""
        bausteine = _kette_bauen(regler=lambda t: -0.2, peil=lambda t: 1.0,
                                 ist_rad=lambda t: -0.2)
        bausteine['voraus'] = [(t, 0.1 * math.cos(1.0), 0.1 * math.sin(1.0))
                               for t, _, _ in bausteine['voraus']]
        k = rm.befehlskette(**bausteine)
        self.assertEqual(k['regler']['proben'], 0)
        self.assertGreater(k['regler']['am_ziel_s'], 5.0)
        self.assertEqual(k['falsch_s'], 0.0)
        # 0,2 m liegt über goal_dist_tol (0,15 m, Goal-Checker): zählt als „weg“
        bausteine['voraus'] = [(t, 0.2 * math.cos(1.0), 0.2 * math.sin(1.0))
                               for t, _, _ in bausteine['voraus']]
        k = rm.befehlskette(**bausteine)
        self.assertGreater(k['regler']['proben'], 100)
        self.assertEqual(k['regler']['weg'], 1.0)
        self.assertGreater(k['falsch_s'], 5.0)

    def test_ohne_fahrbefehle_keine_kette(self):
        bausteine = _kette_bauen()
        bausteine['kette'] = {t: ([], [], []) for t in rm.KETTE}
        self.assertIsNone(rm.befehlskette(**bausteine))
        self.assertEqual(rm.kette_zeilen(None),
                         ['  Befehlskette: keine Fahrbefehle aufgezeichnet'])

    def test_halten_und_encoder(self):
        z = np.array([0.0, 0.2, 1.0, 2.0])
        h = rm.halten([0.0, 0.9], [1.0, 2.0], z, 0.3)
        self.assertEqual(list(h[:3]), [1.0, 1.0, 2.0])
        self.assertTrue(math.isnan(h[3]))
        # 1000 Zählwerte je Umdrehung, 600 Zählwerte je s -> 36 U/min, über den Überlauf hinweg
        t = [i * 0.02 for i in range(100)]
        zaehl = [(0xFFFFFF00 + int(600 * x)) & 0xFFFFFFFF for x in t]
        d = rm.encoder_drehzahl(t, zaehl, np.array([1.0, 1.5]), 1000.0)
        self.assertTrue(np.allclose(d, 36.0, atol=1.0))


# --- Durchlauf mit einer gebauten Aufzeichnung -------------------------------

try:
    import rosbag2_py
    from rclpy.serialization import serialize_message
    from builtin_interfaces.msg import Time as ZeitMsg
    from geometry_msgs.msg import PointStamped, PoseStamped, TransformStamped, Twist
    from nav2_msgs.msg import BehaviorTreeLog, BehaviorTreeStatusChange
    from nav_msgs.msg import OccupancyGrid, Odometry, Path as PfadMsg
    from rcl_interfaces.msg import Log
    from sensor_msgs.msg import LaserScan
    from tf2_msgs.msg import TFMessage
    from geometry_msgs.msg import PoseWithCovarianceStamped
    from std_msgs.msg import String
    import rosidl_runtime_py  # noqa: F401
    ROS = True
except ImportError:          # pragma: no cover - ohne ROS nur die Rechnung
    ROS = False


def zeit(t):
    z = ZeitMsg()
    z.sec = int(math.floor(t))
    z.nanosec = int(round((t - math.floor(t)) * 1e9))
    if z.nanosec >= 1_000_000_000:
        z.sec += 1
        z.nanosec -= 1_000_000_000
    return z


def quat(g):
    from geometry_msgs.msg import Quaternion
    q = Quaternion()
    q.z, q.w = math.sin(g / 2), math.cos(g / 2)
    return q


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class DurchlaufTest(unittest.TestCase):
    """Gebaute Aufzeichnung: Amadeus dreht 10 s rechts, Laser 0,1 s zu früh
    gestempelt, zwei Neuplanungen (neues Hindernis, Polsterung), ein Sprung
    der Lokalisierung, eine wiederholte Warnung."""

    T0 = 1000.0
    VERSATZ = 0.10
    AUFL = 0.03
    MIT_ENDE = True
    SKALA = 1.0                       # so viel Drehung meldet die Odometrie je wahrer Drehung
    VERSETZT = None                   # (ab s, dx, dy): wahre Lage ab dann versetzt, Odometrie nicht
    HAND = None                       # (von s, bis s, w): der Kreisel sieht Drehung ohne Befehl
    ZUSATZ_LOG = ()                   # (s, Stufe, Knoten, Text) zusätzlich in /rosout
    STRAHLEN = 360                    # je Scan (die Vollscan-Suche verlangt 400 gültige Punkte)
    # Auswertung 5 (Vorgaben lassen die Aufzeichnung wie bisher):
    AMCL_LAGEN = False                # /amcl_pose mit 10 Hz passend zu map->odom (Rahmen map)
    HAND_IN_ODOM = False              # die Drehung von Hand dreht Odometrie und wahre Lage mit
    LAGEPRUEFUNG_AUFGEZEICHNET = False  # Proben des Lokalisierers alle 0,5 s mitschreiben
    AMCL_ALT = None                   # s: eine AMCL-Pose, 30 s vor T0 gestempelt, dann empfangen
    EREIGNISSE = None                 # Baumlog (s, Knoten, vorher, nachher); None: eine Fahrt
    WEGE = None                       # (s, 'ost' | 'nord'); None: drei Wege der einen Fahrt
    REICHWEITE = 2.6                  # Laser bis hier (m); die Lageprüfung nutzt alle Reichweiten

    @classmethod
    def hand_gier(cls, s):
        """Gier, um die die Hand Amadeus bis s gedreht hat (nur mit HAND_IN_ODOM)."""
        if not (cls.HAND and cls.HAND_IN_ODOM) or s <= cls.HAND[0]:
            return 0.0
        return cls.HAND[2] * (min(s, cls.HAND[1]) - cls.HAND[0])

    @classmethod
    def aufgezeichnetes_urteil(cls, s):
        """Urteil der aufgezeichneten Lageprüfung bei s (nur mit LAGEPRUEFUNG_AUFGEZEICHNET)."""
        if s < 1.2:
            return 'skipped'
        return 'refuted' if cls.VERSETZT and s >= cls.VERSETZT[0] + 0.6 else 'confirmed'

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.pfad = cls.tmp / 'aufz'
        cls.bauen(cls.pfad)
        cls.e = rm.auswerten(cls.pfad)
        cls.text = rm.bericht_text(cls.e)

    @classmethod
    def welt(cls):
        n = 140                                  # Raum 4,2 m × 4,2 m, Wände 6 cm
        karte = np.zeros((n, n), dtype=np.int16)
        karte[:2, :] = karte[-2:, :] = karte[:, :2] = karte[:, -2:] = 100
        karte[20:40, 100:120] = 100              # Schrank in einer Ecke
        welt = karte.copy()
        welt[68:72, 100:104] = 100               # Kiste nur in der Welt, x 3,00..3,12, y≈2,1
        return karte, welt

    @staticmethod
    def lage_echt(t):
        """Wahre Lage: 0..10 s stehen, 10..20 s rechts drehen, dann fahren."""
        if t < 10:
            return 2.1, 2.1, 0.0
        if t < 20:
            return 2.1, 2.1, -0.2 * (t - 10)
        g = -2.0
        return 2.1 + 0.1 * (t - 20) * math.cos(g), 2.1 + 0.1 * (t - 20) * math.sin(g), g

    @staticmethod
    def geschw(t):
        if t < 10:
            return 0.0, 0.0
        if t < 20:
            return 0.0, -0.2
        return 0.1, 0.0

    @classmethod
    def strahlen(cls, welt, lage, n=None):
        n = n or cls.STRAHLEN
        a = np.linspace(-math.pi, math.pi, n, endpoint=False)
        r = np.full(n, np.inf)
        rr = np.arange(0.05, cls.REICHWEITE, 0.01)
        ga = lage[2] + a
        xs = lage[0] + np.outer(np.cos(ga), rr)
        ys = lage[1] + np.outer(np.sin(ga), rr)
        mx = np.clip((xs / cls.AUFL).astype(int), 0, welt.shape[1] - 1)
        my = np.clip((ys / cls.AUFL).astype(int), 0, welt.shape[0] - 1)
        treffer = welt[my, mx] >= 65
        erster = np.argmax(treffer, axis=1)
        hat = treffer.any(axis=1)
        r[hat] = rr[erster[hat]]
        return a, r

    @classmethod
    def bauen(cls, pfad):
        karte, welt = cls.welt()
        schreiber = rosbag2_py.SequentialWriter()
        schreiber.open(rosbag2_py.StorageOptions(uri=str(pfad), storage_id='sqlite3'),
                       rosbag2_py.ConverterOptions('cdr', 'cdr'))
        typen = {'/tf': 'tf2_msgs/msg/TFMessage', '/tf_static': 'tf2_msgs/msg/TFMessage',
                 '/map': 'nav_msgs/msg/OccupancyGrid',
                 '/global_costmap/costmap': 'nav_msgs/msg/OccupancyGrid',
                 '/plan': 'nav_msgs/msg/Path', '/behavior_tree_log': 'nav2_msgs/msg/BehaviorTreeLog',
                 '/scan_normiert': 'sensor_msgs/msg/LaserScan', '/odom': 'nav_msgs/msg/Odometry',
                 '/amcl_pose': 'geometry_msgs/msg/PoseWithCovarianceStamped',
                 '/cmd_vel_nav_raw': 'geometry_msgs/msg/Twist', '/cmd_vel': 'geometry_msgs/msg/Twist',
                 '/cmd_vel_nav': 'geometry_msgs/msg/Twist',
                 '/cmd_vel_smoothed': 'geometry_msgs/msg/Twist',
                 '/base_hardware/state_json': 'std_msgs/msg/String',
                 '/lookahead_point': 'geometry_msgs/msg/PointStamped',
                 '/rosout': 'rcl_interfaces/msg/Log'}
        if cls.LAGEPRUEFUNG_AUFGEZEICHNET:
            typen[rm.LAGEPRUEFUNG] = 'std_msgs/msg/String'

        for i, (name, typ) in enumerate(typen.items()):
            try:
                meta = rosbag2_py.TopicMetadata(id=i, name=name, type=typ, serialization_format='cdr')
            except TypeError:
                meta = rosbag2_py.TopicMetadata(name=name, type=typ, serialization_format='cdr')
            schreiber.create_topic(meta)
        nachrichten = []

        def dazu(thema, msg, t_empfang):
            nachrichten.append((t_empfang, thema, msg))

        def tr(eltern, kind, t, x, y, g):
            m = TransformStamped()
            m.header.frame_id, m.child_frame_id = eltern, kind
            m.header.stamp = zeit(t)
            m.transform.translation.x, m.transform.translation.y = x, y
            m.transform.rotation = quat(g)
            return m

        def gitter_msg(feld, t):
            m = OccupancyGrid()
            m.header.frame_id = 'map'
            m.header.stamp = zeit(t)
            m.info.resolution = cls.AUFL
            m.info.width, m.info.height = feld.shape[1], feld.shape[0]
            m.data = [int(v) for v in feld.astype(np.int8).ravel()]
            return m

        T0 = cls.T0
        st = TFMessage(transforms=[tr('base_link', 'laser_frame', T0, 0.245, 0.0, math.pi / 2)])
        dazu('/tf_static', st, T0)
        dazu('/map', gitter_msg(karte, T0), T0)
        # Odometrie und TF odom->base_link mit 50 Hz, map->odom mit 10 Hz (+1 s wie AMCL)
        zaehl = [0.0, 0.0]
        for k in range(0, 1500):
            t = T0 + k * 0.02
            x, y, g = cls.lage_echt(t - T0)
            g = g * cls.SKALA                    # Odometrie dreht anders als die Welt
            g += cls.hand_gier(t - T0)           # 0 ohne HAND_IN_ODOM
            v, w = cls.geschw(t - T0)
            o = Odometry()
            o.header.stamp = zeit(t)
            o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
            o.pose.pose.position.x, o.pose.pose.position.y = x, y    # wie TF odom->base_link
            o.pose.pose.orientation = quat(g)
            hand = cls.HAND[2] if cls.HAND and cls.HAND[0] <= t - T0 < cls.HAND[1] else 0.0
            o.twist.twist.linear.x, o.twist.twist.angular.z = v, w + hand
            dazu('/odom', o, t + 0.01)
            dazu('/tf', TFMessage(transforms=[tr('odom', 'base_link', t, x, y, g)]), t + 0.01)
            if k % 5 == 0:
                sprung = 0.03 if t - T0 >= 22.0 else 0.0
                dazu('/tf', TFMessage(transforms=[tr('map', 'odom', t + 1.0, sprung, 0.0, 0.0)]),
                     t + 0.01)
                if cls.AMCL_LAGEN:
                    # wie AMCL: Pose zum Scan (Stempel t) = map->odom ∘ odom->base_link
                    p = PoseWithCovarianceStamped()
                    p.header.frame_id = 'map'
                    p.header.stamp = zeit(t)
                    p.pose.pose.position.x, p.pose.pose.position.y = x + sprung, y
                    p.pose.pose.orientation = quat(g)
                    cov = [0.0] * 36
                    cov[0] = cov[7] = 0.0002
                    cov[35] = 0.0004
                    p.pose.covariance = cov
                    dazu('/amcl_pose', p, t + 0.011)
                tw = Twist()
                tw.angular.z = w
                tw.linear.x = v
                dazu('/cmd_vel_nav_raw', tw, t + 0.01)
                dazu('/cmd_vel_nav', tw, t + 0.011)
                dazu('/cmd_vel_smoothed', tw, t + 0.0115)
                dazu('/cmd_vel', tw, t + 0.012)
            # base_hardware: Sollwert im Bezug des Registers (rechts gespiegelt),
            # Encoder folgt (1000 Zählwerte je Motorumdrehung)
            je_u, umfang = 1000.0, 2 * math.pi * 0.0624
            links = (v - w * 0.3845 / 2) / umfang * 60 * 10
            rechts = -(v + w * 0.3845 / 2) / umfang * 60 * 10
            zaehl[0] += links * 0.02 / 60 * je_u
            zaehl[1] += rechts * 0.02 / 60 * je_u
            zustand = {'cmd_v_mps': v, 'cmd_w_radps': w, 'motor_rpm_left': links,
                       'motor_rpm_right': rechts, 'timed_out': False, 'encoder_feedback_ok': True,
                       'encoder_position_left_u32': int(round(zaehl[0])) & 0xFFFFFFFF,
                       'encoder_position_right_u32': int(round(zaehl[1])) & 0xFFFFFFFF,
                       'encoder_counts_per_motor_revolution': je_u}
            dazu('/base_hardware/state_json', String(data=json.dumps(zustand)), t + 0.013)
        # Scans: 10 Hz, um VERSATZ zu früh gestempelt (Lage der wahren Zeit)
        for k in range(0, 300):
            t_echt = T0 + k * 0.1 + 0.05
            x, y, g = cls.lage_echt(t_echt - T0)
            g += cls.hand_gier(t_echt - T0)
            if cls.VERSETZT and t_echt - T0 >= cls.VERSETZT[0]:
                x, y = x + cls.VERSETZT[1], y + cls.VERSETZT[2]
            lx, ly = x + 0.245 * math.cos(g), y + 0.245 * math.sin(g)
            a, r = cls.strahlen(welt, (lx, ly, g + math.pi / 2))
            s = LaserScan()
            s.header.frame_id = 'laser_frame'
            s.header.stamp = zeit(t_echt - cls.VERSATZ)
            s.angle_min, s.angle_increment = float(a[0]), float(a[1] - a[0])
            s.angle_max = float(a[-1])
            s.range_min, s.range_max = 0.05, 25.0
            s.scan_time, s.time_increment = 0.1, 0.1 / cls.STRAHLEN
            s.ranges = [float(v) for v in r]
            dazu('/scan_normiert', s, t_echt + 0.02)
        # Baum: Fahrt 10,0 .. 29,0; Neuplanungen bei 12,0 und 16,0
        ereignisse = [(10.0, 'Raumfahrt', 'IDLE', 'RUNNING'),
                      (10.0, 'GlobaleLaserebeneLeeren', 'IDLE', 'SUCCESS'),
                      (10.05, 'IsPathValid', 'IDLE', 'FAILURE'),
                      (10.05, 'ComputePathToPose', 'IDLE', 'RUNNING'),
                      (10.1, 'ComputePathToPose', 'RUNNING', 'SUCCESS'),
                      (12.0, 'IsPathValid', 'IDLE', 'FAILURE'),
                      (12.0, 'ComputePathToPose', 'IDLE', 'RUNNING'),
                      (12.1, 'ComputePathToPose', 'RUNNING', 'SUCCESS'),
                      (16.0, 'IsPathValid', 'IDLE', 'FAILURE'),
                      (16.0, 'ComputePathToPose', 'IDLE', 'RUNNING'),
                      (16.1, 'ComputePathToPose', 'RUNNING', 'SUCCESS'),
                      (29.0, 'Raumfahrt', 'RUNNING', 'SUCCESS')]
        if cls.EREIGNISSE is not None:
            ereignisse = list(cls.EREIGNISSE)
        if not cls.MIT_ENDE:              # bt_navigator schreibt das Ende erst später
            ereignisse = ereignisse[:-1]
        for t, knoten, a, b in ereignisse:
            log = BehaviorTreeLog()
            log.timestamp = zeit(T0 + t + 0.02)
            ev = BehaviorTreeStatusChange()
            ev.timestamp, ev.node_name, ev.previous_status, ev.current_status = \
                zeit(T0 + t), knoten, a, b
            log.event_log = [ev]
            dazu('/behavior_tree_log', log, T0 + t + 0.02)

        def weg(punkte, t):
            p = PfadMsg()
            p.header.frame_id = 'map'
            p.header.stamp = zeit(t)
            for x, y in punkte:
                ps = PoseStamped()
                ps.pose.position.x, ps.pose.position.y = float(x), float(y)
                p.poses.append(ps)
            return p
        ost = np.stack([np.linspace(2.1, 3.6, 51), np.full(51, 2.1)], 1)
        nord = np.stack([np.full(40, 2.1), np.linspace(2.1, 3.3, 40)], 1)
        wege = cls.WEGE if cls.WEGE is not None else ((10.1, 'ost'), (12.1, 'nord'), (16.1, 'ost'))
        for s_weg, name in wege:
            dazu('/plan', weg(ost if name == 'ost' else nord, T0 + s_weg), T0 + s_weg)
        if cls.LAGEPRUEFUNG_AUFGEZEICHNET:
            # Proben wie der Lokalisierer, mit Lagen auf der Karte (dürfen nie in den Bericht)
            for n, s_lp in enumerate(np.arange(1.0, 29.6, 0.5), 1):
                urteil = cls.aufgezeichnetes_urteil(s_lp)
                k_scan = int((s_lp - 0.05) / 0.1)
                scan_zeit = zeit(T0 + k_scan * 0.1 + 0.05 - cls.VERSATZ)
                daten = {'schema_version': 1, 'ok': urteil != 'skipped', 'sequence': n,
                         'map_fingerprint': 'ab' * 32, 'global_initialization_generation': 1,
                         'global_initialization_id': 'cd' * 16, 'verdict': urteil,
                         'scan_stamp': {'sec': scan_zeit.sec, 'nanosec': scan_zeit.nanosec},
                         'pose': {'x_m': 7.654321, 'y_m': 6.54321, 'yaw_rad': 0.1},
                         'best': {'x_m': 7.654321, 'y_m': 6.54321, 'yaw_rad': 0.1},
                         'path': {'confirmed': 'direct', 'refuted': 'none'}.get(urteil),
                         'reason': ('Kein neuer Scan seit der letzten Pruefung' if urteil == 'skipped'
                                    else 'Scan passt jenseits der Toleranz des Starts besser'
                                    if urteil == 'refuted' else ''),
                         'compute_ms': 80.0 if urteil == 'refuted' else 0.4}
                dazu(rm.LAGEPRUEFUNG, String(data=json.dumps(daten)), T0 + s_lp + 0.03)
        # Kostenkarte 1 Hz: Kiste gepolstert; ab 15,5 s auch eine Marke 0,2 m neben Amadeus
        for k in range(0, 30):
            t = T0 + k + 0.5
            g = gitter(140, 140, cls.AUFL)
            g.feld[:, :] = karte
            quellen = [(3.015, 2.1)]                 # Vorderseite der Kiste
            if t - T0 >= 15.5:
                quellen.append((2.3, 2.25))
            polstern(g, quellen)
            dazu('/global_costmap/costmap', gitter_msg(g.feld, t), t)
        for k in range(5):
            m = Log()
            m.level, m.name = 30, 'planner_server'
            m.msg = f'Planner loop missed its desired rate of 5.0000 Hz. Current loop rate is {3 + k}.1 Hz'
            dazu('/rosout', m, T0 + 11 + k)
        for t_log, stufe, knoten, text in cls.ZUSATZ_LOG:
            m = Log()
            m.level, m.name, m.msg = stufe, knoten, text
            dazu('/rosout', m, T0 + t_log)
        if cls.AMCL_ALT is not None:
            # dauerhafte Nachricht beim Abonnieren: AMCL sandte sie vor der Aufzeichnung
            x, y, g = cls.lage_echt(0.0)
            p = PoseWithCovarianceStamped()
            p.header.frame_id = 'map'
            p.header.stamp = zeit(T0 - 30.0)
            p.pose.pose.position.x, p.pose.pose.position.y = x, y
            p.pose.pose.orientation = quat(g)
            dazu('/amcl_pose', p, T0 + cls.AMCL_ALT)
        for k in range(0 if cls.AMCL_LAGEN else 10):
            p = PoseWithCovarianceStamped()
            p.header.stamp = zeit(T0 + 10 + k)
            cov = [0.0] * 36
            cov[0] = cov[7] = 0.0002
            cov[35] = 0.0004
            p.pose.covariance = cov
            dazu('/amcl_pose', p, T0 + 10 + k)
        for k in range(100):
            ps = PointStamped()
            ps.header.frame_id = 'base_link'
            ps.point.x, ps.point.y = 0.4, (0.4 if 12.0 <= k * 0.2 + 10 < 14 else 0.0)
            dazu('/lookahead_point', ps, T0 + 10 + k * 0.2)
        nachrichten.sort(key=lambda n: n[0])
        for t, thema, msg in nachrichten:
            schreiber.write(thema, serialize_message(msg), int(t * 1e9))
        del schreiber

    def test_fahrt_und_bewegung(self):
        self.assertEqual(len(self.e['fahrten']), 1)
        self.assertEqual(self.e['fahrten_quelle'], 'Baumlog')
        f = self.e['fahrten'][0]
        self.assertEqual(f['ausgang'], 'SUCCESS')
        self.assertAlmostEqual(f['dauer_s'], 19.0, delta=0.05)
        b = f['bewegung']
        self.assertAlmostEqual(b['drehung_grad'], math.degrees(2.0), delta=3)
        self.assertAlmostEqual(b['rechts_grad'], b['drehung_grad'], delta=1)
        self.assertAlmostEqual(b['weg_m'], 0.9, delta=0.05)

    def test_bahn_im_durchlauf(self):
        b = self.e['fahrten'][0]['bahn']
        self.assertIsNotNone(b)
        o = b['odometrie']
        self.assertAlmostEqual(o['vorzeichen_gleich'], 1.0, delta=0.03)   # Ränder der Drehung
        self.assertIn('  Bahn: Abstand zum Weg', self.text)

    def test_neuplanungen_und_ursachen(self):
        f = self.e['fahrten'][0]
        self.assertEqual(len(f['neuplanen']), 3)
        k = f['ursachen']['klassen']
        self.assertEqual(k.get('neu, nah, dauerhaft'), 1, k)
        self.assertEqual(k.get('Amadeus steht in der Polsterung'), 1, k)
        self.assertEqual(f['wege']['anzahl'], 3)
        self.assertEqual(f['wege']['dreh_anlass'], 2)   # Norden aus Blick Ost, Osten nach Drehung
        self.assertEqual(f['regler']['voraus_links'], 10)
        self.assertEqual(f['regler']['voraus_rechts'], 0)

    def test_versatz_gefunden(self):
        v = self.e['versatz']
        self.assertIsNotNone(v)
        self.assertAlmostEqual(v['bester_s'], self.VERSATZ, delta=0.021)
        self.assertLess(v['bester_cm'], v['null_cm'])
        vo = self.e['drehfehler_odom']              # ohne AMCL: Scan gegen Scan im Stand
        self.assertIn('versatz_s', vo, vo)
        self.assertAlmostEqual(vo['versatz_s'], self.VERSATZ, delta=0.03)
        self.assertTrue(vo['versatz_deutlich'])
        self.assertAlmostEqual(vo['skala'], 0.0, delta=0.01)
        self.assertFalse(vo['skala_deutlich'])

    def test_versatz_kurve(self):
        scans = [(float(i), 'l', None) for i in range(5)]
        v = rm.versatz_kurve(scans, lambda t, r, p: abs((t % 1.0) - 0.1) if t % 1.0 < 0.5
                             else abs((t % 1.0) - 1.1))
        self.assertAlmostEqual(v['bester_s'], 0.10, places=6)
        self.assertTrue(v['deutlich'])
        self.assertIsNone(rm.versatz_kurve(scans, lambda t, r, p: None))

    def test_passung_und_lokalisierung(self):
        f = self.e['fahrten'][0]
        g = self.e['passung_gesamt']
        self.assertTrue(self.e['kante_fein'])
        self.assertLess(g['stehen_cm'], 1.5)
        self.assertGreater(g['drehen_cm'], g['stehen_cm'] + 0.3)
        self.assertGreater(f['passung']['drehen_cm'], g['stehen_cm'] + 0.3)
        self.assertEqual(f['lokalisierung']['spruenge'], 1)      # bei 22 s, während der Fahrt
        self.assertGreaterEqual(g['neu_stehen'], 1)

    def test_auswertung_4_im_guten_lauf(self):
        # Stand der Auswertung seit Auswertung 7; geprüft auch in WiederfindenTextTest
        self.assertEqual(self.e['werkzeug'], 'raumfahrt_messung 11')
        f = self.e['fahrten'][0]
        self.assertGreater(f['treffer']['median'], 0.9)
        self.assertGreater(f['treffer']['schlechteste'], 0.9)
        self.assertEqual(f['stand']['ende']['in_kontur'], 0)
        self.assertEqual(f['log'], {'kollision': 0, 'geduld': 0, 'kein_weg': 0, 'navfn': 0, 'halt': 0})
        self.assertEqual(f['kein_weg'], [])
        p = self.e['pausen'][0]
        self.assertEqual((p['name'], p['befehle']), ('vor Fahrt 1', 0))
        self.assertEqual(self.e['fehler_auswertung_4'], [])
        self.assertNotIn('FEHLER in der Auswertung 4', self.text)
        self.assertNotIn('BEWEGT OHNE BEFEHL', self.text)
        self.assertEqual(self.e['waechter'], [])
        self.assertIn('Wächter (localization_guard) im Log: 0 Zeile(n)', self.text)
        # 360 Strahlen: zu wenige gültige Punkte für die Suche des Starts (400)
        self.assertRegex(p['vollscan'].get('fehlt', ''), r'^(nur \d+ Scanpunkte|robot_navigation)')
        self.assertEqual(p['ohne_befehl']['drehung_grad'], 0.0)
        self.assertEqual(f['treffer']['unter_s'], 0.0)
        self.assertIsNone(f['treffer']['erst_nach_s'])

    def test_warnungen_ohne_zahlen(self):
        w = self.e['warnungen']
        self.assertEqual(len(w), 1)
        self.assertEqual(w[0]['anzahl'], 5)
        self.assertNotRegex(w[0]['text'], r'\d')

    def test_bericht(self):
        self.assertIn('Fahrt 1:', self.text)
        self.assertIn('Amadeus steht in der Polsterung: 1', self.text)
        self.assertIn('Zeitversatz Laser zu Lage beim Drehen: bester 0,10 s', self.text)
        self.assertIn('DEUTLICH', self.text)
        self.assertRegex(self.text, r'Laser gegen Odometrie .*Zeitversatz 0,(09|10|11) s .*DEUTLICH')
        self.assertNotIn('FEHLT', self.text)

    def test_hauptprogramm(self):
        r = subprocess.run([sys.executable, str(Path(rm.__file__)), 'auswerten', str(self.pfad),
                            '--json', str(self.tmp / 'e.json')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Fahrt 1:', r.stdout)
        self.assertTrue((self.tmp / 'e.json').exists())


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class OdometrieSkalaTest(unittest.TestCase):
    """Kein Zeitversatz, aber die Odometrie zählt 2 % zu viel Drehung:
    das darf nicht als Zeitversatz erscheinen."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            VERSATZ = 0.0
            SKALA = 1.02
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz')

    def test_skala_statt_versatz(self):
        vo = self.e['drehfehler_odom']
        self.assertIn('versatz_s', vo, vo)
        self.assertAlmostEqual(vo['skala'], 0.02, delta=0.006)
        self.assertTrue(vo['skala_deutlich'])
        self.assertAlmostEqual(vo['versatz_s'], 0.0, delta=0.03)
        self.assertFalse(vo['versatz_deutlich'])
        text = rm.bericht_text(self.e)
        self.assertRegex(text, r'die Odometrie zählt beim Drehen [12],\d % zu viel')


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class OhneEndeTest(unittest.TestCase):
    """Ohne die letzte Baumzeile (kommt erst mit der nächsten Fahrt): Ende aus der Spur."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            MIT_ENDE = False
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz')

    def test_ende_aus_letzter_spur(self):
        self.assertEqual(self.e['fahrten_quelle'], 'Baumlog')
        f = self.e['fahrten'][0]
        self.assertTrue(f['ausgang'].startswith('Ende nicht aufgezeichnet'))
        self.assertAlmostEqual(f['dauer_s'], 20.0, delta=0.1)
        self.assertEqual(len(f['neuplanen']), 3)


# --- Auswertung 4 (nach K-6j): Stand an Hindernissen, Passung, „kein Weg“ ------

def _stand(**werte):
    return dict(zip(rm.STAND_SPALTEN[1:], rm.kontur_abstand(**werte)))


class KonturTest(unittest.TestCase):
    """Laserpunkte gegen die gepolsterte Kontur (x -0,13..0,33 m, y ±0,25 m)."""

    def test_seite_ecke_und_voraus(self):
        a = _stand(punkte=np.array([[0.10, 0.30],      # links neben dem Aufbau: 5 cm
                                    [0.40, -0.35],     # rechts vor der Vorderecke
                                    [0.60, 0.00]]))    # gerade voraus: 27 cm
        self.assertAlmostEqual(a['links'], 0.05, places=6)
        self.assertEqual(rm.ORTE[a['ort_l']], 'Seite')
        self.assertAlmostEqual(a['x_l'], 0.10)
        self.assertAlmostEqual(a['rechts'], math.hypot(0.07, 0.10), places=6)
        self.assertEqual(rm.ORTE[a['ort_r']], 'Vorderecke')
        self.assertAlmostEqual(a['seite_l'], 0.05, places=6)
        self.assertTrue(math.isnan(a['seite_r']))       # rechts liegt nichts neben dem Aufbau
        self.assertAlmostEqual(a['vorn'], 0.27, places=6)
        self.assertEqual((a['kontur'], a['halt']), (0, 0))

    def test_in_der_kontur_im_saum_im_haltebereich(self):
        a = _stand(punkte=np.array([[0.00, 0.00],       # in der Kontur
                                    [0.35, 0.00],       # 2 cm vor der Kante: Saum, Haltebereich
                                    [0.40, 0.10], [0.42, -0.20],      # Haltebereich
                                    [0.34, 0.20]]))     # 1 cm vor der Kante: Saum, Haltebereich
        self.assertEqual(a['kontur'], 1)
        self.assertEqual(a['saum'], 2)
        self.assertEqual(a['halt'], 4)                  # StopVorne hält ab 4 Punkten
        self.assertAlmostEqual(a['vorn'], 0.01, places=6)

    def test_heck_und_leer(self):
        a = _stand(punkte=np.array([[-0.40, 0.10], [-0.30, -0.40]]))
        self.assertEqual(rm.ORTE[a['ort_l']], 'hinten')
        self.assertEqual(rm.ORTE[a['ort_r']], 'Heckecke')
        leer = _stand(punkte=np.zeros((0, 2)))
        self.assertTrue(math.isnan(leer['links']) and math.isnan(leer['vorn']))
        self.assertEqual((leer['kontur'], leer['saum'], leer['halt']), (0, 0, 0))


class StandTest(unittest.TestCase):
    """Fahrt durch einen 66 cm breiten Durchgang, am Ende schräg an der Zarge."""

    @classmethod
    def setUpClass(cls):
        zeilen = []
        for k in range(101):
            t = 100.0 + 0.1 * k
            weit = abs(k - 40) > 5                       # Durchgang bei 4 s
            links = 0.50 if weit else 0.05
            rechts = 0.50 if weit else 0.11
            ecke = 0.03 if k >= 95 else links            # am Ende 3 cm an der Vorderecke links
            zeilen.append((t, ecke, 1 if k >= 95 else 0, 0.30, rechts, 0, 0.05,
                           links, rechts, math.nan, 0, 3 if k >= 95 else 0, 5 if k >= 98 else 0))
        cls.st = rm.stand_feld(zeilen)
        cls.s = rm.stand_auswerten(cls.st, 100.0, 110.0)

    def test_engster_durchgang(self):
        g = self.s['engste']
        self.assertAlmostEqual(g['links_m'], 0.05)
        self.assertAlmostEqual(g['rechts_m'], 0.11)
        self.assertAlmostEqual(g['breite_m'], 0.66)
        self.assertAlmostEqual(g['nach_s'], 3.5, delta=0.6)

    def test_am_ende_und_dauern(self):
        e = self.s['ende']
        self.assertAlmostEqual(e['links']['abstand_m'], 0.03)
        self.assertEqual(e['links']['ort'], 'Vorderecke')
        self.assertEqual((e['im_saum'], e['halt']), (3, 5))
        self.assertAlmostEqual(self.s['saum_s'], 0.6, delta=0.01)
        self.assertAlmostEqual(self.s['halt_s'], 0.3, delta=0.01)
        k = self.s['kleinster']
        self.assertEqual(k['seite'], 'links')
        self.assertAlmostEqual(k['abstand_m'], 0.03)
        self.assertAlmostEqual(k['nach_s'], 9.5, delta=0.01)

    def test_punkte_nur_auf_einer_seite(self):
        # links kein Punkt in Reichweite (nan): kein Absturz, die andere Seite zählt
        for nur in ('rechts', 'links'):
            zeilen = []
            for k in range(20):
                nah = (0.5 - 0.02 * k, 0, 0.10)
                leer = (math.nan, -1, math.nan)
                zeilen.append((200.0 + 0.1 * k,) + (leer + nah if nur == 'rechts' else nah + leer)
                              + (math.nan, math.nan, math.nan, 0, 0, 0))
            s = rm.stand_auswerten(rm.stand_feld(zeilen), 200.0, 202.0)
            self.assertEqual(s['kleinster']['seite'], nur)
            self.assertAlmostEqual(s['kleinster']['abstand_m'], 0.12)
            self.assertIsNone(s['ende']['links' if nur == 'rechts' else 'rechts'])
            self.assertIn('kleinster Abstand ' + nur, rm.stand_zeilen({'stand': s})[1])

    def test_fehler_kostet_nicht_den_bericht(self):
        rm.FEHLER_AUSWERTUNG_4.clear()
        self.assertIsNone(rm._sicher(rm.stand_auswerten, {'t': [1.0, 2.0]}, 0.0, 5.0))   # Spalten fehlen
        self.assertEqual(rm.FEHLER_AUSWERTUNG_4[0][0], 'stand_auswerten')
        text = '\n'.join(rm.pausen_zeilen({'fehler_auswertung_4': rm.FEHLER_AUSWERTUNG_4}))
        self.assertIn('FEHLER in der Auswertung 4 (1 Teil(e) nicht berechnet)', text)
        rm.FEHLER_AUSWERTUNG_4.clear()

    def test_text_und_ohne_daten(self):
        z = rm.stand_zeilen({'stand': self.s})
        self.assertIn('am Ende links 3 cm (Vorderecke, 30 cm vor der Achse)', z[0])
        self.assertIn('lichte Breite quer zu Amadeus etwa 66 cm', z[1])
        self.assertIn('5 cm hinter der Achse', rm._seite_text({'abstand_m': 0.1, 'ort': 'Seite', 'vor_achse_m': -0.05}))
        self.assertIsNone(rm.stand_auswerten(self.st, 500.0, 510.0))
        self.assertIsNone(rm.stand_auswerten(None, 0.0, 1.0))
        self.assertEqual(rm.stand_zeilen({}), [])


class TrefferTest(unittest.TestCase):
    def test_einbruch_nach_dem_versetzen(self):
        t = np.arange(0.0, 20.0, 0.1)
        q = np.where(t < 10.0, 0.97, 0.55)
        gut = rm.treffer_auswerten(t, q, 0.0, 9.95)
        self.assertAlmostEqual(gut['median'], 0.97)
        self.assertAlmostEqual(gut['schlechteste'], 0.97)
        alles = rm.treffer_auswerten(t, q, 0.0, 20.0)
        self.assertAlmostEqual(alles['schlechteste'], 0.55)
        self.assertAlmostEqual(alles['p05'], 0.55)
        self.assertIsNone(rm.treffer_auswerten(t, q, 0.0, 0.3))    # zu wenige Scans
        self.assertIn('schlechteste 2 s 55 %', rm.treffer_text(alles))
        # unter der Grenze des Starts (85 %): ab 10 s, sobald das 2-s-Mittel fällt
        self.assertEqual(gut['unter_s'], 0.0)
        self.assertIsNone(gut['erst_nach_s'])
        self.assertAlmostEqual(alles['unter_s'], 9.4, delta=0.3)
        self.assertAlmostEqual(alles['erst_nach_s'], 10.5, delta=0.4)
        self.assertIn('unter 85 % (Grenze des Starts) im 2-s-Mittel 9,', rm.treffer_text(alles))
        self.assertIn('zuerst nach 1', rm.treffer_text(alles))

    def test_punkte_ausserhalb_der_karte_sind_fehltreffer(self):
        karte = gitter(100, 100)
        karte.feld[:, 50] = 100                           # Wand bei x = 1,5 m
        ab = rm.KartenAbstand(karte)
        an_der_wand = np.stack([np.full(20, 1.45), np.linspace(0.5, 2.5, 20)], 1)
        draussen = np.stack([np.full(20, 5.0), np.linspace(0.5, 2.5, 20)], 1)
        self.assertEqual(rm.wandtreffer(an_der_wand, ab), 1.0)
        self.assertEqual(rm.wandtreffer(np.vstack([an_der_wand, draussen]), ab), 0.5)
        self.assertIsNone(rm.wandtreffer(an_der_wand[:5], ab))


class OhneBefehlTest(unittest.TestCase):
    """Bewegung ohne Fahrbefehl: Rauschen des Kreisels zählt nicht, eine Drehung
    von Hand zählt auch dann, wenn irgendwo anders in der Pause ein Befehl lag."""

    def test_rauschen_ueber_zehn_minuten_ist_keine_bewegung(self):
        t = np.arange(0.0, 600.0, 1 / 30)
        w = np.full(len(t), 0.0005) * np.sign(np.sin(t))          # Restfehler unter dem Totband
        o = rm.bewegung_ohne_befehl(t, np.zeros(len(t)), w, [], 0.0, 600.0)
        self.assertEqual((o['weg_m'], o['drehung_grad'], o['dauer_s']), (0.0, 0.0, 0.0))
        # die einfache Summe wächst dagegen über die Meldegrenze
        self.assertGreater(rm.bewegung(t, np.zeros(len(t)), w)['drehung_grad'], 5.0)

    def test_handdrehung_trotz_befehl_an_anderer_stelle(self):
        t = np.arange(0.0, 60.0, 1 / 30)
        w = np.where((t >= 40.0) & (t < 42.0), 0.4, 0.0)          # von Hand: 46° bei 40 s
        w = np.where((t >= 10.0) & (t < 12.0), 0.2, w)            # befohlen bei 10 s
        befehle = np.arange(9.8, 12.2, 0.05)
        o = rm.bewegung_ohne_befehl(t, np.zeros(len(t)), w, befehle, 0.0, 60.0)
        self.assertAlmostEqual(o['drehung_grad'], math.degrees(0.8), delta=1.5)
        self.assertAlmostEqual(o['dauer_s'], 2.0, delta=0.1)
        nur_befohlen = rm.bewegung_ohne_befehl(t, np.zeros(len(t)), w, befehle, 0.0, 30.0)
        self.assertEqual(nur_befohlen['drehung_grad'], 0.0)
        self.assertIsNone(rm.bewegung_ohne_befehl(t[:1], [0.0], [0.0], [], 0.0, 1.0))


class KeinWegTest(unittest.TestCase):
    """Wand mit 66 cm breiter Tür; Kostenkarte gepolstert mit 0,28 m (Kanal 4 Zellen)."""

    START, ZIEL = (0.6, 1.5, 0.0), (2.4, 1.5)

    def setUp(self):
        self.karte = gitter(100, 100)
        self.karte.feld[:, 49:52] = 100                  # Wand, drei Zellen dick
        self.karte.feld[39:61, 49:52] = 0                # Tür: 22 Zellen = 66 cm

    def bild(self, marken=(), zusatz=None):
        """(Abstände zur gespeicherten Karte, Kostenkartenbild wie Nav2): tödlich sind
        die Karte, die Marken und ``zusatz``; gesperrt (99) alles bis zum Inkreis
        des Planerradius um eine tödliche Zelle; unbekannt bleibt unbekannt."""
        ab = rm.KartenAbstand(self.karte)
        toedlich = self.karte.feld >= 65
        if zusatz is not None:
            toedlich = toedlich | zusatz
        b = gitter(100, 100)
        for x, y in marken:
            mx, my, _ = b.zellen([(x, y)])
            toedlich[my[0], mx[0]] = True
        b.feld[:, :] = np.where(self.karte.feld < 0, -1, 0)
        nah = rm.abstandsfeld(toedlich, 0.03) <= rm.PLANER_INKREIS_M
        b.feld[nah & (b.feld >= 0)] = 99
        b.feld[toedlich] = 100
        return ab, b

    def test_offen_also_scheiterte_der_planer(self):
        ab, b = self.bild()
        self.assertEqual(int(np.sum(b.feld[:, 50] < 99)), 4)        # Kanal: 4 Zellen
        self.assertEqual(rm.kein_weg_befund(b, ab, self.START, self.ZIEL), {'bild': 'verbunden'})

    def test_lasermarke_schliesst_die_tuer(self):
        ab, b = self.bild(marken=[(1.60, 1.5)])
        befund = rm.kein_weg_befund(b, ab, self.START, self.ZIEL)
        self.assertEqual((befund['bild'], befund['karte']), ('getrennt', 'verbunden'))
        self.assertAlmostEqual(befund['sperre_m'], 0.72, delta=0.12)   # 1,60 - 0,28 - 0,6
        self.assertGreaterEqual(befund['marken'], 1)
        self.assertAlmostEqual(befund['marken_karte_m'], 0.33, delta=0.06)   # mitten in der Tür

    def test_karte_allein_schon_zu(self):
        self.karte.feld[47:53, 50] = -1                  # unbekannte Zellen im Kanal
        ab, b = self.bild()
        befund = rm.kein_weg_befund(b, ab, self.START, self.ZIEL)
        self.assertEqual((befund['bild'], befund['karte']), ('getrennt', 'getrennt'))
        self.assertNotIn('sperre_m', befund)

    def test_start_in_der_sperre(self):
        ab, b = self.bild(marken=[(0.66, 1.5)])
        befund = rm.kein_weg_befund(b, ab, self.START, self.ZIEL)
        self.assertEqual((befund['bild'], befund['karte']), ('Start gesperrt', 'verbunden'))
        self.assertLess(befund['sperre_m'], 0.10)

    def test_ziel_in_einem_block(self):
        # NavFn probiert ein Quadrat ± 0,3 m um das Ziel; erst ein Block, der es
        # samt Polsterung ganz deckt, sperrt das Ziel
        self.karte.feld[5:35, 60:95] = 100
        ab, b = self.bild()
        befund = rm.kein_weg_befund(b, ab, self.START, (2.325, 0.6))
        self.assertEqual((befund['bild'], befund['karte']), ('Ziel gesperrt', 'Ziel gesperrt'))
        # dicht neben dem Block reicht eine Ecke des Quadrats ins Freie: für NavFn erreichbar
        self.assertEqual(rm.kein_weg_befund(b, ab, self.START, (2.325, 1.20))['bild'], 'verbunden')

    def test_rasterung_wie_navfn(self):
        g = gitter(100, 100)
        self.assertEqual(rm._zelle_rund(g, (0.044, 0.044)), (1, 1))      # 1,47 Zellen: gerundet 1
        self.assertEqual(rm._zelle_rund(g, (0.046, 0.076)), (2, 3))      # 1,53 und 2,53: aufgerundet
        self.assertEqual(tuple(int(v[0]) for v in g.zellen([(0.046, 0.076)])[:2]), (1, 2))  # Kostenkarte
        self.assertIsNone(rm._zelle_rund(g, (-0.1, 0.5)))
        ziele = rm._zielzellen(g, (1.5, 1.5))
        self.assertEqual(len(ziele), 21 * 21)                            # Quadrat, nicht Kreis
        self.assertIn((40, 40), ziele)                                   # Ecke, 0,42 m vom Ziel
        # Inkreis des 16-Ecks: eine Zelle 0,2766 m (Wurzel 85 Zellen) neben der Wand ist frei
        self.assertLess(rm.PLANER_INKREIS_M, math.sqrt(85) * 0.03)
        self.assertGreater(rm.PLANER_INKREIS_M, 0.2717)

    def test_startzelle_gesperrt_aber_nachbar_frei(self):
        # NavFn setzt die Zelle von Amadeus frei und beginnt bei ihren vier Nachbarn
        ab, b = self.bild()
        sx, sy = rm._zelle_rund(b, self.START[:2])
        b.feld[sy, sx] = 99
        self.assertEqual(rm.kein_weg_befund(b, ab, self.START, self.ZIEL)['bild'], 'verbunden')
        b.feld[sy - 1:sy + 2, sx - 1:sx + 2] = 99                         # auch alle Nachbarn zu
        self.assertEqual(rm.kein_weg_befund(b, ab, self.START, self.ZIEL)['bild'], 'Start gesperrt')

    def test_versetzt_gesehene_wand_ist_nicht_die_sperre(self):
        # Der Laser sieht die Wand links von Amadeus eine Zelle vor der Kartenwand
        # (üblich bei 3 bis 5 cm Passung); die Sperre ist trotzdem die Marke in der Tür
        self.karte.feld[:, 0:2] = 100                     # Wand am linken Rand
        vor_der_wand = np.zeros((100, 100), dtype=bool)
        vor_der_wand[:, 2] = True                         # eine Zelle vor der Kartenwand
        ab, versetzt = self.bild(marken=[(1.60, 1.5)], zusatz=vor_der_wand)
        # der Streifen vor der Wand ist laut Karte frei und im Bild gesperrt, 0,25 m von Amadeus
        self.assertEqual(int(versetzt.feld[50, 11]), 99)
        befund = rm.kein_weg_befund(versetzt, ab, self.START, self.ZIEL)
        self.assertEqual((befund['bild'], befund['karte']), ('getrennt', 'verbunden'))
        self.assertAlmostEqual(befund['sperre_m'], 0.72, delta=0.12)       # die Tür, nicht die Wand
        self.assertAlmostEqual(befund['marken_karte_max_m'], 0.33, delta=0.06)

    def test_anderes_raster_und_zeile(self):
        ab, b = self.bild(marken=[(1.60, 1.5)])
        fremd = gitter(100, 100, aufl=0.05)
        fremd.feld[:, 30] = 100
        self.assertEqual(rm.kein_weg_befund(fremd, ab, self.START, self.ZIEL)['karte'],
                         'nicht vergleichbar (anderes Raster)')
        zeile = rm.kein_weg_zeile([rm.kein_weg_befund(b, ab, self.START, self.ZIEL)] * 2
                                  + [{'bild': 'verbunden'}])
        self.assertIn('Kein Weg (3-mal)', zeile)
        self.assertIn('getrennt 2, verbunden 1', zeile)
        self.assertIn('die gespeicherte Karte allein (gepolstert wie die Kostenkarte, Inkreis '
                      '0,275 m): verbunden 2', zeile)
        self.assertIn('trennende Sperre durch Lasermarken ab 0,', zeile)
        self.assertIn('die weiteste 0,3', zeile)
        self.assertIn('fand er kein Potential', zeile)
        self.assertIsNone(rm.kein_weg_zeile([]))

    def test_bild_davor_und_danach(self):
        ab, zu = self.bild(marken=[(1.60, 1.5)])
        _, offen = self.bild()
        b_zu = rm.kein_weg_befund(zu, ab, self.START, self.ZIEL)
        b_offen = rm.kein_weg_befund(offen, ab, self.START, self.ZIEL)
        beide = rm.kein_weg_zusammen([b_offen, b_zu])        # Sperre erst im Bild danach
        self.assertEqual((beide['bild'], beide['wechselt'], beide['bilder']), ('getrennt', True, 2))
        self.assertEqual(rm.kein_weg_zusammen([b_offen, b_offen])['bild'], 'verbunden')
        self.assertFalse(rm.kein_weg_zusammen([b_zu, b_zu])['wechselt'])
        self.assertEqual(rm.kein_weg_zusammen([b_offen])['bilder'], 1)
        zeile = rm.kein_weg_zeile([beide, rm.kein_weg_zusammen([b_offen])])
        self.assertIn('1-mal war nur eines der beiden Bilder (davor, danach) zu', zeile)
        self.assertIn('1-mal gab es nur ein Bild', zeile)


class LogTest(unittest.TestCase):
    def test_zaehlen_im_zeitraum(self):
        zeilen = [(1.0, 'RegulatedPurePursuitController detected collision ahead!'),
                  (2.0, 'RegulatedPurePursuitController detected collision ahead!'),
                  (2.5, 'Controller patience exceeded'),
                  (3.0, 'Planning algorithm GridBased failed to generate a valid path to (1.00, 2.00)'),
                  (3.0, "Failed to create a plan from potential when a legal potential was found. "
                        "This shouldn't happen."),
                  (4.0, 'Robot to stop due to StopVorne polygon'),
                  (4.5, 'GridBased plugin failed to plan from (0.10, 0.20) to (1.00, 2.00): '
                        '"Failed to create plan with tolerance of: 0.300000"'),
                  (9.0, 'RegulatedPurePursuitController detected collision ahead!')]
        self.assertEqual(rm.log_zaehlen(zeilen, 0.0, 5.0),
                         {'kollision': 2, 'geduld': 1, 'kein_weg': 2, 'navfn': 1, 'halt': 1})
        self.assertEqual(rm.log_zaehlen(zeilen, 8.0, 10.0)['kollision'], 1)
        # halboffen: eine Zeile genau auf der Grenze gehört zum späteren Abschnitt
        self.assertEqual(rm.log_zaehlen(zeilen, 0.0, 2.0)['kollision'], 1)
        self.assertEqual(rm.log_zaehlen(zeilen, 2.0, 5.0)['kollision'], 1)

    def test_vollscan_text(self):
        v = {'scans': 2, 'einig': True, 'eindeutig': True, 'wertung': 0.93, 'treffer': 0.95,
             'bestenabstand': 1.31, 'abstand_m': 0.54, 'winkel_grad': 2.0, 'freiraum_m': 0.80}
        text = rm.vollscan_text(v)
        self.assertIn('eindeutig (', text)
        self.assertIn('zwei Scans einig', text)
        self.assertIn('Treffer 54 cm und 2° neben der Lage auf der Karte', text)
        self.assertNotIn('unter 40 cm', text)
        schlecht = rm.vollscan_text(dict(v, eindeutig=False, einig=False, freiraum_m=0.12))
        self.assertIn('NICHT eindeutig', schlecht)
        self.assertIn('zwei Scans NICHT einig', schlecht)
        self.assertIn('nicht als Versatz lesbar', schlecht)
        self.assertIn('unter 40 cm: Die Suche lässt diese Stelle nicht zu', schlecht)
        self.assertIn('nur ein Scan', rm.vollscan_text(dict(v, scans=1, einig=None)))
        self.assertEqual(rm.vollscan_text(None), 'kein Scan im Stand')
        self.assertEqual(rm.vollscan_text({'fehlt': 'abgeschaltet'}), 'nicht berechnet (abgeschaltet)')

    def test_waechter_text_ohne_lagen(self):
        text = rm.waechter_text('Lokalisierung GESPERRT: AMCL-Positionsstreuung 0.35 m > 0.30 m; '
                                'Lage (1.20, -3.40)')
        self.assertIn('0.35 m > 0.30 m', text)            # Grenzen bleiben lesbar
        self.assertIn('(#, #)', text)
        self.assertNotIn('1.20', text)
        # jede Schreibweise einer Lage wird ersetzt, Werte mit Einheit bleiben
        for roh in ('Treffer x=2.550 m, y=-2.400 m, yaw=31.0 Grad', 'Lage (2.55, 2.40, 0.31)',
                    'Lage [2.55, 2.40]', 'Lage (2.55,2.40)', 'bei 2.55 2.40'):
            sauber = rm.waechter_text(roh)
            for zahl in ('2.55', '2.40', '2.550', '0.31', '31.0'):
                self.assertNotIn(zahl, sauber, roh)
        bleibt = rm.waechter_text('map->odom 0.25 m und 13.5 Grad in 3 s, 12 % der 40 Messpunkte')
        self.assertEqual(bleibt, 'map->odom 0.25 m und 13.5 Grad in 3 s, 12 % der 40 Messpunkte')


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class VersetztTest(unittest.TestCase):
    """Durchlauf wie K-6j: In der Pause vor der Fahrt wird Amadeus von Hand
    versetzt (der Kreisel sieht nur eine Drehung, kein Befehl, die Lage auf der
    Karte bleibt); danach passt der Laser nicht mehr zur Karte."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            VERSATZ = 0.0
            STRAHLEN = 1080
            VERSETZT = (4.0, 0.45, 0.30)
            HAND = (4.0, 6.0, 0.4)
            ZUSATZ_LOG = (
                (6.5, 30, 'localization_guard',
                 'Lokalisierung GESPERRT: AMCL-Positionsstreuung 0.35 m > 0.30 m bei (1.20, 3.40)'),
                (13.0, 30, 'planner_server',
                 'Planning algorithm GridBased failed to generate a valid path to (3.60, 2.10)'),
                (14.0, 30, 'controller_server',
                 'RegulatedPurePursuitController detected collision ahead!'),
                (14.5, 40, 'controller_server', 'Controller patience exceeded'),
                (15.0, 20, 'collision_monitor', 'Robot to stop due to StopVorne polygon'),
                (16.0, 20, 'bt_navigator',
                 'Begin navigating from current location (1.00, 2.00) to (3.60, 2.10)'))
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz')
        cls.text = rm.bericht_text(cls.e)

    def test_pause_bewegt_ohne_befehl(self):
        p = self.e['pausen'][0]
        self.assertEqual(p['name'], 'vor Fahrt 1')
        self.assertEqual(p['befehle'], 0)
        self.assertAlmostEqual(p['bewegung']['drehung_grad'], math.degrees(0.8), delta=3)
        self.assertAlmostEqual(p['bewegung']['weg_m'], 0.0, delta=0.01)
        self.assertAlmostEqual(p['ohne_befehl']['drehung_grad'], math.degrees(0.8), delta=3)
        self.assertAlmostEqual(p['ohne_befehl']['dauer_s'], 2.0, delta=0.2)
        self.assertIn('BEWEGT OHNE BEFEHL', self.text)

    def test_wandtrefferquote_bricht_ein(self):
        tr = self.e['pausen'][0]['treffer']
        self.assertLess(tr['schlechteste'], 0.5)
        self.assertGreater(tr['median'], 0.0)
        self.assertLess(self.e['fahrten'][0]['treffer']['median'], 0.5)
        # unter der Grenze des Starts ab dem Versetzen bei 4 s (die Pause zählt ab 0,5 s)
        self.assertAlmostEqual(tr['erst_nach_s'], 4.5, delta=1.2)
        self.assertGreater(tr['unter_s'], 4.0)

    def test_waechter_und_log_der_fahrt(self):
        w = self.e['waechter']
        self.assertEqual(len(w), 1)
        self.assertEqual(w[0]['wo'], 'vor Fahrt 1')
        self.assertAlmostEqual(w[0]['nach_s'], 6.5, delta=0.1)
        self.assertIn('GESPERRT', w[0]['text'])
        self.assertNotIn('1.20', self.text)               # keine Lagen im Bericht
        self.assertNotIn('3.60', self.text)
        self.assertEqual(self.e['fahrten'][0]['log'],
                         {'kollision': 1, 'geduld': 1, 'kein_weg': 1, 'navfn': 0, 'halt': 1})
        # jede Zeile in genau einem Abschnitt: die Summe über Fahrten und Pausen stimmt
        summe = sum(sum(x['log'].values()) for x in self.e['fahrten'] + self.e['pausen'])
        self.assertEqual(summe, 4)

    def test_vollscan_suche_zeigt_den_versatz(self):
        v = self.e['pausen'][0]['vollscan']
        if v.get('fehlt'):
            self.skipTest('robot_navigation nicht geladen: ' + v['fehlt'])
        # 45 cm und 30 cm versetzt: Der Treffer liegt 54 cm neben der Lage auf der Karte
        self.assertAlmostEqual(v['abstand_m'], math.hypot(0.45, 0.30), delta=0.10)
        self.assertLess(v['winkel_grad'], 6.0)
        self.assertGreater(v['treffer'], 0.85)
        self.assertEqual((v['scans'], v['einig']), (2, True))      # wie beim Start: zwei Scans
        self.assertGreater(v['freiraum_m'], 0.40)
        self.assertIn('Vollscan-Suche wie beim Start, am Ende der Pause:', self.text)
        self.assertNotIn('2.55', self.text)               # die gefundene Lage bleibt intern

    def test_ohne_vollscan(self):
        e = rm.auswerten(self.tmp / 'aufz', vollscan=False)
        self.assertEqual(e['pausen'][0]['vollscan'], {'fehlt': 'abgeschaltet'})
        self.assertIn('nicht berechnet (abgeschaltet)', rm.bericht_text(e))

    def test_kein_weg_gegen_das_kostenkartenbild(self):
        kw = self.e['fahrten'][0]['kein_weg']
        self.assertEqual(len(kw), 1)
        self.assertEqual(kw[0]['bild'], 'verbunden')      # um die Kiste herum ist frei
        self.assertFalse(kw[0]['navfn'])                  # keine NavFn-Fehlerzeile dazu
        self.assertIn('Kein Weg (1-mal) gegen das Kostenkartenbild des Augenblicks: verbunden 1',
                      self.text)


@unittest.skipUnless(os.environ.get('RAUMFAHRT_ROS_TEST') == '1' and ROS,
                     'nur mit RAUMFAHRT_ROS_TEST=1 und geladener ROS-Umgebung')
class AufzeichnerMitRosTest(unittest.TestCase):
    """Echter Aufzeichner in eigener Domäne (RAUMFAHRT_TEST_DOMAENE, nur lokal).

    Er liest nur: kein Sender außer /parameter_events, keine Dienste, genau die
    Themen von THEMEN; /cmd_vel liest er seit K-6i mit („best effort“, er sendet
    dort nie); die Karte (dauerhaft gesendet, schon vor seinem Start) kommt
    an; er endet selbst.
    """

    def test_liest_nur_und_schreibt(self):
        import rclpy
        from rclpy.qos import (DurabilityPolicy, QoSProfile, ReliabilityPolicy,
                               qos_profile_sensor_data)
        domaene = int(os.environ.get('RAUMFAHRT_TEST_DOMAENE', '82'))
        umgebung = dict(os.environ, ROS_DOMAIN_ID=str(domaene), ROS_LOCALHOST_ONLY='1',
                        ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST')
        os.environ.update(ROS_LOCALHOST_ONLY='1', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST')
        tmp = Path(tempfile.mkdtemp())
        aus = tmp / 'aufz'
        ctx = rclpy.Context()
        rclpy.init(context=ctx, domain_id=domaene)
        kind = None
        graph = None
        try:
            knoten = rclpy.create_node('test_sender_k6f', context=ctx)
            fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                              durability=DurabilityPolicy.TRANSIENT_LOCAL)
            karte = OccupancyGrid()
            karte.header.frame_id = 'map'
            karte.info.resolution, karte.info.width, karte.info.height = 0.03, 4, 4
            karte.data = [0] * 16
            knoten.create_publisher(OccupancyGrid, '/map', fest).publish(karte)
            scan_pub = knoten.create_publisher(LaserScan, '/scan_normiert', qos_profile_sensor_data)
            tf_pub = knoten.create_publisher(TFMessage, '/tf', 100)
            cmd_pub = knoten.create_publisher(Twist, '/cmd_vel', 10)
            time.sleep(1.0)
            kind_beginn = time.time()
            kind = subprocess.Popen([sys.executable, str(Path(rm.__file__)), 'aufzeichnen',
                                     '--ausgabe', str(aus), '--hoechstens', '9'],
                                    env=umgebung, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            t0 = time.monotonic()
            gesendet = []
            while time.monotonic() - t0 < 7.5:
                s = LaserScan()
                s.header.frame_id = 'laser_frame'
                s.ranges = [1.0] * 10
                scan_pub.publish(s)
                tf_pub.publish(TFMessage())
                gesendet.append(time.time())
                cmd_pub.publish(Twist())
                if graph is None and time.monotonic() - t0 > 4.0 and \
                        rm.KNOTEN_NAME in knoten.get_node_names():
                    graph = (knoten.get_publisher_names_and_types_by_node(rm.KNOTEN_NAME, '/'),
                             knoten.get_subscriber_names_and_types_by_node(rm.KNOTEN_NAME, '/'),
                             knoten.get_service_names_and_types_by_node(rm.KNOTEN_NAME, '/'),
                             knoten.get_subscriptions_info_by_topic('/cmd_vel'),
                             knoten.get_publishers_info_by_topic('/cmd_vel'))
                    prioritaet = os.getpriority(os.PRIO_PROCESS, kind.pid)
                time.sleep(0.1)
            ausgabe, _ = kind.communicate(timeout=60)
            knoten.destroy_node()
        finally:
            if kind is not None and kind.poll() is None:
                kind.send_signal(signal.SIGINT)        # genau ein SIGINT an das eigene Kind
                kind.wait(timeout=30)
            rclpy.shutdown(context=ctx)
        self.assertEqual(kind.returncode, 0, ausgabe)
        self.assertIsNotNone(graph, 'Aufzeichner nicht im Graphen gesehen')
        sender, abos, dienste, cmd_abos, cmd_sender = graph
        self.assertEqual({n for n, _ in sender} - {'/parameter_events'}, set())
        self.assertEqual({n for n, _ in abos}, set(rm.THEMEN))
        self.assertEqual(dienste, [])
        eigene = [i for i in cmd_abos if i.node_name == rm.KNOTEN_NAME]
        self.assertEqual(len(eigene), 1)
        from rclpy.qos import ReliabilityPolicy as Zuverlaessigkeit
        self.assertEqual(eigene[0].qos_profile.reliability, Zuverlaessigkeit.BEST_EFFORT)
        self.assertEqual([i.node_name for i in cmd_sender], ['test_sender_k6f'])
        self.assertIn('Höchstdauer erreicht; metadata da', ausgabe)
        e = rm.auswerten(aus)
        n = e['aufzeichnung']['nachrichten']
        self.assertGreaterEqual(n.get('/map', 0), 1)
        self.assertGreaterEqual(n.get('/scan_normiert', 0), 20)
        self.assertGreaterEqual(n.get('/tf', 0), 20)
        self.assertGreaterEqual(n.get('/cmd_vel', 0), 20)
        # Zeit des Senders, nicht des Abholens (Takt 20 ms); was vor dem Beginn
        # gesendet wurde (die Karte), zählt ab dem Beginn der Aufzeichnung
        zeiten = [t for _, _, t in rm._leser(aus, ['/cmd_vel'])]
        self.assertTrue(all(min(abs(t - g) for g in gesendet) < 0.005 for t in zeiten))
        self.assertGreaterEqual(min(t for _, _, t in rm._leser(aus, ['/map'])), kind_beginn)
        self.assertLess(e['aufzeichnung']['dauer_s'], 12.0)
        # sie stört die Fahrt nicht: niedrige Priorität, Schreiben aus dem Puffer
        self.assertEqual(prioritaet, rm.AUFZEICHNER_NICE)


# --- Auswertung 5 (nach K-6k): Lageprüfung nachgerechnet, Bewegung ohne Befehl --

LOKALISIERER = (Path(rm.__file__).resolve().parents[2] / 'src' / 'robot_navigation'
                / 'robot_navigation' / 'global_scan_localizer.py')


def strahlen_welt(welt, lage, n=1080, reichweite=6.0, aufl=0.03):
    """Laserentfernungen in einer erfundenen Welt (Raster ``aufl``), wie DurchlaufTest."""
    a = np.linspace(-math.pi, math.pi, n, endpoint=False)
    r = np.full(n, np.inf)
    rr = np.arange(0.05, reichweite, 0.01)
    ga = lage[2] + a
    mx = np.clip(((lage[0] + np.outer(np.cos(ga), rr)) / aufl).astype(int), 0, welt.shape[1] - 1)
    my = np.clip(((lage[1] + np.outer(np.sin(ga), rr)) / aufl).astype(int), 0, welt.shape[0] - 1)
    treffer = welt[my, mx] >= 65
    hat = treffer.any(axis=1)
    r[hat] = rr[np.argmax(treffer, axis=1)[hat]]
    return a, r


def raum():
    """Raum 4,2 × 4,2 m mit Schrank in einer Ecke (wie DurchlaufTest.welt, ohne Kiste)."""
    feld = np.zeros((140, 140), dtype=np.int16)
    feld[:2, :] = feld[-2:, :] = feld[:, :2] = feld[:, -2:] = 100
    feld[20:40, 100:120] = 100
    return feld


class StandUndVorgabenTest(unittest.TestCase):
    def test_stand_steht_woertlich_im_quelltext(self):
        # K-6k: Prüfzeilen nur auf Text, der wörtlich im Quelltext steht (grep)
        quelltext = Path(rm.__file__).read_text(encoding='utf-8')
        self.assertIn('Stand der Auswertung raumfahrt_messung 11', quelltext)
        self.assertEqual(rm.STAND_DER_AUSWERTUNG, 'Stand der Auswertung raumfahrt_messung 11')
        self.assertEqual(rm.WERKZEUG, 'raumfahrt_messung 11')

    def test_vorgaben_wie_der_lokalisierer(self):
        import re
        quelltext = LOKALISIERER.read_text(encoding='utf-8')
        for name, wert in (('pose_check_period_s', rm.LP_TAKT_S),
                           ('scan_timeout_s', rm.LP_SCAN_ALTER_S),
                           ('pose_check_tf_timeout_s', rm.LP_TF_ALTER_S),
                           ('pose_check_tolerance_m', rm.LP_TOLERANZ_M),
                           ('pose_check_tolerance_yaw_deg', rm.LP_TOLERANZ_GRAD),
                           ('minimum_score', rm.VOLLSCAN_GRENZEN['minimum_score']),
                           ('minimum_endpoint_ratio', rm.VOLLSCAN_GRENZEN['minimum_endpoint_ratio']),
                           ('minimum_scan_points', rm.VOLLSCAN_PUNKTE)):
            treffer = re.search(rf"declare_parameter\(\s*'{name}',\s*([0-9.]+)\)", quelltext)
            self.assertIsNotNone(treffer, name)
            self.assertEqual(float(treffer.group(1)), float(wert), name)
        self.assertIn(f"'pose_check_status_topic', '{rm.LAGEPRUEFUNG}'",
                      quelltext.replace('\n', '').replace('  ', ''))
        b = rm.bausteine()
        # Frist der Odometrie wie im Wächter (Entwurf Wiederfinden 2.4)
        waechter = (LOKALISIERER.parent / 'localization_guard.py').read_text(encoding='utf-8')
        self.assertIn(f"declare_parameter('odom_timeout_s', {rm.LP_ODOM_ALTER_S})", waechter)
        self.assertEqual(b.quelle, 'Quelltext dieses Stands')

    def test_rad_und_kreisel_im_aufzeichner(self):
        """Auswertung 7: Themen wie im Start der Raumfahrt, nur hinzugefügt."""
        basis = (rm.REPO / 'src' / 'robot_bringup' / 'launch'
                 / 'raumfahrt_basis.launch.py').read_text(encoding='utf-8')
        self.assertIn(f"'odom_topic': '{rm.RAD_ODOM}'", basis)
        self.assertIn(f"'{rm.RAD_ODOM}')])]),", basis)       # motorloser Encoderleser
        kreisel = (rm.REPO / 'src' / 'robot_state_estimation' / 'config'
                   / 'hwt601_shadow.yaml').read_text(encoding='utf-8')
        self.assertIn(f'imu_output: {rm.KREISEL_ROH}', kreisel)
        self.assertEqual(rm.TYPEN[rm.RAD_ODOM], 'nav_msgs/msg/Odometry')
        self.assertEqual(rm.TYPEN[rm.KREISEL_ROH], 'sensor_msgs/msg/Imu')
        for alt in ('/tf', '/tf_static', '/map', '/global_costmap/costmap', '/plan',
                    '/behavior_tree_log', '/scan_normiert', '/odom', '/amcl_pose',
                    '/lookahead_point', '/rosout', rm.BASIS_ZUSTAND, rm.LAGEPRUEFUNG) + rm.KETTE:
            self.assertIn(alt, rm.THEMEN)                      # nichts entfernt
        self.assertEqual(len(rm.THEMEN), 19)
        self.assertTrue(set(rm.ZUSATZ_LESEN) <= set(rm.THEMEN))

    def test_thema_der_lagepruefung_im_aufzeichner(self):
        import raumfahrt_pruefen as rp
        self.assertEqual(rm.LAGEPRUEFUNG, rp.LAGEPRUEFUNG)
        self.assertIn(rm.LAGEPRUEFUNG, rm.THEMEN)
        self.assertEqual(rm.TYPEN[rm.LAGEPRUEFUNG], 'std_msgs/msg/String')
        self.assertNotIn(rm.LAGEPRUEFUNG, rm.KETTE)
        self.assertEqual(rm.NUR_MIT_WIEDERFINDEN, (rm.LAGEPRUEFUNG,))
        # „best effort“ und flüchtig: passt zu jedem Sender, bremst ihn nie
        self.assertEqual(rm.QOS[rm.LAGEPRUEFUNG][:2], (False, False))


class VerlustfolgeTest(unittest.TestCase):
    def folge(self, urteile):
        f = rm.Verlustfolge(2)
        return [f.probe(u) for u in urteile]

    def test_wie_die_halteregel(self):
        self.assertEqual(self.folge(['refuted', 'refuted']), [False, True])
        # ausgesetzt und nicht prüfbar zählen nicht und beenden die Folge nicht
        self.assertEqual(self.folge(['refuted', 'skipped', 'occluded', 'refuted']),
                         [False, False, False, True])
        self.assertEqual(self.folge(['refuted', 'confirmed', 'refuted']), [False] * 3)
        self.assertEqual(self.folge(['refuted', 'supported', 'refuted']), [False] * 3)

    def test_jede_folge_einmal(self):
        self.assertEqual(self.folge(['refuted'] * 4 + ['confirmed'] + ['refuted'] * 2),
                         [False, True, False, False, False, False, True])


class OhneBefehlZeitpunktTest(unittest.TestCase):
    def test_erster_und_letzter_abtastwert(self):
        # K-6k: „Der Zeitpunkt der Bewegung ohne Befehl wird nicht ausgegeben.“
        t = np.arange(0.0, 60.0, 1 / 30)
        w = np.where((t >= 40.0) & (t < 42.0), 0.4, 0.0)
        o = rm.bewegung_ohne_befehl(t, np.zeros(len(t)), w, [], 0.0, 60.0)
        self.assertAlmostEqual(o['erst_t'], 40.0, delta=0.05)
        self.assertAlmostEqual(o['letzt_t'], 42.0, delta=0.05)
        ruhig = rm.bewegung_ohne_befehl(t, np.zeros(len(t)), np.zeros(len(t)), [], 0.0, 60.0)
        self.assertIsNone(ruhig['erst_t'])

    def test_zeile_nennt_den_zeitpunkt(self):
        p = {'name': 'nach Fahrt 9', 'dauer_s': 60.0,
             'bewegung': {'weg_m': 0.0, 'drehung_grad': 46.0}, 'befehle': 0,
             'ohne_befehl': {'weg_m': 0.0, 'drehung_grad': 46.0, 'dauer_s': 2.0,
                             'ab_s': 812.3, 'bis_s': 814.3, 'ab_pause_s': 40.0}}
        text = '\n'.join(rm.pausen_zeilen({'pausen': [p]}))
        self.assertIn('(von 812,3 bis 814,3 s der Aufzeichnung, 40,0 s nach Beginn der Pause)', text)
        self.assertIn('BEWEGT OHNE BEFEHL', text)


class OhneBefehlRegelTest(unittest.TestCase):
    """Regel „Bewegung ohne Befehl“ des Pakets (UnbiddenMotion), offline."""

    @classmethod
    def setUpClass(cls):
        cls.b = rm.bausteine()

    def rechnen(self, w_odom, befehl=None, dauer=20.0, mit_befehlen=True):
        t = np.arange(0.0, dauer, 0.02)
        w = np.array([w_odom(x) for x in t])
        gier = np.concatenate([[0.0], np.cumsum(w[:-1] * 0.02)])
        cmd_t = np.arange(0.0, dauer, 0.05) if mit_befehlen else np.zeros(0)
        cmd_w = np.array([befehl(x) if befehl else 0.0 for x in cmd_t])
        return rm.ohne_befehl_regel(self.b, t, np.zeros(len(t)), np.zeros(len(t)), gier,
                                    np.zeros(len(t)), w, cmd_t, np.zeros(len(cmd_t)), cmd_w)

    def test_handdrehung_ohne_befehl(self):
        b = self.rechnen(lambda x: 0.4 if 4.0 <= x < 6.0 else 0.0)
        self.assertEqual(len(b), 1)
        self.assertAlmostEqual(b[0]['beginn'], 4.0, delta=0.05)
        self.assertAlmostEqual(b[0]['ausloesung'], 4.0 + 0.05 / 0.4, delta=0.05)
        self.assertGreater(b[0]['drehung_grad'], 40.0)
        self.assertLessEqual(b[0]['drehung_grad'], math.degrees(0.8) + 0.5)
        self.assertEqual(b[0]['weg_m'], 0.0)
        self.assertGreaterEqual(b[0]['ausloesungen'], 14)

    def test_befohlene_drehung_und_nachlauf(self):
        self.assertEqual(self.rechnen(lambda x: 0.4 if 4.0 <= x < 6.0 else 0.0,
                                      befehl=lambda x: 0.4 if 3.9 <= x < 6.0 else 0.0), [])
        # Nachlauf bis 1,5 s nach dem letzten Befehl ≠ 0: noch befohlen
        self.assertEqual(self.rechnen(lambda x: 0.2 if 4.0 <= x < 7.5 else 0.0,
                                      befehl=lambda x: 0.2 if 3.9 <= x < 6.0 else 0.0), [])
        # Nachlauf über die Ruhezeit (2,0 s) hinaus: ohne Befehl
        spaet = self.rechnen(lambda x: 0.2 if 4.0 <= x < 9.0 else 0.0,
                             befehl=lambda x: 0.2 if 3.9 <= x < 6.0 else 0.0)
        self.assertEqual(len(spaet), 1)
        self.assertGreater(spaet[0]['beginn'], 7.9)

    def test_ohne_ausgang_des_fahrtors_zaehlt_jede_bewegung(self):
        b = self.rechnen(lambda x: 0.4 if 4.0 <= x < 6.0 else 0.0, mit_befehlen=False)
        self.assertEqual(len(b), 1)

    def test_rauschen_unter_dem_totband(self):
        self.assertEqual(self.rechnen(lambda x: 0.005 * math.sin(x), dauer=600.0), [])


class BisWiderlegtTest(unittest.TestCase):
    def proben(self, urteile, ab=0.0, takt=0.5):
        f = rm.Verlustfolge(2)
        return [{'t': ab + takt * i, 'urteil': u, 'verlust': f.probe(u)} for i, u in enumerate(urteile)]

    def test_zeit_bis_widerlegt_und_verlust(self):
        p = self.proben(['confirmed'] * 8 + ['occluded', 'refuted', 'refuted', 'refuted'])
        r = rm.bis_widerlegt({'beginn': 3.9, 'ausloesung': 4.1}, p)
        self.assertAlmostEqual(r['widerlegt_t'], 4.5)
        self.assertAlmostEqual(r['verlust_t'], 5.0)
        self.assertFalse(r['vorher'])

    def test_vor_der_ausloesung_und_schon_vorher(self):
        # Getragen (Odometrie sieht nichts), dann gedreht: widerlegt vor der Auslösung
        p = self.proben(['confirmed'] * 6 + ['refuted'] * 6)
        r = rm.bis_widerlegt({'beginn': 3.5, 'ausloesung': 4.6}, p)
        self.assertAlmostEqual(r['widerlegt_t'], 3.0)
        self.assertTrue(r['vorher'])
        self.assertAlmostEqual(r['verlust_t'], 3.5)
        # nie widerlegt bis zur nächsten Bewegung
        nie = rm.bis_widerlegt({'beginn': 1.0, 'ausloesung': 1.1}, self.proben(['confirmed'] * 10))
        self.assertIsNone(nie['widerlegt_t'])
        self.assertIsNone(nie['verlust_t'])

    def test_text(self):
        self.assertIn('0,4 s vor der Auslösung', rm._widerlegt_text(
            {'vorher': False, 'widerlegt_nach_s': -0.4, 'verlust_nach_s': 0.1,
             'widerlegt_wo': 'nach Fahrt 9'}, 'nachgerechnet'))
        self.assertIn('nie widerlegt', rm._widerlegt_text(
            {'vorher': False, 'widerlegt_nach_s': None, 'verlust_nach_s': None,
             'widerlegt_wo': None}, 'aufgezeichnet'))


class LagepruefungNachrechnungTest(unittest.TestCase):
    """pose_check offline wie der Lokalisierer, an einem erfundenen Raum."""

    @classmethod
    def setUpClass(cls):
        cls.b = rm.bausteine()
        cls.feld = raum()
        cls.karte = rm.Gitter(140, 140, 0.03, 0.0, 0.0, cls.feld.ravel())
        cls.scorer = cls.b.MapScorer(cls.karte.feld, 0.03, 0.0, 0.0)

    T0 = 100.0                    # Zeitstempel positiv, wie in einer Aufzeichnung

    def nachrechnen(self, versetzt_ab=None, amcl=True, amcl_fehler=0.0, mo_alter=-1.0,
                    luecke=None, laser=True, dauer=10.0, amcl_alt=None, mo_wechsel_ab=None,
                    mo_bis=None, odom_bis=None, mo_empfang=0.01):
        """Proben mit Zeiten relativ zu T0. ``mo_alter`` -1,0: map->odom wie AMCL 1 s
        vorausdatiert. ``amcl_alt``: statt der Posen alle 0,1 s nur eine, 30 s vor
        der Aufzeichnung gestempelt und bei T0 + amcl_alt empfangen (dauerhafte
        Nachricht, Standaufnahme K-6l). ``mo_wechsel_ab``: ab da map->odom 5 cm
        anders (ohne neue Pose). ``mo_bis``: map->odom nur bis dahin empfangen.
        ``odom_bis``: Odometrie nur bis dahin. ``mo_empfang``: map->odom so lange nach
        ihrer Zeit empfangen."""
        lage = (2.1, 2.1, 0.0)
        T0 = self.T0
        tf = rm.TfBaum()
        tf.statisch_setzen('base_link', 'laser_frame', 0.245, 0.0, math.pi / 2)
        odom_t = T0 + np.arange(0.0, dauer if odom_bis is None else odom_bis, 0.02)
        for t in odom_t:
            tf.dynamisch_dazu('odom', 'base_link', t, *lage)
        tf.fertig()
        zeiten = T0 + np.arange(0.0, dauer, 0.1)
        mo = [(t + mo_empfang, t - mo_alter,
               0.05 if mo_wechsel_ab is not None and t >= T0 + mo_wechsel_ab else 0.0, 0.0, 0.0)
              for t in zeiten if mo_bis is None or t < T0 + mo_bis]
        amcl_l = ([(t + 0.011, t, lage[0] + amcl_fehler, lage[1], lage[2]) for t in zeiten]
                  if amcl else [])
        if amcl_alt is not None:
            amcl_l = [(T0 + amcl_alt, T0 - 30.0, lage[0], lage[1], lage[2])]
        lp = rm.LagepruefungNachrechnung(
            self.b, self.karte, tf, mo, amcl_l, odom_t, np.zeros(len(odom_t)),
            {'laser_frame': (0.245, 0.0, math.pi / 2)} if laser else {}, scorer=self.scorer)
        for k in range(int(dauer * 10)):
            s = 0.05 + 0.1 * k
            if luecke and luecke[0] <= s < luecke[1]:
                continue
            x, y, g = lage
            if versetzt_ab is not None and s >= versetzt_ab:
                x, y = x + 0.45, y + 0.30
            a, r = strahlen_welt(self.feld, (x + 0.245, y, g + math.pi / 2))
            lp.scan(T0 + s + 0.02, T0 + s, 'laser_frame',
                    rm.scan_lokal(a[0], a[1] - a[0], r, 0.05, 25.0, bis_m=math.inf))
        return [dict(x, t=x['t'] - T0) for x in lp.fertig(T0 + dauer)]

    def test_richtige_lage_bestaetigt(self):
        p = self.nachrechnen()
        self.assertGreaterEqual(len(p), 18)
        self.assertEqual({x['urteil'] for x in p}, {'confirmed'})
        # AMCL-Posen in der Aufzeichnung: Odometrie zur Pose aus TF wie bisher
        self.assertFalse(any(x['amcl_vor_aufzeichnung'] for x in p))
        self.assertTrue(all(x['frei'] for x in p[1:]))       # zwei bestätigte geben frei
        self.assertFalse(p[0]['frei'])
        self.assertFalse(any(x['verlust'] or x['verloren'] for x in p))
        self.assertTrue(all(x['scan_t'] is not None and x['ms'] >= 0.0 for x in p))

    def test_versetzt_widerlegt_und_bleibt_verloren(self):
        p = self.nachrechnen(versetzt_ab=5.0)
        vor = [x for x in p if x['t'] < 5.0]
        nach = [x for x in p if x['t'] >= 5.6]
        self.assertTrue(all(x['urteil'] == 'confirmed' for x in vor))
        self.assertTrue(all(x['urteil'] == 'refuted' for x in nach))
        verlust = [x['t'] for x in p if x['verlust']]
        self.assertEqual(len(verlust), 1)
        self.assertLessEqual(verlust[0] - 5.0, 2 * rm.LP_TAKT_S + 0.1)
        erst = next(x for x in p if x['verloren'])
        self.assertEqual(erst['art'], 'refuted')
        self.assertTrue(all(x['verloren'] and not x['frei'] for x in p if x['t'] >= erst['t']))

    def test_alte_amcl_pose_im_stand_nicht_mehr_ausgesetzt(self):
        # Standaufnahme K-6l: eine einzige AMCL-Pose, älter als die Aufzeichnung.
        # Vorher 117 von 117 „Odometrie zum Stempel der AMCL-Pose fehlt“.
        p = self.nachrechnen(amcl_alt=0.0)
        self.assertGreaterEqual(len(p), 18)
        self.assertEqual({x['urteil'] for x in p}, {'confirmed'})
        self.assertTrue(all(x['amcl_vor_aufzeichnung'] for x in p))
        self.assertTrue(all(x['frei'] for x in p[1:]))
        self.assertTrue(all(x['amcl_t'] == self.T0 - 30.0 for x in p))
        # map->odom ändert sich ohne neue Pose: gehört nicht mehr zu ihr (wie der
        # Lokalisierer), danach ausgesetzt
        p = self.nachrechnen(amcl_alt=0.0, mo_wechsel_ab=5.0)
        vor = [x for x in p if x['t'] < 5.0]
        nach = [x for x in p if x['t'] >= 5.1]
        self.assertTrue(vor and all(x['urteil'] == 'confirmed' for x in vor))
        self.assertTrue(nach and all(x['urteil'] == 'skipped' for x in nach))
        self.assertEqual({x['grund'] for x in nach},
                         {'map->odom gehört nicht zur jüngsten AMCL-Pose'})
        # keine map->odom nach der Pose empfangen: weiter ausgesetzt (die alte
        # map->odom von vor der Pose gehört nicht sicher zu ihr)
        p = self.nachrechnen(amcl_alt=3.0, mo_bis=2.5, dauer=4.0)
        spaet = [x for x in p if x['t'] >= 3.0]
        self.assertTrue(spaet)
        self.assertEqual({x['grund'] for x in spaet},
                         {'Odometrie zum Stempel der AMCL-Pose fehlt'})
        self.assertFalse(any(x['amcl_vor_aufzeichnung'] for x in p))
        # Pose in der Aufzeichnung, ihr Stempel neuer als die Odometrie: wie der
        # Lokalisierer warten (nicht aus map->odom zurückrechnen)
        p = self.nachrechnen(odom_bis=5.0, dauer=8.0, mo_empfang=0.05)
        spaet = [x for x in p if x['t'] >= 5.6]
        self.assertTrue(spaet)
        self.assertEqual({x['grund'] for x in spaet},
                         {'Odometrie zum Stempel der AMCL-Pose fehlt'})
        self.assertFalse(any(x['amcl_vor_aufzeichnung'] for x in p))

    def test_ausgesetzt_mit_grund(self):
        for kwargs, grund in (({'amcl': False}, 'AMCL-Pose fehlt'),
                              ({'amcl_fehler': 0.05}, 'map->odom gehört nicht zur jüngsten AMCL-Pose'),
                              ({'mo_alter': 2.0}, 'map->odom-Zeitstempel ist unplausibel'),
                              ({'laser': False}, 'Laserlage nicht verfügbar')):
            p = self.nachrechnen(dauer=4.0, **kwargs)
            self.assertEqual({x['urteil'] for x in p}, {'skipped'}, kwargs)
            self.assertEqual({x['grund'] for x in p}, {grund}, kwargs)
            self.assertFalse(any(x['frei'] for x in p), kwargs)
            self.assertEqual(p[-1]['art'], 'stale', kwargs)

    def test_scanpause_ist_ausgesetzt_und_sperrt_nach_der_frist(self):
        p = self.nachrechnen(luecke=(4.0, 7.0))
        in_luecke = [x for x in p if 4.9 <= x['t'] < 7.0]
        self.assertTrue(all(x['urteil'] == 'skipped' for x in in_luecke))
        self.assertIn('Frischer normalisierter LiDAR-Scan fehlt', {x['grund'] for x in in_luecke})
        # Frist 2,0 s ohne gewertete Probe: gesperrt, aber nicht verloren
        spaet = [x for x in in_luecke if x['t'] > 6.1]
        self.assertTrue(spaet and all(not x['frei'] and x['art'] == 'stale' for x in spaet))
        self.assertFalse(any(x['verloren'] for x in p))
        self.assertTrue(p[-1]['frei'])


def _verknuepfen(a, b):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1],
            math.atan2(math.sin(a[2] + b[2]), math.cos(a[2] + b[2])))


def _umkehren(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (-(c * a[0] + s * a[1]), s * a[0] - c * a[1], -a[2])


class KnotenGegenNachrechnungTest(unittest.TestCase):
    """Befund 6 der Gegenprüfung: der Lokalisierer (seine echten Methoden, ohne
    rclpy.init) und die Nachrechnung an denselben gespielten Eingängen. Karte
    mit gedrehtem Ursprung, map->odom wie AMCL 1 s vorausdatiert, Odometrie
    teils dichter, teils gröber als die Scans (dann fehlt TF zum jüngsten Scan
    und der vorige gilt), eine Scanpause, eine Korrektur von AMCL, deren
    map->odom später kommt als die Pose, dann Versetzen. Je Takt gleiches
    Urteil, gleicher Weg, gleicher Scanstempel, gleicher Grund."""

    T0 = 100.0
    GIER_URSPRUNG = 0.3
    LAGE_GITTER = (2.1, 2.1, 0.0)        # base_link im Rahmen des Kartenfelds
    LASER = (0.245, 0.0, math.pi / 2)
    M1 = (0.4, -0.2, 0.25)               # map->odom vor und nach der Korrektur
    M2 = (0.45, -0.2, 0.25)

    @staticmethod
    def _ns(sekunden):
        return int(round(sekunden * 1e9))

    def _eingaenge(self):
        """Ereignisse (Empfang, Art, Daten) in der Zeit der Zeitstempel."""
        T0 = self.T0
        ursprung = (0.0, 0.0, self.GIER_URSPRUNG)
        lage = _verknuepfen(ursprung, self.LAGE_GITTER)          # base_link in map
        odom = _verknuepfen(_umkehren(self.M1), lage)            # konstant, steht
        ereignisse = []
        # Odometrie: bis 6 s alle 0,02 s, danach alle 0,1 s (gröber als die Scans)
        stempel = [k * 0.02 for k in range(300)] + [6.0 + k * 0.1 for k in range(61)]
        for s in stempel:
            ereignisse.append((T0 + s, 'odom', (T0 + s, odom)))
        # map->odom alle 0,1 s, 1,0 s vorausdatiert; M2 erst ab 5,6 s
        for k in range(121):
            t = T0 + 0.005 + 0.1 * k
            ereignisse.append((t, 'mo', (t + 1.0, self.M1 if t < T0 + 5.6 else self.M2)))
        # AMCL-Pose alle 0,5 s (Empfang 0,011 s nach dem Stempel); ab 5,0 s aus M2
        for k in range(24):
            s = T0 + 0.46 + 0.5 * k
            m = self.M1 if s < T0 + 5.0 else self.M2
            ereignisse.append((s + 0.011, 'amcl', (s, _verknuepfen(m, odom))))
        # Scans alle 0,1 s (Empfang 0,02 s nach dem Stempel); Pause 2,6 bis 3,1 s;
        # ab 9,0 s steht Amadeus 0,45/0,30 m woanders (versetzt, Odometrie still)
        for k in range(118):
            s = 0.05 + 0.1 * k
            if 2.6 <= s < 3.1:
                continue
            x, y, g = self.LAGE_GITTER
            if s >= 9.0:
                x, y = x + 0.45, y + 0.30
            a, r = strahlen_welt(raum(), (x + self.LASER[0], y, g + self.LASER[2]))
            r32 = np.asarray(r, dtype=np.float32)
            ereignisse.append((T0 + s + 0.02, 'scan', (T0 + s, a, r32)))
        ereignisse.sort(key=lambda e: e[0])
        return ereignisse

    def _karte(self):
        from nav_msgs.msg import OccupancyGrid
        feld = raum()
        m = OccupancyGrid()
        m.header.frame_id = 'map'
        m.info.width, m.info.height = feld.shape[1], feld.shape[0]
        m.info.resolution = 0.03
        m.info.origin.orientation.z = math.sin(self.GIER_URSPRUNG / 2)
        m.info.origin.orientation.w = math.cos(self.GIER_URSPRUNG / 2)
        m.data = [int(v) for v in feld.ravel()]
        return m

    def _tf(self, eltern, kind, stempel, lage):
        from geometry_msgs.msg import TransformStamped
        tr = TransformStamped()
        tr.header.frame_id, tr.child_frame_id = eltern, kind
        ns = self._ns(stempel)
        tr.header.stamp.sec, tr.header.stamp.nanosec = ns // 10 ** 9, ns % 10 ** 9
        tr.transform.translation.x, tr.transform.translation.y = lage[0], lage[1]
        tr.transform.rotation.z = math.sin(lage[2] / 2)
        tr.transform.rotation.w = math.cos(lage[2] / 2)
        return tr

    def _knoten(self, karte):
        from types import SimpleNamespace
        from robot_navigation import global_scan_localizer as gsl
        from tf2_ros import Buffer
        k = gsl.GlobalScanLocalizer.__new__(gsl.GlobalScanLocalizer)
        k._continuous_pose_check = True
        # KONZEPT 10.42 (Vorgabe aus)
        k._several_views, k._settle, k._contour = False, None, None
        k._scan_message = k._scan_received = k._previous_scan = None
        k._map_message = karte
        k._pose_check_scorer = k._pose_check_scorer_map = None
        k._target = ('f' * 64, 1, '1' * 32)
        k._accepted_payload = {'state': 'accepted'}
        k._scan_timeout = rm.LP_SCAN_ALTER_S
        k._minimum_score = rm.VOLLSCAN_GRENZEN['minimum_score']
        k._minimum_endpoint_ratio = rm.VOLLSCAN_GRENZEN['minimum_endpoint_ratio']
        k._minimum_scan_points = rm.VOLLSCAN_PUNKTE
        k._pose_check_tolerance = rm.LP_TOLERANZ_M
        k._pose_check_tolerance_yaw = math.radians(rm.LP_TOLERANZ_GRAD)
        k._pose_check_tf_timeout = rm.LP_TF_ALTER_S
        k._tf_buffer = Buffer()
        k._tf_buffer.set_transform_static(
            self._tf('base_link', 'laser_frame', 0.0, self.LASER), 'test')
        k._reset_pose_check()
        k.proben = []
        k._pose_check_publisher = SimpleNamespace(
            publish=lambda m: k.proben.append(json.loads(m.data)))
        return k, gsl

    def _nachrechnung(self, karte_msg, ereignisse, ende):
        """Die Nachrechnung an den Ereignissen (nur, was die Aufzeichnung hätte)."""
        b = rm.bausteine()
        tf = rm.TfBaum()
        tf.statisch_setzen('base_link', 'laser_frame', *self.LASER)
        odom_t = []
        for _, art, daten in ereignisse:
            if art == 'odom':
                tf.dynamisch_dazu('odom', 'base_link', daten[0], *daten[1])
                odom_t.append(daten[0])
        tf.fertig()
        mo = [(t, d[0]) + tuple(d[1]) for t, art, d in ereignisse if art == 'mo']
        amcl = [(t, d[0]) + tuple(d[1]) for t, art, d in ereignisse if art == 'amcl']
        lp = rm.LagepruefungNachrechnung(
            b, rm.Gitter.aus_nachricht(karte_msg), tf, mo, amcl, np.asarray(odom_t),
            np.zeros(len(odom_t)), {'laser_frame': self.LASER})
        self.assertAlmostEqual(lp.scorer.origin_yaw, self.GIER_URSPRUNG)
        for t, art, (ts, a, r) in (e for e in ereignisse if e[1] == 'scan'):
            lp.scan(t, ts, 'laser_frame', rm.scan_lokal(a[0], a[1] - a[0], r.astype(np.float64),
                                                        0.05, 25.0, bis_m=math.inf))
        return lp.fertig(ende)

    def _lokalisierer(self, karte_msg, ereignisse, takte):
        """Der Lokalisierer an denselben Ereignissen, je Takt dieselbe Sicht."""
        from types import SimpleNamespace
        from unittest import mock
        from geometry_msgs.msg import PoseWithCovarianceStamped
        from sensor_msgs.msg import LaserScan
        knoten, gsl = self._knoten(karte_msg)
        uhr = {'jetzt': 0.0}
        zeit = SimpleNamespace(monotonic=lambda: uhr['jetzt'], time=lambda: 0.0)
        knoten.get_clock = lambda: SimpleNamespace(
            now=lambda: SimpleNamespace(nanoseconds=self._ns(uhr['jetzt'])))
        i = 0
        with mock.patch.object(gsl, 'time', zeit):
            for takt in takte:
                # sichtbar ist, was bis zum Takt empfangen wurde (wie in der Nachrechnung)
                while i < len(ereignisse) and not takt < ereignisse[i][0]:
                    t, art, daten = ereignisse[i]
                    uhr['jetzt'] = t
                    if art == 'odom':
                        knoten._tf_buffer.set_transform(
                            self._tf('odom', 'base_link', *daten), 'test')
                    elif art == 'mo':
                        knoten._tf_buffer.set_transform(self._tf('map', 'odom', *daten), 'test')
                    elif art == 'amcl':
                        m = PoseWithCovarianceStamped()
                        m.header.frame_id = 'map'
                        ns = self._ns(daten[0])
                        m.header.stamp.sec, m.header.stamp.nanosec = ns // 10 ** 9, ns % 10 ** 9
                        m.pose.pose.position.x, m.pose.pose.position.y = daten[1][:2]
                        m.pose.pose.orientation.z = math.sin(daten[1][2] / 2)
                        m.pose.pose.orientation.w = math.cos(daten[1][2] / 2)
                        knoten._on_amcl_pose(m)
                    else:
                        ts, a, r = daten
                        m = LaserScan()
                        m.header.frame_id = 'laser_frame'
                        ns = self._ns(ts)
                        m.header.stamp.sec, m.header.stamp.nanosec = ns // 10 ** 9, ns % 10 ** 9
                        m.angle_min, m.angle_increment = float(a[0]), float(a[1] - a[0])
                        m.range_min, m.range_max = 0.05, 25.0
                        m.ranges = r.tolist()
                        knoten._on_scan(m)
                    i += 1
                uhr['jetzt'] = takt
                knoten._pose_check_tick()
        return knoten.proben

    @staticmethod
    def _ascii(text):
        return (text.replace('ü', 'ue').replace('ö', 'oe').replace('ä', 'ae')
                .replace('ß', 'ss'))

    def _vergleichen(self, knoten_proben, nachgerechnet):
        """Je Takt gleiches Urteil, gleicher Scanstempel, gleicher Grund; Rückgabe:
        die gesehenen Urteile und Gründe."""
        self.assertEqual(len(knoten_proben), len(nachgerechnet))
        gesehen = set()
        for k, p in zip(knoten_proben, nachgerechnet):
            wo = round(p['t'] - self.T0, 2)
            self.assertEqual(k['verdict'], p['urteil'], (wo, k.get('reason'), p['grund']))
            stempel = k.get('scan_stamp')
            if p['scan_t'] is None:
                self.assertIsNone(stempel, wo)
            else:
                self.assertAlmostEqual(stempel['sec'] + stempel['nanosec'] * 1e-9,
                                       p['scan_t'], places=6, msg=wo)
            if p['urteil'] == 'skipped':
                self.assertTrue(k['reason'].startswith(self._ascii(p['grund'])),
                                (wo, k['reason'], p['grund']))
                gesehen.add(self._ascii(p['grund']))
            else:
                self.assertEqual(k['path'], p['weg'], wo)
                self.assertEqual(k['reason'], p['grund'], wo)
                gesehen.add(p['urteil'])
        return gesehen

    def test_gleiche_urteile_an_denselben_eingaengen(self):
        karte_msg = self._karte()
        ereignisse = self._eingaenge()
        ende = self.T0 + 11.9
        nachgerechnet = self._nachrechnung(karte_msg, ereignisse, ende)
        # Bei Bewegung und AMCL-Posen in der Aufzeichnung rechnet die Nachrechnung
        # die Odometrie zur Pose nie aus map->odom zurück (Ergebnis wie vorher).
        self.assertFalse(any(p['amcl_vor_aufzeichnung'] for p in nachgerechnet))
        takte = [p['t'] for p in nachgerechnet]
        # --- Lokalisierer an denselben Eingängen, je Takt dieselbe Sicht -----
        knoten_proben = self._lokalisierer(karte_msg, ereignisse, takte)
        gesehen = self._vergleichen(knoten_proben, nachgerechnet)
        # Der Ablauf hat die Fälle des Befunds wirklich durchlaufen.
        for fall in ('confirmed', 'refuted', 'Kein neuer Scan seit der letzten Pruefung',
                     'map->odom gehoert nicht zur juengsten AMCL-Pose'):
            self.assertIn(fall, gesehen)
        neuester = {}
        for _, art, d in ereignisse:
            if art == 'scan':
                neuester[d[0]] = d[0]
        vorige = [p for p in nachgerechnet if p['scan_t'] is not None
                  and any(p['scan_t'] < s <= p['t'] - 0.02 + 1e-9 for s in neuester)]
        self.assertTrue(vorige, 'kein Takt mit dem vorigen Scan')


    def _stand_eingaenge(self, beginn_s):
        """Standaufnahme: Amadeus steht; AMCL sandte seine einzige Pose bei 0,46 s,
        lange vor der Aufzeichnung (ab ``beginn_s``), die sie nur als dauerhafte
        Nachricht beim Abonnieren bekommt; ab 8 s ändert sich map->odom ohne neue
        Pose (M2). Rückgabe: (alles, was der Lokalisierer empfing; was die
        Aufzeichnung hat)."""
        T0 = self.T0
        lage = _verknuepfen((0.0, 0.0, self.GIER_URSPRUNG), self.LAGE_GITTER)
        odom = _verknuepfen(_umkehren(self.M1), lage)            # konstant, steht
        alle = [(T0 + k * 0.02, 'odom', (T0 + k * 0.02, odom)) for k in range(600)]
        for k in range(121):
            t = T0 + 0.005 + 0.1 * k
            alle.append((t, 'mo', (t + 1.0, self.M1 if t < T0 + 8.0 else self.M2)))
        amcl = (T0 + 0.46, _verknuepfen(self.M1, odom))
        alle.append((T0 + 0.471, 'amcl', amcl))
        x, y, g = self.LAGE_GITTER
        a, r = strahlen_welt(raum(), (x + self.LASER[0], y, g + self.LASER[2]))
        r32 = np.asarray(r, dtype=np.float32)
        for k in range(118):
            s = 0.05 + 0.1 * k
            alle.append((T0 + s + 0.02, 'scan', (T0 + s, a, r32)))
        alle.sort(key=lambda e: e[0])
        beginn = T0 + beginn_s
        aufz = [e for e in alle if e[0] >= beginn and e[1] != 'amcl']
        aufz.append((beginn, 'amcl', amcl))
        aufz.sort(key=lambda e: e[0])
        return alle, aufz

    def test_amcl_pose_vor_der_aufzeichnung(self):
        """K-6l: Im Stand setzte die Nachrechnung aus („Odometrie zum Stempel der
        AMCL-Pose fehlt“), der Lokalisierer nicht (er löste die Odometrie beim
        Empfang der Pose auf). Jetzt je Takt dasselbe Urteil wie er, auch nach
        einem Wechsel von map->odom ohne neue Pose."""
        karte_msg = self._karte()
        alle, aufz = self._stand_eingaenge(3.0)
        nachgerechnet = self._nachrechnung(karte_msg, aufz, self.T0 + 11.9)
        takte = [p['t'] for p in nachgerechnet]
        self.assertGreater(len(takte), 15)
        gesehen = self._vergleichen(self._lokalisierer(karte_msg, alle, takte), nachgerechnet)
        self.assertIn('confirmed', gesehen)
        self.assertIn('map->odom gehoert nicht zur juengsten AMCL-Pose', gesehen)
        self.assertNotIn('Odometrie zum Stempel der AMCL-Pose fehlt', gesehen)
        vor = [p for p in nachgerechnet if p['t'] < self.T0 + 8.0]
        self.assertTrue(vor and all(p['urteil'] == 'confirmed' and p['amcl_vor_aufzeichnung']
                                    for p in vor))

class LagepruefungAbschnittTest(unittest.TestCase):
    def proben(self):
        aus = []
        f = rm.Verlustfolge(2)
        for i, u in enumerate(['confirmed'] * 4 + ['refuted'] * 3 + ['skipped']):
            v = f.probe(u)
            aus.append({'t': 10.0 + 0.5 * i, 'urteil': u, 'weg': 'direct' if u == 'confirmed' else None,
                        'grund': ('Nur 123 Treffer gegen 45 verdeckte Strahlen' if u == 'refuted'
                                  else 'Frischer normalisierter LiDAR-Scan fehlt' if u == 'skipped'
                                  else ''),
                        'art': 'confirmed' if i < 5 else 'refuted', 'frei': i < 5,
                        'verloren': i >= 5, 'verlust': v, 'in_verlust': f.gemeldet})
        return aus

    def test_zustaende_und_text(self):
        lp = rm.lagepruefung_abschnitt(self.proben(), 10.0, 20.0)
        self.assertEqual(lp['proben'], 8)
        self.assertEqual(lp['urteile'], {'confirmed': 4, 'supported': 0, 'occluded': 0,
                                         'refuted': 3, 'skipped': 1})
        self.assertEqual((lp['direkt'], lp['frei']), (4, 5))
        self.assertEqual(lp['verlust_nach_s'], [2.5])
        self.assertAlmostEqual(lp['verloren_ab_s'], 2.5)
        self.assertEqual(lp['gruende_widerlegt'], [('Nur # Treffer gegen # verdeckte Strahlen', 3)])
        text = rm.lagepruefung_zeilen(lp)[0]
        self.assertIn('8 Proben: bestätigt 4, gestützt 0, nicht prüfbar 0, widerlegt 3, ausgesetzt 1', text)
        self.assertIn('Verlust (zweimal widerlegt in Folge) nach 2,5 s', text)
        self.assertIn('3× Nur # Treffer gegen # verdeckte Strahlen', text)

    def test_abschnitt_nach_dem_verlust(self):
        lp = rm.lagepruefung_abschnitt(self.proben(), 13.2, 20.0)
        self.assertTrue(lp['verloren_vorher'])
        self.assertTrue(lp['verlust_laeuft'])
        self.assertEqual(lp['verlust_nach_s'], [])
        text = rm.lagepruefung_zeilen(lp)[0]
        self.assertIn('schon vorher verloren', text)
        self.assertIn('Verlust schon vorher, die Folge widerlegter Proben läuft weiter', text)
        self.assertIsNone(rm.lagepruefung_abschnitt(self.proben(), 30.0, 40.0))


class AufgezeichneteLagepruefungTest(unittest.TestCase):
    def roh(self):
        def probe(n, urteil, ok=True, sekunde=100):
            return json.dumps({'schema_version': 1, 'ok': ok, 'sequence': n, 'verdict': urteil,
                               'path': 'direct', 'reason': 'Nur 12 Punkte', 'compute_ms': 4.0 * n,
                               'scan_stamp': {'sec': sekunde, 'nanosec': 500_000_000},
                               'pose': {'x_m': 7.654321, 'y_m': 6.54321, 'yaw_rad': 0.1},
                               'best': {'x_m': 7.654321, 'y_m': 6.54321, 'yaw_rad': 0.1}})
        return [(1.0, probe(1, 'confirmed', sekunde=100)), (1.5, probe(2, 'refuted', sekunde=101)),
                (2.0, probe(3, 'refuted', sekunde=102)), (2.5, probe(4, 'skipped', ok=False)),
                (3.0, 'kein JSON'), (3.5, probe(5, 'seltsam', sekunde=103))]

    def test_liest_keine_lagen(self):
        a = rm.aufgezeichnete_lagepruefung(self.roh())
        self.assertEqual([x['urteil'] for x in a],
                         ['confirmed', 'refuted', 'refuted', 'skipped', 'unbekannt'])
        self.assertEqual([x['verlust'] for x in a], [False, False, True, False, False])
        self.assertNotIn('7.654', json.dumps(a))
        self.assertEqual(a[0]['grund'], 'Nur # Punkte')
        self.assertAlmostEqual(a[1]['scan_t'], 101.5)

    def test_vergleich_an_denselben_scans(self):
        a = rm.aufgezeichnete_lagepruefung(self.roh())
        nach = [{'scan_t': 100.5, 'urteil': 'confirmed'}, {'scan_t': 101.5, 'urteil': 'refuted'},
                {'scan_t': 102.5, 'urteil': 'confirmed'}, {'scan_t': 109.5, 'urteil': 'refuted'}]
        s = rm.aufgezeichnet_abschnitt(a, nach, 0.0, 10.0)
        self.assertEqual((s['proben'], s['gemeinsam'], s['gleich']), (5, 3, 2))
        self.assertEqual(s['urteile']['unbekannt'], 1)
        self.assertEqual(s['verlust_nach_s'], [2.0])
        self.assertAlmostEqual(s['ms_max'], 20.0)
        text = rm.lagepruefung_zeilen(None, s)[0]
        self.assertIn('gleiches Urteil wie nachgerechnet bei 67 % von 3 gemeinsamen Scans', text)
        self.assertIn('unbekannt 1', text)
        self.assertNotIn('7,65', text)


class VollscanBeideScansTest(unittest.TestCase):
    """K-6k: Die Suche zeigte nur den letzten Scan; der Freiraum galt der geglaubten Lage."""

    V = {'scans': 2, 'einig': True, 'eindeutig': False, 'wertung': 0.93, 'treffer': 0.95,
         'bestenabstand': 1.31, 'abstand_m': 0.54, 'winkel_grad': 2.0, 'freiraum_m': 0.30,
         'freiraum_treffer_m': 0.80,
         'je_scan': [{'wertung': 0.84, 'treffer': 0.80, 'bestenabstand': 1.02, 'bestanden': False},
                     {'wertung': 0.93, 'treffer': 0.95, 'bestenabstand': 1.31, 'bestanden': True}]}

    def test_werte_beider_scans(self):
        text = rm.vollscan_text(self.V)
        self.assertIn('Scan 1 (2 s früher): Wertung 0,84, Wandtrefferquote 80 %, Bestenabstand 1,02 '
                      '– NICHT bestanden', text)
        self.assertIn('Scan 2 (zuletzt): Wertung 0,93, Wandtrefferquote 95 %, Bestenabstand 1,31 '
                      '– bestanden', text)

    def test_freiraum_an_geglaubter_lage_und_am_treffer(self):
        text = rm.vollscan_text(self.V)
        self.assertIn('Freiraum der Karte an der geglaubten Lage 30 cm (unter 40 cm: Die Suche lässt '
                      'diese Stelle nicht zu – steht Amadeus wirklich dort', text)
        self.assertIn('am besten Kandidaten 80 cm', text)
        self.assertNotIn('auch ohne Versetzen', text)
        eindeutig = rm.vollscan_text(dict(self.V, eindeutig=True, freiraum_m=0.90))
        self.assertIn('an der geglaubten Lage 90 cm, am Treffer 80 cm', eindeutig)


class LokalisierungUmgerechnetTest(unittest.TestCase):
    """K-6k: Sprünge von map->odom wachsen mit dem Abstand vom Ursprung der Odometrie."""

    def test_reine_gierkorrektur_weit_vom_ursprung(self):
        # Amadeus 10 m vom Ursprung der Odometrie; AMCL dreht 0,5° um Amadeus
        ob = np.array([10.0, 0.0, 0.0])
        d = math.radians(0.5)
        neu_x, neu_y = 10.0 - (math.cos(d) * 10.0), -(math.sin(d) * 10.0)
        t = np.array([0.0, 1.0])
        L = rm.lok_spruenge(t, np.array([0.0, neu_x]), np.array([0.0, neu_y]), np.array([0.0, d]),
                            basis=np.vstack([ob, ob]))
        self.assertEqual(L['spruenge'], 1)                       # map->odom: 8,7 cm
        self.assertGreater(L['max_m'], 0.08)
        self.assertEqual(L['lage_spruenge'], 0)                  # Amadeus selbst: 0 cm, 0,5°
        self.assertLess(L['lage_max_m'], 1e-6)
        self.assertEqual(L['lage_zeiten'], [])
        # ohne Odometrie bleibt es bei map->odom (Schlüssel wie bisher)
        self.assertNotIn('lage_spruenge', rm.lok_spruenge(t, np.zeros(2), np.zeros(2), np.zeros(2)))

    def test_verschiebung_zaehlt_auch_umgerechnet(self):
        t = np.arange(3.0)
        ob = np.tile([2.0, 1.0, 0.3], (3, 1))
        L = rm.lok_spruenge(t, np.array([0.0, 0.0, 0.05]), np.zeros(3), np.zeros(3), basis=ob,
                            fenster=(0.5, 2.5))
        self.assertEqual((L['spruenge'], L['lage_spruenge']), (1, 1))
        self.assertAlmostEqual(L['lage_max_m'], 0.05, places=6)


class BahnOhneEigenenWegTest(unittest.TestCase):
    def test_kein_eigener_weg(self):
        self.assertEqual(rm.bahn_zeilen({'kein_eigener_weg': True}),
                         ['  Bahn und Ziel: kein eigener Weg in dieser Fahrt (der Weg einer früheren '
                          'Fahrt zählt nicht; Abstände zum Weg und zum Ziel nicht berechnet)'])

    def test_anfang_ohne_eigenen_weg(self):
        b = BahnTest().kreisen()
        b['ohne_weg_s'] = 2.1
        self.assertIn('die ersten 2,1 s der Fahrt ohne eigenen Weg zählen nicht', rm.bahn_zeilen(b)[0])
        b['ohne_weg_s'] = 0.05
        self.assertNotIn('ohne eigenen Weg', rm.bahn_zeilen(b)[0])


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class WiederfindenGutTest(unittest.TestCase):
    """Gute Fahrt mit AMCL-Posen: Die Lageprüfung bestätigt, nichts löst aus."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            VERSATZ = 0.0
            STRAHLEN = 1080
            REICHWEITE = 6.0
            AMCL_LAGEN = True
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz')
        cls.text = rm.bericht_text(cls.e)

    def test_stand_im_kopf(self):
        self.assertTrue(self.text.splitlines()[0].endswith(
            ', Stand der Auswertung raumfahrt_messung 11'))

    def test_bestaetigt_ohne_verlust(self):
        w = self.e['wiederfinden']
        self.assertIsNone(w['fehlt'])
        self.assertEqual(w['quelle'], 'Quelltext dieses Stands')
        self.assertGreaterEqual(w['proben'], 55)
        self.assertGreaterEqual(w['urteile']['confirmed'], w['proben'] - 2)
        self.assertEqual(w['urteile']['refuted'], 0)
        f = self.e['fahrten'][0]
        self.assertEqual(f['lagepruefung']['verlust_nach_s'], [])
        self.assertGreaterEqual(f['lagepruefung']['frei'], f['lagepruefung']['proben'] - 1)
        self.assertFalse(f['lagepruefung']['verloren_vorher'])
        self.assertEqual(self.e['fehler_auswertung_4'], [])

    def test_fehlalarme_und_bewegung(self):
        w = self.e['wiederfinden']
        self.assertEqual(w['bewegungen'], [])
        f, p = self.e['fahrten'][0], self.e['pausen'][0]
        self.assertEqual((f['ohne_befehl_regel'], p['ohne_befehl_regel']), ([], []))
        self.assertTrue(f['ohne_anlass'] and p['ohne_anlass'])
        self.assertEqual(w['gute'], {'fahrten': 1, 'fahrten_alle': 1, 'fahrten_mit_verlust': 0,
                                     'verluste_fahrten': 0, 'widerlegt_fahrten': 0, 'pausen': 1,
                                     'pausen_mit_verlust': 0, 'verluste_pausen': 0})
        self.assertIn('Fahrten ohne Anlass (vor der Fahrt keine Bewegung ohne Befehl zwischen den '
                      'Fahrten): 1 von 1; darin Verlust in 0 Fahrt(en)', self.text)
        self.assertIn('nicht aufgezeichnet: Sie sendet nur mit wiederfinden ab beobachten', self.text)
        self.assertIn('Bewegung ohne Befehl (Regel des Pakets Wiederfinden, aus /odom und '
                      '/cmd_vel_nav nachgerechnet): keine Auslösung', self.text)
        self.assertNotIn('FEHLT', self.text)

    def test_abschaltbar(self):
        e = rm.auswerten(self.tmp / 'aufz', vollscan=False, lagepruefung=False)
        self.assertEqual(e['wiederfinden']['fehlt'], 'abgeschaltet')
        self.assertNotIn('lagepruefung', e['fahrten'][0])
        self.assertIn('Lageprüfung nicht nachgerechnet (abgeschaltet)', rm.bericht_text(e))
        r = subprocess.run([sys.executable, str(Path(rm.__file__)), 'auswerten', str(self.tmp / 'aufz'),
                            '--ohne-lagepruefung', '--ohne-vollscan'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Lageprüfung nicht nachgerechnet (abgeschaltet)', r.stdout)


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class StandaufnahmeAlteAmclPoseTest(unittest.TestCase):
    """Standaufnahme wie K-6l: Amadeus steht 30 s, die einzige AMCL-Pose kam vor
    der Aufzeichnung (dauerhafte Nachricht beim Abonnieren). Vorher setzte die
    Nachrechnung jede Probe aus („Odometrie zum Stempel der AMCL-Pose fehlt“);
    ab 22 s ändert sich map->odom ohne neue Pose (dann wie der Lokalisierer
    ausgesetzt)."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            VERSATZ = 0.0
            STRAHLEN = 1080
            REICHWEITE = 6.0
            AMCL_ALT = 0.0
            EREIGNISSE = []

            @staticmethod
            def lage_echt(t):
                return 2.1, 2.1, 0.0

            @staticmethod
            def geschw(t):
                return 0.0, 0.0
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz', vollscan=False)
        cls.text = rm.bericht_text(cls.e)

    def test_nicht_mehr_ausgesetzt(self):
        w = self.e['wiederfinden']
        self.assertIsNone(w['fehlt'])
        self.assertGreaterEqual(w['proben'], 55)
        # bis 22 s bestätigt (rund 42 Takte), danach gehört map->odom nicht mehr dazu
        self.assertGreaterEqual(w['urteile']['confirmed'], 40)
        self.assertEqual(w['urteile']['refuted'], 0)
        gruende = dict(w['gruende_ausgesetzt'])
        self.assertNotIn('Odometrie zum Stempel der AMCL-Pose fehlt', gruende)
        self.assertGreaterEqual(gruende.get('map->odom gehört nicht zur jüngsten AMCL-Pose', 0), 10)
        self.assertEqual(w['amcl_vor_aufzeichnung'], w['proben'])
        self.assertEqual(w['amcl_vor_aufzeichnung_gewertet'], w['urteile']['confirmed'])
        self.assertIn('Odometrie zum Stempel der AMCL-Pose aus map->odom zurückgerechnet (Pose '
                      'älter als die Aufzeichnung; der Lokalisierer hat sie beim Empfang '
                      f"aufgelöst): {w['proben']} Proben, davon gewertet "
                      f"{w['urteile']['confirmed']}", self.text)


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class WiederfindenVersetztTest(unittest.TestCase):
    """Wie K-6j: in der Pause von Hand gedreht und versetzt (die Odometrie sieht nur
    die Drehung), die Lageprüfung des Lokalisierers lief mit; zwei NOT-AUS."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            VERSATZ = 0.0
            STRAHLEN = 1080
            REICHWEITE = 6.0
            AMCL_LAGEN = True
            VERSETZT = (4.0, 0.45, 0.30)
            HAND = (4.0, 6.0, 0.4)
            HAND_IN_ODOM = True
            LAGEPRUEFUNG_AUFGEZEICHNET = True
            ZUSATZ_LOG = ((3.0, 30, 'mission_manager', 'NOT-AUS: Raumfahrt wird beendet.'),
                          (25.0, 30, 'mission_manager', 'NOT-AUS: Raumfahrt wird beendet.'))
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz')
        cls.text = rm.bericht_text(cls.e)

    def test_bewegung_ohne_befehl_mit_zeitpunkt(self):
        b = self.e['wiederfinden']['bewegungen']
        self.assertEqual(len(b), 1)
        self.assertEqual((b[0]['wo'], b[0]['in_fahrt']), ('vor Fahrt 1', False))
        self.assertAlmostEqual(b[0]['nach_s'], 4.0, delta=0.2)
        self.assertGreater(b[0]['drehung_grad'], 40.0)
        self.assertEqual(b[0]['weg_m'], 0.0)
        p = self.e['pausen'][0]
        self.assertEqual(len(p['ohne_befehl_regel']), 1)
        self.assertAlmostEqual(p['ohne_befehl_regel'][0]['beginn_s'], 4.0, delta=0.2)
        self.assertAlmostEqual(p['ohne_befehl']['ab_s'], 4.0, delta=0.2)
        self.assertIn('Bewegung ohne Befehl (Regel des Pakets Wiederfinden, aus /odom und '
                      '/cmd_vel_nav nachgerechnet): ab 4,0 s der Pause', self.text)

    def test_zeit_bis_widerlegt(self):
        b = self.e['wiederfinden']['bewegungen'][0]
        n = b['nachgerechnet']
        self.assertFalse(n['vorher'])
        self.assertEqual(n['widerlegt_wo'], 'vor Fahrt 1')
        self.assertGreaterEqual(n['widerlegt_nach_s'], -2 * rm.LP_TAKT_S)
        self.assertLessEqual(n['widerlegt_nach_s'], 2 * rm.LP_TAKT_S)
        self.assertLessEqual(n['verlust_nach_s'], n['widerlegt_nach_s'] + 2 * rm.LP_TAKT_S + 0.01)
        # aufgezeichnet: widerlegt ab der Probe bei 5,0 s (aufgezeichnetes_urteil), alle 0,5 s
        a = b['aufgezeichnet']
        self.assertGreater(a['widerlegt_nach_s'], 0.3)
        self.assertLess(a['widerlegt_nach_s'], 1.5)
        self.assertAlmostEqual(a['verlust_nach_s'], a['widerlegt_nach_s'] + 0.5, delta=0.01)
        self.assertIn('Verlust (zweimal widerlegt)', self.text)

    def test_zustaende_nach_dem_versetzen(self):
        p = self.e['pausen'][0]['lagepruefung']
        self.assertEqual(len(p['verlust_nach_s']), 1)
        self.assertAlmostEqual(p['verlust_nach_s'][0], 4.5, delta=0.6)
        f = self.e['fahrten'][0]
        self.assertTrue(f['lagepruefung']['verloren_vorher'])
        self.assertEqual(f['lagepruefung']['urteile']['refuted'], f['lagepruefung']['proben'])
        self.assertEqual(f['lagepruefung']['frei'], 0)
        self.assertFalse(f['ohne_anlass'])
        self.assertEqual(self.e['wiederfinden']['gute']['fahrten'], 0)
        self.assertIn('Halteregel des Wächters schon vorher verloren', self.text)

    def test_aufgezeichnete_lagepruefung_ohne_lagen(self):
        a = self.e['wiederfinden']['aufgezeichnet']
        self.assertEqual(a['proben'], 58)
        self.assertEqual(a['urteile']['skipped'], 1)
        self.assertGreater(a['gemeinsam'], 0)
        self.assertGreaterEqual(a['gleich'] / a['gemeinsam'], 0.8)
        self.assertAlmostEqual(a['ms_max'], 80.0)
        self.assertIn('Lageprüfung des Lokalisierers aufgezeichnet: 58 Proben', self.text)
        self.assertNotIn('FEHLT', self.text)
        for zahl in ('7.65', '7,65', '6.54', '6,54'):
            self.assertNotIn(zahl, self.text)
        self.assertNotIn('7.654', json.dumps(self.e, default=float))

    def test_notaus_der_fahrt_zugeordnet(self):
        n = self.e['notaus']
        self.assertEqual([x['wo'] for x in n], ['vor Fahrt 1', 'in Fahrt 1'])
        self.assertIsNone(n[0]['nach_fahrtbeginn_s'])
        self.assertAlmostEqual(n[1]['nach_fahrtbeginn_s'], 15.0, delta=0.1)
        self.assertEqual(self.e['fahrten'][0]['notaus'], 1)
        self.assertIn('NOT-AUS im Log: 2 Zeile(n)', self.text)
        self.assertIn('(in Fahrt 1, 15,0 s nach ihrem Start): NOT-AUS: Raumfahrt wird beendet.',
                      self.text)
        self.assertIn('Halte des Kollisionsmonitors 0, NOT-AUS 1', self.text)
        w = [x for x in self.e['warnungen'] if 'NOT-AUS' in x['text']][0]
        self.assertEqual((w['anzahl'], w['in_fahrten'], w['wo']), (2, 1, 'vor Fahrt 1, in Fahrt 1'))
        self.assertIn('NOT-AUS: Raumfahrt wird beendet. (vor Fahrt 1, in Fahrt 1)', self.text)

    def test_vollscan_beide_scans_und_freiraum_am_treffer(self):
        v = self.e['pausen'][0]['vollscan']
        if v.get('fehlt'):
            self.skipTest('robot_navigation nicht geladen: ' + v['fehlt'])
        self.assertEqual(len(v['je_scan']), 2)
        self.assertGreater(v['freiraum_treffer_m'], rm.VOLLSCAN_FREIRAUM_M)
        self.assertIn('Scan 1 (2 s früher): Wertung', self.text)
        self.assertRegex(self.text, r'Freiraum der Karte an der geglaubten Lage \d+ cm, am '
                                    r'(Treffer|besten Kandidaten) \d+ cm')


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class MehrereFahrtenTest(unittest.TestCase):
    """Drei Fahrten: die zweite bekommt ihren Weg erst nach 1,6 s, die dritte keinen
    (K-6k: Bahn und Ziel rechneten dann mit dem Weg der vorigen Fahrt). NOT-AUS
    0,2 s nach dem Ende der ersten Fahrt gehört noch zu ihr."""

    @classmethod
    def setUpClass(cls):
        class Bau(DurchlaufTest):
            EREIGNISSE = ((10.0, 'Raumfahrt', 'IDLE', 'RUNNING'),
                          (14.0, 'Raumfahrt', 'RUNNING', 'FAILURE'),
                          (14.5, 'Raumfahrt', 'IDLE', 'RUNNING'),
                          (22.0, 'Raumfahrt', 'RUNNING', 'SUCCESS'),
                          (22.5, 'Raumfahrt', 'IDLE', 'RUNNING'),
                          (29.0, 'Raumfahrt', 'RUNNING', 'SUCCESS'))
            WEGE = ((10.1, 'ost'), (16.1, 'nord'))
            ZUSATZ_LOG = ((14.2, 30, 'mission_manager', 'NOT-AUS: Raumfahrt wird beendet.'),)
        cls.tmp = Path(tempfile.mkdtemp())
        Bau.bauen(cls.tmp / 'aufz')
        cls.e = rm.auswerten(cls.tmp / 'aufz', vollscan=False)
        cls.text = rm.bericht_text(cls.e)

    def test_bahn_nur_mit_eigenem_weg(self):
        f1, f2, f3 = self.e['fahrten']
        self.assertNotIn('kein_eigener_weg', f1['bahn'] or {})
        self.assertAlmostEqual(f2['bahn']['ohne_weg_s'], 1.6, delta=0.05)
        self.assertEqual(f3['bahn'], {'kein_eigener_weg': True})
        self.assertIn('Bahn und Ziel: kein eigener Weg in dieser Fahrt', self.text)
        self.assertIn('die ersten 1,6 s der Fahrt ohne eigenen Weg zählen nicht', self.text)

    def test_notaus_kurz_nach_dem_ende(self):
        self.assertEqual([x['wo'] for x in self.e['notaus']], ['in Fahrt 1'])
        self.assertEqual([f['notaus'] for f in self.e['fahrten']], [1, 0, 0])


if __name__ == '__main__':
    unittest.main()

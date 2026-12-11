"""Tests für tools/kartierung/raumfahrt_messung.py (K-6f, Messung des Drehens).

Reine Rechnung ohne ROS; der Durchlauf mit einer gebauten Aufzeichnung läuft
nur, wenn rosbag2_py und die Nachrichtentypen vorhanden sind.
"""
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

    def test_themen_ohne_fahrbefehle_und_aktionen(self):
        """raumfahrt_pruefen.py: Empfänger von /cmd_vel* und Kunden einer Aktion."""
        for t in rm.THEMEN:
            self.assertFalse(t.startswith('/cmd_vel'), t)
            self.assertNotIn('/_action/', t)
        self.assertEqual(set(rm.THEMEN), set(rm.QOS))
        import raumfahrt_pruefen as rp
        self.assertTrue(rp.ist_beobachter(rm.KNOTEN_NAME))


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
    def strahlen(cls, welt, lage, n=360):
        a = np.linspace(-math.pi, math.pi, n, endpoint=False)
        r = np.full(n, np.inf)
        rr = np.arange(0.05, 2.6, 0.01)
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
                 '/lookahead_point': 'geometry_msgs/msg/PointStamped',
                 '/rosout': 'rcl_interfaces/msg/Log'}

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
        for k in range(0, 1500):
            t = T0 + k * 0.02
            x, y, g = cls.lage_echt(t - T0)
            g = g * cls.SKALA                    # Odometrie dreht anders als die Welt
            v, w = cls.geschw(t - T0)
            o = Odometry()
            o.header.stamp = zeit(t)
            o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
            o.twist.twist.linear.x, o.twist.twist.angular.z = v, w
            dazu('/odom', o, t + 0.01)
            dazu('/tf', TFMessage(transforms=[tr('odom', 'base_link', t, x, y, g)]), t + 0.01)
            if k % 5 == 0:
                sprung = 0.03 if t - T0 >= 22.0 else 0.0
                dazu('/tf', TFMessage(transforms=[tr('map', 'odom', t + 1.0, sprung, 0.0, 0.0)]),
                     t + 0.01)
                tw = Twist()
                tw.angular.z = w
                tw.linear.x = v
                dazu('/cmd_vel_nav_raw', tw, t + 0.01)
                dazu('/cmd_vel', tw, t + 0.012)
        # Scans: 10 Hz, um VERSATZ zu früh gestempelt (Lage der wahren Zeit)
        for k in range(0, 300):
            t_echt = T0 + k * 0.1 + 0.05
            x, y, g = cls.lage_echt(t_echt - T0)
            lx, ly = x + 0.245 * math.cos(g), y + 0.245 * math.sin(g)
            a, r = cls.strahlen(welt, (lx, ly, g + math.pi / 2))
            s = LaserScan()
            s.header.frame_id = 'laser_frame'
            s.header.stamp = zeit(t_echt - cls.VERSATZ)
            s.angle_min, s.angle_increment = float(a[0]), float(a[1] - a[0])
            s.angle_max = float(a[-1])
            s.range_min, s.range_max = 0.05, 25.0
            s.scan_time, s.time_increment = 0.1, 0.1 / 360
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
        dazu('/plan', weg(ost, T0 + 10.1), T0 + 10.1)
        dazu('/plan', weg(nord, T0 + 12.1), T0 + 12.1)
        dazu('/plan', weg(ost, T0 + 16.1), T0 + 16.1)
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
        for k in range(10):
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


@unittest.skipUnless(os.environ.get('RAUMFAHRT_ROS_TEST') == '1' and ROS,
                     'nur mit RAUMFAHRT_ROS_TEST=1 und geladener ROS-Umgebung')
class AufzeichnerMitRosTest(unittest.TestCase):
    """Echter Aufzeichner in eigener Domäne (RAUMFAHRT_TEST_DOMAENE, nur lokal).

    Er liest nur: kein Sender außer /parameter_events, keine Dienste, genau die
    Themen von THEMEN, kein Abonnent von /cmd_vel; die Karte (dauerhaft
    gesendet, schon vor seinem Start) kommt an; er endet selbst.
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
            kind = subprocess.Popen([sys.executable, str(Path(rm.__file__)), 'aufzeichnen',
                                     '--ausgabe', str(aus), '--hoechstens', '9'],
                                    env=umgebung, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 7.5:
                s = LaserScan()
                s.header.frame_id = 'laser_frame'
                s.ranges = [1.0] * 10
                scan_pub.publish(s)
                tf_pub.publish(TFMessage())
                cmd_pub.publish(Twist())
                if graph is None and time.monotonic() - t0 > 4.0 and \
                        rm.KNOTEN_NAME in knoten.get_node_names():
                    graph = (knoten.get_publisher_names_and_types_by_node(rm.KNOTEN_NAME, '/'),
                             knoten.get_subscriber_names_and_types_by_node(rm.KNOTEN_NAME, '/'),
                             knoten.get_service_names_and_types_by_node(rm.KNOTEN_NAME, '/'),
                             knoten.count_subscribers('/cmd_vel'))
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
        sender, abos, dienste, cmd_abos = graph
        self.assertEqual({n for n, _ in sender} - {'/parameter_events'}, set())
        self.assertEqual({n for n, _ in abos}, set(rm.THEMEN))
        self.assertEqual(dienste, [])
        self.assertEqual(cmd_abos, 0)
        self.assertIn('Höchstdauer erreicht; metadata da', ausgabe)
        e = rm.auswerten(aus)
        n = e['aufzeichnung']['nachrichten']
        self.assertGreaterEqual(n.get('/map', 0), 1)
        self.assertGreaterEqual(n.get('/scan_normiert', 0), 20)
        self.assertGreaterEqual(n.get('/tf', 0), 20)
        self.assertNotIn('/cmd_vel', n)


if __name__ == '__main__':
    unittest.main()

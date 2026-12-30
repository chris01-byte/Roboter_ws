"""Die nachgestellte Kamera: Aus ihrem Bild kommt der wahre Ort der Tasse zurück."""
import math
import unittest
from pathlib import Path

from hilfe import probe_kamera

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'numpy fehlt')
class NachgestellteKamera(unittest.TestCase):

    def setUp(self):
        self.k = probe_kamera()

    def test_tasse_liegt_wo_das_massband_sagt(self):
        k = self.k
        for abstand, marke, schraeg, richtung, neigung in ((1.5, 0, 0, 0, 19.0), (2.04, 1, 6, -3, 20.6),
                                                           (3.05, -1, 9, -6, 17.0)):
            with self.subTest(abstand=abstand, marke=marke):
                tiefe, farbe = k.szene({'szene': 'tisch', 'abstand': abstand, 'marke': marke, 'schraeg_grad': schraeg,
                                        'richtung_grad': richtung, 'neigung_grad': neigung})
                vs, us = np.where((farbe[:, :, 2] > 170) & (farbe[:, :, 1] < 60))
                u, v = (us.min() + us.max()) / 2, (vs.min() + vs.max()) / 2
                z = float(np.percentile(tiefe[vs, us], 10))                        # Vorderseite
                t = math.radians(neigung)
                x = k.KAMERA_X + z * math.cos(t) - (v - k.CY) * z / k.FX * math.sin(t)
                y = -(u - k.CX) * z / k.FX
                # wahrer Ort der Marke in base_link
                r, d = math.radians(richtung), math.radians(schraeg)
                fx, fy = abstand * math.cos(r), abstand * math.sin(r) + marke * k.MARKEN
                self.assertAlmostEqual(x, k.FRONT_X + fx * math.cos(d) + fy * math.sin(d), delta=0.02)
                self.assertAlmostEqual(y, -fx * math.sin(d) + fy * math.cos(d), delta=0.02)

    def test_von_ueberall_derselbe_ort_auf_der_karte(self):
        """Die nachgestellte Fahrsoftware (welt.py) und die Kamera beschreiben dieselbe Welt."""
        import importlib.util
        lader = importlib.util.spec_from_file_location('welt', Path(self.k.__file__).with_name('welt.py'))
        welt = importlib.util.module_from_spec(lader)
        lader.loader.exec_module(welt)
        k = self.k
        wahr = welt.tasse_auf_karte(0, k.MARKEN, k.RADIUS)
        for abstand, schraeg, richtung in ((1.8, 0, 0), (2.4, 30, 28), (2.0, -35, -40)):
            with self.subTest(richtung=richtung):
                s = {'szene': 'tisch', 'abstand': abstand, 'marke': 0, 'schraeg_grad': schraeg, 'richtung_grad': richtung,
                     'neigung_grad': 19.0}
                tiefe, farbe = k.szene(s)
                vs, us = np.where((farbe[:, :, 2] > 170) & (farbe[:, :, 1] < 60))
                u, v, z, t = (us.min() + us.max()) / 2, (vs.min() + vs.max()) / 2, np.percentile(tiefe[vs, us], 10), math.radians(19)
                x = k.KAMERA_X + (z + k.RADIUS) * math.cos(t) - (v - k.CY) * z / k.FX * math.sin(t)
                ort = welt.verketten(welt.verketten(welt.TISCH_AUF_KARTE, welt.roboter_am_tisch(s, k.FRONT_X)),
                                     (x, -(u - k.CX) * z / k.FX, 0.0))
                self.assertLess(math.dist(ort[:2], wahr), 0.03)
        self.assertIn('"name": "Labor"', welt.raeume_status())

    def test_rechte_kamera_sieht_dieselbe_szene_von_nebenan(self):
        """Der Bildpunkt der Tasse ist dort ein anderer; an der alten Stelle liegt fremde Tiefe."""
        k, s = self.k, {'szene': 'tisch', 'abstand': 3.0, 'marke': 1, 'neigung_grad': 19.0}
        (tiefe, farbe), (tiefe_r, farbe_r) = k.szene(s), k.szene(s, 'rechts')
        def tasse(f):
            return np.where((f[:, :, 2] > 170) & (f[:, :, 1] < 60))
        (vs, us), (vr, ur) = tasse(farbe), tasse(farbe_r)
        z = float(np.percentile(tiefe[vs, us], 10))
        # derselbe Punkt, 3,75 cm weiter rechts betrachtet und mit der kürzeren Brennweite
        self.assertAlmostEqual((ur.min() + ur.max()) / 2, k.CX + k.RECHTS_FX * (((us.min() + us.max()) / 2 - k.CX) / k.FX
                                                                               - k.RECHTS_M / z), delta=1.5)
        self.assertAlmostEqual((vr.min() + vr.max()) / 2, k.CY + k.RECHTS_FX / k.FX * ((vs.min() + vs.max()) / 2 - k.CY), delta=1.5)
        daneben = np.median(tiefe_r[vs, us]) - np.median(tiefe[vs, us])
        self.assertGreater(abs(daneben), 0.10, 'der Sucher läse dort die Tiefe von etwas anderem')

    def test_ohne_tasse_und_nur_boden(self):
        for s in ({'szene': 'tisch', 'abstand': 2.0, 'marke': None, 'neigung_grad': 19},
                  {'szene': 'boden', 'neigung_grad': 19}, {'szene': 'zimmer', 'neigung_grad': 19}):
            tiefe, farbe = self.k.szene(s)
            self.assertFalse(((farbe[:, :, 2] > 170) & (farbe[:, :, 1] < 60)).any())
            self.assertTrue((tiefe[-1] > 1.0).all())


if __name__ == '__main__':
    unittest.main()

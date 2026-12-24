"""Die nachgestellte Kamera: Aus ihrem Bild kommt der wahre Ort der Tasse zurück."""
import importlib.util
import math
import unittest

from hilfe import ORDNER

try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'numpy fehlt')
class NachgestellteKamera(unittest.TestCase):

    def setUp(self):
        angabe = importlib.util.spec_from_file_location('probe_kamera', ORDNER / 'probe' / 'kamera.py')
        self.k = importlib.util.module_from_spec(angabe)
        angabe.loader.exec_module(self.k)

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

    def test_ohne_tasse_und_nur_boden(self):
        for s in ({'szene': 'tisch', 'abstand': 2.0, 'marke': None, 'neigung_grad': 19},
                  {'szene': 'boden', 'neigung_grad': 19}):
            tiefe, farbe = self.k.szene(s)
            self.assertFalse(((farbe[:, :, 2] > 170) & (farbe[:, :, 1] < 60)).any())
            self.assertTrue((tiefe[-1] > 1.0).all())


if __name__ == '__main__':
    unittest.main()

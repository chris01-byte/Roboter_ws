"""Neigung der Mastkamera aus der Bodenebene (S-2): erfundene Tiefenbilder
mit bekannter Neigung, Rollwinkel und Höhe."""
import io
import json
import math
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import hilfe  # noqa: F401  (Pfad)

try:
    import numpy as np
except ImportError:          # pragma: no cover - im CI ist numpy da
    np = None

from sehen import neigung  # noqa: E402

BREITE, HOEHE, F = 640, 360, 470.0
K = [F, 0.0, BREITE / 2, 0.0, F, HOEHE / 2, 0.0, 0.0, 1.0]


def boden(neigung_grad, hoehe_m=1.34, roll_grad=0.0, rauschen=0.0, kern=1):
    """Tiefenbild (mm) einer Kamera über ebenem Boden, wie die Weitergabe es schickt."""
    th, ph = math.radians(neigung_grad), math.radians(roll_grad)
    oben = np.array([math.sin(ph) * math.cos(th), -math.cos(ph) * math.cos(th), -math.sin(th)])
    vs, us = np.mgrid[0:HOEHE, 0:BREITE]
    strahl = np.stack(((us - K[2]) / F, (vs - K[5]) / F, np.ones((HOEHE, BREITE))), axis=-1)
    skalar = strahl @ oben
    with np.errstate(divide='ignore', invalid='ignore'):
        z = np.where(skalar < -1e-6, -hoehe_m / skalar, 0.0)
    if rauschen:
        z = z * (1 + np.random.default_rng(kern).normal(0.0, rauschen, z.shape))
    return np.clip(z * 1000.0, 0, 65535).astype(np.uint16)


@unittest.skipIf(np is None, 'numpy fehlt')
class Bodenebene(unittest.TestCase):

    def test_neigung_rollwinkel_und_hoehe(self):
        for neigung_grad, roll_grad, hoehe_m in ((19.0, 0.0, 1.34), (4.0, 0.0, 1.34), (25.0, 2.0, 1.30)):
            with self.subTest(neigung=neigung_grad, roll=roll_grad):
                e = neigung.ein_bild(boden(neigung_grad, hoehe_m, roll_grad, rauschen=0.005), K)
                self.assertAlmostEqual(math.degrees(e['neigung']), neigung_grad, delta=0.1)
                self.assertAlmostEqual(math.degrees(e['roll']), roll_grad, delta=0.1)
                self.assertAlmostEqual(e['hoehe'], hoehe_m, delta=0.005)
                self.assertGreater(e['anteil'], 0.95)

    def test_wand_im_bild_stoert_nicht(self):
        tiefe = boden(19.0)
        tiefe[180:260, :] = 2500             # eine senkrechte Fläche quer durchs untere Bild
        e = neigung.ein_bild(tiefe, K)
        self.assertAlmostEqual(math.degrees(e['neigung']), 19.0, delta=0.1)
        self.assertLess(e['anteil'], 0.7)

    def test_nur_wand_ist_kein_boden(self):
        tiefe = np.full((HOEHE, BREITE), 2000, dtype=np.uint16)
        self.assertIsNone(neigung.ein_bild(tiefe, K))

    def test_ohne_tiefe_kein_ergebnis(self):
        self.assertIsNone(neigung.ein_bild(np.zeros((HOEHE, BREITE), dtype=np.uint16), K))

    def test_zusammenfassen_nimmt_nur_klare_bilder(self):
        gute = [neigung.ein_bild(boden(19.0, rauschen=0.005, kern=k), K) for k in range(4)]
        schlecht = dict(gute[0], neigung=math.radians(30.0), anteil=0.2)
        z = neigung.zusammenfassen(gute + [schlecht, None])
        self.assertEqual((z['bilder'], z['gute']), (6, 4))
        self.assertAlmostEqual(z['neigung_grad'], 19.0, delta=0.1)
        self.assertLess(z['streuung_grad'], 0.2)

    def test_bericht_nennt_startangabe_und_warnt(self):
        z = neigung.zusammenfassen([neigung.ein_bild(boden(19.0, 1.30, 2.0), K)])
        text = neigung.bericht(z)
        self.assertIn(f'cam_pitch:={z["neigung_rad"]:.4f}', text)
        self.assertIn('seitlich verkippt', text)
        self.assertIn('mehr als 3 cm', text)

    def test_bericht_ohne_boden(self):
        self.assertIn('Kein Boden erkannt', neigung.bericht(neigung.zusammenfassen([None, None])))


class Werkzeug(unittest.TestCase):

    def setUp(self):
        import neigung_messen
        self.werkzeug = neigung_messen
        self.ordner = Path(tempfile.mkdtemp(prefix='ki_sehen_test_'))
        self.addCleanup(shutil.rmtree, self.ordner, True)

    def lauf(self, *argumente, sammeln=None):
        aus, fehler = io.StringIO(), io.StringIO()
        with redirect_stdout(aus), redirect_stderr(fehler):
            code = self.werkzeug.main(list(argumente), sammeln=sammeln)
        return code, aus.getvalue(), fehler.getvalue()

    def test_ablage_im_repository_abgelehnt(self):
        code, _, fehler = self.lauf('--ablage', str(hilfe.ORDNER / 'neigung.json'), '--zeigen')
        self.assertEqual(code, 2)
        self.assertIn('Repository', fehler)

    def test_ohne_kameradaten_klare_meldung(self):
        code, _, fehler = self.lauf('--ablage', str(self.ordner / 'n.json'), sammeln=lambda s, frist: None)
        self.assertEqual(code, 2)
        self.assertIn('Kameradaten', fehler)

    @unittest.skipIf(np is None, 'numpy fehlt')
    def test_messen_ablegen_und_zeigen(self):
        def sammeln(sammler, frist):
            sammler.info(K)
            sammler.bilder = [(boden(18.0, rauschen=0.005, kern=k), list(K)) for k in range(3)]

        ablage = self.ordner / 'unter' / 'n.json'
        code, aus, _ = self.lauf('--ablage', str(ablage), '--bilder', '3', sammeln=sammeln)
        self.assertEqual(code, 0)
        self.assertIn('cam_pitch:=0.31', aus)
        daten = json.loads(ablage.read_text(encoding='utf-8'))
        self.assertAlmostEqual(daten['neigung_grad'], 18.0, delta=0.1)
        self.assertAlmostEqual(daten['unterschied_grad'], 18.0 - 18.94, delta=0.1)
        self.assertTrue(all(isinstance(v, (int, float)) for v in daten.values()))
        code, aus, _ = self.lauf('--ablage', str(ablage), '--zeigen')
        self.assertEqual(code, 0)
        self.assertRegex(aus, r'Neigung: 1[78],\d\d° nach unten')

    def test_sammler_zaehlt_jeden_stempel_einmal(self):
        sammler = self.werkzeug.Sammler(2)
        sammler.tiefe(b'x', 1.0)                       # ohne Kameradaten: verworfen
        self.assertEqual(sammler.bilder, [])
        sammler.info(K)
        ersatz = object()
        alt = self.werkzeug.tiefe_aus_png
        self.werkzeug.tiefe_aus_png = lambda daten: ersatz
        self.addCleanup(setattr, self.werkzeug, 'tiefe_aus_png', alt)
        sammler.tiefe(b'x', 1.0)
        sammler.tiefe(b'x', 1.0)
        self.assertFalse(sammler.warten(0))
        sammler.tiefe(b'x', 1.5)
        self.assertTrue(sammler.warten(0))
        self.assertEqual(len(sammler.bilder), 2)


if __name__ == '__main__':
    unittest.main()

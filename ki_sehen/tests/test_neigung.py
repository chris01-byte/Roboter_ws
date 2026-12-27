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
        schlecht = dict(gute[0], neigung=math.radians(30.0), klar=False)
        z = neigung.zusammenfassen(gute + [schlecht, None])
        self.assertEqual((z['bilder'], z['gute']), (6, 4))
        self.assertAlmostEqual(z['neigung_grad'], 19.0, delta=0.1)
        self.assertLess(z['streuung_grad'], 0.2)

    def test_bericht_nennt_startangabe_und_warnt(self):
        z = neigung.zusammenfassen([neigung.ein_bild(boden(19.0, 1.27, 6.0), K)])
        text = neigung.bericht(z)
        self.assertIn(f'cam_pitch:={z["neigung_rad"]:.4f} cam_roll:=-0.10', text)
        self.assertIn('seitlich stark verkippt', text)
        self.assertIn('mehr als 5 cm', text)
        self.assertNotIn('Achtung', neigung.bericht(neigung.zusammenfassen([neigung.ein_bild(boden(19.0, 1.36, 2.0), K)])),
                         'ein kleiner Rollwinkel wird ausgeglichen, nicht bemängelt')

    def test_massstab_der_tiefe(self):
        """27.12.2026: Boden laut Kamera 1,388 m tief, laut Maßband 1,34 m; die Tassen lagen ebenso zu weit."""
        zu_weit = (boden(18.0).astype(float) * 1.036).astype(np.uint16)
        z = neigung.zusammenfassen([neigung.ein_bild(zu_weit, K)])
        self.assertAlmostEqual(neigung.tiefe_massstab(z), 1 / 1.036, delta=0.002)
        self.assertAlmostEqual(z['neigung_grad'], 18.0, delta=0.1, msg='die Neigung hängt nicht am Maßstab')
        text = neigung.bericht(z)
        self.assertRegex(text, r'misst 3,[567] % zu weit')
        self.assertRegex(text, r'-p depth_scale:=0\.00096\d')
        self.assertRegex(neigung.bericht(neigung.zusammenfassen([neigung.ein_bild(boden(18.0, 1.32), K)])),
                         r'misst 1,[456] % zu nah')

    def test_bericht_ohne_boden(self):
        self.assertIn('Kein Boden erkannt', neigung.bericht(neigung.zusammenfassen([None, None])))

    def test_startangaben_passen_zur_urdf_des_treibers(self):
        """cam_roll und cam_pitch wie in der URDF (erst Rollen um x, dann Neigung um y), dann der
        optische Rahmen: Zurückgedreht muss „oben“ wieder senkrecht stehen."""
        for grad, roll_grad in ((19.0, 3.0), (17.5, -4.0)):
            z = neigung.zusammenfassen([neigung.ein_bild(boden(grad, roll_grad=roll_grad), K)])
            p, r = z['cam_pitch'], z['cam_roll']
            dreh_y = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0], [-math.sin(p), 0, math.cos(p)]])
            dreh_x = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
            optisch = np.array([[0, 0, 1], [-1, 0, 0], [0, -1, 0]])       # rpy -90°, 0, -90°
            th, ph = math.radians(grad), math.radians(roll_grad)
            oben = np.array([math.sin(ph) * math.cos(th), -math.cos(ph) * math.cos(th), -math.sin(th)])
            with self.subTest(neigung=grad, roll=roll_grad):
                np.testing.assert_allclose(dreh_y @ dreh_x @ optisch @ oben, [0, 0, 1], atol=0.003)


@unittest.skipIf(np is None, 'numpy fehlt')
class EchteZimmer(unittest.TestCase):
    """Räume der nachgestellten Kamera (probe/kamera.py), mit Rauschen und Lücken wie bei der OAK."""

    @classmethod
    def setUpClass(cls):
        cls.kamera = hilfe.probe_kamera()

    def bild(self, kern=1, **szene):
        k = self.kamera
        zufall = np.random.default_rng(kern)
        z = k.szene(szene, szene.get('tiefe_aus', 'farbe'))[0]
        z = z + z**2 / (880 * 0.075) * zufall.normal(0, k.RAUSCHEN_PX, z.shape)
        return np.clip(np.where(zufall.random(z.shape) < k.LUECKEN, 0, z) * 1000, 0, 65000).astype(np.uint16)

    def k(self, fx=None):
        k = self.kamera
        return [fx or k.FX, 0.0, k.CX, 0.0, fx or k.FX, k.CY, 0.0, 0.0, 1.0]

    def test_moeblierter_raum_genuegt(self):
        e = neigung.ein_bild(self.bild(szene='zimmer', neigung_grad=18.2, roll_grad=2.0), self.k())
        self.assertTrue(e['klar'])
        self.assertLess(e['anteil'], 0.5, 'die alte Regel (mindestens die Hälfte) wäre hier gescheitert')
        self.assertAlmostEqual(math.degrees(e['neigung']), 18.2, delta=0.3)
        self.assertAlmostEqual(math.degrees(e['roll']), -2.0, delta=0.3)
        self.assertAlmostEqual(e['hoehe'], 1.34, delta=0.01)

    def test_tiefe_aus_fremder_sicht_wie_am_27_12(self):
        """Tiefe der rechten Kamera mit den Kenndaten der Farbkamera: rund 1,05 statt 1,34 m."""
        tiefe = self.bild(szene='zimmer', neigung_grad=18.5, roll_grad=2.0, tiefe_aus='rechts')
        z = neigung.zusammenfassen([neigung.ein_bild(tiefe, self.k())])
        self.assertEqual(z['gute'], 0)
        self.assertAlmostEqual(z['flaeche_hoehe'], 1.05, delta=0.02)
        self.assertGreater(z['flaeche_anteil'], 0.4)
        text = neigung.bericht(z)
        self.assertIn('Maßband 1,34 m', text)
        self.assertIn('gehören nicht zum Tiefenbild', text)
        richtig = neigung.ein_bild(tiefe, self.k(self.kamera.RECHTS_FX))
        self.assertTrue(richtig['klar'], 'mit den passenden Kenndaten ist derselbe Boden klar zu sehen')
        self.assertAlmostEqual(math.degrees(richtig['neigung']), 18.5, delta=0.4)

    def test_moebel_auf_falscher_hoehe_sind_kein_boden(self):
        tiefe = boden(19.0, hoehe_m=0.60)                      # nur eine Tischplatte im Bild
        z = neigung.zusammenfassen([neigung.ein_bild(tiefe, K)])
        self.assertEqual(z['gute'], 0)
        self.assertAlmostEqual(z['flaeche_hoehe'], 0.60, delta=0.01)
        andere = neigung.zusammenfassen([neigung.ein_bild(tiefe, K, kamerahoehe=0.62)])
        self.assertEqual(andere['gute'], 1, 'eine andere Kamerahöhe (HomeMY) lässt sich angeben')

    def test_spiegelnder_boden_wird_genannt(self):
        tiefe = boden(19.0)
        spiegel = boden(19.0, hoehe_m=1.9)                     # Spiegelbild tief unter dem Boden
        tiefe[:, ::3] = spiegel[:, ::3]
        z = neigung.zusammenfassen([neigung.ein_bild(np.repeat(tiefe[:, ::4], 4, axis=1), K)])
        self.assertEqual(z['gute'], 0)
        self.assertIn('Spiegelt der Boden', neigung.bericht(z))

    def test_zu_wenig_boden(self):
        tiefe = boden(19.0)
        tiefe[:, 110:] = 1400                                  # Schrank dicht davor, links ein Spalt Boden
        z = neigung.zusammenfassen([neigung.ein_bild(tiefe, K)])
        self.assertEqual(z['gute'], 0)
        self.assertIn('zu wenig', neigung.bericht(z))

    def test_unter_dem_boden_ist_nichts(self):
        """Eine schräge Fläche, größer als der sichtbare Boden und gleich weit von der Kamera entfernt:
        Der Boden daneben liegt tiefer, also ist sie nicht der Boden."""
        tiefe = boden(19.0)
        tiefe[:, :400] = boden(31.0)[:, :400]                  # steigt nach vorn um 12° an
        n, d, _ = neigung.ebene_ransac(neigung.punkte_aus_tiefe(tiefe, K))
        self.assertAlmostEqual(math.degrees(neigung.neigung_aus_ebene(n, d)[0]), 31.0, delta=0.2,
                               msg='nach der Größe allein gewänne die schräge Fläche')
        e = neigung.ein_bild(tiefe, K)
        self.assertTrue(e['klar'])
        self.assertLess(e['anteil'], 0.5)
        self.assertAlmostEqual(math.degrees(e['neigung']), 19.0, delta=0.2)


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
            sammler.info(K, 'oak_rgb_camera_optical_frame')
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

    def test_tiefe_aus_fremder_sicht_bricht_ab(self):
        def sammeln(sammler, frist):
            sammler.info(K, 'oak_rgb_camera_optical_frame')
            sammler.tiefe(b'x', 1.0, 'oak_right_camera_optical_frame')
            self.assertTrue(sammler.warten(0), 'sofort fertig, nicht erst nach der Frist')

        ablage = self.ordner / 'n.json'
        code, aus, fehler = self.lauf('--ablage', str(ablage), sammeln=sammeln)
        self.assertEqual((code, aus), (2, ''))
        self.assertIn('oak_right_camera_optical_frame', fehler)
        self.assertIn('stereo.i_board_socket_id auf 0', fehler)
        self.assertFalse(ablage.exists(), 'keine falschen Zahlen ablegen')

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

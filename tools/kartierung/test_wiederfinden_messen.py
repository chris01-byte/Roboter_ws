"""Tests für wiederfinden_messen.py (Stufe K-6a, ohne ROS)."""
import math
from pathlib import Path
import re
import sys
import unittest

import numpy as np

HIER = Path(__file__).resolve().parent
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))

import wiederfinden_messen as wm  # noqa: E402
import wiederfinden_messen_probe as probe  # noqa: E402
from robot_navigation.global_scan_matcher import (  # noqa: E402
    ScanCandidate, SearchResult, search_global_pose)

REPO = HIER.parents[1]
LOCALIZER = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'global_scan_localizer.py'
AUFLOESUNG = 0.03


def raum(name, x0, y0, x1, y1, ziel=None):
    return {'name': name, 'polygon': [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'ziel': ziel}


def ergebnis(x, y, yaw, score=0.95, wand=0.95, zweit=0.70):
    return SearchResult(candidates=(
        ScanCandidate(x, y, yaw, score, wand),
        ScanCandidate(x + 2.0, y, yaw, zweit, 0.5)), valid_scan_points=2000)


def wohnung(moebel_im_kleinen_raum: bool = True) -> np.ndarray:
    return probe.gespielte_wohnung(moebel_im_kleinen_raum)


def scan_von(grid, x, y, yaw):
    return probe.gespielter_scan(grid, x, y, yaw, strahlen=720)


class GrenzenTest(unittest.TestCase):
    def test_wie_global_scan_localizer(self):
        quelle = LOCALIZER.read_text(encoding='utf-8')

        def vorgabe(name):
            return float(re.search(rf"declare_parameter\('{name}', ([0-9.]+)\)", quelle).group(1))
        self.assertEqual(wm.MINDEST_SCORE, vorgabe('minimum_score'))
        self.assertEqual(wm.MINDEST_WANDTREFFER, vorgabe('minimum_endpoint_ratio'))
        self.assertEqual(wm.MINDEST_ABSTAND, vorgabe('minimum_score_ratio'))
        self.assertEqual(wm.KONSENS_POSITION_M, vorgabe('consensus_maximum_position_error_m'))
        self.assertEqual(wm.KONSENS_WINKEL_GRAD, vorgabe('consensus_maximum_yaw_error_deg'))
        self.assertEqual(wm.MINDEST_SCANPUNKTE, vorgabe('minimum_scan_points'))


class RaumTest(unittest.TestCase):
    def test_raum_von(self):
        raeume = [raum('Küche', 0, 0, 2, 2), raum('Flur', 2, 0, 4, 1)]
        self.assertEqual(wm.raum_von(1, 1, raeume), 'Küche')
        self.assertEqual(wm.raum_von(3, 0.5, raeume), 'Flur')
        self.assertEqual(wm.raum_von(5, 5, raeume), 'in keinem benannten Raum')
        raeume.append(raum('Doppelt', 0.5, 0.5, 1.5, 1.5))
        self.assertIn('in mehreren Räumen', wm.raum_von(1, 1, raeume))

    def test_raeume_aus_status(self):
        status = {'semantic_map': {'rooms': [
            {'name': 'Bad', 'polygon': [{'x': 0, 'y': 0}, {'x': 1, 'y': 0}, {'x': 1, 'y': 1}],
             'navigation_goal': {'x': 0.6, 'y': 0.3, 'yaw': 0.0}},
            {'name': 'kaputt', 'polygon': [{'x': 0}]},
            {'name': 'zwei Punkte', 'polygon': [{'x': 0, 'y': 0}, {'x': 1, 'y': 1}]}]}}
        raeume = wm.raeume_aus_status(status)
        self.assertEqual([r['name'] for r in raeume], ['Bad'])
        self.assertEqual(raeume[0]['ziel']['x'], 0.6)
        self.assertEqual(wm.raeume_aus_status(None), [])


class BewertungTest(unittest.TestCase):
    RAEUME = [raum('Küche', 0, 0, 4, 4), raum('Bad', 4, 0, 8, 4), raum('Flur', 3.9, 0, 4.2, 4)]

    def ohne_koordinaten(self, zeilen):
        text = '\n'.join(zeilen)
        for teil in ('3,217', '3.217', '1,643', '1.643', '6,511', '6.511'):
            self.assertNotIn(teil, text)

    def test_eindeutig_im_genannten_raum(self):
        code, zeilen = wm.bewerte([ergebnis(3.217, 1.643, 0.1), ergebnis(3.25, 1.65, 0.12)],
                                  self.RAEUME, 'küche')
        self.assertEqual(code, wm.OK, zeilen)
        self.assertIn('Freigabe bei Versuch 2, Raum laut Karte: Küche', zeilen[-2])
        self.assertIn('EINDEUTIG, Raum laut Karte: Küche', zeilen[-1])
        self.ohne_koordinaten(zeilen)

    def test_anderer_raum(self):
        code, zeilen = wm.bewerte([ergebnis(3.217, 1.643, 0.1), ergebnis(3.217, 1.643, 0.1)],
                                  self.RAEUME, 'Bad')
        self.assertEqual(code, wm.NICHT_EINDEUTIG)
        self.assertIn('anderer Raum als genannt (Bad)', zeilen[-1])

    def test_mehrdeutig_und_uneinig(self):
        code, zeilen = wm.bewerte([ergebnis(1, 1, 0, zweit=0.90)] * 5, self.RAEUME, None)
        self.assertEqual(code, wm.NICHT_EINDEUTIG)
        self.assertIn('Bestenabstand', zeilen[0])
        self.assertIn('keine Freigabe nach 5 Versuchen', zeilen[-2])
        code, zeilen = wm.bewerte([ergebnis(1, 1, 0), ergebnis(1.5, 1, 0)], self.RAEUME, None)
        self.assertEqual(code, wm.NICHT_EINDEUTIG)
        self.assertIn('keine Freigabe', zeilen[-1])
        self.ohne_koordinaten(zeilen)

    def test_freigabe_nach_widerspruch_im_anderen_raum_wird_gemeldet(self):
        # wie global_scan_localizer: Küche, dann zweimal Bad -> Freigabe bei Versuch 3
        # im Bad; der angenommene Treffer in der Küche macht das Ergebnis unsicher
        versuche = [ergebnis(2.0, 2.0, 0.0), ergebnis(6.511, 2.0, 0.0), ergebnis(6.52, 2.0, 0.0)]
        self.assertEqual(wm.nachspielen(versuche)[0], 3)
        code, zeilen = wm.bewerte(versuche, self.RAEUME, 'Bad')
        self.assertEqual(code, wm.NICHT_EINDEUTIG)
        self.assertIn('Freigabe bei Versuch 3, Raum laut Karte: Bad', '\n'.join(zeilen))
        self.assertIn('angenommener Treffer in anderem Raum: Küche', zeilen[-1])
        self.ohne_koordinaten(zeilen)

    def test_abgelehnter_oder_gescheiterter_versuch_laesst_den_kandidaten_stehen(self):
        versuche = [ergebnis(6.5, 2.0, 0.0), ergebnis(1, 1, 0, zweit=0.90), 'keine Hypothese',
                    ergebnis(6.52, 2.0, 0.0)]
        self.assertEqual(wm.nachspielen(versuche)[0], 4)
        code, zeilen = wm.bewerte(versuche, self.RAEUME, 'Bad')
        self.assertEqual(code, wm.OK, zeilen)
        self.assertIn('Versuch 3: keine Hypothese', '\n'.join(zeilen))

    def test_hoechstens_fuenf_versuche(self):
        versuche = [ergebnis(1, 1, 0, zweit=0.9)] * 5 + [ergebnis(6.5, 2, 0)] * 2
        self.assertEqual(wm.nachspielen(versuche), (None, None))

    def test_ueberlappung_an_der_tuer(self):
        code, zeilen = wm.bewerte([ergebnis(3.95, 1.0, 0.0), ergebnis(3.95, 1.0, 0.0)],
                                  self.RAEUME, 'Küche')
        self.assertEqual(code, wm.OK, zeilen)
        self.assertIn('in mehreren Räumen: Küche, Flur', zeilen[-1])


class FahrzielTest(unittest.TestCase):
    def test_fahrziele(self):
        g = wohnung()
        scorer = wm.scorer_aus_karte(g.shape[1], g.shape[0], g.ravel().tolist(),
                                     AUFLOESUNG, 0.0, 0.0, 0.0)
        raeume = [raum('Groß', 0.1, 0.1, 4.0, 4.0, {'x': 2.5, 'y': 1.5, 'yaw': 0.0}),
                  raum('Klein', 4.1, 0.1, 7.0, 2.6, {'x': 6.95, 'y': 1.3, 'yaw': 0.0}),
                  raum('Ohne', 0.2, 0.2, 0.5, 0.5),
                  raum('Fremd', 4.1, 0.1, 7.0, 2.6, {'x': 2.5, 'y': 1.5, 'yaw': 0.0})]
        zeilen = wm.pruefe_fahrziele(raeume, scorer)
        self.assertIn('Groß: Fahrziel da, im eigenen Raum', zeilen[0])
        self.assertNotIn('ENG', zeilen[0])
        self.assertIn('ENG', zeilen[1])
        self.assertEqual(zeilen[2], 'Ohne: kein Fahrziel')
        self.assertIn('NICHT im eigenen Raum', zeilen[3])
        self.assertEqual(wm.pruefe_fahrziele([], scorer), ['Keine Räume im Raumspeicher.'])


class AbgleichTest(unittest.TestCase):
    """Ganze Kette mit gespielter Karte und gespieltem Scan (wie der echte Laser 90° gedreht)."""

    def test_findet_den_richtigen_raum(self):
        g = wohnung()
        scorer = wm.scorer_aus_karte(g.shape[1], g.shape[0], g.ravel().tolist(),
                                     AUFLOESUNG, 0.0, 0.0, 0.0)
        raeume = [raum('Wohnzimmer', 0.1, 0.1, 4.0, 4.0), raum('Bad', 4.1, 0.1, 7.0, 2.6)]
        for wahr_x, wahr_y, wahr_yaw, name in ((2.0, 1.4, 0.6, 'Wohnzimmer'),
                                               (5.6, 1.3, -2.0, 'Bad')):
            ergebnisse = []
            for _ in range(2):
                ranges, amin, inc = scan_von(g, wahr_x, wahr_y, wahr_yaw)
                punkte = wm.scan_punkte(ranges, amin, inc, 0.05, 25.0)
                ergebnisse.append(search_global_pose(
                    scorer, punkte, laser_translation_x=0.0, laser_translation_y=0.0,
                    laser_yaw_rad=math.pi / 2))
            bester = ergebnisse[0].best
            self.assertLess(math.hypot(bester.x_m - wahr_x, bester.y_m - wahr_y), 0.15)
            code, zeilen = wm.bewerte(ergebnisse, raeume, name)
            self.assertEqual(code, wm.OK, zeilen)

    def test_leerer_symmetrischer_raum_ist_mehrdeutig(self):
        # Ein leeres Rechteck sieht von zwei Seiten gleich aus: Der Abgleich lehnt
        # ab (Abstand zum Zweitbesten < 1,15), das Werkzeug meldet NICHT EINDEUTIG.
        g = wohnung(moebel_im_kleinen_raum=False)
        scorer = wm.scorer_aus_karte(g.shape[1], g.shape[0], g.ravel().tolist(),
                                     AUFLOESUNG, 0.0, 0.0, 0.0)
        ranges, amin, inc = scan_von(g, 5.6, 1.3, -2.0)
        punkte = wm.scan_punkte(ranges, amin, inc, 0.05, 25.0)
        e = search_global_pose(scorer, punkte, laser_translation_x=0.0,
                               laser_translation_y=0.0, laser_yaw_rad=math.pi / 2)
        code, zeilen = wm.bewerte([e, e], [raum('Bad', 4.1, 0.1, 7.0, 2.6)], 'Bad')
        self.assertEqual(code, wm.NICHT_EINDEUTIG)
        self.assertIn('Bestenabstand', zeilen[0])


class StartTest(unittest.TestCase):
    def test_start_ohne_antrieb(self):
        quelle = (REPO / 'src' / 'robot_bringup' / 'launch' /
                  'wiederfinden_messen.launch.py').read_text(encoding='utf-8')
        code = '\n'.join(z for z in quelle.splitlines() if not z.lstrip().startswith('#'))
        for wort in ('base_hardware', 'slam_toolbox', 'amcl', 'teleop', 'joy', 'cmd_vel',
                     'nav2_bringup', 'mission_manager', 'vl53', 'depthai', 'initialpose'):
            self.assertNotIn(wort, code.lower(), wort)
        self.assertIn("'karte_ansehen.launch.py'", code)
        self.assertIn("{'publish_static_tf': 'true', 'crop': 'true'}", code)
        skript = (HIER / 'start_karte_ansehen.sh').read_text(encoding='utf-8')
        self.assertIn('wiederfinden_messen.launch.py', skript)
        self.assertIn('PAKETE+=(ldlidar_stl_ros2 amadeus_lidar_bringup)', skript)


if __name__ == '__main__':
    unittest.main()

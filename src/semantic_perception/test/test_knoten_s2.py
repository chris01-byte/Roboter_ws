"""Knoten semantic_perception, Stufe S-2: Backend grounding, Wortgruppen,
Tiefe ueber die Flaeche und die Parameterdatei der zweiten Instanz.

Laeuft mit echtem ROS 2. Fehlt ROS (etwa im CI ohne ROS-Container), werden
die wenigen ROS-Module nachgebaut, die das Laden des Knotenmoduls braucht;
die Tests rufen die Methoden ohne laufenden Knoten auf.
"""
from collections import deque
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from types import SimpleNamespace
from unittest import mock


def _ros_nachbauen():
    """Nur fuer Rechner ohne ROS: gerade so viel, dass das Modul laedt."""
    def modul(name, **inhalt):
        m = types.ModuleType(name)
        m.__dict__.update(inhalt)
        sys.modules[name] = m
        return m

    class _Leer:
        def __init__(self, *a, **k):
            pass

    class _Kopf:
        def __init__(self):
            self.frame_id = ''
            self.stamp = None

    class _Punkt:
        def __init__(self):
            self.x = self.y = self.z = 0.0

    class PointStamped:
        def __init__(self):
            self.header = _Kopf()
            self.point = _Punkt()

    rclpy = modul('rclpy', init=lambda *a, **k: None, ok=lambda: False, shutdown=lambda: None,
                  spin=lambda *a, **k: None)
    rclpy.node = modul('rclpy.node', Node=_Leer)
    rclpy.duration = modul('rclpy.duration', Duration=_Leer)
    rclpy.time = modul('rclpy.time', Time=_Leer)
    rclpy.qos = modul('rclpy.qos', QoSHistoryPolicy=_Leer, QoSProfile=_Leer,
                      QoSDurabilityPolicy=_Leer, QoSReliabilityPolicy=_Leer)
    modul('sensor_msgs')
    modul('sensor_msgs.msg', CameraInfo=_Leer, CompressedImage=_Leer, Image=_Leer)
    modul('geometry_msgs')
    modul('geometry_msgs.msg', PoseStamped=_Leer, PointStamped=PointStamped)
    modul('std_msgs')
    modul('std_msgs.msg', Empty=_Leer, String=_Leer)
    modul('robot_interfaces')
    modul('robot_interfaces.srv', GetObjectPose=_Leer)
    modul('tf2_ros', Buffer=_Leer, TransformListener=_Leer)
    modul('tf2_geometry_msgs')


try:
    import rclpy  # noqa: F401
except ImportError:
    _ros_nachbauen()

import numpy as np  # noqa: E402
import yaml  # noqa: E402

from semantic_perception import semantic_perception_node as knoten  # noqa: E402
from semantic_perception.semantic_perception_node import SemanticPerception  # noqa: E402
from semantic_perception.fundbuch import Fundbuch, Standort  # noqa: E402
from semantic_perception.zuhoeren import Abruf, Zuhoeren  # noqa: E402

PAKET = Path(__file__).resolve().parents[1]
S1_WOERTER = ['cup', 'mug', 'bottle', 'drinking glass', 'bowl', 'remote control', 'apple',
              'knife', 'fork', 'plate', 'lamp', 'spoon', 'can', 'tin can']


class _Werte:
    def __init__(self, werte):
        self._werte = werte

    def __getitem__(self, i):
        return self._werte[i]

    def tolist(self):
        return list(self._werte)


class _Box:
    def __init__(self, klasse, wert, xyxy):
        self.cls = _Werte([klasse])
        self.conf = _Werte([wert])
        self.xyxy = [_Werte(xyxy)]


class _Logger:
    def __init__(self):
        self.meldungen = []

    def info(self, text):
        self.meldungen.append(('info', text))

    def warn(self, text):
        self.meldungen.append(('warn', text))

    def error(self, text):
        self.meldungen.append(('error', text))


class Wortgruppen(unittest.TestCase):
    def test_tasse_mit_zwei_woertern(self):
        mapping = SemanticPerception._build_model_prompt_map(['Tasse', 'Dose'], ['cup|mug', 'can|tin can'])
        node = SimpleNamespace(_model_prompt_by_class=mapping)
        self.assertEqual(SemanticPerception._model_prompt_for_class(node, 'Tasse'), 'cup|mug')

    def test_bisherige_regeln_gelten_weiter(self):
        for klassen, gruppen in ((['Tasse'], ['cup', 'mug']), (['Tasse', 'Becher'], ['cup|mug', 'MUG'])):
            with self.subTest(klassen=klassen), self.assertRaises(ValueError):
                SemanticPerception._build_model_prompt_map(klassen, gruppen)

    def test_ultralytics_box_aus_der_gruppe(self):
        ergebnisse = [SimpleNamespace(names={0: 'cup', 1: 'mug', 2: 'bottle'}, boxes=[
            _Box(2, 0.99, [0, 0, 10, 10]), _Box(0, 0.5, [0, 0, 20, 20]), _Box(1, 0.7, [10, 20, 30, 60])])]
        self.assertEqual(SemanticPerception._best_rect(ergebnisse, 'cup|mug'), (10, 20, 30, 60, 0.7))
        self.assertEqual(SemanticPerception._best_box(ergebnisse, 'cup|mug'), (20.0, 40.0, 0.7))
        self.assertEqual(SemanticPerception._best_box(ergebnisse, 'cup'), (10.0, 10.0, 0.5))


class Grounding(unittest.TestCase):
    def node(self, **mehr):
        aufrufe = []
        n = SimpleNamespace(
            _backend='grounding',
            _model_prompt_by_class={'tasse': 'cup|mug'},
            _pixel_to_3d=lambda u, v, rect=None: aufrufe.append((u, v, rect)) or 'punkt',
            _to_global=lambda punkt: f'pose-{punkt}',
            aufrufe=aufrufe, **mehr)
        n._model_prompt_for_class = lambda k: SemanticPerception._model_prompt_for_class(n, k)
        return n

    def test_treffer_wird_zum_ort(self):
        n = self.node()
        treffer = [('bottle', 0.9, (0, 0, 5, 5)), ('mug', 0.7, (10, 20, 30, 60)), ('cup', 0.5, (1, 1, 2, 2))]
        self.assertEqual(SemanticPerception._detection_from_results(n, 'Tasse', treffer), ('pose-punkt', 0.7))
        self.assertEqual(n.aufrufe, [(20.0, 40.0, (10.0, 20.0, 30.0, 60.0))], 'der ganze Rahmen geht mit')

    def test_ohne_treffer_der_gruppe(self):
        self.assertIsNone(SemanticPerception._detection_from_results(
            self.node(), 'Tasse', [('bottle', 0.9, (0, 0, 5, 5))]))

    def test_dispatch_und_ein_lauf_fuer_alle_klassen(self):
        aufrufe = {'modell': 0, 'stub': 0, 'predict': 0, 'gemerkt': []}
        n = SimpleNamespace(
            _backend='grounding',
            _detect_with_model=lambda q: aufrufe.__setitem__('modell', aufrufe['modell'] + 1) or ('p', 0.8),
            _detect_stub=lambda q: aufrufe.__setitem__('stub', aufrufe['stub'] + 1),
            _class_queries=['Tasse', 'Glas'],
            _predict_current_image=lambda: aufrufe.__setitem__('predict', aufrufe['predict'] + 1) or ['t'],
            _detection_from_results=lambda k, r: ('pose', 0.6) if k == 'Tasse' else None,
            _remember=lambda name, pose, wert: aufrufe['gemerkt'].append((name, pose, wert)))
        self.assertEqual(SemanticPerception._detect(n, 'Tasse'), ('p', 0.8))
        SemanticPerception._scan_cb(n)
        self.assertEqual((aufrufe['modell'], aufrufe['stub'], aufrufe['predict']), (1, 0, 1))
        self.assertEqual(aufrufe['gemerkt'], [('Tasse', 'pose', 0.6)])

    def test_modell_laden(self):
        gebaut = []

        class Erkenner:
            def __init__(self, modell_id, woerter, schwelle, text_schwelle):
                gebaut.append((modell_id, woerter, schwelle, text_schwelle))
                self.geraet = 'cuda'

            def laden(self):
                pass

        n = SimpleNamespace(_model=None, _model_failed=False, _backend='grounding',
                            _model_id='iSEE-Laboratory/llmdet_base', _model_vocabulary=S1_WOERTER,
                            _conf_threshold=0.34, _text_threshold=0.25, get_logger=_Logger)
        logger = _Logger()
        n.get_logger = lambda: logger
        with mock.patch.object(knoten, 'GroundingErkenner', Erkenner):
            modell = SemanticPerception._ensure_model(n)
        self.assertIsInstance(modell, Erkenner)
        self.assertEqual(gebaut, [('iSEE-Laboratory/llmdet_base', S1_WOERTER, 0.34, 0.25)])

    def test_modell_nicht_ladbar_bleibt_fail_closed(self):
        class Kaputt:
            def __init__(self, *a):
                pass

            def laden(self):
                raise RuntimeError('kein Netz')

        logger = _Logger()
        n = SimpleNamespace(_model=None, _model_failed=False, _backend='grounding', _model_id='x/y',
                            _model_vocabulary=['cup'], _conf_threshold=0.34, _text_threshold=0.25,
                            get_logger=lambda: logger)
        with mock.patch.object(knoten, 'GroundingErkenner', Kaputt):
            self.assertIsNone(SemanticPerception._ensure_model(n))
            self.assertIsNone(SemanticPerception._ensure_model(n), 'kein zweiter Versuch')
        self.assertTrue(n._model_failed)
        self.assertTrue(any('kein Netz' in text for art, text in logger.meldungen if art == 'error'))


def _stempel(sec):
    """Mit echtem ROS (KI-Rechner) prueft PointStamped den Typ des Stempels."""
    try:
        from builtin_interfaces.msg import Time
    except ImportError:
        return SimpleNamespace(sec=sec, nanosec=0)
    return Time(sec=sec, nanosec=0)


class Tiefe(unittest.TestCase):
    """Bild 320 x 180, Wand 3 m, Tasse 2 m im Rahmen 100..140 x 50..90, in
    der Rahmenmitte eine Luecke zum Hintergrund (Henkel)."""

    def node(self, art):
        tiefe = np.full((180, 320), 3000, dtype=np.uint16)
        tiefe[50:90, 100:140] = 2000
        tiefe[66:74, 116:124] = 3000
        kopf = SimpleNamespace(stamp=_stempel(100), frame_id='oak_rgb_camera_optical_frame')
        return SimpleNamespace(
            _last_depth=SimpleNamespace(header=kopf), _last_image=SimpleNamespace(header=kopf),
            _camera_info=SimpleNamespace(k=[200.0, 0, 160.0, 0, 200.0, 90.0, 0, 0, 1], header=kopf),
            _last_depth_received_s=1.0, _input_is_fresh=lambda s: True, _max_rgb_depth_skew_s=0.2,
            _depth_array=lambda: tiefe, _depth_scale=0.001, _depth_mode=art, _depth_area_fraction=0.5,
            _depth_percentile=25.0, _camera_frame='oak_rgb_camera_optical_frame',
            get_logger=_Logger)

    def test_mitte_trifft_die_luecke_flaeche_die_tasse(self):
        rahmen = (100.0, 50.0, 140.0, 90.0)
        mitte = SemanticPerception._pixel_to_3d(self.node('mitte'), 120.0, 70.0, rahmen)
        flaeche = SemanticPerception._pixel_to_3d(self.node('flaeche'), 120.0, 70.0, rahmen)
        self.assertAlmostEqual(mitte.point.z, 3.0)
        self.assertAlmostEqual(flaeche.point.z, 2.0)
        self.assertAlmostEqual(flaeche.point.x, (120.0 - 160.0) * 2.0 / 200.0)
        self.assertAlmostEqual(flaeche.point.y, (70.0 - 90.0) * 2.0 / 200.0)

    def test_tiefe_aus_fremder_sicht_gibt_keinen_ort(self):
        """27.12.2026: Die OAK rechnete die Tiefe fuer die rechte Seitenkamera."""
        logger = _Logger()
        n = self.node('flaeche')
        n.get_logger = lambda: logger
        n._last_depth = SimpleNamespace(header=SimpleNamespace(
            stamp=_stempel(100), frame_id='oak_right_camera_optical_frame'))
        self.assertIsNone(SemanticPerception._pixel_to_3d(n, 120.0, 70.0, (100.0, 50.0, 140.0, 90.0)))
        self.assertTrue(any('i_board_socket_id' in text for art, text in logger.meldungen if art == 'error'))

    def test_flaeche_ohne_rahmen_wie_bisher(self):
        punkt = SemanticPerception._pixel_to_3d(self.node('flaeche'), 120.0, 70.0)
        self.assertAlmostEqual(punkt.point.z, 3.0)


class NurZuhoerenBeiSuche(unittest.TestCase):
    """``listen_on_demand``: Die Kamera bleibt still, solange niemand sucht (S-3a)."""

    def setUp(self):
        self.jetzt = 100.0
        uhr = mock.patch.object(knoten.time, 'monotonic', lambda: self.jetzt)
        uhr.start()
        self.addCleanup(uhr.stop)
        pose = mock.patch.object(knoten, 'PoseStamped', lambda: SimpleNamespace(header=SimpleNamespace(frame_id='')))
        pose.start()
        self.addCleanup(pose.stop)
        self.abos, logger = [], _Logger()
        self.n = n = SimpleNamespace(
            _fundbuch=None, _zuhoeren=Zuhoeren(), _bild_abos=[], _image_frames=deque(maxlen=60), _depth_frames=deque(maxlen=60),
            _compressed_input=True, _rgb_topic='/farbe', _depth_topic='/tiefe', _caminfo_topic='/kenndaten',
            _sensor_qos='best effort', _bild_qos='nachfordern', _on_image=None, _on_depth=None, _on_caminfo=None, _global_frame='base_link',
            _live_fallback=False, _recall=lambda klasse: None, get_logger=lambda: logger, logger=logger,
            _last_image=None, _last_image_received_s=0.0, _max_input_age_s=10.0, _max_rgb_depth_skew_s=0.2,
            _ensure_model=lambda: SimpleNamespace(erkenne=lambda bild: [bild]), _backend='grounding',
            create_subscription=lambda typ, thema, rueckruf, qos: self.abos.append(thema) or self.qos.append(qos) or thema)
        self.qos = []
        n.destroy_subscription = self.abos.remove
        n._rgb_array = lambda: n._last_image.name
        for name in ('_bilder_abonnieren', '_zuhoer_takt', '_bild_merken', '_refresh_input_pair', '_input_is_fresh',
                     '_predict_current_image', '_on_get_object_pose'):
            setattr(n, name, types.MethodType(getattr(SemanticPerception, name), n))

    def frage(self):
        self.n._on_get_object_pose(SimpleNamespace(class_name='Tasse'), SimpleNamespace())

    def bild(self, name, sekunde):
        kopf = SimpleNamespace(stamp=SimpleNamespace(sec=sekunde, nanosec=0))
        frames = {'farbe': self.n._image_frames, 'tiefe': self.n._depth_frames}[name]
        self.n._bild_merken(name, frames, SimpleNamespace(name=f'{name} {sekunde}', header=kopf))

    def test_erst_die_anfrage_schaltet_die_bilder_ein(self):
        self.n._zuhoer_takt()
        self.assertEqual(self.abos, [])
        self.frage()
        self.n._zuhoer_takt()
        self.assertEqual(self.abos, ['/farbe', '/tiefe', '/kenndaten'])
        self.assertEqual(self.qos, ['nachfordern', 'nachfordern', 'best effort'], 'die Kenndaten passen zu jeder Kamera')
        self.jetzt += 9.0
        self.frage()
        self.bild('farbe', 50)
        self.bild('tiefe', 50)
        self.assertIsNotNone(self.n._predict_current_image())
        self.jetzt += 9.0
        self.n._zuhoer_takt()
        self.assertEqual(len(self.abos), 3, 'die zweite Anfrage haelt sie wach')
        self.jetzt += 1.1
        self.n._zuhoer_takt()
        self.assertEqual((self.abos, self.n._bild_abos), ([], []))
        self.assertIn('Suche beendet: 19 s zugehoert', self.n.logger.meldungen[-1][1])

    def test_jedes_bild_nur_einmal_und_keins_aus_der_vorigen_suche(self):
        self.frage()
        self.n._zuhoer_takt()
        self.bild('farbe', 50)
        self.assertIsNone(self.n._predict_current_image(), 'die Tiefe fehlt noch')
        self.jetzt += 4.0                           # sie kommt 4 s nach der Farbe, wie im langsamen WLAN
        self.bild('tiefe', 50)
        self.assertEqual(self.n._predict_current_image(), ['farbe 50'])
        self.assertIsNone(self.n._predict_current_image())
        self.jetzt += 7.0
        self.n._zuhoer_takt()
        self.assertEqual(self.abos, [])
        self.bild('farbe', 51)
        self.bild('tiefe', 51)
        self.frage()
        self.n._zuhoer_takt()
        self.assertIsNone(self.n._predict_current_image(), 'die Bilder sind aus der vorigen Suche')

    def test_auf_abruf_immer_nur_ein_bildpaar(self):
        self.n._zuhoeren, gefragt = Abruf(), []
        self.n._abruf_pub = SimpleNamespace(publish=gefragt.append)
        self.n._bilder_abonnieren()
        self.n._zuhoer_takt()
        self.assertEqual(gefragt, [], 'niemand sucht')
        self.frage()
        for _ in range(3):
            self.n._zuhoer_takt()
        self.assertEqual(len(gefragt), 1)
        self.bild('farbe', 50)
        self.bild('tiefe', 50)
        self.assertEqual(self.n._predict_current_image(), ['farbe 50'])
        self.n._zuhoer_takt()
        self.assertEqual(len(gefragt), 2, 'erst nach dem Auswerten das naechste')
        self.jetzt += 60.0
        self.n._zuhoer_takt()
        self.assertEqual((len(gefragt), len(self.abos)), (2, 3), 'die Abos bleiben, es kommt ja nichts von selbst')

    def test_ohne_schalter_wie_bisher(self):
        self.n._zuhoeren = None
        self.frage()
        self.n._bilder_abonnieren()
        self.bild('farbe', 50)
        self.bild('tiefe', 50)
        self.assertEqual(self.n._predict_current_image(), ['farbe 50'])
        self.assertEqual(self.n._predict_current_image(), ['farbe 50'])
        produktiv = yaml.safe_load((PAKET / 'config' / 'semantic_perception_params.yaml').read_text(encoding='utf-8'))
        self.assertNotIn('listen_on_demand', produktiv['semantic_perception']['ros__parameters'])


class FundeAufDerKarte(unittest.TestCase):
    """``find_log`` (S-3b): Was darf ins Fundbuch, wann hoert er zu, und was antwortet der Dienst?"""

    KARTE = 'a' * 64
    TASSE = ('mug', 0.7, (200, 300, 240, 340))

    def setUp(self):
        for name, ersatz in (('PoseStamped', lambda: SimpleNamespace(
                header=SimpleNamespace(frame_id='', stamp=None), pose=SimpleNamespace(
                    position=SimpleNamespace(), orientation=SimpleNamespace()))),
                             ('Time', lambda nanoseconds: SimpleNamespace(ns=nanoseconds, to_msg=lambda: nanoseconds)),
                             ('String', lambda data: SimpleNamespace(data=data)),
                             ('time', SimpleNamespace(time=lambda: self.jetzt, monotonic=lambda: self.jetzt))):
            flicken = mock.patch.object(knoten, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        self.jetzt, self.lage, self.gesendet, self.abos, logger = 5000.0, lambda t: (1.0, 0.0), [], [], _Logger()
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.ordner = Path(ordner.name)

        def tf(ziel, quelle, zeit):
            if zeit.ns > self.stempel.sec * 10**9 + 7:
                raise RuntimeError('in der Zukunft')
            x, w = self.lage(zeit.ns / 1e9)
            return SimpleNamespace(transform=SimpleNamespace(
                translation=SimpleNamespace(x=x, y=2.0), rotation=SimpleNamespace(x=0.0, y=0.0, z=w, w=(1 - w * w) ** 0.5)))
        self.stempel = SimpleNamespace(sec=1798673100, nanosec=0)      # echte Groesse: Als Kommazahl fehlen die Nanosekunden
        self.n = n = SimpleNamespace(
            _fundbuch=Fundbuch(self.ordner), _standort=Standort(), _fund_meldung=None, _fund_neu=True, _fund_gewarnt=-60.0,
            _fund_bilder=0, _fund_erkannt={}, _fund_lage=None, _rgb_array=lambda: np.zeros((360, 640, 3), np.uint8),
            _zuhoeren=Zuhoeren(), _bild_abos=[], _image_frames=deque(), _depth_frames=deque(),
            _global_frame='map', _robot_frame='base_link', _backend='grounding', _live_fallback=True,
            _tf_buffer=SimpleNamespace(lookup_transform=tf, get_latest_common_time=lambda *_: SimpleNamespace(
                nanoseconds=self.stempel.sec * 10**9 + 7)),
            _class_queries=['Tasse', 'Flasche'], _last_depth=SimpleNamespace(header=SimpleNamespace(stamp=self.stempel)),
            get_logger=lambda: logger, logger=logger, _camera_info=SimpleNamespace(k=[500.0]),
            _model_prompt_for_class={'Tasse': 'cup|mug', 'Flasche': 'bottle'}.get,
            _funde_pub=SimpleNamespace(publish=lambda m: self.gesendet.append(json.loads(m.data))),
            _bilder_abonnieren=lambda: self.abos.append(1) or n._bild_abos.append('bilder'),
            destroy_subscription=lambda _: self.abos.pop(),
            _pixel_to_3d=lambda u, v, rect: SimpleNamespace(header=knoten.PointStamped().header, point=SimpleNamespace(x=u / 100, y=v / 100, z=1.0)),
            _to_global=lambda p: SimpleNamespace(pose=SimpleNamespace(position=SimpleNamespace(x=p.point.x, y=p.point.y, z=0.8))))
        for name in ('_on_standort', '_on_raeume', '_hindernis_jetzt', '_bewegung', '_fund_hindernis', '_ort_auf_karte',
                     '_funde_eintragen', '_fund_bild', '_funde_melden', '_fund_als_pose', '_zuhoer_takt', '_canonical_class', '_recall',
                     '_on_get_object_pose'):
            setattr(n, name, types.MethodType(getattr(SemanticPerception, name), n))
        n._detect = lambda query: self.fail('ungepruefter Treffer als Fund')

    def standort(self, zeit, bereit=True, karte=KARTE):
        self.n._on_standort(SimpleNamespace(data=json.dumps(
            {'time': zeit, 'ready': bereit, 'map_fingerprint': karte, 'reasons': ['Stelle nicht eindeutig']})))

    def raeume(self, karte=KARTE):
        self.n._on_raeume(SimpleNamespace(data=json.dumps({'semantic_map': {
            'map_ref': {'name': 'wohnung', 'fingerprint': karte}, 'rooms': [{'id': 'k', 'name': 'Kueche', 'polygon': [
                {'x': 0, 'y': 0}, {'x': 9, 'y': 0}, {'x': 9, 'y': 9}, {'x': 0, 'y': 9}]}]}})))

    def weiter(self):
        """Eine Sekunde vergeht, die Fahrsoftware meldet ihren Standort, der Knoten tut seinen Takt."""
        self.stempel.sec += 1
        self.jetzt += 1.0
        self.standort(float(self.stempel.sec))
        self.n._zuhoer_takt()

    def bild(self, *rahmen):
        self.weiter()
        self.n._funde_eintragen(list(rahmen))

    def grund(self):
        return self.gesendet[-1]['standort_grund']

    def frage(self):
        return self.n._on_get_object_pose(SimpleNamespace(class_name='Tasse'), SimpleNamespace())

    def test_drei_bilder_ein_fund_mit_raum(self):
        self.raeume()
        for _ in range(3):
            self.bild(self.TASSE, ('cup', 0.6, (201, 301, 239, 345)), ('mug', 0.5, (400, 300, 440, 340)),
                      ('bottle', 0.9, (600, 300, 640, 340)))
        self.assertEqual(sorted((f['gegenstand'], f['raum'], f['gesehen']) for f in self.gesendet[-1]['funde']),
                         [('Flasche', 'Kueche', 3), ('Tasse', 'Kueche', 3), ('Tasse', 'Kueche', 3)])
        antwort = self.frage()
        self.assertTrue(antwort.found)
        self.assertEqual((antwort.pose.header.frame_id, antwort.pose.header.stamp), ('map', 5003 * 10**9))
        self.assertEqual((self.gesendet[-1]['roboter_raum'], self.gesendet[-1]['bilder']), ('Kueche', 3))
        import cv2
        bilder = sorted((self.ordner / 'bilder').glob('*.jpg'))
        self.assertEqual(len(bilder), 3, 'je Fund ein Ausschnitt')
        self.assertLess(cv2.imread(str(bilder[0])).shape[1], 320, 'nicht das ganze Bild')
        texte = ' '.join(t for _, t in self.n.logger.meldungen)
        self.assertIn('Fund 1: ', texte)
        self.assertNotRegex(texte, r'\(-?\d+\.\d+, ', 'keine Orte der Wohnung im Protokoll')
        tasse = min(self.n._fundbuch.funde('Tasse'), key=lambda f: f['x'])
        self.assertAlmostEqual(((tasse['x'] - 2.2) ** 2 + (tasse['y'] - 3.2) ** 2) ** 0.5, 0.04, places=3,
                               msg='eine halbe Breite hinter der Vorderseite (40 Pixel, 1 m, f 500)')

    def test_was_nicht_zaehlt(self):
        self.bild(self.TASSE)
        self.assertEqual(self.grund(), 'noch keine Karte mit Raeumen empfangen')
        self.raeume('b' * 64)
        self.bild(self.TASSE)
        self.assertIn('nicht zur selben Karte', self.grund())
        self.raeume()
        for lage in (lambda t: (1.0 + 0.05 * t, 0.0), lambda t: (1.0, 0.05 * (t % 2))):
            self.lage = lage
            self.bild(self.TASSE)
            self.assertEqual(self.grund(), 'Amadeus bewegt sich')

        def keine(t):
            raise RuntimeError('extrapolation')
        self.lage = keine
        self.bild(self.TASSE)
        self.assertEqual(self.grund(), 'Lage des Roboters auf der Karte fehlt')
        self.lage = lambda t: (1.0, 0.0)
        self.weiter()
        self.standort(self.stempel.sec + 0.2, bereit=False)
        self.n._funde_eintragen([self.TASSE])
        self.assertIn('Stelle nicht eindeutig', self.grund())
        self.weiter()
        self.stempel.sec -= 1
        self.n._funde_eintragen([self.TASSE])
        self.assertEqual(self.grund(), 'Bild und sicherer Standort passen zeitlich nicht zusammen')
        self.stempel.sec += 1
        self.assertEqual(self.n._fundbuch._funde, [], 'nichts davon ist eingetragen')
        self.assertFalse(self.frage().found)
        self.bild(self.TASSE)
        self.assertEqual((self.grund(), self.n._fundbuch._funde[0]['gesehen']), ('', 1))

    def test_erkannt_aber_ohne_ort_geht_nicht_still_verloren(self):
        self.raeume()
        self.n._pixel_to_3d = lambda *_: None           # etwa keine gueltige Tiefe
        for _ in range(4):
            self.bild(self.TASSE, self.TASSE)
        letzte = self.gesendet[-1]
        self.assertEqual((letzte['bilder'], letzte['erkannt'], letzte['funde']), (4, {'Tasse': 4}, []))

    def test_dreht_er_sich_zur_standortsuche_bewegt_er_sich(self):
        self.raeume()
        self.weiter()
        self.lage = lambda t: (1.0, 0.05 * (t % 2))
        self.stempel.sec += 1
        self.jetzt += 1.0
        self.standort(float(self.stempel.sec), bereit=False)
        self.n._zuhoer_takt()
        self.assertEqual(self.grund(), 'Amadeus bewegt sich', 'nicht: Standort nicht sicher')
        self.jetzt += 60.0
        self.n._zuhoer_takt()
        self.assertEqual(self.grund(), 'keine frische Meldung zum Standort', 'die alte Lage sagt dann nichts')

    def test_meldet_ob_jemand_fragt(self):
        self.raeume()
        self.weiter()
        self.assertFalse(self.gesendet[-1]['gesucht'])
        self.frage()
        self.weiter()
        self.assertTrue(self.gesendet[-1]['gesucht'])
        for _ in range(11):
            self.weiter()
        self.assertFalse(self.gesendet[-1]['gesucht'])

    def test_kamera_nur_im_stand_und_bei_sicherem_standort(self):
        self.raeume()
        self.weiter()
        self.assertEqual(self.abos, [], 'niemand sucht')
        self.frage()
        self.weiter()
        self.assertEqual(self.abos, [1])
        self.lage = lambda t: (1.0 + 0.05 * t, 0.0)
        self.weiter()
        self.assertEqual((self.abos, self.n._bild_abos), ([], []), 'in der Fahrt still')
        self.lage = lambda t: (1.0, 0.0)
        self.weiter()
        self.assertEqual(self.abos, [1], 'nach dem Anhalten weiter')
        self.jetzt += 6.0
        self.n._zuhoer_takt()
        self.assertEqual((self.abos, self.grund()), ([], 'keine frische Meldung zum Standort'))

    def test_gleiches_nicht_zweimal_melden_und_selten_warnen(self):
        self.raeume()
        self.weiter()
        vorher = len(self.gesendet)
        for i in range(5):
            self.raeume()
            self.weiter()
        self.assertEqual(len(self.gesendet), vorher)
        for i in range(20):
            self.jetzt += 0.2
            self.n._on_standort(SimpleNamespace(data=json.dumps({'time': 1.0, 'ready': False, 'reasons': [f'Abstand 1,{i}']})))
            self.n._zuhoer_takt()
        self.assertEqual(self.gesendet[-1]['standort_grund'], 'Standort nicht sicher (Abstand 1,19)')
        self.assertEqual(sum('kein Fund moeglich' in t for _, t in self.n.logger.meldungen), 1)

    def test_parameterdatei_aendert_nur_die_karte(self):
        daten = yaml.safe_load((PAKET / 'config' / 'semantic_perception_karte_params.yaml').read_text(encoding='utf-8'))
        self.assertEqual(daten['/**']['ros__parameters'], {
            'global_frame': 'map', 'find_log': True, 'find_log_directory': '~/.local/share/amadeus/funde',
            'robot_frame_height_m': 0.09, 'image_request_topic': '/ki_sehen/bilder/anfordern',
            'rgb_topic': '/ki_sehen/bilder/farbe', 'depth_topic': '/ki_sehen/bilder/tiefe'})


class ParameterS2(unittest.TestCase):
    def setUp(self):
        daten = yaml.safe_load((PAKET / 'config' / 'semantic_perception_s2_params.yaml').read_text(encoding='utf-8'))
        self.p = daten['/**']['ros__parameters']

    def test_wie_in_s1_gemessen(self):
        self.assertEqual((self.p['model_backend'], self.p['model_id']), ('grounding', 'iSEE-Laboratory/llmdet_base'))
        self.assertEqual((self.p['confidence_threshold'], self.p['text_threshold']), (0.34, 0.25))
        from semantic_perception.erkennung import baue_prompt_map, vokabular
        self.assertEqual(vokabular(self.p['model_class_prompts']), S1_WOERTER)
        self.assertEqual(baue_prompt_map(self.p['class_queries'], self.p['model_class_prompts'])['tasse'], 'cup|mug')

    def test_stoert_den_dienst_amadeus_ki_nicht(self):
        produktiv = yaml.safe_load((PAKET / 'config' / 'semantic_perception_params.yaml').read_text(encoding='utf-8'))
        produktiv = produktiv['semantic_perception']['ros__parameters']
        self.assertNotEqual(self.p['service_name'], produktiv['service_name'])
        self.assertFalse(self.p['publish_catalog'])
        self.assertNotIn('catalog_topic', self.p)

    def test_massstab_der_tiefe_ist_eine_kleine_berichtigung(self):
        """Millimeter in Meter, dazu der gemessene Fehler der Kamera; mehr als 10 % waere ein Schreibfehler."""
        self.assertAlmostEqual(self.p['depth_scale'], 0.001, delta=0.0001)
        self.assertNotEqual(self.p['depth_scale'], 0.001, 'S-2: Die Kamera von Amadeus misst 3,6 % zu weit')

    def test_probe_im_stand(self):
        self.assertEqual(self.p['global_frame'], 'base_link')
        self.assertEqual(self.p['depth_mode'], 'flaeche')
        self.assertTrue(self.p['compressed_input'])
        self.assertEqual((self.p['rgb_topic'], self.p['depth_topic'], self.p['camera_info_topic']),
                         ('/oak/rgb/image_raw/compressed', '/oak/stereo/image_raw/compressed',
                          '/oak/rgb/camera_info'), 'direkt vom Kameratreiber, ohne Weitergabe (S-3a)')
        self.assertIn(self.p['depth_mode'], knoten.TIEFEN_ARTEN)

    def test_langsames_wlan(self):
        """Nur zuhoeren, wenn jemand sucht, und Farbbilder aufheben, bis die Tiefe da ist (S-3a)."""
        self.assertIs(self.p['listen_on_demand'], True)
        self.assertGreater(self.p['max_input_age_s'], 2 * self.p['listen_max_lag_s'])
        self.assertGreaterEqual(self.p['input_pair_queue_size'], 5 * self.p['max_input_age_s'], '5 Farbbilder je s')


if __name__ == '__main__':
    unittest.main()

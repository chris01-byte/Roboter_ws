"""Modell-Anbindungen: Angaben, Attrappe und die Aufrufe der Bibliotheken.

Die echten Bibliotheken sind hier nicht nötig: Nachbauten in ``sys.modules``
halten fest, wie ultralytics und transformers aufgerufen werden.
"""
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from hilfe import FEHLT, MitOrdner, grafikkarte_nachgestellt, module_ersetzen, ohne_grafikkarte

from sehen import modelle
from sehen.modelle import (MIN_WERT, Attrappe, GroundingDino, ModellFehler, Yoloe, YoloWelt, gemessen,
                           modell_aus_angabe, wort_zuordnen)

WOERTER = ['cup', 'mug', 'remote control']


class Angaben(MitOrdner):
    def test_ultralytics(self):
        m = modell_aus_angabe('yoloworld')
        self.assertIsInstance(m, YoloWelt)
        self.assertEqual((m.gewicht, m.groesse, m.angabe), ('yolov8s-worldv2.pt', None, 'yoloworld:yolov8s-worldv2.pt'))
        m = modell_aus_angabe('yoloe:yoloe-26l-seg.pt@1280')
        self.assertIsInstance(m, Yoloe)
        self.assertEqual((m.gewicht, m.groesse, m.angabe), ('yoloe-26l-seg.pt', 1280, 'yoloe:yoloe-26l-seg.pt@1280'))

    def test_transformers(self):
        self.assertEqual(modell_aus_angabe('gdino').modell_id, 'IDEA-Research/grounding-dino-tiny')
        self.assertEqual(modell_aus_angabe('gdino:base').angabe, 'gdino:base')
        self.assertEqual(modell_aus_angabe('llmdet:large').modell_id, 'iSEE-Laboratory/llmdet_large')
        eigen = modell_aus_angabe('gdino:openmmlab-community/mm_grounding_dino_tiny_o365v1_goldg_v3det')
        self.assertEqual(eigen.angabe, 'gdino:openmmlab-community/mm_grounding_dino_tiny_o365v1_goldg_v3det')

    def test_unbrauchbare_angaben(self):
        for angabe in ('', 'gpt', 'yoloworld:modell.onnx', 'yoloe:a.pt@1000', 'yoloe:a.pt@x',
                       'yoloworld:../../etc/x.pt@99999', 'gdino:riesig', 'llmdet:a/b/c',
                       'attrappe', 'attrappe:2', 'attrappe:x'):
            with self.subTest(angabe), self.assertRaises(SystemExit):
                modell_aus_angabe(angabe, None if angabe == 'attrappe' else self.satz())

    def test_attrappe(self):
        satz = self.satz()
        m = modell_aus_angabe('attrappe:0.5:0.25', satz)
        self.assertEqual((m.treffquote, m.falschquote, m.angabe), (0.5, 0.25, 'attrappe:0.5:0.25'))


class AttrappeTest(MitOrdner):
    def test_vollkommene_attrappe_findet_alles_und_bleibt_gleich(self):
        satz = self.satz()
        m = Attrappe(satz)
        m.vorbereiten(satz.woerter())
        for bild in satz.bilder:
            treffer = m.erkenne(satz.ordner / bild.datei)
            self.assertEqual(len(treffer), len(bild.objekte))
            self.assertEqual(treffer, m.erkenne(satz.ordner / bild.datei))
            for wort, wert, _ in treffer:
                self.assertEqual(wort, 'cup')
                self.assertTrue(0.5 < wert < 1.0)
        self.assertEqual(m.erkenne(satz.ordner / 'unbekannt.png'), [])

    def test_schwache_attrappe_verliert_und_erfindet(self):
        satz = self.satz(plan=[(1.0, 1)] * 40 + [(0.0, 0)] * 40)
        m = Attrappe(satz, 0.5, 0.5)
        gefunden = sum(len(m.erkenne(satz.ordner / b.datei)) for b in satz.bilder[:40])
        erfunden = sum(len(m.erkenne(satz.ordner / b.datei)) for b in satz.bilder[40:])
        self.assertTrue(8 < erfunden < 32)
        self.assertTrue(gefunden < 60)

    def test_zeit_wird_gemessen(self):
        satz = self.satz()
        treffer, sekunden = gemessen(Attrappe(satz), satz.ordner / satz.bilder[0].datei)
        self.assertEqual(len(treffer), 1)
        self.assertTrue(0 <= sekunden < 1)

    def test_zeitmessung_laedt_kein_torch(self):
        """Gefunden am KI-Rechner (20.12.2026): Das erste Laden von torch dauert
        Sekunden. Es darf nicht in der gemessenen Zeit landen."""
        satz = self.satz()
        with module_ersetzen({'torch': FEHLT}):
            echtes_import = __import__

            def kein_torch(name, *a, **k):
                if name == 'torch':
                    raise AssertionError('torch darf hier nicht geladen werden')
                return echtes_import(name, *a, **k)

            with mock.patch('builtins.__import__', side_effect=kein_torch):
                gemessen(Attrappe(satz), satz.ordner / satz.bilder[0].datei)
                gpu = Attrappe(satz)
                gpu.nutzt_grafikkarte = True
                gemessen(gpu, satz.ordner / satz.bilder[0].datei)

    def test_mit_grafikkarte_wird_nur_bei_gpu_modellen_gewartet(self):
        satz = self.satz()
        aufrufe = []
        with grafikkarte_nachgestellt(aufrufe=aufrufe):
            gemessen(Attrappe(satz), satz.ordner / satz.bilder[0].datei)
            self.assertEqual(aufrufe, [])
            gpu = Attrappe(satz)
            gpu.nutzt_grafikkarte = True
            gemessen(gpu, satz.ordner / satz.bilder[0].datei)
        self.assertEqual(aufrufe, ['warten'])


class Wort(unittest.TestCase):
    def test_zuordnen(self):
        self.assertEqual(wort_zuordnen('cup', WOERTER), 'cup')
        self.assertEqual(wort_zuordnen(' Remote  Control ', WOERTER), 'remote control')
        self.assertEqual(wort_zuordnen('cup mug', WOERTER), 'cup')
        self.assertEqual(wort_zuordnen('a remote control cup', WOERTER), 'remote control')
        self.assertIsNone(wort_zuordnen('cupboard', WOERTER))
        self.assertIsNone(wort_zuordnen('', WOERTER))


# ---------------------------------------------------------------- ultralytics nachgebaut

class _Zahl:
    def __init__(self, *werte):
        self.werte = list(werte)

    def __getitem__(self, i):
        wert = self.werte[i]
        return _Zahl(*wert) if isinstance(wert, (list, tuple)) else wert

    def tolist(self):
        return self.werte


def _box(nummer, wert, rahmen):
    return types.SimpleNamespace(cls=_Zahl(float(nummer)), conf=_Zahl(wert), xyxy=_Zahl(rahmen))


def _nachbau_ultralytics(protokoll):
    class _Modell:
        def __init__(self, pfad):
            protokoll.append(('laden', pfad, os.getcwd()))

        def set_classes(self, woerter, einbettung=None):
            protokoll.append(('woerter', list(woerter), einbettung))

        def get_text_pe(self, woerter):
            return ('einbettung', tuple(woerter))

        def predict(self, bild, **zusatz):
            protokoll.append(('predict', bild, zusatz))
            return [types.SimpleNamespace(boxes=[_box(0, 0.9, [1, 2, 30, 40]), _box(2, 0.2, [5, 5, 9, 9]),
                                                 _box(7, 0.8, [0, 0, 1, 1])]),
                    types.SimpleNamespace(boxes=None)]

    return types.SimpleNamespace(YOLOWorld=_Modell, YOLOE=_Modell)


class Ultralytics(MitOrdner):
    def setUp(self):
        super().setUp()
        self.protokoll = []
        gewichte = mock.patch.object(modelle, 'GEWICHTE_ORDNER', self.ordner / 'gewichte')
        gewichte.start()
        self.addCleanup(gewichte.stop)
        for kontext in (module_ersetzen({'ultralytics': _nachbau_ultralytics(self.protokoll)}), ohne_grafikkarte()):
            kontext.__enter__()
            self.addCleanup(kontext.__exit__, None, None, None)

    def test_yoloworld_wie_im_knoten(self):
        vorher = os.getcwd()
        m = YoloWelt('yolov8s-worldv2.pt')
        m.vorbereiten(WOERTER)
        self.assertEqual(os.getcwd(), vorher, 'der Arbeitsordner ist wieder der alte')
        art, pfad, ordner_beim_laden = self.protokoll[0]
        self.assertEqual(pfad, str(self.ordner / 'gewichte' / 'yolov8s-worldv2.pt'))
        self.assertEqual(Path(ordner_beim_laden).resolve(), (self.ordner / 'gewichte').resolve(),
                         'Hilfsdateien der Bibliothek landen im Gewichte-Ordner, nicht im Repository')
        self.assertEqual(self.protokoll[1], ('woerter', WOERTER, None))
        treffer = m.erkenne(Path('foto.jpg'))
        self.assertEqual(treffer, [('cup', 0.9, (1.0, 2.0, 30.0, 40.0)), ('remote control', 0.2, (5.0, 5.0, 9.0, 9.0))])
        art, bild, zusatz = self.protokoll[2]
        self.assertTrue(Path(bild).is_absolute())
        self.assertEqual(zusatz, {'conf': MIN_WERT, 'verbose': False})
        m.schliessen()
        with self.assertRaises(ModellFehler):
            m.erkenne(Path('foto.jpg'))

    def test_yoloe_setzt_woerter_mit_einbettung_und_bildgroesse(self):
        m = Yoloe('yoloe-26s-seg.pt', 1280)
        m.vorbereiten(WOERTER)
        self.assertEqual(self.protokoll[1], ('woerter', WOERTER, ('einbettung', tuple(WOERTER))))
        m.erkenne(Path('foto.jpg'))
        self.assertEqual(self.protokoll[2][2], {'conf': MIN_WERT, 'verbose': False, 'imgsz': 1280})

    def test_eigene_gewichtsdatei_bleibt_wo_sie_ist(self):
        eigene = self.ordner / 'mein.pt'
        eigene.write_bytes(b'x')
        m = YoloWelt(str(eigene))
        m.vorbereiten(WOERTER)
        self.assertEqual(self.protokoll[0][1], str(eigene.resolve()))

    def test_bibliothek_fehlt(self):
        with module_ersetzen({'ultralytics': None}):
            with self.assertRaisesRegex(ModellFehler, 'pip install ultralytics'):
                YoloWelt('yolov8s-worldv2.pt').vorbereiten(WOERTER)

    def test_alte_bibliothek_ohne_yoloe(self):
        with module_ersetzen({'ultralytics': types.SimpleNamespace()}):
            with self.assertRaisesRegex(ModellFehler, 'upgrade'):
                Yoloe('yoloe-11s-seg.pt').vorbereiten(WOERTER)

    def test_fehler_beim_laden_wird_klartext(self):
        def kaputt(pfad):
            raise RuntimeError('Netz weg')
        with module_ersetzen({'ultralytics': types.SimpleNamespace(YOLOWorld=kaputt)}):
            with self.assertRaisesRegex(ModellFehler, 'Netz weg'):
                YoloWelt('yolov8s-worldv2.pt').vorbereiten(WOERTER)


# ---------------------------------------------------------------- transformers nachgebaut

def _nachbau_transformers(protokoll, schluessel='text_labels'):
    class _Eingabe(dict):
        input_ids = 'ids'

        def to(self, geraet):
            protokoll.append(('eingabe.to', geraet))
            return self

    class _Prozessor:
        @classmethod
        def from_pretrained(cls, name):
            protokoll.append(('prozessor', name))
            return cls()

        def __call__(self, images, text, return_tensors):
            protokoll.append(('aufruf', text, return_tensors, (images.width, images.height)))
            return _Eingabe()

        def post_process_grounded_object_detection(self, ausgabe, input_ids, **zusatz):
            protokoll.append(('nach', input_ids, zusatz))
            return [{'scores': _Zahl(0.8, 0.4, 0.3), 'boxes': _Zahl([1, 2, 3, 4], [5, 6, 7, 8], [0, 0, 2, 2]),
                     schluessel: ['remote control', 'cup mug', 'sofa']}]

    class _Modell:
        @classmethod
        def from_pretrained(cls, name):
            protokoll.append(('modell', name))
            return cls()

        def to(self, geraet):
            return self

        def eval(self):
            return self

        def __call__(self, **eingabe):
            return 'ausgabe'

    class _OhneGradient:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False),
                                  no_grad=_OhneGradient)

    class _Foto:
        width, height = 640, 360

        def convert(self, art):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    bild = types.ModuleType('PIL.Image')
    bild.open = lambda pfad: _Foto()
    pil = types.ModuleType('PIL')
    pil.Image = bild
    return {'torch': torch, 'PIL': pil, 'PIL.Image': bild,
            'transformers': types.SimpleNamespace(AutoProcessor=_Prozessor,
                                                  AutoModelForZeroShotObjectDetection=_Modell)}


class Transformers(unittest.TestCase):
    def _lauf(self, schluessel):
        protokoll = []
        with module_ersetzen(_nachbau_transformers(protokoll, schluessel)):
            m = GroundingDino('IDEA-Research/grounding-dino-tiny')
            m.vorbereiten(WOERTER)
            treffer = m.erkenne(Path('foto.jpg'))
            m.schliessen()
        return protokoll, treffer

    def test_aufruf_und_zuordnung(self):
        protokoll, treffer = self._lauf('text_labels')
        self.assertEqual(treffer, [('remote control', 0.8, (1.0, 2.0, 3.0, 4.0)), ('cup', 0.4, (5.0, 6.0, 7.0, 8.0))],
                         'unbekannte Wörter wie „sofa“ fallen weg')
        self.assertIn(('aufruf', [WOERTER], 'pt', (640, 360)), protokoll)
        nach = next(e for e in protokoll if e[0] == 'nach')
        self.assertEqual(nach[1], 'ids')
        self.assertEqual(nach[2], {'threshold': MIN_WERT, 'text_threshold': modelle.TEXT_SCHWELLE,
                                   'target_sizes': [(360, 640)]})

    def test_aeltere_bibliothek_nennt_die_texte_labels(self):
        _, treffer = self._lauf('labels')
        self.assertEqual([t[0] for t in treffer], ['remote control', 'cup'])

    def test_bibliothek_fehlt(self):
        # torch nachgestellt: Sonst lüde vorbereiten() hier das echte torch.
        with module_ersetzen({'transformers': None}), ohne_grafikkarte():
            with self.assertRaisesRegex(ModellFehler, 'pip install transformers'):
                GroundingDino('IDEA-Research/grounding-dino-tiny').vorbereiten(WOERTER)

    def test_vor_dem_laden_kein_erkennen(self):
        with self.assertRaises(ModellFehler):
            GroundingDino('a/b').erkenne(Path('foto.jpg'))


class Speicher(unittest.TestCase):
    def test_ohne_grafikkarte_keine_messung(self):
        ohne = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False))
        with module_ersetzen({'torch': ohne}):
            self.assertIsNone(modelle.speicher_spitze_mib())
            self.assertIsNone(modelle.grafikkarte())
            modelle.speicher_ruecksetzen()
        with module_ersetzen({'torch': FEHLT}):
            self.assertIsNone(modelle.speicher_spitze_mib())

    def test_mit_grafikkarte(self):
        rufe = []
        cuda = types.SimpleNamespace(is_available=lambda: True, get_device_name=lambda n: 'RTX 3090',
                                     empty_cache=lambda: rufe.append('leer'),
                                     reset_peak_memory_stats=lambda: rufe.append('zurück'),
                                     max_memory_reserved=lambda: 3 * 1024 * 1024 * 1024,
                                     synchronize=lambda: rufe.append('warten'))
        with module_ersetzen({'torch': types.SimpleNamespace(cuda=cuda)}):
            modelle.speicher_ruecksetzen()
            self.assertEqual(modelle.speicher_spitze_mib(), 3072.0)
            self.assertEqual(modelle.grafikkarte(), 'RTX 3090')
        self.assertEqual(rufe, ['leer', 'zurück'])



class KeinTorchLaden(unittest.TestCase):
    """Befund vom KI-Rechner (20.12.2026): torch lässt sich in einem Prozess nur
    einmal laden. Der Code lädt es deshalb nie selbst, und die Tests tauschen
    die Modulliste nie als Ganzes aus."""

    def test_speicherfunktionen_laden_kein_torch(self):
        echtes_import = __import__

        def kein_torch(name, *a, **k):
            if name == 'torch':
                raise AssertionError('torch darf hier nicht geladen werden')
            return echtes_import(name, *a, **k)

        with module_ersetzen({'torch': FEHLT}), mock.patch('builtins.__import__', side_effect=kein_torch):
            modelle.speicher_ruecksetzen()
            self.assertIsNone(modelle.speicher_spitze_mib())
            self.assertIsNone(modelle.grafikkarte())
            modelle._warten_bis_fertig()

    def test_tests_tauschen_die_modulliste_nie_als_ganzes(self):
        ordner = Path(__file__).resolve().parent
        verboten = 'patch.dict(' + 'sys.modules'
        verboten2 = "patch.dict('" + "sys.modules'"
        for datei in sorted(ordner.glob('*.py')):
            text = datei.read_text(encoding='utf-8')
            with self.subTest(datei.name):
                self.assertNotIn(verboten, text, 'module_ersetzen aus hilfe.py nehmen')
                self.assertNotIn(verboten2, text, 'module_ersetzen aus hilfe.py nehmen')


if __name__ == '__main__':
    unittest.main()

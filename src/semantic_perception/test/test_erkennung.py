"""Erkennung ohne ROS: Wortgruppen, Tiefe ueber die Flaeche, GroundingErkenner.

Laeuft ohne ROS, ohne Grafikkarte und ohne Netz. torch, transformers und PIL
sind nachgebaut. numpy wird fuer die Flaechentiefe gebraucht.
"""
import contextlib
import sys
import types
import unittest

from semantic_perception import erkennung as e

try:
    import numpy as np
except ImportError:                       # pragma: no cover - im CI installiert
    np = None

FEHLT = object()

# Wortliste der Messung aus S-1 (ki_sehen/STATUS.md, 21.12.2026), in dieser Reihenfolge.
S1_WOERTER = ['cup', 'mug', 'bottle', 'drinking glass', 'bowl', 'remote control', 'apple',
              'knife', 'fork', 'plate', 'lamp', 'spoon', 'can', 'tin can']


@contextlib.contextmanager
def module_ersetzen(ersatz):
    """Nur die genannten Eintraege in sys.modules tauschen und genau sie
    zuruecksetzen (torch laesst sich je Prozess nur einmal laden)."""
    vorher = {name: sys.modules.get(name, FEHLT) for name in ersatz}
    try:
        for name, modul in ersatz.items():
            if modul is FEHLT:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = modul
        yield
    finally:
        for name, alt in vorher.items():
            if alt is FEHLT:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = alt


class Wortgruppen(unittest.TestCase):
    def test_gruppe(self):
        self.assertEqual(e.prompt_gruppe('cup|mug'), ['cup', 'mug'])
        self.assertEqual(e.prompt_gruppe(' cup '), ['cup'])
        for kaputt in ('', 'cup|', '|mug', 'cup||mug'):
            with self.subTest(kaputt), self.assertRaises(ValueError):
                e.prompt_gruppe(kaputt)

    def test_map_und_vokabular_wie_s1(self):
        klassen = ['Tasse', 'Flasche', 'Glas', 'Schuessel', 'Fernbedienung', 'Apfel', 'Messer',
                   'Gabel', 'Teller', 'Lampe', 'Loeffel', 'Dose']
        gruppen = ['cup|mug', 'bottle', 'drinking glass', 'bowl', 'remote control', 'apple',
                   'knife', 'fork', 'plate', 'lamp', 'spoon', 'can|tin can']
        self.assertEqual(e.vokabular(gruppen), S1_WOERTER)
        mapping = e.baue_prompt_map(klassen, gruppen)
        self.assertEqual(mapping['tasse'], 'cup|mug')
        self.assertEqual(mapping['dose'], 'can|tin can')

    def test_map_wie_bisher_ohne_gruppen(self):
        self.assertEqual(e.baue_prompt_map(['Tasse', 'Flasche'], ['cup', 'bottle']),
                         {'tasse': 'cup', 'flasche': 'bottle'})

    def test_map_lehnt_mehrdeutiges_ab(self):
        faelle = (
            (['Tasse'], ['cup', 'mug']),                 # ungleich lang
            (['Tasse', 'tasse'], ['cup', 'mug']),        # Klasse doppelt
            (['Tasse', 'Becher'], ['cup', 'CUP']),       # Wort doppelt
            (['Tasse', 'Becher'], ['cup|mug', 'mug']),   # Wort doppelt ueber Gruppen
            (['Tasse'], ['']),
            (['Tasse'], ['cup|']),
            ([''], ['cup']),
        )
        for klassen, gruppen in faelle:
            with self.subTest(klassen=klassen, gruppen=gruppen), self.assertRaises(ValueError):
                e.baue_prompt_map(klassen, gruppen)

    def test_wort_zuordnen(self):
        self.assertEqual(e.wort_zuordnen('cup', S1_WOERTER), 'cup')
        self.assertEqual(e.wort_zuordnen(' Tin  Can ', S1_WOERTER), 'tin can')
        self.assertEqual(e.wort_zuordnen('cup mug', S1_WOERTER), 'cup')
        self.assertEqual(e.wort_zuordnen('a tin can', S1_WOERTER), 'tin can')
        self.assertIsNone(e.wort_zuordnen('cupboard', S1_WOERTER))

    def test_bester_treffer_der_gruppe(self):
        treffer = [('bottle', 0.99, (0, 0, 10, 10)), ('mug', 0.6, (1, 2, 3, 4)),
                   ('cup', 0.5, (5, 6, 7, 8)), ('drinking glass', 0.95, (9, 9, 20, 20))]
        self.assertEqual(e.bester_treffer(treffer, 'cup|mug'), ((1.0, 2.0, 3.0, 4.0), 0.6))
        self.assertEqual(e.bester_treffer(treffer, 'cup'), ((5.0, 6.0, 7.0, 8.0), 0.5))
        self.assertIsNone(e.bester_treffer(treffer, 'spoon'))


@unittest.skipIf(np is None, 'numpy fehlt')
class FlaechenTiefe(unittest.TestCase):
    def bild(self):
        """Hintergrund 3000 mm, Tasse 2000 mm im Rahmen 100..140 x 50..90,
        Henkel rechts als Luecke: dort scheint der Hintergrund durch."""
        tiefe = np.full((180, 320), 3000, dtype=np.uint16)
        tiefe[50:90, 100:140] = 2000
        tiefe[60:80, 125:135] = 3000                    # Luecke im inneren Bereich
        tiefe[50:52, 100:140] = 0                       # ungueltige Werte
        return tiefe

    def test_flaeche_statt_mitte(self):
        tiefe = self.bild()
        rahmen = (100.0, 50.0, 140.0, 90.0)
        mitte = tiefe[70, 120]
        self.assertEqual(int(mitte), 2000)
        self.assertEqual(e.flaechen_tiefe(tiefe, rahmen), 2000.0)
        # Liegt die Mitte in der Luecke, nimmt die Flaeche trotzdem die Tasse.
        rahmen_verschoben = (110.0, 50.0, 150.0, 90.0)
        self.assertEqual(int(tiefe[70, 130]), 3000)
        self.assertEqual(e.flaechen_tiefe(tiefe, rahmen_verschoben), 2000.0)

    def test_zu_wenig_gueltige_werte(self):
        tiefe = np.zeros((50, 50), dtype=np.uint16)
        self.assertIsNone(e.flaechen_tiefe(tiefe, (10, 10, 20, 20)))
        tiefe[15, 15] = 1000
        self.assertIsNone(e.flaechen_tiefe(tiefe, (10, 10, 20, 20)))

    def test_rahmen_am_bildrand_und_ausserhalb(self):
        tiefe = np.full((50, 50), 1500, dtype=np.uint16)
        self.assertEqual(e.flaechen_tiefe(tiefe, (-10.0, -10.0, 10.0, 10.0)), 1500.0)
        self.assertIsNone(e.flaechen_tiefe(tiefe, (80.0, 80.0, 90.0, 90.0)))

    def test_unsinnige_angaben(self):
        tiefe = np.full((50, 50), 1500, dtype=np.uint16)
        for anteil, perzentil in ((0.0, 25), (1.5, 25), (0.5, -1), (0.5, 101)):
            with self.subTest(anteil=anteil, perzentil=perzentil), self.assertRaises(ValueError):
                e.flaechen_tiefe(tiefe, (10, 10, 20, 20), anteil, perzentil)


class _Zahl:
    def __init__(self, *werte):
        self.werte = list(werte)

    def tolist(self):
        return self.werte


def _nachbau(protokoll, schluessel='text_labels'):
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
            protokoll.append(('aufruf', text, return_tensors, images.groesse, images.zuerst))
            return _Eingabe()

        def post_process_grounded_object_detection(self, ausgabe, input_ids, **zusatz):
            protokoll.append(('nach', input_ids, zusatz))
            return [{'scores': _Zahl(0.8, 0.4, 0.3),
                     'boxes': _Zahl([1, 2, 3, 4], [5, 6, 7, 8], [0, 0, 2, 2]),
                     schluessel: ['mug', 'tin can', 'sofa']}]

    class _Modell:
        @classmethod
        def from_pretrained(cls, name):
            protokoll.append(('modell', name))
            return cls()

        def to(self, geraet):
            protokoll.append(('modell.to', geraet))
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

    class _Foto:
        def __init__(self, feld):
            self.feld = feld
            self.height, self.width = len(feld), len(feld[0])
            self.groesse = (self.width, self.height)
            self.zuerst = tuple(feld[0][0])

    bild = types.ModuleType('PIL.Image')
    bild.fromarray = _Foto
    pil = types.ModuleType('PIL')
    pil.Image = bild
    torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: True), no_grad=_OhneGradient)
    return {'torch': torch, 'PIL': pil, 'PIL.Image': bild,
            'transformers': types.SimpleNamespace(AutoProcessor=_Prozessor,
                                                  AutoModelForZeroShotObjectDetection=_Modell)}


class _Bgr:
    """Kleines BGR-Bild ohne numpy: 2 Zeilen, 3 Spalten, Pixel (b, g, r)."""

    def __init__(self):
        self.zeilen = [[(1, 2, 3)] * 3, [(4, 5, 6)] * 3]

    def __getitem__(self, schnitt):
        # nur bgr[:, :, ::-1] wird gebraucht
        return _Bgr._umgedreht(self.zeilen)

    class _umgedreht(list):
        def __init__(self, zeilen):
            super().__init__([[tuple(reversed(p)) for p in z] for z in zeilen])

        def copy(self):
            return self


class Erkenner(unittest.TestCase):
    def test_aufruf_wie_in_s1(self):
        protokoll = []
        with module_ersetzen(_nachbau(protokoll)):
            erkenner = e.GroundingErkenner('iSEE-Laboratory/llmdet_base', S1_WOERTER, 0.34)
            self.assertFalse(erkenner.geladen)
            treffer = erkenner.erkenne(_Bgr())
        self.assertTrue(erkenner.geladen)
        self.assertEqual(erkenner.geraet, 'cuda')
        self.assertIn(('prozessor', 'iSEE-Laboratory/llmdet_base'), protokoll)
        self.assertIn(('modell.to', 'cuda'), protokoll)
        aufruf = next(p for p in protokoll if p[0] == 'aufruf')
        self.assertEqual(aufruf[1], [S1_WOERTER], 'dieselbe Wortliste wie in S-1')
        self.assertEqual(aufruf[3], (3, 2))
        self.assertEqual(aufruf[4], (3, 2, 1), 'das Bild geht als RGB an das Modell')
        nach = next(p for p in protokoll if p[0] == 'nach')
        self.assertEqual(nach[2], {'threshold': 0.34, 'text_threshold': 0.25, 'target_sizes': [(2, 3)]})
        self.assertEqual(treffer, [('mug', 0.8, (1.0, 2.0, 3.0, 4.0)), ('tin can', 0.4, (5.0, 6.0, 7.0, 8.0))])

    def test_aeltere_bibliothek_nennt_die_texte_labels(self):
        protokoll = []
        with module_ersetzen(_nachbau(protokoll, 'labels')):
            treffer = e.GroundingErkenner('x/y', S1_WOERTER, 0.1, geraet='cpu').erkenne(_Bgr())
        self.assertEqual([t[0] for t in treffer], ['mug', 'tin can'])
        self.assertIn(('modell.to', 'cpu'), protokoll)

    def test_ohne_woerter(self):
        with self.assertRaises(ValueError):
            e.GroundingErkenner('x/y', [], 0.3)


class AlleTreffer(unittest.TestCase):
    def test_jeder_gegenstand_einmal(self):
        from semantic_perception.erkennung import alle_treffer
        treffer = [('cup', 0.6, (10, 10, 50, 50)), ('mug', 0.7, (12, 11, 49, 52)), ('mug', 0.5, (100, 10, 140, 50)),
                   ('bottle', 0.9, (10, 10, 50, 50)), ('cup', 0.4, (0, 0, 60, 90))]
        self.assertEqual(alle_treffer(treffer, 'cup|mug'),
                         [((12.0, 11.0, 49.0, 52.0), 0.7), ((100.0, 10.0, 140.0, 50.0), 0.5)])
        self.assertEqual(alle_treffer([], 'cup'), [])


if __name__ == '__main__':
    unittest.main()

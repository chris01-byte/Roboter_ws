"""Aufnehmen: Eingaben im Terminal, frisches Bild, Ablegen. Der ROS-Teil läuft hier nicht."""
import contextlib
import io
import unittest
from unittest import mock

from hilfe import ORDNER, MitOrdner, jpeg_kopf

import aufnehmen
from sehen.bildsatz import lesen, lesen_oder_neu


class Eingabe(unittest.TestCase):
    def test_deuten(self):
        d = aufnehmen.eingabe_deuten
        self.assertEqual(d('', 2.0), ('foto', 2.0))
        self.assertEqual(d('  ', None), ('foto', None))
        self.assertEqual(d('2,5', 1.0), ('foto', 2.5))
        self.assertEqual(d('3.0 m', 1.0), ('foto', 3.0))
        self.assertEqual(d('0', 2.0), ('foto', None))
        self.assertEqual(d('q', 2.0), ('ende', 2.0))
        self.assertEqual(d('Ende', 2.0), ('ende', 2.0))
        for unsinn in ('weit', '50', '-1', '0,1'):
            with self.subTest(unsinn):
                self.assertEqual(d(unsinn, 2.0), ('fehler', 2.0))


class EingangTest(unittest.TestCase):
    def test_nur_frische_bilder(self):
        eingang = aufnehmen.Eingang()
        self.assertIsNone(eingang.frisch(jetzt=10.0))
        eingang.neu(bytearray(b'abc'), jetzt=10.0)
        self.assertEqual(eingang.frisch(jetzt=11.5), b'abc')
        self.assertIsNone(eingang.frisch(jetzt=12.5), 'älter als 2 s gilt als Standbild')
        eingang.neu(b'neu', jetzt=13.0)
        self.assertEqual((eingang.frisch(jetzt=13.1), eingang.anzahl), (b'neu', 2))


class Ablegen(MitOrdner):
    def test_foto_ablegen(self):
        satz = lesen_oder_neu(self.ordner / 's1')
        eingang = aufnehmen.Eingang()
        self.assertIn('Kein frisches Bild', aufnehmen.foto_ablegen(satz, eingang, 2.0))
        self.assertFalse((self.ordner / 's1').exists())
        eingang.neu(jpeg_kopf(640, 360))
        self.assertEqual(aufnehmen.foto_ablegen(satz, eingang, 2.5),
                         'gespeichert: b_0001.jpg (640 × 360, 2,5 m); 1 Fotos im Ordner')
        self.assertIn('ohne Gegenstand', aufnehmen.foto_ablegen(satz, eingang, None))
        gelesen = lesen(self.ordner / 's1')
        self.assertEqual([(b.datei, b.entfernung_m, b.geprueft) for b in gelesen.bilder],
                         [('b_0001.jpg', 2.5, False), ('b_0002.jpg', None, False)])

    def _main(self, *argumente):
        fehler = io.StringIO()
        with contextlib.redirect_stderr(fehler):
            code = aufnehmen.main([str(a) for a in argumente])
        return code, fehler.getvalue()

    def test_ordner_im_repository_wird_abgelehnt(self):
        code, fehler = self._main(ORDNER / 'fotos')
        self.assertEqual(code, 2)
        self.assertIn('Repository', fehler)

    def test_unsinnige_entfernung(self):
        code, fehler = self._main(self.ordner / 's1', '--entfernung', '99')
        self.assertEqual(code, 2)
        self.assertIn('--entfernung', fehler)

    def test_ohne_ros_klare_meldung(self):
        with mock.patch.dict('sys.modules', {'rclpy': None}):
            code, fehler = self._main(self.ordner / 's1')
        self.assertEqual(code, 2)
        self.assertIn('ROS 2 fehlt', fehler)


if __name__ == '__main__':
    unittest.main()

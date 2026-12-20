"""Aufnehmen: Kamerabild, Fotoplan, Seite mit Live-Bild, Terminal. Der ROS-Teil läuft hier nicht."""
import contextlib
import http.client
import io
import json
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock

from hilfe import ORDNER, Kamera, MitOrdner, jpeg_kopf

import aufnehmen
from aufnehmen import Aufnahme, Eingang, Plan
from sehen.bildsatz import lesen, lesen_oder_neu
from sehen.seite import Abgelehnt


def bild(nummer, breite=640, hoehe=360):
    """Kleines JPEG-Gerüst; die Nummer macht jedes Bild einzigartig."""
    return jpeg_kopf(breite, hoehe) + str(nummer).encode()


def spaeter(eingang, daten, nach_s=0.05):
    """Ein einzelnes Bild kurz nach dem Start ankommen lassen (nur für Eingang-Tests)."""
    zeitgeber = threading.Timer(nach_s, eingang.neu, args=(daten,))
    zeitgeber.start()
    return zeitgeber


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

    def test_plaetze_und_bildgroesse(self):
        self.assertEqual(aufnehmen.plaetze_lesen('3 1,5 1 1.5'), (1.0, 1.5, 3.0))
        for unsinn in ('', 'weit', '0.1', '20'):
            with self.subTest(unsinn), self.assertRaises(ValueError):
                aufnehmen.plaetze_lesen(unsinn)
        self.assertEqual(aufnehmen.erwartet_lesen('640x360'), (640, 360))
        self.assertEqual(aufnehmen.erwartet_lesen('640×360'), (640, 360))
        self.assertIsNone(aufnehmen.erwartet_lesen('egal'))
        with self.assertRaises(ValueError):
            aufnehmen.erwartet_lesen('groß')


class EingangTest(unittest.TestCase):
    def test_nur_frische_bilder(self):
        eingang = Eingang()
        self.assertIsNone(eingang.frisch(jetzt=10.0))
        eingang.neu(bytearray(b'abc'), jetzt=10.0)
        self.assertEqual(eingang.frisch(jetzt=11.5), b'abc')
        self.assertIsNone(eingang.frisch(jetzt=12.5), 'älter als 2 s gilt als Standbild')
        eingang.neu(b'neu', jetzt=13.0)
        self.assertEqual((eingang.frisch(jetzt=13.1), eingang.anzahl), (b'neu', 2))
        self.assertEqual(eingang.letztes(jetzt=13.5), (b'neu', 0.5, 2))

    def test_rate(self):
        eingang = Eingang()
        self.assertIsNone(eingang.rate_hz())
        for i in range(5):
            eingang.neu(b'x', jetzt=100.0 + i * 0.5)
        self.assertAlmostEqual(eingang.rate_hz(), 2.0)

    def test_warten_auf_ein_neues_bild(self):
        eingang = Eingang()
        eingang.neu(b'alt')
        spaeter(eingang, b'neu')
        self.assertEqual(eingang.warte_auf_neues(eingang.anzahl, 2.0), b'neu')
        start = time.monotonic()
        self.assertIsNone(eingang.warte_auf_neues(eingang.anzahl, 0.1))
        self.assertLess(time.monotonic() - start, 1.0)


class Plan_(MitOrdner):
    def test_stand(self):
        satz = lesen_oder_neu(self.ordner / 's1')
        plan = Plan((1.0, 2.0), 2, 1)
        for entfernung in (1.0, 1.0, 2.0, None, 4.0):
            aufnehmen.bild_hinzufuegen(satz, bild(entfernung), entfernung)
        daten = aufnehmen.stand(satz, plan)
        self.assertEqual([(e['m'], e['anzahl']) for e in daten['plaetze']], [(1.0, 2), (2.0, 1)])
        self.assertEqual((daten['ohne']['anzahl'], daten['andere'], daten['gesamt'], daten['fertig']),
                         (1, 1, 5, False))
        text = aufnehmen.stand_text(daten)
        self.assertIn('   1 m:   2 von 2 (fertig)', text)
        self.assertIn('   2 m:   1 von 2 (offen)', text)
        self.assertIn('ohne Tasse:   1 von 1 (fertig)', text)
        self.assertIn('außerhalb des Plans', text)
        aufnehmen.bild_hinzufuegen(satz, bild('x'), 2.0)
        self.assertTrue(aufnehmen.stand(satz, plan)['fertig'])


class AufnahmeTest(MitOrdner):
    def setUp(self):
        super().setUp()
        self.eingang = Eingang()
        self.aufnahme = Aufnahme(lesen_oder_neu(self.ordner / 's1'), self.eingang, Plan((1.0, 2.0), 2, 2),
                                 schluessel='geheim', warten_s=1.0)

    def foto(self, platz, daten):
        """Auslösen, während die Kamera laufend dieses Bild schickt.

        Laufend statt einmal: Ein einzelnes, zeitlich gestelltes Bild käme auf
        einem langsamen Rechner schon an, bevor ausgelöst ist, und das Warten
        auf das nächste Bild liefe ins Leere.
        """
        with Kamera(self.eingang, lambda nummer: daten):
            return self.aufnahme.foto({'platz': platz})

    def test_foto_wartet_auf_das_naechste_bild(self):
        self.eingang.neu(bild('vorher'))                  # dieses Bild war schon da: zählt nicht
        with Kamera(self.eingang, lambda nummer: bild(f'nachher{nummer}')) as kamera:
            antwort = self.aufnahme.foto({'platz': 2.0})
        self.assertEqual((antwort['datei'], antwort['platz']), ('b_0001.jpg', 2.0))
        gespeichert = (self.ordner / 's1' / 'b_0001.jpg').read_bytes()
        self.assertNotEqual(gespeichert, bild('vorher'))
        self.assertIn(gespeichert, kamera.gesendet)
        eintrag = lesen(self.ordner / 's1').bilder[0]
        self.assertEqual((eintrag.entfernung_m, eintrag.geprueft, eintrag.breite), (2.0, False, 640))
        self.assertEqual(antwort['stand']['plaetze'][1]['anzahl'], 1)

    def test_foto_ohne_tasse(self):
        self.foto(None, bild(1))
        self.assertIsNone(lesen(self.ordner / 's1').bilder[0].entfernung_m)

    def test_ohne_neues_bild_wird_nichts_gespeichert(self):
        self.aufnahme.warten_s = 0.1
        self.eingang.neu(bild(1))
        with self.assertRaises(Abgelehnt) as fehler:
            self.aufnahme.foto({'platz': 1.0})
        self.assertEqual(fehler.exception.status, 503)
        self.assertFalse((self.ordner / 's1').exists())

    def test_falsche_bildgroesse(self):
        with self.assertRaises(Abgelehnt) as fehler:
            self.foto(1.0, bild(1, 320, 180))
        self.assertEqual(fehler.exception.status, 409)
        self.assertIn('320 × 180 statt 640 × 360', fehler.exception.meldung)
        self.assertIn('oak_params_slam.yaml', fehler.exception.meldung)
        self.aufnahme.erwartet = None
        self.assertEqual(self.foto(1.0, bild(2, 320, 180))['datei'], 'b_0001.jpg')

    def test_dasselbe_bild_zweimal(self):
        self.foto(1.0, bild(1))
        with self.assertRaisesRegex(Abgelehnt, 'Dasselbe Bild'):
            self.foto(1.0, bild(1))

    def test_unbrauchbare_angaben(self):
        for eingabe in ({}, [], {'platz': 'weit'}, {'platz': True}, {'platz': 3.0}):
            with self.subTest(eingabe), self.assertRaises(Abgelehnt) as fehler:
                self.aufnahme.foto(eingabe)
            self.assertEqual(fehler.exception.status, 400)

    def test_kaputtes_kamerabild(self):
        with self.assertRaises(Abgelehnt) as fehler:
            self.foto(1.0, b'kein jpeg')
        self.assertEqual(fehler.exception.status, 422)

    def test_zuruecknehmen(self):
        with self.assertRaises(Abgelehnt):
            self.aufnahme.zuruecknehmen()
        self.foto(1.0, bild(1))
        self.foto(1.0, bild(2))
        antwort = self.aufnahme.zuruecknehmen()
        self.assertEqual(antwort['geloescht'], 'b_0002.jpg')
        self.assertEqual([b.datei for b in lesen(self.ordner / 's1').bilder], ['b_0001.jpg'])
        self.assertFalse((self.ordner / 's1' / 'b_0002.jpg').exists())
        self.assertEqual(self.foto(1.0, bild(2))['datei'], 'b_0002.jpg', 'dasselbe Bild darf danach wieder')

    def test_zustand(self):
        daten = self.aufnahme.zustand()
        self.assertEqual(daten['bild'], {'da': False})
        self.eingang.neu(bild(1, 320, 180))
        daten = self.aufnahme.zustand()
        self.assertEqual((daten['bild']['breite'], daten['bild']['groesse_passt'], daten['bild']['frisch']),
                         (320, False, True))
        self.assertEqual(daten['plan'], {'plaetze': [1.0, 2.0], 'je_platz': 2, 'ohne': 2})
        self.assertEqual(daten['erwartet'], [640, 360])
        self.assertFalse(daten['zuruecknehmen_moeglich'])


class Seite(MitOrdner):
    def setUp(self):
        super().setUp()
        self.eingang = Eingang()
        self.aufnahme = Aufnahme(lesen_oder_neu(self.ordner / 's1'), self.eingang, Plan((1.0,), 1, 1),
                                 schluessel='geheim', warten_s=1.0)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), aufnehmen.baue_bearbeiter(self.aufnahme))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def frage(self, methode, pfad, daten=None, schluessel='geheim'):
        verbindung = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=5)
        koepfe = {'X-Schluessel': schluessel} if schluessel else {}
        verbindung.request(methode, pfad, body=None if daten is None else json.dumps(daten).encode(), headers=koepfe)
        antwort = verbindung.getresponse()
        inhalt = antwort.read()
        koepfe = dict(antwort.getheaders())
        verbindung.close()
        return antwort.status, koepfe, inhalt

    def test_ohne_schluessel_nichts(self):
        for methode, pfad in (('GET', '/'), ('GET', '/live.jpg'), ('GET', '/api/zustand'),
                              ('POST', '/api/foto'), ('POST', '/api/zuruecknehmen')):
            with self.subTest(pfad):
                self.assertEqual(self.frage(methode, pfad, {} if methode == 'POST' else None, schluessel=None)[0], 403)
        self.assertEqual(self.frage('GET', '/api/zustand', schluessel='falsch')[0], 403)

    def test_live_bild(self):
        self.assertEqual(self.frage('GET', '/live.jpg')[0], 204)
        self.eingang.neu(bild(7))
        status, koepfe, inhalt = self.frage('GET', '/live.jpg')
        self.assertEqual((status, koepfe['Content-Type'], inhalt), (200, 'image/jpeg', bild(7)))
        self.assertEqual(koepfe['X-Bild-Nummer'], '1')
        self.assertEqual(koepfe['Cache-Control'], 'no-store')

    def test_foto_und_zuruecknehmen_ueber_die_seite(self):
        with Kamera(self.eingang, lambda nummer: bild(nummer)):
            status, _, inhalt = self.frage('POST', '/api/foto', {'platz': 1.0})
        self.assertEqual(status, 200, inhalt)
        self.assertEqual(json.loads(inhalt)['datei'], 'b_0001.jpg')
        status, _, inhalt = self.frage('GET', '/api/zustand')
        self.assertTrue(json.loads(inhalt)['zuruecknehmen_moeglich'])
        status, _, inhalt = self.frage('POST', '/api/zuruecknehmen', {})
        self.assertEqual((status, json.loads(inhalt)['geloescht']), (200, 'b_0001.jpg'))
        status, _, inhalt = self.frage('POST', '/api/foto', {'platz': 9.0})
        self.assertEqual(status, 400)
        self.assertEqual(self.frage('POST', '/api/anderes', {})[0], 404)

    def test_seite_laedt_nichts_von_aussen(self):
        status, koepfe, inhalt = self.frage('GET', '/?s=geheim', schluessel=None)
        text = inhalt.decode('utf-8')
        self.assertEqual((status, koepfe['Content-Type']), (200, 'text/html; charset=utf-8'))
        self.assertIn('Fotos aufnehmen', text)
        self.assertIn("'X-Schluessel'", text)
        self.assertNotIn('http://', text)
        self.assertNotIn('https://', text)


class Ablegen(MitOrdner):
    def test_foto_ablegen_im_terminal(self):
        satz = lesen_oder_neu(self.ordner / 's1')
        eingang = Eingang()
        self.assertIn('Kein frisches Bild', aufnehmen.foto_ablegen(satz, eingang, 2.0))
        self.assertFalse((self.ordner / 's1').exists())
        eingang.neu(jpeg_kopf(640, 360))
        self.assertEqual(aufnehmen.foto_ablegen(satz, eingang, 2.5),
                         'gespeichert: b_0001.jpg (640 × 360, 2,5 m); 1 Foto im Ordner')
        self.assertIn('ohne Gegenstand', aufnehmen.foto_ablegen(satz, eingang, None))
        gelesen = lesen(self.ordner / 's1')
        self.assertEqual([(b.datei, b.entfernung_m, b.geprueft) for b in gelesen.bilder],
                         [('b_0001.jpg', 2.5, False), ('b_0002.jpg', None, False)])


class Start(MitOrdner):
    def _main(self, *argumente):
        aus, fehler = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(aus), contextlib.redirect_stderr(fehler):
            code = aufnehmen.main([str(a) for a in argumente])
        return code, aus.getvalue(), fehler.getvalue()

    def test_ordner_im_repository_wird_abgelehnt(self):
        code, _, fehler = self._main(ORDNER / 'fotos')
        self.assertEqual(code, 2)
        self.assertIn('Repository', fehler)

    def test_unsinnige_angaben(self):
        for argumente in (('--entfernung', '99'), ('--plaetze', 'weit'), ('--erwartet', 'groß'),
                          ('--je-platz', '0')):
            with self.subTest(argumente):
                code, _, fehler = self._main(self.ordner / 's1', *argumente)
                self.assertEqual(code, 2)
                self.assertIn('Fehler', fehler)

    def test_stand_ohne_ros(self):
        satz = lesen_oder_neu(self.ordner / 's1')
        aufnehmen.bild_hinzufuegen(satz, bild(1), 1.0)
        with mock.patch.dict('sys.modules', {'rclpy': None}):
            code, aus, _ = self._main(self.ordner / 's1', '--stand')
        self.assertEqual(code, 0)
        self.assertIn('1 Foto im Ordner.', aus)
        self.assertIn('   1 m:   1 von 20 (offen)', aus)
        self.assertIn('ohne Tasse:   0 von 60 (offen)', aus)

    def test_ohne_ros_klare_meldung(self):
        with mock.patch.dict('sys.modules', {'rclpy': None}):
            code, _, fehler = self._main(self.ordner / 's1')
        self.assertEqual(code, 2)
        self.assertIn('ROS 2 fehlt', fehler)


if __name__ == '__main__':
    unittest.main()

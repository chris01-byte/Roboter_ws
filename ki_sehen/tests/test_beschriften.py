"""Beschriftungsseite: Zugriff nur mit Schlüssel, nur Bilder aus dem Bildsatz, Regeln beim Speichern."""
import contextlib
import http.client
import io
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

from hilfe import ORDNER, MitOrdner, png_bytes

import beschriften
from sehen.bildsatz import BildsatzFehler, lesen


class Seite(MitOrdner):
    def setUp(self):
        super().setUp()
        self.satz_im_test = self.satz()
        for bild in self.satz_im_test.bilder[:2]:
            bild.geprueft, bild.objekte, bild.entfernung_m = False, [], None
        from sehen.bildsatz import speichern
        speichern(self.satz_im_test)
        self.zustand = beschriften.zustand_aus_ordner(self.satz_im_test.ordner)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), beschriften.baue_bearbeiter(self.zustand))
        faden = threading.Thread(target=self.server.serve_forever, daemon=True)
        faden.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def frage(self, methode, pfad, daten=None, schluessel=True, kopf=None, roh=None):
        verbindung = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=5)
        koepfe = dict(kopf or {})
        if schluessel:
            koepfe['X-Schluessel'] = self.zustand.schluessel if schluessel is True else schluessel
        inhalt = roh if roh is not None else (None if daten is None else json.dumps(daten).encode('utf-8'))
        verbindung.request(methode, pfad, body=inhalt, headers=koepfe)
        antwort = verbindung.getresponse()
        text = antwort.read()
        verbindung.close()
        return antwort.status, antwort.getheader('Content-Type'), text

    def test_ohne_schluessel_kein_zugriff(self):
        for pfad in ('/', '/api/bildsatz', '/bild/b_0001.png'):
            with self.subTest(pfad):
                self.assertEqual(self.frage('GET', pfad, schluessel=False)[0], 403)
        self.assertEqual(self.frage('GET', '/api/bildsatz', schluessel='falsch')[0], 403)
        self.assertEqual(self.frage('POST', '/api/bild', {'datei': 'b_0001.png'}, schluessel=False)[0], 403)

    def test_seite_und_uebersicht(self):
        status, art, text = self.frage('GET', '/?s=' + self.zustand.schluessel, schluessel=False)
        self.assertEqual((status, art), (200, 'text/html; charset=utf-8'))
        self.assertIn('Fotos beschriften', text.decode('utf-8'))
        status, _, text = self.frage('GET', '/api/bildsatz')
        daten = json.loads(text)
        self.assertEqual(status, 200)
        self.assertEqual(len(daten['bilder']), 12)
        self.assertEqual(daten['klassen'][0], {'name': 'Tasse', 'woerter': ['cup', 'mug'], 'ziel': True})
        self.assertEqual(daten['ordner'], str(self.satz_im_test.ordner))

    def test_bild_nur_aus_dem_bildsatz(self):
        status, art, inhalt = self.frage('GET', '/bild/b_0001.png?s=' + self.zustand.schluessel, schluessel=False)
        self.assertEqual((status, art), (200, 'image/png'))
        self.assertEqual(inhalt, (self.satz_im_test.ordner / 'b_0001.png').read_bytes())
        for pfad in ('/bild/bildsatz.json', '/bild/..%2Fbildsatz.json', '/bild/%2Fetc%2Fpasswd', '/bild/', '/anderes'):
            with self.subTest(pfad):
                self.assertEqual(self.frage('GET', pfad)[0], 404)

    def test_speichern(self):
        status, _, text = self.frage('POST', '/api/bild', {
            'datei': 'b_0001.png', 'geprueft': True, 'entfernung_m': 1.5, 'notiz': ' Küchentisch\n ',
            'breite': 9999, 'objekte': [{'klasse': 'Tasse', 'rahmen': [120, 130, 60, 70]}]})
        antwort = json.loads(text)
        self.assertEqual(status, 200, antwort)
        self.assertEqual((antwort['geprueft'], antwort['gesamt']), (11, 12))
        bild = lesen(self.satz_im_test.ordner).bild('b_0001.png')
        self.assertEqual((bild.geprueft, bild.entfernung_m, bild.notiz, bild.breite), (True, 1.5, 'Küchentisch', 320))
        self.assertEqual(bild.objekte[0].rahmen, (60.0, 70.0, 120.0, 130.0))

    def test_foto_ohne_gegenstand(self):
        status, _, _ = self.frage('POST', '/api/bild', {'datei': 'b_0002.png', 'geprueft': True,
                                                         'entfernung_m': 2.0, 'objekte': []})
        self.assertEqual(status, 200)
        bild = lesen(self.satz_im_test.ordner).bild('b_0002.png')
        self.assertEqual((bild.geprueft, bild.objekte, bild.entfernung_m), (True, [], None))

    def test_abgelehnte_eingaben_aendern_nichts(self):
        vorher = (self.satz_im_test.ordner / 'bildsatz.json').read_text('utf-8')
        tasse = {'klasse': 'Tasse', 'rahmen': [60, 70, 120, 130]}
        faelle = {
            'unbekanntes Bild': {'datei': 'fremd.png', 'objekte': []},
            'Pfad als Name': {'datei': '../bildsatz.json', 'objekte': []},
            'unbekannte Klasse': {'datei': 'b_0001.png', 'objekte': [{'klasse': 'Hund', 'rahmen': [1, 1, 30, 30]}]},
            'Rahmen außerhalb': {'datei': 'b_0001.png', 'entfernung_m': 1, 'objekte': [
                {'klasse': 'Tasse', 'rahmen': [900, 900, 950, 950]}]},
            'Entfernung fehlt': {'datei': 'b_0001.png', 'objekte': [tasse]},
            'Entfernung unsinnig': {'datei': 'b_0001.png', 'entfernung_m': 80, 'objekte': [tasse]},
            'kein Objekt': ['b_0001.png'],
        }
        for name, daten in faelle.items():
            with self.subTest(name):
                status, _, text = self.frage('POST', '/api/bild', daten)
                self.assertEqual(status, 400, text)
                self.assertIn('fehler', json.loads(text))
        self.assertEqual(self.frage('POST', '/api/bild', roh=b'{kein json')[0], 400)
        self.assertEqual(self.frage('POST', '/api/bild', roh=b'x' * (70 * 1024))[0], 413)
        self.assertEqual(self.frage('POST', '/api/anderes', {})[0], 404)
        self.assertEqual((self.satz_im_test.ordner / 'bildsatz.json').read_text('utf-8'), vorher)

    def test_beiwort_braucht_keine_entfernung(self):
        status, _, _ = self.frage('POST', '/api/bild', {'datei': 'b_0001.png', 'objekte': [
            {'klasse': 'Flasche', 'rahmen': [10, 10, 40, 90]}]})
        self.assertEqual(status, 200)
        self.assertIsNone(lesen(self.satz_im_test.ordner).bild('b_0001.png').entfernung_m)


class Start(MitOrdner):
    def test_neuer_ordner_mit_fotos_bekommt_einen_bildsatz(self):
        ordner = self.ordner / 'fotos'
        ordner.mkdir()
        (ordner / 'a.png').write_bytes(png_bytes(64, 36))
        (ordner / 'b.png').write_bytes(png_bytes(64, 36))
        zustand = beschriften.zustand_aus_ordner(ordner)
        self.assertEqual([b.datei for b in zustand.bildsatz.bilder], ['a.png', 'b.png'])
        self.assertEqual(len(lesen(ordner).bilder), 2)
        self.assertGreaterEqual(len(zustand.schluessel), 16)
        self.assertNotEqual(zustand.schluessel, beschriften.zustand_aus_ordner(ordner).schluessel)

    def test_ordner_im_repository_wird_abgelehnt(self):
        with self.assertRaisesRegex(BildsatzFehler, 'Repository'):
            beschriften.zustand_aus_ordner(ORDNER / 'tests')
        with self.assertRaisesRegex(BildsatzFehler, 'kein Ordner'):
            beschriften.zustand_aus_ordner(self.ordner / 'gibt_es_nicht')

    def test_leerer_ordner_meldet_sich(self):
        leer = self.ordner / 'leer'
        leer.mkdir()
        fehler = io.StringIO()
        with contextlib.redirect_stderr(fehler):
            self.assertEqual(beschriften.main([str(leer)]), 2)
        self.assertIn('keine Fotos', fehler.getvalue())

    def test_jedes_foto_beginnt_mit_der_zielklasse(self):
        # Befund vom 21.12.2026: Die zuletzt gewählte Art blieb stehen.
        text = beschriften.SEITE.read_text('utf-8')
        zeige = text[text.index('function zeige('):text.index('function sucheFoto(')]
        self.assertIn('klasse = zielKlasse();', zeige)
        self.assertIn("get('datei')", text, 'Sprung zu einem Foto über die Adresse')

    def test_seite_liegt_neben_dem_werkzeug(self):
        text = beschriften.SEITE.read_text('utf-8')
        self.assertIn("'X-Schluessel'", text)
        self.assertNotIn('http://', text.replace('http://127.0.0.1', ''), 'die Seite lädt nichts von außen')
        self.assertNotIn('https://', text)


if __name__ == '__main__':
    unittest.main()

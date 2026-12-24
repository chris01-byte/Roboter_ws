"""karte_export.py: Karte und Räume einer Fassung in eine Datei packen und wieder entpacken.

Erfundene Dateien in einem Temp-Ordner, keine Wohnungsdaten."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

import karte_export as ke  # noqa: E402

ABDRUCK = 'ab' * 32
BILD = b'P5\n4 3\n255\n' + bytes([254, 254, 0, 205] * 3)
FASSUNG = 'wohnung/20260101T000000000000Z-0123456789ab'


class Grundlage(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.wurzel = Path(self._tmp.name)
        self.karten = self.wurzel / 'maps'
        self.raeume = self.wurzel / 'semantic_maps'
        self.ordner = self.karten / FASSUNG
        self.ordner.mkdir(parents=True)
        (self.ordner / 'map.yaml').write_text(
            'image: map.pgm\nresolution: 0.05\norigin: [-1.0, -2.0, 0.0]\n', encoding='utf-8')
        (self.ordner / 'map.pgm').write_bytes(BILD)
        (self.ordner / 'metadata.json').write_text(json.dumps(
            {'fingerprint': ABDRUCK, 'width': 4, 'height': 3, 'resolution': 0.05,
             'frame_id': 'map'}), encoding='utf-8')
        (self.raeume / ABDRUCK).mkdir(parents=True)
        (self.raeume / ABDRUCK / 'current.json').write_text(json.dumps({
            'schema_version': 1, 'revision': 3, 'request_log': ['geheim-1', 'geheim-2'],
            'rooms': [{'name': 'Flur', 'navigation_goal': {'x': 1.0, 'y': 2.0, 'yaw': 0.5}},
                      {'name': 'Labor', 'navigation_goal': None}]}), encoding='utf-8')

    def paket(self):
        return ke.packen(self.karten, self.raeume, FASSUNG)


class PackenTest(Grundlage):

    def test_paket_traegt_karte_raeume_und_kein_anfrageprotokoll(self):
        p = self.paket()
        self.assertEqual(p['schema'], ke.SCHEMA)
        self.assertEqual(p['fassung'], FASSUNG)
        self.assertEqual(p['bild']['name'], 'map.pgm')
        self.assertEqual(p['bild']['bytes'], len(BILD))
        self.assertIn('resolution: 0.05', p['map_yaml'])
        self.assertEqual([r['name'] for r in p['raeume']['rooms']], ['Flur', 'Labor'])
        self.assertNotIn('request_log', p['raeume'])
        self.assertNotIn('geheim', json.dumps(p))
        self.assertIn('Nie ins Repository', p['hinweis'])

    def test_ohne_raumdatei_nur_die_karte(self):
        (self.raeume / ABDRUCK / 'current.json').unlink()
        p = self.paket()
        self.assertIsNone(p['raeume'])
        self.assertIn('Räume: keine Raumdatei zu dieser Karte', ke.zusammenfassung(p))

    def test_zusammenfassung_ohne_koordinaten(self):
        text = '\n'.join(ke.zusammenfassung(self.paket()))
        self.assertIn('Karte: 4 × 3 Zellen, Auflösung 0.05 m', text)
        self.assertIn('Räume: 2; mit Fahrziel: Flur; ohne Fahrziel: Labor', text)
        self.assertNotIn('-2.0', text)
        self.assertNotIn('yaw', text)

    def test_abbruch_bei_unpassender_eingabe(self):
        faelle = {
            'kein NAME/VERSION': lambda: ke.packen(self.karten, self.raeume, '../maps'),
            'mit ..': lambda: ke.packen(self.karten, self.raeume, 'wohnung/..'),
            'fehlt': lambda: ke.packen(self.karten, self.raeume, 'wohnung/gibt-es-nicht'),
        }
        for name, aufruf in faelle.items():
            with self.subTest(name), self.assertRaises(ke.Abbruch):
                aufruf()
        (self.ordner / 'map.yaml').write_text('image: ../anderswo.pgm\n', encoding='utf-8')
        with self.assertRaisesRegex(ke.Abbruch, 'außerhalb des Ordners'):
            self.paket()
        (self.ordner / 'map.yaml').write_text('resolution: 0.05\n', encoding='utf-8')
        with self.assertRaisesRegex(ke.Abbruch, 'kein Bild'):
            self.paket()

    def test_symbolische_links_werden_nicht_gelesen(self):
        (self.ordner / 'map.pgm').unlink()
        (self.wurzel / 'fremd.pgm').write_bytes(BILD)
        os.symlink(self.wurzel / 'fremd.pgm', self.ordner / 'map.pgm')
        with self.assertRaisesRegex(ke.Abbruch, 'keine einfache Datei'):
            self.paket()


class SchreibenTest(Grundlage):

    def test_hin_und_zurueck(self):
        datei = self.wurzel / 'export.json'
        groesse = ke.schreiben(datei, self.paket())
        self.assertEqual(groesse, datei.stat().st_size)
        ziel = self.wurzel / 'entpackt'
        namen = ke.auspacken(datei, ziel)
        self.assertEqual(namen, ['map.pgm', 'map.yaml', 'metadata.json', 'raeume.json'])
        self.assertEqual((ziel / 'map.pgm').read_bytes(), BILD)
        self.assertEqual((ziel / 'map.yaml').read_text(encoding='utf-8'),
                         (self.ordner / 'map.yaml').read_text(encoding='utf-8'))
        self.assertEqual(json.loads((ziel / 'metadata.json').read_text())['fingerprint'], ABDRUCK)
        self.assertEqual(json.loads((ziel / 'raeume.json').read_text())['rooms'][0]['name'],
                         'Flur')

    def test_nie_in_die_arbeitskopie(self):
        with self.assertRaisesRegex(ke.Abbruch, 'nicht in der Arbeitskopie'):
            ke.schreiben(ke.REPO / 'tools' / 'kartierung' / 'export_test.json', self.paket())
        datei = self.wurzel / 'export.json'
        ke.schreiben(datei, self.paket())
        with self.assertRaisesRegex(ke.Abbruch, 'nicht in der Arbeitskopie'):
            ke.auspacken(datei, ke.REPO / 'docs' / 'karte_test')
        self.assertFalse((ke.REPO / 'tools' / 'kartierung' / 'export_test.json').exists())
        self.assertFalse((ke.REPO / 'docs' / 'karte_test').exists())

    def test_ueberschreibt_nichts(self):
        datei = self.wurzel / 'export.json'
        ke.schreiben(datei, self.paket())
        with self.assertRaisesRegex(ke.Abbruch, 'gibt es schon'):
            ke.schreiben(datei, self.paket())
        ziel = self.wurzel / 'entpackt'
        ke.auspacken(datei, ziel)
        with self.assertRaisesRegex(ke.Abbruch, 'liegt schon'):
            ke.auspacken(datei, ziel)

    def test_beschaedigte_datei(self):
        datei = self.wurzel / 'export.json'
        paket = self.paket()
        paket['bild']['sha256'] = '0' * 64
        ke.schreiben(datei, paket)
        with self.assertRaisesRegex(ke.Abbruch, 'Prüfsumme'):
            ke.lesen(datei)
        fremd = self.wurzel / 'fremd.json'
        fremd.write_text('{"schema": "anders"}', encoding='utf-8')
        with self.assertRaisesRegex(ke.Abbruch, 'Keine Exportdatei'):
            ke.lesen(fremd)

    def test_bildname_aus_der_datei_bleibt_im_ordner(self):
        datei = self.wurzel / 'export.json'
        paket = self.paket()
        paket['bild']['name'] = '../boese.pgm'
        ke.schreiben(datei, paket)
        with self.assertRaises(ke.Abbruch):
            ke.auspacken(datei, self.wurzel / 'entpackt')
        self.assertFalse((self.wurzel / 'boese.pgm').exists())


class AufrufTest(Grundlage):

    def test_aufruf_am_roboter_und_in_der_cloud(self):
        datei = self.wurzel / 'export.json'
        basis = ['--kartenspeicher', str(self.karten), '--raumspeicher', str(self.raeume)]
        self.assertEqual(ke.main(basis + ['--fassung', FASSUNG, '--ausgabe', str(datei)]), 0)
        self.assertTrue(datei.is_file())
        self.assertEqual(ke.main(basis + ['--fassung', FASSUNG, '--ausgabe', str(datei)]), 2)
        self.assertEqual(ke.main(['--auspacken', str(datei), '--nach',
                                  str(self.wurzel / 'aus')]), 0)
        self.assertEqual(ke.main(['--auspacken', str(datei)]), 2)
        self.assertEqual(ke.main(basis), 2)


if __name__ == '__main__':
    unittest.main()

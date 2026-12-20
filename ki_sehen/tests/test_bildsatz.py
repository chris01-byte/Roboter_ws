"""Bildsatz: Format, Regeln, Bildgröße, Schutz vor Fotos im Repository."""
import json
import unittest

from hilfe import ORDNER, MitOrdner, jpeg_kopf, png_bytes

from sehen import bildsatz as bs
from sehen.bildsatz import BildsatzFehler


def daten(**aenderungen):
    grund = {
        'schema_version': 1,
        'klassen': [{'name': 'Tasse', 'woerter': ['cup', 'mug'], 'ziel': True},
                    {'name': 'Flasche', 'woerter': ['bottle'], 'ziel': False}],
        'bilder': [{'datei': 'a.jpg', 'breite': 640, 'hoehe': 360, 'entfernung_m': 2.0, 'geprueft': True,
                    'objekte': [{'klasse': 'Tasse', 'rahmen': [10, 20, 60, 80]}]}],
    }
    grund.update(aenderungen)
    return grund


class Beispiel(unittest.TestCase):
    def test_beispiel_im_repository_ist_gueltig(self):
        satz = bs.lesen(ORDNER / 'beispiel')
        self.assertEqual(len(satz.bilder), 12)
        self.assertEqual(sum(1 for b in satz.bilder if b.objekte), 8)
        self.assertTrue(all(b.geprueft for b in satz.bilder))
        for bild in satz.bilder:
            self.assertEqual(bs.bildgroesse(satz.ordner / bild.datei), (bild.breite, bild.hoehe))

    def test_beispiel_enthaelt_nur_erfundene_png(self):
        dateien = sorted(p.name for p in (ORDNER / 'beispiel').iterdir())
        self.assertEqual(dateien, sorted(['bildsatz.json'] + [f'b_{n:04d}.png' for n in range(1, 13)]))
        for pfad in (ORDNER / 'beispiel').glob('*.png'):
            self.assertLess(pfad.stat().st_size, 2000, 'ein Foto wäre viel größer')

    def test_erste_wortliste(self):
        klassen = bs.standard_klassen()
        self.assertEqual(klassen[0].name, 'Tasse')
        self.assertEqual(klassen[0].woerter, ('cup', 'mug'))
        self.assertEqual([k.name for k in klassen if k.ziel], ['Tasse'])


class Lesen(MitOrdner):
    def test_rundlauf(self):
        satz = self.satz()
        wieder = bs.lesen(satz.ordner)
        self.assertEqual(wieder.als_daten(), satz.als_daten())
        self.assertEqual(wieder.woerter(), ['cup', 'mug', 'bottle', 'drinking glass', 'bowl', 'remote control'])
        self.assertEqual(wieder.wort_zu_klasse()['mug'], 'Tasse')
        self.assertEqual(wieder.ziele(), ['Tasse'])

    def test_fehlende_datei_sagt_was_zu_tun_ist(self):
        with self.assertRaisesRegex(BildsatzFehler, 'fehlt'):
            bs.lesen(self.ordner / 'leer')

    def test_kaputtes_json(self):
        (self.ordner / 'bildsatz.json').write_text('{', encoding='utf-8')
        with self.assertRaisesRegex(BildsatzFehler, 'nicht lesbar'):
            bs.lesen(self.ordner)

    def test_regeln(self):
        faelle = {
            'schema': daten(schema_version=2),
            'keine Klassen': daten(klassen=[]),
            'kein Ziel': daten(klassen=[{'name': 'Tasse', 'woerter': ['cup'], 'ziel': False}], bilder=[]),
            'doppeltes Wort': daten(klassen=[{'name': 'Tasse', 'woerter': ['cup']},
                                             {'name': 'Becher', 'woerter': ['cup']}], bilder=[]),
            'deutsches Wort': daten(klassen=[{'name': 'Schüssel', 'woerter': ['schüssel']}], bilder=[]),
            'Wort mit Zeichen': daten(klassen=[{'name': 'Tasse', 'woerter': ['cup; rm']}], bilder=[]),
            'ziel kein Wahrheitswert': daten(klassen=[{'name': 'Tasse', 'woerter': ['cup'], 'ziel': 'ja'}], bilder=[]),
        }
        for name, d in faelle.items():
            with self.subTest(name), self.assertRaises(BildsatzFehler):
                bs.aus_daten(d, self.ordner)

    def test_regeln_je_bild(self):
        def bild(**a):
            b = dict(daten()['bilder'][0])
            b.update(a)
            return daten(bilder=[b])
        faelle = {
            'Pfad im Namen': bild(datei='../a.jpg'),
            'keine Bilddatei': bild(datei='a.txt'),
            'Größe fehlt': bild(breite=None),
            'Größe als Wahrheitswert': bild(hoehe=True),
            'unbekannte Klasse': bild(objekte=[{'klasse': 'Hund', 'rahmen': [1, 1, 20, 20]}]),
            'Rahmen zu klein': bild(objekte=[{'klasse': 'Tasse', 'rahmen': [5, 5, 6, 6]}]),
            'Rahmen außerhalb': bild(objekte=[{'klasse': 'Tasse', 'rahmen': [700, 10, 760, 60]}]),
            'Rahmen mit Text': bild(objekte=[{'klasse': 'Tasse', 'rahmen': ['a', 1, 2, 3]}]),
            'Rahmen mit drei Zahlen': bild(objekte=[{'klasse': 'Tasse', 'rahmen': [1, 2, 3]}]),
            'Entfernung zu groß': bild(entfernung_m=40),
            'Entfernung als Text': bild(entfernung_m='2'),
            'geprueft als Text': bild(geprueft='ja'),
        }
        for name, d in faelle.items():
            with self.subTest(name), self.assertRaises(BildsatzFehler):
                bs.aus_daten(d, self.ordner)
        doppelt = daten()
        doppelt['bilder'] = doppelt['bilder'] * 2
        with self.assertRaisesRegex(BildsatzFehler, 'doppelt'):
            bs.aus_daten(doppelt, self.ordner)

    def test_rahmen_wird_sortiert_und_beschnitten(self):
        self.assertEqual(bs.rahmen_lesen([60, 80, 10, 20], 640, 360, 'r'), (10.0, 20.0, 60.0, 80.0))
        self.assertEqual(bs.rahmen_lesen([-5, -5, 700, 400], 640, 360, 'r'), (0.0, 0.0, 640.0, 360.0))

    def test_notiz_wird_gesaeubert(self):
        d = daten()
        d['bilder'][0]['notiz'] = 'Küche\n\x00 abends' + 'x' * 300
        bild = bs.aus_daten(d, self.ordner).bilder[0]
        self.assertTrue(bild.notiz.startswith('Küche abends'))
        self.assertLessEqual(len(bild.notiz), 120)


class Bildgroesse(MitOrdner):
    def test_png_und_jpeg(self):
        (self.ordner / 'a.png').write_bytes(png_bytes(33, 21))
        (self.ordner / 'b.jpg').write_bytes(jpeg_kopf(640, 360))
        self.assertEqual(bs.bildgroesse(self.ordner / 'a.png'), (33, 21))
        self.assertEqual(bs.bildgroesse(self.ordner / 'b.jpg'), (640, 360))

    def test_anderes_wird_abgelehnt(self):
        (self.ordner / 'c.jpg').write_bytes(b'kein Bild')
        (self.ordner / 'd.jpg').write_bytes(b'\xff\xd8\xff\xe0\x00\x04ab')      # endet vor der Größe
        for name in ('c.jpg', 'd.jpg'):
            with self.subTest(name), self.assertRaises(BildsatzFehler):
                bs.bildgroesse(self.ordner / name)


class Schreiben(MitOrdner):
    def test_nichts_ins_repository(self):
        self.assertTrue(bs.im_repository(ORDNER / 'neu'))
        self.assertTrue(bs.im_repository(ORDNER.parent / 'docs'))
        self.assertFalse(bs.im_repository(ORDNER / 'beispiel'))
        self.assertFalse(bs.im_repository(self.ordner))
        satz = self.satz()
        satz.ordner = ORDNER / 'fotos'
        with self.assertRaisesRegex(BildsatzFehler, 'Repository'):
            bs.speichern(satz)
        self.assertFalse((ORDNER / 'fotos').exists())

    def test_speichern_ersetzt_ganz_und_laesst_nichts_liegen(self):
        satz = self.satz()
        satz.bilder[0].notiz = 'geändert'
        bs.speichern(satz)
        self.assertEqual(json.loads((satz.ordner / 'bildsatz.json').read_text('utf-8'))['bilder'][0]['notiz'],
                         'geändert')
        self.assertEqual([p.name for p in satz.ordner.iterdir() if p.name.startswith('.')], [])

    def test_neue_dateien_werden_eingetragen(self):
        satz = self.satz()
        (satz.ordner / 'neu_1.png').write_bytes(png_bytes(40, 30))
        (satz.ordner / 'neu 2.png').write_bytes(png_bytes(40, 30))      # Leerzeichen: nicht erlaubt
        (satz.ordner / 'kaputt.jpg').write_bytes(b'nix')
        (satz.ordner / 'notiz.txt').write_text('x', encoding='utf-8')
        self.assertEqual(bs.dateien_aufnehmen(satz), ['neu_1.png'])
        neu = satz.bild('neu_1.png')
        self.assertEqual((neu.breite, neu.hoehe, neu.geprueft), (40, 30, False))
        self.assertEqual(bs.dateien_aufnehmen(satz), [])

    def test_aufgenommenes_bild_ablegen(self):
        satz = bs.lesen_oder_neu(self.ordner / 'frisch')
        erstes = bs.bild_hinzufuegen(satz, jpeg_kopf(640, 360), 2.5)
        zweites = bs.bild_hinzufuegen(satz, png_bytes(20, 10), None, notiz='ohne')
        self.assertEqual((erstes.datei, erstes.breite, erstes.entfernung_m, erstes.geprueft),
                         ('b_0001.jpg', 640, 2.5, False))
        self.assertEqual(zweites.datei, 'b_0002.png')
        self.assertEqual([b.datei for b in bs.lesen(satz.ordner).bilder], ['b_0001.jpg', 'b_0002.png'])
        with self.assertRaises(BildsatzFehler):
            bs.bild_hinzufuegen(satz, b'GIF89a', 1.0)
        with self.assertRaises(BildsatzFehler):
            bs.bild_hinzufuegen(satz, jpeg_kopf(640, 360), 99)
        self.assertEqual(bs.naechster_name(satz.ordner), 'b_0003.jpg')
        self.assertEqual(sorted(p.name for p in satz.ordner.iterdir()),
                         ['b_0001.jpg', 'b_0002.png', 'bildsatz.json'], 'kein Bild ohne Eintrag')



class Speicherbilder(MitOrdner):
    def test_groesse_aus_bytes(self):
        self.assertEqual(bs.bildgroesse_aus_bytes(jpeg_kopf(640, 360)), (640, 360))
        self.assertEqual(bs.bildgroesse_aus_bytes(png_bytes(12, 7)), (12, 7))
        with self.assertRaises(BildsatzFehler):
            bs.bildgroesse_aus_bytes(b'kein Bild')

    def test_foto_entfernen(self):
        satz = bs.lesen_oder_neu(self.ordner / 's1')
        erstes = bs.bild_hinzufuegen(satz, jpeg_kopf(640, 360), 1.0)
        zweites = bs.bild_hinzufuegen(satz, jpeg_kopf(640, 360) + b'2', 1.0)
        bs.bild_entfernen(satz, zweites.datei)
        self.assertEqual([b.datei for b in bs.lesen(satz.ordner).bilder], [erstes.datei])
        self.assertFalse((satz.ordner / zweites.datei).exists())
        with self.assertRaisesRegex(BildsatzFehler, 'nicht im Bildsatz'):
            bs.bild_entfernen(satz, 'fremd.jpg')
        satz.ordner = ORDNER / 'fotos'
        with self.assertRaisesRegex(BildsatzFehler, 'Repository'):
            bs.bild_entfernen(satz, erstes.datei)


if __name__ == '__main__':
    unittest.main()

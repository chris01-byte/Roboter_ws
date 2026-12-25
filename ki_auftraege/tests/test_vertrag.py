"""Vertrag: Anfrage prüfen und Modellantwort prüfen."""
import json
import unittest

from hilfe import beispiel

from auftrag.vertrag import (MAX_ANFRAGE_BYTES, MAX_TEXT_ZEICHEN, VertragsFehler,
                             anfrage_aus_bytes, anfrage_lesen, antwort_schema,
                             modellantwort_pruefen, saeubern)


def fehlerfeld(daten) -> str:
    try:
        anfrage_lesen(daten)
    except VertragsFehler as fehler:
        return fehler.feld
    raise AssertionError('kein Fehler')


class AnfrageTest(unittest.TestCase):
    def test_gueltige_anfrage(self):
        anfrage = anfrage_lesen(beispiel(schritt=2, verlauf=[
            {'schritt': 1, 'art': 'fahre', 'raum_id': 'bad', 'ergebnis': 'angekommen',
             'meldung': 'Angekommen in „Bad“'}]))
        self.assertEqual([r.name for r in anfrage.raeume], ['Bad', 'Küche', 'Flur'])
        self.assertTrue(anfrage.standort.bestaetigt)
        self.assertEqual(anfrage.verlauf[0].ergebnis, 'angekommen')

    def test_fehlende_und_falsche_felder(self):
        daten = beispiel()
        del daten['auftrag']
        self.assertEqual(fehlerfeld(daten), 'auftrag')
        self.assertEqual(fehlerfeld(beispiel(schema_version=2)), 'schema_version')
        self.assertEqual(fehlerfeld(beispiel(schritt=0)), 'schritt')
        self.assertEqual(fehlerfeld(beispiel(schritt=True)), 'schritt')
        self.assertEqual(fehlerfeld(beispiel(auftrag='   ')), 'auftrag')
        self.assertEqual(fehlerfeld(beispiel(auftrag_id='a b')), 'auftrag_id')
        self.assertEqual(fehlerfeld(beispiel(raeume={'id': 'x'})), 'raeume')
        self.assertEqual(fehlerfeld(beispiel(standort={'raum_id': 'bad', 'bestaetigt': 'ja'})),
                         'standort.bestaetigt')

    def test_doppelte_raum_id(self):
        raeume = [{'id': 'bad', 'name': 'Bad'}, {'id': 'bad', 'name': 'Bad 2'}]
        self.assertEqual(fehlerfeld(beispiel(raeume=raeume)), 'raeume[1].id')

    def test_verlauf_muss_vor_dem_schritt_liegen_und_aufsteigen(self):
        eintrag = {'schritt': 1, 'art': 'fahre', 'raum_id': 'bad', 'ergebnis': 'angekommen'}
        self.assertEqual(fehlerfeld(beispiel(schritt=1, verlauf=[eintrag])),
                         'verlauf[0].schritt')
        self.assertEqual(fehlerfeld(beispiel(schritt=3, verlauf=[eintrag, eintrag])),
                         'verlauf[1].schritt')
        falsch = dict(eintrag, ergebnis='irgendwas')
        self.assertEqual(fehlerfeld(beispiel(schritt=2, verlauf=[falsch])),
                         'verlauf[0].ergebnis')
        self.assertEqual(fehlerfeld(beispiel(schritt=2, verlauf=[{'schritt': 1, 'art': 'x'}])),
                         'verlauf[0].art')

    def test_ohne_standort_ist_nichts_bestaetigt(self):
        anfrage = anfrage_lesen(beispiel(standort={'raum_id': None, 'bestaetigt': True}))
        self.assertFalse(anfrage.standort.bestaetigt)

    def test_steuerzeichen_und_unsichtbares_werden_entfernt(self):
        anfrage = anfrage_lesen(beispiel(auftrag='Fahr\nins​ Bad\x00  jetzt'))
        self.assertEqual(anfrage.auftrag, 'Fahr ins Bad jetzt')
        self.assertEqual(saeubern('a' * 50, 10), 'a' * 10)

    def test_groessengrenze_und_json(self):
        with self.assertRaises(VertragsFehler):
            anfrage_aus_bytes(b'{' + b' ' * MAX_ANFRAGE_BYTES + b'}')
        with self.assertRaises(VertragsFehler):
            anfrage_aus_bytes(b'kein json')
        with self.assertRaises(VertragsFehler):
            anfrage_aus_bytes('[]'.encode())
        anfrage = anfrage_aus_bytes(json.dumps(beispiel()).encode('utf-8'))
        self.assertEqual(anfrage.auftrag_id, 'a-1')


class ModellantwortTest(unittest.TestCase):
    def setUp(self):
        self.anfrage = anfrage_lesen(beispiel())

    def pruefe(self, **daten):
        return modellantwort_pruefen(json.dumps(daten), self.anfrage)

    def test_fahre_wird_auf_die_raum_id_abgebildet(self):
        entscheidung = self.pruefe(art='fahre', raum='R2', text='zweiter Teil')
        self.assertEqual((entscheidung.art, entscheidung.raum_id), ('fahre', 'kueche'))

    def test_schema_beschraenkt_auf_die_liste(self):
        schema = antwort_schema(self.anfrage)
        self.assertEqual(schema['properties']['raum']['enum'], ['R1', 'R2', 'R3', ''])
        self.assertEqual(schema['required'], ['art', 'raum', 'text'])
        self.assertFalse(schema['additionalProperties'])

    def test_unbekannter_raum_wird_abgelehnt(self):
        for raum in ('R4', 'kueche', '', 'R0'):
            with self.assertRaises(VertragsFehler, msg=raum):
                self.pruefe(art='fahre', raum=raum, text='x')

    def test_nicht_dorthin_wo_amadeus_bestaetigt_steht(self):
        with self.assertRaises(VertragsFehler):
            self.pruefe(art='fahre', raum='R3', text='Flur')
        unbestaetigt = anfrage_lesen(beispiel(standort={'raum_id': 'flur', 'bestaetigt': False}))
        entscheidung = modellantwort_pruefen(
            json.dumps({'art': 'fahre', 'raum': 'R3', 'text': 'x'}), unbestaetigt)
        self.assertEqual(entscheidung.raum_id, 'flur')

    def test_kein_dritter_versuch_nach_zwei_fehlschlaegen(self):
        gescheitert = {'art': 'fahre', 'raum_id': 'kueche', 'ergebnis': 'fehlgeschlagen'}
        einmal = anfrage_lesen(beispiel(schritt=2, verlauf=[dict(gescheitert, schritt=1)]))
        antwort = json.dumps({'art': 'fahre', 'raum': 'R2', 'text': 'nochmal'})
        self.assertEqual(modellantwort_pruefen(antwort, einmal).raum_id, 'kueche')
        zweimal = anfrage_lesen(beispiel(schritt=3, verlauf=[dict(gescheitert, schritt=1),
                                                             dict(gescheitert, schritt=2)]))
        with self.assertRaises(VertragsFehler):
            modellantwort_pruefen(antwort, zweimal)

    def test_rueckfragen_sind_begrenzt(self):
        frage = {'art': 'frage', 'frage': 'Welches?', 'antwort': 'egal'}
        anfrage = anfrage_lesen(beispiel(schritt=3, verlauf=[dict(frage, schritt=1),
                                                             dict(frage, schritt=2)]))
        with self.assertRaises(VertragsFehler):
            modellantwort_pruefen(json.dumps({'art': 'frage', 'raum': '', 'text': 'Wohin?'}),
                                  anfrage)
        with self.assertRaises(VertragsFehler):
            self.pruefe(art='frage', raum='', text='  ')

    def test_unbrauchbare_antworten(self):
        for text in (None, '', 'kein json', '[]', '{"art": "tanzen", "raum": "", "text": ""}',
                     '{"art": "fahre", "raum": 2, "text": ""}'):
            with self.assertRaises(VertragsFehler, msg=repr(text)):
                modellantwort_pruefen(text, self.anfrage)

    def test_kennungen_im_text_werden_zu_raumnamen(self):
        for text, erwartet in (
                ('Er steht schon im Zielraum R2 (Küche).', 'Er steht schon im Zielraum „Küche“.'),
                ('Meinst du R1, nicht den Flur (R3)?', 'Meinst du „Bad“, nicht den Flur?'),
                ('Soll ich zu R2 fahren?', 'Soll ich zu „Küche“ fahren?'),
                ('R9 gibt es nicht, OR2 auch nicht.', 'R9 gibt es nicht, OR2 auch nicht.')):
            with self.subTest(text=text):
                self.assertEqual(self.pruefe(art='frage', raum='', text=text).text, erwartet)
        lang = self.pruefe(art='frage', raum='', text='R1 ' * 99).text
        self.assertLessEqual(len(lang), MAX_TEXT_ZEICHEN)

    def test_codeblock_und_leere_texte_werden_geduldet(self):
        entscheidung = modellantwort_pruefen(
            '```json\n{"art": "fertig", "raum": "", "text": ""}\n```', self.anfrage)
        self.assertEqual((entscheidung.art, entscheidung.text), ('fertig', 'Auftrag erledigt.'))
        lang = self.pruefe(art='geht_nicht', raum='', text='x' * 1000)
        self.assertEqual(len(lang.text), 300)


if __name__ == '__main__':
    unittest.main()

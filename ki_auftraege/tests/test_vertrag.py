"""Vertrag: Die Anfrage der App wird ganz verstanden oder ganz abgelehnt."""
import json
import unittest

from hilfe import beispiel

from auftrag.vertrag import (MAX_ANFRAGE_BYTES, VertragsFehler, anfrage_aus_bytes,
                             anfrage_lesen, saeubern)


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


if __name__ == '__main__':
    unittest.main()

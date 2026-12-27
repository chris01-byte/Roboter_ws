"""Entscheider: Regeln, zweiter Versuch, Rückfall und die Antwort für die App."""
import json
import unittest

from hilfe import NICHTS, Skript, beispiel, versteht

from auftrag.entscheider import entscheide
from auftrag.modelle import Rohantwort
from auftrag.vertrag import anfrage_lesen


class EntscheiderTest(unittest.TestCase):
    def test_gueltige_antwort(self):
        entscheidung = entscheide(anfrage_lesen(beispiel()), Skript(versteht('Bad', 'Küche')))
        self.assertEqual((entscheidung.art, entscheidung.raum_id, entscheidung.quelle,
                          entscheidung.versuche), ('fahre', 'bad', 'modell', 1))

    def test_zweiter_versuch_mit_hinweis(self):
        modell = Skript('Ich fahre in die Küche!', versteht('Bad', 'Küche'))
        entscheidung = entscheide(anfrage_lesen(beispiel()), modell)
        self.assertEqual((entscheidung.raum_id, entscheidung.versuche), ('bad', 2))
        self.assertIn('kein JSON', modell.anweisungen[1].text)
        self.assertEqual(entscheidung.fehler, ['modell: kein JSON'])

    def test_zweimal_ungueltig_ergibt_geht_nicht(self):
        modell = Skript('Ich fahre in die Küche!', versteht('Küche', verlangt='fliegen'))
        entscheidung = entscheide(anfrage_lesen(beispiel()), modell)
        self.assertEqual((entscheidung.art, entscheidung.quelle, entscheidung.raum_id),
                         ('geht_nicht', 'rueckfall', None))
        self.assertEqual(len(entscheidung.fehler), 2)

    def test_der_vorschlag_zeigt_was_verstanden_wurde(self):
        """Jeder Raum, den der Auftrag nennt, kommt vor: als Ziel, danach oder als keines."""
        anfrage = anfrage_lesen(beispiel())
        for modell, text in ((versteht('Bad', 'Küche'), 'danach: Küche'),
                             (versteht('Küche'), 'kein Ziel: Bad'),
                             (versteht('Küche', 'Flur', nebenbei=['Bad']),
                              'danach: Flur · kein Ziel: Bad')):
            with self.subTest(modell=modell):
                self.assertEqual(entscheide(anfrage, Skript(modell)).text, text)
        in_der_kueche = anfrage_lesen(beispiel(standort={'raum_id': 'kueche', 'bestaetigt': True}))
        self.assertEqual(entscheide(in_der_kueche, Skript(versteht('Küche'))).text,
                         'Fertig. Nicht angefahren: Bad.')

    def test_dienst_weg_ohne_zweiten_versuch(self):
        modell = Skript(Rohantwort(None, 0.1, 'nicht_erreichbar'), versteht('Bad'))
        entscheidung = entscheide(anfrage_lesen(beispiel()), modell)
        self.assertEqual((entscheidung.art, entscheidung.text), ('geht_nicht', 'KI nicht erreichbar.'))
        self.assertEqual(len(modell.anweisungen), 1)

    def test_unlesbare_antwort_bekommt_zweiten_versuch(self):
        modell = Skript(Rohantwort(None, 0.1, 'antwort_unlesbar'), versteht('Bad'))
        self.assertEqual(entscheide(anfrage_lesen(beispiel()), modell).raum_id, 'bad')

    def test_regeln_ohne_modell(self):
        modell = Skript()
        faelle = [
            (beispiel(schritt=2, verlauf=[{'schritt': 1, 'art': 'fahre', 'raum_id': 'bad',
                                           'ergebnis': 'beendet'}]), 'geht_nicht'),
            (beispiel(schritt=2, verlauf=[{'schritt': 1, 'art': 'fahre', 'raum_id': 'bad',
                                           'ergebnis': 'abgelehnt'}]), 'fertig'),
            (beispiel(schritt=7), 'geht_nicht'),
            (beispiel(raeume=[], standort={'raum_id': None}), 'geht_nicht'),
        ]
        for daten, art in faelle:
            entscheidung = entscheide(anfrage_lesen(daten), modell, max_schritte=6)
            self.assertEqual((entscheidung.art, entscheidung.quelle), (art, 'regel'))
        self.assertEqual(modell.anweisungen, [])

    def test_antwort_fuer_die_app(self):
        anfrage = anfrage_lesen(beispiel())
        antwort = entscheide(anfrage, Skript(versteht('Küche', nebenbei=['Bad']))).als_antwort(anfrage)
        self.assertEqual({k: antwort[k] for k in ('schema_version', 'auftrag_id', 'schritt', 'art',
                                                  'raum_id', 'raum_name', 'text')},
                         {'schema_version': 1, 'auftrag_id': 'a-1', 'schritt': 1, 'art': 'fahre',
                          'raum_id': 'kueche', 'raum_name': 'Küche', 'text': 'kein Ziel: Bad'})
        json.dumps(antwort)
        ohne_fahrt = entscheide(anfrage, Skript(NICHTS))
        self.assertNotIn('raum_id', ohne_fahrt.als_antwort(anfrage))


if __name__ == '__main__':
    unittest.main()

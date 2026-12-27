"""Die App und der Dienst prüfen dieselben Beispiele (``app_beispiele.json``).

Hier die Seite des Dienstes: Er nimmt jede Anfrage der App an und gibt bei
der genannten Modellantwort genau die Antwort, die die App versteht. Die
Seite der App steht in ``TextOrderTests.swift`` (KONZEPT 6.2).
"""
import json
import unittest
from pathlib import Path

from hilfe import Skript

from auftrag.entscheider import entscheide
from auftrag.vertrag import anfrage_aus_bytes, saeubern

BEISPIELE = json.loads(
    (Path(__file__).with_name('app_beispiele.json')).read_text(encoding='utf-8'))


def antwort_des_dienstes(anfrage, *modell) -> dict:
    """``None`` als Modellantwort: Der Dienst antwortet, ohne die KI zu fragen."""
    skript = Skript(*modell)
    antwort = entscheide(anfrage, skript).als_antwort(anfrage)
    assert len(skript.anweisungen) == len([m for m in modell if m is not None])
    assert antwort.pop('dauer_s') >= 0
    return antwort


class AppBeispieleTest(unittest.TestCase):
    def test_ablauf_der_app(self):
        self.assertEqual([s['anfrage']['schritt'] for s in BEISPIELE['ablauf']], [1, 2, 3, 4, 5])
        for schritt in BEISPIELE['ablauf']:
            with self.subTest(schritt=schritt['anfrage']['schritt']):
                anfrage = anfrage_aus_bytes(
                    json.dumps(schritt['anfrage'], ensure_ascii=False).encode('utf-8'))
                # Ganz verstanden: Was die App schickt, kommt unverändert an.
                self.assertEqual(anfrage.auftrag, schritt['anfrage']['auftrag'])
                self.assertEqual([{'id': r.id, 'name': r.name} for r in anfrage.raeume],
                                 schritt['anfrage']['raeume'])
                self.assertEqual({'raum_id': anfrage.standort.raum_id,
                                  'bestaetigt': anfrage.standort.bestaetigt},
                                 schritt['anfrage']['standort'])
                self.assertEqual(len(anfrage.verlauf), len(schritt['anfrage']['verlauf']))

                self.assertEqual(antwort_des_dienstes(anfrage, schritt['modell']),
                                 schritt['antwort'])

    def test_unbekannt_nachgefragt_bestaetigt(self):
        self.assertEqual(len(BEISPIELE['namensprobe']), 2)
        for schritt in BEISPIELE['namensprobe']:
            with self.subTest(schritt=schritt['anfrage']['schritt']):
                anfrage = anfrage_aus_bytes(json.dumps(schritt['anfrage']).encode('utf-8'))
                self.assertEqual(antwort_des_dienstes(anfrage, schritt['modell']),
                                 schritt['antwort'])

    def test_rueckfall_ist_als_solcher_erkennbar(self):
        fall = BEISPIELE['rueckfall']
        anfrage = anfrage_aus_bytes(json.dumps(fall['anfrage']).encode('utf-8'))
        self.assertEqual(antwort_des_dienstes(anfrage, fall['modell'], fall['modell']),
                         fall['antwort'])

    def test_saeubern_wie_in_der_app(self):
        for fall in BEISPIELE['saeubern']:
            with self.subTest(text=fall['text']):
                self.assertEqual(saeubern(fall['text'], fall['hoechstens']), fall['sauber'])


if __name__ == '__main__':
    unittest.main()

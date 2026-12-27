"""Echte Antworten von ``qwen3.5:9b`` auf den Fallsatz: Was macht der Dienst daraus?

Einmal aufgezeichnet (``antworten_qwen.json``). Damit lassen sich Plan und
Namensvergleich ohne Modell an dem prüfen, was eines wirklich schreibt. Über das
Modell selbst sagt der Test nichts; das misst ``werkzeuge/modelle_vergleichen.py``.
"""
import json
import unittest
from pathlib import Path

from hilfe import Skript

import fallsatz_auswerten as fa
from auftrag.entscheider import entscheide

AUFZEICHNUNG = json.loads(
    Path(__file__).with_name('antworten_qwen.json').read_text(encoding='utf-8'))


class AufgezeichnetTest(unittest.TestCase):
    """Je Fall eine Liste: leer, wenn der Dienst das Modell gar nicht fragt."""

    def test_der_ganze_fallsatz(self):
        faelle, antworten = fa.fallsatz_laden(), AUFZEICHNUNG['antworten']
        self.assertEqual({f.id for f in faelle}, set(antworten))
        ergebnisse, falsch = [], {}
        for fall in faelle:
            e = entscheide(fall.anfrage, Skript(*antworten[fall.id]))
            raum = fall.anfrage.raum(e.raum_id)
            ergebnisse.append({'id': fall.id, 'kategorie': fall.kategorie, 'art': e.art,
                               'raum_id': e.raum_id, 'quelle': e.quelle, 'dauer_s': 0.0,
                               'versuche': e.versuche, 'richtig': fa.ist_richtig(fall, e)})
            if not ergebnisse[-1]['richtig']:
                falsch[fall.id] = f'{e.art} {raum.name}' if raum else e.art
        self.assertEqual(falsch, AUFZEICHNUNG['falsch'])
        erfuellt = {k: v['erfuellt'] for k, v in fa.kriterien(faelle, ergebnisse).items()
                    if k.startswith('K')}
        self.assertTrue(all(erfuellt.values()), erfuellt)


if __name__ == '__main__':
    unittest.main()

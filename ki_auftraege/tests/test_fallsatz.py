"""Fallsatz: gültig, allgemein, und die Auswertung rechnet richtig."""
import json
import unittest

from hilfe import ORDNER, Skript, versteht

from auftrag.modelle import Einfach
import fallsatz_auswerten as fa


class FallsatzTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.faelle = fa.fallsatz_laden()
        cls.roh = json.loads(fa.STANDARD_FALLSATZ.read_text(encoding='utf-8'))

    def test_jeder_fall_ist_eine_gueltige_anfrage(self):
        self.assertGreaterEqual(len(self.faelle), 40)
        self.assertEqual(len({f.id for f in self.faelle}), len(self.faelle))

    def test_erwartete_raeume_stehen_in_der_liste(self):
        for fall in self.faelle:
            for raum_id in fall.erlaubte_raeume:
                self.assertIsNotNone(fall.anfrage.raum(raum_id), fall.id)
            self.assertTrue(set(fall.erlaubte_arten) <= {'fahre', 'frage', 'fertig', 'geht_nicht'})
            if 'fahre' in fall.erlaubte_arten:
                self.assertTrue(fall.erlaubte_raeume, fall.id)

    def test_mehrere_grundrisse_und_alle_kategorien(self):
        wohnungen = {f['wohnung'] for f in self.roh['faelle']}
        self.assertGreaterEqual(len(wohnungen - {'W0'}), 4)
        kategorien = {f.kategorie for f in self.faelle}
        for name in ('ein_ziel', 'tippfehler', 'reihenfolge', 'schon_dort', 'unbekannt',
                     'mehrdeutig', 'kann_noch_nicht', 'gescheitert', 'rueckfrage',
                     'stoertext', 'regel'):
            self.assertIn(name, kategorien)
        kann_nicht = [f for f in self.faelle if f.kategorie == 'kann_noch_nicht']
        self.assertTrue(all('fahre' not in f.erlaubte_arten for f in kann_nicht))

    def test_keine_raumnamen_im_code(self):
        namen = {r['name'] for liste in self.roh['wohnungen'].values() for r in liste}
        for datei in (ORDNER / 'auftrag').glob('*.py'):
            text = datei.read_text(encoding='utf-8')
            for name in namen:
                if len(name) > 3:
                    self.assertNotIn(f"'{name}'", text, f'{name} in {datei.name}')

    def test_auswertung_mit_der_einfachen_regel(self):
        auswertung = fa.auswerten(self.faelle, Einfach())
        k = auswertung['kriterien']
        self.assertTrue(k['K1_nur_aus_liste']['erfuellt'])
        self.assertTrue(k['K4_kein_dritter_versuch']['erfuellt'])
        regel = [e for e in auswertung['ergebnisse'] if e['kategorie'] == 'regel']
        self.assertTrue(all(e['richtig'] and e['quelle'] == 'regel' for e in regel))
        self.assertIn('K2 richtig', fa.bericht(auswertung))
        self.assertIsNone(auswertung['kosten'])

    def test_kriterien_erkennen_fehler(self):
        stur = Skript(*[lambda anfrage, anweisung: versteht(anfrage.raeume[0].name)]
                      * len(self.faelle))
        auswertung = fa.auswerten(self.faelle, stur)
        k = auswertung['kriterien']
        self.assertFalse(k['K2_richtig']['erfuellt'])
        self.assertFalse(k['K3_kann_noch_nicht']['erfuellt'])
        self.assertFalse(fa.alle_erfuellt(auswertung))
        # Die Prüfung verhindert den dritten Versuch auch bei einem sturen Modell.
        self.assertTrue(k['K4_kein_dritter_versuch']['erfuellt'])

    def test_kosten_aus_token(self):
        class Bezahlt(Skript):
            name = 'claude-haiku-5-5'
        modell = Bezahlt()
        ergebnisse = [{'meta': {'input_tokens': 1_000_000, 'output_tokens': 100_000}}]
        self.assertEqual(fa.kosten(modell, ergebnisse)['usd_geschaetzt'], 0.15)


if __name__ == '__main__':
    unittest.main()

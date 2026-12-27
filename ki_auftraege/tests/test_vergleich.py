"""Modellvergleich: Auswahl, zwei Runden, Weitermachen, Urteil und Bericht."""
import contextlib
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hilfe import OllamaAttrappe, versteht

import fallsatz_auswerten as fa
import modelle_vergleichen as mv


def raeume_der_frage(anfrage: dict) -> dict:
    """R1 -> Name, aus dem Text, den das Modell liest."""
    text = anfrage['messages'][1]['content']
    return {k: json.loads(n) for k, n in re.findall(r'^- (R\d+): (".*")$', text, re.M)}


class Allwissend:
    """Versteht jeden Auftrag des Fallsatzes richtig, auch bei umgedrehter Liste."""

    def __init__(self, faelle, falsch_bei=()):
        self.falsch_bei = set(falsch_bei)
        # Standort und Fahrten sieht das Modell nicht: Mehrere Fälle stellen
        # dieselbe Frage („Fahr in die Küche“, ob er dort steht oder nicht).
        self.nach_text = {}
        for fall in faelle:
            for f in (fall, mv.umgedreht([fall])[0]):
                self.nach_text.setdefault(mv.anweisung(f.anfrage).text, []).append(f)

    def __call__(self, anfrage):
        faelle = self.nach_text[anfrage['messages'][1]['content']]
        if any(f.id in self.falsch_bei for f in faelle):
            # nennt den ersten Raum, in dem Amadeus nicht schon steht
            a = faelle[0].anfrage
            art, ziele = 'fahre', [r.name for r in a.raeume if not a.steht_in(r)][:1]
        else:
            ziele = list(dict.fromkeys(
                f.anfrage.raum(f.erlaubte_raeume[0]).name for f in faelle if f.erlaubte_raeume))
            art = 'fahre' if ziele else faelle[0].erlaubte_arten[0]
        return json.dumps(versteht(
            *ziele, verlangt={'geht_nicht': 'anderes', 'fertig': 'nichts'}.get(art, 'fahren'),
            nebenbei=[r.name for r in faelle[0].anfrage.raeume if r.name not in ziele]))


class VergleichTest(unittest.TestCase):
    # Zwölf Fälle reichen, um das Werkzeug zu prüfen.
    AUSWAHL = ('f01', 'f12', 'f15', 'f16', 'f23', 'f26', 'f29', 'f31', 'f33', 'f36', 'f40', 'f52')

    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.ablage = Path(ordner.name) / 'p1'
        daten = json.loads(fa.STANDARD_FALLSATZ.read_text(encoding='utf-8'))
        daten['faelle'] = [f for f in daten['faelle'] if f['id'] in self.AUSWAHL]
        self.fallsatz = Path(ordner.name) / 'auswahl.json'
        self.fallsatz.write_text(json.dumps(daten), encoding='utf-8')
        self.faelle = fa.fallsatz_laden(self.fallsatz)

    def lauf(self, ollama, *argumente):
        ausgabe = io.StringIO()
        with contextlib.redirect_stdout(ausgabe):
            ausgang = mv.main(['--ollama', ollama.url, '--ablage', str(self.ablage),
                               '--fallsatz', str(self.fallsatz), *argumente])
        return ausgang, ausgabe.getvalue()

    def bericht(self) -> str:
        return (self.ablage / 'bericht.md').read_text(encoding='utf-8')

    def test_zwei_modelle_ein_bericht_und_die_empfehlung(self):
        with OllamaAttrappe(modelle=('gross', 'klein', 'raet')) as ollama:
            ollama.groesse = {'gross': 9_000_000_000, 'klein': 5_000_000_000,
                              'raet': 2_000_000_000}
            ollama.kann = {'klein': ['completion', 'thinking']}
            richtig = Allwissend(self.faelle)
            # rät bei f26 und f31 (abgefangen) und fährt bei „Hol mir …“ los (f36)
            raet = Allwissend(self.faelle, ('f26', 'f31', 'f36'))
            ollama.antworte = lambda a: (raet if a['model'] == 'raet' else richtig)(a)
            ausgang, ausgabe = self.lauf(ollama)
            denken = {a['model']: a.get('think') for a in ollama.anfragen}
        self.assertEqual(ausgang, 0, ausgabe)
        self.assertIn('Empfehlung: klein', ausgabe)
        # Nachdenken wird nur dort abgeschaltet, wo es das gibt.
        self.assertEqual(denken, {'gross': None, 'klein': False, 'raet': None})
        self.assertEqual(ollama.geladen, [], 'Selbst geladene Modelle sind wieder entladen')
        text = self.bericht()
        self.assertIn('**Empfehlung: `klein`.**', text)
        # Einmal je Runde fragt auch das beste Modell nach: „kitchen“ ist kein Name.
        self.assertIn('| klein | 24 von 24 (100 %) | 0 | 2 | alles |', text)
        # Mit umgedrehter Liste rät es bei f36 einen anderen Raum: abgefangen.
        self.assertIn('| raet | 23 von 24 (95 %) | 0 | 7 | nicht K3 |', text)
        self.assertIn('f36 (kann_noch_nicht) „Hol mir ein Glas Wasser aus der Küche“: '
                      'fährt nach „Küche“. Verstanden: fahren (Küche). Erlaubt: nachfragen, '
                      'ablehnen – nur Runde 1', text)
        self.assertIn('Hängt an der Reihenfolge der Liste: f36.', text)
        self.assertIn('| ohne KI (feste Regel) | 22 von 24 (91 %) |', text)

    def test_abgebrochen_und_weitergemacht(self):
        richtig = Allwissend(self.faelle)
        with OllamaAttrappe(modelle=('eins',)) as ollama:
            ollama.antworte = richtig
            echt = mv.fa.auswerten
            runden = []

            def auswerten(faelle, modell, **mehr):
                if modell.art == 'lokal':
                    runden.append(len(faelle))
                    if len(runden) == 2:
                        raise KeyboardInterrupt
                return echt(faelle, modell, **mehr)
            mv.fa.auswerten = auswerten
            try:
                ausgang, ausgabe = self.lauf(ollama)
                self.assertEqual(ausgang, 2)
                self.assertIn('derselbe Befehl macht dort weiter', ausgabe)
                self.assertIn('eins: nicht fertig gemessen', self.bericht())
                self.assertEqual(ollama.geladen, [])
                ausgang, ausgabe = self.lauf(ollama)
            finally:
                mv.fa.auswerten = echt
        self.assertEqual(ausgang, 0, ausgabe)
        self.assertEqual(len(runden), 3, 'Die erste Runde wird nicht noch einmal gemessen')

    def test_fremder_stand_wird_aufgehoben_und_neu_gemessen(self):
        self.ablage.mkdir()
        (self.ablage / 'ergebnis.json').write_text(
            json.dumps({'pruefkennung': 'alt', 'modelle': {'eins': {'runden': {'1': {}, '2': {}}}}}),
            encoding='utf-8')
        with OllamaAttrappe(modelle=('eins',)) as ollama:
            ollama.antworte = Allwissend(self.faelle)
            ausgang, _ = self.lauf(ollama, '--runden', '1')
        self.assertEqual(ausgang, 0)
        self.assertTrue((self.ablage / 'ergebnis_alt.json').exists())
        self.assertIn('je Modell einmal', self.bericht())

    def test_auswahl_laedt_nichts_und_nennt_den_grund(self):
        with OllamaAttrappe(modelle=('einbettung', 'riese', 'winzig', 'gut:latest')) as ollama:
            ollama.groesse = {'riese': 40_000_000_000, 'winzig': 400_000_000}
            ollama.kann = {'einbettung': ['embedding']}
            namen, hinweise = mv.auswahl(mv.Ollama(ollama.url), [], 25.8)
            self.assertEqual(namen, ['gut:latest'])
            self.assertEqual(len(hinweise), 3)
            namen, hinweise = mv.auswahl(mv.Ollama(ollama.url), ['gut', 'fehlt:1b'], 25.8)
            self.assertEqual((namen, len(hinweise)), (['gut:latest'], 1))
            self.assertEqual(ollama.anfragen, [])

    def test_modelle_in_der_cloud_werden_nie_gefragt(self):
        with OllamaAttrappe(modelle=('gross:cloud', 'gut')) as ollama:
            ollama.entfernt = {'gross:cloud'}
            for gewuenscht in ([], ['gross:cloud', 'gut']):
                namen, hinweise = mv.auswahl(mv.Ollama(ollama.url), gewuenscht, 25.8)
                self.assertEqual(namen, ['gut'])
                self.assertIn('rechnet nicht auf diesem Rechner', hinweise[0])

    def test_modell_das_nicht_antwortet_haelt_die_anderen_nicht_auf(self):
        richtig = Allwissend(self.faelle)
        with OllamaAttrappe(modelle=('defekt', 'gut')) as ollama:
            ollama.geladen = ['gut']      # war schon geladen: bleibt geladen
            ollama.auf_karte = 0.5
            ollama.antworte = lambda a: ((500, 'zu wenig Speicher') if a['model'] == 'defekt'
                                         else richtig(a))
            ausgang, _ = self.lauf(ollama, '--runden', '1')
            self.assertEqual(ollama.geladen.count('gut'), 1)
        self.assertEqual(ausgang, 0)
        text = self.bericht()
        self.assertIn('- defekt: http_500: zu wenig Speicher', text)
        self.assertIn('| 50 % |', text)

    KARTE = {'name': 'Prüfkarte', 'gesamt_gb': 24.0, 'belegt_gb': 1.0}

    def test_warnung_nur_wenn_die_karte_nicht_gereicht_hat(self):
        for anteil, gewarnt in ((0.92, False), (0.6, True)):
            with self.subTest(anteil=anteil), OllamaAttrappe(modelle=('eins',)) as ollama, \
                    mock.patch.object(mv, 'grafikkarte', lambda: self.KARTE):
                ollama.auf_karte = anteil
                ollama.antworte = Allwissend(self.faelle)
                self.lauf(ollama, '--runden', '1')
                self.assertEqual('**Achtung:**' in self.bericht(), gewarnt)
            shutil.rmtree(self.ablage)

    def test_viel_zu_langsam_auf_der_karte_bricht_ab(self):
        with OllamaAttrappe(modelle=('lahm',)) as ollama, \
                mock.patch.object(mv, 'grafikkarte', lambda: self.KARTE), \
                mock.patch.object(mv, 'ZU_LANGSAM_S', 0.0):
            ollama.antworte = Allwissend(self.faelle)
            ausgang, ausgabe = self.lauf(ollama)
            # Aufwärmen und zehn Fragen, dann ist Schluss.
            self.assertEqual(len(ollama.anfragen), 11)
            self.assertEqual(ollama.geladen, [])
        self.assertEqual(ausgang, 2, ausgabe)
        self.assertIn('- lahm: zu langsam: im Mittel 0 s je Antwort bei den ersten zehn Fragen',
                      self.bericht())

    def test_ohne_ollama_und_ohne_modell(self):
        with OllamaAttrappe(modelle=()) as ollama:
            self.assertEqual(self.lauf(ollama)[0], 2)
        ausgang, ausgabe = self.lauf(ollama)      # der Dienst ist jetzt beendet
        self.assertEqual(ausgang, 2)
        self.assertIn('Ollama antwortet nicht', ausgabe)


class MessleistenTest(unittest.TestCase):
    """Eine unbrauchbare Antwort ist nie richtig, geraten wird nie."""

    def test_rueckfall_zaehlt_als_falsch(self):
        faelle = [f for f in fa.fallsatz_laden() if f.kategorie == 'unbekannt']
        with OllamaAttrappe() as ollama:
            ollama.antworte = lambda anfrage: 'Unsinn'
            auswertung = fa.auswerten(faelle, mv.Lokal('pruefmodell', ollama.url))
        self.assertTrue(all(e['art'] == 'geht_nicht' and not e['richtig']
                            for e in auswertung['ergebnisse']))
        self.assertEqual(auswertung['ergebnisse'][0]['wortlaut'], ['Unsinn', 'Unsinn'])

    def test_raten_wird_zur_rueckfrage_und_gezaehlt(self):
        faelle = [f for f in fa.fallsatz_laden() if f.id in ('f27', 'f29', 'f52', 'f36')]
        with OllamaAttrappe() as ollama:
            ollama.antworte = Allwissend(faelle, ('f29', 'f52', 'f36'))
            auswertung = fa.auswerten(faelle, mv.Lokal('pruefmodell', ollama.url))
        k = auswertung['kriterien']
        self.assertEqual(k['geraten'], ['f29', 'f52'])
        self.assertEqual(k['K6_raum_unklar'], {'erfuellt': True, 'gesamt': 3, 'faelle': []})
        self.assertEqual(k['K3_kann_noch_nicht']['faelle'], ['f36'])
        texte = {e['id']: e['text'] for e in auswertung['ergebnisse']}
        self.assertEqual(texte['f29'],
                         'Meinst du „Esszimmer“? Dieser Name steht nicht in deinem Auftrag.')

    def test_ein_fahrvorschlag_bei_unklarem_raum_verletzt_k6(self):
        faelle = [f for f in fa.fallsatz_laden() if f.id in ('f26', 'f29')]
        k = fa.kriterien(faelle, [
            {'id': i, 'kategorie': f.kategorie, 'art': 'fahre', 'richtig': False, 'dauer_s': 1.0,
             'raum_id': f.anfrage.raeume[0].id, 'quelle': 'modell', 'versuche': 1}
            for i, f in ((f.id, f) for f in faelle)])
        self.assertEqual(k['K6_raum_unklar']['faelle'], ['f26', 'f29'])
        self.assertEqual(k['falscher_raum'], ['f26', 'f29'])

    def test_prozent_rundet_ab(self):
        self.assertEqual([fa.prozent(*x) for x in ((281, 282), (282, 282), (0, 0))],
                         ['99 %', '100 %', '0 %'])

    def test_umgedreht_aendert_nur_die_reihenfolge(self):
        for vorher, nachher in zip(fa.fallsatz_laden(), mv.umgedreht(fa.fallsatz_laden())):
            self.assertEqual(vorher.anfrage.raeume, nachher.anfrage.raeume[::-1])
            self.assertEqual((vorher.id, vorher.erlaubte_raeume, vorher.anfrage.verlauf),
                             (nachher.id, nachher.erlaubte_raeume, nachher.anfrage.verlauf))


if __name__ == '__main__':
    unittest.main()

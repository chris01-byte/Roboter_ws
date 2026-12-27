"""Modelle: lokal gegen eine Ollama-Attrappe, Claude gegen eine SDK-Attrappe, einfache Regel."""
import json
import socket
import unittest
from unittest import mock

from hilfe import NICHTS, ClaudeAttrappe, OllamaAttrappe, beispiel, versteht

from auftrag.entscheider import entscheide
from auftrag.modelle import Claude, Einfach, Lokal
from auftrag.verstehen import anweisung
from auftrag.vertrag import anfrage_lesen

try:
    import anthropic
except ImportError:      # Das SDK ist nur für Claude nötig.
    anthropic = None


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class LokalTest(unittest.TestCase):
    def test_frage_mit_schema_temperatur_null_und_vorhalten(self):
        anfrage = anfrage_lesen(beispiel())
        with OllamaAttrappe() as ollama:
            ollama.antworten.append(json.dumps(versteht('Bad', 'Küche')))
            modell = Lokal('pruefmodell', url=ollama.url, denken=False)
            entscheidung = entscheide(anfrage, modell)
        self.assertEqual(entscheidung.raum_id, 'bad')
        gesendet = ollama.anfragen[0]
        self.assertEqual(gesendet['model'], 'pruefmodell')
        self.assertEqual(gesendet['options']['temperature'], 0.0)
        self.assertEqual(gesendet['options']['num_predict'], 600)
        self.assertEqual(gesendet['format']['properties']['raum']['enum'],
                         ['R1', 'R2', 'R3', ''])
        self.assertIs(gesendet['think'], False)
        self.assertEqual(gesendet['keep_alive'], '30m')
        self.assertEqual([m['role'] for m in gesendet['messages']], ['system', 'user'])
        self.assertEqual(entscheidung.meta.get('eval_count'), 12)

    def test_ohne_denkschalter_wird_keiner_gesendet(self):
        with OllamaAttrappe() as ollama:
            ollama.antworten.append(json.dumps(NICHTS))
            Lokal('pruefmodell', url=ollama.url).beantworte(
                anfrage_lesen(beispiel()), anweisung(anfrage_lesen(beispiel())))
        self.assertNotIn('think', ollama.anfragen[0])

    def test_fehler_als_wert(self):
        anfrage = anfrage_lesen(beispiel())
        frage = anweisung(anfrage)
        with OllamaAttrappe() as ollama:
            ollama.antworten += [(400, 'model does not support thinking'), 'kaputt']
            modell = Lokal('pruefmodell', url=ollama.url)
            abgelehnt = modell.beantworte(anfrage, frage)
            kaputt = modell.beantworte(anfrage, frage)
        self.assertEqual(abgelehnt.fehler, 'http_400')
        self.assertEqual(abgelehnt.meta['meldung'], 'model does not support thinking')
        self.assertEqual(kaputt.fehler, 'antwort_unlesbar')
        weg = Lokal('pruefmodell', url=f'http://127.0.0.1:{freier_port()}', zeitgrenze_s=2)
        self.assertEqual(weg.beantworte(anfrage, frage).fehler, 'nicht_erreichbar')
        self.assertFalse(weg.bereit())

    def test_bereit_nur_wenn_das_modell_vorhanden_ist(self):
        with OllamaAttrappe(modelle=('qwen3.5:9b',)) as ollama:
            self.assertTrue(Lokal('qwen3.5:9b', url=ollama.url).bereit())
            self.assertFalse(Lokal('qwen2.5', url=ollama.url).bereit())
            # Auch gleich nach dem Einschalten des Rechners, dessen Uhr dann bei 0 beginnt
            with mock.patch('auftrag.modelle.time.monotonic', return_value=5.0):
                self.assertTrue(Lokal('qwen3.5:9b', url=ollama.url).bereit())


class ClaudeTest(unittest.TestCase):
    def test_parameter_mit_schema_aufwand_und_rueckfall(self):
        client = ClaudeAttrappe(json.dumps(versteht('Bad', 'Küche')))
        modell = Claude('claude-opus-5-5', client=client)
        entscheidung = entscheide(anfrage_lesen(beispiel()), modell)
        self.assertEqual(entscheidung.raum_id, 'bad')
        weg, parameter = client.aufrufe[0]
        self.assertEqual(weg, 'beta')
        self.assertEqual(parameter['betas'], ['server-side-fallback-2026-07-01'])
        self.assertEqual(parameter['fallbacks'], 'default')
        self.assertEqual(parameter['output_config']['effort'], 'low')
        self.assertEqual(parameter['output_config']['format']['type'], 'json_schema')
        self.assertNotIn('thinking', parameter)
        self.assertNotIn('temperature', parameter)
        self.assertEqual(entscheidung.meta['input_tokens'], 900)
        self.assertEqual(entscheidung.meta['request_id'], 'req_test')

    def test_haiku_ohne_rueckfall(self):
        client = ClaudeAttrappe()
        modell = Claude('claude-haiku-5-5', client=client)
        modell.beantworte(anfrage_lesen(beispiel()), anweisung(anfrage_lesen(beispiel())))
        weg, parameter = client.aufrufe[0]
        self.assertEqual(weg, 'messages')
        self.assertNotIn('fallbacks', parameter)
        self.assertNotIn('betas', parameter)

    def test_ablehnung_und_abgeschnitten_sind_fehler(self):
        anfrage = anfrage_lesen(beispiel())
        frage = anweisung(anfrage)
        abgelehnt = Claude(client=ClaudeAttrappe(text=None, stop_reason='refusal'))
        self.assertEqual(abgelehnt.beantworte(anfrage, frage).fehler, 'abgelehnt')
        abgeschnitten = Claude(client=ClaudeAttrappe(stop_reason='max_tokens'))
        self.assertEqual(abgeschnitten.beantworte(anfrage, frage).fehler,
                         'antwort_abgeschnitten')
        ohne_text = Claude(client=ClaudeAttrappe(text=None))
        self.assertEqual(ohne_text.beantworte(anfrage, frage).fehler, 'antwort_unlesbar')
        entscheidung = entscheide(anfrage, Claude(client=ClaudeAttrappe(text=None,
                                                                         stop_reason='refusal')))
        self.assertEqual((entscheidung.art, entscheidung.text),
                         ('geht_nicht', 'Die KI hat den Auftrag abgelehnt.'))

    @unittest.skipIf(anthropic is None, 'SDK anthropic nicht installiert')
    def test_fehler_des_sdk(self):
        import httpx2 as httpx   # das SDK 1.x baut auf httpx2
        anfrage = anfrage_lesen(beispiel())
        frage = anweisung(anfrage)
        http_anfrage = httpx.Request('POST', 'https://api.anthropic.com/v1/messages')

        def status(klasse, code):
            return klasse('x', response=httpx.Response(code, request=http_anfrage), body=None)

        faelle = [
            (anthropic.APITimeoutError(request=http_anfrage), 'zeitgrenze'),
            (anthropic.APIConnectionError(request=http_anfrage), 'nicht_erreichbar'),
            (status(anthropic.AuthenticationError, 401), 'anmeldung'),
            (status(anthropic.RateLimitError, 429), 'zu_viele_anfragen'),
            (status(anthropic.InternalServerError, 500), 'http_500'),
        ]
        for fehler, wort in faelle:
            antwort = Claude(client=ClaudeAttrappe(fehler=fehler)).beantworte(anfrage, frage)
            self.assertEqual(antwort.fehler, wort, type(fehler).__name__)


    @unittest.skipIf(anthropic is None, 'SDK anthropic nicht installiert')
    def test_echtes_sdk_baut_die_anfrage(self):
        """Das installierte SDK nimmt die Parameter an; geschickt wird an eine Attrappe."""
        import httpx2 as httpx
        gesehen = []

        def antworte(anfrage):
            gesehen.append((dict(anfrage.headers), json.loads(anfrage.content)))
            return httpx.Response(200, headers={'request-id': 'req_1'}, json={
                'id': 'msg_1', 'type': 'message', 'role': 'assistant',
                'model': 'claude-opus-5-5', 'stop_reason': 'end_turn', 'stop_sequence': None,
                'content': [{'type': 'text',
                             'text': json.dumps(versteht('Bad', 'Küche'))}],
                'usage': {'input_tokens': 800, 'output_tokens': 30}})

        client = anthropic.Anthropic(
            api_key='nur-fuer-den-test',
            http_client=httpx.Client(transport=httpx.MockTransport(antworte)))
        entscheidung = entscheide(anfrage_lesen(beispiel()), Claude('claude-opus-5-5',
                                                                    client=client))
        self.assertEqual((entscheidung.art, entscheidung.raum_id), ('fahre', 'bad'))
        kopf, inhalt = gesehen[0]
        self.assertEqual(kopf.get('anthropic-beta'), 'server-side-fallback-2026-07-01')
        self.assertEqual(inhalt['fallbacks'], 'default')
        self.assertEqual(inhalt['output_config']['format']['schema']['properties']['raum']['enum'],
                         ['R1', 'R2', 'R3', ''])


class EinfachTest(unittest.TestCase):
    def frage(self, **aenderungen):
        anfrage = anfrage_lesen(beispiel(**aenderungen))
        return entscheide(anfrage, Einfach())

    def test_reihenfolge_und_fertig(self):
        self.assertEqual(self.frage().raum_id, 'bad')
        nach_bad = self.frage(schritt=2, standort={'raum_id': 'bad', 'bestaetigt': True},
                              verlauf=[{'schritt': 1, 'art': 'fahre', 'raum_id': 'bad',
                                        'ergebnis': 'angekommen'}])
        self.assertEqual(nach_bad.raum_id, 'kueche')

    def test_kann_nicht_und_unbekannt(self):
        self.assertEqual(self.frage(auftrag='Hol mir ein Glas aus der Küche').art, 'geht_nicht')
        self.assertEqual(self.frage(auftrag='Fahr in die Garage').art, 'frage')

    def test_antwort_im_selben_schema(self):
        anfrage = anfrage_lesen(beispiel())
        roh = Einfach().beantworte(anfrage, anweisung(anfrage))
        self.assertEqual(json.loads(roh.text), versteht('Bad', 'Küche'))


if __name__ == '__main__':
    unittest.main()

"""Gemeinsame Hilfen der Tests: Pfad, Beispielanfrage, Attrappen.

Alles läuft ohne Netz nach außen: Attrappen lauschen nur auf 127.0.0.1 und
nur während eines Tests.
"""
import copy
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

ORDNER = Path(__file__).resolve().parents[1]
for _pfad in (ORDNER, ORDNER / 'werkzeuge'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

from auftrag.modelle import Modell, Rohantwort  # noqa: E402

BEISPIEL = {
    'schema_version': 1,
    'auftrag_id': 'a-1',
    'schritt': 1,
    'auftrag': 'Fahr erst ins Bad, dann in die Küche',
    'raeume': [{'id': 'bad', 'name': 'Bad'}, {'id': 'kueche', 'name': 'Küche'},
               {'id': 'flur', 'name': 'Flur'}],
    'standort': {'raum_id': 'flur', 'bestaetigt': True},
    'verlauf': [],
}


def versteht(*ziele, verlangt='fahren', nebenbei=(), raum='', text='') -> dict:
    """Antwort des Modells: was verlangt ist und wohin es der Reihe nach geht."""
    return {'verlangt': verlangt, 'nebenbei': list(nebenbei), 'ziele': list(ziele),
            'raum': raum, 'text': text}


NICHTS = versteht(verlangt='nichts')


def beispiel(**aenderungen) -> dict:
    daten = copy.deepcopy(BEISPIEL)
    daten.update(aenderungen)
    return daten


class Skript(Modell):
    """Modell mit vorgegebenen Antworten: Text, ``Rohantwort`` oder Funktion."""

    art = 'skript'
    name = 'skript'

    def __init__(self, *antworten):
        self.antworten = list(antworten)
        self.anweisungen = []

    def beantworte(self, anfrage, anweisung):
        self.anweisungen.append(anweisung)
        antwort = self.antworten.pop(0) if self.antworten else '{}'
        if callable(antwort):
            antwort = antwort(anfrage, anweisung)
        if isinstance(antwort, Rohantwort):
            return antwort
        if isinstance(antwort, dict):
            antwort = json.dumps(antwort, ensure_ascii=False)
        return Rohantwort(antwort, 0.01)


class OllamaAttrappe:
    """Kleiner Ollama-ähnlicher Dienst auf 127.0.0.1.

    ``/api/chat`` antwortet aus ``antworten`` oder, wenn gesetzt, mit
    ``antworte(anfrage)``; dazu die Auskünfte ``/api/tags``, ``/api/version``,
    ``/api/show``, ``/api/ps`` und das Entladen über ``/api/generate``.
    """

    def __init__(self, modelle=('pruefmodell',)):
        self.modelle = list(modelle)
        self.antworten = []    # je Anfrage: Text, (status, Fehlertext) oder 'kaputt'
        self.antworte = None   # stattdessen: Funktion von der Anfrage auf eine Antwort
        self.anfragen = []
        self.groesse = {}      # Name -> Bytes (Vorgabe 5 GB)
        self.kann = {}         # Name -> Fähigkeiten (Vorgabe: nur completion)
        self.geladen = []
        self.entfernt = set()  # Namen, die Ollama in der Cloud rechnen ließe
        self.auf_karte = 1.0   # Anteil auf der Grafikkarte
        attrappe = self

        class Bearbeiter(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _sende(self, status, inhalt: bytes):
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(inhalt)))
                self.end_headers()
                self.wfile.write(inhalt)

            def do_GET(self):   # noqa: N802
                def groesse(name):
                    return attrappe.groesse.get(name, 5_000_000_000)

                if self.path == '/api/tags':
                    self._sende(200, json.dumps({'models': [
                        {'name': m, 'size': groesse(m), 'digest': f'{hash(m) & 0xffffffffffff:012x}',
                         **({'remote_host': 'https://ollama.com:443'}
                            if m in attrappe.entfernt else {})}
                        for m in attrappe.modelle]}).encode())
                elif self.path == '/api/version':
                    self._sende(200, b'{"version": "0.0.1"}')
                elif self.path == '/api/ps':
                    self._sende(200, json.dumps({'models': [
                        {'name': m, 'size': groesse(m),
                         'size_vram': int(groesse(m) * attrappe.auf_karte)}
                        for m in attrappe.geladen]}).encode())
                else:
                    self._sende(404, b'{}')

            def do_POST(self):   # noqa: N802
                laenge = int(self.headers.get('Content-Length', 0))
                anfrage = json.loads(self.rfile.read(laenge))
                if self.path == '/api/show':
                    self._sende(200, json.dumps({'capabilities': attrappe.kann.get(
                        anfrage['model'], ['completion'])}).encode())
                    return
                if self.path == '/api/generate':   # hier nur: Modell entladen
                    if anfrage.get('keep_alive') == 0 and anfrage['model'] in attrappe.geladen:
                        attrappe.geladen.remove(anfrage['model'])
                    self._sende(200, b'{"done": true}')
                    return
                attrappe.anfragen.append(anfrage)
                if anfrage['model'] not in attrappe.geladen:
                    attrappe.geladen.append(anfrage['model'])
                if attrappe.antworte is not None:
                    antwort = attrappe.antworte(anfrage)
                else:
                    antwort = attrappe.antworten.pop(0) if attrappe.antworten else '{}'
                if antwort == 'kaputt':
                    self._sende(200, b'kein json')
                elif isinstance(antwort, tuple):
                    self._sende(antwort[0], json.dumps({'error': antwort[1]}).encode())
                else:
                    self._sende(200, json.dumps({
                        'message': {'role': 'assistant', 'content': antwort},
                        'total_duration': 1_500_000_000, 'load_duration': 2_500_000_000,
                        'eval_count': 12}).encode())

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Bearbeiter)
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}'
        self._faden = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self._faden.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()


class ClaudeAttrappe:
    """Steht für ``anthropic.Anthropic()``; merkt sich die Parameter."""

    def __init__(self, text=json.dumps(NICHTS), stop_reason='end_turn', fehler=None):
        self.aufrufe = []
        self.text, self.stop_reason, self.fehler = text, stop_reason, fehler
        self.messages = SimpleNamespace(create=self._create('messages'))
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create('beta')))

    def _create(self, weg):
        def create(**parameter):
            self.aufrufe.append((weg, parameter))
            if self.fehler is not None:
                raise self.fehler
            inhalt = [SimpleNamespace(type='thinking', thinking='')]
            if self.text is not None:
                inhalt.append(SimpleNamespace(type='text', text=self.text))
            return SimpleNamespace(
                stop_reason=self.stop_reason, content=inhalt, model=parameter['model'],
                usage=SimpleNamespace(input_tokens=900, output_tokens=40),
                _request_id='req_test')
        return create

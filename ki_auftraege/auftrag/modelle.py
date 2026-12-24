"""Woher eine Antwort kommt: lokal (Ollama), Claude (nur Text) oder einfach (Regel).

Jedes Modell bekommt dieselbe ``Anweisung`` und liefert eine ``Rohantwort``.
Fehler (nicht erreichbar, Zeitgrenze, Ablehnung) kommen als Wert zurück,
nicht als Ausnahme: Für die App ist „keine Antwort“ ein normaler Fall.

- ``Lokal``: Ollama auf dem KI-Rechner. Nur Standardbibliothek, ohne Proxy,
  das Antwortschema als ``format``, Temperatur 0 (Muster des Lotsen der
  KI-Erkundung, ``ki_erkundung/lotse/ki_rechner.py``).
- ``Claude``: Claude-API über das offizielle Python-SDK ``anthropic``. Wird
  nur geladen, wenn dieses Modell gewählt ist. Es geht nur Text hinaus
  (Auftrag, Raumnamen, Meldungen), nie Karte, Koordinaten oder Bilder.
  Zugang wie beim SDK üblich (``ant auth login`` oder ``ANTHROPIC_API_KEY``
  in der Umgebung des Dienstes), nie im Repository und nie in der App.
- ``Einfach``: keine KI, eine feste Regel nach Raumnamen im Text. Vergleich
  im Fallsatz („was schafft if/else?“) und Gegenstelle für App-Tests ohne
  KI-Rechner.
"""
from __future__ import annotations

import json
import re
import socket
import time
import unicodedata
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import List, Optional

from .anweisung import Anweisung
from .vertrag import Anfrage

OLLAMA_URL = 'http://localhost:11434'


@dataclass
class Rohantwort:
    text: Optional[str]
    dauer_s: float
    fehler: Optional[str] = None       # None = Antwort erhalten
    meta: dict = field(default_factory=dict)


class Modell:
    """Schnittstelle: ``name`` und ``beantworte``; ``bereit`` für den Zustand."""

    art = ''
    name = ''

    def beantworte(self, anfrage: Anfrage, anweisung: Anweisung) -> Rohantwort:
        raise NotImplementedError

    def bereit(self) -> bool:
        return True

    def beschreibung(self) -> dict:
        return {'art': self.art, 'name': self.name}


# ------------------------------------------------------------------- lokal

# Bewusst ohne Proxy: Die Frage geht nur an die angegebene Adresse im Haus.
_DIREKT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _meldung(fehler: urllib.error.HTTPError) -> Optional[str]:
    try:
        roh = fehler.read().decode('utf-8', errors='replace')
    except (OSError, ValueError):
        return None
    try:
        daten = json.loads(roh)
        if isinstance(daten, dict) and isinstance(daten.get('error'), str):
            roh = daten['error']
    except ValueError:
        pass
    return roh.strip()[:300] or None


class Lokal(Modell):
    """Ein Modell in Ollama auf dem KI-Rechner."""

    art = 'lokal'

    def __init__(self, name: str, url: str = OLLAMA_URL, zeitgrenze_s: float = 30.0,
                 denken: Optional[bool] = None, kontext: int = 4096,
                 vorhalten: str = '30m'):
        self.name, self.url, self.zeitgrenze_s = name, url.rstrip('/'), zeitgrenze_s
        self.denken, self.kontext, self.vorhalten = denken, kontext, vorhalten
        self._bereit_zeit = 0.0
        self._bereit_wert = False

    def nutzlast(self, anweisung: Anweisung) -> dict:
        nutzlast = {
            'model': self.name,
            'stream': False,
            'format': anweisung.schema,
            'keep_alive': self.vorhalten,   # Modell geladen halten: kurze Antwortzeit
            'options': {'temperature': 0.0, 'seed': 1, 'num_ctx': self.kontext},
            'messages': [
                {'role': 'system', 'content': anweisung.system},
                {'role': 'user', 'content': anweisung.text},
            ],
        }
        if self.denken is not None:
            nutzlast['think'] = bool(self.denken)
        return nutzlast

    def beantworte(self, anfrage: Anfrage, anweisung: Anweisung) -> Rohantwort:
        beginn = time.monotonic()

        def ohne(fehler: str, meldung: Optional[str] = None) -> Rohantwort:
            return Rohantwort(None, time.monotonic() - beginn, fehler,
                              {'meldung': meldung} if meldung else {})

        daten = json.dumps(self.nutzlast(anweisung)).encode('utf-8')
        anfrage_http = urllib.request.Request(
            self.url + '/api/chat', data=daten,
            headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with _DIREKT.open(anfrage_http, timeout=max(0.1, self.zeitgrenze_s)) as antwort:
                roh = json.loads(antwort.read().decode('utf-8'))
        except urllib.error.HTTPError as fehler:
            return ohne(f'http_{fehler.code}', _meldung(fehler))
        except (socket.timeout, TimeoutError):
            return ohne('zeitgrenze')
        except urllib.error.URLError as fehler:
            grund = getattr(fehler, 'reason', None)
            return ohne('zeitgrenze' if isinstance(grund, (socket.timeout, TimeoutError))
                        else 'nicht_erreichbar')
        except (ValueError, OSError):
            return ohne('antwort_unlesbar')
        text = (roh.get('message') or {}).get('content') if isinstance(roh, dict) else None
        if not isinstance(text, str):
            return ohne('antwort_unlesbar')
        meta = {}
        for schluessel in ('total_duration', 'load_duration', 'eval_duration'):
            if isinstance(roh.get(schluessel), (int, float)):
                meta[schluessel.replace('duration', 's')] = round(roh[schluessel] / 1e9, 3)
        for schluessel in ('prompt_eval_count', 'eval_count'):
            if isinstance(roh.get(schluessel), int):
                meta[schluessel] = roh[schluessel]
        return Rohantwort(text, time.monotonic() - beginn, None, meta)

    def modelle(self, zeitgrenze_s: float = 3.0) -> Optional[List[str]]:
        """Namen der Modelle in Ollama; None = nicht erreichbar."""
        try:
            with _DIREKT.open(self.url + '/api/tags', timeout=zeitgrenze_s) as antwort:
                daten = json.loads(antwort.read().decode('utf-8'))
        except (urllib.error.URLError, socket.timeout, TimeoutError, ValueError, OSError):
            return None
        if not isinstance(daten, dict):
            return None
        return sorted(str(m.get('name')) for m in daten.get('models', [])
                      if isinstance(m, dict) and m.get('name'))

    def bereit(self) -> bool:
        """Ollama erreichbar und das Modell vorhanden (höchstens alle 30 s gefragt)."""
        jetzt = time.monotonic()
        if jetzt - self._bereit_zeit > 30.0:
            namen = self.modelle() or []
            self._bereit_wert = self.name in namen or f'{self.name}:latest' in namen
            self._bereit_zeit = jetzt
        return self._bereit_wert

    def beschreibung(self) -> dict:
        return {'art': self.art, 'name': self.name, 'denken': self.denken}


# ------------------------------------------------------------------ Claude

# Modelle, für die die API einen Rückfall bei Ablehnung anbietet
# (server-side fallback, Beta „server-side-fallback-2026-07-01“).
# Claude Haiku 5.5 hat keinen; dort endet eine Ablehnung als Fehler.
CLAUDE_MIT_RUECKFALL = ('claude-opus-5-5', 'claude-sonnet-5-5', 'claude-opus-5',
                        'claude-fable-5-2', 'claude-fable-5-1')
CLAUDE_STANDARD = 'claude-opus-5-5'


class Claude(Modell):
    """Ein Claude-Modell über die Claude-API (nur Text)."""

    art = 'claude'

    def __init__(self, name: str = CLAUDE_STANDARD, aufwand: str = 'low',
                 zeitgrenze_s: float = 30.0, rueckfall: bool = True, client=None):
        self.name, self.aufwand, self.zeitgrenze_s = name, aufwand, zeitgrenze_s
        self.rueckfall = rueckfall and name in CLAUDE_MIT_RUECKFALL
        self._client = client

    def _sdk(self):
        if self._client is None:
            import anthropic   # nur geladen, wenn Claude gewählt ist
            self._client = anthropic.Anthropic(timeout=self.zeitgrenze_s, max_retries=1)
        return self._client

    def parameter(self, anweisung: Anweisung) -> dict:
        parameter = {
            'model': self.name,
            'max_tokens': 4096,
            'system': anweisung.system,
            'messages': [{'role': 'user', 'content': anweisung.text}],
            'output_config': {
                'effort': self.aufwand,
                'format': {'type': 'json_schema', 'schema': anweisung.schema},
            },
        }
        if self.rueckfall:
            parameter['betas'] = ['server-side-fallback-2026-07-01']
            parameter['fallbacks'] = 'default'
        return parameter

    def beantworte(self, anfrage: Anfrage, anweisung: Anweisung) -> Rohantwort:
        beginn = time.monotonic()

        def ohne(fehler: str, meta: Optional[dict] = None) -> Rohantwort:
            return Rohantwort(None, time.monotonic() - beginn, fehler, meta or {})

        try:
            client = self._sdk()
        except ImportError:
            return ohne('sdk_fehlt')
        parameter = self.parameter(anweisung)
        try:
            if self.rueckfall:
                antwort = client.beta.messages.create(**parameter)
            else:
                antwort = client.messages.create(**parameter)
        except Exception as fehler:   # Typen des SDK, siehe _fehlerart
            return ohne(_fehlerart(fehler))
        meta = _claude_meta(antwort)
        if getattr(antwort, 'stop_reason', None) == 'refusal':
            return ohne('abgelehnt', meta)
        if getattr(antwort, 'stop_reason', None) == 'max_tokens':
            return ohne('antwort_abgeschnitten', meta)
        text = next((block.text for block in getattr(antwort, 'content', None) or []
                     if getattr(block, 'type', None) == 'text'), None)
        if not isinstance(text, str):
            return ohne('antwort_unlesbar', meta)
        return Rohantwort(text, time.monotonic() - beginn, None, meta)

    def bereit(self) -> bool:
        if self._client is not None:
            return True
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False
        return True

    def beschreibung(self) -> dict:
        return {'art': self.art, 'name': self.name, 'aufwand': self.aufwand,
                'rueckfall': self.rueckfall}


def _fehlerart(fehler: Exception) -> str:
    """Fehler des SDK in ein kurzes Wort übersetzen, ohne Inhalte zu übernehmen."""
    try:
        import anthropic
    except ImportError:
        return 'unbekannt'
    if isinstance(fehler, anthropic.APITimeoutError):
        return 'zeitgrenze'
    if isinstance(fehler, anthropic.APIConnectionError):
        return 'nicht_erreichbar'
    if isinstance(fehler, anthropic.AuthenticationError):
        return 'anmeldung'
    if isinstance(fehler, anthropic.PermissionDeniedError):
        return 'keine_berechtigung'
    if isinstance(fehler, anthropic.RateLimitError):
        return 'zu_viele_anfragen'
    if isinstance(fehler, anthropic.BadRequestError):
        return 'http_400'
    if isinstance(fehler, anthropic.APIStatusError):
        return f'http_{fehler.status_code}'
    return 'unbekannt'


def _claude_meta(antwort) -> dict:
    meta = {}
    nutzung = getattr(antwort, 'usage', None)
    for schluessel in ('input_tokens', 'output_tokens'):
        wert = getattr(nutzung, schluessel, None)
        if isinstance(wert, int):
            meta[schluessel] = wert
    modell = getattr(antwort, 'model', None)
    if isinstance(modell, str):
        meta['geantwortet_von'] = modell
    kennung = getattr(antwort, '_request_id', None)
    if isinstance(kennung, str):
        meta['request_id'] = kennung
    return meta


# ----------------------------------------------------------------- einfach

# Wortanfänge, die auf etwas zeigen, das Amadeus nicht kann (nach _normal).
_KANN_NICHT = ('hol', 'bring', 'greif', 'such', 'find', 'aufraum', 'putz',
               'schalt', 'offne', 'schliess', 'nimm')


def _normal(text: str) -> str:
    text = unicodedata.normalize('NFKD', text.casefold())
    text = ''.join(z for z in text if not unicodedata.combining(z))
    return ' '.join(re.sub(r'[^0-9a-z]+', ' ', text).split())


class Einfach(Modell):
    """Feste Regel ohne KI: Raumnamen im Auftrag in der genannten Reihenfolge.

    Bewusst schlicht. Sie zeigt im Fallsatz, was if/else leistet, und dient
    als Gegenstelle, wenn kein KI-Rechner da ist.
    """

    art = 'einfach'
    name = 'regel'

    def beantworte(self, anfrage: Anfrage, anweisung: Anweisung) -> Rohantwort:
        beginn = time.monotonic()
        raum_zu_kurz = {raum_id: kurz for kurz, raum_id in anweisung.kurz_zu_raum.items()}

        def antwort(art: str, text: str, raum_id: str = '') -> Rohantwort:
            daten = {'art': art, 'raum': raum_zu_kurz.get(raum_id, ''), 'text': text}
            return Rohantwort(json.dumps(daten, ensure_ascii=False),
                              time.monotonic() - beginn)

        auftrag = ' ' + _normal(anfrage.auftrag) + ' '
        for eintrag in anfrage.verlauf:
            if eintrag.art == 'frage' and eintrag.antwort:
                auftrag += _normal(eintrag.antwort) + ' '
        if any(f' {wort}' in auftrag for wort in _KANN_NICHT):
            return antwort('geht_nicht', 'Das kann Amadeus noch nicht.')

        treffer = []
        for raum in anfrage.raeume:
            stelle = auftrag.find(' ' + _normal(raum.name) + ' ')
            if stelle >= 0:
                treffer.append((stelle, raum.id))
        treffer.sort()
        if not treffer:
            if anfrage.fragen() == 0:
                return antwort('frage', 'In welchen Raum soll Amadeus fahren?')
            return antwort('geht_nicht', 'Kein passender Raum gefunden.')

        erreicht = {e.raum_id for e in anfrage.verlauf
                    if e.art == 'fahre' and e.ergebnis == 'angekommen'}
        for _, raum_id in treffer:
            if raum_id in erreicht:
                continue
            if anfrage.standort.bestaetigt and anfrage.standort.raum_id == raum_id:
                continue
            return antwort('fahre', 'im Auftrag genannt', raum_id)
        return antwort('fertig', 'Alle genannten Räume sind erreicht.')

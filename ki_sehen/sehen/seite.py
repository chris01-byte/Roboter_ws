"""Gemeinsames der kleinen Browser-Seiten (Beschriften, Aufnehmen).

Jede Seite läuft nur auf dem KI-Rechner, verlangt einen zufälligen
Schlüssel (in der Adresse oder im Kopf ``X-Schluessel``) und lädt nichts
von außen.
"""
from __future__ import annotations

import hmac
import json
import secrets
from http.server import BaseHTTPRequestHandler
from typing import Dict, Optional
from urllib.parse import parse_qs

MAX_ANFRAGE_BYTES = 64 * 1024


class Abgelehnt(Exception):
    """Die Anfrage wird mit diesem Status und dieser Meldung abgelehnt."""

    def __init__(self, status: int, meldung: str):
        super().__init__(meldung)
        self.status = status
        self.meldung = meldung


def neuer_schluessel() -> str:
    return secrets.token_urlsafe(16)


def schluessel_passt(erwartet: str, gegeben: Optional[str]) -> bool:
    return isinstance(gegeben, str) and hmac.compare_digest(
        gegeben.encode('utf-8'), erwartet.encode('utf-8'))


class Grundbearbeiter(BaseHTTPRequestHandler):
    """Antworten, Schlüssel und JSON-Eingabe für die Seiten."""

    server_version = 'AmadeusKiSehen/1'
    protocol_version = 'HTTP/1.1'
    gespraechig = False

    def log_message(self, format, *args):            # noqa: A002 (Name aus der Basisklasse)
        if self.gespraechig:
            super().log_message(format, *args)

    def antwort(self, status: int, inhalt: bytes, art: str,
                koepfe: Optional[Dict[str, str]] = None) -> None:
        self.send_response(status)
        self.send_header('Content-Type', art)
        self.send_header('Content-Length', str(len(inhalt)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        for name, wert in (koepfe or {}).items():
            self.send_header(name, wert)
        self.end_headers()
        self.wfile.write(inhalt)

    def json_antwort(self, status: int, daten: dict) -> None:
        self.antwort(status, json.dumps(daten, ensure_ascii=False).encode('utf-8'),
                     'application/json; charset=utf-8')

    def text_antwort(self, status: int, text: str) -> None:
        self.antwort(status, text.encode('utf-8'), 'text/plain; charset=utf-8')

    def schluessel(self, anfrage) -> Optional[str]:
        kopf = self.headers.get('X-Schluessel')
        if kopf:
            return kopf
        werte = parse_qs(anfrage.query).get('s')
        return werte[0] if werte else None

    def ablehnen_ohne_inhalt(self, status: int, meldung: str) -> None:
        """Vor dem Lesen des Inhalts ablehnen: Die Verbindung endet, sonst
        läse der Server den Rest als nächste Anfrage."""
        self.close_connection = True
        self.json_antwort(status, {'fehler': meldung})

    def json_lesen(self) -> object:
        laenge_roh = self.headers.get('Content-Length')
        if laenge_roh is None or not laenge_roh.isdigit():
            self.close_connection = True
            raise Abgelehnt(411, 'Länge fehlt')
        if int(laenge_roh) > MAX_ANFRAGE_BYTES:
            self.close_connection = True
            raise Abgelehnt(413, 'Anfrage zu groß')
        roh = self.rfile.read(int(laenge_roh))
        if not roh:
            return {}
        try:
            return json.loads(roh.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise Abgelehnt(400, 'kein gültiges JSON') from None


def adresse_fuer_menschen(adresse: str, port: int, schluessel: str) -> str:
    gezeigt = '127.0.0.1' if adresse in ('127.0.0.1', 'localhost') else (
        '<Adresse dieses Rechners>' if adresse == '0.0.0.0' else adresse)
    return f'http://{gezeigt}:{port}/?s={schluessel}'

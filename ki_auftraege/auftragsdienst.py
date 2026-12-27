#!/usr/bin/env python3
"""KI-Auftragsdienst: Die App fragt, die KI schlägt genau einen Schritt vor.

Läuft auf dem KI-Rechner, ohne ROS. Der Dienst hat keine Verbindung zum
Roboter: Er antwortet nur der App. Ob Amadeus fährt, entscheidet Christopher
in der App; gesendet wird dann derselbe Raumauftrag wie bei „Hinfahren“.

Start (Beispiele, im Ordner des Repositorys)::

    # lokal, nur auf diesem Rechner erreichbar (zum Ausprobieren)
    python3 ki_auftraege/auftragsdienst.py --modell lokal:qwen3.5:9b

    # für das iPhone im WLAN erreichbar
    python3 ki_auftraege/auftragsdienst.py --modell lokal:qwen3.5:9b --adresse 0.0.0.0

    # ohne KI (feste Regel), zum Beispiel für App-Tests
    python3 ki_auftraege/auftragsdienst.py --modell einfach

    # Claude (nur Text; braucht ``pip install anthropic`` und ``ant auth login``
    # oder ANTHROPIC_API_KEY in der Umgebung)
    python3 ki_auftraege/auftragsdienst.py --modell claude:claude-sonnet-5-5

Schnittstelle (JSON, Kopf ``X-Kopplungscode`` bei jeder Anfrage):

    GET  /v1/zustand        bereit, Modell, beschäftigt, Grenzen
    POST /v1/entscheidung   Anfrage nach ``auftrag/vertrag.py`` → Entscheidung

Der Kopplungscode entsteht beim ersten Start, liegt in einer Datei nur für
diesen Nutzer (Vorgabe ``~/.config/amadeus_ki_auftraege/kopplungscode``) und
wird beim Start angezeigt. Das Protokoll der Entscheidungen (nur Text) liegt
auf dem KI-Rechner (Vorgabe ``~/.local/share/amadeus_ki_auftraege/``), nie im
Repository; Code-Datei und Protokoll im Repository werden abgelehnt.

Grenzen: eine Entscheidung zur Zeit; eine zweite Frage wartet bis zu 20 s
(danach 503). Hat die App ihre Frage inzwischen aufgegeben, fragt der Dienst
das Modell nicht mehr. Höchstens ``--anfragen-je-minute`` Anfragen (sonst
429), Anfrage höchstens 32 KiB (sonst 413). HTTP ohne Verschlüsselung: Der Kopplungscode ist im WLAN
mitlesbar. Er schützt vor versehentlichen und fremden Anfragen, nicht vor
jemandem, der das WLAN abhört (ki_auftraege/README.md).
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hmac
import json
import os
import secrets
import select
import signal
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from auftrag import SCHEMA_VERSION  # noqa: E402
from auftrag.entscheider import entscheide  # noqa: E402
from auftrag.modelle import (CLAUDE_STANDARD, OLLAMA_URL, Claude, Einfach, Lokal,  # noqa: E402
                             Modell)
from auftrag.vertrag import (MAX_ANFRAGE_BYTES, STANDARD_MAX_FRAGEN,  # noqa: E402
                             STANDARD_MAX_SCHRITTE, VertragsFehler, anfrage_aus_bytes)

REPOSITORY = Path(__file__).resolve().parents[1]
STANDARD_PORT = 8765
STANDARD_CODE_DATEI = Path('~/.config/amadeus_ki_auftraege/kopplungscode')
STANDARD_PROTOKOLL = Path('~/.local/share/amadeus_ki_auftraege/protokoll.jsonl')
PROTOKOLL_MAX_BYTES = 5 * 1024 * 1024
# So lange wartet eine Frage, während das Modell noch an einer früheren
# arbeitet (typisch: in der App beendet und gleich neu gefragt).
WARTEN_S = 20.0
CODE_KOPF = 'X-Kopplungscode'
# Ohne leicht verwechselbare Zeichen (0/O, 1/I/L), gut am iPhone zu tippen.
CODE_ZEICHEN = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
CODE_LAENGE = 12


# ------------------------------------------------------------ Kopplungscode

def neuer_code() -> str:
    zeichen = ''.join(secrets.choice(CODE_ZEICHEN) for _ in range(CODE_LAENGE))
    return '-'.join(zeichen[i:i + 4] for i in range(0, CODE_LAENGE, 4))


def code_normal(text: str) -> str:
    return ''.join(z for z in text.upper() if z not in '- ')


def im_repository(pfad: Path) -> bool:
    try:
        pfad.expanduser().resolve().relative_to(REPOSITORY)
    except ValueError:
        return False
    return True


def code_laden(pfad: Path, neu: bool = False) -> str:
    """Kopplungscode aus der Datei lesen oder neu anlegen (nur für diesen Nutzer)."""
    pfad = pfad.expanduser()
    if im_repository(pfad):
        raise SystemExit(f'Die Code-Datei darf nicht im Repository liegen: {pfad}')
    if pfad.exists() and not neu:
        code = pfad.read_text(encoding='utf-8').strip()
        if len(code_normal(code)) == CODE_LAENGE and all(
                z in CODE_ZEICHEN for z in code_normal(code)):
            return code
    pfad.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    code = neuer_code()
    deskriptor = os.open(str(pfad), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(deskriptor, 'w', encoding='utf-8') as datei:
        datei.write(code + '\n')
    os.chmod(str(pfad), 0o600)
    return code


# ------------------------------------------------------------------ Modell

def modell_aus_angabe(angabe: str, ollama_url: str = OLLAMA_URL, zeitgrenze_s: float = 30.0,
                      denken: Optional[bool] = None, aufwand: str = 'low') -> Modell:
    """``einfach``, ``lokal:NAME`` oder ``claude[:NAME]``."""
    art, _, name = angabe.partition(':')
    if art == 'einfach' and not name:
        return Einfach()
    if art == 'lokal' and name:
        return Lokal(name, url=ollama_url, zeitgrenze_s=zeitgrenze_s, denken=denken)
    if art == 'claude':
        return Claude(name or CLAUDE_STANDARD, aufwand=aufwand, zeitgrenze_s=zeitgrenze_s)
    raise SystemExit(f'Unbekanntes Modell {angabe!r}: einfach, lokal:NAME oder claude[:NAME]')


# ------------------------------------------------------------------- Dienst

class Takt:
    """Höchstens ``anzahl`` Anfragen in 60 Sekunden, für alle zusammen."""

    def __init__(self, anzahl: int):
        self.anzahl = anzahl
        self._zeiten = collections.deque()
        self._sperre = threading.Lock()

    def erlaubt(self, jetzt: Optional[float] = None) -> bool:
        jetzt = time.monotonic() if jetzt is None else jetzt
        with self._sperre:
            while self._zeiten and jetzt - self._zeiten[0] >= 60.0:
                self._zeiten.popleft()
            if len(self._zeiten) >= self.anzahl:
                return False
            self._zeiten.append(jetzt)
            return True


class Dienst:
    def __init__(self, modell: Modell, code: str,
                 max_schritte: int = STANDARD_MAX_SCHRITTE,
                 max_fragen: int = STANDARD_MAX_FRAGEN,
                 protokoll: Optional[Path] = None, anfragen_je_minute: int = 30,
                 warten_s: float = WARTEN_S):
        self.modell = modell
        self.warten_s = warten_s
        self._code = code_normal(code).encode('ascii')
        self.max_schritte, self.max_fragen = max_schritte, max_fragen
        self.protokoll = None if protokoll is None else protokoll.expanduser()
        if self.protokoll is not None and im_repository(self.protokoll):
            raise SystemExit(f'Das Protokoll darf nicht im Repository liegen: {self.protokoll}')
        self.takt = Takt(anfragen_je_minute)
        self._arbeit = threading.Lock()
        self._protokoll_sperre = threading.Lock()
        self.entscheidungen = 0
        self.gestartet = time.monotonic()

    def code_passt(self, angabe: Optional[str]) -> bool:
        if not angabe:
            return False
        try:
            kandidat = code_normal(angabe).encode('ascii')
        except UnicodeEncodeError:
            return False
        return hmac.compare_digest(kandidat, self._code)

    def zustand(self) -> dict:
        return {
            'schema_version': SCHEMA_VERSION,
            'dienst': 'ki_auftraege',
            'bereit': bool(self.modell.bereit()),
            'modell': self.modell.beschreibung(),
            'beschaeftigt': self._arbeit.locked(),
            'entscheidungen': self.entscheidungen,
            'max_schritte': self.max_schritte,
            'max_fragen': self.max_fragen,
            'laeuft_seit_s': round(time.monotonic() - self.gestartet, 1),
        }

    def entscheiden(self, roh: bytes, noch_gefragt: Callable[[], bool] = lambda: True
                    ) -> Tuple[int, dict]:
        """Eine Frage beantworten: HTTP-Status und Inhalt.

        ``noch_gefragt`` sagt, ob die Gegenseite noch auf die Antwort wartet.
        Tut sie das nicht mehr, bleibt das Modell in Ruhe (Status 0, nichts zu
        senden).
        """
        try:
            anfrage = anfrage_aus_bytes(roh)
        except VertragsFehler as fehler:
            return 400, {'fehler': 'anfrage_ungueltig', 'feld': fehler.feld,
                         'grund': fehler.grund}
        ende = time.monotonic() + self.warten_s
        while not self._arbeit.acquire(timeout=min(0.2, max(0.0, self.warten_s))):
            if not noch_gefragt():
                return 0, {}
            if time.monotonic() >= ende:
                return 503, {'fehler': 'beschaeftigt'}
        try:
            if not noch_gefragt():
                return 0, {}
            entscheidung = entscheide(anfrage, self.modell, self.max_schritte,
                                      self.max_fragen)
            self.entscheidungen += 1
        finally:
            self._arbeit.release()
        antwort = entscheidung.als_antwort(anfrage)
        self._protokollieren(roh, antwort, entscheidung.meta)
        return 200, antwort

    def _protokollieren(self, roh: bytes, antwort: dict, meta: dict) -> None:
        if self.protokoll is None:
            return
        try:
            anfrage = json.loads(roh.decode('utf-8'))
        except ValueError:
            anfrage = None
        eintrag = {'zeit': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
                   'anfrage': anfrage, 'antwort': antwort, 'meta': meta}
        zeile = json.dumps(eintrag, ensure_ascii=False) + '\n'
        with self._protokoll_sperre:
            try:
                self.protokoll.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                if self.protokoll.exists() and \
                        self.protokoll.stat().st_size > PROTOKOLL_MAX_BYTES:
                    self.protokoll.replace(self.protokoll.with_suffix('.jsonl.1'))
                deskriptor = os.open(str(self.protokoll),
                                     os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                with os.fdopen(deskriptor, 'a', encoding='utf-8') as datei:
                    datei.write(zeile)
            except OSError as fehler:
                print(f'Protokoll nicht geschrieben: {fehler}', file=sys.stderr)


def baue_bearbeiter(dienst: Dienst, gespraechig: bool = False):
    class Bearbeiter(BaseHTTPRequestHandler):
        server_version = 'ki-auftragsdienst'
        sys_version = ''
        timeout = 10            # langsame Gegenstellen nicht ewig bedienen

        def log_message(self, format, *args):   # noqa: A002 (Name aus der Basisklasse)
            if gespraechig:
                sys.stderr.write('%s %s\n' % (self.address_string(), format % args))

        def _sende(self, status: int, inhalt: dict, kopf: Optional[dict] = None):
            daten = json.dumps(inhalt, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(daten)))
            self.send_header('Cache-Control', 'no-store')
            for name, wert in (kopf or {}).items():
                self.send_header(name, wert)
            self.end_headers()
            try:
                self.wfile.write(daten)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _vorpruefen(self) -> bool:
            if not dienst.takt.erlaubt():
                self._sende(429, {'fehler': 'zu_viele_anfragen'}, {'Retry-After': '10'})
                return False
            if not dienst.code_passt(self.headers.get(CODE_KOPF)):
                self._sende(401, {'fehler': 'kopplungscode'})
                return False
            return True

        def do_GET(self):   # noqa: N802
            if self.path != '/v1/zustand':
                self._sende(404, {'fehler': 'unbekannt'})
                return
            if self._vorpruefen():
                self._sende(200, dienst.zustand())

        def do_POST(self):   # noqa: N802
            if self.path != '/v1/entscheidung':
                self._sende(404, {'fehler': 'unbekannt'})
                return
            if not self._vorpruefen():
                return
            try:
                laenge = int(self.headers.get('Content-Length', ''))
            except ValueError:
                self._sende(411, {'fehler': 'laenge_fehlt'})
                return
            if laenge < 0 or laenge > MAX_ANFRAGE_BYTES:
                self._sende(413, {'fehler': 'zu_gross', 'max_bytes': MAX_ANFRAGE_BYTES})
                return
            try:
                roh = self.rfile.read(laenge)
            except OSError:
                return
            status, inhalt = dienst.entscheiden(roh, self._noch_gefragt)
            if status == 0:
                self.close_connection = True
                return
            kopf = {'Retry-After': '2'} if status == 503 else None
            self._sende(status, inhalt, kopf)

        def _noch_gefragt(self) -> bool:
            """Wartet die App noch? Hat sie die Verbindung beendet, ist die Frage erledigt."""
            try:
                lesbar, _, _ = select.select([self.connection], [], [], 0)
                return not lesbar or bool(self.connection.recv(1, socket.MSG_PEEK))
            except (OSError, ValueError):
                return False

    return Bearbeiter


# -------------------------------------------------------------------- Start

def adresse_im_haus() -> Optional[str]:
    """IPv4-Adresse dieses Rechners im WLAN oder LAN, für die Einstellung in der App.

    Der UDP-Anschluss wählt nur den Weg ins Netz; gesendet wird dabei nichts.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as anschluss:
        try:
            anschluss.connect(('10.255.255.255', 1))
            adresse = anschluss.getsockname()[0]
        except OSError:
            return None
    return None if adresse.startswith(('127.', '0.')) else adresse


def app_hinweis(horcht_auf: str, port: int, code: str, im_haus: Optional[str]) -> str:
    """Was in der App unter „Auftrag in Worten“ einzutragen ist."""
    if horcht_auf in ('127.0.0.1', 'localhost', '::1'):
        return (f'Kopplungscode: {code}\n'
                'Nur auf diesem Rechner erreichbar. Für das iPhone mit --adresse 0.0.0.0 starten.')
    adresse = im_haus if horcht_auf in ('0.0.0.0', '::') else horcht_auf
    if adresse is None:
        adresse = '(IP-Adresse dieses Rechners)'
    if port != STANDARD_PORT:
        adresse = f'{adresse}:{port}'
    return ('In der App eintragen (Reiter „Karte“, ganz unten „Auftrag in Worten“):\n'
            f'    Adresse:       {adresse}\n'
            f'    Kopplungscode: {code}')


def _denken(wert: str) -> Optional[bool]:
    return {'an': True, 'aus': False, 'vorgabe': None}[wert]


def main(argv=None) -> int:
    teil = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    teil.add_argument('--modell', required=True,
                      help='einfach | lokal:NAME (Ollama) | claude[:NAME] (nur Text)')
    teil.add_argument('--adresse', default='127.0.0.1',
                      help='127.0.0.1 = nur dieser Rechner; 0.0.0.0 = im WLAN erreichbar')
    teil.add_argument('--port', type=int, default=STANDARD_PORT)
    teil.add_argument('--ollama', default=OLLAMA_URL, help='Adresse von Ollama')
    teil.add_argument('--zeitgrenze', type=float, default=30.0,
                      help='Sekunden je Modellantwort')
    teil.add_argument('--denken', choices=('an', 'aus', 'vorgabe'), default='vorgabe',
                      help='Denkschalter für lokale Modelle, die ihn kennen (Qwen3.5: aus = schneller)')
    teil.add_argument('--aufwand', choices=('low', 'medium', 'high'), default='low',
                      help='Aufwand (effort) für Claude')
    teil.add_argument('--max-schritte', type=int, default=STANDARD_MAX_SCHRITTE)
    teil.add_argument('--max-fragen', type=int, default=STANDARD_MAX_FRAGEN)
    teil.add_argument('--anfragen-je-minute', type=int, default=30)
    teil.add_argument('--code-datei', type=Path, default=STANDARD_CODE_DATEI)
    teil.add_argument('--neuer-code', action='store_true',
                      help='neuen Kopplungscode erzeugen (der alte gilt nicht mehr)')
    teil.add_argument('--protokoll', type=Path, default=STANDARD_PROTOKOLL)
    teil.add_argument('--ohne-protokoll', action='store_true')
    teil.add_argument('--gespraechig', action='store_true',
                      help='jede Anfrage (Adresse, Pfad, Status) auf stderr zeigen')
    args = teil.parse_args(argv)

    modell = modell_aus_angabe(args.modell, args.ollama, args.zeitgrenze,
                               _denken(args.denken), args.aufwand)
    code = code_laden(args.code_datei, neu=args.neuer_code)
    dienst = Dienst(modell, code, args.max_schritte, args.max_fragen,
                    None if args.ohne_protokoll else args.protokoll,
                    args.anfragen_je_minute)
    server = ThreadingHTTPServer((args.adresse, args.port), baue_bearbeiter(dienst, args.gespraechig))
    server.daemon_threads = True

    def beenden(*_):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, beenden)
    signal.signal(signal.SIGINT, beenden)

    beschreibung = modell.beschreibung()
    print(f'KI-Auftragsdienst auf http://{args.adresse}:{server.server_address[1]}')
    print(f'Modell: {beschreibung["art"]} {beschreibung["name"]} '
          f'(bereit: {"ja" if modell.bereit() else "NEIN"})')
    if modell.art == 'claude':
        print('Achtung: Auftrag, Raumnamen und Rückfragen gehen als Text an die Claude-API.')
    print(app_hinweis(args.adresse, server.server_address[1], code, adresse_im_haus()))
    print('Protokoll: ' + ('aus' if args.ohne_protokoll else str(args.protokoll.expanduser())))
    print('Beenden mit Strg+C.', flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())

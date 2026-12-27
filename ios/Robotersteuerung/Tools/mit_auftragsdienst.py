#!/usr/bin/env python3
"""Einen Befehl ausführen, während die Gegenstellen der App auf diesem Rechner laufen.

Für „Auftrag in Worten“ ohne Roboter und ohne KI-Rechner:

- der echte Auftragsdienst aus ``ki_auftraege/`` mit der festen Regel statt
  einer KI (oder mit ``--modell``), mit frischem Kopplungscode;
- eine Gegenstelle, die jede Anfrage umleitet: Die App darf ihr nicht folgen;
- mit ``--raumfahrt`` der rosbridge-Simulator in Raumfahrt
  (``mock_raumfahrt.py``): eine erfundene Wohnung, Amadeus als Punkt.

Alles endet mit dem Befehl. Beispiele, im Ordner ``ios/Robotersteuerung``::

    python3 Tools/mit_auftragsdienst.py -- swift test
    python3 Tools/mit_auftragsdienst.py --raumfahrt --fahrten 3 -- xcodebuild test …

    # zum Ausprobieren im iPhone-Simulator: läuft, bis Strg+C
    python3 Tools/mit_auftragsdienst.py --raumfahrt

    # zum Ausprobieren mit dem echten iPhone im selben WLAN, ohne Roboter
    python3 Tools/mit_auftragsdienst.py --raumfahrt --im-wlan

    # dasselbe mit der echten KI, auf dem KI-Rechner
    python3 Tools/mit_auftragsdienst.py --raumfahrt --im-wlan --modell lokal:qwen3.5:9b

Ohne ``--im-wlan`` ist alles nur auf diesem Rechner erreichbar.
Die Adressen stehen für den Befehl in Umgebungsvariablen. ``xcodebuild`` reicht
nur Variablen mit dem Vorsatz ``TEST_RUNNER_`` an Tests im Simulator weiter,
deshalb stehen sie zweimal da.
"""
import argparse
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), str(HIER.parents[2] / 'ki_auftraege')]

import mock_rosbridge  # noqa: E402
from auftragsdienst import (STANDARD_PORT, Dienst, adresse_im_haus,  # noqa: E402
                            baue_bearbeiter, modell_aus_angabe, neuer_code)

ROSBRIDGE_PORT = 9090


class Umleitung(BaseHTTPRequestHandler):
    """Leitet jede Anfrage an ``ziel`` um."""

    ziel = ''

    def do_GET(self):   # noqa: N802
        self.send_response(302)
        self.send_header('Location', self.ziel + self.path)
        self.send_header('Content-Length', '0')
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *_):
        pass


def starte(server):
    """Server im Hintergrund starten; gibt seine Adresse zum Eintragen zurück."""
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    horcht_auf, port = server.server_address[:2]
    if horcht_auf == '0.0.0.0':
        horcht_auf = adresse_im_haus() or '(IP-Adresse dieses Rechners)'
    return f'{horcht_auf}:{port}'


def starte_raumfahrt(tempo, anschluss):
    """rosbridge-Simulator starten; gibt Adresse und die Liste der Raumaufträge zurück."""
    auftraege = []

    def merken(art, inhalt):
        if art == 'command' and inhalt.get('type') == 'go_to_room':
            auftraege.append(inhalt.get('room'))

    zustand = mock_rosbridge.STATE
    zustand.record = merken
    zustand.enable_room_drive(tempo=tempo)
    threading.Thread(target=mock_rosbridge.telemetry_loop, daemon=True).start()
    adresse = starte(mock_rosbridge.WebSocketServer(anschluss, mock_rosbridge.WebSocketHandler))
    return f'ws://{adresse}/', auftraege


def main(argv=None) -> int:
    teil = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    teil.add_argument('--raumfahrt', action='store_true',
                      help='auch den rosbridge-Simulator in Raumfahrt starten')
    teil.add_argument('--im-wlan', action='store_true',
                      help='für das iPhone im selben WLAN erreichbar, mit den üblichen Ports')
    teil.add_argument('--modell', default='einfach',
                      help='einfach (feste Regel, Vorgabe) oder lokal:NAME (Ollama hier)')
    teil.add_argument('--protokoll', type=Path,
                      help='Datei, in die der Dienst jede Entscheidung schreibt')
    teil.add_argument('--tempo', type=float, default=1.0, help='Fahrtempo der Raumfahrt')
    teil.add_argument('--fahrten', type=int,
                      help='so viele Raumaufträge müssen am Ende angekommen sein (sonst Ausgang 1)')
    teil.add_argument('befehl', nargs=argparse.REMAINDER, help='nach „--“; ohne: bis Strg+C laufen')
    args = teil.parse_args(argv)
    befehl = args.befehl[1:] if args.befehl[:1] == ['--'] else args.befehl

    # Freie Ports, damit mehrere Läufe nebeneinander gehen; im WLAN die üblichen.
    def anschluss(port):
        return ('0.0.0.0', port) if args.im_wlan else ('127.0.0.1', 0)

    modell = modell_aus_angabe(args.modell, denken=False)
    if not modell.bereit():
        print(f'{args.modell} ist nicht bereit. Läuft Ollama, und liegt das Modell dort (ollama list)?')
        return 1
    code = neuer_code()
    dienst = 'http://' + starte(ThreadingHTTPServer(anschluss(STANDARD_PORT), baue_bearbeiter(
        Dienst(modell, code, protokoll=args.protokoll, anfragen_je_minute=600))))
    umleitung = 'http://' + starte(ThreadingHTTPServer(
        ('127.0.0.1', 0), type('NachDienst', (Umleitung,), {'ziel': dienst})))
    werte = {'KI_AUFTRAGSDIENST_ADRESSE': dienst, 'KI_AUFTRAGSDIENST_CODE': code,
             'KI_UMLEITUNG_ADRESSE': umleitung}
    auftraege = []
    if args.raumfahrt:
        werte['KI_ROSBRIDGE_ADRESSE'], auftraege = starte_raumfahrt(
            args.tempo, anschluss(ROSBRIDGE_PORT))

    if not befehl:
        print('In der App eintragen:')
        if args.raumfahrt:
            print('  Reiter „Steuerung“, rosbridge:            ', werte['KI_ROSBRIDGE_ADRESSE'])
        print('  Reiter „Karte“, ganz unten, Adresse:      ', dienst)
        print('  Reiter „Karte“, ganz unten, Kopplungscode:', code)
        print('Es fährt nur ein Punkt auf der Karte, kein Roboter. Beenden mit Strg+C.', flush=True)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            return 0

    umgebung = dict(os.environ)
    for name, wert in werte.items():
        umgebung[name] = umgebung['TEST_RUNNER_' + name] = wert
    ausgang = subprocess.run(befehl, env=umgebung).returncode
    if args.raumfahrt:
        print(f'Raumaufträge bei Amadeus: {len(auftraege)} ({", ".join(auftraege)})')
    if args.fahrten is not None and len(auftraege) != args.fahrten:
        print(f'Erwartet waren {args.fahrten}.')
        return ausgang or 1
    return ausgang


if __name__ == '__main__':
    sys.exit(main())

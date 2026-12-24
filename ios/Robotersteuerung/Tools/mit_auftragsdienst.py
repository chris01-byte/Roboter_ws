#!/usr/bin/env python3
"""Einen Befehl ausführen, während die Gegenstellen der App auf diesem Rechner laufen.

Für „Auftrag in Worten“ ohne Roboter und ohne KI-Rechner:

- der echte Auftragsdienst aus ``ki_auftraege/`` mit der festen Regel statt
  einer KI, nur auf 127.0.0.1, mit frischem Kopplungscode, ohne Protokoll;
- eine Gegenstelle, die jede Anfrage umleitet: Die App darf ihr nicht folgen;
- mit ``--raumfahrt`` der rosbridge-Simulator in Raumfahrt
  (``mock_raumfahrt.py``): eine erfundene Wohnung, Amadeus als Punkt.

Alles endet mit dem Befehl. Beispiele, im Ordner ``ios/Robotersteuerung``::

    python3 Tools/mit_auftragsdienst.py -- swift test
    python3 Tools/mit_auftragsdienst.py --raumfahrt --fahrten 3 -- xcodebuild test …

    # zum Ausprobieren im Simulator: läuft, bis Strg+C
    python3 Tools/mit_auftragsdienst.py --raumfahrt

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
from auftrag.modelle import Einfach  # noqa: E402
from auftragsdienst import Dienst, baue_bearbeiter, neuer_code  # noqa: E402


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
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f'127.0.0.1:{server.server_address[1]}'


def starte_raumfahrt(tempo):
    """rosbridge-Simulator starten; gibt Adresse und die Liste der Raumaufträge zurück."""
    auftraege = []

    def merken(art, inhalt):
        if art == 'command' and inhalt.get('type') == 'go_to_room':
            auftraege.append(inhalt.get('room'))

    zustand = mock_rosbridge.STATE
    zustand.record = merken
    zustand.enable_room_drive(tempo=tempo)
    threading.Thread(target=mock_rosbridge.telemetry_loop, daemon=True).start()
    adresse = starte(mock_rosbridge.WebSocketServer(
        ('127.0.0.1', 0), mock_rosbridge.WebSocketHandler))
    return f'ws://{adresse}/', auftraege


def main(argv=None) -> int:
    teil = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    teil.add_argument('--raumfahrt', action='store_true',
                      help='auch den rosbridge-Simulator in Raumfahrt starten')
    teil.add_argument('--tempo', type=float, default=1.0, help='Fahrtempo der Raumfahrt')
    teil.add_argument('--fahrten', type=int,
                      help='so viele Raumaufträge müssen am Ende angekommen sein (sonst Ausgang 1)')
    teil.add_argument('befehl', nargs=argparse.REMAINDER, help='nach „--“; ohne: bis Strg+C laufen')
    args = teil.parse_args(argv)
    befehl = args.befehl[1:] if args.befehl[:1] == ['--'] else args.befehl

    code = neuer_code()
    dienst = 'http://' + starte(ThreadingHTTPServer(
        ('127.0.0.1', 0), baue_bearbeiter(Dienst(Einfach(), code, anfragen_je_minute=600))))
    umleitung = 'http://' + starte(ThreadingHTTPServer(
        ('127.0.0.1', 0), type('NachDienst', (Umleitung,), {'ziel': dienst})))
    werte = {'KI_AUFTRAGSDIENST_ADRESSE': dienst, 'KI_AUFTRAGSDIENST_CODE': code,
             'KI_UMLEITUNG_ADRESSE': umleitung}
    auftraege = []
    if args.raumfahrt:
        werte['KI_ROSBRIDGE_ADRESSE'], auftraege = starte_raumfahrt(args.tempo)

    if not befehl:
        print('rosbridge (Reiter „Steuerung“):', werte.get('KI_ROSBRIDGE_ADRESSE', 'läuft nicht'))
        print('KI-Rechner, Adresse:           ', dienst)
        print('KI-Rechner, Kopplungscode:     ', code)
        print('Beenden mit Strg+C.', flush=True)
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

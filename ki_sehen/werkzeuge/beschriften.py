#!/usr/bin/env python3
"""Fotos beschriften: Rahmen um die Gegenstände ziehen (Stufe S-1).

Startet eine kleine Seite im Browser dieses Rechners. Je Foto ziehst du mit
der Maus einen Rahmen um jede Tasse, wählst die Entfernung und speicherst.
Fotos ohne Gegenstand bestätigst du mit einem Knopf. Das Ergebnis steht in
``bildsatz.json`` im Bilderordner.

    python3 ki_sehen/werkzeuge/beschriften.py ~/amadeus_bilder/s1

Die Seite ist ohne weitere Angabe nur auf diesem Rechner erreichbar
(127.0.0.1) und nur mit dem Schlüssel in der Adresse. Mit
``--adresse 0.0.0.0`` ist sie im WLAN zu Hause erreichbar, zum Beispiel vom
Laptop aus; die Fotos gehen dann unverschlüsselt durch das eigene WLAN.

Neue Bilddateien im Ordner werden beim Start von selbst eingetragen.
"""
from __future__ import annotations

import argparse
import signal
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import unquote, urlsplit

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.bildsatz import (BildsatzFehler, Bildsatz, bild_lesen, dateien_aufnehmen,  # noqa: E402
                            lesen_oder_neu, saeubern, schreibbar_pruefen, speichern)
from sehen.seite import (Abgelehnt, Grundbearbeiter, adresse_fuer_menschen,  # noqa: E402
                         neuer_schluessel, schluessel_passt)

STANDARD_PORT = 8770
SEITE = Path(__file__).with_name('beschriften.html')
BILDARTEN = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}


class Zustand:
    def __init__(self, bildsatz: Bildsatz, schluessel: str):
        self.bildsatz = bildsatz
        self.schluessel = schluessel
        self.sperre = threading.Lock()

    def passt(self, schluessel: Optional[str]) -> bool:
        return schluessel_passt(self.schluessel, schluessel)

    def uebersicht(self) -> dict:
        with self.sperre:
            daten = self.bildsatz.als_daten()
        daten['ordner'] = str(self.bildsatz.ordner)
        return daten

    def bild_speichern(self, eingabe: object) -> dict:
        """Ein Bild neu beschriften. Größe und Dateiname kommen aus dem Bildsatz,
        nicht vom Browser."""
        if not isinstance(eingabe, dict):
            raise BildsatzFehler('Objekt erwartet')
        with self.sperre:
            bild = self.bildsatz.bild(eingabe.get('datei')) if isinstance(eingabe.get('datei'), str) else None
            if bild is None:
                raise BildsatzFehler('Dieses Bild steht nicht im Bildsatz')
            neu = bild_lesen({
                'datei': bild.datei, 'breite': bild.breite, 'hoehe': bild.hoehe,
                'entfernung_m': eingabe.get('entfernung_m'),
                'geprueft': eingabe.get('geprueft', True),
                'objekte': eingabe.get('objekte', []),
                'notiz': saeubern(eingabe.get('notiz', ''), 120),
            }, self.bildsatz.klassen, 'bild')
            ziele = set(self.bildsatz.ziele())
            if neu.geprueft and neu.entfernung_m is None and any(o.klasse in ziele for o in neu.objekte):
                raise BildsatzFehler('Bitte die Entfernung zum Gegenstand wählen')
            if not any(o.klasse in ziele for o in neu.objekte):
                neu.entfernung_m = None
            stelle = self.bildsatz.bilder.index(bild)
            self.bildsatz.bilder[stelle] = neu
            try:
                speichern(self.bildsatz)
            except BaseException:
                self.bildsatz.bilder[stelle] = bild
                raise
            return {'ok': True, 'bild': neu.als_daten(),
                    'geprueft': len(self.bildsatz.gepruefte()), 'gesamt': len(self.bildsatz.bilder)}


def baue_bearbeiter(zustand: Zustand, gespraechig: bool = False):

    class Bearbeiter(Grundbearbeiter):

        def do_GET(self):                            # noqa: N802
            anfrage = urlsplit(self.path)
            if not zustand.passt(self.schluessel(anfrage)):
                self.text_antwort(403, 'Schlüssel fehlt. Bitte die Adresse aus dem Terminal verwenden.')
                return
            if anfrage.path == '/':
                try:
                    seite = SEITE.read_bytes()
                except OSError:
                    self.text_antwort(500, 'beschriften.html fehlt')
                    return
                self.antwort(200, seite, 'text/html; charset=utf-8')
            elif anfrage.path == '/api/bildsatz':
                self.json_antwort(200, zustand.uebersicht())
            elif anfrage.path.startswith('/bild/'):
                name = unquote(anfrage.path[len('/bild/'):])
                bild = zustand.bildsatz.bild(name)   # nur Namen aus dem Bildsatz, kein Pfad
                if bild is None:
                    self.json_antwort(404, {'fehler': 'unbekanntes Bild'})
                    return
                try:
                    inhalt = (zustand.bildsatz.ordner / bild.datei).read_bytes()
                except OSError:
                    self.json_antwort(404, {'fehler': 'Bilddatei fehlt'})
                    return
                self.antwort(200, inhalt, BILDARTEN.get(Path(bild.datei).suffix.lower(),
                                                       'application/octet-stream'))
            else:
                self.json_antwort(404, {'fehler': 'unbekannte Adresse'})

        def do_POST(self):                           # noqa: N802
            anfrage = urlsplit(self.path)
            if not zustand.passt(self.schluessel(anfrage)):
                self.ablehnen_ohne_inhalt(403, 'Schlüssel fehlt')
                return
            if anfrage.path != '/api/bild':
                self.ablehnen_ohne_inhalt(404, 'unbekannte Adresse')
                return
            try:
                self.json_antwort(200, zustand.bild_speichern(self.json_lesen()))
            except Abgelehnt as fehler:
                self.json_antwort(fehler.status, {'fehler': fehler.meldung})
            except BildsatzFehler as fehler:
                self.json_antwort(400, {'fehler': str(fehler)})
            except OSError as fehler:
                self.json_antwort(500, {'fehler': f'Speichern fehlgeschlagen: {fehler}'})

    Bearbeiter.gespraechig = gespraechig
    return Bearbeiter


def zustand_aus_ordner(ordner: Path) -> Zustand:
    """Bildsatz lesen oder anlegen und neue Bilddateien eintragen."""
    ordner = ordner.expanduser()
    schreibbar_pruefen(ordner)
    if not ordner.is_dir():
        raise BildsatzFehler(f'{ordner} ist kein Ordner')
    bildsatz = lesen_oder_neu(ordner)
    neu = dateien_aufnehmen(bildsatz)
    if neu or not (ordner / 'bildsatz.json').exists():
        speichern(bildsatz)
    return Zustand(bildsatz, neuer_schluessel())


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Fotos im Browser beschriften (Stufe S-1).')
    p.add_argument('bildsatz', help='Ordner mit den Fotos, z. B. ~/amadeus_bilder/s1')
    p.add_argument('--adresse', default='127.0.0.1',
                   help='Vorgabe 127.0.0.1 (nur dieser Rechner); 0.0.0.0 macht die Seite im WLAN erreichbar')
    p.add_argument('--port', type=int, default=STANDARD_PORT)
    p.add_argument('--gespraechig', action='store_true', help='jede Anfrage melden')
    a = p.parse_args(argv)
    try:
        zustand = zustand_aus_ordner(Path(a.bildsatz))
    except BildsatzFehler as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    if not zustand.bildsatz.bilder:
        print(f'Fehler: In {zustand.bildsatz.ordner} liegen keine Fotos (.jpg oder .png).', file=sys.stderr)
        return 2
    try:
        server = ThreadingHTTPServer((a.adresse, a.port), baue_bearbeiter(zustand, a.gespraechig))
    except OSError as fehler:
        print(f'Fehler: {a.adresse}:{a.port} lässt sich nicht öffnen ({fehler}). '
              'Läuft das Werkzeug schon? Sonst --port wählen.', file=sys.stderr)
        return 2
    server.daemon_threads = True
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
    print(f'{len(zustand.bildsatz.bilder)} Fotos, davon {len(zustand.bildsatz.gepruefte())} beschriftet.')
    print('Diese Adresse im Browser öffnen:')
    print(f'  {adresse_fuer_menschen(a.adresse, a.port, zustand.schluessel)}')
    if a.adresse not in ('127.0.0.1', 'localhost'):
        print('Achtung: Die Seite ist im Netz erreichbar. Die Fotos gehen unverschlüsselt durch das WLAN.')
    print('Beenden mit Strg+C.', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())

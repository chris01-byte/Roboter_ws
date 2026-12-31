#!/usr/bin/env python3
"""Karte einer Fassung mit Räumen in EINE Textdatei packen (nur lesend, ohne ROS).

Anlass (KONZEPT 10.36, 19.12.2026): Der Projektinhaber gibt die Karte seiner
Laborwohnung für die Simulation in der Cloud frei. Dieses Werkzeug packt, was
der Roboter dazu gespeichert hat, in eine einzige JSON-Datei, die sich wie ein
Bericht hochladen lässt:

  * die Karte der Fassung (``map.yaml``, das Bild daneben, ``metadata.json``)
  * die Räume mit Fahrzielen zu ihrem Fingerabdruck (``current.json`` des
    Raumspeichers, ohne das Anfrageprotokoll)

Es öffnet nur diese Dateien, startet nichts und braucht kein ROS. Die Ausgabe
enthält Koordinaten und Raumnamen der Wohnung. **Sie gehört nie ins
Repository** (AGENTS.md 2.5): Das Werkzeug schreibt und entpackt nicht in die
Arbeitskopie und überschreibt nichts.

Am Roboter:

    python3 tools/kartierung/karte_export.py --fassung wohnung/VERSION \\
        --ausgabe ~/amadeus_karte_export.json

In der Cloud (in einen Ordner außerhalb des Repositorys):

    python3 tools/kartierung/karte_export.py --auspacken DATEI --nach ORDNER
"""
import argparse
import base64
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEMA = 'amadeus_karte_export 1'
KARTENSPEICHER = Path('~/.local/share/amadeus/maps')
RAUMSPEICHER = Path('~/.local/share/amadeus/semantic_maps')
BILD_MAX_BYTES = 50 * 1024 * 1024
TEXT_MAX_BYTES = 2 * 1024 * 1024
HINWEIS = ('Karte, Räume und Fahrziele einer echten Umgebung. Freigegeben vom Projektinhaber '
           'für die Simulation (KONZEPT 10.36). Nie ins Repository legen.')
BILD_ZEILE = re.compile(r'^image:\s*(.+?)\s*$', re.MULTILINE)
AUSWAHL = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')


class Abbruch(Exception):
    """Die Eingabe passt nicht oder die Ausgabe wäre unzulässig."""


def _datei(pfad: Path, hoechstens: int, was: str) -> bytes:
    if pfad.is_symlink() or not pfad.is_file():
        raise Abbruch(f'{was} fehlt oder ist keine einfache Datei: {pfad.name}')
    if pfad.stat().st_size > hoechstens:
        raise Abbruch(f'{was} ist größer als erwartet ({pfad.stat().st_size} Bytes)')
    return pfad.read_bytes()


def im_repository(pfad: Path) -> bool:
    try:
        pfad.expanduser().resolve().relative_to(REPO)
    except ValueError:
        return False
    return True


def bild_name(yaml_text: str) -> str:
    """Dateiname des Bilds aus map.yaml; nur ein Name im selben Ordner."""
    treffer = BILD_ZEILE.search(yaml_text)
    if not treffer:
        raise Abbruch('map.yaml nennt kein Bild (Zeile „image:“ fehlt)')
    name = treffer.group(1).strip('\'"')
    if not name or '/' in name or '\\' in name or name in ('.', '..'):
        raise Abbruch('map.yaml nennt ein Bild außerhalb des Ordners der Fassung')
    return name


def packen(kartenspeicher: Path, raumspeicher: Path, auswahl: str) -> dict:
    """Paket aus den Dateien der Fassung ``NAME/VERSION``."""
    if not AUSWAHL.fullmatch(auswahl) or '..' in auswahl.split('/'):
        raise Abbruch('Die Fassung heißt NAME/VERSION, zum Beispiel wohnung/2026…')
    ordner = kartenspeicher.expanduser() / auswahl
    if ordner.is_symlink() or not ordner.is_dir():
        raise Abbruch(f'Fassung {auswahl} liegt nicht im Kartenspeicher')
    try:
        metadata = json.loads(_datei(ordner / 'metadata.json', TEXT_MAX_BYTES, 'metadata.json'))
    except ValueError as fehler:
        raise Abbruch(f'metadata.json ist nicht lesbar: {fehler}') from fehler
    if not isinstance(metadata, dict):
        raise Abbruch('metadata.json enthält kein Objekt')
    yaml_text = _datei(ordner / 'map.yaml', TEXT_MAX_BYTES, 'map.yaml').decode('utf-8')
    name = bild_name(yaml_text)
    bild = _datei(ordner / name, BILD_MAX_BYTES, f'Kartenbild {name}')
    raeume = None
    abdruck = str(metadata.get('fingerprint', ''))
    if re.fullmatch(r'[0-9a-f]{8,128}', abdruck):
        datei = raumspeicher.expanduser() / abdruck / 'current.json'
        if datei.is_file() and not datei.is_symlink():
            try:
                raeume = json.loads(_datei(datei, TEXT_MAX_BYTES, 'Raumdatei'))
            except ValueError as fehler:
                raise Abbruch(f'Raumdatei ist nicht lesbar: {fehler}') from fehler
            if isinstance(raeume, dict):
                raeume.pop('request_log', None)
    return {
        'schema': SCHEMA,
        'hinweis': HINWEIS,
        'erzeugt': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'fassung': auswahl,
        'metadata': metadata,
        'map_yaml': yaml_text,
        'bild': {'name': name, 'bytes': len(bild), 'sha256': hashlib.sha256(bild).hexdigest(),
                 'gzip_base64': base64.b64encode(gzip.compress(bild, mtime=0)).decode('ascii')},
        'raeume': raeume,
    }


def schreiben(pfad: Path, paket: dict) -> int:
    """Schreibt das Paket; nie ins Repository, nie über eine vorhandene Datei."""
    pfad = pfad.expanduser()
    if im_repository(pfad):
        raise Abbruch('Die Ausgabe darf nicht in der Arbeitskopie liegen (keine echten '
                      'Karten ins Repository)')
    if pfad.exists() or pfad.is_symlink():
        raise Abbruch(f'Die Ausgabe gibt es schon: {pfad.name}')
    text = json.dumps(paket, ensure_ascii=False, indent=1)
    pfad.write_text(text, encoding='utf-8')
    return len(text.encode('utf-8'))


def lesen(pfad: Path) -> dict:
    """Paket aus einer Exportdatei; prüft Schema und Prüfsumme des Bilds."""
    try:
        paket = json.loads(pfad.expanduser().read_text(encoding='utf-8'))
    except (OSError, ValueError) as fehler:
        raise Abbruch(f'Exportdatei nicht lesbar: {fehler}') from fehler
    if not isinstance(paket, dict) or paket.get('schema') != SCHEMA:
        raise Abbruch(f'Keine Exportdatei dieses Werkzeugs (Schema {SCHEMA!r} erwartet)')
    bild = paket.get('bild')
    try:
        daten = gzip.decompress(base64.b64decode(bild['gzip_base64'], validate=True))
        name = bild_name(f"image: {bild['name']}")
    except (KeyError, TypeError, ValueError, OSError, EOFError) as fehler:
        raise Abbruch(f'Kartenbild in der Exportdatei nicht lesbar: {fehler}') from fehler
    if hashlib.sha256(daten).hexdigest() != bild.get('sha256') or len(daten) != bild.get('bytes'):
        raise Abbruch('Kartenbild in der Exportdatei ist beschädigt (Prüfsumme)')
    paket['bild_daten'], paket['bild']['name'] = daten, name
    return paket


def auspacken(datei: Path, ordner: Path) -> list:
    """Legt map.yaml, das Bild, metadata.json und raeume.json in den Ordner."""
    ordner = ordner.expanduser()
    if im_repository(ordner):
        raise Abbruch('Der Zielordner darf nicht in der Arbeitskopie liegen (keine echten '
                      'Karten ins Repository)')
    paket = lesen(datei)
    ordner.mkdir(parents=True, exist_ok=True)
    inhalte = {
        'map.yaml': paket['map_yaml'].encode('utf-8'),
        paket['bild']['name']: paket['bild_daten'],
        'metadata.json': json.dumps(paket['metadata'], ensure_ascii=False, indent=1).encode(),
    }
    if paket.get('raeume') is not None:
        inhalte['raeume.json'] = json.dumps(paket['raeume'], ensure_ascii=False,
                                            indent=1).encode()
    for name in inhalte:
        if (ordner / name).exists():
            raise Abbruch(f'Im Zielordner liegt schon {name}')
    for name, daten in inhalte.items():
        (ordner / name).write_bytes(daten)
    return sorted(inhalte)


def zusammenfassung(paket: dict) -> list:
    """Zeilen für den Menschen: Größe, Räume, Fahrziele (keine Koordinaten)."""
    m = paket['metadata']
    zeilen = [f"Fassung: {paket['fassung']}",
              f"Karte: {m.get('width', '?')} × {m.get('height', '?')} Zellen, Auflösung "
              f"{m.get('resolution', '?')} m, Bild {paket['bild']['name']} "
              f"({paket['bild']['bytes']} Bytes)"]
    raeume = paket.get('raeume')
    liste = raeume.get('rooms') if isinstance(raeume, dict) else None
    if not isinstance(liste, list):
        zeilen.append('Räume: keine Raumdatei zu dieser Karte')
        return zeilen
    mit = [str(r.get('name')) for r in liste
           if isinstance(r, dict) and r.get('navigation_goal') is not None]
    ohne = [str(r.get('name')) for r in liste
            if isinstance(r, dict) and r.get('navigation_goal') is None]
    zeilen.append(f"Räume: {len(liste)}; mit Fahrziel: {', '.join(mit) or 'keiner'}; "
                  f"ohne Fahrziel: {', '.join(ohne) or 'keiner'}")
    return zeilen


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--fassung', help='NAME/VERSION im Kartenspeicher')
    parser.add_argument('--kartenspeicher', type=Path, default=KARTENSPEICHER)
    parser.add_argument('--raumspeicher', type=Path, default=RAUMSPEICHER)
    parser.add_argument('--ausgabe', type=Path, help='neue Exportdatei, außerhalb der Arbeitskopie')
    parser.add_argument('--auspacken', type=Path, metavar='DATEI', help='Exportdatei entpacken')
    parser.add_argument('--nach', type=Path, metavar='ORDNER',
                        help='Zielordner für --auspacken, außerhalb der Arbeitskopie')
    wahl = parser.parse_args(argv)
    try:
        if wahl.auspacken is not None:
            if wahl.nach is None or wahl.fassung or wahl.ausgabe:
                raise Abbruch('--auspacken DATEI braucht --nach ORDNER und sonst nichts')
            namen = auspacken(wahl.auspacken, wahl.nach)
            print('\n'.join(zusammenfassung(lesen(wahl.auspacken))))
            print('Entpackt: ' + ', '.join(namen))
            return 0
        if not wahl.fassung or wahl.ausgabe is None:
            raise Abbruch('Aufruf: --fassung NAME/VERSION --ausgabe DATEI   (-h: Hilfe)')
        paket = packen(wahl.kartenspeicher, wahl.raumspeicher, wahl.fassung)
        groesse = schreiben(wahl.ausgabe, paket)
    except Abbruch as fehler:
        print(f'ABBRUCH: {fehler}', file=sys.stderr)
        return 2
    print('\n'.join(zusammenfassung(paket)))
    kurz = str(wahl.ausgabe.expanduser()).replace(str(Path.home()), '~', 1)
    print(f'Exportdatei: {kurz} ({groesse} Bytes), Prüfsumme des Bilds '
          f"{paket['bild']['sha256'][:12]}")
    print('Diese Datei enthält die Karte der Wohnung. Nicht ins Repository legen.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

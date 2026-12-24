"""Bildsatz: Fotos mit eingetragenen Gegenständen.

Ein Bildsatz ist ein Ordner mit Fotos und der Datei ``bildsatz.json``. Darin
stehen die Wortliste (deutscher Name, englische Suchwörter für das Modell)
und je Foto die eingezeichneten Gegenstände als Rahmen in Bildpunkten.

Fotos der Wohnung gehören nicht ins Repository (AGENTS.md, Regel 5). Die
Werkzeuge weigern sich deshalb, einen Bildsatz innerhalb des Repositorys zu
schreiben; ausgenommen ist nur der Ordner ``ki_sehen/beispiel`` mit
erfundenen Bildern.
"""
from __future__ import annotations

import io
import json
import os
import re
import struct
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import SCHEMA_VERSION

DATEINAME = 'bildsatz.json'
BILD_ENDUNGEN = ('.jpg', '.jpeg', '.png')
REPOSITORY = Path(__file__).resolve().parents[2]
BEISPIEL_ORDNER = REPOSITORY / 'ki_sehen' / 'beispiel'

MAX_BILDER = 5000
MAX_OBJEKTE_JE_BILD = 50
MAX_KLASSEN = 40
MAX_WOERTER_JE_KLASSE = 6
MAX_NOTIZ_ZEICHEN = 120
MAX_KANTE = 10000              # Bildpunkte
MIN_ENTFERNUNG_M = 0.2
MAX_ENTFERNUNG_M = 10.0
MIN_RAHMEN = 2.0               # kleinste Kante eines Rahmens in Bildpunkten

_DATEI = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.\-]{0,119}$')
_WORT = re.compile(r'^[a-z0-9][a-z0-9 \-]{0,39}$')

Rahmen = Tuple[float, float, float, float]   # x1, y1, x2, y2 in Bildpunkten


class BildsatzFehler(ValueError):
    """Der Bildsatz ist nicht lesbar oder verletzt eine Regel."""


@dataclass(frozen=True)
class Klasse:
    name: str                    # deutscher Name, wie ihn Mensch und App sehen
    woerter: Tuple[str, ...]     # englische Suchwörter für das Modell
    ziel: bool = True            # True: zählt in B1/B2; False: nur Beiwort


@dataclass
class Objekt:
    klasse: str
    rahmen: Rahmen


@dataclass
class Bild:
    datei: str
    breite: int
    hoehe: int
    entfernung_m: Optional[float] = None   # Gehäusefront bis Gegenstand
    geprueft: bool = False                 # erst geprüfte Bilder zählen
    objekte: List[Objekt] = field(default_factory=list)
    notiz: str = ''

    def als_daten(self) -> dict:
        return {
            'datei': self.datei, 'breite': self.breite, 'hoehe': self.hoehe,
            'entfernung_m': self.entfernung_m, 'geprueft': self.geprueft,
            'notiz': self.notiz,
            'objekte': [{'klasse': o.klasse, 'rahmen': [round(v, 1) for v in o.rahmen]}
                        for o in self.objekte],
        }


@dataclass
class Bildsatz:
    ordner: Path
    klassen: List[Klasse]
    bilder: List[Bild] = field(default_factory=list)
    kamera: str = ''

    def klasse(self, name: str) -> Optional[Klasse]:
        return next((k for k in self.klassen if k.name == name), None)

    def ziele(self) -> List[str]:
        return [k.name for k in self.klassen if k.ziel]

    def woerter(self) -> List[str]:
        """Alle Suchwörter in fester Reihenfolge: das Vokabular des Modells."""
        return [w for k in self.klassen for w in k.woerter]

    def wort_zu_klasse(self) -> Dict[str, str]:
        return {w: k.name for k in self.klassen for w in k.woerter}

    def bild(self, datei: str) -> Optional[Bild]:
        return next((b for b in self.bilder if b.datei == datei), None)

    def gepruefte(self) -> List[Bild]:
        return [b for b in self.bilder if b.geprueft]

    def als_daten(self) -> dict:
        return {
            'schema_version': SCHEMA_VERSION,
            'kamera': self.kamera,
            'klassen': [{'name': k.name, 'woerter': list(k.woerter), 'ziel': k.ziel}
                        for k in self.klassen],
            'bilder': [b.als_daten() for b in self.bilder],
        }


def standard_klassen() -> List[Klasse]:
    """Erste Wortliste: Tasse und Becher als Ziel (Entscheidung E-S5), dazu
    Beiwörter, damit das Modell Ähnliches nicht „Tasse“ nennen muss."""
    return [
        Klasse('Tasse', ('cup', 'mug'), True),
        Klasse('Flasche', ('bottle',), False),
        Klasse('Glas', ('drinking glass',), False),
        Klasse('Schüssel', ('bowl',), False),
        Klasse('Fernbedienung', ('remote control',), False),
    ]


def saeubern(text: object, laenge: int) -> str:
    """Steuerzeichen raus, Leerraum zusammenziehen, kürzen."""
    roh = unicodedata.normalize('NFC', str(text))
    sauber = ''.join(' ' if unicodedata.category(z)[0] in 'CZ' else z for z in roh)
    return ' '.join(sauber.split())[:laenge]


def im_repository(pfad: Path) -> bool:
    """True, wenn ``pfad`` im Repository liegt, aber nicht im Beispielordner."""
    try:
        echt = pfad.expanduser().resolve()
    except OSError:
        return True
    if echt == BEISPIEL_ORDNER or BEISPIEL_ORDNER in echt.parents:
        return False
    return echt == REPOSITORY or REPOSITORY in echt.parents


def schreibbar_pruefen(ordner: Path) -> None:
    if im_repository(ordner):
        raise BildsatzFehler(
            f'{ordner} liegt im Repository. Fotos der Wohnung bleiben außerhalb '
            '(AGENTS.md, Regel 5). Bitte einen Ordner wie ~/amadeus_bilder/s1 nehmen.')


# ---------------------------------------------------------------- Bildgröße

def bildgroesse(pfad: Path) -> Tuple[int, int]:
    """Breite und Höhe aus dem Dateikopf (PNG oder JPEG), ohne Bildbibliothek."""
    with open(pfad, 'rb') as datei:
        return _groesse_lesen(datei, pfad.name)


def bildgroesse_aus_bytes(daten: bytes, name: str = 'Bild') -> Tuple[int, int]:
    """Wie ``bildgroesse``, aber für Bilddaten im Speicher (etwa aus der Kamera)."""
    return _groesse_lesen(io.BytesIO(daten), name)


def _groesse_lesen(datei, name: str) -> Tuple[int, int]:
    kopf = datei.read(32)
    if kopf.startswith(b'\x89PNG\r\n\x1a\n') and kopf[12:16] == b'IHDR':
        breite, hoehe = struct.unpack('>II', kopf[16:24])
        return _groesse_pruefen(breite, hoehe, name)
    if kopf[:2] == b'\xff\xd8':
        datei.seek(2)
        while True:
            marke = datei.read(2)
            if len(marke) < 2 or marke[0] != 0xFF:
                break
            while marke[1] == 0xFF:                      # Füllbytes
                naechstes = datei.read(1)
                if not naechstes:
                    raise BildsatzFehler(f'{name}: JPEG endet vor der Bildgröße')
                marke = bytes([0xFF, naechstes[0]])
            kennung = marke[1]
            if kennung in (0xD8, 0x01) or 0xD0 <= kennung <= 0xD7:
                continue                                   # ohne Länge
            laenge_roh = datei.read(2)
            if len(laenge_roh) < 2:
                break
            laenge = struct.unpack('>H', laenge_roh)[0]
            if 0xC0 <= kennung <= 0xCF and kennung not in (0xC4, 0xC8, 0xCC):
                daten = datei.read(5)
                if len(daten) < 5:
                    break
                hoehe, breite = struct.unpack('>HH', daten[1:5])
                return _groesse_pruefen(breite, hoehe, name)
            datei.seek(laenge - 2, os.SEEK_CUR)
    raise BildsatzFehler(f'{name}: weder PNG noch JPEG, oder die Bildgröße fehlt')


def _groesse_pruefen(breite: int, hoehe: int, name: str) -> Tuple[int, int]:
    if not (0 < breite <= MAX_KANTE and 0 < hoehe <= MAX_KANTE):
        raise BildsatzFehler(f'{name}: unbrauchbare Bildgröße {breite}×{hoehe}')
    return breite, hoehe


# ---------------------------------------------------------------- Lesen

def _klassen_lesen(daten: object) -> List[Klasse]:
    if not isinstance(daten, list) or not daten:
        raise BildsatzFehler('klassen: Liste mit mindestens einem Eintrag erwartet')
    if len(daten) > MAX_KLASSEN:
        raise BildsatzFehler(f'klassen: höchstens {MAX_KLASSEN}')
    klassen: List[Klasse] = []
    namen = set()
    woerter_gesehen = set()
    for i, eintrag in enumerate(daten):
        if not isinstance(eintrag, dict):
            raise BildsatzFehler(f'klassen[{i}]: Objekt erwartet')
        name = saeubern(eintrag.get('name', ''), 40)
        if not name or name in namen:
            raise BildsatzFehler(f'klassen[{i}]: Name fehlt oder ist doppelt')
        woerter_roh = eintrag.get('woerter')
        if not isinstance(woerter_roh, list) or not woerter_roh:
            raise BildsatzFehler(f'klassen[{i}] {name}: mindestens ein Suchwort nötig')
        if len(woerter_roh) > MAX_WOERTER_JE_KLASSE:
            raise BildsatzFehler(f'klassen[{i}] {name}: höchstens {MAX_WOERTER_JE_KLASSE} Suchwörter')
        woerter = []
        for wort_roh in woerter_roh:
            wort = saeubern(wort_roh, 40).lower()
            if not _WORT.match(wort):
                raise BildsatzFehler(
                    f'klassen[{i}] {name}: Suchwort {wort_roh!r} – nur englische '
                    'Kleinbuchstaben, Ziffern, Leerzeichen und Bindestrich')
            if wort in woerter_gesehen:
                raise BildsatzFehler(f'Suchwort {wort!r} steht bei zwei Klassen')
            woerter_gesehen.add(wort)
            woerter.append(wort)
        ziel = eintrag.get('ziel', True)
        if not isinstance(ziel, bool):
            raise BildsatzFehler(f'klassen[{i}] {name}: ziel muss true oder false sein')
        namen.add(name)
        klassen.append(Klasse(name, tuple(woerter), ziel))
    if not any(k.ziel for k in klassen):
        raise BildsatzFehler('klassen: mindestens eine Klasse muss ziel: true haben')
    return klassen


def _zahl(wert: object, feld: str) -> float:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or wert != wert:
        raise BildsatzFehler(f'{feld}: Zahl erwartet')
    return float(wert)


def rahmen_lesen(daten: object, breite: int, hoehe: int, feld: str) -> Rahmen:
    """Rahmen prüfen und auf das Bild beschneiden."""
    if not isinstance(daten, (list, tuple)) or len(daten) != 4:
        raise BildsatzFehler(f'{feld}: vier Zahlen [x1, y1, x2, y2] erwartet')
    x1, y1, x2, y2 = (_zahl(v, feld) for v in daten)
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    x1, x2 = max(0.0, x1), min(float(breite), x2)
    y1, y2 = max(0.0, y1), min(float(hoehe), y2)
    if x2 - x1 < MIN_RAHMEN or y2 - y1 < MIN_RAHMEN:
        raise BildsatzFehler(f'{feld}: Rahmen ist zu klein oder liegt außerhalb des Bildes')
    return (x1, y1, x2, y2)


def entfernung_lesen(wert: object, feld: str) -> Optional[float]:
    if wert is None:
        return None
    zahl = _zahl(wert, feld)
    if not MIN_ENTFERNUNG_M <= zahl <= MAX_ENTFERNUNG_M:
        raise BildsatzFehler(f'{feld}: {MIN_ENTFERNUNG_M} bis {MAX_ENTFERNUNG_M} m erwartet')
    return round(zahl, 2)


def bild_lesen(eintrag: object, klassen: List[Klasse], feld: str) -> Bild:
    if not isinstance(eintrag, dict):
        raise BildsatzFehler(f'{feld}: Objekt erwartet')
    datei = eintrag.get('datei')
    if not isinstance(datei, str) or not _DATEI.match(datei) or not datei.lower().endswith(BILD_ENDUNGEN):
        raise BildsatzFehler(f'{feld}: Dateiname {datei!r} ist nicht erlaubt')
    breite = eintrag.get('breite')
    hoehe = eintrag.get('hoehe')
    for name, wert in (('breite', breite), ('hoehe', hoehe)):
        if isinstance(wert, bool) or not isinstance(wert, int) or not 0 < wert <= MAX_KANTE:
            raise BildsatzFehler(f'{feld} {datei}: {name} fehlt oder ist unbrauchbar')
    geprueft = eintrag.get('geprueft', False)
    if not isinstance(geprueft, bool):
        raise BildsatzFehler(f'{feld} {datei}: geprueft muss true oder false sein')
    objekte_roh = eintrag.get('objekte', [])
    if not isinstance(objekte_roh, list) or len(objekte_roh) > MAX_OBJEKTE_JE_BILD:
        raise BildsatzFehler(f'{feld} {datei}: objekte ist keine Liste oder zu lang')
    namen = {k.name for k in klassen}
    objekte = []
    for j, o in enumerate(objekte_roh):
        if not isinstance(o, dict) or o.get('klasse') not in namen:
            raise BildsatzFehler(f'{feld} {datei}: objekte[{j}] hat keine bekannte Klasse')
        objekte.append(Objekt(o['klasse'], rahmen_lesen(o.get('rahmen'), breite, hoehe,
                                                         f'{feld} {datei} objekte[{j}]')))
    return Bild(datei=datei, breite=breite, hoehe=hoehe,
                entfernung_m=entfernung_lesen(eintrag.get('entfernung_m'), f'{feld} {datei} entfernung_m'),
                geprueft=geprueft, objekte=objekte,
                notiz=saeubern(eintrag.get('notiz', ''), MAX_NOTIZ_ZEICHEN))


def aus_daten(daten: object, ordner: Path) -> Bildsatz:
    if not isinstance(daten, dict):
        raise BildsatzFehler('bildsatz.json: Objekt erwartet')
    if daten.get('schema_version') != SCHEMA_VERSION:
        raise BildsatzFehler(f'schema_version {daten.get("schema_version")!r} wird nicht verstanden '
                             f'(erwartet {SCHEMA_VERSION})')
    klassen = _klassen_lesen(daten.get('klassen'))
    bilder_roh = daten.get('bilder', [])
    if not isinstance(bilder_roh, list) or len(bilder_roh) > MAX_BILDER:
        raise BildsatzFehler(f'bilder: Liste mit höchstens {MAX_BILDER} Einträgen erwartet')
    bilder = []
    gesehen = set()
    for i, eintrag in enumerate(bilder_roh):
        bild = bild_lesen(eintrag, klassen, f'bilder[{i}]')
        if bild.datei in gesehen:
            raise BildsatzFehler(f'bilder[{i}]: {bild.datei} steht doppelt')
        gesehen.add(bild.datei)
        bilder.append(bild)
    return Bildsatz(ordner=ordner, klassen=klassen, bilder=bilder,
                    kamera=saeubern(daten.get('kamera', ''), MAX_NOTIZ_ZEICHEN))


def lesen(ordner: Path) -> Bildsatz:
    ordner = Path(ordner).expanduser()
    pfad = ordner / DATEINAME
    try:
        daten = json.loads(pfad.read_text(encoding='utf-8'))
    except FileNotFoundError:
        raise BildsatzFehler(f'{pfad} fehlt. Zuerst Fotos aufnehmen oder beschriften.') from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as fehler:
        raise BildsatzFehler(f'{pfad} ist nicht lesbar: {fehler}') from None
    return aus_daten(daten, ordner)


def lesen_oder_neu(ordner: Path) -> Bildsatz:
    """Vorhandenen Bildsatz lesen oder einen leeren mit der Standard-Wortliste anlegen."""
    ordner = Path(ordner).expanduser()
    if (ordner / DATEINAME).exists():
        return lesen(ordner)
    return Bildsatz(ordner=ordner, klassen=standard_klassen())


# ---------------------------------------------------------------- Schreiben

def speichern(bildsatz: Bildsatz) -> None:
    """Ganz oder gar nicht: erst daneben schreiben, dann umbenennen."""
    schreibbar_pruefen(bildsatz.ordner)
    bildsatz.ordner.mkdir(parents=True, exist_ok=True)
    text = json.dumps(bildsatz.als_daten(), ensure_ascii=False, indent=1) + '\n'
    fd, vorlaeufig = tempfile.mkstemp(prefix='.bildsatz-', suffix='.json', dir=str(bildsatz.ordner))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as datei:
            datei.write(text)
        os.replace(vorlaeufig, bildsatz.ordner / DATEINAME)
    except BaseException:
        try:
            os.unlink(vorlaeufig)
        except OSError:
            pass
        raise


def dateien_aufnehmen(bildsatz: Bildsatz) -> List[str]:
    """Bilddateien im Ordner, die noch nicht im Bildsatz stehen, eintragen.

    Gibt die neuen Dateinamen zurück. Dateien mit unerlaubtem Namen oder ohne
    lesbare Größe werden übersprungen.
    """
    if not bildsatz.ordner.is_dir():
        return []
    bekannt = {b.datei for b in bildsatz.bilder}
    neu = []
    for pfad in sorted(bildsatz.ordner.iterdir()):
        name = pfad.name
        if name in bekannt or not pfad.is_file() or not name.lower().endswith(BILD_ENDUNGEN):
            continue
        if not _DATEI.match(name):
            continue
        try:
            breite, hoehe = bildgroesse(pfad)
        except (BildsatzFehler, OSError):
            continue
        if len(bildsatz.bilder) >= MAX_BILDER:
            break
        bildsatz.bilder.append(Bild(datei=name, breite=breite, hoehe=hoehe))
        neu.append(name)
    return neu


def naechster_name(ordner: Path, vorsilbe: str = 'b_', endung: str = '.jpg') -> str:
    """Nächster freier Dateiname b_0001.jpg, b_0002.jpg, …"""
    hoechste = 0
    muster = re.compile(r'^' + re.escape(vorsilbe) + r'(\d{4,})\.')
    if ordner.is_dir():
        for pfad in ordner.iterdir():
            fund = muster.match(pfad.name)
            if fund:
                hoechste = max(hoechste, int(fund.group(1)))
    return f'{vorsilbe}{hoechste + 1:04d}{endung}'


def bild_hinzufuegen(bildsatz: Bildsatz, daten: bytes, entfernung_m: Optional[float] = None,
                     notiz: str = '') -> Bild:
    """Ein aufgenommenes JPEG oder PNG ablegen und eintragen (noch ungeprüft)."""
    schreibbar_pruefen(bildsatz.ordner)
    if daten[:2] == b'\xff\xd8':
        endung = '.jpg'
    elif daten.startswith(b'\x89PNG\r\n\x1a\n'):
        endung = '.png'
    else:
        raise BildsatzFehler('Bilddaten sind weder JPEG noch PNG')
    entfernung = entfernung_lesen(entfernung_m, 'entfernung_m')     # prüfen, bevor etwas geschrieben wird
    bildsatz.ordner.mkdir(parents=True, exist_ok=True)
    name = naechster_name(bildsatz.ordner, endung=endung)
    pfad = bildsatz.ordner / name
    with open(pfad, 'xb') as datei:          # nie eine vorhandene Datei überschreiben
        datei.write(daten)
    try:
        breite, hoehe = bildgroesse(pfad)
        bild = Bild(datei=name, breite=breite, hoehe=hoehe, entfernung_m=entfernung,
                    notiz=saeubern(notiz, MAX_NOTIZ_ZEICHEN))
        bildsatz.bilder.append(bild)
        try:
            speichern(bildsatz)
        except BaseException:
            bildsatz.bilder.remove(bild)
            raise
    except BaseException:
        pfad.unlink(missing_ok=True)         # keine Bilddatei ohne Eintrag liegen lassen
        raise
    return bild


def bild_entfernen(bildsatz: Bildsatz, datei: str) -> None:
    """Ein Foto aus dem Bildsatz nehmen und die Datei löschen (zum Zurücknehmen)."""
    schreibbar_pruefen(bildsatz.ordner)
    bild = bildsatz.bild(datei)
    if bild is None:
        raise BildsatzFehler(f'{datei} steht nicht im Bildsatz')
    stelle = bildsatz.bilder.index(bild)
    del bildsatz.bilder[stelle]
    try:
        speichern(bildsatz)
    except BaseException:
        bildsatz.bilder.insert(stelle, bild)
        raise
    (bildsatz.ordner / bild.datei).unlink(missing_ok=True)

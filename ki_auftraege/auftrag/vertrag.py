"""Vertrag zwischen App und Auftragsdienst: Anfrage hinein, eine Entscheidung heraus.

Die Anfrage wird ganz verstanden oder ganz abgelehnt. Jede Grenze steht hier
als Zahl, damit App, Dienst und Tests dieselben Werte benutzen.

Anfrage (``POST /v1/entscheidung``)::

    {"schema_version": 1, "auftrag_id": "a1", "schritt": 2,
     "auftrag": "Fahr erst ins Bad, dann in die Küche",
     "raeume": [{"id": "r1", "name": "Bad"}, {"id": "r2", "name": "Küche"}],
     "standort": {"raum_id": "r1", "bestaetigt": true},
     "verlauf": [{"schritt": 1, "art": "fahre", "raum_id": "r1",
                  "ergebnis": "angekommen", "meldung": "Angekommen in „Bad“"}]}

``raeume`` enthält nur Räume mit Fahrziel. ``verlauf`` enthält, was in
diesem Auftrag schon geschah: Fahrten mit Ergebnis und Rückfragen mit der
Antwort von Christopher. Der Dienst hat kein Gedächtnis; die App schickt
den Verlauf jedes Mal mit.

Entscheidung (Antwort)::

    {"schema_version": 1, "auftrag_id": "a1", "schritt": 2,
     "art": "fahre", "raum_id": "r2", "text": "zweiter Teil des Auftrags", ...}

``art`` ist genau eines von ``fahre``, ``frage``, ``fertig``, ``geht_nicht``.
``raum_id`` steht nur bei ``fahre`` und ist immer eine ID aus ``raeume``.
``text`` ist bei ``fahre`` der Grund, bei ``frage`` die Rückfrage, bei
``fertig`` und ``geht_nicht`` die Meldung an Christopher.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from . import SCHEMA_VERSION

ARTEN = ('fahre', 'frage', 'fertig', 'geht_nicht')

# Ergebnis einer Fahrt, wie die App es meldet:
#   angekommen      Mission success
#   fehlgeschlagen  Mission failed (zum Beispiel „Weg versperrt“)
#   beendet         Mission canceled (Abbruch oder NOT-AUS)
#   abgelehnt       Christopher hat den Vorschlag mit „Nein“ abgelehnt
ERGEBNISSE = ('angekommen', 'fehlgeschlagen', 'beendet', 'abgelehnt')

# Grenzen der Anfrage
MAX_ANFRAGE_BYTES = 32 * 1024
MAX_AUFTRAG_ZEICHEN = 500
MAX_RAEUME = 40
MAX_RAUMNAME_ZEICHEN = 80     # wie room.name im Raumspeicher (semantic_core.py)
MAX_ID_ZEICHEN = 64
MAX_VERLAUF = 20
MAX_MELDUNG_ZEICHEN = 200
MAX_SCHRITT = 100

# Grenzen der Entscheidung
MAX_TEXT_ZEICHEN = 300
# Vorgaben, die der Dienst beim Start ändern kann
STANDARD_MAX_SCHRITTE = 6      # höchstens so viele Schritte je Auftrag
STANDARD_MAX_FRAGEN = 2        # höchstens so viele Rückfragen je Auftrag
MAX_FEHLVERSUCHE_JE_RAUM = 2   # nach zwei gescheiterten Fahrten kein dritter Vorschlag

# Raum-IDs des Raumspeichers sind enger (a-z, 0-9, _ und -); auftrag_id kommt von der App.
_ID_MUSTER = re.compile(r'[A-Za-z0-9_.:-]+')


class VertragsFehler(ValueError):
    """Die Anfrage passt nicht zum Vertrag; ``feld`` nennt die Stelle."""

    def __init__(self, feld: str, grund: str):
        super().__init__(f'{feld}: {grund}')
        self.feld = feld
        self.grund = grund


def saeubern(text: str, max_zeichen: int) -> str:
    """Steuerzeichen entfernen, Leerraum zusammenfassen, Länge begrenzen.

    Zeilenumbrüche, Tabulatoren und unsichtbare Formatzeichen werden zu
    Leerzeichen oder entfallen; so kann ein Text das Gerüst der Anweisung
    an das Modell nicht nachbilden.
    """
    teile = []
    for zeichen in unicodedata.normalize('NFC', text):
        kategorie = unicodedata.category(zeichen)
        if kategorie in ('Cc', 'Zl', 'Zp') or zeichen.isspace():
            teile.append(' ')
        elif kategorie in ('Cf', 'Co', 'Cs', 'Cn'):
            continue
        else:
            teile.append(zeichen)
    sauber = ' '.join(''.join(teile).split())
    return sauber[:max_zeichen].rstrip()


@dataclass(frozen=True)
class Raum:
    id: str
    name: str


@dataclass(frozen=True)
class Standort:
    raum_id: Optional[str]
    bestaetigt: bool


@dataclass(frozen=True)
class Schritt:
    """Ein Eintrag im Verlauf: eine Fahrt oder eine Rückfrage."""

    schritt: int
    art: str                         # 'fahre' oder 'frage'
    raum_id: Optional[str] = None    # bei 'fahre'
    ergebnis: Optional[str] = None   # bei 'fahre'
    meldung: str = ''                # bei 'fahre': Meldungstext der Fahrt
    frage: str = ''                  # bei 'frage'
    antwort: str = ''                # bei 'frage': Antwort von Christopher


@dataclass(frozen=True)
class Anfrage:
    auftrag_id: str
    schritt: int
    auftrag: str
    raeume: Tuple[Raum, ...]
    standort: Standort
    verlauf: Tuple[Schritt, ...]

    def raum(self, raum_id: Optional[str]) -> Optional[Raum]:
        for raum in self.raeume:
            if raum.id == raum_id:
                return raum
        return None

    def fehlversuche(self, raum_id: str) -> int:
        return sum(1 for s in self.verlauf
                   if s.art == 'fahre' and s.raum_id == raum_id
                   and s.ergebnis == 'fehlgeschlagen')

    def fragen(self) -> int:
        return sum(1 for s in self.verlauf if s.art == 'frage')

    def letzte_fahrt(self) -> Optional[Schritt]:
        for eintrag in reversed(self.verlauf):
            if eintrag.art == 'fahre':
                return eintrag
        return None


@dataclass
class Entscheidung:
    """Was der Dienst der App antwortet."""

    art: str
    text: str
    raum_id: Optional[str] = None
    quelle: str = 'modell'          # 'modell', 'regel', 'namensprobe' oder 'rueckfall'
    modell: str = ''
    versuche: int = 0
    dauer_s: float = 0.0
    fehler: List[str] = field(default_factory=list)
    meta: Dict[str, object] = field(default_factory=dict)

    def als_antwort(self, anfrage: Anfrage) -> dict:
        antwort = {
            'schema_version': SCHEMA_VERSION,
            'auftrag_id': anfrage.auftrag_id,
            'schritt': anfrage.schritt,
            'art': self.art,
            'text': self.text,
            'quelle': self.quelle,
            'modell': self.modell,
            'versuche': self.versuche,
            'dauer_s': round(self.dauer_s, 3),
        }
        if self.art == 'fahre':
            antwort['raum_id'] = self.raum_id
            raum = anfrage.raum(self.raum_id)
            antwort['raum_name'] = raum.name if raum else ''
        if self.fehler:
            antwort['fehler'] = list(self.fehler)
        return antwort


# ---------------------------------------------------------------- Anfrage

def _feld(daten: dict, name: str, pfad: str):
    if name not in daten:
        raise VertragsFehler(pfad + name, 'fehlt')
    return daten[name]


def _kennung(wert, pfad: str) -> str:
    if not isinstance(wert, str) or not 1 <= len(wert) <= MAX_ID_ZEICHEN \
            or not _ID_MUSTER.fullmatch(wert):
        raise VertragsFehler(pfad, f'Kennung aus 1 bis {MAX_ID_ZEICHEN} Zeichen '
                                   '(Buchstaben, Ziffern, _ . : -) erwartet')
    return wert


def _ganzzahl(wert, pfad: str, kleinste: int, groesste: int) -> int:
    if isinstance(wert, bool) or not isinstance(wert, int) \
            or not kleinste <= wert <= groesste:
        raise VertragsFehler(pfad, f'ganze Zahl von {kleinste} bis {groesste} erwartet')
    return wert


def _text(wert, pfad: str, max_zeichen: int, darf_leer: bool = True) -> str:
    if not isinstance(wert, str):
        raise VertragsFehler(pfad, 'Text erwartet')
    if len(wert) > 4 * max_zeichen:
        raise VertragsFehler(pfad, f'zu lang (höchstens {max_zeichen} Zeichen)')
    sauber = saeubern(wert, max_zeichen)
    if not darf_leer and not sauber:
        raise VertragsFehler(pfad, 'leer')
    return sauber


def _objekt(wert, pfad: str) -> dict:
    if not isinstance(wert, dict):
        raise VertragsFehler(pfad, 'Objekt erwartet')
    return wert


def _liste(wert, pfad: str, groesste: int) -> list:
    if not isinstance(wert, list):
        raise VertragsFehler(pfad, 'Liste erwartet')
    if len(wert) > groesste:
        raise VertragsFehler(pfad, f'höchstens {groesste} Einträge')
    return wert


def anfrage_lesen(daten) -> Anfrage:
    """Eine Anfrage als ``dict`` prüfen und in ``Anfrage`` umwandeln."""
    daten = _objekt(daten, 'anfrage')
    version = _feld(daten, 'schema_version', '')
    if version != SCHEMA_VERSION:
        raise VertragsFehler('schema_version', f'{SCHEMA_VERSION} erwartet')
    auftrag_id = _kennung(_feld(daten, 'auftrag_id', ''), 'auftrag_id')
    schritt = _ganzzahl(_feld(daten, 'schritt', ''), 'schritt', 1, MAX_SCHRITT)
    auftrag = _text(_feld(daten, 'auftrag', ''), 'auftrag', MAX_AUFTRAG_ZEICHEN,
                    darf_leer=False)

    raeume: List[Raum] = []
    gesehen = set()
    for i, roh in enumerate(_liste(_feld(daten, 'raeume', ''), 'raeume', MAX_RAEUME)):
        pfad = f'raeume[{i}].'
        roh = _objekt(roh, pfad[:-1])
        raum_id = _kennung(_feld(roh, 'id', pfad), pfad + 'id')
        if raum_id in gesehen:
            raise VertragsFehler(pfad + 'id', 'doppelt')
        gesehen.add(raum_id)
        name = _text(_feld(roh, 'name', pfad), pfad + 'name', MAX_RAUMNAME_ZEICHEN,
                     darf_leer=False)
        raeume.append(Raum(raum_id, name))

    roh_standort = _objekt(_feld(daten, 'standort', ''), 'standort')
    standort_id = roh_standort.get('raum_id')
    if standort_id is not None:
        standort_id = _kennung(standort_id, 'standort.raum_id')
    bestaetigt = roh_standort.get('bestaetigt', False)
    if not isinstance(bestaetigt, bool):
        raise VertragsFehler('standort.bestaetigt', 'wahr oder falsch erwartet')
    if standort_id is None:
        bestaetigt = False

    verlauf: List[Schritt] = []
    roh_verlauf = _liste(daten.get('verlauf', []), 'verlauf', MAX_VERLAUF)
    for i, roh in enumerate(roh_verlauf):
        pfad = f'verlauf[{i}].'
        roh = _objekt(roh, pfad[:-1])
        nummer = _ganzzahl(_feld(roh, 'schritt', pfad), pfad + 'schritt', 1, MAX_SCHRITT)
        if nummer >= schritt:
            raise VertragsFehler(pfad + 'schritt', 'muss vor dem aktuellen Schritt liegen')
        if verlauf and nummer <= verlauf[-1].schritt:
            raise VertragsFehler(pfad + 'schritt', 'aufsteigend erwartet')
        art = _feld(roh, 'art', pfad)
        if art == 'fahre':
            raum_id = _kennung(_feld(roh, 'raum_id', pfad), pfad + 'raum_id')
            ergebnis = _feld(roh, 'ergebnis', pfad)
            if ergebnis not in ERGEBNISSE:
                raise VertragsFehler(pfad + 'ergebnis', 'eines von ' + ', '.join(ERGEBNISSE))
            meldung = _text(roh.get('meldung', ''), pfad + 'meldung', MAX_MELDUNG_ZEICHEN)
            verlauf.append(Schritt(nummer, 'fahre', raum_id=raum_id, ergebnis=ergebnis,
                                   meldung=meldung))
        elif art == 'frage':
            frage = _text(_feld(roh, 'frage', pfad), pfad + 'frage', MAX_TEXT_ZEICHEN,
                          darf_leer=False)
            antwort = _text(_feld(roh, 'antwort', pfad), pfad + 'antwort',
                            MAX_AUFTRAG_ZEICHEN)
            verlauf.append(Schritt(nummer, 'frage', frage=frage, antwort=antwort))
        else:
            raise VertragsFehler(pfad + 'art', 'fahre oder frage erwartet')

    return Anfrage(auftrag_id, schritt, auftrag, tuple(raeume),
                   Standort(standort_id, bestaetigt), tuple(verlauf))


def anfrage_aus_bytes(roh: bytes) -> Anfrage:
    if len(roh) > MAX_ANFRAGE_BYTES:
        raise VertragsFehler('anfrage', f'größer als {MAX_ANFRAGE_BYTES} Bytes')
    try:
        daten = json.loads(roh.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        raise VertragsFehler('anfrage', 'kein gültiges JSON in UTF-8') from None
    return anfrage_lesen(daten)


# ------------------------------------------------------- Antwort des Modells

def kurz_id(index: int) -> str:
    """Kennung, unter der das Modell einen Raum sieht: R1, R2, …

    Das Modell sieht nie die IDs der App. Kurze, gleichförmige Kennungen
    lassen sich nicht verwechseln und verraten nichts über die App.
    """
    return f'R{index + 1}'


def kurz_zu_raum(anfrage: Anfrage) -> Dict[str, str]:
    return {kurz_id(i): raum.id for i, raum in enumerate(anfrage.raeume)}


def antwort_schema(anfrage: Anfrage) -> dict:
    """JSON-Schema der Modellantwort; ``raum`` ist auf die Liste beschränkt.

    ``raum`` ist leer, wenn ``art`` nicht ``fahre`` ist.
    """
    return {
        'type': 'object',
        'properties': {
            'art': {'type': 'string', 'enum': list(ARTEN)},
            'raum': {'type': 'string',
                     'enum': [kurz_id(i) for i in range(len(anfrage.raeume))] + ['']},
            'text': {'type': 'string'},
        },
        'required': ['art', 'raum', 'text'],
        'additionalProperties': False,
    }


def _json_aus_text(text: str):
    """JSON aus der Antwort lesen; ein Rahmen aus ```json … ``` wird geduldet."""
    rein = text.strip()
    if rein.startswith('```'):
        rein = rein.strip('`').strip()
        if rein.lower().startswith('json'):
            rein = rein[4:]
    return json.loads(rein)


def mit_raumnamen(text: str, anfrage: Anfrage) -> str:
    """Kennungen im Text des Modells durch die Raumnamen ersetzen.

    „Er steht schon in R2 (Küche)“ wird „Er steht schon in „Küche““: Die
    Kennungen kennt nur das Modell, in der App sagen sie nichts.
    """
    namen = {kurz_id(i): raum.name for i, raum in enumerate(anfrage.raeume)}
    text = re.sub(r'\bR\d+\b', lambda m: f'„{namen[m[0]]}“' if m[0] in namen else m[0], text)
    for name in namen.values():
        text = text.replace(f'„{name}“ ({name})', f'„{name}“').replace(f'{name} („{name}“)', name)
    return text


def modellantwort_pruefen(text: Optional[str], anfrage: Anfrage,
                          max_fragen: int = STANDARD_MAX_FRAGEN) -> Entscheidung:
    """Antworttext des Modells prüfen. Wirft ``VertragsFehler`` mit dem Grund.

    Geprüft wird, was das Modell nicht falsch machen darf, gleich was es
    begründet: nur Räume der Liste, nicht dorthin, wo Amadeus bestätigt
    steht, kein dritter Versuch auf ein zweimal gescheitertes Ziel, nicht
    mehr Rückfragen als erlaubt.
    """
    if not isinstance(text, str) or not text.strip():
        raise VertragsFehler('modell', 'leere Antwort')
    try:
        daten = _json_aus_text(text)
    except ValueError:
        raise VertragsFehler('modell', 'kein JSON') from None
    if not isinstance(daten, dict):
        raise VertragsFehler('modell', 'kein Objekt')
    art = daten.get('art')
    if art not in ARTEN:
        raise VertragsFehler('modell.art', 'unbekannte Art')
    text_roh = daten.get('text', '')
    inhalt = (saeubern(mit_raumnamen(text_roh, anfrage), MAX_TEXT_ZEICHEN)
              if isinstance(text_roh, str) else '')
    kurz = daten.get('raum', '')
    if not isinstance(kurz, str):
        raise VertragsFehler('modell.raum', 'Text erwartet')

    if art == 'fahre':
        raum_id = kurz_zu_raum(anfrage).get(kurz.strip())
        if raum_id is None:
            raise VertragsFehler('modell.raum', 'nicht in der Liste')
        if anfrage.standort.bestaetigt and anfrage.standort.raum_id == raum_id:
            raise VertragsFehler('modell.raum', 'Amadeus steht schon dort')
        if anfrage.fehlversuche(raum_id) >= MAX_FEHLVERSUCHE_JE_RAUM:
            raise VertragsFehler('modell.raum',
                                 f'Fahrt dorthin ist schon {MAX_FEHLVERSUCHE_JE_RAUM}-mal '
                                 'gescheitert')
        return Entscheidung('fahre', inhalt or 'Vorschlag der KI', raum_id=raum_id)
    if art == 'frage':
        if not inhalt:
            raise VertragsFehler('modell.text', 'Rückfrage ohne Text')
        if anfrage.fragen() >= max_fragen:
            raise VertragsFehler('modell.art', f'schon {max_fragen} Rückfragen gestellt')
        return Entscheidung('frage', inhalt)
    if art == 'fertig':
        return Entscheidung('fertig', inhalt or 'Auftrag erledigt.')
    return Entscheidung('geht_nicht', inhalt or 'Das kann Amadeus nicht.')


def raum_namen(anfrage: Anfrage) -> Sequence[str]:
    return [raum.name for raum in anfrage.raeume]

"""Namensprobe: Ist der vorgeschlagene Raum im Auftrag wirklich genannt?

Räume beschriftet ein Mensch, die KI rät nicht (KONZEPT 10, Entscheidung vom
25.12.2026). Ein Sprachmodell rät trotzdem: Zu „Fahr ins Gästezimmer“ schlug
``qwen3.5:9b`` das „Gäste-WC“ vor, „da dies der Raum für Gäste ist“. Deshalb
vergleicht hier fester Code die Worte des Auftrags mit den Namen, die ein
Mensch vergeben hat. Passt der Name nicht, wird aus dem Vorschlag eine
Rückfrage (``zur_wahl``, ``rueckfrage``). Auch die Antwort darauf braucht
keine KI (``bestaetigt``): Auf „Meinst du „Gäste-WC“?“ und „ja“ lehnten zwei
Modelle in 2 von 4 Fällen trotzdem ab. Von sich aus wählt die Probe nie einen
Raum.

Als genannt gilt ein Raum, wenn

- alle Worte seines Namens im Auftrag oder in einer Antwort stehen, oder
- ein Teil davon, den kein anderer Raum trägt („WC“ für „Gäste-WC“, „Mias
  Zimmer“ für „Kinderzimmer Mia“), oder
- der Auftrag alle Räume meint („einmal in jeden Raum“), oder
- eine Rückfrage ihn beim Namen nannte und die Antwort weder Nein sagt noch
  selbst einen Raum nennt („ja“, „genau“).

Kleine Tippfehler, „ue“ für „ü“ und „Badezimmer“ für „Bad“ sind erlaubt.
Zahlen müssen stimmen: „Büro 3“ ist weder „Büro 1“ noch „Büro 2“.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, FrozenSet, List, Optional, Sequence, Tuple

from .vertrag import MAX_TEXT_ZEICHEN, Anfrage, Raum

_ALLE_RAEUME = re.compile(
    r'\b(alle[nr]?|jede[nmrs]?|saemtliche[nr]?|ganze[nr]?|every|each|all|all the)'
    r' (raum|raeumen?|zimmern?|rooms?|wohnung|haus)\b|\bueberall\b')
_RAUM_ENDUNG = re.compile(r'^(.{3,})(?:zimmer|raum)$')
_NEIN = {'nein', 'ne', 'nee', 'noe', 'no', 'nicht', 'falsch'}
_JA = {'ja', 'jo', 'jap', 'jep', 'jup', 'jau', 'jawohl', 'genau', 'richtig', 'stimmt',
       'korrekt', 'yes', 'ok', 'okay', 'klar'}
_EINER = 'Meinst du {}?'
_MEHRERE = 'Welchen Raum meinst du: {}?'


def worte(text: str) -> List[str]:
    """Kleingeschriebene Worte und Zahlen, Umlaute als ae/oe/ue."""
    text = unicodedata.normalize('NFKC', text).casefold()
    for umlaut, ersatz in (('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue')):
        text = text.replace(umlaut, ersatz)
    return re.findall(r'[^\W_]+', text)


def abstand(a: str, b: str) -> int:
    """Tippfehler zwischen zwei Worten: ersetzt, ausgelassen, zu viel, vertauscht."""
    vorvorige: List[int] = []
    vorige = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        zeile = [i]
        for j, y in enumerate(b, 1):
            wert = min(vorige[j] + 1, zeile[j - 1] + 1, vorige[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                wert = min(wert, vorvorige[j - 2] + 1)
            zeile.append(wert)
        vorvorige, vorige = vorige, zeile
    return vorige[-1]


def _selber_raum(a: str, b: str) -> bool:
    """„Badezimmer“ und „Bad“, „Schlafraum“ und „Schlafzimmer“ meinen dasselbe."""
    treffer = [_RAUM_ENDUNG.match(wort) for wort in (a, b)]
    if not any(treffer):
        return False
    stamm = [t.group(1) if t else wort for t, wort in zip(treffer, (a, b))]
    # Fugenlaut: Bad-e-zimmer, Küche-n-raum, Arbeit-s-zimmer
    return re.sub('[ens]$', '', stamm[0]) == re.sub('[ens]$', '', stamm[1])


def gleich(gesagt: str, im_namen: str, name_ist_ein_wort: bool) -> bool:
    """Meint ``gesagt`` dieses Wort des Raumnamens?"""
    if gesagt == im_namen:
        return True
    if any(z.isdigit() for z in gesagt + im_namen):
        return False
    laenge = max(len(gesagt), len(im_namen))
    erlaubt = 0 if laenge <= 3 else 1 if laenge <= 7 else 2
    if abstand(gesagt, im_namen) <= erlaubt:
        return True
    # Nur bei Namen aus einem Wort: Sonst träfe „Gästezimmer“ das „Gäste-WC“.
    return name_ist_ein_wort and _selber_raum(gesagt, im_namen)


def _fundstellen(text: List[str], name: str) -> Tuple[FrozenSet[int], bool]:
    """Stellen im Text, die Worte des Namens treffen, und ob alle vorkommen."""
    teile = worte(name)
    je_teil = [{i for i, wort in enumerate(text) if gleich(wort, teil, len(teile) == 1)}
               for teil in teile]
    return frozenset().union(*je_teil), bool(je_teil) and all(je_teil)


def _zusammenhaengend(text: List[str], name: str) -> FrozenSet[int]:
    """Stellen, an denen der ganze Name am Stück steht."""
    teile = worte(name)
    stellen = set()
    for anfang in range(len(text) - len(teile) + 1):
        if all(gleich(text[anfang + i], teil, len(teile) == 1) for i, teil in enumerate(teile)):
            stellen.update(range(anfang, anfang + len(teile)))
    return frozenset(stellen)


def _nennt(text: List[str], raeume: Sequence[Raum]) -> List[Raum]:
    """Räume, die der Text beim ganzen Namen nennt; ohne solche: mit einem Teil."""
    funde = [(r, *_fundstellen(text, r.name)) for r in raeume]
    ganz = [(r, stellen) for r, stellen, alle in funde if alle]
    # „Büro“ steckt in „Büro 2“ und zählt dort nicht für sich.
    genannt = [r for r, stellen in ganz if not any(stellen < andere for _, andere in ganz)]
    return genannt or [r for r, stellen, _ in funde if stellen]


def zur_wahl(anfrage: Anfrage, raum_id: str) -> Optional[List[Raum]]:
    """``None``: Der Raum ist genannt. Sonst die Räume, nach denen zu fragen ist.

    Eine leere Liste heißt: Nach diesem Raum wurde schon gefragt, die Antwort
    war Nein.
    """
    raum = anfrage.raum(raum_id)
    beantwortet = [s for s in anfrage.verlauf if s.art == 'frage' and s.antwort]
    text = worte(' '.join([anfrage.auftrag] + [s.antwort for s in beantwortet]))
    if _ALLE_RAEUME.search(' '.join(text)):
        return None
    verneint = False
    for s in beantwortet:
        antwort = worte(s.antwort)
        gefragt = [r for r in anfrage.raeume if _zusammenhaengend(worte(s.frage), r.name)]
        if not antwort or raum not in gefragt:
            continue
        verneint = antwort[0] in _NEIN
        # „Oben oder unten?“ – „unten“: Nennt die Antwort selbst einen Raum,
        # gilt sie und nicht, was in der Frage zur Wahl stand. Und „ja“ wählt
        # unter zweien keinen aus.
        offen = _nennt(antwort, anfrage.raeume) or (len(gefragt) > 1 and set(antwort) <= _JA)
        if not verneint and not offen:
            return None

    funde: Dict[str, Tuple[FrozenSet[int], bool]] = {
        r.id: _fundstellen(text, r.name) for r in anfrage.raeume}
    stellen, ganz = funde[raum_id]
    if stellen and ganz:
        # „Büro“ steckt auch in „Büro 2“. Genannt ist es nur, wenn es
        # irgendwo für sich steht.
        laenger = [r for r in anfrage.raeume if len(worte(r.name)) > len(worte(raum.name))
                   and stellen & _zusammenhaengend(text, r.name)]
        verdeckt = frozenset().union(*(_zusammenhaengend(text, r.name) for r in laenger))
        return laenger if stellen <= verdeckt else None
    if stellen:
        # Zum Teil genannt: Wer trägt dasselbe Wort noch?
        andere = [r for r in anfrage.raeume if r.id != raum_id and stellen <= funde[r.id][0]]
        if not andere:
            return None
        genau = [r for r in andere if funde[r.id][1]]
        return genau or [r for r in anfrage.raeume if r is raum or r in andere]
    if verneint:
        return []
    # Gar nicht genannt: Steht ein anderer Raum da, ganz oder zum Teil, ist
    # wohl der gemeint; nicht aber einer, in dem Amadeus schon war.
    war_schon = {s.raum_id for s in anfrage.verlauf if s.art == 'fahre'}
    war_schon.add(anfrage.standort.raum_id)
    andere = [r for r in anfrage.raeume if r.id not in war_schon]
    return ([r for r in andere if funde[r.id][1]]
            or [r for r in andere if funde[r.id][0]] or [raum])


def rueckfrage(raeume: List[Raum], vorschlag_id: str) -> str:
    """Der Text der Rückfrage. Er nennt die Räume beim Namen (siehe ``zur_wahl``)."""
    if len(raeume) == 1:
        frage = _EINER.format(f'„{raeume[0].name}“')
        if raeume[0].id == vorschlag_id:
            frage += ' Dieser Name steht nicht in deinem Auftrag.'
        return frage
    frage = 'Welchen Raum meinst du?'
    namen: List[str] = []
    for raum in raeume:
        namen.append(f'„{raum.name}“')
        laenger = _MEHRERE.format(' oder '.join(namen))
        if len(laenger) > MAX_TEXT_ZEICHEN:
            break
        frage = laenger
    return frage


def bestaetigt(anfrage: Anfrage) -> Optional[Raum]:
    """Der Raum, den die letzte Antwort eindeutig wählt; sonst ``None``.

    Nur direkt nach einer Rückfrage in der Form von ``rueckfrage``: Die
    Antwort nennt genau einen der angebotenen Räume („unten“, „das von Mia“,
    „Büro 2“) oder sagt Ja zu dem einen, nach dem gefragt war.
    """
    letzter = anfrage.verlauf[-1] if anfrage.verlauf else None
    if letzter is None or letzter.art != 'frage':
        return None
    antwort = worte(letzter.antwort)
    if not antwort or _NEIN & set(antwort):
        return None
    angeboten: List[Raum] = []
    for form in (_EINER, _MEHRERE):
        anfang, ende = form.split('{}')
        if letzter.frage.startswith(anfang):
            namen = letzter.frage[len(anfang):].partition(ende)[0].split(' oder ')
            angeboten = [r for r in anfrage.raeume if f'„{r.name}“' in namen]
    genannt = _nennt(antwort, anfrage.raeume)
    if not genannt and len(angeboten) == 1 and antwort[0] in _JA:
        return angeboten[0]
    return genannt[0] if len(genannt) == 1 and genannt[0] in angeboten else None

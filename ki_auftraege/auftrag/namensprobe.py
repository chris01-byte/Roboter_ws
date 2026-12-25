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
  Zimmer“ für „Kinderzimmer Mia“) und dem kein Zusatz widerspricht („roter
  Salon“ ist nicht „Blauer Salon“, „Bad im Keller“ nicht „Bad DG“), oder
- der Auftrag alle Räume meint („einmal in jeden Raum“), oder
- eine Rückfrage ihn beim Namen nannte und die Antwort weder Nein sagt noch
  selbst einen Raum nennt („ja“, „genau“).

Beugung, Zusammenschreibung, kleine Tippfehler, „ue“ für „ü“, „zweites“ für
„2“ und „Klo“ für „WC“ sind erlaubt. Im Zweifel wird gefragt: Eine Rückfrage
zu viel kostet ein „ja“.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Dict, FrozenSet, List, NamedTuple, Optional, Sequence, Set, Tuple

from .vertrag import MAX_TEXT_ZEICHEN, Anfrage, Raum

_EINER = 'Meinst du {}?'
_MEHRERE = 'Welchen Raum meinst du: {}?'
_NEIN = {'nein', 'ne', 'nee', 'noe', 'no', 'nicht', 'falsch'}
_JA = {'ja', 'jo', 'jap', 'jep', 'jup', 'jau', 'jawohl', 'genau', 'richtig', 'stimmt',
       'korrekt', 'yes', 'ok', 'okay', 'klar'}
_ALLE_RAEUME = re.compile(
    r'\b(alle[nr]?|jede[nmrs]?|saemtliche[nr]?|ganze[nr]?|every|each|all)'
    r' (raum|raeumen?|zimmern?|rooms?|wohnung|haus)\b|\bueberall\b')
_ALLE = {'alle', 'allen', 'beide', 'beiden', 'jede', 'jeden', 'jeder', 'jedes'}

# Gleichbedeutendes; damit rät die Probe nicht.
_WORTSCHATZ = {
    'toilette': 'wc', 'klo': 'wc', 'badezimmer': 'bad', 'hauswirtschaftsraum': 'hwr',
    'erdgeschoss': 'eg', 'obergeschoss': 'og', 'dachgeschoss': 'dg', 'untergeschoss': 'ug',
    'kellergeschoss': 'kg', 'vorn': 'vorne', 'eins': '1', 'zwei': '2', 'zwo': '2', 'drei': '3',
    'vier': '4', 'fuenf': '5', 'sechs': '6', 'sieben': '7', 'acht': '8', 'neun': '9'}
for _wort, _stamm in {'1': 'erst', '2': 'zweit', '3': 'dritt', '4': 'viert', '5': 'fuenft',
                      'oben': 'ober', 'unten': 'unter', 'hinten': 'hinter',
                      'vorne': 'vorder'}.items():
    _WORTSCHATZ.update({_stamm + _endung: _wort for _endung in ('e', 'en', 'er', 'es', 'em')})
# Sagt nur, welcher von mehreren gemeint ist, und nennt allein keinen Raum.
_LAGE = {'oben', 'unten', 'vorne', 'hinten', 'links', 'rechts', 'eg', 'og', 'dg', 'ug', 'kg'}

_ARTIKEL = re.compile(r'(?:de[rnms]?|die|das|ein(?:e[nmrs]?)?|ne[nmr]|nummer|nr'
                      r'|(?:mein|dein|sein|ihr|unser|euer|eur)(?:e[nmrs]?)?)$')
_BEZUG = {'neben', 'gegenueber', 'hinter'}   # „neben der Küche“ ist nicht die Küche
_ZUSATZ = {'im', 'in', 'am', 'an', 'auf', 'von', 'vom', 'beim', 'mit', 'unter', 'ueber'}
_DAVOR = _BEZUG | _ZUSATZ | {'ins', 'zu', 'zum', 'zur', 'nach', 'aufs', 'ans', 'bei', 'durch',
                             'bis', 'vor', 'aus', 'fuer'}
# Kein Zusatz zum Raum: „ab ins Büro mit dir“, „am besten“
_HARMLOS = {'mir', 'dir', 'uns', 'euch', 'ihm', 'ihnen', 'mich', 'dich', 'da', 'dort', 'hier',
            'ende', 'schluss', 'moment', 'besten', 'amadeus'}

_KOPF = 'zimmer|raum|kammer|keller|kueche|stube|garten|bad|buero|flur|wc'
_RAUMWORT = re.compile(rf'(.*?)({_KOPF})$')
_ZIMMER = re.compile(r'(.*?)(?:zimmer|raum|buero|stube)$')
# „Wohn-/Esszimmer“ heißt Wohnzimmer und Esszimmer.
_VERKUERZT = re.compile(rf'([^\W_]+)-\s*(?:/|&|\+|und\b)\s*\^?([^\W_]*?)({_KOPF})\b')


# ------------------------------------------------------------------ Worte

def _zerlegen(text: str) -> List[Tuple[str, bool]]:
    """Worte und Zahlen, dazu: Gehört es als Name oder Zusatz zum Wort davor?

    So ist es bei „Zimmer Lena“ und „Gäste-WC“, nicht bei „Zimmer, Lena“ und
    „ins Zimmer bitte“. Kleingeschriebenes lässt sich so nicht erkennen.
    """
    text = ' '.join(unicodedata.normalize('NFKC', text).split())
    text = re.sub(r'(?<=\w )(?=[A-ZÄÖÜ][a-zäöüß])|(?<=\w[-/])(?=\w)', '^', text).casefold()
    for umlaut, ersatz in (('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue')):
        text = text.replace(umlaut, ersatz)
    text = _VERKUERZT.sub(r'\1\3 \2\3', text)
    text = re.sub(r'([^\W\d_]{3})(klo|toilette|wc)\b', r'\1 ^\2', text)   # „Gästeklo“
    return [(_WORTSCHATZ.get(wort, wort), bool(gehoert_dazu))
            for gehoert_dazu, wort in re.findall(r'(\^?)(\d+|[^\W\d_]+)', text)]


def worte(text: str) -> List[str]:
    """Kleingeschriebene Worte und Zahlen, Gleichbedeutendes gleich geschrieben."""
    return [wort for wort, _ in _zerlegen(text)]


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


@lru_cache(maxsize=4096)
def _form(wort: str) -> str:
    """Ohne Beugung, Umlaut, Dehnungs-h und Doppelbuchstaben („Emils“, „kuche“)."""
    wort = re.sub(r'(?<=...)s$', '', wort)
    # Drei Buchstaben sind zu wenig für einen Stamm: „roten“ ist „roter“, aber
    # „baden“ nicht „Bad“.
    wort = re.sub(r'^(...)e[nrm]?$', r'\1+', wort)
    wort = re.sub(r'(?<=....)(?:e[nrm]?|n)$', '', wort)
    wort = re.sub(r'(?<![aeiou])([aou])e', r'\1', wort).replace('c', 'k')
    return re.sub(r'(.)\1', r'\1', re.sub(r'(?<=[aeiou])h(?![aeiou])', '', wort))


@lru_cache(maxsize=4096)
def gleich(gesagt: str, im_namen: str) -> bool:
    """Meint ``gesagt`` dieses Wort des Raumnamens?

    Kurze Worte müssen stimmen: „eben“ ist nicht „oben“, „Jana“ nicht „Jan“.
    """
    if gesagt == im_namen:
        return True
    if gesagt.isdigit() or im_namen.isdigit():
        return False
    if _form(gesagt) == _form(im_namen):
        return True
    a, b, laenge = gesagt, im_namen, min(len(gesagt), len(im_namen))
    teile = [_RAUMWORT.match(w) for w in (a, b)]
    if all(teile):
        # „Speisezimmer“ ist nicht „Speisekammer“, „Lesezimmer“ nicht „Esszimmer“.
        if teile[0].group(2) != teile[1].group(2):
            return False
        a, b = (t.group(1) for t in teile)
        laenge = min(len(a), len(b)) + 1
    if laenge < 4 or a[:1] != b[:1]:
        return False
    fehler = abstand(a, b)
    if laenge == 4:
        return fehler == 1 and sorted(a) == sorted(b)   # nur vertauscht: „Flru“
    if laenge == 5:
        return fehler == 1 and (len(a) != len(b) or sorted(a) == sorted(b))
    return fehler <= (1 if laenge < 9 else 2)


@lru_cache(maxsize=4096)
def _verbunden(a: str, b: str, wort: str) -> bool:
    """Ergeben ``a`` und ``b`` zusammengeschrieben ``wort``?"""
    if len(wort) < 6 or len(a) + len(b) > len(wort) + 2:
        return False
    return _form(wort) in {_form(x + fuge + y) for x, y in ((a, b), (b, a)) for fuge in ('', 's')}


def _selber_raum(gesagt: str, name: str) -> bool:
    """„Schlafraum“ meint „Schlafzimmer“, „Gästezimmer“ den Raum „Gäste“.

    Nur für Namen aus einem Wort: Sonst träfe „Gästezimmer“ das „Gäste-WC“. Und
    nicht umgekehrt: „Wir essen gleich“ nennt kein „Esszimmer“.
    """
    treffer = [re.match(r'(...+)(?:zimmer|raum)$', w) for w in (gesagt, name)]
    a, b = (t.group(1) if t else w for t, w in zip(treffer, (gesagt, name)))
    return bool(treffer[0]) and _form(a) == _form(b)


class Wort(NamedTuple):
    wort: str
    davor: str         # Verhältniswort direkt davor („ins“), sonst leer
    dazu: bool         # gehört zum Wort davor („Zimmer Lena“, „Gäste-WC“)
    aus_antwort: bool  # aus der Antwort auf eine Rückfrage


def _lesen(text: str, aus_antwort: bool = False) -> List[Wort]:
    """Die Worte ohne Artikel; ein Verhältniswort hängt am Wort danach."""
    gelesen, davor = [], ''
    for wort, dazu in _zerlegen(text):
        if wort in _DAVOR:
            davor = wort
        elif _ARTIKEL.match(wort):
            if davor in ('in', 'an', 'auf') and wort in ('die', 'den', 'das'):
                davor = 'ins'   # wohin, nicht wo: „in die Küche“
        else:
            gelesen.append(Wort(wort, davor, dazu and not davor, aus_antwort))
            davor = ''
    return gelesen


# --------------------------------------------------------- Namen im Text

class Fund(NamedTuple):
    """Wo ein Raumname im Text vorkommt."""
    stellen: FrozenSet[int]               # Worte, die zum Namen passen
    ganz: bool                            # jedes Wort des Namens kommt vor
    am_stueck: FrozenSet[FrozenSet[int]]  # Stellen, an denen er ganz am Stück steht
    endung: FrozenSet[int]                # „Keller“, wenn der Name „Waschkeller“ ist


def _namensworte(name: str) -> List[str]:
    return [w.wort for w in _lesen(name)] or worte(name)


def _suchen(text: List[Wort], raeume: Sequence[Raum]) -> Dict[str, Fund]:
    namen = {r.id: _namensworte(r.name) for r in raeume}
    bekannt = {w for name in namen.values() for w in name}
    return {raum_id: _fund(text, name, bekannt) for raum_id, name in namen.items()}


def _fund(text: List[Wort], name: List[str], bekannt: Set[str]) -> Fund:
    # Je Wort des Namens: die Stellen, die es ausdrücken
    je_wort: List[List[FrozenSet[int]]] = [[] for _ in name]
    brauchbar = [i for i, w in enumerate(text) if w.davor not in _BEZUG]
    for i in brauchbar:
        wort = text[i].wort
        for k, teil in enumerate(name):
            # Was genau so heißt wie ein Raum, ist kein Tippfehler für einen anderen.
            if wort == teil or wort not in bekannt and (
                    gleich(wort, teil) or len(name) == 1 and _selber_raum(wort, teil)):
                je_wort[k].append(frozenset([i]))
            # „Wasch Küche“, „Schlafzimmer der Eltern“
            if i + 1 in brauchbar and _verbunden(wort, text[i + 1].wort, teil):
                je_wort[k].append(frozenset([i, i + 1]))
            # Umgekehrt: „Gästebad“ für „Gäste Bad“
            if k + 1 < len(name) and _verbunden(teil, name[k + 1], wort):
                je_wort[k].append(frozenset([i]))
                je_wort[k + 1].append(frozenset([i]))
    for k, teil in enumerate(name):
        if teil.isdigit() and len(name) > 1:
            # Die Zahl muss beim Namen stehen: „als erstes ins Büro“ ist nicht „Büro 1“.
            andere = {i for m, s in enumerate(je_wort) if m != k for i in frozenset().union(*s)}
            je_wort[k] = [s for s in je_wort[k] for i in s if text[i].aus_antwort
                          or i - 1 in andere and not text[i].davor
                          or i + 1 in andere and not text[i + 1].davor]
    stellen = frozenset().union(*(s for je in je_wort for s in je))
    ganz = bool(name) and all(je_wort)
    if not ganz and all((text[i].wort in _LAGE or text[i].wort.isdigit())
                        and not text[i].aus_antwort for i in stellen):
        stellen = frozenset()
    am_stueck = set()
    for von in range(len(text)) if ganz else ():
        for bis in range(von + 1, min(len(text), von + len(name) + 1) + 1):
            fenster = frozenset(range(von, bis))
            darin = [next((s for s in je if s <= fenster), None) for je in je_wort]
            if all(darin) and frozenset().union(*darin) == fenster:
                am_stueck.add(fenster)
    endung = frozenset(i for i in brauchbar if any(_ist_endung(text[i].wort, w) for w in name))
    return Fund(stellen, ganz, frozenset(am_stueck), endung)


def _ist_endung(wort: str, im_namen: str) -> bool:
    return (im_namen.endswith(wort) and len(im_namen) > len(wort) + 2
            and (len(wort) > 3 or wort in _KOPF.split('|')) and wort not in ('zimmer', 'raum'))


def _zusatz_dagegen(text: List[Wort], stellen: FrozenSet[int], i: int) -> bool:
    """Hat das Wort einen Zusatz, den der Raumname nicht kennt?

    „in den roten Salon“, „in Toms Kinderzimmer“, „Bad im Keller“, „Büro 3“,
    „Zimmer Lena“.
    """
    def ist_zusatz(j: int) -> bool:
        wort = text[j].wort
        # „ins Zimmer Mia“, „in Kims Büro“: sagt nur „Raum“.
        nur_raum = _ZIMMER.match(wort) and not _RAUMWORT.match(text[i].wort)
        return j not in stellen and wort not in _HARMLOS and not nur_raum

    if i and ist_zusatz(i - 1) and text[i - 1].davor and not text[i].davor:
        return True
    if i + 1 < len(text) and ist_zusatz(i + 1):
        danach = text[i + 1]
        return (danach.dazu or danach.davor in _ZUSATZ
                or not danach.davor and (danach.wort in _LAGE or danach.wort.isdigit()))
    return False


def _nennt(text: List[Wort], raeume: Sequence[Raum]) -> List[Raum]:
    """Räume, die der Text beim ganzen Namen nennt; ohne solche: mit einem Teil."""
    funde = _suchen(text, raeume)
    ganz = [r for r in raeume if funde[r.id].ganz]
    # „Büro“ steckt in „Büro 2“ und zählt dort nicht für sich.
    genannt = [r for r in ganz
               if not any(funde[r.id].stellen < funde[a.id].stellen for a in ganz)]
    return genannt or [r for r in raeume if funde[r.id].stellen]


# -------------------------------------------------- Vorschlag und Rückfrage

def zur_wahl(anfrage: Anfrage, raum_id: str) -> Optional[List[Raum]]:
    """``None``: Der Raum ist genannt. Sonst die Räume, nach denen zu fragen ist.

    Eine leere Liste heißt: Nach diesem Raum wurde schon gefragt, die Antwort
    war Nein.
    """
    raum, raeume = anfrage.raum(raum_id), anfrage.raeume
    beantwortet = [s for s in anfrage.verlauf if s.art == 'frage' and s.antwort]
    gesagt = ' '.join([anfrage.auftrag] + [s.antwort for s in beantwortet])
    if _ALLE_RAEUME.search(' '.join(worte(gesagt))):
        return None
    verneint = False
    text = _lesen(anfrage.auftrag)
    for s in beantwortet:
        antwort = _lesen(s.antwort, aus_antwort=True)
        text += antwort
        in_der_frage = _suchen(_lesen(s.frage), raeume)
        gefragt = [r for r in raeume if in_der_frage[r.id].am_stueck]
        if not antwort or raum not in gefragt:
            continue
        verneint = antwort[0].wort in _NEIN
        # „Oben oder unten?“ – „unten“: Nennt die Antwort selbst einen Raum,
        # gilt sie und nicht, was in der Frage zur Wahl stand. Und „ja“ wählt
        # unter zweien keinen aus.
        offen = _nennt(antwort, raeume) or (
            len(gefragt) > 1 and all(w.wort in _JA for w in antwort))
        if not verneint and not offen:
            return None

    funde = _suchen(text, raeume)
    eigen = funde[raum_id]
    if eigen.ganz:
        # „Büro“ steckt auch in „Büro 2“. Genannt ist es nur, wenn es
        # irgendwo für sich steht.
        laenger = {hier: [r for r in raeume if any(hier < f for f in funde[r.id].am_stueck)]
                   for hier in eigen.am_stueck}
        if not laenger or not all(laenger.values()):
            return None
        return [r for r in raeume if any(r in andere for andere in laenger.values())]
    if eigen.stellen:
        # Zum Teil genannt: Wer trägt dasselbe Wort noch, auch als Endung?
        andere = [r for r in raeume if r is not raum
                  and eigen.stellen <= funde[r.id].stellen | funde[r.id].endung]
        if any(i and text[i - 1].wort in _ALLE for i in eigen.stellen):
            return None
        if not andere and not all(_zusatz_dagegen(text, eigen.stellen, i)
                                  for i in eigen.stellen):
            return None
        return ([r for r in andere if funde[r.id].ganz]
                or [r for r in raeume if r is raum or r in andere])
    if verneint:
        return []
    # Gar nicht genannt: Steht ein anderer Raum da, ganz, zum Teil oder als
    # Endung („Kammer“), ist wohl der gemeint; nicht aber einer, in dem
    # Amadeus schon war.
    war_schon = {s.raum_id for s in anfrage.verlauf if s.art == 'fahre'}
    war_schon.add(anfrage.standort.raum_id)
    neu = [r for r in raeume if r.id not in war_schon]
    return ([r for r in neu if funde[r.id].ganz] or [r for r in neu if funde[r.id].stellen]
            or [r for r in neu if funde[r.id].endung] or [raum])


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
    antwort = _lesen(letzter.antwort, aus_antwort=True)
    if not antwort or any(w.wort in _NEIN for w in antwort):
        return None
    angeboten: List[Raum] = []
    for form in (_EINER, _MEHRERE):
        anfang, ende = form.split('{}')
        if letzter.frage.startswith(anfang):
            namen = letzter.frage[len(anfang):].partition(ende)[0].split(' oder ')
            angeboten = [r for r in anfrage.raeume if f'„{r.name}“' in namen]
    genannt = _nennt(antwort, anfrage.raeume)
    if len(angeboten) == 1 and antwort[0].wort in _JA and (
            not genannt or angeboten[0] in genannt):
        return angeboten[0]
    return genannt[0] if len(genannt) == 1 and genannt[0] in angeboten else None

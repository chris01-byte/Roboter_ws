"""Namensprobe: Welcher Raum ist so beschriftet, wie der Nutzer ihn nennt?

Räume beschriftet ein Mensch, die KI rät nicht (KONZEPT 10, Entscheidung vom
25.12.2026). Ein Sprachmodell rät trotzdem: Zu „Fahr ins Gästezimmer“ schlug
``qwen3.5:9b`` das „Gäste-WC“ vor, „da dies der Raum für Gäste ist“. Deshalb
vergleicht hier fester Code die Worte des Nutzers mit den Namen, die ein
Mensch vergeben hat: ``zuordnen`` für einen Ort, ``genannt`` für den ganzen
Auftrag. Passt kein Name oder passen mehrere, wird gefragt. Auch die Antwort
darauf braucht keine KI (``gewaehlt``): Auf „Meinst du „Gäste-WC“?“ und „ja“
lehnten zwei Modelle in 2 von 4 Fällen trotzdem ab.

Ein Raum ist gemeint, wenn

- alle Worte seines Namens im Text stehen, oder
- ein Teil davon, den kein anderer Raum trägt („WC“ für „Gäste-WC“, „Mias
  Zimmer“ für „Kinderzimmer Mia“) und dem kein Zusatz widerspricht („roter
  Salon“ ist nicht „Blauer Salon“, „Bad im Keller“ nicht „Bad DG“), oder
- der Text mehrere meint („beide Kinderzimmer“, „einmal in jeden Raum“), oder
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

from .vertrag import MAX_TEXT_ZEICHEN, Anfrage, Raum, Schritt

_EINER = 'Meinst du {}?'
_MEHRERE = 'Welchen Raum meinst du: {}?'
_NEIN = {'nein', 'ne', 'nee', 'noe', 'no', 'falsch', 'quatsch', 'stopp', 'stop'}
_NICHT = {'nicht', 'nie', 'niemals', 'weder', 'kein', 'keine', 'keinen', 'keinem', 'keiner',
          'keins', 'keinesfalls'}
_JA = {'ja', 'jo', 'joa', 'jap', 'jep', 'jup', 'jau', 'jawohl', 'genau', 'exakt', 'richtig',
       'stimmt', 'korrekt', 'yes', 'ok', 'okay', 'klar', 'sicher', 'passt', 'gern', 'gerne',
       'natuerlich'}
# Sagt in einer Antwort nichts Neues: „na, dann bitte ins Bad“
_FUELLWORT = {'', 'bitte', 'danke', 'na', 'ach', 'also', 'mal', 'dann', 'doch', 'eben', 'halt',
              'lieber', 'ich', 'meine', 'meinte', 'fahr', 'fahre', 'geh', 'hin', 'dahin'}
_ALLE = {'alle', 'allen', 'beide', 'beiden', 'jede', 'jeden', 'jeder', 'jedes'}
_ALLE_RAEUME = re.compile(
    r'\b(?:(?:alle[nr]?|jede[nmrs]?|saemtliche[nr]?|ganze[nrs]?|every|each|all)'
    r'(?: andere[nr]?| uebrigen?| restlichen?)?'
    r' (?:raum|raeumen?|zimmern?|rooms?|wohnung|haus)|ueberall(?: hin)?)\b')
# „alle Räume außer dem Bad“, „alle anderen“, aber nicht „vergiss nicht das Bad“
_AUSNAHME = re.compile(r'\b(?:ausser|ohne|bis auf|nur|aber|kein\w*|(?<!vergiss )nicht'
                       r'|andere[nr]?|uebrigen?|restlichen?)\b')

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
# „neben der Küche“ ist nicht die Küche, „außer der Küche“ auch nicht.
_BEZUG = {'neben', 'gegenueber', 'hinter', 'ausser', 'ohne'}
_ZUSATZ = {'im', 'in', 'am', 'an', 'auf', 'von', 'vom', 'beim', 'mit', 'unter', 'ueber'}
_DAVOR = _BEZUG | _ZUSATZ | {'ins', 'zu', 'zum', 'zur', 'nach', 'aufs', 'ans', 'bei', 'durch',
                             'bis', 'vor', 'aus', 'fuer'}
# Kein Zusatz zum Raum: „ab ins Büro mit dir“, „am besten“
_HARMLOS = {'mir', 'dir', 'uns', 'euch', 'ihm', 'ihnen', 'mich', 'dich', 'da', 'dort', 'hier',
            'ende', 'schluss', 'moment', 'besten', 'amadeus'}

# In einem Ort: „Raum vor der Küche“, „Zimmer links vom Bad“
_RELATIV = re.compile(r'\b(?:neben|gegenueber|hinter|vor|vorm|ueber|unter|zwischen'
                      r'|(?:links|rechts) (?:von|vom|neben)) \w')

_KOPF = 'zimmer|raum|kammer|keller|kueche|stube|garten|bad|buero|flur|wc'
_RAUMWORT = re.compile(rf'(.*?)({_KOPF})$')
_ZIMMER = re.compile(r'(.*?)(?:zimmer|raum|buero|stube)$')
# „Wohn-/Esszimmer“ heißt Wohnzimmer und Esszimmer.
_VERKUERZT = re.compile(rf'([^\W_]+)-\s*(?:/|&|\+|und\b)\s*\^?([^\W_]*?)({_KOPF})\b')


# ------------------------------------------------------------------ Worte

def _zerlegen(text: str) -> List[Tuple[str, bool]]:
    """Worte und Zahlen, dazu: Gehört es als Name oder Zusatz zum Wort davor?

    So ist es bei „Zimmer Lena“ und „Gäste-WC“, nicht bei „Zimmer, Lena“ und
    „ins Zimmer bitte“. Kleingeschriebenes lässt sich so nicht erkennen. Ein
    Satzzeichen wird zum leeren Wort: Es trennt, was nicht zusammengehört.
    """
    text = ' '.join(unicodedata.normalize('NFKC', text).split())
    text = re.sub(r'(?<=\w )(?=[A-ZÄÖÜ][a-zäöüß])|(?<=\w[-/])(?=\w)', '^', text).casefold()
    for umlaut, ersatz in (('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue')):
        text = text.replace(umlaut, ersatz)
    text = _VERKUERZT.sub(r'\1\3 \2\3', text)
    text = re.sub(r'([^\W\d_]{3})(klo|toilette|wc)\b', r'\1 ^\2', text)   # „Gästeklo“
    return [(_WORTSCHATZ.get(wort, wort), bool(gehoert_dazu))
            for gehoert_dazu, wort in (
                (m[1], '' if m[2] in ',;.!?' else m[2])
                for m in re.finditer(r'(\^?)(\d+|[^\W\d_]+|[,;!?]|(?<!\d)\.)', text))]


def worte(text: str) -> List[str]:
    """Kleingeschriebene Worte und Zahlen, Gleichbedeutendes gleich geschrieben."""
    return [wort for wort, _ in _zerlegen(text) if wort]


def verneint(text: str) -> bool:
    """„Ich kann nichts holen.“"""
    return bool((_NICHT | {'nichts'}) & set(worte(text)))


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
            davor = davor if davor in _BEZUG else wort   # „außer in der Küche“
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
    return [w.wort for w in _lesen(name) if w.wort] or worte(name)


def _suchen(text: List[Wort], raeume: Sequence[Raum]) -> Dict[str, Fund]:
    namen = {r.id: _namensworte(r.name) for r in raeume}
    bekannt = {w for name in namen.values() for w in name}
    return {raum_id: _fund(text, name, bekannt) for raum_id, name in namen.items()}


def _fund(text: List[Wort], name: List[str], bekannt: Set[str]) -> Fund:
    # Je Wort des Namens: die Stellen, die es ausdrücken
    je_wort: List[List[FrozenSet[int]]] = [[] for _ in name]
    brauchbar = [i for i, w in enumerate(text) if w.wort and w.davor not in _BEZUG]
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
        return bool(wort) and j not in stellen and wort not in _HARMLOS and not nur_raum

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


def _von_mehreren(text: List[Wort], fund: Fund) -> bool:
    """„beide Kinderzimmer“, „alle Büros“"""
    return any(i and text[i - 1].wort in _ALLE for i in fund.stellen)


def _gemeint(text: List[Wort], raeume: Sequence[Raum]) -> List[Raum]:
    """Räume, die der Text eindeutig nennt."""
    funde = _suchen(text, raeume)

    def ist_gemeint(raum: Raum) -> bool:
        eigen, andere = funde[raum.id], [funde[r.id] for r in raeume if r is not raum]
        if eigen.ganz:
            # „Büro“ steckt auch in „Büro 2“. Genannt ist es nur, wenn es
            # irgendwo für sich steht.
            return not eigen.am_stueck or any(
                not any(hier < f for a in andere for f in a.am_stueck) for hier in eigen.am_stueck)
        if not eigen.stellen or _von_mehreren(text, eigen):
            return bool(eigen.stellen)
        # Zum Teil genannt: Trägt ein anderer dasselbe Wort, auch als Endung?
        return (not any(eigen.stellen <= a.stellen | a.endung for a in andere)
                and not all(_zusatz_dagegen(text, eigen.stellen, i) for i in eigen.stellen))
    return [r for r in raeume if ist_gemeint(r)]


# --------------------------------------------------------- Orte und Räume

def antworten(anfrage: Anfrage) -> List[Schritt]:
    """Die beantworteten Rückfragen."""
    return [s for s in anfrage.verlauf if s.art == 'frage' and s.antwort]


def _bejaht(antwort: str) -> str:
    """Die Antwort ohne das, was sie ablehnt: „nein, unten, nicht oben“ wird „unten“."""
    nein = '|'.join(_NEIN)
    teile = re.split(rf'[,;.!?]|\b(?:sondern|aber|und|{nein})\b', antwort, flags=re.I)
    return ', '.join(t for t in teile if not _NICHT & set(worte(t)))


def _ohne_bezug(text: str) -> List[Wort]:
    """„außer dem Bad“ erwähnt das Bad, auch wenn es kein Ziel ist."""
    return [w._replace(davor='') if w.davor in _BEZUG else w for w in _lesen(text)]


def meint_alle(ort: str) -> bool:
    """„alle Räume“, „jeder Raum außer dem Bad“; nicht „alle Räume oben“"""
    satz = ' '.join(worte(ort))
    fund = _ALLE_RAEUME.search(satz)
    return bool(fund) and bool(re.match(r'$|(?:ausser|ohne|bis|nur|aber)\b',
                                        satz[fund.end():].strip()))


def rundfahrt(ziele: Sequence[Raum], nebenbei: Sequence[str], anfrage: Anfrage) -> List[Raum]:
    """Alle Räume, wenn der Auftrag das sagt, ohne die ausgenommenen; sonst leer.

    Ausgenommen ist, was er nennt, ohne dass es ein Ziel ist: „In jeden Raum, nur
    nicht ins Bad“, „Das Baby schläft im Schlafzimmer, fahr in alle anderen“.
    """
    text = ', '.join([anfrage.auftrag] + [_bejaht(s.antwort) for s in antworten(anfrage)])
    satz = ' '.join(worte(text))
    if not _ALLE_RAEUME.search(satz):
        return []
    ohne = _gemeint(_ohne_bezug(anfrage.auftrag), anfrage.raeume)
    if not _AUSNAHME.search(satz):
        ohne = [r for r in ohne for ort in nebenbei if r in zuordnen(ort, anfrage.raeume)[0]]
    return [r for r in anfrage.raeume if r in ziele or r not in ohne]


def genannt(raum: Raum, anfrage: Anfrage) -> bool:
    """Nennt der Nutzer diesen Raum, im Auftrag oder in einer Antwort?"""
    text = _lesen(anfrage.auftrag)
    for s in antworten(anfrage):
        if raum in gewaehlt(s, anfrage.raeume)[0]:
            return True
        text += _lesen(', ' + _bejaht(s.antwort), aus_antwort=True)
    return raum in _gemeint(text, anfrage.raeume)


def beim_namen(anfrage: Anfrage) -> List[Raum]:
    """Räume, deren ganzen Namen der Auftrag am Stück nennt, ob als Ziel oder nebenbei.

    „In den Flur, dann ins Bad unten“ nennt nicht „Flur unten“.
    """
    text = _ohne_bezug(anfrage.auftrag)
    funde = _suchen(text, anfrage.raeume)
    return [r for r in _gemeint(text, anfrage.raeume) if funde[r.id].am_stueck]


def einzelne(ort: str, raeume: Sequence[Raum]) -> List[str]:
    """„Küche und Garage“ sind zwei Orte, „Wohn- und Esszimmer“ oder „Bad und WC“ einer."""
    if (any(worte(ort) == worte(r.name) for r in raeume) or meint_alle(ort)
            or _RELATIV.search(' '.join(worte(ort))) or re.search(r'-\s*(?:und\b|/)', ort)):
        return [ort]
    return [teil for teil in re.split(r'\s+und\s+|\s*[,;]\s*', ort) if teil] or [ort]


def zuordnen(ort: str, raeume: Sequence[Raum]) -> Tuple[List[Raum], List[Raum]]:
    """Welcher Raum ist so beschriftet, wie der Nutzer diesen Ort nennt?

    Zurück kommt, wohin es geht: ein Raum, bei „beide Kinderzimmer“ mehrere.
    Ist das nicht eindeutig, kommt an zweiter Stelle, was in Frage kommt:
    mehrere, die gleich gut passen, oder einer, dem ein Zusatz widerspricht
    („roter Salon“ bei „Blauer Salon“).
    """
    if (_RELATIV.search(' '.join(worte(ort)))
            and not any(worte(ort) == worte(r.name) for r in raeume)):
        return [], []
    text = _lesen('in ' + ort)   # „in“: „blauer“ gehört zu „Salon“
    alle = next((i for i, w in enumerate(text) if w.wort in _ALLE), None)
    if alle is not None and text[alle + 1:]:
        return _mehrere(text[alle], text[alle + 1:], raeume)
    funde = _suchen(text, raeume)
    gemeint = _gemeint(text, raeume)
    if len(gemeint) == 1:
        return gemeint, []
    # Wer am meisten Worte trifft, zählt; dazu, was auf dasselbe Wort endet
    # („Keller“: „Hobbyraum Keller“ und „Waschkeller“).
    beste = [r for r in raeume if funde[r.id].stellen
             and not any(funde[r.id].stellen < f.stellen for f in funde.values())]
    stellen = frozenset().union(*(funde[r.id].stellen for r in beste))
    return [], gemeint or [r for r in raeume if r in beste
                           or funde[r.id].endung and funde[r.id].endung >= stellen]


def ein_ort(a: str, b: str, anfrage: Anfrage) -> bool:
    """Hat das Modell einen Ort zerlegt („zu Oma in die Kammer“: „Oma“, „Kammer“)?

    Ja, wenn erst beide Teile den Namen eines Raums ergeben und der Auftrag ihn
    am Stück nennt; „zu Oma und dann in die Kammer“ sind zwei Orte. Stammt ein
    Teil aus einer Antwort („Bad“, „oben“), muss sie diesen Raum gewählt haben.
    """
    gemeint = zuordnen(f'{a} {b}', anfrage.raeume)[0]
    if len(gemeint) != 1:
        return False
    name = _namensworte(gemeint[0].name)
    von_a, von_b = ({k for k, n in enumerate(name) for w in worte(teil) if gleich(w, n)}
                    for teil in (a, b))
    if not von_a or not von_b or von_a <= von_b or von_b <= von_a or len(von_a | von_b) < len(name):
        return False
    daher = [s for s in antworten(anfrage) if any(ist_aus(x, s.antwort) for x in (a, b))]
    if daher:
        return all(gewaehlt(s, anfrage.raeume)[0] == gemeint for s in daher)
    return bool(_suchen(_lesen(anfrage.auftrag), anfrage.raeume)[gemeint[0].id].am_stueck)


def _mehrere(alle: Wort, danach: List[Wort], raeume: Sequence[Raum]
             ) -> Tuple[List[Raum], List[Raum]]:
    """„beide Bäder“ (Bad und Gästebad), „alle drei Kinderzimmer“; stimmt die Zahl?"""
    zahl = 2 if alle.wort in ('beide', 'beiden') else None
    if danach[0].wort.isdigit() and danach[1:]:
        zahl, danach = int(danach[0].wort), danach[1:]
    form = _form(danach[0].wort)
    passend = [r for r in raeume if any(
        _form(w) == form or form not in ('zimer', 'raum') and _form(w).endswith(form)
        for w in _namensworte(r.name))]
    if passend and not danach[1:] and zahl in (None, len(passend)):
        return passend, []
    return [], passend


# -------------------------------------------------------------- Rückfragen

def frage_ob(raum: Raum, grund: str) -> str:
    return f'{_EINER.format(f"„{raum.name}“")} {grund}'


def frage_welchen(raeume: Sequence[Raum]) -> str:
    frage = 'Welchen Raum meinst du?'
    namen: List[str] = []
    for raum in raeume:
        namen.append(f'„{raum.name}“')
        laenger = _MEHRERE.format(' oder '.join(namen))
        if len(laenger) > MAX_TEXT_ZEICHEN:
            break
        frage = laenger
    return frage


def ist_aus(ort: str, antwort: str) -> bool:
    """„das unten“, „2“, „genau“: Der Ort ist nur aus der Antwort abgeschrieben."""
    kurz, voll = ({w.wort for w in _lesen(text)} - _FUELLWORT - _JA for text in (ort, antwort))
    return kurz == voll and all(w in _LAGE or w.isdigit() for w in kurz)


def gleiche_frage(a: str, b: str) -> bool:
    """Der Grund dahinter zählt nicht: „Meinst du „Bad“? …“"""
    return a.partition('?')[0] == b.partition('?')[0]


def gewaehlt(schritt: Schritt, raeume: Sequence[Raum]) -> Tuple[List[Raum], bool]:
    """Welche Räume wählt die Antwort auf eine Rückfrage, und sagt sie sonst nichts?

    „Meinst du „Gäste-WC“?“ – „ja“; „„Bad oben“ oder „Bad unten“?“ – „unten“,
    „in beide“. War nach irgendeinem Raum gefragt, zählt nur eine Antwort, die
    nichts als einen Raum nennt; alles andere versteht das Modell besser.
    """
    angeboten: List[Raum] = []
    for form in (_EINER, _MEHRERE):
        anfang, ende = form.split('{}')
        if schritt.frage.startswith(anfang):
            namen = schritt.frage[len(anfang):].partition(ende)[0].split(' oder ')
            angeboten = [r for r in raeume if f'„{r.name}“' in namen]
    antwort = _lesen(schritt.antwort, aus_antwort=True)
    gesagt = {w.wort for w in antwort}
    wahl = _gemeint(_lesen(_bejaht(schritt.antwort), aus_antwort=True), angeboten or raeume)
    if not wahl and not gesagt & (_NEIN | _NICHT):
        if len(angeboten) == 1 and gesagt & _JA or len(angeboten) > 1 and gesagt & _ALLE:
            wahl = angeboten
    stellen = frozenset().union(*(f.stellen for f in _suchen(antwort, wahl).values()))
    nur = all(i in stellen or w.wort in _JA | _ALLE | _FUELLWORT for i, w in enumerate(antwort))
    if not angeboten and not (nur and len(wahl) == 1):
        return [], False
    return wahl, nur and bool(wahl)

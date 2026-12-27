"""Aus dem verstandenen Auftrag den nächsten Schritt machen; ohne KI.

``verstehen`` sagt, was verlangt ist und welche Orte der Nutzer der Reihe nach
nennt. Hier ordnet fester Code jedem Ort den Raum zu, den ein Mensch so
beschriftet hat (``namensprobe``), streicht, was erledigt ist, und schlägt das
nächste Ziel vor. Fehlt ein Raum oder passen mehrere, wird gefragt;
übersprungen oder ersetzt wird nichts.

Das gilt, gleich was das Modell schreibt: nur Räume der Liste, nur genannte,
nicht dorthin, wo Amadeus bestätigt steht, kein dritter Versuch auf ein
zweimal gescheitertes Ziel, nicht mehr Rückfragen als erlaubt.
"""
from __future__ import annotations

from dataclasses import replace
from typing import List, NamedTuple, Optional

from .namensprobe import (antworten, beim_namen, einzelne, frage_ob, frage_welchen, genannt,
                          gewaehlt, gleiche_frage, ist_aus, meint_alle, nur_lage, rundfahrt,
                          worte, zuordnen)
from .vertrag import MAX_FEHLVERSUCHE_JE_RAUM, Anfrage, Entscheidung, Raum
from .verstehen import Verstanden

WOHIN = 'In welchen Raum soll Amadeus fahren?'
UNGENANNT = 'Dieser Name steht nicht in deinem Auftrag.'
MAX_DANACH_ZEICHEN = 120


class Ziel(NamedTuple):
    ort: str                 # mit den Worten des Nutzers
    raum: Optional[Raum]     # so beschriftet und eindeutig, sonst ``None``
    frage: str = ''          # ohne Raum: was zu fragen ist
    geraten: bool = False    # Den Raum nennt nur das Modell, nicht der Nutzer.
    reihum: bool = False     # aus „alle Räume“
    erfragt: bool = False    # aus der Antwort auf eine Rückfrage


def plan(anfrage: Anfrage, verstanden: Verstanden) -> List[Ziel]:
    """Alle Ziele des Auftrags der Reihe nach, auch schon erreichte."""
    raeume = anfrage.raeume
    orte = _orte(anfrage, verstanden)
    zugeordnet = {ort: zuordnen(ort, raeume) for ort in orte if not meint_alle(ort)}
    als_ziel = [r for gemeint, _ in zugeordnet.values() for r in gemeint]
    alle = rundfahrt(als_ziel, verstanden.nebenbei, anfrage)
    if alle and all(ort.split()[-1].casefold() in ('wohnung', 'haus') for ort in zugeordnet):
        # „Einmal durch die ganze Wohnung“: Das Modell nennt „Wohnung“ oder nichts.
        orte, zugeordnet = ['alle Räume'], {}
    # Zählt das Modell selbst alle auf, müssen sie nicht einzeln im Auftrag stehen.
    aufgezaehlt = bool(alle) and set(alle) <= set(als_ziel)
    aehnlich = anfrage.raum(verstanden.aehnlich)
    if aehnlich in als_ziel:
        aehnlich = None   # „In die Garage, dann in die Küche“: nicht nach der Küche fragen
    ziele: List[Ziel] = []
    for ort in orte:
        if alle and ort not in zugeordnet:
            ziele += [Ziel(ort, r, reihum=True) for r in alle if r not in als_ziel]
            continue
        gemeint, passend = zugeordnet.get(ort) or ([], [])
        if gemeint and (aufgezaehlt or all(genannt(r, anfrage) for r in gemeint)):
            ziele += [Ziel(ort, r, reihum=aufgezaehlt) for r in gemeint]
        else:
            frage = _frage(ort, gemeint, passend, aehnlich)
            ziele += ([Ziel(ort, r, erfragt=True) for r in _antwort(ort, frage, anfrage, ziele)]
                      or [Ziel(ort, None, frage, geraten=bool(gemeint))])
        aehnlich = None       # das Modell nennt ihn nur zum ersten Ziel
    return ziele


def _orte(anfrage: Anfrage, verstanden: Verstanden) -> List[str]:
    """Die Ziele einzeln; „Klo“, „Erdgeschoss“ wird wieder ein Ort, wenn es einer ist."""
    orte = [einer for ort in verstanden.ziele for einer in einzelne(ort, anfrage.raeume)]
    for i in reversed(range(len(orte))):
        for j in (i - 1, i + 1):
            if nur_lage(orte[i]) and 0 <= j < len(orte) and _gehoert_zu(orte[i], orte[j], anfrage):
                orte[j] += ' ' + orte[i]
                del orte[i]
                break
    return orte


def _gehoert_zu(lage: str, ort: str, anfrage: Anfrage) -> bool:
    """Steht „Erdgeschoss“ im Namen des Raums, den „Klo“ und „Erdgeschoss“ zusammen meinen?

    Nicht, wenn es aus der Antwort zu einem anderen Raum abgeschrieben ist.
    """
    allein, nachbar, beides = (zuordnen(o, anfrage.raeume)[0] for o in (lage, ort, f'{ort} {lage}'))
    return (len(beides) == 1 and set(worte(lage)) <= set(worte(beides[0].name))
            and len(allein) != 1 and (len(nachbar) != 1 or nachbar == beides)
            and all(gewaehlt(s, anfrage.raeume)[0] == beides for s in antworten(anfrage)
                    if ist_aus(lage, s.antwort)))


def _frage(ort: str, gemeint: List[Raum], passend: List[Raum], aehnlich: Optional[Raum]) -> str:
    if len(gemeint) == 1:
        return frage_ob(gemeint[0], UNGENANNT)
    if len(gemeint or passend) > 1:
        return frage_welchen(gemeint or passend)
    fehlt = f'Einen Raum „{ort}“ gibt es nicht.'
    vorschlag = passend[0] if passend else aehnlich
    return frage_ob(vorschlag, fehlt) if vorschlag else f'{fehlt} {WOHIN}'


def _antwort(ort: str, frage: str, anfrage: Anfrage, bisher: List[Ziel]) -> List[Raum]:
    """Was der Nutzer gewählt hat, als er nach genau diesem Ort gefragt wurde."""
    # „Erst ins eine Bad, dann ins andere“: Die Antwort galt nur dem ersten.
    vergeben = [z.raum for z in bisher if z.erfragt and z.ort != ort]
    gefragt, abgeschrieben = [], []
    for s in antworten(anfrage):
        wahl = [r for r in gewaehlt(s, anfrage.raeume)[0] if r not in vergeben]
        if wahl and (gleiche_frage(s.frage, frage) or f'„{ort}“ gibt es nicht.' in s.frage):
            gefragt.append(wahl)
        elif wahl and ist_aus(ort, s.antwort):
            # Zweimal dieselbe Antwort („unten“ für Flur und Bad): eine nach der anderen
            schon = all(r in [z.raum for z in bisher] for r in wahl)
            abgeschrieben.append((s.antwort != ort, schon, wahl))
    abgeschrieben.sort(key=lambda a: a[:2])
    return (gefragt + [a[2] for a in abgeschrieben] + [[]])[0]


def offene(anfrage: Anfrage, ziele: List[Ziel]) -> List[Ziel]:
    """Was noch zu tun ist: Der Verlauf wird nachgespielt und Erledigtes gestrichen.

    Eine Fahrt streicht ihr Ziel, wenn sie gelang, und davor nur, wo er schon
    stand. Hat eine spätere Antwort etwas davor gesetzt („unten, aber vorher noch
    in die Küche“), bleibt es offen.
    """
    offen, stand = list(ziele), None   # Wo er anfangs stand, weiß hier niemand.
    for k, s in enumerate(anfrage.verlauf):
        if s.art != 'fahre':
            continue
        hier = next((i for i, z in enumerate(offen) if z.raum and z.raum.id == s.raum_id), None)
        if hier is None and k and anfrage.verlauf[k - 1].art == 'frage':
            # Die Fahrt folgte auf eine Rückfrage: Sie galt dem Ort, der unklar war.
            hier = next((i for i, z in enumerate(offen) if z.raum is None), None)
        if hier is None:
            continue
        damals = replace(anfrage, verlauf=anfrage.verlauf[:k])
        davor = offen[:hier]
        while (davor and davor[0].raum and stand in (None, davor[0].raum.id)
               and (davor[0].reihum or genannt(davor[0].raum, damals))):
            stand = davor.pop(0).raum.id
        angekommen = s.ergebnis == 'angekommen'
        offen = davor + offen[hier + angekommen:]
        stand = s.raum_id if angekommen else None
    while offen and offen[0].raum and anfrage.steht_in(offen[0].raum):
        offen.pop(0)
    return offen


def naechster_schritt(anfrage: Anfrage, verstanden: Verstanden, max_fragen: int) -> Entscheidung:
    if verstanden.verlangt == 'nichts':
        return Entscheidung('fertig', 'Nichts zu tun.')
    if verstanden.verlangt == 'anderes':
        # Manchmal schreibt das Modell statt eines Grundes nur den Auftrag ab.
        grund = verstanden.text if worte(verstanden.text) != worte(anfrage.auftrag) else ''
        return Entscheidung('geht_nicht', grund or 'Das kann Amadeus noch nicht.')
    ziele = plan(anfrage, verstanden)
    rest = offene(anfrage, ziele)
    # Damit man vor dem ersten „Fahren“ sieht, wie der Auftrag verstanden ist
    kein_ziel = [r.name for r in beim_namen(anfrage) if r not in [z.raum for z in ziele]]
    if ziele and not rest:
        return Entscheidung('fertig', 'Alle genannten Räume sind erreicht.' if not kein_ziel
                            else f'Fertig. Nicht angefahren: {", ".join(kein_ziel)}.')
    ziel = rest[0] if rest else Ziel('', None, WOHIN)
    quelle = 'namensprobe' if ziel.geraten else 'modell'
    if ziel.raum is None:
        if anfrage.fragen() >= max_fragen or any(
                gleiche_frage(s.frage, ziel.frage) for s in anfrage.verlauf):
            return Entscheidung('geht_nicht', 'Ich weiß nicht, welchen deiner Räume du meinst.',
                                quelle=quelle)
        return Entscheidung('frage', ziel.frage, quelle=quelle)
    return fahrt(anfrage, ziel.raum, [z.raum.name if z.raum else z.ort for z in rest[1:]],
                 kein_ziel)


def fahrt(anfrage: Anfrage, raum: Raum, danach: List[str], kein_ziel: List[str]) -> Entscheidung:
    """Fahrt vorschlagen, außer sie ist schon zu oft gescheitert."""
    fehlversuche = anfrage.fehlversuche(raum.id)
    if fehlversuche >= MAX_FEHLVERSUCHE_JE_RAUM:
        return Entscheidung('geht_nicht', f'Die Fahrt nach „{raum.name}“ ist {fehlversuche}-mal '
                                          'gescheitert.')
    grund = ['noch ein Versuch'] if fehlversuche else []
    for was, namen in (('danach', danach), ('kein Ziel', kein_ziel)):
        liste = ', '.join(namen)
        if len(liste) > MAX_DANACH_ZEICHEN:
            liste = liste[:MAX_DANACH_ZEICHEN].rsplit(',', 1)[0] + ' …'
        if liste:
            grund.append(f'{was}: {liste}')
    return Entscheidung('fahre', ' · '.join(grund) or 'im Auftrag genannt', raum_id=raum.id)

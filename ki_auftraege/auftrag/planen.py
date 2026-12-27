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

from typing import List, NamedTuple, Optional

from .namensprobe import alle_raeume, frage_ob, frage_welchen, genannt, gewaehlt, zuordnen
from .vertrag import MAX_FEHLVERSUCHE_JE_RAUM, Anfrage, Entscheidung, Raum
from .verstehen import Verstanden

WOHIN = 'In welchen Raum soll Amadeus fahren?'
MAX_DANACH_ZEICHEN = 120


class Ziel(NamedTuple):
    ort: str                 # mit den Worten des Nutzers
    raum: Optional[Raum]     # so beschriftet und eindeutig, sonst ``None``
    frage: str = ''          # ohne Raum: was zu fragen ist
    geraten: bool = False    # Den Raum nennt nur das Modell, nicht der Nutzer.


def plan(anfrage: Anfrage, verstanden: Verstanden) -> List[Ziel]:
    """Alle Ziele des Auftrags der Reihe nach, auch schon erreichte."""
    zugeordnet = [(ort, *zuordnen(ort, anfrage)) for ort in verstanden.ziele]
    aehnlich = anfrage.raum(verstanden.aehnlich)
    if any(aehnlich in raeume for _, raeume, _ in zugeordnet):
        aehnlich = None   # „In die Garage, dann in die Küche“: nicht nach der Küche fragen
    bestaetigt = [r for r in (gewaehlt(s, anfrage) for s in anfrage.verlauf) if r]
    ziele: List[Ziel] = []
    for ort, raeume, passend in zugeordnet:
        geraten = [r for r in raeume if not genannt(r, anfrage)]
        if (geraten or not raeume) and bestaetigt:
            raeume, geraten = bestaetigt[:1], []
        bestaetigt = [r for r in bestaetigt if r not in raeume]
        if geraten:
            frage = frage_ob(geraten[0], 'Dieser Name steht nicht in deinem Auftrag.')
            ziele.append(Ziel(ort, None, frage, geraten=True))
        elif raeume:
            schon = [z.raum for z in ziele] if len(raeume) > 1 else []
            ziele += [Ziel(ort, r) for r in raeume if r not in schon]
        else:
            ziele.append(Ziel(ort, None, _frage(ort, passend, aehnlich)))
        aehnlich = None       # das Modell nennt ihn nur zum ersten Ziel
    if not any(z.raum for z in ziele):
        # „Einmal durch die ganze Wohnung“: „Wohnung“ ist kein Raum.
        ziele = [Ziel(r.name, r) for r in alle_raeume(anfrage)] or ziele
    return ziele


def _frage(ort: str, passend: List[Raum], aehnlich: Optional[Raum]) -> str:
    if len(passend) > 1:
        return frage_welchen(passend)
    fehlt = f'Einen Raum „{ort}“ gibt es nicht.'
    vorschlag = passend[0] if passend else aehnlich
    return frage_ob(vorschlag, fehlt) if vorschlag else f'{fehlt} {WOHIN}'


def offene(anfrage: Anfrage, ziele: List[Ziel]) -> List[Ziel]:
    """Was noch zu tun ist: alles nach dem zuletzt erreichten Ziel."""
    ab = 0
    for schritt in anfrage.verlauf:
        if schritt.art == 'fahre' and schritt.ergebnis == 'angekommen':
            ab = next((i + 1 for i in range(ab, len(ziele))
                       if ziele[i].raum and ziele[i].raum.id == schritt.raum_id), ab)
    while ab < len(ziele) and ziele[ab].raum and anfrage.steht_in(ziele[ab].raum):
        ab += 1
    return ziele[ab:]


def naechster_schritt(anfrage: Anfrage, verstanden: Verstanden, max_fragen: int) -> Entscheidung:
    if verstanden.verlangt == 'nichts':
        return Entscheidung('fertig', 'Nichts zu tun.')
    if verstanden.verlangt == 'anderes':
        return Entscheidung('geht_nicht', verstanden.text or 'Das kann Amadeus noch nicht.')
    ziele = plan(anfrage, verstanden)
    rest = offene(anfrage, ziele)
    if ziele and not rest:
        return Entscheidung('fertig', 'Alle genannten Räume sind erreicht.')
    ziel = rest[0] if rest else Ziel('', None, WOHIN)
    quelle = 'namensprobe' if ziel.geraten else 'modell'
    if ziel.raum is None:
        # Dieselbe Frage kommt nicht zweimal.
        if anfrage.fragen() >= max_fragen or any(s.frage == ziel.frage for s in anfrage.verlauf):
            return Entscheidung('geht_nicht', 'Ich weiß nicht, welchen deiner Räume du meinst.',
                                quelle=quelle)
        return Entscheidung('frage', ziel.frage, quelle=quelle)
    return fahrt(anfrage, ziel.raum, [z.raum.name if z.raum else z.ort for z in rest[1:]])


def fahrt(anfrage: Anfrage, raum: Raum, danach: List[str]) -> Entscheidung:
    """Fahrt vorschlagen, außer sie ist schon zu oft gescheitert."""
    fehlversuche = anfrage.fehlversuche(raum.id)
    if fehlversuche >= MAX_FEHLVERSUCHE_JE_RAUM:
        return Entscheidung('geht_nicht', f'Die Fahrt nach „{raum.name}“ ist {fehlversuche}-mal '
                                          'gescheitert.')
    grund = ['noch ein Versuch'] if fehlversuche else []
    if danach:
        liste = ', '.join(danach)
        if len(liste) > MAX_DANACH_ZEICHEN:
            liste = liste[:MAX_DANACH_ZEICHEN].rsplit(',', 1)[0] + ' …'
        grund.append('danach: ' + liste)
    return Entscheidung('fahre', ', '.join(grund) or 'im Auftrag genannt', raum_id=raum.id)

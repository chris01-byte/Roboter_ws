"""Eine Entscheidung treffen: feste Regeln, Modell, Plan.

Ablauf je Anfrage:

1. **Regeln ohne KI.** Nach Abbruch oder NOT-AUS, nach „Nein“, bei
   erschöpftem Schrittbudget oder ohne Räume mit Fahrziel entscheidet die
   Regel; das Modell wird nicht gefragt.
2. **Antwort auf eine Rückfrage.** Hat Christopher den Raum gerade beim
   Namen bestätigt oder ausgewählt, ist er vorgeschlagen, ohne KI.
3. **Verstehen** (``verstehen``). Das Modell schreibt heraus, was verlangt
   ist und welche Orte der Reihe nach genannt sind. Passt die Antwort nicht
   ins Schema, wird genau einmal neu gefragt, mit dem Grund als Hinweis.
4. **Planen** (``planen``). Fester Code ordnet den Orten die Räume zu und
   macht daraus den nächsten Schritt.
5. **Rückfall.** Bleibt die Antwort ungültig oder kommt keine, lautet die
   Entscheidung ``geht_nicht``.
"""
from __future__ import annotations

import time
from typing import Optional

from .modelle import Modell
from .namensprobe import gewaehlt
from .planen import fahrt, naechster_schritt
from .verstehen import anweisung, lesen
from .vertrag import (STANDARD_MAX_FRAGEN, STANDARD_MAX_SCHRITTE, Anfrage, Entscheidung,
                      VertragsFehler)

# Nach diesen Fehlern wird nicht ein zweites Mal gefragt: Ein zweiter Versuch
# brächte nur Wartezeit (Dienst weg, Zeit um, Zugang fehlt, Ablehnung).
KEIN_ZWEITER_VERSUCH = ('nicht_erreichbar', 'zeitgrenze', 'sdk_fehlt', 'anmeldung',
                        'keine_berechtigung', 'zu_viele_anfragen', 'abgelehnt')

_RUECKFALL_TEXT = {
    'nicht_erreichbar': 'KI nicht erreichbar.',
    'zeitgrenze': 'Die KI hat nicht rechtzeitig geantwortet.',
    'sdk_fehlt': 'KI nicht eingerichtet.',
    'anmeldung': 'KI nicht eingerichtet (Zugang).',
    'keine_berechtigung': 'KI nicht eingerichtet (Zugang).',
    'zu_viele_anfragen': 'Die KI ist gerade ausgelastet.',
    'abgelehnt': 'Die KI hat den Auftrag abgelehnt.',
}


def regel_vorher(anfrage: Anfrage, max_schritte: int) -> Optional[Entscheidung]:
    """Fälle, in denen nicht die KI entscheidet."""
    letzter = anfrage.verlauf[-1] if anfrage.verlauf else None
    if letzter is not None and letzter.art == 'fahre' and letzter.ergebnis == 'beendet':
        return Entscheidung('geht_nicht', 'Die Fahrt wurde abgebrochen; der Auftrag endet.',
                            quelle='regel')
    if letzter is not None and letzter.art == 'fahre' and letzter.ergebnis == 'abgelehnt':
        return Entscheidung('fertig', 'Vorschlag abgelehnt; der Auftrag endet.',
                            quelle='regel')
    if anfrage.schritt > max_schritte:
        return Entscheidung('geht_nicht',
                            f'Schrittbudget erreicht ({max_schritte} Schritte).',
                            quelle='regel')
    if not anfrage.raeume:
        return Entscheidung('geht_nicht', 'Es gibt keinen Raum mit Fahrziel.',
                            quelle='regel')
    return None


def aus_der_antwort(anfrage: Anfrage) -> Optional[Entscheidung]:
    """Hat Christopher auf die letzte Rückfrage nur einen Raum gewählt: dorthin."""
    letzter = anfrage.verlauf[-1] if anfrage.verlauf else None
    if letzter is None or letzter.art != 'frage':
        return None
    raeume, sagt_sonst_nichts = gewaehlt(letzter, anfrage.raeume)
    if not sagt_sonst_nichts or anfrage.steht_in(raeume[0]):
        return None
    entscheidung = fahrt(anfrage, raeume[0], [], [])
    if entscheidung.art == 'fahre':
        entscheidung.text = 'von dir bestätigt'
    entscheidung.quelle = 'namensprobe'
    return entscheidung


def _zusammen(meta: dict, neu: dict) -> None:
    for schluessel, wert in neu.items():
        if schluessel in ('input_tokens', 'output_tokens', 'prompt_eval_count',
                          'eval_count') and isinstance(wert, int):
            meta[schluessel] = int(meta.get(schluessel, 0)) + wert
        else:
            meta[schluessel] = wert


def entscheide(anfrage: Anfrage, modell: Modell,
               max_schritte: int = STANDARD_MAX_SCHRITTE,
               max_fragen: int = STANDARD_MAX_FRAGEN) -> Entscheidung:
    beginn = time.monotonic()
    regel = regel_vorher(anfrage, max_schritte) or aus_der_antwort(anfrage)
    if regel is not None:
        regel.modell = modell.name
        regel.dauer_s = time.monotonic() - beginn
        return regel

    fehler = []
    meta: dict = {}
    verstanden = hinweis = None
    versuche = 0
    for versuche in (1, 2):
        roh = modell.beantworte(anfrage, anweisung(anfrage, hinweis))
        _zusammen(meta, roh.meta)
        if roh.fehler:
            fehler.append(roh.fehler)
            if roh.fehler in KEIN_ZWEITER_VERSUCH:
                break
            continue
        try:
            verstanden = lesen(roh.text, anfrage)
            break
        except VertragsFehler as falsch:
            fehler.append(f'{falsch.feld}: {falsch.grund}')
            hinweis = falsch.grund

    if verstanden is None:
        text = _RUECKFALL_TEXT.get(fehler[-1] if fehler else '', 'Kein gültiger Vorschlag der KI.')
        entscheidung = Entscheidung('geht_nicht', text, quelle='rueckfall')
    else:
        # Fürs Protokoll und den Bericht: Woran lag es, wenn etwas nicht stimmt?
        meta['verstanden'] = {'verlangt': verstanden.verlangt, 'ziele': list(verstanden.ziele),
                              'nebenbei': list(verstanden.nebenbei)}
        entscheidung = naechster_schritt(anfrage, verstanden, max_fragen)
    entscheidung.modell, entscheidung.versuche = modell.name, versuche
    entscheidung.fehler, entscheidung.meta = fehler, meta
    entscheidung.dauer_s = time.monotonic() - beginn
    return entscheidung

"""Eine Entscheidung treffen: feste Regeln vorher, Modell, Prüfung danach.

Ablauf je Anfrage:

1. **Regeln ohne KI.** Nach Abbruch oder NOT-AUS, nach „Nein“, bei
   erschöpftem Schrittbudget oder ohne Räume mit Fahrziel entscheidet die
   Regel; das Modell wird nicht gefragt.
2. **Antwort auf eine Namensprobe.** Hat Christopher den Raum gerade beim
   Namen bestätigt oder ausgewählt, ist er vorgeschlagen, ohne KI.
3. **Modell.** Es bekommt die Anweisung und antwortet im Schema.
4. **Prüfung** (``vertrag.modellantwort_pruefen``). Passt die Antwort nicht,
   wird genau einmal neu gefragt, mit dem Grund als Hinweis.
5. **Namensprobe** (``namensprobe``). Die KI rät nicht: Ist der
   vorgeschlagene Raum im Auftrag nicht genannt oder nicht eindeutig, wird
   daraus eine Rückfrage.
6. **Rückfall.** Bleibt die Antwort ungültig oder kommt keine, lautet die
   Entscheidung ``geht_nicht``. Jeder Fahrvorschlag kommt vom Modell oder
   aus Christophers Antwort und hat die Prüfung bestanden.
"""
from __future__ import annotations

import json
import time
from typing import Optional

from .anweisung import anweisung
from .modelle import Modell
from .namensprobe import bestaetigt, rueckfrage, zur_wahl
from .vertrag import (STANDARD_MAX_FRAGEN, STANDARD_MAX_SCHRITTE, Anfrage, Entscheidung,
                      VertragsFehler, kurz_id, modellantwort_pruefen)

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


def aus_der_antwort(anfrage: Anfrage, max_fragen: int) -> Optional[Entscheidung]:
    """Der Raum, den Christopher auf eine Namensprobe hin gewählt hat."""
    raum = bestaetigt(anfrage)
    if raum is None:
        return None
    try:
        # Dieselbe Prüfung wie für eine Antwort des Modells: steht er schon
        # dort, ist die Fahrt zweimal gescheitert?
        entscheidung = modellantwort_pruefen(json.dumps({
            'art': 'fahre', 'raum': kurz_id(anfrage.raeume.index(raum)),
            'text': 'von dir bestätigt'}), anfrage, max_fragen)
    except VertragsFehler:
        return None
    entscheidung.quelle = 'namensprobe'
    return entscheidung


def nur_genannte(anfrage: Anfrage, vorschlag: Entscheidung, max_fragen: int) -> Entscheidung:
    """Einen Fahrvorschlag durchlassen oder daraus eine Rückfrage machen."""
    raeume = zur_wahl(anfrage, vorschlag.raum_id)
    if raeume is None:
        return vorschlag
    name = anfrage.raum(vorschlag.raum_id).name
    grund = [f'namensprobe: „{name}“ ist im Auftrag nicht eindeutig genannt']
    if not raeume or anfrage.fragen() >= max_fragen:
        return Entscheidung('geht_nicht', 'Ich weiß nicht, welchen deiner Räume du meinst.',
                            quelle='namensprobe', fehler=grund)
    return Entscheidung('frage', rueckfrage(raeume, vorschlag.raum_id),
                        quelle='namensprobe', fehler=grund)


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
    regel = regel_vorher(anfrage, max_schritte) or aus_der_antwort(anfrage, max_fragen)
    if regel is not None:
        regel.modell = modell.name
        regel.dauer_s = time.monotonic() - beginn
        return regel

    fehler = []
    meta: dict = {}
    hinweis = None
    versuche = 0
    for versuche in (1, 2):
        roh = modell.beantworte(anfrage, anweisung(anfrage, max_schritte, hinweis))
        _zusammen(meta, roh.meta)
        if roh.fehler:
            fehler.append(roh.fehler)
            if roh.fehler in KEIN_ZWEITER_VERSUCH:
                break
            continue
        try:
            entscheidung = modellantwort_pruefen(roh.text, anfrage, max_fragen)
        except VertragsFehler as falsch:
            fehler.append(f'{falsch.feld}: {falsch.grund}')
            hinweis = falsch.grund
            continue
        entscheidung.quelle = 'modell'
        if entscheidung.art == 'fahre':
            entscheidung = nur_genannte(anfrage, entscheidung, max_fragen)
        entscheidung.modell = modell.name
        entscheidung.versuche = versuche
        entscheidung.fehler = fehler + entscheidung.fehler
        entscheidung.meta = meta
        entscheidung.dauer_s = time.monotonic() - beginn
        return entscheidung

    text = _RUECKFALL_TEXT.get(fehler[-1] if fehler else '', 'Kein gültiger Vorschlag der KI.')
    return Entscheidung('geht_nicht', text, quelle='rueckfall', modell=modell.name,
                        versuche=versuche, dauer_s=time.monotonic() - beginn,
                        fehler=fehler, meta=meta)

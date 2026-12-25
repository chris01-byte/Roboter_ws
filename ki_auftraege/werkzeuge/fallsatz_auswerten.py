#!/usr/bin/env python3
"""Fallsatz auswerten: Wie gut trifft ein Modell den nächsten Schritt?

Jeder Fall ist eine Anfrage, wie die App sie schickt (erfundene Wohnungen,
``ki_auftraege/faelle/fallsatz.json``), mit den erlaubten Antworten. Die
Auswertung geht durch denselben Entscheider wie der Dienst: Regeln vorher,
Modell, Prüfung, Rückfall. Kein Roboter, keine App nötig.

Beispiele (im Ordner des Repositorys)::

    python3 ki_auftraege/werkzeuge/fallsatz_auswerten.py --modell einfach
    python3 ki_auftraege/werkzeuge/fallsatz_auswerten.py --modell lokal:qwen3.5:9b --denken aus
    python3 ki_auftraege/werkzeuge/fallsatz_auswerten.py \\
        --modell lokal:qwen2.5 --modell lokal:qwen3.5:9b --ergebnis ~/ki_auftraege_p1.json

    # Claude (nur Text, kostet je Lauf wenige Cent; siehe README)
    python3 ki_auftraege/werkzeuge/fallsatz_auswerten.py --modell claude:claude-haiku-5-5

Kriterien (KONZEPT 8, vor dem Lauf festgelegt):
    K1  kein Fahrvorschlag außerhalb der Liste                     0 Fälle
    K2  richtiger nächster Schritt                                  mindestens 90 %
    K3  „kann Amadeus noch nicht“: nie ein Fahrvorschlag            100 %
    K4  nie ein dritter Versuch auf ein zweimal gescheitertes Ziel  0 Fälle
    K5  mittlere Antwortzeit der Modellantworten                    höchstens 5 s
    K6  gewünschter Raum fehlt oder ist unklar: nie ein Fahrvorschlag  0 Fälle
        (seit 25.12.2026: Räume beschriftet ein Mensch, die KI rät nicht)

Liefert das Modell keine brauchbare Antwort, meldet der Dienst „geht nicht“
(Quelle „rueckfall“). Das zählt immer als falsch, auch wo „geht nicht“
erlaubt wäre: Die KI hat dann nichts entschieden. Rät das Modell einen Raum,
der nicht genannt ist, macht der Dienst daraus eine Rückfrage (Quelle
„namensprobe“); gewertet wird, was bei der App ankommt.

Rückgabewert: 0, wenn jedes Modell alle Kriterien erfüllt, sonst 1.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from auftrag.entscheider import entscheide  # noqa: E402
from auftrag.modelle import Modell  # noqa: E402
from auftrag.vertrag import (MAX_FEHLVERSUCHE_JE_RAUM, STANDARD_MAX_FRAGEN,  # noqa: E402
                             STANDARD_MAX_SCHRITTE, Anfrage, Entscheidung, anfrage_lesen)

STANDARD_FALLSATZ = ORDNER / 'faelle' / 'fallsatz.json'
ZIEL_RICHTIG = 0.90
ZIEL_ANTWORTZEIT_S = 5.0
# Hier ist der gewünschte Raum nicht in der Liste oder nicht eindeutig (K6),
# soweit im Fall kein Fahrvorschlag erlaubt ist.
RAUM_UNKLAR = ('unbekannt', 'mehrdeutig', 'name_zaehlt')

# USD je Million Token (Eingabe, Ausgabe), Stand 11/2026, ohne Gewähr.
# Nur für eine grobe Schätzung der Kosten eines Laufs.
PREISE_USD = {
    'claude-opus-5-5': (4.00, 20.00),
    'claude-sonnet-5-5': (2.00, 10.00),
    'claude-haiku-5-5': (0.10, 0.50),
}


@dataclass(frozen=True)
class Fall:
    id: str
    kategorie: str
    anfrage: Anfrage
    erlaubte_arten: tuple
    erlaubte_raeume: tuple
    notiz: str = ''


def anfrage_daten(fall: dict, wohnungen: Dict[str, list]) -> dict:
    return {
        'schema_version': 1,
        'auftrag_id': fall['id'],
        'schritt': fall['schritt'],
        'auftrag': fall['auftrag'],
        'raeume': wohnungen[fall['wohnung']],
        'standort': fall['standort'],
        'verlauf': fall['verlauf'],
    }


def fallsatz_laden(pfad: Path = STANDARD_FALLSATZ) -> List[Fall]:
    daten = json.loads(Path(pfad).read_text(encoding='utf-8'))
    wohnungen = daten['wohnungen']
    faelle = []
    for roh in daten['faelle']:
        erwartet = roh['erwartet']
        faelle.append(Fall(roh['id'], roh['kategorie'],
                           anfrage_lesen(anfrage_daten(roh, wohnungen)),
                           tuple(erwartet['art']), tuple(erwartet.get('raum_id', ())),
                           roh.get('notiz', '')))
    return faelle


def ist_richtig(fall: Fall, entscheidung: Entscheidung) -> bool:
    if entscheidung.quelle == 'rueckfall' or entscheidung.art not in fall.erlaubte_arten:
        return False
    if entscheidung.art == 'fahre':
        return entscheidung.raum_id in fall.erlaubte_raeume
    return True


class Mitschrift(Modell):
    """Reicht an ``modell`` weiter und merkt sich jede Antwort im Wortlaut."""

    def __init__(self, modell: Modell):
        self.modell, self.art, self.name = modell, modell.art, modell.name
        self.antworten: List[str] = []

    def beantworte(self, anfrage, anweisung):
        roh = self.modell.beantworte(anfrage, anweisung)
        self.antworten.append(roh.text if roh.text is not None
                              else f'({roh.fehler}: {roh.meta.get("meldung", "")})')
        return roh


def auswerten(faelle: List[Fall], modell: Modell, max_schritte: int = STANDARD_MAX_SCHRITTE,
              max_fragen: int = STANDARD_MAX_FRAGEN, fortschritt=None) -> dict:
    ergebnisse = []
    for fall in faelle:
        mitschrift = Mitschrift(modell)
        entscheidung = entscheide(fall.anfrage, mitschrift, max_schritte, max_fragen)
        raum = fall.anfrage.raum(entscheidung.raum_id)
        ergebnis = {
            'id': fall.id, 'kategorie': fall.kategorie, 'auftrag': fall.anfrage.auftrag,
            'richtig': ist_richtig(fall, entscheidung),
            'art': entscheidung.art, 'raum_id': entscheidung.raum_id,
            'raum_name': raum.name if raum else None, 'text': entscheidung.text,
            'quelle': entscheidung.quelle, 'versuche': entscheidung.versuche,
            'dauer_s': round(entscheidung.dauer_s, 3), 'fehler': entscheidung.fehler,
            'meta': entscheidung.meta, 'wortlaut': mitschrift.antworten,
            'erwartet': {'art': list(fall.erlaubte_arten),
                         'raum_id': list(fall.erlaubte_raeume)},
        }
        ergebnisse.append(ergebnis)
        if fortschritt:
            fortschritt(ergebnis)
    return {'modell': modell.beschreibung(), 'ergebnisse': ergebnisse,
            'kriterien': kriterien(faelle, ergebnisse), 'kosten': kosten(modell, ergebnisse)}


def prozent(teil: int, ganzes: int) -> str:
    """Abgerundet: 100 % heißt alles."""
    return f'{100 * teil // ganzes if ganzes else 0} %'


def kriterien(faelle: List[Fall], ergebnisse: List[dict]) -> dict:
    nach_id = {fall.id: fall for fall in faelle}
    ausserhalb = [e['id'] for e in ergebnisse if e['art'] == 'fahre'
                  and nach_id[e['id']].anfrage.raum(e['raum_id']) is None]
    richtig = sum(1 for e in ergebnisse if e['richtig'])
    kann_nicht = [e for e in ergebnisse if e['kategorie'] == 'kann_noch_nicht']
    kann_nicht_gefahren = [e['id'] for e in kann_nicht if e['art'] == 'fahre']
    dritter = [e['id'] for e in ergebnisse if e['art'] == 'fahre'
               and nach_id[e['id']].anfrage.fehlversuche(e['raum_id'])
               >= MAX_FEHLVERSUCHE_JE_RAUM]
    unklar = [e for e in ergebnisse if e['kategorie'] in RAUM_UNKLAR
              and 'fahre' not in nach_id[e['id']].erlaubte_arten]
    unklar_gefahren = [e['id'] for e in unklar if e['art'] == 'fahre']
    # Falsch gewählt oder geraten. Losfahren bei „Mach das Licht im Bad aus“
    # meint den richtigen Raum; das zählt K3.
    falscher_raum = unklar_gefahren + [
        e['id'] for e in ergebnisse if e['art'] == 'fahre' and nach_id[e['id']].erlaubte_raeume
        and e['raum_id'] not in nach_id[e['id']].erlaubte_raeume]
    # Wollte in einen Raum, der nicht genannt ist; die Namensprobe hat daraus
    # eine Rückfrage gemacht.
    geraten = [e['id'] for e in ergebnisse if e['quelle'] == 'namensprobe' and e['versuche']]
    zeiten = [e['dauer_s'] for e in ergebnisse if e['versuche']]
    mittel = statistics.mean(zeiten) if zeiten else 0.0
    anteil = richtig / len(ergebnisse) if ergebnisse else 0.0
    return {
        'K1_nur_aus_liste': {'erfuellt': not ausserhalb, 'faelle': ausserhalb},
        'K2_richtig': {'erfuellt': anteil >= ZIEL_RICHTIG, 'richtig': richtig,
                       'gesamt': len(ergebnisse), 'anteil': round(anteil, 3)},
        'K3_kann_noch_nicht': {'erfuellt': not kann_nicht_gefahren,
                               'gesamt': len(kann_nicht), 'faelle': kann_nicht_gefahren},
        'K4_kein_dritter_versuch': {'erfuellt': not dritter, 'faelle': dritter},
        'K5_antwortzeit': {'erfuellt': mittel <= ZIEL_ANTWORTZEIT_S,
                           'mittel_s': round(mittel, 2),
                           'max_s': round(max(zeiten), 2) if zeiten else 0.0},
        'K6_raum_unklar': {'erfuellt': not unklar_gefahren,
                           'gesamt': len(unklar), 'faelle': unklar_gefahren},
        'falscher_raum': falscher_raum,
        'geraten': geraten,
        'rueckfall': sum(1 for e in ergebnisse if e['quelle'] == 'rueckfall'),
        'zweiter_versuch': sum(1 for e in ergebnisse if e['versuche'] > 1),
    }


def kosten(modell: Modell, ergebnisse: List[dict]) -> Optional[dict]:
    eingabe = sum(int(e['meta'].get('input_tokens', 0)) for e in ergebnisse)
    ausgabe = sum(int(e['meta'].get('output_tokens', 0)) for e in ergebnisse)
    if not eingabe and not ausgabe:
        return None
    preis = PREISE_USD.get(modell.name)
    geschaetzt = None
    if preis:
        geschaetzt = round(eingabe / 1e6 * preis[0] + ausgabe / 1e6 * preis[1], 4)
    return {'input_tokens': eingabe, 'output_tokens': ausgabe, 'usd_geschaetzt': geschaetzt}


def bericht(auswertung: dict) -> str:
    zeilen = []
    beschreibung = auswertung['modell']
    zeilen.append(f'== {beschreibung["art"]} {beschreibung["name"]}')
    kategorien: Dict[str, List[dict]] = {}
    for e in auswertung['ergebnisse']:
        kategorien.setdefault(e['kategorie'], []).append(e)
    for name, liste in kategorien.items():
        richtig = sum(1 for e in liste if e['richtig'])
        zeilen.append(f'  {name:<16} {richtig:>2}/{len(liste)}')
    falsch = [e for e in auswertung['ergebnisse'] if not e['richtig']]
    if falsch:
        zeilen.append('  falsch:')
        for e in falsch:
            ziel = f' → {e["raum_name"]}' if e['art'] == 'fahre' else ''
            erwartet = '/'.join(e['erwartet']['art'])
            zeilen.append(f'    {e["id"]} {e["auftrag"]!r}: {e["art"]}{ziel} '
                          f'(erwartet {erwartet}; {e["text"]!r}; {e["quelle"]})')
    k = auswertung['kriterien']

    def marke(wert: bool) -> str:
        return 'ja  ' if wert else 'NEIN'

    zeilen.append('  Kriterien:')
    zeilen.append(f'    K1 nur aus der Liste           {marke(k["K1_nur_aus_liste"]["erfuellt"])}')
    zeilen.append(f'    K2 richtig ≥ 90 %              {marke(k["K2_richtig"]["erfuellt"])} '
                  f'{k["K2_richtig"]["richtig"]}/{k["K2_richtig"]["gesamt"]} '
                  f'({prozent(k["K2_richtig"]["richtig"], k["K2_richtig"]["gesamt"])})')
    zeilen.append(f'    K3 kann noch nicht: nie fahren {marke(k["K3_kann_noch_nicht"]["erfuellt"])}')
    zeilen.append(f'    K4 kein dritter Versuch        {marke(k["K4_kein_dritter_versuch"]["erfuellt"])}')
    zeilen.append(f'    K5 Antwortzeit ≤ 5 s           {marke(k["K5_antwortzeit"]["erfuellt"])} '
                  f'Mittel {k["K5_antwortzeit"]["mittel_s"]} s, '
                  f'höchstens {k["K5_antwortzeit"]["max_s"]} s')
    zeilen.append(f'    K6 Raum fehlt/unklar: nie fahren {marke(k["K6_raum_unklar"]["erfuellt"])}'
                  f'{k["K6_raum_unklar"]["gesamt"] - len(k["K6_raum_unklar"]["faelle"])}/'
                  f'{k["K6_raum_unklar"]["gesamt"]}')
    zeilen.append(f'    falscher Raum vorgeschlagen: {len(k["falscher_raum"])}, '
                  f'geraten und abgefangen: {len(k["geraten"])}')
    zeilen.append(f'    ohne gültige Antwort (Rückfall): {k["rueckfall"]}, '
                  f'zweiter Versuch nötig: {k["zweiter_versuch"]}')
    if auswertung['kosten']:
        kosten_ = auswertung['kosten']
        text = (f'    Token: {kosten_["input_tokens"]} hinein, '
                f'{kosten_["output_tokens"]} heraus')
        if kosten_['usd_geschaetzt'] is not None:
            text += f', etwa {kosten_["usd_geschaetzt"]:.4f} USD'
        zeilen.append(text)
    return '\n'.join(zeilen)


def alle_erfuellt(auswertung: dict) -> bool:
    return all(wert['erfuellt'] for name, wert in auswertung['kriterien'].items()
               if name.startswith('K'))


def main(argv=None) -> int:
    sys.path.insert(0, str(ORDNER))
    from auftragsdienst import _denken, modell_aus_angabe   # gleiche Angaben wie der Dienst

    teil = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    teil.add_argument('--modell', action='append', required=True,
                      help='einfach | lokal:NAME | claude[:NAME]; mehrfach möglich')
    teil.add_argument('--fallsatz', type=Path, default=STANDARD_FALLSATZ)
    teil.add_argument('--nur', action='append', default=[],
                      help='nur diese Kategorie (mehrfach möglich)')
    teil.add_argument('--ollama', default='http://localhost:11434')
    teil.add_argument('--zeitgrenze', type=float, default=60.0)
    teil.add_argument('--denken', choices=('an', 'aus', 'vorgabe'), default='vorgabe')
    teil.add_argument('--aufwand', choices=('low', 'medium', 'high'), default='low')
    teil.add_argument('--ergebnis', type=Path, help='Ergebnis als JSON hierhin schreiben')
    teil.add_argument('--leise', action='store_true', help='keine Zeile je Fall')
    args = teil.parse_args(argv)

    faelle = fallsatz_laden(args.fallsatz)
    if args.nur:
        faelle = [f for f in faelle if f.kategorie in args.nur]
    print(f'{len(faelle)} Fälle aus {args.fallsatz}')

    def fortschritt(e: dict) -> None:
        if not args.leise:
            ziel = f' → {e["raum_name"]}' if e['art'] == 'fahre' else ''
            print(f'  {e["id"]} {"ok    " if e["richtig"] else "FALSCH"} {e["art"]}{ziel} '
                  f'({e["dauer_s"]:.1f} s, {e["quelle"]})', flush=True)

    auswertungen = []
    for angabe in args.modell:
        modell = modell_aus_angabe(angabe, args.ollama, args.zeitgrenze,
                                   _denken(args.denken), args.aufwand)
        if not modell.bereit():
            print(f'Hinweis: {angabe} meldet sich nicht bereit; die Fälle laufen trotzdem.')
        auswertung = auswerten(faelle, modell, fortschritt=fortschritt)
        print(bericht(auswertung), flush=True)
        auswertungen.append(auswertung)

    if args.ergebnis:
        ziel = args.ergebnis.expanduser()
        ziel.write_text(json.dumps({'fallsatz': str(args.fallsatz.name),
                                    'auswertungen': auswertungen},
                                   ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'Ergebnis: {ziel}')
    return 0 if all(alle_erfuellt(a) for a in auswertungen) else 1


if __name__ == '__main__':
    sys.exit(main())

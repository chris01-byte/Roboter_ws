#!/usr/bin/env python3
"""Modelle am Fallsatz vergleichen: ein Befehl, ein Bericht (Stufe P-1).

Misst Modelle in Ollama nacheinander am selben Fallsatz, durch denselben
Entscheider wie der Dienst (``fallsatz_auswerten.py``). Jedes Modell bekommt
zwei Runden: einmal mit der Raumliste wie im Fallsatz, einmal umgedreht. Wer
wirklich die Namen liest, antwortet beide Male gleich. Kein Roboter, keine
App; der Fallsatz ist erfunden.

Beispiele (im Ordner des Repositorys)::

    # alle Modelle, die schon in Ollama liegen und auf die Grafikkarte passen
    python3 ki_auftraege/werkzeuge/modelle_vergleichen.py

    # nur diese
    python3 ki_auftraege/werkzeuge/modelle_vergleichen.py --modell qwen3.5:9b --modell gemma4:12b

Das Werkzeug lädt nichts herunter, löscht nichts und fragt nur Modelle, die auf
diesem Rechner liegen (keine Cloud-Modelle von Ollama). Ein Modell, das es selbst
in den Speicher geholt hat, entlädt es danach wieder. Abbrechen geht jederzeit
(Strg+C): Fertige Runden bleiben gespeichert, derselbe Befehl macht dort weiter.

Ablage: ``~/ki_auftraege_p1/bericht.md`` (zum Weitergeben) und
``ergebnis.json`` (jede Antwort im Wortlaut).

Empfohlen wird nach einer festen Regel: von den Modellen, die alle Kriterien
in beiden Runden erfüllen, das mit dem kleinsten Speicherbedarf; brauchen zwei
fast gleich viel (bis 1 GB Unterschied), das schnellere.

Rückgabewert: 0, wenn ein Modell alle Kriterien erfüllt, 1, wenn keines es
tut, 2, wenn nicht gemessen werden konnte.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import shutil
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

HIER = Path(__file__).resolve().parent
ORDNER = HIER.parent
sys.path[:0] = [str(ORDNER), str(HIER)]

import fallsatz_auswerten as fa  # noqa: E402
from auftrag.modelle import OLLAMA_URL, Einfach, Lokal  # noqa: E402
from auftrag.verstehen import anweisung  # noqa: E402

STANDARD_ABLAGE = Path('~/ki_auftraege_p1')
# Ein großes Modell braucht von einer langsamen Platte länger als eine Antwort.
ZEITGRENZE_LADEN_S = 300.0
# Dreimal so lange wie erlaubt (K5): Das holt es nicht mehr auf.
ZU_LANGSAM_S = 3 * fa.ZIEL_ANTWORTZEIT_S
# Ein Teil (die Worttabelle, knapp ein Zehntel) bleibt immer im normalen
# Speicher. Erst darunter hat die Karte nicht gereicht.
GANZ_AUF_DER_KARTE = 0.85
RUNDEN = {'1': 'Raumliste wie im Fallsatz', '2': 'Raumliste umgedreht'}
KRITERIEN = {
    'K1': 'nur Räume aus der Liste',
    'K2': f'richtig in mindestens {fa.ZIEL_RICHTIG * 100:.0f} %',
    'K3': '„kann Amadeus noch nicht“: fährt nie los',
    'K4': 'kein dritter Versuch auf ein gescheitertes Ziel',
    'K5': f'im Mittel höchstens {fa.ZIEL_ANTWORTZEIT_S:.0f} s',
    'K6': 'Raum fehlt oder ist unklar: fährt nie los',
}
GB = 1e9
_DIREKT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Ollama:
    """Auskunft und Entladen; gefragt wird über ``auftrag.modelle.Lokal``."""

    def __init__(self, url: str):
        self.url = url.rstrip('/')

    def _hole(self, pfad: str, daten: Optional[dict] = None, zeitgrenze: float = 15.0) -> dict:
        inhalt = None if daten is None else json.dumps(daten).encode('utf-8')
        anfrage = urllib.request.Request(self.url + pfad, data=inhalt,
                                         headers={'Content-Type': 'application/json'})
        try:
            with _DIREKT.open(anfrage, timeout=zeitgrenze) as antwort:
                gelesen = json.loads(antwort.read().decode('utf-8'))
        except (urllib.error.URLError, socket.timeout, TimeoutError, ValueError, OSError):
            return {}
        return gelesen if isinstance(gelesen, dict) else {}

    def fassung(self) -> Optional[str]:
        return self._hole('/api/version').get('version')

    def vorhanden(self) -> Dict[str, dict]:
        """Name -> Größe der Datei und Kennung (gekürzt wie in ``ollama list``)."""
        return {m['name']: {'groesse_gb': round(m.get('size', 0) / GB, 1),
                            'kennung': str(m.get('digest', ''))[:12],
                            'im_haus': not (m.get('remote_host') or m.get('remote_model'))}
                for m in self._hole('/api/tags').get('models', []) if m.get('name')}

    def kann(self, name: str) -> List[str]:
        return list(self._hole('/api/show', {'model': name}).get('capabilities') or [])

    def geladen(self) -> Dict[str, dict]:
        return {m['name']: m for m in self._hole('/api/ps').get('models', []) if m.get('name')}

    def entladen(self, name: str) -> None:
        self._hole('/api/generate', {'model': name, 'keep_alive': 0}, zeitgrenze=60)


def grafikkarte() -> Optional[dict]:
    """Name und Speicher der ersten Grafikkarte; ``None`` ohne ``nvidia-smi``."""
    if shutil.which('nvidia-smi') is None:
        return None
    try:
        zeile = subprocess.run(
            ['nvidia-smi', '--query-gpu=name,memory.total,memory.used',
             '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=20, check=True).stdout.splitlines()[0]
        name, gesamt, belegt = [teil.strip() for teil in zeile.split(',')]
        # nvidia-smi zählt in MiB.
        return {'name': name, 'gesamt_gb': round(int(gesamt) * 1048576 / GB, 1),
                'belegt_gb': round(int(belegt) * 1048576 / GB, 1)}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def code_stand() -> str:
    try:
        lauf = subprocess.run(['git', '-C', str(ORDNER), 'rev-parse', '--short', 'HEAD'],
                              capture_output=True, text=True, timeout=10, check=True)
        return lauf.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return 'unbekannt'


def pruefkennung(fallsatz: Path) -> str:
    """Ändert sich Frage, Prüfung oder Fallsatz, gelten alte Runden nicht mehr."""
    summe = hashlib.sha256(Path(fallsatz).read_bytes())
    for datei in ('verstehen.py', 'planen.py', 'namensprobe.py', 'entscheider.py',
                  'vertrag.py', 'modelle.py'):
        summe.update((ORDNER / 'auftrag' / datei).read_bytes())
    return summe.hexdigest()[:12]


def umgedreht(faelle: List[fa.Fall]) -> List[fa.Fall]:
    """Dieselben Fälle, die Räume in umgekehrter Reihenfolge."""
    return [dataclasses.replace(
        fall, anfrage=dataclasses.replace(fall.anfrage,
                                          raeume=tuple(reversed(fall.anfrage.raeume))))
            for fall in faelle]


# ------------------------------------------------------------------ Auswahl

def auswahl(ollama: Ollama, gewuenscht: List[str], platz_gb: Optional[float]) -> tuple:
    """(Namen zum Messen, Hinweise zu allem, was nicht gemessen wird)."""
    vorhanden = ollama.vorhanden()
    hinweise: List[str] = []
    if gewuenscht:
        namen = []
        for name in gewuenscht:
            voll = name if name in vorhanden else f'{name}:latest'
            if voll not in vorhanden:
                hinweise.append(f'{name}: liegt nicht in Ollama, nicht gemessen')
            elif not vorhanden[voll]['im_haus']:
                hinweise.append(f'{name}: rechnet nicht auf diesem Rechner, nicht gemessen')
            else:
                namen.append(voll)
        return namen, hinweise
    namen = []
    for name, daten in sorted(vorhanden.items(), key=lambda n: (n[1]['groesse_gb'], n[0])):
        if not daten['im_haus']:
            hinweise.append(f'{name}: rechnet nicht auf diesem Rechner, nicht gemessen')
        elif 'completion' not in ollama.kann(name):
            hinweise.append(f'{name}: kein Sprachmodell, nicht gemessen')
        elif daten['groesse_gb'] < 1.0:
            hinweise.append(f'{name}: sehr klein ({daten["groesse_gb"]} GB), nicht gemessen')
        elif platz_gb is not None and daten['groesse_gb'] > platz_gb:
            hinweise.append(f'{name}: {daten["groesse_gb"]} GB passen nicht auf die '
                            f'Grafikkarte ({platz_gb} GB), nicht gemessen')
        else:
            namen.append(name)
    return namen, hinweise


# ------------------------------------------------------------------- Messen

class ZuLangsam(Exception):
    """Auf der Grafikkarte so langsam, dass Weitermessen nichts mehr bringt."""


def aufwaermen(modell: Lokal, faelle: List[fa.Fall]) -> dict:
    """Eine Frage, die nicht zählt: Das Modell ist danach geladen."""
    erster = faelle[0].anfrage
    geduldig = Lokal(modell.name, modell.url, max(ZEITGRENZE_LADEN_S, modell.zeitgrenze_s),
                     modell.denken)
    roh = geduldig.beantworte(erster, anweisung(erster))
    return {'fehler': roh.fehler, 'meldung': roh.meta.get('meldung'),
            'laden_s': roh.meta.get('load_s'), 'erste_antwort_s': round(roh.dauer_s, 2)}


def messen(ollama: Ollama, name: str, faelle: List[fa.Fall], runden: List[str],
           zeitgrenze_s: float, fertig: dict, sichern, mit_karte: bool, sage=print) -> dict:
    """Die fehlenden Runden eines Modells; ``sichern`` nach jeder Runde."""
    offen = [r for r in runden if r not in fertig.get('runden', {})]
    stand = dict(fertig, runden=dict(fertig.get('runden', {})))
    if not offen:
        sage(f'{name}: schon gemessen')
        return stand
    war_geladen = name in ollama.geladen()
    # Nachdenken vor der Antwort kostet Sekunden; wer es kann, soll es lassen.
    denken = False if 'thinking' in ollama.kann(name) else None
    modell = Lokal(name, ollama.url, zeitgrenze_s, denken)
    sage(f'{name}: wird geladen …')
    start = aufwaermen(modell, faelle)
    if start['fehler'] is not None:
        stand['fehler'] = f'{start["fehler"]}: {start["meldung"] or "keine Meldung"}'
        sage(f'{name}: antwortet nicht ({stand["fehler"]})')
        return stand
    stand.pop('fehler', None)
    im_speicher = ollama.geladen().get(name, {})
    groesse, auf_karte = im_speicher.get('size', 0), im_speicher.get('size_vram', 0)
    stand.update(denken=denken, laden_s=start['laden_s'],
                 erste_antwort_s=start['erste_antwort_s'],
                 speicher_gb=round(groesse / GB, 1),
                 anteil_grafikkarte=round(auf_karte / groesse, 3) if groesse else None)
    try:
        for runde in offen:
            gestellt = faelle if runde == '1' else umgedreht(faelle)
            zaehler = {'n': 0, 'falsch': 0}
            zeiten: List[float] = []

            def fortschritt(e: dict) -> None:
                zaehler['n'] += 1
                zaehler['falsch'] += not e['richtig']
                if e['versuche']:
                    zeiten.append(e['dauer_s'])
                    if mit_karte and len(zeiten) == 10 and statistics.mean(zeiten) > ZU_LANGSAM_S:
                        raise ZuLangsam(f'zu langsam: im Mittel {statistics.mean(zeiten):.0f} s je '
                                        'Antwort bei den ersten zehn Fragen, nicht weiter gemessen')
                if zaehler['n'] % 10 == 0 or zaehler['n'] == len(gestellt):
                    sage(f'{name}: Runde {runde}, {zaehler["n"]} von {len(gestellt)}, '
                         f'falsch bisher: {zaehler["falsch"]}')

            stand['runden'][runde] = fa.auswerten(gestellt, modell, fortschritt=fortschritt)
            sichern(stand)
    except ZuLangsam as langsam:
        stand['fehler'] = str(langsam)
        sage(f'{name}: {langsam}')
    finally:
        if not war_geladen:
            ollama.entladen(name)
    return stand


# ------------------------------------------------------------------- Urteil

def urteil(stand: dict, runden: List[str]) -> Optional[dict]:
    """Beide Runden zusammen; ``None``, solange eine fehlt."""
    teile = [stand.get('runden', {}).get(r) for r in runden]
    if not teile or any(t is None for t in teile):
        return None
    ergebnisse = [e for t in teile for e in t['ergebnisse']]
    k = [t['kriterien'] for t in teile]
    zeiten = [e['dauer_s'] for e in ergebnisse if e['versuche']]
    richtig = sum(e['richtig'] for e in ergebnisse)
    mittel = statistics.mean(zeiten) if zeiten else 0.0
    erfuellt = {
        'K1': all(x['K1_nur_aus_liste']['erfuellt'] for x in k),
        'K2': richtig >= fa.ZIEL_RICHTIG * len(ergebnisse),
        'K3': all(x['K3_kann_noch_nicht']['erfuellt'] for x in k),
        'K4': all(x['K4_kein_dritter_versuch']['erfuellt'] for x in k),
        'K5': mittel <= fa.ZIEL_ANTWORTZEIT_S,
        'K6': all(x['K6_raum_unklar']['erfuellt'] for x in k),
    }
    antworten = [{e['id']: (e['art'], e['raum_id'], e['richtig']) for e in t['ergebnisse']}
                 for t in teile]
    return {
        'richtig': richtig, 'gesamt': len(ergebnisse), 'erfuellt': erfuellt,
        'alle': all(erfuellt.values()),
        'falscher_raum': sum(len(x['falscher_raum']) for x in k),
        'geraten': sum(len(x['geraten']) for x in k),
        'ohne_antwort': sum(x['rueckfall'] for x in k),
        'mittel_s': round(mittel, 2), 'laengste_s': round(max(zeiten), 2) if zeiten else 0.0,
        # Art oder Raum hängt an der Reihenfolge der Liste und mindestens
        # eine der Antworten ist falsch.
        'schwankt': sorted(i for i in antworten[0]
                           if len({a[i][:2] for a in antworten}) > 1
                           and not all(a[i][2] for a in antworten)),
    }


def empfehlung(modelle: Dict[str, dict], runden: List[str]) -> Optional[str]:
    gut = []
    for name, stand in modelle.items():
        u = urteil(stand, runden)
        if u and u['alle']:
            gut.append((stand.get('speicher_gb') or 0.0, u['mittel_s'], name))
    if not gut:
        return None
    kleinster = min(gut)[0]
    return min((g for g in gut if g[0] <= kleinster + 1.0), key=lambda g: g[1])[2]


# ------------------------------------------------------------------ Bericht

def _zahl(wert, einheit: str = '', stellen: int = 1) -> str:
    return '–' if wert is None else f'{wert:.{stellen}f}'.replace('.', ',') + einheit


def _antwort(e: dict) -> str:
    if e['quelle'] == 'rueckfall':
        grund = e['fehler'][-1] if e['fehler'] else 'keine Antwort'
        return f'keine brauchbare Antwort ({grund})'
    if e['art'] == 'fahre':
        return f'fährt nach „{e["raum_name"]}“'
    return {'frage': 'fragt nach', 'fertig': 'meldet fertig',
            'geht_nicht': 'lehnt ab'}.get(e['art'], e['art']) + f' („{e["text"]}“)'


def _verstanden(e: dict) -> str:
    """Was das Modell herausgelesen hat: Daran sieht man, woran es lag."""
    v = e['meta'].get('verstanden')
    return f'{v["verlangt"]} ({", dann ".join(v["ziele"]) or "kein Ort"})' if v else 'nichts'


def _erlaubt(e: dict, faelle: Dict[str, fa.Fall]) -> str:
    fall = faelle[e['id']]
    raeume = [fall.anfrage.raum(r).name for r in fall.erlaubte_raeume]
    worte = {'fahre': 'nach ' + ' oder '.join(f'„{r}“' for r in raeume),
             'frage': 'nachfragen', 'fertig': 'fertig', 'geht_nicht': 'ablehnen'}
    return ', '.join(worte[a] for a in fall.erlaubte_arten)


def bericht(daten: dict, faelle: List[fa.Fall], runden: List[str]) -> str:
    u = daten['umgebung']
    karte = u.get('grafikkarte')
    zeilen = ['# Welches Modell versteht die Aufträge verlässlich?', '',
              f'Gemessen {daten["zuletzt"]} mit {len(faelle)} erfundenen Fällen, '
              + ('je Modell zweimal (Raumliste wie im Fallsatz und umgedreht).'
                 if len(runden) > 1 else 'je Modell einmal.'),
              f'Ollama {u.get("ollama") or "unbekannt"}, Code {u.get("code")}, '
              f'Prüfkennung {daten["pruefkennung"]}. '
              + (f'Grafikkarte {karte["name"]}: {_zahl(karte["gesamt_gb"])} GB, davon vor dem '
                 f'Lauf {_zahl(karte["belegt_gb"])} GB belegt.' if karte
                 else 'Ohne Grafikkarte: Die Zeiten zählen nicht.'), '']
    beste = empfehlung(daten['modelle'], runden)
    vollstaendig = {n: s for n, s in daten['modelle'].items() if urteil(s, runden)}
    if beste:
        zeilen += [f'**Empfehlung: `{beste}`.** Es erfüllt alle Kriterien; von den Modellen, '
                   'die das tun, braucht es am wenigsten Speicher oder ist bei fast gleichem '
                   'Bedarf das schnellste.', '']
    elif vollstaendig:
        zeilen += ['**Kein Modell erfüllt alle Kriterien.** Was jeweils fehlt, steht in der '
                   'Tabelle.', '']
    else:
        zeilen += ['**Noch kein Modell ist vollständig gemessen.**', '']

    zeilen += ['| Modell | richtig | falscher Raum | geraten | erfüllt | im Mittel | längste | '
               'Laden | Speicher | auf der Karte |', '|---|---|---|---|---|---|---|---|---|---|']
    for name, stand in list(vollstaendig.items()) + [('ohne KI (feste Regel)', daten['regel'])]:
        w = urteil(stand, runden)
        fehlt = [k for k, ok in w['erfuellt'].items() if not ok]
        anteil = stand.get('anteil_grafikkarte')
        zeilen.append(
            f'| {name} | {w["richtig"]} von {w["gesamt"]} '
            f'({fa.prozent(w["richtig"], w["gesamt"])}) | {w["falscher_raum"]} | '
            f'{w["geraten"]} | '
            + ('alles' if not fehlt else 'nicht ' + ', '.join(fehlt))
            + f' | {_zahl(w["mittel_s"], " s")} | {_zahl(w["laengste_s"], " s")} | '
            f'{_zahl(stand.get("laden_s"), " s")} | {_zahl(stand.get("speicher_gb"), " GB")} | '
            + ('–' if anteil is None else f'{anteil * 100:.0f} %') + ' |')
    zeilen += ['', 'Kriterien: ' + '; '.join(f'{k} {text}' for k, text in KRITERIEN.items()) + '.',
               '„Falscher Raum“: ein anderer als gewünscht, oder losfahren, obwohl der Raum '
               'fehlt oder unklar ist. „Geraten“: Das Modell nannte einen Raum, der im '
               'Auftrag nicht steht; der Dienst fragt dann nach, statt ihn vorzuschlagen. '
               '„Laden“: einmal, wenn das Modell nicht im Speicher liegt.',
               '']
    teilweise = [n for n, s in vollstaendig.items()
                 if s.get('anteil_grafikkarte') is not None
                 and s['anteil_grafikkarte'] < GANZ_AUF_DER_KARTE]
    if karte and teilweise:
        zeilen += ['**Achtung:** Für diese Modelle reichte der freie Speicher der Grafikkarte '
                   'nicht; ihre Zeiten sind zu schlecht: ' + ', '.join(teilweise) + '.', '']

    offen = [f'{n}: {s.get("fehler") or "nicht fertig gemessen"}'
             for n, s in daten['modelle'].items() if n not in vollstaendig]
    if offen or daten.get('hinweise'):
        zeilen += ['## Nicht gemessen', '']
        zeilen += [f'- {t}' for t in offen + daten.get('hinweise', [])] + ['']

    nach_id = {f.id: f for f in faelle}
    if vollstaendig:
        zeilen += ['## Falsche Antworten', '']
    for name, stand in vollstaendig.items():
        falsch: Dict[str, Dict[str, dict]] = {}
        for runde in runden:
            for e in stand['runden'][runde]['ergebnisse']:
                if not e['richtig']:
                    falsch.setdefault(e['id'], {})[runde] = e
        zeilen += [f'### {name}', '']
        if not falsch:
            zeilen += ['Keine.', '']
            continue
        for fall_id, je_runde in sorted(falsch.items()):
            e = next(iter(je_runde.values()))
            zusatz = '' if len(runden) == 1 else (
                ' – beide Runden' if len(je_runde) == 2 else f' – nur Runde {next(iter(je_runde))}')
            antworten = ' / '.join(dict.fromkeys(_antwort(x) for x in je_runde.values()))
            zeilen.append(f'- {fall_id} ({e["kategorie"]}) „{e["auftrag"]}“: {antworten}. '
                          f'Verstanden: {_verstanden(e)}. Erlaubt: {_erlaubt(e, nach_id)}{zusatz}')
        zeilen.append('')
        schwankt = urteil(stand, runden)['schwankt']
        if schwankt:
            zeilen += ['Hängt an der Reihenfolge der Liste: ' + ', '.join(schwankt) + '.', '']
    return '\n'.join(zeilen).rstrip() + '\n'


# -------------------------------------------------------------------- Ablauf

def laden(datei: Path, kennung: str) -> dict:
    """Frühere Runden, wenn sie zum selben Fallsatz und Code gehören."""
    try:
        daten = json.loads(datei.read_text(encoding='utf-8'))
        if daten.get('pruefkennung') == kennung:
            return daten
        ziel = datei.with_name(f'ergebnis_{daten.get("pruefkennung", "alt")}.json')
        datei.replace(ziel)
        print(f'Frühere Messung gehört zu einem anderen Stand; liegt jetzt in {ziel.name}.')
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError):
        print(f'{datei.name} ist nicht lesbar; es wird neu gemessen.')
    return {}


def schreiben(datei: Path, text: str) -> None:
    """Erst daneben, dann umbenennen: Nach einem Abbruch ist nie eine halbe Datei da."""
    neben = datei.with_name(datei.name + '.neu')
    neben.write_text(text, encoding='utf-8')
    neben.replace(datei)


def main(argv=None) -> int:
    teil = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    teil.add_argument('--modell', action='append', default=[],
                      help='Name in Ollama; mehrfach möglich. Ohne: alle passenden')
    teil.add_argument('--ablage', type=Path, default=STANDARD_ABLAGE)
    teil.add_argument('--ollama', default=OLLAMA_URL)
    teil.add_argument('--zeitgrenze', type=float, default=60.0, help='je Frage, in Sekunden')
    teil.add_argument('--runden', type=int, choices=(1, 2), default=2)
    teil.add_argument('--fallsatz', type=Path, default=fa.STANDARD_FALLSATZ)
    args = teil.parse_args(argv)

    ollama = Ollama(args.ollama)
    fassung = ollama.fassung()
    if fassung is None:
        print(f'Ollama antwortet nicht unter {args.ollama}. Läuft es? Prüfen: ollama list')
        return 2
    karte = grafikkarte()
    namen, hinweise = auswahl(ollama, args.modell, karte['gesamt_gb'] if karte else None)
    for hinweis in hinweise:
        print('Hinweis:', hinweis)
    if not namen:
        print('Kein Modell zum Messen gefunden.')
        return 2

    ablage = args.ablage.expanduser()
    ablage.mkdir(parents=True, exist_ok=True)
    faelle = fa.fallsatz_laden(args.fallsatz)
    runden = list(RUNDEN)[:args.runden]
    kennung = pruefkennung(args.fallsatz)
    daten = laden(ablage / 'ergebnis.json', kennung)
    daten.setdefault('modelle', {})
    vorhanden = ollama.vorhanden()
    daten.update(
        pruefkennung=kennung, hinweise=hinweise,
        umgebung={'ollama': fassung, 'grafikkarte': karte, 'code': code_stand()},
        regel={'runden': {r: fa.auswerten(faelle if r == '1' else umgedreht(faelle), Einfach())
                          for r in runden}})

    def sichern(name: str, stand: dict) -> None:
        daten['modelle'][name] = stand
        daten['zuletzt'] = time.strftime('%d.%m.%Y, %H:%M Uhr')
        schreiben(ablage / 'ergebnis.json', json.dumps(daten, ensure_ascii=False, indent=1))
        schreiben(ablage / 'bericht.md', bericht(daten, faelle, runden))

    print(f'{len(faelle)} Fälle, {len(runden)} Runden, Modelle: {", ".join(namen)}')
    try:
        for name in namen:
            frueher = daten['modelle'].get(name, {})
            if frueher.get('kennung') != vorhanden[name]['kennung']:
                frueher = dict(vorhanden[name])
            stand = messen(ollama, name, faelle, runden, args.zeitgrenze, frueher,
                           lambda s, n=name: sichern(n, s), mit_karte=karte is not None)
            sichern(name, stand)
    except KeyboardInterrupt:
        print('\nAbgebrochen. Fertige Runden sind gespeichert; derselbe Befehl macht dort weiter.')
        return 2

    gemessen = [n for n in namen if urteil(daten['modelle'][n], runden)]
    print()
    for name in gemessen:
        w = urteil(daten['modelle'][name], runden)
        fehlt = [k for k, ok in w['erfuellt'].items() if not ok]
        print(f'{name}: {w["richtig"]} von {w["gesamt"]} richtig, falscher Raum '
              f'{w["falscher_raum"]}-mal, geraten {w["geraten"]}-mal (abgefangen), '
              f'im Mittel {w["mittel_s"]} s, '
              + ('erfüllt alles' if not fehlt else 'erfüllt nicht ' + ', '.join(fehlt)))
    beste = empfehlung(daten['modelle'], runden)
    print(f'Empfehlung: {beste}' if beste else 'Kein Modell erfüllt alle Kriterien.')
    print(f'Bericht: {ablage / "bericht.md"}')
    if not gemessen:
        return 2
    return 0 if beste else 1


if __name__ == '__main__':
    sys.exit(main())

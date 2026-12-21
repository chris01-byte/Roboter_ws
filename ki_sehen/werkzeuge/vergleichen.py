#!/usr/bin/env python3
"""Modelle vergleichen (Stufe S-1): Welcher Sucher, welcher Prüfer?

Lässt Erkennungsmodelle über einen Bildsatz laufen (Fotos der Mastkamera mit
eingezeichneten Gegenständen) und misst die Kriterien B1, B2, B4 und B5.
Kein Roboter, kein ROS nötig. Die Fotos bleiben auf diesem Rechner.

Beispiele (im Ordner des Repositorys)::

    # der Sucher von heute
    python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --sucher yoloworld:yolov8s-worldv2.pt

    # mehrere Sucher und Prüfer, jedes Paar wird mit ausgewertet
    python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 \\
        --sucher yoloworld:yolov8s-worldv2.pt --sucher yoloworld:yolov8l-worldv2.pt \\
        --sucher yoloe:yoloe-26l-seg.pt \\
        --pruefer gdino:tiny --pruefer llmdet:base \\
        --ergebnis ~/amadeus_bilder/s1_ergebnis.json

    # ohne Grafikkarte nur neu auswerten (liest die gespeicherten Läufe)
    python3 ki_sehen/werkzeuge/vergleichen.py ~/amadeus_bilder/s1 --sucher ... --nur-auswerten

    # Probe ohne Modell und ohne Fotos
    python3 ki_sehen/werkzeuge/vergleichen.py ki_sehen/beispiel --sucher attrappe

Kriterien (KONZEPT, Abschnitt „Messen“; Grenzen vor dem Lauf festgelegt):
    B1  Gegenstand im Bild: gefunden            mindestens 90 %, nah (bis 2 m) und fern getrennt
    B2  Gegenstand nicht im Bild: kein Treffer  höchstens 1 von 50 Bildern mit falschem Treffer
    B4  Zeit je Bild                            Sucher bis 0,5 s, Prüfer bis 3 s
    B5  Grafikspeicher                          Planer, Sucher und Prüfer zusammen bis 20 GB
B3 (Ort gegen das Maßband) folgt in Stufe S-2 am Roboter.

Die Schwelle jedes Modells wird gesucht: die kleinste, die B2 einhält.

Rückgabewert: 0, wenn mindestens ein Sucher allein oder ein Paar die
Kriterien belegt erfüllt (B1 für nah und fern, B2 mit mindestens 50 Bildern
ohne Gegenstand), sonst 1.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen import SCHEMA_VERSION  # noqa: E402
from sehen.bildsatz import Bildsatz, BildsatzFehler, im_repository, lesen  # noqa: E402
from sehen.modelle import (Modell, ModellFehler, gemessen, grafikkarte, modell_aus_angabe,  # noqa: E402
                           speicher_ruecksetzen, speicher_spitze_mib)
from sehen.treffer import (Grenzen, PaarErgebnis, Treffer, Zaehlung, b1_eingehalten,  # noqa: E402
                           b2_belegt, b2_eingehalten, iou, paar_suchen, schwelle_suchen, treffer_regeln,
                           zaehlen, zeit_kennzahlen)

ABBRUCH_NACH_FEHLERN = 3      # scheitern die ersten Bilder alle, liegt es am Modell


@dataclass
class Lauf:
    """Was ein Modell auf dem Bildsatz geliefert hat."""
    modell: dict
    woerter: List[str]
    treffer: Dict[str, List[Treffer]] = field(default_factory=dict)
    sekunden: Dict[str, float] = field(default_factory=dict)
    fehler: Dict[str, str] = field(default_factory=dict)
    speicher_mib: Optional[float] = None
    grafikkarte: Optional[str] = None

    def als_daten(self) -> dict:
        return {
            'schema_version': SCHEMA_VERSION, 'modell': self.modell, 'woerter': self.woerter,
            'speicher_mib': self.speicher_mib, 'grafikkarte': self.grafikkarte, 'fehler': self.fehler,
            'bilder': {datei: {'s': round(self.sekunden.get(datei, 0.0), 4),
                               'treffer': [[t.klasse, round(t.wert, 4)] + [round(v, 1) for v in t.rahmen]
                                           for t in liste]}
                       for datei, liste in self.treffer.items()},
        }


def lauf_aus_daten(daten: dict) -> Lauf:
    lauf = Lauf(modell=daten['modell'], woerter=list(daten['woerter']),
                speicher_mib=daten.get('speicher_mib'), grafikkarte=daten.get('grafikkarte'),
                fehler=dict(daten.get('fehler', {})))
    for datei, eintrag in daten['bilder'].items():
        lauf.sekunden[datei] = float(eintrag['s'])
        lauf.treffer[datei] = [Treffer(t[0], float(t[1]), tuple(float(v) for v in t[2:6]))
                               for t in eintrag['treffer']]
    return lauf


def ablage_datei(ablage: Path, angabe: str) -> Path:
    return ablage / ('lauf_' + re.sub(r'[^A-Za-z0-9_.@-]+', '_', angabe) + '.json')


def lauf_laden(pfad: Path, modell: Modell, woerter: List[str]) -> Optional[Lauf]:
    """Gespeicherten Lauf lesen. Passt er nicht zu Modell und Wortliste, gilt er nicht."""
    try:
        daten = json.loads(pfad.read_text(encoding='utf-8'))
        if daten.get('schema_version') != SCHEMA_VERSION:
            return None
        lauf = lauf_aus_daten(daten)
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None
    if lauf.woerter != woerter or lauf.modell.get('angabe') != modell.angabe:
        return None
    return lauf


def lauf_ausfuehren(modell: Modell, bildsatz: Bildsatz, vorhanden: Optional[Lauf] = None,
                    melde=None) -> Lauf:
    """Das Modell über alle geprüften Bilder laufen lassen, die noch fehlen."""
    woerter = bildsatz.woerter()
    lauf = vorhanden or Lauf(modell=modell.beschreibung(), woerter=woerter)
    offen = [b for b in bildsatz.gepruefte() if b.datei not in lauf.treffer]
    if not offen:
        return lauf
    wort_zu_klasse = bildsatz.wort_zu_klasse()
    if modell.nutzt_grafikkarte:
        speicher_ruecksetzen()
    modell.vorbereiten(woerter)
    try:
        fehler_am_anfang = 0
        for nummer, bild in enumerate(offen, 1):
            try:
                roh, sekunden = gemessen(modell, bildsatz.ordner / bild.datei)
            except ModellFehler:
                raise
            except Exception as fehler:                     # ein Bild darf scheitern
                lauf.fehler[bild.datei] = f'{type(fehler).__name__}: {fehler}'[:200]
                if nummer <= ABBRUCH_NACH_FEHLERN:
                    fehler_am_anfang += 1
                    if fehler_am_anfang == ABBRUCH_NACH_FEHLERN:
                        raise ModellFehler(f'{modell.angabe} scheitert an den ersten Bildern: '
                                           f'{lauf.fehler[bild.datei]}') from None
                continue
            lauf.fehler.pop(bild.datei, None)
            lauf.sekunden[bild.datei] = sekunden
            lauf.treffer[bild.datei] = [
                Treffer(wort_zu_klasse[wort], wert,
                        (max(0.0, rahmen[0]), max(0.0, rahmen[1]),
                         min(float(bild.breite), rahmen[2]), min(float(bild.hoehe), rahmen[3])))
                for wort, wert, rahmen in roh if wort in wort_zu_klasse]
            if melde and (nummer % 25 == 0 or nummer == len(offen)):
                melde(f'  {modell.angabe}: Bild {nummer}/{len(offen)}')
        # Speicher nur bei Modellen auf der Grafikkarte; sonst stünde dort
        # 0 MiB oder der Speicher eines anderen Modells im selben Prozess.
        spitze = speicher_spitze_mib() if modell.nutzt_grafikkarte else None
        if spitze is not None:
            lauf.speicher_mib = spitze
            lauf.grafikkarte = grafikkarte()
    finally:
        modell.schliessen()
    return lauf


# ---------------------------------------------------------------- Urteil

def _zeiten(lauf: Lauf, bildsatz: Bildsatz) -> Optional[dict]:
    return zeit_kennzahlen([lauf.sekunden[b.datei] for b in bildsatz.gepruefte()
                            if b.datei in lauf.sekunden])


def urteil(z: Zaehlung, grenzen: Grenzen, zeit_ok: Optional[bool], speicher_ok: Optional[bool]) -> dict:
    """Kriterien zu einer Zählung. None heißt: nicht messbar (keine Daten)."""
    b1 = b1_eingehalten(z, grenzen)
    baender_mit_daten = [v for v in b1.values() if v is not None]
    b2 = b2_eingehalten(z, grenzen)
    belegt = b2_belegt(z, grenzen)
    vorlaeufig = (bool(baender_mit_daten) and all(baender_mit_daten) and b2
                  and zeit_ok is not False and speicher_ok is not False)
    # „erfüllt“ heißt belegt: B1 für nah und fern gemessen, B2 mit genug Bildern.
    erfuellt = vorlaeufig and belegt and b1['nah'] is True and b1['fern'] is True
    return {'B1_nah': b1['nah'], 'B1_fern': b1['fern'], 'B2': b2, 'B2_belegt': belegt,
            'B4': zeit_ok, 'B5': speicher_ok, 'vorlaeufig': vorlaeufig, 'erfuellt': erfuellt}


def einzeln_auswerten(lauf: Lauf, bildsatz: Bildsatz, grenzen: Grenzen, rolle: str,
                      heute: Optional[float]) -> dict:
    z = schwelle_suchen(bildsatz, lauf.treffer, grenzen)
    zeit = _zeiten(lauf, bildsatz)
    grenze_s = grenzen.b4_sucher_s if rolle == 'sucher' else grenzen.b4_pruefer_s
    zeit_ok = None if zeit is None else zeit['mittel_s'] <= grenze_s
    ergebnis = {
        'rolle': rolle, 'modell': lauf.modell, 'zaehlung': z.als_daten(), 'zeit': zeit,
        'zeit_grenze_s': grenze_s, 'speicher_mib': lauf.speicher_mib, 'grafikkarte': lauf.grafikkarte,
        'bilder_mit_fehler': len(lauf.fehler),
        'kriterien': urteil(z, grenzen, zeit_ok, None),
    }
    if heute is not None:
        ergebnis['heute'] = zaehlen(bildsatz, lauf.treffer, heute, grenzen).als_daten()
    return ergebnis


def paar_auswerten(sucher: Lauf, pruefer: Lauf, bildsatz: Bildsatz, grenzen: Grenzen) -> dict:
    paar: PaarErgebnis = paar_suchen(bildsatz, sucher.treffer, pruefer.treffer, grenzen)
    zeit_s, zeit_p = _zeiten(sucher, bildsatz), _zeiten(pruefer, bildsatz)
    zeit_ok = None
    zeit = None
    if zeit_s and zeit_p:
        zeit_ok = zeit_s['mittel_s'] <= grenzen.b4_sucher_s and zeit_p['mittel_s'] <= grenzen.b4_pruefer_s
        bilder = max(1, len(bildsatz.gepruefte()))
        zeit = {'sucher_s': zeit_s['mittel_s'], 'pruefer_s': zeit_p['mittel_s'],
                'im_schnitt_s': round(zeit_s['mittel_s'] + zeit_p['mittel_s'] * paar.aufrufe / bilder, 4)}
    speicher_gb = None
    speicher_ok = None
    if sucher.speicher_mib is not None and pruefer.speicher_mib is not None:
        speicher_gb = round((sucher.speicher_mib + pruefer.speicher_mib) / 1024 + grenzen.planer_gb, 2)
        speicher_ok = speicher_gb <= grenzen.b5_gb
    return {
        'rolle': 'paar', 'sucher': sucher.modell, 'pruefer': pruefer.modell,
        'schwelle_sucher': paar.schwelle_sucher, 'schwelle_pruefer': paar.schwelle_pruefer,
        'zaehlung': paar.zaehlung.als_daten(), 'pruefer_aufrufe': paar.aufrufe, 'zeit': zeit,
        'speicher_mit_planer_gb': speicher_gb,
        'kriterien': urteil(paar.zaehlung, grenzen, zeit_ok, speicher_ok),
    }


# ---------------------------------------------------------------- Bericht

def de(zahl: float, stellen: int = 2) -> str:
    return f'{zahl:.{stellen}f}'.replace('.', ',')


def _marke(wert: Optional[bool]) -> str:
    return 'offen' if wert is None else ('ja   ' if wert else 'NEIN ')


def _zeile(name: str, wert: Optional[bool], text: str) -> str:
    return f'    {name:<32} {_marke(wert)} {text}'


def _anteil(z: dict, name: str) -> str:
    vorhanden = z['vorhanden'][name]
    if not vorhanden:
        return 'keine Bilder'
    gefunden = z['gefunden'][name]
    return f'{gefunden}/{vorhanden} ({gefunden * 100 / vorhanden:.0f} %)'


def _zeilen_zaehlung(z: dict, k: dict, grenzen: Grenzen) -> List[str]:
    zeilen = [
        _zeile(f'B1 gefunden, nah (bis {de(grenzen.nah_bis_m, 1)} m)', k['B1_nah'], _anteil(z, 'nah')),
        _zeile('B1 gefunden, fern', k['B1_fern'], _anteil(z, 'fern')),
    ]
    if z['vorhanden']['ohne_angabe']:
        zeilen.append(f'       ohne Entfernungsangabe: {_anteil(z, "ohne_angabe")}')
    b2 = _zeile('B2 nichts erfunden', k['B2'], f'{z["bilder_ohne_falsch"]} von {z["bilder_ohne"]} '
                'Bildern ohne Gegenstand mit falschem Treffer')
    if k['B2'] and not k['B2_belegt']:
        b2 += f' (nicht belegt: nötig sind {grenzen.b2_mindestbilder} solche Bilder)'
    zeilen.append(b2)
    if z['je_entfernung']:
        teile = [f'{m.replace(".", ",")} m {g}/{v}' for m, (g, v) in z['je_entfernung'].items()]
        zeilen.append('       nach Entfernung: ' + ' · '.join(teile))
    if z['fehltreffer_mit']:
        zeilen.append(f'       dazu {z["fehltreffer_mit"]} falsche Treffer in Bildern mit Gegenstand')
    return zeilen


def _name(modell: dict) -> str:
    return modell.get('angabe') or f'{modell.get("art")}:{modell.get("name")}'


def bericht_einzeln(e: dict, grenzen: Grenzen) -> List[str]:
    rolle = 'Sucher' if e['rolle'] == 'sucher' else 'Prüfer (allein als Erkenner)'
    zeilen = [f'== {rolle} {_name(e["modell"])}',
              f'  Schwelle {de(e["zaehlung"]["schwelle"])}: die kleinste, die B2 einhält'
              if e['kriterien']['B2'] else
              f'  Schwelle {de(e["zaehlung"]["schwelle"])}: keine Schwelle hält B2 ein, dies ist die beste']
    zeilen += _zeilen_zaehlung(e['zaehlung'], e['kriterien'], grenzen)
    if e['zeit']:
        zeilen.append(_zeile(f'B4 Zeit je Bild bis {de(e["zeit_grenze_s"], 1)} s', e['kriterien']['B4'],
                             f'Mittel {de(e["zeit"]["mittel_s"], 3)} s, 95 % unter {de(e["zeit"]["p95_s"], 3)} s'))
    if e['speicher_mib'] is not None:
        zeilen.append(f'       Grafikspeicher {de(e["speicher_mib"] / 1024)} GB ({e["grafikkarte"]})')
    else:
        zeilen.append('       Grafikspeicher nicht gemessen (Lauf ohne Grafikkarte)')
    if e['bilder_mit_fehler']:
        zeilen.append(f'       {e["bilder_mit_fehler"]} Bilder ließen sich nicht auswerten')
    if 'heute' in e:
        h = e['heute']
        zeilen.append(f'  zum Vergleich bei Schwelle {de(h["schwelle"])} (Einstellung im Knoten heute): '
                      f'nah {_anteil(h, "nah")}, fern {_anteil(h, "fern")}, '
                      f'falsch {h["bilder_ohne_falsch"]} von {h["bilder_ohne"]}')
    return zeilen


def bericht_paar(e: dict, grenzen: Grenzen, bilder: int) -> List[str]:
    zeilen = [f'== Paar {_name(e["sucher"])} + {_name(e["pruefer"])}',
              f'  Schwellen: Sucher {de(e["schwelle_sucher"])}, Prüfer {de(e["schwelle_pruefer"])}']
    zeilen += _zeilen_zaehlung(e['zaehlung'], e['kriterien'], grenzen)
    if e['zeit']:
        zeilen.append(_zeile('B4 Zeit', e['kriterien']['B4'],
                             f'Sucher {de(e["zeit"]["sucher_s"], 3)} s, Prüfer {de(e["zeit"]["pruefer_s"], 3)} s, '
                             f'im Schnitt {de(e["zeit"]["im_schnitt_s"], 3)} s je Bild'))
    zeilen.append(f'       der Prüfer wird auf {e["pruefer_aufrufe"]} von {bilder} Bildern gefragt')
    if e['speicher_mit_planer_gb'] is not None:
        zeilen.append(_zeile(f'B5 Speicher bis {de(grenzen.b5_gb, 0)} GB', e['kriterien']['B5'],
                             f'{de(e["speicher_mit_planer_gb"])} GB mit Planer ({de(grenzen.planer_gb, 1)} GB)'))
    else:
        zeilen.append(_zeile('B5 Speicher', None, 'nicht gemessen (Lauf ohne Grafikkarte)'))
    return zeilen


def _guete(e: dict) -> tuple:
    z = e['zaehlung']
    anteile = [z['gefunden'][n] / z['vorhanden'][n] for n in ('nah', 'fern') if z['vorhanden'][n]]
    zeit = e['zeit'] or {}
    return (min(anteile) if anteile else 0.0, sum(z['gefunden'].values()),
            -(zeit.get('mittel_s') or zeit.get('im_schnitt_s') or 0.0))


def pruefer_als_sucher(einzeln: List[dict], b4_sucher_s: float) -> List[dict]:
    """Prüfer, die allein alle Kriterien erfüllen und dabei auch schnell genug
    für den Sucher sind. Sie können ohne Sucher arbeiten."""
    return sorted((e for e in einzeln if e['rolle'] == 'pruefer' and e['kriterien']['erfuellt']
                   and e['zeit'] and e['zeit']['mittel_s'] <= b4_sucher_s), key=_guete, reverse=True)


def empfehlung(einzeln: List[dict], paare: List[dict], bildsatz_zahlen: dict, grenzen: Grenzen) -> List[str]:
    zeilen = ['== Ergebnis']
    sucher = [e for e in einzeln if e['rolle'] == 'sucher']
    gute_sucher = sorted((e for e in sucher if e['kriterien']['erfuellt']), key=_guete, reverse=True)
    gute_paare = sorted((e for e in paare if e['kriterien']['erfuellt']), key=_guete, reverse=True)
    allein = pruefer_als_sucher(einzeln, grenzen.b4_sucher_s)
    if gute_sucher:
        zeilen.append(f'  Ein Sucher allein erfüllt die Kriterien: {_name(gute_sucher[0]["modell"])} '
                      f'bei Schwelle {de(gute_sucher[0]["zaehlung"]["schwelle"])}.')
    if allein:
        zeilen.append(f'  Ein Prüfer erfüllt allein alle Kriterien, auch die Zeitgrenze des Suchers '
                      f'({de(grenzen.b4_sucher_s, 1)} s): {_name(allein[0]["modell"])} bei Schwelle '
                      f'{de(allein[0]["zaehlung"]["schwelle"])}, {de(allein[0]["zeit"]["mittel_s"], 3)} s je Bild. '
                      'Er kann ohne Sucher arbeiten.')
    if gute_paare:
        bestes = gute_paare[0]
        zeilen.append(f'  Bestes Paar: {_name(bestes["sucher"])} + {_name(bestes["pruefer"])} '
                      f'(Schwellen {de(bestes["schwelle_sucher"])} und {de(bestes["schwelle_pruefer"])}).')
    vorlaeufige = sorted((e for e in sucher + paare if e['kriterien']['vorlaeufig']
                          and not e['kriterien']['erfuellt']), key=_guete, reverse=True)
    if gute_sucher or gute_paare or allein:
        pass
    elif vorlaeufige:
        bester = vorlaeufige[0]
        name = (_name(bester['modell']) if bester['rolle'] == 'sucher'
                else f'{_name(bester["sucher"])} + {_name(bester["pruefer"])}')
        zeilen.append(f'  Vorläufig gut, aber noch nicht belegt: {name}. Der Bildsatz ist dafür zu klein.')
    else:
        alle = sorted(sucher + paare, key=_guete, reverse=True)
        if alle:
            naechster = alle[0]
            name = (_name(naechster['modell']) if naechster['rolle'] == 'sucher'
                    else f'{_name(naechster["sucher"])} + {_name(naechster["pruefer"])}')
            fehlt = [n for n in ('B1_nah', 'B1_fern', 'B2', 'B4', 'B5') if naechster['kriterien'][n] is False]
            zeilen.append(f'  Kein Modell erfüllt alle Kriterien. Am nächsten: {name}. '
                          f'Es fehlt: {", ".join(f.replace("_", " ") for f in fehlt) or "Daten"}.')
    if bildsatz_zahlen['ohne_ziel'] < grenzen.b2_mindestbilder:
        zeilen.append(f'  Achtung: nur {bildsatz_zahlen["ohne_ziel"]} Bilder ohne Gegenstand. B2 ist erst mit '
                      f'{grenzen.b2_mindestbilder} solchen Bildern belegt.')
    if bildsatz_zahlen['nah'] == 0 or bildsatz_zahlen['fern'] == 0:
        zeilen.append('  Achtung: Es fehlen Bilder für nah oder für fern. B1 braucht beides.')
    return zeilen


def bildsatz_zahlen(bildsatz: Bildsatz, grenzen: Grenzen) -> dict:
    ziele = set(bildsatz.ziele())
    gepruefte = bildsatz.gepruefte()
    mit = [b for b in gepruefte if any(o.klasse in ziele for o in b.objekte)]
    return {
        'bilder': len(bildsatz.bilder), 'geprueft': len(gepruefte), 'mit_ziel': len(mit),
        'ohne_ziel': len(gepruefte) - len(mit),
        'nah': sum(1 for b in mit if b.entfernung_m is not None and b.entfernung_m <= grenzen.nah_bis_m),
        'fern': sum(1 for b in mit if b.entfernung_m is not None and b.entfernung_m > grenzen.nah_bis_m),
        'ziele': sorted(ziele), 'woerter': bildsatz.woerter(), 'kamera': bildsatz.kamera,
    }


def nachzupruefen(bildsatz: Bildsatz, laeufe: Dict[str, Lauf], grenzen: Grenzen,
                  anzahl: int, ab_wert: float = 0.35) -> List[dict]:
    """Bilder, deren Beschriftung zu prüfen ist: Dort ist keine Tasse
    eingezeichnet, aber Modelle sehen sicher eine.

    Ein einziges solches Bild mit sehr hohem Wert zwingt die Schwelle aller
    Modelle nach oben (B2), und dann finden sie kaum noch etwas. Ist dort doch
    eine Tasse, fehlt ein Rahmen oder er trägt den falschen Namen. Sortiert
    nach der Zahl der Modelle, die sich einig sind, dann nach dem Wert.
    """
    ziele = set(bildsatz.ziele())
    eintraege = []
    for bild in bildsatz.gepruefte():
        if any(o.klasse in ziele for o in bild.objekte):
            continue
        werte: Dict[str, float] = {}
        auf_rahmen = set()
        for angabe, lauf in laeufe.items():
            treffer = [t for t in lauf.treffer.get(bild.datei, ()) if t.klasse in ziele]
            if not treffer:
                continue
            bester = max(treffer, key=lambda t: t.wert)
            if bester.wert < ab_wert:
                continue
            werte[angabe] = round(bester.wert, 3)
            auf_rahmen.update(o.klasse for o in bild.objekte
                              if iou(o.rahmen, bester.rahmen) >= grenzen.iou_mindestens)
        if werte:
            eintraege.append({'datei': bild.datei, 'modelle': len(werte), 'hoechster': max(werte.values()),
                              'werte': werte, 'auf_rahmen': sorted(auf_rahmen)})
    eintraege.sort(key=lambda e: (-e['modelle'], -e['hoechster'], e['datei']))
    return eintraege[:anzahl]


def bericht_nachpruefen(eintraege: List[dict], modelle: int) -> List[str]:
    zeilen = ['== Zum Nachprüfen: Fotos ohne eingezeichnete Tasse, in denen Modelle sicher eine sehen',
              '  In beschriften.py öffnen (Feld „Zu Foto“). Steht dort doch eine Tasse, Rahmen ergänzen',
              '  oder den Namen auf „Tasse“ ändern. Danach mit --nur-auswerten neu auswerten.']
    if not eintraege:
        zeilen.append('  keine')
    for e in eintraege:
        text = f'  {e["datei"]}: {e["modelle"]} von {modelle} Modellen, höchster Wert {de(e["hoechster"])}'
        if e['auf_rahmen']:
            text += ', liegt auf dem Rahmen „' + '“, „'.join(e['auf_rahmen']) + '“'
        zeilen.append(text)
    return zeilen


def regeln_text(regeln: dict) -> str:
    teile = []
    if regeln.get('grau'):
        teile.append('Tassen-Treffer auf „' + '“, „'.join(regeln['grau'])
                     + '“ zählen weder als Fund noch als Fehler')
    if regeln.get('eine_klasse_je_ort'):
        teile.append('je Ort zählt nur der stärkste Treffer, gleich welcher Klasse')
    return ' · '.join(teile) if teile else 'streng (jeder Tassen-Treffer außerhalb eines Tassen-Rahmens ist falsch)'


def bericht(ergebnis: dict, grenzen: Grenzen) -> str:
    zahlen = ergebnis['bildsatz']
    zeilen = [f'Bildsatz {ergebnis["ordner"]}: {zahlen["geprueft"]} geprüfte Bilder '
              f'({zahlen["mit_ziel"]} mit {", ".join(zahlen["ziele"])}, {zahlen["ohne_ziel"]} ohne; '
              f'nah {zahlen["nah"]}, fern {zahlen["fern"]})',
              f'Suchwörter: {", ".join(zahlen["woerter"])}',
              'Regeln: ' + regeln_text(ergebnis.get('regeln', {}))]
    if zahlen['bilder'] > zahlen['geprueft']:
        zeilen.append(f'{zahlen["bilder"] - zahlen["geprueft"]} Bilder sind noch nicht beschriftet und zählen nicht mit.')
    for e in ergebnis['einzeln']:
        zeilen += bericht_einzeln(e, grenzen)
    for e in ergebnis['paare']:
        zeilen += bericht_paar(e, grenzen, zahlen['geprueft'])
    zeilen += empfehlung(ergebnis['einzeln'], ergebnis['paare'], zahlen, grenzen)
    if 'nachpruefen' in ergebnis:
        zeilen += bericht_nachpruefen(ergebnis['nachpruefen'], len(ergebnis['einzeln']))
    return '\n'.join(zeilen)


# ---------------------------------------------------------------- Ablauf

def vergleichen(bildsatz: Bildsatz, sucher: List[str], pruefer: List[str], ablage: Path,
                grenzen: Grenzen = Grenzen(), neu: bool = False, nur_auswerten: bool = False,
                heute: Optional[float] = None, melde=None, nachpruefen: int = 0,
                grau: Sequence[str] = (), eine_klasse: bool = False) -> dict:
    woerter = bildsatz.woerter()
    laeufe: Dict[str, Lauf] = {}
    rollen: Dict[str, str] = {}
    for rolle, angaben in (('sucher', sucher), ('pruefer', pruefer)):
        for angabe in angaben:
            modell = modell_aus_angabe(angabe, bildsatz)
            if modell.angabe in laeufe:
                continue
            pfad = ablage_datei(ablage, modell.angabe)
            vorhanden = None if neu else lauf_laden(pfad, modell, woerter)
            if nur_auswerten:
                if vorhanden is None:
                    raise ModellFehler(f'{modell.angabe}: kein gespeicherter Lauf in {ablage}')
                lauf = vorhanden
            else:
                lauf = lauf_ausfuehren(modell, bildsatz, vorhanden, melde)
                ablage.mkdir(parents=True, exist_ok=True)
                pfad.write_text(json.dumps(lauf.als_daten(), ensure_ascii=False) + '\n', encoding='utf-8')
            laeufe[modell.angabe] = lauf
            rollen[modell.angabe] = rolle
    # Auswerteregeln wirken nur auf die Zählung; die gespeicherten Läufe bleiben roh.
    laeufe = {angabe: replace(lauf, treffer=treffer_regeln(bildsatz, lauf.treffer, grau, eine_klasse, grenzen))
              for angabe, lauf in laeufe.items()}
    einzeln = [einzeln_auswerten(lauf, bildsatz, grenzen, rollen[angabe],
                                 heute if rollen[angabe] == 'sucher' else None)
               for angabe, lauf in laeufe.items()]
    paare = [paar_auswerten(laeufe[s], laeufe[p], bildsatz, grenzen)
             for s in laeufe if rollen[s] == 'sucher' for p in laeufe if rollen[p] == 'pruefer']
    ergebnis = {'schema_version': SCHEMA_VERSION, 'ordner': str(bildsatz.ordner),
                'bildsatz': bildsatz_zahlen(bildsatz, grenzen),
                'grenzen': grenzen.__dict__, 'einzeln': einzeln, 'paare': paare,
                'regeln': {'grau': list(grau), 'eine_klasse_je_ort': eine_klasse}}
    if nachpruefen > 0:
        ergebnis['nachpruefen'] = nachzupruefen(bildsatz, laeufe, grenzen, nachpruefen)
    return ergebnis


def brauchbar(ergebnis: dict) -> bool:
    return any(e['kriterien']['erfuellt'] for e in ergebnis['einzeln'] if e['rolle'] == 'sucher') \
        or any(e['kriterien']['erfuellt'] for e in ergebnis['paare']) \
        or bool(pruefer_als_sucher(ergebnis['einzeln'], ergebnis['grenzen']['b4_sucher_s']))


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description='Erkennungsmodelle auf einem Bildsatz vergleichen (Stufe S-1).')
    p.add_argument('bildsatz', help='Ordner mit Fotos und bildsatz.json')
    p.add_argument('--sucher', action='append', default=[], metavar='MODELL',
                   help='schnelles Modell für jedes Bild; mehrfach möglich, z. B. yoloworld:yolov8s-worldv2.pt')
    p.add_argument('--pruefer', action='append', default=[], metavar='MODELL',
                   help='genaues Modell für den zweiten Blick; mehrfach möglich, z. B. gdino:tiny')
    p.add_argument('--ablage', help='Ordner für die gespeicherten Läufe (Vorgabe: BILDSATZ/laeufe)')
    p.add_argument('--neu', action='store_true', help='gespeicherte Läufe nicht verwenden')
    p.add_argument('--nur-auswerten', action='store_true', help='kein Modell starten, nur gespeicherte Läufe auswerten')
    p.add_argument('--heute', type=float, default=0.35, metavar='SCHWELLE',
                   help='Schwelle des Knotens von heute, zum Vergleich (Vorgabe 0,35)')
    p.add_argument('--iou', type=float, default=Grenzen.iou_mindestens,
                   help='nötige Überdeckung von Treffer und Gegenstand (Vorgabe 0,3)')
    p.add_argument('--nah-bis', type=float, default=Grenzen.nah_bis_m, metavar='M',
                   help='bis zu dieser Entfernung zählt ein Bild als nah (Vorgabe 2,0 m)')
    p.add_argument('--planer-gb', type=float, default=Grenzen.planer_gb,
                   help='Grafikspeicher des Planers für B5 (Vorgabe 7,6 GB)')
    p.add_argument('--ergebnis', help='Ergebnis zusätzlich als JSON in diese Datei schreiben')
    p.add_argument('--grau', action='append', default=[], metavar='KLASSE',
                   help='Tassen-Treffer auf Rahmen dieser Klasse zählen weder als Fund noch als Fehler, '
                        'z. B. --grau Glas; mehrfach möglich')
    p.add_argument('--eine-klasse-je-ort', action='store_true',
                   help='je Ort zählt nur der stärkste Treffer, gleich welcher Klasse')
    p.add_argument('--nachpruefen', type=int, default=0, metavar='N',
                   help='die N Fotos ohne eingezeichnete Tasse nennen, in denen Modelle am sichersten eine sehen')
    p.add_argument('--leise', action='store_true', help='keinen Fortschritt melden')
    a = p.parse_args(argv)

    if not a.sucher:
        p.error('mindestens ein --sucher ist nötig, z. B. --sucher yoloworld:yolov8s-worldv2.pt')
    if not 0.05 <= a.iou <= 0.95:
        p.error('--iou zwischen 0,05 und 0,95')
    try:
        bildsatz = lesen(Path(a.bildsatz))
    except BildsatzFehler as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    if not bildsatz.gepruefte():
        print('Fehler: Noch kein Bild ist beschriftet. Zuerst ki_sehen/werkzeuge/beschriften.py starten.',
              file=sys.stderr)
        return 2
    for name in a.grau:
        klasse = bildsatz.klasse(name)
        if klasse is None:
            print(f'Fehler: --grau {name}: keine Klasse des Bildsatzes. Möglich: '
                  f'{", ".join(k.name for k in bildsatz.klassen if not k.ziel)}', file=sys.stderr)
            return 2
        if klasse.ziel:
            print(f'Fehler: --grau {name}: das ist eine Zielklasse', file=sys.stderr)
            return 2
    grenzen = replace(Grenzen(), iou_mindestens=a.iou, nah_bis_m=a.nah_bis, planer_gb=a.planer_gb)
    ablage = Path(a.ablage).expanduser() if a.ablage else bildsatz.ordner / 'laeufe'
    for pfad, was in ((ablage, '--ablage'), (Path(a.ergebnis).expanduser() if a.ergebnis else None, '--ergebnis')):
        if pfad is not None and not a.nur_auswerten and im_repository(pfad):
            print(f'Fehler: {was} liegt im Repository. Ergebnisse zu Fotos der Wohnung bleiben außerhalb.',
                  file=sys.stderr)
            return 2
    melde = None if a.leise else (lambda text: print(text, file=sys.stderr, flush=True))
    try:
        ergebnis = vergleichen(bildsatz, a.sucher, a.pruefer, ablage, grenzen, a.neu,
                               a.nur_auswerten, a.heute, melde, max(0, a.nachpruefen),
                               a.grau, a.eine_klasse_je_ort)
    except ModellFehler as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    print(bericht(ergebnis, grenzen))
    if a.ergebnis:
        ziel = Path(a.ergebnis).expanduser()
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0 if brauchbar(ergebnis) else 1


if __name__ == '__main__':
    sys.exit(main())

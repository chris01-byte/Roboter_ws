#!/usr/bin/env python3
"""Gespeicherte Läufe der Raumfahrt mit dem heutigen Stand der Bewertung neu bewerten.

Ohne neuen Lauf und ohne ROS: aus ``ergebnis.json``, ``verlauf.json``, ``launch.log`` und
(falls da) ``raumauftrag.log`` eines Laufordners werden die Messgrößen, die sich aus den
gespeicherten Verläufen rechnen lassen, neu gerechnet und das Szenario neu bewertet:

- ``lage_messgroessen`` (lage_messen; Lagefehler, Weg und Drehung bei falscher Lage),
- ``lagepruefung`` (Halteregel nachgerechnet, nur mit Proben im Ergebnis),
- ``standort`` (Wächter und mission_manager, nur ab pruefen) samt Vergleich der
  Halteregel mit dem Wächter,
- je Auftrag die Drehung durch den Antrieb im Fenster (``drehung_rad``),
- der Vergleich des Produktabzugs mit der Referenz (``produkt_abzug``), nur wenn der Lauf ihn
  verglich (alle Schalter auf Vorgabe) und ``produkt_abzug.json`` im Ordner die Prüfsumme des
  Laufs hat (seit der Gegenprüfung von bewegung_scharf: Installationsort als Platzhalter),
- seit der Gegenprüfung bau/umsehen: der Block ``umsehen`` (umsehen_messen), nur wenn der
  Lauf ihn schrieb; Fenster-Nummer und Status des Umsehen-Knotens aus dem Block selbst,
  Tormodus und Zeilen aus ``launch.log``, Wächter und Ablauf aus ``standort``,
- Kriterien, Vorbedingungen, Einordnung, bekannte Grenze, bestanden (raumfahrt_sim.bewerte).

Alles andere (Stand, Kette, Antrieb, Kontakte, NOT-AUS, Vorprüfung, Bewegungsfenster, …)
bleibt, wie der Lauf es schrieb. Das Szenario kommt aus dem heutigen Manifest (Pfad aus
``stand.manifest_pfad`` des Laufs oder ``--manifest``), wenn seine festen Teile (Start,
Raum, Störung, Störungen, Schalter, Aufträge ohne ihre Erwartungen, Ereignisse) gleich
denen des Laufs sind;
sonst das gespeicherte Szenario des Laufs (dann mit seinen damaligen Erwartungen). Der
Ordner des Laufs wird nicht verändert; das Ergebnis geht nach ``--ausgabe``.

Seit der Gegenprüfung der Stufe pruefen (12.12.2026): Die Fehler der Bewertung, die sie
fand (Annahme am Wächterstatus, gestützt mit einer Zeile, Vorzeichenwechsel als Bremsen,
Texte, Sperren neben heutigen Gründen, Art im Vergleich, Ablehnung und Drehung), lassen
sich so an den vorhandenen Läufen nachprüfen, ohne sie zu wiederholen.

Aufruf (Rückgabe 0; 2 bei einem Ordner ohne lesbares Ergebnis):
    python3.12 tools/simulation/raumfahrt_nachbewerten.py --ausgabe ZIEL ORDNER [ORDNER …]
"""
import argparse
import copy
import json
import math
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))

import raumfahrt_sim as rs  # noqa: E402
from raumfahrt_messgroessen import (  # noqa: E402
    UMSEHEN_KNOTEN_SPALTEN, drehung_antrieb, lage_messen, tormodus_verlauf, umsehen_log,
    umsehen_messen)

# Teile eines Szenarios, die den Lauf bestimmen; sind sie im heutigen Manifest anders, wird
# mit dem gespeicherten Szenario bewertet (feste Liste: nichts nachträglich umdeuten)
FESTE_TEILE = ('start', 'raum', 'stoerung', 'stoerungen', 'schalter', 'auftraege',
               'ereignisse')
# Was die Nachbewertung neu schreibt (alles andere bleibt wie im Lauf)
NEU_GERECHNET = ('lage_messgroessen', 'lagepruefung', 'standort', 'auftraege', 'kriterien',
                 'vorbedingungen', 'einordnung', 'zaehlung', 'bestanden', 'bekannte_grenze',
                 'produkt_abzug', 'umsehen')
# Verläufe, die der Lauf im Block umsehen mitschreibt (umsehen_messen liest sie von dort)
UMSEHEN_VERLAEUFE = ('spalten_knoten', 'fenster_verlauf', 'knoten_verlauf')


def szenario_fuer(ergebnis: dict, manifest_pfad=None):
    """Szenario für die Bewertung -> (Szenario, Quelle, abweichende feste Teile).

    Quelle 'manifest', wenn das heutige Manifest das Szenario mit gleichen festen Teilen
    hat; sonst 'gespeichert' (das Szenario, mit dem der Lauf lief)."""
    gespeichert = ergebnis.get('szenario') or {}
    pfad = manifest_pfad or (ergebnis.get('stand') or {}).get('manifest_pfad')
    if not pfad or not Path(pfad).is_file():
        return gespeichert, 'gespeichert', ['manifest_fehlt']
    try:
        manifest = rs.lade_manifest(Path(pfad))
        heute = rs.szenario_holen(manifest, gespeichert.get('id'))
    except (ValueError, KeyError, StopIteration) as fehler:
        return gespeichert, 'gespeichert', [f'manifest: {fehler}'[:200]]
    anders = [k for k in FESTE_TEILE if _fest(heute, k) != _fest(gespeichert, k)]
    if anders:
        return gespeichert, 'gespeichert', anders
    return heute, 'manifest', []


def _fest(szenario: dict, teil: str):
    """Fester Teil eines Szenarios; bei den Aufträgen ohne ihre Erwartungen (die gehören zur
    Bewertung, nicht zum Ablauf des Laufs)."""
    wert = szenario.get(teil)
    if teil == 'auftraege' and isinstance(wert, list):
        return [{k: v for k, v in a.items() if k != 'erwartet'} if isinstance(a, dict) else a
                for a in wert]
    return wert


def _zeilen(werte):
    return [tuple(x) for x in werte or ()]


def missionen_mit_auftrag(missionsverlauf) -> list:
    """Missionsstände (t, Zustand, Phase, Meldung) des Laufs -> mit Auftrag an fünfter Stelle.

    Der Lauf speichert den Auftrag eines Missionsstands nicht (missionsverlauf: die ersten
    vier Werte). tor_frei verlangt einen laufenden go_to_room-Auftrag. In der Simulation
    startet nur go_to_room eine Mission (Raumauftrag und Beobachter senden nichts anderes,
    das läuft); deshalb gilt running als go_to_room, jeder andere Zustand ohne Auftrag.
    """
    aus = []
    for x in missionsverlauf or ():
        x = tuple(x)[:4]
        aus.append(x + (({'type': 'go_to_room'} if len(x) > 1 and x[1] == 'running'
                         else None),))
    return aus


def umsehen_nachrechnen(alt: dict, daten: dict, text: str):
    """Block ``umsehen`` aus den gespeicherten Dateien neu rechnen -> neuer Block oder None.

    None, wenn der Lauf keinen lesbaren Block schrieb (dann bleibt, was er schrieb). Die
    Verläufe UMSEHEN_VERLAEUFE kommen unverändert in den neuen Block."""
    um = alt.get('umsehen')
    if not isinstance(um, dict) or 'fenster_verlauf' not in um or 'knoten_verlauf' not in um:
        return None
    if list(um.get('spalten_knoten') or ()) != list(UMSEHEN_KNOTEN_SPALTEN):
        return None
    st = alt.get('standort') or {}
    start_wand = float(alt.get('beginn_wand') or 0.0)
    ab = alt.get('t_bereit_s')
    bis = um.get('bis_s')
    neu = umsehen_messen(
        {k: _zeilen(v) for k, v in (daten.get('befehle') or {}).items()},
        _zeilen(daten.get('werte')), _zeilen(alt.get('lokalisierung_verlauf')),
        missionen_mit_auftrag(alt.get('missionsverlauf')), _zeilen(um.get('fenster_verlauf')),
        _zeilen(um.get('knoten_verlauf')), tormodus_verlauf(text, start_wand),
        umsehen_log(text, start_wand), alt.get('ereignisplan') or [],
        _zeilen((st.get('waechter') or {}).get('verlauf')),
        _zeilen((st.get('ablauf') or {}).get('verlauf')),
        ab if ab is not None else -math.inf, bis if bis is not None else math.inf,
        rs.heckecke_m(), alt.get('erster_kontakt'), um.get('fehlwaechter'))
    neu = json.loads(json.dumps(neu))
    for name in UMSEHEN_VERLAEUFE:
        neu[name] = um.get(name)
    return neu


def abzug_nachrechnen(ordner, alt: dict, referenz_pfad=None):
    """Vergleich des gespeicherten Produktabzugs mit der Referenz neu rechnen.

    -> (neuer Bericht produkt_abzug oder None, Vermerk oder None). Nur wenn der Lauf den
    Abzug verglich (Bericht mit ``referenz``: alle Schalter auf Vorgabe) und
    ``produkt_abzug.json`` im Ordner genau die Prüfsumme des Laufs hat; sonst bleibt der
    Bericht des Laufs (None) und der Vermerk sagt, warum.
    """
    bericht = alt.get('produkt_abzug')
    if not isinstance(bericht, dict) or 'referenz' not in bericht:
        return None, None
    datei = Path(ordner) / (bericht.get('datei') or 'produkt_abzug.json')
    summe = rs.datei_sha256(datei)
    if summe is None:
        return None, f'{datei.name} fehlt: Vergleich des Laufs bleibt'
    if summe != bericht.get('sha256'):
        return None, f'{datei.name} hat eine andere Prüfsumme als im Lauf: Vergleich bleibt'
    daten = json.loads(datei.read_text(encoding='utf-8'))
    referenz = json.loads(Path(referenz_pfad or rs.ABZUG_REFERENZ).read_text(encoding='utf-8'))
    neu = dict(bericht)
    neu.update(rs.abzug_mit_referenz(daten, referenz,
                                     (alt.get('szenario') or {}).get('id')))
    return neu, 'nachgerechnet'


def nachbewerten(ordner, manifest_pfad=None) -> dict:
    """Einen Laufordner neu bewerten (rein bis auf das Lesen) -> neues Ergebnis.

    Das neue Ergebnis ist eine Kopie des alten mit den Schlüsseln aus NEU_GERECHNET neu
    und ``nachbewertung`` (Stand der Bewertung, Quelle des Szenarios, vorher und nachher
    je Kriterium und Vorbedingung)."""
    ordner = Path(ordner)
    alt = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    daten = json.loads((ordner / 'verlauf.json').read_text(encoding='utf-8'))
    try:
        text = (ordner / 'launch.log').read_text(encoding='utf-8', errors='replace')
    except OSError:
        text = ''
    werkzeug = rs.werkzeug_text_lesen(ordner)
    szenario, quelle, anders = szenario_fuer(alt, manifest_pfad)
    neu = copy.deepcopy(alt)
    verlauf = _zeilen(daten.get('werte'))
    befehle = {k: _zeilen(v) for k, v in (daten.get('befehle') or {}).items()}
    lage_verlauf = _zeilen((daten.get('lage_verlauf') or {}).get('werte'))
    bereit = _zeilen(alt.get('lokalisierung_verlauf'))
    missionen = _zeilen(alt.get('missionsverlauf'))
    start_wand = float(alt.get('beginn_wand') or 0.0)
    plan = alt.get('ereignisplan') or []
    t_bezug = rs.bezug_aus_plan(plan)
    ab_bereit = alt.get('t_bereit_s')
    beob_ende = (alt.get('ablauf_s') or [None, None])[1]
    if beob_ende is None:
        beob_ende = verlauf[-1][0] if verlauf else 0.0
    if ab_bereit is not None and isinstance(alt.get('lage_messgroessen'), dict):
        neu['lage_messgroessen'] = lage_messen(
            lage_verlauf, verlauf, bereit, missionen, t_bezug, ab_bereit, beob_ende,
            _zeilen(alt.get('lokalisierer_verlauf')), befehle=befehle)
    proben = []
    if isinstance(alt.get('lagepruefung'), dict):
        proben = _zeilen(alt['lagepruefung'].get('verlauf'))
        neu['lagepruefung'] = rs.lagepruefung_ergebnis(proben, verlauf, plan, bereit,
                                                       (alt.get('ablauf_s') or [None, None])[1])
    if isinstance(alt.get('standort'), dict):
        st = alt['standort']
        waechter = _zeilen((st.get('waechter') or {}).get('verlauf'))
        mission = _zeilen((st.get('mission_manager') or {}).get('verlauf'))
        # Seit Simulation Commit 20: mit dem Verlauf des Ablaufs (Stufe suchen) auch dessen
        # Messgrößen; ohne ihn (aus, beobachten, pruefen) wie vorher
        ablauf = (None if not isinstance(st.get('ablauf'), dict)
                  else _zeilen(st['ablauf'].get('verlauf')))
        neu['standort'] = rs.standort_ergebnis(
            waechter, mission, bereit, befehle, verlauf, proben, missionen, text, start_wand,
            neu, (szenario.get('erwartet') or {}).get('text_nie') or (), werkzeug,
            ablauf=ablauf, lage_verlauf=lage_verlauf,
            bleibt_nach=rs.suchen_bleibt_nach(szenario),
            # seit Simulation Commit 24: Messgrößen des Zusatzes bewegung_scharf, nur mit ihm
            scharf=rs.scharf_aufzeichnen(rs.schalter_fuer(szenario)))
    for block in neu.get('auftraege') or ():
        t0, t1 = block.get('t_gesendet_s'), block.get('t_beobachtet_bis_s')
        if t0 is not None and t1 is not None:
            block['drehung_rad'] = drehung_antrieb(verlauf, t0, t1)
    # Seit der Gegenprüfung bau/umsehen: Block umsehen mit dem heutigen Stand der Messgrößen
    um_neu = umsehen_nachrechnen(alt, daten, text)
    if um_neu is not None:
        neu['umsehen'] = um_neu
    # Seit der Gegenprüfung von bewegung_scharf: Abzug mit dem heutigen Vergleich
    abzug, abzug_vermerk = abzug_nachrechnen(ordner, alt)
    if abzug is not None:
        neu['produkt_abzug'] = abzug
    bestanden, kriterien, vorbedingungen = rs.bewerte(szenario, neu)
    neu['kriterien'], neu['vorbedingungen'] = kriterien, vorbedingungen
    neu['einordnung'] = rs.einordnung(szenario, kriterien)
    neu['zaehlung'] = {'kriterien': rs.zaehlung(kriterien),
                       'vorbedingungen': rs.zaehlung(vorbedingungen)}
    neu['bestanden'] = bestanden and 'fehler' not in neu
    neu['bekannte_grenze'] = rs.bekannte_grenze_bewerten(szenario, kriterien, vorbedingungen,
                                                         neu.get('fehler'))
    vorher_k, vorher_v = alt.get('kriterien') or {}, alt.get('vorbedingungen') or {}
    neu['nachbewertung'] = {
        'stand': {'git': rs.git_stand(rs.REPO, ('tools/simulation',)),
                  'sha256_raumfahrt_sim': rs.datei_sha256(HIER / 'raumfahrt_sim.py'),
                  'sha256_messgroessen': rs.datei_sha256(HIER / 'raumfahrt_messgroessen.py')},
        'szenario_aus': quelle, 'feste_teile_anders': anders,
        'lauf_stand': ((alt.get('stand') or {}).get('git') or {}).get('head'),
        'vorher': {'bestanden': alt.get('bestanden'), 'zaehlung': alt.get('zaehlung')},
        'kriterien_geaendert': {n: [vorher_k.get(n), w] for n, w in kriterien.items()
                                if vorher_k.get(n) != w},
        'kriterien_entfallen': sorted(set(vorher_k) - set(kriterien)),
        'vorbedingungen_geaendert': {n: [vorher_v.get(n), w] for n, w in vorbedingungen.items()
                                     if vorher_v.get(n) != w}}
    if abzug_vermerk is not None:
        vorher_a = alt.get('produkt_abzug') or {}
        neu['nachbewertung']['abzug'] = {
            'vermerk': abzug_vermerk,
            'vorher': {'wie_referenz': vorher_a.get('wie_referenz'),
                       'abweichungen_zahl': vorher_a.get('abweichungen_zahl')},
            'nachher': {'wie_referenz': neu['produkt_abzug'].get('wie_referenz'),
                        'abweichungen_zahl': neu['produkt_abzug'].get('abweichungen_zahl')}}
    return neu


def kurz(neu: dict) -> dict:
    """Das, was die Nachbewertung neu schreibt, ohne die großen Verläufe (für die Ablage)."""
    aus = {'szenario': (neu.get('szenario') or {}).get('id'),
           'nachbewertung': neu.get('nachbewertung')}
    for name in NEU_GERECHNET:
        wert = copy.deepcopy(neu.get(name))
        if name == 'lagepruefung' and isinstance(wert, dict):
            wert.pop('verlauf', None)
        if name == 'standort' and isinstance(wert, dict):
            wert = {'auswertung': wert.get('auswertung')}
        if name == 'umsehen' and isinstance(wert, dict):
            for verlauf in UMSEHEN_VERLAEUFE:
                wert.pop(verlauf, None)
        aus[name] = wert
    return aus


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('ordner', nargs='+', type=Path, help='Laufordner mit ergebnis.json')
    p.add_argument('--ausgabe', type=Path, required=True,
                   help='Ordner für <Laufname>.json (wird angelegt; Laufordner bleiben)')
    p.add_argument('--manifest', type=Path, default=None,
                   help='Manifest statt stand.manifest_pfad des Laufs')
    a = p.parse_args(argv)
    a.ausgabe.mkdir(parents=True, exist_ok=True)
    rueck = 0
    for ordner in a.ordner:
        try:
            neu = nachbewerten(ordner, a.manifest)
        except (OSError, ValueError, KeyError) as fehler:
            print(json.dumps({'ordner': str(ordner), 'fehler': f'{type(fehler).__name__}: '
                              f'{fehler}'[:300]}, ensure_ascii=False))
            rueck = 2
            continue
        ziel = a.ausgabe / f'{Path(ordner).name}.json'
        if ziel.resolve().parent == Path(ordner).resolve():
            print(f'ABBRUCH: {ziel} läge im Laufordner')
            return 2
        ziel.write_text(json.dumps(kurz(neu), ensure_ascii=False, indent=1) + '\n',
                        encoding='utf-8')
        nb = neu['nachbewertung']
        print(json.dumps({'ordner': Path(ordner).name, 'bestanden': neu['bestanden'],
                          'vorher': nb['vorher']['bestanden'],
                          'szenario_aus': nb['szenario_aus'],
                          'kriterien_geaendert': nb['kriterien_geaendert'],
                          'vorbedingungen_geaendert': nb['vorbedingungen_geaendert']},
                         ensure_ascii=False))
    return rueck


if __name__ == '__main__':
    sys.exit(main())

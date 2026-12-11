"""Bewertung der neuen Größen der Raumfahrt-Simulation (reine Teile, ohne ROS).

Entwurf „Simulation der Raumfahrt anpassen“, Abschnitte 3.10, 3.11 und 3.13.
Seit S4: Produktschalter mit Wertelisten und Nachweis je Wert, Befehlskette
(Sender und Empfänger gegen die Listen aus ``tools/kartierung/raumfahrt_pruefen.py``,
Vorläufer jedes Fahrbefehls) und Abzug des Produkts bei „aus“.

Schalter (Entscheidungen des Integrators 2.2 und 4.11): ``wiederfinden`` mit
fünf Stufen, die Zusätze ``wiederfinden_bewegung_scharf`` und
``wiederfinden_heck_bestaetigt``, ``freikommen``; kein ``freikommen_weiche``.
Werte sind Text wie auf der Kommandozeile von ``ros2 launch``. Solange ein
Paket keinen Nachweis einträgt (``SCHALTER_NACHWEIS``), kennt jeder Schalter
wirksam nur seine Vorgabe: Ein anderer Wert aus der Liste ist vor dem Start ein
Fehler (Rückgabe 3), ein Wert außerhalb der Liste schon beim Laden des Manifests.

„Aus bleibt wie heute“: Ohne den Szenarioschlüssel ``schalter`` startet der
Kern mit genau den Argumenten von vorher, und keine Prüfung dieses Moduls wird
Vorbedingung oder Kriterium. Die Befehlskette wird trotzdem gelesen und
festgehalten (nur der Graph, keine Nachricht, kein Dienst).
"""
from __future__ import annotations

import bisect
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
KARTIERUNG = REPO / 'tools' / 'kartierung'

# ---------------------------------------------------------------------------
#  Produktschalter (Entwurf 3.10)
# ---------------------------------------------------------------------------

# Name: (erlaubte Werte, Vorgabe). Namen und Werte aus dem Entwurf Wiederfinden
# (Abschnitt 4: ein Argument mit fünf Stufen, jede schließt die vorige ein; zwei
# Zusätze mit Vorgabe false) und dem Entwurf Freikommen (Abschnitt 5: ein
# Wahrheitswert). Jedes Paket bestätigt oder ändert seinen Eintrag im eigenen Commit.
PRODUKT_SCHALTER = {
    'wiederfinden': (('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'), 'aus'),
    'wiederfinden_bewegung_scharf': (('false', 'true'), 'false'),
    'wiederfinden_heck_bestaetigt': (('false', 'true'), 'false'),
    'freikommen': (('false', 'true'), 'false'),
}
# Gültige Verbindungen, wie sie die Startprüfung des Kerns verlangen wird (sonst
# „nichts gestartet“): (Name, Wert) -> {anderer Schalter: erlaubte Werte}.
# Zusätze nach Entwurf Wiederfinden 4; freikommen nur mit Wiederfinden ab pruefen
# (Entscheidungen 3.9 b und 4.4, Entwurf Freikommen 3.11).
SCHALTER_VORAUSSETZUNG = {
    ('wiederfinden_bewegung_scharf', 'true'): {'wiederfinden': ('pruefen', 'suchen', 'umsehen')},
    ('wiederfinden_heck_bestaetigt', 'true'): {'wiederfinden': ('umsehen',)},
    ('freikommen', 'true'): {'wiederfinden': ('pruefen', 'suchen', 'umsehen')},
}
# Nachweis je Wert ungleich der Vorgabe, nach „bereit“ geprüft:
# (Name, Wert) -> {'knoten': (Knoten im Graphen), 'knoten_fehlen': (Knoten, die
# nicht laufen dürfen), 'parameter': {Knoten: {Parameter: Sollwert}}}.
# Leer: Jeder Schalter kennt wirksam nur seine Vorgabe. Ein Wert ungleich der
# Vorgabe ohne Eintrag ist vor dem Start ein Fehler (Rückgabe 3).
SCHALTER_NACHWEIS = {}
NACHWEIS_SCHLUESSEL = frozenset({'knoten', 'knoten_fehlen', 'parameter'})
# Weitere Schlüssel der Jazzy-Zusatzdatei, nur mit diesem Schalterwert erlaubt und
# dann Pflicht: (Name, Wert) -> {(Knoten, Parameterpfad): 'format'}. Nur Format,
# nie eine Sicherheitsabweichung. Wer einträgt, ergänzt raumfahrt_sim.jazzy_zusatz im
# selben Commit (Werte aus der Produktdatei); sonst fehlt der Schlüssel (Rückgabe 3).
ZUSATZ_SCHLUESSEL_SCHALTER = {}
# Module, die die Knoten eines Schalters laden; in JEDEM Lauf mit src/ verglichen
# (unabhängig vom Szenario, damit stand.module über ein Manifest gleich bleibt):
# Name -> ('paket.modul', ...)
KNOTEN_MODULE_SCHALTER = {}
# Soll der Befehlskette zusätzlich zum Soll ohne Schalter:
# (Name, Wert) -> {'sender': {Thema: (Knoten, ...)}, 'empfaenger': {Thema: (...)},
# 'tor_eingaenge': (Thema, ...)}; tor_eingaenge sind weitere erklärte Eingänge des
# Fahrtors (Vorläufer von /cmd_vel_nav, vom Beobachter mitgeschrieben).
KETTE_SCHALTER = {}
KETTE_SCHLUESSEL = frozenset({'sender', 'empfaenger', 'tor_eingaenge'})
# Erlaubte Bewegungsfenster je Schalterwert (bewertet ab S6): Drehen bei ready
# false ohne Mission, Rückwärts in der Mission
BEWEGUNG_FENSTER = ('suche_dreht', 'rueckwaerts_in_mission')
BEWEGUNG_SCHALTER = {}
# Reine Prüffunktion eines Pakets für die Stichprobe ohne ROS (S7): Name -> 'modul:funktion'
PRUEFFUNKTION_SCHALTER = {}


def schalter_voll(schalter=None) -> dict:
    """Alle Produktschalter in der Reihenfolge der Tabelle, fehlende mit Vorgabe."""
    schalter = schalter or {}
    return {name: schalter.get(name, vorgabe) for name, (_, vorgabe) in PRODUKT_SCHALTER.items()}


def schalter_fuer(szenario: dict) -> dict:
    """Schalter eines Szenarios (``"schalter": {"wiederfinden": "suchen"}``), voll."""
    return schalter_voll((szenario or {}).get('schalter') or {})


def schalter_abweichend(voll: dict) -> list:
    """[(Name, Wert)] ungleich der Vorgabe, in der Reihenfolge der Tabelle."""
    return [(name, voll[name]) for name, (_, vorgabe) in PRODUKT_SCHALTER.items()
            if name in voll and voll[name] != vorgabe]


def alle_auf_vorgabe(voll: dict) -> bool:
    return not schalter_abweichend(voll)


def schalter_pruefen(schalter, wo: str = 'schalter') -> None:
    """Schalter eines Szenarios beim Laden des Manifests (ValueError bei Fehler).

    Unbekannter Name, Wert außerhalb der Liste (auch ein Wahrheitswert statt Text)
    und eine ungültige Verbindung (SCHALTER_VORAUSSETZUNG) sind Fehler. Ob ein Wert
    einen Nachweis hat, prüft der Lauf vor dem Start (Rückgabe 3, nur dieses
    Szenario).
    """
    if not isinstance(schalter, dict):
        raise ValueError(f'{wo}: Wörterbuch erwartet, nicht {type(schalter).__name__}')
    for name, wert in schalter.items():
        if name not in PRODUKT_SCHALTER:
            raise ValueError(f'{wo}: unbekannter Schalter {name!r} (bekannt: '
                             + ', '.join(PRODUKT_SCHALTER) + ')')
        werte = PRODUKT_SCHALTER[name][0]
        if not isinstance(wert, str) or wert not in werte:
            raise ValueError(f'{wo}.{name}: Wert {wert!r} nicht in der Liste '
                             f'({", ".join(werte)}; Werte als Text)')
    voll = schalter_voll(schalter)
    for (name, wert), bedingung in SCHALTER_VORAUSSETZUNG.items():
        if voll.get(name) != wert:
            continue
        for anderer, erlaubt in bedingung.items():
            if voll.get(anderer) not in erlaubt:
                raise ValueError(f'{wo}: {name}={wert} nur mit {anderer} in '
                                 f'({", ".join(erlaubt)}), nicht {voll.get(anderer)!r}')


def schalter_ohne_nachweis(voll: dict, nachweis: dict = None) -> list:
    """[(Name, Wert)] ungleich der Vorgabe ohne Eintrag in SCHALTER_NACHWEIS."""
    nachweis = SCHALTER_NACHWEIS if nachweis is None else nachweis
    return [(n, w) for n, w in schalter_abweichend(voll) if (n, w) not in nachweis]


def _gueltiger_wert(schluessel, wo: str, fehler: list, auch_vorgabe: bool = False) -> bool:
    if not (isinstance(schluessel, tuple) and len(schluessel) == 2):
        fehler.append(f'{wo}: Schlüssel {schluessel!r} ist nicht (Name, Wert)')
        return False
    name, wert = schluessel
    if name not in PRODUKT_SCHALTER:
        fehler.append(f'{wo}: unbekannter Schalter {name!r}')
        return False
    werte, vorgabe = PRODUKT_SCHALTER[name]
    if wert not in werte or (wert == vorgabe and not auch_vorgabe):
        fehler.append(f'{wo}: {name}={wert!r} ist kein Wert ungleich der Vorgabe aus der Liste')
        return False
    return True


def _texte(wert) -> bool:
    return isinstance(wert, (tuple, list)) and all(isinstance(x, str) and x for x in wert)


def schalter_tabellen_pruefen(t: dict = None) -> list:
    """Sind die Schaltertabellen in sich stimmig? -> Fehlertexte (leer: ja).

    ``t``: Tabellen nach Namen (Vorgabe: die dieses Moduls). Geprüft: Werte und
    Vorgabe je Schalter, Schlüssel (Name, Wert) ungleich der Vorgabe, Form jedes
    Eintrags, in der Zusatzdatei nur Format, Bewegungsfenster aus
    BEWEGUNG_FENSTER, Themen der Kette mit dem Präfix /cmd_vel.
    """
    t = t or {}
    schalter = t.get('PRODUKT_SCHALTER', PRODUKT_SCHALTER)
    fehler = []
    for name, eintrag in schalter.items():
        werte, vorgabe = eintrag
        if not _texte(werte) or len(set(werte)) != len(werte) or vorgabe not in werte:
            fehler.append(f'PRODUKT_SCHALTER {name}: Werte {werte!r} oder Vorgabe {vorgabe!r}')
    if 'freikommen_weiche' in schalter:
        fehler.append('PRODUKT_SCHALTER: freikommen_weiche ist gestrichen (Entscheidung 4.11)')
    for schluessel, bedingung in t.get('SCHALTER_VORAUSSETZUNG', SCHALTER_VORAUSSETZUNG).items():
        if _gueltiger_wert(schluessel, 'SCHALTER_VORAUSSETZUNG', fehler):
            for anderer, erlaubt in (bedingung or {}).items():
                if anderer not in schalter or not _texte(erlaubt) or any(
                        w not in schalter[anderer][0] for w in erlaubt):
                    fehler.append(f'SCHALTER_VORAUSSETZUNG {schluessel}: {anderer} {erlaubt!r}')
    for schluessel, eintrag in t.get('SCHALTER_NACHWEIS', SCHALTER_NACHWEIS).items():
        if not _gueltiger_wert(schluessel, 'SCHALTER_NACHWEIS', fehler):
            continue
        if not isinstance(eintrag, dict) or set(eintrag) - NACHWEIS_SCHLUESSEL:
            fehler.append(f'SCHALTER_NACHWEIS {schluessel}: nur {sorted(NACHWEIS_SCHLUESSEL)}')
            continue
        for feld in ('knoten', 'knoten_fehlen'):
            if feld in eintrag and not _texte(eintrag[feld]):
                fehler.append(f'SCHALTER_NACHWEIS {schluessel}.{feld}: Knotennamen erwartet')
        parameter = eintrag.get('parameter', {})
        if not isinstance(parameter, dict) or not all(
                isinstance(k, str) and isinstance(p, dict) and all(isinstance(n, str) for n in p)
                for k, p in parameter.items()):
            fehler.append(f'SCHALTER_NACHWEIS {schluessel}.parameter: {{Knoten: {{Name: Soll}}}}')
    for schluessel, eintrag in t.get('ZUSATZ_SCHLUESSEL_SCHALTER',
                                     ZUSATZ_SCHLUESSEL_SCHALTER).items():
        if not _gueltiger_wert(schluessel, 'ZUSATZ_SCHLUESSEL_SCHALTER', fehler):
            continue
        for zusatz, art in (eintrag or {}).items():
            if not (isinstance(zusatz, tuple) and len(zusatz) == 2):
                fehler.append(f'ZUSATZ_SCHLUESSEL_SCHALTER {schluessel}: {zusatz!r} ist nicht '
                              '(Knoten, Pfad)')
            elif art != 'format':
                fehler.append(f'ZUSATZ_SCHLUESSEL_SCHALTER {schluessel} {zusatz}: nur Format, '
                              f'keine Sicherheitsabweichung über einen Schalter ({art!r})')
    for name, module in t.get('KNOTEN_MODULE_SCHALTER', KNOTEN_MODULE_SCHALTER).items():
        if name not in schalter:
            fehler.append(f'KNOTEN_MODULE_SCHALTER: unbekannter Schalter {name!r}')
        elif not _texte(module) or not all(re.fullmatch(r'[a-z_]+(\.[a-z_0-9]+)+', m)
                                           for m in module):
            fehler.append(f'KNOTEN_MODULE_SCHALTER {name}: Module als paket.modul erwartet')
    for schluessel, eintrag in t.get('KETTE_SCHALTER', KETTE_SCHALTER).items():
        if not _gueltiger_wert(schluessel, 'KETTE_SCHALTER', fehler):
            continue
        if not isinstance(eintrag, dict) or set(eintrag) - KETTE_SCHLUESSEL:
            fehler.append(f'KETTE_SCHALTER {schluessel}: nur {sorted(KETTE_SCHLUESSEL)}')
            continue
        for feld in ('sender', 'empfaenger'):
            for thema, knoten in (eintrag.get(feld) or {}).items():
                if not (isinstance(thema, str) and thema.startswith('/cmd_vel')) or not _texte(
                        knoten):
                    fehler.append(f'KETTE_SCHALTER {schluessel}.{feld}: {thema!r} {knoten!r}')
        eingaenge = eintrag.get('tor_eingaenge', ())
        if not _texte(eingaenge) or not all(e.startswith('/cmd_vel') for e in eingaenge):
            fehler.append(f'KETTE_SCHALTER {schluessel}.tor_eingaenge: Themen /cmd_vel…')
    for schluessel, fenster in t.get('BEWEGUNG_SCHALTER', BEWEGUNG_SCHALTER).items():
        if _gueltiger_wert(schluessel, 'BEWEGUNG_SCHALTER', fehler) and (
                not _texte(fenster) or set(fenster) - set(BEWEGUNG_FENSTER)):
            fehler.append(f'BEWEGUNG_SCHALTER {schluessel}: nur {BEWEGUNG_FENSTER}')
    for name, funktion in t.get('PRUEFFUNKTION_SCHALTER', PRUEFFUNKTION_SCHALTER).items():
        if name not in schalter or not (isinstance(funktion, str) and re.fullmatch(
                r'[A-Za-z_][\w.]*:[A-Za-z_]\w*', funktion)):
            fehler.append(f'PRUEFFUNKTION_SCHALTER {name!r}: modul:funktion erwartet')
    return fehler


def knoten_module_alle(basis) -> tuple:
    """Module der Knoten des Laufs: ``basis`` und die Module ALLER Schalter (ohne Doppel)."""
    alle = list(basis)
    for name in PRODUKT_SCHALTER:
        for modul in KNOTEN_MODULE_SCHALTER.get(name, ()):
            if modul not in alle:
                alle.append(modul)
    return tuple(alle)


def tor_eingaenge(voll: dict, kette: dict = None) -> tuple:
    """Weitere erklärte Eingänge des Fahrtors der gesetzten Schalterwerte."""
    kette = KETTE_SCHALTER if kette is None else kette
    aus = []
    for schluessel in schalter_abweichend(voll):
        for thema in (kette.get(schluessel) or {}).get('tor_eingaenge', ()):
            if thema not in aus:
                aus.append(thema)
    return tuple(aus)


def kurzname(name: str) -> str:
    return str(name).rsplit('/', 1)[-1]


def nachweis_soll(voll: dict, nachweis: dict = None) -> dict:
    """Soll des Nachweises der gesetzten Werte.

    Je Wert ungleich der Vorgabe sein Eintrag; je Schalter dürfen die Knoten
    der übrigen Werte nicht laufen (bei Vorgabe: die aller anderen Werte),
    außer der gesetzte Wert verlangt sie selbst.
    """
    nachweis = SCHALTER_NACHWEIS if nachweis is None else nachweis
    knoten, fehlen, parameter = [], [], {}
    for name, (werte, vorgabe) in PRODUKT_SCHALTER.items():
        wert = voll.get(name, vorgabe)
        if wert != vorgabe:
            eintrag = nachweis.get((name, wert)) or {}
            knoten += [k for k in eintrag.get('knoten', ()) if k not in knoten]
            fehlen += list(eintrag.get('knoten_fehlen', ()))
            for k, p in (eintrag.get('parameter') or {}).items():
                parameter.setdefault(k, {}).update(p)
        for anderer in werte:
            if anderer != wert:
                fehlen += list((nachweis.get((name, anderer)) or {}).get('knoten', ()))
    fehlen = sorted({k for k in fehlen if k not in knoten})
    return {'knoten': knoten, 'knoten_fehlen': fehlen, 'parameter': parameter}


def wert_gleich(ist, soll) -> bool:
    """Gleich wie gesollt; Wahrheitswerte nur als Wahrheitswert (False == 0 in Python)."""
    if isinstance(soll, bool) or isinstance(ist, bool):
        return isinstance(ist, bool) and isinstance(soll, bool) and ist is soll
    if isinstance(soll, (int, float)) and isinstance(ist, (int, float)):
        return float(ist) == float(soll)
    return ist == soll


def nachweis_pruefen(soll: dict, knoten_namen, parameter_werte: dict) -> dict:
    """Nachweis nach „bereit“: Knoten im Graphen, Knoten, die fehlen müssen, Parameter.

    ``knoten_namen``: Namen aus dem Graphen (auch mit Namensraum);
    ``parameter_werte``: {Knoten: {Parameter: Wert} | None (nicht lesbar)}.
    -> {'wirksam': bool, 'gruende': [...], 'soll': soll}
    """
    vorhanden = {kurzname(n) for n in knoten_namen}
    gruende = [f'Knoten {k} fehlt im Graphen' for k in soll['knoten'] if k not in vorhanden]
    gruende += [f'Knoten {k} läuft, gehört aber zu einem anderen Wert'
                for k in soll['knoten_fehlen'] if k in vorhanden]
    for knoten, soll_p in soll['parameter'].items():
        ist = (parameter_werte or {}).get(knoten)
        if not isinstance(ist, dict):
            gruende.append(f'{knoten}: Parameter nicht lesbar')
            continue
        for name, wert in soll_p.items():
            if not wert_gleich(ist.get(name), wert):
                gruende.append(f'{knoten}.{name}: {ist.get(name)!r} statt {wert!r}')
    return {'wirksam': not gruende, 'gruende': gruende, 'soll': soll}


# ---------------------------------------------------------------------------
#  Befehlskette (Entwurf 3.10)
# ---------------------------------------------------------------------------

# Eingänge des Fahrtors für Pakete: ohne Schalter kein Sender. Heute nur der
# Eingang der Lokalisierungssuche (cmd_vel_mission_gate,
# localization_search_input_topic; ein Test vergleicht mit dem Knoten).
TOR_EINGAENGE_PAKETE = ('/cmd_vel_localization_raw',)
# Fristen der Vorläufer, aus Eigenschaften des Produkts (Tests lesen die Werte aus
# dem Knoten bzw. aus nav2_params_real.yaml):
# - Fahrtor: wiederholt mit publish_rate_hz 20 den letzten Befehl, solange er nicht
#   älter als command_timeout_s 0,25 ist (der Kern setzt beides nicht). Ein Befehl
#   ungleich null auf /cmd_vel_nav kann deshalb bis 0,25 s plus ein Takt nach dem
#   letzten Eingang kommen (der Entwurf nannte 0,10 s; damit fiele ein ausgelassener
#   Takt des Reglers als fehlender Vorläufer auf).
# - Glätter: Rampe auf null max_velocity / |max_decel| je Achse (0,12/0,30 = 0,40 s,
#   0,25/0,60 = 0,42 s; mit scale_velocities enden beide zugleich), dazu zwei Takte
#   von smoothing_frequency 20.
# - Kollisionsmonitor: sendet auf jeden Eingang; 0,10 s Laufzeit und Messauflösung.
# - Reihenfolge zweier Themen beim Mitschreiben (vier Fäden im Beobachter): ein
#   Vorläufer darf bis zu einem Takt von 20 Hz NACH dem Befehl gestempelt sein.
TOR_BEFEHLSFRIST_S = 0.25
TOR_TAKT_S = 1.0 / 20.0
GLAETTER_RAMPE_S = max(0.12 / 0.30, 0.25 / 0.60)
GLAETTER_TAKT_S = 1.0 / 20.0
MONITOR_FRIST_S = 0.10
REIHENFOLGE_S = 0.05
NULL_AB = 1e-6                  # wie raumfahrt_sim.NULL_AB (Fahrbefehl gilt als null)


def pruef_modul():
    """tools/kartierung/raumfahrt_pruefen.py (Listen der Befehlskette, Mitleser)."""
    if str(KARTIERUNG) not in sys.path:
        sys.path.insert(0, str(KARTIERUNG))
    import raumfahrt_pruefen
    return raumfahrt_pruefen


def _regel():
    return {'sender': None, 'erlaubte_sender': (), 'empfaenger': None}


def kette_soll(voll: dict = None, anlage: str = 'raumfahrt_sim_anlage', rp=None,
               kette: dict = None) -> dict:
    """Soll der Befehlskette je Thema.

    Ohne Schalter aus raumfahrt_pruefen (importiert, nicht abgeschrieben):
    ERWARTETE_SENDER (genau diese), ERWARTETE_EMPFAENGER (genau diese, ohne
    Mitleser), ERLAUBTE_SENDER (nur diese, auch keiner), KEIN_EMPFAENGER.
    Empfänger von /cmd_vel ist die Anlage (am Roboter base_hardware). Die Eingänge
    des Fahrtors für Pakete haben keinen Sender. Mit Schalter kommen die Einträge
    aus KETTE_SCHALTER hinzu. Jedes andere Thema /cmd_vel… darf keinen Sender haben.
    -> {Thema: {'sender': Tupel | None, 'erlaubte_sender': Tupel, 'empfaenger': Tupel | None}}
    """
    rp = rp or pruef_modul()
    kette = KETTE_SCHALTER if kette is None else kette
    soll = {}
    for thema, sender in rp.ERWARTETE_SENDER.items():
        soll.setdefault(thema, _regel())['sender'] = tuple(sorted(sender))
    for thema, empfaenger in rp.ERWARTETE_EMPFAENGER.items():
        soll.setdefault(thema, _regel())['empfaenger'] = tuple(sorted(empfaenger))
    for thema, erlaubt in rp.ERLAUBTE_SENDER.items():
        soll.setdefault(thema, _regel())['erlaubte_sender'] = tuple(sorted(erlaubt))
    for thema in rp.KEIN_EMPFAENGER:
        soll.setdefault(thema, _regel())['empfaenger'] = ()
    soll.setdefault('/cmd_vel', _regel())['empfaenger'] = (anlage,)
    for thema in TOR_EINGAENGE_PAKETE:
        soll.setdefault(thema, _regel())['sender'] = ()
    for schluessel in schalter_abweichend(voll or {}):
        eintrag = kette.get(schluessel) or {}
        for feld in ('sender', 'empfaenger'):
            for thema, knoten in (eintrag.get(feld) or {}).items():
                regel = soll.setdefault(thema, _regel())
                regel[feld] = tuple(sorted(set(regel[feld] or ()) | set(knoten)))
    return dict(sorted(soll.items()))


def voller_name(namensraum: str, name: str) -> str:
    namensraum = (namensraum or '/').rstrip('/')
    return f'{namensraum}/{name}'


def kette_aus_graph(endpunkte: dict, mitleser=(), praefix: str = '/cmd_vel', rp=None) -> dict:
    """Sender und Empfänger der Fahrbefehlsthemen aus dem Graphen.

    ``endpunkte``: {Thema: (Sender, Empfänger)} mit Knotennamen (auch mit
    Namensraum). Nur Themen mit ``praefix``. Empfänger ohne mitlesende Werkzeuge
    (raumfahrt_pruefen.ist_beobachter) und ohne ``mitleser`` (den Beobachter der
    Simulation); als Sender zählt jeder Knoten, wie im Prüfwerkzeug.
    -> {Thema: {'sender': [...], 'empfaenger': [...]}} (Kurznamen, sortiert)
    """
    rp = rp or pruef_modul()
    aus = {}
    for thema, (sender, empfaenger) in sorted(endpunkte.items()):
        if not str(thema).startswith(praefix):
            continue
        aus[thema] = {
            'sender': sorted(kurzname(n) for n in sender),
            'empfaenger': sorted(kurzname(n) for n in empfaenger
                                 if not rp.ist_beobachter(kurzname(n))
                                 and kurzname(n) not in mitleser)}
    return aus


def kette_lesen(knoten, themen=(), mitleser=(), rp=None) -> dict:
    """Befehlskette aus dem Graphen eines Knotens (nur Graph-Abfragen, nichts gesendet).

    Gelesen werden alle Themen mit dem Präfix /cmd_vel und die Themen des Solls
    (``themen``), auch wenn es sie im Graphen nicht gibt.
    """
    rp = rp or pruef_modul()
    praefix = rp.FAHRBEFEHL_PRAEFIX
    namen = {t for t, _ in knoten.get_topic_names_and_types() if t.startswith(praefix)}
    namen |= set(themen)
    endpunkte = {}
    for thema in sorted(namen):
        endpunkte[thema] = (
            [voller_name(i.node_namespace, i.node_name)
             for i in knoten.get_publishers_info_by_topic(thema)],
            [voller_name(i.node_namespace, i.node_name)
             for i in knoten.get_subscriptions_info_by_topic(thema)])
    return kette_aus_graph(endpunkte, mitleser, praefix, rp)


def kette_vergleichen(ist: dict, soll: dict) -> list:
    """Gründe, warum die gelesene Kette nicht dem Soll entspricht (leer: wie Soll)."""
    gruende = []
    for thema in sorted(set(ist) | set(soll)):
        regel = soll.get(thema) or _regel()
        lesung = ist.get(thema) or {}
        sender = sorted(lesung.get('sender') or [])
        empfaenger = sorted(lesung.get('empfaenger') or [])
        if regel['sender'] is not None:
            if sender != sorted(regel['sender']):
                gruende.append(f'{thema}: Sender {sender} statt {sorted(regel["sender"])}')
        else:
            fremd = [s for s in sender if s not in regel['erlaubte_sender']]
            if fremd:
                gruende.append(f'fremder Sender auf {thema}: {", ".join(fremd)}')
        if regel['empfaenger'] is not None and empfaenger != sorted(regel['empfaenger']):
            gruende.append(f'{thema}: Empfänger {empfaenger} statt '
                           f'{sorted(regel["empfaenger"])}')
    return gruende


def vorlaeufer_stufen(eingaenge_tor=()) -> tuple:
    """(Ausgang, erklärte Eingänge, Frist vorher in s) je Glied der Kette."""
    return (('/cmd_vel_nav', ('/cmd_vel_nav_raw',) + tuple(eingaenge_tor),
             TOR_BEFEHLSFRIST_S + TOR_TAKT_S),
            ('/cmd_vel_smoothed', ('/cmd_vel_nav',), GLAETTER_RAMPE_S + 2 * GLAETTER_TAKT_S),
            ('/cmd_vel', ('/cmd_vel_smoothed',), MONITOR_FRIST_S))


def _null(v: float, w: float, null_ab: float) -> bool:
    return abs(v) <= null_ab and abs(w) <= null_ab


def befehle_haben_vorlaeufer(befehle: dict, stufen, nach_s: float = REIHENFOLGE_S,
                             null_ab: float = NULL_AB) -> dict:
    """Hat jeder Befehl ungleich null einen Vorläufer ungleich null auf einem Eingang?

    ``befehle``: {Thema: [(t, v, w), ...]} wie mitgeschrieben; ``stufen`` aus
    vorlaeufer_stufen. Vorläufer: ein Befehl ungleich null auf einem der Eingänge
    in [t − Frist, t + nach_s].
    """
    stufen_aus = {}
    for ausgang, eingaenge, vorher_s in stufen:
        zeiten = sorted(t for e in eingaenge for t, v, w in befehle.get(e, ())
                        if not _null(v, w, null_ab))
        ohne, nicht_null = [], 0
        for t, v, w in befehle.get(ausgang, ()):
            if _null(v, w, null_ab):
                continue
            nicht_null += 1
            i = bisect.bisect_left(zeiten, t - vorher_s - 1e-9)
            if not (i < len(zeiten) and zeiten[i] <= t + nach_s + 1e-9):
                ohne.append(t)
        stufen_aus[ausgang] = {'eingaenge': list(eingaenge), 'vorher_s': round(vorher_s, 4),
                               'nicht_null': nicht_null, 'ohne_vorlaeufer': len(ohne),
                               'erste_ohne_s': ohne[:5]}
    return {'erfuellt': all(s['ohne_vorlaeufer'] == 0 for s in stufen_aus.values()),
            'nach_s': nach_s, 'stufen': stufen_aus}


# ---------------------------------------------------------------------------
#  Abzug des Produkts bei „aus“ (Entwurf 3.13)
# ---------------------------------------------------------------------------

ABZUG_FORMAT = 1
ABZUG_REFERENZ = HIER / 'raumfahrt_grundlinie' / 'produkt_abzug_aus.json'
# Teile des Abzugs ohne Vergleich: Kopf (Herkunft, Zeit, Stand)
ABZUG_KOPF = ('format', 'szenario', 'zeit', 'stand', 'herkunft', 'ausnahmen', 'weggelassen')
KEINE_PARAMETERDIENSTE = 'keine Parameterdienste'
# Was am Lauf hängt und deshalb ersetzt oder weggelassen wird, mit Grund (fest)
ABZUG_AUSNAHMEN = {
    'launch_ros_<pid>': 'Knoten von ros2 launch, nach seiner Prozessnummer benannt '
                        '(raumfahrt_pruefen.NEBENKNOTEN_MUSTER)',
    'transform_listener_impl_<adresse>': 'Hilfsknoten von tf2_ros, nach seiner '
                                         'Speicheradresse benannt (NEBENKNOTEN_MUSTER)',
    '<ausgabe>': 'Ausgabeordner des Laufs (Karte, HOME des Laufs mit Karten- und '
                 'Raumspeicher)',
    '<repo>': 'Arbeitskopie (Hauptordner oder worktree)',
    '<fassung>': 'Fassung der Karte des Laufs (Zeitstempel und Fingerabdruck; anderer '
                 'Grundriss, andere Fassung)',
    '<fingerabdruck>': 'Fingerabdruck der Karte des Laufs',
    'Knoten der Simulation': 'Anlage und Beobachter sind Werkzeug, kein Produkt; der '
                             'Beobachter hat je Szenario andere Endpunkte (S3: Sender auf '
                             '/mission_manager/command_json nur mit Auftragsweg direkt)',
    'mitlesende Werkzeuge': 'raumauftrag_, _ros2cli_ … (raumfahrt_pruefen.BEOBACHTER): kein '
                            'Produkt',
    'Abweichung des Szenarios': 'SZENARIO_ABWEICHUNG (nur notaus_nur_tor): dokumentierte '
                                'zweite Sicherheitsabweichung, ihr Parameter wird nicht '
                                'verglichen',
}


def parameter_wert(p):
    """rcl_interfaces/ParameterValue -> Wert für JSON (nach dem Feld ``type``)."""
    felder = {1: 'bool_value', 2: 'integer_value', 3: 'double_value', 4: 'string_value',
              5: 'byte_array_value', 6: 'bool_array_value', 7: 'integer_array_value',
              8: 'double_array_value', 9: 'string_array_value'}
    feld = felder.get(int(getattr(p, 'type', 0)))
    if feld is None:
        return None
    wert = getattr(p, feld)
    if feld == 'byte_array_value':
        return [b if isinstance(b, int) else int.from_bytes(b, 'little') for b in wert]
    if isinstance(wert, (list, tuple)) or hasattr(wert, 'tolist'):
        return [x for x in (wert.tolist() if hasattr(wert, 'tolist') else wert)]
    return wert


def abzug_knotenname(voll: str, rp=None) -> str:
    """Knotenname mit wechselndem Teil durch einen Platzhalter ersetzt."""
    rp = rp or pruef_modul()
    kopf, _, name = str(voll).rpartition('/')
    if rp.NEBENKNOTEN_MUSTER.fullmatch(name):
        name = ('launch_ros_<pid>' if name.startswith('launch_ros_')
                else 'transform_listener_impl_<adresse>')
    return f'{kopf}/{name}'


def _ersetzen(wert, ersetzen):
    if isinstance(wert, str):
        for alt, neu in ersetzen:
            wert = wert.replace(alt, neu)
        return wert
    if isinstance(wert, list):
        return [_ersetzen(x, ersetzen) for x in wert]
    if isinstance(wert, dict):
        return {_ersetzen(k, ersetzen): _ersetzen(v, ersetzen) for k, v in wert.items()}
    return wert


def _text(wert) -> str:
    return json.dumps(wert, ensure_ascii=False, sort_keys=True)


def baeume_pruefsummen(parameter: dict) -> dict:
    """Prüfsumme jeder Datei .xml, auf die ein Parameter zeigt (Bäume der Navigation).

    -> {'Knoten.Parameter': sha256 | 'fehlt'} (Namen wie im Graphen)
    """
    aus = {}
    for knoten, werte in sorted(parameter.items()):
        if not isinstance(werte, dict):
            continue
        for name, wert in sorted(werte.items()):
            if isinstance(wert, str) and wert.endswith('.xml') and wert.startswith('/'):
                try:
                    aus[f'{knoten}.{name}'] = hashlib.sha256(Path(wert).read_bytes()).hexdigest()
                except OSError:
                    aus[f'{knoten}.{name}'] = 'fehlt'
    return aus


def abzug_bauen(knoten, parameter: dict, themen: dict, baeume: dict, ersetzen=(),
                weglassen=(), rp=None) -> dict:
    """Abzug des Produkts aus dem Graphen, ohne das, was am Lauf hängt.

    ``knoten``: volle Knotennamen; ``parameter``: {voller Name: {Name: Wert} | Text};
    ``themen``: {Thema: {'typen', 'sender', 'empfaenger'}} mit vollen Namen;
    ``baeume``: aus baeume_pruefsummen; ``ersetzen``: [(Text, Platzhalter)], der
    längste zuerst; ``weglassen``: Kurznamen der Knoten der Simulation. Mitlesende
    Werkzeuge (raumfahrt_pruefen.ist_beobachter) fehlen ebenso. Ein Thema, an dem
    danach niemand mehr hängt, fehlt.
    """
    rp = rp or pruef_modul()
    ersetzen = sorted(((a, n) for a, n in ersetzen if a), key=lambda x: -len(x[0]))

    def ohne(name):
        return kurzname(name) in weglassen or rp.ist_beobachter(kurzname(name))

    weg = sorted({kurzname(n) for n in knoten if ohne(n)})
    namen = sorted(abzug_knotenname(n, rp) for n in knoten if not ohne(n))
    werte_je = {}
    for name, werte in parameter.items():
        if ohne(name):
            continue
        werte_je.setdefault(abzug_knotenname(name, rp), []).append(_ersetzen(werte, ersetzen))
    parameter_aus = {}
    for name, liste in sorted(werte_je.items()):
        texte = sorted({_text(w) for w in liste})
        parameter_aus[name] = liste[0] if len(texte) == 1 else {'#verschieden': texte}
    themen_aus = {}
    for thema, eintrag in sorted(themen.items()):
        sender = sorted(abzug_knotenname(n, rp) for n in eintrag.get('sender', ()) if not ohne(n))
        empfaenger = sorted(abzug_knotenname(n, rp) for n in eintrag.get('empfaenger', ())
                            if not ohne(n))
        if sender or empfaenger:
            themen_aus[_ersetzen(thema, ersetzen)] = {
                'typen': sorted(eintrag.get('typen', ())), 'sender': sender,
                'empfaenger': empfaenger}
    baeume_aus = {}
    for schluessel, summe in sorted(baeume.items()):
        # Knotennamen enthalten keinen Punkt, Parameternamen schon (FollowPath.plugin)
        knoten_teil, _, name = schluessel.partition('.')
        if not ohne(knoten_teil):
            baeume_aus[f'{abzug_knotenname(knoten_teil, rp)}.{name}'] = summe
    return {'format': ABZUG_FORMAT, 'ausnahmen': dict(ABZUG_AUSNAHMEN), 'weggelassen': weg,
            'knoten': namen, 'parameter': parameter_aus, 'themen': themen_aus,
            'baeume': baeume_aus}


def abzug_vergleichen(neu: dict, referenz: dict, ohne_parameter=()) -> list:
    """Unterschiede zweier Abzüge (Kopf und ``ohne_parameter`` ausgenommen).

    ``ohne_parameter``: ['Knoten.Parameter'] (volle Knotennamen), etwa die
    Abweichung des Szenarios. -> Texte (leer: wie die Referenz)
    """
    aus = []
    if neu.get('format') != referenz.get('format'):
        aus.append(f'Format {neu.get("format")!r} statt {referenz.get("format")!r}')
    zuviel = Counter(neu.get('knoten', ())) - Counter(referenz.get('knoten', ()))
    zuwenig = Counter(referenz.get('knoten', ())) - Counter(neu.get('knoten', ()))
    aus += [f'Knoten neu: {k}' for k in sorted(zuviel.elements())]
    aus += [f'Knoten fehlt: {k}' for k in sorted(zuwenig.elements())]
    ausgenommen = set(ohne_parameter)
    p_neu, p_ref = neu.get('parameter') or {}, referenz.get('parameter') or {}
    for knoten in sorted(set(p_neu) | set(p_ref)):
        a, b = p_neu.get(knoten), p_ref.get(knoten)
        je_parameter = (isinstance(a, dict) and isinstance(b, dict)
                        and '#verschieden' not in a and '#verschieden' not in b)
        if not je_parameter:
            if _text(a) != _text(b):
                aus.append(f'{knoten}: Parameter {_text(a)[:120]} statt {_text(b)[:120]}')
            continue
        for name in sorted(set(a) | set(b)):
            if f'{knoten}.{name}' in ausgenommen:
                continue
            if name not in b:
                aus.append(f'{knoten}.{name}: neu ({_text(a[name])[:120]})')
            elif name not in a:
                aus.append(f'{knoten}.{name}: fehlt')
            elif _text(a[name]) != _text(b[name]):
                aus.append(f'{knoten}.{name}: {_text(a[name])[:120]} statt {_text(b[name])[:120]}')
    t_neu, t_ref = neu.get('themen') or {}, referenz.get('themen') or {}
    for thema in sorted(set(t_neu) | set(t_ref)):
        a, b = t_neu.get(thema), t_ref.get(thema)
        if b is None:
            aus.append(f'Thema neu: {thema}')
        elif a is None:
            aus.append(f'Thema fehlt: {thema}')
        else:
            for feld in ('typen', 'sender', 'empfaenger'):
                if a.get(feld) != b.get(feld):
                    aus.append(f'{thema} {feld}: {a.get(feld)} statt {b.get(feld)}')
    b_neu, b_ref = neu.get('baeume') or {}, referenz.get('baeume') or {}
    for schluessel in sorted(set(b_neu) | set(b_ref)):
        if b_neu.get(schluessel) != b_ref.get(schluessel):
            aus.append(f'Baum {schluessel}: Prüfsumme {b_neu.get(schluessel)} statt '
                       f'{b_ref.get(schluessel)}')
    return aus

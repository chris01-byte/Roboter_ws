#!/usr/bin/env python3
"""Mitschreiben, was der Sucher an jedem Halt sieht (erste Suche mit Fahrt, S-3).

Eine einzelne Datei ohne eigene Module, damit sie sich zum Jetson kopieren
lässt. Sie sendet keine Fahrbefehle und keine Ziele; gelesen werden nur
``/ki_sehen/funde_json`` und auf dem Jetson ``/mission_manager/status_json``.

    # ist der Sucher da? (Rückgabe 0: ja)
    python3 suche_mitlesen.py warten 60

    # mitschreiben, je Halt eine Zeile, bis SIGINT kommt
    python3 suche_mitlesen.py mitlesen --datei halte.txt

    # dasselbe auf dem KI-Rechner; fragt dabei jede Sekunde nach der Tasse und
    # hält den Sucher damit wach
    python3 suche_mitlesen.py mitlesen --datei halte.txt --fragen Tasse

    # welche Knoten laufen, und sind nur erwartete dabei?
    python3 suche_mitlesen.py knoten

    # die Ausgabe von raumfahrt_pruefen.py --zustand lesen, Kamera und Sucher daneben erlaubt
    python3 suche_mitlesen.py zustand lesen1.txt

Zum letzten Punkt: ``raumfahrt_pruefen.py`` meldet mit Antrieb jeden Knoten,
den es nicht kennt, als Grund für „NICHT BEREIT“. Das ist richtig so, denn ein
fremder Knoten könnte Fahrbefehle senden. Kamera und Sucher tun das nicht, und
ob jemand Fahrbefehle oder Ziele sendet, prüft es zusätzlich selbst. Dieses
Werkzeug nimmt genau die Namen in ``DANEBEN`` aus diesem einen Grund heraus.
Alles andere bleibt ein Grund.

Ausgegeben werden Raumnamen, Zeiten und Abstände, nie Orte auf der Karte.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import signal
import sys
import threading
import time
from pathlib import Path
from statistics import median
from typing import Callable, Dict, List, Optional, Tuple

THEMA = '/ki_sehen/funde_json'
DIENST = '/ki_sehen/get_object_pose'
MISSION = '/mission_manager/status_json'
BEWEGT = 'Amadeus bewegt sich'
WEG = ('keine Meldung zum Standort', 'keine frische Meldung zum Standort')      # die Fahrsoftware läuft nicht
NIEMAND = 'niemand fragt den Sucher (läuft die Mitschrift am KI-Rechner?)'
KURZ_S = 12.0               # kürzere Pausen in der Fahrt ohne Fund nicht nennen
GENUG = 10                  # so viele Bilder ohne Fund heißen: Im Blick steht keine
SPAETESTENS_S = 90.0        # dann gibt es ein Ergebnis, auch wenn zu wenig Bilder kamen
# Diese Knoten laufen bei der Suche neben der Fahrsoftware: die drei der Kamera, der Sucher
# und die Werkzeuge dieser Linie. Keiner sendet Fahrbefehle, Ziele oder eine Startlage.
DANEBEN = ('oak', 'oak_container', 'oak_state_publisher', 'ki_sehen_bilder', 'ki_sehen_sucher',
           'ki_sehen_mitlesen', 'ki_sehen_fragen', 'ki_sehen_funde')
STARTHILFE = re.compile(r'launch_ros_[0-9]+')
UNBEKANNT = re.compile(r'unbekannte Knoten im Netz: (?P<namen>.*?) – mit Antrieb nur Knoten der Raumfahrt und '
                       r'mitlesende Werkzeuge \(ein fremder Knoten könnte Ziele oder Fahrbefehle senden\)')
NICHT = 'NICHT BEREIT: '
# Nur der erste Grund zählt. Diese gehen meist von selbst vorbei (Regel aus K-7), jeder andere ist ernst.
WARTET, ERNST = 'NICHT BEREIT, kann vorbeigehen', 'NICHT BEREIT, ERNST'
GEHT_VORBEI = re.compile(r'HWT-Prüfung|Wiederfinden|der Wächter|Lageprüfung|Startplatz zu eng|'
                         r'[0-9]+ Laserpunkte in der gepolsterten Kontur|Amadeus sieht sich selbst|NOT-AUS aktiv')


def de(x: float, n: int = 0) -> str:
    return f'{x:.{n}f}'.replace('.', ',')


# ---------------------------------------------------------------- Zustand der Fahrsoftware

def zustand(text: str, antrieb: bool = True) -> Tuple[bool, List[str]]:
    """(bereit, Zeilen): letzte Zeile wie raumfahrt_pruefen.py, nur ohne die Knoten aus DANEBEN."""
    zeilen = text.rstrip('\n').splitlines()
    letzte = zeilen[-1] if zeilen else ''
    fertig = f'BEREIT ({"mit" if antrieb else "ohne"} Antrieb)'
    if letzte == fertig:
        return True, [letzte]
    if not letzte.startswith(NICHT):
        return False, [f'{ERNST}: keine auswertbare Zustandszeile']
    fund, rest, neben = UNBEKANNT.search(letzte), letzte, []
    if fund:
        namen = fund['namen'].split(', ')
        neben = [n for n in namen if n in DANEBEN]
        fremd = [n for n in namen if n not in DANEBEN]
        ersatz = fund[0].replace(fund['namen'], ', '.join(fremd)) if fremd else ''
        rest = letzte[:fund.start()] + ersatz + letzte[fund.end():]
        rest = re.sub(r'^NICHT BEREIT: ; |; (?=; |$)', lambda m: NICHT if m[0].startswith('NICHT') else '', rest)
    if neben and rest.strip() == NICHT.strip():
        return True, [f'{fertig}, Kamera und Sucher laufen daneben']
    gruende = rest[len(NICHT):].split('; ')
    return False, [f'{WARTET if GEHT_VORBEI.match(gruende[0]) else ERNST}: {gruende[0]}'] + ['    ' + g for g in gruende[1:]]


# ---------------------------------------------------------------- Halte

class Halte:
    """Macht aus den Meldungen des Suchers je Halt ein paar Zeilen in Worten.

    Ein Halt dauert, bis sich Amadeus wieder bewegt. Zu jedem Halt, der länger
    dauert, kommt genau eine Zeile mit dem Ergebnis: „GENUG GESEHEN“ oder nach
    90 Sekunden „ZU WENIG GESEHEN“ (später noch „GENUG“, falls es doch reicht).
    Mit den Meldungen des mission_manager steht dabei, ob der Halt am Ziel der
    Fahrt war oder unterwegs, und wann jede Fahrt begann und endete.
    """

    def __init__(self, gegenstand: str, sagen: Callable[[str], None]):
        self.gegenstand, self.sagen = gegenstand, sagen
        self._erste_orte: Dict[int, Tuple[float, float]] = {}       # Fundnummer -> Ort beim ersten Halt
        self._halt: Optional[dict] = None
        self._zaehler: Optional[Tuple[int, int]] = None     # letzter Stand: Bilder, davon mit erkanntem Gegenstand
        self._art = ''              # Art des letzten Hindernisses, ohne seine wechselnden Zahlen
        self._fahrt: Optional[Tuple[str, float]] = None     # Raum und Beginn der laufenden Fahrt
        self._wo = ''               # Zusatz zum Ergebnis: „ unterwegs“ oder „ am Ziel“
        self._an = 0.0              # wann er zuletzt ankam

    def mission(self, text: str, jetzt: float) -> None:
        """Status des mission_manager. Er meldet mehrmals je Sekunde, kein Ende geht verloren."""
        m = json.loads(text)
        befehl, zustand = m.get('active_command') or {}, m.get('state')
        if zustand == 'running':
            if self._fahrt is None and befehl.get('type') == 'go_to_room':
                self._fahrt, self._wo = (str(befehl.get('room') or '?')[:40], jetzt), ' unterwegs'
                self.sagen(f'FAHRT BEGINNT: {self._fahrt[0]}')
        elif self._fahrt is not None:
            (raum, ab), self._fahrt = self._fahrt, None
            gut = zustand == 'success'
            self._wo, self._an = ' am Ziel' if gut else '', jetzt
            wie = {'success': 'angekommen', 'canceled': 'ABGEBROCHEN'}.get(zustand, 'NICHT ANGEKOMMEN')
            self.sagen(f'FAHRT ZU ENDE: {raum}, {wie} nach {de(jetzt - ab)} s'
                       + ('' if gut else f' ({" ".join(str(m.get("message") or "ohne Grund").split())[:120]})'))
            if gut and self._halt is not None:
                self._halt['urteil'], self._halt['wo'] = '', self._wo   # stand er schon, kommt das Ergebnis noch einmal

    def meldung(self, text: str, jetzt: float) -> None:
        m = json.loads(text)
        grund = m['standort_grund'] or ('' if m.get('gesucht', True) else NIEMAND)
        stand = m.get('bilder', 0), sum(n for g, n in m.get('erkannt', {}).items() if g.casefold() == self.gegenstand.casefold())
        vorher, self._zaehler = self._zaehler or stand, stand
        if stand[0] < vorher[0]:
            vorher = 0, 0                       # der Sucher hat neu angefangen zu zählen
        funde = {f['nr']: f for f in m['funde'] if f['gegenstand'].casefold() == self.gegenstand.casefold()}
        if grund == BEWEGT or grund in WEG:
            self.ende(jetzt)
            self._warum(grund)
            return
        if self._halt is None:
            self._halt = {'ab': jetzt, 'raum': None, 'bilder': 0, 'erkannt': 0, 'grund': grund, 'orte': {}, 'wo': self._wo,
                          'vorher': {nr: f['gesehen'] for nr, f in funde.items()}, 'zuletzt': {}, 'urteil': '', 'gesagt': False}
        h = self._halt
        h['raum'], h['grund'] = m.get('roboter_raum') or h['raum'], grund
        h['bilder'], h['erkannt'] = h['bilder'] + stand[0] - vorher[0], h['erkannt'] + stand[1] - vorher[1]
        for nr, f in funde.items():
            if f['gesehen'] > h['zuletzt'].get(nr, h['vorher'].get(nr, 0)):
                neu = nr not in h['orte']
                h['zuletzt'][nr] = f['gesehen']
                h['orte'].setdefault(nr, []).append(f['letzter_ort'])
                if neu:
                    self._ansagen(h, jetzt)
                    wann = (f'{de(jetzt - self._an)} s nach der Ankunft' if h['wo'] == ' am Ziel' else f'nach {de(jetzt - h["ab"])} s')
                    self.sagen(f'gefunden: {f["gegenstand"]}, Raum {f["raum"] or "unbekannt"}, {de(f["hoehe"], 1)} m hoch '
                               f'(Nr. {nr}), {wann}')
        self._warum(grund)
        self.warten(jetzt)

    def _warum(self, grund: str) -> None:
        art = grund.split(' (')[0]
        if grund and grund != BEWEGT and art != self._art:
            self.sagen(f'gerade kein Fund möglich: {grund[:160]}')
        self._art = art

    def warten(self, jetzt: float) -> None:
        """Auch ohne neue Meldung aufrufen: Bleiben die Bilder aus, kommt keine."""
        h = self._halt
        if h is None or jetzt - h['ab'] < KURZ_S:
            return
        self._ansagen(h, jetzt)
        urteil = 'GENUG' if h['bilder'] >= GENUG else 'ZU WENIG' if jetzt - h['ab'] >= SPAETESTENS_S else ''
        if urteil and h['urteil'] not in (urteil, 'GENUG'):
            h['urteil'] = urteil
            self.sagen(f'{urteil} GESEHEN{h["wo"]}: {self._ergebnis(h, jetzt)}'
                       + (f'; zuletzt: {h["grund"][:160]}' if h['grund'] else ''))

    def _ansagen(self, h: dict, jetzt: float) -> None:
        if not h['gesagt']:
            h['gesagt'] = True
            self.sagen(f'steht seit {de(jetzt - h["ab"])} s in {h["raum"] or "keinem benannten Raum"}, '
                       + (f'bisher {h["bilder"]} Bilder' if h['bilder'] else 'NOCH KEIN BILD'))

    def _ergebnis(self, h: dict, jetzt: float) -> str:
        teile = [f'{h["raum"] or "kein benannter Raum"}, {de(jetzt - h["ab"])} s', f'{h["bilder"]} Bilder']
        for nr, orte in sorted(h['orte'].items()):
            ort = self._mitte(orte)
            teil = f'{self.gegenstand} Nr. {nr} {h["zuletzt"][nr] - h["vorher"].get(nr, 0)}-mal'
            if nr in self._erste_orte:
                teil += f', {de(100 * math.dist(ort, self._erste_orte[nr]))} cm neben dem ersten Halt'
            elif self._erste_orte:
                naechster = min(self._erste_orte, key=lambda n: math.dist(ort, self._erste_orte[n]))
                teil += f', neu, {de(math.dist(ort, self._erste_orte[naechster]), 1)} m neben Nr. {naechster}'
            teile.append(teil)
        if not h['orte']:
            teile.append(f'keine {self.gegenstand}' if self.gegenstand.endswith('e') else f'{self.gegenstand} nicht gesehen')
            if h['erkannt']:                    # zu selten für einen Fund, oder die Tiefe fehlte
                teile.append(f'aber auf {h["erkannt"]} Bildern erkannt, ohne sicheren Ort')
        return ', '.join(teile)

    @staticmethod
    def _mitte(orte: List[list]) -> Tuple[float, float]:
        return median(o[0] for o in orte), median(o[1] for o in orte)

    def ende(self, jetzt: float) -> None:
        """Amadeus fährt weiter, oder das Mitschreiben hört auf."""
        h, self._halt = self._halt, None
        if h is None or not (h['gesagt'] or h['wo'] == ' am Ziel' and h['bilder']):
            return
        self.sagen(f'Halt{h["wo"]} zu Ende: {self._ergebnis(h, jetzt)}')
        for nr, orte in h['orte'].items():
            self._erste_orte.setdefault(nr, self._mitte(orte))


# ---------------------------------------------------------------- ROS

def _knoten(name: str):
    import rclpy
    from rclpy.executors import ExternalShutdownException
    rclpy.init()
    knoten = rclpy.create_node(name)

    def drehen():
        try:
            rclpy.spin(knoten)
        except (KeyboardInterrupt, ExternalShutdownException):
            pass
    faden = threading.Thread(target=drehen, daemon=True)

    def beenden():
        rclpy.try_shutdown()
        faden.join(timeout=3.0)
        knoten.destroy_node()
    return knoten, faden.start, beenden


def _hoeren(knoten, rueckruf, thema: str = THEMA) -> None:
    from rclpy.qos import QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy
    from std_msgs.msg import String
    knoten.create_subscription(String, thema, lambda m: rueckruf(m.data), QoSProfile(
        depth=10, reliability=QoSReliabilityPolicy.RELIABLE, durability=QoSDurabilityPolicy.TRANSIENT_LOCAL))


def warten(sekunden: float) -> int:
    knoten, los, beenden = _knoten('ki_sehen_mitlesen')
    da = threading.Event()
    _hoeren(knoten, lambda _: da.set())
    los()
    gut = da.wait(sekunden)
    beenden()
    print('Der Sucher ist da.' if gut else f'Kein Sucher in {de(sekunden)} s: auf {THEMA} sendet niemand.')
    return 0 if gut else 1


def mitlesen(datei: Path, gegenstand: str, fragen: bool) -> int:
    schluss = threading.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: schluss.set())
    sperre, aus = threading.Lock(), datei.open('a', encoding='utf-8')

    def sagen(text: str) -> None:
        zeile = f'{time.strftime("%H:%M:%S")} {text}'
        print(zeile, flush=True)
        aus.write(zeile + '\n')
        aus.flush()
    halte = Halte(gegenstand, sagen)

    def merken(text: str) -> None:
        with sperre:
            halte.meldung(text, time.monotonic())

    def fahrt_merken(text: str) -> None:
        with sperre:
            halte.mission(text, time.monotonic())
    knoten, los, beenden = _knoten('ki_sehen_fragen' if fragen else 'ki_sehen_mitlesen')
    _hoeren(knoten, merken)
    if not fragen:                  # nur auf dem Jetson; übers WLAN wäre das unnötige Last
        _hoeren(knoten, fahrt_merken, MISSION)
    klient = None
    if fragen:
        from robot_interfaces.srv import GetObjectPose
        klient = knoten.create_client(GetObjectPose, DIENST)
    los()
    sagen(f'Mitschreiben beginnt, gesucht: {gegenstand}')
    war_da = True
    while not schluss.wait(1.0):
        with sperre:
            halte.warten(time.monotonic())
        da = knoten.count_publishers(THEMA) > 0
        if da != war_da:
            sagen('Der Sucher ist wieder da.' if da else 'KEIN SUCHER: Er ist beendet oder das WLAN ist weg.')
            war_da = da
        if klient is not None and klient.service_is_ready():
            klient.call_async(GetObjectPose.Request(class_name=gegenstand))
    with sperre:
        halte.ende(time.monotonic())
    beenden()
    sagen('Mitschreiben beendet')
    return 0


def knotenliste(sekunden: float = 5.0) -> int:
    knoten, los, beenden = _knoten('ki_sehen_mitlesen')
    los()
    time.sleep(sekunden)
    namen = sorted({n for n in knoten.get_node_names() if n != 'ki_sehen_mitlesen' and not STARTHILFE.fullmatch(n)})
    beenden()
    fremd = [n for n in namen if n not in DANEBEN]
    print('Kamera und Sucher: ' + (', '.join(n for n in namen if n in DANEBEN) or 'keine'))
    print('Andere Knoten: ' + (', '.join(fremd) or 'keine'))
    return 1 if fremd else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Mitschreiben, was der Sucher an jedem Halt sieht.')
    u = p.add_subparsers(dest='was', required=True)
    u.add_parser('warten').add_argument('sekunden', type=float, nargs='?', default=60.0)
    m = u.add_parser('mitlesen')
    m.add_argument('--datei', required=True, type=Path)
    m.add_argument('--gegenstand', default='Tasse')
    m.add_argument('--fragen', metavar='GEGENSTAND', help='jede Sekunde danach fragen (nur auf dem KI-Rechner)')
    u.add_parser('knoten')
    z = u.add_parser('zustand')
    z.add_argument('datei', type=Path)
    z.add_argument('--antrieb', action='store_true')
    z.add_argument('--ohne-antrieb', action='store_true')
    a = p.parse_args(argv)
    if a.was == 'zustand':
        bereit, zeilen = zustand(a.datei.read_text(encoding='utf-8', errors='replace'), not a.ohne_antrieb)
        print('\n'.join(zeilen))
        return 0 if bereit else 2
    try:
        if a.was == 'warten':
            return warten(a.sekunden)
        if a.was == 'knoten':
            return knotenliste()
        return mitlesen(a.datei.expanduser(), a.fragen or a.gegenstand, a.fragen is not None)
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}).', file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())

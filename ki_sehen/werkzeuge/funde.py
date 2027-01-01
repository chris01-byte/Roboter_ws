#!/usr/bin/env python3
"""Wo ist die Tasse? Funde auf der Karte zeigen, suchen und vergleichen (Stufe S-3b).

Läuft auf dem KI-Rechner neben dem Sucher (``ki_sehen_sucher`` mit
``semantic_perception_karte_params.yaml``). Er trägt nur ein, was er im Stand
sieht, während Amadeus seinen Standort sicher kennt.

    # was im Fundbuch steht, ohne ROS
    python3 ki_sehen/werkzeuge/funde.py

    # jetzt nachsehen: steht eine Tasse im Bild?
    python3 ki_sehen/werkzeuge/funde.py --suche Tasse

    # dieselbe Tasse von mehreren Standplätzen aus: Liegt sie auf der Karte immer gleich?
    python3 ki_sehen/werkzeuge/funde.py --suche Tasse --platz 1
    python3 ki_sehen/werkzeuge/funde.py --vergleich

    # einen Fund streichen (Nummer aus der Liste), oder alle; dabei läuft der Sucher nicht
    python3 ki_sehen/werkzeuge/funde.py --vergessen 3

Ausgegeben werden Raum, Höhe, Alter und Abstände, nie Orte auf der Karte. So
darf die Ausgabe in einen Bericht. Zu jedem Fund liegt ein kleines Bild in der
Ablage; die Liste nennt die Datei. Ansehen darf es nur ein Mensch, hier am Rechner.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import threading
import time
from pathlib import Path
from statistics import median
from typing import Callable, List, Optional

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.bildsatz import im_repository  # noqa: E402
from sehen.ros import im_hintergrund  # noqa: E402

FUNDE_ORDNER = Path('~/.local/share/amadeus/funde')
VERGLEICH = Path('~/amadeus_bilder/s3b_plaetze.json')
FUNDE_THEMA = '/ki_sehen/funde_json'
DIENST = '/ki_sehen/get_object_pose'
SICHTUNGEN = 5              # so viele neue Sichtungen je Platz, der Median zählt
FRIST_S = 40.0
GLEICH_M = 0.25             # Grenze im Vergleich, wie GLEICH_M in fundbuch.py


def de(x: float, n: int = 2) -> str:
    return f'{x:.{n}f}'.replace('.', ',')


def alter(sekunden: float) -> str:
    for grenze, teiler, eins, viele in ((90, 1, 'Sekunde', 'Sekunden'), (5400, 60, 'Minute', 'Minuten'),
                                        (129600, 3600, 'Stunde', 'Stunden'), (math.inf, 86400, 'Tag', 'Tagen')):
        if sekunden < grenze:
            zahl = max(0, round(sekunden / teiler))
            return f'vor {zahl} {eins if zahl == 1 else viele}'
    return ''


def in_worten(fund: dict, jetzt: float) -> str:
    raum = fund.get('raum') or 'in keinem benannten Raum'
    return (f'{fund["gegenstand"]}: {raum}, {de(fund["hoehe"], 1)} m hoch, zuletzt gesehen {alter(jetzt - fund["zuletzt"])}, '
            f'{fund["gesehen"]}-mal (Nr. {fund["nr"]})')


# ---------------------------------------------------------------- Ablage ohne ROS

def ablagen(ordner: Path) -> List[Path]:
    return sorted(ordner.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True)


def aus_ablage(datei: Path) -> dict:
    """Die Funde einer Karte, wie der Sucher sie meldet; Räume wie beim letzten Ablegen."""
    sys.path.insert(0, str(ORDNER.parent / 'src' / 'semantic_perception'))
    from semantic_perception.fundbuch import Fundbuch
    daten = json.loads(datei.read_text(encoding='utf-8'))
    buch = Fundbuch(datei.parent)
    buch.karte_setzen(daten['karte'], daten.get('name', ''), [
        {**r, 'ecken': [tuple(e) for e in r['ecken']]} for r in daten.get('raeume', [])])
    return {'buch': buch, 'name': daten.get('name') or 'ohne Namen'}


def liste(ordner: Path, jetzt: float) -> int:
    dateien = ablagen(ordner)
    if not dateien:
        print(f'Noch keine Funde in {ordner}.')
        return 1
    for datei in dateien:
        a = aus_ablage(datei)
        funde = a['buch'].funde()
        print(f'Karte „{a["name"]}“: {len(funde)} {"Fund" if len(funde) == 1 else "Funde"}')
        for fund in funde:
            bild = a['buch'].bilddatei(fund['nr'])
            print('  ' + in_worten(fund, jetzt) + (f'\n      Bild: {bild}' if bild and bild.exists() else ''))
    return 0


def vergessen(ordner: Path, nummer: str) -> int:
    dateien = ablagen(ordner)
    if not dateien:
        print(f'Noch keine Funde in {ordner}.', file=sys.stderr)
        return 1
    buch = aus_ablage(dateien[0])['buch']
    weg = buch.vergessen(None if nummer == 'alle' else int(nummer))
    buch.speichern()
    print(f'{weg} gestrichen (jüngste Karte).')
    return 0 if weg else 1


# ---------------------------------------------------------------- Suchen mit ROS

class Suche:
    """Sammelt neue Sichtungen eines Gegenstands aus den Meldungen des Suchers."""

    def __init__(self, gegenstand: str, noetig: int = SICHTUNGEN):
        self.gegenstand, self.noetig = gegenstand, noetig
        self.orte: List[list] = []
        self.fund: Optional[dict] = None
        self.grund = 'der Sucher hat noch nichts gemeldet'
        self.karte = None
        self._zuletzt: Optional[float] = None

    def meldung(self, text: str) -> None:
        m = json.loads(text)
        self.grund, self.karte = m['standort_grund'], (m['karte'] or {}).get('fingerabdruck')
        funde = [f for f in m['funde'] if f['gegenstand'].casefold() == self.gegenstand.casefold()]
        juengster = max((f['zuletzt'] for f in funde), default=None)
        if self._zuletzt is None:               # was vor der Suche schon da war, zählt nicht als Sichtung
            self._zuletzt = juengster if juengster is not None else -math.inf
            return
        neu = [f for f in funde if f['zuletzt'] > self._zuletzt]
        if neu:
            self._zuletzt = juengster
            dieselbe = [f for f in neu if self.orte and math.dist(self.orte[-1][:2], f['letzter_ort'][:2]) <= GLEICH_M]
            self.fund = max(dieselbe or neu, key=lambda f: (f['zuletzt'], f['sicherheit']))
            if not dieselbe:
                self.orte = []                  # die erste, oder eine andere Tasse
            self.orte.append(self.fund['letzter_ort'])

    @property
    def fertig(self) -> bool:
        return len(self.orte) >= self.noetig

    def ort(self) -> List[float]:
        return [median(o[i] for o in self.orte) for i in range(3)]


def ros_suchen(suche: Suche, frist_s: float) -> None:
    """Den Sucher fragen, bis genug neue Sichtungen da sind oder die Frist um ist."""
    import rclpy
    from rclpy.qos import QoSDurabilityPolicy, QoSProfile, QoSReliabilityPolicy
    from robot_interfaces.srv import GetObjectPose
    from std_msgs.msg import String

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_funde')
    fest = QoSProfile(depth=1, reliability=QoSReliabilityPolicy.RELIABLE, durability=QoSDurabilityPolicy.TRANSIENT_LOCAL)
    sperre = threading.Lock()

    def merken(nachricht):
        with sperre:
            suche.meldung(nachricht.data)
    knoten.create_subscription(String, FUNDE_THEMA, merken, fest)
    klient = knoten.create_client(GetObjectPose, DIENST)
    beenden = im_hintergrund(knoten)
    try:
        if not klient.wait_for_service(timeout_sec=10.0):
            suche.grund = f'der Sucher antwortet nicht ({DIENST})'
            return
        ende = time.monotonic() + frist_s
        while time.monotonic() < ende and not suche.fertig:
            klient.call_async(GetObjectPose.Request(class_name=suche.gegenstand))     # hält den Sucher wach
            time.sleep(1.0)
    finally:
        beenden()


def suchen(gegenstand: str, platz: Optional[str], ablage: Path, frist_s: float,
           suchen_: Callable[[Suche, float], None] = ros_suchen, wanduhr: Callable[[], float] = time.time) -> int:
    suche = Suche(gegenstand, SICHTUNGEN if platz else 1)
    suchen_(suche, frist_s)
    if not suche.fertig:
        grund = suche.grund or f'{len(suche.orte)} neue Sichtungen, nötig {suche.noetig}. Steht sie oder er ganz im Bild'
        print(f'{gegenstand} nicht gefunden: {grund}{"." if suche.grund else "?"}', file=sys.stderr)
        return 1
    print(in_worten(suche.fund, wanduhr()))
    if platz:
        plaetze = json.loads(ablage.read_text(encoding='utf-8')) if ablage.exists() else {}
        plaetze[platz] = {'karte': suche.karte, 'gegenstand': gegenstand, 'ort': suche.ort(), 'raum': suche.fund['raum'],
                          'hoehe': suche.fund['hoehe']}
        ablage.parent.mkdir(parents=True, exist_ok=True)
        daneben = ablage.with_suffix('.neu')
        daneben.write_text(json.dumps(plaetze, ensure_ascii=False), encoding='utf-8')
        os.replace(daneben, ablage)
        print(f'Platz {platz} gemerkt, Median aus {len(suche.orte)} Sichtungen.')
    return 0


def vergleich(ablage: Path) -> int:
    """Wie weit liegen die Orte derselben Tasse auseinander, von allen Plätzen aus?"""
    plaetze = json.loads(ablage.read_text(encoding='utf-8')) if ablage.exists() else {}
    if len(plaetze) < 2 or len({(p['karte'], p['gegenstand']) for p in plaetze.values()}) != 1:
        print('Für den Vergleich braucht es denselben Gegenstand auf derselben Karte von mindestens zwei Plätzen.',
              file=sys.stderr)
        return 2
    mitte = [median(p['ort'][i] for p in plaetze.values()) for i in range(3)]
    namen = sorted(plaetze)
    for name in namen:
        p = plaetze[name]
        print(f'Platz {name}: Raum {p["raum"] or "unbekannt"}, {de(100 * math.dist(p["ort"][:2], mitte[:2]), 0)} cm neben '
              f'der gemeinsamen Mitte, {de(p["hoehe"])} m hoch')
    weit = max(math.dist(plaetze[a]['ort'][:2], plaetze[b]['ort'][:2]) for a in namen for b in namen)
    raeume = {p['raum'] for p in plaetze.values()}
    gut = weit <= GLEICH_M and len(raeume) == 1 and None not in raeume
    print(f'Größter Abstand zwischen zwei Plätzen: {de(100 * weit, 0)} cm (Grenze {de(100 * GLEICH_M, 0)} cm), '
          f'{"immer derselbe Raum" if len(raeume) == 1 else "VERSCHIEDENE RÄUME"}: {"passt" if gut else "PASST NICHT"}')
    return 0 if gut else 1


def main(argv=None, suchen_: Callable[[Suche, float], None] = ros_suchen) -> int:
    p = argparse.ArgumentParser(description='Funde des Suchers auf der Karte: zeigen, suchen, vergleichen.')
    p.add_argument('--suche', metavar='GEGENSTAND', help='jetzt nachsehen, etwa Tasse (braucht ROS)')
    p.add_argument('--platz', metavar='NAME', help='mit --suche: den Ort von diesem Standplatz aus merken')
    p.add_argument('--vergleich', action='store_true', help='die gemerkten Standplätze gegeneinander')
    p.add_argument('--vergessen', metavar='NR', help='einen Fund streichen, oder „alle“')
    p.add_argument('--frist', type=float, default=FRIST_S, help=f'so lange suchen, Vorgabe {FRIST_S:g} s')
    p.add_argument('--ordner', default=str(FUNDE_ORDNER), help=f'Fundbuch, Vorgabe {FUNDE_ORDNER}')
    p.add_argument('--ablage', default=str(VERGLEICH), help=f'Standplätze, Vorgabe {VERGLEICH}')
    a = p.parse_args(argv)
    ordner, ablage = Path(a.ordner).expanduser(), Path(a.ablage).expanduser()
    if im_repository(ablage.parent) or im_repository(ordner):
        print('Fehler: Orte der Wohnung bleiben außerhalb des Repositorys.', file=sys.stderr)
        return 2
    if a.platz and not a.suche or a.vergessen and a.vergessen != 'alle' and not a.vergessen.isdigit():
        p.error('--platz braucht --suche; --vergessen braucht eine Nummer oder „alle“')
    try:
        if a.suche:
            return suchen(a.suche, a.platz, ablage, a.frist, suchen_)
        if a.vergleich:
            return vergleich(ablage)
        return vergessen(ordner, a.vergessen) if a.vergessen else liste(ordner, time.time())
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}).', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Rechenlast und Pünktlichkeit auf dem Jetson messen (Stufe S-3a).

Frage: Hat der Jetson neben der Fahrsoftware noch Platz für die Kamera? Das
Werkzeug misst eine Weile lang nur lesend

- wie viele Kerne belegt sind und welche Programme sie brauchen (``/proc``),
- Temperatur und freien Speicher,
- wie viele Netzpakete verloren gingen, weil ein Empfangspuffer voll war,
- wie viel über WLAN und Kabel hinaus- und hereingeht,
- ob wichtige Meldungen pünktlich kommen: die längste Lücke je Thema gegen
  eine Frist, ab der die Fahrsoftware anhält.

Jede Messung heißt „Phase“ und landet in derselben Datei. Der Bericht stellt
die Phasen gegen die erste::

    python3 last_messen.py --phase A --name "Fahrsoftware allein" --sekunden 120 \\
        --frist /fusion/hwt601/wheel_odom_raw=0.18 --frist /scan_normiert=0.5
    python3 last_messen.py --bericht

Eine einzelne Datei ohne eigene Module, damit sie sich zum Jetson kopieren
lässt. ROS 2 braucht nur ``--frist``. Das Werkzeug sendet nichts.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

STANDARD_ABLAGE = Path('~/amadeus_kamera_s3/last.json')
TAKT_S = 5.0
PROGRAMME = 12
WARM_C = 85.0
KNAPP_MB = 1000
ROS_EINTRAG = re.compile(r'__node:=([\w/.-]+)')
Prozesse = Dict[int, Tuple[str, int]]
Netz = Dict[str, Tuple[int, int, int, int]]     # Karte -> Bytes und Pakete hinaus, Bytes und Pakete herein


def de(x: float, n: int = 1) -> str:
    return f'{x:.{n}f}'.replace('.', ',')


# ---------------------------------------------------------------- /proc

def programm_name(befehl: Sequence[str], kurz: str) -> str:
    """Lesbarer Name: ROS-Knotenname, sonst Skript hinter python, sonst Programm."""
    for teil in befehl:
        treffer = ROS_EINTRAG.search(teil)
        if treffer:
            return treffer.group(1).rsplit('/', 1)[-1]
    if not befehl:
        return kurz
    erstes = os.path.basename(befehl[0])
    if erstes.startswith('python'):
        if '-c' in befehl[1:3]:
            return 'python -c'
        skript = next((t for t in befehl[1:] if not t.startswith('-')), None)
        return os.path.basename(skript) if skript else erstes
    return erstes or kurz


def prozesse(proc: Path = Path('/proc')) -> Prozesse:
    """{pid: (Name, verbrauchte Takte)}; verschwundene Prozesse werden übergangen."""
    funde: Prozesse = {}
    for ordner in proc.iterdir():
        if not ordner.name.isdigit():
            continue
        try:
            stat = (ordner / 'stat').read_text(encoding='utf-8', errors='replace')
            befehl = (ordner / 'cmdline').read_bytes().decode('utf-8', 'replace').split('\0')
        except OSError:
            continue
        kurz = stat[stat.find('(') + 1:stat.rfind(')')]
        felder = stat[stat.rfind(')') + 2:].split()
        funde[int(ordner.name)] = (programm_name([t for t in befehl if t], kurz),
                                   int(felder[11]) + int(felder[12]))
    return funde


def kerne_takte(proc: Path = Path('/proc')) -> Tuple[int, int]:
    """(belegt, gesamt) über alle Kerne seit dem Einschalten."""
    werte = [int(v) for v in (proc / 'stat').read_text(encoding='utf-8').splitlines()[0].split()[1:9]]
    return sum(werte) - werte[3] - werte[4], sum(werte)     # ohne idle und iowait


def speicher_frei_mb(proc: Path = Path('/proc')) -> Optional[int]:
    treffer = re.search(r'^MemAvailable:\s+(\d+)', (proc / 'meminfo').read_text(encoding='utf-8'), re.M)
    return int(treffer.group(1)) // 1024 if treffer else None


def temperatur_c(waerme: Path = Path('/sys/class/thermal')) -> Optional[float]:
    """Heißeste Stelle; None, wenn der Rechner nichts meldet."""
    werte = []
    for datei in waerme.glob('thermal_zone*/temp'):
        try:
            werte.append(int(datei.read_text(encoding='utf-8')) / 1000.0)
        except (OSError, ValueError):
            continue
    werte = [w for w in werte if 0 < w < 150]
    return max(werte) if werte else None


def udp_verworfen(proc: Path = Path('/proc')) -> Optional[int]:
    """UDP-Pakete, für die im Empfangspuffer kein Platz war, seit dem Einschalten."""
    try:
        zeilen = [z.split() for z in (proc / 'net' / 'snmp').read_text(encoding='utf-8').splitlines()
                  if z.startswith('Udp:')]
        return int(dict(zip(*zeilen[:2]))['RcvbufErrors'])
    except (OSError, KeyError, ValueError, TypeError):
        return None


def netz(proc: Path = Path('/proc')) -> Netz:
    """Zähler aller Netzkarten außer ``lo``; was der Rechner mit sich selbst redet, zählt nicht."""
    try:
        zeilen = (proc / 'net' / 'dev').read_text(encoding='utf-8').splitlines()
    except OSError:
        return {}
    stand: Netz = {}
    for zeile in zeilen:
        karte, doppelpunkt, rest = zeile.partition(':')
        w = rest.split()
        if doppelpunkt and len(w) >= 10 and karte.strip() != 'lo':
            stand[karte.strip()] = (int(w[8]), int(w[9]), int(w[0]), int(w[1]))
    return stand


def messen(sekunden: float, proc: Path = Path('/proc'), waerme: Path = Path('/sys/class/thermal'),
           schlafen: Callable[[float], None] = time.sleep, uhr: Callable[[], float] = time.monotonic,
           takte_je_s: Optional[int] = None) -> dict:
    """Rechenlast über ``sekunden``; Programme gleichen Namens zählen zusammen."""
    takte_je_s = takte_je_s or os.sysconf('SC_CLK_TCK')
    kerne = sum(1 for z in (proc / 'stat').read_text(encoding='utf-8').splitlines() if re.match(r'cpu\d', z))
    beginn, anfang, vorher = uhr(), prozesse(proc), kerne_takte(proc)
    start, spitze, warm, frei, letzter = vorher, 0.0, [], [], anfang
    pakete, netz_anfang = udp_verworfen(proc), netz(proc)
    netz_vorher, zeit_vorher, netz_spitze = netz_anfang, beginn, {}
    summe: Dict[str, int] = {}
    while True:
        rest = sekunden - (uhr() - beginn)
        if rest <= 0:
            break
        schlafen(min(TAKT_S, rest))
        jetzt, stand = kerne_takte(proc), prozesse(proc)
        if jetzt[1] > vorher[1]:
            spitze = max(spitze, kerne * (jetzt[0] - vorher[0]) / (jetzt[1] - vorher[1]))
        for pid, (name, takte) in stand.items():        # je Takt, damit auch kurze Programme zählen
            alt = letzter.get(pid)
            summe[name] = summe.get(name, 0) + max(0, takte - (alt[1] if alt and alt[0] == name else takte))
        vorher, letzter = jetzt, stand
        zaehler, zeit = netz(proc), uhr()
        for karte in set(zaehler) & set(netz_vorher):
            tempo = 8e-6 * (zaehler[karte][0] - netz_vorher[karte][0]) / max(zeit - zeit_vorher, 1e-6)
            netz_spitze[karte] = max(netz_spitze.get(karte, 0.0), tempo)
        netz_vorher, zeit_vorher = zaehler, zeit
        warm.append(temperatur_c(waerme))
        frei.append(speicher_frei_mb(proc))
    dauer = max(uhr() - beginn, 1e-6)
    warm, frei = [w for w in warm if w is not None], [f for f in frei if f is not None]
    pakete = None if pakete is None else udp_verworfen(proc) - pakete
    je = sorted(((n, t / takte_je_s / dauer) for n, t in summe.items()), key=lambda x: (-x[1], x[0]))
    return {'sekunden': round(dauer, 1), 'kerne': kerne,
            'belegt': kerne * (vorher[0] - start[0]) / max(vorher[1] - start[1], 1), 'spitze': spitze,
            'temperatur_c': max(warm) if warm else None, 'frei_mb': min(frei) if frei else None,
            'udp_verworfen': pakete,
            'netz': {karte: {'hin_mbit': 8e-6 * d[0] / dauer, 'hin_pakete': d[1] / dauer, 'spitze_mbit': netz_spitze[karte],
                             'her_mbit': 8e-6 * d[2] / dauer, 'her_pakete': d[3] / dauer}
                     for karte in sorted(netz_spitze) if karte in netz_anfang
                     for d in [[b - a for a, b in zip(netz_anfang[karte], netz_vorher[karte])]] if d[0] + d[2] > 0},
            'programme': [[n, round(k, 3)] for n, k in je[:PROGRAMME] if k >= 0.005]}


# ---------------------------------------------------------------- Pünktlichkeit

class Horcher:
    """Merkt sich je Thema, wann Meldungen ankommen; daraus die längste Lücke."""

    def __init__(self, fristen: Dict[str, float], uhr: Callable[[], float] = time.monotonic):
        self.fristen, self.uhr = dict(fristen), uhr
        self._letzte: Dict[str, float] = {}
        self._stand = {t: {'anzahl': 0, 'luecke_s': 0.0, 'zu_spaet': 0} for t in fristen}
        self._beginn: Optional[float] = None

    def beginnen(self) -> None:
        self._beginn = self.uhr()
        self._letzte = {t: self._beginn for t in self.fristen}

    def meldung(self, thema: str) -> None:
        if self._beginn is not None:
            self._luecke(thema, self.uhr())
            self._stand[thema]['anzahl'] += 1

    def _luecke(self, thema: str, jetzt: float) -> None:
        luecke, s = jetzt - self._letzte[thema], self._stand[thema]
        self._letzte[thema] = jetzt
        s['luecke_s'] = max(s['luecke_s'], luecke)
        s['zu_spaet'] += luecke > self.fristen[thema]

    def ergebnis(self) -> dict:
        jetzt = self.uhr()
        for thema in self.fristen:                       # auch das Schweigen am Ende zählt
            self._luecke(thema, jetzt)
        return {t: {**s, 'luecke_s': round(s['luecke_s'], 3), 'frist_s': self.fristen[t]}
                for t, s in self._stand.items()}


def ros_horchen(horcher: Horcher, suchen_s: float = 8.0) -> Callable[[], None]:
    """Abonniert die Themen, ohne sie auszupacken. Rückgabe: Beenden."""
    import rclpy
    from rclpy.executors import ExternalShutdownException
    from rclpy.qos import QoSProfile, QoSReliabilityPolicy
    from rosidl_runtime_py.utilities import get_message

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_last_messen')
    faden = threading.Thread(target=lambda: _drehen(rclpy, knoten, ExternalShutdownException), daemon=True)
    offen, ende = set(horcher.fristen), time.monotonic() + suchen_s
    while offen and time.monotonic() < ende:
        arten = dict(knoten.get_topic_names_and_types())
        for thema in sorted(offen & set(arten)):
            knoten.create_subscription(get_message(arten[thema][0]), thema,
                                       lambda _, t=thema: horcher.meldung(t),
                                       QoSProfile(depth=20, reliability=QoSReliabilityPolicy.BEST_EFFORT), raw=True)
            offen.discard(thema)
        time.sleep(0.2)
    faden.start()
    time.sleep(1.0)
    horcher.beginnen()

    def beenden():
        rclpy.try_shutdown()
        faden.join(timeout=3.0)
        knoten.destroy_node()
    return beenden


def _drehen(rclpy, knoten, ende) -> None:
    try:
        rclpy.spin(knoten)
    except (ende, KeyboardInterrupt):
        pass


# ---------------------------------------------------------------- Bericht

def _zeile(name: str, p: dict, erste: Optional[dict]) -> List[str]:
    kopf = (f'Phase {name} „{p["name"]}“ ({de(p["sekunden"], 0)} s): {de(p["belegt"])} von {p["kerne"]} Kernen '
            f'belegt, Spitze {de(p["spitze"])}')
    if erste is not None:
        unterschied = p['belegt'] - erste['belegt']
        kopf += f' ({"−" if unterschied <= -0.005 else "+"}{de(abs(unterschied), 2)} gegen die erste Phase)'
    if p.get('temperatur_c') is not None:
        kopf += f'; {de(p["temperatur_c"], 0)} °C'
    if p.get('frei_mb') is not None:
        kopf += f'; {p["frei_mb"]} MB frei'
    if p.get('udp_verworfen') is not None:
        kopf += f'; {p["udp_verworfen"]} Netzpakete verworfen'
    zeilen = [kopf]
    for thema, s in p.get('themen', {}).items():
        if not s['anzahl']:
            zeilen.append(f'  {thema}: keine Meldung')
            continue
        urteil = 'pünktlich' if s['luecke_s'] <= s['frist_s'] else f'ZU SPÄT, {s["zu_spaet"]}-mal'
        zeilen.append(f'  {thema}: {de(s["anzahl"] / p["sekunden"])} je s, längste Lücke {de(s["luecke_s"], 2)} s '
                      f'(Frist {de(s["frist_s"], 2)}) {urteil}')
    for karte, n in p.get('netz', {}).items():
        zeilen.append(f'  Netz {karte}: hinaus {de(n["hin_mbit"])} Mbit/s (Spitze {de(n["spitze_mbit"])}) in '
                      f'{de(n["hin_pakete"], 0)} Paketen je s, herein {de(n["her_mbit"])} Mbit/s in {de(n["her_pakete"], 0)}')
    zeilen.append('  Programme (Kerne): ' + ', '.join(f'{n} {de(k, 2)}' for n, k in p['programme']))
    if (p.get('temperatur_c') or 0) >= WARM_C:
        zeilen.append(f'  Achtung: wärmer als {de(WARM_C, 0)} °C.')
    if p.get('frei_mb') is not None and p['frei_mb'] < KNAPP_MB:
        zeilen.append(f'  Achtung: weniger als {KNAPP_MB} MB Speicher frei.')
    return zeilen


def bericht(phasen: Dict[str, dict]) -> str:
    zeilen, erste = ['== Rechenlast und Pünktlichkeit'], None
    for name, p in phasen.items():
        zeilen += _zeile(name, p, erste)
        erste = erste or p
    return '\n'.join(zeilen)


def laden(pfad: Path) -> Dict[str, dict]:
    return json.loads(pfad.read_text(encoding='utf-8'))['phasen'] if pfad.exists() else {}


def speichern(pfad: Path, phasen: Dict[str, dict]) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    vorlaeufig = pfad.with_name(pfad.name + '.neu')
    vorlaeufig.write_text(json.dumps({'schema_version': 1, 'phasen': phasen}, ensure_ascii=False, indent=1),
                          encoding='utf-8')
    os.replace(vorlaeufig, pfad)


def frist_lesen(text: str) -> Tuple[str, float]:
    thema, _, wert = text.partition('=')
    try:
        frist = float(wert)
    except ValueError:
        frist = 0.0
    if not thema.startswith('/') or frist <= 0:
        raise argparse.ArgumentTypeError(f'„{text}“: erwartet /thema=Sekunden')
    return thema, frist


def main(argv=None, horchen: Callable[[Horcher], Callable[[], None]] = ros_horchen,
         last: Callable[[float], dict] = messen) -> int:
    p = argparse.ArgumentParser(description='Rechenlast und Pünktlichkeit messen (Stufe S-3a), nur lesend.')
    p.add_argument('--phase', help='Kürzel der Messung, etwa A')
    p.add_argument('--name', default='', help='was dabei lief')
    p.add_argument('--sekunden', type=float, default=120.0, help='Vorgabe 120')
    p.add_argument('--frist', type=frist_lesen, action='append', default=[], metavar='/THEMA=S',
                   help='Meldungen auf /THEMA dürfen höchstens S Sekunden auseinanderliegen; mehrfach möglich')
    p.add_argument('--ablage', default=str(STANDARD_ABLAGE), help=f'Vorgabe {STANDARD_ABLAGE}')
    p.add_argument('--bericht', action='store_true', help='nur zeigen, was gemessen ist')
    a = p.parse_args(argv)
    ablage = Path(a.ablage).expanduser()
    try:
        phasen = laden(ablage)
    except (OSError, ValueError, KeyError) as fehler:
        print(f'Fehler: {ablage} nicht lesbar ({fehler})', file=sys.stderr)
        return 2
    if a.bericht:
        print(bericht(phasen) if phasen else f'Noch nichts gemessen ({ablage}).')
        return 0 if phasen else 1
    if not a.phase or not 5 <= a.sekunden <= 1800:
        print('Fehler: --phase fehlt oder --sekunden nicht zwischen 5 und 1800', file=sys.stderr)
        return 2
    horcher, beenden = Horcher(dict(a.frist)), None
    if a.frist:
        try:
            beenden = horchen(horcher)
        except ImportError as fehler:
            print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name})', file=sys.stderr)
            return 2
    print(f'Messe {a.sekunden:g} s lang …', flush=True)
    ergebnis = last(a.sekunden)
    if beenden:
        ergebnis['themen'] = horcher.ergebnis()
        beenden()
    phasen[a.phase] = {'name': a.name or a.phase, **ergebnis}
    speichern(ablage, phasen)
    erste = next(iter(phasen.values()))
    print('\n'.join(_zeile(a.phase, phasen[a.phase], None if phasen[a.phase] is erste else erste)))
    return 0


if __name__ == '__main__':
    sys.exit(main())

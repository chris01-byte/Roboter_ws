"""Ort gegen das Maßband (Stufe S-2, Kriterium B3).

Amadeus steht still. Eine Tasse steht an Stellen, die mit dem Maßband
gemessen sind. Der Sucher-Knoten nennt ihren Ort relativ zum Roboter
(``base_link``: x nach vorn ab der Antriebsachse, y nach links). Hier wird
beides verglichen.

Bezug der Stellen:
    vorne     Gehäusefront bis Vorderkante der Tasse, waagerecht gemessen.
              Die Kamera misst die ihr zugewandte Seite der Tasse.
    seitlich  Mittellinie des Roboters bis Mitte der Tasse; links positiv.

Grenze B3 (KONZEPT 9, bestätigt am 17.12.2026): höchstens 5 cm bis 1,5 m,
höchstens 10 cm auf 2 bis 3 m. B3 gilt als erfüllt, wenn jede Stelle in
ihrer Grenze liegt.
"""
from __future__ import annotations

import json
import math
import os
import statistics
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

FRONT_X_M = 0.27            # Gehäusefront vor der Antriebsachse (URDF: 270 mm)
BASE_LINK_HOEHE_M = 0.09    # base_link über dem Boden (oak.launch.py)
NAH_BIS_M = 1.5
GRENZE_NAH_M = 0.05
GRENZE_FERN_M = 0.10
MIN_PROBEN = 3


@dataclass(frozen=True)
class Stelle:
    vorne: float
    seitlich: float = 0.0

    def name(self) -> str:
        return f'{de(self.vorne, 1)} m, {seitlich_text(self.seitlich)}'


STANDARD_PLAN: Tuple[Stelle, ...] = tuple(
    Stelle(v, s) for v in (1.5, 2.0, 2.5, 3.0) for s in (0.3, 0.0, -0.3))


def de(zahl: float, stellen: int = 2) -> str:
    return f'{zahl:.{stellen}f}'.replace('.', ',')


def seitlich_text(seitlich: float) -> str:
    if abs(seitlich) < 0.005:
        return 'mittig'
    return f'{de(abs(seitlich), 2)} m {"links" if seitlich > 0 else "rechts"}'


def grenze_m(stelle: Stelle) -> float:
    return GRENZE_NAH_M if stelle.vorne <= NAH_BIS_M + 1e-9 else GRENZE_FERN_M


def erwartet(stelle: Stelle, front_x: float = FRONT_X_M) -> Tuple[float, float]:
    """Wo die Tasse in base_link liegen müsste."""
    return front_x + stelle.vorne, stelle.seitlich


def plan_lesen(vorne: str, seitlich: str) -> Tuple[Stelle, ...]:
    """'1.5 2 2.5 3' und '0.3 0 -0.3' -> alle Kombinationen."""
    def zahlen(text: str, name: str) -> List[float]:
        werte = []
        for teil in text.replace(';', ' ').split():
            try:
                werte.append(round(float(teil.replace(',', '.')), 3))
            except ValueError:
                raise ValueError(f'{name}: {teil!r} ist keine Zahl') from None
        if not werte:
            raise ValueError(f'{name}: mindestens ein Wert nötig')
        return werte
    vorn = zahlen(vorne, 'vorne')
    seit = zahlen(seitlich, 'seitlich')
    if any(not 0.3 <= v <= 6.0 for v in vorn):
        raise ValueError('vorne: 0,3 bis 6 m erwartet')
    if any(abs(s) > 2.0 for s in seit):
        raise ValueError('seitlich: höchstens 2 m erwartet')
    return tuple(Stelle(v, s) for v in vorn for s in seit)


# ---------------------------------------------------------------- Proben

@dataclass(frozen=True)
class Probe:
    x: float
    y: float
    z: float
    wert: float
    zeit: float          # Zeitstempel der Erkennung (Sekunden, Uhr des KI-Rechners)


Frage = Callable[[], Optional[Probe]]


def proben_sammeln(frage: Frage, ab_zeit: float, anzahl: int = 5, frist_s: float = 10.0,
                   takt_s: float = 0.3, uhr: Callable[[], float] = time.monotonic,
                   schlafen: Callable[[float], None] = time.sleep) -> List[Probe]:
    """Frische, verschiedene Erkennungen sammeln.

    Eine Probe zählt nur, wenn sie nach ``ab_zeit`` erkannt wurde: Der Knoten
    antwortet sonst aus seinem Gedächtnis, also womöglich mit dem Ort von
    vorhin. Jede Erkennung zählt einmal.
    """
    proben: List[Probe] = []
    gesehen = set()
    ende = uhr() + frist_s
    while len(proben) < anzahl and uhr() < ende:
        probe = frage()
        if probe is not None and probe.zeit > ab_zeit and probe.zeit not in gesehen:
            gesehen.add(probe.zeit)
            proben.append(probe)
            continue
        schlafen(takt_s)
    return proben


# ---------------------------------------------------------------- Messung

@dataclass
class Messung:
    stelle: Stelle
    x: float
    y: float
    z: float
    proben: int
    wert: float
    front_x: float = FRONT_X_M
    zeit: float = field(default_factory=time.time)

    @property
    def dx(self) -> float:
        return self.x - erwartet(self.stelle, self.front_x)[0]

    @property
    def dy(self) -> float:
        return self.y - erwartet(self.stelle, self.front_x)[1]

    @property
    def abweichung(self) -> float:
        return math.hypot(self.dx, self.dy)

    @property
    def grenze(self) -> float:
        return grenze_m(self.stelle)

    @property
    def ok(self) -> bool:
        return self.abweichung <= self.grenze + 1e-9

    def gemessen_vorne(self) -> float:
        return self.x - self.front_x

    def als_daten(self) -> dict:
        daten = asdict(self)
        daten['stelle'] = asdict(self.stelle)
        daten.update({'dx': round(self.dx, 4), 'dy': round(self.dy, 4),
                      'abweichung': round(self.abweichung, 4), 'grenze': self.grenze, 'ok': self.ok})
        return daten


def messung_aus_proben(stelle: Stelle, proben: Sequence[Probe], front_x: float = FRONT_X_M) -> Optional[Messung]:
    """Median der Proben; zu wenige Proben: None."""
    if len(proben) < MIN_PROBEN:
        return None
    return Messung(stelle=stelle,
                   x=statistics.median(p.x for p in proben),
                   y=statistics.median(p.y for p in proben),
                   z=statistics.median(p.z for p in proben),
                   proben=len(proben),
                   wert=statistics.median(p.wert for p in proben),
                   front_x=front_x)


def messung_lesen(daten: dict) -> Messung:
    stelle = Stelle(float(daten['stelle']['vorne']), float(daten['stelle']['seitlich']))
    return Messung(stelle=stelle, x=float(daten['x']), y=float(daten['y']), z=float(daten['z']),
                   proben=int(daten['proben']), wert=float(daten['wert']),
                   front_x=float(daten.get('front_x', FRONT_X_M)), zeit=float(daten.get('zeit', 0.0)))


# ---------------------------------------------------------------- Auswertung

def steigung(punkte: Sequence[Tuple[float, float]]) -> Optional[float]:
    """Steigung der Ausgleichsgeraden; None bei weniger als zwei x-Werten."""
    xs = [p[0] for p in punkte]
    if len(set(xs)) < 2:
        return None
    mx, my = statistics.mean(xs), statistics.mean(p[1] for p in punkte)
    zaehler = sum((x - mx) * (y - my) for x, y in punkte)
    nenner = sum((x - mx) ** 2 for x in xs)
    return zaehler / nenner


def auswerten(messungen: Sequence[Messung], plan: Sequence[Stelle]) -> dict:
    je_stelle: Dict[Stelle, Messung] = {m.stelle: m for m in messungen}
    gemessen = [je_stelle[s] for s in plan if s in je_stelle]
    in_grenze = sum(1 for m in gemessen if m.ok)
    vollstaendig = len(gemessen) == len(plan)
    st = steigung([(m.stelle.vorne, m.dx) for m in gemessen])
    return {
        'stellen': len(plan), 'gemessen': len(gemessen), 'in_grenze': in_grenze,
        'b3': (in_grenze == len(gemessen)) if vollstaendig else None,
        'mittel_dx': statistics.mean(m.dx for m in gemessen) if gemessen else None,
        'mittel_dy': statistics.mean(m.dy for m in gemessen) if gemessen else None,
        'steigung_dx': st,
        'groesste': max((m.abweichung for m in gemessen), default=None),
    }


def hinweise(a: dict) -> List[str]:
    """Was eine wiederkehrende Abweichung nahelegt."""
    texte = []
    if a['steigung_dx'] is not None and abs(a['steigung_dx']) >= 0.03:
        richtung = 'zu weit' if a['steigung_dx'] > 0 else 'zu nah'
        texte.append(f'Der Ort liegt mit wachsender Entfernung {richtung} (um {de(abs(a["steigung_dx"]) * 100, 0)} cm '
                     'je Meter). Das spricht für eine falsche Neigung der Kamera: neigung_messen.py wiederholen.')
    if a['mittel_dx'] is not None and abs(a['mittel_dx']) >= 0.03 and (a['steigung_dx'] is None or abs(a['steigung_dx']) < 0.03):
        texte.append(f'Alle Orte liegen um etwa {de(abs(a["mittel_dx"]) * 100, 0)} cm '
                     f'{"zu weit" if a["mittel_dx"] > 0 else "zu nah"}. Das spricht für einen festen Versatz, '
                     'etwa die Lage der Gehäusefront (--front-x) oder der Kamera.')
    if a['mittel_dy'] is not None and abs(a['mittel_dy']) >= 0.03:
        texte.append(f'Alle Orte liegen um etwa {de(abs(a["mittel_dy"]) * 100, 0)} cm zu weit '
                     f'{"links" if a["mittel_dy"] > 0 else "rechts"}. Steht Amadeus gerade zur Mittellinie?')
    return texte


def bericht(messungen: Sequence[Messung], plan: Sequence[Stelle]) -> str:
    je_stelle = {m.stelle: m for m in messungen}
    zeilen = ['== Ort gegen Maßband (B3)',
              '  Stelle                      gemessen                 Abweichung  Grenze  in Grenze']
    for s in plan:
        m = je_stelle.get(s)
        if m is None:
            zeilen.append(f'  {s.name():<27} noch nicht gemessen')
            continue
        gemessen = f'{de(m.gemessen_vorne())} m, {seitlich_text(m.y)}'
        zeilen.append(f'  {s.name():<27} {gemessen:<24} {de(m.abweichung * 100, 1):>6} cm  '
                      f'{de(m.grenze * 100, 0):>3} cm  {"ja" if m.ok else "NEIN"}')
    a = auswerten(messungen, plan)
    if a['gemessen']:
        dx, dy = a['mittel_dx'], a['mittel_dy']
        zeilen.append(f'  Mittel: {de(abs(dx) * 100, 1)} cm {"zu weit" if dx >= 0 else "zu nah"}, '
                      f'{de(abs(dy) * 100, 1)} cm zu weit {"links" if dy >= 0 else "rechts"}; '
                      f'größte Abweichung {de(a["groesste"] * 100, 1)} cm')
        zeilen.append('  Höhe der Tasse über dem Boden: '
                      + ', '.join(sorted({de(m.z + BASE_LINK_HOEHE_M) + ' m' for m in je_stelle.values()})))
    if a['b3'] is None:
        zeilen.append(f'  B3: offen, {a["gemessen"]} von {a["stellen"]} Stellen gemessen '
                      f'({a["in_grenze"]} davon in der Grenze)')
    else:
        zeilen.append(f'  B3 erfüllt: {"ja" if a["b3"] else "NEIN"} ({a["in_grenze"]} von {a["stellen"]} Stellen in der Grenze)')
    zeilen += ['  Hinweis: ' + t for t in hinweise(a)]
    return '\n'.join(zeilen)


# ---------------------------------------------------------------- Ablage

def speichern(pfad: Path, messungen: Sequence[Messung], plan: Sequence[Stelle], extra: Optional[dict] = None) -> None:
    """Nur Zahlen, ganz oder gar nicht."""
    daten = {'schema_version': 1, 'plan': [asdict(s) for s in plan],
             'messungen': [m.als_daten() for m in messungen], **(extra or {})}
    pfad.parent.mkdir(parents=True, exist_ok=True)
    fd, vorlaeufig = tempfile.mkstemp(prefix='.ort-', suffix='.json', dir=str(pfad.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as datei:
            json.dump(daten, datei, ensure_ascii=False, indent=1)
        os.replace(vorlaeufig, pfad)
    except BaseException:
        try:
            os.unlink(vorlaeufig)
        except OSError:
            pass
        raise


def laden(pfad: Path) -> Tuple[List[Messung], Tuple[Stelle, ...]]:
    daten = json.loads(pfad.read_text(encoding='utf-8'))
    plan = tuple(Stelle(float(s['vorne']), float(s['seitlich'])) for s in daten['plan'])
    return [messung_lesen(m) for m in daten['messungen']], plan

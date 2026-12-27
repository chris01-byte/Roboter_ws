"""Ort gegen das Maßband (Stufe S-2, Kriterium B3).

Amadeus steht still, nur grob gerade vor dem Tisch. Gemessen wird mit dem
Maßband nur, was sich ohne Winkel genau messen lässt:

    Abstand   je Standplatz einmal, auf dem Boden: von der Mitte der
              Gehäusefront bis senkrecht unter die mittlere Marke an der
              Tischkante.
    Marken    drei Marken an der Tischkante, links, Mitte, rechts, je
              30 cm auseinander (auf dem Tisch gemessen). Die Tasse steht mit
              der Vorderkante an der Tischkante, mittig auf der Marke.

Der Sucher-Knoten nennt den Ort der Tasse relativ zum Roboter (``base_link``:
x nach vorn ab der Antriebsachse, y nach links). Wie schräg Amadeus zur
Tischkante steht und in welcher Richtung die mittlere Marke liegt, ist
unbekannt; beides wird aus den drei Tassen eines Standplatzes geschätzt
(``platz_auswerten``). Was dann noch abweicht, ist der Fehler des Suchers:
die Entfernung gegen das Maßband und die Abstände der Tassen gegen 30 cm.

Nicht prüfbar ist so ein fester seitlicher Drehfehler der Kamera: Er sieht
aus wie schräges Hinstellen.

Grenze B3 (KONZEPT 9, bestätigt am 17.12.2026): höchstens 5 cm bis 1,5 m,
höchstens 10 cm auf 2 bis 3 m. Ein Maß bis 1,75 m zählt als nah. B3 gilt als
erfüllt, wenn jede Tasse in ihrer Grenze liegt.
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
NAH_BIS_M = 1.75            # Maße bis hier zählen als „aus 1,5 m“
GRENZE_NAH_M = 0.05
GRENZE_FERN_M = 0.10
MIN_PROBEN = 3
ABSTAND_MARKEN_M = 0.30
MIN_SPANNE_M = 0.9          # so weit liegen die Standplätze mindestens auseinander, bevor die Höhe zählt
STANDARD_PLAETZE = (1.5, 2.0, 2.5, 3.0)
MARKEN = (1, 0, -1)          # links, Mitte, rechts (von Amadeus aus gesehen)
MIN_ABSTAND_M, MAX_ABSTAND_M = 0.5, 6.0
SCHEMA = 2

Punkt = Tuple[float, float]


def de(zahl: float, stellen: int = 2) -> str:
    return f'{zahl:.{stellen}f}'.replace('.', ',')


def marke_name(marke: int) -> str:
    return {1: 'links', 0: 'Mitte', -1: 'rechts'}[marke]


def seitlich_text(seitlich: float) -> str:
    if abs(seitlich) < 0.005:
        return 'mittig'
    return f'{de(abs(seitlich), 2)} m {"links" if seitlich > 0 else "rechts"}'


def grenze_m(abstand: float) -> float:
    return GRENZE_NAH_M if abstand <= NAH_BIS_M + 1e-9 else GRENZE_FERN_M


def zahl_lesen(text: object, name: str = 'Wert') -> float:
    """'1,52' oder 1.52 -> 1.52."""
    if isinstance(text, bool):
        raise ValueError(f'{name}: Zahl erwartet')
    if isinstance(text, (int, float)):
        wert = float(text)
    else:
        try:
            wert = float(str(text).strip().rstrip('m').strip().replace(',', '.'))
        except ValueError:
            raise ValueError(f'{name}: {text!r} ist keine Zahl') from None
    if not math.isfinite(wert):
        raise ValueError(f'{name}: Zahl erwartet')
    return wert


def abstand_pruefen(wert: float) -> float:
    if not MIN_ABSTAND_M <= wert <= MAX_ABSTAND_M:
        raise ValueError(f'Abstand: {de(MIN_ABSTAND_M, 1)} bis {de(MAX_ABSTAND_M, 1)} m erwartet')
    return round(wert, 3)


def plaetze_lesen(text: str) -> Tuple[float, ...]:
    """'1.5 2 2.5 3' -> ungefähre Abstände der Standplätze."""
    werte = [abstand_pruefen(zahl_lesen(teil, 'Standplatz')) for teil in text.replace(';', ' ').split()]
    if not werte:
        raise ValueError('mindestens ein Standplatz nötig')
    return tuple(werte)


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
    platz: int
    marke: int
    x: float
    y: float
    z: float
    proben: int
    wert: float
    zeit: float = field(default_factory=time.time)

    def entfernung(self, front_x: float = FRONT_X_M) -> float:
        """Waagerechter Abstand von der Mitte der Gehäusefront."""
        return math.hypot(self.x - front_x, self.y)

    def als_daten(self) -> dict:
        return asdict(self)


def messung_aus_proben(platz: int, marke: int, proben: Sequence[Probe]) -> Optional[Messung]:
    """Median der Proben; zu wenige Proben: None."""
    if len(proben) < MIN_PROBEN:
        return None
    return Messung(platz=platz, marke=marke,
                   x=statistics.median(p.x for p in proben),
                   y=statistics.median(p.y for p in proben),
                   z=statistics.median(p.z for p in proben),
                   proben=len(proben),
                   wert=statistics.median(p.wert for p in proben))


def messung_lesen(daten: dict) -> Messung:
    marke = int(daten['marke'])
    if marke not in MARKEN:
        raise ValueError(f'unbekannte Marke {marke}')
    return Messung(platz=int(daten['platz']), marke=marke, x=float(daten['x']), y=float(daten['y']),
                   z=float(daten['z']), proben=int(daten['proben']), wert=float(daten['wert']),
                   zeit=float(daten.get('zeit', 0.0)))


# ---------------------------------------------------------------- Auswertung

def _einheit(x: float, y: float) -> Optional[Punkt]:
    laenge = math.hypot(x, y)
    return None if laenge < 1e-9 else (x / laenge, y / laenge)


def platz_auswerten(abstand: Optional[float], punkte: Dict[int, Punkt], front_x: float = FRONT_X_M,
                    abstand_marken: float = ABSTAND_MARKEN_M) -> Optional[dict]:
    """Soll-Orte eines Standplatzes schätzen und mit den gemessenen vergleichen.

    Bekannt: der Abstand Gehäusefront -> mittlere Marke (Maßband) und der
    Abstand der Marken. Unbekannt: Richtung zur mittleren Marke und Lage der
    Tischkante. Beides nach kleinsten Quadraten: Die Tischkante liegt
    parallel zur Linie rechts -> links, die Richtung zeigt auf den
    Schwerpunkt der um die Markenlage zurückgeschobenen Punkte. Ohne Maß oder
    ohne mittlere Tasse: None.
    """
    if abstand is None or 0 not in punkte:
        return None
    if 1 in punkte and -1 in punkte:
        kante = _einheit(punkte[1][0] - punkte[-1][0], punkte[1][1] - punkte[-1][1])
    elif 1 in punkte:
        kante = _einheit(punkte[1][0] - punkte[0][0], punkte[1][1] - punkte[0][1])
    elif -1 in punkte:
        kante = _einheit(punkte[0][0] - punkte[-1][0], punkte[0][1] - punkte[-1][1])
    else:
        kante = None
    kx, ky = kante if kante else (0.0, 0.0)
    s = abstand_marken
    zurueck = [(p[0] - m * s * kx, p[1] - m * s * ky) for m, p in punkte.items()]
    richtung = _einheit(statistics.mean(q[0] for q in zurueck) - front_x,
                        statistics.mean(q[1] for q in zurueck))
    if richtung is None:
        return None
    mitte_soll = (front_x + abstand * richtung[0], abstand * richtung[1])
    grenze = grenze_m(abstand)
    marken = {}
    for m, p in punkte.items():
        soll = (mitte_soll[0] + m * s * kx, mitte_soll[1] + m * s * ky)
        abw = math.hypot(p[0] - soll[0], p[1] - soll[1])
        marken[m] = {'soll': soll, 'abweichung': abw, 'ok': abw <= grenze + 1e-9}
    mitte = punkte[0]
    entfernung = math.hypot(mitte[0] - front_x, mitte[1])
    return {
        'abstand': abstand, 'grenze': grenze, 'marken': marken,
        'entfernung_mitte': entfernung, 'fehler_entfernung': entfernung - abstand,
        'abstaende': {m: math.hypot(punkte[m][0] - mitte[0], punkte[m][1] - mitte[1])
                      for m in (1, -1) if m in punkte},
        # 0°: Tischkante quer zur Blickrichtung. Die Richtung der Neigung zählt nicht.
        'schraeg_grad': None if kante is None else abs(math.degrees(math.atan2(kx, ky))),
    }


def steigung(punkte: Sequence[Tuple[float, float]]) -> Optional[float]:
    """Steigung der Ausgleichsgeraden; None bei weniger als zwei x-Werten."""
    xs = [p[0] for p in punkte]
    if len(set(xs)) < 2:
        return None
    mx, my = statistics.mean(xs), statistics.mean(p[1] for p in punkte)
    zaehler = sum((x - mx) * (y - my) for x, y in punkte)
    nenner = sum((x - mx) ** 2 for x in xs)
    return zaehler / nenner


def hoehen_je_platz(abstaende: Sequence[Optional[float]],
                    messungen: Sequence[Messung]) -> List[Optional[float]]:
    """Mittlere Höhe der Tassen je Standplatz in base_link; ohne Messung None."""
    je = [[m.z for m in messungen if m.platz == i] for i in range(len(abstaende))]
    return [statistics.mean(z) if z else None for z in je]


def auswerten(abstaende: Sequence[Optional[float]], messungen: Sequence[Messung],
              front_x: float = FRONT_X_M, abstand_marken: float = ABSTAND_MARKEN_M) -> dict:
    """Alle Standplätze; ``abstaende[i]`` ist das Maß von Standplatz i (oder None)."""
    plaetze = []
    for i, abstand in enumerate(abstaende):
        punkte = {m.marke: (m.x, m.y) for m in messungen if m.platz == i}
        plaetze.append(platz_auswerten(abstand, punkte, front_x, abstand_marken))
    hoehen = hoehen_je_platz(abstaende, messungen)
    weit_genug = [(a, z) for a, z in zip(abstaende, hoehen) if a is not None and z is not None]
    spanne = max((a for a, _ in weit_genug), default=0.0) - min((a for a, _ in weit_genug), default=0.0)
    noetig = len(abstaende) * len(MARKEN)
    gemessen = sum(1 for m in messungen if 0 <= m.platz < len(abstaende))
    bewertet = [w for p in plaetze if p for w in p['marken'].values()]
    in_grenze = sum(1 for w in bewertet if w['ok'])
    entf = [(p['abstand'], p['fehler_entfernung']) for p in plaetze if p]
    seiten = [d - abstand_marken for p in plaetze if p for d in p['abstaende'].values()]
    return {
        'plaetze': plaetze, 'noetig': noetig, 'gemessen': gemessen, 'bewertet': len(bewertet),
        'in_grenze': in_grenze,
        'b3': (in_grenze == noetig) if len(bewertet) == noetig else None,
        'mittel_entfernung': statistics.mean(e for _, e in entf) if entf else None,
        'steigung_entfernung': steigung(entf),
        'steigung_hoehe': steigung(weit_genug) if spanne >= MIN_SPANNE_M - 1e-9 else None,
        'mittel_abstand_marken': statistics.mean(seiten) if seiten else None,
        'groesste': max((w['abweichung'] for w in bewertet), default=None),
    }


def hinweise(a: dict) -> List[str]:
    """Was eine wiederkehrende Abweichung nahelegt.

    Eine falsche Neigung dreht alle Punkte um die Kamera. Das verschiebt eine
    Tasse auf Tischhöhe waagerecht nur um etwa 1 cm je Grad, überall gleich;
    die gemessene Höhe dagegen steigt oder fällt mit dem Abstand (1,7 cm je
    Grad und Meter). Wächst die Entfernung selbst, liegt es an der Tiefe.
    """
    texte = []
    st, mittel, hoehe = a['steigung_entfernung'], a['mittel_entfernung'], a['steigung_hoehe']
    neigung_falsch = hoehe is not None and abs(hoehe) >= 0.03
    if neigung_falsch:
        grad = de(math.degrees(math.atan(abs(hoehe))), 0)
        texte.append(f'Die Tasse erscheint mit wachsendem Abstand {"höher" if hoehe > 0 else "tiefer"} '
                     f'(um {de(abs(hoehe) * 100, 0)} cm je Meter). Das spricht für eine falsche Neigung: Die '
                     f'Kamera steht etwa {grad}° {"steiler" if hoehe > 0 else "flacher"} als mit cam_pitch '
                     'angegeben. neigung_messen.py wiederholen.')
    if st is not None and abs(st) >= 0.03:
        texte.append(f'Die Entfernung ist mit wachsendem Abstand {"zu groß" if st > 0 else "zu klein"} '
                     f'(um {de(abs(st) * 100, 0)} cm je Meter). Das spricht für einen Maßstabsfehler der '
                     'Tiefe, nicht für die Neigung. neigung_messen.py nennt den passenden Wert für depth_scale.')
    elif mittel is not None and abs(mittel) >= 0.03:
        grund = ('Davon kommt etwa 1 cm je Grad aus der falschen Neigung; der Rest wäre ein fester Versatz, '
                 if neigung_falsch else 'Das spricht für einen festen Versatz, ')
        texte.append(f'Die Entfernung ist überall um etwa {de(abs(mittel) * 100, 0)} cm '
                     f'{"zu groß" if mittel > 0 else "zu klein"}. {grund}'
                     'etwa die Lage der Gehäusefront (--front-x) oder der Kamera.')
    seite = a['mittel_abstand_marken']
    if seite is not None and abs(seite) >= 0.03:
        texte.append(f'Die Tassen liegen im Mittel {de(abs(seite) * 100, 0)} cm '
                     f'{"zu weit auseinander" if seite > 0 else "zu eng"} (Marken '
                     f'{de(ABSTAND_MARKEN_M * 100, 0)} cm). Marken auf dem Tisch nachmessen; sonst spricht '
                     'das für einen Fehler im Bildwinkel der Kamera.')
    return texte


def bericht(abstaende: Sequence[Optional[float]], messungen: Sequence[Messung],
            ungefaehr: Sequence[float] = (), front_x: float = FRONT_X_M,
            abstand_marken: float = ABSTAND_MARKEN_M) -> str:
    a = auswerten(abstaende, messungen, front_x, abstand_marken)
    je = {(m.platz, m.marke): m for m in messungen}
    zeilen = ['== Ort gegen Maßband (B3)']
    for i, abstand in enumerate(abstaende):
        etwa = f' (etwa {de(ungefaehr[i], 1)} m)' if i < len(ungefaehr) else ''
        p = a['plaetze'][i]
        kopf = f'  Standplatz {i + 1}{etwa}: '
        kopf += ('Maß fehlt' if abstand is None
                 else f'Maßband {de(abstand)} m, Grenze {de(grenze_m(abstand) * 100, 0)} cm')
        if p and p['schraeg_grad'] is not None:
            kopf += f', Amadeus {de(p["schraeg_grad"], 0)}° schräg zur Tischkante'
        zeilen.append(kopf)
        for marke in MARKEN:
            m = je.get((i, marke))
            name = f'    {marke_name(marke):<7}'
            if m is None:
                zeilen.append(f'{name}noch nicht gemessen')
                continue
            text = f'{name}gemessen {de(m.entfernung(front_x))} m von der Gehäusefront'
            if p and marke in p['abstaende']:
                text += f', {de(p["abstaende"][marke] * 100, 1)} cm zur Mitte'
            if p and marke in p['marken']:
                w = p['marken'][marke]
                text += f'; Abweichung {de(w["abweichung"] * 100, 1)} cm, in Grenze {"ja" if w["ok"] else "NEIN"}'
            zeilen.append(text)
    if a['mittel_entfernung'] is not None:
        e = a['mittel_entfernung']
        zeilen.append(f'  Entfernung im Mittel {de(abs(e) * 100, 1)} cm {"zu groß" if e >= 0 else "zu klein"}; '
                      f'größte Abweichung {de(a["groesste"] * 100, 1)} cm')
    if messungen:
        zeilen.append('  Höhe der Tasse über dem Boden je Standplatz: '
                      + ', '.join(f'{i + 1}: {de(z + BASE_LINK_HOEHE_M)} m'
                                  for i, z in enumerate(hoehen_je_platz(abstaende, messungen)) if z is not None))
    if a['b3'] is None:
        zeilen.append(f'  B3: offen, {a["gemessen"]} von {a["noetig"]} Tassen gemessen '
                      f'({a["in_grenze"]} von {a["bewertet"]} bewerteten in der Grenze)')
    else:
        zeilen.append(f'  B3 erfüllt: {"ja" if a["b3"] else "NEIN"} '
                      f'({a["in_grenze"]} von {a["noetig"]} Tassen in der Grenze)')
    zeilen += ['  Hinweis: ' + t for t in hinweise(a)]
    zeilen.append('  Nicht geprüft: ein fester seitlicher Drehfehler der Kamera (sieht aus wie schräges Hinstellen).')
    return '\n'.join(zeilen)


# ---------------------------------------------------------------- Ablage

@dataclass
class Ablage:
    ungefaehr: Tuple[float, ...]
    abstaende: List[Optional[float]]
    messungen: List[Messung]
    front_x: float = FRONT_X_M
    abstand_marken: float = ABSTAND_MARKEN_M


def speichern(pfad: Path, ablage: Ablage) -> None:
    """Nur Zahlen, ganz oder gar nicht."""
    daten = {'schema_version': SCHEMA, 'front_x': ablage.front_x, 'abstand_marken': ablage.abstand_marken,
             'plaetze': [{'ungefaehr': u, 'abstand': a} for u, a in zip(ablage.ungefaehr, ablage.abstaende)],
             'messungen': [m.als_daten() for m in ablage.messungen]}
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


def laden(pfad: Path) -> Ablage:
    daten = json.loads(pfad.read_text(encoding='utf-8'))
    if daten.get('schema_version') != SCHEMA:
        raise ValueError(f'Format {daten.get("schema_version")!r} statt {SCHEMA}')
    plaetze = daten['plaetze']
    return Ablage(ungefaehr=tuple(float(p['ungefaehr']) for p in plaetze),
                  abstaende=[None if p['abstand'] is None else float(p['abstand']) for p in plaetze],
                  messungen=[messung_lesen(m) for m in daten['messungen']],
                  front_x=float(daten.get('front_x', FRONT_X_M)),
                  abstand_marken=float(daten.get('abstand_marken', ABSTAND_MARKEN_M)))

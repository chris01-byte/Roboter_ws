"""Angelernte Durchfahrt (KONZEPT 10.37, ENTWURF_DURCHFAHRT.md). Regel ohne ROS.

Der Mensch fährt eine schwierige Stelle einmal mit der Fernbedienung vor.
Der gefahrene Weg gehört zur gespeicherten Karte (eine Datei je Karte, wie
die Haltepunkte). In der Fahrt fährt Amadeus zuerst zum Anfang des Wegs
(dort ist Platz zum Drehen), dreht in die Blickrichtung und folgt dann genau
diesem Weg bis zu seinem Ende; danach plant wieder der Planer. Das Wissen
über die Wohnung steht so in den Daten der Wohnung, nicht im Code (10.14).

Diese Regel bereitet einen aufgenommenen Weg auf (Stillstand weg, gleicher
Abstand, geglättet), prüft ihn und ordnet ihn einer Engstelle des geplanten
Wegs zu. Sie sendet keinen Fahrbefehl und ändert keine Schutzprüfung: Regler,
Fahrtor und Kollisionsmonitor prüfen die Fahrt wie jede andere (Stufe D-1).
"""
import json
import math
import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from robot_navigation import einparken, haltepunkt, laserbild
from robot_navigation.haltepunkt import AblageFehler
from robot_navigation.tuerweg import Gitter

Punkt = Tuple[float, float]
Lage = Tuple[float, float, float]

# Aufbereiten: Lagen näher als STILL_M an der vorigen sind Stillstand (auch Drehen
# auf der Stelle) und fallen weg; danach Wegpunkte alle ABSTAND_M, gemittelt über
# GLAETTEN_M Bogenlänge (die Hand zittert; der Regler soll einer ruhigen Linie folgen).
STILL_M = 0.005
ABSTAND_M = 0.025
GLAETTEN_M = 0.15
# Länge: kürzer als der Vorausblick des Reglers plus eine Roboterlänge lohnt nicht;
# länger ist kein Stück vor und hinter einer Tür mehr.
LAENGE_MIN_M = 0.60
LAENGE_MAX_M = 6.0
# Nur vorwärts: Höchstens dieser Anteil der gefahrenen Strecke darf gegen die
# Blickrichtung laufen (kurzes Zurückrollen beim Anhalten).
RUECKWAERTS_ANTEIL_MAX = 0.02
# Engste Kurve, der der Regler der Durchfahrt (Vorausblick 0,20 m) noch folgt;
# gemessen über KRUEMMUNG_FENSTER_M.
RADIUS_MIN_M = 0.25
KRUEMMUNG_FENSTER_M = 0.10
# Am Ende plant wieder der Planer (Kreis 0,28 m): so viel Platz muss dort sein.
ENDE_PLATZ_M = 0.33
# Zuordnung zur Engstelle des geplanten Wegs: Der angelernte Weg führt höchstens so
# weit an ihrer Mitte vorbei, dort höchstens so schräg zur Fahrtrichtung, und die
# Mitte liegt mindestens so weit hinter seinem Anfang und vor seinem Ende.
ZUORDNUNG_QUER_M = 0.15
ZUORDNUNG_WINKEL_GRAD = 30
ZUORDNUNG_RAND_M = 0.20
# Noch auf dem angelernten Weg: höchstens so weit daneben; ab ENDE_M vor seinem Ende
# gilt er als gefahren. Der Weg für den Regler beginnt ZURUECK_M hinter Amadeus
# (immer dieselbe Linie, gleich wo er gerade steht).
UNTERWEGS_RAND_M = 0.30
ENDE_M = 0.05
ZURUECK_M = 0.10
# Steht Amadeus schon so weit auf dem Weg, beginnt die Fahrt nicht mehr am Anfang.
DAHINTER_M = 0.10

# Vorschau des Schutzes (Stufe D-2b, KONZEPT 2.42): Aus Weg und Laserbild lässt sich
# vorhersagen, wo der heutige Schutz Amadeus auf diesem Weg anhielte. Kollisionsmonitor:
# eine Wand im Haltebereich vorn (von der Kontur bis einparken.HALTEBEREICH_ECKE_M, wie
# kollisionsmonitor_raumfahrt.yaml). Regler: eine Wand näher an der Kontur als ihr
# Polster plus ein Feld der lokalen Kostenkarte (0,025 m, nav2_raumfahrt.yaml). Das
# Laserbild hat einen Punkt je 2 cm; ab VORSCHAU_PUNKTE_MIN Punkten zählt es.
VORSCHAU_REGLER_M = haltepunkt.POLSTER_M + 0.025
VORSCHAU_PUNKTE_MIN = 2

SCHEMA = 'amadeus_durchfahrten 1'
ORDNER_VORGABE = '~/.local/share/amadeus/durchfahrten'
ANZAHL_MAX = 32
LAGEN_MAX = 4000
DATEI_MAX_BYTES = 16 * 1024 * 1024

GUT = 'gut'
ZU_KURZ = 'zu kurz'
ZU_LANG = 'zu lang'
RUECKWAERTS = 'nicht nur vorwärts'
KURVE = 'Kurve zu eng'
STREIFT = 'streift'
ANFANG_ENG = 'Anfang ohne Platz zum Drehen'
ENDE_ENG = 'Ende ohne Platz'


def _bogen(punkte: np.ndarray) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(punkte[:, 0]),
                                                     np.diff(punkte[:, 1])))])


def _abtasten(punkte: np.ndarray, schritt: float) -> np.ndarray:
    """Punkte im festen Abstand entlang des Wegs; Anfang und Ende bleiben."""
    s = _bogen(punkte)
    n = max(1, int(round(s[-1] / schritt)))
    ziel = np.linspace(0.0, s[-1], n + 1)
    return np.column_stack([np.interp(ziel, s, punkte[:, 0]), np.interp(ziel, s, punkte[:, 1])])


def rueckwaerts_anteil(lagen: Sequence[Sequence[float]]) -> float:
    """Anteil der gefahrenen Strecke, der gegen die Blickrichtung lief (0..1)."""
    gesamt = zurueck = 0.0
    for a, b in zip(lagen, lagen[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        weit = math.hypot(dx, dy)
        if weit < STILL_M:
            continue
        gesamt += weit
        if dx * math.cos(a[2]) + dy * math.sin(a[2]) < 0.0:
            zurueck += weit
    return zurueck / gesamt if gesamt > 0.0 else 0.0


def aufbereiten(lagen: Sequence[Sequence[float]]) -> List[Lage]:
    """Aus den aufgenommenen Lagen (x, y, gier) der Weg für die Fahrt: ohne Stillstand,
    alle ABSTAND_M ein Punkt, über GLAETTEN_M gemittelt (Anfang und Ende bleiben), der
    Blick längs des Wegs. Leer, wenn nichts gefahren wurde."""
    roh = [(float(lagen[0][0]), float(lagen[0][1]))] if len(lagen) else []
    for lg in lagen[1:]:
        if math.hypot(lg[0] - roh[-1][0], lg[1] - roh[-1][1]) >= STILL_M:
            roh.append((float(lg[0]), float(lg[1])))
    if len(roh) < 2:
        return []
    p = _abtasten(np.asarray(roh), ABSTAND_M)
    halb = int(round(GLAETTEN_M / ABSTAND_M / 2))
    if halb >= 1 and len(p) > 2 * halb + 1:
        # an beiden Enden gespiegelt fortgesetzt: Anfang, Ende und ihre Richtung bleiben
        vorn = 2 * p[0] - p[halb:0:-1]
        hinten = 2 * p[-1] - p[-2:-halb - 2:-1]
        lang = np.vstack([vorn, p, hinten])
        kern = np.ones(2 * halb + 1) / (2 * halb + 1)
        p = np.column_stack([np.convolve(lang[:, 0], kern, mode='valid'),
                             np.convolve(lang[:, 1], kern, mode='valid')])
        p = _abtasten(p, ABSTAND_M)
    d = np.gradient(p, axis=0)
    gier = np.arctan2(d[:, 1], d[:, 0])
    return [(float(x), float(y), float(g)) for (x, y), g in zip(p, gier)]


def laenge_m(weg: Sequence[Lage]) -> float:
    return float(_bogen(np.asarray(weg)[:, :2])[-1]) if len(weg) >= 2 else 0.0


def radius_min_m(weg: Sequence[Lage]) -> float:
    """Engster Kurvenradius des Wegs (m), gemessen über KRUEMMUNG_FENSTER_M; gerade: inf."""
    n = max(1, int(round(KRUEMMUNG_FENSTER_M / ABSTAND_M)))
    if len(weg) <= n:
        return math.inf
    g = np.unwrap(np.asarray([lg[2] for lg in weg]))
    dreh = np.abs(g[n:] - g[:-n]).max()
    return math.inf if dreh < 1e-9 else n * ABSTAND_M / float(dreh)


def _kontur_belegt(gitter: Gitter, weg: Sequence[Lage], rand: float) -> Optional[int]:
    """Nummer der ersten Lage, an der die Kontur (um rand vergrößert) ein belegtes Feld
    berührt (auch: unbekannt, außerhalb); None, wenn keine. Abtastung im halben Raster."""
    if not len(weg):
        return None
    x, y = haltepunkt._rechteck(haltepunkt.KONTUR_VORN_M + rand, haltepunkt.KONTUR_HINTEN_M + rand,
                                haltepunkt.KONTUR_HALB_M + rand, gitter.aufl / 2)
    x, y = x.ravel()[None, :], y.ravel()[None, :]
    w = np.asarray(weg)
    c, s = np.cos(w[:, 2])[:, None], np.sin(w[:, 2])[:, None]
    belegt = gitter.belegt_bei(w[:, 0][:, None] + c * x - s * y,
                               w[:, 1][:, None] + s * x + c * y).any(axis=1)
    return int(np.argmax(belegt)) if bool(belegt.any()) else None


def engste_stelle(karte: Gitter, weg: Sequence[Lage]) -> Tuple[float, float]:
    """(kleinster Abstand der Kontur zur gespeicherten Karte in m, Lage dieser Stelle auf
    dem Weg in m). Der Abstand zählt bis zum Rand des belegten Felds; berührt: 0."""
    xs, ys = haltepunkt._rechteck(haltepunkt.KONTUR_VORN_M, haltepunkt.KONTUR_HINTEN_M,
                                  haltepunkt.KONTUR_HALB_M, karte.aufl / 2)
    rand = (xs == xs.min()) | (xs == xs.max()) | (ys == ys.min()) | (ys == ys.max())
    x, y = xs[rand][None, :], ys[rand][None, :]
    w = np.asarray(weg)
    c, s = np.cos(w[:, 2])[:, None], np.sin(w[:, 2])[:, None]
    abstand = karte.abstand_zu_belegt(w[:, 0][:, None] + c * x - s * y,
                                      w[:, 1][:, None] + s * x + c * y).min(axis=1)
    k = int(np.argmin(abstand))
    return max(0.0, float(abstand[k]) - karte.aufl / 2), k * ABSTAND_M


def weg_frei(karte: Gitter, neu: Optional[Gitter], weg: Sequence[Lage]) -> bool:
    """Berührt die Kontur auf dem Weg weder die gespeicherte Karte noch (mit dem Polster
    des Reglers) ein neues Hindernis?"""
    if _kontur_belegt(karte, weg, 0.0) is not None:
        return False
    return neu is None or _kontur_belegt(neu, weg, haltepunkt.POLSTER_M) is None


def schutz_vorschau(weg: Sequence[Lage], bild) -> Dict:
    """Wo hielte der heutige Schutz Amadeus auf dem angelernten Weg an? bild: Laserbild
    der Durchfahrt (laserbild.Bild).

    Rückgabe: monitor_bei_m und regler_bei_m (Lage der ersten Stelle auf dem Weg, oder
    None), monitor_m und regler_m (so lang ist der Weg betroffen), engste_m (kleinster
    Abstand der Kontur zu einer Wand des Laserbilds) und hinweis (ein Satz für den
    Menschen, leer, wenn nichts zu erwarten ist)."""
    w = np.asarray(weg, dtype=float).reshape(-1, 3)
    p = bild.punkte
    c, s = np.cos(w[:, 2])[:, None], np.sin(w[:, 2])[:, None]
    dx = p[None, :, 0] - w[:, 0][:, None]
    dy = p[None, :, 1] - w[:, 1][:, None]
    vor = c * dx + s * dy
    quer = np.abs(-s * dx + c * dy)
    vorn, halb_halt = einparken.HALTEBEREICH_ECKE_M
    im_halt = ((vor > haltepunkt.KONTUR_VORN_M) & (vor <= vorn) & (quer <= halb_halt))
    aussen_x = np.maximum(np.maximum(vor - haltepunkt.KONTUR_VORN_M,
                                     -haltepunkt.KONTUR_HINTEN_M - vor), 0.0)
    aussen_y = np.maximum(quer - haltepunkt.KONTUR_HALB_M, 0.0)
    abstand = np.hypot(aussen_x, aussen_y)
    monitor = im_halt.sum(axis=1) >= VORSCHAU_PUNKTE_MIN
    regler = (abstand <= VORSCHAU_REGLER_M).sum(axis=1) >= VORSCHAU_PUNKTE_MIN

    def erste(maske):
        return round(float(np.argmax(maske)) * ABSTAND_M, 2) if bool(maske.any()) else None

    aus = {'monitor_bei_m': erste(monitor), 'monitor_m': round(float(monitor.sum()) * ABSTAND_M, 2),
           'regler_bei_m': erste(regler), 'regler_m': round(float(regler.sum()) * ABSTAND_M, 2),
           'engste_m': round(float(abstand.min()), 3), 'hinweis': ''}
    teile = []
    if aus['monitor_bei_m'] is not None:
        teile.append(f'Nach {_komma(aus["monitor_bei_m"], 1)} m liegt eine Wand im Haltebereich '
                     'vor Amadeus (er fährt dort auf sie zu oder biegt dicht an ihr ein); der '
                     'Kollisionsmonitor hielte an.')
    if aus['regler_bei_m'] is not None:
        teile.append(f'Nach {_komma(aus["regler_bei_m"], 1)} m ist eine Wand nur '
                     f'{_komma(aus["engste_m"] * 100, 0)} cm neben Amadeus; der Regler hielte '
                     'an.')
    if teile:
        aus['hinweis'] = (' '.join(teile) + ' Besser: im Freien einbiegen und gerade und '
                          'mittig durch die enge Stelle fahren.')
    return aus


def pruefen(karte: Gitter, durchfahrt: Dict) -> Dict:
    """Urteil über eine aufbereitete Durchfahrt (mit ``weg`` und ``rueckwaerts``).

    Rückgabe: urteil (GUT oder der Grund), grund (ein Satz für den Menschen, ohne
    Koordinaten) und die Zahlen dazu: laenge_m, radius_min_m, engste_m und
    engste_bei_m (Abstand der Kontur zur Karte und wo), anfang_platz_m, ende_platz_m;
    mit Laserbild und Urteil GUT dazu schutz (``schutz_vorschau``).
    """
    weg = durchfahrt.get('weg') or []
    lang = laenge_m(weg)
    aus: Dict = {'urteil': ZU_KURZ, 'grund': '', 'laenge_m': round(lang, 2)}
    if lang < LAENGE_MIN_M:
        aus['grund'] = (f'Der Weg ist nur {_komma(lang)} m lang; mindestens '
                        f'{_komma(LAENGE_MIN_M)} m: vor der Stelle beginnen und dahinter enden.')
        return aus
    if lang > LAENGE_MAX_M:
        aus.update(urteil=ZU_LANG, grund=f'Der Weg ist {_komma(lang)} m lang; höchstens '
                   f'{_komma(LAENGE_MAX_M, 1)} m: nur das Stück vor und hinter der Stelle.')
        return aus
    if float(durchfahrt.get('rueckwaerts', 0.0)) > RUECKWAERTS_ANTEIL_MAX:
        aus.update(urteil=RUECKWAERTS, grund='Ein Stück wurde rückwärts gefahren. Amadeus '
                   'wiederholt nur Wege, die vorwärts gefahren wurden: noch einmal aufnehmen.')
        return aus
    radius = radius_min_m(weg)
    aus['radius_min_m'] = None if math.isinf(radius) else round(radius, 2)
    if radius < RADIUS_MIN_M:
        aus.update(urteil=KURVE, grund=f'Die engste Kurve hat {_komma(radius)} m Radius '
                   f'(oder es wurde auf der Stelle gedreht); Amadeus folgt ab '
                   f'{_komma(RADIUS_MIN_M)} m: in einem weiteren Bogen fahren.')
        return aus
    eng, wo = engste_stelle(karte, weg)
    aus.update(engste_m=round(eng, 3), engste_bei_m=round(wo, 2))
    if _kontur_belegt(karte, weg, 0.0) is not None:
        aus.update(urteil=STREIFT, grund='Auf der gespeicherten Karte berührt Amadeus auf '
                   'diesem Weg eine Wand. Die Karte passt dort nicht zur Fahrt: noch einmal '
                   'aufnehmen oder die Stelle neu kartieren.')
        return aus
    anfang = einparken.platz_bei(karte, karte, weg[0][:2])
    ende = einparken.platz_bei(karte, karte, weg[-1][:2])
    aus.update(anfang_platz_m=round(anfang, 2), ende_platz_m=round(ende, 2))
    if anfang < einparken.DREH_RADIUS_M:
        aus.update(urteil=ANFANG_ENG, grund=f'Am Anfang sind rundum {_komma(anfang)} m frei; '
                   f'zum Drehen braucht Amadeus {_komma(einparken.DREH_RADIUS_M)} m: die '
                   'Aufnahme weiter vorn beginnen, wo mehr Platz ist.')
        return aus
    if ende < ENDE_PLATZ_M:
        aus.update(urteil=ENDE_ENG, grund=f'Am Ende sind rundum {_komma(ende)} m frei; für '
                   f'die Weiterfahrt braucht Amadeus {_komma(ENDE_PLATZ_M)} m: die Aufnahme '
                   'weiter hinten beenden.')
        return aus
    aus.update(urteil=GUT, grund=f'{_komma(lang)} m, engste Stelle {_komma(eng * 100, 0)} cm '
               f'zur Wand (laut Karte), engste Kurve '
               + ('gerade' if math.isinf(radius) else f'{_komma(radius)} m') + '.')
    if durchfahrt.get('bild') is not None:
        # das Urteil bleibt gut; die Vorschau sagt, ob der heutige Schutz mitspielt
        aus['schutz'] = schutz_vorschau(weg, durchfahrt['bild'])
    return aus


def _naechster(punkt: Punkt, weg: Sequence[Lage]) -> Tuple[int, float]:
    w = np.asarray(weg)
    d = np.hypot(w[:, 0] - punkt[0], w[:, 1] - punkt[1])
    k = int(np.argmin(d))
    return k, float(d[k])


def zuordnen(durchfahrten: Sequence[Dict], stelle: Dict) -> Optional[Dict]:
    """Die Durchfahrt, die durch diese Engstelle führt (Mitte, Achse in Fahrtrichtung):
    höchstens ZUORDNUNG_QUER_M an der Mitte vorbei, dort höchstens
    ZUORDNUNG_WINKEL_GRAD schräg zur Fahrtrichtung, die Mitte mindestens
    ZUORDNUNG_RAND_M hinter dem Anfang und vor dem Ende. Mehrere: die nächste."""
    ax, ay = stelle['achse']
    grenze = math.cos(math.radians(ZUORDNUNG_WINKEL_GRAD))
    rand = int(round(ZUORDNUNG_RAND_M / ABSTAND_M))
    beste, beste_wert = None, None
    for df in durchfahrten:
        weg = df.get('weg') or []
        if len(weg) < 2 * rand + 1:
            continue
        k, weit = _naechster(stelle['mitte'], weg)
        if weit > ZUORDNUNG_QUER_M or k < rand or k > len(weg) - 1 - rand:
            continue
        if math.cos(weg[k][2]) * ax + math.sin(weg[k][2]) * ay < grenze:
            continue
        if beste_wert is None or weit < beste_wert:
            beste, beste_wert = df, weit
    return beste


def noch_unterwegs(punkt: Punkt, weg: Sequence[Lage]) -> Optional[int]:
    """Nummer des nächsten Wegpunkts, wenn Amadeus auf dem angelernten Weg ist (höchstens
    UNTERWEGS_RAND_M daneben, noch nicht ENDE_M vor dem Ende); sonst None."""
    if len(weg) < 2:
        return None
    k, weit = _naechster(punkt, weg)
    if weit > UNTERWEGS_RAND_M or k >= len(weg) - 1 - int(round(ENDE_M / ABSTAND_M)):
        return None
    return k


def rest_ab(punkt: Punkt, weg: Sequence[Lage]) -> List[Lage]:
    """Der angelernte Weg ab ZURUECK_M hinter der Stelle, an der Amadeus steht: immer
    dieselbe Linie, der Regler sucht seinen Platz darauf selbst."""
    k, _weit = _naechster(punkt, weg)
    return list(weg[max(0, k - int(round(ZURUECK_M / ABSTAND_M))):])


def etappe(karte: Gitter, neu: Optional[Gitter], durchfahrt: Dict, stelle: Dict,
           start: Punkt) -> Tuple[Optional[Dict], str]:
    """Etappe zum Anfang der Durchfahrt durch diese Engstelle -> (park, '') oder
    (None, Grund).

    park wie beim Einparken (Parkpunkt = Anfang, Achse = Blick am Anfang, Mitte, Breite,
    Punkt dahinter = Ende des angelernten Wegs), dazu der Weg (``weg``) und die Kennung
    (``durchfahrt``)."""
    weg = durchfahrt.get('weg') or []
    k = noch_unterwegs(start, weg)
    if k is not None and k * ABSTAND_M > DAHINTER_M:
        return None, 'Start in der Durchfahrt'
    urteil = pruefen(karte, durchfahrt)
    if urteil['urteil'] != GUT:
        return None, f'Durchfahrt {urteil["urteil"]}'
    if neu is not None and _kontur_belegt(neu, weg, haltepunkt.POLSTER_M) is not None:
        return None, 'neues Hindernis in der Durchfahrt'
    x, y, gier = weg[0]
    return {'park': (x, y), 'achse': (math.cos(gier), math.sin(gier)),
            'mitte': tuple(stelle['mitte']), 'breite': float(stelle['breite']),
            'hinter': (weg[-1][0], weg[-1][1]), 'weg': list(weg),
            'durchfahrt': str(durchfahrt.get('id', '')), 'einfahrt': None,
            'bild': durchfahrt.get('bild')}, ''


# --- Ablage -------------------------------------------------------------------------

def vorbereiten(eintrag: Dict) -> Dict:
    """Geprüfter Eintrag mit dem aufbereiteten Weg (``weg``) und dem Anteil rückwärts."""
    aus = eintrag_pruefen(eintrag)
    aus['weg'] = aufbereiten(aus['lagen'])
    aus['rueckwaerts'] = rueckwaerts_anteil(aus['lagen'])
    # Laserbild vom Anlernen (Stufe D-2): fehlt es oder ist es zu dünn, fährt Amadeus
    # nach der Lokalisierung allein (wie Stufe D-1)
    punkte = aus.get('laserbild') or []
    aus['bild'] = (laserbild.Bild(punkte) if len(punkte) >= laserbild.BILD_PUNKTE_MIN
                   else None)
    return aus


def eintrag_pruefen(eintrag) -> Dict:
    """Eine Durchfahrt: id und name wie beim Haltepunkt, lagen als Liste aus [x, y, gier]
    (endlich, gier -π bis π, höchstens LAGEN_MAX), dazu wahlweise laserbild als Liste aus
    [x, y] (was der Laser beim Anlernen sah, im Rahmen des Wegs). Rückgabe nur mit diesen
    Schlüsseln."""
    if not isinstance(eintrag, dict):
        raise AblageFehler('Durchfahrt ist kein Objekt')
    kennung = eintrag.get('id')
    if not isinstance(kennung, str) or not haltepunkt.KENNUNG.fullmatch(kennung):
        raise AblageFehler('Durchfahrt: id fehlt oder ist ungültig')
    name = eintrag.get('name', '')
    if not isinstance(name, str) or len(name) > haltepunkt.NAME_MAX:
        raise AblageFehler(f'Durchfahrt {kennung}: name ungültig')
    lagen = eintrag.get('lagen')
    if not isinstance(lagen, list) or not 2 <= len(lagen) <= LAGEN_MAX:
        raise AblageFehler(f'Durchfahrt {kennung}: lagen fehlen (2 bis {LAGEN_MAX})')
    aus = []
    for lg in lagen:
        if (not isinstance(lg, (list, tuple)) or len(lg) != 3
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in lg)
                or abs(lg[2]) > math.pi + haltepunkt.GIER_RUNDUNG_RAD):
            raise AblageFehler(f'Durchfahrt {kennung}: Lage ist nicht [x, y, gier]')
        aus.append([float(lg[0]), float(lg[1]), haltepunkt.winkel(float(lg[2]))])
    geprueft = {'id': kennung, 'name': name, 'lagen': aus}
    bild = eintrag.get('laserbild')
    if bild is not None:
        if (not isinstance(bild, list) or len(bild) > laserbild.BILD_PUNKTE_MAX
                or any(not isinstance(p, (list, tuple)) or len(p) != 2
                       or any(isinstance(v, bool) or not isinstance(v, (int, float))
                              or not math.isfinite(v) for v in p) for p in bild)):
            raise AblageFehler(f'Durchfahrt {kennung}: laserbild ist keine Liste aus [x, y] '
                               f'(höchstens {laserbild.BILD_PUNKTE_MAX})')
        geprueft['laserbild'] = [[float(p[0]), float(p[1])] for p in bild]
    return geprueft


def laden(pfad, fingerabdruck: str) -> List[Dict]:
    """Durchfahrten aus der Datei, aufbereitet; keine Datei: leere Liste. Gehört die Datei
    zu einer anderen Karte oder passt das Format nicht: AblageFehler."""
    pfad = Path(pfad)
    if not pfad.exists():
        return []
    if pfad.is_symlink() or not pfad.is_file() or pfad.stat().st_size > DATEI_MAX_BYTES:
        raise AblageFehler('Datei der Durchfahrten ist keine einfache Datei oder zu groß')
    try:
        daten = json.loads(pfad.read_text(encoding='utf-8'))
    except (OSError, ValueError) as fehler:
        raise AblageFehler(f'Datei der Durchfahrten nicht lesbar: {fehler}') from fehler
    if not isinstance(daten, dict) or daten.get('schema') != SCHEMA:
        raise AblageFehler(f'Datei der Durchfahrten: Schema {SCHEMA!r} erwartet')
    if daten.get('fingerabdruck') != fingerabdruck:
        raise AblageFehler('Datei der Durchfahrten gehört zu einer anderen Karte')
    liste = daten.get('durchfahrten')
    if not isinstance(liste, list) or len(liste) > ANZAHL_MAX:
        raise AblageFehler(f'Datei der Durchfahrten: Liste mit höchstens {ANZAHL_MAX} erwartet')
    aus = [vorbereiten(e) for e in liste]
    if len({e['id'] for e in aus}) != len(aus):
        raise AblageFehler('Datei der Durchfahrten: id doppelt')
    return aus


def speichern(pfad, fingerabdruck: str, durchfahrten: Sequence[Dict]) -> None:
    """Schreibt die Durchfahrten (geprüft, nur id, name, lagen) atomar."""
    if not isinstance(fingerabdruck, str) or not haltepunkt.FINGERABDRUCK.fullmatch(fingerabdruck):
        raise AblageFehler('Fingerabdruck der Karte ungültig')
    liste = [eintrag_pruefen(e) for e in durchfahrten]
    if len(liste) > ANZAHL_MAX or len({e['id'] for e in liste}) != len(liste):
        raise AblageFehler(f'höchstens {ANZAHL_MAX} Durchfahrten, jede id einmal')
    for e in liste:
        e['lagen'] = [[round(x, 3), round(y, 3), round(g, 4)] for x, y, g in e['lagen']]
        if 'laserbild' in e:
            e['laserbild'] = [[round(x, 3), round(y, 3)] for x, y in e['laserbild']]
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = pfad.with_name(pfad.name + '.neu')
    neu.write_text(json.dumps({'schema': SCHEMA, 'fingerabdruck': fingerabdruck,
                               'durchfahrten': liste}, ensure_ascii=False),
                   encoding='utf-8')
    os.replace(neu, pfad)


def datei_fuer(ordner, fingerabdruck: str) -> Path:
    """Pfad der Datei für die Karte mit diesem Fingerabdruck."""
    return haltepunkt.datei_fuer(ordner, fingerabdruck)


def _komma(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')

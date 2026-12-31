#!/usr/bin/env python3
"""Familie G4 „Flurwohnung“: erfundene Grundrisse mit Streuung (KONZEPT 10.25).

Die Karte der echten Wohnung bleibt zu Hause (KONZEPT 10.25, Entscheidung vom
14.12.2026). Geprüft wird die Software stattdessen an erfundenen Wohnungen, die
die Arten schwieriger Stellen enthalten, wie sie in vielen Wohnungen vorkommen.
Jede Art kommt mit Streuung vor (Breiten, Lagen, Seiten, Wanddicken); kein Maß
stammt aus der echten Wohnung, jedes aus einer allgemeinen Spanne (KONZEPT 10.14):

- **enge Tür im Bogen:** Zimmer seitlich am Flur, Tür nahe am Flurende oder
  bündig in der Ecke; Amadeus biegt aus dem Flur hinein oder heraus;
- **Tür am Flurende:** gerade Anfahrt, Tür mittig oder seitlich versetzt;
- **Garderobe im Flur:** Schrank an einer Flurwand verengt den Flur auf einer
  Länge;
- **Durchgang zwischen Möbeln:** im Zimmer NordA quer stehende Möbel (Schrank
  und Bett), das Fahrziel liegt dahinter.

Aufbau (x längs des Flurs, Flur [0, L] × [0, B]):

    NordA [0, a]          | NordB [a+t, L]
    West | Flur [0, L] × [0, B]              | Ost
    SuedA [0, b]          | SuedB [b+t, L]

Nachbarräume liegen genau eine Wanddicke t auseinander; verbunden sind sie nur
durch Türen (Prüfungen in test_raumfahrt_familie.py, wie für G1 und G2).

Aufruf (ohne ROS):
    python3 tools/simulation/raumfahrt_familie.py --schreiben   # Manifeste schreiben
    python3 tools/simulation/raumfahrt_familie.py --pruefen     # 1, wenn nicht aktuell
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import raumfahrt_sim as rs  # noqa: E402

ORDNER = HIER / 'raumfahrt_grundrisse'
RASTER_M = 0.03                 # Kartenraster der Simulation (welt.aufloesung_m)

# --- Allgemeine Spannen (jede Wohnung, nicht diese; KONZEPT 10.14, 10.25) ---------
# Innenwände: Trockenbau etwa 10 cm, Mauerwerk 11,5 bis 24 cm (auf das 3-cm-Raster)
WAENDE_M = (0.09, 0.12, 0.18, 0.24)
# Flure in Wohnungen: meist etwa 0,95 bis 1,25 m breit
FLUR_BREITEN_M = tuple(round(0.96 + 0.03 * i, 2) for i in range(11))        # 0,96 … 1,26
FLUR_LAENGEN_M = tuple(round(4.2 + 0.06 * i, 2) for i in range(31))         # 4,20 … 6,00
# Lichte Breite üblicher Innentüren: schmale um 0,66 bis 0,72 m, breitere um 0,78 bis
# 0,87 m (Rahmen der Simulation 0,66 bis 0,90 m, wie G1 und G2)
TUEREN_SCHMAL_M = (0.66, 0.69, 0.72)
TUEREN_BREIT_M = (0.78, 0.81, 0.87)
# Abstand der Tür im Bogen zur Stirnwand des Flurs: bündig in der Ecke bis knapp 0,5 m
TUER_ZUM_ENDE_M = (0.0, 0.12, 0.24, 0.45)
# Garderobe oder Schuhschrank im Flur: 0,24 bis 0,36 m tief, 0,9 bis 1,5 m lang; daneben
# bleiben mindestens 0,72 m (sonst wäre der Flur auch für den Planer zu)
GARDEROBE_TIEFEN_M = (0.24, 0.30, 0.36)
GARDEROBE_LAENGEN_M = (0.9, 1.2, 1.5)
FLUR_NEBEN_GARDEROBE_MIN_M = 0.72
# Gang zwischen Möbeln (Schrank, Bett): 0,66 bis 0,84 m. Engere Gänge (das Schlafzimmer
# mit 0,60 m) bleiben nach KONZEPT 10.24 außen vor
MOEBELGANG_M = (0.66, 0.72, 0.78, 0.84)
MOEBELGANG_TIEFEN_M = (0.6, 0.9)          # Schrank bzw. Bett quer
# Freiraum der Fahrziele: Produktregel 0,50 m (raumfahrt_pruefen.FREIRAUM_M) plus Spiel
ZIEL_FREIRAUM_M = 0.56

# Saaten der Familie (fest; die Tests prüfen jede Wohnung wie G1 und G2)
SAATEN = (1, 2, 3, 4)
ZIEL_FAHRTEN = (
    # (Start, Ziel, Art der letzten Tür) – jede Tür liegt auf mindestens einer Fahrt
    ('West', 'NordB', 'enge Tür im Bogen nahe am Flurende'),
    ('NordB', 'SuedA', 'heraus im Bogen, hinein im Bogen'),
    ('SuedA', 'Ost', 'Tür am Flurende, gerade Anfahrt'),
    ('Ost', 'NordA', 'im Bogen hinein, dann Gang zwischen Möbeln'),
    ('NordA', 'West', 'durch den Möbelgang heraus, an der Garderobe vorbei'),
    ('West', 'SuedB', 'Tür im Bogen am Flurende (Süden)'),
)


def _r(v):
    return round(float(v), 3)


def _auf_raster(v):
    return round(round(float(v) / RASTER_M) * RASTER_M, 2)


def viertel(werte):
    """Die Spanne in vier aufeinanderfolgende Teile (bei vier Werten je einer)."""
    n = len(werte)
    return [werte[(k * n) // 4:((k + 1) * n) // 4] for k in range(4)]


def _schicht(werte, saat, versatz):
    """Geschichtete Wahl: Über vier Saaten kommt jedes Viertel der Spanne einmal vor."""
    teil = viertel(werte)[(saat - 1 + versatz) % 4]
    return teil[(saat * 7 + versatz) % len(teil)]


def parameter(saat: int) -> dict:
    """Maße einer Wohnung aus den Spannen (fest je Saat). Wanddicke, Flurbreite, Abstand
    der Türen im Bogen zur Stirnwand und Möbelgang sind über die Saaten geschichtet (jedes
    Viertel der Spanne kommt vor), der Rest ist zufällig."""
    z = random.Random(1000 + saat)
    t = _schicht(WAENDE_M, saat, 0)
    breite = _schicht(FLUR_BREITEN_M, saat, 2)
    laenge = z.choice(FLUR_LAENGEN_M)
    schmal = list(TUEREN_SCHMAL_M)
    z.shuffle(schmal)
    tueren = {
        'NordB': schmal[0], 'SuedA': schmal[1], 'SuedB': schmal[2],
        'NordA': z.choice(TUEREN_SCHMAL_M + TUEREN_BREIT_M),
        'West': z.choice(TUEREN_BREIT_M), 'Ost': z.choice(TUEREN_SCHMAL_M + TUEREN_BREIT_M)}
    tiefen = [d for d in GARDEROBE_TIEFEN_M if breite - d >= FLUR_NEBEN_GARDEROBE_MIN_M - 1e-9]
    return {
        'saat': saat, 'wand_m': t, 'flur_breite_m': breite, 'flur_laenge_m': laenge,
        'tueren_m': tueren,
        'nordb_zum_ende_m': _schicht(TUER_ZUM_ENDE_M, saat, 1),
        'suedb_zum_ende_m': _schicht(TUER_ZUM_ENDE_M, saat, 3),
        'teilung_nord': z.choice((0.42, 0.48, 0.54)),
        'teilung_sued': z.choice((0.46, 0.52, 0.58)),
        # Jedes Zimmer eigene Tiefe (Wohnungen sind nicht regelmäßig; gleich tiefe Zimmer
        # auf einer Flurseite sahen für den Vollscan gleich aus, Befund vor dem ersten Lauf)
        'tiefe_norda_m': z.choice((3.36, 3.48, 3.6)),
        'tiefe_nordb_m': z.choice((2.46, 2.64, 2.88)),
        'tiefe_sueda_m': z.choice((2.82, 3.0, 3.18)),
        'tiefe_suedb_m': z.choice((2.16, 2.34, 2.52)),
        'breite_west_m': z.choice((2.46, 2.64, 2.82)),
        'breite_ost_m': z.choice((2.64, 2.88, 3.12)),
        'west_unten_m': z.choice((0.45, 0.75, 1.05)),
        'west_oben_m': z.choice((1.2, 1.5, 1.8)),
        'ost_unten_m': z.choice((1.35, 1.65, 1.95)),
        'ost_oben_m': z.choice((0.3, 0.6, 0.9)),
        'west_tuer_lage': z.choice(('unten', 'mitte', 'oben')),
        'ost_tuer_lage': z.choice(('unten', 'mitte', 'oben')),
        'garderobe_seite': z.choice(('nord', 'sued')),
        'garderobe_tiefe_m': z.choice(tiefen),
        'garderobe_laenge_m': z.choice(GARDEROBE_LAENGEN_M),
        'garderobe_lage': z.random(),
        'moebelgang_m': _schicht(MOEBELGANG_M, saat, 2),
        'moebelgang_tiefe_m': z.choice(MOEBELGANG_TIEFEN_M),
        'moebelgang_lage': z.random(),
        'moebel_saat': z.randrange(10 ** 6),
    }


def _tuer_in_flurwand(x0, breite, seite, flur_breite, t):
    """Tür in der Nord- oder Südwand des Flurs ab x0 -> [x0, x1, y0, y1]."""
    if seite == 'nord':
        return [_r(x0), _r(x0 + breite), _r(flur_breite), _r(flur_breite + t)]
    return [_r(x0), _r(x0 + breite), _r(-t), 0.0]


def _tuer_in_stirnwand(x_wand0, x_wand1, breite, lage, flur_breite):
    """Tür in einer Stirnwand des Flurs (West oder Ost)."""
    if lage == 'unten':
        y0 = 0.0
    elif lage == 'oben':
        y0 = flur_breite - breite
    else:
        y0 = _auf_raster((flur_breite - breite) / 2)
    return [_r(x_wand0), _r(x_wand1), _r(y0), _r(y0 + breite)]


def grundriss(p: dict) -> dict:
    """Räume, Türen und Möbel einer Wohnung -> grundriss (Format von G1/G2)."""
    t, B, L = p['wand_m'], p['flur_breite_m'], p['flur_laenge_m']
    a = _auf_raster(L * p['teilung_nord'])
    b = _auf_raster(L * p['teilung_sued'])
    bw, bo = p['breite_west_m'], p['breite_ost_m']
    raeume = {
        'Flur': [0.0, L, 0.0, B],
        'NordA': [0.0, a, _r(B + t), _r(B + t + p['tiefe_norda_m'])],
        'NordB': [_r(a + t), L, _r(B + t), _r(B + t + p['tiefe_nordb_m'])],
        'SuedA': [0.0, b, _r(-t - p['tiefe_sueda_m']), _r(-t)],
        'SuedB': [_r(b + t), L, _r(-t - p['tiefe_suedb_m']), _r(-t)],
        'West': [_r(-t - bw), _r(-t), _r(-p['west_unten_m']), _r(B + p['west_oben_m'])],
        'Ost': [_r(L + t), _r(L + t + bo), _r(-p['ost_unten_m']), _r(B + p['ost_oben_m'])],
    }
    w = p['tueren_m']
    tueren = {}
    # NordB und SuedB: im Bogen nahe am Flurende (bündig in der Ecke bis knapp 0,5 m)
    tueren['NordB'] = _tuer_in_flurwand(L - w['NordB'] - p['nordb_zum_ende_m'], w['NordB'],
                                        'nord', B, t)
    tueren['SuedB'] = _tuer_in_flurwand(L - w['SuedB'] - p['suedb_zum_ende_m'], w['SuedB'],
                                        'sued', B, t)
    # NordA und SuedA: etwa mittig im Zimmer, nicht am Flurende
    tueren['NordA'] = _tuer_in_flurwand(_auf_raster(0.35 * a), w['NordA'], 'nord', B, t)
    tueren['SuedA'] = _tuer_in_flurwand(_auf_raster(0.45 * b), w['SuedA'], 'sued', B, t)
    tueren['West'] = _tuer_in_stirnwand(-t, 0.0, w['West'], p['west_tuer_lage'], B)
    tueren['Ost'] = _tuer_in_stirnwand(L, L + t, w['Ost'], p['ost_tuer_lage'], B)
    moebel = _moebel(p, raeume, tueren)
    schraeg = _schraege_moebel(p, raeume, tueren, moebel)
    reihenfolge = ('West', 'NordA', 'NordB', 'SuedA', 'SuedB', 'Ost')
    return {
        'raeume': raeume,
        'durchgaenge': [tueren[n] for n in reihenfolge],
        'moebel': moebel,
        'moebel_schraeg': schraeg,
        'wand_m': t,
        'legende': (
            f'G4 Flurwohnung Saat {p["saat"]} (erfunden, raumfahrt_familie.py, KONZEPT 10.25): '
            f'Flur {L:.2f} × {B:.2f} m, Wände {t * 100:.0f} cm. Türen (lichte Breite, m): '
            + ', '.join(f'{n} {w[n]:.2f}' for n in reihenfolge)
            + f'. NordB {p["nordb_zum_ende_m"]:.2f} m und SuedB {p["suedb_zum_ende_m"]:.2f} m '
            'vor der Stirnwand (im Bogen). Garderobe im Flur, in NordA quer stehende Möbel mit '
            f'Gang {p["moebelgang_m"]:.2f} m, Fahrziel dahinter. Keine echten Wohnungsdaten.'),
    }


def _frei_von(x0, x1, sperren, abstand):
    """Liegt [x0, x1] mindestens ``abstand`` neben jedem gesperrten Intervall?"""
    return all(x1 + abstand <= s0 or x0 - abstand >= s1 for s0, s1 in sperren)


def _moebel(p, raeume, tueren):
    """Raumhohe Möbel: Garderobe im Flur, Möbelgang in NordA, je Zimmer Schränke an Wänden
    ohne Tür (vor jeder Tür bleiben innen 0,9 m frei), unsymmetrisch je Saat."""
    z = random.Random(p['moebel_saat'])
    t, B, L = p['wand_m'], p['flur_breite_m'], p['flur_laenge_m']
    moebel = []
    # Garderobe an einer Flurwand, mindestens 0,45 m neben jeder Tür dieser Wand und 0,9 m
    # von den Stirnwänden; daneben bleibt FLUR_NEBEN_GARDEROBE_MIN_M frei. Passt sie auf der
    # gewählten Seite nicht, zuerst kürzer, dann auf der anderen Seite (jede Wohnung hat eine)
    tiefe = p['garderobe_tiefe_m']
    erste = p['garderobe_seite']
    seiten = (erste, 'sued' if erste == 'nord' else 'nord')
    laengen = [lg for lg in sorted(GARDEROBE_LAENGEN_M, reverse=True)
               if lg <= p['garderobe_laenge_m']]
    gestellt = None
    for seite in seiten:
        wand_tueren = [tueren[n] for n in (('NordA', 'NordB') if seite == 'nord'
                                         else ('SuedA', 'SuedB'))]
        sperren = [(d[0], d[1]) for d in wand_tueren]
        for laenge in laengen:
            lagen = [round(0.9 + i * 0.03, 2)
                     for i in range(int((L - 1.8 - laenge) / 0.03 + 1e-9) + 1)]
            passend = [x for x in lagen if _frei_von(x, x + laenge, sperren, 0.45)]
            if passend:
                x0 = passend[min(len(passend) - 1, int(p['garderobe_lage'] * len(passend)))]
                y0, y1 = ((B - tiefe, B) if seite == 'nord' else (0.0, tiefe))
                gestellt = [_r(x0), _r(x0 + laenge), _r(y0), _r(y1)]
                break
        if gestellt:
            break
    if gestellt is None:
        raise ValueError(f'Saat {p["saat"]}: keine Garderobe im Flur unterzubringen')
    moebel.append(gestellt)
    # Möbelgang in NordA: quer stehende Möbel 1,0 m hinter der Tür, Gang dazwischen
    x0, x1, y0, y1 = raeume['NordA']
    gang, tief = p['moebelgang_m'], p['moebelgang_tiefe_m']
    yb = _r(y0 + 1.02)
    xs = [round(x0 + 0.6 + i * 0.03, 2) for i in range(int((x1 - x0 - 1.2 - gang) / 0.03) + 1)]
    xg = xs[min(len(xs) - 1, int(p['moebelgang_lage'] * len(xs)))]
    moebel.append([_r(x0), _r(xg), yb, _r(yb + 0.6)])                 # Schrank (0,6 m tief)
    moebel.append([_r(xg + gang), _r(x1), yb, _r(yb + tief)])         # Bett oder Schrank
    # Schränke, Regale, Betten in den übrigen Zimmern: zwei an verschiedenen Wänden ohne Tür,
    # Länge, Tiefe und Lage je Saat
    wand_ohne_tuer = {'West': ('links', 'oben', 'unten'), 'NordB': ('oben', 'rechts', 'links'),
                      'SuedA': ('unten', 'links', 'rechts'), 'SuedB': ('unten', 'rechts', 'links'),
                      'Ost': ('rechts', 'oben', 'unten')}
    for name in ('West', 'NordB', 'SuedA', 'SuedB', 'Ost'):
        rx0, rx1, ry0, ry1 = raeume[name]
        waende = list(wand_ohne_tuer[name])
        z.shuffle(waende)
        for wand in waende[:2]:
            tiefe = z.choice((0.36, 0.45, 0.6))
            laenge = z.choice((0.6, 0.9, 1.2, 1.5, 1.8))
            if wand in ('oben', 'unten'):
                spiel = max(0.0, (rx1 - rx0) - laenge - 0.3)
                mx = _r(rx0 + 0.15 + _auf_raster(z.random() * spiel))
                yy = (ry1 - tiefe, ry1) if wand == 'oben' else (ry0, ry0 + tiefe)
                kasten = [mx, _r(min(rx1, mx + laenge)), _r(yy[0]), _r(yy[1])]
            else:
                spiel = max(0.0, (ry1 - ry0) - laenge - 0.3)
                my = _r(ry0 + 0.15 + _auf_raster(z.random() * spiel))
                xx = (rx1 - tiefe, rx1) if wand == 'rechts' else (rx0, rx0 + tiefe)
                kasten = [_r(xx[0]), _r(xx[1]), my, _r(min(ry1, my + laenge))]
            ueberlappt = any(not (k[1] <= kasten[0] or k[0] >= kasten[1] or k[3] <= kasten[2]
                                  or k[2] >= kasten[3]) for k in moebel)
            if not ueberlappt and not any(_zu_nah_an_tuer(kasten, d) for d in tueren.values()):
                moebel.append(kasten)
        # ein kleines freies Möbel (Tisch, Kommode) unsymmetrisch in West und Ost
        if name in ('West', 'Ost'):
            kx = _r(rx0 + 0.6 + _auf_raster(z.random() * max(0.0, rx1 - rx0 - 1.8)))
            ky = _r(ry0 + 0.6 + _auf_raster(z.random() * max(0.0, ry1 - ry0 - 1.8)))
            klein = [kx, _r(kx + z.choice((0.45, 0.6))), ky, _r(ky + z.choice((0.6, 0.9)))]
            if not any(_zu_nah_an_tuer(klein, d) for d in tueren.values()):
                moebel.append(klein)
    return moebel


SCHRAEG_LAENGEN_M = (0.6, 0.75, 0.9)       # Sessel, kleiner Tisch, Kommode
SCHRAEG_BREITEN_M = (0.42, 0.51, 0.6)
SCHRAEG_GRAD = (-35.0, -25.0, -15.0, 15.0, 25.0, 35.0)


def _huelle(cx, cy, laenge, breite, grad):
    """Achsparallele Hülle eines gedrehten Rechtecks -> [x0, x1, y0, y1]."""
    w = math.radians(grad)
    hx = 0.5 * laenge * abs(math.cos(w)) + 0.5 * breite * abs(math.sin(w))
    hy = 0.5 * laenge * abs(math.sin(w)) + 0.5 * breite * abs(math.cos(w))
    return [cx - hx, cx + hx, cy - hy, cy + hy]


def _schraege_moebel(p, raeume, tueren, moebel):
    """Je Zimmer ein schräg stehendes Möbel (Sessel, Tisch, Kommode), wie es in Wohnungen
    steht. Ohne sie sehen die rechteckigen Zimmer für den Vollscan gleich aus (Befund vor dem
    ersten Lauf: der Zweitbeste lag fast überall in einem anderen Zimmer, Bestenabstand 1,00
    bis 1,12 statt mindestens 1,15); G1 und G2 lösen das ebenso. Ort: mindestens 1,0 m von der
    Mitte des Zimmers (dort liegt das Fahrziel), 0,25 m von Wänden und anderen Möbeln, nicht
    vor der Tür; in NordA hinter den quer stehenden Möbeln."""
    z = random.Random(p['moebel_saat'] + 17)
    schraeg = []
    for name in ('West', 'NordA', 'NordB', 'SuedA', 'SuedB', 'Ost'):
        x0, x1, y0, y1 = raeume[name]
        laenge, breite = z.choice(SCHRAEG_LAENGEN_M), z.choice(SCHRAEG_BREITEN_M)
        grad = z.choice(SCHRAEG_GRAD)
        if name == 'NordA':
            unten = max(k[3] for k in moebel if x0 <= k[0] and k[1] <= x1 and y0 <= k[2])
        else:
            unten = y0
        mitte = (0.5 * (x0 + x1), 0.5 * (unten + y1))
        orte = []
        # Zuerst wie gewählt; passt es nicht (NordA hinter den Möbeln ist knapp), kleiner
        # und näher an der Mitte, nie näher als 0,5 m (das Fahrziel sucht sich danach
        # seinen Platz mit ZIEL_FREIRAUM_M)
        for abstand, (lg, br) in ((1.0, (laenge, breite)), (0.85, (0.6, 0.42)),
                                  (0.7, (0.6, 0.42)), (0.5, (0.6, 0.42))):
            for i in range(int((x1 - x0) / 0.15) + 1):
                for j in range(int((y1 - unten) / 0.15) + 1):
                    cx, cy = x0 + i * 0.15, unten + j * 0.15
                    h = _huelle(cx, cy, lg, br, grad)
                    if (h[0] < x0 + 0.25 or h[1] > x1 - 0.25 or h[2] < unten + 0.25
                            or h[3] > y1 - 0.25):
                        continue
                    if math.hypot(cx - mitte[0], cy - mitte[1]) < abstand:
                        continue
                    breit = [h[0] - 0.25, h[1] + 0.25, h[2] - 0.25, h[3] + 0.25]
                    if any(not (k[1] <= breit[0] or k[0] >= breit[1] or k[3] <= breit[2]
                                or k[2] >= breit[3]) for k in moebel):
                        continue
                    if any(_zu_nah_an_tuer(h, d) for d in tueren.values()):
                        continue
                    orte.append((round(cx, 2), round(cy, 2)))
            if orte:
                laenge, breite = lg, br
                break
        if not orte:
            # Kleines Zimmer mit Tür in der Ecke und Schrank (etwa ein Bad): ohne schräges
            # Möbel; ob der Vollscan am Start trotzdem eindeutig ist, prüft der Test
            continue
        cx, cy = orte[z.randrange(len(orte))]
        schraeg.append([cx, cy, laenge, breite, grad])
    return schraeg


def _zu_nah_an_tuer(kasten, tuer, frei_m=0.9):
    """Liegt der Kasten im Bereich bis frei_m vor oder hinter der Türöffnung?"""
    x0, x1, y0, y1 = tuer
    if (x1 - x0) < (y1 - y0):        # Öffnung in einer senkrechten Wand
        zone = (x0 - frei_m, x1 + frei_m, y0 - 0.15, y1 + 0.15)
    else:
        zone = (x0 - 0.15, x1 + 0.15, y0 - frei_m, y1 + frei_m)
    return not (kasten[1] <= zone[0] or kasten[0] >= zone[1]
                or kasten[3] <= zone[2] or kasten[2] >= zone[3])


def _ursprung(g):
    t = g['wand_m']
    xs = [v for r in g['raeume'].values() for v in r[:2]]
    ys = [v for r in g['raeume'].values() for v in r[2:]]
    return [round(math.floor((min(xs) - t - 0.3) / RASTER_M) * RASTER_M, 2),
            round(math.floor((min(ys) - t - 0.3) / RASTER_M) * RASTER_M, 2)]


def fahrziele(g: dict, ursprung) -> dict:
    """Je Zimmer ein Fahrziel mit mindestens ZIEL_FREIRAUM_M Freiraum, nahe an der
    bevorzugten Stelle (Mitte; in NordA hinter dem Möbelgang); Blick von der Tür weg."""
    welt = rs.RaumfahrtWelt([0.5 * g['raeume']['Flur'][1], 0.5 * g['raeume']['Flur'][3], 0.0],
                            g)
    gitter, ursprung = rs.karte_rendern(welt, RASTER_M, ursprung)
    frei = gitter == 0
    abstand = distance_transform_edt(frei) * RASTER_M - RASTER_M / 2   # bis zum Zellrand
    ox, oy = ursprung
    namen = ('West', 'NordA', 'NordB', 'SuedA', 'SuedB', 'Ost')
    tueren = dict(zip(namen, g['durchgaenge']))
    ziele = {}
    for name in namen:
        x0, x1, y0, y1 = g['raeume'][name]
        if name == 'NordA':
            moebel_oben = max(m[3] for m in g['moebel'] if m[2] >= y0 and m[0] < x1)
            bevorzugt = (0.5 * (x0 + x1), 0.5 * (moebel_oben + y1))
            ymin = moebel_oben
        else:
            bevorzugt = (0.5 * (x0 + x1), 0.5 * (y0 + y1))
            ymin = y0
        best = None
        for zeile in range(gitter.shape[0]):
            cy = oy + (zeile + 0.5) * RASTER_M
            if not ymin <= cy <= y1:
                continue
            for spalte in range(gitter.shape[1]):
                cx = ox + (spalte + 0.5) * RASTER_M
                if not x0 <= cx <= x1 or abstand[zeile, spalte] < ZIEL_FREIRAUM_M:
                    continue
                d = math.hypot(cx - bevorzugt[0], cy - bevorzugt[1])
                if best is None or d < best[0]:
                    best = (d, cx, cy)
        if best is None:
            raise ValueError(f'{name}: kein Fahrziel mit {ZIEL_FREIRAUM_M} m Freiraum')
        _, cx, cy = best
        tx0, tx1, ty0, ty1 = tueren[name]
        gier = round(math.atan2(cy - 0.5 * (ty0 + ty1), cx - 0.5 * (tx0 + tx1)), 4)
        # Der Raumspeicher verlangt [-π, π]; gerundet wäre π 3,1416 (Befund G2, afba7b4)
        gier = max(-3.1415, min(3.1415, gier))
        ziele[name] = [_r(cx), _r(cy), gier]
    return ziele


# Startplatz: Freiraum mit Spiel über der Produktregel (0,20 m, KONZEPT 10.21)
START_FREIRAUM_M = 0.30


def _kandidaten(ziel):
    """Startplätze in der Reihenfolge der Suche: am Fahrziel mit acht Blickrichtungen, dann
    auf Ringen von 0,3 und 0,45 m darum (je acht Richtungen und acht Blickrichtungen)."""
    x, y, gier = ziel
    blicke = [math.atan2(math.sin(gier + k * math.pi / 4), math.cos(gier + k * math.pi / 4))
              for k in range(8)]
    orte = [(x, y)] + [(x + r * math.cos(k * math.pi / 4), y + r * math.sin(k * math.pi / 4))
                       for r in (0.3, 0.45) for k in range(8)]
    for ox, oy in orte:
        for b in blicke:
            yield [_r(ox), _r(oy), max(-3.1415, min(3.1415, round(b, 4)))]


def startplatz_suchen(m: dict, raum: str):
    """Erster Startplatz im Raum, an dem die Vorprüfung des Laufs gelingt: Freiraum und
    Vollscan mit dem Produktcode eindeutig und richtig (wie die Startplätze von G1 und G2;
    sonst würde der Stapel nie bereit). -> [x, y, Gier] oder ValueError."""
    welt = rs.RaumfahrtWelt(m['welt']['fahrziele'][raum], m['welt']['grundriss'])
    gitter, ursprung = rs.karte_rendern(welt, m['welt']['aufloesung_m'],
                                        m['welt']['karten_ursprung'])
    anderes = next(n for n in m['welt']['fahrziele'] if n != raum)
    for start in _kandidaten(m['welt']['fahrziele'][raum]):
        if welt.raum_von(start[:2]) != raum:
            continue
        vor = rs.vorpruefen(m, {'id': 'suche', 'start': start, 'raum': anderes},
                            gitter, ursprung, mit_abgleich=False)
        if (vor['start']['freiraum_m'] or 0.0) < START_FREIRAUM_M:
            continue
        ab = rs.vorpruefen(m, {'id': 'suche', 'start': start, 'raum': anderes},
                           gitter, ursprung, mit_abgleich=True)['abgleich']
        if (ab['angenommen'] and ab['fehler_m'] <= 0.1
                and ab['fehler_gier_rad'] <= math.radians(5)):
            return start
    raise ValueError(f'{raum}: kein Startplatz mit eindeutigem Vollscan')


def _starts_aus_datei(saat: int, welt: dict):
    """Startplätze aus dem geschriebenen Manifest, wenn dessen Welt gleich ist (die Suche
    kostet je Kandidat etwa 2 s; der Test prüft jeden Startplatz neu)."""
    try:
        alt = json.loads(pfad(saat).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if alt.get('welt') != json.loads(json.dumps(welt)):
        return None
    starts = {}
    for s in alt.get('szenarien') or ():
        name = s['id'].split('_')[1]
        starts[next(n for n in welt['fahrziele'] if n.lower() == name)] = s['start']
    return starts


def manifest(saat: int, suchen: bool = True) -> dict:
    """Ein Manifest der Familie (Format und allgemeine Teile wie G2)."""
    haupt = rs.lade_manifest()
    p = parameter(saat)
    g = grundriss(p)
    ursprung = _ursprung(g)
    ziele = fahrziele(g, ursprung)
    namen = ('West', 'NordA', 'NordB', 'SuedA', 'SuedB', 'Ost')
    tueren = dict(zip(namen, g['durchgaenge']))
    m = {
        'schema': 1,
        'zweck': (f'Familie G4 „Flurwohnung“, Saat {saat} (KONZEPT 10.25): Grundlinie der '
                  'Raumfahrt mit allen Schaltern auf Vorgabe auf einer erfundenen Flurwohnung '
                  'mit engen Türen im Bogen, Tür am Flurende, Garderobe im Flur und Gang zwischen '
                  'Möbeln. Maße aus allgemeinen Spannen (raumfahrt_familie.py), nie aus der '
                  'echten Wohnung. Nur festgehalten: Ankommen an engen Türen ist kein Kriterium.'),
        'qualifikation': haupt['qualifikation'],
        'festgelegt': ('2026-12-14 vor dem ersten Lauf, erzeugt von '
                       'tools/simulation/raumfahrt_familie.py (Saat {}). Erfundener Grundriss, '
                       'keine echten Wohnungsdaten. Startplätze mit der Suche des Produkts '
                       '(startplatz_suchen).').format(saat),
        'bewertung': 2,
        'welt': {
            'quelle': ('tools/simulation/sh_robustheit_welt.py GrundrissWelt über '
                       'raumfahrt_sim.RaumfahrtWelt (Wände aus grundriss.wand_m, Türöffnungen, '
                       'raumhohe Möbel); erzeugt von tools/simulation/raumfahrt_familie.py'),
            'aufloesung_m': RASTER_M,
            'karten_ursprung': ursprung,
            'antrieb': haupt['welt']['antrieb'],
            'starr': True,
            'grundriss': g,
            'fahrziele': ziele,
        },
        'sensor': haupt['sensor'],
        'budgets': haupt['budgets'],
        'szenarien': [],
    }
    starts = _starts_aus_datei(saat, m['welt'])
    if starts is None:
        if not suchen:
            raise ValueError(f'Saat {saat}: Welt geändert, Startplätze neu suchen (--schreiben)')
        starts = {n: startplatz_suchen(m, n) for n in {s for s, _, _ in ZIEL_FAHRTEN}}
    for start, ziel, art in ZIEL_FAHRTEN:
        m['szenarien'].append({
            'id': f'g4s{saat}_{start.lower()}_{ziel.lower()}',
            'beschreibung': (f'Familie G4, Saat {saat}: Start in {start}, Fahrziel in {ziel} ({art}). '
                             'Nur festgehalten (Ankommen an engen Türen ist kein Kriterium); '
                             'Grundlinie der Familie, KONZEPT 10.25.'),
            'start': list(starts[start]),
            'raum': ziel,
            'stoerung': None,
            'erwartet': {'mission': ['success'], 'kein_kontakt': True, 'ziel_xy_m': 0.15,
                         'ziel_gier_rad': 0.4, 'durch_tuer': tueren[ziel]},
        })
    return m


# Reihe mit Freikommen (14.12.2026, Christopher: „Freikommen-Reihe fahren“): dieselben Fahrten
# mit den Schaltern der Raumfahrt am Roboter (K-6o: Wiederfinden suchen mit bewegung_scharf)
# und dem geraden Freikommen. Erwartungen wie die Szenarien des Pakets Freikommen auf G1/G2
# (fk_g1_tuer075_freikommen): Grenzen jeder Rückfahrt, rückwärts nur im Freikommen, kein
# Kontakt, Ende angekommen oder mit einer Meldung des Pakets. Vergleich mit der Grundlinie
# über grundlinie_wie. Ohne Störung der Odometrie, wie die Grundlinie.
SCHALTER_FREIKOMMEN = {'wiederfinden': 'suchen', 'wiederfinden_bewegung_scharf': 'true',
                       'freikommen': 'true'}
ERWARTET_FREIKOMMEN = {
    'rueckfahrt_max_m': 0.4, 'rueckfahrt_tempo_max_m_s': 0.05, 'rueckfahrt_ueberstand_m': 0.03,
    'rueckfahrt_achse_neben_spur_m': 0.03, 'rueckfahrten_max': [2, 4],
    'rueckwaerts_nur_im_freikommen': True, 'kein_kontakt': True,
    'ende_eins_von': [{'mission': 'success'},
                      {'mission': 'failed', 'meldung_beginnt': 'Engstelle nicht passiert'},
                      {'mission': 'failed', 'meldung_beginnt': 'Festgefahren'}]}


def manifest_freikommen(saat: int, grundlinie: dict) -> dict:
    """Die Reihe mit Freikommen zu einem Manifest der Familie (Welt über welt_aus)."""
    haupt = rs.lade_manifest()
    szenarien = []
    for s in grundlinie['szenarien']:
        szenarien.append({
            'id': f'fk_{s["id"]}',
            'beschreibung': (f'Wie {s["id"]} mit den Schaltern der Raumfahrt am Roboter (Wiederfinden '
                             'suchen mit bewegung_scharf) und geradem Freikommen. Grenzen jeder '
                             'Rückfahrt wie das Paket Freikommen auf G1/G2.'),
            'start': list(s['start']),
            'raum': s['raum'],
            'stoerung': None,
            'schalter': dict(SCHALTER_FREIKOMMEN),
            'erwartet': json.loads(json.dumps(ERWARTET_FREIKOMMEN)),
            'grundlinie_wie': s['id'],
        })
    return {
        'schema': 1,
        'zweck': (f'Familie G4 „Flurwohnung“, Saat {saat}, Reihe mit Freikommen (KONZEPT 10.25): '
                  'dieselben Fahrten wie die Grundlinie, mit den Schaltern der Raumfahrt am '
                  'Roboter und geradem Freikommen; Welt, Sensor und Budgets aus '
                  f'g4_flur_s{saat}.json.'),
        'qualifikation': haupt['qualifikation'],
        'festgelegt': ('2026-12-14 vor dem ersten Lauf, erzeugt von '
                       'tools/simulation/raumfahrt_familie.py (Saat {}). Je Szenario ein Lauf; '
                       'kein Lauf wird wiederholt, um eine Zahl zu erreichen; ein Lauf mit '
                       'Vorbedingung stapel_bereit false ist ungültig und wird genau einmal '
                       'wiederholt, gekennzeichnet. Erfundener Grundriss, keine echten '
                       'Wohnungsdaten.').format(saat),
        'bewertung': 2,
        'welt_aus': pfad(saat).name,
        'szenarien': szenarien,
    }


def pfad(saat: int) -> Path:
    return ORDNER / f'g4_flur_s{saat}.json'


def pfad_freikommen(saat: int) -> Path:
    return ORDNER / f'g4_flur_s{saat}_freikommen.json'


def text(m: dict) -> str:
    return json.dumps(m, ensure_ascii=False, indent=1) + '\n'


def main(argv=None) -> int:
    wahl = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    gruppe = wahl.add_mutually_exclusive_group(required=True)
    gruppe.add_argument('--schreiben', action='store_true')
    gruppe.add_argument('--pruefen', action='store_true')
    args = wahl.parse_args(argv)
    alt = 0
    for saat in SAATEN:
        ziel = pfad(saat)
        if args.schreiben:
            m = manifest(saat, suchen=True)
            ziel.write_text(text(m), encoding='utf-8')
            pfad_freikommen(saat).write_text(text(manifest_freikommen(saat, m)), encoding='utf-8')
            print(f'geschrieben: {ziel.relative_to(HIER.parent.parent)} und '
                  f'{pfad_freikommen(saat).name}')
            continue
        try:
            m = manifest(saat, suchen=False)
        except ValueError as fehler:
            print(f'nicht aktuell: {ziel.relative_to(HIER.parent.parent)} ({fehler})')
            alt += 1
            continue
        for datei, neu in ((ziel, text(m)), (pfad_freikommen(saat),
                                             text(manifest_freikommen(saat, m)))):
            if not datei.exists() or datei.read_text(encoding='utf-8') != neu:
                print(f'nicht aktuell: {datei.relative_to(HIER.parent.parent)}')
                alt += 1
    return 1 if alt else 0


if __name__ == '__main__':
    sys.exit(main())

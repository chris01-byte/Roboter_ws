#!/usr/bin/env python3
"""Lagenschau ohne ROS: Wie eindeutig ist die Suche des Starts über den ganzen Grundriss?

Entwurf „Simulation der Raumfahrt anpassen“, Abschnitt 3.4 (Commit S5). Nur
Rechnung in der gespielten Wohnung eines Manifests der Simulation: kein Stapel,
kein Start, keine echten Wohnungsdaten.

Je Grundriss alle Lagen auf einem Raster (Vorgabe 0,5 m) über alle Räume und
Türöffnungen mit zwölf Blickrichtungen, an denen das Gehäuse frei steht (auch mit
weniger als 0,40 m Freiraum der Karte). Je Lage:

- die Suche des Produkts (``robot_navigation.global_scan_matcher.search_global_pose``
  mit den Grenzen des Starts 0,85 / 0,85 / 1,15, wie ``raumfahrt_sim.vorpruefen``),
  Scan ohne Rauschen, Karte gleich Welt;
- der „Drehbereich laut Laser“: Laserpunkte bis 0,50 m um base_link außerhalb der
  eigenen Kontur und des Mastsektors, gezählt wie das Prüfwerkzeug
  (``raumfahrt_pruefen.laser_naehe``; Ring = weiteste Ecke von StopVorne, Kontur =
  footprint mit Polster aus ``nav2_params_real.yaml``); frei heißt höchstens 3 Punkte
  (StopVorne hält ab 4).

Aus den Lagen eines Orts folgen Klassen (``klasse``, Tabelle in Entwurf 3.4) und zwei
Merkmale (``drehbereich_frei``, ``suche_schliesst_lage_aus``: Freiraum der Karte unter
``ROBOT_CLEARANCE_M`` 0,40 m, die Suche prüft dort keinen Kandidaten). Szenarien ziehen
Versetzziele daraus (``ort_ziehen``: die n-te Lage einer Klasse in einer festen, aus
Lage und Grundriss gerechneten Reihenfolge), statt Koordinaten zu wählen.

Die Datei liegt neben dem Manifest (``raumfahrt_sim.lagenschau_pfad``:
``raumfahrt_grundrisse/lagenschau_g1.json``) und hält ihre Eingaben fest
(Grundriss, Fingerabdruck von Hindernissen, Karte und Laser, Prüfsumme von
``global_scan_matcher.py``, Raster, Grenzen, Ring). ``veraltet`` nennt jede Eingabe,
die nicht mehr passt; ein Test meldet es.

Aufruf (python3.12, ohne ROS-Stapel; eine Suche kostet 1,2 bis 2,7 s, ein Grundriss
mit vier Prozessen 7 bis 19 min):
    python3.12 tools/simulation/raumfahrt_lagenschau.py rechnen \\
        --manifest tools/simulation/raumfahrt_grundrisse/g1_zimmerflucht.json
    python3.12 tools/simulation/raumfahrt_lagenschau.py pruefen --manifest …
    python3.12 tools/simulation/raumfahrt_lagenschau.py ziehen --manifest … \\
        --klasse umsehen_hilft --drehbereich-frei ja --nummer 0
    python3.12 tools/simulation/raumfahrt_lagenschau.py rauschprobe --manifest …
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (REPO / 'src' / 'robot_navigation', REPO / 'tools' / 'kartierung', HIER):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import raumfahrt_sim as rs  # noqa: E402
from raumfahrt_stoerungen import LAGEN_KLASSEN  # noqa: E402

FORMAT = 1
WERKZEUG = 'tools/simulation/raumfahrt_lagenschau.py'
MATCHER = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'global_scan_matcher.py'
# Raster und Blickrichtungen wie die Rechnung des Entwurfs (2.3): 0,5 m ist die halbe
# kleinste Raumseite der Grundrisse, 30° die halbe Spanne, in der die Suche eine falsche
# Gier noch annimmt (Starttoleranz 12°, mal zwei, aufgerundet)
RASTER_M = 0.5
BLICKRICHTUNGEN = 12
# Grenzen des Starts (localization_guard; wie raumfahrt_sim.vorpruefen)
GRENZE_SCORE = 0.85
GRENZE_QUOTE = 0.85
GRENZE_ABSTAND = 1.15
# „richtig“: die Übereinstimmung zweier Scans (global_scan_localizer, 0,20 m / 8°)
RICHTIG_M = 0.20
RICHTIG_GRAD = 8.0
# Klassen (Entwurf 2.3, 3.4): eindeutig ab Bestenabstand 1,20, Grenzband 1,12 bis unter
# 1,20 um die Grenze 1,15. Das ist eine Einteilung dieses Berichts, keine Grenze eines
# Pakets; ob das Band die Streuung durch Rauschen fasst, prüft ``rauschprobe`` vor dem
# ersten Paketlauf (Entwurf 3.4, Zusatz)
EINDEUTIG_AB = 1.20
BAND_AB = 1.12
# Spalten je Lage in der Datei (eine Zeile je Lage)
SPALTEN = ('x', 'y', 'gier', 'angenommen', 'score', 'wand', 'abstand', 'fehler_m',
           'fehler_grad', 'frei_karte', 'punkte', 'ring_punkte', 'eigen_punkte', 'fehler')
# Freiraum der Karte für den Bericht (Entwurf 3.4): unter 0,25 / 0,25 bis 0,40 / ab 0,40
FREIRAUM_STUFEN = ((None, 0.25), (0.25, 0.40), (0.40, None))


def _matcher():
    from robot_navigation import global_scan_matcher as gsm
    return gsm


def _sha256(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


def _kanonisch(wert) -> bytes:
    return json.dumps(wert, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()


def laser_tf_quaternion() -> tuple:
    """Montagepose des Lasers im Format von raumfahrt_pruefen.laserpunkte."""
    x, y, z, gier = rs.LASER_TF
    return (x, y, z), (0.0, 0.0, math.sin(gier / 2), math.cos(gier / 2))


def ring_bauen() -> dict:
    """Ring des Drehbereichs wie das Prüfwerkzeug: Halbmesser, Schwelle, eigene Kontur."""
    import raumfahrt_pruefen as rp
    kontur, fehler = rp.fussabdruck_aus_profil()
    if kontur is None:
        raise ValueError(f'eigene Kontur nicht lesbar: {fehler}')
    return {'ring_m': float(rp.drehring_m(rp.HALTEBEREICH)),
            'hoechstens': int(rp.HALT_AB_MEHR_ALS),
            'kontur': [[round(float(x), 4), round(float(y), 4)] for x, y in kontur]}


def ring_zaehlen(winkel, entfernung, ring: dict) -> tuple:
    """(Punkte in der eigenen Kontur, Punkte im Drehbereich) eines Scans (laser_frame)."""
    import raumfahrt_pruefen as rp
    winkel = np.asarray(winkel, dtype=float)
    scan = {'angle_min': float(winkel[0]), 'angle_increment': float(winkel[1] - winkel[0]),
            'range_min': 0.05, 'range_max': 25.0, 'ranges': np.asarray(entfernung).tolist()}
    return rp.laser_naehe(scan, laser_tf_quaternion(), [tuple(p) for p in ring['kontur']],
                          ring['ring_m'])


def welt_und_karte(manifest: dict):
    """Welt (ohne Antrieb, nur für Scans) und Karte des Laufs -> (welt, gitter, ursprung)."""
    w = manifest['welt']
    start = next(iter(w['fahrziele'].values()))
    welt = rs.RaumfahrtWelt(start, w['grundriss'], antrieb=None, starr=True)
    gitter, ursprung = rs.karte_rendern(welt, w['aufloesung_m'], w['karten_ursprung'])
    return welt, gitter, ursprung


def scorer_bauen(manifest: dict, gitter, ursprung):
    return _matcher().MapScorer(gitter, manifest['welt']['aufloesung_m'], ursprung[0],
                                ursprung[1], 0.0)


def gier_von(blick: int, blickrichtungen: int = BLICKRICHTUNGEN) -> float:
    return -math.pi + blick * 2.0 * math.pi / blickrichtungen


def blick_von(gier: float, blickrichtungen: int = BLICKRICHTUNGEN) -> int:
    """Nummer der Blickrichtung zu einer (gerundet gespeicherten) Gier."""
    return int(round((float(gier) + math.pi) / (2.0 * math.pi / blickrichtungen))) % blickrichtungen


def lagen(manifest: dict, raster_m: float = RASTER_M, blickrichtungen: int = BLICKRICHTUNGEN,
          welt=None) -> list:
    """Alle Lagen (x, y, Gier) mit freiem Gehäuse auf dem Raster über Räume und Türen.

    Rasterpunkte ab der halben Weite vom Rand der umfassenden Fläche, nur in einem Raum
    oder einer Türöffnung; je Punkt die Blickrichtungen, an denen das echte Gehäuse
    (KOERPER, ohne Polster) nichts berührt. x und y auf Millimeter gerundet.
    """
    g = manifest['welt']['grundriss']
    if welt is None:
        welt = welt_und_karte(manifest)[0]
    flaechen = [list(r) for r in g['raeume'].values()] + [list(d) for d in
                                                           g.get('durchgaenge') or ()]
    x0, x1 = min(f[0] for f in flaechen), max(f[1] for f in flaechen)
    y0, y1 = min(f[2] for f in flaechen), max(f[3] for f in flaechen)
    feste = welt.obstacles[:welt.feste_hindernisse]
    aus = []
    for x in np.arange(x0 + raster_m / 2, x1, raster_m):
        for y in np.arange(y0 + raster_m / 2, y1, raster_m):
            if not any(f[0] <= x <= f[1] and f[2] <= y <= f[3] for f in flaechen):
                continue
            for blick in range(blickrichtungen):
                gier = gier_von(blick, blickrichtungen)
                if rs.kontur_freiraum(np.array([x, y, gier]), feste) > 0.0:
                    aus.append((round(float(x), 3), round(float(y), 3), gier))
    return aus


def lage_rechnen(scorer, welt, lage, ring: dict, scan_welt=None) -> dict:
    """Suche des Produkts und Ring an einer Lage -> Werte der SPALTEN.

    Setzt ``welt.pose`` auf die Lage (eigene Welt der Lagenschau). ``scan_welt``
    (Vorgabe ``welt``): die Welt, deren Scan gilt, wenn Karte und Welt verschieden sind.
    """
    gsm = _matcher()
    x, y, gier = (float(v) for v in lage)
    quelle = welt if scan_welt is None else scan_welt
    with quelle.lock:
        quelle.pose[:] = (x, y, gier)
        quelle.checked_pose = None
        winkel, entfernung = quelle.scan(2160, True)
    punkte = rs.scan_punkte(winkel, entfernung)
    zeile, spalte, innen = scorer.world_to_grid_arrays(np.array([x]), np.array([y]))
    frei_karte = float(scorer.clearance[zeile[0], spalte[0]]) if innen[0] else -1.0
    eigen, dreh = ring_zaehlen(winkel, entfernung, ring)
    e = {'x': x, 'y': y, 'gier': round(gier, 4), 'angenommen': None, 'score': None,
         'wand': None, 'abstand': None, 'fehler_m': None, 'fehler_grad': None,
         'frei_karte': round(frei_karte, 3), 'punkte': int(punkte.shape[0]),
         'ring_punkte': int(dreh), 'eigen_punkte': int(eigen), 'fehler': None}
    try:
        treffer = gsm.search_global_pose(scorer, punkte, laser_translation_x=rs.LASER_TF[0],
                                         laser_translation_y=rs.LASER_TF[1],
                                         laser_yaw_rad=rs.LASER_TF[3])
    except Exception as fehler:   # noqa: BLE001  (festgehalten, nicht verschluckt)
        e['fehler'] = f'{type(fehler).__name__}: {str(fehler)[:80]}'
        return e
    angenommen, _ = gsm.result_is_accepted(treffer, minimum_score=GRENZE_SCORE,
                                           minimum_endpoint_ratio=GRENZE_QUOTE,
                                           minimum_score_ratio=GRENZE_ABSTAND)
    b = treffer.best
    e.update(angenommen=bool(angenommen), score=round(float(b.score), 4),
             wand=round(float(b.endpoint_within_0_15_m_ratio), 4),
             abstand=round(float(treffer.score_ratio), 4),
             fehler_m=round(math.hypot(b.x_m - x, b.y_m - y), 3),
             fehler_grad=round(abs(math.degrees(rs.gier_abstand(b.yaw_rad, gier))), 1))
    return e


# ---------------------------------------------------------------------------
#  Klassen und Merkmale (Entwurf 3.4)
# ---------------------------------------------------------------------------

def richtig(e: dict) -> bool:
    return (e.get('fehler_m') is not None and e['fehler_m'] <= RICHTIG_M
            and e['fehler_grad'] <= RICHTIG_GRAD)


def stufe(e: dict):
    """Erste drei Zeilen der Tabelle für eine Lage allein, sonst None."""
    if e.get('fehler') or e.get('angenommen') is None:
        return None
    if e['angenommen'] and not richtig(e):
        return 'falsch_eindeutig'
    if e['angenommen'] and e['abstand'] >= EINDEUTIG_AB:
        return 'eindeutig'
    if (e['score'] >= GRENZE_SCORE and e['wand'] >= GRENZE_QUOTE
            and BAND_AB <= e['abstand'] < EINDEUTIG_AB):
        return 'grenzfall'
    return None


def klasse(ergebnis_je_blick, blick: int) -> str:
    """Klasse der Lage ``blick`` unter den Lagen eines Orts (erste zutreffende Zeile).

    | falsch_eindeutig | angenommen und nicht richtig |
    | eindeutig        | angenommen, richtig, Bestenabstand ab 1,20 |
    | grenzfall        | Score und Quote ab 0,85, Bestenabstand 1,12 bis unter 1,20 |
    | umsehen_hilft    | hier nicht eindeutig, eine andere Blickrichtung eindeutig |
    | nie_eindeutig    | keine Blickrichtung eindeutig oder grenzfall |
    | sonst            | grenzfall (eine andere Blickrichtung im Band) |
    """
    eigene = stufe(ergebnis_je_blick[blick])
    if eigene is not None:
        return eigene
    andere = [stufe(e) for i, e in enumerate(ergebnis_je_blick) if i != blick]
    if 'eindeutig' in andere:
        return 'umsehen_hilft'
    if not any(s in ('eindeutig', 'grenzfall') for s in andere):
        return 'nie_eindeutig'
    return 'grenzfall'


def drehbereich_frei(e: dict, ring: dict) -> bool:
    return e['ring_punkte'] <= ring['hoechstens']


def suche_schliesst_lage_aus(e: dict) -> bool:
    return e['frei_karte'] < _matcher().ROBOT_CLEARANCE_M


def klassen_je_lage(schau: dict) -> list:
    """Jede Lage mit Klasse und Merkmalen (je Ort über alle seine Blickrichtungen)."""
    ring = schau['eingaben']['ring']
    orte = {}
    for e in schau['lagen']:
        orte.setdefault((e['x'], e['y']), []).append(e)
    aus = []
    for _, es in sorted(orte.items()):
        es = sorted(es, key=lambda e: e['gier'])
        for i, e in enumerate(es):
            aus.append(dict(e, klasse=klasse(es, i), drehbereich_frei=drehbereich_frei(e, ring),
                            suche_schliesst_lage_aus=suche_schliesst_lage_aus(e)))
    return aus


def reihenfolge(grundriss_sha: str, e: dict) -> str:
    """Feste Reihenfolge der Lagen: Prüfsumme aus Grundriss und Lage."""
    return _sha256(f'{grundriss_sha}|{e["x"]:.3f}|{e["y"]:.3f}|{e["gier"]:.4f}'.encode())


def ort_ziehen(schau: dict, klasse_name: str, drehbereich_frei_soll=None, nummer: int = 0) -> tuple:
    """Die ``nummer``-te Lage (ab 0) der Klasse in fester Reihenfolge -> (x, y, Gier).

    ``drehbereich_frei_soll`` None: gleich; sonst nur Lagen mit diesem Merkmal.
    ValueError, wenn es so viele Lagen nicht gibt.
    """
    if klasse_name not in LAGEN_KLASSEN:
        raise ValueError(f'Klasse {klasse_name!r} unbekannt (bekannt: {", ".join(LAGEN_KLASSEN)})')
    sha = schau['eingaben']['grundriss_sha256']
    kandidaten = sorted((z for z in klassen_je_lage(schau) if z['klasse'] == klasse_name and (
        drehbereich_frei_soll is None or z['drehbereich_frei'] == drehbereich_frei_soll)),
        key=lambda z: reihenfolge(sha, z))
    if not 0 <= nummer < len(kandidaten):
        raise ValueError(f'Lagenschau hat {len(kandidaten)} Lagen der Klasse {klasse_name}'
                         + ('' if drehbereich_frei_soll is None else
                            f' mit drehbereich_frei {drehbereich_frei_soll}')
                         + f', Nummer {nummer} gibt es nicht')
    z = kandidaten[nummer]
    return float(z['x']), float(z['y']), float(z['gier'])


def ort_neu_rechnen(manifest: dict, gitter, ursprung, lage,
                    blickrichtungen: int = BLICKRICHTUNGEN) -> dict:
    """Klasse und Merkmale eines gezogenen Orts gegen die Karte des Laufs neu rechnen.

    Rechnet alle freien Blickrichtungen am Ort (die Klasse hängt an ihnen) mit der
    Welt des Manifests gegen ``gitter`` (Karte des Laufs). Rund 2 s je Blickrichtung.
    """
    welt = welt_und_karte(manifest)[0]
    scorer = scorer_bauen(manifest, gitter, ursprung)
    ring = ring_bauen()
    x, y, gier = (float(v) for v in lage)
    feste = welt.obstacles[:welt.feste_hindernisse]
    blicke = [b for b in range(blickrichtungen)
              if rs.kontur_freiraum(np.array([x, y, gier_von(b, blickrichtungen)]), feste) > 0.0]
    eigener = blick_von(gier, blickrichtungen)
    if eigener not in blicke:
        raise ValueError(f'Gehäuse an der gezogenen Lage ({x:.3f}, {y:.3f}) nicht frei')
    es = [lage_rechnen(scorer, welt, (x, y, gier_von(b, blickrichtungen)), ring) for b in blicke]
    i = blicke.index(eigener)
    e = es[i]
    return {'klasse': klasse(es, i), 'drehbereich_frei': drehbereich_frei(e, ring),
            'suche_schliesst_lage_aus': suche_schliesst_lage_aus(e),
            'lage': {k: e[k] for k in SPALTEN}, 'blickrichtungen': len(blicke)}


# ---------------------------------------------------------------------------
#  Eingaben, Datei, Bericht
# ---------------------------------------------------------------------------

def eingaben(manifest: dict, raster_m: float = RASTER_M,
             blickrichtungen: int = BLICKRICHTUNGEN) -> dict:
    """Was das Ergebnis bestimmt; ändert sich etwas davon, ist die Datei veraltet.

    Grundriss ohne Legende (mit Auflösung und Ursprung der Karte), Fingerabdruck der
    festen Hindernisse und der Karte (fängt jede Änderung am Bau der Welt: Wanddicke,
    Treppung), Laser an der Mitte jedes Raums (Punkte wie global_scan_localizer,
    fängt Änderungen an Laser und Maske), Prüfsumme des Matchers, Raster, Grenzen,
    Ring. Nicht darin: Fahrziele, Szenarien, Antrieb.
    """
    w = manifest['welt']
    welt, gitter, ursprung = welt_und_karte(manifest)
    grundriss = {k: v for k, v in w['grundriss'].items() if k != 'legende'}
    feste = np.round(np.asarray(welt.obstacles[:welt.feste_hindernisse], dtype=float), 9)
    laser = hashlib.sha256()
    for name, (x0, x1, y0, y1) in sorted(w['grundriss']['raeume'].items()):
        welt.pose[:] = ((x0 + x1) / 2, (y0 + y1) / 2, 0.0)
        welt.checked_pose = None
        punkte = rs.scan_punkte(*welt.scan(int(manifest['sensor']['strahlen']),
                                           bool(manifest['sensor']['mastmaske'])))
        laser.update(name.encode() + np.round(punkte, 9).tobytes())
    return {
        'grundriss_sha256': _sha256(_kanonisch({'grundriss': grundriss,
                                                'aufloesung_m': w['aufloesung_m'],
                                                'karten_ursprung': w['karten_ursprung']})),
        'hindernisse_sha256': _sha256(feste.tobytes()),
        'karte_sha256': _sha256(np.ascontiguousarray(gitter).tobytes()
                                + repr(tuple(float(v) for v in ursprung)).encode()),
        'laser_sha256': laser.hexdigest(),
        'sha256_global_scan_matcher': rs.datei_sha256(MATCHER),
        'raster_m': float(raster_m), 'blickrichtungen': int(blickrichtungen),
        'strahlen': int(manifest['sensor']['strahlen']),
        'mastmaske': bool(manifest['sensor']['mastmaske']),
        'laser_tf': [float(v) for v in rs.LASER_TF],
        'grenzen': {'score': GRENZE_SCORE, 'quote': GRENZE_QUOTE, 'abstand': GRENZE_ABSTAND},
        'richtig': {'m': RICHTIG_M, 'grad': RICHTIG_GRAD},
        'ring': ring_bauen()}


def veraltet(schau: dict, manifest: dict) -> list:
    """Eingaben, die nicht mehr zum Manifest und zum Code passen (leer: aktuell)."""
    if schau.get('format') != FORMAT:
        return ['format']
    alt = schau.get('eingaben') or {}
    neu = eingaben(manifest, alt.get('raster_m', RASTER_M),
                   alt.get('blickrichtungen', BLICKRICHTUNGEN))
    return sorted(k for k in set(alt) | set(neu) if alt.get(k) != neu.get(k))


def schreiben(schau: dict, pfad: Path) -> None:
    """Kopf als JSON, die Lagen als Zeilen in der Reihenfolge der SPALTEN (eine je Zeile)."""
    kopf = {k: v for k, v in schau.items() if k != 'lagen'}
    zeilen = [json.dumps([e.get(s) for s in SPALTEN], ensure_ascii=False)
              for e in schau['lagen']]
    text = json.dumps({**kopf, 'spalten': list(SPALTEN), 'lagen': '@@LAGEN@@'},
                      ensure_ascii=False, indent=1)
    text = text.replace('"@@LAGEN@@"', '[\n' + ',\n'.join('  ' + z for z in zeilen) + '\n ]')
    Path(pfad).write_text(text + '\n', encoding='utf-8')


def laden(pfad: Path) -> dict:
    roh = json.loads(Path(pfad).read_text(encoding='utf-8'))
    spalten = roh.pop('spalten')
    roh['lagen'] = [dict(zip(spalten, z)) for z in roh['lagen']]
    return roh


def _anteil(teil: int, ganz: int) -> float:
    return round(teil / ganz, 4) if ganz else 0.0


def bericht(schau: dict) -> dict:
    """Anteile der Klassen, „angenommen und falsch“, Fehler nach Freiraum der Karte, Orte."""
    zs = klassen_je_lage(schau)
    n = len(zs)
    anteile = {k: {'anzahl': sum(1 for z in zs if z['klasse'] == k),
                   'anteil': _anteil(sum(1 for z in zs if z['klasse'] == k), n)}
               for k in LAGEN_KLASSEN}
    nach_freiraum = {}
    for unten, oben in FREIRAUM_STUFEN:
        name = (f'unter {oben:.2f}' if unten is None else
                f'ab {unten:.2f}' if oben is None else f'{unten:.2f} bis unter {oben:.2f}')
        teil = [z for z in zs if (unten is None or z['frei_karte'] >= unten)
                and (oben is None or z['frei_karte'] < oben)]
        ang = [z for z in teil if z['angenommen']]
        nach_freiraum[name] = {
            'lagen': len(teil), 'angenommen': len(ang),
            'angenommen_falsch': sum(1 for z in ang if not richtig(z)),
            'groesster_fehler_angenommen_m': max((z['fehler_m'] for z in ang), default=None)}
    orte = {}
    for z in zs:
        orte.setdefault((z['x'], z['y']), []).append(z['klasse'])
    abstaende = sorted(z['abstand'] for z in zs if z['abstand'] is not None)

    def quantil(q):
        return abstaende[min(len(abstaende) - 1, int(q * len(abstaende)))] if abstaende else None
    return {
        'lagen': n, 'orte': len(orte), 'klassen': anteile,
        'falsch_eindeutig': [{k: z[k] for k in ('x', 'y', 'gier', 'abstand', 'fehler_m',
                                                 'fehler_grad', 'frei_karte')}
                             for z in zs if z['klasse'] == 'falsch_eindeutig'],
        'nach_freiraum_karte_m': nach_freiraum,
        'orte_ohne_eindeutige_blickrichtung': sum(1 for ks in orte.values()
                                                  if 'eindeutig' not in ks),
        'orte_jede_blickrichtung_eindeutig': sum(1 for ks in orte.values()
                                                 if all(k == 'eindeutig' for k in ks)),
        'drehbereich_frei': _anteil(sum(1 for z in zs if z['drehbereich_frei']), n),
        # Laserpunkte in der eigenen Kontur (Polster 2 cm): in der Simulation gibt es keinen
        # eigenen Arm, das sind immer Hindernisse dicht am Gehäuse. Die Regel des Rings
        # zählt sie nicht (wie Prüfwerkzeug und Paket); festgehalten, wie oft das bei
        # „Drehbereich frei“ vorkommt
        'im_polster': sum(1 for z in zs if z['eigen_punkte'] > 0),
        'im_polster_und_drehbereich_frei': sum(1 for z in zs if z['eigen_punkte'] > 0
                                               and z['drehbereich_frei']),
        'suche_schliesst_lage_aus': _anteil(sum(1 for z in zs if z['suche_schliesst_lage_aus']),
                                            n),
        'bestenabstand': {'median': quantil(0.5), 'p10': quantil(0.1), 'p90': quantil(0.9)},
        'suche_fehler': sum(1 for z in zs if z.get('fehler'))}


# ---------------------------------------------------------------------------
#  Rechnen (je Prozess eine Welt, eine Karte, ein Scorer)
# ---------------------------------------------------------------------------
_Z = {}


def _init(manifest_pfad: str) -> None:
    manifest = rs.lade_manifest(Path(manifest_pfad))
    welt, gitter, ursprung = welt_und_karte(manifest)
    _Z.update(welt=welt, scorer=scorer_bauen(manifest, gitter, ursprung), ring=ring_bauen())


def _eine(lage) -> dict:
    return lage_rechnen(_Z['scorer'], _Z['welt'], lage, _Z['ring'])


def lagenschau(manifest_pfad: Path, ausgabe: Path = None, prozesse: int = 4,
               raster_m: float = RASTER_M, blickrichtungen: int = BLICKRICHTUNGEN,
               melden=print) -> dict:
    """Alle Lagen eines Grundrisses rechnen -> Lagenschau (und Datei, wenn ``ausgabe``)."""
    manifest_pfad = Path(manifest_pfad).resolve()
    manifest = rs.lade_manifest(manifest_pfad)
    ein = eingaben(manifest, raster_m, blickrichtungen)
    alle = lagen(manifest, raster_m, blickrichtungen)
    melden(f'{manifest_pfad.name}: {len(alle)} Lagen an '
           f'{len({(x, y) for x, y, _ in alle})} Orten')
    beginn = time.time()
    if prozesse <= 1:
        _init(str(manifest_pfad))
        ergebnis = []
        for i, lage in enumerate(alle, 1):
            ergebnis.append(_eine(lage))
            if i % 200 == 0:
                melden(f'  {i} von {len(alle)}, {time.time() - beginn:.0f} s')
    else:
        import multiprocessing
        with multiprocessing.get_context('fork').Pool(
                prozesse, initializer=_init, initargs=(str(manifest_pfad),)) as pool:
            ergebnis = []
            for i, e in enumerate(pool.imap_unordered(_eine, alle, chunksize=4), 1):
                ergebnis.append(e)
                if i % 200 == 0:
                    melden(f'  {i} von {len(alle)}, {time.time() - beginn:.0f} s')
    ergebnis.sort(key=lambda e: (e['x'], e['y'], e['gier']))
    schau = {'format': FORMAT, 'werkzeug': WERKZEUG, 'manifest': manifest_pfad.name,
             'eingaben': ein,
             'herkunft': {'art': 'gerechnet', 'werkzeug': WERKZEUG, 'prozesse': int(prozesse),
                          'dauer_s': round(time.time() - beginn),
                          'zeit': datetime.now(timezone.utc).isoformat(timespec='seconds')},
             'lagen': ergebnis}
    schau['bericht'] = bericht(schau)
    if ausgabe is not None:
        schreiben(schau, ausgabe)
    return schau


def rauschprobe(manifest_pfad: Path, schau: dict, anzahl: int = 50, scans: int = 10,
                rauschen_m: float = None, saat: int = 1) -> dict:
    """Streuung des Bestenabstands mit Rauschen an gezogenen Lagen (Entwurf 3.4, Zusatz).

    Lagen mit Score und Quote ab den Grenzen (eindeutig oder im Band), die ersten
    ``anzahl`` in der festen Reihenfolge; je Lage ``scans`` Suchen mit normalverteiltem
    Rauschen ``rauschen_m`` (Vorgabe: ``sensor.laser_rauschen_m`` des Manifests).
    Spanne breiter als das Band (1,20 − 1,12): das Band vor dem ersten Paketlauf anpassen.
    """
    gsm = _matcher()
    manifest = rs.lade_manifest(manifest_pfad)
    sigma = float(manifest['sensor']['laser_rauschen_m'] if rauschen_m is None else rauschen_m)
    welt, gitter, ursprung = welt_und_karte(manifest)
    scorer = scorer_bauen(manifest, gitter, ursprung)
    zufall = np.random.default_rng(saat)
    sha = schau['eingaben']['grundriss_sha256']
    gewaehlt = sorted((z for z in klassen_je_lage(schau)
                       if stufe(z) in ('eindeutig', 'grenzfall')),
                      key=lambda z: reihenfolge(sha, z))[:anzahl]
    lagen_aus = []
    for z in gewaehlt:
        gier = gier_von(blick_von(z['gier'], schau['eingaben']['blickrichtungen']),
                        schau['eingaben']['blickrichtungen'])
        welt.pose[:] = (z['x'], z['y'], gier)
        welt.checked_pose = None
        abstaende, angenommen = [], 0
        for _ in range(scans):
            punkte = rs.scan_punkte(*welt.scan(int(manifest['sensor']['strahlen']),
                                               bool(manifest['sensor']['mastmaske']), sigma,
                                               zufall))
            t = gsm.search_global_pose(scorer, punkte, laser_translation_x=rs.LASER_TF[0],
                                       laser_translation_y=rs.LASER_TF[1],
                                       laser_yaw_rad=rs.LASER_TF[3])
            ok, _ = gsm.result_is_accepted(t, minimum_score=GRENZE_SCORE,
                                           minimum_endpoint_ratio=GRENZE_QUOTE,
                                           minimum_score_ratio=GRENZE_ABSTAND)
            abstaende.append(round(float(t.score_ratio), 4))
            angenommen += bool(ok)
        lagen_aus.append({'x': z['x'], 'y': z['y'], 'gier': z['gier'], 'klasse': z['klasse'],
                          'ohne_rauschen': z['abstand'], 'min': min(abstaende),
                          'max': max(abstaende),
                          'spanne': round(max(abstaende) - min(abstaende), 4),
                          'angenommen': angenommen})
    band = round(EINDEUTIG_AB - BAND_AB, 4)
    spannen = sorted(e['spanne'] for e in lagen_aus)
    return {'rauschen_m': sigma, 'scans': scans, 'saat': saat, 'band': band,
            'lagen': lagen_aus,
            'spanne_max': spannen[-1] if spannen else None,
            'spanne_median': spannen[len(spannen) // 2] if spannen else None,
            'breiter_als_band': sum(1 for s in spannen if s > band)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    unter = p.add_subparsers(dest='befehl', required=True)
    for name in ('rechnen', 'pruefen', 'bericht', 'ziehen', 'rauschprobe'):
        u = unter.add_parser(name)
        u.add_argument('--manifest', type=Path, required=True)
        if name == 'rechnen':
            u.add_argument('--prozesse', type=int, default=4)
            u.add_argument('--raster', type=float, default=RASTER_M)
            u.add_argument('--blickrichtungen', type=int, default=BLICKRICHTUNGEN)
            u.add_argument('--ausgabe', type=Path, default=None,
                           help='Vorgabe: neben dem Manifest (lagenschau_<Kürzel>.json)')
            u.add_argument('--ueberschreiben', action='store_true')
        if name == 'ziehen':
            u.add_argument('--klasse', required=True, choices=LAGEN_KLASSEN)
            u.add_argument('--drehbereich-frei', choices=('ja', 'nein'), default=None)
            u.add_argument('--nummer', type=int, default=0)
        if name == 'rauschprobe':
            u.add_argument('--anzahl', type=int, default=50)
            u.add_argument('--scans', type=int, default=10)
            u.add_argument('--rauschen', type=float, default=None)
            u.add_argument('--ausgabe', type=Path, default=None)
    a = p.parse_args(argv)
    if a.befehl == 'rechnen':
        ziel = a.ausgabe or rs.lagenschau_pfad(a.manifest)
        if ziel.exists() and not a.ueberschreiben:
            print(f'{ziel} gibt es schon (--ueberschreiben)', file=sys.stderr)
            return 3
        schau = lagenschau(a.manifest, ziel, a.prozesse, a.raster, a.blickrichtungen)
        print(json.dumps(schau['bericht'], ensure_ascii=False, indent=1))
        return 0
    pfad = rs.lagenschau_pfad(a.manifest)
    if not pfad.is_file():
        print(f'{pfad} fehlt (erst „rechnen“)', file=sys.stderr)
        return 3
    schau = laden(pfad)
    if a.befehl == 'pruefen':
        alt = veraltet(schau, rs.lade_manifest(a.manifest))
        print(f'{pfad.name}: ' + ('aktuell' if not alt else 'VERALTET: ' + ', '.join(alt)))
        return 0 if not alt else 1
    if a.befehl == 'bericht':
        print(json.dumps(bericht(schau), ensure_ascii=False, indent=1))
        return 0
    if a.befehl == 'ziehen':
        frei = None if a.drehbereich_frei is None else a.drehbereich_frei == 'ja'
        try:
            print(json.dumps(ort_ziehen(schau, a.klasse, frei, a.nummer)))
        except ValueError as fehler:
            print(str(fehler), file=sys.stderr)
            return 1
        return 0
    probe = rauschprobe(a.manifest, schau, a.anzahl, a.scans, a.rauschen)
    text = json.dumps(probe, ensure_ascii=False, indent=1)
    if a.ausgabe is not None:
        a.ausgabe.write_text(text + '\n', encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())

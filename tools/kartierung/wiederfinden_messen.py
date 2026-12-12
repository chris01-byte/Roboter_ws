#!/usr/bin/env python3
"""Wiederfinden auf einer gespeicherten Handkarte messen, ohne Antrieb (Stufe K-6a).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md).
Bevor Amadeus nach Karte fährt (K-6), muss er sich auf der Karte eindeutig
wiederfinden. Dieses Werkzeug misst das mit demselben Vollscan-Abgleich wie
die automatische Initialisierung (``robot_navigation.global_scan_matcher``,
Grenzen wie ``global_scan_localizer``: Score ≥ 0,85, Wandtreffer ≥ 0,85,
Abstand zum Zweitbesten ≥ 1,15, zwei aufeinanderfolgende angenommene Treffer
höchstens 0,20 m und 8° auseinander, bis zu 5 Versuche) und spielt dessen
Versuchsregel nach: Ob und bei welchem Versuch die Initialisierung freigeben
würde, und **in welchem Raum** der Treffer laut Raumspeicher liegt.

Nur lesen: Es veröffentlicht nichts (kein ``/initialpose``, kein map->odom,
keine Fahrbefehle). Es gibt **keine Koordinaten** aus, nur Raumnamen, Gütewerte,
Abstände und Zeiten (keine Wohnungsdaten in Berichte, AGENTS.md §2.5).

Voraussetzung: ``start_karte_ansehen.sh --laser`` läuft (Kartenserver mit der
Fassung, Raumspeicher, Laser, ``/scan_normiert``, TF base_link -> laser_frame).

Aufruf:
    python3 tools/kartierung/wiederfinden_messen.py --raum Küche
    python3 tools/kartierung/wiederfinden_messen.py --fahrziele

Rückgabe: 0 eindeutig (und im genannten Raum), 1 nicht eindeutig oder anderer
Raum, 3 Daten fehlen.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
import time
from typing import Optional, Sequence

import numpy as np

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
# Der Abgleich ist reines numpy (+ scipy); aus dem Arbeitsstand, wie die
# übrigen Werkzeuge hier, damit er unabhängig vom installierten Stand ist.
_PAKET = REPO / 'src' / 'robot_navigation'
if str(_PAKET) not in sys.path:
    sys.path.insert(0, str(_PAKET))

from robot_navigation.global_scan_matcher import (  # noqa: E402
    MapScorer, result_is_accepted, scan_candidates_consistent, search_global_pose)

# Grenzen wie die Vorgaben von global_scan_localizer (Test prüft die Gleichheit)
MINDEST_SCORE = 0.85
MINDEST_WANDTREFFER = 0.85
MINDEST_ABSTAND = 1.15
KONSENS_POSITION_M = 0.20
KONSENS_WINKEL_GRAD = 8.0
MINDEST_SCANPUNKTE = 400
ERFORDERLICH_EINIG = 2
HOECHSTENS_VERSUCHE = 5
# Freiraum, den der Planer um ein Fahrziel braucht (robot_radius in
# nav2_params_real.yaml); nur zur Einordnung, kein Gütebeleg.
ROBOTERRADIUS_M = 0.28

OK, NICHT_EINDEUTIG, DATEN_FEHLEN = 0, 1, 3


def zahl(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


# ---------------------------------------------------------------------------
#  Rein rechnende Teile (ohne ROS, getestet)
# ---------------------------------------------------------------------------

def scan_punkte(ranges: Sequence[float], angle_min: float, angle_increment: float,
                range_min: float, range_max: float) -> np.ndarray:
    """Gültige Laserpunkte (x, y) im Laserrahmen, wie global_scan_localizer.scan_points."""
    r = np.asarray(ranges, dtype=np.float64)
    winkel = float(angle_min) + np.arange(r.size, dtype=np.float64) * float(angle_increment)
    gueltig = np.isfinite(r) & (r >= float(range_min)) & (r <= float(range_max))
    return np.column_stack((r[gueltig] * np.cos(winkel[gueltig]),
                            r[gueltig] * np.sin(winkel[gueltig])))


def im_polygon(x: float, y: float, polygon: Sequence[tuple[float, float]]) -> bool:
    """Strahlverfahren; Punkte auf dem Rand zählen nicht sicher als innen."""
    innen = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            schnitt = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < schnitt:
                innen = not innen
    return innen


def raeume_aus_status(status: Optional[dict]) -> list[dict]:
    """Räume (Name, Polygon, Fahrziel) aus /semantic_map/status_json."""
    karte = (status or {}).get('semantic_map') or {}
    raeume = []
    for raum in karte.get('rooms') or []:
        try:
            polygon = [(float(p['x']), float(p['y'])) for p in raum.get('polygon') or []]
        except (KeyError, TypeError, ValueError):
            continue
        if len(polygon) < 3:
            continue
        ziel = raum.get('navigation_goal')
        raeume.append({'name': str(raum.get('name')), 'polygon': polygon,
                       'ziel': ziel if isinstance(ziel, dict) else None})
    return raeume


def raeume_bei(x: float, y: float, raeume: Sequence[dict]) -> list[str]:
    """Namen aller Räume, in deren Fläche (x, y) liegt (an Türen können sie überlappen)."""
    return [r['name'] for r in raeume if im_polygon(x, y, r['polygon'])]


def raum_text(namen: Sequence[str]) -> str:
    if not namen:
        return 'in keinem benannten Raum'
    if len(namen) > 1:
        return 'in mehreren Räumen: ' + ', '.join(namen)
    return namen[0]


def raum_von(x: float, y: float, raeume: Sequence[dict]) -> str:
    return raum_text(raeume_bei(x, y, raeume))


def gleicher_name(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def nachspielen(versuche: Sequence) -> tuple[Optional[int], Optional[object]]:
    """Versuchsregel von global_scan_localizer: (Versuch der Freigabe, Treffer) oder (None, None).

    ``versuche``: je Versuch ein SearchResult oder ein Fehlertext. Abgelehnte
    oder gescheiterte Versuche lassen den Kandidaten stehen; ein angenommener,
    aber widersprüchlicher Treffer ersetzt ihn (Zählung wieder 1); Freigabe bei
    ERFORDERLICH_EINIG einigen angenommenen Treffern nacheinander.
    """
    kandidat, einig = None, 0
    for nummer, v in enumerate(versuche[:HOECHSTENS_VERSUCHE], 1):
        if isinstance(v, str):
            continue
        ok, _ = result_is_accepted(v, minimum_score=MINDEST_SCORE,
                                   minimum_endpoint_ratio=MINDEST_WANDTREFFER,
                                   minimum_score_ratio=MINDEST_ABSTAND)
        if not ok:
            continue
        bester = v.best
        if kandidat is None or not scan_candidates_consistent(
                kandidat, bester, maximum_position_error_m=KONSENS_POSITION_M,
                maximum_yaw_error_rad=math.radians(KONSENS_WINKEL_GRAD)):
            kandidat, einig = bester, 1
        else:
            kandidat, einig = bester, einig + 1
        if einig >= ERFORDERLICH_EINIG:
            return nummer, kandidat
    return None, None


def bewerte(versuche: Sequence, raeume: Sequence[dict],
            raum_erwartet: Optional[str]) -> tuple[int, list[str]]:
    """Versuche an einem Ort -> (Rückgabe, Zeilen ohne Koordinaten).

    EINDEUTIG nur, wenn die Initialisierung freigeben würde, der freigegebene
    Treffer im genannten Raum liegt und kein angenommener Treffer in einem
    anderen Raum lag.
    """
    zeilen, gruende = [], []
    angenommen_raeume: list[list[str]] = []
    vorher = None
    for nummer, v in enumerate(versuche, 1):
        if isinstance(v, str):
            zeilen.append(f'Versuch {nummer}: keine Hypothese ({v})')
            continue
        bester = v.best
        ok, warum = result_is_accepted(
            v, minimum_score=MINDEST_SCORE, minimum_endpoint_ratio=MINDEST_WANDTREFFER,
            minimum_score_ratio=MINDEST_ABSTAND)
        namen = raeume_bei(bester.x_m, bester.y_m, raeume)
        teil = (f'Versuch {nummer}: Score {zahl(bester.score)}, Wandtreffer '
                f'{zahl(100 * bester.endpoint_within_0_15_m_ratio, 1)} %, Abstand zum '
                f'Zweitbesten {zahl(v.score_ratio)}, Raum laut Karte: {raum_text(namen)}')
        if not ok:
            teil += ' – NICHT ANGENOMMEN: ' + '; '.join(warum)
        else:
            angenommen_raeume.append(namen)
            if vorher is not None:
                abstand = math.hypot(bester.x_m - vorher.x_m, bester.y_m - vorher.y_m)
                winkel = math.degrees(abs(math.atan2(math.sin(bester.yaw_rad - vorher.yaw_rad),
                                                     math.cos(bester.yaw_rad - vorher.yaw_rad))))
                teil += f'; zum vorigen angenommenen Treffer {zahl(abstand)} m, {zahl(winkel, 1)}°'
            vorher = bester
        zeilen.append(teil)
    freigabe, treffer = nachspielen(versuche)
    if freigabe is None:
        zeilen.append(f'Initialisierung: keine Freigabe nach {len(versuche)} Versuchen')
        gruende.append('keine Freigabe')
        frei_namen: list[str] = []
    else:
        frei_namen = raeume_bei(treffer.x_m, treffer.y_m, raeume)
        zeilen.append(f'Initialisierung: Freigabe bei Versuch {freigabe}, Raum laut Karte: '
                      f'{raum_text(frei_namen)}')
    if raum_erwartet is not None and freigabe is not None and not any(
            gleicher_name(n, raum_erwartet) for n in frei_namen):
        gruende.append(f'anderer Raum als genannt ({raum_erwartet})')
    fremd = sorted({n for namen in angenommen_raeume for n in namen
                    if raum_erwartet is not None and not gleicher_name(n, raum_erwartet)
                    and len(namen) == 1})
    if fremd:
        gruende.append('angenommener Treffer in anderem Raum: ' + ', '.join(fremd))
    if any(not namen for namen in angenommen_raeume):
        gruende.append('angenommener Treffer in keinem benannten Raum')
    if gruende:
        zeilen.append('ERGEBNIS: NICHT EINDEUTIG – ' + '; '.join(gruende))
        return NICHT_EINDEUTIG, zeilen
    zusatz = f' (genannt: {raum_erwartet})' if raum_erwartet is not None else ''
    zeilen.append(f'ERGEBNIS: EINDEUTIG, Raum laut Karte: {raum_text(frei_namen)}{zusatz}')
    return OK, zeilen


def freiraum_m(scorer: MapScorer, x: float, y: float) -> Optional[float]:
    """Abstand von (x, y) zur nächsten nicht freien Zelle (belegt oder unbekannt)."""
    zeilen, spalten, innen = scorer.world_to_grid_arrays(np.asarray([x]), np.asarray([y]))
    if not bool(innen[0]):
        return None
    if scorer.grid[zeilen[0], spalten[0]] != 0:
        return 0.0
    return float(scorer.clearance[zeilen[0], spalten[0]])


def pruefe_fahrziele(raeume: Sequence[dict], scorer: MapScorer) -> list[str]:
    """Je Raum: Fahrziel da? Im eigenen Raum? Freiraum am Ziel (ohne Koordinaten)."""
    if not raeume:
        return ['Keine Räume im Raumspeicher.']
    zeilen = []
    for raum in raeume:
        ziel = raum['ziel']
        if not ziel:
            zeilen.append(f'{raum["name"]}: kein Fahrziel')
            continue
        try:
            x, y = float(ziel['x']), float(ziel['y'])
        except (KeyError, TypeError, ValueError):
            zeilen.append(f'{raum["name"]}: Fahrziel ungültig')
            continue
        innen = im_polygon(x, y, raum['polygon'])
        frei = freiraum_m(scorer, x, y)
        teil = (f'{raum["name"]}: Fahrziel da, {"im" if innen else "NICHT im"} eigenen Raum, '
                + ('außerhalb der Karte' if frei is None else
                   f'Abstand zum nächsten Hindernis oder Unbekannten {zahl(frei)} m'))
        if frei is not None and frei < ROBOTERRADIUS_M:
            teil += f' – ENG (Roboterradius {zahl(ROBOTERRADIUS_M)} m)'
        zeilen.append(teil)
    return zeilen


def scorer_aus_karte(breite: int, hoehe: int, daten: Sequence[int], aufloesung: float,
                     ursprung_x: float, ursprung_y: float, ursprung_yaw: float) -> MapScorer:
    if breite <= 0 or hoehe <= 0 or len(daten) != breite * hoehe:
        raise ValueError('Kartenabmessungen oder Kartendaten sind ungültig')
    return MapScorer(np.asarray(daten, dtype=np.int16).reshape(hoehe, breite),
                     float(aufloesung), float(ursprung_x), float(ursprung_y),
                     float(ursprung_yaw))


# ---------------------------------------------------------------------------
#  ROS-Teil (nur lesen)
# ---------------------------------------------------------------------------

def _gier(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--raum', help='Raum, in dem Amadeus laut Christopher steht')
    p.add_argument('--fahrziele', action='store_true',
                   help='nur die Fahrziele der Räume prüfen (keine Ortssuche)')
    p.add_argument('--versuche', type=int, default=HOECHSTENS_VERSUCHE,
                   help='höchstens so viele Versuche (wie die Initialisierung: 5)')
    p.add_argument('--abstand', type=float, default=2.0,
                   help='Sekunden zwischen den Versuchen (wie die Initialisierung: 2)')
    p.add_argument('--timeout', type=float, default=20.0)
    a = p.parse_args(argv)
    if not 2 <= a.versuche <= HOECHSTENS_VERSUCHE or not math.isfinite(a.timeout) \
            or a.timeout <= 0:
        p.error(f'--versuche 2 bis {HOECHSTENS_VERSUCHE}, --timeout positiv')

    import json

    import rclpy
    from nav_msgs.msg import OccupancyGrid
    from rclpy.duration import Duration
    from rclpy.qos import (DurabilityPolicy, QoSProfile, ReliabilityPolicy,
                           qos_profile_sensor_data)
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import String
    from tf2_ros import Buffer, TransformException, TransformListener

    rclpy.init(args=None)
    knoten = rclpy.create_node('wiederfinden_messen')
    fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                      durability=DurabilityPolicy.TRANSIENT_LOCAL)
    stand = {'karte': None, 'scan': None, 'raeume': None, 'speicher': None}

    def raumstatus(m):
        try:
            stand['raeume'] = json.loads(m.data)
        except (ValueError, RecursionError):
            pass

    def kartenstatus(m):
        try:
            stand['speicher'] = json.loads(m.data)
        except (ValueError, RecursionError):
            pass

    knoten.create_subscription(OccupancyGrid, '/map', lambda m: stand.__setitem__('karte', m), fest)
    knoten.create_subscription(LaserScan, '/scan_normiert',
                               lambda m: stand.__setitem__('scan', m), qos_profile_sensor_data)
    knoten.create_subscription(String, '/semantic_map/status_json', raumstatus, fest)
    knoten.create_subscription(String, '/robot_map_manager/status_json', kartenstatus, fest)
    tf = Buffer()
    TransformListener(tf, knoten)

    def warten(bedingung, sekunden):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende and not bedingung():
            rclpy.spin_once(knoten, timeout_sec=0.1)
        return bedingung()

    try:
        def gebunden():
            sem = (stand['raeume'] or {}).get('semantic_map') or {}
            sp = ((stand['speicher'] or {}).get('map') or {}).get('summary') or {}
            fp = (sem.get('map_ref') or {}).get('fingerprint')
            return bool(sem.get('editable')) and fp is not None and fp == sp.get('fingerprint')

        noetig = (lambda: stand['karte'] is not None and stand['raeume'] is not None
                  and stand['speicher'] is not None)
        # erst alle Daten, dann bis zum Ende der Wartezeit auf die Bindung warten
        if warten(noetig, a.timeout):
            warten(gebunden, a.timeout)
        if not noetig():
            fehlt = [n for n in ('karte', 'raeume', 'speicher') if stand[n] is None]
            print('DATEN FEHLEN: ' + ', '.join(fehlt) + ' (läuft start_karte_ansehen.sh --laser?)')
            return DATEN_FEHLEN
        karte = stand['karte']
        info = karte.info
        scorer = scorer_aus_karte(int(info.width), int(info.height), karte.data,
                                  info.resolution, info.origin.position.x,
                                  info.origin.position.y, _gier(info.origin.orientation))
        sem = (stand['raeume'] or {}).get('semantic_map') or {}
        sp = ((stand['speicher'] or {}).get('map') or {}).get('summary') or {}
        fp_raeume = str((sem.get('map_ref') or {}).get('fingerprint'))[:12]
        fp_karte = str(sp.get('fingerprint'))[:12]
        raeume = raeume_aus_status(stand['raeume'])
        print(f'Karte {info.width} × {info.height} Zellen, Raster '
              f'{zahl(100 * info.resolution, 1)} cm; '
              f'Kartenspeicher {fp_karte}, Raumspeicher {fp_raeume} '
              f'(bearbeitbar {sem.get("editable")}), Räume: '
              + (', '.join(r['name'] for r in raeume) or 'keine'))
        if fp_karte != fp_raeume or not sem.get('editable'):
            print('DATEN FEHLEN: Raumspeicher ist nicht an die gezeigte Karte gebunden.')
            return DATEN_FEHLEN
        if a.fahrziele:
            for zeile in pruefe_fahrziele(raeume, scorer):
                print(zeile)
            return OK

        versuche = []
        for nummer in range(a.versuche):
            if nummer:
                warten(lambda: False, a.abstand)
            stand['scan'] = None
            if not warten(lambda: stand['scan'] is not None, a.timeout):
                print('DATEN FEHLEN: kein Scan auf /scan_normiert (Laser?)')
                return DATEN_FEHLEN
            scan = stand['scan']
            try:
                # Der Listener empfängt nur, während dieser Knoten dreht (kein eigener
                # Faden); deshalb drehend warten, bis die Montagepose (/tf_static) da ist.
                # K-6a: dreimal „base_link … does not exist“ beim ersten Aufruf.
                warten(lambda: tf.can_transform('base_link', scan.header.frame_id, Time()),
                       a.timeout)
                lt = tf.lookup_transform('base_link', scan.header.frame_id, Time(),
                                         timeout=Duration(seconds=0.0))
            except TransformException as fehler:
                print(f'DATEN FEHLEN: TF base_link -> {scan.header.frame_id}: {fehler}')
                return DATEN_FEHLEN
            punkte = scan_punkte(scan.ranges, scan.angle_min, scan.angle_increment,
                                 scan.range_min, scan.range_max)
            if punkte.shape[0] < MINDEST_SCANPUNKTE:
                print(f'DATEN FEHLEN: nur {punkte.shape[0]} gültige Scanpunkte')
                return DATEN_FEHLEN
            beginn = time.monotonic()
            try:
                ergebnis = search_global_pose(
                    scorer, punkte, laser_translation_x=float(lt.transform.translation.x),
                    laser_translation_y=float(lt.transform.translation.y),
                    laser_yaw_rad=_gier(lt.transform.rotation))
            except (RuntimeError, ValueError) as fehler:
                ergebnis = str(fehler)
            print(f'Versuch {nummer + 1}: {punkte.shape[0]} Punkte, Suche '
                  f'{zahl(time.monotonic() - beginn, 1)} s')
            versuche.append(ergebnis)
            if nachspielen(versuche)[0] is not None:
                break                         # die Initialisierung hätte hier freigegeben
        code, zeilen = bewerte(versuche, raeume, a.raum)
        for zeile in zeilen:
            print(zeile)
        return code
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Prüft eine Fassung aus dem Kartenspeicher, bevor „Karte ansehen“ sie zeigt.

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md).
Liest nur Dateien; startet nichts und ändert nichts.

Was geprüft wird:
1. Die Fassung stammt aus dem Kartenspeicher (``NAME/VERSION`` mit
   ``metadata.json``), nicht aus einer beliebigen Datei.
2. Der Kartenserver wird sie mit **genau** dem Fingerabdruck veröffentlichen,
   unter dem sie gespeichert ist. Nur dann hängen die Räume an ihr. Dazu wird
   das Laden des Kartenservers (Modus trinary) nachgebildet und der
   Fingerabdruck mit derselben Funktion wie im Kartenspeicher berechnet.
3. Die Schwellwerte der Kartendatei sind sicher (``karte_fuer_nav2_pruefen``).
4. Kein anderer Start läuft (Antrieb, Laser, SLAM, Nav2, Kartenserver,
   Kartenspeicher, Raumspeicher, Verbindung zur App, ``ros2 launch``).

Aufruf:
    python3 karte_ansehen_pruefen.py --liste      # Fassungen, Fläche, Räume
    python3 karte_ansehen_pruefen.py AUSWAHL      # prüfen; letzte Zeile: KARTE <pfad>
    python3 karte_ansehen_pruefen.py --laeuft     # was läuft? Rückgabe 0 = nichts
    python3 karte_ansehen_pruefen.py --dauerteil … # dasselbe neben dem App-Betrieb

AUSWAHL: ``NAME/VERSION``, der Pfad zum Versionsordner oder zur ``map.yaml``
darin, oder die ersten mindestens 8 Zeichen des Fingerabdrucks.

Rückgabe: 0 gut, 1 Karte ungeeignet, 2 ein anderer Start läuft, 3 Aufruf oder
Auswahl falsch.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for pfad in (HIER, REPO / 'src' / 'amadeus_map_identity'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

from amadeus_map_identity import (  # noqa: E402
    MapIdentityError, compact_occupancy_cells, map_snapshot_fingerprint)
from karte_fuer_nav2_pruefen import MapCheckError, check_map, read_pgm  # noqa: E402

KARTENSPEICHER = Path('~/.local/share/amadeus/maps')
RAUMSPEICHER = Path('~/.local/share/amadeus/semantic_maps')
MAX_METADATEN_BYTES = 64 * 1024

OK, UNGEEIGNET, LAEUFT, AUFRUF = 0, 1, 2, 3

# Pakete, deren Knoten neben „Karte ansehen“ nicht laufen dürfen. Erkannt wird
# nur an der ausführbaren Datei bzw. dem Skriptpfad (argv[0]/argv[1]), nie an
# losen Wörtern einer Shell-Kommandozeile (siehe roboterknoten.py).
FREMDE_PAKETE = (
    'base_hardware', 'ldlidar_stl_ros2', 'slam_toolbox', 'rtabmap_slam',
    'nav2_map_server', 'nav2_amcl', 'nav2_controller', 'nav2_planner',
    'nav2_bt_navigator', 'nav2_lifecycle_manager', 'nav2_collision_monitor',
    'explore', 'robot_navigation', 'amadeus_lidar_bringup', 'depthai_ros_driver',
    'vl53_near_field', 'mission_manager', 'bt_orchestrator', 'joy',
    'teleop_twist_joy', 'rosbridge_server', 'robot_map_manager',
    'semantic_map_manager', 'robot_state_estimation',
    # Komponentencontainer (Kamera u. a.) und übrige Knoten der vorhandenen Starts
    'rclcpp_components', 'robot_bringup', 'smartphone_gui', 'safety_monitor',
    'semantic_perception', 'robot_localization', 'robot_face', 'tf2_ros',
    'nav2_velocity_smoother', 'nav2_behaviors', 'nav2_smoother',
    'nav2_waypoint_follower', 'rtabmap_odom', 'rtabmap_util', 'rtabmap_sync',
)

# Startdateien der Handkartierung; erkannt auch, wenn sie ohne das
# ros2-Kommando laufen (python -c mit dem Pfad, wie in den Proben).
EIGENE_STARTS = ('karte_ansehen', 'kartiersitzung', 'app_dienste', 'app_betrieb',
                 'wiederfinden_messen', 'anlernen')
KARTIERDIENST = 'kartierdienst.py'
# Der App-Betrieb (Dauerteil, app_betrieb.launch.py): Verbindung zur App,
# Kartenspeicher, Raumspeicher und Kartierdienst laufen dauerhaft. Mit
# ``erlaubt=DAUERTEIL`` gelten sie nicht als „läuft schon etwas“, aber nur je
# einmal; alles andere wird weiter erkannt.
DAUERTEIL = ('Start app_betrieb', 'Kartierdienst', 'robot_map_manager',
             'semantic_map_manager', 'rosbridge_server')


class Abbruch(Exception):
    def __init__(self, text: str, code: int) -> None:
        super().__init__(text)
        self.code = code


@dataclass(frozen=True)
class Fassung:
    name: str
    version: str
    ordner: Path
    metadaten: dict

    @property
    def fingerabdruck(self) -> str:
        return str(self.metadaten.get('fingerprint', ''))

    @property
    def karte(self) -> Path:
        return self.ordner / 'map.yaml'


def _komma(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def fassungen(wurzel: Path) -> list[Fassung]:
    """Alle Fassungen im Kartenspeicher, älteste zuerst."""
    gefunden: list[Fassung] = []
    if not wurzel.is_dir():
        return gefunden
    for name_ordner in sorted(wurzel.iterdir()):
        if (name_ordner.name.startswith('.') or name_ordner.is_symlink()
                or not name_ordner.is_dir()):
            continue
        for ordner in sorted(name_ordner.iterdir()):
            meta = ordner / 'metadata.json'
            if (ordner.is_symlink() or not ordner.is_dir() or meta.is_symlink()
                    or not meta.is_file() or meta.stat().st_size > MAX_METADATEN_BYTES):
                continue
            try:
                daten = json.loads(meta.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if (isinstance(daten, dict) and daten.get('name') == name_ordner.name
                    and daten.get('version') == ordner.name
                    and re.fullmatch(r'[0-9a-f]{64}', str(daten.get('fingerprint', '')))):
                gefunden.append(Fassung(name_ordner.name, ordner.name, ordner, daten))
    return sorted(gefunden, key=lambda f: (f.version, f.name))


def waehle(auswahl: str, wurzel: Path) -> Fassung:
    """Genau eine Fassung zur Auswahl; sonst Abbruch mit Grund."""
    alle = fassungen(wurzel)
    if not alle:
        raise Abbruch(f'Im Kartenspeicher {wurzel} liegt keine Fassung.', AUFRUF)
    if re.fullmatch(r'[0-9a-f]{8,64}', auswahl):
        treffer = [f for f in alle if f.fingerabdruck.startswith(auswahl)]
        abdruecke = {f.fingerabdruck for f in treffer}
        if len(abdruecke) == 1:
            return treffer[-1]          # gleicher Inhalt: die neueste Fassung
        if len(abdruecke) > 1:
            raise Abbruch(f'Fingerabdruck „{auswahl}“ ist nicht eindeutig '
                          f'({len(abdruecke)} Karten).', AUFRUF)
    pfad = Path(auswahl).expanduser()
    if pfad.exists():
        if pfad.is_symlink():
            raise Abbruch('Symbolische Links werden nicht angenommen.', AUFRUF)
        ordner = pfad.parent if pfad.is_file() else pfad
        if pfad.is_file() and pfad.name != 'map.yaml':
            raise Abbruch('Als Datei wird nur die map.yaml einer Fassung angenommen.',
                          AUFRUF)
        echt = ordner.resolve(strict=True)
        for fassung in alle:
            if fassung.ordner.resolve(strict=True) == echt:
                return fassung
        raise Abbruch(f'{auswahl} ist keine Fassung aus dem Kartenspeicher {wurzel}.',
                      AUFRUF)
    teile = auswahl.strip('/').split('/')
    if len(teile) == 2:
        for fassung in alle:
            if (fassung.name, fassung.version) == tuple(teile):
                return fassung
    raise Abbruch(f'Keine Fassung „{auswahl}“ im Kartenspeicher {wurzel} '
                  '(--liste zeigt alle).', AUFRUF)


def _quaternion_wie_tf2(gier: float) -> tuple[float, float, float, float]:
    """tf2::Quaternion::setRPY(0, 0, gier), Formel und Reihenfolge wie dort."""
    cy, sy = math.cos(gier * 0.5), math.sin(gier * 0.5)
    cp, sp = math.cos(0.0 * 0.5), math.sin(0.0 * 0.5)
    cr, sr = math.cos(0.0 * 0.5), math.sin(0.0 * 0.5)
    return (sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
            cr * cp * cy + sr * sp * sy)


def als_float32(wert: float) -> float:
    """Wie ein Wert nach dem Weg durch ein float32-Feld einer ROS-Nachricht aussieht."""
    return struct.unpack('<f', struct.pack('<f', wert))[0]


def _skalare(text: str) -> dict:
    """Rohe Skalare der obersten Ebene (Text), Listen als Liste von Texten.

    yaml.safe_load macht aus „-0“ die Ganzzahl 0 und verliert so das
    Vorzeichen; yaml-cpp im Kartenserver liest „-0“ als double -0.0, und der
    Fingerabdruck unterscheidet beide (Gegenprüfung 05.12.2026).
    """
    knoten = yaml.compose(text)
    werte = {}
    if not isinstance(knoten, yaml.MappingNode):
        return werte
    for schluessel, wert in knoten.value:
        if isinstance(wert, yaml.ScalarNode):
            werte[schluessel.value] = wert.value
        elif isinstance(wert, yaml.SequenceNode):
            werte[schluessel.value] = [w.value for w in wert.value
                                       if isinstance(w, yaml.ScalarNode)]
    return werte


def fingerabdruck_nach_laden(karte: Path, frame_id: str = 'map') -> tuple[str, int, int]:
    """Fingerabdruck der /map, die der Kartenserver aus dieser Datei macht.

    Bildet ``nav2_map_server`` (map_io, Modus trinary) nach: Helligkeit
    ``p / maxval``, Belegung ``1 - Helligkeit`` (ohne negate), oberste Bildzeile
    = höchste Kartenzeile, Ursprung ``[x, y, gier]`` mit z = 0 und
    ``setRPY(0, 0, gier)``. Die Rasterweite ist in ``nav_msgs/MapMetaData``
    ein float32; der Kartenspeicher sieht sie also gerundet (Probe vom
    05.12.2026: 0,05 als double ergab einen anderen Fingerabdruck).
    """
    try:
        text = karte.read_text(encoding='utf-8')
        daten = yaml.safe_load(text)
        roh = _skalare(text)
    except (OSError, UnicodeError, yaml.YAMLError) as fehler:
        raise Abbruch(f'map.yaml unlesbar: {fehler}', UNGEEIGNET) from fehler
    if not isinstance(daten, dict) or daten.get('image') != 'map.pgm':
        raise Abbruch('map.yaml der Fassung verweist nicht auf map.pgm.', UNGEEIGNET)
    if daten.get('mode', 'trinary') != 'trinary' or daten.get('negate', 0) not in (0, False):
        raise Abbruch('Nur mode trinary ohne negate wird gezeigt.', UNGEEIGNET)
    try:
        aufloesung = als_float32(float(roh['resolution']))
        frei = float(roh['free_thresh'])
        belegt = float(roh['occupied_thresh'])
        x, y, gier = (float(w) for w in roh['origin'])
    except (KeyError, TypeError, ValueError) as fehler:
        raise Abbruch(f'map.yaml unvollständig: {fehler}', UNGEEIGNET) from fehler
    try:
        breite, hoehe, maxval, pixel = read_pgm(karte.parent / 'map.pgm')
    except (OSError, MapCheckError) as fehler:
        raise Abbruch(f'map.pgm unlesbar: {fehler}', UNGEEIGNET) from fehler
    zellen = bytearray(breite * hoehe)
    for bild_y in range(hoehe):
        ziel = (hoehe - bild_y - 1) * breite
        quelle = bild_y * breite
        for spalte in range(breite):
            belegung = 1.0 - pixel[quelle + spalte] / maxval
            if belegt < belegung:
                wert = 100
            elif belegung < frei:
                wert = 0
            else:
                wert = 255                # ROS unbekannt (-1)
            zellen[ziel + spalte] = wert
    try:
        kompakt = compact_occupancy_cells(cells=bytes(zellen), cell_count=breite * hoehe)
        abdruck = map_snapshot_fingerprint(
            width=breite, height=hoehe, resolution=aufloesung, frame_id=frame_id,
            origin=(x, y, 0.0, *_quaternion_wie_tf2(gier)), compact_cells=kompakt)
    except MapIdentityError as fehler:
        raise Abbruch(f'Fingerabdruck nicht berechenbar: {fehler}', UNGEEIGNET) from fehler
    return abdruck, breite, hoehe


def raeume(raumspeicher: Path, fingerabdruck: str) -> Optional[list[str]]:
    """Namen der Räume zu diesem Fingerabdruck; None ohne Raumablage."""
    datei = raumspeicher / fingerabdruck / 'current.json'
    if not datei.is_file() or datei.is_symlink():
        return None
    try:
        daten = json.loads(datei.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    liste = daten.get('rooms') if isinstance(daten, dict) else None
    return [str(r.get('name')) for r in liste if isinstance(r, dict)] if isinstance(
        liste, list) else []


def _argumente(pid: str, proc: Path) -> list[str]:
    try:
        roh = (proc / pid / 'cmdline').read_bytes()
    except OSError:
        return []
    return [teil.decode('utf-8', 'replace') for teil in roh.split(b'\0') if teil]


def _bezeichnung(argv: list[str]) -> Optional[str]:
    """Was dieser Prozess ist, oder None, wenn er nicht stört."""
    kopf = argv[:2]
    paket = next((p for p in FREMDE_PAKETE
                  if any(f'/lib/{p}/' in teil for teil in kopf)), None)
    if paket:
        return paket
    if len(argv) > 1 and argv[1].endswith('/' + KARTIERDIENST):
        # Der Beobachter (--beobachten) liest nur und ist kein zweiter Dienst.
        return None if '--beobachten' in argv[2:] else 'Kartierdienst'
    # Starts der Handkartierung, auch ohne ros2-Kommando (Probe)
    start = next((name for name in EIGENE_STARTS for teil in argv[1:]
                  if teil.endswith(f'/{name}.launch.py') and ' ' not in teil), None)
    if start:
        return f'Start {start}'
    ros2 = len(argv) > 2 and os.path.basename(argv[1]) == 'ros2'
    if ros2 and argv[2] == 'launch':
        # auch in Paketform: ros2 launch robot_bringup app_betrieb.launch.py
        start = next((name for name in EIGENE_STARTS if f'{name}.launch.py' in argv[3:5]), None)
        if start:
            return f'Start {start}'
    if ros2 and argv[2] in ('launch', 'run'):
        return f'ros2 {argv[2]}'
    if ros2 and argv[2:4] == ['topic', 'pub']:
        return 'ros2 topic pub'          # z. B. eine vergessene Testsendung auf /cmd_vel
    return None


def laufende(proc: Path = Path('/proc'), erlaubt=()) -> list[str]:
    """Andere Starts, die neben „Karte ansehen“ und der Kartiersitzung nicht laufen dürfen.

    ``erlaubt``: Bezeichnungen, die je einmal laufen dürfen (z. B. DAUERTEIL);
    ein zweites Exemplar wird gemeldet.
    """
    eigen = {str(os.getpid()), str(os.getppid())}
    funde = []
    gesehen: dict[str, int] = {}
    try:
        eintraege = [e.name for e in proc.iterdir() if e.name.isdigit()]
    except OSError:
        return funde
    for pid in sorted(eintraege, key=int):
        if pid in eigen:
            continue
        argv = _argumente(pid, proc)
        if not argv:
            continue
        name = _bezeichnung(argv)
        if name is None:
            continue
        if name in erlaubt:
            gesehen[name] = gesehen.get(name, 0) + 1
            if gesehen[name] == 1:
                continue
            name = f'{name} (zweites Mal neben dem App-Betrieb)'
        funde.append(f'PID {pid}: {name}')
    return funde


def dauerteil_fehlt(proc: Path = Path('/proc')) -> list[str]:
    """Welche Teile des App-Betriebs nicht laufen (leer: er läuft vollständig)."""
    da = set()
    try:
        eintraege = [e.name for e in proc.iterdir() if e.name.isdigit()]
    except OSError:
        return list(DAUERTEIL)
    for pid in eintraege:
        argv = _argumente(pid, proc)
        if argv:
            da.add(_bezeichnung(argv))
    return [teil for teil in DAUERTEIL if teil not in da]


def pruefe(auswahl: str, kartenspeicher: Path, raumspeicher: Path,
           proc: Path = Path('/proc'), dauerteil: bool = False) -> list[str]:
    """Prüft und gibt die Zeilen für den Menschen zurück; letzte Zeile KARTE <pfad>.

    ``dauerteil``: Der App-Betrieb läuft und bleibt; er muss vollständig laufen
    und darf daneben stehen (Start dann mit ``app_dienste:=false``).
    """
    if dauerteil:
        fehlt = dauerteil_fehlt(proc)
        if fehlt:
            raise Abbruch('Der App-Betrieb läuft nicht vollständig, es fehlt: '
                          + ', '.join(fehlt), AUFRUF)
    fassung = waehle(auswahl, kartenspeicher)
    zeilen = [f'Fassung: {fassung.name}/{fassung.version} '
              f'(gespeichert {fassung.metadaten.get("saved_at", "?")})']
    if fassung.metadaten.get('frame_id') != 'map':
        raise Abbruch(f'Rahmen „{fassung.metadaten.get("frame_id")}“ statt „map“; der '
                      'Kartenserver veröffentlicht in „map“.', UNGEEIGNET)
    try:
        statistik = check_map(fassung.karte)
    except MapCheckError as fehler:
        raise Abbruch(f'Kartenprüfung: {fehler}', UNGEEIGNET) from fehler
    abdruck, breite, hoehe = fingerabdruck_nach_laden(fassung.karte)
    if (breite, hoehe) != (fassung.metadaten.get('width'), fassung.metadaten.get('height')):
        raise Abbruch('map.pgm und metadata.json nennen verschiedene Größen.', UNGEEIGNET)
    if abdruck != fassung.fingerabdruck:
        raise Abbruch('Der Kartenserver würde diese Fassung mit einem anderen '
                      f'Fingerabdruck veröffentlichen ({abdruck[:12]} statt '
                      f'{fassung.fingerabdruck[:12]}); Räume würden nicht an ihr hängen.',
                      UNGEEIGNET)
    zeilen.append(f'Größe: {breite} × {hoehe} Zellen bei '
                  f'{_komma(statistik.resolution * 100, 0)} cm; frei '
                  f'{_komma(statistik.free_area_m2)} m², unbekannt '
                  f'{_komma(statistik.unknown_area_m2)} m² (Kennzahl, kein Gütebeleg)')
    zeilen.append(f'Fingerabdruck: {abdruck[:12]} – der Kartenserver veröffentlicht '
                  'genau diese Fassung.')
    namen = raeume(raumspeicher, abdruck)
    if namen is None:
        zeilen.append('Räume: keine Raumablage. Die App bietet „Karte für Räume '
                      'speichern“ an; danach lassen sich Räume anlegen.')
    else:
        zeilen.append(f'Räume: {len(namen)}' + (f' ({", ".join(namen)})' if namen else ''))
    andere = laufende(proc, DAUERTEIL if dauerteil else ())
    if andere:
        raise Abbruch('Es läuft schon ein anderer Start; nichts gestartet:\n  '
                      + '\n  '.join(andere), LAEUFT)
    zeilen.append(f'KARTE {fassung.karte.resolve(strict=True)}')
    return zeilen


def liste(kartenspeicher: Path, raumspeicher: Path) -> list[str]:
    zeilen = []
    for fassung in fassungen(kartenspeicher):
        try:
            statistik = check_map(fassung.karte)
            flaeche = (f'{fassung.metadaten.get("width")}×{fassung.metadaten.get("height")} '
                       f'bei {_komma(statistik.resolution * 100, 0)} cm, frei '
                       f'{_komma(statistik.free_area_m2)} m²')
        except MapCheckError as fehler:
            flaeche = f'Kartenprüfung: {fehler}'
        namen = raeume(raumspeicher, fassung.fingerabdruck)
        raum_text = 'keine Raumablage' if namen is None else f'{len(namen)} Räume'
        zeilen.append(f'{fassung.name}/{fassung.version}  {flaeche}  {raum_text}')
    return zeilen or [f'(keine Fassung in {kartenspeicher})']


def main(argv=None) -> int:
    eingabe = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    eingabe.add_argument('auswahl', nargs='?')
    eingabe.add_argument('--liste', action='store_true')
    eingabe.add_argument('--laeuft', action='store_true')
    eingabe.add_argument('--dauerteil', action='store_true',
                         help='Der App-Betrieb läuft und bleibt (app_betrieb.launch.py).')
    eingabe.add_argument('--kartenspeicher', type=Path, default=KARTENSPEICHER)
    eingabe.add_argument('--raumspeicher', type=Path, default=RAUMSPEICHER)
    eingabe.add_argument('--proc', type=Path, default=Path('/proc'), help=argparse.SUPPRESS)
    wahl = eingabe.parse_args(argv)
    karten = wahl.kartenspeicher.expanduser()
    raeume_ordner = wahl.raumspeicher.expanduser()
    if wahl.laeuft:
        andere = laufende(wahl.proc, DAUERTEIL if wahl.dauerteil else ())
        rest = ' (außer dem App-Betrieb)' if wahl.dauerteil else ''
        print('\n'.join(andere) if andere else f'Nichts läuft{rest}.')
        if wahl.dauerteil and dauerteil_fehlt(wahl.proc):
            print('App-Betrieb unvollständig, es fehlt: '
                  + ', '.join(dauerteil_fehlt(wahl.proc)))
        return LAEUFT if andere else OK
    if wahl.liste:
        print('\n'.join(liste(karten, raeume_ordner)))
        return OK
    if not wahl.auswahl:
        eingabe.print_usage(sys.stderr)
        return AUFRUF
    try:
        print('\n'.join(pruefe(wahl.auswahl, karten, raeume_ordner, wahl.proc,
                               wahl.dauerteil)))
    except Abbruch as fehler:
        print(f'ABBRUCH: {fehler}')
        return fehler.code
    return OK


if __name__ == '__main__':
    sys.exit(main())

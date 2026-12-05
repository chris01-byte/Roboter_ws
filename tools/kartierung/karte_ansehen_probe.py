#!/usr/bin/env python3
"""Probe der Kette „Karte ansehen“ mit echtem Kartenserver, ohne echte Daten.

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Stufe K-1/K-2). Läuft vollständig abgeschirmt:
- eigenes, temporäres Heimatverzeichnis (Kartenspeicher und Raumspeicher dort,
  die echten unter ~/.local/share/amadeus bleiben unberührt);
- eigene ROS-Domäne, nur lokal (``ROS_LOCALHOST_ONLY=1``), ohne
  ``CYCLONEDDS_URI``;
- ohne Verbindung zur App (``rosbridge:=false``), ohne Antrieb, ohne Laser.

Ablauf:
A. Eine künstliche Karte (Gier 0) wird mit dem echten Kartenspeicher-Code
   gespeichert, mit ``karte_ansehen_pruefen`` geprüft und über
   ``karte_ansehen.launch.py`` veröffentlicht. Erwartet: Der Kartenspeicher
   sieht genau den gespeicherten Fingerabdruck; nach „list“ bindet der
   Raumspeicher die Karte; ein Raum lässt sich anlegen. Nach einem Neustart
   ist der Raum ohne weiteres Zutun wieder da und bearbeitbar.
B. Dieselbe Karte mit Gier 0,7 rad: Erwartet: Der veröffentlichte
   Fingerabdruck ist der, den ``karte_ansehen_pruefen`` vorhersagt (ob er dem
   gespeicherten gleicht, wird nur berichtet).

Aufruf (ROS-Umgebung mit robot_map_manager und semantic_map_manager geladen):
    python3 tools/kartierung/karte_ansehen_probe.py
Rückgabe 0 = alles wie erwartet, 1 = Abweichung, 3 = Umgebung fehlt.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
START = REPO / 'src' / 'robot_bringup' / 'launch' / 'karte_ansehen.launch.py'
for pfad in (HIER, REPO / 'src' / 'amadeus_map_identity', REPO / 'src' / 'robot_map_manager'):
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402

PAKETE = ('robot_map_manager', 'semantic_map_manager', 'nav2_map_server',
          'nav2_lifecycle_manager')

# Wie `ros2 launch DATEI ARGUMENTE` ohne Terminal (stdin aus /dev/null, so
# wie die Aufträge starten), aber ohne das ros2-Kommando (das in manchen
# Prüfumgebungen fehlt): derselbe LaunchService, nicht interaktiv. Dann reicht
# er ein SIGINT von außen selbst an die Knoten weiter (launch
# execute_local.py: send_sigint = not due_to_sigint or noninteractive);
# interaktiv nimmt er an, das Terminal habe die Knoten schon erreicht, und
# hilft nach 5 s mit SIGTERM nach.
LAUNCH_STARTER = '''
import sys
from launch import LaunchDescription, LaunchService
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
argumente = [a.split(':=', 1) for a in sys.argv[2:]]
try:
    dienst = LaunchService(argv=sys.argv[2:], noninteractive=True)
except TypeError:  # ältere launch-Fassung ohne diese Wahl
    dienst = LaunchService(argv=sys.argv[2:])
dienst.include_launch_description(LaunchDescription([IncludeLaunchDescription(
    PythonLaunchDescriptionSource(sys.argv[1]), launch_arguments=argumente)]))
sys.exit(dienst.run())
'''


class ProbeFehler(Exception):
    pass


def kuenstliche_karte(breite=120, hoehe=90):
    """Ein Raum: Wände belegt, innen frei, außen unbekannt."""
    zellen = []
    for y in range(hoehe):
        for x in range(breite):
            if 10 <= x <= 109 and 10 <= y <= 79:
                rand = x in (10, 109) or y in (10, 79)
                zellen.append(100 if rand else 0)
            else:
                zellen.append(-1)
    return zellen


def speichere(kartenspeicher: Path, name: str, gier: float, zeit: datetime):
    from robot_map_manager.map_core import MapOrigin, MapRepository, MapSnapshot
    origin = MapOrigin(-1.0, -2.0, 0.0, 0.0, 0.0, math.sin(gier / 2), math.cos(gier / 2))
    # Rasterweite wie aus einer /map-Nachricht (float32), so wie echte Fassungen
    # im Kartenspeicher entstehen.
    karte = MapSnapshot.from_values(width=120, height=90,
                                    resolution=pruefen.als_float32(0.05), frame_id='map',
                                    origin=origin, cells=kuenstliche_karte())
    gespeichert = MapRepository(kartenspeicher, default_name=name).save(karte, now=zeit)
    return gespeichert, karte.fingerprint


class Beobachter:
    def __init__(self):
        import rclpy
        from nav_msgs.msg import OccupancyGrid
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import String
        self.rclpy = rclpy
        self.String = String
        self.knoten = rclpy.create_node('karte_ansehen_probe')
        fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.karten_status = None
        self.raum_status = None
        self.raum_antworten = {}
        self.karten_antworten = {}
        self.karte = None
        self.knoten.create_subscription(String, '/robot_map_manager/status_json',
                                        self._karten_status, fest)
        self.knoten.create_subscription(String, '/semantic_map/status_json',
                                        self._raum_status, fest)
        self.knoten.create_subscription(OccupancyGrid, '/map', self._karte, fest)
        self.karten_befehl = self.knoten.create_publisher(
            String, '/robot_map_manager/command_json', QoSProfile(depth=10))
        self.raum_befehl = self.knoten.create_publisher(
            String, '/semantic_map/command_json', QoSProfile(depth=10))

    def _karten_status(self, nachricht):
        daten = json.loads(nachricht.data)
        self.karten_status = daten
        if daten.get('request_id'):
            self.karten_antworten[daten['request_id']] = daten

    def _raum_status(self, nachricht):
        daten = json.loads(nachricht.data)
        self.raum_status = daten
        if daten.get('request_id'):
            self.raum_antworten[daten['request_id']] = daten

    def _karte(self, nachricht):
        self.karte = nachricht

    def warte(self, bedingung, sekunden, was, wiederhole=None):
        ende = time.monotonic() + sekunden
        naechste = 0.0
        while time.monotonic() < ende:
            if wiederhole and time.monotonic() >= naechste:
                wiederhole()
                naechste = time.monotonic() + 2.0
            self.rclpy.spin_once(self.knoten, timeout_sec=0.2)
            wert = bedingung()
            if wert:
                return wert
        raise ProbeFehler(f'Zeit abgelaufen: {was}')

    def sende(self, kanal, daten):
        kanal.publish(self.String(data=json.dumps(daten)))

    def veroeffentlichter_abdruck(self):
        from amadeus_map_identity import compact_occupancy_cells, map_snapshot_fingerprint
        k = self.karte
        o = k.info.origin
        kompakt = compact_occupancy_cells(cells=bytes(k.data.tobytes()) if hasattr(
            k.data, 'tobytes') else bytes(v & 0xff for v in k.data),
            cell_count=k.info.width * k.info.height)
        return map_snapshot_fingerprint(
            width=k.info.width, height=k.info.height, resolution=k.info.resolution,
            frame_id=k.header.frame_id,
            origin=(o.position.x, o.position.y, o.position.z, o.orientation.x,
                    o.orientation.y, o.orientation.z, o.orientation.w),
            compact_cells=kompakt)

    def zusammenfassung(self):
        s = (self.karten_status or {}).get('map') or {}
        return s.get('summary') or {}

    def semantik(self):
        return (self.raum_status or {}).get('semantic_map') or {}

    def schliessen(self):
        self.knoten.destroy_node()


class Start:
    """Ein ``ros2 launch`` von karte_ansehen; beendet mit genau einem SIGINT."""

    def __init__(self, karte: Path, umgebung: dict, protokoll: Path):
        self.protokoll = protokoll.open('w')
        self.prozess = subprocess.Popen(
            [sys.executable, '-c', LAUNCH_STARTER, str(START), f'karte:={karte}',
             'rosbridge:=false'],
            env=umgebung, stdout=self.protokoll, stderr=subprocess.STDOUT)

    def beenden(self, sekunden=30.0) -> bool:
        if self.prozess.poll() is None:
            self.prozess.send_signal(signal.SIGINT)
            try:
                self.prozess.wait(timeout=sekunden)
            except subprocess.TimeoutExpired:
                self.protokoll.close()
                return False
        self.protokoll.close()
        return True


def _upsert(fingerabdruck, revision, nummer):
    return {'command': 'upsert_room', 'request_id': f'probe-raum-{nummer}',
            'map_fingerprint': fingerabdruck, 'base_revision': revision,
            'room': {'id': 'probe', 'name': 'Probe', 'color': '#31A8FF',
                     'polygon': [{'x': 0.0, 'y': -1.0}, {'x': 2.0, 'y': -1.0},
                                 {'x': 2.0, 'y': 1.0}, {'x': 0.0, 'y': 1.0}],
                     'navigation_goal': {'x': 1.0, 'y': 0.0, 'yaw': 0.0}}}


def _eskalationen(protokoll: Path, signal_name: str = 'SIGTERM') -> int:
    try:
        return protokoll.read_text(errors='replace').count(f"escalating to '{signal_name}'")
    except OSError:
        return 0


def _lauf(karte: Path, umgebung: dict, protokoll: Path, arbeit) -> None:
    """Ein Start mit frischem Beobachter.

    Der Beobachter wird je Lauf neu angelegt, nachdem der vorige Start ganz
    beendet ist: Sonst liefert die Warteschlange noch eine Statusnachricht des
    vorigen Laufs (Gegenprüfung 05.12.2026: so galt der Neustart als geprüft,
    ohne dass der neue Raumspeicher lief).
    """
    beob = Beobachter()
    start = Start(karte, umgebung, protokoll)
    try:
        arbeit(beob)
    finally:
        beob.schliessen()
        if not start.beenden():
            raise ProbeFehler(f'Start reagiert nicht auf SIGINT (PID {start.prozess.pid}); '
                              'kein weiteres Signal gesendet')
    if _eskalationen(protokoll, 'SIGKILL'):
        raise ProbeFehler(f'der Start musste Knoten per SIGKILL beenden ({protokoll.name})')
    rest = pruefen.laufende()
    if rest:
        raise ProbeFehler('nach dem Beenden laufen noch: ' + '; '.join(rest))


def fall_a(karte: Path, erwartet: str, umgebung: dict, ordner: Path, zeilen: list) -> None:
    def erster_lauf(beob):
        beob.warte(lambda: beob.zusammenfassung().get('fingerprint'), 40,
                   'Kartenspeicher meldet eine Karte')
        beob.warte(lambda: beob.karte is not None, 10, '/map empfangen')
        gemeldet = beob.zusammenfassung()['fingerprint']
        eigen = beob.veroeffentlichter_abdruck()
        zeilen.append(f'A Fingerabdruck gespeichert {erwartet[:12]}, vom Kartenspeicher '
                      f'gesehen {gemeldet[:12]}, aus /map berechnet {eigen[:12]}')
        if not gemeldet == eigen == erwartet:
            raise ProbeFehler('A: Fingerabdruck nach dem Laden weicht ab')
        if not beob.semantik().get('editable'):
            beob.warte(lambda: beob.karten_antworten.get('probe-liste'), 20,
                       'Liste des Kartenspeichers',
                       lambda: beob.sende(beob.karten_befehl,
                                          {'command': 'list', 'name': 'probe',
                                           'request_id': 'probe-liste'}))
        sem = beob.warte(lambda: beob.semantik() if beob.semantik().get('editable') and (
            beob.semantik().get('map_ref') or {}).get('fingerprint') == erwartet else None,
            20, 'Raumspeicher bindet die Karte')
        zeilen.append(f'A Raumspeicher gebunden, bearbeitbar, Revision {sem.get("revision")}')
        befehl = _upsert(erwartet, sem.get('revision'), 1)
        beob.warte(lambda: any(r.get('name') == 'Probe' for r in beob.semantik().get(
            'rooms') or []), 20, 'Raum „Probe“ angelegt',
            lambda: beob.sende(beob.raum_befehl, befehl))
        zeilen.append(f'A Raum angelegt, Revision {beob.semantik().get("revision")}')

    _lauf(karte, umgebung, ordner / 'a1.log', erster_lauf)
    zeilen.append('A beendet mit einem SIGINT an den Start, nichts übrig '
                  f'(SIGTERM-Nachhilfe des Starts: {_eskalationen(ordner / "a1.log")})')

    def zweiter_lauf(beob):
        beob.warte(lambda: beob.zusammenfassung().get('fingerprint') == erwartet, 40,
                   'nach Neustart: Kartenspeicher meldet die Karte')
        sem = beob.warte(lambda: beob.semantik() if beob.semantik().get('editable') and any(
            r.get('name') == 'Probe' for r in beob.semantik().get('rooms') or []) else None,
            40, 'nach Neustart: Raum wieder da und bearbeitbar')
        zeilen.append('A Neustart: Raum „Probe“ wieder da, bearbeitbar, ohne neues Speichern '
                      f'(Revision {sem.get("revision")})')

    _lauf(karte, umgebung, ordner / 'a2.log', zweiter_lauf)


def fall_b(karte: Path, gespeichert: str, umgebung: dict, ordner: Path,
           zeilen: list) -> None:
    vorhersage, _, _ = pruefen.fingerabdruck_nach_laden(karte)
    ergebnis = {}

    def lauf(beob):
        beob.warte(lambda: beob.karte is not None, 40, 'B: /map empfangen')
        ergebnis['eigen'] = beob.veroeffentlichter_abdruck()

    _lauf(karte, umgebung, ordner / 'b.log', lauf)
    eigen = ergebnis['eigen']
    zeilen.append(f'B Gier 0,7: vorhergesagt {vorhersage[:12]}, veröffentlicht {eigen[:12]}, '
                  f'gespeichert {gespeichert[:12]}'
                  + (' (gleich)' if gespeichert == eigen else ' (Neuladen ändert ihn; '
                     'die Vorprüfung würde diese Fassung ablehnen)'))
    if vorhersage != eigen:
        raise ProbeFehler('B: Vorhersage der Vorprüfung trifft den Kartenserver nicht')


def main() -> int:
    try:
        from ament_index_python.packages import (PackageNotFoundError,
                                                 get_package_prefix)
        import launch  # noqa: F401
        import rclpy
    except ImportError as fehler:
        print(f'ABBRUCH: ROS-Umgebung nicht geladen ({fehler}).')
        return 3
    for paket in PAKETE:
        try:
            get_package_prefix(paket)
        except PackageNotFoundError:
            print(f'ABBRUCH: Paket {paket} fehlt in der geladenen Umgebung.')
            return 3
    andere = pruefen.laufende()
    if andere:
        print('ABBRUCH: es läuft schon etwas:\n  ' + '\n  '.join(andere))
        return 2

    ordner = Path(tempfile.mkdtemp(prefix='karte_ansehen_probe_'))
    heim = ordner / 'heim'
    kartenspeicher = heim / '.local/share/amadeus/maps'
    raumspeicher = heim / '.local/share/amadeus/semantic_maps'
    kartenspeicher.mkdir(parents=True)
    # 215..232: gültige Domänen, deren Ports nicht im flüchtigen Portbereich liegen
    domaene = str(random.SystemRandom().randint(215, 232))
    umgebung = dict(os.environ, HOME=str(heim), ROS_DOMAIN_ID=domaene,
                    ROS_LOCALHOST_ONLY='1', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                    PYTHONUNBUFFERED='1')
    umgebung.pop('CYCLONEDDS_URI', None)
    for schluessel in ('ROS_DOMAIN_ID', 'ROS_LOCALHOST_ONLY', 'ROS_AUTOMATIC_DISCOVERY_RANGE'):
        os.environ[schluessel] = umgebung[schluessel]
    os.environ.pop('CYCLONEDDS_URI', None)

    zeilen = [f'Probe in {ordner} (Domäne {domaene}, nur lokal, ohne App, ohne Antrieb)']
    zeit = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)
    a_gespeichert, a_abdruck = speichere(kartenspeicher, 'probe', 0.0, zeit)
    b_gespeichert, b_abdruck = speichere(kartenspeicher, 'probegier', 0.7,
                                         zeit + timedelta(seconds=10))
    a_karte = kartenspeicher / 'probe' / a_gespeichert.version / 'map.yaml'
    b_karte = kartenspeicher / 'probegier' / b_gespeichert.version / 'map.yaml'
    vor = pruefen.pruefe('probe/' + a_gespeichert.version, kartenspeicher, raumspeicher)
    zeilen += ['Vorprüfung A: ' + z for z in vor[:-1]]

    rclpy.init()   # liest Domäne und Lokalität erst hier
    ergebnis = 0
    try:
        fall_a(a_karte, a_abdruck, umgebung, ordner, zeilen)
        fall_b(b_karte, b_abdruck, umgebung, ordner, zeilen)
        zeilen.append('ERGEBNIS: wie erwartet')
    except (ProbeFehler, pruefen.Abbruch) as fehler:
        zeilen.append(f'ERGEBNIS: Abweichung – {fehler} (Protokolle in {ordner})')
        ergebnis = 1
    finally:
        rclpy.shutdown()
    print('\n'.join(zeilen))
    if ergebnis == 0:
        shutil.rmtree(ordner, ignore_errors=True)
    return ergebnis


if __name__ == '__main__':
    sys.exit(main())

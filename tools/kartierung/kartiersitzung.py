#!/usr/bin/env python3
"""Werkzeug zur Kartiersitzung der Handkartierung (K-1 Teil B).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md).
Nur lesen und den Kartenspeicher bitten zu speichern; sendet nie Fahrbefehle
und startet und beendet nichts.

Betriebsarten:

``--vorpruefung --ohne-antrieb|--mit-antrieb [--joy N]``
    Vor dem Start, ohne ROS: Geräte von Laser, Antrieb und Kreisel vorhanden
    und von keinem Prozess dieses Benutzers geöffnet; Fernbedienung
    verbunden (mit Antrieb Pflicht); kein anderer Start läuft.
    Rückgabe 0 in Ordnung, 2 belegt oder es läuft etwas, 3 fehlt.

``--zustand --ohne-antrieb|--mit-antrieb [--sekunden S]``
    Während der Sitzung, vor jeder Fahrt (AGENTS.md §2.2, erst Stillstand):
    genau ein Sender von Fahrbefehlen (die Fernbedienung), Empfänger nur mit
    Antrieb (der Antrieb), Laser und Lage laufen, die Karte kommt von
    slam_toolbox mit 3 cm. Rückgabe 0 BEREIT, 1 NICHT BEREIT, 3 Umgebung.

``--speichern [--name wohnung]``
    Wie „Karte für Räume speichern“ in der App: Der Kartenspeicher legt die
    aktuelle Karte als neue Fassung ab. Ausgabe ``GESPEICHERT NAME/VERSION``.
    Rückgabe 0 gespeichert, 1 nicht gespeichert, 3 Umgebung.

``--fahrbefehle SEKUNDEN``
    Je Sekunde die Fahrbefehle auf /cmd_vel und die Meldungen der
    Fernbedienung auf /joy zählen (z. B. für die Probe Funkabriss).
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys
import time
import uuid

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'src' / 'amadeus_map_identity'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402

OK, NICHT_BEREIT, BELEGT, AUFRUF = 0, 1, 2, 3

GERAETE = (('Laser', '/dev/amadeus_lidar'),
           ('Antrieb und Radsensoren', '/dev/ttyUSB_BASE'),
           ('Kreisel', '/dev/ttyUSB_HWT601'))
FAHRBEFEHLE = '/cmd_vel'
SENDER = 'teleop_twist_joy_node'
EMPFAENGER = 'base_hardware'
KARTENQUELLE = 'slam_toolbox'
LASER = '/scan_normiert'
LAGE = '/odom'
RASTER_M = 0.03
MINDESTRATE_HZ = 5.0
LAGE_ALTER_S = 1.0


# ---------------------------------------------------------------------------
#  Vorprüfung (ohne ROS)
# ---------------------------------------------------------------------------

def geraete_nutzer(ziele: dict[str, str], proc: Path = Path('/proc')) -> dict[str, list[str]]:
    """Welche Prozesse (dieses Benutzers) haben die Geräte geöffnet?

    ``ziele``: Anzeigename -> echter Gerätepfad. Prozesse, deren Dateiliste
    nicht lesbar ist (anderer Benutzer), werden übergangen.
    """
    nutzer: dict[str, list[str]] = {name: [] for name in ziele}
    rueck = {pfad: name for name, pfad in ziele.items()}
    eigen = {str(os.getpid())}
    try:
        pids = [e.name for e in proc.iterdir() if e.name.isdigit()]
    except OSError:
        return nutzer
    for pid in sorted(pids, key=int):
        if pid in eigen:
            continue
        try:
            fds = list((proc / pid / 'fd').iterdir())
        except OSError:
            continue
        gefunden = set()
        for fd in fds:
            try:
                ziel = os.readlink(fd)
            except OSError:
                continue
            if ziel in rueck:
                gefunden.add(rueck[ziel])
        if gefunden:
            try:
                prozess = (proc / pid / 'comm').read_text().strip()
            except OSError:
                prozess = '?'
            for name in gefunden:
                nutzer[name].append(f'PID {pid} ({prozess})')
    return nutzer


def vorpruefung(antrieb: bool, joy: int, geraete=GERAETE, eingabe: Path = Path('/dev/input'),
                proc: Path = Path('/proc')) -> tuple[int, list[str]]:
    zeilen = [f'Vorprüfung Kartiersitzung {"MIT" if antrieb else "OHNE"} Antrieb']
    code = OK
    ziele = {}
    for name, pfad in geraete:
        if not os.path.exists(pfad):
            zeilen.append(f'{name}: {pfad} fehlt')
            code = max(code, AUFRUF)
            continue
        ziele[name] = os.path.realpath(pfad)
    for name, prozesse in geraete_nutzer(ziele, proc).items():
        if prozesse:
            zeilen.append(f'{name}: {ziele[name]} belegt von ' + ', '.join(prozesse))
            code = max(code, BELEGT)
        else:
            zeilen.append(f'{name}: {ziele[name]} vorhanden, von keinem eigenen Prozess geöffnet')
    js = eingabe / f'js{joy}'
    if js.exists():
        zeilen.append(f'Fernbedienung: {js} verbunden')
    elif antrieb:
        zeilen.append(f'Fernbedienung: {js} fehlt – ohne verbundene Fernbedienung kein Start '
                      'mit Antrieb')
        code = max(code, AUFRUF)
    else:
        zeilen.append(f'Fernbedienung: {js} fehlt (ohne Antrieb nur ein Hinweis; der Empfang '
                      'wartet auf sie)')
    andere = pruefen.laufende(proc)
    if andere:
        zeilen.append('Es läuft schon: ' + '; '.join(andere))
        code = max(code, BELEGT)
    zeilen.append('VORPRÜFUNG: in Ordnung' if code == OK else
                  'VORPRÜFUNG: ABBRUCH (siehe oben)')
    return code, zeilen


# ---------------------------------------------------------------------------
#  Zustand bewerten (rein, ohne ROS testbar)
# ---------------------------------------------------------------------------

def als_float32(wert: float) -> float:
    return pruefen.als_float32(wert)


def bewerte(b: dict, antrieb: bool) -> tuple[bool, list[str]]:
    """Beobachtung -> (bereit, Zeilen).

    ``b``: cmd_sender, cmd_empfaenger (Knotennamen), sekunden, scan_anzahl,
    lage_anzahl, karte (None oder dict breite/hoehe/raster/quellen),
    karte_quellen, tf_alter_s (None = keine Lage map->base_link), app (bool),
    kartenspeicher (Fingerabdruck oder None).
    """
    gruende = []
    zeilen = []
    sender = sorted(b.get('cmd_sender') or [])
    empfaenger = sorted(b.get('cmd_empfaenger') or [])
    fremd = [s for s in sender if s != SENDER]
    zeilen.append('Fahrbefehle /cmd_vel: Sender ' + (', '.join(sender) or 'keiner')
                  + '; Empfänger ' + (', '.join(empfaenger) or 'keiner'))
    if fremd:
        gruende.append('fremder Sender von Fahrbefehlen: ' + ', '.join(fremd))
    if sender.count(SENDER) != 1:
        gruende.append(f'statt genau einer Fernbedienung ({SENDER}) {sender.count(SENDER)}')
    if antrieb:
        if empfaenger != [EMPFAENGER]:
            gruende.append('Empfänger der Fahrbefehle sollte genau der Antrieb sein '
                           f'({EMPFAENGER})')
    elif empfaenger:
        gruende.append('ohne Antrieb hört trotzdem jemand auf Fahrbefehle: '
                       + ', '.join(empfaenger))
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    for name, thema, anzahl in (('Laser', LASER, b.get('scan_anzahl', 0)),
                                ('Lage', LAGE, b.get('lage_anzahl', 0))):
        rate = anzahl / sekunden
        zeilen.append(f'{name} {thema}: {rate:.1f} je Sekunde')
        if rate < MINDESTRATE_HZ:
            gruende.append(f'{name} {thema} zu selten ({rate:.1f}/s, mindestens '
                           f'{MINDESTRATE_HZ:.0f}/s)')
    alter = b.get('tf_alter_s')
    if alter is None:
        zeilen.append('Lage map -> base_link: keine')
        gruende.append('keine Lage map -> base_link (slam_toolbox oder Lage fehlt)')
    else:
        zeilen.append(f'Lage map -> base_link: {alter:.2f} s alt')
        if alter > LAGE_ALTER_S:
            gruende.append(f'Lage map -> base_link zu alt ({alter:.2f} s)')
    quellen = sorted(b.get('karte_quellen') or [])
    karte = b.get('karte')
    if karte is None:
        zeilen.append('Karte /map: keine empfangen; Quelle ' + (', '.join(quellen) or 'keine'))
        gruende.append('keine Karte von slam_toolbox')
    else:
        zeilen.append(f'Karte /map: {karte["breite"]} × {karte["hoehe"]} Zellen, Raster '
                      f'{karte["raster"] * 100:.1f} cm; Quelle ' + (', '.join(quellen) or '?'))
        if abs(karte['raster'] - als_float32(RASTER_M)) > 1e-6:
            gruende.append(f'Raster {karte["raster"]:.4f} m statt {RASTER_M} m (Einstellung '
                           'der Handkartierung nicht geladen?)')
    if quellen != [KARTENQUELLE]:
        gruende.append('Karte sollte genau von slam_toolbox kommen, kommt von: '
                       + (', '.join(quellen) or 'niemandem'))
    zeilen.append('Verbindung zur App: ' + ('läuft' if b.get('app') else 'läuft nicht'))
    zeilen.append('Kartenspeicher: ' + (f'sieht Karte {b["kartenspeicher"][:12]}'
                                        if b.get('kartenspeicher') else 'meldet keine Karte'))
    if gruende:
        zeilen.append('NICHT BEREIT: ' + '; '.join(gruende))
    else:
        zeilen.append('BEREIT' + (' (mit Antrieb: Halt in Reichweite, dann fahren)'
                                  if antrieb else ' (ohne Antrieb)'))
    return not gruende, zeilen


# ---------------------------------------------------------------------------
#  ROS-Teil
# ---------------------------------------------------------------------------

def _ros():
    try:
        import rclpy  # noqa: F401
        return True
    except ImportError:
        return False


def _abdruck(karte) -> str:
    from amadeus_map_identity import compact_occupancy_cells, map_snapshot_fingerprint
    o = karte.info.origin
    daten = karte.data
    roh = daten.tobytes() if hasattr(daten, 'tobytes') else bytes(v & 0xff for v in daten)
    kompakt = compact_occupancy_cells(cells=bytes(roh),
                                      cell_count=karte.info.width * karte.info.height)
    return map_snapshot_fingerprint(
        width=karte.info.width, height=karte.info.height, resolution=karte.info.resolution,
        frame_id=karte.header.frame_id,
        origin=(o.position.x, o.position.y, o.position.z, o.orientation.x,
                o.orientation.y, o.orientation.z, o.orientation.w),
        compact_cells=kompakt)


def _knoten(name):
    import rclpy
    rclpy.init()
    return rclpy, rclpy.create_node(f'{name}_{uuid.uuid4().hex[:6]}')


def _fest():
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    return QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                      durability=DurabilityPolicy.TRANSIENT_LOCAL)


def beobachte(sekunden: float) -> dict:
    from nav_msgs.msg import OccupancyGrid, Odometry
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import String
    import tf2_ros

    rclpy, knoten = _knoten('kartiersitzung_zustand')
    b = {'scan_anzahl': 0, 'lage_anzahl': 0, 'karte': None, 'kartenspeicher': None}
    try:
        puffer = tf2_ros.Buffer()
        tf2_ros.TransformListener(puffer, knoten)

        def scan(_):
            b['scan_anzahl'] += 1

        def lage(_):
            b['lage_anzahl'] += 1

        def karte(m):
            b['karte'] = {'breite': m.info.width, 'hoehe': m.info.height,
                          'raster': float(m.info.resolution)}

        def status(m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            abdruck = (((daten.get('map') or {}).get('summary')) or {}).get('fingerprint')
            if abdruck:
                b['kartenspeicher'] = abdruck

        knoten.create_subscription(LaserScan, LASER, scan, qos_profile_sensor_data)
        knoten.create_subscription(Odometry, LAGE, lage, qos_profile_sensor_data)
        knoten.create_subscription(OccupancyGrid, '/map', karte, _fest())
        knoten.create_subscription(String, '/robot_map_manager/status_json', status, _fest())
        # Graph erst kennenlernen, dann zählen
        ende = time.monotonic() + 2.0
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        b['scan_anzahl'] = b['lage_anzahl'] = 0
        beginn = time.monotonic()
        while time.monotonic() - beginn < sekunden:
            rclpy.spin_once(knoten, timeout_sec=0.05)
        b['sekunden'] = time.monotonic() - beginn
        b['cmd_sender'] = [i.node_name for i in knoten.get_publishers_info_by_topic(FAHRBEFEHLE)]
        b['cmd_empfaenger'] = [i.node_name for i in
                               knoten.get_subscriptions_info_by_topic(FAHRBEFEHLE)]
        b['karte_quellen'] = [i.node_name for i in knoten.get_publishers_info_by_topic('/map')]
        b['app'] = any(n == 'rosbridge_websocket' for n in knoten.get_node_names())
        try:
            t = puffer.lookup_transform('map', 'base_link', Time())
            stempel = t.header.stamp.sec + t.header.stamp.nanosec * 1e-9
            jetzt = knoten.get_clock().now().nanoseconds * 1e-9
            b['tf_alter_s'] = max(0.0, jetzt - stempel)
        except Exception:  # noqa: BLE001 - jede TF-Ausnahme heißt: keine Lage
            b['tf_alter_s'] = None
    finally:
        knoten.destroy_node()
        rclpy.shutdown()
    return b


def speichern(name: str, sekunden: float = 30.0) -> tuple[int, list[str]]:
    from nav_msgs.msg import OccupancyGrid
    from rclpy.qos import QoSProfile
    from std_msgs.msg import String

    rclpy, knoten = _knoten('kartiersitzung_speichern')
    anfrage = f'kartiersitzung-{uuid.uuid4().hex[:12]}'
    stand = {'antwort': None, 'karte': None}
    try:
        def status(m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            if daten.get('request_id') == anfrage and daten.get('event') == 'save_result':
                stand['antwort'] = daten

        def karte(m):
            stand['karte'] = m

        knoten.create_subscription(String, '/robot_map_manager/status_json', status, _fest())
        knoten.create_subscription(OccupancyGrid, '/map', karte, _fest())
        befehl = knoten.create_publisher(String, '/robot_map_manager/command_json',
                                         QoSProfile(depth=10))
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende and (befehl.get_subscription_count() == 0
                                           or stand['karte'] is None):
            rclpy.spin_once(knoten, timeout_sec=0.1)
        if befehl.get_subscription_count() == 0:
            return NICHT_BEREIT, ['NICHT GESPEICHERT: Kartenspeicher nicht erreichbar']
        vorher = _abdruck(stand['karte']) if stand['karte'] is not None else None
        nachricht = String(data=json.dumps({'command': 'save', 'name': name,
                                            'request_id': anfrage}))
        naechste = 0.0
        while time.monotonic() < ende and stand['antwort'] is None:
            if time.monotonic() >= naechste:
                # gleiche request_id: der Kartenspeicher antwortet aus dem Zwischenspeicher
                befehl.publish(nachricht)
                naechste = time.monotonic() + 2.0
            rclpy.spin_once(knoten, timeout_sec=0.1)
        antwort = stand['antwort']
        if antwort is None:
            return NICHT_BEREIT, ['NICHT GESPEICHERT: keine Antwort des Kartenspeichers']
        if not antwort.get('ok'):
            return NICHT_BEREIT, [f'NICHT GESPEICHERT: {antwort.get("message")}']
        gespeichert = antwort.get('saved') or {}
        abdruck = gespeichert.get('fingerprint', '')
        nach_ende = time.monotonic() + 3.0
        while time.monotonic() < nach_ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        nachher = _abdruck(stand['karte']) if stand['karte'] is not None else None
        zeilen = [f'GESPEICHERT {gespeichert.get("name")}/{gespeichert.get("version")}',
                  f'Größe {gespeichert.get("width")} × {gespeichert.get("height")} Zellen, '
                  f'Raster {float(gespeichert.get("resolution") or 0) * 100:.1f} cm, '
                  f'Fingerabdruck {abdruck[:12]}']
        if abdruck and abdruck in (vorher, nachher):
            zeilen.append('Die gespeicherte Fassung ist die Karte, die gerade gezeigt wird.')
        else:
            zeilen.append('Hinweis: Die Karte hat sich um das Speichern herum verändert '
                          '(Amadeus bewegt?). Gespeichert ist der Stand im Moment des Befehls.')
        zeilen.append('Weiter: Sitzung mit genau einem SIGINT beenden, dann '
                      f'start_karte_ansehen.sh {gespeichert.get("name")}/'
                      f'{gespeichert.get("version")} LOGDATEI')
        return OK, zeilen
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


def fahrbefehle(sekunden: float) -> list[str]:
    from geometry_msgs.msg import Twist
    from rclpy.qos import QoSProfile
    from sensor_msgs.msg import Joy

    rclpy, knoten = _knoten('kartiersitzung_fahrbefehle')
    zaehler = {'cmd': 0, 'cmd_bewegt': 0, 'joy': 0, 'letzter': (0.0, 0.0)}
    zeilen = ['Sekunde  Fahrbefehle  davon ≠ 0  Fernbedienung(/joy)  letzter Befehl v, w']
    print(zeilen[0], flush=True)
    try:
        def cmd(m):
            zaehler['cmd'] += 1
            zaehler['letzter'] = (m.linear.x, m.angular.z)
            if abs(m.linear.x) > 1e-6 or abs(m.angular.z) > 1e-6:
                zaehler['cmd_bewegt'] += 1

        def joy(_):
            zaehler['joy'] += 1

        knoten.create_subscription(Twist, FAHRBEFEHLE, cmd, QoSProfile(depth=50))
        knoten.create_subscription(Joy, '/joy', joy, QoSProfile(depth=50))
        beginn = time.monotonic()
        for sekunde in range(1, int(math.ceil(sekunden)) + 1):
            for schluessel in ('cmd', 'cmd_bewegt', 'joy'):
                zaehler[schluessel] = 0
            while time.monotonic() - beginn < sekunde:
                rclpy.spin_once(knoten, timeout_sec=0.02)
            v, w = zaehler['letzter']
            zeilen.append(f'{sekunde:7d}  {zaehler["cmd"]:11d}  {zaehler["cmd_bewegt"]:9d}  '
                          f'{zaehler["joy"]:19d}  {v:+.2f} m/s, {w:+.2f} rad/s')
            print(zeilen[-1], flush=True)
    finally:
        knoten.destroy_node()
        rclpy.shutdown()
    return zeilen


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    art = p.add_mutually_exclusive_group(required=True)
    art.add_argument('--vorpruefung', action='store_true')
    art.add_argument('--zustand', action='store_true')
    art.add_argument('--speichern', action='store_true')
    art.add_argument('--fahrbefehle', type=float, metavar='SEKUNDEN')
    antrieb = p.add_mutually_exclusive_group()
    antrieb.add_argument('--mit-antrieb', action='store_true')
    antrieb.add_argument('--ohne-antrieb', action='store_true')
    p.add_argument('--joy', type=int, default=0)
    p.add_argument('--sekunden', type=float, default=5.0)
    p.add_argument('--name', default='wohnung')
    p.add_argument('--proc', default='/proc', help=argparse.SUPPRESS)
    a = p.parse_args(argv)

    if (a.vorpruefung or a.zustand) and not (a.mit_antrieb or a.ohne_antrieb):
        print('Aufruf: --mit-antrieb oder --ohne-antrieb angeben.', file=sys.stderr)
        return AUFRUF
    if a.vorpruefung:
        code, zeilen = vorpruefung(a.mit_antrieb, a.joy, proc=Path(a.proc))
        print('\n'.join(zeilen))
        return code
    if not _ros():
        print('ABBRUCH: ROS-Umgebung nicht geladen.', file=sys.stderr)
        return AUFRUF
    if a.zustand:
        bereit, zeilen = bewerte(beobachte(max(1.0, a.sekunden)), a.mit_antrieb)
        print('\n'.join(zeilen))
        return OK if bereit else NICHT_BEREIT
    if a.speichern:
        code, zeilen = speichern(a.name)
        print('\n'.join(zeilen))
        return code
    if a.fahrbefehle is not None:
        print('Fahrbefehle beobachten (nur lesen):', flush=True)
        fahrbefehle(max(1.0, a.fahrbefehle))
        return OK
    return AUFRUF


if __name__ == '__main__':
    sys.exit(main())

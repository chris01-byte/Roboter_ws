#!/usr/bin/env python3
"""Werkzeug zum Anlernen einer Durchfahrt (KONZEPT 10.37, 10.38; Stufe D-3c).

Teil des Werkzeugs „Wohnung kartografieren“. Gehört zum Start
``tools/kartierung/start_anlernen.sh`` (anlernen.launch.py): Der Mensch fährt
Amadeus mit der Fernbedienung durch eine schwierige Stelle, der Knoten
``durchfahrt_aufnahme`` schreibt Weg und Laserbild mit. Dieses Werkzeug liest
nur, bedient die Aufnahme und sendet **nie Fahrbefehle**; es startet und
beendet nichts.

Betriebsarten:

``--vorpruefung --ohne-antrieb|--mit-antrieb [--joy N]``
    Vor dem Start, ohne ROS (wie die Kartiersitzung): Geräte vorhanden und
    frei, Fernbedienung verbunden (mit Antrieb Pflicht), kein anderer Start.
    Rückgabe 0 in Ordnung, 2 belegt, 3 fehlt.

``--vor-start [--antrieb] [--start-pid PID] [--sekunden S]``
    Unmittelbar vor dem Start (das Startskript ruft es auf): Im Netz sendet
    und empfängt niemand Fahrbefehle, Fernbedienung, Karte, Standort oder
    Startlage, kein Knoten einer Sitzung, Raumfahrt oder Aufnahme läuft. Mit
    Antrieb dazu die datierte Freigabe im Auftrag (wie die Raumfahrt:
    ``# Aktueller Auftrag der Handkartierung: K-6… – TITEL (mit Antrieb,
    freigegeben am TT.MM.JJJJ)``) und, mit ``--start-pid``, dass der Start
    nicht im Vordergrund eines Terminals läuft. Letzte Zeile ``VOR DEM START:
    frei`` oder ``VOR DEM START: NICHT FREI – …``. Rückgabe 0 frei, 2 nicht
    frei, 3 Umgebung.

``--zustand --ohne-antrieb|--mit-antrieb [--sekunden S]``
    Während des Starts, vor jeder Fahrt (AGENTS.md §2.2): Die Fernbedienung
    ist die einzige Quelle der Fahrbefehle, der Kreisel hat seinen
    Nullpunkt, Laser, Radsensoren und Lage laufen, die Karte kommt vom
    Kartenserver, der Standort ist bestätigt, die Aufnahme läuft. Letzte
    Zeile ``BEREIT …`` oder ``NICHT BEREIT: …``. Rückgabe 0, 1 nicht bereit,
    3 Umgebung.

``--beginnen --kennung K [--name N]``
    Kennung und Namen an die Aufnahme geben und sie beginnen lassen (dieselbe
    Kennung ersetzt beim Speichern eine vorhandene Durchfahrt).

``--fertig`` / ``--verwerfen``
    Aufnahme beenden: prüfen und, wenn gut, speichern / ohne Speichern.
    Die Antwort nennt Urteil und Grund, ohne Koordinaten.

``--liste [--ordner DIR]``
    Die Durchfahrten der laufenden Karte (Kennung, Name, Länge, Laserbild,
    Prüfung gegen die Karte und Vorschau des Schutzes), ohne Koordinaten.

Ausgaben enthalten keine Koordinaten (Wohnungsdaten bleiben am Roboter).
"""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys
import time
from typing import Optional, Sequence

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'src' / 'robot_navigation', REPO / 'src' / 'amadeus_map_identity'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import kartiersitzung as sitzung  # noqa: E402
import raumfahrt_pruefen as rf  # noqa: E402

OK, NICHT_BEREIT, BELEGT, AUFRUF = 0, 1, 2, 3

AUFNAHME = 'durchfahrt_aufnahme'
AUFNAHME_STAND = f'/{AUFNAHME}/stand_json'
KARTENSERVER = 'karte_ansehen_map_server'
WIEDERGEFUNDEN = '/localization/ready'
STARTLAGE = '/initialpose'
# Vor dem Start darf im Netz niemand diese Themen senden oder empfangen
# (dazu die der Kartiersitzung: Fahrbefehle, Fernbedienung, Karte).
FREI_ZUSATZ = (WIEDERGEFUNDEN, STARTLAGE, AUFNAHME_STAND)
# Knoten, die vor dem Start nirgends laufen dürfen: die der Raumfahrt und der
# Kartiersitzung, die übrigen Fahr- und Kartenstarts und die Aufnahme.
KONFLIKT_KNOTEN = rf.KONFLIKT_KNOTEN | frozenset((AUFNAHME,))
BEOBACHTER = ('anlernen_',) + sitzung.BEOBACHTER
STANDORT_ALTER_S = 2.0
STAND_ALTER_S = 30.0          # der Stand der Aufnahme kommt gelatcht, mindestens alle 20 Lagen


# ---------------------------------------------------------------------------
#  Bewerten (rein, ohne ROS testbar)
# ---------------------------------------------------------------------------

def bewerte_vor_start(g: dict, antrieb: bool, auftrag: Optional[str] = None,
                      heute: Optional[date] = None,
                      gefahren: Sequence[Optional[str]] = ()) -> tuple[bool, list[str]]:
    """Graph vor dem Start -> (frei, Zeilen).

    ``g``: endpunkte {Thema: (Sender, Empfänger)} und knoten (Namen im Netz,
    ohne die eigenen). ``auftrag``: erste Überschrift von AUFTRAG.md (nur mit
    Antrieb gewertet). ``gefahren``: Gründe aus der Prüfung des Startprozesses
    (SIGINT, Vordergrund, SIGHUP; None = in Ordnung).
    """
    frei, zeilen = sitzung.bewerte_vor_start(g)
    letzte = zeilen.pop()
    gruende = [] if frei else [letzte.split(' – ', 1)[1]]
    for thema in FREI_ZUSATZ:
        sender, empfaenger = (g.get('endpunkte') or {}).get(thema, ([], []))
        uebrig = [e for e in empfaenger if not e.startswith(BEOBACHTER)]
        zeilen.append(f'{thema}: Sender ' + (', '.join(sorted(sender)) or 'keiner')
                      + '; Empfänger ' + (', '.join(sorted(uebrig)) or 'keiner'))
        if sender or uebrig:
            gruende.append(f'auf {thema} ist schon jemand: '
                           + ', '.join(sorted(set(sender) | set(uebrig))))
    knoten = sorted(set(g.get('knoten') or []))
    # die der Kartiersitzung nennt schon sitzung.bewerte_vor_start
    stoert = [k for k in knoten if k in KONFLIKT_KNOTEN and k not in sitzung.SITZUNGSKNOTEN]
    if stoert:
        gruende.append('Knoten einer Raumfahrt oder Aufnahme laufen schon im Netz: '
                       + ', '.join(stoert))
    if antrieb:
        auftrag_gruende = rf.auftrag_gruende(auftrag, heute)
        zeilen.append('Auftrag: ' + ('Freigabe mit Antrieb festgehalten' if not auftrag_gruende
                                     else 'keine gültige Freigabe'))
        gruende += auftrag_gruende
    gruende += [g for g in gefahren if g]
    zeilen.append('VOR DEM START: frei' if not gruende else
                  'VOR DEM START: NICHT FREI – ' + '; '.join(gruende))
    return not gruende, zeilen


def bewerte(b: dict, antrieb: bool) -> tuple[bool, list[str]]:
    """Beobachtung während des Starts -> (bereit, Zeilen).

    ``b``: cmd_sender, cmd_empfaenger, joy_sender, joy_empfaenger, sekunden,
    scan_anzahl, lage_anzahl, rad_anzahl, kreisel (dict oder None),
    tf_alter_s (None = keine Lage map -> base_link), karte_quellen,
    karte (dict breite/hoehe/raster oder None), standort ((Alter s, bool)
    oder None), aufnahme (Stand der Aufnahme als dict oder None),
    aufnahme_da (Knoten im Netz).
    """
    gruende, zeilen = [], []
    # Einzige Quelle: DualShock -> joy_node -> teleop_twist_joy_node -> /cmd_vel
    # -> (nur mit Antrieb) base_hardware. Die Aufnahme liest keine Fahrbefehle.
    sitzung._endpunkte(zeilen, gruende, sitzung.FERNBEDIENUNG, b.get('joy_sender'),
                       b.get('joy_empfaenger'), [sitzung.JOY], [sitzung.SENDER])
    sitzung._endpunkte(zeilen, gruende, sitzung.FAHRBEFEHLE, b.get('cmd_sender'),
                       b.get('cmd_empfaenger'), [sitzung.SENDER],
                       [sitzung.EMPFAENGER] if antrieb else [])
    kreisel = b.get('kreisel')
    if kreisel is None:
        zeilen.append('Kreisel: meldet nichts')
        gruende.append('Kreisel meldet keinen Zustand – nicht bewegen')
    elif kreisel.get('ready') is True:
        zeilen.append('Kreisel: bereit, Nullpunkt gemessen')
    else:
        grund = kreisel.get('latched_fault') or kreisel.get('reason') or '?'
        zeilen.append(f'Kreisel: noch nicht bereit ({grund})')
        gruende.append(f'Kreisel noch nicht bereit ({grund}) – Amadeus nicht bewegen, bis '
                       'BEREIT gemeldet wird')
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    for name, thema, anzahl, hinweis in (
            ('Laser', sitzung.LASER, b.get('scan_anzahl', 0), ''),
            ('Radsensoren', sitzung.RAEDER, b.get('rad_anzahl', 0),
             ' – Not-Halt gelöst? Ohne Strom antwortet der Antrieb über RS485 nicht'),
            ('Lage', sitzung.LAGE, b.get('lage_anzahl', 0), '')):
        rate = anzahl / sekunden
        zeilen.append(f'{name} {thema}: {rate:.1f} je Sekunde')
        if rate < sitzung.MINDESTRATE_HZ:
            gruende.append(f'{name} {thema} zu selten ({rate:.1f}/s, mindestens '
                           f'{sitzung.MINDESTRATE_HZ:.0f}/s){hinweis}')
    quellen = sorted(b.get('karte_quellen') or [])
    karte = b.get('karte')
    zeilen.append('Karte /map: ' + (f'{karte["breite"]} × {karte["hoehe"]} Zellen, Raster '
                                    f'{karte["raster"] * 100:.1f} cm' if karte else 'keine')
                  + '; Quelle ' + (', '.join(quellen) or 'keine'))
    if karte is None or quellen != [KARTENSERVER]:
        gruende.append('Karte sollte genau vom Kartenserver der gespeicherten Fassung kommen '
                       f'({KARTENSERVER}), kommt von: ' + (', '.join(quellen) or 'niemandem'))
    alter = b.get('tf_alter_s')
    if alter is None:
        zeilen.append('Lage map -> base_link: keine')
        gruende.append('keine Lage auf der Karte (AMCL hat noch keinen Standort)')
    else:
        zeilen.append(f'Lage map -> base_link: {alter:.2f} s alt')
        if alter > sitzung.LAGE_ALTER_S:
            gruende.append(f'Lage auf der Karte zu alt ({alter:.2f} s)')
    standort = b.get('standort')
    if standort is None:
        zeilen.append(f'Standort {WIEDERGEFUNDEN}: keine Meldung')
        gruende.append('der Wächter meldet keinen Standort')
    else:
        alt, wert = standort
        zeilen.append(f'Standort {WIEDERGEFUNDEN}: {"bestätigt" if wert else "nicht bestätigt"}'
                      f' ({alt:.1f} s alt)')
        if not wert:
            gruende.append('Standort nicht bestätigt – Amadeus stehen lassen; findet er sich '
                           'nicht, an eine Stelle mit Wänden in Sicht schieben (nur ohne '
                           'laufende Aufnahme) oder neu starten')
        elif alt > STANDORT_ALTER_S:
            gruende.append(f'Meldung des Standorts zu alt ({alt:.1f} s)')
    stand = b.get('aufnahme')
    if not b.get('aufnahme_da'):
        zeilen.append('Aufnahme: läuft nicht')
        gruende.append(f'Knoten {AUFNAHME} läuft nicht')
    elif stand is None:
        zeilen.append('Aufnahme: läuft, meldet noch keinen Stand')
        gruende.append('die Aufnahme meldet keinen Stand')
    else:
        zeilen.append(f'Aufnahme: {stand.get("zustand")}, Karte '
                      + ('gebunden' if stand.get('karte') else 'NICHT gebunden')
                      + (f', nimmt auf „{stand.get("kennung")}“: {stand.get("lagen")} Lagen, '
                         f'{stand.get("strecke_m")} m' if stand.get('zustand') == 'nimmt_auf'
                         else ''))
        if not stand.get('karte'):
            gruende.append('die Aufnahme hat keine Karte gebunden')
    zeilen.append('Verbindung zur App: ' + ('läuft' if b.get('app') else 'läuft nicht'))
    if gruende:
        zeilen.append('NICHT BEREIT: ' + '; '.join(gruende))
    else:
        zeilen.append('BEREIT' + (' (mit Antrieb: Halt in Reichweite, dann fahren)'
                                  if antrieb else ' (ohne Antrieb)'))
    return not gruende, zeilen


def liste_zeilen(eintraege: Sequence[dict], karte=None) -> list[str]:
    """Durchfahrten -> Zeilen ohne Koordinaten; mit Karte auch Prüfung und Vorschau."""
    from robot_navigation import durchfahrt
    if not eintraege:
        return ['Keine Durchfahrten zu dieser Karte.']
    zeilen = [f'{len(eintraege)} Durchfahrt(en) zu dieser Karte:']
    for e in eintraege:
        bild = e.get('bild')
        z = (f'- {e["id"]} „{e.get("name") or ""}“: {durchfahrt.laenge_m(e["weg"]):.2f} m, '
             f'{len(e["weg"])} Wegpunkte, Laserbild '
             + (f'{len(bild.punkte)} Punkte' if bild is not None else 'keins'))
        if karte is not None:
            u = durchfahrt.pruefen(karte, e)
            z += f'; Prüfung: {u["urteil"]}'
            hinweis = (u.get('schutz') or {}).get('hinweis')
            if u['urteil'] != durchfahrt.GUT:
                z += f' ({u["grund"]})'
            elif hinweis:
                z += f'; Vorschau: {hinweis}'
        zeilen.append(z)
    return zeilen


# ---------------------------------------------------------------------------
#  ROS-Teil
# ---------------------------------------------------------------------------

def _knoten(name):
    import rclpy
    import uuid
    rclpy.init()
    return rclpy, rclpy.create_node(f'anlernen_{name}_{uuid.uuid4().hex[:6]}')


def graph_vor_start(sekunden: float) -> dict:
    """Den Graphen der Domäne kennenlernen (nur lesen)."""
    rclpy, knoten = _knoten('vor_start')
    try:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        endpunkte = {}
        for thema in sitzung.FREI_THEMEN + FREI_ZUSATZ:
            endpunkte[thema] = (
                [i.node_name for i in knoten.get_publishers_info_by_topic(thema)],
                [i.node_name for i in knoten.get_subscriptions_info_by_topic(thema)])
        eigen = knoten.get_name()
        return {'endpunkte': endpunkte,
                'knoten': [n for n in knoten.get_node_names() if n != eigen]}
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


def beobachte(sekunden: float) -> dict:
    from nav_msgs.msg import OccupancyGrid, Odometry
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Bool, String
    import tf2_ros

    rclpy, knoten = _knoten('zustand')
    b = {'scan_anzahl': 0, 'lage_anzahl': 0, 'rad_anzahl': 0, 'karte': None, 'kreisel': None,
         'standort': None, 'aufnahme': None}
    zeiten = {}
    try:
        puffer = tf2_ros.Buffer()
        tf2_ros.TransformListener(puffer, knoten)

        def zaehle(schluessel):
            def f(_):
                b[schluessel] += 1
            return f

        def karte(m):
            b['karte'] = {'breite': m.info.width, 'hoehe': m.info.height,
                          'raster': float(m.info.resolution)}

        def json_in(schluessel):
            def f(m):
                try:
                    b[schluessel] = json.loads(m.data)
                except ValueError:
                    pass
            return f

        def standort(m):
            zeiten['standort'] = (time.monotonic(), bool(m.data))

        knoten.create_subscription(String, sitzung.KREISEL, json_in('kreisel'), 10)
        knoten.create_subscription(LaserScan, sitzung.LASER, zaehle('scan_anzahl'),
                                   qos_profile_sensor_data)
        knoten.create_subscription(Odometry, sitzung.LAGE, zaehle('lage_anzahl'),
                                   qos_profile_sensor_data)
        knoten.create_subscription(Odometry, sitzung.RAEDER, zaehle('rad_anzahl'),
                                   qos_profile_sensor_data)
        knoten.create_subscription(OccupancyGrid, '/map', karte, sitzung._fest())
        knoten.create_subscription(Bool, WIEDERGEFUNDEN, standort, 10)
        knoten.create_subscription(String, AUFNAHME_STAND, json_in('aufnahme'), sitzung._fest())
        ende = time.monotonic() + 2.0
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        b['scan_anzahl'] = b['lage_anzahl'] = b['rad_anzahl'] = 0
        beginn = time.monotonic()
        while time.monotonic() - beginn < sekunden:
            rclpy.spin_once(knoten, timeout_sec=0.05)
        b['sekunden'] = time.monotonic() - beginn
        for thema, schluessel in ((sitzung.FAHRBEFEHLE, 'cmd'), (sitzung.FERNBEDIENUNG, 'joy')):
            b[f'{schluessel}_sender'] = [i.node_name for i in
                                         knoten.get_publishers_info_by_topic(thema)]
            b[f'{schluessel}_empfaenger'] = [i.node_name for i in
                                             knoten.get_subscriptions_info_by_topic(thema)]
        b['karte_quellen'] = [i.node_name for i in knoten.get_publishers_info_by_topic('/map')]
        namen = knoten.get_node_names()
        b['app'] = 'rosbridge_websocket' in namen
        b['aufnahme_da'] = AUFNAHME in namen
        if 'standort' in zeiten:
            b['standort'] = (time.monotonic() - zeiten['standort'][0], zeiten['standort'][1])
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


def _warte(rclpy, knoten, zukunft, frist_s):
    ende = time.monotonic() + frist_s
    while not zukunft.done() and time.monotonic() < ende:
        rclpy.spin_once(knoten, timeout_sec=0.05)
    return zukunft.result() if zukunft.done() else None


def kennung_setzen(rclpy, knoten, kennung: str, name: str) -> Optional[str]:
    """Kennung und Name als Parameter der Aufnahme -> Fehlertext oder None."""
    from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
    from rcl_interfaces.srv import SetParameters
    kunde = knoten.create_client(SetParameters, f'/{AUFNAHME}/set_parameters')
    if not kunde.wait_for_service(timeout_sec=5.0):
        return f'Die Aufnahme ({AUFNAHME}) antwortet nicht – läuft der Start?'
    anfrage = SetParameters.Request(parameters=[
        Parameter(name=n, value=ParameterValue(type=ParameterType.PARAMETER_STRING,
                                               string_value=w))
        for n, w in (('kennung', kennung), ('name', name))])
    antwort = _warte(rclpy, knoten, kunde.call_async(anfrage), 10.0)
    if antwort is None:
        return 'Die Aufnahme hat Kennung und Namen nicht bestätigt.'
    abgelehnt = [r.reason or '?' for r in antwort.results if not r.successful]
    return ('Kennung oder Name abgelehnt: ' + '; '.join(abgelehnt)) if abgelehnt else None


def rufe(dienst: str, kennung: Optional[str] = None, name: str = '') -> tuple[int, str]:
    """Einen Dienst der Aufnahme rufen -> (Rückgabe, Antworttext)."""
    from std_srvs.srv import Trigger
    rclpy, knoten = _knoten(dienst)
    try:
        if kennung is not None:
            fehler = kennung_setzen(rclpy, knoten, kennung, name)
            if fehler:
                return NICHT_BEREIT, fehler
        kunde = knoten.create_client(Trigger, f'/{AUFNAHME}/{dienst}')
        if not kunde.wait_for_service(timeout_sec=5.0):
            return NICHT_BEREIT, f'Die Aufnahme ({AUFNAHME}) antwortet nicht – läuft der Start?'
        antwort = _warte(rclpy, knoten, kunde.call_async(Trigger.Request()), 60.0)
        if antwort is None:
            return NICHT_BEREIT, 'Die Aufnahme hat nicht geantwortet.'
        return (OK if antwort.success else NICHT_BEREIT), antwort.message
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


def liste(ordner: str) -> tuple[int, list[str]]:
    """Die Durchfahrten der Karte, die der Kartenserver gerade veröffentlicht."""
    from nav_msgs.msg import OccupancyGrid
    from robot_navigation import durchfahrt
    from robot_navigation.haltepunkt import AblageFehler
    from robot_navigation.tuerweg_planer import fingerabdruck_aus, gitter_aus_nachricht
    rclpy, knoten = _knoten('liste')
    karte = {}
    try:
        knoten.create_subscription(OccupancyGrid, '/map', lambda m: karte.setdefault('m', m),
                                   sitzung._fest())
        ende = time.monotonic() + 10.0
        while 'm' not in karte and time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
    finally:
        knoten.destroy_node()
        rclpy.shutdown()
    if 'm' not in karte:
        return NICHT_BEREIT, ['Keine Karte auf /map – läuft der Start?']
    abdruck = fingerabdruck_aus(karte['m'])
    if abdruck is None:
        return NICHT_BEREIT, ['Fingerabdruck der Karte nicht berechenbar.']
    pfad = durchfahrt.datei_fuer(Path(ordner).expanduser(), abdruck)
    try:
        eintraege = durchfahrt.laden(pfad, abdruck)
    except AblageFehler as fehler:
        return NICHT_BEREIT, [f'Ablage der Durchfahrten nicht lesbar: {fehler}']
    return OK, ([f'Karte {abdruck[:12]}'] + liste_zeilen(eintraege,
                                                         gitter_aus_nachricht(karte['m'])))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    art = p.add_mutually_exclusive_group(required=True)
    for name in ('--vorpruefung', '--vor-start', '--zustand', '--beginnen', '--fertig',
                 '--verwerfen', '--liste'):
        art.add_argument(name, action='store_true')
    antrieb = p.add_mutually_exclusive_group()
    antrieb.add_argument('--mit-antrieb', '--antrieb', action='store_true', dest='mit_antrieb')
    antrieb.add_argument('--ohne-antrieb', action='store_true')
    p.add_argument('--joy', type=int, default=0)
    p.add_argument('--sekunden', type=float, default=5.0)
    p.add_argument('--start-pid', type=int)
    p.add_argument('--kennung')
    p.add_argument('--name', default='')
    p.add_argument('--ordner', default='~/.local/share/amadeus/durchfahrten')
    p.add_argument('--proc', default='/proc', help=argparse.SUPPRESS)
    a = p.parse_args(argv)

    if (a.vorpruefung or a.zustand) and not (a.mit_antrieb or a.ohne_antrieb):
        print('Aufruf: --mit-antrieb oder --ohne-antrieb angeben.', file=sys.stderr)
        return AUFRUF
    if a.vorpruefung:
        code, zeilen = sitzung.vorpruefung(a.mit_antrieb, a.joy, proc=Path(a.proc))
        zeilen[0] = zeilen[0].replace('Kartiersitzung', 'Anlernen', 1)
        print('\n'.join(zeilen))
        return code
    if a.beginnen:
        from robot_navigation import haltepunkt
        if not a.kennung or not haltepunkt.KENNUNG.fullmatch(a.kennung):
            print('Aufruf: --kennung aus Buchstaben, Ziffern, _ und -, höchstens 40 Zeichen '
                  '(z. B. kueche_hinein).', file=sys.stderr)
            return AUFRUF
        if len(a.name) > haltepunkt.NAME_MAX:
            print(f'Aufruf: --name höchstens {haltepunkt.NAME_MAX} Zeichen.', file=sys.stderr)
            return AUFRUF
    try:
        import rclpy  # noqa: F401
    except ImportError:
        print('ABBRUCH: ROS-Umgebung nicht geladen.', file=sys.stderr)
        return AUFRUF
    if a.vor_start:
        proc = Path(a.proc)
        gefahren = []
        if a.start_pid is not None:
            gefahren.append(rf.sigint_gefahr(proc, a.start_pid))
            if a.mit_antrieb:
                gefahren += [rf.vordergrund_gefahr(proc, a.start_pid),
                             rf.sighup_gefahr(proc, a.start_pid)]
        auftrag = rf.auftrag_titel() if a.mit_antrieb else None
        frei, zeilen = bewerte_vor_start(graph_vor_start(max(2.0, a.sekunden)), a.mit_antrieb,
                                         auftrag, gefahren=gefahren)
        print('\n'.join(zeilen))
        return OK if frei else BELEGT
    if a.zustand:
        bereit, zeilen = bewerte(beobachte(max(1.0, a.sekunden)), a.mit_antrieb)
        print('\n'.join(zeilen))
        return OK if bereit else NICHT_BEREIT
    if a.liste:
        code, zeilen = liste(a.ordner)
        print('\n'.join(zeilen))
        return code
    dienst = 'beginnen' if a.beginnen else 'fertig' if a.fertig else 'verwerfen'
    code, text = rufe(dienst, a.kennung if a.beginnen else None, a.name)
    print(f'{dienst}: {"ja" if code == OK else "nein"} – {text}')
    return code


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Vorprüfung und Zustand der Raumfahrt auf der Handkarte (Stufe K-6b).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Abschnitte 9 und 10.6; MASTERPLAN §11, Nachtrag 07.12.2026). Nur lesen: Das
Werkzeug veröffentlicht nichts, sendet keine Fahrbefehle und startet oder
beendet nichts. Es gibt **keine Koordinaten** aus (keine Wohnungsdaten in
Berichte), nur Namen, Zustände, Anzahlen und Abstände.

Betriebsarten:

``--vor-start [--antrieb] [--sekunden S] [--start-pid PID]``
    Unmittelbar vor dem Start (start_raumfahrt.sh ruft es auf). NICHT FREI,
    wenn ein anderer Start von Amadeus läuft (auch App-Betrieb, Kartierdienst,
    „Karte ansehen“, Kartiersitzung, nav_*, SLAM, Erkunder, ein wartender
    Raumauftrag), wenn im ganzen Netz (Domäne) jemand /map, ein /cmd_vel*-
    Thema, Raumaufträge, den NOT-AUS oder die Wiederfinden-Freigabe sendet
    oder /cmd_vel* empfängt, wenn ein Knoten der Raumfahrt oder rosapi schon
    läuft, ein Gerät fehlt oder von einem eigenen Prozess geöffnet ist (Laser,
    Kreisel, RS485 – auch ohne Antrieb, dort liest der Leser der Radsensoren)
    oder ein Paket fehlt. Mit ``--antrieb`` zusätzlich: Der Auftrag in
    docs/handkartierung/AUFTRAG.md ist nicht „keiner“ und nicht „ohne
    Antrieb“, und der Start (``--start-pid``) hängt nicht ungeschützt an einem
    Terminal (ein SIGHUP beendete den Antrieb ohne Stoppbefehl).
    Rückgabe 0 frei, 2 nicht frei.

``--zustand [--antrieb | --ohne-antrieb] [--timeout S]``
    Während der Start läuft, vor jedem Raumauftrag (erst Stillstand, dann
    Bewegung, AGENTS.md §2.2). Ein lesender ROS-Knoten sammelt S Sekunden
    (Vorgabe 4) und meldet Odometrie, HWT-Prüfung, Wiederfinden, Position für
    die App, Bindung von Karte und Räumen, je Raum Fahrziel und Freiraum
    (mindestens 0,45 m wie in der App), NOT-AUS, Verbindung zur App,
    Kollisionsmonitor (aktiv, nur der Laser), Laserpunkte im Haltebereich,
    Fahrbefehlskette, Fahrtor, Nav2 und Mission. Ob mit Antrieb, liest es aus
    dem Netz (base_hardware oder Leser der Radsensoren); ``--antrieb`` oder
    ``--ohne-antrieb`` verlangen den Modus zusätzlich. Letzte Zeile:
    ``BEREIT (ohne Antrieb)``, ``BEREIT (mit Antrieb)`` oder
    ``NICHT BEREIT: <Gründe>``. Rückgabe 0 BEREIT, 2 sonst.

``--neueste-fassung``
    NAME/VERSION der neuesten Fassung im Kartenspeicher (für
    start_raumfahrt.sh ohne ``--fassung``). Rückgabe 0, 3 ohne Fassung.
"""
from __future__ import annotations

import argparse
import filecmp
import glob
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Callable, Optional, Sequence
import uuid

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
# Werkzeuge und reine Bausteine aus diesem Stand (wie wiederfinden_messen.py)
for _pfad in (REPO / 'src' / 'robot_navigation', REPO / 'src' / 'amadeus_map_identity', HIER):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402
import kartiersitzung as sitzung  # noqa: E402
from robot_navigation.localization_contract import (  # noqa: E402
    decode_map_manager_binding, decode_semantic_binding)

FREI = BEREIT = 0
NICHT_FREI = NICHT_BEREIT = 2
AUFRUF = 3

# ---------------------------------------------------------------------------
#  Vorgaben
# ---------------------------------------------------------------------------

# Pakete des Starts (raumfahrt.launch.py mit Basis und Kern); dazu der
# Lasertreiber aus stl27l.launch.py.
PAKETE = ('nav2_amcl', 'nav2_collision_monitor', 'nav2_bt_navigator', 'nav2_controller',
          'nav2_planner', 'nav2_behaviors', 'nav2_velocity_smoother', 'nav2_lifecycle_manager',
          'nav2_map_server', 'robot_localization', 'rosbridge_server', 'safety_monitor',
          'mission_manager', 'robot_navigation', 'amadeus_lidar_bringup',
          'robot_state_estimation', 'base_hardware', 'robot_map_manager',
          'semantic_map_manager', 'ldlidar_stl_ros2')
# Laser /dev/amadeus_lidar, RS485 /dev/ttyUSB_BASE (encoder_shadow.yaml und
# base_hardware_params.yaml), Kreisel /dev/ttyUSB_HWT601 (hwt601_shadow.yaml);
# dieselben Geräte wie in der Kartiersitzung. Das RS485 braucht auch die
# Fahrt ohne Antrieb: Dort liest der Leser der Radsensoren.
GERAETE = sitzung.GERAETE
AUFTRAG = REPO / 'docs' / 'handkartierung' / 'AUFTRAG.md'
RAUMAUFTRAG = 'raumauftrag.py'

EIGENER_KNOTEN = 'raumfahrt_pruefen_'
# Nur mitlesende Knoten: dieses Werkzeug, das der Kartiersitzung und
# ros2-Kommandos wie topic echo/hz. Als Sender zählen auch sie.
BEOBACHTER = (EIGENER_KNOTEN, '_ros2cli_', 'kartiersitzung_')

FAHRBEFEHL_PRAEFIX = '/cmd_vel'
NOTAUS = '/safety/estop'
NOTAUS_ANFORDERUNG = '/safety/estop_request'
RAUMBEFEHL = '/mission_manager/command_json'
WIEDERGEFUNDEN = '/localization/ready'
# Vor dem Start darf niemand diese Themen senden (dazu /cmd_vel*).
SENDEVERBOT_VOR_START = ('/map', RAUMBEFEHL, NOTAUS, NOTAUS_ANFORDERUNG, WIEDERGEFUNDEN)

ANTRIEB_KNOTEN = 'base_hardware'
LESER_KNOTEN = 'hwt601_encoder_shadow_reader'
# Knoten, die der Start der Raumfahrt anlegt (Basis, Kern, Karte, App-Dienste)
RAUMFAHRT_KNOTEN = (
    'amadeus_stl27l', 'stl27l_static_tf', 'scan_vereinheitlichen', 'hwt601_shadow_reader',
    'hwt601_shadow', 'hwt601_mapping_ekf', LESER_KNOTEN, ANTRIEB_KNOTEN,
    'karte_ansehen_map_server', 'karte_ansehen_lifecycle', 'robot_map_manager',
    'semantic_map_manager', 'rosbridge_websocket', 'amcl', 'lifecycle_manager_amcl',
    'localization_guard', 'global_scan_localizer', 'planner_server', 'controller_server',
    'behavior_server', 'bt_navigator', 'velocity_smoother', 'lifecycle_manager_navigation',
    'collision_monitor', 'lifecycle_manager_collision', 'cmd_vel_mission_gate',
    'safety_monitor', 'mission_manager')
# Diese Knoten dürfen vor dem Start nirgends im Netz laufen: die der
# Raumfahrt, die einer Kartiersitzung und die übrigen Fahr- und Kartenstarts.
KONFLIKT_KNOTEN = frozenset(RAUMFAHRT_KNOTEN) | frozenset(sitzung.SITZUNGSKNOTEN) | frozenset((
    'map_server', 'slam_toolbox', 'explore', 'explore_node', 'bt_orchestrator', 'rtabmap',
    'tf_map_odom', 'lifecycle_manager_localization', 'hwt601_lidar_observer', 'kartierdienst'))

# Nav2-Knoten mit Lebenszyklus; der Kollisionsmonitor hat eine eigene Zeile.
NAV2_KNOTEN = ('amcl', 'planner_server', 'controller_server', 'behavior_server',
               'bt_navigator', 'velocity_smoother')
MONITOR = 'collision_monitor'
LEBENSZYKLUS_KNOTEN = NAV2_KNOTEN + (MONITOR,)

# Fahrbefehlskette des Kerns: controller_server -> /cmd_vel_nav_raw ->
# Fahrtor -> /cmd_vel_nav -> velocity_smoother -> /cmd_vel_smoothed ->
# collision_monitor -> /cmd_vel -> (nur mit Antrieb) base_hardware.
ERWARTETE_SENDER = {
    '/cmd_vel_nav_raw': ('controller_server',),
    '/cmd_vel_nav': ('cmd_vel_mission_gate',),
    '/cmd_vel_smoothed': ('velocity_smoother',),
    '/cmd_vel': (MONITOR,),
}
# behavior_server sendet ins Leere (umgelenkt, Rückfallverhalten gesperrt).
GESPERRT = '/cmd_vel_recovery_blocked'
ERLAUBTE_SENDER = {GESPERRT: ('behavior_server',)}
KEIN_EMPFAENGER = (GESPERRT,)

# Kollisionsmonitor (src/robot_bringup/config/kollisionsmonitor_raumfahrt.yaml)
MONITOR_QUELLEN = ['laser']
MONITOR_LASERTHEMA = '/scan_normiert'
HALTEBEREICH = ((0.43, 0.25), (0.43, -0.25), (0.31, -0.25), (0.31, 0.25))   # base_link [m]
HALT_AB_MEHR_ALS = 3                                                          # max_points
MONITOR_PARAMETER = ('observation_sources', 'laser.topic', 'StopVorne.points',
                     'StopVorne.max_points')

# Fahrtor (cmd_vel_mission_gate) für die Raumfahrt; hwt601_active_drive = Antrieb
TOR_SOLL = {
    'require_localization': True,
    'allow_localization_search': False,
    'require_near_field': False,
    'room_motion_without_near_field': True,
    'require_hwt601_fusion': True,
    'hwt_development_contract': False,
    'allow_explore_mission': False,
    'allow_stage3_motion_diagnostic': False,
}
TOR_PARAMETER = tuple(TOR_SOLL) + ('hwt601_active_drive',)

# Verbindung zur App (app_dienste.launch.py, app_modus raumfahrt). rosbridge
# vereinigt topics_glob mit der Sendeliste; eine leere Liste („“) heißt dort
# unbegrenzt. Dienste bleiben zu ([]), Aktionen nur die, die es nicht gibt.
APP_KNOTEN = 'rosbridge_websocket'
APP_PARAMETER = ('topics_pub_glob', 'topics_glob', 'services_glob', 'actions_glob')
APP_MUSS_SENDEN = (NOTAUS_ANFORDERUNG, RAUMBEFEHL)
APP_KEINE_AKTION = '/rosbridge_keine_aktion'

GO_TO_ROOM_ECHT = 'nav2_explicit_opt_in'

# Freiraum um ein Fahrziel wie in der App (RobotMapModels.swift,
# NavigationGoalPolicy): mindestens 0,45 m bis zur nächsten belegten (ab 65)
# oder unbekannten Zelle oder zum Kartenrand. Grund: kollisionsmonitor_raumfahrt.yaml.
FREIRAUM_M = 0.45
BELEGT_AB = 65

ALTER_S = 1.0          # Odometrie, HWT-Prüfung, Wiederfinden, NOT-AUS, Laser, Mission
POSE_ALTER_S = 1.5     # Punkt in der App nur bis 1,5 s
STATUS_ALTER_S = 5.0   # Karten- und Raumspeicher (alle 2 s, Wächter: 5 s)
MINDESTRATE_HZ = 5.0
WARMLAUF_S = 2.0
DIENST_FRIST_S = 3.0

# Geladene Umgebung gegen diesen Stand (nur Hinweis): Name, Paket, Pfad im
# Paket („*/…“ = Python-Modul), Pfad in diesem Stand.
VERGLEICHE = (
    ('Laserstart', 'amadeus_lidar_bringup', 'share/amadeus_lidar_bringup/launch/stl27l.launch.py',
     'src/amadeus_lidar_bringup/launch/stl27l.launch.py'),
    ('Kreiselstart', 'robot_state_estimation',
     'share/robot_state_estimation/launch/hwt601_shadow.launch.py',
     'src/robot_state_estimation/launch/hwt601_shadow.launch.py'),
    ('EKF', 'robot_state_estimation', 'share/robot_state_estimation/config/ekf_hwt601_mapping.yaml',
     'src/robot_state_estimation/config/ekf_hwt601_mapping.yaml'),
    ('Radsensoren', 'base_hardware', 'share/base_hardware/config/encoder_shadow.yaml',
     'src/base_hardware/config/encoder_shadow.yaml'),
    ('Antrieb', 'base_hardware', 'share/base_hardware/config/base_hardware_params.yaml',
     'src/base_hardware/config/base_hardware_params.yaml'),
    ('Nav2-Profil', 'robot_navigation', 'share/robot_navigation/config/nav2_params_real.yaml',
     'src/robot_navigation/config/nav2_params_real.yaml'),
    ('Fahrtor', 'robot_navigation', '*/robot_navigation/cmd_vel_mission_gate.py',
     'src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py'),
    ('Wächter', 'robot_navigation', '*/robot_navigation/localization_guard.py',
     'src/robot_navigation/robot_navigation/localization_guard.py'),
    ('Missionsdienst', 'mission_manager', '*/mission_manager/mission_manager_node.py',
     'src/mission_manager/mission_manager/mission_manager_node.py'),
    ('Missionskatalog', 'mission_manager', 'share/mission_manager/config/mission_catalog.yaml',
     'src/mission_manager/config/mission_catalog.yaml'),
    ('NOT-AUS-Knoten', 'safety_monitor', '*/safety_monitor/safety_monitor_node.py',
     'src/safety_monitor/safety_monitor/safety_monitor_node.py'),
)


# ---------------------------------------------------------------------------
#  Kleinigkeiten
# ---------------------------------------------------------------------------

def zahl(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def vor(alter: Optional[float]) -> str:
    return 'nie' if alter is None else f'vor {zahl(alter)} s'


def kurz(text, laenge: int = 140) -> str:
    text = ' '.join(str(text).split())
    return text if len(text) <= laenge else text[:laenge - 1] + '…'


def ist_beobachter(name: str) -> bool:
    return name.startswith(BEOBACHTER)


def liste(namen) -> str:
    return ', '.join(namen) or 'keiner'


# ---------------------------------------------------------------------------
#  Vor dem Start: Prozesse, Geräte, Pakete, Auftrag, Terminal (ohne ROS)
# ---------------------------------------------------------------------------

def eigene_pids(proc: Path, pid: int) -> set[str]:
    """Der eigene Prozess und seine Vorfahren (Startskript, Shell, nohup …), ohne PID 1."""
    eigen: set[str] = set()
    aktuell = str(pid)
    for _ in range(64):
        if not aktuell.isdigit() or aktuell in ('0', '1') or aktuell in eigen:
            break
        eigen.add(aktuell)
        try:
            text = (proc / aktuell / 'status').read_text(errors='replace')
        except OSError:
            break
        aktuell = next((z.split(':', 1)[1].strip() for z in text.splitlines()
                        if z.startswith('PPid:')), '0')
    return eigen


def bezeichnung(argv: Sequence[str]) -> Optional[str]:
    """Was dieser Prozess ist, oder None, wenn er neben der Raumfahrt nicht stört.

    Zuerst die Regeln von karte_ansehen_pruefen.py (Knoten der Pakete, Starts
    der Handkartierung, ros2 launch/run/topic pub, Kartierdienst), dann:
    ein Raumauftrag, der nicht nur beobachtet; eine Startdatei, die ein
    Python-Prozess direkt ausführt (z. B. raumfahrt.launch.py in einer Probe);
    ein Startskript ``start_*.sh``. Erkannt wird nur an Programm und
    Skriptpfad, nie an losen Wörtern einer Shell-Kommandozeile.
    """
    argv = list(argv)
    name = pruefen._bezeichnung(argv)
    if name:
        return name
    if len(argv) < 2:
        return None
    programm = os.path.basename(argv[0])
    if os.path.basename(argv[1]) == RAUMAUFTRAG:
        return None if '--beobachten' in argv[2:] else 'Raumauftrag'
    if programm.startswith('python'):
        start = next((t for t in argv[1:] if t.endswith('.launch.py') and ' ' not in t), None)
        if start:
            return f'Start {os.path.basename(start)[:-len(".launch.py")]}'
    if programm in ('bash', 'sh', 'dash') and '-c' not in argv[1:]:
        skript = next((t for t in argv[1:] if not t.startswith('-')), '')
        if (' ' not in skript and os.path.basename(skript).startswith('start_')
                and skript.endswith('.sh')):
            return f'Startskript {os.path.basename(skript)}'
    return None


def fremde_starts(proc: Path = Path('/proc'), pid: Optional[int] = None) -> list[str]:
    """Andere Starts von Amadeus; der eigene Prozess und seine Vorfahren zählen nicht."""
    eigen = eigene_pids(proc, os.getpid() if pid is None else pid)
    try:
        eintraege = sorted((e.name for e in proc.iterdir() if e.name.isdigit()), key=int)
    except OSError:
        return [f'{proc} nicht lesbar']
    funde = []
    for nummer in eintraege:
        if nummer in eigen:
            continue
        argv = pruefen._argumente(nummer, proc)
        name = bezeichnung(argv) if argv else None
        if name:
            funde.append(f'PID {nummer}: {name}')
    return funde


def fehlende_pakete(pakete: Sequence[str] = PAKETE,
                    finder: Optional[Callable[[str], Optional[str]]] = None
                    ) -> tuple[list[str], Optional[str]]:
    """(fehlende Pakete, Fehler); ``finder`` liefert den Präfix oder None."""
    if finder is None:
        finder = _paketpraefix_finder()
        if finder is None:
            return list(pakete), 'ament_index_python fehlt (ROS-Umgebung nicht geladen)'
    return [p for p in pakete if not finder(p)], None


def _paketpraefix_finder() -> Optional[Callable[[str], Optional[str]]]:
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    except ImportError:
        return None

    def finder(name: str) -> Optional[str]:
        try:
            return get_package_prefix(name)
        except (PackageNotFoundError, ValueError):
            return None
    return finder


def geraete_befund(geraete=GERAETE, proc: Path = Path('/proc')) -> list[dict]:
    """Je Gerät: Pfad, echter Pfad (None = fehlt), eigene Prozesse, die es offen haben."""
    ziele = {name: os.path.realpath(pfad) for name, pfad in geraete if os.path.exists(pfad)}
    nutzer = sitzung.geraete_nutzer(ziele, proc)
    return [{'name': name, 'pfad': pfad, 'echt': ziele.get(name),
             'nutzer': list(nutzer.get(name, []))} for name, pfad in geraete]


def auftrag_titel(datei: Path = AUFTRAG) -> Optional[str]:
    """Erste Überschrift von AUFTRAG.md; None, wenn die Datei fehlt."""
    try:
        text = datei.read_text(encoding='utf-8')
    except (OSError, UnicodeError):
        return None
    return next((z.lstrip('#').strip() for z in text.splitlines() if z.startswith('#')), '')


def auftrag_gruende(titel: Optional[str]) -> list[str]:
    """Gründe gegen eine Fahrt laut Auftrag (nur die eindeutigen Fälle)."""
    if titel is None:
        return ['Auftrag nicht lesbar (docs/handkartierung/AUFTRAG.md) – ohne festgehaltene '
                'Freigabe keine Fahrt']
    inhalt = (titel.split(':', 1)[1] if ':' in titel else titel).strip().casefold()
    if not inhalt or inhalt.startswith('keiner') or inhalt.startswith('kein '):
        return ['kein aktueller Auftrag in docs/handkartierung/AUFTRAG.md – ohne festgehaltene '
                'Freigabe keine Fahrt']
    if 'ohne antrieb' in inhalt:
        return ['der aktuelle Auftrag ist ohne Antrieb (docs/handkartierung/AUFTRAG.md)']
    return []


def sighup_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn ein Abbruch des Terminals (SIGHUP) den Start beenden könnte.

    Gefahr nur, wenn der Start ein steuerndes Terminal hat und SIGHUP nicht
    ignoriert (nohup ignoriert es, ein Start in eigener Sitzung hat keins).
    """
    try:
        stat = (proc / str(pid) / 'stat').read_text(errors='replace')
        status = (proc / str(pid) / 'status').read_text(errors='replace')
        terminal = int(stat.rsplit(')', 1)[1].split()[4])
        maske = next(z.split()[1] for z in status.splitlines() if z.startswith('SigIgn:'))
        ignoriert = bool(int(maske, 16) & 1)            # SIGHUP = 1 -> Bit 0
    except (OSError, IndexError, ValueError, StopIteration):
        return f'Terminal des Starts (PID {pid}) nicht prüfbar'
    if terminal != 0 and not ignoriert:
        return ('der Start hängt an einem Terminal und ignoriert SIGHUP nicht: Bricht die '
                'Verbindung ab, endet der Antrieb ohne Stoppbefehl. Mit nohup … < /dev/null & '
                'starten (tools/kartierung/README.md)')
    return None


def _installiert(praefix: str, muster: str) -> Optional[str]:
    if not muster.startswith('*/'):
        pfad = os.path.join(praefix, muster)
        return pfad if os.path.isfile(pfad) else None
    rest = muster[2:]
    for ort in ('lib/python3*/site-packages', 'local/lib/python3*/dist-packages'):
        treffer = sorted(glob.glob(os.path.join(praefix, ort, rest)))
        if treffer:
            return treffer[0]
    return None


def installierte_vergleiche(finder: Optional[Callable[[str], Optional[str]]] = None
                            ) -> list[str]:
    """Hinweis, ob die geladenen Pakete diesem Stand gleichen (kein Grund gegen den Start)."""
    if finder is None:
        finder = _paketpraefix_finder()
        if finder is None:
            return []
    gleich, anders, fehlt = [], [], []
    for name, paket, muster, eigen in VERGLEICHE:
        praefix = finder(paket)
        pfad = _installiert(praefix, muster) if praefix else None
        if pfad is None:
            fehlt.append(name)
        elif filecmp.cmp(pfad, REPO / eigen, shallow=False):
            gleich.append(name)
        else:
            anders.append(name)
    zeilen = ['Geladene Umgebung gegen diesen Stand: gleich ' + (', '.join(gleich) or '–')]
    if anders:
        zeilen.append('  ANDERS als in diesem Stand: ' + ', '.join(anders))
    if fehlt:
        zeilen.append('  nicht gefunden: ' + ', '.join(fehlt))
    return zeilen


def bewerte_vor_start(befund: dict, antrieb: bool) -> tuple[bool, list[str]]:
    """Befund vor dem Start -> (frei, Zeilen).

    ``befund``: pakete_fehlen (Liste), pakete_fehler (Text oder None),
    pakete_anzahl, geraete (Liste aus geraete_befund), prozesse (Liste aus
    fremde_starts), auftrag (Titel oder None; nur mit Antrieb), sighup (Grund
    oder None), sighup_geprueft, graph ({'endpunkte': {Thema: (Sender,
    Empfänger)}, 'knoten': [...]} oder None), graph_fehler, vergleiche (Zeilen).
    """
    zeilen = [f'Vorprüfung Raumfahrt {"MIT" if antrieb else "OHNE"} Antrieb']
    gruende: list[str] = []

    fehlen = list(befund.get('pakete_fehlen') or [])
    if befund.get('pakete_fehler'):
        zeilen.append(f'Pakete: nicht prüfbar ({befund["pakete_fehler"]})')
        gruende.append(f'Pakete nicht prüfbar ({befund["pakete_fehler"]})')
    elif fehlen:
        zeilen.append('Pakete: es fehlen ' + ', '.join(fehlen))
        gruende.append('Paket fehlt: ' + ', '.join(fehlen))
    else:
        zeilen.append(f'Pakete: alle {befund.get("pakete_anzahl", len(PAKETE))} vorhanden')

    geraete = befund.get('geraete')
    if not geraete:
        zeilen.append('Geräte: nicht geprüft')
        gruende.append('Geräte nicht geprüft')
    for g in geraete or []:
        if g.get('echt') is None:
            zeilen.append(f'{g["name"]}: {g["pfad"]} fehlt')
            gruende.append(f'{g["name"]} {g["pfad"]} fehlt')
        elif g.get('nutzer'):
            zeilen.append(f'{g["name"]}: {g["echt"]} belegt von ' + ', '.join(g['nutzer']))
            gruende.append(f'{g["name"]} {g["pfad"]} ist schon geöffnet (' + ', '.join(g['nutzer'])
                           + ')')
        else:
            zeilen.append(f'{g["name"]}: {g["echt"]} vorhanden, von keinem eigenen Prozess '
                          'geöffnet')

    prozesse = list(befund.get('prozesse') or [])
    if prozesse:
        zeilen.append('Es läuft schon: ' + '; '.join(prozesse))
        gruende.append('es läuft schon ein anderer Start (' + '; '.join(prozesse) + ')')
    else:
        zeilen.append('Prozesse: kein anderer Start von Amadeus')

    if antrieb:
        titel = befund.get('auftrag')
        zeilen.append('Auftrag (docs/handkartierung/AUFTRAG.md): '
                      + (kurz(titel) if titel else 'nicht lesbar'))
        gruende.extend(auftrag_gruende(titel))
        if befund.get('sighup'):
            zeilen.append(f'Terminal: {befund["sighup"]}')
            gruende.append(befund['sighup'])
        elif befund.get('sighup_geprueft'):
            zeilen.append('Terminal: kein SIGHUP-Risiko (nohup oder ohne Terminal)')
        else:
            zeilen.append('Terminal: nicht geprüft (ohne --start-pid)')

    graph = befund.get('graph')
    if graph is None:
        fehler = befund.get('graph_fehler') or 'keine Antwort'
        zeilen.append(f'Netz: nicht prüfbar ({fehler})')
        gruende.append(f'Netz nicht prüfbar ({fehler})')
    else:
        besetzt = []
        for thema, (sender, empfaenger) in sorted((graph.get('endpunkte') or {}).items()):
            sender = sorted(set(sender))
            empfaenger = sorted({e for e in empfaenger if not ist_beobachter(e)})
            if thema.startswith(FAHRBEFEHL_PRAEFIX):
                beteiligt = sorted(set(sender) | set(empfaenger))
                if beteiligt:
                    besetzt.append(thema)
                    zeilen.append(f'{thema}: Sender {liste(sender)}; '
                                  f'Empfänger {liste(empfaenger)}')
                    gruende.append(f'auf {thema} ist schon jemand: ' + ', '.join(beteiligt))
            elif sender:
                besetzt.append(thema)
                zeilen.append(f'{thema}: Sender {liste(sender)}')
                gruende.append(f'{thema} sendet schon: ' + ', '.join(sender))
        if not besetzt:
            zeilen.append('Netz: niemand sendet /map, /cmd_vel*, Raumaufträge, NOT-AUS oder '
                          'Wiederfinden; niemand empfängt /cmd_vel*')
        knoten = list(graph.get('knoten') or [])
        konflikt = sorted({k for k in knoten if k in KONFLIKT_KNOTEN})
        if konflikt:
            gruende.append('Knoten laufen schon im Netz: ' + ', '.join(konflikt))
        rosapi = sorted({k for k in knoten if k.startswith('rosapi')})
        if rosapi:
            gruende.append('rosapi läuft im Netz (über die App erreichbar): ' + ', '.join(rosapi))
        andere = sorted({k for k in knoten if k not in KONFLIKT_KNOTEN
                         and not k.startswith('rosapi') and not ist_beobachter(k)})
        zeilen.append('Knoten der Raumfahrt im Netz: ' + (', '.join(konflikt) or 'keine')
                      + '; andere: ' + (', '.join(andere) or 'keine'))

    zeilen.extend(befund.get('vergleiche') or [])
    zeilen.append('VOR DEM START: frei' if not gruende else
                  'VOR DEM START: NICHT FREI – ' + '; '.join(gruende))
    return not gruende, zeilen


def vor_start(antrieb: bool, *, proc: Path = Path('/proc'), pid: Optional[int] = None,
              geraete=GERAETE, finder=None, graph: Optional[Callable[[float], dict]] = None,
              auftrag: Path = AUFTRAG, start_pid: Optional[int] = None,
              sekunden: float = 4.0) -> tuple[int, list[str]]:
    """Alles sammeln und bewerten -> (Rückgabe, Zeilen). Prüfbar mit gespielten Quellen."""
    befund: dict = {'pakete_anzahl': len(PAKETE)}
    befund['pakete_fehlen'], befund['pakete_fehler'] = fehlende_pakete(PAKETE, finder)
    befund['geraete'] = geraete_befund(geraete, proc)
    befund['prozesse'] = fremde_starts(proc, pid)
    if antrieb:
        befund['auftrag'] = auftrag_titel(auftrag)
        if start_pid is not None:
            befund['sighup_geprueft'] = True
            befund['sighup'] = sighup_gefahr(proc, start_pid)
    befund['vergleiche'] = installierte_vergleiche(finder)
    try:
        befund['graph'] = (graph or graph_kennenlernen)(sekunden)
    except Exception as fehler:  # noqa: BLE001 - jeder Fehler heißt: Netz nicht prüfbar
        befund['graph'] = None
        befund['graph_fehler'] = kurz(f'{type(fehler).__name__}: {fehler}', 120)
    frei, zeilen = bewerte_vor_start(befund, antrieb)
    return (FREI if frei else NICHT_FREI), zeilen


def neueste_fassung(wurzel: Path) -> Optional[str]:
    """NAME/VERSION der neuesten Fassung (Reihenfolge wie karte_ansehen_pruefen --liste)."""
    alle = pruefen.fassungen(wurzel)
    return f'{alle[-1].name}/{alle[-1].version}' if alle else None


# ---------------------------------------------------------------------------
#  Zustand: rein rechnende Teile (ohne ROS, getestet)
# ---------------------------------------------------------------------------

def im_haltebereich(x: float, y: float, polygon: Sequence[tuple[float, float]]) -> bool:
    """Punkt im Polygon genau wie nav2_collision_monitor (Humble, Polygon::isPointInside)."""
    innen = False
    i = len(polygon) - 1
    for j in range(len(polygon)):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (y <= yi) == (y > yj):
            schnitt = xi + (y - yi) * (xj - xi) / (yj - yi)
            if schnitt > x:
                innen = not innen
        i = j
    return innen


def drehen(q: Sequence[float], v: Sequence[float]) -> tuple[float, float, float]:
    """Dreht den Vektor v mit dem Quaternion q in der Reihenfolge x, y, z, w wie tf2."""
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx))


def punkte_im_haltebereich(scan: dict, laser_tf, polygon=HALTEBEREICH) -> int:
    """Laserpunkte, die der Kollisionsmonitor im Haltebereich zählen würde.

    Wie die Scan-Quelle des Monitors (Humble): nur Strahlen mit
    range_min <= r <= range_max (NaN und unendlich fallen weg), Punkt
    (r cos a, r sin a, 0) im Laserrahmen, mit der Montagepose
    ``laser_tf = ((tx, ty, tz), (qx, qy, qz, qw))`` nach base_link.
    """
    (tx, ty, _tz), q = laser_tf
    anzahl = 0
    winkel0 = float(scan['angle_min'])
    schritt = float(scan['angle_increment'])
    r_min, r_max = float(scan['range_min']), float(scan['range_max'])
    for i, r in enumerate(scan['ranges']):
        r = float(r)
        if not (math.isfinite(r) and r_min <= r <= r_max):
            continue
        winkel = winkel0 + i * schritt
        bx, by, _ = drehen(q, (r * math.cos(winkel), r * math.sin(winkel), 0.0))
        if im_haltebereich(bx + tx, by + ty, polygon):
            anzahl += 1
    return anzahl


def freiraum_m(karte: Optional[dict], x: float, y: float) -> Optional[float]:
    """Freier Raum um (x, y) auf /map in Metern; None außerhalb der Karte.

    Wie die App (RobotMapModels.swift, clearance): Abstand vom Punkt zum Rand
    der nächsten Zelle, die nicht frei ist (belegt ab 65 oder unbekannt), oder
    zum Kartenrand (dahinter gilt alles als unbekannt).
    ``karte``: breite, hoehe, raster, ursprung (x, y, gier), daten.
    """
    import numpy as np

    if karte is None or not (math.isfinite(x) and math.isfinite(y)):
        return None
    breite, hoehe = int(karte['breite']), int(karte['hoehe'])
    raster = float(karte['raster'])
    ox, oy, gier = (float(w) for w in karte['ursprung'])
    if breite <= 0 or hoehe <= 0 or not math.isfinite(raster) or raster <= 0:
        return None
    daten = np.asarray(karte['daten'], dtype=np.int16)
    if daten.size != breite * hoehe:
        return None
    dx, dy = x - ox, y - oy
    lx = math.cos(gier) * dx + math.sin(gier) * dy
    ly = -math.sin(gier) * dx + math.cos(gier) * dy
    rand = max(raster * 1e-6, 1e-9)
    if lx < -rand or ly < -rand or lx > breite * raster + rand or ly > hoehe * raster + rand:
        return None
    gitter = daten.reshape(hoehe, breite)
    zeilen, spalten = np.nonzero((gitter >= BELEGT_AB) | (gitter < 0))
    bis_rand = max(0.0, min(lx, ly, breite * raster - lx, hoehe * raster - ly))
    if zeilen.size == 0:
        return bis_rand
    x0 = spalten * raster
    y0 = zeilen * raster
    ddx = np.maximum(np.maximum(x0 - lx, 0.0), lx - (x0 + raster))
    ddy = np.maximum(np.maximum(y0 - ly, 0.0), ly - (y0 + raster))
    return float(min(bis_rand, math.sqrt(float((ddx * ddx + ddy * ddy).min()))))


def raeume_pruefen(raumstatus: Optional[str], karte: Optional[dict]
                   ) -> tuple[list[str], list[str], list[str]]:
    """Je Raum: Fahrziel? im eigenen Raum? Freiraum (ohne Koordinaten).

    -> (Zeilen, Gründe, Namen der Räume, die eine Raumfahrt erreichen kann).
    Ein Raum ohne Fahrziel oder mit zu wenig Freiraum ist nur ein Hinweis;
    NICHT BEREIT erst, wenn kein Raum ein brauchbares Fahrziel hat.
    """
    try:
        import wiederfinden_messen as wf      # Raumliste und Polygon wie K-6a
    except ImportError as fehler:
        return ([f'Räume: nicht prüfbar ({kurz(fehler, 80)})'],
                ['Räume nicht prüfbar'], [])
    try:
        status = json.loads(raumstatus) if raumstatus else None
    except (TypeError, ValueError, RecursionError):
        status = None
    if not isinstance(status, dict):
        return ['Räume: Raumspeicher meldet nichts Lesbares'], ['Räume unbekannt'], []
    raeume = wf.raeume_aus_status(status)
    if not raeume:
        return ['Räume: keine'], ['keine Räume im Raumspeicher'], []
    zeilen = [f'Räume: {len(raeume)}' + ('' if karte is not None else ' (keine Karte /map)')]
    gruende = [] if karte is not None else ['keine Karte /map empfangen']
    fahrbereit = []
    for raum in raeume:
        name = raum['name']
        ziel = raum['ziel']
        if not ziel:
            zeilen.append(f'  {name}: kein Fahrziel')
            continue
        try:
            x, y = float(ziel['x']), float(ziel['y'])
        except (KeyError, TypeError, ValueError):
            x = y = math.nan
        if not (math.isfinite(x) and math.isfinite(y)):
            zeilen.append(f'  {name}: Fahrziel ungültig')
            continue
        innen = wf.im_polygon(x, y, raum['polygon'])
        frei = freiraum_m(karte, x, y)
        teil = f'  {name}: Fahrziel da, {"im" if innen else "NICHT im"} eigenen Raum, '
        if frei is None:
            zeilen.append(teil + ('außerhalb der Karte' if karte is not None
                                  else 'Freiraum unbekannt'))
            continue
        genug = frei >= FREIRAUM_M
        zeilen.append(teil + f'Freiraum {zahl(frei)} m – ' + ('genug' if genug else 'zu eng'))
        if innen and genug:
            fahrbereit.append(name)
    if fahrbereit:
        zeilen.append('Raumfahrt möglich nach: ' + ', '.join(fahrbereit))
    else:
        gruende.append('kein Raum mit Fahrziel und genug Freiraum (mindestens '
                       f'{zahl(FREIRAUM_M)} m)')
    return zeilen, gruende, fahrbereit


def polygon_aus_parameter(wert) -> Optional[list[tuple[float, float]]]:
    """Haltebereich aus dem Parameter: Humble 8 Zahlen, Jazzy Text „[[x, y], …]“."""
    if isinstance(wert, str):
        try:
            wert = [float(v) for paar in json.loads(wert) for v in paar]
        except (TypeError, ValueError, RecursionError):
            return None
    if (not isinstance(wert, (list, tuple)) or len(wert) < 6 or len(wert) % 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) for v in wert)):
        return None
    return [(float(wert[i]), float(wert[i + 1])) for i in range(0, len(wert), 2)]


def glob_liste(wert) -> Optional[list[str]]:
    """Liste der App-Verbindung lesen, „[/a, /b]“ wie rosbridge parse_glob_string.

    None, wenn sie fehlt, leer ist (bei rosbridge: unbegrenzt) oder nicht lesbar.
    """
    if not isinstance(wert, str):
        return None
    text = wert.strip()
    if not (text.startswith('[') and text.endswith(']')):
        return None
    return [t.strip().strip('\'"') for t in text[1:-1].split(',') if t.strip()]


def _modus(b: dict, erwartet: Optional[bool], zeilen: list, gruende: list) -> Optional[bool]:
    knoten = list(b.get('knoten') or [])
    doppelt = sorted({k for k in knoten if k in RAUMFAHRT_KNOTEN and knoten.count(k) > 1})
    if doppelt:
        gruende.append('doppelt im Netz: ' + ', '.join(doppelt))
    basis, leser = ANTRIEB_KNOTEN in knoten, LESER_KNOTEN in knoten
    antrieb: Optional[bool] = None
    if basis and leser:
        gruende.append('Antrieb und Leser der Radsensoren laufen beide (zwei Leser am RS485)')
    elif basis:
        antrieb = True
    elif leser:
        antrieb = False
    else:
        gruende.append('weder Antrieb (base_hardware) noch Leser der Radsensoren laufen')
    zeilen.append('Antrieb laut Netz: ' + {
        True: 'mit Antrieb (base_hardware läuft)',
        False: 'ohne Antrieb (nur der Leser der Radsensoren läuft)',
        None: 'unklar'}[antrieb])
    if erwartet is not None and antrieb is not None and antrieb != erwartet:
        gruende.append(f'verlangt {"mit" if erwartet else "ohne"} Antrieb, es läuft '
                       f'{"mit" if antrieb else "ohne"} Antrieb')
    return antrieb


def _odometrie(b: dict, zeilen: list, gruende: list) -> None:
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    rate = int(b.get('odom_anzahl') or 0) / sekunden
    alter = b.get('odom_alter_s')
    zeilen.append(f'Odometrie /odom: {zahl(rate, 1)} je Sekunde, zuletzt {vor(alter)}')
    if alter is None or alter > ALTER_S or rate < MINDESTRATE_HZ:
        gruende.append('Odometrie /odom fehlt, ist zu selten oder zu alt')


def _hwt(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list) -> None:
    hwt, alter = b.get('hwt'), b.get('hwt_alter_s')
    if not isinstance(hwt, dict) or alter is None:
        zeilen.append('HWT-Prüfung (/fusion/hwt601/status_json): meldet nichts')
        gruende.append('HWT-Prüfung des Fahrtors meldet nichts')
        return
    bereit = hwt.get('hwt_motion_ready') is True
    grund = kurz(hwt.get('reason') or '?', 80)
    zeilen.append(f'HWT-Prüfung: {"bereit" if bereit else "NICHT bereit"} ({grund}), '
                  f'zuletzt {vor(alter)}')
    if alter > ALTER_S:
        gruende.append('HWT-Prüfung zu alt')
    if not bereit:
        gruende.append(f'HWT-Prüfung nicht bereit ({grund}) – Kreisel-Nullpunkt oder '
                       'Radsensoren; Amadeus nicht bewegen')
    laut_tor = hwt.get('active_drive')
    if isinstance(laut_tor, bool) and antrieb is not None and laut_tor != antrieb:
        gruende.append(f'HWT-Prüfung im Fahrtor rechnet {"mit" if laut_tor else "ohne"} '
                       f'Antrieb, im Netz läuft es {"mit" if antrieb else "ohne"}')


def _wiederfinden(b: dict, zeilen: list, gruende: list) -> None:
    bereit, alter = b.get('lok_bereit'), b.get('lok_bereit_alter_s')
    frisch = alter is not None and alter <= ALTER_S
    teil = ('bestätigt' if bereit is True and frisch else
            'nicht bestätigt' if bereit is not None else 'meldet nichts')
    status = b.get('lok_status')
    if isinstance(status, dict):
        teil += (f'; Wächter: {status.get("state")}, Initialisierung '
                 f'{status.get("global_initialization")}')
        warum = status.get('reasons')
        if bereit is not True and isinstance(warum, list) and warum:
            teil += f', zuerst: {kurz(warum[0], 100)}'
    zeilen.append(f'Wiederfinden (/localization/ready): {teil}, zuletzt {vor(alter)}')
    if not (bereit is True and frisch):
        gruende.append('Wiederfinden nicht bestätigt (/localization/ready nicht frisch true)')


def _position(b: dict, zeilen: list, gruende: list) -> None:
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    rate = int(b.get('pose_anzahl') or 0) / sekunden
    alter = b.get('pose_alter_s')
    zeilen.append(f'Position für die App (/robot_map_manager/robot_pose): {zahl(rate, 1)} je '
                  f'Sekunde, zuletzt {vor(alter)}')
    if alter is None or alter > POSE_ALTER_S:
        gruende.append('Position für die App fehlt oder ist alt')


def _bindung(b: dict, zeilen: list, gruende: list) -> None:
    teile = []
    karte_b = raum_b = None
    for schluessel, alter_schluessel, dekodieren, name in (
            ('kartenstatus', 'kartenstatus_alter_s', decode_map_manager_binding, 'Kartenspeicher'),
            ('raumstatus', 'raumstatus_alter_s', decode_semantic_binding, 'Raumspeicher')):
        text, alter = b.get(schluessel), b.get(alter_schluessel)
        if text is None or alter is None:
            teile.append(f'{name} meldet nichts')
            continue
        bindung, fehler = dekodieren(text)
        if fehler:
            teile.append(f'{name}: {kurz(fehler, 100)}')
        elif alter > STATUS_ALTER_S:
            teile.append(f'{name}: Meldung zu alt ({zahl(alter, 1)} s)')
        elif name == 'Kartenspeicher':
            karte_b = bindung
        else:
            raum_b = bindung
    if karte_b is not None and raum_b is not None and karte_b == raum_b:
        zeilen.append(f'Karte und Räume: gebunden (Fingerabdruck {karte_b.fingerprint[:12]}, '
                      'Kartenspeicher und Raumspeicher gleich)')
        return
    if karte_b is not None and raum_b is not None:
        teile.append('Kartenspeicher und Raumspeicher nennen verschiedene Karten')
    zeilen.append('Karte und Räume: NICHT gebunden (' + '; '.join(teile) + ')')
    gruende.append('Karte und Räume nicht gebunden')


def _notaus(b: dict, zeilen: list, gruende: list) -> None:
    endpunkte = b.get('endpunkte') or {}
    sender, empfaenger = endpunkte.get(NOTAUS, ([], []))
    _, anfrage_empfaenger = endpunkte.get(NOTAUS_ANFORDERUNG, ([], []))
    wert, alter = b.get('estop'), b.get('estop_alter_s')
    zustand = 'AKTIV (Halt)' if wert is True else ('frei' if wert is False else 'unbekannt')
    zeilen.append(f'NOT-AUS ({NOTAUS}): {zustand}, zuletzt {vor(alter)}; Sender '
                  f'{liste(sorted(sender))}; Empfänger {liste(sorted(set(empfaenger)))}; '
                  f'Anforderung der App an {liste(sorted(set(anfrage_empfaenger)))}')
    if wert is None or alter is None or alter > ALTER_S:
        gruende.append('NOT-AUS-Zustand fehlt oder ist alt (safety_monitor?)')
    elif wert:
        gruende.append('NOT-AUS aktiv')
    if sorted(sender) != ['safety_monitor']:
        gruende.append('den NOT-AUS sollte genau safety_monitor senden, senden: '
                       + liste(sorted(sender)))
    for name in ('cmd_vel_mission_gate', 'mission_manager'):
        if name not in empfaenger:
            gruende.append(f'{name} empfängt den NOT-AUS nicht')
    if 'safety_monitor' not in anfrage_empfaenger:
        gruende.append('safety_monitor empfängt die NOT-AUS-Anforderung der App nicht')


def _app(b: dict, zeilen: list, gruende: list) -> None:
    knoten = list(b.get('knoten') or [])
    rosapi = sorted({k for k in knoten if k.startswith('rosapi')})
    if rosapi:
        gruende.append('rosapi läuft im Netz (über die App erreichbar): ' + ', '.join(rosapi))
    if APP_KNOTEN not in knoten:
        zeilen.append('Verbindung zur App: läuft nicht')
        gruende.append('Verbindung zur App läuft nicht (der NOT-AUS der App wirkt nicht)')
        return
    p = b.get('app_parameter') or {}
    senden = glob_liste(p.get('topics_pub_glob'))
    alt = [] if p.get('topics_glob') == '' else glob_liste(p.get('topics_glob'))
    dienste = glob_liste(p.get('services_glob'))
    aktionen = glob_liste(p.get('actions_glob'))
    if senden is None or alt is None or dienste is None or aktionen is None:
        zeilen.append('Verbindung zur App: läuft, Begrenzung nicht lesbar oder offen')
        gruende.append('Begrenzung der App-Verbindung nicht nachweisbar (topics_pub_glob, '
                       'topics_glob, services_glob, actions_glob)')
        return
    senden = senden + alt
    fehlt = [t for t in APP_MUSS_SENDEN if t not in senden]
    fahren = [t for t in senden if t.startswith(FAHRBEFEHL_PRAEFIX) or t == '/joy' or '*' in t]
    aktionen = [a for a in aktionen if a != APP_KEINE_AKTION]
    zeilen.append('Verbindung zur App: läuft, begrenzt; NOT-AUS und Raumauftrag '
                  + ('erlaubt' if not fehlt else 'NICHT erlaubt')
                  + ('' if dienste or aktionen else '; keine Dienste, keine Aktionen'))
    if fehlt:
        gruende.append('die App darf nicht senden: ' + ', '.join(fehlt) + ' (app_modus raumfahrt?)')
    if fahren:
        gruende.append('die App-Verbindung lässt Fahrbefehle durch: ' + ', '.join(fahren))
    if dienste:
        gruende.append('die App darf Dienste rufen: ' + ', '.join(dienste))
    if aktionen:
        gruende.append('die App darf Aktionen senden: ' + ', '.join(aktionen))


def _monitor(b: dict, zeilen: list, gruende: list) -> tuple[list, int]:
    """Lebenszyklus und Einstellung des Kollisionsmonitors -> (Haltebereich, Grenze).

    Gezählt wird später mit dem Haltebereich, den der Monitor wirklich nutzt.
    """
    zustand = (b.get('lebenszyklus') or {}).get(MONITOR)
    polygon, grenze = list(HALTEBEREICH), HALT_AB_MEHR_ALS
    teile = [f'Zustand {zustand or "keine Antwort"}']
    if zustand != 'active':
        gruende.append(f'Kollisionsmonitor nicht aktiv ({zustand or "keine Antwort"})')
    p = b.get('monitor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Kollisionsmonitor: ' + ', '.join(teile) + ', Einstellung nicht lesbar')
        gruende.append('Einstellung des Kollisionsmonitors nicht lesbar')
        return polygon, grenze
    abweichung = []
    quellen = p.get('observation_sources')
    teile.append('Quellen ' + (', '.join(quellen) if isinstance(quellen, list) else '?'))
    if quellen != MONITOR_QUELLEN:
        abweichung.append('Kollisionsmonitor hört nicht genau auf den Laser '
                          f'(observation_sources {quellen})')
    if p.get('laser.topic') != MONITOR_LASERTHEMA:
        abweichung.append(f'Laserquelle des Kollisionsmonitors ist {p.get("laser.topic")} '
                          f'statt {MONITOR_LASERTHEMA}')
    live = polygon_aus_parameter(p.get('StopVorne.points'))
    if live is None:
        abweichung.append('Haltebereich StopVorne nicht lesbar')
    elif len(live) != len(HALTEBEREICH) or any(
            abs(a - c) > 1e-6 or abs(bb - d) > 1e-6
            for (a, bb), (c, d) in zip(live, HALTEBEREICH)):
        abweichung.append('Haltebereich StopVorne weicht von kollisionsmonitor_raumfahrt.yaml ab')
        polygon = live
    max_punkte = p.get('StopVorne.max_points')
    if isinstance(max_punkte, int) and not isinstance(max_punkte, bool):
        grenze = max_punkte
        if max_punkte != HALT_AB_MEHR_ALS:
            abweichung.append(f'StopVorne.max_points {max_punkte} statt {HALT_AB_MEHR_ALS}')
    else:
        abweichung.append('StopVorne.max_points nicht lesbar')
    if not abweichung:
        teile.append('Haltebereich wie vorgesehen')
    zeilen.append('Kollisionsmonitor: ' + ', '.join(teile))
    gruende.extend(abweichung)
    return polygon, grenze


def _haltebereich(b: dict, polygon, grenze: int, zeilen: list, gruende: list) -> None:
    scan, alter = b.get('scan'), b.get('scan_alter_s')
    if not isinstance(scan, dict) or alter is None:
        zeilen.append('Laserpunkte im Haltebereich: kein Scan /scan_normiert')
        gruende.append('kein Laserscan /scan_normiert')
        return
    if alter > ALTER_S:
        gruende.append(f'Laserscan zu alt ({zahl(alter)} s)')
    laser_tf = b.get('laser_tf')
    if laser_tf is None:
        fehler = b.get('laser_tf_fehler') or 'keine'
        zeilen.append(f'Laserpunkte im Haltebereich: keine Montagepose base_link -> '
                      f'{scan.get("rahmen") or "?"} ({kurz(fehler, 80)})')
        gruende.append('Montagepose des Lasers (TF) fehlt')
        return
    anzahl = punkte_im_haltebereich(scan, laser_tf, polygon)
    zeilen.append(f'Laserpunkte im Haltebereich: {anzahl} (der Monitor hält ab {grenze + 1})')
    if anzahl > grenze:
        gruende.append(f'{anzahl} Laserpunkte im Haltebereich – der Kollisionsmonitor hält '
                       'Amadeus an (vorne steht etwas zu nah)')


def _fahrbefehle(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list) -> None:
    endpunkte = b.get('endpunkte') or {}
    sender, empfaenger = endpunkte.get('/cmd_vel', ([], []))
    echt = sorted(e for e in empfaenger if not ist_beobachter(e))
    zeilen.append(f'Fahrbefehle /cmd_vel: Sender {liste(sorted(sender))}; Empfänger '
                  f'{liste(echt)}')
    if antrieb is not None and echt != ([ANTRIEB_KNOTEN] if antrieb else []):
        gruende.append('/cmd_vel sollte ' + ('genau base_hardware' if antrieb else 'niemand')
                       + ' empfangen, empfangen: ' + liste(echt))
    elif antrieb is None and echt not in ([], [ANTRIEB_KNOTEN]):
        gruende.append('/cmd_vel empfangen: ' + liste(echt))
    kette_gut = True
    for thema in sorted(set(endpunkte) | set(ERWARTETE_SENDER)):
        if not thema.startswith(FAHRBEFEHL_PRAEFIX):
            continue
        s, e = endpunkte.get(thema, ([], []))
        s = sorted(s)
        if thema in ERWARTETE_SENDER:
            if s != sorted(ERWARTETE_SENDER[thema]):
                kette_gut = False
                gruende.append(f'{thema} sollte genau {ERWARTETE_SENDER[thema][0]} senden, '
                               f'senden: {liste(s)}')
        else:
            fremd = [x for x in s if x not in ERLAUBTE_SENDER.get(thema, ())]
            if fremd:
                kette_gut = False
                gruende.append(f'fremder Sender auf {thema}: ' + ', '.join(fremd))
        if thema in KEIN_EMPFAENGER:
            hoert = sorted(x for x in e if not ist_beobachter(x))
            if hoert:
                kette_gut = False
                gruende.append(f'{thema} sollte niemand empfangen, empfangen: ' + ', '.join(hoert))
    if kette_gut:
        zeilen.append('Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                      'collision_monitor -> ' + ('base_hardware' if antrieb else 'niemand'))


def _tor(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list) -> None:
    p = b.get('tor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Fahrtor: Einstellung nicht lesbar')
        gruende.append('Einstellung des Fahrtors (cmd_vel_mission_gate) nicht lesbar')
        return
    soll = dict(TOR_SOLL)
    if antrieb is not None:
        soll['hwt601_active_drive'] = antrieb

    def text(wert):
        return str(wert).lower() if isinstance(wert, bool) else str(wert)
    abweichend = [f'{name} {text(p.get(name))} statt {text(wert)}' for name, wert in soll.items()
                  if p.get(name) is not wert]
    zeilen.append('Fahrtor: Raumfahrt ohne Nahbereichssensoren '
                  + ('an' if p.get('room_motion_without_near_field') is True else 'AUS')
                  + ', Wiederfinden Pflicht '
                  + ('ja' if p.get('require_localization') is True else 'NEIN')
                  + ', Antrieb laut Fahrtor '
                  + ('ja' if p.get('hwt601_active_drive') is True else 'nein'))
    if abweichend:
        gruende.append('Fahrtor anders eingestellt als für die Raumfahrt: '
                       + ', '.join(abweichend))


def _nav2(b: dict, zeilen: list, gruende: list) -> None:
    zustaende = b.get('lebenszyklus') or {}
    nicht = [f'{k} ({zustaende.get(k) or "keine Antwort"})' for k in NAV2_KNOTEN
             if zustaende.get(k) != 'active']
    zeilen.append('Nav2: ' + ('aktiv (' + ', '.join(NAV2_KNOTEN) + ')' if not nicht else
                              'nicht aktiv: ' + ', '.join(nicht)))
    if nicht:
        gruende.append('Nav2 nicht vollständig aktiv: ' + ', '.join(nicht))


def _mission(b: dict, zeilen: list, gruende: list) -> None:
    m, alter = b.get('mission'), b.get('mission_alter_s')
    if not isinstance(m, dict) or alter is None:
        zeilen.append('Mission (/mission_manager/status_json): meldet nichts')
        gruende.append('mission_manager meldet nichts')
        return
    zeilen.append(f'Mission: {m.get("state")} / {m.get("phase")} – {kurz(m.get("message"), 120)}')
    if alter > ALTER_S:
        gruende.append(f'Missionsstatus zu alt ({zahl(alter, 1)} s)')
    if m.get('go_to_room_execution') != GO_TO_ROOM_ECHT:
        gruende.append('mission_manager führt Raumfahrten nur simuliert aus '
                       f'(go_to_room_execution {m.get("go_to_room_execution")})')
    if m.get('state') == 'running':
        zeilen.append('Hinweis: Gerade läuft eine Mission.')


def bewerte_zustand(b: dict, erwartet: Optional[bool] = None) -> tuple[bool, list[str]]:
    """Beobachtung -> (bereit, Zeilen ohne Koordinaten); letzte Zeile BEREIT/NICHT BEREIT.

    ``b`` (aus beobachte): sekunden, knoten, odom_anzahl/odom_alter_s, hwt/
    hwt_alter_s, lok_bereit/lok_bereit_alter_s, lok_status, pose_anzahl/
    pose_alter_s, kartenstatus/raumstatus (JSON-Text) mit *_alter_s, karte
    (breite, hoehe, raster, ursprung, daten), estop/estop_alter_s, endpunkte
    {Thema: (Sender, Empfänger)}, lebenszyklus {Knoten: Zustand},
    monitor_parameter, tor_parameter, app_parameter, scan/scan_alter_s,
    laser_tf/laser_tf_fehler, mission/mission_alter_s. ``erwartet``: True/False
    verlangt den Modus, None nimmt den aus dem Netz.
    """
    zeilen = [f'Zustand Raumfahrt (nur lesen, {zahl(float(b.get("sekunden") or 0.0), 1)} s '
              'beobachtet)']
    gruende: list[str] = []
    antrieb = _modus(b, erwartet, zeilen, gruende)
    _odometrie(b, zeilen, gruende)
    _hwt(b, antrieb, zeilen, gruende)
    _wiederfinden(b, zeilen, gruende)
    _position(b, zeilen, gruende)
    _bindung(b, zeilen, gruende)
    raum_zeilen, raum_gruende, _ = raeume_pruefen(b.get('raumstatus'), b.get('karte'))
    zeilen.extend(raum_zeilen)
    gruende.extend(raum_gruende)
    _notaus(b, zeilen, gruende)
    _app(b, zeilen, gruende)
    polygon, grenze = _monitor(b, zeilen, gruende)
    _haltebereich(b, polygon, grenze, zeilen, gruende)
    _fahrbefehle(b, antrieb, zeilen, gruende)
    _tor(b, antrieb, zeilen, gruende)
    _nav2(b, zeilen, gruende)
    _mission(b, zeilen, gruende)
    if gruende:
        zeilen.append('NICHT BEREIT: ' + '; '.join(gruende))
        return False, zeilen
    if antrieb:
        zeilen.append('Mit Antrieb: Raumauftrag nur mit der festgehaltenen Freigabe des Auftrags '
                      '(docs/handkartierung/AUFTRAG.md); NOT-AUS der App bereit.')
    zeilen.append('BEREIT (mit Antrieb)' if antrieb else 'BEREIT (ohne Antrieb)')
    return True, zeilen


# ---------------------------------------------------------------------------
#  ROS-Teil (nur lesen)
# ---------------------------------------------------------------------------

def _gier(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def _parameterwert(wert):
    """rcl_interfaces/ParameterValue -> Python (None = nicht gesetzt)."""
    art = int(wert.type)
    if art == 1:
        return bool(wert.bool_value)
    if art == 2:
        return int(wert.integer_value)
    if art == 3:
        return float(wert.double_value)
    if art == 4:
        return str(wert.string_value)
    if art == 6:
        return [bool(v) for v in wert.bool_array_value]
    if art == 7:
        return [int(v) for v in wert.integer_array_value]
    if art == 8:
        return [float(v) for v in wert.double_array_value]
    if art == 9:
        return [str(v) for v in wert.string_array_value]
    return None


def _parameter(namen: Sequence[str], antwort) -> Optional[dict]:
    """Antwort von get_parameters -> {Name: Wert}; None, wenn sie nicht vollständig ist.

    rclcpp antwortet leer, sobald ein Name nicht deklariert ist (fail closed).
    """
    if antwort is None or len(antwort.values) != len(namen):
        return None
    return {name: _parameterwert(wert) for name, wert in zip(namen, antwort.values)}


def _dienste(rclpy, knoten, anfragen: dict, frist_s: float) -> dict:
    """Dienste gleichzeitig anfragen.

    ``anfragen``: {Schlüssel: (Typ, Name, Anfrage)} -> {Schlüssel: Antwort}; wer bis
    zur Frist nicht antwortet, fehlt im Ergebnis.
    """
    ende = time.monotonic() + frist_s
    kunden = {k: knoten.create_client(typ, name) for k, (typ, name, _) in anfragen.items()}
    zukunft = {}
    try:
        while time.monotonic() < ende:
            for k, kunde in kunden.items():
                if k not in zukunft and kunde.service_is_ready():
                    zukunft[k] = kunde.call_async(anfragen[k][2])
            if len(zukunft) == len(kunden) and all(z.done() for z in zukunft.values()):
                break
            rclpy.spin_once(knoten, timeout_sec=0.05)
        return {k: z.result() for k, z in zukunft.items()
                if z.done() and z.exception() is None and z.result() is not None}
    finally:
        for kunde in kunden.values():
            knoten.destroy_client(kunde)


def graph_kennenlernen(sekunden: float) -> dict:
    """Den Graphen der Domäne kennenlernen, bevor die Raumfahrt startet (nur lesen)."""
    import rclpy

    rclpy.init()
    knoten = rclpy.create_node(f'{EIGENER_KNOTEN}vor_start_{uuid.uuid4().hex[:6]}')
    try:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        eigen = knoten.get_name()

        def namen(infos):
            return [i.node_name for i in infos if i.node_name != eigen]
        themen = {name for name, _ in knoten.get_topic_names_and_types()}
        pruefen_themen = ({t for t in themen if t.startswith(FAHRBEFEHL_PRAEFIX)}
                          | {'/cmd_vel'} | set(SENDEVERBOT_VOR_START))
        endpunkte = {t: (namen(knoten.get_publishers_info_by_topic(t)),
                         namen(knoten.get_subscriptions_info_by_topic(t)))
                     for t in sorted(pruefen_themen)}
        return {'endpunkte': endpunkte,
                'knoten': [n for n in knoten.get_node_names() if n != eigen]}
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


def beobachte(sammeln_s: float) -> dict:
    """Ein lesender Knoten sammelt alles für bewerte_zustand.

    Lagen werden nur gezählt (Zeit und Anzahl), nie gespeichert; Karte und Scan
    dienen nur zum Messen von Freiraum und Laserpunkten im Haltebereich.
    """
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from lifecycle_msgs.srv import GetState
    from nav_msgs.msg import OccupancyGrid, Odometry
    from rcl_interfaces.srv import GetParameters
    from rclpy.qos import (DurabilityPolicy, QoSProfile, ReliabilityPolicy,
                           qos_profile_sensor_data)
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Bool, String
    import tf2_ros

    rclpy.init()
    knoten = rclpy.create_node(f'{EIGENER_KNOTEN}{uuid.uuid4().hex[:8]}')
    letzte: dict = {}
    zaehler = {'odom': 0, 'pose': 0}
    try:
        fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        normal = QoSProfile(depth=10)
        puffer = tf2_ros.Buffer()
        tf2_ros.TransformListener(puffer, knoten)   # hängt am Knoten (wie kartiersitzung)

        def merke(schluessel, wert):
            letzte[schluessel] = (time.monotonic(), wert)

        def als_json(text):
            try:
                wert = json.loads(text)
            except (TypeError, ValueError, RecursionError):
                return None
            return wert if isinstance(wert, dict) else None

        def zaehle(schluessel):
            def rueckruf(_):
                zaehler[schluessel] += 1
                merke(schluessel, None)        # nur Zeit und Anzahl, keine Lage
            return rueckruf

        knoten.create_subscription(Odometry, '/odom', zaehle('odom'), qos_profile_sensor_data)
        knoten.create_subscription(PoseStamped, '/robot_map_manager/robot_pose', zaehle('pose'),
                                   normal)
        knoten.create_subscription(String, '/fusion/hwt601/status_json',
                                   lambda m: merke('hwt', als_json(m.data)), normal)
        knoten.create_subscription(Bool, WIEDERGEFUNDEN,
                                   lambda m: merke('lok_bereit', bool(m.data)), normal)
        knoten.create_subscription(String, '/localization/status_json',
                                   lambda m: merke('lok_status', als_json(m.data)), fest)
        knoten.create_subscription(String, '/robot_map_manager/status_json',
                                   lambda m: merke('kartenstatus', m.data), fest)
        knoten.create_subscription(String, '/semantic_map/status_json',
                                   lambda m: merke('raumstatus', m.data), fest)
        knoten.create_subscription(OccupancyGrid, '/map', lambda m: merke('karte', m), fest)
        knoten.create_subscription(Bool, NOTAUS, lambda m: merke('estop', bool(m.data)), fest)
        knoten.create_subscription(LaserScan, '/scan_normiert', lambda m: merke('scan', m),
                                   qos_profile_sensor_data)
        knoten.create_subscription(String, '/mission_manager/status_json',
                                   lambda m: merke('mission', als_json(m.data)), fest)

        def drehen_bis(ende):
            while time.monotonic() < ende:
                rclpy.spin_once(knoten, timeout_sec=0.05)

        drehen_bis(time.monotonic() + WARMLAUF_S)      # Graph und gehaltene Meldungen
        zaehler['odom'] = zaehler['pose'] = 0
        beginn = time.monotonic()
        drehen_bis(beginn + sammeln_s)
        sekunden = time.monotonic() - beginn

        eigen = knoten.get_name()

        def namen(infos):
            return [i.node_name for i in infos if i.node_name != eigen]
        themen = {name for name, _ in knoten.get_topic_names_and_types()}
        endpunkte = {t: (namen(knoten.get_publishers_info_by_topic(t)),
                         namen(knoten.get_subscriptions_info_by_topic(t)))
                     for t in sorted({t for t in themen if t.startswith(FAHRBEFEHL_PRAEFIX)}
                                     | set(ERWARTETE_SENDER) | {NOTAUS, NOTAUS_ANFORDERUNG})}
        alle_knoten = [n for n in knoten.get_node_names() if n != eigen]

        laser_tf, tf_fehler = None, None
        scan_msg = letzte.get('scan', (None, None))[1]
        if scan_msg is not None:
            rahmen = scan_msg.header.frame_id
            ende = time.monotonic() + 1.0
            while (time.monotonic() < ende
                   and not puffer.can_transform('base_link', rahmen, Time())):
                rclpy.spin_once(knoten, timeout_sec=0.05)
            try:
                t = puffer.lookup_transform('base_link', rahmen, Time())
                v, r = t.transform.translation, t.transform.rotation
                laser_tf = ((v.x, v.y, v.z), (r.x, r.y, r.z, r.w))
            except Exception as fehler:  # noqa: BLE001 - jede TF-Ausnahme: keine Montagepose
                tf_fehler = type(fehler).__name__

        def parameter_anfrage(namen_liste):
            anfrage = GetParameters.Request()
            anfrage.names = list(namen_liste)
            return anfrage
        anfragen = {('zustand', n): (GetState, f'/{n}/get_state', GetState.Request())
                    for n in LEBENSZYKLUS_KNOTEN}
        anfragen[('parameter', MONITOR)] = (GetParameters, f'/{MONITOR}/get_parameters',
                                            parameter_anfrage(MONITOR_PARAMETER))
        anfragen[('parameter', 'tor')] = (GetParameters, '/cmd_vel_mission_gate/get_parameters',
                                          parameter_anfrage(TOR_PARAMETER))
        anfragen[('parameter', 'app')] = (GetParameters, f'/{APP_KNOTEN}/get_parameters',
                                          parameter_anfrage(APP_PARAMETER))
        antworten = _dienste(rclpy, knoten, anfragen, DIENST_FRIST_S)

        jetzt = time.monotonic()

        def alter(schluessel):
            return None if schluessel not in letzte else max(0.0, jetzt - letzte[schluessel][0])

        def wert(schluessel):
            return letzte.get(schluessel, (None, None))[1]

        karte = None
        karte_msg = wert('karte')
        if karte_msg is not None:
            info = karte_msg.info
            karte = {'breite': int(info.width), 'hoehe': int(info.height),
                     'raster': float(info.resolution),
                     'ursprung': (float(info.origin.position.x), float(info.origin.position.y),
                                  _gier(info.origin.orientation)),
                     'daten': karte_msg.data}
        scan = None
        if scan_msg is not None:
            scan = {'ranges': list(scan_msg.ranges), 'angle_min': scan_msg.angle_min,
                    'angle_increment': scan_msg.angle_increment,
                    'range_min': scan_msg.range_min, 'range_max': scan_msg.range_max,
                    'rahmen': scan_msg.header.frame_id}
        return {
            'sekunden': sekunden,
            'knoten': alle_knoten,
            'odom_anzahl': zaehler['odom'], 'odom_alter_s': alter('odom'),
            'hwt': wert('hwt'), 'hwt_alter_s': alter('hwt'),
            'lok_bereit': wert('lok_bereit'), 'lok_bereit_alter_s': alter('lok_bereit'),
            'lok_status': wert('lok_status'),
            'pose_anzahl': zaehler['pose'], 'pose_alter_s': alter('pose'),
            'kartenstatus': wert('kartenstatus'), 'kartenstatus_alter_s': alter('kartenstatus'),
            'raumstatus': wert('raumstatus'), 'raumstatus_alter_s': alter('raumstatus'),
            'karte': karte,
            'estop': wert('estop'), 'estop_alter_s': alter('estop'),
            'endpunkte': endpunkte,
            'lebenszyklus': {n: (antworten[('zustand', n)].current_state.label
                                 if ('zustand', n) in antworten else None)
                             for n in LEBENSZYKLUS_KNOTEN},
            'monitor_parameter': _parameter(MONITOR_PARAMETER,
                                            antworten.get(('parameter', MONITOR))),
            'tor_parameter': _parameter(TOR_PARAMETER, antworten.get(('parameter', 'tor'))),
            'app_parameter': _parameter(APP_PARAMETER, antworten.get(('parameter', 'app'))),
            'scan': scan, 'scan_alter_s': alter('scan'),
            'laser_tf': laser_tf, 'laser_tf_fehler': tf_fehler,
            'mission': wert('mission'), 'mission_alter_s': alter('mission'),
        }
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


# ---------------------------------------------------------------------------
#  Aufruf
# ---------------------------------------------------------------------------

def _sekunden(text: str) -> float:
    try:
        wert = float(text)
    except ValueError as fehler:
        raise argparse.ArgumentTypeError('Sekunden als Zahl angeben') from fehler
    if not math.isfinite(wert) or wert <= 0 or wert > 600:
        raise argparse.ArgumentTypeError('Sekunden größer 0 und höchstens 600')
    return wert


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.split('\n')[0],
        epilog='Rückgabe: 0 frei bzw. BEREIT, 2 nicht frei bzw. NICHT BEREIT, '
               '3 ohne Fassung (--neueste-fassung).')
    art = p.add_mutually_exclusive_group(required=True)
    art.add_argument('--vor-start', action='store_true',
                     help='unmittelbar vor dem Start prüfen (start_raumfahrt.sh)')
    art.add_argument('--zustand', action='store_true',
                     help='den laufenden Start prüfen, vor jedem Raumauftrag')
    art.add_argument('--neueste-fassung', action='store_true',
                     help='NAME/VERSION der neuesten Fassung im Kartenspeicher')
    modus = p.add_mutually_exclusive_group()
    modus.add_argument('--antrieb', action='store_true',
                       help='mit Antrieb (vor dem Start: Auftrag und Terminal; Zustand: '
                            'verlangt base_hardware)')
    modus.add_argument('--ohne-antrieb', action='store_true',
                       help='Zustand: verlangt den Betrieb ohne Antrieb')
    p.add_argument('--timeout', type=_sekunden, default=4.0,
                   help='Zustand: so lange sammeln (Sekunden, Vorgabe 4)')
    p.add_argument('--sekunden', type=_sekunden, default=4.0,
                   help='vor dem Start: so lange das Netz kennenlernen (Vorgabe 4)')
    p.add_argument('--start-pid', type=int,
                   help='vor dem Start: PID des Startskripts (Prüfung auf SIGHUP)')
    p.add_argument('--kartenspeicher', type=Path, default=pruefen.KARTENSPEICHER)
    p.add_argument('--proc', type=Path, default=Path('/proc'), help=argparse.SUPPRESS)
    a = p.parse_args(argv)

    if a.neueste_fassung:
        wurzel = a.kartenspeicher.expanduser()
        name = neueste_fassung(wurzel)
        if name is None:
            print(f'ABBRUCH: Im Kartenspeicher {wurzel} liegt keine Fassung.', file=sys.stderr)
            return AUFRUF
        print(name)
        return FREI
    if a.vor_start:
        code, zeilen = vor_start(a.antrieb, proc=a.proc, start_pid=a.start_pid,
                                 sekunden=a.sekunden)
        print('\n'.join(zeilen))
        return code
    erwartet = True if a.antrieb else (False if a.ohne_antrieb else None)
    try:
        beobachtung = beobachte(a.timeout)
    except ImportError as fehler:
        print(f'NICHT BEREIT: ROS-Umgebung nicht geladen ({kurz(fehler, 100)})')
        return NICHT_BEREIT
    bereit, zeilen = bewerte_zustand(beobachtung, erwartet)
    print('\n'.join(zeilen))
    return BEREIT if bereit else NICHT_BEREIT


if __name__ == '__main__':
    sys.exit(main())

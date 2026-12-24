#!/usr/bin/env python3
"""Raumauftrag an Amadeus schicken und die Raumfahrt beobachten (Stufe K-6b).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Abschnitte 9 und 10.6; MASTERPLAN §11, Nachtrag 07.12.2026). Kleines
Werkzeug für den Agenten am Jetson, während start_raumfahrt.sh läuft. Es
sendet höchstens EINE Nachricht an den mission_manager, nie einen
Fahrbefehl, nie einen NOT-AUS, und es startet und beendet nichts. Es gibt
**keine Koordinaten** aus (keine Wohnungsdaten in Berichte), nur Raumnamen,
Zustände, Anzahlen und Abstände.

Betriebsarten (genau eine):

``--raum NAME [--dauer S] [--ohne-antrieb]``
    Erst nur lesen (2 bis 10 s). Gesendet wird nur, wenn: der Raum im
    Raumspeicher steht (/semantic_map/status_json, dieselbe Prüfung wie im
    mission_manager; Groß- und Kleinschreibung und Leerzeichen am Rand egal,
    Umlaute auch als ae/oe/ue/ss, zuletzt die Raum-ID) und ein Fahrziel hat;
    das gespeicherte Fahrziel auf der Karte (/map, gehalten; dieselbe Karte
    wie der Raumspeicher) rundum mindestens 0,50 m frei hat – dieselbe Regel
    und dieselbe Rechnung wie die App und raumfahrt_pruefen.py, sonst
    „Fahrziel zu eng (mindestens 50 cm frei) – in der App neu setzen“; ohne
    /map DATEN FEHLEN; der NOT-AUS (/safety/estop) höchstens 1 s alt und
    frei ist; das Wiederfinden (/localization/ready) höchstens 1 s alt und
    bestätigt ist;
    der Missionsstatus höchstens 1 s alt ist und weder eine Mission noch ein
    Abbruch läuft, Raumfahrten echt (Nav2) sind und der mission_manager
    dieselbe Karte kennt; genau ein mission_manager Aufträge empfängt und
    verbunden ist. Mit ``--ohne-antrieb`` zusätzlich: kein Antrieb
    (base_hardware), der Leser der Radsensoren läuft, niemand empfängt
    /cmd_vel (nur mitlesen dürfen Werkzeuge und der mission_manager; er
    merkt mit weiterfahren:=true daran, dass die Räder trotz Befehl stehen,
    KONZEPT 10.42; ebenso freikommen und tuerweg_planer, KONZEPT 10.44).
    Sonst ABGELEHNT, nichts gesendet.
    Dann genau einmal auf /mission_manager/command_json
    ``{"type":"go_to_room","room":<Name>,"room_id":<ID>}`` (Name und ID wie
    im Raumspeicher) und beobachten wie ``--beobachten`` (Vorgabe 60 s), bis
    die Mission endet.

``--abbrechen [--dauer S]``
    Sobald der mission_manager verbunden ist (höchstens 5 s, danach noch
    höchstens 1 s auf seinen Status), genau einmal ``{"type":"cancel"}``
    senden und beobachten (Vorgabe 10 s). Ohne Verbindung NICHT GESENDET.
    Abbrechen ist kein Sicherheitshalt; der Halt ist der NOT-AUS der App.

``--beobachten S``
    Nur lesen, S Sekunden oder bis eine laufende Mission endet: eine Zeile
    bei jeder Änderung von Zustand, Phase oder Meldung der Mission (der
    Restabstand höchstens einmal je Sekunde), von NOT-AUS und Wiederfinden;
    einmal je Sekunde die Zahl aller Nachrichten und der Nachrichten
    ungleich null auf /cmd_vel_nav_raw (Regler), /cmd_vel_nav (nach dem
    Fahrtor), /cmd_vel_smoothed (nach dem Glätter) und /cmd_vel (nach dem
    Kollisionsmonitor), dazu die Empfänger von /cmd_vel und die Odometrie
    (/odom, EKF aus Radsensoren und Kreisel): Weg und Drehung seit Beginn
    der Beobachtung und die Geschwindigkeit jetzt – nur Beträge, nie eine
    Lage. Wird der NOT-AUS während der Beobachtung aktiv, meldet eine Zeile,
    nach welcher Zeit und welchem Weg Amadeus laut Odometrie steht
    (Nachlauf; höchstens 0,01 m/s und 1 °/s für 0,5 s; dazu das Tempo beim
    NOT-AUS und der Weg bis dahin), oder dass er nach 5 s noch nicht steht.
    Am Ende eine Zeile, ob sich Amadeus ohne Mission bewegt hat: „Vor der
    Mission: …“ (Befehle ungleich null auf /cmd_vel und Weg, bevor eine
    laufende Mission zu sehen war) bzw. „Ohne Mission (ganze Beobachtung):
    …“, wenn keine lief.

Strg+C beendet nur die Beobachtung, nie die Fahrt. Koordinaten der Karte
oder des Fahrziels werden nur gerechnet, nie ausgegeben.

Rückgabe: 0 Mission erfolgreich beendet; 1 Mission fehlgeschlagen oder
abgebrochen (auch nach --abbrechen); 2 abgelehnt (vom Werkzeug oder vom
mission_manager), nichts gesendet oder Daten fehlen; 3 Zeit abgelaufen ohne
Ende der Mission (sie läuft womöglich weiter).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import functools
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any, Callable, Optional, Sequence
import unicodedata
import uuid

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
# Raumprüfung genau wie im mission_manager: reines Python aus diesem Stand
# (wie raumfahrt_pruefen.py und wiederfinden_messen.py), ohne ROS.
_PAKET = REPO / 'src' / 'mission_manager'
if str(_PAKET) not in sys.path:
    sys.path.insert(0, str(_PAKET))

try:
    from mission_manager.semantic_room_goal import (  # noqa: E402
        SemanticRoom, decode_semantic_map_status, resolve_room_goal)
except ImportError as _fehler:  # pragma: no cover - nur bei kaputtem Arbeitsstand
    print(f'DATEN FEHLEN: Raumprüfung des mission_manager nicht gefunden ({_fehler}) '
          '(Rückgabe 2)', file=sys.stderr)
    raise SystemExit(2)

# Freiraum um das Fahrziel: dieselbe Grenze und dieselbe Rechnung wie
# raumfahrt_pruefen.py (und die App). Fehlt sie, lehnt --raum ab; Abbrechen
# und Beobachten gehen weiter.
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))
try:
    import raumfahrt_pruefen as _rp  # noqa: E402
except Exception as _fehler:  # noqa: BLE001 - jeder Fehler: --raum lehnt ab (fail closed)
    _rp = None
    _RP_FEHLER = f'{type(_fehler).__name__}: {_fehler}'
else:
    _RP_FEHLER = None
FREIRAUM_M = _rp.FREIRAUM_M if _rp is not None else None
freiraum_m = _rp.freiraum_m if _rp is not None else None
freiraum_genug = _rp.freiraum_genug if _rp is not None else None
karte_aus_nachricht = _rp.karte_aus_nachricht if _rp is not None else None

# Rückgabe
ERFOLG, GESCHEITERT, ABGELEHNT, ZEIT_ABGELAUFEN = 0, 1, 2, 3

# Themen und Knoten (raumfahrt_kern.launch.py, raumfahrt_basis.launch.py)
AUFTRAG_THEMA = '/mission_manager/command_json'
MISSION_THEMA = '/mission_manager/status_json'
RAUM_THEMA = '/semantic_map/status_json'
KARTE_THEMA = '/map'
NOTAUS_THEMA = '/safety/estop'
WIEDERFINDEN_THEMA = '/localization/ready'
ODOM_THEMA = '/odom'          # EKF (raumfahrt_basis.launch.py), einziger Sender
# Fahrbefehlskette: Regler -> Fahrtor -> Glätter -> Kollisionsmonitor -> Antrieb
FAHRBEFEHL_THEMEN = ('/cmd_vel_nav_raw', '/cmd_vel_nav', '/cmd_vel_smoothed', '/cmd_vel')
CMD_VEL = '/cmd_vel'
TWIST_TYP = 'geometry_msgs/msg/Twist'
MISSION_KNOTEN = 'mission_manager'
ANTRIEB_KNOTEN = 'base_hardware'
LESER_KNOTEN = 'hwt601_encoder_shadow_reader'
EIGENER_PRAEFIX = 'raumauftrag_'
# Nur mitlesende Knoten (wie in raumfahrt_pruefen.py und kartiersitzung.py)
# raumfahrt_messung_: Aufzeichner der Messfahrten (K-6i: liest /cmd_vel* mit)
BEOBACHTER = (EIGENER_PRAEFIX, 'raumfahrt_pruefen_', 'kartiersitzung_', '_ros2cli_',
              'raumfahrt_messung_')
# Knoten der Raumfahrt, die /cmd_vel nur mitlesen, also keine Räder bewegen: der
# mission_manager mit weiterfahren:=true (antriebsbefehl_topic, KONZEPT 10.42), dazu mit
# annaeherung:=true und freikommen:=true die Knoten freikommen und tuerweg_planer (sie
# merken daran eine Klemme, KONZEPT 10.44; ein Test vergleicht mit raumfahrt_pruefen.py).
MITLESER = (MISSION_KNOTEN, 'freikommen', 'tuerweg_planer')
GO_TO_ROOM_ECHT = 'nav2_explicit_opt_in'      # mission_manager.execution_policy

# Zeiten [s]
ALTER_S = 1.0               # NOT-AUS, Wiederfinden, Missionsstatus (alle 0,2 s gesendet)
RAUMSTATUS_ALTER_S = 6.0    # wie semantic_map_status_stale_timeout_s im mission_manager
STATUS_FEHLT_S = 2.0        # Missionsstatus: Hinweis in der Beobachtung
MINDEST_WARTEN_S = 2.0      # vor dem Raumauftrag erst so lange zuhören
HOECHSTENS_WARTEN_S = 10.0  # dann ablehnen, wenn noch Daten fehlen
VERBINDEN_S = 5.0           # Abbruch: so lange höchstens auf den mission_manager warten
BASIS_WARTEN_S = 1.0        # Abbruch: danach höchstens so lange auf den Missionsstatus warten
ANNAHME_FRIST_S = 5.0       # so lange auf eine Antwort des mission_manager warten
NACHLAUF_S = 2.0            # nach dem Ende der Mission noch Fahrbefehle zählen
GRAPH_TAKT_S = 0.5
RAUM_DAUER_S = 60.0
ABBRUCH_DAUER_S = 10.0
HOECHSTE_DAUER_S = 3600.0
NICHT_NULL_AB = 1e-6        # wie kartiersitzung.py
MAX_STATUS_ZEICHEN = 2_000_000
# Odometrie: nur Beträge (Weg, Drehung, Tempo), nie eine Lage
STEHT_V = 0.01              # m/s: darunter steht Amadeus ...
STEHT_W = math.radians(1.0)  # rad/s: ... und dreht nicht ...
STEHT_DAUER_S = 0.5         # ... mindestens so lange
NACHLAUF_FRIST_S = 5.0      # nach dem NOT-AUS: steht er dann noch nicht, eine Zeile
ODOM_ALTER_S = 1.0          # /odom kommt etwa 30-mal je Sekunde
SPRUNG_M = 0.5              # größerer Schritt zwischen zwei Meldungen: Sprung, kein Weg
SPRUNG_RAD = math.pi / 2

ENDZUSTAENDE = ('success', 'failed', 'canceled')
RUHEZUSTAENDE = ('idle',) + ENDZUSTAENDE
ZUSTAND_TEXT = {'idle': 'bereit', 'running': 'läuft', 'success': 'fertig',
                'failed': 'fehlgeschlagen', 'canceled': 'abgebrochen'}
ART_TEXT = {'name': 'den Namen', 'locker': 'Umlaute und Leerzeichen', 'id': 'die Raum-ID'}
NUTZLAST_ABBRUCH = '{"type":"cancel"}'
WERKZEUG = 'python3 tools/kartierung/raumauftrag.py'


# ---------------------------------------------------------------------------
#  Kleinigkeiten
# ---------------------------------------------------------------------------

def zahl(wert: float, stellen: int = 1) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def vor(alter: Optional[float]) -> str:
    return 'nie' if alter is None else f'vor {zahl(alter, 2)} s'


def zeitstempel(start: float, jetzt: float, text: str) -> str:
    return f'[{zahl(max(0.0, jetzt - start)):>6} s] {text}'


_STEUERZEICHEN = re.compile(r'[\x00-\x1f\x7f-\x9f]')
_ZAHL = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
_KOORDINATENFELD = re.compile(r'(?i)(?<!\w)(x|y|yaw|theta|gier)(["\']?\s*[=:]\s*)' + _ZAHL)
_KOORDINATENPAAR = re.compile(
    r'[(\[{]\s*' + _ZAHL + r'\s*[,;]\s*' + _ZAHL + r'(?:\s*[,;]\s*' + _ZAHL + r')*\s*[)\]}]')
_ABSTANDSMELDUNG = re.compile(r'Noch \d+(?:\.\d+)? m bis zum Raumziel\.')


def kurz(text: Any, laenge: int = 160) -> str:
    text = ' '.join(_STEUERZEICHEN.sub(' ', str(text)).split())
    return text if len(text) <= laenge else text[:laenge - 1] + '…'


def ohne_koordinaten(text: Any) -> str:
    """Was wie Koordinaten aussieht, durch … ersetzen (Schutz für fremde Meldungen)."""
    text = _KOORDINATENFELD.sub(lambda m: m.group(1) + m.group(2) + '…', str(text))
    return _KOORDINATENPAAR.sub('(…)', text)


def fremdtext(text: Any, laenge: int = 160) -> str:
    """Text eines anderen Knotens für die Ausgabe: kurz und ohne Koordinaten."""
    return kurz(ohne_koordinaten('' if text is None else text), laenge)


def ist_beobachter(name: str) -> bool:
    """Liest den Fahrbefehl nur mit (Werkzeug oder MITLESER), bewegt also nichts."""
    return str(name).startswith(BEOBACHTER) or name in MITLESER


def ist_nicht_null(twist: Any, grenze: float = NICHT_NULL_AB) -> bool:
    """True, wenn ein Anteil des Fahrbefehls nicht null ist; ungültige Werte zählen mit."""
    try:
        werte = (twist.linear.x, twist.linear.y, twist.linear.z,
                 twist.angular.x, twist.angular.y, twist.angular.z)
        return any(not math.isfinite(float(w)) or abs(float(w)) > grenze for w in werte)
    except (AttributeError, TypeError, ValueError):
        return True


def mission_lesen(text: Any) -> Optional[dict]:
    """/mission_manager/status_json -> Objekt oder None (nicht lesbar)."""
    if not isinstance(text, str) or len(text) > MAX_STATUS_ZEICHEN:
        return None
    try:
        wert = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None
    return wert if isinstance(wert, dict) else None


def missionszeile(status: dict) -> str:
    zustand = status.get('state')
    text = ZUSTAND_TEXT.get(zustand, 'unbekannt')
    phase = fremdtext(status.get('phase') or '–', 60)
    meldung = fremdtext(status.get('message') or '–', 160)
    return f'Mission: {text} ({fremdtext(zustand, 20) or "?"}), Phase {phase}: {meldung}'


def empfaenger_text(namen: Sequence[str]) -> str:
    """Empfänger der Fahrbefehle; wer nur mitliest (BEOBACHTER, etwa der
    Aufzeichner der Messfahrt, und MITLESER), steht getrennt dahinter und zählt nicht."""
    namen = list(namen)
    fahrend = [n for n in namen if not ist_beobachter(n)]
    mit = sorted({n for n in namen if ist_beobachter(n)})
    return (f'Empfänger {CMD_VEL}: {len(fahrend)}'
            + (f' ({", ".join(sorted(set(fahrend)))})' if fahrend else '')
            + (f'; mitlesend: {", ".join(mit)}' if mit else ''))


# ---------------------------------------------------------------------------
#  Raum finden und Auftrag bauen
# ---------------------------------------------------------------------------

def _grundform(text: Any) -> str:
    """Wie der mission_manager vergleicht (Rand weg, casefold), dazu NFC wie der Raumspeicher."""
    return unicodedata.normalize('NFC', str(text)).strip().casefold()


_UMLAUTE = str.maketrans({'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss'})


def _lockerform(text: Any) -> str:
    return ' '.join(_grundform(text).translate(_UMLAUTE).split())


def raum_finden(raeume: Sequence[SemanticRoom], eingabe: str
                ) -> tuple[Optional[SemanticRoom], str, Optional[str]]:
    """-> (Raum, Art des Treffers, Fehler).

    Stufen nacheinander, jede muss eindeutig sein: ``name`` wie der
    mission_manager (Rand, Groß/klein; NFC wie der Raumspeicher), ``locker``
    (ä/ö/ü/ß auch als ae/oe/ue/ss, mehrfache Leerzeichen), ``id`` (Raum-ID).
    Nie ein Teilwort: „Wohn“ ist nicht „Wohnzimmer“.
    """
    gesucht = _grundform(eingabe)
    zeige = kurz(str(eingabe).strip(), 80)
    if not gesucht:
        return None, '', 'Raumname fehlt'
    stufen = (('name', lambda r: _grundform(r.name) == gesucht),
              ('locker', lambda r: _lockerform(r.name) == _lockerform(eingabe)),
              ('id', lambda r: r.room_id.casefold() == gesucht))
    for art, passt in stufen:
        treffer = [r for r in raeume if passt(r)]
        if len(treffer) == 1:
            return treffer[0], art, None
        if len(treffer) > 1:
            return None, art, (f'Raum „{zeige}“ ist nicht eindeutig: '
                               + ', '.join(f'„{r.name}“' for r in treffer))
    vorhanden = ', '.join(f'„{r.name}“'
                          for r in sorted(raeume, key=lambda r: _grundform(r.name)))
    return None, '', (f'Raum „{zeige}“ ist im Raumspeicher unbekannt '
                      f'(vorhanden: {vorhanden or "keine"})')


def nutzlast_raum(raum: SemanticRoom) -> str:
    """Genau der Auftrag der App (RoomDrivePolicy): Name und ID wie im Raumspeicher."""
    return json.dumps({'type': 'go_to_room', 'room': raum.name, 'room_id': raum.room_id},
                      ensure_ascii=False, separators=(',', ':'))


# ---------------------------------------------------------------------------
#  Vor dem Senden: Regeln (ohne ROS, getestet)
# ---------------------------------------------------------------------------

@dataclass
class Lage:
    """Zuletzt Gehörtes als (Empfangszeit, Wert) und der Graph ohne den eigenen Knoten."""
    raumstatus: Optional[tuple] = None          # (Zeit, Text)
    mission: Optional[tuple] = None             # (Zeit, Objekt oder None)
    notaus: Optional[tuple] = None              # (Zeit, bool)
    wiederfinden: Optional[tuple] = None        # (Zeit, bool)
    auftrag_empfaenger: tuple = ()              # Knoten, die Aufträge empfangen
    auftrag_verbunden: int = 0                  # davon mit dem eigenen Sender verbunden
    cmd_vel_empfaenger: tuple = ()
    knoten: tuple = ()
    fahrbefehl_typen: dict = field(default_factory=dict)
    karte: Optional[tuple] = None               # (Zeit, Karte mit fingerprint; nur gerechnet)
    freiraum: dict = field(default_factory=dict)  # (Fingerabdruck, x, y) -> Freiraum [m]


@dataclass
class Pruefung:
    raum: Optional[SemanticRoom] = None
    gruende: list = field(default_factory=list)   # sprechen jetzt gegen das Senden
    fehlt: list = field(default_factory=list)     # Daten fehlen (noch); Warten kann helfen
    zeilen: list = field(default_factory=list)

    @property
    def frei(self) -> bool:
        return self.raum is not None and not self.gruende and not self.fehlt


def _alter(eintrag: Optional[tuple], jetzt: float) -> Optional[float]:
    return None if eintrag is None else max(0.0, jetzt - eintrag[0])


def empfaenger_grund(lage: Lage) -> Optional[str]:
    """Warum der Auftrag den mission_manager (noch) nicht sicher erreicht, oder None."""
    if MISSION_KNOTEN not in lage.auftrag_empfaenger:
        return (f'mission_manager empfängt keine Aufträge ({AUFTRAG_THEMA}) – läuft '
                'start_raumfahrt.sh?')
    if lage.auftrag_verbunden < len(lage.auftrag_empfaenger):
        return 'Verbindung zum mission_manager noch nicht hergestellt'
    return None


@functools.lru_cache(maxsize=4)
def raumstatus_lesen(text: str):
    """Wie der mission_manager (Rahmen map); gemerkt, weil die Prüfung oft wiederholt wird."""
    return decode_semantic_map_status(text, expected_frame_id='map')


def _raumspeicher(lage: Lage, jetzt: float, p: Pruefung):
    if lage.raumstatus is None:
        p.zeilen.append('Raumspeicher: meldet nichts')
        p.fehlt.append(f'kein Raumstatus ({RAUM_THEMA}; Raumspeicher?)')
        return None
    alter = _alter(lage.raumstatus, jetzt)
    snapshot, fehler = raumstatus_lesen(lage.raumstatus[1])
    if fehler is not None:
        p.zeilen.append(f'Raumspeicher: nicht verwendbar ({fremdtext(fehler, 120)})')
        p.fehlt.append(f'Raumspeicher nicht verwendbar ({fremdtext(fehler, 120)})')
        return None
    if alter > RAUMSTATUS_ALTER_S:
        p.zeilen.append(f'Raumspeicher: Meldung zu alt ({vor(alter)})')
        p.fehlt.append(f'Raumstatus zu alt ({vor(alter)})')
        return None
    raeume = ', '.join(f'{r.name} ({"Fahrziel" if r.navigation_goal else "kein Fahrziel"})'
                       for r in sorted(snapshot.rooms, key=lambda r: _grundform(r.name)))
    p.zeilen.append(f'Raumspeicher: {len(snapshot.rooms)} Räume, Karte '
                    f'{snapshot.fingerprint[:12]}, Revision {snapshot.revision}: '
                    f'{raeume or "keine"}')
    return snapshot


def _raum(snapshot, eingabe: str, lage: Lage, p: Pruefung) -> None:
    raum, art, fehler = raum_finden(snapshot.rooms, eingabe)
    if fehler is not None:
        p.gruende.append(fehler)
        return
    if raum.navigation_goal is None:
        p.gruende.append(f'Raum „{raum.name}“ hat noch kein Fahrziel (in der App setzen)')
        return
    # Gegenprobe genau wie der mission_manager mit dem Auftrag, der gesendet wird
    ziel, fehler = resolve_room_goal(snapshot, room_name=raum.name, room_id=raum.room_id)
    if fehler is not None:
        p.gruende.append(f'Raum „{raum.name}“: {fremdtext(fehler, 120)}')
        return
    p.raum = raum
    erkannt = ('' if art == 'name' and str(eingabe).strip() == raum.name else
               f' (erkannt aus „{kurz(str(eingabe).strip(), 80)}“ über {ART_TEXT[art]})')
    p.zeilen.append(f'Raum: „{raum.name}“ (ID {raum.room_id}), Fahrziel gesetzt{erkannt}')
    _freiraum(snapshot, ziel, lage, p)


def zentimeter(meter: float) -> str:
    return f'{round(meter * 100)} cm'


def _freiraum(snapshot, ziel, lage: Lage, p: Pruefung) -> None:
    """Fahrziel auf der Karte rundum mindestens FREIRAUM_M frei (wie die App).

    Dieselbe Rechnung wie raumfahrt_pruefen.py (freiraum_m): Abstand zur
    nächsten belegten oder unbekannten Zelle oder zum Kartenrand. Nur auf der
    Karte, die der Raumspeicher meint (gleicher Fingerabdruck). Koordinaten
    werden nur gerechnet, nie ausgegeben.
    """
    if _rp is None:
        p.gruende.append(f'Freiraumprüfung nicht verfügbar ({kurz(_RP_FEHLER, 100)})')
        return
    if lage.karte is None:
        p.zeilen.append(f'Karte {KARTE_THEMA}: meldet nichts')
        p.fehlt.append(f'keine Karte {KARTE_THEMA} (Kartenserver; läuft start_raumfahrt.sh?)')
        return
    karte = lage.karte[1]
    abdruck = karte.get('fingerprint') if isinstance(karte, dict) else None
    if abdruck is None:
        p.zeilen.append(f'Karte {KARTE_THEMA}: nicht lesbar')
        p.fehlt.append(f'Karte {KARTE_THEMA} nicht lesbar (Fingerabdruck nicht berechenbar)')
        return
    if abdruck != snapshot.fingerprint:
        p.zeilen.append(f'Karte {KARTE_THEMA}: {abdruck[:12]}, nicht die des Raumspeichers')
        p.fehlt.append(f'Karte {KARTE_THEMA} und Raumspeicher nennen verschiedene Karten')
        return
    schluessel = (abdruck, ziel.x, ziel.y)
    if schluessel not in lage.freiraum:
        lage.freiraum[schluessel] = freiraum_m(karte, ziel.x, ziel.y)
    frei = lage.freiraum[schluessel]
    grenze = f'mindestens {zahl(FREIRAUM_M, 2)} m'
    if frei is None:
        p.zeilen.append(f'Fahrziel: außerhalb der Karte {KARTE_THEMA}')
        p.gruende.append('Fahrziel liegt außerhalb der Karte – in der App neu setzen')
    elif not freiraum_genug(frei):
        p.zeilen.append(f'Fahrziel: Freiraum {zahl(frei, 2)} m auf der Karte ({grenze}) – zu eng')
        p.gruende.append(f'Fahrziel zu eng (mindestens {zentimeter(FREIRAUM_M)} frei) – in der '
                         'App neu setzen')
    else:
        p.zeilen.append(f'Fahrziel: Freiraum {zahl(frei, 2)} m auf der Karte ({grenze}) – genug')


def _notaus(lage: Lage, jetzt: float, p: Pruefung) -> None:
    if lage.notaus is None:
        p.zeilen.append('NOT-AUS: meldet nichts')
        p.fehlt.append(f'NOT-AUS-Zustand fehlt ({NOTAUS_THEMA}; safety_monitor?)')
        return
    alter, wert = _alter(lage.notaus, jetzt), lage.notaus[1]
    p.zeilen.append(f'NOT-AUS: {"frei" if wert is False else "AKTIV (Halt)"}, '
                    f'zuletzt {vor(alter)}')
    if alter > ALTER_S:
        p.fehlt.append(f'NOT-AUS-Zustand zu alt ({vor(alter)}, höchstens {zahl(ALTER_S)} s)')
    elif wert is not False:
        p.gruende.append('NOT-AUS aktiv')


def _wiederfinden(lage: Lage, jetzt: float, p: Pruefung) -> None:
    if lage.wiederfinden is None:
        p.zeilen.append('Wiederfinden: meldet nichts')
        p.fehlt.append(f'Wiederfinden fehlt ({WIEDERFINDEN_THEMA}; localization_guard?)')
        return
    alter, wert = _alter(lage.wiederfinden, jetzt), lage.wiederfinden[1]
    p.zeilen.append(f'Wiederfinden: {"bestätigt" if wert is True else "NICHT bestätigt"}, '
                    f'zuletzt {vor(alter)}')
    if alter > ALTER_S:
        p.fehlt.append(f'Wiederfinden zu alt ({vor(alter)}, höchstens {zahl(ALTER_S)} s)')
    elif wert is not True:
        p.gruende.append(f'Standort nicht bestätigt ({WIEDERFINDEN_THEMA} false)')


def _mission(lage: Lage, jetzt: float, snapshot, p: Pruefung) -> None:
    if lage.mission is None:
        p.zeilen.append('Mission: meldet nichts')
        p.fehlt.append(f'Missionsstatus fehlt ({MISSION_THEMA}; mission_manager?)')
        return
    alter, status = _alter(lage.mission, jetzt), lage.mission[1]
    if status is None:
        p.zeilen.append('Mission: Status nicht lesbar')
        p.fehlt.append('Missionsstatus nicht lesbar')
        return
    p.zeilen.append(f'{missionszeile(status)} (zuletzt {vor(alter)})')
    if alter > ALTER_S:
        p.fehlt.append(f'Missionsstatus zu alt ({vor(alter)}, höchstens {zahl(ALTER_S)} s)')
    zustand = status.get('state')
    if zustand == 'running':
        p.gruende.append(f'es läuft schon eine Mission – abwarten oder {WERKZEUG} --abbrechen')
    elif zustand not in RUHEZUSTAENDE:
        p.gruende.append(f'Missionszustand unbekannt ({fremdtext(zustand, 30)})')
    if status.get('cancel_pending') is True:
        p.gruende.append('ein Abbruch läuft noch')
    ausfuehrung = status.get('go_to_room_execution')
    if ausfuehrung != GO_TO_ROOM_ECHT:
        p.gruende.append('der mission_manager fährt Räume nicht echt an (go_to_room_execution '
                         f'{fremdtext(ausfuehrung, 40)}) – läuft der Start der Raumfahrt?')
    karte = status.get('semantic_map') if isinstance(status.get('semantic_map'), dict) else {}
    if karte.get('available') is not True:
        p.fehlt.append('der mission_manager hat keine gültige Raumkarte '
                       f'({fremdtext(karte.get("error") or "?", 100)})')
    elif snapshot is not None and karte.get('map_fingerprint') != snapshot.fingerprint:
        p.fehlt.append('mission_manager und Raumspeicher nennen verschiedene Karten')


def _empfaenger(lage: Lage, p: Pruefung) -> None:
    namen = list(lage.auftrag_empfaenger)
    andere = sorted({n for n in namen if n != MISSION_KNOTEN})
    if namen.count(MISSION_KNOTEN) > 1:
        p.gruende.append('der mission_manager läuft mehrfach im Netz – ein Auftrag liefe '
                         'mehrfach')
    grund = empfaenger_grund(lage)
    if grund is not None:
        p.fehlt.append(grund)
    p.zeilen.append(f'Empfänger des Auftrags: {", ".join(sorted(set(namen))) or "keiner"} ('
                    + ('verbunden' if grund is None else 'nicht verbunden') + ')'
                    + (f'; außer dem mission_manager: {", ".join(andere)}' if andere else ''))


def _antrieb(lage: Lage, ohne_antrieb: bool, p: Pruefung) -> None:
    fremd = sorted({n for n in lage.cmd_vel_empfaenger if not ist_beobachter(n)})
    antrieb = ANTRIEB_KNOTEN in lage.knoten or ANTRIEB_KNOTEN in fremd
    if antrieb:
        p.zeilen.append('ACHTUNG Antrieb: base_hardware läuft – Amadeus fährt wirklich; '
                        + empfaenger_text(fremd))
    elif LESER_KNOTEN in lage.knoten:
        p.zeilen.append('Antrieb: aus (nur der Leser der Radsensoren läuft); '
                        + empfaenger_text(fremd))
    else:
        p.zeilen.append('Antrieb: unklar (weder base_hardware noch der Leser der Radsensoren '
                        'im Netz); ' + empfaenger_text(fremd))
    if not ohne_antrieb:
        return
    if antrieb:
        p.gruende.append('--ohne-antrieb verlangt: kein Antrieb, aber base_hardware läuft')
    elif fremd:
        p.gruende.append(f'--ohne-antrieb verlangt: niemand empfängt {CMD_VEL}, es empfangen: '
                         + ', '.join(fremd))
    elif LESER_KNOTEN not in lage.knoten:
        p.fehlt.append(f'Betrieb ohne Antrieb nicht belegt ({LESER_KNOTEN} nicht im Netz)')


def pruefe_raumauftrag(lage: Lage, eingabe: str, jetzt: float,
                       ohne_antrieb: bool = False) -> Pruefung:
    """Alle Regeln vor dem Senden -> Pruefung (Zeilen ohne Koordinaten)."""
    p = Pruefung()
    snapshot = _raumspeicher(lage, jetzt, p)
    if snapshot is not None:
        _raum(snapshot, eingabe, lage, p)
    _notaus(lage, jetzt, p)
    _wiederfinden(lage, jetzt, p)
    _mission(lage, jetzt, snapshot, p)
    _empfaenger(lage, p)
    _antrieb(lage, ohne_antrieb, p)
    return p


# ---------------------------------------------------------------------------
#  Nach dem Senden: Antwort des mission_manager erkennen (ohne ROS, getestet)
# ---------------------------------------------------------------------------

def _kern(status: Optional[dict]) -> Optional[tuple]:
    if not isinstance(status, dict):
        return None
    return status.get('state'), status.get('phase'), status.get('message')


def neue_ablehnung(vorher: Optional[dict], jetzt: dict) -> Optional[str]:
    """Wie die App (RoomDrivePolicy): nichtleer und anders als vorher.

    Der mission_manager meldet Ablehnungen nur in last_rejection (keine
    Anfragenummer); dieselbe Ablehnung zweimal hintereinander ist darum
    nicht zu erkennen (dann greift ANNAHME_FRIST_S).
    """
    neu = str(jetzt.get('last_rejection') or '').strip()
    alt = str((vorher or {}).get('last_rejection') or '').strip()
    return neu if neu and neu != alt else None


def reaktion_raum(nutzlast: dict, vorher: Optional[dict], jetzt: dict) -> tuple[str, str]:
    """Antwort auf den gesendeten Raumauftrag -> (Art, Text).

    Art: ``abgelehnt`` (neue Ablehnung), ``laeuft`` (unser Auftrag läuft),
    ``beendet`` (Text = Endzustand; unser Auftrag oder ein neues Ende ohne
    Start, etwa „Nav2 nicht erreichbar“: dann setzt der mission_manager
    active_command nicht neu), ``wartet``.
    """
    abgelehnt = neue_ablehnung(vorher, jetzt)
    if abgelehnt:
        return 'abgelehnt', abgelehnt
    zustand = jetzt.get('state')
    unser = jetzt.get('active_command') == nutzlast
    if unser and zustand == 'running':
        return 'laeuft', ''
    if zustand in ENDZUSTAENDE:
        schon_vorher = (isinstance(vorher, dict) and vorher.get('active_command') == nutzlast
                        and _kern(vorher) == _kern(jetzt))
        if unser and not schon_vorher:
            return 'beendet', zustand
        if not unser and isinstance(vorher, dict) and _kern(vorher) != _kern(jetzt):
            return 'beendet', zustand
    return 'wartet', ''


# ---------------------------------------------------------------------------
#  Beobachtung (ohne ROS, Zeit von außen; getestet)
# ---------------------------------------------------------------------------

class Zaehler:
    """Fahrbefehle je Thema: alle und ungleich null, je Sekunde und gesamt."""

    def __init__(self, themen: Sequence[str] = FAHRBEFEHL_THEMEN):
        self.themen = tuple(themen)
        self.je_sekunde = {t: [0, 0] for t in self.themen}
        self.summe = {t: [0, 0] for t in self.themen}

    def zaehle(self, thema: str, twist: Any) -> None:
        if thema not in self.summe:
            return
        nicht_null = 1 if ist_nicht_null(twist) else 0
        for tabelle in (self.je_sekunde, self.summe):
            tabelle[thema][0] += 1
            tabelle[thema][1] += nicht_null

    def zeile(self) -> str:
        teile = [f'{t} {a}/{n}' for t, (a, n) in self.je_sekunde.items()]
        for eintrag in self.je_sekunde.values():
            eintrag[0] = eintrag[1] = 0
        return 'Fahrbefehle je s (alle/≠0): ' + ', '.join(teile)

    def summenzeile(self) -> str:
        return 'Fahrbefehle gesamt (alle/≠0): ' + ', '.join(
            f'{t} {a}/{n}' for t, (a, n) in self.summe.items())


def gier_aus(qx: float, qy: float, qz: float, qw: float) -> float:
    """Gierwinkel aus einem Quaternion (nur für Drehbeträge, nie ausgegeben)."""
    return math.atan2(2.0 * (qw * qz + qx * qy), 1.0 - 2.0 * (qy * qy + qz * qz))


def grad(rad: float) -> str:
    return zahl(math.degrees(rad), 0)


class Odometrie:
    """Weg, Drehung und Tempo laut /odom; nur Beträge, nie eine Lage.

    Der Weg ist die Summe der Schritte zwischen zwei Meldungen, die Drehung
    die Summe der Beträge der Gieränderung. Ein Schritt über SPRUNG_M bzw.
    SPRUNG_RAD (etwa ein Neustart des EKF) zählt nicht als Weg, nur als
    Sprung.
    """

    def __init__(self):
        self.lage: Optional[tuple] = None        # (x, y, gier), nur intern
        self.zeit: Optional[float] = None
        self.weg = 0.0
        self.drehung = 0.0
        self.v = 0.0
        self.w = 0.0
        self.spruenge = 0
        self.unlesbar = 0
        self.steht_seit: Optional[float] = None
        self.steht_weg = 0.0
        self.steht_drehung = 0.0

    def messung(self, jetzt: float, x: float, y: float, gier: float, v: float,
                w: float) -> None:
        werte = (x, y, gier, v, w)
        if not all(isinstance(z, (int, float)) and math.isfinite(z) for z in werte):
            self.unlesbar += 1
            return
        if self.lage is not None:
            schritt = math.hypot(x - self.lage[0], y - self.lage[1])
            dreh = abs(math.atan2(math.sin(gier - self.lage[2]), math.cos(gier - self.lage[2])))
            if schritt > SPRUNG_M or dreh > SPRUNG_RAD:
                self.spruenge += 1
            else:
                self.weg += schritt
                self.drehung += dreh
        self.lage, self.zeit, self.v, self.w = (x, y, gier), jetzt, v, w
        if abs(v) <= STEHT_V and abs(w) <= STEHT_W:
            if self.steht_seit is None:
                self.steht_seit, self.steht_weg, self.steht_drehung = jetzt, self.weg, self.drehung
        else:
            self.steht_seit = None

    def frisch(self, jetzt: float) -> bool:
        return self.zeit is not None and jetzt - self.zeit <= ODOM_ALTER_S

    def steht(self, jetzt: float) -> Optional[bool]:
        """True steht (seit STEHT_DAUER_S), False fährt, None ohne frische Meldung."""
        if not self.frisch(jetzt):
            return None
        return self.steht_seit is not None and jetzt - self.steht_seit >= STEHT_DAUER_S

    def _zusatz(self) -> str:
        teile = []
        if self.spruenge:
            teile.append(f'{self.spruenge} Sprünge nicht gezählt')
        if self.unlesbar:
            teile.append(f'{self.unlesbar} Meldungen unlesbar')
        return f' ({", ".join(teile)})' if teile else ''

    def text(self, jetzt: float) -> str:
        if self.zeit is None:
            return f'Odometrie: keine Meldung ({ODOM_THEMA})'
        summe = f'Weg {zahl(self.weg, 2)} m, Drehung {grad(self.drehung)}°'
        if not self.frisch(jetzt):
            return (f'Odometrie: {summe}; keine frische Meldung (zuletzt '
                    f'{vor(jetzt - self.zeit)}){self._zusatz()}')
        return (f'Odometrie: {summe}, jetzt {zahl(abs(self.v), 2)} m/s, '
                f'{grad(abs(self.w))}°/s{self._zusatz()}')

    def summe(self) -> str:
        if self.zeit is None:
            return f'Odometrie: keine Meldung ({ODOM_THEMA})'
        return (f'Odometrie gesamt: Weg {zahl(self.weg, 2)} m, Drehung {grad(self.drehung)}°'
                f'{self._zusatz()}')


class Nachlauf:
    """Wie weit Amadeus nach dem NOT-AUS noch fährt (laut Odometrie)."""

    def __init__(self, zeit: float, odo: Odometrie):
        self.zeit = zeit
        self.weg = odo.weg
        self.drehung = odo.drehung
        self.v = abs(odo.v)
        self.frisch = odo.frisch(zeit)
        self.stand_schon = odo.steht(zeit) is True
        self.gemeldet = False

    def pruefen(self, jetzt: float, odo: Odometrie) -> Optional[str]:
        if self.gemeldet:
            return None
        if not self.frisch:
            self.gemeldet = True
            return (f'NOT-AUS: Nachlauf unbekannt – keine frische Odometrie ({ODOM_THEMA}) beim '
                    'NOT-AUS')
        steht = odo.steht(jetzt)
        if steht and odo.steht_seit is not None:
            self.gemeldet = True
            if self.stand_schon or odo.steht_seit <= self.zeit:
                return 'NOT-AUS: Amadeus stand schon (laut Odometrie) – kein Nachlauf'
            return (f'NOT-AUS: Amadeus steht laut Odometrie nach '
                    f'{zahl(odo.steht_seit - self.zeit)} s; Nachlauf '
                    f'{zahl(max(0.0, odo.steht_weg - self.weg), 2)} m, '
                    f'{grad(max(0.0, odo.steht_drehung - self.drehung))}° (beim NOT-AUS '
                    f'{zahl(self.v, 2)} m/s, Weg bis dahin {zahl(self.weg, 2)} m)')
        if jetzt - self.zeit >= NACHLAUF_FRIST_S:
            self.gemeldet = True
            if steht is None:
                return (f'NOT-AUS: Nachlauf unbekannt – Odometrie ({ODOM_THEMA}) seit dem NOT-AUS '
                        'nicht mehr frisch')
            return (f'NOT-AUS: Amadeus steht laut Odometrie nach {zahl(NACHLAUF_FRIST_S, 0)} s '
                    f'NOCH NICHT (Weg seit dem NOT-AUS {zahl(odo.weg - self.weg, 2)} m, jetzt '
                    f'{zahl(abs(odo.v), 2)} m/s, {grad(abs(odo.w))}°/s)')
        return None


class Beobachtung:
    """Was nach dem Senden (oder allein) passiert; jede Methode liefert Zeilen."""

    def __init__(self, art: str, *, start: float, beginn: float, dauer: float,
                 gesendet: Optional[float] = None, nutzlast: Optional[dict] = None,
                 raumname: str = '', vorher: Optional[dict] = None,
                 vorher_zeit: Optional[float] = None,
                 notaus: Optional[tuple] = None, wiederfinden: Optional[tuple] = None):
        if art not in ('raum', 'abbrechen', 'beobachten'):
            raise ValueError(f'unbekannte Art {art!r}')
        self.art = art
        self.start = start
        self.beginn = beginn
        self.dauer = dauer
        self.ende_zeit = beginn + dauer
        self.gesendet = gesendet
        self.nutzlast = nutzlast
        self.raumname = raumname
        # Basis für die Antwort: der Missionsstatus beim Senden. Beim Abbruch
        # ohne Status wird der erste gehörte Status die Basis.
        self.basis = vorher
        self.basis_gesetzt = vorher is not None
        self.lief_beim_senden = None if vorher is None else vorher.get('state') == 'running'
        self.letzte = vorher
        self.letzte_zeit = vorher_zeit if vorher is not None else None
        self.angenommen = False
        self.lief = False
        self.ende: Optional[tuple] = None              # (Zeit, Rückgabe, Text, Nachlauf)
        self.notaus_zeit, self.notaus_wert = notaus if notaus else (None, None)
        self.lok_zeit, self.lok_wert = wiederfinden if wiederfinden else (None, None)
        self.mission_still = self.notaus_still = self.lok_still = False
        self.zaehler = Zaehler()
        self.odo = Odometrie()
        self.nachlauf: Optional[Nachlauf] = None
        # Bewegung ohne Mission: bis eine laufende Mission zu sehen ist
        self.ohne_mission_nicht_null = 0
        self.weg_bis_mission: Optional[float] = None
        self.abstand_offen: Optional[dict] = None
        self.letzte_abstand_zeit = -math.inf
        self.typ_hinweise: set = set()

    def _z(self, jetzt: float, text: str) -> str:
        return zeitstempel(self.start, jetzt, text)

    def _ende(self, jetzt: float, code: int, text: str, nachlauf: bool) -> None:
        if self.ende is None:
            self.ende = (jetzt, code, text, nachlauf)

    def _ende_aus(self, jetzt: float, status: dict) -> list[str]:
        zustand = status.get('state')
        wer = f'Raumfahrt nach „{self.raumname}“' if self.art == 'raum' else 'Mission'
        text = {'success': f'{wer} erfolgreich beendet', 'failed': f'{wer} fehlgeschlagen',
                'canceled': f'{wer} abgebrochen'}[zustand]
        meldung = fremdtext(status.get('message') or '–', 120)
        self._ende(jetzt, ERFOLG if zustand == 'success' else GESCHEITERT,
                   f'ERGEBNIS: {text} – {meldung}', True)
        return [self._z(jetzt, f'Ende: {text}; noch {zahl(NACHLAUF_S, 0)} s Fahrbefehle zählen')]

    # --- Eingänge ---------------------------------------------------------

    def fahrbefehl(self, thema: str, twist: Any) -> None:
        self.zaehler.zaehle(thema, twist)
        if thema == CMD_VEL and not self.lief and ist_nicht_null(twist):
            self.ohne_mission_nicht_null += 1

    def odometrie(self, jetzt: float, x: float, y: float, gier: float, v: float,
                  w: float) -> list[str]:
        self.odo.messung(jetzt, x, y, gier, v, w)
        return self._nachlauf(jetzt)

    def _nachlauf(self, jetzt: float) -> list[str]:
        if self.nachlauf is None:
            return []
        zeile = self.nachlauf.pruefen(jetzt, self.odo)
        return [self._z(jetzt, zeile)] if zeile else []

    def notaus(self, jetzt: float, wert: bool) -> list[str]:
        zeilen = []
        if self.notaus_still or wert != self.notaus_wert:
            zeilen.append(self._z(jetzt, 'NOT-AUS: ' + ('AKTIV (Halt)' if wert else 'frei')))
        if wert and self.notaus_wert is False:
            # Übergang frei -> AKTIV während der Beobachtung: Nachlauf messen
            self.nachlauf = Nachlauf(jetzt, self.odo)
        self.notaus_zeit, self.notaus_wert, self.notaus_still = jetzt, wert, False
        return zeilen

    def wiederfinden(self, jetzt: float, wert: bool) -> list[str]:
        zeilen = []
        if self.lok_still or wert != self.lok_wert:
            zeilen.append(self._z(jetzt, 'Wiederfinden: '
                                  + ('bestätigt' if wert else 'NICHT bestätigt')))
        self.lok_zeit, self.lok_wert, self.lok_still = jetzt, wert, False
        return zeilen

    def mission(self, jetzt: float, status: Optional[dict]) -> list[str]:
        if status is None:
            return [self._z(jetzt, 'Missionsstatus nicht lesbar (kein JSON-Objekt)')]
        zeilen = []
        if self.mission_still:
            zeilen.append(self._z(jetzt, 'Missionsstatus wieder da'))
            self.mission_still = False
        alt = self.letzte
        self.letzte, self.letzte_zeit = status, jetzt
        zeilen += self._aenderungen(jetzt, alt, status)
        if self.ende is None:
            zeilen += self._bewerten(jetzt, status)
        if self.lief and self.weg_bis_mission is None:
            self.weg_bis_mission = self.odo.weg
        return zeilen

    def ohne_mission_zeile(self) -> str:
        """Hat sich Amadeus bewegt, bevor (oder ohne dass) eine Mission lief?"""
        if self.lief and self.weg_bis_mission is not None:
            return (f'Vor der Mission: Befehle ≠0 auf {CMD_VEL} {self.ohne_mission_nicht_null}, '
                    f'Weg {zahl(self.weg_bis_mission, 2)} m')
        weg = (f'Weg {zahl(self.odo.weg, 2)} m' if self.odo.zeit is not None
               else f'Weg unbekannt (keine Odometrie, {ODOM_THEMA})')
        return (f'Ohne Mission (ganze Beobachtung): Befehle ≠0 auf {CMD_VEL} '
                f'{self.ohne_mission_nicht_null}, {weg}')

    def _aenderungen(self, jetzt: float, alt: Optional[dict], status: dict) -> list[str]:
        zeilen = []
        kern_alt, kern_neu = _kern(alt), _kern(status)
        if kern_alt != kern_neu:
            nur_abstand = (kern_alt is not None and kern_alt[:2] == kern_neu[:2]
                           and _ABSTANDSMELDUNG.fullmatch(str(kern_alt[2] or '')) is not None
                           and _ABSTANDSMELDUNG.fullmatch(str(kern_neu[2] or '')) is not None)
            if nur_abstand and jetzt - self.letzte_abstand_zeit < 1.0:
                self.abstand_offen = status            # Restabstand höchstens 1-mal je s
            else:
                zeilen.append(self._z(jetzt, missionszeile(status)))
                self.abstand_offen = None
                if _ABSTANDSMELDUNG.fullmatch(str(kern_neu[2] or '')):
                    self.letzte_abstand_zeit = jetzt
        if alt is not None:
            neu = neue_ablehnung(alt, status)
            if neu:
                zeilen.append(self._z(jetzt, f'mission_manager lehnt ab: {fremdtext(neu)}'))
        return zeilen

    def _bewerten(self, jetzt: float, status: dict) -> list[str]:
        zustand = status.get('state')
        if self.art == 'raum':
            if self.angenommen:
                return self._ende_aus(jetzt, status) if zustand in ENDZUSTAENDE else []
            art, text = reaktion_raum(self.nutzlast or {}, self.basis, status)
            if art == 'abgelehnt':
                self._ende(jetzt, ABGELEHNT, f'ABGELEHNT vom mission_manager: {fremdtext(text)}',
                           False)
                return []
            if art == 'laeuft':
                self.angenommen = self.lief = True
                return [self._z(jetzt, 'Auftrag vom mission_manager angenommen')]
            if art == 'beendet':
                self.angenommen = True
                return self._ende_aus(jetzt, status)
            return []
        if self.art == 'abbrechen':
            if not self.basis_gesetzt:
                # Ohne Status beim Senden: der erste gehörte ist die Basis.
                self.basis, self.basis_gesetzt = status, True
                self.lief_beim_senden = (zustand == 'running'
                                         or status.get('cancel_pending') is True)
                return []
            neu = neue_ablehnung(self.basis, status)
            if neu:
                self._ende(jetzt, ABGELEHNT, f'ABGELEHNT vom mission_manager: {fremdtext(neu)}',
                           False)
                return []
            if self.lief_beim_senden and zustand in ENDZUSTAENDE:
                return self._ende_aus(jetzt, status)
            return []
        if zustand == 'running':                         # nur beobachten
            self.lief = True
        elif self.lief and zustand in ENDZUSTAENDE:
            return self._ende_aus(jetzt, status)
        return []

    # --- einmal je Sekunde --------------------------------------------------

    def _still(self, zeit: Optional[float], grenze: float, jetzt: float) -> bool:
        if zeit is None:
            return jetzt - self.beginn > STATUS_FEHLT_S
        return jetzt - zeit > grenze

    def sekunde(self, jetzt: float, empfaenger: Sequence[str] = (),
                typen: Optional[dict] = None) -> list[str]:
        zeilen = []
        if self.abstand_offen is not None:
            zeilen.append(self._z(jetzt, missionszeile(self.abstand_offen)))
            self.abstand_offen = None
            self.letzte_abstand_zeit = jetzt
        for thema, arten in sorted((typen or {}).items()):
            if arten and TWIST_TYP not in arten and thema not in self.typ_hinweise:
                self.typ_hinweise.add(thema)
                zeilen.append(self._z(jetzt, f'Hinweis: {thema} hat den Typ {", ".join(arten)}'
                                      ' – hier nicht gezählt'))
        zeilen.append(self._z(jetzt, self.zaehler.zeile() + '; ' + empfaenger_text(empfaenger)
                              + '; ' + self.odo.text(jetzt)))
        zeilen += self._nachlauf(jetzt)
        if not self.mission_still and self._still(self.letzte_zeit, STATUS_FEHLT_S, jetzt):
            self.mission_still = True
            alter = None if self.letzte_zeit is None else jetzt - self.letzte_zeit
            zeilen.append(self._z(jetzt, f'Missionsstatus fehlt ({MISSION_THEMA}, zuletzt '
                                  f'{vor(alter)})'))
        if not self.notaus_still and self._still(self.notaus_zeit, ALTER_S, jetzt):
            self.notaus_still = True
            zeilen.append(self._z(jetzt, f'NOT-AUS: keine frische Meldung ({NOTAUS_THEMA}; '
                                  'safety_monitor?)'))
        if not self.lok_still and self._still(self.lok_zeit, ALTER_S, jetzt):
            self.lok_still = True
            zeilen.append(self._z(jetzt, f'Wiederfinden: keine frische Meldung '
                                  f'({WIEDERFINDEN_THEMA})'))
        self._fristen(jetzt)
        return zeilen

    def _fristen(self, jetzt: float) -> None:
        if self.ende is not None or self.gesendet is None:
            return
        if jetzt - self.gesendet < ANNAHME_FRIST_S:
            return
        if self.art == 'raum' and not self.angenommen:
            text = (f'ABGELEHNT: keine erkennbare Antwort des mission_manager in '
                    f'{zahl(ANNAHME_FRIST_S, 0)} s')
            alt = str((self.basis or {}).get('last_rejection') or '').strip()
            if alt:
                text += (f' (schon vor dem Senden abgelehnt: {fremdtext(alt, 100)} – womöglich '
                         'aus demselben Grund)')
            self._ende(jetzt, ABGELEHNT, text, False)
        elif self.art == 'abbrechen' and self.lief_beim_senden is False:
            self._ende(jetzt, ABGELEHNT, 'ABGELEHNT: keine laufende Mission – nichts abzubrechen',
                       False)

    # --- Ende -------------------------------------------------------------

    def nachlauf_offen(self, jetzt: float) -> bool:
        """Der Nachlauf nach einem NOT-AUS ist noch nicht gemeldet (höchstens bis zur Frist)."""
        return (self.nachlauf is not None and not self.nachlauf.gemeldet
                and jetzt < self.nachlauf.zeit + NACHLAUF_FRIST_S + 1.0)

    def fertig(self, jetzt: float) -> bool:
        if self.nachlauf_offen(jetzt):
            return False
        if self.ende is not None:
            zeit, _, _, nachlauf = self.ende
            return not nachlauf or jetzt >= zeit + NACHLAUF_S
        return jetzt >= self.ende_zeit

    def abschluss(self, jetzt: float) -> tuple[int, list[str]]:
        """-> (Rückgabe, Zeilen); die letzte Zeile nennt Ergebnis und Rückgabe."""
        zeilen = self._nachlauf(jetzt)
        if self.nachlauf is not None and not self.nachlauf.gemeldet:
            self.nachlauf.gemeldet = True
            zeilen.append(self._z(jetzt, f'NOT-AUS: Nachlauf offen – Beobachtung endet vorher (Weg '
                                  f'seit dem NOT-AUS {zahl(self.odo.weg - self.nachlauf.weg, 2)} '
                                  'm)'))
        zeilen.append(self._z(jetzt, self.ohne_mission_zeile()))
        zeilen.append(self._z(jetzt, self.zaehler.summenzeile() + '; ' + self.odo.summe()))
        if self.ende is not None:
            _, code, text, _ = self.ende
            return code, zeilen + [f'{text} (Rückgabe {code})']
        if self.letzte is None:
            return ABGELEHNT, zeilen + [f'DATEN FEHLEN: kein Missionsstatus ({MISSION_THEMA}; '
                                        f'mission_manager?) (Rückgabe {ABGELEHNT})']
        alter = jetzt - self.letzte_zeit
        if alter > STATUS_FEHLT_S:
            return ABGELEHNT, zeilen + [f'DATEN FEHLEN: Missionsstatus seit {zahl(alter)} s '
                                        'nicht gehört – ob eine Mission läuft, ist unbekannt '
                                        f'(Rückgabe {ABGELEHNT})']
        if self.art == 'abbrechen' and not self.lief_beim_senden:
            return ABGELEHNT, zeilen + ['ABGELEHNT: keine laufende Mission – nichts abzubrechen '
                                        f'(Rückgabe {ABGELEHNT})']
        if self.art == 'raum' and not self.angenommen:
            return ABGELEHNT, zeilen + ['ABGELEHNT: keine erkennbare Antwort des mission_manager '
                                        f'(Rückgabe {ABGELEHNT})']
        if self.letzte.get('state') == 'running':
            text = (f'die Mission läuft weiter ({missionszeile(self.letzte)}). Weiter beobachten: '
                    f'{WERKZEUG} --beobachten 120; abbrechen: {WERKZEUG} --abbrechen; '
                    'Halt: NOT-AUS der App')
        else:
            text = 'keine laufende Mission beendet'
        return ZEIT_ABGELAUFEN, zeilen + [f'ZEIT ABGELAUFEN nach {zahl(self.dauer, 0)} s: {text} '
                                          f'(Rückgabe {ZEIT_ABGELAUFEN})']


# ---------------------------------------------------------------------------
#  Ablauf: prüfen, genau einmal senden, beobachten (ROS von außen eingesteckt)
# ---------------------------------------------------------------------------

class EinmalSender:
    """Sendet höchstens einmal; ein zweiter Versuch ist ein Programmfehler."""

    def __init__(self, senden: Callable[[str], None]):
        self._senden = senden
        self.gesendet: Optional[str] = None

    def __call__(self, text: str) -> None:
        if self.gesendet is not None:
            raise RuntimeError('raumauftrag: zweites Senden verboten')
        self.gesendet = text                  # vor dem Senden: nie ein zweiter Versuch
        self._senden(text)


class Ablauf:
    """Gemeinsamer Ablauf ohne ROS.

    ``uhr`` liefert monotone Sekunden, ``drucken`` gibt eine Zeile aus,
    ``senden`` veröffentlicht einen Text auf /mission_manager/command_json
    (hier höchstens einmal), ``drehen(s)`` lässt ROS höchstens s Sekunden
    arbeiten (Rückrufe rufen die Eingänge raumstatus … graph auf).
    """

    def __init__(self, uhr: Callable[[], float], drucken: Callable[[str], None],
                 senden: Callable[[str], None], drehen: Callable[[float], None]):
        self.uhr = uhr
        self._drucken = drucken
        self.senden = EinmalSender(senden)
        self.drehen = drehen
        self.start = uhr()
        self.lage = Lage()
        self.beobachtung: Optional[Beobachtung] = None

    def drucke(self, zeilen: Sequence[str]) -> None:
        for zeile in zeilen:
            self._drucken(zeile)

    # --- Eingänge (ROS-Rückrufe oder Tests) --------------------------------

    def raumstatus(self, text: str) -> None:
        self.lage.raumstatus = (self.uhr(), text)

    def karte(self, karte: Optional[dict]) -> None:
        """/map als Karte (raumfahrt_pruefen.karte_aus_nachricht); nur gerechnet."""
        self.lage.karte = None if karte is None else (self.uhr(), karte)

    def missionsstatus(self, text: str) -> None:
        jetzt, status = self.uhr(), mission_lesen(text)
        self.lage.mission = (jetzt, status)
        if self.beobachtung is not None:
            self.drucke(self.beobachtung.mission(jetzt, status))

    def notaus(self, wert: bool) -> None:
        jetzt, aktiv = self.uhr(), wert is not False      # nur ein klares false ist frei
        self.lage.notaus = (jetzt, aktiv)
        if self.beobachtung is not None:
            self.drucke(self.beobachtung.notaus(jetzt, aktiv))

    def wiederfinden(self, wert: bool) -> None:
        jetzt = self.uhr()
        self.lage.wiederfinden = (jetzt, wert is True)
        if self.beobachtung is not None:
            self.drucke(self.beobachtung.wiederfinden(jetzt, wert is True))

    def fahrbefehl(self, thema: str, twist: Any) -> None:
        if self.beobachtung is not None:
            self.beobachtung.fahrbefehl(thema, twist)

    def odometrie(self, x: float, y: float, gier: float, v: float, w: float) -> None:
        """/odom: Lage nur gerechnet (Weg, Drehung), nie ausgegeben."""
        if self.beobachtung is not None:
            self.drucke(self.beobachtung.odometrie(self.uhr(), x, y, gier, v, w))

    def graph(self, *, auftrag_empfaenger: Sequence[str] = (), auftrag_verbunden: int = 0,
              cmd_vel_empfaenger: Sequence[str] = (), knoten: Sequence[str] = (),
              typen: Optional[dict] = None) -> None:
        self.lage.auftrag_empfaenger = tuple(auftrag_empfaenger)
        self.lage.auftrag_verbunden = int(auftrag_verbunden)
        self.lage.cmd_vel_empfaenger = tuple(cmd_vel_empfaenger)
        self.lage.knoten = tuple(knoten)
        self.lage.fahrbefehl_typen = dict(typen or {})

    def _z(self, jetzt: float, text: str) -> str:
        return zeitstempel(self.start, jetzt, text)

    def _frischer_status(self, jetzt: float) -> bool:
        m = self.lage.mission
        return m is not None and m[1] is not None and jetzt - m[0] <= STATUS_FEHLT_S

    # --- Betriebsarten -----------------------------------------------------

    def raum(self, eingabe: str, *, dauer: float = RAUM_DAUER_S,
             ohne_antrieb: bool = False) -> int:
        self.drucke([f'Raumauftrag „{kurz(str(eingabe).strip(), 80)}“: Prüfung vor dem Senden '
                     f'(nur lesen, {zahl(MINDEST_WARTEN_S, 0)} bis '
                     f'{zahl(HOECHSTENS_WARTEN_S, 0)} s)']
                    + (['Mit --ohne-antrieb: nur ohne Antrieb.'] if ohne_antrieb else []))
        while True:
            self.drehen(0.05)
            jetzt = self.uhr()
            if jetzt - self.start < MINDEST_WARTEN_S:
                continue
            pruefung = pruefe_raumauftrag(self.lage, eingabe, jetzt, ohne_antrieb)
            if pruefung.frei:
                break
            if pruefung.gruende or jetzt - self.start >= HOECHSTENS_WARTEN_S:
                wort = 'ABGELEHNT' if pruefung.gruende else 'DATEN FEHLEN'
                self.drucke(pruefung.zeilen + [
                    f'{wort}: ' + '; '.join(pruefung.gruende + pruefung.fehlt)
                    + f' – nichts gesendet (Rückgabe {ABGELEHNT})'])
                return ABGELEHNT
        self.drucke(pruefung.zeilen)
        text = nutzlast_raum(pruefung.raum)
        vorher_zeit, vorher = self.lage.mission
        self.senden(text)
        gesendet = self.uhr()
        self.drucke([self._z(gesendet, f'GESENDET (genau einmal) auf {AUFTRAG_THEMA}: {text}'),
                     f'Beobachten höchstens {zahl(dauer, 0)} s. Strg+C beendet nur die '
                     f'Beobachtung, nicht die Fahrt. Abbrechen: {WERKZEUG} --abbrechen; '
                     'Halt: NOT-AUS der App.'])
        self.beobachtung = Beobachtung(
            'raum', start=self.start, beginn=gesendet, dauer=dauer, gesendet=gesendet,
            nutzlast=json.loads(text), raumname=pruefung.raum.name, vorher=vorher,
            vorher_zeit=vorher_zeit, notaus=self.lage.notaus, wiederfinden=self.lage.wiederfinden)
        return self._beobachten()

    def abbrechen(self, *, dauer: float = ABBRUCH_DAUER_S) -> int:
        self.drucke(['Abbruch: warte auf den mission_manager (höchstens '
                     f'{zahl(VERBINDEN_S, 0)} s)'])
        verbunden_seit = None
        while True:
            self.drehen(0.02)
            jetzt = self.uhr()
            grund = empfaenger_grund(self.lage)
            if grund is None:
                # Verbunden: kurz auf den Missionsstatus warten (Basis für die Antwort).
                verbunden_seit = jetzt if verbunden_seit is None else verbunden_seit
                if self._frischer_status(jetzt) or jetzt - verbunden_seit >= BASIS_WARTEN_S:
                    break
                continue
            if jetzt - self.start >= VERBINDEN_S:
                if MISSION_KNOTEN in self.lage.auftrag_empfaenger and self.lage.auftrag_verbunden:
                    self.drucke(['Hinweis: nicht alle Empfänger verbunden; der Abbruch geht '
                                 'trotzdem hinaus.'])
                    break
                self.drucke([f'NICHT GESENDET: {grund} (Rückgabe {ABGELEHNT})'])
                return ABGELEHNT
        vorher, vorher_zeit = None, None
        if self._frischer_status(self.uhr()):
            vorher_zeit, vorher = self.lage.mission
        self.senden(NUTZLAST_ABBRUCH)
        gesendet = self.uhr()
        self.drucke([self._z(gesendet, f'GESENDET (genau einmal) auf {AUFTRAG_THEMA}: '
                             f'{NUTZLAST_ABBRUCH}'),
                     'Hinweis: Abbrechen ist kein Sicherheitshalt; der Halt ist der NOT-AUS der '
                     'App.']
                    + ([f'Vorher: {missionszeile(vorher)}'] if vorher is not None else []))
        self.beobachtung = Beobachtung(
            'abbrechen', start=self.start, beginn=gesendet, dauer=dauer, gesendet=gesendet,
            vorher=vorher, vorher_zeit=vorher_zeit, notaus=self.lage.notaus,
            wiederfinden=self.lage.wiederfinden)
        return self._beobachten()

    def beobachten(self, dauer: float) -> int:
        self.drucke([f'Beobachten (nur lesen), höchstens {zahl(dauer, 0)} s oder bis eine '
                     'laufende Mission endet. Strg+C beendet die Beobachtung.'])
        self.beobachtung = Beobachtung('beobachten', start=self.start, beginn=self.uhr(),
                                       dauer=dauer)
        return self._beobachten()

    def _beobachten(self) -> int:
        b = self.beobachtung
        naechste = b.beginn + 1.0
        while not b.fertig(self.uhr()):
            self.drehen(0.05)
            jetzt = self.uhr()
            if jetzt >= naechste:
                self.drucke(b.sekunde(jetzt, self.lage.cmd_vel_empfaenger,
                                      self.lage.fahrbefehl_typen))
                while naechste <= jetzt:
                    naechste += 1.0
        code, zeilen = b.abschluss(self.uhr())
        self.drucke(zeilen)
        return code

    def unterbrochen(self, grund: str = 'Strg+C') -> int:
        """Beobachtung von außen beendet (Signal, Fehler); nie ein weiteres Senden."""
        jetzt = self.uhr()
        b = self.beobachtung
        if b is None:
            if self.senden.gesendet is None:
                self.drucke([f'ABGEBROCHEN ({grund}) vor dem Senden – nichts gesendet '
                             f'(Rückgabe {ABGELEHNT})'])
                return ABGELEHNT
            self.drucke([f'ABGEBROCHEN ({grund}) nach dem Senden von {self.senden.gesendet} – '
                         f'Ausgang unbekannt; nachsehen: {WERKZEUG} --beobachten 30 '
                         f'(Rückgabe {ZEIT_ABGELAUFEN})'])
            return ZEIT_ABGELAUFEN
        if b.ende is not None:
            code, zeilen = b.abschluss(jetzt)
            self.drucke(zeilen)
            return code
        if b.letzte is None:
            lage = 'kein Missionsstatus gehört'
        elif b.letzte.get('state') == 'running':
            lage = (f'{missionszeile(b.letzte)} – die Mission läuft weiter; abbrechen: '
                    f'{WERKZEUG} --abbrechen; Halt: NOT-AUS der App')
        else:
            lage = f'{missionszeile(b.letzte)} – keine Mission läuft'
        self.drucke([self._z(jetzt, b.ohne_mission_zeile()),
                     self._z(jetzt, b.zaehler.summenzeile() + '; ' + b.odo.summe()),
                     f'BEOBACHTUNG ABGEBROCHEN ({grund}): {lage} (Rückgabe {ZEIT_ABGELAUFEN})'])
        return ZEIT_ABGELAUFEN


# ---------------------------------------------------------------------------
#  ROS-Teil (dünn): Abos, ein Sender, Graph
# ---------------------------------------------------------------------------

def ros_lauf(a: argparse.Namespace) -> int:
    try:
        from geometry_msgs.msg import Twist
        from nav_msgs.msg import OccupancyGrid, Odometry
        import rclpy
        from rclpy.executors import ExternalShutdownException
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import Bool, String
    except ImportError as fehler:
        print(f'DATEN FEHLEN: ROS-Umgebung nicht geladen ({kurz(fehler, 100)}) – nichts '
              f'gesendet (Rückgabe {ABGELEHNT})')
        return ABGELEHNT

    rclpy.init(args=None)
    try:
        knoten = rclpy.create_node(f'{EIGENER_PRAEFIX}{uuid.uuid4().hex[:8]}')
    except BaseException:
        if rclpy.ok():
            rclpy.shutdown()
        raise
    sender = None
    if a.raum is not None or a.abbrechen:
        # Wie das Abo des mission_manager: RELIABLE, VOLATILE, Tiefe 10
        sender = knoten.create_publisher(String, AUFTRAG_THEMA, QoSProfile(depth=10))

    def senden(text: str) -> None:
        if sender is None:
            raise RuntimeError('raumauftrag: Senden nur mit --raum oder --abbrechen')
        sender.publish(String(data=text))

    def drucken(zeile: str) -> None:
        print(zeile, flush=True)

    letzter_graph = [-math.inf]

    def graph() -> None:
        eigen = knoten.get_name()

        def namen(infos):
            return [i.node_name for i in infos if i.node_name != eigen]
        themen = dict(knoten.get_topic_names_and_types())
        ablauf.graph(
            auftrag_empfaenger=namen(knoten.get_subscriptions_info_by_topic(AUFTRAG_THEMA)),
            auftrag_verbunden=sender.get_subscription_count() if sender is not None else 0,
            cmd_vel_empfaenger=namen(knoten.get_subscriptions_info_by_topic(CMD_VEL)),
            knoten=[n for n in knoten.get_node_names() if n != eigen],
            typen={t: list(themen[t]) for t in FAHRBEFEHL_THEMEN if t in themen})

    def drehen(sekunden: float) -> None:
        rclpy.spin_once(knoten, timeout_sec=sekunden)
        if time.monotonic() - letzter_graph[0] >= GRAPH_TAKT_S:
            letzter_graph[0] = time.monotonic()
            graph()

    ablauf = Ablauf(time.monotonic, drucken, senden, drehen)
    try:
        # Gehaltene Meldungen (TRANSIENT_LOCAL) wie bei den Sendern; Tiefe 10,
        # damit kurz hintereinander gesendete Zustände nicht zusammenfallen.
        fest = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        knoten.create_subscription(String, RAUM_THEMA, lambda m: ablauf.raumstatus(m.data),
                                   QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                                              durability=DurabilityPolicy.TRANSIENT_LOCAL))
        if a.raum is not None and karte_aus_nachricht is not None:
            # Gehaltene Karte (wie der Kartenserver): nur für den Freiraum am Fahrziel.
            knoten.create_subscription(
                OccupancyGrid, KARTE_THEMA, lambda m: ablauf.karte(karte_aus_nachricht(m)),
                QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                           durability=DurabilityPolicy.TRANSIENT_LOCAL))
        knoten.create_subscription(String, MISSION_THEMA,
                                   lambda m: ablauf.missionsstatus(m.data), fest)
        knoten.create_subscription(Bool, NOTAUS_THEMA, lambda m: ablauf.notaus(m.data), fest)
        knoten.create_subscription(Bool, WIEDERFINDEN_THEMA,
                                   lambda m: ablauf.wiederfinden(m.data), QoSProfile(depth=10))
        # Nur zählen: BEST_EFFORT passt zu jedem Sender und bremst keinen.
        zaehlen = QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT)
        for thema in FAHRBEFEHL_THEMEN:
            knoten.create_subscription(Twist, thema,
                                       lambda m, t=thema: ablauf.fahrbefehl(t, m), zaehlen)

        def odom(m) -> None:
            p, q = m.pose.pose.position, m.pose.pose.orientation
            ablauf.odometrie(p.x, p.y, gier_aus(q.x, q.y, q.z, q.w),
                             m.twist.twist.linear.x, m.twist.twist.angular.z)
        knoten.create_subscription(Odometry, ODOM_THEMA, odom,
                                   QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT))
        if a.raum is not None:
            return ablauf.raum(a.raum, dauer=a.dauer or RAUM_DAUER_S,
                               ohne_antrieb=a.ohne_antrieb)
        if a.abbrechen:
            return ablauf.abbrechen(dauer=a.dauer or ABBRUCH_DAUER_S)
        return ablauf.beobachten(a.beobachten)
    except (KeyboardInterrupt, ExternalShutdownException):
        return ablauf.unterbrochen('Strg+C')
    except Exception as fehler:  # noqa: BLE001 - nie mit Rückgabe 1 (= Fahrt gescheitert) enden
        return ablauf.unterbrochen(f'Fehler im Werkzeug: {kurz(type(fehler).__name__)}: '
                                   f'{fremdtext(fehler, 120)}')
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


# ---------------------------------------------------------------------------
#  Aufruf
# ---------------------------------------------------------------------------

def _sekunden(text: str) -> float:
    try:
        wert = float(str(text).replace(',', '.'))
    except ValueError as fehler:
        raise argparse.ArgumentTypeError('Sekunden als Zahl angeben') from fehler
    if not math.isfinite(wert) or wert <= 0 or wert > HOECHSTE_DAUER_S:
        raise argparse.ArgumentTypeError(
            f'Sekunden größer 0 und höchstens {int(HOECHSTE_DAUER_S)}')
    return wert


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.split('\n')[0],
        epilog='Rückgabe: 0 Mission erfolgreich beendet, 1 fehlgeschlagen oder abgebrochen, '
               '2 abgelehnt, nichts gesendet oder Daten fehlen, 3 Zeit abgelaufen (die Mission '
               'läuft womöglich weiter). Gibt nie Koordinaten aus.')
    art = p.add_mutually_exclusive_group(required=True)
    art.add_argument('--raum', metavar='NAME',
                     help='go_to_room genau einmal senden (nach der Prüfung) und beobachten')
    art.add_argument('--abbrechen', action='store_true',
                     help='den Abbruch {"type":"cancel"} genau einmal senden und beobachten')
    art.add_argument('--beobachten', type=_sekunden, metavar='S',
                     help='nur lesen: höchstens S Sekunden oder bis eine laufende Mission endet')
    p.add_argument('--dauer', type=_sekunden, metavar='S',
                   help='Beobachtung nach dem Senden (Vorgabe 60 s bei --raum, 10 s bei '
                        '--abbrechen)')
    p.add_argument('--ohne-antrieb', action='store_true',
                   help='--raum nur ohne Antrieb: base_hardware läuft nicht, der Leser der '
                        'Radsensoren läuft, niemand empfängt /cmd_vel')
    a = p.parse_args(argv)
    if a.dauer is not None and a.beobachten is not None:
        p.error('--dauer nur mit --raum oder --abbrechen')
    if a.ohne_antrieb and a.raum is None:
        p.error('--ohne-antrieb nur mit --raum')
    if a.raum is not None and not _grundform(a.raum):
        p.error('--raum braucht einen Raumnamen')
    return ros_lauf(a)


if __name__ == '__main__':
    sys.exit(main())

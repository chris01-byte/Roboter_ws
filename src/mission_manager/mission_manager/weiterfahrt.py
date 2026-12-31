"""Von selbst weiterfahren nach einem Halt (KONZEPT 10.42, 21.12.2026).

Bis hierher endete eine Raumfahrt, sobald Nav2 einmal aufgab: Eine Person lief
durch den Weg, die Radsensoren setzten kurz aus, der Standort war einen Moment
nicht bestaetigt. Danach stand Amadeus, bis jemand den Raum noch einmal
antippte (Projektinhaber nach K-6v: „der roboter ist angehalten, soweit so
gut, jedoch ist er danach nicht wieder losgefahren als die person weg war“).

Mit dem Parameter ``weiterfahren`` behaelt der Missionsdienst den Auftrag:
Gibt Nav2 auf, wartet er im Stand (Phase ``wartet``; das Fahrtor laesst in
dieser Phase keinen Fahrbefehl durch) und schickt dasselbe Ziel wieder los,
sobald nichts mehr dagegen spricht. Dieses Modul enthaelt nur die Regeln und
Texte, ohne ROS; mission_manager_node haengt sie ein.

Was NICHT von selbst weitergeht, sondern die Fahrt beendet:

- NOT-AUS und „Fahrt abbrechen“ (unveraendert, LAB-1 Abschnitt 4),
- eine geaenderte oder ungueltige Karte,
- Amadeus wurde ohne Fahrbefehl bewegt oder braucht Hilfe,
- die Raeder drehen sich trotz Fahrbefehl nicht (steht an etwas, das der Laser
  nicht sieht, oder Motorsperre): nicht dagegen anfahren,
- die Motoren haben laenger geschwiegen (Fahrtor: neuer_auftrag_noetig) oder
  ein Sensor ist bleibend gesperrt,
- 3 Minuten ohne Fortschritt, 15 Minuten Gesamtdauer, 40 Versuche oder der
  vierte Verlust des Standorts in einer Fahrt.

Jede Schutzpruefung bleibt, wo sie ist (Fahrtor, Kollisionsmonitor,
Sensorpruefung, Standortpruefung): Dieses Modul entscheidet nur, ob dasselbe
Ziel noch einmal an Nav2 geht.
"""

from collections import deque
from dataclasses import dataclass
import json
import math
from typing import Any, Optional, Tuple


# Phase im Status waehrend des Wartens. Sie steht nicht in AUTHORIZED_PHASES
# des Fahrtors: Dort faehrt in dieser Phase nichts. Die App haengt den Namen
# an ihren Text, darum ein lesbares Wort.
PHASE_WARTET = 'wartet'

# Pausen vor dem naechsten Versuch, wenn der Weg versperrt war (s); der letzte
# Wert gilt fuer alle weiteren. Nach Fortschritt beginnt die Reihe von vorn.
PAUSEN_S = (2.0, 4.0, 6.0, 8.0, 10.0)
# Setzten die Sensoren aus oder fehlte der Standort, bestimmt deren Pruefung,
# wann es weitergeht; danach nur noch ein Augenblick.
PAUSE_KURZ_S = 0.5
# Vor jedem neuen Versuch werden alte Eintraege dicht um Amadeus aus der
# lokalen Hinderniskarte genommen (K-6v, Lauf 3: zehnmal „Hindernis voraus“,
# obwohl kein Laserpunkt in der Naehe lag). Was der Laser wirklich sieht,
# steht nach dieser Ruhe wieder darin.
RAEUMEN_KANTE_M = 1.2
RAEUMEN_RUHE_S = 1.0
RAEUMEN_ANTWORT_S = 3.0

OHNE_FORTSCHRITT_HOECHSTENS_S = 180.0
FAHRT_HOECHSTENS_S = 900.0
VERSUCHE_HOECHSTENS = 40
STANDORT_VERLUSTE_HOECHSTENS = 3
# Fortschritt: so weit vom Ort des letzten Fortschritts entfernt.
FORTSCHRITT_M = 0.30

# Raeder stehen trotz Fahrbefehl: Im Fenster vor dem Aufgeben haette Amadeus
# nach den Befehlen an den Antrieb mindestens so weit fahren (oder drehen)
# muessen, kam aber nicht auf ein Fuenftel davon.
BEFEHL_FENSTER_S = 6.0
BEFEHL_STRECKE_MIN_M = 0.10
BEFEHL_WINKEL_MIN_RAD = 0.35
BEFEHL_ANTEIL_MIN = 0.2
BEFEHL_LUECKE_S = 0.5

# Der Sensorstand des Fahrtors kommt etwa fuenfmal je Sekunde.
SENSORSTAND_ALTER_S = 1.5
SENSORSTAND_MAX_BYTES = 256 * 1024
# Ab hier heisst ein Aussetzer nicht mehr „kurz“.
AUSSETZER_LANG_S = 30.0
# Erst ab hier aendert ein Aussetzer den Text einer laufenden Fahrt.
AUSSETZER_TEXT_AB_S = 0.5

GRUND_WEG = 'weg'
GRUND_SENSOR = 'sensor'
GRUND_STANDORT = 'standort'
GRUND_NAVIGATION = 'navigation'

TEXT_WEITER = 'Amadeus fährt von selbst weiter.'
TEXT_WEG = (
    'Weg versperrt: Amadeus wartet und fährt von selbst weiter, sobald frei '
    'ist.')
TEXT_WEG_OHNE_WARTEN = (
    'Amadeus kommt gerade nicht weiter: Er wartet kurz und versucht es von '
    'selbst noch einmal.')
TEXT_NAVIGATION = (
    'Die Navigation ist gerade nicht bereit: Amadeus wartet und fährt von '
    'selbst weiter.')
TEXT_SENSORPRUEFUNG_STUMM = (
    'Keine Meldung der Sensorprüfung: Amadeus wartet und fährt von selbst '
    'weiter.')
ZUSATZ_STANDORT = 'Danach fährt er von selbst weiter.'

ENDE_STEHT_TROTZ_BEFEHL = (
    'Raumfahrt beendet: Amadeus soll fahren, kommt aber nicht vom Fleck. '
    'Bitte nachsehen: Steht er an etwas an, das der Laser nicht sieht, oder '
    'ist die Motorsperre an?')
ENDE_MOTOREN_STUMM = (
    'Raumfahrt beendet: Die Motoren haben einige Sekunden gar nicht '
    'geantwortet. Bitte nachsehen (Strom, Kabel) und den Raum dann noch '
    'einmal antippen.')
ENDE_FAHRTOR_WARTET = (
    'Raumfahrt beendet: Nach einem Aussetzer der Sensoren gibt das Fahrtor '
    'nur einen neuen Auftrag frei. Bitte den Raum noch einmal antippen.')
ENDE_STANDORT_ZU_OFT = (
    'Raumfahrt beendet: Amadeus hat seinen Standort mehrmals verloren. Bitte '
    'nachsehen, ob er an etwas hängt.')
ENDE_ZIEL_FEHLT = 'Raumfahrt beendet: Das Raumziel gilt nicht mehr.'
ENDE_AUF_DER_STELLE = (
    'Raumfahrt beendet: Amadeus hat sich 3 Minuten lang nur auf der Stelle '
    'bewegt. Bitte den Raum noch einmal antippen.')

SPERRE_RADSENSOREN_START = (
    'Die Radsensoren sind seit dem Start noch nicht bereit. Ist der Not-Halt '
    'am Gerät gelöst? Dann bitte in ein paar Sekunden noch einmal antippen.')
SPERRE_SENSOREN_START = (
    'Die Sensoren sind seit dem Start noch nicht bereit. Bitte in ein paar '
    'Sekunden noch einmal antippen.')
SPERRE_MOTOREN_STUMM = (
    'Amadeus prüft gerade noch die Radsensoren. Bitte in ein paar Sekunden '
    'noch einmal antippen.')


def ende_ohne_fortschritt(grund: str) -> str:
    """Endtext nach OHNE_FORTSCHRITT_HOECHSTENS_S, je nach letztem Grund."""
    if grund == GRUND_SENSOR:
        return ('Raumfahrt beendet: Die Sensoren haben 3 Minuten lang nicht '
                'richtig geantwortet. Bitte Strom und Kabel prüfen.')
    if grund == GRUND_STANDORT:
        return ('Raumfahrt beendet: Amadeus hat seinen Standort 3 Minuten '
                'lang nicht wiedergefunden.')
    if grund == GRUND_NAVIGATION:
        return ('Raumfahrt beendet: Die Navigation war 3 Minuten lang nicht '
                'bereit.')
    return ('Raumfahrt beendet: Amadeus kam 3 Minuten lang nicht weiter. '
            'Bitte den Weg frei machen und den Raum noch einmal antippen.')


def ende_zu_lange(dauer_s: float, versuche: int) -> str:
    return ('Raumfahrt beendet: Amadeus ist nach '
            f'{max(1, round(dauer_s / 60.0))} Minuten und {versuche} Anläufen '
            'nicht angekommen.')


def bleibend_text(grund: str) -> str:
    return (f'Sensoren bleibend gesperrt ({grund}). Start beenden und neu '
            'starten.')


# ---------------------------------------------------------------------------
# Sensorstand des Fahrtors (/fusion/hwt601/status_json)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Sensorstand:
    """Was das Fahrtor zur Sensorpruefung meldet (nur, was hier zaehlt)."""

    gesund: bool
    bleibend: Optional[str]
    neuer_auftrag: Optional[str]    # Endtext, wenn nur ein neuer Auftrag hilft
    radsensoren: bool
    grund: str
    halt_seit_s: Optional[float]
    nie_bereit: bool = False        # seit dem Start noch nie gesund


def _zahl(wert: Any) -> Optional[float]:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    return float(wert) if math.isfinite(wert) else None


def sensorstand_lesen(data: Any) -> Optional[Sensorstand]:
    """Sensorstand lesen; None bei jedem Formfehler (dann wird gewartet)."""
    if not isinstance(data, str) or len(data) > SENSORSTAND_MAX_BYTES:
        return None
    try:
        payload = json.loads(data)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(payload, dict):
        return None
    zustand = payload.get('recovery_state')
    quellen = payload.get('sources_ready')
    bereit = payload.get('hwt_motion_ready')
    if (not isinstance(zustand, str) or not isinstance(quellen, bool)
            or not isinstance(bereit, bool) or 'latched_fault' not in payload):
        return None
    bleibend = payload['latched_fault']
    if bleibend is not None:
        bleibend = str(bleibend)
    gesund = zustand == 'HEALTHY' and quellen and bleibend is None
    grund = payload.get('reason')
    grund = grund if isinstance(grund, str) else ''
    heilung = payload.get('selbstheilung')
    neuer_auftrag = halt_seit = None
    if heilung is None:
        # Ohne Selbstheilung loest das Fahrtor seine Sperre nur ohne Auftrag
        # (KONZEPT 10.22): Die laufende Fahrt kaeme nie wieder frei.
        if gesund and not bereit:
            neuer_auftrag = ENDE_FAHRTOR_WARTET
    elif not isinstance(heilung, dict):
        return None
    else:
        if heilung.get('neuer_auftrag_noetig') is not False:
            neuer_auftrag = ENDE_MOTOREN_STUMM
        halt_seit = _zahl(heilung.get('halt_seit_s'))
    return Sensorstand(
        gesund=gesund, bleibend=bleibend, neuer_auftrag=neuer_auftrag,
        radsensoren=grund.startswith('wheel'), grund=grund,
        halt_seit_s=halt_seit, nie_bereit=zustand == 'STARTUP')


def aussetzer_text(stand: Sensorstand) -> str:
    """Text waehrend eines Aussetzers der Sensoren."""
    seit = stand.halt_seit_s
    if seit is not None and seit >= AUSSETZER_LANG_S:
        welche = 'Die Radsensoren' if stand.radsensoren else 'Die Sensoren'
        pruefen = ('Strom und Kabel der Motoren' if stand.radsensoren
                   else 'Strom und Kabel')
        return (f'{welche} antworten seit {seit:.0f} s nicht richtig. Amadeus '
                f'wartet. Bitte {pruefen} prüfen.')
    welche = 'der Radsensoren' if stand.radsensoren else 'der Sensoren'
    return (f'Kurzer Aussetzer {welche}: Amadeus wartet und fährt gleich von '
            'selbst weiter.')


def laufend_text(stand: Optional[Sensorstand]) -> Optional[str]:
    """Text einer laufenden Fahrt, waehrend das Fahrtor wegen Sensoren haelt."""
    if stand is None or stand.gesund or stand.bleibend is not None:
        return None
    if stand.halt_seit_s is not None and stand.halt_seit_s < AUSSETZER_TEXT_AB_S:
        return None
    return aussetzer_text(stand)


def fahrt_beenden(stand: Optional[Sensorstand]) -> Optional[str]:
    """Endtext, wenn der Sensorstand diese Fahrt nicht mehr zulaesst."""
    if stand is None:
        return None
    if stand.bleibend is not None:
        return f'Raumfahrt beendet: {bleibend_text(stand.bleibend)}'
    return stand.neuer_auftrag


def auftrag_ablehnen(stand: Optional[Sensorstand]) -> Optional[str]:
    """Grund, einen neuen Auftrag gar nicht erst anzunehmen."""
    if stand is None:
        return None
    if stand.bleibend is not None:
        return bleibend_text(stand.bleibend)
    if stand.nie_bereit:
        # Sonst wartete die Fahrt, bis jemand den Not-Halt loest, und Amadeus
        # fuehre los, waehrend er danebensteht.
        return (SPERRE_RADSENSOREN_START if stand.radsensoren
                else SPERRE_SENSOREN_START)
    return SPERRE_MOTOREN_STUMM if stand.neuer_auftrag is not None else None


# ---------------------------------------------------------------------------
# Hindernisse vor dem naechsten Versuch
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Hindernis:
    """Warum dasselbe Ziel gerade nicht wieder losgeschickt werden darf."""

    art: str
    text: str
    # Die Uhr fuer „ohne Fortschritt“ steht, solange der Waechter selbst
    # sucht; dessen eigene Grenzen (braucht Hilfe) beenden das.
    uhr_steht: bool = False


def sensor_hindernis(stand: Optional[Sensorstand]) -> Optional[Hindernis]:
    if stand is None:
        return Hindernis(GRUND_SENSOR, TEXT_SENSORPRUEFUNG_STUMM)
    if stand.gesund:
        return None
    return Hindernis(GRUND_SENSOR, aussetzer_text(stand))


def standort_hindernis(text: Optional[str], sucht: bool) -> Hindernis:
    """``text``: Klartext zum Standort (localization_user_text)."""
    klar = (text or 'Standort nicht bestätigt.').strip()
    return Hindernis(GRUND_STANDORT, f'{klar} {ZUSATZ_STANDORT}', uhr_steht=sucht)


NAVIGATION_HINDERNIS = Hindernis(GRUND_NAVIGATION, TEXT_NAVIGATION)


# ---------------------------------------------------------------------------
# Eine Raumfahrt ueber mehrere Versuche
# ---------------------------------------------------------------------------
class Weiterfahrt:
    """Merkt sich eine Raumfahrt und entscheidet ueber den naechsten Versuch.

    Alle Zeiten sind time.monotonic() des Aufrufers.
    """

    def __init__(self, now: float):
        self.beginn = now
        self.versuche = 1               # der erste Versuch laeuft
        self.standort_verluste = 0
        self.fortschritt_seit = now
        self.versuch_seit = now
        self.grund = GRUND_WEG
        self.versperrt = False
        self.wartet_seit: Optional[float] = None
        # Fahrt endet mit dem naechsten Ergebnis von Nav2 (Text) bzw. weil
        # jemand abgebrochen hat; dann geht nichts von selbst weiter.
        self.ende_text: Optional[str] = None
        self.abgebrochen = False
        # Weg beim ersten Losfahren, damit die Anzeige des Fortschritts nach
        # einem Halt nicht von vorn beginnt.
        self.anfangsweg: Optional[float] = None
        self._anker: Optional[Tuple[float, float]] = None
        self._fehlversuche = 0          # seit dem letzten Fortschritt
        self._naechster_versuch = now
        self._raeumen_seit: Optional[float] = None
        self._raeumen_fertig: Optional[float] = None
        self._takt = now
        self._befehle = deque()
        self._lagen = deque()

    # --- waehrend der Fahrt ------------------------------------------------
    def lage(self, now: float, x: float, y: float, gier: float) -> None:
        """Lage aus der Rueckmeldung von Nav2: Fortschritt und Bewegung."""
        if not all(math.isfinite(wert) for wert in (x, y, gier)):
            return
        if self._anker is None:
            self._anker = (x, y)
        elif math.hypot(x - self._anker[0], y - self._anker[1]) >= FORTSCHRITT_M:
            self._anker = (x, y)
            self.fortschritt_seit = now
            self._fehlversuche = 0
        if not self._lagen or now - self._lagen[-1][0] >= 0.1:
            self._lagen.append((now, x, y, gier))
        self._aufraeumen(self._lagen, now)

    def befehl(self, now: float, tempo: float, drehrate: float) -> None:
        """Fahrbefehl, wie er beim Antrieb ankommt (nach allen Schutzstufen)."""
        if not (math.isfinite(tempo) and math.isfinite(drehrate)):
            return
        self._befehle.append((now, tempo, drehrate))
        self._aufraeumen(self._befehle, now)

    @staticmethod
    def _aufraeumen(folge: deque, now: float) -> None:
        while folge and now - folge[0][0] > BEFEHL_FENSTER_S:
            folge.popleft()

    def steht_trotz_befehl(self, now: float) -> bool:
        """Sollte er fahren oder drehen und kam trotzdem nicht vom Fleck?

        Vergleicht im Fenster vor ``now`` den Weg, der sich aus den Befehlen
        an den Antrieb ergibt, mit der gemeldeten Lage. Ohne genug Befehle
        (Fahrtor oder Kollisionsmonitor hielten an) oder ohne Lage: nein.
        """
        self._aufraeumen(self._befehle, now)
        self._aufraeumen(self._lagen, now)
        if len(self._befehle) < 2 or len(self._lagen) < 2:
            return False
        strecke = winkel = 0.0
        von = self._lagen[0][0]
        for (t0, tempo, drehrate), (t1, _t, _d) in zip(
                self._befehle, list(self._befehle)[1:]):
            if t0 < von:
                continue
            dauer = min(max(0.0, t1 - t0), BEFEHL_LUECKE_S)
            strecke += tempo * dauer
            winkel += drehrate * dauer
        _t0, x0, y0, gier0 = self._lagen[0]
        _t1, x1, y1, gier1 = self._lagen[-1]
        if abs(strecke) >= BEFEHL_STRECKE_MIN_M:
            return math.hypot(x1 - x0, y1 - y0) < BEFEHL_ANTEIL_MIN * abs(strecke)
        if abs(winkel) >= BEFEHL_WINKEL_MIN_RAD:
            gedreht = sum(
                math.remainder(b[3] - a[3], 2.0 * math.pi)
                for a, b in zip(self._lagen, list(self._lagen)[1:]))
            return abs(gedreht) < BEFEHL_ANTEIL_MIN * abs(winkel)
        return False

    def kommt_nicht_voran(self, now: float) -> Optional[str]:
        """Endtext, wenn Nav2 faehrt, Amadeus aber auf der Stelle bleibt.

        Nav2 gibt dann nicht auf: Schon eine Drehung um 0,05 rad gilt ihm als
        Fortschritt (required_movement_angle). Pendelt der Regler auf der
        Stelle, liefe die Fahrt ohne Ende. Die Zeit zaehlt ab dem juengsten
        Losschicken, nicht ab dem Halt davor.
        """
        seit = max(self.fortschritt_seit, self.versuch_seit)
        if self.wartet or now - seit <= OHNE_FORTSCHRITT_HOECHSTENS_S:
            return None
        return ENDE_AUF_DER_STELLE

    # --- Aufgeben von Nav2 und Warten ---------------------------------------
    @property
    def wartet(self) -> bool:
        return self.wartet_seit is not None

    def warten(self, now: float, grund: str, versperrt: bool = False) -> None:
        """Nav2 hat aufgegeben (oder der Takt hat das Ziel zurueckgenommen)."""
        self.grund = grund
        self.versperrt = versperrt
        self.wartet_seit = now
        self._takt = now
        self._raeumen_seit = None
        self._raeumen_fertig = None
        self._befehle.clear()
        self._lagen.clear()
        if grund == GRUND_STANDORT:
            self.standort_verluste += 1
        if grund in (GRUND_SENSOR, GRUND_STANDORT):
            pause = PAUSE_KURZ_S
        else:
            pause = PAUSEN_S[min(self._fehlversuche, len(PAUSEN_S) - 1)]
            self._fehlversuche += 1
        self._naechster_versuch = now + pause

    def geraeumt(self, now: float) -> None:
        """Der Dienst zum Leeren hat geantwortet."""
        if self._raeumen_seit is not None:
            self._raeumen_fertig = now

    def _text(self) -> str:
        if self.grund == GRUND_WEG:
            return TEXT_WEG if self.versperrt else TEXT_WEG_OHNE_WARTEN
        return TEXT_WEITER

    def entscheiden(
            self, now: float, hindernis: Optional[Hindernis] = None
            ) -> Tuple[str, str]:
        """(``warten`` | ``raeumen`` | ``senden`` | ``beenden``, Text).

        Im Takt gerufen, solange er wartet. ``raeumen`` kommt je Versuch
        einmal: Dann leert der Aufrufer die Naehe in der lokalen
        Hinderniskarte. Taucht danach ein Hindernis auf, beginnt der Versuch
        neu.
        """
        vergangen = max(0.0, now - self._takt)
        self._takt = now
        if hindernis is not None and hindernis.uhr_steht:
            self.fortschritt_seit += vergangen
        if hindernis is not None:
            self.grund = hindernis.art
        if self.standort_verluste > STANDORT_VERLUSTE_HOECHSTENS:
            return 'beenden', ENDE_STANDORT_ZU_OFT
        if now - self.fortschritt_seit > OHNE_FORTSCHRITT_HOECHSTENS_S:
            return 'beenden', ende_ohne_fortschritt(self.grund)
        if (now - self.beginn > FAHRT_HOECHSTENS_S
                or self.versuche >= VERSUCHE_HOECHSTENS):
            return 'beenden', ende_zu_lange(now - self.beginn, self.versuche)
        if hindernis is not None:
            self._raeumen_seit = None
            self._raeumen_fertig = None
            return 'warten', hindernis.text
        if now < self._naechster_versuch:
            return 'warten', self._text()
        if self._raeumen_seit is None:
            self._raeumen_seit = now
            return 'raeumen', self._text()
        if self._raeumen_fertig is not None:
            if now - self._raeumen_fertig >= RAEUMEN_RUHE_S:
                return 'senden', self._text()
        elif now - self._raeumen_seit >= RAEUMEN_ANTWORT_S:
            return 'senden', self._text()
        return 'warten', self._text()

    def gesendet(self, now: float) -> None:
        """Dasselbe Ziel ging wieder an Nav2."""
        self.versuche += 1
        self.versuch_seit = now
        self.wartet_seit = None
        self._takt = now
        self._raeumen_seit = None
        self._raeumen_fertig = None

    def stand(self, now: float) -> dict:
        """Block ``weiterfahrt`` im Status (nur mit dem Schalter)."""
        return {
            'wartet': self.wartet,
            'grund': self.grund if self.wartet else None,
            'wartet_seit_s': (None if self.wartet_seit is None
                              else round(max(0.0, now - self.wartet_seit), 1)),
            'versuche': self.versuche,
            'ohne_fortschritt_s': round(max(0.0, now - self.fortschritt_seit), 1),
            'hoechstens_s': OHNE_FORTSCHRITT_HOECHSTENS_S,
            'standort_verluste': self.standort_verluste,
        }

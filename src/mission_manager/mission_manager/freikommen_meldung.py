"""Ehrliche Meldungen zum Paket Freikommen (ohne ROS, Entwurf Freikommen 3.6).

Der Knoten ``freikommen`` (robot_navigation, Commit F3) meldet seinen Stand
auf einem eigenen Thema (Schema ``freikommen.v1``, dauerhaft, Tiefe 1, bei
Aenderung und mit 2 Hz) und sendet nur Kennwoerter; die Texte fuer die App
stehen hier woertlich, damit Auftraege sie mit grep finden. Dieses Modul legt
das Schema fest, an das sich der Knoten halten muss (ein Vertragstest
vergleicht beide Listen, sobald es den Knoten gibt).

Der mission_manager nutzt es nur mit ``report_freikommen`` (Vorgabe false):
Die Meldungen aendern nur den Text im Feld ``message``, nie Zustand, Phase
oder Abbruch. Vorrang der Endtexte: NOT-AUS, dann Lage (Paket Wiederfinden),
dann Freikommen.

Felder des Stands:
- ``schema``: ``freikommen.v1``
- ``start``: zufaellige Kennung des Prozesses (Text)
- ``fahrt``: Zahl der beobachteten Fahrtbeginne
- ``anfrage``: Zahl der Anfragen (Ziele der Aktion ``freikommen``)
- ``zustand``: ``bereit``, ``prueft``, ``faehrt_zurueck``, ``haelt_an``,
  ``fertig``
- ``kennwort``: Ergebnis der juengsten Anfrage (leer, solange sie laeuft)
- ``untergrund``: genauer Grund zu ``keine_engstelle`` und
  ``haltebereich_belegt`` (sonst leer)
- ``rueckfahrten_fahrt``, ``rueckfahrten_stelle``: Rueckfahrten in dieser
  Fahrt und an dieser Stelle
- ``strecke_m``: gefahrene Strecke der juengsten Rueckfahrt
- ``tor_grund``: Grund des Fahrtors (Sperrgrund oder Grund der Spur, wie im
  Stand des Fahrtors), leer ohne
"""

import json
import math
from typing import Any, Optional, Tuple

STAND_SCHEMA = 'freikommen.v1'
STAND_FELDER = (
    'schema', 'start', 'fahrt', 'anfrage', 'zustand', 'kennwort',
    'untergrund', 'rueckfahrten_fahrt', 'rueckfahrten_stelle', 'strecke_m',
    'tor_grund')
ZUSTAENDE = ('bereit', 'prueft', 'faehrt_zurueck', 'haelt_an', 'fertig')
# Eine Anfrage laeuft (der Knoten hat das Ziel und noch kein Ergebnis).
LAUFENDE_ZUSTAENDE = ('prueft', 'faehrt_zurueck', 'haelt_an')
# Kennwoerter am Ende einer Anfrage.
KENNWORT_ERFOLG = 'zurueckgesetzt'
KENNWOERTER = (
    KENNWORT_ERFOLG, 'letzte_rueckfahrt', 'keine_spur', 'spur_zu_kurz',
    'spur_zu_alt', 'haltebereich_belegt', 'kein_laserhindernis',
    'ohne_fortschritt', 'versuche', 'abweichung', 'zeit', 'eingang_alt',
    'tor_gesperrt', 'kein_stillstand', 'keine_engstelle', 'mission_beendet',
    'belegt', 'abgebrochen',
    # Gebogenes Freikommen (Commit G5, ENTWURF_GEBOGEN.md 6): der eben
    # gefahrene Weg reicht nicht (zu viel gedreht oder zu kurz); Laser im Weg
    'weg_zu_kurz', 'weg_belegt')
UNTERGRUENDE = ('kein_weg', 'tor_gesperrt_vorher', 'kein_halt',
                'nichts_im_rand', 'wuerde_belegt',
                # Paket Annaeherung (KONZEPT 10.44): nicht an einer engen Tuer, oder dort
                # steht etwas, das nicht zur Karte gehoert
                'keine_enge_tuer')
# Hoechstens so viele Rueckfahrten zeigt ein Stand (Zaehler des Fahrtors:
# 4 je Fahrt, 2 je Stelle; Entscheidung 4.3).
RUECKFAHRTEN_JE_FAHRT = 4
RUECKFAHRTEN_JE_STELLE = 2
STAND_MAX_BYTES = 16 * 1024
# Der Stand kommt mit 2 Hz; aelter als vier Perioden gilt er als Schweigen.
STAND_ALTER_S = 2.0
# So lange nach einer gelungenen Rueckfahrt heisst es "Zurueckgesetzt",
# wie "Weg versperrt" (ROOM_BLOCKED_MESSAGE_S im mission_manager).
NACH_RUECKFAHRT_S = 8.0
# Ein Endstand, der bis so lange nach dem Ergebnis von Nav2 eintrifft,
# ersetzt den Text einmal (Reihenfolge der zwei Wege ist nicht bestimmt).
NACHMELDUNG_S = 1.0
# Ein Zuwachs der Recoveries wird erst so spaet als Warten gemeldet; kommt
# bis dahin eine Anfrage des Freikommens dazu, war es keines.
WARTEN_VERZUG_S = 0.3

# Waechter fuer haengendes Zuruecksetzen (Commit F5, Entwurf 3.7): Der
# BT-Knoten BackUp wartet ohne eigene Frist auf das Ergebnis einer
# angenommenen Aktion. Laenger als Zeitrahmen (time_allowance 18 s) plus
# Dienstfrist (server_timeout 2 s) des Baums darf eine Anfrage nicht laufen;
# ein Vertragstest prueft beide Werte gegen den Baum, sobald es ihn gibt
# (Commit F6). Der Zeitrahmen liegt ueber den Fristen des Knotens und des
# Fahrtors (Rueckfahrt hoechstens 0,036 m/s, Gegenpruefung F0; vorher 15 s).
BACKUP_ZEITRAHMEN_S = 18.0
BACKUP_DIENSTFRIST_S = 2.0
ANFRAGE_HOECHSTENS_S = BACKUP_ZEITRAHMEN_S + BACKUP_DIENSTFRIST_S
T_HAENGT_LAUFEND = 'Zurücksetzen antwortet nicht; Raumfahrt wird beendet.'
T_HAENGT_ENDE = 'Zurücksetzen antwortet nicht; Raumfahrt beendet. Amadeus steht.'

T_SETZT_ZURUECK = 'Engstelle: Amadeus setzt kurz zurück ({n}. Mal).'
T_ZURUECKGESETZT = 'Zurückgesetzt. Amadeus plant neu und versucht es noch einmal.'
T_ANTWORTET_NICHT = 'Zurücksetzen antwortet nicht. Amadeus steht.'
T_LETZTE = (
    'Engstelle nicht passiert: Amadeus hat {n}-mal zurückgesetzt und steht '
    'jetzt frei davor. Durchgang prüfen oder ein anderes Fahrziel wählen.')
T_KEINE_SPUR = (
    'Festgefahren. Zurücksetzen geht hier nicht: Amadeus hat keinen eben '
    'selbst gefahrenen Weg hinter sich ({grund}). Bitte frei stellen.')
T_SPUR_ZU_KURZ = (
    'Festgefahren. Zurücksetzen geht hier nicht: Hinter Amadeus liegt kein '
    'gerader, eben gefahrener Rückweg (er hat vor dem Halt gedreht oder kam '
    'im Bogen). Bitte frei stellen.')
T_WEG_ZU_KURZ = (
    'Festgefahren. Zurücksetzen geht hier nicht: Der eben gefahrene Weg reicht '
    'dafür nicht (Amadeus hat vor dem Halt zu viel gedreht, oder der Weg ist zu '
    'kurz). Bitte frei stellen.')
T_WEG_BELEGT = (
    'Festgefahren: Auf dem Weg zurück steht etwas, das vorher nicht da war '
    '(der Laser sieht es seitlich). Zurücksetzen ist so nicht freigegeben. '
    'Hindernis wegräumen oder Amadeus frei stellen.')
T_SPUR_ZU_ALT = (
    'Festgefahren. Zurücksetzen nicht freigegeben: Amadeus stand zu lange; '
    'der Weg hinter ihm gilt nicht mehr als eben befahren. Bitte frei stellen.')
T_HALTEBEREICH = (
    'Festgefahren: Etwas steht direkt vor Amadeus. Zurücksetzen ist so nicht '
    'freigegeben. Hindernis wegräumen oder Amadeus frei stellen.')
T_KEIN_LASERHINDERNIS = (
    'Kein Fortschritt, aber kein Hindernis in Laserhöhe zu sehen. '
    'Möglicherweise liegt etwas Niedriges im Weg. Nicht zurückgesetzt, bitte '
    'nachsehen.')
T_OHNE_FORTSCHRITT = (
    'Zurücksetzen abgebrochen: Amadeus kam rückwärts nicht voran. Steht etwas '
    'dahinter? Bitte nachsehen.')
T_VERSUCHE = (
    'Festgefahren: In dieser Fahrt ist das Zurücksetzen aufgebraucht '
    '({n}-mal). Bitte frei stellen.')
T_ABGEBROCHEN = 'Zurücksetzen abgebrochen ({grund}). Amadeus steht.'
T_KEIN_WEG = (
    'Kein Weg zum Raumziel gefunden. Hindernis wegräumen oder ein anderes '
    'Fahrziel wählen.')
T_TOR_VORHER = (
    'Fahrbefehle wurden vom Fahrtor nicht durchgelassen (eine '
    'Schutzbedingung war nicht erfüllt). Nicht zurückgesetzt.')
T_KEINE_ENGSTELLE = (
    'Amadeus kam nicht voran, steht aber an keiner Engstelle, die der Laser '
    'zeigt. Nicht zurückgesetzt.')
T_KEINE_ENGE_TUER = (
    'Amadeus kam nicht voran. Zurücksetzen darf er nur an einer engen Tür, in '
    'der nichts Neues steht. Nicht zurückgesetzt.')
T_DAVOR = 'Amadeus hat {n}-mal zurückgesetzt und steht frei. Danach: '
T_NICHT_VERFUEGBAR = 'Zurücksetzen nicht verfügbar (der Knoten meldet sich nicht). '
T_NICHT_ABGEWARTET = 'Zurücksetzen nicht verfügbar (der Baum wartete nicht darauf). '

# Gruende im Klartext (Kennwoerter des Knotens und Gruende des Fahrtors,
# cmd_vel_mission_gate.FREIKOMMEN_SPERRGRUENDE und Gruende der Spur).
GRUND_TEXT = {
    'abweichung': 'Amadeus wich von der eigenen Spur ab',
    'zeit': 'Zeit überschritten',
    'eingang_alt': 'Sensordaten oder Stand des Fahrtors veraltet',
    'kein_stillstand': 'Amadeus kam nicht zum Stehen',
    'tor_gesperrt': 'das Fahrtor sperrt',
    'not_aus': 'NOT-AUS',
    'kreisel': 'Kreisel nicht bereit',
    'tf': 'Lage im Kartenrahmen fehlt',
    'status_alt': 'Missionsstatus veraltet',
    'fahrt': 'keine laufende Raumfahrt',
    'lage': 'Lage nicht bestätigt',
    'stetigkeit': 'Lageprüfung unterbrochen',
    'laser': 'Laser veraltet oder unplausibel',
    'haltebereich_belegt': 'Haltebereich belegt',
    'nahbereich': 'Nahbereich nicht bereit',
    'odom_alt': 'Odometrie veraltet',
    'konflikt': 'der Regler befiehlt noch',
    'versuche_fahrt': 'vier Rückfahrten in dieser Fahrt',
    'versuche_stelle': 'zwei Rückfahrten an dieser Stelle',
    'keine_spur': 'seit dem Start keine Vorwärtsfahrt',
    'spur_zu_alt': 'Spur zu alt',
    'spur_zu_kurz': 'Spur zu kurz',
    'lage_ungueltig': 'Lage ungültig',
    'befehl_ungueltig': 'ungültiger Befehl',
    'weg': 'Weggrenze erreicht',
    'ohne_fortschritt': 'rückwärts kein Fortschritt',
    'odom_luecke': 'Odometrie lückenhaft',
    'rueckwaerts': 'ohne Befehl rückwärts bewegt',
    'fehler': 'Fehler im Fahrtor',
    'rueckfahrt': 'schon zurückgesetzt, seither nicht vorwärts gefahren',
    'zeit_rueckwaerts': 'Zeitfehler der Odometrie',
    # Anlauf-Sicherung des Fahrtors (KONZEPT 10.20 b, robot_navigation/
    # freikommen_gleichlauf.py): Gruende, mit denen das Tor eine Rueckfahrt
    # beendet oder gar nicht erst beginnt. Der Knoten meldet sie als
    # tor_gesperrt mit diesem Grund.
    'anlauf': 'die Räder liefen nicht gleichmäßig an',
    'gleichlauf': 'ein Rad folgte nicht mehr',
    'tempo': 'Amadeus war schneller als 0,05 m/s',
    'ecke': 'eine Ecke wich von der eben befahrenen Spur ab',
    'raeder_alt': 'Raddrehung fehlt oder ist veraltet',
    # Gebogenes Freikommen (Commit G5; Fahrtor FREIKOMMEN_GEBOGEN_GRUENDE,
    # docs/handkartierung/ENTWURF_GEBOGEN.md 4): der Knoten meldet sie als
    # tor_gesperrt mit diesem Grund, weg_belegt als eigenes Kennwort.
    'keine_anfrage': 'Rückfahrt ohne Anfrage',
    'weg_verfallen': 'Weg eingefroren, aber nicht befahren',
    'lage_neben_spur': 'Amadeus steht nicht mehr am Ende seiner Spur',
    'hand_oder_schlupf': 'Drehung laut Kreisel passt nicht zu den Rädern (Hand oder Schlupf)',
    'raeder_fehlen': 'Raddrehung fehlt',
    'umkehr': 'Amadeus fuhr auf dem Weg wieder vorwärts',
    'rampe': 'Befehl änderte sich zu schnell',
    'richtung': 'Befehl zeigte nicht zurück entlang des Wegs',
    'vorschau': 'Anhalteweg verließ den Weg',
    'rad_zu_schnell': 'ein Rad sollte schneller als 0,036 m/s laufen',
    'weg_belegt': 'auf dem Weg zurück steht etwas',
    # Eigener Grund des Knotens (gebogen): weder Weg noch Ablehnung binnen
    # TOR_ANTWORT_S (Befund der Gegenpruefung vom 15.12.2026: ohne Klartext).
    'keine_antwort': 'das Fahrtor antwortete nicht auf die Anfrage',
}


def grund_text(grund: Any) -> str:
    """Klartext zu einem Grund; Unbekanntes bleibt als Kennwort sichtbar."""
    if not isinstance(grund, str) or not grund:
        return 'ohne Grund'
    return GRUND_TEXT.get(grund, grund)


def _ganzzahl(value: Any, minimum: int, maximum: Optional[int] = None) -> bool:
    return (not isinstance(value, bool) and isinstance(value, int)
            and value >= minimum and (maximum is None or value <= maximum))


def status_lesen(text: Any) -> Optional[dict]:
    """Stand des Knotens (Schema freikommen.v1) oder None (fail-closed)."""
    if not isinstance(text, str) or len(text.encode('utf-8')) > STAND_MAX_BYTES:
        return None
    try:
        stand = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(stand, dict) or stand.get('schema') != STAND_SCHEMA:
        return None
    start = stand.get('start')
    if not isinstance(start, str) or not start or len(start) > 64:
        return None
    if not (_ganzzahl(stand.get('fahrt'), 0) and _ganzzahl(stand.get('anfrage'), 0)):
        return None
    if stand.get('zustand') not in ZUSTAENDE:
        return None
    kennwort = stand.get('kennwort', '')
    untergrund = stand.get('untergrund', '')
    tor_grund = stand.get('tor_grund', '')
    if not all(isinstance(v, str) and len(v) <= 64
               for v in (kennwort, untergrund, tor_grund)):
        return None
    if kennwort and kennwort not in KENNWOERTER:
        return None
    if untergrund and untergrund not in UNTERGRUENDE:
        return None
    if not (_ganzzahl(stand.get('rueckfahrten_fahrt'), 0, RUECKFAHRTEN_JE_FAHRT)
            and _ganzzahl(stand.get('rueckfahrten_stelle'), 0,
                          RUECKFAHRTEN_JE_STELLE)):
        return None
    strecke = stand.get('strecke_m')
    if (isinstance(strecke, bool) or not isinstance(strecke, (int, float))
            or not math.isfinite(strecke) or strecke < 0.0):
        return None
    return {
        'schema': STAND_SCHEMA, 'start': start, 'fahrt': stand['fahrt'],
        'anfrage': stand['anfrage'], 'zustand': stand['zustand'],
        'kennwort': kennwort, 'untergrund': untergrund,
        'rueckfahrten_fahrt': stand['rueckfahrten_fahrt'],
        'rueckfahrten_stelle': stand['rueckfahrten_stelle'],
        'strecke_m': float(strecke), 'tor_grund': tor_grund,
    }


def schluessel(stand: Optional[dict]) -> Optional[Tuple[str, int, str, str]]:
    """Kennung eines Stands: Prozess, Anfrage, Zustand, Kennwort."""
    if stand is None:
        return None
    return (stand['start'], stand['anfrage'], stand['zustand'], stand['kennwort'])


def beendet(stand: Optional[dict]) -> bool:
    """Endstand einer Anfrage (nicht laufend, mit Kennwort)."""
    return (stand is not None and stand['zustand'] not in LAUFENDE_ZUSTAENDE
            and bool(stand['kennwort']) and stand['anfrage'] > 0)


class Zuordnung:
    """Bindet Staende an die laufende Fahrt (Entwurf 3.6).

    Bei Annahme des Ziels wird der zuletzt gesehene Stand zum Grundstand
    (``start``, ``anfrage``). Zur Fahrt gehoert nur ein Stand mit anderem
    ``start`` oder hoeherer ``anfrage``; ein alter Endstand der vorigen Fahrt
    erzeugt nie eine Meldung. Ohne Grundstand (kein Stand vor der Fahrt)
    gehoert nur, was waehrend der Fahrt laufend gesehen wurde, und dessen
    Endstand.
    """

    def __init__(self):
        self._aktiv = False
        self._grund: Optional[Tuple[str, int]] = None
        self._gesehen = set()
        self._anfragen = set()

    @property
    def aktiv(self) -> bool:
        return self._aktiv

    def fahrt_beginnt(self, letzter_stand: Optional[dict]) -> None:
        self._aktiv = True
        self._grund = (None if letzter_stand is None
                       else (letzter_stand['start'], letzter_stand['anfrage']))
        self._gesehen = set()
        self._anfragen = set()

    def gehoert(self, stand: Optional[dict]) -> bool:
        if not self._aktiv or stand is None:
            return False
        kennung = (stand['start'], stand['anfrage'])
        if self._grund is None:
            return (stand['zustand'] in LAUFENDE_ZUSTAENDE
                    or kennung in self._gesehen)
        start, anfrage = self._grund
        return stand['start'] != start or stand['anfrage'] > anfrage

    def notieren(self, stand: Optional[dict]) -> bool:
        """Stand ansehen; True, wenn er zur Fahrt gehoert (Anfragen zaehlen)."""
        if not self.gehoert(stand):
            return False
        kennung = (stand['start'], stand['anfrage'])
        self._gesehen.add(kennung)
        if stand['anfrage'] > 0:
            self._anfragen.add(kennung)
        return True

    @property
    def anfragen(self) -> int:
        """Anfragen des Freikommens in dieser Fahrt."""
        return len(self._anfragen)


def haengt(stand: Optional[dict], stand_alter_s: Optional[float],
           laeuft_seit_s: Optional[float]) -> Optional[str]:
    """Grund, aus dem eine laufende Anfrage als haengend gilt, oder None.

    Nur eine laufende Anfrage (prueft, faehrt_zurueck, haelt_an): Der Knoten
    schweigt laenger als ``STAND_ALTER_S`` oder dieselbe Anfrage laeuft
    laenger als ``ANFRAGE_HOECHSTENS_S``.
    """
    if stand is None or stand['zustand'] not in LAUFENDE_ZUSTAENDE:
        return None
    if stand_alter_s is not None and stand_alter_s > STAND_ALTER_S:
        return 'schweigt'
    if laeuft_seit_s is not None and laeuft_seit_s > ANFRAGE_HOECHSTENS_S:
        return 'zu_lange'
    return None


def warten_gezaehlt(recoveries: int, anfragen: int) -> int:
    """Nav2 zaehlt Warten und Zuruecksetzen gemeinsam; Warten ist der Rest."""
    return max(0, int(recoveries) - int(anfragen))


def laufend(stand: Optional[dict], stand_alter_s: Optional[float],
            ende_seit_s: Optional[float] = None) -> Optional[str]:
    """Text waehrend der Fahrt oder None (dann bleibt der heutige Text).

    ``stand``: juengster Stand dieser Fahrt; ``stand_alter_s``: Alter der
    letzten Nachricht; ``ende_seit_s``: seit wann der Endstand
    ``zurueckgesetzt`` vorliegt.
    """
    if stand is None or stand_alter_s is None:
        return None
    if stand['zustand'] in LAUFENDE_ZUSTAENDE:
        if stand_alter_s > STAND_ALTER_S:
            return T_ANTWORTET_NICHT
        if stand['zustand'] in ('faehrt_zurueck', 'haelt_an'):
            return T_SETZT_ZURUECK.format(n=max(1, stand['rueckfahrten_fahrt']))
        return None
    if (stand['kennwort'] == KENNWORT_ERFOLG and ende_seit_s is not None
            and 0.0 <= ende_seit_s <= NACH_RUECKFAHRT_S):
        return T_ZURUECKGESETZT
    return None


def _keine_engstelle_text(stand: dict, warten: int, action_status: Any,
                          heutiger_text: str) -> str:
    untergrund = stand['untergrund']
    if untergrund == 'kein_weg':
        return heutiger_text if warten > 0 else T_KEIN_WEG
    if untergrund == 'tor_gesperrt_vorher':
        return T_TOR_VORHER
    if untergrund == 'keine_enge_tuer':
        return T_KEINE_ENGE_TUER
    return T_KEINE_ENGSTELLE


def endtext(stand: Optional[dict], stand_alter_s: Optional[float], warten: int,
            action_status: Any, heutiger_text: str, *,
            gehoert: bool = True, unlesbar: bool = False) -> str:
    """Endtext einer gescheiterten Raumfahrt (Nav2 ABORTED), ohne NOT-AUS und
    ohne Abbruch wegen der Lage (die gehen vor).

    ``heutiger_text``: der Text ohne Schalter (mit Warten nach
    ``warten_gezaehlt``). ``gehoert``: der Stand gehoert zu dieser Fahrt.
    ``unlesbar``: die letzte Nachricht war kein Stand (fremdes Schema).
    """
    if unlesbar:
        return heutiger_text
    if stand is None or stand_alter_s is None or stand_alter_s > STAND_ALTER_S:
        return T_NICHT_VERFUEGBAR + heutiger_text
    if not gehoert:
        # Der Knoten lebt, wurde in dieser Fahrt aber nicht gefragt.
        return heutiger_text
    if stand['zustand'] in LAUFENDE_ZUSTAENDE:
        # Ergebnis vor dem Endstand: der Endstand ersetzt den Text (1 s).
        return heutiger_text
    kennwort = stand['kennwort']
    n = stand['rueckfahrten_fahrt']
    if kennwort == 'letzte_rueckfahrt':
        return T_LETZTE.format(n=max(1, n))
    if kennwort == 'versuche':
        return T_VERSUCHE.format(n=n)
    if kennwort in ('keine_engstelle', KENNWORT_ERFOLG):
        # Nach mindestens einer Rueckfahrt dieser Fahrt steht Amadeus frei
        # (kein neuer Halt an einer Engstelle): das sagt der Text zuerst.
        text = (_keine_engstelle_text(stand, warten, action_status, heutiger_text)
                if kennwort == 'keine_engstelle' else heutiger_text)
        return (T_DAVOR.format(n=n) + text) if n > 0 else text
    if kennwort == 'keine_spur':
        return T_KEINE_SPUR.format(grund=grund_text(stand['tor_grund']))
    if kennwort == 'spur_zu_kurz':
        return T_SPUR_ZU_KURZ
    if kennwort == 'spur_zu_alt':
        return T_SPUR_ZU_ALT
    if kennwort == 'weg_zu_kurz':
        return T_WEG_ZU_KURZ
    if kennwort == 'weg_belegt':
        return T_WEG_BELEGT
    if kennwort == 'haltebereich_belegt':
        return T_HALTEBEREICH
    if kennwort == 'kein_laserhindernis':
        return T_KEIN_LASERHINDERNIS
    if kennwort == 'ohne_fortschritt':
        return T_OHNE_FORTSCHRITT
    if kennwort in ('abweichung', 'zeit', 'eingang_alt', 'kein_stillstand'):
        return T_ABGEBROCHEN.format(grund=grund_text(kennwort))
    if kennwort == 'tor_gesperrt':
        return T_ABGEBROCHEN.format(
            grund=f"{grund_text('tor_gesperrt')}: {grund_text(stand['tor_grund'])}")
    if kennwort in ('mission_beendet', 'belegt'):
        return T_NICHT_ABGEWARTET + heutiger_text
    # abgebrochen oder unbekannt: heutiger Text
    return heutiger_text

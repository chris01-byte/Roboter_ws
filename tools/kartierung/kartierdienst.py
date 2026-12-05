#!/usr/bin/env python3
"""Kartierdienst: Knopf „Wohnung kartografieren“ in der App (Handkartierung).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Abschnitt 6 Punkt 4). Läuft im App-Betrieb (app_betrieb.launch.py) neben der
Verbindung zur App, dem Kartenspeicher und dem Raumspeicher.

Was er tut, auf Befehl der App über ``/kartierdienst/command_json``:
- ``starten`` (nur mit ``steht_still: true``): die Kartiersitzung über
  ``start_kartiersitzung.sh --dauerteil`` starten (dieselben Prüfungen wie von
  Hand); danach regelmäßig ``kartiersitzung.py --zustand`` und der App melden,
  ob sie fahren kann (Kreisel bereit, Fernbedienung einzige Quelle usw.);
- ``fertig``: die Karte speichern (Name „wohnung“, wie die App), die Sitzung
  mit genau einem SIGINT beenden, prüfen, dass nichts übrig ist, und die
  gespeicherte Fassung über ``start_karte_ansehen.sh --dauerteil``
  bereitstellen; dann benennt man in der App die Räume;
- ``abbrechen``: die Sitzung ohne Speichern beenden;
- ``karte_schliessen``: „Karte ansehen“ beenden;
- ``status``: den Zustand erneut melden.
Zustand und Antworten auf ``/kartierdienst/status_json`` (gelatcht).

Grenzen (KONZEPT Abschnitt 6, LAB-1 §5, MASTERPLAN §11):
- reiner Prozessstarter; er veröffentlicht nie Fahrbefehle und hat keinen
  Zugriff auf Nav2; er ist kein Aufseher über eine Fahrt; „Abbrechen“ ist
  kein Sicherheitshalt;
- ob mit Antrieb gestartet wird, bestimmt nicht die App, sondern wer den
  App-Betrieb startet (Parameter ``antrieb_erlaubt``, Vorgabe false); dafür
  gilt die festgehaltene Freigabe aus dem Auftrag;
- nach einem Neustart startet er nie von selbst eine Sitzung; läuft beim
  Start schon etwas, meldet er einen Fehler und startet nichts;
- genau ein laufender Start (Sitzung oder Karte) zur Zeit; Beenden immer mit
  genau einem SIGINT an den eigenen Kindprozess, nie an eine Prozessgruppe;
- beim eigenen Ende beendet er seinen Start ebenso.

Protokolle unter ``~/.local/share/amadeus/kartierdienst/<Zeit>/``.

Nur lesen (z. B. im Auftrag): ``python3 kartierdienst.py --beobachten SEKUNDEN``
gibt jeden Zustandswechsel und jede Antwort mit Uhrzeit aus.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import queue
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from typing import Callable, Optional

HIER = Path(__file__).resolve().parent
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))

import karte_ansehen_pruefen as pruefen  # noqa: E402

BEFEHLE = '/kartierdienst/command_json'
STATUS = '/kartierdienst/status_json'
NAME = 'wohnung'                       # wie „Karte für Räume speichern“ in der App
ERSTE_PRUEFUNG_S = 20.0                # der Kreisel braucht etwa 25–30 s
PRUEFEN_BEIM_START_S = 8.0
PRUEFEN_BEIM_KARTIEREN_S = 30.0
STARTET_HOECHSTENS_S = 180.0
START_WARTEN_S = 60.0                  # Vorprüfung, Netzprüfung, dann exec
BEENDEN_WARTEN_S = 30.0
WIEDERHOLEN_S = 2.0                    # Status mindestens so oft (die App sperrt nach 6 s)
ANFRAGE = re.compile(r'^[A-Za-z0-9_-]{1,80}$')
HOECHSTENS_ZEICHEN = 4096


class Fehler(Exception):
    """Ein Schritt scheiterte; ``kind``: ein eigener Start, der trotzdem noch läuft."""

    def __init__(self, text: str, kind: Optional['Kind'] = None):
        super().__init__(text)
        self.kind = kind


@dataclass
class Kind:
    """Ein eigener Start (Sitzung oder Karte ansehen)."""
    art: str
    prozess: subprocess.Popen
    ordner: Path
    start_text: Path
    # Genau ein SIGINT je Start: einmal gesendet, nie wieder
    signal_gesendet: bool = False

    @property
    def pid(self) -> int:
        return self.prozess.pid


def _letzte_zeilen(pfad: Path, anzahl: int = 6) -> list[str]:
    try:
        zeilen = [z.strip() for z in pfad.read_text(errors='replace').splitlines() if z.strip()]
    except OSError:
        return []
    return [z.replace(str(Path.home()), '~') for z in zeilen[-anzahl:]]


class EchteWerkzeuge:
    """Startet und beendet über die vorhandenen Skripte (wie von Hand)."""

    def __init__(self, wurzel: Path, sitzung_befehl: str = '', karte_befehl: str = '',
                 python: str = sys.executable):
        self.wurzel = wurzel
        self.python = python
        # Nur für die Probe ohne Roboter: andere Befehle statt der Skripte
        self.sitzung_befehl = shlex.split(sitzung_befehl) if sitzung_befehl else None
        self.karte_befehl = shlex.split(karte_befehl) if karte_befehl else None

    def _ordner(self) -> Path:
        ordner = self.wurzel / datetime.now().strftime('%Y%m%dT%H%M%S')
        ordner.mkdir(parents=True, exist_ok=True)
        return ordner

    def _starte(self, art: str, befehl: list[str], ordner: Path) -> Kind:
        start_text = ordner / f'{art}_start.txt'
        with start_text.open('w') as ausgabe:
            prozess = subprocess.Popen(befehl, stdin=subprocess.DEVNULL, stdout=ausgabe,
                                       stderr=subprocess.STDOUT, start_new_session=True)
        kind = Kind(art, prozess, ordner, start_text)
        # Das Skript prüft erst und meldet dann „PID … (ros2 launch)“, bevor es
        # sich durch ros2 launch ersetzt.
        ende = time.monotonic() + START_WARTEN_S
        while time.monotonic() < ende:
            if prozess.poll() is not None:
                raise Fehler(f'Start abgebrochen (Rückgabe {prozess.returncode}): '
                             + ' | '.join(_letzte_zeilen(start_text)))
            try:
                if re.search(r'^PID \d+ ', start_text.read_text(errors='replace'), re.M):
                    return kind
            except OSError:
                pass
            time.sleep(0.2)
        ok, text = self.beenden(kind)
        zeilen = ' | '.join(_letzte_zeilen(start_text))
        if not ok:
            # läuft noch: dem Dienst übergeben, damit er ihn kennt und meldet
            raise Fehler(f'Start meldete sich nicht innerhalb von {START_WARTEN_S:.0f} s; '
                         f'{text}. {zeilen}', kind)
        raise Fehler(f'Start meldete sich nicht innerhalb von {START_WARTEN_S:.0f} s; '
                     f'beendet. {zeilen}')

    def starte_sitzung(self, antrieb: bool) -> Kind:
        ordner = self._ordner()
        modus = '--mit-antrieb' if antrieb else '--ohne-antrieb'
        befehl = (self.sitzung_befehl + [modus, str(ordner / 'sitzung.log')]
                  if self.sitzung_befehl else
                  ['bash', str(HIER / 'start_kartiersitzung.sh'), modus, '--steht-still',
                   '--dauerteil', str(ordner / 'sitzung.log')])
        return self._starte('sitzung', befehl, ordner)

    def starte_karte(self, auswahl: str, ordner: Optional[Path] = None) -> Kind:
        ordner = ordner or self._ordner()
        befehl = (self.karte_befehl + [auswahl, str(ordner / 'karte.log')]
                  if self.karte_befehl else
                  ['bash', str(HIER / 'start_karte_ansehen.sh'), '--dauerteil', auswahl,
                   str(ordner / 'karte.log')])
        return self._starte('karte', befehl, ordner)

    def lebt(self, kind: Kind) -> bool:
        return kind.prozess.poll() is None

    def beenden(self, kind: Kind) -> tuple[bool, str]:
        """Genau ein SIGINT an den eigenen Kindprozess, dann warten."""
        if kind.prozess.poll() is None:
            # Solange wir den Prozess nicht abgeholt haben, gehört die PID ihm.
            if not kind.signal_gesendet:
                kind.signal_gesendet = True
                kind.prozess.send_signal(signal.SIGINT)
            try:
                kind.prozess.wait(timeout=BEENDEN_WARTEN_S)
            except subprocess.TimeoutExpired:
                return False, (f'{kind.art} (PID {kind.pid}) reagiert nicht auf SIGINT; kein '
                               'weiteres Signal gesendet – bitte am Jetson prüfen')
        return True, f'{kind.art} beendet (Rückgabe {kind.prozess.returncode})'

    def _werkzeug(self, argumente: list[str], sekunden: float = 60.0) -> tuple[int, list[str]]:
        try:
            lauf = subprocess.run([self.python, str(HIER / 'kartiersitzung.py'), *argumente],
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  timeout=sekunden)
        except subprocess.TimeoutExpired:
            return 99, [f'kartiersitzung.py {argumente[0]}: keine Antwort in {sekunden:.0f} s']
        zeilen = lauf.stdout.strip().splitlines()
        if not zeilen:
            zeilen = [z for z in lauf.stderr.splitlines() if not z.startswith('[WARN]')][-3:]
        return lauf.returncode, zeilen

    def zustand(self, antrieb: bool) -> tuple[bool, list[str]]:
        code, zeilen = self._werkzeug(['--zustand', '--mit-antrieb' if antrieb else
                                       '--ohne-antrieb', '--sekunden', '3'])
        return code == 0, zeilen

    def speichern(self) -> tuple[Optional[str], list[str]]:
        """Wie die App speichern; nur gültig, wenn genau die gezeigte Karte gespeichert ist.

        Der Kartenspeicher läuft im App-Betrieb durch und hält bis zur ersten Karte
        der neuen Sitzung noch die vorige; und fährt Amadeus beim Speichern, ändert
        sich die Karte. In beiden Fällen ist die Fassung nicht die gezeigte.
        """
        code, zeilen = self._werkzeug(['--speichern', '--name', NAME])
        treffer = next((z.split(' ', 1)[1] for z in zeilen if z.startswith('GESPEICHERT ')),
                       None)
        if code != 0 or treffer is None:
            return None, zeilen
        if not any('die Karte, die gerade gezeigt wird' in z for z in zeilen):
            return None, zeilen + [f'Gespeichert als {treffer}, aber das ist nicht die '
                                   'gezeigte Karte (Amadeus bewegt?). Anhalten, dann nochmals '
                                   '„Fertig“.']
        return treffer, zeilen

    def uebrig(self) -> list[str]:
        return pruefen.laufende(erlaubt=pruefen.DAUERTEIL)


@dataclass
class Dienst:
    """Der Ablauf, ohne ROS (getestet mit gespielten Werkzeugen)."""
    werkzeuge: object
    antrieb_erlaubt: bool
    uhr: Callable[[], float] = time.monotonic
    zustand: str = 'bereit'
    kind: Optional[Kind] = None
    fassung: Optional[str] = None
    pruefung: list = field(default_factory=list)
    bereit_zum_fahren: bool = False
    fehler: Optional[str] = None
    antwort: Optional[dict] = None
    naechste_pruefung: float = 0.0
    seit: float = 0.0
    antworten: OrderedDict = field(default_factory=OrderedDict)
    # wird bei jedem Zustandswechsel aufgerufen (Meldung an die App, auch mitten
    # in einem längeren Schritt wie dem Start)
    melder: Optional[Callable[[], None]] = None

    def __post_init__(self):
        self.seit = self.uhr()
        uebrig = self.werkzeuge.uebrig()
        if uebrig:
            self._fehler('Beim Start des Kartierdienstes läuft schon etwas; nichts gestartet: '
                         + '; '.join(uebrig))

    # --- Zustand -----------------------------------------------------------
    def _setze(self, zustand: str):
        self.zustand = zustand
        self.seit = self.uhr()
        if self.melder is not None:
            self.melder()

    def _fehler(self, text: str):
        self.fehler = text
        self.bereit_zum_fahren = False
        self._setze('fehler')

    def interner_fehler(self, text: str):
        """Unerwarteter Fehler im Arbeitsfaden: melden statt verstummen.

        Ein laufender Start bleibt laufen (kein Signal von hier); die Knöpfe
        sind dann gesperrt, bis er von selbst endet oder der App-Betrieb mit
        genau einem SIGINT beendet wird (dabei beendet der Kartierdienst ihn).
        """
        self._fehler(text)

    def erlaubt(self) -> list[str]:
        sitzung_laeuft = self.kind is not None and self.kind.art == 'sitzung'
        if self.zustand in ('bereit', 'fehler', 'karte'):
            liste = [] if sitzung_laeuft else ['starten']
            if self.zustand == 'karte':
                liste.append('karte_schliessen')
            if self.zustand == 'fehler' and self.kind is not None:
                # Ein Start reagierte nicht auf SIGINT: kein zweites Signal von
                # hier; erst wenn er von selbst endet, geht es weiter.
                return []
            return liste
        if self.zustand == 'startet':
            return ['abbrechen']
        if self.zustand == 'kartiert':
            return ['fertig', 'abbrechen']
        return []

    def text(self) -> str:
        if self.zustand == 'bereit':
            return 'Bereit. „Wohnung kartografieren“ startet die Kartierung.'
        if self.zustand == 'startet':
            grund = next((z for z in reversed(self.pruefung) if z.startswith('NICHT BEREIT')), '')
            marke = 'Bereit zum Fahren' if self.antrieb_erlaubt else 'Bereit (ohne Antrieb)'
            return (f'Kartierung startet – Amadeus nicht bewegen, bis „{marke}“ erscheint.'
                    + (f' ({grund})' if grund else ''))
        if self.zustand == 'kartiert':
            if not self.bereit_zum_fahren:
                grund = next((z for z in reversed(self.pruefung)
                              if z.startswith('NICHT BEREIT')), 'Prüfung fehlgeschlagen')
                return f'Achtung: {grund}. Anhalten und prüfen.'
            if self.antrieb_erlaubt:
                return ('Bereit zum Fahren: Fahre mit dem DualShock langsam durch alle Räume. '
                        'Danach „Fertig“.')
            return 'Bereit (ohne Antrieb – Amadeus fährt nicht). Danach „Fertig“.'
        if self.zustand == 'speichert':
            return 'Karte wird gespeichert …'
        if self.zustand == 'beendet':
            return 'Kartierung wird beendet …'
        if self.zustand == 'stellt_bereit':
            return 'Karte wird bereitgestellt …'
        if self.zustand == 'karte':
            return f'Karte gespeichert ({self.fassung}). Jetzt die Räume benennen.'
        return f'Fehler: {self.fehler}'

    def status(self) -> dict:
        return {
            'version': 1, 'zustand': self.zustand, 'text': self.text(),
            'antrieb': self.antrieb_erlaubt, 'bereit_zum_fahren': self.bereit_zum_fahren,
            'erlaubt': self.erlaubt(), 'pruefung': self.pruefung[-14:],
            'fassung': self.fassung, 'fehler': self.fehler, 'antwort': self.antwort,
            'laeuft': (None if self.kind is None
                       else {'art': self.kind.art, 'pid': self.kind.pid}),
            'zeit': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        }

    # --- Befehle -----------------------------------------------------------
    def befehl(self, daten) -> dict:
        """Einen Befehl der App ausführen; gibt die Antwort zurück (auch im Status)."""
        if not isinstance(daten, dict):
            return self._antworte(None, False, 'Befehl ist kein JSON-Objekt.')
        anfrage = daten.get('request_id')
        if not isinstance(anfrage, str) or not ANFRAGE.match(anfrage):
            return self._antworte(None, False, 'request_id fehlt oder ist ungültig.')
        if anfrage in self.antworten:          # Wiederholung: dieselbe Antwort, nichts doppelt
            self.antwort = self.antworten[anfrage]
            return self.antwort
        befehl = daten.get('command')
        if befehl == 'status':
            return self._antworte(anfrage, True, 'Zustand gemeldet.')
        if befehl not in ('starten', 'fertig', 'abbrechen', 'karte_schliessen'):
            return self._antworte(anfrage, False, f'Unbekannter Befehl: {befehl!r}.')
        if befehl not in self.erlaubt():
            return self._antworte(anfrage, False, f'„{befehl}“ geht im Zustand '
                                  f'„{self.zustand}“ nicht.')
        if befehl == 'starten':
            if daten.get('steht_still') is not True:
                return self._antworte(anfrage, False, 'Bitte bestätigen, dass Amadeus stillsteht '
                                      'und während des Starts nicht bewegt wird.')
            return self._antworte(anfrage, *self._starten())
        if befehl == 'fertig':
            return self._antworte(anfrage, *self._fertig())
        if befehl == 'abbrechen':
            return self._antworte(anfrage, *self._beenden_zu('bereit'))
        return self._antworte(anfrage, *self._beenden_zu('bereit'))

    def _antworte(self, anfrage, ok: bool, text: str) -> dict:
        self.antwort = {'request_id': anfrage, 'ok': ok, 'message': text}
        if anfrage:
            self.antworten[anfrage] = self.antwort
            while len(self.antworten) > 64:
                self.antworten.popitem(last=False)
        return self.antwort

    def _beenden_zu(self, ziel: str) -> tuple[bool, str]:
        if self.kind is not None:
            self._setze('beendet')
            ok, text = self.werkzeuge.beenden(self.kind)
            self.kind.signal_gesendet = True
            if not ok:
                self._fehler(text)
                return False, text
            self.kind = None
        uebrig = self.werkzeuge.uebrig()
        if uebrig:
            self._fehler('Nach dem Beenden läuft noch: ' + '; '.join(uebrig))
            return False, self.fehler
        self.fehler = None
        self.bereit_zum_fahren = False
        if ziel == 'bereit':
            self.fassung = None
        self._setze(ziel)
        return True, 'Beendet.'

    def _starten(self) -> tuple[bool, str]:
        if self.kind is not None:              # Karte ansehen läuft: erst schließen
            ok, text = self._beenden_zu('bereit')
            if not ok:
                return ok, text
        uebrig = self.werkzeuge.uebrig()
        if uebrig:
            self._fehler('Es läuft schon etwas; nichts gestartet: ' + '; '.join(uebrig))
            return False, self.fehler
        self.fehler, self.fassung, self.pruefung = None, None, []
        self.bereit_zum_fahren = False
        self._setze('startet')
        try:
            self.kind = self.werkzeuge.starte_sitzung(self.antrieb_erlaubt)
        except Fehler as fehler:
            self.kind = fehler.kind            # läuft er trotzdem noch, kennt ihn der Dienst
            self._fehler(str(fehler))
            return False, self.fehler
        self.naechste_pruefung = self.uhr() + ERSTE_PRUEFUNG_S
        return True, 'Kartierung gestartet' + (' (mit Antrieb).' if self.antrieb_erlaubt
                                               else ' (ohne Antrieb).')

    def _fertig(self) -> tuple[bool, str]:
        vorher = self.zustand
        self._setze('speichert')
        auswahl, zeilen = self.werkzeuge.speichern()
        if auswahl is None:
            self._setze(vorher)                # Sitzung läuft weiter; erneut versuchen
            return False, 'Speichern fehlgeschlagen: ' + ' | '.join(zeilen[-3:])
        self.fassung = auswahl
        ordner = self.kind.ordner
        ok, text = self._beenden_zu('stellt_bereit')
        if not ok:
            return False, f'Gespeichert als {auswahl}, aber: {text}'
        return self._bereitstellen(auswahl, ordner)

    def _bereitstellen(self, auswahl: str, ordner: Optional[Path] = None) -> tuple[bool, str]:
        self._setze('stellt_bereit')
        try:
            self.kind = self.werkzeuge.starte_karte(auswahl, ordner)
        except Fehler as fehler:
            self.kind = fehler.kind
            self._fehler(f'Gespeichert als {auswahl}, Bereitstellen fehlgeschlagen: {fehler}')
            return False, self.fehler
        self._setze('karte')
        return True, f'Gespeichert als {auswahl}; Karte bereitgestellt.'

    # --- Takt --------------------------------------------------------------
    def takt(self) -> bool:
        """Regelmäßig aufrufen; True, wenn sich etwas geändert hat."""
        if self.kind is None:
            return False
        if not self.werkzeuge.lebt(self.kind):
            art, code = self.kind.art, self.kind.prozess.returncode
            gewollt = self.kind.signal_gesendet
            hinweis = ' | '.join(_letzte_zeilen(self.kind.ordner / f'{art}.log', 3))
            self.kind = None
            uebrig = self.werkzeuge.uebrig()
            if gewollt and not uebrig:
                # Er sollte enden (SIGINT gesendet), brauchte nur länger als
                # BEENDEN_WARTEN_S. War es die Sitzung nach „Fertig“, die
                # gespeicherte Fassung jetzt bereitstellen.
                self.fehler, self.bereit_zum_fahren = None, False
                if art == 'sitzung' and self.fassung:
                    self._bereitstellen(self.fassung)
                else:
                    self.fassung = None
                    self._setze('bereit')
                return True
            self._fehler(f'{"Kartiersitzung" if art == "sitzung" else "Karte ansehen"} '
                         f'unerwartet beendet (Rückgabe {code})'
                         + (f'; läuft noch: {"; ".join(uebrig)}' if uebrig else '')
                         + (f'; Protokoll: {hinweis}' if hinweis else ''))
            return True
        if self.zustand not in ('startet', 'kartiert') or self.uhr() < self.naechste_pruefung:
            return False
        bereit, zeilen = self.werkzeuge.zustand(self.antrieb_erlaubt)
        self.pruefung, self.bereit_zum_fahren = zeilen, bereit
        if self.zustand == 'startet' and bereit:
            self._setze('kartiert')
        elif self.zustand == 'startet' and self.uhr() - self.seit > STARTET_HOECHSTENS_S:
            self.pruefung = zeilen + [f'Nach {STARTET_HOECHSTENS_S:.0f} s noch nicht bereit; '
                                      '„Abbrechen“ oder am Jetson prüfen.']
        self.naechste_pruefung = self.uhr() + (PRUEFEN_BEIM_KARTIEREN_S
                                               if self.zustand == 'kartiert'
                                               else PRUEFEN_BEIM_START_S)
        return True

    def herunterfahren(self) -> Optional[str]:
        if self.kind is not None and self.werkzeuge.lebt(self.kind):
            if self.kind.signal_gesendet:
                return (f'{self.kind.art} (PID {self.kind.pid}) läuft noch; SIGINT schon '
                        'gesendet, kein weiteres Signal – bitte am Jetson prüfen')
            ok, text = self.werkzeuge.beenden(self.kind)
            self.kind.signal_gesendet = True
            self.kind = None
            return text
        return None


# ---------------------------------------------------------------------------
#  ROS-Knoten
# ---------------------------------------------------------------------------

def beobachten(sekunden: float) -> int:
    """Nur lesen: jeden Zustandswechsel und jede Antwort mit Uhrzeit ausgeben."""
    import uuid

    import rclpy
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    from std_msgs.msg import String

    rclpy.init(args=[])
    knoten = rclpy.create_node(f'kartierdienst_beobachter_{uuid.uuid4().hex[:6]}')
    letzt = {'zustand': None, 'antwort': None, 'bereit': None}

    def status(nachricht):
        try:
            d = json.loads(nachricht.data)
        except (ValueError, RecursionError):
            return
        if not isinstance(d, dict):
            return
        zeit = datetime.now().strftime('%H:%M:%S')
        merkmal = (d.get('zustand'), d.get('bereit_zum_fahren'), d.get('text'))
        if merkmal != (letzt['zustand'], letzt['bereit'], letzt.get('text')):
            letzt['zustand'], letzt['bereit'], letzt['text'] = merkmal
            pruefung = [z for z in d.get('pruefung') or [] if z.startswith(('BEREIT', 'NICHT'))]
            print(f'{zeit}  {d.get("zustand"):13} Antrieb {d.get("antrieb")}  erlaubt '
                  f'{d.get("erlaubt")}  {d.get("text")}'
                  + (f'  [{pruefung[-1]}]' if pruefung else ''), flush=True)
        antwort = d.get('antwort')
        if antwort and antwort != letzt['antwort']:
            letzt['antwort'] = antwort
            print(f'{zeit}  Antwort {antwort.get("request_id")}: '
                  f'{"ok" if antwort.get("ok") else "abgelehnt"} – {antwort.get("message")}',
                  flush=True)

    knoten.create_subscription(String, STATUS, status, QoSProfile(
        depth=10, reliability=ReliabilityPolicy.RELIABLE,
        durability=DurabilityPolicy.TRANSIENT_LOCAL))
    ende = time.monotonic() + sekunden
    try:
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == '--beobachten':
        return beobachten(float(argv[1]))
    import rclpy
    from rclpy.executors import ExternalShutdownException
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    from std_msgs.msg import String

    rclpy.init(args=[sys.argv[0], *argv])
    knoten = rclpy.create_node('kartierdienst')
    antrieb = bool(knoten.declare_parameter('antrieb_erlaubt', False).value)
    # Nur für die Probe ohne Roboter (kartierdienst_probe.py): andere Startbefehle
    sitzung_befehl = str(knoten.declare_parameter('probe_sitzung_befehl', '').value)
    karte_befehl = str(knoten.declare_parameter('probe_karte_befehl', '').value)
    wurzel = Path.home() / '.local/share/amadeus/kartierdienst'
    werkzeuge = EchteWerkzeuge(wurzel, sitzung_befehl, karte_befehl)
    fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                      durability=DurabilityPolicy.TRANSIENT_LOCAL)
    status = knoten.create_publisher(String, STATUS, fest)
    auftraege: queue.Queue = queue.Queue(maxsize=16)
    halt = threading.Event()
    # Nur der Arbeitsfaden ändert den Dienst; die Sperre trennt ihn vom Ende.
    sperre = threading.Lock()
    dienst = Dienst(werkzeuge, antrieb)

    # Zuletzt gemeldeter Stand; ein Takt im ROS-Faden wiederholt ihn, solange
    # der Arbeitsfaden in einem langen Schritt steckt (Start bis 60 s, „Fertig“
    # bis etwa 150 s), damit die App ihn nicht für verstummt hält. Stirbt der
    # Arbeitsfaden, verstummt auch die Wiederholung.
    zuletzt = {'text': '', 'zeit': 0.0}

    def senden(text):
        try:
            status.publish(String(data=text))
        except Exception:  # noqa: BLE001
            if rclpy.ok():
                raise
            # ROS wird gerade beendet (SIGINT): nichts mehr zu melden

    # Eigene kleine Sperre: Die Wiederholung darf nie eine ältere Meldung nach
    # einer neueren senden (gelatcht bliebe sonst die ältere stehen).
    meldesperre = threading.Lock()

    def melden():
        text = json.dumps(dienst.status(), ensure_ascii=False)
        with meldesperre:
            zuletzt['text'], zuletzt['zeit'] = text, time.monotonic()
            senden(text)

    def wiederholen():
        with meldesperre:
            if (arbeiter.is_alive() and zuletzt['text']
                    and time.monotonic() - zuletzt['zeit'] > WIEDERHOLEN_S):
                zuletzt['zeit'] = time.monotonic()
                senden(zuletzt['text'])

    dienst.melder = melden

    def befehl_empfangen(nachricht):
        if len(nachricht.data) > HOECHSTENS_ZEICHEN:
            return
        try:
            daten = json.loads(nachricht.data)
        except (ValueError, RecursionError):   # tief verschachtelt: unter 3.10 RecursionError
            daten = None
        try:
            auftraege.put_nowait(daten)
        except queue.Full:
            knoten.get_logger().warning('Zu viele Befehle auf einmal; einer verworfen.')

    def arbeiten():
        letzte_meldung = 0.0
        naechster_takt = 0.0
        while not halt.is_set():
            try:
                daten = auftraege.get(timeout=1.0)
            except queue.Empty:
                daten = queue.Empty
            try:
                if daten is not queue.Empty:
                    with sperre:
                        antwort = dienst.befehl(daten)
                    knoten.get_logger().info(f'Befehl {daten!r:.120} -> {antwort}')
                    melden()
                    letzte_meldung = time.monotonic()
                # Der Takt kommt nach der Uhr, auch wenn ständig Befehle eintreffen
                # (sonst bliebe ein Ende der Sitzung unbemerkt).
                if time.monotonic() >= naechster_takt:
                    naechster_takt = time.monotonic() + 1.0
                    with sperre:
                        geaendert = dienst.takt()
                    if geaendert or time.monotonic() - letzte_meldung > WIEDERHOLEN_S:
                        melden()
                        letzte_meldung = time.monotonic()
            except Exception as fehler:  # noqa: BLE001 – der Dienst soll melden, nicht verstummen
                if halt.is_set() or not rclpy.ok():
                    break
                knoten.get_logger().error(f'Interner Fehler: {fehler!r}')
                with sperre:
                    dienst.interner_fehler(f'Interner Fehler im Kartierdienst: {fehler!r:.200}')
                melden()
                letzte_meldung = time.monotonic()

    knoten.create_subscription(String, BEFEHLE, befehl_empfangen,
                               QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE))
    arbeiter = threading.Thread(target=arbeiten, name='kartierdienst', daemon=True)
    melden()
    arbeiter.start()
    knoten.create_timer(1.0, wiederholen)
    knoten.get_logger().info(
        f'Kartierdienst bereit ({"MIT" if antrieb else "OHNE"} Antrieb); Befehle auf {BEFEHLE}.')
    try:
        rclpy.spin(knoten)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        # Ein zweites SIGINT (oder SIGTERM) darf das Aufräumen nicht abbrechen:
        # sonst bliebe die eigene Sitzung (eigene Sitzung, eigene Gruppe) ohne
        # Signal laufen.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        halt.set()
        arbeiter.join(timeout=90.0)
        with sperre:
            text = dienst.herunterfahren()
        if text:
            print(f'Kartierdienst beim Ende: {text}', flush=True)
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == '__main__':
    sys.exit(main())

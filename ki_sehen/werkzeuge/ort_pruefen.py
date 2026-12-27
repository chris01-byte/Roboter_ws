#!/usr/bin/env python3
"""Ort der Tasse gegen das Maßband prüfen (Stufe S-2, Kriterium B3).

Fragt den Sucher-Knoten (zweite Instanz ``ki_sehen_sucher`` mit
``semantic_perception_s2_params.yaml``) nach der Tasse und vergleicht den
Ort in ``base_link`` mit dem Maßband. Auf dem Jetson läuft dafür nur die
Kamera; kein Antrieb, keine Fahrt.

Amadeus muss nicht genau ausgerichtet sein. Je Standplatz zählt ein Maß auf
dem Boden (Mitte der Gehäusefront bis unter die mittlere Marke an der
Tischkante) und drei Tassen auf Marken im Abstand von 30 cm. Wie schräg
Amadeus steht, wird aus den Tassen geschätzt (``sehen/ort.py``).

Ohne weitere Angabe startet eine Seite für den Browser, auch fürs Handy:
Live-Bild, ein Feld für das Maß, die nächste Marke, was der Sucher gerade
sieht, und ein Knopf „Messen“. Je Tasse zählen mindestens drei frische
Erkennungen, der Median geht in die Wertung.

    # in der ROS-Umgebung des KI-Rechners, Sucher-Instanz läuft
    python3 ki_sehen/werkzeuge/ort_pruefen.py --adresse 0.0.0.0

    # Bericht aus den abgelegten Zahlen (ohne ROS)
    python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht

    # Kurz nachsehen: eine Tasse, ohne Seite und ohne Ablage; mit Maßband 2,96 m
    python3 ki_sehen/werkzeuge/ort_pruefen.py --einmal
    python3 ki_sehen/werkzeuge/ort_pruefen.py --einmal 2.96

    # Fünf Minuten suchen lassen: Kommen die Funde stetig, bleibt der Ort gleich?
    python3 ki_sehen/werkzeuge/ort_pruefen.py --dauer 300

Abgelegt werden nur Zahlen (Vorgabe ``~/amadeus_bilder/s2_ort.json``), keine
Bilder. Dieses Werkzeug braucht ROS 2 (rclpy, sensor_msgs,
robot_interfaces), außer mit ``--bericht``.
"""
from __future__ import annotations

import argparse
import math
import signal
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional, Sequence
from urllib.parse import urlsplit

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from aufnehmen import Eingang  # noqa: E402
from sehen.bildsatz import im_repository  # noqa: E402
from sehen.ort import (ABSTAND_MARKEN_M, FRONT_X_M, MARKEN, STANDARD_PLAETZE, Ablage,  # noqa: E402
                       Messung, Probe, abstand_pruefen, auswerten, bericht, de, grenze_m, hinweise, laden,
                       marke_name, messung_aus_proben, plaetze_lesen, proben_sammeln, speichern,
                       zahl_lesen)
from sehen.ros import FARBE, im_hintergrund  # noqa: E402
from sehen.seite import (Abgelehnt, Grundbearbeiter, adresse_fuer_menschen, neuer_schluessel,  # noqa: E402
                         schluessel_passt)

STANDARD_DIENST = '/ki_sehen/get_object_pose'
STANDARD_KLASSE = 'Tasse'
STANDARD_RAHMEN = 'base_link'
STANDARD_BILD = FARBE
STANDARD_ABLAGE = Path('~/amadeus_bilder/s2_ort.json')
STANDARD_PORT = 8772
PROBEN_JE_STELLE = 5
FRIST_S = 30.0          # im langsamen WLAN kamen Bilder mit Lücken bis 5 s an (27.12.2026)
SICHT_ALLE_S = 2.0
BILD_ALT_S = 10.0         # erst dann gilt das Live-Bild als stehen geblieben; gemessen wird nur mit neuen Bildern
FUNDE_JE_MINUTE, FUND_LUECKE_S = 20.0, 10.0     # Dauerprobe: so oft muss er die Tasse mindestens neu sehen
SEITE = Path(__file__).with_name('ort_pruefen.html')


class Dienst:
    """Schnittstelle zum Sucher; die echte Fassung steht in ``ros_starten``."""

    meldung: Optional[str] = None       # letztes Problem in Worten, etwa ein falscher Rahmen

    def bereit(self) -> bool:
        return False

    def frage(self) -> Optional[Probe]:
        return None


def ablage_pruefen(pfad: Path) -> None:
    if im_repository(pfad.parent):
        raise ValueError(f'{pfad} liegt im Repository. Messwerte der Wohnung bleiben außerhalb, '
                         'etwa in ~/amadeus_bilder/.')


class Pruefung:
    """Zustand der Seite: Standplätze, Maße, Messungen, Kamerabild, Sucher."""

    def __init__(self, ungefaehr: Sequence[float], dienst: Dienst, ablage: Path,
                 eingang: Optional[Eingang] = None, front_x: float = FRONT_X_M,
                 abstand_marken: float = ABSTAND_MARKEN_M, schluessel: Optional[str] = None,
                 proben: int = PROBEN_JE_STELLE, frist_s: float = FRIST_S,
                 wanduhr: Callable[[], float] = time.time, sammeln: Callable[..., list] = proben_sammeln):
        self.dienst = dienst
        self.ablage = ablage
        self.eingang = eingang or Eingang()
        self.schluessel = schluessel or neuer_schluessel()
        self.proben = proben
        self.frist_s = frist_s
        self.wanduhr = wanduhr
        self.sammeln = sammeln
        self.stand = Ablage(tuple(ungefaehr), [None] * len(ungefaehr), [], front_x, abstand_marken)
        self._sperre = threading.Lock()
        self._sicht: Optional[dict] = None
        self._sicht_zeit = -1e9
        if ablage.exists():
            alt = laden(ablage)
            if alt.ungefaehr == self.stand.ungefaehr and alt.abstand_marken == abstand_marken \
                    and alt.front_x == front_x:
                self.stand = alt
            else:
                raise ValueError('in der Ablage stehen andere Standplätze, Marken oder --front-x')

    @property
    def front_x(self) -> float:
        return self.stand.front_x

    def passt(self, schluessel: Optional[str]) -> bool:
        return schluessel_passt(self.schluessel, schluessel)

    # ------------------------------------------------------------ Lesen

    def _platz(self, eingabe: object) -> int:
        if not isinstance(eingabe, dict) or 'platz' not in eingabe:
            raise Abgelehnt(400, 'Angabe „platz“ fehlt')
        nummer = eingabe['platz']
        if isinstance(nummer, bool) or not isinstance(nummer, int) or not 0 <= nummer < len(self.stand.ungefaehr):
            raise Abgelehnt(400, f'Standplatz 0 bis {len(self.stand.ungefaehr) - 1} erwartet')
        return nummer

    def _marke(self, eingabe: dict) -> int:
        marke = eingabe.get('marke')
        if isinstance(marke, bool) or marke not in MARKEN:
            raise Abgelehnt(400, 'Marke 1 (links), 0 (Mitte) oder -1 (rechts) erwartet')
        return marke

    def sicht(self, jetzt: Optional[float] = None) -> dict:
        """Was der Sucher gerade meldet; höchstens alle 2 s gefragt."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        if self._sicht is not None and jetzt - self._sicht_zeit < SICHT_ALLE_S:
            return self._sicht
        if not self.dienst.bereit():
            sicht = {'bereit': False, 'meldung': self.dienst.meldung}
        else:
            probe = self.dienst.frage()
            sicht = {'bereit': True, 'gefunden': probe is not None, 'meldung': self.dienst.meldung}
            if probe is not None:
                sicht.update({'entfernung': round(math.hypot(probe.x - self.front_x, probe.y), 3),
                              'seitlich': round(probe.y, 3), 'wert': round(probe.wert, 3),
                              'alter_s': round(max(0.0, self.wanduhr() - probe.zeit), 1)})
        self._sicht, self._sicht_zeit = sicht, jetzt
        return sicht

    def _bild_info(self) -> dict:
        letztes = self.eingang.letztes()
        if letztes is None:
            return {'da': False}
        _, alter, nummer = letztes
        return {'da': True, 'alter_s': round(alter, 2), 'frisch': alter <= BILD_ALT_S, 'nummer': nummer}

    def _messung(self, platz: int, marke: int) -> Optional[Messung]:
        return next((m for m in self.stand.messungen if m.platz == platz and m.marke == marke), None)

    def zustand(self) -> dict:
        laeuft = self._sperre.locked()
        s = self.stand
        a = auswerten(s.abstaende, s.messungen, s.front_x, s.abstand_marken)
        plaetze = []
        for i, etwa in enumerate(s.ungefaehr):
            p = a['plaetze'][i]
            marken = []
            for marke in MARKEN:
                m = self._messung(i, marke)
                w = p['marken'].get(marke) if p else None
                marken.append({
                    'marke': marke, 'name': marke_name(marke),
                    'entfernung': None if m is None else round(m.entfernung(s.front_x), 3),
                    'proben': None if m is None else m.proben,
                    'abweichung': None if w is None else round(w['abweichung'], 3),
                    'ok': None if w is None else w['ok']})
            plaetze.append({'nummer': i, 'ungefaehr': etwa, 'abstand': s.abstaende[i],
                            'grenze': grenze_m(s.abstaende[i] if s.abstaende[i] is not None else etwa),
                            'schraeg_grad': None if not p or p['schraeg_grad'] is None else round(p['schraeg_grad'], 1),
                            'marken': marken})
        zusammen = {k: a[k] for k in ('noetig', 'gemessen', 'bewertet', 'in_grenze', 'b3')}
        return {
            'plaetze': plaetze, 'auswertung': zusammen, 'hinweise': hinweise(a),
            'bericht': bericht(s.abstaende, s.messungen, s.ungefaehr, s.front_x, s.abstand_marken),
            'bild': self._bild_info(), 'misst': laeuft,
            'sicht': self._sicht if laeuft and self._sicht is not None else self.sicht(),
            'ablage': str(self.ablage), 'front_x': s.front_x, 'abstand_marken': s.abstand_marken,
            'proben': self.proben,
        }

    # ------------------------------------------------------------ Ändern

    def _ablegen(self, rueckgaengig: Callable[[], None]) -> None:
        try:
            speichern(self.ablage, self.stand)
        except OSError as fehler:
            rueckgaengig()
            raise Abgelehnt(500, f'Nicht abgelegt: {fehler}') from None

    def abstand(self, eingabe: object) -> dict:
        """Das Maßband-Maß eines Standplatzes eintragen oder ändern."""
        platz = self._platz(eingabe)
        try:
            wert = abstand_pruefen(zahl_lesen(eingabe.get('abstand'), 'Abstand'))
        except ValueError as fehler:
            raise Abgelehnt(400, str(fehler)) from None
        with self._sperre:
            alt = self.stand.abstaende[platz]
            self.stand.abstaende[platz] = wert
            self._ablegen(lambda: self.stand.abstaende.__setitem__(platz, alt))
            return {'ok': True, 'platz': platz, 'abstand': wert}

    def messen(self, eingabe: object) -> dict:
        platz = self._platz(eingabe)
        marke = self._marke(eingabe)
        if not self._sperre.acquire(blocking=False):
            raise Abgelehnt(409, 'Es wird gerade schon gemessen')
        try:
            if not self.dienst.bereit():
                raise Abgelehnt(503, f'Der Sucher antwortet nicht ({STANDARD_DIENST}). Läuft die Instanz '
                                     'ki_sehen_sucher?')
            ab = self.wanduhr()
            proben = self.sammeln(self.dienst.frage, ab, anzahl=self.proben, frist_s=self.frist_s)
            messung = messung_aus_proben(platz, marke, proben)
            if messung is None:
                zusatz = f' {self.dienst.meldung}' if self.dienst.meldung else ''
                raise Abgelehnt(503, f'Nur {len(proben)} frische Erkennungen in {self.frist_s:g} s '
                                     f'(nötig sind 3). Steht die Tasse ganz im Bild?{zusatz}')
            vorher = list(self.stand.messungen)
            self.stand.messungen = [m for m in vorher if (m.platz, m.marke) != (platz, marke)] + [messung]
            self._ablegen(lambda: setattr(self.stand, 'messungen', vorher))
            return {'ok': True, 'platz': platz, 'marke': marke,
                    'entfernung': round(messung.entfernung(self.front_x), 3), 'proben': messung.proben}
        finally:
            self._sperre.release()

    def verwerfen(self, eingabe: object) -> dict:
        """Eine Messung verwerfen, oder ohne Marke den ganzen Standplatz samt Maß."""
        platz = self._platz(eingabe)
        ganz = eingabe.get('marke') is None
        marke = None if ganz else self._marke(eingabe)
        with self._sperre:
            vorher, abstand_vorher = list(self.stand.messungen), self.stand.abstaende[platz]
            bleibt = [m for m in vorher if m.platz != platz or (not ganz and m.marke != marke)]
            if len(bleibt) == len(vorher) and (not ganz or abstand_vorher is None):
                raise Abgelehnt(409, 'Hier ist noch nichts gemessen')
            self.stand.messungen = bleibt
            if ganz:
                self.stand.abstaende[platz] = None

            def zurueck():
                self.stand.messungen = vorher
                self.stand.abstaende[platz] = abstand_vorher
            self._ablegen(zurueck)
            return {'ok': True}


def baue_bearbeiter(pruefung: Pruefung, gespraechig: bool = False):

    class Bearbeiter(Grundbearbeiter):

        def do_GET(self):                            # noqa: N802
            anfrage = urlsplit(self.path)
            if not pruefung.passt(self.schluessel(anfrage)):
                self.text_antwort(403, 'Schlüssel fehlt. Bitte die Adresse aus dem Terminal verwenden.')
                return
            if anfrage.path == '/':
                try:
                    self.antwort(200, SEITE.read_bytes(), 'text/html; charset=utf-8')
                except OSError:
                    self.text_antwort(500, 'ort_pruefen.html fehlt')
            elif anfrage.path == '/api/zustand':
                self.json_antwort(200, pruefung.zustand())
            elif anfrage.path == '/live.jpg':
                letztes = pruefung.eingang.letztes()
                if letztes is None:
                    self.antwort(204, b'', 'image/jpeg')
                    return
                daten, alter, nummer = letztes
                self.antwort(200, daten, 'image/jpeg',
                             {'X-Bild-Alter': f'{alter:.2f}', 'X-Bild-Nummer': str(nummer)})
            else:
                self.json_antwort(404, {'fehler': 'unbekannte Adresse'})

        def do_POST(self):                           # noqa: N802
            anfrage = urlsplit(self.path)
            if not pruefung.passt(self.schluessel(anfrage)):
                self.ablehnen_ohne_inhalt(403, 'Schlüssel fehlt')
                return
            if anfrage.path not in ('/api/messen', '/api/verwerfen', '/api/abstand'):
                self.ablehnen_ohne_inhalt(404, 'unbekannte Adresse')
                return
            try:
                eingabe = self.json_lesen()
                aktion = {'/api/messen': pruefung.messen, '/api/verwerfen': pruefung.verwerfen,
                          '/api/abstand': pruefung.abstand}[anfrage.path]
                self.json_antwort(200, aktion(eingabe))
            except Abgelehnt as fehler:
                self.json_antwort(fehler.status, {'fehler': fehler.meldung})

    Bearbeiter.gespraechig = gespraechig
    return Bearbeiter


# ---------------------------------------------------------------- ROS

def ros_starten(eingang: Optional[Eingang], dienst_name: str = STANDARD_DIENST, klasse: str = STANDARD_KLASSE,
                rahmen: str = STANDARD_RAHMEN, bild_thema: str = STANDARD_BILD):
    """Den Sucher fragen; mit ``eingang`` auch das Live-Bild holen. Gibt (Dienst, Beenden) zurück."""
    import rclpy
    from rclpy.qos import QoSDurabilityPolicy, QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
    from robot_interfaces.srv import GetObjectPose
    from sensor_msgs.msg import CompressedImage

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_ort_pruefen')
    qos = QoSProfile(history=QoSHistoryPolicy.KEEP_LAST, depth=1,
                     reliability=QoSReliabilityPolicy.BEST_EFFORT,
                     durability=QoSDurabilityPolicy.VOLATILE)
    if eingang is not None:
        knoten.create_subscription(CompressedImage, bild_thema, lambda nachricht: eingang.neu(nachricht.data), qos)
    klient = knoten.create_client(GetObjectPose, dienst_name)
    beenden = im_hintergrund(knoten)

    class RosDienst(Dienst):

        def bereit(self) -> bool:
            return klient.service_is_ready()

        def frage(self) -> Optional[Probe]:
            anfrage = GetObjectPose.Request()
            anfrage.class_name = klasse
            zukunft = klient.call_async(anfrage)
            fertig = threading.Event()
            zukunft.add_done_callback(lambda _: fertig.set())
            if not fertig.wait(3.0):
                zukunft.cancel()
                self.meldung = 'Der Sucher hat nicht binnen 3 s geantwortet.'
                return None
            antwort = zukunft.result()
            if antwort is None or not antwort.found:
                return None
            if antwort.pose.header.frame_id != rahmen:
                self.meldung = (f'Der Sucher antwortet im Rahmen {antwort.pose.header.frame_id!r} statt '
                                f'{rahmen!r}. Ist er mit semantic_perception_s2_params.yaml gestartet?')
                return None
            self.meldung = None
            punkt, stempel = antwort.pose.pose.position, antwort.pose.header.stamp
            return Probe(punkt.x, punkt.y, punkt.z, float(antwort.confidence),
                         stempel.sec + stempel.nanosec * 1e-9)

    return RosDienst(), beenden


def einmal(dienst: Dienst, mass: Optional[float], front_x: float = FRONT_X_M, frist_s: float = FRIST_S,
           sammeln: Callable[..., list] = proben_sammeln, wanduhr: Callable[[], float] = time.time) -> int:
    """Eine Tasse ohne Seite: Entfernung drucken. 0 heißt gefunden, mit Maß auch in der Grenze."""
    messung = messung_aus_proben(0, 0, sammeln(dienst.frage, wanduhr(), anzahl=PROBEN_JE_STELLE, frist_s=frist_s))
    if messung is None:
        print(f'Keine Tasse gemessen (weniger als 3 frische Erkennungen in {frist_s:g} s). '
              f'{dienst.meldung or "Steht sie ganz im Bild?"}', file=sys.stderr)
        return 1
    entfernung = messung.entfernung(front_x)
    if mass is None:
        print(f'Tasse gefunden, {de(entfernung)} m von der Gehäusefront (ohne Maßband).')
        return 0
    grenze = grenze_m(mass)
    ok = abs(entfernung - mass) <= grenze + 1e-9
    print(f'Tasse {de(entfernung)} m von der Gehäusefront, Maßband {de(mass)} m, Abweichung '
          f'{de(100 * (entfernung - mass), 1)} cm, Grenze {de(100 * grenze, 0)} cm: {"passt" if ok else "PASST NICHT"}')
    return 0 if ok else 1


def dauerprobe(dienst: Dienst, sekunden: float, front_x: float = FRONT_X_M,
               uhr: Callable[[], float] = time.monotonic, schlafen: Callable[[float], None] = time.sleep,
               wanduhr: Callable[[], float] = time.time) -> int:
    """Eine Weile suchen lassen. 0 heißt: Die Funde kamen stetig."""
    ab, beginn, zuletzt = wanduhr(), uhr(), None
    zeiten, orte = [beginn], []
    while uhr() < beginn + sekunden:
        probe = dienst.frage()
        if probe is not None and probe.zeit > ab and probe.zeit != zuletzt:
            zuletzt = probe.zeit
            zeiten.append(uhr())
            orte.append(math.hypot(probe.x - front_x, probe.y))
        schlafen(0.3)
    zeiten.append(uhr())
    luecke = max(b - a for a, b in zip(zeiten, zeiten[1:]))
    je_minute = 60.0 * len(orte) / (zeiten[-1] - beginn)
    gut = je_minute >= FUNDE_JE_MINUTE and luecke <= FUND_LUECKE_S
    text = f'{de(sekunden, 0)} s gesucht: {len(orte)} Funde, {de(je_minute, 0)} je Minute, längste Lücke {de(luecke, 1)} s. '
    if orte:
        orte.sort()
        text += (f'Entfernung {de(orte[len(orte) // 2])} m, neun von zehn zwischen '
                 f'{de(orte[len(orte) // 20])} und {de(orte[-1 - len(orte) // 20])} m. ')
    print(text + ('Das genügt.' if gut else f'Das genügt NICHT. {dienst.meldung or ""}'.rstrip()))
    return 0 if gut else 1


# ---------------------------------------------------------------- Start

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Ort der Tasse gegen das Maßband prüfen (Stufe S-2, B3).')
    p.add_argument('--ablage', default=str(STANDARD_ABLAGE), help=f'Zahlen hierhin (Vorgabe {STANDARD_ABLAGE})')
    p.add_argument('--plaetze', default=' '.join(f'{m:g}' for m in STANDARD_PLAETZE),
                   help='ungefähre Abstände der Standplätze in m (Vorgabe „1.5 2 2.5 3“); es zählt das Maß')
    p.add_argument('--abstand-marken', type=float, default=ABSTAND_MARKEN_M,
                   help=f'Abstand der Marken an der Tischkante in m (Vorgabe {ABSTAND_MARKEN_M})')
    p.add_argument('--front-x', type=float, default=FRONT_X_M,
                   help=f'Gehäusefront vor base_link in m (Vorgabe {FRONT_X_M})')
    p.add_argument('--dienst', default=STANDARD_DIENST, help=f'Vorgabe {STANDARD_DIENST}')
    p.add_argument('--klasse', default=STANDARD_KLASSE, help=f'Vorgabe {STANDARD_KLASSE}')
    p.add_argument('--adresse', default='127.0.0.1',
                   help='Vorgabe 127.0.0.1 (nur dieser Rechner); 0.0.0.0 macht die Seite im WLAN erreichbar')
    p.add_argument('--port', type=int, default=STANDARD_PORT)
    p.add_argument('--bericht', action='store_true', help='nur den Bericht aus der Ablage zeigen (ohne ROS)')
    p.add_argument('--einmal', metavar='MASS', nargs='?', const='',
                   help='eine Tasse ohne Seite messen, auf Wunsch gegen dieses Maß in m')
    p.add_argument('--dauer', metavar='S', type=float, help='so viele Sekunden suchen lassen und die Funde zählen')
    p.add_argument('--gespraechig', action='store_true', help='jede Anfrage an die Seite melden')
    a = p.parse_args(argv)
    ablage = Path(a.ablage).expanduser()
    try:
        ablage_pruefen(ablage)
        plaetze = plaetze_lesen(a.plaetze)
        mass = abstand_pruefen(zahl_lesen(a.einmal, 'Maß')) if a.einmal else None
        if a.dauer is not None and not 10 <= a.dauer <= 3600:
            raise ValueError('--dauer: 10 bis 3600 s erwartet')
        if not 0.0 <= a.front_x <= 1.0:
            raise ValueError('--front-x: 0 bis 1 m erwartet')
        if not 0.1 <= a.abstand_marken <= 1.0:
            raise ValueError('--abstand-marken: 0,1 bis 1 m erwartet')
    except ValueError as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    if a.bericht:
        try:
            s = laden(ablage)
        except (OSError, ValueError, KeyError, TypeError) as fehler:
            print(f'Fehler: {ablage} nicht lesbar ({fehler})', file=sys.stderr)
            return 2
        print(bericht(s.abstaende, s.messungen, s.ungefaehr, s.front_x, s.abstand_marken))
        b3 = auswerten(s.abstaende, s.messungen, s.front_x, s.abstand_marken)['b3']
        return 0 if b3 else 1
    ohne_seite = a.einmal is not None or a.dauer is not None
    eingang = None if ohne_seite else Eingang()     # das Live-Bild kostet WLAN
    try:
        dienst, beenden = ros_starten(eingang, a.dienst, a.klasse)
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}). Bitte in der ROS-Umgebung '
              'des KI-Rechners starten, in der robot_interfaces gebaut ist.', file=sys.stderr)
        return 2
    try:
        if ohne_seite:
            ende = time.monotonic() + 10.0
            while not dienst.bereit() and time.monotonic() < ende:
                time.sleep(0.2)
            if not dienst.bereit():
                print(f'Fehler: Der Sucher antwortet nicht ({a.dienst}). Läuft die Instanz ki_sehen_sucher, '
                      'und stimmen ROS_DOMAIN_ID und CYCLONEDDS_URI?', file=sys.stderr)
                return 2
            return einmal(dienst, mass, a.front_x) if a.dauer is None else dauerprobe(dienst, a.dauer, a.front_x)
        try:
            pruefung = Pruefung(plaetze, dienst, ablage, eingang, a.front_x, a.abstand_marken)
        except (OSError, ValueError, KeyError, TypeError) as fehler:
            print(f'Fehler: {ablage} nicht lesbar ({fehler}). Andere --ablage wählen.', file=sys.stderr)
            return 2
        try:
            server = ThreadingHTTPServer((a.adresse, a.port), baue_bearbeiter(pruefung, a.gespraechig))
        except OSError as fehler:
            print(f'Fehler: {a.adresse}:{a.port} lässt sich nicht öffnen ({fehler}). '
                  'Läuft das Werkzeug schon? Sonst --port wählen.', file=sys.stderr)
            return 2
        server.daemon_threads = True
        signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
        print(f'Frage {a.dienst} nach „{a.klasse}“. Zahlen: {ablage}')
        print('Diese Adresse im Browser öffnen (am Rechner oder am Handy im selben WLAN):')
        print(f'  {adresse_fuer_menschen(a.adresse, a.port, pruefung.schluessel)}')
        if a.adresse not in ('127.0.0.1', 'localhost'):
            print('Achtung: Die Seite ist im WLAN erreichbar. Das Live-Bild geht unverschlüsselt durch das eigene WLAN.')
        print('Beenden mit Strg+C.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        s = pruefung.stand
        print(bericht(s.abstaende, s.messungen, s.ungefaehr, s.front_x, s.abstand_marken))
    finally:
        beenden()
    return 0


if __name__ == '__main__':
    sys.exit(main())

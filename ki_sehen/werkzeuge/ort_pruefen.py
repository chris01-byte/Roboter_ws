#!/usr/bin/env python3
"""Ort der Tasse gegen das Maßband prüfen (Stufe S-2, Kriterium B3).

Fragt den Sucher-Knoten (zweite Instanz ``ki_sehen_sucher`` mit
``semantic_perception_s2_params.yaml``) nach der Tasse und vergleicht den
Ort in ``base_link`` mit Stellen, die mit dem Maßband gemessen sind. Auf
dem Jetson läuft dafür nur die Kamera; kein Antrieb, keine Fahrt.

Ohne weitere Angabe startet eine Seite für den Browser, auch fürs Handy:
Live-Bild, die nächste Stelle, was der Sucher gerade sieht, und ein Knopf
„Messen“. Je Stelle zählen mindestens drei frische Erkennungen, der Median
geht in die Wertung.

    # in der ROS-Umgebung des KI-Rechners, Sucher-Instanz läuft
    python3 ki_sehen/werkzeuge/ort_pruefen.py --adresse 0.0.0.0

    # Bericht aus den abgelegten Zahlen (ohne ROS)
    python3 ki_sehen/werkzeuge/ort_pruefen.py --bericht

Abgelegt werden nur Zahlen (Vorgabe ``~/amadeus_bilder/s2_ort.json``), keine
Bilder. Dieses Werkzeug braucht ROS 2 (rclpy, sensor_msgs,
robot_interfaces), außer mit ``--bericht``.
"""
from __future__ import annotations

import argparse
import signal
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Dict, Optional, Sequence
from urllib.parse import urlsplit

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from aufnehmen import MAX_ALTER_S, Eingang  # noqa: E402
from sehen.bildsatz import im_repository  # noqa: E402
from sehen.ort import (FRONT_X_M, STANDARD_PLAN, Messung, Probe, Stelle, auswerten, bericht,  # noqa: E402
                       erwartet, grenze_m, hinweise, laden, messung_aus_proben, plan_lesen,
                       proben_sammeln, seitlich_text, speichern)
from sehen.seite import (Abgelehnt, Grundbearbeiter, adresse_fuer_menschen, neuer_schluessel,  # noqa: E402
                         schluessel_passt)

STANDARD_DIENST = '/ki_sehen/get_object_pose'
STANDARD_KLASSE = 'Tasse'
STANDARD_RAHMEN = 'base_link'
STANDARD_BILD = '/oak/semantic/rgb/compressed'
STANDARD_ABLAGE = Path('~/amadeus_bilder/s2_ort.json')
STANDARD_PORT = 8772
PROBEN_JE_STELLE = 5
FRIST_S = 15.0
SICHT_ALLE_S = 2.0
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
    """Zustand der Seite: Plan, Messungen, Kamerabild, Sucher."""

    def __init__(self, plan: Sequence[Stelle], dienst: Dienst, ablage: Path,
                 eingang: Optional[Eingang] = None, front_x: float = FRONT_X_M,
                 schluessel: Optional[str] = None, proben: int = PROBEN_JE_STELLE,
                 frist_s: float = FRIST_S, wanduhr: Callable[[], float] = time.time,
                 sammeln: Callable[..., list] = proben_sammeln):
        self.plan = tuple(plan)
        self.dienst = dienst
        self.ablage = ablage
        self.eingang = eingang or Eingang()
        self.front_x = front_x
        self.schluessel = schluessel or neuer_schluessel()
        self.proben = proben
        self.frist_s = frist_s
        self.wanduhr = wanduhr
        self.sammeln = sammeln
        self.messungen: Dict[Stelle, Messung] = {}
        self._sperre = threading.Lock()
        self._sicht: Optional[dict] = None
        self._sicht_zeit = -1e9
        if ablage.exists():
            alte, _ = laden(ablage)
            self.messungen = {m.stelle: m for m in alte if m.stelle in self.plan}

    def passt(self, schluessel: Optional[str]) -> bool:
        return schluessel_passt(self.schluessel, schluessel)

    # ------------------------------------------------------------ Lesen

    def _stelle(self, eingabe: object) -> Stelle:
        if not isinstance(eingabe, dict) or 'stelle' not in eingabe:
            raise Abgelehnt(400, 'Angabe „stelle“ fehlt')
        nummer = eingabe['stelle']
        if isinstance(nummer, bool) or not isinstance(nummer, int) or not 0 <= nummer < len(self.plan):
            raise Abgelehnt(400, f'Stelle 0 bis {len(self.plan) - 1} erwartet')
        return self.plan[nummer]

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
                sicht.update({'vorne': round(probe.x - self.front_x, 3), 'seitlich': round(probe.y, 3),
                              'hoehe': round(probe.z, 3), 'wert': round(probe.wert, 3),
                              'alter_s': round(max(0.0, self.wanduhr() - probe.zeit), 1)})
        self._sicht, self._sicht_zeit = sicht, jetzt
        return sicht

    def _bild_info(self) -> dict:
        letztes = self.eingang.letztes()
        if letztes is None:
            return {'da': False}
        _, alter, nummer = letztes
        return {'da': True, 'alter_s': round(alter, 2), 'frisch': alter <= MAX_ALTER_S, 'nummer': nummer}

    def zustand(self) -> dict:
        laeuft = self._sperre.locked()
        stellen = []
        for nummer, s in enumerate(self.plan):
            m = self.messungen.get(s)
            stellen.append({
                'nummer': nummer, 'vorne': s.vorne, 'seitlich': s.seitlich, 'name': s.name(),
                'seitlich_text': seitlich_text(s.seitlich), 'grenze': grenze_m(s),
                'messung': None if m is None else {
                    'vorne': round(m.gemessen_vorne(), 3), 'seitlich': round(m.y, 3),
                    'dx': round(m.dx, 3), 'dy': round(m.dy, 3), 'abweichung': round(m.abweichung, 3),
                    'ok': m.ok, 'proben': m.proben, 'wert': round(m.wert, 3)},
            })
        a = auswerten(list(self.messungen.values()), self.plan)
        return {
            'stellen': stellen, 'auswertung': a, 'hinweise': hinweise(a),
            'bericht': bericht(list(self.messungen.values()), self.plan),
            'bild': self._bild_info(), 'misst': laeuft,
            'sicht': self._sicht if laeuft and self._sicht is not None else self.sicht(),
            'ablage': str(self.ablage), 'front_x': self.front_x, 'proben': self.proben,
        }

    # ------------------------------------------------------------ Ändern

    def _ablegen(self) -> None:
        speichern(self.ablage, [self.messungen[s] for s in self.plan if s in self.messungen], self.plan,
                  {'front_x': self.front_x})

    def messen(self, eingabe: object) -> dict:
        stelle = self._stelle(eingabe)
        if not self._sperre.acquire(blocking=False):
            raise Abgelehnt(409, 'Es wird gerade schon gemessen')
        try:
            if not self.dienst.bereit():
                raise Abgelehnt(503, f'Der Sucher antwortet nicht ({STANDARD_DIENST}). Läuft die Instanz '
                                     'ki_sehen_sucher?')
            ab = self.wanduhr()
            proben = self.sammeln(self.dienst.frage, ab, anzahl=self.proben, frist_s=self.frist_s)
            messung = messung_aus_proben(stelle, proben, self.front_x)
            if messung is None:
                zusatz = f' {self.dienst.meldung}' if self.dienst.meldung else ''
                raise Abgelehnt(503, f'Nur {len(proben)} frische Erkennungen in {self.frist_s:g} s '
                                     f'(nötig sind 3). Steht die Tasse ganz im Bild?{zusatz}')
            alt = self.messungen.get(stelle)
            self.messungen[stelle] = messung
            try:
                self._ablegen()
            except OSError as fehler:
                if alt is None:
                    self.messungen.pop(stelle, None)
                else:
                    self.messungen[stelle] = alt
                raise Abgelehnt(500, f'Nicht abgelegt: {fehler}') from None
            return {'ok': True, 'stelle': self.plan.index(stelle), 'messung': messung.als_daten()}
        finally:
            self._sperre.release()

    def verwerfen(self, eingabe: object) -> dict:
        stelle = self._stelle(eingabe)
        with self._sperre:
            if stelle not in self.messungen:
                raise Abgelehnt(409, 'An dieser Stelle wurde noch nicht gemessen')
            alt = self.messungen.pop(stelle)
            try:
                self._ablegen()
            except OSError as fehler:
                self.messungen[stelle] = alt
                raise Abgelehnt(500, f'Nicht abgelegt: {fehler}') from None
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
            if anfrage.path not in ('/api/messen', '/api/verwerfen'):
                self.ablehnen_ohne_inhalt(404, 'unbekannte Adresse')
                return
            try:
                eingabe = self.json_lesen()
                if anfrage.path == '/api/messen':
                    self.json_antwort(200, pruefung.messen(eingabe))
                else:
                    self.json_antwort(200, pruefung.verwerfen(eingabe))
            except Abgelehnt as fehler:
                self.json_antwort(fehler.status, {'fehler': fehler.meldung})

    Bearbeiter.gespraechig = gespraechig
    return Bearbeiter


# ---------------------------------------------------------------- ROS

def ros_starten(eingang: Eingang, dienst_name: str = STANDARD_DIENST, klasse: str = STANDARD_KLASSE,
                rahmen: str = STANDARD_RAHMEN, bild_thema: str = STANDARD_BILD):
    """Live-Bild abonnieren und den Sucher fragen. Gibt (Dienst, Beenden) zurück."""
    import rclpy
    from rclpy.qos import QoSDurabilityPolicy, QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
    from robot_interfaces.srv import GetObjectPose
    from sensor_msgs.msg import CompressedImage

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_ort_pruefen')
    qos = QoSProfile(history=QoSHistoryPolicy.KEEP_LAST, depth=1,
                     reliability=QoSReliabilityPolicy.BEST_EFFORT,
                     durability=QoSDurabilityPolicy.VOLATILE)
    knoten.create_subscription(CompressedImage, bild_thema, lambda nachricht: eingang.neu(nachricht.data), qos)
    klient = knoten.create_client(GetObjectPose, dienst_name)
    faden = threading.Thread(target=rclpy.spin, args=(knoten,), daemon=True)
    faden.start()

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

    def beenden() -> None:
        knoten.destroy_node()
        rclpy.shutdown()

    return RosDienst(), beenden


# ---------------------------------------------------------------- Start

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Ort der Tasse gegen das Maßband prüfen (Stufe S-2, B3).')
    p.add_argument('--ablage', default=str(STANDARD_ABLAGE), help=f'Zahlen hierhin (Vorgabe {STANDARD_ABLAGE})')
    p.add_argument('--vorne', default='1.5 2 2.5 3',
                   help='Abstände Gehäusefront bis Vorderkante der Tasse in m (Vorgabe „1.5 2 2.5 3“)')
    p.add_argument('--seitlich', default='0.3 0 -0.3',
                   help='Versatz zur Mittellinie in m, links positiv (Vorgabe „0.3 0 -0.3“)')
    p.add_argument('--front-x', type=float, default=FRONT_X_M,
                   help=f'Gehäusefront vor base_link in m (Vorgabe {FRONT_X_M})')
    p.add_argument('--dienst', default=STANDARD_DIENST, help=f'Vorgabe {STANDARD_DIENST}')
    p.add_argument('--klasse', default=STANDARD_KLASSE, help=f'Vorgabe {STANDARD_KLASSE}')
    p.add_argument('--adresse', default='127.0.0.1',
                   help='Vorgabe 127.0.0.1 (nur dieser Rechner); 0.0.0.0 macht die Seite im WLAN erreichbar')
    p.add_argument('--port', type=int, default=STANDARD_PORT)
    p.add_argument('--bericht', action='store_true', help='nur den Bericht aus der Ablage zeigen (ohne ROS)')
    p.add_argument('--gespraechig', action='store_true', help='jede Anfrage an die Seite melden')
    a = p.parse_args(argv)
    ablage = Path(a.ablage).expanduser()
    try:
        ablage_pruefen(ablage)
        plan = plan_lesen(a.vorne, a.seitlich)
        if not 0.0 <= a.front_x <= 1.0:
            raise ValueError('--front-x: 0 bis 1 m erwartet')
    except ValueError as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    if a.bericht:
        try:
            messungen, gespeichert = laden(ablage)
        except (OSError, ValueError, KeyError) as fehler:
            print(f'Fehler: {ablage} nicht lesbar ({fehler})', file=sys.stderr)
            return 2
        print(bericht(messungen, gespeichert))
        b3 = auswerten(messungen, gespeichert)['b3']
        return 0 if b3 else 1
    eingang = Eingang()
    try:
        dienst, beenden = ros_starten(eingang, a.dienst, a.klasse)
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}). Bitte in der ROS-Umgebung '
              'des KI-Rechners starten, in der robot_interfaces gebaut ist.', file=sys.stderr)
        return 2
    try:
        try:
            pruefung = Pruefung(plan, dienst, ablage, eingang, a.front_x)
        except (OSError, ValueError, KeyError) as fehler:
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
        print(bericht(list(pruefung.messungen.values()), pruefung.plan))
    finally:
        beenden()
    return 0


if __name__ == '__main__':
    sys.exit(main())

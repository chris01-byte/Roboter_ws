#!/usr/bin/env python3
"""Fotos der Mastkamera aufnehmen (Stufe S-1), auf dem KI-Rechner.

Speichert Bilder genau so, wie der Sucher sie bekommt: das JPEG, das die
Bildweitergabe des Jetson 2-mal je Sekunde schickt
(``/oak/semantic/rgb/compressed``). Dafür muss auf dem Jetson nur die Kamera
laufen; kein Antrieb, keine Fahrt.

Ohne weitere Angabe startet eine Seite für den Browser, auch fürs Handy:
Live-Bild der Kamera, der Fotoplan je Platz und ein großer Knopf mit
Selbstauslöser. Zum Speichern genügt ein Tippen.

    # in der ROS-Umgebung des KI-Rechners
    python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --adresse 0.0.0.0

    # wie weit der Fotoplan ist (ohne ROS)
    python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --stand

    # ohne Browser, nur im Terminal (Eingabe = Foto, Zahl = Entfernung, 0 = ohne Tasse, q = Ende)
    python3 ki_sehen/werkzeuge/aufnehmen.py ~/amadeus_bilder/s1 --terminal

Die Bildgröße hängt vom Profil der Kamera ab: 320 × 180 ohne Angabe
(``oak_params.yaml``, für die Navigation), 640 × 360 mit
``oak_params_slam.yaml``. Für S-1 das Zweite nehmen (README, Schritt 3). Ein
Foto in anderer Größe speichert die Seite nicht.

Die Fotos bleiben auf diesem Rechner. Der Ordner darf nicht im Repository
liegen. Beschriftet werden sie danach mit ``beschriften.py``.

Dieses Werkzeug braucht ROS 2 (rclpy, sensor_msgs), außer mit ``--stand``.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import signal
import sys
import threading
import time
from dataclasses import dataclass
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Callable, List, Optional, Tuple
from urllib.parse import urlsplit

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from sehen.bildsatz import (MAX_ENTFERNUNG_M, MIN_ENTFERNUNG_M, Bildsatz, BildsatzFehler,  # noqa: E402
                            bild_entfernen, bild_hinzufuegen, bildgroesse_aus_bytes, lesen_oder_neu,
                            schreibbar_pruefen)
from sehen.seite import (Abgelehnt, Grundbearbeiter, adresse_fuer_menschen, neuer_schluessel,  # noqa: E402
                         schluessel_passt)

STANDARD_THEMA = '/oak/semantic/rgb/compressed'
STANDARD_PORT = 8771
MAX_ALTER_S = 2.0            # wie max_input_age_s im Knoten semantic_perception
WARTEN_AUF_NEUES_S = 2.5     # nach dem Auslösen höchstens so lange auf ein neues Bild warten
STANDARD_PLAETZE = (1.0, 1.5, 2.0, 2.5, 3.0, 3.5)
STANDARD_JE_PLATZ = 20
STANDARD_OHNE = 60
STANDARD_ERWARTET = (640, 360)
SEITE = Path(__file__).with_name('aufnehmen.html')


# ---------------------------------------------------------------- Kamerabild

class Eingang:
    """Hält das neueste Bild der Weitergabe mit Ankunftszeit und Nummer."""

    def __init__(self):
        self._bedingung = threading.Condition()
        self._daten: Optional[bytes] = None
        self._zeit = 0.0
        self._ankuenfte: collections.deque = collections.deque(maxlen=11)
        self.anzahl = 0

    def neu(self, daten: bytes, jetzt: Optional[float] = None) -> None:
        with self._bedingung:
            self._daten = bytes(daten)
            self._zeit = time.monotonic() if jetzt is None else jetzt
            self._ankuenfte.append(self._zeit)
            self.anzahl += 1
            self._bedingung.notify_all()

    def frisch(self, max_alter_s: float = MAX_ALTER_S, jetzt: Optional[float] = None) -> Optional[bytes]:
        """Das neueste Bild, wenn es jung genug ist; sonst None."""
        with self._bedingung:
            if self._daten is None:
                return None
            alter = (time.monotonic() if jetzt is None else jetzt) - self._zeit
            return self._daten if alter <= max_alter_s else None

    def letztes(self, jetzt: Optional[float] = None) -> Optional[Tuple[bytes, float, int]]:
        """Neuestes Bild, sein Alter in Sekunden und seine Nummer (für das Live-Bild)."""
        with self._bedingung:
            if self._daten is None:
                return None
            return self._daten, (time.monotonic() if jetzt is None else jetzt) - self._zeit, self.anzahl

    def rate_hz(self) -> Optional[float]:
        with self._bedingung:
            if len(self._ankuenfte) < 3:
                return None
            dauer = self._ankuenfte[-1] - self._ankuenfte[0]
            return (len(self._ankuenfte) - 1) / dauer if dauer > 0 else None

    def warte_auf_neues(self, nach_nummer: int, frist_s: float) -> Optional[bytes]:
        """Auf ein Bild warten, das nach ``nach_nummer`` ankommt."""
        ende = time.monotonic() + frist_s
        with self._bedingung:
            while self.anzahl <= nach_nummer:
                rest = ende - time.monotonic()
                if rest <= 0:
                    return None
                self._bedingung.wait(rest)
            return self._daten


# ---------------------------------------------------------------- Fotoplan

@dataclass(frozen=True)
class Plan:
    plaetze: Tuple[float, ...] = STANDARD_PLAETZE
    je_platz: int = STANDARD_JE_PLATZ
    ohne: int = STANDARD_OHNE

    def als_daten(self) -> dict:
        return {'plaetze': list(self.plaetze), 'je_platz': self.je_platz, 'ohne': self.ohne}


def plaetze_lesen(text: str) -> Tuple[float, ...]:
    werte = []
    for teil in text.replace(';', ' ').split():
        try:
            zahl = round(float(teil.replace(',', '.')), 2)
        except ValueError:
            raise ValueError(f'Platz {teil!r} ist keine Zahl') from None
        if not MIN_ENTFERNUNG_M <= zahl <= MAX_ENTFERNUNG_M:
            raise ValueError(f'Platz {teil}: {MIN_ENTFERNUNG_M} bis {MAX_ENTFERNUNG_M} m erwartet')
        if zahl not in werte:
            werte.append(zahl)
    if not werte:
        raise ValueError('mindestens ein Platz nötig')
    return tuple(sorted(werte))


def stand(bildsatz: Bildsatz, plan: Plan) -> dict:
    """Wie viele Fotos je Platz schon im Bildsatz stehen."""
    je_platz = {m: 0 for m in plan.plaetze}
    ohne = andere = 0
    for bild in bildsatz.bilder:
        if bild.entfernung_m is None:
            ohne += 1
        elif bild.entfernung_m in je_platz:
            je_platz[bild.entfernung_m] += 1
        else:
            andere += 1
    fertig = all(n >= plan.je_platz for n in je_platz.values()) and ohne >= plan.ohne
    return {
        'plaetze': [{'m': m, 'anzahl': n, 'ziel': plan.je_platz} for m, n in je_platz.items()],
        'ohne': {'anzahl': ohne, 'ziel': plan.ohne},
        'andere': andere, 'gesamt': len(bildsatz.bilder), 'fertig': fertig,
    }


def stand_text(daten: dict) -> str:
    def m(wert: float) -> str:
        return f'{wert:g}'.replace('.', ',')

    zeilen = ['1 Foto im Ordner.' if daten['gesamt'] == 1 else f'{daten["gesamt"]} Fotos im Ordner.']
    for platz in daten['plaetze']:
        marke = 'fertig' if platz['anzahl'] >= platz['ziel'] else 'offen'
        zeilen.append(f'  {m(platz["m"]):>4} m: {platz["anzahl"]:>3} von {platz["ziel"]} ({marke})')
    ohne = daten['ohne']
    zeilen.append(f'  ohne Tasse: {ohne["anzahl"]:>3} von {ohne["ziel"]} '
                  f'({"fertig" if ohne["anzahl"] >= ohne["ziel"] else "offen"})')
    if daten['andere']:
        zeilen.append(f'  dazu {daten["andere"]} Fotos mit einer Entfernung außerhalb des Plans')
    zeilen.append('Fotoplan erfüllt.' if daten['fertig'] else 'Fotoplan noch nicht erfüllt.')
    return '\n'.join(zeilen)


# ---------------------------------------------------------------- Aufnahme über die Seite

def groesse_text(groesse: Optional[Tuple[int, int]]) -> str:
    return 'unbekannt' if groesse is None else f'{groesse[0]} × {groesse[1]}'


class Aufnahme:
    """Zustand der Seite: Bildsatz, Kamerabild, Fotoplan, Fotos dieser Sitzung."""

    def __init__(self, bildsatz: Bildsatz, eingang: Eingang, plan: Plan = Plan(),
                 schluessel: Optional[str] = None,
                 erwartet: Optional[Tuple[int, int]] = STANDARD_ERWARTET,
                 warten_s: float = WARTEN_AUF_NEUES_S):
        self.bildsatz = bildsatz
        self.eingang = eingang
        self.plan = plan
        self.schluessel = schluessel or neuer_schluessel()
        self.erwartet = erwartet
        self.warten_s = warten_s
        self.sitzung: List[str] = []          # Dateien, die diese Sitzung gespeichert hat
        self._letzter_hash: Optional[str] = None
        self._sperre = threading.Lock()

    def passt(self, schluessel: Optional[str]) -> bool:
        return schluessel_passt(self.schluessel, schluessel)

    def _bild_info(self) -> dict:
        letztes = self.eingang.letztes()
        if letztes is None:
            return {'da': False}
        daten, alter, nummer = letztes
        try:
            groesse: Optional[Tuple[int, int]] = bildgroesse_aus_bytes(daten)
        except BildsatzFehler:
            groesse = None
        rate = self.eingang.rate_hz()
        return {
            'da': True, 'alter_s': round(alter, 2), 'frisch': alter <= MAX_ALTER_S, 'nummer': nummer,
            'breite': groesse[0] if groesse else None, 'hoehe': groesse[1] if groesse else None,
            'groesse_passt': self.erwartet is None or groesse == self.erwartet,
            'rate_hz': None if rate is None else round(rate, 2),
        }

    def zustand(self) -> dict:
        with self._sperre:
            daten = {'stand': stand(self.bildsatz, self.plan), 'zuletzt': self.sitzung[-1:]}
        daten.update({
            'bild': self._bild_info(), 'plan': self.plan.als_daten(), 'ordner': str(self.bildsatz.ordner),
            'erwartet': list(self.erwartet) if self.erwartet else None,
            'zuruecknehmen_moeglich': bool(self.sitzung),
        })
        return daten

    def _platz_lesen(self, eingabe: object) -> Optional[float]:
        if not isinstance(eingabe, dict) or 'platz' not in eingabe:
            raise Abgelehnt(400, 'Angabe „platz“ fehlt')
        platz = eingabe['platz']
        if platz is None:
            return None
        if isinstance(platz, bool) or not isinstance(platz, (int, float)):
            raise Abgelehnt(400, 'Platz muss eine Zahl oder null sein')
        platz = round(float(platz), 2)
        if platz not in self.plan.plaetze:
            raise Abgelehnt(400, f'{platz:g} m steht nicht im Fotoplan')
        return platz

    def foto(self, eingabe: object) -> dict:
        """Auf das nächste Bild der Kamera warten und es speichern."""
        platz = self._platz_lesen(eingabe)
        if not self._sperre.acquire(blocking=False):
            raise Abgelehnt(409, 'Es wird gerade schon ein Foto gespeichert')
        try:
            daten = self.eingang.warte_auf_neues(self.eingang.anzahl, self.warten_s)
            if daten is None:
                raise Abgelehnt(503, 'Kein neues Bild von der Kamera. Läuft die Kamera auf dem Jetson, '
                                     f'und kommt {STANDARD_THEMA} an?')
            try:
                groesse = bildgroesse_aus_bytes(daten)
            except BildsatzFehler:
                raise Abgelehnt(422, 'Das Kamerabild ist kein lesbares JPEG') from None
            if self.erwartet is not None and groesse != self.erwartet:
                raise Abgelehnt(409, f'Das Kamerabild ist {groesse_text(groesse)} statt '
                                     f'{groesse_text(self.erwartet)}. Kamera mit dem Profil '
                                     'oak_params_slam.yaml starten (README, Schritt 3).')
            pruefsumme = hashlib.sha256(daten).hexdigest()
            if pruefsumme == self._letzter_hash:
                raise Abgelehnt(409, 'Dasselbe Bild wie eben. Steht die Kamera?')
            bild = bild_hinzufuegen(self.bildsatz, daten, platz)
            self._letzter_hash = pruefsumme
            self.sitzung.append(bild.datei)
            return {'ok': True, 'datei': bild.datei, 'platz': platz,
                    'stand': stand(self.bildsatz, self.plan)}
        except BildsatzFehler as fehler:
            raise Abgelehnt(500, f'Nicht gespeichert: {fehler}') from None
        except OSError as fehler:
            raise Abgelehnt(500, f'Nicht gespeichert: {fehler}') from None
        finally:
            self._sperre.release()

    def zuruecknehmen(self) -> dict:
        """Das zuletzt in dieser Sitzung gespeicherte Foto wieder löschen."""
        with self._sperre:
            if not self.sitzung:
                raise Abgelehnt(409, 'In dieser Sitzung wurde noch kein Foto gespeichert')
            datei = self.sitzung[-1]
            try:
                bild_entfernen(self.bildsatz, datei)
            except (BildsatzFehler, OSError) as fehler:
                raise Abgelehnt(500, f'Nicht gelöscht: {fehler}') from None
            self.sitzung.pop()
            self._letzter_hash = None
            return {'ok': True, 'geloescht': datei, 'stand': stand(self.bildsatz, self.plan)}


def baue_bearbeiter(aufnahme: Aufnahme, gespraechig: bool = False):

    class Bearbeiter(Grundbearbeiter):

        def do_GET(self):                            # noqa: N802
            anfrage = urlsplit(self.path)
            if not aufnahme.passt(self.schluessel(anfrage)):
                self.text_antwort(403, 'Schlüssel fehlt. Bitte die Adresse aus dem Terminal verwenden.')
                return
            if anfrage.path == '/':
                try:
                    self.antwort(200, SEITE.read_bytes(), 'text/html; charset=utf-8')
                except OSError:
                    self.text_antwort(500, 'aufnehmen.html fehlt')
            elif anfrage.path == '/api/zustand':
                self.json_antwort(200, aufnahme.zustand())
            elif anfrage.path == '/live.jpg':
                letztes = aufnahme.eingang.letztes()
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
            if not aufnahme.passt(self.schluessel(anfrage)):
                self.ablehnen_ohne_inhalt(403, 'Schlüssel fehlt')
                return
            if anfrage.path not in ('/api/foto', '/api/zuruecknehmen'):
                self.ablehnen_ohne_inhalt(404, 'unbekannte Adresse')
                return
            try:
                eingabe = self.json_lesen()
                if anfrage.path == '/api/foto':
                    self.json_antwort(200, aufnahme.foto(eingabe))
                else:
                    self.json_antwort(200, aufnahme.zuruecknehmen())
            except Abgelehnt as fehler:
                self.json_antwort(fehler.status, {'fehler': fehler.meldung})

    Bearbeiter.gespraechig = gespraechig
    return Bearbeiter


# ---------------------------------------------------------------- Terminal

def eingabe_deuten(zeile: str, bisher: Optional[float]) -> Tuple[str, Optional[float]]:
    """Eine Terminalzeile deuten: ('ende' | 'foto' | 'fehler', Entfernung)."""
    text = zeile.strip().lower().replace(',', '.')
    if text in ('q', 'quit', 'ende'):
        return 'ende', bisher
    if not text:
        return 'foto', bisher
    if text.endswith('m'):
        text = text[:-1].strip()
    try:
        zahl = float(text)
    except ValueError:
        return 'fehler', bisher
    if zahl == 0:
        return 'foto', None
    if not MIN_ENTFERNUNG_M <= zahl <= MAX_ENTFERNUNG_M:
        return 'fehler', bisher
    return 'foto', round(zahl, 2)


def foto_ablegen(bildsatz: Bildsatz, eingang: Eingang, entfernung_m: Optional[float]) -> str:
    """Neuestes Bild speichern und eintragen. Gibt die Meldung fürs Terminal zurück."""
    daten = eingang.frisch()
    if daten is None:
        return ('Kein frisches Bild. Läuft die Kamera auf dem Jetson, und kommt '
                f'{STANDARD_THEMA} hier an?')
    bild = bild_hinzufuegen(bildsatz, daten, entfernung_m)
    wo = f'{entfernung_m:g} m'.replace('.', ',') if entfernung_m else 'ohne Gegenstand'
    anzahl = '1 Foto' if len(bildsatz.bilder) == 1 else f'{len(bildsatz.bilder)} Fotos'
    return f'gespeichert: {bild.datei} ({bild.breite} × {bild.hoehe}, {wo}); {anzahl} im Ordner'


def terminal_schleife(bildsatz: Bildsatz, eingang: Eingang, entfernung: Optional[float]) -> None:
    print('Eingabe = Foto · Zahl + Eingabe = Entfernung in m setzen und Foto · 0 = ohne Gegenstand · q = Ende')
    while True:
        wo = f'{entfernung:g} m'.replace('.', ',') if entfernung else 'ohne Gegenstand'
        try:
            zeile = input(f'[{wo}] > ')
        except EOFError:
            break
        zeichen, entfernung = eingabe_deuten(zeile, entfernung)
        if zeichen == 'ende':
            break
        if zeichen == 'fehler':
            print(f'Nicht verstanden. Entfernung zwischen {MIN_ENTFERNUNG_M} und {MAX_ENTFERNUNG_M} m, '
                  '0 für ohne Gegenstand, q für Ende.')
            continue
        try:
            print(foto_ablegen(bildsatz, eingang, entfernung))
        except (BildsatzFehler, OSError) as fehler:
            print(f'Nicht gespeichert: {fehler}')


# ---------------------------------------------------------------- ROS

def ros_abonnieren(thema: str, eingang: Eingang) -> Callable[[], None]:
    """Das Thema abonnieren und im Hintergrund lesen. Gibt das Beenden zurück."""
    import rclpy
    from rclpy.qos import QoSDurabilityPolicy, QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
    from sensor_msgs.msg import CompressedImage

    rclpy.init()
    knoten = rclpy.create_node('ki_sehen_aufnehmen')
    # Wie die Weitergabe sendet: nur das neueste Bild, ohne Nachlieferung.
    qos = QoSProfile(history=QoSHistoryPolicy.KEEP_LAST, depth=1,
                     reliability=QoSReliabilityPolicy.BEST_EFFORT,
                     durability=QoSDurabilityPolicy.VOLATILE)
    knoten.create_subscription(CompressedImage, thema, lambda nachricht: eingang.neu(nachricht.data), qos)
    faden = threading.Thread(target=rclpy.spin, args=(knoten,), daemon=True)
    faden.start()

    def beenden() -> None:
        knoten.destroy_node()
        rclpy.shutdown()

    return beenden


# ---------------------------------------------------------------- Start

def erwartet_lesen(text: str) -> Optional[Tuple[int, int]]:
    if text.lower() in ('egal', 'jede', 'beliebig'):
        return None
    teile = text.lower().replace('×', 'x').split('x')
    if len(teile) != 2 or not all(t.strip().isdigit() for t in teile):
        raise ValueError('--erwartet: BREITExHÖHE, z. B. 640x360, oder „egal“')
    return int(teile[0]), int(teile[1])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description='Fotos der Mastkamera aufnehmen (Stufe S-1).')
    p.add_argument('bildsatz', help='Zielordner außerhalb des Repositorys, z. B. ~/amadeus_bilder/s1')
    p.add_argument('--thema', default=STANDARD_THEMA, help=f'Vorgabe {STANDARD_THEMA}')
    p.add_argument('--adresse', default='127.0.0.1',
                   help='Vorgabe 127.0.0.1 (nur dieser Rechner); 0.0.0.0 macht die Seite im WLAN erreichbar, z. B. fürs Handy')
    p.add_argument('--port', type=int, default=STANDARD_PORT)
    p.add_argument('--plaetze', default=' '.join(f'{m:g}' for m in STANDARD_PLAETZE),
                   help='Entfernungen des Fotoplans in m (Vorgabe „1 1.5 2 2.5 3 3.5“)')
    p.add_argument('--je-platz', type=int, default=STANDARD_JE_PLATZ, help='Fotos mit Tasse je Platz (Vorgabe 20)')
    p.add_argument('--ohne', type=int, default=STANDARD_OHNE, help='Fotos ohne Tasse (Vorgabe 60)')
    p.add_argument('--erwartet', default='640x360', help='nötige Bildgröße (Vorgabe 640x360) oder „egal“')
    p.add_argument('--stand', action='store_true', help='nur zeigen, wie weit der Fotoplan ist (ohne ROS)')
    p.add_argument('--terminal', action='store_true', help='ohne Seite, nur mit Eingaben im Terminal')
    p.add_argument('--entfernung', type=float, help='nur mit --terminal: Entfernung für die ersten Fotos in m')
    p.add_argument('--gespraechig', action='store_true', help='jede Anfrage an die Seite melden')
    a = p.parse_args(argv)
    ordner = Path(a.bildsatz).expanduser()
    try:
        plan = Plan(plaetze_lesen(a.plaetze), a.je_platz, a.ohne)
        if plan.je_platz < 1 or plan.ohne < 0:
            raise ValueError('--je-platz mindestens 1, --ohne mindestens 0')
        erwartet = erwartet_lesen(a.erwartet)
        schreibbar_pruefen(ordner)
        bildsatz = lesen_oder_neu(ordner)
        zeichen, entfernung = eingabe_deuten('' if a.entfernung is None else str(a.entfernung), None)
        if zeichen == 'fehler':
            raise BildsatzFehler(f'--entfernung: {MIN_ENTFERNUNG_M} bis {MAX_ENTFERNUNG_M} m erwartet')
    except (BildsatzFehler, ValueError) as fehler:
        print(f'Fehler: {fehler}', file=sys.stderr)
        return 2
    if a.stand:
        print(stand_text(stand(bildsatz, plan)))
        return 0
    eingang = Eingang()
    try:
        beenden = ros_abonnieren(a.thema, eingang)
    except ImportError as fehler:
        print(f'Fehler: ROS 2 fehlt in dieser Umgebung ({fehler.name}). Bitte in der ROS-Umgebung '
              'des KI-Rechners starten.', file=sys.stderr)
        return 2
    print(f'Höre auf {a.thema}. Zielordner: {ordner}')
    try:
        if a.terminal:
            try:
                terminal_schleife(bildsatz, eingang, entfernung)
            except KeyboardInterrupt:
                pass
        else:
            aufnahme = Aufnahme(bildsatz, eingang, plan, erwartet=erwartet)
            try:
                server = ThreadingHTTPServer((a.adresse, a.port), baue_bearbeiter(aufnahme, a.gespraechig))
            except OSError as fehler:
                print(f'Fehler: {a.adresse}:{a.port} lässt sich nicht öffnen ({fehler}). '
                      'Läuft das Werkzeug schon? Sonst --port wählen.', file=sys.stderr)
                return 2
            server.daemon_threads = True
            signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
            print(stand_text(stand(bildsatz, plan)))
            print('Diese Adresse im Browser öffnen (am Rechner oder am Handy im selben WLAN):')
            print(f'  {adresse_fuer_menschen(a.adresse, a.port, aufnahme.schluessel)}')
            if a.adresse not in ('127.0.0.1', 'localhost'):
                print('Achtung: Die Seite ist im WLAN erreichbar. Live-Bild und Fotos gehen unverschlüsselt '
                      'durch das eigene WLAN.')
            print('Beenden mit Strg+C.', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
    finally:
        beenden()
    print(stand_text(stand(bildsatz, plan)))
    print(f'Weiter mit: python3 ki_sehen/werkzeuge/beschriften.py {ordner}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

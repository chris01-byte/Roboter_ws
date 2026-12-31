#!/usr/bin/env python3
"""Probe des Knopfs „Wohnung kartografieren“: App-Betrieb mit Kartierdienst, ohne Roboter.

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Stufe K-5, vor der ersten Fahrt gebaut). Läuft abgeschirmt wie
kartiersitzung_probe.py: eigenes temporäres Heimatverzeichnis, eigene
ROS-Domäne nur lokal, ohne Antrieb, ohne Laser.

Echt sind: ``app_betrieb.launch.py`` mit Kartenspeicher, Raumspeicher und dem
Kartierdienst (``kartierdienst.py``), dessen Prüfung des Netzes
(``kartiersitzung.py --vor-start --dauerteil``), ``--zustand``,
``--speichern``, die Vorprüfung der Fassung (``--dauerteil``), „Karte
ansehen“ mit dem echten Kartenserver (``app_dienste:=false``) und
``slam_toolbox`` mit der Einstellung der Handkartierung.

Gespielt sind die Geräte (wie in kartiersitzung_probe.py: Wohnung,
Fernbedienung, Laser, Kreisel, Radsensoren) und die App: Die Probe sendet die
Befehle der App auf ``/kartierdienst/command_json`` und liest den Status. Den
Antrieb spielt ein Stellvertreter; der Kartierdienst startet die Sitzung
deshalb mit ``antrieb_erlaubt:=true``, gefahren wird nur in der gespielten
Welt. Statt der Startskripte (die Geräte und das ros2-Kommando brauchen)
startet er die Probe selbst (``--sitzung`` bzw. ``--karte``), über die nur
für Proben gedachten Startargumente ``probe_*_befehl``.

Ablauf wie in der App: Bereit → „Starten“ ohne Bestätigung abgelehnt →
„Starten“ → Kreisel misst → „Bereit zum Fahren“ → Runde fahren → „Fertig“ →
Karte bereit, gleicher Fingerabdruck, Raum anlegen → „Karte schließen“ →
nochmals „Starten“ und „Abbrechen“ → App-Betrieb mit einem SIGINT beenden,
nichts übrig.

Aufruf: python3 tools/kartierung/kartierdienst_probe.py
Rückgabe 0 = wie erwartet, 1 = Abweichung, 2 = es läuft schon etwas,
3 = Umgebung fehlt.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'tools' / 'simulation', REPO / 'src' / 'amadeus_map_identity',
              REPO / 'src' / 'robot_map_manager'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402
import kartiersitzung_probe as sitzungsprobe  # noqa: E402

APP_BETRIEB = REPO / 'src' / 'robot_bringup' / 'launch' / 'app_betrieb.launch.py'
KARTE_ANSEHEN = REPO / 'src' / 'robot_bringup' / 'launch' / 'karte_ansehen.launch.py'
PAKETE = sitzungsprobe.PAKETE + ('rosbridge_server',)


class ProbeFehler(Exception):
    pass


# ---------------------------------------------------------------------------
#  Gespielte Startskripte (der Kartierdienst ruft sie mit MODUS LOG bzw.
#  AUSWAHL LOG auf und wartet auf die Zeile „PID …“)
# ---------------------------------------------------------------------------

def gespielte_sitzung(modus: str, log: Path) -> int:
    """Wie start_kartiersitzung.sh --dauerteil, mit gespielten Geräten."""
    import rclpy
    ordner = log.parent
    werkzeug = HIER / 'kartiersitzung.py'
    lauf = subprocess.run([sys.executable, str(werkzeug), '--vor-start', '--dauerteil',
                           '--sekunden', '3'], capture_output=True, text=True)
    print(lauf.stdout.strip(), flush=True)
    if lauf.returncode != 0:
        return lauf.returncode
    sitzung = sitzungsprobe.Sitzung(ordner, dict(os.environ))
    rclpy.init()
    try:
        sitzung.starte('scan_vereinheitlichen',
                       [sitzungsprobe._programm('amadeus_lidar_bringup', 'scan_vereinheitlichen')])
        sitzung.starte('slam_toolbox', [
            sitzungsprobe._programm('slam_toolbox', 'async_slam_toolbox_node'), '--ros-args',
            '-r', '__node:=slam_toolbox', '--params-file', str(sitzungsprobe.BASIS),
            '--params-file', str(sitzungsprobe.EINSTELLUNG), '-p',
            'scan_topic:=/scan_normiert'])
        print(f'slam_toolbox: {sitzungsprobe._lebenszyklus(dict(os.environ))}', flush=True)
        sitzung.starte('welt', [sys.executable, str(HIER / 'kartiersitzung_probe.py'), '--welt',
                                str(ordner)])
        print(f'Gespielte Kartiersitzung {modus}', flush=True)
        print(f'PID {os.getpid()} (gespielte Sitzung)', flush=True)
        halt = []
        signal.signal(signal.SIGINT, lambda *_: halt.append(1))
        while not halt:
            time.sleep(0.2)
    finally:
        haengt = sitzung.beenden()
        if rclpy.ok():
            rclpy.shutdown()
    print('beendet' + (f'; reagiert nicht: {haengt}' if haengt else ''), flush=True)
    return 1 if haengt else 0


def gespielte_karte(auswahl: str, log: Path) -> int:
    """Wie start_karte_ansehen.sh --dauerteil: prüfen, dann Karte ansehen ohne App-Dienste."""
    from karte_ansehen_probe import LAUNCH_STARTER
    heim = Path.home() / '.local/share/amadeus'
    try:
        zeilen = pruefen.pruefe(auswahl, heim / 'maps', heim / 'semantic_maps',
                                dauerteil=True)
    except pruefen.Abbruch as fehler:
        print(f'ABBRUCH: {fehler}', flush=True)
        return fehler.code
    print('\n'.join(zeilen), flush=True)
    karte = zeilen[-1].split(' ', 1)[1]
    print(f'PID {os.getpid()} (Karte ansehen)', flush=True)
    ausgabe = os.open(str(log), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.dup2(ausgabe, 1)
    os.dup2(ausgabe, 2)
    os.execv(sys.executable, [sys.executable, '-c', LAUNCH_STARTER, str(KARTE_ANSEHEN),
                              f'karte:={karte}', 'app_dienste:=false'])
    return 0   # nicht erreicht


# ---------------------------------------------------------------------------
#  Die gespielte App
# ---------------------------------------------------------------------------

class App:
    """Sendet Befehle wie die App und liest den Status des Kartierdienstes."""

    def __init__(self):
        import rclpy
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from std_msgs.msg import String
        self.rclpy, self.String = rclpy, String
        self.knoten = rclpy.create_node('kartierdienst_probe_app')
        self.status = None
        self.zustaende = []
        fest = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.knoten.create_subscription(String, '/kartierdienst/status_json', self._status, fest)
        self.befehle = self.knoten.create_publisher(String, '/kartierdienst/command_json', 10)
        self.nummer = 0

    def _status(self, nachricht):
        self.status = json.loads(nachricht.data)
        if not self.zustaende or self.zustaende[-1] != self.status['zustand']:
            self.zustaende.append(self.status['zustand'])

    def warte(self, bedingung, sekunden, was):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self.rclpy.spin_once(self.knoten, timeout_sec=0.2)
            if self.status is not None and bedingung(self.status):
                return self.status
        zuletzt = self.status or {}
        raise ProbeFehler(f'Zeit abgelaufen: {was} (zuletzt: {zuletzt.get("zustand")}: '
                          f'{zuletzt.get("text")})')

    def sende(self, befehl, sekunden=120, **mehr) -> dict:
        """Befehl senden, bis die Antwort mit derselben request_id im Status steht."""
        self.nummer += 1
        anfrage = f'probe-{self.nummer}'
        daten = json.dumps(dict({'command': befehl, 'request_id': anfrage}, **mehr))
        ende = time.monotonic() + sekunden
        naechste = 0.0
        while time.monotonic() < ende:
            if time.monotonic() >= naechste:   # wie die App bei Verbindungsproblemen
                self.befehle.publish(self.String(data=daten))
                naechste = time.monotonic() + 5.0
            self.rclpy.spin_once(self.knoten, timeout_sec=0.2)
            antwort = (self.status or {}).get('antwort') or {}
            if antwort.get('request_id') == anfrage:
                return antwort
        raise ProbeFehler(f'keine Antwort auf {befehl}')

    def schliessen(self):
        self.knoten.destroy_node()


def _sitzungsordner(heim: Path) -> Path:
    ordner = sorted((heim / '.local/share/amadeus/kartierdienst').iterdir())
    if not ordner:
        raise ProbeFehler('kein Ordner des Kartierdienstes')
    return ordner[-1]


def ablauf(ordner: Path, heim: Path, umgebung: dict, zeilen: list) -> None:
    from karte_ansehen_probe import LAUNCH_STARTER, Beobachter, _upsert, _eskalationen
    python = sys.executable
    protokoll = (ordner / 'app_betrieb.log').open('w')
    betrieb = subprocess.Popen(
        [python, '-c', LAUNCH_STARTER, str(APP_BETRIEB), 'antrieb_erlaubt:=true',
         'rosbridge_address:=127.0.0.1',
         f'rosbridge_port:={random.SystemRandom().randint(19200, 19299)}',
         f'probe_sitzung_befehl:={python} {Path(__file__).resolve()} --sitzung',
         f'probe_karte_befehl:={python} {Path(__file__).resolve()} --karte'],
        env=umgebung, stdin=subprocess.DEVNULL, stdout=protokoll, stderr=subprocess.STDOUT)
    app = App()
    fehler = None
    try:
        s = app.warte(lambda s: s['zustand'] == 'bereit', 60, 'Kartierdienst bereit')
        zeilen.append(f'App-Betrieb: Kartierdienst „{s["text"]}“ (Antrieb: {s["antrieb"]}, '
                      f'erlaubt: {s["erlaubt"]})')
        a = app.sende('starten')
        zeilen.append(f'Starten ohne Bestätigung: {"angenommen" if a["ok"] else "abgelehnt"} '
                      f'– {a["message"]}')
        if a['ok']:
            raise ProbeFehler('Start ohne bestätigten Stillstand angenommen')
        a = app.sende('starten', steht_still=True)
        zeilen.append(f'Starten: {a["message"]}')
        if not a['ok']:
            raise ProbeFehler(f'Starten abgelehnt: {a["message"]}')
        s = app.warte(lambda s: s['zustand'] in ('kartiert', 'fehler'), 150,
                      'Bereit zum Fahren')
        if s['zustand'] != 'kartiert' or not s['bereit_zum_fahren']:
            raise ProbeFehler(f'nicht bereit: {s["text"]}')
        zeilen.append(f'Kartierdienst: „{s["text"]}“')
        zeilen += ['  Prüfung: ' + z for z in s['pruefung'][-12:]]
        sitzung = _sitzungsordner(heim)
        (sitzung / 'los').write_text('')
        _warte_datei(sitzung / 'welt_fertig.json', 420)
        runde = json.loads((sitzung / 'welt_fertig.json').read_text())
        zeilen.append(f'Runde: {runde["weg_m"]:.1f} m in {runde["dauer_s"]:.0f} s'
                      + (', KOLLISION' if runde['kollision'] else ''))
        time.sleep(4.0)
        a = app.sende('fertig')
        zeilen.append(f'Fertig: {a["message"]}')
        if not a['ok']:
            raise ProbeFehler(f'Fertig fehlgeschlagen: {a["message"]}')
        s = app.warte(lambda s: s['zustand'] == 'karte', 30, 'Karte bereit')
        zeilen.append(f'Kartierdienst: „{s["text"]}“ (erlaubt: {s["erlaubt"]})')
        fassung = pruefen.waehle(s['fassung'], heim / '.local/share/amadeus/maps')
        v = sitzungsprobe.vergleiche(fassung.ordner)
        zeilen.append(f'Vergleich mit der gespielten Wohnung: {v["wandnah"] * 100:.1f} % '
                      f'wandnah, Abdeckung {v["abdeckung"] * 100:.1f} %, Tür '
                      + ('frei' if v['tuer_frei'] else 'NICHT frei'))
        beob = Beobachter()
        try:
            erwartet = fassung.fingerabdruck
            beob.warte(lambda: beob.karte is not None and beob.zusammenfassung().get(
                'fingerprint') == erwartet, 40, 'Kartenspeicher sieht die bereitgestellte Karte')
            eigen = beob.veroeffentlichter_abdruck()
            zeilen.append(f'Karte bereitgestellt: gespeichert {erwartet[:12]}, aus /map '
                          f'{eigen[:12]}')
            if eigen != erwartet:
                raise ProbeFehler('Fingerabdruck nach dem Bereitstellen weicht ab')
            if not beob.semantik().get('editable'):
                beob.warte(lambda: beob.karten_antworten.get('probe-liste'), 20, 'Liste',
                           lambda: beob.sende(beob.karten_befehl, {
                               'command': 'list', 'name': fassung.name,
                               'request_id': 'probe-liste'}))
            sem = beob.warte(lambda: beob.semantik() if beob.semantik().get('editable') and (
                beob.semantik().get('map_ref') or {}).get('fingerprint') == erwartet else None,
                20, 'Raumspeicher bindet die neue Karte')
            befehl = _upsert(erwartet, sem.get('revision'), 1)
            beob.warte(lambda: any(r.get('name') == 'Probe' for r in beob.semantik().get(
                'rooms') or []), 20, 'Raum angelegt',
                lambda: beob.sende(beob.raum_befehl, befehl))
            zeilen.append('Raum „Probe“ auf der neuen Karte angelegt')
        finally:
            beob.schliessen()
        a = app.sende('karte_schliessen')
        s = app.warte(lambda s: s['zustand'] == 'bereit', 40, 'nach Karte schließen bereit')
        zeilen.append(f'Karte schließen: {a["message"]} → „{s["text"]}“')
        a = app.sende('starten', steht_still=True)
        app.warte(lambda s: s['zustand'] == 'startet', 30, 'zweiter Start')
        a = app.sende('abbrechen')
        s = app.warte(lambda s: s['zustand'] == 'bereit', 40, 'nach Abbrechen bereit')
        zeilen.append(f'Nochmals starten, dann Abbrechen: {a["message"]} → „{s["text"]}“')
        zeilen.append('Zustände: ' + ' → '.join(app.zustaende))
    except BaseException as f:
        fehler = f
        raise
    finally:
        app.schliessen()
        if betrieb.poll() is None:
            betrieb.send_signal(signal.SIGINT)
            try:
                betrieb.wait(timeout=150)
            except subprocess.TimeoutExpired:
                text = f'App-Betrieb (PID {betrieb.pid}) reagiert nicht auf SIGINT'
                if fehler is None:
                    raise ProbeFehler(text)
                zeilen.append('Außerdem: ' + text)
        protokoll.close()
        rest = pruefen.laufende()
        sigterm = _eskalationen(ordner / 'app_betrieb.log')
        sigkill = _eskalationen(ordner / 'app_betrieb.log', 'SIGKILL')
        if (rest or sigkill) and fehler is None:
            raise ProbeFehler('nach dem Beenden: ' + '; '.join(rest) +
                              (f'; SIGKILL {sigkill}' if sigkill else ''))
        zeilen.append(f'App-Betrieb beendet mit einem SIGINT, nichts übrig (SIGTERM-Nachhilfe: '
                      f'{sigterm})')


def _warte_datei(pfad: Path, sekunden: float):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if pfad.exists():
            return
        time.sleep(0.5)
    raise ProbeFehler(f'Zeit abgelaufen: {pfad.name}')


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 3 and argv[0] == '--sitzung':
        return gespielte_sitzung(argv[1], Path(argv[2]))
    if len(argv) == 3 and argv[0] == '--karte':
        return gespielte_karte(argv[1], Path(argv[2]))
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
        import launch  # noqa: F401
        import numpy  # noqa: F401
        import rclpy
    except ImportError as fehler:
        print(f'ABBRUCH: ROS-Umgebung oder numpy fehlt ({fehler}).')
        return 3
    for paket in PAKETE:
        try:
            get_package_prefix(paket)
        except PackageNotFoundError:
            print(f'ABBRUCH: Paket {paket} fehlt in der geladenen Umgebung.')
            return 3
    andere = pruefen.laufende()
    if andere:
        print('ABBRUCH: es läuft schon etwas:\n  ' + '\n  '.join(andere))
        return 2
    ordner = Path(tempfile.mkdtemp(prefix='kartierdienst_probe_'))
    heim = ordner / 'heim'
    (heim / '.local/share/amadeus/maps').mkdir(parents=True)
    domaene = str(random.SystemRandom().randint(215, 232))
    umgebung = dict(os.environ, HOME=str(heim), ROS_DOMAIN_ID=domaene,
                    ROS_LOCALHOST_ONLY='1', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                    PYTHONUNBUFFERED='1')
    umgebung.pop('CYCLONEDDS_URI', None)
    for schluessel in ('ROS_DOMAIN_ID', 'ROS_LOCALHOST_ONLY', 'ROS_AUTOMATIC_DISCOVERY_RANGE',
                       'HOME'):
        os.environ[schluessel] = umgebung[schluessel]
    os.environ.pop('CYCLONEDDS_URI', None)
    zeilen = [f'Probe in {ordner} (Domäne {domaene}, nur lokal, gespielte Geräte und App)']
    rclpy.init()
    ergebnis = 0
    try:
        ablauf(ordner, heim, umgebung, zeilen)
        zeilen.append('ERGEBNIS: wie erwartet')
    except (ProbeFehler, pruefen.Abbruch, subprocess.TimeoutExpired) as fehler:
        zeilen.append(f'ERGEBNIS: Abweichung – {fehler} (Protokolle in {ordner})')
        ergebnis = 1
    except Exception as fehler:  # noqa: BLE001 - Probe meldet jeden Fehler lesbar
        zeilen.append(f'ERGEBNIS: Abweichung – {type(fehler).__name__}: {fehler} '
                      f'(Protokolle in {ordner})')
        ergebnis = 1
    finally:
        rclpy.shutdown()
    print('\n'.join(zeilen))
    if ergebnis == 0 and '--behalten' not in argv:
        shutil.rmtree(ordner, ignore_errors=True)
    return ergebnis


if __name__ == '__main__':
    sys.exit(main())

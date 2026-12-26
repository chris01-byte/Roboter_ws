"""Tests für kartierdienst.py (Ablauf ohne ROS, mit gespielten Werkzeugen).

Die echte Kette (App-Betrieb, Kartiersitzung, Speichern, Karte ansehen) prüft
kartierdienst_probe.py.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HIER = Path(__file__).resolve().parent
if str(HIER) not in sys.path:
    sys.path.insert(0, str(HIER))

import kartierdienst as kd  # noqa: E402


class Prozess:
    def __init__(self, pid):
        self.pid = pid
        self.returncode = None

    def poll(self):
        return self.returncode


class Gespielt:
    """Gespielte Werkzeuge: zählt, was der Dienst tut."""

    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.uebrig_liste = []
        self.zustaende = []          # Folge der Antworten von --zustand
        self.gespeichert = 'wohnung/20261205T120000000000Z-0123456789ab'
        self.start_fehler = None
        self.start_laeuft_noch = False   # Zeitüberschreitung, SIGINT gesendet, lebt noch
        self.karte_fehler = None
        self.beenden_ok = True
        self.signale = []
        self.starts = []
        self.pid = 1000

    def _kind(self, art):
        self.pid += 1
        return kd.Kind(art, Prozess(self.pid), self.tmp, self.tmp / f'{art}_start.txt')

    def starte_sitzung(self, antrieb):
        self.starts.append(('sitzung', antrieb))
        if self.start_fehler:
            raise kd.Fehler(self.start_fehler)
        if self.start_laeuft_noch:
            kind = self._kind('sitzung')
            kind.signal_gesendet = True
            self.signale.append(kind.pid)
            raise kd.Fehler('Start meldete sich nicht; reagiert nicht auf SIGINT', kind)
        return self._kind('sitzung')

    def starte_karte(self, auswahl, ordner=None):
        self.starts.append(('karte', auswahl))
        if self.karte_fehler:
            raise kd.Fehler(self.karte_fehler)
        return self._kind('karte')

    def lebt(self, kind):
        return kind.prozess.returncode is None

    def beenden(self, kind):
        self.signale.append(kind.pid)
        if not self.beenden_ok:
            return False, f'{kind.art} (PID {kind.pid}) reagiert nicht auf SIGINT'
        kind.prozess.returncode = 0
        return True, 'beendet'

    def zustand(self, antrieb):
        if self.zustaende:
            return self.zustaende.pop(0)
        return True, ['BEREIT']

    def speichern(self):
        if self.gespeichert is None:
            return None, ['NICHT GESPEICHERT: kein Kartenspeicher']
        return self.gespeichert, [f'GESPEICHERT {self.gespeichert}']

    def uebrig(self):
        return list(self.uebrig_liste)


class Uhr:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class DienstTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.w = Gespielt(Path(self._tmp.name))
        self.uhr = Uhr()
        self.meldungen = []

    def tearDown(self):
        self._tmp.cleanup()

    def dienst(self, antrieb=False):
        d = kd.Dienst(self.w, antrieb, uhr=self.uhr)
        d.melder = lambda: self.meldungen.append(d.zustand)
        return d

    def befehl(self, d, befehl, nummer=[0], **mehr):
        nummer[0] += 1
        return d.befehl(dict({'command': befehl, 'request_id': f'app-{nummer[0]}'}, **mehr))

    def bis_bereit(self, d):
        self.uhr.t += kd.ERSTE_PRUEFUNG_S + 1
        d.takt()

    def test_ganzer_ablauf(self):
        d = self.dienst()
        self.assertEqual(d.zustand, 'bereit')
        self.assertEqual(d.erlaubt(), ['starten'])
        a = self.befehl(d, 'starten', steht_still=True)
        self.assertTrue(a['ok'], a)
        self.assertEqual(self.w.starts, [('sitzung', False)])
        self.assertEqual(d.zustand, 'startet')
        self.assertEqual(d.erlaubt(), ['abbrechen'])
        # erste Prüfung erst nach ERSTE_PRUEFUNG_S (Kreisel)
        self.assertFalse(d.takt())
        self.w.zustaende = [(False, ['NICHT BEREIT: Kreisel noch nicht bereit'])]
        self.bis_bereit(d)
        self.assertEqual(d.zustand, 'startet')
        self.assertIn('Kreisel', d.text())
        self.uhr.t += kd.PRUEFEN_BEIM_START_S + 1
        self.assertTrue(d.takt())
        self.assertEqual(d.zustand, 'kartiert')
        self.assertTrue(d.bereit_zum_fahren)
        self.assertEqual(d.erlaubt(), ['fertig', 'abbrechen'])
        self.assertIn('ohne Antrieb', d.text())
        a = self.befehl(d, 'fertig')
        self.assertTrue(a['ok'], a)
        self.assertEqual(d.zustand, 'karte')
        self.assertEqual(d.fassung, self.w.gespeichert)
        self.assertEqual(self.w.starts[-1], ('karte', self.w.gespeichert))
        self.assertEqual(len(self.w.signale), 1)          # genau ein SIGINT an die Sitzung
        self.assertEqual(d.erlaubt(), ['starten', 'karte_schliessen'])
        self.assertIn('Räume benennen', d.text())
        # Zwischenzustände wurden sofort gemeldet
        for zustand in ('startet', 'kartiert', 'speichert', 'beendet', 'stellt_bereit', 'karte'):
            self.assertIn(zustand, self.meldungen)
        a = self.befehl(d, 'karte_schliessen')
        self.assertTrue(a['ok'])
        self.assertEqual(d.zustand, 'bereit')
        self.assertEqual(len(self.w.signale), 2)

    def test_starten_braucht_bestaetigten_stillstand(self):
        d = self.dienst()
        for wert in (None, False, 'ja', 1):
            a = d.befehl({'command': 'starten', 'request_id': f'x{wert}', 'steht_still': wert})
            self.assertFalse(a['ok'])
            self.assertIn('stillsteht', a['message'])
        self.assertEqual(self.w.starts, [])

    def test_antrieb_bestimmt_nicht_die_app(self):
        d = self.dienst(antrieb=False)
        self.befehl(d, 'starten', steht_still=True, antrieb=True)
        self.assertEqual(self.w.starts, [('sitzung', False)])
        d2 = self.dienst(antrieb=True)
        self.befehl(d2, 'starten', steht_still=True)
        self.assertEqual(self.w.starts[-1], ('sitzung', True))
        self.bis_bereit(d2)
        self.assertIn('Bereit zum Fahren', d2.text())

    def test_wiederholte_anfrage_startet_nicht_doppelt(self):
        d = self.dienst()
        a1 = d.befehl({'command': 'starten', 'request_id': 'gleich', 'steht_still': True})
        a2 = d.befehl({'command': 'starten', 'request_id': 'gleich', 'steht_still': True})
        self.assertEqual(a1, a2)
        self.assertEqual(len(self.w.starts), 1)
        a3 = self.befehl(d, 'starten', steht_still=True)
        self.assertFalse(a3['ok'])
        self.assertEqual(len(self.w.starts), 1)

    def test_ungueltige_befehle(self):
        d = self.dienst()
        self.assertFalse(d.befehl('kein objekt')['ok'])
        self.assertFalse(d.befehl({'command': 'starten'})['ok'])
        self.assertFalse(d.befehl({'command': 'starten', 'request_id': 'a b'})['ok'])
        self.assertFalse(self.befehl(d, 'fahren')['ok'])
        self.assertFalse(self.befehl(d, 'fertig')['ok'])          # nichts läuft
        self.assertTrue(self.befehl(d, 'status')['ok'])
        self.assertEqual(self.w.starts, [])

    def test_laeuft_schon_etwas(self):
        self.w.uebrig_liste = ['PID 5: slam_toolbox']
        d = self.dienst()
        self.assertEqual(d.zustand, 'fehler')
        self.assertIn('slam_toolbox', d.text())
        a = self.befehl(d, 'starten', steht_still=True)
        self.assertFalse(a['ok'])
        self.assertEqual(self.w.starts, [])
        self.w.uebrig_liste = []
        self.assertTrue(self.befehl(d, 'starten', steht_still=True)['ok'])

    def test_start_abgebrochen(self):
        self.w.start_fehler = 'Start abgebrochen (Rückgabe 2): VOR DEM START: NICHT FREI'
        d = self.dienst()
        a = self.befehl(d, 'starten', steht_still=True)
        self.assertFalse(a['ok'])
        self.assertEqual(d.zustand, 'fehler')
        self.assertIn('NICHT FREI', d.text())
        self.assertEqual(d.erlaubt(), ['starten'])

    def test_speichern_fehlgeschlagen_sitzung_laeuft_weiter(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        self.bis_bereit(d)
        self.w.gespeichert = None
        a = self.befehl(d, 'fertig')
        self.assertFalse(a['ok'])
        self.assertEqual(d.zustand, 'kartiert')
        self.assertEqual(self.w.signale, [])

    def test_abbrechen_beendet_ohne_speichern(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        a = self.befehl(d, 'abbrechen')
        self.assertTrue(a['ok'])
        self.assertEqual(d.zustand, 'bereit')
        self.assertEqual(len(self.w.signale), 1)
        self.assertNotIn('karte', [s[0] for s in self.w.starts])

    def test_reagiert_nicht_kein_zweites_signal(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        self.w.beenden_ok = False
        a = self.befehl(d, 'abbrechen')
        self.assertFalse(a['ok'])
        self.assertEqual(d.zustand, 'fehler')
        self.assertEqual(d.erlaubt(), [])
        self.assertFalse(self.befehl(d, 'abbrechen')['ok'])
        self.assertEqual(len(self.w.signale), 1)
        # endet er später von selbst, geht es weiter
        d.kind.prozess.returncode = -2
        self.assertTrue(d.takt())
        self.assertEqual(d.erlaubt(), ['starten'])

    def test_herunterfahren_sendet_kein_zweites_signal(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        self.w.beenden_ok = False
        self.assertFalse(self.befehl(d, 'abbrechen')['ok'])
        text = d.herunterfahren()
        self.assertIn('kein weiteres Signal', text)
        self.assertEqual(len(self.w.signale), 1)

    def test_fertig_sitzung_endet_spaeter_dann_wird_bereitgestellt(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        self.bis_bereit(d)
        self.w.beenden_ok = False
        self.assertFalse(self.befehl(d, 'fertig')['ok'])
        self.assertEqual(d.zustand, 'fehler')
        self.assertEqual(d.erlaubt(), [])
        self.assertEqual(d.fassung, self.w.gespeichert)
        d.kind.prozess.returncode = -2               # endet doch noch nach dem SIGINT
        self.assertTrue(d.takt())
        self.assertEqual(d.zustand, 'karte')
        self.assertNotIn('unerwartet', d.text())
        self.assertEqual(self.w.starts[-1], ('karte', self.w.gespeichert))
        self.assertEqual(len(self.w.signale), 1)

    def test_start_zeitueberschreitung_der_start_bleibt_bekannt(self):
        d = self.dienst()
        self.w.start_laeuft_noch = True
        a = self.befehl(d, 'starten', steht_still=True)
        self.assertFalse(a['ok'])
        self.assertEqual(d.zustand, 'fehler')
        self.assertEqual(d.erlaubt(), [])              # nichts Neues, solange er lebt
        self.assertEqual(d.status()['laeuft']['art'], 'sitzung')
        self.assertIn('kein weiteres Signal', d.herunterfahren())
        self.assertEqual(len(self.w.signale), 1)
        d.kind.prozess.returncode = 130
        self.assertTrue(d.takt())
        self.assertEqual(d.zustand, 'bereit')
        self.assertEqual(d.erlaubt(), ['starten'])

    def test_sitzung_endet_unerwartet(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        d.kind.prozess.returncode = 1
        self.assertTrue(d.takt())
        self.assertEqual(d.zustand, 'fehler')
        self.assertIn('unerwartet beendet', d.text())

    def test_spaeter_nicht_mehr_bereit_wird_gemeldet(self):
        d = self.dienst(antrieb=True)
        self.befehl(d, 'starten', steht_still=True)
        self.bis_bereit(d)
        self.w.zustaende = [(False, ['NICHT BEREIT: fremder Sender auf /cmd_vel: x'])]
        self.uhr.t += kd.PRUEFEN_BEIM_KARTIEREN_S + 1
        d.takt()
        self.assertEqual(d.zustand, 'kartiert')
        self.assertFalse(d.bereit_zum_fahren)
        self.assertIn('Achtung: NICHT BEREIT: fremder Sender', d.text())
        self.assertEqual(self.w.signale, [])          # kein Aufseher: meldet nur

    def test_starten_aus_karte_schliesst_erst_die_karte(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        self.bis_bereit(d)
        self.befehl(d, 'fertig')
        self.assertEqual(d.zustand, 'karte')
        self.befehl(d, 'starten', steht_still=True)
        self.assertEqual(d.zustand, 'startet')
        self.assertEqual(len(self.w.signale), 2)

    def test_herunterfahren_beendet_den_start(self):
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        self.assertIsNotNone(d.herunterfahren())
        self.assertEqual(len(self.w.signale), 1)
        self.assertIsNone(d.herunterfahren())

    def test_status_ist_json_tauglich(self):
        import json
        d = self.dienst()
        self.befehl(d, 'starten', steht_still=True)
        daten = json.loads(json.dumps(d.status()))
        for schluessel in ('version', 'zustand', 'text', 'antrieb', 'bereit_zum_fahren',
                           'erlaubt', 'pruefung', 'fassung', 'fehler', 'antwort', 'laeuft'):
            self.assertIn(schluessel, daten)
        self.assertEqual(daten['laeuft']['art'], 'sitzung')


class EchteWerkzeugeTest(unittest.TestCase):
    def test_start_wartet_auf_pid_zeile_und_beendet_mit_einem_sigint(self):
        with tempfile.TemporaryDirectory() as tmp:
            skript = Path(tmp) / 'sitzung.sh'
            skript.write_text('#!/bin/bash\necho "Prüfung in Ordnung"\necho "PID $$ (x)"\n'
                              'trap "echo SIGINT >> $2.signal; exit 0" INT\n'
                              'while true; do sleep 0.1; done\n')
            w = kd.EchteWerkzeuge(Path(tmp) / 'dienst', sitzung_befehl=f'bash {skript}')
            kind = w.starte_sitzung(False)
            self.assertTrue(w.lebt(kind))
            ok, _ = w.beenden(kind)
            self.assertTrue(ok)
            signal_datei = Path(str(kind.ordner / 'sitzung.log') + '.signal')
            self.assertEqual(signal_datei.read_text().strip(), 'SIGINT')

    def test_start_abgebrochen_liefert_die_letzten_zeilen(self):
        with tempfile.TemporaryDirectory() as tmp:
            skript = Path(tmp) / 'sitzung.sh'
            skript.write_text('#!/bin/bash\necho "VOR DEM START: NICHT FREI – x"\nexit 2\n')
            w = kd.EchteWerkzeuge(Path(tmp) / 'dienst', sitzung_befehl=f'bash {skript}')
            with self.assertRaises(kd.Fehler) as fall:
                w.starte_sitzung(True)
            self.assertIn('Rückgabe 2', str(fall.exception))
            self.assertIn('NICHT FREI', str(fall.exception))

    def test_echter_befehl_nutzt_die_skripte(self):
        quelle = (HIER / 'kartierdienst.py').read_text()
        self.assertIn("['bash', str(HIER / 'start_kartiersitzung.sh'), modus, '--steht-still',\n"
                      "                   '--dauerteil'", quelle)
        self.assertIn("['bash', str(HIER / 'start_karte_ansehen.sh'), '--dauerteil'", quelle)
        self.assertIn('start_new_session=True', quelle)
        self.assertNotIn('cmd_vel', quelle.replace('nie Fahrbefehle', ''))

    def test_speichern_nur_die_gezeigte_karte(self):
        w = kd.EchteWerkzeuge(Path(tempfile.gettempdir()))
        gut = ['GESPEICHERT wohnung/v1', 'Größe …',
               'Die gespeicherte Fassung ist die Karte, die gerade gezeigt wird.']
        w._werkzeug = lambda argumente, sekunden=60.0: (0, gut)
        self.assertEqual(w.speichern()[0], 'wohnung/v1')
        anders = ['GESPEICHERT wohnung/v2', 'Hinweis: Die Karte hat sich um das Speichern herum '
                  'verändert (Amadeus bewegt?).']
        w._werkzeug = lambda argumente, sekunden=60.0: (0, anders)
        auswahl, zeilen = w.speichern()
        self.assertIsNone(auswahl)
        self.assertIn('nicht die gezeigte Karte', zeilen[-1])
        w._werkzeug = lambda argumente, sekunden=60.0: (1, ['NICHT GESPEICHERT: x'])
        self.assertIsNone(w.speichern()[0])

    def _attrappen(self, tmp: Path, vor_start_s: float = 0.0) -> dict:
        """ros2 und python3 als Attrappen; die echten Startskripte laufen."""
        bin_ = tmp / 'bin'
        bin_.mkdir()
        (bin_ / 'ros2').write_text(
            '#!/bin/bash\n'
            'if [ "$1" = pkg ]; then echo "$ATTRAPPE/prefix"; exit 0; fi\n'
            'if [ "$1" = launch ]; then echo "$*" >> "$ATTRAPPE/gestartet"\n'
            '  trap \'echo SIGINT >> "$ATTRAPPE/signale"; exit 0\' INT\n'
            '  while true; do sleep 0.05; done; fi\n'
            'exit 1\n')
        (bin_ / 'python3').write_text(
            '#!/bin/bash\n'
            'case "$*" in\n'
            '  *karte_ansehen_pruefen.py*) echo "Fingerabdruck: abc"; '
            'echo "KARTE $ATTRAPPE/karte.yaml"; exit 0 ;;\n'
            '  *--vor-start*) sleep "$VOR_START_S"; echo "VOR DEM START: frei"; exit 0 ;;\n'
            '  *--vorpruefung*) echo "VORPRÜFUNG: in Ordnung"; exit 0 ;;\n'
            'esac\nexit 3\n')
        for datei in bin_.iterdir():
            datei.chmod(0o755)
        (tmp / 'karte.yaml').write_text('image: karte.pgm\n')
        import os
        return dict(os.environ, PATH=f'{bin_}:' + os.environ.get('PATH', ''),
                    ATTRAPPE=str(tmp), VOR_START_S=str(vor_start_s))

    def _mit_umgebung(self, umgebung):
        import os
        alt = dict(os.environ)
        os.environ.clear()
        os.environ.update(umgebung)
        return alt

    def test_echte_startskripte_melden_ihre_pid(self):
        # „Fertig“ wartet auf die PID-Zeile von start_karte_ansehen.sh (fehlte bis
        # zur Gegenprüfung vom 05.12.2026: jedes „Fertig“ wäre am Jetson gescheitert).
        import os
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            alt = self._mit_umgebung(self._attrappen(tmp))
            w = kd.EchteWerkzeuge(tmp / 'dienst')
            kinder = []
            try:
                # nacheinander: jeder Start wird beendet, bevor der nächste beginnt
                for starte in (lambda: w.starte_sitzung(False),
                               lambda: w.starte_karte('wohnung/v1')):
                    kind = starte()
                    kinder.append(kind)
                    self.assertTrue(w.lebt(kind))
                    ok, _ = w.beenden(kind)
                    self.assertTrue(ok)
                    self.assertEqual(kind.prozess.returncode, 0)
            finally:
                os.environ.clear()
                os.environ.update(alt)
                for kind in kinder:                  # nichts übrig lassen, auch im Fehlerfall
                    if w.lebt(kind):
                        w.beenden(kind)
            gestartet = (tmp / 'gestartet').read_text().splitlines()
            self.assertEqual(len(gestartet), 2)
            self.assertIn('kartiersitzung.launch.py antrieb:=false', gestartet[0])
            self.assertIn('app_dienste:=false', gestartet[0])
            self.assertIn('karte_ansehen.launch.py', gestartet[1])
            self.assertIn('app_dienste:=false', gestartet[1])
            self.assertEqual((tmp / 'signale').read_text().split(), ['SIGINT', 'SIGINT'])

    def test_sigint_vor_dem_start_startet_nichts(self):
        # Zeitüberschreitung während der Prüfungen: bash darf danach nicht doch
        # noch ros2 launch ausführen (Befund der Gegenprüfung vom 05.12.2026).
        import os
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            alt = self._mit_umgebung(self._attrappen(tmp, vor_start_s=2.0))
            warten = kd.START_WARTEN_S
            kd.START_WARTEN_S = 0.5
            try:
                w = kd.EchteWerkzeuge(tmp / 'dienst')
                with self.assertRaises(kd.Fehler) as fall:
                    w.starte_sitzung(True)
            finally:
                kd.START_WARTEN_S = warten
                os.environ.clear()
                os.environ.update(alt)
            self.assertIsNone(fall.exception.kind)
            self.assertIn('beendet', str(fall.exception))
            self.assertFalse((tmp / 'gestartet').exists())

    def test_skript_syntax(self):
        self.assertEqual(subprocess.run([sys.executable, '-m', 'py_compile',
                                         str(HIER / 'kartierdienst.py')]).returncode, 0)


if __name__ == '__main__':
    unittest.main()

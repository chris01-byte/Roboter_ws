"""HTTP-Dienst: Kopplungscode, Grenzen, Entscheidung, Protokoll."""
import json
import os
import socket
import stat
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from hilfe import NICHTS, Skript, beispiel

import auftragsdienst
from auftragsdienst import (CODE_KOPF, Dienst, Takt, baue_bearbeiter, code_laden, code_normal,
                            modell_aus_angabe)
from auftrag.modelle import Claude, Einfach, Lokal

CODE = 'ABCD-EFGH-JKMN'
_DIREKT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Laufend:
    def __init__(self, dienst):
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), baue_bearbeiter(dienst))
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}'

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()

    def frage(self, pfad, daten=None, code=CODE, roh=None):
        kopf = {'Content-Type': 'application/json'}
        if code is not None:
            kopf[CODE_KOPF] = code
        inhalt = roh if roh is not None else (
            None if daten is None else json.dumps(daten).encode('utf-8'))
        anfrage = urllib.request.Request(self.url + pfad, data=inhalt, headers=kopf,
                                         method='GET' if inhalt is None else 'POST')
        try:
            with _DIREKT.open(anfrage, timeout=10) as antwort:
                return antwort.status, json.loads(antwort.read())
        except urllib.error.HTTPError as fehler:
            return fehler.code, json.loads(fehler.read())


class DienstTest(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.protokoll = Path(self.ordner.name) / 'protokoll.jsonl'

    def tearDown(self):
        self.ordner.cleanup()

    def test_entscheidung_ende_zu_ende_mit_protokoll(self):
        dienst = Dienst(Einfach(), CODE, protokoll=self.protokoll)
        with Laufend(dienst) as laufend:
            status, antwort = laufend.frage('/v1/entscheidung', beispiel())
        self.assertEqual(status, 200)
        self.assertEqual((antwort['art'], antwort['raum_id'], antwort['raum_name']),
                         ('fahre', 'bad', 'Bad'))
        zeilen = self.protokoll.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(zeilen), 1)
        eintrag = json.loads(zeilen[0])
        self.assertEqual(eintrag['anfrage']['auftrag'], beispiel()['auftrag'])
        self.assertEqual(eintrag['meta']['verstanden'],
                         {'verlangt': 'fahren', 'ziele': ['Bad', 'Küche'], 'nebenbei': []})
        self.assertEqual(stat.S_IMODE(os.stat(self.protokoll).st_mode), 0o600)

    def test_ohne_oder_mit_falschem_code_abgelehnt(self):
        with Laufend(Dienst(Einfach(), CODE, protokoll=None)) as laufend:
            self.assertEqual(laufend.frage('/v1/zustand', code=None)[0], 401)
            self.assertEqual(laufend.frage('/v1/zustand', code='AAAA-AAAA-AAAA')[0], 401)
            self.assertEqual(laufend.frage('/v1/entscheidung', beispiel(), code='')[0], 401)
            self.assertEqual(laufend.frage('/v1/zustand', code='Ärger')[0], 401)
            # Kleinschreibung und ohne Striche gilt (Tippen am iPhone)
            status, zustand = laufend.frage('/v1/zustand', code='abcdefghjkmn')
        self.assertEqual(status, 200)
        self.assertEqual(zustand['modell'], {'art': 'einfach', 'name': 'regel'})
        self.assertTrue(zustand['bereit'])
        self.assertFalse(zustand['beschaeftigt'])

    def test_ungueltige_anfragen(self):
        with Laufend(Dienst(Einfach(), CODE, protokoll=None)) as laufend:
            status, antwort = laufend.frage('/v1/entscheidung', beispiel(schritt=0))
            self.assertEqual((status, antwort['feld']), (400, 'schritt'))
            self.assertEqual(laufend.frage('/v1/entscheidung', roh=b'kein json')[0], 400)
            gross = b'{"x": "' + b'a' * (40 * 1024) + b'"}'
            self.assertEqual(laufend.frage('/v1/entscheidung', roh=gross)[0], 413)
            self.assertEqual(laufend.frage('/v1/irgendwas')[0], 404)

    def test_zu_viele_anfragen(self):
        with Laufend(Dienst(Einfach(), CODE, protokoll=None, anfragen_je_minute=3)) as laufend:
            stati = [laufend.frage('/v1/zustand', code=None)[0] for _ in range(4)]
        self.assertEqual(stati, [401, 401, 401, 429])

    def test_eine_entscheidung_zur_zeit(self):
        freigabe = threading.Event()

        def langsam(anfrage, anweisung):
            freigabe.wait(5)
            return NICHTS

        dienst = Dienst(Skript(langsam), CODE, protokoll=None, warten_s=0.3)
        with Laufend(dienst) as laufend:
            ergebnis = {}
            faden = threading.Thread(target=lambda: ergebnis.update(
                erste=laufend.frage('/v1/entscheidung', beispiel())))
            faden.start()
            for _ in range(100):
                if dienst.zustand()['beschaeftigt']:
                    break
                time.sleep(0.02)
            zweite = laufend.frage('/v1/entscheidung', beispiel())
            freigabe.set()
            faden.join(5)
        self.assertEqual(zweite, (503, {'fehler': 'beschaeftigt'}))
        self.assertEqual(ergebnis['erste'][0], 200)

    def test_aufgegebene_frage_und_gleich_neu_gefragt(self):
        """In der App „Auftrag beenden“ und gleich neu fragen: Die neue Frage wartet
        kurz und wird beantwortet; eine aufgegebene, die noch wartet, kostet das
        Modell nichts."""
        freigabe = threading.Event()

        def langsam(anfrage, anweisung):
            freigabe.wait(5)
            return NICHTS

        def aufgeben(url, auftrag_id):
            """Frage senden und die Verbindung ohne Antwort beenden."""
            rechner, port = url.removeprefix('http://').split(':')
            inhalt = json.dumps(beispiel(auftrag_id=auftrag_id)).encode('utf-8')
            with socket.create_connection((rechner, int(port)), 5) as leitung:
                leitung.sendall((f'POST /v1/entscheidung HTTP/1.1\r\nHost: x\r\n{CODE_KOPF}: {CODE}'
                                 f'\r\nContent-Length: {len(inhalt)}\r\n\r\n').encode() + inhalt)
                time.sleep(0.3)

        modell = Skript(langsam, NICHTS, NICHTS)
        dienst = Dienst(modell, CODE, protokoll=None)
        with Laufend(dienst) as laufend:
            aufgeben(laufend.url, 'erste')      # läuft schon im Modell
            aufgeben(laufend.url, 'zweite')     # wartet noch
            ergebnis = {}
            faden = threading.Thread(target=lambda: ergebnis.update(
                dritte=laufend.frage('/v1/entscheidung', beispiel(auftrag_id='dritte'))))
            faden.start()
            time.sleep(0.5)
            self.assertEqual(ergebnis, {}, 'Die dritte Frage wartet, statt abgewiesen zu werden')
            freigabe.set()
            faden.join(5)
        self.assertEqual(ergebnis['dritte'][0], 200)
        self.assertEqual(ergebnis['dritte'][1]['auftrag_id'], 'dritte')
        self.assertEqual(ergebnis['dritte'][1]['art'], 'fertig')
        self.assertEqual(len(modell.anweisungen), 2, 'Die zweite Frage kam nie beim Modell an')


class CodeUndStartTest(unittest.TestCase):
    def test_code_wird_angelegt_und_wiedergelesen(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / 'unter' / 'kopplungscode'
            code = code_laden(pfad)
            self.assertRegex(code, r'^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$')
            self.assertEqual(stat.S_IMODE(os.stat(pfad).st_mode), 0o600)
            self.assertEqual(code_laden(pfad), code)
            self.assertNotEqual(code_laden(pfad, neu=True), code)
            self.assertEqual(code_normal('ab-cd efgh'), 'ABCDEFGH')

    def test_nichts_im_repository(self):
        im_repo = auftragsdienst.REPOSITORY / 'ki_auftraege' / 'kopplungscode'
        with self.assertRaises(SystemExit):
            code_laden(im_repo)
        self.assertFalse(im_repo.exists())
        with self.assertRaises(SystemExit):
            Dienst(Einfach(), CODE, protokoll=auftragsdienst.REPOSITORY / 'protokoll.jsonl')

    def test_hinweis_fuer_die_app(self):
        """Beim Start steht genau das da, was in die App gehört."""
        code = 'ABCD-EFGH-JKMN'
        offen = auftragsdienst.app_hinweis('0.0.0.0', 8765, code, '192.168.178.40')
        self.assertIn('Adresse:       192.168.178.40\n', offen)
        self.assertIn('Kopplungscode: ' + code, offen)
        self.assertIn('192.168.178.40:9000',
                      auftragsdienst.app_hinweis('0.0.0.0', 9000, code, '192.168.178.40'))
        self.assertIn('Adresse:       10.0.0.7\n',
                      auftragsdienst.app_hinweis('10.0.0.7', 8765, code, '192.168.178.40'))
        self.assertIn('(IP-Adresse dieses Rechners)',
                      auftragsdienst.app_hinweis('0.0.0.0', 8765, code, None))
        nur_hier = auftragsdienst.app_hinweis('127.0.0.1', 8765, code, '192.168.178.40')
        self.assertIn('--adresse 0.0.0.0', nur_hier)
        self.assertNotIn('192.168.178.40', nur_hier)
        adresse = auftragsdienst.adresse_im_haus()
        if adresse is not None:
            self.assertEqual(len(adresse.split('.')), 4)

    def test_modellangaben(self):
        self.assertIsInstance(modell_aus_angabe('einfach'), Einfach)
        lokal = modell_aus_angabe('lokal:qwen3.5:9b', denken=False)
        self.assertEqual((type(lokal), lokal.name, lokal.denken), (Lokal, 'qwen3.5:9b', False))
        claude = modell_aus_angabe('claude')
        self.assertEqual((type(claude), claude.name), (Claude, 'claude-opus-5-5'))
        self.assertEqual(modell_aus_angabe('claude:claude-haiku-5-5').name, 'claude-haiku-5-5')
        for falsch in ('lokal', 'einfach:x', 'gpt:4'):
            with self.assertRaises(SystemExit):
                modell_aus_angabe(falsch)

    def test_takt(self):
        takt = Takt(2)
        self.assertEqual([takt.erlaubt(0.0), takt.erlaubt(1.0), takt.erlaubt(2.0)],
                         [True, True, False])
        self.assertTrue(takt.erlaubt(61.0))


if __name__ == '__main__':
    unittest.main()

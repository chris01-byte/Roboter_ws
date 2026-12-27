"""Rechenlast und Pünktlichkeit (S-3a): erfundenes /proc, erfundene Uhr, kein ROS."""
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

import hilfe
import last_messen as last


class Rechner:
    """Ein erfundener Rechner mit zwei Kernen: Zeit vergeht nur beim Schlafen."""

    def __init__(self, ordner, takte_je_s=100):
        self.proc, self.waerme, self.t, self.takte = ordner / 'proc', ordner / 'waerme', 0.0, takte_je_s
        self.last = {}                      # pid -> (cmdline, Kerne)
        self.heiss = 60.0
        self.schreiben()

    def schreiben(self):
        self.proc.mkdir(exist_ok=True)
        belegt = int(sum(k for _, k in self.last.values()) * self.t * self.takte)
        frei = int(2 * self.t * self.takte) - belegt
        zeile = f'{belegt} 0 0 {frei} 0 0 0 0 0 0'
        (self.proc / 'stat').write_text(f'cpu  {zeile}\ncpu0 {zeile}\ncpu1 {zeile}\n', encoding='utf-8')
        (self.proc / 'meminfo').write_text('MemTotal: 8000000 kB\nMemAvailable: 2048000 kB\n', encoding='utf-8')
        for pid, (befehl, kerne) in self.last.items():
            ordner = self.proc / str(pid)
            ordner.mkdir(exist_ok=True)
            takte = int(kerne * self.t * self.takte)
            (ordner / 'stat').write_text(f'{pid} (ein (Name)) S ' + '0 ' * 10 + f'{takte} 0 0 0', encoding='utf-8')
            (ordner / 'cmdline').write_bytes(b'\0'.join(t.encode() for t in befehl) + b'\0')
        (self.proc / 'net').mkdir(exist_ok=True)
        (self.proc / 'net' / 'snmp').write_text(
            'Ip: Forwarding\nIp: 1\nUdp: InDatagrams NoPorts InErrors OutDatagrams RcvbufErrors\n'
            f'Udp: 9 0 0 9 {100 + int(3 * self.t)}\nUdpLite: InDatagrams\nUdpLite: 0\n', encoding='utf-8')
        hin = int(125_000 * (self.t + 4 * max(0.0, self.t - 50)))       # 1 Mbit/s, ab Sekunde 50 fünfmal so viel
        (self.proc / 'net' / 'dev').write_text(
            'Inter-|   Receive |  Transmit\n face |bytes packets errs drop fifo frame compressed multicast|bytes packets\n'
            f'    lo: 9999999 9 0 0 0 0 0 0 {int(1e6 * self.t)} 9 0 0 0 0 0 0\n'
            f'  eth0: 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n'
            f'wlan0:{int(25_000 * self.t)} {int(20 * self.t)} 0 0 0 0 0 0 {hin} {int(100 * self.t)} 0 0 0 0 0 0\n',
            encoding='utf-8')
        zone = self.waerme / 'thermal_zone0'
        zone.mkdir(parents=True, exist_ok=True)
        (zone / 'temp').write_text(str(int(self.heiss * 1000)), encoding='utf-8')

    def schlafen(self, s):
        self.t += s
        self.schreiben()

    def messen(self, sekunden):
        return last.messen(sekunden, self.proc, self.waerme, self.schlafen, lambda: self.t, self.takte)


class Last(hilfe.MitOrdner):

    def test_kerne_programme_waerme_speicher(self):
        r = Rechner(self.ordner)
        r.last = {11: (['/opt/ros/bin/amcl', '--ros-args', '-r', '__node:=amcl'], 0.5),
                  12: (['/usr/bin/python3', '-u', '/x/tor.py'], 0.25), 13: (['/usr/bin/python3', '-u', '/x/tor.py'], 0.25)}
        r.schreiben()
        e = r.messen(60)
        self.assertEqual((e['sekunden'], e['kerne'], e['temperatur_c'], e['frei_mb']), (60.0, 2, 60.0, 2000))
        self.assertAlmostEqual(e['belegt'], 1.0, places=2)
        self.assertEqual(e['udp_verworfen'], 180)
        self.assertEqual({n: round(k, 2) for n, k in e['programme']}, {'amcl': 0.5, 'tor.py': 0.5})
        self.assertEqual(list(e['netz']), ['wlan0'], 'nur Karten mit Verkehr, nie lo')
        self.assertEqual({k: round(w, 2) for k, w in e['netz']['wlan0'].items()},
                         {'hin_mbit': 1.67, 'spitze_mbit': 5.0, 'hin_pakete': 100.0, 'her_mbit': 0.2, 'her_pakete': 20.0})

    def test_programm_startet_und_endet_mittendrin(self):
        r = Rechner(self.ordner)
        r.last = {11: (['/bin/a'], 0.5)}
        r.schreiben()
        echt = r.schlafen

        def schlafen(s):
            if r.t >= 10 and 12 not in r.last:
                r.last[12] = (['/bin/neu'], 0.4)
            echt(s)
        r.schlafen = schlafen
        e = dict(r.messen(30)['programme'])
        self.assertAlmostEqual(e['a'], 0.5, places=2)
        self.assertIn('neu', e)

    def test_namen(self):
        self.assertEqual(last.programm_name(['/usr/bin/python3', 'x.py', '-r', '__node:=/ns/such'], 'python3'), 'such')
        self.assertEqual(last.programm_name(['python3.10', '-u', '/a/b.py'], 'python3'), 'b.py')
        self.assertEqual(last.programm_name([], 'kworker'), 'kworker')
        self.assertEqual(last.programm_name(['python3', '-c', 'from multiprocessing.spawn import x'], 'python3'), 'python -c')


class Puenktlich(unittest.TestCase):

    def test_laengste_luecke_auch_am_ende(self):
        t = [0.0]
        h = last.Horcher({'/rad': 0.18, '/laser': 0.5}, uhr=lambda: t[0])
        h.meldung('/rad')                                   # vor dem Beginn: zählt nicht
        h.beginnen()
        for jetzt in (0.05, 0.10, 0.35, 0.40):
            t[0] = jetzt
            h.meldung('/rad')
        t[0] = 0.7
        e = h.ergebnis()
        self.assertEqual((e['/rad']['anzahl'], e['/rad']['luecke_s'], e['/rad']['zu_spaet']), (4, 0.3, 2))
        self.assertEqual((e['/laser']['anzahl'], e['/laser']['luecke_s'], e['/laser']['zu_spaet']), (0, 0.7, 1))


class Werkzeug(hilfe.MitOrdner):

    def lauf(self, *argumente, belegt=2.0, luecke=0.1, warm=61.0, frei=3000):
        aus, fehler = io.StringIO(), io.StringIO()

        def horchen(horcher):
            horcher.ergebnis = lambda: {t: {'anzahl': 100, 'luecke_s': luecke, 'zu_spaet': 3, 'frist_s': f}
                                        for t, f in horcher.fristen.items()}
            return lambda: None
        with redirect_stdout(aus), redirect_stderr(fehler):
            code = last.main([*argumente, '--ablage', str(self.ordner / 'last.json')], horchen=horchen,
                             last=lambda s: {'sekunden': s, 'kerne': 6, 'belegt': belegt, 'spitze': belegt + 1,
                                             'temperatur_c': warm, 'frei_mb': frei, 'udp_verworfen': 7, 'programme': [['amcl', 0.4]],
                                             'netz': {'wlan0': {'hin_mbit': 4.5, 'spitze_mbit': 9.0, 'hin_pakete': 600.0,
                                                                'her_mbit': 0.25, 'her_pakete': 80.4}}})
        return code, aus.getvalue(), fehler.getvalue()

    def test_phasen_gegen_die_erste(self):
        self.assertEqual(self.lauf('--bericht')[0], 1)
        self.assertEqual(self.lauf('--phase', 'A', '--name', 'allein', '--frist', '/rad=0.18')[0], 0)
        code, aus, _ = self.lauf('--phase', 'B', '--name', 'mit Kamera', '--frist', '/rad=0.18', belegt=3.25, luecke=0.4,
                                 warm=88.0, frei=500)
        self.assertEqual(code, 0)
        self.assertIn('+1,25 gegen die erste Phase', aus)
        self.assertIn('ZU SPÄT, 3-mal', aus)
        self.assertIn('wärmer als 85 °C', aus)
        self.assertIn('weniger als 1000 MB', aus)
        text = self.lauf('--bericht')[1]
        self.assertIn('Phase A „allein“ (120 s): 2,0 von 6 Kernen belegt', text)
        self.assertIn('längste Lücke 0,10 s (Frist 0,18) pünktlich', text)
        self.assertIn('7 Netzpakete verworfen', text)
        self.assertIn('Netz wlan0: hinaus 4,5 Mbit/s (Spitze 9,0) in 600 Paketen je s, herein 0,2 Mbit/s in 80', text)
        self.assertEqual(list(json.loads((self.ordner / 'last.json').read_text(encoding='utf-8'))['phasen']), ['A', 'B'])

    def test_falsche_angaben(self):
        self.assertEqual(self.lauf('--sekunden', '60')[0], 2)
        self.assertEqual(self.lauf('--phase', 'A', '--sekunden', '2')[0], 2)
        for frist in ('rad=1', '/rad', '/rad=0', '/rad=x'):
            with self.subTest(frist=frist), self.assertRaises(SystemExit):
                self.lauf('--phase', 'A', '--frist', frist)


if __name__ == '__main__':
    unittest.main()

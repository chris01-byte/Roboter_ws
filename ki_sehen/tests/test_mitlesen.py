"""Mitschreiben je Halt, die Zustandszeile neben der Kamera, und der Start der Kamera (S-3). Kein ROS."""
import json
import os
import shutil
import subprocess
import sys
import unittest

import hilfe
import suche_mitlesen as m

KARTIERUNG = hilfe.ORDNER.parent / 'tools' / 'kartierung'
try:
    sys.path.insert(0, str(KARTIERUNG))
    import raumfahrt_pruefen as rp
except ImportError:                                 # etwa ohne numpy oder yaml
    rp = None


class Zustand(unittest.TestCase):
    GRUND = ('unbekannte Knoten im Netz: {} – mit Antrieb nur Knoten der Raumfahrt und mitlesende Werkzeuge '
             '(ein fremder Knoten könnte Ziele oder Fahrbefehle senden)')
    UNSERE = 'ki_sehen_sucher, oak, oak_container, oak_state_publisher'

    def lesen(self, *gruende):
        return m.zustand('Zeile davor\n' + ('NICHT BEREIT: ' + '; '.join(gruende) if gruende else 'BEREIT (mit Antrieb)') + '\n')

    def test_nur_kamera_und_sucher_daneben(self):
        self.assertEqual(self.lesen(self.GRUND.format(self.UNSERE)),
                         (True, ['BEREIT (mit Antrieb), Kamera und Sucher laufen daneben']))
        self.assertEqual(self.lesen(), (True, ['BEREIT (mit Antrieb)']))
        self.assertEqual(m.zustand('BEREIT (ohne Antrieb)\n', antrieb=False), (True, ['BEREIT (ohne Antrieb)']))

    def test_jeder_andere_grund_bleibt(self):
        anderer, dritter = 'NOT-AUS aktiv', 'Startplatz zu eng (0,1 m; links)'
        for gruende in ((self.GRUND.format(self.UNSERE), anderer, dritter), (anderer, self.GRUND.format(self.UNSERE), dritter),
                        (anderer, dritter, self.GRUND.format(self.UNSERE)), (anderer, dritter)):
            with self.subTest(gruende=gruende):
                bereit, zeilen = self.lesen(*gruende)
                self.assertFalse(bereit)
                self.assertEqual('; '.join(z.strip() for z in zeilen), f'{m.WARTET}: {anderer}; {dritter}')

    def test_ein_fremder_knoten_bleibt_ein_grund(self):
        bereit, zeilen = self.lesen(self.GRUND.format('explore, ' + self.UNSERE + ', oak_2'))
        self.assertFalse(bereit)
        self.assertIn(m.ERNST + ': unbekannte Knoten im Netz: explore, oak_2 – mit Antrieb', zeilen[0])
        self.assertNotIn('sucher', zeilen[0])

    def test_was_vorbeigeht_und_was_ernst_ist(self):
        """Die Regel aus K-7; der erste Grund zählt."""
        for grund in ('HWT-Prüfung nicht bereit (x)', 'Wiederfinden nicht bestätigt (x)', 'NOT-AUS aktiv',
                      'der Wächter meldet keinen Standortzustand der Stufe selbst', 'Startplatz zu eng (Freiraum 0,3 m)',
                      '12 Laserpunkte in der gepolsterten Kontur – die Annäherung hält', 'Amadeus sieht sich selbst: 3 Punkte'):
            self.assertTrue(self.lesen(grund, 'Kollisionsmonitor nicht aktiv (x)')[1][0].startswith(m.WARTET), grund)
        for grund in ('Kollisionsmonitor nicht aktiv (x)', 'fremder Sender auf /cmd_vel: teleop', 'Nav2 nicht vollständig aktiv: x',
                      'den NOT-AUS sollte genau safety_monitor senden', 'Freikommen verlangt, der Knoten freikommen läuft nicht'):
            self.assertTrue(self.lesen(grund, 'NOT-AUS aktiv')[1][0].startswith(m.ERNST), grund)

    def test_unlesbar_ist_nie_bereit(self):
        for text in ('', 'Traceback\n', 'BEREIT (ohne Antrieb)\n', 'BEREIT (mit Antrieb)\nnoch etwas\n'):
            bereit, zeilen = m.zustand(text)
            self.assertFalse(bereit, text)
            self.assertTrue(zeilen[0].startswith(m.ERNST))
        self.assertFalse(m.zustand('BEREIT (mit Antrieb)\n', antrieb=False)[0])

    @unittest.skipIf(rp is None, 'raumfahrt_pruefen.py hier nicht ladbar')
    def test_gegen_die_echte_pruefung(self):
        """Der Wortlaut kommt aus der Fahrsoftware. Ändert er sich dort, darf hier nichts still durchgehen."""
        def pruefen(knoten):
            zeilen, gruende, hinweise = [], [], []
            rp._fremde_knoten({'knoten': knoten, 'knoten_angaben': {}}, True, zeilen, gruende, hinweise, 'selbst', True,
                              True, True)
            return self.lesen(*gruende)
        eigene = ['base_hardware', 'mission_manager', 'launch_ros_4711', *m.DANEBEN]
        self.assertEqual(pruefen(eigene)[1][-1], 'BEREIT (mit Antrieb), Kamera und Sucher laufen daneben')
        self.assertFalse(pruefen([*eigene, 'teleop_twist_keyboard'])[0])
        self.assertFalse(pruefen([*eigene, 'explore'])[0])
        for name in m.DANEBEN:
            self.assertNotIn(name, rp.KONFLIKT_KNOTEN)
        quelle = (KARTIERUNG / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        for anfang in ("'HWT-Prüfung nicht", "'Wiederfinden nicht bestätigt", "'der Wächter meldet", "'Startplatz zu eng",
                       "} Laserpunkte in der gepolsterten Kontur", "'Amadeus sieht sich selbst", "'NOT-AUS aktiv'"):
            self.assertIn(anfang, quelle, 'so heißt der Grund dort nicht mehr')


class HalteTest(unittest.TestCase):
    def setUp(self):
        self.zeilen, self.t = [], 0.0
        self.h = m.Halte('Tasse', self.zeilen.append)
        self.funde, self.bilder, self.erkannt, self.gesucht = {}, 0, {}, True

    def melden(self, grund='', raum='Küche', dt=1.0):
        self.t += dt
        self.h.meldung(json.dumps({'standort_grund': grund, 'roboter_raum': raum, 'bilder': self.bilder, 'erkannt': self.erkannt,
                                   'gesucht': self.gesucht, 'funde': list(self.funde.values())}), self.t)

    def sehen(self, nr, x, y, raum='Küche', was='Tasse', mal=1):
        """Wie der Sucher: Ein neuer Fund steht erst mit dem dritten Bild in der Meldung."""
        neu = nr not in self.funde
        for i in range(mal):
            self.bilder += 1
            if not neu or i >= 2:
                f = self.funde.setdefault(nr, {'nr': nr, 'gegenstand': was, 'gesehen': 2, 'raum': raum, 'hoehe': 0.8})
                f['gesehen'] += 1
                f['letzter_ort'] = [x, y, 0.7]
            self.melden(raum=raum)

    def fahren(self, sekunden=100.0):
        self.melden(m.BEWEGT)
        self.t += sekunden

    def test_zwei_besuche_und_ein_raum_ohne_tasse(self):
        self.melden(m.BEWEGT)
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=30)
        self.fahren()
        for _ in range(20):
            self.bilder += 1
            self.melden(raum='Flur')
        self.fahren()
        self.melden()
        self.sehen(1, 2.07, 3.0, mal=14)
        self.fahren()
        self.assertEqual(self.zeilen, [
            'steht seit 3 s in Küche, bisher 3 Bilder', 'gefunden: Tasse, Raum Küche, 0,8 m hoch (Nr. 1), nach 3 s',
            'GENUG GESEHEN: Küche, 12 s, 12 Bilder, Tasse Nr. 1 12-mal',
            'Halt zu Ende: Küche, 31 s, 30 Bilder, Tasse Nr. 1 30-mal',
            'steht seit 12 s in Flur, bisher 13 Bilder', 'GENUG GESEHEN: Flur, 12 s, 13 Bilder, keine Tasse',
            'Halt zu Ende: Flur, 20 s, 20 Bilder, keine Tasse',
            'steht seit 1 s in Küche, bisher 1 Bilder', 'gefunden: Tasse, Raum Küche, 0,8 m hoch (Nr. 1), nach 1 s',
            'GENUG GESEHEN: Küche, 12 s, 12 Bilder, Tasse Nr. 1 12-mal, 7 cm neben dem ersten Halt',
            'Halt zu Ende: Küche, 15 s, 14 Bilder, Tasse Nr. 1 14-mal, 7 cm neben dem ersten Halt'])

    def test_derselbe_ort_aber_neue_nummer_faellt_auf(self):
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=5)
        self.fahren()
        self.melden()
        self.sehen(2, 2.3, 3.0, mal=5)
        self.h.ende(self.t)
        self.assertIn('Tasse Nr. 2 5-mal, neu, 0,3 m neben Nr. 1', self.zeilen[-1])

    def test_erkannt_aber_kein_fund(self):
        self.erkannt = {'Tasse': 5, 'Glas': 3}              # von einem früheren Halt
        self.melden()
        for i in range(14):
            self.bilder += 1
            self.erkannt['Tasse'] += i < 12
            self.melden()
        self.assertEqual(self.zeilen[-1], 'GENUG GESEHEN: Küche, 12 s, 12 Bilder, keine Tasse, aber auf 12 Bildern erkannt, '
                                          'ohne sicheren Ort')

    def test_niemand_fragt(self):
        self.gesucht = False
        for _ in range(95):
            self.melden()
        self.assertEqual(self.zeilen, [f'gerade kein Fund möglich: {m.NIEMAND}', 'steht seit 12 s in Küche, NOCH KEIN BILD',
                                       f'ZU WENIG GESEHEN: Küche, 90 s, 0 Bilder, keine Tasse; zuletzt: {m.NIEMAND}'])

    def test_ohne_fahrsoftware_kein_halt(self):
        """Zwischen zwei Starts steht er zwar, aber es sind zwei Halte."""
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=14)
        for _ in range(300):
            self.melden('keine frische Meldung zum Standort', raum=None)
        self.melden(raum='Küche')
        for _ in range(13):
            self.bilder += 1
            self.melden()
        self.assertEqual([z for z in self.zeilen if 'Halt' in z or 'GESEHEN' in z or 'kein Fund' in z], [
            'GENUG GESEHEN: Küche, 12 s, 12 Bilder, Tasse Nr. 1 12-mal', 'Halt zu Ende: Küche, 15 s, 14 Bilder, Tasse Nr. 1 14-mal',
            'gerade kein Fund möglich: keine frische Meldung zum Standort', 'GENUG GESEHEN: Küche, 12 s, 12 Bilder, keine Tasse'])

    def mission(self, zustand, raum='Küche', meldung='x'):
        self.h.mission(json.dumps({'state': zustand, 'message': meldung,
                                   'active_command': {'type': 'go_to_room', 'room': raum}}), self.t)

    def test_fahrt_und_halt_am_ziel(self):
        self.mission('idle')
        self.mission('running')
        self.melden(m.BEWEGT)
        for _ in range(15):                         # wartet unterwegs vor einer Tür
            self.bilder += 1
            self.melden(raum='Flur')
            self.mission('running')
        self.fahren()
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=3)
        self.mission('success', meldung='Raumziel erreicht.')
        self.mission('success')
        self.sehen(1, 2.0, 3.0, mal=10)
        self.assertEqual([z for z in self.zeilen if 'FAHRT' in z or 'GESEHEN' in z], [
            'FAHRT BEGINNT: Küche', 'GENUG GESEHEN unterwegs: Flur, 12 s, 13 Bilder, keine Tasse',
            'FAHRT ZU ENDE: Küche, angekommen nach 121 s',
            'GENUG GESEHEN am Ziel: Küche, 12 s, 12 Bilder, Tasse Nr. 1 12-mal'])

    def test_stand_er_schon_lange_kommt_das_ergebnis_am_ziel_noch_einmal(self):
        self.mission('running')
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=14)
        self.mission('success')
        self.sehen(1, 2.0, 3.0)
        self.assertEqual(['am Ziel' in z for z in self.zeilen if 'GESEHEN' in z], [False, True])

    def test_kurzer_halt_am_ziel_hinterlaesst_immer_eine_zeile(self):
        self.mission('running', 'Labor')
        self.melden(m.BEWEGT)
        self.melden(raum='Labor')
        self.mission('success', 'Labor')
        for _ in range(8):
            self.bilder += 1
            self.melden(raum='Labor')
        self.mission('running')                     # er tippt schon weiter, bevor Amadeus losfährt
        self.fahren()
        self.assertIn('Halt am Ziel zu Ende: Labor, 9 s, 8 Bilder, keine Tasse', self.zeilen)

    def test_zeit_ab_der_ankunft(self):
        self.mission('running')
        self.melden(m.BEWEGT)
        self.t += 50.0
        self.mission('success')
        self.t += 2.0                               # so lange braucht der Sucher, bis er den Stillstand sieht
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=3)
        self.assertIn('gefunden: Tasse, Raum Küche, 0,8 m hoch (Nr. 1), 6 s nach der Ankunft', self.zeilen)

    def test_fahrt_endet_anders(self):
        for zustand, wort in (('failed', 'NICHT ANGEKOMMEN'), ('canceled', 'ABGEBROCHEN')):
            self.mission('running')
            self.t += 95.0
            self.mission(zustand, meldung='Amadeus kommt\nnicht weiter')
            self.assertEqual(self.zeilen[-1], f'FAHRT ZU ENDE: Küche, {wort} nach 95 s (Amadeus kommt nicht weiter)')
        self.h.mission(json.dumps({'state': 'running', 'active_command': {'type': 'explore'}}), self.t)
        self.assertIn('FAHRT ZU ENDE', self.zeilen[-1], 'nur Raumfahrten')

    def test_sucher_startet_neu(self):
        self.melden()
        self.sehen(1, 2.0, 3.0, mal=8)
        self.bilder = 0
        self.melden('Lage des Roboters auf der Karte fehlt')
        self.sehen(1, 2.0, 3.0, mal=7)
        self.h.ende(self.t)
        self.assertEqual(self.zeilen[-1], 'Halt zu Ende: Küche, 16 s, 15 Bilder, Tasse Nr. 1 15-mal')

    def test_ohne_bilder_faellt_es_auf(self):
        self.melden()
        self.h.warten(self.t + 5.0)
        self.assertEqual(self.zeilen, [])
        for s in (13.0, 14.0, 89.0, 90.0, 95.0):
            self.h.warten(self.t + s)
        self.assertEqual(self.zeilen, ['steht seit 13 s in Küche, NOCH KEIN BILD',
                                       'ZU WENIG GESEHEN: Küche, 90 s, 0 Bilder, keine Tasse'])
        self.t += 100.0
        for _ in range(12):
            self.bilder += 1
            self.melden()
        self.assertEqual(self.zeilen[2:], ['GENUG GESEHEN: Küche, 110 s, 10 Bilder, keine Tasse'], 'später reicht es doch')

    def test_standort_nie_sicher_gibt_auch_ein_ergebnis(self):
        self.melden(m.BEWEGT)
        for i in range(100):
            self.melden(f'Standort nicht sicher (Abstand 1,{i})', raum=None)
        self.assertEqual(self.zeilen, ['gerade kein Fund möglich: Standort nicht sicher (Abstand 1,0)',
                                       'steht seit 12 s in keinem benannten Raum, NOCH KEIN BILD',
                                       'ZU WENIG GESEHEN: kein benannter Raum, 90 s, 0 Bilder, keine Tasse; '
                                       'zuletzt: Standort nicht sicher (Abstand 1,90)'])

    def test_kurze_pausen_in_der_fahrt_schweigen(self):
        for _ in range(3):
            self.melden(raum='Flur', dt=2.0)
            self.fahren(5.0)
        self.assertEqual(self.zeilen, [])

    def test_hindernis_nur_einmal_je_art(self):
        self.melden()
        for i in range(5):
            self.melden(f'Standort nicht sicher (Abstand 1,{i})')
        self.melden()
        self.melden('Standort nicht sicher (Abstand 1,9)')
        self.assertEqual([z for z in self.zeilen if 'kein Fund' in z],
                         ['gerade kein Fund möglich: Standort nicht sicher (Abstand 1,0)',
                          'gerade kein Fund möglich: Standort nicht sicher (Abstand 1,9)'])

    def test_anderes_zaehlt_nicht(self):
        self.melden()
        self.sehen(7, 2.0, 3.0, was='Flasche', mal=12)
        self.fahren()
        self.assertEqual(self.zeilen[-1], 'Halt zu Ende: Küche, 13 s, 12 Bilder, keine Tasse')

    def test_keine_orte_im_text(self):
        self.melden()
        self.sehen(1, 12.34, 56.78, mal=20)
        self.h.ende(self.t)
        self.assertGreater(len(self.zeilen), 3)
        for z in self.zeilen:
            self.assertNotRegex(z, r'12[,.]3|56[,.]7')


class Kamera(hilfe.MitOrdner):
    """kamera_jetson.sh gegen ein nachgebautes ros2."""

    def setUp(self):
        super().setUp()
        (self.ordner / 'bin').mkdir()
        ros2 = self.ordner / 'bin' / 'ros2'
        ros2.write_text('#!/usr/bin/env bash\necho "$*" > "$PROBE/aufruf"; echo "$RELEASE_GELADEN|${AMENT_PREFIX_PATH:-leer}" '
                        '> "$PROBE/umgebung"\necho "${ANTWORT:-[INFO] Camera ready!}"\ntrap "exit 0" INT\n'
                        'while :; do sleep 0.1; done # oak.launch.py\n', encoding='utf-8')
        ros2.chmod(0o755)
        release = self.ordner / 'release' / 'install'
        release.mkdir(parents=True)
        (release / 'local_setup.bash').write_text('export RELEASE_GELADEN=ja\n', encoding='utf-8')
        (self.ordner / 'ros.bash').write_text('true\n', encoding='utf-8')
        (self.ordner / 'oak_sehen.yaml').write_text('', encoding='utf-8')
        shutil.copy(hilfe.ORDNER / 'werkzeuge' / 'kamera_jetson.sh', self.ordner)
        (self.ordner / 'bilder_auf_abruf.py').write_text(
            'import os, sys, time\nprint(os.environ.get("RELEASE_GELADEN"), flush=True)\n'
            'time.sleep(0 if "BOTE_TOT" in os.environ else 60)\n', encoding='utf-8')
        self.addCleanup(lambda: self.lauf('ende'))

    def lauf(self, was, **mehr):
        o = str(self.ordner)
        r = subprocess.run(['bash', o + '/kamera_jetson.sh', was], text=True, timeout=60,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env={'PATH': f'{o}/bin:' + os.environ['PATH'], 'HOME': o, 'PROBE': o, 'KAMERA_ORDNER': o + '/k',
                                'KAMERA_RELEASE': o + '/release', 'KAMERA_ROS': o + '/ros.bash', 'KAMERA_FRIST': '3',
                                'KAMERA_PROFIL': o + '/oak_sehen.yaml', 'AMENT_PREFIX_PATH': '/k7/install',
                                'ROS_DOMAIN_ID': '42', 'RMW_IMPLEMENTATION': 'x', 'CYCLONEDDS_URI': 'x', **mehr})
        return r.returncode, r.stdout

    def test_start_zustand_ende(self):
        self.assertEqual(self.lauf('zustand')[0], 1)
        code, aus = self.lauf('start')
        self.assertEqual((code, aus.strip()), (0, 'Die Kamera ist bereit (Fehlerzeilen: 0).'))
        aufruf = (self.ordner / 'aufruf').read_text()
        self.assertIn('launch robot_bringup oak.launch.py', aufruf)
        for teil in ('semantic_relay:=false', 'external_rectifier:=false', 'cam_pitch:=0.3142', 'cam_roll:=0.0365'):
            self.assertIn(teil, aufruf)
        self.assertEqual((self.ordner / 'umgebung').read_text().strip(), 'ja|leer', 'nicht die Umgebung der Fahrsoftware')
        self.assertEqual(self.lauf('start')[0], 3, 'keine zweite Kamera')
        self.assertEqual((self.ordner / 'k' / 'abruf.log').read_text().strip(), 'ja', 'der Bote läuft in der Umgebung der Kamera')
        self.assertEqual(self.lauf('ende'), (0, 'Die Kamera ist beendet.\n'))
        self.assertEqual(self.lauf('ende')[0], 0)

    def test_abgelehnt_und_nicht_bereit(self):
        code, aus = self.lauf('start', CYCLONEDDS_URI='')
        self.assertEqual(code, 3)
        self.assertIn('CYCLONEDDS_URI ist nicht gesetzt', aus)
        (self.ordner / '.bashrc').write_text('export CYCLONEDDS_URI="file:///profil.xml"\n', encoding='utf-8')
        self.assertEqual(self.lauf('start', CYCLONEDDS_URI='')[0], 0, 'über SSH nimmt es die .bashrc')
        self.assertEqual(self.lauf('ende')[0], 0)
        self.assertEqual(self.lauf('start', KAMERA_PROFIL='/gibt/es/nicht')[0], 3)
        code, aus = self.lauf('start', BOTE_TOT='ja')
        self.assertEqual(code, 1)
        self.assertIn('ohne bilder_auf_abruf.py', aus)
        self.assertEqual(self.lauf('ende')[0], 0)
        code, aus = self.lauf('start', ANTWORT='[ERROR] No available devices')
        self.assertEqual(code, 1)
        self.assertIn('nicht bereit', aus)


if __name__ == '__main__':
    unittest.main()

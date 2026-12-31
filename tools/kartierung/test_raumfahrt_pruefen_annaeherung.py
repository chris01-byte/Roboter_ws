"""raumfahrt_pruefen.py mit --annaeherung (Paket Annäherung, KONZEPT 10.40).

- Zustand: Mit der Option muss der Kollisionsmonitor die Einstellung aus
  kollisionsmonitor_annaeherung.yaml haben (Annaeherung, Rückhalt StopKontur,
  Schalter an); jede Abweichung ist ein Grund, ebenso der Monitor mit
  StopVorne. Ohne die Option wie vorher (ein Monitor mit Annäherung ist dann
  ein Grund).
- Laserpunkte: mit der Option in der gepolsterten Kontur gezählt; ab 3 hält
  die Annäherung jede Bewegung an (Grund), was davor liegt, ist kein Grund.
- Vorprüfung: Zeile, geladene Umgebung (Pflicht mit dem Schalter), nur mit
  Einparken.
- Konstanten gleich der Datei.
"""
import copy
import math
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as N
import unittest

import yaml

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))

import raumfahrt_pruefen as rp  # noqa: E402
import test_raumfahrt_pruefen as basis  # noqa: E402
import test_raumfahrt_pruefen_einparken as ep_test  # noqa: E402
import test_raumfahrt_pruefen_freikommen as fk_test  # noqa: E402

DATEI = REPO / 'src' / 'robot_bringup' / 'config' / 'kollisionsmonitor_annaeherung.yaml'


def monitor_datei():
    return yaml.safe_load(DATEI.read_text(encoding='utf-8'))['collision_monitor'][
        'ros__parameters']


def monitor_parameter():
    """Wie der laufende Monitor mit kollisionsmonitor_annaeherung.yaml antwortet."""
    return {'observation_sources': ['laser'], 'laser.topic': '/scan_normiert',
            'StopKontur.points': [0.33, 0.25, 0.33, -0.25, -0.13, -0.25, -0.13, 0.25],
            'StopKontur.max_points': 3, 'Annaeherung.max_points': 3,
            'polygons': ['Annaeherung', 'StopKontur'],
            'Annaeherung.action_type': 'approach',
            'Annaeherung.footprint_topic': '/local_costmap/published_footprint',
            'Annaeherung.time_before_collision': 2.0,
            'Annaeherung.simulation_time_step': 0.1,
            'StopKontur.action_type': 'stop',
            'cmd_vel_in_topic': 'cmd_vel_smoothed', 'cmd_vel_out_topic': 'cmd_vel',
            'laser.type': 'scan', 'base_frame_id': 'base_link'}


def beobachtung(stufe='suchen', antrieb=False, **scan):
    b = ep_test.beobachtung(True, stufe, antrieb)
    b['monitor_parameter'] = monitor_parameter()
    b['monitor_schalter'] = {'Annaeherung.enabled': True, 'StopKontur.enabled': True,
                             'laser.enabled': True}
    if scan:
        b['scan'] = basis.scan(**scan)
    return b


def bewerte(b, annaeherung=True, einparken=True, stufe='suchen'):
    return rp.bewerte_zustand(b, None, stufe, False, False, False, einparken, annaeherung)


class KonstantenTest(unittest.TestCase):

    def test_gleich_der_datei(self):
        datei = monitor_datei()
        stop = datei['StopKontur']['points']
        self.assertEqual([tuple(stop[i:i + 2]) for i in range(0, len(stop), 2)],
                         list(rp.ANNAEHERUNG_KONTUR))
        flach = {'polygons': datei['polygons'],
                 'cmd_vel_in_topic': datei['cmd_vel_in_topic'],
                 'cmd_vel_out_topic': datei['cmd_vel_out_topic'],
                 'laser.type': datei['laser']['type'],
                 'base_frame_id': datei['base_frame_id']}
        for poly in datei['polygons']:
            for name, wert in datei[poly].items():
                flach[f'{poly}.{name}'] = wert
        for name, soll in rp.ANNAEHERUNG_MONITOR_SOLL.items():
            self.assertEqual(flach[name], soll, name)
        for poly in datei['polygons']:
            self.assertEqual(datei[poly]['max_points'], rp.ANNAEHERUNG_MAX_POINTS, poly)
            self.assertIs(rp.ANNAEHERUNG_MONITOR_SCHALTER[f'{poly}.enabled'], True)
            self.assertIs(datei[poly]['enabled'], True)
        self.assertEqual(set(rp.ANNAEHERUNG_MONITOR_SCHALTER),
                         {f'{p}.enabled' for p in datei['polygons']} | {'laser.enabled'})
        # Humble: die Annäherung hält schon ab max_points Punkten in der Kontur
        self.assertEqual(rp.ANNAEHERUNG_HALT_AB, rp.ANNAEHERUNG_MAX_POINTS)
        self.assertEqual(datei['observation_sources'], rp.MONITOR_QUELLEN)
        self.assertEqual(datei['laser']['topic'], rp.MONITOR_LASERTHEMA)

    def test_kontur_wie_fussabdruck_des_profils(self):
        kontur, fehler = rp.fussabdruck_aus_profil()
        self.assertIsNone(fehler)
        for a, b in zip(sorted(kontur), sorted(rp.ANNAEHERUNG_KONTUR)):
            self.assertAlmostEqual(a[0], b[0])
            self.assertAlmostEqual(a[1], b[1])

    def test_vergleiche_zeigen_auf_dateien_dieses_stands(self):
        for name, _paket, muster, eigen in rp.ANNAEHERUNG_VERGLEICHE:
            self.assertTrue((REPO / eigen).is_file(), name)
            self.assertTrue(muster.endswith(Path(eigen).name), name)


class ZustandTest(unittest.TestCase):

    def test_ohne_option_wie_vorher(self):
        b = ep_test.beobachtung(True)
        ohne = rp.bewerte_zustand(copy.deepcopy(b), None, 'suchen', False, False, False, True)
        mit = bewerte(copy.deepcopy(b), annaeherung=False)
        self.assertEqual(mit, ohne)
        self.assertTrue(ohne[0], ohne[1][-1])
        self.assertNotIn('Annäherung', '\n'.join(ohne[1]))

    def test_bereit_mit_annaeherung(self):
        bereit, zeilen = bewerte(beobachtung())
        self.assertTrue(bereit, zeilen[-1])
        text = '\n'.join(zeilen)
        self.assertIn('Annäherung wie vorgesehen (bremst an der gepolsterten Kontur', text)
        self.assertIn('Laserpunkte in der gepolsterten Kontur (Annäherung): 0 (der Monitor hält '
                      'ab 3)', text)
        self.assertIn('Laserpunkte in der eigenen Kontur (footprint mit Polsterung): 0 '
                      '(höchstens 2)', text)
        self.assertNotIn('StopVorne', text)

    def test_monitor_passt_nicht_zur_option(self):
        # mit der Option, aber der Monitor läuft mit StopVorne
        b = ep_test.beobachtung(True)
        bereit, zeilen = bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('Kollisionsmonitor: polygons', zeilen[-1])
        # ohne die Option, aber der Monitor läuft mit Annäherung
        bereit, zeilen = bewerte(beobachtung(), annaeherung=False)
        self.assertFalse(bereit)
        self.assertIn('Kollisionsmonitor: polygons', zeilen[-1])

    def test_jede_abweichung_ein_grund(self):
        faelle = [
            ({'Annaeherung.action_type': 'stop'}, 'Annaeherung.action_type'),
            ({'Annaeherung.footprint_topic': 'published_footprint'},
             'Annaeherung.footprint_topic'),
            ({'Annaeherung.time_before_collision': 0.5}, 'Annaeherung.time_before_collision'),
            ({'StopKontur.action_type': 'slowdown'}, 'StopKontur.action_type'),
            ({'StopKontur.points': [0.30, 0.20, 0.30, -0.20, -0.1, -0.2, -0.1, 0.2]},
             'Rückhalt StopKontur weicht'),
            ({'StopKontur.points': None}, 'Rückhalt StopKontur nicht lesbar'),
            ({'Annaeherung.max_points': 10}, 'Annaeherung.max_points 10 statt 3'),
            ({'StopKontur.max_points': 'drei'}, 'StopKontur.max_points nicht lesbar'),
            ({'polygons': ['Annaeherung']}, 'Kollisionsmonitor: polygons'),
            ({'observation_sources': ['laser', 'vl53']}, 'hört nicht genau auf den Laser'),
            ({'laser.topic': '/scan'}, 'Laserquelle des Kollisionsmonitors ist /scan'),
        ]
        for aenderung, grund in faelle:
            with self.subTest(aenderung=aenderung):
                b = beobachtung()
                b['monitor_parameter'].update(aenderung)
                bereit, zeilen = bewerte(b)
                self.assertFalse(bereit)
                self.assertIn(grund, zeilen[-1])
        for name, grund in (('Annaeherung.enabled', 'die Annäherung bremst nichts'),
                            ('StopKontur.enabled', 'der Rückhalt hält nichts an'),
                            ('laser.enabled', 'der Laser zählt nicht')):
            with self.subTest(schalter=name):
                b = beobachtung()
                b['monitor_schalter'][name] = False
                bereit, zeilen = bewerte(b)
                self.assertFalse(bereit)
                self.assertIn(grund, zeilen[-1])
                b = beobachtung()
                del b['monitor_schalter'][name]
                bereit, zeilen = bewerte(b)
                self.assertFalse(bereit)
                self.assertIn(f'{name} nicht lesbar (keine Antwort)', zeilen[-1])
        b = beobachtung()
        b['monitor_parameter'] = None
        bereit, zeilen = bewerte(b)
        self.assertFalse(bereit)
        self.assertIn('Einstellung des Kollisionsmonitors nicht lesbar', zeilen[-1])

    def test_punkte_in_der_kontur_ab_drei_ein_grund(self):
        bereit, zeilen = bewerte(beobachtung(eigen_punkte=2))
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn('Laserpunkte in der gepolsterten Kontur (Annäherung): 2', '\n'.join(zeilen))
        bereit, zeilen = bewerte(beobachtung(eigen_punkte=3))
        self.assertFalse(bereit)
        self.assertIn('3 Laserpunkte in der gepolsterten Kontur – die Annäherung hält jede '
                      'Bewegung an', zeilen[-1])
        self.assertIn('Amadeus sieht sich selbst: 3 Punkte in der eigenen Kontur', zeilen[-1])
        self.assertIn('die Annäherung hielte jede Bewegung an', zeilen[-1])
        # Gegenprobe ohne die Option: drei Punkte in der eigenen Kontur sind erlaubt
        b = ep_test.beobachtung(True)
        b['scan'] = basis.scan(eigen_punkte=3)
        bereit, zeilen = bewerte(b, annaeherung=False)
        self.assertTrue(bereit, zeilen[-1])

    def test_vor_der_kontur_kein_grund_nur_hinweis(self):
        # 0,37 m vor base_link: im Haltebereich StopVorne, vor der gepolsterten Kontur
        bereit, zeilen = bewerte(beobachtung(hindernis_punkte=6))
        self.assertTrue(bereit, zeilen[-1])
        text = '\n'.join(zeilen)
        self.assertIn('Laserpunkte in der gepolsterten Kontur (Annäherung): 0', text)
        ring = max(math.hypot(x, y) for x, y in rp.ANNAEHERUNG_KONTUR)
        self.assertIn(f'(bis {rp.zahl(ring)} m um base_link', text)
        self.assertIn('Laserpunkte im Drehbereich – beim Drehen auf der Stelle kann die '
                      'Annäherung bremsen (kein Grund)', text)
        # Gegenprobe ohne die Option: StopVorne hält an
        b = ep_test.beobachtung(True)
        b['scan'] = basis.scan(hindernis_punkte=6)
        bereit, zeilen = bewerte(b, annaeherung=False)
        self.assertFalse(bereit)
        self.assertIn('Laserpunkte im Haltebereich – der Kollisionsmonitor hält', zeilen[-1])

    def test_nur_mit_einparken(self):
        b = beobachtung()
        bereit, zeilen = bewerte(b, einparken=False)
        self.assertFalse(bereit)
        self.assertIn('--annaeherung nur zusammen mit --einparken', zeilen[-1])


class VorStartTest(unittest.TestCase):

    befund = ep_test.VorStartTest.befund

    def test_zeile_nur_mit_schalter(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(einparken=True), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertNotIn('Annäherung', '\n'.join(zeilen))
        frei, zeilen = rp.bewerte_vor_start(self.befund(einparken=True, annaeherung=True), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertIn('Annäherung: verlangt (der Kollisionsmonitor bremst an der gepolsterten '
                      'Kontur', '\n'.join(zeilen))
        frei, zeilen = rp.bewerte_vor_start(self.befund(annaeherung=True), False)
        self.assertFalse(frei)
        self.assertIn('--annaeherung nur zusammen mit --einparken', zeilen[-1])

    def test_geladene_umgebung_pflicht_mit_schalter(self):
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp)
            for _name, _paket, muster, eigen in (rp.VERGLEICHE + rp.EINPARKEN_VERGLEICHE
                                                 + rp.ANNAEHERUNG_VERGLEICHE):
                ziel = (praefix / 'lib' / 'python3.12' / 'site-packages' / muster[2:]
                        if muster.startswith('*/') else praefix / muster)
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())
            (praefix / 'share' / 'robot_bringup' / 'config'
             / 'kollisionsmonitor_annaeherung.yaml').write_text('# anders\n')
            zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix), 'suchen',
                                                         False, True)
            self.assertEqual(gruende, [])
            self.assertNotIn('Kollisionsmonitor Annäherung', '\n'.join(zeilen))
            zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix), 'suchen',
                                                         False, True, True)
            self.assertEqual(len(gruende), 1)
            self.assertIn('Kollisionsmonitor Annäherung ist anders gebaut', gruende[0])


class AufrufTest(unittest.TestCase):

    def test_nur_mit_einparken(self):
        for art in ('--vor-start', '--zustand'):
            with self.subTest(art=art):
                with self.assertRaises(SystemExit) as ende:
                    rp.main([art, '--wiederfinden', 'suchen', '--annaeherung'])
                self.assertEqual(ende.exception.code, 2)

    def test_option_da(self):
        text = (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        self.assertIn("p.add_argument('--annaeherung', action='store_true'", text)
        self.assertIn('annaeherung=a.annaeherung', text)
        self.assertIn('a.einparken, a.annaeherung, a.sensorheilung,', text)


# --- Beide Pakete zusammen: aus der Klemme zurück (KONZEPT 10.44) -------------------------

ZURUECK = DATEI.with_name('kollisionsmonitor_annaeherung_zurueck.yaml')


def beide(stufe='suchen', antrieb=False):
    """Beobachtung eines Starts mit einparken, annaeherung und freikommen."""
    b = beobachtung(stufe, antrieb)
    fk = fk_test.freikommen_beobachtung(stufe, antrieb)
    b['knoten'] = list(b['knoten']) + [rp.FREIKOMMEN_KNOTEN, rp.ZURUECK_KNOTEN]
    ep = b['endpunkte']
    for thema in set(rp.FREIKOMMEN_EMPFAENGER) | set(rp.FREIKOMMEN_QUELLEN):
        ep[thema] = fk['endpunkte'][thema]
    ep[rp.ZURUECK_KONTUR] = ([rp.ZURUECK_KNOTEN], ['collision_monitor'])
    ep[rp.ZURUECK_SICHT] = (['collision_monitor'], ['cmd_vel_mission_gate'])
    ep[rp.ZURUECK_ERLAUBNIS] = ([rp.EINPARKEN_KNOTEN], [rp.FREIKOMMEN_KNOTEN])
    for thema, leser in rp.ZURUECK_EMPFAENGER.items():
        sender, empfaenger = ep[thema]
        ep[thema] = (list(sender), list(empfaenger) + list(leser))
    b['aktionskunden'][rp.FREIKOMMEN_AKTION] = fk['aktionskunden'][rp.FREIKOMMEN_AKTION]
    b['tor_parameter'] = dict(b['tor_parameter'], allow_freikommen=True,
                              freikommen_annaeherung=True)
    for name in ('navigator_parameter', 'auftrag_parameter'):
        b[name] = {k: v.replace(rp.EINPARKEN_BAUM, rp.EINPARKEN_FREIKOMMEN_BAUM)
                   if isinstance(v, str) else v for k, v in b[name].items()}
    for name in ('glaetter_parameter', 'glaetter_soll', 'freikommen_tor_stand',
                 'freikommen_tor_stand_alter_s', 'freikommen_stand', 'freikommen_stand_alter_s',
                 'rueckwaerts_probe'):
        b[name] = fk[name]
    b['simzeit'] = dict(b['simzeit'], **{rp.FREIKOMMEN_KNOTEN: False})
    b['monitor_parameter'].update({
        'Annaeherung.footprint_topic': '/kollisionsmonitor_kontur',
        'Annaeherung.visualize': True,
        'Annaeherung.polygon_pub_topic': '/kollisionsmonitor_sicht',
        'StopKontur.points': [0.31, 0.23, 0.31, -0.23, -0.11, -0.23, -0.11, 0.23]})
    b['monitor_sicht'] = {'anzahl': 80, 'voll': 80, 'luecke_s': 0.06}
    return b


def bewerte_beide(b, freikommen=True, antrieb=None):
    return rp.bewerte_zustand(b, antrieb, 'suchen', False, False, freikommen, True, True)


class BeideTest(unittest.TestCase):

    def test_konstanten_gleich_overlay_fahrtor_und_start(self):
        neu = yaml.safe_load(ZURUECK.read_text(encoding='utf-8'))['collision_monitor'][
            'ros__parameters']
        p = neu['StopKontur']['points']
        self.assertEqual([tuple(p[i:i + 2]) for i in range(0, len(p), 2)],
                         list(rp.ZURUECK_STOPKONTUR))
        self.assertEqual({f'Annaeherung.{k}': v for k, v in neu['Annaeherung'].items()},
                         rp.ZURUECK_MONITOR_SOLL)
        from robot_navigation import cmd_vel_mission_gate as tor, freikommen, tuerweg_planer
        self.assertEqual(rp.ZURUECK_SICHT, tor.FREIKOMMEN_KONTUR_THEMA)
        self.assertEqual(rp.ZURUECK_ERLAUBNIS, freikommen.RUECKZUG_THEMA)
        self.assertEqual(rp.ZURUECK_ERLAUBNIS, tuerweg_planer.RUECKZUG_THEMA)
        namen = ('MONITOR_KONTUR_KNOTEN', 'ZURUECK_TOR')
        kern = dict(zip(namen, basis.kern_konstanten(*namen)))
        self.assertEqual(kern['MONITOR_KONTUR_KNOTEN'], rp.ZURUECK_KNOTEN)
        self.assertEqual(kern['ZURUECK_TOR'], rp.ZURUECK_TOR_SOLL)
        for name, _paket, muster, eigen in rp.ZURUECK_VERGLEICHE:
            self.assertTrue((REPO / eigen).is_file(), name)
            self.assertTrue(muster.endswith(Path(eigen).name), name)

    def test_bereit(self):
        for antrieb in (False, True):
            with self.subTest(antrieb=antrieb):
                bereit, zeilen = bewerte_beide(beide(antrieb=antrieb), antrieb=antrieb)
                self.assertTrue(bereit, zeilen[-1])
                text = '\n'.join(zeilen)
                self.assertIn('Rückhalt StopKontur am Gehäuse; gerade zurück frei, Kontur von '
                              'monitor_kontur', text)
                self.assertIn('Kontur für den und vom Kollisionsmonitor, Erlaubnis zum '
                              'Zurücksetzen', text)
                self.assertIn('Laserpunkte in der gepolsterten Kontur (Annäherung): 0', text)
                self.assertIn('Kontur, mit der der Kollisionsmonitor rechnet '
                              '(/kollisionsmonitor_sicht): 80 Meldung(en), davon 80 mit der '
                              'vollen; längste Lücke 0,06 s', text)

    def test_meldung_des_monitors(self):
        """Ohne sie ließe das Fahrtor nichts durch: Das soll schon im Stand auffallen, nicht erst
        bei der ersten Fahrt. Eine Lücke ist nur ein Hinweis, eine Rückfahrt kein Fehler."""
        def pruefe(sicht, aktiv=False):
            b = beide()
            b['monitor_sicht'] = sicht
            b['freikommen_tor_stand'] = dict(b['freikommen_tor_stand'], aktiv=aktiv)
            return bewerte_beide(b)
        for sicht in (None, {'anzahl': 0, 'voll': 0, 'luecke_s': 4.0}):
            bereit, zeilen = pruefe(sicht)
            self.assertFalse(bereit)
            self.assertIn('der Kollisionsmonitor meldet seine Kontur nicht', zeilen[-1])
        nie_voll = {'anzahl': 80, 'voll': 0, 'luecke_s': 0.06}
        bereit, zeilen = pruefe(nie_voll)
        self.assertFalse(bereit)
        self.assertIn('rechnet nicht mit der vollen Kontur', zeilen[-1])
        self.assertTrue(pruefe(nie_voll, aktiv=True)[0])
        bereit, zeilen = pruefe({'anzahl': 60, 'voll': 60, 'luecke_s': 0.72})
        self.assertTrue(bereit)
        self.assertTrue(any(z.startswith('Hinweis: Diese Meldung blieb bis zu 0,72 s aus')
                            for z in zeilen))

    def test_meldung_auswerten_wie_das_fahrtor(self):
        from robot_navigation import cmd_vel_mission_gate as tor, monitor_kontur

        def polygon(punkte):
            return N(polygon=N(points=[N(x=x, y=y) for x, y in punkte]))
        p = monitor_kontur.VOLL_PUNKTE
        voll = [tuple(p[i:i + 2]) for i in range(0, len(p), 2)]
        for punkte in (voll, voll[:3], [(0.05, y) if x > 0 else (x, y) for x, y in voll], []):
            self.assertEqual(rp.kontur_ist_voll(polygon(punkte)), tor.kontur_ist_voll(punkte))
        self.assertTrue(rp.kontur_ist_voll(polygon(voll)))
        self.assertFalse(rp.kontur_ist_voll(N()))
        self.assertEqual(rp.ZURUECK_SICHT_ALTER_S, tor.FREIKOMMEN_KONTUR_ALTER_S)
        s = rp.sicht_auswerten([(9.0, True), (10.1, True), (10.2, False), (10.9, True)], 10.0, 12.0)
        self.assertEqual((s['anzahl'], s['voll']), (3, 2))
        self.assertAlmostEqual(s['luecke_s'], 1.1)                  # nach der letzten
        self.assertEqual(rp.sicht_auswerten([], 10.0, 14.0),
                         {'anzahl': 0, 'voll': 0, 'luecke_s': 4.0})

    def test_jede_abweichung_ein_grund(self):
        def setze(name, schluessel, wert):
            return lambda b: b[name].__setitem__(schluessel, wert)

        def ohne_leser(thema, knoten):
            def aendern(b):
                sender, empfaenger = b['endpunkte'][thema]
                b['endpunkte'][thema] = (sender, [x for x in empfaenger if x != knoten])
            return aendern
        faelle = {
            'Fahrtor ohne Schalter': (
                setze('tor_parameter', 'freikommen_annaeherung', False), 'freikommen_annaeherung'),
            'Monitor ohne Overlay': (
                lambda b: b['monitor_parameter'].update(monitor_parameter()),
                'Annaeherung.footprint_topic'),
            'StopKontur am Polster': (
                setze('monitor_parameter', 'StopKontur.points',
                      monitor_parameter()['StopKontur.points']),
                'weicht von kollisionsmonitor_annaeherung_zurueck.yaml ab'),
            'Kontur sendet niemand': (
                setze('endpunkte', rp.ZURUECK_KONTUR, ([], ['collision_monitor'])),
                '/kollisionsmonitor_kontur sollte genau monitor_kontur senden'),
            'zweiter Absender der Kontur': (
                setze('endpunkte', rp.ZURUECK_KONTUR, ([rp.ZURUECK_KNOTEN, 'fremd'], [])),
                '/kollisionsmonitor_kontur sollte genau monitor_kontur senden'),
            'Monitor bekommt die Kontur nicht': (
                setze('endpunkte', rp.ZURUECK_KONTUR, ([rp.ZURUECK_KNOTEN], ['fremd'])),
                '/kollisionsmonitor_kontur sollte collision_monitor empfangen'),
            'Fahrtor sieht den Monitor nicht': (
                setze('endpunkte', rp.ZURUECK_SICHT, (['collision_monitor'], [])),
                '/kollisionsmonitor_sicht sollte cmd_vel_mission_gate empfangen'),
            'Monitor meldet seine Kontur nicht': (
                setze('monitor_parameter', 'Annaeherung.visualize', False),
                'Annaeherung.visualize'),
            'niemand erlaubt das Zurücksetzen': (
                setze('endpunkte', rp.ZURUECK_ERLAUBNIS, ([], [rp.FREIKOMMEN_KNOTEN])),
                '/tuerweg/rueckzug_json sollte genau tuerweg_planer senden'),
            'Kontur hört den Glätter nicht': (
                ohne_leser('/cmd_vel_smoothed', rp.ZURUECK_KNOTEN), '/cmd_vel_smoothed sollte'),
            'Türplaner liest nicht mit': (
                ohne_leser('/cmd_vel', rp.EINPARKEN_KNOTEN), '/cmd_vel sollte'),
        }
        for name, (aendern, grund) in faelle.items():
            with self.subTest(name):
                b = beide()
                aendern(b)
                bereit, zeilen = bewerte_beide(b)
                self.assertFalse(bereit, name)
                self.assertIn(grund, zeilen[-1])

    def test_nur_mit_beiden_schaltern_erlaubt(self):
        # dieselbe Beobachtung ohne --freikommen: Knoten, Leser und Monitor sind Gründe
        bereit, zeilen = bewerte_beide(beide(), freikommen=False)
        self.assertFalse(bereit)
        self.assertIn('/cmd_vel_smoothed sollte genau collision_monitor empfangen', zeilen[-1])
        self.assertNotIn(rp.ZURUECK_KNOTEN, rp.raumfahrt_knoten('suchen', True, True))
        self.assertNotIn(rp.ZURUECK_KNOTEN, rp.raumfahrt_knoten('suchen', False, True, True))
        self.assertIn(rp.ZURUECK_KNOTEN, rp.raumfahrt_knoten('suchen', True, True, True))
        self.assertIn(rp.ZURUECK_KNOTEN, rp.KONFLIKT_KNOTEN)

    def test_vor_dem_start_nennt_die_rueckfahrt_am_tuerrahmen(self):
        befund = VorStartTest.befund(self, einparken=True, annaeherung=True)
        befund.update(freikommen=True, wiederfinden='suchen')
        _frei, zeilen = rp.bewerte_vor_start(befund, False)
        text = '\n'.join(zeilen)
        self.assertIn('Freikommen: verlangt (Klemmt Amadeus in einer engen Tür, setzt er gerade '
                      'zurück, höchstens 0,24 m mit 0,02 m/s', text)
        self.assertNotIn('0,40 m', text)


if __name__ == '__main__':
    unittest.main()

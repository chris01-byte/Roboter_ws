"""raumfahrt_pruefen.py mit --einparken (Einparken, KONZEPT 10.32).

- Server der Aktion des Planers: mit dem Schalter genau tuerweg_planer die
  Aktion des Baums und genau planner_server die umbenannte; ohne ihn genau
  planner_server und niemand die umbenannte. Jede Abweichung ein Grund.
- Knoten tuerweg_planer: vor dem Start nie, im Lauf nur mit dem Schalter.
- Vorprüfung: Zeile, geladene Umgebung (Pflicht mit dem Schalter).
- Konstanten gleich Kern und Knoten.
"""
import ast
import copy
from pathlib import Path
import sys
import tempfile
import unittest

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))

import raumfahrt_pruefen as rp  # noqa: E402
import test_raumfahrt_pruefen as basis  # noqa: E402

PLANER, UMBENANNT = '/compute_path_to_pose', '/planer/compute_path_to_pose'
PRUEFUNG, PRUEFUNG_UMBENANNT = '/is_path_valid', '/planer/is_path_valid'


def server(einparken):
    return ({PLANER: ['tuerweg_planer'], UMBENANNT: ['planner_server']} if einparken
            else {PLANER: ['planner_server'], UMBENANNT: []})


def dienste(einparken):
    return ({PRUEFUNG: ['tuerweg_planer'], PRUEFUNG_UMBENANNT: ['planner_server']} if einparken
            else {PRUEFUNG: ['planner_server'], PRUEFUNG_UMBENANNT: []})


BAUM_EP = basis.BAUM_RAUMFAHRT.replace('navigate_to_pose_raumfahrt.xml',
                                       'navigate_to_pose_raumfahrt_einparken.xml')


def beobachtung(einparken, stufe='suchen', antrieb=False):
    """Beobachtung eines laufenden Starts; mit einparken wie der Start ihn aufbaut:
    Knoten, Server und der Baum mit Etappen in bt_navigator und mission_manager."""
    b = basis.wiederfinden_beobachtung(stufe, antrieb)
    if einparken:
        b['knoten'] = list(b['knoten']) + [rp.EINPARKEN_KNOTEN]
        b['navigator_parameter'] = {'default_nav_to_pose_bt_xml': BAUM_EP}
        b['auftrag_parameter'] = {'go_to_room_behavior_tree': BAUM_EP}
    b['aktionsserver'] = server(einparken)
    b['dienstserver'] = dienste(einparken)
    return b


def bewerte(b, einparken, stufe='suchen', antrieb=None):
    return rp.bewerte_zustand(b, antrieb, stufe, False, False, False, einparken)


def konstante(pfad, name):
    for knoten in ast.parse(pfad.read_text(encoding='utf-8')).body:
        if isinstance(knoten, ast.Assign) and any(
                isinstance(z, ast.Name) and z.id == name for z in knoten.targets):
            return ast.literal_eval(knoten.value)
    raise AssertionError(name)


class KonstantenTest(unittest.TestCase):

    def test_gleich_kern_und_knoten(self):
        kern = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
        knoten = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'tuerweg_planer.py'
        self.assertEqual(rp.EINPARKEN_KNOTEN, konstante(kern, 'EINPARKEN_KNOTEN'))
        self.assertEqual(rp.EINPARKEN_PLANER_AKTION, '/' + konstante(kern, 'EINPARKEN_PLANER_AKTION'))
        self.assertEqual(rp.EINPARKEN_PLANER_AKTION, '/' + konstante(knoten, 'PLANER_AKTION'))
        self.assertEqual(rp.PLANER_AKTION, '/' + konstante(knoten, 'AKTION'))
        self.assertEqual(set(rp.EINPARKEN_AKTIONEN), {PLANER, UMBENANNT})
        self.assertEqual(set(rp.EINPARKEN_DIENSTE), {PRUEFUNG, PRUEFUNG_UMBENANNT})
        self.assertEqual(rp.EINPARKEN_PLANER_PRUEFUNG,
                         '/' + konstante(kern, 'EINPARKEN_PLANER_PRUEFUNG'))
        self.assertEqual(rp.EINPARKEN_PLANER_PRUEFUNG,
                         '/' + konstante(knoten, 'PLANER_PFAD_GUELTIG'))
        self.assertEqual(rp.PFAD_PRUEFUNG, '/' + konstante(knoten, 'PFAD_GUELTIG'))

    def test_knoten_vor_dem_start_nie_und_nur_mit_schalter_bekannt(self):
        self.assertIn(rp.EINPARKEN_KNOTEN, rp.KONFLIKT_KNOTEN)
        self.assertNotIn(rp.EINPARKEN_KNOTEN, rp.RAUMFAHRT_KNOTEN)
        for stufe in rp.WIEDERFINDEN_STUFEN:
            self.assertNotIn(rp.EINPARKEN_KNOTEN, rp.raumfahrt_knoten(stufe))
            self.assertNotIn(rp.EINPARKEN_KNOTEN, rp.raumfahrt_knoten(stufe, True))
            self.assertIn(rp.EINPARKEN_KNOTEN, rp.raumfahrt_knoten(stufe, False, True))
        self.assertFalse(rp.ist_bekannter_knoten(rp.EINPARKEN_KNOTEN, None, 'suchen'))
        self.assertTrue(rp.ist_bekannter_knoten(rp.EINPARKEN_KNOTEN, None, 'suchen', False, True))

    def test_vergleiche_zeigen_auf_dateien_dieses_stands(self):
        for name, _paket, _muster, eigen in rp.EINPARKEN_VERGLEICHE:
            self.assertTrue((REPO / eigen).is_file(), name)
        namen = {name for name, *_ in rp.EINPARKEN_VERGLEICHE}
        self.assertFalse(namen & {name for name, *_ in rp.VERGLEICHE})


class BaumTest(unittest.TestCase):
    """Mit dem Schalter lädt der Start den Baum mit Etappen; die Prüfung erwartet ihn."""

    def test_namen_gleich_kern(self):
        kern = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
        self.assertEqual(rp.EINPARKEN_BAUM, konstante(kern, 'EINPARKEN_BAUM'))
        self.assertEqual(rp.EINPARKEN_FREIKOMMEN_BAUM,
                         konstante(kern, 'EINPARKEN_FREIKOMMEN_BAUM'))
        for name in (rp.EINPARKEN_BAUM, rp.EINPARKEN_FREIKOMMEN_BAUM):
            self.assertTrue((REPO / 'src' / 'mission_manager' / 'behavior_trees' / name).is_file())

    def test_baum_je_schalter(self):
        self.assertEqual(rp.raumfahrt_baum(), rp.UMFAHREN_BAUM)
        self.assertEqual(rp.raumfahrt_baum(freikommen=True), rp.FREIKOMMEN_BAUM)
        self.assertEqual(rp.raumfahrt_baum(einparken=True), rp.EINPARKEN_BAUM)
        self.assertEqual(rp.raumfahrt_baum(True, True), rp.EINPARKEN_FREIKOMMEN_BAUM)
        self.assertEqual(len({rp.UMFAHREN_BAUM, rp.FREIKOMMEN_BAUM, rp.EINPARKEN_BAUM,
                              rp.EINPARKEN_FREIKOMMEN_BAUM}), 4)

    def test_zeile_nennt_den_baum_mit_etappen(self):
        bereit, zeilen = bewerte(beobachtung(True), True)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn(f'({rp.EINPARKEN_BAUM}, dazu Einparken in Etappen) – wie vorgesehen',
                      '\n'.join(zeilen))
        bereit, zeilen = bewerte(beobachtung(False), False)
        self.assertTrue(bereit, zeilen[-1])
        self.assertIn(f'({rp.UMFAHREN_BAUM}) – wie vorgesehen', '\n'.join(zeilen))

    def test_schalter_und_baum_passen_nicht(self):
        # verlangt, aber der Start lief ohne (oder umgekehrt): je Knoten ein Grund
        for einparken, baum, soll in ((True, basis.BAUM_RAUMFAHRT, rp.EINPARKEN_BAUM),
                                      (False, BAUM_EP, rp.UMFAHREN_BAUM)):
            for schluessel, parameter, wer in (
                    ('navigator_parameter', 'default_nav_to_pose_bt_xml', 'bt_navigator'),
                    ('auftrag_parameter', 'go_to_room_behavior_tree', 'mission_manager')):
                with self.subTest(einparken=einparken, wer=wer):
                    b = beobachtung(einparken)
                    b[schluessel] = {parameter: baum}
                    bereit, zeilen = bewerte(b, einparken)
                    self.assertFalse(bereit)
                    ist = baum.rsplit('/', 1)[-1]
                    self.assertIn(f'{wer} nutzt den Baum {ist} statt {soll}', zeilen[-1])


class ZustandTest(unittest.TestCase):

    def test_ohne_angabe_und_ohne_schalter_wie_vorher(self):
        b = basis.wiederfinden_beobachtung('suchen')
        ohne = rp.bewerte_zustand(copy.deepcopy(b), None, 'suchen')
        mit = bewerte(copy.deepcopy(b), False)
        self.assertEqual(mit, ohne)
        self.assertNotIn('Einparken', '\n'.join(ohne[1]))

    def test_bereit_mit_und_ohne_schalter(self):
        for einparken in (False, True):
            with self.subTest(einparken=einparken):
                bereit, zeilen = bewerte(beobachtung(einparken), einparken)
                self.assertTrue(bereit, zeilen[-1])
                zeile = next(z for z in zeilen if z.startswith('Einparken '))
                if einparken:
                    self.assertEqual(zeile, f'Einparken an: Server von {PLANER} tuerweg_planer; '
                                            f'Server von {UMBENANNT} planner_server; '
                                            f'Server von {PRUEFUNG} tuerweg_planer; '
                                            f'Server von {PRUEFUNG_UMBENANNT} planner_server')
                else:
                    self.assertEqual(zeile, f'Einparken aus: Server von {PLANER} planner_server; '
                                            f'Server von {UMBENANNT} keiner; '
                                            f'Server von {PRUEFUNG} planner_server; '
                                            f'Server von {PRUEFUNG_UMBENANNT} keiner')

    def test_jede_abweichung_ein_grund(self):
        faelle = [
            # Schalter an, aber der Planer nicht umbenannt (zwei Server unter einem Namen)
            (True, {PLANER: ['planner_server', 'tuerweg_planer'], UMBENANNT: []}),
            # Schalter an, Knoten fehlt
            (True, {PLANER: ['planner_server'], UMBENANNT: []}),
            (True, {PLANER: [], UMBENANNT: ['planner_server']}),
            # ohne Schalter, aber der Einparken läuft
            (False, {PLANER: ['tuerweg_planer'], UMBENANNT: ['planner_server']}),
            (False, {PLANER: ['planner_server'], UMBENANNT: ['planner_server']}),
            # fremder Server
            (False, {PLANER: ['planner_server', '_ros2cli_9'], UMBENANNT: []}),
        ]
        for einparken, da in faelle:
            with self.subTest(einparken=einparken, da=da):
                b = beobachtung(einparken)
                b['aktionsserver'] = da
                bereit, zeilen = bewerte(b, einparken)
                self.assertFalse(bereit)
                self.assertIn('Server von /', zeilen[-1])
        # dasselbe für den Prüfdienst (der Baum prüfte am Einparken vorbei)
        dienst_faelle = [
            (True, {PRUEFUNG: ['planner_server', 'tuerweg_planer'], PRUEFUNG_UMBENANNT: []}),
            (True, {PRUEFUNG: ['planner_server'], PRUEFUNG_UMBENANNT: []}),
            (False, {PRUEFUNG: ['tuerweg_planer'], PRUEFUNG_UMBENANNT: ['planner_server']}),
            (False, {PRUEFUNG: ['planner_server'], PRUEFUNG_UMBENANNT: ['planner_server']}),
        ]
        for einparken, da in dienst_faelle:
            with self.subTest(einparken=einparken, dienst=da):
                b = beobachtung(einparken)
                b['dienstserver'] = da
                bereit, zeilen = bewerte(b, einparken)
                self.assertFalse(bereit)
                self.assertIn('Server von /', zeilen[-1])
                self.assertIn('is_path_valid', zeilen[-1])

    def test_nicht_lesbar(self):
        for schluessel in ('aktionsserver', 'dienstserver'):
            with self.subTest(fehlt=schluessel):
                b = beobachtung(True)
                del b[schluessel]
                bereit, zeilen = bewerte(b, True)
                self.assertFalse(bereit)
                self.assertIn('Server von Planer und Prüfdienst nicht lesbar', zeilen[-1])
        b = beobachtung(True)
        b['aktionsserver'] = {PLANER: ['tuerweg_planer']}
        bereit, zeilen = bewerte(b, True)
        self.assertFalse(bereit)
        self.assertIn(f'Server von {UMBENANNT} nicht lesbar', zeilen[-1])
        b = beobachtung(True)
        b['dienstserver'] = {PRUEFUNG: ['tuerweg_planer']}
        bereit, zeilen = bewerte(b, True)
        self.assertFalse(bereit)
        self.assertIn(f'Server von {PRUEFUNG_UMBENANNT} nicht lesbar', zeilen[-1])

    def test_knoten_ohne_schalter_ist_fremd(self):
        b = beobachtung(False)
        b['knoten'] = list(b['knoten']) + [rp.EINPARKEN_KNOTEN]
        bereit, zeilen = bewerte(b, False)
        self.assertFalse(bereit)
        self.assertIn('Knoten eines anderen Starts laufen im Netz: tuerweg_planer', zeilen[-1])

    def test_doppelt_im_netz(self):
        b = beobachtung(True)
        b['knoten'] = list(b['knoten']) + [rp.EINPARKEN_KNOTEN]
        bereit, zeilen = bewerte(b, True)
        self.assertFalse(bereit)
        self.assertIn('doppelt im Netz: tuerweg_planer', zeilen[-1])


class VorStartTest(unittest.TestCase):

    def befund(self, **mehr):
        befund = {'pakete_fehlen': [], 'pakete_fehler': None, 'pakete_anzahl': len(rp.PAKETE),
                  'geraete': [{'name': 'Laser', 'pfad': '/dev/x', 'echt': '/dev/x',
                               'nutzer': []}],
                  'prozesse': [], 'graph': {'endpunkte': {}, 'knoten': [],
                                            'knoten_angaben': {},
                                            'aktionskunden': basis.keine_aktionskunden()},
                  'wiederfinden': 'suchen', 'vergleiche': [], 'vergleich_gruende': []}
        befund.update(mehr)
        return befund

    def test_zeile_nur_mit_schalter(self):
        frei, zeilen = rp.bewerte_vor_start(self.befund(), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertNotIn('Einparken', '\n'.join(zeilen))
        frei, zeilen = rp.bewerte_vor_start(self.befund(einparken=True), False)
        self.assertTrue(frei, zeilen[-1])
        self.assertIn('Einparken: verlangt (vor engen Türen der gespeicherten Karte',
                      '\n'.join(zeilen))

    def test_knoten_vor_dem_start(self):
        for einparken in (False, True):
            with self.subTest(einparken=einparken):
                graph = {'endpunkte': {}, 'knoten': [rp.EINPARKEN_KNOTEN], 'knoten_angaben': {},
                         'aktionskunden': basis.keine_aktionskunden()}
                frei, zeilen = rp.bewerte_vor_start(
                    self.befund(graph=graph, einparken=einparken), False)
                self.assertFalse(frei)
                self.assertIn('Knoten laufen schon im Netz: tuerweg_planer', zeilen[-1])

    def test_geladene_umgebung_pflicht_mit_schalter(self):
        with tempfile.TemporaryDirectory() as tmp:
            praefix = Path(tmp)
            for name, _paket, muster, eigen in rp.VERGLEICHE + rp.EINPARKEN_VERGLEICHE:
                ziel = (praefix / 'lib' / 'python3.12' / 'site-packages' / muster[2:]
                        if muster.startswith('*/') else praefix / muster)
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_bytes((REPO / eigen).read_bytes())
            anders = praefix / 'lib' / 'python3.12' / 'site-packages' / 'robot_navigation' \
                / 'einparken.py'
            anders.write_text('# anders\n')
            zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix), 'suchen')
            self.assertEqual(gruende, [])
            self.assertNotIn('Einparken-Regel', '\n'.join(zeilen))
            zeilen, gruende = rp.installierte_vergleiche(lambda paket: str(praefix), 'suchen',
                                                         False, True)
            self.assertEqual(len(gruende), 1)
            self.assertIn('Einparken-Regel ist anders gebaut', gruende[0])


class GraphTest(unittest.TestCase):

    def test_server_aus_den_sendern_des_status(self):
        class Info:
            def __init__(self, name):
                self.node_name = name

        class Knoten:
            def get_publishers_info_by_topic(self, thema):
                return {PLANER + '/_action/status': [Info('tuerweg_planer'), Info('ich')],
                        UMBENANNT + '/_action/status': [Info('planner_server')]}.get(thema, [])
        self.assertEqual(rp.aktionsserver_lesen(Knoten(), 'ich'),
                         {PLANER: ['tuerweg_planer'], UMBENANNT: ['planner_server']})


class GraphRobustTest(unittest.TestCase):
    """Die Prüfung liest bei jedem --zustand, auch während einer Fahrt: nie eine Ausnahme."""

    class Knoten:
        dienste = {'planner_server': [(PRUEFUNG_UMBENANNT, ['x']), ('/anderer', ['x'])],
                   'tuerweg_planer': [(PRUEFUNG, ['x'])], 'ich': [(PRUEFUNG, ['x'])]}

        def get_node_names_and_namespaces(self):
            return [('planner_server', '/'), ('weg', '/'), ('tuerweg_planer', '/'), ('ich', '/')]

        def get_service_names_and_types_by_node(self, name, raum):
            if name == 'weg':
                raise RuntimeError('Knoten nicht mehr da')
            return self.dienste[name]

    def test_dienste_und_verschwundener_knoten(self):
        self.assertEqual(rp.dienstserver_lesen(self.Knoten(), 'ich'),
                         {PRUEFUNG: ['tuerweg_planer'], PRUEFUNG_UMBENANNT: ['planner_server']})

    def test_liste_der_knoten_scheitert(self):
        class Kaputt:
            def get_node_names_and_namespaces(self):
                raise RuntimeError('Graph nicht lesbar')
        self.assertIsNone(rp.dienstserver_lesen(Kaputt(), 'ich'))

    def test_aktionen_nicht_lesbar(self):
        class Kaputt:
            def get_publishers_info_by_topic(self, thema):
                raise RuntimeError('Graph nicht lesbar')
        self.assertIsNone(rp.aktionsserver_lesen(Kaputt(), 'ich'))

    def test_nicht_lesbar_ist_grund_nur_mit_schalter(self):
        for einparken in (False, True):
            b = beobachtung(einparken)
            b['dienstserver'] = None
            bereit, zeilen = bewerte(b, einparken)
            self.assertEqual(bereit, not einparken, zeilen[-1])
            if einparken:
                self.assertIn('Server von Planer und Prüfdienst nicht lesbar', zeilen[-1])


class AufrufTest(unittest.TestCase):

    def test_option_da(self):
        text = (HIER / 'raumfahrt_pruefen.py').read_text(encoding='utf-8')
        self.assertIn("p.add_argument('--einparken', action='store_true'", text)
        self.assertIn('einparken=a.einparken', text)
        self.assertIn('a.freikommen,\n                                     a.einparken)', text)


if __name__ == '__main__':
    unittest.main()

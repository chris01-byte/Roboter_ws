"""Baum der Raumfahrt mit Freikommen (Paket Freikommen, Commit F6).

Entwurf Freikommen 3.4 und 7.2, Entscheidung des Integrators 4.7: Der
heutige Teilbaum steht Element fuer Element unveraendert als erstes Kind
eines aeusseren RecoveryNode; der zweite Zweig ruft den Knoten freikommen
(BackUp) und plant danach in ForceSuccess neu. Der heutige Baum bleibt
unveraendert (eigener Test in robot_bringup).
"""
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

_HIER = Path(__file__).resolve().parent
_BAEUME = _HIER.parent / 'behavior_trees'
HEUTE = _BAEUME / 'navigate_to_pose_raumfahrt.xml'
MIT_FREIKOMMEN = _BAEUME / 'navigate_to_pose_raumfahrt_freikommen.xml'
_REPO = _HIER.parents[2]
sys.path.insert(0, str(_HIER.parent))

from mission_manager import freikommen_meldung as F  # noqa: E402


def gleich(a, b, pfad='') -> list:
    """Unterschiede zweier Elemente (Name, Attribute, Kinder; Leerraum egal)."""
    pfad = f'{pfad}/{a.tag}'
    fehler = []
    if a.tag != b.tag:
        return [f'{pfad}: {a.tag} != {b.tag}']
    if a.attrib != b.attrib:
        fehler.append(f'{pfad}: {a.attrib} != {b.attrib}')
    if (a.text or '').strip() != (b.text or '').strip():
        fehler.append(f'{pfad}: Text')
    kinder_a, kinder_b = list(a), list(b)
    if len(kinder_a) != len(kinder_b):
        return fehler + [f'{pfad}: {len(kinder_a)} != {len(kinder_b)} Kinder']
    for ka, kb in zip(kinder_a, kinder_b):
        fehler += gleich(ka, kb, pfad)
    return fehler


def _oben(datei):
    wurzel = ET.parse(datei).getroot()
    assert wurzel.get('main_tree_to_execute') == 'MainTree'
    baum = wurzel.find('BehaviorTree')
    assert baum.get('ID') == 'MainTree'
    return wurzel, baum[0]


def _robot_navigation():
    pfad = _REPO / 'src' / 'robot_navigation'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    from robot_navigation import cmd_vel_mission_gate as tor
    from robot_navigation import freikommen as knoten
    from robot_navigation import freikommen_spur as spur
    return tor, knoten, spur


class BaumFreikommen(unittest.TestCase):

    def setUp(self):
        self.wurzel, self.oben = _oben(MIT_FREIKOMMEN)
        _heute_wurzel, self.heute_oben = _oben(HEUTE)

    def test_heutiger_teilbaum_element_fuer_element_gleich(self):
        self.assertEqual(self.oben.tag, 'Sequence')
        self.assertEqual(self.oben.attrib, self.heute_oben.attrib)
        leeren, aussen = list(self.oben)
        heute_leeren, heute_recovery = list(self.heute_oben)
        self.assertEqual(gleich(leeren, heute_leeren), [])
        self.assertEqual(aussen.tag, 'RecoveryNode')
        innen, zweig = list(aussen)
        self.assertEqual(gleich(innen, heute_recovery), [])
        self.assertEqual(innen.get('name'), 'RaumfahrtMitWarten')

    def test_aeusserer_recoverynode_vier_versuche_wie_das_fahrtor(self):
        aussen = list(self.oben)[1]
        self.assertEqual(aussen.get('name'), 'RaumfahrtMitFreikommen')
        self.assertEqual(int(aussen.get('number_of_retries')), 4)
        tor, _knoten, _spur = _robot_navigation()
        self.assertEqual(int(aussen.get('number_of_retries')),
                         tor.FREIKOMMEN_MAX_JE_FAHRT)
        self.assertEqual(F.RUECKFAHRTEN_JE_FAHRT, tor.FREIKOMMEN_MAX_JE_FAHRT)

    def test_zweig_backup_dann_plan_in_forcesuccess(self):
        zweig = list(list(self.oben)[1])[1]
        self.assertEqual(zweig.tag, 'Sequence')
        backup, erfolg = list(zweig)
        self.assertEqual(backup.tag, 'BackUp')
        self.assertEqual(backup.attrib, {
            'name': 'AufEigenerSpurZurueck', 'backup_dist': '0.40',
            'backup_speed': '0.05', 'time_allowance': '15.0',
            'server_name': 'freikommen', 'server_timeout': '2000'})
        self.assertEqual(erfolg.tag, 'ForceSuccess')
        plan, = list(erfolg)
        self.assertEqual(plan.tag, 'ComputePathToPose')
        self.assertEqual(plan.attrib, {
            'goal': '{goal}', 'path': '{path}', 'planner_id': 'GridBased',
            'server_timeout': '2000'})

    def test_genau_ein_backup_und_keine_andere_bewegung(self):
        elemente = [e.tag for e in self.wurzel.iter()]
        self.assertEqual(elemente.count('BackUp'), 1)
        for verboten in ('Spin', 'DriveOnHeading', 'AssistedTeleop', 'RoundRobin',
                         'ClearCostmapAroundRobot', 'ClearCostmapExceptRegion'):
            self.assertNotIn(verboten, elemente)
        self.assertEqual(elemente.count('ClearEntireCostmap'), 1)
        self.assertEqual(elemente.count('Wait'), 1)
        self.assertEqual(elemente.count('RecoveryNode'), 2)
        # feste Portwerte, kein error_code_id (Humble kennt den Port nicht)
        for e in self.wurzel.iter():
            for name, wert in e.attrib.items():
                self.assertNotIn('error_code', name)
                if e.tag == 'BackUp':
                    self.assertFalse(wert.startswith('{'), name)

    def test_fristen_wie_waechter_und_knoten(self):
        backup = next(e for e in self.wurzel.iter() if e.tag == 'BackUp')
        frist = float(backup.get('time_allowance')) + float(backup.get('server_timeout')) / 1000
        self.assertEqual(frist, F.ANFRAGE_HOECHSTENS_S)
        _tor, knoten, spur = _robot_navigation()
        # Strecke und Tempo des Ziels sind im Knoten nur Obergrenzen
        self.assertEqual(float(backup.get('backup_dist')), spur.RUECK_MAX_M)
        self.assertGreaterEqual(float(backup.get('backup_speed')), knoten.BEFEHL_MPS)
        self.assertLessEqual(float(backup.get('backup_speed')), 0.05)
        # Die Fahrt des Knotens endet vor dem Zeitrahmen
        ziel = spur.RUECK_MAX_M - 2 * spur.ANHALTEWEG_M
        self.assertLess(ziel / knoten.BEFEHL_MPS + knoten.OHNE_FORTSCHRITT_S
                        + knoten.ZEIT_RESERVE_S, float(backup.get('time_allowance')))
        self.assertEqual(backup.get('server_name'), knoten.ACTION_NAME)

    def test_beide_baeume_werden_installiert(self):
        setup = (_HIER.parent / 'setup.py').read_text(encoding='utf-8')
        self.assertIn("glob('behavior_trees/*.xml')", setup)


if __name__ == '__main__':
    unittest.main()

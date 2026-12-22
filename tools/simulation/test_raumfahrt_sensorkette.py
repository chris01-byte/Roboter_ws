"""Nachgespielte Sensorkette, Sensorhalte und Weiterfahren in der Simulation (KONZEPT 10.42)."""
import ast
import copy
import json
import math
import sys
from pathlib import Path

import pytest

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _p in (HIER, REPO / 'src' / 'robot_state_estimation'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import raumfahrt_messgroessen as mg  # noqa: E402
import raumfahrt_sensorkette as sk  # noqa: E402
import raumfahrt_sim as rs  # noqa: E402
import raumfahrt_stoerungen as rst  # noqa: E402
from robot_state_estimation.hwt601_fusion_health import Hwt601FusionHealth  # noqa: E402

GRUNDRISSE = HIER / 'raumfahrt_grundrisse'
TOR = REPO / 'src' / 'robot_navigation' / 'robot_navigation' / 'cmd_vel_mission_gate.py'
WACHE = REPO / 'src' / 'robot_state_estimation' / 'robot_state_estimation' / \
    'hwt601_fusion_guard.py'
NEU = {'wiederfinden': 'selbst', 'wiederfinden_heck_bestaetigt': 'true',
       'wiederfinden_bewegung_scharf': 'true', 'einparken': 'true', 'annaeherung': 'true',
       'sensorheilung': 'true', 'weiterfahren': 'true'}


# ---------------------------------------------------------------------------
#  Prozess raumfahrt_sensorkette
# ---------------------------------------------------------------------------

def test_schluessel_streng():
    assert sk.sensorkette_pruefen(None) is None
    assert sk.sensorkette_pruefen(True) == {} and sk.sensorkette_pruefen({}) == {}
    voll = {'radluecken': {'saat': 3, 'abstand_s': [15, 45], 'dauer_s': [0.25, 0.9]}}
    assert sk.sensorkette_pruefen(voll) == {'radluecken': {
        'saat': 3, 'abstand_s': [15.0, 45.0], 'dauer_s': [0.25, 0.9]}}
    for falsch in (False, 1, 'true', {'luecken': {}}, {'radluecken': {}},
                   {'radluecken': dict(voll['radluecken'], saat=True)},
                   {'radluecken': dict(voll['radluecken'], saat=1.0)},
                   {'radluecken': dict(voll['radluecken'], abstand_s=[45, 15])},
                   {'radluecken': dict(voll['radluecken'], abstand_s=[0, 15])},
                   {'radluecken': dict(voll['radluecken'], dauer_s=[0.2, math.inf])},
                   {'radluecken': dict(voll['radluecken'], dauer_s=[0.2, 31.0])},
                   {'radluecken': dict(voll['radluecken'], mehr=1)}):
        with pytest.raises(ValueError):
            sk.sensorkette_pruefen(falsch)


def test_aussetzer_wiederholbar_und_in_den_grenzen():
    konfig = sk.sensorkette_pruefen({'radluecken': {
        'saat': 3, 'abstand_s': [15, 45], 'dauer_s': [0.25, 0.9]}})
    a, b = sk.radluecken_ziehen(konfig, 600.0), sk.radluecken_ziehen(konfig, 600.0)
    assert a == b and 10 <= len(a) <= 40
    ende = 0.0
    for t, dauer in a:
        assert 15.0 - 1e-3 <= t - ende <= 45.0 + 1e-3 and 0.25 <= dauer <= 0.9
        ende = t + dauer
    konfig['radluecken']['saat'] = 4
    assert sk.radluecken_ziehen(konfig, 600.0) != a
    assert sk.radluecken_ziehen({}, 600.0) == [] and sk.radluecken_ziehen(None, 600.0) == []


def test_steuerung_liest_nur_eine_gueltige_dauer():
    assert sk.rad_aus_lesen('{"rad_aus_s": 0.6}') == 0.6
    for text in ('', '[]', '{}', '{"rad_aus_s": 0}', '{"rad_aus_s": true}',
                 '{"rad_aus_s": "1"}', '{"rad_aus_s": 31}', '{"rad_aus_s": -1}'):
        assert sk.rad_aus_lesen(text) is None, text


def test_themen_wie_die_sensorpruefung_des_fahrtors():
    """Jedes Thema, das die Sensorprüfung mit Antrieb liest, sendet der Prozess oder (Zustand
    des Antriebs) die Anlage; der Stand des Fahrtors heißt überall gleich."""
    wache = WACHE.read_text(encoding='utf-8')
    gelesen = {k.value for k in ast.walk(ast.parse(wache)) if isinstance(k, ast.Constant)
               and isinstance(k.value, str) and k.value.startswith('/')}
    gesendet = {sk.ROH_THEMA, sk.GIER_THEMA, sk.RAD_THEMA, sk.ROH_STATUS_THEMA,
                sk.GIER_STATUS_THEMA}
    # /shadow/hwt601/wheel_status_json liest sie nur ohne Antrieb
    assert gelesen == gesendet | {'/base_hardware/state_json',
                                  '/shadow/hwt601/wheel_status_json'}
    assert sk.RAD_THEMA == rs.RAD_THEMA
    assert "'/base_hardware/state_json'" in (HIER / 'raumfahrt_sim.py').read_text(
        encoding='utf-8')
    assert f"String, '{mg.SENSORSTAND_THEMA}', 10)" in TOR.read_text(encoding='utf-8')
    sys.path.insert(0, str(REPO / 'tools' / 'kartierung'))
    import raumfahrt_pruefen as rp
    assert mg.SENSORSTAND_THEMA == rp.HWT_STATUS


class Kette:
    """Sensorprüfung des Fahrtors mit den Status und Takten der nachgespielten Kette."""

    def __init__(self, heilend):
        self.health = Hwt601FusionHealth(True, observer='test', self_healing=heilend)
        self.t = 100.0

    def lauf(self, dauer, rad=True, stumm=False):
        """10-ms-Takte -> Menge der Gründe; Radmessung alle 60 ms, Status alle 0,5 s."""
        gruende = set()
        for _ in range(int(round(dauer / 0.01))):
            self.t = round(self.t + 0.01, 6)
            n = int(round(self.t * 100))
            for name in ('raw', 'yaw'):
                self.health.sample(name, self.t, self.t, self.t)
            if rad and not stumm and n % 6 == 0:
                self.health.sample('wheel', self.t, self.t, self.t)
            if n % 50 == 0:
                self.health.status('raw', sk.kreisel_stand(), self.t)
                self.health.status('yaw', sk.gier_stand(), self.t)
            if n % 2 == 0:
                self.health.status('wheel', copy.deepcopy(sk.antrieb_vertrag(stumm)), self.t)
            if n % 5 == 0:
                gruende.add(self.health.motion_failure(self.t))
        return gruende


@pytest.mark.parametrize('heilend', [False, True])
def test_gesunde_kette_gibt_frei_und_bleibt_es(heilend):
    k = Kette(heilend)
    k.lauf(1.0)
    assert k.lauf(5.0) == {None} and k.health.recovery_state == 'HEALTHY'


def test_aussetzer_wie_in_k6v_verriegeln_ohne_und_heilen_mit_selbstheilung():
    """Drei Aussetzer von 0,6 s: Ohne Selbstheilung ist die Sensorprüfung danach bis zum
    Neustart verriegelt (K-6v), mit ihr heilt sie jedes Mal."""
    ohne, mit = Kette(False), Kette(True)
    for k in (ohne, mit):
        k.lauf(1.0)
        for _ in range(3):
            gruende = k.lauf(0.6, rad=False)
            assert any(g and g.startswith('wheel_') for g in gruende)
            k.lauf(10.0)
    assert ohne.health.recovery_state == 'TERMINAL_FAULT' and ohne.health.latched_fault
    assert mit.health.recovery_state == 'HEALTHY' and mit.health.latched_fault is None
    assert mit.health.healings == 3


def test_ein_takt_mehr_aussetzer_unter_der_frist_haelt_nicht():
    k = Kette(True)
    k.lauf(1.0)
    assert k.lauf(0.12, rad=False) == {None}


def test_stumme_motoren_halten_und_die_luecke_ueber_drei_sekunden_bleibt_sichtbar():
    k = Kette(True)
    k.lauf(1.0)
    k.lauf(5.0, stumm=True)
    assert k.health.recovery_state == 'HOLD' and k.health.latched_fault is None
    k.lauf(0.3)
    stand = k.health.healing_state(k.t)
    assert stand['radluecke_s'] > 3.0          # danach fährt nur ein neuer Auftrag
    k.lauf(10.0)
    assert k.health.recovery_state == 'HEALTHY'


# ---------------------------------------------------------------------------
#  Manifest: Schlüssel, Ereignisse, Erwartungen
# ---------------------------------------------------------------------------

def _manifest(tmp_path, **szenario):
    m = json.loads((GRUNDRISSE / 'g1_wf_umsehen.json').read_text(encoding='utf-8'))
    m['welt_aus'] = str((GRUNDRISSE / m['welt_aus']).resolve())
    s = {k: v for k, v in m['szenarien'][0].items()
         if k in ('id', 'beschreibung', 'raum', 'start')}
    m['szenarien'] = [dict(s, erwartet={'mission': ['success']}, **szenario)]
    pfad = tmp_path / 'm.json'
    pfad.write_text(json.dumps(m), encoding='utf-8')
    return pfad


def _laden(tmp_path, **szenario):
    return rs.lade_manifest(_manifest(tmp_path, **szenario))


def test_ereignisse_und_selbstheilung_nur_mit_sensorkette(tmp_path):
    luecke = {'id': 'l', 'art': 'radluecke', 'nach': {'auftrag': 1, 'gefahren_m': 1.0},
              'dauer_s': 0.6}
    _laden(tmp_path, sensorkette=True, ereignisse=[luecke], schalter=NEU)
    _laden(tmp_path, sensorkette=True, ereignisse=[luecke])
    with pytest.raises(ValueError, match='sensorkette'):
        _laden(tmp_path, ereignisse=[luecke])
    with pytest.raises(ValueError, match='sensorheilung=true nur'):
        _laden(tmp_path, schalter=NEU)
    with pytest.raises(ValueError, match='dauer_s'):
        _laden(tmp_path, sensorkette=True, ereignisse=[dict(luecke, dauer_s=31.0)])
    with pytest.raises(ValueError, match='sensorkette'):
        _laden(tmp_path, sensorkette='ja')
    assert set(rst.SENSORKETTE_ARTEN) <= set(rst.EREIGNIS_SCHLUESSEL)
    assert rst.SENSORKETTE_DAUER_MAX_S == sk.LUECKE_MAX_S


def test_schalter_nur_in_gueltigen_verbindungen(tmp_path):
    for falsch, text in ((dict(NEU, wiederfinden_heck_bestaetigt='false'), 'heck_bestaetigt'),
                         (dict(NEU, sensorheilung='false'), 'weiterfahren=true nur'),
                         (dict(NEU, wiederfinden_bewegung_scharf='false'),
                          'weiterfahren=true nur mit wiederfinden_bewegung_scharf'),
                         ({'sensorheilung': 'true', 'weiterfahren': 'true'},
                          'weiterfahren=true nur')):
        with pytest.raises(ValueError, match=text):
            _laden(tmp_path, sensorkette=True, schalter=falsch)


def test_start_mehrdeutig_nur_mit_selbst(tmp_path):
    _laden(tmp_path, sensorkette=True, schalter=NEU, start_mehrdeutig=True)
    with pytest.raises(ValueError, match='start_mehrdeutig'):
        _laden(tmp_path, sensorkette=True, schalter={'wiederfinden': 'suchen'},
               start_mehrdeutig=True)
    with pytest.raises(ValueError, match='start_mehrdeutig'):
        _laden(tmp_path, sensorkette=True, schalter=NEU, start_mehrdeutig=False)


def test_erwartungen_nur_mit_sensorkette():
    ev = [{'id': 'aus', 'art': 'motoren_stumm'}, {'id': 'l', 'art': 'radluecke'}]
    mg.erwartet_sensorkette_pruefen({'mission': ['success']}, False, ev)
    voll = {'sensorhalte_mindestens': 2, 'sensoren_nie_verriegelt': True,
            'wartet_mindestens': 1, 'keine_fahrt_nach': 'aus'}
    assert set(voll) == set(mg.ERWARTET_SENSORKETTE) <= rs.ERWARTET_SCHLUESSEL
    mg.erwartet_sensorkette_pruefen(voll, True, ev)
    with pytest.raises(ValueError, match='sensorkette'):
        mg.erwartet_sensorkette_pruefen(voll, False, ev)
    for art in ('notaus', 'abbrechen'):                # jeder Halt durch einen Menschen
        mg.erwartet_sensorkette_pruefen({'keine_fahrt_nach': 'h'}, True,
                                        [{'id': 'h', 'art': art}])
    for falsch in ({'sensorhalte_mindestens': 0}, {'wartet_mindestens': True},
                   {'sensoren_nie_verriegelt': False}, {'keine_fahrt_nach': 'l'}):
        with pytest.raises(ValueError):
            mg.erwartet_sensorkette_pruefen(falsch, True, ev)


def test_mit_sensorkette_keine_abweichung_am_fahrtor():
    """Ohne die Kette genau die Abweichung von vorher; mit ihr prüft das Fahrtor wie am Roboter."""
    ohne, mit = rs.jazzy_zusatz(REPO), rs.jazzy_zusatz(REPO, sensorkette=True)
    assert ohne['cmd_vel_mission_gate']['ros__parameters'] == {'require_hwt601_fusion': False}
    assert 'cmd_vel_mission_gate' not in mit
    assert {k: v for k, v in ohne.items() if k != 'cmd_vel_mission_gate'} == mit
    assert rs.zusatz_pruefen(mit, REPO, sensorkette=True) == []
    assert rs.zusatz_pruefen(ohne, REPO) == []
    assert rs.zusatz_pruefen(mit, REPO) and rs.zusatz_pruefen(ohne, REPO, sensorkette=True)


def test_mit_selbst_wartet_nav2_wie_am_roboter_auf_den_ersten_standort():
    """Humble wartet beim Einschalten der globalen Kostenkarte ohne Frist; Jazzy gäbe nach
    60 s auf. Nur mit der Stufe selbst: Nur dort sucht Amadeus schon vor dem ersten Standort."""
    def schalter(stufe):
        return rs.schalter_fuer({'schalter': {
            'wiederfinden': stufe, 'wiederfinden_heck_bestaetigt': 'true'}})
    selbst, umsehen = schalter('selbst'), schalter('umsehen')
    mit = rs.jazzy_zusatz(REPO, schalter=selbst)
    assert mit.pop(rs.KOSTENKARTE_GLOBAL) == {
        'ros__parameters': {'initial_transform_timeout': rs.KARTE_WARTEN_S}}
    assert mit == rs.jazzy_zusatz(REPO, schalter=umsehen) == rs.jazzy_zusatz(REPO)
    assert rs.zusatz_pruefen(mit, REPO, schalter=selbst)          # fehlt
    assert rs.zusatz_pruefen(rs.jazzy_zusatz(REPO, schalter=selbst), REPO, schalter=selbst) == []
    assert rs.zusatz_pruefen(rs.jazzy_zusatz(REPO, schalter=selbst), REPO, schalter=umsehen)
    anders = rs.jazzy_zusatz(REPO, schalter=selbst)
    anders[rs.KOSTENKARTE_GLOBAL]['ros__parameters']['initial_transform_timeout'] = 60.0
    assert rs.zusatz_pruefen(anders, REPO, schalter=selbst)
    # länger als jeder Lauf dauern kann
    assert rs.KARTE_WARTEN_S > 3 * 900.0
    assert rs.sim_abweichungen(sensorkette=True) == []
    assert rs.sim_abweichungen() == [['cmd_vel_mission_gate', 'require_hwt601_fusion', False]]


# ---------------------------------------------------------------------------
#  Messgrößen
# ---------------------------------------------------------------------------

def _z(t, zustand='HEALTHY', bereit=True, grund='raw_sources_ready', verriegelt=None, heil=0,
       luecke=0.0, neu=False):
    return (t, zustand, bereit, grund, verriegelt, heil, luecke, neu)


def test_zeile_aus_dem_stand_des_fahrtors():
    daten = {'recovery_state': 'HOLD', 'hwt_motion_ready': False, 'latched_fault': None,
             'reason': 'wheel_missing_stale_or_invalid',
             'selbstheilung': {'heilungen': 2, 'radluecke_s': 0.4123,
                               'neuer_auftrag_noetig': False}}
    z = mg.sensorstand_zeile(daten, 12.3456)
    assert z == (12.346, 'HOLD', False, 'wheel_missing_stale_or_invalid', None, 2, 0.412, False)
    assert len(z) == len(mg.SENSORSTAND_SPALTEN)
    assert mg.sensorstand_zeile('kaputt', 1.0) is None
    # ohne Selbstheilung fehlt der Block
    assert mg.sensorstand_zeile({'recovery_state': 'HEALTHY'}, 1.0)[5:] == (None, None, None)
    # nur die laufende Lücke und die Zeit ändern sich: keine neue Zeile
    assert not mg.sensorstand_zeile_neu([z], mg.sensorstand_zeile(dict(
        daten, selbstheilung=dict(daten['selbstheilung'], radluecke_s=0.9)), 13.0))
    assert mg.sensorstand_zeile_neu([z], _z(13.0))


def test_halte_dauer_und_verriegelt():
    verlauf = [_z(1.0, 'STARTUP', False, 'required_status_missing'), _z(2.0),
               _z(10.0, 'HOLD', False, 'wheel_x'), _z(10.6, 'RECOVERY_VALIDATION', False, 'r'),
               _z(11.6), _z(20.0, 'HOLD', False, 'raw_x'), _z(25.0, heil=2)]
    m = mg.sensorstand_messen(verlauf, 5.0, 40.0)
    assert m['halte'] == [[10.0, 1.6, 'wheel_x'], [20.0, 5.0, 'raw_x']] and m['halte_zahl'] == 2
    assert m['verriegelt'] is None and m['heilungen'] == 2
    assert m['fahrtor_zu_s'] == pytest.approx(6.6)
    # Halt vor „bereit“ zählt nicht, ein offener bleibt offen
    m = mg.sensorstand_messen(verlauf[:3], 5.0, 15.0)
    assert m['halte'] == [[10.0, None, 'wheel_x']] and m['fahrtor_zu_s'] == pytest.approx(5.0)
    for ende in (_z(30.0, 'TERMINAL_FAULT', False, 'x', 'wheel_recovery_attempt_limit'),
                 _z(30.0, 'TERMINAL_FAULT', False, 'x')):
        assert mg.sensorstand_messen(verlauf + [ende], 5.0, 40.0)['verriegelt']
    leer = mg.sensorstand_messen([], 5.0, 40.0)
    assert leer['gelesen'] is False and leer['halte_zahl'] == 0


def test_ohne_selbstheilung_bleibt_das_fahrtor_nach_dem_halt_zu():
    """K-6v: Die Sensoren sind wieder gesund, das Fahrtor bleibt bis zum Ende der Fahrt zu."""
    verlauf = [_z(2.0), _z(10.0, 'HOLD', False, 'wheel_x'), _z(11.6, 'HEALTHY', False, 'wartet')]
    m = mg.sensorstand_messen(verlauf, 5.0, 60.0)
    assert m['halte'] == [[10.0, 1.6, 'wheel_x']] and m['fahrtor_zu_s'] == pytest.approx(50.0)


def _m(t, zustand, phase, auftrag='go_to_room'):
    return (t, zustand, phase, '', {'type': auftrag} if zustand == 'running' else None)


def test_wartezeiten_der_raumfahrt():
    missionen = [_m(5.0, 'running', 'fahre_zum_raum'), _m(10.0, 'running', 'wartet'),
                 _m(14.0, 'running', 'nav2_ziel_senden'), _m(30.0, 'running', 'wartet'),
                 _m(33.0, 'failed', 'fehler')]
    m = mg.wartet_messen(missionen, 0.0, 60.0)
    assert m == {'wartet': [[10.0, 4.0], [30.0, 3.0]], 'wartet_zahl': 2, 'wartet_s': 7.0}
    assert mg.wartet_messen(missionen[:4], 0.0, 40.0)['wartet'][-1] == [30.0, 10.0]
    assert mg.wartet_messen([], 0.0, 1.0)['wartet_zahl'] == 0
    sys.path.insert(0, str(REPO / 'src' / 'mission_manager'))
    from mission_manager import weiterfahrt
    assert mg.PHASE_WARTET == weiterfahrt.PHASE_WARTET


def test_fahrt_nach_stummen_motoren():
    plan = [{'id': 'aus', 'art': 'motoren_stumm', 'ausgefuehrt': True, 't_s': 10.0,
             'info': {'t_ende_s': 16.0}}]
    befehle = {'/cmd_vel': [(9.0, 0.1, 0.0), (17.0, 0.0, 0.0)]}
    assert mg.fahrt_nach_ereignis(plan, 'aus', befehle, 60.0) == {
        'gerechnet': True, 'ab_s': 16.0, 'bis_s': 60.0, 'nicht_null': 0}
    befehle['/cmd_vel'].append((18.0, 0.05, 0.0))
    assert mg.fahrt_nach_ereignis(plan, 'aus', befehle, 60.0)['nicht_null'] == 1
    # nur bis zum nächsten Auftrag; einer von vorher zählt nicht
    assert mg.fahrt_nach_ereignis(plan, 'aus', befehle, 60.0, (2.0, None, 17.5)) == {
        'gerechnet': True, 'ab_s': 16.0, 'bis_s': 17.5, 'nicht_null': 0}
    # NOT-AUS und Abbruch in der App haben keine Dauer: ab dem Druck, nach dem Auslaufen
    for art in ('notaus', 'abbrechen'):
        app = [{'id': 'h', 'art': art, 'ausgefuehrt': True, 't_s': 16.0, 'info': {'v': 0.1}}]
        assert mg.fahrt_nach_ereignis(app, 'h', befehle, 60.0) == {
            'gerechnet': True, 'ab_s': 17.0, 'bis_s': 60.0, 'nicht_null': 1}
    assert mg.fahrt_nach_ereignis(plan, 'anders', befehle, 60.0) == {'gerechnet': False}
    assert mg.fahrt_nach_ereignis([dict(plan[0], ausgefuehrt=False)], 'aus', befehle,
                                  60.0) == {'gerechnet': False}


# ---------------------------------------------------------------------------
#  Bewegungsfenster der Stufe selbst
# ---------------------------------------------------------------------------

def _verlauf(stuecke):
    """50-Hz-Verlauf aus [(Dauer, v, w)] ab t = 0."""
    aus, t, x, gier, weg = [], 0.0, 0.0, 0.0, 0.0
    for dauer, v, w in stuecke:
        for _ in range(int(round(dauer * 50))):
            t += 0.02
            x, gier, weg = x + v * 0.02, gier + w * 0.02, weg + abs(v) * 0.02
            aus.append((round(t, 3), x, 0.0, gier, v, w, weg, 1.0))
    return aus


SELBST = ('suche_dreht', 'suche_faehrt')


def test_schritte_vorwaerts_nur_mit_selbst_und_nur_in_den_grenzen():
    """0,28 m mit 0,05 m/s bei ready false: mit selbst erlaubt, mit umsehen ein Verstoß."""
    verlauf = _verlauf([(3.0, 0.0, 0.0), (5.6, 0.05, 0.0), (3.0, 0.0, 0.0)])
    bereit, missionen = [(0.0, False)], []
    befehle = {'/cmd_vel': [(r[0], r[4], r[5]) for r in verlauf]}

    def messen(erlaubt, verlauf=verlauf, befehle=befehle, missionen=missionen):
        fenster = mg.bewegungsfenster(missionen, bereit, [], erlaubt, verlauf, 0.0, 12.0)
        return mg.bewegung_ausserhalb(verlauf, befehle, fenster, (), 0.0, 12.0)
    assert messen(SELBST)['erfuellt'] is True
    umsehen = messen(('suche_dreht',))
    assert umsehen['erfuellt'] is False and umsehen['vorwaerts_in_suche'] > 0
    # schneller als der Schritt: auch mit selbst ein Verstoß
    schnell = _verlauf([(3.0, 0.0, 0.0), (3.0, 0.08, 0.0), (3.0, 0.0, 0.0)])
    assert messen(SELBST, schnell, {'/cmd_vel': [(r[0], r[4], r[5]) for r in schnell]})[
        'vorwaerts_in_suche'] > 0
    # rückwärts nie
    zurueck = _verlauf([(3.0, 0.0, 0.0), (3.0, -0.04, 0.0), (3.0, 0.0, 0.0)])
    assert messen(SELBST, zurueck, {'/cmd_vel': [(r[0], r[4], r[5]) for r in zurueck]})[
        'erfuellt'] is False
    # mehr Weg, als alle Schritte eines Verlusts zusammen dürfen
    weit = _verlauf([(3.0, 0.0, 0.0), (23.0, 0.05, 0.0), (3.0, 0.0, 0.0)])
    fenster = mg.bewegungsfenster([], bereit, [], SELBST, weit, 0.0, 29.0)
    assert mg.bewegung_ausserhalb(weit, {'/cmd_vel': []}, fenster, (), 0.0, 29.0)[
        'erfuellt'] is False


def test_in_der_wartenden_raumfahrt_nur_mit_selbst():
    verlauf = _verlauf([(3.0, 0.0, 0.0), (2.0, 0.0, 0.15), (3.0, 0.0, 0.0)])
    missionen = [_m(0.0, 'running', 'wartet')]
    fenster = mg.bewegungsfenster(missionen, [(0.0, False)], [], SELBST, verlauf, 0.0, 8.0)
    assert [f['art'] for f in fenster] == ['S'] and fenster[0]['vorwaerts'] is True
    assert mg.bewegungsfenster(missionen, [(0.0, False)], [], ('suche_dreht',), verlauf, 0.0,
                               8.0) == []


def test_grenzen_der_schritte_wie_im_fahrtor():
    werte = {}
    for k in ast.parse(TOR.read_text(encoding='utf-8')).body:
        if isinstance(k, ast.Assign) and isinstance(k.value, ast.Constant):
            werte[k.targets[0].id] = k.value.value
    assert mg.SCHRITT_V_MAX == werte['LOOK_AROUND_BLIND_SPEED_MPS']
    assert mg.SCHRITT_WEG_MAX_M == werte['LOOK_AROUND_STEP_MAX_M']
    assert mg.SCHRITTE_JE_VERLUST == werte['LOOK_AROUND_STEP_MAX_WINDOWS']


def test_logzeilen_des_schritts_vorwaerts_wie_im_produkt():
    tor = TOR.read_text(encoding='utf-8')
    assert "f'gerade vorwaerts (Schritt '" in tor and "'Verlust)')" in tor
    assert mg.TOR_SCHRITT_BEGINNT.match(
        'Umsehen-Fenster 3 beginnt gerade vorwaerts (Schritt 1 von 3 in diesem Verlust).'
    ).groups() == ('3', '1', '3')
    knoten = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
              / 'localization_look_around.py').read_text(encoding='utf-8')
    assert "f', {step.moved:.2f} m vorwärts.'" in knoten
    assert mg.KNOTEN_ERGEBNIS.match('Umsehen-Fenster 3: turned, 0.28 m vorwärts.').groups() == (
        '3', 'turned', None, '0.28', 'm vorwärts')
    zeile = '[{k}-7] [WARN] [{t:.6f}] [{k}]: {x}'
    text = '\n'.join([
        zeile.format(k='cmd_vel_mission_gate', t=1005.0, x='Umsehen-Fenster 3 beginnt gerade '
                     'vorwaerts (Schritt 1 von 3 in diesem Verlust).'),
        zeile.format(k='localization_look_around', t=1011.0,
                     x='Umsehen-Fenster 3: turned, 0.28 m vorwärts.'),
        zeile.format(k='localization_look_around', t=1012.0,
                     x='Umsehen-Fenster 4: turned, 89.8 Grad.')])
    log = mg.umsehen_log(text, 1000.0)
    assert log['tor_schritt_beginnt'] == [[5.0, 3, 1, 3]]
    assert log['knoten'] == [[11.0, 3, 'turned', '', 0.28, 'm'], [12.0, 4, 'turned', '', 89.8]]
    # ohne Schritte derselbe Aufbau wie vorher
    assert set(mg.umsehen_log('', 0.0)) == {'tor_beginnt', 'tor_beendet', 'knoten',
                                            'waechter_offen', 'waechter_zu'}


# ---------------------------------------------------------------------------
#  Geisterpunkte hinter dem Mast
# ---------------------------------------------------------------------------

def test_geisterpunkte_streng():
    gut = {'id': 'g', 'art': 'geisterpunkte', 'nach': {'bereit_s': 0.5}, 'dauer_s': 1.0,
           'punkte': [[-0.12, 0.25], [-0.13, -0.2]]}
    aus = rst.ereignisse_pruefen([gut])
    assert aus[0]['punkte'] == [[-0.12, 0.25], [-0.13, -0.2]] and aus[0]['dauer_s'] == 1.0
    for falsch in ({'punkte': []}, {'punkte': [[0.1]]}, {'punkte': [[0.1, 1.2]]},
                   {'punkte': [[0.1, 'x']]}, {'punkte': [[0.1, 0.1]] * 41}, {'dauer_s': 11.0},
                   {'dauer_s': 0}):
        with pytest.raises(ValueError):
            rst.ereignisse_pruefen([dict(gut, **falsch)])


def test_geisterpunkte_liegen_im_scan_wo_sie_sollen():
    """Zurückgerechnet mit der Lage des Lasers trifft jeder Punkt seine Stelle auf 5 mm, auch
    in der Mastmaske; alle anderen Strahlen bleiben."""
    import numpy as np
    n = 2160
    winkel = np.arange(n) * 2 * math.pi / n
    leer = np.full(n, np.inf)
    punkte = [[-0.125, 0.245], [-0.13, 0.0], [0.4, -0.3]]
    scan = rst.geisterpunkte_einsetzen(winkel, leer, punkte, rs.LASER_TF)
    belegt = np.flatnonzero(np.isfinite(scan))
    assert len(belegt) == 9 and np.isinf(leer).all()
    g = rs.LASER_TF[3]
    x = rs.LASER_TF[0] + scan[belegt] * np.cos(winkel[belegt] + g)
    y = rs.LASER_TF[1] + scan[belegt] * np.sin(winkel[belegt] + g)
    for px, py in punkte:
        assert np.min(np.hypot(x - px, y - py)) < 0.005


# ---------------------------------------------------------------------------
#  Manifest g1_selbst.json: die Halte aus K-6v auf einem erfundenen Grundriss
# ---------------------------------------------------------------------------
G1_SELBST = GRUNDRISSE / 'g1_selbst.json'
SCHALTER_NEU = dict(NEU, wiederfinden_bewegung_scharf='true')
SCHALTER_K6V = {'wiederfinden': 'suchen', 'wiederfinden_bewegung_scharf': 'true',
                'einparken': 'true', 'annaeherung': 'true'}


@pytest.fixture(scope='module')
def g1_selbst():
    return rs.lade_manifest(G1_SELBST)


def test_g1_selbst_jede_stoerung_mit_den_schaltern_von_k6v_als_gegenprobe(g1_selbst):
    """Szenarien _vorher: dieselbe Störung (oder ihr Anfang) mit den Schaltern von K-6v; sie
    müssen scheitern, sonst löste die Störung den Fehler von damals gar nicht aus."""
    s = {x['id']: x for x in g1_selbst['szenarien']}
    assert g1_selbst['bewertung'] == 2 and len(s) == 15
    vorher = [n for n in s if n.endswith('_vorher')]
    assert vorher == ['nf_g1_aussetzer_vorher', 'nf_g1_tuer_kurz_zu_vorher',
                      'nf_g1_alte_marken_vorher']
    for name, x in s.items():
        assert x['sensorkette'] is True and x['erwartet']['kein_kontakt'] is True, name
        if name in vorher:
            neu = s[name.removesuffix('_vorher')]
            assert x['schalter'] == SCHALTER_K6V and x['erwartet']['mission'] == ['failed']
            assert neu['erwartet']['mission'] == ['success']
            assert x['ereignisse'] == neu['ereignisse'][:len(x['ereignisse'])]
            assert (x['start'], x['raum'], x.get('auftraege')) == (
                neu['start'], neu['raum'], neu.get('auftraege'))
        else:
            assert x['schalter'] == SCHALTER_NEU, name
            assert x['erwartet']['sensoren_nie_verriegelt'] is True, name


def test_g1_selbst_tuer_und_marken_an_der_richtigen_stelle(g1_selbst):
    """Die Sperre füllt genau die Tür Zimmer/Durchgang; die Geisterpunkte liegen auf der
    hinteren Kante der gepolsterten Kontur im Abschnitt, den der Laser nicht sieht."""
    tueren = [list(t) for t in g1_selbst['welt']['grundriss']['durchgaenge']]
    for x in g1_selbst['szenarien']:
        for e in x.get('ereignisse') or ():
            if 'rechteck' in e:
                assert e['rechteck'] in tueren, x['id']
            for px, py in e.get('punkte') or ():
                blick = math.degrees(math.atan2(py - rs.LASER_TF[1], px - rs.LASER_TF[0]))
                assert px == -0.13 and abs(py) <= 0.25 and abs(blick) > 146.0, x['id']


def test_g1_selbst_nach_notaus_und_abbruch_wird_ruhe_verlangt(g1_selbst):
    s = {x['id']: x for x in g1_selbst['szenarien']}
    assert s['nf_g1_notaus_geraet']['erwartet']['keine_fahrt_nach'] == 'aus'
    for name in ('nf_g1_notaus_wartet', 'nf_g1_abbruch_wartet'):
        x = s[name]
        tuer, ende = x['ereignisse']
        # Nav2 wartet selbst etwa 45 s; bis zum Ende hat die Raumfahrt also schon gewartet
        # (Vorbedingung wartet_mindestens). Die Tür wird erst danach frei
        assert ende['nach'] == {'ereignis': tuer['id'], 'nach_s': 60.0}
        assert tuer['entfernen_nach_s'] == 90.0 and x['erwartet']['wartet_mindestens'] == 1
        assert x['erwartet']['ruhe_am_ende_s'] == 20.0
        assert x['erwartet']['mission'] == ['canceled']


def test_g1_selbst_nach_einem_halt_sieht_er_sich_nicht_um(g1_selbst):
    """Dieselbe Stelle wie nf_g1_versetzt, wo er sich ohne Halt umsieht; hier darf nach
    NOT-AUS oder Abbruch kein Fahrbefehl mehr kommen (Gegenprüfung 22.12.2026)."""
    s = {x['id']: x for x in g1_selbst['szenarien']}
    stelle = s['nf_g1_versetzt']['ereignisse'][0]['ort']
    for name, halt, ruhe in (('nf_g1_notaus_dann_versetzt', 'n1', 60.0),
                             ('nf_g1_umsehen_abbruch', 'a1', 45.0)):
        x = s[name]
        assert next(e for e in x['ereignisse'] if e['art'] == 'versetzen')['ort'] == stelle
        e = x['erwartet']
        assert (e['keine_fahrt_nach'], e['ruhe_am_ende_s']) == (halt, ruhe)
        assert e['abgelehnt_beginnt'] == 'Raumfahrt gesperrt: '
        assert len(x['auftraege']) == 1                # danach schickt ihn niemand los


def test_g1_selbst_start_ist_im_stand_nicht_eindeutig(g1_selbst):
    """Vorbedingung start_mehrdeutig mit dem Produktcode der Suche nachgerechnet; nach einer
    Vierteldrehung ist die Stelle eindeutig, eine Bewegung hilft also."""
    x = next(x for x in g1_selbst['szenarien'] if x.get('start_mehrdeutig'))
    w = g1_selbst['welt']
    for drehung, eindeutig in ((0.0, False), (math.pi / 2, True)):
        start = [x['start'][0], x['start'][1], x['start'][2] + drehung]
        welt = rs.RaumfahrtWelt(start, w['grundriss'])
        gitter, ursprung = rs.karte_rendern(welt, w['aufloesung_m'], w['karten_ursprung'])
        vor = rs.vorpruefen(g1_selbst, dict(x, start=start), gitter, ursprung,
                            mit_abgleich=True)
        assert vor['start']['genug'] is True
        assert vor['abgleich']['angenommen'] is eindeutig, (drehung, vor['abgleich'])

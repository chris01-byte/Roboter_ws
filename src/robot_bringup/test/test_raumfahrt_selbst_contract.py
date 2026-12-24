"""Vertrag der Schalter aus KONZEPT 10.42 in den Startdateien der Raumfahrt.

- ``wiederfinden:=selbst`` (nur mit ``wiederfinden_heck_bestaetigt:=true``):
  wie umsehen mit dem Zusatz; dazu bekommen Lokalisierer, Wächter,
  Umsehen-Knoten und Fahrtor genau die Schalter, mit denen Amadeus seinen
  Standort mit kurzen Bewegungen sucht. Kein Knoten mehr als mit umsehen.
- ``sensorheilung:=true``: Fahrtor ``hwt_selbstheilung``, mission_manager
  ``status_sparsam``, base_hardware ``encoder_selbstheilung`` mit der Meldung
  „Stillstand“, die der EKF als zweite Quelle liest; sonst nichts.
- ``weiterfahren:=true`` (nur mit sensorheilung, einer Stufe ab pruefen und
  wiederfinden_bewegung_scharf):
  nur der mission_manager (``weiterfahren``, ``antriebsbefehl_topic``).
- Ohne die Argumente und mit false: derselbe Lauf wie vorher.

Die letzten Tests starten die echten Knoten (ohne Hardware) mit genau den
Parametern der Startdatei: rclpy übergeht unbekannte Parameter still, und
mehrere Schalter verlangen einander. Ausgewertet wie
test_raumfahrt_launch_contract.py, ohne einen Prozess zu starten.
"""
import dataclasses
from pathlib import Path
import re
import shutil
import sys

import pytest
import yaml

pytest.importorskip('launch')
pytest.importorskip('launch_ros')

from launch.actions import DeclareLaunchArgument  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_raumfahrt_launch_contract import (  # noqa: E402
    ANTRIEB, BASIS, KERN, KERN_NAMEN, Lauf, NAV2_KNOTEN, NUR_LESEN, RAUMFAHRT, SRC, _auswerten,
    _modul, _raumfahrt, braucht_pakete)
from test_raumfahrt_wiederfinden_contract import (  # noqa: E402
    HECK, LOKALISIERER, MISSION, SCHARF, UMSEHEN, WAECHTER, WAECHTER_UMSEHEN, ZAEHLZEILEN,
    _umsehen_knoten_pruefen, karte)

__all__ = ['karte']        # Fixture aus dem Vertrag des Wiederfindens

TOR = 'cmd_vel_mission_gate'
EKF = 'hwt601_mapping_ekf'
STILLSTAND = '/fusion/hwt601/stillstand'
SH = 'sensorheilung'
WF = 'weiterfahren'
PAKETE = ('robot_navigation', 'mission_manager', 'robot_state_estimation', 'base_hardware')
# Zusätzliche Parameter der Stufe selbst gegenüber umsehen mit dem Zusatz
SELBST_MEHR = {
    LOKALISIERER: {'several_views': True, 'settle_pose': True, 'maximum_attempts_per_reset': 3},
    WAECHTER: {'several_views': True, 'persistent_search': True},
    UMSEHEN: {'forward_step': True, 'drive_status_topic': '/fusion/hwt601/status_json'},
    TOR: {'allow_look_around_step': True},
}
# Dazu schaltet der Verwalter von Nav2 den Glätter zuerst ein (siehe
# test_der_glaetter_laeuft_schon_ohne_standort)
VERWALTER = 'lifecycle_manager_navigation'
REIHENFOLGE_SELBST = {VERWALTER: {'node_names': (
    'velocity_smoother', 'controller_server', 'planner_server', 'behavior_server',
    'bt_navigator')}}
MELDUNG_SELBST = (
    'Wiederfinden: Stufe selbst – kennt Amadeus seinen Standort nicht, sucht er ihn mit kurzen '
    'Bewegungen: Er dreht auf der Stelle oder fährt bis zu 30 cm vor, auch gleich nach dem Start '
    'und ohne Raumauftrag, und gibt nicht auf; im Stand rückt er den Standort nach. Der Laser '
    'sieht nur etwa 75 cm über dem Boden: nichts Niedriges und niemand dicht um ihn, Ladekabel '
    'abgezogen (KONZEPT 10.42).')
MELDUNG_SH = (
    'Selbstheilung der Sensoren (sensorheilung:=true): Setzen Kreisel oder Radsensoren aus, hält '
    'Amadeus wie bisher sofort an; sind sie wieder gesund, geht die laufende Raumfahrt von '
    'selbst weiter, ohne Neustart. Nach einem NOT-AUS am Gerät fährt nur ein neuer Auftrag.')
MELDUNG_WF = (
    'Von selbst weiterfahren (weiterfahren:=true): Hält ein Hindernis, eine Person oder ein '
    'Sensor Amadeus an, wartet er und fährt dieselbe Raumfahrt von selbst weiter, sobald es '
    'geht. NOT-AUS und „Fahrt abbrechen“ beenden sie endgültig.')
# So läuft es am Roboter: alle Schalter der Probe zusammen
ALLES = {'wiederfinden': 'selbst', HECK: 'true', SCHARF: 'true', 'einparken': 'true',
         'annaeherung': 'true', SH: 'true', WF: 'true'}


def _stand(tmp_path, monkeypatch, ersetzen=None):
    """Die vier Pakete dieses Stands vor allen anderen auf sys.path (wie ein frisch
    gestarteter Knoten sie fände), unabhängig davon, was installiert ist.
    ``ersetzen``: {(Paket, Datei): Text oder None (Datei fehlt)}. Dazu Bäume und
    Einstellungen des mission_manager über den Paketindex."""
    for paket in PAKETE:
        ordner = tmp_path / f'stand_{paket}'
        shutil.copytree(SRC / paket / paket, ordner / paket,
                        ignore=shutil.ignore_patterns('__pycache__'))
        for name in [paket] + [n for n in list(sys.modules) if n.startswith(paket + '.')]:
            monkeypatch.delitem(sys.modules, name, raising=False)
        monkeypatch.syspath_prepend(str(ordner))
    for (paket, datei), text in (ersetzen or {}).items():
        pfad = tmp_path / f'stand_{paket}' / paket / datei
        if text is None:
            pfad.unlink()
        else:
            pfad.write_text(text, encoding='utf-8')
    vorne = tmp_path / 'praefix'
    teilen = vorne / 'share' / 'mission_manager'
    for unter in ('behavior_trees', 'config'):
        shutil.copytree(SRC / 'mission_manager' / unter, teilen / unter)
    index = vorne / 'share' / 'ament_index' / 'resource_index' / 'packages'
    index.mkdir(parents=True)
    (index / 'mission_manager').write_text('')
    alt = __import__('os').environ.get('AMENT_PREFIX_PATH', '')
    monkeypatch.setenv('AMENT_PREFIX_PATH', f'{vorne}:{alt}' if alt else str(vorne))


def _kern(karte, lauf=None, **argumente):
    return _auswerten(KERN, lauf, karte=karte, **argumente)


def _quelle(paket, datei):
    return (SRC / paket / paket / datei).read_text(encoding='utf-8')


def _ohne_parameter(knoten):
    return dataclasses.replace(knoten, parameter=[])


def _nur_diese_anders(ohne, mit, mehr, name=''):
    """Gleicher Knotensatz und gleiche Zeiten; nur die Knoten in ``mehr`` haben genau die
    genannten Parameter dazu (gleicher Typ), sonst gleicht alles ``ohne``."""
    assert mit.satz() == ohne.satz() and len(mit.knoten) == len(ohne.knoten), name
    for k in mit.knoten:
        vorher = ohne.eins(k.name)
        assert k.zeit == vorher.zeit, (name, k.name)
        assert _ohne_parameter(k) == _ohne_parameter(vorher), (name, k.name)
        if k.name not in mehr:
            assert k == vorher, (name, k.name)
            continue
        assert k.dateien == vorher.dateien, (name, k.name)
        assert k.werte == dict(vorher.werte, **mehr[k.name]), (name, k.name)
        for schluessel, wert in mehr[k.name].items():
            assert type(k.werte[schluessel]) is type(wert), (name, k.name, schluessel)


# --- Konstanten und Argumente -----------------------------------------------------------
def test_konstanten_und_argumente():
    kern = _modul(KERN)
    assert kern.WIEDERFINDEN_STUFEN[-1] == 'selbst'
    assert kern.WIEDERFINDEN_VERLANGT == {'selbst': HECK}
    assert kern.WIEDERFINDEN_WERTE == (
        ('selbst', LOKALISIERER, 'maximum_attempts_per_reset', 3),
        ('selbst', UMSEHEN, 'drive_status_topic', '/fusion/hwt601/status_json'))
    assert 'selbst' not in kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB
    assert kern.WIEDERFINDEN_MELDUNGEN['selbst'] == MELDUNG_SELBST
    assert (kern.SENSORHEILUNG, kern.WEITERFAHREN) == (SH, WF)
    assert kern.SENSORHEILUNG_MELDUNG == MELDUNG_SH
    assert kern.WEITERFAHREN_MELDUNG == MELDUNG_WF
    assert kern.WEITERFAHREN_STUFEN == ('pruefen', 'suchen', 'umsehen', 'selbst')
    # keine Meldung enthält eine Zeile, die das Prüfwerkzeug zählt
    for meldung in (MELDUNG_SELBST, MELDUNG_SH, MELDUNG_WF):
        assert not [z for z in ZAEHLZEILEN if z in meldung]
    for datei, namen in ((KERN, (SH, WF)), (RAUMFAHRT, (SH, WF)), (BASIS, (SH,))):
        modul = _modul(datei)
        deklariert = {e.name: e for e in modul.generate_launch_description().entities
                      if isinstance(e, DeclareLaunchArgument)}
        for name in namen:
            assert deklariert[name].default_value[0].text == 'false', (datei.name, name)
    raumfahrt = _modul(RAUMFAHRT)
    assert raumfahrt.ARGUMENTE[-2:] == (SH, WF)
    text = RAUMFAHRT.read_text(encoding='utf-8')
    # an Kern und Basis
    assert text.count("'sensorheilung': LaunchConfiguration('sensorheilung'),") == 2
    assert text.count("'weiterfahren': LaunchConfiguration('weiterfahren'),") == 1


def test_koepfe_erklaeren_die_schalter():
    kern = ' '.join(w for w in KERN.read_text(encoding='utf-8').split(
        'import importlib.util')[0].split() if w != '#')
    for satz in ('selbst (KONZEPT 10.42, 21.12.2026',
                 'AMADEUS BEWEGT SICH DANN VON SELBST, auch gleich nach dem Start und ohne '
                 'Raumauftrag', '75 cm', 'kein Ladekabel darf stecken',
                 'sensorheilung: Schalter Selbstheilung der Sensoren',
                 'weiterfahren: Schalter Von selbst weiterfahren',
                 'NOT-AUS, „Fahrt abbrechen“, eine geaenderte Karte und Raeder, die trotz Befehl '
                 'stehen, beenden die Raumfahrt weiter endgueltig'):
        assert satz in kern, satz
    raumfahrt = ' '.join(w for w in RAUMFAHRT.read_text(encoding='utf-8').split(
        'import importlib.util')[0].split() if w != '#')
    for satz in ('AMADEUS BEWEGT SICH VON SELBST, ohne Raumauftrag, nur mit antrieb:=true UND '
                 'wiederfinden umsehen oder selbst MIT wiederfinden_heck_bestaetigt',
                 '[--sensorheilung]', '[--weiterfahren]',
                 'verlangt wiederfinden_heck_bestaetigt:=true'):
        assert satz in raumfahrt, satz
    basis = ' '.join(w for w in BASIS.read_text(encoding='utf-8').split(
        'import importlib.util')[0].split() if w != '#')
    assert 'gibt base_hardware encoder_selbstheilung' in basis


# --- aus: wie vorher --------------------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_ohne_argumente_gleich_false(karte, tmp_path, monkeypatch, antrieb):
    _stand(tmp_path, monkeypatch)
    for lauf in (_raumfahrt, _kern):
        for argumente in ({}, {'wiederfinden': 'suchen', SCHARF: 'true', 'einparken': 'true',
                               'annaeherung': 'true'}):
            ohne = lauf(karte, antrieb=antrieb, **argumente)
            mit = lauf(karte, antrieb=antrieb, **argumente, **{SH: 'false', WF: 'false'})
            assert mit.knoten == ohne.knoten and mit.meldungen == ohne.meldungen
            assert not {MELDUNG_SH, MELDUNG_WF, MELDUNG_SELBST} & set(ohne.meldungen)
            assert 'hwt_selbstheilung' not in ohne.eins(TOR).werte
            assert {'weiterfahren', 'status_sparsam', 'antriebsbefehl_topic'}.isdisjoint(
                ohne.eins(MISSION).werte)


@braucht_pakete
def test_alter_stand_startet_ohne_die_schalter(karte, tmp_path, monkeypatch):
    """Ohne die Schalter prüft der Start keinen Stand von KONZEPT 10.42 (die Knoten kennen
    nichts davon)."""
    alt = _quelle('robot_navigation', TOR + '.py').replace(
        'hwt_selbstheilung', 'heilung_fehlt').replace('allow_look_around_step', 'schritt_fehlt')
    _stand(tmp_path, monkeypatch, {('robot_navigation', TOR + '.py'): alt,
                                   ('robot_navigation', 'search_proof.py'): None,
                                   ('mission_manager', 'weiterfahrt.py'): None})
    for argumente in ({}, {'wiederfinden': 'umsehen', HECK: 'true'}):
        assert KERN_NAMEN <= _raumfahrt(karte, **argumente).namen()


# --- Stufe selbst -----------------------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('scharf', ['false', 'true'])
def test_selbst_genau_diese_parameter_mehr(karte, tmp_path, monkeypatch, scharf):
    """Gegenüber umsehen mit dem Zusatz: genau SELBST_MEHR, dieselben Knoten, statt der
    Meldung von umsehen die von selbst."""
    _stand(tmp_path, monkeypatch)
    for antrieb in ('false', 'true'):
        for lauf in (_raumfahrt, _kern):
            umsehen = lauf(karte, antrieb=antrieb, wiederfinden='umsehen',
                           **{HECK: 'true', SCHARF: scharf})
            selbst = lauf(karte, antrieb=antrieb, wiederfinden='selbst',
                          **{HECK: 'true', SCHARF: scharf})
            _nur_diese_anders(umsehen, selbst, dict(SELBST_MEHR, **REIHENFOLGE_SELBST),
                              (lauf.__name__, antrieb))
            _umsehen_knoten_pruefen(selbst.eins(UMSEHEN), [dict(
                {'rear_unseen_confirmed': True}, **SELBST_MEHR[UMSEHEN])])
            alt = _modul(KERN).WIEDERFINDEN_MELDUNGEN['umsehen']
            assert [alt if m == MELDUNG_SELBST else m
                    for m in selbst.meldungen] == umsehen.meldungen
            assert MELDUNG_SELBST in selbst.meldungen
    # Lokalisierer und Wächter ganz ausgeschrieben
    assert selbst.eins(LOKALISIERER).werte == dict(
        {'continuous_pose_check': True}, **SELBST_MEHR[LOKALISIERER])
    erwartet = dict(WAECHTER_UMSEHEN, several_views=True, persistent_search=True)
    if scharf == 'true':
        erwartet['unbidden_motion_loss'] = True
    assert selbst.eins(WAECHTER).werte == erwartet


@braucht_pakete
def test_der_glaetter_laeuft_schon_ohne_standort(karte, tmp_path, monkeypatch):
    """Ohne ersten Standort wartet planner_server beim Einschalten ohne Frist (Nav2 1.1.20,
    costmap_2d_ros.cpp), und der Verwalter schaltet nichts ein, was danach steht. Alles, was
    ein Fahrbefehl der Standortsuche hinter dem Fahrtor braucht, muss davor stehen: der
    Glätter, die lokale Kostenkarte (controller_server: ihre Kontur nimmt der
    Kollisionsmonitor mit Annäherung) und der Kollisionsmonitor (eigener Verwalter).
    Gefunden in der Simulation: Amadeus sollte sich gleich nach dem Start umsehen und
    stand (22.12.2026)."""
    _stand(tmp_path, monkeypatch)
    for stufe in ('umsehen', 'selbst'):
        lauf = _raumfahrt(karte, antrieb='true', wiederfinden=stufe, **{HECK: 'true'})
        reihenfolge = lauf.eins(VERWALTER).werte['node_names']
        vorher = reihenfolge[:reihenfolge.index('planner_server')]
        assert sorted(reihenfolge) == sorted(NAV2_KNOTEN)       # keiner fehlt, keiner doppelt
        assert 'controller_server' in vorher
        assert ('velocity_smoother' in vorher) is (stufe == 'selbst')
        assert lauf.eins('lifecycle_manager_collision').werte['node_names'] == (
            'collision_monitor',)


@braucht_pakete
def test_die_werte_von_selbst_kommen_in_keiner_anderen_stufe_vor(karte, tmp_path, monkeypatch):
    _stand(tmp_path, monkeypatch)
    for stufe in ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen'):
        lauf = _kern(karte, wiederfinden=stufe)
        for knoten, werte in SELBST_MEHR.items():
            if knoten in lauf.namen():
                assert set(werte).isdisjoint(lauf.eins(knoten).werte), (stufe, knoten)
        assert lauf.eins(VERWALTER).werte['node_names'] == NAV2_KNOTEN, stufe


@braucht_pakete
def test_selbst_nur_mit_dem_zusatz_heck_bestaetigt(karte, tmp_path, monkeypatch):
    """Ohne den Zusatz lehnte der Umsehen-Knoten jede Bewegung ab; das bricht ab, bevor
    etwas startet (auch der Laser), in Kern und Raumfahrt."""
    _stand(tmp_path, monkeypatch)
    meldung = f'wiederfinden:=selbst nur mit {HECK}:=true'
    for antrieb in ('false', 'true'):
        for lauf_fn in (_raumfahrt, _kern):
            for argumente in ({}, {HECK: 'false'}):
                lauf = Lauf()
                with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
                    lauf_fn(karte, lauf, antrieb=antrieb, wiederfinden='selbst', **argumente)
                assert 'nichts gestartet' in str(fehler.value)
                assert lauf.knoten == []


# --- sensorheilung ----------------------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
def test_sensorheilung_genau_tor_missionsdienst_und_antrieb(karte, tmp_path, monkeypatch,
                                                            antrieb):
    _stand(tmp_path, monkeypatch)
    mehr = {TOR: {'hwt_selbstheilung': True}, MISSION: {'status_sparsam': True}}
    stillstand = _modul(BASIS).EKF_STILLSTAND
    for stufe in ('aus', 'suchen'):
        ohne = _raumfahrt(karte, antrieb=antrieb, wiederfinden=stufe)
        mit = _raumfahrt(karte, antrieb=antrieb, wiederfinden=stufe, **{SH: 'true'})
        if antrieb == 'true':
            assert ohne.eins(ANTRIEB[0]).werte['encoder_selbstheilung'] is False
            assert ohne.eins(ANTRIEB[0]).werte['stillstand_topic'] == ''
            assert not ohne.eins(EKF).werte                # nur das Profil
            _nur_diese_anders(ohne, mit, dict(mehr, **{
                ANTRIEB[0]: {'encoder_selbstheilung': True, 'stillstand_topic': STILLSTAND},
                EKF: dict(stillstand, odom1_config=tuple(stillstand['odom1_config']))}))
        else:
            # Der Leser ohne Motoren kennt den Schalter nicht
            _nur_diese_anders(ohne, mit, mehr)
            assert 'encoder_selbstheilung' not in mit.eins(NUR_LESEN[0]).werte
        neu = [m for m in mit.meldungen if m not in ohne.meldungen]
        assert neu == [MELDUNG_SH]
        # Der Kern allein bekommt dieselben Schalter
        kern = _kern(karte, antrieb=antrieb, wiederfinden=stufe, **{SH: 'true'})
        for name in (TOR, MISSION):
            assert kern.eins(name) == mit.eins(name), name
    # Basis allein
    basis = _auswerten(BASIS, antrieb=antrieb, stillstand_bestaetigt='true', **{SH: 'true'})
    if antrieb == 'true':
        assert basis.eins(ANTRIEB[0]).werte['encoder_selbstheilung'] is True


def test_der_filter_nimmt_vom_stillstand_nur_das_tempo_wie_vom_rad():
    """odom1 mit denselben Feldern wie odom0 (Radmessung); das Profil selbst kennt es nicht,
    und die Sensorprüfung des Fahrtors liest das Thema nirgends."""
    basis = _modul(BASIS)
    profil = yaml.safe_load((SRC / 'robot_state_estimation' / 'config'
                             / 'ekf_hwt601_mapping.yaml').read_text(encoding='utf-8'))
    profil = profil[EKF]['ros__parameters']
    zusatz = basis.EKF_STILLSTAND
    assert zusatz['odom1'] == basis.STILLSTAND_THEMA == STILLSTAND != profil['odom0']
    assert not [name for name in profil if name.startswith('odom1')]
    for name in ('config', 'queue_size', 'nodelay', 'differential', 'relative'):
        assert zusatz[f'odom1_{name}'] == profil[f'odom0_{name}'], name
    assert len(zusatz) == 6
    for datei in (SRC / 'robot_navigation' / 'robot_navigation' / 'cmd_vel_mission_gate.py',
                  *(SRC / 'robot_state_estimation' / 'robot_state_estimation').glob('*.py')):
        assert STILLSTAND not in datei.read_text(encoding='utf-8'), datei


def test_vorbedingung_des_antriebs_ist_erfuellt():
    """encoder_selbstheilung verlangt encoder_timing_recovery_enabled (prüft der Treiber beim
    Start; die Basis gibt es mit)."""
    text = (SRC / 'base_hardware' / 'base_hardware' / 'base_hardware_node.py').read_text(
        encoding='utf-8')
    assert "self.declare_parameter('encoder_selbstheilung', False," in text
    assert "'encoder_selbstheilung:=true verlangt encoder_timing_recovery_enabled:=true '" in text
    basis = BASIS.read_text(encoding='utf-8')
    assert re.search(r"'encoder_timing_recovery_enabled': True\b", basis)


# --- weiterfahren -----------------------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('stufe', ['pruefen', 'suchen', 'umsehen', 'selbst'])
def test_weiterfahren_nur_der_missionsdienst(karte, tmp_path, monkeypatch, antrieb, stufe):
    _stand(tmp_path, monkeypatch)
    argumente = {'antrieb': antrieb, 'wiederfinden': stufe, SH: 'true', SCHARF: 'true'}
    if stufe == 'selbst':
        argumente[HECK] = 'true'
    for lauf in ((_kern,) if stufe == 'pruefen' and antrieb == 'true' else (_raumfahrt, _kern)):
        ohne = lauf(karte, **argumente)
        mit = lauf(karte, **argumente, **{WF: 'true'})
        _nur_diese_anders(ohne, mit, {MISSION: {'weiterfahren': True,
                                                'antriebsbefehl_topic': '/cmd_vel'}})
        assert [m for m in mit.meldungen if m not in ohne.meldungen] == [MELDUNG_WF]


@braucht_pakete
@pytest.mark.parametrize('argumente, meldung', [
    ({'wiederfinden': 'suchen'}, 'weiterfahren:=true nur zusammen mit sensorheilung:=true'),
    ({'wiederfinden': 'suchen', SH: 'false'},
     'weiterfahren:=true nur zusammen mit sensorheilung:=true'),
    ({SH: 'true'}, 'weiterfahren:=true nur mit wiederfinden:=pruefen, suchen, umsehen oder '
                   'selbst (es fährt nur mit streng bestätigtem Standort weiter; es läuft '
                   'wiederfinden:=aus)'),
    ({SH: 'true', 'wiederfinden': 'beobachten'}, 'es läuft wiederfinden:=beobachten'),
    # Gegenprüfung 22.12.2026: Ohne den Zusatz bemerkt der Wächter kein Schieben, und die
    # wartende Fahrt ginge danach von selbst weiter.
    ({SH: 'true', 'wiederfinden': 'suchen'},
     'weiterfahren:=true nur zusammen mit wiederfinden_bewegung_scharf:=true'),
    ({SH: 'true', 'wiederfinden': 'selbst', HECK: 'true', SCHARF: 'false'},
     'weiterfahren:=true nur zusammen mit wiederfinden_bewegung_scharf:=true'),
])
def test_weiterfahren_verlangt_heilung_und_lagepruefung(karte, tmp_path, monkeypatch, argumente,
                                                        meldung):
    _stand(tmp_path, monkeypatch)
    for lauf_fn in (_raumfahrt, _kern):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
            lauf_fn(karte, lauf, **argumente, **{WF: 'true'})
        assert 'nichts gestartet' in str(fehler.value) and lauf.knoten == []


# --- falsche Werte, alter Stand -----------------------------------------------------------
@braucht_pakete
@pytest.mark.parametrize('name', [SH, WF])
@pytest.mark.parametrize('wert', ['True', '1', 'ja', '', ' true'])
def test_nur_true_oder_false(karte, tmp_path, monkeypatch, name, wert):
    _stand(tmp_path, monkeypatch)
    meldung = f'{name}:= muss true oder false sein, nicht „{wert}“; nichts gestartet.'
    for lauf_fn in (_raumfahrt, _kern):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)):
            lauf_fn(karte, lauf, wiederfinden='suchen', **{name: wert})
        assert lauf.knoten == []


@braucht_pakete
def test_basis_nur_true_oder_false(tmp_path, monkeypatch):
    _stand(tmp_path, monkeypatch)
    lauf = Lauf()
    with pytest.raises(RuntimeError, match='sensorheilung:= muss true oder false sein'):
        _auswerten(BASIS, lauf, antrieb='true', stillstand_bestaetigt='true', **{SH: 'ja'})
    assert lauf.knoten == []


ALT = [
    # (Argumente, Paket, Datei, Wort, das fehlt, Meldung)
    ({SH: 'true'}, 'robot_state_estimation', 'hwt601_fusion_health.py', 'self_healing',
     'robot_state_estimation ist zu alt für sensorheilung:=true'),
    ({SH: 'true'}, 'robot_navigation', TOR + '.py', 'hwt_selbstheilung',
     'robot_navigation ist zu alt für sensorheilung:=true'),
    ({SH: 'true'}, 'robot_navigation', TOR + '.py', 'neuer_auftrag_noetig',
     'robot_navigation ist zu alt für sensorheilung:=true'),
    ({SH: 'true'}, 'mission_manager', 'mission_manager_node.py', 'status_sparsam',
     'mission_manager ist zu alt für sensorheilung:=true'),
    ({SH: 'true', WF: 'true', SCHARF: 'true', 'wiederfinden': 'suchen'}, 'mission_manager',
     'mission_manager_node.py', 'antriebsbefehl_topic',
     'mission_manager ist zu alt für weiterfahren:=true'),
    ({SH: 'true', WF: 'true', SCHARF: 'true', 'wiederfinden': 'suchen'}, 'mission_manager',
     'weiterfahrt.py', 'PHASE_WARTET', 'mission_manager ist zu alt für weiterfahren:=true'),
    ({SH: 'true', WF: 'true', SCHARF: 'true', 'wiederfinden': 'suchen'}, 'robot_navigation',
     TOR + '.py', 'room_trip_waiting', 'robot_navigation ist zu alt für weiterfahren:=true'),
] + [({'wiederfinden': 'selbst', HECK: 'true'}, 'robot_navigation', datei, wort,
      'robot_navigation ist zu alt für wiederfinden:=selbst') for datei, wort in (
          ('global_scan_localizer.py', 'settle_pose'), ('global_scan_localizer.py',
                                                        'several_views'),
          ('search_proof.py', 'proof_holds'), ('multi_view_match.py', 'ViewMemory'),
          ('pose_settle.py', 'PoseSettle'), ('localization_guard.py', 'persistent_search'),
          ('relocalization_policy.py', 'PERSISTENT_STEPS'),
          ('localization_look_around.py', 'forward_step'), ('turn_area.py', 'free_ahead'),
          (TOR + '.py', 'allow_look_around_step'))] + [
    ({'wiederfinden': 'selbst', HECK: 'true'}, 'mission_manager', 'execution_policy.py',
     'LOCALIZATION_TEXT_STEP_FOLLOWS', 'mission_manager ist zu alt für wiederfinden:=selbst')]


@braucht_pakete
@pytest.mark.parametrize('argumente, paket, datei, wort, meldung', ALT,
                         ids=[f'{a[2]}-{a[3]}' for a in ALT])
def test_alter_stand_bricht_ab(karte, tmp_path, monkeypatch, argumente, paket, datei, wort,
                               meldung):
    """rclpy übergeht unbekannte Parameter still: Ein älterer Knoten liefe mit dem Schalter,
    ohne etwas davon zu tun."""
    text = _quelle(paket, datei)
    assert re.search(rf'\b{wort}\b', text), (datei, wort)
    _stand(tmp_path, monkeypatch, {(paket, datei): text.replace(wort, 'FEHLT_HIER')})
    for lauf_fn in (_raumfahrt, _kern):
        lauf = Lauf()
        with pytest.raises(RuntimeError, match=re.escape(meldung)) as fehler:
            lauf_fn(karte, lauf, **argumente)
        assert lauf.knoten == [] and 'nichts gestartet' in str(fehler.value)
        assert wort in str(fehler.value) and str(tmp_path) in str(fehler.value)


@braucht_pakete
def test_alter_antrieb_bricht_nur_mit_antrieb_und_heilung_ab(karte, tmp_path, monkeypatch):
    quelle = (SRC / 'base_hardware' / 'base_hardware' / 'base_hardware_node.py').read_text(
        encoding='utf-8')
    for wort in ('encoder_selbstheilung', 'stillstand_topic'):
        text = quelle.replace(wort, 'heilung_fehlt')
        with monkeypatch.context() as stand:
            _stand(tmp_path / wort, stand, {('base_hardware', 'base_hardware_node.py'): text})
            lauf = Lauf()
            with pytest.raises(RuntimeError, match='base_hardware ist zu alt für '
                                                   'sensorheilung:=true: zuerst neu bauen; '
                                                   f'nichts gestartet.* kennt {wort} nicht'):
                _auswerten(BASIS, lauf, antrieb='true', stillstand_bestaetigt='true',
                           **{SH: 'true'})
            assert lauf.knoten == []
    _stand(tmp_path, monkeypatch, {('base_hardware', 'base_hardware_node.py'): text})
    for argumente in ({'antrieb': 'true'}, {'antrieb': 'false', SH: 'true'}):
        assert _auswerten(BASIS, stillstand_bestaetigt='true', **argumente).knoten


# --- alles zusammen, wie am Roboter -------------------------------------------------------
@braucht_pakete
def test_alles_zusammen_mit_antrieb(karte, tmp_path, monkeypatch):
    _stand(tmp_path, monkeypatch)
    lauf = _raumfahrt(karte, antrieb='true', hwt601_accel_ms='100', **ALLES)
    tor = lauf.eins(TOR).werte
    for name in ('hwt_selbstheilung', 'allow_look_around_unseen_rear', 'allow_look_around_step',
                 'require_hwt601_fusion', 'hwt_release_without_explorer', 'hwt601_active_drive',
                 'require_localization'):
        assert tor[name] is True, name
    assert lauf.eins(ANTRIEB[0]).werte['encoder_selbstheilung'] is True
    assert (lauf.eins(ANTRIEB[0]).werte['stillstand_topic']
            == lauf.eins(EKF).werte['odom1'] == STILLSTAND)
    mission = lauf.eins(MISSION).werte
    assert mission['weiterfahren'] is True and mission['antriebsbefehl_topic'] == '/cmd_vel'
    assert mission['report_localization_state'] is True
    assert mission['cancel_go_to_room_on_estop'] is True
    for meldung in (MELDUNG_SELBST, MELDUNG_SH, MELDUNG_WF):
        assert meldung in lauf.meldungen
    # Weiter schreibt nur der Kollisionsmonitor auf /cmd_vel
    for k in lauf.knoten:
        for _, ziel in k.umbenennungen:
            assert ziel.lstrip('/') != 'cmd_vel', k.name


# --- die echten Knoten nehmen genau diese Parameter an ------------------------------------
KNOTENKLASSEN = {
    LOKALISIERER: ('robot_navigation.global_scan_localizer', 'GlobalScanLocalizer'),
    WAECHTER: ('robot_navigation.localization_guard', 'LocalizationGuard'),
    UMSEHEN: ('robot_navigation.localization_look_around', 'LocalizationLookAround'),
    TOR: ('robot_navigation.cmd_vel_mission_gate', 'CmdVelMissionGate'),
    MISSION: ('mission_manager.mission_manager_node', 'MissionManager'),
}


@braucht_pakete
@pytest.mark.parametrize('antrieb', ['false', 'true'])
@pytest.mark.parametrize('name', sorted(KNOTENKLASSEN))
def test_der_echte_knoten_startet_mit_den_parametern(karte, tmp_path, monkeypatch, name,
                                                     antrieb):
    """Mehrere Schalter verlangen einander (sonst startet der Knoten nicht), und rclpy
    übergeht unbekannte Parameter still: Hier startet der Knoten dieses Stands mit genau dem,
    was die Startdatei ihm gibt, und kennt jeden Namen."""
    rclpy = pytest.importorskip('rclpy')
    _stand(tmp_path, monkeypatch)
    knoten = _raumfahrt(karte, antrieb=antrieb, **ALLES).eins(name)
    werte = {k: (list(v) if isinstance(v, tuple) else v) for k, v in knoten.werte.items()}
    datei = tmp_path / f'{name}.yaml'
    datei.write_text(yaml.safe_dump({name: {'ros__parameters': werte}}), encoding='utf-8')
    argumente = ['--ros-args']
    for pfad in knoten.dateien + [str(datei)]:
        argumente += ['--params-file', pfad]
    modul, klasse = KNOTENKLASSEN[name]
    modul = pytest.importorskip(modul)
    assert modul.__file__.startswith(str(tmp_path))
    rclpy.init(args=argumente)
    try:
        ding = getattr(modul, klasse)()
        try:
            for schluessel, wert in werte.items():
                assert ding.has_parameter(schluessel), schluessel
                da = ding.get_parameter(schluessel).value
                assert da == wert and type(da) is type(wert), (schluessel, da, wert)
        finally:
            ding.destroy_node()
    finally:
        rclpy.shutdown()

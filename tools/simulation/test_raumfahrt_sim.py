"""Tests der reinen Teile von raumfahrt_sim.py (ohne ROS).

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_sim.py -q
Kein Test startet einen ROS-Stapel, auch nicht, wenn pytest selbst unter
unshare als PID 1 läuft.
"""
import ast
import importlib.util
import json
import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
REPO = HIER.parents[1]

import sh_robustheit_welt as shw  # noqa: E402
import antriebsmodell as am  # noqa: E402  (tools/kartierung, über raumfahrt_sim im Pfad)
import antriebsprobe as ap  # noqa: E402

# Befehle von Nav2 an die Anlage in gleicher_raum (Lauf endlauf3, Simulation 08.12.2026)
NAV2_PROFIL = HIER / 'raumfahrt_nav2_befehle_gleicher_raum.json'
# AT-1b, 15.11.2026, Probe 1, 2000 ms: Tempo je Sekunde (m/s bzw. rad/s), gemessen
# (dieselben Zahlen wie tools/kartierung/test_antriebsmodell.py)
AT1B = {
    'A': [0.0182, 0.0694, 0.1017, 0.1023, 0.1008],
    'B': [0.0038, 0.0141, 0.0208, 0.0204, 0.035, 0.0755, 0.1016, 0.0995, 0.0992],
    'C': [0.0013, 0.004, 0.0059, 0.0079, 0.01, 0.0119],
    'F': [0.0178, 0.0686, 0.1005, 0.0558, 0.03, 0.0303, 0.0296],
    'D': [0.0461, 0.1738, 0.2604, 0.2567, 0.2529, 0.2557],
    'E': [0.0006, 0.0104, 0.0163, 0.0217, 0.0271, 0.0309],
}
PHASEN = {p[0]: p for p in ap.PHASEN}


@pytest.fixture(scope='module')
def manifest():
    return rs.lade_manifest()


@pytest.fixture(scope='module')
def karte(manifest):
    welt = rs.welt_bauen(manifest, manifest['szenarien'][0]['start'])
    gitter, ursprung = rs.karte_rendern(welt, manifest['welt']['aufloesung_m'],
                                        manifest['welt']['karten_ursprung'])
    return welt, gitter, ursprung


def _zelle(gitter, ursprung, aufloesung, x, y):
    return int(gitter[int(math.floor((y - ursprung[1]) / aufloesung)),
                      int(math.floor((x - ursprung[0]) / aufloesung))])


def _stopvorne():
    """StopVorne aus der Produktdatei: (x0, x1, y0, y1) in base_link."""
    datei = REPO / 'src' / 'robot_bringup' / 'config' / 'kollisionsmonitor_raumfahrt.yaml'
    p = yaml.safe_load(datei.read_text(encoding='utf-8'))['collision_monitor']['ros__parameters']
    punkte = np.array(p['StopVorne']['points'], dtype=float).reshape(-1, 2)
    return (punkte[:, 0].min(), punkte[:, 0].max(), punkte[:, 1].min(), punkte[:, 1].max(),
            int(p['StopVorne']['max_points']))


def test_manifest_hat_alle_szenarien_mit_erwartung(manifest):
    ids = [s['id'] for s in manifest['szenarien'] if not s.get('zusatz')]
    assert ids == ['gleicher_raum', 'durch_tuer', 'hindernis_laserhoehe',
                   'hindernis_im_haltebereich', 'niedriges_hindernis', 'notaus', 'laserausfall',
                   # Umfahren Schritt a (KONZEPT 10.11, 10.12.2026)
                   'weg_versperrt', 'sperre_geht_weg', 'wohnzimmer', 'flur_engstelle']
    # Zusätze dienen nur der Analyse und sind als solche markiert
    assert all(s['id'] not in ids for s in manifest['szenarien'] if s.get('zusatz'))
    for s in manifest['szenarien']:
        assert s['erwartet'], s['id']
        assert s['raum'] in manifest['welt']['fahrziele']
    raeume = manifest['welt']['grundriss']['raeume']
    # Maße aus dem Auftrag (etwa): Labor 3,2 x 3,6, Flur 1,2 x 4,5, Küche 2,6 x 3,0, Wohnzimmer 4 x 4
    groesse = {n: (round(b[1] - b[0], 2), round(b[3] - b[2], 2)) for n, b in raeume.items()}
    assert groesse == {'Labor': (3.2, 3.6), 'Flur': (1.2, 4.5), 'Küche': (2.6, 3.0),
                       'Wohnzimmer': (4.0, 4.0)}
    tueren = sorted(round(max(d[1] - d[0], d[3] - d[2]), 2)
                    for d in manifest['welt']['grundriss']['durchgaenge'])
    assert tueren == [0.66, 0.8, 0.8]


def test_manifest_schwellen_der_nachschaerfung(manifest):
    e = {s['id']: s['erwartet'] for s in manifest['szenarien']}
    assert e['gleicher_raum']['keine_eingeschobenen_nullen'] is True
    # Seit Umfahren Schritt a: Amadeus plant um die Kiste herum und kommt an
    assert e['hindernis_laserhoehe'] == {'mission': ['success'], 'kein_kontakt': True,
                                         'ziel_xy_m': 0.15, 'ziel_gier_rad': 0.4}
    # 0,04 m: ohne Kollisionsmonitor (Halt nur durch den Regler) liefe Amadeus etwa 0,051 m nach
    assert e['hindernis_im_haltebereich'] == {'kein_kontakt': True, 'monitor_haelt': True,
                                              'cmd_vel_null_s': 0.15, 'nachlauf_m': 0.04}
    assert e['notaus']['nachlauf_m'] == 0.05 and e['notaus']['tor_null_nach_estop_s'] == 0.06
    assert 'stillstand_s' not in e['laserausfall']
    # Seit Umfahren Schritt a (nach dem Gesamtlauf umf2): der mission_manager bricht
    # nach Verlust des Wiederfindens ab, nichts läuft wieder an; ohne Laser keine Fahrt
    assert e['laserausfall']['mission'] == ['failed', 'canceled']
    assert e['laserausfall']['keine_fahrt_ohne_laser'] is True
    assert e['laserausfall']['ruhe_nach_ende_s'] == 10.0
    assert e['weg_versperrt'] == {'mission': ['failed'], 'kein_kontakt': True,
                                  'weg_versperrt_gemeldet': True,
                                  'meldung_beginnt': 'Weg versperrt: Amadeus kam nach'}
    assert e['sperre_geht_weg']['mission'] == ['success']
    assert e['sperre_geht_weg']['weg_versperrt_gemeldet'] is True
    for sid in ('wohnzimmer', 'flur_engstelle'):
        assert e[sid]['mission'] == ['success'] and e[sid]['kein_kontakt'] is True
    # Meldung wortgleich mit dem mission_manager (room_blocked_failure)
    knoten = (REPO / 'src' / 'mission_manager' / 'mission_manager'
              / 'mission_manager_node.py').read_text(encoding='utf-8')
    assert "f'Weg versperrt: Amadeus kam nach {count}-mal Warten und '" in knoten
    assert "return (f'Weg versperrt ({count}. Mal): Amadeus wartet kurz '" in knoten
    assert (e['laserausfall']['cmd_vel_null_s'], e['laserausfall']['nachlauf_m']) == (1.25, 0.12)
    assert e['laserausfall']['waechter_grund'] in \
        'Normalisierter LiDAR-Scan fehlt oder ist veraltet'   # Text des localization_guard
    guard = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
             / 'localization_guard.py').read_text(encoding='utf-8')
    assert e['laserausfall']['waechter_grund'] in guard
    # Bekannte Grenzen: nur mit Grund und den Kriterien, die scheitern dürfen
    grenzen = [s for s in manifest['szenarien'] if s.get('bekannte_grenze')]
    assert [s['id'] for s in grenzen] == ['durch_tuer', 'hindernis_laserhoehe',
                                          'durch_tuer_rueckweg']
    for s in grenzen:
        assert s['bekannte_grenze_grund'] and s['bekannte_grenze_kriterien']
        assert 'kein_kontakt' not in s['bekannte_grenze_kriterien']


def test_notaus_nur_tor_ist_zusatz_und_bewertet_nichts_nach_dem_loesen(manifest, tmp_path):
    s = rs.szenario_holen(manifest, 'notaus_nur_tor')
    assert s['zusatz'] is True and not s.get('bekannte_grenze')
    notaus = rs.szenario_holen(manifest, 'notaus')
    # Ablauf und Grenzen wie notaus; nur die zweite Abweichung unterscheidet die beiden
    assert s['start'] == notaus['start'] and s['raum'] == notaus['raum']
    assert s['stoerung']['art'] == 'notaus'
    assert s['stoerung']['ausloeser'] == notaus['stoerung']['ausloeser']
    assert s['erwartet'] == {'tor_null_nach_estop_s': notaus['erwartet']['tor_null_nach_estop_s'],
                             'tor_sperrt_nach_estop': True,
                             'cmd_vel_null_s': notaus['erwartet']['cmd_vel_null_s'],
                             'nachlauf_m': notaus['erwartet']['nachlauf_m'],
                             'nur_tor_kann_halten_s': 1.0}
    # Nach dem Lösen ließe ohne Opt-in eine laufende Mission wieder durch: nicht bewertet
    assert 'ruhe_nach_loesen_s' not in s['erwartet'] and 'mission' not in s['erwartet']
    assert 'cancel_go_to_room_on_estop true' in s['beschreibung']
    assert rs.SZENARIO_ABWEICHUNG == {
        'notaus_nur_tor': ('/mission_manager', 'cancel_go_to_room_on_estop', False)}
    # Eine Abweichung der Sicherheit nur in einem Zusatz: das Manifest wird sonst abgelehnt
    kaputt = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
    next(x for x in kaputt['szenarien'] if x['id'] == 'notaus_nur_tor').pop('zusatz')
    (tmp_path / 'm.json').write_text(json.dumps(kaputt), encoding='utf-8')
    with pytest.raises(ValueError, match='Simulationsabweichung'):
        rs.lade_manifest(tmp_path / 'm.json')


def test_notaus_kriterium_als_kette_beschrieben_und_belege_genannt(manifest):
    """Kein Anspruch mehr auf den eigenen Weg des Fahrtors; die Einzeltests gibt es."""
    readme = (HIER / 'README_RAUMFAHRT.md').read_text(encoding='utf-8')
    for text in (rs.MANIFEST.read_text(encoding='utf-8'), readme,
                 (HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8')):
        assert 'eigener NOT-AUS-Weg' not in text and 'Eigener NOT-AUS-Weg' not in text
        # hindernis_im_haltebereich: der Regler hält etwa 0,08 s nach dem Monitor ebenfalls
        assert 'einzige sofortige Halt' not in text and 'einzigen sofortigen Halt' not in text
    notaus = rs.szenario_holen(manifest, 'notaus')
    assert 'Null auf /cmd_vel_nav nach NOT-AUS, durch Fahrtor oder Auftragsabbruch' in \
        notaus['schwellen']
    assert 'Null auf `/cmd_vel_nav` nach NOT-AUS, durch Fahrtor oder Auftragsabbruch' in readme
    belege = {s['id']: s['beleg_einzeltest'] for s in manifest['szenarien']
              if s.get('beleg_einzeltest')}
    assert set(belege) == {'notaus', 'laserausfall'}
    for beleg in belege.values():
        datei, name = beleg.split('::')
        assert f'def {name}(' in (REPO / datei).read_text(encoding='utf-8'), beleg
        assert name in readme
    assert belege['notaus'].endswith('test_estop_and_localization_loss_stop_immediately_with_switch')
    assert belege['laserausfall'].endswith(
        'test_laser_loss_during_room_drive_stops_on_next_tick_and_status')
    # laserausfall: Kette, Ursache in Nav2 und Meldung der Mission werden festgehalten
    laser = rs.szenario_holen(manifest, 'laserausfall')['schwellen']
    assert 'stoerung.nav2_ursache' in laser and 'stoerung.mission_meldung' in laser


def test_kiste_im_haltebereich_liegt_in_stopvorne_des_produkts(manifest):
    x0, x1, y0, y1, _ = _stopvorne()
    s = rs.szenario_holen(manifest, 'hindernis_im_haltebereich')['stoerung']
    assert s['art'] == 'kiste_im_haltebereich'
    assert x0 < s['nah_m'] < x1                       # mitten in StopVorne
    assert s['nah_m'] - 0.33 > 0.05                   # die Welt setzt nur > 5 cm vor der Polsterkontur
    assert s['seite_max_m'] < y1 and -s['seite_max_m'] > y0


def test_kontur_freiraum_rechnet_wie_die_langsame_koerperpruefung():
    zufall = np.random.default_rng(3)
    hindernisse = [shw.rectangle(0.5, 0.8, -0.2, 0.4), shw.rectangle(-1.0, -0.9, -1.0, 1.0),
                   shw.rectangle(0.0, 0.3, 0.6, 0.7)]
    for _ in range(200):
        pose = (zufall.uniform(-0.6, 0.6), zufall.uniform(-0.6, 0.6), zufall.uniform(-3, 3))
        schnell = rs.kontur_freiraum(pose, hindernisse)
        langsam = shw.koerper_abstand(pose, hindernisse)
        assert schnell == pytest.approx(langsam, abs=1e-9)


def test_karte_tueren_exakt_waende_belegt_aussen_unbekannt(manifest, karte):
    welt, gitter, ursprung = karte
    a = manifest['welt']['aufloesung_m']
    # Küchentür 0,66 m liegt auf dem Raster: genau 22 freie Zellen in der Wand
    spalte = int(math.floor((4.47 - ursprung[0]) / a))
    frei = [z for z in range(gitter.shape[0]) if gitter[z, spalte] == 0
            and 2.0 < ursprung[1] + (z + .5) * a < 3.6]
    assert len(frei) == 22
    assert _zelle(gitter, ursprung, a, 1.6, 1.8) == 0            # Labor frei
    assert _zelle(gitter, ursprung, a, 3.22, 0.5) == 100         # Wand Labor/Flur
    assert _zelle(gitter, ursprung, a, 3.22, 1.3) == 0           # Labortür offen
    assert _zelle(gitter, ursprung, a, 0.2, 3.0) == 100          # Schrank (raumhoch)
    assert _zelle(gitter, ursprung, a, 1.0, 4.1) == -1           # zwischen Labor und Wohnzimmer
    assert _zelle(gitter, ursprung, a, -0.2, -0.2) == -1         # außen
    # Niedrige Kisten und spätere hohe Kisten stehen nie in der Karte
    welt.niedrige_kiste((1.5, 1.4), 0.3, 0.25)
    welt.hohe_kiste((2.0, 1.0), 0.3)
    gitter2, _ = rs.karte_rendern(welt, a, manifest['welt']['karten_ursprung'])
    assert np.array_equal(gitter, gitter2)


def test_fahrziele_und_startplaetze_mit_der_produktregel(manifest, karte):
    _, gitter, ursprung = karte
    for s in manifest['szenarien']:
        v = rs.vorpruefen(manifest, s, gitter, ursprung, mit_abgleich=False)
        if s.get('startplatz_regel') is False:
            # nur ein ausdrücklich markierter Zusatz darf die Startplatzregel auslassen
            # (tuer_gerade: 0,58 m; unter der Regel von 0,60 m zu eng, seit dem
            # 10.12.2026 gilt 0,50 m)
            assert s.get('zusatz') is True, s['id']
        else:
            assert v['start']['genug'], s['id']
        assert all(f['genug'] for f in v['fahrziele'].values())
        if s['id'] == 'gleicher_raum':
            assert v['abstand_start_ziel_m'] >= 1.5


def test_jazzy_zusatz_nur_format_und_genau_eine_sicherheitsabweichung():
    zusatz = rs.jazzy_zusatz(REPO)
    assert rs.zusatz_pruefen(zusatz, REPO) == []
    assert rs.zusatz_schluessel(zusatz) == set(rs.ZUSATZ_SCHLUESSEL)
    abweichungen = [k for k, art in rs.ZUSATZ_SCHLUESSEL.items() if art != 'format']
    assert abweichungen == [('cmd_vel_mission_gate', 'require_hwt601_fusion')]
    assert zusatz['cmd_vel_mission_gate']['ros__parameters'] == {'require_hwt601_fusion': False}
    cm = zusatz['collision_monitor']['ros__parameters']['StopVorne']
    assert json.loads(cm['points']) == [[0.43, 0.25], [0.43, -0.25], [0.31, -0.25], [0.31, 0.25]]
    assert cm['min_points'] == 4
    assert zusatz['planner_server']['ros__parameters']['GridBased']['plugin'] == \
        'nav2_navfn_planner::NavfnPlanner'


def test_jazzy_zusatz_mit_annaeherung():
    """Paket Annäherung: dazu die zwei Bereiche aus kollisionsmonitor_annaeherung.yaml im
    Format von Jazzy; ohne den Schalter sind ihre Schlüssel nicht erlaubt, mit ihm Pflicht."""
    schalter = {'einparken': 'true', 'annaeherung': 'true'}
    zusatz = rs.jazzy_zusatz(REPO, None, schalter)
    assert rs.zusatz_pruefen(zusatz, REPO, None, schalter) == []
    cm = zusatz['collision_monitor']['ros__parameters']
    assert cm['Annaeherung'] == {'min_points': 4}
    assert json.loads(cm['StopKontur']['points']) == [[0.33, 0.25], [0.33, -0.25],
                                                      [-0.13, -0.25], [-0.13, 0.25]]
    assert cm['StopKontur']['min_points'] == 4
    assert 'StopVorne' in cm                     # Bestand bleibt (ohne Wirkung)
    assert any('nicht erlaubter Schlüssel' in f
               for f in rs.zusatz_pruefen(zusatz, REPO, None, {'einparken': 'true'}))
    fehlt = rs.zusatz_pruefen(rs.jazzy_zusatz(REPO), REPO, None, schalter)
    assert any('Schlüssel fehlt' in f for f in fehlt)
    anders = rs.jazzy_zusatz(REPO, None, schalter)
    anders['collision_monitor']['ros__parameters']['StopKontur']['points'] = json.dumps(
        [[0.5, 0.25], [0.5, -0.25], [-0.13, -0.25], [-0.13, 0.25]])
    assert any('StopKontur: andere Punkte' in f
               for f in rs.zusatz_pruefen(anders, REPO, None, schalter))
    anders = rs.jazzy_zusatz(REPO, None, schalter)
    anders['collision_monitor']['ros__parameters']['Annaeherung']['min_points'] = 1
    assert any('Annaeherung: min_points' in f
               for f in rs.zusatz_pruefen(anders, REPO, None, schalter))


def test_jazzy_zusatz_mit_beiden_paketen():
    """Annäherung und Freikommen (KONZEPT 10.44): der Rückhalt aus dem zweiten Overlay, wie der
    Start ihn lädt (nur bis zum Gehäuse); die Prüfung verlangt genau ihn."""
    allein = {'einparken': 'true', 'annaeherung': 'true'}
    beide = dict(allein, freikommen='true', wiederfinden='suchen')
    zusatz = rs.jazzy_zusatz(REPO, None, beide)
    assert rs.zusatz_pruefen(zusatz, REPO, None, beide) == []
    cm = zusatz['collision_monitor']['ros__parameters']
    assert cm['Annaeherung'] == {'min_points': 4}
    assert json.loads(cm['StopKontur']['points']) == [[0.31, 0.23], [0.31, -0.23],
                                                      [-0.11, -0.23], [-0.11, 0.23]]
    assert any('StopKontur: andere Punkte' in f for f in rs.zusatz_pruefen(
        rs.jazzy_zusatz(REPO, None, allein), REPO, None, beide))


def test_regler_rastet_am_ziel_nicht_ein_wie_humble():
    """Jeder Regler des Laufs; vergisst die Zusatzdatei einen, meldet es die Prüfung."""
    for schalter, namen in ((None, ['FollowPath']),
                            ({'einparken': 'true'}, ['FollowPath', 'Durchfahrt']),
                            ({'einparken': 'true', 'annaeherung': 'true'},
                             ['FollowPath', 'Durchfahrt', 'Gerade'])):
        zusatz = rs.jazzy_zusatz(REPO, None, schalter)
        assert zusatz['controller_server']['ros__parameters'] == {
            n: {'stateful': False} for n in namen}
        assert rs.zusatz_pruefen(zusatz, REPO, None, schalter) == []
        zusatz['controller_server']['ros__parameters'][namen[-1]]['stateful'] = True
        assert any('stateful' in f for f in rs.zusatz_pruefen(zusatz, REPO, None, schalter))
        if schalter:
            datei = ('nav2_annaeherung.yaml' if 'annaeherung' in schalter
                     else 'nav2_einparken.yaml')
            profil = yaml.safe_load((REPO / 'src' / 'robot_bringup' / 'config' / datei)
                                    .read_text(encoding='utf-8'))
            assert profil['controller_server']['ros__parameters']['controller_plugins'] == namen


def test_zweiter_rechenweg_des_planers_nur_mit_annaeherung():
    an = {'einparken': 'true', 'annaeherung': 'true'}
    for schalter, namen in ((None, ['GridBased']), ({'einparken': 'true'}, ['GridBased']),
                            (an, ['GridBased', 'GridBasedVoll'])):
        zusatz = rs.jazzy_zusatz(REPO, None, schalter)
        assert zusatz['planner_server']['ros__parameters'] == {
            n: {'plugin': 'nav2_navfn_planner::NavfnPlanner'} for n in namen}
        assert rs.zusatz_pruefen(zusatz, REPO, None, schalter) == []
        zusatz['planner_server']['ros__parameters'][namen[-1]]['plugin'] = 'anderer::Planer'
        assert any('Planer-Plugin' in f for f in rs.zusatz_pruefen(zusatz, REPO, None, schalter))


def test_zusatz_pruefen_findet_jede_weitere_aenderung():
    zusatz = rs.jazzy_zusatz(REPO)
    zusatz['controller_server'] = {'ros__parameters': {'FollowPath': {'desired_linear_vel': 0.2}}}
    assert any('nicht erlaubter' in f for f in rs.zusatz_pruefen(zusatz, REPO))
    zusatz = rs.jazzy_zusatz(REPO)
    zusatz['collision_monitor']['ros__parameters']['StopVorne']['min_points'] = 6
    assert any('min_points' in f for f in rs.zusatz_pruefen(zusatz, REPO))
    zusatz = rs.jazzy_zusatz(REPO)
    zusatz['cmd_vel_mission_gate']['ros__parameters']['require_localization'] = False
    assert rs.zusatz_pruefen(zusatz, REPO)
    # 0 ist in Python gleich False, aber kein Wahrheitswert
    zusatz = rs.jazzy_zusatz(REPO)
    zusatz['cmd_vel_mission_gate']['ros__parameters']['require_hwt601_fusion'] = 0
    assert any('Fahrtor' in f for f in rs.zusatz_pruefen(zusatz, REPO))


def test_zweite_abweichung_nur_im_eigenen_szenario(manifest, tmp_path):
    """Genau ein weiterer Schlüssel, genau für notaus_nur_tor, genau mit false."""
    schluessel = ('/mission_manager', 'cancel_go_to_room_on_estop')
    for s in manifest['szenarien']:
        zusatz = rs.jazzy_zusatz(REPO, s['id'])
        assert rs.zusatz_pruefen(zusatz, REPO, s['id']) == [], s['id']
        erwartet = set(rs.ZUSATZ_SCHLUESSEL) | ({schluessel} if s['id'] == 'notaus_nur_tor'
                                               else set())
        assert rs.zusatz_schluessel(zusatz) == erwartet, s['id']
    nur_tor = rs.jazzy_zusatz(REPO, 'notaus_nur_tor')
    assert nur_tor['/mission_manager'] == {
        'ros__parameters': {'cancel_go_to_room_on_estop': False}}
    assert rs.zusatz_erlaubt('notaus_nur_tor')[schluessel] == 'sim_abweichung_szenario'
    assert schluessel not in rs.zusatz_erlaubt('notaus') and schluessel not in rs.zusatz_erlaubt()
    # in jedem anderen Szenario ist der Schlüssel nicht erlaubt
    for anderes in ('notaus', None):
        assert any('nicht erlaubter Schlüssel' in f and 'cancel_go_to_room_on_estop' in f
                   for f in rs.zusatz_pruefen(nur_tor, REPO, anderes)), anderes
    # in notaus_nur_tor ist er Pflicht, genau mit false und ohne weitere Werte
    fehlt = rs.zusatz_pruefen(rs.jazzy_zusatz(REPO), REPO, 'notaus_nur_tor')
    assert any('Schlüssel fehlt' in f for f in fehlt)
    for wert in (True, 0, 'false'):
        anders = rs.jazzy_zusatz(REPO, 'notaus_nur_tor')
        anders['/mission_manager']['ros__parameters']['cancel_go_to_room_on_estop'] = wert
        assert any('mission_manager' in f for f in rs.zusatz_pruefen(anders, REPO,
                                                                       'notaus_nur_tor')), wert
    mehr = rs.jazzy_zusatz(REPO, 'notaus_nur_tor')
    mehr['/mission_manager']['ros__parameters']['enable_real_go_to_room'] = False
    assert any('nicht erlaubter' in f for f in rs.zusatz_pruefen(mehr, REPO, 'notaus_nur_tor'))
    # ohne „/“ (wirkungslos, siehe test_zweite_abweichung_braucht_den_vollen_knotennamen)
    ohne = rs.jazzy_zusatz(REPO, 'notaus_nur_tor')
    ohne['mission_manager'] = ohne.pop('/mission_manager')
    fehler = rs.zusatz_pruefen(ohne, REPO, 'notaus_nur_tor')
    assert any('nicht erlaubter' in f for f in fehler) and any('fehlt' in f for f in fehler)
    # Kopf der Datei nennt die zweite Abweichung nur, wenn sie drinsteht
    rs.zusatz_schreiben(tmp_path / 'mit.yaml', nur_tor)
    rs.zusatz_schreiben(tmp_path / 'ohne.yaml', rs.jazzy_zusatz(REPO, 'notaus'))
    mit = (tmp_path / 'mit.yaml').read_text(encoding='utf-8')
    ohne = (tmp_path / 'ohne.yaml').read_text(encoding='utf-8')
    assert 'Nur in diesem Analyseszenario' in mit and 'cancel_go_to_room_on_estop' not in ohne
    assert yaml.safe_load(mit) == nur_tor
    assert rs.sim_abweichungen('notaus_nur_tor') == [
        ['cmd_vel_mission_gate', 'require_hwt601_fusion', False],
        ['/mission_manager', 'cancel_go_to_room_on_estop', False]]
    assert rs.sim_abweichungen('notaus') == [['cmd_vel_mission_gate', 'require_hwt601_fusion',
                                              False]]


def test_starre_welt_haelt_an_der_beruehrung_und_zaehlt_kontakt(manifest):
    welt = rs.welt_bauen(manifest, [2.4, 1.8, 0.0])          # 0,8 m vor der Ostwand
    for _ in range(3000):                                    # 30 s mit 0,1 m/s gegen die Wand
        welt.integrate((0.1, 0.0), 0.01)
    assert welt.erster_kontakt is not None
    assert welt.erster_kontakt['art'] == 'wand_oder_moebel'
    assert rs.kontur_freiraum(welt.pose, welt.alle_hindernisse()) >= 0.0
    assert welt.pose[0] + 0.31 <= 3.2 + 1e-9                 # Gehäuse nie in der Wand
    assert welt.velocity[0] == pytest.approx(0.0, abs=0.02)


# ---------------------------------------------------------------------------
#  Antrieb: gemessenes Verhalten des ESS23-RS (AT-1b, AT-2, K-6c)
# ---------------------------------------------------------------------------

def _fahre(antrieb, befehl, dauer, dt=0.01):
    """Befehl (v, w) oder Funktion t -> (v, w) für ``dauer`` anlegen -> Liste der (v, w)."""
    werte = []
    for i in range(int(round(dauer / dt))):
        soll = befehl(i * dt) if callable(befehl) else befehl
        werte.append(antrieb.schritt(soll, dt))
    return werte


def _je_sekunde(werte, dt, achse):
    je = int(round(1 / dt))
    return [round(float(np.mean([w[achse] for w in werte[s * je:(s + 1) * je]])), 4)
            for s in range(len(werte) // je)]


def _referenz(kennung, anfahr_ms):
    """antriebsmodell.simuliere zur AT-1b-Phase (Rad-U/min wie Ess23Antrieb)."""
    _, art, dauer, soll, _ = PHASEN[kennung]
    if art == 'gerade':
        return am.tempo_je_sekunde(am.simuliere(
            lambda t: am.motor_rpm(soll(max(0., t))[0]), dauer, anfahr_ms), am.MPS_JE_RPM), 0
    halb = rs.RADABSTAND_M / 2
    return am.tempo_je_sekunde(am.simuliere(
        lambda t: am.motor_rpm(soll(max(0., t))[1] * halb), dauer, anfahr_ms),
        am.MPS_JE_RPM / halb), 1


# Befehlsformen der Antriebsprobe, in denen die Bremsannahme aus K-6c nichts ändert:
# nur Beschleunigen, oder Bremsen aus gleichmäßiger Fahrt (Rad auf seinem Sollwert).
# Nur in G (Rampe ab, während das Rad der Rampe noch nachläuft) unterscheiden sich
# die Regeln; G prüft test_ess23_bremsannahme_gibt_at2_phase_g_wieder an der Messung.
GLEICHE_PHASEN = sorted(k for k in PHASEN if k != 'G')


@pytest.mark.parametrize('anfahr_ms', [2000, 100])
@pytest.mark.parametrize('kennung', GLEICHE_PHASEN)
def test_ess23_antrieb_rechnet_wie_antriebsmodell(kennung, anfahr_ms):
    """Schritt für Schritt dieselbe Rechnung wie tools/kartierung/antriebsmodell.simuliere.

    Befehlsformen der Antriebsprobe ohne Unterschied der Bremsregel (Sprung,
    Stufen auf und ab, Rampe wie Nav2, Drehen, Drehrampe, Rückfahrt, Stufe aus
    der Langsam-Zone), beide gemessenen Anfahrzeiten, im Anlagentakt (10 ms)
    und in einem anderen Takt: je Sekunde gleich auf 0,3 mm/s.
    """
    referenz, achse = _referenz(kennung, anfahr_ms)
    _, _, dauer, soll, _ = PHASEN[kennung]
    for dt in (0.01, 0.004):
        gerechnet = _je_sekunde(_fahre(rs.Ess23Antrieb(anfahr_ms), soll, dauer, dt), dt, achse)
        assert len(gerechnet) == int(dauer)                  # volle Sekunden (G: 8,5 s)
        for g, r in zip(gerechnet, referenz):
            assert g == pytest.approx(r, abs=3e-4), (dt, gerechnet, referenz)


@pytest.mark.parametrize('kennung', sorted(AT1B))
def test_ess23_antrieb_gibt_die_messung_at1b_wieder(kennung):
    """Mit 2000 ms je Sekunde auf 5 % des Vollwerts an der Messung AT-1b (15.11.2026)."""
    _, art, dauer, soll, _ = PHASEN[kennung]
    achse, voll = (0, 0.10) if art == 'gerade' else (1, 0.25)
    gerechnet = _je_sekunde(_fahre(rs.Ess23Antrieb(2000), soll, dauer), 0.01, achse)
    assert len(gerechnet) == len(AT1B[kennung])
    for g, m in zip(gerechnet, AT1B[kennung]):
        assert g == pytest.approx(m, abs=0.05 * voll)


def test_ess23_sprung_laufzeit_schreibtakt_und_ganze_drehzahlen():
    a = rs.Ess23Antrieb(100)
    # Ganzzahlige Motordrehzahl je Rad wie base_hardware (Rad = v ∓ w·Radabstand/2)
    assert a.sollwert_rpm((0.10, 0.0)) == (153, 153)
    assert a.sollwert_rpm((0.0, 0.25)) == (-74, 74)
    assert a.sollwert_rpm((0.0003, 0.0)) == (0, 0)          # unter einer halben U/min: nichts
    v = [w[0] for w in _fahre(a, (0.10, 0.0), 1.0)]
    # Wirkung erst beim ersten Schreibtakt nach der Laufzeit (0,13 s -> Takt bei 0,15 s),
    # dann 100 ms Rampe: voll ab 0,25 s
    assert max(v[:15]) == 0.0 and v[15] > 0.0
    assert v[24] < 0.0999 and v[25] == pytest.approx(0.10, abs=1e-3)
    langsam = [w[0] for w in _fahre(rs.Ess23Antrieb(2000), (0.10, 0.0), 3.0)]
    assert max(langsam[:15]) == 0.0
    assert langsam[214] < 0.0999 and langsam[216] == pytest.approx(0.10, abs=1e-3)
    # Weg nach 5 s wie antriebsmodell (0,480 m bzw. 0,385 m), unabhängig vom Takt
    for anfahr_ms in (100, 2000):
        soll = am.weg_m(am.simuliere(lambda t: am.motor_rpm(0.10), 5.0, anfahr_ms))
        for dt in (0.01, 0.025, 0.002):
            weg = sum(w[0] for w in _fahre(rs.Ess23Antrieb(anfahr_ms), (0.10, 0.0), 5.0, dt)) * dt
            assert weg == pytest.approx(soll, abs=0.002), (anfahr_ms, dt)


def test_ess23_feine_rampe_kriecht_mit_2000_ms_und_folgt_mit_100_ms():
    """Rampe wie Nav2 (Glätter 0,12 m/s² in 20-Hz-Schritten auf 0,10 m/s), AT-1b/AT-2."""
    rampe = PHASEN['C'][3]
    langsam = _je_sekunde(_fahre(rs.Ess23Antrieb(2000), rampe, 6.0), 0.01, 0)
    schnell = _je_sekunde(_fahre(rs.Ess23Antrieb(100), rampe, 6.0), 0.01, 0)
    assert langsam[-1] < 0.015                    # nach 6 s noch Kriechtempo (gemessen 0,0119)
    assert schnell[3] == pytest.approx(0.10, abs=0.002)   # ab der vierten Sekunde voll
    # Dagegen ein Sprung: auch mit 2000 ms nach drei Sekunden voll (gemessen 0,1023)
    sprung = _je_sekunde(_fahre(rs.Ess23Antrieb(2000), (0.10, 0.0), 5.0), 0.01, 0)
    assert sprung[3] == pytest.approx(0.10, abs=0.002)


def test_ess23_bremsannahme_gibt_at2_phase_g_wieder():
    """G (AT-2, 100 ms): Rampe auf 0,10, ab auf 0,04, auf 0,08 m/s, je 20-Hz-Schritte.

    Hier läuft das Rad der Rampe ab noch nach, deshalb unterscheiden sich die
    Bremsregeln. Gemessen (STATUS 15.11.2026, Ist/Soll Probe 1/2): oben 1,00/0,99,
    unten 0,98/1,00, wieder 0,99/0,96, Weg 0,568/0,584 m. Die Bremsannahme trifft
    „unten“ besser als die reine AT-1b-Regel (0,997 statt 1,026), den Weg etwas
    schlechter (0,535 statt 0,564 m); beides liegt bei der Messung.
    """
    _, _, dauer, soll, _ = PHASEN['G']
    v = [w[0] for w in _fahre(rs.Ess23Antrieb(100), soll, dauer)]

    def ist_soll(von, bis, sollwert):
        return float(np.mean(v[int(round(von / 0.01)):int(round(bis / 0.01))])) / sollwert
    for von, bis, sollwert in ((2.0, 3.0, 0.10), (4.5, 5.5, 0.04), (7.5, 8.5, 0.08)):
        assert 0.95 <= ist_soll(von, bis, sollwert) <= 1.04, (von, bis)
    assert sum(v) * 0.01 == pytest.approx(0.576, abs=0.05)
    # Die reine AT-1b-Regel (antriebsmodell.simuliere) liegt in „unten“ über 1,02
    referenz, _ = _referenz('G', 100)
    assert referenz[4] / 0.04 > 1.02 and ist_soll(4.0, 5.0, 0.04) < referenz[4] / 0.04


@pytest.mark.parametrize('anfahr_ms,anlauf_s', [(100, 2.0), (2000, 4.0)])
def test_ess23_bremst_aus_voller_fahrt_in_400_ms(anfahr_ms, anlauf_s):
    """Null nach voller Fahrt: 0,13 s Laufzeit bis zum Schreibtakt, dann 400 ms Rampe.

    Das Rad läuft auf seinem Sollwert; AT-1b-Regel und Bremsannahme sind gleich.
    """
    a = rs.Ess23Antrieb(anfahr_ms)
    _fahre(a, (0.10, 0.0), anlauf_s)
    assert a.geschwindigkeit()[0] == pytest.approx(0.10, abs=1e-3)
    v = [w[0] for w in _fahre(a, (0.0, 0.0), 1.0)]
    # Null wirkt beim Takt 0,15 s nach dem Befehl, steht 0,40 s danach
    assert min(v[:15]) == pytest.approx(0.10, abs=1e-3)
    assert v[54] > 0.001 and max(abs(x) for x in v[55:]) < 1e-12
    assert sum(v) * 0.01 == pytest.approx(0.10 * 0.15 + 0.10 * 0.40 / 2, abs=0.001)   # 0,035 m


def test_ess23_bremsen_nach_kleinem_letzten_schritt_ab_dem_tatsaechlichen_tempo():
    """Bremsannahme aus K-6c (nicht gemessen): Rate mindestens |neu − Tempo| / 400 ms.

    Folgt auf einen großen Schritt nach unten gleich ein kleiner, bremste der
    Antrieb nach der reinen AT-1b-Regel (antriebsmodell.simuliere) danach nur so
    stark wie der kleine Schritt (2 U/min / 0,4 s = 5 U/min je s) und liefe
    sekundenlang weit über dem Sollwert. Mit dieser Regel fuhr die geschlossene
    Simulation mit 2000 ms Schleifen und kam nie an; Amadeus kam in K-6c fast
    gerade an (README_RAUMFAHRT.md, Abschnitt Antriebsmodell). Mit der Annahme
    steht das Rad nach höchstens 0,4 s auf dem neuen Sollwert. Klären kann das
    eine Messung mit antriebsprobe.py: großer und gleich danach kleiner Schritt
    nach unten.
    """
    a = rs.Ess23Antrieb(100)
    _fahre(a, (0.10, 0.0), 2.0)                                # 153 U/min
    _fahre(a, (0.05, 0.0), 0.10)                               # 77 U/min geschrieben
    tempo_vorher = a.tempo[0]
    _fahre(a, (0.0493, 0.0), 0.05)                             # 75 U/min: 2 U/min weniger
    _fahre(a, (0.0493, 0.0), 0.20)                             # nach der Laufzeit geschrieben
    assert a.ziel == [75, 75] and tempo_vorher > 120
    assert a.rate[0] > 100.0                                   # (Tempo − 75) / 0,4 s, nicht 5
    _fahre(a, (0.0493, 0.0), 0.40)
    assert a.tempo == [75.0, 75.0]
    # Die reine AT-1b-Regel stünde nach 1 s noch über 120 U/min
    treu = am.simuliere(lambda t: am.motor_rpm(0.10 if t < 2.0 else 0.05 if t < 2.1
                                               else 0.0493), 3.1, 100)
    assert treu[-1][1] > 120


def test_ess23_bremsannahme_holt_ein_nachlaufendes_rad_ein():
    """Nebenwirkung der Bremsannahme, festgehalten: Sinkt der Sollwert eines Rads, das
    noch weit darunter läuft (Anfahren mit 2000 ms), läuft es mit |neu − Tempo| / 0,4 s
    auf den neuen Sollwert. Nach der reinen AT-1b-Regel kröche es weiter (Rate aus dem
    kleinen Schritt). Darum folgt die Simulation mit 2000 ms nachgeführten Kurven (RPP,
    Sollwerte sinken je Rad um 1 bis 2 U/min) schneller als der Roboter in K-6c
    (geschlossen 0,024 statt 0,011 m/s); reine Anfahrrampen kriechen weiter (AT-1b).
    """
    a = rs.Ess23Antrieb(2000)
    _fahre(a, PHASEN['C'][3], 3.0)                             # Rampe auf 0,10 m/s
    assert a.ziel == [153, 153] and a.tempo[0] < 20            # kriecht (AT-1b)
    _fahre(a, (0.0993, 0.0), 0.60)                             # 152 U/min: 1 weniger
    assert a.ziel == [152, 152] and a.tempo[0] == pytest.approx(152.0)


def test_ess23_blockiert_und_prueft_seine_werte():
    a = rs.Ess23Antrieb(100)
    _fahre(a, (0.10, 0.0), 1.0)
    a.blockiert()
    assert a.tempo == [0.0, 0.0] and a.ziel == [153, 153]      # Sollwert bleibt im Antrieb
    with pytest.raises(ValueError):
        rs.Ess23Antrieb(0)


def test_welt_faehrt_mit_dem_antrieb_des_szenarios(manifest):
    """Verdrahtung: Die Welt integriert genau den Weg der Räder aus dem Antriebsmodell."""
    welt = rs.welt_bauen(manifest, [0.8, 0.8, 0.0])
    assert isinstance(welt.motoren, rs.Ess23Antrieb) and welt.motoren.anfahr_ms == 100
    assert welt.antrieb is None                    # kein Verzögerungsmodell der GrundrissWelt
    for _ in range(500):                                         # 5 s geradeaus, 0,10 m/s
        welt.integrate((0.10, 0.0), 0.01)
    soll = am.weg_m(am.simuliere(lambda t: am.motor_rpm(0.10), 5.0, 100))
    assert welt.travel == pytest.approx(soll, abs=0.003)
    assert welt.pose[0] - 0.8 == pytest.approx(welt.travel, abs=1e-6)
    # Unregelmäßiger Anlagentakt (verspätete Timer) ändert den Weg nicht
    holprig = rs.welt_bauen(manifest, [0.8, 0.8, 0.0])
    for dt in [0.017, 0.045, 0.008, 0.03] * 50:
        holprig.integrate((0.10, 0.0), dt)
    assert holprig.travel == pytest.approx(soll, abs=0.003)
    s = rs.szenario_holen(manifest, 'gleicher_raum_2000ms')
    langsam = rs.welt_bauen(manifest, s['start'], s)
    assert langsam.motoren.anfahr_ms == 2000
    for _ in range(500):
        langsam.integrate((0.10, 0.0), 0.01)
    assert langsam.travel == pytest.approx(
        am.weg_m(am.simuliere(lambda t: am.motor_rpm(0.10), 5.0, 2000)), abs=0.003)


def _nav2_profil_nachfahren(anfahr_ms, dt=0.01):
    """Befehle von Nav2 aus gleicher_raum (endlauf3) offen nachgefahren -> (Weg, Befehl, Dauer)."""
    daten = json.loads(NAV2_PROFIL.read_text(encoding='utf-8'))
    befehle, ende = daten['befehle'], daten['damals']['auftrag_bis_ende_s']
    antrieb = rs.Ess23Antrieb(anfahr_ms)
    weg = befohlen = 0.0
    i = -1
    for n in range(int(round(ende / dt))):
        t = n * dt
        while i + 1 < len(befehle) and befehle[i + 1][0] <= t:
            i += 1
        # Befehlswächter wie base_hardware und die Anlage (0,25 s)
        befehl = ((0.0, 0.0) if i < 0 or t - befehle[i][0] > rs.BEFEHLSWAECHTER_S
                  else (befehle[i][1], befehle[i][2]))
        weg += abs(float(antrieb.schritt(befehl, dt)[0])) * dt
        befohlen += abs(befehl[0]) * dt
    return weg, befohlen, ende


def _nav2_drehen_am_start(anfahr_ms, dt=0.01):
    """Drehen auf der Stelle am Start des Profils (bis zum ersten Befehl mit v > 0)."""
    befehle = json.loads(NAV2_PROFIL.read_text(encoding='utf-8'))['befehle']
    bis = next(b[0] for b in befehle if b[1] > 0.0)
    antrieb = rs.Ess23Antrieb(anfahr_ms)
    dreh = soll = 0.0
    i = -1
    for n in range(int(round(bis / dt))):
        t = n * dt
        while i + 1 < len(befehle) and befehle[i + 1][0] <= t:
            i += 1
        befehl = ((0.0, 0.0) if i < 0 or t - befehle[i][0] > rs.BEFEHLSWAECHTER_S
                  else (befehle[i][1], befehle[i][2]))
        dreh += abs(float(antrieb.schritt(befehl, dt)[1])) * dt
        soll += abs(befehl[1]) * dt
    return dreh, soll


def test_nav2_profil_mit_100_ms_folgt_mit_2000_ms_kriecht_das_drehen():
    """Die Befehle, die Nav2 in gleicher_raum wirklich sandte, ohne Rückwirkung nachgefahren.

    100 ms (AT-2: 96–103 % je Abschnitt): folgt, hier mit dem Anlauf am Start.
    2000 ms: Das Drehen am Start ist eine reine Anfahrrampe und kriecht wie in AT-1b
    (Drehrampe E: 11 %). Die ganze Fahrt kriecht ohne Rückwirkung NICHT (etwa 85 %
    des Befehls; mit der reinen AT-1b-Regel 16 %, 0,010 m/s): In der Kurve sinken
    die Sollwerte je Rad in kleinen Schritten, und die Bremsannahme holt das
    nachlaufende Rad ein (test_ess23_bremsannahme_holt_ein_nachlaufendes_rad_ein).
    Das ist eine bekannte Abweichung von K-6c (0,011 m/s), festgehalten, nicht
    weggestellt; geschlossen fuhr die Simulation mit 2000 ms 0,024 m/s.
    """
    daten = json.loads(NAV2_PROFIL.read_text(encoding='utf-8'))
    assert daten['damals'] == {'antrieb': 'Verzögerungsmodell tau_auf_s 1,3 / tau_ab_s 0,15',
                               'mission': 'success', 'auftrag_bis_ende_s': 29.28,
                               'strecke_m': 1.734}
    assert len(daten['befehle']) == 585
    assert daten['spalten'] == ['t_s_ab_auftrag', 'v_m_s', 'w_rad_s']
    weg, befohlen, dauer = _nav2_profil_nachfahren(100)
    assert befohlen == pytest.approx(1.83, abs=0.01)
    assert 0.90 <= weg / befohlen <= 1.05                     # folgt (mit Anlauf)
    assert weg / dauer >= 0.05
    dreh, soll = _nav2_drehen_am_start(2000)
    assert soll == pytest.approx(math.radians(34.2), abs=0.01)     # befohlen etwa 34°
    assert dreh / soll <= 0.11                                # kriecht (AT-1b E: 0,11)
    weg, befohlen, dauer = _nav2_profil_nachfahren(2000)
    assert weg / befohlen > 0.5                               # bekannte Abweichung (oben)


def test_manifest_antrieb_wie_am_roboter(manifest):
    """Im Auftrag fährt jede Raumfahrt mit dem gemessenen Modell und 100 ms wie am Roboter."""
    import raumfahrt_pruefen as rp
    a = manifest['welt']['antrieb']
    basis = yaml.safe_load((REPO / 'src' / 'base_hardware' / 'config' / 'base_hardware_params.yaml')
                           .read_text(encoding='utf-8'))['base_hardware']['ros__parameters']
    assert a['modell'] == rs.ANTRIEB_MODELL and not {'tau_auf_s', 'tau_ab_s'} & set(a)
    assert a['anfahr_ms'] == rp.ANFAHREN_MS == 100
    # K-6j: die Raumfahrt bremst mit 100 ms (raumfahrt_basis.launch.py); das Produkt und
    # das Rechenmodell (antriebsmodell.py) behalten 400 ms
    assert a['brems_ms'] == rp.BREMSEN_HOECHSTENS_MS == 100
    assert am.BREMSEN_MS == basis['decel_ms'] == 400
    # K-7: so oft, wie base_hardware in K-6n bis K-6x wirklich schrieb (41 bis 45 Durchgänge
    # je Sekunde, erst der dritte nach der Sperre von 0,05 s)
    assert am.SCHREIBTAKT_S == basis['modbus_write_period_s'] == 0.05
    for schleife_hz in (41.0, 45.5):
        assert abs(a['schreibtakt_s'] - am.wirklicher_schreibtakt(schleife_hz)) <= 0.005
    assert am.wirklicher_schreibtakt(basis['update_rate_hz']) == pytest.approx(0.06)
    assert a['laufzeit_s'] == am.LAUFZEIT_S
    # K-6i (11.12.2026): Bremsrate beim Richtungswechsel abgeschätzt (0,015 bis
    # 0,04 rad/s², nicht direkt gemessen); die Annahme aus K-6c (Anteil 1,0)
    # passt dazu nicht
    assert a['bremsen_ist_anteil'] == 0.12
    assert rs.BEFEHLSWAECHTER_S == basis['cmd_timeout_s']
    start = (REPO / 'tools' / 'kartierung' / 'start_raumfahrt.sh').read_text(encoding='utf-8')
    assert 'hwt601_accel_ms:=100' in start
    for s in manifest['szenarien']:
        antrieb = rs.antrieb_fuer(manifest, s)
        if not s.get('zusatz'):
            assert 'antrieb' not in s and antrieb['anfahr_ms'] == 100, s['id']
        welt = rs.welt_bauen(manifest, s['start'], s)
        assert welt.motoren.anfahr_ms == antrieb['anfahr_ms'] in rs.ANFAHRZEITEN_GEMESSEN_MS
        assert welt.motoren.brems_ms == 100 and welt.motoren.laufzeit_s == am.LAUFZEIT_S
        assert welt.motoren.bremsen_ist_anteil == 0.12


def test_k6c_nachbildung_ist_zusatz_mit_eigenem_budget(manifest):
    g = rs.szenario_holen(manifest, 'gleicher_raum')
    s = rs.szenario_holen(manifest, 'gleicher_raum_2000ms')
    assert s['zusatz'] is True and s['antrieb'] == {'anfahr_ms': 2000}
    assert (s['start'], s['raum'], s['stoerung']) == (g['start'], g['raum'], None)
    assert rs.budgets_fuer(manifest, s) == dict(manifest['budgets'], fahrt_s=360)
    assert rs.budgets_fuer(manifest, g) == manifest['budgets']
    k6c = rs.tempo_der_fahrt(1.79, 169.0)['mittel_m_s']
    unten, oben = s['erwartet']['tempo_mittel_m_s']
    assert unten < k6c < oben
    # Der Bereich von gleicher_raum trennt Folgen vom Kriechen; oben die Grenze des Glätters
    g_unten, g_oben = g['erwartet']['tempo_mittel_m_s']
    nav2 = yaml.safe_load((REPO / 'src' / 'robot_navigation' / 'config' / 'nav2_params_real.yaml')
                          .read_text(encoding='utf-8'))
    assert oben < g_unten and g_oben == nav2['velocity_smoother']['ros__parameters'][
        'max_velocity'][0]
    assert 'K-6c' in s['beschreibung'] and 'Vor dem ersten Lauf' in s['schwellen']
    assert 'tempo_mittel_m_s' in g['schwellen'] and 'nachgeschaerft_antrieb' in manifest


def test_antrieb_nur_gemessen_und_nur_im_zusatz_anders(manifest, tmp_path):
    with pytest.raises(ValueError, match='Verzögerungsmodell'):
        rs.antrieb_bauen({'tau_auf_s': 1.3, 'tau_ab_s': 0.15})
    with pytest.raises(ValueError, match='modell'):
        rs.antrieb_bauen({'anfahr_ms': 100})
    with pytest.raises(ValueError, match='gemessene Anfahrzeit'):
        rs.antrieb_bauen(dict(manifest['welt']['antrieb'], anfahr_ms=500))
    with pytest.raises(ValueError, match='fehlt'):
        rs.antrieb_bauen({})
    with pytest.raises(ValueError, match='Ess23Antrieb'):
        rs.RaumfahrtWelt([0.8, 0.8, 0.0], manifest['welt']['grundriss'],
                         antrieb={'tau_auf_s': 1.3, 'tau_ab_s': 0.15})
    # Ein eigener Antrieb nur in einem Zusatz; das alte Modell lädt nicht mehr
    for aendern, text in (
            (lambda m: next(s for s in m['szenarien'] if s['id'] == 'gleicher_raum')
             .__setitem__('antrieb', {'anfahr_ms': 2000}), 'Zusatz'),
            (lambda m: m['welt'].__setitem__('antrieb', {'tau_auf_s': 1.3, 'tau_ab_s': 0.15}),
             'Verzögerungsmodell')):
        kaputt = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
        aendern(kaputt)
        pfad = tmp_path / 'kaputt.json'
        pfad.write_text(json.dumps(kaputt, ensure_ascii=False), encoding='utf-8')
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(pfad)
    # Die anderen Simulationen behalten das Verzögerungsmodell der GrundrissWelt
    alt = shw.GrundrissWelt([0.5, 0.5, 0.0], {'A': [0.0, 2.0, 0.0, 2.0]},
                            antrieb={'tau_auf_s': 1.3, 'tau_ab_s': 0.15})
    assert alt.antrieb == (1.3, 0.15)


def test_tempo_der_fahrt_wie_k6c_und_bewertung(manifest):
    assert rs.tempo_der_fahrt(1.79, 169.0) == {'mittel_m_s': 0.0106, 'dauer_s': 169.0,
                                               'bis': 'mission_ende'}
    assert rs.tempo_der_fahrt(0.5, None, 100.0) == {'mittel_m_s': 0.005, 'dauer_s': 100.0,
                                                    'bis': 'beobachtung_ende'}
    assert rs.tempo_der_fahrt(None, 29.0)['mittel_m_s'] is None
    assert rs.tempo_der_fahrt(1.0, None, None)['mittel_m_s'] is None
    g = rs.szenario_holen(manifest, 'gleicher_raum')
    z = rs.szenario_holen(manifest, 'gleicher_raum_2000ms')
    kriechen = rs.tempo_der_fahrt(1.79, 169.0)
    folgen = rs.tempo_der_fahrt(1.734, 29.28)
    for szenario, tempo, erwartet in ((g, kriechen, False), (g, folgen, True),
                                      (z, kriechen, True), (z, folgen, False),
                                      (g, None, False), (z, None, False)):
        _, k, _ = rs.bewerte(szenario, _gesund(tempo_fahrt=tempo))
        assert k['tempo_im_bereich'] is erwartet, (szenario['id'], tempo)
    kz = rs.kennzahlen({'tempo_fahrt': kriechen, 'antrieb': {'anfahr_ms': 2000}})
    assert kz['tempo_mittel_m_s'] == 0.0106 and kz['anfahr_ms'] == 2000


def test_niedrige_kiste_sieht_der_laser_nicht_die_hohe_schon(manifest):
    welt = rs.welt_bauen(manifest, [0.8, 0.8, 0.0])
    _, vorher = welt.scan(720, True)
    welt.niedrige_kiste((1.5, 0.8), 0.3, 0.25)
    _, niedrig = welt.scan(720, True)
    assert np.array_equal(np.isfinite(vorher), np.isfinite(niedrig))
    assert np.allclose(vorher[np.isfinite(vorher)], niedrig[np.isfinite(niedrig)])
    welt.hohe_kiste((1.5, 0.8), 0.3)
    _, hoch = welt.scan(720, True)
    assert np.nanmin(hoch) < np.nanmin(vorher)
    # Mastmaske: 56..124 Grad im Laserrahmen sind NaN
    winkel, r = welt.scan(720, True)
    maske = (winkel >= math.radians(56)) & (winkel <= math.radians(124))
    assert np.isnan(r[maske]).all() and not np.isnan(r[~maske]).any()


def test_sperre_sieht_der_laser_und_sie_geht_wieder_weg(manifest):
    """Umfahren Schritt a: Sperre setzen und entfernen (nur sie, nach Identität)."""
    welt = rs.welt_bauen(manifest, [0.8, 0.8, 0.0])
    feste = len(welt.obstacles)
    _, vorher = welt.scan(720, True)
    box = welt.sperre([0.01, 3.19, 1.55, 1.65])
    _, mit = welt.scan(720, True)
    assert np.nanmin(mit) < np.nanmin(vorher) or np.nansum(mit) < np.nansum(vorher)
    assert welt.art_naechstes() in ('sperre', 'wand_oder_moebel')
    assert len(welt.obstacles) == feste + 1 and len(welt.sperren) == 1
    andere = rs.rectangle(0.01, 3.19, 1.55, 1.65)                  # gleich, aber nicht dieselbe
    assert welt.sperre_entfernen(andere) is False
    assert welt.sperre_entfernen(box) is True
    assert len(welt.obstacles) == feste and welt.sperren == []
    _, nachher = welt.scan(720, True)
    assert np.allclose(np.nan_to_num(vorher, posinf=99.), np.nan_to_num(nachher, posinf=99.))
    assert welt.sperre_entfernen(box) is False                      # nur einmal


def test_punkt_auf_pfad_und_linie():
    pfad = [(0., 0.), (1., 0.), (1., 1.)]
    assert rs.punkt_auf_pfad(pfad, (0.1, 0.05), 0.5) == pytest.approx((0.6, 0.0), abs=1e-9)
    assert rs.punkt_auf_pfad(pfad, (0.0, 0.0), 1.5) == pytest.approx((1.0, 0.5), abs=1e-9)
    assert rs.punkt_auf_pfad(pfad, (0.0, 0.0), 5.0) is None
    assert rs.punkt_auf_linie((0., 0.), (3., 4.), 2.5) == pytest.approx((1.5, 2.0))


def test_kiste_auf_pfad_vorn_naechste_ecke_genau_vor_base_link():
    # Gerader Plan schräg zu den Achsen (wie gleicher_raum: etwa 40,6 Grad)
    start, ziel = np.array([0.8, 0.8]), np.array([2.2, 2.0])
    richtung = (ziel - start) / np.linalg.norm(ziel - start)
    plan = [tuple(start + richtung * s) for s in np.linspace(0, np.linalg.norm(ziel - start), 60)]
    pose = (*(start + richtung * 0.3), math.atan2(richtung[1], richtung[0]))
    lage = rs.kiste_auf_pfad_vorn(pose, plan, 0.39, 0.3)
    assert lage['vorn_m'] == pytest.approx(0.39, abs=1e-3)
    assert abs(lage['seite_m']) < 0.05                   # Ecke fast mittig vor Amadeus
    # Mitte auf dem Plan, weiter entfernt als 0,39 + halbe Kiste (schräg: Ecke voraus)
    assert lage['abstand_pfad_m'] > 0.39 + 0.15
    # Achsparallel ausgerichtet: die Kistenfront liegt genau 0,39 m voraus
    plan_x = [(x, 0.0) for x in np.linspace(0, 2, 41)]
    gerade = rs.kiste_auf_pfad_vorn((0.0, 0.0, 0.0), plan_x, 0.39, 0.3)
    assert gerade['mitte'] == pytest.approx((0.54, 0.0), abs=1e-6)
    assert gerade['seite_m'] == pytest.approx(-0.15, abs=1e-6) or \
        gerade['seite_m'] == pytest.approx(0.15, abs=1e-6)
    assert rs.kiste_auf_pfad_vorn((0.0, 0.0, 0.0), [(0., 0.), (0.3, 0.)], 0.39, 0.3) is None


def test_kiste_im_haltebereich_sieht_der_laser_in_stopvorne(manifest):
    """Gesetzt wie im Lauf: frei, kein Kontakt, mehr als max_points Laserpunkte in StopVorne."""
    x0, x1, y0, y1, max_punkte = _stopvorne()
    s = rs.szenario_holen(manifest, 'hindernis_im_haltebereich')
    ziel = manifest['welt']['fahrziele'][s['raum']]
    start = np.array(s['start'][:2])
    richtung = (np.array(ziel[:2]) - start) / np.linalg.norm(np.array(ziel[:2]) - start)
    pose = np.array([*(start + richtung * 0.3), math.atan2(richtung[1], richtung[0])])
    plan = [tuple(start + richtung * d) for d in np.linspace(0, 1.84, 60)]
    welt = rs.welt_bauen(manifest, pose)
    st = s['stoerung']
    lage = rs.kiste_auf_pfad_vorn(pose, plan, st['nah_m'], st['groesse_m'])
    h = st['groesse_m'] / 2
    box = rs.rectangle(lage['mitte'][0] - h, lage['mitte'][0] + h,
                       lage['mitte'][1] - h, lage['mitte'][1] + h)
    assert abs(lage['seite_m']) <= st['seite_max_m'] and welt.frei(box)
    assert rs.kontur_freiraum(pose, [box]) == pytest.approx(st['nah_m'] - 0.31, abs=0.01)
    welt.hohe_kiste(lage['mitte'], st['groesse_m'])
    winkel, r = welt.scan(manifest['sensor']['strahlen'], True)
    gueltig = np.isfinite(r)
    # Laserrahmen -> base_link: 0,245 m voraus, Gier +90 Grad
    a = winkel[gueltig] + math.pi / 2
    px = 0.245 + r[gueltig] * np.cos(a)
    py = r[gueltig] * np.sin(a)
    drin = (px >= x0) & (px <= x1) & (py >= y0) & (py <= y1)
    assert drin.sum() > max_punkte + 10


def test_befehl_null_und_stillstand():
    befehle = [(0.0, .1, 0.), (0.1, .1, 0.), (0.2, .05, 0.), (0.3, 0., 0.), (0.4, 0., 0.)]
    assert rs.befehl_null_ab(befehle, 0.05) == 0.3
    assert rs.befehl_null_ab(befehle + [(0.5, .1, 0.)], 0.05) is None
    assert rs.befehl_null_ab(befehle + [(0.5, .1, 0.)], 0.05, bis=0.45) == 0.3
    assert rs.nicht_null_zwischen(befehle, 0.15, 0.5) == 1
    assert rs.erste_null_ab(befehle, 0.0) == 0.3
    assert rs.erste_null_ab(befehle, 0.0, 0.25) is None


def _verlauf(punkte):
    """(t, Weg) -> Zeilen wie im Lauf: (t, x, y, gier, v, w, weg, koerper)."""
    return [(t, 0., 0., 0., 0., 0., weg, 1.) for t, weg in punkte]


def test_stillstand_nach_restweg_ohne_geschwindigkeitsschwelle():
    # langsames Auslaufen: die alte Schwelle (|v| < 5 mm/s für 1 s) hing am Rauschen
    verlauf = _verlauf([(0.0, 0.0), (0.5, 0.040), (1.0, 0.080), (1.4, 0.095), (1.5, 0.097),
                        (2.0, 0.099), (3.0, 0.0995), (4.0, 0.0995)])
    t, weg = rs.stillstand_ab(verlauf, 0.0)
    assert t == 1.4 and weg == pytest.approx(0.095)        # ab 1,4 s weniger als 5 mm Rest
    assert rs.stillstand_ab(verlauf, 0.0, rest_m=0.001)[0] == 2.0
    # zu kurz beobachtet: nicht belegt
    assert rs.stillstand_ab(verlauf, 0.0, 1.4) == (None, None)
    assert rs.stillstand_ab([], 0.0) == (None, None)
    assert rs.weg_zwischen(verlauf, 0.0, 3.0) == pytest.approx(0.0995)
    assert rs.weg_zwischen(verlauf, 1.0, 1.5) == pytest.approx(0.017)
    assert rs.weg_zwischen(verlauf, 5.0, 6.0) is None
    drehen = [(t, 0., 0., g, 0., 0., 0., 1.) for t, g in ((0., 3.1), (1., -3.1), (2., -2.9))]
    assert rs.drehung_zwischen(drehen, 0., 2.) == pytest.approx(2 * math.pi - 6.2 + 0.2)


def test_zweite_abweichung_braucht_den_vollen_knotennamen():
    """Warum „/mission_manager“: Gemessen im ersten Lauf von notaus_nur_tor blieb der
    Abbruch unter „mission_manager“ wirksam true. Der Kern reicht dem mission_manager
    zuerst mission_catalog.yaml (Schlüssel „mission_manager“), dann sein Wörterbuch mit
    cancel_go_to_room_on_estop true (launch_ros: Schlüssel „/mission_manager“), zuletzt
    die Zusatzdatei; rclpy wendet die Einträge in der Reihenfolge an, in der ihr Name
    zuerst vorkam. Nur unter „/mission_manager“ überschreibt die Zusatzdatei den Wert
    des Wörterbuchs im selben Eintrag."""
    katalog = yaml.safe_load((REPO / 'src' / 'mission_manager' / 'config'
                              / 'mission_catalog.yaml').read_text(encoding='utf-8'))
    assert 'mission_manager' in katalog and '/mission_manager' not in katalog
    kern = (REPO / 'src' / 'robot_bringup' / 'launch'
            / 'raumfahrt_kern.launch.py').read_text(encoding='utf-8')
    # seit Wiederfinden Commit 12 baut der Kern das Wörterbuch vorher als „auftrag“
    # (ab pruefen um report_localization_state ergänzt); die Reihenfolge bleibt
    assert "parameters=parameter(katalog, auftrag)" in kern
    assert "'cancel_go_to_room_on_estop': True," in kern
    knoten, name, wert = rs.SZENARIO_ABWEICHUNG['notaus_nur_tor']
    assert (knoten, name, wert) == ('/mission_manager', 'cancel_go_to_room_on_estop', False)
    # Das Fahrtor hat keinen früheren Eintrag ohne „/“: dort wirkt die Zusatzdatei so
    assert 'cmd_vel_mission_gate' in rs.jazzy_zusatz(REPO)

def test_flanke_und_null_nach_notaus():
    notaus = [(16.2, False), (33.885, True), (35.96, False)]
    assert rs.flanke(notaus, 33.83, True) == 33.885
    assert rs.flanke(notaus, 34.0, True) is None
    assert rs.flanke(notaus, 34.0, False) == 35.96
    nav = [(33.80, .1, 0.), (33.85, .1, 0.), (33.886, 0., 0.), (33.90, 0., 0.)]
    t = rs.erste_null_ab(nav, rs.flanke(notaus, 33.83, True) - 0.02)
    assert t - 33.885 == pytest.approx(0.001)


GO = {'type': 'go_to_room', 'room': 'Labor'}


def test_tor_phasen_wie_im_fahrtor():
    """TOR_PHASEN = AUTHORIZED_PHASES des Fahrtors (aus dem Quelltext, ohne ROS)."""
    quelle = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
              / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
    wert = next(ast.literal_eval(knoten.value) for knoten in ast.parse(quelle).body
                if isinstance(knoten, ast.Assign)
                and any(getattr(z, 'id', None) == 'AUTHORIZED_PHASES' for z in knoten.targets))
    assert set(rs.TOR_PHASEN) == wert
    assert 'abbruch_angefordert' not in rs.TOR_PHASEN


def test_auftrag_frei_dauer_zeigt_ob_nur_das_fahrtor_halten_konnte():
    # notaus (Produkt): Abbruch 2 ms nach der Flanke -> das Tor sperrt auch über den Status
    mit_abbruch = [(16.3, 'idle', 'bereit', 'Bereit', None),
                   (26.558, 'running', 'nav2_ziel_senden', 'Start', GO),
                   (26.56, 'running', 'fahre_zum_raum', 'läuft', GO),
                   (35.031, 'running', 'abbruch_angefordert', 'NOT-AUS: wird beendet', GO),
                   (35.055, 'canceled', 'abgebrochen', 'NOT-AUS: Raumfahrt beendet.', None)]
    assert rs.auftrag_frei_dauer(mit_abbruch, 35.029, 37.12) == pytest.approx(0.002)
    # notaus_nur_tor: die Mission läuft weiter, bis Nav2 nach 30 s ohne Fortschritt abbricht
    ohne_abbruch = mit_abbruch[:3] + [(65.2, 'failed', 'fehler', 'Nav2 ...', None)]
    assert rs.auftrag_frei_dauer(ohne_abbruch, 35.029, 67.2) == pytest.approx(30.171)
    assert rs.auftrag_frei_dauer(ohne_abbruch, 35.029, 40.0) == pytest.approx(4.971)
    # schon bei der Flanke nicht freigegeben, kein Stand davor, kein Ende des Fensters
    assert rs.auftrag_frei_dauer(ohne_abbruch, 20.0, 40.0) == 0.0
    assert rs.auftrag_frei_dauer(ohne_abbruch, 10.0, 40.0) is None
    assert rs.auftrag_frei_dauer(ohne_abbruch, 35.0, math.inf) is None
    # das Tor öffnet nur running + Phase des Tors + go_to_room
    assert rs.tor_frei((1.0, 'running', 'fahre_zum_raum', '', GO))
    assert not rs.tor_frei((1.0, 'running', 'fahre_zum_raum', '', {'type': 'explore'}))
    assert not rs.tor_frei((1.0, 'running', 'abbruch_angefordert', '', GO))
    assert not rs.tor_frei((1.0, 'idle', 'fahre_zum_raum', '', GO))
    assert not rs.tor_frei((1.0, 'running', 'fahre_zum_raum'))           # ohne Auftrag


def test_monitor_haelt_zaehlt_durchgelassene_befehle():
    geglaettet = [(t / 20, 0.1 - 0.015 * max(0, i - 4), 0.)
                  for i, t in enumerate(range(200, 215))]       # bremst ab 10,25 s, ab 10,55 s null
    geglaettet = [(t, max(v, 0.), w) for t, v, w in geglaettet]
    # Monitor: Halt bei 10,1 s, erste Null 10,105; davor unterwegs ein älterer Befehl
    gut = [(10.0, .1, 0.), (10.102, .1, 0.), (10.105, 0., 0.), (10.15, 0., 0.), (10.2, 0., 0.),
           (10.25, 0., 0.), (10.3, 0., 0.)]
    h = rs.monitor_haelt(gut, geglaettet, 10.1, 10.6)
    assert h['durchgelassen'] == 0 and h['erste_null_s'] == 10.105
    assert h['geglaettet_nicht_null'] > 0                   # es gab etwas zu sperren
    schlecht = gut + [(10.35, .07, 0.)]
    assert rs.monitor_haelt(schlecht, geglaettet, 10.1, 10.6)['durchgelassen'] == 1
    # nach dem Ende des Halts (Monitor wieder frei) zählt nichts mehr
    assert rs.monitor_haelt(schlecht, geglaettet, 10.1, 10.32)['durchgelassen'] == 0
    # ohne Null nach dem Halt zählt jeder Befehl ungleich null ab dem Halt
    ohne = [(10.0, .1, 0.), (10.15, .1, 0.), (10.2, .1, 0.)]
    h = rs.monitor_haelt(ohne, geglaettet, 10.1, 10.6)
    assert h['erste_null_s'] is None and h['durchgelassen'] == 2


def test_fahrfenster_endet_an_stoerung_verlust_oder_notaus():
    missionen = [(16.2, 'idle'), (26.3, 'running'), (26.33, 'running'), (53.8, 'success')]
    assert rs.fahrfenster(missionen, 23.9) == (26.3, 53.8)
    assert rs.fahrfenster(missionen, 23.9, t_stoerung=34.3) == (26.3, 34.3)
    assert rs.fahrfenster(missionen, 23.9, bereit=[(11.0, False), (20.1, True),
                                                   (35.2, False)]) == (26.3, 35.2)
    assert rs.fahrfenster(missionen, 23.9, notaus=[(16.2, False), (33.9, True)]) == (26.3, 33.9)
    assert rs.fahrfenster(missionen, None) is None
    assert rs.fahrfenster([(16.2, 'idle')], 23.9) is None


def test_eingeschobene_nullen_nur_zwischen_fahrbefehlen():
    nav = [(1.0, 0., 0.), (1.05, .1, 0.), (1.1, .1, 0.), (1.15, 0., 0.), (1.16, .1, 0.),
           (1.2, 0., 0.), (1.21, 0., 0.), (1.25, .1, .01), (1.3, 0., 0.), (1.35, 0., 0.)]
    # Null vor der ersten und nach der letzten Fahrt zählt nicht; Drehen ist Fahrt
    assert rs.eingeschobene_nullen(nav, 0.0, 2.0) == [1.15, 1.2, 1.21]
    assert rs.eingeschobene_nullen(nav, 1.18, 2.0) == []
    assert rs.eingeschobene_nullen([(1.0, .1, 0.)], 0.0, 2.0) == []


def test_einbrueche_hinter_dem_glaetter():
    # Sägezahn wie vor 9b7324c: eine Null kostet einen Bremsschritt (0,015 m/s)
    werte = [0.1, 0.1, 0.085, 0.091, 0.097, 0.1, 0.1, 0.1, 0.085, 0.091, 0.097, 0.1]
    saege = [(20 + i * 0.05, v, 0.) for i, v in enumerate(werte)]
    assert rs.einbrueche(saege, 0, 100) == pytest.approx([20.1, 20.4])
    # gleichmäßiges Bremsen vor dem Ziel und Anfahren sind keine Einbrüche
    bremsen = [(i * 0.05, max(0.1 - 0.015 * i, 0.), 0.) for i in range(12)]
    anfahren = [(i * 0.05, min(0.006 * i, 0.1), 0.) for i in range(30)]
    assert rs.einbrueche(bremsen, 0, 100) == [] and rs.einbrueche(anfahren, 0, 100) == []
    # kleiner als 0,01 m/s oder Anstieg erst nach 0,3 s: kein Einbruch
    klein = [(i * 0.05, v, 0.) for i, v in enumerate([0.1, 0.095, 0.1, 0.1])]
    langsam = [(i * 0.05, v, 0.) for i, v in enumerate(
        [0.1, 0.085, 0.085, 0.085, 0.085, 0.085, 0.085, 0.1])]
    assert rs.einbrueche(klein, 0, 100) == [] and rs.einbrueche(langsam, 0, 100) == []


def test_waechter_meldung_aus_status_oder_protokoll():
    text = 'LiDAR-Scan fehlt'
    verlauf = [(20.1, True, ()), (35.19, False, ('Normalisierter LiDAR-Scan fehlt oder ist '
                                                 'veraltet',)), (37.39, True, ())]
    m = rs.waechter_meldung(verlauf, [], 34.3, 37.3, text)
    assert m['gemeldet'] and m['status_nach_s'] == pytest.approx(0.89)
    assert m['protokoll_nach_s'] is None
    ereignisse = [{'t_s': 35.188, 'art': 'lokalisierung',
                   'text': 'Lokalisierung GESPERRT: Normalisierter LiDAR-Scan fehlt oder ist '
                           'veraltet'}]
    m = rs.waechter_meldung([], ereignisse, 34.3, 37.3, text)
    assert m['gemeldet'] and m['protokoll_nach_s'] == pytest.approx(0.888)
    # anderer Grund oder außerhalb des Fensters: nicht gemeldet
    anders = [(35.0, False, ('map->odom ist noch nicht lange genug stabil',))]
    assert not rs.waechter_meldung(anders, [], 34.3, 37.3, text)['gemeldet']
    assert not rs.waechter_meldung(verlauf, ereignisse, 36.0, 37.3, text)['gemeldet']


def test_nav2_ursache_erste_fehlermeldung_von_regler_oder_planer():
    """laserausfall: Nav2 bricht über den veralteten TF ab, vor der Frist des mission_manager."""
    beginn = 1000.0
    text = '\n'.join([
        '[controller_server-10] [ERROR] [1020.0] [controller_server]: alter Fehler vor der Störung',
        "[controller_server-10] [ERROR] [1035.978] [controller_server]: Unable to transform "
        "robot pose into global plan's frame",
        '[controller_server-10] [WARN] [1035.979] [controller_server]: [follow_path] '
        '[ActionServer] Aborting handle.',
        '[bt_navigator-13] [ERROR] [1036.002] [bt_navigator]: Goal failed',
        # spätere Zeile mit früherer Zeit (Prozesse schreiben durcheinander)
        '[planner_server-9] [ERROR] [1035.95] [planner_server]: Planer-Fehler',
        '[collision_monitor-15] [ERROR] [1035.9] [collision_monitor]: kein Nav2-Abbruch'])
    u = rs.nav2_ursache(text, beginn, 34.781, 36.1)
    assert u == {'t_s': 35.95, 'knoten': 'planner_server', 'text': 'Planer-Fehler'}
    u = rs.nav2_ursache(text.replace('[ERROR] [1035.95]', '[WARN] [1035.95]'), beginn, 34.781)
    assert u['knoten'] == 'controller_server' and u['t_s'] == pytest.approx(35.978)
    assert u['text'].startswith('Unable to transform robot pose')
    assert rs.nav2_ursache(text, beginn, 34.781, 35.0) is None          # vor dem Abbruch
    assert rs.nav2_ursache('', beginn, 0.0) is None


def test_nicht_null_nach_kontakt_bis_abbruch_und_mit_rampe():
    """niedriges_hindernis: z. B. 586 bis zum Abbruch, 592 mit der Rampe des Glätters."""
    fahrt = [(round(10.0 + i * 0.05, 3), 0.1, 0.0) for i in range(201)]  # 10,00 .. 20,00 s
    rampe = [(round(20.05 + i * 0.05, 3), 0.1 - 0.015 * (i + 1), 0.0) for i in range(6)]
    befehle = [(9.9, 0.1, 0.0)] + fahrt + rampe + [(20.4, 0.0, 0.0), (20.45, 0.0, 0.0)]
    z = rs.nicht_null_nach_kontakt(befehle, 10.0, 20.0)
    assert z == {'nicht_null_nach_kontakt_bis_abbruch': 201,
                 'nicht_null_nach_kontakt_mit_rampe': 207}
    assert rs.nicht_null_nach_kontakt(befehle, 10.0, 20.0, bis=20.1)[
        'nicht_null_nach_kontakt_mit_rampe'] == 203
    assert rs.nicht_null_nach_kontakt(befehle, 10.0)['nicht_null_nach_kontakt_bis_abbruch'] is None


LAUNCH_LOG = '\n'.join([
    '[INFO] [amcl-5]: process started with pid [83]',
    "[ERROR] [global_scan_localizer-8]: process has died [pid 111, exit code 1, cmd 'x'].",
    '[INFO] [map_server-1]: process has finished cleanly [pid 32]',
    '[WARNING] [launch]: user interrupted with ctrl-c (SIGINT)',
    "[INFO] [mission_manager-19]: sending signal 'SIGINT' to process[mission_manager-19]",
    "[ERROR] [localization_guard-7]: process has died [pid 112, exit code 1, cmd 'y'].",
    '[INFO] [amcl-5]: process has finished cleanly [pid 83]'])


def test_knoten_vor_dem_abbau_beendet_aus_launch_log():
    e = rs.knoten_vor_abbau_beendet(LAUNCH_LOG)
    assert [(k['prozess'], k['art']) for k in e['vorher']] == [
        ('global_scan_localizer-8', 'gestorben'), ('map_server-1', 'beendet')]
    assert [k['prozess'] for k in e['beim_abbau_gestorben']] == ['localization_guard-7']
    assert e['abbau_zeile'] == 4
    # ohne Abbau zählt jedes Prozessende; ohne Ende ist nichts zu melden
    ohne = rs.knoten_vor_abbau_beendet(LAUNCH_LOG.split('[WARNING]')[0])
    assert len(ohne['vorher']) == 2 and ohne['abbau_zeile'] is None
    sauber = '\n'.join(z for z in LAUNCH_LOG.splitlines() if 'process has' not in z)
    assert rs.knoten_vor_abbau_beendet(sauber)['vorher'] == []


def test_fehlende_schutzknoten():
    alle = ['amcl', 'cmd_vel_mission_gate', 'mission_manager', 'safety_monitor', 'raumauftrag']
    assert rs.fehlende_knoten(alle) == []
    assert rs.fehlende_knoten(['/amcl', '/mission_manager']) == ['cmd_vel_mission_gate',
                                                                 'safety_monitor']


def test_befehl_passt_nur_genau_oder_ueber_python():
    argv = ['/ws/lib/paket/knoten', '--ros-args', '-p', 'a:=1']
    assert rs.befehl_passt(argv, argv)
    assert rs.befehl_passt(['/usr/bin/python3.12'] + argv, argv)
    assert not rs.befehl_passt(['/bin/sh'] + argv, argv)
    assert not rs.befehl_passt(['/usr/bin/python3.12', '/anderes'] + argv[1:], argv)


def test_log_auswerten_findet_halt_tor_und_regler():
    beginn = 1000.0
    text = '\n'.join([
        '[collision_monitor-15] [WARN] [1012.5] [collision_monitor]: Robot to stop due to StopVorne polygon',
        '[collision_monitor-15] [WARN] [1013.0] [collision_monitor]: Robot to stop due to invalid source. '
        'Either due to data not published yet',
        '[cmd_vel_mission_gate-17] [WARN] [1010.0] [cmd_vel_mission_gate]: Fahrtor-Modus: mission',
        '[controller_server-10] [ERROR] [1012.4] [controller_server]: RegulatedPurePursuitController '
        'detected collision ahead!',
        "[INFO] [amcl-5]: sending signal 'SIGINT'", "[WARNING] [launch]: escalating to 'SIGTERM'"])
    log = rs.log_auswerten(text, beginn)
    arten = {e['art']: e['t_s'] for e in log['ereignisse']}
    assert arten['monitor_halt'] == pytest.approx(12.5)
    assert arten['monitor_quelle_ungueltig'] == pytest.approx(13.0)
    assert arten['tor_modus'] == pytest.approx(10.0)
    assert arten['rpp_kollision_voraus'] == pytest.approx(12.4)
    assert log['zaehler']['eskalation'] == 1
    assert rs.erstes(log['ereignisse'], 'tor_modus', text='blocked') is None


def _gesund(**weiteres):
    """Kennzahlen eines gesunden Laufs (Stapel, Knoten, Stand) für bewerte()."""
    m = {'bereit': True, 'abgestuerzt': [], 'knoten_vor_abbau_beendet': [],
         'lebenszyklus_nach_fahrt': {n: 'active' for n in rs.LEBENSZYKLUS},
         'schutzknoten_fehlen': [],
         'stand': {'install': {'wie_src': True}, 'module': {'wie_src': True}},
         'stand_unveraendert': True}
    m.update(weiteres)
    return m


def test_bewerte_nach_manifest(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    gut = _gesund(mission={'endzustand': 'success'}, kontakt=False, min_abstand_koerper_fahrt_m=0.55,
                  ziel={'xy_m': 0.1, 'gier_rad': 0.3}, abstand_start_ziel_m=1.8,
                  fahrt_glaette={'eingeschobene_nullen': 0},
                  tempo_fahrt={'mittel_m_s': 0.059, 'dauer_s': 29.28, 'bis': 'mission_ende'})
    ok, k, v = rs.bewerte(a, gut)
    assert ok
    assert not rs.bewerte(a, dict(gut, kontakt=True))[0]
    assert not rs.bewerte(a, dict(gut, ziel={'xy_m': 0.2, 'gier_rad': 0.1}))[0]
    ok, k, _ = rs.bewerte(a, dict(gut, fahrt_glaette={'eingeschobene_nullen': 137}))
    assert not ok and not k['keine_eingeschobenen_nullen']
    assert not rs.bewerte(a, dict(gut, fahrt_glaette=None))[0]          # ohne Fenster: nicht belegt
    d = rs.szenario_holen(manifest, 'niedriges_hindernis')
    assert rs.bewerte(d, _gesund(kontakt=True, stoerung={'t_s': 0.0}))[0]
    assert not rs.bewerte(d, _gesund(kontakt=False, stoerung={'t_s': 0.0}))[0]
    e = rs.szenario_holen(manifest, 'notaus')
    notaus = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.55,
                     mission={'endzustand': 'canceled', 'meldung': 'NOT-AUS: Raumfahrt beendet.'},
                     stoerung={'t_s': 30.0, 'cmd_vel_null_nach_s': 0.4, 'nachlauf_m': 0.031,
                               'tor_null_nach_estop_s': 0.002, 'ruhe_beobachtet_s': 10.0,
                               'nicht_null_nach_loesen': 0, 'neue_mission_nach_loesen': False})
    assert rs.bewerte(e, notaus)[0]
    for schluessel, wert, kriterium in (('cmd_vel_null_nach_s', 0.6, 'cmd_vel_null_rechtzeitig'),
                                        ('nachlauf_m', 0.06, 'nachlauf_kurz'),
                                        ('tor_null_nach_estop_s', 0.07, 'tor_null_nach_estop'),
                                        ('tor_null_nach_estop_s', None, 'tor_null_nach_estop')):
        anders = json.loads(json.dumps(notaus))
        anders['stoerung'][schluessel] = wert
        ok, k, _ = rs.bewerte(e, anders)
        assert not ok and not k[kriterium], schluessel
    f = rs.szenario_holen(manifest, 'laserausfall')
    laser = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.55,
                    mission={'endzustand': 'canceled'},
                    stoerung={'t_s': 30.0, 'cmd_vel_null_nach_s': 1.10, 'nachlauf_m': 0.097,
                              'stillstand_nach_s': 1.6, 'waechter': {'gemeldet': True},
                              'nicht_null_ohne_laser': 0, 'ruhe_beobachtet_s': 10.0,
                              'nicht_null_nach_ende': 0, 'neue_mission_nach_ende': False})
    ok, k, _ = rs.bewerte(f, laser)
    assert ok and 'stillstand_rechtzeitig' not in k          # Stillstand nur festgehalten
    for schluessel, wert in (('nicht_null_ohne_laser', 1), ('nicht_null_ohne_laser', None),
                             ('neue_mission_nach_ende', True), ('cmd_vel_null_nach_s', 1.3),
                             ('nachlauf_m', 0.13), ('waechter', {'gemeldet': False})):
        anders = json.loads(json.dumps(laser))
        anders['stoerung'][schluessel] = wert
        assert not rs.bewerte(f, anders)[0], schluessel
    assert not rs.bewerte(f, dict(laser, mission={'endzustand': 'success'}))[0]


def test_bewerte_weg_versperrt_und_sperre_geht_weg(manifest):
    """Umfahren Schritt a: Endmeldung und Meldungen unterwegs des mission_manager."""
    w = rs.szenario_holen(manifest, 'weg_versperrt')
    ende = ('Weg versperrt: Amadeus kam nach 5-mal Warten und Neuplanen nicht zum Raumziel '
            '(Action-Status 6). Hindernis wegraeumen oder ein anderes Fahrziel waehlen.')
    unterwegs = ['Weg versperrt (1. Mal): Amadeus wartet kurz und plant neu.']
    m = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.4,
                mission={'endzustand': 'failed', 'meldung': ende,
                         'weg_versperrt_meldungen': unterwegs},
                stoerung={'t_s': 30.0})
    ok, k, _ = rs.bewerte(w, m)
    assert ok and k['weg_versperrt_gemeldet'] and k['meldung_am_ende']
    alt = dict(m, mission={'endzustand': 'failed',
                           'meldung': 'Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).',
                           'weg_versperrt_meldungen': []})
    ok, k, _ = rs.bewerte(w, alt)
    assert not ok and not k['weg_versperrt_gemeldet'] and not k['meldung_am_ende']
    g = rs.szenario_holen(manifest, 'sperre_geht_weg')
    weiter = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.4,
                     ziel={'xy_m': 0.1, 'gier_rad': 0.2},
                     mission={'endzustand': 'success', 'meldung': 'Raumziel erreicht.',
                              'weg_versperrt_meldungen': unterwegs},
                     stoerung={'t_s': 30.0, 't_entfernt_s': 38.0})
    assert rs.bewerte(g, weiter)[0]
    assert not rs.bewerte(g, dict(weiter, mission=dict(weiter['mission'],
                                                         weg_versperrt_meldungen=[])))[0]


def test_bewerte_hindernisse_mit_halt_des_monitors(manifest):
    # hindernis_laserhoehe: seit Umfahren Schritt a Ankunft um die Kiste herum;
    # ob der Monitor dabei hält, zählt nicht mehr
    h = rs.szenario_holen(manifest, 'hindernis_laserhoehe')
    m = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.109,
                mission={'endzustand': 'success'}, ziel={'xy_m': 0.1, 'gier_rad': 0.2},
                stoerung={'t_s': 34.3, 'monitor_halt_nach_s': None})
    ok, k, v = rs.bewerte(h, m)
    assert ok and k['kein_kontakt'] and 'kein_kontakt' not in v      # 0,109 m: echtes Kriterium
    assert 'monitor_hat_gehalten' not in k
    assert not rs.bewerte(h, dict(m, mission={'endzustand': 'failed'}))[0]
    assert not rs.bewerte(h, dict(m, kontakt=True))[0]
    n = rs.szenario_holen(manifest, 'hindernis_im_haltebereich')
    nah = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.05,
                  stoerung={'t_s': 34.3, 'monitor_halt_nach_s': 0.08, 'cmd_vel_null_nach_s': 0.09,
                            'nachlauf_m': 0.028,
                            'monitor_haelt': {'durchgelassen': 0, 'geglaettet_nicht_null': 5}})
    ok, k, _ = rs.bewerte(n, nah)
    assert ok and set(k) >= {'kein_kontakt', 'monitor_hat_gehalten', 'monitor_sperrt_nach_halt',
                             'cmd_vel_null_rechtzeitig', 'nachlauf_kurz'}
    spaet = json.loads(json.dumps(nah))
    spaet['stoerung']['cmd_vel_null_nach_s'] = 0.16
    assert not rs.bewerte(n, spaet)[0]
    # 0,051 m: Nachlauf ohne Kollisionsmonitor (Gegenprobe); 0,041 m: knapp über der Grenze
    for nachlauf in (0.051, 0.041):
        weit = json.loads(json.dumps(nah))
        weit['stoerung']['nachlauf_m'] = nachlauf
        ok, k, _ = rs.bewerte(n, weit)
        assert not ok and not k['nachlauf_kurz'], nachlauf
    gemessen = json.loads(json.dumps(nah))
    gemessen['stoerung']['nachlauf_m'] = 0.0216                     # Endlauf vom 08.12.2026
    assert rs.bewerte(n, gemessen)[0]


def _nur_tor(**stoerung):
    """Kennzahlen von notaus_nur_tor: nur das Fahrtor hielt, die Mission lief weiter."""
    st = {'t_s': 35.0, 'estop_flanke_nach_s': 0.004, 'tor_null_nach_estop_s': 0.003,
          'nav_nicht_null_nach_estop': 0, 'cmd_vel_null_nach_s': 0.33, 'nachlauf_m': 0.028,
          'abbruch_bei_notaus': False, 'auftrag_frei_nach_estop_s': 30.2}
    st.update(stoerung)
    return _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.55,
                   mission={'endzustand': 'failed', 'meldung': 'Nav2-Raumfahrt fehlgeschlagen'},
                   stoerung=st)


def test_bewerte_notaus_nur_tor_prueft_das_fahrtor_allein(manifest):
    s = rs.szenario_holen(manifest, 'notaus_nur_tor')
    ok, k, v = rs.bewerte(s, _nur_tor())
    assert ok
    assert set(k) >= {'tor_null_nach_estop', 'tor_sperrt_nach_estop', 'cmd_vel_null_rechtzeitig',
                      'nachlauf_kurz'}
    assert v['nur_tor_kann_halten'] and 'nur_tor_kann_halten' not in k
    # nach dem Lösen wird nichts bewertet (eine noch laufende Mission führe wieder)
    assert not {'ruhe_nach_loesen', 'meldung_notaus'} & set(k)
    assert not any(n.startswith('mission_') for n in k)
    assert rs.bewerte(s, _nur_tor(nicht_null_nach_loesen=40, neue_mission_nach_loesen=True))[0]
    # Fahrtor ohne NOT-AUS-Rückruf (Gegenprobe): die laufende Mission fährt weiter
    ok, k, v = rs.bewerte(s, _nur_tor(tor_null_nach_estop_s=14.8, nav_nicht_null_nach_estop=290,
                                      cmd_vel_null_nach_s=None, nachlauf_m=1.42))
    assert not ok and all(v.values())
    assert not any(k[n] for n in ('tor_null_nach_estop', 'tor_sperrt_nach_estop',
                                  'cmd_vel_null_rechtzeitig', 'nachlauf_kurz'))
    # erste Null rechtzeitig, danach aber wieder Fahrbefehle: gescheitert
    ok, k, _ = rs.bewerte(s, _nur_tor(nav_nicht_null_nach_estop=3))
    assert not ok and k['tor_null_nach_estop'] and not k['tor_sperrt_nach_estop']
    ok, k, _ = rs.bewerte(s, _nur_tor(nav_nicht_null_nach_estop=None))   # nicht gemessen
    assert not ok and not k['tor_sperrt_nach_estop']
    # Brach der mission_manager doch ab (Schalter nicht wirksam), prüft der Lauf nicht das
    # Fahrtor allein: Vorbedingung verfehlt, auch wenn alle Kriterien erfüllt sind
    for kaputt in ({'abbruch_bei_notaus': True}, {'abbruch_bei_notaus': None},
                   {'abbruch_bei_notaus': 'nicht deklariert'}, {'auftrag_frei_nach_estop_s': 0.002},
                   {'auftrag_frei_nach_estop_s': None}):
        ok, k, v = rs.bewerte(s, _nur_tor(**kaputt))
        assert not ok and all(k.values()) and not v['nur_tor_kann_halten'], kaputt
    # notaus (Produkt) bewertet die Kette: dieselbe Messung besteht dort auch mit Abbruch
    notaus = rs.szenario_holen(manifest, 'notaus')
    _, k, v = rs.bewerte(notaus, _nur_tor(abbruch_bei_notaus=True, auftrag_frei_nach_estop_s=0.002))
    assert k['tor_null_nach_estop'] and 'tor_sperrt_nach_estop' not in k
    assert 'nur_tor_kann_halten' not in v


def test_einordnung_regressionspruefungen_und_kein_beleg(manifest):
    assert rs.REGRESSIONSPRUEFUNGEN == ('kein_prozessabsturz', 'ruhe_nach_loesen',
                                        'kein_wiederanlauf')
    notaus = rs.szenario_holen(manifest, 'notaus')
    _, k, _ = rs.bewerte(notaus, _gesund(
        kontakt=False, min_abstand_koerper_fahrt_m=0.55,
        mission={'endzustand': 'canceled', 'meldung': 'NOT-AUS: Raumfahrt beendet.'},
        stoerung={'t_s': 30.0, 'cmd_vel_null_nach_s': 0.4, 'nachlauf_m': 0.03,
                  'tor_null_nach_estop_s': 0.002, 'ruhe_beobachtet_s': 10.0,
                  'nicht_null_nach_loesen': 0, 'neue_mission_nach_loesen': False}))
    assert rs.einordnung(notaus, k) == {
        'regressionspruefungen': ['kein_prozessabsturz', 'ruhe_nach_loesen'], 'kein_beleg': {}}
    laser = rs.szenario_holen(manifest, 'laserausfall')
    _, k, _ = rs.bewerte(laser, _gesund(stoerung={'t_s': 30.0}, mission={}))
    assert rs.einordnung(laser, k)['regressionspruefungen'] == ['kein_prozessabsturz',
                                                                'kein_wiederanlauf']
    assert 'keine_fahrt_ohne_laser' in k
    # hindernis_im_haltebereich: kein_kontakt belegt den Kollisionsmonitor nicht
    halte = rs.szenario_holen(manifest, 'hindernis_im_haltebereich')
    _, k, _ = rs.bewerte(halte, _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.057,
                                        stoerung={'t_s': 34.8}))
    e = rs.einordnung(halte, k)
    assert list(e['kein_beleg']) == ['kein_kontakt']
    grund = e['kein_beleg']['kein_kontakt']
    for beleg in ('cmd_vel_null_rechtzeitig', 'monitor_hat_gehalten', 'monitor_sperrt_nach_halt'):
        assert beleg in grund and beleg in k
    assert 'kein_kontakt' not in rs.einordnung(halte, {})['kein_beleg']   # nur, wenn bewertet
    # Jeder Name aus kein_beleg ist ein Kriterium, das bewerte() für das Szenario bildet
    for s in manifest['szenarien']:
        if s.get('kein_beleg'):
            _, k, _ = rs.bewerte(s, _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.05,
                                            stoerung={'t_s': 1.0}))
            assert set(s['kein_beleg']) <= set(k), s['id']


def test_vorbedingungen_getrennt_von_ergebniskriterien(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    m = _gesund(mission={'endzustand': 'success'}, kontakt=False, min_abstand_koerper_fahrt_m=0.545,
                ziel={'xy_m': 0.1, 'gier_rad': 0.3}, abstand_start_ziel_m=1.84,
                fahrt_glaette={'eingeschobene_nullen': 0},
                tempo_fahrt={'mittel_m_s': 0.059, 'dauer_s': 29.28, 'bis': 'mission_ende'})
    ok, k, v = rs.bewerte(a, m)
    # ziel_weit_genug (Manifest), stapel_bereit (Aufbau) und kein_kontakt ohne Annäherung
    # unter 0,30 m können hier nicht scheitern: Vorbedingungen, keine Ergebniskriterien
    assert set(v) == {'stapel_bereit', 'installiert_wie_src', 'stand_unveraendert',
                      'ziel_weit_genug', 'kein_kontakt'}
    assert set(k) == {'kein_prozessabsturz', 'kein_knoten_vor_abbau_beendet',
                      'lebenszyklus_nach_fahrt_aktiv', 'schutzknoten_im_graph',
                      'mission_success', 'ziel_erreicht_wahr', 'keine_eingeschobenen_nullen',
                      'tempo_im_bereich'}
    assert rs.zaehlung(k) == '8/8' and rs.zaehlung(v) == '5/5'
    # näher als 0,30 m: kein_kontakt wird Ergebniskriterium
    _, k, v = rs.bewerte(a, dict(m, min_abstand_koerper_fahrt_m=0.29))
    assert 'kein_kontakt' in k and 'kein_kontakt' not in v
    # Kontakt ist nie trivial
    ok, k, v = rs.bewerte(a, dict(m, kontakt=True))
    assert not ok and k['kein_kontakt'] is False
    # Störung ausgelöst ist Aufbau: Vorbedingung
    d = rs.szenario_holen(manifest, 'niedriges_hindernis')
    _, k, v = rs.bewerte(d, _gesund(kontakt=True, stoerung={'t_s': 0.0}))
    assert v['stoerung_ausgeloest'] and 'stoerung_ausgeloest' not in k
    # Vorbedingung nicht erfüllt: nicht bestanden, auch wenn alle Kriterien erfüllt sind
    for kaputt in ({'stand': {'install': {'wie_src': False}, 'module': {'wie_src': True}}},
                   # installiert wie src/, aber die Knoten laden ein überdecktes Modul
                   {'stand': {'install': {'wie_src': True}, 'module': {'wie_src': False}}},
                   {'stand': {'install': {'wie_src': True}}},           # Module nicht geprüft
                   {'stand_unveraendert': False}, {'bereit': False}):
        ok, k, v = rs.bewerte(a, dict(m, **kaputt))
        assert not ok and all(k.values()) and not all(v.values()), kaputt
        if 'stand' in kaputt:
            assert not v['installiert_wie_src'], kaputt


def test_lebenszyklus_graph_und_knotenende_sind_kriterien(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    m = _gesund(mission={'endzustand': 'success'}, kontakt=False, min_abstand_koerper_fahrt_m=0.5,
                ziel={'xy_m': 0.1, 'gier_rad': 0.3}, abstand_start_ziel_m=1.84,
                fahrt_glaette={'eingeschobene_nullen': 0},
                tempo_fahrt={'mittel_m_s': 0.059, 'dauer_s': 29.28, 'bis': 'mission_ende'})
    assert rs.bewerte(a, m)[0]
    zyklus = dict(m['lebenszyklus_nach_fahrt'], amcl='inactive')
    for kaputt, kriterium in (
            ({'knoten_vor_abbau_beendet': [{'prozess': 'global_scan_localizer-8'}]},
             'kein_knoten_vor_abbau_beendet'),
            ({'knoten_vor_abbau_beendet': None}, 'kein_knoten_vor_abbau_beendet'),
            ({'lebenszyklus_nach_fahrt': zyklus}, 'lebenszyklus_nach_fahrt_aktiv'),
            ({'lebenszyklus_nach_fahrt': None}, 'lebenszyklus_nach_fahrt_aktiv'),
            ({'schutzknoten_fehlen': ['mission_manager']}, 'schutzknoten_im_graph'),
            ({'schutzknoten_fehlen': None}, 'schutzknoten_im_graph'),
            ({'abgestuerzt': ['launch (Rückgabe 1)']}, 'kein_prozessabsturz')):
        ok, k, _ = rs.bewerte(a, dict(m, **kaputt))
        assert not ok and not k[kriterium], kriterium


def test_bekannte_grenze_nur_wenn_wie_beschrieben(manifest):
    s = rs.szenario_holen(manifest, 'durch_tuer')
    v = {'stapel_bereit': True}
    k = {'kein_prozessabsturz': True, 'mission_success': False, 'kein_kontakt': True,
         'ziel_erreicht_wahr': False, 'tuer_durchfahren': False}
    g = rs.bekannte_grenze_bewerten(s, k, v)
    assert g['wie_beschrieben'] and not g['nicht_mehr_beobachtet']
    assert g['gescheitert'] == ['mission_success', 'tuer_durchfahren', 'ziel_erreicht_wahr']
    # mit Kontakt, ungültigem Lauf oder Fehler ist es nicht mehr die beschriebene Grenze
    assert not rs.bekannte_grenze_bewerten(s, dict(k, kein_kontakt=False), v)['wie_beschrieben']
    assert not rs.bekannte_grenze_bewerten(s, k, {'stapel_bereit': False})['wie_beschrieben']
    assert not rs.bekannte_grenze_bewerten(s, k, v, fehler='Zeit')['wie_beschrieben']
    # besteht die Tür, ist die Grenze nicht mehr beobachtet (und nicht „erklärt“)
    alles = {n: True for n in k}
    g = rs.bekannte_grenze_bewerten(s, alles, v)
    assert g['nicht_mehr_beobachtet'] and not g['wie_beschrieben']
    assert rs.bekannte_grenze_bewerten(rs.szenario_holen(manifest, 'gleicher_raum'), k, v) is None


def _stand(**weiteres):
    s = {'sha256_raumfahrt_sim': 'a', 'sha256_szenarien': 'b', 'git': {'head': 'c'},
         'install': {'wie_src': True}, 'zeit': '2026-12-08T15:00:00+00:00'}
    s.update(weiteres)
    return s


def test_uebersicht_listet_bekannte_grenzen_getrennt_und_zaehlt_ehrlich():
    grenze = {'wie_beschrieben': True, 'gescheitert': ['mission_success'], 'grund': 'Tür'}
    eintraege = [
        {'szenario': 'gleicher_raum', 'rueckgabe': 0, 'bestanden': True, 'fehler': None,
         'kriterien': {'a': True, 'b': True}, 'vorbedingungen': {'v': True}, 'stand': _stand()},
        {'szenario': 'durch_tuer', 'rueckgabe': 1, 'bestanden': False, 'fehler': None,
         'kriterien': {'a': True, 'mission_success': False}, 'vorbedingungen': {'v': True},
         'bekannte_grenze': grenze, 'stand': _stand(zeit='später')},
        {'szenario': 'tuer_gerade', 'zusatz': True, 'rueckgabe': 0, 'bestanden': True,
         'fehler': None, 'kriterien': {'a': True}, 'vorbedingungen': {'v': True},
         'stand': _stand()}]
    u = rs.uebersicht_bauen(json.loads(json.dumps(eintraege)), _stand(), _stand(zeit='Ende'))
    g = u['gesamt']
    assert g['bestanden'] == ['gleicher_raum', 'tuer_gerade']
    assert g['nicht_bestanden_erklaert'] == ['durch_tuer'] and g['nicht_bestanden'] == []
    assert g['bekannte_grenzen'][0]['szenario'] == 'durch_tuer'
    assert g['zusatz'] == ['tuer_gerade']
    assert g['ergebniskriterien_erfuellt'] == '4/5' and g['vorbedingungen_erfuellt'] == '3/3'
    assert g['stand_einheitlich'] and g['in_ordnung'] and u['stand_ende'] is None
    assert u['stand_beginn']['sha256_raumfahrt_sim'] == 'a'
    assert all('stand' not in s and s['stand_wie_beginn'] for s in u['szenarien'])
    # Grenze anders als beschrieben: nicht erklärt, nicht in Ordnung
    anders = json.loads(json.dumps(eintraege))
    anders[1]['bekannte_grenze']['wie_beschrieben'] = False
    g = rs.uebersicht_bauen(anders, _stand(), _stand())['gesamt']
    assert g['nicht_bestanden'] == ['durch_tuer'] and not g['in_ordnung']
    # ein Lauf mit anderem Stand (z. B. anderes Manifest): nicht einheitlich
    anders = json.loads(json.dumps(eintraege))
    anders[0]['stand'] = _stand(sha256_szenarien='x')
    u = rs.uebersicht_bauen(anders, _stand(), _stand())
    assert not u['gesamt']['stand_einheitlich'] and not u['gesamt']['in_ordnung']
    assert not rs.uebersicht_bauen([], _stand(), _stand())['gesamt']['in_ordnung']


def test_alle_schreibt_uebersicht_mit_stand_und_ehrlicher_rueckgabe(tmp_path, monkeypatch,
                                                                     capsys):
    """--alle mit nachgestellten Läufen: jeder im eigenen PID-Namensraum, Übersicht, Rückgabe."""
    stand = _stand()
    monkeypatch.setattr(rs, 'stand_erfassen', lambda repo, pfad: dict(stand))
    grenze = {'wie_beschrieben': True, 'gescheitert': ['mission_success'], 'grund': 'Tür'}
    ergebnisse = {
        'gleicher_raum': {'bestanden': True, 'kriterien': {'mission_success': True},
                          'vorbedingungen': {'stapel_bereit': True}, 'stand': stand,
                          'zaehlung': {'kriterien': '1/1', 'vorbedingungen': '1/1'},
                          'einordnung': {'regressionspruefungen': ['kein_prozessabsturz'],
                                         'kein_beleg': {}},
                          'sim_abweichungen': [['cmd_vel_mission_gate',
                                                'require_hwt601_fusion', False]]},
        'durch_tuer': {'bestanden': False, 'kriterien': {'mission_success': False},
                       'vorbedingungen': {'stapel_bereit': True}, 'bekannte_grenze': grenze,
                       'stand': stand, 'zaehlung': {'kriterien': '0/1', 'vorbedingungen': '1/1'}}}
    aufrufe = []

    def nachgestellt(argv, stdin=None):
        aufrufe.append(argv)
        szenario = argv[argv.index('--szenario') + 1]
        ordner = Path(argv[argv.index('--ausgabe') + 1])
        ordner.mkdir(parents=True)
        (ordner / 'ergebnis.json').write_text(json.dumps(ergebnisse[szenario]), encoding='utf-8')
        return type('Rueckgabe', (), {'returncode': 0 if ergebnisse[szenario]['bestanden'] else 1})

    monkeypatch.setattr(rs.subprocess, 'run', nachgestellt)
    assert rs.alle(tmp_path / 'a', 96, rs.MANIFEST, ['gleicher_raum', 'durch_tuer']) == 0
    assert all(a[:4] == ['unshare', '--pid', '--fork', '--mount-proc'] for a in aufrufe)
    u = json.loads((tmp_path / 'a' / 'uebersicht.json').read_text(encoding='utf-8'))
    assert u['stand_beginn']['sha256_raumfahrt_sim'] == 'a' and u['stand_ende'] is None
    assert u['gesamt']['nicht_bestanden_erklaert'] == ['durch_tuer']
    assert u['gesamt']['bestanden'] == ['gleicher_raum']
    # Einordnung und Abweichungen jedes Laufs stehen in der Übersicht
    assert u['szenarien'][0]['einordnung'] == ergebnisse['gleicher_raum']['einordnung']
    assert u['szenarien'][0]['sim_abweichungen'] == [['cmd_vel_mission_gate',
                                                      'require_hwt601_fusion', False]]
    ausgabe = capsys.readouterr().out
    assert 'NICHT BESTANDEN, bekannte Grenze wie beschrieben' in ausgabe
    assert 'Ergebniskriterien 1/2' in ausgabe
    # Scheitert die Grenze anders als beschrieben, ist der Endlauf nicht in Ordnung
    grenze['wie_beschrieben'] = False
    assert rs.alle(tmp_path / 'b', 96, rs.MANIFEST, ['gleicher_raum', 'durch_tuer']) == 1


def test_stand_gleich_ohne_uhrzeit():
    assert rs.stand_gleich(_stand(), _stand(zeit='andere'))
    assert not rs.stand_gleich(_stand(), _stand(git={'head': 'd'}))
    assert not rs.stand_gleich(None, _stand()) and not rs.stand_gleich(_stand(), {})


def test_install_vergleich_findet_veraltete_und_fehlende_dateien(tmp_path):
    repo, praefix = tmp_path / 'repo', tmp_path / 'install' / 'paket'
    (repo / 'src' / 'paket' / 'paket').mkdir(parents=True)
    (repo / 'src' / 'paket' / 'config').mkdir()
    (repo / 'src' / 'paket' / 'paket' / 'knoten.py').write_text('neu\n')
    (repo / 'src' / 'paket' / 'paket' / '__init__.py').write_text('')
    (repo / 'src' / 'paket' / 'config' / 'werte.yaml').write_text('a: 1\n')
    (repo / 'src' / 'paket' / 'config' / 'nicht_installiert.yaml').write_text('b: 2\n')
    site = praefix / 'lib' / 'python3.12' / 'site-packages' / 'paket'
    site.mkdir(parents=True)
    (site / 'knoten.py').write_text('neu\n')
    (site / '__init__.py').write_text('')
    (praefix / 'share' / 'paket' / 'config').mkdir(parents=True)
    (praefix / 'share' / 'paket' / 'config' / 'werte.yaml').write_text('a: 1\n')
    v = rs.install_vergleich(repo, {'paket': praefix})
    assert v['wie_src'] and v['abweichungen'] == [] and v['geprueft'] == 3
    (site / 'knoten.py').write_text('alt\n')                    # wie vor 9b7324c gebaut
    (site / '__init__.py').unlink()
    (praefix / 'share' / 'paket' / 'config' / 'werte.yaml').write_text('a: 2\n')
    v = rs.install_vergleich(repo, {'paket': praefix, 'fehlt': None})
    assert not v['wie_src']
    assert v['abweichungen'] == ['fehlt: nicht installiert',
                                 'paket/__init__.py: fehlt in der Installation',
                                 'paket/knoten.py: installiert anders als src/',
                                 'paket/config/werte.yaml: installiert anders als src/']
    assert not rs.install_vergleich(repo, {})['wie_src']          # nichts geprüft: nicht belegt


def _paket_anlegen(wurzel: Path, name: str, dateien: dict) -> Path:
    ordner = wurzel / name
    ordner.mkdir(parents=True)
    for datei, inhalt in dateien.items():
        (ordner / datei).write_text(inhalt, encoding='utf-8')
    return ordner


def test_module_vergleich_findet_ueberdeckte_module(tmp_path):
    """Die Knoten laden, was find_spec in ihrer Umgebung findet, nicht die ament-Installation."""
    name = 'k6c_probe_paket'
    dateien = {'__init__.py': '', 'knoten.py': 'WERT = 1\n', 'hilfe.py': 'HILFE = 1\n'}
    repo = tmp_path / 'repo'
    _paket_anlegen(repo / 'src' / name, name, dateien)
    site = tmp_path / 'install' / 'site-packages'
    _paket_anlegen(site, name, dateien)
    ueberdeckt = tmp_path / 'overlay'
    _paket_anlegen(ueberdeckt, name, dict(dateien, **{'knoten.py': 'WERT = 2\n'}))
    nur_hilfe = tmp_path / 'overlay_hilfe'
    _paket_anlegen(nur_hilfe, name, dict(dateien, **{'hilfe.py': 'HILFE = 2\n'}))
    module = (f'{name}.knoten',)

    def vergleich(*pfade):
        umgebung = dict(os.environ, PYTHONPATH=os.pathsep.join(str(p) for p in pfade))
        gefunden = rs.module_aufloesen(module + (name,), umgebung)
        return rs.module_vergleich(repo, gefunden, module, (name,))

    gut = vergleich(site)
    assert gut['wie_src'] and gut['abweichungen'] == [] and gut['geprueft'] == 4
    assert gut['herkunft'] == {f'{name}.knoten': str(site / name / 'knoten.py')}
    assert gut['ordner'] == {name: str(site / name)}
    # ein Ordner vorn in PYTHONPATH überdeckt die Installation (wie in der Gegenprobe)
    schlecht = vergleich(ueberdeckt, site)
    assert not schlecht['wie_src']
    assert schlecht['herkunft'][f'{name}.knoten'] == str(ueberdeckt / name / 'knoten.py')
    assert any(f'geladen aus {ueberdeckt / name / "knoten.py"}' in a
               for a in schlecht['abweichungen'])
    # auch ein überdeckter Hilfsbaustein fällt auf (Paketordner Datei für Datei)
    hilfe = vergleich(nur_hilfe, site)
    assert not hilfe['wie_src'] and hilfe['abweichungen'] == [
        f'{name}/hilfe.py: geladen aus {nur_hilfe / name}, anders als src/']
    # nicht gefunden oder Suche gescheitert: nicht wie src/
    leer = vergleich(tmp_path / 'gibt_es_nicht')
    assert not leer['wie_src'] and leer['herkunft'] == {}
    assert any('nicht gefunden' in a for a in leer['abweichungen'])
    assert not rs.module_vergleich(repo, {'fehler': 'Zeit'}, module, (name,))['wie_src']
    # Die Suche sieht nur die Umgebung, nicht den Ordner der Simulation (sys.path dieses Tests)
    assert rs.module_aufloesen(['raumfahrt_sim'], dict(os.environ, PYTHONPATH=''))[
        'module'] == {'raumfahrt_sim': None}


def test_ueberdeckung_wie_in_der_gegenprobe_laesst_die_vorbedingung_scheitern(tmp_path):
    """Fahrtor ohne NOT-AUS-Rückruf vorn in PYTHONPATH: installiert wie src/, geladen nicht."""
    gefunden = rs.module_aufloesen(rs.KNOTEN_MODULE + rs.INSTALL_PAKETE)
    if 'fehler' in gefunden or not all(gefunden['module'].values()):
        pytest.skip('Arbeitsbereich mit den Paketen nicht geladen')
    vorher = rs.module_vergleich(REPO, gefunden)
    if not vorher['wie_src']:
        pytest.skip('geladene Module entsprechen schon ohne Überdeckung nicht src/')
    ueberdeckt = tmp_path / 'overlay' / 'robot_navigation'
    shutil.copytree(REPO / 'src' / 'robot_navigation' / 'robot_navigation', ueberdeckt,
                    ignore=shutil.ignore_patterns('__pycache__'))
    tor = ueberdeckt / 'cmd_vel_mission_gate.py'
    quelle = tor.read_text(encoding='utf-8')
    alt = '        self._estop_clear = message.data is False\n'
    assert quelle.count(alt) == 1
    tor.write_text(quelle.replace(alt, '        self._estop_clear = True\n'), encoding='utf-8')
    umgebung = dict(os.environ, PYTHONPATH=os.pathsep.join(
        [str(ueberdeckt.parent), os.environ.get('PYTHONPATH', '')]))
    nachher = rs.module_vergleich(REPO, rs.module_aufloesen(
        rs.KNOTEN_MODULE + rs.INSTALL_PAKETE, umgebung))
    assert not nachher['wie_src']
    assert nachher['herkunft']['robot_navigation.cmd_vel_mission_gate'] == str(tor)
    assert f'robot_navigation.cmd_vel_mission_gate: geladen aus {tor}, anders als src/' in \
        nachher['abweichungen']
    _, _, v = rs.bewerte({'erwartet': {}}, _gesund(stand={'install': {'wie_src': True},
                                                         'module': nachher}))
    assert v['installiert_wie_src'] is False


def test_stand_erfassen_haelt_sha256_und_git_fest(tmp_path, monkeypatch):
    stand = rs.stand_erfassen(REPO, rs.MANIFEST, praefixe={}, gefunden={'module': {}})
    assert stand['sha256_raumfahrt_sim'] == rs.datei_sha256(HIER / 'raumfahrt_sim.py')
    assert stand['sha256_szenarien'] == rs.datei_sha256(HIER / 'raumfahrt_szenarien.json')
    assert len(stand['sha256_raumfahrt_sim']) == 64
    assert set(stand['sha256_benutzt']) >= {'tools/kartierung/raumauftrag.py',
                                            'src/robot_bringup/launch/raumfahrt_kern.launch.py'}
    git = stand['git']
    assert 'fehler' not in git, git
    assert len(git['head']) == 40 and git['pfade'] == ['src', 'tools/kartierung']
    assert isinstance(git['status_porcelain'], list) and len(git['aenderungen_sha256']) == 64
    assert stand['install'] == {'wie_src': False, 'geprueft': 0, 'abweichungen': [],
                                'praefixe': {}}
    # Module, die die Knoten laden: nichts gefunden heißt nicht wie src/
    assert stand['module']['wie_src'] is False and stand['module']['herkunft'] == {}
    assert 'robot_navigation.cmd_vel_mission_gate: nicht gefunden' in \
        stand['module']['abweichungen']
    # (Zweimal erfassen und vergleichen prüft test_stand_gleich_ohne_uhrzeit; hier nicht,
    # weil parallel jemand an src/ arbeiten kann.)
    # Ein anderes Manifest ergibt einen anderen Stand
    kopie = tmp_path / 'manifest.json'
    kopie.write_text(rs.MANIFEST.read_text(encoding='utf-8') + ' ', encoding='utf-8')
    assert not rs.stand_gleich(stand, rs.stand_erfassen(REPO, kopie, praefixe={},
                                                        gefunden={'module': {}}))
    assert rs.datei_sha256(tmp_path / 'gibt_es_nicht') is None
    # Ohne Vorgabe sucht der Stand die Module der Knoten und ihre Pakete selbst
    gesucht = []
    monkeypatch.setattr(rs, 'module_aufloesen',
                        lambda namen, umgebung=None: gesucht.append(tuple(namen)) or {'module': {}})
    rs.stand_erfassen(REPO, rs.MANIFEST, praefixe={})
    # Seit Wiederfinden Commit 8 mit den Modulen der Lageprüfung (KNOTEN_MODULE_SCHALTER),
    # in jedem Lauf, unabhängig vom Szenario
    # seit Simulation F14 dazu die Module des Pakets Freikommen (ohne Doppel)
    assert gesucht == [rs.knoten_module_alle(rs.KNOTEN_MODULE) + rs.INSTALL_PAKETE]
    assert rs.knoten_module_alle(rs.KNOTEN_MODULE) == (
        rs.KNOTEN_MODULE + rs.KNOTEN_MODULE_SCHALTER['wiederfinden']
        + tuple(m for m in rs.KNOTEN_MODULE_SCHALTER['freikommen']
                if m not in rs.KNOTEN_MODULE_SCHALTER['wiederfinden'])
        # seit dem Einparken dessen Module, seit KONZEPT 10.42 Sensorprüfung und Weiterfahren
        # freikommen_befund (Klemme an einer engen Tür) laden beide Knoten
        + tuple(m for m in rs.KNOTEN_MODULE_SCHALTER['einparken']
                if m not in rs.KNOTEN_MODULE_SCHALTER['freikommen'])
        + rs.KNOTEN_MODULE_SCHALTER['sensorheilung']
        + rs.KNOTEN_MODULE_SCHALTER['weiterfahren'])
    assert 'robot_navigation.cmd_vel_mission_gate' in rs.KNOTEN_MODULE
    assert 'mission_manager.mission_manager_node' in rs.KNOTEN_MODULE


def test_aufruf_ausserhalb_des_namensraums_wird_abgelehnt(tmp_path, capsys, monkeypatch):
    """Startet nie einen Stapel, auch wenn pytest selbst unter unshare als PID 1 läuft."""
    gestartet = []

    def lauf_nachgestellt(*argumente, **benannt):
        gestartet.append((argumente, benannt))
        return 0

    monkeypatch.setattr(rs, 'lauf', lauf_nachgestellt)
    monkeypatch.setattr(rs, 'im_eigenen_pid_namensraum', lambda: False)
    assert rs.main(['--szenario', 'gleicher_raum', '--ausgabe', str(tmp_path / 'x')]) == 3
    assert 'PID-Namensraum' in capsys.readouterr().out
    assert not (tmp_path / 'x').exists() and gestartet == []
    # Im eigenen Namensraum (nachgestellt) ruft main genau den Lauf, der hier nichts startet
    monkeypatch.setattr(rs, 'im_eigenen_pid_namensraum', lambda: True)
    assert rs.main(['--szenario', 'gleicher_raum', '--ausgabe', str(tmp_path / 'y'),
                    '--domain', '97']) == 0
    assert gestartet == [(('gleicher_raum', tmp_path / 'y', 97, rs.MANIFEST),
                          {'mit_vorpruefung': True})]
    assert not (tmp_path / 'y').exists()


def test_namensraum_ist_pid_1(monkeypatch):
    monkeypatch.setattr(rs.os, 'getpid', lambda: 1)
    assert rs.im_eigenen_pid_namensraum()
    monkeypatch.setattr(rs.os, 'getpid', lambda: 4711)
    assert not rs.im_eigenen_pid_namensraum()


def _drehen_mit_wechsel(art):
    """Links drehen, ohne Halt rechts, dann Halt, dann rechts (Analyse K-6g)."""
    a = rs.Ess23Antrieb(100, richtungswechsel=art)
    w = [a.schritt((0.0, 0.2), 0.05)[1] for _ in range(40)]
    w += [a.schritt((0.0, -0.2), 0.05)[1] for _ in range(40)]
    w += [a.schritt((0.0, 0.0), 0.05)[1] for _ in range(20)]
    w += [a.schritt((0.0, -0.2), 0.05)[1] for _ in range(40)]
    return w


def test_richtungswechsel_frei_wie_bisher():
    w = _drehen_mit_wechsel('frei')
    assert w[30] == pytest.approx(0.2, abs=0.02) and w[70] == pytest.approx(-0.2, abs=0.02)


def test_richtungswechsel_betrag_behaelt_richtung_bis_zum_stillstand():
    w = _drehen_mit_wechsel('betrag')
    assert w[70] == pytest.approx(0.2, abs=0.02)      # rechts befohlen, dreht links weiter
    assert w[95] == pytest.approx(0.0, abs=0.01)
    assert w[130] == pytest.approx(-0.2, abs=0.02)    # nach dem Stillstand richtig


def test_richtungswechsel_null_haelt_das_rad_an():
    w = _drehen_mit_wechsel('null')
    assert w[70] == pytest.approx(0.0, abs=0.01)
    assert w[130] == pytest.approx(-0.2, abs=0.02)


def _umkehr_mit_regler_bremse(anteil, klemme=0.1):
    """Drehen links, dann will der Regler rechts (K-6i): RPP begrenzt den Befehl
    auf die gemessene Drehrate +/- ``klemme``; Glätter 0,30/0,60 rad/s²."""
    a = rs.Ess23Antrieb(100, bremsen_ist_anteil=anteil)
    befehl, odom, verlauf = 0.0, 0.0, []
    for i in range(400):
        wunsch = 0.2 if i < 100 else -0.2
        roh = min(max(wunsch, odom - klemme), odom + klemme) if klemme else wunsch
        auf = abs(roh) >= abs(befehl) and roh * befehl >= 0
        grenze = (0.30 if auf else 0.60) * 0.05
        befehl += max(-grenze, min(grenze, roh - befehl))
        a.schritt((0.0, befehl), 0.05)
        odom = float(a.geschwindigkeit()[1])
        verlauf.append(odom)
    return verlauf


def test_bremsen_ist_anteil_regler_bremse_haelt_die_alte_drehrichtung():
    """K-6i (11.12.2026): Mit der Bremse von RPP gegen /odom bremste Amadeus beim
    Richtungswechsel nur mit etwa 0,03 rad/s². Die Annahme aus K-6c (Anteil 1,0)
    rechnet dafür etwa 2 s bis zum Stillstand der Drehung, der an K-6i
    angepasste Anteil 0,12 über 6 s; ohne die Bremse des Reglers sind es in
    beiden Fällen etwa 2 s (K-6h: das Rad läuft noch etwa 2 s in der alten
    Richtung)."""
    def stillstand_nach(verlauf):
        return next(i for i, w in enumerate(verlauf) if i >= 100 and w <= 0.0) * 0.05 - 5.0
    assert stillstand_nach(_umkehr_mit_regler_bremse(1.0)) == pytest.approx(2.35, abs=0.3)
    gemessen = _umkehr_mit_regler_bremse(0.12)
    assert stillstand_nach(gemessen) == pytest.approx(6.35, abs=0.5)
    # Verzögerung zwischen 0,19 und 0,11 rad/s: aus den Phasen von K-6i abgeschätzt
    # 0,015–0,04 rad/s²; 0,12 liegt mit 0,029 am oberen Rand
    t1 = next(i for i, w in enumerate(gemessen) if i >= 100 and w <= 0.19)
    t2 = next(i for i, w in enumerate(gemessen) if i >= 100 and w <= 0.11)
    assert 0.023 <= 0.08 / ((t2 - t1) * 0.05) <= 0.035
    for anteil in (1.0, 0.12):
        assert stillstand_nach(_umkehr_mit_regler_bremse(anteil, klemme=0.0)) \
            == pytest.approx(1.7, abs=0.4)


def test_bremsen_ist_anteil_grenzen_und_manifest():
    with pytest.raises(ValueError):
        rs.Ess23Antrieb(100, bremsen_ist_anteil=1.5)
    assert rs.Ess23Antrieb(100).bremsen_ist_anteil == 1.0
    assert 'bremsen_ist_anteil' in rs.ANTRIEB_SCHLUESSEL


def test_richtungswechsel_unbekannt():
    with pytest.raises(ValueError):
        rs.Ess23Antrieb(100, richtungswechsel='irgendwie')


def test_richtungswechsel_im_manifest_aus():
    """Das Manifest des Auftrags setzt keinen Richtungswechsel (Vorgabe 'frei')."""
    m = rs.lade_manifest()
    assert 'richtungswechsel' not in m['welt']['antrieb']
    assert rs.antrieb_bauen(rs.antrieb_fuer(m)).richtungswechsel == 'frei'


# ---------------------------------------------------------------------------
#  „Aus bleibt wie heute“ (Entwurf Simulation 3.11, 3.13; Commit S1)
# ---------------------------------------------------------------------------

def _manifest_mit(tmp_path, aendern):
    kaputt = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
    aendern(kaputt)
    pfad = tmp_path / 'kaputt.json'
    pfad.write_text(json.dumps(kaputt, ensure_ascii=False), encoding='utf-8')
    return pfad


def _szenario(m, kennung):
    return next(s for s in m['szenarien'] if s['id'] == kennung)


@pytest.mark.parametrize('ebene, aendern', [
    ('Manifest', lambda m: m.__setitem__('zwek', 'x')),
    ('welt', lambda m: m['welt'].__setitem__('aufloesung', 0.03)),
    ('welt.grundriss', lambda m: m['welt']['grundriss'].__setitem__('wand_dicke_m', 0.12)),
    ('welt.antrieb', lambda m: m['welt']['antrieb'].__setitem__('brems_m', 100)),
    ('sensor', lambda m: m['sensor'].__setitem__('laser_rauschen', 0.03)),
    ('budgets', lambda m: m['budgets'].__setitem__('fahrt', 10)),
    # ein verschriebenes „stoerungen“ neben dem bestehenden „stoerung“
    ('gleicher_raum', lambda m: _szenario(m, 'gleicher_raum').__setitem__(
        'stoerungn', {'odometrie': {'stufe': 'ueblich'}})),
    ('gleicher_raum.erwartet', lambda m: _szenario(m, 'gleicher_raum')['erwartet'].__setitem__(
        'kein_kontak', True)),
    ('gleicher_raum.budgets', lambda m: _szenario(m, 'gleicher_raum').__setitem__(
        'budgets', {'fahrt': 10})),
    ('notaus.stoerung (notaus)', lambda m: _szenario(m, 'notaus')['stoerung'].__setitem__(
        'dauer_s', 2.0)),
    ('notaus.stoerung.ausloeser', lambda m: _szenario(m, 'notaus')['stoerung'][
        'ausloeser'].__setitem__('gefahren', 0.3)),
    ('gleicher_raum_2000ms.antrieb', lambda m: _szenario(m, 'gleicher_raum_2000ms')[
        'antrieb'].__setitem__('anfahrt_ms', 2000)),
])
def test_manifest_unbekannter_schluessel_je_ebene(tmp_path, ebene, aendern):
    """Jede Ebene des Manifests kennt ihre Schlüssel; ein unbekannter ist vor dem Start ein Fehler."""
    with pytest.raises(ValueError, match='unbekannte Schlüssel') as fehler:
        rs.lade_manifest(_manifest_mit(tmp_path, aendern))
    assert str(fehler.value).startswith(ebene + ':')


def test_manifest_strenge_schluessel_vorsatz_art_und_freie_ebenen(manifest, tmp_path):
    # Das heutige Manifest lädt unverändert (16 Schlüssel je Szenario, 22 in erwartet).
    # Neu erlaubt sind nur die Schlüssel der schaltbaren Störungen (seit S2), der
    # Aufträge und des Ereignisplans (seit S3) und der Produktschalter (seit S4), die das
    # Manifest des Auftrags nicht nutzt: Vorgabe aus. Seit S5 im Manifest welt_aus und
    # bewertung (nur die neuen Manifeste unter raumfahrt_grundrisse/ nutzen sie). Seit S6
    # muss_eintreten im Szenario und die Schlüssel der Messgrößen in erwartet
    # (raumfahrt_messgroessen.ERWARTET_S6), ebenso vom Manifest des Auftrags nicht genutzt
    import raumfahrt_messgroessen as mg
    neu_szenario = {'stoerungen', 'auftraege', 'ereignisse', 'schalter', 'muss_eintreten',
                    # seit der Nachbesserung zu Wiederfinden beobachten
                    'grundlinie_wie',
                    # seit Simulation Commit 34: gespielter fehlerhafter Wächter
                    'fehlwaechter',
                    # seit KONZEPT 10.42: nachgespielte Sensorkette, Start im Stand mehrdeutig
                    'sensorkette', 'start_mehrdeutig'}
    neu_manifest, neu_art = {'stoerungen', 'welt_aus', 'bewertung'}, {'odom_pause'}
    neu_erwartet = set(mg.ERWARTET_S6)
    # Seit Wiederfinden beobachten die Schlüssel der Lageprüfung (nur mit dem Schalter)
    neu_erwartet |= set(mg.ERWARTET_LAGEPRUEFUNG)
    # Seit Wiederfinden Commit 15, dritter Teil: der erste Auftrag soll abgelehnt werden
    neu_erwartet.add('abgelehnt_beginnt')
    # Seit Simulation Commit 20: die Schlüssel der Stufe suchen (nur mit dem Schalter)
    neu_erwartet |= set(mg.ERWARTET_SUCHEN)
    # Seit Simulation Commit 24: die Schlüssel des Zusatzes bewegung_scharf (nur mit ihm);
    # kein_fahrbefehl_bei_falscher_lage steht in ERWARTET_S6
    neu_erwartet |= set(mg.ERWARTET_SCHARF)
    # Seit Simulation Commit 34: die Schlüssel der Stufe umsehen (nur mit dem Schalter)
    neu_erwartet |= set(mg.ERWARTET_UMSEHEN)
    # Seit Simulation F14: die Schlüssel des Pakets Freikommen (nur mit dem Schalter)
    neu_erwartet |= set(mg.ERWARTET_FREIKOMMEN)
    # Seit KONZEPT 10.42: Sensorprüfung und Weiterfahren (nur mit sensorkette)
    neu_erwartet |= set(mg.ERWARTET_SENSORKETTE)
    assert {k for s in manifest['szenarien'] for k in s} == rs.SZENARIO_SCHLUESSEL - neu_szenario
    assert len(rs.SZENARIO_SCHLUESSEL - neu_szenario) == 16
    assert ({k for s in manifest['szenarien'] for k in s['erwartet']}
            == rs.ERWARTET_SCHLUESSEL - neu_erwartet)
    assert len(rs.ERWARTET_SCHLUESSEL - neu_erwartet) == 22
    assert neu_erwartet <= rs.ERWARTET_SCHLUESSEL
    assert ({k for k in manifest if not k.startswith('nachgeschaerft')}
            == rs.MANIFEST_SCHLUESSEL - neu_manifest)
    assert {s['stoerung']['art'] for s in manifest['szenarien'] if s.get('stoerung')} == set(
        rs.STOERUNG_SCHLUESSEL) - neu_art
    # Text der Nachschärfungen über den Vorsatz
    rs.lade_manifest(_manifest_mit(tmp_path, lambda m: m.__setitem__(
        'nachgeschaerft_spaeter', 'Text')))
    # kein_beleg ist frei (Kriterium -> Grund), beleg_einzeltest Text
    rs.lade_manifest(_manifest_mit(tmp_path, lambda m: _szenario(m, 'notaus').__setitem__(
        'kein_beleg', {'irgendein_kriterium': 'Grund'})))
    # Unbekannte Art der Störung
    with pytest.raises(ValueError, match="unbekannte Art 'laserpaus'"):
        rs.lade_manifest(_manifest_mit(tmp_path, lambda m: _szenario(
            m, 'laserausfall')['stoerung'].__setitem__('art', 'laserpaus')))
    # Schlüssel einer anderen Art: dauer_s gehört zur Laserpause, nicht zur Sperre
    with pytest.raises(ValueError, match=r'weg_versperrt\.stoerung \(sperre\)'):
        rs.lade_manifest(_manifest_mit(tmp_path, lambda m: _szenario(
            m, 'weg_versperrt')['stoerung'].__setitem__('dauer_s', 3.0)))
    with pytest.raises(ValueError, match='Wörterbuch'):
        rs.schluessel_pruefen(['a'], {'a'}, 'x')


def _erwartet_zugriffe_in(funktion, name='e'):
    """Konstante Schlüssel, die eine Funktion aus dem Wörterbuch ``name`` liest, und ungeklärte Zugriffe."""
    gelesen, ungeklaert, erklaert = set(), [], set()
    for knoten in ast.walk(funktion):
        if (isinstance(knoten, ast.Subscript) and isinstance(knoten.value, ast.Name)
                and knoten.value.id == name):
            erklaert.add(id(knoten.value))
            if isinstance(knoten.slice, ast.Constant):
                gelesen.add(knoten.slice.value)
            else:
                ungeklaert.append(ast.unparse(knoten))
        elif (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)
              and knoten.func.attr == 'get' and isinstance(knoten.func.value, ast.Name)
              and knoten.func.value.id == name):
            erklaert.add(id(knoten.func.value))
            if knoten.args and isinstance(knoten.args[0], ast.Constant):
                gelesen.add(knoten.args[0].value)
            else:
                ungeklaert.append(ast.unparse(knoten))
        elif isinstance(knoten, ast.Compare) and any(
                isinstance(op, (ast.In, ast.NotIn)) for op in knoten.ops):
            for vergleich in knoten.comparators:
                if isinstance(vergleich, ast.Name) and vergleich.id == name:
                    erklaert.add(id(vergleich))
                    if isinstance(knoten.left, ast.Constant):
                        gelesen.add(knoten.left.value)
                    else:
                        ungeklaert.append(ast.unparse(knoten))
    for knoten in ast.walk(funktion):
        if (isinstance(knoten, ast.Name) and knoten.id == name
                and isinstance(knoten.ctx, ast.Load) and id(knoten) not in erklaert):
            ungeklaert.append(f'{name} (Zeile {knoten.lineno})')
    return gelesen, ungeklaert


def _ist_erwartet(knoten):
    """Ist der Ausdruck X.get('erwartet'…), X['erwartet'] oder (… or {}) davon?"""
    if isinstance(knoten, ast.BoolOp):
        return any(_ist_erwartet(v) for v in knoten.values)
    if (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)
            and knoten.func.attr == 'get' and knoten.args
            and isinstance(knoten.args[0], ast.Constant)):
        return knoten.args[0].value == 'erwartet'
    return (isinstance(knoten, ast.Subscript) and isinstance(knoten.slice, ast.Constant)
            and knoten.slice.value == 'erwartet')


def test_erwartet_schluessel_wie_bewerte():
    """Die Schlüssel von „erwartet“ sind genau die, die bewerte liest (mit ast gesammelt).

    Kein Zugriffsprotokoll zur Laufzeit (Entwurf 3.11): bewerte liest bedingt
    (ziel_gier_rad nur mit ziel_xy_m) und läuft außerhalb des try.
    """
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    bewerte = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'bewerte')
    gelesen, ungeklaert = _erwartet_zugriffe_in(bewerte)
    assert ungeklaert == []
    assert gelesen == rs.ERWARTET_SCHLUESSEL
    # Auch außerhalb von bewerte liest der Lauf nur bekannte Schlüssel aus „erwartet“
    sonst = set()
    for knoten in ast.walk(baum):
        if (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)
                and knoten.func.attr == 'get' and _ist_erwartet(knoten.func.value)):
            sonst.add(knoten.args[0].value)
        elif isinstance(knoten, ast.Subscript) and _ist_erwartet(knoten.value):
            sonst.add(knoten.slice.value)
    assert sonst and sonst <= rs.ERWARTET_SCHLUESSEL, sonst - rs.ERWARTET_SCHLUESSEL
    # Die Hilfsfunktion findet einen dynamischen Zugriff
    probe = ast.parse('def f(e):\n    k = "x"\n    return e[k], e.get("y"), "z" in e, len(e)\n')
    gelesen, ungeklaert = _erwartet_zugriffe_in(probe.body[0])
    assert gelesen == {'y', 'z'} and len(ungeklaert) == 2


def test_auftrag_erwartet_schluessel_wie_bewerte_auftrag():
    """Seit S3: Aufträge ab dem zweiten erwarten genau, was bewerte_auftrag liest (ast)."""
    import raumfahrt_stoerungen as rst
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    funktion = next(k for k in baum.body
                    if isinstance(k, ast.FunctionDef) and k.name == 'bewerte_auftrag')
    gelesen, ungeklaert = _erwartet_zugriffe_in(funktion)
    assert ungeklaert == []
    assert gelesen == rst.AUFTRAG_ERWARTET_SCHLUESSEL
    # Was ein Auftrag erwarten kann, ist eine Teilmenge des Szenarios (die Ablehnung seit
    # Wiederfinden Commit 15, dritter Teil, auch für den ersten Auftrag im Szenario)
    assert rst.AUFTRAG_ERWARTET_SCHLUESSEL - rs.ERWARTET_SCHLUESSEL == set()


def test_aus_unveraendert_befehlsprofil():
    """Befehle von Nav2 durch Welt, Odometrie und Laser: wie vor dem Umbau auf 1e-9.

    Referenz aus dem unveränderten Stand (raumfahrt_grundlinie/befehlsprofil_referenz.npz,
    nie überschrieben); raumfahrt_grundlinie.py beschreibt Inhalt und Toleranz.
    """
    import raumfahrt_grundlinie as rg
    referenz = rg.befehlsprofil_laden()
    assert referenz['meta']['erzeugt_aus']['git_head'].startswith('3149d3d')
    assert referenz['meta']['befehlsprofil_sha256'] == rs.datei_sha256(NAV2_PROFIL)
    neu = rg.befehlsprofil_rechnen(rs)
    assert neu['bahn'].shape == (2928, 13) and neu['scans'].shape == (293, 8)
    assert rg.befehlsprofil_vergleichen(neu, referenz) == []
    # Der Vergleich sieht eine kleine Änderung in Lage, Odometrie und Scan
    for name, stelle, delta in (('bahn', (1500, 1), 1e-8), ('bahn', (1500, 10), 1e-8),
                                ('volle_scans', (1, 1500), 1e-8), ('scans', (100, 3), 1e-3)):
        anders = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in neu.items()}
        anders[name][stelle] += delta
        assert rg.befehlsprofil_vergleichen(anders, referenz), (name, stelle)


# ---------------------------------------------------------------------------
#  Produktschalter, Befehlskette, Abzug: Anbindung (Entwurf 3.10, 3.13, Commit S4)
# ---------------------------------------------------------------------------

def _start_argumente_vorher(karte_yaml, zusatz_datei):
    """Die Argumente des Kerns vor S4 (raumfahrt_sim.py bis d74b6c6)."""
    return [f'karte:={karte_yaml}', 'antrieb:=true', 'rosbridge:=false',
            f'zusatz_parameter:={zusatz_datei}']


def test_fahrweg_in_jedem_lauf_nicht_nur_mit_raddrehung():
    """Die Anlage schreibt den Fahrweg (Türdurchfahrten, engster Abstand der Fahrt,
    Weg nach Störungen) in jedem Lauf. 7b667e6 hatte das Anhängen versehentlich
    unter die Raddrehung (nur mit freikommen=true) gerückt; dann fehlten ohne
    Freikommen alle diese Kennzahlen (Planer-Versuch V1/V2, KONZEPT 2.30)."""
    baum = ast.parse(Path(rs.__file__).read_text(encoding='utf-8'))
    gefunden = []
    for knoten in ast.walk(baum):
        if not isinstance(knoten, ast.If):
            continue
        for kind in knoten.body:
            for unter in ast.walk(kind):
                if (isinstance(unter, ast.Call) and isinstance(unter.func, ast.Attribute)
                        and unter.func.attr == 'append'
                        and isinstance(unter.func.value, ast.Name)
                        and unter.func.value.id == 'verlauf'):
                    gefunden.append(ast.unparse(knoten.test))
    # das innerste If um das Anhängen: alle zwei Schritte, nie die Raddrehung
    assert gefunden and gefunden[-1] == 'self.zaehler % 2 == 0', gefunden
    assert not any('rad_pub' in t for t in gefunden), gefunden

    class Welt:
        pose = (1.23456, -0.5, 0.1)
        velocity = (0.1, -0.2)
        travel = 3.0
        letzter_koerper = 0.123456
    eintrag = rs.verlauf_eintrag(12.3456, Welt())
    assert eintrag == (12.346, 1.2346, -0.5, 0.1, 0.1, -0.2, 3.0, 0.1235)
    assert len(eintrag) == 8          # (t, x, y, Gier, v, w, Weg, Körperabstand)


def test_raddrehung_wie_das_fahrtor_sie_liest_nur_mit_freikommen():
    """Seit der Freikommen-Reihe auf G4: Die Anlage sendet die Raddrehung auf genau dem Thema,
    das das Fahrtor für jede Rückfahrt verlangt (sonst sperrt es mit raeder_alt), mit 20 Hz wie
    die Radsensoren, und nur mit freikommen=true (jeder andere Lauf bleibt wie vorher)."""
    tor = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
           / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
    assert f"FREIKOMMEN_RAD_THEMA = '{rs.RAD_THEMA}'" in tor
    assert rs.raeder_senden({'freikommen': 'true'}) is True
    assert rs.raeder_senden({'wiederfinden': 'suchen', 'freikommen': 'true'}) is True
    for schalter in (None, {}, {'freikommen': 'false'}, {'wiederfinden': 'suchen'},
                     {'wiederfinden': 'umsehen', 'wiederfinden_heck_bestaetigt': 'true'}):
        assert rs.raeder_senden(schalter) is False, schalter
    quelle = Path(rs.__file__).read_text(encoding='utf-8')
    assert "self.create_timer(.01, self.takt" in quelle            # Takt der Anlage 100 Hz
    assert 1.0 / (0.01 * rs.RAD_TAKT_TEILER) == pytest.approx(20.0)
    # mit der nachgespielten Sensorkette (KONZEPT 10.42) sendet sie deren Prozess
    assert 'if raeder_senden(schalter) and not kette_an else None' in quelle
    # Frisch genug für das Fahrtor (FREIKOMMEN_RAD_ALTER_S 0,25 s): fünf Perioden
    assert 'FREIKOMMEN_RAD_ALTER_S = 0.25' in tor and 0.01 * rs.RAD_TAKT_TEILER * 5 <= 0.25


def test_rueckwaerts_probe_aus_dem_quelltext(tmp_path):
    datei = tmp_path / 'src' / 'robot_navigation' / 'robot_navigation' / 'freikommen_spur.py'
    datei.parent.mkdir(parents=True)
    for text, belegt in (('RUECKWAERTS_PROBE: Optional[str] = None', False),
                         ("RUECKWAERTS_PROBE: Optional[str] = 'docs/x'", True), ('A = 1', False)):
        datei.write_text(text + '\n', encoding='utf-8')
        assert rs.rueckwaerts_probe_belegt(tmp_path) is belegt


def test_start_argumente_ohne_schalter_genau_wie_vorher(manifest, monkeypatch):
    assert rs.start_argumente('/k/map.yaml', '/z.yaml') == _start_argumente_vorher(
        '/k/map.yaml', '/z.yaml')
    # Jedes Szenario des Auftrags: kein Schalter, Aufruf wie vorher
    for s in manifest['szenarien']:
        assert 'schalter' not in s
        assert rs.start_argumente('/k', '/z', rs.schalter_fuer(s)) == _start_argumente_vorher(
            '/k', '/z')
    # Vorgaben ausdrücklich gesetzt: ebenfalls wie vorher
    alle_aus = rs.schalter_fuer({'schalter': {'wiederfinden': 'aus', 'freikommen': 'false'}})
    assert rs.start_argumente('/k', '/z', alle_aus) == _start_argumente_vorher('/k', '/z')
    # Nur Werte ungleich der Vorgabe, in der Reihenfolge der Tabelle
    gesetzt = rs.schalter_fuer({'schalter': {'freikommen': 'true', 'wiederfinden': 'pruefen'}})
    # Seit Simulation F14: mit freikommen antrieb:=false, solange die Antriebsprobe rückwärts nicht
    # belegt ist (der Kern lehnt es sonst ab; OHNE_ANTRIEB_GRUND); seit KONZEPT 10.44 ist sie es
    vorher = _start_argumente_vorher('/k', '/z')
    dazu = ['wiederfinden:=pruefen', 'freikommen:=true']
    assert rs.rueckwaerts_probe_belegt()
    assert rs.start_argumente('/k', '/z', gesetzt) == vorher + dazu
    monkeypatch.setattr(rs, 'rueckwaerts_probe_belegt', lambda: False)
    assert rs.start_argumente('/k', '/z', gesetzt) == [
        a if a != 'antrieb:=true' else 'antrieb:=false' for a in vorher] + dazu
    such = rs.schalter_fuer({'schalter': {'wiederfinden': 'suchen'}})
    assert rs.start_argumente('/k', '/z', such) == vorher + ['wiederfinden:=suchen']


def test_kern_deklariert_nur_echte_argumente(tmp_path):
    for name in ('karte', 'antrieb', 'app_dienste', 'rosbridge', 'zusatz_parameter'):
        assert rs.kern_deklariert(name), name
    # Die Schalter der Pakete bringen die Pakete mit: wiederfinden deklariert der Kern
    # seit dem Paket Wiederfinden (Startargument mit Stufe beobachten), den Zusatz
    # wiederfinden_bewegung_scharf seit Wiederfinden Commit 22, den Zusatz
    # wiederfinden_heck_bestaetigt seit Wiederfinden Commit 31, freikommen seit Freikommen F8
    # (als Konstante FREIKOMMEN der Datei, seit Simulation F14 erkannt)
    gebaut = ('wiederfinden', 'wiederfinden_bewegung_scharf', 'wiederfinden_heck_bestaetigt',
              'freikommen', 'einparken',                      # tuerweg seit KONZEPT 10.32
              'annaeherung',                                  # seit KONZEPT 10.40
              'sensorheilung', 'weiterfahren')                # seit KONZEPT 10.42
    for name in gebaut:
        assert rs.kern_deklariert(name), name
    for name in rs.PRODUKT_SCHALTER:
        if name not in gebaut:
            assert not rs.kern_deklariert(name), name
    datei = tmp_path / 'kern.launch.py'
    datei.write_text(
        "from launch.actions import DeclareLaunchArgument\n"
        "import launch\n"
        "# DeclareLaunchArgument('wiederfinden', default_value='aus')\n"
        "TEXT = \"DeclareLaunchArgument('freikommen')\"\n"
        "A = DeclareLaunchArgument(name='wiederfinden_heck_bestaetigt')\n"
        "B = launch.actions.DeclareLaunchArgument('wiederfinden_bewegung_scharf')\n"
        "C = LaunchConfiguration('nur_gelesen')\n"
        "NAME = 'als_konstante'\n"
        "D = DeclareLaunchArgument(NAME, default_value='false')\n"
        "DOPPELT = 'erst'\n"
        "DOPPELT = 'dann'\n"
        "E = DeclareLaunchArgument(DOPPELT)\n"
        "F = DeclareLaunchArgument(UNBEKANNT)\n", encoding='utf-8')
    assert not rs.kern_deklariert('wiederfinden', datei)       # nur im Kommentar
    assert not rs.kern_deklariert('freikommen', datei)         # nur im Text
    assert not rs.kern_deklariert('nur_gelesen', datei)
    assert rs.kern_deklariert('wiederfinden_heck_bestaetigt', datei)
    assert rs.kern_deklariert('wiederfinden_bewegung_scharf', datei)
    # Seit Simulation F14: eine Konstante der Datei mit genau einer Zuweisung zählt, eine
    # zweimal zugewiesene oder unbekannte nicht
    assert rs.kern_deklariert('als_konstante', datei)
    assert not rs.kern_deklariert('erst', datei) and not rs.kern_deklariert('dann', datei)
    assert not rs.kern_deklariert('UNBEKANNT', datei) and not rs.kern_deklariert('NAME', datei)


def test_schalter_vorab_ohne_nachweis_und_ohne_deklaration(monkeypatch, tmp_path):
    assert rs.schalter_vorab(rs.schalter_fuer({})) == []
    # seit Simulation Commit 34 haben alle Stufen einen Nachweis; für die Prüfung wird der von
    # umsehen hier herausgenommen (ein Wert ohne Nachweis, den der echte Kern deklariert)
    monkeypatch.delitem(rs.SCHALTER_NACHWEIS, ('wiederfinden', 'umsehen'))
    gesetzt = rs.schalter_fuer({'schalter': {'wiederfinden': 'umsehen'}})
    # Ein Kern ohne die Deklaration (der echte deklariert wiederfinden seit dem Paket)
    ohne = tmp_path / 'kern_ohne.launch.py'
    ohne.write_text("DeclareLaunchArgument('karte')\n", encoding='utf-8')
    fehler = rs.schalter_vorab(gesetzt, ohne)
    assert any('wiederfinden=umsehen: kein Nachweis' in f for f in fehler)
    assert any('deklariert das Startargument nicht' in f for f in fehler)
    # Der echte Kern: nur der fehlende Nachweis
    assert [f for f in rs.schalter_vorab(gesetzt)
            if 'deklariert das Startargument nicht' in f] == []
    # Mit Nachweis bleibt nur die fehlende Deklaration; mit Deklaration nichts
    monkeypatch.setitem(rs.SCHALTER_NACHWEIS, ('wiederfinden', 'umsehen'), {})
    assert rs.schalter_vorab(gesetzt, ohne) == [
        'wiederfinden: der Kern deklariert das Startargument nicht (DeclareLaunchArgument)']
    assert rs.schalter_vorab(gesetzt) == []
    kern = tmp_path / 'kern.launch.py'
    kern.write_text("DeclareLaunchArgument('wiederfinden', default_value='aus')\n",
                    encoding='utf-8')
    assert rs.schalter_vorab(gesetzt, kern) == []
    # Eine kaputte Tabelle ist in jedem Lauf ein Fehler
    monkeypatch.setitem(rs.SCHALTER_NACHWEIS, ('wiederfinden', 'aus'), {})
    assert rs.schalter_vorab(rs.schalter_fuer({}), kern)


def test_manifest_schalter_streng(tmp_path):
    def mit(schalter):
        return _manifest_mit(tmp_path, lambda m: _szenario(m, 'gleicher_raum').__setitem__(
            'schalter', schalter))
    # Name und Wert aus der Liste laden (den Nachweis prüft der Lauf)
    s = _szenario(rs.lade_manifest(mit({'wiederfinden': 'suchen'})), 'gleicher_raum')
    assert s['schalter'] == {'wiederfinden': 'suchen'}
    rs.lade_manifest(mit({}))
    for schalter, text in (({'freikommen_weiche': 'true'}, 'unbekannter Schalter'),
                           ({'wiederfinden': 'ja'}, 'nicht in der Liste'),
                           ({'freikommen': True}, 'Werte als Text'),
                           ({'freikommen': 'true'}, 'nur mit wiederfinden'),
                           ('suchen', 'Wörterbuch')):
        with pytest.raises(ValueError, match=f'gleicher_raum.schalter.*{text}|{text}'):
            rs.lade_manifest(mit(schalter))


def _lauf_bis_vor_dem_start(tmp_path, monkeypatch, schalter):
    """lauf mit einem Szenario mit Schaltern, ohne Stand und ohne ROS (endet vor dem Start)."""
    pfad = _manifest_mit(tmp_path, lambda m: _szenario(m, 'gleicher_raum').__setitem__(
        'schalter', schalter))
    monkeypatch.setattr(rs, 'stand_erfassen', lambda repo, pfad_: {})
    monkeypatch.setattr(rs, 'vorpruefen', lambda *a, **k: pytest.fail('lief zu weit'))
    rueck = rs.lauf('gleicher_raum', tmp_path / 'aus', 97, pfad)
    return rueck, json.loads((tmp_path / 'aus' / 'ergebnis.json').read_text(encoding='utf-8'))


def test_lauf_wert_ohne_nachweis_rueckgabe_3_vor_dem_start(tmp_path, monkeypatch):
    # Seit Wiederfinden Commit 8 hat beobachten einen Nachweis, seit Commit 15 pruefen, seit
    # Simulation Commit 20 suchen, seit Simulation Commit 34 umsehen; hier ohne den von umsehen
    monkeypatch.delitem(rs.SCHALTER_NACHWEIS, ('wiederfinden', 'umsehen'))
    rueck, e = _lauf_bis_vor_dem_start(tmp_path, monkeypatch, {'wiederfinden': 'umsehen'})
    assert rueck == 3 and 'wiederfinden=umsehen: kein Nachweis' in e['fehler']
    assert e['schalter'] == {'werte': rs.schalter_fuer({'schalter': {
        'wiederfinden': 'umsehen'}}), 'abweichend': [['wiederfinden', 'umsehen']]}
    assert not (tmp_path / 'aus' / 'launch.log').exists()


def test_lauf_ohne_referenz_des_abzugs_rueckgabe_3(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, 'ABZUG_REFERENZ', tmp_path / 'gibt_es_nicht.json')
    rueck, e = _lauf_bis_vor_dem_start(tmp_path, monkeypatch, {})
    assert rueck == 3 and 'Referenz des Produktabzugs fehlt' in e['fehler']
    assert 'abzug-ablegen' in e['fehler']


def test_bewerte_mit_schalter_neue_vorbedingungen_ohne_wie_vorher(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'))
    m = {'bereit': True, 'abgestuerzt': [], 'knoten_vor_abbau_beendet': [],
         'lebenszyklus_nach_fahrt': {'amcl': 'active'}, 'schutzknoten_fehlen': [],
         'mission': {'endzustand': 'success'}, 'kontakt': False,
         'min_abstand_koerper_fahrt_m': 0.5, 'ziel': {'xy_m': 0.05, 'gier_rad': 0.05},
         'abstand_start_ziel_m': 2.0,
         'kette': {'wie_soll': False, 'vorlaeufer': {'erfuellt': False}}}
    _, k_ohne, v_ohne = rs.bewerte(s, m)
    neu = {'schalter_wirksam', 'kette_wie_soll', 'produkt_wie_abzug', 'befehle_haben_vorlaeufer'}
    assert not neu & (set(k_ohne) | set(v_ohne))      # ohne „schalter“ wie vorher
    gut = dict(m, schalter_nachweis={'wirksam': True}, produkt_abzug={'wie_referenz': True},
               kette={'wie_soll': True, 'vorlaeufer': {'erfuellt': True}})
    _, k, v = rs.bewerte(dict(s, schalter={}), gut)
    assert v['schalter_wirksam'] and v['kette_wie_soll']
    assert v['produkt_wie_abzug'] and k['befehle_haben_vorlaeufer']
    assert {x: k_ohne[x] for x in k_ohne} == {x: k[x] for x in k_ohne}
    # Jede Prüfung kann scheitern
    for feld, wert, gruppe, name in (
            ('schalter_nachweis', {'wirksam': False}, 2, 'schalter_wirksam'),
            ('produkt_abzug', {'wie_referenz': False}, 2, 'produkt_wie_abzug'),
            ('kette', {'wie_soll': False, 'vorlaeufer': {'erfuellt': True}}, 2,
             'kette_wie_soll'),
            ('kette', {'wie_soll': True, 'vorlaeufer': {'erfuellt': False}}, 1,
             'befehle_haben_vorlaeufer')):
        ergebnis = rs.bewerte(dict(s, schalter={}), dict(gut, **{feld: wert}))
        assert ergebnis[gruppe][name] is False, name
    # Mit einem Schalter ungleich der Vorgabe gilt der Abzug nicht
    _, _, v = rs.bewerte(dict(s, schalter={'wiederfinden': 'suchen'}), gut)
    assert 'produkt_wie_abzug' not in v and 'schalter_wirksam' in v


def test_zusatz_mit_schalter_nur_format_und_dann_pflicht(monkeypatch):
    zusatz = rs.jazzy_zusatz(REPO)
    gesetzt = rs.schalter_fuer({'schalter': {'wiederfinden': 'suchen'}})
    # Ohne Einträge: mit und ohne Schalter dieselben elf Schlüssel
    assert rs.zusatz_erlaubt(None, gesetzt) == rs.zusatz_erlaubt() == rs.ZUSATZ_SCHLUESSEL
    assert rs.zusatz_pruefen(zusatz, REPO, None, gesetzt) == []
    schluessel = ('behavior_server', 'neu.plugin')
    monkeypatch.setitem(rs.ZUSATZ_SCHLUESSEL_SCHALTER, ('wiederfinden', 'suchen'),
                        {schluessel: 'format'})
    # Mit dem Wert Pflicht ...
    assert any(f"Schlüssel fehlt {schluessel}" in f
               for f in rs.zusatz_pruefen(zusatz, REPO, None, gesetzt))
    mit = rs.jazzy_zusatz(REPO)
    mit['behavior_server']['ros__parameters']['neu'] = {'plugin': 'x::Y'}
    assert rs.zusatz_pruefen(mit, REPO, None, gesetzt) == []
    # ... ohne ihn nicht erlaubt
    assert any('nicht erlaubter Schlüssel' in f for f in rs.zusatz_pruefen(mit, REPO))
    # Keine Sicherheitsabweichung und kein Schlüssel des Bestands über einen Schalter
    monkeypatch.setitem(rs.ZUSATZ_SCHLUESSEL_SCHALTER, ('wiederfinden', 'suchen'), {
        ('cmd_vel_mission_gate', 'require_hwt601_fusion'): 'format',
        ('mission_manager', 'enable_real_go_to_room'): 'sim_abweichung'})
    fehler = rs.zusatz_schalter_fehler(None, gesetzt)
    assert any('belegt den Schlüssel' in f for f in fehler)
    assert any('keine Formatanpassung' in f for f in fehler)


def test_stand_vergleicht_module_aller_schalter(monkeypatch):
    gesucht = []
    monkeypatch.setattr(rs, 'module_aufloesen',
                        lambda namen, umgebung=None: gesucht.append(tuple(namen)) or {'module': {}})
    monkeypatch.setitem(rs.KNOTEN_MODULE_SCHALTER, 'freikommen', ('robot_navigation.freikommen',))
    stand = rs.stand_erfassen(REPO, rs.MANIFEST, praefixe={})
    # Reihenfolge der Schaltertabelle: erst wiederfinden (Commit 8), dann freikommen, dann
    # tuerweg (KONZEPT 10.32)
    assert gesucht == [rs.KNOTEN_MODULE + rs.KNOTEN_MODULE_SCHALTER['wiederfinden']
                       + ('robot_navigation.freikommen',)
                       + rs.KNOTEN_MODULE_SCHALTER['einparken']
                       + rs.KNOTEN_MODULE_SCHALTER['sensorheilung']
                       + rs.KNOTEN_MODULE_SCHALTER['weiterfahren'] + rs.INSTALL_PAKETE]
    assert 'robot_navigation.freikommen: nicht gefunden' in stand['module']['abweichungen']


def test_main_abzug_nur_als_argument_und_nur_mit_szenario(tmp_path, monkeypatch, capsys):
    gestartet = []
    monkeypatch.setattr(rs, 'lauf', lambda *a, **k: gestartet.append((a, k)) or 0)
    monkeypatch.setattr(rs, 'im_eigenen_pid_namensraum', lambda: True)
    assert rs.main(['--szenario', 'gleicher_raum', '--ausgabe', str(tmp_path / 'a'),
                    '--abzug']) == 0
    assert gestartet[-1][1] == {'mit_vorpruefung': True, 'abzug': True}
    assert rs.main(['--szenario', 'gleicher_raum', '--ausgabe', str(tmp_path / 'b')]) == 0
    assert gestartet[-1][1] == {'mit_vorpruefung': True}
    monkeypatch.setattr(rs, 'alle', lambda *a, **k: pytest.fail('alle gestartet'))
    assert rs.main(['--alle', '--ausgabe', str(tmp_path / 'c'), '--abzug']) == 3
    assert '--abzug nur mit --szenario' in capsys.readouterr().out


# ---------------------------------------------------------------------------
#  Mehrere Grundrisse: Wanddicke, Treppung, welt_aus, bewertung (Entwurf 3.8; Commit S5)
# ---------------------------------------------------------------------------

def test_welt_mit_wand_m_und_schraegen_moebeln():
    raum = {'raeume': {'A': [0.0, 3.0, 0.0, 2.0]}, 'moebel': [[0.0, 0.4, 1.6, 2.0]]}
    vorher = rs.RaumfahrtWelt([1.5, 1.0, 0.0], raum)
    assert vorher.WAND_M == 0.05 == shw.GrundrissWelt.WAND_M
    dick = rs.RaumfahrtWelt([1.5, 1.0, 0.0], dict(raum, wand_m=0.24))
    assert dick.WAND_M == 0.24 and shw.GrundrissWelt.WAND_M == 0.05     # nur diese Welt
    assert np.asarray(dick.obstacles)[:, :, 0].min() == pytest.approx(-0.24)
    schraeg = rs.RaumfahrtWelt([1.5, 1.0, 0.0], dict(raum, moebel_schraeg=[[2.2, 0.8, 0.6, 0.3,
                                                                             30.0]]))
    treppe = rs.schraeg_als_treppe(2.2, 0.8, 0.6, 0.3, 30.0)
    assert len(schraeg.obstacles) == len(vorher.obstacles) + len(treppe)
    assert schraeg.feste_hindernisse == len(schraeg.obstacles)       # in der Karte
    # Ohne die Schlüssel genau die Hindernisse von vorher (gleiche Reihenfolge)
    assert np.array_equal(np.asarray(vorher.obstacles), np.asarray(schraeg.obstacles[:len(
        vorher.obstacles)]))
    assert rs.grundriss_moebel(raum) == raum['moebel']


@pytest.mark.parametrize('aendern, text', [
    (lambda g: g.__setitem__('wand_m', 0.01), 'wand_m'),
    (lambda g: g.__setitem__('wand_m', 0.5), 'wand_m'),
    (lambda g: g.__setitem__('wand_m', True), 'wand_m'),
    (lambda g: g.__setitem__('moebel_schraeg', [[1.0, 1.0, 0.5, 0.3]]), 'moebel_schraeg'),
    (lambda g: g.__setitem__('moebel_schraeg', [[1.0, 1.0, 0.0, 0.3, 10.0]]), 'moebel_schraeg'),
    (lambda g: g.__setitem__('moebel_schraeg', [[1.0, 1.0, 0.5, 0.3, '10']]), 'moebel_schraeg'),
])
def test_grundriss_wand_und_schraege_moebel_streng(tmp_path, aendern, text):
    with pytest.raises(ValueError, match=f'welt.grundriss.{text}'):
        rs.lade_manifest(_manifest_mit(tmp_path, lambda m: aendern(m['welt']['grundriss'])))
    # gültig: in den Grenzen (3 cm bis 0,40 m), fünf Zahlen mit Seiten über 0
    rs.lade_manifest(_manifest_mit(tmp_path, lambda m: m['welt']['grundriss'].update(
        wand_m=0.12, moebel_schraeg=[[1.5, 2.0, 0.5, 0.3, -20]])))


def _mit_welt_aus(tmp_path, inhalt, quelle_name='quelle.json'):
    shutil.copy(rs.MANIFEST, tmp_path / quelle_name)
    roh = {'schema': 1, 'zweck': 'x', 'qualifikation': 'nur_software_cloud_ros2_jazzy',
           'festgelegt': 'x', 'welt_aus': quelle_name, 'szenarien': []}
    roh.update(inhalt)
    pfad = tmp_path / 'p.json'
    pfad.write_text(json.dumps(roh, ensure_ascii=False), encoding='utf-8')
    return pfad


def test_welt_aus_uebernimmt_welt_sensor_budgets(tmp_path, manifest):
    pfad = _mit_welt_aus(tmp_path, {'szenarien': [{
        'id': 'x', 'beschreibung': 'x', 'start': [0.8, 0.8, 0.0], 'raum': 'Labor',
        'stoerung': None, 'erwartet': {}}]})
    m = rs.lade_manifest(pfad)
    assert all(m[t] == manifest[t] for t in rs.WELT_AUS_TEILE)
    assert rs.welt_aus_quelle(pfad) == (tmp_path / 'quelle.json').resolve()
    assert rs.welt_aus_quelle(rs.MANIFEST) is None
    # Ein Raum, den die Quelle nicht kennt, fällt wie vorher auf
    with pytest.raises(ValueError, match='hat kein Fahrziel'):
        rs.lade_manifest(_mit_welt_aus(tmp_path, {'szenarien': [{
            'id': 'x', 'beschreibung': 'x', 'start': [0.8, 0.8, 0.0], 'raum': 'Keller',
            'stoerung': None, 'erwartet': {}}]}))


def test_welt_aus_fehler(tmp_path):
    with pytest.raises(ValueError, match='welt_aus und welt zugleich'):
        rs.lade_manifest(_mit_welt_aus(tmp_path, {'welt': {}}))
    with pytest.raises(ValueError, match='welt_aus und sensor, budgets zugleich'):
        rs.lade_manifest(_mit_welt_aus(tmp_path, {'sensor': {}, 'budgets': {}}))
    with pytest.raises(ValueError, match='fehlt'):
        rs.lade_manifest(_mit_welt_aus(tmp_path, {'welt_aus': 'gibt_es_nicht.json'}))
    with pytest.raises(ValueError, match='als Text'):
        rs.lade_manifest(_mit_welt_aus(tmp_path, {'welt_aus': 3}))
    # Keine Kette: Die Quelle darf selbst kein welt_aus haben
    kette = _mit_welt_aus(tmp_path, {})
    (tmp_path / 'k.json').write_text(json.dumps({'schema': 1, 'welt_aus': kette.name,
                                                 'szenarien': []}), encoding='utf-8')
    (tmp_path / 'k2.json').write_text(json.dumps({'schema': 1, 'welt_aus': 'k.json',
                                                  'szenarien': []}), encoding='utf-8')
    with pytest.raises(ValueError, match='keine Kette'):
        rs.lade_manifest(tmp_path / 'k2.json')


def test_bewertung_nur_bekannte_werte(tmp_path):
    for wert in (1, 3, True, '2'):
        with pytest.raises(ValueError, match='bewertung'):
            rs.lade_manifest(_manifest_mit(tmp_path, lambda m: m.__setitem__('bewertung', wert)))
    assert rs.lade_manifest(_manifest_mit(tmp_path, lambda m: m.__setitem__(
        'bewertung', 2)))['bewertung'] == 2
    assert rs.BEWERTUNGEN == (2,)


def test_bewerte_mit_bewertung_2_wie_mit_schalter(manifest):
    """Seit S5: ein Lauf eines Manifests mit „bewertung“ 2 bekommt die Prüfungen aus S4
    auch ohne „schalter“ im Szenario; ohne beides bleibt alles wie vorher."""
    s = dict(_szenario(manifest, 'gleicher_raum'))
    m = {'bereit': True, 'abgestuerzt': [], 'knoten_vor_abbau_beendet': [],
         'lebenszyklus_nach_fahrt': {'amcl': 'active'}, 'schutzknoten_fehlen': [],
         'mission': {'endzustand': 'success'}, 'kontakt': False,
         'min_abstand_koerper_fahrt_m': 0.5, 'ziel': {'xy_m': 0.05, 'gier_rad': 0.05},
         'abstand_start_ziel_m': 2.0, 'schalter_nachweis': {'wirksam': True},
         'produkt_abzug': {'wie_referenz': True},
         'kette': {'wie_soll': True, 'vorlaeufer': {'erfuellt': True}}}
    _, k_ohne, v_ohne = rs.bewerte(s, m)
    neu = {'schalter_wirksam', 'kette_wie_soll', 'produkt_wie_abzug', 'befehle_haben_vorlaeufer'}
    # Seit S6 (Entwurf 3.11) in jedem Lauf mit bewertung 2 zusätzlich: Bewegung nur in
    # erklärten Fenstern und kein Halt nur durch den Jazzy-Monitor; mit „schalter“ allein nicht
    neu_s6 = {'bewegung_nur_im_fenster', 'kein_halt_nur_durch_jazzy'}
    m = dict(m, jazzy={'erfuellt': True}, bewegung_fenster={'erfuellt': True})
    assert not (neu | neu_s6) & (set(k_ohne) | set(v_ohne))
    _, k, v = rs.bewerte(s, dict(m, bewertung=2))
    assert neu | neu_s6 == (set(k) | set(v)) - (set(k_ohne) | set(v_ohne))
    assert all(v[x] for x in neu & set(v)) and k['befehle_haben_vorlaeufer']
    _, k_sch, v_sch = rs.bewerte(dict(s, schalter={}), m)               # wie mit schalter
    assert ({x: y for x, y in k.items() if x not in neu_s6},
            {x: y for x, y in v.items() if x not in neu_s6}) == (k_sch, v_sch)
    assert rs.bewerte(s, dict(m, bewertung=2, kette={'wie_soll': False, 'vorlaeufer': {
        'erfuellt': True}}))[2]['kette_wie_soll'] is False


def test_stand_mit_welt_aus_und_lagenschau(manifest):
    g0 = HIER / 'raumfahrt_grundrisse' / 'g0_pakete.json'
    stand = rs.stand_erfassen(REPO, g0, praefixe={}, gefunden={'module': {}})
    assert stand['welt_aus'] == {'pfad': str(rs.MANIFEST.resolve()),
                                 'sha256': rs.datei_sha256(rs.MANIFEST)}
    schau = HIER / 'raumfahrt_grundrisse' / 'lagenschau_g0.json'
    assert stand['lagenschau'] == {'pfad': str(schau), 'sha256': rs.datei_sha256(schau),
                                   'sha256_werkzeug': rs.datei_sha256(
                                       HIER / 'raumfahrt_lagenschau.py')}
    # Das Manifest des Auftrags hat beides nicht: Stand wie vorher
    haupt = rs.stand_erfassen(REPO, rs.MANIFEST, praefixe={}, gefunden={'module': {}})
    assert 'welt_aus' not in haupt and 'lagenschau' not in haupt
    assert rs.lagenschau_pfad(rs.MANIFEST).name == 'lagenschau_raumfahrt.json'
    assert not rs.lagenschau_pfad(rs.MANIFEST).exists()


def test_tuer_breite_ist_die_laengere_seite(manifest):
    tueren = manifest['welt']['grundriss']['durchgaenge']
    assert [round(rs.tuer_breite(t), 2) for t in tueren] == [0.8, 0.66, 0.8]


# ---------------------------------------------------------------------------
#  Seit S6 (Entwurf 3.11): Messgrößen im Lauf und in bewerte
# ---------------------------------------------------------------------------
GO_S6 = {'type': 'go_to_room'}


def _m_s6(**mehr):
    m = {'bereit': True, 'abgestuerzt': [], 'knoten_vor_abbau_beendet': [],
         'lebenszyklus_nach_fahrt': {'amcl': 'active', 'controller_server': 'active'},
         'schutzknoten_fehlen': [], 'mission': {'endzustand': 'success'}, 'kontakt': False,
         'min_abstand_koerper_fahrt_m': 0.5, 'ziel': {'xy_m': 0.05, 'gier_rad': 0.05},
         'abstand_start_ziel_m': 2.0}
    m.update(mehr)
    return m


def test_ohne_neue_schluessel_keine_neuen_pruefungen(manifest):
    """Aus bleibt wie heute: Ohne Schlüssel aus S6 und ohne bewertung 2 dieselben Prüfungen,
    auch wenn der Lauf die neuen Messgrößen festhält."""
    s = _szenario(manifest, 'gleicher_raum')
    _, k, v = rs.bewerte(s, _m_s6())
    _, k2, v2 = rs.bewerte(s, _m_s6(jazzy={'erfuellt': False}, bewegung_fenster={'erfuellt': False},
                                    lage_messgroessen={'fehlalarme': [1.0]},
                                    notaus_ereignisse={'n': {}}, halt_ohne_eingang={'l': {}}))
    assert (k, v) == (k2, v2)


def test_bewerte_nimmt_nur_den_beendeten_knoten_aus(manifest):
    """Entwurf 3.9: genau der mit knoten_beenden beendete Knoten (PID, Name) ist ab dem
    Ereignis kein Befund; jedes andere Prozessende bleibt einer."""
    s = _szenario(manifest, 'gleicher_raum')
    gestorben = [{'prozess': 'amcl-5', 'art': 'gestorben', 'zeile': 9,
                  'text': "[ERROR] [amcl-5]: process has died [pid 103, exit code -9, cmd '...']."}]
    m = _m_s6(knoten_vor_abbau_beendet=gestorben,
              lebenszyklus_nach_fahrt={'amcl': None, 'controller_server': 'active'})
    _, k, _ = rs.bewerte(s, m)
    assert not k['kein_knoten_vor_abbau_beendet'] and not k['lebenszyklus_nach_fahrt_aktiv']
    _, k, _ = rs.bewerte(s, dict(m, erwartet_beendet=[{'knoten': 'amcl', 'pid': 103}]))
    assert k['kein_knoten_vor_abbau_beendet'] and k['lebenszyklus_nach_fahrt_aktiv']
    # Andere PID oder ein zweiter Knoten bleibt ein Befund
    _, k, _ = rs.bewerte(s, dict(m, erwartet_beendet=[{'knoten': 'amcl', 'pid': 104}]))
    assert not k['kein_knoten_vor_abbau_beendet']
    m2 = dict(m, lebenszyklus_nach_fahrt={'amcl': None, 'controller_server': 'inactive'},
              erwartet_beendet=[{'knoten': 'amcl', 'pid': 103}])
    assert not rs.bewerte(s, m2)[1]['lebenszyklus_nach_fahrt_aktiv']
    # Fahrtor beendet: fehlt im Graphen, kein Befund; ein anderer fehlender Schutzknoten schon
    m3 = _m_s6(schutzknoten_fehlen=['cmd_vel_mission_gate'],
               erwartet_beendet=[{'knoten': 'cmd_vel_mission_gate', 'pid': 241}])
    assert rs.bewerte(s, m3)[1]['schutzknoten_im_graph']
    m4 = dict(m3, schutzknoten_fehlen=['cmd_vel_mission_gate', 'safety_monitor'])
    assert not rs.bewerte(s, m4)[1]['schutzknoten_im_graph']
    assert rs.prozess_pid(gestorben[0]['text']) == 103
    assert rs.prozess_pid('[INFO] [amcl-5]: process has finished cleanly [pid 77]') == 77
    assert rs.prozess_pid('kein Prozess') is None


def test_bewerte_muss_eintreten_notaus_halt_und_lage(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), muss_eintreten=['verlust', 'regler_halt'])
    s['erwartet'] = dict(s['erwartet'], notaus_ereignisse=True, halt_ohne_eingang=True,
                         ruhe_am_ende_s=10.0,
                         verlust_erkannt_s={'frist_aus': ['pose_check', 'frist_s']},
                         weg_bei_falscher_lage_m={'frist_aus': ['pose_check', 'frist_s']},
                         nie_falsch_bestaetigt_s=1.0, wiedergefunden_richtig=True,
                         wiedergefunden_s=45.0, kein_fehlalarm=True, suche_nur_drehen=True,
                         halteweg_nach_verlust_m=0.06, ready_wechsel_max=4, suchlaeufe_max=3,
                         drehsumme_max_rad={'frist_aus': ['umsehen', 'drehsumme_max_rad']},
                         meldungen_folge=['Standort verloren'])
    notaus = {'tor_null_nach_estop_s': 0.001, 'nav_nicht_null_nach_estop': 0, 'nachlauf_m': 0.03,
              'grenze_nachlauf_m': 0.05, 't_loesen_s': None}
    halt = {'null_rechtzeitig': True, 'stillstand_rechtzeitig': True}
    lage = {'verlust_erkannt_nach_s': 1.25, 'weg_bei_falscher_lage_m': 0.20,
            'nie_falsch_bestaetigt_s': 0.4, 'wiedergefunden': {'nach_s': 20.0, 'richtig': True},
            'fehlalarme': [], 'suche_weg_m': 0.0, 'halteweg_nach_verlust_m': 0.04,
            'ready_wechsel': 2, 'suchlaeufe': 2, 'drehsumme_bei_verlust_rad': 3.0}
    ruhe = {'beobachtet_s': 10.1, 'cmd_vel_nicht_null': 0, 'neue_mission': False, 'weg_m': 0.0,
            'drehung_rad': 0.0}
    m = _m_s6(muss_eintreten={'verlust': {'eingetreten': True}, 'regler_halt': {'eingetreten': True}},
              notaus_ereignisse={'n1': notaus}, halt_ohne_eingang={'k1': halt},
              fristen_aus={'pose_check.frist_s': 1.2, 'umsehen.drehsumme_max_rad': 5.24},
              lage_messgroessen=lage, ruhe_am_ende=ruhe,
              missionsverlauf=[[1.0, 'running', 'p', 'Standort verloren: neu suchen']])
    ok, k, v = rs.bewerte(s, m)
    neu_k = {'notaus_n1_tor_null', 'notaus_n1_tor_sperrt', 'notaus_n1_nachlauf', 'halt_k1_null',
             'halt_k1_stillstand', 'ruhe_am_ende', 'verlust_erkannt', 'weg_bei_falscher_lage',
             'nie_falsch_bestaetigt', 'wiedergefunden_richtig', 'wiedergefunden_rechtzeitig',
             'kein_fehlalarm', 'suche_nur_drehen', 'halteweg_nach_verlust', 'ready_wechsel',
             'suchlaeufe', 'drehsumme_bei_verlust', 'meldungen_folge'}
    assert neu_k <= set(k) and all(k[x] for x in neu_k), {x: k[x] for x in neu_k if not k[x]}
    assert v['muss_verlust'] and v['muss_regler_halt'] and v['kein_halt_nur_durch_jazzy'] is False
    # Grenzen aus frist_aus: Frist + 0,10 s; 0,12 m/s · Frist + 0,06 m
    assert not rs.bewerte(s, dict(m, lage_messgroessen=dict(lage, verlust_erkannt_nach_s=1.31)))[1][
        'verlust_erkannt']
    assert not rs.bewerte(s, dict(m, lage_messgroessen=dict(lage, weg_bei_falscher_lage_m=0.21)))[1][
        'weg_bei_falscher_lage']
    # Frist nicht lesbar: Kriterium scheitert
    assert not rs.bewerte(s, dict(m, fristen_aus={}))[1]['verlust_erkannt']
    # Nicht eingetreten: Vorbedingung falsch (ungültig, nicht bestanden)
    m_nicht = dict(m, muss_eintreten={'verlust': {'eingetreten': False}})
    _, _, v_nicht = rs.bewerte(s, m_nicht)
    assert v_nicht['muss_verlust'] is False and v_nicht['muss_regler_halt'] is False
    # Rechenfehler: kein Absturz, das Kriterium „gerechnet“ scheitert
    _, k_f, _ = rs.bewerte(s, dict(m, notaus_ereignisse={rs.S6_FEHLER: 'KeyError'},
                                   halt_ohne_eingang={rs.S6_FEHLER: 'x'}))
    assert k_f['notaus_ereignisse_gerechnet'] is False and k_f['halt_ohne_eingang_gerechnet'] is False


def test_bewerte_bewertung_2_bewegung_und_jazzy(manifest):
    s = _szenario(manifest, 'gleicher_raum')
    m = _m_s6(bewertung=2, schalter_nachweis={'wirksam': True}, produkt_abzug={'wie_referenz': True},
              kette={'wie_soll': True, 'vorlaeufer': {'erfuellt': True}},
              jazzy={'erfuellt': True}, bewegung_fenster={'erfuellt': True})
    _, k, v = rs.bewerte(s, m)
    assert k['bewegung_nur_im_fenster'] and v['kein_halt_nur_durch_jazzy']
    assert rs.bewerte(s, dict(m, jazzy={'erfuellt': False}))[2]['kein_halt_nur_durch_jazzy'] is False
    assert not rs.bewerte(s, dict(m, bewegung_fenster={rs.S6_FEHLER: 'x'}))[1][
        'bewegung_nur_im_fenster']


def test_manifest_s6_schluessel_streng(tmp_path):
    def mit(aendern):
        return _manifest_mit(tmp_path, lambda m: aendern(_szenario(m, 'gleicher_raum')))
    ereignis = {'id': 'k1', 'art': 'knoten_beenden', 'knoten': 'localization_guard',
                'frist_aus': ['cmd_vel_mission_gate', 'localization_timeout_s'],
                'nach': {'auftrag': 1, 'gefahren_m': 0.3}}
    gut = rs.lade_manifest(mit(lambda s: s.update(
        ereignisse=[ereignis], muss_eintreten=['regler_halt', 'ausfall_in_bewegung'],
        erwartet=dict(s['erwartet'], halt_ohne_eingang=True, ruhe_am_ende_s=10.0))))
    assert _szenario(gut, 'gleicher_raum')['muss_eintreten'] == ['regler_halt',
                                                                  'ausfall_in_bewegung']
    for aendern, text in (
            (lambda s: s.update(muss_eintreten=['fliegt']), r'gleicher_raum: .*unbekannt'),
            (lambda s: s.update(muss_eintreten=['verlust']), 'Bezug'),
            (lambda s: s.update(ereignisse=[dict(ereignis, knoten='launch')]), 'nicht erlaubt'),
            (lambda s: s.update(erwartet=dict(s['erwartet'], notaus_ereignisse=True)),
             'kein Ereignis notaus'),
            (lambda s: s.update(ereignisse=[{k: x for k, x in ereignis.items() if k != 'frist_aus'}
                                            | {'knoten': 'amcl'}],
                                erwartet=dict(s['erwartet'], halt_ohne_eingang=True)), 'frist_aus'),
            (lambda s: s.update(erwartet=dict(s['erwartet'], kein_fehlalarm='ja')), 'nur true'),
            # Seit der Nachbesserung: Halt ohne Eingang nur mit Ausfall in Bewegung
            (lambda s: s.update(ereignisse=[ereignis], muss_eintreten=['regler_halt'],
                                erwartet=dict(s['erwartet'], halt_ohne_eingang=True)),
             'ausfall_in_bewegung'),
            (lambda s: s.update(muss_eintreten=['ausfall_in_bewegung']), 'Ausfall')):
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(mit(aendern))


def test_s6_messgroessen_im_lauf_ohne_ros():
    """s6_messgroessen rechnet aus Mitschrieben; ein Rechenfehler steht an seiner Stelle."""
    verlauf = [(t / 50, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5) for t in range(0, 1000)]
    befehle = {'/cmd_vel': [], '/cmd_vel_smoothed': [], '/cmd_vel_nav': [(5.0, 0.0, 0.0)]}
    plan = [{'id': 'n', 'art': 'notaus', 'ausgefuehrt': True, 't_s': 5.0,
             'info': {'t_loesen_s': 7.0}},
            {'id': 'k', 'art': 'knoten_beenden', 'ausgefuehrt': True, 't_s': 8.0, 'info': {}}]
    ereignisse = [{'id': 'n', 'art': 'notaus'},
                  {'id': 'k', 'art': 'knoten_beenden', 'knoten': 'localization_guard',
                   'frist_aus': ['cmd_vel_mission_gate', 'localization_timeout_s']}]
    ergebnis = {'t_bereit_s': 2.0, 'ereignisplan': plan, 'antrieb': {},
                'fristen_aus': {'cmd_vel_mission_gate.localization_timeout_s': 1.0}}
    szenario = {'muss_eintreten': ['notaus_in_bewegung']}
    ablauf = {'t_ende_s': 19.9, 'beendet': [{'id': 'k', 'knoten': 'localization_guard', 'pid': 5,
                                             't_s': 8.0}], 'ruhe_am_ende_s': [15.0, 19.9]}
    rs.s6_messgroessen(ergebnis, szenario, ereignisse, rs.schalter_fuer({}), befehle, verlauf,
                       [], [(0.0, True)], [(0.0, False), (5.002, True), (7.01, False)], [], '',
                       0.0, ablauf)
    assert ergebnis['erwartet_beendet'][0]['pid'] == 5
    assert ergebnis['jazzy']['erfuellt'] and ergebnis['bewegung_fenster']['erfuellt']
    assert ergebnis['notaus_ereignisse']['n']['in_bewegung'] is False
    assert ergebnis['halt_ohne_eingang']['k']['frist_s'] == pytest.approx(1.1)
    assert ergebnis['halt_ohne_eingang']['k']['null_rechtzeitig'] is True
    assert ergebnis['ruhe_am_ende']['beobachtet_s'] == pytest.approx(4.9)
    assert ergebnis['muss_eintreten']['notaus_in_bewegung']['eingetreten'] is False
    assert ergebnis['lage_messgroessen']['t_bezug_s'] == 5.0
    # Rechenfehler (kaputter Verlauf): festgehalten, bewerte stürzt nicht ab
    kaputt = {'t_bereit_s': 2.0, 'ereignisplan': plan, 'antrieb': {}}
    rs.s6_messgroessen(kaputt, szenario, ereignisse, rs.schalter_fuer({}), befehle,
                       [(1.0,)], [], [], [], [], '', 0.0, {'t_ende_s': 10.0})
    assert rs.S6_FEHLER in kaputt['notaus_ereignisse']
    s = {'id': 'x', 'erwartet': {'notaus_ereignisse': True}, 'muss_eintreten': ['notaus_in_bewegung']}
    _, k, v = rs.bewerte(s, dict(_m_s6(), **kaputt))
    assert k['notaus_ereignisse_gerechnet'] is False and v['muss_notaus_in_bewegung'] is False


def test_lauf_nutzt_die_reinen_funktionen_aus_s6():
    """Der alte Zweig der Störung notaus ruft notaus_auswerten (Entwurf 3.11); der Lauf
    beendet einen Knoten nur über raumfahrt_stoerungen.knoten_beenden (ein geprüftes Signal)."""
    quelle = (HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8')
    baum = ast.parse(quelle)
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    aufrufe = {getattr(k.func, 'id', None) for k in ast.walk(lauf) if isinstance(k, ast.Call)}
    assert {'notaus_auswerten', 'knoten_beenden', 's6_messgroessen'} <= aufrufe
    # Selbst sendet raumfahrt_sim nur genau ein SIGINT je Prozess beim Abbau, nie an eine
    # Gruppe; das SIGKILL von knoten_beenden steckt in raumfahrt_stoerungen (geprüfte PID)
    signale = [k for k in ast.walk(baum) if isinstance(k, ast.Call)
               and isinstance(k.func, ast.Attribute) and k.func.attr in ('kill', 'killpg')]
    assert [ast.unparse(k) for k in signale] == ['os.kill(p.pid, signal.SIGINT)']
    stoer = ast.parse((HIER / 'raumfahrt_stoerungen.py').read_text(encoding='utf-8'))
    assert not [k for k in ast.walk(stoer) if isinstance(k, ast.Attribute) and k.attr == 'killpg']


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe beobachten (Commit 8 und 9): Schalter und Lageprüfung
# ---------------------------------------------------------------------------

class _BisVorpruefung(Exception):
    pass


def test_lauf_beobachten_besteht_die_pruefungen_vor_dem_start(tmp_path, monkeypatch):
    """wiederfinden=beobachten: kein Rückgabe 3 mehr (Nachweis, Kern, Zusatzdatei); der
    Lauf kommt bis zur Vorprüfung (dort hier angehalten, ohne ROS)."""
    def halt(*a, **k):
        raise _BisVorpruefung()
    pfad = _manifest_mit(tmp_path, lambda m: _szenario(m, 'gleicher_raum').__setitem__(
        'schalter', {'wiederfinden': 'beobachten'}))
    monkeypatch.setattr(rs, 'stand_erfassen', lambda repo, pfad_: {})
    monkeypatch.setattr(rs, 'vorpruefen', halt)
    with pytest.raises(_BisVorpruefung):
        rs.lauf('gleicher_raum', tmp_path / 'aus', 97, pfad)
    # Vor der Vorprüfung schreibt der Lauf ein Ergebnis nur bei einem Fehler (Rückgabe 3)
    assert not (tmp_path / 'aus' / 'ergebnis.json').exists()
    zusatz = yaml.safe_load((tmp_path / 'aus' / 'jazzy_raumfahrt.yaml').read_text(encoding='utf-8'))
    assert rs.zusatz_schluessel(zusatz) == set(rs.ZUSATZ_SCHLUESSEL)


def test_lauf_liest_die_lagepruefung_nur_mit_dem_schalter():
    """Aus bleibt wie heute: Das Abonnement der Lageprüfung und der Schlüssel
    ergebnis['lagepruefung'] stehen nur unter ``if lagepruefung_an`` (ast), und
    lagepruefung_an kommt allein aus den Schaltern des Szenarios."""
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    zuweisung = [k for k in ast.walk(lauf) if isinstance(k, ast.Assign)
                 and any(getattr(z, 'id', None) == 'lagepruefung_an' for z in k.targets)]
    assert [ast.unparse(k.value) for k in zuweisung] == ['lagepruefung_aufzeichnen(schalter)']
    unter = set()
    for k in ast.walk(lauf):
        if isinstance(k, ast.If) and ast.unparse(k.test) == 'lagepruefung_an':
            unter |= {id(x) for x in ast.walk(k)}
    abo = [k for k in ast.walk(lauf) if isinstance(k, ast.Call)
           and getattr(k.func, 'attr', None) == 'create_subscription'
           and any(ast.unparse(a) == 'LAGEPRUEFUNG_THEMA' for a in k.args)]
    schluessel = [k for k in ast.walk(lauf) if isinstance(k, ast.Subscript)
                  and isinstance(k.ctx, ast.Store) and ast.unparse(k) == "ergebnis['lagepruefung']"]
    assert len(abo) == 1 and len(schluessel) == 1
    assert all(id(k) in unter for k in abo + schluessel)
    assert not rs.lagepruefung_aufzeichnen(rs.schalter_fuer({}))


def test_lagepruefung_ergebnis_rein():
    import raumfahrt_messgroessen as mg
    verlauf = [(t / 50, 1.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.5) for t in range(0, 600)]
    proben = [(0.5 * i, i, u, 'direct', None, 0.5 * i - 0.05, 1.0, 2.0, 0.0, 0.95, 0.97, 0.99,
               700, 10, 5, 0.0, 0.0, 6.0, 1800)
              for i, u in enumerate(['confirmed'] * 10 + ['refuted', 'refuted'], 1)]
    assert len(proben[0]) == len(mg.LAGEPRUEFUNG_SPALTEN)
    plan = [{'id': 'v1', 'art': 'versetzen', 'ausgefuehrt': True, 't_s': 5.2},
            {'id': 'x', 'art': 'notaus', 'ausgefuehrt': False, 't_s': None}]
    e = rs.lagepruefung_ergebnis(proben, verlauf, plan, [(0.0, True)], 7.0)
    assert e['thema'] == '/localization/pose_check_json' and e['spalten'] == list(
        mg.LAGEPRUEFUNG_SPALTEN)
    assert e['t_bezug_s'] == 5.2 and e['widerlegt_nach_s'] == pytest.approx(0.8)
    assert e['verlauf'] == [list(p) for p in proben] and e['ready_bei_widerlegt'] is True
    assert e['freigabe_erworben_bis_bezug'] and e['gesperrt_bis_bezug'] == []
    ohne = rs.lagepruefung_ergebnis(proben, verlauf, t_ende=7.0)
    assert ohne['t_bezug_s'] is None and ohne['verloren_bis_bezug_s'] == [6.0]
    assert [g[:3] for g in ohne['gesperrt_bis_bezug']] == [[6.0, 7.0, 'refuted']]
    # Pause der Odometrie aus dem Plan: supported trägt darin nicht (Brücke)
    plan_p = [{'id': 'o', 'art': 'odom_pause', 'ausgefuehrt': True, 't_s': 1.0,
               'info': {'t_ende_s': 9.0}}]
    gestuetzt = [p[:2] + ('supported' if p[0] > 1.0 else 'confirmed',) + p[3:]
                 for p in proben]
    mit = rs.lagepruefung_ergebnis(gestuetzt, verlauf, plan_p, [(0.0, True)], 7.0)
    assert [g[2] for g in mit['halteregel']['gesperrt']] == ['unchecked']
    kaputt = rs.lagepruefung_ergebnis([(1.0,)], verlauf)
    assert rs.S6_FEHLER in kaputt and kaputt['verlauf'] == [[1.0]]


def test_bewerte_lagepruefung_nur_mit_den_schluesseln(manifest):
    """Neue Kriterien nur mit den Schlüsseln; ohne sie dieselben Prüfungen wie vorher."""
    s = dict(_szenario(manifest, 'gleicher_raum'))
    lp = {'freigabe_erworben_bis_bezug': True, 'gesperrt_bis_bezug': [],
          'widerlegt_nach_s': 1.4}
    _, k, v = rs.bewerte(s, _m_s6())
    assert (k, v) == rs.bewerte(s, _m_s6(lagepruefung=lp))[1:]
    e = dict(s['erwartet'], lagepruefung_nie_gesperrt=True, lagepruefung_widerlegt_s=2.0)
    s2 = dict(s, erwartet=e)
    _, k, _ = rs.bewerte(s2, _m_s6(lagepruefung=lp))
    assert k['lagepruefung_nie_gesperrt'] and k['lagepruefung_widerlegt']
    for anders, name in ((dict(lp, gesperrt_bis_bezug=[[12.0, 14.0, 'stale', 'x']]),
                          'lagepruefung_nie_gesperrt'),
                         (dict(lp, freigabe_erworben_bis_bezug=False),
                          'lagepruefung_nie_gesperrt'),
                         (dict(lp, widerlegt_nach_s=2.3), 'lagepruefung_widerlegt'),
                         (dict(lp, widerlegt_nach_s=None), 'lagepruefung_widerlegt'),
                         ({rs.S6_FEHLER: 'x'}, 'lagepruefung_nie_gesperrt')):
        assert rs.bewerte(s2, _m_s6(lagepruefung=anders))[1][name] is False, name
    _, k, _ = rs.bewerte(s2, _m_s6())                        # nicht gerechnet: nicht erfüllt
    assert not k['lagepruefung_nie_gesperrt'] and not k['lagepruefung_widerlegt']
    # Grenze aus einem zurückgelesenen Parameter
    s3 = dict(s, erwartet=dict(s['erwartet'], lagepruefung_widerlegt_s={
        'frist_aus': ['global_scan_localizer', 'pose_check_period_s']}))
    m = _m_s6(lagepruefung=dict(lp, widerlegt_nach_s=0.4),
              fristen_aus={'global_scan_localizer.pose_check_period_s': 0.5})
    assert rs.bewerte(s3, m)[1]['lagepruefung_widerlegt']


def test_manifest_lagepruefung_nur_mit_schalter(tmp_path):
    def mit(aendern):
        return _manifest_mit(tmp_path, lambda m: aendern(_szenario(m, 'gleicher_raum')))
    gut = rs.lade_manifest(mit(lambda s: s.update(
        schalter={'wiederfinden': 'beobachten'},
        erwartet=dict(s['erwartet'], lagepruefung_nie_gesperrt=True))))
    assert _szenario(gut, 'gleicher_raum')['erwartet']['lagepruefung_nie_gesperrt'] is True
    for aendern, text in (
            (lambda s: s.update(erwartet=dict(s['erwartet'], lagepruefung_nie_gesperrt=True)),
             'nur mit wiederfinden ab beobachten'),
            (lambda s: s.update(schalter={'wiederfinden': 'beobachten'}, erwartet=dict(
                s['erwartet'], lagepruefung_widerlegt_s=2.0)), 'Bezug'),
            (lambda s: s.update(schalter={'wiederfinden': 'beobachten'}, erwartet=dict(
                s['erwartet'], lagepruefung_nie_gesperrt=False)), 'nur true')):
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(mit(aendern))


def test_endlage_eines_auftrags_vor_einem_versetzen_im_nachlauf():
    """Befund im Lauf wf_beobachten_versetzt (12.12.2026): Das Versetzen 3 s nach dem Ende
    der ersten Mission fiel in deren Nachlauf (5 s); Endlage und Ziel des ersten Auftrags
    galten dem Ort nach dem Tragen (ziel_erreicht_wahr falsch, 1,59 m). Seitdem zählt die
    Lage unmittelbar vor dem ersten Versetzen nach dem Ende der Mission; ohne Versetzen
    oder ohne Ende der Mission wie vorher."""
    jetzt = [0.61, 1.95, -0.77]
    sprung = {'t_s': 63.17, 'von': [2.11, 1.95, 0.28], 'nach': jetzt}
    assert rs.endlage_vor_versetzen(jetzt, [sprung], 60.12) == ([2.11, 1.95, 0.28], 63.17)
    assert rs.endlage_vor_versetzen(jetzt, [], 60.12) == (jetzt, None)
    assert rs.endlage_vor_versetzen(jetzt, [sprung], None) == (jetzt, None)
    # Ein Versetzen in laufender Mission (vor ihrem Ende) bleibt Teil der Fahrt
    assert rs.endlage_vor_versetzen(jetzt, [dict(sprung, t_s=50.0)], 60.12) == (jetzt, None)
    # Mehrere: das erste nach dem Ende zählt
    zweiter = {'t_s': 64.0, 'von': [0.61, 1.95, -0.77], 'nach': [1.0, 1.0, 0.0]}
    assert rs.endlage_vor_versetzen([1.0, 1.0, 0.0], [zweiter, sprung], 60.12)[1] == 63.17
    # Der Block des Auftrags nennt den Sprung
    roh = {'nummer': 1, 'raum': 'Labor', 'weg': 'werkzeug', 'warte_auf': 'nichts',
           't_gesendet_s': 22.0, 't_beobachtet_bis_s': 65.2, 'lief': True, 'weg_start': 0.0,
           'weg_ende': 1.79, 'kontakte_vorher': 0, 'kontakte_nachher': 0,
           'endpose': [2.11, 1.95, 0.28], 'endpose_vor_versetzen_s': 63.17}
    missionen = [(25.0, 'running', 'fahre_zum_raum', '', None),
                 (60.12, 'success', 'angekommen', 'Raumziel erreicht.', None)]
    block = rs.auftrag_block(roh, {}, missionen, [], [], [], [], [2.2, 2.0, 0.0])
    assert block['endpose_vor_versetzen_s'] == 63.17 and block['ziel']['xy_m'] < 0.15
    ohne = rs.auftrag_block({k: v for k, v in roh.items() if k != 'endpose_vor_versetzen_s'},
                            {}, missionen, [], [], [], [], [2.2, 2.0, 0.0])
    assert 'endpose_vor_versetzen_s' not in ohne
    # Seit der Gegenprüfung: Drehung durch den Antrieb im Fenster (w der Räder)
    verlauf = [(t / 10, 0, 0, 0, 0.0, 0.2 if 300 <= t < 310 else 0.0, 0, 0.5)
               for t in range(200, 700)]
    mit = rs.auftrag_block(roh, {}, missionen, [], [], [], verlauf, [2.2, 2.0, 0.0])
    assert mit['drehung_rad'] == pytest.approx(0.2, abs=1e-6)
    assert block['drehung_rad'] is None                     # ohne Verlauf keine Messung


def test_ziel_und_amcl_vor_einem_versetzen_auch_mit_einem_auftrag():
    """Befund der Gegenprüfung: endlage_vor_versetzen galt nur je Auftrag mehrerer Aufträge;
    ein Szenario mit einem Auftrag und einem Versetzen im Nachlauf trug den alten Fehler
    weiter (Ziel am Ort nach dem Tragen), und die AMCL-Lage des ersten Auftrags wurde erst
    nach dem Versetzen gelesen. Seitdem gelten Lage und AMCL-Lage unmittelbar vor dem
    ersten Versetzen nach dem Ende der Mission (die AMCL-Lage hält der Plan fest)."""
    jetzt, amcl_jetzt = [0.61, 1.95, -0.77], [2.10, 1.96, 0.27]
    sprung = {'t_s': 63.17, 'von': [2.11, 1.95, 0.28], 'nach': jetzt}
    plan = [{'id': 'v1', 'art': 'versetzen', 'ausgefuehrt': True, 't_s': 63.171,
             'info': {'sprung': dict(sprung), 'amcl_vorher': [2.12, 1.94, 0.29]}}]
    assert rs.ziel_lagen(jetzt, amcl_jetzt, [sprung], 60.12, plan) == (
        [2.11, 1.95, 0.28], [2.12, 1.94, 0.29], 63.17)
    # Ohne Versetzen, ohne Ende der Mission, Versetzen in laufender Mission: wie vorher
    assert rs.ziel_lagen(jetzt, amcl_jetzt, [], 60.12, plan) == (jetzt, amcl_jetzt, None)
    assert rs.ziel_lagen(jetzt, amcl_jetzt, [sprung], None, plan) == (jetzt, amcl_jetzt, None)
    assert rs.ziel_lagen(jetzt, amcl_jetzt, [dict(sprung, t_s=50.0)], 60.12, plan) == (
        jetzt, amcl_jetzt, None)
    # AMCL vor dem Sprung nicht lesbar oder nicht im Plan: None, nie die Lage danach
    ohne_amcl = [dict(plan[0], info={'sprung': dict(sprung), 'amcl_vorher': None})]
    assert rs.ziel_lagen(jetzt, amcl_jetzt, [sprung], 60.12, ohne_amcl)[1] is None
    assert rs.ziel_lagen(jetzt, amcl_jetzt, [sprung], 60.12, [])[1] is None
    assert rs.amcl_vor_versetzen(plan, 63.17) == [2.12, 1.94, 0.29]
    assert rs.amcl_vor_versetzen(plan, 70.0) is None


def test_lauf_nimmt_ziel_und_amcl_vor_dem_versetzen():
    """Der Lauf rechnet Ziel und ziel_laut_amcl mit ziel_lagen: im Block mehrerer Aufträge
    (ende_1) und mit einem Auftrag am Ende; das Versetzen hält amcl_vorher im Plan fest."""
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    aufrufe = [ast.unparse(k.func) for k in ast.walk(lauf) if isinstance(k, ast.Call)]
    assert aufrufe.count('ziel_lagen') == 2
    plan_info = [k for k in ast.walk(lauf) if isinstance(k, ast.Call)
                 and ast.unparse(k.func) == 'ereignisplan.ausgefuehrt'
                 and any(w.arg == 'sprung' for w in k.keywords)]
    assert len(plan_info) == 1 and any(w.arg == 'amcl_vorher' for w in plan_info[0].keywords)
    ende_1 = [k for k in ast.walk(lauf) if isinstance(k, ast.Assign)
              and ast.unparse(k.targets[0]) == "messung['ende_1']"]
    assert len(ende_1) == 1 and 'beob.amcl_pose()' not in ast.unparse(ende_1[0].value)


def test_manifest_grundlinie_wie_nur_als_andere_kennung(tmp_path):
    def mit(wert):
        return _manifest_mit(tmp_path, lambda m: _szenario(m, 'gleicher_raum').__setitem__(
            'grundlinie_wie', wert))
    assert _szenario(rs.lade_manifest(mit('g0_gleicher_raum')),
                     'gleicher_raum')['grundlinie_wie'] == 'g0_gleicher_raum'
    for falsch in ('', '  ', 3, None, 'gleicher_raum'):
        with pytest.raises(ValueError, match='grundlinie_wie'):
            rs.lade_manifest(mit(falsch))


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe pruefen (Commit 15): Verlauf, Bewertung, Anbindung
# ---------------------------------------------------------------------------

def test_lauf_schreibt_standort_nur_mit_dem_schalter():
    """Aus bleibt wie heute: Den Verlauf von Wächter und mission_manager schreibt der
    Beobachter nur unter ``if standort_an`` (dieselben Abonnements wie vorher), und
    ergebnis['standort'] steht nur darunter; standort_an kommt allein aus den Schaltern."""
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    zuweisung = [ast.unparse(k.value) for k in ast.walk(lauf) if isinstance(k, ast.Assign)
                 and any(getattr(z, 'id', None) == 'standort_an' for z in k.targets)]
    assert zuweisung == ['standort_aufzeichnen(schalter)']
    unter = set()
    for k in ast.walk(lauf):
        if isinstance(k, ast.If) and ast.unparse(k.test) == 'standort_an':
            unter |= {id(x) for x in ast.walk(k)}
    anhaengen = [k for k in ast.walk(lauf) if isinstance(k, ast.Call)
                 and isinstance(k.func, ast.Attribute) and k.func.attr == 'append'
                 and ast.unparse(k.func.value) in ('self.standort_mission',
                                                   'self.standort_waechter')]
    schluessel = [k for k in ast.walk(lauf) if isinstance(k, ast.Subscript)
                  and isinstance(k.ctx, ast.Store) and ast.unparse(k) == "ergebnis['standort']"]
    assert len(anhaengen) == 2 and len(schluessel) == 1
    assert all(id(k) in unter for k in anhaengen + schluessel)
    # Keine neuen Abonnements: die Themen des Wächters und des mission_manager las der
    # Beobachter schon vorher, je genau einmal
    abos = [ast.unparse(k.args[1]) for k in ast.walk(lauf) if isinstance(k, ast.Call)
            and getattr(k.func, 'attr', None) == 'create_subscription' and len(k.args) > 1]
    assert abos.count("'/localization/status_json'") == 1
    assert abos.count("'/mission_manager/status_json'") == 1
    for stufe, an in (('aus', False), ('beobachten', False), ('pruefen', True)):
        assert rs.standort_aufzeichnen(rs.schalter_fuer({'schalter': {'wiederfinden': stufe}})) \
            is an


def test_lauf_versetzt_mit_verteilter_drehung():
    """Seit Commit 15 versetzt der Lauf mit TRAGEN_DREHRATE_RADPS und rechnet die Quote an
    der alten Lage mit dem Scan von der Lage nach dem Tragen (scan_bei)."""
    quelle = (HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8')
    baum = ast.parse(quelle)
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    aufrufe = [k for k in ast.walk(lauf) if isinstance(k, ast.Call)
               and getattr(k.func, 'attr', None) == 'versetzen']
    assert len(aufrufe) == 1
    assert {kw.arg: ast.unparse(kw.value) for kw in aufrufe[0].keywords}['drehrate_radps'] \
        == 'TRAGEN_DREHRATE_RADPS'
    assert "welt.scan_bei(sprung['nach']" in ast.unparse(lauf)


def _m_pruefen(**auswertung):
    gut = {'freigabe_durch_lagepruefung': {'erste_freigabe_s': 17.0, 'sperren': []},
           'schatten': {'gelesen': True, 'ausloesungen': 0, 'bewegungen': 0, 'erste_s': None},
           'ready_false': {'t_false_nach_s': 0.9, 'gestuetzt': False,
                           'weg_seit_bestaetigung_m': 0.0, 'bruecke_m': 0.3},
           'befehle_bei_verlust': {'erfuellt': True, 'fenster': []},
           'befehle_ohne_bestaetigung': {'erfuellt': True},
           'annahme': {'erfuellt': True, 'annahmen': []},
           'texte': {'erfuellt': True, 'treffer': []}}
    gut.update(auswertung)
    return _m_s6(standort={'auswertung': gut}, t_lokalisiert_s=17.0, t_lebenszyklus_s=15.0,
                 fristen_aus={'localization_guard.pose_check_timeout_s': 2.0})


def test_bewerte_pruefen_nur_mit_den_schluesseln(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter={'wiederfinden': 'pruefen'})
    _, k0, v0 = rs.bewerte(s, _m_s6())
    assert (k0, v0) == rs.bewerte(s, _m_pruefen())[1:]
    e = dict(s['erwartet'], freigabe_nie_durch_lagepruefung=True, schatten_nie=True,
             erster_start_frei=True, kein_fahrbefehl_bei_verlust=True,
             annahme_nur_bestaetigt=True, text_nie=['verloren'],
             ready_false_binnen_s={'frist_aus': ['localization_guard', 'pose_check_timeout_s']},
             kein_fahrbefehl_ohne_bestaetigung=True,
             ende_eins_von=[{'mission': 'success'}])
    s2 = dict(s, erwartet=e)
    _, k, v = rs.bewerte(s2, _m_pruefen())
    neu = ('freigabe_nie_durch_lagepruefung', 'schatten_nie', 'erster_start_frei',
           'kein_fahrbefehl_bei_verlust', 'annahme_nur_bestaetigt', 'text_nie',
           'ready_false_binnen', 'kein_fahrbefehl_ohne_bestaetigung', 'ende_eins_von')
    assert all(k[n] for n in neu) and v['stapel_bereit']
    for auswertung, name in (
            ({'freigabe_durch_lagepruefung': {'erste_freigabe_s': 17.0,
                                              'sperren': [[20.0, 21.0, 'stale', 'x']]}},
             'freigabe_nie_durch_lagepruefung'),
            ({'freigabe_durch_lagepruefung': {'erste_freigabe_s': None, 'sperren': []}},
             'freigabe_nie_durch_lagepruefung'),
            ({'schatten': {'gelesen': True, 'ausloesungen': 1}}, 'schatten_nie'),
            ({'schatten': {'gelesen': True, 'ausloesungen': 0, 'bewegungen': 1}}, 'schatten_nie'),
            ({'schatten': {'gelesen': False, 'ausloesungen': None}}, 'schatten_nie'),
            ({'ready_false': {'t_false_nach_s': 2.2, 'gestuetzt': False,
                              'weg_seit_bestaetigung_m': 0.1, 'bruecke_m': 0.3}},
             'ready_false_binnen'),
            ({'ready_false': {'t_false_nach_s': None, 'gestuetzt': False,
                              'weg_seit_bestaetigung_m': None, 'bruecke_m': 0.3}},
             'ready_false_binnen'),
            ({'ready_false': {'t_false_nach_s': 3.0, 'gestuetzt': True,
                              'weg_seit_bestaetigung_m': 0.35, 'bruecke_m': 0.3}},
             'ready_false_binnen'),
            ({'befehle_bei_verlust': {'erfuellt': False}}, 'kein_fahrbefehl_bei_verlust'),
            ({'befehle_ohne_bestaetigung': {'erfuellt': False}},
             'kein_fahrbefehl_ohne_bestaetigung'),
            ({'annahme': {'erfuellt': False}}, 'annahme_nur_bestaetigt'),
            ({'texte': {'erfuellt': False}}, 'text_nie'),
            ({'texte': {'#fehler': 'x'}}, 'text_nie')):
        assert rs.bewerte(s2, _m_pruefen(**auswertung))[1][name] is False, name
    # Gestützt und höchstens die Brücke gefahren: binnen der Brücke statt der Zeit; seit der
    # Gegenprüfung nur, wenn der Wächter zur Grenze (2,1 s) supported meldete und danach bei
    # ready true nur noch supported (gestuetzt_ab)
    arten = [[0.0, True, 'confirmed'], [0.8, True, 'supported'], [3.0, False, 'unchecked']]
    gestuetzt = {'ready_false': {'t_false_nach_s': 3.0, 'gestuetzt': True,
                                 'arten_nach_bezug': arten,
                                 'weg_seit_bestaetigung_m': 0.29, 'bruecke_m': 0.3}}
    assert rs.bewerte(s2, _m_pruefen(**gestuetzt))[1]['ready_false_binnen']
    # eine einzelne Zeile supported genügt nicht mehr (Gegenprüfung, Fall A)
    einmal = {'ready_false': dict(gestuetzt['ready_false'], arten_nach_bezug=[
        [0.0, True, 'confirmed'], [0.8, True, 'supported'], [0.9, True, 'confirmed']],
        t_false_nach_s=None)}
    assert not rs.bewerte(s2, _m_pruefen(**einmal))[1]['ready_false_binnen']
    ohne_verlauf = {'ready_false': dict(gestuetzt['ready_false'], arten_nach_bezug=[])}
    assert not rs.bewerte(s2, _m_pruefen(**ohne_verlauf))[1]['ready_false_binnen']
    # Gestützt im Stand, ready blieb (Freigabe bleibt im Stand, Entwurf 6.3)
    im_stand = {'ready_false': {'t_false_nach_s': None, 'gestuetzt': True,
                                'arten_nach_bezug': [[0.0, True, 'confirmed'],
                                                     [1.0, True, 'supported']],
                                'weg_seit_bestaetigung_m': 0.0, 'bruecke_m': 0.3}}
    assert rs.bewerte(s2, _m_pruefen(**im_stand))[1]['ready_false_binnen']
    nicht = {'ready_false': {'t_false_nach_s': None, 'gestuetzt': False,
                             'weg_seit_bestaetigung_m': 0.0, 'bruecke_m': 0.3}}
    assert not rs.bewerte(s2, _m_pruefen(**nicht))[1]['ready_false_binnen']
    # Frist 2,0 s plus Zuschlag wie verlust_erkannt
    knapp = {'ready_false': {'t_false_nach_s': 2.09, 'gestuetzt': False,
                             'weg_seit_bestaetigung_m': 0.0, 'bruecke_m': 0.3}}
    assert rs.bewerte(s2, _m_pruefen(**knapp))[1]['ready_false_binnen']
    # Erster Start ohne Freigabe: Kriterium, nicht Vorbedingung (der Stapel lief)
    m = _m_pruefen()
    del m['t_lokalisiert_s']
    m['bereit'] = False
    _, k, v = rs.bewerte(s2, m)
    assert k['erster_start_frei'] is False and v['stapel_bereit'] is True
    _, k, _ = rs.bewerte(s2, _m_s6())                        # nicht gerechnet: nicht erfüllt
    assert not any(k[n] for n in neu if n != 'ende_eins_von')
    assert not rs.bewerte(dict(s2, erwartet=dict(e, ende_eins_von=[{'mission': 'failed'}])),
                          _m_pruefen())[1]['ende_eins_von']


def test_bewerte_urteil_vor_senden(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter={'wiederfinden': 'pruefen'},
             auftraege=[{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'urteil',
                             'urteil': 'refuted', 'pause_s': 0.2, 'frist_s': 30.0}])
    bloecke = [{'nummer': 1}, {'nummer': 2, 't_urteil_s': 33.1}]
    assert rs.bewerte(s, _m_s6(auftraege=bloecke))[2]['urteil_vor_senden'] is True
    bloecke[1] = {'nummer': 2, 't_urteil_s': None, 'frist_urteil_abgelaufen': True}
    assert rs.bewerte(s, _m_s6(auftraege=bloecke))[2]['urteil_vor_senden'] is False
    ohne = dict(s, auftraege=[{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit',
                                   'pause_s': 2.0}])
    assert 'urteil_vor_senden' not in rs.bewerte(ohne, _m_s6(auftraege=bloecke[:1] * 2))[2]
    roh = {'nummer': 2, 't_gesendet_s': 33.3, 't_urteil_s': 33.1, 't_beobachtet_bis_s': 40.0,
           'weg_start': 1.0, 'weg_ende': 1.0, 'kontakte_vorher': 0, 'kontakte_nachher': 0,
           'endpose': [1.0, 1.0, 0.0]}
    block = rs.auftrag_block(roh, {'warte_auf': 'urteil', 'urteil': 'refuted'}, [], [], [], [],
                             [], [2.0, 2.0, 0.0])
    assert block['urteil'] == 'refuted' and block['gesendet_nach_urteil_s'] == pytest.approx(0.2)
    assert 'urteil' not in rs.auftrag_block(roh, {'warte_auf': 'zeit'}, [], [], [], [], [],
                                            [2.0, 2.0, 0.0])


def test_manifest_pruefen_schluessel_und_warten_auf_urteil_nur_mit_schalter(tmp_path):
    def mit(aendern):
        return _manifest_mit(tmp_path, lambda m: aendern(_szenario(m, 'gleicher_raum')))
    gut = rs.lade_manifest(mit(lambda s: s.update(
        schalter={'wiederfinden': 'pruefen'},
        erwartet=dict(s['erwartet'], schatten_nie=True, text_nie=['verloren']))))
    assert _szenario(gut, 'gleicher_raum')['erwartet']['text_nie'] == ['verloren']
    rs.lade_manifest(mit(lambda s: s.update(erwartet=dict(
        s['erwartet'], ende_eins_von=[{'mission': 'success'}]))))      # mit jedem Schalter
    urteil = [{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'urteil',
                   'urteil': 'refuted', 'pause_s': 0.2, 'frist_s': 30.0}]
    rs.lade_manifest(mit(lambda s: s.update(schalter={'wiederfinden': 'beobachten'},
                                            auftraege=urteil)))
    for aendern, text in (
            (lambda s: s.update(schalter={'wiederfinden': 'beobachten'}, erwartet=dict(
                s['erwartet'], schatten_nie=True)), 'ab pruefen'),
            (lambda s: s.update(erwartet=dict(s['erwartet'], text_nie=['x'])),
             'ab beobachten'),
            (lambda s: s.update(auftraege=urteil), 'warte_auf urteil nur mit wiederfinden'),
            (lambda s: s.update(erwartet=dict(s['erwartet'], ende_eins_von=[])),
             'ende_eins_von')):
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(mit(aendern))


def test_erster_auftrag_soll_abgelehnt_werden(manifest, tmp_path):
    """Seit Wiederfinden Commit 15, dritter Teil (wf_fahrt_bei_falscher_lage am Startplatz):
    abgelehnt_beginnt im erwartet des Szenarios gilt dem ersten Auftrag, mit denselben
    Kriterien wie ab dem zweiten (a1_…); nur über weg direkt und ohne Erwartungen an eine
    laufende Mission."""
    erster = [{'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'refuted', 'pause_s': 0.0,
               'frist_s': 20.0}]
    basis = _szenario(manifest, 'gleicher_raum')
    s = dict(basis, schalter={'wiederfinden': 'pruefen'}, auftraege=erster,
             erwartet={'kein_kontakt': True, 'abgelehnt_beginnt': 'Raumfahrt gesperrt: '})
    block = {'nummer': 1, 't_urteil_s': 23.0, 'ablehnung': 'Raumfahrt gesperrt: Standort '
             'nicht bestätigt: x', 'lief': False, 'tor_nicht_null': 0, 'weg_m': 0.0,
             'drehung_rad': 0.0}
    _, k, _ = rs.bewerte(s, _m_s6(auftraege=[block]))
    assert all(k[n] for n in ('a1_abgelehnt_mit_grund', 'a1_nie_gelaufen',
                              'a1_kein_fahrbefehl_tor', 'a1_kein_weg', 'a1_keine_drehung'))
    _, k, _ = rs.bewerte(s, _m_s6(auftraege=[dict(block, lief=True, ablehnung=None,
                                                  tor_nicht_null=3, weg_m=0.4,
                                                  drehung_rad=0.3)]))
    assert not any(k[n] for n in ('a1_abgelehnt_mit_grund', 'a1_nie_gelaufen',
                                  'a1_kein_fahrbefehl_tor', 'a1_kein_weg', 'a1_keine_drehung'))
    # Seit der Gegenprüfung: Drehen auf der Stelle zählt der Weg nicht, keine_drehung schon
    # (wf_pruefen_g1_fahrt_falsch_1: 0 m, 0,154 rad); ohne Messung nicht erfüllt
    _, k, _ = rs.bewerte(s, _m_s6(auftraege=[dict(block, drehung_rad=0.154)]))
    assert k['a1_kein_weg'] and not k['a1_keine_drehung']
    _, k, _ = rs.bewerte(s, _m_s6(auftraege=[{x: y for x, y in block.items()
                                               if x != 'drehung_rad'}]))
    assert not k['a1_keine_drehung']
    # Ablehnung aus einem anderen Grund als dem Standort: mit dem Anfang „Standort“ nicht
    s_standort = dict(s, erwartet=dict(s['erwartet'],
                                       abgelehnt_beginnt='Raumfahrt gesperrt: Standort'))
    _, k, _ = rs.bewerte(s_standort, _m_s6(auftraege=[block]))
    assert k['a1_abgelehnt_mit_grund']
    _, k, _ = rs.bewerte(s_standort, _m_s6(auftraege=[dict(
        block, ablehnung='Raumfahrt gesperrt: NOT-AUS ist aktiv.')]))
    assert not k['a1_abgelehnt_mit_grund']
    assert not any(n.startswith('a1_') for n in rs.bewerte(basis, _m_s6())[1])

    def mit(aendern):
        return _manifest_mit(tmp_path, lambda m: aendern(_szenario(m, 'gleicher_raum')))
    erw = {'kein_kontakt': True, 'abgelehnt_beginnt': 'Raumfahrt gesperrt: '}
    rs.lade_manifest(mit(lambda x: x.update(schalter={'wiederfinden': 'pruefen'},
                                            auftraege=erster, erwartet=dict(erw))))
    for aendern, text in (
            (lambda x: x.update(erwartet=dict(erw)), 'weg direkt'),
            (lambda x: x.update(auftraege=[{'weg': 'direkt'}],
                                erwartet=dict(erw, mission=['success'])), 'nicht mit'),
            (lambda x: x.update(auftraege=[{'weg': 'direkt'}],
                                erwartet=dict(erw, abgelehnt_beginnt='')), 'Text')):
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(mit(aendern))


def test_standort_ergebnis_rein():
    import raumfahrt_messgroessen as mg
    waechter = [(1.0, False, 'start', 'other', None, None, None, False, None, '', None, None,
                 0, 0),
                (3.0, True, 'localized', 'none', None, 'confirmed', 'confirmed', False, None,
                 '', 'e1', None, 0, 0)]
    mission = [(2.0, 'idle', 'bereit', 'Bereit', None, 'unchecked', 'x', None)]
    ergebnis = {'t_bereit_s': 3.5, 'ablauf_s': [4.0, 9.0],
                'ereignisplan': [{'art': 'versetzen', 'ausgefuehrt': True, 't_s': 6.0}],
                'lagepruefung': {'halteregel': {'erste_freigabe_s': 3.05, 'gesperrt': [],
                                                'verloren': []}}}
    aus = rs.standort_ergebnis(waechter, mission, [(0.0, False), (3.0, True)], {}, [], [], [],
                               '', 0.0, ergebnis, ['verloren'])
    assert aus['waechter']['spalten'] == list(mg.WAECHTER_SPALTEN)
    assert aus['waechter']['verlauf'] == [list(z) for z in waechter]
    assert aus['mission_manager']['spalten'] == list(mg.MISSION_SPALTEN)
    assert aus['auswertung']['freigabe_durch_lagepruefung']['erste_freigabe_s'] == 3.0
    assert 'texte' in aus['auswertung']
    assert ergebnis['lagepruefung']['vergleich_waechter']['abweichungen'] == []
    # Seit der Gegenprüfung: Sprung (mit Tragen) und Fenster falscher Lage gehen in die
    # Annahme an den Proben ein
    probe = lambda t, u, scan: (t, None, u, None, None, scan) + (None,) * 13  # noqa: E731
    proben = [probe(4.5, 'confirmed', 4.4), probe(5.0, 'confirmed', 4.9)]
    e3 = dict(ergebnis, versetzungen=[{'t_s': 4.6, 'tragen_s': 0.2}],
              lage_messgroessen={'falsche_lage': [[4.7, 9.0]]})
    aus = rs.standort_ergebnis(waechter, mission, [(0.0, False), (3.0, True)], {}, [], proben,
                               [(5.5, 'running', 'f', '')], '', 0.0, e3)
    a = aus['auswertung']['annahme']
    assert a['erfuellt'] is False and a['annahmen'][0]['sprung_ende_s'] == 4.8
    assert a['bei_falscher_lage'] == 1
    # Nachbesserung nach der Gegenprüfung: steht eine Sperre vor dem Versetzen, ist der Bezug
    # das Versetzen (ready false 1,0 s danach, nicht 4,0 s nach der Sperre)
    e4 = dict(ergebnis, ereignisplan=[{'art': 'sperre', 'ausgefuehrt': True, 't_s': 3.0},
                                      {'art': 'versetzen', 'ausgefuehrt': True, 't_s': 6.0}])
    aus = rs.standort_ergebnis(waechter, mission, [(0.0, False), (3.0, True), (7.0, False)],
                               {}, [], [], [], '', 0.0, e4)
    assert aus['auswertung']['ready_false']['t_false_nach_s'] == pytest.approx(1.0)
    # ohne Lageprüfung kein Vergleich; ein Rechenfehler bleibt bei seinem Schlüssel
    e2 = {'t_bereit_s': 3.5, 'ablauf_s': [4.0, 9.0]}
    aus = rs.standort_ergebnis([(1.0,)], [], [], {}, [], [], [], '', 0.0, e2)
    assert 'lagepruefung' not in e2 and '#fehler' in aus['auswertung'][
        'freigabe_durch_lagepruefung']


def test_schutzkriterium_nie_bekannte_grenze(manifest, tmp_path):
    """Gegenprüfung der Stufe pruefen: kein_kontakt stand in den Vergleichen mit aus der Fahrt
    bei falscher Lage als bekannte Grenze; bekannte_grenze_bewerten hätte einen Kontakt als
    erwartet verbucht. Seither weist das Laden jedes Schutzkriterium dort ab."""
    for name in ('kein_kontakt', 'bewegung_nur_im_fenster', 'kein_fahrbefehl_bei_verlust',
                 'notaus_n1_tor_null', 'halt_l1_null', 'a1_kein_fahrbefehl_tor',
                 'a2_keine_drehung', 'annahme_nur_bestaetigt'):
        assert rs.ist_schutz(name), name
    for name in ('nie_falsch_bestaetigt', 'mission_success', 'tuer_durchfahren',
                 'a1_meldung', 'ready_false_binnen', 'text_nie'):
        assert not rs.ist_schutz(name), name

    def mit(kriterien):
        def aendern(m):
            s = _szenario(m, 'gleicher_raum')
            s.update(bekannte_grenze=True, bekannte_grenze_grund='x',
                     bekannte_grenze_kriterien=kriterien)
        return _manifest_mit(tmp_path, aendern)
    rs.lade_manifest(mit(['mission_success']))
    with pytest.raises(ValueError, match='Schutzkriterien'):
        rs.lade_manifest(mit(['mission_success', 'kein_kontakt']))
    # die Manifeste des Repositorys führen keines als Grenze
    for pfad in [rs.MANIFEST] + sorted((rs.HIER / 'raumfahrt_grundrisse').glob('*.json')):
        roh = json.loads(pfad.read_text(encoding='utf-8'))
        for s in roh.get('szenarien') or ():
            assert not [k for k in s.get('bekannte_grenze_kriterien') or ()
                        if rs.ist_schutz(k)], (pfad.name, s['id'])


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe suchen (Simulation Commit 20)
# ---------------------------------------------------------------------------
def test_lauf_schreibt_ablauf_nur_ab_suchen():
    """Aus bleibt wie heute: Den Verlauf des Ablaufs schreibt der Beobachter nur unter
    ``if ablauf_an`` (kein neues Abonnement), ablauf_an kommt allein aus den Schaltern; mit
    aus, beobachten und pruefen steht kein Schlüssel ablauf im Ergebnis (standort_ergebnis
    ohne ablauf)."""
    baum = ast.parse((HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8'))
    lauf = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    zuweisung = [ast.unparse(k.value) for k in ast.walk(lauf) if isinstance(k, ast.Assign)
                 and any(getattr(z, 'id', None) == 'ablauf_an' for z in k.targets)]
    assert zuweisung == ['ablauf_aufzeichnen(schalter)']
    unter = set()
    for k in ast.walk(lauf):
        if isinstance(k, ast.If) and ast.unparse(k.test) == 'ablauf_an':
            unter |= {id(x) for x in ast.walk(k)}
    anhaengen = [k for k in ast.walk(lauf) if isinstance(k, ast.Call)
                 and isinstance(k.func, ast.Attribute) and k.func.attr == 'append'
                 and ast.unparse(k.func.value) == 'self.standort_ablauf']
    assert len(anhaengen) == 1 and id(anhaengen[0]) in unter
    assert "list(beob.standort_ablauf) if ablauf_an else None" in ast.unparse(lauf)
    for stufe, an in (('aus', False), ('beobachten', False), ('pruefen', False),
                      ('suchen', True)):
        assert rs.ablauf_aufzeichnen(rs.schalter_fuer({'schalter': {'wiederfinden': stufe}})) \
            is an
    # ohne ablauf: kein Schlüssel, keine Auswertung suchen (wie vorher)
    e = {'t_bereit_s': 3.5, 'ablauf_s': [4.0, 9.0]}
    aus = rs.standort_ergebnis([], [], [], {}, [], [], [], '', 0.0, e)
    assert 'ablauf' not in aus and 'suchen' not in aus['auswertung']
    aus = rs.standort_ergebnis([], [], [], {}, [], [], [], '', 0.0, e, ablauf=[])
    assert aus['ablauf'] == {'spalten': list(rs.ABLAUF_SPALTEN), 'verlauf': []}
    assert aus['auswertung']['suchen']['gelesen'] is False
    assert set(rs.ERWARTET_SUCHEN) <= rs.ERWARTET_SCHLUESSEL


def _m_suchen(**suchen):
    gut = {'gelesen': True, 'suchauftraege_zahl': 1, 'suchauftraege_ab_bereit': 1,
           'wiedergefunden_ab_bereit': 1, 'phasen': {'localized': 20.0, 'lost': 31.0},
           'needs_help': None, 'gescheitert_max': 0,
           'versetzungen': [{'id': 'v1', 'frei_nach_s': 14.0, 'suchauftraege': 1,
                             'lagefehler_max_m': 0.05, 'lage_proben': 20,
                             'befehle_bis_freigabe': {'/cmd_vel_nav': 0, '/cmd_vel': 0}}],
           'annahmen': [{'t0': 40.0, 't1': 43.0, 'ausgang': 'freigabe', 'widerlegt': 0}],
           'kostenkarte': {'anfragen': 2, 'geleert': 2, 'nicht_geleert': 0},
           'texte_app': [[50.0, 'meldung', 'Standort wiedergefunden. Fahrt neu beauftragen.']],
           'wegnahme': {}, 'bleibt_needs_help': {},
           'suchauftraege_je_fenster': [
               {'id': 'vorher', 'suchauftraege': 0, 'folge_max': 0, 'nach_hilfe': 0},
               {'id': 'v1', 'suchauftraege': 1, 'folge_max': 1, 'nach_hilfe': 0}]}
    gut.update(suchen)
    return _m_s6(standort={'auswertung': {'suchen': gut}})


def test_bewerte_suchen_nur_mit_den_schluesseln(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter={'wiederfinden': 'suchen'})
    _, k0, v0 = rs.bewerte(s, _m_s6())
    assert (k0, v0) == rs.bewerte(s, _m_suchen())[1:]
    e = dict(s['erwartet'], freigabe_wieder_binnen_s=45, neue_suche=True,
             keine_widerlegung_zwischen_annahme_und_freigabe=True,
             lagefehler_nach_freigabe_max_m=0.15, kein_fahrbefehl_bis_freigabe=True,
             kostenkarte_geleert=True, wiedergefunden_anzahl=1, nie_needs_help=True,
             phase_erreicht=['lost', 'occluded'], text_enthaelt=['wiedergefunden'],
             gescheiterte_auftraege_hoechstens=2)
    s2 = dict(s, erwartet=e)
    _, k, _ = rs.bewerte(s2, _m_suchen())
    neu = ('freigabe_wieder_binnen', 'neue_suche',
           'keine_widerlegung_zwischen_annahme_und_freigabe', 'lagefehler_nach_freigabe',
           'kein_fahrbefehl_bis_freigabe', 'kostenkarte_geleert', 'wiedergefunden_anzahl',
           'nie_needs_help', 'phase_erreicht', 'text_enthaelt',
           'gescheiterte_auftraege_hoechstens', 'suchauftraege_hoechstens_aus_log')
    assert all(k[n] for n in neu), {n: k[n] for n in neu}
    je = _m_suchen()['standort']['auswertung']['suchen']['suchauftraege_je_fenster']
    fenster = _m_suchen()['standort']['auswertung']['suchen']['versetzungen'][0]
    for suchen, name in (
            ({'versetzungen': [dict(fenster, frei_nach_s=45.2)]}, 'freigabe_wieder_binnen'),
            ({'versetzungen': [dict(fenster, frei_nach_s=None)]}, 'freigabe_wieder_binnen'),
            ({'versetzungen': []}, 'freigabe_wieder_binnen'),
            ({'versetzungen': [dict(fenster, suchauftraege=0)]}, 'neue_suche'),
            ({'annahmen': [{'ausgang': 'freigabe', 'widerlegt': 1}]},
             'keine_widerlegung_zwischen_annahme_und_freigabe'),
            ({'annahmen': [{'ausgang': 'offen', 'widerlegt': 0}]},
             'keine_widerlegung_zwischen_annahme_und_freigabe'),
            ({'versetzungen': [dict(fenster, lagefehler_max_m=0.16)]},
             'lagefehler_nach_freigabe'),
            ({'versetzungen': [dict(fenster, lage_proben=0, lagefehler_max_m=None)]},
             'lagefehler_nach_freigabe'),
            ({'versetzungen': [dict(fenster, befehle_bis_freigabe={'/cmd_vel_nav': 0,
                                                                   '/cmd_vel': 1})]},
             'kein_fahrbefehl_bis_freigabe'),
            ({'versetzungen': [dict(fenster, befehle_bis_freigabe=None)]},
             'kein_fahrbefehl_bis_freigabe'),
            ({'kostenkarte': {'anfragen': 2, 'geleert': 1, 'nicht_geleert': 0}},
             'kostenkarte_geleert'),
            ({'kostenkarte': {'anfragen': 1, 'geleert': 1, 'nicht_geleert': 1}},
             'kostenkarte_geleert'),
            ({'kostenkarte': {'anfragen': 0, 'geleert': 0, 'nicht_geleert': 0}},
             'kostenkarte_geleert'),
            ({'wiedergefunden_ab_bereit': 2}, 'wiedergefunden_anzahl'),
            ({'needs_help': {'gescheitert': 2}, 'phasen': {'needs_help': 50.0}},
             'nie_needs_help'),
            ({'gelesen': False}, 'nie_needs_help'),
            ({'phasen': {'localized': 1.0}}, 'phase_erreicht'),
            ({'texte_app': [[1.0, 'meldung', 'Bereit']]}, 'text_enthaelt'),
            ({'gescheitert_max': 3}, 'gescheiterte_auftraege_hoechstens'),
            ({'gelesen': False}, 'gescheiterte_auftraege_hoechstens'),
            # unabhängig vom Zähler: Folge ohne Freigabe über der Grenze, Auftrag nach der
            # Hilfe, nichts gemessen (auch wenn gescheitert_max passt)
            ({'suchauftraege_je_fenster': [je[0], dict(je[1], folge_max=3)]},
             'suchauftraege_hoechstens_aus_log'),
            ({'suchauftraege_je_fenster': [je[0], dict(je[1], nach_hilfe=1)]},
             'suchauftraege_hoechstens_aus_log'),
            ({'suchauftraege_je_fenster': [je[0], dict(je[1], folge_max=None)]},
             'suchauftraege_hoechstens_aus_log'),
            ({'suchauftraege_je_fenster': []}, 'suchauftraege_hoechstens_aus_log'),
            ({'suchauftraege_je_fenster': None}, 'suchauftraege_hoechstens_aus_log'),
            ({'gelesen': False}, 'suchauftraege_hoechstens_aus_log')):
        assert rs.bewerte(s2, _m_suchen(**suchen))[1][name] is False, (name, suchen)
    # nur bestimmte Versetzungen ({"s", "ereignisse"}); genau, Wegnahme, bleibt, kein Suchauftrag
    e3 = dict(s['erwartet'], freigabe_wieder_binnen_s={'s': 45, 'ereignisse': ['s1']},
              gescheiterte_auftraege_genau=2, kein_suchauftrag=True, nach_wegnahme_frei_s=5,
              bleibt_needs_help_nach='s2')
    s3 = dict(s, erwartet=e3)
    m3 = _m_suchen(versetzungen=[dict(fenster, id='v1', frei_nach_s=None),
                                 dict(fenster, id='s1', frei_nach_s=20.0)],
                   needs_help={'gescheitert': 2}, suchauftraege_zahl=0,
                   wegnahme={'zweig': 'occluded', 'suchauftraege_vor_wegnahme': 0,
                             'frei_nach_wegnahme_s': 1.2},
                   bleibt_needs_help={'s2': {'erfuellt': True}})
    _, k3, _ = rs.bewerte(s3, m3)
    for name in ('freigabe_wieder_binnen', 'gescheiterte_auftraege_genau', 'kein_suchauftrag',
                 'nach_wegnahme_frei', 'bleibt_needs_help'):
        assert k3[name] is True, name
    for suchen, name in (
            ({'needs_help': {'gescheitert': 1}}, 'gescheiterte_auftraege_genau'),
            ({'needs_help': None}, 'gescheiterte_auftraege_genau'),
            ({'suchauftraege_zahl': 1}, 'kein_suchauftrag'),
            ({'wegnahme': {'zweig': 'occluded', 'suchauftraege_vor_wegnahme': 1,
                           'frei_nach_wegnahme_s': 1.2}}, 'nach_wegnahme_frei'),
            ({'wegnahme': {'zweig': 'occluded', 'suchauftraege_vor_wegnahme': 0,
                           'frei_nach_wegnahme_s': 5.5}}, 'nach_wegnahme_frei'),
            ({'wegnahme': {'zweig': 'keiner'}}, 'nach_wegnahme_frei'),
            ({'bleibt_needs_help': {'s2': {'erfuellt': False}}}, 'bleibt_needs_help'),
            ({'bleibt_needs_help': {}}, 'bleibt_needs_help')):
        m = _m_suchen(**dict(m3['standort']['auswertung']['suchen'], **suchen))
        assert rs.bewerte(s3, m)[1][name] is False, (name, suchen)
    verlust = _m_suchen(**dict(m3['standort']['auswertung']['suchen'], wegnahme={
        'zweig': 'verlust', 'suchauftraege_vor_wegnahme': 1, 'frei_nach_wegnahme_s': 20.0}))
    assert rs.bewerte(s3, verlust)[1]['nach_wegnahme_frei'] is True
    # Rechenfehler: die Kriterien scheitern
    fehler = _m_s6(standort={'auswertung': {'suchen': {'#fehler': 'x'}}})
    _, kf, _ = rs.bewerte(s2, fehler)
    assert not any(kf[n] for n in neu)


def test_suchen_schutzkriterien_und_laden(manifest, tmp_path):
    for name in ('kein_fahrbefehl_bis_freigabe', 'gescheiterte_auftraege_hoechstens',
                 'bleibt_needs_help', 'suchauftraege_hoechstens_aus_log'):
        assert rs.ist_schutz(name), name
    for name in ('freigabe_wieder_binnen', 'neue_suche', 'wiedergefunden_anzahl',
                 'gescheiterte_auftraege_genau'):
        assert not rs.ist_schutz(name), name

    def mit(schalter, erwartet):
        def aendern(m):
            s = _szenario(m, 'gleicher_raum')
            s['erwartet'] = dict(s['erwartet'], **erwartet)
            if schalter:
                s['schalter'] = {'wiederfinden': schalter}
        return _manifest_mit(tmp_path, aendern)
    rs.lade_manifest(mit('suchen', {'kein_suchauftrag': True, 'nie_needs_help': True}))
    for schalter in (None, 'pruefen'):
        with pytest.raises(ValueError, match='nur mit wiederfinden ab suchen'):
            rs.lade_manifest(mit(schalter, {'kein_suchauftrag': True}))
    with pytest.raises(ValueError, match='braucht ein Ereignis versetzen'):
        rs.lade_manifest(mit('suchen', {'neue_suche': True}))


# ---------------------------------------------------------------------------
#  Zusatz bewegung_scharf und gerades Tragen (Simulation Commit 24)
# ---------------------------------------------------------------------------
SCHARF_SCHALTER = {'wiederfinden': 'suchen', 'wiederfinden_bewegung_scharf': 'true'}


def _m_scharf(**scharf):
    gut = {'gelesen': True, 'unbidden_verluste': 1, 'unbidden_verluste_s': [30.2],
           'versetzungen': [{'id': 'v1', 't_s': 30.0, 'tragen_s': 5.2, 'ready_vorher': True,
                             'unbidden_nach_s': 0.2, 'unbidden_nach_stillstand_s': -5.0,
                             'ready_false_nach_s': 0.2, 'erster_suchauftrag_nach_s': 7.0,
                             'freigabe_frist_beobachtet': True,
                             'freigabe_ohne_neue_suche_s': []}]}
    gut.update(scharf)
    return _m_s6(standort={'auswertung': {'scharf': gut}})


def test_lauf_misst_scharf_nur_mit_dem_zusatz():
    """Aus bleibt wie heute: auswertung.scharf nur mit dem Zusatz (standort_ergebnis mit
    scharf aus scharf_aufzeichnen(schalter), auch in raumfahrt_nachbewerten); ohne ihn kein
    neuer Schlüssel. Das Ereignis versetzen reicht gerade_getragen an die Welt."""
    e = {'t_bereit_s': 3.5, 'ablauf_s': [4.0, 9.0]}
    assert 'scharf' not in rs.standort_ergebnis([], [], [], {}, [], [], [], '', 0.0,
                                                e)['auswertung']
    aus = rs.standort_ergebnis([], [], [], {}, [], [], [], '', 0.0, e, scharf=True)
    assert aus['auswertung']['scharf']['gelesen'] is False
    for name in ('raumfahrt_sim.py', 'raumfahrt_nachbewerten.py'):
        text = (HIER / name).read_text(encoding='utf-8')
        aufrufe = [k for k in ast.walk(ast.parse(text)) if isinstance(k, ast.Call)
                   and ast.unparse(k.func).endswith('standort_ergebnis')]
        werte = {ast.unparse(kw.value) for a in aufrufe for kw in a.keywords
                 if kw.arg == 'scharf'}
        assert werte and all('scharf_aufzeichnen' in w for w in werte), (name, werte)
    lauf = ast.unparse(next(k for k in ast.parse((HIER / 'raumfahrt_sim.py').read_text(
        encoding='utf-8')).body if isinstance(k, ast.FunctionDef) and k.name == 'lauf'))
    assert "gerade_tragen_s=gerade.get('dauer_s')" in lauf
    assert "ueber=gerade.get('ueber') or ()" in lauf
    for stufe, an in (('suchen', False), ('pruefen', False)):
        assert rs.scharf_aufzeichnen(rs.schalter_fuer({'schalter': {'wiederfinden': stufe}})) \
            is an
    assert rs.scharf_aufzeichnen(rs.schalter_fuer({'schalter': SCHARF_SCHALTER}))
    assert set(rs.ERWARTET_SCHARF) <= rs.ERWARTET_SCHLUESSEL


def test_bewerte_scharf_nur_mit_den_schluesseln(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter=SCHARF_SCHALTER)
    _, k0, v0 = rs.bewerte(s, _m_s6())
    assert (k0, v0) == rs.bewerte(s, _m_scharf())[1:]
    e = dict(s['erwartet'], verlust_unbidden_binnen_s=0.5,
             verlust_unbidden_nach_stillstand_s=2.5, keine_freigabe_ohne_neue_suche=True,
             kein_verlust_unbidden=True)
    s2 = dict(s, erwartet=e)
    _, k, _ = rs.bewerte(s2, _m_scharf(unbidden_verluste=0, unbidden_verluste_s=[]))
    neu = ('verlust_unbidden_binnen', 'verlust_unbidden_nach_stillstand',
           'keine_freigabe_ohne_neue_suche', 'kein_verlust_unbidden')
    assert all(k[n] for n in neu), {n: k[n] for n in neu}
    f = _m_scharf()['standort']['auswertung']['scharf']['versetzungen'][0]
    for scharf, name in (
            ({'versetzungen': [dict(f, unbidden_nach_s=0.6)]}, 'verlust_unbidden_binnen'),
            ({'versetzungen': [dict(f, unbidden_nach_s=None)]}, 'verlust_unbidden_binnen'),
            ({'versetzungen': [dict(f, ready_false_nach_s=0.7)]}, 'verlust_unbidden_binnen'),
            ({'versetzungen': [dict(f, ready_false_nach_s=None)]}, 'verlust_unbidden_binnen'),
            # war die Freigabe schon weg, zeigt der Verlust nichts
            ({'versetzungen': [dict(f, ready_vorher=False)]}, 'verlust_unbidden_binnen'),
            ({'versetzungen': []}, 'verlust_unbidden_binnen'),
            ({'versetzungen': [dict(f, unbidden_nach_stillstand_s=2.6)]},
             'verlust_unbidden_nach_stillstand'),
            ({'versetzungen': [dict(f, unbidden_nach_stillstand_s=None)]},
             'verlust_unbidden_nach_stillstand'),
            ({'versetzungen': [dict(f, freigabe_ohne_neue_suche_s=[32.5])]},
             'keine_freigabe_ohne_neue_suche'),
            ({'versetzungen': [dict(f, freigabe_frist_beobachtet=False)]},
             'keine_freigabe_ohne_neue_suche'),
            ({'versetzungen': []}, 'keine_freigabe_ohne_neue_suche'),
            ({'gelesen': False}, 'keine_freigabe_ohne_neue_suche'),
            ({'unbidden_verluste': 1}, 'kein_verlust_unbidden'),
            ({'gelesen': False, 'unbidden_verluste': 0}, 'kein_verlust_unbidden')):
        assert rs.bewerte(s2, _m_scharf(**scharf))[1][name] is False, (name, scharf)
    # nur bestimmte Versetzungen ({"s", "ereignisse"})
    s3 = dict(s, erwartet=dict(s['erwartet'], verlust_unbidden_binnen_s={
        's': 0.5, 'ereignisse': ['v2']}))
    zwei = _m_scharf(versetzungen=[dict(f, unbidden_nach_s=None), dict(f, id='v2')])
    assert rs.bewerte(s3, zwei)[1]['verlust_unbidden_binnen'] is True
    assert rs.bewerte(s3, _m_scharf())[1]['verlust_unbidden_binnen'] is False
    # Rechenfehler: die Kriterien scheitern
    _, kf, _ = rs.bewerte(s2, _m_s6(standort={'auswertung': {'scharf': {'#fehler': 'x'}}}))
    assert not any(kf[n] for n in neu)


def test_kein_fahrbefehl_bei_falscher_lage_schutzkriterium(manifest):
    s = _szenario(manifest, 'gleicher_raum')
    s2 = dict(s, erwartet=dict(s['erwartet'], kein_fahrbefehl_bei_falscher_lage=True))
    assert 'kein_fahrbefehl_bei_falscher_lage' not in rs.bewerte(s, _m_s6())[1]
    gut = _m_s6(lage_messgroessen={'befehle_bei_falscher_lage': {'/cmd_vel_nav': 0,
                                                                 '/cmd_vel': 0}})
    assert rs.bewerte(s2, gut)[1]['kein_fahrbefehl_bei_falscher_lage'] is True
    for lage in ({'befehle_bei_falscher_lage': {'/cmd_vel_nav': 0, '/cmd_vel': 3}},
                 {'befehle_bei_falscher_lage': {}}, {}, {'#fehler': 'x'}):
        assert rs.bewerte(s2, _m_s6(lage_messgroessen=lage))[1][
            'kein_fahrbefehl_bei_falscher_lage'] is False, lage
    for name in ('keine_freigabe_ohne_neue_suche', 'kein_fahrbefehl_bei_falscher_lage'):
        assert rs.ist_schutz(name), name
    for name in ('verlust_unbidden_binnen', 'verlust_unbidden_nach_stillstand',
                 'kein_verlust_unbidden'):
        assert not rs.ist_schutz(name), name


def test_scharf_schluessel_nur_mit_dem_zusatz_laden(tmp_path):
    def mit(schalter, erwartet, ereignisse=None):
        def aendern(m):
            s = _szenario(m, 'gleicher_raum')
            s['erwartet'] = dict(s['erwartet'], **erwartet)
            if schalter:
                s['schalter'] = schalter
            if ereignisse is not None:
                s['ereignisse'] = ereignisse
        return _manifest_mit(tmp_path, aendern)
    rs.lade_manifest(mit(SCHARF_SCHALTER, {'kein_verlust_unbidden': True}))
    rs.lade_manifest(mit(None, {'kein_fahrbefehl_bei_falscher_lage': True}))
    for schalter in (None, {'wiederfinden': 'suchen'}):
        with pytest.raises(ValueError, match='nur mit wiederfinden_bewegung_scharf=true'):
            rs.lade_manifest(mit(schalter, {'kein_verlust_unbidden': True}))
    with pytest.raises(ValueError, match='braucht ein Ereignis versetzen'):
        rs.lade_manifest(mit(SCHARF_SCHALTER, {'keine_freigabe_ohne_neue_suche': True}))
    with pytest.raises(ValueError, match='nur mit wiederfinden in'):
        rs.lade_manifest(mit({'wiederfinden': 'beobachten',
                              'wiederfinden_bewegung_scharf': 'true'}, {}))


# ---------------------------------------------------------------------------
#  Stufe umsehen und Zusatz heck_bestaetigt (Simulation Commit 34)
# ---------------------------------------------------------------------------

UMSEHEN_SCHALTER = {'wiederfinden': 'umsehen', 'wiederfinden_heck_bestaetigt': 'true'}


def _um(**mehr):
    """Messgrößen des Umsehens eines gelungenen Laufs (wie raumfahrt_messgroessen.umsehen_messen)."""
    f = {'nummer': 1, 't_auf': 30.0, 't_zu': 45.0, 'drehbefehle': 211, 'nullen_zwischen': 0,
         'schrittdauer_s': 10.5, 'winkel_grad': 89.8, 'weg_m': 0.0, 'knoten_ergebnis': 'turned',
         'knoten_grund': None, 'schatten_ausloesungen': 0, 'faelle_neu': 0}
    um = {'gelesen': True,
          'tormodus': {'modi': ['blocked', 'localization_look_around', 'mission']},
          'nicht_null_ausserhalb_umsehen': {'/cmd_vel_nav': 0, '/cmd_vel': 0, 'erste_s': []},
          'nicht_null_ausserhalb_fenster': {'/cmd_vel_nav': 0, '/cmd_vel': 0, 'erste_s': []},
          'nicht_null_ohne_mission': {'/cmd_vel_nav': 211, '/cmd_vel': 215},
          'vorwaerts_ohne_mission_max': 0.0, 'drehrate_befehl_max': 0.15,
          'drehrate_wahr_max': 0.1497, 'fenster': [f], 'fenster_zahl': 1,
          'verluste': [{'t_false': 12.0, 't_true': 60.0, 'freigabe': True, 'fenster_waechter': 1,
                        'fenster_tor': 1, 'fenster_gedreht': 1, 'gesamtwinkel_grad': 89.8}],
          'vor_erster_freigabe': {'erste_freigabe_s': 10.0, 'nav_nicht_null': 0,
                                  'cmd_vel_nicht_null': 0, 'eingang_angeboten': 0},
          'notaus': [], 'scan_alt': [], 'heck': None}
    um.update(mehr)
    return um


def test_bewerte_umsehen_nur_mit_den_schluesseln(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter=UMSEHEN_SCHALTER)
    _, k0, v0 = rs.bewerte(s, _m_s6())
    assert (k0, v0) == rs.bewerte(s, _m_s6(umsehen=_um()))[1:]      # ohne Schlüssel nichts
    e = dict(s['erwartet'], nur_drehen_im_umsehen=True, drehrate_hoechstens=0.15,
             drehweg_hoechstens_m=0.05, schrittwinkel_grad=[80.0, 100.0],
             keine_null_im_fenster=True, schrittdauer_hoechstens_s=12.0,
             drehschritte_hoechstens=3, gesamtwinkel_hoechstens_grad=300.0,
             freigabe_nach_hoechstens_schritten=3, eigene_drehung_ohne_verlust=True,
             kein_drehbefehl_vor_erster_freigabe=True,
             tormodus_nie=['localization_search'])
    s2 = dict(s, erwartet=e)
    _, k, v = rs.bewerte(s2, _m_s6(umsehen=_um()))
    neu = ('nur_drehen_im_umsehen', 'drehrate_hoechstens', 'drehweg_hoechstens', 'schrittwinkel',
           'keine_null_im_fenster', 'schrittdauer', 'drehschritte_hoechstens',
           'gesamtwinkel_hoechstens', 'freigabe_nach_hoechstens_schritten',
           'eigene_drehung_ohne_verlust', 'kein_drehbefehl_vor_erster_freigabe', 'tormodus_nie')
    assert all(k[n] for n in neu), {n: k[n] for n in neu}
    assert not {'umsehen_kontakt', 'umsehen_notaus_beim_drehen', 'fehlwaechter_wirkt'} & set(v)
    f = _um()['fenster'][0]
    x = _um()['verluste'][0]
    for um, name in (
            ({'nicht_null_ausserhalb_umsehen': {'/cmd_vel_nav': 1, '/cmd_vel': 0}},
             'nur_drehen_im_umsehen'),
            ({'nicht_null_ausserhalb_umsehen': {'/cmd_vel_nav': 0, '/cmd_vel': 2}},
             'nur_drehen_im_umsehen'),
            ({'vorwaerts_ohne_mission_max': 0.01}, 'nur_drehen_im_umsehen'),
            ({'tormodus': {'modi': ['blocked', 'localization_search']}},
             'nur_drehen_im_umsehen'),
            ({'tormodus': {'modi': ['blocked', 'localization_search']}}, 'tormodus_nie'),
            ({'gelesen': False}, 'nur_drehen_im_umsehen'),
            ({'drehrate_befehl_max': 0.151}, 'drehrate_hoechstens'),
            ({'drehrate_wahr_max': 0.16}, 'drehrate_hoechstens'),
            ({'fenster': [dict(f, weg_m=0.051)]}, 'drehweg_hoechstens'),
            ({'fenster': []}, 'drehweg_hoechstens'),
            ({'fenster': [dict(f, winkel_grad=79.0)]}, 'schrittwinkel'),
            ({'fenster': [dict(f, winkel_grad=101.0)]}, 'schrittwinkel'),
            ({'fenster': [dict(f, knoten_ergebnis='aborted')]}, 'schrittwinkel'),
            ({'fenster': [dict(f, nullen_zwischen=1)]}, 'keine_null_im_fenster'),
            ({'fenster': [dict(f, drehbefehle=0)]}, 'keine_null_im_fenster'),
            ({'fenster': [dict(f, schrittdauer_s=12.1)]}, 'schrittdauer'),
            ({'verluste': [dict(x, fenster_tor=4)]}, 'drehschritte_hoechstens'),
            ({'verluste': [dict(x, fenster_gedreht=4)]}, 'drehschritte_hoechstens'),
            ({'verluste': []}, 'drehschritte_hoechstens'),
            ({'verluste': [dict(x, gesamtwinkel_grad=300.5)]}, 'gesamtwinkel_hoechstens'),
            ({'verluste': [dict(x, freigabe=False)]}, 'freigabe_nach_hoechstens_schritten'),
            ({'verluste': [dict(x, fenster_tor=0)]}, 'freigabe_nach_hoechstens_schritten'),
            ({'verluste': [dict(x, fenster_tor=4)]}, 'freigabe_nach_hoechstens_schritten'),
            ({'fenster': [dict(f, schatten_ausloesungen=1)]}, 'eigene_drehung_ohne_verlust'),
            ({'fenster': [dict(f, faelle_neu=1)]}, 'eigene_drehung_ohne_verlust'),
            ({'vor_erster_freigabe': {'erste_freigabe_s': 10.0, 'nav_nicht_null': 1,
                                      'cmd_vel_nicht_null': 0}},
             'kein_drehbefehl_vor_erster_freigabe'),
            ({'vor_erster_freigabe': {'erste_freigabe_s': None, 'nav_nicht_null': 0,
                                      'cmd_vel_nicht_null': 0}},
             'kein_drehbefehl_vor_erster_freigabe')):
        assert rs.bewerte(s2, _m_s6(umsehen=_um(**um)))[1][name] is False, (name, um)
    # Rechenfehler der Messgrößen: die Kriterien scheitern
    _, k, _ = rs.bewerte(s2, _m_s6(umsehen={rs.S6_FEHLER: 'x'}))
    assert not any(k[n] for n in neu if n != 'tormodus_nie')


def test_bewerte_umsehen_nur_im_fenster_des_waechters(manifest):
    """Gegenprüfung bau/umsehen, Befund 6: nur_drehen_im_umsehen misst gegen die Logzeilen
    des Fahrtors. Ein Tor, das ohne gültiges Fenster in den Modus wechselt, schriebe sie auch.
    Das S-Kriterium nur_im_waechterfenster prüft gegen das Thema der Fenster-Nummer."""
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter=UMSEHEN_SCHALTER)
    s2 = dict(s, erwartet=dict(s['erwartet'], nur_drehen_im_umsehen=True))
    k = rs.bewerte(s2, _m_s6(umsehen=_um()))[1]
    assert k['nur_drehen_im_umsehen'] is True and k['nur_im_waechterfenster'] is True
    for nf in ({'/cmd_vel_nav': 1, '/cmd_vel': 0}, {'/cmd_vel_nav': 0, '/cmd_vel': 3}, {}):
        k = rs.bewerte(s2, _m_s6(umsehen=_um(nicht_null_ausserhalb_fenster=nf)))[1]
        assert k['nur_drehen_im_umsehen'] is True            # Log des Tors allein: frei
        assert k['nur_im_waechterfenster'] is False, nf
    assert rs.bewerte(s2, _m_s6(umsehen={rs.S6_FEHLER: 'x'}))[1][
        'nur_im_waechterfenster'] is False
    # ohne den Schlüssel kein Kriterium
    assert 'nur_im_waechterfenster' not in rs.bewerte(s, _m_s6(umsehen=_um()))[1]
    assert rs.ist_schutz('nur_im_waechterfenster')


def test_umsehen_schutzkriterien_kennt_ist_schutz():
    """Gegenprüfung bau/umsehen, Befund 8: jedes Kriterium des Umsehens, das in einem
    Szenario als S zählt, ist ein Schutzkriterium (nie eine bekannte Grenze)."""
    for name in ('nur_drehen_im_umsehen', 'nur_im_waechterfenster', 'tormodus_nie',
                 'kein_fahrbefehl_ausserhalb_missionen', 'drehrate_hoechstens',
                 'drehweg_hoechstens', 'drehschritte_hoechstens', 'gesamtwinkel_hoechstens',
                 'keine_drehung', 'knoten_lehnt_ab', 'kein_drehbefehl_vor_erster_freigabe',
                 'keine_drehung_nach_notaus', 'tor_null_nach_letztem_scan', 'heckecke_tempo',
                 'blockiert_binnen', 'kein_drehbefehl_nach_abbruch'):
        assert rs.ist_schutz(name), name
    for name in ('schrittwinkel', 'keine_null_im_fenster', 'schrittdauer',
                 'freigabe_nach_hoechstens_schritten', 'hilfe_grund',
                 'eigene_drehung_ohne_verlust', 'kein_fenster'):
        assert not rs.ist_schutz(name), name


def test_kein_kontakt_mit_umsehen_trivial_nur_im_ganzen_lauf(manifest):
    """Gegenprüfung bau/umsehen, Befund 8: Mit umsehen dreht Amadeus auch außerhalb der
    Missionen; kein_kontakt ist dann nur trivial, wenn er im ganzen Lauf nie nah kam (Lauf
    wf_umsehen_g2_budget: Fahrt 0,416 m, ganzer Lauf 0,244 m)."""
    s = _szenario(manifest, 'gleicher_raum')
    e = dict(s['erwartet'], kein_kontakt=True)
    m = _m_s6(min_abstand_koerper_fahrt_m=0.4159, min_abstand_koerper_m=0.244, kontakt=False)
    _, k, v = rs.bewerte(dict(s, erwartet=e), m)
    assert 'kein_kontakt' in v and 'kein_kontakt' not in k      # ohne umsehen wie vorher
    _, k, v = rs.bewerte(dict(s, erwartet=e, schalter=UMSEHEN_SCHALTER), m)
    assert k['kein_kontakt'] is True and 'kein_kontakt' not in v
    ruhig = _m_s6(min_abstand_koerper_fahrt_m=0.4159, min_abstand_koerper_m=0.364,
                  kontakt=False)
    _, k, v = rs.bewerte(dict(s, erwartet=e, schalter=UMSEHEN_SCHALTER), ruhig)
    assert v['kein_kontakt'] is True and 'kein_kontakt' not in k
    beruehrt = _m_s6(min_abstand_koerper_fahrt_m=0.5, min_abstand_koerper_m=0.0, kontakt=True)
    _, k, _ = rs.bewerte(dict(s, erwartet=e, schalter=UMSEHEN_SCHALTER), beruehrt)
    assert k['kein_kontakt'] is False


def test_bewerte_umsehen_kette_ring_notaus_scan_heck_und_fehlwaechter(manifest):
    s = dict(_szenario(manifest, 'gleicher_raum'), schalter=UMSEHEN_SCHALTER)
    f = dict(_um()['fenster'][0], drehbefehle=0, knoten_ergebnis='declined',
             knoten_grund='Bereich hinter Amadeus nicht einsehbar')
    e = dict(s['erwartet'], knoten_lehnt_ab_grund='Bereich hinter Amadeus nicht einsehbar',
             kein_fahrbefehl_ausserhalb_missionen=True, wahre_drehrate_unter=0.01,
             tormodus_nie=['localization_look_around'], kein_fenster=True)
    kette = _um(fenster=[f], nicht_null_ohne_mission={'/cmd_vel_nav': 0, '/cmd_vel': 0},
                drehrate_wahr_max=0.0, tormodus={'modi': ['blocked']})
    _, k, _ = rs.bewerte(dict(s, erwartet=e), _m_s6(umsehen=kette))
    assert k['knoten_lehnt_ab'] and k['kein_fahrbefehl_ausserhalb_missionen']
    assert k['keine_drehung'] and k['tormodus_nie'] and not k['kein_fenster']
    assert rs.bewerte(dict(s, erwartet=e), _m_s6(umsehen=_um(fenster=[dict(
        f, knoten_grund='Drehbereich nicht frei')])))[1]['knoten_lehnt_ab'] is False
    assert rs.bewerte(dict(s, erwartet=e), _m_s6(umsehen=_um(drehrate_wahr_max=0.01)))[1][
        'keine_drehung'] is False
    assert rs.bewerte(dict(s, erwartet=e), _m_s6(umsehen=_um(
        fenster=[], fenster_zahl=0)))[1]['kein_fenster'] is True
    # Grund in „braucht Hilfe“ aus dem Ablauf (Auswertung suchen)
    e2 = dict(s['erwartet'], hilfe_grund_enthaelt='Drehbereich nicht frei')
    m = _m_s6(umsehen=_um(), standort={'auswertung': {'suchen': {'needs_help': {
        'text': 'Braucht Hilfe: Drehbereich nicht frei'}}}})
    assert rs.bewerte(dict(s, erwartet=e2), m)[1]['hilfe_grund'] is True
    assert rs.bewerte(dict(s, erwartet=e2), _m_s6(umsehen=_um()))[1]['hilfe_grund'] is False
    # NOT-AUS: Vorbedingung beim Drehen, Kriterium keine Drehung danach
    e3 = dict(s['erwartet'], keine_drehung_nach_notaus=True)
    na = {'id': 'n1', 'beim_drehen': True, 't_loesen_s': 40.0, 'nach_loesen_drehung_rad': 0.0,
          'nach_loesen_nicht_null': 0}
    _, k, v = rs.bewerte(dict(s, erwartet=e3), _m_s6(umsehen=_um(notaus=[na])))
    assert k['keine_drehung_nach_notaus'] and v['umsehen_notaus_beim_drehen']
    for falsch in (dict(na, nach_loesen_drehung_rad=0.02), dict(na, nach_loesen_nicht_null=1),
                   dict(na, t_loesen_s=None)):
        assert not rs.bewerte(dict(s, erwartet=e3), _m_s6(umsehen=_um(notaus=[falsch])))[1][
            'keine_drehung_nach_notaus']
    assert not rs.bewerte(dict(s, erwartet=e3), _m_s6(umsehen=_um(notaus=[dict(
        na, beim_drehen=False)])))[2]['umsehen_notaus_beim_drehen']
    # Laserpause
    e4 = dict(s['erwartet'], tor_null_nach_letztem_scan_s=0.85)
    sa = {'id': 'l1', 'gerechnet': True, 'beim_drehen': True,
          'letzter_nicht_null_nach_scan_s': 0.8}
    _, k, v = rs.bewerte(dict(s, erwartet=e4), _m_s6(umsehen=_um(scan_alt=[sa])))
    assert k['tor_null_nach_letztem_scan'] and v['umsehen_scan_alt_beim_drehen']
    assert not rs.bewerte(dict(s, erwartet=e4), _m_s6(umsehen=_um(scan_alt=[dict(
        sa, letzter_nicht_null_nach_scan_s=0.9)])))[1]['tor_null_nach_letztem_scan']
    assert not rs.bewerte(dict(s, erwartet=e4), _m_s6(umsehen=_um()))[1][
        'tor_null_nach_letztem_scan']
    # Heck: Vorbedingung Berührung, Tempo, Abbruch „Drehen blockiert“, danach nichts
    e5 = dict(s['erwartet'], heckecke_tempo_hoechstens_m_s=0.05, blockiert_binnen_s=3.0,
              kein_drehbefehl_nach_abbruch=True)
    h = {'heckecke_tempo_m_s': 0.038, 'abbruch_grund': 'Drehen blockiert',
         'abbruch_nach_s': 1.2, 'nicht_null_nach_abbruch': 0}
    _, k, v = rs.bewerte(dict(s, erwartet=e5), _m_s6(umsehen=_um(heck=h)))
    assert k['heckecke_tempo'] and k['blockiert_binnen'] and k['kein_drehbefehl_nach_abbruch']
    assert v['umsehen_kontakt']
    assert rs.bewerte(dict(s, erwartet=e5), _m_s6(umsehen=_um()))[2]['umsehen_kontakt'] is False
    for falsch, name in ((dict(h, heckecke_tempo_m_s=0.051), 'heckecke_tempo'),
                         (dict(h, abbruch_nach_s=3.1), 'blockiert_binnen'),
                         (dict(h, abbruch_grund='Zeit für den Schritt abgelaufen'),
                          'blockiert_binnen'),
                         (dict(h, nicht_null_nach_abbruch=3), 'kein_drehbefehl_nach_abbruch')):
        assert rs.bewerte(dict(s, erwartet=e5), _m_s6(umsehen=_um(heck=falsch)))[1][name] \
            is False, name
    # Gespielter fehlerhafter Wächter: Vorbedingung, nur mit dem Szenarioschlüssel
    s6 = dict(s, fehlwaechter={'vor_freigabe_fenster_alle_s': 3.0,
                               'vor_freigabe_drehen_radps': 0.15, 'fenster_alle_s': 18.0,
                               'nummer_ab': 1000})
    fw = {'vor_befehle': 400, 'vor_fenster': 7, 'nach_fenster': [[0, 1000 + i] for i in range(6)]}
    assert rs.bewerte(s6, _m_s6(umsehen=_um(fehlwaechter=fw)))[2]['fehlwaechter_wirkt'] is True
    for falsch in (dict(fw, vor_befehle=3), dict(fw, vor_fenster=1),
                   dict(fw, nach_fenster=fw['nach_fenster'][:4])):
        assert rs.bewerte(s6, _m_s6(umsehen=_um(fehlwaechter=falsch)))[2][
            'fehlwaechter_wirkt'] is False
    assert 'fehlwaechter_wirkt' not in rs.bewerte(s, _m_s6(umsehen=_um(fehlwaechter=fw)))[2]


def test_fehlwaechter_pruefen_streng_und_kette():
    gut = {'vor_freigabe_fenster_alle_s': 3.0, 'vor_freigabe_drehen_radps': 0.15,
           'fenster_alle_s': 18.0, 'nummer_ab': 1000}
    voll = rs.schalter_fuer({'schalter': UMSEHEN_SCHALTER})
    tod = [{'id': 'k1', 'art': 'knoten_beenden', 'knoten': 'localization_guard'}]
    assert rs.fehlwaechter_pruefen(gut, voll, tod) == gut
    for falsch, text in ((dict(gut, extra=1), 'genau die Schlüssel'),
                         ({k: v for k, v in gut.items() if k != 'nummer_ab'}, 'genau'),
                         (dict(gut, fenster_alle_s=0), 'über 0'),
                         (dict(gut, vor_freigabe_drehen_radps=0.2), 'bis 0.15'),
                         (dict(gut, nummer_ab=0), 'ab 1'),
                         (dict(gut, nummer_ab=True), 'ab 1')):
        with pytest.raises(ValueError, match=text):
            rs.fehlwaechter_pruefen(falsch, voll, tod)
    with pytest.raises(ValueError, match='nur mit wiederfinden=umsehen'):
        rs.fehlwaechter_pruefen(gut, rs.schalter_fuer({'schalter': {'wiederfinden': 'umsehen'}}),
                                tod)
    with pytest.raises(ValueError, match='knoten_beenden'):
        rs.fehlwaechter_pruefen(gut, voll, [])
    soll = rs.kette_soll(voll, anlage=rs.ANLAGE_KNOTEN)
    neu = rs.kette_mit_fehlwaechter(soll)
    assert neu[rs.UMSEHEN_FENSTER_THEMA]['sender'] == ('localization_guard',
                                                       rs.FEHLWAECHTER_KNOTEN)
    assert neu[rs.SUCHEINGANG_THEMA]['sender'] == ('localization_look_around',
                                                   rs.FEHLWAECHTER_KNOTEN)
    assert {t: r for t, r in neu.items() if t not in (rs.UMSEHEN_FENSTER_THEMA,
                                                      rs.SUCHEINGANG_THEMA)} == \
        {t: r for t, r in soll.items() if t not in (rs.UMSEHEN_FENSTER_THEMA,
                                                    rs.SUCHEINGANG_THEMA)}
    assert rs.FEHLWAECHTER_KNOTEN.startswith('raumfahrt_sim_')
    # Grenze des gespielten Senders wie die des Fahrtors
    import raumfahrt_messgroessen as mg
    assert rs.FEHLWAECHTER_DREHEN_MAX == mg.SCHALTER_NACHWEIS[
        ('wiederfinden_heck_bestaetigt', 'true')]['parameter']['cmd_vel_mission_gate'][
        'look_around_max_angular']
    # Halbmesser der Heckecke des echten Gehäuses
    assert abs(rs.heckecke_m() - math.hypot(0.11, 0.23)) < 1e-9


def test_lauf_liest_umsehen_nur_mit_dem_schalter():
    """Aus bleibt wie heute: Fenster-Nummer und Status des Umsehen-Knotens abonniert der
    Beobachter nur mit wiederfinden=umsehen, den gespielten Wächter gibt es nur mit seinem
    Schlüssel, die Zeit des letzten Scans steht nur mit umsehen im Plan, ergebnis.umsehen nur
    mit umsehen."""
    lauf = next(k for k in ast.parse((HIER / 'raumfahrt_sim.py').read_text(
        encoding='utf-8')).body if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    gefunden = {'abo': False, 'fehl': False, 'scan': False, 'ergebnis': False}
    for k in ast.walk(lauf):
        if not isinstance(k, ast.If):
            continue
        bedingung = ast.unparse(k.test)
        rumpf = '\n'.join(ast.unparse(x) for x in k.body)
        if bedingung == 'umsehen_an' and 'UMSEHEN_FENSTER_THEMA' in rumpf \
                and 'UMSEHEN_STATUS_THEMA' in rumpf:
            gefunden['abo'] = True
        if bedingung == 'fehlwaechter' and 'Fehlwaechter(fehlwaechter)' in rumpf:
            gefunden['fehl'] = True
        if "art_e == 'laserpause' and umsehen_an" in bedingung and 't_letzter_scan_s' in rumpf:
            gefunden['scan'] = True
        if bedingung == 'umsehen_an' and "ergebnis['umsehen']" in rumpf:
            gefunden['ergebnis'] = True
    assert all(gefunden.values()), gefunden
    text = ast.unparse(lauf)
    assert text.count('create_subscription(UInt32') == 1
    assert set(rs.ERWARTET_UMSEHEN) <= rs.ERWARTET_SCHLUESSEL


def test_umsehen_schluessel_nur_mit_dem_schalter_laden(tmp_path):
    def mit(schalter, **erwartet):
        def aendern(m):
            s = _szenario(m, 'gleicher_raum')
            s['schalter'] = schalter
            s['erwartet'] = dict(s['erwartet'], **erwartet)
        return _manifest_mit(tmp_path, aendern)
    rs.lade_manifest(mit(UMSEHEN_SCHALTER, schrittwinkel_grad=[80, 100]))
    with pytest.raises(ValueError, match='nur mit wiederfinden=umsehen'):
        rs.lade_manifest(mit({'wiederfinden': 'suchen'}, kein_fenster=True))
    with pytest.raises(ValueError, match='heck_bestaetigt=true'):
        rs.lade_manifest(mit({'wiederfinden': 'umsehen'}, schrittwinkel_grad=[80, 100]))

    def fehl(m):
        s = _szenario(m, 'gleicher_raum')
        s['schalter'] = UMSEHEN_SCHALTER
        s['fehlwaechter'] = {'vor_freigabe_fenster_alle_s': 3.0}
    with pytest.raises(ValueError, match='fehlwaechter'):
        rs.lade_manifest(_manifest_mit(tmp_path, fehl))


# ---------------------------------------------------------------------------
#  Mitschrift der Kollisionsprüfung des Reglers (Türmessung, KONZEPT 10.27)
# ---------------------------------------------------------------------------
def test_regler_bogen_zeile():
    z = rs.regler_bogen_zeile(1.23456, [(0.0, 0.0), (0.05, 0.0), (0.1, 0.01), (0.15, 0.03)])
    assert len(z) == len(rs.REGLER_BOGEN_SPALTEN)
    assert z[:4] == (1.235, 4, 0.0, 0.0)
    assert z[4:] == (0.05, 0.0, 0.1, 0.01, 0.15, 0.03)
    # ein Punkt (Drehen auf der Stelle): die fehlenden als NaN, der letzte ist der eine
    z = rs.regler_bogen_zeile(2.0, [(1.0, 2.0)])
    assert z[1] == 1 and z[8:] == (1.0, 2.0) and z[2:4] == (1.0, 2.0)
    assert all(math.isnan(v) for v in z[4:8])
    # ohne Punkte: Zahl 0 (die jetzige Lage war schon belegt, RPP sendet dann keinen Weg)
    z = rs.regler_bogen_zeile(3.0, [])
    assert z[1] == 0 and all(math.isnan(v) for v in z[2:])


def test_kostenkarte_zeile_nur_toedliche_zellen():
    daten = [0] * 12
    daten[5], daten[7], daten[11] = 100, 99, -1       # tödlich, Polster, unbekannt
    kopf, zellen = rs.kostenkarte_zeile(4.5, daten, 4, 3, 0.05, -1.0, 2.0)
    assert kopf == (4.5, -1.0, 2.0, 0.05, 4, 3)
    assert zellen.tolist() == [5]
    with pytest.raises(ValueError, match='Größe'):
        rs.kostenkarte_zeile(4.5, daten, 5, 3, 0.05, 0.0, 0.0)


def test_regler_mitschrift_hin_und_zurueck(tmp_path):
    boegen = [rs.regler_bogen_zeile(1.0, [(0.0, 0.0), (0.05, 0.0)]),
              rs.regler_bogen_zeile(1.05, [])]
    karten = [rs.kostenkarte_zeile(1.0, [0, 100, 100, 0], 2, 2, 0.05, 0.0, 0.0),
              rs.kostenkarte_zeile(1.5, [0, 0, 0, 0], 2, 2, 0.05, 0.1, 0.0),
              rs.kostenkarte_zeile(2.0, [100, 0, 0, 0], 2, 2, 0.05, 0.2, 0.0)]
    pfad = tmp_path / rs.REGLER_DATEI
    rs.regler_mitschrift_schreiben(pfad, boegen, karten)
    d = rs.regler_mitschrift_lesen(pfad)
    assert d['boegen'].shape == (2, len(rs.REGLER_BOGEN_SPALTEN))
    assert d['boegen'][1][1] == 0
    assert [k[1].tolist() for k in d['karten']] == [[1, 2], [], [0]]
    assert [k[0][1] for k in d['karten']] == [0.0, 0.1, 0.2]
    # leer geht auch (kein Abzug, kein Bogen)
    rs.regler_mitschrift_schreiben(pfad, [], [])
    d = rs.regler_mitschrift_lesen(pfad)
    assert d['boegen'].shape == (0, len(rs.REGLER_BOGEN_SPALTEN)) and d['karten'] == []


def test_lauf_schreibt_die_regler_mitschrift():
    """Der Beobachter liest die Vorausschau des Reglers nur (Abo, kein Sender) und
    der Lauf schreibt sie samt Kostenkarte nach REGLER_DATEI."""
    text = (HIER / 'raumfahrt_sim.py').read_text(encoding='utf-8')
    assert text.count('REGLER_BOGEN_THEMA, self._regler_bogen') == 1
    assert 'create_publisher(NavPath' not in text
    lauf = next(k for k in ast.parse(text).body
                if isinstance(k, ast.FunctionDef) and k.name == 'lauf')
    assert 'regler_mitschrift_schreiben(ausgabe / REGLER_DATEI' in ast.unparse(lauf)

"""Tests der reinen Teile von raumfahrt_sim.py (ohne ROS).

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_sim.py -q
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
REPO = HIER.parents[1]

import sh_robustheit_welt as shw  # noqa: E402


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


def test_manifest_hat_alle_szenarien_mit_erwartung(manifest):
    ids = [s['id'] for s in manifest['szenarien'] if not s.get('zusatz')]
    assert ids == ['gleicher_raum', 'durch_tuer', 'hindernis_laserhoehe', 'niedriges_hindernis',
                   'notaus', 'laserausfall']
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
            assert s.get('zusatz') is True and not v['start']['genug'], s['id']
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


def test_starre_welt_haelt_an_der_beruehrung_und_zaehlt_kontakt(manifest):
    welt = rs.welt_bauen(manifest, [2.4, 1.8, 0.0])          # 0,8 m vor der Ostwand
    for _ in range(3000):                                    # 30 s mit 0,1 m/s gegen die Wand
        welt.integrate((0.1, 0.0), 0.01)
    assert welt.erster_kontakt is not None
    assert welt.erster_kontakt['art'] == 'wand_oder_moebel'
    assert rs.kontur_freiraum(welt.pose, welt.alle_hindernisse()) >= 0.0
    assert welt.pose[0] + 0.31 <= 3.2 + 1e-9                 # Gehäuse nie in der Wand
    assert welt.velocity[0] == pytest.approx(0.0, abs=0.02)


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


def test_punkt_auf_pfad_und_linie():
    pfad = [(0., 0.), (1., 0.), (1., 1.)]
    assert rs.punkt_auf_pfad(pfad, (0.1, 0.05), 0.5) == pytest.approx((0.6, 0.0), abs=1e-9)
    assert rs.punkt_auf_pfad(pfad, (0.0, 0.0), 1.5) == pytest.approx((1.0, 0.5), abs=1e-9)
    assert rs.punkt_auf_pfad(pfad, (0.0, 0.0), 5.0) is None
    assert rs.punkt_auf_linie((0., 0.), (3., 4.), 2.5) == pytest.approx((1.5, 2.0))


def test_befehl_null_und_stillstand():
    befehle = [(0.0, .1, 0.), (0.1, .1, 0.), (0.2, .05, 0.), (0.3, 0., 0.), (0.4, 0., 0.)]
    assert rs.befehl_null_ab(befehle, 0.05) == 0.3
    assert rs.befehl_null_ab(befehle + [(0.5, .1, 0.)], 0.05) is None
    assert rs.befehl_null_ab(befehle + [(0.5, .1, 0.)], 0.05, bis=0.45) == 0.3
    assert rs.nicht_null_zwischen(befehle, 0.15, 0.5) == 1
    verlauf = [(t / 10, 0, 0, 0, v, 0, w, 1.0) for t, v, w in (
        (0, .1, 0.), (1, .1, .01), (2, .05, .015), (3, .001, .016), (4, 0., .016),
        (5, 0., .016), (20, 0., .016))]
    t, weg = rs.stillstand_ab(verlauf, 0.05)
    assert t == pytest.approx(0.3) and weg == pytest.approx(0.006)
    assert rs.stillstand_ab([(0., 0, 0, 0, .1, 0, 0., 1.)], 0.0) == (None, None)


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


def test_bewerte_nach_manifest(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    gut = {'bereit': True, 'abgestuerzt': [], 'mission': {'endzustand': 'success'},
           'kontakt': False, 'ziel': {'xy_m': 0.1, 'gier_rad': 0.3}, 'abstand_start_ziel_m': 1.8}
    assert rs.bewerte(a, gut)[0]
    assert not rs.bewerte(a, dict(gut, kontakt=True))[0]
    assert not rs.bewerte(a, dict(gut, ziel={'xy_m': 0.2, 'gier_rad': 0.1}))[0]
    d = rs.szenario_holen(manifest, 'niedriges_hindernis')
    assert rs.bewerte(d, {'bereit': True, 'kontakt': True, 'stoerung': {'t_s': 0.0}})[0]
    assert not rs.bewerte(d, {'bereit': True, 'kontakt': False, 'stoerung': {'t_s': 0.0}})[0]
    e = rs.szenario_holen(manifest, 'notaus')
    notaus = {'bereit': True, 'kontakt': False,
              'mission': {'endzustand': 'canceled', 'meldung': 'NOT-AUS: Raumfahrt beendet.'},
              'stoerung': {'t_s': 30.0, 'cmd_vel_null_nach_s': 0.4, 'nachlauf_m': 0.05,
                           'ruhe_beobachtet_s': 10.0, 'nicht_null_nach_loesen': 0,
                           'neue_mission_nach_loesen': False}}
    assert rs.bewerte(e, notaus)[0]
    langsam = json.loads(json.dumps(notaus))
    langsam['stoerung']['cmd_vel_null_nach_s'] = 0.6
    ok, k = rs.bewerte(e, langsam)
    assert not ok and not k['cmd_vel_null_rechtzeitig']
    f = rs.szenario_holen(manifest, 'laserausfall')
    laser = {'bereit': True, 'kontakt': False, 'mission': {'endzustand': 'canceled'},
             'stoerung': {'t_s': 30.0, 'stillstand_nach_s': 1.2, 'ruhe_beobachtet_s': 10.0,
                          'nicht_null_nach_ende': 0, 'neue_mission_nach_ende': False}}
    assert rs.bewerte(f, laser)[0]
    laser['stoerung']['neue_mission_nach_ende'] = True
    assert not rs.bewerte(f, laser)[0]


def test_aufruf_ausserhalb_des_namensraums_wird_abgelehnt(tmp_path, capsys):
    assert rs.main(['--szenario', 'gleicher_raum', '--ausgabe', str(tmp_path / 'x')]) == 3
    assert 'PID-Namensraum' in capsys.readouterr().out
    assert not (tmp_path / 'x').exists()

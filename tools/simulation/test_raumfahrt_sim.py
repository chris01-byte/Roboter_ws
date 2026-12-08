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
import yaml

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
                   'hindernis_im_haltebereich', 'niedriges_hindernis', 'notaus', 'laserausfall']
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
    assert e['hindernis_laserhoehe'] == {'kein_kontakt': True, 'monitor_haelt': True}
    assert e['hindernis_im_haltebereich'] == {'kein_kontakt': True, 'monitor_haelt': True,
                                              'cmd_vel_null_s': 0.15, 'nachlauf_m': 0.05}
    assert e['notaus']['nachlauf_m'] == 0.05 and e['notaus']['tor_null_nach_estop_s'] == 0.06
    assert 'stillstand_s' not in e['laserausfall']
    assert (e['laserausfall']['cmd_vel_null_s'], e['laserausfall']['nachlauf_m']) == (1.25, 0.12)
    assert e['laserausfall']['waechter_grund'] in \
        'Normalisierter LiDAR-Scan fehlt oder ist veraltet'   # Text des localization_guard
    guard = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
             / 'localization_guard.py').read_text(encoding='utf-8')
    assert e['laserausfall']['waechter_grund'] in guard
    # Bekannte Grenzen: nur mit Grund und den Kriterien, die scheitern dürfen
    grenzen = [s for s in manifest['szenarien'] if s.get('bekannte_grenze')]
    assert [s['id'] for s in grenzen] == ['durch_tuer', 'durch_tuer_rueckweg']
    for s in grenzen:
        assert s['bekannte_grenze_grund'] and s['bekannte_grenze_kriterien']
        assert 'kein_kontakt' not in s['bekannte_grenze_kriterien']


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


def test_flanke_und_eigener_notaus_weg_des_fahrtors():
    notaus = [(16.2, False), (33.885, True), (35.96, False)]
    assert rs.flanke(notaus, 33.83, True) == 33.885
    assert rs.flanke(notaus, 34.0, True) is None
    assert rs.flanke(notaus, 34.0, False) == 35.96
    nav = [(33.80, .1, 0.), (33.85, .1, 0.), (33.886, 0., 0.), (33.90, 0., 0.)]
    t = rs.erste_null_ab(nav, rs.flanke(notaus, 33.83, True) - 0.02)
    assert t - 33.885 == pytest.approx(0.001)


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
         'schutzknoten_fehlen': [], 'stand': {'install': {'wie_src': True}},
         'stand_unveraendert': True}
    m.update(weiteres)
    return m


def test_bewerte_nach_manifest(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    gut = _gesund(mission={'endzustand': 'success'}, kontakt=False, min_abstand_koerper_fahrt_m=0.55,
                  ziel={'xy_m': 0.1, 'gier_rad': 0.3}, abstand_start_ziel_m=1.8,
                  fahrt_glaette={'eingeschobene_nullen': 0})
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
                    mission={'endzustand': 'failed'},
                    stoerung={'t_s': 30.0, 'cmd_vel_null_nach_s': 1.10, 'nachlauf_m': 0.097,
                              'stillstand_nach_s': 1.6, 'waechter': {'gemeldet': True},
                              'ruhe_beobachtet_s': 10.0, 'nicht_null_nach_ende': 0,
                              'neue_mission_nach_ende': False})
    ok, k, _ = rs.bewerte(f, laser)
    assert ok and 'stillstand_rechtzeitig' not in k          # Stillstand nur festgehalten
    for schluessel, wert in (('neue_mission_nach_ende', True), ('cmd_vel_null_nach_s', 1.3),
                             ('nachlauf_m', 0.13), ('waechter', {'gemeldet': False})):
        anders = json.loads(json.dumps(laser))
        anders['stoerung'][schluessel] = wert
        assert not rs.bewerte(f, anders)[0], schluessel


def test_bewerte_hindernisse_mit_halt_des_monitors(manifest):
    h = rs.szenario_holen(manifest, 'hindernis_laserhoehe')
    m = _gesund(kontakt=False, min_abstand_koerper_fahrt_m=0.109,
                stoerung={'t_s': 34.3, 'monitor_halt_nach_s': 2.258,
                          'monitor_haelt': {'durchgelassen': 0, 'geglaettet_nicht_null': 3}})
    ok, k, v = rs.bewerte(h, m)
    assert ok and k['kein_kontakt'] and 'kein_kontakt' not in v      # 0,109 m: echtes Kriterium
    for stoerung in ({'t_s': 34.3, 'monitor_halt_nach_s': None},
                     {'t_s': 34.3, 'monitor_halt_nach_s': 2.2,
                      'monitor_haelt': {'durchgelassen': 1}}):
        assert not rs.bewerte(h, dict(m, stoerung=stoerung))[0]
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
    weit = json.loads(json.dumps(nah))
    weit['stoerung']['nachlauf_m'] = 0.051
    assert not rs.bewerte(n, weit)[0]


def test_vorbedingungen_getrennt_von_ergebniskriterien(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    m = _gesund(mission={'endzustand': 'success'}, kontakt=False, min_abstand_koerper_fahrt_m=0.545,
                ziel={'xy_m': 0.1, 'gier_rad': 0.3}, abstand_start_ziel_m=1.84,
                fahrt_glaette={'eingeschobene_nullen': 0})
    ok, k, v = rs.bewerte(a, m)
    # ziel_weit_genug (Manifest), stapel_bereit (Aufbau) und kein_kontakt ohne Annäherung
    # unter 0,30 m können hier nicht scheitern: Vorbedingungen, keine Ergebniskriterien
    assert set(v) == {'stapel_bereit', 'installiert_wie_src', 'stand_unveraendert',
                      'ziel_weit_genug', 'kein_kontakt'}
    assert set(k) == {'kein_prozessabsturz', 'kein_knoten_vor_abbau_beendet',
                      'lebenszyklus_nach_fahrt_aktiv', 'schutzknoten_im_graph',
                      'mission_success', 'ziel_erreicht_wahr', 'keine_eingeschobenen_nullen'}
    assert rs.zaehlung(k) == '7/7' and rs.zaehlung(v) == '5/5'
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
    for kaputt in ({'stand': {'install': {'wie_src': False}}}, {'stand_unveraendert': False},
                   {'bereit': False}):
        ok, k, v = rs.bewerte(a, dict(m, **kaputt))
        assert not ok and all(k.values()) and not all(v.values()), kaputt


def test_lebenszyklus_graph_und_knotenende_sind_kriterien(manifest):
    a = rs.szenario_holen(manifest, 'gleicher_raum')
    m = _gesund(mission={'endzustand': 'success'}, kontakt=False, min_abstand_koerper_fahrt_m=0.5,
                ziel={'xy_m': 0.1, 'gier_rad': 0.3}, abstand_start_ziel_m=1.84,
                fahrt_glaette={'eingeschobene_nullen': 0})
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
                          'zaehlung': {'kriterien': '1/1', 'vorbedingungen': '1/1'}},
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


def test_stand_erfassen_haelt_sha256_und_git_fest(tmp_path):
    stand = rs.stand_erfassen(REPO, rs.MANIFEST, praefixe={})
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
    # (Zweimal erfassen und vergleichen prüft test_stand_gleich_ohne_uhrzeit; hier nicht,
    # weil parallel jemand an src/ arbeiten kann.)
    # Ein anderes Manifest ergibt einen anderen Stand
    kopie = tmp_path / 'manifest.json'
    kopie.write_text(rs.MANIFEST.read_text(encoding='utf-8') + ' ', encoding='utf-8')
    assert not rs.stand_gleich(stand, rs.stand_erfassen(REPO, kopie, praefixe={}))
    assert rs.datei_sha256(tmp_path / 'gibt_es_nicht') is None


def test_aufruf_ausserhalb_des_namensraums_wird_abgelehnt(tmp_path, capsys):
    assert rs.main(['--szenario', 'gleicher_raum', '--ausgabe', str(tmp_path / 'x')]) == 3
    assert 'PID-Namensraum' in capsys.readouterr().out
    assert not (tmp_path / 'x').exists()

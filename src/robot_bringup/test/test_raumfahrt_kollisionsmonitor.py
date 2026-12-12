"""Vertrag des Kollisionsmonitors fuer Raumfahrten (Handkartierung K-6b).

config/kollisionsmonitor_raumfahrt.yaml ist eine eigene, vollstaendige
Datei fuer nav2_collision_monitor unter Humble (Nav2 1.1.20): einzige
Quelle ist der Laser /scan_normiert, einziges Feld das Stoppfeld StopVorne
direkt vor der Footprint-Vorderkante. Entscheidung Projektinhaber
07.12.2026 (docs/handkartierung/KONZEPT.md 10.6): Raumfahrten ohne
Nahbereichssensoren. Die Dateien in src/vl53_near_field/config/ bleiben
unveraendert.

Humble-Regeln (Quelle 1.1.20): Liste heisst observation_sources; eine
Scan-Quelle kennt nur type, topic, enabled; points ist eine flache Liste
aus Kommazahlen mit mindestens 8 Werten; gehalten wird bei MEHR als
max_points Punkten; NaN-Strahlen werden uebersprungen.
"""
import ast
import math
import os
from pathlib import Path
import re
import runpy

import pytest
import setuptools
import yaml


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC = PACKAGE_ROOT.parent
DATEI = PACKAGE_ROOT / 'config' / 'kollisionsmonitor_raumfahrt.yaml'
BASIS = SRC / 'vl53_near_field' / 'config' / 'collision_monitor_params.yaml'
NAV2_REAL = SRC / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
ANTRIEB = SRC / 'base_hardware' / 'config' / 'base_hardware_params.yaml'
NAVIGATION = SRC / 'robot_navigation' / 'robot_navigation'
WAECHTER = NAVIGATION / 'localization_guard.py'
FAHRTOR = NAVIGATION / 'cmd_vel_mission_gate.py'

# Nav2-Footprint in base_link (nav2_params_real.yaml, local_costmap)
FOOTPRINT = [[0.31, 0.23], [0.31, -0.23], [-0.11, -0.23], [-0.11, 0.23]]
STOPFELD = {(0.43, 0.25), (0.43, -0.25), (0.31, -0.25), (0.31, 0.25)}

# Anhalteweg (Auftrag K-6b): hoechstens 0,12 m/s (velocity_smoother),
# 0,13 s Latenz bis base_hardware, 400 ms Bremsrampe, 5 cm Reserve.
V_MAX = 0.12
LATENZ_S = 0.13
BREMSRAMPE_S = 0.4
RESERVE_M = 0.05

# Laser STL-27L (stl27l.launch.py, stl27l.yaml, scan_vereinheitlichen):
# base_link -> laser_frame x 0,245 m, yaw +90 Grad; 2160 Strahlen von 0
# bis 2 pi; range 0,02..25 m; Mast 146..214 Grad in base_link als NaN.
LASER_X = 0.245
LASER_YAW = math.pi / 2.0
STRAHLEN = 2160
RANGE_MIN, RANGE_MAX = 0.02, 25.0
MAST_GRAD = (146.0, 214.0)

QUELLENARTEN = ('scan', 'pointcloud', 'range')


def _parameter(pfad):
    daten = yaml.safe_load(pfad.read_text(encoding='utf-8'))
    return daten['collision_monitor']['ros__parameters']


def _ecken(punkte):
    return [(punkte[i], punkte[i + 1]) for i in range(0, len(punkte), 2)]


def _anhalteweg(v, latenz_s=LATENZ_S, rampe_s=BREMSRAMPE_S):
    return v * latenz_s + v * rampe_s / 2.0


def _innen(punkt, ecken):
    """Strahlkreuzungstest wie Polygon::isPointInside (Nav2 Humble)."""
    x, y = punkt
    innen = False
    i = len(ecken) - 1
    for j in range(len(ecken)):
        (xi, yi), (xj, yj) = ecken[i], ecken[j]
        if (y <= yi) == (y > yj):
            if xi + (y - yi) * (xj - xi) / (yj - yi) > x:
                innen = not innen
        i = j
    return innen


def _scan(gegenstaende, hintergrund_m=3.0):
    """Scan im laser_frame; Gegenstand = (x, y_min, y_max) in base_link."""
    inkrement = 2.0 * math.pi / (STRAHLEN - 1)
    weiten = []
    for k in range(STRAHLEN):
        richtung = (k * inkrement + LASER_YAW) % (2.0 * math.pi)
        if MAST_GRAD[0] <= math.degrees(richtung) <= MAST_GRAD[1]:
            weiten.append(float('nan'))  # vom Treiber maskiert
            continue
        weite = hintergrund_m
        c, s = math.cos(richtung), math.sin(richtung)
        for x, y_min, y_max in gegenstaende:
            if c > 1e-9:
                t = (x - LASER_X) / c
                if t > 0.0 and y_min <= t * s <= y_max:
                    weite = min(weite, t)
        weiten.append(weite)
    return inkrement, weiten


def _punkte_in_base_link(inkrement, weiten):
    """Wie Scan::getData (Humble): nur range_min <= r <= range_max zaehlt."""
    punkte = []
    winkel = 0.0
    for r in weiten:
        if RANGE_MIN <= r <= RANGE_MAX:  # NaN faellt hier heraus
            xl, yl = r * math.cos(winkel), r * math.sin(winkel)
            punkte.append((
                LASER_X + xl * math.cos(LASER_YAW) - yl * math.sin(LASER_YAW),
                xl * math.sin(LASER_YAW) + yl * math.cos(LASER_YAW)))
        winkel += inkrement
    return punkte


def _alle_schluessel_und_texte(wert):
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            yield str(schluessel)
            yield from _alle_schluessel_und_texte(inhalt)
    elif isinstance(wert, list):
        for inhalt in wert:
            yield from _alle_schluessel_und_texte(inhalt)
    elif isinstance(wert, str):
        yield wert


def _vorgabe(pfad, name):
    """Vorgabewert aus declare_parameter('name', zahl) im Quelltext."""
    treffer = re.search(
        r"declare_parameter\(\s*'" + re.escape(name) + r"',\s*([0-9.]+)\s*\)",
        pfad.read_text(encoding='utf-8'))
    assert treffer, f'{pfad.name}: Vorgabe {name} nicht gefunden'
    return float(treffer.group(1))


def test_datei_ist_ein_vollstaendiger_knotenblock():
    daten = yaml.safe_load(DATEI.read_text(encoding='utf-8'))
    assert list(daten) == ['collision_monitor']
    assert isinstance(daten['collision_monitor']['ros__parameters'], dict)


def test_einzige_quelle_ist_der_laser():
    params = _parameter(DATEI)
    assert params['observation_sources'] == ['laser']
    # Falscher Listenname wuerde unter Humble nicht gelesen.
    assert 'sources' not in params
    # Humble-Scanquelle kennt nur diese drei Werte; mehr wirkt nicht.
    assert params['laser'] == {
        'type': 'scan', 'topic': '/scan_normiert', 'enabled': True}
    quellen = {name for name, wert in params.items()
               if isinstance(wert, dict) and wert.get('type') in QUELLENARTEN}
    assert quellen == {'laser'}


def test_keine_vl53_spur_in_schluesseln_oder_werten():
    for text in _alle_schluessel_und_texte(_parameter(DATEI)):
        klein = text.lower()
        assert 'vl53' not in klein, text
        assert 'near_field' not in klein, text


def test_genau_ein_stoppfeld_direkt_vor_dem_footprint():
    params = _parameter(DATEI)
    assert params['polygons'] == ['StopVorne']
    felder = {name for name, wert in params.items()
              if isinstance(wert, dict) and 'action_type' in wert}
    assert felder == {'StopVorne'}

    feld = params['StopVorne']
    assert feld['type'] == 'polygon'
    assert feld['action_type'] == 'stop'
    assert feld.get('enabled', True) is True
    assert 'footprint_topic' not in feld

    punkte = feld['points']
    # Humble: flache Liste, gerade Anzahl, mindestens 8 Werte, nur Kommazahlen
    assert len(punkte) >= 8 and len(punkte) % 2 == 0
    assert all(type(wert) is float for wert in punkte), punkte
    ecken = _ecken(punkte)
    assert {(round(x, 6), round(y, 6)) for x, y in ecken} == STOPFELD
    assert len(ecken) == 4
    # Umlauf ohne Kreuzung: jede Kante achsparallel
    for (xa, ya), (xb, yb) in zip(ecken, ecken[1:] + ecken[:1]):
        assert (xa == xb) != (ya == yb), (xa, ya, xb, yb)

    vorderkante = max(x for x, _ in FOOTPRINT)
    halbe_breite = max(abs(y) for _, y in FOOTPRINT)
    assert vorderkante == 0.31
    assert min(x for x, _ in ecken) == vorderkante  # keine Luecke davor
    assert all(x >= vorderkante for x, _ in ecken)
    assert all(abs(y) <= 0.25 for _, y in ecken)
    assert max(abs(y) for _, y in ecken) >= halbe_breite  # ganze Breite


def test_footprint_stimmt_mit_nav2_ueberein():
    nav2 = yaml.safe_load(NAV2_REAL.read_text(encoding='utf-8'))
    footprint = nav2['local_costmap']['local_costmap']['ros__parameters'][
        'footprint']
    if isinstance(footprint, str):
        footprint = ast.literal_eval(footprint)
    assert footprint == FOOTPRINT


def test_halt_erst_ab_vier_punkten():
    max_points = _parameter(DATEI)['StopVorne']['max_points']
    assert type(max_points) is int  # Humble liest as_int
    assert max_points == 3
    # Humble haelt bei MEHR als max_points Punkten im Feld.
    assert not 3 > max_points
    assert 4 > max_points


def test_knotenwerte_wie_im_bisherigen_kollisionsmonitor():
    params = _parameter(DATEI)
    basis = _parameter(BASIS)
    for name in ('cmd_vel_in_topic', 'cmd_vel_out_topic', 'base_frame_id',
                 'odom_frame_id', 'transform_tolerance', 'stop_pub_timeout'):
        assert params[name] == basis[name], name
    assert params['cmd_vel_in_topic'] == 'cmd_vel_smoothed'
    assert params['cmd_vel_out_topic'] == 'cmd_vel'
    # Nur der statische TF base_link -> laser_frame, kein odom.
    assert params['base_shift_correction'] is False
    for name in ('transform_tolerance', 'source_timeout', 'stop_pub_timeout'):
        assert type(params[name]) is float, name  # Humble liest as_double


def test_letzter_scan_zaehlt_bis_fahrtor_und_waechter_sperren():
    # Humble ignoriert einen zu alten Scan nur (kein Halt). Der Monitor muss
    # ihn laenger nutzen, als Fahrtor und localization_guard zum Sperren
    # brauchen, sonst entsteht eine Luecke ohne Schutz.
    source_timeout = _parameter(DATEI)['source_timeout']
    waechter = _vorgabe(WAECHTER, 'scan_timeout_s')
    fahrtor = _vorgabe(FAHRTOR, 'explore_sensor_timeout_s')
    assert (waechter, fahrtor) == (0.75, 0.8)  # so im Kopf der Datei erklaert
    assert source_timeout > max(waechter, fahrtor)


def test_tiefe_reicht_fuer_den_anhalteweg():
    ecken = _ecken(_parameter(DATEI)['StopVorne']['points'])
    tiefe = max(x for x, _ in ecken) - min(x for x, _ in ecken)
    anhalteweg = V_MAX * LATENZ_S + V_MAX * BREMSRAMPE_S / 2.0
    assert anhalteweg == pytest.approx(0.0396)
    assert tiefe == pytest.approx(0.12)
    assert tiefe >= anhalteweg + RESERVE_M


def test_tiefe_reicht_auch_fuer_jedes_nav2_profil():
    # Stolperdraht: Wird ein Glaetter schneller oder die Bremsrampe laenger,
    # muss StopVorne neu bemessen werden.
    antrieb = yaml.safe_load(ANTRIEB.read_text(encoding='utf-8'))
    assert antrieb['base_hardware']['ros__parameters']['decel_ms'] == 400
    ecken = _ecken(_parameter(DATEI)['StopVorne']['points'])
    tiefe = max(x for x, _ in ecken) - min(x for x, _ in ecken)
    geprueft = {}
    for pfad in sorted((SRC / 'robot_navigation' / 'config').glob(
            'nav2_params*.yaml')):
        daten = yaml.safe_load(pfad.read_text(encoding='utf-8')) or {}
        glaetter = daten.get('velocity_smoother', {}).get(
            'ros__parameters', {})
        if 'max_velocity' in glaetter:
            v = float(glaetter['max_velocity'][0])
            geprueft[pfad.name] = v
            assert tiefe >= _anhalteweg(v) + RESERVE_M, (pfad.name, v)
    assert geprueft.get('nav2_params_real.yaml') == V_MAX


@pytest.mark.parametrize('fall, gegenstaende, halt', [
    ('frei', [], False),
    ('5 cm breit bei x 0,38', [(0.38, -0.025, 0.025)], True),
    ('5 cm breit bei x 0,42', [(0.42, -0.025, 0.025)], True),
    ('Wand bei x 0,40', [(0.40, -1.0, 1.0)], True),
    ('5 cm breit bei x 0,45', [(0.45, -0.025, 0.025)], False),
    ('5 cm breit bei x 0,60', [(0.60, -0.025, 0.025)], False),
    ('seitlich bei y 0,27..0,32', [(0.38, 0.27, 0.32)], False),
])
def test_laserpunkte_im_stoppfeld(fall, gegenstaende, halt):
    params = _parameter(DATEI)
    ecken = _ecken(params['StopVorne']['points'])
    punkte = _punkte_in_base_link(*_scan(gegenstaende))
    drin = sum(1 for p in punkte if _innen(p, ecken))
    assert (drin > params['StopVorne']['max_points']) is halt, (fall, drin)


def test_maststrahlen_sind_nan_und_ergeben_keine_punkte():
    inkrement, weiten = _scan([])
    nan = sum(1 for r in weiten if math.isnan(r))
    assert 400 <= nan <= 415  # 68 Grad von 360 bei 2160 Strahlen
    assert len(_punkte_in_base_link(inkrement, weiten)) == STRAHLEN - nan


def test_fuenf_zentimeter_in_vierzig_zentimetern_treffen_etwa_40_strahlen():
    _, weiten = _scan([(LASER_X + 0.40, -0.025, 0.025)])
    treffer = sum(1 for r in weiten if not math.isnan(r) and r < 1.0)
    assert 35 <= treffer <= 50, treffer


def test_kopf_erklaert_die_grenzen():
    kopf = DATEI.read_text(encoding='utf-8').split('collision_monitor:')[0]
    for satz in ('75 cm', 'nur VORNE', 'Mast', '0,60 m', '0,50 m',
                 'auch das Drehen', 'EIGENKOERPER', 'plausiblem Scan',
                 'Ignoring the source', 'localization_guard',
                 'scan_timeout_s 0,75 s'):
        assert satz in kopf, satz


def test_setup_installiert_die_datei(monkeypatch):
    erfasst = {}
    monkeypatch.setattr(setuptools, 'setup', lambda **kw: erfasst.update(kw))
    monkeypatch.chdir(PACKAGE_ROOT)  # glob('config/*') ist relativ
    runpy.run_path(str(PACKAGE_ROOT / 'setup.py'))
    ziele = dict(erfasst['data_files'])
    config = ziele[os.path.join('share', 'robot_bringup', 'config')]
    assert 'config/kollisionsmonitor_raumfahrt.yaml' in config

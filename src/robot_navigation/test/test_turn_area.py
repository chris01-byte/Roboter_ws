"""turn_area: Drehbereich frei (Paket Wiederfinden, Entwurf 2.6, Commit 25).

- Zaehlregel: gueltige Punkte bis RING_M um base_link, eigene Kontur und
  Mastsektor ausgenommen; 3 Punkte frei, 4 nicht (wie StopVorne).
- Vertrag: BODY = footprint plus footprint_padding (nav2_params_real.yaml),
  RING_M = weiteste Ecke von StopVorne auf Zentimeter aufgerundet,
  RING_MAX_POINTS = max_points von StopVorne, Mastsektor wie stl27l.yaml.
- Blinder Bogen auf dem Halbmesser der Heckecken: 117 bis 243 Grad
  (Rechnung nur hier im Test).
- Freier Weg geradeaus (free_ahead, KONZEPT 10.42): Streifen vor der Kontur,
  Zaehlregel wie im Ring, Vorfilter ohne Wirkung.
- Gleichheit alt gegen neu: die Zaehlung des Pruefwerkzeugs vor diesem
  Commit (``laser_naehe`` aus raumfahrt_pruefen.py, Stand 47cfb64, unten
  woertlich eingefroren) gegen das neue ``laser_naehe`` (ruft turn_area) und
  gegen turn_area selbst: an den Scans der vorhandenen Werkzeugtests und an
  200 erzeugten Scans aus erfundenen Grundrissen. Aufgezeichnete Scans der
  Wohnung kommen nicht ins Repository (AGENTS.md, Abschnitt 2, Regel 5).
"""

import math
from pathlib import Path
import random
import sys

import pytest
import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO = PACKAGE_ROOT.parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from robot_navigation import turn_area  # noqa: E402
from robot_navigation.turn_area import (  # noqa: E402
    BODY, LANE_MARGIN_M, LANE_MIN_ECHO, LANE_REACH_M, LANE_STOP_M,
    LANE_WINDOW_DEG, MAST_SECTOR_DEG, RING_M, RING_MAX_POINTS, body_polygon,
    free_ahead, in_mast_sector, near_points, ring_points, turn_area_clear)

# Montagepose des Lasers (stl27l.launch.py): 0,245 m vor base_link, um +90
# Grad gedreht; in der Ebene (x, y, Gier).
LASER_POSE = (0.245, 0.0, math.pi / 2.0)


def _werkzeug():
    """raumfahrt_pruefen und seine Tests (Scans, Montagepose, Kontur)."""
    pfad = REPO / 'tools' / 'kartierung'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    import raumfahrt_pruefen as rp
    import test_raumfahrt_pruefen as werkzeugtests
    return rp, werkzeugtests


# ---------------------------------------------------------------------------
# Eingefroren: Zaehlung des Pruefwerkzeugs vor Commit 25 (raumfahrt_pruefen.py,
# Stand 47cfb64, Funktionen woertlich; nur die Vorgaben als Argumente).
# ---------------------------------------------------------------------------
def _alt_im_haltebereich(x, y, polygon):
    innen = False
    i = len(polygon) - 1
    for j in range(len(polygon)):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (y <= yi) == (y > yj):
            schnitt = xi + (y - yi) * (xj - xi) / (yj - yi)
            if schnitt > x:
                innen = not innen
        i = j
    return innen


def _alt_drehen(q, v):
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx))


def _alt_laserpunkte(scan, laser_tf):
    (tx, ty, _tz), q = laser_tf
    winkel0 = float(scan['angle_min'])
    schritt = float(scan['angle_increment'])
    r_min, r_max = float(scan['range_min']), float(scan['range_max'])
    for i, r in enumerate(scan['ranges']):
        r = float(r)
        if not (math.isfinite(r) and r_min <= r <= r_max):
            continue
        winkel = winkel0 + i * schritt
        ux, uy, _ = _alt_drehen(q, (math.cos(winkel), math.sin(winkel), 0.0))
        yield tx + r * ux, ty + r * uy, math.degrees(math.atan2(uy, ux)) % 360.0


def _alt_im_mastsektor(richtung, sektor=(146.0, 214.0)):
    return float(sektor[0]) <= richtung % 360.0 <= float(sektor[1])


def _alt_laser_naehe(scan, laser_tf, kontur, ring_m=0.50):
    eigen = dreh = 0
    for x, y, richtung in _alt_laserpunkte(scan, laser_tf):
        if kontur and _alt_im_haltebereich(x, y, kontur):
            eigen += 1
        elif math.hypot(x, y) <= ring_m and not _alt_im_mastsektor(richtung):
            dreh += 1
    return eigen, dreh


# ---------------------------------------------------------------------------
# Scans
# ---------------------------------------------------------------------------
STRAHLEN = 2160


def _scan(ranges, angle_min=0.0, range_min=0.02, range_max=25.0):
    return {'ranges': list(ranges), 'angle_min': angle_min,
            'angle_increment': 2.0 * math.pi / len(ranges),
            'range_min': range_min, 'range_max': range_max}


def _strahl(richtung_base_deg, abstand, anzahl=STRAHLEN, angle_min=0.0):
    """Scan mit einem Strahl in Richtung (Grad, base_link, vom Laser aus)."""
    ranges = [math.nan] * anzahl
    winkel = math.radians(richtung_base_deg) - LASER_POSE[2] - angle_min
    ranges[round(winkel / (2.0 * math.pi / anzahl)) % anzahl] = abstand
    return _scan(ranges, angle_min)


def _zaehle(scan, **kwargs):
    return near_points(
        scan['ranges'], scan['angle_min'], scan['angle_increment'],
        scan['range_min'], scan['range_max'], LASER_POSE, **kwargs)


def _ring(scan, **kwargs):
    return ring_points(
        scan['ranges'], scan['angle_min'], scan['angle_increment'],
        scan['range_min'], scan['range_max'], LASER_POSE, **kwargs)


# ---------------------------------------------------------------------------
# Zaehlregel
# ---------------------------------------------------------------------------
def test_zaehlregel_ring_kontur_mast():
    # 0,30 m voraus vom Laser = 0,545 m vor base_link: ausserhalb des Rings.
    assert _zaehle(_strahl(0.0, 0.30)) == (0, 0)
    # 0,20 m voraus vom Laser = 0,445 m vor base_link: im Ring.
    assert _zaehle(_strahl(0.0, 0.20)) == (0, 1)
    # 0,05 m voraus vom Laser = 0,295 m: in der eigenen Kontur (bis 0,33 m).
    assert _zaehle(_strahl(0.0, 0.05)) == (1, 0)
    # links: 0,40 m vom Laser in Richtung 90 Grad (0,245 / 0,40 -> 0,469 m).
    assert _zaehle(_strahl(90.0, 0.40)) == (0, 1)
    # rechts weiter als der Ring.
    assert _zaehle(_strahl(-90.0, 0.48)) == (0, 0)
    # Mastsektor (146..214 Grad): ein endlicher Wert dort zaehlt nie,
    # knapp daneben schon.
    for richtung in (146.5, 180.0, 213.5):
        assert _zaehle(_strahl(richtung, 0.50)) == (0, 0), richtung
        # ohne Mastsektor laege derselbe Punkt im Ring
        assert _zaehle(_strahl(richtung, 0.50),
                       mast_sector_deg=(0.0, 0.0)) == (0, 1), richtung
    assert _zaehle(_strahl(145.0, 0.45)) == (0, 1)
    assert _zaehle(_strahl(215.0, 0.45)) == (0, 1)
    # ohne Kontur zaehlt alles im Ring (fail closed)
    assert _zaehle(_strahl(0.0, 0.05), polygon=[]) == (0, 1)


def test_ungueltige_strahlen_zaehlen_nicht():
    for wert in (math.nan, math.inf, -math.inf, 0.01, 30.0, -0.2):
        assert _zaehle(_strahl(0.0, wert)) == (0, 0), wert
    # Grenzen des Messbereichs zaehlen (binaer exakt)
    scan = _strahl(0.0, 0.25)
    scan['range_min'] = 0.25
    assert _zaehle(scan) == (0, 1)
    scan['range_min'], scan['range_max'] = 0.02, 0.25
    assert _zaehle(scan) == (0, 1)


def test_drei_punkte_frei_vier_nicht():
    for anzahl, frei in ((0, True), (1, True), (3, True), (4, False),
                         (40, False)):
        ranges = [math.nan] * STRAHLEN
        mitte = round((0.0 - LASER_POSE[2]) / (2 * math.pi / STRAHLEN)) % STRAHLEN
        for k in range(anzahl):
            ranges[(mitte + k) % STRAHLEN] = 0.20
        punkte = _ring(_scan(ranges))
        assert punkte == anzahl
        assert turn_area_clear(punkte) is frei
    # nur echte ganze Zahlen
    for falsch in (True, False, -1, 2.0, None, '1', math.nan):
        assert turn_area_clear(falsch) is False, falsch
    assert turn_area_clear(3, True) is False
    assert turn_area_clear(5, 5) is True


def test_ring_points_mit_eigener_kontur_und_ring():
    scan = _strahl(0.0, 0.05)
    assert _ring(scan) == 0  # in BODY
    # kleinere Kontur: derselbe Punkt liegt dann im Ring
    assert _ring(scan, body=(-0.11, 0.25, 0.20)) == 1
    assert _ring(_strahl(0.0, 0.20), ring_m=0.40) == 0
    with pytest.raises(ValueError):
        _ring(scan, body=(0.33, -0.13, 0.25))
    with pytest.raises(ValueError):
        _ring(scan, body=(-0.13, 0.33, 0.0))


def test_vorfilter_aendert_nichts():
    """Nur weit entfernte Strahlen fallen vor der Umrechnung weg."""
    rnd = random.Random(7)
    for _ in range(50):
        ranges = [rnd.choice((rnd.uniform(0.0, 1.2), math.nan))
                  for _ in range(720)]
        scan = _scan(ranges, angle_min=rnd.uniform(-math.pi, math.pi))
        polygon = body_polygon()
        ohne = [0, 0]
        for index, r in enumerate(ranges):
            if not (math.isfinite(r) and 0.02 <= r <= 25.0):
                continue
            winkel = scan['angle_min'] + index * scan['angle_increment'] + LASER_POSE[2]
            x = LASER_POSE[0] + r * math.cos(winkel)
            y = LASER_POSE[1] + r * math.sin(winkel)
            if turn_area.inside_polygon(x, y, polygon):
                ohne[0] += 1
            elif math.hypot(x, y) <= RING_M and not in_mast_sector(
                    math.degrees(math.atan2(math.sin(winkel), math.cos(winkel)))):
                ohne[1] += 1
        assert _zaehle(scan) == tuple(ohne)


# ---------------------------------------------------------------------------
# Vertrag mit Profil, Kollisionsmonitor und Laser
# ---------------------------------------------------------------------------
def test_frei_nur_mit_ring_und_kontur():
    """turn_area_free: Ring wie StopVorne, Kontur wie beim Start (je bis 3)."""
    assert turn_area.turn_area_free(0, 0)
    assert turn_area.turn_area_free(3, 3)
    assert not turn_area.turn_area_free(4, 0)        # etwas im Polster
    assert not turn_area.turn_area_free(0, 4)        # etwas im Ring
    assert not turn_area.turn_area_free(104, 0)
    assert turn_area.turn_area_free(5, 0, max_own=5)
    assert not turn_area.turn_area_free(0, 2, max_ring=1)
    for falsch in (None, -1, 1.0, True, '0'):
        assert not turn_area.turn_area_free(falsch, 0), falsch
        assert not turn_area.turn_area_free(0, falsch), falsch


def test_gegenstand_im_polster_zaehlt_in_der_kontur_nicht_im_ring():
    """Gegenpruefung bau/umsehen, Befund 1: 1,5 cm neben der echten linken
    Flanke (y 0,245 m, x 0,05..0,15 m) liegt ein Gegenstand in der
    gepolsterten Kontur; ring_points sieht ihn nicht, near_points zaehlt ihn
    in der ersten Zahl, und turn_area_free sperrt."""
    lx = LASER_POSE[0]
    ranges = [math.nan] * 720
    for index in range(720):
        richtung = index * 2.0 * math.pi / 720 + math.pi / 2.0
        if abs(math.sin(richtung)) < 1e-6:
            continue
        r = 0.245 / math.sin(richtung)
        if r > 0.02 and 0.05 <= lx + r * math.cos(richtung) <= 0.15:
            ranges[index] = r
    eigen, ring = near_points(ranges, 0.0, 2.0 * math.pi / 720, 0.02, 25.0,
                              LASER_POSE)
    assert ring == 0 and eigen > turn_area.OWN_MAX_POINTS
    assert ring_points(ranges, 0.0, 2.0 * math.pi / 720, 0.02, 25.0,
                       LASER_POSE) == 0
    assert not turn_area.turn_area_free(eigen, ring)


def test_kontur_grenze_wie_beim_start_im_werkzeug():
    rp, _ = _werkzeug()
    assert turn_area.OWN_MAX_POINTS == rp.EIGEN_HOECHSTENS == 3


def test_body_gleich_footprint_plus_polster():
    profil = yaml.safe_load((PACKAGE_ROOT / 'config' / 'nav2_params_real.yaml')
                            .read_text(encoding='utf-8'))
    p = profil['local_costmap']['local_costmap']['ros__parameters']
    roh = yaml.safe_load(p['footprint'])
    polster = p['footprint_padding']
    xs = [x for x, _ in roh]
    ys = [y for _, y in roh]
    assert BODY == pytest.approx((min(xs) - polster, max(xs) + polster,
                                  max(ys) + polster))
    assert max(ys) == -min(ys)  # symmetrisch
    # Ecken gleich der gepolsterten Kontur des Pruefwerkzeugs
    rp, _ = _werkzeug()
    kontur, fehler = rp.fussabdruck_aus_profil()
    assert fehler is None
    assert len(kontur) == 4
    for ecke, soll in zip(body_polygon(), kontur):
        assert ecke == pytest.approx(soll)


def test_ring_gleich_ecke_von_stopvorne():
    monitor = yaml.safe_load(
        (REPO / 'src' / 'robot_bringup' / 'config'
         / 'kollisionsmonitor_raumfahrt.yaml').read_text(encoding='utf-8'))
    p = monitor['collision_monitor']['ros__parameters']
    punkte = p['StopVorne']['points']
    ecken = list(zip(punkte[0::2], punkte[1::2]))
    weiteste = max(math.hypot(x, y) for x, y in ecken)
    assert weiteste == pytest.approx(0.4975, abs=1e-3)
    # auf ganze Zentimeter aufgerundet
    assert RING_M == math.ceil(weiteste * 100.0 - 1e-9) / 100.0
    assert RING_MAX_POINTS == p['StopVorne']['max_points'] == 3
    rp, _ = _werkzeug()
    assert rp.DREHRING_M == RING_M
    assert rp.drehring_m() == RING_M
    assert tuple(rp.MAST_SEKTOR_GRAD) == MAST_SECTOR_DEG


def test_mastsektor_wie_lasereinstellung():
    laser = yaml.safe_load(
        (REPO / 'src' / 'amadeus_lidar_bringup' / 'config' / 'stl27l.yaml')
        .read_text(encoding='utf-8'))['amadeus_stl27l']['ros__parameters']
    assert laser['laser_scan_dir'] is True
    sektor = sorted(((360.0 - laser[grenze]) + 90.0) % 360.0
                    for grenze in ('angle_crop_min', 'angle_crop_max'))
    assert tuple(sektor) == MAST_SECTOR_DEG


def test_blinder_bogen_auf_dem_halbmesser_der_heckecke():
    """Rechnung des Entwurfs 2.6: blind von 117 bis 243 Grad, ab den Heckecken."""
    hinten, vorn, halb = BODY
    heck = math.hypot(hinten, halb)
    assert heck == pytest.approx(0.282, abs=5e-4)
    assert math.hypot(vorn, halb) == pytest.approx(0.414, abs=5e-4)
    heck_winkel = math.degrees(math.atan2(halb, hinten))
    assert heck_winkel == pytest.approx(117.5, abs=0.05)
    blind = []
    for schritt in range(36000):
        theta = schritt / 100.0
        x = heck * math.cos(math.radians(theta))
        y = heck * math.sin(math.radians(theta))
        richtung = math.degrees(math.atan2(y - LASER_POSE[1], x - LASER_POSE[0]))
        blind.append(in_mast_sector(richtung))
    anfang = blind.index(True) / 100.0
    ende = (len(blind) - 1 - blind[::-1].index(True)) / 100.0
    # ein zusammenhaengender Bogen
    assert all(blind[int(anfang * 100):int(ende * 100) + 1])
    # gerechnet 116,9 bis 243,1 Grad, gerundet 117 bis 243
    assert round(anfang) == 117 and round(ende) == 243
    # er beginnt an den Heckecken (117,5 Grad; innerhalb eines Grads)
    assert abs(anfang - heck_winkel) < 1.0
    assert abs(ende - (360.0 - heck_winkel)) < 1.0


# ---------------------------------------------------------------------------
# Gleichheit alt gegen neu
# ---------------------------------------------------------------------------
def _alle_drei(scan, laser_tf, kontur, ring_m=0.50):
    rp, _ = _werkzeug()
    alt = _alt_laser_naehe(scan, laser_tf, kontur, ring_m)
    neu = rp.laser_naehe(scan, laser_tf, kontur, ring_m)
    direkt = near_points(
        scan['ranges'], scan['angle_min'], scan['angle_increment'],
        scan['range_min'], scan['range_max'], laser_tf,
        polygon=list(kontur), ring_m=ring_m)
    return alt, neu, direkt


def test_gleich_wie_bisher_an_den_scans_der_werkzeugtests():
    rp, wt = _werkzeug()
    scans = [wt.scan(), wt.scan(hindernis_punkte=9),
             wt.scan(eigen_punkte=5, seite_punkte=2, mast_punkte=7),
             wt.scan(hindernis_punkte=4), wt.scan(eigen_punkte=4),
             wt.scan(seite_punkte=1)]
    for paare in (((-30.0, 0.08),), ((10.0, 0.40),), ((90.0, 0.40),),
                  ((55.0, 0.45),), ((-90.0, 0.125),),
                  ((10.0, 0.55), (-90.0, 0.30))):
        scans.append(wt.strahlen(*paare))
    ergebnisse = set()
    for scan in scans:
        for kontur in (wt.KONTUR, []):
            alt, neu, direkt = _alle_drei(scan, wt.LASER_TF, kontur)
            assert alt == neu == direkt, (scan.get('ranges')[:0], kontur)
            ergebnisse.add(alt)
    # nicht leer: Kontur und Ring kommen vor
    assert any(e > 0 for e, _ in ergebnisse)
    assert any(d > 0 for _, d in ergebnisse)


def _schnitt_strecke(ox, oy, dx, dy, ax, ay, bx, by):
    ex, ey = bx - ax, by - ay
    nenner = dx * ey - dy * ex
    if abs(nenner) < 1e-12:
        return None
    t = ((ax - ox) * ey - (ay - oy) * ex) / nenner
    u = ((ax - ox) * dy - (ay - oy) * dx) / nenner
    return t if t > 1e-9 and 0.0 <= u <= 1.0 else None


def _schnitt_kreis(ox, oy, dx, dy, cx, cy, r):
    fx, fy = ox - cx, oy - cy
    b = fx * dx + fy * dy
    c = fx * fx + fy * fy - r * r
    d = b * b - c
    if d < 0.0:
        return None
    for t in (-b - math.sqrt(d), -b + math.sqrt(d)):
        if t > 1e-9:
            return t
    return None


def _erfundener_scan(rnd, angle_min):
    """Ein erfundener Raum mit Kisten und Pfosten nahe Amadeus, Laser 2160."""
    breite, tiefe = rnd.uniform(1.2, 5.0), rnd.uniform(1.2, 5.0)
    rx = rnd.uniform(0.45, breite - 0.45)
    ry = rnd.uniform(0.45, tiefe - 0.45)
    gier = rnd.uniform(-math.pi, math.pi)
    strecken = [((0, 0), (breite, 0)), ((breite, 0), (breite, tiefe)),
                ((breite, tiefe), (0, tiefe)), ((0, tiefe), (0, 0))]
    kreise = []
    for _ in range(rnd.randint(0, 4)):
        abstand, richtung = rnd.uniform(0.25, 1.0), rnd.uniform(-math.pi, math.pi)
        cx, cy = rx + abstand * math.cos(richtung), ry + abstand * math.sin(richtung)
        if rnd.random() < 0.5:
            kreise.append((cx, cy, rnd.uniform(0.01, 0.12)))
        else:
            hx, hy = rnd.uniform(0.02, 0.3), rnd.uniform(0.02, 0.3)
            ecken = [(cx - hx, cy - hy), (cx + hx, cy - hy),
                     (cx + hx, cy + hy), (cx - hx, cy + hy)]
            strecken += list(zip(ecken, ecken[1:] + ecken[:1]))
    lx = rx + LASER_POSE[0] * math.cos(gier)
    ly = ry + LASER_POSE[0] * math.sin(gier)
    schritt = 2.0 * math.pi / STRAHLEN
    ranges = []
    for index in range(STRAHLEN):
        winkel = gier + LASER_POSE[2] + angle_min + index * schritt
        dx, dy = math.cos(winkel), math.sin(winkel)
        treffer = [t for t in (
            [_schnitt_strecke(lx, ly, dx, dy, *a, *b) for a, b in strecken]
            + [_schnitt_kreis(lx, ly, dx, dy, *k) for k in kreise])
            if t is not None]
        r = min(treffer) if treffer else math.inf
        richtung = math.degrees(LASER_POSE[2] + angle_min + index * schritt)
        if in_mast_sector(richtung):
            # Mast: NaN, selten ein endlicher Ausreisser
            r = rnd.uniform(0.05, 0.5) if rnd.random() < 0.03 else math.nan
        elif rnd.random() < 0.01:
            r = rnd.choice((math.nan, math.inf, 0.01, 30.0))
        ranges.append(r)
    # eigene Teile im Bild (Kabel, Halter): einige kurze Strahlen
    for _ in range(rnd.randint(0, 6)):
        ranges[rnd.randrange(STRAHLEN)] = rnd.uniform(0.03, 0.12)
    return _scan(ranges, angle_min=angle_min)


def test_gleich_wie_bisher_an_200_erzeugten_scans():
    rp, wt = _werkzeug()
    rnd = random.Random(20261212)
    faelle = {'ring_frei_mit_punkten': 0, 'ring_belegt': 0, 'kontur': 0,
              'leer': 0}
    for nummer in range(200):
        angle_min = 0.0 if nummer % 2 == 0 else -math.pi
        scan = _erfundener_scan(rnd, angle_min)
        alt, neu, direkt = _alle_drei(scan, wt.LASER_TF, wt.KONTUR)
        assert alt == neu == direkt, nummer
        assert ring_points(
            scan['ranges'], scan['angle_min'], scan['angle_increment'],
            scan['range_min'], scan['range_max'], LASER_POSE) == alt[1], nummer
        # auch ohne Kontur (fail closed) gleich
        alt0, neu0, direkt0 = _alle_drei(scan, wt.LASER_TF, [])
        assert alt0 == neu0 == direkt0, nummer
        eigen, dreh = alt
        if 1 <= dreh <= RING_MAX_POINTS:
            faelle['ring_frei_mit_punkten'] += 1
        elif dreh > RING_MAX_POINTS:
            faelle['ring_belegt'] += 1
        else:
            faelle['leer'] += 1
        if eigen:
            faelle['kontur'] += 1
    # Nicht trivial: jede Art kommt vor.
    assert all(anzahl >= 5 for anzahl in faelle.values()), faelle


def test_werkzeug_nutzt_turn_area():
    rp, _ = _werkzeug()
    quelle = (REPO / 'tools' / 'kartierung' / 'raumfahrt_pruefen.py').read_text(
        encoding='utf-8')
    rumpf = quelle.split('def laser_naehe(', 1)[1].split('\ndef ', 1)[0]
    assert 'turn_area.near_points(' in rumpf
    assert 'laserpunkte(' not in rumpf
    assert rp.turn_area is turn_area


def test_lage_des_lasers_beide_formen_und_fail_closed():
    tf = turn_area.laser_transform(LASER_POSE)
    assert tf[0] == (0.245, 0.0, 0.0)
    assert tf[1] == pytest.approx((0.0, 0.0, math.sin(math.pi / 4),
                                   math.cos(math.pi / 4)))
    assert turn_area.laser_transform(tf) == tf
    for falsch in (None, (), (0.245, 0.0), (0.245, 0.0, math.nan),
                   (0.245, math.inf, 0.0), (True, 0.0, 0.0), 'abc',
                   ((0.245, 0.0, 0.66), (0.0, 0.0, 0.0, 0.5)),
                   ((0.245, 0.0), (0.0, 0.0, 0.0, 1.0)),
                   ((0.245, 0.0, 0.66), (0.0, 0.0, math.nan, 1.0))):
        with pytest.raises(ValueError):
            turn_area.laser_transform(falsch)
        with pytest.raises(ValueError):
            ring_points([0.2] * 10, 0.0, 0.1, 0.02, 25.0, falsch)


def test_geneigter_laser_vorfilter_aendert_nichts(monkeypatch):
    """Auch bei geneigtem Laser faellt kein Punkt durch den Vorfilter."""
    rnd = random.Random(11)
    for _ in range(30):
        roll, pitch = rnd.uniform(-1.2, 1.2), rnd.uniform(-1.2, 1.2)
        yaw = rnd.uniform(-math.pi, math.pi)
        cr, sr = math.cos(roll / 2), math.sin(roll / 2)
        cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
        cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
        q = (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
             cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)
        tf = ((0.245, 0.0, 0.66), q)
        ranges = [rnd.uniform(0.0, 2.5) for _ in range(720)]
        mit = near_points(ranges, 0.0, 2 * math.pi / 720, 0.02, 25.0, tf)
        with monkeypatch.context() as m:
            m.setattr(turn_area, '_smallest_horizontal_scale', lambda q: 0.0)
            ohne = near_points(ranges, 0.0, 2 * math.pi / 720, 0.02, 25.0, tf)
        assert mit == ohne
        alt = _alt_laser_naehe(_scan(ranges, 0.0), tf, list(body_polygon()))
        assert mit == alt


def test_strahl_genau_auf_der_mastgrenze_wie_bisher():
    """Strahlen genau auf 146 und 214 Grad (1/6-Grad-Raster) wie bisher."""
    rp, wt = _werkzeug()
    for angle_min in (0.0, -math.pi):
        schritt = 2 * math.pi / STRAHLEN
        treffer = []
        for index in range(STRAHLEN):
            richtung = math.degrees(angle_min + index * schritt + math.pi / 2)
            if any(abs((richtung - grenze) % 360.0) < 1e-6
                   or abs((richtung - grenze) % 360.0 - 360.0) < 1e-6
                   for grenze in MAST_SECTOR_DEG):
                treffer.append(index)
        assert len(treffer) == 2, (angle_min, treffer)
        for index in treffer:
            ranges = [math.nan] * STRAHLEN
            ranges[index] = 0.46
            scan = _scan(ranges, angle_min)
            alt, neu, direkt = _alle_drei(scan, wt.LASER_TF, wt.KONTUR)
            assert alt == neu == direkt, (angle_min, index)


# ---------------------------------------------------------------------------
# Freier Weg geradeaus (Schritt vorwaerts, KONZEPT 10.42)
# ---------------------------------------------------------------------------
def _vorn(scan, laser_pose=LASER_POSE, **kwargs):
    return free_ahead(
        scan['ranges'], scan['angle_min'], scan['angle_increment'],
        scan['range_min'], scan['range_max'], laser_pose, **kwargs)


def _im_raum(scan, wand=3.0):
    """Wände rundum statt Strahlen ohne Echo."""
    return dict(scan, ranges=[wand if math.isnan(r) else r for r in scan['ranges']])


def _punkte(*orte, je_ort=4, sonst=3.0):
    """Scan mit je_ort Strahlen auf jeden Ort (x, y in base_link), sonst Wände.

    Nachbarstrahlen treffen je 1/6 Grad daneben: hoechstens 3 mm Versatz."""
    ranges = [sonst] * STRAHLEN
    for x, y in orte:
        dx, dy = x - LASER_POSE[0], y - LASER_POSE[1]
        mitte = round((math.atan2(dy, dx) - LASER_POSE[2])
                      / (2 * math.pi / STRAHLEN))
        for k in range(je_ort):
            ranges[(mitte + k - je_ort // 2) % STRAHLEN] = math.hypot(dx, dy)
    return _scan(ranges)


def test_freier_weg_ab_der_vorderkante():
    leer = _scan([3.0] * STRAHLEN)
    assert _vorn(leer) == LANE_REACH_M == 1.0
    for x in (0.40, 0.55, 0.90, 1.30):
        assert _vorn(_punkte((x, 0.0))) == pytest.approx(x - BODY[1], abs=0.003)
    # weiter als die Reichweite: frei bis zur Reichweite
    assert _vorn(_punkte((1.40, 0.0))) == LANE_REACH_M
    assert _vorn(_punkte((0.90, 0.0)), reach_m=0.40) == 0.40
    # das Naechste zaehlt
    assert _vorn(_punkte((0.90, 0.1), (0.60, -0.1))) == pytest.approx(
        0.60 - BODY[1], abs=0.004)


def test_freier_weg_zaehlt_wie_der_ring():
    """Drei einzelne Punkte sind Rauschen, vier ein Gegenstand."""
    assert LANE_STOP_M == 0.15 and LANE_MARGIN_M == 0.03
    for anzahl, frei in ((1, 1.0), (3, 1.0), (4, 0.27), (40, 0.27)):
        assert _vorn(_punkte((0.60, 0.0), je_ort=anzahl)) == pytest.approx(
            frei, abs=0.02), anzahl
    # drei nahe Punkte plus einer weiter hinten: erst der vierte gilt
    gemischt = _punkte((0.45, 0.0), je_ort=3)
    hinten = _punkte((0.80, 0.2), je_ort=1)
    ranges = [min(a, b) for a, b in zip(gemischt['ranges'], hinten['ranges'])]
    assert _vorn(_scan(ranges)) == pytest.approx(0.47, abs=0.01)


def test_freier_weg_streifen_und_was_danebensteht():
    grenze = BODY[2] + LANE_MARGIN_M          # 0,28 m
    for y in (0.27, -0.27):
        # vor Amadeus am Rand des Streifens
        assert _vorn(_punkte((0.70, y))) == pytest.approx(0.37, abs=0.004)
        # dicht neben ihm: kein Weg, auch wenn vorn nichts steht
        for x in (0.0, 0.15, 0.32):
            assert _vorn(_punkte((x, y))) == 0.0, (x, y)
    for y in (grenze + 0.01, -grenze - 0.01):
        for x in (0.0, 0.15, 0.70):
            assert _vorn(_punkte((x, y))) == LANE_REACH_M, (x, y)
    # in der gepolsterten Kontur: kein Weg
    assert _vorn(_punkte((0.30, 0.10))) == 0.0
    # hinter der Heckkante der Kontur liegt nichts im Weg nach vorn
    assert _vorn(_punkte((-0.16, 0.24))) == LANE_REACH_M


def test_freier_weg_ohne_mast_und_ungueltige_strahlen():
    # Der Mast steht 0,1 m hinter dem Laser: seine Strahlen zaehlen nie
    for richtung in (146.5, 180.0, 213.5):
        scan = _im_raum(_strahl(richtung, 0.10))
        assert _vorn(scan, max_points=0) == LANE_REACH_M
        assert _vorn(scan, max_points=0, mast_sector_deg=(0.0, 0.0)) == 0.0
    # ein einzelner Strahl ohne Echo ist kein Punkt und noch keine Luecke
    for wert in (math.nan, math.inf, -math.inf, 0.01, 30.0, -0.2):
        scan = _im_raum(_strahl(0.0, 0.25))
        scan['ranges'][scan['ranges'].index(0.25)] = wert
        assert _vorn(scan, max_points=0) == LANE_REACH_M, wert
    assert _vorn(_im_raum(_strahl(0.0, 0.25)), max_points=0) == pytest.approx(0.165)
    with pytest.raises(ValueError):
        _vorn(_strahl(0.0, 0.25), body=(0.33, -0.13, 0.25))
    with pytest.raises(ValueError):
        _vorn(_strahl(0.0, 0.25), laser_pose=(0.0, 0.0))


def _ohne_echo(von, bis, wert=math.nan, jeder=1):
    """Raum mit Wänden; Strahlen zwischen den Richtungen (Grad, vom Laser aus) ohne Echo."""
    ranges = [3.0] * STRAHLEN
    for k in range(round(von * 6), round(bis * 6)):
        if k % jeder == 0:
            ranges[round(k - math.degrees(LASER_POSE[2]) * 6) % STRAHLEN] = wert
    return _scan(ranges)


@pytest.mark.parametrize('wert', [math.nan, math.inf, 0.0, 26.0])
def test_kein_echo_heisst_nicht_frei(wert):
    """Gegenprüfung 22.12.2026: Eine schwarze oder spiegelnde Fläche gibt kein Echo. Vorher
    galt der Weg zu ihr als frei."""
    assert (LANE_WINDOW_DEG, LANE_MIN_ECHO) == (10.0, 0.5)
    assert _vorn(_scan([wert] * STRAHLEN)) == 0.0
    # Ein Loch von mehr als 5 Grad irgendwo vor Amadeus (0,5 m voraus: 4 cm)
    for mitte in (-60.0, -20.0, 0.0, 33.0, 68.0):
        assert _vorn(_ohne_echo(mitte - 2.4, mitte + 2.4, wert)) == LANE_REACH_M, mitte
        assert _vorn(_ohne_echo(mitte - 2.7, mitte + 2.7, wert)) == 0.0, mitte
    # bis an den Rand des Streifens (73 Grad): auch das letzte Stueck zaehlt
    assert _vorn(_ohne_echo(68.2, 80.0, wert)) == LANE_REACH_M
    assert _vorn(_ohne_echo(68.0, 80.0, wert)) == 0.0
    # verstreut: jeder dritte darf fehlen, zwei von dreien nicht
    assert _vorn(_ohne_echo(-90.0, 90.0, wert, jeder=3)) == LANE_REACH_M
    duenn = _ohne_echo(-90.0, 90.0, wert)
    duenn['ranges'][::3] = [3.0] * len(duenn['ranges'][::3])
    assert _vorn(duenn) == 0.0
    # neben und hinter dem Streifen ist es gleich (Mast, Rand)
    assert _vorn(_ohne_echo(80.0, 280.0, wert)) == LANE_REACH_M


def test_ein_scan_der_den_streifen_nicht_zeigt_ist_nicht_frei():
    schritt = math.radians(0.5)

    def vorn(von, bis):
        n = round((bis - von) / 0.5)
        return free_ahead([3.0] * n, math.radians(von), schritt, 0.02, 25.0,
                          (0.245, 0.0, 0.0))
    assert vorn(-90.0, 90.0) == LANE_REACH_M
    assert vorn(100.0, 200.0) == 0.0


def test_freier_weg_gleich_einer_rechnung_ohne_vorfilter(monkeypatch):
    """Erfundene Scans, auch mit geneigtem oder versetztem Laser: kein Punkt
    faellt weg."""
    rnd = random.Random(42)
    kleiner = 0
    for lauf in range(120):
        if lauf % 3 == 0:
            pose = LASER_POSE
        elif lauf % 3 == 1:
            # nach vorn geneigt: Strahlen nach vorn reichen weniger weit
            pitch = rnd.uniform(-1.1, 1.1)
            pose = ((0.245, 0.0, 0.66),
                    (0.0, math.sin(pitch / 2), 0.0, math.cos(pitch / 2)))
        else:
            # hinter der Kontur und seitlich versetzt
            pose = (rnd.uniform(-0.8, -0.2), rnd.uniform(-0.4, 0.4), 0.0)
        ranges = [rnd.uniform(0.0, 3.0) if rnd.random() < 0.3
                  else rnd.choice((3.0, 7.0, 7.0, 7.0, 20.0, math.nan))
                  for _ in range(720)]
        scan = _scan(ranges)
        mit = _vorn(scan, laser_pose=pose)
        with monkeypatch.context() as m:
            m.setattr(turn_area, '_smallest_horizontal_scale', lambda q: 0.0)
            assert _vorn(scan, laser_pose=pose) == mit
        (lx, ly, _), q = turn_area.laser_transform(pose)
        orte = []
        for index, r in enumerate(ranges):
            if not (math.isfinite(r) and 0.02 <= r <= 25.0):
                continue
            winkel = index * 2 * math.pi / 720
            ux, uy, _ = turn_area.rotate(
                q, (math.cos(winkel), math.sin(winkel), 0.0))
            x, y = lx + r * ux, ly + r * uy
            if (BODY[0] <= x <= BODY[1] + 1.0 and abs(y) <= 0.28
                    and not in_mast_sector(
                        math.degrees(math.atan2(uy, ux)) % 360.0)):
                orte.append(max(0.0, x - BODY[1]))
        erwartet = sorted(orte)[3] if len(orte) > 3 else 1.0
        assert mit == pytest.approx(erwartet)
        kleiner += erwartet < 1.0
    assert kleiner > 60                       # die Probe prueft etwas
    # Laser um 1 rad nach unten geneigt: Der Strahl ist fast doppelt so lang
    # wie der Weg am Boden und zaehlt trotzdem.
    geneigt = ((0.245, 0.0, 0.66), (0.0, math.sin(0.5), 0.0, math.cos(0.5)))
    ranges = [6.0] * STRAHLEN
    for index in (-2, -1, 0, 1):
        ranges[index] = (1.25 - 0.245) / math.cos(1.0)
    assert _vorn(_scan(ranges), laser_pose=geneigt) == pytest.approx(
        1.25 - BODY[1], abs=0.001)

"""RasterWelt der Simulation (seit dem Haltepunkt, KONZEPT 10.36): Welt aus einer
gespeicherten Karte. Erfundene Karten in einem Temp-Ordner, keine Wohnungsdaten."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(HIER.parent / 'kartierung'))

rs = pytest.importorskip('raumfahrt_sim')

AUFL = 0.03


def karte_schreiben(ordner: Path, gitter: np.ndarray, ursprung=(-1.0, -2.0)) -> Path:
    """map.yaml und map.pgm wie map_saver (Zeile 0 oben; frei 254, belegt 0, unbekannt 205)."""
    bild = np.where(gitter == 0, 254, np.where(gitter == 100, 0, 205)).astype(np.uint8)[::-1]
    hoehe, breite = bild.shape
    (ordner / 'map.pgm').write_bytes(f'P5\n{breite} {hoehe}\n255\n'.encode() + bild.tobytes())
    (ordner / 'map.yaml').write_text(
        f'image: map.pgm\nresolution: {AUFL}\norigin: [{ursprung[0]}, {ursprung[1]}, 0]\n'
        'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\nmode: trinary\n', encoding='utf-8')
    return ordner / 'map.yaml'


def raum_mit_tuer():
    """Zwei Räume (je 2,4 x 1,8 m) mit 5 Zellen dicken Wänden und einer Tür von 20 Zellen
    (0,60 m) in der Trennwand; dazu ein einzelner Pfosten (eine Zelle) im linken Raum."""
    g = np.full((80, 180), -1, dtype=np.int16)
    g[10:70, 10:90] = 0
    g[10:70, 95:175] = 0
    g[5:10, 5:180] = 100
    g[70:75, 5:180] = 100
    g[5:75, 5:10] = 100
    g[5:75, 175:180] = 100
    g[5:75, 90:95] = 100
    g[30:50, 90:95] = 0
    g[40, 40] = 100
    return g


@pytest.fixture
def karte(tmp_path):
    return karte_schreiben(tmp_path, raum_mit_tuer())


def test_lesen_wie_der_kartenserver(karte):
    gitter, ursprung, aufl = rs.raster_lesen(karte)
    assert ursprung == (-1.0, -2.0) and aufl == pytest.approx(AUFL)
    assert (gitter == raum_mit_tuer()).all()


def test_wandversatz_weitet_die_tuer_und_erhaelt_den_pfosten():
    g = raum_mit_tuer()
    for versatz, breite in ((0.0, 0.60), (0.02, 0.64)):
        welt, abstand, fein = rs.raster_welt_felder(g, AUFL, versatz)
        assert fein == pytest.approx(0.01)
        spalte = welt[:, int((92.5 * AUFL) / fein)]       # quer durch die Trennwand
        frei = ~spalte[int(10 * AUFL / fein):int(70 * AUFL / fein)]
        # freie Felder in der Tür: Wand weicht je Seite um den Versatz zurück
        assert frei.sum() * fein == pytest.approx(breite, abs=0.011)
    # der Pfosten (eine Zelle, dünner als zweimal der Versatz) bleibt fest
    welt, _a, fein = rs.raster_welt_felder(g, AUFL, 0.02)
    assert welt[int(40.5 * AUFL / fein), int(40.5 * AUFL / fein)]
    # Außenwand (5 Zellen): weicht zurück, bleibt aber
    assert welt[int(7.5 * AUFL / fein), int(50 * AUFL / fein)]


def manifest(karte, start=(-1.0 + 0.6, -2.0 + 1.2, 0.0)):
    links = [[-1.0 + 0.3, -2.0 + 0.3], [-1.0 + 2.7, -2.0 + 0.3], [-1.0 + 2.7, -2.0 + 2.1],
             [-1.0 + 0.3, -2.0 + 2.1]]
    rechts = [[-1.0 + 2.85, -2.0 + 0.3], [-1.0 + 5.25, -2.0 + 0.3], [-1.0 + 5.25, -2.0 + 2.1],
              [-1.0 + 2.85, -2.0 + 2.1]]
    poly = {'Links': links, 'Rechts': rechts}
    return {'welt': {'raster': {'karte': str(karte), 'wand_versatz_m': 0.02},
                     'grundriss': {'raeume': {n: [min(p[0] for p in q), max(p[0] for p in q),
                                                  min(p[1] for p in q), max(p[1] for p in q)]
                                              for n, q in poly.items()},
                                   'polygone': poly},
                     'antrieb': None, 'starr': True}}, start


def welt_fuer(karte, start=None):
    rs._RASTER_CACHE.clear()
    m, s = manifest(karte)
    w = m['welt']
    return rs.RasterWelt(start or s, w['grundriss'], w['raster'], starr=True)


def test_raum_von_mit_vielecken(karte):
    welt = welt_fuer(karte)
    assert welt.raum_von((-1.0 + 1.0, -2.0 + 1.0)) == 'Links'
    assert welt.raum_von((-1.0 + 4.0, -2.0 + 1.0)) == 'Rechts'
    assert welt.raum_von((-1.0 + 2.78, -2.0 + 1.2)) is None          # in der Tür


def test_laser_trifft_die_versetzte_wand(karte):
    welt = welt_fuer(karte)
    # vom Start nach links (Westen): Wandfläche der Karte bei x = -1 + 0.30, versetzt 0.28
    r = welt.raycast((-1.0 + 0.6, -2.0 + 1.2), np.array([math.pi]))
    assert r[0] == pytest.approx(0.6 - 0.28, abs=0.012)
    # durch die Tür nach Osten bis zur Außenwand des rechten Raums (x = -1 + 5.25 + 0.02)
    r = welt.raycast((-1.0 + 2.0, -2.0 + 1.2), np.array([0.0]))
    assert r[0] == pytest.approx(5.27 - 2.0, abs=0.012)
    # auf den Pfosten (Zelle 40, x = -1 + 1,20 .. 1,23) zu: getroffen, daneben vorbei
    r = welt.raycast((-1.0 + 0.6, -2.0 + 40.5 * AUFL), np.array([0.0]))
    assert r[0] == pytest.approx(1.20 - 0.6, abs=0.015)
    r = welt.raycast((-1.0 + 0.6, -2.0 + 40.5 * AUFL + 0.10), np.array([0.0]))
    assert r[0] > 1.5


def test_kontakt_an_der_wand(karte):
    welt = welt_fuer(karte)
    frei = welt.koerper_freiraum((-1.0 + 0.6, -2.0 + 1.2, 0.0), welt.alle_hindernisse())
    # Heck 0,11 m hinter der Mitte, Wand versetzt bei 0,28: 0,6 - 0,11 - 0,28
    assert frei == pytest.approx(0.6 - 0.11 - 0.28, abs=0.012)
    assert welt.koerper_freiraum((-1.0 + 0.35, -2.0 + 1.2, 0.0), []) == 0.0
    # eine Kiste kommt dazu wie in RaumfahrtWelt
    welt.hohe_kiste((-1.0 + 1.1, -2.0 + 1.2), 0.1)
    assert welt.koerper_freiraum(welt.pose, welt.alle_hindernisse()) < 0.2


def test_manifest_verlangt_vielecke(tmp_path, karte):
    m, _s = manifest(karte)
    m['welt']['grundriss'].pop('polygone')
    with pytest.raises(KeyError):
        rs.RasterWelt(_s, m['welt']['grundriss'], m['welt']['raster'])

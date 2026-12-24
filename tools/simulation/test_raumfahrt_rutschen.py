"""Rutschstellen und eine Welt, die anders ist als die Karte (KONZEPT 10.44).

Erfundene Räume, keine Wohnungsdaten.
"""
import math
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raumfahrt_sim as rs  # noqa: E402
import raumfahrt_stoerungen as st  # noqa: E402

RAUM = {'raeume': {'Halle': [-3.0, 3.0, -2.0, 2.0]}}
IDEAL = {'stufe': 'getrennt_ideal'}
ANTRIEB = {'modell': rs.ANTRIEB_MODELL, 'anfahr_ms': 100, 'brems_ms': 100}
STELLE = {'von': [0.0, -1.0], 'nach': [0.0, 1.0], 'weg_m': 0.10, 'quer_m': 0.04, 'grad': 2.0}


def welt(rutschen, start=(-0.5, 0.0, 0.0)):
    m = {'welt': {'grundriss': RAUM, 'antrieb': ANTRIEB, 'starr': True},
         'stoerungen': {'odometrie': IDEAL, 'rutschen': rutschen}}
    return rs.welt_bauen(m, start, {})


def fahre(w, v, omega, sekunden):
    for _ in range(int(round(sekunden / 0.02))):
        w.zeit_s = (w.zeit_s or 0.0) + 0.02
        w.integrate((v, omega), 0.02)


def test_versatz_und_drehung_beim_ueberqueren():
    w = welt([STELLE])
    fahre(w, 0.1, 0.0, 4.5)                              # 0,45 m: noch davor
    assert float(w.pose[1]) == pytest.approx(0.0, abs=1e-6) and w.gerutscht == []
    fahre(w, 0.1, 0.0, 3.0)
    assert len(w.gerutscht) == 1
    assert float(w.pose[2]) == pytest.approx(math.radians(2.0), abs=1e-4)
    # 4 cm quer, dazu die Fahrt mit bis zu 2 Grad
    assert 0.04 < float(w.pose[1]) < 0.055
    # die Räder zählten nur den gefahrenen Weg, der Kreisel sah die Drehung
    x, y, gier = w.odometrie.lage
    assert math.hypot(x, y) == pytest.approx(0.75, abs=0.03) and abs(y) < 0.012
    assert gier == pytest.approx(math.radians(2.0), abs=1e-4)


def test_nur_vorwaerts_und_nur_so_oft_wie_verlangt():
    w = welt([STELLE], start=(0.3, 0.0, 0.0))
    fahre(w, -0.1, 0.0, 6.0)                             # rückwärts darüber
    assert w.gerutscht == [] and float(w.pose[1]) == pytest.approx(0.0, abs=1e-6)
    fahre(w, 0.1, 0.0, 6.0)
    fahre(w, -0.1, 0.0, 6.0)
    fahre(w, 0.1, 0.0, 6.0)
    assert len(w.gerutscht) == 1                         # Vorgabe: einmal
    w = welt([dict(STELLE, wie_oft=2, grad=0.0)], start=(-0.2, 0.0, 0.0))
    for _ in range(3):
        fahre(w, 0.1, 0.0, 5.0)
        fahre(w, -0.1, 0.0, 5.0)
    assert len(w.gerutscht) == 2
    # neben der Strecke vorbei: nichts
    w = welt([STELLE], start=(-0.5, 1.2, 0.0))
    fahre(w, 0.1, 0.0, 8.0)
    assert w.gerutscht == []


def test_ohne_rutschen_wie_vorher():
    a, b = welt([]), welt(None)
    for w in (a, b):
        fahre(w, 0.1, 0.05, 6.0)
    assert np.array_equal(a.pose, b.pose) and a.rutschen == b.rutschen == []


def test_an_der_wand_kein_rutschen_hindurch():
    # rutscht er in die Wand, bleibt der Schritt aus (Kontakt), wie bei jeder Fahrt
    w = welt([dict(STELLE, quer_m=0.3)], start=(-0.5, 1.72, 0.0))
    fahre(w, 0.1, 0.0, 8.0)
    assert float(w.pose[1]) + 0.23 <= 2.0 + 1e-6


@pytest.mark.parametrize('falsch', [
    {}, [{'von': [0, 0]}], [dict(STELLE, nach=[0.0, -1.0])], [dict(STELLE, weg_m=0.0)],
    [dict(STELLE, quer_m='viel')], [dict(STELLE, wie_oft=0)], [dict(STELLE, tief=1)], ['x']])
def test_eintraege_streng(falsch):
    with pytest.raises(ValueError):
        st.rutschen_konfig(falsch)


def test_welt_aus_einer_anderen_karte(tmp_path):
    """karte_welt: Laser und Kontakt rechnen mit der wahren Welt."""
    def karte(name, breite):
        g = np.full((80, 80), 254, dtype=np.uint8)
        g[:4], g[-4:], g[:, :4], g[:, -4:] = 0, 0, 0, 0
        g[:, 40] = 0
        g[40 - breite:40 + breite, 40] = 254              # Tür in der Trennwand
        (tmp_path / f'{name}.pgm').write_bytes(b'P5\n80 80\n255\n' + g[::-1].tobytes())
        (tmp_path / f'{name}.yaml').write_text(
            f'image: {name}.pgm\nresolution: 0.03\norigin: [0.0, 0.0, 0.0]\nnegate: 0\n'
            'occupied_thresh: 0.65\nfree_thresh: 0.196\n')
        return str(tmp_path / f'{name}.yaml')
    eng, weit = karte('eng', 10), karte('weit', 12)
    grundriss = {'raeume': {'A': [0.12, 2.28, 0.12, 2.28]},
                 'polygone': {'A': [[0.12, 0.12], [2.28, 0.12], [2.28, 2.28], [0.12, 2.28]]}}
    frei = {}
    for name, raster in (('karte', {'karte': eng}), ('welt', {'karte': eng, 'karte_welt': weit})):
        rs._RASTER_CACHE.clear()
        w = rs.RasterWelt((1.215, 1.2, 0.0), grundriss, raster)
        frei[name] = w.koerper_freiraum((1.215, 1.2, 0.0), [])
    assert frei['welt'] - frei['karte'] == pytest.approx(0.06, abs=0.012)

"""Messung „Laserbild im Stand“ (KONZEPT 10.37, D-3): Auswertung ohne ROS.

Erfundene Wände (wie test_laserbild.py), ein nachgestellter Laser mit Rauschen."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src' / 'robot_navigation'))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src' / 'robot_navigation' / 'test'))
pytest.importorskip('scipy')

import laserbild_messen as lm  # noqa: E402
from test_laserbild import waende  # noqa: E402

STAND = (2.6, 1.3, 0.5)
STRAHLEN = 720


def scan(lage, saat, rauschen=0.004, wand=None):
    """Ein Umlauf von der Lage aus: je Strahl die nächste Wand, mit Rauschen."""
    rng = np.random.default_rng(saat)
    p = (waende() if wand is None else wand) - np.array(lage[:2])
    c, s = math.cos(-lage[2]), math.sin(-lage[2])
    x, y = c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]
    schritt = 2 * math.pi / STRAHLEN
    r = np.full(STRAHLEN, np.inf)
    fach = ((np.arctan2(y, x) + math.pi) / schritt).astype(int) % STRAHLEN
    np.minimum.at(r, fach, np.hypot(x, y))
    r = r + rng.normal(0.0, rauschen, STRAHLEN)
    roh = {'zeit': 100.0 + 0.1 * saat, 'entfernungen': [float(v) for v in r], 'entf_min': 0.05,
           'entf_max': 12.0, 'umlauf_s': 0.1, 'strahl_s': 0.1 / STRAHLEN}
    return roh, lm.punkte_aus(r, -math.pi, schritt, 0.05, 12.0, (0.0, 0.0, 0.0))


def messung(n=40, lage=STAND, **kw):
    paare = [scan(lage, i, **kw) for i in range(n)]
    return [a for a, _ in paare], [b for _, b in paare]


def still(n=50, zittern=0.0):
    rng = np.random.default_rng(7)
    return [(731.0 + rng.normal(0, zittern), -412.0 + rng.normal(0, zittern), 0.3)
            for _ in range(n)]


def test_im_stand_zittert_die_fuehrung_um_millimeter_und_faengt_den_versatz():
    scans, punkte = messung()
    b = lm.auswerten(scans, punkte, still(zittern=0.004), still())
    assert b['gueltig'], b['grund']
    la = b['laser']
    assert la['scans'] == 40 and la['rate_hz'] == pytest.approx(10.0, abs=0.01)
    assert la['strahlen'] == STRAHLEN and la['umlauf_s'] == 0.1
    assert 2.5 < la['rauschen_mm']['median'] < 5.5           # 4 mm Rauschen, wie gesetzt
    f = b['fuehrung']
    assert f['gilt_anteil'] == 1.0 and f['passt_anteil_median'] > 0.9
    assert f['bild_punkte'] >= 100 and f['scans'] == 40 - lm.BILD_SCANS
    z = f['zittern']
    assert z['vor_mm']['betrag_max'] < 5.0 and z['quer_mm']['betrag_max'] < 5.0
    assert z['dreh_grad']['betrag_max'] < 0.3 and not z['ueber_nachfuehr_grenze']
    assert len(f['fang']) == len(lm.VERSATZ)
    # bis 6 cm und 3° falsch findet die Führung auf Millimeter zurück
    for g in f['fang'][:4]:
        assert g['gilt_anteil'] == 1.0
        assert g['rest_fehler_mm_max'] < 3.0 and g['rest_fehler_grad_max'] < 0.1
    # 13 cm und 6° falsch: Die Messung nennt den Restfehler (siehe test_bekannte_grenze_...)
    grob = f['fang'][4]
    assert grob['versatz_cm'] == 12.8 and grob['rest_fehler_mm_max'] is not None
    assert b['ortung']['streuung_mm'] == pytest.approx(5.6, abs=2.0)
    assert b['odometrie']['spanne_mm'] == 0.0
    # nur Streuungen, keine Koordinaten: wo Amadeus steht (hier 731 / -412), kommt nicht vor
    roh = json.dumps(b)
    assert '731' not in roh and '412' not in roh and '"lage"' not in roh
    assert set(b['ortung']) == {'proben', 'streuung_mm', 'spanne_mm', 'dreh_streuung_grad',
                                'dreh_spanne_grad'}
    t = lm.text(b)
    assert 'gültig' in t and 'Zittern der Führung' in t and 'Fangbereich' in t


@pytest.mark.xfail(strict=True, reason='bekannte Grenze der Führung (KONZEPT 2.43): im Flur '
                   'rastet sie bei 13 cm und 6° Fehler längs der Wände falsch ein und gilt')
def test_bekannte_grenze_grober_fehler_im_flur_gilt_nicht_oder_stimmt():
    """Im Flur halten nur Türpfosten und der Raum dahinter die Richtung längs der Wände.
    Bei einer Schätzung, die 13 cm und 6° falsch ist, bleibt die Führung heute rund 11 cm
    längs des Flurs daneben und meldet trotzdem gilt. Richtig wäre: stimmt oder gilt nicht.
    Wird die Grenze behoben, schlägt dieser Test um und ist zu einem gewöhnlichen zu
    machen."""
    _scans, punkte = messung()
    grob = lm.fuehrung_auswerten(punkte)['fang'][4]
    assert grob['gilt_anteil'] == 0.0 or grob['rest_fehler_mm_max'] < 20.0


def test_grobes_rauschen_liegt_ueber_der_grenze_fuers_nachfuehren():
    scans, punkte = messung(rauschen=0.05)
    b = lm.auswerten(scans, punkte, still(), still())
    f = b['fuehrung']
    assert (f.get('zittern') is None or f['zittern']['ueber_nachfuehr_grenze']
            or f['gilt_anteil'] < 1)


def test_bewegt_waehrend_der_messung_ist_ungueltig():
    scans, punkte = messung()
    odom = still()
    odom[-1] = (odom[-1][0] + 0.02, odom[-1][1], odom[-1][2])
    b = lm.auswerten(scans, punkte, still(), odom)
    assert not b['gueltig'] and 'bewegt' in b['grund']
    assert 'UNGÜLTIG' in lm.text(b)


def test_zu_wenig_wand_oder_zu_wenige_scans():
    scans, punkte = messung(wand=waende()[:40])
    b = lm.auswerten(scans, punkte, [], still())
    assert not b['gueltig'] and 'zu dünn' in b['grund']
    assert b['ortung'] is None and 'keine Lage empfangen' in lm.text(b)
    scans, punkte = messung(n=lm.SCANS_MIN - 1)
    assert 'zu wenige Scans' in lm.auswerten(scans, punkte, [], [])['grund']


def test_grenze_fuers_nachfuehren_ist_die_des_knotens():
    pytest.importorskip('rclpy')
    from robot_navigation import tuerweg_planer as tp
    assert (lm.NACHFUEHR_M, lm.NACHFUEHR_RAD) == (tp.NACHFUEHR_M, tp.NACHFUEHR_RAD)

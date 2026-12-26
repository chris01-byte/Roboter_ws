"""tuer_messung.py: enge Türen in einer (gespielten) Aufzeichnung nachmessen.

Erfundener Gang aus test_einparken (Tür 0,62 m in der Karte); in Wirklichkeit ist sie
breiter, und die Ortung liegt daneben, wie an der Küchentür in K-6w vermutet. Kein ROS nötig:
Die Nachrichten sind einfache Objekte, den Leser ersetzt der Test.
"""
import json
import math
from pathlib import Path
import re
import sys
from types import SimpleNamespace as N

import numpy as np
import pytest

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))
sys.path.insert(0, str(REPO / 'src' / 'robot_navigation'))

import raumfahrt_messung as rm  # noqa: E402
import tuer_messung as tm  # noqa: E402

FEIN = 0.02
TUER = (3.0, 2.15)                       # Mitte des Durchgangs, Achse nach Norden


def karte():
    """Flur unten, Tür 0,62 m in der Nordwand, Raum oben (1 = belegt)."""
    b, h = int(6.0 / FEIN), int(4.6 / FEIN)
    X, Y = np.meshgrid((np.arange(b) + 0.5) * FEIN, (np.arange(h) + 0.5) * FEIN)
    d = np.zeros((h, b), dtype=np.int16)
    d[(Y < 0.1) | (Y > 4.5) | (X < 0.1) | (X > 5.9)] = 100
    d[(Y >= 2.1) & (Y <= 2.2) & ~((X >= 2.69) & (X <= 3.31))] = 100
    return d


def q_aus(gier):
    return N(x=0.0, y=0.0, z=math.sin(gier / 2), w=math.cos(gier / 2))


def stempel(t):
    return N(sec=int(t), nanosec=int(round((t - int(t)) * 1e9)))


def tf(eltern, kind, t, x, y, gier):
    return N(transforms=[N(header=N(frame_id=eltern, stamp=stempel(t)), child_frame_id=kind,
                           transform=N(translation=N(x=x, y=y), rotation=q_aus(gier)))])


def laibungen(links, rechts):
    """Laserpunkte der wirklichen Tür: Laibungen bei x = links und rechts, Wand davor."""
    y = np.arange(2.1, 2.2, 0.01)
    quer = np.arange(0.0, 1.0, 0.02)
    return np.vstack([np.column_stack((np.full_like(y, links), y)),
                      np.column_stack((np.full_like(y, rechts), y)),
                      np.column_stack((links - quer, np.full_like(quer, 2.1))),
                      np.column_stack((rechts + quer, np.full_like(quer, 2.1)))])


def scan(t, wahr, punkte, strahlen=1440):
    c, s = math.cos(-wahr[2]), math.sin(-wahr[2])
    p = punkte - np.array(wahr[:2])
    x, y = c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]
    schritt = 2 * math.pi / strahlen
    r = np.full(strahlen, np.inf)
    np.minimum.at(r, ((np.arctan2(y, x) + math.pi) / schritt).astype(int) % strahlen,
                  np.hypot(x, y))
    return N(header=N(frame_id='laser', stamp=stempel(t)), angle_min=-math.pi,
             angle_increment=schritt, ranges=list(r), range_min=0.05, range_max=12.0)


def aufnahme(bis_y=3.0, fehler=0.05, links=2.66, rechts=3.34, rutsch=0.0, steht_ab=None,
             raeder_mehr=1.0):
    """Amadeus fährt die Achse mit 0,1 m/s hinauf. ``fehler``: so weit steht er weiter rechts,
    als er glaubt. ``rutsch``: an der Schwelle rutscht er so weit nach links (unbemerkt)."""
    d = karte()
    aus = [('/map', N(info=N(width=d.shape[1], height=d.shape[0], resolution=FEIN,
                             origin=N(position=N(x=0.0, y=0.0))), data=d.ravel().tolist())),
           ('/tf_static', tf('base_link', 'laser', 0.0, 0.0, 0.0, 0.0)),
           ('/plan', N(poses=[N(pose=N(position=N(x=x, y=y))) for x, y in
                              [(0.6 + 0.05 * i, 0.6) for i in range(49)]
                              + [(3.0, 0.6 + 0.05 * i) for i in range(65)]]))]
    t, y = 100.0, 0.9
    while y < bis_y - 1e-9 or (steht_ab is not None and t < steht_ab):
        faehrt = y < bis_y - 1e-9
        v = 0.1 if faehrt else 0.0
        quer = -rutsch if y > TUER[1] else 0.0          # nach links: x kleiner
        aus += [('/tf', tf('map', 'odom', t, 0.0, 0.0, 0.0)),
                ('/tf', tf('odom', 'base_link', t, 3.0, y, math.pi / 2)),
                ('/odom', N(header=N(stamp=stempel(t)), twist=N(twist=N(
                    linear=N(x=v, y=0.0), angular=N(z=0.0))))),
                (rm.RAD_ODOM, N(header=N(stamp=stempel(t)), twist=N(twist=N(
                    linear=N(x=v * raeder_mehr, y=0.0), angular=N(z=0.0))))),
                (tm.SCAN_THEMA, scan(t, (3.0 + fehler + quer, y, math.pi / 2),
                                     laibungen(links, rechts)))]
        t, y = round(t + 0.1, 3), y + v * 0.1
    return aus


@pytest.fixture
def spiele(monkeypatch, tmp_path):
    def los(**wie):
        nachrichten = aufnahme(**wie)

        def leser(_pfad, themen):
            for k, (thema, m) in enumerate(nachrichten):
                if thema in themen:
                    yield thema, m, 100.0 + 0.001 * k
        monkeypatch.setattr(rm, '_leser', leser)
        return tm.auswerten(tmp_path)
    return los


def test_alte_regel_misst_nicht_die_heutige_schon(spiele):
    e = spiele()
    assert e['tueren'] == 1 and len(e['anfahrten']) == 1
    a = e['anfahrten'][0]
    assert a['hindurch'] is True and a['breite_m'] == pytest.approx(0.62, abs=0.03)
    # Tür je Seite 3 cm breiter, Ortung 5 cm daneben: der Rand der Lücke liegt bei 14 cm
    assert a['gemessen_neu'] > 0.9 and a['gemessen_alt'] == 0.0
    assert a['neben_karte_m'][0] == pytest.approx(0.05, abs=0.015)      # er sieht sie links
    assert a['steht_s'] == 0.0 and a['schwelle']['quer_m'] == pytest.approx(0.0, abs=0.01)
    assert a['schwelle']['raeder_m'] == pytest.approx(a['schwelle']['karte_m'], abs=0.02)


def test_breite_der_tuer_und_ob_er_gewartet_haette(spiele, monkeypatch):
    e = spiele()
    b = e['anfahrten'][0]['luecke']
    assert b['anfang_m'] == pytest.approx(0.68, abs=0.02)               # nicht die der Karte
    assert b['schmaler_m'] < 0.03 and b['haette_gewartet'] == 0
    text = tm.bericht_text(e)
    assert 'Breite der Tür laut Laser 0,6' in text and '(ab 8 cm) bei 0 von' in text
    # ab y 1,5 m steht jemand 12 cm breit an der linken Zarge
    leer = laibungen(2.66, 3.34)
    bein = np.column_stack((np.arange(2.66, 2.78, 0.01), np.full(12, 2.12)))
    echt = scan
    monkeypatch.setitem(globals(), 'scan', lambda t, wahr, _p, **k: echt(
        t, wahr, np.vstack([leer, bein]) if wahr[1] > 1.5 else leer, **k))
    b = spiele()['anfahrten'][0]['luecke']
    assert b['haette_gewartet'] > 10 and b['schmaler_m'] == pytest.approx(0.12, abs=0.03)


def test_genaue_ortung_und_tuer_wie_karte_messen_beide(spiele):
    a = spiele(fehler=0.0, links=2.69, rechts=3.31)['anfahrten'][0]
    assert a['gemessen_neu'] > 0.9 and a['gemessen_alt'] > 0.9 and a['gruende'] == {}


def test_klemme_vor_der_tuer(spiele):
    a = spiele(bis_y=1.5, steht_ab=130.0)['anfahrten'][0]
    assert a['hindurch'] is False and a['steht_s'] > 20.0
    assert a['ende_vor_mitte_m'] == pytest.approx(TUER[1] - 1.5, abs=0.04)
    assert a['schwelle'] == {}


def test_rutschen_an_der_schwelle(spiele):
    s = spiele(rutsch=0.04, raeder_mehr=1.2)['anfahrten'][0]['schwelle']
    assert s['quer_m'] == pytest.approx(0.04, abs=0.01)                 # nach links
    assert s['quer_je_s_m'] == pytest.approx(0.04, abs=0.01)
    assert s['raeder_m'] == pytest.approx(1.2 * s['karte_m'], rel=0.05)


def test_eine_seite_unsichtbar_nennt_den_grund(spiele, monkeypatch):
    nur_links = laibungen(2.66, 3.34)[:, :]
    monkeypatch.setitem(globals(), 'laibungen',
                        lambda _l, _r: nur_links[nur_links[:, 0] < 3.0])
    a = spiele()['anfahrten'][0]
    assert a['gemessen_neu'] == 0.0
    assert a['gruende'] == {'zu wenig Laserpunkte neben der Linie': a['scans']}


def test_bericht_nur_zahlen_und_json(spiele, tmp_path, monkeypatch, capsys):
    e = spiele(rutsch=0.03)
    text = tm.bericht_text(e)
    assert text.startswith(tm.STAND)
    assert 'Tür 1, laut Karte 0,64 m; hindurch' in text         # Raster 2 cm
    assert 'bis K-6w 0 %, heute' in text and 'seitlich gerutscht' in text
    assert '3.0' not in text and '2.15' not in text                     # keine Koordinaten
    (tmp_path / 'metadata.yaml').write_text('x')
    ziel = tmp_path / 'aus.json'
    assert tm.main([str(tmp_path), '--json', str(ziel)]) == 0
    assert json.loads(ziel.read_text())['anfahrten'][0]['hindurch'] is True
    assert tm.main([str(tmp_path / 'fehlt')]) == 2
    assert 'nicht fertig' in capsys.readouterr().out


def test_summe_je_klasse_von_tueren(spiele):
    eng = spiele(rutsch=0.04, raeder_mehr=1.2)['anfahrten'][0]
    klemmt = spiele(bis_y=1.5, steht_ab=130.0)['anfahrten'][0]
    breit = dict(spiele()['anfahrten'][0], breite_m=0.75)
    schmal, weit = tm.zusammen([eng, klemmt, breit])
    assert (schmal['anfahrten'], schmal['hindurch']) == (2, 1)
    assert (weit['anfahrten'], weit['hindurch']) == (1, 1)
    # Anteile nach der Zahl der Scans, Rutschen nur, wo er über die Schwelle kam
    n = eng['scans'] + klemmt['scans']
    assert schmal['scans'] == n and schmal['gemessen_alt'] < 0.03
    assert schmal['gemessen_neu'] == pytest.approx(
        (eng['gemessen_neu'] * eng['scans'] + klemmt['gemessen_neu'] * klemmt['scans']) / n)
    assert schmal['quer_m'] == [pytest.approx(0.04, abs=0.01)] * 2
    assert schmal['raeder_zu_viel_m'] == pytest.approx(0.08, abs=0.03)
    # wie viele Scans er gewartet hätte, als Anteil
    a = dict(eng, luecke=dict(eng['luecke'], haette_gewartet=eng['scans'] // 2))
    assert tm.zusammen([a])[0]['haette_gewartet'] == pytest.approx(0.5, abs=0.02)
    # eine lange Klemme mit jemandem in der Tür: Der Anteil über alle Scans kippt, der Median
    # je Anfahrt nicht (daran hängt im Auftrag, ob gefahren wird)
    lang = dict(eng, scans=20 * eng['scans'], gemessen_neu=0.1,
                luecke=dict(eng['luecke'], haette_gewartet=20 * eng['scans']))
    s = tm.zusammen([eng, lang, eng])[0]
    assert s['haette_gewartet'] > 0.9 and s['gemessen_neu'] < 0.2
    assert s['je_anfahrt_gewartet'] == 0 and s['je_anfahrt_neu'] == eng['gemessen_neu'] > 0.9
    assert re.search(r'je Anfahrt im Mittel \(Median\) heute \d+ % gemessen, „dort steht etwas“ '
                     r'bei 0,0 %', tm.zusammen_text([s]))
    text = tm.zusammen_text([schmal, weit])
    assert 'Zusammen, Türen unter 0,72 m laut Karte: 2 Anfahrt(en), 1 hindurch' in text
    assert 'Türen ab 0,72 m laut Karte: 1 Anfahrt(en), 1 hindurch' in text
    assert re.search(r'gerutscht im Mittel \(Median\) [34],\d cm, höchstens [34],\d cm', text)
    # an keiner Tür über die Schwelle gekommen: keine Zahl statt null
    assert 'gerutscht' not in tm.zusammen_text(tm.zusammen([klemmt]))
    assert tm.zusammen([]) == [] and tm.zusammen_text([]) == ''


def test_mehrere_aufzeichnungen_mit_summe(spiele, tmp_path, capsys):
    spiele()
    ordner = [tmp_path / n / 'aufz' for n in ('lauf1', 'lauf2', 'laeuft_noch')]
    for o in ordner:
        o.mkdir(parents=True)
    for o in ordner[:2]:
        (o / 'metadata.yaml').write_text('x')
    ziel = tmp_path / 'aus.json'
    assert tm.main([str(o) for o in ordner] + ['--json', str(ziel)]) == 2   # eine fehlt
    text = capsys.readouterr().out
    assert '== Aufzeichnung 2 von 3: ' in text and 'lauf2/aufz' in text
    assert str(tmp_path) not in text                                    # kein ganzer Pfad
    assert text.count(tm.STAND) == 2 and 'nicht fertig' in text
    assert 'Zusammen, Türen unter 0,72 m laut Karte: 2 Anfahrt(en), 2 hindurch' in text
    e = json.loads(ziel.read_text())
    assert len(e['aufzeichnungen']) == 2 and e['zusammen'][0]['hindurch'] == 2


def test_ohne_karte_oder_wege_ein_fehler(monkeypatch, tmp_path):
    monkeypatch.setattr(rm, '_leser', lambda *_a: iter(()))
    e = tm.auswerten(tmp_path)
    assert 'fehlen' in e['fehler'] and 'FEHLER' in tm.bericht_text(e)

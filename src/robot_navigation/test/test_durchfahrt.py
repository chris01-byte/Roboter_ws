"""Angelernte Durchfahrt (KONZEPT 10.37): Regel ohne ROS.

Erfundene Raster, keine Wohnungsdaten. Grundriss wie in test_einparken, mit einem
Flur von 2 m (y 0,1..2,1) und einer Tür bei x 3,0 in der Nordwand. Die Lehrfahrt
geht den Flur entlang nach Osten, im Bogen nach links in die Tür und nach Norden
hindurch."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from robot_navigation import durchfahrt as df  # noqa: E402
from robot_navigation import einparken as ep  # noqa: E402
from robot_navigation import haltepunkt as hp  # noqa: E402
from test_einparken import TUER_X, flur, plan, setze, weg_um_die_ecke  # noqa: E402
from test_haltepunkt import halt, stelle_im_flur  # noqa: E402
from test_tuerweg import karte  # noqa: E402

NORD = math.pi / 2
Y0 = 1.2
X0 = 1.4


def breiter_flur(**kw):
    return flur(flur_von=0.1, groesse=(6.0, 4.0), **kw)


def lehrfahrt(y0=Y0, radius=0.5, x0=X0, ende_y=3.2, quer=0.0, schritt=0.01, zittern=0.0):
    """Roh aufgenommene Lagen (x, y, gier): nach Osten, Linksbogen, nach Norden."""
    lagen = []
    xb = TUER_X + quer - radius
    for x in np.arange(x0, xb, schritt):
        lagen.append([x, y0, 0.0])
    for th in np.arange(0.0, NORD, schritt / radius):
        lagen.append([xb + radius * math.sin(th), y0 + radius - radius * math.cos(th), th])
    for y in np.arange(y0 + radius, ende_y + 1e-9, schritt):
        lagen.append([TUER_X + quer, y, NORD])
    if zittern:
        rng = np.random.default_rng(3)
        for lg in lagen[5:-5]:
            t = rng.uniform(-zittern, zittern)
            lg[0] -= t * math.sin(lg[2])
            lg[1] += t * math.cos(lg[2])
    return [[float(v) for v in lg] for lg in lagen]


def fahrt(lagen=None, kennung='d1'):
    return df.vorbereiten({'id': kennung, 'name': 'Tür', 'lagen': lagen or lehrfahrt()})


# --- Aufbereiten ---------------------------------------------------------------------

def test_aufbereiten_gleicher_abstand_enden_und_blick():
    weg = df.aufbereiten(lehrfahrt())
    p = np.asarray(weg)
    schritte = np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1]))
    assert schritte.max() < df.ABSTAND_M + 0.003 and schritte.min() > df.ABSTAND_M - 0.008
    assert weg[0][:2] == pytest.approx((X0, Y0), abs=1e-3)
    assert weg[-1][:2] == pytest.approx((TUER_X, 3.2), abs=1e-2)
    assert weg[0][2] == pytest.approx(0.0, abs=0.02)         # Blick längs des Wegs
    assert weg[-1][2] == pytest.approx(NORD, abs=0.02)
    assert df.laenge_m(weg) == pytest.approx(1.1 + 0.5 * NORD + 1.5, abs=0.05)


def test_aufbereiten_glaettet_das_zittern_der_hand():
    """±1 cm Zittern quer: Der aufbereitete Weg liegt höchstens 6 mm neben dem ruhigen."""
    ruhig = np.asarray(df.aufbereiten(lehrfahrt()))[:, :2]
    zittrig = np.asarray(df.aufbereiten(lehrfahrt(zittern=0.01)))[:, :2]
    weit = [np.hypot(ruhig[:, 0] - x, ruhig[:, 1] - y).min() for x, y in zittrig]
    assert max(weit) < 0.006
    # ohne Glätten wäre es das volle Zittern
    roh = np.asarray(lehrfahrt(zittern=0.01))[:, :2]
    assert max(np.hypot(ruhig[:, 0] - x, ruhig[:, 1] - y).min() for x, y in roh) > 0.008


def test_aufbereiten_stillstand_und_drehen_auf_der_stelle_fallen_weg():
    lagen = lehrfahrt()
    steht = [[X0, Y0, 0.0]] * 50 + lagen                     # wartet am Anfang
    assert len(df.aufbereiten(steht)) == len(df.aufbereiten(lagen))
    assert df.aufbereiten([[1.0, 1.0, 0.1 * k] for k in range(40)]) == []     # nur gedreht
    assert df.aufbereiten([]) == [] and df.aufbereiten([[1.0, 1.0, 0.0]]) == []


def test_rueckwaerts_anteil():
    assert df.rueckwaerts_anteil(lehrfahrt()) == 0.0
    hin = [[1.0 + 0.01 * k, 1.0, 0.0] for k in range(100)]
    zurueck = [[2.0 - 0.01 * k, 1.0, 0.0] for k in range(1, 51)]   # Blick bleibt nach Osten
    assert df.rueckwaerts_anteil(hin + zurueck) == pytest.approx(1 / 3, abs=0.02)


# --- Prüfen --------------------------------------------------------------------------

def test_gute_durchfahrt_mit_zahlen():
    g = karte(breiter_flur())
    r = df.pruefen(g, fahrt())
    assert r['urteil'] == df.GUT, r
    assert r['laenge_m'] == pytest.approx(3.39, abs=0.05)
    assert r['radius_min_m'] == pytest.approx(0.5, abs=0.08)
    # Tür 0,70 m, Kontur 0,46 m: 12 cm je Seite (Karte auf 5 cm)
    assert 0.07 <= r['engste_m'] <= 0.13
    assert 1.5 <= r['engste_bei_m'] <= 2.7                   # in der Tür
    assert r['anfang_platz_m'] >= ep.DREH_RADIUS_M and r['ende_platz_m'] >= df.ENDE_PLATZ_M
    assert 'engste Stelle' in r['grund']


@pytest.mark.parametrize('lagen, urteil', [
    (lehrfahrt(x0=2.3, ende_y=1.75, radius=0.5)[:45], df.ZU_KURZ),
    ([[0.5 + 0.01 * k, 1.2, 0.0] for k in range(520)]
     + [[5.7 - 0.01 * k, 1.0, math.pi] for k in range(520)], df.ZU_LANG),
    (lehrfahrt(radius=0.15), df.KURVE),
    (lehrfahrt(quer=0.20), df.STREIFT),                      # 20 cm neben der Türmitte
    (lehrfahrt(y0=0.5, radius=0.5), df.ANFANG_ENG),          # Anfang 0,4 m vor der Wand
])
def test_untaugliche_durchfahrt(lagen, urteil):
    r = df.pruefen(karte(breiter_flur()), fahrt(lagen))
    assert r['urteil'] == urteil, r
    assert r['grund']


def test_ende_im_engen_tuerrahmen_gilt_nicht():
    """Tür 0,60 m, die Aufnahme endet im Rahmen: Dort hat der Planer (Kreis 0,28 m)
    keinen Platz für die Weiterfahrt."""
    g = karte(breiter_flur(breite_tuer=0.60))
    assert df.pruefen(g, fahrt(lehrfahrt(ende_y=2.15)))['urteil'] == df.ENDE_ENG
    assert df.pruefen(g, fahrt())['urteil'] == df.GUT          # dahinter beendet: gut


def test_rueckwaerts_gefahren_gilt_nicht():
    lagen = lehrfahrt()
    k = len(lagen) // 3                                       # 15 cm zurück, dann weiter
    zurueck = [[lagen[k][0] - 0.01 * i, lagen[k][1], 0.0] for i in range(1, 16)]
    mit = lagen[:k + 1] + zurueck + zurueck[::-1] + lagen[k:]
    assert df.pruefen(karte(breiter_flur()), fahrt(mit))['urteil'] == df.RUECKWAERTS


def test_auf_der_stelle_gedreht_ist_eine_zu_enge_kurve():
    """Den Flur entlang, vor der Tür auf der Stelle nach Norden gedreht, hindurch."""
    lagen = ([[X0 + 0.01 * k, Y0, 0.0] for k in range(161)]
             + [[TUER_X, Y0, 0.05 * k] for k in range(1, 32)]
             + [[TUER_X, Y0 + 0.01 * k, NORD] for k in range(1, 201)])
    assert df.pruefen(karte(breiter_flur()), fahrt(lagen))['urteil'] == df.KURVE


def test_engste_stelle_misst_die_kontur_nicht_den_mittelpunkt():
    g = karte(breiter_flur(breite_tuer=0.60))
    eng, wo = df.engste_stelle(g, fahrt()['weg'])
    assert 0.02 <= eng <= 0.08                               # (0,60 - 0,46) / 2 = 7 cm
    assert df.weg_frei(g, None, fahrt()['weg'])
    assert not df.weg_frei(karte(breiter_flur(breite_tuer=0.40)), None, fahrt()['weg'])


# --- Zuordnung, Etappe, unterwegs ------------------------------------------------------

def test_zuordnen_nach_ort_richtung_und_rand():
    g, st = stelle_im_flur(breiter_flur())
    gut = fahrt()
    assert df.zuordnen([gut], st)['id'] == 'd1'
    # Gegenrichtung: derselbe Weg rückwärts gelesen
    gegen = df.vorbereiten({'id': 'g', 'lagen': [[x, y, hp.winkel(t + math.pi)]
                                                 for x, y, t in lehrfahrt()[::-1]]})
    assert df.zuordnen([gegen], st) is None
    # 20 cm an der Mitte vorbei: nicht (die Regel prüft hier nur den Ort)
    assert df.zuordnen([fahrt(lehrfahrt(quer=0.20))], st) is None
    # endet kurz hinter der Mitte: die Engstelle liegt nicht mitten auf dem Weg
    assert df.zuordnen([fahrt(lehrfahrt(ende_y=st['mitte'][1] + 0.1))], st) is None
    # mehrere: die nähere
    beide = [fahrt(lehrfahrt(quer=0.10), 'daneben'), fahrt(kennung='mittig')]
    assert df.zuordnen(beide, st)['id'] == 'mittig'
    assert df.zuordnen([], st) is None


def test_etappe_endet_am_anfang_und_traegt_den_weg():
    g, st = stelle_im_flur(breiter_flur())
    park, grund = df.etappe(g, None, fahrt(), st, (0.5, 0.8))
    assert grund == '' and park['durchfahrt'] == 'd1'
    assert park['park'] == pytest.approx((X0, Y0), abs=1e-3)
    assert park['achse'] == pytest.approx((1.0, 0.0), abs=0.02)       # Blick am Anfang
    assert park['hinter'] == pytest.approx((TUER_X, 3.2), abs=0.01)   # Ende des Wegs
    assert park['mitte'] == pytest.approx(st['mitte']) and len(park['weg']) > 100
    assert park['einfahrt'] is None


def test_etappe_nicht_aus_der_durchfahrt_heraus_und_nicht_mit_hindernis():
    g, st = stelle_im_flur(breiter_flur())
    d1 = fahrt()
    mitten_drin = d1['weg'][60][:2]
    assert df.etappe(g, None, d1, st, mitten_drin) == (None, 'Start in der Durchfahrt')
    # am Anfang selbst (er steht schon dort): gilt
    assert df.etappe(g, None, d1, st, (X0 + 0.02, Y0))[0] is not None
    # weit neben dem Weg: gilt
    assert df.etappe(g, None, d1, st, (4.5, 0.6))[0] is not None
    k = np.zeros_like(breiter_flur())
    setze(k, 2.2, 2.3, 1.15, 1.25, 100)                       # Kiste auf dem Weg im Flur
    assert df.etappe(g, karte(k), d1, st, (0.5, 0.8)) == (
        None, 'neues Hindernis in der Durchfahrt')
    assert df.etappe(g, None, fahrt(lehrfahrt(quer=0.20)), st, (0.5, 0.8)) == (
        None, f'Durchfahrt {df.STREIFT}')


def test_noch_unterwegs_und_rest():
    weg = fahrt()['weg']
    k = df.noch_unterwegs(weg[80][:2], weg)
    assert k == 80
    assert df.noch_unterwegs((weg[80][0] + 0.2, weg[80][1]), weg) is not None
    assert df.noch_unterwegs((weg[80][0] + 0.5, weg[80][1]), weg) is None         # daneben
    assert df.noch_unterwegs(weg[-1][:2], weg) is None        # am Ende: gefahren
    assert df.noch_unterwegs(weg[-2][:2], weg) is None
    rest = df.rest_ab(weg[80][:2], weg)
    assert rest[0] == weg[80 - int(round(df.ZURUECK_M / df.ABSTAND_M))]
    assert rest[-1] == weg[-1]
    assert df.rest_ab(weg[1][:2], weg)[0] == weg[0]


# --- Ablage --------------------------------------------------------------------------

ABDRUCK = 'ab' * 32


def test_ablage_hin_und_zurueck(tmp_path):
    pfad = df.datei_fuer(tmp_path, ABDRUCK)
    assert df.laden(pfad, ABDRUCK) == []
    df.speichern(pfad, ABDRUCK, [{'id': 'kueche-hinein', 'name': 'Küche hinein',
                                  'lagen': lehrfahrt(), 'weg': 'wird nicht gespeichert'}])
    gelesen = df.laden(pfad, ABDRUCK)
    assert [e['id'] for e in gelesen] == ['kueche-hinein']
    assert gelesen[0]['name'] == 'Küche hinein'
    assert len(gelesen[0]['weg']) > 100 and gelesen[0]['rueckwaerts'] == 0.0
    assert df.pruefen(karte(breiter_flur()), gelesen[0])['urteil'] == df.GUT
    assert not pfad.with_name(pfad.name + '.neu').exists()
    with pytest.raises(hp.AblageFehler, match='anderen Karte'):
        df.laden(pfad, 'cd' * 32)


def test_ablage_lehnt_fehlerhaftes_ab(tmp_path):
    pfad = tmp_path / f'{ABDRUCK}.json'
    gut = {'id': 'a', 'lagen': lehrfahrt()}
    falsch = [dict(gut, id='mit leerzeichen'), dict(gut, lagen=[[0.0, 0.0, 0.0]]),
              dict(gut, lagen=[[0.0, 0.0], [1.0, 0.0]]),
              dict(gut, lagen=[[0.0, 0.0, 0.0], [float('nan'), 0.0, 0.0]]),
              dict(gut, lagen=[[0.0, 0.0, 0.0], [1.0, 0.0, 4.0]]),
              dict(gut, lagen=[[0.0, 0.0, 0.0]] * (df.LAGEN_MAX + 1)),
              dict(gut, name='x' * 61), 'kein Objekt']
    for eintrag in falsch:
        with pytest.raises(hp.AblageFehler):
            df.speichern(pfad, ABDRUCK, [eintrag])
    with pytest.raises(hp.AblageFehler, match='einmal'):
        df.speichern(pfad, ABDRUCK, [gut, gut])
    pfad.write_text('{"schema": "anders"}', encoding='utf-8')
    with pytest.raises(hp.AblageFehler, match='Schema'):
        df.laden(pfad, ABDRUCK)
    # gerundet knapp über π (wie aus der App): zurückgeführt
    nah = df.eintrag_pruefen(dict(gut, lagen=[[0.0, 0.0, 3.1416], [1.0, 0.0, -3.1416]]))
    assert all(-math.pi <= lg[2] <= math.pi for lg in nah['lagen'])


def test_ablage_mit_laserbild(tmp_path):
    """Stufe D-2: Das Laserbild vom Anlernen liegt bei der Durchfahrt; ohne (oder zu
    dünn) fährt Amadeus nach der Lokalisierung allein."""
    from robot_navigation import laserbild as lb
    pfad = df.datei_fuer(tmp_path, ABDRUCK)
    punkte = [[0.02 * k, 2.1 + 0.001 * (k % 3)] for k in range(300)]
    df.speichern(pfad, ABDRUCK, [{'id': 'mit', 'lagen': lehrfahrt(), 'laserbild': punkte},
                                 {'id': 'ohne', 'lagen': lehrfahrt()},
                                 {'id': 'duenn', 'lagen': lehrfahrt(), 'laserbild': punkte[:20]}])
    mit, ohne, duenn = df.laden(pfad, ABDRUCK)
    assert isinstance(mit['bild'], lb.Bild) and len(mit['bild'].punkte) == 300
    assert mit['laserbild'][5] == pytest.approx(punkte[5], abs=1e-3)
    assert ohne['bild'] is None and 'laserbild' not in ohne
    assert duenn['bild'] is None
    # die Etappe reicht das Bild an den Knoten weiter, der Stand nennt es nicht
    g, st = stelle_im_flur(breiter_flur())
    park, _ = df.etappe(g, None, mit, st, (0.5, 0.8))
    assert park['bild'] is mit['bild'] and 'bild' not in ep.als_liste(park)
    for falsch in ([[0.0, 0.0, 0.0]], [[0.0, float('inf')]], 'punkte', [[True, 0.0]],
                   [[0.0, 0.0]] * (lb.BILD_PUNKTE_MAX + 1)):
        with pytest.raises(hp.AblageFehler, match='laserbild'):
            df.speichern(pfad, ABDRUCK, [{'id': 'x', 'lagen': lehrfahrt(), 'laserbild': falsch}])


# --- Im Einparken ----------------------------------------------------------------------

def _plan(d, **kw):
    start = (0.6, 1.2)
    return plan(d, weg=weg_um_die_ecke(start=start, flur_mitte=1.2), start=start, **kw)


def test_einparken_endet_am_anfang_der_durchfahrt():
    d = breiter_flur()
    teile, befund, park = _plan(d, durchfahrten=[fahrt()])
    assert park['durchfahrt'] == 'd1' and park['weg']
    assert park['park'] == pytest.approx((X0, Y0), abs=1e-3)
    assert teile == [('planer', None, park['park'])]
    assert befund[0]['durchfahrt'] == 'd1' and 'durchfahrt_grund' not in befund[0]
    # ohne: wie bisher
    _t, _b, ohne = _plan(d)
    assert ohne is None or 'durchfahrt' not in ohne


def test_durchfahrt_geht_dem_haltepunkt_vor_und_faellt_auf_ihn_zurueck():
    d = breiter_flur()
    h = [halt(y=1.5)]
    _t, befund, park = _plan(d, durchfahrten=[fahrt()], haltepunkte=h)
    assert park.get('durchfahrt') == 'd1' and not park.get('haltepunkt')
    # untaugliche Durchfahrt: der Befund nennt den Grund, es gilt der Haltepunkt
    _t, befund, park = _plan(d, durchfahrten=[fahrt(lehrfahrt(quer=0.12))], haltepunkte=h)
    assert befund[0]['durchfahrt'] == 'd1'
    assert befund[0]['durchfahrt_grund'] == f'Durchfahrt {df.STREIFT}'
    assert park['haltepunkt'] == 'h1' and not park.get('durchfahrt')
    # ausgeschlossene Tür (der Knoten fand die Ankunft nicht frei)
    _t, befund, park = _plan(d, durchfahrten=[fahrt()],
                             ausschliessen=[tuple(befund[0]['mitte'])])
    assert park is None and befund[0]['durchfahrt_grund'] == 'Ankunft am Anfang nicht frei'


def test_einparken_plan_setzt_die_angelernte_etappe_nicht_selbst():
    """Den Weg hindurch setzt der Knoten (eigene Etappe); mit dem Park einer Durchfahrt
    als geparkt plant die Regel wie ohne."""
    d = breiter_flur()
    _t, _b, park = _plan(d, durchfahrten=[fahrt()])
    teile, _b, _p = _plan(d, durchfahrten=[fahrt()], geparkt=park)
    assert all(t[0] != 'gerade' for t in teile)


def test_stand_nennt_den_angelernten_weg_nur_mit_seiner_laenge():
    g, st = stelle_im_flur(breiter_flur())
    park, _ = df.etappe(g, None, fahrt(), st, (0.5, 0.8))
    stand = ep.als_liste(park)
    assert 'weg' not in stand and stand['wegpunkte'] == len(park['weg'])
    assert stand['durchfahrt'] == 'd1' and stand['einfahrt'] is None
    import json
    json.dumps(stand)


def test_befund_text_nennt_die_durchfahrt():
    pytest.importorskip('rclpy')
    from robot_navigation import tuerweg_planer as tp
    text = tp.befund_text([
        {'breite_m': 0.62, 'park': [0, 0], 'durchfahrt': 'kueche'},
        {'breite_m': 0.61, 'park': [0, 0], 'durchfahrt': 'bad', 'haltepunkt': 'h',
         'durchfahrt_grund': 'Durchfahrt streift'}])
    assert text == ('0,62 m Durchfahrt kueche; '
                    '0,61 m Haltepunkt h (Durchfahrt bad: Durchfahrt streift)')


# --- Vorschau des Schutzes (Anlernen, KONZEPT 10.37) ----------------------------------

def _mit_bild(**kw):
    """Aufbereitete Lehrfahrt mit dem Laserbild der erfundenen Wände (test_laserbild:
    dieselbe Tür, dahinter ein Raum, dessen Nordwand die Karte hier nicht kennt)."""
    from test_laserbild import waende
    return df.vorbereiten({'id': 'd1', 'name': 'Tür', 'lagen': lehrfahrt(**kw),
                           'laserbild': [[float(x), float(y)] for x, y in waende()]})


def test_vorschau_mittig_und_gerade_haelt_der_schutz_nicht():
    urteil = df.pruefen(karte(breiter_flur()), _mit_bild())
    assert urteil['urteil'] == df.GUT
    schutz = urteil['schutz']
    assert schutz['monitor_bei_m'] is None and schutz['regler_bei_m'] is None
    assert schutz['monitor_m'] == 0.0 and schutz['regler_m'] == 0.0
    assert schutz['hinweis'] == ''
    assert schutz['engste_m'] == pytest.approx(0.12, abs=0.01)      # Tür 0,70 m, Kontur 0,46 m


def test_vorschau_dicht_an_der_zarge_haelt_der_regler():
    """8 cm neben der Mitte: laut Karte passt es (gut), aber die Zarge ist näher als
    Polster und ein Feld der Kostenkarte, dort hielte der Regler an."""
    urteil = df.pruefen(karte(breiter_flur()), _mit_bild(quer=0.08))
    assert urteil['urteil'] == df.GUT
    schutz = urteil['schutz']
    assert schutz['monitor_bei_m'] is None
    assert schutz['regler_bei_m'] == pytest.approx(2.0, abs=0.1)    # an der Tür
    assert schutz['regler_m'] > 0.3 and schutz['engste_m'] <= df.VORSCHAU_REGLER_M
    assert 'der Regler hielte an' in schutz['hinweis']
    assert 'Kollisionsmonitor' not in schutz['hinweis']
    assert 'gerade und mittig' in schutz['hinweis']
    # ein Zentimeter mittiger als die Grenze: kein Hinweis mehr
    frei = df.pruefen(karte(breiter_flur()), _mit_bild(quer=0.35 - hp.KONTUR_HALB_M
                                                       - df.VORSCHAU_REGLER_M - 0.015))['schutz']
    assert frei['regler_bei_m'] is None and frei['hinweis'] == ''


def test_vorschau_wand_im_haltebereich_haelt_der_kollisionsmonitor():
    """Der Weg endet 38 cm vor einer Wand, die nur der Laser sah: Sie liegt im
    Haltebereich vor Amadeus (bis 0,43 m), der Kollisionsmonitor hielte kurz vor dem Ende."""
    durch = _mit_bild(ende_y=3.62)
    urteil = df.pruefen(karte(breiter_flur()), durch)
    assert urteil['urteil'] == df.GUT                               # die Karte kennt die Wand nicht
    schutz = urteil['schutz']
    lang = df.laenge_m(durch['weg'])
    assert schutz['regler_bei_m'] is None
    assert schutz['monitor_bei_m'] == pytest.approx(lang - 0.05, abs=0.04)
    assert 0.0 < schutz['monitor_m'] <= 0.10
    assert 'Kollisionsmonitor hielte an' in schutz['hinweis']
    # ein einzelner Punkt (Rauschen) löst nichts aus, ab VORSCHAU_PUNKTE_MIN schon
    from robot_navigation import laserbild as lb
    fern = np.column_stack((np.linspace(10.0, 14.0, lb.BILD_PUNKTE_MIN),
                            np.full(lb.BILD_PUNKTE_MIN, 9.0)))
    weg = [[0.0, 0.0, 0.0], [df.ABSTAND_M, 0.0, 0.0]]
    for n, erwartet in ((df.VORSCHAU_PUNKTE_MIN - 1, None), (df.VORSCHAU_PUNKTE_MIN, 0.0)):
        vorn = np.column_stack((np.full(n, 0.37), np.linspace(-0.1, 0.1, n)))
        bild = lb.Bild(np.vstack([fern, vorn]))
        assert df.schutz_vorschau(weg, bild)['monitor_bei_m'] == erwartet


def test_vorschau_nur_mit_laserbild_und_gutem_urteil():
    ohne = df.pruefen(karte(breiter_flur()), fahrt())
    assert ohne['urteil'] == df.GUT and 'schutz' not in ohne
    streift = df.pruefen(karte(breiter_flur()), _mit_bild(quer=0.14))
    assert streift['urteil'] == df.STREIFT and 'schutz' not in streift

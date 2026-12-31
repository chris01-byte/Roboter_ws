"""Neigung der Kamera aus Tiefenbildern messen (künstliche Räume mit bekannter Neigung)."""
import io
import math

import numpy as np
import pytest
from PIL import Image

import neigung_messen as nm
from lotse.blickrunde import Blickrunde, schreibe_runde
from lotse.geometrie import (KAMERA_NEIGUNG_HAUPTLINIE_RAD, Kamera, drehung_z,
                             kamera_montage, lidar_montage)

# Wie das Tiefenbild am Roboter: 320 x 180, waagerecht 63,9° (gemessen 21.11.2026)
KAMERA = Kamera.aus_oeffnungswinkel(320, 180, 63.9)


def tiefe_im_raum(montage, kamera=KAMERA, rauschen=0.01, saat=1,
                  raum=(-2.5, 3.0, -1.8, 2.2, 2.5), schrank=True):
    """Tiefe (m) in einem Quaderraum mit Boden, Decke und einem Schrank davor."""
    x0, x1, y0, y1, decke = raum
    v, u = np.mgrid[0:kamera.hoehe, 0:kamera.breite].astype(float)
    strahl = np.stack([(u - kamera.cx) / kamera.fx, (v - kamera.cy) / kamera.fy,
                       np.ones_like(u)], axis=-1)
    r, o = montage[:3, :3], montage[:3, 3]
    d = strahl @ r.T                         # Richtung im Bodenrahmen, Länge zu z_kamera = 1
    t = np.full(u.shape, np.inf)
    flaechen = [(0, x0), (0, x1), (1, y0), (1, y1), (2, 0.0), (2, decke)]
    for achse, wert in flaechen:
        with np.errstate(divide='ignore', invalid='ignore'):
            tt = (wert - o[achse]) / d[..., achse]
        treffer = o + tt[..., None] * d
        drin = ((tt > 1e-6) & (treffer[..., 0] >= x0 - 1e-6) & (treffer[..., 0] <= x1 + 1e-6)
                & (treffer[..., 1] >= y0 - 1e-6) & (treffer[..., 1] <= y1 + 1e-6)
                & (treffer[..., 2] >= -1e-6) & (treffer[..., 2] <= decke + 1e-6))
        t = np.where(drin & (tt < t), tt, t)
    if schrank:   # Schrankfront 1,8 m vor dem Roboter, 1,2 m breit, 1,9 m hoch
        with np.errstate(divide='ignore', invalid='ignore'):
            tt = (1.8 - o[0]) / d[..., 0]
        treffer = o + tt[..., None] * d
        drin = ((tt > 1e-6) & (np.abs(treffer[..., 1] - 0.9) <= 0.6)
                & (treffer[..., 2] >= 0) & (treffer[..., 2] <= 1.9))
        t = np.where(drin & (tt < t), tt, t)
    rng = np.random.default_rng(saat)
    return t * (1.0 + rauschen * rng.standard_normal(t.shape))


def als_png(tiefe_m):
    puffer = io.BytesIO()
    mm = np.clip(np.nan_to_num(tiefe_m * 1000.0, posinf=0.0), 0, 65535).astype(np.uint16)
    Image.fromarray(mm).save(puffer, format='PNG')
    return puffer.getvalue()


def mit_seite(montage, seite_grad):
    """Verkippung zur Seite: um die Blickachse drehen."""
    a = math.radians(seite_grad)
    c, s = math.cos(a), math.sin(a)
    montage = montage.copy()
    montage[:3, :3] = montage[:3, :3] @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return montage


def schaetzung(montage, **kw):
    gefunden = nm.ebenen(tiefe_im_raum(montage, **kw), KAMERA)
    return nm.neigung_schaetzen(np.array([g[0] for g in gefunden]),
                                np.array([g[1] for g in gefunden], dtype=float))


@pytest.mark.parametrize('neigung_grad, seite_grad, gier_grad', [
    (0.0, 0.0, 0.0), (18.94, 0.0, 0.0), (5.0, 0.0, 0.0), (-3.0, 0.0, 0.0),
    (0.0, 2.0, 40.0), (5.0, -1.5, 40.0), (0.0, 0.0, 40.0)])
def test_neigung_aus_einem_tiefenbild(neigung_grad, seite_grad, gier_grad):
    """1 % Rauschen der Tiefe; mit Blick in eine Ecke (40°) sind Wände von der Seite
    zu sehen, dann ist auch die Verkippung zur Seite bestimmt."""
    montage = mit_seite(kamera_montage(neigung_rad=math.radians(neigung_grad),
                                       gier_rad=math.radians(gier_grad)), seite_grad)
    e = schaetzung(montage)
    assert e['deutlich']
    assert e['neigung_grad'] == pytest.approx(neigung_grad, abs=0.5)
    if gier_grad:
        assert abs(e['seite_grad']) == pytest.approx(abs(seite_grad), abs=0.5)
    else:
        assert e['seite_grad'] is None          # nur Wände von vorn


def test_auch_mit_starkem_rauschen_innerhalb_der_urteilsgrenze():
    for neigung in (0.0, 18.94):
        e = schaetzung(kamera_montage(neigung_rad=math.radians(neigung)), rauschen=0.03)
        assert e['neigung_grad'] == pytest.approx(neigung, abs=nm.PASST_GRAD)


def test_waagerecht_und_alt_lassen_sich_klar_unterscheiden():
    e = schaetzung(kamera_montage())
    assert e['anteil_waagerecht'] > e['anteil_alt'] + 0.5
    assert nm.urteil(e).startswith('passt zu waagerecht')
    e = schaetzung(kamera_montage(neigung_rad=KAMERA_NEIGUNG_HAUPTLINIE_RAD))
    assert e['anteil_alt'] > e['anteil_waagerecht'] + 0.5
    assert nm.urteil(e).startswith('passt zur alten Neigung 18,94°')
    e = schaetzung(kamera_montage(neigung_rad=math.radians(9.0)))
    assert nm.urteil(e).startswith('weder waagerecht noch 18,94°, sondern 9,0°')


def test_eine_einzelne_wand_von_vorn_reicht_fuer_die_neigung():
    tiefe = tiefe_im_raum(kamera_montage(neigung_rad=math.radians(4.0)), schrank=False,
                          raum=(-2.5, 2.0, -9.0, 9.0, 9.0))
    gefunden = nm.ebenen(tiefe, KAMERA)
    e = nm.neigung_schaetzen(np.array([g[0] for g in gefunden]),
                             np.array([g[1] for g in gefunden], dtype=float))
    assert e['neigung_grad'] == pytest.approx(4.0, abs=0.5)
    assert e['seite_grad'] is None


def ebenen_einer_wand(neigung_grad, wand_grad, anzahl=1, gewicht=1000.0):
    """Richtungen einer senkrechten Wand, die ``wand_grad`` neben der Blickrichtung
    steht, im Kamerarahmen einer um ``neigung_grad`` geneigten Kamera."""
    r = kamera_montage(neigung_rad=math.radians(neigung_grad))[:3, :3]
    a = math.radians(wand_grad)
    n = r.T @ np.array([math.cos(a), math.sin(a), 0.0])
    return np.tile(n, (anzahl, 1)), np.full(anzahl, gewicht)


@pytest.mark.parametrize('wand_grad', [0.0, 40.0, 60.0, 75.0])
def test_eine_einzige_wandrichtung_gibt_keine_falsche_seite(wand_grad):
    """Gegenprüfung 28.11.2026: Zeigen alle Ebenen in dieselbe Richtung, lieferte die
    gemeinsame Suche ein eindeutiges, aber falsches Paar (bei 18,94° auch
    „passt zu waagerecht“). Jetzt: Neigung richtig, Seite nicht bestimmt."""
    richtungen, gewichte = ebenen_einer_wand(18.94, wand_grad, anzahl=5)
    e = nm.neigung_schaetzen(richtungen, gewichte)
    assert e['neigung_grad'] == pytest.approx(18.94, abs=0.1)
    assert e['seite_grad'] is None
    assert nm.urteil(e).startswith('passt zur alten Neigung')


def test_nur_waende_von_der_seite_sind_nicht_bestimmbar():
    richtungen, gewichte = ebenen_einer_wand(18.94, 90.0, anzahl=5)
    e = nm.neigung_schaetzen(richtungen, gewichte)
    assert not e['bestimmt']
    assert nm.urteil(e).startswith('nicht bestimmbar')


def test_zwei_wandrichtungen_bestimmen_auch_die_seite():
    a, ga = ebenen_einer_wand(5.0, 0.0)
    b, gb = ebenen_einer_wand(5.0, 70.0)
    e = nm.neigung_schaetzen(np.vstack([a, b]), np.concatenate([ga, gb]))
    assert e['neigung_grad'] == pytest.approx(5.0, abs=0.1)
    assert e['seite_grad'] == pytest.approx(0.0, abs=0.1)


def test_viele_ebenen_ohne_grossen_speicher():
    """Gegenprüfung: Das ganze Feld je Ebene brauchte 0,8 MB; über alle Runden
    zusammen (Tausende Ebenen) drohte dem Jetson der Speicher auszugehen."""
    import tracemalloc
    rng = np.random.default_rng(3)
    winkel = rng.uniform(0, 360, 6000)
    teile = [ebenen_einer_wand(2.0, w) for w in winkel]
    richtungen = np.vstack([r for r, _ in teile])
    gewichte = np.concatenate([g for _, g in teile])
    tracemalloc.start()
    e = nm.neigung_schaetzen(richtungen, gewichte)
    _, spitze = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert spitze < 60e6
    assert e['neigung_grad'] == pytest.approx(2.0, abs=0.1)


def test_kaputtes_tiefenbild_zaehlt_als_unlesbar(tmp_path):
    ordner = schreibe_runde(
        tmp_path / 'r', 'r', KAMERA, [b'jpeg', b'jpeg'], [None, None], [0.0, 1.0],
        tiefen=[als_png(tiefe_im_raum(kamera_montage())), b'\x89PNG\r\n\x1a\nkaputt'],
        boden_kamera=kamera_montage(), boden_lidar=lidar_montage(), montage_quelle='tf')
    messung = nm.runde_messen(Blickrunde.lade(ordner))
    assert messung['mit_tiefe'] == 1 and messung['unlesbar'] == 1


def test_ohne_tiefenbilder_kein_urteil():
    e = nm.neigung_schaetzen(np.zeros((0, 3)), np.zeros(0))
    assert e['neigung_grad'] is None
    assert nm.urteil(e).startswith('nicht messbar')


def test_werkzeug_an_einer_gespeicherten_runde(tmp_path, capsys):
    """Wie am Jetson: TF zeigt die alte Neigung, die Kamera sitzt waagerecht."""
    bilder, tiefen, zeiten = [], [], []
    for i in range(4):
        montage = kamera_montage()
        montage[:3, :3] = drehung_z(i * math.pi / 2) @ montage[:3, :3]
        tiefen.append(als_png(tiefe_im_raum(montage, saat=i)))
        bilder.append(b'jpeg')
        zeiten.append(float(i))
    ordner = schreibe_runde(
        tmp_path / 'r1', 'r1', KAMERA, bilder, [None] * 4, zeiten, tiefen=tiefen,
        boden_kamera=kamera_montage(neigung_rad=KAMERA_NEIGUNG_HAUPTLINIE_RAD),
        boden_lidar=lidar_montage(), montage_quelle='tf')
    messung = nm.runde_messen(Blickrunde.lade(ordner))
    assert messung['mit_tiefe'] == 4
    assert messung['tf']['ersetzt']
    assert abs(messung['schaetzung']['neigung_grad']) <= 0.5
    assert nm.main(['--runden', str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert 'Neigung laut Aufnahme (tf): 18,9° nach unten' in text
    assert 'gerechnet wird mit 0,0° (alte Vorgabe der Hauptlinie ersetzt)' in text
    assert 'Urteil: passt zu waagerecht' in text
    for verboten in ('mitte', 'pfosten', 'karte'):
        assert verboten not in text.lower()

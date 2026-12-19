"""Haltepunkt vor einer schwierigen Durchfahrt (KONZEPT 10.35): Regel ohne ROS.

Erfundene Raster, keine Wohnungsdaten. Grundriss wie in test_einparken: ein Flur
(y 1,0..2,1) mit einer Tür bei x 3,0 in der Nordwand (y 2,1..2,2), darüber ein
Raum. Der Haltepunkt blickt nach Norden zur Tür."""
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from robot_navigation import einparken as ep  # noqa: E402
from robot_navigation import haltepunkt as hp  # noqa: E402
from test_einparken import AUFL, TUER_X, flur, setze  # noqa: E402
from test_tuerweg import karte  # noqa: E402

NORD = math.pi / 2


def freies_feld(groesse=4.0):
    n = int(round(groesse / AUFL))
    return np.zeros((n, n), dtype=np.int16)


def nische(laenge=1.0, breite=0.70, flur_von=1.0):
    """Flur bis y 2,1; vor der Tür stehen links und rechts Schränke: eine Nische der
    Türbreite, laenge tief (wie ein kurzer Gang vor der Tür)."""
    d = flur(breite_tuer=breite, flur_von=flur_von)
    setze(d, 0.0, TUER_X - breite / 2, 2.1 - laenge, 2.1, 100)
    setze(d, TUER_X + breite / 2, 6.0, 2.1 - laenge, 2.1, 100)
    return d


# --- Maße und ihr Grund ---------------------------------------------------------------

def test_kontur_wie_im_realprofil():
    text = (Path(__file__).resolve().parents[1] / 'config' / 'nav2_params_real.yaml'
            ).read_text(encoding='utf-8')
    assert re.search(r'footprint: "\[\[0\.31, 0\.23\], \[0\.31, -0\.23\], \[-0\.11, -0\.23\], '
                     r'\[-0\.11, 0\.23\]\]"\s+footprint_padding: 0\.02', text)
    assert (hp.KONTUR_VORN_M, hp.KONTUR_HINTEN_M, hp.KONTUR_HALB_M, hp.POLSTER_M) == (
        0.31, 0.11, 0.23, 0.02)
    # das Drehen prüft dasselbe Rechteck wie das Einparken (Kontur und Haltebereich)
    assert ep.DREH_HALB_M == pytest.approx(hp.KONTUR_HALB_M + hp.POLSTER_M)
    assert ep.DREH_HINTEN_M == pytest.approx(hp.KONTUR_HINTEN_M + hp.POLSTER_M)
    assert ep.DREH_VORN_M > hp.KONTUR_VORN_M + hp.POLSTER_M


# --- Stehen: nah an der Wand, aber nicht in ihr -----------------------------------------

def test_nah_an_der_wand_setzbar():
    """Vorgabe 10.35: Ein Fahrziel braucht rundum 0,50 m; der Haltepunkt nur die Kontur."""
    d = freies_feld()
    setze(d, 0.0, 4.0, 2.30, 2.40, 100)                   # Wand links von ihm (Blick Ost)
    g = karte(d)
    assert hp.stehen_frei(g, (2.0, 2.02), 0.0)            # 0,28 m neben der Wand
    assert not hp.stehen_frei(g, (2.0, 2.07), 0.0)        # 0,23 m: die Kontur berührt sie
    # quer zur Wand braucht er vorn mehr als hinten
    assert not hp.stehen_frei(g, (2.0, 2.0), NORD)        # vorn 0,33 m, Wand 0,30 m entfernt
    assert hp.stehen_frei(g, (2.0, 1.94), NORD)
    assert hp.stehen_frei(g, (2.0, 2.60), -NORD) is False  # Heck 0,13 m, Wand 0,20 m: Rand
    assert hp.stehen_frei(g, (2.0, 2.60), NORD)           # Blick weg von der Wand


def test_ausserhalb_und_unbekannt_nie_frei():
    d = freies_feld()
    g = karte(d)
    assert not hp.stehen_frei(g, (0.1, 2.0), 0.0)
    assert not hp.stehen_frei(g, (-2.0, 2.0), 0.0)
    d[40, 44] = -1
    assert not hp.stehen_frei(karte(d), (2.0, 2.0), 0.0)


# --- Gerade Strecke -----------------------------------------------------------------------

def test_gerade_frei_bis_zur_wand():
    d = freies_feld()
    setze(d, 3.0, 3.1, 0.0, 4.0, 100)                     # Wand voraus, Rand bei x 3,0
    g = karte(d)
    weit = hp.gerade_frei_m(g, (2.0, 2.0), 0.0, 2.0)
    assert weit == pytest.approx(1.0 - 0.33, abs=0.04)    # bis die Kontur vorn anstößt
    assert hp.gerade_frei_m(g, (2.0, 2.0), 0.0, 0.5) == pytest.approx(0.5)
    assert hp.gerade_frei_m(g, (2.0, 2.0), math.pi, 1.0) == pytest.approx(1.0)
    assert hp.gerade_frei_m(g, (2.9, 2.0), 0.0, 1.0) == 0.0


# --- Urteil -------------------------------------------------------------------------------

def test_guter_haltepunkt_im_flur_vor_der_tuer():
    g = karte(flur())
    r = hp.pruefen(g, (TUER_X, 1.5), NORD)
    assert r['urteil'] == hp.GUT, r
    assert r['breite_m'] == pytest.approx(0.70, abs=0.03)
    assert r['abstand_m'] == pytest.approx(0.65, abs=0.06)
    assert r['gerade_m'] >= r['noetig_m'] - 1e-9
    assert r['spiel_links_m'] == pytest.approx(0.08, abs=0.03)
    assert r['spiel_rechts_m'] == pytest.approx(0.08, abs=0.03)
    assert r['drehen_links_grad'] >= 90 and r['drehen_rechts_grad'] >= 90
    assert '0,70 m breit' in r['grund'] and 'ankommen' in r['grund']
    assert not re.search(r'\d,\d{3}', r['grund'])         # keine Koordinaten im Satz


def test_in_der_nische_nur_ausgerichtet():
    g = karte(nische())
    r = hp.pruefen(g, (TUER_X, 1.6), NORD)                # in der Nische: kein Platz zum Drehen
    assert r['urteil'] == hp.NUR_AUSGERICHTET, r
    assert max(r['drehen_links_grad'], r['drehen_rechts_grad']) < hp.DREHEN_GENUG_GRAD
    assert 'kein Platz' in r['grund'] and 'Weiter weg' in r['grund']
    # davor, in einem breiten Flur (1,3 m frei vor der Nische), auf derselben Linie: gut
    d = nische(laenge=0.5, flur_von=0.3)
    r = hp.pruefen(karte(d), (TUER_X, 0.95), NORD)
    assert r['urteil'] == hp.GUT, r
    assert r['abstand_m'] > 0.9                           # die Tür liegt hinter der Nische


def test_tuer_in_der_ecke_nur_von_einer_seite():
    """Querwand direkt neben der Öffnung (Flurende): Zur Wand hin kann er nicht drehen."""
    d = flur()
    setze(d, TUER_X + 0.40, 6.0, 0.0, 2.1, 100)           # Flurende 5 cm neben der Öffnung
    r = hp.pruefen(karte(d), (TUER_X, 1.55), NORD)
    assert r['urteil'] == hp.GUT
    # Blick nach rechts gedreht (er käme den Flur entlang von Westen): Dann stünde
    # vorn die Querwand im Weg, das Drehen nach links zur Tür geht nicht
    assert r['drehen_rechts_grad'] < 30
    # Blick nach links gedreht (er käme vom Flurende): frei
    assert r['drehen_links_grad'] >= 90
    assert r['spiel_rechts_m'] <= 0.12
    # der Knoten prüft die tatsächliche Ankunft: von Westen kommend nicht frei
    g = karte(d)
    assert not ep.drehung_frei(g, g, (TUER_X, 1.55), 0.0, NORD)
    assert ep.drehung_frei(g, g, (TUER_X, 1.55), math.pi, NORD)


def test_seitlich_versetzt_streift():
    g = karte(flur())
    r = hp.pruefen(g, (TUER_X + 0.20, 1.5), NORD)
    assert r['urteil'] == hp.STREIFT, r
    assert r['gerade_m'] < r['noetig_m']
    assert 'seitlich rücken' in r['grund']
    r = hp.pruefen(g, (TUER_X, 1.5), NORD + math.radians(25))
    assert r['urteil'] in (hp.STREIFT, hp.KEINE_DURCHFAHRT)


def test_hinter_der_tuer_muss_frei_sein():
    """Hinter der Engstelle übernimmt der Planer erst nach HINTER_M: Steht dort gleich
    ein Schrank, ist die gerade Strecke zu kurz."""
    d = flur()
    g = karte(d)
    r = hp.pruefen(g, (TUER_X, 1.5), NORD)
    assert r['noetig_m'] == pytest.approx(r['abstand_m'] + hp.HINTER_M, abs=0.08)
    assert hp.HINTER_M == pytest.approx(0.50)
    setze(d, TUER_X - 0.5, TUER_X + 0.5, 2.75, 2.85, 100)   # Schrank 0,55 m hinter der Wand
    r = hp.pruefen(karte(d), (TUER_X, 1.5), NORD)
    assert r['urteil'] == hp.STREIFT, r
    assert r['abstand_m'] < r['gerade_m'] < r['noetig_m']   # durch die Tür, aber nicht weit genug


def test_spiel_je_seite():
    g = karte(flur())
    r = hp.pruefen(g, (TUER_X + 0.05, 1.5), NORD)           # 5 cm rechts der Mitte
    assert r['urteil'] == hp.GUT
    assert r['spiel_links_m'] == pytest.approx(0.13, abs=0.03)
    assert r['spiel_rechts_m'] == pytest.approx(0.03, abs=0.03)
    assert r['spiel_links_m'] - r['spiel_rechts_m'] >= 0.07
    links, rechts = hp.spiel_quer_m(g, (TUER_X - 0.05, 1.5), NORD, r['noetig_m'])
    assert rechts - links >= 0.07


def test_ohne_durchfahrt_und_in_der_wand():
    g = karte(flur())
    r = hp.pruefen(g, (1.0, 1.55), 0.0)                   # den Flur entlang: keine Tür voraus
    assert r['urteil'] == hp.KEINE_DURCHFAHRT, r
    assert 'drehen_links_grad' in r
    r = hp.pruefen(g, (2.0, 2.0), 0.0)                    # quer dicht vor der Wand
    assert r['urteil'] == hp.STEHT_NICHT and 'nicht frei' in r['grund']


def test_neues_hindernis_nimmt_platz_zum_drehen():
    d = flur()
    g = karte(d)
    frei = hp.drehen_frei_grad(g, None, (TUER_X, 1.5), NORD, -1)
    k = np.zeros_like(d)
    setze(k, TUER_X + 0.45, TUER_X + 0.55, 1.3, 1.7, 100)  # Kiste rechts neben ihm
    mit = hp.drehen_frei_grad(g, karte(k), (TUER_X, 1.5), NORD, -1)
    assert frei >= 90 and mit < 45
    assert hp.drehen_frei_grad(g, karte(k), (TUER_X, 1.5), NORD, +1) >= 90


# --- Einrasten ------------------------------------------------------------------------------

def test_einrasten_rueckt_in_die_mitte_und_richtet_aus():
    g = karte(flur())
    grob = ((TUER_X + 0.17, 1.5), NORD + math.radians(5))
    assert hp.pruefen(g, *grob)['urteil'] == hp.STREIFT
    (x, y), gier = hp.einrasten(g, *grob)
    assert abs(x - TUER_X) <= 0.03
    assert abs(math.degrees(gier - NORD)) <= 3
    r = hp.pruefen(g, (x, y), gier)
    assert r['urteil'] == hp.GUT
    assert abs(r['spiel_links_m'] - r['spiel_rechts_m']) <= 0.02


def test_einrasten_laesst_einen_guten_punkt_stehen():
    g = karte(flur())
    (x, y), gier = hp.einrasten(g, (TUER_X, 1.5), NORD)
    assert math.hypot(x - TUER_X, y - 1.5) <= 0.02 and gier == pytest.approx(NORD, abs=0.02)


def test_einrasten_findet_nichts_ohne_durchfahrt_in_reichweite():
    g = karte(flur())
    assert hp.einrasten(g, (1.0, 1.55), 0.0) is None
    assert hp.einrasten(g, (TUER_X + 0.6, 1.5), NORD) is None     # weiter weg als die Raste
    assert hp.RASTE_QUER_M == pytest.approx(0.20)

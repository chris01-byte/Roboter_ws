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
from robot_navigation import tuerweg as tw  # noqa: E402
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


def test_einrasten_blick_bleibt_im_bereich():
    """Tür nach Westen (Blick um π, Grundriss gedreht): Der eingerastete Blick liegt
    in -π..π und die Ablage nimmt ihn. (Gegenprobe auf einem erfundenen Grundriss:
    Ein Vorschlag mit 3,1444 wurde von der Ablage abgelehnt.)"""
    g = karte(np.ascontiguousarray(np.rot90(flur(), 1)))
    e = hp.einrasten(g, (2.75, 3.0), math.pi - 0.01)
    assert e is not None
    p, blick = e
    assert -math.pi <= blick <= math.pi
    assert math.cos(blick) < -0.999                                      # nach Westen
    assert hp.eintrag_pruefen(halt(x=p[0], y=p[1], gier=blick))['gier'] == pytest.approx(blick)


def test_einrasten_findet_nichts_ohne_durchfahrt_in_reichweite():
    g = karte(flur())
    assert hp.einrasten(g, (1.0, 1.55), 0.0) is None
    assert hp.einrasten(g, (TUER_X + 0.6, 1.5), NORD) is None     # weiter weg als die Raste
    assert hp.RASTE_QUER_M == pytest.approx(0.20)


# --- Zuordnung, Etappe, Einfahrt, Vorschlag (in der Fahrt) ---------------------------

def stelle_im_flur(d=None):
    """Die enge Tür des Flurs (Fahrtrichtung Norden), wie die Regel des Türwegs sie
    auf einem Weg vom Flur durch die Tür findet."""
    g = karte(flur() if d is None else d)
    weg = [(TUER_X, 1.3 + 0.05 * k) for k in range(30)]
    stellen = [s for s in tw.engstellen(g, weg) if s['breite'] < 0.8]
    assert len(stellen) == 1
    return g, stellen[0]


def halt(x=TUER_X, y=1.5, gier=NORD, kennung='h1'):
    return {'id': kennung, 'name': '', 'x': x, 'y': y, 'gier': gier}


def test_zuordnen_nach_richtung_linie_und_abstand():
    _g, st = stelle_im_flur()
    assert hp.zuordnen([halt()], st)['id'] == 'h1'
    assert hp.zuordnen([halt(gier=-NORD)], st) is None                  # Gegenrichtung
    # schräg, aber mit der Linie durch die Mitte: bis ZUORDNUNG_WINKEL_GRAD
    for grad, erwartet in ((25, True), (35, False)):
        g = NORD + math.radians(grad)
        h = halt(x=st['mitte'][0] - 0.65 * math.cos(g), y=st['mitte'][1] - 0.65 * math.sin(g),
                 gier=g)
        assert (hp.zuordnen([h], st) is not None) is erwartet
    assert hp.zuordnen([halt(gier=NORD + math.radians(25))], st) is None  # Linie daneben
    assert hp.zuordnen([halt(x=TUER_X + 0.20)], st) is None              # Linie neben der Tür
    assert hp.zuordnen([halt(y=2.05)], st) is None                       # zu nah (im Rahmen)
    assert hp.zuordnen([halt(y=-0.5)], st) is None                       # weiter als 2,5 m
    # mehrere: die Linie am nächsten an der Mitte
    beide = [halt(x=TUER_X + 0.1, kennung='schief'), halt(kennung='mittig')]
    assert hp.zuordnen(beide, st)['id'] == 'mittig'


def test_etappe_am_haltepunkt_mit_punkt_dahinter():
    g, st = stelle_im_flur()
    park, grund = hp.etappe(g, None, halt(), st, (0.5, 1.55))
    assert grund == '' and park['haltepunkt'] == 'h1'
    assert park['park'] == pytest.approx((TUER_X, 1.5))
    assert park['achse'] == pytest.approx((0.0, 1.0), abs=1e-9)
    assert park['mitte'] == pytest.approx(st['mitte'])
    # Punkt dahinter auf der Linie, HINTER_M hinter der Engstelle
    assert park['hinter'][0] == pytest.approx(TUER_X)
    assert park['hinter'][1] == pytest.approx(st['mitte'][1] + hp.HINTER_M, abs=0.06)


def test_etappe_gilt_nicht_zwischen_haltepunkt_und_tuer():
    g, st = stelle_im_flur()
    park, grund = hp.etappe(g, None, halt(y=1.3), st, (TUER_X, 1.6))
    assert park is None and grund == 'Start zwischen Haltepunkt und Engstelle'
    # weit weg auf derselben Linie, aber hinter der Tür (anderer Raum): gilt
    park, _ = hp.etappe(g, None, halt(y=1.3), st, (TUER_X, 3.5))
    assert park is not None
    # neben der Linie: gilt
    park, _ = hp.etappe(g, None, halt(y=1.3), st, (TUER_X - 1.0, 1.6))
    assert park is not None


def test_etappe_mit_schlechtem_punkt_oder_hindernis_nicht():
    g, st = stelle_im_flur()
    park, grund = hp.etappe(g, None, halt(x=TUER_X + 0.2), st, (0.5, 1.55))
    assert park is None and grund == f'Haltepunkt {hp.STREIFT}'
    k = np.zeros_like(flur())
    setze(k, TUER_X - 0.05, TUER_X + 0.05, 2.5, 2.6, 100)   # Kiste hinter der Tür
    park, grund = hp.etappe(g, karte(k), halt(), st, (0.5, 1.55))
    assert park is None and grund in (f'Haltepunkt {hp.STREIFT}',
                                      'neues Hindernis vor dem Haltepunkt')


def test_einfahrt_gerade_aus_der_richtung_des_haltepunkts():
    """Flur von 2 m: Hinter dem Haltepunkt ist Platz für eine ganze Drehung."""
    d = flur(flur_von=0.1, groesse=(6.0, 4.0))
    g, st = stelle_im_flur(d)
    park, _ = hp.etappe(g, None, halt(y=1.5), st, (0.5, 0.8))
    wende = park['einfahrt']
    assert wende is not None
    assert wende[0] == pytest.approx(TUER_X, abs=1e-6)              # gerade dahinter
    assert hp.EINFAHRT_MIN_M - 1e-6 <= 1.5 - wende[1] <= hp.EINFAHRT_MAX_M + 1e-6
    assert ep.platz_bei(g, g, wende) >= ep.DREH_RADIUS_M
    # nah am Haltepunkt gestartet: keine Einfahrt
    park, _ = hp.etappe(g, None, halt(y=1.5), st, (TUER_X - 0.3, 1.3))
    assert park['einfahrt'] is None


def test_dreht_von_je_seite():
    assert hp.dreht_von(NORD, NORD, 0, 0)
    assert hp.dreht_von(NORD + math.radians(40), NORD, 45, 0)        # links abgewichen
    assert not hp.dreht_von(NORD + math.radians(40), NORD, 30, 90)
    assert hp.dreht_von(NORD - math.radians(40), NORD, 0, 45)        # rechts abgewichen
    assert not hp.dreht_von(NORD - math.radians(40), NORD, 90, 30)
    assert hp.dreht_von(-math.pi + 0.01, math.pi - 0.01, 5, 5)      # über ±π hinweg


def test_einfahrt_auch_nah_wenn_er_sonst_nicht_drehen_kann():
    """Flur von 2 m mit Querwand 0,50 m rechts neben der Tür: Am Haltepunkt darf er
    höchstens 15 Grad nach rechts gedreht ankommen. Nah gestartet und schräg von links
    kommend (Ankunft 74 Grad rechts der Blickrichtung) fährt er über eine Einfahrt;
    gerade von hinten kommend nicht. (Auf der Karte der Laborwohnung lag der
    Haltepunkt der Küchentür 0,27 m vom Fahrziel im Flur, Ankunft 65 Grad schräg.)"""
    d = flur(flur_von=0.1, groesse=(6.0, 4.0))
    setze(d, TUER_X + 0.50, 6.0, 0.0, 2.1, 100)
    g, st = stelle_im_flur(d)
    r = hp.pruefen(g, (TUER_X, 1.55), NORD)
    assert r['urteil'] == hp.GUT and r['drehen_rechts_grad'] < 30
    h = halt(y=1.55)
    start = (TUER_X - 0.35, 1.45)
    assert math.hypot(TUER_X - start[0], 1.55 - start[1]) < hp.EINFAHRT_NAH_M
    park, grund = hp.etappe(g, None, h, st, start)
    wende = park['einfahrt']
    assert grund == '' and wende is not None
    richtung = math.atan2(1.55 - wende[1], TUER_X - wende[0])
    assert hp.dreht_von(richtung, NORD, r['drehen_links_grad'], r['drehen_rechts_grad'])
    assert ep.platz_bei(g, g, wende) >= ep.DREH_RADIUS_M
    # von hinten, nah: direkt, ohne Einfahrt
    park, _ = hp.etappe(g, None, h, st, (TUER_X, 1.2))
    assert park['einfahrt'] is None
    # dieselbe Lage, aber der Knoten meldet die tatsächliche Ankunft von Westen: Einfahrt
    park, _ = hp.etappe(g, None, h, st, (TUER_X, 1.2), gier_ankunft=0.0)
    assert park['einfahrt'] is not None


def test_einfahrt_schraeg_wenn_dahinter_kein_platz():
    """Flur von 1,1 m: Auf der Linie ist nirgends eine ganze Drehung frei; schräg aus
    dem Flur heraus (in einem Raum daneben) schon, wenn die Drehung am Haltepunkt es
    zulässt."""
    g, st = stelle_im_flur()
    ein = hp.einfahrt(g, None, (TUER_X, 1.5), NORD, 180, 180)
    if ein is not None:
        wende, richtung = ein
        assert ep.platz_bei(g, g, wende) >= ep.DREH_RADIUS_M
        assert abs(math.degrees(richtung - NORD)) <= 90
    # ohne erlaubte Drehung am Haltepunkt nur die eigene Richtung, und dahinter ist kein Platz
    assert hp.einfahrt(g, None, (TUER_X, 1.5), NORD, 0, 0) is None


def test_einfahrt_achtet_auf_neue_hindernisse():
    d = flur(flur_von=0.1, groesse=(6.0, 4.0))
    g = karte(d)
    ohne = hp.einfahrt(g, None, (TUER_X, 1.5), NORD, 0, 0)
    assert ohne is not None
    k = np.zeros_like(d)
    setze(k, TUER_X - 0.6, TUER_X + 0.6, 0.15, 1.2, 100)     # Kisten auf der ganzen Linie
    assert hp.einfahrt(g, karte(k), (TUER_X, 1.5), NORD, 0, 0) is None


def test_vorschlag_mit_platz_zum_drehen():
    g, st = stelle_im_flur()
    p, gier, r = hp.vorschlagen(g, st)
    assert r['urteil'] == hp.GUT
    assert p[0] == pytest.approx(TUER_X, abs=0.03)
    assert gier == pytest.approx(NORD, abs=math.radians(3))
    assert min(r['drehen_links_grad'], 90) + min(r['drehen_rechts_grad'], 90) >= 180
    # in einer langen Nische liegt der Vorschlag davor, nicht darin
    d = nische(laenge=0.5, flur_von=0.3)
    g2 = karte(d)
    weg = [(TUER_X, 0.6 + 0.05 * k) for k in range(40)]
    st2 = [s for s in tw.engstellen(g2, weg) if s['breite'] < 0.8][0]
    p2, _g, r2 = hp.vorschlagen(g2, st2)
    assert p2[1] < 2.1 - 0.5                                   # vor der Nische
    assert max(r2['drehen_links_grad'], r2['drehen_rechts_grad']) >= hp.DREHEN_GENUG_GRAD


# --- Ablage ---------------------------------------------------------------------------

ABDRUCK = 'ab' * 32


def test_ablage_hin_und_zurueck(tmp_path):
    pfad = hp.datei_fuer(tmp_path, ABDRUCK)
    assert pfad == tmp_path / f'{ABDRUCK}.json'
    assert hp.laden(pfad, ABDRUCK) == []                      # keine Datei: keine
    hp.speichern(pfad, ABDRUCK, [halt(), dict(halt(y=1.2, kennung='h2'), name='Küche')])
    geladen = hp.laden(pfad, ABDRUCK)
    assert [h['id'] for h in geladen] == ['h1', 'h2'] and geladen[1]['name'] == 'Küche'
    assert not (tmp_path / f'{ABDRUCK}.json.neu').exists()
    with pytest.raises(hp.AblageFehler, match='anderen Karte'):
        hp.laden(pfad, 'cd' * 32)


def test_ablage_lehnt_fehlerhaftes_ab(tmp_path):
    pfad = tmp_path / f'{ABDRUCK}.json'
    falsch = [
        dict(halt(), id='mit leerzeichen'), dict(halt(), x=float('nan')), dict(halt(), gier=4.0),
        dict(halt(), y=True), dict(halt(), name='x' * 61)]
    for eintrag in falsch:
        with pytest.raises(hp.AblageFehler):
            hp.speichern(pfad, ABDRUCK, [eintrag])
    # gerundet knapp über π (wie aus der App): zurückgeführt, nicht abgelehnt
    nah = hp.eintrag_pruefen(dict(halt(), gier=3.1416))
    assert -math.pi <= nah['gier'] <= math.pi and math.cos(nah['gier']) < -0.999
    with pytest.raises(hp.AblageFehler, match='einmal'):
        hp.speichern(pfad, ABDRUCK, [halt(), halt()])
    with pytest.raises(hp.AblageFehler, match='höchstens'):
        hp.speichern(pfad, ABDRUCK, [halt(kennung=f'h{i}') for i in range(hp.ANZAHL_MAX + 1)])
    with pytest.raises(hp.AblageFehler, match='Fingerabdruck'):
        hp.datei_fuer(tmp_path, '../boese')
    pfad.write_text('{"schema": "anders"}', encoding='utf-8')
    with pytest.raises(hp.AblageFehler, match='Schema'):
        hp.laden(pfad, ABDRUCK)
    pfad.unlink()
    (tmp_path / 'echt.json').write_text('{}', encoding='utf-8')
    pfad.symlink_to(tmp_path / 'echt.json')
    with pytest.raises(hp.AblageFehler, match='einfache Datei'):
        hp.laden(pfad, ABDRUCK)


# --- Im Einparken ------------------------------------------------------------------------

def test_einparken_endet_am_haltepunkt():
    from test_einparken import plan
    d = flur()
    teile, befund, park = plan(d, haltepunkte=[halt(y=1.45)])
    assert park['haltepunkt'] == 'h1'
    assert park['park'] == pytest.approx((TUER_X, 1.45))
    assert befund[0]['haltepunkt'] == 'h1' and 'haltepunkt_grund' not in befund[0]
    # im Flur von 1,1 m ist hinter ihm keine ganze Drehung frei: ohne Einfahrt
    assert park['einfahrt'] is None and teile == [('planer', None, park['park'])]
    # ohne Haltepunkt: der Parkpunkt der Regel
    _t, _b, auto = plan(d)
    assert 'haltepunkt' not in auto


def test_einparken_mit_einfahrt():
    from test_einparken import plan, weg_um_die_ecke
    d = flur(flur_von=0.1, groesse=(6.0, 4.0))
    weg = weg_um_die_ecke(start=(0.5, 0.8), flur_mitte=0.8)
    teile, befund, park = plan(d, weg=weg, start=(0.5, 0.8), haltepunkte=[halt(y=1.5)])
    wende = park['einfahrt']
    assert wende is not None and 'einfahrt' in befund[0]
    assert teile == [('planer', None, wende), ('gerade', wende, park['park'])]


def test_einparken_haltepunkt_auch_vor_breiter_tuer():
    """Ab 0,80 m parkt die Regel nicht ein; ein gesetzter Haltepunkt gilt trotzdem."""
    from test_einparken import plan
    d = flur(breite_tuer=0.85)
    _t, befund, park = plan(d)
    assert park is None and befund[0]['bleibt'] == ep.GRUND_BREIT
    _t, befund, park = plan(d, haltepunkte=[halt()])
    assert park is not None and park['haltepunkt'] == 'h1'


def test_einparken_untauglicher_haltepunkt_dann_die_regel():
    from test_einparken import plan
    d = flur()
    _t, befund, park = plan(d, haltepunkte=[halt(x=TUER_X + 0.12)])   # streift
    assert befund[0]['haltepunkt'] == 'h1'
    assert befund[0]['haltepunkt_grund'] == f'Haltepunkt {hp.STREIFT}'
    assert park is not None and 'haltepunkt' not in park              # Parkpunkt der Regel
    # ausgeschlossene Tür (der Knoten fand die Ankunft nicht frei): weder Haltepunkt
    # noch Regel, und der Befund sagt warum
    _t, befund, park = plan(d, haltepunkte=[halt()], ausschliessen=[(TUER_X, 2.15)])
    assert park is None and befund[0]['haltepunkt'] == 'h1'
    assert befund[0]['haltepunkt_grund'] == 'Ankunft am Haltepunkt nicht frei'
    assert befund[0]['bleibt'] == ep.GRUND_AUSGESCHLOSSEN


def test_einparken_nach_dem_haltepunkt_gerade_hindurch():
    from test_einparken import plan
    d = flur()
    _t, _b, park = plan(d, haltepunkte=[halt(y=1.45)])
    teile, befund, park2 = plan(d, weg=[(TUER_X, 1.45 + 0.05 * k) for k in range(40)],
                                start=(TUER_X, 1.45), geparkt=park, haltepunkte=[halt(y=1.45)])
    assert teile[0] == ('gerade', None, tuple(park['hinter']))
    assert befund[0]['durch'] is True


def test_befund_text_nennt_den_haltepunkt():
    pytest.importorskip('rclpy')
    from robot_navigation import tuerweg_planer as tp
    text = tp.befund_text([
        {'breite_m': 0.62, 'park': [0, 0], 'haltepunkt': 'kueche', 'einfahrt': [0, 0]},
        {'breite_m': 0.70, 'park': [0, 0], 'haltepunkt': 'bad',
         'haltepunkt_grund': 'Haltepunkt streift'},
        {'breite_m': 0.61, 'bleibt': ep.GRUND_KEIN_PARKPUNKT, 'haltepunkt': 'x',
         'haltepunkt_grund': 'Start zwischen Haltepunkt und Engstelle'}])
    assert text == ('0,62 m Haltepunkt kueche, mit Einfahrt; '
                    '0,70 m einparken (Haltepunkt bad: Haltepunkt streift); '
                    f'0,61 m {ep.GRUND_KEIN_PARKPUNKT} (Haltepunkt x: Start zwischen Haltepunkt '
                    'und Engstelle)')

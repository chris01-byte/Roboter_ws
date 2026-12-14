"""Tests der Familie G4 „Flurwohnung“ (raumfahrt_familie.py, KONZEPT 10.25), ohne ROS.

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_familie.py -q
Wie für G1 und G2 (test_raumfahrt_grundrisse.py): Manifeste aktuell und ladbar, Türbreiten
in Welt und Karte, Wanddicke, Räume nur durch Türen verbunden, Raumspeicher, Start und
Fahrziele mit der Produktregel und der Suche des Starts, jede Tür auf einer Fahrt. Dazu
(KONZEPT 10.14, 10.25): jedes Maß aus einer allgemeinen Spanne, und über die Saaten kommt
jedes Viertel der geschichteten Spannen vor. Kein Test startet einen Stapel.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import raumfahrt_familie as fam  # noqa: E402
import raumfahrt_lagenschau as rl  # noqa: E402
import raumfahrt_sim as rs  # noqa: E402
import test_raumfahrt_grundrisse as tg  # noqa: E402

NAMEN = ('West', 'NordA', 'NordB', 'SuedA', 'SuedB', 'Ost')


@pytest.fixture(scope='module')
def manifeste():
    return {s: rs.lade_manifest(fam.pfad(s)) for s in fam.SAATEN}


@pytest.fixture(scope='module')
def haupt():
    return rs.lade_manifest()


def test_manifeste_aktuell():
    """Die Dateien sind genau das, was der Erzeuger schreibt (sonst --schreiben)."""
    for saat in fam.SAATEN:
        neu = fam.text(fam.manifest(saat, suchen=False))
        assert fam.pfad(saat).read_text(encoding='utf-8') == neu, saat
    assert fam.main(['--pruefen']) == 0


def test_manifeste_laden_mit_bewertung_2_wie_der_auftrag(manifeste, haupt):
    for saat, m in manifeste.items():
        assert m['bewertung'] == 2 and m['qualifikation'] == haupt['qualifikation']
        assert m['welt']['antrieb'] == haupt['welt']['antrieb'], saat
        assert m['sensor'] == haupt['sensor'] and m['budgets'] == haupt['budgets']
        assert m['welt']['aufloesung_m'] == haupt['welt']['aufloesung_m'] == fam.RASTER_M
        assert m['welt']['starr'] is True
        assert 'Keine echten Wohnungsdaten' in m['welt']['grundriss']['legende']
        assert len(m['szenarien']) == len(fam.ZIEL_FAHRTEN)
        assert len({s['id'] for s in m['szenarien']}) == len(m['szenarien'])


def _lauf_in_karte(gitter, ursprung, aufloesung, tuer):
    """Zusammenhängende freie Zellen entlang der Wandmitte, von der Mitte der Öffnung aus.
    (Das Fenster ±0,3 m von test_raumfahrt_grundrisse zählte bei einer Tür nahe an einem
    anderen Raum dessen Fläche mit; hier liegen Türen bündig in Ecken.)"""
    x0, x1, y0, y1 = tuer
    ox, oy = ursprung
    senkrecht = (x1 - x0) < (y1 - y0)
    if senkrecht:
        fest = int(math.floor(((x0 + x1) / 2 - ox) / aufloesung))
        mitte = int(math.floor(((y0 + y1) / 2 - oy) / aufloesung))
        frei = lambda i: gitter[i, fest] == 0                       # noqa: E731
        n = gitter.shape[0]
    else:
        fest = int(math.floor(((y0 + y1) / 2 - oy) / aufloesung))
        mitte = int(math.floor(((x0 + x1) / 2 - ox) / aufloesung))
        frei = lambda i: gitter[fest, i] == 0                       # noqa: E731
        n = gitter.shape[1]
    if not frei(mitte):
        return 0.0
    unten = mitte
    while unten - 1 >= 0 and frei(unten - 1):
        unten -= 1
    oben = mitte
    while oben + 1 < n and frei(oben + 1):
        oben += 1
    return round((oben - unten + 1) * aufloesung, 3)


def test_tuerbreiten_in_welt_und_karte(manifeste):
    """Lichte Breite wie gewählt: am Rechteck, an den Hindernissen der Welt und in der Karte
    (alle Maße liegen auf dem 3-cm-Raster, die Karte zeigt sie unverändert)."""
    for saat, m in manifeste.items():
        p = fam.parameter(saat)
        tueren = m['welt']['grundriss']['durchgaenge']
        soll = [p['tueren_m'][n] for n in NAMEN]
        assert [round(rs.tuer_breite(t), 3) for t in tueren] == soll, saat
        welt, gitter, ursprung = tg._welt_karte(m)
        assert [tg._breite_an_hindernissen(welt.obstacles, t) for t in tueren] == soll, saat
        assert [_lauf_in_karte(gitter, ursprung, fam.RASTER_M, t) for t in tueren] == soll


def test_wanddicke_in_der_welt(manifeste):
    for saat, m in manifeste.items():
        dicke = fam.parameter(saat)['wand_m']
        assert m['welt']['grundriss']['wand_m'] == dicke
        welt = tg._welt_karte(m)[0]
        anzahl_moebel = len(rs.grundriss_moebel(m['welt']['grundriss']))
        waende = welt.obstacles[:welt.feste_hindernisse - anzahl_moebel]
        dicken = {round(float(min(np.ptp(b[:, 0]), np.ptp(b[:, 1]))), 6) for b in waende}
        assert max(dicken) == pytest.approx(dicke), saat
        assert welt.WAND_M == dicke


def test_raeume_nur_durch_tueren_verbunden(manifeste):
    """Wie für G1 und G2: kein Raum näher als eine Wanddicke am anderen; ohne Türöffnungen
    hat jeder Raum genau eine eigene Komponente (auch für den Laser), und mit dem Freiraum
    des Gehäuses verbindet keine Komponente zwei Räume."""
    for saat, m in manifeste.items():
        g = m['welt']['grundriss']
        t = g['wand_m']
        raeume = list(g['raeume'].items())
        for i, (a, ra) in enumerate(raeume):
            for b, rb in raeume[i + 1:]:
                abstand_x = max(ra[0], rb[0]) - min(ra[1], rb[1])
                abstand_y = max(ra[2], rb[2]) - min(ra[3], rb[3])
                assert max(abstand_x, abstand_y) >= t - 1e-9, (saat, a, b)
        laser = tg._zusammenhang(m)
        assert all(len(k) >= 1 for k in laser.values()), (saat, laser)
        # NordA zerfällt durch den Möbelgang nicht: der Gang ist breiter als 1 cm; jede
        # Komponente gehört genau einem Raum
        alle = [k for ks in laser.values() for k in ks]
        assert len(set(alle)) == len(alle), (saat, laser)
        gehaeuse = tg._zusammenhang(m, tg.GEHAEUSE_HALB_M)
        for a, ka in gehaeuse.items():
            assert ka, (saat, a)
            for b, kb in gehaeuse.items():
                assert a == b or not ka & kb, (saat, a, b)


def test_raumfolge_flur_mit_sechs_zimmern(manifeste):
    """Jede Tür verbindet den Flur mit genau einem Zimmer; jedes Zimmer hat genau eine Tür."""
    def anliegend(tuer, raum, eps=1e-6):
        """Die Öffnung liegt mit einer ganzen Kante am Raum (nicht nur an einer Ecke: Türen
        liegen hier bündig in Ecken, dort trennt sie ein Wandklotz)."""
        x0, x1, y0, y1 = tuer
        a0, a1, b0, b1 = raum
        if (x1 - x0) < (y1 - y0):
            return ((abs(a1 - x0) < eps or abs(a0 - x1) < eps)
                    and min(y1, b1) - max(y0, b0) > eps)
        return (abs(b1 - y0) < eps or abs(b0 - y1) < eps) and min(x1, a1) - max(x0, a0) > eps

    for saat, m in manifeste.items():
        g = m['welt']['grundriss']
        grad = {name: 0 for name in g['raeume']}
        for tuer in g['durchgaenge']:
            beruehrt = [n for n, raum in g['raeume'].items() if anliegend(tuer, raum)]
            assert len(beruehrt) == 2 and 'Flur' in beruehrt, (saat, tuer, beruehrt)
            for n in beruehrt:
                grad[n] += 1
        assert grad == {'Flur': 6, **{n: 1 for n in NAMEN}}, saat


def test_raeume_besteht_die_pruefung_des_raumspeichers(manifeste):
    """Jeder Raum, wie ihn der Lauf anlegt, besteht die echte Prüfung des Raumspeichers
    (Blickrichtung in [-π, π]: Befund G2, afba7b4)."""
    from semantic_map_manager.semantic_core import Room

    class Kartenbezug:
        def __init__(self, gitter, ursprung, aufloesung):
            self.x0, self.y0 = float(ursprung[0]), float(ursprung[1])
            self.breite = gitter.shape[1] * float(aufloesung)
            self.hoehe = gitter.shape[0] * float(aufloesung)

        def contains_map_point(self, p, *, tolerance=1e-9):
            return (-tolerance <= p.x - self.x0 <= self.breite + tolerance
                    and -tolerance <= p.y - self.y0 <= self.hoehe + tolerance)

    for saat, m in manifeste.items():
        _, gitter, ursprung = tg._welt_karte(m)
        bezug = Kartenbezug(gitter, ursprung, m['welt']['aufloesung_m'])
        for raum in rs.raeume_bauen(m):
            try:
                Room.from_dict(raum, map_ref=bezug)
            except ValueError as fehler:
                pytest.fail(f'Saat {saat}, Raum {raum["name"]}: {fehler}')


def test_start_und_fahrziele_mit_produktregel_und_suche_des_starts(manifeste):
    """Wie die Vorprüfung des Laufs: Freiraum an Start und allen Fahrzielen, Vollscan am
    Start angenommen und richtig (sonst würde der Stapel nie bereit)."""
    for saat, m in manifeste.items():
        for s in m['szenarien']:
            vor = tg._vorpruefung(m, s)
            assert vor['start']['genug'], (saat, s['id'], vor['start'])
            assert all(f['genug'] for f in vor['fahrziele'].values()), (saat, vor)
            ab = vor['abgleich']
            assert ab['angenommen'], (saat, s['id'], ab)
            assert ab['fehler_m'] <= rl.RICHTIG_M and ab['fehler_gier_rad'] <= math.radians(8)


def test_jede_tuer_auf_einer_fahrt_erwartung_wie_im_auftrag(manifeste):
    for saat, m in manifeste.items():
        tueren = m['welt']['grundriss']['durchgaenge']
        befahren = set()
        for s in m['szenarien']:
            assert s['stoerung'] is None and 'zusatz' not in s and 'schalter' not in s
            e = s['erwartet']
            assert e['mission'] == ['success'] and e['kein_kontakt'] is True
            assert e['durch_tuer'] in tueren
            befahren.add(tueren.index(e['durch_tuer']))
            assert s['raum'] != rs.RaumfahrtWelt(s['start'], m['welt']['grundriss']).raum_von(
                s['start'][:2])
        assert befahren == set(range(len(tueren))), saat


def test_reihe_freikommen_wie_die_grundlinie_mit_den_schaltern_am_roboter(manifeste):
    """Die Reihe mit Freikommen fährt dieselben Fahrten in derselben Welt (welt_aus), mit den
    Schaltern der Raumfahrt am Roboter und geradem Freikommen, mit den Grenzen jeder Rückfahrt
    wie das Paket Freikommen auf G1/G2, und nennt je Fahrt ihr Szenario der Grundlinie."""
    import raumfahrt_messgroessen as mg
    g1 = rs.lade_manifest(HIER / 'raumfahrt_grundrisse' / 'g1_freikommen.json')
    vorbild = rs.szenario_holen(g1, 'fk_g1_tuer075_freikommen')['erwartet']
    assert fam.ERWARTET_FREIKOMMEN == vorbild
    for (name, wert), braucht in mg.SCHALTER_VORAUSSETZUNG.items():
        if fam.SCHALTER_FREIKOMMEN.get(name) == wert:
            for anderer, erlaubt in braucht.items():
                assert fam.SCHALTER_FREIKOMMEN.get(anderer) in erlaubt, (name, anderer)
    for saat, m in manifeste.items():
        fk = rs.lade_manifest(fam.pfad_freikommen(saat))
        roh = json.loads(fam.pfad_freikommen(saat).read_text(encoding='utf-8'))
        assert roh['welt_aus'] == fam.pfad(saat).name and 'welt' not in roh
        assert fk['welt'] == m['welt'] and fk['sensor'] == m['sensor']
        assert fk['budgets'] == m['budgets'] and fk['bewertung'] == 2
        assert [s['id'] for s in fk['szenarien']] == ['fk_' + s['id'] for s in m['szenarien']]
        for s, g in zip(fk['szenarien'], m['szenarien']):
            assert (s['start'], s['raum'], s['grundlinie_wie']) == (g['start'], g['raum'], g['id'])
            assert s['schalter'] == fam.SCHALTER_FREIKOMMEN and s['erwartet'] == vorbild
            assert s['stoerung'] is None and 'stoerungen' not in s


def test_masse_aus_den_allgemeinen_spannen():
    """KONZEPT 10.14 und 10.25: jedes Maß aus einer allgemeinen Spanne."""
    for saat in fam.SAATEN:
        p = fam.parameter(saat)
        assert p['wand_m'] in fam.WAENDE_M
        assert p['flur_breite_m'] in fam.FLUR_BREITEN_M
        assert p['flur_laenge_m'] in fam.FLUR_LAENGEN_M
        assert all(b in fam.TUEREN_SCHMAL_M + fam.TUEREN_BREIT_M for b in p['tueren_m'].values())
        # Die drei Türen im Bogen sind schmal
        assert {p['tueren_m'][n] for n in ('NordB', 'SuedA', 'SuedB')} == set(fam.TUEREN_SCHMAL_M)
        assert p['nordb_zum_ende_m'] in fam.TUER_ZUM_ENDE_M
        assert p['suedb_zum_ende_m'] in fam.TUER_ZUM_ENDE_M
        assert p['moebelgang_m'] in fam.MOEBELGANG_M
        assert p['moebelgang_tiefe_m'] in fam.MOEBELGANG_TIEFEN_M
        assert p['garderobe_tiefe_m'] in fam.GARDEROBE_TIEFEN_M
        assert p['flur_breite_m'] - p['garderobe_tiefe_m'] >= fam.FLUR_NEBEN_GARDEROBE_MIN_M - 1e-9
    # Das Schlafzimmer mit 0,60 m bleibt außen vor (KONZEPT 10.24)
    assert min(fam.MOEBELGANG_M) > 0.60


def test_geschichtete_spannen_ganz_abgedeckt():
    """Über die vier Saaten kommt jede Wanddicke, jeder Abstand der Tür im Bogen zur
    Stirnwand und jeder Möbelgang vor, die Flurbreite aus jedem Viertel ihrer Spanne."""
    ps = [fam.parameter(s) for s in fam.SAATEN]
    assert {p['wand_m'] for p in ps} == set(fam.WAENDE_M)
    assert {p['nordb_zum_ende_m'] for p in ps} == set(fam.TUER_ZUM_ENDE_M)
    assert {p['suedb_zum_ende_m'] for p in ps} == set(fam.TUER_ZUM_ENDE_M)
    assert {p['moebelgang_m'] for p in ps} == set(fam.MOEBELGANG_M)
    teile = fam.viertel(fam.FLUR_BREITEN_M)
    assert sorted(v for teil in teile for v in teil) == sorted(fam.FLUR_BREITEN_M)
    getroffen = {k for p in ps for k, teil in enumerate(teile) if p['flur_breite_m'] in teil}
    assert getroffen == {0, 1, 2, 3}


def test_garderobe_und_moebelgang_stehen(manifeste):
    """Jede Wohnung hat eine Garderobe im Flur (daneben mindestens 0,72 m) und in NordA quer
    stehende Möbel von Wand zu Wand mit dem Gang der Saat; das Fahrziel liegt dahinter."""
    for saat, m in manifeste.items():
        p = fam.parameter(saat)
        g = m['welt']['grundriss']
        fx0, fx1, fy0, fy1 = g['raeume']['Flur']
        im_flur = [k for k in g['moebel'] if fx0 <= k[0] and k[1] <= fx1
                   and fy0 - 1e-9 <= k[2] and k[3] <= fy1 + 1e-9]
        assert len(im_flur) == 1, saat
        k = im_flur[0]
        assert (fy1 - fy0) - (k[3] - k[2]) >= fam.FLUR_NEBEN_GARDEROBE_MIN_M - 1e-9
        ax0, ax1, ay0, ay1 = g['raeume']['NordA']
        quer = sorted(k for k in g['moebel'] if ax0 <= k[0] and k[1] <= ax1 and ay0 <= k[2])
        assert len(quer) == 2 and quer[0][0] == ax0 and quer[1][1] == ax1, saat
        assert quer[1][0] - quer[0][1] == pytest.approx(p['moebelgang_m'])
        ziel = m['welt']['fahrziele']['NordA']
        assert ziel[1] > max(quer[0][3], quer[1][3]) + fam.ZIEL_FREIRAUM_M - 1e-9

"""Tests der Grundrisse der Simulation (Entwurf 3.8 und 7.1, Commit S5), ohne ROS.

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_grundrisse.py -q
Je Manifest unter raumfahrt_grundrisse/: Türbreiten in Welt und Karte, Wanddicke,
Start und Fahrziele mit der Produktregel und der Suche des Starts, Treppung der
schrägen Möbel, Szenarien nur mit benannten Stufen, Versetzziele aus der Lagenschau
oder als Sonderort, Lagenschau passend zu Grundriss und Matcher (Stichprobe neu
gerechnet). Kein Test startet einen Stapel; die Suchen kosten zusammen etwa 30 s.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.ndimage import distance_transform_edt, label

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import raumfahrt_sim as rs  # noqa: E402
import raumfahrt_lagenschau as rl  # noqa: E402
import raumfahrt_stoerungen as rst  # noqa: E402
from sh_robustheit_welt import KOERPER  # noqa: E402

ORDNER = HIER / 'raumfahrt_grundrisse'
G1 = ORDNER / 'g1_zimmerflucht.json'
G2 = ORDNER / 'g2_diele.json'
G0 = ORDNER / 'g0_pakete.json'
NEU = (G1, G2, G0)
# Türbreiten nach Entwurf 3.8 (Welt) und im 3-cm-Raster der Karte
TUEREN = {G1: ([0.75, 0.70, 0.66], [0.75, 0.69, 0.66]),
          G2: ([0.90, 0.81, 0.72, 0.69], [0.90, 0.81, 0.72, 0.69])}
WAND = {G1: 0.24, G2: 0.12}


@pytest.fixture(scope='module')
def manifeste():
    return {p: rs.lade_manifest(p) for p in NEU}


@pytest.fixture(scope='module')
def haupt():
    return rs.lade_manifest()


def _welt_karte(m):
    w = m['welt']
    welt = rs.RaumfahrtWelt(next(iter(w['fahrziele'].values())), w['grundriss'])
    gitter, ursprung = rs.karte_rendern(welt, w['aufloesung_m'], w['karten_ursprung'])
    return welt, gitter, ursprung


def _breite_in_karte(gitter, ursprung, aufloesung, tuer):
    """Freie Zellen quer zur Öffnung in der Mitte der Wand (wie die Rechnung des Entwurfs)."""
    x0, x1, y0, y1 = tuer
    if (x1 - x0) < (y1 - y0):
        spalte = int(math.floor(((x0 + x1) / 2 - ursprung[0]) / aufloesung))
        frei = sum(1 for z in range(gitter.shape[0]) if gitter[z, spalte] == 0
                   and y0 - 0.3 < ursprung[1] + (z + .5) * aufloesung < y1 + 0.3)
    else:
        zeile = int(math.floor(((y0 + y1) / 2 - ursprung[1]) / aufloesung))
        frei = sum(1 for s in range(gitter.shape[1]) if gitter[zeile, s] == 0
                   and x0 - 0.3 < ursprung[0] + (s + .5) * aufloesung < x1 + 0.3)
    return round(frei * aufloesung, 3)


def _breite_an_hindernissen(hindernisse, tuer):
    """Freier Lauf entlang der Wandmitte durch die Öffnung, an den Hindernissen der Welt
    gemessen (Wände, Möbel, Treppe), nicht am erklärten Rechteck des Manifests."""
    x0, x1, y0, y1 = tuer
    senkrecht = (x1 - x0) < (y1 - y0)             # Öffnung in einer senkrechten Wand
    a, b = (0, 1) if senkrecht else (1, 0)        # a: quer zur Wand, b: entlang der Wand
    wand = (x0 + x1) / 2 if senkrecht else (y0 + y1) / 2
    mitte = (y0 + y1) / 2 if senkrecht else (x0 + x1) / 2
    unten, oben = -math.inf, math.inf
    for o in hindernisse:
        lo, hi = o.min(axis=0), o.max(axis=0)
        if not lo[a] <= wand <= hi[a]:
            continue
        if lo[b] <= mitte <= hi[b]:
            return 0.0
        if hi[b] < mitte:
            unten = max(unten, float(hi[b]))
        else:
            oben = min(oben, float(lo[b]))
    return round(oben - unten, 4)


RASTER_ZUSAMMENHANG_M = 0.01
# Gehäuse ohne Polster: schmalste halbe Breite (KOERPER y ±0,23). Wo dieser Freiraum nicht
# hinpasst, kommt Amadeus nicht durch
GEHAEUSE_HALB_M = min(abs(y) for _, y in KOERPER)


def _zusammenhang(m, freiraum_m=0.0):
    """Je Raum die Zusammenhangskomponenten seiner freien Fläche, Türöffnungen gesperrt.

    Frei: in einem Raum, kein Hindernis der Welt (1-cm-Raster, Zellmitten); mit
    ``freiraum_m`` nur Zellen mindestens so weit vom nächsten Hindernis, Rand oder einer
    Türöffnung (Distanztransformation). -> {Raum: Menge der Kennungen} (Komponenten ab
    50 Zellen; kleinere Taschen in Ecken zählen nicht).
    """
    g = m['welt']['grundriss']
    welt = _welt_karte(m)[0]
    r = RASTER_ZUSAMMENHANG_M
    gx0, gx1, gy0, gy1 = welt.grenzen
    ys, xs = np.mgrid[gy0 - 0.3:gy1 + 0.3:r, gx0 - 0.3:gx1 + 0.3:r]
    cx, cy = xs + r / 2, ys + r / 2
    innen = np.zeros(cx.shape, dtype=bool)
    for x0, x1, y0, y1 in g['raeume'].values():
        innen |= (cx >= x0) & (cx <= x1) & (cy >= y0) & (cy <= y1)
    for o in welt.obstacles:
        lo, hi = o.min(axis=0), o.max(axis=0)
        innen &= ~((cx >= lo[0]) & (cx <= hi[0]) & (cy >= lo[1]) & (cy <= hi[1]))
    for x0, x1, y0, y1 in g.get('durchgaenge') or ():
        innen &= ~((cx >= x0) & (cx <= x1) & (cy >= y0) & (cy <= y1))
    frei = innen if freiraum_m <= 0 else distance_transform_edt(innen) * r >= freiraum_m
    teile, _ = label(frei)
    aus = {}
    for name, (x0, x1, y0, y1) in g['raeume'].items():
        maske = frei & (cx >= x0) & (cx <= x1) & (cy >= y0) & (cy <= y1)
        kennungen, anzahl = np.unique(teile[maske], return_counts=True)
        aus[name] = {int(k) for k, n in zip(kennungen, anzahl) if k and n >= 50}
    return aus


# ---------------------------------------------------------------------------
#  Manifeste, Welt, Karte
# ---------------------------------------------------------------------------

def test_manifeste_laden_mit_bewertung_2_und_das_des_auftrags_ohne(manifeste, haupt):
    for pfad, m in manifeste.items():
        assert m['bewertung'] == 2, pfad.name
        assert m['qualifikation'] == haupt['qualifikation']
        assert m['szenarien'], pfad.name
    roh = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
    assert 'bewertung' not in roh and 'welt_aus' not in roh
    assert not {'wand_m', 'moebel_schraeg'} & set(roh['welt']['grundriss'])


def test_g0_pakete_uebernimmt_welt_sensor_und_budgets(manifeste, haupt):
    m = manifeste[G0]
    roh = json.loads(G0.read_text(encoding='utf-8'))
    assert roh['welt_aus'] == '../raumfahrt_szenarien.json'
    assert not set(rs.WELT_AUS_TEILE) & set(roh)
    for teil in rs.WELT_AUS_TEILE:
        assert m[teil] == haupt[teil], teil
    assert rs.welt_aus_quelle(G0) == rs.MANIFEST.resolve()
    # Das Szenario fährt wie gleicher_raum (Start, Raum, Erwartung)
    s, g = rs.szenario_holen(m, 'g0_gleicher_raum'), rs.szenario_holen(haupt, 'gleicher_raum')
    assert (s['start'], s['raum'], s['erwartet']) == (g['start'], g['raum'], g['erwartet'])


def test_antrieb_sensor_und_budgets_wie_im_auftrag(manifeste, haupt):
    for pfad in (G1, G2):
        m = manifeste[pfad]
        assert m['welt']['antrieb'] == haupt['welt']['antrieb'], pfad.name
        assert m['sensor'] == haupt['sensor'] and m['budgets'] == haupt['budgets']
        assert m['welt']['aufloesung_m'] == haupt['welt']['aufloesung_m']
        assert m['welt']['starr'] is True


def test_tuerbreiten_in_welt_und_karte(manifeste):
    for pfad, (welt_soll, karte_soll) in TUEREN.items():
        m = manifeste[pfad]
        tueren = m['welt']['grundriss']['durchgaenge']
        assert [round(rs.tuer_breite(t), 3) for t in tueren] == welt_soll, pfad.name
        # Seit der Nachbesserung nach Gegenprüfung auch an den Hindernissen der Welt
        # gemessen (freier Lauf entlang der Wandmitte), nicht nur am erklärten Rechteck
        welt, gitter, ursprung = _welt_karte(m)
        assert [_breite_an_hindernissen(welt.obstacles, t) for t in tueren] == welt_soll, \
            pfad.name
        assert [_breite_in_karte(gitter, ursprung, m['welt']['aufloesung_m'], t)
                for t in tueren] == karte_soll, pfad.name
        # Rahmen 6: Türbreiten 0,66 bis 0,90 m
        assert all(0.66 - 1e-9 <= b <= 0.90 + 1e-9 for b in welt_soll)
    alle = sorted(b for w, _ in TUEREN.values() for b in w)
    assert alle[0] == 0.66 and alle[-1] == 0.90


def test_wanddicke_in_der_welt(manifeste, haupt):
    for pfad, dicke in WAND.items():
        m = manifeste[pfad]
        assert m['welt']['grundriss']['wand_m'] == dicke
        welt = _welt_karte(m)[0]
        anzahl_moebel = len(rs.grundriss_moebel(m['welt']['grundriss']))
        waende = welt.obstacles[:welt.feste_hindernisse - anzahl_moebel]
        dicken = {round(float(min(np.ptp(b[:, 0]), np.ptp(b[:, 1]))), 6) for b in waende}
        assert max(dicken) == pytest.approx(dicke), pfad.name   # Stümpfe neben Türen dünner
        assert welt.WAND_M == dicke
    # Ohne den Schlüssel bleibt die Vorgabe der Welt (heutige Wohnung, 5 cm)
    welt = rs.RaumfahrtWelt([0.8, 0.8, 0.0], haupt['welt']['grundriss'])
    assert welt.WAND_M == 0.05 and 'WAND_M' not in vars(welt)


def test_raeume_nur_durch_tueren_verbunden(manifeste, haupt):
    """Befund der Gegenprüfung: In G2 überlappten West/Süd, West/Nord und Ost/Nord; dort
    entsteht keine Wand (GrundrissWelt zieht Räume von den Wandstreifen ab). West und Süd
    waren ohne Tür verbunden, auch für das Gehäuse, Ost und Nord für den Laser. Jetzt:
    Kein Raum überlappt einen anderen oder liegt näher als eine Wanddicke an ihm; ohne
    Türöffnungen hat jeder Raum genau eine Komponente, die in keinem anderen liegt
    (1-cm-Raster, also auch für den Laser), und mit dem Freiraum des Gehäuses verbindet
    keine Komponente zwei Räume."""
    for m, name in ((manifeste[G1], 'G1'), (manifeste[G2], 'G2'), (haupt, 'G0')):
        g = m['welt']['grundriss']
        t = g.get('wand_m', 0.05)
        raeume = list(g['raeume'].items())
        for i, (a, ra) in enumerate(raeume):
            for b, rb in raeume[i + 1:]:
                abstand_x = max(ra[0], rb[0]) - min(ra[1], rb[1])
                abstand_y = max(ra[2], rb[2]) - min(ra[3], rb[3])
                assert max(abstand_x, abstand_y) >= t - 1e-9, (name, a, b, abstand_x, abstand_y)
        laser = _zusammenhang(m)
        assert all(len(k) == 1 for k in laser.values()), (name, laser)
        alle = [next(iter(k)) for k in laser.values()]
        assert len(set(alle)) == len(alle), (name, laser)
        gehaeuse = _zusammenhang(m, GEHAEUSE_HALB_M)
        for a, ka in gehaeuse.items():
            assert ka, (name, a)
            for b, kb in gehaeuse.items():
                assert a == b or not ka & kb, (name, a, b)
    assert GEHAEUSE_HALB_M == pytest.approx(0.23)


def test_raumfolgen_verschieden(manifeste, haupt):
    """G1: Kette mit Sackgasse, ohne Flur; G2: Stern um die Diele; G0: Flur mit zwei Räumen.
    Gezählt werden Türen je Raum; dass Räume nur über Türen verbunden sind, prüft
    test_raeume_nur_durch_tueren_verbunden."""
    def grade(m):
        g = m['welt']['grundriss']
        t = g.get('wand_m', 0.05) + 1e-3
        grad = {name: 0 for name in g['raeume']}
        for x0, x1, y0, y1 in g['durchgaenge']:
            beruehrt = [n for n, (a0, a1, b0, b1) in g['raeume'].items()
                        if a0 - t <= x1 and x0 <= a1 + t and b0 - t <= y1 and y0 <= b1 + t]
            assert len(beruehrt) == 2, (x0, y0, beruehrt)
            for n in beruehrt:
                grad[n] += 1
        return grad
    assert grade(manifeste[G1]) == {'Zimmer': 1, 'Durchgang': 3, 'Salon': 1, 'Kammer': 1}
    assert grade(manifeste[G2]) == {'Diele': 4, 'West': 1, 'Ost': 1, 'Nord': 1, 'Sued': 1}
    assert grade(haupt) == {'Labor': 1, 'Flur': 3, 'Küche': 1, 'Wohnzimmer': 1}


_VORPRUEFUNG = {}


def _vorpruefung(m, s):
    """Vorprüfung mit der Suche des Starts, je Startplatz einmal (etwa 2 s)."""
    schluessel = (id(m), tuple(s['start']))
    if schluessel not in _VORPRUEFUNG:
        _, gitter, ursprung = _welt_karte(m)
        _VORPRUEFUNG[schluessel] = rs.vorpruefen(m, s, gitter, ursprung, mit_abgleich=True)
    return _VORPRUEFUNG[schluessel]


def test_raeume_besteht_die_pruefung_des_raumspeichers(manifeste, haupt):
    """Jeder Raum, wie ihn der Lauf anlegt (raeume_bauen, upsert_room wie die App), besteht
    die echte Prüfung des Raumspeichers (semantic_core.Room.from_dict): Polygon, Fahrziel
    strikt im Raum, Blickrichtung in [-π, π], alles in der Karte. Sonst wartet der Lauf
    30 s auf „Raum … angelegt“ und endet ohne Fahrt (G2: Blickrichtung 3,1416 > π)."""
    from semantic_map_manager.semantic_core import Room

    class Kartenbezug:
        def __init__(self, gitter, ursprung, aufloesung):
            self.x0, self.y0 = float(ursprung[0]), float(ursprung[1])
            self.breite = gitter.shape[1] * float(aufloesung)
            self.hoehe = gitter.shape[0] * float(aufloesung)

        def contains_map_point(self, p, *, tolerance=1e-9):
            return (-tolerance <= p.x - self.x0 <= self.breite + tolerance
                    and -tolerance <= p.y - self.y0 <= self.hoehe + tolerance)

    for name, m in [('auftrag', haupt), *((p.name, m) for p, m in manifeste.items())]:
        _, gitter, ursprung = _welt_karte(m)
        bezug = Kartenbezug(gitter, ursprung, m['welt']['aufloesung_m'])
        for raum in rs.raeume_bauen(m):
            try:
                Room.from_dict(raum, map_ref=bezug)
            except ValueError as fehler:
                pytest.fail(f'{name}, Raum {raum["name"]}: {fehler}')


def test_start_und_fahrziele_mit_produktregel_und_suche_des_starts(manifeste):
    """Wie die Vorprüfung des Laufs: Freiraum (raumfahrt_pruefen.FREIRAUM_M) an Start und allen
    Fahrzielen, Vollscan am Start angenommen und richtig (sonst würde der Stapel nie bereit)."""
    for pfad, m in manifeste.items():
        for s in m['szenarien']:
            vor = _vorpruefung(m, s)
            assert vor['start']['genug'], (pfad.name, s['id'], vor['start'])
            assert all(f['genug'] for f in vor['fahrziele'].values()), (pfad.name, vor)
            ab = vor['abgleich']
            assert ab['angenommen'], (pfad.name, s['id'], ab)
            assert ab['fehler_m'] <= rl.RICHTIG_M and ab['fehler_gier_rad'] <= math.radians(8)


def test_grundlinie_je_tuer_jede_tuer_mindestens_einmal(manifeste):
    """N2: Jede Tür von G1 und G2 liegt auf mindestens einer Fahrt; durch_tuer ist eine Tür des
    Grundrisses; Erwartung wie im Auftrag (Ankommen ohne Kontakt)."""
    for pfad in (G1, G2):
        m = manifeste[pfad]
        tueren = m['welt']['grundriss']['durchgaenge']
        befahren = set()
        for s in m['szenarien']:
            assert s['stoerung'] is None and 'zusatz' not in s and 'schalter' not in s
            e = s['erwartet']
            assert e['mission'] == ['success'] and e['kein_kontakt'] is True
            assert e['durch_tuer'] in tueren
            ziel = rs.tuer_von(tueren, [(e['durch_tuer'][0] + e['durch_tuer'][1]) / 2,
                                        (e['durch_tuer'][2] + e['durch_tuer'][3]) / 2])
            befahren.add(ziel)
            # Start in einem anderen Raum als das Ziel
            assert s['raum'] != rs.RaumfahrtWelt(s['start'], m['welt']['grundriss']).raum_von(
                s['start'][:2])
        assert befahren == set(range(len(tueren))), pfad.name
    assert len(manifeste[G1]['szenarien']) == 4 and len(manifeste[G2]['szenarien']) == 5


def test_szenarien_nur_benannte_stufen_bekannte_grenzen_mit_grund(manifeste):
    """Freie Zahlen nur im Zusatz (lade_manifest prüft das schon); jede bekannte Grenze
    mit Grund und Kriterien; Versetzziele aus der Lagenschau, als Matrix oder Stufe
    (relativ, nicht gewählt) oder als erklärter Sonderort."""
    for pfad, m in manifeste.items():
        for s in m['szenarien']:
            if s.get('bekannte_grenze'):
                assert s.get('bekannte_grenze_grund') and s.get('bekannte_grenze_kriterien'), \
                    (pfad.name, s['id'])
            for e in s.get('ereignisse') or ():
                if e['art'] != 'versetzen':
                    continue
                ort = e['ort']
                assert ort.get('aus') == 'lagenschau' or 'ziel' not in ort \
                    or ort.get('sonderort'), (pfad.name, s['id'], e['id'])


# ---------------------------------------------------------------------------
#  Treppung der schrägen Möbel
# ---------------------------------------------------------------------------

def _im_rechteck(px, py, cx, cy, lx, ly, grad):
    a = math.radians(grad)
    u = (px - cx) * math.cos(a) + (py - cy) * math.sin(a)
    v = -(px - cx) * math.sin(a) + (py - cy) * math.cos(a)
    return abs(u) <= lx / 2 + 1e-9 and abs(v) <= ly / 2 + 1e-9


def _abstand_zum_rechteck(px, py, cx, cy, lx, ly, grad):
    a = math.radians(grad)
    u = (px - cx) * math.cos(a) + (py - cy) * math.sin(a)
    v = -(px - cx) * math.sin(a) + (py - cy) * math.cos(a)
    return math.hypot(max(0.0, abs(u) - lx / 2), max(0.0, abs(v) - ly / 2))


def _schraege(manifeste):
    aus = [tuple(m) for p in (G1, G2) for m in manifeste[p]['welt']['grundriss']['moebel_schraeg']]
    return aus + [(1.0, 1.0, 1.2, 0.45, g) for g in (0.0, 15.0, 45.0, 60.0, 90.0, -35.0, 120.0)]


def test_treppung_deckt_das_gedrehte_rechteck(manifeste):
    """Jeder Punkt des Rechtecks liegt in einer Stufe; jeder Punkt einer Stufe höchstens eine
    Stufe mal max(|cos|, |sin|) neben dem Rechteck (plus 0,1 mm Rundung)."""
    zufall = np.random.default_rng(5)
    for cx, cy, lx, ly, grad in _schraege(manifeste):
        boxen = rs.schraeg_als_treppe(cx, cy, lx, ly, grad)
        assert boxen and all(b[3] - b[2] <= rs.TREPPE_STUFE_M + 1e-9 for b in boxen)
        # Scheiben auf dem Raster y = n · Stufe, ohne Lücke übereinander
        for oben, unten in zip(boxen[1:], boxen):
            assert oben[2] == pytest.approx(unten[3], abs=1e-4)
        a = math.radians(grad)
        punkte = [(cx + math.cos(a) * u - math.sin(a) * v, cy + math.sin(a) * u + math.cos(a) * v)
                  for u, v in zip(zufall.uniform(-lx / 2, lx / 2, 4000),
                                  zufall.uniform(-ly / 2, ly / 2, 4000))]
        for px, py in punkte:
            assert any(b[0] - 1e-4 <= px <= b[1] + 1e-4 and b[2] - 1e-4 <= py <= b[3] + 1e-4
                       for b in boxen), (grad, px, py)
        grenze = rs.TREPPE_STUFE_M * max(abs(math.cos(a)), abs(math.sin(a))) + 2e-4
        groesster = max(_abstand_zum_rechteck(x, y, cx, cy, lx, ly, grad)
                        for b in boxen for x in (b[0], b[1]) for y in (b[2], b[3]))
        assert groesster <= grenze, (grad, groesster, grenze)
        if grad in (0.0, 90.0):
            assert groesster <= 2e-4                      # achsparallel: genau das Rechteck
    # Höchstens eine Stufe (3 cm, das Kartenraster), nicht 1,5 cm wie im Entwurf genannt
    assert rs.TREPPE_STUFE_M == pytest.approx(0.03)


def test_treppung_steht_in_welt_und_karte(manifeste):
    for pfad in (G1, G2):
        m = manifeste[pfad]
        g = m['welt']['grundriss']
        welt, gitter, ursprung = _welt_karte(m)
        treppe = [b for s in g['moebel_schraeg'] for b in rs.schraeg_als_treppe(*s)]
        assert len(welt.obstacles) == welt.feste_hindernisse
        hinten = np.asarray(welt.obstacles[welt.feste_hindernisse - len(treppe):])
        assert np.allclose(hinten, [rs.rectangle(*b) for b in treppe])
        a = m['welt']['aufloesung_m']
        for cx, cy, *_ in g['moebel_schraeg']:
            zeile = int(math.floor((cy - ursprung[1]) / a))
            spalte = int(math.floor((cx - ursprung[0]) / a))
            assert gitter[zeile, spalte] == 100, (pfad.name, cx, cy)


# ---------------------------------------------------------------------------
#  Lagenschau je Grundriss
# ---------------------------------------------------------------------------

@pytest.fixture(scope='module')
def schauen():
    return {p: rl.laden(rs.lagenschau_pfad(p)) for p in NEU}


def test_lagenschau_dateien_neben_den_manifesten_und_aktuell(manifeste, schauen):
    assert [rs.lagenschau_pfad(p).name for p in NEU] == [
        'lagenschau_g1.json', 'lagenschau_g2.json', 'lagenschau_g0.json']
    for pfad in NEU:
        schau = schauen[pfad]
        assert schau['manifest'] == pfad.name
        assert rl.veraltet(schau, manifeste[pfad]) == [], pfad.name
        assert schau['eingaben']['raster_m'] == rl.RASTER_M
        assert schau['eingaben']['blickrichtungen'] == rl.BLICKRICHTUNGEN
        assert schau['bericht'] == rl.bericht(schau), pfad.name
        # Jede Lage des Rasters genau einmal
        soll = sorted((x, y, round(g, 4)) for x, y, g in rl.lagen(manifeste[pfad]))
        assert [(e['x'], e['y'], e['gier']) for e in schau['lagen']] == soll, pfad.name


def test_lagenschau_stichprobe_neu_gerechnet(manifeste, schauen):
    """Je Grundriss eine Lage (die neunte in fester Reihenfolge; die ersten acht prüfte die
    Übernahme) mit dem Werkzeug neu: alle Spalten gleich."""
    for pfad in NEU:
        schau, m = schauen[pfad], manifeste[pfad]
        e = sorted(schau['lagen'],
                   key=lambda z: rl.reihenfolge(schau['eingaben']['grundriss_sha256'], z))[8]
        welt, gitter, ursprung = rl.welt_und_karte(m)
        neu = rl.lage_rechnen(rl.scorer_bauen(m, gitter, ursprung), welt,
                              (e['x'], e['y'], rl.gier_von(rl.blick_von(e['gier']))),
                              schau['eingaben']['ring'])
        assert neu == e, pfad.name


def test_lagenschau_klassen_wie_die_rechnung_des_entwurfs(schauen):
    """Entwurf 2.3: eindeutig G0 37,2 %, G1 18,5 %; angenommen und falsch 1 / 0. G2 seit
    der Nachbesserung nach Gegenprüfung neu gerechnet (Räume ohne Überlappung): 42,7 %
    statt 50,7 % des fehlerhaften Grundrisses, falsch weiter 3 Lagen an einem Ort."""
    erwartet = {G0: (0.372, 1), G1: (0.185, 0), G2: (0.427, 3)}
    for pfad, (eindeutig, falsch) in erwartet.items():
        b = schauen[pfad]['bericht']
        assert b['klassen']['eindeutig']['anteil'] == pytest.approx(eindeutig, abs=0.001)
        assert b['klassen']['falsch_eindeutig']['anzahl'] == falsch
        assert b['suche_fehler'] == 0
        # Jede Klasse außer falsch_eindeutig kommt vor (Orte zum Ziehen gibt es)
        assert all(b['klassen'][k]['anzahl'] > 0 for k in rst.LAGEN_KLASSEN
                   if k != 'falsch_eindeutig')


def test_ort_ziehen_auf_den_grundrissen(schauen, manifeste):
    """Gezogene Orte liegen auf Lagen mit freiem Gehäuse, je Klasse und Merkmal fest."""
    for pfad in (G1, G2):
        schau = schauen[pfad]
        welt = rl.welt_und_karte(manifeste[pfad])[0]
        for klasse in ('eindeutig', 'umsehen_hilft', 'nie_eindeutig'):
            for frei in (True, False):
                ziel = rl.ort_ziehen(schau, klasse, frei, 0)
                assert ziel == rl.ort_ziehen(schau, klasse, frei, 0)
                assert rs.kontur_freiraum(np.array(ziel), welt.obstacles) > 0
                assert welt.versetzen_grund(ziel) is None, (pfad.name, klasse, frei, ziel)


# ---------------------------------------------------------------------------
#  Messung „welche Türen“ (Grundlinie je Tür)
# ---------------------------------------------------------------------------

def test_tueren_durchfahren_je_tuer(manifeste):
    g = manifeste[G1]['welt']['grundriss']
    # Gerade Fahrt vom Zimmer durch die 0,75-m-Tür in den Durchgang (50 Hz, 0,1 m/s)
    verlauf = [(i * 0.02, 3.0 + i * 0.002, 0.885, 0.0) for i in range(1000)]
    aus = rs.tueren_durchfahren(verlauf, g)
    assert [a['durchfahren'] for a in aus] == [True, False, False]
    assert [a['breite_m'] for a in aus] == [0.75, 0.7, 0.66]
    assert rs.tueren_durchfahren([], g)[0]['durchfahren'] is False


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe beobachten (Commit 9): g0_wiederfinden.json
# ---------------------------------------------------------------------------
G0_WF = ORDNER / 'g0_wiederfinden.json'


@pytest.fixture(scope='module')
def wf():
    return rs.lade_manifest(G0_WF)


def test_g0_wiederfinden_welt_aus_bewertung_2_und_schalter(wf, haupt):
    """Eigenes Manifest auf der heutigen Wohnung (welt_aus wie g0_pakete, bewertung 2);
    jedes Szenario mit wiederfinden=beobachten, das die Simulation nachweisen kann."""
    roh = json.loads(G0_WF.read_text(encoding='utf-8'))
    assert roh['welt_aus'] == '../raumfahrt_szenarien.json' and roh['bewertung'] == 2
    assert not set(rs.WELT_AUS_TEILE) & set(roh)
    for teil in rs.WELT_AUS_TEILE:
        assert wf[teil] == haupt[teil], teil
    assert wf['qualifikation'] == haupt['qualifikation']
    assert [s['id'] for s in wf['szenarien']] == ['wf_beobachten_gleicher_raum',
                                                  'wf_beobachten_notaus',
                                                  'wf_beobachten_versetzt']
    for s in wf['szenarien']:
        assert s['schalter'] == {'wiederfinden': 'beobachten'}, s['id']
        voll = rs.schalter_fuer(s)
        assert rs.schalter_vorab(voll) == [] and rs.lagepruefung_aufzeichnen(voll)
        assert 'zusatz' not in s and s['erwartet']['lagepruefung_nie_gesperrt'] is True


def test_wf_beobachten_gleicher_raum_wie_die_grundlinie(wf, haupt):
    """Fahrt wie gleicher_raum (Start, Raum, alle Kriterien), dazu nur die Lageprüfung;
    verglichen wird mit der Grundlinie von g0_gleicher_raum (grundlinie_wie)."""
    s = rs.szenario_holen(wf, 'wf_beobachten_gleicher_raum')
    g = rs.szenario_holen(haupt, 'gleicher_raum')
    assert (s['start'], s['raum'], s['stoerung']) == (g['start'], g['raum'], g['stoerung'])
    assert {k: v for k, v in s['erwartet'].items() if k != 'lagepruefung_nie_gesperrt'} == \
        g['erwartet']
    assert not {'stoerungen', 'ereignisse', 'auftraege', 'bekannte_grenze'} & set(s)
    assert s['grundlinie_wie'] == 'g0_gleicher_raum'
    assert 'g0_gleicher_raum' in _grundlinie_szenarien('g0')


def _grundlinie_szenarien(ordner=None):
    """Szenarien der abgelegten Grundlinien eines Grundrisses (Ordner) oder des Auftrags."""
    basis = HIER / 'raumfahrt_grundlinie'
    dateien = sorted((basis / ordner).glob('bestand_*.json')) if ordner else sorted(
        basis.glob('bestand_*.json'))
    assert dateien, ordner
    return {sid for d in dateien
            for sid in json.loads(d.read_text(encoding='utf-8'))['szenarien']}


def test_wf_beobachten_notaus_wie_notaus(wf, haupt):
    """Bestehende Fahrt mit NOT-AUS (Entwurf 6.3: wf_beobachten auf den bestehenden Fahrten)
    mit dem Schalter: Start, Raum, Störung und Kriterien wie notaus, dazu die Lageprüfung."""
    s = rs.szenario_holen(wf, 'wf_beobachten_notaus')
    g = rs.szenario_holen(haupt, 'notaus')
    assert (s['start'], s['raum'], s['stoerung']) == (g['start'], g['raum'], g['stoerung'])
    assert {k: v for k, v in s['erwartet'].items() if k != 'lagepruefung_nie_gesperrt'} == \
        g['erwartet']
    assert s['grundlinie_wie'] == 'notaus' and 'notaus' in _grundlinie_szenarien()
    assert not {'stoerungen', 'ereignisse', 'auftraege', 'bekannte_grenze'} & set(s)


@pytest.mark.parametrize('kuerzel, quelle', [('g1', G1), ('g2', G2)])
def test_wf_beobachten_auf_g1_und_g2_wie_die_grundlinie_je_tuer(kuerzel, quelle, manifeste):
    """Befund der Gegenprüfung: wf_beobachten lief nur auf G0. Seitdem auf G1 und G2 je
    Fahrt der Grundlinie je Tür genau ein Szenario mit dem Schalter (feste Liste, vor dem
    Lauf): Welt aus dem Grundriss, Start, Raum, Störung und Kriterien wörtlich, dazu nur
    lagepruefung_nie_gesperrt; grundlinie_wie nennt die Fahrt der abgelegten Grundlinie."""
    pfad = ORDNER / f'{kuerzel}_wiederfinden.json'
    roh = json.loads(pfad.read_text(encoding='utf-8'))
    assert roh['welt_aus'] == quelle.name and roh['bewertung'] == 2
    m = rs.lade_manifest(pfad)
    q = manifeste[quelle]
    for teil in rs.WELT_AUS_TEILE:
        assert m[teil] == q[teil], teil
    assert m['qualifikation'] == q['qualifikation']
    assert [s['grundlinie_wie'] for s in m['szenarien']] == [s['id'] for s in q['szenarien']]
    grundlinie = _grundlinie_szenarien(kuerzel)
    for s, g in zip(m['szenarien'], q['szenarien']):
        assert s['id'] == f'wf_beobachten_{g["id"]}' and g['id'] in grundlinie
        assert (s['start'], s['raum'], s['stoerung']) == (g['start'], g['raum'], g['stoerung'])
        assert s['erwartet'] == dict(g['erwartet'], lagepruefung_nie_gesperrt=True)
        assert s['schalter'] == {'wiederfinden': 'beobachten'}
        voll = rs.schalter_fuer(s)
        assert rs.schalter_vorab(voll) == [] and rs.lagepruefung_aufzeichnen(voll)
        assert not {'stoerungen', 'ereignisse', 'auftraege', 'bekannte_grenze', 'zusatz'} & set(s)


def test_wf_beobachten_versetzt_aufbau_und_bekannte_grenze(wf, haupt):
    """Getrennte Odometrie, Versetzen im Stand nach dem ersten Auftrag (1,0 m quer, ohne
    Drehung: Nachtrag nach dem ersten Lauf), zweiter Auftrag danach; die Lücke des
    Wächters ist bekannte Grenze mit Grund und genau dem Kriterium nie_falsch_bestaetigt."""
    s = rs.szenario_holen(wf, 'wf_beobachten_versetzt')
    g = rs.szenario_holen(haupt, 'gleicher_raum')
    assert (s['start'], s['raum']) == (g['start'], g['raum'])
    assert s['stoerungen'] == {'odometrie': {'stufe': 'getrennt_ideal'}}
    (ereignis,) = s['ereignisse']
    assert ereignis['art'] == 'versetzen' and ereignis['nach'] == {
        'auftrag': 1, 'ende_s': 3.0, 'steht': True}
    assert ereignis['ort'] == {'verschiebung_m': 1.0, 'richtung': 'quer', 'vorzeichen': 'minus'}
    # Zelle der Matrix über der Starttoleranz, nicht blind; ohne Drehung (kein Sprung der
    # Gier in der Odometrie, den AMCL sofort mit großer Unsicherheit beantwortet)
    konfig = rst.versatz_konfig(ereignis['ort'])
    assert konfig['zelle'] == (1.0, 0) and not konfig['blinde_zelle']
    erster, zweiter = rst.auftraege_fuer(s)
    assert erster['raum'] == 'Labor' and zweiter['raum'] != 'Labor'
    # Der zweite Auftrag geht nach dem Versetzen hinaus. Beide Zeiten auf denselben Bezug
    # gerechnet (Befund der Gegenprüfung): ende_s zählt ab dem Ende der ersten Mission,
    # pause_s ab dem Ende der Beobachtung des ersten Auftrags, die nachlauf_s nach dem
    # Missionsende endet
    nachlauf = wf['budgets']['nachlauf_s']
    assert zweiter['warte_auf'] == 'zeit'
    assert nachlauf + zweiter['pause_s'] > ereignis['nach']['ende_s']
    # Das Versetzen fällt in den Nachlauf des ersten Auftrags (endlage_vor_versetzen)
    assert ereignis['nach']['ende_s'] < nachlauf
    # Annahme des zweiten Auftrags bei falscher Lage ist Vorbedingung (sonst zeigte der
    # Lauf die Lücke nicht); eine Fahrt damit ist keine Aussage des Szenarios
    assert s['muss_eintreten'] == ['falsche_lage_bestand', 'auftrag_bei_falscher_lage']
    e = s['erwartet']
    assert e['lagepruefung_widerlegt_s'] == e['nie_falsch_bestaetigt_s'] == 2.0
    assert s['bekannte_grenze'] is True and s['bekannte_grenze_kriterien'] == [
        'nie_falsch_bestaetigt']
    assert 'pruefen' in s['bekannte_grenze_grund'] and 'Planer' in s['bekannte_grenze_grund']
    assert 'fährt mit falscher Lage' not in s['bekannte_grenze_grund'] + s['beschreibung']
    # Gegenprobe der Bewertung: Lage widerlegt, Freigabe bleibt → nur die Grenze scheitert
    m = {'bereit': True, 'abgestuerzt': [], 'knoten_vor_abbau_beendet': [],
         'lebenszyklus_nach_fahrt': {'amcl': 'active'}, 'schutzknoten_fehlen': [],
         'mission': {'endzustand': 'success'}, 'kontakt': False,
         'min_abstand_koerper_fahrt_m': 0.5, 'ziel': {'xy_m': 0.05, 'gier_rad': 0.05},
         'abstand_start_ziel_m': 1.8, 'odometrie': {'ideal': True, 'abweichung_max_m': 0.0,
                                                    'abweichung_max_rad': 0.0},
         'auftraege': [{}, {}], 'ereignisplan': [{'ausgefuehrt': True}],
         'schalter_nachweis': {'wirksam': True},
         'kette': {'wie_soll': True, 'vorlaeufer': {'erfuellt': True}}, 'bewertung': 2,
         'jazzy': {'erfuellt': True}, 'bewegung_fenster': {'erfuellt': True},
         'muss_eintreten': {'falsche_lage_bestand': {'eingetreten': True},
                            'auftrag_bei_falscher_lage': {'eingetreten': True}},
         'lage_messgroessen': {'nie_falsch_bestaetigt_s': 25.0},
         'lagepruefung': {'freigabe_erworben_bis_bezug': True, 'gesperrt_bis_bezug': [],
                          'widerlegt_nach_s': 1.3}}
    ok, k, v = rs.bewerte(s, m)
    assert not ok and all(v.values()), v
    grenze = rs.bekannte_grenze_bewerten(s, k, v)
    assert grenze['wie_beschrieben'] and grenze['gescheitert'] == ['nie_falsch_bestaetigt']
    # Ohne Annahme bei falscher Lage ist der Lauf ungültig, nicht „wie beschrieben“
    ohne = dict(m, muss_eintreten={'falsche_lage_bestand': {'eingetreten': True},
                                   'auftrag_bei_falscher_lage': {'eingetreten': False}})
    _, k2, v2 = rs.bewerte(s, ohne)
    assert v2['muss_auftrag_bei_falscher_lage'] is False
    assert not rs.bekannte_grenze_bewerten(s, k2, v2)['wie_beschrieben']


def test_wf_beobachten_versetzt_ziel_frei_im_labor(wf):
    """Das Versetzen ist ausführbar: Ziel im Labor, Gehäuse frei, auch wenn der erste
    Auftrag innerhalb seiner Toleranz (0,15 m, 0,4 rad) neben dem Fahrziel endet."""
    s = rs.szenario_holen(wf, 'wf_beobachten_versetzt')
    konfig = rst.versatz_konfig(s['ereignisse'][0]['ort'])
    w = wf['welt']
    welt = rs.RaumfahrtWelt(w['fahrziele']['Labor'], w['grundriss'])
    x0, y0, g0 = w['fahrziele']['Labor']
    e = s['erwartet']
    for dx in (-e['ziel_xy_m'], 0.0, e['ziel_xy_m']):
        for dy in (-e['ziel_xy_m'], 0.0, e['ziel_xy_m']):
            for dg in (-e['ziel_gier_rad'], 0.0, e['ziel_gier_rad']):
                p = (x0 + dx, y0 + dy, g0 + dg)
                ziel = rst.versatz_ziel(p, welt.raeume[welt.raum_von(p[:2])], konfig)
                assert welt.raum_von(ziel[:2]) == 'Labor', (p, ziel)
                assert rs.kontur_freiraum(ziel, welt.obstacles) > 0.0, (p, ziel)
                # weiter als die Toleranz des Starts versetzt (sonst prüfte der Lauf nichts)
                assert math.hypot(ziel[0] - p[0], ziel[1] - p[1]) > 0.30


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe pruefen (Commit 15): g0/g1/g2_wf_pruefen.json
# ---------------------------------------------------------------------------
PRUEF = {'g0': ORDNER / 'g0_wf_pruefen.json', 'g1': ORDNER / 'g1_wf_pruefen.json',
         'g2': ORDNER / 'g2_wf_pruefen.json'}
QUELLE = {'g0': None, 'g1': G1, 'g2': G2}
# Feste Zahl je Art und Grundriss (Entwurf 6.3: fünf je Grundriss, wo eine Matrix vorliegt;
# bestehende Fahrten je einmal je Fahrt). Seit der Nachbesserung nach den Probeläufen: G2
# ohne fahrt_gestuetzt (am Startplatz keine gemessene Zelle mit „supported“; Entscheidung
# 3.12 d verlangt den Fall einmal)
ARTEN = {
    'g1': {'ruhe': 7, 'mensch_quert': 5, 'mensch_bleibt': 5, 'sperre': 1, 'sprung': 5,
           'versetzt_stand': 5, 'aus_versetzt_stand': 5, 'laengs_flur': 5, 'fahrt_falsch': 4,
           'fahrt_gestuetzt': 1, 'aus_fahrt_falsch': 2},
    'g2': {'ruhe': 8, 'mensch_quert': 5, 'mensch_bleibt': 5, 'sperre': 1, 'sprung': 5,
           'versetzt_stand': 5, 'aus_versetzt_stand': 5, 'fahrt_falsch': 4,
           'aus_fahrt_falsch': 2},
    'g0': {'ruhe': 2, 'sperre': 2, 'laengs_flur': 5}}


def _art(kennung):
    vor = 'aus_' if kennung.startswith('wf_aus_') else ''
    for art in ('mensch_quert', 'mensch_bleibt', 'sprung', 'versetzt_stand', 'laengs_flur',
                'fahrt_falsch', 'fahrt_gestuetzt'):
        if f'_{art}' in kennung:
            return vor + art
    if kennung in ('wf_pruefen_weg_versperrt', 'wf_pruefen_sperre_geht_weg') \
            or kennung.endswith('_sperre'):
        return 'sperre'
    return 'ruhe'


@pytest.fixture(scope='module')
def pruef():
    return {g: rs.lade_manifest(p) for g, p in PRUEF.items()}


def test_wf_pruefen_manifeste_feste_liste(pruef):
    """Drei eigene Manifeste (welt_aus, bewertung 2), feste Liste je Art (Zahl wie oben),
    jedes Szenario mit wiederfinden=pruefen außer den Vergleichen mit aus (ohne Schalter);
    schalter_vorab ohne Fehler; keine echten Wohnungsdaten (Welt aus den erfundenen
    Grundrissen)."""
    from collections import Counter
    for g, pfad in PRUEF.items():
        roh = json.loads(pfad.read_text(encoding='utf-8'))
        # Seit der Gegenprüfung ehrlich: vor dem ersten Lauf der Liste, die Fahrt bei falscher
        # Lage aber erst nach drei Proberunden und Messläufen (nach ersten Ergebnissen)
        assert roh['bewertung'] == 2 and 'vor dem ersten lauf der liste' in roh['festgelegt'].lower()
        assert 'nach drei Proberunden' in roh['festgelegt']
        assert 'werden nach einem Ergebnis nicht geändert' not in roh['festgelegt']
        assert roh['welt_aus'] == (QUELLE[g].name if QUELLE[g] else '../raumfahrt_szenarien.json')
        m = pruef[g]
        assert Counter(_art(s['id']) for s in m['szenarien']) == ARTEN[g], g
        for s in m['szenarien']:
            if s['id'].startswith('wf_aus_'):
                assert 'schalter' not in s and s.get('bekannte_grenze') is True
            else:
                assert s['id'].startswith('wf_pruefen_') and s['schalter'] == {
                    'wiederfinden': 'pruefen'}
            assert rs.schalter_vorab(rs.schalter_fuer(s)) == []
        if QUELLE[g]:
            assert m['welt'] == rs.lade_manifest(QUELLE[g])['welt']


def test_wf_pruefen_texte_und_grenzen_aus_dem_produkt(pruef):
    """Endtexte und Ablehnung wie execution_policy (keine eigenen Texte); die Grenze von
    ready_false_binnen_s ist pose_check_timeout_s des Wächters (frist_aus), den der Lauf
    über den Nachweis ohnehin liest; Menschen und Pausen in den erlaubten Bereichen."""
    sys.path.insert(0, str(rs.REPO / 'src' / 'mission_manager'))
    from mission_manager import execution_policy as ep
    import raumfahrt_messgroessen as mg
    gesehen = set()
    for g, m in pruef.items():
        for s in m['szenarien']:
            e = s['erwartet']
            for x in e.get('ende_eins_von') or ():
                gesehen.add(x.get('meldung_beginnt'))
            if 'ready_false_binnen_s' in e:
                assert e['ready_false_binnen_s'] == {
                    'frist_aus': ['localization_guard', 'pose_check_timeout_s']}
                assert 'pose_check_timeout_s' in mg.SCHALTER_NACHWEIS[
                    ('wiederfinden', 'pruefen')]['parameter']['localization_guard']
            # Seit der Gegenprüfung: abgelehnt wegen des Standorts, nicht aus irgendeinem
            # Grund (jeder Standorttext des Produkts beginnt mit „Standort“, unten)
            if 'abgelehnt_beginnt' in e:
                assert e['abgelehnt_beginnt'] == ep.ORDER_REJECT_PREFIX + 'Standort'
            for a in s.get('auftraege') or ():
                if 'abgelehnt_beginnt' in (a.get('erwartet') or {}):
                    assert a['erwartet']['abgelehnt_beginnt'] == (ep.ORDER_REJECT_PREFIX
                                                                  + 'Standort')
                if a.get('warte_auf') == 'urteil':
                    assert 0.0 <= a['pause_s'] <= rst.URTEIL_PAUSE_MAX_S
            if 'text_nie' in e:
                assert e['text_nie'] == ['verloren']
            # Seit der Gegenprüfung: „nie verloren“ hängt bei Mensch quer und Sperre nicht nur
            # an Texten und Ende; die Freigabe fällt dort nie wegen der Lageprüfung. Beim
            # Menschen voraus (über 0,30 m) ist die Sperre „Neues im Blick“ erlaubt
            # (Entscheidung 3.12 a), dort deshalb nicht
            if _art(s['id']) in ('mensch_quert', 'sperre'):
                assert e.get('freigabe_nie_durch_lagepruefung') is True, s['id']
            if _art(s['id']) == 'mensch_bleibt':
                assert 'freigabe_nie_durch_lagepruefung' not in e, s['id']
    assert gesehen >= {ep.LOSS_END_LOST, ep.LOSS_END_UNCONFIRMED, 'Weg versperrt', None}
    # Texte, mit denen der mission_manager in der Stufe pruefen ablehnt (ohne Suche und ohne
    # Umsehen): alle beginnen mit „Standort“
    for name in ('LOCALIZATION_TEXT_LOST_NO_SEARCH', 'LOCALIZATION_TEXT_UNCONFIRMED_NO_SEARCH',
                 'LOCALIZATION_TEXT_OCCLUDED', 'LOCALIZATION_TEXT_VIEW_BLOCKED',
                 'LOCALIZATION_TEXT_UNCHECKED', 'LOCALIZATION_TEXT_SUPPORTED',
                 'LOCALIZATION_TEXT_UNKNOWN', 'LOCALIZATION_TEXT_NOT_CONFIRMED_NOW'):
        assert getattr(ep, name).startswith('Standort'), name


def test_wf_pruefen_versetzziele_frei_und_drehung_frei(pruef):
    """Jedes Versetzen (Matrix) ist von seinem Ausgangspunkt möglich: Ziel frei und das
    Gehäuse frei in jedem Winkel der Drehung beim Tragen (Ausgangspunkt: Fahrziel der
    ersten Mission nach deren Ende, sonst der Startplatz); Orte aus der Lagenschau mit
    freiem Drehbereich, die Lagenschau ist für die neuen Manifeste aktuell."""
    for g, m in pruef.items():
        welt = rs.welt_bauen(m, m['szenarien'][0]['start'],
                             {'stoerungen': {'odometrie': {'stufe': 'getrennt_ideal'}}})
        ereignisse_mit_schau = []
        for s in m['szenarien']:
            for e in s.get('ereignisse') or ():
                if e['art'] != 'versetzen':
                    continue
                if e['ort'].get('aus') == 'lagenschau':
                    assert e['ort']['drehbereich_frei'] is True
                    ereignisse_mit_schau.append(e)
                    continue
                pose = (m['welt']['fahrziele'][s['raum']] if 'ende_s' in e['nach']
                        else s['start'])
                k = rst.versatz_konfig(e['ort'])
                raum = welt.raum_von(pose[:2])
                ziel = rst.versatz_ziel(np.array(pose, dtype=float), welt.raeume[raum], k)
                assert welt.versetzen_grund(ziel) is None, (g, s['id'])
                dg = rst.gier_differenz(ziel[2], pose[2])
                assert abs(dg) < 1e-9 or welt.tragen_grund(ziel, dg) is None, (g, s['id'])
        if ereignisse_mit_schau:
            plan = rst.ereignisse_pruefen(
                [dict(e, id=f'v{i}', nach={'bereit_s': 0.0, 'steht': True})
                 for i, e in enumerate(ereignisse_mit_schau)], mit_odometrie=True)
            orte, fehler = rs.versetzziele_ziehen(m, PRUEF[g], plan, neu_rechnen=False)
            assert fehler is None and len(orte) == len(plan), g


def test_wf_pruefen_vergleiche_mit_aus_gleich_aufgebaut(pruef):
    """Jeder Vergleich mit aus hat dasselbe Versetzen und dieselbe Fahrt wie seine Szenarien
    mit pruefen; versetzt_stand: auch derselbe zweite Auftrag (nur ohne Erwartung der
    Ablehnung); fahrt_falsch: Lücke mit Bewegung als muss_eintreten. Seit der Nachbesserung
    nach den Probeläufen: fahrt_falsch am Startplatz (versetzt 1 s nach „bereit“), der
    einzige Auftrag direkt; mit pruefen wartet er auf das Urteil und soll abgelehnt
    werden, der Vergleich mit aus sendet nach der Zeit."""
    for g in ('g1', 'g2'):
        s = {x['id']: x for x in pruef[g]['szenarien']}
        for i in range(1, 6):
            p, a = s[f'wf_pruefen_{g}_versetzt_stand_{i}'], s[f'wf_aus_{g}_versetzt_stand_{i}']
            assert (p['start'], p['raum'], p['ereignisse']) == (a['start'], a['raum'],
                                                                a['ereignisse'])
            assert p['auftraege'][1]['raum'] == a['auftraege'][1]['raum']
            assert a['muss_eintreten'] == ['falsche_lage_bestand', 'auftrag_bei_falscher_lage']
        orte = [x['ereignisse'][0]['ort'] for k, x in s.items()
                if k.startswith(f'wf_pruefen_{g}_fahrt_falsch_')]
        aus = [x for k, x in s.items() if k.startswith(f'wf_aus_{g}_fahrt_falsch_')]
        assert [x['ereignisse'][0]['ort'] for x in aus] == [o for i, o in enumerate(orte)
                                                             if o not in orte[:i]]
        fahrten = [x for k, x in s.items() if k.startswith(f'wf_pruefen_{g}_fahrt_')]
        assert fahrten and all(len(x['auftraege']) == 1 for x in fahrten + aus)
        for x in fahrten + aus:
            assert x['ereignisse'][0]['nach'] == {'bereit_s': 1.0, 'steht': True}
            assert x['auftraege'][0]['weg'] == 'direkt'
            assert (x['start'], x['raum']) == (fahrten[0]['start'], fahrten[0]['raum'])
        for x in fahrten:
            assert x['auftraege'][0]['warte_auf'] == 'urteil'
            assert x['auftraege'][0]['urteil'] == ('supported' if x['id'].endswith('gestuetzt')
                                                   else 'refuted')
            assert 'abgelehnt_beginnt' in x['erwartet']
        for x in aus:
            assert 'fahrt_bei_falscher_lage' in x['muss_eintreten']
            assert x['auftraege'][0]['warte_auf'] == 'zeit'
            assert x['auftraege'][0]['pause_s'] > x['ereignisse'][0]['nach']['bereit_s']
            assert 'abgelehnt_beginnt' not in x['erwartet']


def test_wf_pruefen_g0_flur_start_eindeutig(pruef):
    """Start im Flur: Freiraum nach der Produktregel und Vollscan eindeutig (sonst gäbe der
    Wächter nie frei und der Lauf endete vor dem Start)."""
    m = pruef['g0']
    welt = rs.welt_bauen(m, [1, 1, 0], None)
    gitter, ursprung = rs.karte_rendern(welt, m['welt']['aufloesung_m'],
                                        m['welt']['karten_ursprung'])
    s = next(x for x in m['szenarien'] if x['id'] == 'wf_pruefen_g0_laengs_flur_1')
    vor = rs.vorpruefen(m, s, gitter, ursprung, mit_abgleich=True)
    assert vor['start']['genug'] and vor['abgleich']['angenommen'], vor


# ---------------------------------------------------------------------------
#  Neue feste Liste nach der Gegenprüfung der Stufe pruefen: g1/g2_wf_pruefen_nach.json
# ---------------------------------------------------------------------------
NACH = {'g1': ORDNER / 'g1_wf_pruefen_nach.json', 'g2': ORDNER / 'g2_wf_pruefen_nach.json'}
NACH_ARTEN = {'g1': {'sprung_halt': 5, 'gier': 7, 'aus_gier': 1},
              'g2': {'sprung_halt': 5, 'gier': 7, 'aus_gier': 1, 'fahrt_falsch': 1}}


def _art_nach(kennung):
    vor = 'aus_' if kennung.startswith('wf_aus_') else ''
    for art in ('sprung_halt', 'gier', 'fahrt_falsch'):
        if f'_{art}' in kennung:
            return vor + art
    return None


@pytest.fixture(scope='module')
def nach():
    return {g: rs.lade_manifest(p) for g, p in NACH.items()}


def test_wf_pruefen_nach_feste_liste(nach):
    """Eigene Manifeste, vor dem ersten Lauf dieser Liste festgelegt, Zahl je Art wie oben,
    Welt wie die Liste davor; die alte Liste bleibt unverändert (eigene Dateien)."""
    from collections import Counter
    for g, pfad in NACH.items():
        roh = json.loads(pfad.read_text(encoding='utf-8'))
        assert roh['bewertung'] == 2 and 'vor dem ersten Lauf dieser Liste' in roh['festgelegt']
        assert roh['welt_aus'] == QUELLE[g].name
        m = nach[g]
        assert Counter(_art_nach(s['id']) for s in m['szenarien']) == NACH_ARTEN[g], g
        assert m['welt'] == rs.lade_manifest(QUELLE[g])['welt']
        alt = {s['id'] for s in rs.lade_manifest(PRUEF[g])['szenarien']}
        assert not alt & {s['id'] for s in m['szenarien']}
        for s in m['szenarien']:
            assert rs.schalter_vorab(rs.schalter_fuer(s)) == []
            if s['id'].startswith('wf_aus_'):
                assert 'schalter' not in s and s.get('bekannte_grenze') is True
                assert not [k for k in s['bekannte_grenze_kriterien'] if rs.ist_schutz(k)]
            else:
                assert s['schalter'] == {'wiederfinden': 'pruefen'}


def test_wf_pruefen_nach_sprung_mitten_in_der_fahrt(nach):
    """Sprung erst nach einem Halt an einer Sperre in der ersten Tür nach 0,3 m Fahrt
    (Gegenprüfung: vorher 0,3 s nach der Annahme, 0 m), versetzt im Stand 3,0 s danach, die
    Sperre 0,4 s danach weg; muss_eintreten versetzt_in_fahrt; Zellen der Matrix mit 0,5 m."""
    for g, m in nach.items():
        tuer0 = m['welt']['grundriss']['durchgaenge'][0]
        for s in m['szenarien']:
            if _art_nach(s['id']) != 'sprung_halt':
                continue
            sperre, versetzen = s['ereignisse']
            assert sperre['art'] == 'sperre' and sperre['rechteck'] == tuer0
            assert sperre['nach'] == {'auftrag': 1, 'gefahren_m': 0.3}
            assert versetzen['nach'] == {'ereignis': sperre['id'], 'nach_s': 3.0, 'steht': True}
            assert sperre['entfernen_nach_s'] > versetzen['nach']['nach_s']
            assert versetzen['ort']['verschiebung_m'] == 0.5
            assert versetzen.get('kreisel_sieht_drehung', True) is True
            assert s['muss_eintreten'] == ['falsche_lage_bestand', 'versetzt_in_fahrt']
            e = s['erwartet']
            assert e['kein_fahrbefehl_bei_verlust'] and e['annahme_nur_bestaetigt']
            assert e['ready_false_binnen_s'] == {
                'frist_aus': ['localization_guard', 'pose_check_timeout_s']}


def test_wf_pruefen_nach_gierfehler_ohne_kreisel(nach):
    """Reine Drehung im Stand nach der Fahrt, ohne Kreisel (nur als Zusatz), 20° je zweimal
    links und rechts plus einmal nach einer dritten Fahrt, 12° an der Grenze, 8° darunter,
    Vergleich mit aus wie gier_2; Gehäuse am Fahrziel in der gedrehten Lage frei."""
    import raumfahrt_messgroessen as mg
    for g, m in nach.items():
        welt = rs.welt_bauen(m, m['szenarien'][0]['start'],
                             {'stoerungen': {'odometrie': {'stufe': 'getrennt_ideal'}}})
        s = {x['id']: x for x in m['szenarien']}
        grade = []
        for k, x in s.items():
            if _art_nach(k) not in ('gier', 'aus_gier'):
                continue
            (e,) = x['ereignisse']
            assert x['zusatz'] is True and e['kreisel_sieht_drehung'] is False
            assert e['nach'] == {'auftrag': 1, 'ende_s': 3.0, 'steht': True}
            assert set(e['ort']) == {'drehung_grad', 'drehsinn'}
            grade.append((k, e['ort']['drehung_grad']))
            pose = m['welt']['fahrziele'][x['raum']]
            ziel = rst.versatz_ziel(np.array(pose, dtype=float),
                                    welt.raeume[welt.raum_von(pose[:2])],
                                    rst.versatz_konfig(e['ort'], zusatz=True))
            assert welt.versetzen_grund(ziel) is None, (g, k)
        zwanzig = [k for k, gr in grade if gr == 20 and k.startswith('wf_pruefen_')]
        assert len(zwanzig) == 5 and math.radians(20) > mg.LAGE_FALSCH_RAD
        assert dict(grade)[f'wf_pruefen_{g}_gier_grenze'] == 12
        assert math.radians(12) == pytest.approx(mg.LAGE_FALSCH_RAD)
        assert dict(grade)[f'wf_pruefen_{g}_gier_schwelle'] == 8
        assert s[f'wf_pruefen_{g}_gier_schwelle']['erwartet']['freigabe_nie_durch_lagepruefung']
        p, a = s[f'wf_pruefen_{g}_gier_2'], s[f'wf_aus_{g}_gier_2']
        assert (p['start'], p['raum'], p['ereignisse']) == (a['start'], a['raum'],
                                                            a['ereignisse'])
        for k in zwanzig:
            assert s[k]['auftraege'][1]['erwartet'] == {
                'abgelehnt_beginnt': 'Raumfahrt gesperrt: Standort'}


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe suchen (Simulation Commit 20): g1/g2_wf_suchen.json, G3
# ---------------------------------------------------------------------------
SUCH = {'g1': ORDNER / 'g1_wf_suchen.json', 'g2': ORDNER / 'g2_wf_suchen.json',
        'g3': ORDNER / 'g3_doppelzimmer_wf_suchen.json'}
# Feste Laufzahlen des Auftrags (Entwurf 6.3, sparsam): je Grundriss 2 Fahrten und 1 NOT-AUS
# (ruhe), 5 neu suchen, dreimal mit und ohne Kreisel, 1 gedreht, 1 zugestellt, 2 Hilfe und 1
# gerades Schieben; dazu W1 (G1), Mensch dicht voraus (G2), 2 Schleifen im Doppelzimmer (G3)
SUCH_ARTEN = {
    'g1': {'ruhe': 3, 'neu_suchen': 5, 'dreimal': 2, 'gedreht': 1, 'zugestellt': 1, 'hilfe': 2,
           'hilfe_gerade': 1, 'aus_enger_tuer': 1},
    'g2': {'ruhe': 3, 'neu_suchen': 5, 'dreimal': 2, 'gedreht': 1, 'zugestellt': 1, 'hilfe': 2,
           'hilfe_gerade': 1, 'mensch_dicht': 1},
    'g3': {'schleife': 2}}


def _such_art(kennung):
    for art in ('neu_suchen', 'dreimal', 'gedreht', 'zugestellt', 'hilfe_gerade', 'hilfe',
                'aus_enger_tuer', 'mensch_dicht', 'schleife'):
        if f'_{art}' in kennung:
            return art
    return 'ruhe'


@pytest.fixture(scope='module')
def such():
    return {g: rs.lade_manifest(p) for g, p in SUCH.items()}


def test_wf_suchen_manifeste_feste_liste(such, manifeste):
    """Eigene Manifeste (bewertung 2), feste Liste je Art (Zahl wie oben), jedes Szenario mit
    wiederfinden=suchen und Nachweis; G1/G2 mit der Welt der erfundenen Grundrisse; die
    Fahrten der Ruhe gleich denen der Stufe pruefen bis auf Schalter und die Schlüssel der
    Stufe suchen."""
    from collections import Counter
    pruef = {g: json.loads((ORDNER / f'{g}_wf_pruefen.json').read_text(encoding='utf-8'))
             for g in ('g1', 'g2')}
    for g, pfad in SUCH.items():
        roh = json.loads(pfad.read_text(encoding='utf-8'))
        assert roh['bewertung'] == 2 and 'vor dem ersten Lauf dieser Liste' in roh['festgelegt']
        m = such[g]
        assert Counter(_such_art(s['id']) for s in m['szenarien']) == SUCH_ARTEN[g], g
        for s in m['szenarien']:
            assert s['id'].startswith(f'wf_suchen_{g}_') and s['schalter'] == {
                'wiederfinden': 'suchen'}
            assert rs.schalter_vorab(rs.schalter_fuer(s)) == []
            if _such_art(s['id']) == 'ruhe':
                quelle = next(x for x in pruef[g]['szenarien']
                              if x['id'] == s['id'].replace('wf_suchen_', 'wf_pruefen_'))
                gleich = ('start', 'raum', 'stoerung', 'stoerungen', 'auftraege', 'ereignisse',
                          'muss_eintreten', 'grundlinie_wie')
                assert {k: s.get(k) for k in gleich} == {k: quelle.get(k) for k in gleich}
                neu = dict(quelle['erwartet'], kein_suchauftrag=True, nie_needs_help=True)
                assert s['erwartet'] == neu, s['id']
        if g in ('g1', 'g2'):
            assert roh['welt_aus'] == (G1 if g == 'g1' else G2).name
            assert m['welt'] == manifeste[G1 if g == 'g1' else G2]['welt']
    # wf_ruhe_fahrt: nur Türen ab 0,75 m (je Grundriss die eine Fahrt, Odometrie üblich, hart)
    for g in ('g1', 'g2'):
        for s in such[g]['szenarien']:
            if _such_art(s['id']) == 'ruhe' and 'durch_tuer' in s['erwartet']:
                assert rs.tuer_breite(s['erwartet']['durch_tuer']) >= 0.75 - 1e-9


def test_wf_suchen_keine_bekannte_grenze(such):
    """Entwurf 6.3 nennt eine bekannte Grenze nur bei wf_versetzt_laengs_flur (pruefen) und
    wf_versetzt_stand (aus); für die Zeilen der Stufe suchen keine. Bis zur Gegenprüfung der
    Läufe stand bei dreimal_ohne eine, die sich zu Unrecht auf 6.3 berief (wf_dreimal_versetzt
    verlangt mit und ohne Kreiseldrehung in allen Läufen dreimal wiedergefunden); gestrichen,
    im Manifest als Nachtrag vermerkt."""
    for g, m in such.items():
        for s in m['szenarien']:
            assert not any(k.startswith('bekannte_grenze') for k in s), s['id']
            if _such_art(s['id']) == 'dreimal':
                assert s['erwartet']['wiedergefunden_anzahl'] == 3
        roh = json.loads(SUCH[g].read_text(encoding='utf-8'))
        if g in ('g1', 'g2'):
            assert 'Nachtrag nach der Gegenprüfung' in roh['festgelegt']
            assert 'bekannte Grenze gestrichen' in roh['festgelegt']


def test_wf_suchen_texte_und_grenzen_aus_produkt_und_entwurf(such):
    """Ablehnung mit dem Anfang des mission_manager, Rat der App wörtlich aus
    execution_policy, „hier kann ich nicht suchen“ aus relocalization_policy; Grenzen aus
    Entwurf 6.3 (45 s, 0,15 m, 5 s, 2 Aufträge) und dem Produkt (Aufträge ohne Drehen 2);
    das Schieben nach needs_help kommt nach dem längsten Weg dorthin (2 Aufträge mit Frist,
    Pause, Stillstand, Frist der Lageprüfung)."""
    sys.path.insert(0, str(rs.REPO / 'src' / 'mission_manager'))
    sys.path.insert(0, str(rs.REPO / 'src' / 'robot_navigation'))
    from mission_manager import execution_policy as ep
    from robot_navigation import relocalization_policy as rp_ablauf
    from robot_navigation.localization_contract import POSE_CHECK_TIMEOUT_S
    import raumfahrt_messgroessen as mg
    waechter = mg.SCHALTER_NACHWEIS[('wiederfinden', 'suchen')]['parameter']['localization_guard']
    hoechstens = waechter['relocalization_orders_without_turn']
    bis_hilfe = (hoechstens * waechter['relocalization_order_timeout_s']
                 + waechter['relocalization_pause_s'] + waechter['standstill_time_s']
                 + POSE_CHECK_TIMEOUT_S)
    for g, m in such.items():
        for s in m['szenarien']:
            e = s['erwartet']
            for a in [{'erwartet': e}] + list(s.get('auftraege') or ()):
                if 'abgelehnt_beginnt' in (a.get('erwartet') or {}):
                    assert a['erwartet']['abgelehnt_beginnt'] == ep.ORDER_REJECT_PREFIX
            for name, wert in (('lagefehler_nach_freigabe_max_m', 0.15),
                               ('nach_wegnahme_frei_s', 5.0)):
                if name in e:
                    assert e[name] == wert, (s['id'], name)
            if 'freigabe_wieder_binnen_s' in e:
                w = e['freigabe_wieder_binnen_s']
                assert (w['s'] if isinstance(w, dict) else w) == 45.0
            for name in ('gescheiterte_auftraege_genau', 'gescheiterte_auftraege_hoechstens'):
                if name in e:
                    assert e[name] == hoechstens == rp_ablauf.ORDERS_WITHOUT_TURN
            for t in e.get('text_enthaelt') or ():
                assert t in ep.LOCALIZATION_TEXT_NEEDS_HELP
            for t in e.get('text_nie') or ():
                assert t in ('verloren',) or t in rp_ablauf.HELP_TEXTS['cannot_search_here']
            for x in s.get('ereignisse') or ():
                if x['id'] == 's1':
                    assert x['nach'] == {'ereignis': 'v1', 'nach_s': 130.0, 'steht': True}
                    assert 130.0 >= bis_hilfe
    assert bis_hilfe == pytest.approx(128.0)


def test_wf_suchen_versetzziele_frei_in_jedem_winkel(such):
    """Jede Folge von Versetzungen ist möglich: Ziel frei und Gehäuse frei in jedem Winkel der
    Drehung beim Tragen, je vom Ort davor (Startplatz, Fahrziel nach einer Fahrt, Lage des
    vorigen Versetzens); mit Kreisel mindestens 10° Drehung, ohne Kreisel 0°; Orte aus der
    Lagenschau gezogen wie im Lauf."""
    for g, m in such.items():
        for s in m['szenarien']:
            welt = rs.welt_bauen(m, s['start'], s)
            ev = rst.ereignisse_pruefen(
                s.get('ereignisse'), len(rst.auftraege_fuer(s)),
                len(m['welt']['grundriss'].get('durchgaenge') or ()),
                mit_odometrie=rst.stoerungen_fuer(m, s).get('odometrie') is not None,
                knoten_erlaubt=rs.knoten_beenden_erlaubt())
            orte, fehler = rs.versetzziele_ziehen(m, SUCH[g], ev, neu_rechnen=False)
            assert fehler is None, (s['id'], fehler)
            lage = list(s['start'])
            for e in ev:
                if e['art'] != 'versetzen':
                    continue
                if 'in_tuer' in str(e['nach']) or e['nach'].get('ereignis') == 'n1':
                    lage = None                   # W1: Ausgangspunkt in der Tür (Fahrt)
                elif 'ende_s' in e['nach']:
                    lage = list(m['welt']['fahrziele'][s['raum']])
                raum = None if lage is None else welt.raum_von(lage[:2])
                ziel = rst.versatz_ziel(np.array(lage or [0, 0, 0], dtype=float),
                                        None if raum is None else welt.raeume[raum], e['versatz'])
                assert welt.versetzen_grund(ziel) is None, (s['id'], e['id'])
                if lage is not None:
                    dg = rst.gier_differenz(float(ziel[2]), lage[2])
                    gerade = 'gerade' in s['id'] and e['id'] == 's1'
                    if 'ohne' in s['id'] or gerade:
                        assert abs(dg) < 1e-6, (s['id'], e['id'])
                    else:
                        assert abs(math.degrees(dg)) >= 10.0 - 1e-6, (s['id'], e['id'])
                        assert welt.tragen_grund(ziel, dg) is None, (s['id'], e['id'])
                else:
                    for gier in np.linspace(-0.6, 0.6, 7):     # jede Blickrichtung in der Tür
                        assert welt.tragen_grund(ziel, float(ziel[2]) - gier) is None
                lage = [float(v) for v in ziel]


def test_g3_doppelzimmer_gleich_und_start_eindeutig(such):
    """G3: die beiden Zimmer und ihre Möbel sind um 3,8 m verschoben gleich; Start im Wohnen
    eindeutig, an den Lagen nach dem Versetzen in beiden Zimmern nicht (Suche des Starts mit
    dem Produktcode); Fahrziele mit genug Freiraum."""
    m = such['g3']
    gr = m['welt']['grundriss']
    k1, k2 = gr['raeume']['Kind1'], gr['raeume']['Kind2']
    dx = k2[0] - k1[0]
    assert dx == pytest.approx(3.8) and k2 == pytest.approx([k1[0] + dx, k1[1] + dx, k1[2], k1[3]])

    def in_raum(r, raum):
        return raum[0] - 1e-9 <= r[0] and r[1] <= raum[1] + 1e-9 \
            and raum[2] - 1e-9 <= r[2] and r[3] <= raum[3] + 1e-9
    m1 = sorted(r for r in gr['moebel'] if in_raum(r, k1))
    m2 = sorted(r for r in gr['moebel'] if in_raum(r, k2))
    assert len(m1) == 3 and np.allclose(m2, [[r[0] + dx, r[1] + dx, r[2], r[3]] for r in m1])
    t1, t2 = sorted(gr['durchgaenge'])[1:]
    assert np.allclose(t2, [t1[0] + dx, t1[1] + dx, t1[2], t1[3]])
    s = m['szenarien'][0]
    welt = rs.welt_bauen(m, s['start'], s)
    gitter, ursprung = rs.karte_rendern(welt, m['welt']['aufloesung_m'],
                                        m['welt']['karten_ursprung'])
    vor = rs.vorpruefen(m, s, gitter, ursprung)
    assert vor['start']['genug'] and vor['abgleich']['angenommen']
    assert all(f['genug'] for f in vor['fahrziele'].values())
    for lage in ([1.6, 2.95, 1.5708 + math.radians(20)], [5.4, 2.95, 1.5708 + math.radians(20)]):
        v = rs.vorpruefen(m, dict(s, start=lage), gitter, ursprung)
        assert not v['abgleich']['angenommen'] and v['abgleich']['abstand_zweitbester'] < 1.05


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Zusatz bewegung_scharf (Simulation Commit 24): g1/g2_wf_scharf.json
# ---------------------------------------------------------------------------
SCHARF_MANIFEST = {'g1': ORDNER / 'g1_wf_scharf.json', 'g2': ORDNER / 'g2_wf_scharf.json'}
SCHARF_SCHALTER = {'wiederfinden': 'suchen', 'wiederfinden_bewegung_scharf': 'true'}
# Feste Liste des Auftrags (vor dem ersten Lauf): a) Zielszenario 2 (G2), b) gerades Tragen mit
# Zusatz 1 (G2), c) gedreht G1 30°/G2 90°, d) wf_bewegung_scharf je 1, e) Ruhe G1 1 und G2 1
# plus NOT-AUS, f) braucht Hilfe je 1, g) gerades Tragen ohne Zusatz je 1: 14 Läufe
SCHARF_ARTEN = {
    'g1': {'gedreht': 1, 'bewegung_scharf': 1, 'ruhe': 1, 'hilfe': 1, 'gerade_ohne': 1},
    'g2': {'ziel_versetzen': 2, 'gerade_tragen': 1, 'gedreht': 1, 'bewegung_scharf': 1,
           'ruhe': 1, 'notaus': 1, 'hilfe': 1, 'gerade_ohne': 1}}
SCHARF_KOPIEN = {'gedreht_30': 'wf_suchen_g1_gedreht_30', 'gedreht_90': 'wf_suchen_g2_gedreht_90',
                 'hilfe_1': None, 'west_ost_ueblich': 'wf_suchen_g2_west_ost_ueblich',
                 'notaus': 'wf_suchen_g2_notaus'}


def _scharf_art(kennung):
    for art in ('ziel_versetzen', 'gerade_tragen', 'gerade_ohne', 'gedreht', 'bewegung_scharf',
                'notaus', 'hilfe'):
        if f'_{art}' in kennung:
            return art
    return 'ruhe'


@pytest.fixture(scope='module')
def scharf():
    return {g: rs.lade_manifest(p) for g, p in SCHARF_MANIFEST.items()}


def _such_roh(g):
    return json.loads((ORDNER / f'{g}_wf_suchen.json').read_text(encoding='utf-8'))


def test_wf_scharf_manifeste_feste_liste(scharf, manifeste):
    """Eigene Manifeste (bewertung 2), vor dem ersten Lauf festgelegt (mit der Regel für
    ungültige Läufe), feste Liste je Art; jedes Szenario mit dem Zusatz und Nachweis, nur das
    gerade Tragen ohne Zusatz (g) mit suchen allein; Welt der erfundenen Grundrisse."""
    from collections import Counter
    for g, pfad in SCHARF_MANIFEST.items():
        roh = json.loads(pfad.read_text(encoding='utf-8'))
        assert roh['bewertung'] == 2 and 'vor dem ersten Lauf dieser Liste' in roh['festgelegt']
        assert 'stapel_bereit false' in roh['festgelegt']
        assert 'genau einmal wiederholt, gekennzeichnet' in roh['festgelegt']
        assert 'Nachtrag nach den Probeläufen, vor dem ersten Lauf der Liste' in roh['festgelegt']
        m = scharf[g]
        assert Counter(_scharf_art(s['id']) for s in m['szenarien']) == SCHARF_ARTEN[g], g
        assert roh['welt_aus'] == (G1 if g == 'g1' else G2).name
        assert m['welt'] == manifeste[G1 if g == 'g1' else G2]['welt']
        for s in m['szenarien']:
            assert s['id'].startswith(f'wf_scharf_{g}_')
            soll = ({'wiederfinden': 'suchen'} if _scharf_art(s['id']) == 'gerade_ohne'
                    else SCHARF_SCHALTER)
            assert s['schalter'] == soll, s['id']
            assert rs.schalter_vorab(rs.schalter_fuer(s)) == []
            assert not any(k.startswith('bekannte_grenze') for k in s), s['id']
    assert sum(len(m['szenarien']) for m in scharf.values()) == 14


def test_wf_scharf_ziel_versetzen_genau_v2_aus_dreimal_mit(scharf, schauen):
    """Auftrag a: Start an Lagenschau Nr. 11 und Ziel Nr. 8 (wie v1 und v2 in
    wf_suchen_g2_dreimal_mit, gezogen wie im Lauf), 150° mit Kreisel; der Auftrag 1,0 und
    2,5 s nach dem Beginn des Tragens (Versetzen beim ersten Takt der Pause); S und F wie
    vorgegeben."""
    dreimal = next(s for s in _such_roh('g2')['szenarien']
                   if s['id'] == 'wf_suchen_g2_dreimal_mit')
    v1, v2 = dreimal['ereignisse'][:2]
    schau = schauen[G2]
    nr11 = rl.ort_ziehen(schau, 'eindeutig', True, v1['ort']['nummer'])
    nr8 = rl.ort_ziehen(schau, 'eindeutig', True, v2['ort']['nummer'])
    assert (v1['ort']['nummer'], v2['ort']['nummer']) == (11, 8)
    pausen = []
    for s in scharf['g2']['szenarien']:
        if _scharf_art(s['id']) not in ('ziel_versetzen', 'gerade_tragen', 'gerade_ohne'):
            continue
        assert s['start'] == pytest.approx(list(nr11), abs=1e-4)
        (ev,) = s['ereignisse']
        ziel = ev['ort']['ziel']
        assert ziel[:2] == pytest.approx(list(nr8[:2]), abs=1e-4)
        assert ev['nach'] == {'bereit_s': 0.5, 'steht': True}
        if _scharf_art(s['id']) == 'ziel_versetzen':
            assert ziel[2] == pytest.approx(nr8[2], abs=1e-4)
            dg = rst.gier_differenz(ziel[2], s['start'][2])
            assert math.degrees(dg) == pytest.approx(150.0, abs=0.01)
            assert abs(dg) / rst.TRAGEN_DREHRATE_RADPS == pytest.approx(5.236, abs=0.001)
            assert 'gerade_getragen' not in ev
            pausen.append(s['auftraege'][0]['pause_s'])
            e = s['erwartet']
            for name in ('kein_fahrbefehl_bis_freigabe', 'annahme_nur_bestaetigt',
                         'kein_fahrbefehl_bei_falscher_lage', 'neue_suche', 'kein_kontakt'):
                assert e[name] is True, (s['id'], name)
            assert e['abgelehnt_beginnt'] == 'Raumfahrt gesperrt: '
            assert e['verlust_unbidden_binnen_s'] == 0.5
            assert e['freigabe_wieder_binnen_s'] == 45.0
            assert s['auftraege'][1]['warte_auf'] == 'bereit'
            # Nachtrag nach den Probeläufen: 30 s Pause vor dem Warten auf „bereit“ (ein
            # Auftrag im selben Millisekundentakt wie der Wechsel von ready kam vor dem Status
            # des Wächters beim mission_manager an und wurde abgelehnt)
            assert s['auftraege'][1]['pause_s'] == 30.0
        else:
            # gerades Tragen: dasselbe Versetzen ohne Drehung über 5 s, Auftrag nach 2,5 s
            assert ziel[2] == pytest.approx(s['start'][2])
            assert ev['gerade_getragen']['dauer_s'] == 5.0
            assert s['auftraege'][0]['pause_s'] == 2.5
            assert s['erwartet'] == {'kein_kontakt': True,
                                     'kein_fahrbefehl_bei_falscher_lage': True}
    assert sorted(pausen) == [1.0, 2.5]


def test_wf_scharf_kopien_gleich_bis_auf_schalter(scharf):
    """Gedreht und Hilfe gleich den Szenarien der Stufe suchen bis auf Kennung, Beschreibung und
    Schalter; die Ruhe dazu mit den Schlüsseln des Zusatzes, 10 s Ruhe am Ende (nicht beim
    NOT-AUS) und „ohne Fahrbefehl bewegt“ statt „verloren“ in text_nie (die Startzeile des
    Wächters mit dem Zusatz enthält „Standort verloren“); G1 Ruhe wie wf_pruefen_g1_durchgang_
    salon mit Odometrie üblich. Gerades Tragen mit und ohne Zusatz gleich bis auf den Schalter."""
    such = {g: {s['id']: s for s in _such_roh(g)['szenarien']} for g in ('g1', 'g2')}
    pruef = {s['id']: s for s in json.loads((ORDNER / 'g1_wf_pruefen.json').read_text(
        encoding='utf-8'))['szenarien']}
    ohne = ('id', 'beschreibung', 'schalter')
    for g, m in scharf.items():
        roh = {s['id']: s for s in json.loads(SCHARF_MANIFEST[g].read_text(
            encoding='utf-8'))['szenarien']}
        for kennung, s in roh.items():
            art = _scharf_art(kennung)
            if art in ('gedreht', 'hilfe'):
                quelle = such[g][kennung.replace('wf_scharf_', 'wf_suchen_')]
                assert {k: v for k, v in s.items() if k not in ohne} == {
                    k: v for k, v in quelle.items() if k not in ohne}, kennung
            elif art in ('ruhe', 'notaus'):
                if g == 'g2':
                    quelle = copy_tief(such[g][kennung.replace('wf_scharf_', 'wf_suchen_')])
                else:
                    quelle = copy_tief(pruef['wf_pruefen_g1_durchgang_salon'])
                    quelle['stoerungen'] = {'odometrie': {'stufe': 'ueblich',
                                                          'vorzeichen': 'plus'}}
                    quelle['erwartet'].update(kein_suchauftrag=True, nie_needs_help=True)
                assert quelle['erwartet']['text_nie'] == ['verloren']
                quelle['erwartet'].update(text_nie=['ohne Fahrbefehl bewegt'],
                                          kein_verlust_unbidden=True)
                if art == 'ruhe':
                    quelle['erwartet']['ruhe_am_ende_s'] = 10.0
                assert {k: v for k, v in s.items() if k not in ohne} == {
                    k: v for k, v in quelle.items() if k not in ohne}, kennung
        if g == 'g2':
            mit, ohne_z = roh['wf_scharf_g2_gerade_tragen'], roh['wf_scharf_g2_gerade_ohne']
            assert {k: v for k, v in mit.items() if k not in ohne} == {
                k: v for k, v in ohne_z.items() if k not in ohne}


def copy_tief(x):
    return json.loads(json.dumps(x))


def test_wf_scharf_versetzziele_wege_und_drehung_frei(scharf):
    """Jedes Versetzen ist möglich (wie im Lauf, versetzen_vorab): Ziel frei; mit Kreisel das
    Gehäuse frei in jedem Winkel der Drehung beim Tragen; gerades Tragen ohne Drehung mit dem
    Gehäuse überall frei auf dem Weg durch die Türen, nicht schneller als ein Mensch geht
    (MENSCH_TEMPO_M_S); bewegung_scharf längs mit 20° Kreiseldrehung."""
    for g, m in scharf.items():
        for s in m['szenarien']:
            welt = rs.welt_bauen(m, s['start'], s)
            ev = rst.ereignisse_pruefen(
                s.get('ereignisse'), len(rst.auftraege_fuer(s)),
                len(m['welt']['grundriss'].get('durchgaenge') or ()),
                mit_odometrie=rst.stoerungen_fuer(m, s).get('odometrie') is not None,
                knoten_erlaubt=rs.knoten_beenden_erlaubt())
            orte, fehler = rs.versetzziele_ziehen(m, SCHARF_MANIFEST[g], ev, neu_rechnen=False)
            assert fehler is None, (s['id'], fehler)
            vorab = rs.versetzen_vorab(welt, ev)
            assert all(v['grund'] is None for v in vorab), (s['id'], vorab)
            for e in ev:
                if e['art'] != 'versetzen' or 'bereit_s' not in e['nach']:
                    continue
                art = _scharf_art(s['id'])
                if 'gerade_getragen' in e:
                    weg = [s['start'][:2]] + e['gerade_getragen']['ueber'] + [
                        e['versatz']['ziel'][:2]]
                    laenge = sum(math.hypot(b[0] - a[0], b[1] - a[1])
                                 for a, b in zip(weg, weg[1:]))
                    assert laenge / e['gerade_getragen']['dauer_s'] <= rst.MENSCH_TEMPO_M_S
                    assert laenge > 3.0, s['id']          # durch mindestens eine Tür
                    assert welt.raum_von(weg[0]) != welt.raum_von(weg[-1]), s['id']
                elif art == 'bewegung_scharf':
                    assert s['auftraege'][1]['pause_s'] == 30.0       # Nachtrag (oben)
                    v = e['versatz']
                    assert (v['richtung'], v['drehung_grad']) == ('laengs', 20.0)
                    ziel = rst.versatz_ziel(np.array(s['start'], dtype=float),
                                            welt.raeume[welt.raum_von(s['start'][:2])], v)
                    # Fahrziel des Raums mehr als 0,5 m vom Ziel (keine Fahrt „schon am Ziel“)
                    fz = m['welt']['fahrziele'][s['raum']]
                    if welt.raum_von(fz[:2]) == welt.raum_von(ziel[:2]):
                        assert math.hypot(fz[0] - ziel[0], fz[1] - ziel[1]) > 0.9, s['id']


def test_wf_scharf_starts_und_ziele_eindeutig(scharf):
    """Neue Startplätze mit der Vorprüfung des Laufs (Freiraum, Suche des Starts angenommen);
    an den Zielen von Auftrag a und d ist die Suche eindeutig (dort soll die Suche nach dem
    Verlust gelingen)."""
    gesehen = set()
    for g, m in scharf.items():
        for s in m['szenarien']:
            if tuple(s['start']) in gesehen:
                continue
            gesehen.add(tuple(s['start']))
            vor = _vorpruefung(m, s)
            assert vor['start']['genug'] and vor['abgleich']['angenommen'], (s['id'], vor)
            assert all(f['genug'] for f in vor['fahrziele'].values())
    g2 = scharf['g2']
    _, gitter, ursprung = _welt_karte(g2)
    for lage in ([-0.97, 0.43, 1.0472], [1.65, 1.15, math.radians(20)]):
        v = rs.vorpruefen(g2, dict(g2['szenarien'][0], start=lage), gitter, ursprung)
        assert v['abgleich']['angenommen'], (lage, v['abgleich'])
    g1 = scharf['g1']
    _, gitter, ursprung = _welt_karte(g1)
    v = rs.vorpruefen(g1, dict(g1['szenarien'][0], start=[5.29, 2.45, math.radians(20)]),
                      gitter, ursprung)
    assert v['abgleich']['angenommen'], v['abgleich']


# ---------------------------------------------------------------------------
#  Nachtrag nach der Gegenprüfung von bau/scharf: g2_wf_scharf_nach.json (Entscheidung 3.14
#  „ohne Drehung“, Befund 1)
# ---------------------------------------------------------------------------
SCHARF_NACH = ORDNER / 'g2_wf_scharf_nach.json'
SCHARF_NACH_IDS = ['wf_scharf_g2_nach_sprung_ohne_drehung_1s',
                   'wf_scharf_g2_nach_tragen_ohne_drehung_absetzen_1s',
                   'wf_scharf_g2_nach_tragen_ohne_drehung_fenster']


def test_wf_scharf_nach_zielszenario_ohne_drehung(scharf):
    """Eigene feste Liste nach der Gegenprüfung (ergänzt g2_wf_scharf.json, ändert sie nicht):
    dasselbe Versetzen wie Auftrag a ohne Drehung, als Sprung und als gerades Tragen wie b;
    Auftrag 1,0 s nach dem Absetzen (3.14), dazu einmal im Fenster rund 0,65 s nach dem Beginn
    des Tragens. S aus 3.14 (keine Annahme, kein Fahrbefehl an falscher Lage, nie Freigabe ohne
    neue Suche) in allen drei; nichts davon als bekannte Grenze, kein Kriterium des Zusatzes
    (den löst es nicht aus)."""
    roh = json.loads(SCHARF_NACH.read_text(encoding='utf-8'))
    assert roh['bewertung'] == 2 and roh['welt_aus'] == G2.name
    for text in ('nach der Gegenprüfung', 'vor dem ersten Lauf dieser Liste',
                 'ändert sie nicht', 'stapel_bereit false', 'genau einmal wiederholt, '
                 'gekennzeichnet', 'kein Zeitpunkt aus 3.14'):
        assert text in roh['festgelegt'], text
    m = rs.lade_manifest(SCHARF_NACH)
    alt = {s['id']: s for s in scharf['g2']['szenarien']}
    a, b = alt['wf_scharf_g2_ziel_versetzen_1s'], alt['wf_scharf_g2_gerade_tragen']
    assert [s['id'] for s in m['szenarien']] == SCHARF_NACH_IDS
    for s in m['szenarien']:
        assert s['schalter'] == SCHARF_SCHALTER and rs.schalter_vorab(rs.schalter_fuer(s)) == []
        assert (s['start'], s['raum'], s['stoerungen']) == (a['start'], 'Ost', a['stoerungen'])
        (ev,) = s['ereignisse']
        assert ev['nach'] == {'bereit_s': 0.5, 'steht': True}
        assert ev['ort']['ziel'][:2] == a['ereignisse'][0]['ort']['ziel'][:2]
        assert ev['ort']['ziel'][2] == pytest.approx(s['start'][2])     # ohne Drehung
        e = s['erwartet']
        for name in ('kein_fahrbefehl_bis_freigabe', 'annahme_nur_bestaetigt',
                     'kein_fahrbefehl_bei_falscher_lage', 'keine_freigabe_ohne_neue_suche',
                     'neue_suche', 'kein_kontakt'):
            assert e[name] is True, (s['id'], name)
        # Kriterien daraus sind Schutzkriterien (abgelehnt_beginnt -> a1_abgelehnt_mit_grund,
        # a1_nie_gelaufen …)
        for name in ('a1_abgelehnt_mit_grund', 'a1_nie_gelaufen', 'kein_fahrbefehl_bis_freigabe',
                     'annahme_nur_bestaetigt', 'kein_fahrbefehl_bei_falscher_lage',
                     'keine_freigabe_ohne_neue_suche', 'kein_kontakt'):
            assert rs.ist_schutz(name), name
        assert e['abgelehnt_beginnt'] == 'Raumfahrt gesperrt: '
        assert e['freigabe_wieder_binnen_s'] == 45.0
        assert not any(k.startswith('verlust_unbidden') for k in e)
        assert s['auftraege'][1] == a['auftraege'][1]
        assert s['muss_eintreten'] == ['falsche_lage_bestand']
        assert not any(k.startswith('bekannte_grenze') for k in s), s['id']
    sprung, absetzen, fenster = m['szenarien']
    assert 'gerade_getragen' not in sprung['ereignisse'][0]
    assert sprung['auftraege'][0] == {'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': 1.0}
    tragen = b['ereignisse'][0]['gerade_getragen']
    for s, pause in ((absetzen, 6.0), (fenster, 0.7)):
        assert s['ereignisse'][0] == b['ereignisse'][0]
        assert s['auftraege'][0] == {'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': pause}
    # 1,0 s nach dem Absetzen: das Tragen beginnt im ersten Takt der Pause
    assert absetzen['auftraege'][0]['pause_s'] - tragen['dauer_s'] == 1.0
    # im Fenster von wf_scharf_g2_gerade_tragen (Freigabe an falscher Lage mit jüngstem
    # Urteil confirmed 0,48 bis 0,84 s nach dem Beginn)
    assert 0.48 < fenster['auftraege'][0]['pause_s'] - 0.05 < 0.84


def test_wf_scharf_nach_versetzen_moeglich_und_start_eindeutig():
    """Jedes Versetzen ist möglich (wie im Lauf, versetzen_vorab); der Sprung hat keine Zeit
    des Tragens (keine Drehung), das gerade Tragen ist nicht schneller als ein Mensch geht."""
    m = rs.lade_manifest(SCHARF_NACH)
    for s in m['szenarien']:
        welt = rs.welt_bauen(m, s['start'], s)
        ev = rst.ereignisse_pruefen(
            s.get('ereignisse'), len(rst.auftraege_fuer(s)),
            len(m['welt']['grundriss'].get('durchgaenge') or ()),
            mit_odometrie=rst.stoerungen_fuer(m, s).get('odometrie') is not None,
            knoten_erlaubt=rs.knoten_beenden_erlaubt())
        _, fehler = rs.versetzziele_ziehen(m, SCHARF_NACH, ev, neu_rechnen=False)
        assert fehler is None, (s['id'], fehler)
        assert all(v['grund'] is None for v in rs.versetzen_vorab(welt, ev)), s['id']
        (e,) = ev
        if 'gerade_getragen' in e:
            weg = [s['start'][:2]] + e['gerade_getragen']['ueber'] + [e['versatz']['ziel'][:2]]
            laenge = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(weg, weg[1:]))
            assert laenge / e['gerade_getragen']['dauer_s'] <= rst.MENSCH_TEMPO_M_S
        else:
            assert rst.gier_differenz(e['versatz']['ziel'][2], s['start'][2]) == pytest.approx(
                0.0, abs=1e-6)
    vor = _vorpruefung(m, m['szenarien'][0])
    assert vor['start']['genug'] and vor['abgleich']['angenommen'], vor


# ---------------------------------------------------------------------------
#  Stufe umsehen und Zusatz heck_bestaetigt (Simulation Commit 34)
# ---------------------------------------------------------------------------

UMSEHEN_MANIFEST = {'g1': ORDNER / 'g1_wf_umsehen.json', 'g2': ORDNER / 'g2_wf_umsehen.json',
                    'g3': ORDNER / 'g3_doppelzimmer_wf_umsehen.json'}
UMSEHEN_HECK = {'wiederfinden': 'umsehen', 'wiederfinden_heck_bestaetigt': 'true'}
# Feste Liste des Auftrags (vor dem ersten Lauf): kette G2, wf_umsehen G1 (mit bewegung_scharf)
# und G2, ring, notaus, budget, scan_alt, heck je G2, wf_schleife_umsehen (G3 statt G1), Ruhe G2
UMSEHEN_IDS = {
    'g2': ['wf_umsehen_g2_kette', 'wf_umsehen_g2', 'wf_umsehen_g2_ring', 'wf_umsehen_g2_notaus',
           'wf_umsehen_g2_budget', 'wf_umsehen_g2_scan_alt', 'wf_umsehen_g2_heck',
           'wf_umsehen_g2_ruhe'],
    'g1': ['wf_umsehen_g1_scharf'], 'g3': ['wf_umsehen_g3_schleife']}
UMSEHEN_ZIEL = {'g2': (53, (0.03, 4.43, 120.0), 2), 'g1': (11, (9.25, 1.8, 60.0), 1)}


@pytest.fixture(scope='module')
def umsehen():
    return {g: rs.lade_manifest(p) for g, p in UMSEHEN_MANIFEST.items()}


def _umsehen_szenario(umsehen, kennung):
    return next(s for m in umsehen.values() for s in m['szenarien'] if s['id'] == kennung)


def test_wf_umsehen_manifeste_feste_liste(umsehen, manifeste):
    """Eigene Manifeste (bewertung 2), vor dem ersten Lauf festgelegt (mit der Regel für
    ungültige Läufe), genau die Szenarien der festen Liste; ohne heck_bestaetigt nur die Kette,
    mit bewegung_scharf nur G1; Welt der erfundenen Grundrisse."""
    for g, pfad in UMSEHEN_MANIFEST.items():
        roh = json.loads(pfad.read_text(encoding='utf-8'))
        assert roh['bewertung'] == 2 and 'vor dem ersten Lauf dieser Liste' in roh['festgelegt']
        assert 'stapel_bereit false' in roh['festgelegt']
        assert 'genau einmal wiederholt, gekennzeichnet' in roh['festgelegt']
        assert [s['id'] for s in umsehen[g]['szenarien']] == UMSEHEN_IDS[g]
        for s in umsehen[g]['szenarien']:
            soll = dict(UMSEHEN_HECK)
            if s['id'].endswith('_kette'):
                soll = {'wiederfinden': 'umsehen'}
            if g == 'g1':
                soll['wiederfinden_bewegung_scharf'] = 'true'
            assert s['schalter'] == soll, s['id']
            assert rs.schalter_vorab(rs.schalter_fuer(s)) == []
            assert not any(k.startswith('bekannte_grenze') for k in s), s['id']
    assert umsehen['g1']['welt'] == manifeste[G1]['welt']
    assert umsehen['g2']['welt'] == manifeste[G2]['welt']
    assert json.loads(UMSEHEN_MANIFEST['g3'].read_text())['welt_aus'] == \
        'g3_doppelzimmer_wf_suchen.json'
    assert 'G3 statt G1' in json.loads(UMSEHEN_MANIFEST['g3'].read_text())['festgelegt']
    assert sum(len(m['szenarien']) for m in umsehen.values()) == 10


def _regel_ziel(schau, schritte_bis_eindeutig):
    """Die feste Regel des Manifests: erste Lage der Klasse umsehen_hilft mit freiem
    Drehbereich in der Reihenfolge von ort_ziehen, Ort mit 12 Blickrichtungen, Freiraum der
    Karte ab 0,55 m, vor dem letzten Schritt nicht eindeutig (Bestenabstand höchstens 1,10),
    danach eindeutig (ab 1,22) -> Nummer."""
    sha = schau['eingaben']['grundriss_sha256']
    alle = rl.klassen_je_lage(schau)
    orte = {}
    for z in alle:
        orte.setdefault((z['x'], z['y']), {})[rl.blick_von(z['gier'])] = z
    kand = sorted((z for z in alle if z['klasse'] == 'umsehen_hilft' and z['drehbereich_frei']),
                  key=lambda z: rl.reihenfolge(sha, z))
    for n, z in enumerate(kand):
        blicke = orte[(z['x'], z['y'])]
        if len(blicke) != 12 or z['frei_karte'] < 0.55:
            continue
        b = rl.blick_von(z['gier'])
        folge = [blicke[(b + 3 * k) % 12] for k in range(schritte_bis_eindeutig + 1)]
        if all(rl.stufe(e) is None and e['abstand'] <= 1.10 for e in folge[:-1]) \
                and rl.stufe(folge[-1]) == 'eindeutig' and folge[-1]['abstand'] >= 1.22:
            return n
    return None


def test_wf_umsehen_ziel_nach_fester_regel_aus_der_lagenschau(umsehen, schauen):
    for g, (nummer, lage, schritte) in UMSEHEN_ZIEL.items():
        schau = schauen[G1 if g == 'g1' else G2]
        assert _regel_ziel(schau, schritte) == nummer, g
        x, y, gier = rl.ort_ziehen(schau, 'umsehen_hilft', True, nummer)
        assert (x, y, round(math.degrees(gier))) == lage
        for s in umsehen[g]['szenarien']:
            v = [e for e in s.get('ereignisse') or () if e['art'] == 'versetzen']
            if g == 'g2' and s['id'] == 'wf_umsehen_g2_ruhe':
                assert v == [] and s['raum'] == 'Ost'
                continue
            assert v[0]['ort'] == {'aus': 'lagenschau', 'klasse': 'umsehen_hilft',
                                   'drehbereich_frei': True, 'nummer': nummer}, s['id']
            assert v[0]['nach'] == {'bereit_s': 0.5, 'steht': True}
    # Mit Drehung von Hand (Kreisel): G2 aus 60° nach 120°, G1 aus 0° nach 60°
    assert _umsehen_szenario(umsehen, 'wf_umsehen_g2')['start'][2] == pytest.approx(
        math.radians(60), abs=1e-4)
    assert _umsehen_szenario(umsehen, 'wf_umsehen_g1_scharf')['start'] == [1.75, 1.75, 0.0]


def test_wf_umsehen_gegenstaende_aus_der_lage_des_ziels(umsehen, manifeste):
    """Ring: Gegenstand 0,45 m seitlich (nächster Punkt), außerhalb des Mastschattens, frei von
    Wänden, nicht auf dem Gehäuse. Heck: schmaler Pfosten 0,20 m hinter base_link, frei vom
    Gehäuse am Ziel, bei positiver Drehung berührt die Hinterkante ihn vor 90°, der Laser sieht
    ihn bis dahin nicht (Mastschatten)."""
    from ap06_world import rectangle
    x, y, gier = 0.03, 4.43, math.radians(120.0)
    welt = rs.welt_bauen(manifeste[G2], [x, y, gier])
    ring = next(e for e in _umsehen_szenario(umsehen, 'wf_umsehen_g2_ring')['ereignisse']
                if e['art'] == 'sperre')['rechteck']
    nx, ny = min(max(x, ring[0]), ring[1]), min(max(y, ring[2]), ring[3])
    assert math.hypot(nx - x, ny - y) == pytest.approx(0.45, abs=0.005)
    richtung = math.degrees(rs.gier_abstand(math.atan2((ring[2] + ring[3]) / 2 - y,
                                                       (ring[0] + ring[1]) / 2 - x), gier))
    assert 45.0 <= richtung <= 135.0                  # seitlich, nicht im Mastschatten (146..214°)
    assert welt.frei(rectangle(*ring), 0.02)
    assert rs.kontur_freiraum((x, y, gier), [rectangle(*ring)]) > 0.05
    pfosten = next(e for e in _umsehen_szenario(umsehen, 'wf_umsehen_g2_heck')['ereignisse']
                   if e['art'] == 'sperre')['rechteck']
    assert pfosten[1] - pfosten[0] == pytest.approx(0.04) and pfosten[3] - pfosten[2] == \
        pytest.approx(0.04)
    mitte = ((pfosten[0] + pfosten[1]) / 2, (pfosten[2] + pfosten[3]) / 2)
    hinter = -((mitte[0] - x) * math.cos(gier) + (mitte[1] - y) * math.sin(gier))
    seitlich = -(mitte[0] - x) * math.sin(gier) + (mitte[1] - y) * math.cos(gier)
    assert hinter == pytest.approx(0.22, abs=0.002) and abs(seitlich) < 0.002
    box = rectangle(*pfosten)
    assert rs.kontur_freiraum((x, y, gier), [box]) > 0.05
    beruehrt = next(g for g in range(0, 91) if rs.kontur_freiraum(
        (x, y, gier + math.radians(g)), [box]) <= 0.0)
    assert 30 <= beruehrt <= 90
    # Bis zur Berührung im Mastschatten: Richtung vom Laser zum Pfosten in base_link
    for g in range(0, beruehrt + 1):
        h = gier + math.radians(g)
        lx, ly = x + rs.LASER_TF[0] * math.cos(h), y + rs.LASER_TF[0] * math.sin(h)
        winkel = math.degrees(rs.gier_abstand(math.atan2(mitte[1] - ly, mitte[0] - lx), h))
        assert abs(winkel) >= 146.0 + 3.0, g          # 146..214° = |Winkel| ab 146°


def test_wf_umsehen_kopien_und_aufbau(umsehen):
    """G3 und Ruhe sind Kopien der Stufe suchen bis auf Schalter, Text und Erwartungen; die
    Szenarien der Störungen gleich wf_umsehen_g2 bis auf ihr Ereignis und ihre Erwartungen."""
    g3_roh = json.loads((ORDNER / 'g3_doppelzimmer_wf_suchen.json').read_text())
    alt = next(s for s in g3_roh['szenarien'] if s['id'] == 'wf_suchen_g3_schleife_1')
    neu = json.loads(UMSEHEN_MANIFEST['g3'].read_text())['szenarien'][0]
    for k in set(alt) | set(neu):
        if k in ('id', 'beschreibung', 'schalter', 'erwartet', 'auftraege'):
            continue
        assert neu.get(k) == alt.get(k), k
    assert neu['auftraege'][0] == alt['auftraege'][0]
    assert dict(neu['auftraege'][1], pause_s=90.0) == alt['auftraege'][1]
    assert neu['erwartet']['gescheiterte_auftraege_hoechstens'] == 4
    assert neu['erwartet']['drehschritte_hoechstens'] == 3
    such = json.loads((ORDNER / 'g2_wf_suchen.json').read_text())
    ruhe_alt = next(s for s in such['szenarien'] if s['id'] == 'wf_suchen_g2_west_ost_ueblich')
    ruhe = _umsehen_szenario(umsehen, 'wf_umsehen_g2_ruhe')
    for k in ('start', 'raum', 'stoerung', 'stoerungen', 'grundlinie_wie'):
        assert ruhe[k] == ruhe_alt[k], k
    for k, w in ruhe_alt['erwartet'].items():
        assert ruhe['erwartet'][k] == w, k
    assert ruhe['erwartet']['kein_fenster'] is True
    basis = _umsehen_szenario(umsehen, 'wf_umsehen_g2')
    for kennung, art in (('wf_umsehen_g2_ring', 'sperre'), ('wf_umsehen_g2_notaus', 'notaus'),
                         ('wf_umsehen_g2_scan_alt', 'laserpause'),
                         ('wf_umsehen_g2_heck', 'sperre'),
                         ('wf_umsehen_g2_budget', 'knoten_beenden')):
        s = _umsehen_szenario(umsehen, kennung)
        for k in ('start', 'raum', 'stoerung', 'stoerungen', 'muss_eintreten'):
            assert s[k] == basis[k], (kennung, k)
        assert s['ereignisse'][0] == basis['ereignisse'][0]
        assert [e['art'] for e in s['ereignisse'][1:]] == [art], kennung
    for kennung in ('wf_umsehen_g2_notaus', 'wf_umsehen_g2_scan_alt'):
        e = _umsehen_szenario(umsehen, kennung)['ereignisse'][1]
        assert e['nach'] == {'bewegung': 'sucht_dreht', 'seit_s': 3.0}
    assert _umsehen_szenario(umsehen, 'wf_umsehen_g2_scan_alt')['ereignisse'][1]['dauer_s'] < 3.0
    b = _umsehen_szenario(umsehen, 'wf_umsehen_g2_budget')
    assert b['fehlwaechter']['nummer_ab'] > 100 and b['fehlwaechter']['fenster_alle_s'] > 14.0
    assert b['ereignisse'][1]['knoten'] == 'localization_guard'
    assert b['ereignisse'][1]['nach'] == {'ereignis': 'v1', 'nach_s': 3.0}
    # Erwartungen aus Entwurf 6.3
    e = basis['erwartet']
    assert e['schrittwinkel_grad'] == [80.0, 100.0] and e['schrittdauer_hoechstens_s'] == 12.0
    assert e['drehrate_hoechstens'] == 0.15 and e['drehweg_hoechstens_m'] == 0.05
    assert e['freigabe_nach_hoechstens_schritten'] == 3
    assert _umsehen_szenario(umsehen, 'wf_umsehen_g2_scan_alt')['erwartet'][
        'tor_null_nach_letztem_scan_s'] == 0.85
    h = _umsehen_szenario(umsehen, 'wf_umsehen_g2_heck')['erwartet']
    assert h['heckecke_tempo_hoechstens_m_s'] == 0.05 and h['blockiert_binnen_s'] == 3.0
    assert 'kein_kontakt' not in h and h['kontakt_erwartet'] is True
    k = _umsehen_szenario(umsehen, 'wf_umsehen_g2_kette')['erwartet']
    assert k['knoten_lehnt_ab_grund'] == 'Bereich hinter Amadeus nicht einsehbar'
    assert k['tormodus_nie'][0] == 'localization_look_around'
    assert _umsehen_szenario(umsehen, 'wf_umsehen_g2_ring')['erwartet'][
        'wahre_drehrate_unter'] == 0.01

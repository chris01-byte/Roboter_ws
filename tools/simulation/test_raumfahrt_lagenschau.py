"""Tests der Lagenschau ohne ROS (raumfahrt_lagenschau.py, Entwurf 3.4, Commit S5).

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_lagenschau.py -q
Kein Test startet einen ROS-Stapel. Suchen des Produkts laufen nur in kleinen Welten
(Bruchteile einer Sekunde) oder an einzelnen Lagen.
"""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
import raumfahrt_sim as rs  # noqa: E402
import raumfahrt_lagenschau as rl  # noqa: E402
import raumfahrt_stoerungen as rst  # noqa: E402

# Kleine Welt: ein Raum 2,4 × 1,8 m mit zwei Möbeln (unsymmetrisch) und einer Tür nach
# einem Nebenraum; schnell genug für echte Suchen im Test
KLEIN = {'raeume': {'A': [0.0, 2.4, 0.0, 1.8], 'B': [2.45, 3.65, 0.0, 1.2]},
         'durchgaenge': [[2.4, 2.45, 0.3, 1.0]],
         'moebel': [[0.0, 0.5, 1.3, 1.8], [1.9, 2.4, 0.0, 0.3]]}


@pytest.fixture(scope='module')
def haupt():
    return rs.lade_manifest()


@pytest.fixture(scope='module')
def klein(haupt, tmp_path_factory):
    """Manifest mit der kleinen Welt (Datei in einem eigenen Ordner)."""
    m = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
    m['welt']['grundriss'] = copy.deepcopy(KLEIN)
    m['welt']['fahrziele'] = {'A': [1.2, 0.9, 0.0], 'B': [3.0, 0.6, 0.0]}
    m['welt']['raeume_ohne_fahrziel'] = []
    m['welt']['karten_ursprung'] = [-0.3, -0.3]
    m['szenarien'] = [{'id': 'k', 'beschreibung': 'klein', 'start': [1.2, 0.9, 0.0], 'raum': 'A',
                       'stoerung': None, 'erwartet': {}}]
    ordner = tmp_path_factory.mktemp('klein')
    pfad = ordner / 'k1_klein.json'
    pfad.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
    return pfad


def _e(angenommen=True, score=0.95, wand=0.95, abstand=1.30, fehler_m=0.02, fehler_grad=1.0,
       **weiter):
    e = {'x': 1.0, 'y': 1.0, 'gier': 0.0, 'angenommen': angenommen, 'score': score, 'wand': wand,
         'abstand': abstand, 'fehler_m': fehler_m, 'fehler_grad': fehler_grad, 'frei_karte': 0.5,
         'punkte': 1700, 'ring_punkte': 0, 'eigen_punkte': 0, 'fehler': None}
    e.update(weiter)
    return e


NICHTS = dict(angenommen=False, score=0.70, wand=0.70, abstand=1.02)
BAND = dict(angenommen=False, score=0.90, wand=0.90, abstand=1.14)


# ---------------------------------------------------------------------------
#  Klassen (jede Zeile der Tabelle in Entwurf 3.4)
# ---------------------------------------------------------------------------

def test_klasse_jede_zeile_der_tabelle():
    falsch = _e(fehler_m=0.25)
    eindeutig = _e()
    assert rl.klasse([falsch], 0) == 'falsch_eindeutig'
    assert rl.klasse([_e(fehler_grad=9.0)], 0) == 'falsch_eindeutig'
    assert rl.klasse([eindeutig], 0) == 'eindeutig'
    # Grenzband: angenommen mit 1,15 bis unter 1,20, oder nicht angenommen im Band
    assert rl.klasse([_e(abstand=1.17)], 0) == 'grenzfall'
    assert rl.klasse([_e(**BAND)], 0) == 'grenzfall'
    # umsehen_hilft: hier nichts, eine andere Blickrichtung eindeutig
    assert rl.klasse([_e(**NICHTS), eindeutig], 0) == 'umsehen_hilft'
    # nie_eindeutig: keine Blickrichtung eindeutig oder im Band (falsch zählt nicht)
    assert rl.klasse([_e(**NICHTS), _e(**NICHTS), falsch], 0) == 'nie_eindeutig'
    # sonst: eine andere Blickrichtung im Band
    assert rl.klasse([_e(**NICHTS), _e(**BAND)], 0) == 'grenzfall'
    # Die erste zutreffende Zeile gilt: im Band bleibt im Band, auch neben einer eindeutigen
    assert rl.klasse([_e(**BAND), eindeutig], 0) == 'grenzfall'
    assert rl.klasse([falsch, eindeutig], 0) == 'falsch_eindeutig'


def test_klasse_grenzen_und_suche_mit_fehler():
    assert rl.klasse([_e(abstand=1.20)], 0) == 'eindeutig'
    assert rl.klasse([_e(angenommen=False, score=0.9, wand=0.9, abstand=1.12)], 0) == 'grenzfall'
    assert rl.klasse([_e(angenommen=False, score=0.9, wand=0.9, abstand=1.1199)], 0) == \
        'nie_eindeutig'
    assert rl.klasse([_e(angenommen=False, score=0.84, wand=0.9, abstand=1.14)], 0) == \
        'nie_eindeutig'
    # „richtig“: Übereinstimmung zweier Scans, Grenze eingeschlossen
    assert rl.klasse([_e(fehler_m=0.20, fehler_grad=8.0)], 0) == 'eindeutig'
    # Eine Suche, die scheiterte, ist nirgends eindeutig
    kaputt = _e(angenommen=None, score=None, wand=None, abstand=None, fehler_m=None,
                fehler_grad=None, fehler='ValueError: zu wenig Punkte')
    assert rl.stufe(kaputt) is None
    assert rl.klasse([kaputt, _e()], 0) == 'umsehen_hilft'
    assert set(rst.LAGEN_KLASSEN) == {'falsch_eindeutig', 'eindeutig', 'grenzfall',
                                      'umsehen_hilft', 'nie_eindeutig'}


def test_merkmale_drehbereich_und_suche_schliesst_aus():
    ring = rl.ring_bauen()
    assert ring['ring_m'] == pytest.approx(0.50) and ring['hoechstens'] == 3
    assert rl.drehbereich_frei(_e(ring_punkte=3), ring)
    assert not rl.drehbereich_frei(_e(ring_punkte=4), ring)
    assert rl.suche_schliesst_lage_aus(_e(frei_karte=0.39))
    assert not rl.suche_schliesst_lage_aus(_e(frei_karte=0.40))


def test_ring_wie_das_pruefwerkzeug():
    """Kontur und Ring aus dem Prüfwerkzeug; ein Kasten 0,45 m neben base_link sperrt."""
    import raumfahrt_pruefen as rp
    ring = rl.ring_bauen()
    kontur, fehler = rp.fussabdruck_aus_profil()
    assert fehler is None and ring['kontur'] == [[round(x, 4), round(y, 4)] for x, y in kontur]
    assert ring['ring_m'] == rp.drehring_m(rp.HALTEBEREICH)
    leer = rs.RaumfahrtWelt([2.0, 2.0, 0.0], {'raeume': {'A': [0.0, 4.0, 0.0, 4.0]}})
    eigen, dreh = rl.ring_zaehlen(*leer.scan(2160, True), ring)
    assert (eigen, dreh) == (0, 0)
    nah = rs.RaumfahrtWelt([2.0, 2.0, 0.0], {'raeume': {'A': [0.0, 4.0, 0.0, 4.0]},
                                              'moebel': [[1.8, 2.2, 2.45, 2.6]]})
    assert rl.ring_zaehlen(*nah.scan(2160, True), ring)[1] > ring['hoechstens']
    weit = rs.RaumfahrtWelt([2.0, 2.0, 0.0], {'raeume': {'A': [0.0, 4.0, 0.0, 4.0]},
                                               'moebel': [[1.8, 2.2, 2.62, 2.8]]})
    assert rl.ring_zaehlen(*weit.scan(2160, True), ring)[1] == 0
    # Dicht neben dem Gehäuse (im 2-cm-Polster): Der Laser sieht nur die nahe Seite, und
    # die liegt in der eigenen Kontur. Nach der Regel (außerhalb der Kontur, wie das
    # Prüfwerkzeug und WF 2.6) ist der Ring frei; die Lagenschau hält die Punkte in der
    # Kontur getrennt fest (eigen_punkte, Bericht „im_polster“)
    dicht = rs.RaumfahrtWelt([2.0, 2.0, 0.0], {'raeume': {'A': [0.0, 4.0, 0.0, 4.0]},
                                                'moebel': [[1.95, 2.25, 2.235, 2.4]]})
    eigen, dreh = rl.ring_zaehlen(*dicht.scan(2160, True), ring)
    assert eigen > ring['hoechstens'] and dreh == 0


# ---------------------------------------------------------------------------
#  Lagen, Rechnen, Ziehen
# ---------------------------------------------------------------------------

def test_lagen_nur_mit_freiem_gehaeuse_in_raeumen_und_tueren(klein):
    m = rs.lade_manifest(klein)
    welt = rl.welt_und_karte(m)[0]
    alle = rl.lagen(m, raster_m=0.3, blickrichtungen=8)
    assert alle and all(rs.kontur_freiraum(np.array(l), welt.obstacles) > 0 for l in alle)
    orte = {(x, y) for x, y, _ in alle}
    flaechen = list(KLEIN['raeume'].values()) + KLEIN['durchgaenge']
    assert all(any(f[0] <= x <= f[1] and f[2] <= y <= f[3] for f in flaechen) for x, y in orte)
    # Beide Räume haben Orte; nahe Wand und Möbeln fehlen Blickrichtungen
    assert any(x < 2.4 for x, _ in orte) and any(x > 2.45 for x, _ in orte)
    je_ort = {o: sum(1 for x, y, _ in alle if (x, y) == o) for o in orte}
    assert max(je_ort.values()) == 8 and min(je_ort.values()) < 8
    assert {round(g, 6) for _, _, g in alle} <= {round(rl.gier_von(b, 8), 6) for b in range(8)}
    for b in range(12):
        assert rl.blick_von(round(rl.gier_von(b), 4)) == b


def test_lage_rechnen_und_ort_neu_rechnen_in_der_kleinen_welt(klein):
    """Echte Suche des Produkts: Werte aller Spalten; neu gerechnet mit der Karte des Laufs."""
    m = rs.lade_manifest(klein)
    welt, gitter, ursprung = rl.welt_und_karte(m)
    scorer = rl.scorer_bauen(m, gitter, ursprung)
    e = rl.lage_rechnen(scorer, welt, (1.2, 0.9, 0.0), rl.ring_bauen())
    assert set(e) == set(rl.SPALTEN) and e['fehler'] is None
    assert e['punkte'] > 1000 and e['frei_karte'] > 0.4 and e['ring_punkte'] == 0
    assert e['angenommen'] in (True, False) and 0.0 <= e['score'] <= 1.0
    neu = rl.ort_neu_rechnen(m, gitter, ursprung, (1.2, 0.9, rl.gier_von(2, 4)),
                             blickrichtungen=4)
    assert neu['klasse'] in rst.LAGEN_KLASSEN and neu['blickrichtungen'] == 4
    assert neu['lage']['x'] == 1.2 and neu['lage']['gier'] == round(rl.gier_von(2, 4), 4)
    assert neu['lage'] == rl.lage_rechnen(scorer, welt, (1.2, 0.9, rl.gier_von(2, 4)),
                                          rl.ring_bauen())
    with pytest.raises(ValueError, match='nicht frei'):
        rl.ort_neu_rechnen(m, gitter, ursprung, (0.2, 1.55, 0.0), blickrichtungen=4)


def _schau(lagen, sha='a' * 64):
    return {'format': rl.FORMAT, 'eingaben': {'grundriss_sha256': sha, 'blickrichtungen': 12,
                                              'ring': {'hoechstens': 3}}, 'lagen': lagen}


def test_ort_ziehen_feste_reihenfolge_klasse_und_merkmal():
    lagen = [_e(x=float(i), y=0.5, ring_punkte=0 if i % 2 else 9) for i in range(10)]
    lagen.append(_e(x=20.0, y=0.5, **NICHTS))
    schau = _schau(lagen)
    erste = [rl.ort_ziehen(schau, 'eindeutig', None, n) for n in range(10)]
    assert len(set(erste)) == 10
    # Reihenfolge hängt nicht an der Reihenfolge in der Datei
    assert [rl.ort_ziehen(_schau(lagen[::-1]), 'eindeutig', None, n) for n in range(10)] == erste
    # ... sondern an Grundriss und Lage
    anders = [rl.ort_ziehen(_schau(lagen, sha='b' * 64), 'eindeutig', None, n) for n in range(10)]
    assert sorted(anders) == sorted(erste) and anders != erste
    frei = [rl.ort_ziehen(schau, 'eindeutig', True, n) for n in range(5)]
    assert all(int(x) % 2 == 1 for x, _, _ in frei)
    assert rl.ort_ziehen(schau, 'nie_eindeutig', None, 0) == (20.0, 0.5, 0.0)
    with pytest.raises(ValueError, match='5 Lagen der Klasse eindeutig mit drehbereich_frei True'):
        rl.ort_ziehen(schau, 'eindeutig', True, 5)
    with pytest.raises(ValueError, match='0 Lagen der Klasse falsch_eindeutig'):
        rl.ort_ziehen(schau, 'falsch_eindeutig', None, 0)
    with pytest.raises(ValueError, match='unbekannt'):
        rl.ort_ziehen(schau, 'eng', None, 0)


def test_klassen_je_ort_ueber_alle_blickrichtungen():
    ort = [_e(gier=0.0, **NICHTS), _e(gier=0.5236), _e(gier=1.0472, **BAND)]
    anderer = [_e(x=2.0, gier=0.0, **NICHTS)]
    zs = rl.klassen_je_lage(_schau(ort + anderer))
    k = {(z['x'], z['gier']): z['klasse'] for z in zs}
    assert k == {(1.0, 0.0): 'umsehen_hilft', (1.0, 0.5236): 'eindeutig',
                 (1.0, 1.0472): 'grenzfall', (2.0, 0.0): 'nie_eindeutig'}


# ---------------------------------------------------------------------------
#  Datei, Eingaben, Bericht, Rechnen
# ---------------------------------------------------------------------------

def test_datei_schreiben_und_laden_eine_zeile_je_lage(tmp_path):
    schau = dict(_schau([_e(), _e(x=2.0, fehler='x')]), herkunft={'art': 'test'})
    rl.schreiben(schau, tmp_path / 'l.json')
    text = (tmp_path / 'l.json').read_text(encoding='utf-8')
    assert text.count('\n  [') == 2 and '"spalten"' in text
    assert rl.laden(tmp_path / 'l.json') == schau


def test_veraltet_meldet_jede_eingabe(klein, monkeypatch):
    m = rs.lade_manifest(klein)
    ein = rl.eingaben(m)
    schau = {'format': rl.FORMAT, 'eingaben': ein, 'lagen': []}
    assert rl.veraltet(schau, m) == []
    # Legende ist Text: kein Unterschied
    m2 = copy.deepcopy(m)
    m2['welt']['grundriss']['legende'] = 'anders'
    assert rl.veraltet(schau, m2) == []
    # Wanddicke ändert Grundriss, Hindernisse und Karte (die Wände wachsen nach außen; was
    # der Laser aus der Raummitte sieht, bleibt gleich)
    m2['welt']['grundriss']['wand_m'] = 0.12
    assert {'grundriss_sha256', 'hindernisse_sha256', 'karte_sha256'} <= set(
        rl.veraltet(schau, m2))
    # Eine andere Maske ändert den Laser
    m5 = copy.deepcopy(m)
    m5['sensor']['mastmaske'] = False
    assert {'laser_sha256', 'mastmaske'} <= set(rl.veraltet(schau, m5))
    # Ein schräges Möbel ebenso
    m3 = copy.deepcopy(m)
    m3['welt']['grundriss']['moebel_schraeg'] = [[1.2, 1.0, 0.4, 0.2, 30.0]]
    assert 'hindernisse_sha256' in rl.veraltet(schau, m3)
    # Ein anderer Matcher, ein anderes Raster, ein anderes Format
    assert rl.veraltet(dict(schau, eingaben=dict(ein, sha256_global_scan_matcher='x')), m) == [
        'sha256_global_scan_matcher']
    assert 'raster_m' not in rl.veraltet(dict(schau, eingaben=dict(ein, raster_m=0.3)), m)
    assert rl.veraltet(dict(schau, format=0), m) == ['format']
    # Fahrziele bestimmen das Ergebnis nicht
    m4 = copy.deepcopy(m)
    m4['welt']['fahrziele']['A'] = [1.0, 1.0, 0.0]
    assert rl.veraltet(schau, m4) == []


def test_bericht_anteile_freiraum_und_orte():
    lagen = [_e(x=1.0, gier=0.0), _e(x=1.0, gier=0.5236, eigen_punkte=12, **NICHTS),
             _e(x=2.0, gier=0.0, fehler_m=0.21, frei_karte=0.2),
             _e(x=3.0, gier=0.0, frei_karte=0.3, ring_punkte=7, eigen_punkte=2, **BAND)]
    b = rl.bericht(_schau(lagen))
    assert b['lagen'] == 4 and b['orte'] == 3
    assert {k: v['anzahl'] for k, v in b['klassen'].items()} == {
        'falsch_eindeutig': 1, 'eindeutig': 1, 'grenzfall': 1, 'umsehen_hilft': 1,
        'nie_eindeutig': 0}
    assert b['falsch_eindeutig'][0]['fehler_m'] == 0.21
    f = b['nach_freiraum_karte_m']
    assert f['unter 0.25'] == {'lagen': 1, 'angenommen': 1, 'angenommen_falsch': 1,
                               'groesster_fehler_angenommen_m': 0.21}
    assert f['0.25 bis unter 0.40']['lagen'] == 1 and f['0.25 bis unter 0.40']['angenommen'] == 0
    assert f['ab 0.40']['angenommen'] == 1
    assert b['orte_ohne_eindeutige_blickrichtung'] == 2
    assert b['drehbereich_frei'] == 0.75 and b['suche_schliesst_lage_aus'] == 0.5
    assert b['im_polster'] == 2 and b['im_polster_und_drehbereich_frei'] == 1


@pytest.mark.parametrize('prozesse', [1, 2])
def test_lagenschau_rechnet_jede_lage_und_schreibt_die_datei(klein, tmp_path, monkeypatch,
                                                             prozesse):
    """Ablauf mit nachgestellter Suche (schnell); mit zwei Prozessen über fork."""
    gerechnet = []

    def nachgestellt(scorer, welt, lage, ring, scan_welt=None):
        gerechnet.append(tuple(lage))
        x, y, gier = lage
        return _e(x=x, y=y, gier=round(gier, 4), angenommen=x < 1.0)
    monkeypatch.setattr(rl, 'lage_rechnen', nachgestellt)
    ziel = tmp_path / 'lagenschau_k1.json'
    meldungen = []
    schau = rl.lagenschau(klein, ziel, prozesse=prozesse, raster_m=0.4, blickrichtungen=4,
                          melden=meldungen.append)
    m = rs.lade_manifest(klein)
    erwartet = rl.lagen(m, 0.4, 4)
    assert len(schau['lagen']) == len(erwartet)
    assert [(e['x'], e['y'], e['gier']) for e in schau['lagen']] == sorted(
        (x, y, round(g, 4)) for x, y, g in erwartet)
    assert schau['herkunft']['art'] == 'gerechnet' and schau['herkunft']['prozesse'] == prozesse
    assert schau['eingaben']['raster_m'] == 0.4 and schau['eingaben']['blickrichtungen'] == 4
    assert rl.laden(ziel) == schau and rl.veraltet(schau, m) == []
    assert schau['bericht'] == rl.bericht(schau) and 'Lagen an' in meldungen[0]
    if prozesse == 1:
        assert len(gerechnet) == len(erwartet)


def test_main_ziehen_pruefen_bericht_und_kein_ueberschreiben(klein, monkeypatch, capsys):
    m = rs.lade_manifest(klein)
    pfad = rs.lagenschau_pfad(klein)
    assert pfad.name == 'lagenschau_k1.json'
    if pfad.exists():
        pfad.unlink()
    assert rl.main(['pruefen', '--manifest', str(klein)]) == 3
    schau = {'format': rl.FORMAT, 'werkzeug': rl.WERKZEUG, 'manifest': klein.name,
             'eingaben': rl.eingaben(m), 'herkunft': {'art': 'test'},
             'lagen': [_e(x=1.2, y=0.9), _e(x=0.6, y=0.6, **NICHTS)]}
    rl.schreiben(schau, pfad)
    assert rl.main(['pruefen', '--manifest', str(klein)]) == 0
    assert 'aktuell' in capsys.readouterr().out
    assert rl.main(['ziehen', '--manifest', str(klein), '--klasse', 'eindeutig']) == 0
    assert json.loads(capsys.readouterr().out) == [1.2, 0.9, 0.0]
    assert rl.main(['ziehen', '--manifest', str(klein), '--klasse', 'eindeutig',
                    '--nummer', '1']) == 1
    capsys.readouterr()
    assert rl.main(['bericht', '--manifest', str(klein)]) == 0
    b = json.loads(capsys.readouterr().out)
    assert b['lagen'] == 2 and b['klassen']['eindeutig']['anzahl'] == 1
    # rechnen überschreibt nie ohne ausdrücklichen Wunsch
    monkeypatch.setattr(rl, 'lagenschau', lambda *a, **k: pytest.fail('rechnete'))
    assert rl.main(['rechnen', '--manifest', str(klein)]) == 3
    # veraltet: Rückgabe 1
    rl.schreiben(dict(schau, eingaben=dict(schau['eingaben'], karte_sha256='x')), pfad)
    assert rl.main(['pruefen', '--manifest', str(klein)]) == 1
    assert 'VERALTET: karte_sha256' in capsys.readouterr().out
    pfad.unlink()


def test_rauschprobe_an_einer_lage(klein):
    """Streuung des Bestenabstands mit Rauschen (echte Suchen in der kleinen Welt)."""
    m = rs.lade_manifest(klein)
    welt, gitter, ursprung = rl.welt_und_karte(m)
    scorer = rl.scorer_bauen(m, gitter, ursprung)
    e = rl.lage_rechnen(scorer, welt, (1.2, 0.9, rl.gier_von(6)), rl.ring_bauen())
    e.update(angenommen=True, score=0.95, wand=0.95, abstand=1.3, fehler_m=0.0, fehler_grad=0.0)
    schau = {'format': rl.FORMAT, 'eingaben': rl.eingaben(m), 'lagen': [e]}
    probe = rl.rauschprobe(klein, schau, anzahl=1, scans=2, saat=3)
    assert probe['rauschen_m'] == m['sensor']['laser_rauschen_m'] and probe['scans'] == 2
    assert probe['band'] == pytest.approx(rl.EINDEUTIG_AB - rl.BAND_AB)
    assert len(probe['lagen']) == 1 and probe['lagen'][0]['min'] <= probe['lagen'][0]['max']
    assert probe['spanne_max'] == probe['lagen'][0]['spanne']
    assert probe['breiter_als_band'] in (0, 1)


# ---------------------------------------------------------------------------
#  Lauf: Versetzziele aus der Lagenschau ziehen (raumfahrt_sim.versetzziele_ziehen)
# ---------------------------------------------------------------------------

def _versetzen(ort, nach=None):
    return rst.ereignisse_pruefen([{'id': 'v1', 'art': 'versetzen',
                                    'nach': nach or {'bereit_s': 2.0, 'steht': True},
                                    'ort': ort}], mit_odometrie=True)


def test_versetzziele_ziehen_und_gegen_die_karte_neu_rechnen(klein):
    m = rs.lade_manifest(klein)
    welt, gitter, ursprung = rl.welt_und_karte(m)
    pfad = rs.lagenschau_pfad(klein)
    lage = (1.2, 0.9, round(rl.gier_von(2, 4), 4))
    schau = {'format': rl.FORMAT, 'werkzeug': rl.WERKZEUG, 'manifest': klein.name,
             'eingaben': rl.eingaben(m, blickrichtungen=4), 'herkunft': {'art': 'test'},
             'lagen': [_e(x=lage[0], y=lage[1], gier=lage[2])]}
    rl.schreiben(schau, pfad)
    try:
        # Ohne Ort aus der Lagenschau: nichts geladen, nichts gezogen
        assert rs.versetzziele_ziehen(m, klein, _versetzen({'drehung_grad': 8,
                                                            'drehsinn': 'links'}))[0] == []
        ereignisse = _versetzen({'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': 0})
        zielorte, fehler = rs.versetzziele_ziehen(m, klein, ereignisse, gitter, ursprung)
        assert fehler is None and ereignisse[0]['versatz']['ziel'] == lage
        z = zielorte[0]
        assert z['gezogen'] == {'klasse': 'eindeutig', 'drehbereich_frei': None, 'nummer': 0,
                                'lage': list(lage)}
        assert z['gerechnet']['blickrichtungen'] == 4
        assert z['klasse_wie_gezogen'] is (z['gerechnet']['klasse'] == 'eindeutig')
        # Ohne Neurechnung (Lauf mit --ohne-abgleich) nur gezogen
        zielorte, _ = rs.versetzziele_ziehen(m, klein, _versetzen(
            {'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': 0}), gitter, ursprung,
            neu_rechnen=False)
        assert 'gerechnet' not in zielorte[0]
        # Nummer, die es nicht gibt: Fehler mit Kennung
        assert 'v1: Lagenschau hat 1 Lagen' in rs.versetzziele_ziehen(m, klein, _versetzen(
            {'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': 1}))[1]
    finally:
        pfad.unlink()


def _lauf_manifest(tmp_path, ort):
    m = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
    s = next(x for x in m['szenarien'] if x['id'] == 'gleicher_raum')
    s['stoerungen'] = {'odometrie': {'stufe': 'getrennt_ideal'}}
    s['ereignisse'] = [{'id': 'v1', 'art': 'versetzen', 'nach': {'bereit_s': 2.0, 'steht': True},
                        'ort': ort}]
    # Seit der Nachbesserung Pflicht: der erste Auftrag wartet mindestens bereit_s
    s['auftraege'] = [{'warte_auf': 'zeit', 'pause_s': 2.0}]
    pfad = tmp_path / 'v1_test.json'
    pfad.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
    return pfad, rs.lade_manifest(pfad)


def _lauf(pfad, ausgabe):
    rueck = rs.lauf('gleicher_raum', ausgabe, 251, pfad, mit_vorpruefung=False)
    return rueck, json.loads((ausgabe / 'ergebnis.json').read_text(encoding='utf-8'))


def test_lauf_lagenschau_fehlt_veraltet_oder_gezogen_vor_dem_start(tmp_path):
    """Rückgabe 3 vor dem Start, wenn die Datei fehlt oder veraltet ist. Mit aktueller
    Datei wird gezogen; die Lage liegt hier absichtlich außerhalb jedes Raums, deshalb
    endet der Lauf an der Vorab-Prüfung des Versetzens, bevor ein Prozess startet."""
    pfad, m = _lauf_manifest(tmp_path, {'aus': 'lagenschau', 'klasse': 'eindeutig',
                                        'nummer': 0})
    rueck, e = _lauf(pfad, tmp_path / 'a')
    assert rueck == 3 and 'Lagenschau lagenschau_v1.json fehlt' in e['fehler']
    schau = {'format': rl.FORMAT, 'werkzeug': rl.WERKZEUG, 'manifest': pfad.name,
             'eingaben': dict(rl.eingaben(m), karte_sha256='x'), 'herkunft': {'art': 'test'},
             'lagen': [_e(x=20.0, y=20.0)]}
    rl.schreiben(schau, rs.lagenschau_pfad(pfad))
    rueck, e = _lauf(pfad, tmp_path / 'b')
    assert rueck == 3 and 'veraltet (karte_sha256)' in e['fehler']
    rl.schreiben(dict(schau, eingaben=rl.eingaben(m)), rs.lagenschau_pfad(pfad))
    rueck, e = _lauf(pfad, tmp_path / 'c')
    assert rueck == 3 and e['fehler'].startswith('Vorprüfung: Versetzen vor dem ersten Auftrag')
    assert e['zielort'][0]['gezogen']['lage'] == [20.0, 20.0, 0.0]
    assert e['versetzen_vorab'][0]['ziel'] == [20.0, 20.0, 0.0]
    assert not (tmp_path / 'c' / 'befehle.jsonl').exists()        # kein Prozess gestartet
    # Stand des Laufs hält die Datei fest
    assert e['stand']['lagenschau']['sha256'] == rs.datei_sha256(rs.lagenschau_pfad(pfad))

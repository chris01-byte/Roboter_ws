"""Tests der schaltbaren Störungen (raumfahrt_stoerungen.py) und ihrer Anbindung (ohne ROS).

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_stoerungen.py -q
Bisher: Odometrie getrennt von der wahren Lage, Odometriepause (Commit S2).
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))
spec = importlib.util.spec_from_file_location('raumfahrt_sim', HIER / 'raumfahrt_sim.py')
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)
import raumfahrt_grundlinie as rg  # noqa: E402
import raumfahrt_stoerungen as rst  # noqa: E402

# Ein großer leerer Raum: Fahrt mit Kurven ohne Wand
FREI = {'raeume': {'A': [0.0, 20.0, 0.0, 20.0]}}


@pytest.fixture(scope='module')
def manifest():
    return rs.lade_manifest()


def _welt(start=(10.0, 10.0, 0.7), grundriss=FREI, **odometrie):
    odo = None if odometrie.pop('ohne', False) else rst.Odometrie(**odometrie)
    return rs.RaumfahrtWelt(list(start), grundriss, antrieb=rs.Ess23Antrieb(100), odometrie=odo)


def _kurvenfahrt(welt, dauer_s=60.0, beobachten=None):
    """Fahrt mit Kurven, einer Drehung auf der Stelle und unregelmäßigem Takt."""
    takte = (0.01, 0.013, 0.007, 0.02, 0.01)
    t, n = 0.0, 0
    while t < dauer_s:
        dt = takte[n % len(takte)]
        if 20.0 <= t < 25.0:
            befehl = (0.0, 0.25)
        else:
            befehl = (0.10, 0.25 * math.sin(2 * math.pi * t / 20.0))
        welt.integrate(befehl, dt)
        if beobachten is not None:
            beobachten(welt)
        t += dt
        n += 1


# ---------------------------------------------------------------------------
#  Aus: wie vorher
# ---------------------------------------------------------------------------

def test_ohne_odometrie_werte_wie_die_heutige_formel(manifest):
    s = rs.szenario_holen(manifest, 'gleicher_raum')
    welt = rs.welt_bauen(manifest, s['start'], s)
    assert welt.odometrie is None
    for n in range(800):
        welt.integrate((0.08, 0.2 if n < 400 else -0.1), 0.01)
        if n % 50 == 0:
            assert rst.odometrie_werte(welt) == rg._odometrie_heute(welt)
    assert rs.odometrie_werte is rst.odometrie_werte
    ecken = np.array([[1.0, 1.0], [2.0, 1.5]])
    assert np.array_equal(welt.welt_zu_odom(ecken), welt.local(ecken))


def test_welt_ohne_eintrag_hat_keine_odometrie(manifest):
    for s in manifest['szenarien']:
        assert rs.welt_bauen(manifest, s['start'], s).odometrie is None, s['id']


# ---------------------------------------------------------------------------
#  Odometrie
# ---------------------------------------------------------------------------

def test_getrennt_ideal_gleich_der_wahren_lage_nach_60_s_mit_kurven():
    welt = _welt()
    groesste = [0.0, 0.0]

    def beobachten(w):
        m, rad = rst.odom_abweichung(w)
        groesste[0], groesste[1] = max(groesste[0], m), max(groesste[1], rad)

    _kurvenfahrt(welt, beobachten=beobachten)
    assert welt.travel > 5.0                                # gefahren, mit Kurven
    assert groesste[0] <= rst.ODOM_GLEICH_WAHR_M and groesste[1] <= rst.ODOM_GLEICH_WAHR_RAD
    # Gleiche Fahrt ohne Odometrie: die Welt fährt (auf Rundung) denselben Weg
    ohne = _welt(ohne=True)
    _kurvenfahrt(ohne)
    assert np.allclose(ohne.pose, welt.pose, atol=1e-9) and ohne.travel == pytest.approx(
        welt.travel, abs=1e-9)


def test_schlupf_je_rad_mit_beiden_vorzeichen():
    for schlupf, weiter in ((0.01, True), (-0.01, False)):
        welt = _welt(start=(2.0, 10.0, 0.0), schlupf=(schlupf, schlupf))
        for _ in range(1000):                                 # 10 s geradeaus
            welt.integrate((0.10, 0.0), 0.01)
        odom_weg = welt.odometrie.lage[0]
        wahr_weg = welt.pose[0] - 2.0
        assert wahr_weg == pytest.approx(odom_weg * (1 - schlupf), rel=1e-9)
        assert bool(odom_weg > wahr_weg) is weiter            # plus: Räder drehen weiter
        assert welt.odometrie.lage[2] == pytest.approx(0.0, abs=1e-12)
    # Ungleicher Schlupf: der wahre Weg krümmt sich, der Kreisel sieht die Drehung
    welt = _welt(start=(2.0, 10.0, 0.0), schlupf=(0.005, 0.010))
    for _ in range(1000):
        welt.integrate((0.10, 0.0), 0.01)
    assert welt.pose[2] < -1e-3                               # rechtes Rad schlüpft mehr
    assert welt.odometrie.lage[2] == pytest.approx(welt.pose[2], abs=1e-9)
    assert rst.odom_abweichung(welt)[0] > 1e-3                # Weg der Odometrie falsch


def test_boden_aus_raedern():
    odo = rst.Odometrie(schlupf=(0.1, 0.2))
    b = rs.RADABSTAND_M
    v, w = odo.boden(0.1, 0.5)
    links, rechts = (0.1 - 0.5 * b / 2) * 0.9, (0.1 + 0.5 * b / 2) * 0.8
    assert v == pytest.approx((links + rechts) / 2) and w == pytest.approx((rechts - links) / b)
    assert rst.Odometrie().boden(0.1, 0.5) == pytest.approx((0.1, 0.5))


def test_kreisel_massstab_beim_drehen_und_bias_im_stand():
    welt = _welt(start=(10.0, 10.0, 0.0), kreisel_skala=0.005)
    drehung = 0.0
    for _ in range(2500):                                     # 25 s auf der Stelle
        vorher = welt.pose[2]
        welt.integrate((0.0, 0.25), 0.01)
        drehung += rst.gier_differenz(welt.pose[2], vorher)
    assert drehung > 4.0
    assert welt.odometrie.lage[2] == pytest.approx(drehung * 1.005, rel=1e-9)
    # Bias: im Stand dreht nur die Odometrie, um Bias mal Zeit
    welt = _welt(start=(10.0, 10.0, 0.3), kreisel_bias_radps=3e-4)
    for _ in range(10000):                                    # 100 s Stand
        welt.integrate((0.0, 0.0), 0.01)
    assert tuple(welt.pose) == (10.0, 10.0, 0.3) and welt.travel == 0.0
    assert welt.odometrie.lage[2] == pytest.approx(3e-4 * 100, rel=1e-9)
    assert np.allclose(welt.odometrie.lage[:2], 0.0)
    assert welt.odometrie.twist[1] == pytest.approx(3e-4)


class _Zufall:
    """Nachgestellter Generator: merkt sich die verlangte Streuung."""

    def __init__(self):
        self.streuung = []

    def normal(self, mitte, streuung):
        self.streuung.append(streuung)
        return 0.0


def test_kreiselrauschen_wiederholbar_und_unabhaengig_vom_takt():
    zufall = _Zufall()
    odo = rst.Odometrie(kreisel_rauschen_radps=7.1e-4, zufall=zufall)
    odo.schritt(0.0, 0.0, 0.01)
    odo.schritt(0.0, 0.0, 0.0025)
    # Je 100-Hz-Probe angegeben: bei vierfachem Takt doppelte Streuung je Schritt,
    # gleiche Drift des Winkels über die Zeit
    assert zufall.streuung == pytest.approx([7.1e-4, 1.42e-3])
    with pytest.raises(ValueError, match='Zufallsgenerator'):
        rst.Odometrie(kreisel_rauschen_radps=1e-4)

    def stand(saat, dauer_s=12.0):
        o = rst.Odometrie(kreisel_rauschen_radps=7.1e-4, zufall=np.random.default_rng(saat))
        for _ in range(int(round(dauer_s / 0.01))):
            o.schritt(0.0, 0.0, 0.01)
        return o.lage[2]

    assert stand(3) == stand(3) and stand(3) != stand(4)
    # Größe: Winkel nach 12 s im Mittel σ·√(0,01 s · 12 s) = 2,5e-4 rad (120 s: 0,04°)
    streuung = float(np.std([stand(s) for s in range(40)]))
    assert 0.6 * 7.1e-4 * math.sqrt(0.12) <= streuung <= 1.5 * 7.1e-4 * math.sqrt(0.12)


def test_beruehrung_nimmt_lage_und_odometrie_zurueck():
    raum = {'raeume': {'A': [0.0, 2.0, 0.0, 2.0]}}
    # Fehlerfrei: nach der Berührung zeigt die Odometrie weiter die wahre Lage
    welt = _welt(start=(1.0, 1.0, 0.0), grundriss=raum)
    for _ in range(1500):
        welt.integrate((0.10, 0.0), 0.01)
    assert welt.kontakt_schritte > 0
    assert rst.odom_abweichung(welt)[0] <= 1e-9
    # Mit Bias: kein Weg während der Berührung, der Kreisel zählt weiter
    welt = _welt(start=(1.0, 1.0, 0.0), grundriss=raum, kreisel_bias_radps=1e-3)
    for _ in range(1500):
        welt.integrate((0.10, 0.0), 0.01)
    assert welt.kontakt_schritte > 0
    weg_odom = math.hypot(*welt.odometrie.lage[:2])
    assert weg_odom == pytest.approx(welt.travel, abs=1e-3)   # keine Meter in der Wand
    assert welt.odometrie.lage[2] == pytest.approx(1e-3 * 15.0, rel=1e-6)


def test_gier_sprung_mit_massstab_ohne_weg():
    odo = rst.Odometrie(kreisel_skala=0.01)
    odo.lage[:] = (1.0, 2.0, 0.5)
    odo.gier_sprung(math.radians(60))
    assert odo.lage[:2].tolist() == [1.0, 2.0]
    assert odo.lage[2] == pytest.approx(0.5 + math.radians(60) * 1.01)


def test_welt_zu_odom_folgt_der_odometrie():
    welt = _welt(start=(3.0, 4.0, 0.4))
    punkte = np.array([[5.0, 4.0], [3.0, 6.0]])
    assert np.allclose(welt.welt_zu_odom(punkte), welt.local(punkte), atol=1e-12)
    welt.odometrie.lage[:] = (1.0, 0.5, 0.3)
    voraus = welt.pose[:2] + np.array([math.cos(0.4), math.sin(0.4)])
    im_odom = welt.welt_zu_odom(np.array([welt.pose[:2], voraus]))
    assert im_odom[0] == pytest.approx([1.0, 0.5])
    assert im_odom[1] == pytest.approx([1.0 + math.cos(0.3), 0.5 + math.sin(0.3)])


def test_odometrie_werte_mit_getrennter_odometrie():
    welt = _welt(kreisel_bias_radps=1e-3)
    for _ in range(100):
        welt.integrate((0.1, 0.0), 0.01)
    x, y, gier, v, w = rst.odometrie_werte(welt)
    assert (x, y, gier) == tuple(float(a) for a in welt.odometrie.lage)
    assert v == pytest.approx(welt.motoren.geschwindigkeit()[0], abs=1e-3)
    assert w == pytest.approx(1e-3)


def test_odometrie_nur_mit_antrieb_und_richtiger_klasse(manifest):
    with pytest.raises(ValueError, match='Antriebsmodell'):
        rs.RaumfahrtWelt([1.0, 1.0, 0.0], FREI, odometrie=rst.Odometrie())
    with pytest.raises(ValueError, match='raumfahrt_stoerungen.Odometrie'):
        rs.RaumfahrtWelt([1.0, 1.0, 0.0], FREI, antrieb=rs.Ess23Antrieb(100),
                         odometrie={'stufe': 'ueblich'})
    for falsch in ({'schlupf': (0.6, 0.0)}, {'schlupf': (0.0,)}, {'kreisel_skala': 0.7},
                   {'radabstand_m': 0.0}):
        with pytest.raises(ValueError):
            rst.Odometrie(**falsch)
    with pytest.raises(ValueError):
        rst.Odometrie().schritt(0.1, 0.0, 0.0)


# ---------------------------------------------------------------------------
#  Stufen und Manifest
# ---------------------------------------------------------------------------

def test_stufen_und_vorzeichen():
    ideal = rst.odometrie_konfig({'stufe': 'getrennt_ideal'})
    assert ideal['schlupf'] == (0.0, 0.0) and ideal['kreisel_rauschen_radps'] == 0.0
    plus = rst.odometrie_konfig({'stufe': 'ueblich', 'vorzeichen': 'plus'})
    minus = rst.odometrie_konfig({'stufe': 'ueblich', 'vorzeichen': 'minus', 'saat': 5})
    assert plus['schlupf'] == (0.005, 0.010) and minus['schlupf'] == (-0.005, -0.010)
    assert (plus['kreisel_skala'], minus['kreisel_skala']) == (0.001, -0.001)
    assert (plus['kreisel_bias_radps'], minus['kreisel_bias_radps']) == (5e-5, -5e-5)
    # Das Rauschen hat kein Vorzeichen
    assert plus['kreisel_rauschen_radps'] == minus['kreisel_rauschen_radps'] == 7.1e-4
    assert plus['saat'] == 1 and minus['saat'] == 5
    hart = rst.odometrie_konfig({'stufe': 'hart', 'vorzeichen': 'plus'})
    assert hart['schlupf'] == (0.01, 0.03) and hart['kreisel_bias_radps'] == 3e-4
    assert hart['kreisel_skala'] == 0.005
    # Herleitung: Rauschen aus der Varianz der Standaufnahme (hwt601_shadow.yaml)
    assert rst.STUFEN['odometrie']['ueblich']['kreisel_rauschen_radps'] == pytest.approx(
        math.sqrt(5e-7), abs=1e-5)


@pytest.mark.parametrize('eintrag, zusatz, text', [
    ({'stufe': 'ueblich', 'vorzeichen': 'plus', 'schlupff': 1}, False, 'unbekannte Schlüssel'),
    ({'stufe': 'mittel', 'vorzeichen': 'plus'}, False, "stufe 'mittel' unbekannt"),
    ({'stufe': 'ueblich'}, False, 'braucht vorzeichen'),
    ({'stufe': 'ueblich', 'vorzeichen': 'oben'}, False, "vorzeichen 'oben'"),
    ({'stufe': 'ueblich', 'vorzeichen': 'plus', 'kreisel_bias_radps': 1e-3}, False,
     'nur in einem Zusatz'),
    ({'stufe': 'ueblich', 'vorzeichen': 'plus', 'saat': -1}, False, 'saat'),
    ({'stufe': 'ueblich', 'vorzeichen': 'plus', 'saat': True}, False, 'saat'),
    (['ueblich'], False, 'Wörterbuch'),
])
def test_odometrie_konfig_lehnt_ab(eintrag, zusatz, text):
    with pytest.raises(ValueError, match=text):
        rst.odometrie_konfig(eintrag, zusatz)


def test_freie_zahlen_nur_im_zusatz():
    k = rst.odometrie_konfig({'stufe': 'getrennt_ideal', 'kreisel_bias_radps': 1e-3,
                              'schlupf': [0.02, 0.0]}, zusatz=True)
    assert k['kreisel_bias_radps'] == 1e-3 and k['schlupf'] == (0.02, 0.0)
    assert k['frei'] == ['kreisel_bias_radps', 'schlupf']
    assert rst.odometrie_bauen(None) is None
    odo = rst.odometrie_bauen({'stufe': 'hart', 'vorzeichen': 'minus'})
    assert odo.schlupf == (-0.01, -0.03) and odo.kreisel_bias_radps == -3e-4


def _manifest_mit(tmp_path, aendern):
    m = json.loads(rs.MANIFEST.read_text(encoding='utf-8'))
    aendern(m)
    pfad = tmp_path / 'm.json'
    pfad.write_text(json.dumps(m, ensure_ascii=False), encoding='utf-8')
    return pfad


def _szenario(m, kennung):
    return next(s for s in m['szenarien'] if s['id'] == kennung)


def test_manifest_stoerungen_odometrie_szenario_und_manifest(tmp_path):
    pfad = _manifest_mit(tmp_path, lambda m: _szenario(m, 'wohnzimmer').__setitem__(
        'stoerungen', {'odometrie': {'stufe': 'getrennt_ideal'}}))
    m = rs.lade_manifest(pfad)
    s = rs.szenario_holen(m, 'wohnzimmer')
    welt = rs.welt_bauen(m, s['start'], s)
    assert isinstance(welt.odometrie, rst.Odometrie)
    assert rs.welt_bauen(m, m['szenarien'][0]['start'], m['szenarien'][0]).odometrie is None
    # Im Manifest für alle; ein Szenario ersetzt den Eintrag
    pfad = _manifest_mit(tmp_path, lambda m: (
        m.__setitem__('stoerungen', {'odometrie': {'stufe': 'ueblich', 'vorzeichen': 'plus'}}),
        _szenario(m, 'wohnzimmer').__setitem__(
            'stoerungen', {'odometrie': {'stufe': 'hart', 'vorzeichen': 'minus'}})))
    m = rs.lade_manifest(pfad)
    alle = {s['id']: rs.welt_bauen(m, s['start'], s).odometrie for s in m['szenarien']}
    assert alle['gleicher_raum'].schlupf == (0.005, 0.010)
    assert alle['wohnzimmer'].schlupf == (-0.01, -0.03)


@pytest.mark.parametrize('aendern, text', [
    (lambda m: _szenario(m, 'wohnzimmer').__setitem__('stoerungen', {'laser': {}}),
     'wohnzimmer.stoerungen: unbekannte Schlüssel'),
    (lambda m: m.__setitem__('stoerungen', {'odometri': {}}), 'stoerungen: unbekannte'),
    (lambda m: _szenario(m, 'wohnzimmer').__setitem__(
        'stoerungen', {'odometrie': {'stufe': 'ueblich'}}), 'wohnzimmer: .*vorzeichen'),
    (lambda m: _szenario(m, 'wohnzimmer').__setitem__(
        'stoerungen', {'odometrie': {'stufe': 'ueblich', 'vorzeichen': 'plus',
                                     'schlupf': [0.1, 0.1]}}), 'nur in einem Zusatz'),
    (lambda m: m.__setitem__('stoerungen', {'odometrie': {'stufe': 'irgendwie'}}),
     'gleicher_raum: .*unbekannt'),
])
def test_manifest_stoerungen_lehnt_ab(tmp_path, aendern, text):
    with pytest.raises(ValueError, match=text):
        rs.lade_manifest(_manifest_mit(tmp_path, aendern))


def test_zusatz_darf_freie_zahlen(tmp_path):
    pfad = _manifest_mit(tmp_path, lambda m: _szenario(m, 'tuer_gerade').__setitem__(
        'stoerungen', {'odometrie': {'stufe': 'getrennt_ideal', 'kreisel_bias_radps': 2e-4}}))
    m = rs.lade_manifest(pfad)
    s = rs.szenario_holen(m, 'tuer_gerade')
    assert rs.welt_bauen(m, s['start'], s).odometrie.kreisel_bias_radps == 2e-4


# ---------------------------------------------------------------------------
#  Odometriepause und Vorbedingung odom_gleich_wahr
# ---------------------------------------------------------------------------

def test_odom_pause_als_stoerung(tmp_path):
    assert 'odom_pause' in rs.LIVE_STOERUNGEN
    pause = {'art': 'odom_pause', 'dauer_s': 2.0,
             'ausloeser': {'gefahren_m': 0.3, 'mindest_v': 0.06}}
    m = rs.lade_manifest(_manifest_mit(tmp_path, lambda m: _szenario(m, 'wohnzimmer').__setitem__(
        'stoerung', dict(pause))))
    assert rs.szenario_holen(m, 'wohnzimmer')['stoerung']['dauer_s'] == 2.0
    for falsch, text in (({'dauer_s': 0.0}, 'dauer_s > 0'), ({'dauer_s': None}, 'dauer_s > 0'),
                         ({'ruhe_nach_ende_s': 10.0}, 'unbekannte Schlüssel')):
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(_manifest_mit(tmp_path, lambda m, f=falsch: _szenario(
                m, 'wohnzimmer').__setitem__('stoerung', dict(pause, **f))))
    assert rst.odom_pause_aktiv(1.0, 3.0) and not rst.odom_pause_aktiv(3.0, 3.0)
    assert not rst.odom_pause_aktiv(1.0, -math.inf)


def test_bewerte_odom_gleich_wahr_nur_in_der_idealen_stufe(manifest):
    s = rs.szenario_holen(manifest, 'wohnzimmer')
    basis = {'bereit': True, 'mission': {'endzustand': 'success'}, 'knoten_vor_abbau_beendet': [],
             'schutzknoten_fehlen': [], 'lebenszyklus_nach_fahrt': {'amcl': 'active'},
             'kontakt': False, 'min_abstand_koerper_fahrt_m': 0.5}
    _, _, v = rs.bewerte(s, basis)
    assert 'odom_gleich_wahr' not in v                        # aus: wie vorher
    gut = dict(basis, odometrie={'ideal': True, 'abweichung_max_m': 5e-7,
                                 'abweichung_max_rad': 1e-9})
    assert rs.bewerte(s, gut)[2]['odom_gleich_wahr'] is True
    schlecht = dict(basis, odometrie={'ideal': True, 'abweichung_max_m': 2e-6,
                                      'abweichung_max_rad': 0.0})
    bestanden, _, v = rs.bewerte(s, schlecht)
    assert v['odom_gleich_wahr'] is False and not bestanden
    fehlt = dict(basis, odometrie={'ideal': True, 'abweichung_max_m': None,
                                   'abweichung_max_rad': None})
    assert rs.bewerte(s, fehlt)[2]['odom_gleich_wahr'] is False
    gestoert = dict(basis, odometrie={'ideal': False, 'abweichung_max_m': 0.3,
                                      'abweichung_max_rad': 0.1})
    assert 'odom_gleich_wahr' not in rs.bewerte(s, gestoert)[2]


def test_stand_haelt_pruefsumme_des_stoerungsmoduls():
    stand = rs.stand_erfassen(rs.REPO, rs.MANIFEST, praefixe={}, gefunden={'module': {}})
    assert stand['sha256_module_sim'] == {
        'raumfahrt_stoerungen.py': rs.datei_sha256(HIER / 'raumfahrt_stoerungen.py')}

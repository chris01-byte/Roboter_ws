"""Tests der schaltbaren Störungen (raumfahrt_stoerungen.py) und ihrer Anbindung (ohne ROS).

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_stoerungen.py -q
Bisher: Odometrie getrennt von der wahren Lage, Odometriepause (Commit S2); mehrere
Aufträge, Auftragsweg „direkt“, Ereignisplan mit Bewegungsauslösern, Versetzen von
Hand als Matrix, lage_verlauf (Commit S3); Ort aus der Lagenschau und Sonderort (S5).
"""
import importlib.util
import ast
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
    # Rutschstellen: Die Odometrie weicht mit Absicht ab; dafür muss er gerutscht sein
    v = rs.bewerte(s, dict(fehlt, gerutscht=[{'t_s': 1.0}]))[2]
    assert v['gerutscht'] is True and 'odom_gleich_wahr' not in v
    assert rs.bewerte(s, dict(gut, gerutscht=[]))[2]['gerutscht'] is False


def test_stand_haelt_pruefsumme_des_stoerungsmoduls():
    # Seit S4 auch das Modul der Messgrößen (Schalter, Befehlskette, Abzug; Entwurf 4.2)
    stand = rs.stand_erfassen(rs.REPO, rs.MANIFEST, praefixe={}, gefunden={'module': {}})
    assert stand['sha256_module_sim'] == {
        'raumfahrt_stoerungen.py': rs.datei_sha256(HIER / 'raumfahrt_stoerungen.py'),
        'raumfahrt_messgroessen.py': rs.datei_sha256(HIER / 'raumfahrt_messgroessen.py'),
        # seit KONZEPT 10.42: die nachgespielte Sensorkette
        'raumfahrt_sensorkette.py': rs.datei_sha256(HIER / 'raumfahrt_sensorkette.py')}


# ---------------------------------------------------------------------------
#  Versetzen von Hand (Entwurf 3.3, Commit S3)
# ---------------------------------------------------------------------------

LABOR_GETRENNT = {'odometrie': {'stufe': 'getrennt_ideal'}}


def _laborwelt(manifest, stoerungen=LABOR_GETRENNT):
    s = dict(rs.szenario_holen(manifest, 'gleicher_raum'), stoerungen=stoerungen)
    return rs.welt_bauen(manifest, s['start'], s)


def _anhalten(welt, schritte=200):
    for _ in range(schritte):
        welt.integrate((0.0, 0.0), 0.01)


def test_versetzen_odometrie_zaehlt_null_weg_und_die_drehung():
    welt = _welt(start=(10.0, 10.0, 0.0))
    for _ in range(300):
        welt.integrate((0.1, 0.2), 0.01)
    _anhalten(welt)
    assert welt.antrieb_ruht()
    odo_vorher, weg_vorher = welt.odometrie.lage.copy(), welt.travel
    wahr_vorher = welt.pose.copy()
    sprung = welt.versetzen(relativ=(1.0, 0.5, 0.3))
    c, s = math.cos(wahr_vorher[2]), math.sin(wahr_vorher[2])
    assert welt.pose[0] == pytest.approx(wahr_vorher[0] + c * 1.0 - s * 0.5)
    assert welt.pose[1] == pytest.approx(wahr_vorher[1] + s * 1.0 + c * 0.5)
    assert rst.gier_differenz(welt.pose[2], wahr_vorher[2]) == pytest.approx(0.3)
    # Weg der Odometrie 0 m (wie K-6k), die Drehung zählt der Kreisel
    assert welt.odometrie.lage[:2] == pytest.approx(odo_vorher[:2], abs=1e-12)
    assert welt.odometrie.lage[2] == pytest.approx(odo_vorher[2] + 0.3)
    assert welt.travel == weg_vorher and np.all(welt.velocity == 0.)
    assert sprung['verschiebung_m'] == pytest.approx(math.hypot(1.0, 0.5), abs=1e-4)
    assert sprung['drehung_rad'] == pytest.approx(0.3, abs=1e-4)
    assert welt.versetzungen == [sprung]
    # Danach fährt die Welt von der neuen Lage weiter, die Odometrie von der alten: Gegen
    # die wahre Lage im Rahmen des Starts liegt sie um den Sprung daneben ...
    for _ in range(100):
        welt.integrate((0.1, 0.0), 0.01)
    lokal = welt.local([welt.pose[:2]])[0]
    assert math.hypot(welt.odometrie.lage[0] - lokal[0],
                      welt.odometrie.lage[1] - lokal[1]) > 0.5
    # ... gegen eine fehlerfreie Odometrie (0 m Weg beim Sprung, Drehung gesehen) nicht:
    # Der Sprung ist kein Fehler der Odometrie (seit der Nachbesserung nach Gegenprüfung)
    m, rad = rst.odom_abweichung(welt)
    assert m <= rst.ODOM_GLEICH_WAHR_M and rad <= rst.ODOM_GLEICH_WAHR_RAD


def test_getrennt_ideal_mit_versetzen_bleibt_gleich_der_fehlerfreien_odometrie():
    """Befund der Gegenprüfung: Mit getrennt_ideal und Versetzen war odom_gleich_wahr in
    jedem Lauf falsch (Abweichung mindestens der Versatz). Gemessen wird jetzt gegen eine
    fehlerfreie Odometrie; Fahrt mit Kurven, drei Sprünge (relativ, Ziel, ohne Kreisel)."""
    welt = _welt()
    groesste = [0.0, 0.0]

    def beobachten(w):
        m, rad = rst.odom_abweichung(w)
        groesste[0], groesste[1] = max(groesste[0], m), max(groesste[1], rad)

    _kurvenfahrt(welt, dauer_s=15.0, beobachten=beobachten)
    _anhalten(welt)
    assert welt.odom_rahmen is None                       # ohne Versetzen wie vorher
    welt.versetzen(relativ=(0.3, 0.0, 0.0))               # wie im Befund: 0,30 m längs
    beobachten(welt)
    _kurvenfahrt(welt, dauer_s=10.0, beobachten=beobachten)
    _anhalten(welt)
    welt.versetzen(ziel=(welt.pose[0] - 0.5, welt.pose[1] + 0.4, welt.pose[2] + 2.5))
    beobachten(welt)
    _kurvenfahrt(welt, dauer_s=10.0, beobachten=beobachten)
    _anhalten(welt)
    welt.versetzen(relativ=(0.0, 0.2, -1.0), kreisel_sieht_drehung=False)
    beobachten(welt)
    _kurvenfahrt(welt, dauer_s=10.0, beobachten=beobachten)
    assert len(welt.versetzungen) == 3 and welt.travel > 3.0
    assert groesste[0] <= rst.ODOM_GLEICH_WAHR_M and groesste[1] <= rst.ODOM_GLEICH_WAHR_RAD
    # Gegen die wahre Lage im Rahmen des Starts wäre die Abweichung so groß wie die Sprünge
    lokal = welt.local([welt.pose[:2]])[0]
    assert math.hypot(welt.odometrie.lage[0] - lokal[0],
                      welt.odometrie.lage[1] - lokal[1]) > 0.25


def test_odometrie_mit_fehlern_bleibt_nach_dem_versetzen_messbar_falsch():
    """Der Rahmen nimmt nur den Sprung heraus, nicht die Fehler der Odometrie: Schlupf
    und Maßstab des Kreisels (auch beim Sprung) bleiben als Abweichung sichtbar."""
    welt = _welt(start=(10.0, 10.0, 0.0), schlupf=(0.01, 0.01), kreisel_skala=0.01)
    for _ in range(500):
        welt.integrate((0.10, 0.0), 0.01)
    _anhalten(welt)
    vorher = rst.odom_abweichung(welt)
    assert vorher[0] > 1e-3                                   # Schlupf: Weg zu lang
    welt.versetzen(relativ=(0.5, 0.0, 1.0))
    m, rad = rst.odom_abweichung(welt)
    assert m == pytest.approx(vorher[0], abs=1e-9)            # Weg: Fehler bleibt, Sprung nicht
    assert rad == pytest.approx(0.01, abs=1e-9)               # Maßstab sah 1 % zu viel Drehung


def test_rahmen_der_fehlerfreien_odometrie():
    start = (12.0, 9.0, 0.7)
    rahmen = rst.odom_rahmen_start(start)
    # Rahmen des Starts wie welt.local: Start -> (0, 0, 0)
    assert rst.rahmen_anwenden(rahmen, start) == pytest.approx((0.0, 0.0, 0.0), abs=1e-12)
    welt = _welt(start=start)
    punkt = (13.1, 10.4, -0.2)
    lokal = welt.local([punkt[:2]])[0]
    assert rst.rahmen_anwenden(rahmen, punkt)[:2] == pytest.approx(tuple(lokal), abs=1e-12)
    # Sprung: dieselbe odom-Stelle, Gier plus die gesehene Drehung
    von, nach = (2.5, -0.5, 0.9), (4.0, 1.0, -2.0)
    neu = rst.rahmen_nach_versetzen(rahmen, von, nach, 0.4)
    alt_odom = rst.rahmen_anwenden(rahmen, von)
    neu_odom = rst.rahmen_anwenden(neu, nach)
    assert neu_odom[:2] == pytest.approx(alt_odom[:2], abs=1e-12)
    assert neu_odom[2] == pytest.approx(alt_odom[2] + 0.4, abs=1e-12)


def test_versetzen_mit_massstab_und_ohne_kreisel():
    welt = _welt(start=(10.0, 10.0, 0.0), kreisel_skala=0.01)
    welt.versetzen(relativ=(0.0, 0.0, 1.0))
    assert welt.odometrie.lage[2] == pytest.approx(1.01)
    welt.versetzen(ziel=(11.0, 10.0, 0.0), kreisel_sieht_drehung=False)
    assert welt.odometrie.lage[2] == pytest.approx(1.01)      # Drehung nicht gesehen
    assert welt.versetzungen[-1]['kreisel_sieht_drehung'] is False


def test_versetzen_nur_im_stand():
    welt = _welt(start=(10.0, 10.0, 0.0))
    for _ in range(100):
        welt.integrate((0.1, 0.0), 0.01)
    with pytest.raises(rs.NichtImStand):
        welt.versetzen(relativ=(0.5, 0.0, 0.0))
    # Auch wenn die Räder noch stehen, aber ein Befehl ungleich null unterwegs ist
    welt2 = _welt(start=(10.0, 10.0, 0.0))
    welt2.integrate((0.1, 0.0), 0.01)
    assert not np.any(welt2.velocity) and not welt2.antrieb_ruht()
    with pytest.raises(rs.NichtImStand):
        welt2.versetzen(relativ=(0.5, 0.0, 0.0))
    _anhalten(welt2, 50)
    welt2.versetzen(relativ=(0.5, 0.0, 0.0))
    assert issubclass(rs.NichtImStand, ValueError)


def test_versetzen_ziel_muss_frei_sein_und_braucht_odometrie(manifest):
    welt = _laborwelt(manifest)
    ziel_wand = (0.8, 3.58, 0.0)                     # Gehäuse in der Wand
    assert welt.versetzen_grund(ziel_wand) == 'Gehäuse am Ziel berührt ein Hindernis'
    assert welt.versetzen_grund((0.8, -0.7, 0.0)).startswith('Ziel liegt in keinem Raum')
    pose = welt.pose.copy()
    with pytest.raises(ValueError, match='berührt ein Hindernis') as fehler:
        welt.versetzen(ziel=ziel_wand)
    assert not isinstance(fehler.value, rs.NichtImStand)
    assert np.array_equal(welt.pose, pose) and welt.versetzungen == []
    with pytest.raises(ValueError, match='genau eins'):
        welt.versetzen()
    ohne = _laborwelt(manifest, stoerungen={})
    with pytest.raises(ValueError, match='getrennte Odometrie'):
        ohne.versetzen(relativ=(0.3, 0.0, 0.0))


def test_versatz_matrix_laengs_und_quer_zur_laengeren_seite():
    breit = (0.0, 4.0, 0.0, 2.0)                    # x ist die längere Seite
    hoch = (0.0, 2.0, 0.0, 4.0)
    pose = (1.0, 1.0, 0.0)
    k = rst.versatz_konfig({'verschiebung_m': 0.5, 'richtung': 'laengs', 'vorzeichen': 'plus'})
    assert rst.versatz_ziel(pose, breit, k) == pytest.approx((1.5, 1.0, 0.0))
    assert rst.versatz_ziel(pose, hoch, k) == pytest.approx((1.0, 1.5, 0.0))
    k = rst.versatz_konfig({'verschiebung_m': 1.0, 'richtung': 'quer', 'vorzeichen': 'minus',
                            'drehung_grad': 12, 'drehsinn': 'rechts'})
    assert rst.versatz_ziel(pose, breit, k) == pytest.approx((1.0, 0.0, -math.radians(12)))
    assert rst.versatz_ziel(pose, hoch, k) == pytest.approx((0.0, 1.0, -math.radians(12)))
    k = rst.versatz_konfig({'drehung_grad': 8, 'drehsinn': 'links'})
    assert rst.versatz_ziel((1.0, 1.0, 3.1), breit, k)[2] == pytest.approx(
        rst.gier_differenz(3.1 + math.radians(8), 0.0))
    with pytest.raises(ValueError, match='keinem Raum'):
        rst.versatz_ziel(pose, None, k)
    # Jede Zelle der Matrix außer (0, 0) ist erlaubt, längs und quer
    zellen = [(v, d) for v in rst.VERSATZ_VERSCHIEBUNG_M for d in rst.VERSATZ_DREHUNG_GRAD
              if v or d]
    assert len(zellen) == 15
    for v, d in zellen:
        for richtung in rst.VERSATZ_RICHTUNG:
            ort = {'verschiebung_m': v, 'drehung_grad': d}
            if v:
                ort.update(richtung=richtung, vorzeichen='plus')
            if d:
                ort['drehsinn'] = 'links'
            k = rst.versatz_konfig(ort)
            assert k['zelle'] == (v, d) and k['form'] == 'matrix'
            assert k['blinde_zelle'] is ((v, d) in rst.VERSATZ_BLINDE_ZELLEN)


def test_blinde_zellen_und_vorhersage_aus_der_quote():
    # Bekannte Grenze des Maßes (Entwurf 2.2): kleine Drehung ohne Verschiebung, 0,3 m
    assert rst.VERSATZ_BLINDE_ZELLEN == {(0.0, 8), (0.0, 12), (0.3, 0), (0.3, 8)}
    assert rst.quote_klasse(0.79) == 'erkennbar_erwartet'
    assert rst.quote_klasse(0.80) == 'grenze' and rst.quote_klasse(0.90) == 'grenze'
    assert rst.quote_klasse(0.91) == 'nicht_erkennbar_erwartet'
    assert rst.quote_klasse(None) == 'unbekannt'


@pytest.mark.parametrize('ort, zusatz, text', [
    ({'verschiebung_m': 0.4, 'richtung': 'laengs', 'vorzeichen': 'plus'}, False, 'Matrix'),
    ({'drehung_grad': 10, 'drehsinn': 'links'}, False, 'Matrix'),
    ({'verschiebung_m': 0.0, 'drehung_grad': 0}, False, 'nichts versetzt'),
    ({}, False, 'nichts versetzt'),
    ({'verschiebung_m': 0.3, 'vorzeichen': 'plus'}, False, 'richtung'),
    ({'verschiebung_m': 0.3, 'richtung': 'quer'}, False, 'vorzeichen'),
    ({'drehung_grad': 8}, False, 'drehsinn'),
    ({'drehung_grad': 8, 'drehsinn': 'links', 'richtung': 'quer'}, False, 'nur mit Verschiebung'),
    ({'verschiebung_m': 0.3, 'richtung': 'quer', 'vorzeichen': 'plus', 'drehsinn': 'links'},
     False, 'nur mit Drehung'),
    ({'verschiebung_m': True, 'richtung': 'quer', 'vorzeichen': 'plus'}, False, 'Matrix'),
    ({'stufe': 'geworfen'}, False, 'unbekannt'),
    ({'stufe': 'getragen', 'verschiebung_m': 0.3}, False, 'nicht beides'),
    # seit S5 eine gültige Form (Ort aus der Lagenschau); ohne Nummer abgelehnt
    ({'aus': 'lagenschau', 'klasse': 'eindeutig'}, False, 'nummer fehlt'),
    ({'ziel': [1.0, 1.0, 0.0]}, False, 'nur in einem Zusatz'),
    ({'ziel': [1.0, 1.0]}, True, r'\(x, y, Gier\)'),
    ({'ziel': [1.0, 1.0, 0.0], 'drehsinn': 'links'}, True, 'allein'),
    ({'irgendwas': 1}, False, 'unbekannte Schlüssel'),
    ('getragen', False, 'Wörterbuch'),
])
def test_versatz_konfig_lehnt_ab(ort, zusatz, text):
    with pytest.raises(ValueError, match=text):
        rst.versatz_konfig(ort, zusatz=zusatz)


def test_versatz_ort_aus_der_lagenschau_und_sonderort():
    """Seit S5 (Entwurf 3.4): Ort aus der Lagenschau (Klasse, Merkmal, Nummer; das Ziel
    zieht der Lauf vor dem Start) und freier Zielort als erklärter Sonderort."""
    k = rst.versatz_konfig({'aus': 'lagenschau', 'klasse': 'umsehen_hilft',
                            'drehbereich_frei': True, 'nummer': 2})
    assert k == {'form': 'lagenschau', 'klasse': 'umsehen_hilft', 'drehbereich_frei': True,
                 'nummer': 2, 'ziel': None, 'stufe': None, 'zelle': None,
                 'blinde_zelle': False}
    assert rst.versatz_konfig({'aus': 'lagenschau', 'klasse': 'nie_eindeutig',
                               'nummer': 0})['drehbereich_frei'] is None
    with pytest.raises(ValueError, match='noch nicht gezogen'):
        rst.versatz_ziel((0.0, 0.0, 0.0), None, k)
    gezogen = dict(k, ziel=(1.0, 2.0, 0.5))
    assert rst.versatz_ziel((9.0, 9.0, 0.0), None, gezogen) == (1.0, 2.0, 0.5)
    sonder = rst.versatz_konfig({'ziel': [1.0, 2.0, 0.5], 'sonderort': 'in der Tür'})
    assert sonder['form'] == 'ziel' and sonder['sonderort'] == 'in der Tür'
    assert rst.versatz_konfig({'ziel': [1, 2, 0]}, zusatz=True)['sonderort'] is None
    for ort, text in (
            ({'aus': 'liste', 'klasse': 'eindeutig', 'nummer': 0}, 'nur "lagenschau"'),
            ({'aus': 'lagenschau', 'klasse': 'eng', 'nummer': 0}, 'ort.klasse'),
            ({'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': -1}, 'ort.nummer'),
            ({'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': True}, 'ort.nummer'),
            ({'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': 0,
              'drehbereich_frei': 'ja'}, 'Wahrheitswert'),
            ({'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': 0, 'ziel': [1, 1, 0]},
             'unbekannte Schlüssel'),
            ({'sonderort': 'Tür'}, 'nur mit ziel'),
            ({'ziel': [1, 1, 0], 'sonderort': ' '}, 'Grund als Text'),
            ({'ziel': [1, 1, 0], 'sonderort': 'Tür', 'drehsinn': 'links'}, 'allein')):
        with pytest.raises(ValueError, match=text):
            rst.versatz_konfig(ort)
    plan = rst.ereignisse_pruefen([{'id': 'v', 'art': 'versetzen',
                                    'nach': {'bereit_s': 1.0, 'steht': True},
                                    'ort': {'aus': 'lagenschau', 'klasse': 'eindeutig',
                                            'nummer': 0}}], mit_odometrie=True)
    assert plan[0]['versatz']['form'] == 'lagenschau'


def test_stufe_getragen_in_der_groessenordnung_von_k6k(manifest):
    """Benannte Stufe außerhalb der Matrix: etwa 1,5 m und 60°, Weg der Odometrie 0."""
    assert rst.STUFEN['versetzen']['getragen'] == {'verschiebung_m': 1.5, 'drehung_grad': 60}
    k = rst.versatz_konfig({'stufe': 'getragen', 'richtung': 'quer', 'vorzeichen': 'plus',
                            'drehsinn': 'links'})
    assert k['form'] == 'stufe' and k['zelle'] is None and not k['blinde_zelle']
    welt = _laborwelt(manifest)
    ziel = rst.versatz_ziel(welt.pose, welt.raeume[welt.raum_von(welt.pose[:2])], k)
    sprung = welt.versetzen(ziel=ziel)
    assert sprung['verschiebung_m'] == pytest.approx(1.5) and sprung['drehung_rad'] == \
        pytest.approx(math.radians(60), abs=1e-4)
    assert welt.odometrie.lage == pytest.approx([0.0, 0.0, math.radians(60)])
    # Freie Zahlen nur im Zusatz
    assert rst.versatz_konfig({'ziel': [1.0, 2.0, 0.5]}, zusatz=True)['ziel'] == (1.0, 2.0, 0.5)


def test_quote_an_lage_sieht_das_versetzen(manifest):
    """Maß des Starts an der alten Lage: richtig 1,0; nach „getragen“ weit unter 0,80."""
    welt = _laborwelt(manifest)
    gitter, ursprung = rs.karte_rendern(welt, manifest['welt']['aufloesung_m'],
                                        manifest['welt']['karten_ursprung'])
    sys.path.insert(0, str(rs.REPO / 'src' / 'robot_navigation'))
    from robot_navigation.global_scan_matcher import MapScorer
    scorer = MapScorer(gitter, manifest['welt']['aufloesung_m'], ursprung[0], ursprung[1], 0.0)
    winkel, entfernung = welt.scan(2160, True)
    score, quote = rs.quote_an_lage(scorer, rs.scan_punkte(winkel, entfernung), welt.pose)
    assert quote >= 0.95 and score >= 0.9
    alt = welt.pose.copy()
    k = rst.versatz_konfig({'stufe': 'getragen', 'richtung': 'quer', 'vorzeichen': 'plus',
                            'drehsinn': 'links'})
    welt.versetzen(ziel=rst.versatz_ziel(alt, welt.raeume['Labor'], k))
    winkel, entfernung = welt.scan(2160, True)
    _, quote = rs.quote_an_lage(scorer, rs.scan_punkte(winkel, entfernung), alt)
    assert rst.quote_klasse(quote) == 'erkennbar_erwartet'


def _getragen(vorzeichen):
    return {'stufe': 'getragen', 'richtung': 'laengs', 'vorzeichen': vorzeichen,
            'drehsinn': 'links'}


def test_versetzen_vorab_nur_vor_dem_ersten_auftrag(manifest):
    """Seit der Nachbesserung nach Gegenprüfung in Folge: Alle Ereignisse mit bereit_s
    fallen in die Pause vor dem ersten Auftrag (bereit_vor_erstem_auftrag); jedes
    rechnet von der Lage nach dem vorigen. Vorher rechnete jedes vom Startplatz, und
    „zurueck“ (vom Start aus 1,5 m längs minus: außerhalb) galt als unmöglich, obwohl
    der Lauf es nach „gut“ ausgeführt hätte."""
    welt = _laborwelt(manifest)
    ereignisse = rst.ereignisse_pruefen([
        {'id': 'gut', 'art': 'versetzen', 'nach': {'bereit_s': 2.0, 'steht': True},
         'ort': _getragen('plus')},
        {'id': 'zurueck', 'art': 'versetzen', 'nach': {'bereit_s': 2.0, 'steht': True},
         'ort': _getragen('minus')},
        {'id': 'draussen', 'art': 'versetzen', 'nach': {'bereit_s': 2.0, 'steht': True},
         'ort': _getragen('minus')},
        {'id': 'spaeter', 'art': 'versetzen', 'nach': {'auftrag': 1, 'ende_s': 2.0, 'steht': True},
         'ort': {'verschiebung_m': 1.0, 'richtung': 'laengs', 'vorzeichen': 'minus'}},
    ], mit_odometrie=True)
    vorab = rs.versetzen_vorab(welt, ereignisse)
    # spaeter: Lage erst dann bekannt
    assert [v['id'] for v in vorab] == ['gut', 'zurueck', 'draussen']
    assert vorab[0]['grund'] is None and vorab[0]['ziel'][:2] == pytest.approx([0.8, 2.3])
    assert vorab[1]['grund'] is None and vorab[1]['ziel'][:2] == pytest.approx([0.8, 0.8])
    assert vorab[1]['ziel'][2] == pytest.approx(math.radians(120), abs=1e-4)   # zweimal 60°
    assert vorab[2]['grund'].startswith('Ziel liegt in keinem Raum')
    assert welt.versetzungen == [] and welt.pose[:2] == pytest.approx([0.8, 0.8])
    # Ein unmögliches bewegt die Lage nicht; die Reihenfolge ist die des Plans (bereit_s)
    ereignisse = rst.ereignisse_pruefen([
        {'id': 'spaet', 'art': 'versetzen', 'nach': {'bereit_s': 3.0, 'steht': True},
         'ort': _getragen('minus')},
        {'id': 'frueh', 'art': 'versetzen', 'nach': {'bereit_s': 1.0, 'steht': True},
         'ort': _getragen('plus')},
        {'id': 'mitte', 'art': 'versetzen', 'nach': {'bereit_s': 2.0, 'steht': True},
         'ort': _getragen('plus')},
    ], mit_odometrie=True)
    vorab = rs.versetzen_vorab(welt, ereignisse)
    assert [v['id'] for v in vorab] == ['frueh', 'mitte', 'spaet']
    assert vorab[0]['grund'] is None and vorab[1]['grund'] is not None   # 3,8 m: draußen
    assert vorab[2]['grund'] is None and vorab[2]['ziel'][:2] == pytest.approx([0.8, 0.8])


def test_bereit_s_nur_mit_pause_vor_dem_ersten_auftrag(tmp_path):
    """Befund der Gegenprüfung: Ohne Warten des ersten Auftrags prüfte der Lauf ein
    Ereignis mit bereit_s erst nach dem Senden (in oder nach der Mission). Seit der
    Nachbesserung lehnt lade_manifest das ab; mit Pause ab bereit_s fällt es davor."""
    versetzen = {'id': 'v1', 'art': 'versetzen', 'nach': {'bereit_s': 2.0, 'steht': True},
                 'ort': _getragen('plus')}
    plan = rst.ereignisse_pruefen([versetzen], mit_odometrie=True)
    for auftraege, gut in (([{}], False),
                           ([{'warte_auf': 'zeit', 'pause_s': 1.9}], False),
                           ([{'warte_auf': 'zeit', 'pause_s': 2.0}], True),
                           ([{'warte_auf': 'bereit', 'pause_s': 2.5, 'frist_s': 10.0}], True),
                           ([{'warte_auf': 'bereit', 'frist_s': 10.0}], False),
                           # Seit Wiederfinden Commit 15, dritter Teil: warten auf ein Urteil,
                           # das erst die Folge des Ereignisses ist
                           ([{'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'refuted',
                              'pause_s': 0.0, 'frist_s': 20.0}], True),
                           ([{'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'supported',
                              'pause_s': 0.2, 'frist_s': 2.0}], True),
                           ([{'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'confirmed',
                              'pause_s': 0.0, 'frist_s': 20.0}], False),
                           ([{'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'refuted',
                              'pause_s': 0.0, 'frist_s': 1.5}], False)):
        a = rst.auftraege_pruefen(_szen(auftraege=auftraege), FAHRZIELE)
        if gut:
            rst.bereit_vor_erstem_auftrag(plan, a)
        else:
            with pytest.raises(ValueError, match='bereit_s'):
                rst.bereit_vor_erstem_auftrag(plan, a)
    # Ohne Auslöser bereit_s keine Bedingung (auch für andere Arten gilt sie)
    rst.bereit_vor_erstem_auftrag([], rst.auftraege_fuer(_szen()))
    andere = rst.ereignisse_pruefen([{'id': 'n', 'art': 'notaus', 'nach': {'bereit_s': 4.0}}])
    with pytest.raises(ValueError, match='ab 4 s'):
        rst.bereit_vor_erstem_auftrag(andere, rst.auftraege_fuer(_szen()))

    def aendern(m, auftraege=None):
        s = _szenario(m, 'gleicher_raum')
        s['stoerungen'] = {'odometrie': {'stufe': 'getrennt_ideal'}}
        s['ereignisse'] = [versetzen]
        if auftraege is not None:
            s['auftraege'] = auftraege
    with pytest.raises(ValueError, match='gleicher_raum: .*bereit_s'):
        rs.lade_manifest(_manifest_mit(tmp_path, aendern))
    m = rs.lade_manifest(_manifest_mit(tmp_path, lambda m: aendern(
        m, [{'warte_auf': 'zeit', 'pause_s': 2.0}])))
    assert rst.auftraege_fuer(rs.szenario_holen(m, 'gleicher_raum'))[0]['pause_s'] == 2.0


# ---------------------------------------------------------------------------
#  Aufträge und Auftragswege (Entwurf 3.9, Commit S3)
# ---------------------------------------------------------------------------

def test_ohne_auftraege_einer_ueber_das_werkzeug_wie_vorher(manifest):
    for s in manifest['szenarien']:
        assert 'auftraege' not in s and 'ereignisse' not in s
        assert rst.auftraege_fuer(s) == [{'nummer': 1, 'raum': s['raum'], 'weg': 'werkzeug',
                                          'warte_auf': 'nichts', 'pause_s': 0.0,
                                          'frist_s': None, 'erwartet': None}]
        assert rst.auftraege_pruefen(s, manifest['welt']['fahrziele']) == rst.auftraege_fuer(s)
        assert rst.ereignisse_pruefen(s.get('ereignisse')) == []


def _szen(**schluessel):
    return dict({'id': 'probe', 'raum': 'Labor'}, **schluessel)


FAHRZIELE = {'Labor': [2.2, 2.0, 0.0], 'Küche': [5.6, 2.3, 0.0]}


def test_auftraege_pruefen_nimmt_folgen_an():
    s = _szen(auftraege=[
        {},
        {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': 3.0,
         'erwartet': {'abgelehnt_beginnt': 'Reale Raumfahrt gesperrt'}},
        {'raum': 'Labor', 'warte_auf': 'bereit', 'frist_s': 60.0,
         'erwartet': {'mission': ['success'], 'ziel_xy_m': 0.3, 'ziel_gier_rad': 0.5,
                      'kein_kontakt': True}},
        {'raum': 'Küche', 'weg': 'direkt'}])
    a = rst.auftraege_pruefen(s, FAHRZIELE)
    assert [x['raum'] for x in a] == ['Labor', 'Küche', 'Labor', 'Küche']
    assert [x['weg'] for x in a] == ['werkzeug', 'direkt', 'werkzeug', 'direkt']
    assert a[1]['pause_s'] == 3.0 and a[2]['frist_s'] == 60.0 and a[2]['pause_s'] == 0.0
    assert a[3]['warte_auf'] == 'nichts'


@pytest.mark.parametrize('auftraege, text', [
    ([], 'nichtleere Liste'),
    ([{'raum': 'Küche'}], 'raum des Szenarios'),
    ([{'erwartet': {'mission': ['success']}}], 'kein eigenes erwartet'),
    ([{}, {'weg': 'direkt'}], 'raum fehlt'),
    ([{}, {'raum': 'Bad', 'weg': 'direkt'}], 'kein Fahrziel'),
    ([{}, {'raum': 'Küche', 'weg': 'app'}], 'weg'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'immer'}], 'warte_auf'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'pause_s': 2.0}], 'ohne pause_s'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit'}], 'pause_s'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': 0.0}], 'pause_s'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': 1.0,
           'frist_s': 5.0}], 'nur mit warte_auf bereit'),
    ([{}, {'raum': 'Küche', 'warte_auf': 'bereit'}], 'frist_s'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'erwartet': {'monitor_haelt': True}}],
     'unbekannte Schlüssel'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'erwartet': {'ziel_xy_m': 0.3}}], 'nur zusammen'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'erwartet': {
        'abgelehnt_beginnt': 'X', 'mission': ['failed']}}], 'steht allein'),
    # „direkt“ ist Pflicht: abgelehnt werden soll, oder ohne Warten auf bereit
    ([{}, {'raum': 'Küche', 'warte_auf': 'bereit', 'frist_s': 10.0,
           'erwartet': {'abgelehnt_beginnt': 'X'}}], 'braucht weg direkt'),
    ([{}, {'raum': 'Küche'}], 'nur weg direkt'),
    ([{}, {'raum': 'Küche', 'warte_auf': 'zeit', 'pause_s': 3.0}], 'nur weg direkt'),
    ([{}, 'Küche'], 'Wörterbuch'),
    ([{}, {'raum': 'Küche', 'weg': 'direkt', 'zeit': 3}], 'unbekannte Schlüssel'),
])
def test_auftraege_pruefen_lehnt_ab(auftraege, text):
    with pytest.raises(ValueError, match=text):
        rst.auftraege_pruefen(_szen(auftraege=auftraege), FAHRZIELE)


def test_manifest_mit_auftraegen_und_ereignissen(tmp_path):
    def aendern(m):
        s = _szenario(m, 'gleicher_raum')
        s['stoerungen'] = {'odometrie': {'stufe': 'getrennt_ideal'}}
        s['auftraege'] = [{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'bereit',
                               'frist_s': 60.0, 'erwartet': {'abgelehnt_beginnt': 'Reale'}}]
        s['ereignisse'] = [
            {'id': 'v1', 'art': 'versetzen', 'nach': {'auftrag': 1, 'ende_s': 3.0, 'steht': True},
             'ort': {'stufe': 'getragen', 'richtung': 'quer', 'vorzeichen': 'plus',
                     'drehsinn': 'links'}},
            {'id': 'n1', 'art': 'notaus', 'nach': {'ereignis': 'v1', 'nach_s': 1.0},
             'loesen_nach_s': 5.0}]
    m = rs.lade_manifest(_manifest_mit(tmp_path, aendern))
    s = rs.szenario_holen(m, 'gleicher_raum')
    assert len(rst.auftraege_fuer(s)) == 2
    # Fehler tragen die Kennung des Szenarios
    for falsch, text in (
            (lambda s: s.pop('stoerungen'), 'gleicher_raum: .*getrennte Odometrie'),
            (lambda s: s['auftraege'][1].__setitem__('weg', 'werkzeug'),
             'gleicher_raum: .*braucht weg direkt'),
            (lambda s: s['ereignisse'][1]['nach'].__setitem__('ereignis', 'v9'),
             'gleicher_raum: .*kein früheres Ereignis'),
            (lambda s: s['ereignisse'][0]['nach'].__setitem__('auftrag', 3),
             'gleicher_raum: .*auftrag')):
        with pytest.raises(ValueError, match=text):
            rs.lade_manifest(_manifest_mit(tmp_path, lambda m, f=falsch: (
                aendern(m), f(_szenario(m, 'gleicher_raum')))))


# ---------------------------------------------------------------------------
#  Ereignisplan und Bewegungsauslöser (Entwurf 3.9, Commit S3)
# ---------------------------------------------------------------------------

def _e(kennung, art='abbrechen', **schluessel):
    schluessel.setdefault('nach', {'bereit_s': 0.0})
    return dict({'id': kennung, 'art': art}, **schluessel)


@pytest.mark.parametrize('ereignisse, schalter, text', [
    ('v1', {}, 'Liste'),
    ([_e('a', art='gaenger')], {}, 'S9'),
    # seit S6 gebaut: knoten_beenden braucht einen erlaubten Knoten (vorher: „kommt mit S6“)
    ([_e('a', art='knoten_beenden')], {}, 'knoten: None nicht erlaubt'),
    ([_e('a', art='knoten_beenden', knoten='launch')], {}, 'nicht erlaubt'),
    ([_e('a', art='knoten_beenden', knoten='raumfahrt_sim_anlage')], {}, 'nicht erlaubt'),
    ([_e('a', art='knoten_beenden', knoten='amcl', frist_aus=['amcl'])], {}, 'frist_aus'),
    ([_e('a', art='laserpause', dauer_s=1.0, frist_aus=['x', ''])], {}, 'frist_aus'),
    ([_e('a', art='notaus', frist_aus=['x', 'y'])], {}, 'unbekannte Schlüssel'),
    ([_e('#a')], {}, 'beginnt mit #'),
    ([_e('a', art='kiste')], {}, 'unbekannte Art'),
    ([_e('a'), _e('a')], {}, 'doppelt'),
    ([_e('')], {}, 'id fehlt'),
    ([{'id': 'a', 'art': 'abbrechen'}], {}, 'nach fehlt'),
    ([_e('a', nach={'bereit_s': 1.0, 'auftrag': 1})], {}, 'unbekannte Form'),
    ([_e('a', nach={'bereit_s': -1.0})], {}, 'ab 0'),
    ([_e('a', nach={'bereit_s': 1.0, 'steht': 'ja'})], {}, 'Wahrheitswert'),
    ([_e('a', nach={'auftrag': 2, 'ende_s': 1.0})], {}, 'auftrag'),
    ([_e('a', nach={'auftrag': 1, 'in_tuer': 3})], {'anzahl_tueren': 3}, 'in_tuer'),
    ([_e('a', nach={'auftrag': 1, 'in_tuer': 0})], {}, 'keine Türöffnung'),
    ([_e('a', nach={'ereignis': 'b', 'nach_s': 1.0}), _e('b')], {}, 'kein früheres'),
    ([_e('a', nach={'ereignis': 'a', 'nach_s': 1.0})], {}, 'kein früheres'),
    ([_e('a', nach={'bewegung': 'kriecht', 'seit_s': 1.0})], {}, 'bewegung'),
    ([_e('a', nach={'bewegung': 'rueckwaerts'})], {}, 'unbekannte Form'),
    ([_e('a', art='versetzen', nach={'bereit_s': 1.0, 'steht': True},
         ort={'drehung_grad': 8, 'drehsinn': 'links'})], {}, 'getrennte Odometrie'),
    ([_e('a', art='versetzen', nach={'bereit_s': 1.0},
         ort={'drehung_grad': 8, 'drehsinn': 'links'})], {'mit_odometrie': True}, 'nur im Stand'),
    ([_e('a', art='versetzen', nach={'bereit_s': 1.0, 'steht': True})],
     {'mit_odometrie': True}, 'ort fehlt'),
    ([_e('a', art='versetzen', nach={'bereit_s': 1.0, 'steht': True},
         ort={'drehung_grad': 9, 'drehsinn': 'links'})], {'mit_odometrie': True},
     r'ereignisse\[1\]\.ort: drehung_grad'),
    ([_e('a', art='versetzen', nach={'bereit_s': 1.0, 'steht': True}, kreisel_sieht_drehung=False,
         ort={'drehung_grad': 8, 'drehsinn': 'links'})], {'mit_odometrie': True},
     'nur in einem Zusatz'),
    ([_e('a', art='laserpause')], {}, 'dauer_s'),
    ([_e('a', art='odom_pause', dauer_s=0.0)], {}, 'dauer_s'),
    ([_e('a', art='notaus', loesen_nach_s=0)], {}, 'loesen_nach_s'),
    ([_e('a', art='sperre', rechteck=[1.0, 0.5, 0.0, 1.0])], {}, 'rechteck'),
    ([_e('a', art='sperre', rechteck=[0.0, 0.5, 0.0, 1.0], entfernen_nach_s=-1)], {},
     'entfernen_nach_s'),
    ([_e('a', art='abbrechen', dauer_s=1.0)], {}, 'unbekannte Schlüssel'),
])
def test_ereignisse_pruefen_lehnt_ab(ereignisse, schalter, text):
    with pytest.raises(ValueError, match=text):
        rst.ereignisse_pruefen(ereignisse, **schalter)


def test_ereignisse_pruefen_nimmt_jede_art_an():
    plan = rst.ereignisse_pruefen([
        _e('v', art='versetzen', nach={'bewegung': 'mission_steht', 'seit_s': 1.0, 'steht': True},
           ort={'verschiebung_m': 0.5, 'richtung': 'quer', 'vorzeichen': 'minus'}),
        _e('n', art='notaus', nach={'bewegung': 'sucht_dreht', 'seit_s': 0.5}, loesen_nach_s=3),
        _e('c', art='abbrechen', nach={'auftrag': 1, 'gefahren_m': 0.3, 'mindest_v': 0.05}),
        _e('l', art='laserpause', nach={'auftrag': 2, 'in_tuer': 1}, dauer_s=2.0),
        _e('o', art='odom_pause', nach={'ereignis': 'l', 'nach_s': 0.5}, dauer_s=2),
        _e('s', art='sperre', nach={'auftrag': 2, 'ende_s': 1.0}, rechteck=[0, 1, 0, 1],
           entfernen_nach_s=5),
        _e('z', art='versetzen', nach={'bereit_s': 1.0, 'steht': True}, kreisel_sieht_drehung=False,
           ort={'ziel': [1.0, 1.0, 0.0]})],
        anzahl_auftraege=2, anzahl_tueren=2, zusatz=True, mit_odometrie=True)
    assert [e['id'] for e in plan] == ['v', 'n', 'c', 'l', 'o', 's', 'z']
    assert plan[0]['versatz']['zelle'] == (0.5, 0) and plan[0]['kreisel_sieht_drehung'] is True
    assert plan[1]['loesen_nach_s'] == 3.0 and plan[3]['dauer_s'] == 2.0
    assert plan[5]['rechteck'] == [0.0, 1.0, 0.0, 1.0] and plan[5]['entfernen_nach_s'] == 5.0
    assert plan[6]['kreisel_sieht_drehung'] is False and plan[6]['versatz']['form'] == 'ziel'
    assert set(rst.EREIGNIS_SCHLUESSEL) | set(rst.EREIGNIS_SPAETER) == {
        'versetzen', 'gaenger', 'kiste_hinter', 'sperre', 'laserpause', 'notaus', 'abbrechen',
        'odom_pause', 'knoten_beenden',
        # seit Simulation F14 (Paket Freikommen)
        'fremdsender',
        # seit KONZEPT 10.42 (nachgespielte Sensorkette, alte Marken hinter dem Mast)
        'radluecke', 'motoren_stumm', 'geisterpunkte'}


class _Uhr:
    """Nachgestellte Uhr für warten_auf: Schlafen rückt die Zeit vor; je tick() ein Eintrag."""

    def __init__(self, bereit_ab=None):
        self.t, self.ticks, self.bereit_ab = 100.0, [], bereit_ab

    def __call__(self):
        return self.t

    def schlafen(self, s):
        self.t += s

    def tick(self):
        self.ticks.append(self.t)

    def bereit(self):
        return None if self.bereit_ab is None else self.t >= self.bereit_ab


def _warten(auftrag, uhr):
    roh = {}
    senden = rst.warten_auf(dict({'weg': 'werkzeug', 'pause_s': 0.0, 'frist_s': None}, **auftrag),
                            roh, lambda: uhr.t - 100.0, uhr.bereit, uhr.tick, uhr=uhr,
                            schlafen=uhr.schlafen)
    return senden, roh


def test_warten_auf_frist_bei_bereit_mit_werkzeug_sendet_nicht():
    """Entwurf 7.1 (Befund der Gegenprüfung: ohne ROS ungeprüft): Frist bei „bereit“ mit
    werkzeug sendet nicht; mit direkt wird gesendet (die Ablehnung ist das Ergebnis)."""
    uhr = _Uhr()
    senden, roh = _warten({'warte_auf': 'bereit', 'frist_s': 2.0}, uhr)
    assert senden is False and roh['frist_bereit_abgelaufen'] and roh['nicht_gesendet_frist']
    assert uhr.t - 100.0 == pytest.approx(2.0, abs=0.06) and len(uhr.ticks) >= 40
    # Der Lauf sendet dann nichts (Schleife: „if not warten(...): continue“) und bewerte
    # macht den Lauf ungültig
    assert rs.bewerte(_szen(auftraege=[{}]), {'auftraege': [roh]})[2][
        'auftraege_gesendet'] is False
    uhr = _Uhr()
    senden, roh = _warten({'warte_auf': 'bereit', 'frist_s': 2.0, 'weg': 'direkt'}, uhr)
    assert senden is True and roh['frist_bereit_abgelaufen'] and 'nicht_gesendet_frist' not in roh
    # Wird ready rechtzeitig true: senden, ohne Vermerk
    uhr = _Uhr(bereit_ab=101.0)
    senden, roh = _warten({'warte_auf': 'bereit', 'frist_s': 2.0}, uhr)
    assert senden is True and roh == {'t_warte_ab_s': 0.0}
    assert uhr.t == pytest.approx(101.0, abs=0.06)


def test_warten_auf_nichts_und_zeit():
    uhr = _Uhr()
    senden, roh = _warten({'warte_auf': 'nichts'}, uhr)
    assert senden is True and roh == {'t_warte_ab_s': 0.0} and uhr.ticks == []
    uhr = _Uhr()
    senden, roh = _warten({'warte_auf': 'zeit', 'pause_s': 1.0}, uhr)
    assert senden is True and roh == {'t_warte_ab_s': 0.0}
    # Je Takt ein tick(), dazu einer nach dem Ende der Pause (bereit_s gleich pause_s)
    assert len(uhr.ticks) >= 21 and uhr.ticks[-1] >= 101.0 - 1e-9
    assert uhr.ticks[-1] == uhr.ticks[-2]
    # Pause vor „bereit“ zählt mit: erst die Pause, dann die Frist
    uhr = _Uhr()
    senden, roh = _warten({'warte_auf': 'bereit', 'pause_s': 1.0, 'frist_s': 0.5}, uhr)
    assert senden is False and uhr.t - 100.0 == pytest.approx(1.5, abs=0.11)


def test_abbrechen_sendet_genau_eine_nachricht():
    """Entwurf 7.1 (Befund der Gegenprüfung: ohne ROS ungeprüft): Das Ereignis abbrechen
    sendet genau eine Nachricht wie die App, auch wenn sein Auslöser weiter gilt."""
    plan = rst.Ereignisplan(rst.ereignisse_pruefen([
        _e('c', art='abbrechen', nach={'bewegung': 'rueckwaerts', 'seit_s': 0.2})]))
    gesendet = []
    for i in range(40):                                  # 2 s lang gilt der Auslöser
        zustand = _zustand(10.0 + i * 0.05, bewegung={'rueckwaerts': 0.3 + i * 0.05})
        for e in plan.faellig(zustand):
            assert e['art'] == 'abbrechen'
            rst.abbrechen_ausfuehren(lambda thema, n: gesendet.append((thema, n)),
                                     '/mission_manager/command_json', plan, e['id'], zustand['t'])
    assert gesendet == [('/mission_manager/command_json', {'type': 'cancel'})]
    assert plan.bericht()[0]['status'] == 'ausgefuehrt'
    # Ein zweiter Aufruf für dasselbe Ereignis sendet nichts (erst vermerkt, dann gesendet)
    with pytest.raises(ValueError, match='schon'):
        rst.abbrechen_ausfuehren(lambda thema, n: gesendet.append((thema, n)), 'x', plan, 'c',
                                 13.0)
    assert len(gesendet) == 1
    # Die Nachricht ist eine Kopie (die Vorlage bleibt unverändert)
    assert rst.ABBRECHEN_NACHRICHT == {'type': 'cancel'}


def test_sperre_rechteck_auch_mit_frist_aus_geprueft(monkeypatch):
    """Befund der Gegenprüfung: Die Prüfung von rechteck hing als elif an „frist_aus in e“.
    Heute lehnt EREIGNIS_SCHLUESSEL frist_aus an einer Sperre ab; erlaubte man es, fiele
    die Prüfung still weg. Seit der Nachbesserung steht sie in der Kette der Arten."""
    sperre = {'id': 's', 'art': 'sperre', 'nach': {'bereit_s': 0.0}, 'rechteck': [1, 0, 0, 1]}
    with pytest.raises(ValueError, match='rechteck'):
        rst.ereignisse_pruefen([sperre])
    with pytest.raises(ValueError, match='unbekannte Schlüssel'):
        rst.ereignisse_pruefen([dict(sperre, rechteck=[0, 1, 0, 1], frist_aus=['a', 'b'])])
    monkeypatch.setitem(rst.EREIGNIS_SCHLUESSEL, 'sperre',
                        rst.EREIGNIS_SCHLUESSEL['sperre'] | {'frist_aus'})
    with pytest.raises(ValueError, match='rechteck'):
        rst.ereignisse_pruefen([dict(sperre, frist_aus=['a', 'b'])])
    plan = rst.ereignisse_pruefen([dict(sperre, rechteck=[0, 1, 0, 1], frist_aus=['a', 'b'])])
    assert plan[0]['rechteck'] == [0.0, 1.0, 0.0, 1.0] and plan[0]['frist_aus'] == ['a', 'b']


def _zustand(t, **schluessel):
    return dict({'t': t, 't_bereit': 10.0, 'auftraege': {}, 'v': 0.0, 'steht': True,
                 'tuer': None, 'bewegung': {}}, **schluessel)


def test_ereignisplan_jeder_ausloeser():
    plan = rst.Ereignisplan(rst.ereignisse_pruefen([
        _e('b', nach={'bereit_s': 3.0}),
        _e('g', nach={'auftrag': 1, 'gefahren_m': 0.3, 'mindest_v': 0.05}),
        _e('e', nach={'auftrag': 1, 'ende_s': 2.0}),
        _e('t', nach={'auftrag': 2, 'in_tuer': 0}),
        _e('f', nach={'ereignis': 'b', 'nach_s': 1.0}),
        _e('m', nach={'bewegung': 'mission_steht', 'seit_s': 1.5, 'steht': True})],
        anzahl_auftraege=2, anzahl_tueren=1))
    gilt = lambda kennung, z: plan.ausloeser_gilt(  # noqa: E731
        next(e for e in plan.ereignisse if e['id'] == kennung)['nach'], z)
    assert not gilt('b', _zustand(12.9)) and gilt('b', _zustand(13.0))
    assert not gilt('b', _zustand(50.0, t_bereit=None))
    laeuft = {1: {'laeuft': True, 'gefahren_m': 0.31, 't_ende': None}}
    assert gilt('g', _zustand(20.0, auftraege=laeuft, v=0.06))
    assert not gilt('g', _zustand(20.0, auftraege=laeuft, v=0.04))          # mindest_v
    assert not gilt('g', _zustand(20.0, auftraege={1: dict(laeuft[1], laeuft=False)}, v=0.06))
    assert not gilt('g', _zustand(20.0, auftraege={1: dict(laeuft[1], gefahren_m=0.2)}, v=0.06))
    vorbei = {1: {'laeuft': False, 'gefahren_m': 2.0, 't_ende': 40.0}}
    assert not gilt('e', _zustand(41.9, auftraege=vorbei)) and gilt('e', _zustand(42.0,
                                                                              auftraege=vorbei))
    assert not gilt('e', _zustand(99.0, auftraege=laeuft))                   # ohne Ende nie
    zwei = {2: {'laeuft': True, 'gefahren_m': 1.0, 't_ende': None}}
    assert gilt('t', _zustand(50.0, auftraege=zwei, tuer=0))
    assert not gilt('t', _zustand(50.0, auftraege=zwei, tuer=None))
    assert not gilt('t', _zustand(50.0, auftraege={2: dict(zwei[2], laeuft=False)}, tuer=0))
    assert not gilt('f', _zustand(20.0))                                     # b noch nicht
    plan.ausgefuehrt('b', 13.0)
    assert not gilt('f', _zustand(13.9)) and gilt('f', _zustand(14.0))
    assert gilt('m', _zustand(60.0, bewegung={'mission_steht': 1.5}))
    assert not gilt('m', _zustand(60.0, bewegung={'mission_steht': 1.4}))
    assert not gilt('m', _zustand(60.0, bewegung={'mission_steht': None}))
    assert not gilt('m', _zustand(60.0, bewegung={'mission_steht': 3.0}, steht=False))


def test_ereignisplan_einmal_reihenfolge_und_bericht():
    plan = rst.Ereignisplan(rst.ereignisse_pruefen([
        _e('a', nach={'bereit_s': 1.0}), _e('b', nach={'bereit_s': 0.0}),
        _e('c', nach={'bereit_s': 0.0}), _e('d', nach={'ereignis': 'c', 'nach_s': 0.0})]))
    assert [e['id'] for e in plan.faellig(_zustand(10.5))] == ['b', 'c']      # Reihenfolge
    assert [e['id'] for e in plan.faellig(_zustand(11.0))] == ['a', 'b', 'c']
    plan.ausgefuehrt('b', 11.0, wert=1)
    plan.nicht_ausfuehrbar('c', 11.0, 'Ziel belegt')
    plan.versuch('a', 'Sperre läge auf Amadeus')
    plan.versuch('a', 'Sperre läge auf Amadeus')
    assert [e['id'] for e in plan.faellig(_zustand(12.0))] == ['a']          # einmal, d nie
    with pytest.raises(ValueError, match='schon'):
        plan.ausgefuehrt('b', 12.0)
    assert plan.offen() == ['a', 'd'] and plan.letzte_ausfuehrung() == 11.0
    assert not plan.alle_ausgefuehrt()
    plan.abschliessen(30.0)
    bericht = {b['id']: b for b in plan.bericht()}
    assert bericht['b']['ausgefuehrt'] and bericht['b']['info'] == {'wert': 1}
    assert bericht['c']['grund'] == 'Ziel belegt' and not bericht['c']['ausgefuehrt']
    assert bericht['a']['grund'].startswith('Auslöser trat bis zum Ende nicht ein (2 Versuche')
    assert bericht['d']['status'] == 'nicht_ausfuehrbar' and bericht['d']['nach'] == {
        'ereignis': 'c', 'nach_s': 0.0}
    assert plan.offen() == []


def test_ereignisplan_was_nach_dem_letzten_auftrag_noch_eintreten_kann():
    plan = rst.Ereignisplan(rst.ereignisse_pruefen([
        _e('zeit', nach={'bereit_s': 500.0}),
        _e('weg', nach={'auftrag': 1, 'gefahren_m': 1.0}),
        _e('tuer', nach={'auftrag': 1, 'in_tuer': 0}),
        _e('ende', nach={'auftrag': 1, 'ende_s': 5.0}),
        _e('ende2', nach={'auftrag': 2, 'ende_s': 5.0}),
        _e('folge', nach={'ereignis': 'weg', 'nach_s': 1.0}),
        _e('folge2', nach={'ereignis': 'zeit', 'nach_s': 1.0}),
        _e('dreht', nach={'bewegung': 'sucht_dreht', 'seit_s': 1.0})],
        anzahl_auftraege=2, anzahl_tueren=1))
    stand = {1: {'laeuft': False, 't_ende': 30.0}, 2: {'laeuft': False, 't_ende': None}}
    assert plan.koennen_noch(stand) == ['zeit', 'ende', 'folge2', 'dreht']


def test_bewegungsmelder_seit_und_steht():
    melder = rst.Bewegungsmelder(rs.TOR_PHASEN)
    assert melder.aktualisieren(0.0, 0.0, 0.1, None)['sucht_dreht'] is None   # ready unbekannt
    assert melder.aktualisieren(0.1, 0.0, 0.1, False)['sucht_dreht'] == 0.0
    assert melder.aktualisieren(0.6, 0.01, -0.06, False)['sucht_dreht'] == pytest.approx(0.5)
    assert melder.aktualisieren(0.7, 0.03, 0.1, False)['sucht_dreht'] is None  # fährt
    assert melder.aktualisieren(0.8, 0.0, 0.04, False)['sucht_dreht'] is None  # dreht kaum
    assert melder.aktualisieren(0.9, -0.02, 0.0, True)['rueckwaerts'] == 0.0
    assert melder.aktualisieren(1.0, -0.019, 0.0, True)['rueckwaerts'] is None
    assert not melder.steht
    phase = rs.TOR_PHASEN[1]
    assert melder.aktualisieren(2.0, 0.004, 0.009, True, 'running', phase)['mission_steht'] == 0.0
    assert melder.steht
    assert melder.aktualisieren(3.5, 0.0, 0.0, True, 'running', phase)['mission_steht'] == \
        pytest.approx(1.5)
    assert melder.aktualisieren(3.6, 0.0, 0.0, True, 'running', 'abbruch_angefordert')[
        'mission_steht'] is None
    assert melder.aktualisieren(3.7, 0.0, 0.0, True, 'idle', None)['mission_steht'] is None
    assert melder.aktualisieren(3.8, 0.006, 0.0, True, 'running', phase)['mission_steht'] is None


def test_bewegungsschwellen_wie_das_messwerkzeug():
    """Steht und dreht wie tools/kartierung/raumfahrt_messung.py (dort gelesen, nicht geladen)."""
    quelle = (rs.REPO / 'tools' / 'kartierung' / 'raumfahrt_messung.py').read_text(encoding='utf-8')
    werte = {}
    for knoten in ast.parse(quelle).body:
        if isinstance(knoten, ast.Assign) and isinstance(knoten.targets[0], ast.Tuple):
            namen = [n.id for n in knoten.targets[0].elts]
            if set(namen) & {'STEHEN_V', 'DREHEN_W'}:
                werte.update(zip(namen, ast.literal_eval(knoten.value)))
    assert (werte['STEHEN_V'], werte['STEHEN_W']) == (rst.STEHEN_V, rst.STEHEN_W)
    assert (werte['DREHEN_W'], werte['DREHEN_V']) == (rst.DREHEN_W, rst.DREHEN_V)


def test_tuer_von():
    tueren = [(3.2, 3.25, 0.9, 1.7), (4.45, 4.5, 2.7, 3.36)]
    assert rst.tuer_von(tueren, (3.22, 1.0)) == 0 and rst.tuer_von(tueren, (4.5, 3.0)) == 1
    assert rst.tuer_von(tueren, (3.0, 1.0)) is None and rst.tuer_von([], (0, 0)) is None


# ---------------------------------------------------------------------------
#  Bewertung je Auftrag, Ablehnung, lage_verlauf (Commit S3)
# ---------------------------------------------------------------------------

def _roh(**schluessel):
    return dict({'nummer': 2, 'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'nichts',
                 't_warte_ab_s': 99.0, 't_gesendet_s': 100.0, 't_beobachtet_bis_s': 110.0,
                 'lief': False, 'weg_start': 5.0, 'weg_ende': 5.0, 'kontakte_vorher': 0,
                 'kontakte_nachher': 0, 'endpose': [5.0, 2.0, 0.1], 'abgelehnt_s': 101.0,
                 'abgelehnt_text': 'Reale Raumfahrt gesperrt: globale Lokalisierung fehlt'},
                **schluessel)


AUFTRAG_ABGELEHNT = {'raum': 'Küche', 'weg': 'direkt',
                     'erwartet': {'abgelehnt_beginnt': 'Reale Raumfahrt gesperrt'}}


def test_auftrag_block_abgelehnt_aus_status_oder_protokoll():
    text = 'Reale Raumfahrt gesperrt: globale Lokalisierung fehlt'
    missionen = [(50.0, 'success', 'fertig', 'Ziel erreicht', None)]
    tor = [(100.5, 0.0, 0.0), (99.0, 0.1, 0.0), (111.0, 0.1, 0.0)]
    block = rs.auftrag_block(_roh(), AUFTRAG_ABGELEHNT, missionen, tor, [(100.2, text)], [],
                             [], (5.6, 2.3, 0.0))
    assert block['ablehnung'] == text and block['lief'] is False
    assert block['endzustand'] is None and block['tor_nicht_null'] == 0
    assert block['weg_m'] == 0.0 and block['kontakt'] is False
    assert block['ziel']['xy_m'] == pytest.approx(math.hypot(0.6, 0.3), abs=1e-3)
    # Derselbe Grund wie beim vorigen Mal: last_rejection ändert sich nicht; dann zählt
    # die Erkennung zur Laufzeit nur, wenn das Protokoll die Ablehnung im Fenster zeigt
    ohne = rs.auftrag_block(_roh(), AUFTRAG_ABGELEHNT, missionen, tor, [], [], [], (5.6, 2.3, 0))
    assert ohne['ablehnung'] is None
    mit = rs.auftrag_block(_roh(), AUFTRAG_ABGELEHNT, missionen, tor, [], [(100.1, text)], [],
                           (5.6, 2.3, 0))
    assert mit['ablehnung'] == text and mit['ablehnung_im_protokoll'] == text
    # Nicht gesendet: nur die Kopfdaten
    leer = rs.auftrag_block({'nummer': 2, 'raum': 'Küche', 'nicht_gesendet_frist': True},
                            AUFTRAG_ABGELEHNT, missionen, tor, [], [], [], (5.6, 2.3, 0))
    assert leer['nicht_gesendet_frist'] is True and 'lief' not in leer


def test_auftrag_block_gefahren_mit_tuer():
    tuer = [4.45, 4.5, 2.7, 3.36]
    auftrag = {'raum': 'Küche', 'erwartet': {'mission': ['success'], 'durch_tuer': tuer}}
    missionen = [(99.0, 'idle', None, None, None), (100.3, 'running', 'fahre_zum_raum', 'x', {}),
                 (130.0, 'success', 'fertig', 'Raumziel erreicht.', None),
                 (140.0, 'running', 'fahre_zum_raum', 'x', {})]
    verlauf = [(t, 4.0 + 0.02 * (t - 100), 3.0, 0, 0, 0, 0, 0) for t in range(100, 136)]
    roh = _roh(lief=True, weg_ende=7.5, kontakte_nachher=2, endpose=[5.6, 2.35, 0.0],
               t_beobachtet_bis_s=136.0, abgelehnt_s=None, abgelehnt_text=None)
    block = rs.auftrag_block(roh, auftrag, missionen, [(101.0, 0.1, 0.0)], [], [], verlauf,
                             (5.6, 2.3, 0.0))
    assert block['endzustand'] == 'success' and block['meldung'] == 'Raumziel erreicht.'
    assert block['dauer_s'] == 30.0 and block['tor_nicht_null'] == 1
    assert block['weg_m'] == 2.5 and block['kontakt'] is True
    assert block['tuer_durchfahren'] is True and block['ziel']['xy_m'] == 0.05
    # Ohne Erwartung durch_tuer keine Türprüfung
    assert 'tuer_durchfahren' not in rs.auftrag_block(roh, {'raum': 'Küche'}, missionen, [], [],
                                                      [], verlauf, (5.6, 2.3, 0.0))


# Stand im Fenster des Auftrags (seit der Gegenprüfung misst der Block die Drehung daraus)
STAND = [(t / 10, 4.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.5) for t in range(990, 1150)]


def test_bewerte_auftrag_abgelehnt_am_produkt():
    gut = rs.auftrag_block(_roh(), AUFTRAG_ABGELEHNT, [], [], [(100.2, _roh()['abgelehnt_text'])],
                           [], STAND, (5.6, 2.3, 0.0))
    k = rs.bewerte_auftrag(2, AUFTRAG_ABGELEHNT, gut)
    assert k == {'a2_abgelehnt_mit_grund': True, 'a2_nie_gelaufen': True,
                 'a2_kein_fahrbefehl_tor': True, 'a2_kein_weg': True, 'a2_keine_drehung': True}
    for falsch, kriterium in ((dict(gut, ablehnung='Es laeuft bereits eine Mission'),
                               'a2_abgelehnt_mit_grund'),
                              (dict(gut, ablehnung=None), 'a2_abgelehnt_mit_grund'),
                              (dict(gut, lief=True), 'a2_nie_gelaufen'),
                              (dict(gut, tor_nicht_null=1), 'a2_kein_fahrbefehl_tor'),
                              (dict(gut, weg_m=0.006), 'a2_kein_weg'),
                              (dict(gut, drehung_rad=0.05), 'a2_keine_drehung'),
                              (dict(gut, drehung_rad=None), 'a2_keine_drehung')):
        assert rs.bewerte_auftrag(2, AUFTRAG_ABGELEHNT, falsch)[kriterium] is False
    # Nicht erreicht: kein Block, nichts erfüllt
    assert not any(rs.bewerte_auftrag(3, AUFTRAG_ABGELEHNT, {}).values())


def test_bewerte_auftrag_gefahren():
    auftrag = {'raum': 'Labor', 'erwartet': {
        'mission': ['success'], 'kein_kontakt': True, 'ziel_xy_m': 0.3, 'ziel_gier_rad': 0.5,
        'meldung_beginnt': 'Raumziel', 'meldung': 'Raumziel erreicht.',
        'durch_tuer': [3.2, 3.25, 0.9, 1.7]}}
    block = {'endzustand': 'success', 'kontakt': False, 'ziel': {'xy_m': 0.1, 'gier_rad': 0.2},
             'meldung': 'Raumziel erreicht.', 'tuer_durchfahren': True}
    k = rs.bewerte_auftrag(3, auftrag, block)
    assert set(k) == {'a3_mission_success', 'a3_kein_kontakt', 'a3_ziel_erreicht_wahr',
                      'a3_meldung_am_ende', 'a3_meldung', 'a3_tuer_durchfahren'}
    assert all(k.values())
    k = rs.bewerte_auftrag(3, auftrag, dict(block, kontakt=True, endzustand='failed',
                                            ziel={'xy_m': 0.4, 'gier_rad': 0.2}))
    assert not k['a3_kein_kontakt'] and not k['a3_mission_success']
    assert not k['a3_ziel_erreicht_wahr']


def test_bewerte_mit_auftraegen_und_ereignissen(manifest):
    s = dict(rs.szenario_holen(manifest, 'gleicher_raum'),
             auftraege=[{}, AUFTRAG_ABGELEHNT],
             ereignisse=[_e('a')])
    basis = {'bereit': True, 'mission': {'endzustand': 'success'}, 'knoten_vor_abbau_beendet': [],
             'schutzknoten_fehlen': [], 'lebenszyklus_nach_fahrt': {'amcl': 'active'},
             'kontakt': False, 'min_abstand_koerper_fahrt_m': 0.5,
             'ziel': {'xy_m': 0.1, 'gier_rad': 0.1}}
    block2 = rs.auftrag_block(_roh(), AUFTRAG_ABGELEHNT, [], [],
                              [(100.2, _roh()['abgelehnt_text'])], [], STAND, (5.6, 2.3, 0.0))
    m = dict(basis, auftraege=[{'nummer': 1}, block2],
             ereignisplan=[{'id': 'a', 'ausgefuehrt': True}])
    bestanden, k, v = rs.bewerte(s, m)
    assert v['auftraege_gesendet'] is True and v['ereignisse_ausgefuehrt'] is True
    assert all(wert for name, wert in k.items() if name.startswith('a2_'))
    # Die übrigen Prüfungen sind die des ersten Auftrags, wie ohne „auftraege“
    _, k_ohne, v_ohne = rs.bewerte(rs.szenario_holen(manifest, 'gleicher_raum'), m)
    assert {n: w for n, w in k.items() if not n.startswith('a2_')} == k_ohne
    assert {n: w for n, w in v.items()
            if n not in ('auftraege_gesendet', 'ereignisse_ausgefuehrt')} == v_ohne
    assert bestanden == (all(k_ohne.values()) and all(v_ohne.values()))
    _, _, v = rs.bewerte(s, dict(m, ereignisplan=[{'id': 'a', 'ausgefuehrt': False}]))
    assert v['ereignisse_ausgefuehrt'] is False
    _, _, v = rs.bewerte(s, dict(m, ereignisplan=[]))
    assert v['ereignisse_ausgefuehrt'] is False
    _, _, v = rs.bewerte(s, dict(m, auftraege=[{'nummer': 1}, {'nicht_gesendet_frist': True}]))
    assert v['auftraege_gesendet'] is False
    bestanden, k, v = rs.bewerte(s, dict(m, auftraege=[{'nummer': 1}]))
    assert v['auftraege_gesendet'] is False and not k['a2_nie_gelaufen'] and not bestanden
    # Ohne auftraege/ereignisse im Szenario: keine neuen Prüfungen (aus bleibt wie heute)
    _, k, v = rs.bewerte(rs.szenario_holen(manifest, 'gleicher_raum'), m)
    assert not any(n.startswith('a2_') for n in k)
    assert 'auftraege_gesendet' not in v and 'ereignisse_ausgefuehrt' not in v


def test_ablehnungen_im_protokoll():
    start = 1000.0
    text = '\n'.join([
        '[mission_manager-12] [WARN] [1012.500000000] [mission_manager]: Auftrag abgelehnt: '
        'NOT-AUS aktiv',
        '[mission_manager-12] [INFO] [1013.000000000] [mission_manager]: Auftrag empfangen: {}',
        '[anderer-3] [WARN] [1014.000000000] [anderer]: Auftrag abgelehnt: fremd',
        'kaputte Zeile Auftrag abgelehnt: x'])
    assert rs.ablehnungen_im_protokoll(text, start) == [(12.5, 'NOT-AUS aktiv')]


def test_lage_zusammenfassung():
    verlauf = [(1.0, 0.02, 0.01, True, 'idle'), (1.2, None, None, True, 'idle'),
               (1.4, 0.4, 0.3, True, 'running')]
    z = rs.lage_zusammenfassung(verlauf)
    assert z == {'spalten': list(rs.LAGE_SPALTEN), 'proben': 3, 'ohne_amcl': 1, 'ab_s': 1.0,
                 'bis_s': 1.4, 'fehler_max_m': 0.4, 'fehler_max_rad': 0.3}
    assert rs.lage_zusammenfassung([])['fehler_max_m'] is None
    assert rs.LAGE_SPALTEN == ('t_s', 'fehler_m', 'fehler_rad', 'ready', 'mission')


def test_lauf_lehnt_unmoegliches_versetzen_vor_dem_start_ab(tmp_path):
    """Vorprüfung ohne ROS: Ein Versetzziel vor dem ersten Auftrag außerhalb jedes Raums
    ist Rückgabe 3, bevor ein Prozess startet (kein Stapel, keine Knoten)."""
    def aendern(m):
        s = _szenario(m, 'gleicher_raum')
        s['stoerungen'] = {'odometrie': {'stufe': 'getrennt_ideal'}}
        s['ereignisse'] = [{'id': 'v1', 'art': 'versetzen',
                            'nach': {'bereit_s': 2.0, 'steht': True},
                            'ort': {'stufe': 'getragen', 'richtung': 'laengs',
                                    'vorzeichen': 'minus', 'drehsinn': 'links'}}]
        # Seit der Nachbesserung Pflicht: der erste Auftrag wartet mindestens bereit_s
        s['auftraege'] = [{'warte_auf': 'zeit', 'pause_s': 2.0}]
    ausgabe = tmp_path / 'lauf'
    rueckgabe = rs.lauf('gleicher_raum', ausgabe, 250, _manifest_mit(tmp_path, aendern),
                        mit_vorpruefung=False)
    assert rueckgabe == 3
    ergebnis = json.loads((ausgabe / 'ergebnis.json').read_text(encoding='utf-8'))
    assert ergebnis['fehler'].startswith('Vorprüfung: Versetzen vor dem ersten Auftrag')
    assert ergebnis['versetzen_vorab'][0]['id'] == 'v1'
    assert not (ausgabe / 'befehle.jsonl').exists()            # kein Prozess gestartet


# ---------------------------------------------------------------------------
#  Knoten beenden (Entwurf 3.9, Commit S6): nachgestellte /proc-Daten, kein Signal echt
# ---------------------------------------------------------------------------

def _proc(tmp_path, prozesse):
    """Nachgestelltes /proc: {PID: (Elternprozess, [Argumente])}."""
    for pid, (eltern, argumente) in prozesse.items():
        ordner = tmp_path / str(pid)
        ordner.mkdir()
        (ordner / 'cmdline').write_bytes(b'\0'.join(a.encode() for a in argumente) + b'\0')
        (ordner / 'stat').write_text(f'{pid} (python3) S {eltern} {pid} {pid} 0 -1')
    (tmp_path / 'self').mkdir()
    return tmp_path


def _knoten_argv(name):
    return ['/usr/bin/python3', f'/opt/ws/lib/pkg/{name}', '--ros-args', '-r', f'__node:={name}',
            '--params-file', '/tmp/p.yaml']


START = 20


def _baum(tmp_path, extra=None):
    prozesse = {1: (0, ['python3.12', 'raumfahrt_sim.py']),
                START: (1, ['python3.12', '/opt/ros/jazzy/bin/ros2', 'launch', '-n', 'kern.py']),
                30: (START, _knoten_argv('cmd_vel_mission_gate')),
                31: (START, _knoten_argv('lifecycle_manager_amcl')),
                32: (START, _knoten_argv('amcl')),
                40: (1, _knoten_argv('localization_guard'))}       # nicht unter dem Start
    prozesse.update(extra or {})
    return _proc(tmp_path, prozesse)


def test_knoten_beenden_findet_genau_einen_prozess_und_sendet_ein_signal(tmp_path):
    proc = _baum(tmp_path)
    gesendet = []
    r = rst.knoten_beenden('amcl', START, im_namensraum=True, proc=proc,
                           senden=lambda pid, sig: gesendet.append((pid, sig)), eigene_pid=1)
    assert r == {'gesendet': True, 'knoten': 'amcl', 'pid': 32, 'signal': 'SIGKILL', 'grund': None}
    import signal as sig_modul
    assert gesendet == [(32, sig_modul.SIGKILL)]         # genau ein Signal, genau diese PID
    # __node:=amcl trifft nicht lifecycle_manager_amcl (ganzes Argument, kein Teiltext)
    assert rst.knoten_prozess_finden('amcl', START, proc, 1)[0] == 32


def test_knoten_beenden_sendet_nichts_bei_zweifel(tmp_path):
    gesendet = []

    def senden(pid, sig):
        gesendet.append(pid)
    # zwei Treffer
    proc = _baum(tmp_path, {33: (START, _knoten_argv('amcl')), 35: (START, ['sh']),
                            34: (35, _knoten_argv('safety_monitor'))})
    r = rst.knoten_beenden('amcl', START, im_namensraum=True, proc=proc, senden=senden, eigene_pid=1)
    assert not r['gesendet'] and '2 Prozesse' in r['grund']
    # nicht unter dem Start (Elternkette endet woanders)
    r = rst.knoten_beenden('localization_guard', START, im_namensraum=True, proc=proc,
                           senden=senden, eigene_pid=1)
    assert not r['gesendet'] and 'kein Prozess' in r['grund']
    # Enkel des Starts zählt (Elternkette über einen Zwischenprozess)
    assert rst.knoten_prozess_finden('safety_monitor', START, proc, 1)[0] == 34
    # nicht im eigenen PID-Namensraum, nicht erlaubt, nie der Start
    r = rst.knoten_beenden('cmd_vel_mission_gate', START, im_namensraum=False, proc=proc,
                           senden=senden, eigene_pid=1)
    assert not r['gesendet'] and 'PID-Namensraum' in r['grund']
    for name in ('launch', 'raumfahrt_sim_anlage', 'lifecycle_manager_amcl'):
        r = rst.knoten_beenden(name, START, im_namensraum=True, proc=proc, senden=senden,
                               eigene_pid=1)
        assert not r['gesendet'] and 'nicht erlaubt' in r['grund']
    assert gesendet == []


def test_knoten_beenden_trifft_den_start_nie(tmp_path):
    """Auch wenn der Start selbst __node:=… trüge, ist er ausgenommen (und sich selbst nie)."""
    proc = _proc(tmp_path, {1: (0, _knoten_argv('amcl')), START: (1, _knoten_argv('amcl')),
                            21: (START, ['bash'])})
    assert rst.knoten_prozess_finden('amcl', START, proc, eigene_pid=1)[0] is None


def test_knoten_beenden_erlaubt_sind_eigene_knoten_des_kerns():
    """Jeder erlaubte Knoten ist im Kern ein Node(name=…) mit eigenem Prozess (ast), kein
    Verwalter der Lebenszyklen; Anlage und Beobachter laufen im Prozess der Simulation."""
    baum = ast.parse(rs.KERN.read_text(encoding='utf-8'))
    namen = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Call) and getattr(knoten.func, 'id', None) == 'Node':
            for kw in knoten.keywords:
                if kw.arg == 'name' and isinstance(kw.value, ast.Constant):
                    namen.add(kw.value.value)
    assert set(rst.KNOTEN_BEENDEN_ERLAUBT) <= namen
    assert not any(n.startswith('lifecycle_manager') for n in rst.KNOTEN_BEENDEN_ERLAUBT)
    assert rs.ANLAGE_KNOTEN not in rst.KNOTEN_BEENDEN_ERLAUBT
    assert rs.BEOBACHTER_KNOTEN not in rst.KNOTEN_BEENDEN_ERLAUBT
    assert set(rs.SCHUTZKNOTEN) <= set(rst.KNOTEN_BEENDEN_ERLAUBT)
    assert rst.KNOTEN_ARGUMENT.format('amcl') == '__node:=amcl'


def test_knoten_beenden_im_plan_und_mit_schaltertabellen(monkeypatch):
    plan = rst.ereignisse_pruefen([
        _e('k', art='knoten_beenden', knoten='localization_guard',
           frist_aus=['cmd_vel_mission_gate', 'localization_timeout_s'],
           nach={'auftrag': 1, 'gefahren_m': 0.3}),
        _e('o', art='odom_pause', dauer_s=2.0, frist_aus=['cmd_vel_mission_gate',
                                                          'motion_base_tf_timeout_s'])])
    assert plan[0]['knoten'] == 'localization_guard'
    assert plan[0]['frist_aus'] == ['cmd_vel_mission_gate', 'localization_timeout_s']
    assert plan[1]['frist_aus'] == ['cmd_vel_mission_gate', 'motion_base_tf_timeout_s']
    # Knoten eines Pakets erst erlaubt, wenn es sie in SCHALTER_NACHWEIS einträgt
    with pytest.raises(ValueError, match='nicht erlaubt'):
        rst.ereignisse_pruefen([_e('k', art='knoten_beenden', knoten='pose_check')],
                               knoten_erlaubt=rs.knoten_beenden_erlaubt())
    monkeypatch.setitem(rs.SCHALTER_NACHWEIS, ('wiederfinden', 'pruefen'), {'knoten': ['pose_check']})
    assert 'pose_check' in rs.knoten_beenden_erlaubt()
    rst.ereignisse_pruefen([_e('k', art='knoten_beenden', knoten='pose_check')],
                           knoten_erlaubt=rs.knoten_beenden_erlaubt())


# ---------------------------------------------------------------------------
#  Drehung beim Versetzen über die Zeit des Tragens (Wiederfinden Commit 15)
# ---------------------------------------------------------------------------

def test_drehung_beim_tragen_verteilt_statt_sprung():
    """Mit drehrate_radps springt nur die Verschiebung; die Drehung folgt auf der Stelle
    mit dieser Rate, wahre Gier und Kreisel gemeinsam, Räder 0 m. Kein Schritt der
    Odometrie dreht mehr als Rate mal Schrittweite (vorher: die ganze Drehung in einem)."""
    welt = _welt(start=(10.0, 10.0, 0.0))
    _anhalten(welt)
    odo0, weg0 = welt.odometrie.lage.copy(), welt.travel
    sprung = welt.versetzen(relativ=(1.0, 0.0, 0.6), drehrate_radps=0.5)
    assert sprung['tragen_s'] == pytest.approx(1.2) and sprung['drehrate_radps'] == 0.5
    assert sprung['nach'][2] == pytest.approx(0.6, abs=1e-4)
    # Gleich nach dem Absetzen: Lage verschoben, Gier und Odometrie noch wie vorher
    assert welt.pose[:2] == pytest.approx([11.0, 10.0]) and welt.pose[2] == pytest.approx(0.0)
    assert welt.odometrie.lage == pytest.approx(odo0, abs=1e-12)
    assert not welt.antrieb_ruht() and welt.tragen is not None
    with pytest.raises(rs.NichtImStand):
        welt.versetzen(relativ=(0.2, 0.0, 0.0), drehrate_radps=0.5)
    schritte, gier_vorher = [], float(welt.odometrie.lage[2])
    for _ in range(150):
        welt.integrate((0.0, 0.0), 0.01)
        schritte.append(float(welt.odometrie.lage[2]) - gier_vorher)
        gier_vorher = float(welt.odometrie.lage[2])
        assert max(rst.odom_abweichung(welt)) <= rst.ODOM_GLEICH_WAHR_M
    assert max(abs(d) for d in schritte) <= 0.5 * 0.01 + 1e-9
    # nach etwa 1,2 s fertig gedreht
    assert sum(1 for d in schritte if abs(d) > 1e-12) == pytest.approx(120, abs=2)
    assert welt.pose[2] == pytest.approx(0.6) and welt.tragen is None and welt.antrieb_ruht()
    assert welt.odometrie.lage[:2] == pytest.approx(odo0[:2], abs=1e-12)
    assert welt.odometrie.lage[2] == pytest.approx(odo0[2] + 0.6)
    assert welt.travel == weg0
    # Bezug von odom_gleich_wahr: der Rahmen nimmt nur die Verschiebung heraus; danach
    # fährt die Welt weiter und die Odometrie bleibt gleich der fehlerfreien
    _kurvenfahrt(welt, dauer_s=5.0, beobachten=lambda w: None)
    m, rad = rst.odom_abweichung(welt)
    assert m <= rst.ODOM_GLEICH_WAHR_M and rad <= rst.ODOM_GLEICH_WAHR_RAD


@pytest.mark.parametrize('befehl', [(0.02, 0.0), (0.10, 0.0), (0.10, -0.2), (-0.05, 0.1)])
def test_drehung_beim_tragen_waehrend_die_raeder_fahren(befehl):
    """Lauf wf_pruefen_g2_sprung_2: Nach dem Absetzen fuhr Nav2 an, während die Hand noch
    drehte; die Welt rechnete den Weg des Schritts erst mit der Drehrate der Räder und
    drehte danach, die fehlerfreie Odometrie auf dem Bogen mit der ganzen Drehrate
    (1,8·10⁻⁶ m, odom_gleich_wahr falsch; bei 0,10 m/s bis 2,5·10⁻⁴ m). Seither liegt
    auch der Weg der Welt auf diesem Bogen: getrennt_ideal bleibt gleich der wahren Lage."""
    welt = _welt(start=(10.0, 10.0, 0.0))
    _anhalten(welt)
    welt.versetzen(relativ=(1.0, 0.0, 0.6), drehrate_radps=0.5)
    groesste, gedreht_beim_fahren = 0.0, 0
    for _ in range(150):
        vorher = welt.tragen is not None
        welt.integrate(befehl, 0.01)
        gedreht_beim_fahren += vorher and abs(float(welt.velocity[0])) > 1e-6
        groesste = max(groesste, max(rst.odom_abweichung(welt)))
    assert gedreht_beim_fahren > 50          # der Fall kommt vor: Räder fahren beim Tragen
    assert welt.tragen is None and welt.travel > 0.01
    assert groesste <= 1e-12 < rst.ODOM_GLEICH_WAHR_M


def test_bogen_weg_wie_der_schritt_der_odometrie():
    """bogen_weg rechnet wie Odometrie.schritt (fehlerfreier Kreisel), auch geradeaus."""
    for v, omega in ((0.1, 0.3), (0.1, 0.0), (-0.05, -0.7), (0.0, 0.5)):
        odo = rst.Odometrie()
        odo.lage[:] = 1.0, 2.0, 0.4
        odo.schritt(v, omega * 0.01, 0.01)
        assert rst.bogen_weg(1.0, 2.0, 0.4, v, omega, 0.01) == pytest.approx(
            tuple(odo.lage[:2]), abs=1e-15)


def test_drehung_beim_tragen_mit_massstab_und_ohne_rate_wie_vorher():
    """Der Kreisel sieht die verteilte Drehung mit seinem Maßstab (wie jede Drehung);
    ohne Rate und ohne Kreisel genau das Verhalten von vorher (Sprung)."""
    welt = _welt(start=(10.0, 10.0, 0.0), kreisel_skala=0.01)
    welt.versetzen(relativ=(0.0, 0.0, 1.0), drehrate_radps=0.5)
    for _ in range(300):
        welt.integrate((0.0, 0.0), 0.01)
    assert welt.odometrie.lage[2] == pytest.approx(1.01, abs=1e-9)
    assert rst.odom_abweichung(welt)[1] == pytest.approx(0.01, abs=1e-9)
    alt = _welt(start=(10.0, 10.0, 0.0))
    eintrag = alt.versetzen(relativ=(0.5, 0.0, 0.3))
    assert 'tragen_s' not in eintrag and alt.tragen is None
    assert alt.odometrie.lage[2] == pytest.approx(0.3) and alt.pose[2] == pytest.approx(0.3)
    ohne = _welt(start=(10.0, 10.0, 0.0), kreisel_skala=0.01)
    eintrag = ohne.versetzen(relativ=(0.5, 0.0, 0.3), kreisel_sieht_drehung=False,
                             drehrate_radps=0.5)
    assert 'tragen_s' not in eintrag and ohne.tragen is None      # unphysikalisch: Sprung
    assert ohne.odometrie.lage[2] == pytest.approx(0.0) and ohne.pose[2] == pytest.approx(0.3)
    # Ohne Drehung ist nichts zu verteilen
    nur = _welt(start=(10.0, 10.0, 0.0))
    assert 'tragen_s' not in nur.versetzen(relativ=(0.5, 0.0, 0.0), drehrate_radps=0.5)
    with pytest.raises(ValueError, match='drehrate'):
        _welt(start=(10.0, 10.0, 0.0)).versetzen(relativ=(0.0, 0.0, 0.3), drehrate_radps=0.0)


def test_drehung_beim_tragen_nur_wenn_das_gehaeuse_frei_dreht(manifest):
    """Das Gehäuse muss am Ziel in jedem Winkel der Drehung frei sein; sonst ist das
    Versetzen nicht möglich (wie ein belegtes Ziel), auch in der Vorprüfung."""
    welt = _laborwelt(manifest)
    x0, x1, y0, y1 = welt.raeume['Labor']
    # 0,27 m vor der Westwand, längs zur Wand (Gier ±90°) frei (halbe Breite 0,23 m); über
    # Gier 180° (Front 0,31 m zur Wand) stieße das Gehäuse an, über Gier 0 nicht
    ziel = (x0 + 0.27, (y0 + y1) / 2, -math.pi / 2)
    assert welt.versetzen_grund(ziel) is None
    assert welt.versetzen_grund((ziel[0], ziel[1], math.pi)) is not None
    assert welt.tragen_grund(ziel, math.pi) == 'Gehäuse berührt beim Drehen am Ziel ein Hindernis'
    assert welt.tragen_grund(ziel, -math.pi) is None
    assert welt.tragen_grund(ziel, 0.0) is None
    mitte = ((x0 + x1) / 2, (y0 + y1) / 2, 1.0)
    assert welt.tragen_grund(mitte, 1.0) is None
    # versetzen lehnt die verteilte Drehung dort ab, die Welt bleibt unverändert
    vorher = welt.pose.copy()
    welt.pose[:] = (ziel[0], ziel[1], math.pi / 2)
    with pytest.raises(ValueError, match='beim Drehen'):
        welt.versetzen(relativ=(0.0, 0.0, math.pi), drehrate_radps=0.5)
    assert welt.tragen is None and welt.versetzungen == []
    welt.pose[:] = vorher


def test_schritte_ohne_drehung_im_fenster_des_tragens():
    """Bewegung außerhalb der Fenster: die Drehung von Hand nach dem Absetzen zählt wie
    der Sprung selbst nicht (Fenster statt Zeitpunkt); außerhalb des Fensters wie vorher."""
    import raumfahrt_messgroessen as mg
    verlauf = [(i * 0.02, 1.0, 1.0, 0.01 * i, 0.0, 0.0, 0.0, 0.5) for i in range(100)]
    alle = sum(s[3] for s in mg._schritte(verlauf))
    assert alle == pytest.approx(0.99)
    ohne_punkt = sum(s[3] for s in mg._schritte(verlauf, [0.51]))
    assert ohne_punkt == pytest.approx(0.99 - 0.01)
    ohne_fenster = sum(s[3] for s in mg._schritte(verlauf, [(0.51, 0.99)]))
    assert ohne_fenster == pytest.approx(0.99 - 0.25, abs=1e-9)
    assert mg._sprung_fenster([2.0, (1.0, 1.5)]) == [(1.0, 1.5), (2.0, 2.0)]


def test_drehrate_des_tragens_aus_amcl_und_laser():
    """TRAGEN_DREHRATE_RADPS = update_min_a von AMCL mal laser_hz der Manifeste: je Scan
    höchstens einmal neu rechnen (Begründung, nicht gemessen)."""
    import yaml
    nav2 = yaml.safe_load((rs.REPO / 'src' / 'robot_navigation' / 'config'
                           / 'nav2_params_real.yaml').read_text(encoding='utf-8'))
    min_a = nav2['amcl']['ros__parameters']['update_min_a']
    for name in ('raumfahrt_szenarien.json', 'raumfahrt_grundrisse/g1_zimmerflucht.json',
                 'raumfahrt_grundrisse/g2_diele.json'):
        hz = json.loads((HIER / name).read_text(encoding='utf-8'))['sensor']['laser_hz']
        assert rst.TRAGEN_DREHRATE_RADPS == pytest.approx(min_a * hz), name


def test_versetzen_vorab_prueft_die_drehung_beim_tragen(manifest):
    welt = _laborwelt(manifest)
    plan = rst.ereignisse_pruefen([{
        'id': 'v', 'art': 'versetzen', 'nach': {'bereit_s': 1.0, 'steht': True},
        'ort': {'verschiebung_m': 0.5, 'richtung': 'quer', 'vorzeichen': 'plus',
                'drehung_grad': 20, 'drehsinn': 'links'}}], mit_odometrie=True)
    vorab = rs.versetzen_vorab(welt, plan)
    assert vorab[0]['grund'] is None
    gerufen = []
    welt.tragen_grund = lambda ziel, dgier: gerufen.append(dgier) or 'gesperrt'
    assert rs.versetzen_vorab(welt, plan)[0]['grund'] == 'gesperrt'
    assert gerufen and gerufen[0] == pytest.approx(math.radians(20), abs=1e-6)


# ---------------------------------------------------------------------------
#  Warten auf ein Urteil der Lageprüfung und Mensch als Sperre (Wiederfinden Commit 15)
# ---------------------------------------------------------------------------

def test_warten_auf_urteil_sendet_kurz_nach_der_probe():
    """warte_auf urteil: ab Beginn des Wartens bis zur ersten Probe mit dem Urteil, dann
    pause_s ab der Probe; kommt sie nicht binnen frist_s, wird trotzdem gesendet (direkt)
    und der Lauf vermerkt es (Vorbedingung urteil_vor_senden)."""
    proben = {'refuted': 103.3}

    def urteil_seit(urteil, ab):
        t = proben.get(urteil)
        return None if t is None or t - 100.0 <= ab else t - 100.0
    uhr = _Uhr()
    roh = {}
    senden = rst.warten_auf({'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'refuted',
                             'pause_s': 0.2, 'frist_s': 10.0}, roh, lambda: uhr.t - 100.0,
                            uhr.bereit, uhr.tick, uhr=uhr, schlafen=uhr.schlafen,
                            urteil_seit=urteil_seit)
    assert senden is True and roh['t_urteil_s'] == 3.3
    assert uhr.t - 100.0 == pytest.approx(3.5, abs=0.06) and 'frist_urteil_abgelaufen' not in roh
    uhr = _Uhr()
    roh = {}
    senden = rst.warten_auf({'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'supported',
                             'pause_s': 0.0, 'frist_s': 2.0}, roh, lambda: uhr.t - 100.0,
                            uhr.bereit, uhr.tick, uhr=uhr, schlafen=uhr.schlafen,
                            urteil_seit=urteil_seit)
    assert senden is True and roh['frist_urteil_abgelaufen'] and 't_urteil_s' not in roh
    assert uhr.t - 100.0 == pytest.approx(2.0, abs=0.06)
    # Eine Probe vor Beginn des Wartens zählt nicht
    uhr = _Uhr()
    uhr.t = 104.0
    roh = {}
    rst.warten_auf({'weg': 'direkt', 'warte_auf': 'urteil', 'urteil': 'refuted',
                    'pause_s': 0.0, 'frist_s': 1.0}, roh, lambda: uhr.t - 100.0, uhr.bereit,
                   uhr.tick, uhr=uhr, schlafen=uhr.schlafen, urteil_seit=urteil_seit)
    assert roh['frist_urteil_abgelaufen']


def test_auftrag_mit_warte_auf_urteil_streng():
    ziele = {'Labor': [1, 1, 0], 'Küche': [5, 2, 0]}

    def szen(**a):
        return {'raum': 'Labor', 'auftraege': [{}, dict({'raum': 'Küche', 'weg': 'direkt',
                                                         'warte_auf': 'urteil',
                                                         'urteil': 'refuted', 'pause_s': 0.2,
                                                         'frist_s': 30.0}, **a)]}
    plan = rst.auftraege_pruefen(szen(), ziele)
    assert plan[1]['urteil'] == 'refuted' and plan[1]['pause_s'] == 0.2
    assert 'urteil' not in plan[0]
    for anders, text in (({'urteil': 'gut'}, 'urteil'), ({'pause_s': 0.6}, 'höchstens'),
                         ({'frist_s': None}, 'frist_s'), ({'weg': 'werkzeug'}, 'nur mit weg'),
                         ({'warte_auf': 'zeit', 'pause_s': 1.0, 'frist_s': None},
                          'nur mit warte_auf urteil')):
        a = {k: v for k, v in anders.items() if v is not None}
        s = szen(**a)
        if anders.get('frist_s', 0) is None:
            del s['auftraege'][1]['frist_s']
        with pytest.raises(ValueError, match=text):
            rst.auftraege_pruefen(s, ziele)


def test_mensch_als_sperre_streng():
    plan = rst.ereignisse_pruefen([
        {'id': 'm', 'art': 'sperre', 'nach': {'auftrag': 1, 'gefahren_m': 0.3},
         'mensch': {'form': 'quert', 'abstand_m': 0.5, 'seite': 'links'}},
        {'id': 'g', 'art': 'sperre', 'nach': {'auftrag': 1, 'gefahren_m': 0.3},
         'mensch': {'form': 'geht_voraus', 'abstand_m': 0.7, 'dauer_s': 6.0}}])
    assert plan[0]['mensch'] == {'form': 'quert', 'abstand_m': 0.5, 'seite': 'links'}
    assert plan[1]['mensch']['dauer_s'] == 6.0 and 'rechteck' not in plan[1]
    for mensch, mehr, text in (
            ({'form': 'rennt', 'abstand_m': 0.5}, {}, 'form'),
            ({'form': 'quert', 'abstand_m': 0.1, 'seite': 'links'}, {}, 'abstand_m'),
            ({'form': 'quert', 'abstand_m': 0.5}, {}, 'seite'),
            ({'form': 'quert', 'abstand_m': 0.5, 'seite': 'links', 'dauer_s': 2}, {}, 'dauer_s'),
            ({'form': 'geht_voraus', 'abstand_m': 0.5}, {}, 'dauer_s'),
            ({'form': 'geht_voraus', 'abstand_m': 0.5, 'dauer_s': 2, 'seite': 'links'}, {},
             'seite nur'),
            ({'form': 'quert', 'abstand_m': 0.5, 'seite': 'links', 'x': 1}, {}, 'unbekannte'),
            ({'form': 'quert', 'abstand_m': 0.5, 'seite': 'links'}, {'rechteck': [0, 1, 0, 1]},
             'mensch statt rechteck'),
            ({'form': 'quert', 'abstand_m': 0.5, 'seite': 'links'}, {'entfernen_nach_s': 2.0},
             'mensch statt rechteck')):
        with pytest.raises(ValueError, match=text):
            rst.ereignisse_pruefen([dict({'id': 'm', 'art': 'sperre', 'nach': {'bereit_s': 0.0},
                                          'mensch': mensch}, **mehr)])
    # Ohne mensch weiter das Rechteck Pflicht (wie vorher)
    with pytest.raises(ValueError, match='rechteck'):
        rst.ereignisse_pruefen([{'id': 's', 'art': 'sperre', 'nach': {'bereit_s': 0.0}}])
    assert rst.GEHAEUSE_VORN_M == max(x for x, _ in rs.KOERPER)


def _kasten_frei(waende):
    def frei(k):
        x0, x1, y0, y1 = k
        return not any(x0 < b[1] and b[0] < x1 and y0 < b[3] and b[2] < y1 for b in waende)
    return frei


def test_mensch_quert_vor_amadeus_und_bleibt_auf_abstand():
    """quert: Bahn quer zur Gier abstand_m vor der Front, nur durch freien Raum (Wände
    begrenzen sie), von seite zur anderen Seite mit 1,0 m/s; nie näher als 0,30 m an das
    Gehäuse; danach weg."""
    frei = _kasten_frei([(0.0, 3.0, 0.8, 1.0)])            # Wand 0,8 m links von Amadeus
    pose = (0.0, 0.0, 0.0)

    def abstand(k):
        return max(0.0, k[0] - rst.GEHAEUSE_VORN_M)
    m = rst.Mensch('quert', 0.5, seite='links')
    assert m.beginnen(0.0, pose, frei, abstand) is None
    x0, x1, y0, y1 = m.kasten()
    assert x0 == pytest.approx(rst.GEHAEUSE_VORN_M + 0.5)  # zugewandte Seite 0,5 m vor der Front
    assert y1 <= 0.8 + 1e-9 and m.bahn[1][1] == pytest.approx(-1.0)  # rechts frei bis 1,0 m
    t = 0.0
    while True:
        t += 0.05
        k = m.schritt(t, pose, frei, abstand)
        if k is None:
            break
        assert frei(k) and abstand(k) >= rst.MENSCH_ABSTAND_HALT_M - 1e-9
    b = m.bericht()
    assert b['weg_m'] == pytest.approx(m.bahn[0][1] - m.bahn[1][1], abs=1e-6)
    assert t == pytest.approx(b['weg_m'] / rst.MENSCH_TEMPO_M_S, abs=0.1)
    # Zu nah oder kein Platz: nicht begonnen (Grund, im nächsten Takt wieder)
    eng = rst.Mensch('quert', 0.5, seite='rechts')
    assert eng.beginnen(0.0, pose, _kasten_frei([(0, 3, 0.3, 0.5), (0, 3, -0.5, -0.3)]),
                        abstand) == 'zu wenig Platz zum Queren'
    nah = rst.Mensch('quert', 0.3, seite='links', halt_m=0.4)
    assert nah.beginnen(0.0, pose, frei, abstand) == 'Beginn der Bahn zu nah an Amadeus'


def test_mensch_wartet_wenn_amadeus_naeher_kommt_und_geht_voraus():
    frei = _kasten_frei([])
    m = rst.Mensch('quert', 0.4, seite='links')
    assert m.beginnen(0.0, (0.0, 0.0, 0.0), frei, lambda k: k[0] - 0.31) is None
    # Amadeus steht jetzt 0,2 m weiter vorn: der Mensch bleibt stehen (wartet)
    vorher = m.kasten()
    assert m.schritt(0.5, (0.2, 0.0, 0.0), frei, lambda k: k[0] - 0.51) == vorher
    assert m.bericht()['warten_s'] == pytest.approx(0.5)
    g = rst.Mensch('geht_voraus', 0.6, dauer_s=2.0)
    assert g.beginnen(0.0, (1.0, 1.0, 0.0), frei, lambda k: 1.0) is None
    assert g.kasten()[0] == pytest.approx(1.0 + rst.GEHAEUSE_VORN_M + 0.6)
    # Amadeus fährt 0,3 m vor: der Mensch geht mit (höchstens 1,0 m/s)
    k = g.schritt(0.3, (1.3, 1.0, 0.0), frei, lambda k: 1.0)
    assert k[0] == pytest.approx(1.3 + rst.GEHAEUSE_VORN_M + 0.6)
    assert g.schritt(2.1, (1.3, 1.0, 0.0), frei, lambda k: 1.0) is None       # dauer_s um
    voll = rst.Mensch('geht_voraus', 0.6, dauer_s=2.0)
    assert voll.beginnen(0.0, (0.0, 0.0, 0.0), lambda k: False, lambda k: 1.0) == \
        'kein freier Platz voraus'


# ---------------------------------------------------------------------------
#  Gerade getragen über Sekunden (Simulation Commit 24, Entscheidung 3.15)
# ---------------------------------------------------------------------------
# Zwei Räume mit einer Tür 0,90 m in einer Wand 0,12 m (wie G2 West/Diele)
ZWEI = {'raeume': {'A': [0.0, 4.0, 0.0, 4.0], 'B': [4.12, 8.0, 0.0, 4.0]},
        'durchgaenge': [[4.0, 4.12, 1.5, 2.4]]}


def test_gerade_getragen_wandert_ohne_sprung_odometrie_null():
    """Mit gerade_tragen_s springt nichts: Die wahre Lage wandert mit gleichem Tempo auf dem
    Weg (Start, ueber, Ziel), die Gier bleibt; Radweg (travel) und Odometrie zählen nichts
    (Räder in der Luft, keine Drehung für den Kreisel); der Rahmen der fehlerfreien Odometrie
    nimmt die Verschiebung heraus. Während des Tragens steht Amadeus nicht (kein zweites
    Versetzen), danach wieder."""
    welt = _welt(start=(2.0, 1.0, 0.0), grundriss=ZWEI)
    _anhalten(welt)
    odo0, weg0 = welt.odometrie.lage.copy(), welt.travel
    sprung = welt.versetzen(ziel=(6.0, 1.0, 0.0), gerade_tragen_s=4.0,
                            ueber=[(2.0, 1.95), (6.0, 1.95)])
    weg_m = 0.95 + 4.0 + 0.95
    assert sprung['tragen_s'] == 4.0 and sprung['tragen_art'] == 'gerade'
    assert sprung['weg'] == [[2.0, 1.0], [2.0, 1.95], [6.0, 1.95], [6.0, 1.0]]
    assert sprung['weg_m'] == pytest.approx(weg_m) and sprung['tempo_m_s'] == pytest.approx(
        weg_m / 4.0)
    assert sprung['nach'] == [6.0, 1.0, 0.0] and sprung['drehung_rad'] == 0.0
    assert sprung['verschiebung_m'] == pytest.approx(4.0)
    assert 'drehrate_radps' not in sprung
    # gleich danach: nichts gesprungen, Amadeus steht nicht mehr
    assert welt.pose[:2] == pytest.approx([2.0, 1.0]) and not welt.antrieb_ruht()
    with pytest.raises(rs.NichtImStand):
        welt.versetzen(relativ=(0.1, 0.0, 0.0))
    lagen = []
    for _ in range(420):
        welt.integrate((0.0, 0.0), 0.01)
        lagen.append(welt.pose.copy())
        assert welt.pose[2] == pytest.approx(0.0)
        assert max(rst.odom_abweichung(welt)) <= rst.ODOM_GLEICH_WAHR_M
    # nach 2 s die Hälfte des Wegs: auf dem Stück durch die Tür, nicht am Ziel
    assert lagen[199][:2] == pytest.approx([2.0 + weg_m / 2 - 0.95, 1.95], abs=0.02)
    # je Schritt höchstens Tempo mal Schrittweite (kein Sprung)
    schritte = [math.hypot(*(b[:2] - a[:2])) for a, b in zip(lagen, lagen[1:])]
    assert max(schritte) <= weg_m / 4.0 * 0.01 + 1e-9
    assert welt.pose[:2] == pytest.approx([6.0, 1.0]) and welt.tragen_weg is None
    assert welt.antrieb_ruht()
    assert welt.odometrie.lage == pytest.approx(odo0, abs=1e-12)
    assert welt.travel == weg0 and welt.kontakt_schritte == 0
    # danach fährt die Welt weiter, die Odometrie bleibt gleich der fehlerfreien
    _kurvenfahrt(welt, dauer_s=3.0, beobachten=lambda w: None)
    assert max(rst.odom_abweichung(welt)) <= rst.ODOM_GLEICH_WAHR_M


def test_gerade_getragen_raeder_in_der_luft_zaehlen():
    """Fahren die Räder beim Tragen (ein Befehl kam an), bewegt das die wahre Lage nicht (Räder
    in der Luft); die Radgeber zählen ihre Drehung, also wandert die Odometrie: ein echter
    Fehler der Odometrie gegen die fehlerfreie."""
    welt = _welt(start=(2.0, 1.0, 0.0), grundriss=ZWEI)
    _anhalten(welt)
    welt.versetzen(ziel=(3.0, 1.0, 0.0), gerade_tragen_s=2.0)
    weg0 = welt.travel
    for _ in range(150):
        welt.integrate((0.1, 0.0), 0.01)
    assert welt.pose[:2] == pytest.approx([2.75, 1.0], abs=1e-6)
    assert welt.travel == weg0
    assert rst.odom_abweichung(welt)[0] > 0.05


def test_gerade_getragen_nur_ohne_drehung_auf_freiem_weg():
    welt = _welt(start=(2.0, 1.0, 0.0), grundriss=ZWEI)
    _anhalten(welt)
    with pytest.raises(ValueError, match='nur ohne Drehung'):
        welt.versetzen(ziel=(3.0, 1.0, 0.2), gerade_tragen_s=2.0)
    with pytest.raises(ValueError, match='Gehäuse berührt beim geraden Tragen'):
        welt.versetzen(ziel=(6.0, 1.0, 0.0), gerade_tragen_s=2.0)     # durch die Wand
    with pytest.raises(ValueError, match='Gehäuse berührt beim geraden Tragen'):
        welt.versetzen(ziel=(3.0, 1.0, 0.0), gerade_tragen_s=2.0, ueber=[(3.0, -1.0)])
    with pytest.raises(ValueError, match='Weg über 0 m'):
        welt.versetzen(ziel=(2.0, 1.0, 0.0), gerade_tragen_s=2.0)
    for falsch in (0.0, -1.0, True):
        with pytest.raises(ValueError, match='gerade_tragen_s > 0'):
            welt.versetzen(ziel=(3.0, 1.0, 0.0), gerade_tragen_s=falsch)
    assert welt.versetzungen == [] and welt.tragen_weg is None and welt.antrieb_ruht()
    # gerade_tragen_grund allein: frei durch die Tür, nicht durch die Wand
    assert welt.gerade_tragen_grund([(2.0, 1.95), (6.0, 1.95)], 0.0) is None
    assert welt.gerade_tragen_grund([(2.0, 1.0), (6.0, 1.0)], 0.0) is not None
    # ein Punkt außerhalb aller Räume und Türen (hinter der Außenwand)
    assert 'verlässt Räume und Türen' in welt.gerade_tragen_grund([(-1.0, 1.0), (-1.0, 2.0)],
                                                                  0.0)


def test_gerade_getragen_beruehrung_nimmt_den_schritt_zurueck():
    """Eine Sperre, die nach dem Absetzen auf den Weg kommt: Der Schritt wird mit dem Fortschritt
    des Tragens und dem Rahmen zurückgenommen (wie jede Berührung)."""
    welt = _welt(start=(2.0, 1.0, 0.0), grundriss=ZWEI)
    _anhalten(welt)
    welt.versetzen(ziel=(3.5, 1.0, 0.0), gerade_tragen_s=1.5)
    welt.sperre((2.9, 3.0, 0.5, 1.5))
    for _ in range(300):
        welt.integrate((0.0, 0.0), 0.01)
    assert welt.kontakt_schritte > 0 and welt.tragen_weg is not None
    assert welt.pose[0] < 2.9 - 0.31 + 0.02
    assert max(rst.odom_abweichung(welt)) <= rst.ODOM_GLEICH_WAHR_M


def test_gerade_getragen_im_ereignis_streng():
    def ev(**mehr):
        e = {'id': 'g', 'art': 'versetzen', 'nach': {'bereit_s': 0.5, 'steht': True},
             'ort': {'ziel': [3.0, 1.0, 0.0], 'sonderort': 'gerade getragen'},
             'gerade_getragen': {'dauer_s': 5.0, 'ueber': [[2.0, 1.95]]}}
        e.update(mehr)
        return e
    plan = rst.ereignisse_pruefen([ev()], mit_odometrie=True)
    assert plan[0]['gerade_getragen'] == {'dauer_s': 5.0, 'ueber': [[2.0, 1.95]]}
    matrix = rst.ereignisse_pruefen([ev(ort={'verschiebung_m': 1.0, 'richtung': 'laengs',
                                             'vorzeichen': 'plus'},
                                        gerade_getragen={'dauer_s': 2.0})], mit_odometrie=True)
    assert matrix[0]['gerade_getragen'] == {'dauer_s': 2.0, 'ueber': []}
    assert 'gerade_getragen' not in rst.ereignisse_pruefen(
        [{k: v for k, v in ev().items() if k != 'gerade_getragen'}], mit_odometrie=True)[0]
    for falsch, text in (
            ({'gerade_getragen': {'ueber': []}}, 'dauer_s'),
            ({'gerade_getragen': {'dauer_s': 0}}, 'dauer_s'),
            ({'gerade_getragen': {'dauer_s': 31.0}}, 'über 30'),
            ({'gerade_getragen': {'dauer_s': 2.0, 'ueber': [[1.0]]}}, r'ueber\[0\]'),
            ({'gerade_getragen': {'dauer_s': 2.0, 'ueber': 'tür'}}, 'Liste von Punkten'),
            ({'gerade_getragen': {'dauer_s': 2.0, 'weg': []}}, 'unbekannte Schlüssel'),
            ({'gerade_getragen': 5.0}, 'Wörterbuch'),
            ({'ort': {'verschiebung_m': 1.0, 'richtung': 'laengs', 'vorzeichen': 'plus',
                      'drehung_grad': 20, 'drehsinn': 'links'}}, 'ohne Drehung'),
            ({'ort': {'aus': 'lagenschau', 'klasse': 'eindeutig', 'nummer': 1}},
             "nicht 'lagenschau'"),
            ({'ort': {'stufe': 'getragen', 'richtung': 'laengs', 'vorzeichen': 'plus',
                      'drehsinn': 'links'}}, "nicht 'stufe'")):
        with pytest.raises(ValueError, match=text):
            rst.ereignisse_pruefen([ev(**falsch)], mit_odometrie=True)
    assert rst.GERADE_TRAGEN_MAX_S == 30.0
    assert rst.EREIGNIS_SCHLUESSEL['versetzen'] >= {'gerade_getragen'}


def test_versetzen_vorab_prueft_den_weg_beim_geraden_tragen(manifest):
    """Vor dem Start: der Weg des geraden Tragens frei, ohne Drehung."""
    m = rs.lade_manifest(HIER / 'raumfahrt_grundrisse' / 'g2_diele.json')
    s = dict(m['szenarien'][0], start=[3.03, 0.93, -1.5708],
             stoerungen={'odometrie': {'stufe': 'getrennt_ideal'}})
    welt = rs.welt_bauen(m, s['start'], s)

    def plan(ziel, ueber):
        return rst.ereignisse_pruefen([{
            'id': 'g', 'art': 'versetzen', 'nach': {'bereit_s': 0.5, 'steht': True},
            'ort': {'ziel': ziel, 'sonderort': 'gerade getragen'},
            'gerade_getragen': {'dauer_s': 5.0, 'ueber': ueber}}], mit_odometrie=True)
    durch_tueren = [[2.9, 0.83], [1.9, 0.83], [0.5, 1.3], [-0.5, 1.3]]
    assert rs.versetzen_vorab(welt, plan([-0.97, 0.43, -1.5708], durch_tueren))[0][
        'grund'] is None
    assert 'Gehäuse berührt' in rs.versetzen_vorab(
        welt, plan([-0.97, 0.43, -1.5708], []))[0]['grund']
    assert 'ohne Drehung' in rs.versetzen_vorab(
        welt, plan([-0.97, 0.43, 0.0], durch_tueren))[0]['grund']

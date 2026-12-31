"""Referenzen des heutigen Stands (Paket Wiederfinden, Commit 1).

Die Dateien unter test/referenz/ sind aus dem Stand vor der ersten
Codeaenderung des Pakets erzeugt (referenz_werkzeug.py). Diese Tests
bestehen am unveraenderten Code; spaeter belegen sie, dass mit
ausgeschalteten Schaltern Fahrtor, Lokalisierungswaechter und
Vollscan-Abgleich sich verhalten wie heute.

Echte Knoten nur lokal und in einer eigenen Testdomaene
(ROS_LOCALHOST_ONLY=1, ROS_DOMAIN_ID ungleich 0); sie werden nicht
gedreht (kein spin), es fliesst kein Verkehr.
"""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import referenz_werkzeug as R  # noqa: E402


def _faelle():
    return [
        (name, fall) for name, faelle in R.KNOTEN_FAELLE.items()
        for fall in faelle]


def test_referenzen_sind_vollstaendig_und_nicht_trivial():
    schnittstellen = R.referenz_lesen('knoten_schnittstellen.json')
    assert set(schnittstellen) == {f'{n}/{f}' for n, f in _faelle()}
    kodiert = R.referenz_lesen('tor_ausgang.json')
    ausgang = R.tor_ausgang_dekodiert(kodiert)
    anzahl = 1
    for _, values in R.TOR_ACHSEN:
        anzahl *= len(values)
    assert set(ausgang) == {
        f'{config}/{hwt}' for config, values in R.TOR_HWT.items()
        for hwt in values}
    assert all(len(codes) == anzahl for codes in ausgang.values())
    # Nicht alles gesperrt: Raumfahrt und Suche gehen in der Referenz durch,
    # mit HWT-Fehler oder HWT-Halt nie.
    assert any(code.endswith(':m') for code in ausgang['raumfahrt/aus'])
    assert any(code.endswith(':s') for code in ausgang['suche/aus'])
    assert not any(code.endswith(':m') for code in ausgang['raumfahrt/fehler'])
    assert not any(code.endswith(':m') for code in ausgang['raumfahrt/halt'])
    waechter = R.referenz_lesen('waechter_ablauf.json')
    assert any(schritt['status']['ready'] for schritt in waechter['schritte'])
    wechsel = [s for s in waechter['schritte'] if s['schritt'] == 'kartenwechsel']
    assert wechsel and wechsel[0]['ready_im_callback'] == [False]
    lokalisierer = R.referenz_lesen('lokalisierer_ablauf.json')
    assert any(
        schritt['startlage'] for schritt in lokalisierer['schritte'])


@pytest.mark.parametrize('name,fall', _faelle())
def test_schnittstelle_wie_heute(name, fall):
    soll = R.referenz_lesen('knoten_schnittstellen.json')[f'{name}/{fall}']
    with R.EchterKnoten(name, R.KNOTEN_FAELLE[name][fall]) as node:
        ist = R.knoten_schnittstelle(node)
    assert R.schnittstelle_vergleichen(
        ist, soll, R.NEUE_SCHALTER_AUS[name]) == []


def test_vergleich_der_schnittstelle_meldet_jede_abweichung():
    soll = R.referenz_lesen('knoten_schnittstellen.json')[
        'global_scan_localizer/vorgabe']
    ist = R.gerundet(soll)
    assert R.schnittstelle_vergleichen(ist, soll, {}) == []
    ist['parameter']['neu'] = {'typ': 'BOOL', 'wert': False, 'read_only': False}
    assert R.schnittstelle_vergleichen(ist, soll, {})
    assert R.schnittstelle_vergleichen(ist, soll, {'neu': False}) == []
    ist['parameter']['neu']['wert'] = True
    assert R.schnittstelle_vergleichen(ist, soll, {'neu': False})
    assert R.schnittstelle_vergleichen(soll, soll, {'neu': False})
    ist = R.gerundet(soll)
    ist['parameter']['minimum_score']['wert'] = 0.8
    assert R.schnittstelle_vergleichen(ist, soll, {})
    ist = R.gerundet(soll)
    ist['sender'].append({'thema': '/neu', 'typ': 'std_msgs/String'})
    assert R.schnittstelle_vergleichen(ist, soll, {})


def _verbindung(index):
    names = [name for name, _ in R.TOR_ACHSEN]
    for position, werte in enumerate(R.tor_verbindungen()):
        if position == index:
            return dict(zip(names, werte.values()))
    raise IndexError(index)


def test_tor_ausgang_ueber_festes_eingangsprodukt_wie_heute():
    soll = R.tor_ausgang_dekodiert(R.referenz_lesen('tor_ausgang.json'))
    ist = R.tor_ausgang(R.tor_vorlagen())
    assert set(ist) == set(soll)
    abweichungen = []
    for key in sorted(soll):
        for index, (heute, jetzt) in enumerate(zip(soll[key], ist[key])):
            if heute != jetzt:
                abweichungen.append((key, index, heute, jetzt))
    beispiele = [
        f'{key} {_verbindung(index)}: heute {heute}, jetzt {jetzt}'
        for key, index, heute, jetzt in abweichungen[:10]]
    assert not abweichungen, (
        f'{len(abweichungen)} Abweichungen, zum Beispiel:\n'
        + '\n'.join(beispiele))


def test_waechter_ablauf_wie_heute():
    soll = R.referenz_lesen('waechter_ablauf.json')
    ist = R.waechter_referenz()
    assert [s['schritt'] for s in ist['schritte']] == [
        s['schritt'] for s in soll['schritte']]
    for heute, jetzt in zip(soll['schritte'], ist['schritte']):
        assert jetzt == heute, heute['schritt']


def test_waechter_status_schluessel_wie_heute():
    soll = R.referenz_lesen('waechter_ablauf.json')['status_schluessel']
    assert R.waechter_referenz()['status_schluessel'] == soll


def test_lokalisierer_ablauf_wie_heute():
    soll = R.referenz_lesen('lokalisierer_ablauf.json')
    ist = R.lokalisierer_referenz()
    assert [s['schritt'] for s in ist['schritte']] == [
        s['schritt'] for s in soll['schritte']]
    for heute, jetzt in zip(soll['schritte'], ist['schritte']):
        assert jetzt == heute, heute['schritt']

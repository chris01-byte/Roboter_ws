"""Hinweis „Tür ohne Nummer“ (seit 29.11.2026, Schalter, Vorgabe aus).

KI-R0: Offene Türen, die der Laser nicht vermessen hatte, bekamen keine
Nummer; die KI konnte sie im Foto sehen, aber nicht nennen. Mit dem Schalter
nennt sie Foto und Seite; der Roboter fährt dort nie hin, die Vermessung
erklärt nur, was sie dort sah.
"""
import json

import pytest

from lotse.ablauf import befrage, bereite_vor, hinweis_erklaeren, hinweis_text
from lotse.antwort import MAX_OHNE_NUMMER, pruefe
from lotse.frage import ANTWORTMUSTER, ANTWORTMUSTER_OHNE_NUMMER, baue_frage
from lotse.kandidaten import Oeffnung


def oeffnung(nr, breite, entfernung, richtung):
    return Oeffnung(nr=nr, breite_m=breite, mitte=(entfernung, 0.0),
                    pfosten=((entfernung, -breite / 2), (entfernung, breite / 2)),
                    richtung_grad=richtung, entfernung_m=entfernung, tiefe_m=2.0,
                    befahrbar=breite >= 0.6, schluss='sprung')


def test_ohne_schalter_kein_feld_mit_schalter_frage_schema_und_muster():
    oe = [oeffnung(1, 0.78, 2.0, 10.0)]
    ohne = baue_frage(oe, 8, {1: [1]})
    mit = baue_frage(oe, 8, {1: [1]}, ohne_nummer=True)
    assert 'tuer_ohne_nummer' not in ohne.text
    assert 'tuer_ohne_nummer' not in ohne.schema['properties']
    assert ohne.text.endswith(ANTWORTMUSTER)
    assert mit.text.endswith(ANTWORTMUSTER_OHNE_NUMMER)
    assert '6. Siehst du in einem Foto eine offene Tür' in mit.text
    assert 'tuer_ohne_nummer' in mit.schema['required']
    bild = mit.schema['properties']['tuer_ohne_nummer']['items']['properties']['bild']
    assert bild['enum'] == list(range(1, 9))
    # Bis auf den einen Satz und das Muster ist die Frage gleich
    assert mit.text.replace(ANTWORTMUSTER_OHNE_NUMMER, ANTWORTMUSTER).replace(
        [z for z in mit.text.splitlines() if z.startswith('6. ')][0] + '\n', '') == ohne.text


def test_hinweise_werden_gelesen_und_aendern_die_wahl_nicht():
    text = json.dumps({
        'kandidaten': [{'nr': 1, 'art': 'tuer_offen', 'sicherheit': 0.9}],
        'begruendung': 'Tür', 'wahl': 1, 'raum': 'Flur', 'gefahren': [],
        'tuer_ohne_nummer': [{'bild': 3, 'seite': 'links'}, {'bild': 'B2', 'seite': 'Mitte'},
                             {'bild': 3, 'seite': 'links'}, {'bild': 9, 'seite': 'rechts'},
                             {'bild': 2, 'seite': 'oben'}, 'B4 rechts']})
    p = pruefe(text, [1], [1], anzahl_bilder=8, ohne_nummer=True)
    assert p.gueltig and p.wahl == 1
    assert p.ohne_nummer == [{'bild': 3, 'seite': 'links'}, {'bild': 2, 'seite': 'mitte'}]
    assert p.toleriert.count('ohne_nummer_unlesbar') == 3
    assert p.als_dict()['ohne_nummer'] == p.ohne_nummer
    ohne_feld = pruefe(json.dumps({'kandidaten': [], 'begruendung': '', 'wahl': None,
                                   'raum': '', 'gefahren': []}), [1], ohne_nummer=True)
    assert ohne_feld.gueltig and ohne_feld.ohne_nummer == [] and ohne_feld.toleriert == []
    # ohne den Schalter wird das Feld nicht gelesen, und als_dict bleibt wie bisher
    ohne_schalter = pruefe(text, [1], [1], anzahl_bilder=8)
    assert ohne_schalter.ohne_nummer is None and 'ohne_nummer' not in ohne_schalter.als_dict()
    assert ohne_schalter.toleriert == []


def test_seltsame_ziffern_bringen_die_pruefung_nicht_zum_absturz():
    """Gegenprüfung 29.11.2026: „³“ besteht isdigit(), int('³') scheitert."""
    text = json.dumps({'kandidaten': [{'nr': 1, 'art': 'tuer_offen', 'sicherheit': 0.9}],
                       'begruendung': '', 'wahl': 1, 'raum': '', 'gefahren': [],
                       'tuer_ohne_nummer': [{'bild': 'B³', 'seite': 'links'},
                                            {'bild': True, 'seite': 'links'},
                                            {'bild': 2.0, 'seite': None}, None, [1]]})
    p = pruefe(text, [1], [1], anzahl_bilder=8, ohne_nummer=True)
    assert p.gueltig and p.wahl == 1 and p.ohne_nummer == []
    assert not pruefe(json.dumps({'wahl': '³', 'kandidaten': []}), [1]).gueltig


def test_hoechstens_vier_hinweise():
    viele = [{'bild': b, 'seite': s} for b in (1, 2) for s in ('links', 'mitte', 'rechts')]
    p = pruefe(json.dumps({'kandidaten': [], 'begruendung': '', 'wahl': None, 'raum': '',
                           'gefahren': [], 'tuer_ohne_nummer': viele}), [], anzahl_bilder=8,
               ohne_nummer=True)
    assert len(p.ohne_nummer) == MAX_OHNE_NUMMER and 'ohne_nummer_zu_viele' in p.toleriert


@pytest.fixture
def vorbereitung_mit(beispielrunde):
    return bereite_vor(beispielrunde, ohne_nummer=True)


def test_erklaerung_nennt_bereich_und_was_die_vermessung_dort_sah(vorbereitung_mit):
    v = vorbereitung_mit
    # In der Beispielrunde: in welchem Foto steht welche Nummer?
    nr, bilder = next(iter(sorted(v.sichtbar.items())))
    h = hinweis_erklaeren(v, {'bild': bilder[0], 'seite': 'mitte'})
    assert h is not None and h['bis_grad'] > h['von_grad']
    assert h['bis_grad'] - h['von_grad'] == pytest.approx(
        v.kamera_winkel_grad[0] / 3.0 + 10.0, abs=0.2)
    for z in h['verworfen'] + h['ohne_luecke']:
        assert set(z) >= {'richtung_grad', 'entfernung_m', 'grund'}
    text = hinweis_text(h)
    assert text.startswith(f'Tür ohne Nummer laut KI: B{bilder[0]} mitte')
    assert 'bild_' not in text and 'scan' not in text
    assert -180.0 <= h['von_grad'] < 180.0
    for z in h['verworfen']:                # keine Doppelung einer angebotenen Nummer
        assert not any(abs(z['richtung_grad'] - o.richtung_grad) <= 2.0
                       and abs(z['breite_m'] - o.breite_m) <= 0.05 for o in v.oeffnungen)
    assert hinweis_erklaeren(v, {'bild': 99, 'seite': 'mitte'}) is None
    assert hinweis_erklaeren(v, {'bild': 1, 'seite': 'oben'}) is None


def test_befrage_haengt_die_erklaerung_an_und_faehrt_nichts(vorbereitung_mit, ki_attrappe):
    v = vorbereitung_mit
    ki_attrappe.antworten.append(json.dumps({
        'kandidaten': [{'nr': o.nr, 'art': 'unklar', 'sicherheit': 0.2} for o in v.oeffnungen],
        'begruendung': 'keine sichere Tür', 'wahl': None, 'raum': 'Flur', 'gefahren': [],
        'tuer_ohne_nummer': [{'bild': 2, 'seite': 'rechts'}]}))
    eintrag = befrage(v, 'pruefmodell', url=ki_attrappe.url)
    assert eintrag['pruefung']['gueltig'] and eintrag['pruefung']['wahl'] is None
    assert eintrag['nachmessen'] is None
    assert [(h['bild'], h['seite']) for h in eintrag['ohne_nummer']] == [(2, 'rechts')]
    schema = ki_attrappe.anfragen[0]['format']
    assert 'tuer_ohne_nummer' in schema['properties']


def test_ohne_schalter_kein_hinweis_im_schema(beispielrunde, ki_attrappe):
    v = bereite_vor(beispielrunde)
    ki_attrappe.antworten.append(json.dumps({
        'kandidaten': [], 'begruendung': '', 'wahl': None, 'raum': '', 'gefahren': []}))
    eintrag = befrage(v, 'pruefmodell', url=ki_attrappe.url)
    assert 'ohne_nummer' not in eintrag and 'ohne_nummer' not in eintrag['pruefung']
    assert 'tuer_ohne_nummer' not in ki_attrappe.anfragen[0]['format']['properties']


def test_trockenlauf_mit_schalter_zeigt_den_hinweis(beispielordner, tmp_path, ki_attrappe,
                                                    capsys):
    import trockenlauf
    ki_attrappe.antworten.append(json.dumps({
        'kandidaten': [], 'begruendung': '', 'wahl': None, 'raum': 'Flur', 'gefahren': [],
        'tuer_ohne_nummer': [{'bild': 1, 'seite': 'links'}]}))
    aus = tmp_path / 'aus'
    assert trockenlauf.main(['--runden', str(beispielordner), '--ausgabe', str(aus),
                             '--modell', 'pruefmodell', '--url', ki_attrappe.url,
                             '--tuer-ohne-nummer']) == 0
    text = capsys.readouterr().out
    assert 'Tür ohne Nummer laut KI: B1 links' in text
    ergebnis = json.loads((aus / 'ergebnis.json').read_text(encoding='utf-8'))
    assert ergebnis['einstellungen']['tuer_ohne_nummer'] is True
    antwort = ergebnis['runden'][0]['antworten'][0]
    assert antwort['pruefung']['wahl'] is None and len(antwort['ohne_nummer']) == 1


def test_auswertung_zaehlt_hinweise_gegen_die_angabe_des_menschen():
    from lotse.auswertung import bericht, werte_aus

    def runde(name, hinweis):
        return {'name': name, 'oeffnungen': [], 'sichtbar_in': {}, 'antworten': [{
            'modell': 'm', 'wiederholung': 0, 'fehler': None, 'dauer_s': 1.0, 'meta': {},
            'pruefung': {'gueltig': True, 'wahl': None, 'arten': {},
                         'ohne_nummer': [{'bild': 1, 'seite': 'mitte'}] if hinweis else []}}]}
    runden = [runde('a', True), runde('b', True), runde('c', False), runde('d', False),
              runde('e', True)]
    wahr = {'a': {'ausgaenge': [], 'ausgang_ohne_nummer': True},
            'b': {'ausgaenge': [], 'ausgang_ohne_nummer': False},
            'c': {'ausgaenge': [], 'ausgang_ohne_nummer': True},
            'd': {'ausgaenge': [], 'ausgang_ohne_nummer': False},
            'e': {'ausgaenge': []}}
    h = werte_aus(runden, wahr, ohne_nummer=True)['modelle']['m']['ohne_nummer']
    assert h == {'runden_mit_hinweis': 3, 'treffer': 1, 'falsch': 1, 'verpasst': 1,
                 'richtig_keiner': 1, 'ohne_angabe': 1}
    assert 'Hinweis „Tür ohne Nummer“ | in 3 Runden' in bericht(
        werte_aus(runden, wahr, ohne_nummer=True))
    # ohne den Schalter wird nichts gezählt und nichts berichtet
    assert werte_aus(runden, wahr)['modelle']['m']['ohne_nummer'] is None
    assert 'Tür ohne Nummer' not in bericht(werte_aus(runden, wahr))

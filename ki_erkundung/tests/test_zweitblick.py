"""Zweitblick (seit 30.11.2026, Schalter, Vorgabe aus).

Nach der ersten Frage, die unverändert bleibt, zwei eigene Fragen: Siehst du
offene Türen ohne Nummer? Nur in diesen Richtungen misst die Vermessung mit
``tuer_belegt`` nach; nur zu dort neu gefundenen Öffnungen fragt die dritte
Frage, was sie sind. Wahl, Nachmessen der Wahl und Wahl-Datei bleiben, wie sie
waren; neue Öffnungen sind nie wählbar.
"""
import json

import pytest

from lotse.ablauf import (befrage, bereite_vor, hinweis_erklaeren, nachmessen_im_bereich,
                          zweitblick, zweitblick_zeilen)
from lotse.antwort import pruefe_einordnung, pruefe_hinweise
from lotse.frage import baue_einordnungsfrage, baue_hinweisfrage
from lotse.kandidaten import Oeffnung
from lotse.wahl import wahl_aufschreiben

# In der Beispielwelt: Die Schranknische (0,56 m breit, dahinter belegt) liegt
# in B4 Mitte; dort findet nur das Nachmessen mit ``tuer_belegt`` eine Öffnung.
NISCHE = {'bild': 4, 'seite': 'mitte'}
LEER = {'bild': 1, 'seite': 'mitte'}


def erste_antwort(v, wahl=None):
    return json.dumps({
        'kandidaten': [{'nr': o.nr, 'art': 'tuer_offen' if o.nr == wahl else 'unklar',
                        'sicherheit': 0.8} for o in v.oeffnungen],
        'begruendung': 'erste Frage', 'wahl': wahl, 'raum': 'Zimmer', 'gefahren': []})


def hinweis_antwort(*hinweise):
    return json.dumps({'tuer_ohne_nummer': list(hinweise), 'begruendung': 'gesehen'})


@pytest.fixture
def vorbereitung(beispielrunde):
    return bereite_vor(beispielrunde)


def test_fragen_haben_eigene_schemata_ohne_wahl():
    h = baue_hinweisfrage(8)
    assert set(h.schema['required']) == {'tuer_ohne_nummer', 'begruendung'}
    assert h.schema['properties']['tuer_ohne_nummer']['items']['properties']['bild'][
        'enum'] == list(range(1, 9))
    assert h.angeboten == [] and h.waehlbar == [] and 'wahl' not in h.schema['properties']
    neu = [Oeffnung(nr=3, breite_m=0.7, mitte=(1.0, 0.0), pfosten=((1.0, -0.35), (1.0, 0.35)),
                    richtung_grad=0.0, entfernung_m=1.0, tiefe_m=0.3, befahrbar=False,
                    schluss='linie', belegt=True)]
    e = baue_einordnungsfrage(neu, 8, {3: [1, 2]})
    assert 'wahl' not in e.schema['properties'] and e.waehlbar == []
    assert '3 | 0,70 m | 1,0 m' in e.text and 'B1, B2' in e.text


def test_pruefungen_lesen_nachsichtig_und_waehlen_nie():
    p = pruefe_hinweise('```json\n' + hinweis_antwort({'bild': 'B4', 'seite': 'Mitte'},
                                                      {'bild': 12, 'seite': 'links'})
                        + '\n```', 8)
    assert p.gueltig and p.wahl is None and p.ohne_nummer == [NISCHE]
    assert not pruefe_hinweise('kein json', 8).gueltig
    e = pruefe_einordnung(json.dumps({'kandidaten': [
        {'nr': 3, 'art': 'nische', 'sicherheit': 0.7}, {'nr': 1, 'art': 'tuer_offen',
                                                        'sicherheit': 0.9}],
        'wahl': 3}), [3])
    assert e.wahl is None and e.arten == {3: 'nische'}


def test_nachmessen_nur_im_bereich_des_hinweises(vorbereitung):
    v = vorbereitung
    vorher = [o.als_dict() for o in v.oeffnungen]
    nichts = nachmessen_im_bereich(v, [hinweis_erklaeren(v, LEER)])
    assert nichts == ([], [], {})
    neu, fotos, sichtbar = nachmessen_im_bereich(v, [hinweis_erklaeren(v, NISCHE)])
    assert [o.nr for o in neu] == [max(o.nr for o in v.oeffnungen) + 1]
    assert neu[0].belegt and sichtbar[neu[0].nr] and len(fotos) == len(v.fotos)
    # die vorhandenen Öffnungen bleiben unberührt
    assert [o.als_dict() for o in v.oeffnungen] == vorher
    assert nachmessen_im_bereich(v, []) == ([], [], {})


def test_ohne_schalter_genau_eine_frage_und_eintrag_wie_bisher(vorbereitung, ki_attrappe):
    ki_attrappe.antworten.append(erste_antwort(vorbereitung, wahl=1))
    eintrag = befrage(vorbereitung, 'pruefmodell', url=ki_attrappe.url)
    assert len(ki_attrappe.anfragen) == 1 and 'zweitblick' not in eintrag


def test_mit_schalter_drei_fragen_erste_unveraendert_wahl_unberuehrt(vorbereitung, ki_attrappe):
    v = vorbereitung
    ki_attrappe.antworten.append(erste_antwort(v, wahl=1))
    ohne = befrage(v, 'pruefmodell', url=ki_attrappe.url)
    erste_ohne = ki_attrappe.anfragen[0]

    ki_attrappe.antworten.extend([
        erste_antwort(v, wahl=1), hinweis_antwort(NISCHE),
        json.dumps({'kandidaten': [{'nr': 3, 'art': 'nische', 'sicherheit': 0.6}],
                    'begruendung': 'Nische'})])
    mit = befrage(v, 'pruefmodell', url=ki_attrappe.url, mit_zweitblick=True)
    assert len(ki_attrappe.anfragen) == 4
    erste_mit, zweite, dritte = ki_attrappe.anfragen[1:]
    # erste Frage Zeichen für Zeichen gleich, samt Bildern und Schema
    assert erste_mit == erste_ohne
    assert 'tuer_ohne_nummer' in zweite['format']['properties']
    assert 'kandidaten' in dritte['format']['properties']
    # Wahl, Prüfung und Nachmessen wie ohne Schalter
    for schluessel in ('pruefung', 'nachmessen'):
        assert mit[schluessel] == ohne[schluessel]
    z = mit['zweitblick']
    assert [(h['bild'], h['seite']) for h in z['hinweise']] == [(4, 'mitte')]
    assert [o['nr'] for o in z['neu']] == [3] and z['neu'][0]['belegt'] is True
    assert z['einordnung']['arten'] == {'3': 'nische'}
    # die Wahl-Datei kennt nur die erste Antwort und die alten Nummern
    daten_ohne = wahl_aufschreiben(v, ohne, (0.0, 0.0, 0.0), jetzt_s=1.0)
    daten_mit = wahl_aufschreiben(v, mit, (0.0, 0.0, 0.0), jetzt_s=1.0)
    assert json.dumps(daten_mit, sort_keys=True) == json.dumps(daten_ohne, sort_keys=True)
    zeilen = zweitblick_zeilen(z)
    assert any('neu vermessen Nr. 3' in s and '(belegt)' in s and 'laut KI: nische' in s
               and 'keine Fahrt' in s for s in zeilen)
    assert not any('bild_' in s or 'scan' in s for s in zeilen)


def test_kein_hinweis_oder_nichts_neues_keine_dritte_frage(vorbereitung, ki_attrappe):
    v = vorbereitung
    ki_attrappe.antworten.append(hinweis_antwort())
    z = zweitblick(v, 'pruefmodell', url=ki_attrappe.url)
    assert len(ki_attrappe.anfragen) == 1 and z['neu'] == [] and 'einordnung' not in z
    assert zweitblick_zeilen(z) == ['Zweitblick: Die KI sieht keine offene Tür ohne Nummer.']
    ki_attrappe.antworten.append(hinweis_antwort(LEER))
    z = zweitblick(v, 'pruefmodell', url=ki_attrappe.url)
    assert len(ki_attrappe.anfragen) == 2 and z['neu'] == []
    assert zweitblick_zeilen(z)[-1].startswith('Zweitblick: Im Bereich der Hinweise')


def test_trockenlauf_mit_zweitblick(beispielordner, tmp_path, ki_attrappe, capsys):
    import trockenlauf
    ki_attrappe.antworten.extend([
        json.dumps({'kandidaten': [], 'begruendung': '', 'wahl': None, 'raum': '',
                    'gefahren': []}),
        hinweis_antwort(NISCHE), '{"kandidaten": [], "begruendung": ""}'])
    aus = tmp_path / 'aus'
    assert trockenlauf.main(['--runden', str(beispielordner), '--ausgabe', str(aus),
                             '--modell', 'pruefmodell', '--url', ki_attrappe.url,
                             '--zweitblick']) == 0
    text = capsys.readouterr().out
    assert 'Zweitblick: neu vermessen Nr. 3' in text and 'laut KI: unklar' in text
    ergebnis = json.loads((aus / 'ergebnis.json').read_text(encoding='utf-8'))
    assert ergebnis['einstellungen']['zweitblick'] is True
    assert ergebnis['runden'][0]['antworten'][0]['zweitblick']['neu'][0]['nr'] == 3


def test_gegenpruefung_unlesbar_fehler_der_ersten_frage_und_mosaik(vorbereitung, ki_attrappe):
    """Gegenprüfung 30.11.2026."""
    v = vorbereitung
    # unlesbare Hinweisantwort heißt nicht „keine Tür“
    ki_attrappe.antworten.append('kein json')
    z = zweitblick(v, 'pruefmodell', url=ki_attrappe.url)
    assert zweitblick_zeilen(z) == ['Zweitblick: Antwort auf die Hinweisfrage unlesbar '
                                    '(kein_json).']
    # nach einem Fehler der ersten Frage kein Zweitblick
    eintrag = befrage(v, 'pruefmodell', url='http://127.0.0.1:9', zeitgrenze_s=1.0,
                      mit_zweitblick=True)
    assert eintrag['fehler'] and 'zweitblick' not in eintrag
    # als ein Blatt gefragt: der Zweitblick zeigt trotzdem einzelne Fotos und Skizze
    n = len(ki_attrappe.anfragen)
    ki_attrappe.antworten.extend([erste_antwort(v), hinweis_antwort()])
    befrage(v, 'pruefmodell', url=ki_attrappe.url, mosaik=True, mit_zweitblick=True)
    erste, zweite = ki_attrappe.anfragen[n:]
    assert len(erste['messages'][-1]['images']) == 1
    assert len(zweite['messages'][-1]['images']) == len(v.fotos) + 1
    assert v == v                       # Vergleich stürzt nicht an den Profil-Arrays ab


def test_nachmessen_ohne_hoechstzahl(vorbereitung, monkeypatch):
    """Gegenprüfung 30.11.2026: Mit der Höchstzahl 8 verdrängten Öffnungen anderswo
    im Raum die flache, belegte Lücke im Bereich des Hinweises."""
    import lotse.ablauf as ablauf
    gesehen = {}
    echt = ablauf.oeffnungen

    def aufzeichnen(*a, **kw):
        gesehen.update(kw)
        return echt(*a, **kw)
    monkeypatch.setattr(ablauf, 'oeffnungen', aufzeichnen)
    neu, _, _ = nachmessen_im_bereich(vorbereitung, [hinweis_erklaeren(vorbereitung, NISCHE)])
    assert gesehen['tuer_belegt'] is True and gesehen['max_anzahl'] > 100 and neu


def test_nachrechnen_ohne_ki(beispielordner, capsys):
    import zweitblick_nachrechnen
    rc = zweitblick_nachrechnen.main(['--runden', str(beispielordner),
                                      '--hinweis', 'beispiel_zimmer:4:mitte',
                                      '--hinweis', 'beispiel:1:mitte',
                                      '--hinweis', 'gibt_es_nicht:1:links'])
    text = capsys.readouterr().out
    assert rc == 1                                  # eine Runde fehlt
    assert 'Nachgemessen neu Nr. 3: 0,56 m breit' in text and '(belegt)' in text
    assert 'Nachgemessen: nichts Neues im Bereich.' in text
    assert 'Runde nicht gefunden' in text
    assert 'bild_' not in text and 'scan' not in text
    with pytest.raises(SystemExit):
        zweitblick_nachrechnen.main(['--runden', str(beispielordner), '--hinweis', 'x:1:oben'])

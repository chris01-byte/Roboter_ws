"""Tests für raumfahrt_nachbewerten.py: gespeicherte Läufe neu bewerten, ohne ROS."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

HIER = Path(__file__).parent
sys.path.insert(0, str(HIER))

import raumfahrt_nachbewerten as nb  # noqa: E402
import raumfahrt_sim as rs  # noqa: E402


def _probe(t, urteil, scan=None):
    return [t, None, urteil, None, None, scan] + [None] * 13


def _waechter(t, ready=True, art='confirmed', urteil='confirmed'):
    return [t, ready, 'localized', 'none', None, art, urteil, False, None, '', 'e1', None,
            0, 0]


def _lauf(tmp_path, proben, szenario=None, manifest_pfad=None):
    """Kleiner, erfundener Laufordner: Mission ab 5,0 s, ready ab 2,0 s, Stand ohne Fahrt."""
    ordner = tmp_path / 'lauf_x'
    ordner.mkdir()
    manifest = rs.lade_manifest(rs.MANIFEST)
    s = szenario or dict(rs.szenario_holen(manifest, 'gleicher_raum'),
                         schalter={'wiederfinden': 'pruefen'},
                         erwartet={'annahme_nur_bestaetigt': True})
    ergebnis = {
        'szenario': s, 'bestanden': True, 'beginn_wand': 1000.0, 't_bereit_s': 3.0,
        'ablauf_s': [3.0, 10.0], 'ereignisplan': [],
        'lokalisierung_verlauf': [[0.0, False], [2.0, True]],
        'missionsverlauf': [[5.0, 'running', 'fahre_zum_raum', 'x'],
                            [9.0, 'success', 'angekommen', 'Raumziel erreicht.']],
        'lage_messgroessen': {}, 'lagepruefung': {'verlauf': proben},
        'standort': {'waechter': {'verlauf': [_waechter(2.0)]},
                     'mission_manager': {'verlauf': []}},
        'auftraege': [{'nummer': 1, 't_gesendet_s': 4.9, 't_beobachtet_bis_s': 9.5}],
        'kriterien': {'annahme_nur_bestaetigt': True}, 'vorbedingungen': {},
        'stand': {'manifest_pfad': None if manifest_pfad is None else str(manifest_pfad),
                  'git': {'head': 'abc'}}}
    werte = [[t / 10, 1.0, 1.0, 0.0, 0.0, 0.2 if 60 <= t < 70 else 0.0, 0.0, 0.5]
             for t in range(0, 101)]
    (ordner / 'ergebnis.json').write_text(json.dumps(ergebnis), encoding='utf-8')
    (ordner / 'verlauf.json').write_text(json.dumps(
        {'werte': werte, 'befehle': {}, 'lage_verlauf': {'werte': []}}), encoding='utf-8')
    return ordner


def test_nachbewerten_rechnet_die_annahme_an_den_proben(tmp_path):
    """Der Lauf schrieb annahme_nur_bestaetigt erfüllt (Wächterstatus); an den Proben war
    die jüngste vor dem Beginn refuted: die Nachbewertung findet das, ohne neuen Lauf."""
    ordner = _lauf(tmp_path, [_probe(4.0, 'confirmed'), _probe(4.5, 'confirmed'),
                              _probe(4.95, 'refuted')])
    neu = nb.nachbewerten(ordner)
    assert neu['kriterien']['annahme_nur_bestaetigt'] is False
    assert neu['nachbewertung']['kriterien_geaendert']['annahme_nur_bestaetigt'] == [True,
                                                                                      False]
    assert neu['nachbewertung']['szenario_aus'] == 'gespeichert'
    assert neu['nachbewertung']['lauf_stand'] == 'abc'
    assert neu['auftraege'][0]['drehung_rad'] == pytest.approx(0.2, abs=1e-6)
    assert neu['standort']['auswertung']['annahme']['annahmen'][0]['proben'][-1][1] == 'refuted'
    # der Laufordner bleibt unverändert
    alt = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    assert alt['kriterien'] == {'annahme_nur_bestaetigt': True} and 'nachbewertung' not in alt
    (tmp_path / 'b').mkdir()
    gut = _lauf(tmp_path / 'b', [_probe(4.0, 'confirmed'), _probe(4.5, 'confirmed')])
    assert nb.nachbewerten(gut)['kriterien']['annahme_nur_bestaetigt'] is True


def test_szenario_aus_dem_manifest_nur_bei_gleichen_festen_teilen(tmp_path):
    manifest = rs.lade_manifest(rs.MANIFEST)
    heute = rs.szenario_holen(manifest, 'gleicher_raum')
    ergebnis = {'szenario': dict(heute), 'stand': {'manifest_pfad': str(rs.MANIFEST)}}
    s, quelle, anders = nb.szenario_fuer(ergebnis)
    assert quelle == 'manifest' and anders == [] and s == heute
    # anderer Start im Lauf: gespeichertes Szenario, Teil genannt
    ergebnis['szenario'] = dict(heute, start=[0.0, 0.0, 0.0])
    s, quelle, anders = nb.szenario_fuer(ergebnis)
    assert quelle == 'gespeichert' and anders == ['start'] and s['start'] == [0.0, 0.0, 0.0]
    # Erwartungen dürfen sich unterscheiden (die heutigen gelten)
    ergebnis['szenario'] = dict(heute, erwartet={'kein_kontakt': True})
    s, quelle, _ = nb.szenario_fuer(ergebnis)
    assert quelle == 'manifest' and s['erwartet'] == heute['erwartet']
    assert nb.szenario_fuer({'szenario': heute, 'stand': {}})[1] == 'gespeichert'
    # Erwartungen eines Auftrags gehören zur Bewertung: gleiche Aufträge sonst -> Manifest
    auftraege = [{}, {'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': 5.0,
                      'erwartet': {'abgelehnt_beginnt': 'Raumfahrt gesperrt: '}}]
    assert nb._fest({'auftraege': auftraege}, 'auftraege')[1] == {
        'raum': 'Küche', 'weg': 'direkt', 'warte_auf': 'zeit', 'pause_s': 5.0}
    assert nb._fest({'auftraege': auftraege}, 'auftraege') == nb._fest(
        {'auftraege': [{}, dict(auftraege[1], erwartet={'abgelehnt_beginnt': 'x'})]},
        'auftraege')


def test_aufruf_schreibt_nur_in_die_ausgabe(tmp_path, capsys):
    ordner = _lauf(tmp_path, [_probe(4.0, 'confirmed'), _probe(4.5, 'confirmed')])
    ziel = tmp_path / 'aus'
    assert nb.main(['--ausgabe', str(ziel), str(ordner)]) == 0
    kurz = json.loads((ziel / 'lauf_x.json').read_text(encoding='utf-8'))
    assert kurz['szenario'] == 'gleicher_raum' and 'verlauf' not in kurz['lagepruefung']
    assert set(kurz) >= set(nb.NEU_GERECHNET)
    zeile = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert zeile['ordner'] == 'lauf_x' and zeile['bestanden'] is not None
    assert nb.main(['--ausgabe', str(ordner), str(ordner)]) == 2       # nie in den Laufordner
    assert nb.main(['--ausgabe', str(ziel), str(tmp_path / 'fehlt')]) == 2


def _abzug_lauf(tmp_path, bt, sha=None):
    """Laufordner mit produkt_abzug.json und dem Bericht des Laufs (verglichen, gescheitert an
    einem Pfad), Referenz daneben -> (Ordner, Referenzpfad)."""
    ordner = _lauf(tmp_path, [_probe(4.0, 'confirmed'), _probe(4.5, 'confirmed')],
                   szenario=dict(rs.szenario_holen(rs.lade_manifest(rs.MANIFEST),
                                                   'gleicher_raum'), schalter={}))
    ref_bt = '/ws/k6ws/install/mission_manager/share/mission_manager/bt.xml'
    abzug = {'format': 1, 'knoten': ['/bt_navigator'],
             'parameter': {'/bt_navigator': {'default_nav_to_pose_bt_xml': bt}},
             'themen': {}, 'baeume': {'/bt_navigator.default_nav_to_pose_bt_xml': 'sha'}}
    referenz = dict(abzug, parameter={'/bt_navigator': {'default_nav_to_pose_bt_xml': ref_bt}},
                    stand={'head': 'ref'})
    ref_pfad = tmp_path / 'referenz.json'
    ref_pfad.write_text(json.dumps(referenz), encoding='utf-8')
    datei = ordner / 'produkt_abzug.json'
    datei.write_text(json.dumps(abzug), encoding='utf-8')
    e = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    e['produkt_abzug'] = {'datei': datei.name,
                          'sha256': sha or hashlib.sha256(datei.read_bytes()).hexdigest(),
                          'referenz': str(ref_pfad), 'ausgenommen': [], 'neu_auf_vorgabe': [],
                          'abweichungen': [f'/bt_navigator.default_nav_to_pose_bt_xml: x'],
                          'abweichungen_zahl': 1, 'wie_referenz': False}
    e['vorbedingungen'] = {'produkt_wie_abzug': False}
    (ordner / 'ergebnis.json').write_text(json.dumps(e), encoding='utf-8')
    return ordner, ref_pfad


def test_abzug_mit_dem_heutigen_vergleich_nachgerechnet(tmp_path, monkeypatch):
    """Seit der Gegenprüfung von bewegung_scharf: Ein Lauf aus der Überlagerung scheiterte an
    produkt_wie_abzug nur am Installationsort; die Nachbewertung rechnet den Vergleich aus dem
    gespeicherten Abzug neu (Prüfsumme des Laufs), sonst bleibt der Bericht des Laufs."""
    ueber = '/ws/k6ws_x/install/mission_manager/share/mission_manager/bt.xml'
    ordner, ref_pfad = _abzug_lauf(tmp_path, ueber)
    alt = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    neu, vermerk = nb.abzug_nachrechnen(ordner, alt, ref_pfad)
    assert vermerk == 'nachgerechnet'
    assert neu['wie_referenz'] is True and neu['abweichungen'] == [] and neu['sha256'] == (
        alt['produkt_abzug']['sha256'])
    assert neu['referenz_stand'] == {'head': 'ref'}
    # durch die Nachbewertung: Vorbedingung neu, Vermerk mit vorher und nachher
    monkeypatch.setattr(rs, 'ABZUG_REFERENZ', ref_pfad)
    ganz = nb.nachbewerten(ordner)
    assert ganz['produkt_abzug']['wie_referenz'] is True
    assert ganz['vorbedingungen']['produkt_wie_abzug'] is True
    assert ganz['nachbewertung']['vorbedingungen_geaendert']['produkt_wie_abzug'] == [False, True]
    assert ganz['nachbewertung']['abzug'] == {
        'vermerk': 'nachgerechnet', 'vorher': {'wie_referenz': False, 'abweichungen_zahl': 1},
        'nachher': {'wie_referenz': True, 'abweichungen_zahl': 0}}
    # ein anderer Inhalt bleibt ein Unterschied
    (tmp_path / 'b').mkdir()
    anders, ref_b = _abzug_lauf(tmp_path / 'b', ueber.replace('bt.xml', 'bt2.xml'))
    neu, _ = nb.abzug_nachrechnen(anders, json.loads(
        (anders / 'ergebnis.json').read_text(encoding='utf-8')), ref_b)
    assert neu['wie_referenz'] is False and neu['abweichungen_zahl'] == 1


def test_abzug_bleibt_ohne_vergleich_im_lauf_oder_bei_anderer_pruefsumme(tmp_path):
    ueber = '/ws/k6ws_x/install/mission_manager/share/mission_manager/bt.xml'
    ordner, ref_pfad = _abzug_lauf(tmp_path, ueber, sha='0' * 64)
    alt = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
    neu, vermerk = nb.abzug_nachrechnen(ordner, alt, ref_pfad)
    assert neu is None and 'andere Prüfsumme' in vermerk
    (ordner / 'produkt_abzug.json').unlink()
    assert nb.abzug_nachrechnen(ordner, alt, ref_pfad)[1].endswith('fehlt: Vergleich des Laufs '
                                                                    'bleibt')
    # Lauf mit Schalter: kein Vergleich im Lauf, nichts nachzurechnen
    ohne = dict(alt, produkt_abzug={'datei': 'produkt_abzug.json', 'sha256': 'x'})
    assert nb.abzug_nachrechnen(ordner, ohne, ref_pfad) == (None, None)
    assert nb.abzug_nachrechnen(ordner, {'produkt_abzug': None}, ref_pfad) == (None, None)
    ganz = nb.nachbewerten(ordner)
    assert ganz['produkt_abzug'] == alt['produkt_abzug']
    assert 'fehlt' in ganz['nachbewertung']['abzug']['vermerk']

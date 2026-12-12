"""Tests von raumfahrt_grundlinie.py (ohne ROS): Grundlinie ablegen und vergleichen.

Aufruf: python3.12 -m pytest tools/simulation/test_raumfahrt_grundlinie.py -q
Die Läufe sind nachgestellt (ergebnis.json wie raumfahrt_sim.lauf sie schreibt).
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


def _stand(head='a' * 40, **anders):
    stand = {'sha256_raumfahrt_sim': 's', 'sha256_szenarien': 'm', 'manifest_pfad': '/x',
             'git': {'head': head, 'status_porcelain': [], 'aenderungen_sha256': 'g'},
             'install': {'wie_src': True}, 'module': {'wie_src': True}, 'zeit': 'jetzt'}
    stand.update(anders)
    return stand


def _lauf(ordner: Path, szenario='gleicher_raum', strecke=1.8, dauer=30.0, kontakt=False,
          bestanden=True, kriterien=None, stand=None, fehler=None, wie=None):
    ordner.mkdir(parents=True)
    e = {'szenario': {'id': szenario, **({'grundlinie_wie': wie} if wie else {})},
         'bestanden': bestanden,
         'kriterien': kriterien if kriterien is not None else {'mission_success': bestanden,
                                                                 'kein_kontakt': not kontakt},
         'vorbedingungen': {'stapel_bereit': True},
         'mission': {'endzustand': 'success' if bestanden else 'failed', 'meldung': 'ok',
                     'dauer_s': dauer},
         'strecke_m': strecke, 'kontakt': kontakt, 'antrieb': {'anfahr_ms': 100},
         'uebrig_im_namensraum': [f'{ordner.name} [S] python3'],
         'stand': stand or _stand()}
    if fehler:
        e['fehler'] = fehler
    (ordner / 'ergebnis.json').write_text(json.dumps(e), encoding='utf-8')
    return ordner


def _grundlinie(tmp_path):
    for n, (strecke, dauer) in enumerate(((1.80, 30.0), (1.84, 31.0), (1.82, 29.0))):
        _lauf(tmp_path / f'lauf{n}' / 'gleicher_raum', strecke=strecke, dauer=dauer)
        _lauf(tmp_path / f'lauf{n}' / 'durch_tuer', szenario='durch_tuer', bestanden=False,
              strecke=3.0 + n * 0.1)
    laeufe = [rg.lauf_lesen(o, rs) for o in rg.laeufe_finden(
        [tmp_path / 'lauf0', tmp_path / 'lauf1', tmp_path / 'lauf2'])]
    return rg.grundlinie_bauen(laeufe)


def test_grundlinie_haelt_spanne_und_werte_je_szenario(tmp_path):
    g = _grundlinie(tmp_path)
    assert set(g['szenarien']) == {'gleicher_raum', 'durch_tuer'}
    gr = g['szenarien']['gleicher_raum']
    assert gr['laeufe'] == 3
    assert gr['werte']['kennzahlen.strecke_m']['zahlen'] == {'min': 1.80, 'max': 1.84, 'n': 3}
    assert gr['werte']['kennzahlen.auftrag_bis_ende_s']['zahlen']['min'] == 29.0
    assert gr['werte']['kriterien.mission_success']['andere'] == ['true']
    assert gr['werte']['kennzahlen.mission']['andere'] == ['"success"']
    # Rückgabe und Anfahrzeit sind Zustände, keine Messgrößen mit Spanne
    assert gr['werte']['rueckgabe'] == {'andere': ['0']}
    assert gr['werte']['kennzahlen.anfahr_ms'] == {'andere': ['100']}
    assert g['stand']['head'] == 'a' * 40 and g['stand']['git_sauber'] is True
    assert g['spielraum_anteil'] == 0.2


def test_grundlinie_nur_aus_einem_stand(tmp_path):
    a = _lauf(tmp_path / 'a', stand=_stand())
    b = _lauf(tmp_path / 'b', stand=_stand(sha256_raumfahrt_sim='anders'))
    with pytest.raises(ValueError, match='verschiedenem Stand'):
        rg.grundlinie_bauen([rg.lauf_lesen(a, rs), rg.lauf_lesen(b, rs)])
    # Auch die Module der Simulation gehören zum Stand (seit S2)
    d = _lauf(tmp_path / 'd', stand=_stand(sha256_module_sim={'raumfahrt_stoerungen.py': 'x'}))
    with pytest.raises(ValueError, match='verschiedenem Stand'):
        rg.grundlinie_bauen([rg.lauf_lesen(a, rs), rg.lauf_lesen(d, rs)])
    # Die Uhrzeit der Erfassung zählt nicht
    c = _lauf(tmp_path / 'c', stand=_stand(zeit='später'))
    rg.grundlinie_bauen([rg.lauf_lesen(a, rs), rg.lauf_lesen(c, rs)])
    with pytest.raises(ValueError, match='keine Läufe'):
        rg.grundlinie_bauen([])


def test_vergleich_spanne_plus_20_prozent_und_kriterien(tmp_path):
    g = _grundlinie(tmp_path)
    # Spanne 1,80 bis 1,84: mit 20 % der Spanne 1,792 bis 1,848
    gleich = _lauf(tmp_path / 'neu' / 'gleich', strecke=1.847, dauer=29.5)
    weit = _lauf(tmp_path / 'neu' / 'weit', strecke=1.85, dauer=29.5)
    kontakt = _lauf(tmp_path / 'neu' / 'kontakt', kontakt=True)
    neu_krit = _lauf(tmp_path / 'neu' / 'neu_krit', kriterien={
        'mission_success': True, 'kein_kontakt': True, 'odom_gleich_wahr': True})
    ohne = _lauf(tmp_path / 'neu' / 'ohne', kriterien={'mission_success': True})
    fremd = _lauf(tmp_path / 'neu' / 'fremd', szenario='wohnzimmer')
    bericht = rg.grundlinie_vergleichen(g, [rg.lauf_lesen(o, rs) for o in (
        gleich, weit, kontakt, neu_krit, ohne, fremd)])
    ergebnis = {Path(e['ordner']).name: e for e in bericht['laeufe']}
    assert ergebnis['gleich']['wie_grundlinie'], ergebnis['gleich']['abweichungen']
    assert not ergebnis['weit']['wie_grundlinie']
    assert any('kennzahlen.strecke_m: 1.85 außerhalb' in z
               for z in ergebnis['weit']['abweichungen'])
    befunde = ergebnis['kontakt']['abweichungen']
    assert any(z.startswith('kriterien.kein_kontakt: false') for z in befunde)
    assert any(z.startswith('kennzahlen.kontakt: true') for z in befunde)
    assert any('odom_gleich_wahr: neu' in z for z in ergebnis['neu_krit']['abweichungen'])
    assert any(z.startswith(f'kriterien.kein_kontakt: {rg.FEHLT}')
               for z in ergebnis['ohne']['abweichungen'])
    assert ergebnis['fremd']['abweichungen'] == ['Szenario nicht in der Grundlinie']
    assert bericht['gesamt']['ohne_lauf'] == ['durch_tuer']
    assert not bericht['gesamt']['wie_grundlinie']
    assert bericht['gesamt']['abweichende_laeufe'] == 5
    # Prozessnummern im Namensraum werden nicht verglichen (jeder Lauf hat andere)
    assert not any('uebrig_im_namensraum' in z for e in bericht['laeufe']
                   for z in e['abweichungen'])


def test_vergleich_zahl_gegen_nichtzahl_und_fehlende_werte():
    basis = {'zahlen': {'min': 1.0, 'max': 2.0, 'n': 2}, 'andere': ['null']}
    assert rg.wert_vergleichen('k', 1.5, basis) is None
    assert rg.wert_vergleichen('k', None, basis) is None
    assert rg.wert_vergleichen('k', 2.2, basis) is None          # Rand: 2,0 + 0,2
    assert rg.wert_vergleichen('k', 2.21, basis) is not None
    assert 'Grundlinie ohne Zahl' in rg.wert_vergleichen('k', 1.0, {'andere': ['null']})
    assert rg.wert_vergleichen('k', rg.FEHLT, basis) is not None
    assert rg.wert_vergleichen('k', rg.FEHLT, {'andere': [rg.FEHLT]}) is None
    # Spanne null: nur genau dieser Wert
    null = {'zahlen': {'min': 3.0, 'max': 3.0, 'n': 3}, 'andere': []}
    assert rg.wert_vergleichen('k', 3.0, null) is None
    assert rg.wert_vergleichen('k', 3.001, null) is not None
    # Wahrheitswerte sind keine Zahlen
    assert rg.wert_vergleichen('k', True, basis) is not None


def test_ablegen_schreibt_bestand_head_und_ueberschreibt_nie(tmp_path):
    for n in range(2):
        _lauf(tmp_path / 'alle' / f'l{n}' / 'gleicher_raum')
    ziel = tmp_path / 'grundlinie'
    pfad = rg.grundlinie_ablegen([tmp_path / 'alle' / 'l0', tmp_path / 'alle' / 'l1'], ziel, rs)
    assert pfad == ziel / f'bestand_{"a" * 40}.json'
    g = json.loads(pfad.read_text(encoding='utf-8'))
    assert g['szenarien']['gleicher_raum']['laeufe'] == 2
    with pytest.raises(FileExistsError):
        rg.grundlinie_ablegen([tmp_path / 'alle' / 'l0'], ziel, rs)
    # Ein einzelner Laufordner geht auch; ein Lauf mit Fehler hat Rückgabe 2
    einzeln = _lauf(tmp_path / 'einzeln', fehler='Zeit abgelaufen')
    assert rg.laeufe_finden([einzeln]) == [einzeln]
    assert rg.lauf_lesen(einzeln, rs)['werte']['rueckgabe'] == 2
    assert rg.lauf_lesen(einzeln, rs)['werte']['lauf_gescheitert'] is True


def test_main_vergleichen_rueckgabe_und_bericht(tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, 'raumfahrt_sim', rs)
    g = _grundlinie(tmp_path)
    datei = tmp_path / 'bestand.json'
    datei.write_text(json.dumps(g), encoding='utf-8')
    gleich = _lauf(tmp_path / 'neu' / 'gleicher_raum', strecke=1.82)
    assert rg.main(['vergleichen', '--grundlinie', str(datei), '--laeufe', str(gleich),
                    '--ausgabe', str(tmp_path / 'bericht.json')]) == 0
    assert json.loads((tmp_path / 'bericht.json').read_text())['gesamt']['wie_grundlinie']
    weit = _lauf(tmp_path / 'neu2' / 'gleicher_raum', strecke=2.5)
    assert rg.main(['vergleichen', '--grundlinie', str(datei), '--laeufe', str(weit)]) == 1
    assert 'ABWEICHUNG' in capsys.readouterr().out
    assert rg.main(['vergleichen', '--grundlinie', str(datei), '--laeufe',
                    str(tmp_path / 'leer')]) == 3
    assert rg.main(['vergleichen', '--grundlinie', str(tmp_path / 'fehlt.json'), '--laeufe',
                    str(gleich)]) == 3


def test_fingerabdruck_und_toleranz_je_strahl():
    r = np.array([1.0, np.nan, np.inf, 2.0, 3.0])
    f = rg.fingerabdruck(r)
    assert list(f[:3]) == [3.0, 1.0, 1.0]
    assert f[3] == 6.0 and f[4] == 14.0 and f[5] == 0 * 1.0 + 3 * 2.0 + 4 * 3.0
    assert (f[6], f[7]) == (1.0, 3.0)
    t = rg.fingerabdruck_toleranz(f[None, :])[0]
    assert list(t[:3]) == [0.0, 0.0, 0.0]
    assert t[3] == pytest.approx(3e-9) and t[4] == pytest.approx(12e-9)
    assert t[5] == pytest.approx(3 * 5 * 1e-9)
    # Jeder Strahl um weniger als 1e-9 verschoben (Rundung der Subtraktion bleibt
    # unter dem Rest): Fingerabdruck in der Toleranz
    verschoben = rg.fingerabdruck(r + np.array([0.9e-9, 0, 0, -0.9e-9, 0.9e-9]))
    assert not rg._ungleich(verschoben, f, t).any()
    # Ein Strahl mehr ohne Echo ist immer eine Abweichung
    assert rg._ungleich(rg.fingerabdruck(np.array([1.0, np.nan, np.inf, 2.0, np.inf])), f, t).any()
    leer = rg.fingerabdruck(np.array([np.nan, np.inf]))
    assert math.isnan(leer[6]) and leer[0] == 0


def test_referenz_wird_nie_ueberschrieben(tmp_path):
    profil = {'bahn': np.zeros((2, 13)), 'scans': np.zeros((1, 8)),
              'volle_scans': np.zeros((1, 4)), 'winkel': np.zeros(4), 'meta': {'a': 1}}
    pfad = tmp_path / 'r.npz'
    rg.befehlsprofil_schreiben(pfad, profil, {'git_head': 'x'})
    geladen = rg.befehlsprofil_laden(pfad)
    assert geladen['meta'] == {'a': 1, 'erzeugt_aus': {'git_head': 'x'}}
    with pytest.raises(FileExistsError):
        rg.befehlsprofil_schreiben(pfad, profil, {'git_head': 'y'})
    # Andere Eingaben (Befehle, Schritt, Saat) sind eine Abweichung, nicht nur andere Zahlen
    anders = dict(geladen, meta=dict(geladen['meta'], saat=8))
    assert any(z.startswith('meta.saat') for z in rg.befehlsprofil_vergleichen(anders, geladen))
    kurz = dict(geladen, bahn=np.zeros((1, 13)))
    assert any('Form' in z for z in rg.befehlsprofil_vergleichen(kurz, geladen))


def test_verschiedene_heads_nur_ohne_unterschied_im_verhalten(tmp_path):
    """Ein Commit nur an docs/ während der Grundlinie trennt die Läufe nicht."""
    a = rg.lauf_lesen(_lauf(tmp_path / 'a', stand=_stand(head='1' * 40)), rs)
    b = rg.lauf_lesen(_lauf(tmp_path / 'b', stand=_stand(head='2' * 40)), rs)
    c = rg.lauf_lesen(_lauf(tmp_path / 'c', stand=_stand(head='2' * 40)), rs)
    gefragt = []

    def gleich(x, y):
        gefragt.append((x, y))
        return True

    g = rg.grundlinie_bauen([a, b, c], pfade_gleich=gleich)
    # Benannt nach dem häufigsten HEAD; alle stehen mit ihrer Zahl im Stand
    assert g['stand']['head'] == '2' * 40
    assert g['stand']['heads'] == {'1' * 40: 1, '2' * 40: 2}
    assert gefragt == [('2' * 40, '1' * 40)]
    with pytest.raises(ValueError, match='unterscheidet sich'):
        rg.grundlinie_bauen([a, b], pfade_gleich=lambda x, y: False)
    # Bei Gleichstand der erste
    assert rg.grundlinie_bauen([a, b], pfade_gleich=gleich)['stand']['head'] == '1' * 40
    # git selbst: derselbe Commit ist gleich, ein unbekannter nicht (nur lesen)
    head = rg.subprocess.run(['git', '-C', str(rg.REPO), 'rev-parse', 'HEAD'],
                             capture_output=True, text=True).stdout.strip()
    assert rg.git_pfade_gleich(head, head)
    assert not rg.git_pfade_gleich(head, '0' * 40)
    ohne = rg.lauf_lesen(_lauf(tmp_path / 'd', stand=_stand(git={})), rs)
    with pytest.raises(ValueError, match='ohne git HEAD'):
        rg.grundlinie_bauen([ohne])


def test_laeufe_auch_in_unterordnern(tmp_path):
    """Ablage wie bei mehreren Wiederholungen: <ordner>/<szenario>_<n>/sim/ergebnis.json."""
    for n in (1, 2):
        _lauf(tmp_path / 'bestand' / f'gleicher_raum_{n}' / 'sim')
    gefunden = rg.laeufe_finden([tmp_path / 'bestand'])
    assert [p.parent.name for p in gefunden] == ['gleicher_raum_1', 'gleicher_raum_2']
    assert {rg.lauf_lesen(p, rs)['szenario'] for p in gefunden} == {'gleicher_raum'}


# ---------------------------------------------------------------------------
#  Abzug des Produkts als Referenz ablegen (seit S4, Entwurf 3.13)
# ---------------------------------------------------------------------------

def _lauf_mit_abzug(ordner: Path, **anders):
    ordner.mkdir(parents=True)
    abzug = {'format': 1, 'knoten': ['/amcl'], 'parameter': {'/amcl': {'alpha1': 0.2}},
             'themen': {}, 'baeume': {}}
    datei = ordner / 'produkt_abzug.json'
    datei.write_text(json.dumps(abzug), encoding='utf-8')
    e = {'szenario': {'id': 'gleicher_raum'},
         'vorbedingungen': {'installiert_wie_src': True, 'stand_unveraendert': True},
         'stand': _stand(), 'produkt_abzug': {'datei': datei.name,
                                              'sha256': rg.datei_sha256(datei)}}
    for schluessel, wert in anders.items():
        if wert is None:
            e.pop(schluessel, None)
        else:
            e[schluessel] = wert
    (ordner / 'ergebnis.json').write_text(json.dumps(e), encoding='utf-8')
    return ordner


def test_abzug_ablegen_nur_aus_passendem_lauf_und_nie_ueberschreiben(tmp_path):
    ziel = tmp_path / 'ref' / 'produkt_abzug_aus.json'
    lauf = _lauf_mit_abzug(tmp_path / 'gut')
    assert rg.abzug_ablegen(lauf, ziel) == ziel
    abgelegt = json.loads(ziel.read_text(encoding='utf-8'))
    assert abgelegt['parameter'] == {'/amcl': {'alpha1': 0.2}}
    assert abgelegt['herkunft']['head'] == 'a' * 40
    with pytest.raises(FileExistsError):
        rg.abzug_ablegen(lauf, ziel)
    for name, anders, text in (
            ('anderes', {'szenario': {'id': 'durch_tuer'}}, 'nur aus gleicher_raum'),
            ('schalter', {'szenario': {'id': 'gleicher_raum',
                                       'schalter': {'wiederfinden': 'suchen'}}}, 'Vorgabe'),
            ('fehler', {'fehler': 'Zeit abgelaufen'}, 'gescheitert'),
            ('install', {'vorbedingungen': {'installiert_wie_src': False,
                                            'stand_unveraendert': True}}, 'Installation'),
            ('schmutzig', {'stand': _stand(git={'head': 'a' * 40,
                                                'status_porcelain': [' M src/x.py']})},
             'Änderungen'),
            ('ohne', {'produkt_abzug': None}, 'Prüfsumme')):
        with pytest.raises(ValueError, match=text):
            rg.abzug_ablegen(_lauf_mit_abzug(tmp_path / name, **anders), tmp_path / f'{name}.json')
    # Eine nachträglich geänderte Datei passt nicht mehr zur Prüfsumme
    lauf = _lauf_mit_abzug(tmp_path / 'geaendert')
    (lauf / 'produkt_abzug.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='Prüfsumme'):
        rg.abzug_ablegen(lauf, tmp_path / 'geaendert.json')
    # Vorgabe des Ziels ist die Referenz, die die Simulation liest
    import raumfahrt_messgroessen as mg
    assert mg.ABZUG_REFERENZ == rg.GRUNDLINIE_ORDNER / 'produkt_abzug_aus.json'


def test_main_abzug_ablegen(tmp_path, capsys):
    lauf = _lauf_mit_abzug(tmp_path / 'gut')
    ziel = tmp_path / 'ref.json'
    assert rg.main(['abzug-ablegen', '--lauf', str(lauf), '--ziel', str(ziel)]) == 0
    assert str(ziel) in capsys.readouterr().out
    assert rg.main(['abzug-ablegen', '--lauf', str(lauf), '--ziel', str(ziel)]) == 3
    assert 'nie überschrieben' in capsys.readouterr().out


def test_vergleich_mit_grundlinie_wie(tmp_path, capsys, monkeypatch):
    """Befund der Gegenprüfung: Ein Lauf eines Szenarios mit Schalter (andere Kennung)
    ließ sich nicht mit der Grundlinie der gleichen Fahrt ohne Schalter vergleichen.
    Mit grundlinie_wie wird gegen das genannte Szenario verglichen; nur der Lauf hat
    die Kriterien des Schalters (zusätzlich, keine Abweichung), fehlende Kriterien der
    Grundlinie und Kennzahlen außerhalb der Spanne bleiben Abweichungen."""
    g = _grundlinie(tmp_path)
    mit = {'mission_success': True, 'kein_kontakt': True, 'lagepruefung_nie_gesperrt': True}
    gut = _lauf(tmp_path / 'wf' / 'gut', szenario='wf_beobachten_gleicher_raum', strecke=1.82,
                kriterien=mit, wie='gleicher_raum')
    weit = _lauf(tmp_path / 'wf' / 'weit', szenario='wf_beobachten_gleicher_raum',
                 strecke=2.5, kriterien=mit, wie='gleicher_raum')
    fehlt = _lauf(tmp_path / 'wf' / 'fehlt', szenario='wf_beobachten_gleicher_raum',
                  kriterien={'mission_success': True, 'lagepruefung_nie_gesperrt': True},
                  wie='gleicher_raum')
    ohne_bezug = _lauf(tmp_path / 'wf' / 'ohne', szenario='wf_x', wie='wohnzimmer')
    ohne_wie = _lauf(tmp_path / 'wf' / 'ohne_wie', szenario='wf_beobachten_gleicher_raum')
    laeufe = [rg.lauf_lesen(o, rs) for o in (gut, weit, fehlt, ohne_bezug, ohne_wie)]
    assert laeufe[0]['grundlinie_wie'] == 'gleicher_raum' and laeufe[4]['grundlinie_wie'] is None
    bericht = rg.grundlinie_vergleichen(g, laeufe)
    e = {Path(x['ordner']).name: x for x in bericht['laeufe']}
    assert e['gut']['wie_grundlinie'] and e['gut']['grundlinie_wie'] == 'gleicher_raum'
    assert e['gut']['zusaetzlich'] == ['kriterien.lagepruefung_nie_gesperrt: true']
    assert any('kennzahlen.strecke_m: 2.5 außerhalb' in z for z in e['weit']['abweichungen'])
    assert any(z.startswith(f'kriterien.kein_kontakt: {rg.FEHLT}')
               for z in e['fehlt']['abweichungen'])
    assert e['ohne']['abweichungen'] == ['Szenario wohnzimmer nicht in der Grundlinie']
    assert e['ohne_wie']['abweichungen'] == ['Szenario nicht in der Grundlinie']
    assert 'zusaetzlich' not in e['ohne_wie']
    # Der Bezug zählt als gelaufen (ohne_lauf nennt nur durch_tuer)
    assert bericht['gesamt']['ohne_lauf'] == ['durch_tuer']
    # Ausgabe nennt den Bezug und das Zusätzliche
    monkeypatch.setitem(sys.modules, 'raumfahrt_sim', rs)
    datei = tmp_path / 'bestand.json'
    datei.write_text(json.dumps(g), encoding='utf-8')
    assert rg.main(['vergleichen', '--grundlinie', str(datei), '--laeufe', str(gut)]) == 0
    aus = capsys.readouterr().out
    assert '(wie gleicher_raum) wie Grundlinie' in aus
    assert 'zusätzlich: kriterien.lagepruefung_nie_gesperrt: true' in aus


def test_vergleich_mit_schalter_ohne_abzug_des_produkts(tmp_path):
    """Mit allen Schaltern auf Vorgabe ist produkt_wie_abzug Vorbedingung; ein Lauf mit
    Schalter hat sie mit Absicht nicht. Im Vergleich über grundlinie_wie steht das unter
    entfaellt, ohne grundlinie_wie bleibt ein fehlender Pfad eine Abweichung."""
    def mit_abzug(ordner, **k):
        pfad = _lauf(ordner, **k)
        e = json.loads((pfad / 'ergebnis.json').read_text(encoding='utf-8'))
        e['vorbedingungen']['produkt_wie_abzug'] = True
        (pfad / 'ergebnis.json').write_text(json.dumps(e), encoding='utf-8')
        return pfad
    laeufe = [rg.lauf_lesen(mit_abzug(tmp_path / 'g' / str(n), strecke=1.8 + n / 100), rs)
              for n in range(2)]
    g = rg.grundlinie_bauen(laeufe)
    wf = _lauf(tmp_path / 'wf', szenario='wf_beobachten_gleicher_raum', strecke=1.805,
               wie='gleicher_raum')
    (e,) = rg.grundlinie_vergleichen(g, [rg.lauf_lesen(wf, rs)])['laeufe']
    assert e['wie_grundlinie'] and e['abweichungen'] == []
    assert e['entfaellt'] == ['vorbedingungen.produkt_wie_abzug: '
                              + rg.ENTFAELLT_MIT_SCHALTER['vorbedingungen.produkt_wie_abzug']]
    ohne = _lauf(tmp_path / 'ohne', strecke=1.805)
    (e2,) = rg.grundlinie_vergleichen(g, [rg.lauf_lesen(ohne, rs)])['laeufe']
    assert any(z.startswith(f'vorbedingungen.produkt_wie_abzug: {rg.FEHLT}')
               for z in e2['abweichungen'])

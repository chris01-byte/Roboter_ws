"""Die Frage an den Lotsen."""
import json

from lotse.antwort import pruefe
from lotse.frage import (ANTWORTMUSTER, ARTEN, ARTEN_AUSGANG, antwortschema, baue_frage,
                         richtung_text)
from lotse.kandidaten import Oeffnung


def oeffnung(nr, breite, entfernung, richtung, befahrbar=True):
    return Oeffnung(nr=nr, breite_m=breite, mitte=(entfernung, 0.0),
                    pfosten=((entfernung, -breite / 2), (entfernung, breite / 2)),
                    richtung_grad=richtung, entfernung_m=entfernung, tiefe_m=1.5,
                    befahrbar=befahrbar)


def test_frage_nennt_jede_nummer_mit_massen_und_bildern():
    frage = baue_frage([oeffnung(1, 0.78, 2.44, 35.0), oeffnung(2, 0.57, 1.2, -120.0, False)],
                       8, {1: [1, 2]})
    assert frage.angeboten == [1, 2]
    assert '1 | 0,78 m | 2,4 m | 35° links | B1, B2' in frage.text
    # Nummer 2 steht in keinem Foto: nicht wählbar, und die Frage sagt es.
    assert frage.waehlbar == [1] and frage.schema['properties']['wahl'] == {'enum': [1, None]}
    assert 'kennt nur der Laser' in frage.text and 'wähle sie nicht' in frage.text
    assert ('2 | 0,57 m (zu schmal für den Roboter) | 1,2 m | 120° rechts, schräg hinten '
            '| keinem Foto') in frage.text
    assert 'B1 bis B8' in frage.text and 'je 45° weitergedreht' in frage.text
    assert 'gegen den Uhrzeigersinn' in frage.text
    assert '46 cm' in frage.text
    for art in ARTEN:
        assert art in frage.text
    assert 'Bisheriger Verlauf an diesem Standpunkt: keiner.' in frage.text
    assert 'Motoren' in frage.system


def test_frage_ohne_oeffnung_im_uhrzeigersinn_mit_verlauf_und_mosaik():
    frage = baue_frage([], 6, {}, drehsinn=-1,
                       verlauf=['Nr. 2: zweimal nicht erreicht'], als_mosaik=True)
    assert frage.angeboten == []
    assert 'Der Laser hat keine Öffnung vermessen.' in frage.text
    assert 'im Uhrzeigersinn' in frage.text and 'je 60° weitergedreht' in frage.text
    assert 'ein Blatt mit 6 Fotos' in frage.text
    assert 'Nr. 2: zweimal nicht erreicht' in frage.text


def test_antwortmuster_hat_nichts_zum_abschreiben_und_abgeschrieben_waehlt_es_nichts():
    """KI-F9, Lauf 2: Die Antwort glich in Wahl, Arten und Zahlen dem alten Beispiel
    (Wahl 2, Nr. 2 tuer_offen 0,9) – und war ein Fensterrollo."""
    frage = baue_frage([oeffnung(1, 0.8, 2.0, 0.0), oeffnung(2, 0.8, 2.0, 90.0)], 8,
                       {1: [1], 2: [3]})
    assert frage.waehlbar == [1, 2] and 'kennt nur der Laser' not in frage.text
    zeile = frage.text.strip().splitlines()[-1]
    assert zeile == ANTWORTMUSTER
    muster = json.loads(zeile)
    assert list(muster) == list(frage.schema['properties']) == frage.schema['required']
    assert muster['wahl'] is None
    assert all(k['nr'] not in frage.angeboten and k['art'] not in ARTEN
               for k in muster['kandidaten'])
    # Schreibt ein Modell das Muster ab, wird nichts gewählt.
    abgeschrieben = pruefe(zeile, frage.angeboten, frage.waehlbar)
    assert abgeschrieben.gueltig and abgeschrieben.wahl is None


def test_erst_einordnen_dann_waehlen_und_lieber_keine_wahl():
    frage = baue_frage([oeffnung(1, 0.8, 2.0, 0.0)], 8, {1: [1]})
    reihenfolge = list(frage.schema['properties'])
    assert reihenfolge.index('kandidaten') < reihenfolge.index('begruendung') \
        < reihenfolge.index('wahl')
    assert 'sicherheit' in frage.schema['properties']['kandidaten']['items']['required']
    for satz in ('Reicht die Öffnung bis zum Boden oder nach unten aus dem Foto',
                 'Lieber keine Wahl als eine falsche',
                 'Ein Fenster ist nie ein Ausgang.', 'von 0 (geraten) bis 1 (eindeutig)',
                 'fenster = Fenster, auch mit Rollo'):
        assert satz in frage.text, satz
    assert 'fenster' in ARTEN and 'moebel' in ARTEN
    assert 'fenster' not in ARTEN_AUSGANG and 'moebel' not in ARTEN_AUSGANG
    assert 'schlimmer als keine' in frage.system


def test_schema_laesst_nur_angebotene_nummern_oder_null_zu():
    schema = antwortschema([2, 5])
    assert schema['properties']['wahl'] == {'enum': [2, 5, None]}
    assert schema['properties']['kandidaten']['items']['properties']['art']['enum'] == list(ARTEN)
    assert antwortschema([])['properties']['wahl'] == {'enum': [None]}
    json.dumps(schema)
    assert set(ARTEN_AUSGANG) <= set(ARTEN)


def test_richtung_in_worten():
    assert richtung_text(3.0) == 'geradeaus'
    assert richtung_text(-35.4) == '35° rechts'
    assert richtung_text(90.0) == '90° links'
    assert richtung_text(150.0) == '150° links, schräg hinten'
    assert richtung_text(-178.0) == 'genau hinter dem Roboter'


def test_frage_sagt_wenn_nicht_ganz_herumgedreht_wurde():
    eine = oeffnung(1, 0.8, 2.0, 0.0)
    teil = baue_frage([eine], 3, {1: [1]}, schritt_grad=45.0, vollstaendig=False)
    assert 'nicht ganz herum' in teil.text
    assert 'B1 bis B3' in teil.text and 'je 45° weitergedreht' in teil.text
    stand = baue_frage([eine], 1, {1: [1]}, schritt_grad=45.0, vollstaendig=False)
    assert 'schaut in eine Richtung' in stand.text
    assert 'B1 ist ein Foto seiner Kamera' in stand.text
    assert 'weitergedreht' not in stand.text
    assert 'Das zweite Bild ist eine Skizze von oben.' in stand.text
    ohne_skizze = baue_frage([eine], 1, {1: [1]}, mit_skizze=False, vollstaendig=False)
    assert 'Skizze' not in ohne_skizze.text


def test_nahe_oeffnung_am_unteren_bildrand_wird_erklaert():
    """Befund KI-0N (Flur): Die Nummer stand am Bildrand vor einer Wand; die KI nahm
    den Durchgang, den sie daneben im Foto sah."""
    nah = oeffnung(1, 0.98, 0.56, 4.0)
    frage = baue_frage([nah, oeffnung(2, 0.8, 2.5, -20.0)], 1, {1: [1], 2: [1]},
                       vollstaendig=False, am_rand={1: [1]})
    assert '| geradeaus | B1 (unterer Bildrand)\n' in frage.text
    assert '| 20° rechts | B1\n' in frage.text
    assert 'so nah am Roboter, dass ihre Mitte unter dem Foto liegt' in frage.text
    # Bei waagerechter Kamera stehen senkrechte Kanten senkrecht: Über einer Nummer
    # am unteren Rand ist die Öffnung selbst (Kamera waagerecht, 28.11.2026).
    assert 'Über der Nummer zeigt das Foto die Öffnung selbst' in frage.text
    assert 'Ist dort eine Wand, ist es kein Ausgang' in frage.text
    ohne = baue_frage([nah], 1, {1: [1]}, vollstaendig=False)
    assert 'unterer Bildrand' not in ohne.text


def test_wand_ist_eine_einordnung_aber_kein_ausgang():
    assert 'wand' in ARTEN and 'wand' not in ARTEN_AUSGANG
    assert 'wand = die Nummer steht auf einer Wand' in baue_frage([], 1, {}).text


# ---------------- Schalter nur_tuerbreit (KI-F10, 28.11.2026) ----------------

def kif11_lauf1():
    """Wie KI-F11, Lauf 1: die Tür 0,76 m, die Lücke unter dem Fenster 1,19 m."""
    return [oeffnung(1, 0.76, 1.7, 170.0), oeffnung(2, 1.19, 1.6, 60.0),
            oeffnung(3, 0.57, 1.2, -60.0, False)]


# Seit 28.11.2026 (Kamera waagerecht) bewusst geändert: die Sätze zur Kamera, zur
# Nummer im Foto und zum unteren Bildrand. Zurückübersetzt muss der Rest byte-gleich
# zur Fassung vor KI-F10 sein.
ALTE_SAETZE = [
    ('Die Kamera sitzt 1,34 m hoch und schaut waagerecht geradeaus: Was nah ist, siehst '
     'du etwa von Hüfthöhe bis Kopfhöhe, was weiter weg ist, auch höher und tiefer; den '
     'Boden siehst du erst einige Meter entfernt.',
     'Die Kamera sitzt 1,34 m hoch und schaut leicht nach unten: Du siehst den Boden und '
     'den unteren Teil von Wänden, Türen und Möbeln, keine Decke.'),
    ('Im Foto steht sie als weiße Scheibe mitten in der Öffnung, etwa 1 m über dem Boden; '
     'senkrechte Linien zeigen ihre Kanten, soweit sie im Foto liegen. Beurteile, was '
     'dazwischen und um die Scheibe zu sehen ist. Dieselbe Nummer steht in der Skizze.',
     'Sie steht im Foto als weiße Scheibe am Boden der Öffnung und in der Skizze.'),
    ('Steht eine Nummer am unteren Bildrand, liegt die Öffnung so nah am Roboter, dass '
     'ihre Mitte unter dem Foto liegt; ihre Kanten können außerhalb des Fotos liegen. '
     'Über der Nummer zeigt das Foto die Öffnung selbst. Ist dort eine Wand, ist es kein '
     'Ausgang.',
     'Steht eine Nummer am unteren Bildrand, liegt die Öffnung näher am Roboter, als das '
     'Foto reicht: Ihr Boden ist nicht im Bild. Das Foto zeigt über der Nummer, was '
     'hinter der Öffnung liegt. Ist dort eine Wand, ist es kein Ausgang.'),
    # Aufgabe 1: Bei waagerechter Kamera liegt der Boden naher Öffnungen unter dem Foto
    # (Gegenprüfung 28.11.2026).
    ('Reicht die Öffnung bis zum Boden oder nach unten aus dem Foto heraus, oder endet sie '
     'unten an einer Fensterbank? Was ist dahinter: ein Raum oder Flur, draußen, Glas, ein '
     'Rollo, ein Möbel? Die Arten: tuer_offen = offene Zimmertür, reicht bis zum Boden '
     'oder unten aus dem Foto, dahinter ein anderer Raum oder Flur; tuer_geschlossen = '
     'Tür, aber geschlossen; durchgang = offener Durchgang ohne Tür, reicht bis zum Boden '
     'oder unten aus dem Foto; fenster = Fenster, auch mit Rollo, Jalousie oder Vorhang, '
     'endet unten meist an einer Fensterbank, dahinter ist draußen; glas = Glastür oder '
     'Glasscheibe bis zum Boden oder unten aus dem Foto;',
     'Reicht die Öffnung bis zum Boden? Was ist dahinter: ein Raum oder Flur, draußen, '
     'Glas, ein Rollo, ein Möbel? Die Arten: tuer_offen = offene Zimmertür, reicht bis zum '
     'Boden, dahinter ein anderer Raum oder Flur; tuer_geschlossen = Tür, aber '
     'geschlossen; durchgang = offener Durchgang ohne Tür, reicht bis zum Boden; fenster '
     '= Fenster, auch mit Rollo, Jalousie oder Vorhang, beginnt meist erst über dem Boden '
     'an einer Fensterbank, dahinter ist draußen; glas = Glastür oder Glasscheibe bis zum '
     'Boden;'),
]


def alte_fassung(text: str) -> str:
    for neu, alt in ALTE_SAETZE:
        text = text.replace(neu, alt)
    return text


def test_neue_saetze_stehen_in_der_frage():
    frage = baue_frage([oeffnung(1, 0.78, 1.2, 0.0)], 1, {1: [1]}, am_rand={1: [1]})
    for neu, _ in ALTE_SAETZE:
        assert neu in frage.text
    assert 'leicht nach unten' not in frage.text and 'am Boden der Öffnung' not in frage.text
    assert 'Reicht die Öffnung bis zum Boden?' not in frage.text


def test_ohne_schalter_bleibt_die_frage_wie_bisher():
    """Gegen die Fassung vor KI-F10 (e427271): Text, Schema und Nummern byte-gleich,
    bis auf die drei Sätze zur waagerechten Kamera (``ALTE_SAETZE``).

    Die Prüfsummen sind mit dem alten frage.py für dieselben Eingaben gerechnet.
    """
    import hashlib
    faelle = [
        (kif11_lauf1(), 8, {1: [5], 2: [3], 3: [8]}, {}),
        ([oeffnung(1, 0.78, 2.44, 35.0), oeffnung(2, 0.97, 1.2, -120.0)], 8, {1: [1, 2]},
         dict(am_rand={1: [2]}, verlauf=['Nr. 1 gefahren'])),
        ([], 1, {}, dict(als_mosaik=True, vollstaendig=False)),
    ]
    soll = ['21f74647456f9063c0a65fc555b7716aa8ff792a76a4256ef909a8d511c9b47b',
            '09a1110fb63837626b829643045e02814d506925c485a4aa5cccf367e543f8bc',
            '2342ef0987dbdd1bfa415387cd35dd7d7e6c9f780900d07c5998b2381b3209a0']
    for (oe, n, sichtbar, kw), pruefsumme in zip(faelle, soll):
        frage = baue_frage(oe, n, sichtbar, **kw)
        roh = (alte_fassung(frage.text) + '\n' + json.dumps(frage.schema, sort_keys=True)
               + '\n' + json.dumps([frage.angeboten, frage.waehlbar]))
        assert hashlib.sha256(roh.encode('utf-8')).hexdigest() == pruefsumme
        assert frage.nicht_tuerbreit == []
        assert baue_frage(oe, n, sichtbar, nur_tuerbreit=False, **kw) == frage


def test_mit_schalter_waehlt_die_ki_nur_tuerbreite_nummern_und_ordnet_alle_ein():
    frage = baue_frage(kif11_lauf1(), 8, {1: [5], 2: [3], 3: [8]}, nur_tuerbreit=True)
    assert frage.angeboten == [1, 2, 3]
    assert frage.waehlbar == [1] and frage.nicht_tuerbreit == [2, 3]
    assert frage.schema['properties']['wahl'] == {'enum': [1, None]}
    assert '2 | 1,19 m (breiter als 0,95 m, nicht wählbar) | 1,6 m' in frage.text
    assert '3 | 0,57 m (zu schmal für den Roboter) | 1,2 m' in frage.text
    assert ('Der Roboter fährt nur durch Öffnungen, die 0,65 bis 0,95 m breit vermessen '
            'sind. Wählbar sind deshalb nur diese Nummern: 1. Ordne trotzdem jede Nummer '
            'ein, so wie du sie siehst.') in frage.text
    # wählt sie trotzdem die Lücke unter dem Fenster, wird verworfen, mit eigenem Grund
    antwort = json.dumps({'kandidaten': [{'nr': 1, 'art': 'wand', 'sicherheit': 0.6},
                                         {'nr': 2, 'art': 'tuer_offen', 'sicherheit': 0.7},
                                         {'nr': 3, 'art': 'moebel', 'sicherheit': 0.5}],
                          'begruendung': 'x', 'wahl': 2, 'raum': 'Labor', 'gefahren': []})
    p = pruefe(antwort, frage.angeboten, frage.waehlbar, frage.nicht_tuerbreit)
    assert p.gueltig is False and p.fehler == ['wahl_nicht_tuerbreit'] and p.genannt == 2
    # ohne türbreite Nummer im Foto bleibt nur „keine Wahl“
    frage = baue_frage(kif11_lauf1(), 8, {2: [3]}, nur_tuerbreit=True)
    assert frage.waehlbar == [] and frage.schema['properties']['wahl'] == {'enum': [None]}
    assert 'Wählbar sind deshalb nur diese Nummern: keine.' in frage.text

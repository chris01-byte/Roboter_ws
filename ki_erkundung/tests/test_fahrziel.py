"""Fahrziel: aus der gewählten Öffnung zwei Punkte für die Etappenfahrt."""
import json
import math
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'werkzeuge'))

from fahrziel_senden import (  # noqa: E402
    anfahrt_zeile, lage_text, lies_punkt, protokoll_text, tabelle, waehle_oeffnung, weg_text,
)

from lotse.fahrziel import (  # noqa: E402
    DREHKREIS_M, anfahrt, anfahrt_im_kartenrahmen, anfahrt_text, aufstellung,
    aufstellung_hinweise, botschaft, durch_die_tuer, frei_gesehen, frei_um, freiraum,
    freiraum_hinweise, gerade_durch_die_tuer, gerade_linie, geradeaus, im_kartenrahmen,
    kostenkarte_text, kostenkarte_voraus, pruefe_grenzen, punkt_relativ, tuer_punkte,
    wandrichtung,
)
from lotse.fahrziel import (  # noqa: E402
    ANKUNFT_M, FREI_NEBEN_DER_LINIE_M, KOSTENKARTE_ZELLE_M, achse_aus_karte, durchfahrt_linie,
    ende_botschaft, erkunder_frei, erkunder_weg, streifen_halb, tuer_merken, wiederfinden,
)
from lotse.kandidaten import Oeffnung  # noqa: E402


def oeffnung(nr, richtung_grad, breite=0.85, entfernung=2.0, befahrbar=True):
    r = math.radians(richtung_grad)
    mitte = (entfernung * math.cos(r), entfernung * math.sin(r))
    quer = (-math.sin(r) * breite / 2, math.cos(r) * breite / 2)
    pfosten = ((mitte[0] - quer[0], mitte[1] - quer[1]),
               (mitte[0] + quer[0], mitte[1] + quer[1]))
    return Oeffnung(nr, breite, mitte, pfosten, richtung_grad, entfernung, 1.5, befahrbar)


def test_vorpunkt_und_auslaufpunkt_liegen_auf_der_tuerachse():
    # Tür in der Wand x = 2, von y = -0,4 bis 0,45; der Roboter steht bei x = 0
    vor, hinter = tuer_punkte(((2.0, -0.40), (2.0, 0.45)))
    assert vor == pytest.approx((0.90, 0.025))          # 1,1 m vor der Türlinie
    assert hinter == pytest.approx((2.60, 0.025))
    vor, hinter = tuer_punkte(((2.0, -0.40), (2.0, 0.45)), vor_m=0.7, hinter_m=0.45)
    assert vor == pytest.approx((1.30, 0.025)) and hinter == pytest.approx((2.45, 0.025))
    vor, hinter = tuer_punkte(((2.0, -0.40), (2.0, 0.45)))
    # Reihenfolge der Pfosten ist gleichgültig
    assert tuer_punkte(((2.0, 0.45), (2.0, -0.40))) == (pytest.approx(vor), pytest.approx(hinter))


def test_die_achse_zeigt_immer_vom_standpunkt_weg():
    vor, hinter = tuer_punkte(((2.0, -0.4), (2.0, 0.4)), standpunkt=(3.5, 0.0))
    assert vor == pytest.approx((3.1, 0.0)) and hinter == pytest.approx((1.4, 0.0))


def test_schraege_tuer_die_achse_steht_senkrecht_auf_der_tuerlinie():
    a, b = (1.5, 0.5), (2.1, 1.1)                       # 45° schräge Wand
    vor, hinter = tuer_punkte((a, b), vor_m=0.5, hinter_m=0.5)
    mitte = (1.8, 0.8)
    for punkt in (vor, hinter):
        # senkrecht auf der Pfostenlinie: Skalarprodukt mit der Türrichtung ist null
        assert ((punkt[0] - mitte[0]) * (b[0] - a[0])
                + (punkt[1] - mitte[1]) * (b[1] - a[1])) == pytest.approx(0.0, abs=1e-9)
        assert math.hypot(punkt[0] - mitte[0], punkt[1] - mitte[1]) == pytest.approx(0.5)
    assert math.hypot(*vor) < math.hypot(*hinter)       # der Vorpunkt liegt auf unserer Seite


@pytest.mark.parametrize('pfosten, standpunkt, grund', [
    (((2.0, -0.2), (2.0, 0.2)), (0.0, 0.0), '0.40 m breit'),
    (((2.0, -0.4), (2.0, 0.4)), (2.0, 0.0), 'in der Türlinie'),
    (((2.0, float('nan')), (2.0, 0.4)), (0.0, 0.0), 'endlich'),
])
def test_unbrauchbare_oeffnung_wird_abgelehnt(pfosten, standpunkt, grund):
    with pytest.raises(ValueError, match=grund):
        tuer_punkte(pfosten, standpunkt)


def test_punkte_wandern_mit_der_lage_des_roboters_in_die_karte():
    assert im_kartenrahmen((1.0, 0.0), (2.0, 3.0, math.pi / 2)) == pytest.approx((2.0, 4.0))
    assert im_kartenrahmen((1.0, 0.5), (0.0, 0.0, math.pi)) == pytest.approx((-1.0, -0.5))
    assert geradeaus(0.5, (1.0, 1.0, math.pi / 2)) == [pytest.approx((1.0, 1.5))]
    with pytest.raises(ValueError, match='außerhalb'):
        geradeaus(3.0, (0.0, 0.0, 0.0))


def test_durch_die_tuer_zwei_punkte_in_der_karte_oder_einer_wenn_man_schon_davor_steht():
    pfosten = ((2.0, -0.4), (2.0, 0.4))
    punkte = durch_die_tuer(pfosten, (10.0, 5.0, math.pi / 2))
    assert punkte == [pytest.approx((10.0, 5.9)), pytest.approx((10.0, 7.6))]
    # der Roboter steht schon am Vorpunkt oder näher, auf der Achse: nur der Auslaufpunkt
    for abstand in (1.1, 0.7):
        nah = ((abstand, -0.4), (abstand, 0.4))
        assert durch_die_tuer(nah, (0.0, 0.0, 0.0)) == [pytest.approx((abstand + 0.6, 0.0))]
    # so nah und dazu neben der Achse: kein Ziel (zurück wird nicht gefahren)
    with pytest.raises(ValueError, match='zu nah an der Tür .0.70 m. und 0.30 m neben'):
        durch_die_tuer(((0.7, -0.1), (0.7, 0.7)), (0.0, 0.0, 0.0))


def test_grenzen_werden_mit_mass_genannt():
    assert pruefe_grenzen([(1.3, 0.0), (2.6, 0.0)], (0.0, 0.0)) == pytest.approx(2.6)
    with pytest.raises(ValueError, match='Strecke 1 ist 3.10 m lang, erlaubt 2.5 m'):
        pruefe_grenzen([(3.1, 0.0)], (0.0, 0.0))
    with pytest.raises(ValueError, match='zusammen 4.40 m, erlaubt 4.0 m'):
        pruefe_grenzen([(2.2, 0.0), (4.4, 0.0)], (0.0, 0.0))
    with pytest.raises(ValueError, match='Strecke 2 ist nur 0.05 m'):
        pruefe_grenzen([(1.0, 0.0), (1.05, 0.0)], (0.0, 0.0))
    with pytest.raises(ValueError, match='0 Punkte'):
        pruefe_grenzen([], (0.0, 0.0))


def test_botschaft_nennt_wer_gewaehlt_hat_und_passt_zum_erkunder():
    text = botschaft([(1.23456, 2.0), (2.5, 2.0)], kennung='tuer-1', quelle='ki',
                     zeit_s=1_800_000_000.0, bemerkung='Öffnung 2')
    daten = json.loads(text)
    assert daten == {'kennung': 'tuer-1', 'quelle': 'ki', 'frame': 'map',
                     'zeit_s': 1_800_000_000.0, 'punkte': [[1.235, 2.0], [2.5, 2.0]],
                     'bemerkung': 'Öffnung 2'}
    with pytest.raises(ValueError, match='Quelle'):
        botschaft([(1.0, 0.0)], kennung='x', quelle='regel', zeit_s=0.0)
    with pytest.raises(ValueError, match='Kennung'):
        botschaft([(1.0, 0.0)], kennung='', quelle='ki', zeit_s=0.0)


def test_der_erkunder_nimmt_genau_diese_botschaft_an():
    """Dieselbe Prüfung wie im Erkunder, gegen dessen Quelltext gelesen."""
    quelle = (Path(__file__).resolve().parents[2] / 'src' / 'explore' / 'explore'
              / 'stage_drive.py')
    namen = {}
    exec(compile(quelle.read_text(encoding='utf-8'), str(quelle), 'exec'), namen)
    text = botschaft(durch_die_tuer(((2.0, -0.4), (2.0, 0.45)), (0.0, 0.0, 0.0)),
                     kennung='tuer-1', quelle='ki', zeit_s=1000.0)
    ziel = namen['parse_stage_target'](
        text, frame='map', now_s=1001.0, start_xy=(0.0, 0.0),
        limits=namen['StageLimits']())
    assert ziel.quelle == 'ki' and len(ziel.punkte) == 2
    assert ziel.laenge_m == pytest.approx(2.6, abs=0.01)
    # die Grenzen beider Seiten sind dieselben
    from lotse import fahrziel
    grenzen = namen['StageLimits']()
    assert (grenzen.max_points, grenzen.min_leg_m, grenzen.max_leg_m, grenzen.max_total_m) == (
        fahrziel.MAX_PUNKTE, fahrziel.MIN_STRECKE_M, fahrziel.MAX_STRECKE_M,
        fahrziel.MAX_GESAMT_M)


def test_wahl_der_oeffnung_nach_nummer_richtung_oder_wenn_es_nur_eine_gibt():
    liste = [oeffnung(1, -60.0), oeffnung(2, 15.0), oeffnung(3, 120.0, breite=2.0),
             oeffnung(4, 40.0, befahrbar=False)]
    assert waehle_oeffnung(liste, nummer=2).nr == 2
    assert waehle_oeffnung(liste, richtung_grad=20.0).nr == 2
    assert waehle_oeffnung(liste, richtung_grad=-50.0).nr == 1
    assert waehle_oeffnung([oeffnung(1, -60.0)]).nr == 1
    assert waehle_oeffnung(liste, richtung_grad=110.0, nur_tuergross=False).nr == 3
    # über die Nahtstelle bei ±180° hinweg
    assert waehle_oeffnung([oeffnung(1, 175.0)], richtung_grad=-175.0).nr == 1


@pytest.mark.parametrize('kw, grund', [
    (dict(nummer=3), 'Nummer 3 ist keine befahrbare, türgroße Öffnung'),
    (dict(nummer=4), 'Nummer 4 ist keine befahrbare'),
    (dict(nummer=9), 'Nummer 9'),
    (dict(), '2 Öffnungen kommen in Frage'),
    (dict(richtung_grad=90.0), 'keine Öffnung innerhalb von 25°'),
])
def test_ohne_eindeutige_oeffnung_wird_nichts_gewaehlt(kw, grund):
    liste = [oeffnung(1, -60.0), oeffnung(2, 15.0), oeffnung(3, 120.0, breite=2.0),
             oeffnung(4, 40.0, befahrbar=False)]
    with pytest.raises(ValueError, match=grund):
        waehle_oeffnung(liste, **kw)


def test_zwei_gleich_nahe_oeffnungen_sind_nicht_eindeutig():
    liste = [oeffnung(1, 10.0), oeffnung(2, 22.0)]
    with pytest.raises(ValueError, match='gleich nah'):
        waehle_oeffnung(liste, richtung_grad=15.0)
    assert waehle_oeffnung(liste, richtung_grad=8.0).nr == 1
    with pytest.raises(ValueError, match='keine befahrbare'):
        waehle_oeffnung([oeffnung(1, 0.0, befahrbar=False)])


def test_tabelle_nennt_nur_masse():
    text = tabelle([oeffnung(1, -60.0), oeffnung(2, 15.0, befahrbar=False)])
    assert text.splitlines()[0].startswith('Nr  Breite  Richtung')
    assert ' 1   0.85 m    -60.0°      2.00 m         ja  sprung' in text
    assert 'nein' in text.splitlines()[2]


def test_punkt_vom_roboter_aus_voraus_und_links():
    assert punkt_relativ(0.40, 0.25, (0.0, 0.0, 0.0)) == [pytest.approx((0.40, 0.25))]
    # der Roboter blickt nach +y: „links“ ist dann -x
    assert punkt_relativ(0.40, 0.25, (1.0, 1.0, math.pi / 2)) == [pytest.approx((0.75, 1.40))]
    assert punkt_relativ(0.40, -0.25, (0.0, 0.0, 0.0)) == [pytest.approx((0.40, -0.25))]
    with pytest.raises(ValueError, match='vor dem Roboter'):
        punkt_relativ(-0.3, 0.2, (0.0, 0.0, 0.0))
    with pytest.raises(ValueError, match='erlaubt'):
        punkt_relativ(3.0, 0.0, (0.0, 0.0, 0.0))
    with pytest.raises(ValueError, match='erlaubt'):
        punkt_relativ(0.05, 0.0, (0.0, 0.0, 0.0))


def test_punkt_aus_der_befehlszeile():
    assert lies_punkt('0.40,0.25') == (0.40, 0.25)
    assert lies_punkt('0.5,-0.2') == (0.5, -0.2)
    for text in ('0.4', '0.4;0.2', 'a,b', '0.4,0.2,0.1'):
        with pytest.raises(ValueError, match='Punkt'):
            lies_punkt(text)


def test_aufstellung_abstand_versatz_und_winkel_zur_tuerachse():
    # genau davor, Blick durch die Tür
    lage = aufstellung(((2.0, -0.425), (2.0, 0.425)))
    assert lage == pytest.approx(
        {'breite_m': 0.85, 'abstand_m': 2.0, 'seitlich_m': 0.0, 'winkel_grad': 0.0})
    # die Türmitte liegt 0,3 m rechts vom Roboter: er steht links der Achse
    lage = aufstellung(((2.0, -0.725), (2.0, 0.125)))
    assert lage['seitlich_m'] == pytest.approx(0.3) and lage['abstand_m'] == pytest.approx(2.0)
    # Tür in einer Wand, die 30° gedreht ist: die Achse liegt 30° links
    c, s_ = math.cos(math.radians(30)), math.sin(math.radians(30))
    mitte = (2.0 * c, 2.0 * s_)
    quer = (-s_ * 0.425, c * 0.425)
    pfosten = ((mitte[0] - quer[0], mitte[1] - quer[1]), (mitte[0] + quer[0], mitte[1] + quer[1]))
    lage = aufstellung(pfosten)
    assert lage['winkel_grad'] == pytest.approx(30.0)
    assert lage['abstand_m'] == pytest.approx(2.0) and lage['seitlich_m'] == pytest.approx(0.0)
    # dieselbe Tür, der Roboter blickt schon 30° nach links
    assert aufstellung(pfosten, blick_rad=math.radians(30))['winkel_grad'] == pytest.approx(0.0)
    # Reihenfolge der Pfosten gleichgültig
    assert aufstellung(pfosten[::-1]) == pytest.approx(lage)


def test_hinweise_sagen_was_an_der_aufstellung_zu_aendern_ist():
    assert aufstellung_hinweise(aufstellung(((2.0, -0.425), (2.0, 0.425)))) == []
    assert aufstellung_hinweise(aufstellung(((2.0, -0.60), (2.0, 0.25)))) == []   # 17 cm daneben
    zu_nah = aufstellung_hinweise(aufstellung(((1.2, -0.425), (1.2, 0.425))))
    assert zu_nah == ['zu nah an der Tür (1.20 m bis zur Türlinie): bitte auf '
                      '1.5 bis 2.6 m zurückstellen']
    zu_weit = aufstellung_hinweise(aufstellung(((3.0, -0.425), (3.0, 0.425))))
    assert 'zu weit von der Tür (3.00 m' in zu_weit[0]
    links = aufstellung_hinweise(aufstellung(((2.0, -0.925), (2.0, -0.075))))
    assert links == ['steht 0.50 m links neben der Türmitte: bitte etwa 50 cm nach '
                     'rechts versetzen']
    rechts = aufstellung_hinweise(aufstellung(((2.0, 0.075), (2.0, 0.925))))
    assert 'rechts neben der Türmitte' in rechts[0] and 'nach links versetzen' in rechts[0]
    gedreht = aufstellung_hinweise(
        aufstellung(((2.0, -0.425), (2.0, 0.425)), blick_rad=math.radians(40)))
    assert gedreht == ['die Tür liegt 40° rechts von seiner Blickrichtung: bitte nach '
                       'rechts zur Tür drehen']


def test_die_lage_von_kif1_schraeg_vor_der_tuer_wird_als_unpassend_gemeldet():
    # KI-F1: „Tür“ 1,25 m breit, 32° rechts, 1,59 m entfernt (falsch vermessen)
    o = oeffnung(1, -31.9, breite=1.25, entfernung=1.59)
    with pytest.raises(ValueError, match='keine Öffnung ist türbreit vermessen .0.65 bis '
                                         '0.95 m.; vermessen: 1.25 m'):
        waehle_oeffnung([o], richtung_grad=-31.9, breite_von_m=0.65, breite_bis_m=0.95)
    # ohne das Fenster wäre sie gewählt worden
    assert waehle_oeffnung([o], richtung_grad=-31.9).nr == 1
    # eine richtig vermessene Tür daneben wird genommen
    tuer = oeffnung(2, 4.0, breite=0.77, entfernung=2.0)
    assert waehle_oeffnung([o, tuer], breite_von_m=0.65, breite_bis_m=0.95).nr == 2


def test_lage_in_einem_satz():
    text = lage_text(oeffnung(1, 0.0, breite=0.80, entfernung=2.0))
    assert text == ('Nr. 1: 2.00 m vor der Türlinie, 0.00 m rechts neben der Türmitte, '
                    'Tür 0° rechts von der Blickrichtung – Aufstellung passt.')
    text = lage_text(oeffnung(3, -32.0, breite=0.80, entfernung=1.6))
    assert 'Aufstellung passt nicht' in text and 'bitte nach rechts zur Tür drehen' in text


def test_protokoll_nennt_nur_masse_vom_roboter_aus():
    protokoll = [
        {'pfosten': [[-52.0, 1.2], [-12.3, 2.1]], 'ergebnis': 'angeboten', 'nr': 1,
         'schluss': 'sprung', 'breite_m': 1.25, 'richtung_grad': -31.9, 'entfernung_m': 1.59,
         'strahlen': 80, 'tiefe_m': 1.6, 'anteil_tief': 1.0, 'anteil_davor': 0.0,
         'blatt': None},
        {'pfosten': [[10.0, 1.9], [26.0, 1.9]], 'ergebnis': 'zu_flach', 'nr': None,
         'schluss': 'linie', 'breite_m': 0.55, 'richtung_grad': 18.0, 'entfernung_m': 1.9,
         'strahlen': 30, 'tiefe_m': 0.11, 'anteil_tief': 0.0, 'anteil_davor': 0.0,
         'blatt': 'wand_krumm_0.024'},
        {'pfosten': [[100.0, 3.0], [160.0, 3.0]], 'ergebnis': 'zu_flach', 'nr': None,
         'schluss': 'sprung', 'breite_m': 3.0, 'richtung_grad': 130.0, 'entfernung_m': 2.6,
         'strahlen': 90, 'tiefe_m': None, 'anteil_tief': None, 'anteil_davor': None,
         'blatt': None},
    ]
    zeilen = protokoll_text(protokoll).splitlines()
    assert zeilen[0] == 'Protokoll der Vermessung (Maße vom Roboter aus):'
    assert zeilen[1] == ('  angeboten  1.25 m   -31.9°  1.59 m  sprung Kanten -52.0°/1.20 m · '
                         '-12.3°/2.10 m  tief 1.60 m (100 %), davor 0 %  Vermerk –')
    assert 'zu_flach' in zeilen[2] and 'Vermerk wand_krumm_0.024' in zeilen[2]
    assert len(zeilen) == 3                              # die 3 m breite Lücke fehlt


# ---------------- gerade Linie durch die Türmitte (seit KI-F2) ----------------
def kif2():
    """Die Lage vom 22.11.2026 (KI-F2), aus den Maßen des Berichts.

    Türkanten bei -10,0°/1,90 m und +12,7°/1,97 m; das Türblatt steht am
    linken Pfosten 85° zur Türöffnung in den Raum, 0,85 m lang.
    """
    rechts = (1.90 * math.cos(math.radians(-10.0)), 1.90 * math.sin(math.radians(-10.0)))
    links = (1.97 * math.cos(math.radians(12.7)), 1.97 * math.sin(math.radians(12.7)))
    breite = math.hypot(links[0] - rechts[0], links[1] - rechts[1])
    achse = ((links[1] - rechts[1]) / breite, -(links[0] - rechts[0]) / breite)
    hinein = (-(links[0] - rechts[0]) / breite, -(links[1] - rechts[1]) / breite)
    w = math.radians(85.0)
    richtung = (math.cos(w) * hinein[0] - math.sin(w) * achse[0],
                math.cos(w) * hinein[1] - math.sin(w) * achse[1])
    blatt = [(links[0] + 0.85 * t / 40 * richtung[0], links[1] + 0.85 * t / 40 * richtung[1])
             for t in range(41)]
    wand = ([(rechts[0], rechts[1] - 0.02 * i) for i in range(40)]
            + [(links[0], links[1] + 0.02 * i) for i in range(40)])
    return (rechts, links), blatt, wand


def test_gerade_linie_geht_vom_standplatz_durch_die_tuermitte():
    pfosten = ((2.0, -0.425), (2.0, 0.425))
    assert gerade_linie(pfosten) == [pytest.approx((0.8, 0.0)), pytest.approx((2.6, 0.0))]
    # seitlich versetzt: alle Punkte liegen auf der Linie durch die Türmitte
    pfosten = ((2.0, -0.225), (2.0, 0.625))            # Türmitte bei y = 0,2
    punkte = gerade_linie(pfosten, hinter_m=0.45)
    for x, y in punkte:
        assert y == pytest.approx(0.1 * x)             # Steigung 0,2 / 2,0
    assert punkte[0][0] == pytest.approx(0.8) and punkte[1][0] == pytest.approx(2.45)
    # nah vor der Tür entfällt der Zwischenpunkt
    assert gerade_linie(((1.5, -0.425), (1.5, 0.425))) == [pytest.approx((2.1, 0.0))]
    assert len(gerade_linie(((1.6, -0.425), (1.6, 0.425)))) == 2


def test_gerade_linie_lehnt_zu_schraege_und_zu_schmale_durchfahrten_ab():
    with pytest.raises(ValueError, match='schräg durch die Tür, erlaubt 10°'):
        gerade_linie(((2.0, 0.1), (2.0, 0.95)))        # Türmitte 0,525 m seitlich: 15°
    with pytest.raises(ValueError, match='0.40 m breit'):
        gerade_linie(((2.0, -0.2), (2.0, 0.2)))
    with pytest.raises(ValueError, match='Türlinie'):
        gerade_linie(((0.0, -0.4), (0.0, 0.4)))


def test_gerade_linie_im_kartenrahmen_und_innerhalb_der_grenzen_des_erkunders():
    pfosten = ((2.5, -0.425), (2.5, 0.425))
    punkte = gerade_durch_die_tuer(pfosten, (10.0, 5.0, math.pi / 2), hindernisse=[],
                                   hinter_m=0.45)
    assert punkte == [pytest.approx((10.0, 6.3)), pytest.approx((10.0, 7.95))]
    assert pruefe_grenzen(punkte, (10.0, 5.0)) == pytest.approx(2.95)


def test_kif2_die_alte_linie_fuehrte_an_der_blattspitze_vorbei_die_gerade_nicht():
    pfosten, blatt, wand = kif2()
    # alter Plan: zuerst zum Vorpunkt auf der Türachse, 1,1 m vor der Türlinie
    vorpunkt, _ = tuer_punkte(pfosten, vor_m=1.1, hinter_m=0.45)
    peilung = math.degrees(math.atan2(vorpunkt[1], vorpunkt[0]))
    assert peilung == pytest.approx(8.9, abs=0.3)             # Bericht: +8,6°
    # Auf dieser Strecke (bis die Vorderkante am Vorpunkt steht) liegt die
    # Blattspitze 0,245 m neben der Fahrlinie: im Streifen des Nahbereichs-Halts
    # (0,255 m) und 1,5 cm neben dem Gehäuse (0,23 m)
    alt = freiraum(blatt, vorpunkt)
    assert alt['links_m'] == pytest.approx(0.245, abs=0.01)
    assert alt['links_m'] < 0.255
    assert alt['links_voraus_m'] == pytest.approx(1.12, abs=0.03)
    # neue Linie: gerade durch die Türmitte, 38 cm frei auf beiden Seiten
    linie = gerade_linie(pfosten, hinter_m=0.45)
    neu = freiraum(blatt + wand, linie[-1])
    assert neu['links_m'] == pytest.approx(0.38, abs=0.01)
    assert neu['rechts_m'] == pytest.approx(0.38, abs=0.01)
    assert freiraum_hinweise(neu) == []


def test_freiraum_misst_links_und_rechts_neben_der_linie():
    frei = freiraum([(1.0, 0.4), (1.5, -0.35), (0.5, 0.9), (3.0, 0.1), (0.1, 0.05)], (2.0, 0.0))
    assert frei['links_m'] == pytest.approx(0.4) and frei['links_voraus_m'] == pytest.approx(1.0)
    assert frei['rechts_m'] == pytest.approx(0.35) and frei['laenge_m'] == pytest.approx(2.0)
    # hinter dem Ziel zählt nur noch, was die Vorderkante erreicht (0,33 m)
    assert freiraum([(2.3, 0.1)], (2.0, 0.0))['links_m'] == pytest.approx(0.1)
    assert freiraum([(2.4, 0.1)], (2.0, 0.0))['links_m'] == math.inf
    # schräge Linie
    frei = freiraum([(1.0, 1.0 + 0.3 * math.sqrt(2))], (2.0, 2.0))
    assert frei['links_m'] == pytest.approx(0.3)
    with pytest.raises(ValueError, match='fallen zusammen'):
        freiraum([], (0.0, 0.0))


def test_hinweise_zum_freiraum_nennen_seite_mass_und_versatz():
    frei = freiraum([(1.0, 0.22), (2.0, -0.4)], (2.5, 0.0))
    hinweise = freiraum_hinweise(frei)
    assert hinweise == ['links neben der Fahrlinie sind nur 0.22 m frei (1.0 m voraus), '
                        'nötig 0.30 m: bitte etwa 15 cm nach rechts versetzen']
    # ein Hindernis an der Tür selbst lässt sich durch Versetzen nicht umgehen
    hinweise = freiraum_hinweise(freiraum([(2.3, -0.2)], (2.5, 0.0)))
    assert hinweise == ['rechts neben der Fahrlinie sind nur 0.20 m frei (2.3 m voraus), '
                        'nötig 0.30 m: von hier ist die Durchfahrt zu knapp']
    assert freiraum_hinweise(freiraum([(1.0, 0.30), (1.0, -0.6)], (2.5, 0.0))) == []
    # liegt die Linie schon mittig und parallel zur Achse, hilft Versetzen nicht
    assert freiraum_hinweise(frei, versetzen=False) == [
        'links neben der Fahrlinie sind nur 0.22 m frei (1.0 m voraus), nötig 0.30 m: '
        'auch in der Mitte des freien Raums zu knapp']
    # gemeldet wird abgerundet: knapp unter der Grenze steht nie die Grenze selbst
    knapp = freiraum_hinweise(freiraum([(1.0, 0.2999)], (2.5, 0.0)))
    assert knapp[0].startswith('links neben der Fahrlinie sind nur 0.29 m frei')


def test_weg_in_einem_satz_fuer_die_lage_von_kif2():
    pfosten, blatt, wand = kif2()
    o = Oeffnung(1, 0.77, (1.896, 0.052), pfosten, 1.6, 1.90, 1.6, True)
    text, passt = weg_text(o, blatt + wand, 1.2, 0.45)
    assert passt is True
    # Er kommt von der Seite gegenüber dem Blatt: Die gerade Linie lässt hier
    # mehr Platz als die parallele. Geprüft auch auf dem Weg, wie der Erkunder
    # ihn fährt (Rest beim Ausrichten ±1°, 95 % der Etappe, Schwelle ±0,5°).
    assert text == ('Fahrlinie in der Mitte des freien Raums: gerade durch die Türmitte, '
                    '2.35 m; frei neben der Linie links 0.34 m, rechts 0.32 m (nötig 0.30 m) '
                    '– Weg passt.')
    # ragt die Blattspitze 14 cm weiter herein, passt der Weg auch mittig nicht mehr
    text, passt = weg_text(o, blatt + wand + [(1.07, 0.25)], 1.2, 0.45)
    assert passt is False
    assert 'links neben der Fahrlinie sind nur 0.28 m frei (1.1 m voraus), nötig 0.30 m' in text
    # ist die Tür selbst zu eng vermessen, hilft Versetzen nicht: ein Hindernis
    # mitten in der Türlinie, 0,15 m links der Mitte
    mitte = (0.5 * (pfosten[0][0] + pfosten[1][0]), 0.5 * (pfosten[0][1] + pfosten[1][1]))
    text, passt = weg_text(o, blatt + wand + [(mitte[0], mitte[1] + 0.15)], 1.2, 0.45)
    assert passt is False and 'zu knapp' in text and 'versetzen' not in text


# ----------------------- Kostenkarte vor dem Roboter -----------------------
def karte(belegt, breite=300, hoehe=300, zelle=0.01, ursprung=(-1.505, -1.505)):
    """Kostenkarte, deren Zellmitten auf vollen Zentimetern liegen."""
    import numpy as np
    daten = np.zeros(breite * hoehe, dtype=np.int8)
    for x, y in belegt:
        spalte = int(round((x - ursprung[0]) / zelle - 0.5))
        zeile = int(round((y - ursprung[1]) / zelle - 0.5))
        daten[zeile * breite + spalte] = 100
    return daten, breite, hoehe, zelle, ursprung


def test_kostenkarte_nennt_die_naechste_belegte_zelle_im_streifen_und_daneben():
    sicht = kostenkarte_voraus(*karte([(0.58, 0.24), (0.90, 0.40), (1.20, -0.30)]),
                               (0.0, 0.0, 0.0))
    assert sicht['im_streifen'] == pytest.approx((0.58, 0.24), abs=0.001)
    assert sicht['links_daneben'] == pytest.approx((0.90, 0.40), abs=0.001)
    assert sicht['rechts_daneben'] == pytest.approx((1.20, -0.30), abs=0.001)
    text = kostenkarte_text(sicht)
    assert 'im Fahrstreifen 0.25 m vor der Vorderkante, 0.24 m links der Mitte' in text
    assert 'so nah hält der Erkunder an' in text
    assert 'links daneben 0.57 m vor der Vorderkante, 0.40 m links der Mitte' in text
    assert 'rechts daneben 0.87 m vor der Vorderkante, 0.30 m rechts der Mitte' in text


def test_kostenkarte_ohne_hindernis_und_mit_gedrehtem_roboter():
    leer = kostenkarte_voraus(*karte([]), (0.0, 0.0, 0.0))
    assert leer['im_streifen'] is None and leer['zellen'] == 0
    assert 'im Fahrstreifen nichts; links daneben nichts; rechts daneben nichts.' in (
        kostenkarte_text(leer))
    # Hindernis bei (0, 0,8): mit Blick nach +y liegt es voraus im Streifen
    sicht = kostenkarte_voraus(*karte([(0.0, 0.8)]), (0.0, 0.0, math.pi / 2))
    assert sicht['im_streifen'][0] == pytest.approx(0.80, abs=0.001)
    assert 'so nah hält' not in kostenkarte_text(sicht)       # 0,47 m vor der Vorderkante
    # unter dem Roboter und hinter ihm zählt nichts
    assert kostenkarte_voraus(*karte([(0.1, 0.0), (-0.5, 0.0)]),
                              (0.0, 0.0, 0.0))['im_streifen'] is None
    with pytest.raises(ValueError, match='Größe'):
        kostenkarte_voraus([0, 0, 0], 2, 2, 0.01, (0.0, 0.0), (0.0, 0.0, 0.0))


# --- Anfahrt: der Roboter stellt sich selbst vor die Tür -------------------

def tuerwand(pose, blatt=False, dazu=()):
    """Ein Raum mit Tür, gesehen vom Roboter an ``pose`` (x, y, Gier im Raum).

    Raum 4,3 m × 4,3 m; die Tür (0,80 m) liegt in der Wand x = 4,3 zwischen
    y = 1,6 und 2,4. Rückgabe: Pfosten und Laserpunkte im Standpunktrahmen.
    """
    punkte = []
    for i in range(216):
        t = 0.02 * i
        if not 1.6 < t < 2.4:
            punkte.append((4.3, t))
        punkte += [(0.0, t), (t, 0.0), (t, 4.3)]
    if blatt:                                # 85° offen, am Pfosten y = 2,4, 0,85 m lang
        for i in range(43):
            t = 0.02 * i
            punkte.append((4.3 - t * math.cos(math.radians(5)),
                           2.4 - t * math.sin(math.radians(5))))
    punkte += list(dazu)
    x, y, gier = pose
    c, s_ = math.cos(gier), math.sin(gier)

    def hin(q):
        return (c * (q[0] - x) + s_ * (q[1] - y), -s_ * (q[0] - x) + c * (q[1] - y))

    return (hin((4.3, 1.6)), hin((4.3, 2.4))), [hin(q) for q in punkte]


def im_raum(punkt, pose):
    return im_kartenrahmen(punkt, pose)


def test_anfahrt_aus_der_raummitte_endet_mittig_vor_der_tuer_mit_blick_zur_tuer():
    pose = (2.0, 2.9, -0.3)                  # 0,9 m neben der Türachse, schräg
    pfosten, laser = tuerwand(pose, blatt=True)
    assert aufstellung_hinweise(aufstellung(pfosten))        # von Hand passte das nicht
    weg = anfahrt(pfosten, laser)
    assert len(weg['punkte']) == 2
    vorpunkt, ende = (im_raum(q, pose) for q in weg['punkte'])
    # beide Punkte auf der Türachse y = 2,0; das Ende 1,6 bis 2,1 m vor der Türlinie
    assert vorpunkt[1] == pytest.approx(2.0, abs=1e-6) and ende[1] == pytest.approx(2.0, abs=1e-6)
    assert 4.3 - ende[0] == pytest.approx(weg['vor_m']) and 1.6 <= weg['vor_m'] <= 2.1
    assert ende[0] - vorpunkt[0] == pytest.approx(0.45)      # das letzte Stück zur Tür hin
    assert weg['schraeg_grad'] == pytest.approx(0.0, abs=1e-6)
    # so, wie er danach steht, passt die Aufstellung für die Durchfahrt
    danach = (ende[0], ende[1], 0.0)
    assert aufstellung_hinweise(aufstellung(tuerwand(danach)[0])) == []
    assert pruefe_grenzen(anfahrt_im_kartenrahmen(weg, pose), pose[:2]) < 4.0
    text = anfahrt_text(weg)
    assert text.startswith('Anfahrt: ') and 'nach rechts drehen' in text
    assert 'mittig vor der Tür' in text and 'nötig 0.30 m' in text


def test_anfahrt_auf_der_achse_braucht_keinen_vorpunkt():
    pose = (1.0, 2.0, 0.0)                   # 3,3 m vor der Tür, schon auf der Achse
    pfosten, laser = tuerwand(pose)
    weg = anfahrt(pfosten, laser)
    assert len(weg['punkte']) == 1 and weg['drehen_grad'] == [pytest.approx(0.0, abs=1e-6)]
    assert weg['strecken_m'][0] == pytest.approx(3.3 - weg['vor_m'])
    assert 'drehen' not in anfahrt_text(weg).split(';')[0]


def test_anfahrt_waehlt_den_weg_mit_dem_wenigsten_drehen():
    pose = (2.2, 2.0, math.pi / 2)           # auf der Achse, aber quer zur Tür
    pfosten, laser = tuerwand(pose)
    weg = anfahrt(pfosten, laser)
    assert len(weg['punkte']) == 1
    assert weg['drehen_grad'][0] == pytest.approx(-90.0)


def test_anfahrt_lehnt_ab_wenn_neben_dem_weg_etwas_steht():
    pose = (2.0, 2.9, -0.3)
    # eine Stange quer zwischen dem Roboter und der Türachse, 0,55 m vor ihm
    stange = [(1.5 + 0.02 * i, 2.35) for i in range(55)]
    pfosten, laser = tuerwand(pose, dazu=stange)
    with pytest.raises(ValueError, match='Anfahrt: auf Strecke 1 sind .* nur 0\\.\\d\\d m frei'):
        anfahrt(pfosten, laser)


def test_anfahrt_lehnt_ab_wenn_vor_der_tuer_kein_platz_zum_drehen_ist():
    pose = (2.0, 2.9, -0.3)
    # eine Stange längs neben der Türachse, 0,35 m daneben, vor der ganzen Tür
    stange = [(1.5 + 0.02 * i, 1.65) for i in range(70)]
    pfosten, laser = tuerwand(pose, dazu=stange)
    with pytest.raises(ValueError, match='Anfahrt: zum Drehen ist am Punkt vor der Tür nicht '
                                         'genug Platz \\(0\\.35 m frei, nötig 0\\.37 m\\)'):
        anfahrt(pfosten, laser)


def test_frei_gesehen_nur_wenn_der_laser_bis_zum_punkt_freie_sicht_hatte():
    winkel = [math.radians(-179.75 + 0.5 * i) for i in range(720)]
    profil = [3.0] * 720
    sicht = {'ursprung': (0.245, 0.0), 'winkel': winkel, 'profil': profil}
    assert frei_gesehen(sicht, (2.0, 0.0)) and frei_gesehen(sicht, (0.3, 0.0))
    assert not frei_gesehen(sicht, (3.5, 0.0))               # hinter der Wand
    assert frei_gesehen(sicht, (3.28, 0.0))                  # 5 cm Spiel an der Wand
    profil[359] = profil[360] = 1.0                          # etwas steht 1 m voraus
    assert not frei_gesehen(sicht, (2.0, 0.0))
    profil[359] = profil[360] = math.nan                     # dorthin nicht gemessen
    assert not frei_gesehen(sicht, (2.0, 0.0))
    profil[359] = profil[360] = math.inf                     # kein Echo: nichts im Weg
    assert frei_gesehen(sicht, (2.0, 0.0))
    assert frei_gesehen(None, (2.0, 0.0))                    # ohne Profil keine Prüfung


def test_anfahrt_lehnt_ab_was_der_laser_von_hier_nicht_einsieht():
    pose = (2.0, 2.9, -0.3)
    pfosten, laser = tuerwand(pose)
    winkel = [math.radians(-179.75 + 0.5 * i) for i in range(720)]
    # ein Schirm 0,6 m vor dem Laser verdeckt alles voraus und seitlich
    sicht = {'ursprung': (0.245, 0.0), 'winkel': winkel, 'profil': [0.6] * 720}
    with pytest.raises(ValueError, match='sieht der Laser von hier nicht'):
        anfahrt(pfosten, laser, sicht)
    frei = {'ursprung': (0.245, 0.0), 'winkel': winkel, 'profil': [6.0] * 720}
    assert len(anfahrt(pfosten, laser, frei)['punkte']) == 2


def test_frei_um_nennt_den_naechsten_laserpunkt():
    assert frei_um([(1.0, 0.0), (0.0, 0.3)], (0.0, 0.0)) == pytest.approx(0.3)
    assert frei_um([], (0.0, 0.0)) == math.inf
    assert DREHKREIS_M == pytest.approx(0.37)       # Gehäuseecken 0,355 m


def test_anfahrt_in_einem_satz_fuer_das_werkzeug():
    pose = (2.0, 2.9, -0.3)
    pfosten, laser = tuerwand(pose, blatt=True)
    o = Oeffnung(1, 0.80, (0.0, 0.0), pfosten, 0.0, 2.4, 1.5, True)
    text, weg, noetig = anfahrt_zeile(o, laser, None)
    assert noetig and weg is not None and text.endswith(' – Anfahrt passt.')
    # steht er schon passend, ist keine Anfahrt nötig
    pfosten, laser = tuerwand((2.4, 2.0, 0.0))
    o = Oeffnung(1, 0.80, (0.0, 0.0), pfosten, 0.0, 1.9, 1.5, True)
    text, weg, noetig = anfahrt_zeile(o, laser, None)
    assert not noetig and weg is None and 'nicht nötig' in text
    # passt sie nicht, steht der Grund im Satz
    stange = [(1.5 + 0.02 * i, 2.35) for i in range(55)]
    pfosten, laser = tuerwand((2.0, 2.9, -0.3), dazu=stange)
    o = Oeffnung(1, 0.80, (0.0, 0.0), pfosten, 0.0, 2.4, 1.5, True)
    text, weg, noetig = anfahrt_zeile(o, laser, None)
    assert noetig and weg is None and text.startswith('Anfahrt passt nicht: auf Strecke 1')
    assert lage_text(o, mit_hinweisen=False).endswith('Blickrichtung.')


def test_wandrichtung_kommt_aus_der_wand_neben_der_tuer_nicht_aus_den_kanten():
    pose = (2.2, 1.0, 1.0)                   # schräg von rechts
    pfosten, laser = tuerwand(pose, blatt=True)
    # Schräg gesehen liegt die ferne Kante 8 cm tiefer (hintere Ecke der Laibung)
    c, s_ = math.cos(pose[2]), math.sin(pose[2])
    fern = (c * (4.38 - pose[0]) + s_ * (2.4 - pose[1]),
            -s_ * (4.38 - pose[0]) + c * (2.4 - pose[1]))
    schief = (pfosten[0], fern)
    wand = wandrichtung(schief, laser)
    assert wand is not None and wand['punkte'] >= 12 and wand['laenge_m'] >= 0.4
    # die Wand läuft im Raum entlang y; im Roboterrahmen ist das die Richtung (sin, cos)
    richtung = (c * 0.0 + s_ * 1.0, -s_ * 0.0 + c * 1.0)
    assert abs(wand['richtung'][0] * richtung[0] + wand['richtung'][1] * richtung[1]) \
        == pytest.approx(1.0, abs=1e-3)
    # Mit der Wand als Bezug endet die Anfahrt auf der wahren Türachse …
    weg = anfahrt(schief, laser)
    assert weg['achse_aus'][0] == 'wand'
    ende = im_raum(weg['punkte'][-1], pose)
    assert ende[1] == pytest.approx(2.0, abs=0.01)
    assert 'Türachse aus der Wand neben der Tür' in anfahrt_text(weg)
    # … nur aus den verdrehten Kanten läge sie über 10 cm daneben.
    ohne_wand = [q for q in laser if abs(im_raum(q, pose)[0] - 4.3) > 0.01
                 or 1.5 < im_raum(q, pose)[1] < 2.5]
    weg = anfahrt(schief, ohne_wand)
    assert weg['achse_aus'][0] == 'kanten'
    assert abs(im_raum(weg['punkte'][-1], pose)[1] - 2.0) > 0.10
    assert 'nur aus den zwei Türkanten' in anfahrt_text(weg)


def test_wandrichtung_ohne_wand_oder_mit_querstehendem_blatt():
    assert wandrichtung(((2.0, -0.4), (2.0, 0.4)), []) is None
    # nur ein Türblatt quer zur Wand: keine Linie entlang der Türkanten
    blatt = [(2.0 - 0.02 * i, 0.43) for i in range(40)]
    assert wandrichtung(((2.0, -0.4), (2.0, 0.4)), blatt) is None
    # eine Wand auf einer Seite genügt
    wand = [(2.0, -0.45 - 0.02 * i) for i in range(40)]
    fund = wandrichtung(((2.0, -0.4), (2.0, 0.4)), wand + blatt)
    assert fund is not None and abs(fund['richtung'][1]) == pytest.approx(1.0, abs=1e-6)


# --- Kostenkarte auf dem ganzen Weg und Herkunft einer belegten Stelle --------

from lotse.fahrziel import (  # noqa: E402
    NAHHALT_BIS_M, belegt_auf_dem_weg, herkunft, herkunft_text, in_den_boden, nah_text,
    weg_belegt_text, wolke_xyz, zellen_im_streifen,
)
from lotse.geometrie import aus_tf  # noqa: E402


def raster(belegt, breite=400, hoehe=200, zelle=0.01, ursprung=(-0.5, -1.0)):
    """Kostenkarte im Kartenrahmen; ``belegt`` sind Orte (x, y) in Metern."""
    daten = [0] * (breite * hoehe)
    for x, y in belegt:
        i = int((x - ursprung[0]) / zelle)
        j = int((y - ursprung[1]) / zelle)
        daten[j * breite + i] = 100
    return daten, breite, hoehe, zelle, ursprung


def test_der_nahbereichs_halt_reicht_so_weit_wie_im_erkunder():
    assert NAHHALT_BIS_M == pytest.approx(0.58)


def test_streifen_entlang_einer_richtung():
    daten, b, h, z, u = raster([(1.0, 0.1), (1.0, 0.4), (0.2, 0.0), (2.5, 0.0)])
    zellen = zellen_im_streifen(daten, b, h, z, u, (0.0, 0.0), 0.0, von_m=0.33, bis_m=2.0)
    assert len(zellen) == 1 and zellen[0] == pytest.approx((1.005, 0.105), abs=1e-6)
    # dieselbe Zelle in einem um 90° gedrehten Streifen liegt seitlich daneben
    assert len(zellen_im_streifen(daten, b, h, z, u, (0.0, 0.0), math.pi / 2,
                                  von_m=0.33, bis_m=2.0)) == 0


def test_kif3b_die_stelle_vor_der_tuer_lag_jenseits_der_alten_15_m():
    # Start 1,87 m vor der Türlinie; belegt 0,26 m vor der Türlinie, 6 cm links
    daten, b, h, z, u = raster([(1.61, 0.06)])
    pose = (0.0, 0.0, 0.0)
    punkte = [(0.67, 0.0), (2.32, 0.0)]
    befund = belegt_auf_dem_weg(daten, b, h, z, u, pose, punkte)
    assert befund is not None and befund['strecke'] == 2      # erste Strecke reicht bis 1,25 m
    assert befund['ab_start_m'] == pytest.approx(1.615, abs=0.01)
    assert befund['seitlich_m'] == pytest.approx(0.065, abs=0.01)
    assert befund['ort'] == pytest.approx((1.615, 0.065), abs=0.01)
    assert weg_belegt_text(befund, 2.32) == (
        'Kostenkarte auf dem Weg: belegt 1.62 m voraus (Strecke 2), 0.06 m links der Linie '
        '– Kostenkarte passt nicht: dort könnte der Nahbereichs-Halt des Erkunders anhalten.')
    # frei, wenn die Stelle neben dem Streifen oder hinter dem letzten Nahbereich liegt
    for ort in ((1.61, 0.30), (2.32 + 0.60, 0.0), (0.20, 0.0)):
        daten, b, h, z, u = raster([ort])
        assert belegt_auf_dem_weg(daten, b, h, z, u, pose, punkte) is None
    assert weg_belegt_text(None, 2.32).endswith('frei – Kostenkarte passt.')


def test_der_weg_knickt_an_der_anfahrt():
    # erst 1 m nach links (y), dann 1 m geradeaus (x): Stelle auf der zweiten Strecke
    daten, b, h, z, u = raster([(0.6, 0.98)])
    befund = belegt_auf_dem_weg(daten, b, h, z, u, (0.0, 0.0, 0.0), [(0.0, 1.0), (1.0, 1.0)])
    assert befund['strecke'] == 2
    assert befund['ab_start_m'] == pytest.approx(1.0 + 0.605, abs=0.01)


def wolke_bytes(punkte, schritt=16):
    import struct
    roh = b''
    for x, y, zz in punkte:
        roh += struct.pack('<fff', x, y, zz) + b'\0' * (schritt - 12)
    return roh


def test_punktwolke_lesen_ohne_ungueltige_punkte():
    felder = {'x': (0, 7), 'y': (4, 7), 'z': (8, 7)}
    roh = wolke_bytes([(0.3, 0.1, -0.05), (float('nan'), 0.0, 0.0), (0.5, -0.2, 0.0)])
    punkte = wolke_xyz(roh, felder, 16, 3)
    assert punkte.shape == (2, 3)
    assert punkte[0] == pytest.approx((0.3, 0.1, -0.05), abs=1e-6)
    assert wolke_xyz(b'', felder, 16, 0).shape == (0, 3)
    with pytest.raises(ValueError, match='zu wenige Daten'):
        wolke_xyz(roh[:20], felder, 16, 3)
    with pytest.raises(ValueError, match='Feld oder Datentyp fehlt'):
        wolke_xyz(roh, {'x': (0, 7), 'y': (4, 7)}, 16, 3)


def test_nahsensor_punkte_in_den_bodenrahmen():
    # Sensor 0,29 m voraus, 0,095 m links, 0,215 m über base_link, waagerecht
    boden = aus_tf([0.29, 0.095, 0.215], [0.0, 0.0, 0.0, 1.0], 0.09)
    punkte = in_den_boden([(0.30, 0.0, -0.10)], boden)
    assert punkte[0] == pytest.approx((0.59, 0.095, 0.205), abs=1e-6)
    assert in_den_boden([], boden).shape == (0, 3)


def test_herkunft_nennt_die_quelle_mit_hoehe():
    stelle = (0.58, 0.09)
    nah = {'links': [(0.585, 0.08, 0.20), (0.59, 0.10, 0.23), (0.40, -0.2, 0.1)],
           'rechts': []}
    befund = herkunft(stelle, karte=[(1.5, 0.0)], nah=nah, laser=[(2.0, 0.4)])
    assert befund['karte'] == 0 and befund['laser'] == 0
    assert befund['nah']['links'][0] == 2 and befund['nah']['rechts'][0] == 0
    text = herkunft_text(befund)
    assert text.startswith('Herkunft der Stelle 0.25 m vor der gepolsterten Vorderkante (31 cm '
                           'vor dem Gehäuse), 0.09 m links der Mitte: Karte (SLAM) frei; '
                           'Nahsensor links 2 Punkt(e), 20 bis 23 cm')
    assert 'Nahsensor rechts sieht dort nichts; Laser sieht dort nichts.' in text
    assert 'ältere Markierung' not in text
    # sieht keine Quelle etwas, ist es eine ältere Markierung
    leer = herkunft_text(herkunft(stelle, karte=[], nah={'links': [], 'rechts': []}, laser=[]))
    assert 'keine Quelle sieht dort jetzt etwas' in leer and 'ab 0,45 m' in leer
    # Karte belegt
    karte = herkunft_text(herkunft(stelle, karte=[(0.59, 0.09)], nah=None, laser=None))
    assert 'Karte (SLAM) belegt' in karte and 'Laser nicht empfangen' in karte
    # ohne Nahsensoren stammt die Kostenkarte nur aus der Karte: dann ist es ein Widerspruch
    ohne = herkunft_text(herkunft(stelle, karte=[], nah=None, laser=[]))
    assert 'Prüfung widersprüchlich' in ohne and 'ab 0,45 m' not in ohne


def test_nahsensoren_im_fahrstreifen_in_einem_satz():
    text = nah_text({'links': [(0.60, 0.09, 0.21), (0.62, 0.10, 0.25), (0.60, 0.40, 0.3)],
                     'rechts': None})
    assert text == ('Nahsensoren im Fahrstreifen: links 2 Punkt(e), der nächste 0.27 m vor der '
                    'Vorderkante (33 cm vor dem Gehäuse), 0.09 m links der Mitte, Höhe 21 bis 25 '
                    'cm über dem Boden; rechts nicht empfangen.')
    assert nah_text(None) == 'Nahsensoren im Fahrstreifen: nicht empfangen.'
    assert nah_text({'links': [], 'rechts': []}).endswith('links nichts; rechts nichts.')


# --- KI-F5: eine Türkante falsch, Achse aus der Wand; selbst entscheiden ------

from fahrziel_senden import ENTSCHEIDUNG_TEXT, entscheidung, vorschlag  # noqa: E402
from lotse.fahrziel import achse_text, tuerachse  # noqa: E402


def kif5_messung():
    """Die Kanten aus dem Bericht KI-F5 (23.11.2026), dazu die Wand neben der Tür.

    Am 22.11. stand Amadeus am selben Platz; die linke Kante lag auf 2 cm
    genauso, die rechte 7 cm weiter weg. Die Wand liegt quer vor ihm wie am
    22.11. (dort: Tür 1° gedreht).
    """
    def polar(w, r):
        return (r * math.cos(math.radians(w)), r * math.sin(math.radians(w)))
    rechts, links = polar(-10.0, 1.83), polar(13.1, 1.95)
    wand = [(1.89, -0.40 - 0.02 * i) for i in range(50)]           # rechts der Tür
    wand += [(1.89, 0.46 + 0.02 * i) for i in range(50)]           # links der Tür
    return (rechts, links), wand


def test_kif5_eine_kante_kippt_die_achse_die_wand_nicht():
    pfosten, wand = kif5_messung()
    # nur aus den Kanten: 7° gekippt, „30 cm daneben“ – so meldete es das Werkzeug
    nur_kanten = aufstellung(pfosten)
    assert nur_kanten['seitlich_m'] == pytest.approx(-0.296, abs=0.005)
    assert nur_kanten['winkel_grad'] == pytest.approx(-7.3, abs=0.2)
    assert any('nach links versetzen' in h for h in aufstellung_hinweise(nur_kanten))
    # aus der Wand: er steht mittig, wie Christopher sagte
    achse = tuerachse(pfosten, wand)
    assert achse['quelle'] == 'wand' and achse['punkte'] >= 12
    lage = aufstellung(pfosten, achse=achse['normal'])
    assert abs(lage['seitlich_m']) < 0.08 and abs(lage['winkel_grad']) < 1.0
    assert aufstellung_hinweise(lage) == []
    assert achse_text(achse).startswith('Türachse aus der Wand neben der Tür (')
    # die gerade Linie ist dann kaum schräg und geht durch die Türmitte
    linie = gerade_linie(pfosten, hinter_m=0.45, achse=achse['normal'])
    assert len(linie) == 2 and abs(linie[-1][1]) < 0.15


def test_ohne_wand_bleibt_es_bei_den_kanten():
    pfosten, _ = kif5_messung()
    achse = tuerachse(pfosten, [])
    assert achse['quelle'] == 'kanten'
    assert aufstellung(pfosten, achse=achse['normal']) == pytest.approx(aufstellung(pfosten))
    assert 'nur aus den zwei Türkanten' in achse_text(achse)


def test_entscheidung_zur_tuer():
    assert entscheidung(True, True, True) == 'durchfahrt'
    assert entscheidung(True, True, False) == 'durchfahrt'
    assert entscheidung(False, True, True) == 'anfahrt'
    assert entscheidung(False, False, True) == 'anfahrt'
    assert entscheidung(False, True, False) == 'nichts'
    # steht er passend, aber die Linie ist nicht frei, hilft keine Anfahrt
    assert entscheidung(True, False, True) == 'nichts'


def test_durch_eine_oeffnung_mit_geschaetztem_pfosten_nie_gleich_hindurch():
    """Bewertung nach KI-F9, §8: Schluss „lot“ heißt, der zweite Pfosten ist nur
    geschätzt. Dann höchstens erst davor und neu messen, nie gleich hindurch."""
    assert entscheidung(True, True, True, geschaetzt=True) == 'nichts'
    assert entscheidung(False, True, True, geschaetzt=True) == 'anfahrt'
    assert entscheidung(False, True, False, geschaetzt=True) == 'nichts'
    assert entscheidung(True, True, True, geschaetzt=False) == 'durchfahrt'
    assert ENTSCHEIDUNG_TEXT['anfahrt'].startswith('Entscheidung: Anfahrt')


def test_nur_geschaetzt_heisst_schluss_lot():
    from fahrziel_senden import nur_geschaetzt
    lot = Oeffnung(1, 0.85, (2.0, 0.0), ((2.0, -0.4), (2.0, 0.4)), 0.0, 2.0, 1.5, True,
                   schluss='lot')
    assert nur_geschaetzt(lot)
    for schluss in ('sprung', 'linie', 'blatt'):
        o = Oeffnung(1, 0.85, (2.0, 0.0), ((2.0, -0.4), (2.0, 0.4)), 0.0, 2.0, 1.5, True,
                     schluss=schluss)
        assert not nur_geschaetzt(o), schluss


def test_jede_stelle_mit_durchfahrt_fragt_nach_dem_lot():
    """Gegenprüfung Schritt 3: Die Regel gilt nur, wenn jede Stelle, die eine
    Durchfahrt plant oder sendet, sie auch abfragt. Gezählt im Quelltext von
    ``main``: Entscheidung von ``--zur-tuer``, Durchfahrt nach der Anfahrt,
    ``--tuer`` und ``--tuer --nur-messen``. Wer eine davon entfernt, sieht
    diesen Test fehlschlagen."""
    import ast
    import inspect

    import fahrziel_senden
    quelle = inspect.getsource(fahrziel_senden.main)
    aufrufe = [k for k in ast.walk(ast.parse(quelle)) if isinstance(k, ast.Call)
               and getattr(k.func, 'id', None) == 'nur_geschaetzt']
    assert len(aufrufe) == 4
    # und niemand fragt am Baustein vorbei direkt nach dem Schluss
    assert 'SCHLUSS_LOT' not in quelle
    funktionen = {k.name: k for k in ast.walk(ast.parse(quelle))
                  if isinstance(k, ast.FunctionDef)}
    for name in ('plan_zeilen', 'durchfahrt_nach_anfahrt'):
        assert any(isinstance(k, ast.Call) and getattr(k.func, 'id', None) == 'nur_geschaetzt'
                   for k in ast.walk(funktionen[name])), name


def test_vorschlag_ist_die_tiefste_tuerbreite_oeffnung():
    tuer = Oeffnung(1, 0.77, (1.85, 0.06), ((1.8, -0.3), (1.9, 0.4)), 2.0, 1.85, 1.62, True)
    luecke = Oeffnung(2, 0.82, (1.0, -1.0), ((0.6, -1.0), (1.4, -0.9)), -43.0, 1.43, 0.67, True)
    assert vorschlag([luecke, tuer]) is tuer
    assert vorschlag([]) is None


# ------------------------------- Ein Ablauf: Anfahrt und Durchfahrt (KI-F8) -------------

def test_grenzen_vom_28_11():
    """Projektinhaber nach KI-F11: Streifen des Halts 0,255 m, 2 cm Laser/Karte, 2,5 cm Reserve.

    Drehen wie nach KI-F7 (23.11.): 0,355 m plus 1,5 cm.
    """
    assert FREI_NEBEN_DER_LINIE_M == pytest.approx(0.30)
    assert FREI_NEBEN_DER_LINIE_M >= streifen_halb() + 0.02 + 0.025 - 1e-9
    assert DREHKREIS_M == pytest.approx(0.37)
    assert math.hypot(0.27, 0.23) < DREHKREIS_M


def test_fahrziel_mit_folgeziel_und_ende():
    mit = json.loads(botschaft([(1.0, 0.0)], kennung='a', quelle='mensch', zeit_s=5.0,
                               weiter=True))
    assert mit['weiter'] is True
    ohne = json.loads(botschaft([(1.0, 0.0)], kennung='a', quelle='mensch', zeit_s=5.0))
    assert 'weiter' not in ohne
    ende = json.loads(ende_botschaft(kennung='e', quelle='mensch', zeit_s=7.0))
    assert ende == {'ende': True, 'kennung': 'e', 'quelle': 'mensch', 'frame': 'map',
                    'zeit_s': 7.0}
    with pytest.raises(ValueError):
        ende_botschaft(kennung='e', quelle='regel', zeit_s=7.0)


def test_die_tuer_wird_nach_der_anfahrt_wiedergefunden_und_die_achse_mitgenommen():
    # erste Messung: Tür 2,5 m voraus, 1 m rechts, Achse aus der Wand (schräg 10°)
    pose1 = (1.0, 2.0, 0.3)
    pfosten1 = ((2.5, -1.4), (2.5, -0.6))
    n = (math.cos(math.radians(10)), math.sin(math.radians(10)))
    gemerkt = tuer_merken(pfosten1, {'normal': n, 'quelle': 'wand', 'punkte': 30,
                                     'laenge_m': 1.2}, pose1)
    # Mitte in der Karte
    c, s = math.cos(0.3), math.sin(0.3)
    assert gemerkt['mitte'] == pytest.approx((1.0 + c * 2.5 - s * -1.0, 2.0 + s * 2.5 + c * -1.0))

    # nach der Anfahrt steht er woanders und anders gedreht
    pose2 = (2.2, 1.0, -0.4)
    mitte2 = (lambda dx, dy: (math.cos(-0.4) * dx + math.sin(-0.4) * dy,
                              -math.sin(-0.4) * dx + math.cos(-0.4) * dy))(
        gemerkt['mitte'][0] - pose2[0], gemerkt['mitte'][1] - pose2[1])
    tuer = Oeffnung(3, 0.78, mitte2, ((mitte2[0], mitte2[1] - 0.39),
                                      (mitte2[0], mitte2[1] + 0.39)), 1.5, 1.6, 1.5, True)
    andere = Oeffnung(4, 0.80, (mitte2[0], mitte2[1] + 1.5),
                      ((mitte2[0], mitte2[1] + 1.1), (mitte2[0], mitte2[1] + 1.9)),
                      1.5, 1.6, 1.5, True)
    assert wiederfinden([andere, tuer], gemerkt, pose2) is tuer
    assert wiederfinden([andere], gemerkt, pose2) is None

    # die Achse zeigt in der Karte weiter in dieselbe Richtung
    achse = achse_aus_karte(gemerkt, pose2)
    assert achse['quelle'] == 'karte'
    winkel_karte = math.atan2(gemerkt['normal'][1], gemerkt['normal'][0])
    assert math.atan2(achse['normal'][1], achse['normal'][0]) == pytest.approx(
        winkel_karte - pose2[2])
    assert winkel_karte == pytest.approx(math.radians(10) + 0.3)
    assert 'gemessen vor der Anfahrt (30 Laserpunkte über 1.20 m)' in achse_text(achse)


# ------------------- Tür hinter dem offenen Türblatt (Blattseite, 23.11.2026) ----------

from fahrziel_senden import richtung_passt, tuer_aus_blatt  # noqa: E402
from lotse.fahrziel import blatt_text, gerade_stuecke, tuer_hinter_blatt  # noqa: E402


def _kasten(x0, x1, y0, y1):
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)),
            ((x0, y1), (x0, y0))]


def _laborwelt(blatt=True):
    """Laborraum der Simulation: Tür in der Wand x = 4,3 bei y = 1,6 bis 2,4,
    Scharnier oben, Blatt 0,90 m lang und 85° offen in den Raum, dazu Möbel."""
    s = [((0, 0), (4.3, 0)), ((0, 4.3), (4.3, 4.3)), ((0, 0), (0, 4.3)),
         ((4.3, 0), (4.3, 1.6)), ((4.3, 2.4), (4.3, 4.3)),
         ((5.85, 0), (5.85, 4.3)), ((4.3, 0.2), (5.85, 0.2)), ((4.3, 4.2), (5.85, 4.2))]
    s += _kasten(0, 0.4, 0.6, 2.2) + _kasten(1.3, 3.0, 3.65, 4.3) + _kasten(3.3, 4.3, 0, 0.45)
    if blatt:
        w = math.radians(85)
        d = (-math.sin(w), -math.cos(w))
        a = (4.3, 2.416)
        b = (a[0] + 0.9 * d[0], a[1] + 0.9 * d[1])
        n = (-d[1] * 0.02, d[0] * 0.02)
        s += [((a[0] + n[0], a[1] + n[1]), (b[0] + n[0], b[1] + n[1])),
              ((a[0] - n[0], a[1] - n[1]), (b[0] - n[0], b[1] - n[1])),
              ((b[0] + n[0], b[1] + n[1]), (b[0] - n[0], b[1] - n[1]))]
    return s


def _laserbild(segmente, pose, schritt_grad=0.5, rauschen_m=0.01, saat=1):
    """Was der Laser vom Standplatz ``pose`` sieht: Punkte im Standpunktrahmen."""
    import numpy as np
    zufall = np.random.default_rng(saat)
    x, y, gier = pose
    punkte = []
    for k in range(int(360 / schritt_grad)):
        w = math.radians(-180 + k * schritt_grad)
        dx, dy = math.cos(gier + w), math.sin(gier + w)
        naechste = math.inf
        for (ax, ay), (bx, by) in segmente:
            ex, ey = bx - ax, by - ay
            nenner = dx * ey - dy * ex
            if abs(nenner) < 1e-12:
                continue
            t = ((ax - x) * ey - (ay - y) * ex) / nenner
            u = ((ax - x) * dy - (ay - y) * dx) / nenner
            if t > 0.05 and 0.0 <= u <= 1.0:
                naechste = min(naechste, t)
        if naechste < 12.0:
            r = naechste + zufall.normal(0.0, rauschen_m)
            punkte.append((r * math.cos(w), r * math.sin(w)))
    return punkte


def _in_der_welt(q, pose):
    x, y, gier = pose
    c, s = math.cos(gier), math.sin(gier)
    return (x + c * q[0] - s * q[1], y + s * q[0] + c * q[1])


def test_gerade_stuecke_teilen_an_ecken_und_nicht_am_rauschen():
    # eine Ecke: 1 m Wand, dann 0,8 m senkrecht dazu, 1 cm Rauschen
    import numpy as np
    zufall = np.random.default_rng(3)
    wand = [(2.0, -0.5 + 0.02 * i) for i in range(50)]
    blatt = [(2.0 - 0.02 * i, 0.5) for i in range(1, 41)]
    punkte = [(px + zufall.normal(0, 0.01), py + zufall.normal(0, 0.01))
              for px, py in wand + blatt]
    stuecke = [s for s in gerade_stuecke(punkte) if s['laenge_m'] > 0.3]
    assert [round(s['laenge_m'], 1) for s in stuecke] == [1.0, 0.8]


@pytest.mark.parametrize('pose', [(2.6, 3.1, -0.9), (3.0, 3.3, -0.3), (2.2, 2.9, -0.5),
                                  (3.6, 3.4, -1.4), (1.0, 3.0, -0.5)])
def test_von_der_blattseite_wird_die_tuer_aus_blatt_und_wand_geschaetzt(pose):
    fund = tuer_hinter_blatt(_laserbild(_laborwelt(), pose))
    assert fund is not None
    scharnier, fern = (_in_der_welt(q, pose) for q in fund['pfosten'])
    assert scharnier == pytest.approx((4.3, 2.44), abs=0.03)
    assert fern[0] == pytest.approx(4.3, abs=0.03)
    mitte_y = 0.5 * (scharnier[1] + fern[1])
    assert mitte_y == pytest.approx(2.0, abs=0.06)          # echte Mitte der Tür
    assert fund['winkel_grad'] == pytest.approx(85, abs=3)
    assert 'die Öffnung dahinter verdeckt es' in blatt_text(fund)


@pytest.mark.parametrize('pose', [(2.2, 1.0, 1.0), (2.45, 2.0, 0.0), (3.0, 1.2, 0.5),
                                  (1.5, 2.0, 0.0), (2.0, 0.9, 0.3), (3.5, 1.0, 0.8)])
def test_ohne_blick_auf_die_blattrueckseite_wird_nichts_geschaetzt(pose):
    """Von vorn oder von der anderen Seite: kein Fund (Schrank, Werkbank und
    Raumecken gelten nicht als Blatt)."""
    assert tuer_hinter_blatt(_laserbild(_laborwelt(), pose)) is None


def test_ohne_tuerblatt_wird_nichts_geschaetzt():
    for pose in [(2.6, 3.1, -0.9), (3.6, 3.4, -1.4)]:
        assert tuer_hinter_blatt(_laserbild(_laborwelt(blatt=False), pose)) is None


def test_die_geschaetzte_tuer_wird_eine_oeffnung_mit_achse_aus_der_wand():
    pose = (2.6, 3.1, -0.9)
    o, achse, _ = tuer_aus_blatt(_laserbild(_laborwelt(), pose), 7)
    assert o.nr == 7 and o.schluss == 'blatt_geschaetzt' and o.befahrbar
    assert 0.80 <= o.breite_m <= 0.95
    assert achse['quelle'] == 'wand'
    # die Achse steht senkrecht auf der Wand x = 4,3 (in der Welt: entlang x)
    nx, ny = achse['normal']
    c, s = math.cos(pose[2]), math.sin(pose[2])
    assert abs(c * nx - s * ny) == pytest.approx(1.0, abs=0.01)
    assert richtung_passt(o, o.richtung_grad + 8, 10) and not richtung_passt(o, 60.0, 10)
    # die Anfahrt vor diese Tür ist am Laserbild geprüft möglich
    weg = anfahrt(o.pfosten, _laserbild(_laborwelt(), pose))
    ende = _in_der_welt(weg['punkte'][-1], pose)
    assert ende[1] == pytest.approx(2.0, abs=0.08) and 2.1 <= ende[0] <= 2.8


# ------------------- Wahl der KI übernehmen (23.11.2026, abends) -------------------------

import fahrziel_senden  # noqa: E402
from fahrziel_senden import blatt_passt_zur_wahl, oeffnung_zur_wahl  # noqa: E402


def _o(nr, mitte, breite):
    mx, my = mitte
    return Oeffnung(nr=nr, breite_m=breite, mitte=(mx, my),
                    pfosten=((mx, my - breite / 2), (mx, my + breite / 2)),
                    richtung_grad=math.degrees(math.atan2(my, mx)),
                    entfernung_m=math.hypot(mx, my), tiefe_m=1.5, befahrbar=True)


def test_wahl_der_ki_findet_die_tuerbreite_oeffnung_an_ihrer_stelle():
    pose = (1.0, 2.0, 0.0)
    tuer, durchgang = _o(1, (2.0, 0.05), 0.80), _o(2, (1.5, 2.0), 1.20)
    o, abstand = oeffnung_zur_wahl([tuer, durchgang], [tuer], {'mitte': [3.0, 2.0]}, pose)
    assert o is tuer and abstand == pytest.approx(0.05, abs=1e-6)


def test_wahl_der_ki_auf_einer_nicht_tuerbreiten_oeffnung_wird_mit_mass_genannt():
    pose = (1.0, 2.0, 0.0)
    tuer, durchgang = _o(1, (2.0, 0.0), 0.80), _o(2, (1.5, 2.0), 1.20)
    with pytest.raises(ValueError, match='Öffnung 2 vermessen, 1.20 m breit – nicht türbreit'):
        oeffnung_zur_wahl([tuer, durchgang], [tuer], {'mitte': [2.5, 4.0]}, pose)
    with pytest.raises(ValueError, match='keine türbreite Öffnung vermessen'):
        oeffnung_zur_wahl([tuer, durchgang], [tuer], {'mitte': [1.0, -2.0]}, pose)


def test_geschaetzte_tuer_hinter_dem_blatt_passt_nur_zur_wahl_an_ihrer_stelle():
    pose = (2.6, 3.1, -0.9)                  # Karte = Welt der Laborsimulation
    o, _, _ = tuer_aus_blatt(_laserbild(_laborwelt(), pose), 7)
    assert blatt_passt_zur_wahl(o, {'mitte': [4.3, 2.0]}, pose)
    assert blatt_passt_zur_wahl(o, {'mitte': [4.25, 2.3]}, pose)
    assert not blatt_passt_zur_wahl(o, {'mitte': [0.4, 3.0]}, pose)
    assert not blatt_passt_zur_wahl(o, {'mitte': [4.3, 1.2]}, pose)


@pytest.mark.parametrize('argumente, grund', [
    (['--tuer', '--wahl', 'w.json'], '--wahl nur mit --zur-tuer'),
    (['--zur-tuer', '--wahl', 'w.json', '--nummer', '2'], '--wahl ersetzt --nummer'),
    (['--zur-tuer', '--wahl', 'w.json', '--richtung', '20'], '--wahl ersetzt --nummer'),
    (['--zur-tuer', '--wahl', 'w.json', '--quelle', 'mensch'], 'Quelle ki'),
    (['--ende', '--geradeaus', '0.5'], 'not allowed with argument'),
])
def test_wahl_und_ende_nur_in_sinnvoller_verbindung(argumente, grund, capsys):
    with pytest.raises(SystemExit) as ende:
        fahrziel_senden.main(argumente)
    assert ende.value.code == 2 and grund in capsys.readouterr().err


# --- Meldungen nach KI-F9 (Bewertung §3 und §4) -----------------------------

from lotse.fahrziel import (  # noqa: E402
    GEHAEUSE_VORN_M, VORDERKANTE_M, abweichung, lage_vom_roboter, stufe2_text, wiederfinden_stufen,
    wiederfinden_zeilen, zellen_um,
)


def test_kif9_2w2_die_stelle_lag_hinter_dem_ende_der_ersten_strecke():
    """Erst 1,35 m geradeaus, dann nach rechts; die Stelle 0,52 m hinter dem Wendepunkt."""
    daten, b, h, z, u = raster([(1.866, -0.135)])
    befund = belegt_auf_dem_weg(daten, b, h, z, u, (0.0, 0.0, 0.0), [(1.35, 0.0), (1.35, -0.45)])
    assert befund['strecke'] == 1 and befund['strecke_m'] == pytest.approx(1.35)
    assert befund['voraus_m'] - befund['strecke_m'] == pytest.approx(0.52, abs=0.006)
    text = weg_belegt_text(befund, 1.80)
    assert 'Die Stelle liegt nicht auf der Strecke, sondern 0.52 m hinter ihrem Ende' in text
    assert 'dort läge sie 0.25 m vor seinem Gehäuse und 0.19 m vor der gepolsterten' in text
    assert text.endswith('dort könnte der Nahbereichs-Halt des Erkunders anhalten.')
    assert VORDERKANTE_M - GEHAEUSE_VORN_M == pytest.approx(0.06)


def test_stelle_knapp_hinter_dem_ende_ohne_negative_abstaende():
    """Gegenprüfung 24.11.2026: 0,05 m hinter dem Ende ergab „-0.22 m vor seinem Gehäuse“."""
    daten, b, h, z, u = raster([(1.40, -0.10)])
    befund = belegt_auf_dem_weg(daten, b, h, z, u, (0.0, 0.0, 0.0), [(1.35, 0.0), (1.35, -0.45)])
    assert befund['voraus_m'] - befund['strecke_m'] == pytest.approx(0.05, abs=0.006)
    text = weg_belegt_text(befund, 1.80)
    assert ('Die Stelle liegt 0.05 m hinter dem Ende der Strecke, so nah, dass seine '
            'Vorderkante sie am Ende überfahren würde') in text
    assert 'nicht auf der Strecke' not in text and ' -0.' not in text


def test_bei_der_durchfahrt_liegt_die_stelle_hinter_dem_zwischenpunkt_auf_dem_weg():
    """Gegenprüfung 24.11.2026: Durchfahrt mit Zwischenpunkt, Strecke 2 geht geradeaus
    weiter. Die Stelle 0,45 m hinter dem Zwischenpunkt liegt auf Strecke 2, nicht neben
    einem Wendepunkt (dort dreht er sich gar nicht)."""
    punkte = [(0.6, 0.0), (2.4, 0.0)]                 # Zwischenpunkt, dann durch die Tür
    daten, b, h, z, u = raster([(1.05, 0.03)])
    befund = belegt_auf_dem_weg(daten, b, h, z, u, (0.0, 0.0, 0.0), punkte)
    assert befund['strecke'] == 1 and befund['folgestrecke'] == 2
    assert befund['auf_folgestrecke_m'] == pytest.approx(0.45, abs=0.006)
    text = weg_belegt_text(befund, 2.4)
    assert 'Die Stelle liegt auf Strecke 2, 0.45 m nach dem Zwischenpunkt, also auf dem Weg' \
        in text
    assert 'nicht auf der Strecke' not in text and 'dreht' not in text
    # knapp dahinter: Die Vorderkante überführe sie, und sie liegt auch auf Strecke 2
    daten, b, h, z, u = raster([(0.75, 0.0)])
    text = weg_belegt_text(belegt_auf_dem_weg(daten, b, h, z, u, (0.0, 0.0, 0.0), punkte), 2.4)
    assert 'so nah, dass seine Vorderkante sie am Ende überfahren würde; sie liegt auch auf ' \
           'Strecke 2, 0.1' in text and 'm nach dem Zwischenpunkt –' in text    # Zelle 0,755 m
    # nach rechts abbiegend (2w2) liegt die Stelle weiter nicht auf der Folgestrecke
    daten, b, h, z, u = raster([(1.866, -0.135)])
    befund = belegt_auf_dem_weg(daten, b, h, z, u, (0.0, 0.0, 0.0), [(1.35, 0.0), (1.35, -0.45)])
    assert 'folgestrecke' not in befund


def test_herkunft_ohne_karte_oder_laser_ist_offen_nicht_widerspruechlich():
    """Gegenprüfung 24.11.2026: „nicht empfangen“ zählte wie „frei“."""
    stelle = (0.58, 0.09)
    ohne_karte = herkunft_text(herkunft(stelle, karte=None, nah=None, laser=[]))
    assert 'Karte (SLAM) nicht empfangen: Herkunft offen' in ohne_karte
    assert 'widersprüchlich' not in ohne_karte
    ohne_laser = herkunft_text(herkunft(stelle, karte=[], nah=None, laser=None))
    assert ohne_laser.endswith('– Laser nicht empfangen: Herkunft offen.')
    beides = herkunft_text(herkunft(stelle, karte=None, nah={'links': [], 'rechts': []},
                                    laser=None))
    assert 'Karte (SLAM) und Laser nicht empfangen: Herkunft offen' in beides
    assert 'ältere Markierung' not in beides


def test_lage_einer_stelle_neben_oder_hinter_dem_roboter_in_worten():
    assert lage_vom_roboter(-0.236, 1.860) == (
        '1.86 m links von ihm, 0.24 m hinter seiner Antriebsmitte')
    assert lage_vom_roboter(0.10, -0.40) == '0.40 m rechts von ihm, 0.10 m vor seiner Antriebsmitte'
    assert lage_vom_roboter(0.58, 0.09).startswith('0.25 m vor der gepolsterten Vorderkante (31 cm')


def test_herkunft_fragt_die_karte_rings_um_die_stelle_ab_nicht_nur_davor():
    """KI-F9, 2w2: Die Karte war belegt, die alte Abfrage (Streifen voraus) sagte „frei“."""
    pose = (1.0, 0.5, math.radians(30.0))
    # Ort der Stelle 1,86 m links und 0,24 m hinter der Antriebsmitte, in der Karte
    c, s = math.cos(pose[2]), math.sin(pose[2])
    ort = (pose[0] + c * -0.24 - s * 1.86, pose[1] + s * -0.24 + c * 1.86)
    daten, b, h, z, u = raster([ort], breite=600, hoehe=600, ursprung=(-2.0, -1.0))
    zellen = zellen_um(daten, b, h, z, u, pose, (-0.24, 1.86))
    assert len(zellen) == 1 and zellen[0] == pytest.approx((-0.24, 1.86), abs=0.012)
    assert len(zellen_um(daten, b, h, z, u, pose, (-0.24, 1.40))) == 0     # 0,46 m daneben
    befund = herkunft((-0.24, 1.86), karte=zellen, nah=None, laser=[(-0.25, 1.85)])
    text = herkunft_text(befund)
    assert text.startswith('Herkunft der Stelle 1.86 m links von ihm, 0.24 m hinter seiner '
                           'Antriebsmitte: Karte (SLAM) belegt')
    assert 'Laser sieht dort etwas' in text and 'widersprüchlich' not in text
    # Rand des Rasters: keine Zellen, kein Fehler
    assert len(zellen_um(daten, b, h, z, u, (50.0, 50.0, 0.0), (0.0, 0.0))) == 0


def test_kif9_2w3_wiederfinden_nennt_wie_weit_die_tuer_daneben_lag():
    """Erste Messung schräg (29°), 0,87 m, „linie“; danach die Tür 0,36 m tiefer."""
    pose1 = (0.0, 0.0, 0.0)
    mitte1 = (2.203, 0.846)
    achse = -math.radians(8.38)
    n = (math.cos(achse), math.sin(achse))
    quer = (-n[1], n[0])
    pfosten1 = ((mitte1[0] + 0.435 * quer[0], mitte1[1] + 0.435 * quer[1]),
                (mitte1[0] - 0.435 * quer[0], mitte1[1] - 0.435 * quer[1]))
    gemerkt = tuer_merken(pfosten1, {'normal': n, 'quelle': 'wand', 'punkte': 28,
                                     'laenge_m': 0.45}, pose1, breite_m=0.87, schluss='linie')
    assert gemerkt['schraeg_grad'] == pytest.approx(29.4, abs=0.5)
    # nach der Anfahrt: 1,7 m vor der gemerkten Mitte auf der Achse, Blick entlang der Achse
    pose2 = (mitte1[0] - 1.7 * n[0], mitte1[1] - 1.7 * n[1], achse)
    # die echte Tür liegt 0,36 m tiefer (vom jetzigen Platz aus 2,06 m voraus)
    echt = Oeffnung(1, 0.77, (2.06, 0.0), ((2.06, 0.385), (2.06, -0.385)), 0.0, 2.06, 1.3, True,
                    schluss='sprung')
    a = abweichung(echt, gemerkt, pose2)
    assert a['tiefer_m'] == pytest.approx(0.36, abs=0.005)
    assert a['links_m'] == pytest.approx(0.0, abs=0.005)
    assert a['breiter_m'] == pytest.approx(-0.10, abs=0.005)
    assert wiederfinden([echt], gemerkt, pose2) is None          # Stufe 1 ist unverändert
    zeilen = wiederfinden_zeilen([echt], gemerkt, pose2)
    assert zeilen[0] == ('Wiederfinden: erwartet 1.70 m, +0° (erste Messung: 0.87 m breit, '
                         'Schluss linie, 29° schräg gesehen); Grenze 0.35 m, als einzige '
                         'türbreite Öffnung in der erwarteten Richtung (höchstens 10° daneben, '
                         'keine zweite in 30°, tiefer liegend) 0.50 m.')
    assert zeilen[1] == ('  Öffnung 1: 0.77 m breit, 2.06 m, +0°, Schluss sprung: 0.36 m tiefer, '
                         '0.00 m links, 0.10 m schmaler; Mitten 0.36 m auseinander, 0° neben der '
                         'erwarteten Richtung – passt als einzige in der Richtung, genommen '
                         '(Stufe 2).')
    assert wiederfinden_zeilen([], gemerkt, pose2)[1] == '  keine türbreite Öffnung neu vermessen.'
    # seit KI-F10: Stufe 2 findet sie, mit Ansage
    fund = wiederfinden_stufen([echt], gemerkt, pose2)
    assert fund['oeffnung'] is echt and fund['stufe'] == 2
    assert fund['abstand_m'] == pytest.approx(0.36, abs=0.005)
    assert stufe2_text(fund) == (
        'Wiedergefunden in Stufe 2: Öffnung 1 ist die einzige türbreite Öffnung in der '
        'erwarteten Richtung (0° daneben); ihre Mitte liegt 0.36 m neben der gemerkten, mehr '
        'als 0.35 m, aber höchstens 0.50 m. Es zählt die Messung von vorn.')


# ------------- KI-F10: Durchfahrt in der Mitte des freien Raums (28.11.2026) -------------

def kif11_lauf2(blatt_grad=81.3, *, abstand=1.74, seitlich=-0.03, dreh_grad=11.0,
                halb=0.385, blatt_m=0.85, nach_innen_m=0.0):
    """Die Lage nach der Anfahrt in KI-F11, Lauf 2, aus den Maßen des Berichts.

    Tür 0,77 m breit, 1,74 m vor der Türlinie, Amadeus 0,03 m rechts der
    Türmitte, Tür 11° links der Blickrichtung. Das Türblatt steht am linken
    Pfosten 0,85 m in den Raum, um ``blatt_grad`` zur Türöffnung: So lässt
    die gerade Linie durch die Türmitte links 0,27 m, rechts 0,39 m frei
    (Bericht: 0,27 und 0,39). ``nach_innen_m`` rückt das Blatt zur Türmitte
    (Karte statt Laser). Rückgabe: Pfosten (rechts, links), Blatt, Wand,
    Türachse.
    """
    a = math.radians(dreh_grad)
    n = (math.cos(a), math.sin(a))
    q = (-math.sin(a), math.cos(a))
    mitte = (abstand * n[0] - seitlich * q[0], abstand * n[1] - seitlich * q[1])
    links = (mitte[0] + halb * q[0], mitte[1] + halb * q[1])
    rechts = (mitte[0] - halb * q[0], mitte[1] - halb * q[1])
    w = math.radians(blatt_grad)
    r = (-math.sin(w) * n[0] - math.cos(w) * q[0], -math.sin(w) * n[1] - math.cos(w) * q[1])
    blatt = [(links[0] + blatt_m * k / 40 * r[0] - nach_innen_m * q[0],
              links[1] + blatt_m * k / 40 * r[1] - nach_innen_m * q[1]) for k in range(41)]
    wand = ([(rechts[0] - 0.02 * i * q[0], rechts[1] - 0.02 * i * q[1]) for i in range(40)]
            + [(links[0] + 0.02 * i * q[0], links[1] + 0.02 * i * q[1]) for i in range(40)])
    return (rechts, links), blatt, wand, n


def test_kif11_lauf2_die_alte_linie_liess_links_027_die_neue_liegt_mittig():
    pfosten, blatt, wand, achse = kif11_lauf2()
    alt = freiraum(blatt + wand, gerade_linie(pfosten, hinter_m=0.45, achse=achse)[-1])
    assert alt['links_m'] == pytest.approx(0.27, abs=0.005)
    assert alt['rechts_m'] == pytest.approx(0.385, abs=0.005)
    assert alt['links_m'] < FREI_NEBEN_DER_LINIE_M            # heute: nicht gesendet
    # so, wie der Erkunder sie fährt, blieben links sogar nur gut 0,25 m
    assert erkunder_frei(blatt + wand, gerade_linie(pfosten, hinter_m=0.45,
                                                    achse=achse))['links_m'] < 0.26
    linie = durchfahrt_linie(pfosten, blatt + wand, hinter_m=0.45, achse=achse)
    assert linie['passt'] is True and linie['art'] in ('parallel', 'schraeg')
    # der Punkt vor der Tür liegt rechts, weg vom Blatt; dort richtet er sich neu aus
    assert linie['punkt_seitlich_m'] <= -0.04 and abs(linie['versatz_m']) <= 0.08
    assert linie['frei']['links_m'] >= 0.31 and linie['frei']['rechts_m'] >= 0.31
    assert abs(linie['frei']['links_m'] - linie['frei']['rechts_m']) < 0.02
    assert linie['knick_grad'] <= 20.0
    # auch auf dem Weg, den der Erkunder fährt
    assert min(erkunder_frei(blatt + wand, linie['punkte'])[s] for s in ('links_m', 'rechts_m')) \
        >= 0.30
    # zwei Punkte: 1,2 m vor der Türlinie, dann parallel zur Achse 0,45 m hindurch
    (vx, vy), (ex, ey) = linie['punkte']
    mx, my = 0.5 * (pfosten[0][0] + pfosten[1][0]), 0.5 * (pfosten[0][1] + pfosten[1][1])
    assert (mx - vx) * achse[0] + (my - vy) * achse[1] == pytest.approx(1.2)
    assert (ex - mx) * achse[0] + (ey - my) * achse[1] == pytest.approx(0.45)
    quer = abs((ex - vx) * achse[1] - (ey - vy) * achse[0])
    laengs = (ex - vx) * achse[0] + (ey - vy) * achse[1]
    assert math.degrees(math.atan2(quer, laengs)) <= 10.0         # höchstens 10° zur Achse
    assert pruefe_grenzen(linie['punkte'], (0.0, 0.0)) < 2.5


def test_kif11_lauf2_mit_2_cm_karte_naeher_haelt_er_an_der_alten_linie_nicht_an_der_neuen():
    """Wie am 28.11.: in der Karte liegt die Blattkante 2 cm näher als im Laserbild."""
    pfosten, blatt, wand, achse = kif11_lauf2()
    _, blatt_karte, _, _ = kif11_lauf2(nach_innen_m=0.02)
    daten, b, h, z, u = raster(blatt_karte + wand, breite=400, hoehe=300,
                               ursprung=(-0.5, -1.0))
    pose = (0.0, 0.0, 0.0)
    alt = [im_kartenrahmen(q, pose) for q in gerade_linie(pfosten, hinter_m=0.45, achse=achse)]
    befund = belegt_auf_dem_weg(daten, b, h, z, u, pose, alt)
    assert befund is not None and 0.24 <= befund['seitlich_m'] <= 0.255
    neu = gerade_durch_die_tuer(pfosten, pose, hindernisse=blatt + wand, hinter_m=0.45,
                                achse=achse)
    assert belegt_auf_dem_weg(daten, b, h, z, u, pose, neu) is None
    # und auf dem Weg, den der Erkunder zu diesen Punkten wirklich fährt
    gefahren = [s['nach'] for s in erkunder_weg(neu, start=pose) if s['art'] == 'fahren']
    assert belegt_auf_dem_weg(daten, b, h, z, u, pose, gefahren) is None


def test_geprueft_und_gesendet_wird_dieselbe_linie():
    pfosten, blatt, wand, achse = kif11_lauf2()
    pose = (3.0, -1.0, 0.7)
    linie = durchfahrt_linie(pfosten, blatt + wand, hinter_m=0.45, achse=achse)
    gesendet = gerade_durch_die_tuer(pfosten, pose, hindernisse=blatt + wand, hinter_m=0.45,
                                     achse=achse)
    assert gesendet == [pytest.approx(im_kartenrahmen(q, pose)) for q in linie['punkte']]
    o = Oeffnung(1, 0.77, (1.70, 0.36), pfosten, 12.0, 1.74, 1.6, True)
    text, passt = weg_text(o, blatt + wand, 1.2, 0.45, {'normal': achse})
    assert passt is True
    assert re.match(r'Fahrlinie in der Mitte des freien Raums: zum Punkt 1[.]20 m vor der '
                    r'Tür( und 0[.]\d\d m rechts der Türmitte)? [(]\d+° zur Türachse[)], dann ',
                    text)
    assert text.endswith('(nötig 0.30 m) – Weg passt.')


def test_ohne_hindernisse_bleibt_es_die_gerade_linie_durch_die_tuermitte():
    pfosten = ((2.0, -0.325), (2.0, 0.525))           # Türmitte 0,10 m links
    linie = durchfahrt_linie(pfosten, [], hinter_m=0.45)
    assert linie['art'] == 'gerade' and linie['versatz_m'] == 0.0
    assert linie['punkte'] == [pytest.approx(q) for q in gerade_linie(pfosten, hinter_m=0.45)]
    # nur die Pfosten: gleich gut (unter 2 mm Unterschied), also die gerade Linie
    pfosten_punkte = [pfosten[0], pfosten[1]]
    linie = durchfahrt_linie(pfosten, pfosten_punkte, hinter_m=0.45)
    assert abs(linie['versatz_m']) <= 0.03 and linie['passt'] is True


def test_der_versatz_bleibt_der_grenze_vom_pfosten_fern():
    # 0,66 m breit: mit 0,30 m je Seite höchstens 0,03 m neben die Mitte
    pfosten = ((2.0, -0.33), (2.0, 0.33))
    blatt = [(2.0 - 0.02 * k, 0.33 - 0.004 * k) for k in range(40)]   # ragt links herein
    linie = durchfahrt_linie(pfosten, blatt + list(pfosten), hinter_m=0.45)
    assert abs(linie['versatz_m']) <= 0.03 + 1e-9
    # 0,61 m breit: höchstens 5 mm daneben; mit einem Pfosten 2 cm hereinragend
    # (0,59 m frei) reicht es nirgends mehr
    eng = ((2.0, -0.305), (2.0, 0.305))
    linie = durchfahrt_linie(eng, list(eng), hinter_m=0.45)
    assert abs(linie['versatz_m']) <= 0.005 + 1e-9 and linie['passt'] is True
    linie = durchfahrt_linie(eng, [(2.0, -0.285), (2.0, 0.305)], hinter_m=0.45)
    assert linie['passt'] is False and linie['frei']['rechts_m'] < 0.30


def test_parallel_nur_mit_platz_zum_drehen_am_punkt_vor_der_tuer():
    # 0,20 m links der Türachse, 1,7 m vor der Tür: zum Punkt 1,2 m davor 22° bei
    # Versatz 0; mit Versatz bis 0,085 m nach links 13°; die gerade Linie ist
    # verboten (max_schraeg_grad 0), es bleibt nur die parallele.
    pfosten = ((1.7, -0.585), (1.7, 0.185))           # Türmitte 0,20 m rechts
    stuhl = [(0.5 + 0.05 * math.cos(k / 4), 0.1 + 0.05 * math.sin(k / 4))
             for k in range(26)]                    # 0,17 bis 0,23 m vom Punkt vor der Tür
    with pytest.raises(ValueError, match='zum Drehen am Punkt vor der Tür ist nicht genug Platz'):
        durchfahrt_linie(pfosten, stuhl, hinter_m=0.45, max_schraeg_grad=0.0)
    linie = durchfahrt_linie(pfosten, [], hinter_m=0.45, max_schraeg_grad=0.0)
    assert linie['art'] == 'parallel' and 10.0 < linie['knick_grad'] <= 20.0
    assert linie['drehkreis_m'] == math.inf


def test_zu_schraeg_zum_punkt_vor_der_tuer():
    pfosten = ((1.7, -0.785), (1.7, -0.015))          # Türmitte 0,40 m rechts
    with pytest.raises(ValueError, match='schräg'):
        durchfahrt_linie(pfosten, [], hinter_m=0.45)


def test_die_zweite_strecke_wird_auch_ab_der_fruehen_ankunft_geprueft():
    """Der Erkunder meldet einen Punkt schon 0,10 m davor als erreicht."""
    pfosten = ((1.7, -0.555), (1.7, 0.295))           # Türmitte 0,13 m rechts
    # 0,32 m links der zweiten Strecke, 0,25 m hinter dem Punkt vor der Tür
    stelle = [(0.75, -0.13 + 0.32)]
    nur_parallel = dict(hinter_m=0.45, max_schraeg_grad=0.0, max_versatz_m=0.0)
    ab_punkt = durchfahrt_linie(pfosten, stelle, ankunft_m=0.0, **nur_parallel)
    assert ab_punkt['passt'] is True
    assert ANKUNFT_M == pytest.approx(0.10)
    frueh = durchfahrt_linie(pfosten, stelle, **nur_parallel)
    assert frueh['passt'] is False and frueh['frei']['links_m'] < 0.30


def test_ankunft_wie_im_erkunder():
    quelle = (Path(__file__).resolve().parents[2] / 'src' / 'explore' / 'explore'
              / 'explore_node.py').read_text(encoding='utf-8')
    assert "'stage_drive_arrive_tolerance_m', 0.10)" in quelle
    params = (Path(__file__).resolve().parents[2] / 'src' / 'explore' / 'config'
              / 'explore_params.yaml').read_text(encoding='utf-8')
    assert 'stage_drive_arrive_tolerance_m' not in params        # also der Vorgabewert
    assert 'portal_lidar_corridor_half_width_m: 0.25' in params


@pytest.mark.parametrize('zelle', [0.01, 0.05])
def test_streifen_wie_der_halt_des_erkunders(zelle):
    """Gegen ``obstacle_ahead_m`` aus dem Quelltext des Erkunders, Zelle für Zelle."""
    quelle = (Path(__file__).resolve().parents[2] / 'src' / 'explore' / 'explore'
              / 'stage_drive.py')
    namen = {}
    exec(compile(quelle.read_text(encoding='utf-8'), str(quelle), 'exec'), namen)
    import numpy as np
    # nur der Rand des Streifens: 0,20 bis 0,70 m voraus, ±0,35 m seitlich
    breite, hoehe = int(round(0.5 / zelle)), int(round(0.7 / zelle))
    ursprung = (0.20, -0.35)
    treffer = 0
    for i in range(breite * hoehe):
        daten = np.zeros(breite * hoehe, dtype=np.int8)
        daten[i] = 100
        erkunder = namen['obstacle_ahead_m'](
            daten, breite, hoehe, zelle, ursprung, (0.0, 0.0, 0.0),
            front_m=0.33, reach_m=0.25, half_width_m=0.25)
        werkzeug = zellen_im_streifen(daten, breite, hoehe, zelle, ursprung, (0.0, 0.0),
                                      0.0, von_m=0.33, bis_m=0.58)
        assert (erkunder is not None) == (len(werkzeug) > 0), i
        treffer += erkunder is not None
    assert 0 < treffer < breite * hoehe
    assert streifen_halb(zelle) == pytest.approx(0.25 + 0.5 * zelle)
    assert KOSTENKARTE_ZELLE_M == pytest.approx(0.01)


# ------------- KI-F10: Tür nach der Anfahrt in Stufen wiederfinden (28.11.2026) -------------

def nach_der_anfahrt(tiefer_m, links_m=0.0):
    """Gemerkte Tür (schräg gemessen) und eine neu vermessene, so weit daneben.

    Wie KI-F11, 2w: Amadeus steht 1,6 m vor der gemerkten Mitte auf der
    Achse, Blick entlang der Achse; die neue Messung liegt ``tiefer_m``
    weiter weg und ``links_m`` links davon.
    """
    pose1 = (0.0, 0.0, 0.0)
    n = (math.cos(math.radians(-8.0)), math.sin(math.radians(-8.0)))
    quer = (-n[1], n[0])
    mitte1 = (2.2, 0.85)
    pfosten1 = ((mitte1[0] + 0.42 * quer[0], mitte1[1] + 0.42 * quer[1]),
                (mitte1[0] - 0.42 * quer[0], mitte1[1] - 0.42 * quer[1]))
    gemerkt = tuer_merken(pfosten1, {'normal': n, 'quelle': 'wand', 'punkte': 66,
                                     'laenge_m': 1.15}, pose1, breite_m=0.85, schluss='linie')
    pose2 = (mitte1[0] - 1.6 * n[0], mitte1[1] - 1.6 * n[1], math.radians(-8.0))
    x, y = 1.6 + tiefer_m, links_m
    return gemerkt, pose2, (x, y)


def tuer_bei(nr, mitte, breite=0.77):
    x, y = mitte
    return Oeffnung(nr, breite, mitte, ((x, y + 0.5 * breite), (x, y - 0.5 * breite)),
                    math.degrees(math.atan2(y, x)), math.hypot(x, y), 1.3, True,
                    schluss='sprung')


@pytest.mark.parametrize('tiefer, links', [(0.36, 0.10), (0.37, 0.06), (0.38, 0.10)])
def test_kif11_die_echte_tuer_wird_in_stufe_2_wiedergefunden(tiefer, links):
    """2w, 2w4, 2w5: 0,37 bis 0,39 m daneben, 2 bis 3° neben der erwarteten Richtung."""
    gemerkt, pose2, mitte = nach_der_anfahrt(tiefer, links)
    echt = tuer_bei(1, mitte)
    assert wiederfinden([echt], gemerkt, pose2) is None
    fund = wiederfinden_stufen([echt], gemerkt, pose2)
    assert fund['oeffnung'] is echt and fund['stufe'] == 2
    assert 0.35 < fund['abstand_m'] <= 0.40 and fund['daneben_grad'] < 4.0


def test_stufe_1_bleibt_wie_sie_war():
    gemerkt, pose2, mitte = nach_der_anfahrt(0.08, 0.01)
    echt = tuer_bei(1, mitte)
    fund = wiederfinden_stufen([echt], gemerkt, pose2)
    assert fund['oeffnung'] is echt and fund['stufe'] == 1
    # auch neben einer zweiten Öffnung in der Richtung: Stufe 1 entscheidet wie bisher
    zweite = tuer_bei(2, (mitte[0] + 0.2, mitte[1] + 0.5))
    assert wiederfinden_stufen([zweite, echt], gemerkt, pose2)['oeffnung'] is echt


def test_stufe_2_nur_allein_in_der_richtung_nah_genug_und_nicht_zu_weit():
    gemerkt, pose2, mitte = nach_der_anfahrt(0.38, 0.10)
    echt = tuer_bei(1, mitte)
    # eine zweite türbreite Öffnung 20° daneben: nicht mehr die einzige
    w = math.radians(math.degrees(math.atan2(mitte[1], mitte[0])) + 20.0)
    zweite = tuer_bei(2, (2.0 * math.cos(w), 2.0 * math.sin(w)))
    fund = wiederfinden_stufen([echt, zweite], gemerkt, pose2)
    assert fund['oeffnung'] is None and fund['in_richtung'] == 2
    zeilen = wiederfinden_zeilen([echt, zweite], gemerkt, pose2)
    # die Meldung nennt den Grund, aus derselben Rechnung wie die Entscheidung
    assert zeilen[1].endswith('– nicht genommen: in der erwarteten Richtung liegt noch eine '
                              'türbreite Öffnung (Nr. 2).')
    assert 'die nächste, Öffnung 1, liegt 0.39 m daneben' in fund['grund']
    # eine 40° daneben stört nicht
    w = math.radians(math.degrees(math.atan2(mitte[1], mitte[0])) + 40.0)
    fern = tuer_bei(2, (2.0 * math.cos(w), 2.0 * math.sin(w)))
    assert wiederfinden_stufen([echt, fern], gemerkt, pose2)['stufe'] == 2
    # 0,52 m daneben: zu weit, auch allein
    gemerkt, pose2, mitte = nach_der_anfahrt(0.52, 0.0)
    assert wiederfinden_stufen([tuer_bei(1, mitte)], gemerkt, pose2)['oeffnung'] is None
    # 0,40 m daneben, aber 11° neben der Richtung (0,36 m seitlich): nicht
    gemerkt, pose2, mitte = nach_der_anfahrt(0.18, 0.36)
    fund = wiederfinden_stufen([tuer_bei(1, mitte)], gemerkt, pose2)
    assert fund['oeffnung'] is None


def test_nach_kurzer_anfahrt_rueckt_der_punkt_vor_der_tuer_naeher():
    """Simulation 28.11.: nach der Anfahrt 1,55 m vor der Tür; bis 1,2 m davor nur 0,35 m."""
    pfosten, blatt, wand, achse = kif11_lauf2(abstand=1.55, seitlich=0.01, dreh_grad=0.0)
    linie = durchfahrt_linie(pfosten, blatt + wand, hinter_m=0.45, achse=achse)
    assert linie['art'] in ('parallel', 'schraeg')
    assert linie['vor_m'] == pytest.approx(1.55 - 0.40)
    assert min(linie['frei']['links_m'], linie['frei']['rechts_m']) >= 0.30
    assert pruefe_grenzen(linie['punkte'], (0.0, 0.0)) < 2.5
    # aber nie näher als 1,0 m an die Türlinie (vor der Spitze eines offenen Blatts)
    pfosten, blatt, wand, achse = kif11_lauf2(abstand=1.35, seitlich=0.01, dreh_grad=0.0)
    linie = durchfahrt_linie(pfosten, blatt + wand, hinter_m=0.45, achse=achse)
    assert linie['art'] == 'gerade' and linie['vor_m'] is None


# ------ Gegenprüfung 28.11.2026: der Weg, den der Erkunder wirklich fährt ------

def _erkunder_quelltext():
    quelle = (Path(__file__).resolve().parents[2] / 'src' / 'explore' / 'explore'
              / 'stage_drive.py')
    namen = {}
    exec(compile(quelle.read_text(encoding='utf-8'), str(quelle), 'exec'), namen)
    return namen


def _wie_der_erkunder(namen, punkte, rest=0.0, start=(0.0, 0.0, 0.0)):
    """Die Etappenschleife aus explore_node.py mit next_stage aus dem Quelltext."""
    x, y, blick = start
    orte = []
    for punkt in punkte:
        for _ in range(60):
            schritt, wert = namen['next_stage'](
                (x, y, blick), punkt, arrive_tolerance_m=0.10, aim_min_distance_m=0.35,
                align_tolerance_rad=0.06, stage_max_m=0.50)
            if schritt == 'arrived':
                break
            if schritt == 'align':
                blick = blick + wert + rest
                continue
            x, y = x + wert * math.cos(blick), y + wert * math.sin(blick)
            orte.append((x, y))
    return orte


def test_die_nachbildung_faehrt_wie_next_stage_aus_dem_erkunder():
    namen = _erkunder_quelltext()
    import random
    zufall = random.Random(7)
    for _ in range(300):
        punkte = [(zufall.uniform(0.3, 2.5), zufall.uniform(-1.0, 1.0)) for _ in range(2)]
        start = (0.0, 0.0, zufall.uniform(-0.3, 0.3))
        for rest in (0.0, math.radians(1.0)):
            erwartet = _wie_der_erkunder(namen, punkte, rest, start)
            unsere = [s['nach'] for s in erkunder_weg(punkte, start=start, restfehler_rad=rest)
                      if s['art'] == 'fahren']
            assert unsere == [pytest.approx(q, abs=1e-9) for q in erwartet]


@pytest.mark.parametrize('halb', [0.36, 0.385])
@pytest.mark.parametrize('abstand', [1.55, 1.74])
@pytest.mark.parametrize('seitlich', [0.0, -0.05, -0.10])
@pytest.mark.parametrize('blatt_grad', [81.3, 88.0])
def test_was_das_werkzeug_sendet_faehrt_der_erkunder_ohne_halt(
        halb, abstand, seitlich, blatt_grad):
    """Befund der Gegenprüfung: gesendet bei 0,31 m, der Erkunder hielt am Pfosten.

    Lagen wie nach der Anfahrt (Blick entlang der Türachse). Für jede Linie, die
    das Werkzeug sendet, fährt hier der Erkunder (next_stage und
    obstacle_ahead_m aus seinem Quelltext, Rest beim Ausrichten 0 und ±1°) auf
    einer 1-cm-Kostenkarte aus denselben Laserpunkten und hält nicht an.
    """
    namen = _erkunder_quelltext()
    pfosten, blatt, wand, achse = kif11_lauf2(blatt_grad, abstand=abstand, seitlich=seitlich,
                                              dreh_grad=0.0, halb=halb)
    linie = durchfahrt_linie(pfosten, blatt + wand, hinter_m=0.45, achse=achse)
    if not linie['passt']:
        return
    daten, b, h, z, u = raster(blatt + wand, breite=400, hoehe=300, ursprung=(-0.5, -1.5))
    varianten = [(math.radians(g), f) for f in (1.0, 0.95)
                 for g in (0.0, 0.3, -0.3, 0.7, -0.7, 1.0, -1.0)]
    for rest, faktor in varianten:
        x, y, blick = 0.0, 0.0, 0.0
        for punkt in linie['punkte']:
            for _ in range(60):
                schritt, wert = namen['next_stage'](
                    (x, y, blick), punkt, arrive_tolerance_m=0.10, aim_min_distance_m=0.35,
                    align_tolerance_rad=0.06, stage_max_m=0.50)
                if schritt == 'arrived':
                    break
                if schritt == 'align':
                    blick += wert + rest
                    continue
                for k in range(0, 13):                       # alle 4 cm oder enger
                    lage = (x + faktor * wert * k / 12 * math.cos(blick),
                            y + faktor * wert * k / 12 * math.sin(blick), blick)
                    halt = namen['obstacle_ahead_m'](daten, b, h, z, u, lage, front_m=0.33,
                                                     reach_m=0.25, half_width_m=0.25)
                    assert halt is None, (rest, faktor, lage, halt, linie['art'])
                wert *= faktor                               # er kommt früher an
                x, y = x + wert * math.cos(blick), y + wert * math.sin(blick)


def test_stufe_2_nur_tiefer_und_kaum_seitlich_und_doppelt_vermessen_zaehlt_einmal():
    """Gegenprüfung 28.11.: eine Möbellücke 0,42 m VOR einer richtig gemerkten Tür
    wurde zur Tür; eine zweimal vermessene Tür sperrte Stufe 2."""
    # näher statt tiefer: nicht genommen
    gemerkt, pose2, mitte = nach_der_anfahrt(-0.42, 0.0)
    fund = wiederfinden_stufen([tuer_bei(1, mitte, 0.69)], gemerkt, pose2)
    assert fund['oeffnung'] is None
    assert fund['urteile'][0].startswith('nicht genommen: liegt nicht deutlich tiefer (-0.42 m')
    # tiefer, aber 0,25 m seitlich: nicht genommen
    gemerkt, pose2, mitte = nach_der_anfahrt(0.40, 0.25)
    fund = wiederfinden_stufen([tuer_bei(1, mitte)], gemerkt, pose2)
    assert fund['oeffnung'] is None and 'seitlich daneben' in fund['urteile'][0]
    # dieselbe Tür zweimal vermessen (Mitten 0,13 m auseinander): zählt als eine
    gemerkt, pose2, mitte = nach_der_anfahrt(0.38, 0.06)
    a = tuer_bei(1, (mitte[0], mitte[1]), 0.82)
    b = tuer_bei(2, (mitte[0], mitte[1] - 0.13), 0.83)
    fund = wiederfinden_stufen([a, b], gemerkt, pose2)
    assert fund['stufe'] == 2 and fund['oeffnung'] is a and fund['in_richtung'] == 1
    assert fund['urteile'][1].startswith('dieselbe Tür noch einmal vermessen (Mitten 0.13 m')
    # zwei in Stufe 1: die nähere, die andere mit eigenem Urteil
    gemerkt, pose2, mitte = nach_der_anfahrt(0.05, 0.0)
    nah = tuer_bei(1, mitte)
    auch = tuer_bei(2, (mitte[0] + 0.2, mitte[1] + 0.1))
    fund = wiederfinden_stufen([auch, nah], gemerkt, pose2)
    assert fund['oeffnung'] is nah and fund['urteile'] == [
        'passt auch, aber eine andere liegt näher', 'passt, genommen (Stufe 1)']

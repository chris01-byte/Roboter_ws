"""Planen ohne KI: Orte zuordnen, Erledigtes streichen, bei Unklarem fragen."""
import json
import unittest

from hilfe import versteht
from test_namensprobe import BETRIEB, EIGEN, FAMILIE, HAUS, KLEIN, anfrage, frage

from auftrag.planen import WOHIN, naechster_schritt
from auftrag.verstehen import lesen


def fahrt(schritt, raeume, raum, ergebnis='angekommen'):
    return {'schritt': schritt, 'art': 'fahre', 'raum_id': f'r{raeume.index(raum)}',
            'ergebnis': ergebnis, 'meldung': ''}


def schritt(raeume, auftrag, ziele, verlauf=(), standort=None, verlangt='fahren', aehnlich='',
            nebenbei=(), text=''):
    """Der nächste Schritt als 'Raumname' oder 'art: text'."""
    a = anfrage(raeume, auftrag, verlauf, f'r{raeume.index(standort)}' if standort else None)
    kurz = f'R{raeume.index(aehnlich) + 1}' if aehnlich else ''
    verstanden = lesen(json.dumps(versteht(*ziele, verlangt=verlangt, raum=kurz,
                                           nebenbei=nebenbei, text=text)), a)
    e = naechster_schritt(a, verstanden, 2)
    return a.raum(e.raum_id).name if e.art == 'fahre' else f'{e.art}: {e.text}'


def durchfahren(raeume, auftrag, ziele, standort=None, nebenbei=()):
    """Alle Fahrten des Auftrags, wenn jede gelingt."""
    verlauf, gefahren = [], []
    while len(gefahren) < 9:
        ziel = schritt(raeume, auftrag, ziele, verlauf, standort, nebenbei=nebenbei)
        if ':' in ziel:
            return gefahren, ziel
        gefahren.append(ziel)
        verlauf.append(fahrt(len(verlauf) + 1, raeume, ziel))
        standort = ziel
    return gefahren, 'hört nicht auf'


class PlanenTest(unittest.TestCase):
    def test_ein_auftrag_von_anfang_bis_ende(self):
        for auftrag, ziele, standort, erwartet in (
                ('Fahr ins Bad', ['Bad'], None, ['Bad']),
                ('In die Küche, aber vorher ins Bad', ['Bad', 'Küche'], 'Flur', ['Bad', 'Küche']),
                # Wo er schon steht, ist das erste Ziel erledigt, auch später noch.
                ('Küche, dann Bad', ['Küche', 'Bad'], 'Küche', ['Bad']),
                ('Küche, Bad, Küche', ['Küche', 'Bad', 'Küche'], 'Flur', ['Küche', 'Bad', 'Küche']),
                ('Küche, Bad, Küche', ['Küche', 'Bad', 'Küche'], 'Küche', ['Bad', 'Küche']),
                ('Einmal in jeden Raum', ['jeder Raum'], 'Flur', HAUS)):
            with self.subTest(auftrag=auftrag, standort=standort):
                self.assertEqual(durchfahren(HAUS, auftrag, ziele, standort),
                                 (erwartet, 'fertig: Alle genannten Räume sind erreicht.'))
        self.assertEqual(durchfahren(HAUS, 'Fahr in die Küche', ['Küche'], 'Küche')[0], [])
        self.assertEqual(durchfahren(FAMILIE, 'In beide Kinderzimmer', ['beide Kinderzimmer'])[0],
                         ['Kinderzimmer Mia', 'Kinderzimmer Ben'])

    def test_fehlt_ein_raum_wird_er_nicht_uebersprungen(self):
        self.assertEqual(
            schritt(HAUS, 'In die Garage und dann in die Küche', ['Garage', 'Küche']),
            'frage: Einen Raum „Garage“ gibt es nicht. ' + WOHIN)
        # Erst wenn er an der Reihe ist
        self.assertEqual(schritt(HAUS, 'In die Küche, dann in die Garage', ['Küche', 'Garage']),
                         'Küche')
        self.assertEqual(
            schritt(HAUS, 'In die Küche, dann in die Garage', ['Küche', 'Garage'],
                    [fahrt(1, HAUS, 'Küche')], 'Küche'),
            'frage: Einen Raum „Garage“ gibt es nicht. ' + WOHIN)

    def test_ein_aehnlicher_raum_wird_nur_vorgeschlagen(self):
        text = 'Meinst du „Gäste-WC“? Einen Raum „Gästezimmer“ gibt es nicht.'
        auftrag, ziele = 'Fahr ins Gästezimmer', ['Gästezimmer']
        self.assertEqual(schritt(FAMILIE, auftrag, ziele, aehnlich='Gäste-WC'), 'frage: ' + text)
        # „ja“: Er fährt hin, und danach ist der Auftrag erledigt.
        ja = [frage(text, 'ja')]
        self.assertEqual(schritt(FAMILIE, auftrag, ziele, ja, aehnlich='Gäste-WC'), 'Gäste-WC')
        self.assertEqual(
            schritt(FAMILIE, auftrag, ziele, ja + [fahrt(2, FAMILIE, 'Gäste-WC')], 'Gäste-WC'),
            'fertig: Alle genannten Räume sind erreicht.')
        # „nein“: Dieselbe Frage kommt nicht noch einmal.
        self.assertTrue(schritt(FAMILIE, auftrag, ziele, [frage(text, 'nein')],
                                aehnlich='Gäste-WC').startswith('geht_nicht: '))

    def test_alle_raeume(self):
        ohne_bad = [r for r in HAUS if r != 'Bad']
        for auftrag, ziele, erwartet in (
                ('Einmal in jeden Raum', ['jeder Raum'], HAUS),
                # Auch wenn das Modell sie selbst aufzählt oder gar nichts nennt
                ('Einmal in jeden Raum', HAUS[::-1], HAUS[::-1]),
                ('Fahr überall mal hin', [], HAUS),
                ('Einmal durch die ganze Wohnung', ['Wohnung'], HAUS),
                ('Fahr durch alle Räume, aber nicht so schnell', ['alle Räume'], HAUS),
                ('In jeden Raum, nur nicht ins Bad', ['jeder Raum'], ohne_bad),
                ('In alle Räume außer dem Bad', ['alle Räume außer dem Bad'], ohne_bad),
                ('In alle Räume außer natürlich dem Bad', ['alle Räume'], ohne_bad),
                ('In alle Räume, nur ins Bad nicht', ['alle Räume'], ohne_bad),
                ('In alle Räume außer dem Bad', ohne_bad, ohne_bad),
                ('Fahr in alle Räume und vergiss nicht das Bad', ['alle Räume'], HAUS),
                ('Erst ins Bad, dann in alle anderen Räume', ['Bad', 'alle anderen Räume'],
                 ['Bad'] + ohne_bad)):
            with self.subTest(auftrag=auftrag, ziele=ziele):
                self.assertEqual(durchfahren(HAUS, auftrag, ziele)[0], erwartet)
        self.assertEqual(durchfahren(HAUS, 'Im Bad ist geputzt, einmal durch jeden Raum',
                                     ['jeden Raum'], nebenbei=['Bad'])[0], ohne_bad)
        # Zählt sie als Nebensache auf, was der Auftrag gar nicht nennt, zählt das nicht.
        self.assertEqual(durchfahren(HAUS, 'Einmal in jeden Raum', ['jeden Raum'],
                                     nebenbei=['Bad', 'Flur'])[0], HAUS)
        # Was die KI als Nebensache erkennt, bleibt weg.
        self.assertEqual(
            durchfahren(HAUS, 'Das Baby schläft im Schlafzimmer, fahr in alle anderen Räume',
                        ['alle anderen Räume'], nebenbei=['Schlafzimmer'])[0],
            [r for r in HAUS if r != 'Schlafzimmer'])
        # Nennt das Modell nur den ausgenommenen Raum, wird gefragt statt gefahren.
        self.assertEqual(schritt(HAUS, 'In alle Räume außer dem Bad', ['Bad']),
                         'frage: Meinst du „Bad“? Dieser Name steht nicht in deinem Auftrag.')

    def test_alle_und_ueberall_nebenbei_ist_keine_rundfahrt(self):
        self.assertEqual(durchfahren(HAUS, 'Alle Zimmer außer dem Bad sind fertig, fahr jetzt ins '
                                     'Bad', ['Bad'])[0], ['Bad'])
        self.assertEqual(schritt(HAUS, 'Überall liegt Spielzeug, fahr in die Garage', ['Garage']),
                         'frage: Einen Raum „Garage“ gibt es nicht. ' + WOHIN)
        self.assertEqual(schritt(FAMILIE, 'Das ganze Haus schläft, fahr ins Gästezimmer',
                                 ['Gäste-WC']),
                         'frage: Meinst du „Gäste-WC“? Dieser Name steht nicht in deinem Auftrag.')
        # „alle Räume oben“ schließt die Küche unten nicht ein.
        self.assertEqual(schritt(['Küche', 'Flur oben'], 'In alle Räume oben',
                                 ['alle Räume oben'])[:5], 'frage')
        # Was fehlt, geht auch neben „alle Räume“ nicht unter.
        self.assertEqual(durchfahren(KLEIN, 'In jeden Raum und dann zur Ladestation',
                                     ['jeder Raum', 'Ladestation']),
                         (KLEIN, 'frage: Einen Raum „Ladestation“ gibt es nicht. ' + WOHIN))

    def test_was_das_modell_unterschiebt_zaehlt_nicht(self):
        # Es schreibt einen Namen aus der Liste statt der Worte des Nutzers.
        self.assertEqual(schritt(FAMILIE, 'Fahr ins Gästezimmer', ['Gäste-WC'])[:5], 'frage')
        self.assertEqual(schritt(FAMILIE, 'Fahr zu Mias Zimmer', ['Kinderzimmer Mia']),
                         'Kinderzimmer Mia')

    def test_mehrere_passen(self):
        text = 'Welchen Raum meinst du: „Bad oben“ oder „Bad unten“?'
        auftrag, ziele = 'Erst ins Bad, dann ins Lager', ['Bad', 'Lager']
        self.assertEqual(schritt(BETRIEB, auftrag, ziele), 'frage: ' + text)
        unten = [frage(text, 'das unten')]
        self.assertEqual(schritt(BETRIEB, auftrag, ziele, unten), 'Bad unten')
        self.assertEqual(schritt(BETRIEB, auftrag, ziele, unten + [fahrt(2, BETRIEB, 'Bad unten')],
                                 'Bad unten'), 'Lager')
        # Die Antwort gilt für das Bad, nicht für den Raum, der danach fehlt.
        auftrag, ziele = 'Erst ins Bad, dann auf den Balkon', ['Bad unten', 'Balkon']
        self.assertEqual(schritt(BETRIEB, auftrag, ziele, unten + [fahrt(2, BETRIEB, 'Bad unten')],
                                 'Bad unten'),
                         'frage: Einen Raum „Balkon“ gibt es nicht. ' + WOHIN)
        self.assertEqual(schritt(BETRIEB, 'Fahr als erstes ins Büro', ['Büro']),
                         'frage: Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?')
        self.assertEqual(schritt(EIGEN, 'Fahr in Zimmer drei', ['Zimmer drei']), 'Zimmer 3')

    def test_gescheitert_und_nichts_genannt(self):
        einmal = [fahrt(1, HAUS, 'Küche', 'fehlgeschlagen')]
        self.assertEqual(schritt(HAUS, 'Fahr in die Küche', ['Küche'], einmal), 'Küche')
        zweimal = einmal + [fahrt(2, HAUS, 'Küche', 'fehlgeschlagen')]
        self.assertEqual(schritt(HAUS, 'Fahr in die Küche', ['Küche'], zweimal),
                         'geht_nicht: Die Fahrt nach „Küche“ ist 2-mal gescheitert.')
        self.assertEqual(schritt(HAUS, 'Fahr mal los', []),
                         'frage: ' + WOHIN)
        self.assertEqual(schritt(HAUS, 'Fahr mal los', ['Bad'],
                                 [frage(WOHIN, 'ins Bad')]), 'Bad')

    def test_ein_ort_vom_modell_zerlegt(self):
        for raeume, auftrag, ziele, erwartet in (
                (['WC EG', 'WC OG', 'Küche'], 'Zum Klo im Erdgeschoss, dann in die Küche',
                 ['Klo', 'Erdgeschoss', 'Küche'], ['WC EG', 'Küche']),
                (['WC EG', 'Küche'], 'Runter zum Klo im Erdgeschoss', ['Klo', 'Erdgeschoss'],
                 ['WC EG']),
                (['Speisekammer', 'Omas Kammer'], 'fahr zu oma in die kammer', ['Oma', 'Kammer'],
                 ['Omas Kammer']),
                (BETRIEB, 'Ins Lager, dann nach oben ins Bad', ['Lager', 'oben', 'Bad'],
                 ['Lager', 'Bad oben']),
                # Hier sind es zwei Räume, auch wenn der eine Name im anderen steckt.
                (['Esszimmer', 'Wohn-/Esszimmer'], 'Ins Esszimmer und danach ins Wohn-/Esszimmer',
                 ['Esszimmer', 'Wohn-/Esszimmer'], ['Esszimmer', 'Wohn-/Esszimmer']),
                (['Bad', 'Bad oben'], 'Ins Bad oben und dann ins Bad', ['Bad oben', 'Bad'],
                 ['Bad oben', 'Bad']),
                # Hier ist es ein eigener Raum.
                (['Küche', 'Bad', 'Dachgeschoss'], 'In die Küche und ins Dachgeschoss',
                 ['Küche', 'Dachgeschoss'], ['Küche', 'Dachgeschoss'])):
            with self.subTest(auftrag=auftrag):
                self.assertEqual(durchfahren(raeume, auftrag, ziele),
                                 (erwartet, 'fertig: Alle genannten Räume sind erreicht.'))
        # Hier sind es wirklich zwei: Nach der zweiten Kammer wird gefragt.
        self.assertIn('Welchen Raum meinst du', durchfahren(
            ['Speisekammer', 'Omas Kammer'], 'Fahr zu Oma und dann in die Kammer',
            ['Oma', 'Kammer'])[1])
        # Was zu keinem Raum gehört, geht nicht still verloren.
        self.assertIn('„2“ gibt es nicht',
                      durchfahren(HAUS, 'In die Küche, dann in die 2', ['Küche', '2'])[1])

    def test_nur_fahren_fuehrt_zu_einer_fahrt(self):
        for text, erwartet in (('Ich kann nicht aufräumen.', 'Ich kann nicht aufräumen.'),
                               ('', 'Das kann Amadeus noch nicht.'),
                               ('Räum die Küche auf!', 'Das kann Amadeus noch nicht.'),
                               ('Ich kann Räume aufräumen.', 'Das kann Amadeus noch nicht.')):
            self.assertEqual(schritt(HAUS, 'Räum die Küche auf', ['Küche'], verlangt='anderes',
                                     text=text), 'geht_nicht: ' + erwartet)
        self.assertEqual(schritt(HAUS, 'Bleib, wo du bist', ['Küche'], verlangt='nichts')[:6],
                         'fertig')

    def test_nach_zwei_rueckfragen_ist_schluss(self):
        verlauf = [frage('Wohin?', 'na dahin', 1), frage('Wohin denn?', 'dahin eben', 2)]
        self.assertEqual(schritt(HAUS, 'Fahr mal los', [], verlauf)[:10], 'geht_nicht')


if __name__ == '__main__':
    unittest.main()

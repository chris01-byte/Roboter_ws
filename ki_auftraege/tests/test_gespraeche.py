"""Ganze Aufträge mit Rückfragen, Schritt für Schritt wie in der App.

Das Modell ist vorgegeben: eine Antwort je Zahl beantworteter Rückfragen, die
letzte gilt weiter. Geprüft wird, was der Dienst daraus macht.
"""
import unittest

from hilfe import Skript, versteht
from test_namensprobe import BETRIEB, FAMILIE, HAUS, anfrage

from auftrag.entscheider import entscheide

ETAGEN = ['Bad oben', 'Bad unten', 'Flur oben', 'Flur unten', 'Küche', 'Schlafzimmer']


def gespraech(raeume, auftrag, modell, antworten=(), standort=None, gescheitert=()):
    """Was nacheinander geschieht: 'Raum', 'Raum gescheitert', '? Frage' oder die Schlussart."""
    modell = modell if isinstance(modell, list) else [modell]
    verlauf, ablauf, fragen = [], [], 0
    while len(ablauf) < 12:
        a = anfrage(raeume, auftrag, verlauf, f'r{raeume.index(standort)}' if standort else None)
        e = entscheide(a, Skript(modell[min(fragen, len(modell) - 1)]))
        nummer = len(verlauf) + 1
        if e.art == 'fahre':
            raum = a.raum(e.raum_id).name
            klappt = len(ablauf) not in gescheitert
            ablauf.append(raum if klappt else f'{raum} gescheitert')
            standort = raum if klappt else 'Flur' if 'Flur' in raeume else None
            verlauf.append({'schritt': nummer, 'art': 'fahre', 'raum_id': e.raum_id, 'meldung': '',
                            'ergebnis': 'angekommen' if klappt else 'fehlgeschlagen'})
        elif e.art == 'frage':
            ablauf.append('? ' + e.text)
            if fragen == len(antworten):
                break
            verlauf.append({'schritt': nummer, 'art': 'frage', 'frage': e.text,
                            'antwort': antworten[fragen]})
            fragen += 1
        else:
            ablauf.append(e.art)
            break
    return ablauf


BAD = '? Welchen Raum meinst du: „Bad oben“ oder „Bad unten“?'
FLUR = '? Welchen Raum meinst du: „Flur oben“ oder „Flur unten“?'
KINDER = '? Welchen Raum meinst du: „Kinderzimmer Mia“ oder „Kinderzimmer Ben“?'
GAESTE = '? Meinst du „Gäste-WC“? Einen Raum „Gästezimmer“ gibt es nicht.'


def fehlt(ort):
    return f'? Einen Raum „{ort}“ gibt es nicht. In welchen Raum soll Amadeus fahren?'


class GespraecheTest(unittest.TestCase):
    def pruefe(self, erwartet, *angaben, **mehr):
        self.assertEqual(gespraech(*angaben, **mehr), erwartet)

    def test_jede_antwort_gilt_dem_ort_nach_dem_gefragt_war(self):
        self.pruefe([BAD, 'Bad unten', FLUR, 'Flur oben', 'fertig'],
                    ETAGEN, 'Fahr ins Bad und dann in den Flur', versteht('Bad', 'Flur'),
                    ['unten', 'das obere'])
        raeume = ['Hobbyraum Keller', 'Waschkeller', 'Küche']
        self.pruefe([fehlt('Garage'), 'Waschkeller', '? Welchen Raum meinst du: „Hobbyraum Keller“ '
                     'oder „Waschkeller“?', 'Hobbyraum Keller', 'fertig'],
                    raeume, 'Fahr in die Garage und dann in den Keller',
                    [versteht('Garage', 'Keller'), versteht('Waschkeller', 'Keller')],
                    ['in den Waschkeller', 'Hobbyraum'])
        # „ja“ zu einem Raum, in dem er vorher schon war
        self.pruefe(['Bad oben', 'Küche', '? Meinst du „Bad oben“? Einen Raum „Bad unten“ gibt es '
                     'nicht.', 'Bad oben', 'Flur', 'fertig'],
                    ['Bad oben', 'Küche', 'Flur'],
                    'Erst ins Bad oben, dann in die Küche, dann ins Bad unten, zuletzt in den Flur',
                    versteht('Bad oben', 'Küche', 'Bad unten', 'Flur'), ['ja'])

    def test_abgelehntes_wird_nie_vorgeschlagen(self):
        for antwort in ('nicht oben', 'das obere nicht', 'auf keinen Fall oben'):
            with self.subTest(antwort=antwort):
                self.pruefe([BAD, 'geht_nicht'], BETRIEB, 'Fahr ins Bad', versteht('Bad'), [antwort])
        for antwort in ('nein', 'lieber nicht', 'nein, nicht aufs Klo', 'Quatsch'):
            with self.subTest(antwort=antwort):
                self.pruefe([GAESTE, 'geht_nicht'], FAMILIE, 'Fahr ins Gästezimmer',
                            versteht('Gästezimmer', raum='R3'), [antwort])
        # Dieselbe Frage kommt auch mit anderer Begründung nicht wieder.
        self.pruefe([GAESTE, 'geht_nicht'], FAMILIE, 'Fahr ins Gästezimmer',
                    [versteht('Gästezimmer', raum='R3'), versteht('Gäste-WC')], ['nein'])
        self.pruefe([BAD, 'Bad unten', 'fertig'], BETRIEB, 'Fahr ins Bad', versteht('Bad'),
                    ['unten, nicht oben'])

    def test_klare_antworten(self):
        for antwort in ('ja', 'na klar', 'ach ja, genau', 'passt'):
            with self.subTest(antwort=antwort):
                self.pruefe([GAESTE, 'Gäste-WC', 'fertig'], FAMILIE, 'Fahr ins Gästezimmer',
                            versteht('Gästezimmer', raum='R3'), [antwort])
        for modell in (versteht('Kinderzimmer'), versteht('beide Kinderzimmer')):
            self.pruefe([KINDER, 'Kinderzimmer Mia', 'Kinderzimmer Ben', 'fertig'], FAMILIE,
                        'Fahr in die Kinderzimmer', modell, ['in beide'])
        # Das Modell schreibt die Antwort wörtlich ab.
        self.pruefe([BAD, 'Bad unten', 'Küche', 'fertig'], ETAGEN,
                    'Fahr erst ins Bad, dann in die Küche',
                    [versteht('Bad', 'Küche'), versteht('das unten', 'Küche')], ['das unten'])
        self.pruefe([BAD, 'Bad unten', FLUR, 'Flur unten', 'fertig'], ETAGEN,
                    'Fahr erst ins Bad, dann in den Flur',
                    [versteht('Bad', 'Flur'), versteht('Bad unten', 'Flur'),
                     versteht('Bad unten', 'das unten')], ['Bad unten', 'das unten'])
        self.pruefe([BAD, 'Bad oben', 'fertig'], ETAGEN, 'Fahr ins Bad',
                    [versteht('Bad'), versteht('Bad', 'oben')], ['oben'])
        self.pruefe([BAD, 'Bad unten', FLUR, 'Flur oben', 'fertig'], ETAGEN,
                    'Fahr erst ins Bad, dann in den Flur',
                    [versteht('Bad', 'Flur'), versteht('unten', 'Flur')], ['unten', 'oben'])
        # „unten“ galt dem Flur. Dass der Auftrag auch „Bad unten“ nennt, ändert daran nichts.
        self.pruefe([FLUR, 'Flur unten', BAD, 'Bad oben', 'Bad unten', 'fertig'], ETAGEN,
                    'Fahr in den Flur, dann ins Bad, dann ins Bad unten',
                    [versteht('Flur', 'Bad', 'Bad unten'), versteht('unten', 'Bad', 'Bad unten')],
                    ['unten', 'oben'])
        # Zweimal dieselbe Antwort: jede für den Ort, nach dem gefragt war
        self.pruefe([FLUR, 'Flur unten', BAD, 'Bad unten', 'fertig'], ETAGEN,
                    'Fahr in den Flur, dann ins Bad',
                    [versteht('Flur', 'Bad'), versteht('das unten', 'Bad'),
                     versteht('das unten', 'das unten')], ['das unten', 'das unten'])
        # Auch wenn das Modell den fehlenden Ort danach stehen lässt
        self.pruefe([fehlt('Garage'), 'Flur', 'Küche', 'fertig'], HAUS,
                    'In die Garage und dann in die Küche', versteht('Garage', 'Küche'),
                    ['in den Flur'])

    def test_eine_antwort_setzt_noch_etwas_davor(self):
        self.pruefe([BAD, fehlt('Garage'), 'Flur oben', 'Bad unten', 'fertig'], ETAGEN,
                    'Fahr ins Bad', [versteht('Bad'), versteht('Garage', 'Bad unten')],
                    ['unten, aber vorher noch in die Garage', 'in den Flur oben'])
        self.pruefe(['Küche', BAD, 'Schlafzimmer', 'Bad unten', 'fertig'], ETAGEN,
                    'Fahr in die Küche und dann ins Bad',
                    [versteht('Küche', 'Bad'), versteht('Schlafzimmer', 'Küche', 'Bad unten')],
                    ['unten, aber vorher noch ins Schlafzimmer'])

    def test_nach_einer_gescheiterten_fahrt_geht_es_nicht_zurueck(self):
        # Er stand in der Küche; das erste Ziel war damit erledigt.
        self.pruefe(['Bad gescheitert', 'Bad', 'fertig'], HAUS, 'Erst in die Küche, dann ins Bad',
                    versteht('Küche', 'Bad'), standort='Küche', gescheitert=[0])
        self.pruefe(['Bad gescheitert', 'Bad gescheitert', 'geht_nicht'], HAUS,
                    'Erst in die Küche, dann ins Bad', versteht('Küche', 'Bad'), standort='Küche',
                    gescheitert=[0, 1])

    def test_nichts_geht_still_verloren(self):
        self.pruefe(['Küche', fehlt('Garage')], HAUS, 'Fahr in die Küche und die Garage',
                    versteht('Küche und Garage'))
        # Die Antwort galt dem einen Bad; nach dem anderen fragt er nicht zweimal dasselbe.
        self.pruefe([BAD, 'Bad unten', 'geht_nicht'], BETRIEB,
                    'Erst ins eine Bad, dann ins andere', versteht('eine Bad', 'andere Bad'),
                    ['unten'])


if __name__ == '__main__':
    unittest.main()

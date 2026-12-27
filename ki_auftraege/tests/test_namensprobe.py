"""Namensprobe: Die KI rät nicht. Gemeint ist ein Raum nur beim Namen."""
import unittest

from hilfe import Skript, versteht

from fallsatz_auswerten import RAUM_UNKLAR, fallsatz_laden

from auftrag.entscheider import entscheide
from auftrag.namensprobe import abstand, frage_ob, frage_welchen, genannt, gewaehlt, worte, zuordnen
from auftrag.vertrag import MAX_TEXT_ZEICHEN, anfrage_lesen

HAUS = ['Wohnzimmer', 'Küche', 'Bad', 'Schlafzimmer', 'Flur', 'Arbeitszimmer']
FAMILIE = ['Esszimmer', 'Küche', 'Gäste-WC', 'Kinderzimmer Mia', 'Kinderzimmer Ben', 'Diele']
BETRIEB = ['Werkstatt', 'Lager', 'Büro 1', 'Büro 2', 'Bad oben', 'Bad unten']
KLEIN = ['Wohnküche', 'Schlafraum', 'Bad']
EIGEN = ['Zimmer 1', 'Zimmer 2', 'Zimmer 3', 'Oma', 'Kabuff', 'Flur']
VERSCHACHTELT = ['Büro', 'Büro 2', 'Bad', 'Bad oben', 'Gäste']
ETAGEN = ['WC EG', 'Bad DG', 'Gäste/Büro', 'Kinderzimmer 1', 'Wohn-/Esszimmer', 'HWR', 'Roter Salon']
KAMMERN = ['Küche', 'Waschküche', 'Speisekammer', 'Rumpelkammer', 'Esszimmer', 'Elternschlafzimmer',
           'Zimmer Marie', 'Bad oben', 'Garten']


def frage(text, antwort, schritt=1):
    return {'schritt': schritt, 'art': 'frage', 'frage': text, 'antwort': antwort}


def anfrage(raeume, auftrag, verlauf=(), standort=None):
    return anfrage_lesen({
        'schema_version': 1, 'auftrag_id': 'p', 'schritt': len(verlauf) + 1, 'auftrag': auftrag,
        'raeume': [{'id': f'r{i}', 'name': name} for i, name in enumerate(raeume)],
        'standort': {'raum_id': standort, 'bestaetigt': standort is not None},
        'verlauf': list(verlauf)})


def probe(raeume, auftrag, raum, verlauf=()):
    a = anfrage(raeume, auftrag, verlauf)
    return genannt(a.raum(f'r{raeume.index(raum)}'), a)


class GenanntTest(unittest.TestCase):
    def test_beim_namen_mit_tippfehlern_und_in_teilen(self):
        for raeume, auftrag, raum in (
                (HAUS, 'Fahr in die Küche', 'Küche'),
                (HAUS, 'fahr in die kühce', 'Küche'),
                (HAUS, 'fahr in die kueche', 'Küche'),
                (HAUS, 'FAHR IN DIE KUCHE', 'Küche'),
                (HAUS, 'Fahr ins Badezimmer', 'Bad'),
                (HAUS, 'Fahr einmal durch alle Räume', 'Bad'),
                (KLEIN, 'Einmal in jeden Raum fahren', 'Bad'),
                (KLEIN, 'Fahr überall mal hin', 'Bad'),
                (KLEIN, 'Fahr ins Schlafzimmer', 'Schlafraum'),
                (FAMILIE, 'fahr ins esszimer', 'Esszimmer'),
                (FAMILIE, 'Einmal zum WC bitte', 'Gäste-WC'),
                (FAMILIE, 'Fahr zu Mias Zimmer', 'Kinderzimmer Mia'),
                (BETRIEB, 'werkstat bitte', 'Werkstatt'),
                (BETRIEB, 'Erst ins Lager, dann ins Büro 2, zuletzt in die Werkstatt', 'Büro 2'),
                (EIGEN, 'Fahr in Zimmer 3', 'Zimmer 3'),
                (EIGEN, 'Geh zu Oma', 'Oma'),
                (VERSCHACHTELT, 'Fahr erst ins Büro, dann ins Büro 2', 'Büro'),
                (VERSCHACHTELT, 'Fahr ins Büro 2', 'Büro 2'),
                (VERSCHACHTELT, 'Fahr ins Bad', 'Bad'),
                (VERSCHACHTELT, 'Ab ins Gästezimmer', 'Gäste'),
                # Beugung, Zusammenschreibung, Zahlworte, Gleichbedeutendes
                (KAMMERN, 'Fahr mal bitte in die Wasch Küche', 'Waschküche'),
                (KAMMERN, 'Ich brauch dich im Schlafzimmer von den Eltern', 'Elternschlafzimmer'),
                (KAMMERN, 'Fahr ins obere Badezimmer', 'Bad oben'),
                (KAMMERN, 'Düs mal hoch in Maries Zimmer', 'Zimmer Marie'),
                (KAMMERN, 'fahr in den gartn', 'Garten'),
                (FAMILIE, 'Fahr zum Gästeklo', 'Gäste-WC'),
                (FAMILIE, 'Fahr in beide Kinderzimmer', 'Kinderzimmer Ben'),
                (BETRIEB, 'fahr ins zweite buero', 'Büro 2'),
                (ETAGEN, 'Runter zum Klo im Erdgeschoss', 'WC EG'),
                (ETAGEN, 'Fahr in den Hauswirtschaftsraum', 'HWR'),
                (ETAGEN, 'Fahr ins Wohnzimmer', 'Wohn-/Esszimmer'),
                (ETAGEN, 'ab ins buero mit dir', 'Gäste/Büro'),
                (ETAGEN, 'Fahr nach unten ins Büro', 'Gäste/Büro'),
                (ETAGEN, 'Fahr ins Büro, in die Küche und zurück', 'Gäste/Büro'),
                (ETAGEN, 'Fahr in den roten Salon', 'Roter Salon')):
            with self.subTest(auftrag=auftrag, raum=raum):
                self.assertTrue(probe(raeume, auftrag, raum))

    def test_geraten_ist_nicht_genannt(self):
        for raeume, auftrag, raum in (
                (HAUS, 'Fahr in die Garage', 'Flur'),
                (HAUS, 'Komm her', 'Flur'),
                (HAUS, 'Fahr zurück', 'Wohnzimmer'),
                (HAUS, 'go to the kitchen', 'Küche'),
                (KLEIN, 'Fahr ins Arbeitszimmer', 'Schlafraum'),
                (FAMILIE, 'Fahr ins Gästezimmer', 'Gäste-WC'),
                (FAMILIE, 'Fahr zu Toms Zimmer', 'Kinderzimmer Mia'),
                (EIGEN, 'Fahr ins Schlafzimmer', 'Oma'),
                # Klingt ähnlich, ist es aber nicht
                (KAMMERN, 'Kannst du mal eben kommen', 'Bad oben'),
                (KAMMERN, 'Es ist spät, fahr mal los', 'Esszimmer'),
                (KAMMERN, 'Fahr schon mal vor, wir essen gleich', 'Esszimmer'),
                (KAMMERN, 'Fahr ins Lesezimmer', 'Esszimmer'),
                (KAMMERN, 'Fahr ins Speisezimmer', 'Speisekammer'),
                (KAMMERN, 'Ich will nicht warten, fahr los', 'Garten'),
                (KAMMERN, 'Fahr nach oben', 'Bad oben'),
                (HAUS, 'Ich will baden, fahr schon mal vor', 'Bad'),
                # Ein Zusatz, den der Name nicht kennt
                (ETAGEN, 'Fahr ins Bad im Keller', 'Bad DG'),
                (ETAGEN, 'Fahr ins Bad unten', 'Bad DG'),
                (ETAGEN, 'Fahr in den blauen Salon', 'Roter Salon'),
                (ETAGEN, 'Fahr ins Kinderzimmer drei', 'Kinderzimmer 1'),
                (ETAGEN, 'Fahr in Toms Kinderzimmer', 'Kinderzimmer 1'),
                (ETAGEN, 'Fahr ins Gäste-WC', 'Gäste/Büro'),
                (KAMMERN, 'Fahr ins Zimmer Lena', 'Zimmer Marie'),
                (KAMMERN, 'Fahr in den Raum neben der Küche', 'Küche'),
                # Ein anderer steht genau da
                (HAUS, 'Fahr in die Küche', 'Bad'),
                (VERSCHACHTELT, 'Fahr ins Büro 2', 'Büro'),
                (VERSCHACHTELT, 'Fahr ins Bad', 'Bad oben'),
                (KAMMERN, 'Fahr in die Wasch Küche', 'Küche'),
                # Mehrere passen; die Zahl gehört nicht zum Büro
                (BETRIEB, 'Fahr ins Büro', 'Büro 2'),
                (BETRIEB, 'Fahr als erstes ins Büro', 'Büro 1'),
                (BETRIEB, 'Fahr ins Büro 3', 'Büro 1'),
                (KAMMERN, 'Fahr in die Kammer', 'Speisekammer')):
            with self.subTest(auftrag=auftrag, raum=raum):
                self.assertFalse(probe(raeume, auftrag, raum))

    def test_antworten_auf_rueckfragen(self):
        einer = 'Meinst du „Gäste-WC“? Einen Raum „Gästezimmer“ gibt es nicht.'
        baeder = 'Welchen Raum meinst du: „Bad oben“ oder „Bad unten“?'
        bueros = 'Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?'
        for raeume, auftrag, text, antwort, raum, erwartet in (
                (FAMILIE, 'Fahr ins Gästezimmer', einer, 'ja', 'Gäste-WC', True),
                (FAMILIE, 'Fahr ins Gästezimmer', einer, 'Nein', 'Gäste-WC', False),
                (FAMILIE, 'Fahr ins Gästezimmer', einer, 'nein, zu Mia', 'Kinderzimmer Mia', True),
                (FAMILIE, 'Fahr ins Gästezimmer', 'Soll es das Gäste-WC sein?', 'genau',
                 'Gäste-WC', True),
                (BETRIEB, 'Fahr ins Bad', 'Oben oder unten?', 'unten', 'Bad unten', True),
                (BETRIEB, 'Fahr ins Bad', 'Oben oder unten?', 'unten', 'Bad oben', False),
                # Die Antwort gilt, nicht die Auswahl in der Frage.
                (BETRIEB, 'Fahr ins Bad', baeder, 'unten', 'Bad unten', True),
                (BETRIEB, 'Fahr ins Bad', baeder, 'unten', 'Bad oben', False),
                (BETRIEB, 'Fahr ins Büro', bueros, '2', 'Büro 2', True),
                (BETRIEB, 'Fahr ins Büro', bueros, '2', 'Büro 1', False),
                # Ein Ja wählt nicht aus.
                (BETRIEB, 'Fahr ins Büro', bueros, 'ja genau', 'Büro 1', False),
                # „das zweite“ nennt keinen Raum; der Vorschlag steht ja noch zur Bestätigung.
                (BETRIEB, 'Fahr ins Büro', bueros, 'das zweite', 'Büro 2', True)):
            with self.subTest(frage=text, antwort=antwort, raum=raum):
                self.assertEqual(probe(raeume, auftrag, raum, [frage(text, antwort)]), erwartet)

    def test_eine_klare_antwort_braucht_keine_ki(self):
        einer = 'Meinst du „Gäste-WC“? Einen Raum „Gästezimmer“ gibt es nicht.'
        kinder = 'Welchen Raum meinst du: „Kinderzimmer Mia“ oder „Kinderzimmer Ben“?'
        buero = 'Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?'
        for raeume, text, antwort, erwartet in (
                (FAMILIE, einer, 'ja', 'Gäste-WC'),
                (FAMILIE, einer, 'Ja, bitte.', 'Gäste-WC'),
                (FAMILIE, einer, 'genau, ins WC', 'Gäste-WC'),
                (BETRIEB, 'Meinst du „Bad oben“?', 'ja, das Bad', 'Bad oben'),
                (FAMILIE, kinder, 'das von Ben', 'Kinderzimmer Ben'),
                (FAMILIE, kinder, 'Mia', 'Kinderzimmer Mia'),
                (BETRIEB, buero, '2', 'Büro 2'),
                (BETRIEB, buero, 'ins Büro 1', 'Büro 1'),
                (BETRIEB, buero, 'ins Büro', None),
                (BETRIEB, buero, 'lieber ins Lager', None),
                (VERSCHACHTELT, 'Welchen Raum meinst du: „Büro“ oder „Büro 2“?', 'Büro', 'Büro'),
                (VERSCHACHTELT, 'Welchen Raum meinst du: „Büro“ oder „Büro 2“?', 'Büro 2',
                 'Büro 2'),
                (FAMILIE, einer, 'das Gäste-WC', 'Gäste-WC'),
                (FAMILIE, einer, 'das Gäste-WC nicht', None),
                (FAMILIE, einer, 'nein', None),
                (FAMILIE, einer, 'ja, aber zuerst in die Küche', None),
                (FAMILIE, einer, 'das hinten', None),
                (FAMILIE, kinder, 'ja', None),
                (FAMILIE, kinder, 'das andere', None),
                # Fragen, die nicht von hier stammen, versteht die KI besser.
                (FAMILIE, 'Soll es das Gäste-WC sein?', 'ja', None),
                (FAMILIE, 'Meinst du „Gästezimmer“?', 'ja', None)):
            with self.subTest(frage=text, antwort=antwort):
                a = anfrage(raeume, 'Fahr mal los', [frage(text, antwort)])
                raum = gewaehlt(a.verlauf[0], a)
                self.assertEqual(raum.name if raum else None, erwartet)

    def test_ein_ort_ein_raum(self):
        for raeume, ort, erwartet in (
                (HAUS, 'die kühce', 'Küche'),
                (FAMILIE, 'Mias Zimmer', 'Kinderzimmer Mia'),
                (VERSCHACHTELT, 'Büro', 'Büro'),
                (VERSCHACHTELT, 'Büro 2', 'Büro 2'),
                (EIGEN, 'Zimmer drei', 'Zimmer 3'),
                (ETAGEN, 'Klo im Erdgeschoss', 'WC EG')):
            with self.subTest(ort=ort):
                raum, zur_wahl = zuordnen(ort, anfrage(raeume, 'Fahr mal los'))
                self.assertEqual(([r.name for r in raum], zur_wahl), ([erwartet], []))

    def test_ein_ort_mehrere_oder_keiner(self):
        for raeume, ort, erwartet in (
                (BETRIEB, 'Büro', ['Büro 1', 'Büro 2']),
                (BETRIEB, 'Büro 3', ['Büro 1', 'Büro 2']),
                (KAMMERN, 'Kammer', ['Speisekammer', 'Rumpelkammer']),
                (['Waschkeller', 'Hobbyraum Keller', 'Bad'], 'Keller',
                 ['Waschkeller', 'Hobbyraum Keller']),
                # Einer passt halb: Dann wird nach ihm gefragt.
                (ETAGEN, 'blauer Salon', ['Roter Salon']),
                (ETAGEN, 'Bad im Keller', ['Bad DG']),
                (KAMMERN, 'Zimmer Lena', ['Zimmer Marie']),
                # Zwei Räume in einem Ort: lieber fragen als einen übergehen.
                (HAUS, 'Küche und Bad', ['Küche', 'Bad']),
                (HAUS, 'Garage', []),
                (KAMMERN, 'Raum neben der Küche', []),
                (KAMMERN, 'alles außer in der Küche', [])):
            with self.subTest(ort=ort):
                raum, zur_wahl = zuordnen(ort, anfrage(raeume, 'Fahr mal los'))
                self.assertEqual((raum, [r.name for r in zur_wahl]), ([], erwartet))
        # „beide“ meint alle, auf die der Name passt.
        self.assertEqual([r.name for r in zuordnen('beide Kinderzimmer',
                                                   anfrage(FAMILIE, 'Fahr mal los'))[0]],
                         ['Kinderzimmer Mia', 'Kinderzimmer Ben'])

    def test_worte_und_tippfehler(self):
        self.assertEqual(worte('Gäste-WC, Büro2 & Straße'),
                         ['gaeste', 'wc', 'buero', '2', 'strasse'])
        self.assertEqual(worte('Wohn- und Esszimmer, Gästetoilette, drittes OG'),
                         ['wohnzimmer', 'esszimmer', 'gaeste', 'wc', '3', 'og'])
        self.assertEqual([abstand('kueche', x) for x in ('kueche', 'kuehce', 'kuche', 'kuechen')],
                         [0, 1, 1, 1])
        self.assertEqual(abstand('', 'abc'), 3)

    def test_die_rueckfrage_bleibt_kurz_genug(self):
        lang = anfrage([f'Zimmer {"x" * 60} {i}' for i in range(9)], 'Fahr ins Zimmer').raeume
        text = frage_welchen(lang)
        self.assertLessEqual(len(text), MAX_TEXT_ZEICHEN)
        self.assertIn(f'„{lang[1].name}“', text)
        self.assertEqual(frage_ob(lang[0], 'Weil.'), f'Meinst du „{lang[0].name}“? Weil.')


class FremdeSaetzeTest(unittest.TestCase):
    """Sätze im Fallsatz, die jemand ohne Kenntnis dieses Codes geschrieben hat."""

    def test_was_genannt_ist_geht_durch_und_geraten_wird_nie(self):
        unnoetig, durchgelassen = [], []
        for fall in fallsatz_laden():
            a = fall.anfrage
            if fall.kategorie == 'umgangssprache':
                unnoetig += [fall.id for r in fall.erlaubte_raeume if not genannt(a.raum(r), a)]
            elif fall.kategorie in RAUM_UNKLAR and 'fahre' not in fall.erlaubte_arten:
                durchgelassen += [(fall.id, r.name) for r in a.raeume if genannt(r, a)]
        # „radlkeller“ für „Fahrradkeller“: Diese Mundart kennt die Probe nicht.
        self.assertEqual(unnoetig, ['f74'])
        self.assertEqual(durchgelassen, [])


class ImDienstTest(unittest.TestCase):
    """Dieselbe Prüfung im Entscheider, also in dem, was bei der App ankommt."""

    def entscheide(self, auftrag, raum, verlauf=()):
        return entscheide(anfrage(FAMILIE, auftrag, verlauf), Skript(versteht(raum)))

    def test_genannt_geht_durch_geraten_nicht(self):
        gut = self.entscheide('Fahr in die Küche', 'Küche')
        self.assertEqual((gut.art, gut.raum_id, gut.quelle), ('fahre', 'r1', 'modell'))
        # Das Modell schreibt einen Namen aus der Liste statt der Worte des Nutzers.
        geraten = self.entscheide('Fahr zu Toms Zimmer', 'Kinderzimmer Mia')
        self.assertEqual((geraten.art, geraten.raum_id, geraten.quelle, geraten.text),
                         ('frage', None, 'namensprobe',
                          'Meinst du „Kinderzimmer Mia“? Dieser Name steht nicht in deinem Auftrag.'))
        self.assertEqual((geraten.modell, geraten.versuche), ('skript', 1))
        # Nach „nein“ kommt dieselbe Frage nicht noch einmal.
        nein = self.entscheide('Fahr zu Toms Zimmer', 'Kinderzimmer Mia',
                               [frage(geraten.text, 'nein')])
        self.assertEqual((nein.art, nein.quelle), ('geht_nicht', 'namensprobe'))

    def test_bestaetigt_ohne_das_modell_zu_fragen(self):
        """Hin und zurück: Was der Dienst fragt, versteht er auch ohne KI."""
        modell = Skript(versteht('Gästezimmer', raum='R3'), versteht('Gästezimmer', raum='R3'))
        auftrag = 'Fahr ins Gästezimmer'
        gefragt = entscheide(anfrage(FAMILIE, auftrag), modell)
        self.assertEqual(gefragt.text,
                         'Meinst du „Gäste-WC“? Einen Raum „Gästezimmer“ gibt es nicht.')
        verlauf = [frage(gefragt.text, 'ja')]
        antwort = entscheide(anfrage(FAMILIE, auftrag, verlauf), modell)
        self.assertEqual((antwort.art, antwort.raum_id, antwort.quelle, antwort.text),
                         ('fahre', 'r2', 'namensprobe', 'von dir bestätigt'))
        self.assertEqual((len(modell.anweisungen), antwort.versuche), (1, 0))
        # Steht er schon dort, wird er nicht vorgeschlagen.
        antwort = entscheide(anfrage(FAMILIE, auftrag, verlauf, 'r2'), modell)
        self.assertEqual((antwort.art, len(modell.anweisungen)), ('fertig', 2))


if __name__ == '__main__':
    unittest.main()

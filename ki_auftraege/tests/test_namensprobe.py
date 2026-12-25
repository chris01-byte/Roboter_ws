"""Namensprobe: Die KI rät nicht. Genannt ist ein Raum nur beim Namen."""
import unittest

from hilfe import Skript

from auftrag.entscheider import entscheide
from auftrag.namensprobe import abstand, bestaetigt, rueckfrage, worte, zur_wahl
from auftrag.vertrag import MAX_TEXT_ZEICHEN, anfrage_lesen

HAUS = ['Wohnzimmer', 'Küche', 'Bad', 'Schlafzimmer', 'Flur', 'Arbeitszimmer']
FAMILIE = ['Esszimmer', 'Küche', 'Gäste-WC', 'Kinderzimmer Mia', 'Kinderzimmer Ben', 'Diele']
BETRIEB = ['Werkstatt', 'Lager', 'Büro 1', 'Büro 2', 'Bad oben', 'Bad unten']
KLEIN = ['Wohnküche', 'Schlafraum', 'Bad']
EIGEN = ['Zimmer 1', 'Zimmer 2', 'Zimmer 3', 'Oma', 'Kabuff', 'Flur']
VERSCHACHTELT = ['Büro', 'Büro 2', 'Bad', 'Bad oben', 'Gäste']


def frage(text, antwort, schritt=1):
    return {'schritt': schritt, 'art': 'frage', 'frage': text, 'antwort': antwort}


def anfrage(raeume, auftrag, verlauf=(), standort=None):
    return anfrage_lesen({
        'schema_version': 1, 'auftrag_id': 'p', 'schritt': len(verlauf) + 1, 'auftrag': auftrag,
        'raeume': [{'id': f'r{i}', 'name': name} for i, name in enumerate(raeume)],
        'standort': {'raum_id': standort, 'bestaetigt': standort is not None},
        'verlauf': list(verlauf)})


def probe(raeume, auftrag, vorschlag, verlauf=()):
    """'genannt', die Rückfrage oder 'nein' (schon gefragt und verneint)."""
    raum_id = f'r{raeume.index(vorschlag)}'
    wahl = zur_wahl(anfrage(raeume, auftrag, verlauf), raum_id)
    if wahl is None:
        return 'genannt'
    return rueckfrage(wahl, raum_id) if wahl else 'nein'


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
                (VERSCHACHTELT, 'Ab ins Gästezimmer', 'Gäste')):
            with self.subTest(auftrag=auftrag, raum=raum):
                self.assertEqual(probe(raeume, auftrag, raum), 'genannt')

    def test_geraten_wird_zur_rueckfrage(self):
        for raeume, auftrag, raum in (
                (HAUS, 'Fahr in die Garage', 'Flur'),
                (HAUS, 'Komm her', 'Flur'),
                (HAUS, 'Fahr zurück', 'Wohnzimmer'),
                (HAUS, 'go to the kitchen', 'Küche'),
                (KLEIN, 'Fahr ins Arbeitszimmer', 'Schlafraum'),
                (FAMILIE, 'Fahr ins Gästezimmer', 'Gäste-WC'),
                (FAMILIE, 'Fahr zu Toms Zimmer', 'Kinderzimmer Mia'),
                (EIGEN, 'Fahr ins Schlafzimmer', 'Oma')):
            with self.subTest(auftrag=auftrag, raum=raum):
                self.assertEqual(probe(raeume, auftrag, raum),
                                 f'Meinst du „{raum}“? Dieser Name steht nicht in deinem Auftrag.')

    def test_nicht_eindeutig_nennt_die_wahl(self):
        beide = 'Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?'
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro', 'Büro 2'), beide)
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro 3', 'Büro 1'), beide)
        self.assertEqual(probe(BETRIEB, 'Fahr ins Bad', 'Bad oben'),
                         'Welchen Raum meinst du: „Bad oben“ oder „Bad unten“?')
        # Auch wenn das Modell ganz woanders hinwollte.
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro', 'Lager'), beide)

    def test_ein_anderer_raum_steht_genau_da(self):
        self.assertEqual(probe(HAUS, 'Fahr in die Küche', 'Bad'), 'Meinst du „Küche“?')
        self.assertEqual(probe(VERSCHACHTELT, 'Fahr ins Büro 2', 'Büro'), 'Meinst du „Büro 2“?')
        self.assertEqual(probe(VERSCHACHTELT, 'Fahr ins Bad', 'Bad oben'), 'Meinst du „Bad“?')
        # Im Bad war er schon; nach der Garage zu fragen, führt nicht zurück.
        war_im_bad = [{'schritt': 1, 'art': 'fahre', 'raum_id': 'r2', 'ergebnis': 'angekommen',
                       'meldung': ''}]
        self.assertIn('Meinst du „Flur“?',
                      probe(HAUS, 'Fahr erst ins Bad, dann in die Garage', 'Flur', war_im_bad))

    def test_antworten_auf_rueckfragen(self):
        auftrag = 'Fahr ins Gästezimmer'
        meinst_du = 'Meinst du „Gäste-WC“? Dieser Name steht nicht in deinem Auftrag.'
        self.assertEqual(probe(FAMILIE, auftrag, 'Gäste-WC', [frage(meinst_du, 'ja')]), 'genannt')
        self.assertEqual(probe(FAMILIE, auftrag, 'Gäste-WC', [frage(meinst_du, 'Nein')]), 'nein')
        # Auch eine Frage, die das Modell selbst gestellt hat.
        self.assertEqual(probe(FAMILIE, auftrag, 'Gäste-WC',
                               [frage('Soll es das Gäste-WC sein?', 'genau')]), 'genannt')
        self.assertEqual(probe(FAMILIE, auftrag, 'Kinderzimmer Mia',
                               [frage(meinst_du, 'nein, zu Mia')]), 'genannt')
        self.assertEqual(probe(BETRIEB, 'Fahr ins Bad', 'Bad unten',
                               [frage('Oben oder unten?', 'unten')]), 'genannt')
        self.assertEqual(probe(BETRIEB, 'Fahr ins Bad', 'Bad oben',
                               [frage('Oben oder unten?', 'unten')]), 'Meinst du „Bad unten“?')

    def test_die_antwort_gilt_nicht_die_auswahl_in_der_frage(self):
        for text in ('Welches Bad, oben oder unten?',
                     'Welchen Raum meinst du: „Bad oben“ oder „Bad unten“?'):
            verlauf = [frage(text, 'unten')]
            with self.subTest(frage=text):
                self.assertEqual(probe(BETRIEB, 'Fahr ins Bad', 'Bad unten', verlauf), 'genannt')
                self.assertEqual(probe(BETRIEB, 'Fahr ins Bad', 'Bad oben', verlauf),
                                 'Meinst du „Bad unten“?')
        wahl = [frage('Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?', '2')]
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro', 'Büro 2', wahl), 'genannt')
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro', 'Büro 1', wahl), 'Meinst du „Büro 2“?')
        # Ein Ja wählt nicht aus; die Frage bleibt offen.
        wahl = [frage('Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?', 'ja genau')]
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro', 'Büro 1', wahl),
                         'Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?')
        # „das zweite“ nennt keinen Raum; der Vorschlag steht ja noch zur Bestätigung.
        wahl = [frage('Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?', 'das zweite')]
        self.assertEqual(probe(BETRIEB, 'Fahr ins Büro', 'Büro 2', wahl), 'genannt')

    def test_eine_klare_antwort_braucht_keine_ki(self):
        einer = 'Meinst du „Gäste-WC“? Dieser Name steht nicht in deinem Auftrag.'
        kinder = 'Welchen Raum meinst du: „Kinderzimmer Mia“ oder „Kinderzimmer Ben“?'
        buero = 'Welchen Raum meinst du: „Büro 1“ oder „Büro 2“?'
        for raeume, text, antwort, erwartet in (
                (FAMILIE, einer, 'ja', 'Gäste-WC'),
                (FAMILIE, einer, 'Ja, bitte.', 'Gäste-WC'),
                (FAMILIE, einer, 'genau, ins WC', 'Gäste-WC'),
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
                raum = bestaetigt(anfrage(raeume, 'Fahr mal los', [frage(text, antwort)]))
                self.assertEqual(raum.name if raum else None, erwartet)
        self.assertIsNone(bestaetigt(anfrage(FAMILIE, 'Fahr ins Gäste-WC')))

    def test_worte_und_tippfehler(self):
        self.assertEqual(worte('Gäste-WC, Büro 2 & Straße'),
                         ['gaeste', 'wc', 'buero', '2', 'strasse'])
        self.assertEqual([abstand('kueche', x) for x in ('kueche', 'kuehce', 'kuche', 'kuechen')],
                         [0, 1, 1, 1])
        self.assertEqual(abstand('', 'abc'), 3)

    def test_die_rueckfrage_bleibt_kurz_genug(self):
        lang = [f'Zimmer {"x" * 60} {i}' for i in range(9)]
        text = probe(lang, 'Fahr ins Zimmer', lang[0])
        self.assertLessEqual(len(text), MAX_TEXT_ZEICHEN)
        self.assertIn(f'„{lang[1]}“', text)


class ImDienstTest(unittest.TestCase):
    """Dieselbe Prüfung im Entscheider, also in dem, was bei der App ankommt."""

    def entscheide(self, auftrag, raum, verlauf=(), raeume=FAMILIE):
        kurz = f'R{raeume.index(raum) + 1}'
        modell = Skript({'art': 'fahre', 'raum': kurz, 'text': 'da wohnt Tom'})
        return entscheide(anfrage(raeume, auftrag, verlauf), modell)

    def test_genannt_geht_durch_geraten_nicht(self):
        gut = self.entscheide('Fahr in die Küche', 'Küche')
        self.assertEqual((gut.art, gut.raum_id, gut.quelle), ('fahre', 'r1', 'modell'))
        geraten = self.entscheide('Fahr zu Toms Zimmer', 'Kinderzimmer Mia')
        self.assertEqual((geraten.art, geraten.raum_id, geraten.quelle),
                         ('frage', None, 'namensprobe'))
        self.assertEqual(geraten.fehler,
                         ['namensprobe: „Kinderzimmer Mia“ ist im Auftrag nicht eindeutig genannt'])
        self.assertEqual((geraten.modell, geraten.versuche), ('skript', 1))

    def test_bestaetigt_ohne_das_modell_zu_fragen(self):
        modell = Skript()
        verlauf = [frage('Meinst du „Gäste-WC“? Dieser Name steht nicht in deinem Auftrag.', 'ja')]
        antwort = entscheide(anfrage(FAMILIE, 'Fahr ins Gästezimmer', verlauf), modell)
        self.assertEqual((antwort.art, antwort.raum_id, antwort.quelle, antwort.text),
                         ('fahre', 'r2', 'namensprobe', 'von dir bestätigt'))
        self.assertEqual((modell.anweisungen, antwort.versuche), ([], 0))
        # Steht er schon dort, entscheidet das Modell; vorgeschlagen wird er nicht.
        modell = Skript({'art': 'fertig', 'raum': '', 'text': 'Schon da.'})
        antwort = entscheide(anfrage(FAMILIE, 'Fahr ins Gästezimmer', verlauf, 'r2'), modell)
        self.assertEqual((antwort.art, len(modell.anweisungen)), ('fertig', 1))

    def test_die_rueckfrage_des_dienstes_versteht_der_dienst(self):
        """Hin und zurück: Was ``rueckfrage`` schreibt, liest ``bestaetigt``."""
        eine = self.entscheide('Fahr zu Toms Zimmer', 'Diele')
        verlauf = [frage(eine.text, 'ja')]
        self.assertEqual(bestaetigt(anfrage(FAMILIE, 'Fahr zu Toms Zimmer', verlauf)).name, 'Diele')
        zwei = self.entscheide('Fahr ins Kinderzimmer', 'Kinderzimmer Mia')
        verlauf = [frage(zwei.text, 'zu Ben')]
        self.assertEqual(bestaetigt(anfrage(FAMILIE, 'Fahr ins Kinderzimmer', verlauf)).name,
                         'Kinderzimmer Ben')

    def test_nach_zwei_rueckfragen_ist_schluss(self):
        verlauf = [frage('Wohin?', 'dahin', 1), frage('Wohin denn?', 'na dahin', 2)]
        antwort = self.entscheide('Fahr mal los', 'Diele', verlauf)
        self.assertEqual((antwort.art, antwort.quelle), ('geht_nicht', 'namensprobe'))

    def test_nach_nein_nicht_noch_einmal_dieselbe_frage(self):
        verlauf = [frage('Meinst du „Diele“?', 'nein')]
        antwort = self.entscheide('Fahr in den Vorraum', 'Diele', verlauf)
        self.assertEqual(antwort.art, 'geht_nicht')


if __name__ == '__main__':
    unittest.main()

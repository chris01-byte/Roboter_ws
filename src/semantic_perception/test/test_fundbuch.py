"""Fundbuch und Standort (S-3b): erfundene Karte, erfundene Zeiten, kein ROS."""
import json
import math
import tempfile
import unittest
from pathlib import Path

from semantic_perception.fundbuch import Fundbuch, Standort, raeume_lesen, raum_bei, zur_mitte

KARTE = 'a' * 64
RAEUME = [{'id': 'kueche', 'name': 'Küche', 'ecken': [(0, 0), (4, 0), (4, 3), (0, 3)]},
          {'id': 'flur', 'name': 'Flur', 'ecken': [(3.8, 0), (8, 0), (8, 1.5), (3.8, 1.5)]}]


def standort(zeit, bereit=True, karte=KARTE, gruende=()):
    return json.dumps({'time': zeit, 'ready': bereit, 'map_fingerprint': karte, 'reasons': list(gruende)})


class StandortTest(unittest.TestCase):
    def test_nur_waehrend_ununterbrochen_bereit(self):
        s = Standort()
        self.assertFalse(s.gilt(10.0))
        self.assertIn('keine Meldung', s.grund)
        s.meldung(standort(10.0, False, gruende=['Stelle nicht eindeutig']))
        self.assertIn('Stelle nicht eindeutig', s.grund)
        for i in range(6):
            s.meldung(standort(11.0 + 0.2 * i))
        self.assertEqual(s.hindernis(1.0), '')
        self.assertFalse(s.gilt(10.9), 'das Bild ist aelter als der sichere Standort')
        self.assertTrue(s.gilt(11.0))
        self.assertTrue(s.gilt(12.9), 'die naechste Meldung ist noch unterwegs')
        self.assertFalse(s.gilt(13.1))
        s.meldung(standort(14.9))
        self.assertTrue(s.gilt(11.5), 'eine kurze Luecke macht das langsame WLAN')
        s.meldung(standort(15.1, False))
        self.assertFalse(s.gilt(11.5), 'nachtraeglich gilt nichts mehr')

    def test_nach_luecke_oder_kartenwechsel_von_vorn(self):
        for naechste in (standort(15.0), standort(10.2, karte='b' * 64), standort(5.0)):
            with self.subTest(naechste=naechste[:20]):
                s = Standort()
                s.meldung(standort(10.0))
                s.meldung(naechste)
                self.assertFalse(s.gilt(9.9))
                self.assertTrue(s.gilt(json.loads(naechste)['time']))
        self.assertFalse(s.gilt(10.0), 'die Uhr sprang zurueck')

    def test_unlesbare_meldung(self):
        s = Standort()
        for text in ('', '[]', '{"ready": true}', standort(1.0, karte=None), '{"time": "x", "ready": true}'):
            s.meldung(standort(1.0))
            s.meldung(text)
            self.assertTrue(s.hindernis(0.0), text)

    def test_fahrsoftware_beendet(self):
        s = Standort()
        self.assertIn('keine Meldung', s.hindernis(50.0))
        s.meldung(standort(1.0), jetzt=50.0)
        self.assertEqual(s.hindernis(54.9), '')
        self.assertEqual(s.hindernis(55.1), 'keine frische Meldung zum Standort')
        s.meldung(standort(2.0, False, gruende=['x']), jetzt=56.0)
        self.assertIn('nicht sicher (x)', s.hindernis(60.0))
        self.assertEqual((s.frisch(60.0), s.frisch(62.0)), (True, False))
        self.assertEqual(s.hindernis(62.0), 'keine frische Meldung zum Standort')


class Raeume(unittest.TestCase):
    def test_lesen(self):
        text = json.dumps({'ok': True, 'semantic_map': {
            'map_ref': {'name': 'wohnung', 'fingerprint': KARTE},
            'rooms': [{'id': 'kueche', 'name': 'Küche', 'polygon': [{'x': 0, 'y': 0}, {'x': 4, 'y': 0}, {'x': 4, 'y': 3}]},
                      {'id': 'x', 'name': 'zu klein', 'polygon': [{'x': 0, 'y': 0}]}]}})
        finger, name, raeume = raeume_lesen(text)
        self.assertEqual((finger, name, [r['name'] for r in raeume]), (KARTE, 'wohnung', ['Küche']))
        for kaputt in ('', '[]', '{}', '{"semantic_map": null}', '{"semantic_map": {"rooms": [{}]}}'):
            self.assertEqual(raeume_lesen(kaputt), (None, '', []), kaputt)

    def test_raum_eines_punktes(self):
        for x, y, raum in ((1, 1, 'kueche'), (6, 1, 'flur'), (3.82, 1, 'kueche'), (3.98, 1, 'flur'),
                           (-0.3, 1, 'kueche'), (-0.8, 1, None), (6, 1.9, 'flur'), (20, 20, None)):
            with self.subTest(x=x, y=y):
                r = raum_bei(x, y, RAEUME)
                self.assertEqual(r and r['id'], raum)

    def test_hinten_auf_der_arbeitsplatte_zaehlt_der_raum_des_roboters(self):
        kueche = {'id': 'k', 'name': 'Küche', 'ecken': [(0, 0), (4, 0), (4, 3), (0, 3)]}     # bis zur Vorderkante der Platte
        labor = {'id': 'l', 'name': 'Labor', 'ecken': [(0, 3.7), (4, 3.7), (4, 7), (0, 7)]}  # hinter der Wand
        tasse = ('Tasse', 2.0, 3.45, 0.9, 0.7)
        self.assertEqual(raum_bei(2.0, 3.45, [kueche, labor])['id'], 'l', 'der naechste waere der falsche')
        for steht, raum in (((2.0, 1.5), 'Küche'), ((2.0, 5.0), 'Labor'), (None, 'Labor')):
            with self.subTest(steht=steht):
                b = Fundbuch()
                b.karte_setzen(KARTE, 'wohnung', [kueche, labor])
                for i in range(3):
                    b.bild([tasse], 1000.0 + i, steht)
                self.assertEqual(b.funde()[0]['raum'], raum)
        self.assertEqual(raum_bei(2.0, 3.8, [kueche, labor], steht_in='k')['id'], 'l', 'drin ist drin')


class Mitte(unittest.TestCase):
    def test_von_allen_seiten_dieselbe_mitte(self):
        for grad in range(0, 360, 40):
            c, s = math.cos(math.radians(grad)), math.sin(math.radians(grad))
            kamera, vorn = (3 + 2 * c, 1 + 2 * s), (3 + 0.04 * c, 1 + 0.04 * s)
            x, y = zur_mitte(kamera, vorn, 0.08)
            self.assertAlmostEqual(math.dist((x, y), (3, 1)), 0.0, places=6)

    def test_grenzen(self):
        self.assertEqual(zur_mitte((0, 0), (2, 0), 5.0), (2.1, 0.0), 'nie mehr als 10 cm')
        self.assertEqual(zur_mitte((0, 0), (2, 0), -1.0), (2, 0))
        self.assertEqual(zur_mitte((1, 1), (1, 1), 0.1), (1, 1))


class Funde(unittest.TestCase):
    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self.ordner.cleanup)
        self.b = Fundbuch(Path(self.ordner.name) / 'funde')
        self.b.karte_setzen(KARTE, 'wohnung', RAEUME)

    def sehen(self, x, y, z=0.8, mal=1, zeit=1000.0, was='Tasse', sicherheit=0.7):
        for i in range(mal):
            self.b.bild([(was, x, y, z, sicherheit)], zeit + i)

    def test_erst_drei_bilder_machen_einen_fund(self):
        self.sehen(1.0, 1.0, mal=2)
        self.assertEqual(self.b.funde(), [])
        self.sehen(1.02, 1.0, zeit=1002.0)
        fund, = self.b.funde('Tasse')
        self.assertEqual((fund['raum'], fund['gesehen'], fund['zuerst'], fund['zuletzt']), ('Küche', 3, 1000.0, 1002.0))
        self.assertAlmostEqual(fund['x'], 1.0)
        self.assertEqual(self.b.funde('Flasche'), [])

    def test_ein_fehltreffer_verschwindet_wieder(self):
        self.sehen(2.0, 2.0, zeit=1000.0)
        self.sehen(1.0, 1.0, mal=3, zeit=1700.0)
        self.assertEqual(len(self.b._funde), 1)

    def test_drei_tassen_im_abstand_von_30_cm(self):
        """Wie auf dem Tisch in S-2; von zwei Standplaetzen aus, die 12 cm verschieden messen."""
        for i in range(8):
            um = 0.12 if i >= 4 else 0.0
            self.b.bild([('Tasse', 1.0 + um, 0.5 + 0.3 * k, 0.8, 0.6 + 0.1 * k) for k in range(3)], 1000.0 + i)
        self.assertEqual(sorted(round(f['y'], 1) for f in self.b.funde()), [0.5, 0.8, 1.1])

    def test_je_bild_zaehlt_ein_fund_einmal(self):
        for i in range(3):
            self.b.bild([('Tasse', 1.0, 1.0, 0.8, 0.5), ('Tasse', 1.1, 1.0, 0.8, 0.9)], 1000.0 + i)
        fund, = self.b.funde()
        self.assertEqual((fund['gesehen'], fund['x'], fund['sicherheit']), (3, 1.1, 0.9))

    def test_auf_und_unter_dem_tisch(self):
        self.sehen(1.0, 1.0, z=0.8, mal=3)
        self.sehen(1.0, 1.0, z=0.05, mal=3)
        self.assertEqual(len(self.b.funde()), 2)

    def test_verschoben_und_woanders(self):
        self.sehen(1.0, 1.0, mal=20)
        self.sehen(1.2, 1.0, mal=10, zeit=2000.0)
        fund, = self.b.funde()
        self.assertAlmostEqual(fund['x'], 1.2, msg='der Ort folgt nach')
        self.sehen(6.0, 1.0, mal=3, zeit=3000.0)
        self.assertEqual([f['raum'] for f in self.b.funde('Tasse')], ['Flur', 'Küche'], 'der juengste zuerst')
        self.assertEqual(self.b.vergessen(fund['nr']), 1)
        self.assertEqual([f['raum'] for f in self.b.funde()], ['Flur'])

    def test_bleibt_nach_neustart_und_je_karte_getrennt(self):
        self.sehen(1.0, 1.0, mal=3)
        self.b.speichern()
        self.b.karte_setzen('b' * 64)
        self.assertEqual(self.b.funde(), [])
        neu = Fundbuch(self.b.ordner)
        self.assertTrue(neu.karte_setzen(KARTE, 'wohnung', RAEUME))
        self.assertEqual(neu.funde()[0]['raum'], 'Küche')
        self.assertFalse(neu.karte_setzen(KARTE, 'wohnung', RAEUME))
        self.assertTrue(neu.karte_setzen(KARTE, 'wohnung', RAEUME[1:]), 'Raum in der App geloescht')
        self.assertIsNone(neu.funde()[0]['raum'])

    def test_hoehe_ueber_dem_boden(self):
        """base_link liegt auf der Karte bei z = 0, am Roboter 9 cm ueber dem Boden."""
        b = Fundbuch(self.b.ordner, boden_z=-0.09)
        b.karte_setzen(KARTE)
        for i in range(3):
            b.bild([('Tasse', 1.0, 1.0, 0.71, 0.7)], 1000.0 + i)
        b.speichern()
        self.assertEqual((b.funde()[0]['z'], b.funde()[0]['hoehe']), (0.71, 0.8))
        gelesen = Fundbuch(self.b.ordner)
        gelesen.karte_setzen(KARTE)
        self.assertEqual(gelesen.funde()[0]['hoehe'], 0.8)

    def test_kaputte_ablage_wird_beiseitegelegt(self):
        self.sehen(1.0, 1.0, mal=3)
        self.b.speichern()
        datei = next(self.b.ordner.glob('*.json'))
        gut = datei.read_text(encoding='utf-8')
        for inhalt in ('{', '[]', gut.replace('"fassung": 1', '"fassung": 9'), gut.replace('"x"', '"q"')):
            datei.write_text(inhalt, encoding='utf-8')
            neu = Fundbuch(self.b.ordner)
            neu.karte_setzen(KARTE)
            self.assertEqual(neu.funde(), [])
            self.assertIn('beiseitegelegt', neu.hinweis)
            self.assertEqual(datei.with_suffix('.defekt').read_text(encoding='utf-8'), inhalt)

    def test_zu_jedem_fund_die_sichtung_und_ein_bild(self):
        zwei = [('Tasse', 1.0, 1.0, 0.8, 0.5), ('Flasche', 2.0, 1.0, 0.8, 0.9), ('Tasse', 1.05, 1.0, 0.8, 0.7)]
        for i in range(3):
            stellen = self.b.bild(zwei, 1000.0 + i)
            self.assertEqual(sorted(stellen.values()), [1, 2], 'die schwaechere Sichtung derselben Tasse faellt weg')
            self.assertEqual([self.b.bild_noetig(nr, 0.7) for nr in stellen], [i == 2, i == 2], 'erst beim dritten Bild')
        self.assertFalse(self.b.bild_noetig(1, 0.72))
        self.assertTrue(self.b.bild_noetig(1, 0.75), 'deutlich besser')
        for nr in (1, 2):
            self.b.bilddatei(nr).parent.mkdir(parents=True, exist_ok=True)
            self.b.bilddatei(nr).write_bytes(b'x')
        self.b.vergessen(1)
        self.assertEqual([self.b.bilddatei(nr).exists() for nr in (1, 2)], [False, True], 'das Bild geht mit')
        self.assertFalse(Fundbuch().bild_noetig(1, 0.9))

    def test_raum_des_roboters_nicht_sein_ort(self):
        m = self.b.meldung(1.0, '', roboter=(6.123, 1.0), bilder=7)
        self.assertEqual((m['roboter_raum'], m['bilder']), ('Flur', 7))
        self.assertNotIn('6.1', json.dumps({**m, 'zeit': 0}))
        self.assertIsNone(self.b.meldung(1.0)['roboter_raum'])

    def test_unsinnige_zahlen_und_ohne_karte(self):
        self.assertEqual(self.b.bild([('Tasse', math.nan, 1.0, 0.8, 0.7)], 1000.0), {})
        with self.assertRaises(ValueError):
            Fundbuch().bild([], 1000.0)

    def test_meldung(self):
        self.sehen(1.0, 1.0, mal=3)
        m = json.loads(json.dumps(self.b.meldung(1010.0, 'Amadeus bewegt sich')))
        self.assertEqual((m['standort_sicher'], m['standort_grund'], m['karte']['name']),
                         (False, 'Amadeus bewegt sich', 'wohnung'))
        self.assertEqual(m['funde'][0]['raum_id'], 'kueche')


if __name__ == '__main__':
    unittest.main()

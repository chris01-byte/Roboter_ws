"""Wann der Sucher zuhoert, geprueft an einer nachgebildeten Kamera mit langsamem WLAN.

Die Kamera verhaelt sich wie der Treiber (depthai-core): Je Bildstrom verschickt
ein Faden die Bilder der Reihe nach, bis zu 28 warten davor, und ohne Zuhoerer
fallen sie sofort weg. Zeit und Leitung sind erfunden, kein ROS.
"""
from collections import deque
from pathlib import Path
import unittest

from semantic_perception.zuhoeren import Abruf, Zuhoeren

PAKET = Path(__file__).resolve().parents[1]
GROESSE = {'farbe': 41e3, 'tiefe': 159e3}       # Bytes je Bild, wie am 27.12.2026 gemessen
SCHRITT = 0.02


def paar_waehlen(farbe, tiefe, jetzt, alter, versatz):
    """Wie select_freshest_pair im Knoten, ohne dessen numpy und OpenCV."""
    passend = [(min(f, t), -abs(f - t), f, t) for f, an_f in farbe for t, an_t in tiefe
               if jetzt - an_f <= alter and jetzt - an_t <= alter and abs(f - t) <= versatz]
    return max(passend)[2:] if passend else None


def ablauf(mbit, zuhoeren, sekunden=60, je_s=(5.0, 2.0), alter=10.0, plaetze=60, suche_bis=None, uhr=0.0):
    """Eine Suche nachspielen. Gibt [(Zeit, Alter des Bildes)] je ausgewertetem Paar zurueck.

    ``mbit``: Tempo der Leitung, Zahl oder Funktion der Zeit. ``zuhoeren`` None: immer zuhoeren.
    ``uhr``: So viel geht die Uhr der Kamera vor.
    """
    tempo = mbit if callable(mbit) else (lambda t: mbit)
    wartet = {k: deque() for k in GROESSE}
    rest = dict.fromkeys(GROESSE, 0.0)
    da = {k: deque(maxlen=plaetze) for k in GROESSE}
    naechstes = dict(zip(GROESSE, (0.0, 0.04)))
    funde, letztes, an, verschickt = [], None, zuhoeren is None, 0.0
    for i in range(int(sekunden / SCHRITT)):
        t = i * SCHRITT
        if zuhoeren is not None and i % 10 == 0:
            if suche_bis is None or t < suche_bis:
                zuhoeren.anfrage(t)
            vorher, an = an, zuhoeren.takt(t)
            if an and not vorher:
                for k in da:
                    da[k].clear()
        for k, fps in zip(GROESSE, je_s):
            if t >= naechstes[k]:
                naechstes[k] += 1.0 / fps
                if len(wartet[k]) < 28:
                    wartet[k].append(t + uhr)
            if not an and rest[k] <= 0.0:
                wartet[k].clear()
            elif wartet[k] and rest[k] <= 0.0:
                rest[k] = GROESSE[k]
        senden = [k for k in rest if rest[k] > 0.0]
        for k in senden:
            menge = tempo(t) * 1e6 / 8 * SCHRITT / len(senden)
            rest[k] -= menge
            verschickt += menge
            if rest[k] <= 0.0 and wartet[k]:
                aufnahme = wartet[k].popleft()
                if an:
                    da[k].append((aufnahme, t))
                    if zuhoeren is not None:
                        zuhoeren.bild(k, aufnahme, t)
        if i % 50 == 0:                                 # einmal je Sekunde auswerten
            paar = paar_waehlen(da['farbe'], da['tiefe'], t, alter, 0.2)
            if paar is not None and (zuhoeren.paar(paar[0], t) if zuhoeren else paar != letztes):
                letztes = paar
                funde.append((t, t + uhr - min(paar)))
    return funde, verschickt * 8e-6 / sekunden


class Stau(unittest.TestCase):
    def test_so_war_es_am_27_12(self):
        """Immer zuhoeren, 2 s Geduld: Nach kurzer Zeit passt nichts mehr zusammen."""
        funde, _ = ablauf(5.5, None, je_s=(5.0, 5.0), alter=2.0, plaetze=10)
        self.assertGreater(len(funde), 0)
        self.assertLess(funde[-1][0], 15.0)

    def test_kurz_weghoeren_haelt_die_bilder_frisch(self):
        for mbit, je_s, mindestens in ((30, (5.0, 5.0), 55), (5.5, (5.0, 5.0), 35), (5.5, (5.0, 2.0), 55),
                                       (2.0, (5.0, 2.0), 20), (1.0, (5.0, 2.0), 5)):
            with self.subTest(mbit=mbit, je_s=je_s):
                funde, _ = ablauf(mbit, Zuhoeren(), je_s=je_s)
                self.assertGreaterEqual(len(funde), mindestens)
                self.assertLess(max(alter for _, alter in funde), 7.0)
                self.assertGreater(funde[-1][0], 45.0, 'bis zum Schluss')

    def test_genug_wlan_dann_nie_weghoeren(self):
        zuhoeren = Zuhoeren()
        ablauf(5.5, zuhoeren)
        self.assertEqual(zuhoeren.pausen, 0)

    def test_aussetzer(self):
        """Steht die Leitung 6 s, geht es danach mit frischen Bildern weiter."""
        funde, _ = ablauf(lambda t: 0.01 if 20 <= t < 26 else 8.0, Zuhoeren())
        danach = [alter for t, alter in funde if t > 30]
        self.assertGreater(len(danach), 25)
        self.assertLess(max(danach), 2.0)

    def test_uhren_gehen_verschieden(self):
        for uhr in (-3600.0, 40.0):
            with self.subTest(uhr=uhr):
                zuhoeren = Zuhoeren()
                self.assertGreater(len(ablauf(5.5, zuhoeren, uhr=uhr)[0]), 55)
                self.assertEqual(zuhoeren.pausen, 0)

    def test_ohne_suche_kein_bild_im_wlan(self):
        zuhoeren = Zuhoeren(halten_s=10.0)
        self.assertEqual(ablauf(5.5, zuhoeren, suche_bis=0.0), ([], 0.0))
        funde, _ = ablauf(5.5, zuhoeren, suche_bis=20.0)
        self.assertLess(funde[-1][0], 31.0)
        self.assertFalse(zuhoeren.an)


class Regel(unittest.TestCase):
    def test_haelt_nach_der_letzten_anfrage_noch_zehn_sekunden(self):
        z = Zuhoeren(halten_s=10.0)
        self.assertFalse(z.takt(0.0))
        z.anfrage(1.0)
        self.assertTrue(z.takt(1.0))
        self.assertTrue(z.paar(5.0, 5.1))
        self.assertFalse(z.paar(5.0, 6.0), 'jedes Bild nur einmal')
        self.assertTrue(z.takt(10.9))
        self.assertFalse(z.takt(11.0))
        self.assertEqual(z.fertig(11.0), '10 s zugehoert, 1 Bildpaare ausgewertet (erstes nach 4.1 s), laengste Luecke 4.1 s, '
                                         '0-mal weggehoert')
        self.assertIsNone(z.fertig(11.2), 'nur einmal melden')

    def test_in_der_fahrt_still_und_danach_weiter(self):
        z = Zuhoeren(halten_s=100.0)
        z.anfrage(0.0)
        self.assertFalse(z.takt(0.0, darf=False))
        self.assertTrue(z.takt(20.0))
        z.paar(1.0, 21.0)
        self.assertFalse(z.takt(22.0, darf=False))
        self.assertFalse(z.takt(60.0, darf=False))
        self.assertTrue(z.takt(60.2), 'gleich nach dem Anhalten')
        z.paar(2.0, 61.0)
        self.assertTrue(z.takt(69.9))
        self.assertLess(z.luecke, 1.5, 'die Fahrt zaehlt nicht als Luecke')
        self.assertEqual(z.pausen, 0)

    def test_verzug_zaehlt_gegen_das_puenktlichste_bild(self):
        z = Zuhoeren(verzug_s=2.0, pause_s=2.0)
        z.anfrage(0.0)
        z.takt(0.0)
        z.bild('tiefe', 100.0, 0.5)
        z.bild('farbe', 100.0, 0.1)
        z.bild('tiefe', 101.0, 3.4)
        self.assertTrue(z.takt(3.4), 'erst 1,9 s spaeter als das erste')
        z.bild('tiefe', 101.5, 4.1)
        self.assertFalse(z.takt(4.2), 'jetzt 2,1 s')
        self.assertFalse(z.takt(6.1))
        self.assertTrue(z.takt(6.2), 'nach der Pause wieder')
        z.bild('tiefe', 106.0, 6.6)
        self.assertTrue(z.takt(6.8), 'das alte Mass gilt nicht mehr')

    def test_lange_kein_paar_dann_neu_anmelden(self):
        z = Zuhoeren(stille_s=10.0, halten_s=100.0)
        z.anfrage(0.0)
        self.assertTrue(z.takt(0.0))
        self.assertTrue(z.takt(9.9))
        self.assertFalse(z.takt(10.1))
        self.assertTrue(z.takt(12.2))
        self.assertTrue(z.takt(22.0), 'die Frist beginnt neu')
        self.assertEqual(z.pausen, 1)

    def test_falsche_zeiten(self):
        with self.assertRaises(ValueError):
            Zuhoeren(pause_s=0.0)
        with self.assertRaises(ValueError):
            Abruf(frist_s=0.0)


class AufAbruf(unittest.TestCase):
    def test_das_naechste_erst_wenn_eins_da_ist(self):
        a = Abruf()
        self.assertFalse(a.takt(0.0), 'niemand sucht')
        a.anfrage(1.0)
        self.assertEqual([a.takt(1.0), a.takt(1.2), a.takt(4.0)], [True, False, False])
        self.assertTrue(a.paar(3.5, 4.1))
        self.assertFalse(a.paar(3.5, 4.3))
        self.assertEqual([a.takt(4.4), a.takt(4.6)], [True, False])
        self.assertFalse(a.takt(11.0), 'seit 10 s fragt niemand')
        self.assertEqual(a.fertig(11.0), '10 s zugehoert, 1 Bildpaare ausgewertet (erstes nach 3.1 s), laengste Luecke 3.1 s, '
                                         '0-mal nachgefragt')

    def test_verloren_gegangen(self):
        a = Abruf(halten_s=100.0, frist_s=8.0)
        a.anfrage(0.0)
        self.assertTrue(a.takt(0.0))
        self.assertFalse(a.takt(7.9))
        self.assertTrue(a.takt(8.1))
        self.assertFalse(a.takt(8.3))
        self.assertEqual(a.pausen, 1)

    def test_in_der_fahrt_keins_und_danach_sofort(self):
        a = Abruf(halten_s=100.0)
        a.anfrage(0.0)
        self.assertTrue(a.takt(0.0))
        self.assertFalse(a.takt(1.0, darf=False))
        self.assertFalse(a.takt(60.0, darf=False))
        self.assertTrue(a.takt(60.2))
        a.paar(61.0, 61.4)
        self.assertLess(a.luecke, 1.5, 'die Fahrt zaehlt nicht als Luecke')


if __name__ == '__main__':
    unittest.main()

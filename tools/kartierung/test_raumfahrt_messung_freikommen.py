"""Auswertung 6 von raumfahrt_messung.py: Freikommen, was wäre gewesen (Teil A).

Paket Freikommen, Commit F12 (Entwurf Freikommen 3.8 Teil A, Entscheidung 4.2).
Reine Rechnung an gespielten Reihen (gerade Anfahrt, Drehen, Rückwärts,
Regler ohne Halt, Haltebereich, Vorschau, kein Scan) und ein Durchlauf mit
einer gebauten Aufzeichnung (zwei Fahrten: gerade an eine Engstelle, kurz an
eine Engstelle). Der Bericht nennt nur Zahlen, keine Koordinaten.
"""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
sys.path.insert(0, str(HIER))

import raumfahrt_messung as rm  # noqa: E402

BS = rm.freikommen_bausteine()
# Odometrie weit weg von allen Zahlen des Berichts (darf nie darin stehen)
X0, Y0 = 7.31415, 4.27182


def reihen(abschnitte, takt=0.02):
    """Odometrie aus Abschnitten (dauer_s, v, w); Lage integriert ab (X0, Y0, 0)."""
    t, x, y, g, v, w = [0.0], [X0], [Y0], [0.0], [0.0], [0.0]
    for dauer, vv, ww in abschnitte:
        for _ in range(int(round(dauer / takt))):
            gn = g[-1] + ww * takt
            x.append(x[-1] + vv * takt * math.cos(gn))
            y.append(y[-1] + vv * takt * math.sin(gn))
            g.append(gn)
            t.append(t[-1] + takt)
            v.append(vv)
            w.append(ww)
    return [np.asarray(a, dtype=float) for a in (t, x, y, g, v, w)]


def befehle(abschnitte, takt=0.05, beginn=0.0):
    """(t, v, w) mit 20 Hz aus Abschnitten (dauer_s, v, w); None: schweigt."""
    t, v, w = [], [], []
    jetzt = beginn
    for dauer, vv, ww in abschnitte:
        for _ in range(int(round(dauer / takt))):
            if vv is not None:
                t.append(jetzt)
                v.append(vv)
                w.append(ww)
            jetzt += takt
    return np.asarray(t), np.asarray(v), np.asarray(w)


def engstelle(y=0.32):
    """Laserpunkte in base_link: Pfosten links und rechts 7 cm neben der Kontur."""
    return np.array([(0.02 * k - 0.1, s * y) for k in range(20) for s in (1, -1)])


LASER = (0.245, 0.0, math.pi / 2)


def rechnen(odom, regler, tor, fahrten, scans=None):
    t, x, y, g, v, w = odom
    halte = rm.freikommen_halte(t, v, w, fahrten)
    rm.freikommen_teil_a(BS, t, x, y, g, v, w, regler, tor, fahrten, halte)
    for h in halte:
        for k in range(2):
            punkte = engstelle() if scans is None else scans
            if punkte is not False:
                rm.freikommen_scan(BS, h, h['t'] - 0.05 * k, punkte, LASER)
    return rm.freikommen_entscheiden(BS, halte)


def gerade_an_die_engstelle(dauer_fahrt=3.0, halt=4.0):
    """1 s stehen, gerade 0,1 m/s, dann Halt; Regler: Fahrt, dann 1,6 s null."""
    odom = reihen([(1.0, 0.0, 0.0), (dauer_fahrt, 0.1, 0.0), (halt, 0.0, 0.0)])
    regler = befehle([(1.0, None, 0.0), (dauer_fahrt, 0.1, 0.0), (1.6, 0.0, 0.0)])
    tor = befehle([(1.0, 0.0, 0.0), (dauer_fahrt, 0.1, 0.0), (halt, 0.0, 0.0)])
    fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 1.0 + dauer_fahrt + halt}]
    return odom, regler, tor, fahrten


class RechnungTest(unittest.TestCase):

    def test_gerade_angefahren_zugelassen(self):
        halte = rechnen(*gerade_an_die_engstelle())
        self.assertEqual(len(halte), 1)
        h = halte[0]
        self.assertEqual(h['anlass'], 'regler')
        self.assertAlmostEqual(h['rueckweg_m'], 0.30, delta=0.021)
        self.assertEqual(h['spur_grund'], '')
        self.assertEqual((h['haltebereich'], h['scans']), (0, 2))
        self.assertGreater(h['rand'], 3)
        self.assertEqual(h['ergebnis'], 'zugelassen')
        self.assertAlmostEqual(h['ziel_m'], h['rueckweg_m'] - 2 * BS.spur.ANHALTEWEG_M)

    def test_lange_gerade_hoechstens_0_40(self):
        h = rechnen(*gerade_an_die_engstelle(dauer_fahrt=8.0))[0]
        self.assertAlmostEqual(h['rueckweg_m'], 0.40, delta=1e-9)
        self.assertAlmostEqual(h['ziel_m'], 0.36, delta=1e-9)

    def test_nach_bogen_nur_so_weit_wie_die_eckenpruefung_des_fahrtors(self):
        """Stand 10: Teil C rechnet wie das Fahrtor seit f62ed4b; aus einem Bogen kommend nur
        so weit, wie die Eckenpruefung auf der geraden Rueckfahrt zulaesst."""
        # 1 s stehen, Bogen (0,1 m/s, 0,25 rad/s, 1 s), 3 s gerade, Halt
        odom = reihen([(1.0, 0.0, 0.0), (2.0, 0.1, 0.0), (1.0, 0.1, 0.25), (3.0, 0.1, 0.0),
                       (4.0, 0.0, 0.0)])
        regler = befehle([(1.0, None, 0.0), (2.0, 0.1, 0.0), (1.0, 0.1, 0.25), (3.0, 0.1, 0.0),
                          (1.6, 0.0, 0.0)])
        tor = befehle([(1.0, 0.0, 0.0), (2.0, 0.1, 0.0), (1.0, 0.1, 0.25), (3.0, 0.1, 0.0),
                       (4.0, 0.0, 0.0)])
        h = rechnen(odom, regler, tor, [{'nr': 1, 'start': 0.9, 'ende_s': 11.0}])[0]
        t, x, y, g, v, _w = odom
        spur = BS.spur.Spur()
        k_halt = int(np.searchsorted(t, h['t'], side='right')) - 1
        for k in range(k_halt + 1):
            if v[k] > 0.01:
                spur.aufnehmen(x[k], y[k], g[k], t[k])
        ohne = spur.rueckweg_m(x[k_halt], y[k_halt], g[k_halt], h['t'])[0]
        mit = spur.rueckweg_m(x[k_halt], y[k_halt], g[k_halt], h['t'],
                              ecke_max_m=BS.gleichlauf.ECKE_MAX_M)[0]
        self.assertLess(mit, ohne)
        self.assertAlmostEqual(h['rueckweg_m'], mit, delta=1e-9)

    def test_nach_drehen_keine_rueckfahrt(self):
        odom = reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (1.0, 0.0, 0.2), (4.0, 0.0, 0.0)])
        regler = befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0), (1.0, 0.0, 0.2), (1.6, 0.0, 0.0)])
        tor = befehle([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (1.0, 0.0, 0.2), (4.0, 0.0, 0.0)])
        h = rechnen(odom, regler, tor, [{'nr': 1, 'start': 0.9, 'ende_s': 9.0}])[0]
        self.assertEqual(h['anlass'], 'regler')
        self.assertEqual(h['rueckweg_m'], 0.0)
        self.assertEqual(h['spur_grund'], 'spur_zu_kurz')
        self.assertEqual(h['ergebnis'], 'spur_zu_kurz')

    def test_vorwaerts_bei_gesperrtem_tor_zaehlt_nicht(self):
        odom, regler, _tor, fahrten = gerade_an_die_engstelle()
        tor = befehle([(8.0, 0.0, 0.0)])
        h = rechnen(odom, regler, tor, fahrten)[0]
        self.assertEqual(h['spur_grund'], 'keine_spur')
        # der Regler hielt selbst (Nullfolge geht vor), die Spur fehlt
        self.assertEqual(h['anlass'], 'regler')
        self.assertEqual(h['ergebnis'], 'keine_spur')
        # ohne eigene Nullfolge: das Tor hielt Fahrt zurück
        regler = befehle([(1.0, None, 0.0), (5.0, 0.1, 0.0)])
        h = rechnen(odom, regler, tor, fahrten)[0]
        self.assertEqual((h['anlass'], h['untergrund']),
                         ('keine_engstelle', 'tor_gesperrt_vorher'))
        self.assertEqual(h['ergebnis'], 'keine_engstelle')

    def test_rueckwaerts_leert_die_spur(self):
        odom = reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (0.5, -0.05, 0.0), (4.0, 0.0, 0.0)])
        regler = befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0), (0.5, 0.0, 0.0), (1.6, 0.0, 0.0)])
        tor = befehle([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (4.5, 0.0, 0.0)])
        h = rechnen(odom, regler, tor, [{'nr': 1, 'start': 0.9, 'ende_s': 8.5}])[0]
        self.assertEqual(h['spur_grund'], 'keine_spur')

    def test_neue_fahrt_leert_spur_und_befehle(self):
        odom, regler, tor, _ = gerade_an_die_engstelle()
        # die Fahrt beginnt erst im Stand nach der Nullfolge: weder Spur noch Befehle
        fahrten = [{'nr': 1, 'start': 6.0, 'ende_s': 8.0}]
        h = rechnen(odom, regler, tor, fahrten)
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0]['spur_grund'], 'keine_spur')
        self.assertEqual((h[0]['anlass'], h[0]['untergrund']), ('keine_engstelle', 'kein_weg'))

    def test_regler_ohne_eigenen_halt(self):
        # geschoben ohne Fortschritt: Regler und Tor fahren, Amadeus steht
        odom = reihen([(12.0, 0.0, 0.0)])
        regler = befehle([(12.0, 0.1, 0.0)])
        tor = befehle([(12.0, 0.1, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.0, 'ende_s': 12.0}]
        halte = rm.freikommen_halte(odom[0], odom[4], odom[5], fahrten)
        for h in halte:
            h['t'] = 11.9                      # nach 10 s ohne Bewegung
        rm.freikommen_teil_a(BS, *odom[:6], regler, tor, fahrten, halte)
        self.assertEqual(halte[0]['anlass'], 'kein_laserhindernis')
        # bewegte er sich in den letzten 10 s, war es kein Halt an einer Engstelle
        odom = reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (4.0, 0.0, 0.0)])
        regler = befehle([(1.0, None, 0.0), (5.0, 0.1, 0.0)])
        tor = befehle([(1.0, 0.0, 0.0), (5.0, 0.1, 0.0), (2.0, 0.0, 0.0)])
        h = rechnen(odom, regler, tor, [{'nr': 1, 'start': 0.9, 'ende_s': 8.0}])[0]
        self.assertEqual((h['anlass'], h['untergrund']), ('keine_engstelle', 'kein_halt'))

    def test_haltebereich_belegt_und_vorschau(self):
        stop = np.vstack([engstelle(), np.array([(0.36, 0.0), (0.36, 0.05), (0.37, -0.05),
                                                 (0.38, 0.1)])])
        h = rechnen(*gerade_an_die_engstelle(), scans=stop)[0]
        self.assertEqual(h['haltebereich'], 4)
        self.assertEqual(h['ergebnis'], 'haltebereich_belegt')
        pfosten = np.vstack([engstelle(), np.array([(0.20 + 0.02 * i, 0.24) for i in range(4)])])
        h = rechnen(*gerade_an_die_engstelle(), scans=pfosten)[0]
        self.assertAlmostEqual(h['vorschau_m'], 0.10)
        self.assertEqual(h['ergebnis'], 'wuerde_belegt')

    def test_nichts_im_rand_und_kein_scan(self):
        h = rechnen(*gerade_an_die_engstelle(), scans=np.zeros((0, 2)))[0]
        self.assertEqual(h['ergebnis'], 'nichts_im_rand')
        h = rechnen(*gerade_an_die_engstelle(), scans=False)[0]
        self.assertEqual(h['ergebnis'], 'kein_scan')

    def test_kurzer_halt_wird_an_seinem_ende_ausgewertet(self):
        odom, regler, tor, fahrten = gerade_an_die_engstelle(halt=1.4)
        halte = rm.freikommen_halte(odom[0], odom[4], odom[5], fahrten)
        self.assertEqual(len(halte), 1)
        self.assertAlmostEqual(halte[0]['dauer_s'], 1.38, delta=0.03)
        self.assertAlmostEqual(halte[0]['t'], halte[0]['beginn'] + halte[0]['dauer_s'])
        odom, regler, tor, fahrten = gerade_an_die_engstelle(halt=0.8)
        self.assertEqual(rm.freikommen_halte(odom[0], odom[4], odom[5], fahrten), [])

    def test_zaehler_je_stelle(self):
        odom = reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (4.0, 0.0, 0.0),
                       (0.1, 0.1, 0.0), (4.0, 0.0, 0.0), (0.1, 0.1, 0.0), (4.0, 0.0, 0.0)])
        regler = befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0), (1.6, 0.0, 0.0), (2.4, None, 0.0),
                          (0.1, 0.1, 0.0), (1.6, 0.0, 0.0), (2.4, None, 0.0),
                          (0.1, 0.1, 0.0), (1.6, 0.0, 0.0)])
        tor = befehle([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (4.0, 0.0, 0.0), (0.1, 0.1, 0.0),
                       (4.0, 0.0, 0.0), (0.1, 0.1, 0.0), (4.0, 0.0, 0.0)])
        halte = rechnen(odom, regler, tor, [{'nr': 1, 'start': 0.9, 'ende_s': 16.5}])
        self.assertEqual([h['ergebnis'] for h in halte], ['zugelassen', 'zugelassen',
                                                          'versuche'])

    def test_zusammenfassung_und_zeilen_ohne_koordinaten(self):
        halte = rechnen(*gerade_an_die_engstelle())
        z = rm.freikommen_zusammenfassen(halte)
        self.assertEqual((z['anzahl'], z['anlass_regler'], z['zugelassen']), (1, 1, 1))
        self.assertEqual(z['ergebnisse'], {'zugelassen': 1})
        text = '\n'.join(rm.freikommen_zeilen(z))
        self.assertIn('Freikommen, was wäre gewesen (Auswertung 6, Teil A', text)
        # 3 s mit 0,1 m/s: Spurpunkte alle 2 cm, Kette 0,298 m, Schritte zu 2 cm
        self.assertIn('Rückfahrt zugelassen 1 (Ziel Median 0,24 m', text)
        self.assertIn('Halt 1 (Fahrt 1, 4,0 s): Anlass regler; Rückweg nach der Spurregel '
                      '0,28 m; Haltebereich 0 und Rand', text)
        for wert in (X0, Y0):
            for stellen in (1, 2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), text)
                self.assertNotIn(f'{wert:.{stellen}f}', text)
        self.assertNotIn('lage', json.dumps(z))
        self.assertEqual(rm.freikommen_zeilen(None), [])
        self.assertIn('nicht berechnet (robot_navigation fehlt)', '\n'.join(
            rm.freikommen_zeilen(rm.freikommen_zusammenfassen([], 'robot_navigation fehlt'))))

    def test_neuer_ausloeser_monitor_haelt_vorn_nav2_will_fahren(self):
        # K-6n an der Türzarge: Amadeus steht, der Regler will 10 s auf der Stelle
        # drehen (0,2 rad/s), das Tor lässt es durch, der Haltebereich ist belegt.
        tuerzarge = np.vstack([engstelle(), np.array([(0.35 + 0.01 * i, -0.1 + 0.02 * i)
                                                      for i in range(8)])])
        odom = reihen([(12.0, 0.0, 0.0)])
        regler = befehle([(12.0, 0.0, 0.2)])
        tor = befehle([(12.0, 0.0, 0.2)])
        fahrten = [{'nr': 1, 'start': 0.0, 'ende_s': 12.0}]
        halte = rm.freikommen_halte(odom[0], odom[4], odom[5], fahrten)
        for h in halte:
            h['t'] = 11.9
        rm.freikommen_teil_a(BS, *odom[:6], regler, tor, fahrten, halte)
        for h in halte:
            for k in range(2):
                rm.freikommen_scan(BS, h, h['t'] - 0.05 * k, tuerzarge, LASER)
        h = rm.freikommen_entscheiden(BS, halte)[0]
        self.assertEqual(h['anlass'], 'kein_laserhindernis')      # alter Auslöser: nein
        self.assertEqual(h['ergebnis'], 'haltebereich_belegt')
        self.assertEqual((h['monitor_haelt'], h['nav2_will'], h['ausloeser_neu']),
                         (True, True, True))
        self.assertLess(h['regler_alter_s'], 0.1)
        z = rm.freikommen_zusammenfassen([h])
        self.assertEqual(z['ausloeser_neu'], 1)
        text = '\n'.join(rm.freikommen_zeilen(z))
        self.assertIn('neuer Auslöser (Kollisionsmonitor hält vorn, Nav2 will fahren; KONZEPT '
                      '10.23) erfüllt 1', text)
        self.assertIn('neuer Auslöser ja (Monitor hält vorn: ja, Nav2 will fahren: ja, letzter '
                      'Reglerbefehl vor 0,0 s)', text)

    def test_neuer_ausloeser_gegenfaelle(self):
        # Regler befahl null (alter Auslöser), Haltebereich belegt: Nav2 will nicht fahren
        stop = np.vstack([engstelle(), np.array([(0.36, 0.0), (0.36, 0.05), (0.37, -0.05),
                                                 (0.38, 0.1)])])
        h = rechnen(*gerade_an_die_engstelle(), scans=stop)[0]
        self.assertEqual((h['monitor_haelt'], h['nav2_will'], h['ausloeser_neu']),
                         (True, False, False))
        # Haltebereich frei oder bis 3 Punkte (der Monitor hält ab 4): Monitor hält nicht
        h = rechnen(*gerade_an_die_engstelle())[0]
        self.assertEqual((h['monitor_haelt'], h['ausloeser_neu']), (False, False))
        drei = np.vstack([engstelle(), np.array([(0.36, 0.0), (0.36, 0.05), (0.37, -0.05)])])
        h = rechnen(*gerade_an_die_engstelle(), scans=drei)[0]
        self.assertEqual((h['haltebereich'], h['monitor_haelt']), (3, False))
        # kein Scan: nicht beurteilbar
        h = rechnen(*gerade_an_die_engstelle(), scans=False)[0]
        self.assertIsNone(h['ausloeser_neu'])
        text = '\n'.join(rm.freikommen_zeilen(rm.freikommen_zusammenfassen([h])))
        self.assertIn('neuer Auslöser nicht beurteilbar', text)
        # Regler schweigt seit mehr als FK_NAV2_WILL_S (letzter Befehl Fahrt)
        odom = reihen([(6.0, 0.0, 0.0)])
        regler = befehle([(3.0, 0.0, 0.2), (3.0, None, 0.0)])
        tor = befehle([(6.0, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.0, 'ende_s': 6.0}]
        halte = rm.freikommen_halte(odom[0], odom[4], odom[5], fahrten)
        for h in halte:
            h['t'] = 5.9
        rm.freikommen_teil_a(BS, *odom[:6], regler, tor, fahrten, halte)
        for h in halte:
            rm.freikommen_scan(BS, h, h['t'], stop, LASER)
        h = rm.freikommen_entscheiden(BS, halte)[0]
        self.assertGreater(h['regler_alter_s'], rm.FK_NAV2_WILL_S)
        self.assertEqual((h['monitor_haelt'], h['nav2_will'], h['ausloeser_neu']),
                         (True, False, False))

    # --- Teil D: Annäherung statt Halt (Weg B) ---------------------------------
    def test_teil_d_rechnung_wie_nav2_approach(self):
        poly = rm.fd_kontur()
        self.assertEqual(poly, ((0.33, 0.25), (0.33, -0.25), (-0.13, -0.25), (-0.13, 0.25)))
        # Wand quer 7 cm vor der gepolsterten Vorderkante (x 0,40)
        wand = [(0.40, -0.3 + 0.02 * i) for i in range(31)]
        self.assertEqual(rm.annaeherung_zeit(wand, -0.036, 0.0, poly), -1.0)   # zurück frei
        vor = rm.annaeherung_zeit(wand, 0.05, 0.0, poly)                        # 7 cm bei 5 cm/s
        self.assertGreaterEqual(vor, 1.2)
        self.assertLessEqual(vor, 1.4)
        # Drehen mit 0,2 rad/s: in 2,0 s 23°, die Ecken (0,33 | ±0,25) reichen dann bis
        # x 0,40 m. Eine Wand bei 0,37 m erreichen sie nach 1,1 s, bei 0,40 und 0,45 m nicht.
        dicht = [(0.37, -0.3 + 0.01 * i) for i in range(61)]
        self.assertAlmostEqual(rm.annaeherung_zeit(dicht, 0.0, 0.2, poly), 1.1)
        self.assertAlmostEqual(rm.annaeherung_zeit(dicht, 0.0, -0.2, poly), 1.1)
        self.assertEqual(rm.annaeherung_zeit(dicht, -0.036, 0.0, poly), -1.0)
        self.assertEqual(rm.annaeherung_zeit(wand, 0.0, 0.2, poly), -1.0)
        weit = [(0.45, -0.3 + 0.02 * i) for i in range(31)]
        self.assertEqual(rm.annaeherung_zeit(weit, 0.0, 0.2, poly), -1.0)
        self.assertEqual(rm.annaeherung_zeit(weit, 0.0, -0.2, poly), -1.0)
        # Drehrichtung: ein Pfosten rechts vorn (r 0,40 m) liegt beim Linksdrehen nach
        # 0,7 s in der Kontur (die rechte Vorderkante schwenkt nach vorn), beim
        # Rechtsdrehen nie (bis 23°)
        pfosten = [(0.36 + 0.002 * i, -0.18 + 0.002 * j) for i in range(3) for j in range(2)]
        self.assertAlmostEqual(rm.annaeherung_zeit(pfosten, 0.0, 0.2, poly), 0.7)
        self.assertEqual(rm.annaeherung_zeit(pfosten, 0.0, -0.2, poly), -1.0)
        # Bogen (0,1 m/s, 0,5 rad/s): die Geschwindigkeit dreht in jedem Schritt mit
        # (projectState); links neben Amadeus ein Pfosten, den er erst im Bogen trifft
        links = [(0.10 + 0.003 * i, 0.35 + 0.003 * j) for i in range(3) for j in range(2)]
        self.assertAlmostEqual(rm.annaeherung_zeit(links, 0.1, 0.5, poly), 1.4)
        # statisch: ab 3 Punkten in der Kontur Halt, auch rückwärts (wie Nav2, >=)
        drin = [(0.30, 0.0), (0.30, 0.05), (0.30, -0.05)]
        self.assertEqual(rm.annaeherung_zeit(drin, -0.036, 0.0, poly), 0.0)
        self.assertEqual(rm.annaeherung_zeit(drin[:2], -0.036, 0.0, poly), -1.0)
        # Berührung im ersten Schritt meldet die Zeit 0 (Halt)
        nah = [(0.335, -0.1 + 0.02 * i) for i in range(11)]
        self.assertEqual(rm.annaeherung_zeit(nah, 0.1, 0.0, poly), 0.0)
        # Strahlverfahren wie Polygon::isPointInside
        self.assertTrue(rm._fd_drin(0.0, 0.0, poly))
        self.assertFalse(rm._fd_drin(0.34, 0.0, poly))
        self.assertFalse(rm._fd_drin(0.0, 0.26, poly))

    def test_teil_d_tuerzarge_durchlauf_und_zeilen(self):
        tuerzarge = np.vstack([engstelle(), np.array([(0.40, -0.12 + 0.02 * i)
                                                      for i in range(13)])])
        odom = reihen([(12.0, 0.0, 0.0)])
        regler = befehle([(12.0, 0.0, -0.2)])
        tor = befehle([(12.0, 0.0, -0.2)])
        fahrten = [{'nr': 2, 'start': 0.0, 'ende_s': 12.0}]
        halte = rm.freikommen_halte(odom[0], odom[4], odom[5], fahrten)
        for h in halte:
            h['t'] = 11.9
        rm.freikommen_teil_a(BS, *odom[:6], regler, tor, fahrten, halte)
        self.assertEqual(halte[0]['nav2_befehl'], (0.0, -0.2))
        for h in halte:
            for k in range(3):                          # drei Scans, zwei zählen
                rm.annaeherung_scan(h, h['t'] - 0.05 * k, tuerzarge)
            rm.annaeherung_scan(h, h['t'] + 2.0, tuerzarge)    # zu weit weg: zählt nicht
        self.assertEqual(len(halte[0]['fd_scans']), 2)
        z = rm.annaeherung_zusammenfassen(halte)
        self.assertNotIn('fd_scans', halte[0])
        self.assertEqual((z['anzahl'], z['mit_scan'], z['nav2_bekannt']), (1, 1, 1))
        self.assertEqual((z['zurueck_frei'], z['kontur_belegt']), (1, 0))
        text = '\n'.join(rm.annaeherung_zeilen(z))
        self.assertIn('Freikommen, Annäherung statt Halt (Auswertung 6, Teil D; Weg B, KONZEPT '
                      '10.23; nachgerechnet wie nav2_collision_monitor unter Humble (approach)', text)
        self.assertIn('Halt 1 (Fahrt 2, ', text)
        self.assertIn('Nav2-Befehl (0,00 m/s, -0,20 rad/s): ', text)
        self.assertIn('gerade zurück: frei', text)
        for wert in (X0, Y0):
            for stellen in (1, 2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), text)
        json.dumps(z)
        # ohne Scan und mit fehlendem Baustein
        leer = [{'fahrt': 1, 'dauer_s': 2.0, 't': 1.0}]
        self.assertIn('Halt 1 (Fahrt 1, 2,0 s): kein Scan',
                      '\n'.join(rm.annaeherung_zeilen(rm.annaeherung_zusammenfassen(leer))))
        self.assertIn('nicht berechnet (robot_navigation fehlt)', '\n'.join(
            rm.annaeherung_zeilen(rm.annaeherung_zusammenfassen([], 'robot_navigation fehlt'))))
        self.assertEqual(rm.annaeherung_zeilen(None), [])

    def test_teil_d_strenger_von_zwei_scans(self):
        self.assertEqual(rm._fd_schlechter(None, -1.0), -1.0)
        self.assertEqual(rm._fd_schlechter(-1.0, 0.8), 0.8)
        self.assertEqual(rm._fd_schlechter(0.8, -1.0), 0.8)
        self.assertEqual(rm._fd_schlechter(0.8, 0.3), 0.3)
        self.assertEqual(rm._fd_text(-1.0), 'frei')
        self.assertEqual(rm._fd_text(0.0), 'Halt')
        self.assertEqual(rm._fd_text(1.0), 'gebremst auf 50 % (Berührung nach 1,0 s)')

    def test_konstanten_wie_fahrtor_und_monitor(self):
        tor = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
               / 'cmd_vel_mission_gate.py').read_text(encoding='utf-8')
        self.assertIn('FREIKOMMEN_HALTEBEREICH = ((0.43, 0.25), (0.43, -0.25), (0.31, -0.25),\n'
                      '                           (0.31, 0.25))', tor)
        self.assertEqual(rm.FK_HALTEBEREICH, ((0.43, 0.25), (0.43, -0.25), (0.31, -0.25),
                                              (0.31, 0.25)))
        self.assertEqual(rm.FK_HALT_MEHR_ALS, 3)
        self.assertIn(f'FREIKOMMEN_MAX_JE_FAHRT = {rm.FK_JE_FAHRT}\n', tor)
        self.assertIn(f'FREIKOMMEN_MAX_JE_STELLE = {rm.FK_JE_STELLE}\n', tor)
        self.assertIn('FREIKOMMEN_RUHE_MPS = 0.01\n', tor)
        self.assertIn('FREIKOMMEN_RUHE_RADPS = 0.03\n', tor)
        self.assertEqual((rm.FK_STEHEN_V, rm.FK_STEHEN_W), (0.01, 0.03))
        # gepolsterte Konturlänge wie FREIKOMMEN_STELLE_M
        self.assertAlmostEqual(rm.FK_STELLE_M, BS.spur.HECK_M + BS.spur.BUG_M
                               + 2 * BS.spur.RAND_M)


try:
    import rosbag2_py
    from rclpy.serialization import serialize_message
    from geometry_msgs.msg import TransformStamped, Twist
    from nav2_msgs.msg import BehaviorTreeLog, BehaviorTreeStatusChange
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import LaserScan
    from tf2_msgs.msg import TFMessage
    import test_raumfahrt_messung as basis
    ROS = True
except ImportError:          # pragma: no cover
    ROS = False


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class DurchlaufFreikommenTest(unittest.TestCase):
    """Gebaute Aufzeichnung: Fahrt 1 gerade an eine Engstelle (zugelassen), Fahrt 2
    nur 5 cm an dieselbe Art Engstelle (Spur zu kurz)."""

    T0 = 2000.0

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.pfad = cls.tmp / 'aufz'
        cls.bauen(cls.pfad)
        cls.e = rm.auswerten(cls.pfad, drehgrenze=20.0, vollscan=False, lagepruefung=False)
        cls.text = rm.bericht_text(cls.e)

    @staticmethod
    def zustand(s):
        """(x, v) der Fahrt in Weltkoordinaten (Gier 0)."""
        if s < 1.0:
            return X0, 0.0
        if s < 4.0:
            return X0 + 0.1 * (s - 1.0), 0.1
        if s < 14.0:
            return X0 + 0.3, 0.0
        if s < 14.5:
            return X0 + 0.3 + 0.1 * (s - 14.0), 0.1
        return X0 + 0.35, 0.0

    @staticmethod
    def regler(s):
        if 1.0 <= s < 4.0 or 14.0 <= s < 14.5:
            return 0.1
        if 4.0 <= s < 5.6 or 14.5 <= s < 16.1:
            return 0.0
        return None

    @classmethod
    def bauen(cls, pfad):
        T0 = cls.T0
        schreiber = rosbag2_py.SequentialWriter()
        schreiber.open(rosbag2_py.StorageOptions(uri=str(pfad), storage_id='sqlite3'),
                       rosbag2_py.ConverterOptions('cdr', 'cdr'))
        typen = {'/tf': 'tf2_msgs/msg/TFMessage', '/tf_static': 'tf2_msgs/msg/TFMessage',
                 '/odom': 'nav_msgs/msg/Odometry', '/scan_normiert': 'sensor_msgs/msg/LaserScan',
                 '/cmd_vel_nav_raw': 'geometry_msgs/msg/Twist',
                 '/cmd_vel_nav': 'geometry_msgs/msg/Twist',
                 '/behavior_tree_log': 'nav2_msgs/msg/BehaviorTreeLog'}
        for i, (name, typ) in enumerate(typen.items()):
            try:
                meta = rosbag2_py.TopicMetadata(id=i, name=name, type=typ,
                                                serialization_format='cdr')
            except TypeError:
                meta = rosbag2_py.TopicMetadata(name=name, type=typ, serialization_format='cdr')
            schreiber.create_topic(meta)
        nachrichten = []

        def tr(eltern, kind, t, x, y, g):
            m = TransformStamped()
            m.header.frame_id, m.child_frame_id = eltern, kind
            m.header.stamp = basis.zeit(t)
            m.transform.translation.x, m.transform.translation.y = x, y
            m.transform.rotation = basis.quat(g)
            return m
        nachrichten.append((T0, '/tf_static', TFMessage(transforms=[
            tr('base_link', 'laser_frame', T0, 0.245, 0.0, math.pi / 2)])))
        for k in range(0, 1300):                       # 26 s, 50 Hz
            s = k * 0.02
            x, v = cls.zustand(s)
            o = Odometry()
            o.header.stamp = basis.zeit(T0 + s)
            o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
            o.pose.pose.position.x, o.pose.pose.position.y = x, Y0
            o.pose.pose.orientation = basis.quat(0.0)
            o.twist.twist.linear.x = v
            nachrichten.append((T0 + s + 0.01, '/odom', o))
            nachrichten.append((T0 + s + 0.01, '/tf', TFMessage(transforms=[
                tr('odom', 'base_link', T0 + s, x, Y0, 0.0)])))
            if k % 5 == 0:
                rv = cls.regler(s)
                if rv is not None:
                    tw = Twist()
                    tw.linear.x = rv
                    nachrichten.append((T0 + s + 0.01, '/cmd_vel_nav_raw', tw))
                tw = Twist()
                tw.linear.x = v
                nachrichten.append((T0 + s + 0.011, '/cmd_vel_nav', tw))
        # Scans 10 Hz: Wände links und rechts 0,32 m neben der Mitte (Laserrahmen)
        n = 720
        winkel = [-math.pi + 2 * math.pi * i / n for i in range(n)]
        for k in range(0, 260):
            s = k * 0.1 + 0.05
            ranges = []
            for a in winkel:
                phi = a + math.pi / 2                 # Richtung in base_link
                sn = math.sin(phi)
                r = math.inf
                if abs(sn) > 1e-6:
                    kandidat = 0.32 / abs(sn)
                    xb = 0.245 + kandidat * math.cos(phi)
                    if -0.2 <= xb <= 1.1:
                        r = kandidat
                ranges.append(r)
            scan = LaserScan()
            scan.header.frame_id = 'laser_frame'
            scan.header.stamp = basis.zeit(T0 + s)
            scan.angle_min = -math.pi
            scan.angle_increment = 2 * math.pi / n
            scan.angle_max = scan.angle_min + scan.angle_increment * (n - 1)
            scan.range_min, scan.range_max = 0.05, 25.0
            scan.scan_time, scan.time_increment = 0.1, 0.1 / n
            scan.ranges = [float(r) for r in ranges]
            nachrichten.append((T0 + s + 0.02, '/scan_normiert', scan))
        for t, a, b in ((0.9, 'IDLE', 'RUNNING'), (12.0, 'RUNNING', 'FAILURE'),
                        (13.9, 'IDLE', 'RUNNING'), (25.0, 'RUNNING', 'FAILURE')):
            log = BehaviorTreeLog()
            log.timestamp = basis.zeit(T0 + t + 0.02)
            ev = BehaviorTreeStatusChange()
            ev.timestamp, ev.node_name, ev.previous_status, ev.current_status = \
                basis.zeit(T0 + t), 'Raumfahrt', a, b
            log.event_log = [ev]
            nachrichten.append((T0 + t + 0.02, '/behavior_tree_log', log))
        nachrichten.sort(key=lambda m: m[0])
        for t, thema, msg in nachrichten:
            schreiber.write(thema, serialize_message(msg), int(t * 1e9))
        del schreiber

    def test_zwei_halte_einer_zugelassen(self):
        f = self.e['freikommen']
        self.assertEqual(f['anzahl'], 2, f)
        eins, zwei = f['halte']
        self.assertEqual((eins['fahrt'], eins['anlass'], eins['ergebnis']),
                         (1, 'regler', 'zugelassen'))
        self.assertAlmostEqual(eins['rueckweg_m'], 0.30, delta=0.021)
        self.assertEqual(eins['haltebereich'], 0)
        self.assertGreater(eins['rand'], 3)
        self.assertEqual((zwei['fahrt'], zwei['anlass'], zwei['ergebnis']),
                         (2, 'regler', 'spur_zu_kurz'))
        self.assertEqual(zwei['rueckweg_m'], 0.0)

    def test_bericht_ohne_koordinaten(self):
        self.assertIn('Freikommen, was wäre gewesen (Auswertung 6, Teil A', self.text)
        self.assertIn('2 Halt(e) ab 1 s in Fahrten, davon Anlass Regler 2; Rückfahrt '
                      'zugelassen 1', self.text)
        for wert in (X0, Y0, X0 + 0.3, X0 + 0.35):
            for stellen in (2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), self.text)
                self.assertNotIn(f'{wert:.{stellen}f}', self.text)


if __name__ == '__main__':
    unittest.main()

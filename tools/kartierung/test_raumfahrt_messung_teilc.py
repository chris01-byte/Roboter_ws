"""Auswertung 6 Teil C von raumfahrt_messung.py: wann und woraus der Anlass entsteht.

K-6l (KONZEPT 2.24, 10.20 a): An der Küchentür hätte die gerade Spurregel
0,40 m erlaubt, Teil A fand aber „keine_engstelle (kein_halt)“. Teil C zeigt je
Zeile „Controller patience exceeded“ (und je Scheitern von FollowPath und
Frage des Baums) die Zeitreihe der Reglerbefehle davor und den Anlass, den
freikommen_befund.anlass zum Ereignis, danach und zum Takt des Knotens liefert.

Gespielte Aufzeichnungen (Muster von test_raumfahrt_messung_freikommen.py):
Regler sendet 1,5 s null vor der Aufgabe; Regler schweigt 1,6 s; Regler fährt
bis zuletzt (FollowPath scheitert am Fortschritt); kein Weg (Regler lief nicht);
Stillstand erst im Takt nach der Frist von 2 s.
Die Null der Aufgabe liegt wie in Nav2 Humble (controller_server: Fehlerzeile,
publishZeroVelocity, terminate_current) nach der Zeile und vor dem Scheitern
von FollowPath im Baum; je ein Test mit umgekehrtem Empfang.
Dazu der Knoten freikommen selbst (FreikommenAblauf) an denselben Eingängen und
ein Durchlauf mit einer gebauten Aufzeichnung. Nur Zahlen, keine Koordinaten.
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
import test_raumfahrt_messung_freikommen as fk  # noqa: E402

BS = rm.freikommen_bausteine()
X0, Y0 = fk.X0, fk.Y0
EMPFANG_S = 0.005            # Odometrie kommt so lange nach ihrem Stempel an
GEDULD = 'Controller patience exceeded'
KOLLISION = 'RegulatedPurePursuitController detected collision ahead!'


def _plus(reihe, t, v=0.0, w=0.0):
    """Eine Nachricht (t, v, w) in eine Befehlsreihe einfügen (nach Zeit)."""
    tt, vv, ww = (list(a) for a in reihe)
    k = int(np.searchsorted(tt, t))
    tt.insert(k, t)
    vv.insert(k, v)
    ww.insert(k, w)
    return np.asarray(tt), np.asarray(vv), np.asarray(ww)


def _verschieben(reihe, alt_t, neu_t):
    """Die Nachricht bei ``alt_t`` auf ``neu_t`` legen (anderer Empfang)."""
    tt, vv, ww = (np.asarray(a, dtype=float).copy() for a in reihe)
    k = int(np.argmin(np.abs(tt - alt_t)))
    assert abs(tt[k] - alt_t) < 1e-9, (tt[k], alt_t)
    tt[k] = neu_t
    o = np.argsort(tt, kind='stable')
    return tt[o], vv[o], ww[o]


def _kollision(von, bis):
    return [(von + 0.05 * k, KOLLISION) for k in range(int(round((bis - von) / 0.05)))]


def szenario(art):
    """Gespielte Fahrt: dict mit odom (t, x, y, g, v, w), odom_e, regler, tor,
    fahrten, log_s, baum; Zeiten in s ab Beginn."""
    empfang_s = EMPFANG_S
    if art == 'null':
        # Regler hält selbst: 1,5 s null, dann „patience exceeded“ und eine Null
        odom = fk.reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (6.0, 0.0, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0), (1.5, 0.0, 0.0)])
        regler = _plus(regler, 5.501)
        tor = fk.befehle([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (6.0, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 9.9}]
        log_s = _kollision(4.0, 5.5) + [(5.5, GEDULD)]
        baum = [(5.52, 'FollowPath', 'RUNNING', 'FAILURE'),
                (5.53, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE'),
                (5.53, 'Raumfahrt', 'RUNNING', 'FAILURE')]
    elif art == 'schweigt':
        # Regler schweigt 1,6 s (K-6j Fahrt 8 laut Befehlskette), das Tor hält den
        # letzten Befehl 0,25 s und sendet dann null
        odom = fk.reihen([(1.0, 0.0, 0.0), (3.25, 0.1, 0.0), (5.75, 0.0, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0)])
        regler = _plus(regler, 5.551)
        tor = fk.befehle([(1.0, 0.0, 0.0), (3.25, 0.1, 0.0), (5.75, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 9.9}]
        log_s = _kollision(4.0, 5.5) + [(5.55, GEDULD)]
        baum = [(5.57, 'FollowPath', 'RUNNING', 'FAILURE'),
                (5.58, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE'),
                (5.58, 'Raumfahrt', 'RUNNING', 'FAILURE')]
    elif art == 'faehrt':
        # Regler und Tor fahren bis zuletzt, Amadeus steht 12 s (etwas Niedriges);
        # FollowPath scheitert am Fortschritt (keine Zeile „patience“); die Null
        # der Aufgabe kommt wie in Humble vor dem Scheitern im Baum
        odom = fk.reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (13.0, 0.0, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (15.0, 0.1, 0.0)])
        regler = _plus(regler, 15.995)
        tor = fk.befehle([(1.0, 0.0, 0.0), (15.0, 0.1, 0.0), (1.0, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 16.9}]
        log_s = [(16.0, 'Failed to make progress')]
        baum = [(16.0, 'FollowPath', 'RUNNING', 'FAILURE'),
                (16.01, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE'),
                (16.01, 'Raumfahrt', 'RUNNING', 'FAILURE')]
    elif art == 'kein_weg':
        # Fahrt 1 fährt und endet; Fahrt 2 findet keinen Weg, der Regler läuft nie
        odom = fk.reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (18.0, 0.0, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0), (0.5, 0.0, 0.0)])
        tor = fk.befehle([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (18.0, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 6.0}, {'nr': 2, 'start': 8.0, 'ende_s': 21.0}]
        log_s = [(8.5 + 3.5 * k, 'Planner failed to generate a valid path to (#, #)')
                 for k in range(4)]
        baum = ([(0.9, 'Raumfahrt', 'IDLE', 'RUNNING'), (6.0, 'Raumfahrt', 'RUNNING', 'SUCCESS'),
                 (8.0, 'Raumfahrt', 'IDLE', 'RUNNING')]
                + [(8.5 + 3.5 * k, 'ComputePathToPose', 'RUNNING', 'FAILURE') for k in range(4)]
                + [(21.0, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE'),
                   (21.0, 'Raumfahrt', 'RUNNING', 'FAILURE')])
    elif art == 'bremst':
        # Amadeus steht erst nach der Frage: der Knoten wartet auf 0,3 s Stillstand
        # nach Empfang der Odometrie (hier 0,05 s nach dem Stempel)
        empfang_s = 0.05
        odom = fk.reihen([(1.0, 0.0, 0.0), (4.12, 0.1, 0.0), (2.88, 0.0, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (4.0, 0.1, 0.0)])
        regler = _plus(regler, 5.001)
        tor = fk.befehle([(1.0, 0.0, 0.0), (4.0, 0.1, 0.0), (3.0, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 7.9}]
        log_s = [(5.0, GEDULD)]
        baum = [(5.01, 'FollowPath', 'RUNNING', 'FAILURE'),
                (5.02, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE')]
    elif art == 'rollt':
        # Amadeus rollt noch, als der Baum fragt: kein Stillstand binnen 2 s
        odom = fk.reihen([(1.0, 0.0, 0.0), (9.0, 0.1, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (9.0, 0.1, 0.0)])
        tor = fk.befehle([(1.0, 0.0, 0.0), (9.0, 0.1, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 9.9}]
        log_s = [(5.0, GEDULD)]
        baum = [(5.01, 'FollowPath', 'RUNNING', 'FAILURE'),
                (5.02, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE')]
    elif art == 'grenze':
        # der Antrieb läuft nach der Aufgabe noch nach (0,05 m/s); laut Empfang
        # steht Amadeus ab 6,745 s, 0,3 s also erst zwischen 2,00 und 2,05 s nach
        # der Frage (5,02 s): bei 2,00 s 0,275 s, bei 2,05 s 0,325 s
        odom = fk.reihen([(1.0, 0.0, 0.0), (5.72, 0.05, 0.0), (3.0, 0.0, 0.0)])
        regler = fk.befehle([(1.0, None, 0.0), (4.0, 0.1, 0.0)])
        regler = _plus(regler, 5.001)
        tor = fk.befehle([(1.0, 0.0, 0.0), (4.0, 0.1, 0.0), (4.9, 0.0, 0.0)])
        fahrten = [{'nr': 1, 'start': 0.9, 'ende_s': 9.9}]
        log_s = [(5.0, GEDULD)]
        baum = [(5.01, 'FollowPath', 'RUNNING', 'FAILURE'),
                (5.02, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE')]
    else:
        raise ValueError(art)
    return {'odom': odom, 'odom_e': odom[0] + empfang_s, 'regler': regler, 'tor': tor,
            'fahrten': fahrten, 'log_s': sorted(log_s), 'baum': sorted(baum, key=lambda b: b[0])}


def rechnen(s):
    """Teil A (für den Vergleich) und Teil C wie auswerten."""
    t, x, y, g, v, w = s['odom']
    halte = rm.freikommen_halte(t, v, w, s['fahrten'])
    rm.freikommen_teil_a(BS, t, x, y, g, v, w, s['regler'], s['tor'], s['fahrten'], halte)
    ereignisse = rm.freikommen_c_ereignisse(s['log_s'], s['baum'], s['fahrten'])
    return rm.freikommen_teil_c(BS, t, s['odom_e'], x, y, g, v, w, s['regler'], s['tor'],
                                s['fahrten'], ereignisse, halte, s['log_s'])


def anlass(a):
    return (a['anlass'], a['untergrund'])


KEIN_HALT = ('keine_engstelle', 'kein_halt')


class RechnungTest(unittest.TestCase):

    def test_regler_sendet_null_vor_der_aufgabe(self):
        e, = rechnen(szenario('null'))
        self.assertEqual((e['quelle'], e['fahrt']), ('geduld', 1))
        self.assertAlmostEqual(e['followpath_s'], 0.02, places=6)
        self.assertAlmostEqual(e['frage_s'], 0.03, places=6)
        r = e['regler']
        self.assertEqual(r['klasse'], 'null')
        self.assertEqual((r['nullfolge_ende_n'], r['null']), (30, 30))
        self.assertAlmostEqual(r['nullfolge_ende_s'], 1.45, places=6)
        self.assertAlmostEqual(r['nullfolge_laengste_s'], 1.45, places=6)
        self.assertEqual(r['luecken'], [])
        self.assertAlmostEqual(r['fahrt_alter_s'], 1.55, places=6)
        self.assertEqual((r['danach'], r['danach_null']), (1, 1))
        self.assertEqual(e['kollision'], 30)
        # Nullfolge ab 1,25 s: zum Ereignis und danach (die Null nach der Aufgabe
        # verlängert sie) jedes Mal „regler“
        self.assertEqual([anlass(a) for a in e['anlaesse']], [('regler', '')] * 4)
        self.assertEqual([a['nach_s'] for a in e['anlaesse']], list(rm.FKC_NACH_S))
        self.assertAlmostEqual(e['anlaesse'][0]['null_s'], 1.45, places=6)
        self.assertAlmostEqual(e['anlaesse'][1]['null_s'], 1.501, places=6)
        k = e['knoten']
        self.assertEqual(anlass(k), ('regler', ''))
        self.assertEqual(k['nach_frage_s'], 0.0)
        self.assertAlmostEqual(k['nach_s'], 0.03, places=6)
        self.assertEqual(anlass(e['teil_a']), ('regler', ''))
        self.assertAlmostEqual(e['teil_a']['beginn_s'], -1.5, delta=0.03)
        self.assertGreaterEqual(e['rueckweg_m'], BS.spur.ZUL_MIN_M)
        self.assertGreater(e['steht_s'], 1.0)
        self.assertAlmostEqual(e['bewegung']['weg_m'], 0.25, delta=0.01)

    def test_regler_schweigt(self):
        e, = rechnen(szenario('schweigt'))
        r = e['regler']
        self.assertEqual(r['klasse'], 'still_nach_fahrt')
        self.assertEqual((r['null'], r['nullfolge_ende_n'], r['nullfolge_ende_s']), (0, 0, 0.0))
        self.assertEqual(len(r['luecken']), 1)
        luecke = r['luecken'][0]
        self.assertTrue(luecke['bis_ereignis'])
        self.assertAlmostEqual(luecke['laenge_s'], 1.6, places=6)
        self.assertAlmostEqual(luecke['ab_s'], -1.6, places=6)
        self.assertAlmostEqual(r['alter_s'], 1.6, places=6)
        self.assertAlmostEqual(r['fahrt_alter_s'], 1.6, places=6)
        self.assertEqual((r['danach'], r['danach_null']), (1, 1))
        # das Tor sendet weiter (null), ohne Lücke
        self.assertEqual(e['tor']['luecken'], [])
        self.assertEqual(e['tor']['klasse'], 'null')
        self.assertAlmostEqual(e['tor']['nullfolge_ende_s'], 1.3, places=6)
        # Befund K-6l: zu keinem Zeitpunkt „regler“
        null, *danach = e['anlaesse']
        self.assertEqual(anlass(null), KEIN_HALT)
        self.assertEqual((null['null_s'], null['zuletzt_fahrt'], null['bewegt']), (0.0, True, True))
        self.assertAlmostEqual(null['alter_s'], 1.6, places=6)
        self.assertEqual(null['gesperrt_s'], 0.0)
        for a in danach:                       # nach der einen Null: zuletzt null, Folge 0
            self.assertEqual(anlass(a), KEIN_HALT)
            self.assertEqual((a['null_s'], a['zuletzt_fahrt']), (0.0, False))
        self.assertEqual(anlass(e['knoten']), KEIN_HALT)
        self.assertEqual(e['knoten']['nach_frage_s'], 0.0)
        self.assertEqual(anlass(e['teil_a']), KEIN_HALT)
        self.assertAlmostEqual(e['teil_a']['nach_s'], 0.7, delta=0.03)
        # die gerade Spurregel hätte erlaubt (0,325 m gerade angefahren)
        self.assertGreaterEqual(e['rueckweg_m'], BS.spur.ZUL_MIN_M)
        self.assertEqual(e['spur_grund'], '')

    def test_regler_faehrt_bis_zuletzt(self):
        e, = rechnen(szenario('faehrt'))
        self.assertEqual((e['quelle'], e['followpath_s']), ('followpath', 0.0))
        self.assertAlmostEqual(e['frage_s'], 0.01, places=6)
        r = e['regler']
        # die Null der Aufgabe 5 ms vor dem Scheitern im Baum ändert die Klasse nicht
        self.assertEqual(r['klasse'], 'fahrt')
        self.assertAlmostEqual(r['aufgabe_null_s'], -0.005, places=6)
        self.assertAlmostEqual(r['alter_vor_aufgabe_s'], 0.05, places=6)
        # roh mit ihr gezählt
        self.assertEqual((r['null'], r['nullfolge_ende_n'], r['luecken']), (1, 1, []))
        self.assertEqual(r['nullfolge_ende_s'], 0.0)
        self.assertAlmostEqual(r['alter_s'], 0.005, places=6)
        self.assertAlmostEqual(r['fahrt_alter_s'], 0.05, places=6)
        self.assertEqual((r['anzahl'], r['danach']), (81, 0))
        # Der Befund liest die Null wie der Knoten: zum Ereignis zuletzt null,
        # Nullfolge 0 – kein Halt (nicht „kein_laserhindernis“), ebenso danach
        # und beim Takt des Knotens
        for a in e['anlaesse']:
            self.assertEqual(anlass(a), KEIN_HALT)
        self.assertEqual((e['anlaesse'][0]['zuletzt_fahrt'], e['anlaesse'][0]['null_s']),
                         (False, 0.0))
        self.assertFalse(e['anlaesse'][0]['bewegt'])
        self.assertEqual(anlass(e['knoten']), KEIN_HALT)
        # Teil A rechnete 2 s nach Beginn des Stillstands: damals bewegt
        self.assertEqual(anlass(e['teil_a']), KEIN_HALT)
        self.assertAlmostEqual(e['teil_a']['nach_s'], -10.0, delta=0.03)
        self.assertEqual(e['bewegung'], {'weg_m': 0.0, 'drehung_grad': 0.0})

    def test_regler_faehrt_null_der_aufgabe_danach_empfangen(self):
        # Empfang umgekehrt: die Null kommt 1 ms nach dem Scheitern im Baum an
        s = szenario('faehrt')
        s['regler'] = _verschieben(s['regler'], 15.995, 16.001)
        e, = rechnen(s)
        r = e['regler']
        self.assertEqual((r['klasse'], r['aufgabe_null_s'], r['alter_vor_aufgabe_s']),
                         ('fahrt', None, None))
        self.assertEqual((r['null'], r['anzahl'], r['danach'], r['danach_null']),
                         (0, 80, 1, 1))
        # zum Ereignis fährt der Regler noch, das Tor lässt durch, Amadeus bewegt
        # sich seit 12 s nicht; nach der Null und beim Takt des Knotens kein Halt
        self.assertEqual(anlass(e['anlaesse'][0]), ('kein_laserhindernis', ''))
        self.assertFalse(e['anlaesse'][0]['bewegt'])
        for a in e['anlaesse'][1:]:
            self.assertEqual(anlass(a), KEIN_HALT)
        self.assertEqual(anlass(e['knoten']), KEIN_HALT)

    def test_regler_schweigt_null_der_aufgabe_vor_der_zeile_empfangen(self):
        # Empfang umgekehrt: die Null kommt 1 ms vor der Zeile an
        s = szenario('schweigt')
        s['regler'] = _verschieben(s['regler'], 5.551, 5.549)
        e, = rechnen(s)
        r = e['regler']
        self.assertEqual(r['klasse'], 'still_nach_fahrt')
        self.assertAlmostEqual(r['aufgabe_null_s'], -0.001, places=6)
        self.assertAlmostEqual(r['alter_vor_aufgabe_s'], 1.6, places=6)
        self.assertEqual((r['null'], r['nullfolge_ende_n'], r['danach']), (1, 1, 0))
        self.assertEqual(len(r['luecken']), 1)
        self.assertFalse(r['luecken'][0]['bis_ereignis'])
        self.assertAlmostEqual(r['luecken'][0]['laenge_s'], 1.599, places=6)
        # der Anlass bleibt wie mit der Null danach: nie „regler“
        self.assertEqual(anlass(e['knoten']), KEIN_HALT)
        for a in e['anlaesse']:
            self.assertEqual(anlass(a), KEIN_HALT)
        z = rm.freikommen_c_zusammenfassen(BS, [e])
        self.assertEqual((z['regler_klassen'], z['aufgabe_null']), ({'still_nach_fahrt': 1}, 1))
        text = '\n'.join(rm.freikommen_c_zeilen(z))
        self.assertIn('Regler (/cmd_vel_nav_raw) in den 4 s davor (schwieg nach Fahrt, dann Null '
                      'der Aufgabe): 50 Nachrichten, davon null 1; Nullfolge am Ende 1 (0,00 s), '
                      'längste 0,00 s; Lücken über 0,1 s: -1,60 s für 1,60 s; letzte Nachricht '
                      'vor 0,00 s (Null der Aufgabe; die Nachricht davor vor 1,60 s), letzte '
                      'ungleich null vor 1,60 s', text)
        self.assertIn('Regler vor dem Ereignis (ohne die Null der Aufgabe): schwieg nach Fahrt 1; '
                      'Null der Aufgabe vor dem Ereignis abgetrennt: 1', text)

    def test_regler_null_der_aufgabe_in_der_nullfolge(self):
        # sendet der Regler schon null, gehört die Null der Aufgabe zur Folge
        s = szenario('null')
        s['regler'] = _verschieben(s['regler'], 5.501, 5.499)
        e, = rechnen(s)
        r = e['regler']
        self.assertEqual((r['klasse'], r['aufgabe_null_s'], r['nullfolge_ende_n']),
                         ('null', None, 31))
        self.assertEqual(anlass(e['knoten']), ('regler', ''))

    def test_kein_weg_regler_lief_nicht(self):
        e, = rechnen(szenario('kein_weg'))
        self.assertEqual((e['quelle'], e['fahrt'], e['followpath_s'], e['frage_s']),
                         ('frage', 2, None, 0.0))
        r = e['regler']
        self.assertEqual((r['klasse'], r['anzahl']), ('kein_befehl', 0))
        self.assertAlmostEqual(r['alter_s'], 21.0 - 4.45, places=6)
        self.assertAlmostEqual(r['fahrt_alter_s'], 21.0 - 3.95, places=6)
        for a in e['anlaesse']:
            self.assertEqual(anlass(a), ('keine_engstelle', 'kein_weg'))
            self.assertIsNone(a['alter_s'])     # neue Fahrt: kein Reglerbefehl darin
        self.assertEqual(anlass(e['knoten']), ('keine_engstelle', 'kein_weg'))
        self.assertEqual(anlass(e['teil_a']), ('keine_engstelle', 'kein_weg'))
        self.assertEqual((e['rueckweg_m'], e['spur_grund']), (0.0, 'keine_spur'))

    def test_takt_nach_dem_stillstand_laut_empfang(self):
        e, = rechnen(szenario('bremst'))
        # letzte Fahrt 5,12 s (Stempel), Ruhe ab 5,14 s, empfangen 5,19 s; 0,3 s
        # später ist 5,49 s, der nächste Takt nach der Frage (5,02 s) 5,52 s
        self.assertAlmostEqual(e['knoten']['nach_frage_s'], 0.50)
        self.assertEqual(anlass(e['knoten']), KEIN_HALT)
        self.assertIsNone(e['steht_s'])

    def test_kein_stillstand(self):
        e, = rechnen(szenario('rollt'))
        self.assertEqual(e['knoten']['anlass'], 'kein_stillstand')
        # wie der Knoten erst im ersten Takt nach der Frist (> 2,0 s)
        self.assertEqual(rm.FKC_LETZTER_TAKT, 41)
        self.assertAlmostEqual(e['knoten']['nach_frage_s'],
                               rm.FKC_STILLSTAND_FRIST_S + rm.FKC_TAKT_S)
        self.assertIsNone(e['steht_s'])
        self.assertIsNone(e['teil_a'])          # kein Halt ab 1 s

    def test_stillstand_im_takt_nach_der_frist(self):
        # 0,3 s Stillstand erst zwischen 2,00 und 2,05 s nach der Frage: der Knoten
        # rechnet im Takt bei 2,05 s noch den Anlass (nicht „kein_stillstand“)
        e, = rechnen(szenario('grenze'))
        k = e['knoten']
        self.assertEqual(anlass(k), KEIN_HALT)
        self.assertAlmostEqual(k['nach_frage_s'], 2.05)
        self.assertAlmostEqual(k['nach_s'], 2.07, places=6)
        self.assertEqual((k['zuletzt_fahrt'], k['null_s']), (False, 0.0))
        self.assertEqual(e['regler']['klasse'], 'fahrt')
        self.assertEqual(e['regler']['aufgabe_null_s'], None)   # Null nach der Zeile

    def test_ereignisse_paaren(self):
        fahrten = [{'nr': 1, 'start': 0.0, 'ende_s': 100.0}]
        log_s = [(10.0, GEDULD), (30.0, GEDULD), (50.0, KOLLISION)]
        baum = [(10.02, 'FollowPath', 'RUNNING', 'FAILURE'),
                (10.03, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE'),
                # Weg ungültig: der Baum wartete, statt zu fragen
                (30.01, 'FollowPath', 'RUNNING', 'FAILURE'),
                (30.02, 'WegVersperrtWarten', 'IDLE', 'RUNNING'),
                # FollowPath scheitert ohne Zeile, der Baum fragt
                (60.0, 'FollowPath', 'RUNNING', 'FAILURE'),
                (60.0, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE'),
                # eine Frage ohne beides (nach „kein Weg“)
                (80.0, 'RaumfahrtMitWarten', 'RUNNING', 'FAILURE')]
        e = rm.freikommen_c_ereignisse(log_s, baum, fahrten)
        self.assertEqual([x['quelle'] for x in e], ['geduld', 'geduld', 'followpath', 'frage'])
        self.assertEqual([x['t'] for x in e], [10.0, 30.0, 60.0, 80.0])
        self.assertEqual([x['followpath_t'] for x in e], [10.02, 30.01, 60.0, None])
        self.assertEqual([x['frage_t'] for x in e], [10.03, None, 60.0, 80.0])
        self.assertEqual({x['fahrt'] for x in e}, {1})
        # ohne Baumlog: nur die Zeilen, ohne Frage
        e = rm.freikommen_c_ereignisse(log_s, [], fahrten)
        self.assertEqual([(x['quelle'], x['followpath_t'], x['frage_t']) for x in e],
                         [('geduld', None, None)] * 2)
        # außerhalb einer Fahrt
        self.assertIsNone(rm.freikommen_c_ereignisse([(200.0, GEDULD)], [], fahrten)[0]['fahrt'])

    def test_befehle_bis(self):
        t = [0.0, 0.05, 0.10, 0.40, 0.45, 0.50, 0.55, 0.60]
        v = [0.1, 0.0, 0.0, 0.1, 0.0, 0.0, 0.0, 0.0]
        r = rm.befehle_bis(t, v, [0.0] * len(t), 1.0, fenster_s=4.0, danach_s=1.0)
        self.assertEqual((r['anzahl'], r['null'], r['nullfolge_ende_n']), (8, 6, 4))
        self.assertAlmostEqual(r['nullfolge_ende_s'], 0.15)
        self.assertAlmostEqual(r['nullfolge_laengste_s'], 0.15)
        self.assertEqual(len(r['luecken']), 2)
        self.assertAlmostEqual(r['luecken'][0]['laenge_s'], 0.30)
        self.assertAlmostEqual(r['luecken'][0]['ab_s'], -0.90)
        self.assertFalse(r['luecken'][0]['bis_ereignis'])
        self.assertAlmostEqual(r['luecken'][1]['laenge_s'], 0.40)
        self.assertTrue(r['luecken'][1]['bis_ereignis'])
        self.assertEqual(r['klasse'], 'still_nach_null')
        self.assertAlmostEqual(r['fahrt_alter_s'], 0.60)
        # Fenster: was älter ist, zählt nicht mit; NaN gilt als Fahrt (wie der Befund)
        r = rm.befehle_bis(t, v, [0.0] * len(t), 0.62, fenster_s=0.2)
        self.assertEqual((r['anzahl'], r['klasse']), (4, 'null'))
        r = rm.befehle_bis([0.0, 0.05], [0.0, math.nan], [0.0, 0.0], 0.06)
        self.assertEqual((r['null'], r['klasse']), (1, 'fahrt'))
        self.assertAlmostEqual(r['fahrt_alter_s'], 0.01)
        r = rm.befehle_bis([], [], [], 5.0)
        self.assertEqual((r['klasse'], r['alter_s'], r['fahrt_alter_s']),
                         ('kein_befehl', None, None))
        self.assertEqual((r['aufgabe_null_s'], r['alter_vor_aufgabe_s']), (None, None))

    def test_null_der_aufgabe_grenzen(self):
        fahrt = [0.0, 0.05, 0.10]                  # Fahrt bis 0,10 s

        def klasse(nullen, bis, vorher=fahrt, v_vorher=0.1):
            t = list(vorher) + list(nullen)
            v = [v_vorher] * len(vorher) + [0.0] * len(nullen)
            r = rm.befehle_bis(t, v, [0.0] * len(t), bis)
            return r['klasse'], r['aufgabe_null_s']

        # einzelne Null nach Fahrt, bis 0,1 s vor dem Ereignis: Null der Aufgabe
        self.assertEqual(klasse([0.14], 0.15)[0], 'fahrt')
        self.assertAlmostEqual(klasse([0.14], 0.15)[1], -0.01)
        self.assertEqual(klasse([0.14], 0.24)[0], 'fahrt')
        # Fahrt 0,35 s alt, Null 0,05 s: schwieg nach Fahrt, dann Null der Aufgabe
        self.assertEqual(klasse([0.40], 0.45)[0], 'still_nach_fahrt')
        self.assertEqual(klasse([0.14], 0.45), ('still_nach_null', None))   # Null 0,31 s alt
        # älter als 0,1 s: gehört zur Reihe
        self.assertEqual(klasse([0.14], 0.2401 + 0.01), ('null', None))
        # zwei Nullen: eine Nullfolge, keine Null der Aufgabe
        self.assertEqual(klasse([0.10 + 0.05, 0.20], 0.21), ('null', None))
        # nach einer Null: Lücke über 0,3 s trennt ab, bis 0,3 s nicht
        self.assertEqual(klasse([1.0], 1.0, vorher=[0.0, 0.05, 0.69], v_vorher=0.0),
                         ('still_nach_null', 0.0))
        self.assertEqual(klasse([1.0], 1.0, vorher=[0.0, 0.05, 0.71], v_vorher=0.0),
                         ('null', None))
        # nichts davor (auch nicht vor dem Fenster): kein Befehl, dann Null der Aufgabe
        r = rm.befehle_bis([3.0], [0.0], [0.0], 3.05)
        self.assertEqual((r['klasse'], r['alter_vor_aufgabe_s']), ('kein_befehl', None))
        self.assertAlmostEqual(r['aufgabe_null_s'], -0.05)
        # Fahrt nur vor dem Fenster: im Fenster kein Befehl, davor 5 s alt
        r = rm.befehle_bis([0.0, 5.0], [0.1, 0.0], [0.0, 0.0], 5.0)
        self.assertEqual((r['klasse'], r['aufgabe_null_s']), ('kein_befehl', 0.0))
        self.assertAlmostEqual(r['alter_vor_aufgabe_s'], 5.0)
        # NaN gilt als Fahrt (wie der Befund)
        self.assertEqual(klasse([0.14], 0.15, v_vorher=math.nan)[0], 'fahrt')

    def test_zusammenfassung_und_zeilen_ohne_koordinaten(self):
        alle = []
        for art in ('null', 'schweigt', 'faehrt', 'kein_weg'):
            alle.extend(rechnen(szenario(art)))
        z = rm.freikommen_c_zusammenfassen(BS, alle)
        self.assertEqual(z['anzahl'], 4)
        self.assertEqual(z['quellen'], {'followpath': 1, 'frage': 1, 'geduld': 2})
        self.assertEqual(z['regler_klassen'], {'fahrt': 1, 'kein_befehl': 1, 'null': 1,
                                               'still_nach_fahrt': 1})
        self.assertEqual((z['nullfolge_ab_halt'], z['mit_frage'], z['spur_zugelassen']),
                         (1, 4, 3))
        self.assertEqual(z['aufgabe_null'], 1)      # „faehrt“: vor dem Scheitern im Baum
        self.assertEqual(z['anlass_nach'][0]['anlaesse'], {
            'keine_engstelle (kein_halt)': 2, 'keine_engstelle (kein_weg)': 1, 'regler': 1})
        self.assertEqual(z['anlass_knoten'], {'keine_engstelle (kein_halt)': 2,
                                              'keine_engstelle (kein_weg)': 1, 'regler': 1})
        self.assertEqual(z['anlass_teil_a'], {'keine_engstelle (kein_halt)': 2,
                                              'keine_engstelle (kein_weg)': 1, 'regler': 1})
        text = '\n'.join(rm.freikommen_c_zeilen(z))
        self.assertIn('Freikommen, wann der Anlass entsteht (Auswertung 6, Teil C', text)
        self.assertIn('4 Ereignis(se): FollowPath gescheitert (Baumlog) 1, Baum fragt ohne '
                      'Scheitern von FollowPath 1, Zeile „Controller patience exceeded“ 2; '
                      'Baum fragte Freikommen bei 4', text)
        self.assertIn('Regler vor dem Ereignis (ohne die Null der Aufgabe): fuhr bis zuletzt 1, '
                      'kein Befehl in 4 s 1, sendete null 1, schwieg nach Fahrt 1; Null der '
                      'Aufgabe vor dem Ereignis abgetrennt: 1; Nullfolge am Ende ab 1,25 s: 1',
                      text)
        self.assertIn('(fuhr bis zuletzt, dann Null der Aufgabe): 81 Nachrichten, davon null 1',
                      text)
        self.assertIn('Ereignis 2 (Fahrt 1, Zeile „Controller patience exceeded“; FollowPath '
                      'gescheitert +0,02 s, Baum fragte Freikommen +0,03 s)', text)
        self.assertIn('Regler (/cmd_vel_nav_raw) in den 4 s davor (schwieg nach Fahrt): '
                      '49 Nachrichten, davon null 0; Nullfolge am Ende 0 (0,00 s), längste '
                      '0,00 s; Lücken über 0,1 s: -1,60 s für 1,60 s bis zum Ereignis; letzte '
                      'Nachricht vor 1,60 s, letzte ungleich null vor 1,60 s; danach bis 1,0 s: '
                      '1, davon null 1', text)
        self.assertIn('Anlass: beim Ereignis keine_engstelle (kein_halt) [Nullfolge 0,00 s, '
                      'Alter 1,60 s, zuletzt Fahrt, Tor gesperrt 0,00 s, bewegt ja]; +0,2 s '
                      'keine_engstelle (kein_halt) [Nullfolge 0,00 s, Alter 0,20 s, zuletzt null',
                      text)
        self.assertIn('Wie der Knoten: Takt 0,00 s nach der Frage (+0,03 s nach dem Ereignis): '
                      'regler [Nullfolge 1,50 s', text)
        self.assertIn('Teil A: Halt ab -1,29 s, gerechnet bei +0,71 s: keine_engstelle '
                      '(kein_halt); gerade Spurregel zum Ereignis', text)
        self.assertIn('Alter keiner', text)
        for wert in (X0, Y0):
            for stellen in (1, 2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), text)
                self.assertNotIn(f'{wert:.{stellen}f}', text)
        roh = json.dumps(z)
        self.assertNotIn('lage', roh)
        self.assertNotIn('Infinity', roh)
        self.assertEqual(rm.freikommen_c_zeilen(None), [])
        self.assertIn('nicht berechnet (Thema fehlt)', '\n'.join(
            rm.freikommen_c_zeilen(rm.freikommen_c_zusammenfassen(None, [], 'Thema fehlt'))))
        leer = rm.freikommen_c_zeilen(rm.freikommen_c_zusammenfassen(BS, [], baumlog=False))
        self.assertEqual(len(leer), 1)
        self.assertIn('0 Ereignis(se): keine; ohne Baumlog', leer[0])

    def test_konstanten_wie_der_knoten_und_der_baum(self):
        knoten = (REPO / 'src' / 'robot_navigation' / 'robot_navigation'
                  / 'freikommen.py').read_text(encoding='utf-8')
        self.assertIn(f'COMMAND_RATE_HZ = {1.0 / rm.FKC_TAKT_S}', knoten)
        self.assertIn(f'STILLSTAND_S = {rm.FKC_STILLSTAND_S}\n', knoten)
        self.assertIn(f'STILLSTAND_FRIST_S = {rm.FKC_STILLSTAND_FRIST_S}', knoten)
        self.assertGreater(rm.FKC_LETZTER_TAKT * rm.FKC_TAKT_S, rm.FKC_STILLSTAND_FRIST_S)
        self.assertLessEqual((rm.FKC_LETZTER_TAKT - 1) * rm.FKC_TAKT_S,
                             rm.FKC_STILLSTAND_FRIST_S + 1e-9)
        self.assertIn(f'BEWEGT_ABSTAND_S = {rm.FKC_BAHN_ABSTAND_S}', knoten)
        # der Knoten ruft anlass() erst nach dem Stillstand und mit dem Fenster des
        # Fortschrittsprüfers; die Lage merkt er nur im Fenster plus 1 s. Seit K-7 wartet er
        # dazu, bis der letzte Fahrbefehl ausgelaufen ist, aber nur mit annaeherung (dieses
        # Paket rechnet Teil C nicht nach): Nur dort hört er /cmd_vel.
        self.assertIn('if not self._steht(now) or self._befehl_wirkt_noch(now):\n'
                      '            if now - self._seit > STILLSTAND_FRIST_S:', knoten)
        self.assertIn('return (self._faehrt_zeit is not None\n', knoten)
        self.assertIn('self.verlauf.gesperrt_s(now, self.gesperrt_fenster_s)', knoten)
        self.assertIn('now - self._bahn[0][0] > self.gesperrt_fenster_s + 1.0', knoten)
        self.assertIn('self.ablauf.regler(time.monotonic(), message.linear.x', knoten)
        for name in ('navigate_to_pose_raumfahrt.xml', 'navigate_to_pose_raumfahrt_freikommen.xml'):
            baum = (REPO / 'src' / 'mission_manager' / 'behavior_trees' / name).read_text(
                encoding='utf-8')
            self.assertEqual(baum.count(f'name="{rm.FKC_FRAGE_KNOTEN}"'), 1, name)
            self.assertIn('<FollowPath path="{path}"', baum)
        mit = (REPO / 'src' / 'mission_manager' / 'behavior_trees'
               / 'navigate_to_pose_raumfahrt_freikommen.xml').read_text(encoding='utf-8')
        # BackUp folgt unmittelbar auf das Scheitern des inneren RecoveryNode
        innen = mit.index('name="RaumfahrtMitWarten"')
        self.assertLess(innen, mit.index('<BackUp name="AufEigenerSpurZurueck"'))
        self.assertEqual((rm.FK_STEHEN_V, rm.FK_STEHEN_W), (0.01, 0.03))


try:
    from robot_navigation import freikommen as knoten_modul
    KNOTEN = True
except ImportError:          # pragma: no cover - ohne rclpy/nav2_msgs
    KNOTEN = False


@unittest.skipUnless(KNOTEN, 'robot_navigation.freikommen nicht ladbar (ROS fehlt)')
class KnotenGegenTeilCTest(unittest.TestCase):
    """Der Knoten freikommen (FreikommenAblauf, Produktcode) an denselben gespielten
    Eingängen: Stand des Fahrtors, Scans mit einer Engstelle und Missionsstatus
    frisch, Anfrage zur Frage des Baums, Takt alle 0,05 s. Sein Ergebnis und der
    Takt der Entscheidung müssen mit „wie der Knoten“ aus Teil C übereinstimmen."""

    @staticmethod
    def _status(nr, laeuft=True):
        if not laeuft:
            return {'state': 'idle', 'active_command': None, 'cancel_pending': False}
        return {'state': 'running', 'phase': 'fahre_zum_raum', 'cancel_pending': False,
                'active_command': {'type': 'go_to_room', 'id': nr}}

    def knoten(self, s, frage):
        a = knoten_modul.FreikommenAblauf(start='test')
        lx, ly = fk.LASER[0], fk.LASER[1]
        punkte = [(float(x), float(y), math.degrees(math.atan2(y - ly, x - lx)) % 360.0)
                  for x, y in fk.engstelle()]
        t, x, y, g, v, w = s['odom']
        strom = []
        for k in range(len(t)):
            strom.append((float(s['odom_e'][k]), 1, 'odom', k))
        for name in ('regler', 'tor'):
            for tt, vv, ww in zip(*s[name]):
                strom.append((float(tt), 1, name, (float(vv), float(ww))))
        ende = float(t[-1])
        starts = [f['start'] for f in s['fahrten'][1:]] + [math.inf]
        for f, naechste in zip(s['fahrten'], starts):
            # mit Freikommen läuft die Fahrt weiter, solange der Knoten prüft (das
            # Ende im Szenario ist das Ende ohne Freikommen)
            strom.append((f['start'], 0, 'fahrt', f['nr']))
            strom.append((min(f['ende_s'] + 3.0, naechste - 0.05), 0, 'aus', f['nr']))
        zeit = 0.0
        while zeit <= ende:
            strom.append((zeit, 1, 'scan', None))
            strom.append((zeit, 1, 'stand', None))
            zeit = round(zeit + 0.1, 6)
        for n in range(80):
            strom.append((frage + 0.05 * n, 3, 'takt', n))
        strom.sort(key=lambda e: (e[0], e[1]))
        nr, laeuft, letzte_status = 0, False, -1.0
        for zeit, _rang, art, wert in strom:
            if art in ('fahrt', 'aus'):
                nr, laeuft = wert, art == 'fahrt'
                a.status(zeit, self._status(nr, laeuft))
                letzte_status = zeit
            elif art == 'odom':
                k = wert
                a.odom(zeit, float(x[k]), float(y[k]), float(g[k]), abs(float(v[k])),
                       float(w[k]))
            elif art == 'regler':
                a.regler(zeit, *wert)
            elif art == 'tor':
                a.tor_befehl(zeit, *wert)
            elif art == 'scan':
                a.scan(zeit, punkte)
            elif art == 'stand':
                a.tor_stand(zeit, {'aktiv': False, 'zulaessig_m': 0.0, 'gefahren_m': 0.0,
                                   'rueckfahrten': 0, 'sperrgrund': '', 'spur_grund': ''})
                if zeit - letzte_status >= 0.5 and nr:
                    a.status(zeit, self._status(nr, laeuft))
                    letzte_status = zeit
            else:
                if wert == 0:
                    self.assertEqual(a.anfrage_beginnen(zeit), 1)
                if a.zustand != 'prueft':
                    continue
                a.tick(zeit)
                if a.zustand == 'faehrt_zurueck':
                    return ('regler', ''), wert
                if a.zustand == 'fertig':
                    return (a.kennwort, a.untergrund), wert
        self.fail('der Knoten entschied nicht')

    def test_gleicher_anlass_zum_gleichen_takt(self):
        gesehen = set()
        for art in ('null', 'schweigt', 'faehrt', 'kein_weg', 'bremst', 'rollt', 'grenze'):
            s = szenario(art)
            e, = rechnen(s)
            frage = e['t'] + e['frage_s']
            ergebnis, takt = self.knoten(s, frage)
            k = e['knoten']
            # auch „kein_stillstand“ zum selben Takt (erster Takt nach 2,0 s)
            self.assertEqual(ergebnis, anlass(k), art)
            self.assertEqual(takt, round(k['nach_frage_s'] / rm.FKC_TAKT_S), art)
            gesehen.add((k['anlass'], takt == rm.FKC_LETZTER_TAKT))
        # beide Fälle im letzten Takt kamen vor: aufgegeben und noch gerechnet
        self.assertIn(('kein_stillstand', True), gesehen)
        self.assertIn(('keine_engstelle', True), gesehen)

    def test_nachbau_liest_wie_der_ablauf(self):
        """FreikommenLesung und FreikommenAblauf an derselben Reihe mit zwei Fahrten,
        Drehen, Stillstand und einer ungültigen Odometrie: je 0,05 s gleiche Eingänge
        für anlass() (Nullfolge, Alter, gesperrt, bewegt, zuletzt Fahrt), gleicher
        Stillstand."""
        bf = BS.befund
        # letzte Bewegung bis 9,5 s, dann 13 s Stand: zwischen 19,5 und 20,5 s liegt
        # sie nur noch im Fenster des Knotens (Fortschrittsprüfer plus 1 s; bis
        # etwa 20,2 s mit mehr als 0,05 rad Unterschied)
        odom = fk.reihen([(1.0, 0.0, 0.0), (3.0, 0.1, 0.0), (2.0, 0.0, 0.3), (1.5, 0.0, 0.0),
                          (2.0, 0.1, 0.2), (13.0, 0.0, 0.0), (1.0, 0.0, 0.04)])
        t, x, y, g, v, w = odom
        x = x.copy()
        x[400] = math.nan                      # eine ungültige Odometrie
        regler = fk.befehle([(1.0, None, 0.0), (3.0, 0.1, 0.0), (2.0, 0.0, 0.3), (1.5, 0.0, 0.0),
                             (2.0, 0.1, 0.2), (1.6, 0.0, 0.0), (11.4, None, 0.0),
                             (1.0, 0.0, 0.04)])
        tor = fk.befehle([(1.0, 0.0, 0.0), (2.5, 0.1, 0.0), (0.5, 0.0, 0.0), (2.0, 0.0, 0.3),
                          (1.5, 0.0, 0.0), (2.0, 0.1, 0.2), (14.0, 0.0, 0.0)])
        fahrten = [(0.9, 1), (21.5, 2)]
        a = knoten_modul.FreikommenAblauf(start='test')
        lesung = rm.FreikommenLesung(bf)
        strom = [(s, 0, 'fahrt', nr) for s, nr in fahrten]
        strom += [(float(t[k]) + EMPFANG_S, 1, 'odom', k) for k in range(len(t))]
        strom += [(float(tt), 1, 'regler', (vv, ww)) for tt, vv, ww in zip(*regler)]
        strom += [(float(tt), 1, 'tor', (vv, ww)) for tt, vv, ww in zip(*tor)]
        strom += [(0.025 + 0.05 * n, 2, 'vergleich', None) for n in range(int(t[-1] / 0.05))]
        strom.sort(key=lambda e: (e[0], e[1]))
        verglichen = bewegt_nein = gesperrt = 0
        am_rand = []                           # bewegt nur dank des Fensters plus 1 s
        for zeit, _rang, art, wert in strom:
            if art == 'fahrt':
                a.status(zeit, self._status(wert))
                lesung.neue_fahrt()
            elif art == 'odom':
                k = wert
                werte = (float(x[k]), float(y[k]), float(g[k]), abs(float(v[k])), float(w[k]))
                a.odom(zeit, *werte)
                lesung.odom(zeit, werte[0], werte[1], werte[2], float(v[k]), werte[4])
            elif art == 'regler':
                a.regler(zeit, *wert)
                lesung.regler(zeit, *wert)
            elif art == 'tor':
                a.tor_befehl(zeit, *wert)
                lesung.tor(zeit, *wert)
            else:
                gelesen = lesung.anlass(zeit)
                alter = a.verlauf.alter_s(zeit)
                erwartet = {
                    'null_s': a.verlauf.null_s(zeit),
                    'alter_s': None if not math.isfinite(alter) else alter,
                    'gesperrt_s': a.verlauf.gesperrt_s(zeit, a.gesperrt_fenster_s),
                    'bewegt': a._bewegt(), 'zuletzt_fahrt': a.verlauf.zuletzt_fahrt}
                self.assertEqual({k: gelesen[k] for k in erwartet}, erwartet, zeit)
                self.assertEqual(lesung.steht(zeit), a._steht(zeit), zeit)
                self.assertEqual(lesung.steht_seit, a._steht_seit, zeit)
                art_a, untergrund = bf.anlass(
                    erwartet['null_s'], alter, erwartet['gesperrt_s'], erwartet['bewegt'],
                    erwartet['zuletzt_fahrt'])
                self.assertEqual((gelesen['anlass'], gelesen['untergrund']), (art_a, untergrund),
                                 zeit)
                verglichen += 1
                if 19.6 <= zeit <= 20.1:
                    am_rand.append(erwartet['bewegt'])
                bewegt_nein += not erwartet['bewegt']
                gesperrt += erwartet['gesperrt_s'] > 0.0
        # die Reihe hat die Fälle wirklich durchlaufen
        self.assertGreater(verglichen, 400)
        self.assertGreater(bewegt_nein, 10)
        self.assertGreater(gesperrt, 10)
        self.assertTrue(am_rand and all(am_rand))


try:
    import rosbag2_py
    from rclpy.serialization import serialize_message
    from geometry_msgs.msg import TransformStamped, Twist
    from nav2_msgs.msg import BehaviorTreeLog, BehaviorTreeStatusChange
    from nav_msgs.msg import Odometry
    from rcl_interfaces.msg import Log
    from tf2_msgs.msg import TFMessage
    import test_raumfahrt_messung as basis
    ROS = True
except ImportError:          # pragma: no cover
    ROS = False


@unittest.skipUnless(ROS, 'rosbag2_py oder Nachrichtentypen fehlen')
class DurchlaufTeilCTest(unittest.TestCase):
    """Gebaute Aufzeichnung wie Szenario „schweigt“ mit /rosout und Baumlog: der
    Regler schweigt 1,6 s vor „Controller patience exceeded“."""

    T0 = 3000.0

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.pfad = cls.tmp / 'aufz'
        cls.bauen(cls.pfad)
        cls.e = rm.auswerten(cls.pfad, drehgrenze=20.0, vollscan=False, lagepruefung=False)
        cls.text = rm.bericht_text(cls.e)

    @classmethod
    def bauen(cls, pfad):
        T0 = cls.T0
        s = szenario('schweigt')
        schreiber = rosbag2_py.SequentialWriter()
        schreiber.open(rosbag2_py.StorageOptions(uri=str(pfad), storage_id='sqlite3'),
                       rosbag2_py.ConverterOptions('cdr', 'cdr'))
        typen = {'/tf': 'tf2_msgs/msg/TFMessage', '/odom': 'nav_msgs/msg/Odometry',
                 '/cmd_vel_nav_raw': 'geometry_msgs/msg/Twist',
                 '/cmd_vel_nav': 'geometry_msgs/msg/Twist',
                 '/rosout': 'rcl_interfaces/msg/Log',
                 '/behavior_tree_log': 'nav2_msgs/msg/BehaviorTreeLog'}
        for i, (name, typ) in enumerate(typen.items()):
            try:
                meta = rosbag2_py.TopicMetadata(id=i, name=name, type=typ,
                                                serialization_format='cdr')
            except TypeError:
                meta = rosbag2_py.TopicMetadata(name=name, type=typ, serialization_format='cdr')
            schreiber.create_topic(meta)
        nachrichten = []
        t, x, y, g, v, w = s['odom']
        for k in range(len(t)):
            o = Odometry()
            o.header.stamp = basis.zeit(T0 + t[k])
            o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
            o.pose.pose.position.x, o.pose.pose.position.y = x[k], y[k]
            o.pose.pose.orientation = basis.quat(g[k])
            o.twist.twist.linear.x, o.twist.twist.angular.z = v[k], w[k]
            nachrichten.append((T0 + t[k] + 0.01, '/odom', o))
            tr = TransformStamped()
            tr.header.frame_id, tr.child_frame_id = 'odom', 'base_link'
            tr.header.stamp = basis.zeit(T0 + t[k])
            tr.transform.translation.x, tr.transform.translation.y = x[k], y[k]
            tr.transform.rotation = basis.quat(g[k])
            nachrichten.append((T0 + t[k] + 0.01, '/tf', TFMessage(transforms=[tr])))
        for thema, name in (('/cmd_vel_nav_raw', 'regler'), ('/cmd_vel_nav', 'tor')):
            for tt, vv, ww in zip(*s[name]):
                tw = Twist()
                tw.linear.x, tw.angular.z = float(vv), float(ww)
                nachrichten.append((T0 + tt + 0.01, thema, tw))
        for tt, text in s['log_s']:
            m = Log()
            m.stamp = basis.zeit(T0 + tt)
            m.level = 40 if text == GEDULD else 30
            m.name, m.msg = 'controller_server', text
            nachrichten.append((T0 + tt + 0.01, '/rosout', m))
        for tt, knoten, a, b in [(0.9, 'Raumfahrt', 'IDLE', 'RUNNING')] + s['baum']:
            log = BehaviorTreeLog()
            log.timestamp = basis.zeit(T0 + tt + 0.01)
            ev = BehaviorTreeStatusChange()
            ev.timestamp, ev.node_name, ev.previous_status, ev.current_status = \
                basis.zeit(T0 + tt), knoten, a, b
            log.event_log = [ev]
            nachrichten.append((T0 + tt + 0.01, '/behavior_tree_log', log))
        nachrichten.sort(key=lambda m: m[0])
        for zeit, thema, msg in nachrichten:
            schreiber.write(thema, serialize_message(msg), int(zeit * 1e9))
        del schreiber

    def test_ein_ereignis_regler_schweigt(self):
        z = self.e['freikommen_c']
        self.assertEqual((z['anzahl'], z['quellen'], z['mit_frage']), (1, {'geduld': 1}, 1), z)
        e = z['ereignisse'][0]
        self.assertEqual((e['fahrt'], e['regler']['klasse']), (1, 'still_nach_fahrt'))
        self.assertAlmostEqual(e['regler']['luecken'][-1]['laenge_s'], 1.6, delta=0.011)
        self.assertEqual(anlass(e['anlaesse'][0]), KEIN_HALT)
        self.assertEqual(anlass(e['knoten']), KEIN_HALT)
        self.assertEqual(anlass(e['teil_a']), KEIN_HALT)
        self.assertEqual(e['kollision'], 30)

    def test_bericht_ohne_koordinaten_und_ohne_uhrzeit(self):
        self.assertIn('Stand der Auswertung raumfahrt_messung 11', self.text)
        self.assertIn('Freikommen, wann der Anlass entsteht (Auswertung 6, Teil C', self.text)
        self.assertIn('1 Ereignis(se): Zeile „Controller patience exceeded“ 1; Baum fragte '
                      'Freikommen bei 1', self.text)
        for wert in (X0, Y0, self.T0 + 5.55):
            for stellen in (1, 2, 3):
                self.assertNotIn(f'{wert:.{stellen}f}'.replace('.', ','), self.text)
                self.assertNotIn(f'{wert:.{stellen}f}', self.text)


if __name__ == '__main__':
    unittest.main()

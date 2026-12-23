#!/usr/bin/env python3
"""Tests für raumauftrag.py (Stufe K-6b).

Ohne ROS: Regeln vor dem Senden (auch der Freiraum von 0,50 m am Fahrziel
auf der Karte, gleiche Regel und Rechnung wie raumfahrt_pruefen.py),
Raumsuche (Umlaute, Leerzeichen am Rand), genau ein Auftrag, Zählung der
Fahrbefehle, Antwort des mission_manager, Rückgaben und keine Koordinaten in
der Ausgabe. Gespielt werden Uhr, Meldungen, Karte und ein einfacher
mission_manager.

Mit ROS nur mit ``RAUMAUFTRAG_ROS_TEST=1`` in einer eigenen, leeren Domäne
(``RAUMAUFTRAG_TEST_DOMAENE``, Vorgabe 83, nur lokal): gespielter
mission_manager in einem eigenen Prozess, echtes Werkzeug dagegen. Hier so
gelaufen:
``RAUMAUFTRAG_ROS_TEST=1 RAUMAUFTRAG_TEST_DOMAENE=92 unshare --pid --fork
--mount-proc python3 -m pytest tools/kartierung/test_raumauftrag.py``. Nie in
der Domäne eines laufenden Amadeus: Der gespielte Start bricht ab, wenn die
Domäne nicht leer ist.
"""
from __future__ import annotations

from array import array
import json
import math
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unicodedata
import unittest
from unittest import mock

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (HIER, REPO / 'src' / 'mission_manager'):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import raumauftrag as ra  # noqa: E402
import raumfahrt_pruefen as rp  # noqa: E402
from mission_manager.command_payload import decode_command_payload  # noqa: E402
from mission_manager.semantic_room_goal import (  # noqa: E402
    decode_semantic_map_status, resolve_room_goal)

FP = 'ab12' * 16
# Auffällige Koordinaten der gespielten Wohnung: keine darf je ausgegeben werden.
KOORDINATEN = ('1.137', '0.523', '4.561', '2.749', '3.217', '1.893', '5.137', '7.561',
               '6.311', '1.402', '0.731')
KUECHE = '{"type":"go_to_room","room":"Küche","room_id":"kueche"}'
KUECHE_ZIEL = (3.217, 1.893)


def polygon(x0, y0, x1, y1):
    return [{'x': x0, 'y': y0}, {'x': x1, 'y': y0}, {'x': x1, 'y': y1}, {'x': x0, 'y': y1}]


def raum(rid, name, ziel=None, ecken=(1.137, 0.523, 4.561, 2.749)):
    eintrag = {'id': rid, 'name': name, 'polygon': polygon(*ecken)}
    if ziel is not None:
        eintrag['navigation_goal'] = {'x': ziel[0], 'y': ziel[1], 'yaw': ziel[2]}
    return eintrag


RAEUME = [
    raum('kueche', 'Küche', (3.217, 1.893, 0.731)),
    raum('bad', 'Bad', None, (5.137, 0.523, 7.561, 2.749)),
    raum('wohnzimmer', 'Wohnzimmer', (6.311, 1.402, -1.0), (5.137, 0.523, 7.561, 2.749)),
]


def raumstatus(raeume=None, ok=True, editable=True, fingerprint=FP, revision=3):
    return json.dumps({'schema_version': 1, 'ok': ok, 'semantic_map': {
        'map_ref': {'fingerprint': fingerprint, 'frame_id': 'map'}, 'revision': revision,
        'rooms': RAEUME if raeume is None else raeume, 'editable': editable}},
        ensure_ascii=False)


def karte(wand_abstand=None, fingerprint=FP, breite=160, hoehe=70):
    """8 m × 3,5 m bei 5 cm, Rand belegt, innen frei (Fahrziele mit genug Freiraum).

    ``wand_abstand``: eine Wand (Spalte 76) genau so weit rechts vom Küchenziel;
    dafür wird der Ursprung verschoben.
    """
    raster, spalte_wand = 0.05, 76
    daten = []
    for zeile in range(hoehe):
        for spalte in range(breite):
            rand = zeile in (0, hoehe - 1) or spalte in (0, breite - 1)
            wand = wand_abstand is not None and spalte == spalte_wand
            daten.append(100 if rand or wand else 0)
    ox = 0.0 if wand_abstand is None else KUECHE_ZIEL[0] + wand_abstand - spalte_wand * raster
    return {'breite': breite, 'hoehe': hoehe, 'raster': raster, 'ursprung': (ox, 0.0, 0.0),
            'daten': daten, 'rahmen': 'map', 'fingerprint': fingerprint}


def kartennachricht(k):
    """Karte als nav_msgs/OccupancyGrid-Ersatz (Rasterweite als float32 wie in ROS)."""
    raster = struct.unpack('f', struct.pack('f', k['raster']))[0]
    return SimpleNamespace(
        header=SimpleNamespace(frame_id='map'),
        info=SimpleNamespace(width=k['breite'], height=k['hoehe'], resolution=raster,
                             origin=SimpleNamespace(
                                 position=SimpleNamespace(x=k['ursprung'][0],
                                                          y=k['ursprung'][1], z=0.0),
                                 orientation=SimpleNamespace(x=0.0, y=0.0, z=0.0, w=1.0))),
        data=array('b', k['daten']))


def snapshot(raeume=None):
    ergebnis, fehler = decode_semantic_map_status(raumstatus(raeume))
    assert fehler is None, fehler
    return ergebnis


def mission(state='idle', **mehr):
    status = {'state': state, 'phase': 'bereit', 'message': 'Bereit', 'progress': 0.0,
              'active_command': {}, 'cancel_pending': False, 'last_rejection': '',
              'semantic_map': {'available': True, 'map_fingerprint': FP},
              'go_to_room_execution': ra.GO_TO_ROOM_ECHT,
              # Wie der echte Status: enthält Koordinaten, die nie ausgegeben werden.
              'resolved_room_goal': {'room_id': 'kueche',
                                     'pose': {'x': 3.217, 'y': 1.893, 'yaw': 0.731}}}
    status.update(mehr)
    return status


def twist(lx=0.0, ly=0.0, lz=0.0, ax=0.0, ay=0.0, az=0.0):
    return SimpleNamespace(linear=SimpleNamespace(x=lx, y=ly, z=lz),
                           angular=SimpleNamespace(x=ax, y=ay, z=az))


def gute_lage(jetzt=100.0, **aenderung):
    lage = ra.Lage(raumstatus=(jetzt - 0.5, raumstatus()), mission=(jetzt - 0.1, mission()),
                   notaus=(jetzt - 0.1, False), wiederfinden=(jetzt - 0.1, True),
                   auftrag_empfaenger=('mission_manager',), auftrag_verbunden=1,
                   cmd_vel_empfaenger=(),
                   knoten=('mission_manager', 'safety_monitor', ra.LESER_KNOTEN),
                   karte=(jetzt - 30.0, karte()))
    for name, wert in aenderung.items():
        setattr(lage, name, wert)
    return lage


def ohne_koordinaten(testfall, zeilen):
    text = '\n'.join(zeilen)
    for wert in KOORDINATEN:
        testfall.assertNotIn(wert, text)
        testfall.assertNotIn(wert.replace('.', ','), text)


# ---------------------------------------------------------------------------
#  Raum finden und Auftrag
# ---------------------------------------------------------------------------

class RaumFindenTest(unittest.TestCase):
    def finde(self, eingabe, raeume=None):
        return ra.raum_finden(snapshot(raeume).rooms, eingabe)

    def test_genau_gross_klein_und_rand(self):
        for eingabe in ('Küche', 'küche', '  KÜCHE  ', '\tküche\n'):
            r, art, fehler = self.finde(eingabe)
            self.assertIsNone(fehler, eingabe)
            self.assertEqual((r.room_id, art), ('kueche', 'name'), eingabe)

    def test_umlaut_zerlegt_eingegeben(self):
        r, art, fehler = self.finde(unicodedata.normalize('NFD', ' Küche'))
        self.assertIsNone(fehler)
        self.assertEqual((r.name, art), ('Küche', 'name'))

    def test_umlaut_umschrieben(self):
        for eingabe in ('Kueche', ' kueche ', 'KUECHE'):
            r, art, fehler = self.finde(eingabe)
            self.assertIsNone(fehler, eingabe)
            self.assertEqual((r.name, art), ('Küche', 'locker'), eingabe)

    def test_scharfes_s_und_mehrfache_leerzeichen(self):
        raeume = [raum('r1', 'Große Stube', (3.217, 1.893, 0.0)),
                  raum('r2', 'Wohn Zimmer', (6.311, 1.402, 0.0), (5.137, 0.523, 7.561, 2.749))]
        self.assertEqual(self.finde('grosse stube', raeume)[0].room_id, 'r1')
        self.assertEqual(self.finde('GROSSE  STUBE', raeume)[0].room_id, 'r1')
        self.assertEqual(self.finde('wohn   zimmer', raeume)[0].room_id, 'r2')

    def test_raum_id_zuletzt(self):
        raeume = [raum('room-7', 'Arbeitszimmer', (3.217, 1.893, 0.0))]
        r, art, fehler = self.finde(' ROOM-7 ', raeume)
        self.assertIsNone(fehler)
        self.assertEqual((r.name, art), ('Arbeitszimmer', 'id'))

    def test_genauer_name_vor_umschrift(self):
        raeume = [raum('a', 'Küche', (3.217, 1.893, 0.0)),
                  raum('b', 'Kueche', (6.311, 1.402, 0.0), (5.137, 0.523, 7.561, 2.749))]
        self.assertEqual(self.finde('KÜCHE', raeume)[0].room_id, 'a')
        self.assertEqual(self.finde('kueche', raeume)[0].room_id, 'b')

    def test_nicht_eindeutig(self):
        raeume = [raum('a', 'Wohn  Zimmer', (3.217, 1.893, 0.0)),
                  raum('b', 'Wohn Zimmer', (6.311, 1.402, 0.0), (5.137, 0.523, 7.561, 2.749))]
        r, art, fehler = self.finde('wohn   zimmer', raeume)
        self.assertIsNone(r)
        self.assertIn('nicht eindeutig', fehler)

    def test_unbekannt_kein_teilwort(self):
        for eingabe in ('Wohn', 'Küch', 'Keller'):
            r, _, fehler = self.finde(eingabe)
            self.assertIsNone(r, eingabe)
            self.assertIn('unbekannt', fehler)
            self.assertIn('„Wohnzimmer“', fehler)

    def test_leer(self):
        self.assertEqual(self.finde('   ')[2], 'Raumname fehlt')


class NutzlastTest(unittest.TestCase):
    def test_genau_der_auftrag_der_app(self):
        r, _, _ = ra.raum_finden(snapshot().rooms, '  küche ')
        self.assertEqual(ra.nutzlast_raum(r), KUECHE)

    def test_mission_manager_findet_denselben_raum(self):
        stand = snapshot()
        r, _, _ = ra.raum_finden(stand.rooms, 'KUECHE')
        befehl, fehler = decode_command_payload(ra.nutzlast_raum(r))
        self.assertIsNone(fehler)
        ziel, fehler = resolve_room_goal(stand, room_name=befehl.get('room'),
                                         room_id=befehl.get('room_id'))
        self.assertIsNone(fehler)
        self.assertEqual((ziel.room_id, ziel.room_name), ('kueche', 'Küche'))

    def test_abbruch(self):
        self.assertEqual(decode_command_payload(ra.NUTZLAST_ABBRUCH), ({'type': 'cancel'}, None))


# ---------------------------------------------------------------------------
#  Regeln vor dem Senden
# ---------------------------------------------------------------------------

class RegelnTest(unittest.TestCase):
    def pruefe(self, eingabe='Küche', jetzt=100.0, ohne_antrieb=False, **lage):
        return ra.pruefe_raumauftrag(gute_lage(jetzt, **lage), eingabe, jetzt, ohne_antrieb)

    def assertFrei(self, p):
        self.assertTrue(p.frei, p.gruende + p.fehlt)

    def assertGrund(self, p, teil):
        self.assertFalse(p.frei)
        self.assertTrue(any(teil in g for g in p.gruende), p.gruende)

    def assertFehlt(self, p, teil):
        self.assertFalse(p.frei)
        self.assertEqual(p.gruende, [])
        self.assertTrue(any(teil in g for g in p.fehlt), p.fehlt)

    def test_alles_gut(self):
        p = self.pruefe('  küche ')
        self.assertFrei(p)
        self.assertEqual(p.raum.room_id, 'kueche')
        self.assertIn('Raum: „Küche“ (ID kueche), Fahrziel gesetzt (erkannt aus „küche“ '
                      'über den Namen)', p.zeilen)
        self.assertIn('Fahrziel: Freiraum 1,56 m auf der Karte (mindestens 0,50 m) – genug',
                      p.zeilen)
        self.assertTrue(any(z.startswith('Raumspeicher: 3 Räume') for z in p.zeilen))
        self.assertIn('Antrieb: aus (nur der Leser der Radsensoren läuft); Empfänger /cmd_vel: 0',
                      p.zeilen)
        ohne_koordinaten(self, p.zeilen)

    def test_freiraum_wie_raumfahrt_pruefen(self):
        """Dieselbe Grenze und dieselbe Rechnung wie raumfahrt_pruefen.py (und die App)."""
        self.assertEqual(ra.FREIRAUM_M, 0.50)
        self.assertIs(ra.FREIRAUM_M, rp.FREIRAUM_M)
        self.assertIs(ra.freiraum_m, rp.freiraum_m)
        self.assertIs(ra.freiraum_genug, rp.freiraum_genug)
        self.assertIs(ra.karte_aus_nachricht, rp.karte_aus_nachricht)
        self.assertEqual(ra.zentimeter(ra.FREIRAUM_M), '50 cm')

    def test_fahrziel_050_genug_049_zu_eng(self):
        for abstand, frei in ((0.50, True), (0.49, False), (0.45, False)):
            with self.subTest(abstand=abstand):
                k = karte(wand_abstand=abstand)
                self.assertAlmostEqual(ra.freiraum_m(k, *KUECHE_ZIEL), abstand)
                p = self.pruefe(karte=(99.0, k))
                ohne_koordinaten(self, p.zeilen + p.gruende + p.fehlt)
                if frei:
                    self.assertFrei(p)
                    self.assertIn(f'Fahrziel: Freiraum {ra.zahl(abstand, 2)} m auf der Karte '
                                  '(mindestens 0,50 m) – genug', p.zeilen)
                else:
                    self.assertGrund(p, 'Fahrziel zu eng (mindestens 50 cm frei) – in der App '
                                        'neu setzen')
                    self.assertIn(f'Fahrziel: Freiraum {ra.zahl(abstand, 2)} m auf der Karte '
                                  '(mindestens 0,50 m) – zu eng', p.zeilen)

    def test_fahrziel_ohne_passende_karte(self):
        self.assertFehlt(self.pruefe(karte=None), 'keine Karte /map')
        self.assertFehlt(self.pruefe(karte=(99.0, karte(fingerprint='cd34' * 16))),
                         'Karte /map und Raumspeicher nennen verschiedene Karten')
        self.assertFehlt(self.pruefe(karte=(99.0, karte(fingerprint=None))),
                         'Karte /map nicht lesbar')
        self.assertGrund(self.pruefe(karte=(99.0, karte(breite=40))),
                         'Fahrziel liegt außerhalb der Karte – in der App neu setzen')
        # ohne Fahrziel oder unbekannter Raum: die Karte spielt keine Rolle
        self.assertGrund(self.pruefe('Bad', karte=None), 'hat noch kein Fahrziel')

    def test_freiraum_wird_je_karte_und_ziel_einmal_gerechnet(self):
        lage = gute_lage()
        with mock.patch.object(ra, 'freiraum_m', wraps=rp.freiraum_m) as rechnung:
            for _ in range(5):
                self.assertTrue(ra.pruefe_raumauftrag(lage, 'Küche', 100.0).frei)
        self.assertEqual(rechnung.call_count, 1)

    def test_ohne_freiraumpruefung_kein_auftrag(self):
        with mock.patch.object(ra, '_rp', None), \
                mock.patch.object(ra, '_RP_FEHLER', 'ImportError: kaputt'):
            self.assertGrund(self.pruefe(), 'Freiraumprüfung nicht verfügbar')

    def test_karte_aus_der_nachricht(self):
        k = karte()
        ergebnis = ra.karte_aus_nachricht(kartennachricht(k))
        self.assertRegex(ergebnis['fingerprint'], r'^[0-9a-f]{64}$')
        # Rasterweite als float32 wie in ROS: auf 1e-5 m gleich
        self.assertAlmostEqual(ra.freiraum_m(ergebnis, *KUECHE_ZIEL), 1.557, places=5)

    def test_raum_ohne_fahrziel_oder_unbekannt(self):
        self.assertGrund(self.pruefe('Bad'), 'Raum „Bad“ hat noch kein Fahrziel')
        self.assertGrund(self.pruefe('Keller'), 'unbekannt')

    def test_raumspeicher(self):
        self.assertFehlt(self.pruefe(raumstatus=None), 'kein Raumstatus')
        self.assertFehlt(self.pruefe(raumstatus=(99.0, raumstatus(ok=False))), 'nicht verwendbar')
        self.assertFehlt(self.pruefe(raumstatus=(99.0, raumstatus(editable=False))),
                         'nicht verwendbar')
        self.assertFehlt(self.pruefe(raumstatus=(93.9, raumstatus())), 'zu alt')
        self.assertFrei(self.pruefe(raumstatus=(94.0, raumstatus())))

    def test_notaus(self):
        self.assertFehlt(self.pruefe(notaus=None), 'NOT-AUS-Zustand fehlt')
        self.assertFehlt(self.pruefe(notaus=(98.9, False)), 'NOT-AUS-Zustand zu alt')
        self.assertGrund(self.pruefe(notaus=(99.9, True)), 'NOT-AUS aktiv')
        self.assertFrei(self.pruefe(notaus=(99.0, False)))          # gehalten, genau 1 s alt

    def test_wiederfinden(self):
        self.assertFehlt(self.pruefe(wiederfinden=None), 'Wiederfinden fehlt')
        self.assertFehlt(self.pruefe(wiederfinden=(98.9, True)), 'Wiederfinden zu alt')
        self.assertGrund(self.pruefe(wiederfinden=(99.9, False)), 'Standort nicht bestätigt')
        self.assertFrei(self.pruefe(wiederfinden=(99.0, True)))

    def test_mission(self):
        self.assertFehlt(self.pruefe(mission=None), 'Missionsstatus fehlt')
        self.assertFehlt(self.pruefe(mission=(99.9, None)), 'nicht lesbar')
        self.assertFehlt(self.pruefe(mission=(98.9, mission())), 'Missionsstatus zu alt')
        self.assertGrund(self.pruefe(mission=(99.9, mission('running'))), 'läuft schon')
        self.assertGrund(self.pruefe(mission=(99.9, mission('paused'))), 'unbekannt')
        self.assertGrund(self.pruefe(mission=(99.9, mission(cancel_pending=True))),
                         'Abbruch läuft')
        self.assertGrund(self.pruefe(mission=(99.9, mission(
            go_to_room_execution='simulation_only_no_navigation'))), 'nicht echt')
        self.assertFehlt(self.pruefe(mission=(99.9, mission(semantic_map={
            'available': False, 'error': 'Noch kein gueltiger Semantik-Status empfangen'}))),
            'keine gültige Raumkarte')
        self.assertFehlt(self.pruefe(mission=(99.9, mission(semantic_map={
            'available': True, 'map_fingerprint': 'cd34' * 16}))), 'verschiedene Karten')
        for zustand in ('idle', 'success', 'failed', 'canceled'):
            self.assertFrei(self.pruefe(mission=(99.9, mission(zustand))))

    def test_empfaenger_des_auftrags(self):
        self.assertFehlt(self.pruefe(auftrag_empfaenger=()), 'empfängt keine Aufträge')
        self.assertFehlt(self.pruefe(auftrag_verbunden=0), 'noch nicht hergestellt')
        self.assertFehlt(self.pruefe(auftrag_empfaenger=('mission_manager', '_ros2cli_1')),
                         'noch nicht hergestellt')
        self.assertFrei(self.pruefe(auftrag_empfaenger=('mission_manager', '_ros2cli_1'),
                                    auftrag_verbunden=2))
        self.assertGrund(self.pruefe(auftrag_empfaenger=('mission_manager', 'mission_manager'),
                                     auftrag_verbunden=2), 'mehrfach')

    def test_antrieb(self):
        mit = self.pruefe(knoten=('mission_manager', 'base_hardware'),
                          cmd_vel_empfaenger=('base_hardware',))
        self.assertFrei(mit)
        self.assertIn('ACHTUNG Antrieb: base_hardware läuft – Amadeus fährt wirklich; '
                      'Empfänger /cmd_vel: 1 (base_hardware)', mit.zeilen)
        self.assertGrund(self.pruefe(ohne_antrieb=True,
                                     knoten=('mission_manager', 'base_hardware')),
                         'base_hardware läuft')
        self.assertGrund(self.pruefe(ohne_antrieb=True, cmd_vel_empfaenger=('fremder',)),
                         'niemand empfängt /cmd_vel')
        self.assertFrei(self.pruefe(ohne_antrieb=True,
                                    cmd_vel_empfaenger=('_ros2cli_5', 'raumauftrag_ab12cd34',
                                                        'raumfahrt_pruefen_1')))
        self.assertFehlt(self.pruefe(ohne_antrieb=True, knoten=('mission_manager',)),
                         'nicht belegt')
        self.assertFrei(self.pruefe(knoten=('mission_manager',)))      # ohne Schalter nur Hinweis

    def test_missionsdienst_liest_den_fahrbefehl_nur_mit(self):
        """KONZEPT 10.42: mit weiterfahren:=true liest der mission_manager /cmd_vel mit (er merkt
        daran, dass die Räder trotz Befehl stehen); er bewegt nichts, also bleibt „ohne Antrieb“
        belegt. Jeder andere Empfänger ist weiter ein Grund, auch ein ähnlicher Name."""
        self.assertEqual(ra.MITLESER, ('mission_manager', 'freikommen', 'tuerweg_planer'))
        frei = self.pruefe(ohne_antrieb=True, cmd_vel_empfaenger=('mission_manager',))
        self.assertFrei(frei)
        self.assertIn('Antrieb: aus (nur der Leser der Radsensoren läuft); Empfänger /cmd_vel: 0',
                      frei.zeilen)
        self.assertGrund(self.pruefe(ohne_antrieb=True,
                                     cmd_vel_empfaenger=('mission_manager', 'base_hardware')),
                         'base_hardware läuft')
        for fremd in ('fremder', 'mission_manager_2', 'mein_mission_manager'):
            self.assertGrund(self.pruefe(ohne_antrieb=True,
                                         cmd_vel_empfaenger=('mission_manager', fremd)),
                             f'niemand empfängt /cmd_vel, es empfangen: {fremd}')


# ---------------------------------------------------------------------------
#  Fahrbefehle zählen, Ausgabe, Antwort
# ---------------------------------------------------------------------------

class FahrbefehleTest(unittest.TestCase):
    def test_nicht_null(self):
        self.assertFalse(ra.ist_nicht_null(twist()))
        self.assertFalse(ra.ist_nicht_null(twist(lx=1e-7, az=-1e-7)))
        for befehl in (twist(lx=2e-6), twist(lx=-0.05), twist(az=0.3), twist(ly=0.01),
                       twist(lz=0.01), twist(ax=0.01), twist(ay=0.01), twist(lx=math.nan),
                       twist(az=math.inf), SimpleNamespace()):
            self.assertTrue(ra.ist_nicht_null(befehl), befehl)

    def test_zaehler_je_sekunde_und_gesamt(self):
        z = ra.Zaehler()
        for befehl in (twist(lx=0.1), twist(), twist(az=0.2)):
            z.zaehle('/cmd_vel_nav_raw', befehl)
        z.zaehle('/cmd_vel', twist())
        z.zaehle('/fremd', twist(lx=1.0))
        self.assertEqual(z.zeile(), 'Fahrbefehle je s (alle/≠0): /cmd_vel_nav_raw 3/2, '
                                    '/cmd_vel_nav 0/0, /cmd_vel_smoothed 0/0, /cmd_vel 1/0')
        self.assertEqual(z.zeile(), 'Fahrbefehle je s (alle/≠0): /cmd_vel_nav_raw 0/0, '
                                    '/cmd_vel_nav 0/0, /cmd_vel_smoothed 0/0, /cmd_vel 0/0')
        self.assertEqual(z.summenzeile(), 'Fahrbefehle gesamt (alle/≠0): /cmd_vel_nav_raw 3/2, '
                                          '/cmd_vel_nav 0/0, /cmd_vel_smoothed 0/0, /cmd_vel 1/0')

    def test_empfaenger_text(self):
        self.assertEqual(ra.empfaenger_text([]), 'Empfänger /cmd_vel: 0')
        self.assertEqual(ra.empfaenger_text(['base_hardware']),
                         'Empfänger /cmd_vel: 1 (base_hardware)')
        # K-6i: der Aufzeichner der Messfahrt hört /cmd_vel mit, zählt aber nicht
        self.assertEqual(ra.empfaenger_text(['base_hardware', 'raumfahrt_messung_aufzeichnung']),
                         'Empfänger /cmd_vel: 1 (base_hardware); '
                         'mitlesend: raumfahrt_messung_aufzeichnung')
        self.assertEqual(ra.empfaenger_text(['raumfahrt_messung_aufzeichnung', 'fremder']),
                         'Empfänger /cmd_vel: 1 (fremder); '
                         'mitlesend: raumfahrt_messung_aufzeichnung')
        # KONZEPT 10.42: der mission_manager mit weiterfahren:=true
        self.assertEqual(ra.empfaenger_text(['base_hardware', 'mission_manager']),
                         'Empfänger /cmd_vel: 1 (base_hardware); mitlesend: mission_manager')
        # KONZEPT 10.44: mit beiden Paketen merken zwei Knoten daran eine Klemme
        self.assertEqual(ra.empfaenger_text(['freikommen', 'base_hardware', 'mission_manager',
                                             'tuerweg_planer']),
                         'Empfänger /cmd_vel: 1 (base_hardware); '
                         'mitlesend: freikommen, mission_manager, tuerweg_planer')

    def test_mitleser_wie_im_pruefwerkzeug(self):
        """Wer mit beiden Paketen /cmd_vel mitliest, weiß raumfahrt_pruefen.py; zählte ihn dieses
        Werkzeug als Empfänger, bräche ein Auftrag „genau ein Empfänger“ unnötig ab."""
        import raumfahrt_pruefen as rf
        self.assertEqual(set(ra.MITLESER),
                         {'mission_manager', *rf.ZURUECK_EMPFAENGER['/cmd_vel']})


class OdometrieTest(unittest.TestCase):
    def test_weg_drehung_und_spruenge(self):
        o = ra.Odometrie()
        self.assertEqual(o.text(0.0), 'Odometrie: keine Meldung (/odom)')
        o.messung(0.0, 1.137, 0.523, 0.0, 0.1, 0.0)
        o.messung(0.1, 1.147, 0.523, 0.0, 0.1, 0.0)
        o.messung(0.2, 1.147, 0.533, math.radians(10), 0.1, 0.0)
        o.messung(0.3, 4.561, 2.749, math.radians(10), 0.1, 0.0)      # Sprung: nicht gezählt
        o.messung(0.4, 4.561, 2.749, math.radians(200), 0.0, 0.0)     # Drehsprung: nicht gezählt
        o.messung(0.5, float('nan'), 2.749, 0.0, 0.0, 0.0)           # unlesbar
        self.assertAlmostEqual(o.weg, 0.02, places=6)
        self.assertAlmostEqual(o.drehung, math.radians(10), places=6)
        self.assertEqual((o.spruenge, o.unlesbar), (2, 1))
        text = o.text(0.6)
        self.assertEqual(text, 'Odometrie: Weg 0,02 m, Drehung 10°, jetzt 0,00 m/s, 0°/s '
                               '(2 Sprünge nicht gezählt, 1 Meldungen unlesbar)')
        self.assertIn('keine frische Meldung (zuletzt vor 1,60 s)', o.text(2.0))
        self.assertTrue(o.summe().startswith('Odometrie gesamt: Weg 0,02 m, Drehung 10°'))
        ohne_koordinaten(self, [text, o.text(2.0), o.summe()])

    def test_drehung_ueber_pi_hinweg(self):
        o = ra.Odometrie()
        o.messung(0.0, 0.0, 0.0, math.radians(179), 0.0, 0.2)
        o.messung(0.1, 0.0, 0.0, math.radians(-179), 0.0, 0.2)
        self.assertAlmostEqual(o.drehung, math.radians(2), places=6)

    def test_steht_erst_nach_einer_halben_sekunde(self):
        o = ra.Odometrie()
        self.assertIsNone(o.steht(0.0))
        o.messung(0.0, 0.0, 0.0, 0.0, 0.1, 0.0)
        self.assertFalse(o.steht(0.0))
        o.messung(0.1, 0.01, 0.0, 0.0, 0.005, 0.0)
        o.messung(0.4, 0.01, 0.0, 0.0, 0.0, 0.0)
        self.assertFalse(o.steht(0.4))
        o.messung(0.6, 0.01, 0.0, 0.0, 0.0, 0.0)
        self.assertTrue(o.steht(0.6))
        o.messung(0.7, 0.01, 0.0, 0.0, 0.0, math.radians(5))         # dreht: steht nicht
        self.assertFalse(o.steht(0.7))
        self.assertIsNone(o.steht(2.0))                               # nicht frisch

    def test_gier_aus_quaternion(self):
        for winkel in (0.0, 0.5, -2.0, 3.0):
            q = (0.0, 0.0, math.sin(winkel / 2), math.cos(winkel / 2))
            self.assertAlmostEqual(ra.gier_aus(*q), winkel, places=9)


class NachlaufTest(unittest.TestCase):
    def neu(self):
        b = ra.Beobachtung('beobachten', start=0.0, beginn=0.0, dauer=60.0)
        b.notaus(0.0, False)
        return b

    def test_stand_schon(self):
        b = self.neu()
        for i in range(8):
            b.odometrie(i * 0.1, 0.0, 0.0, 0.0, 0.0, 0.0)
        b.notaus(0.8, True)
        zeilen = b.odometrie(0.85, 0.0, 0.0, 0.0, 0.0, 0.0)
        self.assertEqual(len(zeilen), 1)
        self.assertIn('NOT-AUS: Amadeus stand schon (laut Odometrie) – kein Nachlauf', zeilen[0])

    def test_nur_beim_uebergang_frei_nach_aktiv(self):
        b = ra.Beobachtung('beobachten', start=0.0, beginn=0.0, dauer=60.0)
        b.notaus(0.0, True)                    # schon aktiv beim Beginn: kein Nachlauf
        self.assertIsNone(b.nachlauf)
        b.notaus(0.2, False)
        b.notaus(0.4, True)
        self.assertIsNotNone(b.nachlauf)

    def test_nachlauf_mit_drehung(self):
        b = self.neu()
        b.odometrie(0.0, 0.0, 0.0, 0.0, 0.1, 0.3)
        b.odometrie(0.1, 0.01, 0.0, 0.03, 0.1, 0.3)
        b.notaus(0.1, True)
        b.odometrie(0.2, 0.02, 0.0, 0.06, 0.05, 0.2)
        b.odometrie(0.3, 0.025, 0.0, 0.08, 0.0, 0.0)
        self.assertEqual(b.odometrie(0.6, 0.025, 0.0, 0.08, 0.0, 0.0), [])
        zeilen = b.odometrie(0.85, 0.025, 0.0, 0.08, 0.0, 0.0)
        self.assertEqual(len(zeilen), 1)
        self.assertIn('steht laut Odometrie nach 0,2 s; Nachlauf 0,02 m, 3°', zeilen[0])
        self.assertEqual(b.odometrie(2.0, 0.025, 0.0, 0.08, 0.0, 0.0), [])   # nur einmal

    def test_odometrie_bleibt_aus(self):
        b = self.neu()
        b.odometrie(0.0, 0.0, 0.0, 0.0, 0.1, 0.0)
        b.notaus(0.2, True)
        self.assertTrue(b.nachlauf_offen(1.0))
        self.assertFalse(b.fertig(5.0))
        zeilen = b.sekunde(5.3)
        self.assertIn('NOT-AUS: Nachlauf unbekannt – Odometrie (/odom) seit dem NOT-AUS nicht '
                      'mehr frisch', '\n'.join(zeilen))
        self.assertFalse(b.nachlauf_offen(5.3))

    def test_abschluss_meldet_offenen_nachlauf(self):
        b = self.neu()
        b.odometrie(0.0, 0.0, 0.0, 0.0, 0.1, 0.0)
        b.notaus(0.05, True)
        b.odometrie(0.1, 0.01, 0.0, 0.0, 0.1, 0.0)
        _, zeilen = b.abschluss(0.2)
        self.assertIn('NOT-AUS: Nachlauf offen – Beobachtung endet vorher (Weg seit dem NOT-AUS '
                      '0,01 m)', '\n'.join(zeilen))


class OhneMissionTest(unittest.TestCase):
    def test_bewegung_ohne_mission_wird_gezaehlt(self):
        b = ra.Beobachtung('beobachten', start=0.0, beginn=0.0, dauer=10.0)
        b.mission(0.0, mission('canceled', phase='abgebrochen', message='NOT-AUS: Raumfahrt beendet.'))
        for i, x in enumerate((0.0, 0.02, 0.05)):
            b.odometrie(i * 0.1, x, 0.0, 0.0, 0.2, 0.0)
            b.fahrbefehl('/cmd_vel', twist(lx=0.1))
            b.fahrbefehl('/cmd_vel_smoothed', twist(lx=0.1))       # andere Themen zählen hier nicht
        b.fahrbefehl('/cmd_vel', twist())                            # null zählt nicht
        b.mission(9.9, mission('canceled', phase='abgebrochen', message='NOT-AUS: Raumfahrt beendet.'))
        rueckgabe, zeilen = b.abschluss(10.0)
        self.assertEqual(rueckgabe, ra.ZEIT_ABGELAUFEN)
        self.assertIn('Ohne Mission (ganze Beobachtung): Befehle ≠0 auf /cmd_vel 3, Weg 0,05 m',
                      '\n'.join(zeilen))
        ohne_koordinaten(self, zeilen)

    def test_vor_der_mission_und_danach(self):
        b = ra.Beobachtung('beobachten', start=0.0, beginn=0.0, dauer=60.0)
        b.mission(0.0, mission())
        b.odometrie(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        b.fahrbefehl('/cmd_vel', twist(lx=0.05))                    # vor der Mission: zählt
        b.odometrie(0.5, 0.01, 0.0, 0.0, 0.0, 0.0)
        b.mission(1.0, mission('running', phase='fahre_zum_raum'))
        for i in range(5):                                           # während der Mission: nicht
            b.fahrbefehl('/cmd_vel', twist(lx=0.1))
            b.odometrie(1.1 + i * 0.1, 0.01 + 0.01 * (i + 1), 0.0, 0.0, 0.1, 0.0)
        self.assertEqual(b.ohne_mission_zeile(),
                         'Vor der Mission: Befehle ≠0 auf /cmd_vel 1, Weg 0,01 m')

    def test_ohne_odometrie(self):
        b = ra.Beobachtung('beobachten', start=0.0, beginn=0.0, dauer=5.0)
        self.assertEqual(b.ohne_mission_zeile(), 'Ohne Mission (ganze Beobachtung): Befehle ≠0 '
                                                 'auf /cmd_vel 0, Weg unbekannt (keine Odometrie, '
                                                 '/odom)')


class AusgabeTest(unittest.TestCase):
    def test_koordinaten_fallen_weg(self):
        for text in ('Ziel x=3.217, y: 1.893, yaw=0.731', "{'x': 3.217, 'y': 1.893}",
                     '"x": 3.217, "y": 1.893', 'bei (3.217, 1.893)', 'Pose [3.217, 1.893, 0.731]'):
            ohne_koordinaten(self, [ra.fremdtext(text)])

    def test_harmloses_bleibt(self):
        for text in ('Noch 2.31 m bis zum Raumziel.', 'Nav2-Raumfahrt fehlgeschlagen '
                     '(Action-Status 6).', "Fahrt zu 'Küche' wird gestartet."):
            self.assertEqual(ra.fremdtext(text), text)

    def test_steuerzeichen_und_laenge(self):
        self.assertEqual(ra.kurz('a\x1b[31mb\nc'), 'a [31mb c')
        self.assertEqual(len(ra.kurz('x' * 500, 50)), 50)

    def test_missionszeile_ohne_koordinaten(self):
        zeile = ra.missionszeile(mission('running', phase='fahre_zum_raum',
                                         message='Noch 1.20 m bis zum Raumziel.'))
        self.assertEqual(zeile, 'Mission: läuft (running), Phase fahre_zum_raum: Noch 1.20 m bis '
                                'zum Raumziel.')
        ohne_koordinaten(self, [zeile, ra.missionszeile({})])


class AntwortTest(unittest.TestCase):
    AUFTRAG = json.loads(KUECHE)

    def test_angenommen_abgelehnt_wartet(self):
        vorher = mission()
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, mission()), ('wartet', ''))
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, mission(
            'running', active_command=dict(self.AUFTRAG))), ('laeuft', ''))
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, mission(
            last_rejection='NOT-AUS aktiv oder unbekannt - keine Raumfahrt')),
            ('abgelehnt', 'NOT-AUS aktiv oder unbekannt - keine Raumfahrt'))

    def test_dieselbe_ablehnung_ist_keine_neue(self):
        vorher = mission(last_rejection='Grund A')
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, mission(last_rejection='Grund A')),
                         ('wartet', ''))
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, mission(
            'running', active_command=dict(self.AUFTRAG))), ('laeuft', ''))

    def test_schnelles_ende(self):
        vorher = mission('success', phase='angekommen', message='Raumziel erreicht.',
                         active_command={'type': 'go_to_room', 'room': 'Bad', 'room_id': 'bad'})
        jetzt = mission('failed', phase='fehler', message='Nav2 hat das Raumziel abgelehnt.',
                        active_command=dict(self.AUFTRAG))
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, jetzt), ('beendet', 'failed'))
        # schon vorher genau so gemeldet: keine Antwort auf diesen Auftrag
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, jetzt, dict(jetzt)), ('wartet', ''))

    def test_ende_ohne_start(self):
        """„Nav2 nicht erreichbar“: der mission_manager setzt active_command nicht neu."""
        vorher = mission()
        jetzt = mission('failed', phase='fehler',
                        message="Nav2 nicht erreichbar (Action '/navigate_to_pose').")
        self.assertEqual(ra.reaktion_raum(self.AUFTRAG, vorher, jetzt), ('beendet', 'failed'))


class BeobachtungTest(unittest.TestCase):
    def neu(self, art='beobachten', **mehr):
        return ra.Beobachtung(art, start=0.0, beginn=0.0, dauer=30.0, **mehr)

    def test_endzustaende_und_rueckgaben(self):
        for zustand, code in (('success', 0), ('failed', 1), ('canceled', 1)):
            b = self.neu()
            b.mission(0.1, mission('running'))
            b.mission(0.5, mission(zustand, message='Ende.'))
            self.assertFalse(b.fertig(1.0))                   # Nachlauf
            self.assertTrue(b.fertig(2.6))
            rueckgabe, zeilen = b.abschluss(2.6)
            self.assertEqual(rueckgabe, code, zustand)
            self.assertTrue(zeilen[-1].endswith(f'(Rückgabe {code})'), zeilen[-1])

    def test_wartende_fahrt_ist_kein_ende(self):
        """KONZEPT 10.42: Wartet Amadeus in der Fahrt (Phase wartet, state running), beobachtet
        das Werkzeug weiter; erst der Endzustand beendet die Beobachtung."""
        b = self.neu()
        b.mission(0.1, mission('running', phase='fahre_zum_raum', message='Noch 2.00 m.'))
        zeilen = b.mission(1.0, mission('running', phase='wartet',
                                        message='Weg versperrt. Amadeus fährt gleich weiter.'))
        self.assertTrue(any('Phase wartet: Weg versperrt.' in z for z in zeilen), zeilen)
        self.assertIsNone(b.ende)
        self.assertFalse(b.fertig(20.0))
        b.mission(21.0, mission('running', phase='nav2_ziel_senden', message='Es geht weiter.'))
        b.mission(29.0, mission('success', message='Raumziel erreicht.'))
        self.assertTrue(b.fertig(31.1))
        self.assertEqual(b.abschluss(31.1)[0], ra.ERFOLG)
        # läuft die Zeit im Warten ab, läuft die Mission weiter (Rückgabe 3)
        b = self.neu()
        b.mission(0.1, mission('running', phase='wartet', message='Weg versperrt.'))
        b.mission(29.5, mission('running', phase='wartet', message='Weg versperrt.'))
        self.assertTrue(b.fertig(30.0))
        rueckgabe, zeilen = b.abschluss(30.0)
        self.assertEqual(rueckgabe, ra.ZEIT_ABGELAUFEN)
        self.assertIn('die Mission läuft weiter', zeilen[-1])

    def test_altes_ende_zaehlt_nicht(self):
        b = self.neu()
        for i in range(150):                                 # alle 0,2 s derselbe alte Erfolg
            b.mission(0.1 + i * 0.2, mission('success', message='Raumziel erreicht.'))
        self.assertIsNone(b.ende)
        self.assertTrue(b.fertig(30.0))
        rueckgabe, zeilen = b.abschluss(30.0)
        self.assertEqual(rueckgabe, ra.ZEIT_ABGELAUFEN)
        self.assertIn('keine laufende Mission beendet', zeilen[-1])

    def test_restabstand_hoechstens_einmal_je_sekunde(self):
        b = self.neu()
        zeilen = b.mission(0.0, mission('running', phase='fahre_zum_raum',
                                        message='Nav2-Ziel angenommen; Raumfahrt laeuft.'))
        for i in range(1, 31):                               # 3 s, alle 0,1 s ein neuer Abstand
            t = i * 0.1
            zeilen += b.mission(t, mission('running', phase='fahre_zum_raum',
                                           message=f'Noch {3.0 - t:.2f} m bis zum Raumziel.'))
            if i % 10 == 0:
                zeilen += b.sekunde(t)
        abstaende = [z for z in zeilen if 'Noch ' in z]
        self.assertLessEqual(len(abstaende), 4)
        self.assertGreaterEqual(len(abstaende), 3)
        self.assertIn('Noch 0.00 m bis zum Raumziel.', abstaende[-1])

    def test_notaus_wechsel_und_stille(self):
        b = self.neu()
        self.assertEqual(len(b.notaus(0.1, False)), 1)
        self.assertEqual(b.notaus(0.3, False), [])
        self.assertIn('NOT-AUS: AKTIV (Halt)', b.notaus(0.5, True)[0])
        b.mission(1.5, mission())
        still = b.sekunde(1.6)
        self.assertTrue(any('NOT-AUS: keine frische Meldung' in z for z in still), still)
        self.assertFalse(any('NOT-AUS: keine frische' in z for z in b.sekunde(2.6)))
        self.assertIn('NOT-AUS: AKTIV (Halt)', b.notaus(2.7, True)[0])  # wieder da

    def test_abbruch_ohne_mission(self):
        b = self.neu('abbrechen', gesendet=0.0, vorher=mission(), vorher_zeit=0.0)
        b.mission(0.1, mission())
        b.sekunde(5.0)
        rueckgabe, zeilen = b.abschluss(5.0)
        self.assertEqual(rueckgabe, ra.ABGELEHNT)
        self.assertIn('keine laufende Mission', zeilen[-1])

    def test_abbruch_basis_aus_erstem_status(self):
        b = self.neu('abbrechen', gesendet=0.0)
        b.mission(0.2, mission('running', phase='abbruch_angefordert', cancel_pending=True))
        b.mission(0.6, mission('canceled', phase='abgebrochen', message='Raumfahrt abgebrochen.'))
        self.assertEqual(b.abschluss(3.0)[0], ra.GESCHEITERT)


# ---------------------------------------------------------------------------
#  Ganzer Ablauf mit gespielter Umgebung
# ---------------------------------------------------------------------------

class Spiel:
    """Uhr, Meldungen (alle 0,2 s), Karte und ein einfacher mission_manager, ohne ROS."""

    def __init__(self, *, notaus=False, bereit=True, status=None, antwort='erfolg',
                 empfaenger=('mission_manager',), verbunden=1, knoten=None, cmd_vel=(),
                 fahrzeit=3.0, notaus_nach=None, mit_status=True, karte_=None, ohne_karte=False,
                 mit_odom=False, odom_haelt=True):
        self.t = 1000.0
        self.zeilen: list[str] = []
        self.gesendet: list[str] = []
        self.notaus_wert = notaus
        self.bereit = bereit
        self.status = mission() if status is None else status
        self.mit_status = mit_status
        self.antwort = antwort
        self.empfaenger, self.verbunden = empfaenger, verbunden
        self.knoten = knoten if knoten is not None else ('mission_manager', ra.LESER_KNOTEN)
        self.cmd_vel = cmd_vel
        self.fahrzeit = fahrzeit
        self.notaus_nach = notaus_nach
        # Odometrie (gespielt): Start auf einer auffälligen Koordinate, die nie
        # ausgegeben werden darf; nach dem NOT-AUS bremst Amadeus mit 0,3 m/s²
        # (oder mit odom_haelt=False gar nicht).
        self.mit_odom, self.odom_haelt = mit_odom, odom_haelt
        self.x, self.v = 1.137, 0.0
        self.ereignisse: list = []
        self.takt = self.t
        self.ablauf = ra.Ablauf(lambda: self.t, self.zeilen.append, self.senden, self.drehen)
        if not ohne_karte:                      # gehaltene Karte: kommt sofort
            self.ablauf.karte(karte() if karte_ is None else karte_)

    # --- gespielter ROS-Teil ---
    def plane(self, nach, aktion):
        self.ereignisse.append((self.t + nach, len(self.ereignisse), aktion))

    def drehen(self, sekunden):
        self.t = round(self.t + sekunden, 6)
        faellig = sorted(e for e in self.ereignisse if e[0] <= self.t)
        self.ereignisse = [e for e in self.ereignisse if e[0] > self.t]
        for _, _, aktion in faellig:
            aktion()
        while self.takt <= self.t:
            self.periodisch()
            self.takt = round(self.takt + 0.2, 6)

    def melde(self):
        if self.mit_status:
            self.ablauf.missionsstatus(json.dumps(self.status, ensure_ascii=False))

    def setze(self, **werte):
        self.status.update(werte)
        self.melde()

    def periodisch(self):
        self.melde()
        if self.notaus_wert is not None:
            self.ablauf.notaus(self.notaus_wert)
        if self.bereit is not None:
            self.ablauf.wiederfinden(self.bereit)
        self.ablauf.raumstatus(raumstatus())
        self.ablauf.graph(auftrag_empfaenger=self.empfaenger, auftrag_verbunden=self.verbunden,
                          cmd_vel_empfaenger=self.cmd_vel, knoten=self.knoten,
                          typen={t: [ra.TWIST_TYP] for t in ra.FAHRBEFEHL_THEMEN})
        faehrt = self.status.get('state') == 'running' and not self.notaus_wert
        self.ablauf.fahrbefehl('/cmd_vel_nav_raw', twist(lx=0.1, az=0.2))
        self.ablauf.fahrbefehl('/cmd_vel_nav', twist(lx=0.1 if faehrt else 0.0))
        self.ablauf.fahrbefehl('/cmd_vel_smoothed', twist(lx=0.08 if faehrt else 0.0))
        self.ablauf.fahrbefehl('/cmd_vel', twist(lx=0.08 if faehrt else 0.0))
        if self.mit_odom:
            if faehrt or (self.v > 0 and not self.odom_haelt):
                self.v = 0.1
            else:
                self.v = max(0.0, round(self.v - 0.06, 6))
            self.x = round(self.x + self.v * 0.2, 6)
            self.ablauf.odometrie(self.x, 0.523, 0.731, self.v, 0.0)

    def senden(self, text):
        self.gesendet.append(text)
        befehl, fehler = decode_command_payload(text)
        assert fehler is None, fehler
        self.plane(0.05, lambda: self.reagiere(befehl))

    def reagiere(self, befehl):
        if befehl.get('type') == 'cancel':
            if self.status['state'] != 'running':
                self.setze(last_rejection='Keine laufende Mission')
                return
            self.setze(phase='abbruch_angefordert', cancel_pending=True,
                       message='Mission durch GUI abgebrochen; warte auf Action-Bestaetigung ...')
            self.plane(0.4, lambda: self.setze(state='canceled', phase='abgebrochen',
                                               cancel_pending=False,
                                               message='Raumfahrt abgebrochen.'))
            return
        if self.antwort == 'stumm':
            return
        if self.antwort == 'ablehnen':
            self.setze(last_rejection='Reale Raumfahrt gesperrt: globale Lokalisierung fehlt '
                                      'oder ist veraltet')
            return
        if self.antwort == 'nav2_fehlt':
            self.setze(last_rejection='', state='failed', phase='fehler',
                       message="Nav2 nicht erreichbar (Action '/navigate_to_pose').")
            return
        self.setze(last_rejection='', state='running', phase='nav2_ziel_senden',
                   message="Fahrt zu 'Küche' wird gestartet.", active_command=dict(befehl))
        self.plane(0.1, lambda: self.setze(phase='fahre_zum_raum',
                                           message='Nav2-Ziel angenommen; Raumfahrt laeuft.'))
        for i in range(1, int(self.fahrzeit * 10)):
            rest = 2.5 * (1.0 - i / (self.fahrzeit * 10))
            self.plane(0.1 + i * 0.1,
                       lambda r=rest: self.status['state'] == 'running'
                       and self.setze(message=f'Noch {r:.2f} m bis zum Raumziel.'))
        if self.notaus_nach is not None:
            def notaus():
                self.notaus_wert = True
                self.ablauf.notaus(True)
                self.setze(phase='abbruch_angefordert', cancel_pending=True,
                           message='NOT-AUS: Raumfahrt beendet; warte auf Action-Bestaetigung ...')
                self.plane(0.3, lambda: self.setze(state='canceled', phase='abgebrochen',
                                                   cancel_pending=False,
                                                   message='NOT-AUS: Raumfahrt beendet.'))
            self.plane(self.notaus_nach, notaus)
        elif self.antwort == 'erfolg':
            self.plane(self.fahrzeit, lambda: self.setze(state='success', phase='angekommen',
                                                         message='Raumziel erreicht.',
                                                         progress=1.0))
        elif self.antwort == 'fehler':
            self.plane(self.fahrzeit, lambda: self.setze(
                state='failed', phase='fehler',
                message='Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).'))
        # 'endlos': die Fahrt endet nie

    def dauer(self):
        return self.t - self.ablauf.start


class AblaufRaumTest(unittest.TestCase):
    def lauf(self, spiel, eingabe='  küche ', **mehr):
        code = spiel.ablauf.raum(eingabe, **mehr)
        ohne_koordinaten(self, spiel.zeilen)
        return code

    def test_genau_ein_auftrag_und_erfolg(self):
        spiel = Spiel()
        self.assertEqual(self.lauf(spiel, ohne_antrieb=True), ra.ERFOLG, '\n'.join(spiel.zeilen))
        self.assertEqual(spiel.gesendet, [KUECHE])
        self.assertEqual(sum('GESENDET' in z for z in spiel.zeilen), 1)
        self.assertIn('Auftrag vom mission_manager angenommen', '\n'.join(spiel.zeilen))
        self.assertTrue(spiel.zeilen[-1].startswith('ERGEBNIS: Raumfahrt nach „Küche“ '
                                                    'erfolgreich beendet – Raumziel erreicht.'))
        self.assertTrue(spiel.zeilen[-1].endswith('(Rückgabe 0)'))
        zaehlzeilen = [z for z in spiel.zeilen if 'Fahrbefehle je s' in z]
        self.assertGreaterEqual(len(zaehlzeilen), 4)
        self.assertIn('/cmd_vel_nav_raw 5/5, /cmd_vel_nav 5/5, /cmd_vel_smoothed 5/5, '
                      '/cmd_vel 5/5; Empfänger /cmd_vel: 0', zaehlzeilen[1])
        self.assertIn('Fahrbefehle gesamt', spiel.zeilen[-2])
        self.assertLessEqual(sum('Noch ' in z for z in spiel.zeilen), 5)   # 3 s Fahrt
        # erst nach 2 s Zuhören gesendet
        gesendet = next(z for z in spiel.zeilen if 'GESENDET' in z)
        sekunde = re.match(r'\[\s*(\d+),(\d) s\] GESENDET', gesendet)
        self.assertIsNotNone(sekunde, gesendet)
        self.assertGreaterEqual(int(sekunde.group(1)), 2)

    def test_notaus_aktiv_nichts_gesendet(self):
        spiel = Spiel(notaus=True)
        self.assertEqual(self.lauf(spiel), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [])
        self.assertTrue(spiel.zeilen[-1].startswith('ABGELEHNT: NOT-AUS aktiv'), spiel.zeilen[-1])
        self.assertIn('nichts gesendet (Rückgabe 2)', spiel.zeilen[-1])
        self.assertLess(spiel.dauer(), 2.2)                  # sofort nach dem Zuhören

    def test_daten_fehlen_wartet_dann_ablehnung(self):
        for spiel, teil in ((Spiel(notaus=None), 'NOT-AUS-Zustand fehlt'),
                            (Spiel(bereit=None), 'Wiederfinden fehlt'),
                            (Spiel(mit_status=False), 'Missionsstatus fehlt'),
                            (Spiel(empfaenger=()), 'empfängt keine Aufträge'),
                            (Spiel(verbunden=0), 'noch nicht hergestellt')):
            self.assertEqual(self.lauf(spiel), ra.ABGELEHNT, teil)
            self.assertEqual(spiel.gesendet, [], teil)
            self.assertTrue(spiel.zeilen[-1].startswith('DATEN FEHLEN: '), spiel.zeilen[-1])
            self.assertIn(teil, spiel.zeilen[-1])
            self.assertGreaterEqual(spiel.dauer(), ra.HOECHSTENS_WARTEN_S)

    def test_ablehnung_vor_dem_senden(self):
        for spiel, eingabe, teil in (
                (Spiel(), 'Bad', 'hat noch kein Fahrziel'),
                (Spiel(), 'Keller', 'unbekannt'),
                (Spiel(bereit=False), 'Küche', 'Standort nicht bestätigt'),
                (Spiel(status=mission('running')), 'Küche', 'läuft schon'),
                (Spiel(knoten=('mission_manager', 'base_hardware')), 'Küche',
                 'base_hardware läuft')):
            self.assertEqual(self.lauf(spiel, eingabe, ohne_antrieb=True), ra.ABGELEHNT, teil)
            self.assertEqual(spiel.gesendet, [], teil)
            self.assertIn(teil, spiel.zeilen[-1])

    def test_fahrziel_zu_eng_nichts_gesendet(self):
        spiel = Spiel(karte_=karte(wand_abstand=0.49))
        self.assertEqual(self.lauf(spiel), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [])
        self.assertTrue(spiel.zeilen[-1].startswith('ABGELEHNT: Fahrziel zu eng (mindestens '
                                                    '50 cm frei) – in der App neu setzen'),
                        spiel.zeilen[-1])
        self.assertIn('nichts gesendet (Rückgabe 2)', spiel.zeilen[-1])
        self.assertLess(spiel.dauer(), 2.2)                  # sofort nach dem Zuhören
        spiel = Spiel(karte_=karte(wand_abstand=0.50))
        self.assertEqual(self.lauf(spiel), ra.ERFOLG, '\n'.join(spiel.zeilen))
        self.assertEqual(spiel.gesendet, [KUECHE])

    def test_ohne_karte_daten_fehlen(self):
        spiel = Spiel(ohne_karte=True)
        self.assertEqual(self.lauf(spiel), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [])
        self.assertTrue(spiel.zeilen[-1].startswith('DATEN FEHLEN: keine Karte /map'),
                        spiel.zeilen[-1])
        self.assertGreaterEqual(spiel.dauer(), ra.HOECHSTENS_WARTEN_S)

    def test_mission_manager_lehnt_ab(self):
        spiel = Spiel(antwort='ablehnen')
        self.assertEqual(self.lauf(spiel), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [KUECHE])
        self.assertEqual(spiel.zeilen[-1], 'ABGELEHNT vom mission_manager: Reale Raumfahrt '
                                           'gesperrt: globale Lokalisierung fehlt oder ist '
                                           'veraltet (Rückgabe 2)')

    def test_dieselbe_ablehnung_wie_vorher(self):
        grund = 'Reale Raumfahrt gesperrt: globale Lokalisierung fehlt oder ist veraltet'
        spiel = Spiel(antwort='ablehnen', status=mission(last_rejection=grund))
        self.assertEqual(self.lauf(spiel), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [KUECHE])
        self.assertIn('keine erkennbare Antwort', spiel.zeilen[-1])
        self.assertIn('schon vor dem Senden abgelehnt', spiel.zeilen[-1])

    def test_keine_antwort(self):
        spiel = Spiel(antwort='stumm')
        self.assertEqual(self.lauf(spiel), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [KUECHE])
        self.assertIn('keine erkennbare Antwort des mission_manager in 5 s', spiel.zeilen[-1])

    def test_fahrt_scheitert_oder_nav2_fehlt(self):
        for antwort, teil in (('fehler', 'fehlgeschlagen – Nav2-Raumfahrt fehlgeschlagen'),
                              ('nav2_fehlt', 'fehlgeschlagen – Nav2 nicht erreichbar')):
            spiel = Spiel(antwort=antwort)
            self.assertEqual(self.lauf(spiel), ra.GESCHEITERT, antwort)
            self.assertEqual(spiel.gesendet, [KUECHE])
            self.assertIn(teil, spiel.zeilen[-1])

    def test_notaus_waehrend_der_fahrt(self):
        spiel = Spiel(notaus_nach=1.0)
        self.assertEqual(self.lauf(spiel), ra.GESCHEITERT)
        self.assertEqual(spiel.gesendet, [KUECHE])
        text = '\n'.join(spiel.zeilen)
        self.assertIn('NOT-AUS: AKTIV (Halt)', text)
        self.assertIn('abgebrochen – NOT-AUS: Raumfahrt beendet.', spiel.zeilen[-1])
        # nach dem NOT-AUS gibt das gespielte Tor nur noch null weiter
        letzte = [z for z in spiel.zeilen if 'Fahrbefehle je s' in z][-1]
        self.assertIn('/cmd_vel_nav 5/0', letzte)

    def test_notaus_nachlauf_aus_der_odometrie(self):
        spiel = Spiel(notaus_nach=1.0, mit_odom=True)
        self.assertEqual(self.lauf(spiel), ra.GESCHEITERT)
        text = '\n'.join(spiel.zeilen)
        zeile = next(z for z in spiel.zeilen if 'Nachlauf' in z)
        treffer = re.search(r'steht laut Odometrie nach (\d+),(\d) s; Nachlauf (\d+),(\d\d) m, '
                            r'0°', zeile)
        self.assertIsNotNone(treffer, zeile)
        self.assertLessEqual(float(f'{treffer.group(3)}.{treffer.group(4)}'), 0.05)
        self.assertLessEqual(float(f'{treffer.group(1)}.{treffer.group(2)}'), 1.5)
        self.assertRegex(zeile, r'\(beim NOT-AUS 0,10 m/s, Weg bis dahin 0,\d\d m\)$')
        self.assertIn('Vor der Mission: Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m', spiel.zeilen[-3])
        self.assertIn('Odometrie: Weg', text)
        self.assertIn('Odometrie gesamt: Weg', spiel.zeilen[-2])
        self.assertIn('abgebrochen – NOT-AUS: Raumfahrt beendet.', spiel.zeilen[-1])
        self.assertEqual(sum('Nachlauf' in z for z in spiel.zeilen), 1)

    def test_notaus_ohne_halt_meldet_noch_nicht(self):
        spiel = Spiel(notaus_nach=1.0, mit_odom=True, odom_haelt=False)
        self.assertEqual(self.lauf(spiel), ra.GESCHEITERT)
        zeile = next(z for z in spiel.zeilen if 'Nachlauf' in z or 'NOCH NICHT' in z)
        self.assertIn('steht laut Odometrie nach 5 s NOCH NICHT', zeile)
        self.assertIn('jetzt 0,10 m/s', zeile)
        # Die Beobachtung wartet auf die Frist, obwohl die Mission vorher endet.
        self.assertGreaterEqual(spiel.dauer(), 2.0 + 1.0 + ra.NACHLAUF_FRIST_S)

    def test_notaus_ohne_odometrie(self):
        spiel = Spiel(notaus_nach=1.0)
        self.assertEqual(self.lauf(spiel), ra.GESCHEITERT)
        self.assertIn('NOT-AUS: Nachlauf unbekannt – keine frische Odometrie',
                      '\n'.join(spiel.zeilen))
        self.assertIn('Odometrie: keine Meldung (/odom)', spiel.zeilen[-2])

    def test_zeit_abgelaufen(self):
        spiel = Spiel(antwort='endlos')
        self.assertEqual(self.lauf(spiel, dauer=6.0), ra.ZEIT_ABGELAUFEN)
        self.assertEqual(spiel.gesendet, [KUECHE])
        self.assertTrue(spiel.zeilen[-1].startswith('ZEIT ABGELAUFEN nach 6 s: die Mission läuft '
                                                    'weiter'))
        self.assertIn('--abbrechen', spiel.zeilen[-1])

    def test_unterbrochen(self):
        spiel = Spiel()
        self.assertEqual(spiel.ablauf.unterbrochen(), ra.ABGELEHNT)
        self.assertIn('nichts gesendet', spiel.zeilen[-1])
        spiel = Spiel(antwort='endlos')
        self.assertEqual(spiel.ablauf.raum('Küche', dauer=4.0), ra.ZEIT_ABGELAUFEN)
        self.assertEqual(spiel.ablauf.unterbrochen(), ra.ZEIT_ABGELAUFEN)
        self.assertIn('läuft weiter', spiel.zeilen[-1])
        self.assertEqual(spiel.gesendet, [KUECHE])


class AblaufAndereTest(unittest.TestCase):
    def test_abbrechen_laufende_mission(self):
        spiel = Spiel(status=mission('running', phase='fahre_zum_raum',
                                     active_command=json.loads(KUECHE)))
        self.assertEqual(spiel.ablauf.abbrechen(), ra.GESCHEITERT)
        self.assertEqual(spiel.gesendet, [ra.NUTZLAST_ABBRUCH])
        self.assertTrue(spiel.zeilen[-1].startswith('ERGEBNIS: Mission abgebrochen – Raumfahrt '
                                                    'abgebrochen.'), spiel.zeilen[-1])
        self.assertIn('kein Sicherheitshalt', '\n'.join(spiel.zeilen))
        ohne_koordinaten(self, spiel.zeilen)

    def test_abbrechen_ohne_mission(self):
        spiel = Spiel()
        self.assertEqual(spiel.ablauf.abbrechen(), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [ra.NUTZLAST_ABBRUCH])
        self.assertEqual(spiel.zeilen[-1], 'ABGELEHNT vom mission_manager: Keine laufende Mission '
                                           '(Rückgabe 2)')

    def test_abbrechen_ohne_mission_manager(self):
        spiel = Spiel(empfaenger=())
        self.assertEqual(spiel.ablauf.abbrechen(), ra.ABGELEHNT)
        self.assertEqual(spiel.gesendet, [])
        self.assertTrue(spiel.zeilen[-1].startswith('NICHT GESENDET: mission_manager empfängt'))

    def test_beobachten_bis_zum_ende(self):
        spiel = Spiel(status=mission('running', phase='fahre_zum_raum',
                                     active_command=json.loads(KUECHE)))
        spiel.plane(2.0, lambda: spiel.setze(state='success', phase='angekommen',
                                             message='Raumziel erreicht.'))
        self.assertEqual(spiel.ablauf.beobachten(30.0), ra.ERFOLG)
        self.assertEqual(spiel.gesendet, [])
        self.assertLess(spiel.dauer(), 5.0)
        self.assertIn('Mission: läuft (running), Phase fahre_zum_raum', spiel.zeilen[1])

    def test_beobachten_mit_aufzeichner(self):
        """K-6i: Sekundenzeile mit dem Aufzeichner der Messfahrt als Mithörer."""
        spiel = Spiel(status=mission('running', phase='fahre_zum_raum',
                                     active_command=json.loads(KUECHE)),
                      cmd_vel=('base_hardware', 'raumfahrt_messung_aufzeichnung'))
        spiel.plane(2.5, lambda: spiel.setze(state='success', phase='angekommen',
                                             message='Raumziel erreicht.'))
        self.assertEqual(spiel.ablauf.beobachten(30.0), ra.ERFOLG)
        zaehlzeilen = [z for z in spiel.zeilen if 'Fahrbefehle je s' in z]
        self.assertTrue(zaehlzeilen)
        for z in zaehlzeilen:
            self.assertIn('Empfänger /cmd_vel: 1 (base_hardware); '
                          'mitlesend: raumfahrt_messung_aufzeichnung', z)

    def test_beobachten_ohne_status_oder_ruhig(self):
        spiel = Spiel(mit_status=False)
        self.assertEqual(spiel.ablauf.beobachten(3.0), ra.ABGELEHNT)
        self.assertTrue(spiel.zeilen[-1].startswith('DATEN FEHLEN: kein Missionsstatus'))
        spiel = Spiel(status=mission('success', message='Raumziel erreicht.'))
        self.assertEqual(spiel.ablauf.beobachten(3.0), ra.ZEIT_ABGELAUFEN)
        self.assertEqual(spiel.gesendet, [])

    def test_einmal_sender(self):
        gesendet = []
        sender = ra.EinmalSender(gesendet.append)
        sender('a')
        with self.assertRaises(RuntimeError):
            sender('b')
        self.assertEqual(gesendet, ['a'])


class AufrufTest(unittest.TestCase):
    def test_falsche_aufrufe_enden_mit_2(self):
        for argumente in (['--raum', '  '], ['--beobachten', '5', '--dauer', '3'],
                          ['--abbrechen', '--ohne-antrieb'], ['--beobachten', '0'],
                          ['--raum', 'Küche', '--beobachten', '5'], []):
            with self.assertRaises(SystemExit) as ende, \
                    open(os.devnull, 'w') as leer:
                fehler, sys.stderr = sys.stderr, leer
                try:
                    ra.main(argumente)
                finally:
                    sys.stderr = fehler
            self.assertEqual(ende.exception.code, 2, argumente)

    def test_sekunden(self):
        self.assertEqual(ra._sekunden('1,5'), 1.5)
        for text in ('0', '-1', 'nan', 'inf', 'x', '4000'):
            with self.assertRaises(Exception):
                ra._sekunden(text)


# ---------------------------------------------------------------------------
#  Mit ROS: gespielter mission_manager, echtes Werkzeug (nur auf Wunsch)
# ---------------------------------------------------------------------------

GESPIELT = r'''
import json, sys, time
import rclpy
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from geometry_msgs.msg import Twist
from nav_msgs.msg import OccupancyGrid, Odometry
from std_msgs.msg import Bool, String

d = json.loads(sys.argv[1])
rclpy.init()
# Nie in einer belegten Domäne: erst zuhören, ob dort schon jemand ist.
probe = rclpy.create_node('raumauftrag_test_probe')
ende = time.monotonic() + 1.5
while time.monotonic() < ende:
    rclpy.spin_once(probe, timeout_sec=0.1)
fremde = [n for n in probe.get_node_names() if n != 'raumauftrag_test_probe']
probe.destroy_node()
if fremde:
    print('DOMÄNE BELEGT: ' + ', '.join(sorted(fremde)), flush=True)
    rclpy.try_shutdown()
    sys.exit(3)

fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                  durability=DurabilityPolicy.TRANSIENT_LOCAL)
mm = rclpy.create_node('mission_manager')
sm = rclpy.create_node('semantic_map_manager')
sf = rclpy.create_node('safety_monitor')
lg = rclpy.create_node('localization_guard')
leser = rclpy.create_node('hwt601_encoder_shadow_reader')
cs = rclpy.create_node('controller_server')
ks = rclpy.create_node('karte_ansehen_map_server')
ekf = rclpy.create_node('ekf_filter_node')
alle = [mm, sm, sf, lg, leser, cs, ks, ekf]
status = {'state': 'idle', 'phase': 'bereit', 'message': 'Bereit', 'progress': 0.0,
          'active_command': {}, 'cancel_pending': False, 'last_rejection': '',
          'semantic_map': {'available': True, 'map_fingerprint': d['fp']},
          'go_to_room_execution': 'nav2_explicit_opt_in'}
status_pub = mm.create_publisher(String, '/mission_manager/status_json', fest)
raum_pub = sm.create_publisher(String, '/semantic_map/status_json', fest)
notaus_pub = sf.create_publisher(Bool, '/safety/estop', fest)
bereit_pub = lg.create_publisher(Bool, '/localization/ready', 1)
roh_pub = cs.create_publisher(Twist, '/cmd_vel_nav_raw', 10)
odom_pub = ekf.create_publisher(Odometry, '/odom', 10)
fahrt = {'ende': None}
# Odometrie auf einer auffälligen Koordinate (darf nie ausgegeben werden)
lage = {'x': 4.561, 'v': 0.0}

def odom_takt():
    lage['v'] = 0.1 if status['state'] == 'running' else 0.0
    lage['x'] += lage['v'] * 0.05
    o = Odometry()
    o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
    o.pose.pose.position.x, o.pose.pose.position.y = lage['x'], 2.749
    o.pose.pose.orientation.w = 1.0
    o.twist.twist.linear.x = lage['v']
    odom_pub.publish(o)

ekf.create_timer(0.05, odom_takt)

def melde():
    status_pub.publish(String(data=json.dumps(status, ensure_ascii=False)))

def auftrag(msg):
    with open(d['protokoll'], 'a', encoding='utf-8') as f:
        f.write(msg.data + '\n')
    befehl = json.loads(msg.data)
    if befehl.get('type') == 'go_to_room' and status['state'] != 'running':
        status.update(state='running', phase='fahre_zum_raum', last_rejection='',
                      message='Nav2-Ziel angenommen; Raumfahrt laeuft.', active_command=befehl)
        fahrt['ende'] = time.monotonic() + 1.5
    elif befehl.get('type') == 'cancel' and status['state'] != 'running':
        status['last_rejection'] = 'Keine laufende Mission'
    else:
        status['last_rejection'] = 'Es laeuft bereits eine Mission'
    melde()

mm.create_subscription(String, '/mission_manager/command_json', auftrag, 10)

def takt():
    if fahrt['ende'] is not None and time.monotonic() >= fahrt['ende']:
        status.update(state='success', phase='angekommen', message='Raumziel erreicht.',
                      progress=1.0)
        fahrt['ende'] = None
    melde()
    notaus_pub.publish(Bool(data=d['notaus']))
    bereit_pub.publish(Bool(data=True))
    befehl = Twist()
    befehl.linear.x = 0.1 if status['state'] == 'running' else 0.0
    roh_pub.publish(befehl)   # nur der Regler-Ausgang; nie /cmd_vel

mm.create_timer(0.1, takt)
raum_pub.publish(String(data=d['raumstatus']))
sm.create_timer(2.0, lambda: raum_pub.publish(String(data=d['raumstatus'])))
k = d['karte']
gitter = OccupancyGrid()
gitter.header.frame_id = 'map'
gitter.info.width, gitter.info.height = k['breite'], k['hoehe']
gitter.info.resolution = k['raster']
gitter.info.origin.position.x, gitter.info.origin.position.y = k['ursprung'][0], k['ursprung'][1]
gitter.info.origin.orientation.w = 1.0
gitter.data = k['daten']
ks.create_publisher(OccupancyGrid, '/map', fest).publish(gitter)   # gehalten wie der Kartenserver
ausfuehrer = SingleThreadedExecutor()
for n in alle:
    ausfuehrer.add_node(n)
open(d['bereit'], 'w').close()
try:
    ausfuehrer.spin()
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    for n in alle:
        n.destroy_node()
    rclpy.try_shutdown()
'''


def _ros_da():
    try:
        import rclpy  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(os.environ.get('RAUMAUFTRAG_ROS_TEST') == '1' and _ros_da(),
                     'nur mit RAUMAUFTRAG_ROS_TEST=1 und geladener ROS-Umgebung (eigene Domäne)')
class MitRosTest(unittest.TestCase):
    def setUp(self):
        # Eigene Domäne, nur lokal; der gespielte Start prüft zusätzlich, dass sie leer ist.
        domaene = os.environ.get('RAUMAUFTRAG_TEST_DOMAENE', '83')
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.protokoll_datei = self.tmp / 'auftraege.txt'
        self.umgebung = dict(os.environ, ROS_DOMAIN_ID=domaene, ROS_LOCALHOST_ONLY='1',
                             ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST')
        self.gespielt = None

    def tearDown(self):
        if self.gespielt is not None and self.gespielt.poll() is None:
            self.gespielt.send_signal(signal.SIGINT)       # genau ein SIGINT an das eigene Kind
            try:
                self.gespielt.wait(timeout=20)
            except subprocess.TimeoutExpired:
                pass                                       # kein zweites Signal
        self._tmp.cleanup()

    def starte(self, notaus=False, wand_abstand=None):
        bereit = self.tmp / 'bereit'
        k = karte(wand_abstand=wand_abstand)
        # Fingerabdruck der gespielten Karte genau so, wie das Werkzeug ihn aus /map rechnet
        fp = ra.karte_aus_nachricht(kartennachricht(k))['fingerprint']
        self.assertIsNotNone(fp)
        daten = {'notaus': notaus, 'bereit': str(bereit), 'protokoll': str(self.protokoll_datei),
                 'raumstatus': raumstatus(fingerprint=fp), 'fp': fp,
                 'karte': dict(k, fingerprint=None)}
        ausgabe = (self.tmp / 'gespielt.log').open('w')
        self.addCleanup(ausgabe.close)
        self.gespielt = subprocess.Popen([sys.executable, '-c', GESPIELT, json.dumps(daten)],
                                         env=self.umgebung, stdin=subprocess.DEVNULL,
                                         stdout=ausgabe, stderr=subprocess.STDOUT)
        ende = time.monotonic() + 30
        while not bereit.exists() and time.monotonic() < ende:
            if self.gespielt.poll() is not None:
                self.fail('gespielter Start endete: '
                          + (self.tmp / 'gespielt.log').read_text()[-2000:])
            time.sleep(0.05)
        self.assertTrue(bereit.exists())

    def werkzeug(self, *argumente):
        lauf = subprocess.run([sys.executable, str(HIER / 'raumauftrag.py'), *argumente],
                              env=self.umgebung, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=90)
        ohne_koordinaten(self, lauf.stdout.splitlines() + lauf.stderr.splitlines())
        return lauf

    def protokoll(self):
        if not self.protokoll_datei.exists():
            return []
        return self.protokoll_datei.read_text(encoding='utf-8').splitlines()

    def test_genau_ein_auftrag_kommt_an(self):
        self.starte()
        lauf = self.werkzeug('--raum', '  küche ', '--dauer', '20', '--ohne-antrieb')
        self.assertEqual(lauf.returncode, ra.ERFOLG, lauf.stdout + lauf.stderr)
        time.sleep(0.5)
        self.assertEqual(self.protokoll(), [KUECHE])
        self.assertEqual(lauf.stdout.count('GESENDET'), 1)
        zeilen = lauf.stdout.splitlines()
        self.assertTrue(zeilen[-1].startswith('ERGEBNIS: Raumfahrt nach „Küche“ erfolgreich'),
                        lauf.stdout)
        self.assertRegex(lauf.stdout, r'/cmd_vel_nav_raw \d+/[1-9]')
        self.assertIn('Empfänger /cmd_vel: 0', lauf.stdout)
        # Odometrie aus echten Nachrichten: etwa 1,5 s mit 0,1 m/s
        weg = re.search(r'Odometrie gesamt: Weg (\d+),(\d\d) m, Drehung 0°', lauf.stdout)
        self.assertIsNotNone(weg, lauf.stdout)
        self.assertTrue(0.08 <= float(f'{weg.group(1)}.{weg.group(2)}') <= 0.25, weg.group(0))
        self.assertIn('jetzt 0,10 m/s', lauf.stdout)
        self.assertIn('Vor der Mission: Befehle ≠0 auf /cmd_vel 0, Weg 0,00 m', lauf.stdout)
        # Abbruch ohne laufende Mission: genau ein Abbruch kommt an, abgelehnt
        lauf = self.werkzeug('--abbrechen', '--dauer', '5')
        self.assertEqual(lauf.returncode, ra.ABGELEHNT, lauf.stdout + lauf.stderr)
        self.assertIn('Keine laufende Mission', lauf.stdout.splitlines()[-1])
        time.sleep(0.5)
        self.assertEqual(self.protokoll(), [KUECHE, ra.NUTZLAST_ABBRUCH])

    def test_fahrziel_zu_eng_kein_auftrag(self):
        self.starte(wand_abstand=0.49)
        lauf = self.werkzeug('--raum', 'Küche', '--dauer', '5')
        self.assertEqual(lauf.returncode, ra.ABGELEHNT, lauf.stdout + lauf.stderr)
        self.assertIn('Fahrziel zu eng (mindestens 50 cm frei) – in der App neu setzen',
                      lauf.stdout.splitlines()[-1])
        self.assertIn('Fahrziel: Freiraum 0,49 m auf der Karte', lauf.stdout)
        time.sleep(0.5)
        self.assertEqual(self.protokoll(), [])

    def test_notaus_aktiv_kein_auftrag(self):
        self.starte(notaus=True)
        lauf = self.werkzeug('--raum', 'Küche', '--dauer', '5')
        self.assertEqual(lauf.returncode, ra.ABGELEHNT, lauf.stdout + lauf.stderr)
        self.assertIn('NOT-AUS aktiv', lauf.stdout.splitlines()[-1])
        time.sleep(0.5)
        self.assertEqual(self.protokoll(), [])


if __name__ == '__main__':
    unittest.main()

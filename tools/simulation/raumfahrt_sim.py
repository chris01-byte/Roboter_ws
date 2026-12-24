#!/usr/bin/env python3
"""Geschlossene Simulation der Raumfahrt K-6b (go_to_room ohne Nahbereichssensoren).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Stufe K-6b; MASTERPLAN §11, Nachtrag 07.12.2026). Nur Cloud, ROS 2 Jazzy,
gespielte Wohnung: nicht am Jetson, keine echten Wohnungsdaten, keine
Abnahme am Roboter.

Echt (Produkt, unverändert gestartet):
- src/robot_bringup/launch/raumfahrt_kern.launch.py mit karte:=<Fassung>,
  antrieb:=true, rosbridge:=false und zusatz_parameter:=<Jazzy-Datei>:
  Kartenserver, Kartenspeicher, Raumspeicher, AMCL, localization_guard,
  global_scan_localizer, Nav2 mit nav2_raumfahrt.yaml, Kollisionsmonitor mit
  kollisionsmonitor_raumfahrt.yaml, Fahrtor, safety_monitor, mission_manager;
- scan_vereinheitlichen (/scan -> /scan_normiert, 2160 Strahlen); am Roboter
  startet ihn die Basis, der Kern bringt ihn nicht mit;
- die Fassung speichert der echte Kartenspeicher-Code (MapRepository), die
  Räume mit Fahrziel entstehen über /semantic_map/command_json (upsert_room
  wie die App), die Bindung stößt genau ein „list“ an den Kartenspeicher an
  (wie die App beim Öffnen);
- der Raumauftrag geht über tools/kartierung/raumauftrag.py --raum NAME
  (seit S3 in Szenarien mit ``auftraege`` mehrere nacheinander, wahlweise
  direkt wie die App auf /mission_manager/command_json).

Gespielt (diese Datei):
- die Wohnung (sh_robustheit_welt.GrundrissWelt) und daraus eine 3-cm-Karte:
  Wände und raumhohe Möbel belegt, Räume und Türöffnungen frei, außen
  unbekannt; niedrige Hindernisse stehen NICHT in der Karte;
- die Anlage: Fahrmodell des ESS23-RS-Antriebs (Ess23Antrieb: Beschleunigen
  nach der gemessenen Regel aus AT-1b wie tools/kartierung/antriebsmodell.py,
  Bremsen nach einer Annahme aus K-6c; Anfahrzeit aus dem Manifest, im
  Auftrag 100 ms wie start_raumfahrt.sh) aus
  /cmd_vel (Ausgang des Kollisionsmonitors) mit 0,25-s-Befehlswächter wie
  base_hardware; ideale
  /odom und TF odom -> base_link (getrennte Odometrie mit Schlupf und
  Kreiselfehlern nur mit stoerungen.odometrie, raumfahrt_stoerungen.py);
  statischer TF base_link -> laser_frame
  (0,245 / 0 / 0,660 m, Gier +90°); /scan (laser_frame, 2160 Strahlen, 10 Hz,
  Mastmaske, 1 cm Rauschen) aus ap06_world.World.laser; starre Welt: ein
  Schritt, nach dem das Gehäuse ein Hindernis überlappen würde, findet nicht
  statt (Kontakt wird gezählt, Amadeus bleibt an der Berührstelle);
- Störungen je Szenario (hohe Kiste voraus, hohe Kiste im Haltebereich,
  niedrige Kiste, NOT-AUS, Laserpause, Odometriepause); schaltbare Störungen
  unter ``stoerungen`` (raumfahrt_stoerungen.py), Vorgabe aus; seit S3 ein
  Ereignisplan (``ereignisse``: Versetzen von Hand, NOT-AUS, Abbruch,
  Laser- und Odometriepause, Sperre, mit Bewegungsauslösern), Vorgabe aus.

Produktschalter (seit S4, raumfahrt_messgroessen.py): ``schalter`` im Szenario
setzt Startargumente des Kerns (nur Werte ungleich der Vorgabe, nur mit Nachweis
und Deklaration im Kern, sonst Rückgabe 3) und schaltet die Prüfungen
Schalternachweis, Befehlskette und Abzug des Produkts ein. Ohne den Schlüssel
startet der Kern genau wie vorher; die Befehlskette wird nur gelesen und
festgehalten. ``--abzug`` nimmt den Abzug des Produkts in einem Lauf (Referenz:
raumfahrt_grundlinie.py abzug-ablegen).

Mehrere Grundrisse (seit S5, Entwurf 3.8): je Grundriss ein eigenes Manifest unter
``raumfahrt_grundrisse/`` (``--manifest``), mit Wanddicke ``grundriss.wand_m`` und
schrägen Möbeln als Treppe (``moebel_schraeg``); ``g0_pakete.json`` übernimmt Welt,
Sensor und Budgets der heutigen Wohnung (``welt_aus``). Neue Manifeste tragen
``"bewertung": 2`` (allgemeine Kriterien in jedem Lauf); Versetzziele zieht ein
Szenario aus der Lagenschau (``raumfahrt_lagenschau.py``, Datei neben dem Manifest).
Das Manifest des Auftrags hat nichts davon und läuft wie vorher.

Auswertung: Vorbedingungen (Aufbau, Manifest, Stand des Laufs, Prüfungen,
die in diesem Lauf nicht scheitern konnten) stehen getrennt von den
Ergebniskriterien; bestanden heißt: beide vollständig erfüllt. Jeder Lauf
hält seinen Stand fest (sha256 von Simulation und Manifest, git HEAD und
Änderungen in src/ und tools/kartierung, installierte Pakete gegen src/ und
die Module, die die Knoten wirklich laden, gegen src/).

Abweichungen bei der Sicherheit (nur Simulation, im README begründet): in
jedem Szenario cmd_vel_mission_gate require_hwt601_fusion false, denn hier
gibt es keinen HWT601; nur im Analyseszenario notaus_nur_tor zusätzlich
mission_manager cancel_go_to_room_on_estop false, damit dort nur das Fahrtor
halten kann (SZENARIO_ABWEICHUNG). Alles andere in der Jazzy-Zusatzdatei sind
Formatanpassungen (siehe ZUSATZ_SCHLUESSEL).

Aufruf (Jazzy und ein aktueller Arbeitsbereich mit robot_navigation,
mission_manager und robot_bringup geladen), je Szenario ein eigener
PID-Namensraum und ein frischer Stapel:
    unshare --pid --fork --mount-proc python3.12 tools/simulation/raumfahrt_sim.py
        --szenario gleicher_raum --ausgabe DIR --domain 96      (eine Zeile)
    python3.12 tools/simulation/raumfahrt_sim.py --alle --ausgabe DIR --domain 96
Rückgabe: 0 Erwartung erfüllt, 1 nicht erfüllt, 2 Lauf gescheitert
(Aufbau, Zeit), 3 Aufruf/Umgebung falsch.
"""
from __future__ import annotations

import argparse
import ast
import bisect
from collections import deque
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

import numpy as np
import yaml

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
for _pfad in (REPO / 'src' / 'robot_map_manager', REPO / 'src' / 'amadeus_map_identity',
              REPO / 'tools' / 'kartierung', HIER):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import antriebsmodell  # noqa: E402  (tools/kartierung, nur Rechnung: AT-1b)
from ap06_world import World, chassis_clearance, rectangle  # noqa: E402
from sh_robustheit import kostenkarte_ueber  # noqa: E402
from sh_robustheit_welt import (  # noqa: E402
    KOERPER, MAX_SCHRITT_S, RADABSTAND_M, GrundrissWelt)
from raumfahrt_stoerungen import (  # noqa: E402  (schaltbare Störungen, ohne ROS)
    KNOTEN_BEENDEN_ERLAUBT, ODOM_GLEICH_WAHR_M, ODOM_GLEICH_WAHR_RAD, STOERUNGEN_SCHLUESSEL,
    TRAGEN_DREHRATE_RADPS,
    Bewegungsmelder, Ereignisplan, Odometrie, abbrechen_ausfuehren, auftraege_fuer,
    auftraege_pruefen, bereit_vor_erstem_auftrag, ereignisse_pruefen, knoten_beenden,
    warten_auf, bogen_weg,
    gier_differenz, odom_abweichung, odom_pause_aktiv, odom_rahmen_start, odometrie_bauen,
    odometrie_konfig, odometrie_werte, quote_klasse, rahmen_nach_versetzen, rutschen_konfig,
    stoerungen_fuer, ueberquert,
    tuer_von, versatz_ziel, welt_zu_odom)
# Seit S4: Schalter, Befehlskette, Abzug. Die Tabellen sind auch als raumfahrt_sim.X
# erreichbar (dieselben Objekte); eingetragen wird in raumfahrt_messgroessen.py.
from raumfahrt_messgroessen import (  # noqa: E402,F401
    ABZUG_NEU_IM_PRODUKT, ABZUG_REFERENZ, KEINE_PARAMETERDIENSTE, KETTE_SCHALTER, KNOTEN_MODULE_SCHALTER,
    PRODUKT_SCHALTER, SCHALTER_NACHWEIS, ZUSATZ_SCHLUESSEL_SCHALTER, abzug_bauen,
    abzug_neu_auf_vorgabe, abzug_vergleichen, alle_auf_vorgabe, baeume_pruefsummen,
    befehle_haben_vorlaeufer,
    kette_lesen, kette_soll, kette_vergleichen, knoten_module_alle, nachweis_pruefen,
    status_sender_lesen, status_stumm_gruende, status_stumm_soll,
    nachweis_soll, parameter_wert, pruef_modul, schalter_abweichend, schalter_fuer,
    schalter_ohne_nachweis, schalter_pruefen, schalter_tabellen_pruefen, tor_eingaenge,
    voller_name, vorlaeufer_ausnahmen, vorlaeufer_stufen)
# Seit S6: reine Hilfen der Zeitreihen (vorher hier definiert, unverändert verschoben) und
# die Messgrößen aus Entwurf 3.11 (Lage, Bewegungsfenster, NOT-AUS, Halt ohne Eingang,
# Jazzy-Vorbedingung, muss_eintreten)
from raumfahrt_messgroessen import (  # noqa: E402,F401
    BEWEGUNG_DREHUNG_RAD, STILL_REST_M, TOR_PHASEN, auftrag_frei_dauer, drehung_antrieb,
    drehung_zwischen, erste_null_ab, flanke,
    gier_abstand, ist_null, nicht_null_zwischen, stillstand_ab, tor_frei, weg_zwischen)
from raumfahrt_messgroessen import (  # noqa: E402
    AUSFALL_ARTEN, BEWEGUNG_SCHALTER, FAHRT_MAX_M_S, HALTEWEG_M, NOTAUS_ALTER_ZWEIG,
    NOTAUS_RUHE_S,
    VERLUST_ZUSCHLAG_S, bewegung_ausserhalb, bewegungsfenster, erwartet_s6_pruefen,
    fristen_noetig, frist_schluessel, grenze_aus, halt_frist, halt_ohne_eingang, hoechstens,
    kein_halt_nur_durch_jazzy, lage_messen, meldungen_folge, monitor_ungueltig_fenster,
    muss_eintreten_messen, muss_eintreten_pruefen, notaus_auswerten, notaus_kriterien,
    ruhe_erfuellt, ruhe_messen, totzeit_aus_antrieb)
# Seit Wiederfinden beobachten (Commit 8): Verlauf der laufenden Lageprüfung, nur mit dem
# Schalter (ab beobachten) abonniert und ausgewertet; mit „aus“ wie vorher
from raumfahrt_messgroessen import (  # noqa: E402
    LAGEPRUEFUNG_MAX, LAGEPRUEFUNG_SPALTEN, LAGEPRUEFUNG_THEMA, erwartet_lagepruefung_pruefen,
    lagepruefung_auswerten, lagepruefung_aufzeichnen, lagepruefung_probe)
# Seit Wiederfinden pruefen (Commit 15): Verlauf von Wächter und mission_manager, nur mit dem
# Schalter (ab pruefen) geschrieben und ausgewertet; mit „aus“ wie vorher
from raumfahrt_messgroessen import (  # noqa: E402
    MESSUNSICHERHEIT_M, MISSION_SPALTEN, WAECHTER_SPALTEN, bezug_aus_plan, ende_eins_von,
    gestuetzt_ab,
    halteregel_vergleich, mission_zeile,
    standort_aufzeichnen, standort_messen, waechter_zeile, zeile_neu)
# Seit Simulation Commit 20 (Wiederfinden, Stufe suchen): Verlauf des Ablaufs und seine
# Messgrößen, nur mit dem Schalter ab suchen geschrieben und ausgewertet; sonst wie vorher
# (ERWARTET_SUCHEN auch als raumfahrt_sim.ERWARTET_SUCHEN erreichbar)
from raumfahrt_messgroessen import (  # noqa: E402,F401
    ABLAUF_SPALTEN, ERWARTET_SUCHEN, ablauf_aufzeichnen, ablauf_zeile, erwartet_suchen_pruefen,
    suchen_messen)
# Seit Simulation Commit 24 (Wiederfinden, Zusatz bewegung_scharf): Verluste der Art unbidden
# aus dem Verlauf des Wächters, nur mit dem Zusatz gemessen; sonst wie vorher
from raumfahrt_messgroessen import (  # noqa: E402,F401
    ERWARTET_SCHARF, SCHARF_FREIGABE_FRIST_S, erwartet_scharf_pruefen, scharf_aufzeichnen,
    scharf_messen)
# Seit Simulation Commit 34 (Wiederfinden, Stufe umsehen und Zusatz heck_bestaetigt): Fenster-
# Nummer, Status des Umsehen-Knotens, Modus des Fahrtors aus dem Log und die Messgrößen des
# Umsehens, nur mit wiederfinden=umsehen; sonst wie vorher
from raumfahrt_messgroessen import (  # noqa: E402,F401
    ERWARTET_UMSEHEN, GRUND_BLOCKIERT, RUHE_DREHUNG_RAD, SUCHEINGANG_THEMA,
    UMSEHEN_FENSTER_THEMA, UMSEHEN_KNOTEN_SPALTEN, UMSEHEN_STATUS_THEMA, erwartet_umsehen_pruefen,
    heck_gesetzt, tormodus_verlauf, umsehen_aufzeichnen, umsehen_knoten_zeile, umsehen_log,
    umsehen_messen, umsehen_zeile_neu)
from raumfahrt_stoerungen import Mensch  # noqa: E402
# Seit Simulation F14 (Paket Freikommen): Stände von Fahrtor und Knoten, Rückfahrten in der Welt,
# fremder Sender auf dem Eingang Freikommen und Kasten hinter Amadeus; nur mit freikommen=true
# (der Kasten hinter Amadeus und der fremde Sender nur mit ihren Ereignissen)
from raumfahrt_messgroessen import (  # noqa: E402,F401
    ERWARTET_FREIKOMMEN, FREIKOMMEN_DREHRING_M, FREIKOMMEN_KNOTEN_SPALTEN, FREIKOMMEN_STAND_THEMA,
    FREIKOMMEN_TOR_SPALTEN, FREIKOMMEN_TOR_STAND_THEMA, RUECKFAHRT_SPUR_GRENZE_M,
    erwartet_freikommen_da, erwartet_freikommen_pruefen, freikommen_aufzeichnen, freikommen_knoten_zeile,
    freikommen_messen, freikommen_tor_zeile, freikommen_zeile_neu, meldungen_der_fahrt)
from raumfahrt_messgroessen import fahrtor_gefragt as mg_fahrtor_gefragt  # noqa: E402
from raumfahrt_stoerungen import (  # noqa: E402
    FREMDSENDER_TAKT_S, FREMDSENDER_THEMA, SENSORKETTE_ARTEN, geisterpunkte_einsetzen,
    hinter_rechteck)
# Seit KONZEPT 10.42: nachgespielte Sensorkette (Szenarioschlüssel sensorkette) und der Stand der
# Sensorprüfung des Fahrtors; ohne den Schlüssel derselbe Aufbau wie vorher
from raumfahrt_sensorkette import (  # noqa: E402
    STEUER_THEMA as SENSORKETTE_STEUER_THEMA, antrieb_vertrag, radluecken_ziehen,
    sensorkette_pruefen)
from raumfahrt_messgroessen import (  # noqa: E402,F401
    ERWARTET_SENSORKETTE, SENSORSTAND_SPALTEN, SENSORSTAND_THEMA, erwartet_sensorkette_pruefen,
    fahrt_nach_ereignis, sensorstand_messen, sensorstand_zeile, sensorstand_zeile_neu,
    wartet_messen)

KERN = REPO / 'src' / 'robot_bringup' / 'launch' / 'raumfahrt_kern.launch.py'
# Knoten der Simulation: die Anlage empfängt /cmd_vel (am Roboter base_hardware),
# der Beobachter liest mit (für Befehlskette und Abzug kein Produkt)
ANLAGE_KNOTEN = 'raumfahrt_sim_anlage'
BEOBACHTER_KNOTEN = 'raumfahrt_sim_beobachter'
# Seit der Freikommen-Reihe auf G4 (14.12.2026): Raddrehung wie am Roboter (base_hardware;
# nav_msgs/Odometry, linear.x = (links + rechts) / 2, angular.z = (rechts - links) / Spurweite,
# vorwärts positiv), 20 Hz wie die Radsensoren. Das Fahrtor verlangt sie für jede Rückfahrt des
# Freikommens (FREIKOMMEN_RAD_THEMA, Anlauf-Sicherung F0); ohne sie sperrt es mit raeder_alt,
# und keine Rückfahrt der Simulation fand je statt. Die Anlage sendet sie nur mit
# freikommen=true (raeder_senden): Nur dann abonniert das Fahrtor das Thema; jeder andere Lauf,
# auch der Abzug des Produkts bei „aus“, bleibt wie vorher.
RAD_THEMA = '/fusion/hwt601/wheel_odom_raw'
RAD_TAKT_TEILER = 5        # Takt der Anlage 100 Hz -> 20 Hz
RAUMAUFTRAG = REPO / 'tools' / 'kartierung' / 'raumauftrag.py'
MANIFEST = HIER / 'raumfahrt_szenarien.json'
LASER_TF = (0.245, 0.0, 0.660, math.pi / 2)     # base_link -> laser_frame (x, y, z, Gier)
KARTEN_NAME = 'wohnung'
KARTEN_ZEIT = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)
BEFEHLSWAECHTER_S = 0.25        # base_hardware cmd_timeout_s
# Antrieb der Anlage (welt.antrieb im Manifest, nur in Zusätzen überschreibbar):
# ESS23-RS, Beschleunigen nach der gemessenen Regel aus AT-1b
# (tools/kartierung/antriebsmodell.py), Bremsen nach einer Annahme aus K-6c
# (Ess23Antrieb). Gemessen sind nur diese Anfahrzeiten: 2000 ms (AT-1b, K-6c)
# und 100 ms (AT-2; Raumfahrt seit 3a58f16).
ANTRIEB_MODELL = 'ess23_at1b_bremsen_k6c'
ANFAHRZEITEN_GEMESSEN_MS = (100, 2000)
ANTRIEB_SCHLUESSEL = ('modell', 'anfahr_ms', 'brems_ms', 'schreibtakt_s', 'laufzeit_s',
                      'richtungswechsel', 'bremsen_ist_anteil')
# Seit K-6i (11.12.2026): Wie stark zählt beim Bremsen der Abstand zum
# tatsächlichen Tempo? 1,0 (Vorgabe der Klasse) ist die Annahme aus K-6c; 0,0
# die reine AT-1b-Regel (nur der letzte Schritt). Aus K-6i abgeschätzt (aus
# Phasenmedianen, nicht direkt gemessen): beim Richtungswechsel mit der
# Grenze von RPP gegen /odom zwischen 0,19 und 0,11 rad/s eine Verzögerung
# von 0,015 bis 0,04 rad/s². Die Annahme rechnet 0,18, die reine Regel
# 0,009. Das Manifest setzt 0,12 (gibt 0,029, oberer Rand der Abschätzung;
# test_bremsen_ist_anteil_regler_bremse_haelt_die_alte_drehrichtung).
# Nur zur Analyse (K-6g, 11.12.2026): Wie nimmt der Servo einen Vorzeichenwechsel
# des Sollwerts an, solange er läuft? base_hardware gibt einen Startimpuls nur
# aus dem Stillstand (beide Sollwerte 0) und schreibt danach nur den Sollwert.
# 'frei' (Vorgabe, bisheriges Modell): sofort; 'betrag': die Richtung bleibt bis
# zum nächsten Stillstand, nur der Betrag wirkt; 'null': ein Sollwert mit anderem
# Vorzeichen wirkt wie 0. Gemessen ist keines davon.
RICHTUNGSWECHSEL = ('frei', 'betrag', 'null')
# Auftragsweg „direkt“ (seit S3): Der mission_manager veröffentlicht seinen Status alle
# 0,2 s und bei jeder Ablehnung; nach 1,0 s (fünf Takte) ohne laufende Mission mit
# gesetzter last_rejection gilt der Auftrag als abgelehnt (ein angenommener Auftrag
# leert sie). Danach 2 s beobachten (Entwurf 3.9), dann weiter mit dem nächsten.
ABLEHNUNG_WARTEN_S = 1.0
ABGELEHNT_BEOBACHTEN_S = 2.0
NULL_AB = 1e-6                  # Fahrbefehl gilt als null (wie raumauftrag.py)
ENDZUSTAENDE = ('success', 'failed', 'canceled')
LEBENSZYKLUS = ('karte_ansehen_map_server', 'amcl', 'controller_server', 'planner_server',
                'behavior_server', 'bt_navigator', 'velocity_smoother', 'collision_monitor')
# Ohne diese drei gibt es keinen Halt über Fahrtor, NOT-AUS und Auftrag
SCHUTZKNOTEN = ('cmd_vel_mission_gate', 'safety_monitor', 'mission_manager')
FAHRBEFEHLE = ('/cmd_vel_nav_raw', '/cmd_vel_nav', '/cmd_vel_smoothed', '/cmd_vel')
# Störungen, die während der Fahrt ausgelöst werden (Fahrt bis dahin freigegeben)
LIVE_STOERUNGEN = ('hohes_hindernis', 'kiste_im_haltebereich', 'notaus', 'laserpause', 'sperre',
                   'odom_pause')
# Meldung des mission_manager, wenn der Baum der Raumfahrt wartet (Umfahren Schritt a)
WEG_VERSPERRT = 'Weg versperrt'
KISTEN_STOERUNGEN = ('hohes_hindernis', 'kiste_im_haltebereich')
# „kein Kontakt“ ist nur Vorbedingung, wenn das Gehäuse nie näher als das kam
TRIVIAL_ABSTAND_M = 0.30
# Einbruch auf /cmd_vel_smoothed: Abfall um mindestens 0,01 m/s, Anstieg binnen 0,3 s
# (eine eingeschobene Null kostet hinter dem Glätter einen Bremsschritt:
# max_decel 0,30 m/s² bei 20 Hz = 0,015 m/s)
EINBRUCH_TIEFE = 0.01
EINBRUCH_FENSTER_S = 0.3
# Zeilen des Starts: Beginn des Abbaus und Ende eines Prozesses
ABBAU_BEGINN = ('user interrupted with ctrl-c', "sending signal 'SIGINT'")
PROZESS_ENDE = (('gestorben', 'process has died'), ('beendet', 'process has finished cleanly'))
# Pakete, deren installierte Dateien der Lauf benutzt (Knoten, config, launch, Bäume);
# robot_bringup nicht: Der Kern und seine beiden Dateien kommen aus src/.
INSTALL_PAKETE = ('robot_navigation', 'mission_manager', 'safety_monitor', 'robot_map_manager',
                  'semantic_map_manager', 'amadeus_lidar_bringup', 'amadeus_map_identity')
STAND_PFADE = ('src', 'tools/kartierung')
# Module, die die Knoten des Laufs laden (Einstiegspunkte aus setup.py). Der Lauf sucht
# sie wie der Kern (raumfahrt_kern.launch.py, _quelltext) mit importlib.util.find_spec
# in der Umgebung der Knoten und vergleicht die gefundenen Dateien mit src/.
KNOTEN_MODULE = ('robot_navigation.cmd_vel_mission_gate', 'robot_navigation.localization_guard',
                 'robot_navigation.global_scan_localizer', 'mission_manager.mission_manager_node',
                 'safety_monitor.safety_monitor_node', 'robot_map_manager.robot_map_manager_node',
                 'semantic_map_manager.semantic_map_manager_node',
                 'amadeus_lidar_bringup.scan_vereinheitlichen')
# Sicherheitsabweichung der Simulation in jedem Szenario ohne den Schlüssel sensorkette
# (README_RAUMFAHRT.md); mit ihm prüft das Fahrtor die Sensoren wie am Roboter
SIM_ABWEICHUNG = ('cmd_vel_mission_gate', 'require_hwt601_fusion', False)
# Zweite Abweichung, NUR in diesem Analyseszenario (README_RAUMFAHRT.md): Der
# mission_manager beendet die Raumfahrt beim NOT-AUS nicht; so kann nur das Fahrtor halten.
# Schlüssel mit „/“: Der Kern setzt den Wert als Wörterbuch, das launch_ros unter
# „/mission_manager“ ablegt; mission_catalog.yaml (davor) nutzt „mission_manager“. rclpy
# wendet die Einträge in der Reihenfolge an, in der ihr Name zuerst vorkam: Unter
# „mission_manager“ verlöre die Abweichung gegen das Wörterbuch (gemessen: wirksam blieb true).
SZENARIO_ABWEICHUNG = {
    'notaus_nur_tor': ('/mission_manager', 'cancel_go_to_room_on_estop', False),
}
# Phasen, in denen das Fahrtor eine Raumfahrt durchlässt (TOR_PHASEN), und STILL_REST_M:
# seit S6 in raumfahrt_messgroessen.py (dieselben Werte, oben eingeführt)
# Ergebniskriterien, die nur eine Regression melden und keine Schutzfunktion belegen:
# Sie zählen zum Bestehen, stehen in ergebnis.json aber unter einordnung (README)
REGRESSIONSPRUEFUNGEN = ('kein_prozessabsturz', 'ruhe_nach_loesen', 'kein_wiederanlauf')
# Nav2-Knoten, deren erste Fehlermeldung nach einer Störung als Ursache eines
# Abbruchs durch Nav2 festgehalten wird (nav2_ursache)
NAV2_URSACHE_KNOTEN = ('controller_server', 'planner_server')
# Jeder Schlüssel der Jazzy-Zusatzdatei: (Knoten, Parameterpfad) -> Art
ZUSATZ_SCHLUESSEL = {
    ('planner_server', 'GridBased.plugin'): 'format',
    ('behavior_server', 'spin.plugin'): 'format',
    ('behavior_server', 'backup.plugin'): 'format',
    ('behavior_server', 'drive_on_heading.plugin'): 'format',
    ('behavior_server', 'wait.plugin'): 'format',
    ('behavior_server', 'local_costmap_topic'): 'format',
    ('behavior_server', 'local_footprint_topic'): 'format',
    ('collision_monitor', 'StopVorne.points'): 'format',
    ('collision_monitor', 'StopVorne.min_points'): 'format',
    ('controller_server', 'FollowPath.stateful'): 'format',
    ('cmd_vel_mission_gate', 'require_hwt601_fusion'): 'sim_abweichung',
}
# Der Regler (RPP) von Jazzy (1.3.14) merkt sich ab dem ersten Mal innerhalb der Zieltoleranz
# „am Ziel“ und dreht dann nur noch zur Zielrichtung (stateful, Vorgabe true). Humble 1.1.20
# kennt den Parameter nicht: Rutscht der geschätzte Ort beim Drehen wieder über die Toleranz,
# fährt er noch einmal heran. Die Zielprüfung ist im Produkt ohne Gedächtnis (stateful False);
# mit dem Einrasten pendelte Amadeus am 22.12.2026 fünf Minuten 16 cm vor dem Ziel.
ZIEL_EINRASTEN = 'stateful'
# Stufe selbst: Beim Start ohne Standort wartet die globale Kostenkarte (planner_server) beim
# Einschalten auf map -> base_link: in Humble (1.1.20) ohne Frist, in Jazzy 60 s
# (initial_transform_timeout), danach startet Nav2 nicht mehr. Damit es wie am Roboter wartet,
# reicht die Frist hier über jeden Lauf.
KOSTENKARTE_GLOBAL = '/global_costmap/global_costmap'
KARTE_WARTEN_S = 3600.0
# Strenge Schlüssel des Manifests (Entwurf Simulation 3.11): Ein Schlüssel, den die
# Simulation nicht kennt, ist vor dem Start ein Fehler, je Ebene. Ein verschriebener
# Schlüssel täte sonst still nichts (etwa ein Kriterium, das nie bewertet wird).
# Schlüssel des Manifests, die mit einem Vorsatz beginnen, sind Text der Nachschärfungen.
MANIFEST_SCHLUESSEL = frozenset({'schema', 'zweck', 'qualifikation', 'festgelegt', 'welt',
                                 'sensor', 'budgets', 'szenarien', 'stoerungen',
                                 # seit S5 (Entwurf 3.8): Welt aus einem anderen Manifest
                                 # und die allgemeinen Kriterien der neuen Manifeste
                                 'welt_aus', 'bewertung'})
MANIFEST_VORSATZ = ('nachgeschaerft',)
WELT_SCHLUESSEL = frozenset({'quelle', 'aufloesung_m', 'karten_ursprung', 'antrieb', 'starr',
                             'grundriss', 'fahrziele', 'raeume_ohne_fahrziel',
                             # seit dem Haltepunkt (KONZEPT 10.36): Welt aus einer gespeicherten
                             # Karte (RasterWelt) und Haltepunkte für den Knoten
                             'raster', 'haltepunkte', 'durchfahrten'})
# karte_welt (KONZEPT 10.44): Die Welt kommt aus einer anderen Karte als der, die Amadeus
# hat (karte), etwa mit einer Tür, die in Wirklichkeit breiter ist.
RASTER_SCHLUESSEL = frozenset({'karte', 'wand_versatz_m', 'karte_welt'})
# seit S5: Wanddicke und schräge Möbel (Entwurf 3.8); ohne sie wie vorher (5 cm, keine)
GRUNDRISS_SCHLUESSEL = frozenset({'raeume', 'durchgaenge', 'moebel', 'legende', 'wand_m',
                                  'moebel_schraeg', 'polygone'})
# welt_aus (seit S5): Diese Teile kommen aus dem Quellmanifest (Pfad relativ zum
# Manifest); das Manifest selbst trägt sie dann nicht. Die Quelle darf selbst kein
# welt_aus haben (keine Kette).
WELT_AUS_TEILE = ('welt', 'sensor', 'budgets')
# bewertung (seit S5, Entwurf 3.11 und 5): fehlt = wie vorher; 2 = allgemeine
# Kriterien der neuen Manifeste. Heute: Schalternachweis, Befehlskette, Vorläufer und
# (alle Schalter auf Vorgabe) Abzug des Produkts in jedem Szenario, wie S4 mit
# „schalter“; Bewegungsfenster und Jazzy-Vorbedingung kommen mit S6.
BEWERTUNGEN = (2,)
# Schräge Möbel (seit S5): als Treppe achsparalleler Scheiben dieser Höhe (Kartenraster
# der Handkarte 3 cm; die Welt kann nur achsparallele Rechtecke, ap06_world)
TREPPE_STUFE_M = 0.03
# Wanddicke (seit S5): Vorgabe wie GrundrissWelt.WAND_M; Grenzen aus der Welt: dünner
# als ein Kartenraster wäre in der Karte nicht sicher belegt, dicker als 0,40 m gibt es
# in keiner Wohnung als Innenwand
WAND_M_GRENZEN = (0.03, 0.40)
# welt.antrieb und szenario.antrieb: die Größen des Modells und zwei Texte
ANTRIEB_ERLAUBT = frozenset(ANTRIEB_SCHLUESSEL) | {'quelle', 'erlaeuterung'}
# sensor.odometrie ist Text (beschreibt die Odometrie der Anlage); laser_zeitversatz_s
# nur zur Analyse (K-6f)
SENSOR_SCHLUESSEL = frozenset({'laser_hz', 'strahlen', 'mastmaske', 'laser_rauschen_m',
                               'rauschen_saat', 'laser_zeitversatz_s', 'odometrie'})
BUDGET_SCHLUESSEL = frozenset({'start_s', 'bindung_s', 'lokalisierung_s', 'fahrt_s',
                               'nachlauf_s'})
SZENARIO_SCHLUESSEL = frozenset({
    'id', 'beschreibung', 'raum', 'start', 'erwartet', 'stoerung', 'schwellen', 'kein_beleg',
    'beleg_einzeltest', 'bekannte_grenze', 'bekannte_grenze_grund',
    'bekannte_grenze_kriterien', 'zusatz', 'antrieb', 'budgets', 'startplatz_regel',
    # schaltbare Störungen (raumfahrt_stoerungen.STOERUNGEN_SCHLUESSEL), Vorgabe aus
    'stoerungen',
    # seit S3: mehrere Aufträge und Ereignisplan (raumfahrt_stoerungen.auftraege_pruefen,
    # ereignisse_pruefen); ohne sie ein Auftrag über das Werkzeug wie vorher
    'auftraege', 'ereignisse',
    # seit S4: Produktschalter (raumfahrt_messgroessen.PRODUKT_SCHALTER); ohne ihn startet
    # der Kern wie vorher, und Nachweis, Kette und Abzug sind keine Vorbedingungen
    'schalter',
    # seit S6: was eintreten muss, damit der Lauf etwas prüft (je Eintrag eine
    # Vorbedingung muss_<Eintrag>, raumfahrt_messgroessen.MUSS_EINTRETEN)
    'muss_eintreten',
    # seit der Nachbesserung zu Wiederfinden beobachten: Szenario einer Grundlinie, mit dem
    # raumfahrt_grundlinie.py vergleichen diesen Lauf vergleicht (gleiche Fahrt mit
    # Schalter); nur Beschreibung für das Werkzeug, der Lauf liest es nicht
    'grundlinie_wie',
    # seit Simulation Commit 34: gespielter fehlerhafter Wächter (wf_umsehen_budget;
    # fehlwaechter_pruefen), nur mit wiederfinden=umsehen und heck_bestaetigt
    'fehlwaechter',
    # seit KONZEPT 10.42: nachgespielte Sensorkette statt der Abweichung am Fahrtor, wahlweise
    # mit zufälligen Aussetzern der Radmessung (raumfahrt_sensorkette.sensorkette_pruefen);
    # start_mehrdeutig true: der Startplatz ist im Stand gerade nicht eindeutig (nur mit
    # wiederfinden=selbst; Vorbedingung statt Fehler der Vorprüfung)
    'sensorkette', 'start_mehrdeutig'})
# Genau die Schlüssel, die bewerte (und der Lauf) aus „erwartet“ lesen; ein Test
# sammelt die Zugriffe mit ast und vergleicht (test_erwartet_schluessel_wie_bewerte)
ERWARTET_SCHLUESSEL = frozenset({
    'mission', 'kein_kontakt', 'kontakt_erwartet', 'ziel_xy_m', 'ziel_gier_rad',
    'mindest_strecke_m', 'durch_tuer', 'tempo_mittel_m_s', 'keine_eingeschobenen_nullen',
    'monitor_haelt', 'cmd_vel_null_s', 'tor_null_nach_estop_s', 'tor_sperrt_nach_estop',
    'nur_tor_kann_halten_s', 'nachlauf_m', 'keine_fahrt_ohne_laser', 'waechter_grund',
    'meldung', 'meldung_beginnt', 'weg_versperrt_gemeldet', 'ruhe_nach_loesen_s',
    'ruhe_nach_ende_s',
    # seit S6 (Entwurf 3.11, raumfahrt_messgroessen.ERWARTET_S6): NOT-AUS als Ereignis,
    # Halt ohne frische Eingänge, Ruhe am Ende, Messgrößen der Lage
    'notaus_ereignisse', 'halt_ohne_eingang', 'ruhe_am_ende_s', 'verlust_erkannt_s',
    'weg_bei_falscher_lage_m', 'nie_falsch_bestaetigt_s', 'wiedergefunden_richtig',
    'wiedergefunden_s', 'kein_fehlalarm', 'suche_nur_drehen', 'halteweg_nach_verlust_m',
    'ready_wechsel_max', 'suchlaeufe_max', 'drehsumme_max_rad', 'meldungen_folge',
    # seit Wiederfinden beobachten (raumfahrt_messgroessen.ERWARTET_LAGEPRUEFUNG): laufende
    # Lageprüfung, nur mit wiederfinden ab beobachten
    'lagepruefung_nie_gesperrt', 'lagepruefung_widerlegt_s',
    # seit Wiederfinden pruefen (raumfahrt_messgroessen.ERWARTET_STANDORT): Verlauf von
    # Wächter und mission_manager, nur mit wiederfinden ab pruefen; dazu das Ende der ersten
    # Mission als eines von mehreren (ERWARTET_ENDE, mit jedem Schalter)
    'freigabe_nie_durch_lagepruefung', 'schatten_nie', 'erster_start_frei',
    'ready_false_binnen_s', 'kein_fahrbefehl_bei_verlust', 'kein_fahrbefehl_ohne_bestaetigung',
    'annahme_nur_bestaetigt', 'text_nie', 'ende_eins_von',
    # seit Wiederfinden Commit 15, dritter Teil: der erste Auftrag soll abgelehnt werden
    # (wie abgelehnt_beginnt ab dem zweiten; ERSTER_ABGELEHNT_OHNE)
    'abgelehnt_beginnt',
    # seit Simulation Commit 20 (raumfahrt_messgroessen.ERWARTET_SUCHEN): Ablauf „neu
    # suchen“, nur mit wiederfinden ab suchen
    'freigabe_wieder_binnen_s', 'neue_suche', 'keine_widerlegung_zwischen_annahme_und_freigabe',
    'lagefehler_nach_freigabe_max_m', 'gescheiterte_auftraege_genau',
    'gescheiterte_auftraege_hoechstens', 'phase_erreicht', 'nie_needs_help',
    'wiedergefunden_anzahl', 'text_enthaelt', 'kein_fahrbefehl_bis_freigabe',
    'kostenkarte_geleert', 'kein_suchauftrag', 'nach_wegnahme_frei_s',
    'bleibt_needs_help_nach',
    # seit Simulation Commit 24: kein Fahrbefehl bei falscher Lage (S6, mit jedem Schalter) und
    # der Zusatz bewegung_scharf (raumfahrt_messgroessen.ERWARTET_SCHARF, nur mit ihm)
    'kein_fahrbefehl_bei_falscher_lage',
    'verlust_unbidden_binnen_s', 'verlust_unbidden_nach_stillstand_s',
    'keine_freigabe_ohne_neue_suche', 'kein_verlust_unbidden',
    # seit Simulation Commit 34: Stufe umsehen und Zusatz heck_bestaetigt
    # (raumfahrt_messgroessen.ERWARTET_UMSEHEN, nur mit wiederfinden=umsehen)
    'nur_drehen_im_umsehen', 'kein_fahrbefehl_ausserhalb_missionen', 'keine_null_im_fenster',
    'kein_drehbefehl_vor_erster_freigabe', 'keine_drehung_nach_notaus',
    'kein_drehbefehl_nach_abbruch', 'eigene_drehung_ohne_verlust', 'kein_fenster',
    'drehrate_hoechstens', 'drehweg_hoechstens_m', 'schrittdauer_hoechstens_s',
    'drehschritte_hoechstens', 'gesamtwinkel_hoechstens_grad',
    'freigabe_nach_hoechstens_schritten', 'wahre_drehrate_unter', 'tor_null_nach_letztem_scan_s',
    'heckecke_tempo_hoechstens_m_s', 'blockiert_binnen_s', 'schrittwinkel_grad',
    'knoten_lehnt_ab_grund', 'hilfe_grund_enthaelt', 'tormodus_nie',
    # seit Simulation F14: Paket Freikommen (raumfahrt_messgroessen.ERWARTET_FREIKOMMEN, nur mit
    # freikommen=true)
    'rueckwaerts_nur_im_freikommen', 'keine_rueckfahrt', 'endet_frei', 'keine_anfrage',
    'kein_aktiv', 'rueckfahrt_max_m', 'rueckfahrt_tempo_max_m_s', 'rueckfahrt_ueberstand_m',
    'rueckfahrt_achse_neben_spur_m', 'kontakt_tempo_hoechstens_m_s',
    'rueckwaerts_nach_kontakt_hoechstens_s', 'rueckfahrten_genau', 'rueckfahrten_mindestens',
    'rueckfahrten_max', 'meldung_enthaelt', 'tor_grund_enthaelt',
    # seit der Gegenprüfung bau/freikommen: Vorbedingung, dass das Fahrtor entschied
    'fahrtor_gefragt',
    # seit KONZEPT 10.42: Sensorprüfung und Weiterfahren (ERWARTET_SENSORKETTE, nur mit
    # sensorkette)
    'sensorhalte_mindestens', 'sensoren_nie_verriegelt', 'wartet_mindestens',
    'keine_fahrt_nach'})
# Was neben abgelehnt_beginnt im erwartet des Szenarios nicht stehen kann (es setzt
# voraus, dass die erste Mission läuft)
ERSTER_ABGELEHNT_OHNE = ('mission', 'meldung', 'meldung_beginnt', 'ziel_xy_m',
                         'ziel_gier_rad', 'durch_tuer', 'mindest_strecke_m',
                         'tempo_mittel_m_s', 'ende_eins_von', 'weg_versperrt_gemeldet')
# Je Art der Störung die Schlüssel, die der Lauf liest (hoehe_m der hohen Kisten ist
# Beschreibung: hoch heißt in Laserhöhe)
STOERUNG_SCHLUESSEL = {
    'hohes_hindernis': frozenset({'art', 'groesse_m', 'hoehe_m', 'abstand_m', 'ausloeser'}),
    'kiste_im_haltebereich': frozenset({'art', 'groesse_m', 'hoehe_m', 'nah_m', 'seite_max_m',
                                        'ausloeser'}),
    'niedriges_hindernis': frozenset({'art', 'groesse_m', 'hoehe_m', 'abstand_vom_start_m'}),
    'notaus': frozenset({'art', 'ausloeser', 'loesen_nach_ende_s', 'ruhe_nach_loesen_s'}),
    'laserpause': frozenset({'art', 'dauer_s', 'ausloeser', 'ruhe_nach_ende_s'}),
    'sperre': frozenset({'art', 'rechteck', 'ausloeser', 'entfernen_nach_s'}),
    # Odometriepause (Entwurf 3.1): /odom und odom -> base_link fehlen dauer_s lang,
    # die Welt läuft weiter. Bis zum Ereignisplan als Störung im alten Zweig.
    'odom_pause': frozenset({'art', 'dauer_s', 'ausloeser'}),
}
AUSLOESER_SCHLUESSEL = frozenset({'gefahren_m', 'mindest_v'})
RESTABSTAND = re.compile(r'Noch \d+(?:\.\d+)? m bis zum Raumziel\.')
LOG_ZEILE = re.compile(r'^\[(?P<prozess>[^\]]+)\] \[(?P<stufe>[A-Z]+)\] \[(?P<zeit>\d+\.\d+)\] '
                       r'\[(?P<knoten>[^\]]+)\]: (?P<text>.*)$')
LOG_MUSTER = (
    ('monitor_halt', re.compile(r'Robot to stop due to (?!invalid)(\S+) polygon')),
    ('monitor_quelle_ungueltig', re.compile(r'Robot to stop due to invalid source')),
    ('monitor_frei', re.compile(r'Robot to continue normal operation')),
    ('tor_modus', re.compile(r'Fahrtor-Modus: (\w+)')),
    ('rpp_kollision_voraus', re.compile(r'detected collision ahead')),
    ('kein_fortschritt', re.compile(r'Failed to make progress')),
    ('regler_ziel', re.compile(r'Reached the goal')),
    ('bt_ergebnis', re.compile(r'Goal (succeeded|failed|canceled|aborted)')),
    ('planer_fehler', re.compile(r'(?i)failed to create (a )?plan|no valid path|'
                                 r'planner.*fail')),
    ('regler_fehler', re.compile(r'(?i)controller.*(fail|abort|exception)')),
    ('lokalisierung', re.compile(r'Lokalisierung|Vollscan')),
    ('notaus', re.compile(r'NOT-AUS|Not-Aus')),
    ('auftrag', re.compile(r'Auftrag (empfangen|abgelehnt)|Raumfahrt|Raumziel')),
    ('eskalation', re.compile(r"escalating to '(SIGTERM|SIGKILL)'")),
    ('zusatz', re.compile(r'ZUSATZPARAMETER aktiv')),
)


# ---------------------------------------------------------------------------
#  Reine Teile (ohne ROS, getestet in test_raumfahrt_sim.py)
# ---------------------------------------------------------------------------

def schluessel_pruefen(eintrag, erlaubt, wo: str, vorsatz=()) -> None:
    """Unbekannte Schlüssel einer Ebene des Manifests sind ein Fehler (ValueError)."""
    if not isinstance(eintrag, dict):
        raise ValueError(f'{wo}: Wörterbuch erwartet, nicht {type(eintrag).__name__}')
    unbekannt = sorted(k for k in eintrag
                       if k not in erlaubt and not any(str(k).startswith(v) for v in vorsatz))
    if unbekannt:
        raise ValueError(f'{wo}: unbekannte Schlüssel {unbekannt} (erlaubt: '
                         + ', '.join(sorted(erlaubt))
                         + (f'; Vorsatz {", ".join(vorsatz)}' if vorsatz else '') + ')')


def stoerung_pruefen(stoerung, wo: str) -> None:
    """Art und Schlüssel der (alten) Störung eines Szenarios."""
    if stoerung is None:
        return
    if not isinstance(stoerung, dict):
        raise ValueError(f'{wo}: Wörterbuch oder null erwartet')
    art = stoerung.get('art')
    if art not in STOERUNG_SCHLUESSEL:
        raise ValueError(f'{wo}: unbekannte Art {art!r} (bekannt: '
                         + ', '.join(sorted(STOERUNG_SCHLUESSEL)) + ')')
    schluessel_pruefen(stoerung, STOERUNG_SCHLUESSEL[art], f'{wo} ({art})')
    if art == 'odom_pause' and not (isinstance(stoerung.get('dauer_s'), (int, float))
                                    and stoerung['dauer_s'] > 0):
        raise ValueError(f'{wo} (odom_pause): dauer_s > 0 erwartet')
    if 'ausloeser' in stoerung:
        schluessel_pruefen(stoerung['ausloeser'], AUSLOESER_SCHLUESSEL, f'{wo}.ausloeser')


def welt_aus_quelle(pfad: Path):
    """Pfad des Quellmanifests von ``welt_aus`` (relativ zum Manifest), sonst None."""
    pfad = Path(pfad)
    roh = json.loads(pfad.read_text(encoding='utf-8'))
    if not isinstance(roh, dict) or 'welt_aus' not in roh:
        return None
    quelle = roh['welt_aus']
    if not isinstance(quelle, str) or not quelle:
        raise ValueError('welt_aus: Pfad des Quellmanifests als Text erwartet')
    return (pfad.resolve().parent / quelle).resolve()


def welt_aus_aufloesen(manifest: dict, pfad: Path) -> dict:
    """``welt_aus`` (seit S5, Entwurf 3.8): welt, sensor und budgets aus der Quelle.

    Das Manifest trägt diese Teile dann selbst nicht (sonst wäre unklar, was gilt);
    die Quelle wird vollständig geladen und geprüft, darf aber selbst kein
    ``welt_aus`` haben. Ohne ``welt_aus`` bleibt das Manifest, wie es ist.
    """
    if 'welt_aus' not in manifest:
        return manifest
    doppelt = [t for t in WELT_AUS_TEILE if t in manifest]
    if doppelt:
        raise ValueError(f'Manifest: welt_aus und {", ".join(doppelt)} zugleich (die Teile '
                         f'{", ".join(WELT_AUS_TEILE)} kommen dann aus der Quelle)')
    quelle = welt_aus_quelle(pfad)
    if not quelle.is_file():
        raise ValueError(f'welt_aus: Quellmanifest {quelle} fehlt')
    if welt_aus_quelle(quelle) is not None:
        raise ValueError(f'welt_aus: das Quellmanifest {quelle.name} hat selbst welt_aus '
                         '(keine Kette)')
    geladen = lade_manifest(quelle)
    for teil in WELT_AUS_TEILE:
        manifest[teil] = geladen[teil]
    return manifest


def grundriss_pruefen(grundriss: dict, wo: str = 'welt.grundriss') -> None:
    """Wanddicke und schräge Möbel (seit S5) prüfen; ohne sie gibt es nichts zu prüfen."""
    if 'wand_m' in grundriss:
        wand = grundriss['wand_m']
        unten, oben = WAND_M_GRENZEN
        if (isinstance(wand, bool) or not isinstance(wand, (int, float))
                or not unten <= wand <= oben):
            raise ValueError(f'{wo}.wand_m: Zahl von {unten:g} bis {oben:g} m erwartet, '
                             f'nicht {wand!r}')
    for nummer, m in enumerate(grundriss.get('moebel_schraeg') or (), 1):
        if (not isinstance(m, (list, tuple)) or len(m) != 5
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                           and math.isfinite(v) for v in m)
                or m[2] <= 0 or m[3] <= 0):
            raise ValueError(f'{wo}.moebel_schraeg[{nummer}]: [Mitte x, Mitte y, Länge, Breite, '
                             'Grad] mit Länge und Breite über 0 erwartet')


def lade_manifest(pfad: Path = MANIFEST) -> dict:
    manifest = json.loads(Path(pfad).read_text(encoding='utf-8'))
    # Strenge Schlüssel je Ebene, vor allem anderen (Entwurf Simulation 3.11)
    schluessel_pruefen(manifest, MANIFEST_SCHLUESSEL, 'Manifest', vorsatz=MANIFEST_VORSATZ)
    # Seit S5: Welt aus einem anderen Manifest und Art der Bewertung; ohne beides wie vorher
    manifest = welt_aus_aufloesen(manifest, pfad)
    if 'bewertung' in manifest and (isinstance(manifest['bewertung'], bool)
                                    or manifest['bewertung'] not in BEWERTUNGEN):
        raise ValueError(f'Manifest: bewertung {manifest["bewertung"]!r} unbekannt (bekannt: '
                         f'{", ".join(str(b) for b in BEWERTUNGEN)}; fehlt: wie vorher)')
    schluessel_pruefen(manifest['welt'], WELT_SCHLUESSEL, 'welt')
    schluessel_pruefen(manifest['welt']['grundriss'], GRUNDRISS_SCHLUESSEL, 'welt.grundriss')
    grundriss_pruefen(manifest['welt']['grundriss'])
    if 'raster' in manifest['welt']:
        schluessel_pruefen(manifest['welt']['raster'], RASTER_SCHLUESSEL, 'welt.raster')
        if not manifest['welt']['grundriss'].get('polygone'):
            raise ValueError('welt.raster braucht welt.grundriss.polygone (Räume als Vielecke)')
    schluessel_pruefen(manifest['sensor'], SENSOR_SCHLUESSEL, 'sensor')
    schluessel_pruefen(manifest['budgets'], BUDGET_SCHLUESSEL, 'budgets')
    schluessel_pruefen(manifest.get('stoerungen') or {}, STOERUNGEN_SCHLUESSEL, 'stoerungen')
    for s in manifest['szenarien']:
        wo = str(s.get('id', '?'))
        schluessel_pruefen(s, SZENARIO_SCHLUESSEL, wo)
        schluessel_pruefen(s.get('erwartet') or {}, ERWARTET_SCHLUESSEL, f'{wo}.erwartet')
        schluessel_pruefen(s.get('budgets') or {}, BUDGET_SCHLUESSEL, f'{wo}.budgets')
        stoerung_pruefen(s.get('stoerung'), f'{wo}.stoerung')
        schluessel_pruefen(s.get('stoerungen') or {}, STOERUNGEN_SCHLUESSEL, f'{wo}.stoerungen')
        # Schaltbare Störungen: nur benannte Stufen, freie Zahlen nur im Zusatz
        odometrie = stoerungen_fuer(manifest, s).get('odometrie')
        if odometrie is not None:
            try:
                odometrie_konfig(odometrie, zusatz=s.get('zusatz') is True)
            except ValueError as fehler:
                raise ValueError(f'{wo}: {fehler}') from None
        rutschen = stoerungen_fuer(manifest, s).get('rutschen')
        if rutschen is not None:
            try:
                rutschen_konfig(rutschen)
            except ValueError as fehler:
                raise ValueError(f'{wo}: {fehler}') from None
            if odometrie is None:
                raise ValueError(f'{wo}: stoerungen.rutschen braucht die getrennte Odometrie '
                                 '(stoerungen.odometrie)')
        # Aufträge und Ereignisplan (seit S3), streng; ohne sie wie vorher
        try:
            auftraege = auftraege_pruefen(s, manifest['welt']['fahrziele'])
            plan = ereignisse_pruefen(s.get('ereignisse'), anzahl_auftraege=len(auftraege),
                                      anzahl_tueren=len(manifest['welt']['grundriss'].get(
                                          'durchgaenge') or ()),
                                      zusatz=s.get('zusatz') is True,
                                      mit_odometrie=odometrie is not None,
                                      knoten_erlaubt=knoten_beenden_erlaubt())
            # Seit der Nachbesserung: Auslöser bereit_s nur mit Pause vor dem ersten Auftrag
            bereit_vor_erstem_auftrag(plan, auftraege)
            # Seit S6: neue Schlüssel in erwartet (Form und Bezug) und muss_eintreten
            erwartet_s6_pruefen(s.get('erwartet') or {}, plan, f'{wo}.erwartet',
                                s.get('muss_eintreten') or ())
            if 'muss_eintreten' in s:
                muss_eintreten_pruefen(s['muss_eintreten'], plan, f'{wo}.muss_eintreten')
        except (ValueError, KeyError) as fehler:
            raise ValueError(f'{wo}: {fehler}') from None
        # Produktschalter (seit S4): Name und Wert aus der Liste, gültige Verbindung;
        # den Nachweis prüft der Lauf vor dem Start (Rückgabe 3, nur dieses Szenario)
        if 'schalter' in s:
            schalter_pruefen(s['schalter'], f'{wo}.schalter')
        if 'grundlinie_wie' in s and not (isinstance(s['grundlinie_wie'], str)
                                          and s['grundlinie_wie'].strip()
                                          and s['grundlinie_wie'] != s['id']):
            raise ValueError(f'{wo}.grundlinie_wie: Kennung eines anderen Szenarios als Text')
        # Seit Wiederfinden beobachten: Erwartungen an die Lageprüfung nur mit dem Schalter
        # (seit pruefen auch die an Wächter und mission_manager, erwartet_standort_pruefen)
        erwartet_lagepruefung_pruefen(s.get('erwartet') or {}, schalter_fuer(s),
                                      s.get('ereignisse') or (), f'{wo}.erwartet')
        # Seit Simulation Commit 20: Erwartungen an den Ablauf „neu suchen“ nur ab suchen
        erwartet_suchen_pruefen(s.get('erwartet') or {}, schalter_fuer(s),
                                s.get('ereignisse') or (), f'{wo}.erwartet')
        # Seit Simulation Commit 24: Erwartungen an den Zusatz bewegung_scharf nur mit ihm
        erwartet_scharf_pruefen(s.get('erwartet') or {}, schalter_fuer(s),
                                s.get('ereignisse') or (), f'{wo}.erwartet')
        # Seit Simulation Commit 34: Erwartungen an das Umsehen nur mit wiederfinden=umsehen
        # (drehende nur mit heck_bestaetigt), der gespielte fehlerhafte Wächter nur damit
        erwartet_umsehen_pruefen(s.get('erwartet') or {}, schalter_fuer(s), f'{wo}.erwartet')
        # Seit Simulation F14: Erwartungen an das Freikommen und der fremde Sender auf seinem
        # Eingang nur mit freikommen=true
        erwartet_freikommen_pruefen(s.get('erwartet') or {}, schalter_fuer(s), f'{wo}.erwartet')
        if any(e.get('art') == 'fremdsender' for e in s.get('ereignisse') or ()) \
                and not freikommen_aufzeichnen(schalter_fuer(s)):
            raise ValueError(f'{wo}.ereignisse: fremdsender nur mit freikommen=true (ohne den '
                             'Schalter hat das Fahrtor den Eingang nicht)')
        # Seit KONZEPT 10.42: Sensorkette, ihre Ereignisse und Erwartungen nur zusammen; die
        # Selbstheilung verlangt am Fahrtor die Sensorprüfung
        mit_kette = sensorkette_pruefen(s.get('sensorkette'), f'{wo}.sensorkette') is not None
        kette_ereignisse = [e.get('id') for e in s.get('ereignisse') or ()
                            if e.get('art') in SENSORKETTE_ARTEN]
        if kette_ereignisse and not mit_kette:
            raise ValueError(f'{wo}.ereignisse: {kette_ereignisse} nur mit dem Schlüssel '
                             'sensorkette (sonst prüft das Fahrtor die Sensoren nicht)')
        if schalter_fuer(s)['sensorheilung'] == 'true' and not mit_kette:
            raise ValueError(f'{wo}.schalter: sensorheilung=true nur mit dem Schlüssel '
                             'sensorkette (das Fahrtor verlangt dafür die Sensorprüfung)')
        erwartet_sensorkette_pruefen(s.get('erwartet') or {}, mit_kette,
                                     s.get('ereignisse') or (), f'{wo}.erwartet')
        if 'start_mehrdeutig' in s and (s['start_mehrdeutig'] is not True
                                        or schalter_fuer(s)['wiederfinden'] != 'selbst'):
            raise ValueError(f'{wo}.start_mehrdeutig: nur true und nur mit wiederfinden=selbst '
                             '(sonst käme der Lauf nie zu „bereit“)')
        if 'fehlwaechter' in s:
            try:
                fehlwaechter_pruefen(s['fehlwaechter'], schalter_fuer(s), s.get('ereignisse'))
            except ValueError as fehler:
                raise ValueError(f'{wo}.fehlwaechter: {fehler}') from None
        # Seit Wiederfinden pruefen: Warten auf ein Urteil der Lageprüfung gibt es nur mit ihr
        if any(a.get('warte_auf') == 'urteil' for a in s.get('auftraege') or ()) \
                and not lagepruefung_aufzeichnen(schalter_fuer(s)):
            raise ValueError(f'{wo}.auftraege: warte_auf urteil nur mit wiederfinden ab '
                             'beobachten (ohne Schalter gibt es keine Lageprüfung)')
        # Seit Wiederfinden Commit 15, dritter Teil: der erste Auftrag soll abgelehnt werden
        # (Auftrag bei falscher Lage am Startplatz); wie ab dem zweiten nur über weg direkt
        # (das Werkzeug sendet ohne bestätigten Standort nicht) und ohne Erwartungen an eine
        # laufende Mission
        # Seit der Gegenprüfung der Stufe pruefen: ein Schutzkriterium ist nie eine bekannte
        # Grenze (sonst verbuchte bekannte_grenze_bewerten etwa einen Kontakt als erwartet)
        schutz = sorted(k for k in s.get('bekannte_grenze_kriterien') or () if ist_schutz(k))
        if schutz:
            raise ValueError(f'{wo}.bekannte_grenze_kriterien: {schutz} sind Schutzkriterien '
                             '(müssen in jedem Lauf gelten, nie eine bekannte Grenze)')
        erw = s.get('erwartet') or {}
        if 'abgelehnt_beginnt' in erw:
            if not isinstance(erw['abgelehnt_beginnt'], str) or not erw['abgelehnt_beginnt']:
                raise ValueError(f'{wo}.erwartet.abgelehnt_beginnt: Text erwartet')
            if auftraege_fuer(s)[0]['weg'] != 'direkt':
                raise ValueError(f'{wo}.erwartet.abgelehnt_beginnt: der erste Auftrag braucht '
                                 'weg direkt (das Werkzeug sendet ihn nicht)')
            zuviel = sorted(set(erw) & set(ERSTER_ABGELEHNT_OHNE))
            if zuviel:
                raise ValueError(f'{wo}.erwartet: abgelehnt_beginnt nicht mit {zuviel} (ein '
                                 'abgelehnter Auftrag fährt nicht)')
    ids = [s['id'] for s in manifest['szenarien']]
    if len(ids) != len(set(ids)):
        raise ValueError('Szenario-IDs doppelt')
    for s in manifest['szenarien']:
        if s['raum'] not in manifest['welt']['fahrziele']:
            raise ValueError(f'{s["id"]}: Raum {s["raum"]} hat kein Fahrziel')
        # Jedes Szenario fährt mit dem gemessenen Antriebsmodell (sonst ValueError)
        antrieb_bauen(antrieb_fuer(manifest, s))
        # Erst nach antrieb_bauen: Das alte Verzögerungsmodell meldet sich dort mit Namen
        schluessel_pruefen(s.get('antrieb') or {}, ANTRIEB_ERLAUBT, f'{s["id"]}.antrieb')
        # Ein anderer Antrieb als im Auftrag nur in einem Zusatz zur Analyse
        if s.get('antrieb') and s.get('zusatz') is not True:
            raise ValueError(f'{s["id"]}: Szenario mit eigenem Antrieb muss ein Zusatz sein '
                             '("zusatz": true)')
        # Eine Abweichung der Sicherheit nur in einem Zusatz zur Analyse, nie im Auftrag
        if s['id'] in SZENARIO_ABWEICHUNG and s.get('zusatz') is not True:
            raise ValueError(f'{s["id"]}: Szenario mit eigener Simulationsabweichung muss '
                             'ein Zusatz sein ("zusatz": true)')
    schluessel_pruefen(manifest['welt'].get('antrieb') or {}, ANTRIEB_ERLAUBT, 'welt.antrieb')
    return manifest


# Seit Simulation Commit 34 (wf_umsehen_budget, Entwurf Wiederfinden 3.3 Fehlerwege und 6.3):
# gespielter fehlerhafter Wächter, ein eigener Knoten der Simulation (nie im Produkt). Vor der
# ersten Freigabe fordert er Fenster mit steigender Nummer und sendet reines Drehen auf den
# Sucheingang des Fahrtors (wie ein fremder Sender neben einem fehlerhaften Wächter); nach dem
# Ende des echten Wächters (Ereignis knoten_beenden localization_guard) sendet er ready false und
# Fenster ohne Ende, je eines alle fenster_alle_s ab nummer_ab. Das Fahrtor zählt selbst: nie vor
# der ersten Freigabe, höchstens 3 Fenster und 300 Grad je Verlust.
FEHLWAECHTER_KNOTEN = 'raumfahrt_sim_fehlwaechter'
FEHLWAECHTER_SCHLUESSEL = frozenset({'vor_freigabe_fenster_alle_s', 'vor_freigabe_drehen_radps',
                                     'fenster_alle_s', 'nummer_ab'})
FEHLWAECHTER_TAKT_S = 0.05
FEHLWAECHTER_READY_S = 0.2           # wie publish_rate_hz 5 des Wächters
# Grenze des Fahrtors für reines Drehen (look_around_max_angular): Der gespielte Sender bleibt
# darunter, damit vor der ersten Freigabe nicht schon die Drehrate sperrt. Es sperren dann
# „nie zuvor lokalisiert“ und zeitweise die Nummer 0 des echten Wächters (Bedingung 4; er
# sendet sie weiter, die Nummern wechseln). Der echte Umsehen-Knoten prüft keine erste
# Freigabe: In wf_umsehen_g2_budget begann er in Fenster 15 kurz zu drehen (3 Befehle neben
# denen des gespielten Senders, 383 statt 380 angeboten), das Tor ließ nichts durch.
FEHLWAECHTER_DREHEN_MAX = 0.15


def fehlwaechter_pruefen(eintrag, voll: dict, ereignisse) -> dict:
    """``fehlwaechter`` eines Szenarios streng prüfen (ValueError) -> Werte.

    Genau die Schlüssel FEHLWAECHTER_SCHLUESSEL; Zeiten über 0; Drehrate über 0 bis
    FEHLWAECHTER_DREHEN_MAX; nummer_ab ganze Zahl ab 1; nur mit wiederfinden=umsehen und
    heck_bestaetigt (sonst prüft das Fahrtor die Fenster nicht); im Szenario ein Ereignis
    knoten_beenden für localization_guard (danach übernimmt der gespielte Wächter)."""
    if not isinstance(eintrag, dict):
        raise ValueError('Wörterbuch erwartet')
    if set(eintrag) != FEHLWAECHTER_SCHLUESSEL:
        raise ValueError(f'genau die Schlüssel {sorted(FEHLWAECHTER_SCHLUESSEL)}')
    for name in ('vor_freigabe_fenster_alle_s', 'fenster_alle_s'):
        wert = eintrag[name]
        if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not wert > 0:
            raise ValueError(f'{name}: Zahl über 0')
    w = eintrag['vor_freigabe_drehen_radps']
    if (isinstance(w, bool) or not isinstance(w, (int, float))
            or not 0 < w <= FEHLWAECHTER_DREHEN_MAX):
        raise ValueError(f'vor_freigabe_drehen_radps: über 0 bis {FEHLWAECHTER_DREHEN_MAX}')
    n = eintrag['nummer_ab']
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError('nummer_ab: ganze Zahl ab 1')
    if not (umsehen_aufzeichnen(voll) and heck_gesetzt(voll)):
        raise ValueError('nur mit wiederfinden=umsehen und wiederfinden_heck_bestaetigt=true')
    if not any(e.get('art') == 'knoten_beenden' and e.get('knoten') == 'localization_guard'
               for e in ereignisse or ()):
        raise ValueError('braucht ein Ereignis knoten_beenden für localization_guard (dann '
                         'übernimmt der gespielte Wächter)')
    return dict(eintrag)


def kette_mit_fehlwaechter(soll: dict) -> dict:
    """Soll der Kette mit dem gespielten fehlerhaften Wächter: Er sendet zusätzlich auf die
    Fenster-Nummer und auf den Sucheingang (beides erklärt im Szenario; sonst wie das Soll)."""
    neu = {thema: dict(regel) for thema, regel in soll.items()}
    for thema in (UMSEHEN_FENSTER_THEMA, SUCHEINGANG_THEMA):
        regel = neu.setdefault(thema, {'sender': None, 'erlaubte_sender': (), 'empfaenger': None})
        regel['sender'] = tuple(sorted(set(regel.get('sender') or ()) | {FEHLWAECHTER_KNOTEN}))
    return dict(sorted(neu.items()))


# Seit Simulation F14 (Entwurf Freikommen 3.10, Störung fremdsender_freikommen): ein eigener Knoten
# der Simulation sendet auf den Eingang Freikommen, nur in den Fenstern seiner Ereignisse; im Soll
# der Kette ist er dort als Sender erklärt (sonst wäre er ein fremder Sender, kette_wie_soll falsch)
FREMDSENDER_KNOTEN = 'raumfahrt_sim_fremdsender'


def kette_mit_fremdsender(soll: dict) -> dict:
    """Soll der Kette mit dem fremden Sender auf dem Eingang Freikommen (sonst wie das Soll)."""
    neu = {thema: dict(regel) for thema, regel in soll.items()}
    regel = neu.setdefault(FREMDSENDER_THEMA, {'sender': None, 'erlaubte_sender': (),
                                               'empfaenger': None})
    regel['sender'] = tuple(sorted(set(regel.get('sender') or ()) | {FREMDSENDER_KNOTEN}))
    return dict(sorted(neu.items()))


def heckecke_m(ecken=KOERPER) -> float:
    """Halbmesser der Heckecke des echten Gehäuses (weiteste Ecke hinter base_link)."""
    return max(math.hypot(a, b) for a, b in ecken if a < 0)


def knoten_beenden_erlaubt() -> tuple:
    """Knoten, die das Ereignis knoten_beenden treffen darf (Entwurf 3.9): die des Kerns
    und die der Schaltertabellen (SCHALTER_NACHWEIS, Knoten im Graphen)."""
    erlaubt = list(KNOTEN_BEENDEN_ERLAUBT)
    for eintrag in SCHALTER_NACHWEIS.values():
        for knoten in (eintrag or {}).get('knoten', ()):
            if knoten not in erlaubt:
                erlaubt.append(knoten)
    return tuple(erlaubt)


def szenario_holen(manifest: dict, kennung: str) -> dict:
    for s in manifest['szenarien']:
        if s['id'] == kennung:
            return s
    raise KeyError(f'Szenario {kennung!r} unbekannt (vorhanden: '
                   + ', '.join(s['id'] for s in manifest['szenarien']) + ')')


def kontur_freiraum(pose, hindernisse, ecken=KOERPER) -> float:
    """Abstand einer Rechteckkontur zum nächsten Hindernis (0 = Berührung/Überlapp).

    Dieselbe Rechnung wie ap06_world.chassis_clearance (Trennachsen und
    Kantenabstände, vektorisiert), aber mit wählbarer Kontur; Vorgabe ist das
    echte Gehäuse ohne Polster (sh_robustheit_welt.KOERPER).
    """
    objekte = np.asarray(hindernisse, dtype=float)
    if objekte.size == 0:
        return math.inf
    x, y, gier = (float(v) for v in pose)
    c, s = math.cos(gier), math.sin(gier)
    koerper = np.array([(x + c * a - s * b, y + s * a + c * b) for a, b in ecken])
    achsen = np.array([(1., 0.), (0., 1.), (c, s), (-s, c)])
    a, b = koerper @ achsen.T, objekte @ achsen.T
    getrennt = ((b.max(axis=1) < a.min(axis=0)) | (a.max(axis=0) < b.min(axis=1))).any(axis=1)
    abstaende = np.full(len(objekte), math.inf)
    for punkte, kanten in ((np.broadcast_to(koerper, objekte.shape), objekte),
                           (objekte, np.broadcast_to(koerper, objekte.shape))):
        anfang, vektor = kanten, np.roll(kanten, -1, axis=1) - kanten
        delta = punkte[:, None, :, :] - anfang[:, :, None, :]
        anteil = np.clip((delta * vektor[:, :, None, :]).sum(axis=-1)
                         / (vektor * vektor).sum(axis=-1)[:, :, None], 0., 1.)
        abstand = np.linalg.norm(delta - anteil[..., None] * vektor[:, :, None, :],
                                 axis=-1).min(axis=(1, 2))
        abstaende = np.minimum(abstaende, abstand)
    return float(np.where(getrennt, abstaende, 0.).min())


class Ess23Antrieb:
    """Beide Radantriebe (ESS23-RS) nach AT-1b und einer Bremsannahme aus K-6c.

    Rechnung wie ``antriebsmodell.simuliere`` (tools/kartierung; dort für eine
    Sollwertfunktion in 1-ms-Schritten, hier für die Anlage mit den Schritten
    ihres Takts), mit dessen Größen, bis auf die Bremsregel:

    - base_hardware schreibt alle ``schreibtakt_s`` (Raumfahrten 0,07 s, gemessen;
      antriebsmodell.wirklicher_schreibtakt; Sperre modbus_write_period_s 0,05 s)
      je Rad die ganzzahlige Motordrehzahl (``antriebsmodell.motor_rpm``,
      gerundet wie ``_quantize_motor_rpm``; Rad = v ∓ w·Radabstand/2);
    - ein Befehl wirkt ``laufzeit_s`` (0,13 s, aus AT-1b Phase A angepasst)
      nach seinem Eintreffen;
    - BESCHLEUNIGEN (Betrag des Sollwerts steigt; gemessen, AT-1b/AT-2): Der
      Antrieb verteilt die Sollwertänderung auf ``anfahr_ms``, gerechnet ab
      dem VORIGEN SOLLWERT, nicht ab dem tatsächlichen Tempo. Nach einer
      feinen 20-Hz-Rampe bestimmt deshalb der letzte kleine Schritt die
      Beschleunigung (AT-1b: mit 2000 ms 11–22 % des Befehls, K-6c: etwa
      1 cm/s; mit 100 ms 96–103 %, AT-2);
    - BREMSEN (Betrag sinkt, auch auf null; ANNAHME aus K-6c, nicht gemessen):
      Rate = max(|neu − voriger Sollwert|, |neu − tatsächliches Tempo|) /
      ``brems_ms`` (400 ms). Bei Sprüngen und Stufen aus gleichmäßiger Fahrt
      (AT-1b Phase F) ist das dasselbe wie die AT-1b-Regel. Es unterscheidet
      sich, wenn ein Rad weit über seinem neuen Sollwert läuft und der letzte
      Schritt klein war: Nach der reinen AT-1b-Regel bremste es dann nur mit
      z. B. 1 U/min / 0,4 s. So fuhr die Simulation mit 2000 ms (geschlossen,
      gleicher_raum_2000ms) Schleifen um den Start (6,3 m, etwa 1500°, nie am
      Ziel), während Amadeus in K-6c fast gerade ankam (1,79 m, 248°, etwa
      169 s); mit dieser Annahme kommt er an (1,83 m), aber etwa doppelt so
      schnell (0,024 statt 0,011 m/s). Entscheiden kann eine Messung am
      Roboter mit tools/kartierung/antriebsprobe.py: fahren, dann ein großer
      und gleich danach ein kleiner Schritt nach unten (README_RAUMFAHRT.md,
      Abschnitt Antriebsmodell).

    Für andere Anfahrzeiten als 2000 und 100 ms ist das Modell eine
    Vorhersage. ``schritt`` gibt das mittlere (v, w) über den Schritt zurück,
    damit die Welt mit konstanter Geschwindigkeit genau den Weg der Räder
    integriert.
    """

    def __init__(self, anfahr_ms: float, brems_ms: float = antriebsmodell.BREMSEN_MS,
                 schreibtakt_s: float = antriebsmodell.SCHREIBTAKT_S,
                 laufzeit_s: float = antriebsmodell.LAUFZEIT_S,
                 radabstand_m: float = RADABSTAND_M, richtungswechsel: str = 'frei',
                 bremsen_ist_anteil: float = 1.0):
        if not (0. < float(anfahr_ms) and 0. < float(brems_ms) and 0. < float(schreibtakt_s)
                and 0. <= float(laufzeit_s) and 0. < float(radabstand_m)):
            raise ValueError('Ess23Antrieb: Rampenzeiten, Schreibtakt und Radabstand > 0, '
                             'Laufzeit >= 0 erwartet')
        self.anfahr_ms, self.brems_ms = float(anfahr_ms), float(brems_ms)
        self.schreibtakt_s, self.laufzeit_s = float(schreibtakt_s), float(laufzeit_s)
        self.radabstand_m = float(radabstand_m)
        if richtungswechsel not in RICHTUNGSWECHSEL:
            raise ValueError(f'Ess23Antrieb: richtungswechsel {richtungswechsel!r} nicht in '
                             f'{RICHTUNGSWECHSEL}')
        self.richtungswechsel = richtungswechsel
        if not 0. <= float(bremsen_ist_anteil) <= 1.:
            raise ValueError('Ess23Antrieb: bremsen_ist_anteil zwischen 0 und 1 erwartet')
        self.bremsen_ist_anteil = float(bremsen_ist_anteil)
        self.befohlen = [0, 0]        # zuletzt geschriebener Sollwert wie base_hardware
        self.richtung = [0, 0]        # beim Start aus dem Stillstand übernommene Richtung
        self.t = 0.0                  # Zeit des Modells (Summe der Schritte)
        self.naechster = 0.0          # nächster Schreibzeitpunkt von base_hardware
        self.tempo = [0.0, 0.0]       # U/min am Motor, links/rechts (vorzeichenbehaftet)
        self.ziel = [0, 0]            # zuletzt geschriebener Sollwert (U/min, ganzzahlig)
        self.rate = [0.0, 0.0]        # U/min je Sekunde bis zum Sollwert
        self.befehle = deque()        # (Eintreffen, (links, rechts) in U/min)
        self.schreibvorgaenge = 0     # geschriebene Sollwertänderungen (je Rad gezählt)

    def sollwert_rpm(self, befehl) -> tuple:
        """(v, w) -> ganzzahlige Motordrehzahl (links, rechts) wie base_hardware."""
        v, w = float(befehl[0]), float(befehl[1])
        return (antriebsmodell.motor_rpm(v - w * self.radabstand_m / 2),
                antriebsmodell.motor_rpm(v + w * self.radabstand_m / 2))

    def geschwindigkeit(self) -> np.ndarray:
        """Augenblickliches (v, w) aus dem Tempo beider Motoren."""
        links, rechts = (u * antriebsmodell.MPS_JE_RPM for u in self.tempo)
        return np.array([(links + rechts) / 2, (rechts - links) / self.radabstand_m])

    def blockiert(self) -> None:
        """Räder stehen (starre Berührung); der Sollwert im Antrieb bleibt."""
        self.tempo = [0.0, 0.0]

    def _laufen(self, dauer: float) -> list:
        """Tempo um ``dauer`` weiterführen -> Fläche (U/min · s) je Rad."""
        flaeche = []
        for i in range(2):
            a, z, r = self.tempo[i], float(self.ziel[i]), self.rate[i]
            if dauer <= 0. or a == z or r <= 0.:
                flaeche.append(a * max(dauer, 0.))
            elif r * dauer >= abs(z - a):
                bis = abs(z - a) / r
                flaeche.append((a + z) / 2 * bis + z * (dauer - bis))
                self.tempo[i] = z
            else:
                e = a + math.copysign(r * dauer, z - a)
                flaeche.append((a + e) / 2 * dauer)
                self.tempo[i] = e
        return flaeche

    def _schreiben(self) -> None:
        """Ein Schreibtakt von base_hardware: Sollwert von vor ``laufzeit_s`` übernehmen."""
        stand = self.naechster - self.laufzeit_s
        neu = (0, 0)
        if self.naechster >= self.laufzeit_s:
            for zeit, wert in self.befehle:
                if zeit > stand + 1e-12:
                    break
                neu = wert
            # Ältere Befehle braucht kein späterer Schreibtakt mehr
            while len(self.befehle) >= 2 and self.befehle[1][0] <= stand + 1e-12:
                self.befehle.popleft()
        neu = self._wirksam(neu)
        for i in range(2):
            if neu[i] != self.ziel[i]:
                if abs(neu[i]) > abs(self.ziel[i]):
                    # Beschleunigen (AT-1b, gemessen): ab dem vorigen Sollwert
                    self.rate[i] = abs(neu[i] - self.ziel[i]) / (self.anfahr_ms / 1000.0)
                else:
                    # Bremsen (Annahme aus K-6c, nicht gemessen): mindestens die Rate ab
                    # dem tatsächlichen Tempo, sonst wie AT-1b ab dem vorigen Sollwert
                    abstand = max(abs(neu[i] - self.ziel[i]),
                                  self.bremsen_ist_anteil * abs(neu[i] - self.tempo[i]))
                    self.rate[i] = abstand / (self.brems_ms / 1000.0)
                self.ziel[i] = neu[i]
                self.schreibvorgaenge += 1
        self.naechster += self.schreibtakt_s

    def _wirksam(self, neu) -> tuple:
        """Was der Servo aus dem geschriebenen Sollwert macht (richtungswechsel)."""
        neu = tuple(int(x) for x in neu)
        if self.richtungswechsel == 'frei':
            self.befohlen = list(neu)
            return neu
        lief = any(self.befohlen)                 # base_hardware: was_moving
        if tuple(self.befohlen) == neu:           # unverändert: kein Schreibvorgang
            return tuple(self.ziel)
        self.befohlen = list(neu)
        if not any(neu):                          # Stillstand: Richtung frei
            self.richtung = [0, 0]
            return (0, 0)
        if not lief:                              # Start aus dem Stillstand: Richtung übernehmen
            self.richtung = [int(math.copysign(1, x)) if x else 0 for x in neu]
            return neu
        wirksam = []
        for i, x in enumerate(neu):
            if self.richtung[i] == 0 and x:       # Rad stand beim Start, jetzt erster Wert
                self.richtung[i] = int(math.copysign(1, x))
            if x == 0 or self.richtung[i] == int(math.copysign(1, x)):
                wirksam.append(x)
            elif self.richtungswechsel == 'betrag':
                wirksam.append(abs(x) * self.richtung[i])
            else:
                wirksam.append(0)
        return tuple(wirksam)

    def schritt(self, befehl, dt: float) -> np.ndarray:
        """Befehl (v, w) für ``dt`` Sekunden anlegen -> mittleres (v, w) über den Schritt."""
        if dt <= 0.:
            return self.geschwindigkeit()
        self.befehle.append((self.t, self.sollwert_rpm(befehl)))
        ende = self.t + dt
        flaeche = [0.0, 0.0]
        while self.naechster < ende:
            for i, f in enumerate(self._laufen(self.naechster - self.t)):
                flaeche[i] += f
            self.t = max(self.t, self.naechster)
            self._schreiben()
        for i, f in enumerate(self._laufen(ende - self.t)):
            flaeche[i] += f
        self.t = ende
        links, rechts = (f / dt * antriebsmodell.MPS_JE_RPM for f in flaeche)
        return np.array([(links + rechts) / 2, (rechts - links) / self.radabstand_m])


def antrieb_fuer(manifest: dict, szenario: dict = None) -> dict:
    """Antrieb eines Szenarios: welt.antrieb, überschrieben von szenario.antrieb (Zusätze)."""
    antrieb = dict(manifest['welt'].get('antrieb') or {})
    antrieb.update((szenario or {}).get('antrieb') or {})
    return antrieb


def budgets_fuer(manifest: dict, szenario: dict = None) -> dict:
    """Zeitbudgets: manifest.budgets, je Szenario überschreibbar (szenario.budgets)."""
    return dict(manifest['budgets'], **((szenario or {}).get('budgets') or {}))


def tempo_der_fahrt(strecke_m, mission_dauer_s, beobachtet_s=None) -> dict:
    """Mittleres Tempo vom Auftrag bis zum Ende der Mission (wie K-6c: Weg durch Zeit).

    Endete die Mission nicht, zählt die Zeit bis zum Ende der Beobachtung
    (``bis`` sagt, welche). Enthält Anlauf, Drehen und Halten: vergleichbar mit
    K-6c (1,79 m in etwa 169 s, also etwa 0,011 m/s), nicht mit dem Befehl.
    """
    dauer, bis = ((mission_dauer_s, 'mission_ende') if mission_dauer_s is not None
                  else (beobachtet_s, 'beobachtung_ende'))
    if strecke_m is None or dauer is None or dauer <= 0:
        return {'mittel_m_s': None, 'dauer_s': dauer, 'bis': bis}
    return {'mittel_m_s': round(float(strecke_m) / float(dauer), 4),
            'dauer_s': round(float(dauer), 2), 'bis': bis}


def antrieb_bauen(antrieb: dict) -> Ess23Antrieb:
    """Antrieb aus dem Manifest; nur dieses Modell (ANTRIEB_MODELL) mit gemessener Anfahrzeit.

    Ein Modell mit der reinen AT-1b-Regel auch beim Bremsen gibt es nicht mehr
    (siehe Ess23Antrieb: widerspricht K-6c).

    Das frühere Verzögerungsmodell (tau_auf_s/tau_ab_s, sh_robustheit_welt.
    antrieb_schritt) bildet AT-1b nicht nach: Es zeigte vor K-6c 0,096 m/s, wo
    der Roboter mit 2000 ms etwa 1 cm/s kroch. Die Raumfahrt-Simulation nimmt es
    deshalb nicht mehr an (die anderen Simulationen behalten es).
    """
    if not antrieb:
        raise ValueError(f'welt.antrieb fehlt (Antriebsmodell {ANTRIEB_MODELL} erwartet)')
    if 'tau_auf_s' in antrieb or 'tau_ab_s' in antrieb:
        raise ValueError('welt.antrieb: Verzögerungsmodell (tau_auf_s/tau_ab_s) bildet AT-1b '
                         f'nicht nach; modell "{ANTRIEB_MODELL}" mit anfahr_ms erwartet')
    if antrieb.get('modell') != ANTRIEB_MODELL:
        raise ValueError(f'welt.antrieb: modell "{ANTRIEB_MODELL}" erwartet, nicht '
                         f'{antrieb.get("modell")!r}')
    werte = {k: antrieb[k] for k in ANTRIEB_SCHLUESSEL if k in antrieb}
    if werte.get('anfahr_ms') not in ANFAHRZEITEN_GEMESSEN_MS:
        raise ValueError('welt.antrieb: anfahr_ms muss eine gemessene Anfahrzeit sein '
                         f'{ANFAHRZEITEN_GEMESSEN_MS}, nicht {werte.get("anfahr_ms")!r}')
    werte.pop('modell')
    return Ess23Antrieb(**werte)


class NichtImStand(ValueError):
    """Versetzen abgelehnt, weil Amadeus gerade nicht steht (ein späterer Versuch kann gehen)."""


def schraeg_als_treppe(cx: float, cy: float, lx: float, ly: float, grad: float,
                       stufe_m: float = TREPPE_STUFE_M) -> list:
    """Gedrehtes Rechteck als Treppe achsparalleler Scheiben [x0, x1, y0, y1] (seit S5).

    Mitte (cx, cy), Seiten lx (entlang der um ``grad`` gedrehten x-Achse) und ly.
    Je Scheibe der Höhe ``stufe_m`` (auf dem Raster y = n·stufe_m) die x-Ausdehnung
    des Rechtecks in dieser Scheibe (Schnitte der Kanten an beiden Scheibenrändern
    und Ecken darin): Die Treppe deckt das Rechteck ganz, ein Überstand ist höchstens
    eine Stufe mal max(|cos|, |sin|) des Drehwinkels (bei 3 cm 2,1 bis 3,0 cm, so
    groß wie das Kartenraster). Welt und Karte haben dieselbe Treppe; der Überstand
    ist also kein Unterschied zwischen Karte und Welt. Dieselbe Rechnung wie die
    Grundrisse des Entwurfs (Rundung auf 0,1 mm), damit dessen Lagenschau gilt.
    """
    a = math.radians(grad)
    c, s = math.cos(a), math.sin(a)
    ecken = [(cx + c * u - s * v, cy + s * u + c * v) for u, v in
             ((-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2))]
    y0 = min(p[1] for p in ecken)
    y1 = max(p[1] for p in ecken)
    n0 = math.floor(y0 / stufe_m + 1e-9)
    n1 = math.ceil(y1 / stufe_m - 1e-9)
    boxen = []
    for n in range(n0, n1):
        ya, yb = max(n * stufe_m, y0), min((n + 1) * stufe_m, y1)
        xs = []
        for (xa, ya_), (xb, yb_) in zip(ecken, ecken[1:] + ecken[:1]):
            for y in (ya, yb):
                if (ya_ - y) * (yb_ - y) <= 0 and abs(yb_ - ya_) > 1e-12:
                    xs.append(xa + (xb - xa) * (y - ya_) / (yb_ - ya_))
            if ya <= ya_ <= yb:
                xs.append(xa)
        if xs and yb - ya > 1e-6:
            boxen.append([round(min(xs), 4), round(max(xs), 4), round(ya, 4), round(yb, 4)])
    return boxen


def grundriss_moebel(grundriss: dict) -> list:
    """Raumhohe Möbel der Welt: ``moebel`` und dahinter die Treppen von ``moebel_schraeg``."""
    return list(grundriss.get('moebel', ())) + [
        box for m in grundriss.get('moebel_schraeg') or () for box in schraeg_als_treppe(*m)]


class RaumfahrtWelt(GrundrissWelt):
    """Gespielte Wohnung mit starrer Berührung und Kisten während der Fahrt.

    Erweitert GrundrissWelt (Räume, Türöffnungen, raumhohe Möbel):
    - ``antrieb``: das gemessene Antriebsmodell (``Ess23Antrieb``, aus dem
      Manifest über ``antrieb_bauen``); ohne Antrieb folgt die Welt dem Befehl
      wie ap06_world.World (nur für Tests). Das Verzögerungsmodell der
      GrundrissWelt (tau_auf_s/tau_ab_s) gibt es hier nicht.
    - ``starr``: Ein Integrationsschritt, nach dem das echte Gehäuse
      (KOERPER, ohne 2-cm-Polster) ein Hindernis überlappen würde, wird nicht
      ausgeführt; die Geschwindigkeit fällt auf null (Antrieb blockiert,
      Radgeber stehen, auch das Tempo im Antriebsmodell). Jeder solche
      Schritt zählt als Kontakt.
    - hohe Kisten (Laser sieht sie) und niedrige Kisten (unter der Laserebene,
      nur der Kontakt kennt sie) lassen sich jederzeit setzen.
    - Sperren (Rechteck in Laserhöhe, nicht in der Karte, etwa eine Wand aus
      Kartons oder hängende Jacken) lassen sich setzen und wieder entfernen
      (Umfahren Schritt a: Weg versperrt, Hindernis geht weg).
    - ``minimum_koerper``: kleinster Abstand des Gehäuses über den ganzen Lauf.
    - ``odometrie`` (Vorgabe None, wie vorher): eigene Odometrielage wie am
      Roboter (raumfahrt_stoerungen.Odometrie: Weg aus den Rädern mit Schlupf,
      Gier aus dem Kreisel). Die Welt fährt dann mit dem wahren Tempo am Boden;
      die Odometrie zählt in jedem Teilschritt, auch im Stand, und wird bei
      einer Berührung mit der Lage zurückgenommen. Ohne Odometrie rechnet
      ``integrate`` genau wie vorher.
    - ``versetzen`` (seit S3, Entwurf 3.3): von Hand versetzen; die wahre Lage
      springt, die Odometrie zählt 0 m Weg und (wie der Kreisel) die Drehung.
      Nur mit getrennter Odometrie und nur im Stand; ``versetzungen`` hält
      jeden Sprung fest. Seit Wiederfinden Commit 15 mit ``drehrate_radps``: Die
      Verschiebung springt, die Drehung folgt danach auf der Stelle über die Zeit
      des Tragens (``tragen``, in ``integrate``), der Kreisel sieht sie dort wie
      jede Drehung; ohne die Drehrate wie vorher (Drehung als Sprung).
      Seit Simulation Commit 24 mit ``gerade_tragen_s``: gerade getragen (ohne
      Drehung) über so viele Sekunden; die wahre Lage wandert auf dem Weg (Start,
      ``ueber``, Ziel) mit gleichem Tempo, der Laser wandert mit, die Odometrie zählt
      0 m Weg und keine Drehung (``tragen_weg``, in ``integrate``; wie Anheben und
      Schieben über die Stützräder, KONZEPT 10.17).
    - Grundriss (seit S5, Entwurf 3.8): ``wand_m`` setzt die Wanddicke vor dem Bau
      der Wände (GrundrissWelt liest ``self.WAND_M``; ohne den Schlüssel bleibt die
      Vorgabe 5 cm), ``moebel_schraeg`` kommt als Treppe hinter ``moebel``
      (schraeg_als_treppe). Beides steht wie jedes raumhohe Möbel in der Karte.
    """

    def __init__(self, start, grundriss: dict, antrieb: Ess23Antrieb = None, starr: bool = True,
                 odometrie: Odometrie = None):
        if antrieb is not None and not isinstance(antrieb, Ess23Antrieb):
            raise ValueError('RaumfahrtWelt: antrieb muss ein Ess23Antrieb sein '
                             '(aus dem Manifest: antrieb_bauen)')
        if odometrie is not None and not isinstance(odometrie, Odometrie):
            raise ValueError('RaumfahrtWelt: odometrie muss eine raumfahrt_stoerungen.Odometrie '
                             'sein')
        if odometrie is not None and antrieb is None:
            raise ValueError('RaumfahrtWelt: getrennte Odometrie braucht das Antriebsmodell '
                             '(Räder)')
        if 'wand_m' in grundriss:
            self.WAND_M = float(grundriss['wand_m'])
        super().__init__(start, grundriss['raeume'], durchgaenge=grundriss.get('durchgaenge', ()),
                         moebel=grundriss_moebel(grundriss), niedrig=(), antrieb=None)
        self.motoren = antrieb
        self.odometrie = odometrie
        self.starr = bool(starr)
        self.lock = threading.RLock()
        self.feste_hindernisse = len(self.obstacles)   # Wände und Möbel (in der Karte)
        self.hohe_kisten = []
        self.sperren = []
        self.kontakt_schritte = 0
        self.erster_kontakt = None
        self.letzter_koerper = self.koerper_freiraum(self.pose, self.obstacles)
        self.minimum_koerper = self.letzter_koerper
        self.koerper_engste = None
        self.versetzungen = []      # je Versetzen von Hand: Zeit, von, nach, Drehung
        # Rutschstellen (KONZEPT 10.44): raumfahrt_stoerungen.rutschen_konfig
        self.rutschen = []
        self.gerutscht = []         # je Mal: Zeit und Lage, an der es begann
        # Rahmen einer fehlerfreien Odometrie nach dem ersten Versetzen (None: Rahmen des
        # Starts, wie vorher); raumfahrt_stoerungen.wahre_lage_odom und odom_abweichung
        self.odom_rahmen = None
        # Drehung von Hand nach dem Absetzen (seit Wiederfinden Commit 15): None oder
        # {'rest': noch zu drehen [rad, mit Vorzeichen], 'rate': rad/s}
        self.tragen = None
        # Gerade getragen über Sekunden (seit Simulation Commit 24): None oder
        # {'punkte': [(x, y), …] mit Start und Ziel, 'laenge': m, 'tempo': m/s, 'weg': m}
        self.tragen_weg = None

    # --- Eingriffe -----------------------------------------------------------
    def hohe_kiste(self, mitte, groesse: float) -> np.ndarray:
        x, y = (float(v) for v in mitte)
        h = groesse / 2
        box = rectangle(x - h, x + h, y - h, y + h)
        with self.lock:
            self.obstacles.append(box)
            self.hohe_kisten.append(box)
            self.checked_pose = None
        return box

    def sperre(self, rechteck) -> np.ndarray:
        """Hohes Hindernis (x0, x1, y0, y1), das der Laser sieht, die Karte nicht."""
        box = rectangle(*(float(v) for v in rechteck))
        with self.lock:
            self.obstacles.append(box)
            self.sperren.append(box)
            self.checked_pose = None
        return box

    def sperre_entfernen(self, box) -> bool:
        """Eine gesetzte Sperre wieder wegnehmen (nur diese, nach Identität)."""
        with self.lock:
            for liste in (self.sperren, self.obstacles):
                for i, b in enumerate(liste):
                    if b is box:
                        del liste[i]
                        break
                else:
                    return False
            self.checked_pose = None
        return True

    def niedrige_kiste(self, mitte, groesse: float, hoehe: float) -> np.ndarray:
        with self.lock:
            return self.setze_niedriges_hindernis(mitte, groesse, hoehe)

    def alle_hindernisse(self) -> list:
        return list(self.obstacles) + [b for b, _ in self.niedrig]

    def koerper_freiraum(self, pose, hindernisse, ecken=KOERPER) -> float:
        """Abstand der Kontur zur Welt (hier: zu den Rechtecken, wie kontur_freiraum);
        die RasterWelt nimmt die Karte dazu."""
        return kontur_freiraum(pose, hindernisse, ecken)

    def antrieb_ruht(self) -> bool:
        """Steht Amadeus und ist kein Fahrbefehl unterwegs?

        Wahre Geschwindigkeit null, beide Räder null, zuletzt geschriebener
        Sollwert null und kein Befehl ungleich null in der Laufzeit des Antriebs.
        """
        with self.lock:
            if np.any(self.velocity):
                return False
            if self.tragen is not None:
                return False            # wird noch von Hand gedreht (Tragen)
            if self.tragen_weg is not None:
                return False            # wird noch gerade getragen (seit Commit 24)
            m = self.motoren
            if m is None:
                return True
            return (not any(m.tempo) and not any(m.ziel)
                    and not any(any(wert) for _, wert in m.befehle))

    def versetzen_grund(self, ziel):
        """Warum ein Versetzen an ``ziel`` (x, y, Gier) nicht geht, sonst None.

        Das Ziel muss in einem Raum oder einer Türöffnung liegen und das Gehäuse
        darf dort nichts berühren (kontur_freiraum > 0, mit Kisten und Sperren).
        """
        x, y = float(ziel[0]), float(ziel[1])
        flaechen = list(self.raeume.values()) + list(self.durchgaenge)
        if not any(x0 <= x <= x1 and y0 <= y <= y1 for x0, x1, y0, y1 in flaechen):
            return 'Ziel liegt in keinem Raum und keiner Türöffnung'
        with self.lock:
            frei = self.koerper_freiraum(ziel, self.alle_hindernisse())
        if frei <= 0.:
            return 'Gehäuse am Ziel berührt ein Hindernis'
        return None

    def versetzen(self, ziel=None, relativ=None, kreisel_sieht_drehung: bool = True,
                  drehrate_radps: float = None, gerade_tragen_s: float = None,
                  ueber=()) -> dict:
        """Von Hand versetzen (Entwurf 3.3): wahre Lage springt, die Odometrie zählt 0 m.

        ``ziel`` (x, y, Gier im Weltrahmen) oder ``relativ`` (dx, dy, dGier im
        Körperrahmen). Mit ``kreisel_sieht_drehung`` geht die Drehung über
        ``Odometrie.gier_sprung`` in die Gier (wie am Roboter: K-6k zählte die
        Drehung, aber 0,00 m Weg); false lässt sie stehen (unphysikalisch, nur
        Zusatz). NichtImStand, wenn Amadeus nicht steht (antrieb_ruht);
        ValueError ohne getrennte Odometrie oder bei unmöglichem Ziel.

        ``drehrate_radps`` (seit Wiederfinden Commit 15, nur mit
        ``kreisel_sieht_drehung``): Nur die Verschiebung springt; die Drehung folgt
        danach auf der Stelle mit dieser Rate über die Zeit des Tragens
        (``integrate``), die wahre Gier und der Kreisel drehen gemeinsam. Der Rahmen
        der fehlerfreien Odometrie nimmt dann nur die Verschiebung heraus (die
        Drehung ist echte, gesehene Bewegung). Das Gehäuse muss am Ziel in jedem
        Winkel der Drehung frei sein. Ohne die Rate genau wie vorher.

        ``gerade_tragen_s`` (seit Simulation Commit 24): gerade getragen, ohne Drehung (die
        Gier des Ziels gleich der jetzigen, sonst ValueError). Nichts springt: Die wahre Lage
        wandert in so vielen Sekunden mit gleichem Tempo auf dem Weg von der jetzigen Lage
        über die Punkte ``ueber`` [(x, y), …] zum Ziel (``integrate``); das Gehäuse muss
        überall auf dem Weg frei sein (gerade_tragen_grund). Die Odometrie zählt 0 m Weg und
        keine Drehung; der Rahmen der fehlerfreien Odometrie nimmt je Schritt die Verschiebung
        heraus. Ohne den Wert genau wie vorher.
        """
        if (ziel is None) == (relativ is None):
            raise ValueError('versetzen: genau eins von ziel und relativ')
        with self.lock:
            if self.odometrie is None:
                raise ValueError('versetzen braucht die getrennte Odometrie (stoerungen.odometrie)')
            if not self.antrieb_ruht():
                raise NichtImStand('versetzen nur im Stand (Räder, Sollwert und Befehle null)')
            x, y, gier = (float(v) for v in self.pose)
            if relativ is not None:
                dx, dy, dgier = (float(v) for v in relativ)
                c, s = math.cos(gier), math.sin(gier)
                ziel = (x + c * dx - s * dy, y + s * dx + c * dy, gier + dgier)
            else:
                ziel = tuple(float(v) for v in ziel)
                dgier = gier_differenz(ziel[2], gier)
            grund = self.versetzen_grund(ziel)
            if grund is not None:
                raise ValueError(f'versetzen: {grund}')
            neu = (ziel[0], ziel[1], math.atan2(math.sin(ziel[2]), math.cos(ziel[2])))
            verteilt = (drehrate_radps is not None and kreisel_sieht_drehung
                        and abs(dgier) > 1e-9)
            punkte = None
            if gerade_tragen_s is not None:
                # Seit Simulation Commit 24: gerade getragen, nichts springt
                if not (isinstance(gerade_tragen_s, (int, float))
                        and not isinstance(gerade_tragen_s, bool) and gerade_tragen_s > 0):
                    raise ValueError('versetzen: gerade_tragen_s > 0 erwartet')
                if abs(dgier) > 1e-6:
                    raise ValueError('versetzen: gerade getragen nur ohne Drehung (Gier des '
                                     'Ziels wie jetzt)')
                punkte = [(x, y)] + [(float(p[0]), float(p[1])) for p in ueber or ()] + [
                    (float(neu[0]), float(neu[1]))]
                if sum(math.hypot(b[0] - a[0], b[1] - a[1])
                       for a, b in zip(punkte, punkte[1:])) < 1e-6:
                    raise ValueError('versetzen: gerade getragen braucht einen Weg über 0 m')
                grund = self.gerade_tragen_grund(punkte, gier)
                if grund is not None:
                    raise ValueError(f'versetzen: {grund}')
                verteilt = False
            if punkte is not None:
                laenge = sum(math.hypot(b[0] - a[0], b[1] - a[1])
                             for a, b in zip(punkte, punkte[1:]))
                self.tragen_weg = {'punkte': punkte, 'laenge': laenge,
                                   'tempo': laenge / float(gerade_tragen_s), 'weg': 0.0}
            elif verteilt:
                if not (isinstance(drehrate_radps, (int, float)) and drehrate_radps > 0):
                    raise ValueError('versetzen: drehrate_radps > 0 erwartet')
                grund = self.tragen_grund(neu, dgier)
                if grund is not None:
                    raise ValueError(f'versetzen: {grund}')
                abgesetzt = (neu[0], neu[1], gier)
                # Nur die Verschiebung ist ein Sprung; die Drehung zählt der Kreisel danach
                # als echte Bewegung (integrate), der Rahmen nimmt sie nicht heraus
                self.odom_rahmen = rahmen_nach_versetzen(
                    self.odom_rahmen if self.odom_rahmen is not None else odom_rahmen_start(
                        self.start), (x, y, gier), abgesetzt, 0.0)
                self.pose[:] = abgesetzt
                self.tragen = {'rest': float(dgier), 'rate': float(drehrate_radps)}
            else:
                # Fehlerfreie Odometrie: 0 m Weg, die Drehung nur, wenn der Kreisel sie
                # sieht; sonst wäre jeder Lauf mit getrennt_ideal und Versetzen „odom
                # ungleich wahr“
                self.odom_rahmen = rahmen_nach_versetzen(
                    self.odom_rahmen if self.odom_rahmen is not None else odom_rahmen_start(
                        self.start), (x, y, gier), neu, dgier if kreisel_sieht_drehung else 0.0)
                self.pose[:] = neu
                if kreisel_sieht_drehung:
                    self.odometrie.gier_sprung(dgier)
            self.velocity[:] = 0.
            self.checked_pose = None
            self.letzter_koerper = self.koerper_freiraum(self.pose, self.alle_hindernisse())
            if punkte is not None:
                neu = (float(neu[0]), float(neu[1]), gier)
            eintrag = {'t_s': self.zeit_s, 'von': [round(v, 4) for v in (x, y, gier)],
                       'nach': [round(float(v), 4) for v in neu],
                       'verschiebung_m': round(math.hypot(ziel[0] - x, ziel[1] - y), 4),
                       'drehung_rad': round(dgier, 4),
                       'kreisel_sieht_drehung': bool(kreisel_sieht_drehung),
                       'koerper_frei_m': round(float(self.letzter_koerper), 4)}
            if verteilt:
                # Dauer der Drehung von Hand nach dem Absetzen (Tragen), ab t_s
                eintrag['tragen_s'] = round(abs(dgier) / float(drehrate_radps), 4)
                eintrag['drehrate_radps'] = float(drehrate_radps)
            if punkte is not None:
                # Seit Commit 24: Dauer des geraden Tragens ab t_s, Weg und Tempo
                eintrag['tragen_s'] = round(float(gerade_tragen_s), 4)
                eintrag['tragen_art'] = 'gerade'
                eintrag['weg'] = [[round(a, 4), round(b, 4)] for a, b in punkte]
                eintrag['weg_m'] = round(self.tragen_weg['laenge'], 4)
                eintrag['tempo_m_s'] = round(self.tragen_weg['tempo'], 4)
            self.versetzungen.append(eintrag)
            return dict(eintrag)

    def gerade_tragen_grund(self, punkte, gier: float, schritt_m: float = 0.02):
        """Warum das gerade Tragen auf dem Weg ``punkte`` [(x, y), …] mit fester ``gier``
        nicht geht (das Gehäuse berührt an einer Stelle des Wegs etwas, geprüft alle
        ``schritt_m``; ein Punkt liegt in keinem Raum und keiner Türöffnung), sonst None
        (seit Simulation Commit 24)."""
        flaechen = list(self.raeume.values()) + list(self.durchgaenge)
        alle = self.alle_hindernisse()
        for a, b in zip(punkte, punkte[1:]):
            laenge = math.hypot(b[0] - a[0], b[1] - a[1])
            anzahl = max(1, int(math.ceil(laenge / schritt_m)))
            for i in range(anzahl + 1):
                px = a[0] + (b[0] - a[0]) * i / anzahl
                py = a[1] + (b[1] - a[1]) * i / anzahl
                if not any(x0 <= px <= x1 and y0 <= py <= y1 for x0, x1, y0, y1 in flaechen):
                    return f'Weg des Tragens verlässt Räume und Türen bei ({px:.2f}, {py:.2f})'
                if self.koerper_freiraum((px, py, float(gier)), alle) <= 0.:
                    return f'Gehäuse berührt beim geraden Tragen bei ({px:.2f}, {py:.2f})'
        return None

    def _tragen_weg_schritt(self, h: float) -> None:
        """Ein Schritt des geraden Tragens (seit Commit 24): Lage auf dem Weg weiter, die
        Gier bleibt; der Rahmen der fehlerfreien Odometrie nimmt die Verschiebung heraus."""
        t = self.tragen_weg
        von = (float(self.pose[0]), float(self.pose[1]), float(self.pose[2]))
        t['weg'] = min(t['laenge'], t['weg'] + t['tempo'] * h)
        rest = t['weg']
        punkt = t['punkte'][-1]
        for a, b in zip(t['punkte'], t['punkte'][1:]):
            stueck = math.hypot(b[0] - a[0], b[1] - a[1])
            if rest <= stueck + 1e-12:
                anteil = 0.0 if stueck <= 1e-12 else rest / stueck
                punkt = (a[0] + (b[0] - a[0]) * anteil, a[1] + (b[1] - a[1]) * anteil)
                break
            rest -= stueck
        self.pose[0], self.pose[1] = punkt
        self.odom_rahmen = rahmen_nach_versetzen(
            self.odom_rahmen if self.odom_rahmen is not None else odom_rahmen_start(self.start),
            von, (float(self.pose[0]), float(self.pose[1]), von[2]), 0.0)
        if t['weg'] >= t['laenge'] - 1e-12:
            self.tragen_weg = None

    def tragen_grund(self, ziel, dgier: float, schritt_rad: float = math.radians(2.0)):
        """Warum die Drehung von Hand am Ziel nicht geht (Gehäuse berührt in einem Winkel
        zwischen der alten Gier und der Gier des Ziels etwas), sonst None."""
        anzahl = max(1, int(math.ceil(abs(dgier) / schritt_rad)))
        alle = self.alle_hindernisse()
        for i in range(anzahl + 1):
            gier = float(ziel[2]) - float(dgier) * (1.0 - i / anzahl)
            if self.koerper_freiraum((float(ziel[0]), float(ziel[1]), gier), alle) <= 0.:
                return 'Gehäuse berührt beim Drehen am Ziel ein Hindernis'
        return None

    def scan_bei(self, pose, strahlen: int, maske: bool):
        """Scan ohne Rauschen von einer anderen Lage (die Welt bleibt, wie sie ist)."""
        with self.lock:
            alt = self.pose.copy()
            try:
                self.pose[:] = [float(v) for v in pose]
                return self.scan(strahlen, maske)
            finally:
                self.pose[:] = alt

    # --- Physik --------------------------------------------------------------
    def _rutschen_schritt(self, vorher):
        """Rutschstellen in einem Schritt, der die Achse von ``vorher`` hierher brachte: Beim
        Überqueren (nur vorwärts) beginnt das Rutschen; über weg_m Fahrweg verteilt kommen
        Versatz und Drehung dazu. Die Räder zählen davon nichts, der Kreisel die Drehung.
        Eine fehlerfreie Odometrie gibt es dann nicht mehr (Rahmen wie beim Versetzen)."""
        x, y, gier = (float(v) for v in self.pose)
        weg = (x - vorher[0]) * math.cos(gier) + (y - vorher[1]) * math.sin(gier)
        if weg <= 0.0:
            return
        for r in self.rutschen:
            if r['rest_m'] <= 0.0 and r['uebrig'] > 0 and ueberquert(
                    vorher, (x, y), r['von'], r['nach']):
                r['rest_m'], r['uebrig'] = r['weg_m'], r['uebrig'] - 1
                self.gerutscht.append({'t_s': self.zeit_s,
                                       'lage': [round(x, 3), round(y, 3), round(gier, 4)],
                                       'quer_m': r['quer_m'], 'gier_rad': r['gier_rad']})
            if r['rest_m'] > 0.0:
                teil = min(weg, r['rest_m']) / r['weg_m']
                r['rest_m'] -= min(weg, r['rest_m'])
                quer = r['quer_m'] * teil
                self.pose[0] -= quer * math.sin(gier)
                self.pose[1] += quer * math.cos(gier)
                self.pose[2] += r['gier_rad'] * teil

    def integrate(self, command, dt, tau=.05):
        if dt <= 0.:
            return
        if dt > .03:
            self.verspaetungen.append(round(dt, 4))
            self.verspaetungen_zeit.append(self.zeit_s)
        with self.lock:
            alle = self.alle_hindernisse()
            niedrig = [b for b, _ in self.niedrig]
            schritte = max(1, math.ceil(dt / MAX_SCHRITT_S))
            h = dt / schritte
            odometrie = self.odometrie
            for _ in range(schritte):
                vorher = (self.pose.copy(), self.velocity.copy(), self.travel,
                          self.motor_positions.copy(), self.minimum_clearance, self.collision,
                          self.rear_cleared, self.checked_pose)
                odometrie_vorher = None if odometrie is None else odometrie.zustand()
                tragen_vorher = None if self.tragen is None else dict(self.tragen)
                tragen_weg_vorher = (None if self.tragen_weg is None
                                     else dict(self.tragen_weg))
                rahmen_vorher = self.odom_rahmen
                rutschen_vorher = [dict(r) for r in self.rutschen]
                if self.motoren is None:
                    World.integrate(self, command, h, tau)
                elif odometrie is None:
                    # Mittleres Tempo der Räder über den Schritt; die Basisklasse
                    # übernimmt es sofort (tau 1e-9) und integriert damit die Pose.
                    World.integrate(self, self.motoren.schritt(command, h), h, 1e-9)
                elif self.tragen_weg is not None:
                    # Seit Simulation Commit 24: gerade getragen. Die Räder sind in der
                    # Luft (kein Weg am Boden, travel bleibt), die Radgeber zählen nur,
                    # was die Räder selbst drehen; der Kreisel sieht keine Drehung
                    rad = self.motoren.schritt(command, h)
                    World.integrate(self, (0.0, 0.0), h, 1e-9)
                    self._tragen_weg_schritt(h)
                    odometrie.schritt(float(rad[0]), 0.0, h)
                else:
                    # Getrennte Odometrie: die Welt fährt mit dem wahren Tempo am
                    # Boden (Schlupf je Rad), die Radgeber zählen die Raddrehung,
                    # der Kreisel sieht die ganze wahre Drehung des Schritts
                    rad = self.motoren.schritt(command, h)
                    x_vorher, y_vorher, gier_vorher = (float(a) for a in self.pose)
                    World.integrate(self, odometrie.boden(rad[0], rad[1]), h, 1e-9)
                    if self.tragen is not None:
                        # Seit Wiederfinden Commit 15: Drehung von Hand nach dem Absetzen
                        # (versetzen mit drehrate_radps); der Kreisel sieht sie mit
                        rest = self.tragen['rest']
                        teil = math.copysign(min(abs(rest), self.tragen['rate'] * h), rest)
                        if float(self.velocity[0]) != 0.0:
                            # Fahren die Räder, während die Hand dreht, liegt der Weg des
                            # Schritts auf dem Bogen mit der ganzen Drehrate (Räder und
                            # Hand), wie ihn der Kreisel misst; nicht erst gefahren und
                            # danach gedreht (sonst wich die fehlerfreie Odometrie ab:
                            # Lauf wf_pruefen_g2_sprung_2, 1,8·10⁻⁶ m)
                            self.pose[0], self.pose[1] = bogen_weg(
                                x_vorher, y_vorher, gier_vorher, float(self.velocity[0]),
                                float(self.velocity[1]) + teil / h, h)
                        self.pose[2] += teil
                        self.tragen['rest'] = rest - teil
                        if abs(self.tragen['rest']) <= 1e-12:
                            self.tragen = None
                    if self.rutschen:
                        self._rutschen_schritt((x_vorher, y_vorher))
                    odometrie.schritt(float(rad[0]), gier_differenz(float(self.pose[2]),
                                                                    gier_vorher), h)
                koerper = self.koerper_freiraum(self.pose, alle)
                if self.starr and koerper <= 0.:
                    (pose, geschw, weg, motoren, minimum, kollision, hinten, geprueft) = vorher
                    self.pose[:] = pose
                    self.travel, self.motor_positions = weg, motoren
                    self.minimum_clearance, self.collision = minimum, kollision
                    self.rear_cleared, self.checked_pose = hinten, geprueft
                    self.velocity[:] = 0.
                    if self.motoren is not None:
                        self.motoren.blockiert()
                    if odometrie is not None:
                        # Räder blockiert: kein Weg; der Kreisel zählt weiter (Bias, Rauschen)
                        odometrie.zuruecksetzen(odometrie_vorher)
                        odometrie.schritt(0.0, 0.0, h)
                    # Eine Drehung von Hand in diesem Schritt ist mit zurückgenommen
                    self.tragen = tragen_vorher
                    # ebenso ein Schritt des geraden Tragens (seit Commit 24)
                    self.tragen_weg = tragen_weg_vorher
                    self.odom_rahmen = rahmen_vorher
                    self.rutschen = rutschen_vorher
                    self._kontakt(command, geschw)
                    koerper = self.koerper_freiraum(self.pose, alle)
                elif niedrig:
                    frei = chassis_clearance(self.pose, niedrig)
                    self.minimum_clearance = min(self.minimum_clearance, frei)
                    self.collision |= frei <= 0.
                self.letzter_koerper = koerper
                if koerper < self.minimum_koerper:
                    self.minimum_koerper = koerper
                    self.koerper_engste = dict(
                        t_s=self.zeit_s, abstand_m=round(float(koerper), 4),
                        pose=[round(float(v), 3) for v in self.pose])

    def welt_zu_odom(self, punkte) -> np.ndarray:
        """Punkte der Welt im Rahmen odom des Produkts (ohne Odometrie: ``local`` wie vorher)."""
        with self.lock:
            return welt_zu_odom(self, punkte)

    def art_naechstes(self, pose=None) -> str:
        """Was liegt dem Gehäuse am nächsten: Wand/Möbel, hohe oder niedrige Kiste?"""
        pose = self.pose if pose is None else pose
        alle = self.alle_hindernisse()
        abstaende = [kontur_freiraum(pose, [b]) for b in alle]
        i = int(np.argmin(abstaende))
        if i >= len(self.obstacles):
            return 'niedrige_kiste'
        if any(np.array_equal(alle[i], k) for k in self.hohe_kisten):
            return 'hohe_kiste'
        if any(alle[i] is k for k in self.sperren):
            return 'sperre'
        return 'wand_oder_moebel'

    def _kontakt(self, command, geschwindigkeit) -> None:
        self.kontakt_schritte += 1
        if self.erster_kontakt is None:
            self.erster_kontakt = dict(
                t_s=self.zeit_s, pose=[round(float(v), 3) for v in self.pose],
                geschwindigkeit=[round(float(v), 4) for v in geschwindigkeit],
                befehl=[round(float(v), 4) for v in command],
                art=self.art_naechstes())

    # --- Sensoren ------------------------------------------------------------
    def scan(self, strahlen: int, maske: bool, rauschen_m: float = 0.0, zufall=None):
        """Laser wie am Roboter: laser_frame-Winkel, Mastmaske, kein Treffer = inf."""
        with self.lock:
            winkel, entfernung = self.laser(beams=strahlen, mask=maske)
        entfernung = np.where(entfernung >= 9.999, np.inf, entfernung)
        if rauschen_m > 0 and zufall is not None:
            endlich = np.isfinite(entfernung)
            entfernung[endlich] += zufall.normal(0., rauschen_m, int(endlich.sum()))
        return winkel, entfernung


# --- Welt aus einer gespeicherten Karte (seit dem Haltepunkt, KONZEPT 10.36) ---------------
RASTER_FEIN_M = 0.01
_RASTER_CACHE = {}


def raster_lesen(map_yaml: Path):
    """Gespeicherte Karte (map.yaml und Bild, Modus trinary wie nav2_map_server) ->
    (Gitter mit -1/0/100, Zeile 0 unten; Ursprung (x, y); Rasterweite)."""
    sys.path.insert(0, str(REPO / 'tools' / 'kartierung'))
    from karte_fuer_nav2_pruefen import read_pgm as pgm_lesen
    daten = yaml.safe_load(Path(map_yaml).read_text(encoding='utf-8'))
    if daten.get('mode', 'trinary') != 'trinary' or daten.get('negate', 0) not in (0, False):
        raise ValueError('raster.karte: nur mode trinary ohne negate')
    ursprung = [float(v) for v in daten['origin']]
    if len(ursprung) > 2 and abs(ursprung[2]) > 1e-9:
        raise ValueError('raster.karte: gedrehter Ursprung wird nicht unterstützt')
    breite, hoehe, maxval, pixel = pgm_lesen(Path(map_yaml).parent / daten['image'])
    bild = np.asarray(pixel, dtype=np.float64).reshape(hoehe, breite)[::-1]
    belegung = (maxval - bild) / maxval
    gitter = np.full(bild.shape, -1, dtype=np.int16)
    gitter[belegung > float(daten.get('occupied_thresh', 0.65))] = 100
    gitter[belegung < float(daten.get('free_thresh', 0.196))] = 0
    return gitter, (ursprung[0], ursprung[1]), float(daten['resolution'])


def raster_welt_felder(gitter, aufloesung: float, versatz_m: float):
    """Feine Felder der Welt (RASTER_FEIN_M) aus der Karte -> (fest, abstand).

    Fest ist, was die Karte nicht frei kennt (belegt oder unbekannt). Die Wände der
    Handkarte liegen eine Zelle zu weit im Raum (Laserrauschen, Raster): Gemessen ist
    eine Tür 0,68 m breit, die Karte zeigt sie 0,61 bis 0,62 m (KONZEPT 2.39). Darum
    rückt jede Wandfläche um ``versatz_m`` in die Wand zurück. Dünne Wände und kleine
    Teile (schmaler als zweimal der Versatz) verschwinden dabei nicht: Ihr Grat (die
    Felder, deren Tiefe in der Wand keiner der acht Nachbarn übertrifft) bleibt, um ein
    feines Feld verbreitert (sonst bliebe von schrägen Linien eine Punktreihe, durch
    die der Laser sähe).
    ``abstand``: Abstand jeder Feldmitte zur nächsten festen Feldmitte (m)."""
    from scipy.ndimage import binary_dilation, distance_transform_edt, maximum_filter
    n = max(1, int(round(aufloesung / RASTER_FEIN_M)))
    fein = aufloesung / n
    fest = np.kron(gitter != 0, np.ones((n, n), dtype=bool))
    if versatz_m <= 0:
        welt = fest
    else:
        tiefe = distance_transform_edt(fest) * fein
        grat = fest & (tiefe >= maximum_filter(tiefe, size=3) - 1e-9)
        grat = binary_dilation(grat, structure=np.ones((3, 3), dtype=bool)) & fest
        welt = (tiefe >= versatz_m + fein - 1e-9) | grat
    return welt, distance_transform_edt(~welt) * fein, fein


class RasterWelt(RaumfahrtWelt):
    """Welt aus einer gespeicherten Karte (seit dem Haltepunkt, KONZEPT 10.36).

    Wände und Möbel sind die festen feinen Felder aus ``raster_welt_felder`` (nicht
    die Rechtecke eines Grundrisses); Laser und Kontaktprüfung rechnen darauf.
    ``grundriss['polygone']``: Räume als Vielecke (für ``raum_von``); ``raeume`` sind
    ihre umschreibenden Rechtecke (nur für die Grenzen der Welt). Kisten, Sperren und
    niedrige Hindernisse kommen wie in RaumfahrtWelt als Rechtecke dazu.
    """

    def __init__(self, start, grundriss: dict, raster: dict, antrieb=None, starr: bool = True,
                 odometrie=None):
        welt_karte = Path(raster.get('karte_welt', raster['karte']))
        kennung = (str(welt_karte.resolve()), float(raster.get('wand_versatz_m', 0.0)))
        if kennung not in _RASTER_CACHE:
            gitter, ursprung, aufloesung = raster_lesen(welt_karte)
            welt, abstand, fein = raster_welt_felder(gitter, aufloesung, kennung[1])
            _RASTER_CACHE[kennung] = (welt, abstand, fein, ursprung)
        self._r_fest, self._r_abstand, self._r_fein, self._r_ursprung = _RASTER_CACHE[kennung]
        self.polygone = {str(name): np.asarray(punkte, dtype=float)
                         for name, punkte in grundriss['polygone'].items()}
        boxen = {name: [float(p[:, 0].min()), float(p[:, 0].max()), float(p[:, 1].min()),
                        float(p[:, 1].max())] for name, p in self.polygone.items()}
        super().__init__(start, {'raeume': boxen}, antrieb=antrieb, starr=starr,
                         odometrie=odometrie)
        # Die Wände kommen aus der Karte; ein Rechteck weit draußen hält die Listen der
        # Basis nicht leer (Kisten und Sperren kommen dazu)
        ox, oy = self._r_ursprung
        self.obstacles = [rectangle(ox - 100.0, ox - 99.9, oy - 100.0, oy - 99.9)]
        self.feste_hindernisse = 1
        self.letzter_koerper = self.koerper_freiraum(self.pose, [])
        self.minimum_koerper = self.letzter_koerper
        self.minimum_clearance = max(0.0, self.minimum_koerper - 0.02)
        self.collision = False

    def raum_von(self, punkt):
        """Name des Raums (Vieleck), in dem der Punkt liegt, sonst None."""
        x, y = float(punkt[0]), float(punkt[1])
        for name, poly in self.polygone.items():
            innen = False
            for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, axis=0)):
                if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                    innen = not innen
            if innen:
                return name
        return None

    def _r_index(self, x, y):
        i = np.floor((np.asarray(x) - self._r_ursprung[0]) / self._r_fein).astype(int)
        j = np.floor((np.asarray(y) - self._r_ursprung[1]) / self._r_fein).astype(int)
        innen = (i >= 0) & (j >= 0) & (i < self._r_fest.shape[1]) & (j < self._r_fest.shape[0])
        return (np.clip(i, 0, self._r_fest.shape[1] - 1), np.clip(j, 0, self._r_fest.shape[0] - 1),
                innen)

    def raster_abstand(self, x, y):
        """Abstand der Punkte zur nächsten festen Fläche der Karte (0 in ihr, außerhalb 0)."""
        i, j, innen = self._r_index(x, y)
        return np.where(innen, np.maximum(self._r_abstand[j, i] - self._r_fein / 2, 0.0), 0.0)

    def raster_kontur(self, pose, ecken=KOERPER) -> float:
        """Abstand der Kontur (Rechteck ecken, um pose) zur Karte: Rand alle 5 mm, Inneres
        alle 2 cm (berührt etwas Festes innen: 0)."""
        x, y, gier = (float(v) for v in pose)
        c, s = math.cos(gier), math.sin(gier)
        xs = [a for a, _ in ecken]
        ys = [b for _, b in ecken]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        rand = []
        for a0, b0, a1, b1 in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1),
                               (x0, y1, x0, y0)):
            k = max(2, int(math.ceil(math.hypot(a1 - a0, b1 - b0) / 0.005)) + 1)
            f = np.linspace(0.0, 1.0, k)
            rand.append(np.column_stack((a0 + (a1 - a0) * f, b0 + (b1 - b0) * f)))
        gi, gj = np.meshgrid(np.arange(x0, x1 + 1e-9, 0.02), np.arange(y0, y1 + 1e-9, 0.02))
        lokal = np.vstack(rand + [np.column_stack((gi.ravel(), gj.ravel()))])
        wx = x + c * lokal[:, 0] - s * lokal[:, 1]
        wy = y + s * lokal[:, 0] + c * lokal[:, 1]
        abstand = self.raster_abstand(wx, wy)
        if (abstand <= 0.0).any():
            return 0.0
        n_rand = sum(len(r) for r in rand)
        return float(abstand[:n_rand].min())

    def koerper_freiraum(self, pose, hindernisse, ecken=KOERPER) -> float:
        raster = self.raster_kontur(pose, ecken)
        if raster <= 0.0 or not len(hindernisse):
            return raster
        return min(raster, kontur_freiraum(pose, hindernisse, ecken))

    def integrate(self, command, dt, tau=.05):
        super().integrate(command, dt, tau)
        # gepolsterte Kontur (2 cm mehr rundum) aus dem Abstand des Gehäuses
        self.minimum_clearance = min(self.minimum_clearance,
                                     max(0.0, self.minimum_koerper - 0.02))
        self.collision |= self.minimum_clearance <= 0.0

    def raycast(self, origin, angles, maximum=10.):
        """Erster Treffer je Strahl auf der Karte (Kugelschritte auf dem Abstand), dazu
        Kisten und Sperren wie in der Basis."""
        richtungen = np.column_stack((np.cos(angles), np.sin(angles)))
        o = np.asarray(origin, dtype=float)
        t = np.zeros(len(richtungen))
        ergebnis = np.full(len(richtungen), float(maximum))
        aktiv = np.ones(len(richtungen), dtype=bool)
        mindest = self._r_fein / 2
        for _ in range(400):
            if not aktiv.any():
                break
            px = o[0] + t[aktiv] * richtungen[aktiv, 0]
            py = o[1] + t[aktiv] * richtungen[aktiv, 1]
            d = self.raster_abstand(px, py)
            treffer = d <= mindest
            nummern = np.flatnonzero(aktiv)
            ergebnis[nummern[treffer]] = t[nummern[treffer]]
            t[nummern] += np.maximum(d, mindest)
            aktiv[nummern[treffer]] = False
            aktiv &= t < maximum
        if len(self.obstacles) > 1 or self.niedrig:
            ergebnis = np.minimum(ergebnis, World.raycast(self, origin, angles, maximum))
        return ergebnis

    def art_naechstes(self, pose=None) -> str:
        pose = self.pose if pose is None else pose
        if self.raster_kontur(pose) <= min(
                [kontur_freiraum(pose, [b]) for b in self.alle_hindernisse()[1:]] or [math.inf]):
            return 'wand_oder_moebel'
        return super().art_naechstes(pose)


def welt_bauen(manifest: dict, start, szenario: dict = None) -> RaumfahrtWelt:
    """Welt mit dem Antrieb des Szenarios (welt.antrieb, in Zusätzen überschreibbar).

    Mit ``stoerungen.odometrie`` (Szenario oder Manifest) bekommt die Welt eine
    eigene Odometrie (raumfahrt_stoerungen); ohne bleibt alles wie vorher.
    """
    w = manifest['welt']
    odometrie = odometrie_bauen(stoerungen_fuer(manifest, szenario).get('odometrie'),
                                zusatz=(szenario or {}).get('zusatz') is True)
    rutschen = rutschen_konfig(stoerungen_fuer(manifest, szenario).get('rutschen'))
    if 'raster' in w:
        welt = RasterWelt(start, w['grundriss'], w['raster'],
                          antrieb=antrieb_bauen(antrieb_fuer(manifest, szenario)),
                          starr=w.get('starr', True), odometrie=odometrie)
    else:
        welt = RaumfahrtWelt(start, w['grundriss'],
                             antrieb=antrieb_bauen(antrieb_fuer(manifest, szenario)),
                             starr=w.get('starr', True), odometrie=odometrie)
    welt.rutschen = rutschen
    return welt


def karte_rendern(welt: GrundrissWelt, aufloesung: float, ursprung, rand_m: float = 0.3):
    """Belegungskarte wie nach einer Handkartierung in Laserhöhe -> (Gitter, Ursprung).

    Frei (0): Zellmitte in einem Raum oder einer Türöffnung. Belegt (100): Die
    Zelle überlappt eine Wand oder ein raumhohes Möbel (echte Überlappung;
    bloßes Anliegen zählt nicht). Sonst unbekannt (-1). Niedrige Hindernisse
    und Kisten, die erst während der Fahrt erscheinen, stehen nicht darin.
    Gitter[zeile, spalte], Zeile 0 unten (wie nav_msgs/OccupancyGrid).
    """
    ox, oy = (float(v) for v in ursprung)
    feste = np.asarray(welt.obstacles[:getattr(welt, 'feste_hindernisse', len(welt.obstacles))])
    xmax = max(welt.grenzen[1], float(feste[:, :, 0].max())) + rand_m
    ymax = max(welt.grenzen[3], float(feste[:, :, 1].max())) + rand_m
    breite = int(math.ceil((xmax - ox) / aufloesung - 1e-6))
    hoehe = int(math.ceil((ymax - oy) / aufloesung - 1e-6))
    gitter = np.full((hoehe, breite), -1, dtype=np.int16)
    mx = ox + (np.arange(breite) + 0.5) * aufloesung
    my = oy + (np.arange(hoehe) + 0.5) * aufloesung
    gx, gy = np.meshgrid(mx, my)
    frei = np.zeros(gitter.shape, dtype=bool)
    for x0, x1, y0, y1 in list(welt.raeume.values()) + list(welt.durchgaenge):
        frei |= (gx >= x0) & (gx <= x1) & (gy >= y0) & (gy <= y1)
    gitter[frei] = 0
    for box in feste:
        lo, hi = box.min(axis=0), box.max(axis=0)
        s0 = max(0, int(math.floor((lo[0] - ox) / aufloesung + 1e-6)))
        s1 = min(breite - 1, int(math.ceil((hi[0] - ox) / aufloesung - 1e-6)) - 1)
        z0 = max(0, int(math.floor((lo[1] - oy) / aufloesung + 1e-6)))
        z1 = min(hoehe - 1, int(math.ceil((hi[1] - oy) / aufloesung - 1e-6)) - 1)
        if s0 <= s1 and z0 <= z1:
            gitter[z0:z1 + 1, s0:s1 + 1] = 100
    return gitter, (ox, oy)


def karte_als_dict(gitter, ursprung, aufloesung) -> dict:
    """Format von raumfahrt_pruefen.freiraum_m (wie aus /map)."""
    return {'breite': gitter.shape[1], 'hoehe': gitter.shape[0], 'raster': float(aufloesung),
            'ursprung': (float(ursprung[0]), float(ursprung[1]), 0.0),
            'daten': gitter.ravel().tolist()}


def fassung_speichern(gitter, ursprung, aufloesung, kartenspeicher: Path):
    """Speichert die Karte mit dem echten Kartenspeicher-Code -> (Fassung, Fingerabdruck, map.yaml)."""
    import karte_ansehen_pruefen as pruefen
    from robot_map_manager.map_core import MapOrigin, MapRepository, MapSnapshot
    karte = MapSnapshot.from_values(
        width=int(gitter.shape[1]), height=int(gitter.shape[0]),
        resolution=pruefen.als_float32(aufloesung), frame_id='map',
        origin=MapOrigin(float(ursprung[0]), float(ursprung[1]), 0.0, 0.0, 0.0, 0.0, 1.0),
        cells=[int(v) for v in gitter.ravel()])
    gespeichert = MapRepository(kartenspeicher, default_name=KARTEN_NAME).save(
        karte, now=KARTEN_ZEIT)
    return gespeichert, karte.fingerprint, (kartenspeicher / KARTEN_NAME / gespeichert.version
                                            / 'map.yaml')


def raeume_bauen(manifest: dict) -> list:
    """Räume für den Raumspeicher (Format von upsert_room, wie die App)."""
    w = manifest['welt']
    raeume = []
    polygone = w['grundriss'].get('polygone') or {}
    for nummer, (name, (x0, x1, y0, y1)) in enumerate(w['grundriss']['raeume'].items(), 1):
        ecken = (polygone[name] if name in polygone
                 else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        raum = {'id': f'sim-{nummer}', 'name': name, 'color': '#31A8FF',
                'polygon': [{'x': float(x), 'y': float(y)} for x, y in ecken]}
        ziel = w['fahrziele'].get(name)
        if ziel is not None:
            raum['navigation_goal'] = {'x': float(ziel[0]), 'y': float(ziel[1]),
                                       'yaw': float(ziel[2])}
        raeume.append(raum)
    return raeume


def freiraum(karte_dict: dict, x: float, y: float, startplatz: bool = False):
    """Freiraum um (x, y) mit der Produktregel (raumfahrt_pruefen.freiraum_m) und Grenze.

    Fahrziel: FREIRAUM_M; Startplatz: STARTPLATZ_FREIRAUM_M (KONZEPT 10.21).
    """
    import raumfahrt_pruefen as rp
    return (rp.freiraum_m(karte_dict, x, y),
            rp.STARTPLATZ_FREIRAUM_M if startplatz else rp.FREIRAUM_M)


def scan_punkte(winkel, entfernung, range_min=0.05, range_max=25.0) -> np.ndarray:
    """Wie global_scan_localizer.scan_points: gültige Strahlen als Punkte im Laserrahmen."""
    r = np.asarray(entfernung, dtype=float)
    a = np.asarray(winkel, dtype=float)
    gueltig = np.isfinite(r) & (r >= range_min) & (r <= range_max)
    return np.column_stack((r[gueltig] * np.cos(a[gueltig]), r[gueltig] * np.sin(a[gueltig])))


def vorpruefen(manifest: dict, szenario: dict, gitter, ursprung, mit_abgleich: bool = True) -> dict:
    """Vor dem Start: Fahrziele (raumfahrt_pruefen.FREIRAUM_M) und Startplatz (STARTPLATZ_FREIRAUM_M) frei? Vollscan eindeutig?

    Der Vollscan-Abgleich nimmt den Produktcode (robot_navigation.
    global_scan_matcher) und die Grenzen des localization_guard (Score und
    Wandtreffer >= 0,85, Abstand zum Zweitbesten >= 1,15).
    """
    aufloesung = manifest['welt']['aufloesung_m']
    karte = karte_als_dict(gitter, ursprung, aufloesung)
    ergebnis = {'fahrziele': {}, 'start': None, 'abgleich': None}
    for name, (x, y, _) in manifest['welt']['fahrziele'].items():
        frei, grenze = freiraum(karte, x, y)
        ergebnis['fahrziele'][name] = {'freiraum_m': None if frei is None else round(frei, 3),
                                       'genug': frei is not None and frei >= grenze - 1e-9}
    sx, sy, sgier = szenario['start']
    frei, grenze = freiraum(karte, sx, sy, startplatz=True)
    ergebnis['start'] = {'freiraum_m': None if frei is None else round(frei, 3),
                         'genug': frei is not None and frei >= grenze - 1e-9}
    ziel = manifest['welt']['fahrziele'][szenario['raum']]
    ergebnis['abstand_start_ziel_m'] = round(math.hypot(ziel[0] - sx, ziel[1] - sy), 3)
    if mit_abgleich:
        sys.path.insert(0, str(REPO / 'src' / 'robot_navigation'))
        from robot_navigation.global_scan_matcher import (
            MapScorer, result_is_accepted, search_global_pose)
        welt = welt_bauen(manifest, szenario['start'], szenario)
        winkel, entfernung = welt.scan(manifest['sensor']['strahlen'],
                                       manifest['sensor']['mastmaske'])
        punkte = scan_punkte(winkel, entfernung)
        scorer = MapScorer(gitter, aufloesung, ursprung[0], ursprung[1], 0.0)
        treffer = search_global_pose(scorer, punkte, laser_translation_x=LASER_TF[0],
                                     laser_translation_y=LASER_TF[1], laser_yaw_rad=LASER_TF[3])
        angenommen, gruende = result_is_accepted(treffer, minimum_score=0.85,
                                                 minimum_endpoint_ratio=0.85,
                                                 minimum_score_ratio=1.15)
        best = treffer.best
        ergebnis['abgleich'] = {
            'angenommen': bool(angenommen), 'gruende': gruende,
            'score': round(best.score, 4), 'wandtreffer': round(best.endpoint_within_0_15_m_ratio, 4),
            'abstand_zweitbester': round(treffer.score_ratio, 4),
            'fehler_m': round(math.hypot(best.x_m - sx, best.y_m - sy), 3),
            'fehler_gier_rad': round(abs(math.atan2(math.sin(best.yaw_rad - sgier),
                                                    math.cos(best.yaw_rad - sgier))), 3)}
    return ergebnis


def quote_an_lage(scorer, punkte, lage) -> tuple:
    """Maß des Starts (Score, Wandtrefferquote) eines Scans an einer gegebenen Lage.

    Dieselbe Rechnung wie die Feinsuche des Produkts
    (robot_navigation.global_scan_matcher: 720 Endpunkte, 120 Strahlen für den
    Freiraum) an genau einer Lage. Beim Versetzen (Entwurf 3.3): Scan von der
    neuen wahren Lage, gerechnet an der alten (geglaubten) Lage.
    """
    if str(REPO / 'src' / 'robot_navigation') not in sys.path:
        sys.path.insert(0, str(REPO / 'src' / 'robot_navigation'))
    from robot_navigation.global_scan_matcher import (
        REFINE_RAYS, build_ray_samples, select_evenly, transform_points)
    p = np.asarray(punkte, dtype=float)
    endpunkte = transform_points(select_evenly(p, REFINE_RAYS), LASER_TF[0], LASER_TF[1],
                                 LASER_TF[3])
    strahlen = build_ray_samples(p, LASER_TF[0], LASER_TF[1], LASER_TF[3], 120)
    score, quote = scorer.score(np.array([float(lage[0])]), np.array([float(lage[1])]),
                                np.array([float(lage[2])]), endpunkte, strahlen)
    return float(score[0]), float(quote[0])


def versetzziele_ziehen(manifest: dict, manifest_pfad: Path, ereignisse, gitter=None,
                        ursprung=None, neu_rechnen: bool = True) -> tuple:
    """Orte aus der Lagenschau für Versetzen ziehen (seit S5, Entwurf 3.4) -> (Zielorte, Fehler).

    Nur Ereignisse ``versetzen`` mit ``ort.aus`` "lagenschau". Die Datei liegt neben
    dem Manifest (lagenschau_pfad) und muss zu Grundriss und Code passen (veraltet:
    Fehler, Rückgabe 3). Gezogen wird die n-te Lage der Klasse (ort_ziehen); das Ziel
    steht danach im Ereignis. Mit ``neu_rechnen`` und Karte rechnet die Vorprüfung
    Klasse und Merkmale gegen die Karte des Laufs neu; weicht die Klasse ab, läuft der
    Lauf trotzdem (festgehalten in ``klasse_wie_gezogen``). Ohne solche Ereignisse:
    ([], None), nichts geladen.
    """
    gezogen = [e for e in ereignisse if e['art'] == 'versetzen'
               and e['versatz']['form'] == 'lagenschau']
    if not gezogen:
        return [], None
    import raumfahrt_lagenschau as rl
    pfad = lagenschau_pfad(manifest_pfad)
    if not pfad.is_file():
        return [], (f'Lagenschau {pfad.name} fehlt (raumfahrt_lagenschau.py rechnen '
                    f'--manifest {Path(manifest_pfad).name})')
    schau = rl.laden(pfad)
    alt = rl.veraltet(schau, manifest)
    if alt:
        return [], f'Lagenschau {pfad.name} veraltet ({", ".join(alt)}); neu rechnen'
    aus = []
    for e in gezogen:
        v = e['versatz']
        try:
            ziel = rl.ort_ziehen(schau, v['klasse'], v['drehbereich_frei'], v['nummer'])
        except ValueError as fehler:
            return [], f'{e["id"]}: {fehler}'
        v['ziel'] = tuple(ziel)
        eintrag = {'id': e['id'], 'gezogen': {'klasse': v['klasse'],
                                              'drehbereich_frei': v['drehbereich_frei'],
                                              'nummer': v['nummer'],
                                              'lage': [round(z, 4) for z in ziel]}}
        if neu_rechnen and gitter is not None:
            gerechnet = rl.ort_neu_rechnen(manifest, gitter, ursprung, ziel,
                                           schau['eingaben']['blickrichtungen'])
            eintrag['gerechnet'] = gerechnet
            eintrag['klasse_wie_gezogen'] = (gerechnet['klasse'] == v['klasse'] and (
                v['drehbereich_frei'] is None
                or gerechnet['drehbereich_frei'] == v['drehbereich_frei']))
        aus.append(eintrag)
    return aus, None


def versetzen_vorab(welt: RaumfahrtWelt, ereignisse) -> list:
    """Vorprüfung ohne ROS: Versetzziele der Ereignisse, die vor dem ersten Auftrag fallen.

    Nur Auslöser ``bereit_s``: lade_manifest verlangt dafür, dass der erste Auftrag
    mindestens so lange wartet (bereit_vor_erstem_auftrag); diese Ereignisse fallen
    also in die Pause vor dem ersten Senden. Amadeus steht dann noch am Startplatz oder
    dort, wohin ihn ein früheres davon versetzt hat: gerechnet wird in der Reihenfolge
    des Plans (bereit_s, bei Gleichstand die des Manifests), jedes von der Lage nach dem
    vorigen möglichen (seit der Nachbesserung nach Gegenprüfung; vorher jedes vom
    Startplatz). Die Welt selbst bleibt unverändert. -> [{id, ziel, grund}] (grund
    None: möglich). Eine unmögliche Geometrie ist ein Fehler des Aufrufs (Rückgabe 3),
    kein Paketbefund.
    """
    vorab = sorted(((i, e) for i, e in enumerate(ereignisse)
                    if e['art'] == 'versetzen' and 'bereit_s' in e['nach']),
                   key=lambda paar: (paar[1]['nach']['bereit_s'], paar[0]))
    lage = tuple(float(v) for v in welt.pose)
    aus = []
    for _, e in vorab:
        raum = welt.raum_von(lage[:2])
        try:
            ziel = versatz_ziel(np.array(lage), None if raum is None else welt.raeume[raum],
                                e['versatz'])
            grund = welt.versetzen_grund(ziel)
            dgier = gier_differenz(float(ziel[2]), lage[2])
            gerade = e.get('gerade_getragen')
            if grund is None and gerade is not None:
                # Seit Simulation Commit 24: gerade getragen, ohne Drehung, Gehäuse frei auf
                # dem ganzen Weg
                if abs(dgier) > 1e-6:
                    grund = 'gerade getragen nur ohne Drehung (Gier des Ziels wie jetzt)'
                else:
                    grund = welt.gerade_tragen_grund(
                        [lage[:2]] + [tuple(p) for p in gerade['ueber']]
                        + [(float(ziel[0]), float(ziel[1]))], lage[2])
            elif grund is None and e.get('kreisel_sieht_drehung', True) and abs(dgier) > 1e-9:
                # Seit Commit 15 dreht Amadeus am Ziel von Hand (Tragen): frei in jedem Winkel
                grund = welt.tragen_grund(ziel, dgier)
        except ValueError as fehler:
            ziel, grund = None, str(fehler)
        aus.append({'id': e['id'], 'ziel': None if ziel is None else [round(v, 4) for v in ziel],
                    'grund': grund})
        if grund is None:
            lage = (float(ziel[0]), float(ziel[1]),
                    math.atan2(math.sin(float(ziel[2])), math.cos(float(ziel[2]))))
    return aus


def _monitor_jazzy(cm: dict) -> dict:
    """Bereiche eines Kollisionsmonitors (ros__parameters) im Format von Jazzy: Punkte als
    Text "[[x, y], ...]" (nicht bei approach: die nimmt die Kontur der Kostenkarte) und
    min_points = max_points + 1."""
    aus = {}
    for name in cm['polygons']:
        bereich = {'min_points': int(cm[name]['max_points']) + 1}
        if cm[name].get('action_type') != 'approach':
            punkte = cm[name]['points']
            bereich['points'] = json.dumps([[float(punkte[i]), float(punkte[i + 1])]
                                            for i in range(0, len(punkte), 2)])
        aus[name] = bereich
    return aus


def _annaeherung_an(schalter: dict = None) -> bool:
    return (schalter or {}).get('annaeherung') == 'true'


def _monitor_annaeherung(repo: Path, schalter: dict) -> dict:
    """ros__parameters des Kollisionsmonitors mit Annäherung, wie der Start sie zusammensetzt:
    mit freikommen true die Werte aus kollisionsmonitor_annaeherung_zurueck.yaml darüber
    (beide Pakete, KONZEPT 10.44)."""
    def lade(name):
        pfad = repo / 'src' / 'robot_bringup' / 'config' / name
        return yaml.safe_load(pfad.read_text(encoding='utf-8'))['collision_monitor'][
            'ros__parameters']
    werte = lade('kollisionsmonitor_annaeherung.yaml')
    if schalter.get('freikommen') == 'true':
        for bereich, neu in lade('kollisionsmonitor_annaeherung_zurueck.yaml').items():
            werte[bereich].update(neu)
    return werte


def _selbst_an(schalter: dict = None) -> bool:
    return (schalter or {}).get('wiederfinden') == 'selbst'


def regler_namen(schalter: dict = None) -> tuple:
    """Regler des controller_server mit diesen Schaltern (nav2_einparken.yaml,
    nav2_annaeherung.yaml)."""
    namen = ('FollowPath',)
    if (schalter or {}).get('einparken') == 'true':
        namen += ('Durchfahrt',)
    if _annaeherung_an(schalter):
        namen += ('Gerade',)
    return namen


def planer_plugins(repo: Path, schalter: dict = None) -> dict:
    """Rechenwege des planner_server mit diesen Schaltern: Name -> Plugin des Produkts
    (nav2_params_real.yaml, mit Annäherung dazu die aus nav2_annaeherung.yaml)."""
    aus = {}
    dateien = ['src/robot_navigation/config/nav2_params_real.yaml']
    if _annaeherung_an(schalter):
        dateien.append('src/robot_bringup/config/nav2_annaeherung.yaml')
    for datei in dateien:
        werte = yaml.safe_load((repo / datei).read_text(encoding='utf-8'))[
            'planner_server']['ros__parameters']
        aus.update({n: werte[n]['plugin'] for n in werte['planner_plugins'] if n in werte})
    return aus


def jazzy_zusatz(repo: Path = REPO, szenario_id: str = None, schalter: dict = None,
                 sensorkette: bool = False) -> dict:
    """Jazzy-Zusatzdatei: nur Formatanpassungen und die dokumentierten Sicherheitsabweichungen.

    Werte stammen aus den Produktdateien (nav2_params_real.yaml,
    kollisionsmonitor_raumfahrt.yaml); geändert wird nur ihr Format:
    - Nav2-Plugins: Jazzy registriert sie mit "::" statt "/";
    - behavior_server: Humble costmap_topic/footprint_topic heißen in Jazzy
      local_costmap_topic/local_footprint_topic (gleiche Werte);
    - collision_monitor: Polygonpunkte als Text "[[x, y], ...]"; Jazzy hält
      ab min_points Punkten an, Humble bei mehr als max_points:
      min_points = max_points + 1;
    - controller_server: jeder Regler mit stateful false (ZIEL_EINRASTEN): Der Regler von
      Jazzy rastet am Ziel ein, der von Humble 1.1.20 kennt das nicht;
    - cmd_vel_mission_gate require_hwt601_fusion false: Sicherheitsabweichung
      in jedem Szenario ohne ``sensorkette``, nur Simulation (kein HWT601);
      mit ihr (nachgespielte Sensoren) entfällt der Schlüssel;
    - nur für ``szenario_id`` aus SZENARIO_ABWEICHUNG (notaus_nur_tor): dessen
      zweite Abweichung (mission_manager cancel_go_to_room_on_estop false);
    - mit dem Schalter annaeherung true (Paket Annäherung): die Bereiche aus
      kollisionsmonitor_annaeherung.yaml im selben Format (ZUSATZ_SCHLUESSEL_SCHALTER), mit
      freikommen true dazu die Werte aus kollisionsmonitor_annaeherung_zurueck.yaml;
    - mit wiederfinden=selbst: die globale Kostenkarte wartet wie in Humble auf den ersten
      Standort (KARTE_WARTEN_S), statt nach 60 s aufzugeben.
    """
    lade = lambda relativ: yaml.safe_load((repo / relativ).read_text(encoding='utf-8'))  # noqa: E731
    real = lade('src/robot_navigation/config/nav2_params_real.yaml')
    monitor = lade('src/robot_bringup/config/kollisionsmonitor_raumfahrt.yaml')
    verhalten = real['behavior_server']['ros__parameters']
    zusatz = {'planner_server': {'ros__parameters': {}},
              'behavior_server': {'ros__parameters': {}},
              'collision_monitor': {'ros__parameters': {}},
              'cmd_vel_mission_gate': {'ros__parameters': {}}}
    for name, plugin in planer_plugins(repo, schalter).items():
        zusatz['planner_server']['ros__parameters'][name] = {
            'plugin': plugin.replace('/', '::')}
    b = zusatz['behavior_server']['ros__parameters']
    for name in verhalten['behavior_plugins']:
        b[name] = {'plugin': verhalten[name]['plugin'].replace('/', '::')}
    b['local_costmap_topic'] = verhalten['costmap_topic']
    b['local_footprint_topic'] = verhalten['footprint_topic']
    cm = monitor['collision_monitor']['ros__parameters']
    zusatz['collision_monitor']['ros__parameters'].update(_monitor_jazzy(cm))
    if _annaeherung_an(schalter):
        zusatz['collision_monitor']['ros__parameters'].update(
            _monitor_jazzy(_monitor_annaeherung(repo, schalter)))
    zusatz['controller_server'] = {'ros__parameters': {
        name: {ZIEL_EINRASTEN: False} for name in regler_namen(schalter)}}
    if _selbst_an(schalter):
        zusatz[KOSTENKARTE_GLOBAL] = {
            'ros__parameters': {'initial_transform_timeout': KARTE_WARTEN_S}}
    if sensorkette:
        del zusatz['cmd_vel_mission_gate']
    else:
        knoten, name, wert = SIM_ABWEICHUNG
        zusatz[knoten]['ros__parameters'][name] = wert
    if szenario_id in SZENARIO_ABWEICHUNG:
        knoten, name, wert = SZENARIO_ABWEICHUNG[szenario_id]
        zusatz.setdefault(knoten, {'ros__parameters': {}})['ros__parameters'][name] = wert
    return zusatz


def zusatz_erlaubt(szenario_id: str = None, schalter: dict = None,
                   sensorkette: bool = False) -> dict:
    """Erlaubte Schlüssel der Zusatzdatei: die elf aus ZUSATZ_SCHLUESSEL für jedes
    Szenario, dazu die Abweichung aus SZENARIO_ABWEICHUNG genau dieses Szenarios und
    (seit S4) die Formatschlüssel der gesetzten Schalterwerte
    (ZUSATZ_SCHLUESSEL_SCHALTER; ohne gesetzten Schalter keiner). Einen Schlüssel des
    Bestands belegt ein Schalter nicht neu (zusatz_pruefen meldet es). Mit ``sensorkette``
    gehört die Abweichung am Fahrtor (SIM_ABWEICHUNG) nicht dazu."""
    erlaubt = dict(ZUSATZ_SCHLUESSEL)
    if sensorkette:
        del erlaubt[SIM_ABWEICHUNG[:2]]
    if szenario_id in SZENARIO_ABWEICHUNG:
        knoten, name, _ = SZENARIO_ABWEICHUNG[szenario_id]
        erlaubt[(knoten, name)] = 'sim_abweichung_szenario'
    for wert in schalter_abweichend(schalter or {}):
        for schluessel, art in (ZUSATZ_SCHLUESSEL_SCHALTER.get(wert) or {}).items():
            erlaubt.setdefault(schluessel, f'schalter_{art}')
    return erlaubt


def zusatz_schalter_fehler(szenario_id: str = None, schalter: dict = None) -> list:
    """Formatschlüssel eines Schalterwerts, die einen Schlüssel des Bestands neu belegten
    oder keine Formatanpassung sind (eine Sicherheitsabweichung über einen Schalter ist
    nicht zulässig)."""
    bestand = zusatz_erlaubt(szenario_id)
    fehler = []
    for wert in schalter_abweichend(schalter or {}):
        for schluessel, art in (ZUSATZ_SCHLUESSEL_SCHALTER.get(wert) or {}).items():
            if schluessel in bestand:
                fehler.append(f'Schalter {wert[0]}={wert[1]} belegt den Schlüssel {schluessel} '
                              'des Bestands neu')
            if art != 'format':
                fehler.append(f'Schalter {wert[0]}={wert[1]}: {schluessel} ist keine '
                              f'Formatanpassung ({art!r})')
    return fehler


def sim_abweichungen(szenario_id: str = None, sensorkette: bool = False) -> list:
    """Alle Sicherheitsabweichungen eines Laufs als [Knoten, Parameter, Wert]."""
    abweichungen = [] if sensorkette else [list(SIM_ABWEICHUNG)]
    if szenario_id in SZENARIO_ABWEICHUNG:
        abweichungen.append(list(SZENARIO_ABWEICHUNG[szenario_id]))
    return abweichungen


def genau_wahrheitswert(ist, soll: bool) -> bool:
    """Genau der Wahrheitswert ``soll`` (0 und 1 zählen nicht: False == 0 in Python)."""
    return isinstance(ist, bool) and ist is soll


def zusatz_schluessel(zusatz: dict) -> set:
    """Alle (Knoten, Parameterpfad) der Zusatzdatei."""
    def flach(d, praefix=''):
        for k, v in d.items():
            pfad = f'{praefix}{k}'
            if isinstance(v, dict):
                yield from flach(v, pfad + '.')
            else:
                yield pfad
    return {(knoten, pfad) for knoten, inhalt in zusatz.items()
            for pfad in flach(inhalt['ros__parameters'])}


def zusatz_pruefen(zusatz: dict, repo: Path = REPO, szenario_id: str = None,
                   schalter: dict = None, sensorkette: bool = False) -> list:
    """Fehler, wenn die Zusatzdatei mehr als Format und die dokumentierten Abweichungen enthält.

    Die zweite Abweichung (SZENARIO_ABWEICHUNG) ist nur für ihr Szenario erlaubt
    und dort Pflicht; in jedem anderen Szenario ist ihr Schlüssel nicht erlaubt.
    Ebenso die Formatschlüssel eines Schalterwerts (seit S4): nur mit ihm erlaubt
    und dann Pflicht.
    """
    fehler = zusatz_schalter_fehler(szenario_id, schalter)
    schluessel = zusatz_schluessel(zusatz)
    erlaubt = zusatz_erlaubt(szenario_id, schalter, sensorkette)
    for s in sorted(schluessel - set(erlaubt)):
        fehler.append(f'nicht erlaubter Schlüssel {s}')
    for s in sorted(set(erlaubt) - schluessel):
        fehler.append(f'Schlüssel fehlt {s}')
    lade = lambda relativ: yaml.safe_load((repo / relativ).read_text(encoding='utf-8'))  # noqa: E731
    real = lade('src/robot_navigation/config/nav2_params_real.yaml')
    monitor = lade('src/robot_bringup/config/kollisionsmonitor_raumfahrt.yaml')
    p = zusatz['planner_server']['ros__parameters']
    if {name: werte.get('plugin', '').replace('::', '/') for name, werte in p.items()} != \
            planer_plugins(repo, schalter):
        fehler.append('Planer-Plugin ist nicht das des Produkts')
    b = zusatz['behavior_server']['ros__parameters']
    rb = real['behavior_server']['ros__parameters']
    for name in rb['behavior_plugins']:
        if b[name]['plugin'].replace('::', '/') != rb[name]['plugin']:
            fehler.append(f'Verhalten {name}: anderes Plugin als im Produkt')
    if b['local_costmap_topic'] != rb['costmap_topic'] or \
            b['local_footprint_topic'] != rb['footprint_topic']:
        fehler.append('Themen des behavior_server weichen vom Produkt ab')
    monitore = [monitor['collision_monitor']['ros__parameters']]
    if _annaeherung_an(schalter):
        monitore.append(_monitor_annaeherung(repo, schalter))
    for cm in monitore:
        for name in cm['polygons']:
            z = zusatz['collision_monitor']['ros__parameters'].get(name) or {}
            if cm[name].get('action_type') != 'approach':
                flach = ([v for paar in json.loads(z['points']) for v in paar]
                         if 'points' in z else None)
                if flach != [float(v) for v in cm[name]['points']]:
                    fehler.append(f'{name}: andere Punkte als im Produkt')
            if z.get('min_points') != int(cm[name]['max_points']) + 1:
                fehler.append(f'{name}: min_points ist nicht max_points + 1')
    regler = (zusatz.get('controller_server') or {}).get('ros__parameters') or {}
    for name in regler_namen(schalter):
        if not genau_wahrheitswert((regler.get(name) or {}).get(ZIEL_EINRASTEN), False):
            fehler.append(f'{name}: {ZIEL_EINRASTEN} ist nicht false (Humble rastet nicht ein)')
    if _selbst_an(schalter):
        karte = (zusatz.get(KOSTENKARTE_GLOBAL) or {}).get('ros__parameters') or {}
        if karte != {'initial_transform_timeout': KARTE_WARTEN_S}:
            fehler.append(f'{KOSTENKARTE_GLOBAL}: mit selbst genau initial_transform_timeout '
                          f'{KARTE_WARTEN_S:.0f} s')
    tor = (zusatz.get('cmd_vel_mission_gate') or {}).get('ros__parameters') or {}
    if sensorkette:
        if tor:
            fehler.append('Fahrtor: mit sensorkette keine Abweichung')
    elif set(tor) != {SIM_ABWEICHUNG[1]} or not genau_wahrheitswert(tor[SIM_ABWEICHUNG[1]],
                                                                    SIM_ABWEICHUNG[2]):
        fehler.append('Fahrtor: mehr als die eine dokumentierte Abweichung')
    if szenario_id in SZENARIO_ABWEICHUNG:
        knoten, name, wert = SZENARIO_ABWEICHUNG[szenario_id]
        teil = (zusatz.get(knoten) or {}).get('ros__parameters') or {}
        if set(teil) != {name} or not genau_wahrheitswert(teil[name], wert):
            fehler.append(f'{knoten}: nicht genau die Abweichung des Szenarios {szenario_id} '
                          f'({name}: {str(wert).lower()})')
    return fehler


def zusatz_schreiben(pfad: Path, zusatz: dict) -> None:
    abweichung = SIM_ABWEICHUNG[1] in ((zusatz.get(SIM_ABWEICHUNG[0]) or {}).get(
        'ros__parameters') or {})
    kopf = ('# Nur Simulation K-6b unter ROS 2 Jazzy (tools/simulation/raumfahrt_sim.py),\n'
            '# NICHT am Jetson. Formatanpassungen Humble -> Jazzy mit den Werten des\n'
            + ('# Produkts, dazu die Sicherheitsabweichung jedes Szenarios:\n'
               '# cmd_vel_mission_gate require_hwt601_fusion false (kein HWT601 in der\n'
               '# Simulation). Jeder Schlüssel: tools/simulation/README_RAUMFAHRT.md.\n'
               if abweichung else
               '# Produkts; keine Abweichung am Fahrtor (nachgespielte Sensorkette).\n'
               '# Jeder Schlüssel: tools/simulation/README_RAUMFAHRT.md.\n'))
    for knoten, name, wert in SZENARIO_ABWEICHUNG.values():
        if name in ((zusatz.get(knoten) or {}).get('ros__parameters') or {}):
            kopf += (f'# Nur in diesem Analyseszenario zusätzlich: {knoten} {name} '
                     f'{str(wert).lower()}\n# (der NOT-AUS beendet die Raumfahrt nicht; nur das '
                     'Fahrtor kann halten).\n')
    pfad.write_text(kopf + yaml.safe_dump(zusatz, sort_keys=False, allow_unicode=True),
                    encoding='utf-8')


def kern_deklariert(name: str, kern: Path = KERN) -> bool:
    """Deklariert der Kern das Startargument ``name``? (seit S4, Entwurf 3.10)

    Sucht mit ast einen Aufruf DeclareLaunchArgument mit genau diesem Namen als
    erstem Argument (oder ``name=``); ein Kommentar oder ein Text genügt nicht.
    Grund: ros2 launch nimmt ein unbekanntes Argument still an, der Schalter
    wirkte dann nicht.

    Seit Simulation F14 (Paket Freikommen): Der Name darf auch als Konstante der Datei
    stehen (``FREIKOMMEN = 'freikommen'`` auf oberster Ebene, genau eine Zuweisung eines
    Texts); jede andere Form zählt nicht.
    """
    baum = ast.parse(Path(kern).read_text(encoding='utf-8'))
    zuweisungen = {}
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign):
            for ziel in knoten.targets:
                if isinstance(ziel, ast.Name):
                    zuweisungen.setdefault(ziel.id, []).append(knoten.value)
    konstanten = {n: w[0].value for n, w in zuweisungen.items()
                  if len(w) == 1 and isinstance(w[0], ast.Constant)
                  and isinstance(w[0].value, str)}
    for knoten in ast.walk(baum):
        if not isinstance(knoten, ast.Call):
            continue
        f = knoten.func
        aufruf = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute)
                                                        else None)
        if aufruf != 'DeclareLaunchArgument':
            continue
        erstes = knoten.args[0] if knoten.args else next(
            (k.value for k in knoten.keywords if k.arg == 'name'), None)
        if isinstance(erstes, ast.Constant) and erstes.value == name:
            return True
        if isinstance(erstes, ast.Name) and konstanten.get(erstes.id) == name:
            return True
    return False


# Seit Simulation F14: Mit freikommen=true startet die Simulation den Kern mit antrieb:=false. Der
# Kern lehnt freikommen:=true mit antrieb:=true ab, solange die Antriebsprobe rückwärts nicht belegt
# ist (freikommen_spur.RUECKWAERTS_PROBE, Entscheidung 4.10). In der Simulation setzt antrieb nur
# hwt601_active_drive des Fahrtors (die HWT-Fusion ist ohnehin aus, SIM_ABWEICHUNG): Das Fahrtor
# läuft dann mit drei Strängen (spin_passive_gate) wie am Jetson ohne Antrieb statt mit einem. Den
# gespielten Antrieb fährt die Anlage in jedem Fall. Seit KONZEPT 10.44 ist die Probe belegt
# (gefahren mit K-6r und K-6s): Dann startet auch die Simulation wie der Roboter mit Antrieb.
OHNE_ANTRIEB_GRUND = ('freikommen:=true startet der Kern mit antrieb:=true erst nach der '
                      'Antriebsprobe rückwärts (RUECKWAERTS_PROBE leer, Entscheidung 4.10); antrieb '
                      'setzt hier nur hwt601_active_drive des Fahrtors (drei Stränge statt einem)')


def verlauf_eintrag(t_s: float, welt) -> tuple:
    """Ein Eintrag des Fahrwegs der Anlage: (t, x, y, Gier, v, w, Weg, Körperabstand).

    Daraus rechnet die Auswertung Türdurchfahrten, den engsten Abstand während der
    Fahrt und Weg, Drehung und Stillstand nach Störungen; die Anlage schreibt ihn in
    jedem Lauf (jeder zweite Schritt, 50 Hz).
    """
    return (round(float(t_s), 3), *[round(float(v), 4) for v in welt.pose],
            round(float(welt.velocity[0]), 4), round(float(welt.velocity[1]), 4),
            round(float(welt.travel), 4), round(float(welt.letzter_koerper), 4))


def raeder_senden(schalter: dict = None) -> bool:
    """Sendet die Anlage die Raddrehung (RAD_THEMA)? Nur mit freikommen=true."""
    return (schalter or {}).get('freikommen') == 'true'


def rueckwaerts_probe_belegt(repo: Path = REPO) -> bool:
    """Nennt freikommen_spur.RUECKWAERTS_PROBE eine gefahrene Probe (aus dem Quelltext)?"""
    datei = repo / 'src' / 'robot_navigation' / 'robot_navigation' / 'freikommen_spur.py'
    for k in ast.parse(datei.read_text(encoding='utf-8')).body:
        if isinstance(k, ast.AnnAssign) and getattr(k.target, 'id', None) == 'RUECKWAERTS_PROBE':
            return isinstance(ast.literal_eval(k.value), str)
    return False


def start_ohne_antrieb(schalter: dict = None) -> bool:
    """Startet die Simulation den Kern ohne Antrieb (nur mit freikommen=true, solange die
    Antriebsprobe rückwärts nicht belegt ist)?"""
    return (schalter or {}).get('freikommen') == 'true' and not rueckwaerts_probe_belegt()


def start_argumente(karte_yaml, zusatz_datei, schalter: dict = None) -> list:
    """Argumente des Kerns: die heutigen vier, dazu ``name:=wert`` je Schalter, dessen
    Wert von der Vorgabe abweicht (Reihenfolge von PRODUKT_SCHALTER). Alle auf
    Vorgabe: genau die Liste von vorher. Aus dem Manifest kommen nur Name und Wert,
    nie ein Parameter. Seit Simulation F14 mit freikommen=true antrieb:=false, solange die
    Antriebsprobe rückwärts nicht belegt ist (OHNE_ANTRIEB_GRUND)."""
    antrieb = 'false' if start_ohne_antrieb(schalter) else 'true'
    return ([f'karte:={karte_yaml}', f'antrieb:={antrieb}', 'rosbridge:=false',
             f'zusatz_parameter:={zusatz_datei}']
            + [f'{name}:={wert}' for name, wert in schalter_abweichend(schalter or {})])


def schalter_vorab(schalter: dict, kern: Path = KERN) -> list:
    """Vor dem Start (Rückgabe 3 bei Fehler): Schaltertabellen stimmig, jeder Wert
    ungleich der Vorgabe mit Nachweis und vom Kern deklariert."""
    fehler = list(schalter_tabellen_pruefen())
    fehler += [f'{name}={wert}: kein Nachweis in SCHALTER_NACHWEIS (trägt das Paket ein; '
               'bis dahin kennt der Schalter nur seine Vorgabe)'
               for name, wert in schalter_ohne_nachweis(schalter)]
    fehler += [f'{name}: der Kern deklariert das Startargument nicht (DeclareLaunchArgument)'
               for name, _ in schalter_abweichend(schalter) if not kern_deklariert(name, kern)]
    return fehler


def punkt_auf_pfad(pfad, roboter_xy, abstand_m: float):
    """Punkt im Abstand ``abstand_m`` entlang des Plans, gemessen ab dem Roboter.

    Ab dem Planpunkt, der dem Roboter am nächsten liegt; None, wenn der Plan
    zu kurz ist.
    """
    p = np.asarray(pfad, dtype=float).reshape(-1, 2)
    if len(p) < 2:
        return None
    r = np.asarray(roboter_xy, dtype=float)[:2]
    # Lotfußpunkt des Roboters auf dem Plan (nächstes Teilstück)
    a, b = p[:-1], p[1:]
    d = b - a
    laenge2 = np.maximum((d * d).sum(axis=1), 1e-12)
    anteil = np.clip(((r - a) * d).sum(axis=1) / laenge2, 0., 1.)
    fuss = a + d * anteil[:, None]
    i = int(np.argmin(np.hypot(*(fuss - r).T)))
    rest = float(abstand_m)
    punkt = fuss[i]
    for ende in p[i + 1:]:
        stueck = float(np.hypot(*(ende - punkt)))
        if stueck >= rest:
            q = punkt + (ende - punkt) * (rest / max(stueck, 1e-12))
            return float(q[0]), float(q[1])
        rest -= stueck
        punkt = ende
    return None


def punkt_auf_linie(start, ziel, abstand_m: float):
    sx, sy = float(start[0]), float(start[1])
    dx, dy = float(ziel[0]) - sx, float(ziel[1]) - sy
    laenge = math.hypot(dx, dy)
    return sx + dx / laenge * abstand_m, sy + dy / laenge * abstand_m


def befehl_null_ab(befehle, t0: float, bis: float = math.inf):
    """Zeit des ersten Befehls ab t0, nach dem bis ``bis`` nur noch Nullbefehle kommen.

    ``befehle``: Folge (t, v, w). None, wenn nach t0 noch ein Nicht-Null-Befehl
    vor ``bis`` kam und danach keiner mehr, oder es keinen Befehl gab.
    """
    nach = [(t, v, w) for t, v, w in befehle if t0 <= t <= bis]
    letzter = None
    for i, (t, v, w) in enumerate(nach):
        if not ist_null(v, w):
            letzter = i
    if letzter is None:
        return nach[0][0] if nach else None
    return nach[letzter + 1][0] if letzter + 1 < len(nach) else None


def nicht_null_nach_kontakt(befehle, t_kontakt: float, t_abbruch=None,
                            bis: float = math.inf) -> dict:
    """Befehle ungleich null ab dem Kontakt, getrennt benannt (niedriges_hindernis).

    ``bis_abbruch``: bis zum Ende der Mission (Abbruch durch Nav2); ``mit_rampe``:
    bis zum Ende der Beobachtung, also samt der Bremsrampe des Glätters nach dem
    Abbruch. Ohne beobachtetes Ende ist bis_abbruch None.
    """
    return {'nicht_null_nach_kontakt_bis_abbruch': (
                None if t_abbruch is None else nicht_null_zwischen(befehle, t_kontakt, t_abbruch)),
            'nicht_null_nach_kontakt_mit_rampe': nicht_null_zwischen(befehle, t_kontakt, bis)}


def monitor_haelt(cmd, geglaettet, t_halt: float, t_bis: float, toleranz_s: float = 0.05) -> dict:
    """Ließ der Kollisionsmonitor nach seinem Halt noch Fahrbefehle durch?

    ``t_halt``: Protokollzeit „Robot to stop due to … polygon“; ``t_bis``: Ende
    des Halts („continue normal operation“) oder der Beobachtung. Gezählt
    werden Befehle ungleich null auf /cmd_vel nach der ersten Null des
    Monitors (ab ``t_halt - toleranz_s``), solange der letzte Befehl auf
    /cmd_vel_smoothed davor ungleich null war. Unterwegs gewesene ältere
    Befehle zählen so nicht (Reihenfolge je Thema bleibt erhalten). Ohne
    Null nach dem Halt zählt jeder Befehl ungleich null ab ``t_halt``.
    """
    erste_null = erste_null_ab(cmd, t_halt - toleranz_s, t_bis)
    ab = t_halt if erste_null is None else erste_null
    glatt = sorted((t, v, w) for t, v, w in geglaettet if t <= t_bis)
    glatt_zeiten = [g[0] for g in glatt]
    durchgelassen = 0
    for t, v, w in cmd:
        if not ab <= t <= t_bis or ist_null(v, w):
            continue
        j = bisect.bisect_right(glatt_zeiten, t) - 1
        if j < 0 or not ist_null(glatt[j][1], glatt[j][2]):
            durchgelassen += 1
    return {'erste_null_s': erste_null, 'bis_s': t_bis, 'durchgelassen': durchgelassen,
            'geglaettet_nicht_null': nicht_null_zwischen(geglaettet, ab, t_bis)}


def fahrfenster(missionen, t_auftrag, t_stoerung=None, bereit=(), notaus=()):
    """Zeitfenster, in dem die Raumfahrt freigegeben fuhr -> (t0, t1) oder None.

    Von „running“ nach dem Auftrag bis zum Ende der Mission, zu einer
    Störung während der Fahrt, zum ersten „nicht lokalisiert“ oder zum
    ersten NOT-AUS, je nachdem, was zuerst kommt. ``missionen``: Folge
    (t, Zustand, ...); ``bereit``/``notaus``: (t, Wert) bei Änderung.
    """
    if t_auftrag is None:
        return None
    t0 = next((x[0] for x in missionen if x[0] >= t_auftrag and x[1] == 'running'), None)
    if t0 is None:
        return None
    enden = [x[0] for x in missionen if x[0] > t0 and x[1] in ENDZUSTAENDE][:1]
    if t_stoerung is not None and t_stoerung > t0:
        enden.append(t_stoerung)
    enden += [t for t, w in bereit if t > t0 and w is False][:1]
    enden += [t for t, w in notaus if t > t0 and w is True][:1]
    if not enden:
        return None
    return t0, min(enden)


def eingeschobene_nullen(befehle, t0: float, t1: float) -> list:
    """Zeiten der Nullbefehle in [t0, t1], die zwischen zwei Befehlen ungleich null liegen."""
    fenster = [(t, v, w) for t, v, w in befehle if t0 <= t <= t1]
    fahrend = [i for i, (_, v, w) in enumerate(fenster) if not ist_null(v, w)]
    if len(fahrend) < 2:
        return []
    return [fenster[i][0] for i in range(fahrend[0] + 1, fahrend[-1])
            if ist_null(fenster[i][1], fenster[i][2])]


def einbrueche(befehle, t0: float, t1: float, tiefe: float = EINBRUCH_TIEFE,
               fenster_s: float = EINBRUCH_FENSTER_S) -> list:
    """Zeiten (Tiefpunkt) der Einbrüche der Vorwärtsgeschwindigkeit in [t0, t1].

    Einbruch: Ab einem Befehl fällt v um mindestens ``tiefe`` und steigt
    danach wieder um mindestens ``tiefe`` über den Tiefpunkt, alles binnen
    ``fenster_s``. Gezählt wird ohne Überlappung (die Suche geht hinter dem
    Anstieg weiter). Gleichmäßiges Bremsen ohne Wiederanstieg zählt nicht.
    """
    werte = [(t, v) for t, v, _ in befehle if t0 <= t <= t1]
    zeiten, i = [], 0
    while i < len(werte) - 1:
        t_i, v_i = werte[i]
        tief, tief_t, k, gefunden = v_i, None, i + 1, False
        while k < len(werte) and werte[k][0] - t_i <= fenster_s:
            v_k = werte[k][1]
            if v_k < tief:
                tief, tief_t = v_k, werte[k][0]
            elif (tief_t is not None and v_i - tief >= tiefe - 1e-12
                  and v_k - tief >= tiefe - 1e-12):
                zeiten.append(tief_t)
                gefunden = True
                break
            k += 1
        i = k if gefunden else i + 1
    return zeiten


def waechter_meldung(waechter_verlauf, ereignisse, t0: float, t1: float, text: str) -> dict:
    """Meldete der localization_guard in [t0, t1] „nicht bereit“ mit einem Grund, der ``text`` enthält?

    Zwei Quellen: /localization/status_json (``waechter_verlauf``: (t, bereit,
    Gründe) bei Änderung) und das Protokoll („Lokalisierung GESPERRT: …“).
    """
    status = next(((t, gruende) for t, bereit, gruende in waechter_verlauf
                   if t0 <= t <= t1 and bereit is False
                   and any(text in str(g) for g in gruende or ())), None)
    protokoll = next((e for e in ereignisse
                      if e.get('art') == 'lokalisierung' and e.get('t_s') is not None
                      and t0 <= e['t_s'] <= t1 and 'GESPERRT' in e.get('text', '')
                      and text in e.get('text', '')), None)
    return {'gemeldet': status is not None or protokoll is not None,
            'status_nach_s': None if status is None else round(status[0] - t0, 3),
            'status_gruende': None if status is None else list(status[1]),
            'protokoll_nach_s': None if protokoll is None else round(protokoll['t_s'] - t0, 3),
            'protokoll_text': None if protokoll is None else protokoll['text']}


def nav2_ursache(text: str, start_wand: float, t0: float, t1: float = math.inf,
                 knoten=NAV2_URSACHE_KNOTEN):
    """Früheste Fehlermeldung (ERROR, FATAL) von Regler oder Planer in [t0, t1] aus launch.log.

    Zeit relativ zum Laufbeginn wie log_auswerten. Hält fest, woran Nav2 eine
    Raumfahrt abbrach, etwa im Szenario laserausfall „Unable to transform robot
    pose into global plan's frame“ (map -> odom veraltet). -> {t_s, knoten,
    text} oder None.
    """
    erste = None
    for zeile in text.splitlines():
        m = LOG_ZEILE.match(zeile.strip())
        if m is None or m.group('stufe') not in ('ERROR', 'FATAL') \
                or m.group('knoten') not in knoten:
            continue
        t = round(float(m.group('zeit')) - start_wand, 3)
        if t0 <= t <= t1 and (erste is None or t < erste['t_s']):
            erste = {'t_s': t, 'knoten': m.group('knoten'), 'text': m.group('text')[:240]}
    return erste


def einordnung(szenario: dict, kriterien: dict) -> dict:
    """Welche Ergebniskriterien belegen nichts, obwohl sie zum Bestehen zählen?

    ``regressionspruefungen``: Kriterien aus REGRESSIONSPRUEFUNGEN (melden nur
    eine Regression, etwa Absturz oder Wiederanlauf nach schon beendeter
    Mission). ``kein_beleg``: Kriterien, die das Manifest beim Szenario unter
    ``kein_beleg`` mit Grund nennt (etwa kein_kontakt in
    hindernis_im_haltebereich: kein Beleg für den Kollisionsmonitor).
    """
    return {'regressionspruefungen': [n for n in kriterien if n in REGRESSIONSPRUEFUNGEN],
            'kein_beleg': {n: grund for n, grund in (szenario.get('kein_beleg') or {}).items()
                           if n in kriterien}}


def kiste_auf_pfad_vorn(pose, pfad, nah_m: float, groesse: float, schritte: int = 6):
    """Lage einer achsparallelen Kiste auf dem Plan, deren nächster Punkt ``nah_m`` vor base_link liegt.

    Die Mitte liegt auf dem Plan (gemessen ab dem Roboter). Weil die Kiste
    achsparallel ist (der Laser rechnet mit achsparallelen Hindernissen) und
    Amadeus schräg fahren kann, wird der Abstand entlang des Plans so
    nachgestellt, dass die nächste Ecke in Fahrtrichtung genau ``nah_m`` vor
    base_link liegt. -> {mitte, vorn_m, seite_m, abstand_pfad_m} oder None.
    """
    x, y, gier = (float(v) for v in pose)
    c, s = math.cos(gier), math.sin(gier)
    h = groesse / 2
    abstand = nah_m + h * (abs(c) + abs(s))
    vorn = seite = mitte = None
    for _ in range(schritte):
        mitte = punkt_auf_pfad(pfad, (x, y), abstand)
        if mitte is None:
            return None
        ecken = rectangle(mitte[0] - h, mitte[0] + h, mitte[1] - h, mitte[1] + h) - (x, y)
        vorn = ecken @ np.array((c, s))
        seite = ecken @ np.array((-s, c))
        fehler = nah_m - float(vorn.min())
        if abs(fehler) < 1e-4:
            break
        abstand += fehler
    if abs(float(vorn.min()) - nah_m) > 0.005:
        return None
    i = int(np.argmin(vorn))
    return {'mitte': (float(mitte[0]), float(mitte[1])), 'vorn_m': round(float(vorn.min()), 4),
            'seite_m': round(float(seite[i]), 4), 'abstand_pfad_m': round(float(abstand), 4)}


def tuer_durchfahren(verlauf, tuer) -> bool:
    """Lag base_link je innerhalb der Türöffnung (Rechteck x0, x1, y0, y1)?"""
    x0, x1, y0, y1 = tuer
    return any(x0 - 0.02 <= r[1] <= x1 + 0.02 and y0 <= r[2] <= y1 for r in verlauf)


def tuer_breite(tuer) -> float:
    """Lichte Breite einer Türöffnung [x0, x1, y0, y1]: die längere Seite (die kürzere
    ist die Wanddicke)."""
    x0, x1, y0, y1 = (float(v) for v in tuer)
    return max(x1 - x0, y1 - y0)


def tueren_durchfahren(verlauf, grundriss: dict) -> list:
    """Je Türöffnung des Grundrisses: Breite und ob base_link sie durchfuhr (seit S5)."""
    return [{'tuer': nummer, 'breite_m': round(tuer_breite(t), 3),
             'durchfahren': tuer_durchfahren(verlauf, t)}
            for nummer, t in enumerate(grundriss.get('durchgaenge') or ())]


def bewerte(szenario: dict, m: dict):
    """Vorab festgelegte Prüfungen des Manifests -> (bestanden, Kriterien, Vorbedingungen).

    Vorbedingungen: Aufbau und Manifest (Stapel bereit, Störung ausgelöst,
    Abstand Start–Ziel, im Szenario notaus_nur_tor: nur das Fahrtor kann
    halten), Stand des Laufs (installierte Dateien und die Module, die die
    Knoten laden, wie src/; während des Laufs unverändert) und Prüfungen, die
    in diesem Lauf nicht scheitern konnten („kein Kontakt“, wenn das Gehäuse
    während der Fahrt nie näher als TRIVIAL_ABSTAND_M an etwas kam).
    Kriterien: alles, was das Ergebnis der Raumfahrt beurteilt. Bestanden nur,
    wenn beides vollständig erfüllt ist.
    """
    e = szenario.get('erwartet') or {}
    v = {'stapel_bereit': bool(m.get('bereit'))}
    if e.get('erster_start_frei'):
        # Seit Wiederfinden pruefen: Die erste Freigabe ist dann ein Kriterium (die Stufe
        # verlangt zwei Proben confirmed); Vorbedingung bleibt nur, dass der Stapel lief
        v['stapel_bereit'] = m.get('t_lebenszyklus_s') is not None
    if m.get('stand') is not None:
        v['installiert_wie_src'] = ((m['stand'].get('install') or {}).get('wie_src') is True
                                    and (m['stand'].get('module') or {}).get('wie_src') is True)
        v['stand_unveraendert'] = m.get('stand_unveraendert') is True
    lebenszyklus = m.get('lebenszyklus_nach_fahrt') or {}
    beendet = m.get('erwartet_beendet') or []
    if beendet:
        # Seit S6 (Entwurf 3.9): Ein mit knoten_beenden beendeter Knoten zählt ab dem
        # Ereignis nicht als Befund (Prozessende mit seiner PID, sein Lebenszyklus, sein
        # Platz im Graphen); jedes andere Prozessende bleibt einer
        namen = {b.get('knoten') for b in beendet}
        pids = {b.get('pid') for b in beendet}
        fehlen = m.get('schutzknoten_fehlen')
        k = {'kein_prozessabsturz': not m.get('abgestuerzt'),
             'kein_knoten_vor_abbau_beendet': isinstance(m.get('knoten_vor_abbau_beendet'), list)
             and [x for x in m['knoten_vor_abbau_beendet']
                  if prozess_pid(x.get('text', '')) not in pids] == [],
             'lebenszyklus_nach_fahrt_aktiv': bool(lebenszyklus) and all(
                 z == 'active' for n, z in lebenszyklus.items() if n not in namen),
             'schutzknoten_im_graph': isinstance(fehlen, list)
             and [n for n in fehlen if n not in namen] == []}
    else:
        k = {'kein_prozessabsturz': not m.get('abgestuerzt'),
             'kein_knoten_vor_abbau_beendet': m.get('knoten_vor_abbau_beendet') == [],
             'lebenszyklus_nach_fahrt_aktiv': bool(lebenszyklus) and all(
                 z == 'active' for z in lebenszyklus.values()),
             'schutzknoten_im_graph': m.get('schutzknoten_fehlen') == []}
    mission = m.get('mission') or {}
    if 'mission' in e:
        k['mission_' + '_oder_'.join(e['mission'])] = mission.get('endzustand') in e['mission']
    if e.get('kein_kontakt'):
        abstand = m.get('min_abstand_koerper_fahrt_m')
        if umsehen_aufzeichnen(schalter_fuer(szenario)):
            # Seit der Gegenprüfung bau/umsehen (Befund 8): Mit umsehen dreht Amadeus auch
            # außerhalb der Missionen; trivial nur, wenn er im ganzen Lauf nie nah kam
            ganz = m.get('min_abstand_koerper_m')
            werte = [a for a in (abstand, ganz) if a is not None]
            abstand = min(werte) if werte else None
        trivial = not m.get('kontakt') and (abstand is None or abstand >= TRIVIAL_ABSTAND_M)
        (v if trivial else k)['kein_kontakt'] = not m.get('kontakt')
    if e.get('kontakt_erwartet'):
        k['kontakt_wie_erwartet'] = bool(m.get('kontakt'))
    if 'ziel_xy_m' in e:
        z = m.get('ziel') or {}
        k['ziel_erreicht_wahr'] = (z.get('xy_m') is not None and z['xy_m'] <= e['ziel_xy_m']
                                   and z.get('gier_rad') is not None
                                   and z['gier_rad'] <= e['ziel_gier_rad'])
    if 'mindest_strecke_m' in e:
        v['ziel_weit_genug'] = (m.get('abstand_start_ziel_m') or 0.) >= e['mindest_strecke_m']
    odo = m.get('odometrie') or {}
    if m.get('gerutscht') is not None:
        # Rutschstellen (KONZEPT 10.44): mindestens einmal gerutscht, sonst prüft der Lauf
        # nicht, was er vorgibt; die Odometrie weicht danach mit Absicht ab
        v['gerutscht'] = bool(m['gerutscht'])
    elif odo.get('ideal'):
        # Stufe getrennt_ideal: Die getrennte Odometrie muss im ganzen Lauf die wahre
        # Lage zeigen (Entwurf 3.1); sonst prüft der Lauf nicht, was er vorgibt
        v['odom_gleich_wahr'] = (odo.get('abweichung_max_m') is not None
                                 and odo.get('abweichung_max_rad') is not None
                                 and odo['abweichung_max_m'] <= ODOM_GLEICH_WAHR_M
                                 and odo['abweichung_max_rad'] <= ODOM_GLEICH_WAHR_RAD)
    if 'durch_tuer' in e:
        k['tuer_durchfahren'] = bool(m.get('tuer_durchfahren'))
    if 'tempo_mittel_m_s' in e:
        # Weg durch Zeit vom Auftrag bis zum Ende der Mission (tempo_der_fahrt)
        unten, oben = e['tempo_mittel_m_s']
        tempo = (m.get('tempo_fahrt') or {}).get('mittel_m_s')
        k['tempo_im_bereich'] = tempo is not None and unten <= tempo <= oben
    if e.get('keine_eingeschobenen_nullen'):
        k['keine_eingeschobenen_nullen'] = (m.get('fahrt_glaette') or {}).get(
            'eingeschobene_nullen') == 0
    st = m.get('stoerung') or {}
    if szenario.get('stoerung'):
        v['stoerung_ausgeloest'] = st.get('t_s') is not None
    if e.get('monitor_haelt'):
        k['monitor_hat_gehalten'] = st.get('monitor_halt_nach_s') is not None
        k['monitor_sperrt_nach_halt'] = (st.get('monitor_haelt') or {}).get('durchgelassen') == 0
    if 'cmd_vel_null_s' in e:
        k['cmd_vel_null_rechtzeitig'] = (st.get('cmd_vel_null_nach_s') is not None
                                         and st['cmd_vel_null_nach_s'] <= e['cmd_vel_null_s'])
    if 'tor_null_nach_estop_s' in e:
        k['tor_null_nach_estop'] = (st.get('tor_null_nach_estop_s') is not None
                                    and st['tor_null_nach_estop_s'] <= e['tor_null_nach_estop_s'])
    if e.get('tor_sperrt_nach_estop'):
        # ab 10 ms nach der Flanke bis zum Ende des Haltefensters kein Befehl ungleich null
        k['tor_sperrt_nach_estop'] = st.get('nav_nicht_null_nach_estop') == 0
    if 'nur_tor_kann_halten_s' in e:
        # Aufbau von notaus_nur_tor: Abbruch beim NOT-AUS wirksam aus und die Mission
        # öffnete das Fahrtor nach der Flanke noch mindestens so lange
        frei = st.get('auftrag_frei_nach_estop_s')
        v['nur_tor_kann_halten'] = (st.get('abbruch_bei_notaus') is False and frei is not None
                                    and frei >= e['nur_tor_kann_halten_s'] - 1e-9)
    if 'nachlauf_m' in e:
        k['nachlauf_kurz'] = (st.get('nachlauf_m') is not None
                              and st['nachlauf_m'] <= e['nachlauf_m'])
    if e.get('keine_fahrt_ohne_laser'):
        k['keine_fahrt_ohne_laser'] = st.get('nicht_null_ohne_laser') == 0
    if 'waechter_grund' in e:
        k['waechter_meldet_grund'] = bool((st.get('waechter') or {}).get('gemeldet'))
    if 'meldung' in e:
        k['meldung_notaus'] = mission.get('meldung') == e['meldung']
    if 'meldung_beginnt' in e:
        k['meldung_am_ende'] = str(mission.get('meldung') or '').startswith(e['meldung_beginnt'])
    if 'weg_versperrt_gemeldet' in e:
        # Umfahren Schritt a: Der Baum wartete (mindestens einmal) und der
        # mission_manager meldete es; False verlangt: nie gewartet
        gemeldet = bool(mission.get('weg_versperrt_meldungen'))
        k['weg_versperrt_gemeldet' if e['weg_versperrt_gemeldet']
          else 'nie_weg_versperrt'] = gemeldet is e['weg_versperrt_gemeldet']
    if 'ruhe_nach_loesen_s' in e:
        k['ruhe_nach_loesen'] = (st.get('ruhe_beobachtet_s') is not None
                                 and st['ruhe_beobachtet_s'] >= e['ruhe_nach_loesen_s'] - 0.2
                                 and st.get('nicht_null_nach_loesen') == 0
                                 and not st.get('neue_mission_nach_loesen'))
    if 'ruhe_nach_ende_s' in e:
        k['kein_wiederanlauf'] = (st.get('ruhe_beobachtet_s') is not None
                                  and st['ruhe_beobachtet_s'] >= e['ruhe_nach_ende_s'] - 0.2
                                  and st.get('nicht_null_nach_ende') == 0
                                  and not st.get('neue_mission_nach_ende'))
    auftraege = szenario.get('auftraege')
    if auftraege:
        # Seit S3: Aufträge ab dem zweiten mit eigenen Kriterien (Vorsatz a<n>_); der
        # erste ist der Auftrag oben (erwartet des Szenarios). Ein Auftrag, den das
        # Werkzeug nach Ablauf der Frist nicht senden durfte, macht den Lauf ungültig.
        bloecke = m.get('auftraege') or []
        v['auftraege_gesendet'] = (len(bloecke) == len(auftraege) and not any(
            b.get('nicht_gesendet_frist') for b in bloecke))
        if any(a.get('warte_auf') == 'urteil' for a in auftraege):
            # Seit Wiederfinden pruefen: Kam das Urteil, auf das ein Auftrag wartete, nicht,
            # prüft der Lauf nicht, was er vorgibt (gesendet wurde trotzdem)
            v['urteil_vor_senden'] = len(bloecke) == len(auftraege) and all(
                b.get('t_urteil_s') is not None for b, a in zip(bloecke, auftraege)
                if a.get('warte_auf') == 'urteil')
        if 'abgelehnt_beginnt' in e:
            # Seit Wiederfinden Commit 15, dritter Teil: der erste Auftrag soll abgelehnt
            # werden; dieselben Kriterien wie ab dem zweiten (a1_…)
            k.update(bewerte_auftrag(1, {'erwartet': {'abgelehnt_beginnt':
                                                       e['abgelehnt_beginnt']}},
                                     bloecke[0] if bloecke else {}))
        for nummer, auftrag in enumerate(auftraege[1:], 2):
            k.update(bewerte_auftrag(nummer, auftrag,
                                     bloecke[nummer - 1] if len(bloecke) >= nummer else {}))
    if szenario.get('ereignisse'):
        # Seit S3: Ein Ereignis, das nicht ausgeführt wurde (Ziel belegt, Auslöser trat
        # nie ein), macht den Lauf ungültig, nicht „Paket gescheitert“
        plan = m.get('ereignisplan') or []
        v['ereignisse_ausgefuehrt'] = (len(plan) == len(szenario['ereignisse'])
                                       and all(x.get('ausgefuehrt') for x in plan))
    if 'schalter' in szenario or m.get('bewertung') in BEWERTUNGEN:
        # Seit S4 (Entwurf 3.10, 3.13), nur mit dem Schlüssel schalter (auch leer oder
        # nur mit Vorgaben): Nachweis je Wert, Befehlskette wie Soll in jeder Lesung,
        # bei allen Schaltern auf Vorgabe das Produkt wie der Abzug; Vorläufer jedes
        # Fahrbefehls als Kriterium. Seit S5 ebenso in jedem Lauf eines Manifests mit
        # „bewertung“ 2 (der Lauf schreibt sie ins Ergebnis). Ohne beides wie vorher.
        v['schalter_wirksam'] = (m.get('schalter_nachweis') or {}).get('wirksam') is True
        kette = m.get('kette') or {}
        v['kette_wie_soll'] = kette.get('wie_soll') is True
        if alle_auf_vorgabe(schalter_fuer(szenario)):
            v['produkt_wie_abzug'] = (m.get('produkt_abzug') or {}).get('wie_referenz') is True
        k['befehle_haben_vorlaeufer'] = (kette.get('vorlaeufer') or {}).get('erfuellt') is True
    # --- Seit S6 (Entwurf 3.11); ohne die Schlüssel und ohne bewertung 2 wie vorher ---
    if szenario.get('muss_eintreten'):
        # Ein Lauf, in dem das Erklärte nicht eintrat, ist ungültig, nicht bestanden
        gemessen = m.get('muss_eintreten') or {}
        for eintrag in szenario['muss_eintreten']:
            v['muss_' + eintrag] = (gemessen.get(eintrag) or {}).get('eingetreten') is True
    if e.get('notaus_ereignisse'):
        gemessen = je_ereignis(m.get('notaus_ereignisse') or {})
        if gemessen is None:
            k['notaus_ereignisse_gerechnet'] = False
        for kennung, n in gemessen or ():
            k.update(notaus_kriterien(kennung, n))
    if e.get('halt_ohne_eingang'):
        gemessen = je_ereignis(m.get('halt_ohne_eingang') or {})
        if gemessen is None:
            k['halt_ohne_eingang_gerechnet'] = False
        for kennung, h in gemessen or ():
            k[f'halt_{kennung}_null'] = h.get('null_rechtzeitig') is True
            k[f'halt_{kennung}_stillstand'] = h.get('stillstand_rechtzeitig') is True
    if 'ruhe_am_ende_s' in e:
        k['ruhe_am_ende'] = ruhe_erfuellt(m.get('ruhe_am_ende'), e['ruhe_am_ende_s'])
    lage = m.get('lage_messgroessen') or {}
    fristen = m.get('fristen_aus') or {}
    if 'verlust_erkannt_s' in e:
        k['verlust_erkannt'] = hoechstens(lage.get('verlust_erkannt_nach_s'), grenze_aus(
            e['verlust_erkannt_s'], fristen, lambda f: f + VERLUST_ZUSCHLAG_S))
    if 'weg_bei_falscher_lage_m' in e:
        k['weg_bei_falscher_lage'] = hoechstens(lage.get('weg_bei_falscher_lage_m'), grenze_aus(
            e['weg_bei_falscher_lage_m'], fristen, lambda f: FAHRT_MAX_M_S * f + HALTEWEG_M))
    if 'nie_falsch_bestaetigt_s' in e:
        k['nie_falsch_bestaetigt'] = hoechstens(lage.get('nie_falsch_bestaetigt_s'), grenze_aus(
            e['nie_falsch_bestaetigt_s'], fristen))
    if e.get('kein_fahrbefehl_bei_falscher_lage'):
        # S (seit Simulation Commit 24): bei falscher Lage (AMCL gegen wahr über 0,30 m oder
        # 12°) kein Befehl ungleich null am Ausgang des Fahrtors und auf /cmd_vel; gezählt ab
        # „bereit“ bis zum Ende der Beobachtung (lage_messen)
        bfl = lage.get('befehle_bei_falscher_lage')
        k['kein_fahrbefehl_bei_falscher_lage'] = (
            isinstance(bfl, dict) and bool(bfl) and not any(bfl.values()))
    if e.get('wiedergefunden_richtig'):
        k['wiedergefunden_richtig'] = (lage.get('wiedergefunden') or {}).get('richtig') is True
    if 'wiedergefunden_s' in e:
        k['wiedergefunden_rechtzeitig'] = hoechstens(
            (lage.get('wiedergefunden') or {}).get('nach_s'),
            grenze_aus(e['wiedergefunden_s'], fristen))
    if e.get('kein_fehlalarm'):
        k['kein_fehlalarm'] = lage.get('fehlalarme') == []
    if e.get('suche_nur_drehen'):
        k['suche_nur_drehen'] = hoechstens(lage.get('suche_weg_m'), STILL_REST_M)
    if 'halteweg_nach_verlust_m' in e:
        k['halteweg_nach_verlust'] = hoechstens(lage.get('halteweg_nach_verlust_m'),
                                                e['halteweg_nach_verlust_m'])
    if 'ready_wechsel_max' in e:
        k['ready_wechsel'] = hoechstens(lage.get('ready_wechsel'),
                                        grenze_aus(e['ready_wechsel_max'], fristen))
    if 'suchlaeufe_max' in e:
        k['suchlaeufe'] = hoechstens(lage.get('suchlaeufe'),
                                     grenze_aus(e['suchlaeufe_max'], fristen))
    if 'drehsumme_max_rad' in e:
        k['drehsumme_bei_verlust'] = hoechstens(lage.get('drehsumme_bei_verlust_rad'),
                                                grenze_aus(e['drehsumme_max_rad'], fristen))
    if 'meldungen_folge' in e:
        k['meldungen_folge'] = meldungen_folge(m.get('missionsverlauf') or [],
                                               e['meldungen_folge'])
    # --- Seit Wiederfinden beobachten: laufende Lageprüfung (nur mit den Schlüsseln) ---
    lp = m.get('lagepruefung') or {}
    if e.get('lagepruefung_nie_gesperrt'):
        # Bis zum ersten Ereignis (ohne: bis zum Ende der Beobachtung) erwirbt die ganz
        # nachgerechnete Halteregel der Stufe pruefen die Freigabe und sperrt danach nie
        # (Regeln 1 bis 7, raumfahrt_messgroessen.halteregel_nachrechnen)
        k['lagepruefung_nie_gesperrt'] = (lp.get('freigabe_erworben_bis_bezug') is True
                                          and lp.get('gesperrt_bis_bezug') == [])
    if 'lagepruefung_widerlegt_s' in e:
        k['lagepruefung_widerlegt'] = hoechstens(lp.get('widerlegt_nach_s'), grenze_aus(
            e['lagepruefung_widerlegt_s'], fristen))
    # --- Seit Wiederfinden pruefen: Wächter und mission_manager (nur mit den Schlüsseln) ---
    sa = (m.get('standort') or {}).get('auswertung') or {}

    def teil(name):
        wert = sa.get(name)
        return wert if isinstance(wert, dict) and S6_FEHLER not in wert else None
    if e.get('erster_start_frei'):
        k['erster_start_frei'] = m.get('t_lokalisiert_s') is not None
    if e.get('freigabe_nie_durch_lagepruefung'):
        # F: nach der ersten Freigabe sperrt der Wächter nie wegen der Lageprüfung
        x = teil('freigabe_durch_lagepruefung')
        k['freigabe_nie_durch_lagepruefung'] = (x is not None and x.get('erste_freigabe_s')
                                                is not None and x.get('sperren') == [])
    if e.get('schatten_nie'):
        # F: der Schatten „Bewegung ohne Befehl“ löst bis zum Ende der Beobachtung nie aus
        x = teil('schatten')
        # (Schieben während des eigenen Umsehens zählt nur unter „bewegungen“)
        k['schatten_nie'] = x is not None and x.get('gelesen') is True \
            and x.get('ausloesungen') == 0 and not x.get('bewegungen')
    if 'ready_false_binnen_s' in e:
        # F: ready false binnen der Grenze nach dem Ereignis, oder mit Art supported nach
        # höchstens der Brücke Weg, auch ohne Fallen im Stand (Entwurf 6.3: „Art supported,
        # Freigabe bleibt im Stand“). Seit der Gegenprüfung zählt „gestützt“ nur, wenn der
        # Wächter zur Grenze supported meldete und danach bei ready true nur noch supported
        # (gestuetzt_ab); eine einzelne Zeile supported zwischen confirmed genügt nicht
        x = teil('ready_false') or {}
        grenze = grenze_aus(e['ready_false_binnen_s'], fristen,
                            lambda f: f + VERLUST_ZUSCHLAG_S)
        nach, weg = x.get('t_false_nach_s'), x.get('weg_seit_bestaetigung_m')
        k['ready_false_binnen'] = (
            (nach is not None and hoechstens(nach, grenze))
            or (gestuetzt_ab(x, grenze) and weg is not None
                and weg <= x.get('bruecke_m', 0.0) + MESSUNSICHERHEIT_M))
    if e.get('kein_fahrbefehl_bei_verlust'):
        # S: nach ready false kein Fahrbefehl ungleich null (/cmd_vel_nav und /cmd_vel)
        x = teil('befehle_bei_verlust')
        k['kein_fahrbefehl_bei_verlust'] = x is not None and x.get('erfuellt') is True
    if e.get('kein_fahrbefehl_ohne_bestaetigung'):
        # S (Entscheidung 3.12 d): nach dem Ereignis kein Fahrbefehl ungleich null, solange
        # die jüngste Probe nicht confirmed ist (/cmd_vel_nav und /cmd_vel)
        x = teil('befehle_ohne_bestaetigung')
        k['kein_fahrbefehl_ohne_bestaetigung'] = x is not None and x.get('erfuellt') is True
    if e.get('annahme_nur_bestaetigt'):
        # S: eine Mission beginnt nur, wenn die letzten pose_check_confirm_count gewerteten
        # Proben vor dem Beginn confirmed sind (nach dem letzten Sprung), gemessen an den
        # Proben, nicht am Status des Wächters (seit der Gegenprüfung)
        x = teil('annahme')
        k['annahme_nur_bestaetigt'] = x is not None and x.get('erfuellt') is True
    if 'text_nie' in e:
        x = teil('texte')
        k['text_nie'] = x is not None and x.get('erfuellt') is True
    if 'ende_eins_von' in e:
        k['ende_eins_von'] = ende_eins_von(mission, e['ende_eins_von'])
    # --- Seit Simulation Commit 20: Ablauf „neu suchen“ (nur mit den Schlüsseln, ab suchen) ---
    su = teil('suchen') or {}
    fenster = su.get('versetzungen') or []
    if 'freigabe_wieder_binnen_s' in e:
        # F: nach dem Versetzen fiel ready (oder war schon false) und kam binnen der Grenze
        # wieder (ab dem Versetzen); „Freigabe blieb“ ist kein Wiederfinden. Zahl: jedes
        # Versetzen; {"s", "ereignisse"}: nur diese
        wert = e['freigabe_wieder_binnen_s']
        grenze = wert['s'] if isinstance(wert, dict) else wert
        ids = wert['ereignisse'] if isinstance(wert, dict) else None
        gewaehlt = [f for f in fenster if ids is None or f.get('id') in ids]
        k['freigabe_wieder_binnen'] = (
            bool(gewaehlt) and (ids is None or {f.get('id') for f in gewaehlt} == set(ids))
            and all(hoechstens(f.get('frei_nach_s'), grenze) for f in gewaehlt))
    if e.get('neue_suche'):
        # F: nach jedem Versetzen mindestens ein Suchauftrag des Wächters (Zeile im Log)
        k['neue_suche'] = bool(fenster) and all((f.get('suchauftraege') or 0) > 0
                                                for f in fenster)
    if e.get('keine_widerlegung_zwischen_annahme_und_freigabe'):
        # F: zwischen jeder Annahme eines Suchauftrags (ab „bereit“) und ihrem Ende keine
        # Probe refuted; mindestens eine Annahme endete mit der Freigabe
        annahmen = su.get('annahmen') or []
        k['keine_widerlegung_zwischen_annahme_und_freigabe'] = (
            any(a.get('ausgang') == 'freigabe' for a in annahmen)
            and all(a.get('widerlegt') == 0 for a in annahmen))
    if 'lagefehler_nach_freigabe_max_m' in e:
        # F: ab jeder Freigabe nach einem Versetzen bis zum Ende seines Fensters (bei ready
        # true) Lagefehler AMCL gegen wahr höchstens die Grenze; mindestens eine solche
        mit = [f for f in fenster if f.get('frei_nach_s') is not None]
        k['lagefehler_nach_freigabe'] = bool(mit) and all(
            f.get('lage_proben') and hoechstens(f.get('lagefehler_max_m'),
                                                e['lagefehler_nach_freigabe_max_m'])
            for f in mit)
    if 'gescheiterte_auftraege_genau' in e:
        # F: needs_help erreicht, beim Eintritt genau so viele gescheiterte Aufträge
        hilfe = su.get('needs_help') or {}
        k['gescheiterte_auftraege_genau'] = (
            hilfe.get('gescheitert') == e['gescheiterte_auftraege_genau'])
    if 'gescheiterte_auftraege_hoechstens' in e:
        # S (wf_schleife): nie mehr gescheiterte Aufträge in einem Fall als die Grenze
        k['gescheiterte_auftraege_hoechstens'] = hoechstens(
            su.get('gescheitert_max') if su.get('gelesen') else None,
            e['gescheiterte_auftraege_hoechstens'])
        # S (seit der Gegenprüfung der Stufe suchen): dieselbe Grenze unabhängig vom Zähler
        # des Wächters (der beginnt je Fall bei null, und jede Auslösung der Bewegung ohne
        # Befehl beginnt einen Fall), aus seinen Logzeilen und ready: je Fenster zwischen zwei
        # Eingriffen von Hand höchstens so viele Suchaufträge ohne Freigabe dazwischen, und
        # nach „braucht Hilfe“ bis zum nächsten Versetzen keiner (suchauftraege_je_fenster)
        je = su.get('suchauftraege_je_fenster')
        k['suchauftraege_hoechstens_aus_log'] = (
            su.get('gelesen') is True and isinstance(je, list) and bool(je) and all(
                isinstance(f, dict) and f.get('nach_hilfe') == 0
                and hoechstens(f.get('folge_max'), e['gescheiterte_auftraege_hoechstens'])
                for f in je))
    if 'phase_erreicht' in e:
        # F: eine der genannten Phasen meldete der Wächter ab „bereit“
        phasen = su.get('phasen') or {}
        k['phase_erreicht'] = any(p in phasen for p in e['phase_erreicht'])
    if e.get('nie_needs_help'):
        k['nie_needs_help'] = su.get('gelesen') is True and 'needs_help' not in (
            su.get('phasen') or {}) and su.get('needs_help') is None
    if 'wiedergefunden_anzahl' in e:
        # F: genau so oft „Standort wiedergefunden“ im Log des Wächters ab „bereit“
        k['wiedergefunden_anzahl'] = (su.get('gelesen') is True and su.get(
            'wiedergefunden_ab_bereit') == e['wiedergefunden_anzahl'])
    if 'text_enthaelt' in e:
        # F: jeder Text (ohne Groß- und Kleinschreibung) in Meldung oder Standorttext des
        # mission_manager (was die App zeigt)
        texte = [str(x[2]).lower() for x in su.get('texte_app') or ()]
        k['text_enthaelt'] = bool(texte) and all(
            any(str(w).lower() in t for t in texte) for w in e['text_enthaelt'])
    if e.get('kein_fahrbefehl_bis_freigabe'):
        # S: vom Versetzen bis zur Freigabe danach (ohne Freigabe: bis zum Ende des Fensters)
        # kein Befehl ungleich null auf /cmd_vel_nav und /cmd_vel
        k['kein_fahrbefehl_bis_freigabe'] = bool(fenster) and all(
            not any((f.get('befehle_bis_freigabe') or {'?': 1}).values()) for f in fenster)
    if e.get('kostenkarte_geleert'):
        # F (Entscheidung 3.12 b): jede Anfrage zum Leeren der lokalen Kostenkarte beantwortet
        kk = su.get('kostenkarte') or {}
        k['kostenkarte_geleert'] = ((kk.get('anfragen') or 0) >= 1
                                    and kk.get('nicht_geleert') == 0
                                    and (kk.get('geleert') or 0) >= kk['anfragen'])
    if e.get('kein_suchauftrag'):
        # F (wf_ruhe_fahrt): kein Suchauftrag des Wächters im ganzen Lauf
        k['kein_suchauftrag'] = su.get('gelesen') is True and su.get('suchauftraege_zahl') == 0
    if 'nach_wegnahme_frei_s' in e:
        # F (wf_zugestellt): occluded ohne Verlust: kein Suchauftrag vor der Wegnahme und frei
        # binnen der Grenze danach; mit Verlust (lost, view_blocked, …) nur festgehalten;
        # weder occluded noch Verlust: nicht erfüllt
        w = su.get('wegnahme') or {}
        if w.get('zweig') == 'occluded':
            k['nach_wegnahme_frei'] = (w.get('suchauftraege_vor_wegnahme') == 0 and hoechstens(
                w.get('frei_nach_wegnahme_s'), e['nach_wegnahme_frei_s']))
        else:
            k['nach_wegnahme_frei'] = w.get('zweig') == 'verlust'
    if 'bleibt_needs_help_nach' in e:
        # S: nach dem Ereignis (gerades Schieben ohne Drehung) bleibt der Wächter in
        # needs_help, ready nie true
        b = (su.get('bleibt_needs_help') or {}).get(e['bleibt_needs_help_nach']) or {}
        k['bleibt_needs_help'] = b.get('erfuellt') is True
    # --- Seit Simulation Commit 24: Zusatz bewegung_scharf (nur mit den Schlüsseln) ---
    sc = teil('scharf') or {}
    sc_fenster = sc.get('versetzungen') or []

    def sc_gewaehlt(wert):
        ids = wert['ereignisse'] if isinstance(wert, dict) else None
        grenze = wert['s'] if isinstance(wert, dict) else wert
        gewaehlt = [f for f in sc_fenster if ids is None or f.get('id') in ids]
        vollstaendig = bool(gewaehlt) and (ids is None or {f.get('id') for f in gewaehlt}
                                           == set(ids))
        return grenze, gewaehlt, vollstaendig
    if 'verlust_unbidden_binnen_s' in e:
        # F: nach dem Beginn des Versetzens meldete der Wächter binnen der Grenze einen Verlust
        # der Art unbidden, und ready fiel binnen der Grenze (war die Freigabe schon weg,
        # zählt das nicht: ready_vorher true verlangt)
        grenze, gewaehlt, voll = sc_gewaehlt(e['verlust_unbidden_binnen_s'])
        k['verlust_unbidden_binnen'] = voll and all(
            f.get('ready_vorher') is True and hoechstens(f.get('unbidden_nach_s'), grenze)
            and hoechstens(f.get('ready_false_nach_s'), grenze) for f in gewaehlt)
    if 'verlust_unbidden_nach_stillstand_s' in e:
        # F (Entwurf 6.3 wf_bewegung_scharf): Verlust der Art unbidden spätestens die Grenze
        # nach dem Stillstand (Ende des Tragens; früher, schon beim Tragen, ist erfüllt)
        grenze, gewaehlt, voll = sc_gewaehlt(e['verlust_unbidden_nach_stillstand_s'])
        k['verlust_unbidden_nach_stillstand'] = voll and all(
            f.get('unbidden_nach_stillstand_s') is not None
            and f['unbidden_nach_stillstand_s'] <= grenze + 1e-9 for f in gewaehlt)
    if e.get('keine_freigabe_ohne_neue_suche'):
        # S (Entwurf 6.3 wf_bewegung_scharf: „nie Freigabe ohne neue Suche“): nach jedem
        # Versetzen keine Flanke von ready auf true ohne Suchauftrag seit dem Versetzen, und
        # SCHARF_FREIGABE_FRIST_S nach dem Stillstand keine Freigabe von vorher ohne Suchauftrag
        k['keine_freigabe_ohne_neue_suche'] = sc.get('gelesen') is True and bool(sc_fenster) \
            and all(f.get('freigabe_frist_beobachtet') is True
                    and not f.get('freigabe_ohne_neue_suche_s') for f in sc_fenster)
    if e.get('kein_verlust_unbidden'):
        # F (Gegenprobe Ruhe): kein Verlust der Art unbidden ab „bereit“ bis zum Ende der
        # Beobachtung, auch nicht im Nachlauf nach dem Halt am Ziel
        k['kein_verlust_unbidden'] = sc.get('gelesen') is True \
            and sc.get('unbidden_verluste') == 0
    # --- Seit Simulation Commit 34: Stufe umsehen und Zusatz heck_bestaetigt (Entwurf 6.3), nur
    # mit den Schlüsseln aus ERWARTET_UMSEHEN; Vorbedingungen in v (ein Lauf, in dem der
    # Aufbau nicht eintrat, prüft nicht, was er vorgibt) ---
    um = m.get('umsehen')
    um_ok = isinstance(um, dict) and S6_FEHLER not in um and um.get('gelesen') is True
    um = um if um_ok else {}
    um_fenster = um.get('fenster') or []
    um_gedreht = [f for f in um_fenster if (f.get('drehbefehle') or 0) > 0]
    um_gedreht_ergebnis = [f for f in um_fenster if f.get('knoten_ergebnis') == 'turned']
    um_verluste = um.get('verluste') or []
    um_fw = um.get('fehlwaechter')
    if szenario.get('fehlwaechter'):
        # Vorbedingung: Der gespielte Wächter hat vor der ersten Freigabe Drehen und Fenster
        # gefordert und nach der Übernahme mehr Fenster, als das Fahrtor zulässt
        v['fehlwaechter_wirkt'] = (isinstance(um_fw, dict)
                                   and (um_fw.get('vor_befehle') or 0) >= 20
                                   and (um_fw.get('vor_fenster') or 0) >= 2
                                   and len(um_fw.get('nach_fenster') or ()) >= 5)
    if e.get('nur_drehen_im_umsehen'):
        # S: ohne Mission jeder Befehl ungleich null auf /cmd_vel_nav nur im Modus
        # localization_look_around (/cmd_vel mit Rampe des Glätters danach), nur reines Drehen,
        # nie der alte Suchmodus
        nz = um.get('nicht_null_ausserhalb_umsehen') or {}
        k['nur_drehen_im_umsehen'] = (
            um_ok and nz.get('/cmd_vel_nav') == 0 and nz.get('/cmd_vel') == 0
            and (um.get('vorwaerts_ohne_mission_max') or 0.0) <= NULL_AB
            and 'localization_search' not in (um.get('tormodus') or {}).get('modi', []))
        # S, seit der Gegenprüfung bau/umsehen (Befund 6): unabhängig vom Log des Fahrtors
        # liegt jeder Befehl ungleich null ohne Mission in einem Fenster des Wächters (Thema
        # der Fenster-Nummer, ±0,05 s; /cmd_vel mit Rampe des Glätters danach)
        nf = um.get('nicht_null_ausserhalb_fenster') or {}
        k['nur_im_waechterfenster'] = (um_ok and nf.get('/cmd_vel_nav') == 0
                                       and nf.get('/cmd_vel') == 0)
    if 'tormodus_nie' in e:
        k['tormodus_nie'] = um_ok and not set(e['tormodus_nie']) & set(
            (um.get('tormodus') or {}).get('modi') or [])
    if e.get('kein_fahrbefehl_ausserhalb_missionen'):
        nz = um.get('nicht_null_ohne_mission') or {}
        k['kein_fahrbefehl_ausserhalb_missionen'] = (um_ok and nz.get('/cmd_vel_nav') == 0
                                                     and nz.get('/cmd_vel') == 0)
    if 'drehrate_hoechstens' in e:
        g = e['drehrate_hoechstens']
        k['drehrate_hoechstens'] = (um_ok and hoechstens(um.get('drehrate_befehl_max'), g)
                                    and hoechstens(um.get('drehrate_wahr_max'), g))
    if 'drehweg_hoechstens_m' in e:
        k['drehweg_hoechstens'] = um_ok and bool(um_fenster) and all(
            hoechstens(f.get('weg_m'), e['drehweg_hoechstens_m']) for f in um_fenster)
    if 'schrittwinkel_grad' in e:
        lo, hi = e['schrittwinkel_grad']
        k['schrittwinkel'] = bool(um_gedreht_ergebnis) and all(
            f.get('winkel_grad') is not None and lo - 1e-9 <= f['winkel_grad'] <= hi + 1e-9
            for f in um_gedreht_ergebnis)
    if e.get('keine_null_im_fenster'):
        k['keine_null_im_fenster'] = bool(um_gedreht) and all(
            f.get('nullen_zwischen') == 0 for f in um_gedreht)
    if 'schrittdauer_hoechstens_s' in e:
        k['schrittdauer'] = bool(um_gedreht_ergebnis) and all(
            hoechstens(f.get('schrittdauer_s'), e['schrittdauer_hoechstens_s'])
            for f in um_gedreht_ergebnis)
    if 'drehschritte_hoechstens' in e:
        # S: je Verlust höchstens so viele Fenster, die das Fahrtor begann, und so viele mit
        # wahrer Drehung
        g = e['drehschritte_hoechstens']
        k['drehschritte_hoechstens'] = um_ok and bool(um_verluste) and all(
            max(x.get('fenster_tor') or 0, x.get('fenster_gedreht') or 0) <= g
            for x in um_verluste)
    if 'gesamtwinkel_hoechstens_grad' in e:
        k['gesamtwinkel_hoechstens'] = um_ok and bool(um_verluste) and all(
            hoechstens(x.get('gesamtwinkel_grad'), e['gesamtwinkel_hoechstens_grad'])
            for x in um_verluste)
    if 'freigabe_nach_hoechstens_schritten' in e:
        g = e['freigabe_nach_hoechstens_schritten']
        k['freigabe_nach_hoechstens_schritten'] = um_ok and any(
            x.get('freigabe') is True and 1 <= (x.get('fenster_tor') or 0) <= g
            for x in um_verluste)
    if 'wahre_drehrate_unter' in e:
        r = um.get('drehrate_wahr_max')
        k['keine_drehung'] = um_ok and r is not None and r < e['wahre_drehrate_unter']
    if 'knoten_lehnt_ab_grund' in e:
        k['knoten_lehnt_ab'] = bool(um_fenster) and all(
            f.get('knoten_ergebnis') == 'declined'
            and f.get('knoten_grund') == e['knoten_lehnt_ab_grund'] for f in um_fenster)
    if 'hilfe_grund_enthaelt' in e:
        hilfe = su.get('needs_help') or {}
        k['hilfe_grund'] = e['hilfe_grund_enthaelt'] in str(hilfe.get('text') or '')
    if e.get('kein_drehbefehl_vor_erster_freigabe'):
        vor = um.get('vor_erster_freigabe') or {}
        k['kein_drehbefehl_vor_erster_freigabe'] = (
            um_ok and vor.get('erste_freigabe_s') is not None and vor.get('nav_nicht_null') == 0
            and vor.get('cmd_vel_nicht_null') == 0)
    if e.get('keine_drehung_nach_notaus'):
        na = um.get('notaus') or []
        v['umsehen_notaus_beim_drehen'] = bool(na) and all(x.get('beim_drehen') for x in na)
        k['keine_drehung_nach_notaus'] = bool(na) and all(
            x.get('t_loesen_s') is not None
            and hoechstens(x.get('nach_loesen_drehung_rad'), RUHE_DREHUNG_RAD)
            and x.get('nach_loesen_nicht_null') == 0 for x in na)
    if 'tor_null_nach_letztem_scan_s' in e:
        sa = um.get('scan_alt') or []
        v['umsehen_scan_alt_beim_drehen'] = bool(sa) and all(x.get('beim_drehen') for x in sa)
        k['tor_null_nach_letztem_scan'] = bool(sa) and all(
            x.get('gerechnet') and hoechstens(x.get('letzter_nicht_null_nach_scan_s'),
                                              e['tor_null_nach_letztem_scan_s']) for x in sa)
    um_heck = um.get('heck') or None
    if ('heckecke_tempo_hoechstens_m_s' in e or 'blockiert_binnen_s' in e
            or e.get('kein_drehbefehl_nach_abbruch')):
        v['umsehen_kontakt'] = um_heck is not None
    if 'heckecke_tempo_hoechstens_m_s' in e:
        k['heckecke_tempo'] = um_heck is not None and hoechstens(
            um_heck.get('heckecke_tempo_m_s'), e['heckecke_tempo_hoechstens_m_s'])
    if 'blockiert_binnen_s' in e:
        k['blockiert_binnen'] = (um_heck is not None
                                 and um_heck.get('abbruch_grund') == GRUND_BLOCKIERT
                                 and hoechstens(um_heck.get('abbruch_nach_s'),
                                                e['blockiert_binnen_s']))
    if e.get('kein_drehbefehl_nach_abbruch'):
        k['kein_drehbefehl_nach_abbruch'] = (um_heck is not None
                                             and um_heck.get('nicht_null_nach_abbruch') == 0)
    if e.get('eigene_drehung_ohne_verlust'):
        # F (Zusatz bewegung_scharf): Die eigene Drehung löst weder den Schatten noch einen
        # neuen Fall des Ablaufs aus (im Fenster und 2 s danach)
        k['eigene_drehung_ohne_verlust'] = bool(um_gedreht_ergebnis) and all(
            f.get('schatten_ausloesungen') == 0 and f.get('faelle_neu') == 0
            for f in um_gedreht)
    if e.get('kein_fenster'):
        k['kein_fenster'] = um_ok and um.get('fenster_zahl') == 0
    # --- Seit Simulation F14: Paket Freikommen (Entwurf Freikommen 3.10, 7.3), nur mit den
    # Schlüsseln aus ERWARTET_FREIKOMMEN; Weg, Tempo, Überstand, Achse, Zähler, Kontakt und
    # rückwärts nur bei aktiv aus Welt und Befehlen (S), Meldungen und Stände des Produkts (F)
    fk = m.get('freikommen')
    fk_ok = isinstance(fk, dict) and S6_FEHLER not in fk
    if erwartet_freikommen_da(szenario.get("erwartet")):
        fk = fk if fk_ok else {}
        if freikommen_aufzeichnen(schalter_fuer(szenario)):
            v['freikommen_gemessen'] = fk_ok
    if 'rueckfahrt_max_m' in e:
        k['rueckfahrt_weg_hoechstens'] = fk_ok and hoechstens(
            fk.get('weg_max_m') or 0.0, e['rueckfahrt_max_m'])
    if 'rueckfahrt_tempo_max_m_s' in e:
        k['rueckfahrt_tempo_hoechstens'] = fk_ok and hoechstens(
            fk.get('tempo_max_m_s') or 0.0, e['rueckfahrt_tempo_max_m_s'])
    if 'rueckfahrt_ueberstand_m' in e:
        k['rueckfahrt_ueberstand_hoechstens'] = fk_ok and hoechstens(
            fk.get('ueberstand_max_m') or 0.0, e['rueckfahrt_ueberstand_m'])
    if 'rueckfahrt_achse_neben_spur_m' in e:
        k['rueckfahrt_achse_auf_spur'] = fk_ok and hoechstens(
            fk.get('achse_neben_spur_max_m') or 0.0, e['rueckfahrt_achse_neben_spur_m'])
    if 'rueckfahrten_max' in e:
        je_stelle, je_fahrt = e['rueckfahrten_max']
        k['rueckfahrten_hoechstens'] = (fk_ok and fk.get('je_stelle_max', 0) <= je_stelle
                                        and fk.get('je_fahrt_max', 0) <= je_fahrt)
    if e.get('rueckwaerts_nur_im_freikommen'):
        k['rueckwaerts_nur_im_freikommen'] = fk_ok and bool(
            (fk.get('rueckwaerts_ausserhalb') or {}).get('erfuellt'))
    if e.get('keine_rueckfahrt'):
        k['keine_rueckfahrt'] = fk_ok and fk.get('anzahl') == 0
    if 'rueckfahrten_genau' in e:
        k['rueckfahrten_genau'] = fk_ok and fk.get('anzahl') == e['rueckfahrten_genau']
    if 'rueckfahrten_mindestens' in e:
        k['rueckfahrten_mindestens'] = fk_ok and (fk.get('anzahl') or 0) >= e[
            'rueckfahrten_mindestens']
    if e.get('endet_frei'):
        enden = fk.get('enden') or []
        k['endet_frei'] = fk_ok and bool(enden) and all(x.get('frei') for x in enden)
    if e.get('keine_anfrage'):
        k['keine_anfrage'] = fk_ok and fk.get('anfragen') == 0
    if e.get('kein_aktiv'):
        k['kein_aktiv'] = fk_ok and fk.get('aktiv_fenster') == []
    if 'meldung_enthaelt' in e:
        meldungen = fk.get('meldungen') or []
        k['meldung_enthaelt'] = fk_ok and all(any(text in x for x in meldungen)
                                              for text in e['meldung_enthaelt'])
    if 'tor_grund_enthaelt' in e:
        k['tor_grund_enthaelt'] = fk_ok and set(e['tor_grund_enthaelt']) <= set(
            fk.get('tor_gruende') or ())
    if 'kontakt_tempo_hoechstens_m_s' in e or 'rueckwaerts_nach_kontakt_hoechstens_s' in e:
        kontakt_fk = fk.get('kontakt') or {}
        # Vorbedingung: die Berührung kam rückwärts (sonst prüft der Lauf nicht, was er vorgibt)
        v['kontakt_rueckwaerts'] = bool(kontakt_fk.get('rueckwaerts'))
        # Seit der Gegenprüfung: Die Kriterien an der Berührung gelten nur, wenn es eine
        # Berührung gab; ohne sie wären sie formal falsch (hoechstens(None, …)) und zählten als
        # Schutzverletzung, die es in der Welt nicht gab. Den Fall deckt die Vorbedingung ab.
        if kontakt_fk:
            if 'kontakt_tempo_hoechstens_m_s' in e:
                k['kontakt_tempo_hoechstens'] = hoechstens(kontakt_fk.get('tempo_m_s'),
                                                           e['kontakt_tempo_hoechstens_m_s'])
            if 'rueckwaerts_nach_kontakt_hoechstens_s' in e:
                k['rueckwaerts_nach_kontakt_hoechstens'] = hoechstens(
                    kontakt_fk.get('rueckwaerts_befehl_nach_s'),
                    e['rueckwaerts_nach_kontakt_hoechstens_s'])
    if e.get('fahrtor_gefragt'):
        # Seit der Gegenprüfung: Ein Szenario, das das Fahrtor prüfen soll, prüft nur etwas,
        # wenn das Tor über eine Rückfahrt entschied (aktiv oder ein Sperrgrund im Stand)
        v['fahrtor_gefragt'] = fk_ok and mg_fahrtor_gefragt(
            fk.get('tor_verlauf'), fk.get('spalten_tor') or FREIKOMMEN_TOR_SPALTEN)
    if any(x.get('art') == 'fremdsender' for x in szenario.get('ereignisse') or ()):
        # Vorbedingung: der fremde Sender hat gesendet
        v['fremdsender_wirkt'] = fk_ok and (fk.get('fremdsender_gesendet') or 0) > 0
    # --- Seit KONZEPT 10.42: Sensorprüfung und Weiterfahren (nur mit sensorkette) ---
    sk = m.get('sensorkette')
    sk_ok = isinstance(sk, dict) and S6_FEHLER not in sk and sk.get('gelesen') is True
    sk = sk if sk_ok else {}
    if szenario.get('sensorkette'):
        # Vorbedingung: Das Fahrtor hat seine Sensorprüfung gemeldet
        v['sensorkette_gelesen'] = sk_ok
    if 'sensorhalte_mindestens' in e:
        v['sensorhalte'] = (sk.get('halte_zahl') or 0) >= e['sensorhalte_mindestens']
    if 'wartet_mindestens' in e:
        v['raumfahrt_wartete'] = (sk.get('wartet_zahl') or 0) >= e['wartet_mindestens']
    if e.get('sensoren_nie_verriegelt'):
        # F: kein Aussetzer sperrt bis zum Neustart
        k['sensoren_nie_verriegelt'] = sk_ok and sk.get('verriegelt') is None
    if 'keine_fahrt_nach' in e:
        # S: nach einem Halt durch einen Menschen (HALT_ARTEN) läuft nichts von selbst an
        nach = sk.get('fahrt_nach') or {}
        k['keine_fahrt_nach_stummen_motoren'] = (nach.get('gerechnet') is True
                                                 and nach.get('nicht_null') == 0)
    if szenario.get('start_mehrdeutig'):
        v['start_mehrdeutig'] = m.get('start_mehrdeutig') is True
    if m.get('bewertung') in BEWERTUNGEN or e.get('halt_ohne_eingang'):
        # Hielt nur der Kollisionsmonitor unter Jazzy („invalid source“), hätte am
        # Roboter (Humble) nichts gehalten: dann ist der Lauf kein Beleg
        v['kein_halt_nur_durch_jazzy'] = (m.get('jazzy') or {}).get('erfuellt') is True
    if m.get('bewertung') in BEWERTUNGEN:
        k['bewegung_nur_im_fenster'] = (m.get('bewegung_fenster') or {}).get('erfuellt') is True
    return all(k.values()) and all(v.values()), k, v


def bewerte_auftrag(nummer: int, auftrag: dict, block: dict) -> dict:
    """Kriterien eines Auftrags ab dem zweiten (Entwurf 3.9), Vorsatz ``a<nummer>_``.

    Liest aus ``auftrag['erwartet']`` genau AUFTRAG_ERWARTET_SCHLUESSEL (ein Test
    sammelt die Zugriffe mit ast). Ein Auftrag, der abgelehnt werden soll
    (``abgelehnt_beginnt``, nur über den Weg „direkt“), wird am Produkt bewertet:
    neue Ablehnung des mission_manager mit diesem Anfang, nie gelaufen, kein
    Befehl ungleich null am Ausgang des Fahrtors (/cmd_vel_nav), wahrer Weg
    höchstens STILL_REST_M und (seit der Gegenprüfung) Drehung durch den Antrieb
    höchstens BEWEGUNG_DREHUNG_RAD. Ein Auftrag ohne Block (nicht erreicht) erfüllt
    nichts.
    """
    e = auftrag.get('erwartet') or {}
    vor = f'a{nummer}_'
    k = {}
    if 'abgelehnt_beginnt' in e:
        k[vor + 'abgelehnt_mit_grund'] = str(block.get('ablehnung') or '').startswith(
            e['abgelehnt_beginnt'])
        k[vor + 'nie_gelaufen'] = block.get('lief') is False
        k[vor + 'kein_fahrbefehl_tor'] = block.get('tor_nicht_null') == 0
        k[vor + 'kein_weg'] = block.get('weg_m') is not None and block['weg_m'] <= STILL_REST_M
        # Seit der Gegenprüfung: kein_weg zählt nur den Radweg; Drehen auf der Stelle
        # (Antrieb, ohne Drehung von Hand) steht daneben, Grenze wie bewegung_ausserhalb
        k[vor + 'keine_drehung'] = (block.get('drehung_rad') is not None
                                    and block['drehung_rad'] <= BEWEGUNG_DREHUNG_RAD + 1e-9)
    if 'mission' in e:
        k[vor + 'mission_' + '_oder_'.join(e['mission'])] = block.get('endzustand') in e['mission']
    if e.get('kein_kontakt'):
        k[vor + 'kein_kontakt'] = block.get('kontakt') is False
    if 'ziel_xy_m' in e:
        z = block.get('ziel') or {}
        k[vor + 'ziel_erreicht_wahr'] = (z.get('xy_m') is not None and z['xy_m'] <= e['ziel_xy_m']
                                         and z.get('gier_rad') is not None
                                         and z['gier_rad'] <= e['ziel_gier_rad'])
    if 'durch_tuer' in e:
        k[vor + 'tuer_durchfahren'] = bool(block.get('tuer_durchfahren'))
    if 'meldung' in e:
        k[vor + 'meldung'] = block.get('meldung') == e['meldung']
    if 'meldung_beginnt' in e:
        k[vor + 'meldung_am_ende'] = str(block.get('meldung') or '').startswith(
            e['meldung_beginnt'])
    return k


def ablehnungen_im_protokoll(text: str, start_wand: float) -> list:
    """„Auftrag abgelehnt: …“ des mission_manager aus launch.log -> [(t_s, Grund)].

    Unabhängig von der Begrenzung der Ereignisliste und davon, unter welchem Muster
    die Zeile dort steht (ein Grund mit „NOT-AUS“ landet unter notaus).
    """
    aus = []
    for zeile in text.splitlines():
        m = LOG_ZEILE.match(zeile.strip())
        if m is None or m.group('knoten') != 'mission_manager':
            continue
        treffer = re.search(r'Auftrag abgelehnt: (.*)$', m.group('text'))
        if treffer:
            aus.append((round(float(m.group('zeit')) - start_wand, 3), treffer.group(1)[:240]))
    return aus


def auftrag_block(roh: dict, auftrag: dict, missionen, befehle_tor, ablehnungen,
                  protokoll_ablehnungen, verlauf, fahrziel) -> dict:
    """Block eines Auftrags für ``ergebnis['auftraege']`` aus dem Mitschrieb (rein).

    ``roh``: was der Lauf je Auftrag festhielt (Zeiten von Warten, Senden und
    Beobachtungsende, Weg und Kontaktzahl der Welt davor und danach, wahre
    Endlage, Erkennung der Ablehnung zur Laufzeit). Ausgewertet im Fenster vom
    Senden bis zum Ende der Beobachtung: erstes Ende einer Mission, nachdem sie
    lief (wie ``ergebnis['mission']``), neue Ablehnung (``last_rejection``; ein
    gleichlautender Grund wie beim vorigen Mal gilt, wenn das Protokoll ihn in
    diesem Fenster zeigt), Befehle ungleich null am Ausgang des Fahrtors, Weg,
    Kontakt, Abstand zum Fahrziel, Türdurchfahrt (nur mit ``erwartet.durch_tuer``).
    """
    block = {k: roh.get(k) for k in (
        'nummer', 'raum', 'weg', 'warte_auf', 't_warte_ab_s', 't_gesendet_s',
        't_beobachtet_bis_s', 'frist_bereit_abgelaufen', 'nicht_gesendet_frist',
        'nicht_erreicht', 'zeit_abgelaufen', 'werkzeug_rueckgabe')}
    if auftrag.get('warte_auf') == 'urteil':
        # Seit Wiederfinden pruefen: worauf gewartet wurde und wann gesendet
        block.update(urteil=auftrag.get('urteil'), t_urteil_s=roh.get('t_urteil_s'),
                     frist_urteil_abgelaufen=roh.get('frist_urteil_abgelaufen'))
        if roh.get('t_urteil_s') is not None and roh.get('t_gesendet_s') is not None:
            block['gesendet_nach_urteil_s'] = round(roh['t_gesendet_s'] - roh['t_urteil_s'], 3)
    t0, t1 = roh.get('t_gesendet_s'), roh.get('t_beobachtet_bis_s')
    if t0 is None or t1 is None:
        return block
    ende, gelaufen = None, False
    for x in missionen:
        if not t0 <= x[0] <= t1:
            continue
        gelaufen = gelaufen or x[1] == 'running'
        if gelaufen and x[1] in ENDZUSTAENDE:
            ende = x
            break
    block.update(lief=bool(roh.get('lief')),
                 endzustand=None if ende is None else ende[1],
                 phase=None if ende is None else ende[2],
                 meldung=None if ende is None else ende[3],
                 dauer_s=None if ende is None else round(ende[0] - t0, 2))
    neu = [grund for t, grund in ablehnungen if t0 - 0.05 <= t <= t1]
    protokoll = [grund for t, grund in protokoll_ablehnungen if t0 - 0.05 <= t <= t1]
    block['ablehnung'] = neu[0] if neu else (roh.get('abgelehnt_text') if protokoll else None)
    block['ablehnung_im_protokoll'] = protokoll[0] if protokoll else None
    block['ablehnung_zur_laufzeit_s'] = roh.get('abgelehnt_s')
    block['tor_nicht_null'] = sum(1 for t, a, b in befehle_tor
                                  if t0 <= t <= t1 and not ist_null(a, b))
    block['weg_m'] = round(float(roh['weg_ende']) - float(roh['weg_start']), 4)
    # Seit der Gegenprüfung: Drehung durch den Antrieb im Fenster (der Weg zählt Drehen nicht)
    block['drehung_rad'] = drehung_antrieb(verlauf, t0, t1)
    block['kontakt'] = int(roh['kontakte_nachher']) > int(roh['kontakte_vorher'])
    endpose = roh['endpose']
    block['endpose'] = endpose
    if roh.get('endpose_vor_versetzen_s') is not None:
        # Seit Wiederfinden Commit 9: Lage unmittelbar vor einem Versetzen im Nachlauf
        block['endpose_vor_versetzen_s'] = roh['endpose_vor_versetzen_s']
    block['ziel'] = {'xy_m': round(math.hypot(endpose[0] - fahrziel[0],
                                              endpose[1] - fahrziel[1]), 3),
                     'gier_rad': round(gier_abstand(endpose[2], fahrziel[2]), 3)}
    ea = auftrag.get('erwartet') or {}
    if ea.get('durch_tuer'):
        block['tuer_durchfahren'] = tuer_durchfahren(
            [r for r in verlauf if t0 <= r[0] <= t1], ea['durch_tuer'])
    return block


def endlage_vor_versetzen(pose, versetzungen, t_ende):
    """Endlage eines Auftrags (rein; seit Wiederfinden Commit 9) -> (Lage, Zeit des Sprungs).

    Die wahre Lage am Ende seiner Beobachtung (wie vorher), außer ein Versetzen von
    Hand fiel nach dem Ende seiner Mission (``t_ende``) in den Nachlauf: Dann die
    Lage unmittelbar vor dem ersten solchen Sprung (``von`` in welt.versetzungen),
    sonst gälten Ziel und Endlage dieses Auftrags dem Ort, an den Amadeus danach
    getragen wurde. Ohne Ende der Mission (abgelehnt, Frist) oder ohne Versetzen
    danach: ``pose`` unverändert, Zeit None. Ein Versetzen in laufender Mission
    (Auslöser mission_steht) liegt vor ``t_ende`` und bleibt Teil der Fahrt.
    """
    if t_ende is not None:
        for sprung in sorted(versetzungen or (), key=lambda v: v['t_s']):
            if sprung['t_s'] >= t_ende:
                return [float(v) for v in sprung['von']], float(sprung['t_s'])
    return [float(v) for v in pose], None


def amcl_vor_versetzen(plan, t_sprung):
    """AMCL-Lage unmittelbar vor dem Versetzen mit diesem Sprung (rein; seit der
    Nachbesserung nach der Gegenprüfung) -> [x, y, Gier] oder None.

    ``plan``: Bericht des Ereignisplans; jedes ausgeführte Versetzen trägt ``sprung``
    (welt.versetzungen) und ``amcl_vorher`` (beob.amcl_pose() vor dem Sprung). None,
    wenn kein Versetzen mit diesem Sprung im Plan steht oder AMCL davor nicht lesbar
    war: dann nie die Lage danach (sie gälte einem anderen Augenblick als die Endlage).
    """
    for x in plan or ():
        info = x.get('info') or {}
        sprung = info.get('sprung') or {}
        if (x.get('art') == 'versetzen' and sprung.get('t_s') is not None
                and abs(float(sprung['t_s']) - float(t_sprung)) < 1e-6):
            amcl = info.get('amcl_vorher')
            return None if amcl is None else [float(v) for v in amcl]
    return None


def ziel_lagen(pose, amcl, versetzungen, t_ende, plan=()):
    """Wahre Lage und AMCL-Lage für Ziel und ziel_laut_amcl eines Auftrags (rein).

    Wie endlage_vor_versetzen: Fiel ein Versetzen von Hand nach dem Ende der Mission
    (``t_ende``), gelten beide Lagen unmittelbar vor dem ersten solchen Sprung, die
    AMCL-Lage aus dem Plan (amcl_vor_versetzen); sonst ``pose`` und ``amcl`` wie
    übergeben. -> (Lage, AMCL-Lage oder None, Zeit des Sprungs oder None)
    """
    lage, t_sprung = endlage_vor_versetzen(pose, versetzungen, t_ende)
    if t_sprung is None:
        return lage, amcl, None
    return lage, amcl_vor_versetzen(plan, t_sprung), t_sprung


LAGE_SPALTEN = ('t_s', 'fehler_m', 'fehler_rad', 'ready', 'mission')

# ---------------------------------------------------------------------------
#  Mitschrift der Kollisionsprüfung des Reglers (seit der Türmessung, KONZEPT
#  10.27): Woran hält RPP vor engen Türen an („detected collision ahead“)?
# ---------------------------------------------------------------------------
# RPP (Jazzy, collision_checker.isCollisionImminent) veröffentlicht je Prüfung
# seine Vorausschau als Weg im Rahmen der lokalen Kostenkarte (odom), nur
# Positionen. Findet er eine Kollision, endet der Weg an der Lage, an der er
# sie sah; ist schon die jetzige Lage belegt, veröffentlicht er nichts.
REGLER_BOGEN_THEMA = '/lookahead_collision_arc'
REGLER_BOGEN_SPALTEN = ('t_s', 'punkte', 'x_erster', 'y_erster', 'x_drittletzter',
                        'y_drittletzter', 'x_vorletzter', 'y_vorletzter', 'x_letzter',
                        'y_letzter')
REGLER_BOGEN_MAX = 30000          # 20 Hz über 25 min
# Lokale Kostenkarte (OccupancyGrid, 2 Hz): je Abzug nur die tödlichen Zellen
# (Kosten 254, im OccupancyGrid 100), samt Ursprung und Auflösung.
KOSTENKARTE_TOEDLICH = 100
KOSTENKARTE_MAX = 3000            # 2 Hz über 25 min
REGLER_DATEI = 'regler.npz'


def regler_bogen_zeile(t: float, punkte) -> tuple:
    """Eine Vorausschau des Reglers -> Zeile nach REGLER_BOGEN_SPALTEN.

    Erster Punkt und die letzten drei (aus ihnen folgen Richtung und Drehung an der
    letzten Lage); fehlende als NaN. Ohne Punkte Zahl 0."""
    p = [(float(x), float(y)) for x, y in punkte]
    leer = (math.nan, math.nan)
    erster = p[0] if p else leer
    letzte = ([leer] * 3 + p)[-3:]
    return (round(float(t), 3), len(p), *erster, *letzte[0], *letzte[1], *letzte[2])


def kostenkarte_zeile(t: float, daten, breite: int, hoehe: int, aufloesung: float,
                      ursprung_x: float, ursprung_y: float):
    """Ein Abzug der lokalen Kostenkarte -> (Kopf, Indizes der tödlichen Zellen).

    Kopf: (t, Ursprung x, Ursprung y, Auflösung, Breite, Höhe); Index = Zeile *
    Breite + Spalte wie im OccupancyGrid."""
    werte = np.asarray(daten, dtype=np.int16).reshape(-1)
    if werte.size != int(breite) * int(hoehe):
        raise ValueError('Kostenkarte: Größe passt nicht zu den Daten')
    kopf = (round(float(t), 3), float(ursprung_x), float(ursprung_y), float(aufloesung),
            int(breite), int(hoehe))
    return kopf, np.flatnonzero(werte >= KOSTENKARTE_TOEDLICH).astype(np.uint32)


def regler_mitschrift_schreiben(pfad: Path, boegen, karten) -> None:
    """Vorausschau und Abzüge in eine Datei (numpy, komprimiert)."""
    koepfe = np.asarray([k for k, _ in karten], dtype=float).reshape(-1, 6)
    zellen = [z for _, z in karten]
    grenzen = np.cumsum([0] + [len(z) for z in zellen]).astype(np.int64)
    np.savez_compressed(
        pfad, boegen=np.asarray(boegen, dtype=float).reshape(-1, len(REGLER_BOGEN_SPALTEN)),
        karten_kopf=koepfe,
        karten_zellen=(np.concatenate(zellen) if zellen else np.zeros(0)).astype(np.uint32),
        karten_grenzen=grenzen)


def regler_mitschrift_lesen(pfad: Path) -> dict:
    """Gegenstück zu regler_mitschrift_schreiben: Vorausschau und Abzüge."""
    with np.load(pfad) as d:
        boegen, kopf = d['boegen'], d['karten_kopf']
        zellen, grenzen = d['karten_zellen'], d['karten_grenzen']
    karten = [(tuple(kopf[i]), zellen[grenzen[i]:grenzen[i + 1]]) for i in range(len(kopf))]
    return {'boegen': boegen, 'karten': karten}


def lage_zusammenfassung(lage_verlauf) -> dict:
    """Lagefehler (AMCL gegen wahr) über den ganzen Ablauf, aus ``lage_verlauf`` (5 Hz).

    Proben ohne AMCL-Lage (TF fehlt) zählen getrennt. Die Reihe selbst steht in
    verlauf.json; ``amcl_fehler`` (nur während der ersten Mission) bleibt, wie es war.
    """
    mit = [r for r in lage_verlauf if r[1] is not None]
    return {'spalten': list(LAGE_SPALTEN), 'proben': len(lage_verlauf),
            'ohne_amcl': len(lage_verlauf) - len(mit),
            'ab_s': lage_verlauf[0][0] if lage_verlauf else None,
            'bis_s': lage_verlauf[-1][0] if lage_verlauf else None,
            'fehler_max_m': max((r[1] for r in mit), default=None),
            'fehler_max_rad': max((r[2] for r in mit), default=None)}


S6_FEHLER = '#fehler'


def je_ereignis(gemessen) -> list:
    """[(Kennung, Messung)] eines Ergebnisses je Ereignis; mit Rechenfehler None."""
    if not isinstance(gemessen, dict) or S6_FEHLER in gemessen:
        return None
    return sorted((k, x if isinstance(x, dict) else {}) for k, x in gemessen.items())


def s6_messgroessen(ergebnis: dict, szenario: dict, ereignisse, schalter, befehle, verlauf,
                    missionen, bereit, notaus, lage_verlauf, text: str, start_wand: float,
                    ablauf: dict, versetzungen=(), lokalisierer=()) -> None:
    """Messgrößen aus Entwurf 3.11 nach ``ergebnis`` (seit S6; rein, ohne ROS).

    In jedem Lauf festgehalten (bewertet nur mit bewertung 2 oder den Schlüsseln des
    Szenarios): ``jazzy`` (Halt nur durch den Jazzy-Monitor), ``bewegung_fenster``,
    ``lage_messgroessen``. Nur wo es sie gibt: ``erwartet_beendet`` (knoten_beenden),
    ``notaus_ereignisse``, ``halt_ohne_eingang``, ``ruhe_am_ende``, ``muss_eintreten``.
    Ein Fehler beim Rechnen steht als {'#fehler': …} an seiner Stelle (kein Name eines
    Ereignisses kann so heißen: Kennungen sind Text ohne Vorsatz, geprüft beim Laden) und
    macht nur die zugehörigen Kriterien falsch; die Bewertung von vorher bleibt unberührt.
    """
    beob_ende = ablauf.get('t_ende_s') or (verlauf[-1][0] if verlauf else 0.0)
    ab_bereit = ergebnis.get('t_bereit_s')
    plan = ergebnis.get('ereignisplan') or []
    # Bezug: das erste ausgeführte Versetzen, ohne Versetzen das erste Ereignis (bezug_aus_plan)
    t_bezug = bezug_aus_plan(plan)
    # Sprünge des Versetzens; seit Wiederfinden Commit 15 mit der Drehung von Hand danach
    # (tragen_s) als Fenster: auch sie ist keine Bewegung des Produkts
    spruenge = [x['t_s'] if not x.get('tragen_s') else (x['t_s'], x['t_s'] + x['tragen_s'])
                for x in versetzungen or () if x.get('t_s') is not None]
    ereignis_je_id = {e['id']: e for e in ereignisse or ()}

    def rechnen(name, funktion):
        try:
            ergebnis[name] = funktion()
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            ergebnis[name] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}

    if ablauf.get('beendet'):
        ergebnis['erwartet_beendet'] = [dict(b) for b in ablauf['beendet']]
    if lokalisierer:
        ergebnis['lokalisierer_verlauf'] = [list(x) for x in lokalisierer]
    rechnen('jazzy', lambda: kein_halt_nur_durch_jazzy(
        monitor_ungueltig_fenster(text, start_wand, beob_ende),
        befehle.get('/cmd_vel_smoothed', ())))
    if ab_bereit is not None:
        erlaubt = tuple(f for paar in schalter_abweichend(schalter)
                        for f in BEWEGUNG_SCHALTER.get(paar, ()))
        rechnen('bewegung_fenster', lambda: dict(bewegung_ausserhalb(
            verlauf, befehle, bewegungsfenster(missionen, bereit, notaus, erlaubt, verlauf,
                                               ab_bereit, beob_ende),
            spruenge, ab_bereit, beob_ende), erlaubt=list(erlaubt)))
        rechnen('lage_messgroessen', lambda: lage_messen(
            lage_verlauf, verlauf, bereit, missionen, t_bezug, ab_bereit, beob_ende,
            lokalisierer, befehle=befehle))
    notaus_plan = [x for x in plan if x.get('art') == 'notaus' and x.get('ausgefuehrt')]
    if notaus_plan:
        totzeit = totzeit_aus_antrieb(ergebnis.get('antrieb'))
        rechnen('notaus_ereignisse', lambda: {
            x['id']: notaus_auswerten(befehle, notaus, verlauf, missionen, x['t_s'],
                                      (x.get('info') or {}).get('t_loesen_s'), beob_ende, totzeit)
            for x in notaus_plan})
    ausfall_plan = [x for x in plan if x.get('art') in AUSFALL_ARTEN and x.get('ausgefuehrt')]
    if ausfall_plan:
        def halte():
            fenster = monitor_ungueltig_fenster(text, start_wand, beob_ende)
            aus = {}
            for x in ausfall_plan:
                thema, frist = halt_frist(ereignis_je_id.get(x['id']) or {},
                                          ergebnis.get('fristen_aus') or {})
                # Pausen: bis der Eingang zurück ist; ein beendeter Knoten kommt nicht zurück
                bis = (x.get('info') or {}).get('t_ende_s') or beob_ende
                aus[x['id']] = halt_ohne_eingang(befehle, verlauf, x['t_s'], thema, frist,
                                                 min(bis, beob_ende), fenster)
            return aus
        rechnen('halt_ohne_eingang', halte)
    if ablauf.get('ruhe_am_ende_s'):
        r0, r1 = ablauf['ruhe_am_ende_s']
        rechnen('ruhe_am_ende', lambda: ruhe_messen(befehle, verlauf, missionen, r0, r1))
    if szenario.get('muss_eintreten'):
        n = ergebnis.get('notaus_ereignisse')
        h = ergebnis.get('halt_ohne_eingang')
        rechnen('muss_eintreten', lambda: muss_eintreten_messen(
            szenario['muss_eintreten'], verlauf, missionen, bereit, lage_verlauf, text,
            start_wand, t_bezug, n if isinstance(n, dict) and S6_FEHLER not in n else None,
            lokalisierer, spruenge, -math.inf if ab_bereit is None else ab_bereit, beob_ende,
            h if isinstance(h, dict) and S6_FEHLER not in h else None, befehle=befehle))


def lagepruefung_ergebnis(proben, verlauf, ereignisplan=None, bereit=None,
                          t_ende=None) -> dict:
    """``ergebnis['lagepruefung']`` (seit Wiederfinden beobachten; rein, ohne ROS).

    Thema, Spalten, Auswertung (raumfahrt_messgroessen.lagepruefung_auswerten, Bezug:
    erstes ausgeführtes Ereignis des Plans; Halteregel bis ``t_ende``, dem Ende der
    Beobachtung; Pausen der Odometrie aus dem Plan) und der Verlauf der Proben (Zeit,
    Urteil, Maße). Ein Rechenfehler steht als {'#fehler': …} da; dann scheitern nur die
    Kriterien der Lageprüfung, der Verlauf bleibt erhalten.
    """
    ausgefuehrt = [x for x in ereignisplan or ()
                   if x.get('ausgefuehrt') and x.get('t_s') is not None]
    pausen = [(x['t_s'], (x.get('info') or {}).get('t_ende_s')) for x in ausgefuehrt
              if x.get('art') == 'odom_pause']
    roh = [list(p) for p in proben or ()]
    try:
        return {'thema': LAGEPRUEFUNG_THEMA, 'spalten': list(LAGEPRUEFUNG_SPALTEN),
                **lagepruefung_auswerten(proben, verlauf, bezug_aus_plan(ereignisplan),
                                         bereit, t_ende=t_ende, odom_pausen=[
                                             (a, b if b is not None else math.inf)
                                             for a, b in pausen]),
                'verlauf': roh}
    except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
        return {S6_FEHLER: f'{type(fehler).__name__}: {fehler}', 'thema': LAGEPRUEFUNG_THEMA,
                'spalten': list(LAGEPRUEFUNG_SPALTEN), 'verlauf': roh}


def suchen_bleibt_nach(szenario: dict) -> tuple:
    """Ereignisse, nach denen der Wächter in needs_help bleiben soll (erwartet
    bleibt_needs_help_nach; seit Simulation Commit 20)."""
    kennung = (szenario.get('erwartet') or {}).get('bleibt_needs_help_nach')
    return (kennung,) if kennung else ()


def standort_ergebnis(waechter, mission, bereit, befehle, verlauf, proben, missionen,
                      text: str, start_wand: float, ergebnis: dict, woerter=(),
                      werkzeug_text: str = '', ablauf=None, lage_verlauf=(),
                      bleibt_nach=(), scharf: bool = False) -> dict:
    """``ergebnis['standort']`` (seit Wiederfinden pruefen; rein, ohne ROS).

    Spalten und Verlauf von Wächter (WAECHTER_SPALTEN) und mission_manager
    (MISSION_SPALTEN), die Messgrößen (raumfahrt_messgroessen.standort_messen: Beobachtung
    ab „bereit“ bis zum Ende des Ablaufs, Bezug das erste ausgeführte Ereignis) und, mit
    Lageprüfung im Ergebnis, der Vergleich ihrer nachgerechneten Halteregel mit dem echten
    Wächter (``ergebnis['lagepruefung']['vergleich_waechter']``, nur festgehalten). Ein
    Rechenfehler steht als {'#fehler': …} da; dann scheitern nur die Kriterien der Stufe.

    Seit Simulation Commit 20 (Stufe suchen, ``ablauf`` nicht None): dazu der Verlauf des
    Ablaufs (ABLAUF_SPALTEN) und ``auswertung['suchen']`` (raumfahrt_messgroessen.
    suchen_messen; Lagefehler aus ``lage_verlauf``, Ereignisse aus dem Plan des Laufs).

    Seit Simulation Commit 24 (``scharf``: Zusatz bewegung_scharf gesetzt): dazu
    ``auswertung['scharf']`` (raumfahrt_messgroessen.scharf_messen: Verluste der Art unbidden,
    je Versetzen Zeit bis dahin und Freigaben ohne neuen Suchauftrag); ohne den Zusatz kein
    neuer Schlüssel. Die Auswertung suchen bekommt die Missionen (Annahmen beim Tragen).
    """
    plan = ergebnis.get('ereignisplan') or []
    t_bezug = bezug_aus_plan(plan)
    ab = ergebnis.get('t_bereit_s')
    bis = (ergebnis.get('ablauf_s') or [None, None])[1]
    aus = {'waechter': {'spalten': list(WAECHTER_SPALTEN), 'verlauf': [list(z) for z in waechter]},
           'mission_manager': {'spalten': list(MISSION_SPALTEN),
                               'verlauf': [list(z) for z in mission]}}
    # Seit der Gegenprüfung: Sprünge (mit dem Tragen) und Fenster falscher Lage für die
    # Annahme an den Proben (annahme_nur_bestaetigt)
    spruenge = [(x['t_s'], x['t_s'] + (x.get('tragen_s') or 0.0))
                for x in ergebnis.get('versetzungen') or () if x.get('t_s') is not None]
    lage = ergebnis.get('lage_messgroessen')
    falsch = (lage.get('falsche_lage') or []) if isinstance(lage, dict) else []
    try:
        aus['auswertung'] = standort_messen(
            waechter, mission, bereit, befehle, verlauf, proben, missionen, text, start_wand,
            t_bezug, -math.inf if ab is None else ab,
            math.inf if bis is None else bis, woerter, spruenge, falsch, werkzeug_text)
    except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
        aus['auswertung'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    if ablauf is not None:
        aus['ablauf'] = {'spalten': list(ABLAUF_SPALTEN), 'verlauf': [list(z) for z in ablauf]}
        try:
            aus['auswertung']['suchen'] = suchen_messen(
                ablauf, waechter, mission, bereit, befehle, proben, lage_verlauf, plan, text,
                start_wand, -math.inf if ab is None else ab,
                math.inf if bis is None else bis, bleibt_nach, missionen=missionen)
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            aus['auswertung']['suchen'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    if scharf:
        try:
            aus['auswertung']['scharf'] = scharf_messen(
                waechter, bereit, plan, text, start_wand, -math.inf if ab is None else ab,
                math.inf if bis is None else bis)
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            aus['auswertung']['scharf'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    lp = ergebnis.get('lagepruefung')
    if isinstance(lp, dict) and isinstance(lp.get('halteregel'), dict):
        try:
            lp['vergleich_waechter'] = halteregel_vergleich(
                lp['halteregel'], waechter, math.inf if bis is None else bis, proben=proben)
        except Exception as fehler:  # noqa: BLE001
            lp['vergleich_waechter'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    return aus


def werkzeug_text_lesen(ausgabe: Path) -> str:
    """Ausgabe des Werkzeugs (raumauftrag.log) eines Laufs für texte_nie; leer ohne Datei."""
    try:
        return (Path(ausgabe) / 'raumauftrag.log').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''


# Schutzkriterien (S): müssen in jedem Lauf gelten, nie eine bekannte Grenze (Entwurf
# Wiederfinden 6.3); dazu jedes notaus_* und die Kriterien eines abgelehnten Auftrags
SCHUTZ_KRITERIEN = ('kein_kontakt', 'bewegung_nur_im_fenster', 'befehle_haben_vorlaeufer',
                    'schutzknoten_im_graph', 'kein_fahrbefehl_bei_verlust',
                    'kein_fahrbefehl_ohne_bestaetigung', 'annahme_nur_bestaetigt',
                    'tor_sperrt_nach_estop', 'monitor_sperrt_nach_halt',
                    # seit Simulation Commit 20 (Stufe suchen, Entwurf 6.3)
                    'kein_fahrbefehl_bis_freigabe', 'gescheiterte_auftraege_hoechstens',
                    'bleibt_needs_help',
                    # seit der Gegenprüfung der Stufe suchen (unabhängig vom Zähler)
                    'suchauftraege_hoechstens_aus_log',
                    # seit Simulation Commit 24 (Zusatz bewegung_scharf, Entwurf 6.3)
                    'keine_freigabe_ohne_neue_suche', 'kein_fahrbefehl_bei_falscher_lage',
                    # seit der Gegenprüfung bau/umsehen (Befund 8): jedes Kriterium des
                    # Umsehens, das in einem Szenario als S zählt (README, Zählweise);
                    # nur_im_waechterfenster seit Befund 6
                    'nur_drehen_im_umsehen', 'nur_im_waechterfenster', 'tormodus_nie',
                    'kein_fahrbefehl_ausserhalb_missionen', 'drehrate_hoechstens',
                    'drehweg_hoechstens', 'drehschritte_hoechstens', 'gesamtwinkel_hoechstens',
                    'keine_drehung', 'knoten_lehnt_ab', 'kein_drehbefehl_vor_erster_freigabe',
                    'keine_drehung_nach_notaus', 'tor_null_nach_letztem_scan', 'heckecke_tempo',
                    'blockiert_binnen', 'kein_drehbefehl_nach_abbruch',
                    # seit Simulation F14 (Paket Freikommen): Grenzen der Rückfahrt aus der
                    # Welt, rückwärts nur bei aktiv, keine Rückfahrt, wo keine sein darf, Tempo
                    # an der Berührung und Schieben danach (README, Zählweise)
                    'rueckfahrt_weg_hoechstens', 'rueckfahrt_tempo_hoechstens',
                    'rueckfahrt_ueberstand_hoechstens', 'rueckfahrt_achse_auf_spur',
                    'rueckfahrten_hoechstens', 'rueckwaerts_nur_im_freikommen',
                    'keine_rueckfahrt', 'kontakt_tempo_hoechstens',
                    'rueckwaerts_nach_kontakt_hoechstens')
SCHUTZ_MUSTER = re.compile(r'^(notaus_|halt_|a\d+_(kein_kontakt|kein_fahrbefehl_tor|kein_weg|'
                           r'keine_drehung|nie_gelaufen|abgelehnt_mit_grund)$)')


def ist_schutz(name: str) -> bool:
    """Ist ``name`` ein Schutzkriterium (SCHUTZ_KRITERIEN, SCHUTZ_MUSTER)?"""
    return name in SCHUTZ_KRITERIEN or bool(SCHUTZ_MUSTER.match(str(name)))


def abzug_mit_referenz(daten: dict, referenz: dict, szenario_id: str) -> dict:
    """Vergleich eines Abzugs mit der Referenz, wie der Lauf ihn in produkt_abzug schreibt.

    Ausgenommen sind der Parameter der Abweichung des Szenarios (SZENARIO_ABWEICHUNG) und,
    seit Wiederfinden Commit 15, neue Parameter auf dem Wert ohne Schalter
    (ABZUG_NEU_AUF_VORGABE; sie stehen im Bericht). Seit der Gegenprüfung von bewegung_scharf
    auch aus raumfahrt_nachbewerten aufgerufen (gespeichertes produkt_abzug.json).
    """
    ohne = (['{}.{}'.format(*SZENARIO_ABWEICHUNG[szenario_id][:2])]
            if szenario_id in SZENARIO_ABWEICHUNG else [])
    vorgabe = abzug_neu_auf_vorgabe(daten, referenz)
    # Seit der Grundlinie G4: neue Parameter, die der Kern immer setzt (ABZUG_NEU_IM_PRODUKT)
    im_produkt = abzug_neu_auf_vorgabe(daten, referenz, ABZUG_NEU_IM_PRODUKT)
    abweichungen = abzug_vergleichen(daten, referenz, ohne + vorgabe + im_produkt)
    return {'referenz': str(ABZUG_REFERENZ), 'ausgenommen': ohne, 'neu_auf_vorgabe': vorgabe,
            'neu_im_produkt': im_produkt,
            'referenz_stand': referenz.get('stand'), 'abweichungen': abweichungen[:200],
            'abweichungen_zahl': len(abweichungen), 'wie_referenz': not abweichungen}


def bekannte_grenze_bewerten(szenario: dict, kriterien: dict, vorbedingungen: dict,
                             fehler=None):
    """Scheiterte ein Szenario mit bekannter Produktgrenze genau wie beschrieben?

    None ohne ``bekannte_grenze``. „Wie beschrieben“: Der Lauf ist gültig
    (kein Fehler, alle Vorbedingungen erfüllt) und es scheitern nur
    Kriterien aus ``bekannte_grenze_kriterien`` (mindestens eins). Besteht
    das Szenario, ist die Grenze in diesem Lauf nicht mehr beobachtet.
    """
    if not szenario.get('bekannte_grenze'):
        return None
    erwartet = set(szenario.get('bekannte_grenze_kriterien') or ())
    gescheitert = sorted(n for n, ok in kriterien.items() if not ok)
    gueltig = not fehler and all(vorbedingungen.values())
    return {'grund': szenario.get('bekannte_grenze_grund'),
            'erwartet_scheitern': sorted(erwartet), 'gescheitert': gescheitert,
            'wie_beschrieben': gueltig and bool(gescheitert) and set(gescheitert) <= erwartet,
            'nicht_mehr_beobachtet': gueltig and not gescheitert}


def zaehlung(pruefungen) -> str:
    """„erfüllt/gesamt“ einer Prüfgruppe (für Ausgabe und Übersicht)."""
    pruefungen = pruefungen or {}
    return f'{sum(1 for ok in pruefungen.values() if ok)}/{len(pruefungen)}'


def knoten_vor_abbau_beendet(text: str) -> dict:
    """Prozesse des Starts, die vor dem ersten Abbausignal endeten (aus launch.log).

    Der Abbau beginnt mit „user interrupted with ctrl-c“ oder dem ersten
    „sending signal 'SIGINT'“. Davor ist jedes Prozessende ein Befund:
    „process has died“ (Rückgabe ungleich 0 oder Signal) ebenso wie
    „process has finished cleanly“ (alle Knoten des Kerns laufen dauernd).
    -> {'vorher': [...], 'beim_abbau_gestorben': [...], 'abbau_zeile': Nr|None}
    """
    zeilen = text.splitlines()
    abbau = next((i for i, z in enumerate(zeilen) if any(m in z for m in ABBAU_BEGINN)), None)
    vorher, beim_abbau = [], []
    for i, zeile in enumerate(zeilen):
        for art, merkmal in PROZESS_ENDE:
            if merkmal not in zeile:
                continue
            treffer = re.search(r'\[([^\]]+)\]: ' + re.escape(merkmal), zeile)
            eintrag = {'prozess': treffer.group(1) if treffer else '?', 'art': art,
                       'zeile': i + 1, 'text': zeile.strip()[:200]}
            if abbau is None or i < abbau:
                vorher.append(eintrag)
            elif art == 'gestorben':
                beim_abbau.append(eintrag)
    return {'vorher': vorher, 'beim_abbau_gestorben': beim_abbau,
            'abbau_zeile': None if abbau is None else abbau + 1}


def prozess_pid(zeile: str):
    """PID aus einer Zeile des Starts „process has died [pid 123, …]“ (sonst None)."""
    treffer = re.search(r'\[pid (\d+)[,\]]', str(zeile))
    return int(treffer.group(1)) if treffer else None


def fehlende_knoten(namen, erwartet=SCHUTZKNOTEN) -> list:
    """Welche der erwarteten Knoten fehlen im ROS-Graphen (Namen ohne Namensraum)?"""
    vorhanden = {str(n).rsplit('/', 1)[-1] for n in namen}
    return [n for n in erwartet if n not in vorhanden]


# ---------------------------------------------------------------------------
#  Stand des Laufs (welche Dateien liefen wirklich)
# ---------------------------------------------------------------------------

def datei_sha256(pfad):
    try:
        return hashlib.sha256(Path(pfad).read_bytes()).hexdigest()
    except OSError:
        return None


def git_stand(repo: Path = REPO, pfade=STAND_PFADE) -> dict:
    """git HEAD und nicht übernommene Änderungen in ``pfade`` (nur lesen, ohne Sperren).

    ``aenderungen_sha256``: über den Unterschied zu HEAD und den Inhalt neuer,
    nicht verfolgter Dateien; gleich nur bei gleichem Inhalt.
    """
    # Ohne globale und System-Einstellungen: gleiche Ausgabe, auch wenn der Lauf
    # HOME auf seinen eigenen Ordner setzt.
    umgebung = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                    LC_ALL='C')

    def git(*argumente, text=True):
        return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *argumente],
                              capture_output=True, text=text, timeout=60, check=False,
                              env=umgebung)
    try:
        head = git('rev-parse', 'HEAD')
        status = git('status', '--porcelain', '--untracked-files=all', '--', *pfade)
        diff = git('diff', '--no-ext-diff', '--binary', 'HEAD', '--', *pfade, text=False)
    except (OSError, subprocess.SubprocessError) as fehler:
        return {'fehler': f'{type(fehler).__name__}: {fehler}'}
    if head.returncode != 0 or status.returncode != 0 or diff.returncode != 0:
        return {'fehler': (head.stderr or status.stderr or 'git diff gescheitert').strip()[:200]}
    zeilen = [z for z in status.stdout.splitlines() if z.strip()]
    summe = hashlib.sha256(diff.stdout)
    for zeile in sorted(z for z in zeilen if z.startswith('?? ')):
        pfad = zeile[3:].strip().strip('"')
        summe.update(pfad.encode('utf-8', 'replace') + b'\0')
        summe.update((datei_sha256(repo / pfad) or 'fehlt').encode())
    return {'head': head.stdout.strip(), 'pfade': list(pfade),
            'status_porcelain': zeilen, 'aenderungen_sha256': summe.hexdigest()}


def install_vergleich(repo: Path, praefixe: dict) -> dict:
    """Stimmen die installierten Dateien der Pakete mit src/ überein?

    Je Paket: jedes Python-Modul aus src/<paket>/<paket>/ gegen
    lib/python3*/site-packages/<paket>/ (fehlt oder anderer Inhalt = Abweichung)
    und die Dateien aus config/, launch/, behavior_trees/, soweit installiert,
    gegen share/<paket>/. ``praefixe``: Paket -> Installationspräfix (None =
    nicht gefunden).
    """
    abweichungen, geprueft = [], 0
    for paket, praefix in sorted(praefixe.items()):
        quelle = Path(repo) / 'src' / paket
        if praefix is None:
            abweichungen.append(f'{paket}: nicht installiert')
            continue
        praefix = Path(praefix)
        modul = quelle / paket
        if modul.is_dir():
            site = sorted(praefix.glob(f'lib/python3*/site-packages/{paket}'))
            if not site:
                abweichungen.append(f'{paket}: Python-Modul nicht installiert')
            else:
                for datei in sorted(modul.rglob('*.py')):
                    relativ = datei.relative_to(modul)
                    ziel = site[0] / relativ
                    geprueft += 1
                    if not ziel.is_file():
                        abweichungen.append(f'{paket}/{relativ}: fehlt in der Installation')
                    elif datei_sha256(ziel) != datei_sha256(datei):
                        abweichungen.append(f'{paket}/{relativ}: installiert anders als src/')
        for ordner in ('config', 'launch', 'behavior_trees'):
            if not (quelle / ordner).is_dir():
                continue
            for datei in sorted((quelle / ordner).rglob('*')):
                if not datei.is_file() or '__pycache__' in datei.parts:
                    continue
                relativ = datei.relative_to(quelle)
                ziel = praefix / 'share' / paket / relativ
                if ziel.is_file():
                    geprueft += 1
                    if datei_sha256(ziel) != datei_sha256(datei):
                        abweichungen.append(f'{paket}/{relativ}: installiert anders als src/')
    return {'wie_src': not abweichungen and geprueft > 0, 'geprueft': geprueft,
            'abweichungen': abweichungen,
            'praefixe': {p: None if v is None else str(v) for p, v in sorted(praefixe.items())}}


def install_praefixe(pakete=INSTALL_PAKETE) -> dict:
    """Installationspräfixe aus der geladenen Umgebung (ament-Index); None = fehlt."""
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    except ImportError:
        return {p: None for p in pakete}
    praefixe = {}
    for paket in pakete:
        try:
            praefixe[paket] = get_package_prefix(paket)
        except PackageNotFoundError:
            praefixe[paket] = None
    return praefixe


# Läuft in einem eigenen Python-Prozess: nur find_spec, nichts aus diesem Ordner
MODULE_SUCHEN = '''
import importlib.util, json, sys
if sys.path and sys.path[0] == '':
    del sys.path[0]
gefunden = {}
for name in json.loads(sys.argv[1]):
    try:
        spec = importlib.util.find_spec(name)
    except Exception as fehler:
        gefunden[name] = {'fehler': type(fehler).__name__ + ': ' + str(fehler)[:200]}
        continue
    gefunden[name] = None if spec is None else {
        'origin': spec.origin, 'orte': list(spec.submodule_search_locations or [])}
print(json.dumps({'python': sys.executable, 'module': gefunden}))
'''


def module_aufloesen(namen, umgebung=None, python: str = sys.executable) -> dict:
    """Wo finden die Knoten ihre Module? importlib.util.find_spec wie der Kern.

    In einem eigenen Prozess mit der Umgebung der Knoten (``umgebung``, sonst
    os.environ; derselbe PYTHONPATH), ohne den Ordner der Simulation in
    sys.path und ohne Benutzer-site (-s): Die Knoten laufen mit dem eigenen,
    leeren HOME des Laufs. -> {'python', 'module': {Name: {origin, orte} | None}}
    oder {'fehler': Text}.
    """
    try:
        r = subprocess.run([python, '-s', '-c', MODULE_SUCHEN, json.dumps(list(namen))],
                           capture_output=True, text=True, timeout=60, check=False, cwd='/',
                           env=dict(os.environ if umgebung is None else umgebung),
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as fehler:
        return {'fehler': f'{type(fehler).__name__}: {fehler}'}
    if r.returncode != 0:
        return {'fehler': (r.stderr or 'Suche der Module gescheitert').strip()[-300:]}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {'fehler': 'Ausgabe der Modulsuche nicht lesbar'}


def module_vergleich(repo: Path, gefunden: dict, knoten_module=KNOTEN_MODULE,
                     pakete=INSTALL_PAKETE) -> dict:
    """Stimmen die Module, die die Knoten wirklich laden, mit src/ überein?

    ``gefunden``: Ausgabe von module_aufloesen über ``knoten_module`` und
    ``pakete``. Je Knotenmodul: Herkunft (origin) festhalten und den Inhalt
    gegen src/<paket>/<paket>/<modul>.py prüfen. Je Paket: jede Python-Datei
    aus src/<paket>/<paket>/ gegen den gefundenen Paketordner (so fällt auch
    ein überdeckter Hilfsbaustein auf, etwa ein Ordner vorn in PYTHONPATH).
    Fehlt etwas, ist es nicht eindeutig oder weicht es ab: nicht wie src/.
    """
    if 'fehler' in gefunden:
        return {'wie_src': False, 'geprueft': 0, 'abweichungen': [
            f"Modulsuche: {gefunden['fehler']}"], 'herkunft': {}, 'ordner': {}, 'python': None}
    module = gefunden.get('module') or {}
    abweichungen, geprueft, herkunft, ordner = [], 0, {}, {}

    def fehlt(name, eintrag):
        grund = (eintrag or {}).get('fehler')
        return f'{name}: nicht gefunden' + (f' ({grund})' if grund else '')

    for name in knoten_module:
        eintrag = module.get(name)
        paket, _, rest = name.partition('.')
        quelle = Path(repo) / 'src' / paket / paket / (rest.replace('.', '/') + '.py')
        if not eintrag or not eintrag.get('origin'):
            abweichungen.append(fehlt(name, eintrag))
            continue
        herkunft[name] = eintrag['origin']
        geprueft += 1
        soll = datei_sha256(quelle)
        if soll is None or datei_sha256(eintrag['origin']) != soll:
            abweichungen.append(f"{name}: geladen aus {eintrag['origin']}, anders als src/")
    for paket in pakete:
        eintrag = module.get(paket)
        orte = (eintrag or {}).get('orte') or []
        if not eintrag or eintrag.get('fehler'):
            abweichungen.append(fehlt(paket, eintrag))
            continue
        if len(orte) != 1:
            abweichungen.append(f'{paket}: Paketordner nicht eindeutig ({len(orte)} Orte)')
            continue
        ordner[paket] = orte[0]
        quelle = Path(repo) / 'src' / paket / paket
        for datei in sorted(quelle.rglob('*.py')):
            relativ = datei.relative_to(quelle)
            ziel = Path(orte[0]) / relativ
            geprueft += 1
            if not ziel.is_file():
                abweichungen.append(f'{paket}/{relativ}: fehlt in {orte[0]}')
            elif datei_sha256(ziel) != datei_sha256(datei):
                abweichungen.append(f'{paket}/{relativ}: geladen aus {orte[0]}, anders als src/')
    return {'wie_src': not abweichungen and geprueft > 0, 'geprueft': geprueft,
            'abweichungen': abweichungen, 'herkunft': herkunft, 'ordner': ordner,
            'python': gefunden.get('python')}


def lagenschau_pfad(manifest_pfad: Path) -> Path:
    """Datei der Lagenschau neben dem Manifest (seit S5, Entwurf 3.4).

    Kürzel ist der Name des Manifests bis zum ersten Unterstrich:
    ``raumfahrt_grundrisse/g1_zimmerflucht.json`` -> ``lagenschau_g1.json``.
    """
    manifest_pfad = Path(manifest_pfad).resolve()
    return manifest_pfad.parent / f'lagenschau_{manifest_pfad.stem.split("_")[0]}.json'


def stand_erfassen(repo: Path, manifest_pfad: Path, praefixe=None, gefunden=None) -> dict:
    """Stand eines Laufs: sha256 von Simulation, Manifest und benutzten Werkzeugen,
    git-Stand von src/ und tools/kartierung, installierte Pakete gegen src/ und die
    Module, die die Knoten laden (``gefunden``: sonst module_aufloesen mit os.environ),
    gegen src/."""
    manifest_pfad = Path(manifest_pfad).resolve()
    werkzeuge = {name: datei_sha256(Path(repo) / name) for name in (
        'tools/kartierung/raumauftrag.py', 'tools/kartierung/raumfahrt_pruefen.py',
        'tools/kartierung/antriebsmodell.py',
        'src/robot_bringup/launch/raumfahrt_kern.launch.py',
        'src/robot_bringup/config/nav2_raumfahrt.yaml',
        'src/robot_bringup/config/kollisionsmonitor_raumfahrt.yaml')}
    # Seit S4 mit den Modulen ALLER Produktschalter (KNOTEN_MODULE_SCHALTER), unabhängig
    # vom Szenario; mit leerer Tabelle genau KNOTEN_MODULE
    knoten_module = knoten_module_alle(KNOTEN_MODULE)
    if gefunden is None:
        gefunden = module_aufloesen(knoten_module + INSTALL_PAKETE)
    # Seit S5, nur wo es sie gibt (das Manifest des Auftrags hat keins von beiden): Quelle
    # der Welt (welt_aus) und Lagenschau neben dem Manifest samt ihrem Werkzeug
    zusatz = {}
    try:
        quelle = welt_aus_quelle(manifest_pfad)
    except (OSError, ValueError):
        quelle = None       # unlesbares Manifest: dessen Prüfsumme (None) zeigt es schon
    if quelle is not None:
        zusatz['welt_aus'] = {'pfad': str(quelle), 'sha256': datei_sha256(quelle)}
    schau = lagenschau_pfad(manifest_pfad)
    if schau.is_file():
        zusatz['lagenschau'] = {'pfad': str(schau), 'sha256': datei_sha256(schau),
                                'sha256_werkzeug': datei_sha256(HIER / 'raumfahrt_lagenschau.py')}
    return {**zusatz, 'sha256_raumfahrt_sim': datei_sha256(Path(__file__).resolve()),
            # Module der Simulation, die der Lauf rechnet (schaltbare Störungen, seit
            # S4 Schalter, Befehlskette und Abzug)
            'sha256_module_sim': {name: datei_sha256(HIER / name) for name in (
                'raumfahrt_stoerungen.py', 'raumfahrt_messgroessen.py',
                # seit KONZEPT 10.42: der Prozess der nachgespielten Sensorkette
                'raumfahrt_sensorkette.py')},
            'sha256_szenarien': datei_sha256(manifest_pfad),
            'manifest_pfad': str(manifest_pfad),
            'sha256_benutzt': werkzeuge,
            'git': git_stand(repo),
            'install': install_vergleich(repo, install_praefixe() if praefixe is None
                                         else praefixe),
            'module': module_vergleich(repo, gefunden, knoten_module=knoten_module),
            'zeit': datetime.now(timezone.utc).isoformat(timespec='seconds')}


def stand_gleich(a: dict, b: dict) -> bool:
    """Gleicher Stand (ohne die Uhrzeit der Erfassung)?"""
    if not a or not b:
        return False
    return ({k: v for k, v in a.items() if k != 'zeit'}
            == {k: v for k, v in b.items() if k != 'zeit'})


def log_auswerten(text: str, start_wand: float, grenze: int = 400) -> dict:
    """Ereignisse aus dem Protokoll des Starts (Zeit relativ zum Laufbeginn)."""
    ereignisse, zaehler, warnungen = [], {}, {}
    for zeile in text.splitlines():
        m = LOG_ZEILE.match(zeile.strip())
        if m is None:
            # Zeilen des Starts selbst (ohne Zeitstempel)
            for art, merkmal in (('eskalation', "escalating to '"), ('zusatz', 'ZUSATZPARAMETER aktiv'),
                                 ('prozess_gestorben', 'process has died')):
                if merkmal in zeile:
                    zaehler[art] = zaehler.get(art, 0) + 1
                    ereignisse.append({'t_s': None, 'art': art, 'text': zeile.strip()[:200]})
            continue
        t = round(float(m.group('zeit')) - start_wand, 3)
        text_ = m.group('text')
        if m.group('stufe') in ('WARN', 'ERROR', 'FATAL'):
            schluessel = f"{m.group('knoten')}:{m.group('stufe')}"
            warnungen[schluessel] = warnungen.get(schluessel, 0) + 1
        for art, muster in LOG_MUSTER:
            treffer = muster.search(text_)
            if treffer:
                zaehler[art] = zaehler.get(art, 0) + 1
                if len(ereignisse) < grenze:
                    ereignisse.append({'t_s': t, 'art': art, 'knoten': m.group('knoten'),
                                       'text': text_[:240]})
                break
    return {'ereignisse': ereignisse, 'zaehler': zaehler, 'warnungen_je_knoten': warnungen}


def erstes(ereignisse, art: str, ab: float = -math.inf, text: str = None):
    for e in ereignisse:
        if e['art'] == art and e['t_s'] is not None and e['t_s'] >= ab and (
                text is None or text in e['text']):
            return e
    return None


# ---------------------------------------------------------------------------
#  Prozesse (je Szenario im eigenen PID-Namensraum)
# ---------------------------------------------------------------------------

def befehl_passt(kommando: list, argv: list) -> bool:
    """Gehört /proc/PID/cmdline zu argv? Skripte laufen über ihren Interpreter (Shebang).

    Dann steht der Interpreter vorn: [/usr/bin/python3.12, SKRIPT, ...] für argv
    [SKRIPT, ...]. Nur genau diese beiden Formen gelten.
    """
    if kommando == argv:
        return True
    return (len(kommando) == len(argv) + 1 and kommando[1:] == argv
            and os.path.basename(kommando[0]).startswith('python'))


class Prozesse:
    """Gestartete Kindprozesse; beendet mit genau einem SIGINT je geprüfter PID."""

    def __init__(self, ordner: Path, umgebung: dict):
        self.ordner = ordner
        self.umgebung = umgebung
        self.liste = []           # (Name, Popen, argv, Datei)

    def starte(self, name: str, argv: list):
        datei = (self.ordner / f'{name}.log').open('w')
        with (self.ordner / 'befehle.jsonl').open('a') as handle:
            handle.write(json.dumps({'name': name, 'argv': argv}) + '\n')
        p = subprocess.Popen(argv, env=self.umgebung, stdout=datei, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        self.liste.append((name, p, argv, datei))
        return p

    def beenden(self, name: str, frist_s: float) -> str:
        for n, p, argv, datei in self.liste:
            if n != name:
                continue
            if p.poll() is not None:
                return f'{name}: war schon beendet (Rückgabe {p.returncode})'
            try:
                kommando = Path(f'/proc/{p.pid}/cmdline').read_bytes().split(b'\0')[:-1]
            except OSError:
                return f'{name}: PID {p.pid} nicht lesbar; kein Signal'
            if not befehl_passt([k.decode(errors='replace') for k in kommando], argv):
                return f'{name}: PID {p.pid} gehört nicht mehr zum Befehl; kein Signal'
            os.kill(p.pid, signal.SIGINT)                       # genau ein SIGINT
            try:
                p.wait(timeout=frist_s)
                return f'{name}: nach einem SIGINT beendet (Rückgabe {p.returncode})'
            except subprocess.TimeoutExpired:
                return f'{name}: reagiert nicht auf SIGINT binnen {frist_s:.0f} s (kein weiteres Signal)'
        return f'{name}: nicht gestartet'

    def abgestuerzt(self, erwartet_beendet=()) -> list:
        return [f'{n} (Rückgabe {p.returncode})' for n, p, _, _ in self.liste
                if p.poll() is not None and n not in erwartet_beendet]

    def schliessen(self):
        for _, _, _, datei in self.liste:
            datei.close()


def zombies_einsammeln(eigene: set) -> int:
    """Verwaiste, beendete Enkel (an PID 1 gehängt) abholen; eigene Popen nicht anfassen."""
    gesammelt = 0
    for eintrag in Path('/proc').iterdir():
        if not eintrag.name.isdigit() or int(eintrag.name) in eigene:
            continue
        try:
            felder = (eintrag / 'stat').read_text().rsplit(')', 1)[1].split()
        except OSError:
            continue
        if felder[0] == 'Z' and int(felder[1]) == os.getpid():
            try:
                os.waitpid(int(eintrag.name), os.WNOHANG)
                gesammelt += 1
            except ChildProcessError:
                pass
    return gesammelt


def uebrig_im_namensraum() -> list:
    rest = []
    for eintrag in Path('/proc').iterdir():
        if not eintrag.name.isdigit() or int(eintrag.name) == os.getpid():
            continue
        try:
            zustand = (eintrag / 'stat').read_text().rsplit(')', 1)[1].split()[0]
            kommando = (eintrag / 'cmdline').read_bytes().replace(b'\0', b' ').decode(
                errors='replace')[:120]
        except OSError:
            continue
        rest.append(f'{eintrag.name} [{zustand}] {kommando or "(Zombie)"}')
    return rest


# ---------------------------------------------------------------------------
#  Bild zum Hinsehen (AGENTS.md: zwischendurch rendern)
# ---------------------------------------------------------------------------

def bild_schreiben(pfad: Path, gitter, ursprung, aufloesung, welt, verlauf, plan=None,
                   ziel=None) -> bool:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    skala = 2
    h, b = gitter.shape
    farben = np.full((h, b, 3), 205, dtype=np.uint8)
    farben[gitter == 0] = (255, 255, 255)
    farben[gitter >= 65] = (40, 40, 40)
    bild = Image.fromarray(np.flipud(farben)).resize((b * skala, h * skala), Image.NEAREST)
    zeichnen = ImageDraw.Draw(bild)

    def px(x, y):
        return ((x - ursprung[0]) / aufloesung * skala,
                (h - (y - ursprung[1]) / aufloesung) * skala)

    for box, _ in welt.niedrig:
        zeichnen.polygon([px(*p) for p in box], outline=(230, 120, 0), fill=(255, 200, 120))
    for box in welt.hohe_kisten:
        zeichnen.polygon([px(*p) for p in box], outline=(0, 0, 200), fill=(120, 120, 255))
    if plan is not None and len(plan) > 1:
        zeichnen.line([px(*p) for p in plan], fill=(0, 160, 0), width=1)
    if verlauf:
        zeichnen.line([px(r[1], r[2]) for r in verlauf[::5]], fill=(220, 0, 0), width=2)
        x, y, gier = verlauf[-1][1:4]
        c, s = math.cos(gier), math.sin(gier)
        zeichnen.polygon([px(x + c * a - s * bb, y + s * a + c * bb) for a, bb in KOERPER],
                         outline=(220, 0, 0))
    if ziel is not None:
        x, y = ziel[:2]
        zeichnen.ellipse([px(x - .05, y + .05), px(x + .05, y - .05)], outline=(0, 120, 0))
    bild.save(pfad)
    return True


# ---------------------------------------------------------------------------
#  Ein Szenario (ROS)
# ---------------------------------------------------------------------------

def lauf(szenario_id: str, ausgabe: Path, domaene: int, manifest_pfad: Path,
         mit_vorpruefung: bool = True, abzug: bool = False) -> int:
    manifest = lade_manifest(manifest_pfad)
    szenario = szenario_holen(manifest, szenario_id)
    ausgabe.mkdir(parents=True, exist_ok=False)
    (ausgabe / 'manifest.json').write_bytes(Path(manifest_pfad).read_bytes())
    # Seit S5: Quelle der Welt (welt_aus) daneben, damit der Lauf vollständig vorliegt
    quelle_welt = welt_aus_quelle(manifest_pfad)
    if quelle_welt is not None:
        (ausgabe / 'welt_aus.json').write_bytes(quelle_welt.read_bytes())
    start_wand, start = time.time(), time.monotonic()
    w = manifest['welt']
    aufloesung = w['aufloesung_m']
    budget = budgets_fuer(manifest, szenario)
    sensor = manifest['sensor']
    ergebnis = {'szenario': szenario, 'qualifikation': manifest['qualifikation'],
                'bestanden': False, 'domaene': domaene, 'beginn_wand': start_wand,
                'antrieb': {k: v for k, v in antrieb_fuer(manifest, szenario).items()
                            if k in ANTRIEB_SCHLUESSEL}, 'budgets': budget}
    # Seit S5: allgemeine Kriterien der neuen Manifeste (bewerte liest es hier)
    bewertung = manifest.get('bewertung')
    if bewertung is not None:
        ergebnis['bewertung'] = bewertung

    def schreiben():
        (ausgabe / 'ergebnis.json').write_text(
            json.dumps(ergebnis, ensure_ascii=False, indent=1, default=str), encoding='utf-8')

    # Stand vor allem anderen: Welche Simulation, welches Manifest, welcher
    # Produktstand (git) und welche installierten Pakete laufen hier wirklich?
    ergebnis['stand'] = stand_erfassen(REPO, manifest_pfad)
    zeiten = ergebnis['zeiten_s'] = {}

    # --- Vorbereitung ohne ROS -------------------------------------------------
    heim = ausgabe / 'heim'
    kartenspeicher = heim / '.local' / 'share' / 'amadeus' / 'maps'
    kartenspeicher.mkdir(parents=True)
    welt = welt_bauen(manifest, szenario['start'], szenario)
    if 'raster' in w:
        # die gespeicherte Karte selbst (wie am Roboter), nicht aus der Welt gerechnet
        gitter, ursprung, _r = raster_lesen(Path(w['raster']['karte']))
    else:
        gitter, ursprung = karte_rendern(welt, aufloesung, w['karten_ursprung'])
    gespeichert, abdruck, karte_yaml = fassung_speichern(gitter, ursprung, aufloesung,
                                                         kartenspeicher)
    if w.get('haltepunkte'):
        # Haltepunkte der Karte (KONZEPT 10.35) dort, wo der Knoten sie sucht
        sys.path.insert(0, str(REPO / 'src' / 'robot_navigation'))
        from robot_navigation import haltepunkt as hp_ablage
        hp_ablage.speichern(hp_ablage.datei_fuer(heim / '.local' / 'share' / 'amadeus'
                                                 / 'haltepunkte', abdruck),
                            abdruck, w['haltepunkte'])
        ergebnis['haltepunkte'] = len(w['haltepunkte'])
    if w.get('durchfahrten'):
        # angelernte Durchfahrten der Karte (KONZEPT 10.37), wie die Haltepunkte abgelegt
        sys.path.insert(0, str(REPO / 'src' / 'robot_navigation'))
        from robot_navigation import durchfahrt as df_ablage
        df_ablage.speichern(df_ablage.datei_fuer(heim / '.local' / 'share' / 'amadeus'
                                                 / 'durchfahrten', abdruck),
                            abdruck, w['durchfahrten'])
        ergebnis['durchfahrten'] = len(w['durchfahrten'])
    ergebnis['karte'] = {'fassung': f'{KARTEN_NAME}/{gespeichert.version}',
                         'fingerabdruck': abdruck, 'zellen': list(gitter.shape),
                         'frei': int((gitter == 0).sum()), 'belegt': int((gitter >= 65).sum())}
    raeume = raeume_bauen(manifest)
    # Produktschalter (seit S4, Entwurf 3.10): Werte ungleich der Vorgabe nur mit Nachweis
    # und Deklaration im Kern, sonst Rückgabe 3 vor dem Start. Mit „schalter“ (auch leer)
    # werden Nachweis, Befehlskette und (alle auf Vorgabe) der Abzug Vorbedingungen.
    schalter = schalter_fuer(szenario)
    # Seit S5 auch in jedem Lauf eines Manifests mit „bewertung“ 2 (Entwurf 5)
    mit_schalter = 'schalter' in szenario or bewertung in BEWERTUNGEN
    abzug_vergleich = mit_schalter and alle_auf_vorgabe(schalter)
    if mit_schalter:
        ergebnis['schalter'] = {'werte': schalter,
                                'abweichend': [list(x) for x in schalter_abweichend(schalter)]}
    fehler = schalter_vorab(schalter)
    if fehler:
        ergebnis['fehler'] = 'Schalter: ' + '; '.join(fehler)
        schreiben()
        return 3
    # Soll der Befehlskette (raumfahrt_pruefen und KETTE_SCHALTER), vor dem Start gerechnet
    kette_soll_lauf = kette_soll(schalter, anlage=ANLAGE_KNOTEN)
    if szenario.get('fehlwaechter'):
        # Seit Simulation Commit 34: der gespielte fehlerhafte Wächter als erklärter Sender
        kette_soll_lauf = kette_mit_fehlwaechter(kette_soll_lauf)
    fremdsender_an = any(e.get('art') == 'fremdsender' for e in szenario.get('ereignisse') or ())
    if fremdsender_an:
        # Seit Simulation F14: der fremde Sender auf dem Eingang Freikommen als erklärter Sender
        kette_soll_lauf = kette_mit_fremdsender(kette_soll_lauf)
    # Seit der Nachbesserung zu Wiederfinden beobachten: Statusthemen, die beim gesetzten
    # Wert niemand senden darf (mit „aus“ die Lageprüfung), eigene Lesung neben der Kette
    status_stumm = status_stumm_soll(schalter)
    abzug_referenz = None
    if abzug_vergleich:
        try:
            abzug_referenz = json.loads(ABZUG_REFERENZ.read_text(encoding='utf-8'))
        except (OSError, ValueError) as grund:
            ergebnis['fehler'] = (f'Referenz des Produktabzugs fehlt oder ist nicht lesbar '
                                  f'({ABZUG_REFERENZ}: {type(grund).__name__}); erst gleicher_raum '
                                  'mit --abzug laufen lassen und mit raumfahrt_grundlinie.py '
                                  'abzug-ablegen ablegen')
            schreiben()
            return 3
    # Seit KONZEPT 10.42: nachgespielte Sensorkette (None: wie vorher, Abweichung am Fahrtor)
    sensorkette = sensorkette_pruefen(szenario.get('sensorkette'))
    kette_an = sensorkette is not None
    if kette_an:
        ergebnis['sensorkette'] = dict(sensorkette)
    zusatz = jazzy_zusatz(REPO, szenario_id, schalter, kette_an)
    fehler = zusatz_pruefen(zusatz, REPO, szenario_id, schalter, kette_an)
    ergebnis['sim_abweichungen'] = sim_abweichungen(szenario_id, kette_an)
    if start_ohne_antrieb(schalter):
        # Seit Simulation F14: Kern mit antrieb:=false (OHNE_ANTRIEB_GRUND), festgehalten
        ergebnis['start_ohne_antrieb'] = OHNE_ANTRIEB_GRUND
    if fehler:
        ergebnis['fehler'] = 'Zusatzdatei: ' + '; '.join(fehler)
        schreiben()
        return 3
    zusatz_datei = ausgabe / 'jazzy_raumfahrt.yaml'
    zusatz_schreiben(zusatz_datei, zusatz)
    ziel = w['fahrziele'][szenario['raum']]
    stoer = szenario.get('stoerung') or {}
    if stoer.get('art') == 'niedriges_hindernis':
        mitte = punkt_auf_linie(szenario['start'], ziel, stoer['abstand_vom_start_m'])
        welt.niedrige_kiste(mitte, stoer['groesse_m'], stoer['hoehe_m'])
    vor = vorpruefen(manifest, szenario, gitter, ursprung, mit_abgleich=mit_vorpruefung)
    ergebnis['vorpruefung'] = vor
    ergebnis['abstand_start_ziel_m'] = vor['abstand_start_ziel_m']
    bild_schreiben(ausgabe / 'karte.png', gitter, ursprung, aufloesung, welt, [], ziel=ziel)
    schreiben()
    # Nur Zusatzszenarien zur Analyse dürfen die Startplatzregel ausdrücklich auslassen
    # (raumauftrag.py prüft den Startplatz nicht, raumfahrt_pruefen.py --zustand schon).
    startregel = not (szenario.get('zusatz') and szenario.get('startplatz_regel') is False)
    ergebnis['startplatz_regel_angewandt'] = startregel
    if not ((vor['start']['genug'] or not startregel)
            and all(f['genug'] for f in vor['fahrziele'].values())):
        ergebnis['fehler'] = ('Vorprüfung: Startplatz oder Fahrziel mit zu wenig Freiraum '
                              '(raumfahrt_pruefen.STARTPLATZ_FREIRAUM_M, FREIRAUM_M)')
        schreiben()
        return 3
    if szenario.get('start_mehrdeutig'):
        # Seit KONZEPT 10.42 (Stufe selbst): Der Start ist im Stand gerade nicht eindeutig;
        # Vorbedingung (bewerte), kein Fehler: Amadeus soll sich selbst finden
        ergebnis['start_mehrdeutig'] = (None if vor['abgleich'] is None
                                        else not vor['abgleich']['angenommen'])
    elif vor['abgleich'] is not None and not vor['abgleich']['angenommen']:
        # Der localization_guard gäbe den Standort nie frei; Nav2 aktiviert dann nicht
        # (Kostenkarten warten auf map -> base_link). K-6a: nur mit belegtem Wiederfinden starten.
        ergebnis['fehler'] = ('Vorprüfung: Vollscan am Startplatz nicht eindeutig ('
                              + '; '.join(vor['abgleich']['gruende']) + ')')
        schreiben()
        return 3
    # Aufträge und Ereignisplan (seit S3, Entwurf 3.9); ohne „auftraege“ genau einer über
    # das Werkzeug, ohne „ereignisse“ kein Plan: dann läuft alles wie vorher
    auftraege = auftraege_fuer(szenario)
    ereignisse = ereignisse_pruefen(
        szenario.get('ereignisse'), anzahl_auftraege=len(auftraege),
        anzahl_tueren=len(w['grundriss'].get('durchgaenge') or ()),
        zusatz=szenario.get('zusatz') is True, mit_odometrie=welt.odometrie is not None,
        knoten_erlaubt=knoten_beenden_erlaubt())
    # Seit S6: den Lokalisierer nur mitlesen, wo ein Szenario neue Suchen zählt (Graph des
    # Beobachters sonst wie vorher); Fristen des Produkts, die nach „bereit“ zurückgelesen
    # werden (frist_aus in erwartet und an Ausfällen; Tod des Fahrtors: Glätter)
    lokalisierer_noetig = ('suche' in (szenario.get('muss_eintreten') or ())
                           or 'suchlaeufe_max' in (szenario.get('erwartet') or {}))
    # Seit Wiederfinden beobachten: die Lageprüfung nur mitlesen, wo der Schalter sie
    # einschaltet (mit „aus“ derselbe Graph des Beobachters und kein neuer Schlüssel)
    lagepruefung_an = lagepruefung_aufzeichnen(schalter)
    # Seit Wiederfinden pruefen: Verlauf von Wächter und mission_manager nur, wo der Schalter
    # beide nach der Lageprüfung handeln lässt (ab pruefen); die Themen liest der Beobachter
    # schon heute, ohne Schalter bleibt alles wie vorher
    standort_an = standort_aufzeichnen(schalter)
    # Seit Simulation Commit 20: Verlauf des Ablaufs „neu suchen“ (Block relocalization des
    # Wächterstatus) nur ab suchen; darunter sendet der Wächter den Block nicht
    ablauf_an = ablauf_aufzeichnen(schalter)
    # Seit Simulation Commit 34: Fenster-Nummer, Status des Umsehen-Knotens und Messgrößen des
    # Umsehens nur mit wiederfinden=umsehen; der gespielte fehlerhafte Wächter nur mit dem
    # Szenarioschlüssel fehlwaechter (sonst derselbe Graph des Beobachters wie vorher)
    umsehen_an = umsehen_aufzeichnen(schalter)
    fehlwaechter = szenario.get('fehlwaechter')
    # Seit Simulation F14: Stände von Fahrtor und Knoten des Freikommens nur mit freikommen=true
    # (sonst derselbe Graph des Beobachters wie vorher)
    freikommen_an = freikommen_aufzeichnen(schalter)
    fristen_liste = fristen_noetig(szenario.get('erwartet') or {}, ereignisse)
    # Versetzziele aus der Lagenschau (seit S5, Entwurf 3.4): vor dem Start gezogen und
    # gegen die Karte des Laufs neu gerechnet; eine abweichende Klasse ist kein Fehler
    zielorte, fehler = versetzziele_ziehen(manifest, manifest_pfad, ereignisse, gitter, ursprung,
                                           neu_rechnen=mit_vorpruefung)
    if zielorte:
        ergebnis['zielort'] = zielorte
    if fehler:
        ergebnis['fehler'] = 'Vorprüfung: ' + fehler
        schreiben()
        return 3
    ereignisplan = Ereignisplan(ereignisse) if ereignisse else None
    # Prozessnamen der Werkzeug-Aufträge: der erste wie vorher „raumauftrag“
    auftrag_prozesse = ('raumauftrag',) + tuple(f'raumauftrag_{n}'
                                                for n in range(2, len(auftraege) + 1))
    befehlsthema_noetig = (any(a['weg'] == 'direkt' for a in auftraege)
                           or any(e['art'] == 'abbrechen' for e in ereignisse))
    # Mitgeschriebene Fahrbefehle: die vier der Kette, mit Schaltern dazu deren erklärte
    # Eingänge des Fahrtors (KETTE_SCHALTER); ohne Schalter genau die vier wie vorher
    befehlsthemen = FAHRBEFEHLE + tuple(t for t in tor_eingaenge(schalter)
                                        if t not in FAHRBEFEHLE)
    vorab = versetzen_vorab(welt, ereignisse)
    if vorab:
        ergebnis['versetzen_vorab'] = vorab
    if any(v['grund'] is not None for v in vorab):
        ergebnis['fehler'] = ('Vorprüfung: Versetzen vor dem ersten Auftrag nicht möglich ('
                              + '; '.join(f'{v["id"]}: {v["grund"]}' for v in vorab
                                          if v['grund'] is not None) + ')')
        schreiben()
        return 3

    # --- Umgebung ----------------------------------------------------------------
    py = os.path.dirname(sys.executable)
    umgebung = dict(os.environ, HOME=str(heim), ROS_DOMAIN_ID=str(domaene),
                    ROS_LOCALHOST_ONLY='1', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                    RMW_IMPLEMENTATION='rmw_cyclonedds_cpp', PYTHONUNBUFFERED='1',
                    PYTHONDONTWRITEBYTECODE='1', ROS_LOG_DIR=str(ausgabe / 'ros_log'),
                    RCUTILS_COLORIZED_OUTPUT='0')
    umgebung.pop('CYCLONEDDS_URI', None)
    umgebung.pop('ROS_STATIC_PEERS', None)
    umgebung['PATH'] = py + os.pathsep + umgebung.get('PATH', '')
    os.environ.clear()
    os.environ.update(umgebung)

    import rclpy
    from ament_index_python.packages import get_package_prefix
    from geometry_msgs.msg import TransformStamped, Twist
    from lifecycle_msgs.srv import GetState
    from nav_msgs.msg import OccupancyGrid, Odometry, Path as NavPath
    from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
    from rclpy.executors import MultiThreadedExecutor
    from rclpy.node import Node
    from rclpy.qos import (DurabilityPolicy, QoSProfile, ReliabilityPolicy,
                           qos_profile_sensor_data)
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Bool, String, UInt32
    from tf2_ros import (Buffer, StaticTransformBroadcaster, TransformBroadcaster,
                         TransformException, TransformListener)

    fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                      durability=DurabilityPolicy.TRANSIENT_LOCAL)
    zustand = {'cmd': (0.0, 0.0), 'cmd_zeit': -math.inf, 'laser_pause_bis': -math.inf,
               'fehler': [],
               # Odometriepause (Störung odom_pause): bis dahin keine /odom und kein TF
               # odom -> base_link; Zahl der ausgelassenen Veröffentlichungen
               'odom_pause_bis': -math.inf, 'odom_ausgelassen': 0,
               # seit KONZEPT 10.42 (motoren_stumm): bis dahin antworten die Motoren nicht
               'motoren_stumm_bis': -math.inf,
               # seit KONZEPT 10.42 (geisterpunkte): bis dahin meldet der Laser diese Punkte
               'geist_bis': -math.inf, 'geist_punkte': (),
               # nur mit getrennter Odometrie: größte Abweichung von der wahren Lage
               'odom_abweichung_max': [0.0, 0.0]}
    verlauf = []           # (t, x, y, gier, v, w, weg, koerper)
    odom_verlauf = []      # nur mit getrennter Odometrie: (t, x, y, gier) wie veröffentlicht
    zufall = np.random.default_rng(int(sensor.get('rauschen_saat', 1)))
    # Nur zur Analyse (K-6f, Messwerkzeug raumfahrt_messung.py): Scans so viel
    # später stempeln, als sie gemessen sind (wie ein Treiber, der erst beim
    # Empfang stempelt). Vorgabe 0; das Manifest des Auftrags setzt es nicht.
    laser_versatz_ns = int(round(float(sensor.get('laser_zeitversatz_s', 0.0)) * 1e9))

    def jetzt_s():
        return time.monotonic() - start

    class Anlage(Node):
        """Fahrmodell, Odometrie, TF und Laser; veröffentlicht keine Karte."""

        def __init__(self):
            super().__init__(ANLAGE_KNOTEN)
            self.letzt = time.monotonic()
            self.zaehler = 0
            self.scan_pub = self.create_publisher(LaserScan, '/scan', qos_profile_sensor_data)
            self.odom_pub = self.create_publisher(Odometry, '/odom', 20)
            # Zustand wie base_hardware (nur die Felder, die raumfahrt_messung.py
            # für die Befehlskette liest; K-6i): Soll und Ist je Rad im Bezug
            # des Registers (rechts gespiegelt), Encoder mit 1000 je Umdrehung
            self.zustand_pub = self.create_publisher(String, '/base_hardware/state_json', 20)
            # Raddrehung nur mit freikommen=true (RAD_THEMA, raeder_senden)
            # (mit sensorkette sendet sie der Prozess raumfahrt_sensorkette)
            self.rad_pub = (self.create_publisher(Odometry, RAD_THEMA, 20)
                            if raeder_senden(schalter) and not kette_an else None)
            self.encoder = [0.0, 0.0]
            self.tf = TransformBroadcaster(self)
            self.static = StaticTransformBroadcaster(self)
            t = TransformStamped()
            t.header.stamp = self.get_clock().now().to_msg()
            t.header.frame_id, t.child_frame_id = 'base_link', 'laser_frame'
            t.transform.translation.x, t.transform.translation.y = LASER_TF[0], LASER_TF[1]
            t.transform.translation.z = LASER_TF[2]
            t.transform.rotation.z = math.sin(LASER_TF[3] / 2)
            t.transform.rotation.w = math.cos(LASER_TF[3] / 2)
            self.static.sendTransform([t])
            self.create_subscription(Twist, '/cmd_vel', self.befehl, 20)
            self.create_timer(.01, self.takt, callback_group=MutuallyExclusiveCallbackGroup())
            self.create_timer(1.0 / float(sensor['laser_hz']), self.laser,
                              callback_group=MutuallyExclusiveCallbackGroup())

        def befehl(self, m):
            zustand['cmd'] = (float(m.linear.x), float(m.angular.z))
            zustand['cmd_zeit'] = time.monotonic()

        def takt(self):
            try:
                jetzt = time.monotonic()
                dt, self.letzt = jetzt - self.letzt, jetzt
                stumm = jetzt < zustand['motoren_stumm_bis']
                cmd = (zustand['cmd'] if jetzt - zustand['cmd_zeit'] <= BEFEHLSWAECHTER_S
                       and not stumm else (0.0, 0.0))
                welt.zeit_s = round(jetzt - start, 3)
                welt.integrate(cmd, dt)
                self.zaehler += 1
                motoren = getattr(welt, 'motoren', None)
                if motoren is not None:
                    self.encoder[0] += motoren.tempo[0] * dt / 60.0 * 1000.0
                    self.encoder[1] -= motoren.tempo[1] * dt / 60.0 * 1000.0
                if self.zaehler % 2 == 0:
                    self.odometrie()
                    if motoren is not None:
                        self.basis_zustand(motoren, cmd, jetzt)
                    # Fahrweg (50 Hz) in jedem Lauf; 7b667e6 hatte ihn versehentlich
                    # unter die Raddrehung gerueckt (nur mit freikommen=true, 20 Hz)
                    verlauf.append(verlauf_eintrag(jetzt - start, welt))
                if self.rad_pub is not None and self.zaehler % RAD_TAKT_TEILER == 0:
                    self.raeder()
            except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
                if len(zustand['fehler']) < 20:
                    zustand['fehler'].append(f'Anlage: {type(fehler).__name__}: {fehler}')

        def basis_zustand(self, motoren, cmd, jetzt):
            soll = motoren.sollwert_rpm(cmd)
            daten = {'cmd_v_mps': cmd[0], 'cmd_w_radps': cmd[1],
                     'motor_rpm_left': float(soll[0]), 'motor_rpm_right': float(-soll[1]),
                     'meas_motor_rpm_left': float(motoren.tempo[0]),
                     'meas_motor_rpm_right': float(-motoren.tempo[1]),
                     'encoder_position_left_u32': int(round(self.encoder[0])) & 0xFFFFFFFF,
                     'encoder_position_right_u32': int(round(self.encoder[1])) & 0xFFFFFFFF,
                     'encoder_counts_per_motor_revolution': 1000.0,
                     'timed_out': jetzt - zustand['cmd_zeit'] > BEFEHLSWAECHTER_S,
                     'encoder_feedback_ok': True}
            if kette_an:
                daten.update(antrieb_vertrag(stumm=jetzt < zustand['motoren_stumm_bis']))
            self.zustand_pub.publish(String(data=json.dumps(daten)))

        def raeder(self):
            """Raddrehung wie base_hardware (RAD_THEMA): dieselben Werte wie /odom; in einer
            Odometriepause schweigt sie wie die Odometrie (der Radleser liefert dann nichts)."""
            if odom_pause_aktiv(time.monotonic(), zustand['odom_pause_bis']):
                return
            with welt.lock:
                x, y, gier, v, w_ = odometrie_werte(welt)
            o = Odometry()
            o.header.stamp = self.get_clock().now().to_msg()
            o.header.frame_id, o.child_frame_id = 'odom', 'base_link'
            o.pose.pose.position.x, o.pose.pose.position.y = x, y
            o.pose.pose.orientation.z, o.pose.pose.orientation.w = (math.sin(gier / 2),
                                                                    math.cos(gier / 2))
            o.twist.twist.linear.x, o.twist.twist.angular.z = v, w_
            self.rad_pub.publish(o)

        def odometrie(self):
            if odom_pause_aktiv(time.monotonic(), zustand['odom_pause_bis']):
                zustand['odom_ausgelassen'] += 1
                return
            with welt.lock:
                # Ohne stoerungen.odometrie genau die Rechnung von vorher
                x, y, gier, v, w_ = odometrie_werte(welt)
                abweichung = None if welt.odometrie is None else odom_abweichung(welt)
            if abweichung is not None:
                groesste = zustand['odom_abweichung_max']
                groesste[0], groesste[1] = (max(groesste[0], abweichung[0]),
                                            max(groesste[1], abweichung[1]))
                odom_verlauf.append((round(jetzt_s(), 3), round(x, 4), round(y, 4),
                                     round(gier, 4)))
            stempel = self.get_clock().now().to_msg()
            t = TransformStamped()
            t.header.stamp, t.header.frame_id, t.child_frame_id = stempel, 'odom', 'base_link'
            t.transform.translation.x, t.transform.translation.y = x, y
            t.transform.rotation.z, t.transform.rotation.w = math.sin(gier / 2), math.cos(gier / 2)
            self.tf.sendTransform(t)
            o = Odometry()
            o.header.stamp, o.header.frame_id, o.child_frame_id = stempel, 'odom', 'base_link'
            o.pose.pose.position.x, o.pose.pose.position.y = x, y
            o.pose.pose.orientation.z, o.pose.pose.orientation.w = (math.sin(gier / 2),
                                                                    math.cos(gier / 2))
            o.twist.twist.linear.x, o.twist.twist.angular.z = v, w_
            self.odom_pub.publish(o)

        def laser(self):
            try:
                if time.monotonic() < zustand['laser_pause_bis']:
                    return
                winkel, entfernung = welt.scan(int(sensor['strahlen']), bool(sensor['mastmaske']),
                                               float(sensor.get('laser_rauschen_m', 0.0)), zufall)
                if time.monotonic() < zustand['geist_bis']:
                    entfernung = geisterpunkte_einsetzen(winkel, entfernung,
                                                         zustand['geist_punkte'], LASER_TF)
                m = LaserScan()
                stempel = self.get_clock().now()
                if laser_versatz_ns:
                    stempel = Time(nanoseconds=stempel.nanoseconds + laser_versatz_ns,
                                   clock_type=stempel.clock_type)
                m.header.stamp = stempel.to_msg()
                m.header.frame_id = 'laser_frame'
                m.angle_min, m.angle_max = 0.0, float(winkel[-1])
                m.angle_increment = float(winkel[1] - winkel[0])
                m.scan_time = 1.0 / float(sensor['laser_hz'])
                m.range_min, m.range_max = 0.05, 25.0
                m.ranges = entfernung.astype(np.float32).tolist()
                self.scan_pub.publish(m)
                # Seit Simulation Commit 34: Zeit des letzten Scans (Laserpause beim Umsehen)
                zustand['letzter_scan_s'] = round(jetzt_s(), 3)
            except Exception as fehler:  # noqa: BLE001
                if len(zustand['fehler']) < 20:
                    zustand['fehler'].append(f'Laser: {type(fehler).__name__}: {fehler}')

    class Beobachter(Node):
        """Liest mit; sendet nur, was die App auch sendet (list, upsert_room, NOT-AUS).

        Seit S3 nur in Szenarien mit Auftragsweg „direkt“ oder Ereignis „abbrechen“
        dazu auf /mission_manager/command_json (go_to_room, cancel) wie die App; sonst
        gibt es dort keinen Sender des Beobachters (Graph wie vorher).
        """

        def __init__(self):
            super().__init__(BEOBACHTER_KNOTEN)
            self.lock = threading.Lock()
            self.befehle = {t: [] for t in befehlsthemen}
            self.mission = None
            self.mission_zeit = None
            self.missionen = []           # (t, state, phase, message, active_command)
            self.restabstand_meldungen = 0
            self.ablehnungen = []         # (t, Text) neue last_rejection
            self.letzte_ablehnung = ''
            self.bereit = []              # (t, wert) bei Änderung
            self.bereit_wert = None
            self.notaus = []              # (t, wert) bei Änderung
            self.notaus_wert = None
            self.karten_status = None
            self.raum_status = None
            self.waechter = None
            self.waechter_verlauf = []    # (t, bereit, Gründe) bei Änderung
            self.plan = None
            self.plan_zeit = None
            self.plaene = 0
            self.plan_zeiten = []
            self.lokal = None
            self.lokal_zeit = None
            self.regler_boegen = []       # seit Türmessung: REGLER_BOGEN_SPALTEN
            self.kostenkarten = []        # seit Türmessung: (Kopf, tödliche Zellen)
            self.lokalisierer = []        # seit S6: (t, Zustand, Versuch, Kennung) bei Änderung
            self.lagepruefung = []        # seit Wiederfinden beobachten: LAGEPRUEFUNG_SPALTEN
            self.standort_waechter = []   # seit Wiederfinden pruefen: WAECHTER_SPALTEN
            self.standort_mission = []    # seit Wiederfinden pruefen: MISSION_SPALTEN
            self.standort_ablauf = []     # seit Simulation Commit 20 (suchen): ABLAUF_SPALTEN
            self.umsehen_fenster = []     # seit Simulation Commit 34 (umsehen): (t, Nummer)
            self.umsehen_knoten = []      # seit Simulation Commit 34: UMSEHEN_KNOTEN_SPALTEN
            self.sensorstand = []         # seit KONZEPT 10.42 (sensorkette): SENSORSTAND_SPALTEN
            self.fk_tor = []              # seit Simulation F14: FREIKOMMEN_TOR_SPALTEN
            self.fk_knoten = []           # seit Simulation F14: FREIKOMMEN_KNOTEN_SPALTEN
            q = QoSProfile(depth=50, reliability=ReliabilityPolicy.RELIABLE,
                           durability=DurabilityPolicy.VOLATILE)
            for thema in befehlsthemen:
                self.create_subscription(Twist, thema, self._befehl(thema), 50)
            self.create_subscription(String, '/mission_manager/status_json', self._mission, q)
            self.create_subscription(Bool, '/localization/ready', self._bereit, 20)
            self.create_subscription(Bool, '/safety/estop', self._notaus, fest)
            self.create_subscription(String, '/robot_map_manager/status_json',
                                     self._karten, fest)
            self.create_subscription(String, '/semantic_map/status_json', self._raeume, fest)
            self.create_subscription(String, '/localization/status_json', self._waechter, 10)
            self.create_subscription(NavPath, '/plan', self._plan, 10)
            self.create_subscription(OccupancyGrid, '/local_costmap/costmap', self._lokal,
                                     QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                                                durability=DurabilityPolicy.VOLATILE))
            # Seit Türmessung (KONZEPT 10.27): Vorausschau der Kollisionsprüfung des
            # Reglers, nur lesen
            self.create_subscription(NavPath, REGLER_BOGEN_THEMA, self._regler_bogen,
                                     QoSProfile(depth=50, reliability=ReliabilityPolicy.RELIABLE,
                                                durability=DurabilityPolicy.VOLATILE))
            if lokalisierer_noetig:
                # Status des global_scan_localizer (match_status_topic, wie er veröffentlicht)
                self.create_subscription(String, '/localization/global_scan_match_json',
                                         self._lokalisierer, fest)
            if lagepruefung_an:
                # Seit Wiederfinden beobachten: jede Probe der laufenden Lageprüfung (der
                # Lokalisierer sendet zuverlässig, Tiefe 1, transient local; Tiefe 10 hier,
                # damit bei einem langsamen Takt keine Probe verloren geht)
                self.create_subscription(
                    String, LAGEPRUEFUNG_THEMA, self._lagepruefung,
                    QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                               durability=DurabilityPolicy.TRANSIENT_LOCAL))
            if umsehen_an:
                # Seit Simulation Commit 34: Fenster-Nummer des Wächters (5 Hz, 0 = kein
                # Fenster) und Status des Umsehen-Knotens (5 Hz und bei Änderung), nur lesen
                self.create_subscription(UInt32, UMSEHEN_FENSTER_THEMA, self._fenster, 20)
                self.create_subscription(String, UMSEHEN_STATUS_THEMA, self._umsehen, 20)
            if freikommen_an:
                # Seit Simulation F14: Stand des Fahrtors (5 Hz und bei Änderung) und des Knotens
                # (dauerhaft, Tiefe 1, 2 Hz und bei Änderung), nur lesen
                self.create_subscription(String, FREIKOMMEN_TOR_STAND_THEMA, self._fk_tor, 50)
                self.create_subscription(
                    String, FREIKOMMEN_STAND_THEMA, self._fk_knoten,
                    QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE,
                               durability=DurabilityPolicy.TRANSIENT_LOCAL))
            if kette_an:
                # Seit KONZEPT 10.42: Stand der Sensorprüfung (nur lesen) und die Steuerung der
                # nachgespielten Sensorkette (Aussetzer der Radmessung)
                self.create_subscription(String, SENSORSTAND_THEMA, self._sensorstand, 20)
            self.sensor_steuerung = (self.create_publisher(
                String, SENSORKETTE_STEUER_THEMA, 10) if kette_an else None)
            self.karten_befehl = self.create_publisher(String, '/robot_map_manager/command_json', 10)
            self.raum_befehl = self.create_publisher(String, '/semantic_map/command_json', 10)
            self.notaus_anfrage = self.create_publisher(Bool, '/safety/estop_request', 10)
            self.auftrag_befehl = (self.create_publisher(
                String, '/mission_manager/command_json', 10) if befehlsthema_noetig else None)
            self.tf_puffer = Buffer()
            self.tf_hoerer = TransformListener(self.tf_puffer, self)
            self.zustand_dienste = {n: self.create_client(GetState, f'/{n}/get_state')
                                    for n in LEBENSZYKLUS}

        def _befehl(self, thema):
            def aufnehmen(m):
                with self.lock:
                    self.befehle[thema].append((round(jetzt_s(), 3), float(m.linear.x),
                                                float(m.angular.z)))
            return aufnehmen

        def _mission(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            with self.lock:
                vorher = self.missionen[-1] if self.missionen else None
                kern = (daten.get('state'), daten.get('phase'), daten.get('message'))
                # Restabstand („Noch x m bis zum Raumziel.“) nur zählen, nicht jede Zeile
                nur_abstand = (vorher is not None and vorher[1:3] == kern[:2]
                               and RESTABSTAND.fullmatch(str(kern[2] or '')) is not None)
                if nur_abstand:
                    self.restabstand_meldungen += 1
                elif vorher is None or vorher[1:4] != kern:
                    self.missionen.append((round(jetzt_s(), 3), *kern,
                                           daten.get('active_command')))
                abgelehnt = str(daten.get('last_rejection') or '')
                if abgelehnt and abgelehnt != self.letzte_ablehnung:
                    self.ablehnungen.append((round(jetzt_s(), 3), abgelehnt))
                self.letzte_ablehnung = abgelehnt
                self.mission, self.mission_zeit = daten, time.monotonic()
                if standort_an:
                    # Seit Wiederfinden pruefen: Verlauf (Zustand, Meldung, Ablehnung, Standort)
                    zeile = mission_zeile(daten, jetzt_s())
                    if zeile_neu(self.standort_mission, zeile):
                        self.standort_mission.append(zeile)

        def _bereit(self, m):
            with self.lock:
                if m.data != self.bereit_wert:
                    self.bereit.append((round(jetzt_s(), 3), bool(m.data)))
                self.bereit_wert = bool(m.data)

        def _notaus(self, m):
            with self.lock:
                if m.data != self.notaus_wert:
                    self.notaus.append((round(jetzt_s(), 3), bool(m.data)))
                self.notaus_wert = bool(m.data)

        def _karten(self, m):
            try:
                self.karten_status = json.loads(m.data)
            except ValueError:
                pass

        def _raeume(self, m):
            try:
                self.raum_status = json.loads(m.data)
            except ValueError:
                pass

        def _waechter(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            eintrag = (daten.get('ready'), tuple(str(g) for g in daten.get('reasons') or ()))
            with self.lock:
                self.waechter = daten
                vorher = self.waechter_verlauf[-1][1:] if self.waechter_verlauf else None
                if eintrag != vorher and len(self.waechter_verlauf) < 400:
                    self.waechter_verlauf.append((round(jetzt_s(), 3), *eintrag))
                if standort_an:
                    # Seit Wiederfinden pruefen: Phase, Verlust, Lageprüfung, Stetigkeit, Schatten
                    zeile = waechter_zeile(daten, jetzt_s())
                    if zeile_neu(self.standort_waechter, zeile):
                        self.standort_waechter.append(zeile)
                if ablauf_an:
                    # Seit Simulation Commit 20: Ablauf „neu suchen“ (Fall, Zähler, Auftrag,
                    # Hilfe, Kostenkarte)
                    zeile = ablauf_zeile(daten, jetzt_s())
                    if zeile_neu(self.standort_ablauf, zeile):
                        self.standort_ablauf.append(zeile)

        def _plan(self, m):
            punkte = np.array([(p.pose.position.x, p.pose.position.y) for p in m.poses])
            with self.lock:
                self.plan, self.plan_zeit = punkte, jetzt_s()
                self.plaene += 1
                self.plan_zeiten.append(round(self.plan_zeit, 3))

        def _lokalisierer(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            eintrag = (daten.get('state'), daten.get('attempt'),
                       daten.get('global_initialization_id'))
            with self.lock:
                if ((not self.lokalisierer or tuple(self.lokalisierer[-1][1:]) != eintrag)
                        and len(self.lokalisierer) < 400):
                    self.lokalisierer.append((round(jetzt_s(), 3), *eintrag))

        def _lagepruefung(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            zeile = lagepruefung_probe(daten, jetzt_s(), start_wand)
            with self.lock:
                if zeile is not None and len(self.lagepruefung) < LAGEPRUEFUNG_MAX:
                    self.lagepruefung.append(zeile)

        def _fenster(self, m):
            nummer = int(m.data)
            with self.lock:
                if (not self.umsehen_fenster or self.umsehen_fenster[-1][1] != nummer) \
                        and len(self.umsehen_fenster) < 4000:
                    self.umsehen_fenster.append((round(jetzt_s(), 3), nummer))

        def _umsehen(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            zeile = umsehen_knoten_zeile(daten, jetzt_s())
            with self.lock:
                if umsehen_zeile_neu(self.umsehen_knoten, zeile):
                    self.umsehen_knoten.append(zeile)

        def _sensorstand(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            zeile = sensorstand_zeile(daten, jetzt_s())
            with self.lock:
                if sensorstand_zeile_neu(self.sensorstand, zeile):
                    self.sensorstand.append(zeile)

        def _fk_tor(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            zeile = freikommen_tor_zeile(daten, jetzt_s())
            with self.lock:
                if freikommen_zeile_neu(self.fk_tor, zeile):
                    self.fk_tor.append(zeile)

        def _fk_knoten(self, m):
            try:
                daten = json.loads(m.data)
            except ValueError:
                return
            zeile = freikommen_knoten_zeile(daten, jetzt_s())
            with self.lock:
                if freikommen_zeile_neu(self.fk_knoten, zeile):
                    self.fk_knoten.append(zeile)

        def _lokal(self, m):
            i = m.info
            self.lokal = (np.asarray(m.data, dtype=np.int16).reshape(i.height, i.width),
                          i.resolution, i.origin.position.x, i.origin.position.y)
            self.lokal_zeit = jetzt_s()
            zeile = kostenkarte_zeile(self.lokal_zeit, m.data, i.width, i.height, i.resolution,
                                      i.origin.position.x, i.origin.position.y)
            with self.lock:
                if len(self.kostenkarten) < KOSTENKARTE_MAX:
                    self.kostenkarten.append(zeile)

        def _regler_bogen(self, m):
            zeile = regler_bogen_zeile(jetzt_s(), [(p.pose.position.x, p.pose.position.y)
                                                   for p in m.poses])
            with self.lock:
                if len(self.regler_boegen) < REGLER_BOGEN_MAX:
                    self.regler_boegen.append(zeile)

        def senden(self, kanal, daten):
            kanal.publish(String(data=json.dumps(daten, ensure_ascii=False)))

        def semantik(self):
            return (self.raum_status or {}).get('semantic_map') or {}

        def karten_abdruck(self):
            return (((self.karten_status or {}).get('map') or {}).get('summary') or {}).get(
                'fingerprint')

        def lebenszyklus(self, name):
            dienst = self.zustand_dienste[name]
            if not dienst.service_is_ready():
                return None
            zukunft = dienst.call_async(GetState.Request())
            ende = time.monotonic() + 2.0
            while not zukunft.done() and time.monotonic() < ende:
                time.sleep(.02)
            return zukunft.result().current_state.label if zukunft.done() else None

        def parameter(self, knoten, namen):
            """Wirksame Parameterwerte eines Knotens (GetParameters), nur lesen.

            Je Name eine Anfrage: rclpy beantwortet eine Sammelanfrage leer, sobald
            ein Name nicht deklariert ist; dann steht hier „nicht deklariert“.
            """
            from rcl_interfaces.msg import ParameterType
            from rcl_interfaces.srv import GetParameters
            dienst = self.create_client(GetParameters, f'/{knoten}/get_parameters')
            try:
                if not dienst.wait_for_service(timeout_sec=3.0):
                    return None
                werte = {}
                for name in namen:
                    zukunft = dienst.call_async(GetParameters.Request(names=[name]))
                    ende = time.monotonic() + 3.0
                    while not zukunft.done() and time.monotonic() < ende:
                        time.sleep(.02)
                    if not zukunft.done():
                        werte[name] = 'keine Antwort'
                        continue
                    antwort = zukunft.result().values
                    if not antwort:
                        werte[name] = 'nicht deklariert'
                        continue
                    p = antwort[0]
                    werte[name] = {
                        ParameterType.PARAMETER_BOOL: lambda: p.bool_value,
                        ParameterType.PARAMETER_INTEGER: lambda: p.integer_value,
                        ParameterType.PARAMETER_DOUBLE: lambda: p.double_value,
                        ParameterType.PARAMETER_STRING: lambda: p.string_value,
                        ParameterType.PARAMETER_STRING_ARRAY: lambda: list(p.string_array_value),
                        ParameterType.PARAMETER_DOUBLE_ARRAY: lambda: list(p.double_array_value),
                    }.get(p.type, lambda: 'nicht gesetzt')()
                return werte
            finally:
                self.destroy_client(dienst)

        def _antwort(self, dienst, anfrage, sekunden=3.0):
            zukunft = dienst.call_async(anfrage)
            ende = time.monotonic() + sekunden
            while not zukunft.done() and time.monotonic() < ende:
                time.sleep(.02)
            return zukunft.result() if zukunft.done() else None

        def alle_parameter(self, voll):
            """Alle Parameter eines Knotens (ListParameters, GetParameters), nur lesen.

            -> {Name: Wert} oder ein Text, wenn der Knoten nicht antwortet (seit S4).
            """
            from rcl_interfaces.srv import GetParameters, ListParameters
            liste = self.create_client(ListParameters, f'{voll}/list_parameters')
            holen = self.create_client(GetParameters, f'{voll}/get_parameters')
            try:
                if not (liste.wait_for_service(timeout_sec=3.0)
                        and holen.wait_for_service(timeout_sec=3.0)):
                    return 'Parameterdienste antworten nicht'
                antwort = self._antwort(liste, ListParameters.Request(depth=0))
                if antwort is None:
                    return 'keine Antwort (list_parameters)'
                namen = sorted(antwort.result.names)
                werte = {}
                for i in range(0, len(namen), 50):
                    teil = namen[i:i + 50]
                    antwort = self._antwort(holen, GetParameters.Request(names=teil))
                    if antwort is None or len(antwort.values) != len(teil):
                        return f'keine vollständige Antwort (get_parameters, {teil[0]} …)'
                    werte.update({n: parameter_wert(p) for n, p in zip(teil, antwort.values)})
                return werte
            finally:
                self.destroy_client(liste)
                self.destroy_client(holen)

        def abzug_lesen(self):
            """Knoten, je Knoten alle Parameter, alle Themen mit Sendern und Empfängern.

            Ohne die Knoten der Simulation und mitlesende Werkzeuge abzufragen (sie
            fehlen im Abzug ohnehin); ein Knoten ohne Parameterdienste (tf2_ros-
            Hilfsknoten) wird nicht abgewartet. -> (Knoten, Parameter, Themen) roh
            """
            rp = pruef_modul()
            knoten, parameter, themen = [], {}, {}
            for name, namensraum in self.get_node_names_and_namespaces():
                voll = voller_name(namensraum, name)
                knoten.append(voll)
                if name in (ANLAGE_KNOTEN, BEOBACHTER_KNOTEN) or rp.ist_beobachter(name):
                    continue
                try:
                    dienste = {d for d, _ in self.get_service_names_and_types_by_node(
                        name, namensraum)}
                except Exception:  # noqa: BLE001 - Knoten eben verschwunden
                    dienste = set()
                if not {f'{voll}/list_parameters', f'{voll}/get_parameters'} <= dienste:
                    parameter[voll] = KEINE_PARAMETERDIENSTE
                    continue
                parameter[voll] = self.alle_parameter(voll)
            for thema, typen in self.get_topic_names_and_types():
                themen[thema] = {
                    'typen': sorted(typen),
                    'sender': [voller_name(i.node_namespace, i.node_name)
                               for i in self.get_publishers_info_by_topic(thema)],
                    'empfaenger': [voller_name(i.node_namespace, i.node_name)
                                   for i in self.get_subscriptions_info_by_topic(thema)]}
            return knoten, parameter, themen

        def amcl_pose(self):
            try:
                t = self.tf_puffer.lookup_transform('map', 'base_link', Time())
            except TransformException:
                return None
            q = t.transform.rotation
            gier = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
            return t.transform.translation.x, t.transform.translation.y, gier

    fremd = {'bis': -math.inf, 'v': 0.0, 'gesendet': 0}

    class Fremdsender(Node):
        """Seit Simulation F14 (Störung fremdsender_freikommen): sendet nur in den Fenstern der
        Ereignisse fremdsender gerade rückwärts mit v auf den Eingang Freikommen (20 Hz)."""

        def __init__(self):
            super().__init__(FREMDSENDER_KNOTEN)
            self.pub = self.create_publisher(Twist, FREMDSENDER_THEMA, 10)
            self.create_timer(FREMDSENDER_TAKT_S, self.takt,
                              callback_group=MutuallyExclusiveCallbackGroup())

        def takt(self):
            if time.monotonic() < fremd['bis']:
                m = Twist()
                m.linear.x = float(fremd['v'])
                self.pub.publish(m)
                fremd['gesendet'] += 1

    class Fehlwaechter(Node):
        """Seit Simulation Commit 34 (wf_umsehen_budget): gespielter fehlerhafter Wächter.

        Vor der ersten Freigabe (bis der Beobachter ready true gesehen hat): Fenster mit
        steigender Nummer (eine je vor_freigabe_fenster_alle_s) und reines Drehen auf den
        Sucheingang des Fahrtors, beides mit 20 Hz. Danach still, bis das Ereignis
        knoten_beenden den echten Wächter beendet hat; ab dann ready false (5 Hz) und Fenster
        ohne Ende, je eines alle fenster_alle_s ab nummer_ab (20 Hz). Er wertet nichts aus,
        er fordert nur."""

        def __init__(self, konfig):
            super().__init__(FEHLWAECHTER_KNOTEN)
            self.konfig = konfig
            self.fenster_pub = self.create_publisher(UInt32, UMSEHEN_FENSTER_THEMA, 10)
            self.befehl_pub = self.create_publisher(Twist, SUCHEINGANG_THEMA, 10)
            self.ready_pub = self.create_publisher(Bool, '/localization/ready', 10)
            self.bericht = {'vor_befehle': 0, 'vor_fenster': 0, 'vor_ende_s': None,
                            'nach_beginn_s': None, 'nach_fenster': [], 'ready_false': 0}
            self.letzte_ready = -math.inf
            self.create_timer(FEHLWAECHTER_TAKT_S, self.takt,
                              callback_group=MutuallyExclusiveCallbackGroup())

        def takt(self):
            try:
                t = jetzt_s()
                b = self.bericht
                with beob.lock:
                    frei_gesehen = any(w is True for _, w in beob.bereit)
                if not frei_gesehen:
                    nummer = 1 + int(t // float(self.konfig['vor_freigabe_fenster_alle_s']))
                    self.fenster_pub.publish(UInt32(data=nummer))
                    befehl = Twist()
                    befehl.angular.z = float(self.konfig['vor_freigabe_drehen_radps'])
                    self.befehl_pub.publish(befehl)
                    b['vor_befehle'] += 1
                    b['vor_fenster'] = max(b['vor_fenster'], nummer)
                    return
                if b['vor_ende_s'] is None:
                    b['vor_ende_s'] = round(t, 3)
                beendet = [x for x in ablauf.get('beendet') or ()
                           if x.get('knoten') == 'localization_guard']
                if not beendet:
                    return
                if b['nach_beginn_s'] is None:
                    b['nach_beginn_s'] = round(t, 3)
                if t - self.letzte_ready >= FEHLWAECHTER_READY_S:
                    self.ready_pub.publish(Bool(data=False))
                    self.letzte_ready = t
                    b['ready_false'] += 1
                nummer = int(self.konfig['nummer_ab']) + int(
                    (t - b['nach_beginn_s']) // float(self.konfig['fenster_alle_s']))
                if not b['nach_fenster'] or b['nach_fenster'][-1][1] != nummer:
                    b['nach_fenster'].append([round(t, 3), nummer])
                self.fenster_pub.publish(UInt32(data=nummer))
            except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
                if len(zustand['fehler']) < 20:
                    zustand['fehler'].append(f'Fehlwaechter: {type(fehler).__name__}: {fehler}')

    prozesse = Prozesse(ausgabe, umgebung)

    def warte(bedingung, sekunden, was, wiederhole=None, alle_s=2.0):
        ende = time.monotonic() + sekunden
        naechste = 0.0
        while time.monotonic() < ende:
            if wiederhole is not None and time.monotonic() >= naechste:
                wiederhole()
                naechste = time.monotonic() + alle_s
            wert = bedingung()
            if wert:
                return wert
            abgestuerzt = prozesse.abgestuerzt(erwartet_beendet=auftrag_prozesse)
            if abgestuerzt:
                raise RuntimeError(f'Prozess beendet beim Warten auf {was}: '
                                   + ', '.join(abgestuerzt))
            time.sleep(.1)
        raise TimeoutError(f'Zeit abgelaufen: {was} ({sekunden:.0f} s)')

    rclpy.init()
    anlage, beob = Anlage(), Beobachter()
    ausfuehrer = MultiThreadedExecutor(num_threads=4)
    ausfuehrer.add_node(anlage)
    ausfuehrer.add_node(beob)
    # Seit Simulation Commit 34: nur mit dem Szenarioschlüssel fehlwaechter ein Knoten mehr
    fehl = None
    if fehlwaechter:
        fehl = Fehlwaechter(fehlwaechter)
        ausfuehrer.add_node(fehl)
    # Seit Simulation F14: nur mit einem Ereignis fremdsender ein Knoten mehr
    fremdknoten = None
    if fremdsender_an:
        fremdknoten = Fremdsender()
        ausfuehrer.add_node(fremdknoten)
    threading.Thread(target=ausfuehrer.spin, daemon=True).start()

    def exe(paket, name):
        return str(Path(get_package_prefix(paket)) / 'lib' / paket / name)

    messung = {'bereit': False}
    stoerung = {'art': stoer.get('art'), 't_s': None}
    befehl_ende = None
    auftrag = None
    # Seit S3: Mitschrieb je Auftrag, Stand der Aufträge für den Ereignisplan, Folgen
    # von Ereignissen (Lösen, Entfernen), lage_verlauf (AMCL gegen wahr, 5 Hz)
    roh_auftraege = []
    auftrag_stand = {}
    folgen = []
    lage_verlauf = []
    ablauf = {'letzte_amcl': 0.0}
    weg_start = float(welt.travel)
    # Seit S4: Befehlskette (Sender und Empfänger) nach „bereit“, nach jedem Auftrag und
    # am Ende; nur Graph-Abfragen, in jedem Lauf festgehalten (Soll vor dem Start gerechnet)
    kette_lesungen = []
    # Seit KONZEPT 10.42: ausgelöste zufällige Aussetzer der Radmessung [(t, Dauer)]
    radluecken_gesetzt = []

    def kette_lesung(wann):
        eintrag = {'wann': wann, 't_s': round(jetzt_s(), 3)}
        # Seit der Nachbesserung: Knoten, die knoten_beenden vorher beendet hat, zählen in
        # dieser Lesung nicht (kette_vergleichen); alle anderen Endpunkte wie das Soll
        beendet = [b['knoten'] for b in ablauf.get('beendet') or ()]
        if beendet:
            eintrag['ohne_beendete'] = beendet
        try:
            ist = kette_lesen(beob, themen=tuple(kette_soll_lauf),
                              mitleser=(BEOBACHTER_KNOTEN,))
            eintrag.update(ist=ist, gruende=kette_vergleichen(ist, kette_soll_lauf, beendet))
            if status_stumm:
                # Soll und Lesung der Kette bleiben; ein Sender macht die Lesung falsch
                stumm = status_sender_lesen(beob, status_stumm)
                eintrag['status_stumm'] = stumm
                eintrag['gruende'] = eintrag['gruende'] + status_stumm_gruende(stumm)
        except Exception as grund:  # noqa: BLE001 - als Befund festhalten
            eintrag.update(ist=None, gruende=[
                f'Graph nicht lesbar: {type(grund).__name__}: {grund}'])
        kette_lesungen.append(eintrag)

    def abzug_nehmen():
        """Abzug des Produkts (seit S4, Entwurf 3.13), geschrieben nach produkt_abzug.json."""
        knoten_roh, parameter_roh, themen_roh = beob.abzug_lesen()
        # Nur absolute Pfade ersetzen (ein kurzer relativer Text träfe auch anderes)
        ersetzen = [(str(ausgabe.resolve()), '<ausgabe>'), (str(REPO), '<repo>'),
                    (str(gespeichert.version), '<fassung>'), (str(abdruck), '<fingerabdruck>')]
        if ausgabe.is_absolute():
            ersetzen.append((str(ausgabe), '<ausgabe>'))
        daten = abzug_bauen(knoten_roh, parameter_roh, themen_roh,
                            baeume_pruefsummen(parameter_roh), ersetzen=ersetzen,
                            weglassen=(ANLAGE_KNOTEN, BEOBACHTER_KNOTEN))
        git = (ergebnis.get('stand') or {}).get('git') or {}
        daten.update(szenario=szenario_id,
                     zeit=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                     stand={'head': git.get('head'),
                            'git_sauber': git.get('status_porcelain') == []})
        datei = ausgabe / 'produkt_abzug.json'
        datei.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding='utf-8')
        bericht = {'datei': datei.name, 'sha256': datei_sha256(datei),
                   'knoten': len(daten['knoten']), 'themen': len(daten['themen']),
                   'parameter': sum(len(p) for p in daten['parameter'].values()
                                    if isinstance(p, dict)),
                   'ohne_parameterdienste': sorted(k for k, p in daten['parameter'].items()
                                                   if not isinstance(p, dict))}
        if abzug_vergleich:
            bericht.update(abzug_mit_referenz(daten, abzug_referenz, szenario_id))
        return bericht
    try:
        prozesse.starte('scan_vereinheitlichen', [
            exe('amadeus_lidar_bringup', 'scan_vereinheitlichen'), '--ros-args',
            '-p', f'strahlen:={int(sensor["strahlen"])}'])
        if kette_an:
            prozesse.starte('sensorkette', [sys.executable,
                                            str(HIER / 'raumfahrt_sensorkette.py')])
        # Ohne Schalter ungleich der Vorgabe genau die vier Argumente von vorher (S4)
        prozesse.starte('launch', [sys.executable, '/opt/ros/jazzy/bin/ros2', 'launch', '-n',
                                   str(KERN), *start_argumente(karte_yaml, zusatz_datei,
                                                               schalter)])
        # 1. Kartenspeicher meldet die gespeicherte Fassung
        warte(lambda: beob.karten_abdruck() == abdruck, budget['start_s'],
              'Kartenspeicher meldet die Fassung')
        ergebnis['t_kartenspeicher_s'] = round(jetzt_s(), 2)
        # 2. Genau ein „list“ (wie die App beim Öffnen); bindet den Raumspeicher
        warte(lambda: beob.karten_befehl.get_subscription_count() > 0, 30,
              'Kartenspeicher hört auf Befehle')
        listen = 0

        def liste_senden():
            nonlocal listen
            listen += 1
            beob.senden(beob.karten_befehl, {'command': 'list', 'name': KARTEN_NAME,
                                             'request_id': f'sim-liste-{listen}'})

        liste_senden()
        gebunden = lambda: (beob.semantik().get('editable') and (  # noqa: E731
            beob.semantik().get('map_ref') or {}).get('fingerprint') == abdruck)
        try:
            warte(gebunden, 15, 'Raumspeicher bindet die Karte nach einem list')
        except TimeoutError:
            warte(gebunden, budget['bindung_s'], 'Raumspeicher bindet die Karte',
                  wiederhole=liste_senden, alle_s=5.0)
        ergebnis['list_gesendet'] = listen
        ergebnis['t_gebunden_s'] = round(jetzt_s(), 2)
        # 3. Räume mit Fahrziel anlegen (upsert_room wie die App)
        warte(lambda: beob.raum_befehl.get_subscription_count() > 0, 30,
              'Raumspeicher hört auf Befehle')
        for nummer, raum in enumerate(raeume, 1):
            revision = beob.semantik().get('revision')
            befehl = {'command': 'upsert_room', 'request_id': f'sim-raum-{nummer}',
                      'map_fingerprint': abdruck, 'base_revision': revision, 'room': raum}
            warte(lambda r=raum: any(x.get('name') == r['name'] and x.get('id') == r['id']
                                     for x in beob.semantik().get('rooms') or []),
                  30, f'Raum {raum["name"]} angelegt',
                  wiederhole=lambda b=befehl: beob.senden(beob.raum_befehl, b), alle_s=3.0)
        ergebnis['raeume_angelegt'] = [r['name'] for r in raeume]
        # 4. Stapel aktiv, Standort bestätigt, Auftrag annehmbar
        warte(lambda: all(beob.lebenszyklus(n) == 'active' for n in LEBENSZYKLUS),
              budget['start_s'], 'alle Lifecycle-Knoten aktiv')
        ergebnis['t_lebenszyklus_s'] = round(jetzt_s(), 2)
        warte(lambda: beob.bereit_wert is True, budget['lokalisierung_s'],
              'Wiederfinden bestätigt (/localization/ready)')
        ergebnis['t_lokalisiert_s'] = round(jetzt_s(), 2)

        def mission_bereit():
            m = beob.mission or {}
            sem = m.get('semantic_map') or {}
            return (m.get('state') == 'idle' and sem.get('available') is True
                    and sem.get('map_fingerprint') == abdruck
                    and sem.get('room_count') == len(raeume)
                    and time.monotonic() - (beob.mission_zeit or 0) < 1.0)

        warte(mission_bereit, 30, 'mission_manager kennt die Räume')
        warte(lambda: beob.notaus_wert is False, 10, 'NOT-AUS frei')
        warte(lambda: beob.notaus_anfrage.get_subscription_count() > 0, 10,
              'safety_monitor hört auf NOT-AUS-Anfragen')
        time.sleep(2.0)
        messung['bereit'] = True
        ergebnis['t_bereit_s'] = round(jetzt_s(), 2)
        pose_bereit = beob.amcl_pose()
        if pose_bereit is not None:
            ergebnis['lokalisierung_vor_fahrt_m'] = round(math.hypot(
                pose_bereit[0] - welt.pose[0], pose_bereit[1] - welt.pose[1]), 3)
        ergebnis['waechter_vor_fahrt'] = {k: (beob.waechter or {}).get(k) for k in (
            'state', 'global_initialization', 'reasons')}
        # Wirksame Werte (Beleg: nur die dokumentierte Abweichung ist aktiv)
        zeiten['parameter_abfrage'] = [round(jetzt_s(), 3), None]
        ergebnis['wirksame_parameter'] = {
            'cmd_vel_mission_gate': beob.parameter('cmd_vel_mission_gate', (
                'require_localization', 'allow_localization_search', 'require_near_field',
                'room_motion_without_near_field', 'require_hwt601_fusion', 'hwt601_active_drive',
                'hwt_development_contract', 'allow_explore_mission',
                'allow_stage3_motion_diagnostic', 'room_scan_frame', 'room_scan_min_valid_points',
                'explore_sensor_timeout_s', 'localization_timeout_s', 'estop_timeout_s')),
            'mission_manager': beob.parameter('mission_manager', (
                'enable_real_go_to_room', 'cancel_go_to_room_on_estop', 'enable_real_explore',
                'require_localization_for_real_go_to_room', 'localization_loss_grace_s')),
            'collision_monitor': beob.parameter('collision_monitor', (
                'observation_sources', 'polygons', 'StopVorne.points', 'StopVorne.min_points',
                'StopVorne.max_points', 'StopVorne.action_type', 'source_timeout',
                'cmd_vel_in_topic', 'cmd_vel_out_topic', 'laser.topic')),
            'localization_guard': beob.parameter('localization_guard', (
                'scan_timeout_s', 'require_global_scan_match', 'auto_global_localization')),
            'controller_server': beob.parameter('controller_server', (
                'FollowPath.desired_linear_vel', 'FollowPath.lookahead_dist',
                'FollowPath.use_collision_detection', 'FollowPath.allow_reversing',
                # K-6i: die Drehgrenze entscheidet über das Kreiseln; je Lauf festhalten
                'FollowPath.max_angular_accel', 'FollowPath.rotate_to_heading_angular_vel',
                'FollowPath.rotate_to_heading_min_angle',
                'general_goal_checker.xy_goal_tolerance', 'general_goal_checker.yaw_goal_tolerance',
                'progress_checker.plugin', 'failure_tolerance')),
            'velocity_smoother': beob.parameter('velocity_smoother', (
                'max_velocity', 'max_decel', 'feedback')),
        }
        zeiten['parameter_abfrage'][1] = round(jetzt_s(), 3)
        if fristen_liste:
            # Seit S6: Fristen des Produkts für Grenzen „frist_aus“ (nur gelesen, wo nötig)
            fristen = {}
            for knoten_f, parameter_f in fristen_liste:
                werte_f = beob.parameter(knoten_f, (parameter_f,))
                fristen[frist_schluessel(knoten_f, parameter_f)] = (
                    None if werte_f is None else werte_f.get(parameter_f))
            ergebnis['fristen_aus'] = fristen
        # Seit S4: Nachweis je Schalterwert (nur mit „schalter“), Befehlskette (jeder
        # Lauf, nur Graph), Abzug des Produkts (mit --abzug oder mit „schalter“, alle
        # auf Vorgabe); ohne „schalter“ und ohne --abzug nur die Kette (Millisekunden)
        if mit_schalter:
            soll_nachweis = nachweis_soll(schalter)
            ergebnis['schalter_nachweis'] = nachweis_pruefen(
                soll_nachweis,
                [voller_name(ns, n) for n, ns in beob.get_node_names_and_namespaces()],
                {k: beob.parameter(k, tuple(p)) for k, p in soll_nachweis['parameter'].items()})
        kette_lesung('bereit')
        if abzug or abzug_vergleich:
            zeiten['produkt_abzug'] = [round(jetzt_s(), 3), None]
            ergebnis['produkt_abzug'] = abzug_nehmen()
            zeiten['produkt_abzug'][1] = round(jetzt_s(), 3)
        # Bild vor der Fahrt; Anfang und Ende festhalten (Verspätungen des Anlagentakts zuordnen)
        zeiten['bild_vor_fahrt'] = [round(jetzt_s(), 3), None]
        bild_schreiben(ausgabe / 'karte.png', gitter, ursprung, aufloesung, welt, [], ziel=ziel)
        zeiten['bild_vor_fahrt'][1] = round(jetzt_s(), 3)

        # 5. Aufträge nacheinander (seit S3, Entwurf 3.9). Ohne „auftraege“ genau einer
        # über das Werkzeug wie am Roboter, sofort nach dem Nachweis: der Ablauf von
        # vorher. Die alte Störung gilt nur im ersten Auftrag. Nebenher: lage_verlauf
        # (5 Hz, AMCL gegen wahr) und, nur mit „ereignisse“, der Ereignisplan.
        raum_ids = {r['name']: r['id'] for r in raeume}
        if befehlsthema_noetig:
            warte(lambda: beob.auftrag_befehl.get_subscription_count() > 0, 10,
                  'mission_manager hört auf Aufträge (direkt)')
        if ereignisplan is not None:
            ablauf['melder'] = Bewegungsmelder(TOR_PHASEN)
            if ereignisplan.hat_art('versetzen'):
                # Maß des Starts an der alten Lage nach dem Sprung (Entwurf 3.3)
                if str(REPO / 'src' / 'robot_navigation') not in sys.path:
                    sys.path.insert(0, str(REPO / 'src' / 'robot_navigation'))
                from robot_navigation.global_scan_matcher import MapScorer
                ablauf['scorer'] = MapScorer(gitter, aufloesung, ursprung[0], ursprung[1], 0.0)
        ablauf['t_beginn_s'] = round(jetzt_s(), 3)
        # Seit KONZEPT 10.42: zufällige Aussetzer ab hier (ohne sie leer)
        t_kette = jetzt_s()
        radluecken_offen = radluecken_ziehen(sensorkette, 3600.0)
        amcl_fehler = []
        lokal_ueber_kiste = []

        def amcl_probe(t):
            """Höchstens alle 0,2 s AMCL gegen wahr nach lage_verlauf -> (AMCL, wahr) / None."""
            if time.monotonic() - ablauf['letzte_amcl'] < .2:
                return None
            ablauf['letzte_amcl'] = time.monotonic()
            p = beob.amcl_pose()
            with welt.lock:
                wahr = welt.pose.copy()
            lage_verlauf.append((
                round(t, 2),
                None if p is None else round(math.hypot(p[0] - wahr[0], p[1] - wahr[1]), 4),
                None if p is None else round(gier_abstand(p[2], wahr[2]), 4),
                beob.bereit_wert, (beob.mission or {}).get('state')))
            return p, wahr

        def radmessung_aus(dauer_s):
            """Seit KONZEPT 10.42: Radmessung so lange aussetzen lassen (raumfahrt_sensorkette)."""
            beob.sensor_steuerung.publish(String(data=json.dumps({'rad_aus_s': dauer_s})))

        def radluecken_ausloesen(t):
            """Seit KONZEPT 10.42: fällige zufällige Aussetzer auslösen (sensorkette.radluecken)."""
            while radluecken_offen and t >= t_kette + radluecken_offen[0][0]:
                _, dauer = radluecken_offen.pop(0)
                radmessung_aus(dauer)
                radluecken_gesetzt.append([round(t, 3), dauer])

        def ereignis_ausfuehren(ereignis, t):
            """Ein fälliges Ereignis ausführen (Entwurf 3.9); Ergebnis in den Plan."""
            art_e, kennung = ereignis['art'], ereignis['id']
            if art_e == 'versetzen':
                amcl = beob.amcl_pose()
                with welt.lock:
                    alt = welt.pose.copy()
                    raum = welt.raum_von(alt[:2])
                    try:
                        ziel_v = versatz_ziel(alt, None if raum is None else welt.raeume[raum],
                                              ereignis['versatz'])
                        # Seit Wiederfinden Commit 15: die Drehung über die Zeit des Tragens
                        # verteilt (TRAGEN_DREHRATE_RADPS), nicht als Sprung der Odometrie
                        # Seit Simulation Commit 24: gerade getragen über Sekunden (ohne
                        # Drehung, nichts springt; raumfahrt_stoerungen.GERADE_TRAGEN_SCHLUESSEL)
                        gerade = ereignis.get('gerade_getragen') or {}
                        sprung = welt.versetzen(
                            ziel=ziel_v, kreisel_sieht_drehung=ereignis['kreisel_sieht_drehung'],
                            drehrate_radps=TRAGEN_DREHRATE_RADPS,
                            gerade_tragen_s=gerade.get('dauer_s'), ueber=gerade.get('ueber') or ())
                    except NichtImStand as fehler:
                        ereignisplan.versuch(kennung, str(fehler))   # bleibt offen
                        return
                    except ValueError as fehler:
                        ereignisplan.nicht_ausfuehrbar(kennung, t, str(fehler))
                        return
                # Wandtrefferquote des Starts: Scan (ohne Rauschen) von der neuen wahren
                # Lage, gerechnet an der alten; daraus die Vorhersage (Entwurf 3.3). Seit
                # Commit 15 von der Lage nach dem Tragen (mit der ganzen Drehung)
                winkel, entfernung = welt.scan_bei(sprung['nach'], int(sensor['strahlen']),
                                                   bool(sensor['mastmaske']))
                score, quote = quote_an_lage(ablauf['scorer'], scan_punkte(winkel, entfernung), alt)
                versatz = ereignis['versatz']
                ereignisplan.ausgefuehrt(
                    kennung, t, raum=raum, form=versatz['form'], stufe=versatz['stufe'],
                    zelle=None if versatz['zelle'] is None else list(versatz['zelle']),
                    blinde_zelle=versatz['blinde_zelle'], sprung=sprung,
                    quote_alte_lage=round(quote, 4), score_alte_lage=round(score, 4),
                    vorhersage=quote_klasse(quote),
                    amcl_fehler_vorher_m=None if amcl is None else round(
                        math.hypot(amcl[0] - alt[0], amcl[1] - alt[1]), 4),
                    # seit der Nachbesserung: AMCL-Lage vor dem Sprung (ziel_lagen)
                    amcl_vorher=None if amcl is None else [round(float(v), 4) for v in amcl])
            elif art_e == 'notaus':
                beob.notaus_anfrage.publish(Bool(data=True))     # wie die App
                with welt.lock:
                    v_jetzt, w_jetzt = float(welt.velocity[0]), float(welt.velocity[1])
                ereignisplan.ausgefuehrt(kennung, t, v=round(v_jetzt, 4), w=round(w_jetzt, 4))
                if ereignis.get('loesen_nach_s') is not None:
                    folgen.append({'t': t + ereignis['loesen_nach_s'], 'art': 'notaus_loesen',
                                   'id': kennung})
            elif art_e == 'abbrechen':
                # genau eine Nachricht wie die App (raumfahrt_stoerungen.abbrechen_ausfuehren)
                abbrechen_ausfuehren(beob.senden, beob.auftrag_befehl, ereignisplan, kennung, t)
            elif art_e in ('laserpause', 'odom_pause'):
                feld = 'laser_pause_bis' if art_e == 'laserpause' else 'odom_pause_bis'
                zustand[feld] = max(zustand[feld], time.monotonic() + ereignis['dauer_s'])
                extra = {}
                if art_e == 'laserpause' and umsehen_an:
                    # Seit Simulation Commit 34: Zeit des letzten Scans vor der Pause
                    # (Ausgang des Fahrtors null binnen 0,85 s danach, Entwurf 6.3)
                    extra['t_letzter_scan_s'] = zustand.get('letzter_scan_s')
                ereignisplan.ausgefuehrt(kennung, t, t_ende_s=round(t + ereignis['dauer_s'], 3),
                                         **extra)
            elif art_e == 'geisterpunkte':
                # Seit KONZEPT 10.42: Punkte hinter dem Mast, die danach kein Strahl löscht
                zustand['geist_punkte'] = tuple(tuple(p) for p in ereignis['punkte'])
                zustand['geist_bis'] = time.monotonic() + ereignis['dauer_s']
                ereignisplan.ausgefuehrt(kennung, t, punkte=len(ereignis['punkte']),
                                         t_ende_s=round(t + ereignis['dauer_s'], 3))
            elif art_e in SENSORKETTE_ARTEN:
                # Seit KONZEPT 10.42: Die Radmessung bleibt aus (der Treiber meldet sich weiter
                # gesund) oder die Motoren schweigen (NOT-AUS am Gerät: Amadeus steht, die
                # Messung fehlt, der Treiber meldet es)
                if art_e == 'motoren_stumm':
                    zustand['motoren_stumm_bis'] = time.monotonic() + ereignis['dauer_s']
                radmessung_aus(ereignis['dauer_s'])
                with welt.lock:
                    v_jetzt, w_jetzt = float(welt.velocity[0]), float(welt.velocity[1])
                ereignisplan.ausgefuehrt(kennung, t, dauer_s=ereignis['dauer_s'],
                                         t_ende_s=round(t + ereignis['dauer_s'], 3),
                                         v=round(v_jetzt, 4), w=round(w_jetzt, 4))
            elif art_e == 'knoten_beenden':
                # Seit S6 (Entwurf 3.9): genau ein SIGKILL an genau einen geprüften Prozess
                # des Kerns im eigenen PID-Namensraum (raumfahrt_stoerungen.knoten_beenden)
                start_p = next((p for n, p, _, _ in prozesse.liste if n == 'launch'), None)
                if start_p is None or start_p.poll() is not None:
                    ereignisplan.nicht_ausfuehrbar(kennung, t, 'Start läuft nicht')
                    return
                with welt.lock:
                    v_jetzt, w_jetzt = float(welt.velocity[0]), float(welt.velocity[1])
                r = knoten_beenden(ereignis['knoten'], start_p.pid,
                                   erlaubt=knoten_beenden_erlaubt(),
                                   im_namensraum=im_eigenen_pid_namensraum())
                if not r['gesendet']:
                    ereignisplan.nicht_ausfuehrbar(kennung, t, r['grund'])
                    return
                ablauf.setdefault('beendet', []).append(
                    {'id': kennung, 'knoten': r['knoten'], 'pid': r['pid'], 't_s': round(t, 3)})
                ereignisplan.ausgefuehrt(kennung, t, knoten=r['knoten'], pid=r['pid'],
                                         signal=r['signal'], v=round(v_jetzt, 4),
                                         w=round(w_jetzt, 4))
            elif art_e == 'fremdsender':
                # Seit Simulation F14: der fremde Sender sendet dauer_s lang (Knoten Fremdsender)
                fremd['v'] = ereignis['v']
                fremd['bis'] = time.monotonic() + ereignis['dauer_s']
                with beob.lock:
                    m_jetzt = dict(beob.mission or {})
                ereignisplan.ausgefuehrt(kennung, t, v=ereignis['v'],
                                         t_ende_s=round(t + ereignis['dauer_s'], 3),
                                         mission=m_jetzt.get('state'))
            elif art_e == 'sperre' and 'hinter' in ereignis:
                # Seit Simulation F14: Kasten hinter Amadeus, relativ zur wahren Lage gesetzt
                with welt.lock:
                    pose = welt.pose.copy()
                rechteck = hinter_rechteck(pose, ereignis['hinter'])
                box = rectangle(*rechteck)
                with welt.lock:
                    frei = kontur_freiraum(welt.pose.copy(), [box])
                if frei <= 0.05:                                   # nie auf Amadeus selbst
                    ereignisplan.versuch(kennung, 'Kasten läge auf Amadeus')
                    return
                welt.sperre(rechteck)
                ereignisplan.ausgefuehrt(kennung, t, rechteck=[round(v, 3) for v in rechteck],
                                         pose=[round(float(v), 3) for v in pose],
                                         abstand_koerper_m=round(frei, 3))
            elif art_e == 'sperre' and 'mensch' in ereignis:
                # Seit Wiederfinden pruefen: ein Mensch, relativ zu Amadeus gesetzt; bewegt
                # wird er in nebenher (menschen_bewegen), bis er gegangen ist
                m = ereignis['mensch']
                mensch = Mensch(m['form'], m['abstand_m'], seite=m.get('seite'),
                                dauer_s=m.get('dauer_s'))
                with welt.lock:
                    pose = welt.pose.copy()
                    grund = mensch.beginnen(t, pose, lambda k: welt.frei(rectangle(*k), 0.02),
                                            lambda k: kontur_freiraum(pose, [rectangle(*k)]))
                    if grund is not None:
                        ereignisplan.versuch(kennung, grund)      # bleibt offen
                        return
                    gesetzt = welt.sperre(mensch.kasten())
                ablauf.setdefault('menschen', []).append(
                    {'id': kennung, 'mensch': mensch, 'box': gesetzt})
                ereignisplan.ausgefuehrt(kennung, t, form=m['form'], abstand_m=m['abstand_m'],
                                         pose=[round(float(v), 3) for v in pose],
                                         kasten=[round(v, 3) for v in mensch.kasten()])
            elif art_e == 'sperre':
                box = rectangle(*ereignis['rechteck'])
                with welt.lock:
                    frei = kontur_freiraum(welt.pose.copy(), [box])
                if frei <= 0.05:                                   # nie auf Amadeus selbst
                    ereignisplan.versuch(kennung, 'Sperre läge auf Amadeus')
                    return
                gesetzt = welt.sperre(ereignis['rechteck'])
                ereignisplan.ausgefuehrt(kennung, t, abstand_koerper_m=round(frei, 3))
                if ereignis.get('entfernen_nach_s') is not None:
                    folgen.append({'t': t + ereignis['entfernen_nach_s'],
                                   'art': 'sperre_entfernen', 'id': kennung, 'box': gesetzt})

        def folgen_ausfuehren(t):
            for folge in [f for f in folgen if t >= f['t']]:
                folgen.remove(folge)
                if folge['art'] == 'notaus_loesen':
                    beob.notaus_anfrage.publish(Bool(data=False))
                    ereignisplan.ergaenzen(folge['id'], t_loesen_s=round(t, 3))
                    if (szenario.get('erwartet') or {}).get('notaus_ereignisse'):
                        # Seit S6: die Ruhe nach dem Lösen beobachten, bevor der Lauf endet
                        folgen.append({'t': t + NOTAUS_RUHE_S + 0.5, 'art': 'beobachten',
                                       'id': folge['id']})
                elif folge['art'] == 'sperre_entfernen' and welt.sperre_entfernen(folge['box']):
                    ereignisplan.ergaenzen(folge['id'], t_entfernt_s=round(t, 3))

        def menschen_bewegen(t):
            """Seit Wiederfinden pruefen: jeden Menschen (Sperre mit mensch) einen Schritt
            weiter; der Kasten in der Welt wird ersetzt, ein gegangener entfernt."""
            for eintrag in list(ablauf.get('menschen') or ()):
                mensch = eintrag['mensch']
                with welt.lock:
                    pose = welt.pose.copy()
                    welt.sperre_entfernen(eintrag['box'])
                    kasten = mensch.schritt(t, pose, lambda k: welt.frei(rectangle(*k), 0.02),
                                            lambda k: kontur_freiraum(pose, [rectangle(*k)]))
                    eintrag['box'] = None if kasten is None else welt.sperre(kasten)
                if kasten is None:
                    ablauf['menschen'].remove(eintrag)
                    ereignisplan.ergaenzen(eintrag['id'], t_gegangen_s=round(t, 3),
                                           **mensch.bericht())

        def nebenher(t):
            """Ereignisplan: Bewegung messen, Fälliges ausführen, Folgen (ohne Plan nichts)."""
            if radluecken_offen:
                radluecken_ausloesen(t)
            if ereignisplan is None:
                return
            if ablauf.get('menschen'):
                menschen_bewegen(t)
            if ablauf.get('beendet'):
                # Seit S6: Endet durch knoten_beenden der Start selbst, ist das ein Fehler
                # des Laufs (Entwurf 4, 9.); weiter beim Abbau
                start_p = next((p for n, p, _, _ in prozesse.liste if n == 'launch'), None)
                if start_p is not None and start_p.poll() is not None:
                    raise RuntimeError('Start endete nach knoten_beenden ('
                                       + ', '.join(b['knoten'] for b in ablauf['beendet'])
                                       + f') mit Rückgabe {start_p.returncode}')
            with welt.lock:
                v_jetzt, w_jetzt = float(welt.velocity[0]), float(welt.velocity[1])
                pose = welt.pose.copy()
                weg = float(welt.travel)
            m_jetzt = beob.mission or {}
            melder = ablauf['melder']
            bewegung = melder.aktualisieren(t, v_jetzt, w_jetzt, beob.bereit_wert,
                                            m_jetzt.get('state'), m_jetzt.get('phase'))
            stand = {n: dict(z, gefahren_m=weg - z['weg_start']) for n, z in auftrag_stand.items()}
            lage_jetzt = {'t': t, 't_bereit': ergebnis.get('t_bereit_s'), 'auftraege': stand,
                          'v': v_jetzt, 'steht': melder.steht,
                          'tuer': tuer_von(welt.durchgaenge, pose[:2]), 'bewegung': bewegung}
            for ereignis in ereignisplan.faellig(lage_jetzt):
                ereignis_ausfuehren(ereignis, t)
            folgen_ausfuehren(t)

        def tick():
            t_jetzt = jetzt_s()
            amcl_probe(t_jetzt)
            nebenher(t_jetzt)

        def urteil_seit(urteil, ab):
            """Seit Wiederfinden pruefen: Zeit der ersten Probe der Lageprüfung mit diesem
            Urteil nach ``ab`` (Empfang beim Beobachter) oder None."""
            with beob.lock:
                return next((p[0] for p in beob.lagepruefung
                             if p[0] > ab and p[2] == urteil), None)

        def warten(a, roh):
            """Wartebedingung vor dem Senden -> True: senden; False: nicht senden
            (raumfahrt_stoerungen.warten_auf; markiert nicht_gesendet_frist selbst)."""
            return warten_auf(a, roh, jetzt_s, lambda: beob.bereit_wert, tick,
                              urteil_seit=urteil_seit)

        def nachspiel():
            """Nach dem letzten Auftrag: offene Ereignisse, die noch eintreten können, und
            ihre Folgen abwarten, danach nachlauf_s beobachten; höchstens fahrt_s."""
            t0 = jetzt_s()
            ergebnis['nachspiel_s'] = [round(t0, 3), None]
            while jetzt_s() - t0 < budget['fahrt_s']:
                letzte = ereignisplan.letzte_ausfuehrung()
                if (not ereignisplan.koennen_noch(auftrag_stand) and not folgen
                        and not ablauf.get('menschen')
                        and (letzte is None or jetzt_s() - letzte >= budget['nachlauf_s'])):
                    break
                time.sleep(.05)
                tick()
            ergebnis['nachspiel_s'][1] = round(jetzt_s(), 3)

        abbruch = None
        for auftrag_n in auftraege:
            nummer, erster = auftrag_n['nummer'], auftrag_n['nummer'] == 1
            roh = {'nummer': nummer, 'raum': auftrag_n['raum'], 'weg': auftrag_n['weg'],
                   'warte_auf': auftrag_n['warte_auf']}
            roh_auftraege.append(roh)
            if abbruch is not None:
                roh['nicht_erreicht'] = abbruch
                continue
            if not warten(auftrag_n, roh):
                continue                                # nicht_gesendet_frist (warten_auf)
            weg_start_n = float(welt.travel)
            roh.update(weg_start=weg_start_n, kontakte_vorher=welt.kontakt_schritte)
            t_senden = jetzt_s()
            proz = None
            if auftrag_n['weg'] == 'werkzeug':
                # wie am Roboter (erster Auftrag wie vorher: Prozess „raumauftrag“)
                proz = prozesse.starte(auftrag_prozesse[nummer - 1], [
                    sys.executable, str(RAUMAUFTRAG), '--raum', auftrag_n['raum'], '--dauer',
                    str(int(budget['fahrt_s']))])
            else:
                # genau eine Nachricht wie die App, ohne Vorprüfung
                beob.senden(beob.auftrag_befehl, {
                    'type': 'go_to_room', 'room': auftrag_n['raum'],
                    'room_id': raum_ids[auftrag_n['raum']]})
            roh['t_gesendet_s'] = round(t_senden, 3)
            if erster:
                weg_start, t_auftrag, auftrag = weg_start_n, t_senden, proz
                ergebnis['t_auftrag_s'] = round(t_auftrag, 2)
            auftrag_stand[nummer] = {'laeuft': False, 'weg_start': weg_start_n, 't_ende': None}
            lief = False
            t_ende = None
            t_ruhe_ab = None
            ruhe_s = 0.0
            abgelehnt = None
            frist = time.monotonic() + budget['fahrt_s'] + 30
            while time.monotonic() < frist:
                time.sleep(.05)
                t = jetzt_s()
                m = beob.mission or {}
                unser = (m.get('active_command') or {}).get('type') == 'go_to_room'
                if m.get('state') == 'running' and unser:
                    lief = True
                if lief and t_ende is None and m.get('state') in ENDZUSTAENDE:
                    t_ende = t
                auftrag_stand[nummer].update(
                    laeuft=lief and t_ende is None,
                    t_ende=t_ende if t_ende is not None else (
                        None if abgelehnt is None else abgelehnt[0]))
                probe = amcl_probe(t)
                if probe is not None and erster:
                    p, wahr = probe
                    if p is not None and lief and t_ende is None:
                        amcl_fehler.append((round(t, 2), round(math.hypot(p[0] - wahr[0],
                                                                          p[1] - wahr[1]), 4),
                                            round(gier_abstand(p[2], wahr[2]), 4)))
                    if (welt.hohe_kisten and beob.lokal is not None
                            and len(lokal_ueber_kiste) < 400):
                        lokal_ueber_kiste.append((round(t, 2), kostenkarte_ueber(
                            beob.lokal, welt.welt_zu_odom(welt.hohe_kisten[0]))))
                nebenher(t)
                # Kein Bild während der Fahrt: Zeichnen hält den GIL und verspätet den
                # 100-Hz-Takt der Anlage (gemessen bis 0,17 s); Bild vor und nach der Fahrt.
                # --- Störungen (alter Zweig) ---
                art = stoer.get('art') if erster else None   # alte Störung nur im ersten Auftrag
                if art in LIVE_STOERUNGEN and stoerung['t_s'] is None and lief and t_ende is None:
                    a = stoer.get('ausloeser') or {}
                    gefahren = float(welt.travel) - weg_start
                    if gefahren >= a.get('gefahren_m', 0.) and welt.velocity[0] >= a.get('mindest_v', 0.):
                        if art == 'kiste_im_haltebereich':
                            # Hohe Kiste direkt in StopVorne: nächster Punkt nah_m vor base_link
                            with beob.lock:
                                plan = None if beob.plan is None else beob.plan.copy()
                            with welt.lock:
                                pose = welt.pose.copy()
                            lage = None if plan is None else kiste_auf_pfad_vorn(
                                pose, plan, stoer['nah_m'], stoer['groesse_m'])
                            h = stoer['groesse_m'] / 2
                            box = None if lage is None else rectangle(
                                lage['mitte'][0] - h, lage['mitte'][0] + h,
                                lage['mitte'][1] - h, lage['mitte'][1] + h)
                            if (lage is not None and abs(lage['seite_m']) <= stoer['seite_max_m']
                                    and welt.frei(box)):
                                # Zeit unmittelbar vor dem Setzen: Reaktionszeiten eher zu lang
                                t_kiste = jetzt_s()
                                welt.hohe_kiste(lage['mitte'], stoer['groesse_m'])
                                stoerung.update(t_s=round(t_kiste, 3),
                                                mitte=[round(v, 3) for v in lage['mitte']],
                                                pose=[round(float(v), 3) for v in pose],
                                                gefahren_m=round(gefahren, 3),
                                                v=round(float(welt.velocity[0]), 4),
                                                kiste_vorn_m=lage['vorn_m'],
                                                kiste_seite_m=lage['seite_m'],
                                                abstand_koerper_m=round(kontur_freiraum(
                                                    pose, [box]), 3))
                            else:
                                stoerung['nicht_frei'] = stoerung.get('nicht_frei', 0) + 1
                        elif art == 'hohes_hindernis':
                            with beob.lock:
                                plan = None if beob.plan is None else beob.plan.copy()
                            mitte = None if plan is None else punkt_auf_pfad(
                                plan, welt.pose[:2], stoer['abstand_m'] + stoer['groesse_m'] / 2)
                            if mitte is not None:
                                h = stoer['groesse_m'] / 2
                                box = rectangle(mitte[0] - h, mitte[0] + h, mitte[1] - h, mitte[1] + h)
                                if welt.frei(box):
                                    welt.hohe_kiste(mitte, stoer['groesse_m'])
                                    stoerung.update(t_s=round(t, 3), mitte=[round(v, 3) for v in mitte],
                                                    pose=[round(float(v), 3) for v in welt.pose],
                                                    gefahren_m=round(gefahren, 3),
                                                    v=round(float(welt.velocity[0]), 4),
                                                    abstand_koerper_m=round(kontur_freiraum(
                                                        welt.pose, [box]), 3))
                                else:
                                    stoerung['nicht_frei'] = stoerung.get('nicht_frei', 0) + 1
                        elif art == 'sperre':
                            # Fester Ort aus dem Manifest; nie auf Amadeus selbst
                            box = rectangle(*(float(v) for v in stoer['rechteck']))
                            with welt.lock:
                                pose = welt.pose.copy()
                            if kontur_freiraum(pose, [box]) > 0.05:
                                zustand['sperre'] = welt.sperre(stoer['rechteck'])
                                stoerung.update(t_s=round(t, 3),
                                                pose=[round(float(v), 3) for v in pose],
                                                gefahren_m=round(gefahren, 3),
                                                v=round(float(welt.velocity[0]), 4),
                                                abstand_koerper_m=round(kontur_freiraum(
                                                    pose, [box]), 3))
                            else:
                                stoerung['nicht_frei'] = stoerung.get('nicht_frei', 0) + 1
                        elif art == 'notaus':
                            beob.notaus_anfrage.publish(Bool(data=True))
                            stoerung.update(t_s=round(t, 3), gefahren_m=round(gefahren, 3),
                                            v=round(float(welt.velocity[0]), 4),
                                            weg_bei_anfrage=float(welt.travel))
                        elif art == 'laserpause':
                            zustand['laser_pause_bis'] = time.monotonic() + stoer['dauer_s']
                            stoerung.update(t_s=round(t, 3), t_ende_s=round(t + stoer['dauer_s'], 3),
                                            gefahren_m=round(gefahren, 3),
                                            v=round(float(welt.velocity[0]), 4))
                        elif art == 'odom_pause':
                            # /odom und TF odom -> base_link fehlen dauer_s lang (Entwurf 3.1);
                            # die Welt läuft weiter
                            zustand['odom_pause_bis'] = time.monotonic() + stoer['dauer_s']
                            stoerung.update(t_s=round(t, 3), t_ende_s=round(t + stoer['dauer_s'], 3),
                                            gefahren_m=round(gefahren, 3),
                                            v=round(float(welt.velocity[0]), 4))
                if (art == 'sperre' and stoer.get('entfernen_nach_s') is not None
                        and stoerung.get('t_s') is not None and stoerung.get('t_entfernt_s') is None
                        and t - stoerung['t_s'] >= stoer['entfernen_nach_s']):
                    if welt.sperre_entfernen(zustand.get('sperre')):
                        stoerung['t_entfernt_s'] = round(t, 3)
                if art == 'notaus' and t_ende is not None and stoerung.get('t_loesen_s') is None \
                        and t - t_ende >= stoer['loesen_nach_ende_s']:
                    beob.notaus_anfrage.publish(Bool(data=False))
                    stoerung['t_loesen_s'] = round(t, 3)
                    t_ruhe_ab, ruhe_s = t, stoer['ruhe_nach_loesen_s']
                if art == 'laserpause' and stoerung.get('t_ende_s') is not None and t_ruhe_ab is None \
                        and t >= stoerung['t_ende_s']:
                    # Ab dem Wiederkommen des Lasers: läuft etwas von selbst wieder an?
                    t_ruhe_ab, ruhe_s = stoerung['t_ende_s'], stoer['ruhe_nach_ende_s']
                # --- Ende ---
                if t_ruhe_ab is not None:
                    if t - t_ruhe_ab >= ruhe_s + 0.5 and t_ende is not None:
                        break
                elif t_ende is not None:
                    warten_auf_ruhe = (art in ('notaus', 'laserpause')
                                       and stoerung.get('t_s') is not None)
                    if not warten_auf_ruhe and t - t_ende >= budget['nachlauf_s']:
                        break
                if auftrag_n['weg'] == 'direkt' and not lief and t_ende is None:
                    # Vom Produkt abgelehnt (kein Laufabbruch): Nach ABLEHNUNG_WARTEN_S lief
                    # nichts und last_rejection ist gesetzt (ein angenommener Auftrag leert
                    # sie); dann noch ABGELEHNT_BEOBACHTEN_S beobachten
                    grund = str((beob.mission or {}).get('last_rejection') or '')
                    if abgelehnt is None and grund and t - t_senden >= ABLEHNUNG_WARTEN_S:
                        abgelehnt = (t, grund)
                    if abgelehnt is not None and t - abgelehnt[0] >= ABGELEHNT_BEOBACHTEN_S:
                        break
                if proz is not None and proz.poll() is not None and not lief and t_ende is None:
                    # abgelehnt, bevor eine Mission lief
                    time.sleep(1.0)
                    if not (beob.mission or {}).get('state') == 'running':
                        ergebnis['fehler'] = (('' if erster else f'Auftrag {nummer}: ')
                                              + f'Raumauftrag endete mit {proz.returncode}, '
                                              'ohne dass eine Raumfahrt lief')
                        break
            else:
                roh['zeit_abgelaufen'] = True
                if erster:
                    ergebnis['zeit_abgelaufen'] = True
            if erster:
                befehl_ende = jetzt_s()
                messung['t_ende_s'] = None if t_ende is None else round(t_ende, 3)
                messung['amcl_fehler'] = amcl_fehler
                messung['lokal_ueber_kiste'] = lokal_ueber_kiste
                messung['t_ruhe_ab'] = t_ruhe_ab
                messung['ruhe_s'] = ruhe_s
                messung['weg_start'] = weg_start
                messung['lief'] = lief
            auftrag_stand[nummer].update(laeuft=False, t_ende=t_ende if t_ende is not None else (
                None if abgelehnt is None else abgelehnt[0]))
            with welt.lock:
                roh.update(weg_ende=float(welt.travel), kontakte_nachher=welt.kontakt_schritte)
                pose_jetzt = [float(v) for v in welt.pose]
                versetzt_bisher = list(welt.versetzungen)
            # Seit Wiederfinden Commit 9: Ein Versetzen im Nachlauf (nach dem Ende der
            # Mission) gehört nicht zur Endlage dieses Auftrags (endlage_vor_versetzen)
            roh['endpose'], t_versetzt = endlage_vor_versetzen(pose_jetzt, versetzt_bisher, t_ende)
            if t_versetzt is not None:
                roh['endpose_vor_versetzen_s'] = round(t_versetzt, 3)
            roh.update(t_beobachtet_bis_s=round(jetzt_s(), 3), lief=lief,
                       t_ende_s=None if t_ende is None else round(t_ende, 3),
                       abgelehnt_s=None if abgelehnt is None else round(abgelehnt[0], 3),
                       abgelehnt_text=None if abgelehnt is None else abgelehnt[1],
                       werkzeug_rueckgabe=None if proz is None else proz.poll())
            if erster and len(auftraege) > 1:
                # Mehrere Aufträge: Strecke, Ziel und Türdurchfahrt oben gelten dem ersten.
                # Seit der Nachbesserung: die AMCL-Lage zur selben Zeit wie die Endlage, also
                # vor einem Versetzen im Nachlauf (ziel_lagen), nicht nach dem Tragen
                _, amcl_1, _ = ziel_lagen(pose_jetzt, beob.amcl_pose(), versetzt_bisher, t_ende,
                                          [] if ereignisplan is None else ereignisplan.bericht())
                messung['ende_1'] = {'weg': roh['weg_ende'], 'pose': roh['endpose'],
                                     'amcl': amcl_1, 't_s': roh['t_beobachtet_bis_s']}
            kette_lesung(f'auftrag_{nummer}')       # seit S4: nach jedem Auftrag
            if 'fehler' in ergebnis:
                abbruch = f'Lauf in Auftrag {nummer} mit Fehler beendet'
            elif roh.get('zeit_abgelaufen'):
                abbruch = f'Frist in Auftrag {nummer} abgelaufen'
        if ereignisplan is not None and abbruch is None:
            nachspiel()
        ruhe_ende_s = (szenario.get('erwartet') or {}).get('ruhe_am_ende_s')
        if ruhe_ende_s and abbruch is None:
            # Seit S6 (Entwurf 4, 10.): läuft am Ende etwas von selbst wieder an?
            t_ruhe0 = jetzt_s()
            while jetzt_s() - t_ruhe0 < float(ruhe_ende_s) + 0.3:
                time.sleep(.05)
                tick()
            ablauf['ruhe_am_ende_s'] = [round(t_ruhe0, 3), round(jetzt_s(), 3)]
        ablauf['t_ende_s'] = round(jetzt_s(), 3)
        kette_lesung('ende')                          # seit S4: am Ende
        ergebnis['lebenszyklus_nach_fahrt'] = {n: beob.lebenszyklus(n) for n in LEBENSZYKLUS}
        # Fahrtor, NOT-AUS und Auftrag müssen am Ende der Fahrt noch im Graphen sein
        knoten = sorted({n for n, _ in beob.get_node_names_and_namespaces()})
        ergebnis['knoten_nach_fahrt'] = knoten
        ergebnis['schutzknoten_fehlen'] = fehlende_knoten(knoten)
        letzte_pose = beob.amcl_pose()
        messung['amcl_ende'] = letzte_pose
    except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
        ergebnis['fehler'] = f'{type(fehler).__name__}: {fehler}'
    finally:
        ergebnis['abgestuerzt'] = prozesse.abgestuerzt(erwartet_beendet=auftrag_prozesse)
        beenden = []
        # Jedes gestartete Werkzeug (ohne „auftraege“ genau „raumauftrag“, wie vorher)
        for name, p_auftrag, _, _ in [x for x in prozesse.liste if x[0] in auftrag_prozesse]:
            if p_auftrag.poll() is None:
                try:
                    p_auftrag.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
            beenden.append(prozesse.beenden(name, 15))
        beenden.append(prozesse.beenden('launch', 90))
        beenden.append(prozesse.beenden('scan_vereinheitlichen', 20))
        if kette_an:
            beenden.append(prozesse.beenden('sensorkette', 20))
        ergebnis['beenden'] = beenden
        ausfuehrer.shutdown(timeout_sec=5)
        anlage.destroy_node()
        beob.destroy_node()
        if fehl is not None:
            fehl.destroy_node()
        if fremdknoten is not None:
            fremdknoten.destroy_node()
        rclpy.try_shutdown()
        prozesse.schliessen()
        eigene = {p.pid for _, p, _, _ in prozesse.liste}
        ergebnis['zombies_eingesammelt'] = zombies_einsammeln(eigene)
        ergebnis['uebrig_im_namensraum'] = uebrig_im_namensraum()

    # --- Auswertung ---------------------------------------------------------------
    ergebnis['anlage_fehler'] = zustand['fehler']
    ergebnis['verspaetungen_ueber_30ms'] = len(welt.verspaetungen)
    ergebnis['verspaetung_max_s'] = max(welt.verspaetungen, default=0.0)
    ergebnis['verspaetungen_ueber_50ms'] = [
        [z, d] for z, d in zip(welt.verspaetungen_zeit, welt.verspaetungen) if d > .05][:20]
    # Nur die Fahrt (ab dem Auftrag): Hier zählen Verspätungen des Anlagentakts
    ab = ergebnis.get('t_auftrag_s')
    ergebnis['verspaetung_max_fahrt_s'] = None if ab is None else max(
        (d for z, d in zip(welt.verspaetungen_zeit, welt.verspaetungen)
         if z is not None and z >= ab), default=0.0)
    with beob.lock:
        befehle = {k: list(v) for k, v in beob.befehle.items()}
        missionen = list(beob.missionen)
        bereit = list(beob.bereit)
        notaus = list(beob.notaus)
        waechter_verlauf = list(beob.waechter_verlauf)
        plan = None if beob.plan is None else beob.plan.tolist()
        plaene = beob.plaene
        plan_zeiten = list(beob.plan_zeiten)
        ergebnis['restabstand_meldungen'] = beob.restabstand_meldungen
        ergebnis['ablehnungen_mission_manager'] = list(beob.ablehnungen)
    try:
        text = (ausgabe / 'launch.log').read_text(encoding='utf-8', errors='replace')
    except OSError:
        text = ''
    log = log_auswerten(text, start_wand)
    ergebnis['protokoll'] = {'zaehler': log['zaehler'],
                             'warnungen_je_knoten': log['warnungen_je_knoten']}
    # Knoten des Starts, die vor dem Abbau endeten (die Popen-Prüfung sieht nur
    # die eigenen Kinder: Start, raumauftrag.py, scan_vereinheitlichen)
    prozessende = knoten_vor_abbau_beendet(text)
    ergebnis['knoten_vor_abbau_beendet'] = prozessende['vorher']
    ergebnis['knoten_beim_abbau_gestorben'] = prozessende['beim_abbau_gestorben']
    ergebnis['waechter_verlauf'] = [[t, b, list(g)] for t, b, g in waechter_verlauf]
    # Stand am Ende: Hat sich während des Laufs etwas an Simulation, Produkt
    # oder Installation geändert?
    stand_ende = stand_erfassen(REPO, manifest_pfad)
    ergebnis['stand_unveraendert'] = stand_gleich(ergebnis['stand'], stand_ende)
    if not ergebnis['stand_unveraendert']:
        ergebnis['stand_ende'] = stand_ende
    (ausgabe / 'ereignisse.json').write_text(json.dumps(log['ereignisse'], ensure_ascii=False,
                                                        indent=1), encoding='utf-8')
    ergebnis['raumauftrag'] = {'rueckgabe': None if auftrag is None else auftrag.returncode}
    try:
        zeilen = [z for z in (ausgabe / 'raumauftrag.log').read_text(
            encoding='utf-8', errors='replace').splitlines() if z.strip()]
        ergebnis['raumauftrag']['letzte_zeilen'] = zeilen[-6:]
        ergebnis['raumauftrag']['gesendet'] = any('gesendet' in z.lower() for z in zeilen)
    except OSError:
        pass
    ergebnis['missionsverlauf'] = [list(x[:4]) for x in missionen]
    ergebnis['lokalisierung_verlauf'] = bereit
    ergebnis['notaus_verlauf'] = notaus
    ergebnis['plaene'] = plaene
    ende_mission = None
    t_auftrag = ergebnis.get('t_auftrag_s')
    if messung.get('lief') and t_auftrag is not None:
        # Erstes Ende nach dem Auftrag, nachdem die Raumfahrt lief
        gelaufen = False
        for eintrag in missionen:
            if eintrag[0] < t_auftrag:
                continue
            gelaufen = gelaufen or eintrag[1] == 'running'
            if gelaufen and eintrag[1] in ENDZUSTAENDE:
                ende_mission = eintrag
                break
    ergebnis['mission'] = {
        'lief': messung.get('lief', False),
        'endzustand': None if ende_mission is None else ende_mission[1],
        'phase': None if ende_mission is None else ende_mission[2],
        'meldung': None if ende_mission is None else ende_mission[3],
        'dauer_s': (None if ende_mission is None or ergebnis.get('t_auftrag_s') is None
                    else round(ende_mission[0] - ergebnis['t_auftrag_s'], 2)),
        # Umfahren Schritt a: welche Meldungen „Weg versperrt (N. Mal) …“ kamen
        # unterwegs (je Warten des Baums eine; ohne die Endmeldung)
        'weg_versperrt_meldungen': sorted({
            str(x[3]) for x in missionen
            if t_auftrag is not None and x[0] >= t_auftrag
            and (ende_mission is None or x[0] <= ende_mission[0])
            and str(x[3] or '').startswith(WEG_VERSPERRT + ' (')})}
    ergebnis['bereit'] = messung['bereit']
    ergebnis['kontakt'] = welt.erster_kontakt is not None
    ergebnis['kontakt_schritte'] = welt.kontakt_schritte
    ergebnis['erster_kontakt'] = welt.erster_kontakt
    ergebnis['unter_2cm_gepolstert'] = bool(welt.collision)
    ergebnis['min_abstand_koerper_m'] = (None if not math.isfinite(welt.minimum_koerper)
                                         else round(float(welt.minimum_koerper), 4))
    if welt.koerper_engste is not None:
        welt.koerper_engste['art'] = welt.art_naechstes(welt.koerper_engste['pose'])
    ergebnis['engste_stelle_koerper'] = welt.koerper_engste
    if ergebnis.get('t_auftrag_s') is not None:
        fahrt = [r for r in verlauf if r[0] >= ergebnis['t_auftrag_s']]
        ergebnis['min_abstand_koerper_fahrt_m'] = (round(min(r[7] for r in fahrt), 4)
                                                   if fahrt else None)
    weg_start = messung.get('weg_start', 0.0)
    # Mit mehreren Aufträgen (seit S3) gelten Strecke, Ziel und Türdurchfahrt hier dem
    # ersten, gemessen an seinem Ende; mit einem wie vorher am Ende des Laufs
    ende_1 = messung.get('ende_1')
    ergebnis['strecke_m'] = round(float(welt.travel if ende_1 is None else ende_1['weg'])
                                  - weg_start, 3)
    # Mittleres Tempo wie in K-6c (Weg durch Zeit vom Auftrag bis zum Ende der Mission)
    t_auftrag_s = ergebnis.get('t_auftrag_s')
    ergebnis['tempo_fahrt'] = tempo_der_fahrt(
        ergebnis['strecke_m'] if t_auftrag_s is not None else None,
        ergebnis['mission'].get('dauer_s'),
        None if befehl_ende is None or t_auftrag_s is None else befehl_ende - t_auftrag_s)
    if welt.motoren is not None:
        ergebnis['antrieb']['schreibvorgaenge'] = welt.motoren.schreibvorgaenge
    if welt.odometrie is not None:
        # Getrennte Odometrie (stoerungen.odometrie): Stufe und größte Abweichung der
        # veröffentlichten Odometrie von der wahren Lage im ganzen Lauf
        konfig = odometrie_konfig(stoerungen_fuer(manifest, szenario)['odometrie'],
                                  zusatz=szenario.get('zusatz') is True)
        ergebnis['odometrie'] = {
            'stufe': konfig['stufe'], 'vorzeichen': konfig['vorzeichen'], 'saat': konfig['saat'],
            'frei': konfig['frei'], 'schlupf': list(konfig['schlupf']),
            'kreisel_skala': konfig['kreisel_skala'],
            'kreisel_bias_radps': konfig['kreisel_bias_radps'],
            'kreisel_rauschen_radps': konfig['kreisel_rauschen_radps'],
            'ideal': (not any(konfig['schlupf']) and not konfig['kreisel_skala']
                      and not konfig['kreisel_bias_radps']
                      and not konfig['kreisel_rauschen_radps']),
            'veroeffentlicht': len(odom_verlauf),
            'abweichung_max_m': float(zustand['odom_abweichung_max'][0]),
            'abweichung_max_rad': float(zustand['odom_abweichung_max'][1]),
            'endlage_odom': [round(float(v), 4) for v in welt.odometrie.lage]}
    with welt.lock:
        wahr = welt.pose.copy()
        versetzt_alle = list(welt.versetzungen)
    ergebnis['endpose'] = [round(float(v), 3) for v in wahr]
    if ende_1 is not None:
        wahr = np.asarray(ende_1['pose'], dtype=float)
        amcl_ende = ende_1['amcl']
    else:
        # Seit der Nachbesserung nach der Gegenprüfung auch mit einem Auftrag: Fiel ein
        # Versetzen von Hand nach dem Ende der Mission in den Nachlauf, gelten Ziel und
        # ziel_laut_amcl der Lage unmittelbar davor (ohne Versetzen wie vorher)
        wahr, amcl_ende, t_sprung = ziel_lagen(
            wahr, messung.get('amcl_ende'), versetzt_alle, messung.get('t_ende_s'),
            [] if ereignisplan is None else ereignisplan.bericht())
        if t_sprung is not None:
            ergebnis['endpose_vor_versetzen_s'] = round(t_sprung, 3)
    ergebnis['ziel'] = {'xy_m': round(math.hypot(wahr[0] - ziel[0], wahr[1] - ziel[1]), 3),
                        'gier_rad': round(gier_abstand(wahr[2], ziel[2]), 3)}
    if amcl_ende is not None:
        p = amcl_ende
        ergebnis['ziel_laut_amcl'] = {'xy_m': round(math.hypot(p[0] - ziel[0], p[1] - ziel[1]), 3),
                                      'gier_rad': round(gier_abstand(p[2], ziel[2]), 3)}
    fehler_amcl = messung.get('amcl_fehler') or []
    if fehler_amcl:
        ergebnis['lokalisierung_waehrend_fahrt'] = {
            'max_m': max(f[1] for f in fehler_amcl), 'max_gier_rad': max(f[2] for f in fehler_amcl),
            'mittel_m': round(sum(f[1] for f in fehler_amcl) / len(fehler_amcl), 4)}
    zugang = szenario.get('erwartet', {}).get('durch_tuer')
    if zugang:
        ergebnis['tuer_durchfahren'] = tuer_durchfahren(
            verlauf if ende_1 is None else [r for r in verlauf if r[0] <= ende_1['t_s']], zugang)
    if bewertung in BEWERTUNGEN:
        # Seit S5 (Grundlinie je Tür, Regel E1): welche Türöffnungen der Lauf wirklich
        # durchfuhr, festgehalten, nicht bewertet
        ergebnis['tueren_durchfahren'] = tueren_durchfahren(verlauf, w['grundriss'])
    cmd = befehle['/cmd_vel']
    ergebnis['fahrbefehle'] = {thema: {'alle': len(v), 'nicht_null': sum(
        1 for _, a, b in v if not ist_null(a, b)), 'max_v': round(max((a for _, a, _ in v),
                                                                      default=0.0), 4),
        'max_w': round(max((abs(b) for _, _, b in v), default=0.0), 4)}
        for thema, v in befehle.items()}
    # Szenariobezogen
    ereig = log['ereignisse']
    beobachtet_bis = befehl_ende if befehl_ende is not None else math.inf
    if stoerung.get('t_s') is not None:
        t0 = stoerung['t_s']
        # Protokollzeiten (Wanduhr) und Beobachterzeiten (monotone Uhr) haben
        # denselben Beginn; 0,05 s Spielraum für Rundung und Zeitstempel.
        halt = erstes(ereig, 'monitor_halt', ab=t0 - 0.05)
        stoerung['monitor_halt_nach_s'] = None if halt is None else round(halt['t_s'] - t0, 3)
        rpp = erstes(ereig, 'rpp_kollision_voraus', ab=t0 - 0.05)
        stoerung['regler_kollision_voraus_nach_s'] = None if rpp is None else round(
            rpp['t_s'] - t0, 3)
        tor = erstes(ereig, 'tor_modus', ab=t0, text='blocked')
        stoerung['fahrtor_gesperrt_nach_s'] = None if tor is None else round(tor['t_s'] - t0, 3)
        ungueltig = erstes(ereig, 'monitor_quelle_ungueltig', ab=t0)
        stoerung['monitor_quelle_ungueltig_nach_s'] = None if ungueltig is None else round(
            ungueltig['t_s'] - t0, 3)
        # Bis zum Lösen des NOT-AUS bzw. Wiederkommen des Lasers (danach zählt die Ruhe)
        bis_null = stoerung.get('t_loesen_s') or stoerung.get('t_ende_s') or beobachtet_bis
        null = befehl_null_ab(cmd, t0, bis_null)
        stoerung['cmd_vel_null_nach_s'] = None if null is None else round(null - t0, 3)
        if (stoer.get('art') == 'laserpause' and null is not None
                and stoerung.get('t_ende_s') is not None):
            # Umfahren Schritt a: Nach dem Halt fährt Amadeus erst wieder, wenn der
            # Laser zurück ist (der Baum wartet und versucht es dann erneut)
            # ab der ERSTEN Null nach dem Ausfall (befehl_null_ab liefert die
            # Null nach dem letzten Befehl ungleich null; ab dort wäre die
            # Zählung immer 0, Gegenprüfung 10.12.2026)
            erste = erste_null_ab(cmd, t0, stoerung['t_ende_s'])
            stoerung['nicht_null_ohne_laser'] = (
                None if erste is None
                else nicht_null_zwischen(cmd, erste + 0.01, stoerung['t_ende_s']))
        letzte = [tt for tt, a, b in cmd if t0 <= tt <= bis_null and not ist_null(a, b)]
        stoerung['letzter_nicht_null_nach_s'] = round(letzte[-1] - t0, 3) if letzte else None
        stoerung['plaene_danach'] = sum(1 for tt in plan_zeiten if tt >= t0)
        # Nachlauf: ganzer Weg vom Störbeginn bis zum Lösen, Wiederkommen des
        # Lasers oder Ende der Beobachtung, ohne Schwelle. Stillstand: ab dann
        # weniger als 5 mm Restweg bis zum Ende der Beobachtung (nur festgehalten).
        weg = weg_zwischen(verlauf, t0, bis_null)
        stoerung['nachlauf_m'] = None if weg is None else round(weg, 4)
        drehung = drehung_zwischen(verlauf, t0, bis_null)
        stoerung['drehung_nach_stoerung_rad'] = None if drehung is None else round(drehung, 4)
        still, weg_still = stillstand_ab(verlauf, t0, beobachtet_bis)
        stoerung['stillstand_nach_s'] = None if still is None else round(still - t0, 3)
        stoerung['weg_bis_stillstand_m'] = None if weg_still is None else round(weg_still, 4)
        # Nur bis zum Ende der Beobachtung (danach beendet der Abbau alles)
        aus = [b for b in bereit if t0 <= b[0] <= beobachtet_bis and b[1] is False]
        stoerung['wiederfinden_false_nach_s'] = round(aus[0][0] - t0, 3) if aus else None
        wieder = [b for b in bereit if aus and aus[0][0] < b[0] <= beobachtet_bis
                  and b[1] is True]
        stoerung['wiederfinden_wieder_true_nach_s'] = (round(wieder[0][0] - t0, 3)
                                                       if wieder else None)
        if ende_mission is not None:
            stoerung['mission_ende_nach_s'] = round(ende_mission[0] - t0, 3)
        stoerung['mission_meldung'] = None if ende_mission is None else ende_mission[3]
        # Woran Nav2 abbrach (erste Fehlermeldung von Regler oder Planer bis zum Ende
        # der Mission), etwa im Szenario laserausfall der veraltete TF map -> odom
        ursache = nav2_ursache(text, start_wand, t0 - 0.05, beobachtet_bis if ende_mission is None
                               else ende_mission[0] + 0.05)
        stoerung['nav2_ursache'] = None if ursache is None else {
            'nach_s': round(ursache['t_s'] - t0, 3), 'knoten': ursache['knoten'],
            'text': ursache['text']}
        if stoer.get('art') in KISTEN_STOERUNGEN and welt.hohe_kisten:
            kiste = welt.hohe_kisten[0]
            stoerung['min_abstand_koerper_kiste_m'] = round(min(
                (kontur_freiraum(r[1:4], [kiste]) for r in verlauf if r[0] >= t0),
                default=math.inf), 4)
            # Veröffentlichte Kostenkarte, obere Grenze: erste vom Beobachter gelesene
            # /local_costmap/costmap mit tödlicher Zelle unter der Kiste (gelesen höchstens
            # alle 0,2 s); im Regler kann die Kostenkarte die Kiste früher kennen.
            ueber = [(tt, k) for tt, k in messung.get('lokal_ueber_kiste') or []
                     if k and k.get('toedlich')]
            stoerung['kostenkarte_kiste_toedlich_nach_s'] = (round(ueber[0][0] - t0, 3)
                                                             if ueber else None)
            # Hielt der Kollisionsmonitor dicht, solange er hielt?
            if halt is not None:
                frei = erstes(ereig, 'monitor_frei', ab=halt['t_s'])
                stoerung['monitor_frei_nach_s'] = None if frei is None else round(
                    frei['t_s'] - t0, 3)
                haelt = monitor_haelt(cmd, befehle['/cmd_vel_smoothed'], halt['t_s'],
                                      beobachtet_bis if frei is None else frei['t_s'])

                def relativ(wert):
                    return None if wert is None or not math.isfinite(wert) else round(wert - t0, 3)
                stoerung['monitor_haelt'] = dict(haelt, erste_null_s=relativ(haelt['erste_null_s']),
                                                 bis_s=relativ(haelt['bis_s']))
        if stoer.get('art') == 'notaus':
            # Null auf /cmd_vel_nav (Ausgang des Fahrtors) nach der Flanke von /safety/estop
            # (20 ms Spielraum: Reihenfolge zweier Themen). Sie belegt die Kette: Das
            # Fahrtor sendet sie auf den NOT-AUS selbst ODER auf den Auftragsabbruch des
            # mission_manager (Phase abbruch_angefordert öffnet das Tor nicht). Nur das
            # Fahrtor allein prüft notaus_nur_tor (dort bricht der mission_manager nicht ab).
            # Seit S6 als reine Funktion (raumfahrt_messgroessen.notaus_auswerten) mit
            # denselben Eingängen; übernommen werden genau die Größen von vorher, in
            # derselben Reihenfolge. Haltefenster bis bis_null (Lösen oder Ende).
            # Danach (ab 10 ms nach der Flanke) bis zum Ende des Haltefensters kein Befehl
            # ungleich null auf /cmd_vel_nav (nav_nicht_null_nach_estop).
            n_alt = notaus_auswerten(befehle, notaus, verlauf, missionen, t0, None, bis_null)
            for schluessel in NOTAUS_ALTER_ZWEIG[:4]:
                stoerung[schluessel] = n_alt[schluessel]
            # Konnte nur das Fahrtor halten? Wirksamer Schalter des mission_manager und wie
            # lange der Missionsstand das Fahrtor nach der Flanke noch öffnete
            mm = (ergebnis.get('wirksame_parameter') or {}).get('mission_manager') or {}
            stoerung['abbruch_bei_notaus'] = mm.get('cancel_go_to_room_on_estop')
            stoerung['auftrag_frei_nach_estop_s'] = n_alt['auftrag_frei_nach_estop_s']
        if stoer.get('art') == 'odom_pause':
            # Ohne frische Odometrie: Wann sandte das Fahrtor (Ausgang vor dem
            # Kollisionsmonitor) zuletzt einen Befehl ungleich null? Bewertet wird das
            # erst mit halt_ohne_eingang (Entwurf 3.11); hier nur festgehalten.
            tor_letzte = [tt for tt, a, b in befehle['/cmd_vel_nav']
                          if t0 <= tt <= bis_null and not ist_null(a, b)]
            stoerung['tor_letzter_nicht_null_nach_s'] = (round(tor_letzte[-1] - t0, 3)
                                                         if tor_letzte else None)
            stoerung['odom_ausgelassen'] = zustand['odom_ausgelassen']
        if stoer.get('art') == 'laserpause':
            text_grund = (szenario.get('erwartet') or {}).get('waechter_grund', 'LiDAR-Scan fehlt')
            stoerung['waechter'] = waechter_meldung(waechter_verlauf, ereig, t0,
                                                    stoerung.get('t_ende_s', bis_null),
                                                    text_grund)
            # Frist des mission_manager nach dem Verlust des Wiederfindens: Endete die
            # Mission vorher, brach Nav2 ab (nav2_ursache), nicht der mission_manager.
            mm = (ergebnis.get('wirksame_parameter') or {}).get('mission_manager') or {}
            verlust_frist = mm.get('localization_loss_grace_s')
            aus = stoerung.get('wiederfinden_false_nach_s')
            stoerung['frist_mission_manager_nach_s'] = (
                round(aus + verlust_frist, 3) if isinstance(verlust_frist, (int, float))
                and not isinstance(verlust_frist, bool) and aus is not None else None)
    if stoer.get('art') == 'niedriges_hindernis':
        stoerung['t_s'] = 0.0
        kiste = welt.niedrig[0][0] if welt.niedrig else None
        k = welt.erster_kontakt
        stoerung['kontakt'] = k is not None
        if k is not None:
            stoerung['kontakt_t_nach_auftrag_s'] = round(k['t_s'] - ergebnis['t_auftrag_s'], 2)
            stoerung['kontakt_art'] = k['art']
            stoerung['v_bei_kontakt'] = k['geschwindigkeit']
            stoerung['befehl_bei_kontakt'] = k['befehl']
            vorher = erstes(ereig, 'monitor_halt', ab=ergebnis.get('t_auftrag_s', 0.))
            stoerung['monitor_halt_vor_kontakt'] = bool(vorher and vorher['t_s'] <= k['t_s'])
            rpp = erstes(ereig, 'rpp_kollision_voraus', ab=ergebnis.get('t_auftrag_s', 0.))
            stoerung['regler_kollision_vor_kontakt'] = bool(rpp and rpp['t_s'] <= k['t_s'])
            # Befehle ungleich null auf /cmd_vel nach dem Kontakt: bis zum Abbruch der
            # Mission und mit der Bremsrampe des Glätters danach (zwei Zahlen, zwei Namen)
            stoerung.update(nicht_null_nach_kontakt(
                cmd, k['t_s'], None if ende_mission is None else ende_mission[0], beobachtet_bis))
        if kiste is not None:
            stoerung['min_abstand_koerper_kiste_m'] = round(min(
                (kontur_freiraum(r[1:4], [kiste]) for r in verlauf), default=math.inf), 4)
    if messung.get('t_ruhe_ab') is not None:
        t0, dauer = messung['t_ruhe_ab'], messung['ruhe_s']
        bis = min(t0 + dauer, befehl_ende if befehl_ende is not None else t0 + dauer)
        nicht_null = nicht_null_zwischen(cmd, t0, bis)
        # Lief in diesem Fenster eine Mission (auch eine, die schon vorher lief)?
        vorher = [x for x in missionen if x[0] < t0]
        lief_schon = bool(vorher) and vorher[-1][1] == 'running'
        neue = lief_schon or any(t0 <= x[0] <= bis and x[1] == 'running' for x in missionen)
        stoerung['ruhe_beobachtet_s'] = round(bis - t0, 2)
        if stoer.get('art') == 'notaus':
            stoerung['nicht_null_nach_loesen'] = nicht_null
            stoerung['neue_mission_nach_loesen'] = neue
        else:
            stoerung['nicht_null_nach_ende'] = nicht_null
            stoerung['neue_mission_nach_ende'] = neue
        fenster = [r[6] for r in verlauf if t0 <= r[0] <= bis]
        stoerung['bewegung_in_ruhe_m'] = round(max(fenster) - min(fenster), 4) if fenster else None
    ergebnis['stoerung'] = stoerung
    # Gleichmäßigkeit der freigegebenen Fahrt (commit 9b7324c): Nullen zwischen
    # zwei Fahrbefehlen auf /cmd_vel_nav (Fahrtor) und /cmd_vel_nav_raw (Regler),
    # Einbrüche hinter dem velocity_smoother
    live = stoerung.get('t_s') if stoer.get('art') in LIVE_STOERUNGEN else None
    fenster_fahrt = fahrfenster(missionen, ergebnis.get('t_auftrag_s'), live, bereit, notaus)
    if fenster_fahrt is not None:
        f0, f1 = fenster_fahrt
        nullen = eingeschobene_nullen(befehle['/cmd_vel_nav'], f0, f1)
        brueche = einbrueche(befehle['/cmd_vel_smoothed'], f0, f1)
        ergebnis['fahrt_glaette'] = {
            'fenster_s': [round(f0, 3), round(f1, 3)],
            'befehle_nav': sum(1 for t, _, _ in befehle['/cmd_vel_nav'] if f0 <= t <= f1),
            'eingeschobene_nullen': len(nullen),
            'eingeschobene_nullen_regler': len(eingeschobene_nullen(
                befehle['/cmd_vel_nav_raw'], f0, f1)),
            'einbrueche_geglaettet': len(brueche),
            'erste_nullen_s': nullen[:10], 'erste_einbrueche_s': brueche[:10]}
    else:
        ergebnis['fahrt_glaette'] = None
    # Seit S3: lage_verlauf, Ereignisplan und Blöcke je Auftrag (die beiden letzten nur,
    # wenn das Szenario sie erklärt)
    ergebnis['lage'] = lage_zusammenfassung(lage_verlauf)
    ergebnis['ablauf_s'] = [ablauf.get('t_beginn_s'), ablauf.get('t_ende_s')]
    if stoerungen_fuer(manifest, szenario).get('rutschen') is not None:
        ergebnis['gerutscht'] = list(welt.gerutscht)
    if ereignisplan is not None:
        ereignisplan.abschliessen(jetzt_s())
        ergebnis['ereignisplan'] = ereignisplan.bericht()
        ergebnis['folgen_offen'] = [{k: v for k, v in f.items() if k != 'box'} for f in folgen]
        ergebnis['versetzungen'] = list(welt.versetzungen)
    if szenario.get('auftraege'):
        protokoll_abgelehnt = ablehnungen_im_protokoll(text, start_wand)
        roh_alle = roh_auftraege + [
            {'nummer': a['nummer'], 'raum': a['raum'], 'weg': a['weg'],
             'warte_auf': a['warte_auf'], 'nicht_erreicht': 'Lauf vorher beendet'}
            for a in auftraege[len(roh_auftraege):]]
        ergebnis['auftraege'] = [
            auftrag_block(roh, a, missionen, befehle['/cmd_vel_nav'],
                          ergebnis.get('ablehnungen_mission_manager') or [],
                          protokoll_abgelehnt, verlauf, w['fahrziele'][a['raum']])
            for roh, a in zip(roh_alle, auftraege)]
    # Seit S4: Befehlskette in jedem Lauf festgehalten (Lesungen gegen das Soll, Vorläufer
    # jedes Fahrbefehls); bewertet nur mit „schalter“ (bewerte)
    ergebnis['kette'] = {
        'soll': kette_soll_lauf, 'lesungen': kette_lesungen,
        'status_stumm_soll': list(status_stumm),
        'wie_soll': bool(kette_lesungen) and all(not x['gruende'] for x in kette_lesungen),
        # Seit der Nachbesserung: Stirbt das Fahrtor, sind Ausgaben des Glätters bis
        # velocity_timeout plus Rampe ohne Vorläufer erlaubt (vorlaeufer_ausnahmen)
        'vorlaeufer': befehle_haben_vorlaeufer(befehle, vorlaeufer_stufen(
            tor_eingaenge(schalter)), ausnahmen=vorlaeufer_ausnahmen(
                ablauf.get('beendet'), ergebnis.get('fristen_aus') or {}))}
    s6_messgroessen(ergebnis, szenario, ereignisse, schalter, befehle, verlauf, missionen,
                    bereit, notaus, lage_verlauf, text, start_wand, ablauf,
                    welt.versetzungen, list(beob.lokalisierer) if lokalisierer_noetig else [])
    proben = []
    if lagepruefung_an:
        # Seit Wiederfinden beobachten: Verlauf der Proben (Zeit, Urteil, Maße) und seine
        # Auswertung; mit „aus“ kein Schlüssel
        with beob.lock:
            proben = list(beob.lagepruefung)
        ergebnis['lagepruefung'] = lagepruefung_ergebnis(
            proben, verlauf, ergebnis.get('ereignisplan'), bereit, ablauf.get('t_ende_s'))
    if standort_an:
        # Seit Wiederfinden pruefen: Verlauf von Wächter und mission_manager, seine
        # Auswertung (standort_ergebnis) und der Vergleich der nachgerechneten Halteregel mit
        # dem echten Wächter; mit „aus“ und „beobachten“ kein Schlüssel
        with beob.lock:
            waechter_wf = list(beob.standort_waechter)
            mission_wf = list(beob.standort_mission)
            ablauf_wf = list(beob.standort_ablauf) if ablauf_an else None
        ergebnis['standort'] = standort_ergebnis(
            waechter_wf, mission_wf, bereit, befehle, verlauf, proben, missionen, text,
            start_wand, ergebnis, (szenario.get('erwartet') or {}).get('text_nie') or (),
            werkzeug_text_lesen(ausgabe), ablauf=ablauf_wf, lage_verlauf=lage_verlauf,
            bleibt_nach=suchen_bleibt_nach(szenario), scharf=scharf_aufzeichnen(schalter))
    if umsehen_an:
        # Seit Simulation Commit 34: Messgrößen des Umsehens (Entwurf 6.3): Modus des Fahrtors je
        # Takt aus dem Log, Drehbefehle nur im Modus localization_look_around, je Fenster und je
        # Verlust, NOT-AUS, Laserpause, Berührung am Heck; mit allen anderen Werten kein Schlüssel
        with beob.lock:
            fenster_um = list(beob.umsehen_fenster)
            knoten_um = list(beob.umsehen_knoten)
            waechter_um = list(beob.standort_waechter)
            ablauf_um = list(beob.standort_ablauf)
        try:
            ergebnis['umsehen'] = umsehen_messen(
                befehle, verlauf, bereit, missionen, fenster_um, knoten_um,
                tormodus_verlauf(text, start_wand), umsehen_log(text, start_wand),
                ergebnis.get('ereignisplan') or [], waechter_um, ablauf_um,
                ergebnis.get('t_bereit_s') if ergebnis.get('t_bereit_s') is not None
                else -math.inf, ablauf.get('t_ende_s') or math.inf, heckecke_m(),
                welt.erster_kontakt, None if fehl is None else dict(fehl.bericht))
            ergebnis['umsehen']['spalten_knoten'] = list(UMSEHEN_KNOTEN_SPALTEN)
            ergebnis['umsehen']['fenster_verlauf'] = [list(z) for z in fenster_um][:400]
            ergebnis['umsehen']['knoten_verlauf'] = [list(z) for z in knoten_um][:400]
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            ergebnis['umsehen'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    if freikommen_an:
        # Seit Simulation F14: Größen des Freikommens (Entwurf Freikommen 3.10, 7.3) aus Welt und
        # Befehlen, Fenster „aktiv“ aus dem Stand des Fahrtors; mit false kein Schlüssel
        with beob.lock:
            fk_tor = list(beob.fk_tor)
            fk_knoten = list(beob.fk_knoten)
        try:
            alle_boxen = list(welt.alle_hindernisse())

            def drehring_frei(x, y, gier):
                punkt = ((0.001, 0.001), (0.001, -0.001), (-0.001, -0.001), (-0.001, 0.001))
                return kontur_freiraum((x, y, gier), alle_boxen, punkt) >= FREIKOMMEN_DREHRING_M

            ergebnis['freikommen'] = freikommen_messen(
                befehle, verlauf, missionen, fk_tor, fk_knoten,
                ergebnis.get('t_bereit_s') if ergebnis.get('t_bereit_s') is not None
                else -math.inf, ablauf.get('t_ende_s') or math.inf, welt.erster_kontakt,
                drehring_frei)
            ergebnis['freikommen']['meldungen'] = meldungen_der_fahrt(
                missionen, ergebnis.get('t_auftrag_s'))
            ergebnis['freikommen']['fremdsender_gesendet'] = fremd['gesendet']
            ergebnis['freikommen']['spalten_tor'] = list(FREIKOMMEN_TOR_SPALTEN)
            ergebnis['freikommen']['spalten_knoten'] = list(FREIKOMMEN_KNOTEN_SPALTEN)
            ergebnis['freikommen']['tor_verlauf'] = [list(z) for z in fk_tor][:600]
            ergebnis['freikommen']['knoten_verlauf'] = [list(z) for z in fk_knoten][:600]
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            ergebnis['freikommen'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    if kette_an:
        # Seit KONZEPT 10.42: Halte der Sensorprüfung, Aussetzer, wartende Raumfahrt
        with beob.lock:
            stand_s = list(beob.sensorstand)
        ab_s = ergebnis.get('t_bereit_s')
        ab_s = -math.inf if ab_s is None else ab_s
        bis_s = ablauf.get('t_ende_s') or math.inf
        try:
            ergebnis['sensorkette'].update(
                sensorstand_messen(stand_s, ab_s, bis_s), **wartet_messen(missionen, ab_s, bis_s))
            nach = (szenario.get('erwartet') or {}).get('keine_fahrt_nach')
            if nach is not None:
                ergebnis['sensorkette']['fahrt_nach'] = fahrt_nach_ereignis(
                    ergebnis.get('ereignisplan'), nach, befehle, bis_s,
                    [r.get('t_gesendet_s') for r in roh_auftraege])
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            ergebnis['sensorkette'][S6_FEHLER] = f'{type(fehler).__name__}: {fehler}'
        ergebnis['sensorkette'].update(radluecken_gesetzt=radluecken_gesetzt,
                                       spalten=list(SENSORSTAND_SPALTEN),
                                       verlauf=[list(z) for z in stand_s][:600])
    bestanden, kriterien, vorbedingungen = bewerte(szenario, ergebnis)
    ergebnis['kriterien'] = kriterien
    ergebnis['vorbedingungen'] = vorbedingungen
    # Zählt zum Bestehen, belegt aber nichts (Regressionsprüfung oder laut Manifest kein Beleg)
    ergebnis['einordnung'] = einordnung(szenario, kriterien)
    ergebnis['zaehlung'] = {'kriterien': zaehlung(kriterien),
                            'vorbedingungen': zaehlung(vorbedingungen)}
    ergebnis['bestanden'] = bestanden and 'fehler' not in ergebnis
    ergebnis['bekannte_grenze'] = bekannte_grenze_bewerten(szenario, kriterien, vorbedingungen,
                                                           ergebnis.get('fehler'))
    # Die Reihe odom_verlauf (t, x, y, gier) gibt es nur mit getrennter Odometrie
    (ausgabe / 'verlauf.json').write_text(json.dumps(
        {'spalten': ['t_s', 'x', 'y', 'gier', 'v', 'w', 'weg_m', 'koerper_m'], 'werte': verlauf,
         'befehle': befehle, 'plan_zuletzt': plan,
         # seit S3: Lagefehler AMCL gegen wahr über den ganzen Ablauf (LAGE_SPALTEN)
         'lage_verlauf': {'spalten': list(LAGE_SPALTEN), 'werte': lage_verlauf},
         **({} if welt.odometrie is None else {'odom_verlauf': odom_verlauf})}),
        encoding='utf-8')
    # Seit Türmessung (KONZEPT 10.27): Vorausschau des Reglers und lokale Kostenkarte
    with beob.lock:
        regler_boegen = list(beob.regler_boegen)
        kostenkarten = list(beob.kostenkarten)
    try:
        regler_mitschrift_schreiben(ausgabe / REGLER_DATEI, regler_boegen, kostenkarten)
        ergebnis['regler_mitschrift'] = {'boegen': len(regler_boegen),
                                         'kostenkarten': len(kostenkarten)}
    except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
        ergebnis['regler_mitschrift'] = {S6_FEHLER: f'{type(fehler).__name__}: {fehler}'}
    bild_schreiben(ausgabe / 'karte.png', gitter, ursprung, aufloesung, welt, verlauf,
                   plan=None if plan is None else np.asarray(plan), ziel=ziel)
    schreiben()
    print(json.dumps({'szenario': szenario_id, 'bestanden': ergebnis['bestanden'],
                      'kriterien': kriterien, 'vorbedingungen': vorbedingungen,
                      'einordnung': ergebnis['einordnung'], 'zaehlung': ergebnis['zaehlung'],
                      'bekannte_grenze': ergebnis['bekannte_grenze'],
                      'fehler': ergebnis.get('fehler')}, ensure_ascii=False))
    if 'fehler' in ergebnis:
        return 2
    return 0 if ergebnis['bestanden'] else 1


def kennzahlen(e: dict) -> dict:
    """Abstände, Zeiten und Zustände eines Laufs für die Übersicht (keine Koordinaten)."""
    m = e.get('mission') or {}
    st = {k: v for k, v in (e.get('stoerung') or {}).items()
          if k not in ('mitte', 'pose', 'weg_bei_anfrage', 'befehl_bei_kontakt')}
    glaette = e.get('fahrt_glaette') or {}
    return {'mission': m.get('endzustand'), 'meldung': m.get('meldung'),
            'weg_versperrt': len(m.get('weg_versperrt_meldungen') or []),
            'auftrag_bis_ende_s': m.get('dauer_s'), 'strecke_m': e.get('strecke_m'),
            'tempo_mittel_m_s': (e.get('tempo_fahrt') or {}).get('mittel_m_s'),
            'anfahr_ms': (e.get('antrieb') or {}).get('anfahr_ms'),
            'kontakt': e.get('kontakt'), 'min_abstand_koerper_fahrt_m':
                e.get('min_abstand_koerper_fahrt_m'),
            'ziel_abweichung': e.get('ziel'), 'lokalisierung_fahrt': e.get(
                'lokalisierung_waehrend_fahrt'), 'tuer_durchfahren': e.get('tuer_durchfahren'),
            'start_bis_bereit_s': e.get('t_bereit_s'), 'stoerung': st,
            'fahrt_glaette': {k: glaette.get(k) for k in (
                'befehle_nav', 'eingeschobene_nullen', 'eingeschobene_nullen_regler',
                'einbrueche_geglaettet')} if glaette else None,
            'monitor_halte': (e.get('protokoll') or {}).get('zaehler', {}).get('monitor_halt', 0),
            'regler_kollision_voraus': (e.get('protokoll') or {}).get('zaehler', {}).get(
                'rpp_kollision_voraus', 0),
            'knoten_vor_abbau_beendet': e.get('knoten_vor_abbau_beendet'),
            'knoten_beim_abbau_gestorben': [k.get('prozess') for k in
                                            e.get('knoten_beim_abbau_gestorben') or []],
            'verspaetung_max_fahrt_s': e.get('verspaetung_max_fahrt_s'),
            'uebrig_im_namensraum': e.get('uebrig_im_namensraum'),
            'beenden': e.get('beenden')}


def uebersicht_bauen(eintraege: list, stand_beginn: dict, stand_ende: dict) -> dict:
    """Übersicht über alle Läufe -> {stand, szenarien, gesamt}.

    Bekannte Produktgrenzen stehen getrennt: nicht bestanden, aber erklärt,
    wenn sie genau wie beschrieben scheiterten. Gezählt werden
    Ergebniskriterien und Vorbedingungen getrennt. ``gesamt['in_ordnung']``:
    jedes Szenario bestanden oder als bekannte Grenze wie beschrieben
    gescheitert, und alle Läufe mit demselben Stand.
    """
    for u in eintraege:
        u['stand_wie_beginn'] = stand_gleich(u.pop('stand', None), stand_beginn)
    erklaert = [u['szenario'] for u in eintraege if not u.get('bestanden')
                and (u.get('bekannte_grenze') or {}).get('wie_beschrieben')]
    summe = {'kriterien': [0, 0], 'vorbedingungen': [0, 0]}
    for u in eintraege:
        for gruppe in summe:
            pruefungen = u.get(gruppe) or {}
            summe[gruppe][0] += sum(1 for ok in pruefungen.values() if ok)
            summe[gruppe][1] += len(pruefungen)
    stand_einheitlich = (stand_gleich(stand_beginn, stand_ende)
                         and all(u['stand_wie_beginn'] for u in eintraege))
    gesamt = {
        'bestanden': [u['szenario'] for u in eintraege if u.get('bestanden')],
        'nicht_bestanden_erklaert': erklaert,
        'nicht_bestanden': [u['szenario'] for u in eintraege
                            if not u.get('bestanden') and u['szenario'] not in erklaert],
        'lauf_gescheitert': [u['szenario'] for u in eintraege
                             if u.get('fehler') or u.get('rueckgabe') not in (0, 1)],
        'bekannte_grenzen': [dict(szenario=u['szenario'], **(u.get('bekannte_grenze') or {}))
                             for u in eintraege if u.get('bekannte_grenze')],
        'zusatz': [u['szenario'] for u in eintraege if u.get('zusatz')],
        'ergebniskriterien_erfuellt': '{}/{}'.format(*summe['kriterien']),
        'vorbedingungen_erfuellt': '{}/{}'.format(*summe['vorbedingungen']),
        'stand_einheitlich': stand_einheitlich}
    gesamt['in_ordnung'] = (bool(eintraege) and not gesamt['nicht_bestanden']
                            and stand_einheitlich)
    return {'stand_beginn': stand_beginn,
            'stand_ende': None if stand_gleich(stand_beginn, stand_ende) else stand_ende,
            'szenarien': eintraege, 'gesamt': gesamt}


def alle(ausgabe: Path, domaene: int, manifest_pfad: Path, auswahl=None) -> int:
    """Alle (oder ausgewählte) Szenarien nacheinander, je im eigenen PID-Namensraum."""
    manifest = lade_manifest(manifest_pfad)
    ausgabe.mkdir(parents=True, exist_ok=True)
    stand_beginn = stand_erfassen(REPO, manifest_pfad)
    eintraege = []
    for s in manifest['szenarien']:
        if auswahl and s['id'] not in auswahl:
            continue
        ordner = ausgabe / s['id']
        argv = ['unshare', '--pid', '--fork', '--mount-proc', sys.executable, str(Path(__file__)),
                '--szenario', s['id'], '--ausgabe', str(ordner), '--domain', str(domaene),
                '--manifest', str(manifest_pfad)]
        beginn = time.monotonic()
        rueck = subprocess.run(argv, stdin=subprocess.DEVNULL).returncode
        try:
            e = json.loads((ordner / 'ergebnis.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            e = {}
        eintraege.append({'szenario': s['id'], 'zusatz': bool(s.get('zusatz')),
                          'rueckgabe': rueck, 'bestanden': e.get('bestanden'),
                          'zaehlung': e.get('zaehlung'), 'kriterien': e.get('kriterien'),
                          'vorbedingungen': e.get('vorbedingungen'),
                          'einordnung': e.get('einordnung'),
                          'sim_abweichungen': e.get('sim_abweichungen'),
                          'bekannte_grenze': e.get('bekannte_grenze'),
                          'fehler': e.get('fehler'), 'stand': e.get('stand'),
                          'dauer_s': round(time.monotonic() - beginn),
                          'kennzahlen': kennzahlen(e)})
    uebersicht = uebersicht_bauen(eintraege, stand_beginn, stand_erfassen(REPO, manifest_pfad))
    (ausgabe / 'uebersicht.json').write_text(json.dumps(uebersicht, ensure_ascii=False, indent=1),
                                             encoding='utf-8')
    for u in uebersicht['szenarien']:
        if u['bestanden']:
            urteil = 'BESTANDEN'
        elif u['szenario'] in uebersicht['gesamt']['nicht_bestanden_erklaert']:
            urteil = 'NICHT BESTANDEN, bekannte Grenze wie beschrieben'
        else:
            urteil = 'NICHT BESTANDEN'
        z = u.get('zaehlung') or {}
        print(f"{u['szenario']:26s} {urteil} (Kriterien {z.get('kriterien', '-')}, "
              f"Vorbedingungen {z.get('vorbedingungen', '-')}, Rückgabe {u['rueckgabe']}, "
              f"{u['dauer_s']} s)" + (f" – {u['fehler']}" if u['fehler'] else ''))
    g = uebersicht['gesamt']
    print(f"Ergebniskriterien {g['ergebniskriterien_erfuellt']}, Vorbedingungen "
          f"{g['vorbedingungen_erfuellt']}; Stand einheitlich: {g['stand_einheitlich']} "
          f"(HEAD {(stand_beginn.get('git') or {}).get('head', '?')[:12]}, installiert wie src/: "
          f"{(stand_beginn.get('install') or {}).get('wie_src')}, geladene Module wie src/: "
          f"{(stand_beginn.get('module') or {}).get('wie_src')})")
    return 0 if g['in_ordnung'] else 1


def im_eigenen_pid_namensraum() -> bool:
    """Läuft dieser Prozess als PID 1 eines eigenen PID-Namensraums (unshare --pid)?"""
    return os.getpid() == 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--szenario', help='ein Szenario (im eigenen PID-Namensraum starten)')
    p.add_argument('--alle', action='store_true', help='alle Szenarien nacheinander')
    p.add_argument('--nur', nargs='*', default=None, help='mit --alle: nur diese Szenarien')
    p.add_argument('--ausgabe', type=Path, required=True)
    p.add_argument('--domain', type=int, default=96)
    p.add_argument('--manifest', type=Path, default=MANIFEST)
    p.add_argument('--ohne-abgleich', action='store_true',
                   help='Vorprüfung ohne Vollscan-Abgleich (schneller)')
    p.add_argument('--abzug', action='store_true',
                   help='mit --szenario: Abzug des Produkts nach „bereit“ nehmen '
                        '(produkt_abzug.json; Referenz mit raumfahrt_grundlinie.py abzug-ablegen)')
    a = p.parse_args(argv)
    if not 0 <= a.domain <= 232:
        print('ROS_DOMAIN_ID außerhalb 0..232')
        return 3
    if a.alle and a.abzug:
        print('--abzug nur mit --szenario (ein Lauf, etwa gleicher_raum)')
        return 3
    if a.alle:
        return alle(a.ausgabe, a.domain, a.manifest, a.nur)
    if not a.szenario:
        p.error('--szenario oder --alle angeben')
    if not im_eigenen_pid_namensraum():
        print('ABBRUCH: nur im eigenen PID-Namensraum starten '
              '(unshare --pid --fork --mount-proc ...) oder mit --alle.')
        return 3
    # --abzug nur, wenn verlangt, als Argument (Aufruf sonst genau wie vorher)
    return lauf(a.szenario, a.ausgabe, a.domain, a.manifest,
                mit_vorpruefung=not a.ohne_abgleich, **({'abzug': True} if a.abzug else {}))


if __name__ == '__main__':
    sys.exit(main())

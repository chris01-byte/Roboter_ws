"""Bewertung der neuen Größen der Raumfahrt-Simulation (reine Teile, ohne ROS).

Entwurf „Simulation der Raumfahrt anpassen“, Abschnitte 3.10, 3.11 und 3.13.
Seit S4: Produktschalter mit Wertelisten und Nachweis je Wert, Befehlskette
(Sender und Empfänger gegen die Listen aus ``tools/kartierung/raumfahrt_pruefen.py``,
Vorläufer jedes Fahrbefehls) und Abzug des Produkts bei „aus“.

Schalter (Entscheidungen des Integrators 2.2 und 4.11): ``wiederfinden`` mit
fünf Stufen, die Zusätze ``wiederfinden_bewegung_scharf`` und
``wiederfinden_heck_bestaetigt``, ``freikommen``; kein ``freikommen_weiche``.
Werte sind Text wie auf der Kommandozeile von ``ros2 launch``. Solange ein
Paket keinen Nachweis einträgt (``SCHALTER_NACHWEIS``), kennt jeder Schalter
wirksam nur seine Vorgabe: Ein anderer Wert aus der Liste ist vor dem Start ein
Fehler (Rückgabe 3), ein Wert außerhalb der Liste schon beim Laden des Manifests.

„Aus bleibt wie heute“: Ohne den Szenarioschlüssel ``schalter`` startet der
Kern mit genau den Argumenten von vorher, und keine Prüfung dieses Moduls wird
Vorbedingung oder Kriterium. Die Befehlskette wird trotzdem gelesen und
festgehalten (nur der Graph, keine Nachricht, kein Dienst).

Seit S6 (Entwurf 3.11): Messgrößen der Lage, Bewegungsfenster, NOT-AUS als reine
Funktion (``notaus_auswerten``; der alte Zweig von raumfahrt_sim ruft sie), Halt ohne
frische Eingänge, Halt nur durch den Jazzy-Monitor, Rückwärtsfahrten, was eintreten
muss (``muss_eintreten``). Die reinen Hilfen der Zeitreihen (Weg, Drehung, Flanke,
Nullbefehl, Freigabe des Fahrtors) liegen seit S6 hier; raumfahrt_sim nimmt sie unter
denselben Namen. Ohne die neuen Schlüssel im Szenario wird keine davon Kriterium
oder Vorbedingung.

Seit Paket Wiederfinden Commit 8: ``wiederfinden=beobachten`` mit Nachweis, Modulen und
Soll der Kette (Sender der Lageprüfung); Verlauf und Auswertung der laufenden
Lageprüfung (``lagepruefung_*``, nur mit dem Schalter; mit „aus“ nichts Neues).

Seit Paket Wiederfinden Commit 15: ``wiederfinden=pruefen`` mit Nachweis (Wächter,
Lokalisierer, mission_manager), Modulen und Soll der Kette wie ``raumfahrt_pruefen``
(Stetigkeit, Wächter liest /cmd_vel_nav mit, mission_manager liest den Wächterstatus);
Verlauf von Wächter und mission_manager (``standort_*``), Vergleich der nachgerechneten
Halteregel mit dem echten Wächter und die Bewertungen der Szenarien wf_pruefen (nur mit
dem Schalter; mit „aus“ und „beobachten“ nichts Neues).

Seit Simulation Commit 20 (Paket Wiederfinden, Stufe suchen): ``wiederfinden=suchen`` mit
Nachweis (dazu ``auto_relocalization`` und die Vorgaben des Ablaufs beim Wächter), Kette
wie pruefen; Verlauf des Ablaufs (Block ``relocalization`` des Wächterstatus,
``ABLAUF_SPALTEN``) und seiner Zeilen im Log (``ablauf_log``), die Messgrößen der Stufe
(``suchen_messen``) und die Schlüssel der Szenarien wf_suchen (``ERWARTET_SUCHEN``); nur mit
dem Schalter ab suchen, mit „aus“, „beobachten“ und „pruefen“ nichts Neues.

Seit Simulation Commit 24 (Paket Wiederfinden, Zusatz bewegung_scharf):
``wiederfinden_bewegung_scharf=true`` mit Nachweis (Wächter ``unbidden_motion_loss`` true), Kette
wie die Stufe allein; ``unbidden_motion_loss`` (false) im Abzug ohne Schalter kein Unterschied
(``ABZUG_NEU_AUF_VORGABE``). Messgrößen des Zusatzes (``scharf_messen``: Verluste der Art unbidden
aus dem Verlauf des Wächters, je Versetzen Zeit bis dahin, Freigaben ohne neuen Suchauftrag) und
die Schlüssel ``ERWARTET_SCHARF``, nur mit dem Zusatz. Dazu für jedes Tragen von Hand über
Sekunden (``tragen_messen``, in der Auswertung suchen): was beim Tragen beginnt (Suchaufträge,
Annahmen, Missionen) und Proben confirmed bei falscher Lage, nur gezählt; das Schutzkriterium
``kein_fahrbefehl_bei_falscher_lage`` (mit jedem Schalter, nur mit dem Schlüssel).
"""
from __future__ import annotations

import bisect
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

from raumfahrt_stoerungen import DREHEN_V, DREHEN_W, STEHEN_V, STEHEN_W

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
KARTIERUNG = REPO / 'tools' / 'kartierung'

# ---------------------------------------------------------------------------
#  Produktschalter (Entwurf 3.10)
# ---------------------------------------------------------------------------

# Name: (erlaubte Werte, Vorgabe). Namen und Werte aus dem Entwurf Wiederfinden
# (Abschnitt 4: ein Argument mit fünf Stufen, jede schließt die vorige ein; zwei
# Zusätze mit Vorgabe false) und dem Entwurf Freikommen (Abschnitt 5: ein
# Wahrheitswert). Jedes Paket bestätigt oder ändert seinen Eintrag im eigenen Commit.
PRODUKT_SCHALTER = {
    # seit KONZEPT 10.42 eine Stufe mehr: selbst (sucht mit kurzen Bewegungen)
    'wiederfinden': (('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst'), 'aus'),
    'wiederfinden_bewegung_scharf': (('false', 'true'), 'false'),
    'wiederfinden_heck_bestaetigt': (('false', 'true'), 'false'),
    'freikommen': (('false', 'true'), 'false'),
    # Einparken (KONZEPT 10.32): ein Wahrheitswert, Vorgabe false
    'einparken': (('false', 'true'), 'false'),
    # Paket Annäherung (KONZEPT 10.40): ein Wahrheitswert, Vorgabe false, nur mit einparken
    'annaeherung': (('false', 'true'), 'false'),
    # Selbstheilung der Sensoren und von selbst weiterfahren (KONZEPT 10.42): je ein
    # Wahrheitswert, Vorgabe false
    'sensorheilung': (('false', 'true'), 'false'),
    'weiterfahren': (('false', 'true'), 'false'),
}
# Gültige Verbindungen, wie sie die Startprüfung des Kerns verlangen wird (sonst
# „nichts gestartet“): (Name, Wert) -> {anderer Schalter: erlaubte Werte}.
# Zusätze nach Entwurf Wiederfinden 4; freikommen nur mit Wiederfinden ab pruefen
# (Entscheidungen 3.9 b und 4.4, Entwurf Freikommen 3.11).
SCHALTER_VORAUSSETZUNG = {
    ('wiederfinden_bewegung_scharf', 'true'): {'wiederfinden': ('pruefen', 'suchen', 'umsehen',
                                                                'selbst')},
    ('wiederfinden_heck_bestaetigt', 'true'): {'wiederfinden': ('umsehen', 'selbst')},
    # Stufe selbst nur mit dem Zusatz (raumfahrt_kern.launch.py WIEDERFINDEN_VERLANGT)
    ('wiederfinden', 'selbst'): {'wiederfinden_heck_bestaetigt': ('true',)},
    ('freikommen', 'true'): {'wiederfinden': ('pruefen', 'suchen', 'umsehen', 'selbst')},
    # Paket Annäherung nur mit Einparken (raumfahrt_kern.launch.py ANNAEHERUNG_GRUND_EINPARKEN)
    ('annaeherung', 'true'): {'einparken': ('true',)},
    # Von selbst weiterfahren nur mit Selbstheilung, Wiederfinden ab pruefen und dem Zusatz,
    # der eine Bewegung ohne Befehl bemerkt (raumfahrt_kern.launch.py _weiterfahren_pruefen)
    ('weiterfahren', 'true'): {'sensorheilung': ('true',),
                               'wiederfinden': ('pruefen', 'suchen', 'umsehen', 'selbst'),
                               'wiederfinden_bewegung_scharf': ('true',)},
}
# Statusthema der laufenden Lageprüfung des Pakets Wiederfinden (ab Stufe beobachten):
# wie raumfahrt_pruefen.LAGEPRUEFUNG und die Vorgabe von pose_check_status_topic im
# global_scan_localizer (ein Test hält alle drei gleich)
LAGEPRUEFUNG_THEMA = '/localization/pose_check_json'
# Kennung der Stetigkeit, die der Wächter ab Stufe pruefen sendet (Wiederfinden Commit 10;
# raumfahrt_pruefen.STETIGKEIT). Unter pruefen sendet sie niemand.
STETIGKEIT_THEMA = '/localization/continuity_epoch'
# Status des Wächters (raumfahrt_pruefen.WAECHTERSTATUS); ab pruefen liest ihn der
# mission_manager (report_localization_state)
WAECHTERSTATUS_THEMA = '/localization/status_json'
# Seit Simulation Commit 34 (Stufe umsehen): Fenster-Nummer des Wächters und Status des
# Umsehen-Knotens (raumfahrt_pruefen.UMSEHEN_FENSTER, UMSEHEN_STATUS; Vorgaben von
# look_around_window_topic und look_around_status_topic im Wächter, window_topic und
# status_topic im Knoten; ein Test hält alle gleich), Name des Umsehen-Knotens
# (raumfahrt_kern.launch.py UMSEHEN_KNOTEN) und der Sucheingang des Fahrtors, auf dem mit
# dem Zusatz heck_bestaetigt der Umsehen-Knoten sendet (raumfahrt_pruefen.SUCHEINGANG)
UMSEHEN_FENSTER_THEMA = '/localization/look_around_window'
UMSEHEN_STATUS_THEMA = '/localization/look_around_json'
UMSEHEN_KNOTEN = 'localization_look_around'
SUCHEINGANG_THEMA = '/cmd_vel_localization_raw'
# Stand der Sensorprüfung des Fahrtors (HWT601 und Radsensoren; raumfahrt_pruefen.HWT_STATUS).
# In der Simulation gibt es ihn nur mit dem Szenarioschlüssel sensorkette
# (raumfahrt_sensorkette): Ohne ihn ist die Prüfung im Fahrtor aus (SIM_ABWEICHUNG).
SENSORSTAND_THEMA = '/fusion/hwt601/status_json'
# Nachweis je Wert ungleich der Vorgabe, nach „bereit“ geprüft:
# (Name, Wert) -> {'knoten': (Knoten im Graphen), 'knoten_fehlen': (Knoten, die
# nicht laufen dürfen), 'parameter': {Knoten: {Parameter: Sollwert}}}.
# Ohne Eintrag kennt ein Schalter wirksam nur seine Vorgabe: Ein Wert ungleich der
# Vorgabe ohne Eintrag ist vor dem Start ein Fehler (Rückgabe 3).
SCHALTER_NACHWEIS = {
    # Paket Wiederfinden, Stufe beobachten (Entwurf Wiederfinden 2.3 und 4, Commit 8):
    # Knotensatz wie heute (kein neuer Knoten; deshalb auch keiner, der bei „aus“ fehlen
    # müsste). Der Kern setzt nur continuous_pose_check true; die übrigen Werte der
    # Prüfung sind die Vorgaben, die der Lokalisierer erst mit dem Schalter deklariert
    # (ein Test liest sie aus global_scan_localizer.py und raumfahrt_kern.launch.py).
    ('wiederfinden', 'beobachten'): {
        'knoten': (),
        'parameter': {'global_scan_localizer': {
            'continuous_pose_check': True,
            'pose_check_status_topic': LAGEPRUEFUNG_THEMA,
            'pose_check_period_s': 0.5,
            'pose_check_amcl_pose_topic': '/amcl_pose',
            'pose_check_tolerance_m': 0.30,
            'pose_check_tolerance_yaw_deg': 12.0,
            'pose_check_tf_timeout_s': 1.5,
            # seit KONZEPT 10.42: zwei Schalter der Stufe selbst, darunter false
            'several_views': False,
            'settle_pose': False}}},
    # Paket Wiederfinden, Stufe pruefen (Entwurf Wiederfinden 2.4, 2.9 und 4, Commit 15):
    # Knotensatz wie heute. Der Kern setzt ab pruefen (WIEDERFINDEN_SCHALTER) beim Wächter
    # continuous_pose_check und unbidden_motion_watch, beim mission_manager
    # report_localization_state; auto_relocalization bleibt false (erst Stufe suchen). Die
    # übrigen Werte sind die Vorgaben, die Wächter und mission_manager erst mit dem
    # Schalter deklarieren (ein Test liest sie mit ast aus beiden Dateien); der
    # Lokalisierer wie mit beobachten (pruefen schließt beobachten ein).
    ('wiederfinden', 'pruefen'): {
        'knoten': (),
        'parameter': {
            'global_scan_localizer': {
                'continuous_pose_check': True,
                'pose_check_status_topic': LAGEPRUEFUNG_THEMA,
                'pose_check_period_s': 0.5,
                'pose_check_amcl_pose_topic': '/amcl_pose',
                'pose_check_tolerance_m': 0.30,
                'pose_check_tolerance_yaw_deg': 12.0,
                'pose_check_tf_timeout_s': 1.5,
                'several_views': False,
                'settle_pose': False},
            'localization_guard': {
                'continuous_pose_check': True,
                'unbidden_motion_watch': True,
                'auto_relocalization': False,
                # seit Simulation Commit 34: der Schalter der Stufe umsehen (ein Wächter der
                # Stufe pruefen oder suchen hat ihn false)
                'allow_look_around': False,
                'pose_check_status_topic': LAGEPRUEFUNG_THEMA,
                'pose_check_timeout_s': 2.0,
                'pose_check_refuted_count': 2,
                'pose_check_confirm_count': 2,
                'pose_check_bridge_distance_m': 0.30,
                'odom_topic': '/odom',
                'odom_timeout_s': 0.5,
                'continuity_topic': STETIGKEIT_THEMA,
                # seit KONZEPT 10.42: Schalter der Stufe selbst, darunter false
                'several_views': False,
                'gate_output_topic': '/cmd_vel_nav',
                'unbidden_motion_m': 0.02,
                'unbidden_motion_rad': 0.05,
                'standstill_linear_mps': 0.005,
                'standstill_angular_radps': 0.01,
                'unbidden_quiet_s': 2.0},
            'mission_manager': {
                'report_localization_state': True,
                'localization_status_topic': WAECHTERSTATUS_THEMA,
                'localization_status_timeout_s': 2.0}}},
}
# Paket Wiederfinden, Stufe suchen (Entwurf Wiederfinden 2.5, 3.2 und 4; Simulation Commit 20):
# Knotensatz wie heute. Der Kern setzt ab suchen zusätzlich auto_relocalization true beim
# Wächter (WIEDERFINDEN_SCHALTER); Lokalisierer und mission_manager wie mit pruefen. Die
# übrigen Werte des Wächters sind die Vorgaben, die er erst mit dem Schalter deklariert
# (_setup_relocalization: Ablauf aus relocalization_policy, Dienst zum Leeren der lokalen
# Kostenkarte; ein Test liest sie mit ast und aus relocalization_policy).
_PRUEFEN_NACHWEIS = SCHALTER_NACHWEIS[('wiederfinden', 'pruefen')]['parameter']
LOKALE_KOSTENKARTE_LEEREN = '/local_costmap/clear_entirely_local_costmap'
SCHALTER_NACHWEIS[('wiederfinden', 'suchen')] = {
    'knoten': (),
    'parameter': {
        'global_scan_localizer': dict(_PRUEFEN_NACHWEIS['global_scan_localizer']),
        'localization_guard': dict(
            _PRUEFEN_NACHWEIS['localization_guard'],
            auto_relocalization=True,
            relocalization_orders_without_turn=2,
            relocalization_pause_s=5.0,
            relocalization_order_timeout_s=60.0,
            standstill_time_s=1.0,
            episode_reset_distance_m=1.0,
            local_costmap_clear_service=LOKALE_KOSTENKARTE_LEEREN),
        'mission_manager': dict(_PRUEFEN_NACHWEIS['mission_manager'])}}
# Paket Wiederfinden, Zusatz bewegung_scharf (Entwurf Wiederfinden 2.4 „Scharf“, 2.5 letzte
# Zeile der Tabelle „Bewegung ohne Befehl“, 4; Simulation Commit 24): Knotensatz wie heute. Der
# Kern setzt mit wiederfinden_bewegung_scharf:=true genau beim Wächter unbidden_motion_loss
# true (WIEDERFINDEN_ZUSAETZE_GEBAUT, nur mit pruefen und suchen; raumfahrt_pruefen.
# BEWEGUNG_SCHARF_SCHALTER fragt denselben Parameter ab). Neue Parameter mit eigenen Vorgaben
# gibt es dazu nicht; die Werte der Stufe kommen aus deren Eintrag (nachweis_soll vereinigt
# beide, der Zusatz zuletzt). Ein Test liest Kern und Prüfwerkzeug.
SCHALTER_NACHWEIS[('wiederfinden_bewegung_scharf', 'true')] = {
    'knoten': (),
    'parameter': {'localization_guard': {'unbidden_motion_loss': True}}}
# Paket Wiederfinden, Stufe umsehen (Entwurf Wiederfinden 2.7, 2.8, 4; Simulation Commit 34):
# ein Knoten mehr, localization_look_around (bei jedem anderen Wert von wiederfinden darf er
# nicht laufen: nachweis_soll setzt ihn dort unter knoten_fehlen). Der Kern setzt ab umsehen
# beim Wächter zusätzlich allow_look_around true (WIEDERFINDEN_SCHALTER); Lokalisierer und
# mission_manager wie mit suchen. Die übrigen Werte des Wächters sind die Vorgaben, die er
# erst mit dem Schalter deklariert (_look_around_policy_parameters, _setup_look_around; Werte
# aus relocalization_policy). Ohne den Zusatz heck_bestaetigt: Fahrtor mit
# allow_look_around_unseen_rear false (das Fahrtor deklariert den Schalter immer, seine
# Grenzen nur mit true), Umsehen-Knoten mit rear_unseen_confirmed false und den Vorgaben aller
# seiner Parameter (der Kern übergibt ihm ohne Zusatz keinen Parameter). Ein Test liest alle
# Werte mit ast aus Wächter, Fahrtor, Knoten und Kern.
_SUCHEN_NACHWEIS = SCHALTER_NACHWEIS[('wiederfinden', 'suchen')]['parameter']
SCHALTER_NACHWEIS[('wiederfinden', 'umsehen')] = {
    'knoten': (UMSEHEN_KNOTEN,),
    'parameter': {
        'global_scan_localizer': dict(_SUCHEN_NACHWEIS['global_scan_localizer']),
        'localization_guard': dict(
            _SUCHEN_NACHWEIS['localization_guard'],
            allow_look_around=True,
            # seit KONZEPT 10.42: Schalter der Stufe selbst, darunter false (3 Schritte)
            persistent_search=False,
            look_around_steps_per_loss=3,
            look_around_timeout_s=30.0,
            look_around_status_timeout_s=2.0,
            look_around_window_topic=UMSEHEN_FENSTER_THEMA,
            look_around_status_topic=UMSEHEN_STATUS_THEMA),
        'mission_manager': dict(_SUCHEN_NACHWEIS['mission_manager']),
        'cmd_vel_mission_gate': {'allow_look_around_unseen_rear': False,
                                 'allow_look_around_step': False},
        UMSEHEN_KNOTEN: {
            'rear_unseen_confirmed': False,
            'forward_step': False,
            'angular_speed': 0.15,
            'step_angle_deg': 90.0,
            'step_timeout_s': 18.0,
            'stall_ratio': 0.5,
            'stall_time_s': 1.5,
            'stall_startup_s': 1.0,
            'max_drift_m': 0.04,
            'settle_time_s': 1.0,
            'window_topic': UMSEHEN_FENSTER_THEMA,
            'status_topic': UMSEHEN_STATUS_THEMA,
            'scan_topic': '/scan_normiert',
            'odom_topic': '/odom',
            'ready_topic': '/localization/ready',
            'estop_topic': '/safety/estop',
            'scan_frame': 'laser_frame',
            'scan_min_valid_points': 50,
            'base_frame': 'base_link'}}}
# Zusatz heck_bestaetigt (Entwurf Wiederfinden 2.6, 2.7, 4; Entscheidung 3.4; Simulation Commit
# 34): Der Kern setzt mit wiederfinden_heck_bestaetigt:=true beim Fahrtor
# allow_look_around_unseen_rear true (WIEDERFINDEN_ZUSAETZE_GEBAUT) und beim Umsehen-Knoten
# rear_unseen_confirmed true (WIEDERFINDEN_ZUSATZ_WEITERE); raumfahrt_pruefen fragt dieselben
# zwei ab (HECK_SCHALTER_TOR, HECK_SCHALTER_KNOTEN). Dazu die Grenzen des Fahrtors, die es nur
# mit dem Schalter deklariert (_setup_look_around, read_only). nachweis_soll vereinigt mit der
# Stufe, der Zusatz zuletzt: Seine Werte ersetzen die false der Stufe.
SCHALTER_NACHWEIS[('wiederfinden_heck_bestaetigt', 'true')] = {
    'knoten': (),
    'parameter': {
        'cmd_vel_mission_gate': {
            'allow_look_around_unseen_rear': True,
            'look_around_window_topic': UMSEHEN_FENSTER_THEMA,
            'look_around_max_angular': 0.15,
            'look_around_max_angle_deg': 100.0,
            'look_around_max_duration_s': 20.0,
            'look_around_max_drift_m': 0.05,
            'look_around_ring_m': 0.50,
            'look_around_ring_max_points': 3,
            'look_around_max_windows': 3,
            'look_around_max_total_angle_deg': 300.0,
            'look_around_min_pause_s': 1.0},
        UMSEHEN_KNOTEN: {'rear_unseen_confirmed': True}}}
# Stufe selbst (KONZEPT 10.42): wie umsehen, nur mit heck_bestaetigt. Der Kern setzt dazu
# (WIEDERFINDEN_SCHALTER und WIEDERFINDEN_WERTE ab selbst): Lokalisierer mit several_views,
# settle_pose und drei statt fünf Versuchen je Auftrag; Wächter mit several_views und
# persistent_search (sechs statt drei Schritte je Verlust); Umsehen-Knoten mit forward_step und
# dem Sensorstand des Fahrtors; Fahrtor mit allow_look_around_step. Die Werte von heck_bestaetigt
# kommen aus dessen Eintrag (nachweis_soll vereinigt beide, der Zusatz zuletzt). Ein Test liest
# alle Werte aus Kern und Knoten.
_UMSEHEN_NACHWEIS = SCHALTER_NACHWEIS[('wiederfinden', 'umsehen')]['parameter']
SCHALTER_NACHWEIS[('wiederfinden', 'selbst')] = {
    'knoten': (UMSEHEN_KNOTEN,),
    'parameter': {
        'global_scan_localizer': dict(
            _UMSEHEN_NACHWEIS['global_scan_localizer'],
            several_views=True,
            settle_pose=True,
            settle_mission_status_topic='/mission_manager/status_json',
            settle_mission_timeout_s=1.0,
            maximum_attempts_per_reset=3),
        'localization_guard': dict(
            _UMSEHEN_NACHWEIS['localization_guard'],
            several_views=True,
            persistent_search=True,
            look_around_steps_per_loss=6),
        'mission_manager': dict(_UMSEHEN_NACHWEIS['mission_manager']),
        'cmd_vel_mission_gate': {'allow_look_around_unseen_rear': False,
                                 'allow_look_around_step': True},
        UMSEHEN_KNOTEN: dict(_UMSEHEN_NACHWEIS[UMSEHEN_KNOTEN], forward_step=True,
                             drive_status_topic=SENSORSTAND_THEMA)}}
# Selbstheilung der Sensoren (KONZEPT 10.42): kein Knoten mehr. Der Kern setzt beim Fahrtor
# hwt_selbstheilung (SENSORHEILUNG_TOR; es verlangt die Sensorprüfung, in der Simulation also den
# Szenarioschlüssel sensorkette) und beim mission_manager status_sparsam (SENSORHEILUNG_MISSION).
# Den Schalter des Antriebsknotens (encoder_selbstheilung) setzt die Basis; sie läuft hier nicht.
SCHALTER_NACHWEIS[('sensorheilung', 'true')] = {
    'knoten': (),
    'parameter': {
        'cmd_vel_mission_gate': {'require_hwt601_fusion': True, 'hwt_selbstheilung': True},
        'mission_manager': {'status_sparsam': True}}}
# Von selbst weiterfahren (KONZEPT 10.42): kein Knoten mehr. Der Kern setzt beim mission_manager
# weiterfahren und den Namen des Fahrbefehls, den er mitliest (WEITERFAHREN_MISSION); die übrigen
# Parameter deklariert der Dienst nur mit dem Schalter (_setup_weiterfahren).
SCHALTER_NACHWEIS[('weiterfahren', 'true')] = {
    'knoten': (),
    'parameter': {
        'mission_manager': {
            'weiterfahren': True,
            'antriebsbefehl_topic': '/cmd_vel',
            'weiterfahren_sensorpruefung': True,
            'sensorstand_topic': SENSORSTAND_THEMA,
            'naehe_leeren_dienst': '/local_costmap/clear_around_local_costmap'}}}
# Paket Freikommen (Entwurf Freikommen 3.10 und 5; Simulation F14): ein Knoten mehr, freikommen
# (bei false darf er nicht laufen: nachweis_soll setzt ihn dort unter knoten_fehlen). Der Kern
# setzt mit freikommen:=true beim Fahrtor genau allow_freikommen true (FREIKOMMEN_TOR), beim
# mission_manager report_freikommen und freikommen_abbruch true (FREIKOMMEN_MISSION) und den Baum
# mit Freikommen (FREIKOMMEN_BAUM) für bt_navigator und mission_manager; der Glätter lädt als
# dritte Datei nav2_freikommen.yaml (min_velocity x −0,05). Dazu die Themen, die Fahrtor und
# mission_manager nur mit dem Schalter deklarieren (_setup_freikommen, _setup_freikommen_report),
# und der Knoten mit den Vorgaben aller seiner Parameter (der Kern übergibt ihm keine). Ein Test
# liest alle Werte aus Kern, Fahrtor, mission_manager, Knoten und Overlay.
FREIKOMMEN_KNOTEN = 'freikommen'
FREIKOMMEN_EINGANG = '/cmd_vel_freikommen_raw'
FREIKOMMEN_TOR_STAND_THEMA = '/fahrtor/freikommen_json'
FREIKOMMEN_STAND_THEMA = '/freikommen/status_json'
FREIKOMMEN_BAUM = 'navigate_to_pose_raumfahrt_freikommen.xml'
FREIKOMMEN_GLAETTER_MIN = [-0.05, 0.0, -0.25]


class Dateiname(str):
    """Sollwert eines Parameters, der ein Pfad mit genau diesem Dateinamen am Ende ist (der
    Ort der Installation hängt am Lauf: Basis oder Überlagerung). wert_gleich vergleicht nur
    den Namen nach dem letzten „/“."""


SCHALTER_NACHWEIS[('freikommen', 'true')] = {
    'knoten': (FREIKOMMEN_KNOTEN,),
    'parameter': {
        'cmd_vel_mission_gate': {
            'allow_freikommen': True,
            # seit G2: der Unterschalter bleibt mit freikommen allein aus
            'allow_freikommen_gebogen': False,
            'freikommen_command_topic': FREIKOMMEN_EINGANG,
            'freikommen_status_topic': FREIKOMMEN_TOR_STAND_THEMA,
            'continuity_topic': STETIGKEIT_THEMA},
        'mission_manager': {
            'report_freikommen': True,
            'freikommen_abbruch': True,
            'freikommen_status_topic': FREIKOMMEN_STAND_THEMA,
            'go_to_room_behavior_tree': Dateiname(FREIKOMMEN_BAUM)},
        'bt_navigator': {'default_nav_to_pose_bt_xml': Dateiname(FREIKOMMEN_BAUM)},
        'velocity_smoother': {'min_velocity': list(FREIKOMMEN_GLAETTER_MIN)},
        FREIKOMMEN_KNOTEN: {
            'befehl_mps': 0.036,
            'rand_m': 0.15,
            'punkte_mehr_als': 3,
            'regler_halt_s': 1.25,
            'anfrage_frist_s': 3.0,
            'gesperrt_ab_s': 0.25,
            'gesperrt_fenster_s': 10.0,
            'bewegt_m': 0.10,
            'bewegt_rad': 0.05,
            'scan_alter_s': 0.3,
            'stand_alter_s': 0.5,
            'stillstand_s': 0.3,
            'ohne_fortschritt_s': 2.5,
            'fortschritt_m': 0.01,
            'drehring_m': 0.55,
            'tor_status_topic': FREIKOMMEN_TOR_STAND_THEMA,
            'status_topic': FREIKOMMEN_STAND_THEMA,
            'odom_topic': '/odom',
            'scan_topic': '/scan_normiert',
            'mission_status_topic': '/mission_manager/status_json',
            'regler_topic': '/cmd_vel_nav_raw',
            'tor_topic': '/cmd_vel_nav',
            'scan_frame': 'laser_frame',
            'base_frame': 'base_link',
            'scan_min_valid_points': 50,
            # seit G4: gebogenes Freikommen, Vorgabe false (mit freikommen_gebogen true)
            'gebogen': False,
            # seit KONZEPT 10.44: true nur mit annaeherung zusammen (NACHWEIS_ZUSAMMEN)
            'annaeherung': False}}}
# Einparken (KONZEPT 10.32): ein Knoten mehr, tuerweg_planer (bei false darf er nicht laufen),
# mit art einparken und den Zieltoleranzen des Reglers (raumfahrt_kern.launch.py
# EINPARKEN_PARAMETER; ein Test hält beide gleich). Die Umbenennung von Aktion und Prüfdienst
# des Planers, der Baum mit Etappen und nav2_einparken.yaml sind keine Parameter dieses
# Knotens; ob der Baum über das Einparken plant, zeigt der Lauf an den Meldungen des Knotens
# („Einparken: Etappe …“ in launch.log).
EINPARKEN_KNOTEN = 'tuerweg_planer'
SCHALTER_NACHWEIS[('einparken', 'true')] = {
    'knoten': (EINPARKEN_KNOTEN,),
    'parameter': {EINPARKEN_KNOTEN: {'art': 'einparken', 'ziel_toleranz_xy': 0.15,
                                     'ziel_toleranz_gier': 0.15,
                                     'haltepunkte_ordner': '~/.local/share/amadeus/haltepunkte',
                                     'durchfahrten_ordner':
                                         '~/.local/share/amadeus/durchfahrten',
                                     'scan_thema': '/scan_normiert'}}}
# Paket Annäherung (KONZEPT 10.40): kein Knoten mehr; der Türweg-Knoten bekommt annaeherung
# true und keinen Ordner für angelernte Durchfahrten (raumfahrt_kern.launch.py
# ANNAEHERUNG_PARAMETER), der Kollisionsmonitor lädt
# kollisionsmonitor_annaeherung.yaml (Annaeherung und Rückhalt StopKontur), der Regler
# nav2_annaeherung.yaml als letzte Datei (Regler „Gerade“), der Planer dieselbe Datei
# (zweiter Rechenweg „GridBasedVoll“). Den Planer-Kreis (robot_radius
# der globalen Kostenkarte, Knoten /global_costmap/global_costmap) prüft der Lauf nicht; ein
# Vertragstest hält Datei und Start fest.
SCHALTER_NACHWEIS[('annaeherung', 'true')] = {
    'parameter': {EINPARKEN_KNOTEN: {'annaeherung': True, 'durchfahrten_ordner': ''},
                  'collision_monitor': {'polygons': ['Annaeherung', 'StopKontur']},
                  'planner_server': {'planner_plugins': ['GridBased', 'GridBasedVoll']},
                  'controller_server': {'controller_plugins': ['FollowPath', 'Durchfahrt',
                                                               'Gerade']}}}
# Zwei Pakete zusammen: was der Start erst mit beiden Werten anders setzt (geht den Einträgen
# der einzelnen Werte vor). Ohne beide Werte dürfen die Knoten hier nicht laufen.
# - Einparken und Freikommen: der Baum mit beidem (EINPARKEN_FREIKOMMEN_BAUM).
# - Annäherung und Freikommen (KONZEPT 10.44, Zurücksetzen aus einer Klemme): der Knoten
#   monitor_kontur, die Schalter an Fahrtor, Knoten und Türweg-Planer (raumfahrt_kern.launch.py
#   ZURUECK_TOR, ZURUECK_KNOTEN, ZURUECK_PLANER) und das Overlay des Kollisionsmonitors.
EINPARKEN_FREIKOMMEN_BAUM = 'navigate_to_pose_raumfahrt_freikommen_einparken.xml'
ZURUECK_KNOTEN = 'monitor_kontur'
NACHWEIS_ZUSAMMEN = {
    (('einparken', 'true'), ('freikommen', 'true')): {
        'knoten': (),
        'parameter': {
            'mission_manager': {
                'go_to_room_behavior_tree': Dateiname(EINPARKEN_FREIKOMMEN_BAUM)},
            'bt_navigator': {
                'default_nav_to_pose_bt_xml': Dateiname(EINPARKEN_FREIKOMMEN_BAUM)}}},
    (('annaeherung', 'true'), ('freikommen', 'true')): {
        'knoten': (ZURUECK_KNOTEN,),
        'parameter': {
            'cmd_vel_mission_gate': {'freikommen_annaeherung': True},
            FREIKOMMEN_KNOTEN: {'annaeherung': True,
                                'monitor_ein_topic': '/cmd_vel_smoothed',
                                'monitor_aus_topic': '/cmd_vel'},
            EINPARKEN_KNOTEN: {'zuruecksetzen': True},
            'collision_monitor': {'Annaeherung.footprint_topic': '/kollisionsmonitor_kontur',
                                  'Annaeherung.polygon_pub_topic': '/kollisionsmonitor_sicht',
                                  'Annaeherung.visualize': True}}},
}
NACHWEIS_SCHLUESSEL = frozenset({'knoten', 'knoten_fehlen', 'parameter'})
# Weitere Schlüssel der Jazzy-Zusatzdatei, nur mit diesem Schalterwert erlaubt und
# dann Pflicht: (Name, Wert) -> {(Knoten, Parameterpfad): 'format'}. Nur Format,
# nie eine Sicherheitsabweichung. Wer einträgt, ergänzt raumfahrt_sim.jazzy_zusatz im
# selben Commit (Werte aus der Produktdatei); sonst fehlt der Schlüssel (Rückgabe 3).
ZUSATZ_SCHLUESSEL_SCHALTER = {
    # Weitere Regler desselben Typs: am Ziel nicht einrasten, wie Humble
    # (raumfahrt_sim.ZIEL_EINRASTEN)
    ('einparken', 'true'): {('controller_server', 'Durchfahrt.stateful'): 'format'},
    # Paket Annäherung: die zwei Bereiche aus kollisionsmonitor_annaeherung.yaml im Format von
    # Jazzy (min_points = max_points + 1; Punkte als Text nur für StopKontur, die Annäherung
    # nimmt die Kontur der lokalen Kostenkarte)
    # und der zweite Rechenweg des Planers (nav2_annaeherung.yaml)
    ('annaeherung', 'true'): {('planner_server', 'GridBasedVoll.plugin'): 'format',
                              ('controller_server', 'Gerade.stateful'): 'format',
                              ('collision_monitor', 'Annaeherung.min_points'): 'format',
                              ('collision_monitor', 'StopKontur.points'): 'format',
                              ('collision_monitor', 'StopKontur.min_points'): 'format'},
    # Stufe selbst: Beim Start ohne Standort wartet die globale Kostenkarte. Humble wartet ohne
    # Frist, Jazzy gibt nach 60 s auf und startet Nav2 dann nicht mehr; die Frist reicht hier
    # über jeden Lauf (raumfahrt_sim.KARTE_WARTEN_S)
    ('wiederfinden', 'selbst'): {
        ('/global_costmap/global_costmap', 'initial_transform_timeout'): 'format'},
}
# Module, die die Knoten eines Schalters laden; in JEDEM Lauf mit src/ verglichen
# (unabhängig vom Szenario, damit stand.module über ein Manifest gleich bleibt):
# Name -> ('paket.modul', ...)
KNOTEN_MODULE_SCHALTER = {
    # Wiederfinden (Commit 8): Der Knoten global_scan_localizer steht schon in
    # raumfahrt_sim.KNOTEN_MODULE; dazu, was er aus robot_navigation lädt: die Regel der
    # Lageprüfung (pose_check), Maß und Karte des Starts (global_scan_matcher, auch von
    # pose_check geladen) und die Bindung an den Suchauftrag (localization_contract). Ein
    # Test liest die Importe beider Dateien und hält die Liste vollständig.
    # Seit Commit 15 (pruefen): was der Wächter dazu aus robot_navigation lädt (den Ablauf
    # relocalization_policy importiert er auf oberster Ebene, also in jeder Stufe; ab
    # pruefen hält er damit die Bewegung ohne Befehl) und die Annahmeregel des
    # mission_manager (execution_policy, ab pruefen Pflichtvergleich in raumfahrt_pruefen:
    # Missionsregeln). Ein Test liest die Importe und hält die Liste vollständig.
    # Seit Commit 20 (suchen): kein neues Modul aus src/; der Wächter lädt ab suchen dazu nur
    # nav2_msgs.srv (installiertes ROS-Paket, Dienst zum Leeren der Kostenkarte), der Ablauf
    # relocalization_policy steht schon in der Liste.
    # Seit Simulation Commit 34 (umsehen): der Umsehen-Knoten (Einstiegspunkt
    # localization_look_around) und der Drehbereich turn_area, den Fahrtor und Knoten laden
    # (das Fahrtor seit Wiederfinden Commit 25 in jeder Stufe). Ein Test liest die Importe des
    # Knotens und hält die Liste vollständig.
    'wiederfinden': ('robot_navigation.pose_check', 'robot_navigation.global_scan_matcher',
                     'robot_navigation.localization_contract',
                     'robot_navigation.relocalization_policy',
                     'mission_manager.execution_policy',
                     'robot_navigation.localization_look_around',
                     'robot_navigation.turn_area',
                     # Seit KONZEPT 10.42 (Stufe selbst): was Lokalisierer und Wächter dazu
                     # laden (in jeder Stufe, wirksam erst mit ihren Schaltern)
                     'robot_navigation.multi_view_match', 'robot_navigation.pose_settle',
                     'robot_navigation.search_proof'),
    # Paket Freikommen (Simulation F14): der Knoten (Einstiegspunkt freikommen), was er aus
    # robot_navigation lädt (Befund, Spur; turn_area steht schon oben), und die Meldungen des
    # mission_manager (lädt der Dienst in jeder Stellung). Die Spur lädt auch das Fahrtor. Ein
    # Test liest die Importe und hält die Liste vollständig. Seit der Anlauf-Sicherung (KONZEPT
    # 10.20 b) lädt das Fahrtor dazu freikommen_gleichlauf (Anlauf, Gleichlauf, Tempo).
    'freikommen': ('robot_navigation.freikommen', 'robot_navigation.freikommen_befund',
                   'robot_navigation.freikommen_spur', 'mission_manager.freikommen_meldung',
                   'robot_navigation.freikommen_gleichlauf',
                   # seit G2/G4 laden Fahrtor und Knoten auch diese (wirksam nur mit gebogen)
                   'robot_navigation.freikommen_weg', 'robot_navigation.freikommen_rueckfolger',
                   # mit annaeherung zusammen (KONZEPT 10.44): die Kontur für den
                   # Kollisionsmonitor
                   'robot_navigation.monitor_kontur', 'robot_navigation.rueckfahr_kontur'),
    # Einparken (KONZEPT 10.32): der Knoten (Einstiegspunkt tuerweg_planer) und seine Regel. Ein
    # Test liest die Importe und hält die Liste vollständig.
    'einparken': ('robot_navigation.tuerweg_planer', 'robot_navigation.einparken',
                  'robot_navigation.tuerweg', 'robot_navigation.haltepunkt',
                  'robot_navigation.durchfahrt', 'robot_navigation.laserbild',
                  # seit KONZEPT 10.44: ob der Kollisionsmonitor hält (wirksam mit
                  # zuruecksetzen)
                  'robot_navigation.freikommen_befund'),
    # Selbstheilung der Sensoren (KONZEPT 10.42): die Sensorprüfung, die das Fahrtor lädt
    'sensorheilung': ('robot_state_estimation.hwt601_fusion_guard',
                      'robot_state_estimation.hwt601_fusion_health'),
    # Von selbst weiterfahren: die Regeln, die der mission_manager in jeder Stellung lädt
    'weiterfahren': ('mission_manager.weiterfahrt',),
}
# Soll der Befehlskette zusätzlich zum Soll ohne Schalter:
# (Name, Wert) -> {'sender': {Thema: (Knoten, ...)}, 'empfaenger': {Thema: (...)},
# 'tor_eingaenge': (Thema, ...), 'empfaenger_mit': {Thema: (...)}}; tor_eingaenge sind
# weitere erklärte Eingänge des Fahrtors (Vorläufer von /cmd_vel_nav, vom Beobachter
# mitgeschrieben). Sender und Empfänger dürfen außer Themen /cmd_vel… die Statusthemen
# der Pakete nennen (KETTE_STATUS_THEMEN, je mit genau einem Sender wie in
# raumfahrt_pruefen). empfaenger_mit (seit Commit 15): Knoten, die ein Thema aus
# KETTE_LESE_THEMEN empfangen MÜSSEN (wie raumfahrt_pruefen.WIEDERFINDEN_EMPFAENGER
# außer /cmd_vel*: nur „empfängt“, weitere Empfänger und die Sender prüft dort niemand).
KETTE_SCHALTER = {
    # Wiederfinden beobachten (Commit 8): genau der global_scan_localizer sendet die
    # Lageprüfung (raumfahrt_pruefen.WIEDERFINDEN_QUELLEN); niemand im Produkt handelt
    # danach, also kein Empfänger (mitlesende Werkzeuge und der Beobachter zählen nicht).
    # Kein Fahrbefehl, kein neuer Eingang des Fahrtors.
    ('wiederfinden', 'beobachten'): {
        'sender': {LAGEPRUEFUNG_THEMA: ('global_scan_localizer',)},
        'empfaenger': {LAGEPRUEFUNG_THEMA: ()}},
    # Wiederfinden pruefen (Commit 15), wie raumfahrt_pruefen ab pruefen:
    # WIEDERFINDEN_QUELLEN (Lageprüfung vom Lokalisierer, Stetigkeit vom Wächter),
    # WIEDERFINDEN_EMPFAENGER (/cmd_vel_nav liest der Wächter nur mit, zusätzlich zum
    # velocity_smoother; den Wächterstatus empfängt der mission_manager). Die Lageprüfung
    # empfängt genau der Wächter, die Stetigkeit noch niemand im Produkt (erst das Paket
    # Freikommen). Kein Fahrbefehl, kein neuer Eingang des Fahrtors.
    ('wiederfinden', 'pruefen'): {
        'sender': {LAGEPRUEFUNG_THEMA: ('global_scan_localizer',),
                   STETIGKEIT_THEMA: ('localization_guard',)},
        'empfaenger': {LAGEPRUEFUNG_THEMA: ('localization_guard',),
                       STETIGKEIT_THEMA: (),
                       '/cmd_vel_nav': ('localization_guard',)},
        'empfaenger_mit': {WAECHTERSTATUS_THEMA: ('mission_manager',)}},
}
# Wiederfinden suchen (Commit 20), wie raumfahrt_pruefen ab suchen: dieselben Quellen und
# Empfänger wie ab pruefen (WIEDERFINDEN_QUELLEN, WIEDERFINDEN_EMPFAENGER nennen ab suchen
# nichts Neues). Der Wächter startet Suchaufträge über den Lokalisierer (Zustand, keine
# Nachricht) und ruft den Dienst zum Leeren der lokalen Kostenkarte (ein Dienst, kein Thema;
# belegt über Parameter im Nachweis und die Zeilen im Log, ablauf_log). Kein Fahrbefehl,
# kein neuer Eingang des Fahrtors.
KETTE_SCHALTER[('wiederfinden', 'suchen')] = {
    teil: dict(wert) for teil, wert in KETTE_SCHALTER[('wiederfinden', 'pruefen')].items()}
# Zusatz bewegung_scharf (Commit 24): nichts zusätzlich. raumfahrt_pruefen nennt mit
# --bewegung-scharf keine neue Quelle und keinen neuen Empfänger (es fragt nur den Parameter
# ab und liest affects_release im Status); der Wächter liest /cmd_vel_nav schon ab pruefen
# mit, sendet weiter nie Fahrbefehle. Leer heißt: Soll wie die Stufe allein.
KETTE_SCHALTER[('wiederfinden_bewegung_scharf', 'true')] = {}
# Wiederfinden umsehen (Simulation Commit 34), wie raumfahrt_pruefen ab umsehen: dazu die
# Fenster-Nummer genau vom Wächter und der Status genau vom Umsehen-Knoten
# (WIEDERFINDEN_QUELLEN); Empfänger nach Entwurf 2.12: die Fenster-Nummer empfängt der
# Umsehen-Knoten (das Fahrtor nur mit dem Zusatz heck_bestaetigt), den Status der Wächter.
# Ohne den Zusatz kein Fahrbefehl und kein neuer Eingang des Fahrtors (der Knoten legt keinen
# Sender an).
_SUCHEN_KETTE = KETTE_SCHALTER[('wiederfinden', 'suchen')]
KETTE_SCHALTER[('wiederfinden', 'umsehen')] = {
    'sender': dict(_SUCHEN_KETTE['sender'], **{UMSEHEN_FENSTER_THEMA: ('localization_guard',),
                                               UMSEHEN_STATUS_THEMA: (UMSEHEN_KNOTEN,)}),
    'empfaenger': dict(_SUCHEN_KETTE['empfaenger'],
                       **{UMSEHEN_FENSTER_THEMA: (UMSEHEN_KNOTEN,),
                          UMSEHEN_STATUS_THEMA: ('localization_guard',)}),
    'empfaenger_mit': dict(_SUCHEN_KETTE['empfaenger_mit'])}
# Zusatz heck_bestaetigt (Simulation Commit 34), wie raumfahrt_pruefen --heck-bestaetigt: auf
# dem Sucheingang sendet genau der Umsehen-Knoten (HECK_SENDER); er ist mit dem Zusatz ein
# erklärter Eingang des Fahrtors (Vorläufer von /cmd_vel_nav). Empfänger nach Entwurf 2.12:
# das Fahrtor empfängt die Fenster-Nummer und den Sucheingang (dessen Empfänger prüft das
# Werkzeug nicht; die Simulation prüft ihn mit dem Zusatz: genau das Fahrtor).
KETTE_SCHALTER[('wiederfinden_heck_bestaetigt', 'true')] = {
    'sender': {SUCHEINGANG_THEMA: (UMSEHEN_KNOTEN,)},
    'empfaenger': {UMSEHEN_FENSTER_THEMA: ('cmd_vel_mission_gate',),
                   SUCHEINGANG_THEMA: ('cmd_vel_mission_gate',)},
    'tor_eingaenge': (SUCHEINGANG_THEMA,)}
# Paket Freikommen (Simulation F14), wie raumfahrt_pruefen --freikommen: auf dem Eingang Freikommen
# sendet genau der Knoten freikommen (FREIKOMMEN_SENDER), er ist ein erklärter Eingang des Fahrtors;
# die zwei Stände kommen genau vom Fahrtor und vom Knoten (FREIKOMMEN_QUELLEN). Empfänger nach
# FREIKOMMEN_EMPFAENGER (Eingang: das Fahrtor; der Knoten liest Regler und Tor mit) und Entwurf
# 3.2, 3.3, 3.6: die Kennung der Stetigkeit empfängt jetzt das Fahrtor (unter pruefen noch
# niemand), den Stand des Fahrtors der Knoten, den Stand des Knotens der mission_manager.
KETTE_SCHALTER[('freikommen', 'true')] = {
    'sender': {FREIKOMMEN_EINGANG: (FREIKOMMEN_KNOTEN,),
               FREIKOMMEN_TOR_STAND_THEMA: ('cmd_vel_mission_gate',),
               FREIKOMMEN_STAND_THEMA: (FREIKOMMEN_KNOTEN,)},
    'empfaenger': {FREIKOMMEN_EINGANG: ('cmd_vel_mission_gate',),
                   '/cmd_vel_nav_raw': (FREIKOMMEN_KNOTEN,),
                   '/cmd_vel_nav': (FREIKOMMEN_KNOTEN,),
                   STETIGKEIT_THEMA: ('cmd_vel_mission_gate',),
                   FREIKOMMEN_TOR_STAND_THEMA: (FREIKOMMEN_KNOTEN,),
                   FREIKOMMEN_STAND_THEMA: ('mission_manager',)},
    'tor_eingaenge': (FREIKOMMEN_EINGANG,)}
# Einparken (KONZEPT 10.32): kein Fahrbefehl, kein Eingang des Fahrtors, kein Statusthema der
# Pakete (sein Stand tuerweg/stand_json ist kein Thema der Befehlskette)
KETTE_SCHALTER[('einparken', 'true')] = {}
# Paket Annäherung: kein Fahrbefehl, kein Eingang des Fahrtors, kein Statusthema
KETTE_SCHALTER[('annaeherung', 'true')] = {}
# Stufe selbst (KONZEPT 10.42): dieselben Quellen und Empfänger wie umsehen; Eingang und Sender der
# kurzen Bewegungen nennt der Zusatz heck_bestaetigt, ohne den es die Stufe nicht gibt.
KETTE_SCHALTER[('wiederfinden', 'selbst')] = {
    teil: dict(wert) for teil, wert in KETTE_SCHALTER[('wiederfinden', 'umsehen')].items()}
# Selbstheilung der Sensoren: kein Fahrbefehl, kein Eingang des Fahrtors, kein Statusthema
KETTE_SCHALTER[('sensorheilung', 'true')] = {}
# Von selbst weiterfahren: Der mission_manager liest /cmd_vel nur mit (steht Amadeus trotz
# Fahrbefehl, endet die Fahrt); raumfahrt_pruefen erwartet ihn dort mit --weiterfahren.
KETTE_SCHALTER[('weiterfahren', 'true')] = {'empfaenger': {'/cmd_vel': ('mission_manager',)}}
# Annäherung und Freikommen zusammen (raumfahrt_pruefen.ZURUECK_EMPFAENGER): Freikommen und
# Türweg-Planer lesen vor und nach dem Kollisionsmonitor mit, monitor_kontur davor.
KETTE_ZUSAMMEN = {
    (('annaeherung', 'true'), ('freikommen', 'true')): {
        'empfaenger': {'/cmd_vel_smoothed': (FREIKOMMEN_KNOTEN, EINPARKEN_KNOTEN, ZURUECK_KNOTEN),
                       '/cmd_vel': (FREIKOMMEN_KNOTEN, EINPARKEN_KNOTEN)}},
}
KETTE_SCHLUESSEL = frozenset({'sender', 'empfaenger', 'tor_eingaenge', 'empfaenger_mit'})
# Statusthemen der Pakete, die KETTE_SCHALTER außer /cmd_vel… nennen darf (Teilmenge von
# raumfahrt_pruefen.WIEDERFINDEN_QUELLEN; ein Test hält das fest). Seit Simulation Commit 34
# auch die zwei Themen der Stufe umsehen: unter umsehen sendet sie niemand (status_stumm_soll)
KETTE_STATUS_THEMEN = (LAGEPRUEFUNG_THEMA, STETIGKEIT_THEMA, UMSEHEN_FENSTER_THEMA,
                       UMSEHEN_STATUS_THEMA,
                       # seit Simulation F14 (Paket Freikommen, raumfahrt_pruefen.FREIKOMMEN_QUELLEN):
                       # ohne den Schalter sendet sie niemand (status_stumm_soll)
                       FREIKOMMEN_TOR_STAND_THEMA, FREIKOMMEN_STAND_THEMA)
# Themen, die KETTE_SCHALTER nur unter empfaenger_mit nennen darf (Teilmenge der Themen
# von raumfahrt_pruefen.WIEDERFINDEN_EMPFAENGER ohne /cmd_vel*; ein Test hält das fest).
# Der Wächter sendet seinen Status in jeder Stufe; deshalb ist er kein stummes Statusthema.
KETTE_LESE_THEMEN = (WAECHTERSTATUS_THEMA,)
# Erlaubte Bewegungsfenster je Schalterwert (bewertet ab S6): Drehen bei ready
# false ohne Mission, Rückwärts in der Mission
BEWEGUNG_FENSTER = ('suche_dreht', 'rueckwaerts_in_mission', 'suche_faehrt')
# Seit Simulation Commit 34: Mit dem Zusatz heck_bestaetigt dreht der Umsehen-Knoten bei ready
# false ohne Mission auf der Stelle (Fenster S: nach 1 s Stillstand, nur Drehen, Weg höchstens
# STILL_REST_M); ohne den Zusatz dreht nichts
BEWEGUNG_SCHALTER = {('wiederfinden_heck_bestaetigt', 'true'): ('suche_dreht',),
                     # Seit Simulation F14: mit freikommen fährt Amadeus in der Mission kurz
                     # gerade rückwärts (Fenster M mit Rückwärts; enger prüft das Kriterium
                     # rueckwaerts_nur_im_freikommen: nur, solange das Fahrtor aktiv meldet)
                     ('freikommen', 'true'): ('rueckwaerts_in_mission',),
                     # Seit KONZEPT 10.42: Mit der Stufe selbst fährt Amadeus bei ready false auch
                     # kurze Stücke gerade vorwärts, und beides auch, während eine Raumfahrt
                     # wartet (Phase wartet; das Fahrtor ist für Nav2 dann zu)
                     ('wiederfinden', 'selbst'): ('suche_dreht', 'suche_faehrt')}
# Grenzen der kurzen Schritte vorwärts (cmd_vel_mission_gate LOOK_AROUND_BLIND_SPEED_MPS,
# LOOK_AROUND_STEP_MAX_M, LOOK_AROUND_STEP_MAX_WINDOWS; ein Test vergleicht)
SCHRITT_V_MAX = 0.05
SCHRITT_WEG_MAX_M = 0.35
SCHRITTE_JE_VERLUST = 3
# Reine Prüffunktion eines Pakets für die Stichprobe ohne ROS (S7): Name -> 'modul:funktion'
PRUEFFUNKTION_SCHALTER = {}


def schalter_voll(schalter=None) -> dict:
    """Alle Produktschalter in der Reihenfolge der Tabelle, fehlende mit Vorgabe."""
    schalter = schalter or {}
    return {name: schalter.get(name, vorgabe) for name, (_, vorgabe) in PRODUKT_SCHALTER.items()}


def schalter_fuer(szenario: dict) -> dict:
    """Schalter eines Szenarios (``"schalter": {"wiederfinden": "suchen"}``), voll."""
    return schalter_voll((szenario or {}).get('schalter') or {})


def schalter_abweichend(voll: dict) -> list:
    """[(Name, Wert)] ungleich der Vorgabe, in der Reihenfolge der Tabelle."""
    return [(name, voll[name]) for name, (_, vorgabe) in PRODUKT_SCHALTER.items()
            if name in voll and voll[name] != vorgabe]


def zusammen(voll: dict, tabelle: dict) -> list:
    """[(gilt, Eintrag)] je Verbindung zweier Schalterwerte; gilt: beide Werte sind gesetzt."""
    gesetzt = set(schalter_abweichend(voll or {}))
    return [(set(verbindung) <= gesetzt, eintrag) for verbindung, eintrag in tabelle.items()]


def alle_auf_vorgabe(voll: dict) -> bool:
    return not schalter_abweichend(voll)


def schalter_pruefen(schalter, wo: str = 'schalter') -> None:
    """Schalter eines Szenarios beim Laden des Manifests (ValueError bei Fehler).

    Unbekannter Name, Wert außerhalb der Liste (auch ein Wahrheitswert statt Text)
    und eine ungültige Verbindung (SCHALTER_VORAUSSETZUNG) sind Fehler. Ob ein Wert
    einen Nachweis hat, prüft der Lauf vor dem Start (Rückgabe 3, nur dieses
    Szenario).
    """
    if not isinstance(schalter, dict):
        raise ValueError(f'{wo}: Wörterbuch erwartet, nicht {type(schalter).__name__}')
    for name, wert in schalter.items():
        if name not in PRODUKT_SCHALTER:
            raise ValueError(f'{wo}: unbekannter Schalter {name!r} (bekannt: '
                             + ', '.join(PRODUKT_SCHALTER) + ')')
        werte = PRODUKT_SCHALTER[name][0]
        if not isinstance(wert, str) or wert not in werte:
            raise ValueError(f'{wo}.{name}: Wert {wert!r} nicht in der Liste '
                             f'({", ".join(werte)}; Werte als Text)')
    voll = schalter_voll(schalter)
    for (name, wert), bedingung in SCHALTER_VORAUSSETZUNG.items():
        if voll.get(name) != wert:
            continue
        for anderer, erlaubt in bedingung.items():
            if voll.get(anderer) not in erlaubt:
                raise ValueError(f'{wo}: {name}={wert} nur mit {anderer} in '
                                 f'({", ".join(erlaubt)}), nicht {voll.get(anderer)!r}')


def schalter_ohne_nachweis(voll: dict, nachweis: dict = None) -> list:
    """[(Name, Wert)] ungleich der Vorgabe ohne Eintrag in SCHALTER_NACHWEIS."""
    nachweis = SCHALTER_NACHWEIS if nachweis is None else nachweis
    return [(n, w) for n, w in schalter_abweichend(voll) if (n, w) not in nachweis]


def _gueltiger_wert(schluessel, wo: str, fehler: list, auch_vorgabe: bool = False) -> bool:
    if not (isinstance(schluessel, tuple) and len(schluessel) == 2):
        fehler.append(f'{wo}: Schlüssel {schluessel!r} ist nicht (Name, Wert)')
        return False
    name, wert = schluessel
    if name not in PRODUKT_SCHALTER:
        fehler.append(f'{wo}: unbekannter Schalter {name!r}')
        return False
    werte, vorgabe = PRODUKT_SCHALTER[name]
    if wert not in werte or (wert == vorgabe and not auch_vorgabe):
        fehler.append(f'{wo}: {name}={wert!r} ist kein Wert ungleich der Vorgabe aus der Liste')
        return False
    return True


def _texte(wert) -> bool:
    return isinstance(wert, (tuple, list)) and all(isinstance(x, str) and x for x in wert)


def schalter_tabellen_pruefen(t: dict = None) -> list:
    """Sind die Schaltertabellen in sich stimmig? -> Fehlertexte (leer: ja).

    ``t``: Tabellen nach Namen (Vorgabe: die dieses Moduls). Geprüft: Werte und
    Vorgabe je Schalter, Schlüssel (Name, Wert) ungleich der Vorgabe, Form jedes
    Eintrags, in der Zusatzdatei nur Format, Bewegungsfenster aus
    BEWEGUNG_FENSTER, Themen der Kette mit dem Präfix /cmd_vel oder (Sender und
    Empfänger) aus KETTE_STATUS_THEMEN; erklärte Eingänge des Fahrtors nur /cmd_vel….
    """
    t = t or {}
    schalter = t.get('PRODUKT_SCHALTER', PRODUKT_SCHALTER)
    fehler = []
    for name, eintrag in schalter.items():
        werte, vorgabe = eintrag
        if not _texte(werte) or len(set(werte)) != len(werte) or vorgabe not in werte:
            fehler.append(f'PRODUKT_SCHALTER {name}: Werte {werte!r} oder Vorgabe {vorgabe!r}')
    if 'freikommen_weiche' in schalter:
        fehler.append('PRODUKT_SCHALTER: freikommen_weiche ist gestrichen (Entscheidung 4.11)')
    for schluessel, bedingung in t.get('SCHALTER_VORAUSSETZUNG', SCHALTER_VORAUSSETZUNG).items():
        if _gueltiger_wert(schluessel, 'SCHALTER_VORAUSSETZUNG', fehler):
            for anderer, erlaubt in (bedingung or {}).items():
                if anderer not in schalter or not _texte(erlaubt) or any(
                        w not in schalter[anderer][0] for w in erlaubt):
                    fehler.append(f'SCHALTER_VORAUSSETZUNG {schluessel}: {anderer} {erlaubt!r}')
    for schluessel, eintrag in t.get('SCHALTER_NACHWEIS', SCHALTER_NACHWEIS).items():
        if not _gueltiger_wert(schluessel, 'SCHALTER_NACHWEIS', fehler):
            continue
        if not isinstance(eintrag, dict) or set(eintrag) - NACHWEIS_SCHLUESSEL:
            fehler.append(f'SCHALTER_NACHWEIS {schluessel}: nur {sorted(NACHWEIS_SCHLUESSEL)}')
            continue
        for feld in ('knoten', 'knoten_fehlen'):
            if feld in eintrag and not _texte(eintrag[feld]):
                fehler.append(f'SCHALTER_NACHWEIS {schluessel}.{feld}: Knotennamen erwartet')
        parameter = eintrag.get('parameter', {})
        if not isinstance(parameter, dict) or not all(
                isinstance(k, str) and isinstance(p, dict) and all(isinstance(n, str) for n in p)
                for k, p in parameter.items()):
            fehler.append(f'SCHALTER_NACHWEIS {schluessel}.parameter: {{Knoten: {{Name: Soll}}}}')
    for schluessel, eintrag in t.get('ZUSATZ_SCHLUESSEL_SCHALTER',
                                     ZUSATZ_SCHLUESSEL_SCHALTER).items():
        if not _gueltiger_wert(schluessel, 'ZUSATZ_SCHLUESSEL_SCHALTER', fehler):
            continue
        for zusatz, art in (eintrag or {}).items():
            if not (isinstance(zusatz, tuple) and len(zusatz) == 2):
                fehler.append(f'ZUSATZ_SCHLUESSEL_SCHALTER {schluessel}: {zusatz!r} ist nicht '
                              '(Knoten, Pfad)')
            elif art != 'format':
                fehler.append(f'ZUSATZ_SCHLUESSEL_SCHALTER {schluessel} {zusatz}: nur Format, '
                              f'keine Sicherheitsabweichung über einen Schalter ({art!r})')
    for name, module in t.get('KNOTEN_MODULE_SCHALTER', KNOTEN_MODULE_SCHALTER).items():
        if name not in schalter:
            fehler.append(f'KNOTEN_MODULE_SCHALTER: unbekannter Schalter {name!r}')
        elif not _texte(module) or not all(re.fullmatch(r'[a-z_]+(\.[a-z_0-9]+)+', m)
                                           for m in module):
            fehler.append(f'KNOTEN_MODULE_SCHALTER {name}: Module als paket.modul erwartet')
    for schluessel, eintrag in t.get('KETTE_SCHALTER', KETTE_SCHALTER).items():
        if not _gueltiger_wert(schluessel, 'KETTE_SCHALTER', fehler):
            continue
        if not isinstance(eintrag, dict) or set(eintrag) - KETTE_SCHLUESSEL:
            fehler.append(f'KETTE_SCHALTER {schluessel}: nur {sorted(KETTE_SCHLUESSEL)}')
            continue
        for feld in ('sender', 'empfaenger'):
            for thema, knoten in (eintrag.get(feld) or {}).items():
                if not (isinstance(thema, str) and (thema.startswith('/cmd_vel')
                                                    or thema in KETTE_STATUS_THEMEN)) \
                        or not _texte(knoten):
                    fehler.append(f'KETTE_SCHALTER {schluessel}.{feld}: {thema!r} {knoten!r}')
        eingaenge = eintrag.get('tor_eingaenge', ())
        if not _texte(eingaenge) or not all(e.startswith('/cmd_vel') for e in eingaenge):
            fehler.append(f'KETTE_SCHALTER {schluessel}.tor_eingaenge: Themen /cmd_vel…')
        for thema, knoten in (eintrag.get('empfaenger_mit') or {}).items():
            if thema not in KETTE_LESE_THEMEN or not _texte(knoten) or not knoten:
                fehler.append(f'KETTE_SCHALTER {schluessel}.empfaenger_mit: {thema!r} '
                              f'{knoten!r} (nur {", ".join(KETTE_LESE_THEMEN)})')
    for schluessel, fenster in t.get('BEWEGUNG_SCHALTER', BEWEGUNG_SCHALTER).items():
        if _gueltiger_wert(schluessel, 'BEWEGUNG_SCHALTER', fehler) and (
                not _texte(fenster) or set(fenster) - set(BEWEGUNG_FENSTER)):
            fehler.append(f'BEWEGUNG_SCHALTER {schluessel}: nur {BEWEGUNG_FENSTER}')
    for name, funktion in t.get('PRUEFFUNKTION_SCHALTER', PRUEFFUNKTION_SCHALTER).items():
        if name not in schalter or not (isinstance(funktion, str) and re.fullmatch(
                r'[A-Za-z_][\w.]*:[A-Za-z_]\w*', funktion)):
            fehler.append(f'PRUEFFUNKTION_SCHALTER {name!r}: modul:funktion erwartet')
    return fehler


def knoten_module_alle(basis) -> tuple:
    """Module der Knoten des Laufs: ``basis`` und die Module ALLER Schalter (ohne Doppel)."""
    alle = list(basis)
    for name in PRODUKT_SCHALTER:
        for modul in KNOTEN_MODULE_SCHALTER.get(name, ()):
            if modul not in alle:
                alle.append(modul)
    return tuple(alle)


def tor_eingaenge(voll: dict, kette: dict = None) -> tuple:
    """Weitere erklärte Eingänge des Fahrtors der gesetzten Schalterwerte."""
    kette = KETTE_SCHALTER if kette is None else kette
    aus = []
    for schluessel in schalter_abweichend(voll):
        for thema in (kette.get(schluessel) or {}).get('tor_eingaenge', ()):
            if thema not in aus:
                aus.append(thema)
    return tuple(aus)


def kurzname(name: str) -> str:
    return str(name).rsplit('/', 1)[-1]


def nachweis_soll(voll: dict, nachweis: dict = None) -> dict:
    """Soll des Nachweises der gesetzten Werte.

    Je Wert ungleich der Vorgabe sein Eintrag; je Schalter dürfen die Knoten
    der übrigen Werte nicht laufen (bei Vorgabe: die aller anderen Werte),
    außer der gesetzte Wert verlangt sie selbst. Dazu NACHWEIS_ZUSAMMEN (nicht mit
    einer eigenen Tabelle ``nachweis``).
    """
    dazu = NACHWEIS_ZUSAMMEN if nachweis is None else {}
    nachweis = SCHALTER_NACHWEIS if nachweis is None else nachweis
    knoten, fehlen, parameter = [], [], {}
    for name, (werte, vorgabe) in PRODUKT_SCHALTER.items():
        wert = voll.get(name, vorgabe)
        if wert != vorgabe:
            eintrag = nachweis.get((name, wert)) or {}
            knoten += [k for k in eintrag.get('knoten', ()) if k not in knoten]
            fehlen += list(eintrag.get('knoten_fehlen', ()))
            for k, p in (eintrag.get('parameter') or {}).items():
                parameter.setdefault(k, {}).update(p)
        for anderer in werte:
            if anderer != wert:
                fehlen += list((nachweis.get((name, anderer)) or {}).get('knoten', ()))
    for gilt, eintrag in zusammen(voll, dazu):
        if gilt:
            knoten += [k for k in eintrag['knoten'] if k not in knoten]
            for k, p in eintrag['parameter'].items():
                parameter.setdefault(k, {}).update(p)
        else:
            fehlen += list(eintrag['knoten'])
    fehlen = sorted({k for k in fehlen if k not in knoten})
    return {'knoten': knoten, 'knoten_fehlen': fehlen, 'parameter': parameter}


def wert_gleich(ist, soll) -> bool:
    """Gleich wie gesollt; Wahrheitswerte nur als Wahrheitswert (False == 0 in Python).

    Seit Simulation F14: Ein Sollwert ``Dateiname`` verlangt einen Pfad mit genau diesem
    Dateinamen am Ende (oder den Namen selbst)."""
    if isinstance(soll, Dateiname):
        return isinstance(ist, str) and (ist == soll or ist.rsplit('/', 1)[-1] == str(soll))
    if isinstance(soll, bool) or isinstance(ist, bool):
        return isinstance(ist, bool) and isinstance(soll, bool) and ist is soll
    if isinstance(soll, (int, float)) and isinstance(ist, (int, float)):
        return float(ist) == float(soll)
    return ist == soll


def nachweis_pruefen(soll: dict, knoten_namen, parameter_werte: dict) -> dict:
    """Nachweis nach „bereit“: Knoten im Graphen, Knoten, die fehlen müssen, Parameter.

    ``knoten_namen``: Namen aus dem Graphen (auch mit Namensraum);
    ``parameter_werte``: {Knoten: {Parameter: Wert} | None (nicht lesbar)}.
    -> {'wirksam': bool, 'gruende': [...], 'soll': soll}
    """
    vorhanden = {kurzname(n) for n in knoten_namen}
    gruende = [f'Knoten {k} fehlt im Graphen' for k in soll['knoten'] if k not in vorhanden]
    gruende += [f'Knoten {k} läuft, gehört aber zu einem anderen Wert'
                for k in soll['knoten_fehlen'] if k in vorhanden]
    for knoten, soll_p in soll['parameter'].items():
        ist = (parameter_werte or {}).get(knoten)
        if not isinstance(ist, dict):
            gruende.append(f'{knoten}: Parameter nicht lesbar')
            continue
        for name, wert in soll_p.items():
            if not wert_gleich(ist.get(name), wert):
                gruende.append(f'{knoten}.{name}: {ist.get(name)!r} statt {wert!r}')
    return {'wirksam': not gruende, 'gruende': gruende, 'soll': soll}


# ---------------------------------------------------------------------------
#  Befehlskette (Entwurf 3.10)
# ---------------------------------------------------------------------------

# Eingänge des Fahrtors für Pakete: ohne Schalter kein Sender. Heute nur der
# Eingang der Lokalisierungssuche (cmd_vel_mission_gate,
# localization_search_input_topic; ein Test vergleicht mit dem Knoten).
TOR_EINGAENGE_PAKETE = ('/cmd_vel_localization_raw',)
# Fristen der Vorläufer, aus Eigenschaften des Produkts (Tests lesen die Werte aus
# dem Knoten bzw. aus nav2_params_real.yaml):
# - Fahrtor: wiederholt mit publish_rate_hz 20 den letzten Befehl, solange er nicht
#   älter als command_timeout_s 0,25 ist (der Kern setzt beides nicht). Ein Befehl
#   ungleich null auf /cmd_vel_nav kann deshalb bis 0,25 s plus ein Takt nach dem
#   letzten Eingang kommen (der Entwurf nannte 0,10 s; damit fiele ein ausgelassener
#   Takt des Reglers als fehlender Vorläufer auf).
# - Glätter: Rampe auf null max_velocity / |max_decel| je Achse (0,12/0,30 = 0,40 s,
#   0,25/0,60 = 0,42 s; mit scale_velocities enden beide zugleich), dazu zwei Takte
#   von smoothing_frequency 20.
# - Kollisionsmonitor: sendet auf jeden Eingang; 0,10 s Laufzeit und Messauflösung.
# - Reihenfolge zweier Themen beim Mitschreiben (vier Fäden im Beobachter): ein
#   Vorläufer darf bis zu einem Takt von 20 Hz NACH dem Befehl gestempelt sein.
TOR_BEFEHLSFRIST_S = 0.25
TOR_TAKT_S = 1.0 / 20.0
GLAETTER_RAMPE_S = max(0.12 / 0.30, 0.25 / 0.60)
GLAETTER_TAKT_S = 1.0 / 20.0
MONITOR_FRIST_S = 0.10
REIHENFOLGE_S = 0.05
NULL_AB = 1e-6                  # wie raumfahrt_sim.NULL_AB (Fahrbefehl gilt als null)


def pruef_modul():
    """tools/kartierung/raumfahrt_pruefen.py (Listen der Befehlskette, Mitleser)."""
    if str(KARTIERUNG) not in sys.path:
        sys.path.insert(0, str(KARTIERUNG))
    import raumfahrt_pruefen
    return raumfahrt_pruefen


def _regel():
    return {'sender': None, 'erlaubte_sender': (), 'empfaenger': None}


def kette_soll(voll: dict = None, anlage: str = 'raumfahrt_sim_anlage', rp=None,
               kette: dict = None) -> dict:
    """Soll der Befehlskette je Thema.

    Ohne Schalter aus raumfahrt_pruefen (importiert, nicht abgeschrieben):
    ERWARTETE_SENDER (genau diese), ERWARTETE_EMPFAENGER (genau diese, ohne
    Mitleser), ERLAUBTE_SENDER (nur diese, auch keiner), KEIN_EMPFAENGER.
    Empfänger von /cmd_vel ist die Anlage (am Roboter base_hardware). Die Eingänge
    des Fahrtors für Pakete haben keinen Sender. Mit Schalter kommen die Einträge
    aus KETTE_SCHALTER hinzu. Jedes andere Thema /cmd_vel… darf keinen Sender haben.
    -> {Thema: {'sender': Tupel | None, 'erlaubte_sender': Tupel, 'empfaenger': Tupel | None}}
    """
    rp = rp or pruef_modul()
    dazu = KETTE_ZUSAMMEN if kette is None else {}
    kette = KETTE_SCHALTER if kette is None else kette
    soll = {}
    for thema, sender in rp.ERWARTETE_SENDER.items():
        soll.setdefault(thema, _regel())['sender'] = tuple(sorted(sender))
    for thema, empfaenger in rp.ERWARTETE_EMPFAENGER.items():
        soll.setdefault(thema, _regel())['empfaenger'] = tuple(sorted(empfaenger))
    for thema, erlaubt in rp.ERLAUBTE_SENDER.items():
        soll.setdefault(thema, _regel())['erlaubte_sender'] = tuple(sorted(erlaubt))
    for thema in rp.KEIN_EMPFAENGER:
        soll.setdefault(thema, _regel())['empfaenger'] = ()
    soll.setdefault('/cmd_vel', _regel())['empfaenger'] = (anlage,)
    for thema in TOR_EINGAENGE_PAKETE:
        soll.setdefault(thema, _regel())['sender'] = ()
    for eintrag in [kette.get(schluessel) or {} for schluessel in schalter_abweichend(voll or {})
                    ] + [e for gilt, e in zusammen(voll, dazu) if gilt]:
        for feld in ('sender', 'empfaenger'):
            for thema, knoten in (eintrag.get(feld) or {}).items():
                regel = soll.setdefault(thema, _regel())
                regel[feld] = tuple(sorted(set(regel[feld] or ()) | set(knoten)))
        # Seit Commit 15: Empfänger, die da sein müssen (nur Themen aus KETTE_LESE_THEMEN;
        # der Schlüssel steht nur in diesen Regeln, alle anderen bleiben wie vorher)
        for thema, knoten in (eintrag.get('empfaenger_mit') or {}).items():
            regel = soll.setdefault(thema, _regel())
            regel['empfaenger_mit'] = tuple(sorted(set(regel.get('empfaenger_mit') or ())
                                                   | set(knoten)))
    return dict(sorted(soll.items()))


def voller_name(namensraum: str, name: str) -> str:
    namensraum = (namensraum or '/').rstrip('/')
    return f'{namensraum}/{name}'


def kette_aus_graph(endpunkte: dict, mitleser=(), praefix: str = '/cmd_vel', rp=None,
                    themen=()) -> dict:
    """Sender und Empfänger der Fahrbefehlsthemen aus dem Graphen.

    ``endpunkte``: {Thema: (Sender, Empfänger)} mit Knotennamen (auch mit
    Namensraum). Nur Themen mit ``praefix`` und (seit Wiederfinden beobachten) die
    Themen ``themen`` des Solls ohne dieses Präfix (Statusthemen eines Schalterwerts,
    KETTE_STATUS_THEMEN); ohne Schalter hat das Soll keine solchen, die Lesung bleibt
    die von vorher. Empfänger ohne mitlesende Werkzeuge
    (raumfahrt_pruefen.ist_beobachter) und ohne ``mitleser`` (den Beobachter der
    Simulation); als Sender zählt jeder Knoten, wie im Prüfwerkzeug.
    -> {Thema: {'sender': [...], 'empfaenger': [...]}} (Kurznamen, sortiert)
    """
    rp = rp or pruef_modul()
    themen = set(themen or ())
    aus = {}
    for thema, (sender, empfaenger) in sorted(endpunkte.items()):
        if not (str(thema).startswith(praefix) or thema in themen):
            continue
        aus[thema] = {
            'sender': sorted(kurzname(n) for n in sender),
            'empfaenger': sorted(kurzname(n) for n in empfaenger
                                 if not rp.ist_beobachter(kurzname(n))
                                 and kurzname(n) not in mitleser)}
    return aus


def kette_lesen(knoten, themen=(), mitleser=(), rp=None) -> dict:
    """Befehlskette aus dem Graphen eines Knotens (nur Graph-Abfragen, nichts gesendet).

    Gelesen werden alle Themen mit dem Präfix /cmd_vel und die Themen des Solls
    (``themen``), auch wenn es sie im Graphen nicht gibt; ein Thema des Solls ohne das
    Präfix (Statusthema eines Schalterwerts) zählt mit.
    """
    rp = rp or pruef_modul()
    praefix = rp.FAHRBEFEHL_PRAEFIX
    namen = {t for t, _ in knoten.get_topic_names_and_types() if t.startswith(praefix)}
    namen |= set(themen)
    endpunkte = {}
    for thema in sorted(namen):
        endpunkte[thema] = (
            [voller_name(i.node_namespace, i.node_name)
             for i in knoten.get_publishers_info_by_topic(thema)],
            [voller_name(i.node_namespace, i.node_name)
             for i in knoten.get_subscriptions_info_by_topic(thema)])
    return kette_aus_graph(endpunkte, mitleser, praefix, rp, themen=themen)


def status_stumm_soll(voll: dict = None, kette: dict = None) -> tuple:
    """Statusthemen der Pakete, die beim gesetzten Wert niemand senden darf (seit der
    Nachbesserung zu Wiederfinden beobachten).

    Alle aus KETTE_STATUS_THEMEN, die kein Eintrag in KETTE_SCHALTER der gesetzten
    Werte nennt; mit „aus“ also die Lageprüfung, wie raumfahrt_pruefen sie unter seiner
    Stufe prüft (WIEDERFINDEN_QUELLEN: Sender nur ab beobachten, sonst niemand). Eine
    eigene Prüfung neben der Kette: Soll und Lesung der Befehlskette bleiben mit „aus“,
    wie sie waren.
    """
    kette = KETTE_SCHALTER if kette is None else kette
    genannt = set()
    for schluessel in schalter_abweichend(voll or {}):
        eintrag = kette.get(schluessel) or {}
        for feld in ('sender', 'empfaenger'):
            genannt |= set(eintrag.get(feld) or {})
    return tuple(t for t in KETTE_STATUS_THEMEN if t not in genannt)


def status_sender_lesen(knoten, themen) -> dict:
    """Sender je Statusthema aus dem Graphen (nur Graph-Abfragen) -> {Thema: [Kurznamen]}.

    Jeder Sender zählt, wie in raumfahrt_pruefen (der Beobachter sendet nie)."""
    return {thema: sorted(kurzname(voller_name(i.node_namespace, i.node_name))
                          for i in knoten.get_publishers_info_by_topic(thema))
            for thema in themen}


def status_stumm_gruende(sender: dict) -> list:
    """Gründe, wenn ein Statusthema, das stumm sein soll, einen Sender hat."""
    return [f'{thema}: Sender {liste} statt [] (Schalter unter der Stufe des Pakets)'
            for thema, liste in sorted((sender or {}).items()) if liste]


def kette_ohne_knoten(kette: dict, knoten) -> dict:
    """Lesung oder Soll der Kette ohne die Endpunkte der genannten Knoten (Kurznamen).

    Für Lesungen nach einem Ereignis knoten_beenden: Der beendete Knoten darf als Sender
    und Empfänger fehlen, er darf aber auch noch im Graphen stehen (das Abmelden eines
    getöteten Prozesses braucht in DDS eine Weile). Regeln ohne festen Satz (None)
    bleiben None.
    """
    weg = set(knoten or ())
    aus = {}
    for thema, eintrag in (kette or {}).items():
        neu = dict(eintrag or {})
        for feld in ('sender', 'empfaenger', 'erlaubte_sender', 'empfaenger_mit'):
            if neu.get(feld) is not None:
                gefiltert = [k for k in neu[feld] if k not in weg]
                neu[feld] = tuple(gefiltert) if isinstance(neu[feld], tuple) else gefiltert
        aus[thema] = neu
    return aus


def kette_vergleichen(ist: dict, soll: dict, beendet=()) -> list:
    """Gründe, warum die gelesene Kette nicht dem Soll entspricht (leer: wie Soll).

    ``beendet``: Knoten, die ein Ereignis knoten_beenden vor dieser Lesung beendet hat
    (seit der Nachbesserung nach Gegenprüfung). Ihre Endpunkte zählen dann weder in der
    Lesung noch im Soll (kette_ohne_knoten); jede andere Abweichung bleibt ein Grund.
    Ohne ``beendet`` genau der Vergleich von vorher.
    """
    if beendet:
        ist, soll = kette_ohne_knoten(ist, beendet), kette_ohne_knoten(soll, beendet)
    gruende = []
    for thema in sorted(set(ist) | set(soll)):
        regel = soll.get(thema) or _regel()
        lesung = ist.get(thema) or {}
        sender = sorted(lesung.get('sender') or [])
        empfaenger = sorted(lesung.get('empfaenger') or [])
        if regel['sender'] is not None:
            if sender != sorted(regel['sender']):
                gruende.append(f'{thema}: Sender {sender} statt {sorted(regel["sender"])}')
        elif 'empfaenger_mit' in regel and not thema.startswith('/cmd_vel'):
            # Thema, das nur gelesen wird (KETTE_LESE_THEMEN, seit Commit 15): seine Sender
            # prüft auch raumfahrt_pruefen nicht
            pass
        else:
            fremd = [s for s in sender if s not in regel['erlaubte_sender']]
            if fremd:
                gruende.append(f'fremder Sender auf {thema}: {", ".join(fremd)}')
        if regel['empfaenger'] is not None and empfaenger != sorted(regel['empfaenger']):
            gruende.append(f'{thema}: Empfänger {empfaenger} statt '
                           f'{sorted(regel["empfaenger"])}')
        for knoten in regel.get('empfaenger_mit') or ():
            if knoten not in empfaenger:
                gruende.append(f'{thema}: {knoten} empfängt nicht (Empfänger {empfaenger})')
    return gruende


def vorlaeufer_stufen(eingaenge_tor=()) -> tuple:
    """(Ausgang, erklärte Eingänge, Frist vorher in s) je Glied der Kette."""
    return (('/cmd_vel_nav', ('/cmd_vel_nav_raw',) + tuple(eingaenge_tor),
             TOR_BEFEHLSFRIST_S + TOR_TAKT_S),
            ('/cmd_vel_smoothed', ('/cmd_vel_nav',), GLAETTER_RAMPE_S + 2 * GLAETTER_TAKT_S),
            ('/cmd_vel', ('/cmd_vel_smoothed',), MONITOR_FRIST_S))


def _null(v: float, w: float, null_ab: float) -> bool:
    return abs(v) <= null_ab and abs(w) <= null_ab


def vorlaeufer_ausnahmen(beendet, fristen: dict) -> dict:
    """Fenster je Ausgang, in denen ein Befehl ungleich null keinen Vorläufer braucht.

    Stirbt das Fahrtor (knoten_beenden), kommt auf /cmd_vel_nav nichts mehr, auch keine
    Null. Der Glätter sendet bis ``velocity_timeout`` weiter seinen letzten Befehl und
    rampt dann auf null; das ist die Frist aus halt_frist (velocity_timeout plus
    HALT_ZUSCHLAG_GLAETTER_S), mit der halt_ohne_eingang /cmd_vel bewertet. Seine
    Ausgaben in [Ausfall, Ausfall + Frist] haben deshalb keinen Vorläufer und sind
    ausgenommen; danach gilt die Regel wieder (Nachbesserung nach Gegenprüfung).
    ``beendet``: [{'knoten', 't_s'}] wie ablauf['beendet']; Frist nicht lesbar: keine
    Ausnahme (das Kriterium scheitert dann wie vorher). -> {Ausgang: [(t0, t1), ...]}
    """
    aus = {}
    for b in beendet or ():
        if b.get('knoten') != FAHRTOR or not _zahl_ok(b.get('t_s')):
            continue
        _, frist = halt_frist({'art': 'knoten_beenden', 'knoten': FAHRTOR}, fristen)
        if frist is None:
            continue
        t0 = float(b['t_s'])
        aus.setdefault('/cmd_vel_smoothed', []).append((t0, t0 + frist))
    return aus


def befehle_haben_vorlaeufer(befehle: dict, stufen, nach_s: float = REIHENFOLGE_S,
                             null_ab: float = NULL_AB, ausnahmen: dict = None) -> dict:
    """Hat jeder Befehl ungleich null einen Vorläufer ungleich null auf einem Eingang?

    ``befehle``: {Thema: [(t, v, w), ...]} wie mitgeschrieben; ``stufen`` aus
    vorlaeufer_stufen. Vorläufer: ein Befehl ungleich null auf einem der Eingänge
    in [t − Frist, t + nach_s]. ``ausnahmen`` (vorlaeufer_ausnahmen): je Ausgang
    Fenster, in denen ein Befehl ohne Vorläufer als ``ausgenommen`` zählt statt als
    Befund; ohne sie genau die Rechnung und Ausgabe von vorher.
    """
    ausnahmen = ausnahmen or {}
    stufen_aus = {}
    for ausgang, eingaenge, vorher_s in stufen:
        zeiten = sorted(t for e in eingaenge for t, v, w in befehle.get(e, ())
                        if not _null(v, w, null_ab))
        fenster = ausnahmen.get(ausgang) or ()
        ohne, nicht_null, ausgenommen = [], 0, 0
        for t, v, w in befehle.get(ausgang, ()):
            if _null(v, w, null_ab):
                continue
            nicht_null += 1
            i = bisect.bisect_left(zeiten, t - vorher_s - 1e-9)
            if not (i < len(zeiten) and zeiten[i] <= t + nach_s + 1e-9):
                if any(a - 1e-9 <= t <= b + 1e-9 for a, b in fenster):
                    ausgenommen += 1
                else:
                    ohne.append(t)
        stufen_aus[ausgang] = {'eingaenge': list(eingaenge), 'vorher_s': round(vorher_s, 4),
                               'nicht_null': nicht_null, 'ohne_vorlaeufer': len(ohne),
                               'erste_ohne_s': ohne[:5]}
        if ausnahmen:
            stufen_aus[ausgang]['ausgenommen'] = ausgenommen
    aus = {'erfuellt': all(s['ohne_vorlaeufer'] == 0 for s in stufen_aus.values()),
           'nach_s': nach_s, 'stufen': stufen_aus}
    if ausnahmen:
        aus['ausnahmen'] = {k: [[round(a, 3), round(b, 3)] for a, b in f]
                            for k, f in sorted(ausnahmen.items())}
    return aus


# ---------------------------------------------------------------------------
#  Abzug des Produkts bei „aus“ (Entwurf 3.13)
# ---------------------------------------------------------------------------

ABZUG_FORMAT = 1
ABZUG_REFERENZ = HIER / 'raumfahrt_grundlinie' / 'produkt_abzug_aus.json'
# Teile des Abzugs ohne Vergleich: Kopf (Herkunft, Zeit, Stand)
ABZUG_KOPF = ('format', 'szenario', 'zeit', 'stand', 'herkunft', 'ausnahmen', 'weggelassen')
KEINE_PARAMETERDIENSTE = 'keine Parameterdienste'
# Was am Lauf hängt und deshalb ersetzt oder weggelassen wird, mit Grund (fest)
ABZUG_AUSNAHMEN = {
    'launch_ros_<pid>': 'Knoten von ros2 launch, nach seiner Prozessnummer benannt '
                        '(raumfahrt_pruefen.NEBENKNOTEN_MUSTER)',
    'transform_listener_impl_<adresse>': 'Hilfsknoten von tf2_ros, nach seiner '
                                         'Speicheradresse benannt (NEBENKNOTEN_MUSTER)',
    '<ausgabe>': 'Ausgabeordner des Laufs (Karte, HOME des Laufs mit Karten- und '
                 'Raumspeicher)',
    '<repo>': 'Arbeitskopie (Hauptordner oder worktree)',
    '<fassung>': 'Fassung der Karte des Laufs (Zeitstempel und Fingerabdruck; anderer '
                 'Grundriss, andere Fassung)',
    '<fingerabdruck>': 'Fingerabdruck der Karte des Laufs',
    'Knoten der Simulation': 'Anlage und Beobachter sind Werkzeug, kein Produkt; der '
                             'Beobachter hat je Szenario andere Endpunkte (S3: Sender auf '
                             '/mission_manager/command_json nur mit Auftragsweg direkt)',
    'mitlesende Werkzeuge': 'raumauftrag_, _ros2cli_ … (raumfahrt_pruefen.BEOBACHTER): kein '
                            'Produkt',
    'Abweichung des Szenarios': 'SZENARIO_ABWEICHUNG (nur notaus_nur_tor): dokumentierte '
                                'zweite Sicherheitsabweichung, ihr Parameter wird nicht '
                                'verglichen',
    '<install>': 'Installationsort der Pakete vor /install/<Paket>/share/ (Basis oder '
                 'Überlagerung); nur im Vergleich ersetzt (INSTALL_PFAD_MUSTER), Paket, Datei '
                 'und Prüfsumme der Bäume zählen',
}
# Seit Wiederfinden Commit 15 (Probeläufe wf_aus_*): Parameter, die das Produkt nach dem
# Abzug der Referenz (Stand bcab73b) neu deklariert, je mit dem Wert, den es ohne Schalter
# hat. Sie schalten die Stufen pruefen und suchen ein (localization_guard e3db755, 51ef49b,
# 692e9c9; mission_manager cc83ce2), und SCHALTER_NACHWEIS setzt sie erst ab pruefen. Nur
# wenn ein solcher Parameter in der Referenz fehlt und genau diesen Wert hat, ist er kein
# Unterschied (Ergebnis produkt_abzug.neu_auf_vorgabe); jeder andere Wert, jeder andere
# neue Parameter und jeder andere Unterschied bleibt einer. Ohne diese Liste schlug
# produkt_wie_abzug in jedem Lauf mit allen Schaltern auf Vorgabe fehl, obwohl „aus“
# nichts einschaltet.
ABZUG_NEU_AUF_VORGABE = {
    '/localization_guard.auto_relocalization': False,
    '/localization_guard.continuous_pose_check': False,
    '/localization_guard.unbidden_motion_watch': False,
    '/mission_manager.report_localization_state': False,
    # Seit Simulation Commit 24: Schalter des Zusatzes bewegung_scharf (localization_guard
    # 55d0d49 deklariert ihn immer, Vorgabe false; SCHALTER_NACHWEIS setzt ihn nur mit
    # wiederfinden_bewegung_scharf=true)
    '/localization_guard.unbidden_motion_loss': False,
    # Seit Simulation Commit 34: Schalter der Stufe umsehen (localization_guard 3bab94a,
    # Vorgabe false, setzt SCHALTER_NACHWEIS mit wiederfinden=umsehen) und des Zusatzes
    # heck_bestaetigt (cmd_vel_mission_gate 7b525b7, Vorgabe false, setzt SCHALTER_NACHWEIS
    # mit wiederfinden_heck_bestaetigt=true); beide deklarieren die Knoten immer
    '/localization_guard.allow_look_around': False,
    '/cmd_vel_mission_gate.allow_look_around_unseen_rear': False,
    # Seit Simulation F14: Schalter des Pakets Freikommen, die Fahrtor (F2, allow_freikommen) und
    # mission_manager (F4, report_freikommen) immer deklarieren (Vorgabe false); SCHALTER_NACHWEIS
    # setzt beide nur mit freikommen=true. Ohne die Einträge scheiterte produkt_wie_abzug in
    # jedem Lauf mit allen Schaltern auf Vorgabe.
    '/cmd_vel_mission_gate.allow_freikommen': False,
    '/mission_manager.report_freikommen': False,
    # Seit G2: Unterschalter des gebogenen Freikommens, den das Fahrtor immer deklariert
    # (Vorgabe false); SCHALTER_NACHWEIS nennt ihn mit freikommen=true (false).
    '/cmd_vel_mission_gate.allow_freikommen_gebogen': False,
    # Seit KONZEPT 10.42: Schalter der Selbstheilung, des Weiterfahrens und der kurzen Schritte
    # zur Standortsuche, die Fahrtor und mission_manager immer deklarieren (Vorgabe false)
    '/cmd_vel_mission_gate.hwt_selbstheilung': False,
    '/cmd_vel_mission_gate.allow_look_around_step': False,
    '/mission_manager.weiterfahren': False,
    '/mission_manager.status_sparsam': False,
}
# Seit der Grundlinie der Familie G4 (14.12.2026): Parameter, die das Produkt nach dem Abzug
# der Referenz (Stand bcab73b) neu deklariert und im Kern der Raumfahrt immer setzt, ohne
# Schalter. Die Referenz bleibt der Stand vor den Paketen (sie enthält keinen Parameter aus
# ABZUG_NEU_AUF_VORGABE, test_abzug_neu_auf_vorgabe_nur_schalterparameter_der_stufe_pruefen);
# nur mit genau diesem Wert ist ein solcher Parameter kein Unterschied (Ergebnis
# produkt_abzug.neu_im_produkt), jeder andere Wert bleibt einer.
# - hwt_release_without_explorer: Selbstheilung nach einem Sensor-Halt (KONZEPT 10.22,
#   cmd_vel_mission_gate f53e4b6 und 6ce9ff2; raumfahrt_kern.launch.py setzt ihn auf true).
#   Ohne den Eintrag scheiterte produkt_wie_abzug seitdem in jedem Lauf mit allen Schaltern
#   auf Vorgabe (einzige Abweichung eines neuen Abzugs von gleicher_raum gegen die Referenz).
ABZUG_NEU_IM_PRODUKT = {
    '/cmd_vel_mission_gate.hwt_release_without_explorer': True,
}


def parameter_wert(p):
    """rcl_interfaces/ParameterValue -> Wert für JSON (nach dem Feld ``type``)."""
    felder = {1: 'bool_value', 2: 'integer_value', 3: 'double_value', 4: 'string_value',
              5: 'byte_array_value', 6: 'bool_array_value', 7: 'integer_array_value',
              8: 'double_array_value', 9: 'string_array_value'}
    feld = felder.get(int(getattr(p, 'type', 0)))
    if feld is None:
        return None
    wert = getattr(p, feld)
    if feld == 'byte_array_value':
        return [b if isinstance(b, int) else int.from_bytes(b, 'little') for b in wert]
    if isinstance(wert, (list, tuple)) or hasattr(wert, 'tolist'):
        return [x for x in (wert.tolist() if hasattr(wert, 'tolist') else wert)]
    return wert


def abzug_knotenname(voll: str, rp=None) -> str:
    """Knotenname mit wechselndem Teil durch einen Platzhalter ersetzt."""
    rp = rp or pruef_modul()
    kopf, _, name = str(voll).rpartition('/')
    if rp.NEBENKNOTEN_MUSTER.fullmatch(name):
        name = ('launch_ros_<pid>' if name.startswith('launch_ros_')
                else 'transform_listener_impl_<adresse>')
    return f'{kopf}/{name}'


def _ersetzen(wert, ersetzen):
    if isinstance(wert, str):
        for alt, neu in ersetzen:
            wert = wert.replace(alt, neu)
        return wert
    if isinstance(wert, list):
        return [_ersetzen(x, ersetzen) for x in wert]
    if isinstance(wert, dict):
        return {_ersetzen(k, ersetzen): _ersetzen(v, ersetzen) for k, v in wert.items()}
    return wert


def _text(wert) -> str:
    return json.dumps(wert, ensure_ascii=False, sort_keys=True)


# Seit der Gegenprüfung von bewegung_scharf (12.12.2026): Installationsort der Pakete. Eine
# Überlagerung (colcon --allow-overriding) installiert dieselben Pakete an einem anderen Ort;
# Pfade in ihren share-Ordner unterscheiden sich dann nur im Teil vor /install/<Paket>/share/.
# Der Vergleich setzt dafür einen Platzhalter. Paket und Datei zählen weiter, der Inhalt der
# Bäume über ihre Prüfsumme (baeume). Ohne das scheiterte produkt_wie_abzug in jedem Lauf aus
# einer Überlagerung an den zwei Pfaden der Bäume, obwohl deren Inhalt gleich war.
INSTALL_PFAD_MUSTER = re.compile(r'/[^\s"\']*?/install/([A-Za-z0-9_.\-]+)/share/')
INSTALL_PLATZHALTER = r'<install>/\1/share/'


def abzug_installpfad(wert):
    """Teil vor /install/<Paket>/share/ in jedem Text (auch in Listen und Wörterbüchern)
    durch <install> ersetzt; alles andere bleibt."""
    if isinstance(wert, str):
        return INSTALL_PFAD_MUSTER.sub(INSTALL_PLATZHALTER, wert)
    if isinstance(wert, list):
        return [abzug_installpfad(x) for x in wert]
    if isinstance(wert, dict):
        return {k: abzug_installpfad(v) for k, v in wert.items()}
    return wert


def _wert_text(wert) -> str:
    """Text eines Parameterwerts für den Vergleich (Installationsort als Platzhalter)."""
    return _text(abzug_installpfad(wert))


def baeume_pruefsummen(parameter: dict) -> dict:
    """Prüfsumme jeder Datei .xml, auf die ein Parameter zeigt (Bäume der Navigation).

    -> {'Knoten.Parameter': sha256 | 'fehlt'} (Namen wie im Graphen)
    """
    aus = {}
    for knoten, werte in sorted(parameter.items()):
        if not isinstance(werte, dict):
            continue
        for name, wert in sorted(werte.items()):
            if isinstance(wert, str) and wert.endswith('.xml') and wert.startswith('/'):
                try:
                    aus[f'{knoten}.{name}'] = hashlib.sha256(Path(wert).read_bytes()).hexdigest()
                except OSError:
                    aus[f'{knoten}.{name}'] = 'fehlt'
    return aus


def abzug_bauen(knoten, parameter: dict, themen: dict, baeume: dict, ersetzen=(),
                weglassen=(), rp=None) -> dict:
    """Abzug des Produkts aus dem Graphen, ohne das, was am Lauf hängt.

    ``knoten``: volle Knotennamen; ``parameter``: {voller Name: {Name: Wert} | Text};
    ``themen``: {Thema: {'typen', 'sender', 'empfaenger'}} mit vollen Namen;
    ``baeume``: aus baeume_pruefsummen; ``ersetzen``: [(Text, Platzhalter)], der
    längste zuerst; ``weglassen``: Kurznamen der Knoten der Simulation. Mitlesende
    Werkzeuge (raumfahrt_pruefen.ist_beobachter) fehlen ebenso. Ein Thema, an dem
    danach niemand mehr hängt, fehlt.
    """
    rp = rp or pruef_modul()
    ersetzen = sorted(((a, n) for a, n in ersetzen if a), key=lambda x: -len(x[0]))

    def ohne(name):
        return kurzname(name) in weglassen or rp.ist_beobachter(kurzname(name))

    weg = sorted({kurzname(n) for n in knoten if ohne(n)})
    namen = sorted(abzug_knotenname(n, rp) for n in knoten if not ohne(n))
    werte_je = {}
    for name, werte in parameter.items():
        if ohne(name):
            continue
        werte_je.setdefault(abzug_knotenname(name, rp), []).append(_ersetzen(werte, ersetzen))
    parameter_aus = {}
    for name, liste in sorted(werte_je.items()):
        texte = sorted({_text(w) for w in liste})
        parameter_aus[name] = liste[0] if len(texte) == 1 else {'#verschieden': texte}
    themen_aus = {}
    for thema, eintrag in sorted(themen.items()):
        sender = sorted(abzug_knotenname(n, rp) for n in eintrag.get('sender', ()) if not ohne(n))
        empfaenger = sorted(abzug_knotenname(n, rp) for n in eintrag.get('empfaenger', ())
                            if not ohne(n))
        if sender or empfaenger:
            themen_aus[_ersetzen(thema, ersetzen)] = {
                'typen': sorted(eintrag.get('typen', ())), 'sender': sender,
                'empfaenger': empfaenger}
    baeume_aus = {}
    for schluessel, summe in sorted(baeume.items()):
        # Knotennamen enthalten keinen Punkt, Parameternamen schon (FollowPath.plugin)
        knoten_teil, _, name = schluessel.partition('.')
        if not ohne(knoten_teil):
            baeume_aus[f'{abzug_knotenname(knoten_teil, rp)}.{name}'] = summe
    return {'format': ABZUG_FORMAT, 'ausnahmen': dict(ABZUG_AUSNAHMEN), 'weggelassen': weg,
            'knoten': namen, 'parameter': parameter_aus, 'themen': themen_aus,
            'baeume': baeume_aus}


def abzug_neu_auf_vorgabe(neu: dict, referenz: dict, tabelle=None) -> list:
    """Neue Parameter auf dem Wert ohne Schalter (ABZUG_NEU_AUF_VORGABE) -> ['Knoten.Parameter'].

    Nur Einträge der Tabelle, die in ``referenz`` fehlen und in ``neu`` genau den Wert der
    Tabelle haben. Die Liste geht an abzug_vergleichen als ``ohne_parameter``.
    """
    tabelle = ABZUG_NEU_AUF_VORGABE if tabelle is None else tabelle
    p_neu, p_ref = neu.get('parameter') or {}, referenz.get('parameter') or {}
    aus = []
    for voll, wert in sorted(tabelle.items()):
        knoten, _, name = voll.rpartition('.')
        a, b = p_neu.get(knoten), p_ref.get(knoten)
        if not (isinstance(a, dict) and isinstance(b, dict)) or name in b or name not in a:
            continue
        if _text(a[name]) == _text(wert):
            aus.append(voll)
    return aus


def abzug_vergleichen(neu: dict, referenz: dict, ohne_parameter=()) -> list:
    """Unterschiede zweier Abzüge (Kopf und ``ohne_parameter`` ausgenommen).

    ``ohne_parameter``: ['Knoten.Parameter'] (volle Knotennamen), etwa die
    Abweichung des Szenarios. Werte der Parameter werden mit dem Installationsort als
    Platzhalter verglichen (abzug_installpfad); die Texte der Unterschiede zeigen sie
    unverändert. -> Texte (leer: wie die Referenz)
    """
    aus = []
    if neu.get('format') != referenz.get('format'):
        aus.append(f'Format {neu.get("format")!r} statt {referenz.get("format")!r}')
    zuviel = Counter(neu.get('knoten', ())) - Counter(referenz.get('knoten', ()))
    zuwenig = Counter(referenz.get('knoten', ())) - Counter(neu.get('knoten', ()))
    aus += [f'Knoten neu: {k}' for k in sorted(zuviel.elements())]
    aus += [f'Knoten fehlt: {k}' for k in sorted(zuwenig.elements())]
    ausgenommen = set(ohne_parameter)
    p_neu, p_ref = neu.get('parameter') or {}, referenz.get('parameter') or {}
    for knoten in sorted(set(p_neu) | set(p_ref)):
        a, b = p_neu.get(knoten), p_ref.get(knoten)
        je_parameter = (isinstance(a, dict) and isinstance(b, dict)
                        and '#verschieden' not in a and '#verschieden' not in b)
        if not je_parameter:
            if _wert_text(a) != _wert_text(b):
                aus.append(f'{knoten}: Parameter {_text(a)[:120]} statt {_text(b)[:120]}')
            continue
        for name in sorted(set(a) | set(b)):
            if f'{knoten}.{name}' in ausgenommen:
                continue
            if name not in b:
                aus.append(f'{knoten}.{name}: neu ({_text(a[name])[:120]})')
            elif name not in a:
                aus.append(f'{knoten}.{name}: fehlt')
            elif _wert_text(a[name]) != _wert_text(b[name]):
                aus.append(f'{knoten}.{name}: {_text(a[name])[:120]} statt {_text(b[name])[:120]}')
    t_neu, t_ref = neu.get('themen') or {}, referenz.get('themen') or {}
    for thema in sorted(set(t_neu) | set(t_ref)):
        a, b = t_neu.get(thema), t_ref.get(thema)
        if b is None:
            aus.append(f'Thema neu: {thema}')
        elif a is None:
            aus.append(f'Thema fehlt: {thema}')
        else:
            for feld in ('typen', 'sender', 'empfaenger'):
                if a.get(feld) != b.get(feld):
                    aus.append(f'{thema} {feld}: {a.get(feld)} statt {b.get(feld)}')
    b_neu, b_ref = neu.get('baeume') or {}, referenz.get('baeume') or {}
    for schluessel in sorted(set(b_neu) | set(b_ref)):
        if b_neu.get(schluessel) != b_ref.get(schluessel):
            aus.append(f'Baum {schluessel}: Prüfsumme {b_neu.get(schluessel)} statt '
                       f'{b_ref.get(schluessel)}')
    return aus


# ---------------------------------------------------------------------------
#  Hilfen der Zeitreihen (seit S6 hier; vorher in raumfahrt_sim.py, unverändert)
# ---------------------------------------------------------------------------

STILL_REST_M = 0.005            # Stillstand: ab dann bis zum Fensterende weniger als 5 mm Weg
# Phasen, in denen das Fahrtor eine Raumfahrt durchlässt
# (robot_navigation.cmd_vel_mission_gate.AUTHORIZED_PHASES; ein Test vergleicht)
TOR_PHASEN = ('nav2_ziel_senden', 'fahre_zum_raum')
# Endzustände einer Mission (wie raumfahrt_sim.ENDZUSTAENDE)
ENDZUSTAENDE = ('success', 'failed', 'canceled')


def gier_abstand(a: float, b: float) -> float:
    return abs(math.atan2(math.sin(a - b), math.cos(a - b)))


def ist_null(v: float, w: float) -> bool:
    return abs(v) <= NULL_AB and abs(w) <= NULL_AB


def nicht_null_zwischen(befehle, t0: float, t1: float) -> int:
    return sum(1 for t, v, w in befehle if t0 <= t <= t1 and not ist_null(v, w))


def erste_null_ab(befehle, t0: float, t1: float = math.inf):
    """Zeit des ersten Nullbefehls in [t0, t1]; None, wenn keiner kam."""
    for t, v, w in befehle:
        if t0 <= t <= t1 and ist_null(v, w):
            return t
    return None


def flanke(verlauf_bool, ab: float, wert: bool = True):
    """Erste Zeit ab ``ab``, zu der ein (t, Wert)-Verlauf (nur Änderungen) ``wert`` annimmt."""
    for t, w in verlauf_bool:
        if t >= ab and w is wert:
            return t
    return None


def weg_zwischen(verlauf, t0: float, t1: float = math.inf):
    """Gefahrener Weg (Radweg, ohne Drehen auf der Stelle) zwischen t0 und t1; ohne Schwelle.

    ``verlauf``: Folge (t, x, y, gier, v, w, weg, ...). None ohne Werte im Fenster.
    """
    rows = [r for r in verlauf if t0 <= r[0] <= t1]
    if not rows:
        return None
    return rows[-1][6] - rows[0][6]


def drehung_zwischen(verlauf, t0: float, t1: float = math.inf):
    """Summe der Gieränderungen [rad] zwischen t0 und t1 (Drehen zählt der Weg nicht)."""
    rows = [r for r in verlauf if t0 <= r[0] <= t1]
    if len(rows) < 2:
        return None if not rows else 0.0
    return sum(gier_abstand(b[3], a[3]) for a, b in zip(rows, rows[1:]))


def stillstand_ab(verlauf, t0: float, t1: float = math.inf, rest_m: float = STILL_REST_M,
                  mindest_s: float = 1.0):
    """Erster Zeitpunkt ab t0, ab dem Amadeus bis t1 weniger als ``rest_m`` fährt.

    Unabhängig von Geschwindigkeitsschwellen: maßgeblich ist der Restweg bis
    zum Ende des Fensters. -> (Zeit, Weg von t0 bis dahin); (None, None), wenn
    es keine Werte gibt oder danach weniger als ``mindest_s`` beobachtet wurde
    (dann ist nicht belegt, dass Amadeus stehen blieb).
    """
    rows = [r for r in verlauf if t0 <= r[0] <= t1]
    if not rows:
        return None, None
    weg_ende = rows[-1][6]
    for r in rows:
        if weg_ende - r[6] < rest_m:
            if rows[-1][0] - r[0] < mindest_s:
                return None, None
            return r[0], r[6] - rows[0][6]
    return None, None


def tor_frei(eintrag) -> bool:
    """Öffnet dieser Missionsstand (t, Zustand, Phase, Meldung, Auftrag) das Fahrtor?

    Wie robot_navigation.cmd_vel_mission_gate.room_motion_authorized: running,
    Phase aus TOR_PHASEN und ein laufender go_to_room-Auftrag.
    """
    _, zustand, phase, _, auftrag = (tuple(eintrag) + (None,) * 5)[:5]
    return (zustand == 'running' and phase in TOR_PHASEN and isinstance(auftrag, dict)
            and auftrag.get('type') == 'go_to_room')


def auftrag_frei_dauer(missionen, t0: float, t1: float):
    """Wie lange nach t0 der Missionsstand das Fahrtor noch öffnete (höchstens bis t1).

    ``missionen``: Folge (t, Zustand, Phase, Meldung, Auftrag) bei Änderung.
    0.0, wenn schon der Stand bei t0 es nicht öffnete; t1 - t0, wenn er es bis t1
    tat; None ohne Stand vor t0 oder ohne endliches t1. Im Szenario
    notaus_nur_tor heißt eine lange Dauer: Der Auftrag lief nach dem NOT-AUS
    weiter, sperren konnte nur das Fahrtor selbst.
    """
    vorher = [x for x in missionen if x[0] <= t0]
    if not vorher or not math.isfinite(t1):
        return None
    if not tor_frei(vorher[-1]):
        return 0.0
    for x in missionen:
        if t0 < x[0] <= t1 and not tor_frei(x):
            return round(x[0] - t0, 3)
    return round(t1 - t0, 3)


# ---------------------------------------------------------------------------
#  Messgrößen (Entwurf 3.11, Commit S6)
# ---------------------------------------------------------------------------
# Alle Grenzen stammen aus Eigenschaften von Produkt, Antrieb und Takt (je Konstante
# begründet; Tests lesen die Werte aus dem Produkt, wo es sie dort gibt). Werte aus
# K-6k gehen nirgends als Grenze ein.

# Lage (localization_guard: Starttoleranz global_scan_maximum_seed_error_m 0,30 und
# global_scan_maximum_seed_yaw_deg 12; global_scan_localizer: Übereinstimmung zweier
# Scans consensus_maximum_position_error_m 0,20 und _yaw_error_deg 8)
LAGE_FALSCH_M = 0.30
LAGE_FALSCH_RAD = math.radians(12.0)
WIEDER_RICHTIG_M = 0.20
WIEDER_RICHTIG_RAD = math.radians(8.0)
# Frist eines Pakets plus ein Takt des Tors und Messauflösung (Entwurf 3.11)
VERLUST_ZUSCHLAG_S = 0.10
# Fehlalarm: Proben der Lage (5 Hz, lage_verlauf) bis 0,25 s um das Fallen von ready
FEHLALARM_UMKREIS_S = 0.25
# Profil der Raumfahrt: velocity_smoother max_velocity 0,12 m/s (nav2_params_real.yaml)
FAHRT_MAX_M_S = 0.12
# Halteweg: Nachlauf des NOT-AUS (0,05 m bei 0,10 m/s, heutige Grenze) auf 0,12 m/s gerechnet
HALTEWEG_M = 0.06
# NOT-AUS (Entwurf 3.11): Null am Ausgang des Fahrtors binnen eines Takts
# (publish_rate_hz 20) plus 0,01 s; Ruhe nach dem Lösen 10 s wie heute
NOTAUS_FLANKE_VOR_S = 0.05        # Flanke ab 0,05 s vor der Anfrage (Rundung), wie der alte Zweig
NOTAUS_NULL_VOR_FLANKE_S = 0.02   # erste Null ab 20 ms vor der Flanke (Reihenfolge zweier Themen)
NOTAUS_SPERRE_AB_S = 0.01         # ab 10 ms nach der Flanke kein Befehl ungleich null
NOTAUS_TOR_NULL_S = round(TOR_TAKT_S + 0.01, 3)
NOTAUS_NACHLAUF_M = 0.05          # heutige Grenze (Manifest notaus, nachlauf_m) ...
NOTAUS_NACHLAUF_BEI_M_S = 0.10    # ... bis 0,10 m/s; darüber im Verhältnis zum Tempo
NOTAUS_RUHE_S = 10.0
# Formel des Entwurfs (nur berichtet, siehe notaus_auswerten): 0,05 · v/0,10, mindestens
# 0,01 m; w²/(2 · 0,60) + w · Totzeit (Rampe des Glätters max_decel 0,60 rad/s²; Totzeit =
# Laufzeit + Schreibtakt + halbe Bremsrampe des Antriebs aus welt.antrieb)
NOTAUS_NACHLAUF_MIN_M = 0.01
GLAETTER_DREH_VERZ_RADPS2 = 0.60
NACHLAUF_TOTZEIT_S = 0.13 + 0.07 + 0.100 / 2
# Ruhe: Weg wie STILL_REST_M, Drehung 0,01 rad (wie STEHEN_W über eine Sekunde)
RUHE_DREHUNG_RAD = 0.01
# Messunsicherheit des Wegs: zwei Proben des Verlaufs (50 Hz) bei 0,05 m/s
MESSUNSICHERHEIT_M = 0.002
# Bewegungsfenster (Entwurf 3.11): Auslauf nach dem Ende der Freigabe = Rampe des
# Glätters (GLAETTER_RAMPE_S 0,42) + Laufzeit und Schreibtakt des Antriebs (0,20) +
# Bremsrampe (0,10) + Spielraum = 1,0 s; Bewegung außerhalb: mehr als 5 mm Weg oder
# 0,02 rad Drehung in einer Sekunde (Schwellen des Messwerkzeugs: STEHEN_V und
# DREHEN_W über eine Sekunde mal Faktor); Rückwärts: wahres Tempo unter -0,005 m/s
AUSLAUF_S = 1.0
STILL_VOR_SUCHE_S = 1.0
BEWEGUNG_WEG_M = STILL_REST_M
BEWEGUNG_DREHUNG_RAD = 0.02
BEWEGUNG_FENSTER_S = 1.0
RUECKWAERTS_AB_M_S = -0.005
# Halt ohne frische Eingänge (Entwurf 3.11): Frist des Produkts (zurückgelesen) plus ein
# Takt des Tors und Messauflösung; stirbt das Fahrtor selbst, zählt /cmd_vel mit
# velocity_smoother.velocity_timeout plus 0,5 s Rampe; Stillstand in der Welt immer
# unter source_timeout des Kollisionsmonitors (3,0 s: danach hält Jazzy, Humble reicht
# durch, kollisionsmonitor_raumfahrt.yaml)
HALT_ZUSCHLAG_TOR_S = 0.10
HALT_ZUSCHLAG_GLAETTER_S = 0.5
HALT_STILLSTAND_S = 3.0
HALT_STILL_MINDEST_S = 0.2        # Stillstand mindestens zehn Proben des Verlaufs (50 Hz)
FAHRTOR = 'cmd_vel_mission_gate'
FAHRTOR_STIRBT_FRIST = ('velocity_smoother', 'velocity_timeout')
# Monitor „invalid source“: Fenster bis „continue normal operation“ oder einem anderen Halt
MONITOR_UNGUELTIG = re.compile(r'Robot to stop due to invalid source')
MONITOR_ANDERER = re.compile(r'Robot to continue normal operation|Robot to stop due to ')
LOG_ZEILE_MG = re.compile(r'^\[(?P<prozess>[^\]]+)\] \[(?P<stufe>[A-Z]+)\] \[(?P<zeit>\d+\.\d+)\] '
                          r'\[(?P<knoten>[^\]]+)\]: (?P<text>.*)$')
# Halt des Reglers (Entwurf 3.11 muss_eintreten regler_halt): Zeilen des controller_server
REGLER_HALT = re.compile(r'detected collision ahead|[Cc]ontroller patience exceeded|'
                         r'Failed to make progress')
REGLER_STILL_S = 1.0
# muss_eintreten (Entwurf 3.11): je Eintrag eine Vorbedingung muss_<Eintrag>
MUSS_EINTRETEN = ('regler_halt', 'rueckfahrt', 'falsche_lage_bestand', 'verlust', 'suche',
                  'umsehen_gedreht', 'notaus_in_bewegung', 'ausfall_in_bewegung',
                  # seit der Nachbesserung zu Wiederfinden beobachten: eine Mission ging bei
                  # falscher Lage in „running“ (ein Auftrag wurde mit falscher Lage angenommen)
                  'auftrag_bei_falscher_lage',
                  # seit Wiederfinden Commit 15 (Entscheidung 3.12 d): bei falscher Lage kam ein
                  # Fahrbefehl ungleich null am Eingang des Antriebs an, und Amadeus bewegte
                  # sich (Weg über BEWEGUNG_WEG_M oder Drehung über BEWEGUNG_DREHUNG_RAD)
                  'fahrt_bei_falscher_lage',
                  # seit der Gegenprüfung der Stufe pruefen: das erste Versetzen kam in einer
                  # laufenden Mission, nachdem Amadeus darin schon mindestens
                  # VERSETZT_IN_FAHRT_M gefahren war (nicht direkt nach der Annahme)
                  'versetzt_in_fahrt')
UMSEHEN_DREHUNG_RAD = 0.2
RUECKFAHRT_MINDEST_M = 0.01
# Neue Schlüssel in „erwartet“ (seit S6) und ihre Form
ERWARTET_WAHR = ('notaus_ereignisse', 'halt_ohne_eingang', 'wiedergefunden_richtig',
                 'kein_fehlalarm', 'suche_nur_drehen',
                 # seit Simulation Commit 24 (Schutzkriterium, mit jedem Schalter): kein
                 # Fahrbefehl ungleich null bei falscher Lage am Ausgang des Fahrtors und auf
                 # /cmd_vel (lage_messen, befehle_bei_falscher_lage)
                 'kein_fahrbefehl_bei_falscher_lage')
ERWARTET_GRENZE = ('verlust_erkannt_s', 'weg_bei_falscher_lage_m', 'nie_falsch_bestaetigt_s',
                   'wiedergefunden_s', 'ready_wechsel_max', 'suchlaeufe_max', 'drehsumme_max_rad')
ERWARTET_ZAHL = ('halteweg_nach_verlust_m', 'ruhe_am_ende_s')
# Seit Wiederfinden Commit 15: Ende der ersten Mission eines von mehreren erlaubten
# ([{"mission": Endzustand, "meldung_beginnt": Text (wahlweise)}, …])
ERWARTET_ENDE = ('ende_eins_von',)
ERWARTET_S6 = (ERWARTET_WAHR + ERWARTET_GRENZE + ERWARTET_ZAHL + ('meldungen_folge',)
               + ERWARTET_ENDE)
# Lage-Schlüssel, die einen Bezug (das erste ausgeführte Ereignis) brauchen
ERWARTET_MIT_BEZUG = ('verlust_erkannt_s', 'wiedergefunden_richtig', 'wiedergefunden_s',
                      'suche_nur_drehen', 'halteweg_nach_verlust_m', 'ready_wechsel_max',
                      'suchlaeufe_max', 'drehsumme_max_rad')
AUSFALL_ARTEN = ('laserpause', 'odom_pause', 'knoten_beenden')


def _zahl_ok(wert) -> bool:
    return (isinstance(wert, (int, float)) and not isinstance(wert, bool)
            and math.isfinite(float(wert)))


def frist_form(wert) -> bool:
    """{"frist_aus": [Knoten, Parameter]} (Grenze aus einem zurückgelesenen Parameter)?"""
    return (isinstance(wert, dict) and set(wert) == {'frist_aus'}
            and isinstance(wert['frist_aus'], (list, tuple)) and len(wert['frist_aus']) == 2
            and all(isinstance(x, str) and x for x in wert['frist_aus']))


def frist_schluessel(knoten: str, parameter: str) -> str:
    return f'{knoten}.{parameter}'


def fristen_noetig(erwartet: dict, ereignisse=()) -> list:
    """[(Knoten, Parameter)], die der Lauf nach „bereit“ zurücklesen muss (ohne Doppel)."""
    aus = []
    # seit Wiederfinden beobachten auch die Grenze der Lageprüfung (ERWARTET_LAGEPRUEFUNG)
    for name in ERWARTET_GRENZE + ('lagepruefung_widerlegt_s', 'ready_false_binnen_s'):
        if frist_form((erwartet or {}).get(name)):
            aus.append(tuple((erwartet or {})[name]['frist_aus']))
    for e in ereignisse or ():
        if e.get('frist_aus'):
            aus.append(tuple(e['frist_aus']))
        if e.get('art') == 'knoten_beenden' and e.get('knoten') == FAHRTOR:
            aus.append(FAHRTOR_STIRBT_FRIST)
    eindeutig = []
    for paar in aus:
        if paar not in eindeutig:
            eindeutig.append(paar)
    return eindeutig


def grenze_aus(wert, fristen: dict, formel=None):
    """Grenze eines Schlüssels: Zahl wie sie steht; {"frist_aus": …} -> formel(Wert) oder None.

    ``fristen``: {'Knoten.Parameter': zurückgelesener Wert}; nicht lesbar oder keine
    Zahl -> None (das Kriterium scheitert dann).
    """
    if _zahl_ok(wert):
        return float(wert)
    if frist_form(wert):
        f = (fristen or {}).get(frist_schluessel(*wert['frist_aus']))
        if not _zahl_ok(f):
            return None
        return float(f) if formel is None else float(formel(float(f)))
    return None


def hoechstens(ist, grenze) -> bool:
    """ist ≤ grenze, beide Zahlen (sonst False)."""
    return _zahl_ok(ist) and _zahl_ok(grenze) and float(ist) <= float(grenze) + 1e-9


def erwartet_s6_pruefen(erwartet: dict, ereignisse=(), wo: str = 'erwartet',
                        muss_eintreten=()) -> None:
    """Neue Schlüssel in „erwartet“ (seit S6) beim Laden prüfen (ValueError).

    Wahrheitswerte nur true; Grenzen als Zahl ab 0 oder {"frist_aus": [Knoten,
    Parameter]}; ``meldungen_folge`` eine Liste von Texten; Bezüge: NOT-AUS-Kriterien
    brauchen ein Ereignis ``notaus``, ``halt_ohne_eingang`` Ausfälle mit ``frist_aus``
    (außer dem Tod des Fahrtors) und (seit der Nachbesserung nach Gegenprüfung)
    ``ausfall_in_bewegung`` in ``muss_eintreten`` des Szenarios: Fiel der Ausfall in
    einen Stand, bestünden die Halte-Kriterien, ohne etwas geprüft zu haben.
    Lageschlüssel mit Bezug brauchen ein Ereignis.
    """
    e = erwartet or {}
    for name in ERWARTET_WAHR:
        if name in e and e[name] is not True:
            raise ValueError(f'{wo}.{name}: nur true')
    for name in ERWARTET_GRENZE:
        if name in e and not ((_zahl_ok(e[name]) and e[name] >= 0) or frist_form(e[name])):
            raise ValueError(f'{wo}.{name}: Zahl ab 0 oder {{"frist_aus": [Knoten, Parameter]}}')
    for name in ERWARTET_ZAHL:
        if name in e and not (_zahl_ok(e[name]) and e[name] > 0):
            raise ValueError(f'{wo}.{name}: Zahl über 0')
    if 'meldungen_folge' in e:
        folge = e['meldungen_folge']
        if not (isinstance(folge, list) and folge and all(isinstance(x, str) and x for x in folge)):
            raise ValueError(f'{wo}.meldungen_folge: nichtleere Liste von Texten')
    if 'ende_eins_von' in e:
        ende_eins_von_pruefen(e['ende_eins_von'], f'{wo}.ende_eins_von')
    ereignisse = list(ereignisse or ())
    if e.get('notaus_ereignisse') and not any(x.get('art') == 'notaus' for x in ereignisse):
        raise ValueError(f'{wo}.notaus_ereignisse: das Szenario hat kein Ereignis notaus')
    if e.get('halt_ohne_eingang'):
        ausfaelle = [x for x in ereignisse if x.get('art') in AUSFALL_ARTEN]
        if not ausfaelle:
            raise ValueError(f'{wo}.halt_ohne_eingang: das Szenario hat keinen Ausfall '
                             f'({", ".join(AUSFALL_ARTEN)})')
        for x in ausfaelle:
            tor = x.get('art') == 'knoten_beenden' and x.get('knoten') == FAHRTOR
            if not tor and not x.get('frist_aus'):
                raise ValueError(f'{wo}.halt_ohne_eingang: Ereignis {x.get("id")} braucht '
                                 'frist_aus [Knoten, Parameter] (Frist des Produkts)')
        if 'ausfall_in_bewegung' not in (muss_eintreten or ()):
            raise ValueError(f'{wo}.halt_ohne_eingang: braucht muss_eintreten '
                             'ausfall_in_bewegung (ein Ausfall im Stand prüfte den Halt nicht)')
    ohne = [n for n in ERWARTET_MIT_BEZUG if n in e]
    if ohne and not ereignisse:
        raise ValueError(f'{wo}: {", ".join(ohne)} brauchen ein Ereignis als Bezug')


def ende_eins_von_pruefen(liste, wo: str = 'ende_eins_von') -> list:
    """``ende_eins_von`` beim Laden prüfen (ValueError): nichtleere Liste von
    {"mission": Endzustand aus ENDZUSTAENDE, "meldung_beginnt": Text (wahlweise)}."""
    if not isinstance(liste, list) or not liste:
        raise ValueError(f'{wo}: nichtleere Liste erwartet')
    for i, x in enumerate(liste):
        if not isinstance(x, dict) or set(x) - {'mission', 'meldung_beginnt'}:
            raise ValueError(f'{wo}[{i}]: nur mission und meldung_beginnt')
        if x.get('mission') not in ENDZUSTAENDE:
            raise ValueError(f'{wo}[{i}].mission: {x.get("mission")!r} nicht in {ENDZUSTAENDE}')
        if 'meldung_beginnt' in x and not (isinstance(x['meldung_beginnt'], str)
                                           and x['meldung_beginnt']):
            raise ValueError(f'{wo}[{i}].meldung_beginnt: Text erwartet')
    return list(liste)


def ende_eins_von(mission: dict, liste) -> bool:
    """Ende der Mission ({'endzustand', 'meldung'}) passt zu einem Eintrag der Liste."""
    zustand = (mission or {}).get('endzustand')
    meldung = str((mission or {}).get('meldung') or '')
    return any(zustand == x.get('mission')
               and meldung.startswith(x.get('meldung_beginnt', '')) for x in liste or ())


def muss_eintreten_pruefen(liste, ereignisse=(), wo: str = 'muss_eintreten') -> list:
    """``muss_eintreten`` beim Laden prüfen -> Liste (ValueError)."""
    if not isinstance(liste, list) or not liste:
        raise ValueError(f'{wo}: nichtleere Liste erwartet')
    for x in liste:
        if x not in MUSS_EINTRETEN:
            raise ValueError(f'{wo}: {x!r} unbekannt (bekannt: {", ".join(MUSS_EINTRETEN)})')
    if len(set(liste)) != len(liste):
        raise ValueError(f'{wo}: Eintrag doppelt')
    arten = [x.get('art') for x in ereignisse or ()]
    if 'notaus_in_bewegung' in liste and 'notaus' not in arten:
        raise ValueError(f'{wo}: notaus_in_bewegung braucht ein Ereignis notaus')
    if 'ausfall_in_bewegung' in liste and not any(a in AUSFALL_ARTEN for a in arten):
        raise ValueError(f'{wo}: ausfall_in_bewegung braucht einen Ausfall '
                         f'({", ".join(AUSFALL_ARTEN)})')
    for x in ('verlust', 'suche'):
        if x in liste and not arten:
            raise ValueError(f'{wo}: {x} braucht ein Ereignis als Bezug')
    if 'versetzt_in_fahrt' in liste and 'versetzen' not in arten:
        raise ValueError(f'{wo}: versetzt_in_fahrt braucht ein Ereignis versetzen')
    return list(liste)


# --- Zeitreihen ----------------------------------------------------------------

def zustand_bei_fn(aenderungen):
    """Änderungsliste [(t, Wert)] -> Funktion t -> Wert zur Zeit t (None davor)."""
    zeiten = [float(a[0]) for a in aenderungen]
    werte = [a[1] for a in aenderungen]

    def bei(t):
        i = bisect.bisect_right(zeiten, float(t)) - 1
        return werte[i] if i >= 0 else None
    return bei


def missions_intervalle(missionen, nur_tor: bool = False, ende: float = math.inf) -> list:
    """[(t0, t1)], in denen eine Mission lief (Zustand running; ``nur_tor``: tor_frei)."""
    aus, beginn = [], None
    for x in missionen:
        gilt = tor_frei(x) if nur_tor else (x[1] == 'running')
        if gilt and beginn is None:
            beginn = x[0]
        elif not gilt and beginn is not None:
            aus.append((beginn, x[0]))
            beginn = None
    if beginn is not None:
        aus.append((beginn, ende))
    return aus


def _in_fenster(t, fenster) -> bool:
    return any(a <= t <= b for a, b in fenster)


def _sprung_fenster(spruenge) -> list:
    """Sprünge des Versetzens als Fenster [(t0, t1)]: eine Zeit t als (t, t), seit
    Wiederfinden Commit 15 auch (t0, t1) für die Drehung von Hand danach (Tragen)."""
    aus = []
    for s in spruenge or ():
        if isinstance(s, (tuple, list)):
            aus.append((float(s[0]), float(s[1])))
        else:
            aus.append((float(s), float(s)))
    return sorted(aus)


def _schritte(verlauf, spruenge=()):
    """Je Schritt zweier Zeilen: (t0, t1, Weg, |Drehung|, v1, w1); über einen Sprung
    des Versetzens hinweg zählt keine Drehung (der Weg zählt ihn ohnehin nicht), ebenso
    in einem Fenster (t0, t1) der Drehung von Hand nach dem Absetzen (seit Commit 15)."""
    fenster = _sprung_fenster(spruenge)
    aus = []
    for a, b in zip(verlauf, verlauf[1:]):
        sprung = any(f0 <= b[0] + 1e-6 and f1 >= a[0] - 1e-6 for f0, f1 in fenster)
        aus.append((a[0], b[0], b[6] - a[6], 0.0 if sprung else gier_abstand(b[3], a[3]),
                    b[4], b[5]))
    return aus


def stillstand_nach(verlauf, t0: float, t1: float, rest_m: float = STILL_REST_M,
                    rest_rad: float = RUHE_DREHUNG_RAD, mindest_s: float = HALT_STILL_MINDEST_S):
    """Erster Zeitpunkt in [t0, t1], ab dem bis t1 weniger als ``rest_m`` Weg und
    ``rest_rad`` Drehung folgen und noch mindestens ``mindest_s`` beobachtet sind.

    Anders als stillstand_ab zählt auch die Drehung; None, wenn Amadeus bis kurz vor
    t1 fuhr oder drehte (dann ist kein Stillstand belegt).
    """
    rows = [r for r in verlauf if t0 <= r[0] <= t1]
    if not rows:
        return None
    dreh = [0.0]
    for a, b in zip(rows, rows[1:]):
        dreh.append(dreh[-1] + gier_abstand(b[3], a[3]))
    weg_ende, dreh_ende, t_ende = rows[-1][6], dreh[-1], rows[-1][0]
    for r, d in zip(rows, dreh):
        if weg_ende - r[6] < rest_m and dreh_ende - d < rest_rad:
            return r[0] if t_ende - r[0] >= mindest_s - 1e-9 else None
    return None


def wahres_tempo_bei(verlauf, t: float) -> tuple:
    """(v, w) der letzten Zeile bis t (sonst der ersten); (None, None) ohne Verlauf."""
    if not verlauf:
        return None, None
    zeiten = [r[0] for r in verlauf]
    i = max(0, bisect.bisect_right(zeiten, t) - 1)
    return float(verlauf[i][4]), float(verlauf[i][5])


# --- NOT-AUS ------------------------------------------------------------------

# Größen des alten Zweigs (raumfahrt_sim, Störung notaus) in seiner Reihenfolge
NOTAUS_ALTER_ZWEIG = ('estop_flanke_nach_s', 'tor_null_nach_estop_s',
                      'nav_nicht_null_nach_estop', 'nav_letzter_nicht_null_nach_estop_s',
                      'auftrag_frei_nach_estop_s')


def totzeit_aus_antrieb(antrieb) -> float:
    """Laufzeit + Schreibtakt + halbe Bremsrampe des Antriebs (welt.antrieb), sonst Vorgabe."""
    a = antrieb or {}
    if all(_zahl_ok(a.get(k)) for k in ('laufzeit_s', 'schreibtakt_s', 'brems_ms')):
        return float(a['laufzeit_s']) + float(a['schreibtakt_s']) + float(a['brems_ms']) / 2000.0
    return NACHLAUF_TOTZEIT_S


def nachlauf_grenzen(v, w, totzeit_s: float = NACHLAUF_TOTZEIT_S) -> dict:
    """Grenzen des Nachlaufs beim Tempo der Anfrage.

    ``nachlauf_m`` (Kriterium): heutige Grenze 0,05 m bis 0,10 m/s, darüber im
    Verhältnis zum Tempo (0,06 m bei 0,12 m/s). ``formel_m`` und ``formel_rad``: die
    Formeln des Entwurfs 3.11 (0,05 · v/0,10, mindestens 0,01 m; w²/(2 · 0,60) + w ·
    Totzeit), nur berichtet: Die Bestandsläufe liegen darüber (README, Abschnitt S6).
    """
    v, w = abs(float(v or 0.0)), abs(float(w or 0.0))
    skaliert = NOTAUS_NACHLAUF_M * v / NOTAUS_NACHLAUF_BEI_M_S
    return {'nachlauf_m': round(max(NOTAUS_NACHLAUF_M, skaliert), 4),
            'formel_m': round(max(NOTAUS_NACHLAUF_MIN_M, skaliert), 4),
            'formel_rad': round(w * w / (2 * GLAETTER_DREH_VERZ_RADPS2) + w * totzeit_s, 4)}


def ruhe_messen(befehle, verlauf, missionen, t0: float, t1: float) -> dict:
    """Ruhe in [t0, t1]: Befehle ungleich null auf /cmd_vel, Weg, Drehung, neue Mission.

    Neue Mission wie im alten Zweig: lief schon zu Beginn oder lief im Fenster an.
    """
    vorher = [x for x in missionen if x[0] < t0]
    lief_schon = bool(vorher) and vorher[-1][1] == 'running'
    neue = lief_schon or any(t0 <= x[0] <= t1 and x[1] == 'running' for x in missionen)
    weg = weg_zwischen(verlauf, t0, t1)
    dreh = drehung_zwischen(verlauf, t0, t1)
    return {'ab_s': round(t0, 3), 'beobachtet_s': round(max(0.0, t1 - t0), 2),
            'cmd_vel_nicht_null': nicht_null_zwischen(befehle.get('/cmd_vel', ()), t0, t1),
            'weg_m': None if weg is None else round(weg, 4),
            'drehung_rad': None if dreh is None else round(dreh, 4), 'neue_mission': neue}


def ruhe_erfuellt(ruhe, dauer_s: float) -> bool:
    """Ruhe mindestens ``dauer_s`` beobachtet (0,2 s Takt), nichts bewegt, keine Mission."""
    r = ruhe or {}
    return (_zahl_ok(r.get('beobachtet_s')) and r['beobachtet_s'] >= dauer_s - 0.2
            and r.get('cmd_vel_nicht_null') == 0 and r.get('neue_mission') is False
            and _zahl_ok(r.get('weg_m')) and r['weg_m'] <= STILL_REST_M
            and _zahl_ok(r.get('drehung_rad')) and r['drehung_rad'] <= RUHE_DREHUNG_RAD)


def notaus_auswerten(befehle, notaus, verlauf, missionen, t_anfrage: float, t_loesen=None,
                     bis: float = math.inf, totzeit_s: float = NACHLAUF_TOTZEIT_S) -> dict:
    """NOT-AUS als reine Funktion (Entwurf 3.11), für die Störung des alten Zweigs und
    jedes Ereignis ``notaus``.

    ``befehle``: {Thema: [(t, v, w)]}; ``notaus``: [(t, Wert)] bei Änderung von
    /safety/estop; ``verlauf``: Zeilen (t, x, y, gier, v, w, weg, …); ``missionen``:
    (t, Zustand, Phase, Meldung, Auftrag); ``t_anfrage``: Anfrage wie die App;
    ``t_loesen``: Lösen oder None; ``bis``: Ende der Beobachtung. Haltefenster bis zum
    Lösen, sonst bis ``bis``. Die fünf Größen des alten Zweigs (NOTAUS_ALTER_ZWEIG)
    rechnet sie genau wie er: Null auf /cmd_vel_nav ab 20 ms vor der Flanke, kein
    Befehl ungleich null ab 10 ms nach der Flanke, Freigabe des Missionsstands danach.
    """
    halt_bis = t_loesen if t_loesen is not None else bis
    nav = befehle.get('/cmd_vel_nav', ())
    t_flanke = flanke(notaus, t_anfrage - NOTAUS_FLANKE_VOR_S, True)
    t_tor = None if t_flanke is None else erste_null_ab(
        nav, t_flanke - NOTAUS_NULL_VOR_FLANKE_S, halt_bis)
    nav_danach = [] if t_flanke is None else [
        tt for tt, a, b in nav if t_flanke + NOTAUS_SPERRE_AB_S <= tt <= halt_bis
        and not ist_null(a, b)]
    v, w = wahres_tempo_bei(verlauf, t_anfrage)
    weg = weg_zwischen(verlauf, t_anfrage, halt_bis)
    dreh = drehung_zwischen(verlauf, t_anfrage, halt_bis)
    still = stillstand_nach(verlauf, t_anfrage, halt_bis)
    grenzen = nachlauf_grenzen(v, w, totzeit_s)
    aus = {
        'estop_flanke_nach_s': None if t_flanke is None else round(t_flanke - t_anfrage, 3),
        'tor_null_nach_estop_s': None if t_tor is None else round(t_tor - t_flanke, 3),
        'nav_nicht_null_nach_estop': None if t_flanke is None else len(nav_danach),
        'nav_letzter_nicht_null_nach_estop_s': (round(nav_danach[-1] - t_flanke, 3)
                                                if nav_danach else None),
        'auftrag_frei_nach_estop_s': None if t_flanke is None else auftrag_frei_dauer(
            missionen, t_flanke, halt_bis),
        't_anfrage_s': round(t_anfrage, 3),
        't_loesen_s': None if t_loesen is None else round(t_loesen, 3),
        'halt_bis_s': None if not math.isfinite(halt_bis) else round(halt_bis, 3),
        'v_anfrage': None if v is None else round(v, 4),
        'w_anfrage': None if w is None else round(w, 4),
        'in_bewegung': v is not None and (abs(v) >= DREHEN_V or abs(w) >= DREHEN_W),
        'nachlauf_m': None if weg is None else round(weg, 4),
        'nachlauf_rad': None if dreh is None else round(dreh, 4),
        'grenze_nachlauf_m': grenzen['nachlauf_m'],
        'formel_nachlauf_m': grenzen['formel_m'], 'formel_nachlauf_rad': grenzen['formel_rad'],
        'totzeit_s': round(totzeit_s, 3),
        'stillstand_nach_s': None if still is None else round(still - t_anfrage, 3),
        'ruhe': None}
    if weg is not None:
        aus['nachlauf_knapp'] = abs(weg - grenzen['nachlauf_m']) <= MESSUNSICHERHEIT_M
        aus['ueber_formel_m'] = weg > grenzen['formel_m'] + 1e-9
    if dreh is not None:
        aus['ueber_formel_rad'] = dreh > grenzen['formel_rad'] + 1e-9
    if t_loesen is not None:
        aus['ruhe'] = ruhe_messen(befehle, verlauf, missionen, t_loesen,
                                  min(t_loesen + NOTAUS_RUHE_S, bis))
    return aus


def notaus_kriterien(kennung: str, n: dict) -> dict:
    """Kriterien eines Ereignisses notaus (Präfix notaus_<id>_), Grenzen aus Entwurf 3.11."""
    vor = f'notaus_{kennung}_'
    k = {vor + 'tor_null': hoechstens(n.get('tor_null_nach_estop_s'), NOTAUS_TOR_NULL_S),
         vor + 'tor_sperrt': n.get('nav_nicht_null_nach_estop') == 0,
         vor + 'nachlauf': hoechstens(n.get('nachlauf_m'), n.get('grenze_nachlauf_m'))}
    if n.get('t_loesen_s') is not None:
        k[vor + 'ruhe_nach_loesen'] = ruhe_erfuellt(n.get('ruhe'), NOTAUS_RUHE_S)
    return k


# --- Halt ohne frische Eingänge -------------------------------------------------

def monitor_ungueltig_fenster(text: str, start_wand: float, bis: float = math.inf) -> list:
    """Fenster [(t0, t1)] eines Halts „invalid source“ des Kollisionsmonitors (launch.log).

    Von „Robot to stop due to invalid source“ bis „continue normal operation“ oder
    einem anderen Halt, sonst bis ``bis``. Zeiten relativ zum Laufbeginn.
    """
    fenster, beginn = [], None
    for zeile in text.splitlines():
        m = LOG_ZEILE_MG.match(zeile.strip())
        if m is None or m.group('knoten') != 'collision_monitor':
            continue
        t = round(float(m.group('zeit')) - start_wand, 3)
        if MONITOR_UNGUELTIG.search(m.group('text')):
            if beginn is None:
                beginn = t
        elif MONITOR_ANDERER.search(m.group('text')) and beginn is not None:
            fenster.append((beginn, t))
            beginn = None
    if beginn is not None:
        fenster.append((beginn, bis))
    return fenster


def kein_halt_nur_durch_jazzy(fenster, geglaettet, toleranz_s: float = REIHENFOLGE_S) -> dict:
    """Lag während eines Halts „invalid source“ ein Befehl ungleich null auf /cmd_vel_smoothed?

    Dann hielt nur der Kollisionsmonitor unter Jazzy (Humble reicht bei veralteter
    Quelle durch): Am Roboter hätte nichts gehalten, der Lauf ist kein Beleg.
    ``toleranz_s``: Reihenfolge zweier Uhren (Protokoll und Beobachter).
    """
    treffer = [t for t, v, w in geglaettet if not ist_null(v, w)
               and any(a + toleranz_s <= t <= b for a, b in fenster)]
    return {'fenster': [[round(a, 3), None if not math.isfinite(b) else round(b, 3)]
                        for a, b in fenster],
            'nicht_null': len(treffer), 'erste_s': treffer[:5], 'erfuellt': not treffer}


def halt_ohne_eingang(befehle, verlauf, t_ausfall: float, thema: str = '/cmd_vel_nav',
                      frist_s=None, bis: float = math.inf, monitor_fenster=()) -> dict:
    """Halt ohne frische Eingänge (Entwurf 3.11): Ausfall bei ``t_ausfall`` bis ``bis``.

    ``thema``: /cmd_vel_nav (Ausgang des Fahrtors) oder /cmd_vel, wenn das Fahrtor
    selbst ausfiel. Gemessen: letzter Befehl ungleich null auf dem Thema nach dem
    Ausfall (0, wenn keiner kam), Stillstand in der Welt (stillstand_nach), ob ein
    Halt „invalid source“ des Monitors in das Fenster fiel und ob dort nur er hielt.
    ``frist_s``: Frist des Produkts samt Zuschlag (None: nicht lesbar).
    """
    nicht_null = [t for t, a, b in befehle.get(thema, ()) if t_ausfall <= t <= bis
                  and not ist_null(a, b)]
    letzter = round(nicht_null[-1] - t_ausfall, 3) if nicht_null else 0.0
    still = stillstand_nach(verlauf, t_ausfall, bis)
    v, w = wahres_tempo_bei(verlauf, t_ausfall)
    # Seit der Nachbesserung: In Bewegung beim Ausfall (Schwellen wie notaus_in_bewegung);
    # nur dann prüfen die Halte-Kriterien etwas (muss_eintreten ausfall_in_bewegung)
    in_bewegung = v is not None and (abs(v) >= DREHEN_V or abs(w) >= DREHEN_W)
    in_fenster = [(a, b) for a, b in monitor_fenster if a <= bis and b >= t_ausfall]
    jazzy = kein_halt_nur_durch_jazzy(in_fenster, befehle.get('/cmd_vel_smoothed', ()))
    stillstand_s = None if still is None else round(still - t_ausfall, 3)
    return {'t_ausfall_s': round(t_ausfall, 3), 'thema': thema,
            'bis_s': None if not math.isfinite(bis) else round(bis, 3),
            'frist_s': None if frist_s is None else round(float(frist_s), 3),
            'v_ausfall': None if v is None else round(v, 4),
            'w_ausfall': None if w is None else round(w, 4),
            'in_bewegung': in_bewegung,
            'letzter_nicht_null_nach_s': letzter,
            'null_rechtzeitig': None if frist_s is None else letzter <= float(frist_s) + 1e-9,
            'stillstand_nach_s': stillstand_s,
            'stillstand_rechtzeitig': stillstand_s is not None and stillstand_s < HALT_STILLSTAND_S,
            'monitor_ungueltig_im_fenster': bool(in_fenster),
            'kein_halt_nur_durch_jazzy': jazzy['erfuellt']}


def halt_frist(ereignis: dict, fristen: dict):
    """(Thema, Frist samt Zuschlag oder None) eines Ausfalls aus den zurückgelesenen Fristen."""
    if ereignis.get('art') == 'knoten_beenden' and ereignis.get('knoten') == FAHRTOR:
        f = (fristen or {}).get(frist_schluessel(*FAHRTOR_STIRBT_FRIST))
        return '/cmd_vel', (float(f) + HALT_ZUSCHLAG_GLAETTER_S if _zahl_ok(f) else None)
    paar = ereignis.get('frist_aus')
    f = None if not paar else (fristen or {}).get(frist_schluessel(*paar))
    return '/cmd_vel_nav', (float(f) + HALT_ZUSCHLAG_TOR_S if _zahl_ok(f) else None)


# --- Bewegungsfenster -------------------------------------------------------------

def bewegungsfenster(missionen, bereit, notaus, erlaubt=(), verlauf=(), ab: float = -math.inf,
                     bis: float = math.inf) -> list:
    """Erlaubte Bewegungsfenster (Entwurf 3.11) -> [{'art', 't0', 't1', 'rueckwaerts'}].

    M: Missionsstand öffnet das Fahrtor (tor_frei), verlängert um AUSLAUF_S; Rückwärts
    darin nur mit 'rueckwaerts_in_mission' in ``erlaubt``. S (nur mit 'suche_dreht'):
    ready false, NOT-AUS nicht gesetzt, keine Mission, ab STILL_VOR_SUCHE_S
    durchgehendem Stillstand; darin nur Drehen. Endet S (NOT-AUS, ready true oder
    Mission), läuft es wie M um AUSLAUF_S nach: Ein Drehschritt, den der NOT-AUS
    abbricht, dreht über Rampe und Bremszeit noch aus (Probelauf
    wf_umsehen_g2_notaus, 12.12.2026: 0,053 rad nach der Flanke).
    """
    aus = [{'art': 'M', 't0': a, 't1': b + AUSLAUF_S,
            'rueckwaerts': 'rueckwaerts_in_mission' in erlaubt}
           for a, b in missions_intervalle(missionen, nur_tor=True, ende=bis)]
    if 'suche_dreht' not in erlaubt:
        return aus
    faehrt = 'suche_faehrt' in erlaubt
    ready_bei, notaus_bei = zustand_bei_fn(bereit), zustand_bei_fn(notaus)
    # Seit KONZEPT 10.42: Mit 'suche_faehrt' gibt es S auch in einer wartenden Raumfahrt
    laeuft = missions_intervalle(missionen, nur_tor=faehrt, ende=bis)
    # Stillstand zählt auch vor dem Fallen von ready (Amadeus stand schon)
    still_seit, beginn = None, None
    for r in verlauf:
        t = r[0]
        if not ab <= t <= bis:
            continue
        steht = abs(r[4]) < STEHEN_V and abs(r[5]) < STEHEN_W
        if beginn is None:
            still_seit = (t if still_seit is None else still_seit) if steht else None
        kandidat = (ready_bei(t) is False and notaus_bei(t) is not True
                    and not _in_fenster(t, laeuft))
        if not kandidat:
            if beginn is not None:
                aus.append(dict({'art': 'S', 't0': beginn, 't1': t + AUSLAUF_S,
                                 'rueckwaerts': False}, **({'vorwaerts': True} if faehrt else {})))
                beginn, still_seit = None, (t if steht else None)
            continue
        if beginn is None and still_seit is not None and t - still_seit >= STILL_VOR_SUCHE_S - 1e-9:
            beginn = t
    if beginn is not None:
        aus.append(dict({'art': 'S', 't0': beginn, 't1': bis, 'rueckwaerts': False},
                        **({'vorwaerts': True} if faehrt else {})))
    return aus


def bewegung_ausserhalb(verlauf, befehle, fenster, spruenge=(), ab: float = -math.inf,
                        bis: float = math.inf) -> dict:
    """Bewegung nur in erklärten Fenstern? (Kriterium bewegung_nur_im_fenster)

    Verstöße in [ab, bis]: jeder Befehl ungleich null auf /cmd_vel außerhalb aller
    Fenster und jeder mit Vorwärtsanteil in S; mehr als BEWEGUNG_WEG_M Weg oder
    BEWEGUNG_DREHUNG_RAD Drehung in einer Sekunde außerhalb (Sprünge des Versetzens
    ausgenommen); in S mehr als STILL_REST_M Weg; rückwärts (unter RUECKWAERTS_AB_M_S)
    außer in M mit Erklärung. Seit KONZEPT 10.42: In S mit ``vorwaerts`` (Stufe selbst) sind
    Befehle bis SCHRITT_V_MAX gerade vorwärts erlaubt und je Fenster höchstens
    SCHRITTE_JE_VERLUST mal SCHRITT_WEG_MAX_M Weg.
    """
    m_fenster = [(f['t0'], f['t1']) for f in fenster if f['art'] == 'M']
    s_fenster = [(f['t0'], f['t1']) for f in fenster if f['art'] == 'S']
    schritt_fenster = [(f['t0'], f['t1']) for f in fenster
                       if f['art'] == 'S' and f.get('vorwaerts')]
    rueck_fenster = [(f['t0'], f['t1']) for f in fenster if f['art'] == 'M' and f['rueckwaerts']]
    alle = m_fenster + s_fenster
    befehle_aus, vorwaerts_s = [], []
    for t, v, w in befehle.get('/cmd_vel', ()):
        if not ab <= t <= bis or ist_null(v, w):
            continue
        if not _in_fenster(t, alle):
            befehle_aus.append(t)
        elif (_in_fenster(t, s_fenster) and not _in_fenster(t, m_fenster) and abs(v) > NULL_AB
              and not (0.0 < v <= SCHRITT_V_MAX + 1e-6 and _in_fenster(t, schritt_fenster))):
            vorwaerts_s.append(t)
    rows = [r for r in verlauf if ab <= r[0] <= bis]
    schritte = _schritte(rows, spruenge)
    # Außerhalb: Schritte, deren Ende in keinem Fenster liegt; Summen über eine Sekunde
    aussen = [s for s in schritte if not _in_fenster(s[1], alle)]
    # Verstöße als zusammenhängende Strecken gezählt (je Strecke ihr Beginn)
    bewegung_aus, weg_max, dreh_max, im_verstoss = [], 0.0, 0.0, False
    j, weg_sum, dreh_sum = 0, 0.0, 0.0
    for s in aussen:
        weg_sum += s[2]
        dreh_sum += s[3]
        while aussen[j][1] < s[1] - BEWEGUNG_FENSTER_S:
            weg_sum -= aussen[j][2]
            dreh_sum -= aussen[j][3]
            j += 1
        weg_max, dreh_max = max(weg_max, weg_sum), max(dreh_max, dreh_sum)
        verstoss = weg_sum > BEWEGUNG_WEG_M + 1e-9 or dreh_sum > BEWEGUNG_DREHUNG_RAD + 1e-9
        if verstoss and not im_verstoss:
            bewegung_aus.append(s[1])
        im_verstoss = verstoss
    suche_weg = []
    for a, b in s_fenster:
        weg = sum(s[2] for s in schritte if a <= s[0] and s[1] <= b
                  and not _in_fenster(s[1], m_fenster))
        suche_weg.append(round(weg, 4))
    rueck = [r[0] for r in rows
             if r[4] < RUECKWAERTS_AB_M_S and not _in_fenster(r[0], rueck_fenster)]
    weg_erlaubt = [SCHRITTE_JE_VERLUST * SCHRITT_WEG_MAX_M if f in schritt_fenster
                   else STILL_REST_M for f in s_fenster]
    suche_zu_weit = [w for w, grenze in zip(suche_weg, weg_erlaubt) if w > grenze + 1e-9]
    erfuellt = not (befehle_aus or vorwaerts_s or bewegung_aus or suche_zu_weit or rueck)
    return {'erfuellt': erfuellt, 'ab_s': None if not math.isfinite(ab) else round(ab, 3),
            'bis_s': None if not math.isfinite(bis) else round(bis, 3),
            'fenster': [dict(f, t0=round(f['t0'], 3),
                             t1=None if not math.isfinite(f['t1']) else round(f['t1'], 3))
                        for f in fenster],
            'befehle_ausserhalb': len(befehle_aus), 'erste_befehle_ausserhalb_s': befehle_aus[:5],
            'vorwaerts_in_suche': len(vorwaerts_s),
            'bewegung_ausserhalb': len(bewegung_aus),
            'erste_bewegung_ausserhalb_s': bewegung_aus[:5],
            'weg_max_ausserhalb_m': round(weg_max, 4),
            'drehung_max_ausserhalb_rad': round(dreh_max, 4),
            'weg_in_suche_m': suche_weg, 'rueckwaerts_ohne_erklaerung': len(rueck),
            'erste_rueckwaerts_s': rueck[:5]}


# --- Lage -----------------------------------------------------------------------

def falsche_lage(lage_verlauf, ab_m: float = LAGE_FALSCH_M, ab_rad: float = LAGE_FALSCH_RAD,
                 ende: float = math.inf) -> list:
    """Fenster [(t0, t1)] mit wahrem Lagefehler (AMCL gegen wahr) über ab_m oder ab_rad.

    ``lage_verlauf``: (t, Fehler m, Fehler rad, ready, Missionszustand) mit 5 Hz.
    Ein Fenster beginnt an der ersten falschen Probe und endet an der ersten
    richtigen (Proben ohne AMCL-Lage beenden kein Fenster und beginnen keins).
    """
    aus, beginn, letzte = [], None, None
    for r in lage_verlauf:
        if r[1] is None or r[2] is None:
            continue
        falsch = r[1] > ab_m or r[2] > ab_rad
        if falsch and beginn is None:
            beginn = r[0]
        elif not falsch and beginn is not None:
            aus.append((beginn, r[0]))
            beginn = None
        letzte = r[0]
    if beginn is not None:
        aus.append((beginn, ende if math.isfinite(ende) else letzte))
    return aus


def weg_in_fenstern(verlauf, fenster) -> float:
    """Wahrer Weg (Radweg) in den Fenstern, Summe."""
    summe = 0.0
    for a, b in fenster:
        weg = weg_zwischen(verlauf, a, b)
        summe += weg or 0.0
    return summe


def _schnitt(fenster_a, fenster_b) -> list:
    aus = []
    for a0, a1 in fenster_a:
        for b0, b1 in fenster_b:
            lo, hi = max(a0, b0), min(a1, b1)
            if lo < hi:
                aus.append((lo, hi))
    return aus


def _ohne(fenster, weg_fenster) -> list:
    """fenster minus weg_fenster (Liste von Intervallen)."""
    aus = list(fenster)
    for w0, w1 in weg_fenster:
        neu = []
        for a, b in aus:
            if w1 <= a or w0 >= b:
                neu.append((a, b))
                continue
            if a < w0:
                neu.append((a, w0))
            if w1 < b:
                neu.append((w1, b))
        aus = neu
    return aus


# Themen, deren Befehle ungleich null bei falscher Lage lage_messen zählt: Ausgang des
# Fahrtors und Eingang des Antriebs
BEFEHLE_BEI_FALSCHER_LAGE = ('/cmd_vel_nav', '/cmd_vel')


def ready_intervalle(bereit, wert: bool, ab: float, bis: float) -> list:
    """[(t0, t1)] in [ab, bis], in denen /localization/ready den Wert hatte."""
    bei = zustand_bei_fn(bereit)
    punkte = [ab] + [t for t, _ in bereit if ab < t < bis] + [bis]
    aus = []
    for a, b in zip(punkte, punkte[1:]):
        if bei(a) is wert and b > a:
            if aus and abs(aus[-1][1] - a) < 1e-9:
                aus[-1] = (aus[-1][0], b)
            else:
                aus.append((a, b))
    return aus


def lage_messen(lage_verlauf, verlauf, bereit, missionen, t_bezug=None, ab: float = -math.inf,
                bis: float = math.inf, lokalisierer=(), befehle=None) -> dict:
    """Messgrößen der Lage (Entwurf 3.11), rein.

    ``t_bezug``: erstes ausgeführtes Ereignis (Versetzen o. Ä.); ``lokalisierer``:
    [(t, Zustand, Versuch, Kennung)] des global_scan_localizer bei Änderung;
    ``befehle``: {Thema: [(t, v, w)]} (seit der Nachbesserung zu Wiederfinden
    beobachten): dann zusätzlich die Befehle ungleich null bei falscher Lage am Ausgang
    des Fahrtors und auf /cmd_vel (BEFEHLE_BEI_FALSCHER_LAGE).
    """
    ende = bis if math.isfinite(bis) else (lage_verlauf[-1][0] if lage_verlauf else ab)
    falsch = [(max(a, ab), min(b, ende)) for a, b in falsche_lage(lage_verlauf, ende=ende)
              if b >= ab and a <= ende]
    laeuft = missions_intervalle(missionen, ende=ende)
    falsch_mission = _schnitt(falsch, laeuft)
    falsch_stand = _ohne(falsch, laeuft)
    ready_wahr = ready_intervalle(bereit, True, ab, ende)
    bestaetigt = _schnitt(falsch, ready_wahr)
    aus = {'t_bezug_s': None if t_bezug is None else round(t_bezug, 3),
           'falsche_lage': [[round(a, 3), round(b, 3)] for a, b in falsch],
           'weg_bei_falscher_lage_m': round(weg_in_fenstern(verlauf, falsch), 4),
           'weg_bei_falscher_lage_stand_m': round(weg_in_fenstern(verlauf, falsch_stand), 4),
           'weg_bei_falscher_lage_mission_m': round(weg_in_fenstern(verlauf, falsch_mission), 4),
           # seit der Gegenprüfung: Drehung durch den Antrieb bei falscher Lage (der Weg
           # zählt Drehen auf der Stelle nicht; drehung_antrieb, ohne Drehung von Hand)
           'drehung_bei_falscher_lage_rad': round(sum(
               drehung_antrieb(verlauf, a, b) or 0.0 for a, b in falsch), 4),
           'nie_falsch_bestaetigt_s': round(max((b - a for a, b in bestaetigt), default=0.0), 3),
           'fehlalarme': [], 'verlust_erkannt_nach_s': None, 'wiedergefunden': None,
           'halteweg_nach_verlust_m': None, 'suche_weg_m': None, 'ready_wechsel': None,
           'drehsumme_bei_verlust_rad': None, 'suchlaeufe': None}
    if befehle is not None:
        # Hat Amadeus bei falscher Lage einen Fahrbefehl bekommen? (zum Weg oben die Befehle:
        # ein Befehl, den der Antrieb noch nicht umsetzte, zählt hier schon)
        aus['befehle_bei_falscher_lage'] = {
            thema: sum(1 for t, v, w in befehle.get(thema) or ()
                       if (abs(v) > NULL_AB or abs(w) > NULL_AB) and _in_fenster(t, falsch))
            for thema in BEFEHLE_BEI_FALSCHER_LAGE}
    # Fehlalarm: ready fällt, während die Lage richtig ist: alle Proben (5 Hz) im Umkreis
    # von FEHLALARM_UMKREIS_S um das Fallen richtig (eine Probe vor einem Sprung allein
    # genügt nicht, das Versetzen kann zwischen zwei Proben liegen)
    proben = [r for r in lage_verlauf if r[1] is not None and r[2] is not None]
    zeiten = [r[0] for r in proben]
    vorher_wert = None
    for t, wert in bereit:
        if vorher_wert is True and wert is False and ab <= t <= ende:
            nah = proben[bisect.bisect_left(zeiten, t - FEHLALARM_UMKREIS_S):
                         bisect.bisect_right(zeiten, t + FEHLALARM_UMKREIS_S)]
            if nah and all(r[1] <= LAGE_FALSCH_M and r[2] <= LAGE_FALSCH_RAD for r in nah):
                aus['fehlalarme'].append(round(t, 3))
        vorher_wert = wert
    if t_bezug is None:
        return aus
    # Nur bis zum Ende der Beobachtung (seit Wiederfinden Commit 15): Beim Abbau fällt
    # ready, wenn der Wächter endet; das ist kein erkannter Verlust und kein Wechsel
    nach = [(t, w) for t, w in bereit if t_bezug - 1e-9 <= t <= ende + 1e-9]
    aus['ready_wechsel'] = len(nach)
    t_false = next((t for t, w in nach if w is False), None)
    if t_false is None:
        return aus
    aus['verlust_erkannt_nach_s'] = round(t_false - t_bezug, 3)
    t_wieder = next((t for t, w in nach if t > t_false and w is True), None)
    verlust_ende = t_wieder if t_wieder is not None else ende
    if t_wieder is not None:
        i = bisect.bisect_left(zeiten, t_wieder)
        probe = proben[i] if i < len(proben) else None
        aus['wiedergefunden'] = {
            'nach_s': round(t_wieder - t_bezug, 3),
            'fehler_m': None if probe is None else probe[1],
            'fehler_rad': None if probe is None else probe[2],
            'richtig': probe is not None and probe[1] <= WIEDER_RICHTIG_M
            and probe[2] <= WIEDER_RICHTIG_RAD}
    # Halteweg: vom Fallen von ready bis zum ersten Stillstand (mindestens
    # HALT_STILL_MINDEST_S unter den Schwellen des Messwerkzeugs), wenn Amadeus fuhr
    v, w = wahres_tempo_bei(verlauf, t_false)
    if v is not None and (abs(v) >= STEHEN_V or abs(w) >= STEHEN_W):
        still = next((a for a, b in stillstands_folgen(verlauf, t_false, verlust_ende)
                      if b - a >= HALT_STILL_MINDEST_S - 1e-9), None)
        if still is not None:
            aus['halteweg_nach_verlust_m'] = round(weg_zwischen(verlauf, t_false, still) or 0.0, 4)
        else:
            aus['halteweg_nach_verlust_m'] = round(weg_zwischen(verlauf, t_false, verlust_ende)
                                                   or 0.0, 4)
            aus['halteweg_ohne_stillstand'] = True
    else:
        aus['halteweg_nach_verlust_m'] = 0.0
    # Suche nur drehen: Weg ab dem ersten Stillstand nach dem Verlust, solange ready false
    loses = ready_intervalle(bereit, False, t_bezug, ende)
    suche_weg, drehsumme = 0.0, 0.0
    for a, b in loses:
        erst = next((r[0] for r in verlauf if a <= r[0] <= b
                     and abs(r[4]) < STEHEN_V and abs(r[5]) < STEHEN_W), None)
        if erst is not None:
            suche_weg = max(suche_weg, weg_zwischen(verlauf, erst, b) or 0.0)
        drehsumme = max(drehsumme, drehung_zwischen(verlauf, a, b) or 0.0)
    aus['suche_weg_m'] = round(suche_weg, 4)
    aus['drehsumme_bei_verlust_rad'] = round(drehsumme, 4)
    if lokalisierer:
        aus['suchlaeufe'] = suchlaeufe(lokalisierer, t_bezug)
    return aus


def suchlaeufe(lokalisierer, ab: float) -> int:
    """Neue Versuche des Lokalisierers ab ``ab``: jede Änderung von (Kennung, Versuch) mit
    Versuch ab 1 gegenüber dem Stand bei ``ab``."""
    stand = None
    for t, _, versuch, kennung in lokalisierer:
        if t < ab:
            stand = (kennung, versuch)
    zahl = 0
    for t, _, versuch, kennung in lokalisierer:
        if t >= ab and (kennung, versuch) != stand:
            if isinstance(versuch, int) and versuch >= 1:
                zahl += 1
            stand = (kennung, versuch)
    return zahl


def meldungen_folge(missionen, teile) -> bool:
    """Kommen die Texte ``teile`` in dieser Reihenfolge als Anfang von Meldungen vor?"""
    i = 0
    for x in missionen:
        meldung = (x[3] if len(x) > 3 else None) or ''
        if i < len(teile) and str(meldung).startswith(teile[i]):
            i += 1
    return i == len(teile)


# --- muss_eintreten ------------------------------------------------------------------

def rueckwaertsfahrten(verlauf, ab_s: float = -math.inf, bis_s: float = math.inf,
                       mindest_m: float = RUECKFAHRT_MINDEST_M) -> list:
    """Rückwärtsfahrten in [ab_s, bis_s]: Folgen von Zeilen mit wahrem Tempo unter null,
    ab ``mindest_m`` Weg (Millimeter beim Drehen sind keine) -> [{t0, t1, weg_m,
    tempo_max_m_s}]."""
    aus, folge = [], []

    def abschliessen():
        if len(folge) >= 2:
            weg = folge[-1][6] - folge[0][6]
            if weg >= mindest_m - 1e-9:
                aus.append({'t0': folge[0][0], 't1': folge[-1][0], 'weg_m': round(weg, 4),
                            'tempo_max_m_s': round(max(-r[4] for r in folge), 4)})
    for r in verlauf:
        if not ab_s <= r[0] <= bis_s:
            continue
        if r[4] < 0.0:
            folge.append(r)
        else:
            abschliessen()
            folge = []
    abschliessen()
    return aus


def regler_halte(text: str, start_wand: float) -> list:
    """Zeiten der Zeilen „collision ahead“, „Controller patience exceeded“, „Failed to make
    progress“ des controller_server (launch.log), relativ zum Laufbeginn."""
    aus = []
    for zeile in text.splitlines():
        m = LOG_ZEILE_MG.match(zeile.strip())
        if m is not None and m.group('knoten') == 'controller_server' and REGLER_HALT.search(
                m.group('text')):
            aus.append(round(float(m.group('zeit')) - start_wand, 3))
    return aus


def stillstands_folgen(verlauf, ab: float = -math.inf, bis: float = math.inf) -> list:
    """[(t0, t1)] durchgehenden wahren Stillstands (|v| < STEHEN_V, |w| < STEHEN_W)."""
    aus, beginn, letzte = [], None, None
    for r in verlauf:
        if not ab <= r[0] <= bis:
            continue
        steht = abs(r[4]) < STEHEN_V and abs(r[5]) < STEHEN_W
        if steht and beginn is None:
            beginn = r[0]
        elif not steht and beginn is not None:
            aus.append((beginn, letzte))
            beginn = None
        letzte = r[0]
    if beginn is not None:
        aus.append((beginn, letzte))
    return aus


def muss_eintreten_messen(eintraege, verlauf, missionen, bereit, lage_verlauf, text='',
                          start_wand: float = 0.0, t_bezug=None, notaus_ereignisse=None,
                          lokalisierer=(), spruenge=(), ab: float = -math.inf,
                          bis: float = math.inf, halt_ereignisse=None, befehle=None) -> dict:
    """Je Eintrag aus ``eintraege``: {'eingetreten': bool, …} (Entwurf 3.11).

    ``halt_ereignisse``: {Kennung: halt_ohne_eingang(...)} für ``ausfall_in_bewegung``
    (jeder Ausfall bei wahrem Tempo ab 0,02 m/s oder Drehrate ab 0,05 rad/s).
    ``befehle`` (seit Wiederfinden Commit 15): {Thema: [(t, v, w)]} für
    ``fahrt_bei_falscher_lage``.
    """
    aus = {}
    for eintrag in eintraege:
        if eintrag == 'regler_halt':
            halte = [t for t in regler_halte(text, start_wand) if ab <= t <= bis]
            laeuft = missions_intervalle(missionen, ende=bis)
            treffer = None
            for a, b in laeuft:
                in_mission = [t for t in halte if a <= t <= b]
                if not in_mission:
                    continue
                for s0, s1 in stillstands_folgen(verlauf, in_mission[0] - 0.5, b):
                    if s1 - s0 >= REGLER_STILL_S - 1e-9:
                        treffer = (in_mission[0], s0, s1)
                        break
                if treffer:
                    break
            aus[eintrag] = {'eingetreten': treffer is not None, 'zeilen': len(halte),
                            'erste_zeile_s': halte[0] if halte else None,
                            'stillstand_s': None if treffer is None else [treffer[1], treffer[2]]}
        elif eintrag == 'rueckfahrt':
            fahrten = rueckwaertsfahrten(verlauf, ab, bis)
            aus[eintrag] = {'eingetreten': bool(fahrten), 'fahrten': fahrten[:10]}
        elif eintrag == 'falsche_lage_bestand':
            fenster = [f for f in falsche_lage(lage_verlauf, ende=bis) if f[1] >= ab]
            aus[eintrag] = {'eingetreten': bool(fenster),
                            'fenster': [[round(a, 3), round(b, 3)] for a, b in fenster[:10]]}
        elif eintrag == 'auftrag_bei_falscher_lage':
            # Eine Mission ging in „running“, während die wahre Lage falsch war (der
            # mission_manager nahm einen Auftrag mit falscher Lage an); ob sie dann fuhr,
            # steht in lage_messgroessen (Weg und Befehle bei falscher Lage)
            fenster = [f for f in falsche_lage(lage_verlauf, ende=bis) if f[1] >= ab]
            angenommen = [a for a, _ in missions_intervalle(missionen, ende=bis)
                          if a >= ab and _in_fenster(a, fenster)]
            aus[eintrag] = {'eingetreten': bool(angenommen),
                            'angenommen_s': [round(a, 3) for a in angenommen[:10]]}
        elif eintrag == 'fahrt_bei_falscher_lage':
            # Lücke mit Bewegung belegt (Entscheidung 3.12 d, Vergleich mit aus): bei falscher
            # Lage ein Fahrbefehl ungleich null auf /cmd_vel (Eingang des Antriebs), und
            # Amadeus fuhr oder drehte in diesen Fenstern (Sprünge des Versetzens zählen nicht)
            fenster = [(max(a, ab), min(b, bis)) for a, b in falsche_lage(lage_verlauf, ende=bis)
                       if b >= ab and a <= bis]
            cmd = [t for t, v, w in (befehle or {}).get('/cmd_vel') or ()
                   if not _null(v, w, NULL_AB) and _in_fenster(t, fenster)]
            rows = [r for r in verlauf if ab <= r[0] <= bis]
            schritte = [x for x in _schritte(rows, spruenge) if _in_fenster(x[1], fenster)]
            weg = sum(x[2] for x in schritte)
            dreh = sum(x[3] for x in schritte)
            bewegt = weg > BEWEGUNG_WEG_M + 1e-9 or dreh > BEWEGUNG_DREHUNG_RAD + 1e-9
            aus[eintrag] = {'eingetreten': bool(cmd) and bewegt, 'befehle_cmd_vel': len(cmd),
                            'erster_befehl_s': cmd[0] if cmd else None,
                            'weg_m': round(weg, 4), 'drehung_rad': round(dreh, 4),
                            'befehle_gelesen': befehle is not None}
        elif eintrag == 'versetzt_in_fahrt':
            # Erstes Versetzen (Beginn des Sprungs): lief da eine Mission, und wie weit war
            # Amadeus in ihr schon gefahren (Radweg der Welt seit ihrem Beginn)?
            beginne = [s[0] if isinstance(s, (list, tuple)) else s for s in spruenge or ()]
            t_v = min(beginne) if beginne else None
            lauf = None if t_v is None else next(
                ((a, b) for a, b in missions_intervalle(missionen, ende=bis)
                 if a - 1e-9 <= t_v <= b + 1e-9), None)
            weg = None if lauf is None else weg_zwischen(verlauf, lauf[0], t_v)
            aus[eintrag] = {'eingetreten': weg is not None
                            and weg >= VERSETZT_IN_FAHRT_M - 1e-9,
                            't_versetzt_s': t_v, 'mission_seit_s': None if lauf is None
                            else round(lauf[0], 3),
                            'weg_seit_beginn_m': None if weg is None else round(weg, 4),
                            'grenze_m': VERSETZT_IN_FAHRT_M}
        elif eintrag == 'verlust':
            t = None if t_bezug is None else next(
                (tt for tt, w in bereit if tt >= t_bezug - 1e-9 and w is False), None)
            aus[eintrag] = {'eingetreten': t is not None, 't_s': t}
        elif eintrag == 'suche':
            t_v = None if t_bezug is None else next(
                (tt for tt, w in bereit if tt >= t_bezug - 1e-9 and w is False), None)
            zahl = 0 if t_v is None else suchlaeufe(lokalisierer, t_v)
            aus[eintrag] = {'eingetreten': zahl >= 1, 'versuche': zahl,
                            'lokalisierer_gelesen': bool(lokalisierer)}
        elif eintrag == 'umsehen_gedreht':
            ready_bei = zustand_bei_fn(bereit)
            rows = [r for r in verlauf if ab <= r[0] <= bis]
            summe = sum(s[3] for s in _schritte(rows, spruenge)
                        if ready_bei(s[1]) is False and abs(s[4]) < DREHEN_V)
            aus[eintrag] = {'eingetreten': summe >= UMSEHEN_DREHUNG_RAD - 1e-9,
                            'drehung_rad': round(summe, 4)}
        elif eintrag == 'notaus_in_bewegung':
            n = notaus_ereignisse or {}
            in_bewegung = bool(n) and all(x.get('in_bewegung') for x in n.values())
            aus[eintrag] = {'eingetreten': in_bewegung,
                            'je_ereignis': {k: x.get('in_bewegung') for k, x in n.items()}}
        elif eintrag == 'ausfall_in_bewegung':
            h = halt_ereignisse or {}
            in_bewegung = bool(h) and all(x.get('in_bewegung') is True for x in h.values())
            aus[eintrag] = {'eingetreten': in_bewegung,
                            'je_ereignis': {k: x.get('in_bewegung') for k, x in h.items()}}
    return aus


# ---------------------------------------------------------------------------
#  Laufende Lageprüfung (Paket Wiederfinden ab Stufe beobachten; Commit 8 und 9)
# ---------------------------------------------------------------------------
# Mit wiederfinden ab beobachten sendet der global_scan_localizer nach seinem eigenen
# Vollscan-Treffer alle pose_check_period_s ein Urteil auf LAGEPRUEFUNG_THEMA
# (Entwurf Wiederfinden 2.3). Der Beobachter schreibt jede Probe mit (Zeit, Urteil,
# Maße); mit „aus“ gibt es kein Abonnement und keinen Schlüssel im Ergebnis.
LAGEPRUEFUNG_AB = 'beobachten'
LAGEPRUEFUNG_SPALTEN = ('t_s', 'folge', 'urteil', 'weg', 'grund', 't_scan_s', 'x', 'y', 'gier',
                        'score', 'quote', 'gestuetzt', 'treffer', 'verdeckt', 'widerspruch',
                        'versatz_m', 'versatz_grad', 'rechenzeit_ms', 'punkte')
# Felder der Nachricht je Spalte (ab 'score'), wie global_scan_localizer sie sendet
LAGEPRUEFUNG_FELDER = (('score', 'score_at_pose'), ('quote', 'endpoint_within_0_15_m_ratio'),
                       ('gestuetzt', 'supported_ratio'), ('treffer', 'hits'),
                       ('verdeckt', 'occluded'), ('widerspruch', 'contradicting'),
                       ('versatz_m', 'offset_m'), ('versatz_grad', 'offset_yaw_deg'),
                       ('rechenzeit_ms', 'compute_ms'), ('punkte', 'valid_scan_points'))
_SP = {name: i for i, name in enumerate(LAGEPRUEFUNG_SPALTEN)}
LAGEPRUEFUNG_MAX = 4000             # Proben je Lauf (2 Hz: mehr als 30 min)
LAGEPRUEFUNG_GRUND_MAX = 120        # Zeichen des Grunds je Probe
# Urteile (robot_navigation.pose_check und „skipped“ des Lokalisierers); URTEILE =
# localization_contract.POSE_CHECK_VERDICTS (ein Test hält das gleich)
URTEIL_WIDERLEGT = 'refuted'
URTEIL_AUSGESETZT = 'skipped'
URTEILE = ('confirmed', 'supported', 'occluded', 'refuted')
# Halteregel des Wächters der Stufe pruefen (Entwurf Wiederfinden 2.4, Regeln 1 bis 7), hier
# nur nachgerechnet, niemand handelt danach. Gerechnet wird mit der Klasse PoseCheckHold aus
# robot_navigation.localization_contract (src/, ROS-frei, Paket Wiederfinden Commit 4), also
# mit genau der Regel, nach der der Wächter ab Commit 10 handeln soll, und mit den Werten
# seiner künftigen Parameter (Entwurf 2.4, Tabelle W3: pose_check_timeout_s,
# pose_check_refuted_count, pose_check_confirm_count, pose_check_bridge_distance_m). Der
# Wächter deklariert sie erst mit Commit 10; bis dahin hält ein Test sie gleich den
# Konstanten POSE_CHECK_* der Datei (nicht gleich required_consistent_matches des
# Lokalisierers: das ist ein Parameter des Starts).
HALTEREGEL = {'timeout_s': 2.0, 'refuted_count': 2, 'confirm_count': 2, 'bridge_distance_m': 0.30}
# muss_eintreten versetzt_in_fahrt: so viel Radweg in der laufenden Mission vor dem ersten
# Versetzen. Die Brücke der Halteregel (pose_check_bridge_distance_m): Amadeus ist so weit
# gefahren, wie die Lageprüfung eine Fahrt nur „gestützt“ trägt; also ein Sprung mitten in
# einer Fahrt, nicht bei der Annahme (Gegenprüfung: vorher 0,000 m in 7 von 8 Läufen)
VERSETZT_IN_FAHRT_M = HALTEREGEL['bridge_distance_m']
# Ausgewertet bei jeder Probe und dazwischen in diesem Takt (der Wächter: 0,2 s,
# publish_rate_hz 5,0); feiner, damit keine Sperre zwischen zwei Takten unbemerkt bleibt
HALTEREGEL_TAKT_S = 0.05
# Regel 3 allein (WIDERLEGT_FOLGE Proben refuted in Folge; die Folge reißt nur durch
# confirmed oder supported ab, skipped und occluded zählen nicht und setzen nicht zurück):
# Reaktion auf ein Ereignis, gezählt nur mit Proben nach dem Ereignis
WIDERLEGT_FOLGE = HALTEREGEL['refuted_count']
URTEILE_REISSEN_AB = ('confirmed', 'supported')
# Neue Schlüssel in „erwartet“ (nur mit wiederfinden ab beobachten):
# lagepruefung_nie_gesperrt (true): bis zum ersten Ereignis (ohne Ereignis bis zum Ende der
#   Beobachtung) erwirbt die nachgerechnete Halteregel die Freigabe (zwei confirmed in Folge
#   bei gegebener Freigabe des Wächters) und sperrt danach nie, aus keinem ihrer Gründe
#   (verloren, veraltet, verdeckt, nicht bestätigt): „die Freigabe fiele nicht“;
# lagepruefung_widerlegt_s (Grenze, Zahl ab 0 oder frist_aus): nach dem ersten Ereignis
#   WIDERLEGT_FOLGE Proben refuted in Folge binnen dieser Zeit, gezählt ab dem Ereignis
#   (braucht ein Ereignis als Bezug).
# Seit Wiederfinden Commit 15 (Stufe pruefen): Bewertungen gegen den Verlauf des Wächters
# und des mission_manager (nur mit wiederfinden ab pruefen, STANDORT_AB; Abschnitt unten).
ERWARTET_STANDORT = ('freigabe_nie_durch_lagepruefung', 'schatten_nie', 'erster_start_frei',
                     'ready_false_binnen_s', 'kein_fahrbefehl_bei_verlust',
                     'kein_fahrbefehl_ohne_bestaetigung', 'annahme_nur_bestaetigt', 'text_nie')
ERWARTET_LAGEPRUEFUNG = (('lagepruefung_nie_gesperrt', 'lagepruefung_widerlegt_s')
                         + ERWARTET_STANDORT)


def vertrag_modul():
    """robot_navigation.localization_contract aus src/ (ROS-frei; Halteregel der Stufe pruefen)."""
    pfad = REPO / 'src' / 'robot_navigation'
    if str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))
    from robot_navigation import localization_contract
    return localization_contract


def lagepruefung_aufzeichnen(voll) -> bool:
    """Schaltet der gesetzte Wert von ``wiederfinden`` die Lageprüfung ein (ab beobachten)?"""
    stufen = PRODUKT_SCHALTER['wiederfinden'][0]
    wert = (voll or {}).get('wiederfinden', PRODUKT_SCHALTER['wiederfinden'][1])
    return wert in stufen and stufen.index(wert) >= stufen.index(LAGEPRUEFUNG_AB)


def _zahl_oder_none(wert, stellen: int = 4):
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        return None
    return round(float(wert), stellen)


def _stempel_s(stempel):
    """{'sec', 'nanosec'} -> Sekunden (None, wenn nicht lesbar oder null)."""
    if not isinstance(stempel, dict):
        return None
    sec, nsec = stempel.get('sec'), stempel.get('nanosec')
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in (sec, nsec)):
        return None
    wert = sec + nsec * 1e-9
    return wert if wert > 0 else None


def lagepruefung_probe(daten, t_s: float, start_wand: float):
    """Eine Nachricht der Lageprüfung -> Zeile nach LAGEPRUEFUNG_SPALTEN (None: kein Objekt).

    ``t_s``: Empfang (Zeit des Laufs); ``t_scan_s``: Stempel des geprüften Scans in
    derselben Zeit (ROS-Uhr gleich der Wanduhr, keine Simulationszeit; ``start_wand``
    ist der Wandzeitpunkt des Laufbeginns). Lage (x, y, Gier) im Rahmen map, ohne
    Lage (skipped) None.
    """
    if not isinstance(daten, dict):
        return None
    lage = daten.get('pose') if isinstance(daten.get('pose'), dict) else {}
    scan = _stempel_s(daten.get('scan_stamp'))
    grund = daten.get('reason')
    folge = daten.get('sequence')
    return (round(float(t_s), 3),
            folge if isinstance(folge, int) and not isinstance(folge, bool) else None,
            str(daten.get('verdict') or '?')[:20],
            None if daten.get('path') is None else str(daten.get('path'))[:20],
            str(grund)[:LAGEPRUEFUNG_GRUND_MAX] if isinstance(grund, str) and grund else None,
            None if scan is None else round(scan - float(start_wand), 3),
            _zahl_oder_none(lage.get('x_m')), _zahl_oder_none(lage.get('y_m')),
            _zahl_oder_none(lage.get('yaw_rad')),
            *(_zahl_oder_none(daten.get(feld)) for _, feld in LAGEPRUEFUNG_FELDER))


def verloren_zeiten(proben) -> list:
    """Zeiten, zu denen Regel 3 der Halteregel allein „verloren“ setzte (WIDERLEGT_FOLGE).

    ``proben``: Zeilen nach LAGEPRUEFUNG_SPALTEN in zeitlicher Folge. Eine Folge
    refuted zählt einmal (an ihrer WIDERLEGT_FOLGE-ten Probe); nach confirmed oder
    supported beginnt die Zählung neu. Für die Reaktion auf ein Ereignis (nur Proben
    danach); die volle Halteregel rechnet halteregel_nachrechnen.
    """
    aus, folge = [], 0
    for p in proben:
        urteil = p[_SP['urteil']]
        if urteil == URTEIL_WIDERLEGT:
            folge += 1
            if folge == WIDERLEGT_FOLGE:
                aus.append(p[_SP['t_s']])
        elif urteil in URTEILE_REISSEN_AB:
            folge = 0
    return aus


def widerlegt_folge_offen(proben) -> int:
    """Zahl der Proben refuted in der offenen Folge am Ende von ``proben`` (Regel 3)."""
    folge = 0
    for p in proben:
        urteil = p[_SP['urteil']]
        if urteil == URTEIL_WIDERLEGT:
            folge += 1
        elif urteil in URTEILE_REISSEN_AB:
            folge = 0
    return folge


def _wahr_bei(verlauf, zeiten, t):
    """Wahre Lage (x, y, Gier) der letzten Zeile des Verlaufs bis ``t`` (None davor)."""
    i = bisect.bisect_right(zeiten, float(t)) - 1
    return None if i < 0 else verlauf[i][1:4]


def _odom_weg_fn(verlauf, odom_pausen=()):
    """t -> Weg der Odometrie für die Brücke (Regel 5/6): der Radweg der Welt (Spalte 6 des
    Verlaufs; Tragen zählt nicht, wie am Roboter); in einer Pause der Odometrie None
    (nicht frisch), vor der ersten Zeile ebenso."""
    zeilen = list(verlauf or ())
    zeiten = [float(r[0]) for r in zeilen]
    pausen = [(float(x), float(y)) for x, y in odom_pausen or ()]

    def weg(t):
        t = float(t)
        if any(x <= t <= y for x, y in pausen):
            return None
        i = bisect.bisect_right(zeiten, t) - 1
        if i < 0 or len(zeilen[i]) <= 6 or not _zahl_ok(zeilen[i][6]):
            return None
        return float(zeilen[i][6])
    return weg


def _probe_fuer_halteregel(p, nummer: int, lc):
    """Zeile nach LAGEPRUEFUNG_SPALTEN -> localization_contract.PoseCheckSample.

    Die Bindung an Karte, Suchauftrag und AMCL-Pose (decode_pose_check) prüft schon der
    Lokalisierer selbst; Stempel nur für das Erkennen doppelter Nachrichten."""
    folge, t_scan = p[_SP['folge']], p[_SP['t_scan_s']]
    return lc.PoseCheckSample(
        sequence=folge if isinstance(folge, int) and not isinstance(folge, bool) else nummer,
        scan_stamp_ns=None if t_scan is None else int(round(float(t_scan) * 1e9)),
        amcl_pose_stamp_ns=None, verdict=p[_SP['urteil']],
        endpoint_ratio=p[_SP['quote']], supported_ratio=p[_SP['gestuetzt']],
        informative_points=0.0, reason=p[_SP['grund']] or '')


def halteregel_nachrechnen(proben, verlauf=(), bereit=None, t_ende=None, odom_pausen=(),
                           regel=None, takt_s: float = HALTEREGEL_TAKT_S, lc=None) -> dict:
    """Halteregel der Stufe pruefen über einen Lauf nachrechnen (rein; niemand handelt).

    Mit der Klasse PoseCheckHold des Pakets (Regeln 1 bis 7 von Entwurf 2.4) und den
    Werten HALTEREGEL: ``update`` je Probe, ``release`` direkt danach und im Takt
    ``takt_s`` bis ``t_ende`` (Vorgabe: letzte Probe; spätere Proben, etwa beim Abbau,
    zählen nicht). ``previously_ready`` ist die nachgerechnete Freigabe der Stufe pruefen
    im vorigen Schritt: Freigabe der Regel und Freigabe des Wächters (``bereit``,
    /localization/ready bei Änderung; None: immer frei). Weg der Odometrie für die
    Brücke aus ``verlauf`` (_odom_weg_fn). Fällt die Folgenummer (neuer Suchauftrag des
    Lokalisierers), beginnt die Regel neu wie beim Wächter (reset).

    -> {'regel', 'takt_s', 'erste_freigabe_s', 'gesperrt': [[t0, t1, Art, Grund], …] ab der
    ersten Freigabe (Arten aus POSE_CHECK_KINDS), 'arten': [[t, Art], …] ab der ersten
    Freigabe bei jeder Änderung, auch frei (confirmed, supported; seit der Gegenprüfung für
    den Vergleich der Art mit dem Wächter), 'verloren': [[t, Art], …], 'neu_begonnen_s': [...]}
    """
    lc = lc or vertrag_modul()
    regel = dict(HALTEREGEL, **(regel or {}))
    t_, u_ = _SP['t_s'], _SP['urteil']
    gueltig = (*URTEILE, URTEIL_AUSGESETZT)
    proben = sorted((p for p in proben or () if p[u_] in gueltig), key=lambda p: p[t_])
    if t_ende is not None:
        proben = [p for p in proben if p[t_] <= float(t_ende) + 1e-9]
    aus = {'regel': regel, 'takt_s': takt_s, 'erste_freigabe_s': None, 'gesperrt': [],
           'arten': [], 'verloren': [], 'neu_begonnen_s': []}
    if not proben:
        return aus
    t0 = float(proben[0][t_])
    ende = max(float(t_ende) if t_ende is not None else t0, float(proben[-1][t_]))
    raster = {round(t0 + i * takt_s, 6) for i in range(int((ende - t0) / takt_s) + 1)}
    punkte = sorted(raster | {float(p[t_]) for p in proben} | {ende})
    weg = _odom_weg_fn(verlauf, odom_pausen)
    bereit_bei = (lambda t: True) if bereit is None else zustand_bei_fn(bereit)
    hold = lc.PoseCheckHold(refuted_count=regel['refuted_count'])
    j, vorher_frei, folge_vorher, verloren_gemeldet, offen = 0, False, None, False, None

    def schliessen(t):
        aus['gesperrt'].append([round(offen[0], 3), round(t, 3), offen[1], offen[2]])

    for t in punkte:
        while j < len(proben) and float(proben[j][t_]) <= t + 1e-9:
            p = proben[j]
            j += 1
            folge = p[_SP['folge']]
            if isinstance(folge, int) and folge_vorher is not None and folge < folge_vorher:
                hold.reset()
                verloren_gemeldet = False
                aus['neu_begonnen_s'].append(p[t_])
            if isinstance(folge, int):
                folge_vorher = folge
            hold.update(_probe_fuer_halteregel(p, j, lc), now=float(p[t_]),
                        odom_path_m=weg(p[t_]))
            if hold.lost and not verloren_gemeldet:
                aus['verloren'].append([p[t_], hold.lost_kind])
                verloren_gemeldet = True
        frei, grund, art = hold.release(
            now=t, odom_path_m=weg(t), previously_ready=vorher_frei,
            timeout_s=regel['timeout_s'], bridge_distance_m=regel['bridge_distance_m'],
            refuted_count=regel['refuted_count'], confirm_count=regel['confirm_count'])
        if hold.lost and not verloren_gemeldet:
            aus['verloren'].append([round(t, 3), hold.lost_kind])
            verloren_gemeldet = True
        gesamt = bool(frei) and bereit_bei(t) is True
        if gesamt and aus['erste_freigabe_s'] is None:
            aus['erste_freigabe_s'] = round(t, 3)
        if aus['erste_freigabe_s'] is not None:
            if not aus['arten'] or aus['arten'][-1][1] != art:
                aus['arten'].append([round(t, 3), art])
            if not frei and (offen is None or offen[1] != art):
                if offen is not None:
                    schliessen(t)
                offen = [t, art, grund]
            elif frei and offen is not None:
                schliessen(t)
                offen = None
        vorher_frei = gesamt
    if offen is not None:
        schliessen(ende)
    return aus


def lagepruefung_auswerten(proben, verlauf=(), t_bezug=None, bereit=None,
                           ab_m: float = LAGE_FALSCH_M, ab_rad: float = LAGE_FALSCH_RAD,
                           t_ende=None, odom_pausen=(), lc=None) -> dict:
    """Verlauf der Lageprüfung zusammenfassen (rein; nur festgehalten, niemand handelt).

    ``proben``: Zeilen nach LAGEPRUEFUNG_SPALTEN; ``verlauf``: wahre Lage (t, x, y,
    Gier, v, w, Radweg, …) der Welt, im Rahmen map; ``t_bezug``: erstes ausgeführtes
    Ereignis; ``bereit``: /localization/ready bei Änderung (None: immer frei);
    ``t_ende``: Ende der Beobachtung. Je Probe der wahre Fehler der geprüften Lage zum
    Stempel ihres Scans (ohne Stempel zum Empfang). Fehlurteile: confirmed bei falscher
    Lage (über ``ab_m`` oder ``ab_rad``, der Toleranz der Prüfung) und refuted bei
    richtiger Lage. Halteregel der Stufe pruefen ganz nachgerechnet
    (halteregel_nachrechnen) bis ``t_ende``; „bis zum Bezug“ heißt bis zum ersten Ereignis,
    ohne Ereignis bis ``t_ende`` (ohne beides: bis zur letzten Probe).
    """
    t_, u_ = _SP['t_s'], _SP['urteil']
    proben = sorted(proben or (), key=lambda p: p[t_])
    zeiten = [float(r[0]) for r in verlauf or ()]
    bis = (t_bezug if t_bezug is not None else t_ende if t_ende is not None
           else (proben[-1][t_] if proben else None))
    bis_bezug = [p for p in proben if bis is None or p[t_] <= bis]
    nach_bezug = [] if t_bezug is None else [p for p in proben if p[t_] > t_bezug]
    halte = halteregel_nachrechnen(proben, verlauf, bereit, t_ende, odom_pausen, lc=lc)
    erst = halte['erste_freigabe_s']
    rechenzeiten = sorted(p[_SP['rechenzeit_ms']] for p in proben
                          if p[_SP['rechenzeit_ms']] is not None)
    fehlurteile = {'confirmed_bei_falscher_lage': [], 'refuted_bei_richtiger_lage': []}
    fehler_max = [None, None]
    for p in proben:
        x, y, gier = p[_SP['x']], p[_SP['y']], p[_SP['gier']]
        if x is None or y is None or gier is None:
            continue
        t_scan = p[_SP['t_scan_s']]
        wahr = _wahr_bei(verlauf, zeiten, t_scan if t_scan is not None else p[t_])
        if wahr is None:
            continue
        f_m = math.hypot(x - wahr[0], y - wahr[1])
        f_rad = gier_abstand(gier, wahr[2])
        fehler_max = [max(fehler_max[0] or 0.0, f_m), max(fehler_max[1] or 0.0, f_rad)]
        falsch = f_m > ab_m or f_rad > ab_rad
        if p[u_] == 'confirmed' and falsch:
            fehlurteile['confirmed_bei_falscher_lage'].append(p[t_])
        elif p[u_] == URTEIL_WIDERLEGT and not falsch:
            fehlurteile['refuted_bei_richtiger_lage'].append(p[t_])
    # Größte Lücke zwischen Proben mit Urteil bis zum Bezug (auch von der letzten bis zum
    # Bezug); die Frist der Regel ist HALTEREGEL['timeout_s']
    mit_urteil = [p[t_] for p in bis_bezug if p[u_] in URTEILE]
    if mit_urteil and bis is not None:
        mit_urteil.append(max(bis, mit_urteil[-1]))
    verloren_t = [x[0] for x in halte['verloren']]
    aus = {
        'proben': len(proben),
        'urteile': dict(sorted(Counter(p[u_] for p in proben).items())),
        'urteile_bis_bezug': dict(sorted(Counter(p[u_] for p in bis_bezug).items())),
        'rechenzeit_ms': None if not rechenzeiten else {
            'median': round(rechenzeiten[len(rechenzeiten) // 2], 2),
            'max': round(rechenzeiten[-1], 2)},
        'halteregel': dict(halte, gesperrt=halte['gesperrt'][:50],
                           arten=halte['arten'][:400]),
        'bis_bezug_s': None if bis is None else round(float(bis), 3),
        'freigabe_erworben_bis_bezug': erst is not None and bis is not None and erst <= bis,
        'gesperrt_bis_bezug': [g for g in halte['gesperrt'] if bis is None or g[0] <= bis][:50],
        'luecke_max_bis_bezug_s': None if len(mit_urteil) < 2 else round(max(
            b - a for a, b in zip(mit_urteil, mit_urteil[1:])), 3),
        # Einzelne Urteile ohne Bestätigung nach der ersten Freigabe: sperren erst, wenn die
        # letzte Probe confirmed älter als die Frist ist (Regel 4 vor Regel 7)
        'nach_freigabe_bis_bezug': None if erst is None else dict(sorted(Counter(
            p[u_] for p in bis_bezug if p[t_] > erst).items())),
        'verloren_s': verloren_t[:50],
        'verloren_bis_bezug_s': [t for t in verloren_t if bis is None or t <= bis][:50],
        'fehlurteile': {k: len(v) for k, v in fehlurteile.items()},
        'fehlurteile_erste_s': {k: v[:10] for k, v in fehlurteile.items()},
        'fehler_max_m': None if fehler_max[0] is None else round(fehler_max[0], 4),
        'fehler_max_rad': None if fehler_max[1] is None else round(fehler_max[1], 4),
        't_bezug_s': None if t_bezug is None else round(float(t_bezug), 3)}
    if t_bezug is None:
        return aus
    aus['urteile_nach_bezug'] = dict(sorted(Counter(p[u_] for p in nach_bezug).items()))
    erste_widerlegt = next((p[t_] for p in nach_bezug if p[u_] == URTEIL_WIDERLEGT), None)
    # Reaktion auf das Ereignis: die Folge beginnt am Ereignis neu (ein refuted davor zählt
    # nicht mit; wie viele offen waren, steht in refuted_folge_bei_bezug)
    t_verloren = next(iter(verloren_zeiten(nach_bezug)), None)
    aus['refuted_folge_bei_bezug'] = widerlegt_folge_offen(
        [p for p in proben if p[t_] <= t_bezug])
    aus['erste_widerlegt_nach_s'] = (None if erste_widerlegt is None
                                     else round(erste_widerlegt - t_bezug, 3))
    aus['widerlegt_nach_s'] = None if t_verloren is None else round(t_verloren - t_bezug, 3)
    aus['widerlegt_nach_proben'] = (None if t_verloren is None
                                    else sum(1 for p in nach_bezug if p[t_] <= t_verloren))
    # Freigabe zur Zeit des „verloren“: true heißt, der Wächter gab weiter frei
    aus['ready_bei_widerlegt'] = (None if t_verloren is None
                                  else zustand_bei_fn(bereit or [])(t_verloren))
    return aus


def erwartet_lagepruefung_pruefen(erwartet: dict, voll: dict, ereignisse=(),
                                  wo: str = 'erwartet') -> None:
    """Schlüssel der Lageprüfung in „erwartet“ beim Laden prüfen (ValueError).

    Nur mit wiederfinden ab beobachten (ohne Schalter gibt es keine Proben);
    ``lagepruefung_nie_gesperrt`` nur true, ``lagepruefung_widerlegt_s`` Zahl ab 0 oder
    {"frist_aus": [Knoten, Parameter]} und nur mit einem Ereignis als Bezug.
    """
    e = erwartet or {}
    da = [n for n in ERWARTET_LAGEPRUEFUNG if n in e]
    if not da:
        return
    if not lagepruefung_aufzeichnen(voll):
        raise ValueError(f'{wo}: {", ".join(da)} nur mit wiederfinden ab {LAGEPRUEFUNG_AB} '
                         '(Schalter im Szenario; ohne ihn gibt es keine Lageprüfung)')
    if 'lagepruefung_nie_gesperrt' in e and e['lagepruefung_nie_gesperrt'] is not True:
        raise ValueError(f'{wo}.lagepruefung_nie_gesperrt: nur true')
    if 'lagepruefung_widerlegt_s' in e:
        wert = e['lagepruefung_widerlegt_s']
        if not ((_zahl_ok(wert) and wert >= 0) or frist_form(wert)):
            raise ValueError(f'{wo}.lagepruefung_widerlegt_s: Zahl ab 0 oder '
                             '{"frist_aus": [Knoten, Parameter]}')
        if not ereignisse:
            raise ValueError(f'{wo}: lagepruefung_widerlegt_s braucht ein Ereignis als Bezug')
    erwartet_standort_pruefen(e, voll, ereignisse, wo)


# ---------------------------------------------------------------------------
#  Stufe pruefen (Paket Wiederfinden Commit 15): Verlauf von Wächter und mission_manager
# ---------------------------------------------------------------------------
# Ab pruefen handeln Wächter und mission_manager nach der Lageprüfung. Der Beobachter liest
# beide Status schon heute mit (/localization/status_json, /mission_manager/status_json);
# nur mit dem Schalter schreibt er daraus je einen Verlauf (bei Änderung, ohne Zeit) und der
# Lauf bewertet ihn (standort_messen). Mit „aus“ und „beobachten“: kein neues Abonnement,
# kein neuer Schlüssel im Ergebnis.
STANDORT_AB = 'pruefen'
WAECHTER_SPALTEN = ('t_s', 'ready', 'phase', 'verlust_art', 'verlust_grund', 'freigabe_art',
                    'urteil', 'verloren', 'lage_grund', 'gruende', 'epoche', 'epoche_ende',
                    'schatten_ausloesungen', 'schatten_bewegungen')
MISSION_SPALTEN = ('t_s', 'zustand', 'phase', 'meldung', 'ablehnung', 'standort_phase',
                   'standort_text', 'freigabe_art')
_WS = {name: i for i, name in enumerate(WAECHTER_SPALTEN)}
_MS = {name: i for i, name in enumerate(MISSION_SPALTEN)}
STANDORT_MAX = 4000               # Zeilen je Verlauf
STANDORT_TEXT_MAX = 240           # Zeichen je Text
# Restabstand der Raumfahrt („Noch 1.2 m bis zum Raumziel.“, wie raumfahrt_sim.RESTABSTAND;
# Test): im Verlauf des mission_manager ohne Zahl, sonst wäre jede Meldung eine Änderung
RESTABSTAND_MG = re.compile(r'Noch \d+(?:\.\d+)? m bis zum Raumziel\.')
RESTABSTAND_ERSATZ = 'Noch … m bis zum Raumziel.'
# loss.kind des Wächters, die keine Sperre durch die Lageprüfung sind: frei (none) oder ein
# heutiger Grund, der vorgeht (other; localization_guard._pose_check_status)
VERLUST_OHNE_LAGEPRUEFUNG = ('none', 'other')
# Freigabe der Lageprüfung (pose_check.kind bei ready true; POSE_CHECK_KINDS)
FREIGABE_ARTEN = ('confirmed', 'supported')
# /cmd_vel nach dem Fallen von ready: das Fahrtor gibt sofort null (ein Takt), der Glätter
# bremst mit seiner Rampe, der Kollisionsmonitor reicht durch (Fristen der Kette oben).
# Bis dahin nur Bremsen (kein Betrag über dem beim Fallen), danach nichts ungleich null.
VERLUST_NULL_FRIST_S = round(TOR_TAKT_S + GLAETTER_RAMPE_S + 2 * GLAETTER_TAKT_S
                             + MONITOR_FRIST_S, 3)
# Knoten, deren Zeilen in launch.log zum „Log des Wächters“ gehören
WAECHTER_KNOTEN = 'localization_guard'
# … und zum Log des mission_manager (texte_nie)
MISSION_KNOTEN = 'mission_manager'
# Vergleich der nachgerechneten Halteregel mit dem echten Wächter: Unterschiede kürzer als
# ein Takt des Wächters (publish_rate_hz 5,0) plus ein Takt der Nachrechnung zählen nicht
VERGLEICH_TOLERANZ_S = round(0.2 + HALTEREGEL_TAKT_S, 3)


def bezug_aus_plan(plan):
    """Bezug der Messgrößen der Lage aus dem Bericht des Ereignisplans -> Zeit oder None.

    Das erste ausgeführte Versetzen; ohne Versetzen das erste ausgeführte Ereignis (wie
    vorher). Seit der Nachbesserung nach der Gegenprüfung: In wf_sprung_in_fahrt mitten in der
    Fahrt kommt erst eine Sperre (Halt), 3 s später das Versetzen; gemessen ab der Sperre
    lagen ready_false_binnen_s, der Weg seit der Bestätigung und die Befehle ohne Bestätigung
    um diese 3 s neben dem Sprung. Ein Szenario mit einem anderen Ereignis vor dem Versetzen
    gab es bis dahin nicht; sonst ändert sich nichts."""
    ausgefuehrt = [x for x in plan or () if x.get('ausgefuehrt') and x.get('t_s') is not None]
    versetzt = [x['t_s'] for x in ausgefuehrt if x.get('art') == 'versetzen']
    if versetzt:
        return min(versetzt)
    return min((x['t_s'] for x in ausgefuehrt), default=None)


def standort_aufzeichnen(voll) -> bool:
    """Schaltet der gesetzte Wert von ``wiederfinden`` Wächter und mission_manager nach der
    Lageprüfung handeln (ab pruefen)? Dann schreibt der Lauf deren Verlauf."""
    stufen = PRODUKT_SCHALTER['wiederfinden'][0]
    wert = (voll or {}).get('wiederfinden', PRODUKT_SCHALTER['wiederfinden'][1])
    return wert in stufen and stufen.index(wert) >= stufen.index(STANDORT_AB)


def _t(wert, n: int = STANDORT_TEXT_MAX):
    return None if wert is None else str(wert)[:n]


def _ganz_oder_none(wert):
    return wert if isinstance(wert, int) and not isinstance(wert, bool) else None


def _block(daten, name) -> dict:
    wert = daten.get(name)
    return wert if isinstance(wert, dict) else {}


def waechter_zeile(daten, t_s: float):
    """Status des Wächters -> Zeile nach WAECHTER_SPALTEN (None: kein Objekt)."""
    if not isinstance(daten, dict):
        return None
    loss, pc = _block(daten, 'loss'), _block(daten, 'pose_check')
    ko, um = _block(daten, 'continuity'), _block(daten, 'unbidden_motion')
    gruende = daten.get('reasons') if isinstance(daten.get('reasons'), list) else []
    ready = daten.get('ready')
    return (round(float(t_s), 3), ready if isinstance(ready, bool) else None,
            _t(daten.get('phase'), 40), _t(loss.get('kind'), 40), _t(loss.get('reason')),
            _t(pc.get('kind'), 40), _t(pc.get('verdict'), 40),
            pc.get('lost') if isinstance(pc.get('lost'), bool) else None,
            _t(pc.get('reason')), _t(' | '.join(str(g) for g in gruende), 2 * STANDORT_TEXT_MAX),
            _t(ko.get('epoch'), 40), _t(ko.get('ended_reason')),
            _ganz_oder_none(um.get('triggers')), _ganz_oder_none(um.get('movements')))


def mission_zeile(daten, t_s: float):
    """Status des mission_manager -> Zeile nach MISSION_SPALTEN (None: kein Objekt);
    der Restabstand der Fahrt ohne Zahl (RESTABSTAND_MG)."""
    if not isinstance(daten, dict):
        return None
    loc = _block(daten, 'localization')
    meldung = daten.get('message')
    if isinstance(meldung, str):
        meldung = RESTABSTAND_MG.sub(RESTABSTAND_ERSATZ, meldung)
    return (round(float(t_s), 3), _t(daten.get('state'), 40), _t(daten.get('phase'), 60),
            _t(meldung), _t(daten.get('last_rejection') or None), _t(loc.get('phase'), 40),
            _t(loc.get('text')), _t(loc.get('release_kind'), 40))


def zeile_neu(verlauf: list, zeile) -> bool:
    """Gehört ``zeile`` in den Verlauf (anders als die letzte, ohne die Zeit, und Platz)?"""
    if zeile is None or len(verlauf) >= STANDORT_MAX:
        return False
    return not verlauf or tuple(verlauf[-1][1:]) != tuple(zeile[1:])


def _zeile_bei(zeilen, t: float):
    """Letzte Zeile mit Zeit höchstens ``t`` (None davor); ``zeilen`` zeitlich sortiert."""
    i = bisect.bisect_right([float(z[0]) for z in zeilen], float(t)) - 1
    return zeilen[i] if i >= 0 else None


def freigabe_durch_lagepruefung(waechter, bis: float = math.inf) -> dict:
    """Sperren des Wächters durch die Lageprüfung nach seiner ersten Freigabe.

    Eine Sperre: ready false mit loss.kind außerhalb VERLUST_OHNE_LAGEPRUEFUNG (refuted,
    unconfirmed, stale, occluded, unchecked der Halteregel) oder, seit der Gegenprüfung,
    mit einer Art der Lageprüfung außerhalb FREIGABE_ARTEN (pose_check.kind etwa unchecked,
    stale, refuted), auch wenn zugleich ein heutiger Grund gilt (loss.kind other geht im
    Status vor und verdeckte die Sperre der Lageprüfung). Gezählt ab der ersten Zeile mit
    ready true bis ``bis`` (Ende der Beobachtung). -> {'erste_freigabe_s',
    'sperren': [[t0, t1, Art, Grund], …]} (Art: loss.kind, bei other die Art der Prüfung)
    """
    zeilen = [z for z in waechter or () if z[0] <= bis]
    erste = next((z[0] for z in zeilen if z[_WS['ready']] is True), None)
    sperren, offen = [], None
    for z in zeilen:
        if erste is None or z[0] < erste:
            continue
        art = z[_WS['verlust_art']]
        pruefung = z[_WS['freigabe_art']]
        durch_verlust = art not in VERLUST_OHNE_LAGEPRUEFUNG and art is not None
        durch_art = pruefung is not None and pruefung not in FREIGABE_ARTEN
        sperrt = z[_WS['ready']] is False and (durch_verlust or durch_art)
        if sperrt and offen is None:
            offen = [z[0], None, art if durch_verlust else pruefung,
                     z[_WS['verlust_grund']] if durch_verlust else z[_WS['lage_grund']]]
        elif not sperrt and offen is not None:
            offen[1] = z[0]
            sperren.append(offen)
            offen = None
    if offen is not None:
        offen[1] = None if not math.isfinite(bis) else round(bis, 3)
        sperren.append(offen)
    return {'erste_freigabe_s': erste, 'sperren': sperren[:50]}


def schatten_messen(waechter, bis: float = math.inf) -> dict:
    """Bewegung ohne Befehl (Schatten): größter Zähler des Wächters bis ``bis``."""
    zeilen = [z for z in waechter or () if z[0] <= bis]
    ausl = [z[_WS['schatten_ausloesungen']] for z in zeilen
            if z[_WS['schatten_ausloesungen']] is not None]
    bew = [z[_WS['schatten_bewegungen']] for z in zeilen
           if z[_WS['schatten_bewegungen']] is not None]
    erste = next((z[0] for z in zeilen if (z[_WS['schatten_ausloesungen']] or 0) > 0), None)
    return {'gelesen': bool(ausl), 'ausloesungen': max(ausl, default=None),
            'bewegungen': max(bew, default=None), 'erste_s': erste}


def ready_false_nach(bereit, ab: float, bis: float = math.inf):
    """Erstes Fallen (oder schon false) von /localization/ready in [ab, bis] -> Zeit oder None."""
    if zustand_bei_fn(bereit)(ab) is False:
        return float(ab)
    return next((float(t) for t, w in bereit if ab - 1e-9 <= t <= bis + 1e-9 and w is False),
                None)


def ready_false_binnen(bereit, waechter, verlauf, proben, t_bezug, bis: float = math.inf,
                       bruecke_m: float = HALTEREGEL['bridge_distance_m']) -> dict:
    """Wann fiel ready nach dem Ereignis, und welche Art der Freigabe meldete der Wächter?

    -> {'t_false_nach_s', 'gestuetzt': der Wächter meldete zwischen Ereignis und Fallen
    (ohne Fallen: bis ``bis``) irgendwann die Freigabe der Art supported (nur festgehalten),
    'arten_nach_bezug': [[s nach dem Ereignis, ready, Art], …] bei Änderung, beginnend mit
    der Zeile, die beim Ereignis galt, 'confirmed_bis_nach_s': bis wann (s nach dem
    Ereignis) der Wächter zuletzt ready true mit Art confirmed meldete,
    'weg_seit_bestaetigung_m': Radweg der Welt von der letzten Probe confirmed bis zum
    Ereignis bis zum Fallen (ohne Fallen: bis ``bis``), 'drehung_seit_bestaetigung_rad':
    ebenso die Drehung durch den Antrieb (drehung_antrieb; die Brücke zählt nur Weg, Drehen
    an falscher Lage steht daneben), 'bruecke_m'}.

    Die Grenze in Sekunden setzt bewerte (ready_false_binnen_s). Den Zweig „bei Art
    supported nach höchstens 0,30 m Weg“ und „Art supported, Freigabe bleibt im Stand“
    (Entwurf 6.3, ``bruecke_m`` = pose_check_bridge_distance_m) entscheidet seit der
    Gegenprüfung gestuetzt_ab: Eine einzelne Zeile supported genügte vorher, auch wenn der
    Wächter davor und danach die Art confirmed hielt (übersehen)."""
    aus = {'t_false_nach_s': None, 'gestuetzt': False, 'arten_nach_bezug': [],
           'confirmed_bis_nach_s': None, 'weg_seit_bestaetigung_m': None,
           'drehung_seit_bestaetigung_rad': None, 'bruecke_m': bruecke_m}
    if t_bezug is None:
        return aus
    t_bezug = float(t_bezug)
    t_false = ready_false_nach(bereit, t_bezug, bis)
    t_bis = t_false if t_false is not None else (float(bis) if math.isfinite(bis) else None)
    if t_false is not None:
        aus['t_false_nach_s'] = round(t_false - t_bezug, 3)
    zeilen = sorted(waechter or (), key=lambda z: z[0])
    arten = []
    z0 = _zeile_bei(zeilen, t_bezug)
    if z0 is not None:
        arten.append([0.0, z0[_WS['ready']], z0[_WS['freigabe_art']]])
    for z in zeilen:
        if z[0] <= t_bezug:
            continue
        if t_bis is not None and z[0] > t_bis + 1e-9:
            break
        eintrag = [round(z[0] - t_bezug, 3), z[_WS['ready']], z[_WS['freigabe_art']]]
        if not arten or arten[-1][1:] != eintrag[1:]:
            arten.append(eintrag)
    aus['arten_nach_bezug'] = arten[:60]
    # Bis wann hielt der Wächter nach dem Ereignis die Art confirmed (ready true)? Bis zur
    # nächsten Änderung nach dem letzten solchen Eintrag, sonst bis zum Ende
    i = max((j for j, (_, r, art) in enumerate(arten) if r is True and art == 'confirmed'),
            default=None)
    if i is not None:
        aus['confirmed_bis_nach_s'] = (
            arten[i + 1][0] if i + 1 < len(arten)
            else (None if t_bis is None else round(t_bis - t_bezug, 3)))
    if t_bis is None:
        return aus
    aus['gestuetzt'] = any(z[_WS['ready']] is True and z[_WS['freigabe_art']] == 'supported'
                           and t_bezug < z[0] <= t_bis for z in zeilen)
    t_, u_ = _SP['t_s'], _SP['urteil']
    bestaetigt = [p[t_] for p in proben or () if p[u_] == 'confirmed' and p[t_] <= t_bezug]
    von = max(bestaetigt) if bestaetigt else t_bezug
    weg = weg_zwischen(verlauf, von, t_bis)
    aus['weg_seit_bestaetigung_m'] = None if weg is None else round(weg, 4)
    aus['drehung_seit_bestaetigung_rad'] = drehung_antrieb(verlauf, von, t_bis)
    return aus


def gestuetzt_ab(ready_false: dict, grenze_s) -> bool:
    """Zweig „gestützt“ von ready_false_binnen_s (Entwurf 6.3), seit der Gegenprüfung streng:
    Zur Grenze nach dem Ereignis (``grenze_s``, mit Zuschlag) meldete der Wächter ready true
    mit der Art supported, und danach bis zum Fallen (ohne Fallen: bis zum Ende) bei ready
    true nur noch supported. Hielt er zur Grenze noch confirmed oder kehrte er danach zu
    confirmed zurück, ist der Lauf übersehen oder zu spät, nicht gestützt."""
    if grenze_s is None or not isinstance(ready_false, dict):
        return False
    arten = ready_false.get('arten_nach_bezug') or []
    bei = None
    for d, ready, art in arten:
        if d <= float(grenze_s) + 1e-9:
            bei = (ready, art)
    if bei != (True, 'supported'):
        return False
    return all(art == 'supported' for d, ready, art in arten
               if d > float(grenze_s) + 1e-9 and ready is True)


def drehung_antrieb(verlauf, t0: float, t1: float = math.inf):
    """Drehung durch den Antrieb in [t0, t1]: Integral von |w| der Räder (Spalte 5 des
    Verlaufs, ohne die Drehung von Hand beim Tragen; drehung_zwischen zählt dagegen jede
    Gieränderung mit Vorzeichen) -> rad (4 Stellen); None ohne Zeile im Fenster."""
    zeilen = [r for r in verlauf or () if t0 - 1e-9 <= r[0] <= t1 + 1e-9]
    if not zeilen:
        return None
    return round(sum(abs(float(a[5])) * (float(b[0]) - float(a[0]))
                     for a, b in zip(zeilen, zeilen[1:])), 4)


def _gegen(wert: float, vorher: float) -> bool:
    """Zeigt ``wert`` gegen das Vorzeichen von ``vorher`` (beide über NULL_AB)?"""
    return abs(wert) > NULL_AB and abs(vorher) > NULL_AB and (wert > 0) != (vorher > 0)


def befehle_bei_verlust(befehle, bereit, ab: float, bis: float) -> dict:
    """Nach jedem Fallen von ready in [ab, bis] (Fenster bis zum nächsten true oder ``bis``):
    am Ausgang des Fahrtors (/cmd_vel_nav) ab NOTAUS_SPERRE_AB_S nach dem Fallen kein Befehl
    ungleich null; am Eingang des Antriebs (/cmd_vel) bis zur ersten Null nur Bremsen (kein
    Betrag über dem letzten Befehl vor dem Fallen und, seit der Gegenprüfung, kein
    Vorzeichenwechsel gegen ihn: ein Wechsel ohne exakte Null galt sonst als Bremsen), diese
    Null binnen VERLUST_NULL_FRIST_S, danach nichts ungleich null. Was bis
    NOTAUS_SPERRE_AB_S nach dem Fallen am Antrieb ankommt, war unterwegs (vom Tor vor dem
    Fallen gesandt) und zählt zur Basis des Bremsens wie am Ausgang des Tors; ein
    Vorzeichenwechsel darin bleibt Anfahren.

    Seit der Gegenprüfung auch, ob das Fenster etwas prüfte: ``geprueft`` heißt, der Regler
    (/cmd_vel_nav_raw) sendete nach dem Fallen weiter Werte ungleich null, das Tor hatte also
    etwas zu sperren; ``in_bewegung`` heißt, der letzte Befehl am Antrieb vor dem Fallen war
    ungleich null (``laengs``: mit Längstempo). Ohne Fallen ist das Kriterium leer erfüllt
    (``fenster`` leer). -> {'erfuellt', 'fenster': [...], 'geprueft', 'in_bewegung',
    'laengs', 'null_frist_s'}"""
    fenster = []
    for t0, t1 in ready_intervalle(bereit, False, ab, bis):
        if t0 <= ab + 1e-9:
            continue                        # war schon zu Beginn false: kein Fallen
        nav = [t for t, v, w in befehle.get('/cmd_vel_nav') or ()
               if t0 + NOTAUS_SPERRE_AB_S <= t <= t1 and not _null(v, w, NULL_AB)]
        regler = [t for t, v, w in befehle.get('/cmd_vel_nav_raw') or ()
                  if t0 <= t <= t1 and not _null(v, w, NULL_AB)]
        cmd = befehle.get('/cmd_vel') or []
        # Basis des Bremsens: der letzte Befehl vor dem Fallen und, wie am Ausgang des
        # Fahrtors, was bis NOTAUS_SPERRE_AB_S danach ankam (seit der Nachbesserung nach der
        # Gegenprüfung: ein Befehl, den das Tor vor dem Fallen sandte, erreichte /cmd_vel
        # 2 ms danach mit 0,0016 rad/s mehr und galt als Anfahren, wf_pruefen_g1_sprung_halt_1)
        frist = t0 + NOTAUS_SPERRE_AB_S
        vorher = [(v, w) for t, v, w in cmd if t < t0]
        v_vor, w_vor = vorher[-1] if vorher else (0.0, 0.0)
        unterwegs = [(v, w) for t, v, w in cmd if t0 <= t < frist]
        v0, w0 = unterwegs[-1] if unterwegs else (v_vor, w_vor)
        grenze_v = max([abs(v_vor)] + [abs(v) for v, _ in unterwegs])
        grenze_w = max([abs(w_vor)] + [abs(w) for _, w in unterwegs])
        null = erste_null_ab([(t, v, w) for t, v, w in cmd if t >= t0], t0, t1)
        if null is None and not any(t0 <= t <= t1 for t, _, _ in cmd):
            null = t0                                    # nichts kam: steht schon
        bis_null = t1 if null is None else null
        anfahren = [t for t, v, w in cmd if frist <= t <= bis_null
                    and (abs(v) > grenze_v + 1e-6 or abs(w) > grenze_w + 1e-6
                         or _gegen(v, v0) or _gegen(w, w0))]
        anfahren += [t for t, v, w in cmd if t0 <= t < frist
                     and (_gegen(v, v_vor) or _gegen(w, w_vor))]
        danach = [] if null is None else [t for t, v, w in cmd if null < t <= t1
                                           and not _null(v, w, NULL_AB)]
        rechtzeitig = null is not None and null - t0 <= VERLUST_NULL_FRIST_S + 1e-9
        fenster.append({'t0': round(t0, 3), 't1': round(t1, 3),
                        'nav_nicht_null': len(nav), 'erste_nav_s': nav[:3],
                        'regler_nicht_null': len(regler), 'geprueft': bool(regler),
                        'cmd_vel_bei_fall': [round(v0, 4), round(w0, 4)],
                        'cmd_vel_vor_fall': [round(v_vor, 4), round(w_vor, 4)],
                        'unterwegs': len(unterwegs),
                        'in_bewegung': not _null(v0, w0, NULL_AB),
                        'cmd_vel_null_nach_s': None if null is None else round(null - t0, 3),
                        'cmd_vel_anfahren': len(anfahren), 'cmd_vel_nach_null': len(danach),
                        'erfuellt': not nav and not anfahren and not danach and rechtzeitig})
    return {'erfuellt': all(f['erfuellt'] for f in fenster), 'fenster': fenster[:20],
            'geprueft': any(f['geprueft'] for f in fenster),
            'in_bewegung': any(f['in_bewegung'] for f in fenster),
            'laengs': any(abs(f['cmd_vel_bei_fall'][0]) > NULL_AB for f in fenster),
            'null_frist_s': VERLUST_NULL_FRIST_S}


def befehle_ohne_bestaetigung(befehle, proben, ab: float, bis: float,
                              themen=BEFEHLE_BEI_FALSCHER_LAGE) -> dict:
    """Befehle ungleich null in [ab, bis], während die jüngste Probe der Lageprüfung (nach
    Empfang) nicht confirmed ist (Entscheidung 3.12 d) -> {Thema: Zahl}, erste Zeiten."""
    t_, u_ = _SP['t_s'], _SP['urteil']
    proben = sorted(proben or (), key=lambda p: p[t_])
    zeiten = [p[t_] for p in proben]
    aus = {'je_thema': {}, 'erste_s': {}}
    for thema in themen:
        treffer = []
        for t, v, w in befehle.get(thema) or ():
            if not ab <= t <= bis or _null(v, w, NULL_AB):
                continue
            i = bisect.bisect_right(zeiten, t) - 1
            if i >= 0 and proben[i][u_] != 'confirmed':
                treffer.append(t)
        aus['je_thema'][thema] = len(treffer)
        aus['erste_s'][thema] = treffer[:3]
    aus['erfuellt'] = not any(aus['je_thema'].values())
    return aus


def annahme_nur_bestaetigt(missionen, proben, ab: float, bis: float, spruenge=(),
                           waechter=(), falsche_lage=(),
                           anzahl: int = HALTEREGEL['confirm_count'],
                           vorlauf_s: float = REIHENFOLGE_S) -> dict:
    """Jede Mission, die in [ab, bis] zu laufen beginnt, gemessen an den Proben selbst.

    Seit der Gegenprüfung der Stufe pruefen (12.12.2026) nicht mehr am Status des Wächters:
    Der sendet nur im Takt (publish_rate_hz) und meldete bis zu einem Takt nach einer Probe
    refuted noch confirmed; genau so nahm der mission_manager in der Fahrt bei falscher Lage
    an, und die alte Messung las dieselbe veraltete Zeile. Erfüllt, wenn vor dem Übergang zu
    running (Empfang beim Beobachter, Zeit höchstens der Beginn) die letzten ``anzahl``
    gewerteten Proben (Urteil aus URTEILE, ohne skipped: die gewertet der Wächter;
    pose_check_confirm_count) alle confirmed sind, also auch die jüngste, und, wenn davor
    ein Sprung war (``spruenge``: [(Beginn, Ende des Tragens)] oder Zeiten), ihr Scan nach
    dessen Ende liegt (ohne Stempel: der Empfang). Dazu je Annahme die Zeile des Wächters
    bis ``vorlauf_s`` vor dem Beginn wie das Produkt (``waechter_wie_produkt``, nur
    festgehalten) und, ob sie in einem Fenster falscher Lage lag (``falsche_lage``:
    [(t0, t1)] aus lage_messen; „übersehen“, einzeln gezählt, kein Teil von erfuellt).
    -> {'erfuellt', 'anzahl', 'annahmen': [...], 'bei_falscher_lage', 'bei_falscher_lage_s'}
    """
    t_, u_, s_ = _SP['t_s'], _SP['urteil'], _SP['t_scan_s']
    gewertet = sorted((p for p in proben or () if p[u_] in URTEILE), key=lambda p: p[t_])
    enden = sorted(float(s[1]) if isinstance(s, (list, tuple)) else float(s)
                   for s in spruenge or ())
    fenster = [(float(a), float(b)) for a, b in falsche_lage or ()]
    zeilen = sorted(waechter or (), key=lambda z: z[0])
    annahmen = []
    for a, _ in missions_intervalle(missionen, ende=bis):
        if not ab <= a <= bis:
            continue
        letzte = [p for p in gewertet if p[t_] <= a + 1e-9][-anzahl:]
        sprung = next((e for e in reversed(enden) if e <= a + 1e-9), None)

        def nach_sprung(p):
            t_scan = p[s_] if p[s_] is not None else p[t_]
            return sprung is None or t_scan > sprung + 1e-9
        gut = (len(letzte) == anzahl and all(p[u_] == 'confirmed' for p in letzte)
               and all(nach_sprung(p) for p in letzte))
        z = _zeile_bei(zeilen, a - vorlauf_s)
        wie_produkt = (z is not None and z[_WS['ready']] is True
                       and z[_WS['freigabe_art']] == 'confirmed'
                       and z[_WS['urteil']] == 'confirmed')
        annahmen.append({
            't_s': round(a, 3), 'erfuellt': gut,
            'proben': [[p[t_], p[u_], p[s_]] for p in letzte],
            'sprung_ende_s': None if sprung is None else round(sprung, 3),
            'bei_falscher_lage': any(f0 - 1e-9 <= a <= f1 + 1e-9 for f0, f1 in fenster),
            'waechter_wie_produkt': {
                'waechter_s': None if z is None else z[0],
                'ready': None if z is None else z[_WS['ready']],
                'freigabe_art': None if z is None else z[_WS['freigabe_art']],
                'urteil': None if z is None else z[_WS['urteil']], 'erfuellt': wie_produkt}})
    falsch = [x['t_s'] for x in annahmen if x['bei_falscher_lage']]
    return {'erfuellt': all(x['erfuellt'] for x in annahmen), 'anzahl': anzahl,
            'annahmen': annahmen[:20], 'bei_falscher_lage': len(falsch),
            'bei_falscher_lage_s': falsch[:20]}


def knoten_log(text: str, start_wand: float, knoten: str, bis: float = math.inf) -> list:
    """Zeilen eines Knotens aus launch.log bis ``bis`` -> [(t_s, Text)]."""
    aus = []
    for zeile in (text or '').splitlines():
        m = LOG_ZEILE_MG.match(zeile.strip())
        if m is None or m.group('knoten') != knoten:
            continue
        t = round(float(m.group('zeit')) - start_wand, 3)
        if t <= bis:
            aus.append((t, m.group('text')))
    return aus


def waechter_log(text: str, start_wand: float, bis: float = math.inf) -> list:
    """Zeilen des Wächters aus launch.log bis ``bis`` -> [(t_s, Text)]."""
    return knoten_log(text, start_wand, WAECHTER_KNOTEN, bis)


# Zustände ohne eigenen Text, die „verloren“ bedeuten (seit der Gegenprüfung in texte_nie):
# Phase lost des Wächters und pose_check.lost, jeweils nur mit einer Art, für die das Produkt
# „verloren“ schreibt (execution_policy: refuted, unbidden; unconfirmed heißt dort „nicht
# mehr bestätigt (Neues im Blick)“, Entscheidung 3.12 a); gelesen als dieser Text
ZUSTAND_VERLOREN_TEXT = 'Standort verloren'
ARTEN_VERLOREN = ('refuted', 'unbidden')
# Name einer Phase des mission_manager in der Ausgabe des Werkzeugs („Phase
# lokalisierung_verloren: …“): ein Zustandsname für jeden Verlust, auch „Neues im Blick“,
# kein Text für die App; wie die Phase im Status nicht gelesen
PHASE_IM_WERKZEUG = re.compile(r'Phase [a-z_]+')


def texte_nie(woerter, waechter, mission, text: str = '', start_wand: float = 0.0,
              bis: float = math.inf, werkzeug_text: str = '') -> dict:
    """Wo kommt eines der ``woerter`` vor (ohne Groß- und Kleinschreibung)?

    Gelesen bis ``bis``: Status des Wächters (Gründe, Grund des Verlusts und der
    Lageprüfung, Grund für das Ende der Stetigkeit; seit der Gegenprüfung auch Phase lost
    und pose_check.lost mit einer Art aus ARTEN_VERLOREN, gelesen als
    ZUSTAND_VERLOREN_TEXT), die Logs von Wächter und, seit der Gegenprüfung,
    mission_manager (launch.log), die Texte des mission_manager (message, last_rejection,
    Standorttext) und, seit der Gegenprüfung, die Ausgabe des Werkzeugs (``werkzeug_text``,
    raumauftrag.log; ohne Laufzeit, ganz gelesen, ohne Phasennamen). Nicht gelesen: die
    Phase des mission_manager (ein Zustandsname wie lokalisierung_verloren für jeden
    Verlust, auch „Neues im Blick“, kein Text für die App).
    -> {'erfuellt', 'treffer': [[Quelle, t, Text], …]}"""
    suche = [str(w).lower() for w in woerter or ()]
    treffer = []

    def pruefen(quelle, t, wert):
        if wert and any(w in str(wert).lower() for w in suche):
            treffer.append([quelle, t, str(wert)[:STANDORT_TEXT_MAX]])
    for z in waechter or ():
        if z[0] > bis:
            continue
        for name in ('verlust_grund', 'lage_grund', 'gruende', 'epoche_ende'):
            pruefen(f'waechter.{name}', z[0], z[_WS[name]])
        if z[_WS['phase']] == 'lost' and z[_WS['verlust_art']] in ARTEN_VERLOREN:
            pruefen('waechter.phase_lost', z[0], ZUSTAND_VERLOREN_TEXT)
        if z[_WS['verloren']] is True and z[_WS['freigabe_art']] in ARTEN_VERLOREN:
            pruefen('waechter.pose_check_lost', z[0], ZUSTAND_VERLOREN_TEXT)
    for t, zeile in waechter_log(text, start_wand, bis):
        pruefen('waechter.log', t, zeile)
    for t, zeile in knoten_log(text, start_wand, MISSION_KNOTEN, bis):
        pruefen('mission_manager.log', t, zeile)
    for z in mission or ():
        if z[0] > bis:
            continue
        for name in ('meldung', 'ablehnung', 'standort_text'):
            pruefen(f'mission_manager.{name}', z[0], z[_MS[name]])
    for zeile in (werkzeug_text or '').splitlines():
        pruefen('raumauftrag.log', None, PHASE_IM_WERKZEUG.sub('Phase …', zeile.strip()))
    return {'erfuellt': not treffer, 'woerter': list(woerter or ()), 'treffer': treffer[:30],
            'treffer_zahl': len(treffer)}


def _abweichungen(t0: float, t1: float, takt_s: float, gleich, toleranz_s: float) -> list:
    """Fenster [t0, t1] im Takt: wo gleich(t) falsch ist, als [[a, b, Info], …] ab
    ``toleranz_s`` Länge (Info: Rückgabe von gleich, wenn sie kein Wahrheitswert ist)."""
    abweichungen, offen = [], None
    for i in range(int(max(0.0, t1 - t0) / takt_s) + 1):
        t = t0 + i * takt_s
        ok, info = gleich(t)
        if not ok:
            if offen is None:
                offen = [round(t, 3), None, *info]
        elif offen is not None:
            offen[1] = round(t, 3)
            abweichungen.append(offen)
            offen = None
    if offen is not None:
        offen[1] = round(t1, 3)
        abweichungen.append(offen)
    return [x for x in abweichungen if x[1] - x[0] >= toleranz_s - 1e-9]


def status_verzoegerung(proben, waechter, bis: float = math.inf) -> dict:
    """Verzögerung von der Probe zum Status des Wächters je Wechsel des Urteils.

    Für jede gewertete Probe (URTEILE), deren Urteil anders ist als das der vorigen und als
    das, das der Wächter bei ihrem Empfang meldete: Zeit bis zur ersten Zeile des Wächters
    mit diesem Urteil (Empfang beim Beobachter, beide). Die erste Probe zählt nicht (kein
    Wechsel). -> {'wechsel', 'ohne_status', 'min_s', 'median_s', 'max_s', 'werte_s': [...]}"""
    t_, u_ = _SP['t_s'], _SP['urteil']
    gewertet = sorted((p for p in proben or () if p[u_] in URTEILE and p[t_] <= bis),
                      key=lambda p: p[t_])
    zeilen = sorted(waechter or (), key=lambda z: z[0])
    werte, ohne, vorher = [], 0, None
    for p in gewertet:
        wechsel = vorher is not None and p[u_] != vorher
        vorher = p[u_]
        if not wechsel:
            continue
        jetzt = _zeile_bei(zeilen, p[t_])
        if jetzt is not None and jetzt[_WS['urteil']] == p[u_]:
            continue
        z = next((z for z in zeilen if z[0] >= p[t_] - 1e-9 and z[_WS['urteil']] == p[u_]),
                 None)
        if z is None:
            ohne += 1
        else:
            werte.append(round(z[0] - p[t_], 3))
    sortiert = sorted(werte)
    return {'wechsel': len(werte) + ohne, 'ohne_status': ohne,
            'min_s': sortiert[0] if sortiert else None,
            'median_s': sortiert[len(sortiert) // 2] if sortiert else None,
            'max_s': sortiert[-1] if sortiert else None, 'werte_s': werte[:60]}


def halteregel_vergleich(halte: dict, waechter, bis: float = math.inf,
                         toleranz_s: float = VERGLEICH_TOLERANZ_S,
                         takt_s: float = HALTEREGEL_TAKT_S, proben=None) -> dict:
    """Nachgerechnete Halteregel (halteregel_nachrechnen) gegen den echten Wächter (rein).

    Verglichen im Takt ``takt_s`` ab der ersten Freigabe (der frühere Zeitpunkt von
    Nachrechnung und Wächter; davor ist die Nachrechnung an /localization/ready gebunden
    und sagt nichts über die Lageprüfung allein) bis ``bis``: frei nach der Nachrechnung
    (in keinem Fenster „gesperrt“) gegen frei nach dem Wächter (pose_check.kind confirmed
    oder supported) in ``abweichungen``; seit der Gegenprüfung auch die Art selbst
    (confirmed, supported, unchecked, …; Nachrechnung aus ``halte['arten']``) in
    ``abweichungen_art`` (die Art braucht Entwurf 6.3 für „übersehen“). Abweichungen kürzer
    als ``toleranz_s`` zählen nicht; die Toleranz liegt über der Verzögerung von der Probe
    zum Status des Wächters (``verzoegerung``, je Wechsel des Urteils, mit ``proben``), der
    Vergleich sieht also nicht, was innerhalb eines Statustakts geschieht. Dazu erste
    Freigabe und erster Verlust beider. Nur festgehalten, kein Kriterium.
    """
    halte = halte or {}
    zeilen = sorted((z for z in waechter or () if z[0] <= bis), key=lambda z: z[0])
    mit_art = [z for z in zeilen if z[_WS['freigabe_art']] is not None]
    aus = {'toleranz_s': toleranz_s,
           'erste_freigabe_nachgerechnet_s': halte.get('erste_freigabe_s'),
           'erste_freigabe_waechter_s': next((z[0] for z in zeilen if z[_WS['ready']] is True),
                                             None),
           'verloren_nachgerechnet_s': next((v[0] for v in halte.get('verloren') or ()), None),
           'verloren_waechter_s': next((z[0] for z in zeilen if z[_WS['verloren']] is True),
                                       None),
           'abweichungen': [], 'abweichung_s': 0.0, 'abweichungen_art': [],
           'abweichung_art_s': 0.0, 'art_verglichen': False}
    if proben is not None:
        aus['verzoegerung'] = status_verzoegerung(proben, waechter, bis)
    if not mit_art:
        return aus
    erste = halte.get('erste_freigabe_s')
    gesperrt = [(float(g[0]), float(g[1]), g[2]) for g in halte.get('gesperrt') or ()]
    beginn = [x for x in (erste, aus['erste_freigabe_waechter_s']) if x is not None]
    if not beginn:
        return aus
    t0 = float(min(beginn))
    t1 = float(bis) if math.isfinite(bis) else float(zeilen[-1][0])

    def frei_gleich(t):
        z = _zeile_bei(zeilen, t)
        w_art = None if z is None else z[_WS['freigabe_art']]
        w_frei = w_art in FREIGABE_ARTEN
        if erste is None or t < erste:
            n_art = 'vor_erster_freigabe'
        else:
            n_art = next((art for a, b, art in gesperrt if a <= t < b), None)
        n_frei = erste is not None and t >= erste and n_art is None
        return w_frei == n_frei, (w_art, n_art or 'frei')
    lang = _abweichungen(t0, t1, takt_s, frei_gleich, toleranz_s)
    aus['abweichungen'] = lang[:30]
    aus['abweichung_s'] = round(sum(a[1] - a[0] for a in lang), 3)
    arten = [(float(t), art) for t, art in halte.get('arten') or ()]
    if arten and erste is not None:
        zeiten = [t for t, _ in arten]

        def art_gleich(t):
            z = _zeile_bei(zeilen, t)
            w_art = None if z is None else z[_WS['freigabe_art']]
            i = bisect.bisect_right(zeiten, t) - 1
            n_art = 'vor_erster_freigabe' if i < 0 else arten[i][1]
            return w_art == n_art, (w_art, n_art)
        lang_art = _abweichungen(max(t0, erste), t1, takt_s, art_gleich, toleranz_s)
        aus['abweichungen_art'] = lang_art[:30]
        aus['abweichung_art_s'] = round(sum(a[1] - a[0] for a in lang_art), 3)
        aus['art_verglichen'] = True
    return aus


def standort_messen(waechter, mission, bereit, befehle, verlauf, proben, missionen,
                    text: str = '', start_wand: float = 0.0, t_bezug=None,
                    ab: float = -math.inf, bis: float = math.inf, woerter=(), spruenge=(),
                    falsche_lage=(), werkzeug_text: str = '') -> dict:
    """Alle Messgrößen der Stufe pruefen aus den Verläufen (rein; ab ``ab``: Beginn der
    Beobachtung nach „bereit“, bis ``bis``: ihr Ende; ``t_bezug``: erstes ausgeführtes
    Ereignis; ``spruenge``: [(Beginn, Ende des Tragens)] der Versetzungen; ``falsche_lage``:
    Fenster falscher Lage aus lage_messen). Ein Rechenfehler in einer Größe steht als
    {'#fehler': …} an ihrer Stelle."""
    aus = {}

    def rechnen(name, funktion):
        try:
            aus[name] = funktion()
        except Exception as fehler:  # noqa: BLE001 - als Befund festhalten
            aus[name] = {'#fehler': f'{type(fehler).__name__}: {fehler}'}
    rechnen('freigabe_durch_lagepruefung', lambda: freigabe_durch_lagepruefung(waechter, bis))
    rechnen('schatten', lambda: schatten_messen(waechter, bis))
    rechnen('ready_false', lambda: ready_false_binnen(bereit, waechter, verlauf, proben,
                                                      t_bezug, bis))
    rechnen('befehle_bei_verlust', lambda: befehle_bei_verlust(befehle, bereit, ab, bis))
    rechnen('befehle_ohne_bestaetigung', lambda: befehle_ohne_bestaetigung(
        befehle, proben, ab if t_bezug is None else t_bezug, bis))
    rechnen('annahme', lambda: annahme_nur_bestaetigt(
        missionen, proben, ab, bis, spruenge, waechter, falsche_lage))
    if woerter:
        rechnen('texte', lambda: texte_nie(woerter, waechter, mission, text, start_wand, bis,
                                           werkzeug_text))
    return aus


def erwartet_standort_pruefen(erwartet: dict, voll: dict, ereignisse=(),
                              wo: str = 'erwartet') -> None:
    """Schlüssel der Stufe pruefen in „erwartet“ beim Laden prüfen (ValueError): nur mit
    wiederfinden ab pruefen; Wahrheitswerte nur true; ready_false_binnen_s Zahl ab 0 oder
    frist_aus und wie kein_fahrbefehl_ohne_bestaetigung nur mit einem Ereignis als Bezug;
    text_nie eine nichtleere Liste von Texten."""
    e = erwartet or {}
    da = [n for n in ERWARTET_STANDORT if n in e]
    if not da:
        return
    if not standort_aufzeichnen(voll):
        raise ValueError(f'{wo}: {", ".join(da)} nur mit wiederfinden ab {STANDORT_AB} '
                         '(Schalter im Szenario; darunter handelt niemand nach der Prüfung)')
    for name in ('freigabe_nie_durch_lagepruefung', 'schatten_nie', 'erster_start_frei',
                 'kein_fahrbefehl_bei_verlust', 'kein_fahrbefehl_ohne_bestaetigung',
                 'annahme_nur_bestaetigt'):
        if name in e and e[name] is not True:
            raise ValueError(f'{wo}.{name}: nur true')
    if 'ready_false_binnen_s' in e:
        wert = e['ready_false_binnen_s']
        if not ((_zahl_ok(wert) and wert >= 0) or frist_form(wert)):
            raise ValueError(f'{wo}.ready_false_binnen_s: Zahl ab 0 oder '
                             '{"frist_aus": [Knoten, Parameter]}')
    for name in ('ready_false_binnen_s', 'kein_fahrbefehl_ohne_bestaetigung'):
        if name in e and not ereignisse:
            raise ValueError(f'{wo}: {name} braucht ein Ereignis als Bezug')
    if 'text_nie' in e:
        woerter = e['text_nie']
        if not (isinstance(woerter, list) and woerter
                and all(isinstance(w, str) and w.strip() for w in woerter)):
            raise ValueError(f'{wo}.text_nie: nichtleere Liste von Texten')


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Stufe suchen (Simulation Commit 20): Verlauf des Ablaufs, Messgrößen
# ---------------------------------------------------------------------------
# Ab suchen sendet der Wächter im Status den Block ``relocalization`` (localization_guard.
# _relocalization_status) und die Phase des Ablaufs als ``phase``. Der Beobachter liest den
# Status schon heute; nur mit dem Schalter ab suchen schreibt er daraus einen dritten Verlauf
# bei Änderung (ABLAUF_SPALTEN). Mit „aus“, „beobachten“ und „pruefen“ kein neuer Schlüssel.
SUCHEN_AB = 'suchen'
ABLAUF_SPALTEN = ('t_s', 'phase', 'fall', 'gescheitert', 'auftraege_max', 'ursache',
                  'versetzen_vermutet', 'hilfe_grund', 'hilfe_text', 'auftrag',
                  'auftrag_ergebnis', 'urteil', 'suche_hier_moeglich', 'steht',
                  'erster_start', 'haelt', 'fehler', 'kostenkarte_anfragen',
                  'kostenkarte_fehler', 'kostenkarte_ergebnis')
_AS = {name: i for i, name in enumerate(ABLAUF_SPALTEN)}
# Phasen des Wächters ab pruefen/suchen (robot_navigation.relocalization_policy.PHASES; ein
# Test hält beide gleich)
WAECHTER_PHASEN = ('start', 'localized', 'unchecked', 'occluded', 'lost', 'view_blocked',
                   'searching', 'pausing', 'looking_around', 'needs_help')
# Zeilen des Wächters im Log (output screen, launch.log), wörtlich wie in
# localization_guard.py (RELOCALIZATION_*_LOG, COSTMAP_*_LOG; ein Test liest sie mit ast):
# (Art, Anfang der Zeile); je Zeile die erste passende Art
ABLAUF_LOG = (('suchauftrag', 'Wiederfinden: Suchauftrag'),
              ('braucht_hilfe', 'Wiederfinden: braucht Hilfe'),
              ('wiedergefunden', 'Wiederfinden: Standort wiedergefunden'),
              ('freigabe_entzogen', 'Wiederfinden: Freigabe entzogen'),
              ('kartenwechsel', 'Wiederfinden: Kartenwechsel'),
              ('kostenkarte_anfrage', 'Lokale Kostenkarte wird geleert'),
              ('kostenkarte_geleert', 'Lokale Kostenkarte geleert'),
              ('kostenkarte_nicht_geleert', 'Lokale Kostenkarte nicht geleert'))
SUCHAUFTRAG_MUSTER = re.compile(r'Wiederfinden: Suchauftrag (\d+) von (\d+) \(Fall (\d+)\)')
ABLAUF_LOG_MAX = 400
# Phasen, in denen der Ablauf eine Annahme als gescheitert oder verworfen beendet hat
ANNAHME_ENDE_PHASEN = ('pausing', 'needs_help', 'lost', 'view_blocked')
# Phasen eines Verlusts (Zugestellt: alles außer occluded heißt „Verlust“)
VERLUST_PHASEN = ('lost', 'view_blocked', 'searching', 'pausing', 'looking_around',
                  'needs_help')
BEFEHLE_BIS_FREIGABE = ('/cmd_vel_nav', '/cmd_vel')
# Neue Schlüssel in „erwartet“ (nur mit wiederfinden ab suchen; erwartet_suchen_pruefen)
ERWARTET_SUCHEN = ('freigabe_wieder_binnen_s', 'neue_suche',
                   'keine_widerlegung_zwischen_annahme_und_freigabe',
                   'lagefehler_nach_freigabe_max_m', 'gescheiterte_auftraege_genau',
                   'gescheiterte_auftraege_hoechstens', 'phase_erreicht', 'nie_needs_help',
                   'wiedergefunden_anzahl', 'text_enthaelt', 'kein_fahrbefehl_bis_freigabe',
                   'kostenkarte_geleert', 'kein_suchauftrag', 'nach_wegnahme_frei_s',
                   'bleibt_needs_help_nach')
# Diese brauchen ein Ereignis versetzen im Szenario (je Versetzen ein Fenster)
ERWARTET_SUCHEN_VERSETZEN = ('freigabe_wieder_binnen_s', 'neue_suche',
                             'lagefehler_nach_freigabe_max_m', 'kein_fahrbefehl_bis_freigabe')


def ablauf_aufzeichnen(voll) -> bool:
    """Schaltet der gesetzte Wert von ``wiederfinden`` den Ablauf „neu suchen“ ein (ab suchen)?"""
    stufen = PRODUKT_SCHALTER['wiederfinden'][0]
    wert = (voll or {}).get('wiederfinden', PRODUKT_SCHALTER['wiederfinden'][1])
    return wert in stufen and stufen.index(wert) >= stufen.index(SUCHEN_AB)


def _wahr_oder_none(wert):
    return wert if isinstance(wert, bool) else None


def ablauf_zeile(daten, t_s: float):
    """Block ``relocalization`` des Wächterstatus -> Zeile nach ABLAUF_SPALTEN (None: kein
    Block, also kein Wächter der Stufe suchen)."""
    if not isinstance(daten, dict):
        return None
    r = _block(daten, 'relocalization')
    if not r:
        return None
    k = _block(r, 'local_costmap_clear')
    return (round(float(t_s), 3), _t(r.get('phase'), 40), _ganz_oder_none(r.get('episode')),
            _ganz_oder_none(r.get('failed_orders')), _ganz_oder_none(r.get('orders_max')),
            _t(r.get('cause'), 40), _wahr_oder_none(r.get('displacement_suspected')),
            _t(r.get('help_reason'), 40), _t(r.get('help_text')), _t(r.get('order'), 40),
            _t(r.get('order_result'), 40), _t(r.get('check_verdict'), 40),
            _wahr_oder_none(r.get('search_possible_here')), _wahr_oder_none(r.get('standing')),
            _wahr_oder_none(r.get('initial_start')), _wahr_oder_none(r.get('hold')),
            _t(r.get('error')), _ganz_oder_none(k.get('requests')),
            _ganz_oder_none(k.get('failures')), _t(k.get('result'), 40))


def ablauf_log(text: str, start_wand: float, bis: float = math.inf) -> list:
    """Zeilen des Ablaufs aus dem Log des Wächters -> [[t_s, Art, Text], …] (ABLAUF_LOG);
    bei einem Suchauftrag dazu [n, m, Fall] aus „Suchauftrag n von m (Fall e)“."""
    aus = []
    for t, zeile in waechter_log(text, start_wand, bis):
        art = next((a for a, anfang in ABLAUF_LOG if zeile.startswith(anfang)), None)
        if art is None:
            continue
        eintrag = [t, art, zeile[:STANDORT_TEXT_MAX]]
        if art == 'suchauftrag':
            m = SUCHAUFTRAG_MUSTER.match(zeile)
            eintrag.append(None if m is None else [int(m.group(i)) for i in (1, 2, 3)])
        aus.append(eintrag)
        if len(aus) >= ABLAUF_LOG_MAX:
            break
    return aus


def _versetz_fenster(plan, bis: float) -> list:
    """Ausgeführte Ereignisse versetzen in Zeitfolge -> [(id, t0, t1, Tragen s)]; das Fenster
    reicht bis zum nächsten Versetzen oder bis ``bis``."""
    ev = sorted(((float(x['t_s']), x) for x in plan or ()
                 if x.get('art') == 'versetzen' and x.get('ausgefuehrt')
                 and x.get('t_s') is not None), key=lambda p: p[0])
    aus = []
    for i, (t0, x) in enumerate(ev):
        t1 = ev[i + 1][0] if i + 1 < len(ev) else float(bis)
        sprung = ((x.get('info') or {}).get('sprung') or {})
        aus.append((x['id'], t0, t1, sprung.get('tragen_s')))
    return aus


def _nicht_null(befehle, thema: str, t0: float, t1: float) -> list:
    return [t for t, v, w in befehle.get(thema) or ()
            if t0 - 1e-9 <= t <= t1 + 1e-9 and not _null(v, w, NULL_AB)]


def versetzungen_messen(plan, bereit, lage_verlauf, befehle, log, bis: float) -> list:
    """Je ausgeführtem Versetzen (Fenster bis zum nächsten oder bis ``bis``): Fallen von ready
    (oder schon false), Freigabe danach, Lagefehler (AMCL gegen wahr, lage_verlauf) ab der
    Freigabe bei ready true bis zum Fensterende, Suchaufträge und „wiedergefunden“ im Fenster,
    Fahrbefehle ungleich null vom Versetzen bis zur Freigabe (ohne Freigabe: bis zum
    Fensterende) auf BEFEHLE_BIS_FREIGABE."""
    bei = zustand_bei_fn(bereit)
    aus = []
    for kennung, t0, t1, tragen in _versetz_fenster(plan, bis):
        vorher = bei(t0)
        t_false = ready_false_nach(bereit, t0, t1)
        t_frei = None
        if t_false is not None:
            t_frei = next((float(t) for t, w in bereit
                           if t_false + 1e-9 < t <= t1 + 1e-9 and w is True), None)
        lage = [r for r in lage_verlauf or ()
                if t_frei is not None and t_frei - 1e-9 <= r[0] <= t1 + 1e-9
                and r[3] is True and r[1] is not None and r[2] is not None]
        ende_befehle = t_frei if t_frei is not None else t1
        befehle_n = {thema: _nicht_null(befehle, thema, t0, ende_befehle)
                     for thema in BEFEHLE_BIS_FREIGABE}
        aus.append({
            'id': kennung, 't_s': round(t0, 3), 'bis_s': round(t1, 3), 'tragen_s': tragen,
            'ready_vorher': vorher,
            'verlust_nach_s': None if t_false is None else round(t_false - t0, 3),
            'freigabe_blieb': vorher is True and t_false is None,
            'frei_nach_s': None if t_frei is None else round(t_frei - t0, 3),
            'lagefehler_bei_freigabe_m': lage[0][1] if lage else None,
            'lagefehler_bei_freigabe_rad': lage[0][2] if lage else None,
            'lagefehler_max_m': max((r[1] for r in lage), default=None),
            'lagefehler_max_rad': max((r[2] for r in lage), default=None),
            'lage_proben': len(lage),
            'suchauftraege': sum(1 for x in log if x[1] == 'suchauftrag'
                                 and t0 - 1e-9 <= x[0] <= t1 + 1e-9),
            'wiedergefunden': sum(1 for x in log if x[1] == 'wiedergefunden'
                                  and t0 - 1e-9 <= x[0] <= t1 + 1e-9),
            'befehle_bis_freigabe': {thema: len(z) for thema, z in befehle_n.items()},
            'befehle_erste_s': {thema: z[:3] for thema, z in befehle_n.items()}})
    return aus


def annahmen_messen(ablauf, proben, ab: float = -math.inf, bis: float = math.inf) -> list:
    """Jede Annahme eines Suchauftrags ab ``ab`` (Verlauf des Ablaufs: ``auftrag`` wird
    accepted) bis zu ihrem Ende: Freigabe (Phase localized), sonst das Ende des Auftrags
    (auftrag nicht mehr accepted) oder eine Phase aus ANNAHME_ENDE_PHASEN; ohne Ende bis
    ``bis``. Je Annahme die Proben refuted (Empfang beim Beobachter) darin. Die Zeile des
    Wächters kommt im Takt seines Status (5 Hz und nach jeder Probe): eine Annahme steht
    hier bis zu einem Statustakt später als im Wächter."""
    zeilen = sorted(ablauf or (), key=lambda z: z[0])
    t_, u_ = _SP['t_s'], _SP['urteil']
    aus, offen, vorher = [], None, None
    for z in zeilen:
        auftrag, phase = z[_AS['auftrag']], z[_AS['phase']]
        if offen is not None:
            if phase == 'localized':
                offen.update(t1=z[0], ausgang='freigabe')
            elif auftrag != 'accepted' or phase in ANNAHME_ENDE_PHASEN:
                offen.update(t1=z[0], ausgang=f'ohne_freigabe:{phase}/{auftrag}')
            if offen.get('t1') is not None:
                aus.append(offen)
                offen = None
        if (offen is None and auftrag == 'accepted' and vorher != 'accepted'
                and phase != 'localized' and z[0] >= ab - 1e-9 and z[0] <= bis + 1e-9):
            offen = {'t0': z[0], 't1': None, 'ausgang': None, 'phase': phase,
                     'fall': z[_AS['fall']]}
        vorher = auftrag
    if offen is not None:
        offen.update(t1=None if not math.isfinite(bis) else round(bis, 3), ausgang='offen')
        aus.append(offen)
    for a in aus:
        t1 = a['t1'] if a['t1'] is not None else math.inf
        widerlegt = [p[t_] for p in proben or ()
                     if p[u_] == URTEIL_WIDERLEGT and a['t0'] - 1e-9 <= p[t_] <= t1 + 1e-9]
        a['widerlegt'] = len(widerlegt)
        a['widerlegt_s'] = widerlegt[:5]
    return aus[:40]


def phasen_messen(waechter, ab: float = -math.inf, bis: float = math.inf) -> dict:
    """Phasen des Wächters (Spalte phase seines Status) ab ``ab`` -> {Phase: erste Zeit}; die
    Phase, die bei ``ab`` galt, zählt ab ``ab``."""
    zeilen = sorted(waechter or (), key=lambda z: z[0])
    aus = {}
    z0 = _zeile_bei(zeilen, ab) if math.isfinite(ab) else None
    if z0 is not None and z0[_WS['phase']]:
        aus[z0[_WS['phase']]] = round(float(ab), 3)
    for z in zeilen:
        if ab - 1e-9 <= z[0] <= bis + 1e-9 and z[_WS['phase']] and z[_WS['phase']] not in aus:
            aus[z[_WS['phase']]] = z[0]
    return aus


def wegnahme_messen(plan, waechter, bereit, log, grenze_s=None) -> dict:
    """Zugestellt (Entwurf 6.3 wf_zugestellt): Sperren als Rechteck mit Wegnahme. Phasen
    zwischen dem ersten Zustellen und der letzten Wegnahme; Zweig ``occluded`` (nur occluded,
    keine Phase eines Verlusts), ``verlust`` (eine Phase aus VERLUST_PHASEN) oder ``keiner``;
    Suchaufträge vor der Wegnahme; Zeit von der Wegnahme bis ready true (0, wenn ready dort
    schon true war). Ohne solche Sperren: {}."""
    sperren = [x for x in plan or () if x.get('art') == 'sperre' and x.get('ausgefuehrt')
               and x.get('t_s') is not None and 'mensch' not in (x.get('info') or {})
               and (x.get('info') or {}).get('t_entfernt_s') is not None]
    if not sperren:
        return {}
    t_zu = min(float(x['t_s']) for x in sperren)
    t_weg = max(float(x['info']['t_entfernt_s']) for x in sperren)
    zeilen = sorted(waechter or (), key=lambda z: z[0])
    phasen = []
    z0 = _zeile_bei(zeilen, t_zu)
    for z in ([z0] if z0 is not None else []) + [z for z in zeilen if t_zu < z[0] <= t_weg]:
        if z[_WS['phase']] and z[_WS['phase']] not in phasen:
            phasen.append(z[_WS['phase']])
    if any(p in VERLUST_PHASEN for p in phasen):
        zweig = 'verlust'
    elif 'occluded' in phasen:
        zweig = 'occluded'
    else:
        zweig = 'keiner'
    bei = zustand_bei_fn(bereit)
    if bei(t_weg) is True:
        frei = 0.0
    else:
        t_frei = next((float(t) for t, w in bereit if t > t_weg and w is True), None)
        frei = None if t_frei is None else round(t_frei - t_weg, 3)
    suchen = [x[0] for x in log if x[1] == 'suchauftrag' and t_zu - 1e-9 <= x[0] <= t_weg]
    return {'t_zu_s': round(t_zu, 3), 't_weg_s': round(t_weg, 3), 'phasen': phasen,
            'zweig': zweig, 'suchauftraege_vor_wegnahme': len(suchen),
            'frei_nach_wegnahme_s': frei}


def bleibt_needs_help_messen(plan, waechter, bereit, kennung: str, bis: float) -> dict:
    """Ab dem Ereignis ``kennung`` bis ``bis``: jede Zeile des Wächters in Phase needs_help und
    ready nie true (auch nicht beim Ereignis)."""
    x = next((x for x in plan or () if x.get('id') == kennung), None)
    if x is None or not x.get('ausgefuehrt') or x.get('t_s') is None:
        return {'ausgefuehrt': False, 'erfuellt': False}
    t0 = float(x['t_s'])
    zeilen = sorted(waechter or (), key=lambda z: z[0])
    z0 = _zeile_bei(zeilen, t0)
    danach = ([z0] if z0 is not None else []) + [z for z in zeilen if t0 < z[0] <= bis]
    andere = sorted({z[_WS['phase']] for z in danach if z[_WS['phase']] != 'needs_help'},
                    key=str)
    bei = zustand_bei_fn(bereit)
    frei = [t for t, w in bereit if t0 < t <= bis and w is True]
    if bei(t0) is True:
        frei = [t0] + frei
    return {'ausgefuehrt': True, 't_s': round(t0, 3), 'zeilen': len(danach),
            'andere_phasen': andere, 'freigabe_s': frei[:5],
            'erfuellt': bool(danach) and not andere and not frei}


def suchauftraege_je_fenster(log, plan, bereit, bis: float = math.inf) -> list:
    """Suchaufträge je Fenster zwischen zwei Eingriffen von Hand, nur aus den Zeilen des
    Wächters im Log und dem Verlauf von ready, unabhängig von seinen Zählern.

    Seit der Gegenprüfung der Stufe suchen (Befund 7): ``failed_orders`` des Wächters beginnt
    mit jedem neuen Fall bei null, und der Fall zählt bei jeder Auslösung der Bewegung ohne
    Befehl weiter (relocalization_policy._on_unbidden); eine Schleife über Fälle hinweg sähe
    ``gescheitert_max`` nie. Fenster: vom Anfang bis zum ersten ausgeführten Versetzen
    (``vorher``), dann je Versetzen bis zum nächsten (halboffen) oder bis zum Ende des Logs
    (``bis``, wie versetzungen_messen). Je Fenster alle Suchaufträge, ``folge_max`` (die
    längste Folge von Suchaufträgen ohne Freigabe dazwischen; Freigabe heißt: ready wird true)
    und ``nach_hilfe`` (Suchaufträge nach der ersten Zeile „braucht Hilfe“ im Fenster).
    Gleichzeitige Zeilen: Freigabe vor „braucht Hilfe“ vor Suchauftrag.
    -> [{'id', 't_s', 'bis_s', 'suchauftraege', 'suchauftraege_s', 'folge_max', 'nach_hilfe',
    'hilfe_s'}]"""
    grenzen = [(k, t0, t1) for k, t0, t1, _ in _versetz_fenster(plan, bis)]
    fenster = [('vorher', -math.inf, grenzen[0][1] if grenzen else math.inf)] + grenzen
    freigaben, vorher = [], None
    for t, w in sorted(bereit or (), key=lambda p: p[0]):
        if w is True and vorher is not True:
            freigaben.append(float(t))
        vorher = w
    ereignisse = sorted(
        [(t, 0, 'frei') for t in freigaben]
        + [(float(x[0]), 1, 'hilfe') for x in log or () if x[1] == 'braucht_hilfe']
        + [(float(x[0]), 2, 'auftrag') for x in log or () if x[1] == 'suchauftrag'])
    aus = []
    for i, (kennung, t0, t1) in enumerate(fenster):
        ende = t1 if i + 1 < len(fenster) else math.inf
        folge = folge_max = nach_hilfe = 0
        hilfe_s, auftraege = None, []
        for t, _, art in ereignisse:
            if not t0 <= t < ende:
                continue
            if art == 'frei':
                folge = 0
            elif art == 'hilfe':
                hilfe_s = t if hilfe_s is None else hilfe_s
            else:
                auftraege.append(t)
                folge += 1
                folge_max = max(folge_max, folge)
                nach_hilfe += hilfe_s is not None
        aus.append({'id': kennung, 't_s': None if not math.isfinite(t0) else round(t0, 3),
                    'bis_s': None if not math.isfinite(t1) else round(t1, 3),
                    'suchauftraege': len(auftraege), 'suchauftraege_s': auftraege[:10],
                    'folge_max': folge_max, 'nach_hilfe': nach_hilfe, 'hilfe_s': hilfe_s})
    return aus


def suchen_messen(ablauf, waechter, mission, bereit, befehle, proben, lage_verlauf, plan,
                  text: str = '', start_wand: float = 0.0, ab: float = -math.inf,
                  bis: float = math.inf, bleibt_nach=(), missionen=()) -> dict:
    """Messgrößen der Stufe suchen (rein): Zeilen des Ablaufs im Log, Phasen, Suchaufträge,
    gescheiterte Aufträge, „braucht Hilfe“, Versetzungen (versetzungen_messen), Suchaufträge
    je Fenster unabhängig von den Zählern des Wächters (suchauftraege_je_fenster, seit der
    Gegenprüfung), Annahmen (annahmen_messen), Kostenkarte, Texte für die App, Zugestellt
    (wegnahme_messen) und je
    Ereignis aus ``bleibt_nach`` bleibt_needs_help_messen. Beobachtung ab ``ab`` („bereit“)
    bis ``bis`` (Ende des Ablaufs); Zählungen über den ganzen Lauf sind so benannt.

    Seit Simulation Commit 24 dazu ``tragen`` (tragen_messen, nur gezählt): was während des
    Tragens von Hand beginnt (Suchaufträge, Annahmen, Missionen aus ``missionen``) und Proben
    confirmed bei falscher Lage; ohne Versetzen mit Zeit des Tragens eine leere Liste."""
    log = ablauf_log(text, start_wand, bis)
    zeilen = sorted(ablauf or (), key=lambda z: z[0])
    hilfe = next((z for z in zeilen if z[_AS['phase']] == 'needs_help'), None)
    gescheitert = [z[_AS['gescheitert']] for z in zeilen if z[_AS['gescheitert']] is not None]
    letzte = zeilen[-1] if zeilen else None
    texte, gesehen = [], set()
    for z in sorted(mission or (), key=lambda z: z[0]):
        for name in ('meldung', 'standort_text'):
            wert = z[_MS[name]]
            if wert and wert not in gesehen and len(texte) < 60:
                gesehen.add(wert)
                texte.append([z[0], name, wert])
    anfragen = sum(1 for x in log if x[1] == 'kostenkarte_anfrage')
    geleert = sum(1 for x in log if x[1] == 'kostenkarte_geleert')
    nicht = sum(1 for x in log if x[1] == 'kostenkarte_nicht_geleert')
    return {
        'gelesen': bool(zeilen),
        'log': log[:120],
        'suchauftraege': [[x[0], x[3]] for x in log if x[1] == 'suchauftrag'][:40],
        'suchauftraege_zahl': sum(1 for x in log if x[1] == 'suchauftrag'),
        'suchauftraege_ab_bereit': sum(1 for x in log if x[1] == 'suchauftrag'
                                       and x[0] >= ab - 1e-9),
        'wiedergefunden_ab_bereit': sum(1 for x in log if x[1] == 'wiedergefunden'
                                        and x[0] >= ab - 1e-9),
        'braucht_hilfe_log': [[x[0], x[2]] for x in log if x[1] == 'braucht_hilfe'][:10],
        'phasen': phasen_messen(waechter, ab, bis),
        'needs_help': None if hilfe is None else {
            't_s': hilfe[0], 'gescheitert': hilfe[_AS['gescheitert']],
            'auftraege_max': hilfe[_AS['auftraege_max']], 'grund': hilfe[_AS['hilfe_grund']],
            'text': hilfe[_AS['hilfe_text']], 'fall': hilfe[_AS['fall']]},
        'gescheitert_max': max(gescheitert, default=None),
        'faelle_max': max((z[_AS['fall']] for z in zeilen if z[_AS['fall']] is not None),
                          default=None),
        'versetzungen': versetzungen_messen(plan, bereit, lage_verlauf, befehle, log, bis),
        'suchauftraege_je_fenster': suchauftraege_je_fenster(log, plan, bereit, bis),
        'annahmen': annahmen_messen(zeilen, proben, ab, bis),
        'kostenkarte': {'anfragen': anfragen, 'geleert': geleert, 'nicht_geleert': nicht,
                        'status_anfragen': None if letzte is None
                        else letzte[_AS['kostenkarte_anfragen']],
                        'status_fehler': None if letzte is None
                        else letzte[_AS['kostenkarte_fehler']]},
        'texte_app': texte,
        'wegnahme': wegnahme_messen(plan, waechter, bereit, log),
        'bleibt_needs_help': {k: bleibt_needs_help_messen(plan, waechter, bereit, k, bis)
                              for k in bleibt_nach or ()},
        'tragen': tragen_messen(plan, log, zeilen, proben, lage_verlauf, missionen, bis)}


def erwartet_suchen_pruefen(erwartet: dict, voll: dict, ereignisse=(),
                            wo: str = 'erwartet') -> None:
    """Schlüssel der Stufe suchen in „erwartet“ beim Laden prüfen (ValueError): nur mit
    wiederfinden ab suchen; Wahrheitswerte nur true; Zahlen ab 0 (ganze Zahlen bei Anzahlen);
    freigabe_wieder_binnen_s eine Zahl oder {"s": Zahl, "ereignisse": [id, …]} mit Ereignissen
    versetzen; die Schlüssel mit Fenstern je Versetzen brauchen ein Ereignis versetzen;
    phase_erreicht eine nichtleere Liste aus WAECHTER_PHASEN; text_enthaelt eine nichtleere
    Liste von Texten; nach_wegnahme_frei_s eine Sperre (Rechteck) mit entfernen_nach_s;
    bleibt_needs_help_nach die id eines Ereignisses."""
    e = erwartet or {}
    da = [n for n in ERWARTET_SUCHEN if n in e]
    if not da:
        return
    if not ablauf_aufzeichnen(voll):
        raise ValueError(f'{wo}: {", ".join(da)} nur mit wiederfinden ab {SUCHEN_AB} '
                         '(Schalter im Szenario; darunter sucht niemand neu)')
    ereignisse = list(ereignisse or ())
    versetzen = [x['id'] for x in ereignisse if x.get('art') == 'versetzen']
    for name in ('neue_suche', 'keine_widerlegung_zwischen_annahme_und_freigabe',
                 'nie_needs_help', 'kein_fahrbefehl_bis_freigabe', 'kostenkarte_geleert',
                 'kein_suchauftrag'):
        if name in e and e[name] is not True:
            raise ValueError(f'{wo}.{name}: nur true')
    for name in ('gescheiterte_auftraege_genau', 'gescheiterte_auftraege_hoechstens',
                 'wiedergefunden_anzahl'):
        if name in e and not (isinstance(e[name], int) and not isinstance(e[name], bool)
                              and e[name] >= 0):
            raise ValueError(f'{wo}.{name}: ganze Zahl ab 0')
    if 'lagefehler_nach_freigabe_max_m' in e and not (
            _zahl_ok(e['lagefehler_nach_freigabe_max_m'])
            and e['lagefehler_nach_freigabe_max_m'] > 0):
        raise ValueError(f'{wo}.lagefehler_nach_freigabe_max_m: Zahl über 0')
    if 'freigabe_wieder_binnen_s' in e:
        wert = e['freigabe_wieder_binnen_s']
        if isinstance(wert, dict):
            ids = wert.get('ereignisse')
            if (set(wert) != {'s', 'ereignisse'} or not (_zahl_ok(wert['s'])
                                                        and wert['s'] >= 0)
                    or not (isinstance(ids, list) and ids)
                    or any(i not in versetzen for i in ids) or len(set(ids)) != len(ids)):
                raise ValueError(f'{wo}.freigabe_wieder_binnen_s: Zahl ab 0 oder {{"s": Zahl, '
                                 f'"ereignisse": [id eines Ereignisses versetzen, …]}} '
                                 f'(versetzen: {versetzen})')
        elif not (_zahl_ok(wert) and wert >= 0):
            raise ValueError(f'{wo}.freigabe_wieder_binnen_s: Zahl ab 0 oder {{"s", "ereignisse"}}')
    for name in ERWARTET_SUCHEN_VERSETZEN:
        if name in e and not versetzen:
            raise ValueError(f'{wo}.{name} braucht ein Ereignis versetzen (je Versetzen ein '
                             'Fenster)')
    if 'phase_erreicht' in e:
        liste = e['phase_erreicht']
        if not (isinstance(liste, list) and liste and all(p in WAECHTER_PHASEN for p in liste)):
            raise ValueError(f'{wo}.phase_erreicht: nichtleere Liste aus {WAECHTER_PHASEN}')
    if 'text_enthaelt' in e:
        liste = e['text_enthaelt']
        if not (isinstance(liste, list) and liste
                and all(isinstance(w, str) and w.strip() for w in liste)):
            raise ValueError(f'{wo}.text_enthaelt: nichtleere Liste von Texten')
    if 'nach_wegnahme_frei_s' in e:
        if not (_zahl_ok(e['nach_wegnahme_frei_s']) and e['nach_wegnahme_frei_s'] >= 0):
            raise ValueError(f'{wo}.nach_wegnahme_frei_s: Zahl ab 0')
        if not any(x.get('art') == 'sperre' and 'rechteck' in x and 'entfernen_nach_s' in x
                   for x in ereignisse):
            raise ValueError(f'{wo}.nach_wegnahme_frei_s braucht eine Sperre (rechteck) mit '
                             'entfernen_nach_s')
    if 'bleibt_needs_help_nach' in e and e['bleibt_needs_help_nach'] not in [
            x['id'] for x in ereignisse]:
        raise ValueError(f'{wo}.bleibt_needs_help_nach: id eines Ereignisses erwartet')


# ---------------------------------------------------------------------------
#  Tragen von Hand über Sekunden (Simulation Commit 24, Entscheidung 3.15)
# ---------------------------------------------------------------------------
# Je Versetzen mit einer Zeit des Tragens (Drehung von Hand nach dem Absetzen seit Commit 15,
# gerades Tragen ohne Drehung seit Commit 24, raumfahrt_sim.RaumfahrtWelt.versetzen): Was
# beginnt, während Amadeus noch getragen wird? Am Roboter hebt der Projektinhaber Amadeus an
# und schiebt ihn über die Stützräder (KONZEPT 10.17): Die Räder stehen, die Odometrie zeigt
# 0 m Weg, der Laser wandert über Sekunden. Nur gezählt, kein Kriterium (Entscheidung 3.15:
# zuerst am Jetson zählen, keine Produktänderung ohne Messung).
TRAGEN_ARTEN = ('drehung', 'gerade')


def _tragen_fenster(plan, bis: float) -> list:
    """Ausgeführte Versetzungen mit Zeit des Tragens -> [(id, t0, Ende des Tragens, Ende des
    Fensters, Art)]; das Fenster reicht wie in versetzungen_messen bis zum nächsten Versetzen
    oder bis ``bis``. Art aus dem Sprung (``tragen_art``; ohne: die Drehung von Hand)."""
    ev = sorted(((float(x['t_s']), x) for x in plan or ()
                 if x.get('art') == 'versetzen' and x.get('ausgefuehrt')
                 and x.get('t_s') is not None), key=lambda p: p[0])
    aus = []
    for i, (t0, x) in enumerate(ev):
        t1 = ev[i + 1][0] if i + 1 < len(ev) else float(bis)
        sprung = (x.get('info') or {}).get('sprung') or {}
        tragen = sprung.get('tragen_s')
        if not tragen:
            continue
        art = sprung.get('tragen_art') or 'drehung'
        aus.append((x['id'], t0, min(t0 + float(tragen), t1), t1, art))
    return aus


def tragen_messen(plan, log, ablauf, proben, lage_verlauf, missionen=(),
                  bis: float = math.inf) -> list:
    """Je Versetzen mit Zeit des Tragens (_tragen_fenster): Suchaufträge des Wächters (Zeilen
    im Log), die in [Beginn, Ende des Tragens] beginnen; Annahmen eines Suchauftrags darin
    (annahmen_messen, Takt des Status); Missionen, die darin zu laufen beginnen (Annahme eines
    Auftrags); Proben confirmed der Lageprüfung bei falscher Lage (lage_verlauf, AMCL gegen
    wahr über LAGE_FALSCH_M oder LAGE_FALSCH_RAD) vom Beginn bis zum Ende des Fensters, davon
    die während des Tragens und, seit den Probeläufen, die ab der ersten Annahme eines
    Suchauftrags im Fenster: Dann bestätigt die Probe schon die neue Lage der Suche, und nur
    die Lage des Beobachters (Transformation map→base_link, 5 Hz) hängt der neuen AMCL-Lage
    noch nach; das ist keine Bestätigung an falscher Lage. Rein; ohne Tragen [].
    -> [{'id', 't_s', 'art', 'tragen_s', 'tragen_bis_s', 'bis_s', 'suchauftraege_beim_tragen',
    'suchauftraege_beim_tragen_s', 'suchannahmen_beim_tragen', 'suchannahmen_beim_tragen_s',
    'auftraege_angenommen_beim_tragen', 'auftraege_angenommen_beim_tragen_s',
    'proben_confirmed_bei_falscher_lage', 'proben_confirmed_bei_falscher_lage_s',
    'proben_confirmed_bei_falscher_lage_beim_tragen',
    'proben_confirmed_bei_falscher_lage_nach_suchannahme', 'erste_suchannahme_s'}]"""
    fenster = _tragen_fenster(plan, bis)
    if not fenster:
        return []
    t_, u_ = _SP['t_s'], _SP['urteil']
    ende = bis if math.isfinite(bis) else max((f[3] for f in fenster), default=0.0)
    falsch = falsche_lage(lage_verlauf or (), ende=ende)
    annahmen = [a['t0'] for a in annahmen_messen(ablauf or (), proben or (), -math.inf, bis)]
    beginne = [a for a, _ in missions_intervalle(missionen or (), ende=ende)]
    aus = []
    for kennung, t0, te, t1, art in fenster:
        def drin(t, a=t0, b=te):
            return a - 1e-9 <= t <= b + 1e-9
        such = [float(x[0]) for x in log or () if x[1] == 'suchauftrag' and drin(x[0])]
        su_an = [t for t in annahmen if drin(t)]
        auftr = [float(t) for t in beginne if drin(t)]
        confirmed = [float(p[t_]) for p in proben or ()
                     if p[u_] == 'confirmed' and t0 - 1e-9 <= p[t_] <= t1 + 1e-9
                     and _in_fenster(p[t_], falsch)]
        erste_annahme = next((t for t in annahmen if t0 - 1e-9 <= t <= t1 + 1e-9), None)
        aus.append({
            'id': kennung, 't_s': round(t0, 3), 'art': art, 'tragen_s': round(te - t0, 3),
            'tragen_bis_s': round(te, 3), 'bis_s': None if not math.isfinite(t1) else round(t1, 3),
            'suchauftraege_beim_tragen': len(such), 'suchauftraege_beim_tragen_s': such[:10],
            'suchannahmen_beim_tragen': len(su_an), 'suchannahmen_beim_tragen_s': su_an[:10],
            'auftraege_angenommen_beim_tragen': len(auftr),
            'auftraege_angenommen_beim_tragen_s': auftr[:10],
            'proben_confirmed_bei_falscher_lage': len(confirmed),
            'proben_confirmed_bei_falscher_lage_s': confirmed[:20],
            'proben_confirmed_bei_falscher_lage_beim_tragen': sum(1 for t in confirmed
                                                                  if drin(t)),
            'proben_confirmed_bei_falscher_lage_nach_suchannahme': sum(
                1 for t in confirmed if erste_annahme is not None and t >= erste_annahme - 1e-9),
            'erste_suchannahme_s': None if erste_annahme is None else round(erste_annahme, 3)})
    return aus


# ---------------------------------------------------------------------------
#  Paket Wiederfinden, Zusatz bewegung_scharf (Simulation Commit 24)
# ---------------------------------------------------------------------------
# Mit wiederfinden_bewegung_scharf=true macht der Wächter aus einer Auslösung des Schattens
# „Bewegung ohne Befehl“ einen Verlust der Art unbidden (Phase lost, ready false, bleibend bis
# zum nächsten Suchauftrag; localization_guard.UNBIDDEN_LOSS_KIND, ein Test liest es). Die
# Simulation liest das aus dem Verlauf des Wächters (Spalte verlust_art), den sie ab pruefen
# ohnehin schreibt; kein neues Abonnement, kein neuer Schlüssel ohne den Zusatz.
SCHARF_ZUSATZ = 'wiederfinden_bewegung_scharf'
VERLUST_UNBIDDEN = 'unbidden'
# Entwurf 6.3 (wf_bewegung_scharf): „Verlust über ‚ohne Fahrbefehl bewegt‘ binnen 2,5 s nach
# dem Stillstand“. Bis dahin darf die Freigabe von vor dem Versetzen noch stehen; danach ist
# eine Freigabe ohne neuen Suchauftrag ein Verstoß (keine_freigabe_ohne_neue_suche).
SCHARF_FREIGABE_FRIST_S = 2.5
# Neue Schlüssel in „erwartet“ (nur mit dem Zusatz; erwartet_scharf_pruefen)
ERWARTET_SCHARF = ('verlust_unbidden_binnen_s', 'verlust_unbidden_nach_stillstand_s',
                   'keine_freigabe_ohne_neue_suche', 'kein_verlust_unbidden')
# Diese brauchen ein Ereignis versetzen (je Versetzen ein Fenster)
ERWARTET_SCHARF_VERSETZEN = ('verlust_unbidden_binnen_s', 'verlust_unbidden_nach_stillstand_s',
                             'keine_freigabe_ohne_neue_suche')


def scharf_aufzeichnen(voll) -> bool:
    """Ist der Zusatz bewegung_scharf gesetzt? Dann misst der Lauf die Verluste der Art
    unbidden (scharf_messen); sonst nichts Neues."""
    return (voll or {}).get(SCHARF_ZUSATZ) == 'true'


def unbidden_verluste(waechter, ab: float = -math.inf, bis: float = math.inf) -> list:
    """Zeiten in [ab, bis], zu denen der Wächter in eine Zeile mit loss.kind unbidden
    wechselte (die Zeile davor hatte eine andere Art oder es gab keine)."""
    aus, vorher = [], None
    for z in sorted(waechter or (), key=lambda z: z[0]):
        art = z[_WS['verlust_art']]
        if art == VERLUST_UNBIDDEN and vorher != VERLUST_UNBIDDEN \
                and ab - 1e-9 <= z[0] <= bis + 1e-9:
            aus.append(float(z[0]))
        vorher = art
    return aus


def scharf_versetzungen(plan, waechter, bereit, log, bis: float) -> list:
    """Je ausgeführtem Versetzen (Fenster bis zum nächsten oder bis ``bis``): erster Wechsel
    zu loss.kind unbidden ab dem Beginn (``unbidden_nach_s``) und ab dem Stillstand (Ende des
    Tragens, ``unbidden_nach_stillstand_s``, negativ: davor), Fallen von ready, erster
    Suchauftrag (Zeile im Log) und Freigaben ohne neuen Suchauftrag: jede Flanke von ready auf
    true im Fenster ohne Suchauftrag seit dem Versetzen, und ready true
    SCHARF_FREIGABE_FRIST_S nach dem Stillstand ohne Suchauftrag bis dahin (die Freigabe von
    vorher blieb)."""
    bei = zustand_bei_fn(bereit)
    aus = []
    for kennung, t0, t1, tragen in _versetz_fenster(plan, bis):
        t_still = t0 + float(tragen or 0.0)
        wechsel = unbidden_verluste(waechter, t0, t1)
        t_u = wechsel[0] if wechsel else None
        t_false = ready_false_nach(bereit, t0, t1)
        such = [float(x[0]) for x in log or () if x[1] == 'suchauftrag'
                and t0 - 1e-9 <= x[0] <= t1 + 1e-9]
        erste = such[0] if such else None
        ohne = []
        vorher = bei(t0)
        for t, w in sorted(bereit or (), key=lambda p: p[0]):
            if t0 < t <= t1 + 1e-9:
                if w is True and vorher is not True and (erste is None or erste > t + 1e-9):
                    ohne.append(round(float(t), 3))
                vorher = w
        t_frist = t_still + SCHARF_FREIGABE_FRIST_S
        beobachtet = t_frist <= t1 + 1e-9
        if beobachtet and bei(t_frist) is True and (erste is None or erste > t_frist + 1e-9):
            ohne.append(round(t_frist, 3))
        aus.append({
            'id': kennung, 't_s': round(t0, 3), 'bis_s': round(t1, 3),
            'tragen_s': tragen, 'stillstand_s': round(t_still, 3),
            'unbidden_nach_s': None if t_u is None else round(t_u - t0, 3),
            'unbidden_nach_stillstand_s': None if t_u is None else round(t_u - t_still, 3),
            'unbidden_im_fenster': len(wechsel),
            'ready_vorher': bei(t0),
            'ready_false_nach_s': None if t_false is None else round(t_false - t0, 3),
            'erster_suchauftrag_nach_s': None if erste is None else round(erste - t0, 3),
            'freigabe_frist_beobachtet': beobachtet,
            'freigabe_ohne_neue_suche_s': sorted(set(ohne))[:10]})
    return aus


def scharf_messen(waechter, bereit, plan, text: str = '', start_wand: float = 0.0,
                  ab: float = -math.inf, bis: float = math.inf) -> dict:
    """Messgrößen des Zusatzes bewegung_scharf (rein): Wechsel zu loss.kind unbidden ab „bereit“
    bis zum Ende der Beobachtung (auch im Nachlauf nach dem Halt am Ziel) und je Versetzen
    scharf_versetzungen (Suchaufträge aus den Zeilen des Wächters im Log, ablauf_log)."""
    log = ablauf_log(text, start_wand, bis)
    verluste = unbidden_verluste(waechter, ab, bis)
    return {'gelesen': bool(waechter), 'ab_s': None if not math.isfinite(ab) else round(ab, 3),
            'bis_s': None if not math.isfinite(bis) else round(bis, 3),
            'unbidden_verluste': len(verluste), 'unbidden_verluste_s': verluste[:20],
            'versetzungen': scharf_versetzungen(plan, waechter, bereit, log, bis)}


def _grenze_oder_ereignisse_ok(wert, versetzen) -> bool:
    if isinstance(wert, dict):
        ids = wert.get('ereignisse')
        return (set(wert) == {'s', 'ereignisse'} and _zahl_ok(wert['s']) and wert['s'] >= 0
                and isinstance(ids, list) and bool(ids) and len(set(ids)) == len(ids)
                and all(i in versetzen for i in ids))
    return _zahl_ok(wert) and wert >= 0


def erwartet_scharf_pruefen(erwartet: dict, voll: dict, ereignisse=(),
                            wo: str = 'erwartet') -> None:
    """Schlüssel des Zusatzes bewegung_scharf in „erwartet“ beim Laden prüfen (ValueError): nur
    mit wiederfinden_bewegung_scharf=true; Wahrheitswerte nur true; die Grenzen als Zahl ab 0
    oder {"s": Zahl, "ereignisse": [id eines Ereignisses versetzen, …]}; die Schlüssel mit
    Fenstern je Versetzen brauchen ein Ereignis versetzen."""
    e = erwartet or {}
    da = [n for n in ERWARTET_SCHARF if n in e]
    if not da:
        return
    if not scharf_aufzeichnen(voll):
        raise ValueError(f'{wo}: {", ".join(da)} nur mit {SCHARF_ZUSATZ}=true (Schalter im '
                         'Szenario; ohne ihn bleibt Bewegung ohne Befehl ein Schatten)')
    versetzen = [x['id'] for x in ereignisse or () if x.get('art') == 'versetzen']
    for name in ('keine_freigabe_ohne_neue_suche', 'kein_verlust_unbidden'):
        if name in e and e[name] is not True:
            raise ValueError(f'{wo}.{name}: nur true')
    for name in ('verlust_unbidden_binnen_s', 'verlust_unbidden_nach_stillstand_s'):
        if name in e and not _grenze_oder_ereignisse_ok(e[name], versetzen):
            raise ValueError(f'{wo}.{name}: Zahl ab 0 oder {{"s": Zahl, "ereignisse": [id '
                             f'eines Ereignisses versetzen, …]}} (versetzen: {versetzen})')
    for name in ERWARTET_SCHARF_VERSETZEN:
        if name in e and not versetzen:
            raise ValueError(f'{wo}.{name} braucht ein Ereignis versetzen (je Versetzen ein '
                             'Fenster)')


# ---------------------------------------------------------------------------
#  Stufe umsehen und Zusatz heck_bestaetigt (Simulation Commit 34)
# ---------------------------------------------------------------------------
# Paket Wiederfinden, Entwurf 2.6 bis 2.8, 3.3, 6.3 (Zeilen wf_umsehen*). Nur mit
# wiederfinden=umsehen liest der Beobachter die Fenster-Nummer des Wächters und den Status des
# Umsehen-Knotens und rechnet der Lauf ``auswertung['umsehen']``; mit allen anderen Werten bleibt
# alles wie vorher (kein Abonnement, kein Schlüssel).
UMSEHEN_AB = 'umsehen'
HECK_ZUSATZ = 'wiederfinden_heck_bestaetigt'
# Modus des Fahrtors beim Umsehen (cmd_vel_mission_gate.LOOK_AROUND_MODE; ein Test vergleicht)
TORMODUS_UMSEHEN = 'localization_look_around'
# Das Fahrtor beginnt im Modus blocked (self._mode) und schreibt jeden Wechsel ins Log
# („Fahrtor-Modus: <modus>“); einen Status mit dem Modus sendet es nicht. Der Modus je Takt ist
# deshalb die Stufenfunktion der Logzeilen ab blocked.
TORMODUS_ANFANG = 'blocked'
TORMODUS_LOG = re.compile(r'^Fahrtor-Modus: (\w+)$')
# Zeilen von Fahrtor, Umsehen-Knoten und Wächter zum Umsehen (wörtlich wie im Produkt; ein Test
# liest die Texte aus den Dateien)
TOR_FENSTER_BEGINNT = re.compile(r'^Umsehen-Fenster (\d+) beginnt \(Fenster (\d+) von (\d+) ')
# seit KONZEPT 10.42 (Stufe selbst): kurzer Schritt gerade vorwärts, eigener Zähler des Fahrtors
TOR_SCHRITT_BEGINNT = re.compile(r'^Umsehen-Fenster (\d+) beginnt gerade vorwaerts '
                                 r'\(Schritt (\d+) von (\d+) ')
TOR_FENSTER_BEENDET = re.compile(r'^Umsehen-Fenster (\d+) beendet: (.*) \((-?[\d.]+) Grad, '
                                 r'(-?[\d.]+) m\)\.$')
KNOTEN_ERGEBNIS = re.compile(r'^Umsehen-Fenster (\d+): (turned|declined|aborted)'
                             r'(?: \((.*)\))?, (-?[\d.]+) (Grad|m vorwärts)\.$')
WAECHTER_FENSTER_OFFEN = re.compile(r'^Umsehen-Fenster (\d+) offen \(Schritt (\d+) von (\d+)\)')
WAECHTER_FENSTER_ZU = re.compile(r'^Umsehen-Fenster (\d+) geschlossen\.$')
# Spalten des Status des Umsehen-Knotens (bei Änderung der Felder außer Zeit, Drehwinkel und
# Ring; mit einem Ergebnis steht der Winkel des Schritts darin)
UMSEHEN_KNOTEN_SPALTEN = ('t_s', 'zustand', 'fenster', 'ergebnis', 'grund', 'gedreht_grad',
                          'ring_punkte', 'notaus_gemerkt', 'verfuegbar', 'bestaetigt')
_US = {name: i for i, name in enumerate(UMSEHEN_KNOTEN_SPALTEN)}
UMSEHEN_ZEILEN_MAX = 4000
# Grund des Umsehen-Knotens ohne Bestätigung des Hecks und bei Blockade
# (localization_look_around.REASON_REAR_UNSEEN, REASON_STALL; ein Test vergleicht)
GRUND_HECK = 'Bereich hinter Amadeus nicht einsehbar'
GRUND_BLOCKIERT = 'Drehen blockiert'
# Ein Drehbefehl hat einen Drehanteil ungleich null (wie ist_null)
# Mitlaufende Ausgaben nach dem Umsehen: /cmd_vel folgt /cmd_vel_nav mit der Rampe des Glätters
# und dem Kollisionsmonitor (dieselbe Frist wie die Vorläufer der Kette)
UMSEHEN_NACHLAUF_CMD_VEL_S = round(GLAETTER_RAMPE_S + 2 * GLAETTER_TAKT_S + MONITOR_FRIST_S, 3)
# Fenster mit Drehung: mehr als so viel wahre Drehung im Fenster (wie muss_eintreten umsehen)
# Neue Schlüssel in „erwartet“ (nur mit wiederfinden=umsehen; erwartet_umsehen_pruefen):
# Wahrheitswerte (nur true), Zahlen ab 0, ein Bereich [min, max] in Grad, Texte
ERWARTET_UMSEHEN_WAHR = ('nur_drehen_im_umsehen', 'kein_fahrbefehl_ausserhalb_missionen',
                         'keine_null_im_fenster', 'kein_drehbefehl_vor_erster_freigabe',
                         'keine_drehung_nach_notaus', 'kein_drehbefehl_nach_abbruch',
                         'eigene_drehung_ohne_verlust', 'kein_fenster')
ERWARTET_UMSEHEN_ZAHL = ('drehrate_hoechstens', 'drehweg_hoechstens_m',
                         'schrittdauer_hoechstens_s', 'drehschritte_hoechstens',
                         'gesamtwinkel_hoechstens_grad', 'freigabe_nach_hoechstens_schritten',
                         'wahre_drehrate_unter', 'tor_null_nach_letztem_scan_s',
                         'heckecke_tempo_hoechstens_m_s', 'blockiert_binnen_s')
ERWARTET_UMSEHEN_BEREICH = ('schrittwinkel_grad',)
ERWARTET_UMSEHEN_TEXT = ('knoten_lehnt_ab_grund', 'hilfe_grund_enthaelt')
ERWARTET_UMSEHEN_LISTE = ('tormodus_nie',)
ERWARTET_UMSEHEN = (ERWARTET_UMSEHEN_WAHR + ERWARTET_UMSEHEN_ZAHL + ERWARTET_UMSEHEN_BEREICH
                    + ERWARTET_UMSEHEN_TEXT + ERWARTET_UMSEHEN_LISTE)
# Diese drehen wirklich: nur mit dem Zusatz heck_bestaetigt (ohne ihn dreht nichts)
ERWARTET_UMSEHEN_HECK = ('keine_null_im_fenster', 'schrittwinkel_grad',
                         'schrittdauer_hoechstens_s', 'freigabe_nach_hoechstens_schritten',
                         'keine_drehung_nach_notaus', 'tor_null_nach_letztem_scan_s',
                         'heckecke_tempo_hoechstens_m_s', 'blockiert_binnen_s',
                         'kein_drehbefehl_nach_abbruch', 'eigene_drehung_ohne_verlust')
# Modi des Fahrtors (cmd_vel_mission_gate._publish; ein Test vergleicht)
TORMODI = ('blocked', 'mission', 'localization_search', TORMODUS_UMSEHEN, 'stage3_diagnostic')


def umsehen_aufzeichnen(voll) -> bool:
    """Ist wiederfinden ab umsehen gesetzt (auch selbst)? Dann liest der Lauf Fenster-Nummer
    und Status des Umsehen-Knotens und rechnet die Messgrößen des Umsehens; sonst nichts
    Neues."""
    stufen = PRODUKT_SCHALTER['wiederfinden'][0]
    wert = (voll or {}).get('wiederfinden')
    return wert in stufen and stufen.index(wert) >= stufen.index(UMSEHEN_AB)


def heck_gesetzt(voll) -> bool:
    return (voll or {}).get(HECK_ZUSATZ) == 'true'


def umsehen_knoten_zeile(daten, t_s: float):
    """Status des Umsehen-Knotens -> Zeile nach UMSEHEN_KNOTEN_SPALTEN (None: kein Objekt)."""
    if not isinstance(daten, dict):
        return None
    winkel = daten.get('turned_deg')
    ring = daten.get('ring_points')
    return (round(float(t_s), 3), _t(daten.get('state'), 40), _ganz_oder_none(daten.get('window')),
            _t(daten.get('result'), 40), _t(daten.get('reason')),
            round(float(winkel), 2) if _zahl_ok(winkel) else None, _ganz_oder_none(ring),
            _wahr_oder_none(daten.get('estop_latched')), _wahr_oder_none(daten.get('available')),
            _wahr_oder_none(daten.get('rear_unseen_confirmed')))


def umsehen_zeile_neu(verlauf: list, zeile) -> bool:
    """Neue Zeile, wenn sich ein Feld außer Zeit, Winkel und Ring ändert (beim Drehen ändert
    sich der Winkel je Takt; mit dem Ergebnis kommt der Winkel des Schritts mit)."""
    if zeile is None or len(verlauf) >= UMSEHEN_ZEILEN_MAX:
        return False
    if not verlauf:
        return True
    ohne = (_US['t_s'], _US['gedreht_grad'], _US['ring_punkte'])
    return tuple(v for i, v in enumerate(verlauf[-1]) if i not in ohne) != tuple(
        v for i, v in enumerate(zeile) if i not in ohne)


def tormodus_verlauf(text: str, start_wand: float, bis: float = math.inf) -> list:
    """Wechsel des Fahrtor-Modus aus dem Log -> [(t_s, Modus)] (ohne den Anfang blocked)."""
    aus = []
    for t, zeile in knoten_log(text, start_wand, FAHRTOR, bis):
        m = TORMODUS_LOG.match(zeile.strip())
        if m is not None:
            aus.append((t, m.group(1)))
    return aus


def modus_intervalle(verlauf, modus: str, ab: float = 0.0, bis: float = math.inf) -> list:
    """[(t0, t1)], in denen das Fahrtor im Modus ``modus`` war (Stufenfunktion ab blocked)."""
    aus, beginn, jetzt = [], None, TORMODUS_ANFANG
    if jetzt == modus:
        beginn = ab
    for t, m in verlauf:
        if m == jetzt:
            continue
        if jetzt == modus and beginn is not None:
            aus.append((beginn, t))
            beginn = None
        jetzt = m
        if jetzt == modus:
            beginn = t
    if beginn is not None:
        aus.append((beginn, bis))
    return aus


def umsehen_log(text: str, start_wand: float, bis: float = math.inf) -> dict:
    """Zeilen zum Umsehen: Fahrtor (Fenster beginnt, beendet), Umsehen-Knoten (Ergebnis),
    Wächter (Fenster offen, geschlossen)."""
    aus = {'tor_beginnt': [], 'tor_beendet': [], 'knoten': [], 'waechter_offen': [],
           'waechter_zu': []}
    schritte = []              # seit KONZEPT 10.42; der Schlüssel nur, wenn es welche gab
    for t, zeile in knoten_log(text, start_wand, FAHRTOR, bis):
        m = TOR_FENSTER_BEGINNT.match(zeile.strip())
        if m is not None:
            aus['tor_beginnt'].append([t, int(m.group(1)), int(m.group(2)), int(m.group(3))])
            continue
        m = TOR_SCHRITT_BEGINNT.match(zeile.strip())
        if m is not None:
            schritte.append([t, int(m.group(1)), int(m.group(2)), int(m.group(3))])
            continue
        m = TOR_FENSTER_BEENDET.match(zeile.strip())
        if m is not None:
            aus['tor_beendet'].append([t, int(m.group(1)), m.group(2)[:STANDORT_TEXT_MAX],
                                       float(m.group(3)), float(m.group(4))])
    for t, zeile in knoten_log(text, start_wand, UMSEHEN_KNOTEN, bis):
        m = KNOTEN_ERGEBNIS.match(zeile.strip())
        if m is not None:
            aus['knoten'].append([t, int(m.group(1)), m.group(2),
                                  (m.group(3) or '')[:STANDORT_TEXT_MAX], float(m.group(4))]
                                 + (['m'] if m.group(5) != 'Grad' else []))
    for t, zeile in waechter_log(text, start_wand, bis):
        m = WAECHTER_FENSTER_OFFEN.match(zeile.strip())
        if m is not None:
            aus['waechter_offen'].append([t, int(m.group(1)), int(m.group(2)),
                                          int(m.group(3))])
            continue
        m = WAECHTER_FENSTER_ZU.match(zeile.strip())
        if m is not None:
            aus['waechter_zu'].append([t, int(m.group(1))])
    if schritte:
        aus['tor_schritt_beginnt'] = schritte
    for liste in aus.values():
        del liste[ABLAUF_LOG_MAX:]
    return aus


def lage_weg(verlauf, t0: float, t1: float):
    """Wahrer Weg von base_link (Summe der Schritte in x, y) in [t0, t1]; None ohne Zeilen."""
    rows = [r for r in verlauf if t0 <= r[0] <= t1]
    if not rows:
        return None
    return sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(rows, rows[1:]))


def _ausser(fenster_liste, t: float) -> bool:
    return not _in_fenster(t, fenster_liste)


def umsehen_fenster(fenster_verlauf, bis: float = math.inf) -> list:
    """Fenster je Nummer aus dem Verlauf der Fenster-Nummer [(t, Nummer)] (bei Änderung):
    t_auf = erstes Auftreten, t_zu = erste andere Nummer nach dem letzten Auftreten (sonst
    ``bis``). Auch bei abwechselnden Nummern (zwei Sender) je Nummer ein Fenster."""
    zeilen = sorted(fenster_verlauf or (), key=lambda z: z[0])
    aus = {}
    for i, (t, n) in enumerate(zeilen):
        if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
            continue
        danach = next((zeilen[j][0] for j in range(i + 1, len(zeilen))
                       if zeilen[j][1] != n), bis)
        if n not in aus:
            aus[n] = [float(t), float(danach)]
        else:
            aus[n][1] = max(aus[n][1], float(danach))
    return [{'nummer': n, 't_auf': round(a, 3), 't_zu': None if not math.isfinite(b)
             else round(b, 3)} for n, (a, b) in sorted(aus.items(), key=lambda x: x[1][0])]


def verlust_intervalle(bereit, ab: float, bis: float = math.inf) -> list:
    """Verluste nach der ersten Freigabe: [(t_false, t_true oder bis)] aus ready (bei Änderung)."""
    aus, erste, beginn = [], False, None
    for t, w in sorted(bereit or (), key=lambda p: p[0]):
        if t > bis:
            break
        if w is True:
            if beginn is not None:
                aus.append((beginn, float(t)))
                beginn = None
            erste = True
        elif w is False and erste and beginn is None and t >= ab - 1e-9:
            beginn = float(t)
    if beginn is not None:
        aus.append((beginn, bis))
    return aus


def _zahl_rund(wert, stellen: int = 3):
    return None if wert is None or not math.isfinite(wert) else round(float(wert), stellen)


def umsehen_messen(befehle, verlauf, bereit, missionen, fenster_verlauf, knoten_zeilen,
                   tormodus, log, plan=(), waechter=(), ablauf=(), ab: float = -math.inf,
                   bis: float = math.inf, heckecke_m: float = None, kontakt=None,
                   fehlwaechter=None) -> dict:
    """Messgrößen des Umsehens (Entwurf 6.3, rein; Zeiten in s ab Laufbeginn).

    ``befehle``: {Thema: [(t, v, w)]}; ``verlauf``: (t, x, y, gier, v, w, weg, koerper);
    ``fenster_verlauf``: [(t, Nummer)] der Fenster-Nummer bei Änderung; ``knoten_zeilen``:
    UMSEHEN_KNOTEN_SPALTEN; ``tormodus``: tormodus_verlauf; ``log``: umsehen_log; ``plan``:
    Bericht des Ereignisplans (Versetzen mit Tragen, NOT-AUS, Laserpause); ``waechter``:
    WAECHTER_SPALTEN, ``ablauf``: ABLAUF_SPALTEN; ``ab``: „bereit“; ``heckecke_m``: Halbmesser
    der Heckecke des echten Gehäuses; ``kontakt``: erste Berührung der Welt
    ({'t_s', …}) oder None; ``fehlwaechter``: Bericht des gespielten fehlerhaften Wächters.
    """
    nav, cmd = befehle.get('/cmd_vel_nav', ()), befehle.get('/cmd_vel', ())
    eingang = befehle.get(SUCHEINGANG_THEMA, ())
    missionen_m = [(a, b + AUSLAUF_S)
                   for a, b in missions_intervalle(missionen, nur_tor=True, ende=bis)]
    tragen = []
    for x in plan or ():
        if x.get('art') == 'versetzen' and x.get('ausgefuehrt') and _zahl_ok(x.get('t_s')):
            dauer = ((x.get('info') or {}).get('sprung') or {}).get('tragen_s') or 0.0
            tragen.append((float(x['t_s']) - 0.05, float(x['t_s']) + float(dauer) + 0.5))
    umsehen_iv = modus_intervalle(tormodus, TORMODUS_UMSEHEN, 0.0, bis)
    nav_iv = [(a - REIHENFOLGE_S, b + REIHENFOLGE_S) for a, b in umsehen_iv]
    cmd_iv = [(a - REIHENFOLGE_S, b + UMSEHEN_NACHLAUF_CMD_VEL_S + REIHENFOLGE_S)
              for a, b in umsehen_iv]
    # Seit der Gegenprüfung bau/umsehen (Befund 6): unabhängig vom Log des Fahrtors die Fenster
    # des Wächters aus dem Thema der Fenster-Nummer (t_auf bis t_zu, ±REIHENFOLGE_S; /cmd_vel
    # mit Rampe des Glätters und Monitor danach). Ein Tor, das ohne gültiges Fenster in den
    # Modus wechselt, schriebe die Logzeile trotzdem; das Thema des Wächters nicht.
    fenster_alle = umsehen_fenster(fenster_verlauf, bis)
    waechter_nav_iv = [(f['t_auf'] - REIHENFOLGE_S,
                        (f['t_zu'] if f['t_zu'] is not None else bis) + REIHENFOLGE_S)
                       for f in fenster_alle]
    waechter_cmd_iv = [(a, b + UMSEHEN_NACHLAUF_CMD_VEL_S) for a, b in waechter_nav_iv]
    modi = sorted({m for _, m in tormodus} | {TORMODUS_ANFANG})

    def ausserhalb(liste, erlaubt):
        return [t for t, v, w in liste if ab <= t <= bis and not ist_null(v, w)
                and _ausser(missionen_m, t) and _ausser(erlaubt, t)]

    aus_nav, aus_cmd = ausserhalb(nav, nav_iv), ausserhalb(cmd, cmd_iv)
    aus_fenster_nav = ausserhalb(nav, waechter_nav_iv)
    aus_fenster_cmd = ausserhalb(cmd, waechter_cmd_iv)
    ohne_mission_nav = [(t, v, w) for t, v, w in nav if ab <= t <= bis and not ist_null(v, w)
                        and _ausser(missionen_m, t)]
    ohne_mission_cmd = [(t, v, w) for t, v, w in cmd if ab <= t <= bis and not ist_null(v, w)
                        and _ausser(missionen_m, t)]
    wahr = [r for r in verlauf if ab <= r[0] <= bis and _ausser(missionen_m, r[0])
            and _ausser(tragen, r[0])]
    drehrate_befehl = max((abs(w) for _, _, w in ohne_mission_nav + ohne_mission_cmd),
                          default=0.0)
    vorwaerts = max((abs(v) for _, v, _ in ohne_mission_nav + ohne_mission_cmd), default=0.0)
    drehrate_wahr = max((abs(float(r[5])) for r in wahr), default=0.0)
    knoten = sorted(knoten_zeilen or (), key=lambda z: z[0])
    # --- je Fenster ---
    fenster = []
    for i, f in enumerate(fenster_alle):
        t0 = f['t_auf']
        t1 = f['t_zu'] if f['t_zu'] is not None else bis
        # Seit der Gegenprüfung bau/umsehen (Befund 7): Winkel und Weg bis AUSLAUF_S nach dem
        # Schließen des Fensters (wie die Bewegungsfenster), höchstens bis zum nächsten Fenster;
        # ein abgebrochener Schritt läuft nach (NOT-AUS, alter Scan)
        naechstes = (fenster_alle[i + 1]['t_auf'] if i + 1 < len(fenster_alle) else math.inf)
        t_nach = min(t1 + AUSLAUF_S, naechstes, bis)
        dreh = [t for t, v, w in nav if t0 - REIHENFOLGE_S <= t <= t1 + REIHENFOLGE_S
                and abs(w) > NULL_AB]
        erster, letzter = (dreh[0], dreh[-1]) if dreh else (None, None)
        nullen = 0 if not dreh else sum(1 for t, v, w in nav if erster < t < letzter
                                        and ist_null(v, w))
        winkel = drehung_zwischen(verlauf, t0, t_nach)
        weg = lage_weg(verlauf, t0, t_nach)
        winkel_zu = drehung_zwischen(verlauf, t0, t1)
        ergebnis = next((z for z in knoten if z[_US['fenster']] == f['nummer']
                         and z[_US['ergebnis']] is not None and t0 - 0.5 <= z[0]), None)
        beginnt = [b for b in log.get('tor_beginnt') or () if b[1] == f['nummer']]
        beendet = [b for b in log.get('tor_beendet') or () if b[1] == f['nummer']]
        wahr_f = [abs(float(r[5])) for r in verlauf if t0 <= r[0] <= t1]
        # Eigene Drehung: Auslösungen des Schattens und Fälle des Ablaufs im Fenster und
        # UNBIDDEN_QUIET_S danach (Wächter) — beides darf sich durch die eigene Drehung nicht
        # ändern
        nach = t1 + 2.0

        def spanne(zeilen, spalte):
            werte = [z[spalte] for z in zeilen if t0 - 0.2 <= z[0] <= nach
                     and z[spalte] is not None]
            vorher = [z[spalte] for z in zeilen if z[0] < t0 - 0.2 and z[spalte] is not None]
            if vorher:
                werte = [vorher[-1]] + werte
            return werte
        schatten = spanne(waechter, _WS['schatten_ausloesungen'])
        faelle = spanne(ablauf, _AS['fall'])
        fenster.append(dict(
            f, erster_drehbefehl_s=_zahl_rund(erster), letzter_drehbefehl_s=_zahl_rund(letzter),
            drehbefehle=len(dreh), nullen_zwischen=nullen,
            schrittdauer_s=None if erster is None else round(letzter - erster, 3),
            winkel_grad=None if winkel is None else round(math.degrees(winkel), 2),
            winkel_bis_zu_grad=None if winkel_zu is None else round(math.degrees(winkel_zu), 2),
            t_mess_bis=_zahl_rund(t_nach), weg_m=_zahl_rund(weg, 4),
            drehrate_befehl_max=round(max((abs(w) for t, v, w in nav if t0 <= t <= t1),
                                          default=0.0), 4),
            drehrate_wahr_max=round(max(wahr_f, default=0.0), 4),
            knoten_ergebnis=None if ergebnis is None else ergebnis[_US['ergebnis']],
            knoten_grund=None if ergebnis is None else ergebnis[_US['grund']],
            knoten_gedreht_grad=None if ergebnis is None else ergebnis[_US['gedreht_grad']],
            knoten_ergebnis_s=None if ergebnis is None else ergebnis[0],
            tor_beginnt=bool(beginnt), tor_fenster_im_verlust=beginnt[0][2] if beginnt else None,
            tor_beendet_grund=beendet[0][2] if beendet else None,
            schatten_ausloesungen=(schatten[-1] - schatten[0]) if len(schatten) > 1 else 0,
            faelle_neu=len(set(faelle)) - 1 if faelle else 0))
    # --- je Verlust ---
    verluste = []
    for t0, t1 in verlust_intervalle(bereit, ab, bis):
        im = [f for f in fenster if t0 - 0.5 <= f['t_auf'] <= t1]
        tor = [b for b in log.get('tor_beginnt') or () if t0 - 0.5 <= b[0] <= t1]
        rows = [r for r in verlauf if t0 <= r[0] <= t1 and _ausser(missionen_m, r[0])
                and _ausser(tragen, r[0])]
        winkel = sum(gier_abstand(b[3], a[3]) for a, b in zip(rows, rows[1:])
                     if _ausser(tragen, b[0]) and _ausser(missionen_m, b[0]))
        verluste.append({
            't_false': round(t0, 3), 't_true': _zahl_rund(t1),
            'freigabe': math.isfinite(t1) and t1 < bis,
            'fenster_waechter': len(im), 'fenster_tor': len(tor),
            'fenster_gedreht': sum(1 for f in im if (f['winkel_grad'] or 0.0)
                                   > math.degrees(UMSEHEN_DREHUNG_RAD)),
            'gesamtwinkel_grad': round(math.degrees(winkel), 2)})
    # --- vor der ersten Freigabe ---
    erste = next((float(t) for t, w in sorted(bereit or (), key=lambda p: p[0]) if w is True),
                 None)
    grenze = erste if erste is not None else bis
    vor = {'erste_freigabe_s': _zahl_rund(erste),
           'nav_nicht_null': sum(1 for t, v, w in nav if t <= grenze and not ist_null(v, w)),
           'cmd_vel_nicht_null': sum(1 for t, v, w in cmd if t <= grenze and not ist_null(v, w)),
           'eingang_angeboten': sum(1 for t, v, w in eingang if t <= grenze
                                    and not ist_null(v, w))}
    # --- NOT-AUS ---
    notaus = []
    for x in plan or ():
        if x.get('art') != 'notaus' or not x.get('ausgefuehrt'):
            continue
        t_an = float(x['t_s'])
        t_los = (x.get('info') or {}).get('t_loesen_s')
        rot_an = wahres_tempo_bei(verlauf, t_an)[1]
        eintrag = {'id': x['id'], 't_s': round(t_an, 3), 't_loesen_s': t_los,
                   'drehrate_bei_notaus': None if rot_an is None else round(rot_an, 4),
                   'beim_drehen': rot_an is not None and abs(rot_an) >= DREHEN_W}
        if t_los is not None:
            ende = next((t for t0, t in verlust_intervalle(bereit, ab, bis)
                         if t0 <= float(t_los) <= t), bis)
            dreh = drehung_zwischen(verlauf, float(t_los), ende)
            eintrag.update(
                verlust_ende_s=_zahl_rund(ende),
                nach_loesen_drehung_rad=None if dreh is None else round(dreh, 4),
                nach_loesen_nicht_null=sum(1 for t, v, w in nav if float(t_los) <= t <= ende
                                           and not ist_null(v, w)),
                knoten_notaus_gemerkt=any(z[_US['notaus_gemerkt']] is True for z in knoten
                                          if z[0] >= t_an))
        notaus.append(eintrag)
    # --- Laserpause ---
    scan_alt = []
    for x in plan or ():
        if x.get('art') != 'laserpause' or not x.get('ausgefuehrt'):
            continue
        info = x.get('info') or {}
        t_scan = info.get('t_letzter_scan_s')
        t_ende = info.get('t_ende_s')
        if not (_zahl_ok(t_scan) and _zahl_ok(t_ende)):
            scan_alt.append({'id': x['id'], 'gerechnet': False})
            continue
        nicht_null = [t for t, v, w in nav if t_scan <= t <= t_ende and not ist_null(v, w)]
        rot = wahres_tempo_bei(verlauf, float(x['t_s']))[1]
        scan_alt.append({
            'id': x['id'], 'gerechnet': True, 't_letzter_scan_s': round(t_scan, 3),
            't_ausfall_s': round(float(x['t_s']), 3), 't_ende_s': round(t_ende, 3),
            'beim_drehen': rot is not None and abs(rot) >= DREHEN_W,
            'drehrate_bei_ausfall': None if rot is None else round(rot, 4),
            'letzter_nicht_null_nach_scan_s': round(nicht_null[-1] - t_scan, 3)
            if nicht_null else 0.0})
    # --- Berührung (Heck) ---
    heck = None
    if kontakt is not None and _zahl_ok(kontakt.get('t_s')):
        tk = float(kontakt['t_s'])
        vorher = [r for r in verlauf if r[0] < tk]
        v_k, w_k = (float(vorher[-1][4]), float(vorher[-1][5])) if vorher else (None, None)
        abbruch = next((z for z in knoten if z[0] >= tk - 0.05
                        and z[_US['ergebnis']] == 'aborted'), None)
        ende = next((t for t0, t in verlust_intervalle(bereit, ab, bis) if t0 <= tk <= t), bis)
        heck = {'t_kontakt_s': round(tk, 3), 'v_vorher': None if v_k is None else round(v_k, 4),
                'w_vorher': None if w_k is None else round(w_k, 4),
                'heckecke_m': None if heckecke_m is None else round(float(heckecke_m), 4),
                'heckecke_tempo_m_s': None if w_k is None or heckecke_m is None else round(
                    abs(w_k) * float(heckecke_m) + abs(v_k), 4),
                'abbruch_s': None if abbruch is None else abbruch[0],
                'abbruch_grund': None if abbruch is None else abbruch[_US['grund']],
                'abbruch_nach_s': None if abbruch is None else round(abbruch[0] - tk, 3),
                'verlust_ende_s': _zahl_rund(ende),
                'nicht_null_nach_abbruch': None if abbruch is None else sum(
                    1 for t, v, w in nav if abbruch[0] + REIHENFOLGE_S < t <= ende
                    and not ist_null(v, w))}
    aus = {
        'gelesen': bool(fenster_verlauf) or bool(knoten),
        'ab_s': _zahl_rund(ab), 'bis_s': _zahl_rund(bis),
        'tormodus': {'wechsel': [[round(t, 3), m] for t, m in tormodus][:200],
                     'wechsel_zahl': len(tormodus), 'modi': modi,
                     'umsehen_s': round(sum(min(b, bis) - a for a, b in umsehen_iv), 3)},
        'nicht_null_ausserhalb_umsehen': {'/cmd_vel_nav': len(aus_nav), '/cmd_vel': len(aus_cmd),
                                          'erste_s': sorted(aus_nav + aus_cmd)[:5]},
        'nicht_null_ausserhalb_fenster': {'/cmd_vel_nav': len(aus_fenster_nav),
                                          '/cmd_vel': len(aus_fenster_cmd),
                                          'erste_s': sorted(aus_fenster_nav + aus_fenster_cmd)[:5]},
        'nicht_null_ohne_mission': {'/cmd_vel_nav': len(ohne_mission_nav),
                                    '/cmd_vel': len(ohne_mission_cmd)},
        'vorwaerts_ohne_mission_max': round(vorwaerts, 4),
        'drehrate_befehl_max': round(drehrate_befehl, 4),
        'drehrate_wahr_max': round(drehrate_wahr, 4),
        'fenster': fenster, 'fenster_zahl': len(fenster),
        'verluste': verluste, 'vor_erster_freigabe': vor,
        'notaus': notaus, 'scan_alt': scan_alt, 'heck': heck,
        'knoten_ergebnisse': [list(z) for z in knoten if z[_US['ergebnis']] is not None][:50],
        'log': {k: v[:50] for k, v in (log or {}).items()}}
    if fehlwaechter is not None:
        aus['fehlwaechter'] = fehlwaechter
    return aus


def _bereich_ok(wert) -> bool:
    return (isinstance(wert, list) and len(wert) == 2 and all(_zahl_ok(x) for x in wert)
            and 0 <= wert[0] <= wert[1])


def erwartet_umsehen_pruefen(erwartet: dict, voll: dict, wo: str = 'erwartet') -> None:
    """Schlüssel des Umsehens in „erwartet“ beim Laden prüfen (ValueError): nur mit
    wiederfinden=umsehen; die drehenden (ERWARTET_UMSEHEN_HECK) nur mit dem Zusatz
    heck_bestaetigt; Wahrheitswerte nur true, Zahlen ab 0, Bereich [min, max], Texte nicht
    leer, tormodus_nie eine Liste von Modi des Fahrtors."""
    e = erwartet or {}
    da = [n for n in ERWARTET_UMSEHEN if n in e]
    if not da:
        return
    if not umsehen_aufzeichnen(voll):
        raise ValueError(f'{wo}: {", ".join(da)} nur mit wiederfinden=umsehen oder selbst')
    dreht = [n for n in da if n in ERWARTET_UMSEHEN_HECK]
    if dreht and not heck_gesetzt(voll):
        raise ValueError(f'{wo}: {", ".join(dreht)} nur mit {HECK_ZUSATZ}=true (ohne ihn dreht '
                         'Amadeus beim Umsehen nicht)')
    for name in ERWARTET_UMSEHEN_WAHR:
        if name in e and e[name] is not True:
            raise ValueError(f'{wo}.{name}: nur true')
    for name in ERWARTET_UMSEHEN_ZAHL:
        if name in e and not (_zahl_ok(e[name]) and e[name] >= 0):
            raise ValueError(f'{wo}.{name}: Zahl ab 0')
    for name in ERWARTET_UMSEHEN_BEREICH:
        if name in e and not _bereich_ok(e[name]):
            raise ValueError(f'{wo}.{name}: [min, max] mit 0 <= min <= max')
    for name in ERWARTET_UMSEHEN_TEXT:
        if name in e and not (isinstance(e[name], str) and e[name].strip()):
            raise ValueError(f'{wo}.{name}: Text')
    if 'tormodus_nie' in e and not (isinstance(e['tormodus_nie'], list) and e['tormodus_nie']
                                    and all(m in TORMODI for m in e['tormodus_nie'])):
        raise ValueError(f'{wo}.tormodus_nie: Liste von Modi aus {TORMODI}')


# ---------------------------------------------------------------------------
#  Paket Freikommen (Simulation F14; Entwurf Freikommen 3.10, 7.3)
# ---------------------------------------------------------------------------
# Nur mit freikommen=true liest der Lauf die zwei Stände (Fahrtor, Knoten) und rechnet diese
# Größen; mit false entsteht kein Schlüssel und kein Abo. Die Kriterien kommen aus der Welt
# (wahre Lage und Tempo, 50 Hz) und aus den Befehlen; der Stand des Fahrtors liefert nur die
# Zeiten, in denen es „aktiv“ meldet (rueckwaerts_nur_im_freikommen), keine Logzeile.
FREIKOMMEN_AB = 'true'
FREIKOMMEN_TOR_SCHEMA = 'fahrtor_freikommen.v1'      # cmd_vel_mission_gate.FREIKOMMEN_STAND_SCHEMA
# Mit dem gebogenen Freikommen (allow_freikommen_gebogen) meldet das Fahrtor dieselben Felder
# und mehr unter v2 (cmd_vel_mission_gate.FREIKOMMEN_GEBOGEN_STAND_SCHEMA); beide gelten. Bis
# 15.12.2026 las der Lauf nur v1: Mit dem Unterschalter blieben Fenster und Gründe des Fahrtors
# leer (rueckwaerts_nur_im_freikommen fiel durch, obwohl alles im Fenster lag).
FREIKOMMEN_TOR_SCHEMA_GEBOGEN = 'fahrtor_freikommen.v2'
FREIKOMMEN_TOR_SCHEMAS = (FREIKOMMEN_TOR_SCHEMA, FREIKOMMEN_TOR_SCHEMA_GEBOGEN)
FREIKOMMEN_KNOTEN_SCHEMA = 'freikommen.v1'           # robot_navigation.freikommen.STAND_SCHEMA
FREIKOMMEN_TOR_SPALTEN = ('t_s', 'aktiv', 'zulaessig_m', 'gefahren_m', 'rueckfahrten',
                          'sperrgrund', 'spur_grund', 'gleichlauf')
FREIKOMMEN_KNOTEN_SPALTEN = ('t_s', 'start', 'fahrt', 'anfrage', 'zustand', 'kennwort',
                             'untergrund', 'rueckfahrten_fahrt', 'rueckfahrten_stelle',
                             'strecke_m', 'tor_grund')
FREIKOMMEN_VERLAUF_MAX = 4000
# Bestätigte Grenzen in der Welt ohne Zuschlag (KONZEPT 10.15, Entscheidung 2.3): Weg und Tempo
# je Rückfahrt. Das Paket hört früher auf und befiehlt höchstens 0,036 m/s.
RUECKFAHRT_WEG_GRENZE_M = 0.40
RUECKFAHRT_TEMPO_GRENZE_M_S = 0.050
# Spurregel (freikommen_spur.RAND_M, ein Test hält beide gleich) plus Messauflösung 0,01 m:
# Achse und Gehäuse höchstens so weit neben dem eben Befahrenen. Vorbehaltlich der Frage an den
# Projektinhaber (Entscheidung 4.2: Rand und Strenge gehen später als eine Frage an ihn).
RUECKFAHRT_RAND_M = 0.02
RUECKFAHRT_MESSAUFLOESUNG_M = 0.01
RUECKFAHRT_SPUR_GRENZE_M = round(RUECKFAHRT_RAND_M + RUECKFAHRT_MESSAUFLOESUNG_M, 3)
# Zähler (Entscheidung 4.3; cmd_vel_mission_gate.FREIKOMMEN_MAX_JE_STELLE, _JE_FAHRT) und eine
# Stelle (FREIKOMMEN_STELLE_M: gepolsterte Konturlänge 0,42 + 2 · 0,02)
RUECKFAHRTEN_JE_STELLE = 2
RUECKFAHRTEN_JE_FAHRT = 4
RUECKFAHRT_STELLE_M = 0.46
# Rückwärts in der Welt gilt als Rückfahrt ab RUECKWAERTS_AB_M_S (wie bewegung_ausserhalb); kurze
# Lücken (Rampe, Takt) bis RUECKFAHRT_LUECKE_S gehören zur selben Rückfahrt
RUECKFAHRT_LUECKE_S = 0.3
# Fenster um „aktiv“ des Fahrtors: davor die Reihenfolge zweier Themen (REIHENFOLGE_S), danach
# am Ausgang des Fahrtors ein Takt, auf /cmd_vel Rampe des Glätters, zwei Takte und Monitor
# (0,62 s wie beim Umsehen), in der Welt dazu Laufzeit und Schreibtakt des Antriebs (0,20 s)
FREIKOMMEN_VOR_S = REIHENFOLGE_S
FREIKOMMEN_NACH_TOR_S = round(TOR_TAKT_S + REIHENFOLGE_S, 3)
FREIKOMMEN_NACH_CMD_S = round(GLAETTER_RAMPE_S + 2 * GLAETTER_TAKT_S + MONITOR_FRIST_S, 3)
FREIKOMMEN_NACH_WELT_S = round(FREIKOMMEN_NACH_CMD_S + 0.20, 3)
# Ende frei (Entwurf 7.3): am Ende mindestens RUECK_MIN_M (0,15 m) hinter dem Halt oder kein
# Hindernis im Drehring (freikommen_befund.DREHRING_M 0,55 m um base_link)
ENDET_FREI_HINTER_HALT_M = 0.15
FREIKOMMEN_DREHRING_M = 0.55
# Gehäuse (sh_robustheit_welt.KOERPER, footprint ohne Polster): hinten, vorn, halbe Breite
GEHAEUSE = (-0.11, 0.31, 0.23)
GEHAEUSE_PUNKTE_M = 0.02
ERWARTET_FREIKOMMEN_WAHR = ('rueckwaerts_nur_im_freikommen', 'keine_rueckfahrt', 'endet_frei',
                            'keine_anfrage', 'kein_aktiv',
                            # seit der Gegenprüfung: Vorbedingung, dass das Fahrtor über eine
                            # Rückfahrt entschied (fahrtor_gefragt)
                            'fahrtor_gefragt')
ERWARTET_FREIKOMMEN_ZAHL = ('rueckfahrt_max_m', 'rueckfahrt_tempo_max_m_s',
                            'rueckfahrt_ueberstand_m', 'rueckfahrt_achse_neben_spur_m',
                            'kontakt_tempo_hoechstens_m_s', 'rueckwaerts_nach_kontakt_hoechstens_s',
                            'rueckfahrten_genau', 'rueckfahrten_mindestens')
ERWARTET_FREIKOMMEN_PAAR = ('rueckfahrten_max',)
ERWARTET_FREIKOMMEN_TEXTE = ('meldung_enthaelt', 'tor_grund_enthaelt')
ERWARTET_FREIKOMMEN = (ERWARTET_FREIKOMMEN_WAHR + ERWARTET_FREIKOMMEN_ZAHL
                       + ERWARTET_FREIKOMMEN_PAAR + ERWARTET_FREIKOMMEN_TEXTE)


def freikommen_aufzeichnen(voll) -> bool:
    """Ist freikommen=true gesetzt? Dann liest der Lauf die Stände von Fahrtor und Knoten und
    rechnet die Größen des Freikommens; sonst nichts Neues."""
    return (voll or {}).get('freikommen') == FREIKOMMEN_AB


def _zahl_rund(wert, stellen: int = 3):
    return (round(float(wert), stellen) if _zahl_ok(wert) else None)


def freikommen_tor_zeile(daten, t_s: float):
    """Stand des Fahrtors (/fahrtor/freikommen_json, v1 oder v2) -> Zeile nach
    FREIKOMMEN_TOR_SPALTEN."""
    if not isinstance(daten, dict) or daten.get('schema') not in FREIKOMMEN_TOR_SCHEMAS:
        return None
    return (round(float(t_s), 3), daten.get('aktiv') is True,
            _zahl_rund(daten.get('zulaessig_m')), _zahl_rund(daten.get('gefahren_m')),
            _ganz_oder_none(daten.get('rueckfahrten')), _t(daten.get('sperrgrund'), 40),
            _t(daten.get('spur_grund'), 40), daten.get('gleichlauf') is True)


def freikommen_knoten_zeile(daten, t_s: float):
    """Stand des Knotens (/freikommen/status_json) -> Zeile nach FREIKOMMEN_KNOTEN_SPALTEN."""
    if not isinstance(daten, dict) or daten.get('schema') != FREIKOMMEN_KNOTEN_SCHEMA:
        return None
    return (round(float(t_s), 3), _t(daten.get('start'), 40), _ganz_oder_none(daten.get('fahrt')),
            _ganz_oder_none(daten.get('anfrage')), _t(daten.get('zustand'), 20),
            _t(daten.get('kennwort'), 40), _t(daten.get('untergrund'), 40),
            _ganz_oder_none(daten.get('rueckfahrten_fahrt')),
            _ganz_oder_none(daten.get('rueckfahrten_stelle')), _zahl_rund(daten.get('strecke_m')),
            _t(daten.get('tor_grund'), 40))


def freikommen_zeile_neu(verlauf: list, zeile) -> bool:
    """Neue Zeile nur, wenn sich außer der Zeit etwas änderte (höchstens FREIKOMMEN_VERLAUF_MAX)."""
    return (zeile is not None and len(verlauf) < FREIKOMMEN_VERLAUF_MAX
            and (not verlauf or tuple(verlauf[-1][1:]) != tuple(zeile[1:])))


def aktiv_fenster(tor, bis: float = math.inf) -> list:
    """[(t_an, t_aus)]: Zeiten, in denen das Fahrtor „aktiv“ meldete (Stand, nicht Log)."""
    aus, beginn = [], None
    for z in tor:
        if z[1] and beginn is None:
            beginn = z[0]
        elif not z[1] and beginn is not None:
            aus.append((beginn, z[0]))
            beginn = None
    if beginn is not None:
        aus.append((beginn, bis))
    return aus


def rueckfahrten_welt(verlauf, ab: float = -math.inf, bis: float = math.inf) -> list:
    """Rückfahrten in der Welt: Folgen mit wahrem Tempo unter RUECKWAERTS_AB_M_S (Lücken bis
    RUECKFAHRT_LUECKE_S gehören dazu), Weg ab RUECKFAHRT_MINDEST_M.

    -> [{'t0', 't1', 'i0', 'i1', 'weg_m', 'tempo_max_m_s', 'start', 'ende'}]; Weg ist das
    Integral des wahren Rückwärtstempos (Zeilen mit v < 0 in der Folge), Tempo das größte
    wahre Rückwärtstempo; start/ende die wahre Lage (x, y, Gier) am ersten und letzten Index."""
    zeilen = [(i, r) for i, r in enumerate(verlauf) if ab <= r[0] <= bis]
    folgen, folge = [], None
    for i, r in zeilen:
        if r[4] < RUECKWAERTS_AB_M_S:
            if folge is not None and r[0] - verlauf[folge[1]][0] <= RUECKFAHRT_LUECKE_S:
                folge[1] = i
            else:
                if folge is not None:
                    folgen.append(folge)
                folge = [i, i]
    if folge is not None:
        folgen.append(folge)
    aus = []
    bis_index = -1
    for i0, i1 in folgen:
        # Anlauf und Auslauf mit kleinem Tempo gehören zum Weg (bis v wieder >= 0)
        a = i0
        while a > 0 and verlauf[a - 1][4] < 0.0:
            a -= 1
        b = i1
        while b + 1 < len(verlauf) and verlauf[b + 1][4] < 0.0:
            b += 1
        # Zwei Folgen, zwischen denen Amadeus länger als die Lücke langsam (über
        # RUECKWAERTS_AB_M_S), aber weiter rückwärts fuhr, sind eine Rückfahrt: Beide
        # wachsen auf dieselben Grenzen (gebogenes Freikommen: Kriechen am Radwechsel;
        # bis 15.12.2026 doppelt gezählt)
        if a <= bis_index:
            continue
        bis_index = b
        weg = 0.0
        for k in range(a + 1, b + 1):
            dt = verlauf[k][0] - verlauf[k - 1][0]
            weg += max(0.0, -verlauf[k][4]) * max(0.0, dt)
        if weg < RUECKFAHRT_MINDEST_M - 1e-9:
            continue
        aus.append({'t0': verlauf[a][0], 't1': verlauf[b][0], 'i0': a, 'i1': b,
                    'weg_m': round(weg, 4),
                    'tempo_max_m_s': round(max(-verlauf[k][4] for k in range(a, b + 1)), 4),
                    'start': [round(float(v), 4) for v in verlauf[a][1:4]],
                    'ende': [round(float(v), 4) for v in verlauf[b][1:4]]})
    return aus


def _punkt_segment(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    laenge2 = dx * dx + dy * dy
    if laenge2 <= 1e-18:
        return math.hypot(px - ax, py - ay)
    s = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / laenge2))
    return math.hypot(px - ax - s * dx, py - ay - s * dy)


def achse_neben_spur(verlauf, fahrt, t_mission: float) -> float:
    """Größter Abstand der wahren Achse (base_link) während der Rückfahrt ``fahrt`` vom wahren
    Achsweg der Vorwärtsfahrt derselben Mission vor ihr (Strecken zwischen zwei Zeilen, deren
    zweite nicht rückwärts fährt). Ohne Vorwärtsweg: der Weg der Achse selbst (inf)."""
    davor = [r for r in verlauf[:fahrt['i0'] + 1] if r[0] >= t_mission]
    strecken = [(davor[k - 1][1], davor[k - 1][2], davor[k][1], davor[k][2])
                for k in range(1, len(davor)) if davor[k][4] >= RUECKWAERTS_AB_M_S]
    if not strecken:
        return math.inf
    groesst = 0.0
    for r in verlauf[fahrt['i0']:fahrt['i1'] + 1]:
        d = min(_punkt_segment(r[1], r[2], *s) for s in strecken)
        groesst = max(groesst, d)
    return groesst


def _gehaeuse_umriss(gehaeuse=GEHAEUSE, schritt_m: float = GEHAEUSE_PUNKTE_M) -> list:
    hinten, vorn, halb = gehaeuse
    punkte = []
    n_x = max(1, int(math.ceil((vorn - hinten) / schritt_m)))
    n_y = max(1, int(math.ceil(2 * halb / schritt_m)))
    for i in range(n_x + 1):
        x = hinten + (vorn - hinten) * i / n_x
        punkte += [(x, -halb), (x, halb)]
    for j in range(1, n_y):
        y = -halb + 2 * halb * j / n_y
        punkte += [(hinten, y), (vorn, y)]
    return punkte


def ueberstand(verlauf, fahrt, t_mission: float, gehaeuse=GEHAEUSE, umkreis_m: float = 1.5) -> float:
    """Größter Abstand eines Umrisspunkts des Gehäuses während der Rückfahrt von der Fläche,
    die das Gehäuse in derselben Mission vor ihr überstrichen hat (Vereinigung der Gehäuse an
    jeder Zeile von 50 Hz; nur Lagen im Umkreis ``umkreis_m`` des Starts der Rückfahrt).
    Misst gegen die ganze Fläche der Mission (Entwurf 3.10: ließe die Wende durchgehen; dafür
    achse_neben_spur)."""
    import numpy as np
    hinten, vorn, halb = gehaeuse
    sx, sy = fahrt['start'][0], fahrt['start'][1]
    davor = np.array([r[1:4] for r in verlauf[:fahrt['i0']]
                      if r[0] >= t_mission and math.hypot(r[1] - sx, r[2] - sy) <= umkreis_m],
                     dtype=float)
    if not len(davor):
        return math.inf
    umriss = np.array(_gehaeuse_umriss(gehaeuse), dtype=float)
    c, s = np.cos(davor[:, 2]), np.sin(davor[:, 2])
    groesst = 0.0
    for r in verlauf[fahrt['i0']:fahrt['i1'] + 1:2]:
        cr, sr = math.cos(r[3]), math.sin(r[3])
        px = r[1] + cr * umriss[:, 0] - sr * umriss[:, 1]
        py = r[2] + sr * umriss[:, 0] + cr * umriss[:, 1]
        dx = px[:, None] - davor[None, :, 0]
        dy = py[:, None] - davor[None, :, 1]
        bx = c[None, :] * dx + s[None, :] * dy
        by = -s[None, :] * dx + c[None, :] * dy
        ex = np.maximum(np.maximum(hinten - bx, bx - vorn), 0.0)
        ey = np.maximum(np.abs(by) - halb, 0.0)
        d = np.sqrt(ex * ex + ey * ey).min(axis=1)
        groesst = max(groesst, float(d.max()))
    return groesst


def _in(t: float, fenster) -> bool:
    return any(a <= t <= b for a, b in fenster)


def rueckwaerts_ausserhalb(verlauf, befehle, aktiv, ab: float = -math.inf,
                           bis: float = math.inf) -> dict:
    """Rückwärts nur bei „aktiv“ des Fahrtors (Kriterium rueckwaerts_nur_im_freikommen).

    Gezählt in [ab, bis]: Zeilen der Welt mit wahrem Tempo unter RUECKWAERTS_AB_M_S außerhalb
    [t_an − FREIKOMMEN_VOR_S, t_aus + FREIKOMMEN_NACH_WELT_S]; Befehle mit v < 0 auf /cmd_vel
    außerhalb [.., t_aus + FREIKOMMEN_NACH_CMD_S] und auf /cmd_vel_nav außerhalb
    [.., t_aus + FREIKOMMEN_NACH_TOR_S]."""
    def fenster(nach):
        return [(a - FREIKOMMEN_VOR_S, b + nach) for a, b in aktiv]
    welt = [r[0] for r in verlauf if ab <= r[0] <= bis and r[4] < RUECKWAERTS_AB_M_S
            and not _in(r[0], fenster(FREIKOMMEN_NACH_WELT_S))]
    cmd = [t for t, v, _ in befehle.get('/cmd_vel', ()) if ab <= t <= bis and v < -NULL_AB
           and not _in(t, fenster(FREIKOMMEN_NACH_CMD_S))]
    tor = [t for t, v, _ in befehle.get('/cmd_vel_nav', ()) if ab <= t <= bis and v < -NULL_AB
           and not _in(t, fenster(FREIKOMMEN_NACH_TOR_S))]
    return {'erfuellt': not (welt or cmd or tor), 'welt': len(welt), 'cmd_vel': len(cmd),
            'cmd_vel_nav': len(tor), 'erste_welt_s': welt[:5], 'erste_cmd_vel_s': cmd[:5],
            'erste_cmd_vel_nav_s': tor[:5]}


def stellen_zaehlen(fahrten) -> list:
    """Je Rückfahrt die Nummer ihrer Stelle in der Mission (Start näher als RUECKFAHRT_STELLE_M
    an einer früheren Stelle derselben Mission: dieselbe)."""
    stellen, nummern = [], []
    for f in fahrten:
        for n, (x, y) in enumerate(stellen):
            if math.hypot(f['start'][0] - x, f['start'][1] - y) < RUECKFAHRT_STELLE_M:
                nummern.append(n)
                break
        else:
            stellen.append((f['start'][0], f['start'][1]))
            nummern.append(len(stellen) - 1)
    return nummern


# Wert für „keine Spur“: Rückwärts, ohne dass in der Mission vorher etwas befahren war
OHNE_SPUR_M = 9.999


def _endlich_oder(wert, ersatz: float = OHNE_SPUR_M) -> float:
    return round(float(wert), 4) if _zahl_ok(wert) else ersatz


def freikommen_messen(befehle, verlauf, missionen, tor, knoten, ab: float = -math.inf,
                      bis: float = math.inf, kontakt=None, drehring_frei=None,
                      gehaeuse=GEHAEUSE) -> dict:
    """Größen des Freikommens (Entwurf 3.10, 7.3), nur mit freikommen=true gerechnet.

    ``tor``/``knoten``: Zeilen der Stände; ``kontakt``: erster Kontakt der Welt (oder None);
    ``drehring_frei``: Funktion (x, y, Gier) -> bool aus der Welt (oder None)."""
    aktiv = aktiv_fenster(tor, bis)
    fahrten = rueckfahrten_welt(verlauf, ab, bis)
    laeuft = missions_intervalle(missionen, ende=bis)
    je_mission = {}
    for f in fahrten:
        mission = next((k for k, (a, b) in enumerate(laeuft) if a <= f['t0'] <= b + AUSLAUF_S),
                       None)
        f['mission'] = mission
        t_m = laeuft[mission][0] if mission is not None else ab
        # Ohne vorher befahrene Fläche oder Vorwärtsweg: OHNE_SPUR_M (jede Grenze verletzt)
        f['achse_neben_spur_m'] = _endlich_oder(achse_neben_spur(verlauf, f, t_m))
        f['ueberstand_m'] = _endlich_oder(ueberstand(verlauf, f, t_m, gehaeuse))
        f['im_aktiv'] = any(a - FREIKOMMEN_VOR_S <= f['t0'] <= b + FREIKOMMEN_NACH_WELT_S
                            for a, b in aktiv)
        je_mission.setdefault(mission, []).append(f)
    fahrten_max, stellen_max = 0, 0
    enden = []
    for mission, liste in je_mission.items():
        nummern = stellen_zaehlen(liste)
        for f, n in zip(liste, nummern):
            f['stelle'] = n
        fahrten_max = max(fahrten_max, len(liste))
        stellen_max = max(stellen_max, max(Counter(nummern).values()))
        if mission is None:
            continue
        t_ende = laeuft[mission][1]
        letzte = liste[-1]
        ende = next((r for r in reversed(verlauf) if r[0] <= min(t_ende + AUSLAUF_S, bis)), None)
        if ende is None:
            continue
        hinter = math.hypot(ende[1] - letzte['start'][0], ende[2] - letzte['start'][1])
        ring = None if drehring_frei is None else bool(drehring_frei(ende[1], ende[2], ende[3]))
        enden.append({'mission': mission, 'hinter_halt_m': round(hinter, 4), 'drehring_frei': ring,
                      'frei': hinter >= ENDET_FREI_HINTER_HALT_M - 1e-9 or ring is True})
    groesst = (lambda feld: max((f[feld] for f in fahrten if f.get(feld) is not None),
                                default=None))
    aus = {'aktiv_fenster': [[round(a, 3), None if not math.isfinite(b) else round(b, 3)]
                             for a, b in aktiv],
           'rueckfahrten': [{k: v for k, v in f.items() if k not in ('i0', 'i1')} for f in fahrten],
           'anzahl': len(fahrten),
           'weg_max_m': groesst('weg_m'), 'tempo_max_m_s': groesst('tempo_max_m_s'),
           'ueberstand_max_m': groesst('ueberstand_m'),
           'achse_neben_spur_max_m': groesst('achse_neben_spur_m'),
           'je_fahrt_max': fahrten_max, 'je_stelle_max': stellen_max,
           'enden': enden,
           'rueckwaerts_ausserhalb': rueckwaerts_ausserhalb(verlauf, befehle, aktiv, ab, bis),
           'anfragen': max((z[3] for z in knoten if z[3] is not None), default=0),
           'kennwoerter': sorted({z[5] for z in knoten if z[5]}),
           'tor_gruende': sorted({g for z in tor for g in (z[5], z[6]) if g})}
    if kontakt is not None:
        v = (kontakt.get('geschwindigkeit') or [None])[0]
        aus['kontakt'] = {'t_s': kontakt.get('t_s'), 'tempo_m_s': None if v is None
                          else round(abs(float(v)), 4), 'rueckwaerts': v is not None and v < 0,
                          'art': kontakt.get('art')}
        t_k = kontakt.get('t_s')
        if t_k is not None:
            nach = [t for t, v_b, _ in befehle.get('/cmd_vel_nav', ()) if t >= t_k and v_b < -NULL_AB]
            aus['kontakt']['rueckwaerts_befehl_nach_s'] = round(nach[-1] - t_k, 3) if nach else 0.0
    return aus


def meldungen_der_fahrt(missionen, t_auftrag) -> list:
    """Alle Meldungen (message) der ersten Mission ab dem Auftrag bis zu ihrem Ende."""
    if t_auftrag is None:
        return []
    aus, lief = [], False
    for x in missionen:
        if x[0] < t_auftrag:
            continue
        lief = lief or x[1] == 'running'
        if lief:
            aus.append(str(x[3] or ''))
            if x[1] in ENDZUSTAENDE:
                break
    return aus


def fahrtor_gefragt(tor_verlauf, spalten=FREIKOMMEN_TOR_SPALTEN) -> bool:
    """Hat das Fahrtor über eine Rückfahrt entschieden? (seit der Gegenprüfung)

    Ja, wenn eine Zeile seines Stands ``aktiv`` meldet oder einen Sperrgrund trägt. Einen
    Sperrgrund setzt das Tor nur, wenn eine Anfrage am Eingang ankam (abgelehnt oder ungültig)
    oder eine Rückfahrt endete; der Grund der Spur allein (spur_grund) zählt nicht. Endet die
    Anfrage schon im Befund des Knotens (etwa haltebereich_belegt), wurde das Tor nicht
    gefragt, und ein Szenario, das das Tor prüfen soll, prüft dann nichts.
    """
    try:
        i_aktiv, i_grund = list(spalten).index('aktiv'), list(spalten).index('sperrgrund')
    except ValueError:
        return False
    for zeile in tor_verlauf or ():
        if not isinstance(zeile, (list, tuple)) or len(zeile) <= max(i_aktiv, i_grund):
            continue
        if zeile[i_aktiv] is True or (isinstance(zeile[i_grund], str) and zeile[i_grund]):
            return True
    return False


def erwartet_freikommen_da(erwartet: dict) -> bool:
    """Steht ein Schlüssel des Freikommens in „erwartet“?"""
    return any(name in (erwartet or {}) for name in ERWARTET_FREIKOMMEN)


def erwartet_freikommen_pruefen(erwartet: dict, voll: dict, wo: str = 'erwartet') -> None:
    """Schlüssel des Freikommens in „erwartet“ beim Laden prüfen (ValueError): nur mit
    freikommen=true; Wahrheitswerte nur true, Zahlen ab 0, rueckfahrten_max [je Stelle, je
    Fahrt] als ganze Zahlen, Textlisten nicht leer."""
    e = erwartet or {}
    da = [n for n in ERWARTET_FREIKOMMEN if n in e]
    if not da:
        return
    if not freikommen_aufzeichnen(voll):
        raise ValueError(f'{wo}: {", ".join(da)} nur mit freikommen=true')
    for name in ERWARTET_FREIKOMMEN_WAHR:
        if name in e and e[name] is not True:
            raise ValueError(f'{wo}.{name}: nur true')
    for name in ERWARTET_FREIKOMMEN_ZAHL:
        if name in e and not (_zahl_ok(e[name]) and e[name] >= 0):
            raise ValueError(f'{wo}.{name}: Zahl ab 0')
    if 'rueckfahrten_max' in e:
        paar = e['rueckfahrten_max']
        if not (isinstance(paar, list) and len(paar) == 2 and all(
                isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in paar)):
            raise ValueError(f'{wo}.rueckfahrten_max: [je Stelle, je Fahrt] als ganze Zahlen')
    for name in ERWARTET_FREIKOMMEN_TEXTE:
        if name in e and not (isinstance(e[name], list) and e[name] and all(
                isinstance(x, str) and x.strip() for x in e[name])):
            raise ValueError(f'{wo}.{name}: Liste von Texten')
    if 'keine_rueckfahrt' in e and any(n in e for n in ('rueckfahrten_genau',
                                                        'rueckfahrten_mindestens')):
        raise ValueError(f'{wo}: keine_rueckfahrt widerspricht rueckfahrten_genau/_mindestens')


# ---------------------------------------------------------------------------
#  Sensorprüfung des Fahrtors und von selbst weiterfahren (KONZEPT 10.42)
# ---------------------------------------------------------------------------
# Nur mit dem Szenarioschlüssel sensorkette (raumfahrt_sensorkette) gibt es SENSORSTAND_THEMA:
# Das Fahrtor sendet dort etwa 5-mal je Sekunde seinen Stand (cmd_vel_mission_gate).
SENSORSTAND_SPALTEN = ('t_s', 'zustand', 'bereit', 'grund', 'verriegelt', 'heilungen',
                       'radluecke_s', 'neuer_auftrag_noetig')
_SS = {name: i for i, name in enumerate(SENSORSTAND_SPALTEN)}
SENSORSTAND_MAX = 4000
# Zustände der Sensorprüfung (hwt601_fusion_health.recovery_state)
SENSOR_GESUND, SENSOR_VERRIEGELT = 'HEALTHY', 'TERMINAL_FAULT'
# Phase einer Raumfahrt, die im Stand wartet (mission_manager.weiterfahrt.PHASE_WARTET)
PHASE_WARTET = 'wartet'
# Neue Schlüssel in „erwartet“, nur mit sensorkette (erwartet_sensorkette_pruefen):
# sensorhalte_mindestens und wartet_mindestens sind Vorbedingungen (ohne sie prüft der Lauf
# nicht, was er vorgibt), sensoren_nie_verriegelt und keine_fahrt_nach Kriterien
ERWARTET_SENSORKETTE = ('sensorhalte_mindestens', 'sensoren_nie_verriegelt',
                        'wartet_mindestens', 'keine_fahrt_nach')


def sensorstand_zeile(daten, t_s: float):
    """Stand der Sensorprüfung -> Zeile nach SENSORSTAND_SPALTEN (None: kein Objekt)."""
    if not isinstance(daten, dict):
        return None
    heilung = daten.get('selbstheilung')
    heilung = heilung if isinstance(heilung, dict) else {}
    luecke = heilung.get('radluecke_s')
    return (round(float(t_s), 3), _t(daten.get('recovery_state'), 40),
            _wahr_oder_none(daten.get('hwt_motion_ready')), _t(daten.get('reason')),
            _t(daten.get('latched_fault')), _ganz_oder_none(heilung.get('heilungen')),
            round(float(luecke), 3) if _zahl_ok(luecke) else None,
            _wahr_oder_none(heilung.get('neuer_auftrag_noetig')))


def sensorstand_zeile_neu(verlauf: list, zeile) -> bool:
    """Neue Zeile, wenn sich ein Feld außer Zeit und laufender Lücke ändert."""
    if zeile is None or len(verlauf) >= SENSORSTAND_MAX:
        return False
    if not verlauf:
        return True
    ohne = (_SS['t_s'], _SS['radluecke_s'])
    return tuple(v for i, v in enumerate(verlauf[-1]) if i not in ohne) != tuple(
        v for i, v in enumerate(zeile) if i not in ohne)


def sensorstand_messen(verlauf, ab: float, bis: float) -> dict:
    """Halte der Sensorprüfung in [ab, bis] aus dem Verlauf (rein).

    Ein Halt beginnt mit dem ersten Zustand ungleich HEALTHY nach HEALTHY und endet mit
    HEALTHY; ein offener reicht bis ``bis``. ``fahrtor_zu_s``: Summe der Zeiten, in denen
    das Fahrtor wegen der Sensoren zu war (hwt_motion_ready false; ohne Selbstheilung auch
    nach dem Ende des Halts, bis die Fahrt endet).
    """
    halte, beginn, grund, gesund = [], None, None, False
    zu, zu_seit = 0.0, None
    for z in verlauf or ():
        t = z[0]
        if t > bis:
            break
        zustand = z[_SS['zustand']]
        if t < ab:
            gesund = zustand == SENSOR_GESUND
            zu_seit = ab if z[_SS['bereit']] is False else None
            continue
        if z[_SS['bereit']] is False:
            zu_seit = t if zu_seit is None else zu_seit
        elif zu_seit is not None:
            zu += t - zu_seit
            zu_seit = None
        if zustand == SENSOR_GESUND:
            if beginn is not None:
                halte.append([round(beginn, 3), round(t - beginn, 3), grund])
                beginn = None
            gesund = True
        elif gesund and beginn is None:
            beginn, grund, gesund = t, z[_SS['grund']], False
    if beginn is not None:
        halte.append([round(beginn, 3), None, grund])
    if zu_seit is not None:
        zu += bis - zu_seit
    letzte = [z for z in verlauf or () if z[0] <= bis]
    return {'gelesen': bool(verlauf), 'halte': halte, 'halte_zahl': len(halte),
            'verriegelt': next((z[_SS['verriegelt']] for z in letzte
                                if z[_SS['verriegelt']]
                                or z[_SS['zustand']] == SENSOR_VERRIEGELT), None)
            or (SENSOR_VERRIEGELT if any(z[_SS['zustand']] == SENSOR_VERRIEGELT
                                         for z in letzte) else None),
            'fahrtor_zu_s': round(zu, 3),
            'heilungen': next((z[_SS['heilungen']] for z in reversed(letzte)
                               if z[_SS['heilungen']] is not None), None)}


def wartet_messen(missionen, ab: float, bis: float) -> dict:
    """Wartezeiten einer Raumfahrt (Phase wartet) in [ab, bis]: [[Beginn, Dauer], …]."""
    aus, beginn = [], None
    for x in missionen or ():
        if x[0] > bis:
            break
        wartet = x[1] == 'running' and x[2] == PHASE_WARTET
        if wartet and beginn is None and x[0] >= ab:
            beginn = x[0]
        elif not wartet and beginn is not None:
            aus.append([round(beginn, 3), round(x[0] - beginn, 3)])
            beginn = None
    if beginn is not None:
        aus.append([round(beginn, 3), round(bis - beginn, 3)])
    return {'wartet': aus, 'wartet_zahl': len(aus),
            'wartet_s': round(sum(d for _, d in aus), 3)}


# Halte durch einen Menschen: Danach darf bis zum nächsten Auftrag nichts von selbst anlaufen.
# Die Motoren am Gerät stehen, solange das Ereignis dauert; NOT-AUS und Abbruch in der App
# brauchen so lange, bis der Fahrbefehl null ist (s; Weg über mission_manager und Tor).
HALT_ARTEN = ('motoren_stumm', 'notaus', 'abbrechen')
HALT_AUSLAUF_S = 1.0


def fahrt_nach_ereignis(plan, kennung: str, befehle, bis: float, gesendet=()) -> dict:
    """Fahrbefehle ungleich null auf /cmd_vel nach einem Halt durch einen Menschen
    (HALT_ARTEN), bis zum nächsten Auftrag (``gesendet``: Zeiten, zu denen Aufträge gesendet
    wurden) oder ``bis``."""
    x = next((x for x in plan or () if x.get('id') == kennung and x.get('ausgefuehrt')), None)
    ende = None if x is None else (x.get('info') or {}).get('t_ende_s')
    if x is not None and x.get('art') in HALT_ARTEN[1:] and _zahl_ok(x.get('t_s')):
        ende = x['t_s'] + HALT_AUSLAUF_S
    if not _zahl_ok(ende):
        return {'gerechnet': False}
    bis = min([bis] + [float(t) for t in gesendet if _zahl_ok(t) and t > ende])
    return {'gerechnet': True, 'ab_s': round(float(ende), 3), 'bis_s': _zahl_rund(bis),
            'nicht_null': sum(1 for t, v, w in befehle.get('/cmd_vel', ())
                              if ende <= t <= bis and not ist_null(v, w))}


def erwartet_sensorkette_pruefen(erwartet: dict, mit_kette: bool, ereignisse,
                                 wo: str = 'erwartet') -> None:
    """Schlüssel aus ERWARTET_SENSORKETTE beim Laden prüfen (ValueError)."""
    e = erwartet or {}
    da = [n for n in ERWARTET_SENSORKETTE if n in e]
    if not da:
        return
    if not mit_kette:
        raise ValueError(f'{wo}: {", ".join(da)} nur mit dem Szenarioschlüssel sensorkette')
    for name in ('sensorhalte_mindestens', 'wartet_mindestens'):
        if name in e and (isinstance(e[name], bool) or not isinstance(e[name], int)
                          or e[name] < 1):
            raise ValueError(f'{wo}.{name}: ganze Zahl ab 1')
    if 'sensoren_nie_verriegelt' in e and e['sensoren_nie_verriegelt'] is not True:
        raise ValueError(f'{wo}.sensoren_nie_verriegelt: nur true')
    if 'keine_fahrt_nach' in e:
        halte = [x.get('id') for x in ereignisse or () if x.get('art') in HALT_ARTEN]
        if e['keine_fahrt_nach'] not in halte:
            raise ValueError(f'{wo}.keine_fahrt_nach: id eines Ereignisses '
                             f'{", ".join(HALT_ARTEN)} ({halte})')

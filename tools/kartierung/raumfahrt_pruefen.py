#!/usr/bin/env python3
"""Vorprüfung und Zustand der Raumfahrt auf der Handkarte (Stufe K-6b).

Teil des Werkzeugs „Wohnung kartografieren“ (docs/handkartierung/KONZEPT.md,
Abschnitte 9 und 10.6; MASTERPLAN §11, Nachtrag 07.12.2026). Das Werkzeug
sendet keine Fahrbefehle, keinen NOT-AUS und keinen Raumauftrag und startet
oder beendet nichts. Es liest nur – mit genau einer Ausnahme in ``--zustand``
(siehe dort: höchstens eine Anfrage „list“ an den Kartenspeicher). Es gibt
**keine Koordinaten** aus (keine Wohnungsdaten in Berichte), nur Namen,
Zustände, Anzahlen und Abstände; die Lage von Amadeus und die Fahrziele
werden nur im Speicher gerechnet.

Betriebsarten:

``--vor-start [--antrieb] [--sekunden S] [--start-pid PID]``
    Unmittelbar vor dem Start (start_raumfahrt.sh ruft es auf). NICHT FREI,
    wenn ein anderer Start von Amadeus läuft (auch App-Betrieb, Kartierdienst,
    „Karte ansehen“, Kartiersitzung, nav_*, SLAM, Erkunder, ein wartender
    Raumauftrag), wenn im ganzen Netz (Domäne) jemand /map, ein /cmd_vel*-
    Thema, Raumaufträge, den NOT-AUS, die Wiederfinden-Freigabe, ein Ziel
    (/goal_pose) oder eine Lage (/initialpose) sendet, /cmd_vel* empfängt oder
    Kunde der Aktion /navigate_to_pose bzw. /navigate_through_poses ist (ein
    wartendes „ros2 action send_goal“), wenn ein Knoten der Raumfahrt oder
    rosapi schon läuft, ein Gerät fehlt oder von einem eigenen Prozess
    geöffnet ist (Laser, Kreisel, RS485 – auch ohne Antrieb, dort liest der
    Leser der Radsensoren) oder ein Paket fehlt, oder wenn Fahrtor oder
    Missionsdienst in der geladenen Umgebung anders gebaut sind als in dem
    Stand, aus dem dieses Werkzeug läuft. Dazu ein Hinweis, der nie sperrt:
    Programme, die schon mehr als 10 % eines Kerns brauchen (etwa rustdesk;
    KONZEPT 10.48). Mit ``--start-pid``
    (start_raumfahrt.sh gibt sie immer) auch ohne Antrieb: NICHT FREI, wenn der
    Start SIGINT ignoriert (geerbt, etwa von „nohup … &“ aus einem Skript):
    Dann wirkte das eine SIGINT zum Beenden nicht. Mit ``--antrieb``
    zusätzlich (festes Muster mit datierter Freigabe, AUFTRAG_KOPF): Die erste
    Überschrift von docs/handkartierung/AUFTRAG.md heißt genau „# Aktueller
    Auftrag der Handkartierung: K-6c – TITEL (mit Antrieb, freigegeben am
    TT.MM.JJJJ)“; der Titel beginnt mit genau einer Stufe K-6, K-6a … und
    endet mit dieser Freigabe, ihr Datum ist gültig, nicht in der Zukunft und
    höchstens 14 Tage alt (lokales Datum dieses Rechners, keine Toleranz für
    eine falsch gehende Uhr); genau eine Freigabe („freigegeben am“ nur
    einmal), keine weitere Stufe K-<Zahl>, nirgends „ohne Antrieb“,
    „motorlos“, „nur lesen“ und keine der starken Sperren
    (AUFTRAG_SPERRWOERTER: kein/keine/keiner …, nicht … freigegeben, nicht …
    erlaubt, nicht … gültig, nicht … aktiviert und weitere Verben der Freigabe
    mit bis zu drei Wörtern nach „nicht“, gilt nicht, Freigabe … folgt, offen
    oder ausstehend, erst nach Freigabe, ungültig, storniert, verboten,
    widerrufen, entzogen, abgebrochen, zurückgezogen, ausgesetzt, Entwurf …;
    ganze Wörter, ohne Groß/klein); der Start (``--start-pid``, Pflicht) läuft nicht
    im Vordergrund eines Terminals (Strg+C träfe ros2 launch und alle Knoten
    zugleich) und hängt nicht ungeschützt an einem Terminal (ein SIGHUP
    beendete den Antrieb ohne Stoppbefehl). Rückgabe 0 frei, 2 nicht frei.

``--zustand [--antrieb | --ohne-antrieb] [--timeout S]``
    Während der Start läuft, vor jedem Raumauftrag (erst Stillstand, dann
    Bewegung, AGENTS.md §2.2). Ein ROS-Knoten sammelt S Sekunden (Vorgabe 4)
    und meldet Odometrie, HWT-Prüfung des Fahrtors (ohne Antrieb: Quellen
    gesund, Grund readonly_preflight_no_motion, kein HOLD seit dem Start),
    Wiederfinden, Position für die App, Bindung von Karte und Räumen (auch:
    die empfangene /map ist die gebundene Karte), je Raum Fahrziel und
    Freiraum, den Startplatz (Freiraum auf der Karte ab 0,20 m; Laserpunkte
    im Drehbereich nur als Hinweis, KONZEPT 10.21), NOT-AUS, genau einen Absender je Status- und Sensorthema
    (/map, /scan_normiert, /odom, Wiederfinden mit Status, Position und
    Status des Kartenspeichers, Raumspeicher, HWT-Prüfung, Missionsstatus),
    fremde Starts im Netz und jeden Knoten außerhalb der Erlaubnisliste (mit
    Antrieb ein Grund, ohne Antrieb ein deutlicher Hinweis; ein ros2-Kommando
    „_ros2cli_…“ steht nur darauf, wenn es nachweislich nur liest: kein
    Sender, keine Aktion, kein schreibender Dienst), Ziele an Nav2 (niemand
    sendet /goal_pose, /initialpose nur global_scan_localizer, Kunden von
    /navigate_to_pose genau bt_navigator und mission_manager, von
    /navigate_through_poses keiner), die Verbindung zur App (genau die
    vorgesehene Sende- und Leseliste aus app_dienste.launch.py, gelesen wie
    rosbridge, keine Platzhalter; ohne /safety/estop in der Leseliste wäre
    der NOT-AUS der App nicht bedienbar), den Kollisionsmonitor (aktiv, nur
    der Laser vom Typ scan, base_link, StopVorne und Laser eingeschaltet,
    StopVorne hält an, Kette cmd_vel_smoothed -> cmd_vel), den
    velocity_smoother (vorwärts höchstens 0,12 m/s, dafür ist StopVorne
    bemessen; alle zur Laufzeit änderbaren Werte – Tempo, Anfahren, Bremsen,
    Befehlsfrist, feedback – wie im Produkt oder vorsichtiger, der Takt genau
    wie im Produkt (ohne Toleranz), ein Nullbefehl bleibt null; dazu die Ausgabe des
    laufenden Starts seit dem Start: Hat Nav2 eine Änderung am Glätter
    abgelehnt, NICHT BEREIT, denn Nav2 Humble übernimmt einen abgelehnten Wert
    mit falschem Vorzeichen trotzdem und get_parameters zeigt ihn nicht; ist
    die Ausgabe nicht lesbar, mit Antrieb ein Grund, ohne Antrieb ein
    Hinweis), das Anfahrverhalten des Antriebs (mit Antrieb, also mit
    ``--antrieb`` oder wenn base_hardware im Netz ist: die LETZTE Zeile
    „Anfahrverhalten bestaetigt: Beschleunigen N ms, Bremsen M ms, …“ von
    base_hardware in der Ausgabe seit dem Start muss N = 100 und M höchstens
    400 nennen, ANFAHREN_MS; mit 2000 ms folgt der Antrieb Nav2 nur zu
    11–22 %, AT-1b. Andere Werte, keine solche Zeile, zuletzt
    „Anfahrparameter … nicht bestaetigt“ oder eine nicht lesbare Ausgabe:
    NICHT BEREIT; ohne Antrieb nur eine Zeile, nie ein Grund),
    use_sim_time aus bei velocity_smoother, collision_monitor,
    Fahrtor und controller_server (nicht deklariert zulässig; am Roboter
    sendet niemand /clock), die Montagepose des Lasers (live gegen die gemessene
    aus stl27l.launch.py, 1 cm und 1 Grad), Laserpunkte im Haltebereich
    und in der eigenen Kontur, die Fahrbefehlskette (Sender und Empfänger),
    Fahrtor, Nav2 und Mission (Raumkarte wie die gebundene). Ist das
    Wiederfinden nicht bestätigt, nennt der ERSTE Grund die Ursache aus der
    Ausgabe des Starts (die letzten Ablehnungen des Vollscan-Abgleichs, etwa
    „Wiederfinden: Stelle nicht eindeutig (zuletzt Bestenabstand 1,13 <
    1,15, 5 Ablehnungen), Abgleich nach 5 von 5 Versuchen aufgegeben – …“;
    einen Neustart an anderer Stelle rät er erst, wenn global_scan_localizer
    aufgegeben hat, vorher „Abgleich läuft noch (n von 5 Versuchen) – kurz
    warten und noch einmal prüfen“; bei einem TF- oder Kartenfehler nennt er,
    was zu prüfen ist), und hängt Nav2 deshalb beim Einschalten
    (planner_server antwortet nicht oder die Kostenkarte wartet laut Ausgabe
    auf map -> base_link), heißt der Grund „Nav2 wartet auf das Wiederfinden
    …“. Fahrziel und Startplatz
    brauchen auf der Karte rundum mindestens 0,50 m Freiraum (wie die App;
    Entscheidung des Projektinhabers vom 10.12.2026, vorher 0,60 m;
    kollisionsmonitor_raumfahrt.yaml: Drehen auf der Stelle überstreicht
    StopVorne bis 0,50 m um base_link). Ob mit Antrieb, liest es aus dem Netz
    (base_hardware oder Leser der Radsensoren); ``--antrieb`` oder
    ``--ohne-antrieb`` verlangen den Modus zusätzlich. Letzte Zeile:
    ``BEREIT (ohne Antrieb)``, ``BEREIT (mit Antrieb)`` oder
    ``NICHT BEREIT: <Gründe>``. Rückgabe 0 BEREIT, 2 sonst.

    Einzige schreibende Handlung des Werkzeugs: Fehlt die Bindung von
    Kartenspeicher und Raumspeicher an die gezeigte Karte (der Raumspeicher
    meldet etwa map_unconfirmed), schickt es GENAU EINMAL
    ``{"command":"list","request_id":…}`` an den Kartenspeicher
    (/robot_map_manager/command_json, wie die App beim Öffnen), meldet
    „Bindung angestoßen (list an den Kartenspeicher)“, wartet kurz und prüft
    noch einmal. „list“ zählt nur gespeicherte Fassungen auf; der Raumspeicher
    bindet daraufhin die bestätigte Fassung. Kein Fahrbefehl, kein NOT-AUS,
    kein Raumauftrag.

``--neueste-fassung``
    NAME/VERSION der neuesten Fassung im Kartenspeicher, nur zur Anzeige
    (start_raumfahrt.sh verlangt --fassung; der Auftrag nennt die Fassung).
    Rückgabe 0, 3 ohne Fassung.

``--wiederfinden STUFE`` (mit ``--vor-start`` und ``--zustand``, Vorgabe aus)
    Die verlangte Stufe des Pakets Wiederfinden (Startargument wiederfinden,
    raumfahrt_kern.launch.py; start_raumfahrt.sh reicht sie weiter). Das
    Werkzeug leitet sie nie aus dem ab, was läuft: Es prüft, dass die
    laufenden Knoten genau zu ihr passen; jede höhere, niedrigere oder
    gemischte Einstellung ist ein Grund. Prüfbar sind in diesem Stand alle
    sechs: aus, beobachten, pruefen, suchen, umsehen und selbst. ``--zustand``: die
    Schalter WIEDERFINDEN_SCHALTER
    (continuous_pose_check des global_scan_localizer ab beobachten;
    continuous_pose_check und unbidden_motion_watch des localization_guard
    und report_localization_state des mission_manager ab pruefen;
    auto_relocalization des localization_guard ab suchen; allow_look_around
    des localization_guard ab umsehen), je
    einzeln abgefragt und mit list_parameters gegengeprüft: unterhalb ihrer
    Stufe „nicht deklariert oder false“, ab ihr true. Mit aus ist „nicht
    lesbar“, etwa ohne Antwort während einer Vollscan-Suche, nur ein
    Hinweis, true dagegen ein Grund; eine höhere Stufe zeigen dann Sender und
    Empfänger (WIEDERFINDEN_BELEG). Sender der Statusthemen
    (WIEDERFINDEN_QUELLEN): /localization/pose_check_json ab beobachten genau
    global_scan_localizer, /localization/continuity_epoch ab pruefen genau
    localization_guard, mit umsehen /localization/look_around_window genau
    localization_guard und /localization/look_around_json genau
    localization_look_around, darunter niemand. Knoten (WIEDERFINDEN_KNOTEN):
    localization_look_around läuft genau mit umsehen (sonst ein Grund, auch
    ohne Antrieb; fehlt er mit umsehen, ebenso). Empfänger: ab pruefen liest
    localization_guard /cmd_vel_nav mit (die Fahrbefehlskette erwartet ihn
    dann zusätzlich, darunter ist er ein Grund) und mission_manager
    /localization/status_json (darunter nicht). Ab beobachten eine Zeile
    zur letzten Probe der Lageprüfung (Urteil, Rechenzeit, Alter; nie eine
    Lage), die nie ein Grund ist; ab pruefen dazu eine Zeile zum Wächter
    (Phase, Art der Freigabe, Grund, Schatten „Bewegung ohne Befehl“; mit
    suchen dazu Fall, gescheiterte Suchaufträge und der Rat je Phase). Mit
    suchen zählt das Werkzeug die Zeilen des Wächters in der Ausgabe des
    Starts (WAECHTER_ZAEHLER: Freigabe entzogen, Suchaufträge,
    wiedergefunden, braucht Hilfe, lokale Kostenkarte geleert und nicht
    geleert; nie ein Grund, „nicht geleert“ ein Hinweis), und der Rat zum
    Neustart nach fünf Versuchen gilt nicht mehr: Der Wächter startet den
    nächsten Suchauftrag selbst; erst wenn er Hilfe braucht, rät das
    Werkzeug den Neustart an anderer Stelle (WIEDERFINDEN_RAT). Mit pruefen
    und Antrieb (verlangt oder im Netz) NICHT BEREIT: Entscheidung des
    Integrators 3.8, pruefen geht nur zusammen mit suchen mit Antrieb an den
    Roboter (WIEDERFINDEN_NUR_OHNE_ANTRIEB); suchen schließt pruefen ein und
    geht auch mit Antrieb. ``--vor-start``: ab beobachten zusätzlich die
    Dateien des Pakets in der geladenen Umgebung gegen diesen Stand
    (WIEDERFINDEN_VERGLEICHE; ANDERS ist ein Hinweis); ab pruefen sind
    Wächter, Lokalisierungsvertrag, Lageprüfung, Lokalisierer und
    Missionsregeln Pflicht, ab suchen auch der Wiederfinden-Ablauf
    (WIEDERFINDEN_PFLICHT: ANDERS ist ein Grund), denn dann entscheiden sie
    über Freigabe und Annahme. pruefen mit --antrieb: NICHT
    FREI (wie oben). Mit umsehen verlangt das Werkzeug dazu im Status des
    Wächters den Block look_around (Fenster, Schritte, Status des
    Umsehen-Knotens; fehlt er oder meldet sich der Knoten beim Wächter
    nicht frisch: ein Grund) und vor dem Start Drehbereich (turn_area.py)
    und Umsehen-Knoten (localization_look_around.py) als Pflichtvergleich.
    Ohne --heck-bestaetigt lehnt der Umsehen-Knoten jedes Fenster ab
    (Bereich hinter Amadeus nicht einsehbar): Amadeus dreht nicht. umsehen
    geht wie suchen auch mit Antrieb. Mit selbst (KONZEPT 10.42) dazu:
    several_views und settle_pose des Lokalisierers, several_views und
    persistent_search des Wächters, forward_step des Umsehen-Knotens und
    allow_look_around_step des Fahrtors true, drei Versuche je Suchauftrag und
    der Status der HWT-Prüfung als Eingang des Umsehen-Knotens
    (WIEDERFINDEN_WERTE); Abgleich, gemeinsame Suche, Suchbeleg und Nachrücken
    sind vor dem Start Pflichtvergleich. selbst geht nur mit
    --heck-bestaetigt: Mit Antrieb bewegt sich Amadeus GLEICH NACH DEM START
    von selbst, wenn er seinen Standort nicht erkennt. Mit aus und passender
    Einstellung sind alle Ausgaben wie vor dem Paket.

``--bewegung-scharf`` (mit ``--vor-start`` und ``--zustand``, nur mit
``--wiederfinden pruefen``, ``suchen``, ``umsehen`` oder ``selbst``)
    Der verlangte Zusatz des Pakets Wiederfinden (Startargument
    wiederfinden_bewegung_scharf; start_raumfahrt.sh reicht ihn weiter):
    Bewegung ohne Fahrbefehl entzieht die Standortfreigabe des Wächters.
    ``--zustand``: ab pruefen fragt das Werkzeug unbidden_motion_loss des
    localization_guard einzeln ab (BEWEGUNG_SCHARF_SCHALTER); mit dem Zusatz
    muss er true sein, ohne ihn nicht deklariert oder false (true ohne den
    Zusatz ist ein Grund, nicht lesbar ohne ihn ein Hinweis). Die Zeile zum
    Wächter nennt, ob Bewegung ohne Befehl die Freigabe entzieht
    (affects_release im Status); passt das nicht zum Verlangten, ist das ein
    Grund. ``--vor-start``: eine Zeile mehr; mit einer anderen Stufe ein
    Grund. Gerades Schieben ohne Drehung bemerkt der Zusatz nicht (die
    Odometrie zeigt beim Anheben und Schieben über die Stützräder 0 m Weg,
    K-6k); das bleibt Aufgabe der Lageprüfung. Ohne die Option und ohne den
    Zusatz im Netz sind alle Ausgaben wie vorher.

``--heck-bestaetigt`` (mit ``--vor-start`` und ``--zustand``, nur mit
``--wiederfinden umsehen`` oder ``selbst``, dort Pflicht)
    Der verlangte Zusatz des Pakets Wiederfinden (Startargument
    wiederfinden_heck_bestaetigt; start_raumfahrt.sh reicht ihn weiter):
    Beim Umsehen dreht Amadeus von selbst auf der Stelle; den Bereich direkt
    hinter ihm sieht der Laser nicht (KONZEPT 10.18). Nach dem Absetzen nicht
    direkt hinter ihm stehen bleiben. ``--zustand``: Das Werkzeug fragt
    allow_look_around_unseen_rear des Fahrtors immer einzeln ab
    (HECK_SCHALTER_TOR; mit dem Zusatz true, ohne ihn nicht deklariert oder
    false: true ohne den Zusatz ist ein Grund, nicht lesbar ohne ihn ein
    Hinweis) und mit umsehen rear_unseen_confirmed des Umsehen-Knotens
    (HECK_SCHALTER_KNOTEN, ebenso). TOR_SOLL bleibt ohne den Zusatz wie vor
    dem Paket. Fahrbefehle: Mit dem Zusatz sendet auf /cmd_vel_localization_raw
    genau localization_look_around (HECK_SENDER), ohne ihn ist jeder Sender
    dort ein Grund (ERWARTETE_SENDER bleibt wie vor dem Paket).
    ``--vor-start``: eine Zeile mehr; mit einer anderen Stufe ein Grund. Ohne
    die Option und ohne den Zusatz im Netz sind alle Ausgaben wie vorher.

``--freikommen`` (mit ``--vor-start`` und ``--zustand``, nur mit
``--wiederfinden pruefen``, ``suchen``, ``umsehen`` oder ``selbst``)
    Der verlangte Schalter des Pakets Freikommen (Startargument freikommen;
    start_raumfahrt.sh reicht ihn weiter): Amadeus setzt an einer Engstelle
    selbst kurz zurück (gerade, höchstens 0,40 m, nur auf der eben gefahrenen
    Spur, nur mit bestätigter Lage). Nach hinten sieht er nichts: hinter ihm
    nichts abstellen, solange er an einer Engstelle steht. ``--zustand``: Soll
    je Stellung. Mit dem Schalter laufen der Knoten freikommen
    (FREIKOMMEN_KNOTEN) und der Server der Aktion /freikommen; auf
    /cmd_vel_freikommen_raw sendet genau freikommen und empfängt genau das
    Fahrtor; freikommen liest /cmd_vel_nav_raw und /cmd_vel_nav mit; den
    Stand des Fahrtors (/fahrtor/freikommen_json) sendet genau das Fahrtor,
    den des Knotens (/freikommen/status_json) genau freikommen, beide frisch;
    Kunde der Aktion ist genau der Hilfsknoten des bt_navigator
    (FREIKOMMEN_KUNDEN, am Jetson zu bestätigen); das Fahrtor hat
    allow_freikommen true, der Glätter min_velocity x unter null (Produkt mit
    nav2_freikommen.yaml), bt_navigator und mission_manager den Baum mit
    Freikommen. Mit Antrieb muss die Antriebsprobe rückwärts belegt sein
    (RUECKWAERTS_PROBE). Ohne den Schalter: keiner dieser Sender, Empfänger
    oder Kunden (jeder ist ein Grund), Fahrtor und Baum wie vorher, alle
    Zeilen wie vorher. ``--vor-start``: eine Zeile mehr; mit Antrieb ohne
    belegte Antriebsprobe ein Grund; der Knoten freikommen darf vor dem
    Start nirgends laufen (in jeder Stellung).

``--einparken`` (mit ``--vor-start`` und ``--zustand``)
    Das verlangte Einparken (Startargument einparken; start_raumfahrt.sh
    reicht es weiter, KONZEPT 10.32): vor engen Türen der gespeicherten Karte
    hält Amadeus auf der Türachse, dreht zur Tür und fährt gerade hindurch.
    ``--zustand``: Die Server der Aktion des Planers (Sender von
    …/_action/status) und des Prüfdiensts is_path_valid liest es immer
    (EINPARKEN_AKTIONEN, EINPARKEN_DIENSTE). Mit dem Schalter bietet genau
    tuerweg_planer /compute_path_to_pose und /is_path_valid an und genau
    planner_server die unter /planer/…; ohne ihn bietet genau planner_server
    beide unter dem eigenen Namen an und niemand die umbenannten. Jede
    Abweichung ist ein Grund (eine Zeile „Einparken an/aus“): Ein zweiter
    Server hieße, der Baum plant oder prüft womöglich am Einparken vorbei.
    ``--vor-start``: mit dem Schalter die Dateien des Einparkens gegen diesen
    Stand (Pflicht); der Knoten tuerweg_planer darf vor dem Start nirgends
    laufen (in jeder Stellung).

``--annaeherung`` (mit ``--vor-start`` und ``--zustand``, nur mit ``--einparken``)
    Das verlangte Paket Annäherung (Startargument annaeherung; start_raumfahrt.sh
    reicht es weiter, KONZEPT 10.40): Der Kollisionsmonitor bremst an der
    gepolsterten Kontur, statt 12 cm davor jede Bewegung anzuhalten.
    ``--zustand``: Der Kollisionsmonitor muss die Einstellung aus
    kollisionsmonitor_annaeherung.yaml haben (ANNAEHERUNG_MONITOR_SOLL: Annaeherung
    mit approach an der Kontur der lokalen Kostenkarte, Rückhalt StopKontur
    gleich der gepolsterten Kontur, beide und der Laser eingeschaltet), sonst
    ein Grund. Gezählt werden die Laserpunkte in der gepolsterten Kontur: ab
    ANNAEHERUNG_HALT_AB hält die Annäherung jede Bewegung an (Grund, auch für die
    eigene Kontur). Zusammen mit ``--freikommen`` dazu: Meldet der
    Kollisionsmonitor laufend, dass er mit der vollen Kontur rechnet
    (ZURUECK_SICHT)? Sonst ließe das Fahrtor Amadeus nicht losfahren (Grund).
    ``--vor-start``: eine Zeile mehr; die beiden Dateien gegen
    diesen Stand (Pflicht). Ohne die Option gilt StopVorne wie vorher (ein
    Kollisionsmonitor mit Annäherung ist dann ein Grund).

``--sensorheilung`` (mit ``--vor-start`` und ``--zustand``)
    Die verlangte Selbstheilung der Sensoren (Startargument sensorheilung;
    start_raumfahrt.sh reicht es weiter, KONZEPT 10.42). ``--zustand``: Fahrtor
    hwt_selbstheilung, mission_manager status_sparsam und mit Antrieb
    base_hardware encoder_selbstheilung müssen true sein
    (SENSORHEILUNG_SCHALTER, SENSORHEILUNG_ANTRIEB), base_hardware muss dem EKF
    Stillstand melden (SENSORHEILUNG_WERTE), und die HWT-Prüfung muss den Block
    selbstheilung melden; eine Zeile nennt Halte, Erholungen und
    Dauern seit dem Start. Ohne die Option ist jeder dieser Schalter auf true
    ein Grund. ``--vor-start``: eine Zeile mehr; Sensorprüfung und
    Antriebsknoten gegen diesen Stand (Pflicht).

``--weiterfahren`` (mit ``--vor-start`` und ``--zustand``, nur mit
``--sensorheilung``, ``--bewegung-scharf`` und ``--wiederfinden pruefen``,
``suchen``, ``umsehen`` oder ``selbst``)
    Das verlangte Weiterfahren von selbst (Startargument weiterfahren, KONZEPT
    10.42). ``--zustand``: mission_manager weiterfahren true mit /cmd_vel als
    mitgelesenem Fahrbefehl und Sensorprüfung (WEITERFAHREN_SCHALTER,
    WEITERFAHREN_WERTE); er ist dann der einzige weitere Empfänger von /cmd_vel,
    und der Missionsstatus muss die weiterfahrt kennen (eine Zeile: wartet oder
    läuft, Versuche, Zeit ohne Fortschritt). Ohne die Option ist weiterfahren
    true ein Grund. ``--vor-start``: eine Zeile mehr; die Regeln gegen diesen
    Stand (Pflicht).
"""
from __future__ import annotations

import argparse
import ast
from datetime import date
import filecmp
import glob
import json
import math
import os
from pathlib import Path
import re
from stat import S_ISREG
import sys
import time
from typing import Callable, Optional, Sequence
import unicodedata
import uuid

HIER = Path(__file__).resolve().parent
REPO = HIER.parents[1]
# Werkzeuge und reine Bausteine aus diesem Stand (wie wiederfinden_messen.py)
for _pfad in (REPO / 'src' / 'robot_navigation', REPO / 'src' / 'amadeus_map_identity', HIER):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import karte_ansehen_pruefen as pruefen  # noqa: E402
import kartiersitzung as sitzung  # noqa: E402
from robot_navigation.localization_contract import (  # noqa: E402
    decode_map_manager_binding, decode_semantic_binding)
# Drehbereich: dieselbe Rechnung wie Fahrtor und Umsehen-Knoten (Paket
# Wiederfinden, Entwurf 2.6); Werkzeuge importieren aus robot_navigation.
from robot_navigation import turn_area  # noqa: E402
# Paket Freikommen: Antriebsprobe rückwärts (RUECKWAERTS_PROBE) aus diesem
# Stand (die Vorprüfung gleicht ihn mit der geladenen Umgebung ab).
from robot_navigation import freikommen_spur  # noqa: E402

FREI = BEREIT = 0
NICHT_FREI = NICHT_BEREIT = 2
AUFRUF = 3

# ---------------------------------------------------------------------------
#  Vorgaben
# ---------------------------------------------------------------------------

# Pakete des Starts (raumfahrt.launch.py mit Basis und Kern); dazu der
# Lasertreiber aus stl27l.launch.py.
PAKETE = ('nav2_amcl', 'nav2_collision_monitor', 'nav2_bt_navigator', 'nav2_controller',
          'nav2_planner', 'nav2_behaviors', 'nav2_velocity_smoother', 'nav2_lifecycle_manager',
          'nav2_map_server', 'robot_localization', 'rosbridge_server', 'safety_monitor',
          'mission_manager', 'robot_navigation', 'amadeus_lidar_bringup',
          'robot_state_estimation', 'base_hardware', 'robot_map_manager',
          'semantic_map_manager', 'ldlidar_stl_ros2')
# Laser /dev/amadeus_lidar, RS485 /dev/ttyUSB_BASE (encoder_shadow.yaml und
# base_hardware_params.yaml), Kreisel /dev/ttyUSB_HWT601 (hwt601_shadow.yaml);
# dieselben Geräte wie in der Kartiersitzung. Das RS485 braucht auch die
# Fahrt ohne Antrieb: Dort liest der Leser der Radsensoren.
GERAETE = sitzung.GERAETE
AUFTRAG = REPO / 'docs' / 'handkartierung' / 'AUFTRAG.md'
RAUMAUFTRAG = 'raumauftrag.py'

# Auftrag für eine Fahrt mit Antrieb: eine POSITIVE, DATIERTE Freigabe (festes
# Muster, Erlaubnisliste) ist die Hauptregel, keine wachsende Liste verbotener
# Wörter. Die erste Überschrift von AUFTRAG.md heißt genau
#     # Aktueller Auftrag der Handkartierung: K-6c – TITEL (mit Antrieb, freigegeben am TT.MM.JJJJ)
# Verglichen nach NFKC, ohne unsichtbare Formatzeichen (weicher Trennstrich,
# Nullbreite), mit zusammengefasstem Leerraum, ohne Groß/klein und mit jedem
# Strich als „-“. Der Titel beginnt mit genau einer Stufe K-6, K-6a, K-6b …
# (danach Leerraum oder Doppelpunkt) und ENDET genau mit „(mit Antrieb,
# freigegeben am TT.MM.JJJJ)“ (Tag und Monat zweistellig, Jahr vierstellig,
# nur Ziffern 0-9); danach steht nichts mehr („… – erledigt“ ist kein
# Auftrag). Das Datum ist ein gültiges Kalenderdatum, nicht in der Zukunft und
# höchstens FREIGABE_TAGE Tage alt, gemessen am lokalen Datum dieses Rechners
# (date.today()). Bewusst KEINE Toleranz für eine falsch gehende Uhr: Geht
# die Uhr des Rechners nach, liegt eine Freigabe von heute „in der Zukunft“
# und sperrt – dann die Uhr richten, nicht das Datum im Auftrag. Keine weitere
# Stufe K-<Zahl> irgendwo in der Überschrift („K-6b – … prüfen; danach K-6c
# (mit Antrieb, …)“ ist ein Auftrag K-6b) und genau EINE datierte Freigabe
# („freigegeben am“ nur einmal: Zwei Freigaben machen unklar, welche gilt).
# Nirgends „ohne Antrieb“, „motorlos“, „nur lesen“ und keine der starken
# Sperren (ganze Wörter, auch vor der Freigabe): Sie erklären den Auftrag oder
# die Freigabe für nicht erteilt, ungültig oder vorbei. Mehrdeutige
# Einzelwörter sperren NICHT allein („noch“, „nicht“, „offen“, „folgt“,
# „gefahren“, „inaktiv“, „ausstehend“): Sie stehen auch in natürlichen Titeln
# („Gefahren beachten“, „bei offener Tür“, „Amadeus folgt dem Flur“, „nicht
# in die Küche“). „nicht“ sperrt vor einem Verb der Freigabe (bis zu drei
# Wörter dazwischen: „nicht von Christopher freigegeben“), „folgt“, „offen“
# und „ausstehend“ sperren nach „Freigabe“ (ebenso bis zu drei Wörter
# dazwischen: „Freigabe durch Christopher folgt“).
AUFTRAG_KOPF = '# Aktueller Auftrag der Handkartierung: '
AUFTRAG_MIT_ANTRIEB = '(mit antrieb'                          # Anfang der Freigabe
AUFTRAG_FREIGABE_TEXT = '(mit Antrieb, freigegeben am TT.MM.JJJJ)'
AUFTRAG_FREIGABE = re.compile(r'\(mit antrieb, freigegeben am ([0-9]{2})\.([0-9]{2})\.'
                              r'([0-9]{4})\)')
FREIGABE_TAGE = 14
AUFTRAG_OHNE_ANTRIEB = ('ohne antrieb', 'motorlos', 'nur lesen')
AUFTRAG_STUFE = re.compile(r'k-6[a-z]?(?=[\s:])')          # am Anfang des TITELS
AUFTRAG_STUFEN = re.compile(r'\bk\s?-?\s?\d\w*')           # jede Stufe K-<Zahl>, auch „K 6“
# Starke Sperren als Muster (ganze Wörter; „(?:\w+ )?“ = höchstens ein Wort
# dazwischen, „(?:\w+ ){0,3}“ = höchstens drei, etwa „nicht mehr freigegeben“,
# „noch nicht von Christopher freigegeben“, „Freigabe durch Christopher folgt“).
# Verben, vor denen „nicht“ sperrt (aktiv… auch „aktiviert“, „aktiviere“):
AUFTRAG_NICHT_VERBEN = ('freigegeben', 'freigeben', 'freigeschaltet', 'übergeben', 'erteilt',
                        r'aktiv\w*', 'starten', 'fahren', 'gültig', 'erlaubt', 'genehmigt',
                        'bestätigt', 'zugelassen')
AUFTRAG_SPERRWOERTER = (
    r'kein(?:e|er|en|em|es)?',
    r'nicht (?:\w+ ){0,3}(?:' + '|'.join(AUFTRAG_NICHT_VERBEN) + ')',
    r'gilt (?:\w+ )?nicht',
    r'ohne (?:\w+ )?freigabe', r'wartet auf (?:\w+ )?freigabe',
    r'freigabe (?:\w+ ){0,3}(?:folgt|offen|ausstehend)', r'erst nach (?:\w+ )?freigabe',
    'ungültig', 'storniert', 'verboten',
    'widerrufen', 'entzogen', 'abgebrochen', 'zurückgezogen', 'ausgesetzt', 'entwurf',
    'abgeschlossen', 'beendet', 'erledigt', 'ausgeführt', 'aufgehoben', 'abgesagt', 'pausiert',
    'unterbrochen', 'gestoppt', 'gesperrt', 'stromlos', 'verschoben', 'vertagt',
    'durchgeführt', 'zurückgenommen', 'verweigert', 'abgelaufen', 'vorschlag')
# Sperren nicht allein (mehrdeutig, sperrten natürliche Titel); ein Test hält fest,
# dass sie allein frei bleiben.
AUFTRAG_FREIE_WOERTER = ('noch', 'nicht', 'offen', 'folgt', 'gefahren', 'inaktiv', 'ausstehend')
AUFTRAG_SPERRE = re.compile(r'\b(?:' + '|'.join(AUFTRAG_SPERRWOERTER) + r')\b')
AUFTRAG_KEINER = re.compile(r'kein(?:e|er|en|em|es)?\b')   # TITEL „keiner“, „kein Auftrag“
AUFTRAG_FREIGABE_MARKE = re.compile(r'\bfreigegeben am\b')   # je datierte Freigabe genau einmal
_STRICHE = {0x2010: '-', 0x2011: '-', 0x2012: '-', 0x2013: '-', 0x2014: '-', 0x2015: '-',
            0x2212: '-', 0x2E3A: '-', 0x2E3B: '-', 0xFE58: '-'}

EIGENER_KNOTEN = 'raumfahrt_pruefen_'
# Nur mitlesende Knoten: dieses Werkzeug, das der Kartiersitzung, der
# Raumauftrag (zählt Fahrbefehle mit), die Aufzeichnung der Messung
# (raumfahrt_messung.py, K-6f: nur Abonnements, keine Fahrbefehle, keine
# Action-Themen) und ros2-Kommandos wie topic echo/hz.
# Gilt nur für Empfänger: Als Sender zählen auch sie, und als Kunde einer
# Aktion (Abonnent von …/_action/status) zählt jeder Knoten.
BEOBACHTER = (EIGENER_KNOTEN, '_ros2cli_', 'kartiersitzung_', 'raumauftrag_',
              'raumfahrt_messung_')
# Alle ros2-Kommandos heißen „_ros2cli_…“, auch die sendenden (ros2 topic pub:
# _ros2cli_<PID>, ros2 action send_goal: _ros2cli_send_goal_…, ros2 service
# call: _ros2cli_requester_…). Auf der Erlaubnisliste steht so ein Knoten nur,
# wenn der Graph zeigt, dass er nur liest (ros2cli_grund): kein Sender außer
# den Standardthemen jedes rclpy-Knotens, kein Kunde einer Aktion
# (Abonnement oder Dienst unter …/_action/) und keine Dienste außer lesenden.
# Der Daemon (_ros2cli_daemon_…) gilt auch ohne diese Angaben als Beobachter.
ROS2CLI = '_ros2cli_'
ROS2CLI_DAEMON = '_ros2cli_daemon_'
STANDARD_SENDER = ('/rosout', '/parameter_events')
AKTION_TEIL = '/_action/'
LESENDE_DIENSTE = ('/get_parameters', '/list_parameters', '/describe_parameters',
                   '/get_parameter_types', '/get_state', '/get_available_states',
                   '/get_available_transitions', '/get_type_description')

# Wer Nav2 ein Ziel oder eine Lage geben kann. /goal_pose führt bt_navigator
# aus (Nav2 Humble, NavigateToPoseNavigator: Abonnement goal_pose, dazu ein
# eigener Kunde der Aktion, self_client_): niemand darf es senden.
# /initialpose übernimmt AMCL; im Start sendet es nur global_scan_localizer
# (robot_navigation, erst nach eindeutigem Vollscan; raumfahrt_kern.launch.py
# ohne andere Einstellung), die App nicht (RAUMFAHRT_SENDEN in
# app_dienste.launch.py). Kunden der Aktion /navigate_to_pose: genau
# mission_manager (go_to_room) und bt_navigator selbst (self_client_);
# /navigate_through_poses nutzt niemand. Kunden erkennt das Werkzeug wie
# rcl_action an den Abonnenten von …/_action/feedback und …/_action/status.
# Vor dem Start: niemand sendet /goal_pose oder /initialpose, keine Kunden.
ZIELTHEMA = '/goal_pose'
STARTLAGE = '/initialpose'
STARTLAGE_SENDER = ('global_scan_localizer',)
AKTIONS_KUNDEN = {'/navigate_to_pose': ('bt_navigator', 'mission_manager'),
                  '/navigate_through_poses': ()}
# Ein Start, der SIGINT ignoriert, ließe sich mit dem einen SIGINT nicht
# beenden (bash setzt dann keine Falle, ros2 launch übergeht es).
RICHTIGER_START = ('nohup env --default-signal=INT bash tools/kartierung/start_raumfahrt.sh … '
                   '< /dev/null &')

FAHRBEFEHL_PRAEFIX = '/cmd_vel'
NOTAUS = '/safety/estop'
NOTAUS_ANFORDERUNG = '/safety/estop_request'
RAUMBEFEHL = '/mission_manager/command_json'
WIEDERGEFUNDEN = '/localization/ready'
HWT_STATUS = '/fusion/hwt601/status_json'
MISSIONSSTATUS = '/mission_manager/status_json'
KARTENBEFEHL = '/robot_map_manager/command_json'
KARTENSTATUS = '/robot_map_manager/status_json'
KARTENSERVER = 'karte_ansehen_map_server'
# Vor dem Start darf niemand diese Themen senden (dazu /cmd_vel*).
SENDEVERBOT_VOR_START = ('/map', RAUMBEFEHL, NOTAUS, NOTAUS_ANFORDERUNG, WIEDERGEFUNDEN,
                         ZIELTHEMA, STARTLAGE)

ANTRIEB_KNOTEN = 'base_hardware'
LESER_KNOTEN = 'hwt601_encoder_shadow_reader'
# Knoten, die der Start der Raumfahrt anlegt (Basis, Kern, Karte, App-Dienste)
RAUMFAHRT_KNOTEN = (
    'amadeus_stl27l', 'stl27l_static_tf', 'scan_vereinheitlichen', 'hwt601_shadow_reader',
    'hwt601_shadow', 'hwt601_mapping_ekf', LESER_KNOTEN, ANTRIEB_KNOTEN,
    KARTENSERVER, 'karte_ansehen_lifecycle', 'robot_map_manager',
    'semantic_map_manager', 'rosbridge_websocket', 'amcl', 'lifecycle_manager_amcl',
    'localization_guard', 'global_scan_localizer', 'planner_server', 'controller_server',
    'behavior_server', 'bt_navigator', 'velocity_smoother', 'lifecycle_manager_navigation',
    'collision_monitor', 'lifecycle_manager_collision', 'cmd_vel_mission_gate',
    'safety_monitor', 'mission_manager')
# Paket Wiederfinden: Knoten, die eine Stufe dazu anlegt (Knoten -> ab Stufe;
# raumfahrt_kern.launch.py UMSEHEN_KNOTEN, ein Test hält beide gleich). Genau
# ab ihrer Stufe muss er laufen, darunter nicht: ein Grund, auch ohne Antrieb
# (_wiederfinden_stufe), wie jede höhere oder niedrigere Einstellung.
UMSEHEN_KNOTEN = 'localization_look_around'
WIEDERFINDEN_KNOTEN = {UMSEHEN_KNOTEN: 'umsehen'}
# Nebenknoten, die Prozesse der Raumfahrt selbst anlegen: die DDS-Ausgabe
# des Lesers der Radsensoren bzw. des Antriebs (encoder_publication.py,
# base_hardware isolate_feedback_output) und des Kreisels (nur mit
# isolate_sensor_output), die Kostenkarten in controller_server und
# planner_server, die Hilfsknoten des bt_navigator (BtActionServer, je
# Navigator einer).
NEBENKNOTEN = ('hwt601_encoder_shadow_output', 'base_hardware_feedback_output',
               'hwt601_shadow_reader_output', 'local_costmap', 'global_costmap',
               'bt_navigator_navigate_to_pose_rclcpp_node',
               'bt_navigator_navigate_through_poses_rclcpp_node')
# Nebenknoten mit wechselndem Namen: ros2 launch (launch_ros_<PID>) und ein
# tf2-TransformListener ohne eigenen Knoten (transform_listener_impl_<hex>).
NEBENKNOTEN_MUSTER = re.compile(r'(?:launch_ros_[0-9]+|transform_listener_impl_[0-9a-f]+)')
# Diese Knoten dürfen vor dem Start nirgends im Netz laufen: die der
# Raumfahrt, die einer Kartiersitzung und die übrigen Fahr- und Kartenstarts.
# Während der Raumfahrt dürfen nur die der Raumfahrt laufen.
KONFLIKT_KNOTEN = (frozenset(RAUMFAHRT_KNOTEN) | frozenset(WIEDERFINDEN_KNOTEN)
                   | frozenset(sitzung.SITZUNGSKNOTEN)) | frozenset((
    'map_server', 'slam_toolbox', 'explore', 'explore_node', 'bt_orchestrator', 'rtabmap',
    'tf_map_odom', 'lifecycle_manager_localization', 'hwt601_lidar_observer', 'kartierdienst',
    # Paket Freikommen: vor dem Start in jeder Stellung nirgends
    'freikommen',
    # Einparken (KONZEPT 10.32): vor dem Start in jeder Stellung nirgends
    'tuerweg_planer',
    # Kontur für den Kollisionsmonitor (Hauptlinie; Freikommen mit Annäherung)
    'monitor_kontur'))

# Status- und Sensorthemen, die genau ein Knoten der Raumfahrt sendet (wie
# /safety/estop); Knotennamen aus den Startdateien: scan_vereinheitlichen
# und hwt601_mapping_ekf (raumfahrt_basis.launch.py, der EKF ist einziger
# Besitzer von /odom), localization_guard (raumfahrt_kern.launch.py),
# robot_map_manager und semantic_map_manager (app_dienste.launch.py).
# Ein zweiter oder fremder Sender ist ein Grund (auch ein Werkzeug).
STATUS_QUELLEN = {
    '/map': KARTENSERVER,
    '/scan_normiert': 'scan_vereinheitlichen',
    '/odom': 'hwt601_mapping_ekf',
    WIEDERGEFUNDEN: 'localization_guard',
    '/localization/status_json': 'localization_guard',
    '/robot_map_manager/robot_pose': 'robot_map_manager',
    KARTENSTATUS: 'robot_map_manager',
    '/semantic_map/status_json': 'semantic_map_manager',
    HWT_STATUS: 'cmd_vel_mission_gate',
    MISSIONSSTATUS: 'mission_manager',
}

# Nav2-Knoten mit Lebenszyklus; der Kollisionsmonitor hat eine eigene Zeile.
NAV2_KNOTEN = ('amcl', 'planner_server', 'controller_server', 'behavior_server',
               'bt_navigator', 'velocity_smoother')
MONITOR = 'collision_monitor'
LEBENSZYKLUS_KNOTEN = NAV2_KNOTEN + (MONITOR,)

# Fahrbefehlskette des Kerns: controller_server -> /cmd_vel_nav_raw ->
# Fahrtor -> /cmd_vel_nav -> velocity_smoother -> /cmd_vel_smoothed ->
# collision_monitor -> /cmd_vel -> (nur mit Antrieb) base_hardware.
ERWARTETE_SENDER = {
    '/cmd_vel_nav_raw': ('controller_server',),
    '/cmd_vel_nav': ('cmd_vel_mission_gate',),
    '/cmd_vel_smoothed': ('velocity_smoother',),
    '/cmd_vel': (MONITOR,),
}
# Genau diese Empfänger (ohne mitlesende Werkzeuge); /cmd_vel je nach Antrieb.
ERWARTETE_EMPFAENGER = {
    '/cmd_vel_nav_raw': ('cmd_vel_mission_gate',),
    '/cmd_vel_nav': ('velocity_smoother',),
    '/cmd_vel_smoothed': (MONITOR,),
}
# Sucheingang des Fahrtors (seit jeher abonniert). Paket Wiederfinden, Zusatz
# heck_bestaetigt: Nur damit sendet dort genau der Umsehen-Knoten (reines
# Drehen im Umsehen-Fenster, Grenzen im Fahrtor); ohne den Zusatz legt er
# keinen Sender an, und jeder Sender dort ist ein Grund (fremder Sender).
# ERWARTETE_SENDER bleibt ohne den Zusatz wie vor dem Paket.
SUCHEINGANG = '/cmd_vel_localization_raw'
HECK_SENDER = {SUCHEINGANG: (UMSEHEN_KNOTEN,)}
# behavior_server sendet ins Leere (umgelenkt, Rückfallverhalten gesperrt).
GESPERRT = '/cmd_vel_recovery_blocked'
ERLAUBTE_SENDER = {GESPERRT: ('behavior_server',)}
KEIN_EMPFAENGER = (GESPERRT,)

# Kollisionsmonitor (src/robot_bringup/config/kollisionsmonitor_raumfahrt.yaml)
MONITOR_QUELLEN = ['laser']
MONITOR_LASERTHEMA = '/scan_normiert'
HALTEBEREICH = ((0.43, 0.25), (0.43, -0.25), (0.31, -0.25), (0.31, 0.25))   # base_link [m]
HALT_AB_MEHR_ALS = 3                                                          # max_points
MONITOR_SOLL = {'polygons': ['StopVorne'], 'StopVorne.action_type': 'stop',
                'cmd_vel_in_topic': 'cmd_vel_smoothed', 'cmd_vel_out_topic': 'cmd_vel',
                'laser.type': 'scan', 'base_frame_id': 'base_link'}
MONITOR_PARAMETER = ('observation_sources', 'laser.topic', 'StopVorne.points',
                     'StopVorne.max_points') + tuple(MONITOR_SOLL)
# Schalter, die Nav2 (Humble 1.1.x) zur Laufzeit annimmt: Ein abgeschaltetes
# Feld oder eine abgeschaltete Quelle übergeht der Monitor still. Ein
# älteres Nav2 ohne diese Schalter deklariert sie nicht; dann lassen sie
# sich nicht abschalten (zulässig, wird gemeldet). Einzeln abgefragt:
# rclcpp antwortet leer, sobald ein Name nicht deklariert ist.
MONITOR_SCHALTER = {'StopVorne.enabled': True, 'laser.enabled': True}
# Paket Annäherung (Startargument annaeherung, nur mit einparken; KONZEPT 10.40):
# kollisionsmonitor_annaeherung.yaml statt kollisionsmonitor_raumfahrt.yaml.
# Annaeherung (approach) bremst an der gepolsterten Kontur der lokalen
# Kostenkarte und hält jede Bewegung an, sobald schon mindestens max_points
# Punkte darin liegen (Humble: >=); StopKontur (stop) ist dieselbe Kontur als
# fester Bereich (Rückhalt, wenn die Kontur der Kostenkarte fehlt) und hält ab
# mehr als max_points. Laserpunkte in der Kontur zählen darum schon ab
# max_points (ANNAEHERUNG_HALT_AB). Werte wie in der Datei (ein Test hält sie
# gleich).
ANNAEHERUNG_KONTUR = ((0.33, 0.25), (0.33, -0.25), (-0.13, -0.25), (-0.13, 0.25))
ANNAEHERUNG_MAX_POINTS = 3
ANNAEHERUNG_HALT_AB = ANNAEHERUNG_MAX_POINTS
ANNAEHERUNG_MONITOR_SOLL = {
    'polygons': ['Annaeherung', 'StopKontur'],
    'Annaeherung.action_type': 'approach',
    'Annaeherung.footprint_topic': '/local_costmap/published_footprint',
    'Annaeherung.time_before_collision': 2.0,
    'Annaeherung.simulation_time_step': 0.1,
    'StopKontur.action_type': 'stop',
    'cmd_vel_in_topic': 'cmd_vel_smoothed', 'cmd_vel_out_topic': 'cmd_vel',
    'laser.type': 'scan', 'base_frame_id': 'base_link'}
ANNAEHERUNG_MONITOR_PARAMETER = (
    'observation_sources', 'laser.topic', 'StopKontur.points', 'StopKontur.max_points',
    'Annaeherung.max_points') + tuple(ANNAEHERUNG_MONITOR_SOLL)
ANNAEHERUNG_MONITOR_SCHALTER = {'Annaeherung.enabled': True, 'StopKontur.enabled': True,
                                'laser.enabled': True}
ANNAEHERUNG_HINWEIS = ('der Kollisionsmonitor bremst an der gepolsterten Kontur, statt 12 cm '
                       'davor jede Bewegung anzuhalten; Drehen und Zurückweichen bleiben '
                       'möglich; Planer und Einparken rechnen mit der Kontur')
ANNAEHERUNG_GRUND = ('--annaeherung nur zusammen mit --einparken (wie der Start: Drehkreis, '
                     'Punkt hinter der Tür und Regler „Gerade“ gehören zum Einparken)')


class _NichtDeklariert:
    """Marke: get_parameters antwortete ohne Wert, der Name ist nicht deklariert."""

    def __repr__(self) -> str:
        return 'nicht deklariert'


NICHT_DEKLARIERT = _NichtDeklariert()

# velocity_smoother (nav2_params_real.yaml): StopVorne ist 0,12 m tief und
# für höchstens 0,12 m/s vorwärts bemessen (kollisionsmonitor_raumfahrt.yaml,
# Anhalteweg). Nav2 Humble ändert zur Laufzeit (dynamicParametersCallback)
# alle drei Werte (x, y, Drehung) von max_velocity, min_velocity, max_accel
# und max_decel, dazu smoothing_frequency und velocity_timeout. Der NOT-AUS
# der App wirkt VOR dem Glätter (das Fahrtor gibt null aus): Wie schnell
# Amadeus dann steht, bestimmen max_decel und smoothing_frequency. Jeder Wert
# muss darum so sein wie im Produkt (Realprofil, darüber nav2_raumfahrt.yaml)
# oder vorsichtiger: |max_velocity| und max_accel höchstens, min_velocity
# mindestens, |max_decel| mindestens, velocity_timeout höchstens wie dort.
# smoothing_frequency genau wie dort, ohne Toleranz: Nav2 Humble stellt
# den Takt auf ganze Millisekunden, milliseconds(int(1000 / f)), begrenzt je
# Takt aber mit max_accel / f. Ein höherer Takt ist darum nicht vorsichtiger:
# Der Glätter kann stärker anziehen als vorgesehen (über 1000 Hz läuft er
# ohne Pause, 0 ms). Dazu bleibt ein Nullbefehl null (min_velocity <= 0 <=
# max_velocity): Der Glätter begrenzt jeden Befehl auf [min, max], auch die
# Null des Fahrtors. Auch feedback ändert Nav2 zur Laufzeit; es bleibt wie im
# Produkt (OPEN_LOOP): Mit CLOSED_LOOP rechnet der Glätter von der Odometrie
# aus weiter und begrenzt nur den Befehl, nicht seine Ausgabe.
GLAETTER = 'velocity_smoother'
GLAETTER_LISTEN = ('max_velocity', 'min_velocity', 'max_accel', 'max_decel')
GLAETTER_ZAHLEN = ('smoothing_frequency', 'velocity_timeout')
GLAETTER_TEXTE = ('feedback',)
GLAETTER_PARAMETER = GLAETTER_LISTEN + GLAETTER_ZAHLEN + GLAETTER_TEXTE
GLAETTER_ACHSEN = ('x', 'y', 'Drehung')
HALT_TEMPO_MPS = 0.12

# Was get_parameters nicht zeigt: Nav2 Humble 1.1.20, velocity_smoother.cpp,
# dynamicParametersCallback (Quelltext geprüft). Ein negativer Wert in
# max_accel oder ein positiver in max_decel meldet Nav2 mit genau diesen
# Warnungen (RCLCPP_WARN, je falschem Wert einmal) und lehnt die Änderung ab
# (result.successful = false); den Wert übernimmt es trotzdem (max_accels_
# bzw. max_decels_ werden danach gesetzt, kein break). get_parameters zeigt
# weiter den alten Wert, die Prüfung der Werte oben sieht also nichts. Mit
# falschem Vorzeichen gibt der Glätter auch bei einem Nullbefehl Fahrt aus
# (std::clamp mit unterer Grenze über der oberen). Erkennbar ist das nur an
# der Ausgabe des Starts.
GLAETTER_UEBERNOMMEN = (
    'Negative values set of acceleration! These should be positive to speed up!',
    'Positive values set of deceleration! These should be negative to slow down!')
# Die übrigen Ablehnungen desselben Rückrufs (Liste nicht mit 3 Werten,
# feedback unbekannt): Der abgelehnte Wert selbst bleibt draußen, Werte, die in
# derselben Anfrage davor standen (set_parameters_atomically), hat Nav2 aber
# schon übernommen. Der Name des Parameters steht mitten in der ersten Meldung.
GLAETTER_ABGELEHNT = (
    re.compile(r'Invalid size of parameter \S+\. Must be size 3'),
    re.compile(re.escape('Invalid feedback_type, options are OPEN_LOOP and CLOSED_LOOP.')))
# Der laufende Start: ros2 launch mit dieser Startdatei (start_raumfahrt.sh:
# exec ros2 launch <Pfad>/raumfahrt.launch.py …, auch in Paketform). Seine
# Ausgabe (Kanal 1; Knoten mit output='screen', launch schreibt ihre Zeilen
# dorthin) geht mit --log in diese Datei, sonst in die Umleitung von nohup.
# Ohne --log steht davor in derselben Datei, was das Skript ausgab, zuletzt
# START_ZEILE; gelesen wird ab ihrem letzten Vorkommen, sonst die ganze Datei.
RAUMFAHRT_STARTDATEI = 'raumfahrt.launch.py'
START_ZEILE = 'PID {pid} (ros2 launch).'

# Anfahrverhalten des Antriebs in der Ausgabe des Starts (base_hardware,
# _write_ramps, output screen; Quelltext geprüft, ein Test hält fest, dass
# diese Texte dort stehen): Nach jedem Aufbau der RS485-Verbindung schreibt
# base_hardware Anfahrzeit, Bremszeit und Startdrehzahl in beide Motoren und
# meldet ANFAHREN_BESTAETIGT erst, wenn alle Register bestätigt sind; scheitert
# ein Register, meldet es ANFAHREN_NICHT_BESTAETIGT und bricht den Aufbau ab
# (beim nächsten Aufbau schreibt es wieder). Es gilt die LETZTE dieser Zeilen
# seit dem Start.
# Warum genau 100 ms (docs/PROJECT_MEMORY.md, Nachträge 15.11.2026 zu AT-1b
# und AT-2): Der ESS23-RS verteilt jede Sollwertänderung auf seine
# Anfahrzeit. Mit 2000 ms folgt er den 20-Hz-Rampen von Nav2 nur zu 11–22 %
# (K-6c am 10.12.2026: 1,79 m in 169 s, Drehungen etwa viermal langsamer als
# befohlen), mit 100 ms zu 96–103 %. Entscheidung des Projektinhabers vom
# 15.11.2026: eine Rampe statt zwei, Nav2 (Glätter) fährt sanft an und
# bremst, der Antrieb folgt dem Befehl möglichst direkt; 100 ms ist der
# Standard für autonome Fahrten. start_raumfahrt.sh gibt darum immer
# hwt601_accel_ms:=100 weiter (raumfahrt.launch.py hat als Vorgabe noch 2000).
ANFAHREN_MS = 100
# Bremszeit höchstens wie für die Raumfahrt (raumfahrt_basis.launch.py,
# BREMSEN_MS 100, seit K-6j am 11.12.2026; base_hardware_params.yaml hat für
# die anderen Starts 400). Mit 400 ms folgten die Räder beim Langsamerwerden
# nur träge (K-6i: 1,6 s Verzug), Amadeus drehte über die Wegrichtung hinaus.
# Ein Stand vor K-6j meldet 400 und ist darum NICHT BEREIT (die Startdatei
# kommt aus der Arbeitskopie, nicht aus dem Release). Fest hier, weil
# das Werkzeug die Parameter des Antriebs nicht liest; ein Test hält fest,
# dass der Wert in der Startdatei so steht.
BREMSEN_HOECHSTENS_MS = 100
ANFAHREN_MARKE = 'Anfahrverhalten bestaetigt'
ANFAHREN_BESTAETIGT = re.compile(re.escape(ANFAHREN_MARKE)
                                 + r': Beschleunigen ([0-9]+) ms, Bremsen ([0-9]+) ms')
ANFAHREN_NICHT_BESTAETIGT = re.compile(r'Anfahrparameter Motor ([0-9]+), Reg (0x[0-9A-Fa-f]+) '
                                       r'nicht bestaetigt')

# Wiederfinden in der Ausgabe des Starts (global_scan_localizer, output
# screen; Quelltext geprüft: robot_navigation/global_scan_localizer.py und
# global_scan_matcher.py, ein Test hält fest, dass diese Texte dort stehen).
# Ohne eindeutigen Treffer bekommt AMCL keine Startlage, map -> odom bleibt
# aus und /localization/ready false (gewollt: fail closed). Arten:
#  - VOLLSCAN_ABGELEHNT + Gründe aus result_is_accepted, mit „; “ verbunden,
#    je „NAME WERT < GRENZE“ (drei Nachkommastellen): VOLLSCAN_GRUENDE
#    Gesamtscore (Bild passt schlecht), Wandtrefferquote (zu wenige
#    Laserpunkte an Wänden der Karte), Bestenabstand (der zweitbeste Platz
#    passt fast so gut: die Stelle ist nicht eindeutig);
#  - VOLLSCAN_WIDERSPRUCH: zwei Treffer nacheinander an verschiedenen Stellen
#    (die Zeile nennt Koordinaten: nur gezählt, nie zitiert); der neue
#    Treffer ist danach der Kandidat, der nächste passende Scan wird
#    angenommen (wie VOLLSCAN_ERSTER);
#  - VOLLSCAN_FEHLGESCHLAGEN: der Abgleich selbst scheiterte (etwa
#    VOLLSCAN_ZU_WENIG Scanpunkte, ein TF-Fehler VOLLSCAN_TF beim Nachschlagen
#    base_link -> Laser oder keine brauchbare Karte VOLLSCAN_KARTE); der
#    Fehlertext wird nicht zitiert;
#  - VOLLSCAN_ERSTER: ein erster gültiger Treffer wartet auf einen zweiten;
#  - VOLLSCAN_ANGENOMMEN: Treffer an AMCL übergeben (Zähler zurück);
#  - VOLLSCAN_NEU (localization_guard): ein neuer Auftrag zum Wiederfinden,
#    global_scan_localizer zählt seine Versuche von vorn (Zähler zurück).
# Versuche: global_scan_localizer versucht es je Auftrag höchstens
# VOLLSCAN_VERSUCHE-mal (maximum_attempts_per_reset, Vorgabe aus
# declare_parameter; raumfahrt_kern.launch.py ändert sie nicht), mindestens
# retry_interval_s (2 s) auseinander; danach meldet er nur noch „Kein
# eindeutiger Treffer nach N Versuchen“ (nur im Status, nicht in der
# Ausgabe) und versucht es erst nach einem Neustart wieder. Jeder Versuch
# endet mit genau einer der Zeilen oben (required_consistent_matches 2: der
# zweite passende Treffer wird angenommen), also zählt jede Zeile als ein
# Versuch. Erst danach lohnt ein Neustart (WIEDERFINDEN_RAT).
VOLLSCAN_ABGELEHNT = 'Globaler Vollscan-Treffer abgelehnt: '
VOLLSCAN_GRUENDE = ('Gesamtscore', 'Wandtrefferquote', 'Bestenabstand')
VOLLSCAN_GRUND = re.compile(r'\b(' + '|'.join(VOLLSCAN_GRUENDE)
                            + r') (-?[0-9]+(?:\.[0-9]+)?) < (-?[0-9]+(?:\.[0-9]+)?)')
# Stufe selbst (KONZEPT 10.42): Dahinter stehen die Gründe der gemeinsamen Suche
# (global_scan_localizer._further_proof: „N Ansichten: …“)
VOLLSCAN_ANSICHTEN = re.compile(r'([0-9]+) Ansichten: ')
VOLLSCAN_WIDERSPRUCH = 'Vollscan-Konsens verworfen'
VOLLSCAN_FEHLGESCHLAGEN = 'Globaler Vollscan-Abgleich fehlgeschlagen: '
VOLLSCAN_ZU_WENIG = re.compile(r'Nur ([0-9]+) gueltige Scanpunkte; mindestens ([0-9]+) '
                               r'erforderlich')
VOLLSCAN_ANGENOMMEN = 'Globaler Vollscan-Treffer akzeptiert und an AMCL uebergeben'
VOLLSCAN_NEU = 'Kartenfeste Vollscan-Initialisierung gestartet'
VOLLSCAN_VERSUCHE = 5
# Stufe selbst (KONZEPT 10.42): drei Versuche je Suchauftrag (Startdatei
# WIEDERFINDEN_WERTE; ein Test hält beide gleich)
VOLLSCAN_VERSUCHE_SELBST = 3
# Fehlertexte von tf2 (LookupException, ConnectivityException,
# ExtrapolationException) und von Karte und Abgleich (global_scan_localizer,
# global_scan_matcher: jeder Kartenfehler nennt „Karte“)
VOLLSCAN_TF = ('lookupTransform', 'Could not find a connection', 'extrapolation',
               'frame does not exist')
VOLLSCAN_KARTE = 'Karte'
ART_WIDERSPRUCH = 'Treffer widersprechen sich'
ART_FEHLGESCHLAGEN = 'Vollscan-Abgleich fehlgeschlagen'
# Ursachen, bei denen Schieben nichts hilft -> was zu prüfen ist
BELEG_TF = 'TF-Fehler: Lage des Lasers zu base_link fehlt'
BELEG_KARTE = 'keine brauchbare Karte im Abgleich'
URSACHE_PRUEFEN = {BELEG_TF: 'TF des Lasers prüfen (base_link → Laser, Laserstart)',
                   BELEG_KARTE: 'Karte prüfen (/map vom Kartenserver, gewählte Fassung)'}
# Erster gültiger Treffer, wartet auf einen zweiten (Zeile mit Koordinaten: nie zitiert)
VOLLSCAN_ERSTER = 'Erster Vollscan-Treffer noch nicht freigegeben'
# Nav2 Humble (costmap_2d_ros.cpp, on_activate): Die globale Kostenkarte in
# planner_server wartet beim Einschalten ohne Frist auf map -> base_link und
# meldet alle 0,5 s „Timed out waiting for transform from base_link to map to
# become available, tf error: …“. lifecycle_manager_navigation schaltet
# controller_server, planner_server, behavior_server, bt_navigator,
# velocity_smoother nacheinander ein (raumfahrt_kern.launch.py): Ohne
# Wiederfinden bleibt planner_server hängen, die übrigen inaktiv. Mit der
# Stufe selbst kommt velocity_smoother zuerst und läuft dann schon.
COSTMAP_WARTET = 'Timed out waiting for transform from base_link to map'
NAV2_NACH_KARTE = ('planner_server', 'behavior_server', 'bt_navigator', 'velocity_smoother')
WIEDERFINDEN_RAT = ('Start mit einem SIGINT beenden, Amadeus an eine Stelle schieben, an der er '
                    'sich schon wiedergefunden hat (etwa die Mitte des Raums), neu starten')
WARTEN_RAT = 'kurz warten und noch einmal prüfen'
# Paket Wiederfinden, Stufe suchen: Nach den Versuchen eines Suchauftrags
# startet der Wächter nach einer Pause selbst den nächsten (höchstens
# relocalization_orders_without_turn gescheiterte je Fall); erst danach
# braucht er Hilfe. Den Neustart nach fünf Versuchen rät das Werkzeug dann
# nicht mehr. Braucht der Wächter Hilfe, darf Amadeus bei laufendem Start
# geschoben werden (Entscheidung des Projektinhabers vom 12.12.2026,
# KONZEPT 10.17, AGENTS.md): Die Bewegung ohne Befehl beginnt einen neuen
# Fall, nach dem Stillstand sucht der Wächter neu. Die Odometrie sieht beim
# Schieben nur die Drehung (K-6k: 0,00 m Weg), daher „dabei etwas drehen“;
# bleibt die neue Suche aus, ist der Neustart der Rückfall (WIEDERFINDEN_RAT).
WIEDERFINDEN_NAECHSTER_AUFTRAG = ('der Wächter startet den nächsten Suchauftrag selbst (Stufe '
                                  'suchen, kein Neustart nötig); ' + WARTEN_RAT)
WIEDERFINDEN_SCHIEBEN_RAT = ('Amadeus bei laufendem Start an eine freie Stelle schieben (etwa in '
                             'die Mitte des Raums) und dabei etwas drehen, der Wächter sucht dann '
                             'selbst neu; sucht er nicht neu: ' + WIEDERFINDEN_RAT)
WIEDERFINDEN_HILFE_RAT = 'der Wächter braucht Hilfe (Stufe suchen): ' + WIEDERFINDEN_SCHIEBEN_RAT
# Stufe selbst (KONZEPT 10.42): Der Wächter gibt nie endgültig auf. Nach einem
# gescheiterten Auftrag folgt eine kurze Bewegung und eine neue Suche; sind die
# Bewegungen verbraucht, sucht er alle 30 s weiter. Schieben hilft dann schneller.
WIEDERFINDEN_SELBST_WEITER = ('Amadeus sucht selbst weiter (Stufe selbst): nächste Suche oder '
                              'eine kurze Bewegung, Abstand halten; ' + WARTEN_RAT)
WIEDERFINDEN_SELBST_HILFE = ('Amadeus sucht alle 30 s im Stand weiter (Stufe selbst); schneller '
                             'geht es so: ' + WIEDERFINDEN_SCHIEBEN_RAT)
# Zeilen des Wächters in der Ausgabe des Starts (localization_guard, output
# screen, nur mit auto_relocalization; Quelltext geprüft: robot_navigation/
# localization_guard.py, ein Test hält fest, dass diese Texte dort stehen).
# Gezählt seit dem Start (START_ZEILE), jede Zeile ein Ereignis, je Zeile
# höchstens ein Zähler (die erste passende Art). Mit Stufe suchen eine Zeile
# mit den Zählern, nie ein Grund (ob frei, entscheidet /localization/ready);
# eine nicht geleerte lokale Kostenkarte ist ein Hinweis.
WAECHTER_ZAEHLER = (
    ('freigabe_entzogen', 'Wiederfinden: Freigabe entzogen'),
    ('suchauftraege', 'Wiederfinden: Suchauftrag'),
    ('wiedergefunden', 'Wiederfinden: Standort wiedergefunden'),
    ('braucht_hilfe', 'Wiederfinden: braucht Hilfe'),
    ('kostenkarte_geleert', 'Lokale Kostenkarte geleert'),
    ('kostenkarte_nicht_geleert', 'Lokale Kostenkarte nicht geleert'),
)
WAECHTER_ZAEHLER_KOPF = 'Wiederfinden laut Ausgabe des Starts (Zeilen des Wächters, Stufe suchen): '

# Gemessene Montagepose des Lasers base_link -> laser_frame: die Vorgaben von
# stl27l.launch.py (tf_x, tf_y, tf_z, tf_roll, tf_pitch, tf_yaw), die
# raumfahrt_basis.launch.py unverändert lässt. Die Pose am laufenden Start
# darf höchstens 1 cm und 1 Grad davon abweichen.
LASER_RAHMEN = 'laser_frame'
LASER_MONTAGE = {'x': 0.245, 'y': 0.0, 'z': 0.660, 'roll': 0.0, 'pitch': 0.0, 'yaw': 1.5708}
MONTAGE_TOLERANZ_M = 0.01
MONTAGE_TOLERANZ_GRAD = 1.0

# Beim Drehen auf der Stelle überstreicht StopVorne einen Ring bis 0,50 m um
# base_link (Ecke x 0,43 / y 0,25); ein Halt sperrt auch das Drehen. Ein
# gültiger Laserpunkt darin (außer in der eigenen Kontur und im Mastsektor)
# hielte Amadeus beim Drehen an (kollisionsmonitor_raumfahrt.yaml). Wert
# aus robot_navigation.turn_area (eine Quelle mit dem Fahrtor).
DREHRING_M = turn_area.RING_M
# Vom Mast verdeckter Sektor (Strahlrichtung vom Laser aus, in der
# Ausrichtung von base_link, Grad): stl27l.yaml angle_crop 236..304 nativ,
# gespiegelt (laser_scan_dir) und um +90° gedreht -> 146..214. Dort sind die
# Strahlen NaN; ein einzelner Ausreißer zählt nicht als Hindernis. Wert aus
# robot_navigation.turn_area.
MAST_SEKTOR_GRAD = turn_area.MAST_SECTOR_DEG

# Eigene Kontur: footprint der lokalen Kostenkarte mit footprint_padding aus
# dem Realprofil. Die lokale Kostenkarte der Raumfahrt löscht darunter nichts
# (nav2_raumfahrt.yaml, footprint_clearing_enabled False): Mehr als so viele
# Laserpunkte darin hieße, Amadeus sieht sich selbst und käme nicht los.
NAV2_PROFIL = REPO / 'src' / 'robot_navigation' / 'config' / 'nav2_params_real.yaml'
# Darüber lädt der Kern nav2_raumfahrt.yaml (relativ zu den Startdateien
# dieses Stands); spätere Dateien gewinnen.
NAV2_UEBERLAGE = REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_raumfahrt.yaml'
EIGEN_HOECHSTENS = 3

# Fahrtor (cmd_vel_mission_gate) für die Raumfahrt; hwt601_active_drive = Antrieb
TOR_SOLL = {
    'require_localization': True,
    'allow_localization_search': False,
    'require_near_field': False,
    'room_motion_without_near_field': True,
    'require_hwt601_fusion': True,
    'hwt_development_contract': False,
    'allow_explore_mission': False,
    'allow_stage3_motion_diagnostic': False,
    # seit KONZEPT 10.22: HWT-Sperre ohne Erkunder lösbar
    'hwt_release_without_explorer': True,
}
TOR_PARAMETER = tuple(TOR_SOLL) + ('hwt601_active_drive',)

# Umfahren Schritt a (docs/handkartierung/KONZEPT.md 10.11, 10.12.2026): Der
# Planer sieht den Laser (lidar_layer in der globalen Kostenkarte), und der
# Baum der Raumfahrt plant neu und wartet im Stand. Beides steht in src/ seit
# dem Umfahren; ein Release davor startet den Baum ohne Recovery und plant
# nur auf der Karte. Gelesen mit get_parameters an bt_navigator,
# mission_manager und der globalen Kostenkarte; die Ebenenliste allein, weil
# ein nicht deklarierter Name (lidar_layer.* auf altem Stand) sonst die ganze
# Antwort leert.
UMFAHREN_BAUM = 'navigate_to_pose_raumfahrt.xml'
NAVIGATOR = 'bt_navigator'
NAVIGATOR_PARAMETER = ('default_nav_to_pose_bt_xml',)
AUFTRAGSDIENST = 'mission_manager'
AUFTRAG_PARAMETER = ('go_to_room_behavior_tree',)
GLOBALE_KOSTENKARTE = 'global_costmap/global_costmap'
GLOBAL_EBENEN = ('plugins',)
GLOBAL_LASER = ('lidar_layer.observation_sources', 'lidar_layer.lidar.topic')

# Drehgrenze des Reglers (K-6i, 11.12.2026): RPP begrenzt beim Drehen auf der
# Stelle seinen Befehl auf die gemessene Drehrate +/- max_angular_accel x
# 0,05 s. Mit 2,0 aus dem Realprofil lief der Befehl beim Richtungswechsel der
# alten Drehung hinterher, weil der Antrieb feinen Schritten langsam folgt;
# Amadeus drehte ganze Runden. Das Profil der Raumfahrt setzt 20,0
# (nav2_raumfahrt.yaml). Ein Release davor hat 2,0. Gelesen mit
# get_parameters am controller_server.
REGLER = 'controller_server'
REGLER_PARAMETER = ('FollowPath.max_angular_accel',)
REGLER_DREHGRENZE = 20.0

# Simulationszeit: Am Roboter sendet niemand /clock. Mit use_sim_time true
# stünde die Uhr eines Knotens (ROS-Zeit 0), Fristen gegen diese Uhr liefen nie
# ab: velocity_smoother (velocity_timeout), collision_monitor (Alter der
# Laserdaten), Fahrtor (Frische von Befehlen und Freigaben) und
# controller_server – ein alter Befehl hielte nie von selbst an. Gelesen mit
# get_parameters; false ist richtig, nicht deklariert (list_parameters kennt
# den Namen nicht) heißt keine Simulationszeit und ist zulässig, true ist ein
# Grund, keine Antwort auch (fail closed).
SIMZEIT = 'use_sim_time'
SIMZEIT_KNOTEN = (GLAETTER, MONITOR, 'cmd_vel_mission_gate', 'controller_server')
# Hwt601FusionHealth.motion_failure ohne Antrieb: Das Fahrtor gibt nie frei.
HWT_OHNE_ANTRIEB = 'readonly_preflight_no_motion'
# Grund des Fahrtors, solange es nach einem HOLD auf Stillstand ohne Fahrt
# wartet (cmd_vel_mission_gate.HWT_FREIGABE_GRUND, KONZEPT 10.22)
HWT_FREIGABE_GRUND = 'awaiting_idle_at_rest'

# Verbindung zur App (app_dienste.launch.py, app_modus raumfahrt). rosbridge
# vereinigt topics_glob mit der Sendeliste; eine leere Liste („“) heißt dort
# unbegrenzt. Dienste bleiben zu ([]), Aktionen nur die, die es nicht gibt.
APP_KNOTEN = 'rosbridge_websocket'
APP_PARAMETER = ('topics_pub_glob', 'topics_glob', 'services_glob', 'actions_glob',
                 'topics_sub_glob')
APP_MUSS_SENDEN = (NOTAUS_ANFORDERUNG, RAUMBEFEHL)
APP_MUSS_LESEN = (NOTAUS,)          # sonst ist der NOT-AUS der App nicht bedienbar
APP_KEINE_AKTION = '/rosbridge_keine_aktion'
# Die erlaubten Listen stehen nur in app_dienste.launch.py (gelesen, nicht
# abgeschrieben): Handkartierung (APP_SENDEN, APP_LESEN) und Raumfahrt
# (RAUMFAHRT_SENDEN, RAUMFAHRT_LESEN).
APP_DIENSTE = REPO / 'src' / 'robot_bringup' / 'launch' / 'app_dienste.launch.py'
APP_SENDELISTEN = ('APP_SENDEN', 'RAUMFAHRT_SENDEN')
APP_LESELISTEN = ('APP_LESEN', 'RAUMFAHRT_LESEN')
GLOB_ZEICHEN = frozenset('*?[]{}!')

GO_TO_ROOM_ECHT = 'nav2_explicit_opt_in'

# Freiraum um ein Fahrziel wie in der App
# (RobotMapModels.swift, NavigationGoalPolicy): mindestens 0,50 m bis zur
# nächsten belegten (ab 65) oder unbekannten Zelle oder zum Kartenrand.
# Entscheidung des Projektinhabers vom 10.12.2026 (KONZEPT 10.8), wörtlich:
# „Setze die Grenze nur auf 50cm und gut ist!“ (vorher 0,60 m: Drehen
# überstreicht StopVorne bis 0,50 m um base_link, und Nav2 dreht am Ziel bis
# 0,15 m daneben, kollisionsmonitor_raumfahrt.yaml). Folge: Hält Amadeus am
# Ziel daneben und dreht, kann der Haltebereich das Drehen sperren (die Fahrt
# scheitert dann nach 30 s), und seine Ecken (0,39 m um base_link) kommen
# Möbeln näher; seitlich gibt es keinen Halt. raumauftrag.py nutzt dieselbe
# Grenze und dieselbe Rechnung. Der Startplatz hat seit 14.12.2026 eine
# eigene Grenze (STARTPLATZ_FREIRAUM_M).
FREIRAUM_M = 0.50
# Freiraum am Startplatz auf der Karte (dieselbe Rechnung freiraum_m).
# Entscheidung des Projektinhabers vom 14.12.2026 nach K-6n (KONZEPT 10.21),
# wörtlich: „diese beschissenen 50 cm verhindern die Fahrt! So kann er in
# einem engen Flur überhaupt nicht starten, diese Grenze muss auf 20cm herab
# gesetzt werden.“ Vorher galt am Startplatz FREIRAUM_M (0,50 m), und jeder
# Laserpunkt im Drehbereich (bis 0,50 m um base_link) sperrte den Start; der
# Drehbereich ist am Start seither nur ein Hinweis (_laser). Folge: Unter
# 0,50 m kann der Haltebereich StopVorne das Drehen auf der Stelle sperren
# (die Fahrt scheitert dann), unter 0,39 m können die vorderen Ecken
# (0,31 | ±0,23 m), unter 0,26 m die hinteren Ecken (-0,11 | ±0,23 m) beim
# Drehen anstoßen; seitlich und hinten hält nichts an. Was der Startplatz
# weiter sperrt: weniger als 0,20 m frei auf der Karte, Punkte im
# Haltebereich ab der Grenze des Monitors und Punkte in der eigenen Kontur.
# Fahrziele behalten FREIRAUM_M.
STARTPLATZ_FREIRAUM_M = 0.20
BELEGT_AB = 65

ALTER_S = 1.0          # Odometrie, HWT-Prüfung, Wiederfinden, NOT-AUS, Laser, Mission
POSE_ALTER_S = 1.5     # Punkt in der App nur bis 1,5 s
STATUS_ALTER_S = 5.0   # Karten- und Raumspeicher (alle 2 s, Wächter: 5 s)
MINDESTRATE_HZ = 5.0
WARMLAUF_S = 2.0
DIENST_FRIST_S = 3.0
VERBINDEN_S = 5.0      # „list“: so lange höchstens auf den Kartenspeicher warten
ANTWORT_S = 3.0        # „list“: so lange höchstens auf seine Antwort warten

# Geladene Umgebung gegen diesen Stand: Name, Paket, Pfad im Paket („*/…“ =
# Python-Modul), Pfad in diesem Stand. ANDERS ist ein Hinweis, außer bei
# VERGLEICH_PFLICHT (Fahrtor und Missionsdienst tragen die Schutzkette der
# Raumfahrt, Profil und Baum der Raumfahrt das Umfahren): dort ist die
# Vorprüfung nicht frei.
VERGLEICHE = (
    ('Laserstart', 'amadeus_lidar_bringup', 'share/amadeus_lidar_bringup/launch/stl27l.launch.py',
     'src/amadeus_lidar_bringup/launch/stl27l.launch.py'),
    ('Kreiselstart', 'robot_state_estimation',
     'share/robot_state_estimation/launch/hwt601_shadow.launch.py',
     'src/robot_state_estimation/launch/hwt601_shadow.launch.py'),
    ('EKF', 'robot_state_estimation',
     'share/robot_state_estimation/config/ekf_hwt601_mapping.yaml',
     'src/robot_state_estimation/config/ekf_hwt601_mapping.yaml'),
    ('Radsensoren', 'base_hardware', 'share/base_hardware/config/encoder_shadow.yaml',
     'src/base_hardware/config/encoder_shadow.yaml'),
    ('Antrieb', 'base_hardware', 'share/base_hardware/config/base_hardware_params.yaml',
     'src/base_hardware/config/base_hardware_params.yaml'),
    ('Nav2-Profil', 'robot_navigation', 'share/robot_navigation/config/nav2_params_real.yaml',
     'src/robot_navigation/config/nav2_params_real.yaml'),
    ('Fahrtor', 'robot_navigation', '*/robot_navigation/cmd_vel_mission_gate.py',
     'src/robot_navigation/robot_navigation/cmd_vel_mission_gate.py'),
    ('Wächter', 'robot_navigation', '*/robot_navigation/localization_guard.py',
     'src/robot_navigation/robot_navigation/localization_guard.py'),
    ('Missionsdienst', 'mission_manager', '*/mission_manager/mission_manager_node.py',
     'src/mission_manager/mission_manager/mission_manager_node.py'),
    ('Missionskatalog', 'mission_manager', 'share/mission_manager/config/mission_catalog.yaml',
     'src/mission_manager/config/mission_catalog.yaml'),
    ('NOT-AUS-Knoten', 'safety_monitor', '*/safety_monitor/safety_monitor_node.py',
     'src/safety_monitor/safety_monitor/safety_monitor_node.py'),
    # Umfahren Schritt a (KONZEPT 10.11): Profil und Baum der Raumfahrt; Werte
    # wie Takt, Vorausschau und Polsterung zeigt get_parameters nur teilweise,
    # der Baum gar nicht – darum der Dateivergleich
    ('Raumfahrt-Profil', 'robot_bringup', 'share/robot_bringup/config/nav2_raumfahrt.yaml',
     'src/robot_bringup/config/nav2_raumfahrt.yaml'),
    ('Raumfahrt-Baum', 'mission_manager',
     'share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml',
     'src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt.xml'),
)
VERGLEICH_PFLICHT = ('Fahrtor', 'Missionsdienst', 'Raumfahrt-Profil', 'Raumfahrt-Baum')

# Paket Wiederfinden (KONZEPT 10.15). Stufen wie das Startargument wiederfinden
# in raumfahrt_kern.launch.py (WIEDERFINDEN_STUFEN, WIEDERFINDEN_GEBAUT; ein
# Test hält beide gleich). Die verlangte Stufe kommt als Argument, nie aus dem,
# was läuft.
WIEDERFINDEN_STUFEN = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst')
WIEDERFINDEN_GEBAUT = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst')
# Entscheidung des Integrators 3.8 (KONZEPT 10.16): pruefen geht nur zusammen
# mit suchen mit Antrieb an den Roboter; pruefen allein nur ohne Antrieb, mit
# Antrieb gilt dafür suchen, das pruefen einschließt (wie
# WIEDERFINDEN_NUR_OHNE_ANTRIEB in raumfahrt_kern.launch.py; ein Test hält
# beide gleich). Grund wörtlich, damit Aufträge ihn mit grep finden.
WIEDERFINDEN_NUR_OHNE_ANTRIEB = ('pruefen',)
WIEDERFINDEN_OHNE_ANTRIEB_GRUND = (
    'Wiederfinden-Stufe pruefen nur ohne Antrieb: pruefen geht nur zusammen mit suchen mit '
    'Antrieb an den Roboter (Entscheidung des Integrators 3.8); mit Antrieb --wiederfinden '
    'suchen (schließt pruefen ein)')
# Was die gebauten Stufen außer aus bewirken (für die Zeilen)
WIEDERFINDEN_WIRKUNG = {
    'beobachten': 'laufende Lageprüfung nur als Status, niemand handelt danach',
    'pruefen': ('laufende Lageprüfung ist Freigabebedingung des Wächters, Bewegung ohne Befehl '
                'nur als Schatten, mission_manager meldet den Standort; nur ohne Antrieb'),
    'suchen': ('wie pruefen, dazu sucht der Wächter nach einem Verlust im Stand selbst neu '
               '(keine Fahrbefehle) und leert die lokale Kostenkarte; nach gescheiterten '
               'Suchaufträgen braucht Amadeus Hilfe; auch mit Antrieb'),
    'umsehen': ('wie suchen, dazu darf der Wächter nach einem erschöpften Suchauftrag ein '
                'Umsehen-Fenster öffnen; ohne --heck-bestaetigt lehnt der Umsehen-Knoten jedes '
                'Fenster ab (Bereich hinter Amadeus nicht einsehbar): Amadeus dreht nicht; '
                'auch mit Antrieb'),
    'selbst': ('wie umsehen, dazu sucht Amadeus seinen Standort mit kurzen Bewegungen (Drehen '
               'auf der Stelle, höchstens 0,30 m vorwärts), auch gleich nach dem Start und ohne '
               'Raumauftrag, sucht aus mehreren Ansichten gemeinsam, gibt nie endgültig auf und '
               'rückt den Standort im Stand nach; nur mit --heck-bestaetigt, auch mit Antrieb'),
}
# Stufe selbst: Startdatei und Startskript brechen ohne heck_bestaetigt ab
# (raumfahrt_kern.launch.py WIEDERFINDEN_VERLANGT)
SELBST_GRUND = ('--wiederfinden selbst nur mit --heck-bestaetigt (Amadeus bewegt sich dann von '
                'selbst, auch gleich nach dem Start; KONZEPT 10.42)')
SELBST_HINWEIS = ('Mit Antrieb bewegt sich Amadeus dann GLEICH NACH DEM START von selbst, wenn er '
                  'seinen Standort nicht erkennt (dreht oder fährt bis zu 0,30 m vor): Ladekabel '
                  'abziehen, nichts Niedriges und niemanden dicht um ihn (der Laser sieht nur '
                  'etwa 75 cm über dem Boden), 1 m Abstand halten')
# Schalter (Knoten, Parameter, ab Stufe): unterhalb der Stufe „nicht
# deklariert oder false“ (ein Stand vor dem Paket kennt ihn nicht), ab der
# Stufe true. Je Name eine eigene Abfrage: Ein nicht deklarierter Name leert
# sonst die ganze Antwort (wie bei GLOBAL_EBENEN); list_parameters bestätigt,
# dass er wirklich fehlt (wie bei SIMZEIT). Wie WIEDERFINDEN_SCHALTER in
# raumfahrt_kern.launch.py (ein Test hält beide gleich).
WIEDERFINDEN_SCHALTER = (
    ('global_scan_localizer', 'continuous_pose_check', 'beobachten'),
    ('localization_guard', 'continuous_pose_check', 'pruefen'),
    ('localization_guard', 'unbidden_motion_watch', 'pruefen'),
    ('mission_manager', 'report_localization_state', 'pruefen'),
    ('localization_guard', 'auto_relocalization', 'suchen'),
    ('localization_guard', 'allow_look_around', 'umsehen'),
    ('global_scan_localizer', 'several_views', 'selbst'),
    ('global_scan_localizer', 'settle_pose', 'selbst'),
    ('localization_guard', 'several_views', 'selbst'),
    ('localization_guard', 'persistent_search', 'selbst'),
    (UMSEHEN_KNOTEN, 'forward_step', 'selbst'),
    ('cmd_vel_mission_gate', 'allow_look_around_step', 'selbst'),
)
# Werte ab einer Stufe, die kein Ja/Nein sind (Knoten, Parameter, Wert, ab
# Stufe; wie WIEDERFINDEN_WERTE in raumfahrt_kern.launch.py, ein Test hält beide
# gleich). Gefragt nur ab der Stufe; darunter gelten die Vorgaben der Knoten.
WIEDERFINDEN_WERTE = (
    ('global_scan_localizer', 'maximum_attempts_per_reset', VOLLSCAN_VERSUCHE_SELBST, 'selbst'),
    (UMSEHEN_KNOTEN, 'drive_status_topic', HWT_STATUS, 'selbst'),
)
# Statusthemen des Pakets: Thema -> (einziger Sender, ab Stufe); darunter
# sendet sie niemand (ein Sender hieße: eine höhere Stufe läuft).
LAGEPRUEFUNG = '/localization/pose_check_json'
STETIGKEIT = '/localization/continuity_epoch'
WAECHTERSTATUS = '/localization/status_json'
# Stufe umsehen: Fenster-Nummer des Wächters und Status des Umsehen-Knotens
UMSEHEN_FENSTER = '/localization/look_around_window'
UMSEHEN_STATUS = '/localization/look_around_json'
WIEDERFINDEN_QUELLEN = {LAGEPRUEFUNG: ('global_scan_localizer', 'beobachten'),
                        STETIGKEIT: ('localization_guard', 'pruefen'),
                        UMSEHEN_FENSTER: ('localization_guard', 'umsehen'),
                        UMSEHEN_STATUS: (UMSEHEN_KNOTEN, 'umsehen')}
# Empfänger, die das Paket ab einer Stufe anlegt: Thema -> (Knoten, ab Stufe).
# Ab der Stufe muss der Knoten empfangen, darunter nicht. /cmd_vel_nav liest
# der Wächter nur mit (Schatten „Bewegung ohne Befehl“); die Fahrbefehlskette
# erwartet ihn dort ab pruefen zusätzlich zu ERWARTETE_EMPFAENGER (die selbst
# unverändert bleibt).
WIEDERFINDEN_EMPFAENGER = {'/cmd_vel_nav': ('localization_guard', 'pruefen'),
                           WAECHTERSTATUS: ('mission_manager', 'pruefen')}
# Was mit aus eine höhere Stufe zeigt, wenn ein Schalter nicht lesbar ist
WIEDERFINDEN_BELEG = {
    'global_scan_localizer': f'Sender von {LAGEPRUEFUNG}',
    'localization_guard': f'Sender von {STETIGKEIT}, Empfänger von /cmd_vel_nav',
    'mission_manager': f'Empfänger von {WAECHTERSTATUS}',
    'cmd_vel_mission_gate': f'Sender von {SUCHEINGANG}',
}
# Geladene Umgebung gegen diesen Stand, ab der Stufe (wie VERGLEICHE: ANDERS
# ist ein Hinweis, außer bei WIEDERFINDEN_PFLICHT).
WIEDERFINDEN_VERGLEICHE = (
    ('Lokalisierer', 'robot_navigation', '*/robot_navigation/global_scan_localizer.py',
     'src/robot_navigation/robot_navigation/global_scan_localizer.py', 'beobachten'),
    ('Lageprüfung', 'robot_navigation', '*/robot_navigation/pose_check.py',
     'src/robot_navigation/robot_navigation/pose_check.py', 'beobachten'),
    ('Lokalisierungsvertrag', 'robot_navigation', '*/robot_navigation/localization_contract.py',
     'src/robot_navigation/robot_navigation/localization_contract.py', 'pruefen'),
    ('Wiederfinden-Ablauf', 'robot_navigation', '*/robot_navigation/relocalization_policy.py',
     'src/robot_navigation/robot_navigation/relocalization_policy.py', 'pruefen'),
    ('Missionsregeln', 'mission_manager', '*/mission_manager/execution_policy.py',
     'src/mission_manager/mission_manager/execution_policy.py', 'pruefen'),
    ('Drehbereich', 'robot_navigation', '*/robot_navigation/turn_area.py',
     'src/robot_navigation/robot_navigation/turn_area.py', 'umsehen'),
    ('Umsehen-Knoten', 'robot_navigation', '*/robot_navigation/localization_look_around.py',
     'src/robot_navigation/robot_navigation/localization_look_around.py', 'umsehen'),
    ('Vollscan-Abgleich', 'robot_navigation', '*/robot_navigation/global_scan_matcher.py',
     'src/robot_navigation/robot_navigation/global_scan_matcher.py', 'selbst'),
    ('Mehrere Ansichten', 'robot_navigation', '*/robot_navigation/multi_view_match.py',
     'src/robot_navigation/robot_navigation/multi_view_match.py', 'selbst'),
    ('Suchbeleg', 'robot_navigation', '*/robot_navigation/search_proof.py',
     'src/robot_navigation/robot_navigation/search_proof.py', 'selbst'),
    ('Nachrücken', 'robot_navigation', '*/robot_navigation/pose_settle.py',
     'src/robot_navigation/robot_navigation/pose_settle.py', 'selbst'),
)
# Ab der Stufe ist ANDERS ein Grund (wie VERGLEICH_PFLICHT): Mit pruefen
# entscheidet der Wächter mit der Halteregel des Lokalisierungsvertrags
# (PoseCheckHold) über die Freigabe, nach den Urteilen der Lageprüfung
# (pose_check.py), die der Lokalisierer (global_scan_localizer.py) bildet
# und sendet; der Missionsdienst nimmt nach seiner Annahmeregel
# (execution_policy.order_allowed, Entscheidung 1.1 wie ein Schutzbereich)
# nur bei streng bestätigter Lage an. Mit suchen hält der Wächter die
# Freigabe zusätzlich nach dem Wiederfinden-Ablauf (RelocalizationPolicy,
# hold) und startet danach Suchaufträge. Mit umsehen entscheidet der
# Umsehen-Knoten (localization_look_around.py) mit dem Drehbereich
# (turn_area.py), ob er ein Fenster ablehnt oder dreht. Mit selbst entscheiden
# dazu Abgleich, gemeinsame Suche, Suchbeleg und Nachrücken, welche Lage an
# AMCL geht. Mit aus und
# beobachten bleibt ANDERS bei diesen Dateien ein Hinweis (niemand handelt
# danach).
WIEDERFINDEN_PFLICHT = {'Wächter': 'pruefen', 'Lokalisierungsvertrag': 'pruefen',
                        'Lageprüfung': 'pruefen', 'Lokalisierer': 'pruefen',
                        'Missionsregeln': 'pruefen', 'Wiederfinden-Ablauf': 'suchen',
                        'Drehbereich': 'umsehen', 'Umsehen-Knoten': 'umsehen',
                        'Vollscan-Abgleich': 'selbst', 'Mehrere Ansichten': 'selbst',
                        'Suchbeleg': 'selbst', 'Nachrücken': 'selbst'}
# Zusatz bewegung_scharf (Startargument wiederfinden_bewegung_scharf in
# raumfahrt_kern.launch.py, WIEDERFINDEN_ZUSAETZE_GEBAUT; ein Test hält beide
# gleich): Schalter des Wächters und die Stufen, mit denen er gilt. Gefragt
# wird er nur mit diesen Stufen (darunter kann der Wächter ihn nicht haben:
# ohne unbidden_motion_watch startet er mit ihm nicht).
BEWEGUNG_SCHARF_SCHALTER = ('localization_guard', 'unbidden_motion_loss')
BEWEGUNG_SCHARF_STUFEN = ('pruefen', 'suchen', 'umsehen', 'selbst')
BEWEGUNG_SCHARF_WIRKUNG = ('Bewegung ohne Fahrbefehl entzieht die Standortfreigabe des Wächters; '
                           'gerades Schieben ohne Drehung bemerkt er nicht')
BEWEGUNG_SCHARF_GRUND = ('Zusatz --bewegung-scharf nur mit --wiederfinden pruefen, suchen, '
                         'umsehen oder selbst '
                         '(wiederfinden_bewegung_scharf)')
# Zusatz heck_bestaetigt (Startargument wiederfinden_heck_bestaetigt in
# raumfahrt_kern.launch.py: WIEDERFINDEN_ZUSAETZE_GEBAUT für das Fahrtor,
# WIEDERFINDEN_ZUSATZ_WEITERE für den Umsehen-Knoten; ein Test hält beide
# gleich). TOR_SOLL bleibt ohne den Zusatz wie vor dem Paket: Den Schalter
# des Fahrtors fragt das Werkzeug einzeln ab (ein Fahrtor vor dem Paket
# deklariert ihn nicht; in der gemeinsamen Abfrage leerte das die ganze
# Antwort). Mit dem Zusatz gehört allow_look_around_unseen_rear true zum
# Soll des Fahrtors (TOR_HECK_SOLL), ohne ihn „nicht deklariert oder false“.
HECK_SCHALTER_TOR = ('cmd_vel_mission_gate', 'allow_look_around_unseen_rear')
HECK_SCHALTER_KNOTEN = (UMSEHEN_KNOTEN, 'rear_unseen_confirmed')
TOR_HECK_SOLL = {HECK_SCHALTER_TOR[1]: True}
HECK_STUFEN = ('umsehen', 'selbst')
HECK_GRUND = ('Zusatz --heck-bestaetigt nur mit --wiederfinden umsehen oder selbst '
              '(wiederfinden_heck_bestaetigt)')
# Wortlaut nach KONZEPT 10.18 (Prüfwerkzeug und Hilfe von start_raumfahrt.sh)
HECK_HINWEIS = ('Beim Umsehen dreht Amadeus von selbst auf der Stelle; nach dem Absetzen nicht '
                'direkt hinter ihm stehen bleiben (KONZEPT 10.18)')
HECK_WIRKUNG = ('im Fenster des Wächters dreht der Umsehen-Knoten 90 Grad bei 0,15 rad/s, '
                'höchstens drei Schritte je Verlust; den Bereich direkt hinter Amadeus sieht der '
                'Laser nicht. ' + HECK_HINWEIS)

# Paket Freikommen (Startargument freikommen in raumfahrt_kern.launch.py, F8
# bis F11; ein Test hält Stufen, Knoten, Baum und Themen gleich). Ohne den
# Schalter bleiben alle Listen oben wie vorher; die Einträge hier gelten nur
# mit --freikommen, und ohne ihn ist jeder dieser Sender, Empfänger und
# Kunden ein Grund.
FREIKOMMEN_KNOTEN = 'freikommen'
FREIKOMMEN_STUFEN = ('pruefen', 'suchen', 'umsehen', 'selbst')
FREIKOMMEN_GRUND = ('Schalter --freikommen nur mit --wiederfinden pruefen, suchen, umsehen oder '
                    'selbst (Rückwärtsfahren nur mit laufender Lageprüfung; freikommen)')
# Wortlaut für Hilfe, Zeilen und start_raumfahrt.sh
FREIKOMMEN_HINWEIS = ('Amadeus setzt an einer Engstelle selbst kurz zurück; nach hinten sieht er '
                      'nichts: hinter ihm nichts abstellen, solange er an einer Engstelle steht')
FREIKOMMEN_WIRKUNG = ('gerade rückwärts höchstens 0,40 m mit 0,036 m/s, nur auf der eben '
                      'gefahrenen Spur und nur mit bestätigter Lage. ' + FREIKOMMEN_HINWEIS)
# Eingang Freikommen des Fahrtors: genau freikommen sendet, genau das Tor empfängt
FREIKOMMEN_EINGANG = '/cmd_vel_freikommen_raw'
FREIKOMMEN_SENDER = {FREIKOMMEN_EINGANG: (FREIKOMMEN_KNOTEN,)}
# Empfänger mit dem Schalter, zusätzlich zu ERWARTETE_EMPFAENGER (freikommen
# liest Regler und Tor nur mit, Befehlsverlauf)
FREIKOMMEN_EMPFAENGER = {FREIKOMMEN_EINGANG: ('cmd_vel_mission_gate',),
                         '/cmd_vel_nav_raw': (FREIKOMMEN_KNOTEN,),
                         '/cmd_vel_nav': (FREIKOMMEN_KNOTEN,)}
# Stände: ein fremder Sender könnte Tor- oder Knotenstand vortäuschen
FREIKOMMEN_TOR_STAND = '/fahrtor/freikommen_json'
FREIKOMMEN_STAND = '/freikommen/status_json'
FREIKOMMEN_QUELLEN = {FREIKOMMEN_TOR_STAND: 'cmd_vel_mission_gate',
                      FREIKOMMEN_STAND: FREIKOMMEN_KNOTEN}
FREIKOMMEN_TOR_SCHEMA = 'fahrtor_freikommen.v1'     # cmd_vel_mission_gate.FREIKOMMEN_STAND_SCHEMA
FREIKOMMEN_STAND_SCHEMA = 'freikommen.v1'           # robot_navigation.freikommen.STAND_SCHEMA
FREIKOMMEN_TOR_ALTER_S = 1.0       # Stand des Fahrtors mit 5 Hz
FREIKOMMEN_STAND_ALTER_S = 2.0     # Stand des Knotens mit 2 Hz (dauerhaft, Tiefe 1)
FREIKOMMEN_JE_FAHRT = 4            # cmd_vel_mission_gate.FREIKOMMEN_MAX_JE_FAHRT
# Aktion: Server genau freikommen; Kunde genau der Hilfsknoten des
# bt_navigator, der die BT-Aktionsknoten traegt (Nav2 Humble, BtActionServer;
# Name am Jetson abzulesen, Entwurf P2). Ein fremder Kunde könnte im Stand
# einer Fahrt eine Rückfahrt bestellen.
FREIKOMMEN_AKTION = '/freikommen'
FREIKOMMEN_KUNDEN = ('bt_navigator_navigate_to_pose_rclcpp_node',)
TOR_FREIKOMMEN_SOLL = {'allow_freikommen': True}
FREIKOMMEN_BAUM = 'navigate_to_pose_raumfahrt_freikommen.xml'
# Dritte Datei nur des Glätters (relativ zu den Startdateien dieses Stands)
NAV2_FREIKOMMEN = REPO / 'src' / 'robot_bringup' / 'config' / 'nav2_freikommen.yaml'
FREIKOMMEN_PROBE_GRUND = (
    'Freikommen mit Antrieb erst nach der Antriebsprobe rückwärts (aufgebockt, dann freies '
    'Labor; tools/kartierung/freikommen_probe.py): robot_navigation.freikommen_spur.'
    'RUECKWAERTS_PROBE ist nicht belegt')
# Geladene Umgebung gegen diesen Stand mit dem Schalter (alle Pflicht: Sie
# entscheiden über Rückwärtsfahrt, Ablauf und Meldung)
FREIKOMMEN_VERGLEICHE = (
    ('Freikommen-Spur', 'robot_navigation', '*/robot_navigation/freikommen_spur.py',
     'src/robot_navigation/robot_navigation/freikommen_spur.py'),
    ('Freikommen-Knoten', 'robot_navigation', '*/robot_navigation/freikommen.py',
     'src/robot_navigation/robot_navigation/freikommen.py'),
    ('Freikommen-Befund', 'robot_navigation', '*/robot_navigation/freikommen_befund.py',
     'src/robot_navigation/robot_navigation/freikommen_befund.py'),
    ('Freikommen-Baum', 'mission_manager',
     'share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen.xml',
     'src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen.xml'),
    ('Freikommen-Glätter', 'robot_bringup', 'share/robot_bringup/config/nav2_freikommen.yaml',
     'src/robot_bringup/config/nav2_freikommen.yaml'),
    ('Freikommen-Meldungen', 'mission_manager', '*/mission_manager/freikommen_meldung.py',
     'src/mission_manager/mission_manager/freikommen_meldung.py'),
)


# Einparken (Startargument einparken in raumfahrt_kern.launch.py, KONZEPT 10.32).
# Mit dem Schalter bietet tuerweg_planer die Aktion des Planers und den
# Prüfdienst is_path_valid an, die der Baum ruft, und der planner_server seine
# unter planer/… (raumfahrt_kern.launch.py EINPARKEN_UMBENENNUNG, ein Test
# hält beide gleich). Ohne ihn bietet der planner_server beide selbst an, und
# unter planer/… bietet niemand. Server einer Aktion erkennt das Werkzeug wie
# rcl_action an den Sendern von …/_action/status, die eines Diensts an den
# Diensten der Knoten.
EINPARKEN_KNOTEN = 'tuerweg_planer'
# Baum mit Etappen (raumfahrt_kern.launch.py EINPARKEN_BAUM,
# EINPARKEN_FREIKOMMEN_BAUM; ein Test hält sie gleich): Mit dem Schalter
# starten bt_navigator und mission_manager diesen Baum, nicht UMFAHREN_BAUM.
EINPARKEN_BAUM = 'navigate_to_pose_raumfahrt_einparken.xml'
EINPARKEN_FREIKOMMEN_BAUM = 'navigate_to_pose_raumfahrt_freikommen_einparken.xml'
PLANER_AKTION = '/compute_path_to_pose'
EINPARKEN_PLANER_AKTION = '/planer/compute_path_to_pose'
EINPARKEN_AKTIONEN = (PLANER_AKTION, EINPARKEN_PLANER_AKTION)
PFAD_PRUEFUNG = '/is_path_valid'
EINPARKEN_PLANER_PRUEFUNG = '/planer/is_path_valid'
EINPARKEN_DIENSTE = (PFAD_PRUEFUNG, EINPARKEN_PLANER_PRUEFUNG)
EINPARKEN_SERVER_SOLL = {
    True: {PLANER_AKTION: (EINPARKEN_KNOTEN,), EINPARKEN_PLANER_AKTION: ('planner_server',),
           PFAD_PRUEFUNG: (EINPARKEN_KNOTEN,), EINPARKEN_PLANER_PRUEFUNG: ('planner_server',)},
    False: {PLANER_AKTION: ('planner_server',), EINPARKEN_PLANER_AKTION: (),
            PFAD_PRUEFUNG: ('planner_server',), EINPARKEN_PLANER_PRUEFUNG: ()},
}
EINPARKEN_HINWEIS = ('vor engen Türen der gespeicherten Karte hält Amadeus auf der Türachse, '
                     'dreht zur Tür und fährt gerade hindurch; ohne Platz zum Drehen oder mit '
                     'Hindernis bleibt der Weg des Planers')
# Geladene Umgebung gegen diesen Stand mit dem Schalter (Pflicht: Sie
# bestimmen den Weg, den der Regler abfährt, und wann eine Etappe endet)
EINPARKEN_VERGLEICHE = (
    ('Einparken-Regel', 'robot_navigation', '*/robot_navigation/einparken.py',
     'src/robot_navigation/robot_navigation/einparken.py'),
    ('Türweg-Regel', 'robot_navigation', '*/robot_navigation/tuerweg.py',
     'src/robot_navigation/robot_navigation/tuerweg.py'),
    ('Haltepunkt-Regel', 'robot_navigation', '*/robot_navigation/haltepunkt.py',
     'src/robot_navigation/robot_navigation/haltepunkt.py'),
    ('Durchfahrt-Regel', 'robot_navigation', '*/robot_navigation/durchfahrt.py',
     'src/robot_navigation/robot_navigation/durchfahrt.py'),
    ('Laserbild-Regel', 'robot_navigation', '*/robot_navigation/laserbild.py',
     'src/robot_navigation/robot_navigation/laserbild.py'),
    ('Einparken-Knoten', 'robot_navigation', '*/robot_navigation/tuerweg_planer.py',
     'src/robot_navigation/robot_navigation/tuerweg_planer.py'),
    ('Einparken-Baum', 'mission_manager',
     'share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml',
     'src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_einparken.xml'),
    ('Einparken-Baum mit Freikommen', 'mission_manager',
     'share/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen_einparken.xml',
     'src/mission_manager/behavior_trees/navigate_to_pose_raumfahrt_freikommen_einparken.xml'),
    ('Einparken-Regler', 'robot_bringup', 'share/robot_bringup/config/nav2_einparken.yaml',
     'src/robot_bringup/config/nav2_einparken.yaml'),
)
# Paket Annäherung: beide Dateien Pflicht (Schutzkette und Weg)
ANNAEHERUNG_VERGLEICHE = (
    ('Kollisionsmonitor Annäherung', 'robot_bringup',
     'share/robot_bringup/config/kollisionsmonitor_annaeherung.yaml',
     'src/robot_bringup/config/kollisionsmonitor_annaeherung.yaml'),
    ('Planer und Regler Annäherung', 'robot_bringup',
     'share/robot_bringup/config/nav2_annaeherung.yaml',
     'src/robot_bringup/config/nav2_annaeherung.yaml'),
)

# Beide Pakete zusammen, --annaeherung und --freikommen (KONZEPT 10.44; ein Test hält
# die Werte gleich mit raumfahrt_kern.launch.py, der Einstellung des
# Kollisionsmonitors und dem Fahrtor): Aus einer Klemme an einer engen Tür setzt Amadeus
# gerade zurück. Der Kollisionsmonitor prüft dann gegen die Kontur vom Knoten
# monitor_kontur (voll, außer bei gerader Rückfahrt), sein Rückhalt StopKontur reicht nur
# bis zum Gehäuse, und das Fahrtor lässt vorwärts nur durch, solange der Monitor selbst
# meldet, dass er mit der vollen Kontur rechnet (ZURUECK_SICHT). Freikommen und
# tuerweg_planer lesen mit, was vor und nach dem Monitor befohlen wird; ob Amadeus
# zurücksetzen darf, sagt der Planer dem Knoten freikommen (ZURUECK_ERLAUBNIS).
ZURUECK_KNOTEN = 'monitor_kontur'
ZURUECK_KONTUR = '/kollisionsmonitor_kontur'
ZURUECK_SICHT = '/kollisionsmonitor_sicht'
ZURUECK_ERLAUBNIS = '/tuerweg/rueckzug_json'
# So alt darf diese Meldung im Fahrtor höchstens sein (FREIKOMMEN_KONTUR_ALTER_S), sonst
# hält es an; der Monitor meldet mit jedem Fahrbefehl (20 Hz, auch im Stand)
ZURUECK_SICHT_ALTER_S = 0.5
ZURUECK_STOPKONTUR = ((0.31, 0.23), (0.31, -0.23), (-0.11, -0.23), (-0.11, 0.23))
ZURUECK_MONITOR_SOLL = {'Annaeherung.footprint_topic': ZURUECK_KONTUR,
                        'Annaeherung.visualize': True,
                        'Annaeherung.polygon_pub_topic': ZURUECK_SICHT}
ZURUECK_TOR_SOLL = {'freikommen_annaeherung': True}
ZURUECK_QUELLEN = {ZURUECK_KONTUR: ZURUECK_KNOTEN, ZURUECK_SICHT: MONITOR,
                   ZURUECK_ERLAUBNIS: EINPARKEN_KNOTEN}
# Diese Knoten müssen das Thema empfangen (weitere, etwa Anzeigen, sind erlaubt): Sonst
# rechnete der Kollisionsmonitor ohne Kontur, oder das Fahrtor bliebe zu
ZURUECK_LESER = {ZURUECK_KONTUR: MONITOR, ZURUECK_SICHT: 'cmd_vel_mission_gate',
                 ZURUECK_ERLAUBNIS: FREIKOMMEN_KNOTEN}
ZURUECK_EMPFAENGER = {
    '/cmd_vel_smoothed': (FREIKOMMEN_KNOTEN, EINPARKEN_KNOTEN, ZURUECK_KNOTEN),
    '/cmd_vel': (FREIKOMMEN_KNOTEN, EINPARKEN_KNOTEN)}
ZURUECK_WIRKUNG = ('Klemmt Amadeus in einer engen Tür, setzt er gerade zurück, höchstens 0,24 m '
                   'mit 0,02 m/s, nur dorthin, wo sein Gehäuse eben war, und setzt versetzt neu '
                   'an')
ZURUECK_VERGLEICHE = (
    ('Kollisionsmonitor Zurücksetzen', 'robot_bringup',
     'share/robot_bringup/config/kollisionsmonitor_annaeherung_zurueck.yaml',
     'src/robot_bringup/config/kollisionsmonitor_annaeherung_zurueck.yaml'),
    ('Kontur für den Kollisionsmonitor', 'robot_navigation',
     '*/robot_navigation/monitor_kontur.py',
     'src/robot_navigation/robot_navigation/monitor_kontur.py'),
    ('Kontur der Rückfahrt', 'robot_navigation', '*/robot_navigation/rueckfahr_kontur.py',
     'src/robot_navigation/robot_navigation/rueckfahr_kontur.py'),
    ('Freikommen-Grenzen', 'robot_navigation', '*/robot_navigation/freikommen_gleichlauf.py',
     'src/robot_navigation/robot_navigation/freikommen_gleichlauf.py'),
)

# Selbstheilung der Sensoren (Startargument sensorheilung in
# raumfahrt_kern.launch.py SENSORHEILUNG_TOR, SENSORHEILUNG_MISSION und
# raumfahrt_basis.launch.py; KONZEPT 10.42; ein Test hält Knoten, Namen und
# Werte gleich). Je Name einzeln gefragt: Ein Stand davor kennt ihn nicht.
# (Knoten, Parameter, Wert mit dem Schalter); ohne ihn „nicht deklariert oder
# false“. Den des Antriebs nur, wenn base_hardware im Netz ist.
SENSORHEILUNG_SCHALTER = (('cmd_vel_mission_gate', 'hwt_selbstheilung', True),
                          (AUFTRAGSDIENST, 'status_sparsam', True))
SENSORHEILUNG_ANTRIEB = (ANTRIEB_KNOTEN, 'encoder_selbstheilung', True)
# Dazu die Meldung „Stillstand“, solange die Radmessung fehlt: base_hardware sendet
# sie, der EKF liest sie als zweite Quelle (raumfahrt_basis.launch.py
# STILLSTAND_THEMA; ohne sie läuft /odom mit dem letzten Tempo weiter). Nur mit
# --sensorheilung und Antrieb gefragt: Sonst ist das Thema leer.
SENSORHEILUNG_WERTE = (
    (ANTRIEB_KNOTEN, 'stillstand_topic', '/fusion/hwt601/stillstand'),
    ('hwt601_mapping_ekf', 'odom1', '/fusion/hwt601/stillstand'))
SENSORHEILUNG_HINWEIS = ('setzen Kreisel oder Radsensoren aus, hält Amadeus an; sind sie wieder '
                         'gesund, geht die laufende Raumfahrt von selbst weiter, statt bis zum '
                         'Neustart zu sperren; nach einem NOT-AUS am Gerät (Motoren stumm) fährt '
                         'nur ein neuer Auftrag')
SENSORHEILUNG_VERGLEICHE = (
    ('Sensorprüfung', 'robot_state_estimation',
     '*/robot_state_estimation/hwt601_fusion_health.py',
     'src/robot_state_estimation/robot_state_estimation/hwt601_fusion_health.py'),
    ('Sensorprüfung im Fahrtor', 'robot_state_estimation',
     '*/robot_state_estimation/hwt601_fusion_guard.py',
     'src/robot_state_estimation/robot_state_estimation/hwt601_fusion_guard.py'),
    ('Antriebsknoten', 'base_hardware', '*/base_hardware/base_hardware_node.py',
     'src/base_hardware/base_hardware/base_hardware_node.py'),
)
# Von selbst weiterfahren (Startargument weiterfahren, WEITERFAHREN_MISSION und
# WEITERFAHREN_STUFEN; ein Test hält beide gleich). Die Namen nach dem ersten
# deklariert der Missionsdienst nur mit dem Schalter; gefragt werden sie nur mit
# ihm. weiterfahren_sensorpruefung steht nur in der Simulation auf false. Mit dem
# Schalter liest der Missionsdienst /cmd_vel mit (steht Amadeus trotz Fahrbefehl,
# endet die Fahrt).
WEITERFAHREN_SCHALTER = ((AUFTRAGSDIENST, 'weiterfahren', True),)
WEITERFAHREN_WERTE = ((AUFTRAGSDIENST, 'antriebsbefehl_topic', '/cmd_vel'),
                      (AUFTRAGSDIENST, 'weiterfahren_sensorpruefung', True))
WEITERFAHREN_STUFEN = ('pruefen', 'suchen', 'umsehen', 'selbst')
WEITERFAHREN_GRUND_SENSORHEILUNG = (
    'Schalter --weiterfahren nur zusammen mit --sensorheilung (sonst bleibt das Fahrtor nach '
    'einem Sensorhalt zu, solange die Raumfahrt wartet)')
WEITERFAHREN_GRUND_STUFE = (
    'Schalter --weiterfahren nur mit --wiederfinden pruefen, suchen, umsehen oder selbst (es '
    'fährt nur mit streng bestätigtem Standort weiter)')
WEITERFAHREN_GRUND_SCHARF = (
    'Schalter --weiterfahren nur zusammen mit --bewegung-scharf (sonst merkt Amadeus nicht, '
    'dass ihn jemand bewegt hat, und führe danach von selbst weiter)')
WEITERFAHREN_HINWEIS = ('hält ihn eine Person, ein Hindernis oder ein Sensor an, wartet Amadeus '
                        'im Stand und fährt dieselbe Raumfahrt von selbst weiter, sobald es geht; '
                        'NOT-AUS und „Fahrt abbrechen“ beenden sie')
WEITERFAHREN_VERGLEICHE = (
    ('Weiterfahren-Regeln', 'mission_manager', '*/mission_manager/weiterfahrt.py',
     'src/mission_manager/mission_manager/weiterfahrt.py'),
)


def rueckwaerts_probe_belegt(probe=None) -> bool:
    """RUECKWAERTS_PROBE belegt (nicht leerer Text); ohne Angabe die dieses Stands."""
    if probe is None:
        probe = getattr(freikommen_spur, 'RUECKWAERTS_PROBE', None)
    return isinstance(probe, str) and bool(probe.strip())


def freikommen_tor_stand(wert) -> Optional[dict]:
    """Stand des Fahrtors (Schema fahrtor_freikommen.v1) oder None (fail-closed)."""
    if not isinstance(wert, dict) or wert.get('schema') != FREIKOMMEN_TOR_SCHEMA:
        return None
    zahl_ok = all(not isinstance(wert.get(n), bool) and isinstance(wert.get(n), (int, float))
                  for n in ('zulaessig_m', 'gefahren_m'))
    if not (isinstance(wert.get('aktiv'), bool) and zahl_ok
            and isinstance(wert.get('rueckfahrten'), int)
            and not isinstance(wert.get('rueckfahrten'), bool)
            and isinstance(wert.get('sperrgrund'), str)
            and isinstance(wert.get('spur_grund'), str)):
        return None
    return wert


def freikommen_knoten_stand(wert) -> Optional[dict]:
    """Stand des Knotens (Schema freikommen.v1) oder None (fail-closed)."""
    if not isinstance(wert, dict) or wert.get('schema') != FREIKOMMEN_STAND_SCHEMA:
        return None
    if not (isinstance(wert.get('zustand'), str) and isinstance(wert.get('kennwort'), str)
            and isinstance(wert.get('rueckfahrten_fahrt'), int)
            and not isinstance(wert.get('rueckfahrten_fahrt'), bool)):
        return None
    return wert


# ---------------------------------------------------------------------------
#  Kleinigkeiten
# ---------------------------------------------------------------------------

def zahl(wert: float, stellen: int = 2) -> str:
    return f'{wert:.{stellen}f}'.replace('.', ',')


def zahl_genau(wert: float) -> str:
    """So viele Nachkommastellen wie nötig, mindestens eine, höchstens sechs (20,0; 20,001)."""
    text = f'{wert:.6f}'.rstrip('0')
    return (text + '0' if text.endswith('.') else text).replace('.', ',')


def zahl_exakt(wert: float) -> str:
    """Wie zahl_genau; reichen sechs Stellen nicht, alle (20,0000005; nie gerundet)."""
    text = zahl_genau(wert)
    if float(text.replace(',', '.')) == float(wert):
        return text
    return repr(float(wert)).replace('.', ',')


def vor(alter: Optional[float]) -> str:
    return 'nie' if alter is None else f'vor {zahl(alter)} s'


def kurz(text, laenge: int = 140) -> str:
    text = ' '.join(str(text).split())
    return text if len(text) <= laenge else text[:laenge - 1] + '…'


def ist_beobachter(name: str) -> bool:
    """Mitlesendes Werkzeug als EMPFÄNGER (am Namen); als Sender zählt jeder."""
    return name.startswith(BEOBACHTER)


def ros2cli_grund(name: str, angaben: Optional[dict] = None) -> Optional[str]:
    """Warum ein ros2-Kommando („_ros2cli_…“) nicht nur liest; None, wenn es nur liest.

    ``angaben``: {Knoten: {'sendet': [...], 'aktionen': [...], 'dienste': [...]}
    oder None (nicht lesbar)} aus dem Graphen (graph_angaben). Ohne Angaben
    ist nicht nachweisbar, dass es nur liest (fail closed), außer beim Daemon.
    """
    info = (angaben or {}).get(name)
    if not (isinstance(info, dict) and all(isinstance(info.get(k), (list, tuple))
                                           for k in ('sendet', 'aktionen', 'dienste'))):
        return None if name.startswith(ROS2CLI_DAEMON) else 'Sender und Aktionen nicht prüfbar'
    teile = []
    if info['sendet']:
        teile.append('sendet ' + ', '.join(info['sendet']))
    if info['aktionen']:
        teile.append('Kunde der Aktion ' + ', '.join(info['aktionen']))
    if info['dienste']:
        teile.append('ruft ' + ', '.join(info['dienste']))
    return '; '.join(teile) or None


def liest_nur(name: str, angaben: Optional[dict] = None) -> bool:
    """Mitlesendes Werkzeug als Knoten: ros2-Kommandos nur, wenn sie nachweislich nur lesen."""
    if name.startswith(ROS2CLI):
        return ros2cli_grund(name, angaben) is None
    return ist_beobachter(name)


def raumfahrt_knoten(stufe: str = 'aus', freikommen: bool = False,
                     einparken: bool = False, annaeherung: bool = False) -> tuple:
    """Knoten der Raumfahrt mit der verlangten Stufe des Pakets Wiederfinden.

    RAUMFAHRT_KNOTEN (mit aus wie vor dem Paket), ab ihrer Stufe dazu die
    Knoten aus WIEDERFINDEN_KNOTEN (mit umsehen localization_look_around),
    mit dem Schalter freikommen dazu FREIKOMMEN_KNOTEN, mit dem Schalter
    einparken dazu EINPARKEN_KNOTEN, mit freikommen und annaeherung zusammen
    dazu ZURUECK_KNOTEN.
    """
    rang = wiederfinden_rang(stufe)
    return tuple(RAUMFAHRT_KNOTEN) + tuple(
        knoten for knoten, ab in WIEDERFINDEN_KNOTEN.items()
        if rang >= wiederfinden_rang(ab)) + ((FREIKOMMEN_KNOTEN,) if freikommen else ()) + (
        (EINPARKEN_KNOTEN,) if einparken else ()) + (
        (ZURUECK_KNOTEN,) if freikommen and annaeherung else ())


def ist_bekannter_knoten(name: str, angaben: Optional[dict] = None,
                         stufe: str = 'aus', freikommen: bool = False,
                         einparken: bool = False, annaeherung: bool = False) -> bool:
    """Erlaubnisliste für den laufenden Start.

    Knoten der Raumfahrt (Basis, Kern, App-Dienste; mit der Stufe des Pakets
    Wiederfinden: raumfahrt_knoten), ihre Nebenknoten und mitlesende
    Werkzeuge (ein ros2-Kommando nur mit ``angaben``, die zeigen, dass es
    nur liest; liest_nur).
    """
    return (name in raumfahrt_knoten(stufe, freikommen, einparken, annaeherung)
            or name in NEBENKNOTEN
            or liest_nur(name, angaben) or NEBENKNOTEN_MUSTER.fullmatch(name) is not None)


def liste(namen) -> str:
    return ', '.join(namen) or 'keiner'


# ---------------------------------------------------------------------------
#  Vor dem Start: Prozesse, Geräte, Pakete, Auftrag, Terminal (ohne ROS)
# ---------------------------------------------------------------------------

def eigene_pids(proc: Path, pid: int) -> set[str]:
    """Der eigene Prozess und seine Vorfahren (Startskript, Shell, nohup …), ohne PID 1."""
    eigen: set[str] = set()
    aktuell = str(pid)
    for _ in range(64):
        if not aktuell.isdigit() or aktuell in ('0', '1') or aktuell in eigen:
            break
        eigen.add(aktuell)
        try:
            text = (proc / aktuell / 'status').read_text(errors='replace')
        except OSError:
            break
        aktuell = next((z.split(':', 1)[1].strip() for z in text.splitlines()
                        if z.startswith('PPid:')), '0')
    return eigen


def bezeichnung(argv: Sequence[str]) -> Optional[str]:
    """Was dieser Prozess ist, oder None, wenn er neben der Raumfahrt nicht stört.

    Zuerst die Regeln von karte_ansehen_pruefen.py (Knoten der Pakete, Starts
    der Handkartierung, ros2 launch/run/topic pub, Kartierdienst), dann:
    ein Raumauftrag, der nicht nur beobachtet; eine Startdatei, die ein
    Python-Prozess direkt ausführt (z. B. raumfahrt.launch.py in einer Probe);
    ein Startskript ``start_*.sh``. Erkannt wird nur an Programm und
    Skriptpfad, nie an losen Wörtern einer Shell-Kommandozeile.
    """
    argv = list(argv)
    name = pruefen._bezeichnung(argv)
    if name:
        return name
    if len(argv) < 2:
        return None
    programm = os.path.basename(argv[0])
    if os.path.basename(argv[1]) == RAUMAUFTRAG:
        return None if '--beobachten' in argv[2:] else 'Raumauftrag'
    if programm.startswith('python'):
        start = next((t for t in argv[1:] if t.endswith('.launch.py') and ' ' not in t), None)
        if start:
            return f'Start {os.path.basename(start)[:-len(".launch.py")]}'
    if programm in ('bash', 'sh', 'dash') and '-c' not in argv[1:]:
        skript = next((t for t in argv[1:] if not t.startswith('-')), '')
        if (' ' not in skript and os.path.basename(skript).startswith('start_')
                and skript.endswith('.sh')):
            return f'Startskript {os.path.basename(skript)}'
    return None


def fremde_starts(proc: Path = Path('/proc'), pid: Optional[int] = None) -> list[str]:
    """Andere Starts von Amadeus; der eigene Prozess und seine Vorfahren zählen nicht."""
    eigen = eigene_pids(proc, os.getpid() if pid is None else pid)
    try:
        eintraege = sorted((e.name for e in proc.iterdir() if e.name.isdigit()), key=int)
    except OSError:
        return [f'{proc} nicht lesbar']
    funde = []
    for nummer in eintraege:
        if nummer in eigen:
            continue
        argv = pruefen._argumente(nummer, proc)
        name = bezeichnung(argv) if argv else None
        if name:
            funde.append(f'PID {nummer}: {name}')
    return funde


# Nebenprogramme (KONZEPT 10.48): Was vor dem Start schon so viel eines Kerns braucht, fehlt
# der Raumfahrt. In K-6x liefen rustdesk (40 %) und claude-desktop (22 %) mit, bei einer Last
# von 13 bis 18 auf sechs Kernen. Nur ein Hinweis, nie ein Grund; beendet wird nichts.
NEBENPROGRAMM_AB = 10.0         # % eines Kerns
NEBENPROGRAMM_MESSEN_S = 1.0
NEBENPROGRAMME_HOECHSTENS = 5


def rechenzeiten(proc: Path = Path('/proc')) -> dict:
    """{PID: (Name, verbrauchte Rechenzeit in Ticks)} aus /proc/PID/stat; Unlesbares fehlt."""
    zeiten = {}
    try:
        nummern = [e.name for e in proc.iterdir() if e.name.isdigit()]
    except OSError:
        return zeiten
    for nummer in nummern:
        try:
            text = (proc / nummer / 'stat').read_text(encoding='utf-8', errors='replace')
            name, rest = text[text.index('(') + 1:].rsplit(')', 1)   # Name darf Klammern haben
            felder = rest.split()
            zeiten[nummer] = (name, int(felder[11]) + int(felder[12]))
        except (OSError, ValueError, IndexError):
            continue
    return zeiten


def nebenprogramme(proc: Path = Path('/proc'), pid: Optional[int] = None,
                   warten: Callable[[float], None] = time.sleep) -> list[tuple[str, float]]:
    """Programme ab NEBENPROGRAMM_AB Prozent eines Kerns: [(Name, Prozent)], je Name
    zusammengezählt, die größten zuerst. Der eigene Prozess und seine Vorfahren zählen nicht."""
    vorher = rechenzeiten(proc)
    if not vorher:
        return []
    warten(NEBENPROGRAMM_MESSEN_S)
    eigen = eigene_pids(proc, os.getpid() if pid is None else pid)
    summe: dict = {}
    for nummer, (name, ticks) in rechenzeiten(proc).items():
        if nummer in vorher and nummer not in eigen and vorher[nummer][0] == name:
            summe[name] = summe.get(name, 0) + max(0, ticks - vorher[nummer][1])
    je = 100.0 / (os.sysconf('SC_CLK_TCK') * NEBENPROGRAMM_MESSEN_S)
    funde = [(name, ticks * je) for name, ticks in summe.items()
             if ticks * je >= NEBENPROGRAMM_AB]
    return sorted(funde, key=lambda f: (-f[1], f[0]))[:NEBENPROGRAMME_HOECHSTENS]


def nebenprogramme_zeile(funde: Sequence[tuple[str, float]]) -> str:
    if not funde:
        return f'Nebenprogramme: keins braucht mehr als {NEBENPROGRAMM_AB:.0f} % eines Kerns'
    return ('Nebenprogramme (Hinweis): ' + ', '.join(f'{n} {p:.0f} %' for n, p in funde)
            + ' eines Kerns; sie nehmen der Raumfahrt Rechenzeit. Vor der Fahrt schließen, was '
              'gerade nicht gebraucht wird')


def fehlende_pakete(pakete: Sequence[str] = PAKETE,
                    finder: Optional[Callable[[str], Optional[str]]] = None
                    ) -> tuple[list[str], Optional[str]]:
    """(fehlende Pakete, Fehler); ``finder`` liefert den Präfix oder None."""
    if finder is None:
        finder = _paketpraefix_finder()
        if finder is None:
            return list(pakete), 'ament_index_python fehlt (ROS-Umgebung nicht geladen)'
    return [p for p in pakete if not finder(p)], None


def _paketpraefix_finder() -> Optional[Callable[[str], Optional[str]]]:
    try:
        from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    except ImportError:
        return None

    def finder(name: str) -> Optional[str]:
        try:
            return get_package_prefix(name)
        except (PackageNotFoundError, ValueError):
            return None
    return finder


def geraete_befund(geraete=GERAETE, proc: Path = Path('/proc')) -> list[dict]:
    """Je Gerät: Pfad, echter Pfad (None = fehlt), eigene Prozesse, die es offen haben."""
    ziele = {name: os.path.realpath(pfad) for name, pfad in geraete if os.path.exists(pfad)}
    nutzer = sitzung.geraete_nutzer(ziele, proc)
    return [{'name': name, 'pfad': pfad, 'echt': ziele.get(name),
             'nutzer': list(nutzer.get(name, []))} for name, pfad in geraete]


def auftrag_titel(datei: Path = AUFTRAG) -> Optional[str]:
    """Erste Überschrift von AUFTRAG.md als ganze Zeile („# …“); None, wenn die Datei fehlt."""
    try:
        text = datei.read_text(encoding='utf-8-sig')        # ohne BOM vor der ersten Zeile
    except (OSError, UnicodeError):
        return None
    return next((z.strip() for z in text.splitlines() if z.startswith('#')), '')


def auftrag_zeile(zeile: str) -> str:
    """NFKC, ohne unsichtbare Formatzeichen, Leerraum zu einem Leerzeichen (Groß/klein bleibt)."""
    text = unicodedata.normalize('NFKC', str(zeile))
    # Formatzeichen (weicher Trennstrich, Nullbreite …) trennen sonst Wörter
    # unsichtbar: „K​-6c“ wäre keine Stufe, „wider­rufen“ kein Sperrwort.
    text = ''.join(z for z in text if unicodedata.category(z) != 'Cf')
    return ' '.join(text.split())


def auftrag_normal(zeile: str) -> str:
    """Wie auftrag_zeile, dazu ohne Groß/klein (casefold) und Striche als „-“."""
    return auftrag_zeile(zeile).casefold().translate(_STRICHE)


def _freigabe_gruende(titel: str, heute: date) -> list[str]:
    """Die datierte Freigabe am Ende des Titels (AUFTRAG_FREIGABE) -> Gründe."""
    treffer = list(AUFTRAG_FREIGABE.finditer(titel))
    ende = treffer[-1] if treffer else None              # die letzte Freigabe im Titel
    if ende is None:
        if AUFTRAG_MIT_ANTRIEB in titel:
            return [f'der Titel endet nicht genau mit „{AUFTRAG_FREIGABE_TEXT}“ (Freigabe mit '
                    'Datum fehlt oder ist anders geschrieben; docs/handkartierung/AUFTRAG.md) – '
                    'ohne festgehaltene Freigabe keine Fahrt']
        return [f'der aktuelle Auftrag nennt keine datierte Freigabe „{AUFTRAG_FREIGABE_TEXT}“ '
                '(docs/handkartierung/AUFTRAG.md) – ohne festgehaltene Freigabe keine Fahrt']
    if ende.end() != len(titel):
        rest = titel[ende.end():].strip()
        return [f'der Titel endet nicht mit der Freigabe „{AUFTRAG_FREIGABE_TEXT}“ (danach steht '
                f'„{kurz(rest, 60)}“; docs/handkartierung/AUFTRAG.md) – ohne festgehaltene '
                'Freigabe keine Fahrt']
    text = '.'.join(ende.groups())
    tag, monat, jahr = (int(teil) for teil in ende.groups())
    try:
        datum = date(jahr, monat, tag)
    except ValueError:
        return [f'Datum der Freigabe ungültig ({text}; docs/handkartierung/AUFTRAG.md) – ohne '
                'festgehaltene Freigabe keine Fahrt']
    if datum > heute:
        return [f'Datum der Freigabe liegt in der Zukunft ({text}, heute laut diesem Rechner '
                f'{heute:%d.%m.%Y}; docs/handkartierung/AUFTRAG.md) – Datum oder Uhr des '
                'Rechners prüfen']
    if (heute - datum).days > FREIGABE_TAGE:
        return [f'Freigabe vom {text} ist älter als {FREIGABE_TAGE} Tage (heute laut diesem '
                f'Rechner {heute:%d.%m.%Y}; docs/handkartierung/AUFTRAG.md) – Freigabe neu '
                'festhalten']
    return []


def auftrag_gruende(zeile: Optional[str], heute: Optional[date] = None) -> list[str]:
    """Gründe gegen eine Fahrt mit Antrieb laut Auftrag (festes Muster, datierte Freigabe).

    ``zeile``: die erste Überschrift von AUFTRAG.md, ganz (auftrag_titel).
    ``heute``: Vergleichsdatum; None = lokales Datum dieses Rechners.
    Frei nur genau in der Form „# Aktueller Auftrag der Handkartierung:
    K-6x – TITEL (mit Antrieb, freigegeben am TT.MM.JJJJ)“: Der Titel
    beginnt mit genau einer Stufe K-6, K-6a … und endet mit dieser Freigabe;
    ihr Datum ist gültig, nicht in der Zukunft und höchstens FREIGABE_TAGE
    Tage alt (keine Toleranz für eine falsch gehende Uhr). Die Überschrift
    nennt nur diese eine Freigabe („freigegeben am“ genau einmal), keine
    weitere Stufe K-<Zahl> und nirgends „ohne Antrieb“,
    „motorlos“, „nur lesen“ oder eine starke Sperre (AUFTRAG_SPERRWOERTER,
    ganze Wörter). Alles andere, auch ein unbekanntes Format, ist ein Grund.
    """
    heute = heute or date.today()
    if zeile is None:
        return ['Auftrag nicht lesbar (docs/handkartierung/AUFTRAG.md) – ohne festgehaltene '
                'Freigabe keine Fahrt']
    normal = auftrag_normal(zeile)
    form = auftrag_zeile(zeile).startswith(AUFTRAG_KOPF)
    if form:
        titel = normal[len(AUFTRAG_KOPF):].strip()
    else:
        titel = (normal.split(':', 1)[1] if ':' in normal else normal).strip()
    if not titel or AUFTRAG_KEINER.match(titel):
        return ['kein aktueller Auftrag in docs/handkartierung/AUFTRAG.md – ohne festgehaltene '
                'Freigabe keine Fahrt']
    gruende = []
    if not form:
        gruende.append('die erste Überschrift von docs/handkartierung/AUFTRAG.md heißt nicht '
                       f'„{AUFTRAG_KOPF}K-6… {AUFTRAG_FREIGABE_TEXT}“ – ohne festgehaltene '
                       'Freigabe keine Fahrt')
    # jede starke Sperre einmal, in der Reihenfolge der Überschrift
    sperren = list(dict.fromkeys(t.group(0) for t in AUFTRAG_SPERRE.finditer(normal)))
    if sperren:
        gruende.append('der Auftrag ist nicht freigegeben oder vorbei ('
                       + ', '.join(f'„{wort}“' for wort in sperren) + ' in der ersten '
                       'Überschrift von docs/handkartierung/AUFTRAG.md) – ohne festgehaltene '
                       'Freigabe keine Fahrt')
    marken = len(AUFTRAG_FREIGABE_MARKE.findall(normal))
    if marken > 1:
        gruende.append(f'die erste Überschrift nennt mehr als eine Freigabe („freigegeben am“ '
                       f'{marken}-mal) – ein Auftrag mit Antrieb nennt genau eine datierte '
                       f'Freigabe „{AUFTRAG_FREIGABE_TEXT}“ am Ende des Titels '
                       '(docs/handkartierung/AUFTRAG.md)')
    verboten = [wort for wort in AUFTRAG_OHNE_ANTRIEB if wort in normal]
    if verboten:
        gruende.append(f'der aktuelle Auftrag ist ohne Antrieb („{verboten[0]}“ in '
                       'docs/handkartierung/AUFTRAG.md)')
    else:
        gruende.extend(_freigabe_gruende(titel, heute))
    if not AUFTRAG_STUFE.match(titel):
        gruende.append('der aktuelle Auftrag ist keiner der Stufe K-6 (der Titel beginnt nicht '
                       'mit K-6, K-6a …; Raumfahrt; docs/handkartierung/AUFTRAG.md)')
    stufen = AUFTRAG_STUFEN.findall(normal)
    if len(stufen) > 1:
        gruende.append('die erste Überschrift nennt mehr als eine Stufe ('
                       + ', '.join('K' + s[1:] for s in stufen) + ') – ein Auftrag mit Antrieb '
                       'nennt genau eine Stufe K-6… am Anfang des Titels '
                       '(docs/handkartierung/AUFTRAG.md)')
    return gruende


def _stat_felder(proc: Path, pid: int) -> list[str]:
    """Felder von /proc/PID/stat nach dem Programmnamen (Zustand, PPid, PGrp, …)."""
    stat = (proc / str(pid) / 'stat').read_text(errors='replace')
    return stat.rsplit(')', 1)[1].split()


def _ignorierte_signale(proc: Path, pid: int) -> int:
    """Maske SigIgn aus /proc/PID/status: Bit n-1 = Signal n (SIGHUP Bit 0, SIGINT Bit 1)."""
    status = (proc / str(pid) / 'status').read_text(errors='replace')
    return int(next(z.split()[1] for z in status.splitlines() if z.startswith('SigIgn:')), 16)


def sighup_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn ein Abbruch des Terminals (SIGHUP) den Start beenden könnte.

    Gefahr nur, wenn der Start ein steuerndes Terminal hat und SIGHUP nicht
    ignoriert (nohup ignoriert es, ein Start in eigener Sitzung hat keins).
    """
    try:
        terminal = int(_stat_felder(proc, pid)[4])
        ignoriert = bool(_ignorierte_signale(proc, pid) & 1)     # SIGHUP = 1 -> Bit 0
    except (OSError, IndexError, ValueError, StopIteration):
        return f'Terminal des Starts (PID {pid}) nicht prüfbar'
    if terminal != 0 and not ignoriert:
        return ('der Start hängt an einem Terminal und ignoriert SIGHUP nicht: Bricht die '
                'Verbindung ab, endet der Antrieb ohne Stoppbefehl. Mit nohup … < /dev/null & '
                'starten (tools/kartierung/README.md)')
    return None


def sigint_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn der Start SIGINT ignoriert (mit und ohne Antrieb).

    Ein Start im Hintergrund aus einer Shell ohne Jobsteuerung (etwa ein
    Skript oder Werkzeugaufruf mit „nohup … &“) erbt SIGINT als ignoriert.
    Dann setzt bash seine Falle nicht, und ros2 launch übergeht SIGINT: Das
    eine SIGINT zum Beenden wirkte nicht, der Start liefe weiter (mit
    Antrieb bestromt). ``env --default-signal=INT`` stellt es zurück.
    """
    try:
        ignoriert = bool(_ignorierte_signale(proc, pid) & 2)     # SIGINT = 2 -> Bit 1
    except (OSError, IndexError, ValueError, StopIteration):
        return f'Signale des Starts (PID {pid}) nicht prüfbar'
    if ignoriert:
        return ('der Start ignoriert SIGINT (geerbt, etwa von „nohup … &“ aus einem Skript): '
                'Das eine SIGINT zum Beenden wirkte nicht, ros2 launch und die Knoten liefen '
                f'weiter. So starten: {RICHTIGER_START}')
    return None


def vordergrund_gefahr(proc: Path, pid: int) -> Optional[str]:
    """Grund, wenn der Start in der Vordergrund-Prozessgruppe seines Terminals läuft.

    /proc/PID/stat: tty_nr != 0 und tpgid == pgrp. Dann träfe ein Strg+C im
    Terminal ros2 launch und alle Knoten zugleich (jeder Knoten bekäme sein
    SIGINT doppelt, README „Prozesse sauber beenden“).
    """
    try:
        felder = _stat_felder(proc, pid)
        gruppe, terminal, vordergrund = int(felder[2]), int(felder[4]), int(felder[5])
    except (OSError, IndexError, ValueError):
        return f'Prozessgruppe des Starts (PID {pid}) nicht prüfbar'
    if terminal != 0 and vordergrund == gruppe:
        return ('der Start läuft im Vordergrund eines Terminals: Strg+C träfe ros2 launch und '
                f'alle Knoten zugleich. Im Hintergrund starten: {RICHTIGER_START} '
                '(tools/kartierung/README.md)')
    return None


def _installiert(praefix: str, muster: str) -> Optional[str]:
    if not muster.startswith('*/'):
        pfad = os.path.join(praefix, muster)
        return pfad if os.path.isfile(pfad) else None
    rest = muster[2:]
    for ort in ('lib/python3*/site-packages', 'local/lib/python3*/dist-packages'):
        treffer = sorted(glob.glob(os.path.join(praefix, ort, rest)))
        if treffer:
            return treffer[0]
    return None


def wiederfinden_rang(stufe: str) -> int:
    """Rang der Stufe in WIEDERFINDEN_STUFEN (aus = 0); jede schließt die vorige ein."""
    return WIEDERFINDEN_STUFEN.index(stufe)


def installierte_vergleiche(finder: Optional[Callable[[str], Optional[str]]] = None,
                            wiederfinden: str = 'aus',
                            freikommen: bool = False,
                            einparken: bool = False,
                            annaeherung: bool = False,
                            sensorheilung: bool = False,
                            weiterfahren: bool = False) -> tuple[list[str], list[str]]:
    """Gleichen die geladenen Pakete diesem Stand? -> (Zeilen, Gründe).

    ANDERS ist nur ein Hinweis, außer bei Fahrtor, Missionsdienst, Profil
    und Baum der Raumfahrt (VERGLEICH_PFLICHT): Dort liefe eine andere
    Schutzkette bzw. ein anderes Umfahren, als dieses Werkzeug und seine
    Tests annehmen. „nicht gefunden“ bleibt ein Hinweis
    (z. B. anders installiert); den Stand der geladenen Module prüft der
    Kern selbst (raumfahrt_kern.launch.py, STAND_K6B). Ab der verlangten
    Stufe des Pakets Wiederfinden kommen dessen Dateien dazu
    (WIEDERFINDEN_VERGLEICHE, Hinweise), und ab ihrer Stufe werden die in
    WIEDERFINDEN_PFLICHT Pflicht (ab pruefen Wächter, Lokalisierungsvertrag,
    Lageprüfung, Lokalisierer und Missionsregeln: sie entscheiden dann über
    Freigabe und Annahme); mit aus wie vorher.
    """
    if finder is None:
        finder = _paketpraefix_finder()
        if finder is None:
            return [], []
    rang = wiederfinden_rang(wiederfinden)
    vergleiche = list(VERGLEICHE) + [zeile[:4] for zeile in WIEDERFINDEN_VERGLEICHE
                                     if rang >= wiederfinden_rang(zeile[4])]
    pflichten = set(VERGLEICH_PFLICHT) | {name for name, ab in WIEDERFINDEN_PFLICHT.items()
                                          if rang >= wiederfinden_rang(ab)}
    if freikommen:
        # Paket Freikommen: alle Dateien Pflicht (Rückwärtsfahrt, Ablauf, Meldung)
        vergleiche += list(FREIKOMMEN_VERGLEICHE)
        pflichten |= {name for name, *_ in FREIKOMMEN_VERGLEICHE}
    if einparken:
        # Einparken: beide Dateien Pflicht (sie bestimmen den Weg)
        vergleiche += list(EINPARKEN_VERGLEICHE)
        pflichten |= {name for name, *_ in EINPARKEN_VERGLEICHE}
    if annaeherung:
        # Paket Annäherung: beide Dateien Pflicht (Kollisionsmonitor, Planer und Regler)
        vergleiche += list(ANNAEHERUNG_VERGLEICHE)
        pflichten |= {name for name, *_ in ANNAEHERUNG_VERGLEICHE}
    if annaeherung and freikommen:
        # Beide zusammen: Kontur und Grenzen der Rückfahrt (Schutzkette, Pflicht)
        vergleiche += list(ZURUECK_VERGLEICHE)
        pflichten |= {name for name, *_ in ZURUECK_VERGLEICHE}
    for verlangt, dateien in ((sensorheilung, SENSORHEILUNG_VERGLEICHE),
                              (weiterfahren, WEITERFAHREN_VERGLEICHE)):
        if verlangt:
            # KONZEPT 10.42: Pflicht (sie entscheiden, wann es weitergeht)
            vergleiche += list(dateien)
            pflichten |= {name for name, *_ in dateien}
    gleich, anders, fehlt = [], [], []
    for name, paket, muster, eigen in vergleiche:
        praefix = finder(paket)
        pfad = _installiert(praefix, muster) if praefix else None
        if pfad is None:
            fehlt.append(name)
        elif filecmp.cmp(pfad, REPO / eigen, shallow=False):
            gleich.append(name)
        else:
            anders.append(name)
    zeilen = ['Geladene Umgebung gegen diesen Stand: gleich ' + (', '.join(gleich) or '–')]
    if anders:
        zeilen.append('  ANDERS als in diesem Stand: ' + ', '.join(anders))
    if fehlt:
        zeilen.append('  nicht gefunden: ' + ', '.join(fehlt))
    pflicht = [name for name in anders if name in pflichten]
    gruende = []
    # Pakete außer den drei der Raumfahrt nur nennen, wenn eine ihrer Dateien abweicht
    weitere = sorted({paket for name, paket, *_ in vergleiche if name in pflicht}
                     - {'robot_navigation', 'mission_manager', 'robot_bringup'})
    if pflicht:
        gruende.append(
            'die geladene Umgebung passt nicht zu diesem Stand: ' + ', '.join(pflicht)
            + f' ist anders gebaut als im Arbeitsstand, aus dem dieses Werkzeug läuft ({REPO}). '
            'Zuerst neu bauen (colcon build --packages-select robot_navigation '
            'mission_manager robot_bringup' + ''.join(f' {paket}' for paket in weitere)
            + ') oder die Umgebung dieses Stands laden')
    return zeilen, gruende


def weiterfahren_gruende(stufe: str, sensorheilung: bool, bewegung_scharf: bool) -> list[str]:
    """Was --weiterfahren verlangt (wie Startskript und Startdatei): fehlende Bedingungen."""
    return (([] if sensorheilung else [WEITERFAHREN_GRUND_SENSORHEILUNG])
            + ([] if stufe in WEITERFAHREN_STUFEN else [WEITERFAHREN_GRUND_STUFE])
            + ([] if bewegung_scharf else [WEITERFAHREN_GRUND_SCHARF]))


def bewerte_vor_start(befund: dict, antrieb: bool) -> tuple[bool, list[str]]:
    """Befund vor dem Start -> (frei, Zeilen).

    ``befund``: pakete_fehlen (Liste), pakete_fehler (Text oder None),
    pakete_anzahl, geraete (Liste aus geraete_befund), prozesse (Liste aus
    fremde_starts), auftrag (erste Überschrift oder None; nur mit Antrieb),
    heute (Datum für die Freigabe im Auftrag; fehlt oder None: lokales
    Datum), sighup und vordergrund (Grund oder None), terminal_geprueft (mit
    --start-pid und Antrieb), sigint (Grund oder None) und signal_geprueft
    (mit --start-pid, auch ohne Antrieb), graph ({'endpunkte': {Thema:
    (Sender, Empfänger)}, 'knoten': [...], 'knoten_angaben' und
    'aktionskunden' wie graph_angaben} oder None), graph_fehler,
    vergleiche (Zeilen) und vergleich_gruende, wiederfinden (verlangte Stufe;
    fehlt oder aus: keine Zeile dazu, wie vor dem Paket).
    """
    zeilen = [f'Vorprüfung Raumfahrt {"MIT" if antrieb else "OHNE"} Antrieb']
    stufe = befund.get('wiederfinden') or 'aus'
    if stufe != 'aus':
        zeilen.append(f'Wiederfinden: verlangt Stufe {stufe} ({WIEDERFINDEN_WIRKUNG[stufe]}; '
                      'den Stand der Knoten prüft der Start)')
    gruende: list[str] = []
    # Zusatz bewegung_scharf (nur mit der Option; sonst wie vorher)
    if befund.get('bewegung_scharf') is True:
        zeilen.append(f'Wiederfinden: verlangt Zusatz bewegung_scharf ({BEWEGUNG_SCHARF_WIRKUNG}; '
                      'den Stand der Knoten prüft der Start)')
        if stufe not in BEWEGUNG_SCHARF_STUFEN:
            gruende.append(BEWEGUNG_SCHARF_GRUND)
    # Zusatz heck_bestaetigt (nur mit der Option; sonst wie vorher)
    if befund.get('heck_bestaetigt') is True:
        zeilen.append(f'Wiederfinden: verlangt Zusatz heck_bestaetigt ({HECK_WIRKUNG}; den Stand '
                      'der Knoten prüft der Start)')
        if stufe not in HECK_STUFEN:
            gruende.append(HECK_GRUND)
    # Stufe selbst: nur mit heck_bestaetigt; mit Antrieb der Hinweis zur Bewegung
    # gleich nach dem Start
    if stufe == 'selbst':
        if befund.get('heck_bestaetigt') is not True:
            gruende.append(SELBST_GRUND)
        if antrieb:
            zeilen.append(f'HINWEIS: {SELBST_HINWEIS}')
    # Wie raumfahrt.launch.py und start_raumfahrt.sh (Entscheidung des Integrators 3.8)
    if antrieb and stufe in WIEDERFINDEN_NUR_OHNE_ANTRIEB:
        gruende.append(WIEDERFINDEN_OHNE_ANTRIEB_GRUND)
    # Paket Freikommen (nur mit der Option; sonst wie vorher)
    if befund.get('freikommen') is True:
        wirkung = (f'{ZURUECK_WIRKUNG}. {FREIKOMMEN_HINWEIS}' if befund.get('annaeherung') is True
                   else FREIKOMMEN_WIRKUNG)
        zeilen.append(f'Freikommen: verlangt ({wirkung}; den Stand der Knoten prüft '
                      'der Start)')
        if stufe not in FREIKOMMEN_STUFEN:
            gruende.append(FREIKOMMEN_GRUND)
        if antrieb and not rueckwaerts_probe_belegt(befund.get('rueckwaerts_probe')):
            gruende.append(FREIKOMMEN_PROBE_GRUND)
    # Einparken (nur mit der Option; sonst wie vorher)
    if befund.get('einparken') is True:
        zeilen.append(f'Einparken: verlangt ({EINPARKEN_HINWEIS}; den Stand der Knoten prüft der '
                      'Start)')
    # Paket Annäherung (nur mit der Option; sonst wie vorher)
    if befund.get('annaeherung') is True:
        zeilen.append(f'Annäherung: verlangt ({ANNAEHERUNG_HINWEIS}; den Stand der Knoten prüft '
                      'der Start)')
        if befund.get('einparken') is not True:
            gruende.append(ANNAEHERUNG_GRUND)
    # KONZEPT 10.42 (nur mit den Optionen; sonst wie vorher)
    if befund.get('sensorheilung') is True:
        zeilen.append(f'Selbstheilung der Sensoren: verlangt ({SENSORHEILUNG_HINWEIS}; den Stand '
                      'der Knoten prüft der Start)')
    if befund.get('weiterfahren') is True:
        zeilen.append(f'Von selbst weiterfahren: verlangt ({WEITERFAHREN_HINWEIS}; den Stand der '
                      'Knoten prüft der Start)')
        gruende.extend(weiterfahren_gruende(stufe, befund.get('sensorheilung') is True,
                                            befund.get('bewegung_scharf') is True))

    fehlen = list(befund.get('pakete_fehlen') or [])
    if befund.get('pakete_fehler'):
        zeilen.append(f'Pakete: nicht prüfbar ({befund["pakete_fehler"]})')
        gruende.append(f'Pakete nicht prüfbar ({befund["pakete_fehler"]})')
    elif fehlen:
        zeilen.append('Pakete: es fehlen ' + ', '.join(fehlen))
        gruende.append('Paket fehlt: ' + ', '.join(fehlen))
    else:
        zeilen.append(f'Pakete: alle {befund.get("pakete_anzahl", len(PAKETE))} vorhanden')

    geraete = befund.get('geraete')
    if not geraete:
        zeilen.append('Geräte: nicht geprüft')
        gruende.append('Geräte nicht geprüft')
    for g in geraete or []:
        if g.get('echt') is None:
            zeilen.append(f'{g["name"]}: {g["pfad"]} fehlt')
            gruende.append(f'{g["name"]} {g["pfad"]} fehlt')
        elif g.get('nutzer'):
            zeilen.append(f'{g["name"]}: {g["echt"]} belegt von ' + ', '.join(g['nutzer']))
            gruende.append(f'{g["name"]} {g["pfad"]} ist schon geöffnet (' + ', '.join(g['nutzer'])
                           + ')')
        else:
            zeilen.append(f'{g["name"]}: {g["echt"]} vorhanden, von keinem eigenen Prozess '
                          'geöffnet')

    prozesse = list(befund.get('prozesse') or [])
    if prozesse:
        zeilen.append('Es läuft schon: ' + '; '.join(prozesse))
        gruende.append('es läuft schon ein anderer Start (' + '; '.join(prozesse) + ')')
    else:
        zeilen.append('Prozesse: kein anderer Start von Amadeus')

    # Mit und ohne Antrieb: Nur ein Start, der SIGINT nicht ignoriert, endet
    # mit dem einen SIGINT (Kopf von start_raumfahrt.sh).
    if befund.get('signal_geprueft'):
        if befund.get('sigint'):
            zeilen.append(f'Stoppsignal: {befund["sigint"]}')
            gruende.append(befund['sigint'])
        else:
            zeilen.append('Stoppsignal: der Start ignoriert SIGINT nicht (das eine SIGINT '
                          'beendet ihn)')
    else:
        zeilen.append('Stoppsignal: nicht geprüft (ohne --start-pid)')

    if antrieb:
        titel = befund.get('auftrag')
        zeilen.append('Auftrag (docs/handkartierung/AUFTRAG.md): '
                      + (kurz(titel) if titel else 'nicht lesbar'))
        gruende.extend(auftrag_gruende(titel, befund.get('heute')))
        if not befund.get('terminal_geprueft'):
            zeilen.append('Terminal: nicht geprüft (ohne --start-pid)')
            gruende.append('Terminal des Starts nicht geprüft (--start-pid fehlt)')
        else:
            for schluessel in ('vordergrund', 'sighup'):
                if befund.get(schluessel):
                    zeilen.append(f'Terminal: {befund[schluessel]}')
                    gruende.append(befund[schluessel])
            if not befund.get('vordergrund') and not befund.get('sighup'):
                zeilen.append('Terminal: im Hintergrund, kein SIGHUP-Risiko (nohup oder ohne '
                              'Terminal)')

    graph = befund.get('graph')
    if graph is None:
        fehler = befund.get('graph_fehler') or 'keine Antwort'
        zeilen.append(f'Netz: nicht prüfbar ({fehler})')
        gruende.append(f'Netz nicht prüfbar ({fehler})')
    else:
        besetzt = []
        for thema, (sender, empfaenger) in sorted((graph.get('endpunkte') or {}).items()):
            sender = sorted(set(sender))
            empfaenger = sorted({e for e in empfaenger if not ist_beobachter(e)})
            if thema.startswith(FAHRBEFEHL_PRAEFIX):
                beteiligt = sorted(set(sender) | set(empfaenger))
                if beteiligt:
                    besetzt.append(thema)
                    zeilen.append(f'{thema}: Sender {liste(sender)}; '
                                  f'Empfänger {liste(empfaenger)}')
                    gruende.append(f'auf {thema} ist schon jemand: ' + ', '.join(beteiligt))
            elif sender:
                besetzt.append(thema)
                zeilen.append(f'{thema}: Sender {liste(sender)}')
                gruende.append(f'{thema} sendet schon: ' + ', '.join(sender))
        # Ein wartendes „ros2 action send_goal“ schickte sein Ziel, sobald Nav2 läuft.
        kunden = graph.get('aktionskunden')
        for aktion in AKTIONS_KUNDEN:
            paar = kunden.get(aktion) if isinstance(kunden, dict) else None
            if not (isinstance(paar, (tuple, list)) and len(paar) == 2):
                besetzt.append(aktion)
                gruende.append(f'Kunden der Aktion {aktion} nicht prüfbar')
                continue
            namen = sorted(set(paar[0]) | set(paar[1]))
            if namen:
                besetzt.append(aktion)
                zeilen.append(f'{aktion}: Kunden {", ".join(namen)}')
                gruende.append(f'die Aktion {aktion} hat schon Kunden: ' + ', '.join(namen)
                               + ' (ein Ziel ginge an Nav2, sobald es läuft)')
        # Paket Freikommen: Kunden von /freikommen (in jeder Stellung keine
        # vor dem Start; fehlt die Angabe, war es ein Befund vor dem Paket)
        paar = kunden.get(FREIKOMMEN_AKTION) if isinstance(kunden, dict) else None
        if isinstance(paar, (tuple, list)) and len(paar) == 2:
            namen = sorted(set(paar[0]) | set(paar[1]))
            if namen:
                besetzt.append(FREIKOMMEN_AKTION)
                zeilen.append(f'{FREIKOMMEN_AKTION}: Kunden {", ".join(namen)}')
                gruende.append(f'die Aktion {FREIKOMMEN_AKTION} hat schon Kunden: '
                               + ', '.join(namen))
        if not besetzt:
            zeilen.append('Netz: niemand sendet /map, /cmd_vel*, Raumaufträge, NOT-AUS, '
                          f'Wiederfinden, {ZIELTHEMA} oder {STARTLAGE}; niemand empfängt '
                          '/cmd_vel*; keine Kunden von ' + ', '.join(AKTIONS_KUNDEN))
        knoten = list(graph.get('knoten') or [])
        konflikt = sorted({k for k in knoten if k in KONFLIKT_KNOTEN})
        if konflikt:
            gruende.append('Knoten laufen schon im Netz: ' + ', '.join(konflikt))
        rosapi = sorted({k for k in knoten if k.startswith('rosapi')})
        if rosapi:
            gruende.append('rosapi läuft im Netz (über die App erreichbar): ' + ', '.join(rosapi))
        # Ein ros2-Kommando, das sendet, steht bei den anderen (wie rviz).
        andere = sorted({k for k in knoten if k not in KONFLIKT_KNOTEN
                         and not k.startswith('rosapi')
                         and not liest_nur(k, graph.get('knoten_angaben'))})
        zeilen.append('Knoten der Raumfahrt im Netz: ' + (', '.join(konflikt) or 'keine')
                      + '; andere: ' + (', '.join(andere) or 'keine'))

    zeilen.extend(befund.get('vergleiche') or [])
    gruende.extend(befund.get('vergleich_gruende') or [])
    if befund.get('nebenprogramme') is not None:
        zeilen.append(nebenprogramme_zeile(befund['nebenprogramme']))
    zeilen.append('VOR DEM START: frei' if not gruende else
                  'VOR DEM START: NICHT FREI – ' + '; '.join(gruende))
    return not gruende, zeilen


def vor_start(antrieb: bool, *, proc: Path = Path('/proc'), pid: Optional[int] = None,
              geraete=GERAETE, finder=None, graph: Optional[Callable[[float], dict]] = None,
              auftrag: Path = AUFTRAG, start_pid: Optional[int] = None,
              sekunden: float = 4.0, heute: Optional[date] = None,
              wiederfinden: str = 'aus', bewegung_scharf: bool = False,
              heck: bool = False, freikommen: bool = False,
              einparken: bool = False, annaeherung: bool = False,
              sensorheilung: bool = False, weiterfahren: bool = False) -> tuple[int, list[str]]:
    """Alles sammeln und bewerten -> (Rückgabe, Zeilen). Prüfbar mit gespielten Quellen.

    ``heute``: Datum für die Freigabe im Auftrag; None = lokales Datum dieses Rechners.
    ``wiederfinden``: verlangte Stufe des Pakets Wiederfinden (Vorgabe aus).
    ``bewegung_scharf``: Zusatz bewegung_scharf verlangt (Vorgabe nein).
    ``heck``: Zusatz heck_bestaetigt verlangt (Vorgabe nein).
    """
    befund: dict = {'pakete_anzahl': len(PAKETE), 'heute': heute, 'wiederfinden': wiederfinden}
    if bewegung_scharf:
        befund['bewegung_scharf'] = True
    if heck:
        befund['heck_bestaetigt'] = True
    if freikommen:
        befund['freikommen'] = True
        befund['rueckwaerts_probe'] = getattr(freikommen_spur, 'RUECKWAERTS_PROBE', None)
    befund['pakete_fehlen'], befund['pakete_fehler'] = fehlende_pakete(PAKETE, finder)
    befund['geraete'] = geraete_befund(geraete, proc)
    befund['prozesse'] = fremde_starts(proc, pid)
    befund['nebenprogramme'] = nebenprogramme(proc, pid)
    if start_pid is not None:
        # Auch ohne Antrieb: ein Start, der SIGINT ignoriert, endet nicht.
        befund['signal_geprueft'] = True
        befund['sigint'] = sigint_gefahr(proc, start_pid)
    if antrieb:
        befund['auftrag'] = auftrag_titel(auftrag)
        if start_pid is not None:
            befund['terminal_geprueft'] = True
            befund['vordergrund'] = vordergrund_gefahr(proc, start_pid)
            befund['sighup'] = sighup_gefahr(proc, start_pid)
    if einparken:
        befund['einparken'] = True
    if annaeherung:
        befund['annaeherung'] = True
    if sensorheilung:
        befund['sensorheilung'] = True
    if weiterfahren:
        befund['weiterfahren'] = True
    befund['vergleiche'], befund['vergleich_gruende'] = installierte_vergleiche(
        finder, wiederfinden, freikommen, einparken, annaeherung, sensorheilung, weiterfahren)
    try:
        befund['graph'] = (graph or graph_kennenlernen)(sekunden)
    except Exception as fehler:  # noqa: BLE001 - jeder Fehler heißt: Netz nicht prüfbar
        befund['graph'] = None
        befund['graph_fehler'] = kurz(f'{type(fehler).__name__}: {fehler}', 120)
    frei, zeilen = bewerte_vor_start(befund, antrieb)
    return (FREI if frei else NICHT_FREI), zeilen


def neueste_fassung(wurzel: Path) -> Optional[str]:
    """NAME/VERSION der neuesten Fassung (Reihenfolge wie karte_ansehen_pruefen --liste)."""
    alle = pruefen.fassungen(wurzel)
    return f'{alle[-1].name}/{alle[-1].version}' if alle else None


# ---------------------------------------------------------------------------
#  Zustand: Ausgabe des laufenden Starts (ohne ROS, nur lesen)
# ---------------------------------------------------------------------------

def ist_raumfahrt_start(argv: Sequence[str]) -> bool:
    """ros2 launch mit raumfahrt.launch.py, als Pfad oder in Paketform.

    So sieht start_raumfahrt.sh nach exec aus: python3 …/ros2 launch
    <Stand>/src/robot_bringup/launch/raumfahrt.launch.py karte:=… antrieb:=….
    Erkannt nur am Programm (ros2 als erstes oder zweites Wort, dann
    „launch“) und an den ersten beiden Angaben danach (ohne Optionen und
    Startargumente „name:=wert“), nie an losen Wörtern.
    """
    argv = list(argv)
    for i in range(min(2, len(argv))):
        if os.path.basename(argv[i]) == 'ros2' and argv[i + 1:i + 2] == ['launch']:
            angaben = [t for t in argv[i + 2:] if not t.startswith('-') and ':=' not in t]
            return any(os.path.basename(t) == RAUMFAHRT_STARTDATEI for t in angaben[:2])
    return False


def raumfahrt_starts(proc: Path = Path('/proc')) -> tuple[list[str], Optional[str]]:
    """PIDs laufender Starts der Raumfahrt (ist_raumfahrt_start) -> (PIDs, Fehler)."""
    try:
        eintraege = sorted((e.name for e in proc.iterdir() if e.name.isdigit()), key=int)
    except OSError:
        return [], f'{proc} nicht lesbar'
    return [pid for pid in eintraege if ist_raumfahrt_start(pruefen._argumente(pid, proc))], None


def _verhaeltnis(wert: str, grenze: str) -> str:
    """„1.128“, „1.150“ -> „1,13 < 1,15“; drei Stellen, wenn zwei gleich aussähen."""
    links, rechts = float(wert), float(grenze)
    for stellen in (2, 3):
        text = f'{zahl(links, stellen)} < {zahl(rechts, stellen)}'
        if zahl(links, stellen) != zahl(rechts, stellen):
            break
    return text


def vollscan_ereignis(zeile: str) -> Optional[tuple[str, Optional[str], Optional[str]]]:
    """Eine Zeile der Ausgabe des Starts -> Ereignis des Wiederfindens oder None.

    ('abgelehnt', Art, Beleg), ('treffer', None, None) für einen ersten
    gültigen Treffer, ('angenommen', None, None), ('neu', None, None) für
    einen neuen Auftrag (VOLLSCAN_NEU); Art und Beleg ohne Koordinaten (Kopf
    VOLLSCAN_ABGELEHNT). Für jede Zeile, die nicht dazu gehört, None.
    """
    if VOLLSCAN_ANGENOMMEN in zeile:
        return ('angenommen', None, None)
    if VOLLSCAN_NEU in zeile:
        return ('neu', None, None)
    if VOLLSCAN_ERSTER in zeile:
        return ('treffer', None, None)
    if VOLLSCAN_ABGELEHNT in zeile:
        teile = zeile.split(VOLLSCAN_ABGELEHNT, 1)[1].split('; ')
        ansichten = [t.group(1) for t in map(VOLLSCAN_ANSICHTEN.match, teile) if t]
        # Es zählt der einzelne Scan; jede Grenze nur einmal (die weiteren Belege der
        # Stufe selbst nennen dieselben noch einmal)
        gruende = list(dict.fromkeys(VOLLSCAN_GRUND.findall(
            '; '.join(t for t in teile if not VOLLSCAN_ANSICHTEN.match(t)))))
        if not gruende:
            return ('abgelehnt', 'Vollscan-Treffer abgelehnt', 'Grund nicht lesbar')
        art = ('Stelle nicht eindeutig' if {name for name, _, _ in gruende} == {'Bestenabstand'}
               else 'Laserbild passt nicht genug zur Karte')
        return ('abgelehnt', art,
                ', '.join(f'{name} {_verhaeltnis(wert, grenze)}' for name, wert, grenze in gruende)
                + (f'; auch {ansichten[0]} Ansichten gemeinsam reichen nicht' if ansichten else ''))
    if VOLLSCAN_WIDERSPRUCH in zeile:
        return ('abgelehnt', ART_WIDERSPRUCH,
                'zwei Treffer nacheinander an verschiedenen Stellen')
    if VOLLSCAN_FEHLGESCHLAGEN in zeile:
        fehler = zeile.split(VOLLSCAN_FEHLGESCHLAGEN, 1)[1]
        zu_wenig = VOLLSCAN_ZU_WENIG.search(fehler)
        if zu_wenig:
            beleg = (f'zu wenige Laserpunkte ({zu_wenig.group(1)} statt mindestens '
                     f'{zu_wenig.group(2)})')
        elif any(teil in fehler for teil in VOLLSCAN_TF):
            beleg = BELEG_TF
        elif VOLLSCAN_KARTE in fehler:
            beleg = BELEG_KARTE
        else:
            beleg = 'Fehler im Abgleich'
        return ('abgelehnt', ART_FEHLGESCHLAGEN, beleg)
    return None


def anfahr_ereignis(zeile: str) -> Optional[dict]:
    """Eine Zeile der Ausgabe des Starts -> Meldung des Antriebs zum Anfahrverhalten oder None.

    {'art': 'bestaetigt', 'beschleunigen_ms', 'bremsen_ms'} für
    ANFAHREN_BESTAETIGT, {'art': 'nicht_bestaetigt', 'motor', 'register'}
    für ANFAHREN_NICHT_BESTAETIGT, {'art': 'unlesbar'} für eine Zeile mit
    ANFAHREN_MARKE in anderer Form (fail closed). Sonst None.
    """
    treffer = ANFAHREN_BESTAETIGT.search(zeile)
    if treffer:
        return {'art': 'bestaetigt', 'beschleunigen_ms': int(treffer.group(1)),
                'bremsen_ms': int(treffer.group(2))}
    treffer = ANFAHREN_NICHT_BESTAETIGT.search(zeile)
    if treffer:
        return {'art': 'nicht_bestaetigt', 'motor': treffer.group(1),
                'register': treffer.group(2)}
    if ANFAHREN_MARKE in zeile:
        return {'art': 'unlesbar'}
    return None


def _anfahren_leer() -> dict:
    return {'letztes': None, 'nicht_bestaetigt': 0}


def _wiederfinden_leer() -> dict:
    return {'ablehnungen': 0, 'versuche': 0, 'letztes': None, 'art': None, 'beleg': None}


def _waechter_leer() -> dict:
    return {name: 0 for name, _text in WAECHTER_ZAEHLER}


def waechter_ereignis(zeile: str) -> Optional[str]:
    """Eine Zeile der Ausgabe des Starts -> Name des Zählers aus WAECHTER_ZAEHLER oder None."""
    for name, text in WAECHTER_ZAEHLER:
        if text in zeile:
            return name
    return None


def start_ausgabe(proc: Path, pid: str) -> dict:
    """Ausgabe eines Starts (Kanal 1) seit dem Start durchsuchen: Glätter, Wiederfinden, Antrieb.

    -> {'pid', 'datei' (Ziel von Kanal 1), 'uebernommen' (gefundene Texte aus
    GLAETTER_UEBERNOMMEN), 'abgelehnt' (gefundene Meldungen aus
    GLAETTER_ABGELEHNT), 'wiederfinden' ({'ablehnungen': Ablehnungen des
    Vollscan-Abgleichs seit dem Start bzw. seit dem letzten angenommenen
    Treffer oder neuen Auftrag (VOLLSCAN_NEU), 'versuche': Versuche seitdem
    (jede Zeile eines Versuchs), 'letztes': 'abgelehnt', 'treffer',
    'angenommen' oder None, 'art' und 'beleg' der letzten Ablehnung;
    vollscan_ereignis}),
    'costmap_wartet' (COSTMAP_WARTET gesehen), 'anfahren' ({'letztes': die
    letzte Meldung des Antriebs zum Anfahrverhalten seit dem Start
    (anfahr_ereignis) oder None, 'nicht_bestaetigt': wie oft seitdem
    ANFAHREN_NICHT_BESTAETIGT}), 'waechter' ({Zähler aus WAECHTER_ZAEHLER:
    Zeilen des Wächters seit dem Start; waechter_ereignis}), 'fehler' (Text
    oder None)}.
    Liest nur, und nur eine gewöhnliche Datei: aus einem Terminal oder einer
    Pipe zu lesen nähme dem Start Ausgabe weg. Gelesen wird ab der letzten
    Zeile START_ZEILE dieses Starts (ohne --log steht davor die Ausgabe des
    Skripts), sonst die ganze Datei.
    """
    befund = {'pid': pid, 'datei': None, 'uebernommen': [], 'abgelehnt': [],
              'wiederfinden': _wiederfinden_leer(), 'costmap_wartet': False,
              'anfahren': _anfahren_leer(), 'waechter': _waechter_leer(), 'fehler': None}
    kanal = proc / pid / 'fd' / '1'
    try:
        befund['datei'] = os.readlink(kanal)
        art = os.stat(kanal).st_mode
    except OSError as fehler:
        befund['fehler'] = (f'Ausgabe des Starts (PID {pid}) nicht lesbar '
                            f'({type(fehler).__name__})')
        return befund
    if not S_ISREG(art):
        befund['fehler'] = (f'die Ausgabe des Starts (PID {pid}) geht nicht in eine Datei '
                            f'({kurz(befund["datei"], 60)}; mit --log DATEI starten)')
        return befund
    marke = START_ZEILE.format(pid=pid).encode()
    vorfilter = (b'values set of', b'Invalid ', b'Vollscan', COSTMAP_WARTET.encode(),
                 b'Anfahr', b'Wiederfinden: ', b'Lokale Kostenkarte')
    uebernommen: dict = {}
    abgelehnt: dict = {}
    wiederfinden = _wiederfinden_leer()
    costmap = False
    anfahren = _anfahren_leer()
    waechter = _waechter_leer()
    try:
        nummer = os.open(kanal, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
        with os.fdopen(nummer, 'rb') as datei:
            if not S_ISREG(os.fstat(datei.fileno()).st_mode):
                raise OSError('keine gewöhnliche Datei')
            for roh in datei:
                if roh.strip() == marke:        # ab hier die Ausgabe dieses Starts
                    uebernommen.clear()
                    abgelehnt.clear()
                    wiederfinden = _wiederfinden_leer()
                    costmap = False
                    anfahren = _anfahren_leer()
                    waechter = _waechter_leer()
                    continue
                if not any(teil in roh for teil in vorfilter):
                    continue
                zeile = roh.decode('utf-8', 'replace')
                for text in GLAETTER_UEBERNOMMEN:
                    if text in zeile:
                        uebernommen.setdefault(text, None)
                for muster in GLAETTER_ABGELEHNT:
                    treffer = muster.search(zeile)
                    if treffer:
                        abgelehnt.setdefault(treffer.group(0), None)
                ereignis = vollscan_ereignis(zeile)
                if ereignis is not None:
                    was, art, beleg = ereignis
                    if was in ('angenommen', 'neu'):
                        wiederfinden = _wiederfinden_leer()
                    else:                             # ein Versuch: abgelehnt oder Treffer
                        wiederfinden['versuche'] += 1
                    if was == 'abgelehnt':
                        wiederfinden.update(ablehnungen=wiederfinden['ablehnungen'] + 1,
                                            art=art, beleg=beleg)
                    wiederfinden['letztes'] = None if was == 'neu' else was
                if COSTMAP_WARTET in zeile:
                    costmap = True
                meldung = anfahr_ereignis(zeile)
                if meldung is not None:            # die letzte gilt
                    anfahren['letztes'] = meldung
                    if meldung['art'] == 'nicht_bestaetigt':
                        anfahren['nicht_bestaetigt'] += 1
                zaehler = waechter_ereignis(zeile)
                if zaehler is not None:
                    waechter[zaehler] += 1
    except OSError as fehler:
        befund['fehler'] = (f'Ausgabe des Starts (PID {pid}, {kurz(befund["datei"], 60)}) nicht '
                            f'lesbar ({type(fehler).__name__})')
        return befund
    befund['uebernommen'] = list(uebernommen)
    befund['abgelehnt'] = list(abgelehnt)
    befund['wiederfinden'] = wiederfinden
    befund['costmap_wartet'] = costmap
    befund['anfahren'] = anfahren
    befund['waechter'] = waechter
    return befund


def glaetter_protokoll(proc: Path = Path('/proc')) -> dict:
    """Ausgabe der laufenden Raumfahrt durchsuchen (start_ausgabe: Glätter, Wiederfinden, Antrieb).

    -> {'starts': [start_ausgabe je laufendem Start], 'fehler': Text oder
    None}; 'fehler', wenn /proc nicht lesbar ist oder kein Start läuft. Nur
    lesen (GLAETTER_UEBERNOMMEN: Nav2 Humble übernimmt einen abgelehnten Wert
    mit falschem Vorzeichen trotzdem, get_parameters zeigt ihn nicht).
    """
    pids, fehler = raumfahrt_starts(proc)
    if fehler is None and not pids:
        fehler = (f'kein laufender Start der Raumfahrt gefunden (ros2 launch … '
                  f'{RAUMFAHRT_STARTDATEI})')
    return {'starts': [start_ausgabe(proc, pid) for pid in pids], 'fehler': fehler}


# ---------------------------------------------------------------------------
#  Zustand: rein rechnende Teile (ohne ROS, getestet)
# ---------------------------------------------------------------------------

def im_haltebereich(x: float, y: float, polygon: Sequence[tuple[float, float]]) -> bool:
    """Punkt im Polygon genau wie nav2_collision_monitor (Humble, Polygon::isPointInside)."""
    innen = False
    i = len(polygon) - 1
    for j in range(len(polygon)):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if (y <= yi) == (y > yj):
            schnitt = xi + (y - yi) * (xj - xi) / (yj - yi)
            if schnitt > x:
                innen = not innen
        i = j
    return innen


def drehen(q: Sequence[float], v: Sequence[float]) -> tuple[float, float, float]:
    """Dreht den Vektor v mit dem Quaternion q in der Reihenfolge x, y, z, w wie tf2."""
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx))


def quaternion_aus_rpy(roll: float, pitch: float, yaw: float) -> tuple[float, float, float, float]:
    """(x, y, z, w) wie tf2 setRPY (static_transform_publisher --roll --pitch --yaw)."""
    cr, sr = math.cos(roll / 2.0), math.sin(roll / 2.0)
    cp, sp = math.cos(pitch / 2.0), math.sin(pitch / 2.0)
    cy, sy = math.cos(yaw / 2.0), math.sin(yaw / 2.0)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


def montage_abweichung(laser_tf, soll: dict = LASER_MONTAGE) -> tuple[float, float]:
    """(Abstand [m], Drehwinkel [Grad]) der Pose ``laser_tf`` von der gemessenen Montage.

    Unlesbare Werte ergeben unendlich bzw. 180 Grad (fail closed).
    """
    try:
        (x, y, z), q = laser_tf
        abstand = math.dist((float(x), float(y), float(z)), (soll['x'], soll['y'], soll['z']))
        q = [float(v) for v in q]
        laenge = math.sqrt(sum(v * v for v in q))
    except (TypeError, ValueError):
        return math.inf, 180.0
    if not math.isfinite(abstand):
        abstand = math.inf
    if len(q) != 4 or not (math.isfinite(laenge) and laenge > 1e-9):
        return abstand, 180.0
    s = quaternion_aus_rpy(soll['roll'], soll['pitch'], soll['yaw'])
    gleich = abs(sum(a / laenge * b for a, b in zip(q, s)))
    return abstand, math.degrees(2.0 * math.acos(min(1.0, gleich)))


def laserpunkte(scan: dict, laser_tf):
    """Gültige Strahlen wie die Scan-Quelle des Kollisionsmonitors (Humble).

    Nur range_min <= r <= range_max (NaN und unendlich fallen weg), Punkt
    (r cos a, r sin a, 0) im Laserrahmen, mit der Montagepose
    ``laser_tf = ((tx, ty, tz), (qx, qy, qz, qw))`` nach base_link. Liefert je
    Strahl (x, y, Richtung): Richtung des Strahls vom Laser aus in der
    Ausrichtung von base_link, 0..360°.
    """
    (tx, ty, _tz), q = laser_tf
    winkel0 = float(scan['angle_min'])
    schritt = float(scan['angle_increment'])
    r_min, r_max = float(scan['range_min']), float(scan['range_max'])
    for i, r in enumerate(scan['ranges']):
        r = float(r)
        if not (math.isfinite(r) and r_min <= r <= r_max):
            continue
        winkel = winkel0 + i * schritt
        ux, uy, _ = drehen(q, (math.cos(winkel), math.sin(winkel), 0.0))
        yield tx + r * ux, ty + r * uy, math.degrees(math.atan2(uy, ux)) % 360.0


def punkte_im_haltebereich(scan: dict, laser_tf, polygon=HALTEBEREICH) -> int:
    """Laserpunkte, die der Kollisionsmonitor im Haltebereich zählen würde."""
    return sum(1 for x, y, _ in laserpunkte(scan, laser_tf) if im_haltebereich(x, y, polygon))


def im_mastsektor(richtung: float, sektor: Sequence[float] = MAST_SEKTOR_GRAD) -> bool:
    return float(sektor[0]) <= richtung % 360.0 <= float(sektor[1])


def drehring_m(polygon: Sequence[tuple[float, float]] = HALTEBEREICH) -> float:
    """Halbmesser, bis zu dem der Haltebereich beim Drehen auf der Stelle reicht."""
    return max([DREHRING_M] + [math.hypot(x, y) for x, y in polygon])


def laser_naehe(scan: dict, laser_tf, kontur: Sequence[tuple[float, float]],
                ring_m: float = DREHRING_M) -> tuple[int, int]:
    """(Punkte in der eigenen Kontur, Punkte im Drehbereich).

    Drehbereich: höchstens ``ring_m`` um base_link, außerhalb der eigenen
    Kontur und außerhalb des Mastsektors. Punkte der eigenen Kontur drehen mit
    Amadeus mit; die zählt die erste Zahl. Gerechnet von
    robot_navigation.turn_area.near_points (dieselbe Rechnung wie Fahrtor und
    Umsehen-Knoten, mit der vollen Montagepose ``laser_tf``). Ohne Kontur
    zählt alles im Ring (fail closed).
    """
    return turn_area.near_points(
        scan['ranges'], scan['angle_min'], scan['angle_increment'],
        scan['range_min'], scan['range_max'], laser_tf,
        polygon=list(kontur or []), ring_m=ring_m,
        mast_sector_deg=MAST_SEKTOR_GRAD)


def freiraum_m(karte: Optional[dict], x: float, y: float) -> Optional[float]:
    """Freier Raum um (x, y) auf /map in Metern; None außerhalb der Karte.

    Wie die App (RobotMapModels.swift, clearance): Abstand vom Punkt zum Rand
    der nächsten Zelle, die nicht frei ist (belegt ab 65 oder unbekannt), oder
    zum Kartenrand (dahinter gilt alles als unbekannt).
    ``karte``: breite, hoehe, raster, ursprung (x, y, gier), daten.
    """
    import numpy as np

    if karte is None or not (math.isfinite(x) and math.isfinite(y)):
        return None
    breite, hoehe = int(karte['breite']), int(karte['hoehe'])
    raster = float(karte['raster'])
    ox, oy, gier = (float(w) for w in karte['ursprung'])
    if breite <= 0 or hoehe <= 0 or not math.isfinite(raster) or raster <= 0:
        return None
    daten = np.asarray(karte['daten'], dtype=np.int16)
    if daten.size != breite * hoehe:
        return None
    dx, dy = x - ox, y - oy
    lx = math.cos(gier) * dx + math.sin(gier) * dy
    ly = -math.sin(gier) * dx + math.cos(gier) * dy
    rand = max(raster * 1e-6, 1e-9)
    if lx < -rand or ly < -rand or lx > breite * raster + rand or ly > hoehe * raster + rand:
        return None
    gitter = daten.reshape(hoehe, breite)
    zeilen, spalten = np.nonzero((gitter >= BELEGT_AB) | (gitter < 0))
    bis_rand = max(0.0, min(lx, ly, breite * raster - lx, hoehe * raster - ly))
    if zeilen.size == 0:
        return bis_rand
    x0 = spalten * raster
    y0 = zeilen * raster
    ddx = np.maximum(np.maximum(x0 - lx, 0.0), lx - (x0 + raster))
    ddy = np.maximum(np.maximum(y0 - ly, 0.0), ly - (y0 + raster))
    return float(min(bis_rand, math.sqrt(float((ddx * ddx + ddy * ddy).min()))))


def freiraum_genug(frei: Optional[float]) -> bool:
    """Mindestens FREIRAUM_M frei (ein Hauch Rundung zählt als genug)."""
    return frei is not None and frei >= FREIRAUM_M - 1e-9


def startplatz_genug(frei: Optional[float]) -> bool:
    """Startplatz: mindestens STARTPLATZ_FREIRAUM_M frei (KONZEPT 10.21)."""
    return frei is not None and frei >= STARTPLATZ_FREIRAUM_M - 1e-9


def raeume_pruefen(raumstatus: Optional[str], karte: Optional[dict]
                   ) -> tuple[list[str], list[str], list[str]]:
    """Je Raum: Fahrziel? im eigenen Raum? Freiraum (ohne Koordinaten).

    -> (Zeilen, Gründe, Namen der Räume, die eine Raumfahrt erreichen kann).
    Ein Raum ohne Fahrziel oder mit zu wenig Freiraum (unter 0,50 m) ist nur
    ein Hinweis; NICHT BEREIT erst, wenn kein Raum ein brauchbares Fahrziel
    hat. Vor dem Senden prüft raumauftrag.py das gewählte Fahrziel genauso.
    """
    try:
        import wiederfinden_messen as wf      # Raumliste und Polygon wie K-6a
    except ImportError as fehler:
        return ([f'Räume: nicht prüfbar ({kurz(fehler, 80)})'],
                ['Räume nicht prüfbar'], [])
    try:
        status = json.loads(raumstatus) if raumstatus else None
    except (TypeError, ValueError, RecursionError):
        status = None
    if not isinstance(status, dict):
        return ['Räume: Raumspeicher meldet nichts Lesbares'], ['Räume unbekannt'], []
    raeume = wf.raeume_aus_status(status)
    if not raeume:
        return ['Räume: keine'], ['keine Räume im Raumspeicher'], []
    zeilen = [f'Räume: {len(raeume)}' + ('' if karte is not None else ' (keine Karte /map)')]
    gruende = [] if karte is not None else ['keine Karte /map empfangen']
    fahrbereit = []
    for raum in raeume:
        name = raum['name']
        ziel = raum['ziel']
        if not ziel:
            zeilen.append(f'  {name}: kein Fahrziel')
            continue
        try:
            x, y = float(ziel['x']), float(ziel['y'])
        except (KeyError, TypeError, ValueError):
            x = y = math.nan
        if not (math.isfinite(x) and math.isfinite(y)):
            zeilen.append(f'  {name}: Fahrziel ungültig')
            continue
        innen = wf.im_polygon(x, y, raum['polygon'])
        frei = freiraum_m(karte, x, y)
        teil = f'  {name}: Fahrziel da, {"im" if innen else "NICHT im"} eigenen Raum, '
        if frei is None:
            zeilen.append(teil + ('außerhalb der Karte' if karte is not None
                                  else 'Freiraum unbekannt'))
            continue
        genug = freiraum_genug(frei)
        zeilen.append(teil + f'Freiraum {zahl(frei)} m – '
                      + ('genug' if genug else 'zu eng (in der App neu setzen)'))
        if innen and genug:
            fahrbereit.append(name)
    if fahrbereit:
        zeilen.append('Raumfahrt möglich nach: ' + ', '.join(fahrbereit))
    else:
        gruende.append('kein Raum mit Fahrziel und genug Freiraum (mindestens '
                       f'{zahl(FREIRAUM_M)} m)')
    return zeilen, gruende, fahrbereit


def polygon_aus_parameter(wert) -> Optional[list[tuple[float, float]]]:
    """Polygon aus einem Parameter: Humble 8 Zahlen, Jazzy oder footprint Text „[[x, y], …]“."""
    if isinstance(wert, str):
        try:
            wert = [float(v) for paar in json.loads(wert) for v in paar]
        except (TypeError, ValueError, RecursionError):
            return None
    if (not isinstance(wert, (list, tuple)) or len(wert) < 6 or len(wert) % 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) for v in wert)):
        return None
    return [(float(wert[i]), float(wert[i + 1])) for i in range(0, len(wert), 2)]


def _vorzeichen(wert: float) -> int:
    return (wert > 0) - (wert < 0)


def fussabdruck_aus_profil(datei: Path = NAV2_PROFIL
                           ) -> tuple[Optional[list[tuple[float, float]]], Optional[str]]:
    """Eigene Kontur der lokalen Kostenkarte mit Polsterung -> (Polygon, Fehler).

    footprint und footprint_padding (falls gesetzt) aus local_costmap im
    Realprofil; gepolstert wie Nav2 (padFootprint): jede Ecke in x und y je
    um die Polsterung nach außen.
    """
    try:
        import yaml
    except ImportError:
        return None, 'PyYAML fehlt'
    try:
        daten = yaml.safe_load(Path(datei).read_text(encoding='utf-8'))
        p = daten['local_costmap']['local_costmap']['ros__parameters']
        roh = polygon_aus_parameter(p['footprint'])
        polster = p.get('footprint_padding', 0.0)
    except (OSError, UnicodeError, yaml.YAMLError, KeyError, TypeError, AttributeError) as fehler:
        return None, f'{Path(datei).name}: {type(fehler).__name__}'
    if roh is None:
        return None, f'{Path(datei).name}: footprint nicht lesbar'
    if (isinstance(polster, bool) or not isinstance(polster, (int, float))
            or not math.isfinite(polster) or polster < 0):
        return None, f'{Path(datei).name}: footprint_padding nicht lesbar'
    return [(x + _vorzeichen(x) * polster, y + _vorzeichen(y) * polster) for x, y in roh], None


def nav2_profil(finder: Optional[Callable[[str], Optional[str]]] = None) -> Path:
    """Das Realprofil, das Nav2 lädt (installiertes Paket), sonst das dieses Stands."""
    finder = finder or _paketpraefix_finder()
    praefix = finder('robot_navigation') if finder else None
    if praefix:
        installiert = Path(praefix) / 'share' / 'robot_navigation' / 'config' / NAV2_PROFIL.name
        if installiert.is_file():
            return installiert
    return NAV2_PROFIL


def _endliche_zahl(wert) -> Optional[float]:
    """Endliche Zahl (kein Wahrheitswert) als float, sonst None."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        return None
    return float(wert)


def glaetter_wert(name: str, wert):
    """Ein Wert des velocity_smoother: drei endliche Zahlen (GLAETTER_LISTEN), eine
    Zahl (GLAETTER_ZAHLEN) oder ein Text (GLAETTER_TEXTE).

    -> Liste, float bzw. Text, None wenn nicht lesbar (fail closed). Nav2
    nimmt zur Laufzeit nur Listen mit genau drei Werten an.
    """
    if name in GLAETTER_TEXTE:
        return wert if isinstance(wert, str) and wert else None
    if name in GLAETTER_LISTEN:
        if not isinstance(wert, (list, tuple)) or len(wert) != len(GLAETTER_ACHSEN):
            return None
        werte = [_endliche_zahl(v) for v in wert]
        return None if None in werte else werte
    return _endliche_zahl(wert)


def glaetter_aus_profil(dateien: Sequence[Path] = (NAV2_PROFIL, NAV2_UEBERLAGE)
                        ) -> tuple[Optional[dict], Optional[str]]:
    """Werte des velocity_smoother im Produkt (GLAETTER_PARAMETER) -> (Werte, Fehler).

    Wie Nav2 die Dateien lädt (Realprofil, darüber nav2_raumfahrt.yaml;
    spätere gewinnen je Parameter). Fehlt ein Wert oder ist er nicht lesbar:
    (None, Fehler).
    """
    try:
        import yaml
    except ImportError:
        return None, 'PyYAML fehlt'
    werte: dict = {}
    for datei in dateien:
        try:
            daten = yaml.safe_load(Path(datei).read_text(encoding='utf-8'))
        except (OSError, UnicodeError, yaml.YAMLError) as fehler:
            return None, f'{Path(datei).name}: {type(fehler).__name__}'
        knoten = daten.get(GLAETTER) if isinstance(daten, dict) else None
        p = knoten.get('ros__parameters') if isinstance(knoten, dict) else None
        if not isinstance(p, dict):
            continue
        for name in GLAETTER_PARAMETER:
            if name in p:
                wert = glaetter_wert(name, p[name])
                if wert is None:
                    return None, f'{Path(datei).name}: {name} nicht lesbar'
                werte[name] = wert
    fehlt = [name for name in GLAETTER_PARAMETER if name not in werte]
    if fehlt:
        return None, f'{", ".join(fehlt)} des {GLAETTER} fehlt im Realprofil'
    return werte, None


def _app_listen(datei: Path, namen: Sequence[str]
                ) -> tuple[Optional[list[str]], Optional[str]]:
    """Themenlisten aus app_dienste.launch.py, ohne die Datei auszuführen (braucht launch)."""
    try:
        baum = ast.parse(Path(datei).read_text(encoding='utf-8'), filename=str(datei))
    except (OSError, UnicodeError, SyntaxError, ValueError) as fehler:
        return None, f'{Path(datei).name} nicht lesbar ({type(fehler).__name__})'
    werte = {}
    for knoten in baum.body:
        if (isinstance(knoten, ast.Assign) and len(knoten.targets) == 1
                and isinstance(knoten.targets[0], ast.Name)
                and knoten.targets[0].id in namen):
            try:
                werte[knoten.targets[0].id] = ast.literal_eval(knoten.value)
            except (ValueError, TypeError, SyntaxError, RecursionError):
                return None, f'{knoten.targets[0].id} in {Path(datei).name} nicht lesbar'
    themen: list[str] = []
    for name in namen:
        wert = werte.get(name)
        if (not isinstance(wert, (tuple, list)) or not wert
                or not all(isinstance(t, str) and t.startswith('/') for t in wert)):
            return None, f'{name} fehlt in {Path(datei).name} oder ist keine Themenliste'
        themen.extend(wert)
    return themen, None


def app_sendeliste(datei: Path = APP_DIENSTE) -> tuple[Optional[list[str]], Optional[str]]:
    """Sendeliste der App im app_modus raumfahrt: APP_SENDEN + RAUMFAHRT_SENDEN."""
    return _app_listen(datei, APP_SENDELISTEN)


def app_leseliste(datei: Path = APP_DIENSTE) -> tuple[Optional[list[str]], Optional[str]]:
    """Leseliste der App im app_modus raumfahrt: APP_LESEN + RAUMFAHRT_LESEN."""
    return _app_listen(datei, APP_LESELISTEN)


def glob_liste(wert) -> Optional[list[str]]:
    """Lies die Liste der App-Verbindung genau so, wie rosbridge sie liest.

    rosbridge_websocket.py (Humble 1.3.x): kein strip() des ganzen Werts,
    [1:-1], an Kommas teilen, je Eintrag strip() und strip("'"), leere
    Einträge weg. „[/a, /b]“ (app_dienste.launch.py, glob_liste) ergibt
    ['/a', '/b']. None heißt: Begrenzung nicht nachweisbar, nämlich wenn der
    Wert fehlt oder leer ist (bei rosbridge: unbegrenzt), nicht genau mit
    „[“ beginnt und mit „]“ endet, ein Eintrag nur aus '' besteht oder noch
    '"', Leerraum oder eckige Klammern enthält. Dann wendete rosbridge ein
    anderes Muster an, als hier geprüft würde: '["/a"]' gilt dort wörtlich
    mit Anführungszeichen (die App erreichte /a nie), ' [/a]' als '[/a'.
    """
    if not isinstance(wert, str) or not wert:
        return None
    if not (wert.startswith('[') and wert.endswith(']')):
        return None
    eintraege = []
    for roh in wert[1:-1].split(','):
        eintrag = roh.strip().strip("'")
        if not eintrag:
            if roh.strip():                    # nur Anführungszeichen: ''
                return None
            continue
        if ('"' in eintrag or '[' in eintrag or ']' in eintrag
                or any(zeichen.isspace() for zeichen in eintrag)):
            return None
        eintraege.append(eintrag)
    return eintraege


def platzhalter(eintraege: Sequence[str]) -> list[str]:
    """Einträge mit Platzhaltern (fnmatch: * ? [ ] und { } !)."""
    return [t for t in eintraege if any(z in GLOB_ZEICHEN for z in t)]


def _modus(b: dict, erwartet: Optional[bool], zeilen: list, gruende: list) -> Optional[bool]:
    knoten = list(b.get('knoten') or [])
    doppelt = sorted({k for k in knoten
                      if k in raumfahrt_knoten(WIEDERFINDEN_STUFEN[-1], True, True, True)
                      and knoten.count(k) > 1})
    if doppelt:
        gruende.append('doppelt im Netz: ' + ', '.join(doppelt))
    basis, leser = ANTRIEB_KNOTEN in knoten, LESER_KNOTEN in knoten
    antrieb: Optional[bool] = None
    if basis and leser:
        gruende.append('Antrieb und Leser der Radsensoren laufen beide (zwei Leser am RS485)')
    elif basis:
        antrieb = True
    elif leser:
        antrieb = False
    else:
        gruende.append('weder Antrieb (base_hardware) noch Leser der Radsensoren laufen')
    zeilen.append('Antrieb laut Netz: ' + {
        True: 'mit Antrieb (base_hardware läuft)',
        False: 'ohne Antrieb (nur der Leser der Radsensoren läuft)',
        None: 'unklar'}[antrieb])
    if erwartet is not None and antrieb is not None and antrieb != erwartet:
        gruende.append(f'verlangt {"mit" if erwartet else "ohne"} Antrieb, es läuft '
                       f'{"mit" if antrieb else "ohne"} Antrieb')
    return antrieb


def _fremde_knoten(b: dict, mit_antrieb: bool, zeilen: list, gruende: list,
                   hinweise: list, stufe: str = 'aus', freikommen: bool = False,
                   einparken: bool = False, annaeherung: bool = False) -> None:
    """Knoten anderer Starts und rosapi (immer ein Grund), dazu die Erlaubnisliste.

    Erlaubt sind nur die Knoten der Raumfahrt (Basis, Kern, App-Dienste),
    ihre Nebenknoten und mitlesende Werkzeuge (ist_bekannter_knoten; ein
    ros2-Kommando nur, wenn es nachweislich nur liest). Jeder andere Knoten
    könnte Ziele oder Fahrbefehle senden: mit Antrieb ein Grund, ohne Antrieb
    ein deutlicher Hinweis. So zeigt die Prüfung ohne Antrieb die echte
    Knotenliste, ohne zu sperren. Die Knoten des Pakets Wiederfinden
    (WIEDERFINDEN_KNOTEN) prüft _wiederfinden_stufe gegen die verlangte
    Stufe ``stufe`` (läuft einer ohne seine Stufe, ist das immer ein Grund).
    """
    knoten = list(b.get('knoten') or [])
    angaben = b.get('knoten_angaben')
    erlaubt = raumfahrt_knoten(stufe, freikommen, einparken, annaeherung)
    fremd = sorted({k for k in knoten if k in KONFLIKT_KNOTEN and k not in erlaubt
                    and k not in WIEDERFINDEN_KNOTEN})
    rosapi = sorted({k for k in knoten if k.startswith('rosapi')})
    zeilen.append('Fremde Starts im Netz: ' + (', '.join(fremd + rosapi) or 'keine'))
    if fremd:
        gruende.append('Knoten eines anderen Starts laufen im Netz: ' + ', '.join(fremd))
    if rosapi:
        gruende.append('rosapi läuft im Netz (über die App erreichbar): ' + ', '.join(rosapi))
    unbekannt = sorted({k for k in knoten if not ist_bekannter_knoten(k, angaben, stufe,
                                                                      freikommen, einparken,
                                                                      annaeherung)
                        and k not in fremd and k not in rosapi
                        and k not in WIEDERFINDEN_KNOTEN})
    # Bei ros2-Kommandos steht dabei, warum sie nicht nur lesen.
    benannt = [k + (f' (ros2-Kommando: {ros2cli_grund(k, angaben)})' if k.startswith(ROS2CLI)
                    else '') for k in unbekannt]
    zeilen.append('Unbekannte Knoten im Netz (nicht auf der Erlaubnisliste): '
                  + (', '.join(benannt) or 'keine'))
    if not unbekannt:
        return
    if mit_antrieb:
        gruende.append('unbekannte Knoten im Netz: ' + ', '.join(benannt) + ' – mit Antrieb '
                       'nur Knoten der Raumfahrt und mitlesende Werkzeuge (ein fremder Knoten '
                       'könnte Ziele oder Fahrbefehle senden)')
    else:
        hinweise.append('HINWEIS: unbekannte Knoten im Netz: ' + ', '.join(benannt) + ' – '
                        'ohne Antrieb nur ein Hinweis, mit Antrieb NICHT BEREIT. Gehören sie zur '
                        'Raumfahrt, in raumfahrt_pruefen.py (NEBENKNOTEN) aufnehmen; sonst den '
                        'fremden Start beenden.')


def _ziele(b: dict, zeilen: list, gruende: list, freikommen: bool = False) -> None:
    """Wer Nav2 ein Ziel oder eine Lage geben kann: /goal_pose, /initialpose, Aktionskunden.

    Niemand sendet /goal_pose; /initialpose nur global_scan_localizer; Kunden
    der Aktionen genau wie in AKTIONS_KUNDEN (Abonnenten von Feedback und
    Status). Ein fremder Kunde von /navigate_to_pose könnte die Raumfahrt des
    mission_manager ablösen: bt_navigator führe dann dessen Ziel an.
    """
    endpunkte = b.get('endpunkte') or {}
    ziel = sorted(endpunkte.get(ZIELTHEMA, ([], []))[0])
    lage = sorted(endpunkte.get(STARTLAGE, ([], []))[0])
    teile = [f'{ZIELTHEMA} Sender {liste(ziel)}', f'{STARTLAGE} Sender {liste(lage)}']
    if ziel:
        gruende.append(f'{ZIELTHEMA} sendet: ' + ', '.join(ziel) + ' – bt_navigator führte '
                       'jedes Ziel darauf aus, auch mitten in einer Raumfahrt (niemand darf es '
                       'senden)')
    fremde_lage = [s for s in lage if s not in STARTLAGE_SENDER]
    if fremde_lage or len(lage) > len(set(lage)):
        gruende.append(f'{STARTLAGE} sollte nur {liste(STARTLAGE_SENDER)} senden, senden: '
                       + liste(lage) + ' – AMCL übernähme jede Lage darauf')
    kunden = b.get('aktionskunden')
    for aktion, soll in AKTIONS_KUNDEN.items():
        paar = kunden.get(aktion) if isinstance(kunden, dict) else None
        if not (isinstance(paar, (tuple, list)) and len(paar) == 2):
            teile.append(f'Kunden von {aktion} nicht lesbar')
            gruende.append(f'Kunden der Aktion {aktion} nicht lesbar')
            continue
        rueck, status = sorted(paar[0]), sorted(paar[1])
        da = rueck if rueck == status else sorted(set(rueck) | set(status))
        teile.append(f'Kunden von {aktion} {liste(da)}')
        if rueck != sorted(soll) or status != sorted(soll):
            gruende.append(f'Kunden der Aktion {aktion} sollten '
                           + (f'genau {", ".join(soll)} sein' if soll else 'keine sein')
                           + f', da: {liste(da)} – ein fremder Kunde gäbe Nav2 ein anderes Ziel')
    # Paket Freikommen: mit dem Schalter genau der Hilfsknoten des bt_navigator;
    # ohne ihn kein Kunde (eine fehlende Angabe ohne Schalter: Beobachtung vor
    # dem Paket, keine Zeile wie vorher)
    paar = kunden.get(FREIKOMMEN_AKTION) if isinstance(kunden, dict) else None
    lesbar = isinstance(paar, (tuple, list)) and len(paar) == 2
    if freikommen:
        if not lesbar:
            teile.append(f'Kunden von {FREIKOMMEN_AKTION} nicht lesbar')
            gruende.append(f'Kunden der Aktion {FREIKOMMEN_AKTION} nicht lesbar')
        else:
            rueck, status = sorted(paar[0]), sorted(paar[1])
            da = sorted(set(rueck) | set(status))
            teile.append(f'Kunden von {FREIKOMMEN_AKTION} {liste(da)}')
            if rueck != sorted(FREIKOMMEN_KUNDEN) or status != sorted(FREIKOMMEN_KUNDEN):
                gruende.append(f'Kunden der Aktion {FREIKOMMEN_AKTION} sollten genau '
                               f'{", ".join(FREIKOMMEN_KUNDEN)} sein, da: {liste(da)} – ein '
                               'fremder Kunde könnte im Stand einer Fahrt eine Rückfahrt '
                               'bestellen')
    elif lesbar and (paar[0] or paar[1]):
        da = sorted(set(paar[0]) | set(paar[1]))
        teile.append(f'Kunden von {FREIKOMMEN_AKTION} {liste(da)}')
        gruende.append(f'Kunden der Aktion {FREIKOMMEN_AKTION} da, Freikommen ist nicht '
                       f'verlangt: {liste(da)}')
    zeilen.append('Ziele an Nav2: ' + '; '.join(teile))


def _einparken(b: dict, einparken: bool, zeilen: list, gruende: list) -> None:
    """Wer Aktion des Planers und Prüfdienst anbietet (EINPARKEN_SERVER_SOLL), immer geprüft.

    Mit dem Schalter genau tuerweg_planer die Namen, die der Baum ruft, und
    genau planner_server die umbenannten; ohne ihn genau planner_server die
    Namen und niemand die umbenannten. Ein zweiter Server unter demselben
    Namen hieße: Der Baum plante oder prüfte womöglich am Einparken vorbei
    (oder durch es, obwohl es nicht verlangt ist). Fehlende Angaben ohne
    Schalter: Beobachtung vor dem Einparken, keine Zeile.
    """
    aktionen, dienste = b.get('aktionsserver'), b.get('dienstserver')
    if not isinstance(aktionen, dict) or not isinstance(dienste, dict):
        if einparken:
            zeilen.append('Einparken: Server von Planer und Prüfdienst nicht lesbar')
            gruende.append('Server von Planer und Prüfdienst nicht lesbar (Einparken verlangt)')
        return
    server = {**aktionen, **dienste}
    soll = EINPARKEN_SERVER_SOLL[bool(einparken)]
    teile = []
    for name, erwartet in soll.items():
        da = server.get(name)
        if not isinstance(da, (list, tuple)):
            teile.append(f'Server von {name} nicht lesbar')
            gruende.append(f'Server von {name} nicht lesbar')
            continue
        teile.append(f'Server von {name} {liste(sorted(da))}')
        if sorted(da) != sorted(erwartet):
            gruende.append(
                f'Server von {name} sollten '
                + (f'genau {", ".join(erwartet)} sein' if erwartet else 'keine sein')
                + f', da: {liste(sorted(da))} – '
                + ('mit dem Einparken plant und prüft der Baum über tuerweg_planer'
                   if einparken else 'Einparken nicht verlangt (Startargument einparken)'))
    zeilen.append(f'Einparken {"an" if einparken else "aus"}: ' + '; '.join(teile))


def _odometrie(b: dict, zeilen: list, gruende: list) -> None:
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    rate = int(b.get('odom_anzahl') or 0) / sekunden
    alter = b.get('odom_alter_s')
    zeilen.append(f'Odometrie /odom: {zahl(rate, 1)} je Sekunde, zuletzt {vor(alter)}')
    if alter is None or alter > ALTER_S or rate < MINDESTRATE_HZ:
        gruende.append('Odometrie /odom fehlt, ist zu selten oder zu alt')


def hwt_verlauf(hwt: dict) -> str:
    """Eine Zeile zur Ursache: Zustand, HOLDs, erster und letzter Fehler.

    Nur Gründe, Verstöße und Merkmale von Kreisel und Rädern; keine Zeiten,
    Lagen oder Geschwindigkeiten aus den Schnappschüssen.
    """
    def fehler(f) -> str:
        if not isinstance(f, dict):
            return 'keiner'
        teile = [kurz(f.get('aggregate_reason') or f.get('reason') or '?', 60)]
        verstoesse = f.get('violations')
        if isinstance(verstoesse, list) and verstoesse:
            teile.append('Verstöße ' + ', '.join(kurz(v, 50) for v in verstoesse[:3])
                         + (' …' if len(verstoesse) > 3 else ''))
        kreisel = f.get('raw_status')
        if isinstance(kreisel, dict):
            werte = [f'{k} {kurz(kreisel[k], 20)}' for k in ('state', 'reconnects',
                                                             'consecutive_errors')
                     if k in kreisel]
            if werte:
                teile.append('Kreisel ' + ', '.join(werte))
        rad = f.get('wheel_status')
        if isinstance(rad, dict):
            schlecht = ([k for k in ('ready', 'allow_rs485', 'rs485_ready', 'encoder_feedback_ok')
                         if k in rad and rad[k] is not True]
                        + [k for k in ('encoder_stale', 'fault_latched',
                                       'encoder_config_fault_latched') if rad.get(k) is True])
            if schlecht:
                teile.append('Räder ' + ', '.join(schlecht))
        zustand = f.get('state')
        return (f'{kurz(zustand, 30)}: ' if isinstance(zustand, str) else '') + '; '.join(teile)

    holds = [hwt.get('hwt_recovery_attempts'), hwt.get('wheel_recovery_attempts')]
    hold_text = (f'Kreisel {holds[0]}, Räder {holds[1]}'
                 if all(type(h) is int for h in holds) else 'unbekannt')
    verriegelt = hwt.get('latched_fault')
    return (f'HWT-Verlauf: Zustand {kurz(hwt.get("recovery_state") or "?", 30)}; HOLD '
            f'{hold_text}; erster Fehler {fehler(hwt.get("first_fault"))}; letzter Fehler '
            f'{fehler(hwt.get("last_fault"))}; verriegelt '
            + (kurz(verriegelt, 60) if verriegelt else 'nein'))


def _selbstheilung(hwt: dict, zeilen: list, gruende: list) -> None:
    """Block selbstheilung der HWT-Prüfung (nur mit --sensorheilung; KONZEPT 10.42).

    Fehlt er oder steht aktiv nicht auf true, läuft die Prüfung ohne
    Selbstheilung (ein Grund). Sonst eine Zeile mit den Zählern; stumme Motoren
    und gesperrte Bewegungen zur Standortsuche sind je ein Hinweis.
    """
    block = hwt.get('selbstheilung')
    if not isinstance(block, dict) or block.get('aktiv') is not True:
        zeilen.append('Selbstheilung der Sensoren: das Fahrtor meldet keine')
        gruende.append('verlangt --sensorheilung, die HWT-Prüfung des Fahrtors meldet keine '
                       'Selbstheilung (Stand davor? neu bauen)')
        return

    def sekunden(name) -> str:
        wert = block.get(name)
        lesbar = isinstance(wert, (int, float)) and not isinstance(wert, bool)
        return f'{zahl(float(wert), 1)} s' if lesbar and math.isfinite(wert) else '–'

    def anzahl(name) -> str:
        return str(block[name]) if _ganzzahl(block.get(name)) else '?'
    zeilen.append(f'Selbstheilung der Sensoren: seit dem Start {anzahl("heilungen")}-mal von '
                  f'selbst erholt; in den letzten {sekunden("fenster_s")} '
                  f'{anzahl("halte_im_fenster")} Halt(e); letzter Halt '
                  f'{sekunden("letzter_halt_s")}, längster {sekunden("laengster_halt_s")}; '
                  f'Prüfzeit nach dem nächsten Halt {sekunden("pruefzeit_s")}')
    if block.get('neuer_auftrag_noetig') is True:
        zeilen.append('Hinweis: Die Motoren haben länger geschwiegen (NOT-AUS am Gerät?): Es '
                      'fährt nur ein neuer Raumauftrag, nichts geht von selbst weiter')
    if hwt.get('umsehen_gesperrt') is True:
        anlass = {'notaus': 'Nach einem NOT-AUS', 'abbruch': 'Nach „Fahrt abbrechen“'}.get(
            hwt.get('umsehen_gesperrt_grund'), 'Nach stummen Motoren (NOT-AUS am Gerät?)')
        zeilen.append(f'Hinweis: {anlass} sucht Amadeus seinen Standort nur im Stand, ohne '
                      'kurze Bewegungen, bis ein neuer Raumauftrag läuft')


def _hwt(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list,
         sensorheilung: bool = False) -> None:
    """HWT-Prüfung des Fahrtors (/fusion/hwt601/status_json, cmd_vel_mission_gate).

    Mit Antrieb: hwt_motion_ready true. Ohne Antrieb meldet das Fahrtor immer
    hwt_motion_ready false mit dem Grund readonly_preflight_no_motion
    (Hwt601FusionHealth.motion_failure); dort heißt bereit: Quellen gesund
    (sources_ready), genau dieser Grund und das Fahrtor rechnet ohne Antrieb.
    Ein HOLD seit dem Start ist seit KONZEPT 10.22 nur ein Hinweis: Mit
    Antrieb gibt das Fahrtor danach nach 1 s Stillstand ohne Fahrt wieder
    frei (vorher erst nach einem Neustart). Die Zeile HWT-Verlauf nennt
    Zustand, HOLDs und den ersten und letzten Fehler (Ursache, K-6n). Mit
    ``sensorheilung`` geht eine laufende Raumfahrt von selbst weiter, und das
    Fahrtor muss den Block selbstheilung melden (_selbstheilung).
    """
    hwt, alter = b.get('hwt'), b.get('hwt_alter_s')
    if not isinstance(hwt, dict) or alter is None:
        zeilen.append(f'HWT-Prüfung ({HWT_STATUS}): meldet nichts')
        gruende.append('HWT-Prüfung des Fahrtors meldet nichts')
        return
    laut_tor = hwt.get('active_drive')
    modus = antrieb if antrieb is not None else (laut_tor if isinstance(laut_tor, bool) else None)
    grund = kurz(hwt.get('reason') or '?', 80)
    holds = [hwt.get('hwt_recovery_attempts'), hwt.get('wheel_recovery_attempts')]
    holds_lesbar = all(type(h) is int and h >= 0 for h in holds)
    hold_zahl = sum(holds) if holds_lesbar else 0
    hold_grund = None
    if modus is True:
        quellen = hwt.get('hwt_motion_ready') is True
        text = 'bereit' if quellen else 'NICHT bereit'
    elif modus is False:
        quellen = (hwt.get('sources_ready') is True and hwt.get('reason') == HWT_OHNE_ANTRIEB
                   and laut_tor is False)
        if not holds_lesbar:
            hold_grund = 'HWT-Prüfung: Zähler der HOLDs fehlen im Status des Fahrtors'
        text = ('bereit ohne Antrieb (Quellen gesund; ohne Antrieb gibt das Fahrtor nichts '
                'frei)' if quellen and hold_grund is None else
                'NICHT bereit ohne Antrieb (Quellen gesund: ' + ('ja' if quellen else 'nein')
                + (f', {hold_zahl}-mal HOLD' if hold_zahl else '') + ')')
    else:
        quellen = False
        text = 'unklar (Antrieb unbekannt)'
    zeilen.append(f'HWT-Prüfung: {text} ({grund}), zuletzt {vor(alter)}')
    zeilen.append(hwt_verlauf(hwt))
    if hold_zahl:
        zeilen.append(f'Hinweis: seit dem Start {hold_zahl}-mal HOLD (Kreisel oder Radsensoren '
                      'unterbrochen; Ursache in der Zeile HWT-Verlauf)')
    if sensorheilung:
        _selbstheilung(hwt, zeilen, gruende)
    if alter > ALTER_S:
        gruende.append('HWT-Prüfung zu alt')
    if not quellen and hwt.get('reason') == HWT_FREIGABE_GRUND:
        gruende.append(f'HWT-Prüfung wartet nach einer Unterbrechung ({HWT_FREIGABE_GRUND}) – '
                       'das Fahrtor gibt nach 1 s Stillstand ohne laufende Fahrt wieder frei; '
                       + ('kurz warten und neu lesen (eine laufende Fahrt geht von selbst '
                          'weiter), Amadeus nicht bewegen' if sensorheilung else
                          'kurz warten und neu lesen (läuft noch eine Fahrt: in der App '
                          'abbrechen), Amadeus nicht bewegen'))
    elif not quellen:
        gruende.append(f'HWT-Prüfung nicht bereit ({grund}) – Kreisel-Nullpunkt oder '
                       'Radsensoren; Amadeus nicht bewegen')
    if hold_grund is not None:
        gruende.append(hold_grund)
    if isinstance(laut_tor, bool) and antrieb is not None and laut_tor != antrieb:
        gruende.append(f'HWT-Prüfung im Fahrtor rechnet {"mit" if laut_tor else "ohne"} '
                       f'Antrieb, im Netz läuft es {"mit" if antrieb else "ohne"}')


def wiederfinden_bestaetigt(b: dict) -> bool:
    """/localization/ready frisch true (höchstens ALTER_S alt)."""
    alter = b.get('lok_bereit_alter_s')
    return b.get('lok_bereit') is True and alter is not None and alter <= ALTER_S


def _ausgabe_wiederfinden(b: dict) -> Optional[dict]:
    """Wiederfinden und Kostenkarte laut Ausgabe des Starts (start_ausgabe), sonst None.

    Aus dem letzten lesbaren Start (höchste PID; mehr als einer ist schon ein
    anderer Grund): {'ablehnungen', 'letztes', 'art', 'beleg',
    'costmap_wartet'}. None, wenn keine Ausgabe gelesen wurde.
    """
    p = b.get('glaetter_protokoll')
    starts = [s for s in (p.get('starts') or [] if isinstance(p, dict) else [])
              if isinstance(s, dict) and not s.get('fehler')
              and isinstance(s.get('wiederfinden'), dict)]
    if not starts:
        return None
    return dict(starts[-1]['wiederfinden'], costmap_wartet=starts[-1].get('costmap_wartet') is True)


def _ausgabe_waechter(b: dict) -> Optional[dict]:
    """Zähler der Zeilen des Wächters (WAECHTER_ZAEHLER) aus dem letzten lesbaren Start.

    None, wenn keine Ausgabe gelesen wurde oder ein Zähler keine ganze Zahl ist.
    """
    p = b.get('glaetter_protokoll')
    starts = [s for s in (p.get('starts') or [] if isinstance(p, dict) else [])
              if isinstance(s, dict) and not s.get('fehler')
              and isinstance(s.get('waechter'), dict)]
    if not starts:
        return None
    zaehler = starts[-1]['waechter']
    if not all(_ganzzahl(zaehler.get(name)) for name, _text in WAECHTER_ZAEHLER):
        return None
    return dict(zaehler)


def suchablauf_laeuft(b: dict) -> bool:
    """Läuft ein Wächter, der nach den Versuchen eines Auftrags selbst neu sucht?

    Nur wenn auto_relocalization des localization_guard als true gelesen
    wurde und sein Status den Block relocalization ohne Fehler trägt. Sonst
    (Stufe pruefen läuft, Schalter nicht lesbar, kein Status, Ablauf nicht
    auswertbar) startet niemand den nächsten Suchauftrag.
    """
    schalter = b.get('wiederfinden_schalter')
    if not isinstance(schalter, dict) or schalter.get(
            ('localization_guard', 'auto_relocalization')) is not True:
        return False
    status = b.get('lok_status')
    ablauf = status.get('relocalization') if isinstance(status, dict) else None
    return isinstance(ablauf, dict) and not ablauf.get('error')


def _wiederfinden_aus_ausgabe(w: dict, zeilen: list, stufe: str = 'aus',
                              phase: Optional[str] = None,
                              ablauf_laeuft: bool = False) -> Optional[str]:
    """Ausgabe des Starts (start_ausgabe) -> Grund zum Wiederfinden, None = allgemein.

    Den Neustart (WIEDERFINDEN_RAT: Amadeus an eine andere Stelle schieben)
    rät der Grund erst, wenn global_scan_localizer aufgegeben hat
    (VOLLSCAN_VERSUCHE Versuche seit dem Auftrag); vorher „Abgleich läuft
    noch (n von 5 Versuchen) – kurz warten und noch einmal prüfen“. Nach
    einem Widerspruch wartet der neue Treffer wie ein erster auf einen
    zweiten. Scheiterte der Abgleich an TF oder Karte (BELEG_TF,
    BELEG_KARTE), hilft Schieben nicht: Der Grund nennt, was zu prüfen ist.
    Ab Stufe suchen gilt der Neustart nach den Versuchen eines Auftrags
    nicht, wenn der Ablauf wirklich läuft (``ablauf_laeuft``,
    suchablauf_laeuft): Der Wächter startet den nächsten selbst
    (WIEDERFINDEN_NAECHSTER_AUFTRAG); erst wenn er Hilfe braucht (``phase``
    needs_help aus seinem Status), heißt es WIEDERFINDEN_HILFE_RAT. Ist
    suchen verlangt, läuft aber kein solcher Wächter, bleibt es beim
    Neustart (Gegenprüfung D5). Mit selbst sind es VOLLSCAN_VERSUCHE_SELBST
    Versuche je Auftrag, und der Wächter gibt nie endgültig auf
    (WIEDERFINDEN_SELBST_WEITER, WIEDERFINDEN_SELBST_HILFE).
    """
    hoechstens = VOLLSCAN_VERSUCHE_SELBST if stufe == 'selbst' else VOLLSCAN_VERSUCHE
    if wiederfinden_rang(stufe) < wiederfinden_rang('suchen') or not ablauf_laeuft:
        rat = WIEDERFINDEN_RAT
    elif stufe == 'selbst':
        rat = WIEDERFINDEN_SELBST_HILFE if phase == 'needs_help' else WIEDERFINDEN_SELBST_WEITER
    elif phase == 'needs_help':
        rat = WIEDERFINDEN_HILFE_RAT
    else:
        rat = WIEDERFINDEN_NAECHSTER_AUFTRAG
    n = int(w.get('ablehnungen') or 0)
    v = int(w.get('versuche') or 0)
    anzahl = f'{n} Ablehnung' + ('' if n == 1 else 'en')
    letztes, art, beleg = w.get('letztes'), w.get('art'), w.get('beleg')
    aufgegeben = v >= hoechstens
    versuche = (f'Abgleich nach {v} von {hoechstens} Versuchen aufgegeben' if aufgegeben
                else f'Abgleich läuft noch ({v} von {hoechstens} Versuchen)')
    wartet = 'blieb ohne Bestätigung' if aufgegeben else 'wartet auf einen zweiten'
    if letztes == 'abgelehnt' and n:
        zeilen.append(f'Wiederfinden laut Ausgabe des Starts: {anzahl} des '
                      f'Vollscan-Abgleichs seit dem Start, zuletzt {art} ({beleg}); {versuche}')
        kopf = f'Wiederfinden: {art} (zuletzt {beleg}, {anzahl})'
        if art == ART_WIDERSPRUCH:          # der neue Treffer ist der Kandidat
            kopf += f', der neue Treffer {wartet}'
        pruefen = URSACHE_PRUEFEN.get(beleg) if art == ART_FEHLGESCHLAGEN else None
        if pruefen:                         # Schieben hilft nicht: die Ursache beheben
            return (f'{kopf}, {versuche} – {pruefen}, '
                    + ('dann Start mit einem SIGINT beenden und neu starten' if aufgegeben
                       else 'kurz warten und noch einmal prüfen'))
        if aufgegeben:
            return f'{kopf}, {versuche} – {rat}'
        return f'{kopf}, {versuche} – kurz warten und noch einmal prüfen'
    if letztes == 'treffer':
        zeilen.append('Wiederfinden laut Ausgabe des Starts: ein erster gültiger '
                      f'Vollscan-Treffer {wartet}'
                      + (f' ({anzahl} davor)' if n else '') + f'; {versuche}')
        kopf = f'Wiederfinden: ein erster gültiger Vollscan-Treffer {wartet}'
        if aufgegeben:
            return f'{kopf}, {versuche} – {rat}'
        return f'{kopf}, {versuche} – kurz warten und noch einmal prüfen'
    return None


def _wiederfinden(b: dict, zeilen: list, gruende: list, stufe: str = 'aus') -> None:
    """Wiederfinden; nicht bestätigt: der Grund steht ZUERST, mit der Ursache aus der Ausgabe.

    Lehnt global_scan_localizer jeden Vollscan-Treffer ab, bekommt AMCL
    keine Startlage (gewollt, fail closed); daraus folgen die fehlende
    Position und Nav2, das auf map -> base_link wartet (_nav2). Wann ein
    Neustart lohnt: _wiederfinden_aus_ausgabe (``stufe``: verlangte Stufe
    des Pakets Wiederfinden; ab suchen sucht der Wächter selbst neu).
    """
    bereit, alter = b.get('lok_bereit'), b.get('lok_bereit_alter_s')
    bestaetigt = wiederfinden_bestaetigt(b)
    teil = ('bestätigt' if bestaetigt else
            'nicht bestätigt' if bereit is not None else 'meldet nichts')
    status = b.get('lok_status')
    if isinstance(status, dict):
        teil += (f'; Wächter: {status.get("state")}, Initialisierung '
                 f'{status.get("global_initialization")}')
        warum = status.get('reasons')
        if bereit is not True and isinstance(warum, list) and warum:
            teil += f', zuerst: {kurz(warum[0], 100)}'
    zeilen.append(f'Wiederfinden ({WIEDERGEFUNDEN}): {teil}, zuletzt {vor(alter)}')
    if bestaetigt:
        return
    w = _ausgabe_wiederfinden(b)
    phase = status.get('phase') if isinstance(status, dict) else None
    grund = None if w is None else _wiederfinden_aus_ausgabe(
        w, zeilen, stufe, phase, suchablauf_laeuft(b))
    if grund is None:
        zusatz = ''
        if w is not None and w.get('letztes') == 'angenommen':
            zeilen.append('Wiederfinden laut Ausgabe des Starts: eindeutiger Vollscan-Treffer an '
                          'AMCL übergeben')
            zusatz = '; der Vollscan-Treffer ist an AMCL übergeben, der Wächter bestätigt nicht'
        elif w is not None:
            zeilen.append('Wiederfinden laut Ausgabe des Starts: noch kein Ergebnis des '
                          'Vollscan-Abgleichs')
        grund = f'Wiederfinden nicht bestätigt ({WIEDERGEFUNDEN} nicht frisch true{zusatz})'
    gruende.insert(0, grund)                 # zuerst: Position und Nav2 folgen daraus


def _schalter_passt(wert, an: bool) -> bool:
    """Schalter des Pakets Wiederfinden: an = genau true; aus = false oder nicht deklariert."""
    return wert is True if an else (wert is False or wert is NICHT_DEKLARIERT)


def _wert_gleich(wert, soll) -> bool:
    """Genau dieser Wert, auch in der Art (true ist nicht 1, 3 ist nicht 3,0)."""
    return type(wert) is type(soll) and wert == soll


def _wert_text(wert) -> str:
    """Wert eines Parameters, der kein Ja/Nein ist, für die Zeilen."""
    if isinstance(wert, (int, float, str)) and not isinstance(wert, bool):
        return kurz(str(wert), 60) or 'leer'
    return _schalter_text(wert)


def _schalter_text(wert) -> str:
    if wert is NICHT_DEKLARIERT:
        return 'nicht deklariert'
    if isinstance(wert, bool):
        return str(wert).lower()
    return 'nicht lesbar' if wert is None else f'nicht lesbar ({kurz(repr(wert), 30)})'


def stufenschalter(stufe: str) -> list:
    """WIEDERFINDEN_SCHALTER, die mit dieser Stufe lesbar sind: (Knoten, Name, ab Stufe).

    Ohne die der Knoten, die mit ihr noch nicht laufen (WIEDERFINDEN_KNOTEN: der
    Umsehen-Knoten läuft ab umsehen; darunter prüft _wiederfinden_stufe, dass er
    nicht läuft).
    """
    rang = wiederfinden_rang(stufe)
    return [(knoten, name, ab) for knoten, name, ab in WIEDERFINDEN_SCHALTER
            if knoten not in WIEDERFINDEN_KNOTEN
            or rang >= wiederfinden_rang(WIEDERFINDEN_KNOTEN[knoten])]


def laufende_wiederfinden_stufe(schalter: dict) -> Optional[str]:
    """Stufe, zu der alle gelesenen Schalter genau passen; None = gemischt oder nicht lesbar.

    ``schalter``: {(Knoten, Name): Wert}. Die Stufen schließen einander ein;
    gesucht wird von aus aufwärts, die erste passende gilt. Schalter eines Knotens,
    der nur mit einer Stufe läuft, zählen nur, wenn sie gefragt wurden.
    """
    for stufe in WIEDERFINDEN_STUFEN:
        rang = wiederfinden_rang(stufe)
        if all(_schalter_passt(schalter.get((knoten, name)), rang >= wiederfinden_rang(ab))
               for knoten, name, ab in stufenschalter(stufe)
               if knoten not in WIEDERFINDEN_KNOTEN or (knoten, name) in schalter):
            return stufe
    return None


LAGEPRUEFUNG_KOPF = {
    'beobachten': 'Lageprüfung (Stufe beobachten, niemand handelt danach): ',
    'pruefen': 'Lageprüfung (Stufe pruefen, Freigabebedingung des Wächters): ',
    'suchen': 'Lageprüfung (Stufe suchen, Freigabebedingung des Wächters): ',
    'umsehen': 'Lageprüfung (Stufe umsehen, Freigabebedingung des Wächters): ',
    'selbst': 'Lageprüfung (Stufe selbst, Freigabebedingung des Wächters): ',
}
WAECHTER_KOPF = 'Wächter (Stufe pruefen): '
WAECHTER_KOPF_SUCHEN = 'Wächter (Stufe suchen): '
WAECHTER_KOPF_UMSEHEN = 'Wächter (Stufe umsehen): '
WAECHTER_KOPF_SELBST = 'Wächter (Stufe selbst): '
UMSEHEN_KOPF = 'Umsehen (Stufe umsehen): '
UMSEHEN_KOPF_SELBST = 'Umsehen (Stufe selbst): '
# Ohne --heck-bestaetigt legt der Umsehen-Knoten keinen Sender für
# Fahrbefehle an und lehnt jedes Fenster mit diesem Grund ab (Wortlaut wie
# localization_look_around.REASON_REAR_UNSEEN; ein Test hält beide gleich).
UMSEHEN_ABGELEHNT = 'Bereich hinter Amadeus nicht einsehbar'
UMSEHEN_OHNE_HECK = ('ohne --heck-bestaetigt lehnt der Umsehen-Knoten jedes Fenster ab ('
                     + UMSEHEN_ABGELEHNT + '): Amadeus dreht nicht')
UMSEHEN_MIT_HECK = ('mit --heck-bestaetigt dreht der Umsehen-Knoten im Fenster: '
                    'Beim Umsehen dreht Amadeus von selbst auf der Stelle; nach dem Absetzen '
                    'nicht direkt hinter ihm stehen bleiben (KONZEPT 10.18)')
UMSEHEN_SELBST = ('Amadeus dreht dabei von selbst auf der Stelle oder fährt höchstens 0,30 m vor: '
                  '1 m Abstand halten, nichts Niedriges um ihn (KONZEPT 10.42)')
# Nach einem Verlust gibt mit pruefen nur ein neuer Suchauftrag frei, also ein
# Neustart (oder Kartenwechsel); die neue Suche im Stand macht erst suchen.
WAECHTER_VERLOREN_RAT = ('nur ein Neustart gibt wieder frei (ohne Stufe suchen): '
                         + WIEDERFINDEN_RAT)
# Stufe suchen: Rat je Phase des Wiederfinden-Ablaufs (relocalization_policy,
# PHASES); die übrigen Phasen erklärt der Grund des Wächters selbst.
WAECHTER_SUCHEN_RAT = {
    'lost': 'der Wächter sucht neu, sobald Amadeus steht (kein Neustart nötig)',
    'searching': WARTEN_RAT,
    'pausing': WIEDERFINDEN_NAECHSTER_AUFTRAG,
    'needs_help': WIEDERFINDEN_HILFE_RAT,
    # Stufe umsehen: ein Umsehen-Fenster ist offen (mit --heck-bestaetigt:
    # WAECHTER_UMSEHEN_HECK_RAT)
    'looking_around': 'Umsehen-Fenster offen (' + UMSEHEN_OHNE_HECK + '); ' + WARTEN_RAT,
}
WAECHTER_UMSEHEN_HECK_RAT = 'Umsehen-Fenster offen (' + UMSEHEN_MIT_HECK + ')'
# Stufe selbst: dieselben Phasen, aber nie endgültig aufgegeben
WAECHTER_SELBST_RAT = {
    'lost': 'der Wächter sucht neu, sobald Amadeus steht (kein Neustart nötig)',
    'searching': WARTEN_RAT,
    'pausing': WIEDERFINDEN_SELBST_WEITER,
    'needs_help': WIEDERFINDEN_SELBST_HILFE,
    'looking_around': 'kurze Bewegung zur Standortsuche (' + UMSEHEN_SELBST + ')',
}


def _lagepruefung_zeile(b: dict, stufe: str = 'beobachten') -> str:
    """Letzte Probe der laufenden Lageprüfung, ohne Lage (nur Urteil, Weg, Grund, Zeiten)."""
    kopf = LAGEPRUEFUNG_KOPF[stufe]
    probe, alter = b.get('lagepruefung'), b.get('lagepruefung_alter_s')
    if not isinstance(probe, dict) or alter is None:
        return kopf + ('noch keine Probe (der global_scan_localizer prüft erst nach seinem '
                       'Vollscan-Treffer)')
    teile = [f'zuletzt {kurz(probe.get("verdict") or "?", 20)}']
    weg = probe.get('path')
    if isinstance(weg, str) and weg not in ('', 'none'):
        teile[0] += f' ({kurz(weg, 20)})'
    grund = probe.get('reason')
    if isinstance(grund, str) and grund:
        teile.append(kurz(grund, 80))
    ms = probe.get('compute_ms')
    if isinstance(ms, (int, float)) and not isinstance(ms, bool) and math.isfinite(ms):
        teile.append(f'Rechenzeit {zahl(float(ms), 0)} ms')
    return kopf + ', '.join(teile) + f', {vor(alter)}'


def _ganzzahl(wert) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool)


def _waechter_zeile(b: dict, gruende: list, stufe: str = 'pruefen',
                    bewegung_scharf: bool = False, heck: bool = False) -> str:
    """Ab Stufe pruefen: Zustand des Wächters aus /localization/status_json (ohne Lage).

    Phase, Art der Freigabe, Grund einer Sperre und der Schatten „Bewegung
    ohne Befehl“. Nie ein Grund (ob frei, entscheidet /localization/ready,
    _wiederfinden), außer der Status fehlt oder kommt ohne den Block der
    Stufe: Dann läuft nicht, was verlangt ist, und der mission_manager nähme
    ohne diesen Status keine Raumfahrt an. Mit suchen dazu aus dem Block
    relocalization Fall und gescheiterte Suchaufträge, als Grund der Text
    des Ablaufs und der Rat je Phase (WAECHTER_SUCHEN_RAT); ohne den Block
    läuft der Ablauf der Stufe suchen nicht (ein Grund). Ob Bewegung ohne
    Befehl die Freigabe entzieht (affects_release, Zusatz bewegung_scharf),
    muss zu ``bewegung_scharf`` passen, sonst ein Grund.
    """
    suchen = wiederfinden_rang(stufe) >= wiederfinden_rang('suchen')
    kopf = {'suchen': WAECHTER_KOPF_SUCHEN, 'umsehen': WAECHTER_KOPF_UMSEHEN,
            'selbst': WAECHTER_KOPF_SELBST}.get(stufe, WAECHTER_KOPF)
    status = b.get('lok_status')
    if not isinstance(status, dict):
        gruende.append(f'der Wächter meldet keinen Standortzustand der Stufe {stufe} '
                       f'(kein {WAECHTERSTATUS})')
        return kopf + 'kein Status'
    phase = status.get('phase')
    if not isinstance(phase, str) or not phase:
        gruende.append(f'der Wächter meldet keinen Standortzustand der Stufe {stufe} '
                       f'({WAECHTERSTATUS} ohne phase)')
        return kopf + f'Status ohne Standortzustand der Stufe {stufe}'
    ablauf = status.get('relocalization')
    if suchen and not isinstance(ablauf, dict):
        gruende.append(f'der Wächter meldet keinen Wiederfinden-Ablauf der Stufe {stufe} '
                       f'({WAECHTERSTATUS} ohne relocalization)')
        return kopf + (f'Phase {kurz(phase, 20)}, Status ohne Wiederfinden-Ablauf der Stufe '
                       f'{stufe}')
    teile = [f'Phase {kurz(phase, 20)}']
    probe = status.get('pose_check')
    art = probe.get('kind') if isinstance(probe, dict) else None
    if isinstance(art, str) and art:
        teile.append(f'Art der Freigabe {kurz(art, 20)}')
    verlust = status.get('loss')
    grund = verlust.get('reason') if isinstance(verlust, dict) else None
    if suchen:
        text = ablauf.get('reason')
        if isinstance(text, str) and text:      # der Text des Ablaufs sagt mehr
            grund = text
    if phase != 'localized' and isinstance(grund, str) and grund:
        teile.append(kurz(grund, 240 if suchen else 100))
    if suchen:
        fall, gescheitert, hoechstens = (ablauf.get('episode'), ablauf.get('failed_orders'),
                                         ablauf.get('orders_max'))
        if _ganzzahl(fall):
            teile.append(f'Fall {fall}')
        if _ganzzahl(gescheitert) and _ganzzahl(hoechstens):
            teile.append(f'gescheiterte Suchaufträge {gescheitert} von {hoechstens}')
        fehler = ablauf.get('error')
        if isinstance(fehler, str) and fehler:
            teile.append(f'Ablauf nicht auswertbar: {kurz(fehler, 80)}')
        if stufe == 'selbst':
            if phase in WAECHTER_SELBST_RAT:
                teile.append(WAECHTER_SELBST_RAT[phase])
        elif phase == 'looking_around' and stufe == 'umsehen' and heck:
            teile.append(WAECHTER_UMSEHEN_HECK_RAT)
        elif phase in WAECHTER_SUCHEN_RAT and (phase != 'looking_around'
                                               or stufe == 'umsehen'):
            teile.append(WAECHTER_SUCHEN_RAT[phase])
    elif phase == 'lost':
        teile.append(WAECHTER_VERLOREN_RAT)
    schatten = status.get('unbidden_motion')
    if isinstance(schatten, dict):
        scharf = schatten.get('affects_release') is True
        anzahl = schatten.get('movements')
        if _ganzzahl(anzahl):
            if scharf:
                text = ('Bewegung ohne Befehl (entzieht die Freigabe, Zusatz bewegung_scharf; '
                        + ('dann neue Suche nach Stillstand' if suchen
                           else 'dann gesperrt bis zum Neustart') + ')')
            elif suchen:
                text = 'Bewegung ohne Befehl (entzieht nie die Freigabe, beginnt einen neuen Fall)'
            else:
                text = 'Bewegung ohne Befehl (nur Schatten)'
            teile.append(text + f': {anzahl} erkannt')
        if scharf != bewegung_scharf:
            gruende.append(
                'der Wächter meldet Bewegung ohne Befehl '
                + ('mit Entzug der Freigabe (affects_release true), verlangt ist der Zusatz '
                   'bewegung_scharf nicht' if scharf else
                   'nur als Schatten (affects_release nicht true), verlangt ist der Zusatz '
                   'bewegung_scharf'))
    elif bewegung_scharf:
        gruende.append('der Wächter meldet keinen Block unbidden_motion, verlangt ist der Zusatz '
                       'bewegung_scharf')
    return kopf + ', '.join(teile)


def _waechter_zaehler(b: dict, zeilen: list, hinweise: Optional[list]) -> None:
    """Stufe suchen: Zeilen des Wächters in der Ausgabe des Starts (WAECHTER_ZAEHLER).

    Eine Zeile, nie ein Grund (ob frei, entscheidet /localization/ready). Eine
    nicht geleerte lokale Kostenkarte ist ein Hinweis: Alte Marken können
    einen Halt ohne Laserpunkt auslösen (K-6k, Fahrt 13); die Freigabe und
    jeder Halt bleiben davon unberührt.
    """
    zaehler = _ausgabe_waechter(b)
    if zaehler is None:
        zeilen.append(WAECHTER_ZAEHLER_KOPF + 'nicht lesbar (keine lesbare Ausgabe des Starts)')
        return
    zeilen.append(WAECHTER_ZAEHLER_KOPF
                  + f'Freigabe entzogen {zaehler["freigabe_entzogen"]}, '
                  f'Suchaufträge {zaehler["suchauftraege"]}, '
                  f'wiedergefunden {zaehler["wiedergefunden"]}, '
                  f'braucht Hilfe {zaehler["braucht_hilfe"]}; lokale Kostenkarte geleert '
                  f'{zaehler["kostenkarte_geleert"]}, nicht geleert '
                  f'{zaehler["kostenkarte_nicht_geleert"]}')
    if zaehler['kostenkarte_nicht_geleert']:
        (zeilen if hinweise is None else hinweise).append(
            f'HINWEIS: lokale Kostenkarte {zaehler["kostenkarte_nicht_geleert"]}-mal nicht '
            'geleert (Wächter, Stufe suchen) – alte Marken der Kostenkarte können einen Halt '
            'ohne Laserpunkt auslösen; Freigabe und Halt bleiben davon unberührt')


def _wiederfinden_stufe(b: dict, stufe: str, zeilen: list, gruende: list,
                        hinweise: Optional[list] = None, mit_antrieb: bool = False,
                        bewegung_scharf: bool = False, heck: bool = False) -> None:
    """Laufende Einstellung des Pakets Wiederfinden gegen die verlangte Stufe.

    ``b``: wiederfinden_schalter ({(Knoten, Name): Wert, NICHT_DEKLARIERT
    oder None}; fehlt ein Paar, kam keine Antwort; fehlt der Schlüssel, wurde
    nicht gefragt), endpunkte (Sender der WIEDERFINDEN_QUELLEN, Empfänger der
    WIEDERFINDEN_EMPFAENGER außer /cmd_vel*, die prüft _fahrbefehle),
    lagepruefung und lagepruefung_alter_s (letzte Probe, ab beobachten),
    lok_status (Wächter, ab pruefen), glaetter_protokoll (Zeilen des Wächters
    in der Ausgabe des Starts, mit suchen: _waechter_zaehler). Höher,
    niedriger, gemischt oder nicht lesbar ist je ein Grund. Mit aus und
    passender Einstellung keine Zeile
    (wie vor dem Paket); fehlt der Schlüssel ganz, ist das nur mit aus
    unauffällig. Mit aus ist ein nicht lesbarer Schalter (keine Antwort
    binnen der Frist, etwa solange der einsträngige Lokalisierer sucht, oder
    kein Wahrheitswert) nur ein Hinweis in ``hinweise`` (ohne: in
    ``zeilen``): Vor dem Paket fragte das Werkzeug diese Knoten nie danach,
    eine höhere Stufe zeigen Sender und Empfänger (WIEDERFINDEN_BELEG); nur
    true bleibt dort ein Grund. ``mit_antrieb``: Antrieb verlangt oder im
    Netz; mit einer Stufe aus WIEDERFINDEN_NUR_OHNE_ANTRIEB ein Grund.
    ``bewegung_scharf``: Zusatz verlangt (_zusatz_bewegung_scharf).
    """
    rang = wiederfinden_rang(stufe)
    if mit_antrieb and stufe in WIEDERFINDEN_NUR_OHNE_ANTRIEB:
        gruende.append(WIEDERFINDEN_OHNE_ANTRIEB_GRUND)
    schalter = b.get('wiederfinden_schalter')
    abweichend = []
    if not isinstance(schalter, dict):
        if stufe != 'aus':
            abweichend.append('Schalter nicht abgefragt')
        schalter = None
    else:
        for knoten, name, ab in stufenschalter(stufe):
            an = rang >= wiederfinden_rang(ab)
            wert = schalter.get((knoten, name))
            if stufe == 'aus' and wert is not True and not _schalter_passt(wert, an):
                (zeilen if hinweise is None else hinweise).append(
                    f'HINWEIS: Wiederfinden-Schalter {knoten} {name} {_schalter_text(wert)} '
                    f'– mit Stufe aus kein Grund (geprüft: {WIEDERFINDEN_BELEG[knoten]})')
                continue
            if not _schalter_passt(wert, an):
                soll = 'true' if an else 'nicht deklariert oder false'
                abweichend.append(f'{knoten} {name} {_schalter_text(wert)} statt {soll}'
                                  + (' (Stand vor dem Paket? neu bauen)'
                                     if an and wert is NICHT_DEKLARIERT else ''))
        for knoten, name, soll, ab in WIEDERFINDEN_WERTE:
            wert = schalter.get((knoten, name))
            if rang >= wiederfinden_rang(ab) and not _wert_gleich(wert, soll):
                abweichend.append(f'{knoten} {name} {_wert_text(wert)} statt {soll}')
    if abweichend:
        laufend = None if schalter is None else laufende_wiederfinden_stufe(schalter)
        zeilen.append('Wiederfinden-Stufe: NICHT wie verlangt – ' + '; '.join(abweichend))
        gruende.append(f'verlangt Wiederfinden-Stufe {stufe}, es läuft '
                       + (f'Stufe {laufend}' if laufend else
                          'eine gemischte oder nicht lesbare Einstellung')
                       + ': ' + '; '.join(abweichend))
    endpunkte = b.get('endpunkte') or {}
    falsche_quellen = set()
    for thema, (sender_soll, ab) in WIEDERFINDEN_QUELLEN.items():
        soll = [sender_soll] if rang >= wiederfinden_rang(ab) else []
        sender = sorted(endpunkte.get(thema, ([], []))[0])
        if sender != soll:
            falsche_quellen.add(thema)
            gruende.append(f'{thema} sollte ' + (f'genau {sender_soll}' if soll else
                                                 f'niemand (Stufe {stufe})')
                           + f' senden, senden: {liste(sender)}')
    # Knoten des Pakets: genau ab ihrer Stufe (auch ohne Antrieb ein Grund)
    if 'knoten' in b:
        laufend = list(b.get('knoten') or [])
        for knoten, ab in WIEDERFINDEN_KNOTEN.items():
            an = rang >= wiederfinden_rang(ab)
            if (knoten in laufend) != an:
                gruende.append(
                    f'{knoten} läuft nicht, verlangt ist Stufe {stufe} (der Knoten gehört '
                    f'dazu)' if an else
                    f'{knoten} läuft, verlangt ist Stufe {stufe} (der Knoten gehört zu Stufe '
                    f'{ab})')
    for thema, (empfaenger_soll, ab) in WIEDERFINDEN_EMPFAENGER.items():
        if thema.startswith(FAHRBEFEHL_PRAEFIX):
            continue                         # Fahrbefehlskette: _fahrbefehle
        an = rang >= wiederfinden_rang(ab)
        if (empfaenger_soll in endpunkte.get(thema, ([], []))[1]) != an:
            gruende.append(f'{empfaenger_soll} sollte {thema} '
                           + ('empfangen' if an else f'nicht empfangen (Stufe {stufe})')
                           + (', empfängt es nicht' if an else ', empfängt es'))
    if stufe == 'aus':
        if bewegung_scharf:
            gruende.append(BEWEGUNG_SCHARF_GRUND)
        if heck:
            gruende.append(HECK_GRUND)
        return
    if stufe == 'selbst' and not heck:
        gruende.append(SELBST_GRUND)
    if not abweichend:
        zeilen.append(f'Wiederfinden-Stufe: {stufe} wie verlangt ('
                      + ', '.join([f'{k} {n} true' for k, n, ab in WIEDERFINDEN_SCHALTER
                                   if rang >= wiederfinden_rang(ab)]
                                  + [f'{k} {n} {soll}' for k, n, soll, ab in WIEDERFINDEN_WERTE
                                     if rang >= wiederfinden_rang(ab)])
                      + f'; {WIEDERFINDEN_WIRKUNG[stufe]})')
    _zusatz_bewegung_scharf(schalter, stufe, bewegung_scharf, zeilen, gruende, hinweise)
    if stufe not in HECK_STUFEN and heck:
        gruende.append(HECK_GRUND)
    if LAGEPRUEFUNG not in falsche_quellen:
        zeilen.append(_lagepruefung_zeile(b, stufe))
    if rang >= wiederfinden_rang('pruefen'):
        zeilen.append(_waechter_zeile(b, gruende, stufe, bewegung_scharf, heck))
    if rang >= wiederfinden_rang('suchen'):
        _waechter_zaehler(b, zeilen, hinweise)
    if rang >= wiederfinden_rang('umsehen'):
        zeilen.append(_umsehen_zeile(b, gruende, heck, stufe))


def _umsehen_zeile(b: dict, gruende: list, heck: bool = False, stufe: str = 'umsehen') -> str:
    """Ab Stufe umsehen: Block look_around im Status des Wächters (ohne Lage).

    Fenster-Nummer (0 = keins), Schritte in diesem Verlust und der Status des
    Umsehen-Knotens, wie ihn der Wächter liest (frisch, Zustand, letztes
    Ergebnis mit Grund, NOT-AUS gemerkt). Ein Grund nur, wenn der Block fehlt
    (dann läuft der Wächter der Stufe umsehen nicht) oder der Knoten sich
    beim Wächter nicht frisch meldet (dann öffnet er kein Fenster, und mit
    umsehen läuft nicht, was verlangt ist). Ein abgelehntes Fenster ist kein
    Grund: Ohne --heck-bestaetigt (``heck``) ist das der Normalfall.
    """
    status = b.get('lok_status')
    kopf = UMSEHEN_KOPF_SELBST if stufe == 'selbst' else UMSEHEN_KOPF
    block = status.get('look_around') if isinstance(status, dict) else None
    if not isinstance(block, dict):
        gruende.append(f'der Wächter meldet keinen Block look_around der Stufe {stufe} '
                       f'({WAECHTERSTATUS} ohne look_around)')
        return kopf + 'Status ohne Umsehen-Block'
    teile = []
    fenster = block.get('window')
    teile.append(f'Fenster {fenster}' if _ganzzahl(fenster) and fenster > 0 else 'kein Fenster')
    schritte, hoechstens = block.get('steps_used'), block.get('steps_max')
    if _ganzzahl(schritte) and _ganzzahl(hoechstens):
        # Mit selbst zählt das Kontingent über Verluste hinweg (STEPS_REFILL_S)
        teile.append(f'Schritte {schritte} von {hoechstens} '
                     + ('(neue erst nach 30 s mit bestätigtem Standort)' if stufe == 'selbst'
                        else 'in diesem Verlust'))
    knoten = block.get('node')
    knoten = knoten if isinstance(knoten, dict) else {}
    if knoten.get('fresh') is not True:
        fehler = knoten.get('error')
        gruende.append(f'der Umsehen-Knoten ({UMSEHEN_KNOTEN}) meldet sich beim Wächter nicht '
                       'frisch' + (f' ({kurz(fehler, 80)})' if isinstance(fehler, str) and fehler
                                   else '') + f': mit Stufe {stufe} öffnet der Wächter dann kein '
                       'Fenster')
        teile.append('Umsehen-Knoten meldet sich nicht')
    else:
        zustand = knoten.get('state')
        teile.append('Umsehen-Knoten ' + (kurz(zustand, 20) if isinstance(zustand, str)
                                          and zustand else 'bereit'))
        ergebnis = knoten.get('result')
        if isinstance(ergebnis, str) and ergebnis:
            text = f'zuletzt {kurz(ergebnis, 20)} (Fenster {knoten.get("window")}'
            grund = knoten.get('reason')
            if isinstance(grund, str) and grund:
                text += f': {kurz(grund, 80)}'
            teile.append(text + ')')
        if knoten.get('estop_latched') is True:
            teile.append('NOT-AUS gemerkt (kein Umsehen bis zum nächsten Raumauftrag)'
                         if stufe == 'selbst' else
                         'NOT-AUS in diesem Verlust gemerkt (kein Umsehen bis zur Freigabe)')
    teile.append(UMSEHEN_OHNE_HECK if not heck else
                 UMSEHEN_SELBST if stufe == 'selbst' else UMSEHEN_MIT_HECK)
    return kopf + ', '.join(teile)


def _zusatz_heck(schalter: Optional[dict], stufe: str, verlangt: bool, zeilen: list,
                 gruende: list, hinweise: Optional[list]) -> None:
    """Zusatz heck_bestaetigt: Schalter des Fahrtors und (mit umsehen) des Umsehen-Knotens.

    ``schalter``: wiederfinden_schalter (einzeln gefragt: HECK_SCHALTER_TOR
    immer, HECK_SCHALTER_KNOTEN mit umsehen). Verlangt: genau true (Soll des
    Fahrtors mit TOR_HECK_SOLL), sonst ein Grund (auch nicht lesbar oder
    nicht abgefragt). Nicht verlangt: nicht deklariert oder false; true ist
    ein Grund (es läuft mehr als verlangt: Amadeus dürfte trotz nie
    gesehenem Heck drehen), nicht lesbar nur ein Hinweis; nicht abgefragt
    keine Zeile, wie vorher.
    """
    paare = [HECK_SCHALTER_TOR] + ([HECK_SCHALTER_KNOTEN] if stufe in HECK_STUFEN else [])
    schalter = schalter if isinstance(schalter, dict) else {}
    abweichend = []
    for paar in paare:
        knoten, name = paar
        if paar not in schalter:
            if verlangt:
                abweichend.append(f'{knoten} {name} nicht abgefragt')
            continue
        wert = schalter[paar]
        an = TOR_HECK_SOLL.get(name, True) if verlangt else False
        if _schalter_passt(wert, an):
            continue
        if not verlangt and wert is not True:
            (zeilen if hinweise is None else hinweise).append(
                f'HINWEIS: Wiederfinden-Zusatz {knoten} {name} {_schalter_text(wert)} – ohne '
                '--heck-bestaetigt kein Grund (nur true ließe das Drehen trotz nie gesehenem '
                'Heck zu)')
            continue
        soll = 'true' if verlangt else 'nicht deklariert oder false'
        abweichend.append(f'{knoten} {name} {_schalter_text(wert)} statt {soll}' + (
            ' (Stand vor dem Paket? neu bauen)' if verlangt and wert is NICHT_DEKLARIERT
            else ''))
    if abweichend:
        zeilen.append('Wiederfinden-Zusatz heck_bestaetigt: NICHT wie verlangt – '
                      + '; '.join(abweichend))
        gruende.append(('verlangt Zusatz heck_bestaetigt, es läuft ohne ihn: ' if verlangt else
                        'Zusatz heck_bestaetigt läuft, verlangt ist er nicht: ')
                       + '; '.join(abweichend))
    elif verlangt:
        zeilen.append('Wiederfinden-Zusatz heck_bestaetigt wie verlangt ('
                      + ', '.join(f'{k} {n} true' for k, n in paare)
                      + f'; {HECK_WIRKUNG})')


def startschalter_paare(weiterfahren: bool, antrieb: bool, sensorheilung: bool) -> list:
    """Einzeln gefragte Schalter aus KONZEPT 10.42: (Knoten, Name).

    Die Schalter selbst immer (true ohne die Option ist ein Grund), den des
    Antriebs nur, wenn base_hardware im Netz ist (``antrieb``; ein Knoten, der
    nicht läuft, ließe die Prüfung bis zur Frist warten), die übrigen Werte nur
    mit ihrer Option.
    """
    alle = list(SENSORHEILUNG_SCHALTER) + ([SENSORHEILUNG_ANTRIEB] if antrieb else [])
    alle += list(SENSORHEILUNG_WERTE) if antrieb and sensorheilung else []
    alle += list(WEITERFAHREN_SCHALTER) + (list(WEITERFAHREN_WERTE) if weiterfahren else [])
    return [(knoten, name) for knoten, name, _soll in alle]


def _startschalter(b: dict, name: str, soll_werte: Sequence, verlangt: bool, wirkung: str,
                   option: str, zeilen: list, gruende: list, hinweise: list) -> None:
    """Ein Startschalter (sensorheilung, weiterfahren) gegen das Verlangte.

    ``b['startschalter']``: {(Knoten, Name): Wert, NICHT_DEKLARIERT oder None};
    fehlt ein Paar, kam keine Antwort oder es wurde nicht gefragt. Verlangt: genau
    die Werte, sonst ein Grund. Nicht verlangt: nicht deklariert oder false (true
    ein Grund, nicht lesbar ein Hinweis, nicht gefragt keine Zeile).
    """
    werte = b.get('startschalter')
    werte = werte if isinstance(werte, dict) else {}
    abweichend = []
    for knoten, parameter, soll in soll_werte:
        paar = (knoten, parameter)
        if verlangt:
            if paar not in werte:
                abweichend.append(f'{knoten} {parameter} nicht lesbar (keine Antwort)')
            elif not _wert_gleich(werte[paar], soll):
                abweichend.append(
                    f'{knoten} {parameter} {_wert_text(werte[paar])} statt '
                    + (str(soll).lower() if isinstance(soll, bool) else str(soll))
                    + (' (Stand davor? neu bauen)' if werte[paar] is NICHT_DEKLARIERT else ''))
        elif paar in werte and not _schalter_passt(werte[paar], False):
            if werte[paar] is True:
                abweichend.append(f'{knoten} {parameter} true statt nicht deklariert oder false')
            else:
                hinweise.append(f'HINWEIS: {name}: {knoten} {parameter} '
                                f'{_schalter_text(werte[paar])} – ohne {option} kein Grund')
    if abweichend:
        zeilen.append(f'{name}: NICHT wie verlangt – ' + '; '.join(abweichend))
        gruende.append((f'verlangt {option}, es läuft ohne: ' if verlangt else
                        f'{name} läuft, verlangt ist {option} nicht: ') + '; '.join(abweichend))
    elif verlangt:
        zeilen.append(f'{name}: an wie verlangt ('
                      + ', '.join(f'{k} {n} ' + (str(w).lower() if isinstance(w, bool) else str(w))
                                  for k, n, w in soll_werte) + f'; {wirkung})')


def _zusatz_bewegung_scharf(schalter: Optional[dict], stufe: str, verlangt: bool, zeilen: list,
                            gruende: list, hinweise: Optional[list]) -> None:
    """Zusatz bewegung_scharf: unbidden_motion_loss des Wächters gegen das Verlangte.

    Nur mit den Stufen aus BEWEGUNG_SCHARF_STUFEN gefragt. Verlangt: genau true,
    sonst ein Grund (auch nicht lesbar oder nicht abgefragt). Nicht verlangt:
    nicht deklariert oder false; true ist ein Grund (es läuft mehr als verlangt),
    nicht lesbar nur ein Hinweis (der Zusatz entzöge die Freigabe nur
    zusätzlich); nicht abgefragt (kein Eintrag) keine Zeile, wie vorher.
    """
    if stufe not in BEWEGUNG_SCHARF_STUFEN:
        if verlangt:
            gruende.append(BEWEGUNG_SCHARF_GRUND)
        return
    knoten, name = BEWEGUNG_SCHARF_SCHALTER
    if not isinstance(schalter, dict) or BEWEGUNG_SCHARF_SCHALTER not in schalter:
        if verlangt:
            zeilen.append('Wiederfinden-Zusatz bewegung_scharf: NICHT wie verlangt – Schalter '
                          'nicht abgefragt')
            gruende.append(f'verlangt Zusatz bewegung_scharf: {knoten} {name} nicht abgefragt')
        return
    wert = schalter[BEWEGUNG_SCHARF_SCHALTER]
    if _schalter_passt(wert, verlangt):
        if verlangt:
            zeilen.append(f'Wiederfinden-Zusatz bewegung_scharf wie verlangt ({knoten} {name} '
                          f'true; {BEWEGUNG_SCHARF_WIRKUNG})')
        return
    if not verlangt and wert is not True:
        (zeilen if hinweise is None else hinweise).append(
            f'HINWEIS: Wiederfinden-Zusatz {knoten} {name} {_schalter_text(wert)} – ohne '
            '--bewegung-scharf kein Grund (er entzöge die Freigabe nur zusätzlich)')
        return
    soll = 'true' if verlangt else 'nicht deklariert oder false'
    abweichung = f'{knoten} {name} {_schalter_text(wert)} statt {soll}' + (
        ' (Stand vor dem Paket? neu bauen)' if verlangt and wert is NICHT_DEKLARIERT else '')
    zeilen.append('Wiederfinden-Zusatz bewegung_scharf: NICHT wie verlangt – ' + abweichung)
    gruende.append(('verlangt Zusatz bewegung_scharf, es läuft ohne ihn: ' if verlangt else
                    'Zusatz bewegung_scharf läuft, verlangt ist er nicht: ') + abweichung)


def _position(b: dict, zeilen: list, gruende: list) -> None:
    sekunden = max(float(b.get('sekunden') or 0.0), 1e-9)
    rate = int(b.get('pose_anzahl') or 0) / sekunden
    alter = b.get('pose_alter_s')
    zeilen.append(f'Position für die App (/robot_map_manager/robot_pose): {zahl(rate, 1)} je '
                  f'Sekunde, zuletzt {vor(alter)}')
    if alter is None or alter > POSE_ALTER_S:
        gruende.append('Position für die App fehlt oder ist alt')


def _bindungen(b: dict):
    """(Kartenspeicher-Bindung, Raumspeicher-Bindung, Texte, warum nicht)."""
    teile = []
    karte_b = raum_b = None
    for schluessel, alter_schluessel, dekodieren, name in (
            ('kartenstatus', 'kartenstatus_alter_s', decode_map_manager_binding, 'Kartenspeicher'),
            ('raumstatus', 'raumstatus_alter_s', decode_semantic_binding, 'Raumspeicher')):
        text, alter = b.get(schluessel), b.get(alter_schluessel)
        if text is None or alter is None:
            teile.append(f'{name} meldet nichts')
            continue
        bindung, fehler = dekodieren(text)
        if fehler:
            teile.append(f'{name}: {kurz(fehler, 100)}')
        elif alter > STATUS_ALTER_S:
            teile.append(f'{name}: Meldung zu alt ({zahl(alter, 1)} s)')
        elif name == 'Kartenspeicher':
            karte_b = bindung
        else:
            raum_b = bindung
    return karte_b, raum_b, teile


def _bindung(b: dict, zeilen: list, gruende: list) -> Optional[str]:
    """Karte und Räume gebunden? -> Fingerabdruck der gebundenen Karte oder None."""
    karte_b, raum_b, teile = _bindungen(b)
    if karte_b is not None and raum_b is not None and karte_b == raum_b:
        zeilen.append(f'Karte und Räume: gebunden (Fingerabdruck {karte_b.fingerprint[:12]}, '
                      'Kartenspeicher und Raumspeicher gleich)')
        karte = b.get('karte')
        if isinstance(karte, dict):
            abdruck = karte.get('fingerprint')
            if abdruck is None:
                gruende.append('Fingerabdruck der empfangenen Karte /map nicht berechenbar')
            elif abdruck != karte_b.fingerprint:
                gruende.append('die empfangene Karte /map ist nicht die gebundene Karte')
        return karte_b.fingerprint
    if karte_b is not None and raum_b is not None:
        teile.append('Kartenspeicher und Raumspeicher nennen verschiedene Karten')
    zeilen.append('Karte und Räume: NICHT gebunden (' + '; '.join(teile) + ')')
    gruende.append('Karte und Räume nicht gebunden')
    return None


def bindung_anstossen_noetig(b: dict) -> bool:
    """True, wenn nur die Bindung des Raumspeichers an die Karte fehlt.

    Der Kartenspeicher meldet frisch genau eine Karte; der Raumspeicher meldet
    frisch, ist aber nicht an sie gebunden (z. B. map_unconfirmed). Dann hilft
    eine Anfrage „list“ an den Kartenspeicher (wie die App beim Öffnen).
    """
    karte_b, raum_b, _ = _bindungen(b)
    if karte_b is None or (raum_b is not None and raum_b == karte_b):
        return False
    text, alter = b.get('raumstatus'), b.get('raumstatus_alter_s')
    if text is None or alter is None or alter > STATUS_ALTER_S:
        return False
    try:
        status = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return False
    return isinstance(status, dict) and isinstance(status.get('semantic_map'), dict)


def _startplatz(b: dict, zeilen: list, gruende: list) -> None:
    """Freiraum am Startplatz auf der Karte (Lage nur gerechnet, nie ausgegeben)."""
    karte, lage = b.get('karte'), b.get('lage')
    if not (isinstance(lage, (tuple, list)) and len(lage) == 3):
        zeilen.append('Startplatz: keine Position (/robot_map_manager/robot_pose)')
        gruende.append('Freiraum am Startplatz nicht prüfbar (keine Position)')
        return
    rahmen = lage[0]
    try:
        x, y = float(lage[1]), float(lage[2])
    except (TypeError, ValueError):
        x = y = math.nan
    if rahmen != 'map' or not (math.isfinite(x) and math.isfinite(y)):
        zeilen.append('Startplatz: Position nicht im Rahmen map oder ungültig')
        gruende.append('Freiraum am Startplatz nicht prüfbar (Position nicht im Rahmen map)')
        return
    if not isinstance(karte, dict):
        zeilen.append('Startplatz: keine Karte /map')
        gruende.append('Freiraum am Startplatz nicht prüfbar (keine Karte /map)')
        return
    frei = freiraum_m(karte, x, y)
    if frei is None:
        zeilen.append('Startplatz: außerhalb der Karte /map')
        gruende.append('der Startplatz liegt außerhalb der Karte /map')
        return
    genug = startplatz_genug(frei)
    zeile = f'Startplatz: Freiraum auf der Karte {zahl(frei)} m – ' + ('genug' if genug
                                                                    else 'zu eng')
    if genug and not freiraum_genug(frei):
        zeile += (f' (Grenze {zahl(STARTPLATZ_FREIRAUM_M)} m; unter {zahl(FREIRAUM_M)} m kann '
                  'der Kollisionsmonitor das Drehen auf der Stelle sperren)')
    zeilen.append(zeile)
    if not genug:
        gruende.append(f'Startplatz zu eng (Freiraum {zahl(frei)} m auf der Karte, mindestens '
                       f'{zahl(STARTPLATZ_FREIRAUM_M)} m) – Amadeus steht auf der Karte fast '
                       'an einem Hindernis; Start beenden, Amadeus freier stellen, neu starten')


def _notaus(b: dict, zeilen: list, gruende: list) -> None:
    endpunkte = b.get('endpunkte') or {}
    sender, empfaenger = endpunkte.get(NOTAUS, ([], []))
    _, anfrage_empfaenger = endpunkte.get(NOTAUS_ANFORDERUNG, ([], []))
    wert, alter = b.get('estop'), b.get('estop_alter_s')
    zustand = 'AKTIV (Halt)' if wert is True else ('frei' if wert is False else 'unbekannt')
    zeilen.append(f'NOT-AUS ({NOTAUS}): {zustand}, zuletzt {vor(alter)}; Sender '
                  f'{liste(sorted(sender))}; Empfänger {liste(sorted(set(empfaenger)))}; '
                  f'Anforderung der App an {liste(sorted(set(anfrage_empfaenger)))}')
    if wert is None or alter is None or alter > ALTER_S:
        gruende.append('NOT-AUS-Zustand fehlt oder ist alt (safety_monitor?)')
    elif wert:
        gruende.append('NOT-AUS aktiv')
    if sorted(sender) != ['safety_monitor']:
        gruende.append('den NOT-AUS sollte genau safety_monitor senden, senden: '
                       + liste(sorted(sender)))
    for name in ('cmd_vel_mission_gate', 'mission_manager'):
        if name not in empfaenger:
            gruende.append(f'{name} empfängt den NOT-AUS nicht')
    if 'safety_monitor' not in anfrage_empfaenger:
        gruende.append('safety_monitor empfängt die NOT-AUS-Anforderung der App nicht')


def _quellen(b: dict, zeilen: list, gruende: list, freikommen: bool = False,
             annaeherung: bool = False) -> None:
    """Genau ein Absender je Status- und Sensorthema (wie beim NOT-AUS); auch Werkzeuge zählen.

    Paket Freikommen: mit dem Schalter dazu FREIKOMMEN_QUELLEN (Stand des
    Fahrtors und des Knotens); ohne ihn darf dort niemand senden. Mit beiden
    Paketen dazu ZURUECK_QUELLEN (Kontur für den Kollisionsmonitor): Ein
    zweiter Absender könnte ihm eine kleinere unterschieben.
    """
    endpunkte = b.get('endpunkte') or {}
    falsch = []
    quellen = dict(STATUS_QUELLEN, **(FREIKOMMEN_QUELLEN if freikommen else {}))
    if freikommen and annaeherung:
        quellen.update(ZURUECK_QUELLEN)
    for thema, soll in quellen.items():
        sender = sorted(endpunkte.get(thema, ([], []))[0])
        if sender != [soll]:
            falsch.append(thema)
            gruende.append(f'{thema} sollte genau {soll} senden, senden: {liste(sender)}')
    if freikommen and annaeherung:
        for thema, knoten in ZURUECK_LESER.items():
            if knoten not in endpunkte.get(thema, ([], []))[1]:
                falsch.append(thema)
                gruende.append(f'{thema} sollte {knoten} empfangen, empfangen: '
                               f'{liste(sorted(endpunkte.get(thema, ([], []))[1]))}')
    if not freikommen:
        for thema in FREIKOMMEN_QUELLEN:
            sender = sorted(endpunkte.get(thema, ([], []))[0])
            if sender:
                falsch.append(thema)
                gruende.append(f'{thema} sendet, Freikommen ist nicht verlangt: '
                               f'{liste(sender)}')
    zeilen.append(f'Absender der {len(quellen)} Status- und Sensorthemen (/map, '
                  '/scan_normiert, /odom, Wiederfinden, Position, Karten- und Raumspeicher, '
                  'HWT-Prüfung, Missionsstatus' + (', Stand von Fahrtor und Knoten des '
                                                   'Freikommens' if freikommen else '')
                  + (', Kontur für den und vom Kollisionsmonitor, Erlaubnis zum Zurücksetzen'
                     if freikommen and annaeherung else '')
                  + '): '
                  + ('je genau der vorgesehene' if not falsch else 'FALSCH bei '
                     + ', '.join(falsch)))


def _app(b: dict, zeilen: list, gruende: list) -> None:
    knoten = list(b.get('knoten') or [])
    if APP_KNOTEN not in knoten:
        zeilen.append('Verbindung zur App: läuft nicht')
        gruende.append('Verbindung zur App läuft nicht (der NOT-AUS der App wirkt nicht)')
        return
    p = b.get('app_parameter') or {}
    senden = glob_liste(p.get('topics_pub_glob'))
    lesen = glob_liste(p.get('topics_sub_glob'))
    alt = [] if p.get('topics_glob') == '' else glob_liste(p.get('topics_glob'))
    dienste = glob_liste(p.get('services_glob'))
    aktionen = glob_liste(p.get('actions_glob'))
    if senden is None or lesen is None or alt is None or dienste is None or aktionen is None:
        zeilen.append('Verbindung zur App: läuft, Begrenzung nicht lesbar oder offen')
        gruende.append('Begrenzung der App-Verbindung nicht nachweisbar (topics_pub_glob, '
                       'topics_sub_glob, topics_glob, services_glob, actions_glob)')
        return
    # rosbridge vereinigt topics_glob mit beiden Listen
    senden, lesen = senden + alt, lesen + alt
    platz = sorted(set(platzhalter(senden + lesen + dienste + aktionen)))
    fahren = [t for t in senden if t.startswith(FAHRBEFEHL_PRAEFIX) or t == '/joy']
    aktionen = [a for a in aktionen if a != APP_KEINE_AKTION]
    genau = []
    for art, ist, schluessel in (('senden', senden, 'app_soll'),
                                 ('lesen', lesen, 'app_soll_lesen')):
        soll, soll_fehler = b.get(schluessel) or (None, 'nicht gelesen')
        wort = 'Sendeliste' if art == 'senden' else 'Leseliste'
        if soll is None:
            gruende.append(f'{wort} der App nicht prüfbar (app_dienste.launch.py: '
                           f'{kurz(soll_fehler, 80)})')
            continue
        fehlt = [t for t in soll if t not in ist]
        extra = sorted({t for t in ist if t not in soll})
        doppelt = sorted({t for t in ist if ist.count(t) > 1})
        if fehlt:
            folge = (' – ohne /safety/estop ist der NOT-AUS der App nicht bedienbar'
                     if any(t in fehlt for t in APP_MUSS_LESEN) else ' (app_modus raumfahrt?)')
            gruende.append(f'die App darf nicht {art}: ' + ', '.join(fehlt) + folge)
        if extra:
            gruende.append(f'die App darf mehr {art} als vorgesehen: ' + ', '.join(extra))
        if doppelt:
            gruende.append(f'{wort} der App nennt Themen doppelt: ' + ', '.join(doppelt))
        if sorted(ist) == sorted(soll):
            genau.append(('sendet' if art == 'senden' else 'liest')
                         + f' genau die {len(soll)} vorgesehenen Themen')
    zeilen.append('Verbindung zur App: läuft, begrenzt; '
                  + (', '.join(genau) + ' (mit NOT-AUS und Raumauftrag)' if len(genau) == 2
                     else 'Listen NICHT wie vorgesehen')
                  + ('' if dienste or aktionen else '; keine Dienste, keine Aktionen'))
    if platz:
        gruende.append('Platzhalter in der App-Verbindung: ' + ', '.join(platz))
    if fahren:
        gruende.append('die App-Verbindung lässt Fahrbefehle durch: ' + ', '.join(fahren))
    if dienste:
        gruende.append('die App darf Dienste rufen: ' + ', '.join(dienste))
    if aktionen:
        gruende.append('die App darf Aktionen senden: ' + ', '.join(aktionen))


def _monitor(b: dict, zeilen: list, gruende: list) -> tuple[list, int]:
    """Lebenszyklus und Einstellung des Kollisionsmonitors -> (Haltebereich, Grenze).

    Gezählt wird später mit dem Haltebereich, den der Monitor wirklich nutzt.
    """
    zustand = (b.get('lebenszyklus') or {}).get(MONITOR)
    polygon, grenze = list(HALTEBEREICH), HALT_AB_MEHR_ALS
    teile = [f'Zustand {zustand or "keine Antwort"}']
    if zustand != 'active':
        gruende.append(f'Kollisionsmonitor nicht aktiv ({zustand or "keine Antwort"})')
    p = b.get('monitor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Kollisionsmonitor: ' + ', '.join(teile) + ', Einstellung nicht lesbar')
        gruende.append('Einstellung des Kollisionsmonitors nicht lesbar')
        return polygon, grenze
    abweichung = []
    quellen = p.get('observation_sources')
    teile.append('Quellen ' + (', '.join(quellen) if isinstance(quellen, list) else '?'))
    if quellen != MONITOR_QUELLEN:
        abweichung.append('Kollisionsmonitor hört nicht genau auf den Laser '
                          f'(observation_sources {quellen})')
    if p.get('laser.topic') != MONITOR_LASERTHEMA:
        abweichung.append(f'Laserquelle des Kollisionsmonitors ist {p.get("laser.topic")} '
                          f'statt {MONITOR_LASERTHEMA}')
    for name, soll in MONITOR_SOLL.items():
        if p.get(name) != soll:
            abweichung.append(f'Kollisionsmonitor: {name} {kurz(p.get(name), 60)} statt '
                              f'{kurz(soll, 60)}')
    live = polygon_aus_parameter(p.get('StopVorne.points'))
    if live is None:
        abweichung.append('Haltebereich StopVorne nicht lesbar')
    elif len(live) != len(HALTEBEREICH) or any(
            abs(a - c) > 1e-6 or abs(bb - d) > 1e-6
            for (a, bb), (c, d) in zip(live, HALTEBEREICH)):
        abweichung.append('Haltebereich StopVorne weicht von kollisionsmonitor_raumfahrt.yaml ab')
        polygon = live
    max_punkte = p.get('StopVorne.max_points')
    if isinstance(max_punkte, int) and not isinstance(max_punkte, bool):
        grenze = max_punkte
        if max_punkte != HALT_AB_MEHR_ALS:
            abweichung.append(f'StopVorne.max_points {max_punkte} statt {HALT_AB_MEHR_ALS}')
    else:
        abweichung.append('StopVorne.max_points nicht lesbar')
    # Schalter: einzeln abgefragt; fehlt der Schlüssel, kam keine Antwort.
    schalter = b.get('monitor_schalter') or {}
    an, ohne = [], []
    for name, soll in MONITOR_SCHALTER.items():
        if name not in schalter:
            abweichung.append(f'Kollisionsmonitor: {name} nicht lesbar (keine Antwort)')
        elif schalter[name] is NICHT_DEKLARIERT:
            ohne.append(name)
        elif schalter[name] is soll:
            an.append(name)
        else:
            wert = schalter[name]
            text = (str(wert).lower() if isinstance(wert, bool) else
                    'nicht lesbar' if wert is None else f'„{kurz(wert, 40)}“')
            abweichung.append(
                f'Kollisionsmonitor: {name} {text} statt true – '
                + ('der Haltebereich hält nichts an' if name.startswith('StopVorne') else
                   'der Laser zählt nicht, nichts hält an'))
    if not abweichung:
        teile.append('Haltebereich wie vorgesehen, hält an (StopVorne), Kette cmd_vel_smoothed '
                     '-> cmd_vel')
        if an:
            teile.append('eingeschaltet: ' + ', '.join(an))
    zeilen.append('Kollisionsmonitor: ' + ', '.join(teile))
    if ohne:
        zeilen.append('Kollisionsmonitor: ' + ', '.join(ohne) + ' nicht deklariert (älteres Nav2 '
                      'ohne diesen Schalter: lässt sich nicht abschalten, gilt als an)')
    gruende.extend(abweichung)
    return polygon, grenze


def _monitor_annaeherung(b: dict, zeilen: list, gruende: list,
                         zurueck: bool = False) -> tuple[list, int]:
    """Wie _monitor, mit dem Paket Annäherung (ANNAEHERUNG_MONITOR_*) -> (Kontur, Grenze).

    Gezählt wird später in der gepolsterten Kontur (StopKontur, wie der Monitor sie
    nutzt); die Grenze ist ANNAEHERUNG_HALT_AB - 1: Die Annäherung hält schon ab
    max_points Punkten (Humble: >=), StopKontur erst ab mehr. ``zurueck``: beide
    Pakete zusammen, Kontur vom Knoten monitor_kontur und StopKontur nur bis zum
    Gehäuse (ZURUECK_MONITOR_SOLL, ZURUECK_STOPKONTUR); gezählt wird weiter in der
    gepolsterten Kontur, denn vorwärts prüft der Monitor gegen sie.
    """
    stopkontur = ZURUECK_STOPKONTUR if zurueck else ANNAEHERUNG_KONTUR
    datei = 'kollisionsmonitor_annaeherung' + ('_zurueck' if zurueck else '') + '.yaml'
    zustand = (b.get('lebenszyklus') or {}).get(MONITOR)
    polygon, grenze = list(ANNAEHERUNG_KONTUR), ANNAEHERUNG_HALT_AB - 1
    teile = [f'Zustand {zustand or "keine Antwort"}']
    if zustand != 'active':
        gruende.append(f'Kollisionsmonitor nicht aktiv ({zustand or "keine Antwort"})')
    p = b.get('monitor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Kollisionsmonitor: ' + ', '.join(teile) + ', Einstellung nicht lesbar')
        gruende.append('Einstellung des Kollisionsmonitors nicht lesbar')
        return polygon, grenze
    abweichung = []
    quellen = p.get('observation_sources')
    teile.append('Quellen ' + (', '.join(quellen) if isinstance(quellen, list) else '?'))
    if quellen != MONITOR_QUELLEN:
        abweichung.append('Kollisionsmonitor hört nicht genau auf den Laser '
                          f'(observation_sources {quellen})')
    if p.get('laser.topic') != MONITOR_LASERTHEMA:
        abweichung.append(f'Laserquelle des Kollisionsmonitors ist {p.get("laser.topic")} '
                          f'statt {MONITOR_LASERTHEMA}')
    for name, soll in {**ANNAEHERUNG_MONITOR_SOLL,
                       **(ZURUECK_MONITOR_SOLL if zurueck else {})}.items():
        if p.get(name) != soll:
            abweichung.append(f'Kollisionsmonitor: {name} {kurz(p.get(name), 60)} statt '
                              f'{kurz(soll, 60)}')
    live = polygon_aus_parameter(p.get('StopKontur.points'))
    if live is None:
        abweichung.append('Rückhalt StopKontur nicht lesbar')
    elif len(live) != len(stopkontur) or any(
            abs(a - c) > 1e-6 or abs(bb - d) > 1e-6
            for (a, bb), (c, d) in zip(live, stopkontur)):
        abweichung.append(f'Rückhalt StopKontur weicht von {datei} ab')
        polygon = live
    for name in ('Annaeherung.max_points', 'StopKontur.max_points'):
        wert = p.get(name)
        if not isinstance(wert, int) or isinstance(wert, bool):
            abweichung.append(f'{name} nicht lesbar')
        elif wert != ANNAEHERUNG_MAX_POINTS:
            abweichung.append(f'{name} {wert} statt {ANNAEHERUNG_MAX_POINTS}')
            if name.startswith('Annaeherung'):
                grenze = min(grenze, wert - 1)
            else:
                grenze = min(grenze, wert)
    # Schalter: einzeln abgefragt; fehlt der Schlüssel, kam keine Antwort.
    schalter = b.get('monitor_schalter') or {}
    an, ohne = [], []
    for name, soll in ANNAEHERUNG_MONITOR_SCHALTER.items():
        if name not in schalter:
            abweichung.append(f'Kollisionsmonitor: {name} nicht lesbar (keine Antwort)')
        elif schalter[name] is NICHT_DEKLARIERT:
            ohne.append(name)
        elif schalter[name] is soll:
            an.append(name)
        else:
            wert = schalter[name]
            text = (str(wert).lower() if isinstance(wert, bool) else
                    'nicht lesbar' if wert is None else f'„{kurz(wert, 40)}“')
            abweichung.append(
                f'Kollisionsmonitor: {name} {text} statt true – '
                + ('die Annäherung bremst nichts' if name.startswith('Annaeherung') else
                   'der Rückhalt hält nichts an' if name.startswith('StopKontur') else
                   'der Laser zählt nicht, nichts hält an'))
    if not abweichung:
        teile.append('Annäherung wie vorgesehen (bremst an der gepolsterten Kontur, Annaeherung; '
                     'Rückhalt StopKontur' + (
                         f' am Gehäuse; gerade zurück frei, Kontur von {ZURUECK_KNOTEN}, er '
                         'meldet sie dem Fahrtor'
                         if zurueck else '') + '), Kette cmd_vel_smoothed -> cmd_vel')
        if an:
            teile.append('eingeschaltet: ' + ', '.join(an))
    zeilen.append('Kollisionsmonitor: ' + ', '.join(teile))
    if ohne:
        zeilen.append('Kollisionsmonitor: ' + ', '.join(ohne) + ' nicht deklariert (älteres Nav2 '
                      'ohne diesen Schalter: lässt sich nicht abschalten, gilt als an)')
    gruende.extend(abweichung)
    return polygon, grenze


def kontur_ist_voll(nachricht) -> bool:
    """geometry_msgs/PolygonStamped: Ist das die ganze gepolsterte Kontur (wie
    cmd_vel_mission_gate.kontur_ist_voll)?"""
    try:
        punkte = [(float(p.x), float(p.y)) for p in nachricht.polygon.points]
    except (AttributeError, TypeError, ValueError):
        return False
    return len(punkte) == len(ANNAEHERUNG_KONTUR) and all(
        abs(a - c) <= 1e-3 and abs(b - d) <= 1e-3
        for (a, b), (c, d) in zip(punkte, ANNAEHERUNG_KONTUR))


def sicht_auswerten(folge, beginn: float, ende: float) -> dict:
    """Meldungen (Zeit, volle Kontur?) zwischen beginn und ende: Anzahl, davon voll, längste
    Lücke (auch vor der ersten und nach der letzten)."""
    im = [(t, voll) for t, voll in folge if beginn <= t <= ende]
    zeiten = [beginn, *(t for t, _ in im), ende]
    return {'anzahl': len(im), 'voll': sum(1 for _, voll in im if voll),
            'luecke_s': max(b - a for a, b in zip(zeiten, zeiten[1:]))}


def _zurueck_sicht(b: dict, zeilen: list, gruende: list) -> None:
    """Beide Pakete zusammen: Meldet der Kollisionsmonitor laufend, dass er mit der vollen
    Kontur rechnet? Ohne diese Meldung lässt das Fahrtor nichts durch, und Amadeus führe nie
    los. ``b['monitor_sicht']`` (sicht_auswerten); während einer Rückfahrt ist die Kontur
    zu Recht kleiner."""
    s = b.get('monitor_sicht') or {'anzahl': 0, 'voll': 0, 'luecke_s': None}
    tor = freikommen_tor_stand(b.get('freikommen_tor_stand')) or {}
    zeilen.append(
        f'Kontur, mit der der Kollisionsmonitor rechnet ({ZURUECK_SICHT}): {s["anzahl"]} '
        f'Meldung(en), davon {s["voll"]} mit der vollen'
        + (f'; längste Lücke {zahl(s["luecke_s"])} s' if s['anzahl'] else ''))
    if not s['anzahl']:
        gruende.append(f'der Kollisionsmonitor meldet seine Kontur nicht ({ZURUECK_SICHT}); das '
                       'Fahrtor ließe Amadeus nicht losfahren')
    elif not s['voll'] and not tor.get('aktiv'):
        gruende.append('der Kollisionsmonitor rechnet nicht mit der vollen Kontur '
                       f'({ZURUECK_SICHT}, Kontur von {ZURUECK_KNOTEN}); das Fahrtor ließe '
                       'Amadeus nicht losfahren')
    elif s['luecke_s'] > ZURUECK_SICHT_ALTER_S:
        zeilen.append(f'Hinweis: Diese Meldung blieb bis zu {zahl(s["luecke_s"])} s aus; ab '
                      f'{zahl(ZURUECK_SICHT_ALTER_S)} s hält das Fahrtor Amadeus so lange an '
                      '(kein Grund)')


def _glaetter_gegen_produkt(live: dict, soll: dict) -> list[str]:
    """Abweichungen des laufenden velocity_smoother vom Produkt (je Wert und Achse).

    Erlaubt ist nur, was gleich oder vorsichtiger ist, der Takt
    (smoothing_frequency) nur genau wie im Produkt, ohne Toleranz (GLAETTER, Kopf).
    ``live`` und ``soll`` enthalten nur lesbare Werte (glaetter_wert).
    """
    eps = 1e-9
    gruende = []
    for i, achse in enumerate(GLAETTER_ACHSEN):
        if 'max_velocity' in live and 'max_velocity' in soll:
            wert, grenze = live['max_velocity'][i], soll['max_velocity'][i]
            # x über 0,12 m/s meldet die feste Grenze des Haltebereichs (_tempo)
            if wert > grenze + eps and not (i == 0 and wert > HALT_TEMPO_MPS + eps):
                gruende.append(f'{GLAETTER}: max_velocity ({achse}) {zahl(wert)} statt höchstens '
                               f'{zahl(grenze)} wie im Produkt – schneller als vorgesehen')
        if 'min_velocity' in live and 'min_velocity' in soll:
            wert, grenze = live['min_velocity'][i], soll['min_velocity'][i]
            if wert < grenze - eps and i == 0:
                gruende.append(f'{GLAETTER} erlaubt rückwärts bis {zahl(-wert)} m/s, das Produkt '
                               + ('nie (min_velocity 0)' if grenze >= 0.0
                                  else f'höchstens {zahl(-grenze)} m/s')
                               + ' – hinten hält nichts an')
            elif wert < grenze - eps:
                gruende.append(f'{GLAETTER}: min_velocity ({achse}) {zahl(wert)} statt mindestens '
                               f'{zahl(grenze)} wie im Produkt – schneller als vorgesehen')
        # Falsches Vorzeichen: Nav2 Humble lehnt es zur Laufzeit ab, übernimmt es aber
        # (GLAETTER_UEBERNOMMEN); get_parameters zeigt es nur bei einem anderen Nav2.
        if 'max_accel' in live and 'max_accel' in soll:
            wert, grenze = live['max_accel'][i], soll['max_accel'][i]
            if wert < 0.0:
                gruende.append(f'{GLAETTER}: max_accel ({achse}) {zahl(wert)} unter 0 – mit '
                               'falschem Vorzeichen gibt der Glätter auch bei einem Nullbefehl '
                               'Fahrt aus')
            elif wert > grenze + eps:
                gruende.append(f'{GLAETTER}: max_accel ({achse}) {zahl(wert)} statt höchstens '
                               f'{zahl(grenze)} wie im Produkt – zieht stärker an als vorgesehen')
        if 'max_decel' in live and 'max_decel' in soll:
            wert, grenze = live['max_decel'][i], soll['max_decel'][i]
            if wert > 0.0:
                gruende.append(f'{GLAETTER}: max_decel ({achse}) {zahl(wert)} über 0 – mit '
                               'falschem Vorzeichen gibt der Glätter auch bei einem Nullbefehl '
                               'Fahrt aus')
            elif wert > grenze + eps:
                gruende.append(f'{GLAETTER}: max_decel ({achse}) {zahl(wert)} statt höchstens '
                               f'{zahl(grenze)} wie im Produkt – bremst schwächer: Nach dem '
                               'NOT-AUS der App (das Fahrtor gibt null) stünde Amadeus später')
    if 'smoothing_frequency' in live and 'smoothing_frequency' in soll:
        wert, grenze = live['smoothing_frequency'], soll['smoothing_frequency']
        if wert != grenze:                              # genau, ohne Toleranz (Kopf GLAETTER)
            gruende.append(f'{GLAETTER}: smoothing_frequency nicht genau wie im Produkt '
                           f'({zahl_exakt(wert)} Hz statt {zahl_exakt(grenze)} Hz)')
    if 'velocity_timeout' in live and 'velocity_timeout' in soll:
        wert, grenze = live['velocity_timeout'], soll['velocity_timeout']
        if wert > grenze + eps:
            gruende.append(f'{GLAETTER}: velocity_timeout {zahl(wert)} s statt höchstens '
                           f'{zahl(grenze)} s wie im Produkt – bleiben Befehle aus, hielte '
                           'Amadeus später an')
    if 'feedback' in live and 'feedback' in soll and live['feedback'] != soll['feedback']:
        gruende.append(f'{GLAETTER}: feedback {kurz(live["feedback"], 30)} statt '
                       f'{kurz(soll["feedback"], 30)} wie im Produkt – mit CLOSED_LOOP folgt die '
                       'Ausgabe der Odometrie, nur der Befehl bliebe begrenzt')
    return gruende


def _tempo(b: dict, zeilen: list, gruende: list, freikommen: bool = False,
           annaeherung: bool = False) -> None:
    """Einstellung des velocity_smoother (zur Laufzeit änderbar) gegen Haltebereich und Produkt.

    Mit ``annaeherung`` gilt die Grenze von 0,12 m/s vorwärts genauso; nachgerechnet
    ist dann die Annäherung (sie bremst ab 2 s vor der Kontur, bei 0,12 m/s ab 0,24 m).

    Eine Zeile ohne Koordinaten. Gründe: ein Wert nicht lesbar (live oder
    im Produkt), vorwärts über 0,12 m/s (StopVorne), ein Nullbefehl, der
    nicht null bleibt, jede Abweichung vom Produkt, die nicht vorsichtiger ist.
    """
    p = b.get('glaetter_parameter')
    live = {}
    for name in GLAETTER_PARAMETER:
        wert = glaetter_wert(name, p.get(name)) if isinstance(p, dict) else None
        if wert is not None:
            live[name] = wert
    unlesbar = [name for name in GLAETTER_PARAMETER if name not in live]
    soll, soll_fehler = b.get('glaetter_soll') or (None, 'nicht gelesen')
    if isinstance(soll, dict):
        soll = {name: glaetter_wert(name, soll.get(name)) for name in GLAETTER_PARAMETER}
        if None in soll.values():
            soll_fehler = 'unvollständig'
            soll = None
    else:
        soll = None
    abweichung = []
    if unlesbar:
        abweichung.append(f'Tempo des {GLAETTER} nicht lesbar ({", ".join(unlesbar)})')
    if soll is None:
        abweichung.append(f'Grenzen des Produkts für den {GLAETTER} nicht lesbar '
                          f'({kurz(soll_fehler, 80)})')
    vorwaerts = live['max_velocity'][0] if 'max_velocity' in live else None
    if vorwaerts is not None and vorwaerts > HALT_TEMPO_MPS + 1e-9 and annaeherung:
        abweichung.append(f'{GLAETTER} fährt bis {zahl(vorwaerts)} m/s vorwärts; die Annäherung '
                          f'ist für höchstens {zahl(HALT_TEMPO_MPS)} m/s nachgerechnet '
                          '(kollisionsmonitor_annaeherung.yaml)')
    elif vorwaerts is not None and vorwaerts > HALT_TEMPO_MPS + 1e-9:
        abweichung.append(f'{GLAETTER} fährt bis {zahl(vorwaerts)} m/s vorwärts; StopVorne (0,12 '
                          f'm tief) ist für höchstens {zahl(HALT_TEMPO_MPS)} m/s bemessen '
                          '(kollisionsmonitor_raumfahrt.yaml)')
    # Der Glätter begrenzt jeden Befehl auf [min_velocity, max_velocity], auch die Null.
    for i, achse in enumerate(GLAETTER_ACHSEN):
        unten = live['min_velocity'][i] if 'min_velocity' in live else None
        oben = live['max_velocity'][i] if 'max_velocity' in live else None
        if (unten is not None and unten > 0.0) or (oben is not None and oben < 0.0):
            abweichung.append(f'{GLAETTER}: Grenzen ({achse}) schließen 0 aus (min_velocity '
                              f'{zahl(unten) if unten is not None else "?"}, max_velocity '
                              f'{zahl(oben) if oben is not None else "?"}) – auch der Nullbefehl '
                              'des Fahrtors (NOT-AUS) würde zu Fahrt')
    if soll is not None:
        abweichung.extend(_glaetter_gegen_produkt(live, soll))
    # Paket Freikommen: mit dem Schalter muss der Glätter rückwärts durchlassen
    # (sonst wirkt das Overlay nicht); ohne ihn prüft _glaetter_gegen_produkt.
    if freikommen and 'min_velocity' in live and live['min_velocity'][0] >= 0.0:
        abweichung.append(f'{GLAETTER} klemmt rückwärts ab (min_velocity x '
                          f'{zahl(live["min_velocity"][0])}): nav2_freikommen.yaml nicht '
                          'geladen, Freikommen wirkt nicht')
    teile = []
    if 'max_velocity' in live and 'min_velocity' in live:
        rueck = live['min_velocity'][0]
        teile.append(f'vorwärts höchstens {zahl(live["max_velocity"][0])} m/s, '
                     + ('rückwärts nie' if rueck >= 0.0 else f'rückwärts bis {zahl(-rueck)} m/s'
                        + (', nur über den Eingang Freikommen des Fahrtors' if freikommen
                           else ''))
                     + ', drehen höchstens '
                     + zahl(max(live['max_velocity'][2], -live['min_velocity'][2])) + ' rad/s')
    if 'max_decel' in live:
        teile.append(f'bremst mit {zahl(-live["max_decel"][0])} m/s²')
    if 'smoothing_frequency' in live:
        teile.append(f'{zahl(live["smoothing_frequency"], 0)} Hz')
    if 'feedback' in live:
        teile.append(kurz(live['feedback'], 30))
    if 'velocity_timeout' in live:
        teile.append(f'ohne Befehl Halt nach {zahl(live["velocity_timeout"])} s')
    if unlesbar:
        teile.append('nicht lesbar: ' + ', '.join(unlesbar))
    zeilen.append(f'Tempo ({GLAETTER}): ' + ', '.join(teile) + ' – '
                  + ('Produkt nicht lesbar' if soll is None else
                     'nicht vollständig prüfbar' if unlesbar else
                     'ABWEICHEND vom Produkt' if abweichung else
                     f'alle {len(GLAETTER_LISTEN) * len(GLAETTER_ACHSEN) + len(GLAETTER_ZAHLEN)}'
                     f' Werte und {", ".join(GLAETTER_TEXTE)} wie im Produkt oder vorsichtiger')
                  + (f' (die Annäherung ist für höchstens {zahl(HALT_TEMPO_MPS)} m/s '
                     'nachgerechnet)' if annaeherung else
                     f' (StopVorne ist für höchstens {zahl(HALT_TEMPO_MPS)} m/s bemessen)'))
    gruende.extend(abweichung)


def _erster_satz(meldung: str) -> str:
    """Bis zum ersten „!“ (Warnungen des Glätters), sonst die ganze Meldung."""
    return meldung.split('!', 1)[0] + '!' if '!' in meldung else meldung


def _glaetter_ausgabe(b: dict, mit_antrieb: bool, zeilen: list, gruende: list,
                      hinweise: list) -> None:
    """Abgelehnte Änderungen am velocity_smoother in der Ausgabe des Starts.

    ``b['glaetter_protokoll']`` aus glaetter_protokoll. Gefunden: immer ein
    Grund, nur ein Neustart hilft (Nav2 Humble übernimmt einen abgelehnten
    Wert mit falschem Vorzeichen intern, get_parameters zeigt weiter den
    alten). Nicht prüfbar (kein Start gefunden, Ausgabe nicht in einer Datei
    oder nicht lesbar): mit Antrieb ein Grund, ohne Antrieb ein Hinweis.
    """
    p = b.get('glaetter_protokoll')
    if not isinstance(p, dict):
        p = {'starts': [], 'fehler': 'nicht gelesen'}
    starts = [s for s in p.get('starts') or [] if isinstance(s, dict)]
    fehler = (([str(p['fehler'])] if p.get('fehler') else [])
              + [str(s['fehler']) for s in starts if s.get('fehler')])
    if not starts and not fehler:
        fehler = ['kein laufender Start der Raumfahrt gefunden']
    uebernommen = list(dict.fromkeys(m for s in starts for m in s.get('uebernommen') or []))
    abgelehnt = list(dict.fromkeys(m for s in starts for m in s.get('abgelehnt') or []))
    dateien = ', '.join(dict.fromkeys(kurz(s['datei'], 80) for s in starts
                                      if s.get('datei') and not s.get('fehler'))) or '?'

    def zitat(meldungen):
        return ', '.join(f'„{kurz(_erster_satz(m), 70)}“' for m in meldungen)
    if uebernommen:
        gruende.append(f'Nav2 hat einen abgelehnten Grenzwert des Glätters intern übernommen '
                       f'({zitat(uebernommen)} in der Ausgabe des Starts {dateien}: '
                       'get_parameters zeigt weiter den alten Wert, mit falschem Vorzeichen gibt '
                       'der Glätter auch bei einem Nullbefehl Fahrt aus) – Start mit einem '
                       'SIGINT beenden und neu starten')
    if abgelehnt:
        gruende.append(f'Nav2 hat eine Änderung am Glätter abgelehnt ({zitat(abgelehnt)} in der '
                       f'Ausgabe des Starts {dateien}: Werte derselben Anfrage kann der Glätter '
                       'intern übernommen haben, get_parameters zeigt sie nicht) – Start mit '
                       'einem SIGINT beenden und neu starten')
    if uebernommen or abgelehnt:
        zeilen.append(f'Ausgabe des Starts ({dateien}): Nav2 hat Änderungen am Glätter '
                      f'abgelehnt: {zitat(uebernommen + abgelehnt)}')
    elif not fehler:
        zeilen.append(f'Ausgabe des Starts ({dateien}): seit dem Start keine abgelehnte Änderung '
                      'am Glätter')
    if not fehler:
        return
    warum = '; '.join(fehler)
    zeilen.append(f'Ausgabe des Starts (abgelehnte Werte des Glätters): nicht prüfbar ({warum})')
    folge = ('ob Nav2 einen abgelehnten Grenzwert des Glätters intern übernommen hat, ist nicht '
             'nachweisbar (get_parameters zeigt ihn nicht)')
    if mit_antrieb:
        gruende.append(f'Ausgabe des Starts nicht prüfbar ({warum}) – {folge}; mit Antrieb nur '
                       'mit lesbarer Ausgabe (start_raumfahrt.sh --log DATEI)')
    else:
        hinweise.append(f'HINWEIS: Ausgabe des Starts nicht prüfbar ({warum}) – {folge}; ohne '
                        'Antrieb nur ein Hinweis, mit Antrieb NICHT BEREIT.')


NEU_STARTEN = 'Start mit einem SIGINT beenden und mit start_raumfahrt.sh neu starten'


def _anfahren_gruende(meldung: Optional[dict]) -> tuple[str, list[str]]:
    """Letzte Meldung des Antriebs zum Anfahrverhalten (anfahr_ereignis) -> (Zeile, Gründe).

    Bereit nur mit „bestaetigt“, Beschleunigen genau ANFAHREN_MS und Bremsen
    höchstens BREMSEN_HOECHSTENS_MS. Die Zeile ohne „Anfahrverhalten des
    Antriebs: “ am Anfang.
    """
    soll = (f'Beschleunigen {ANFAHREN_MS} ms, Bremsen höchstens {BREMSEN_HOECHSTENS_MS} ms')
    if meldung is None:
        return ('seit dem Start nicht bestätigt (keine Zeile „Anfahrverhalten bestaetigt“ von '
                'base_hardware in der Ausgabe des Starts)',
                ['Anfahrverhalten des Antriebs nicht bestätigt (seit dem Start keine Zeile '
                 '„Anfahrverhalten bestaetigt: Beschleunigen … ms, Bremsen … ms“ von base_hardware '
                 f'in der Ausgabe des Starts; verlangt {soll}) – base_hardware startet 24 s nach '
                 'dem Start: kurz warten und noch einmal prüfen, sonst ' + NEU_STARTEN])
    art = meldung.get('art')
    if art == 'nicht_bestaetigt':
        zitat = (f'„Anfahrparameter Motor {meldung.get("motor")}, Reg {meldung.get("register")} '
                 'nicht bestaetigt“')
        return (f'zuletzt nicht bestätigt ({zitat})',
                [f'Anfahrverhalten des Antriebs nicht bestätigt (zuletzt {zitat} in der Ausgabe '
                 f'des Starts) – RS485 und Antrieb prüfen, dann {NEU_STARTEN}'])
    beschleunigen, bremsen = meldung.get('beschleunigen_ms'), meldung.get('bremsen_ms')
    if art != 'bestaetigt' or not isinstance(beschleunigen, int) or not isinstance(bremsen, int):
        return ('Zeile „Anfahrverhalten bestaetigt“ in unbekannter Form',
                ['Anfahrverhalten des Antriebs nicht lesbar (Zeile „Anfahrverhalten bestaetigt“ '
                 f'ohne Beschleunigen und Bremsen in ms; verlangt {soll}) – Stand von '
                 'base_hardware und von raumfahrt_pruefen.py prüfen'])
    gruende = []
    if beschleunigen != ANFAHREN_MS:
        if beschleunigen == 2000:
            folge = 'der Antrieb folgt Nav2 dann nur zu 11–22 % (AT-1b)'
        elif beschleunigen > ANFAHREN_MS:
            folge = ('der Antrieb folgt Nav2 dann nur zum Teil (mit 2000 ms nur zu 11–22 %, '
                     'AT-1b)')
        else:
            folge = ('nicht die für Raumfahrten vorgesehene Anfahrzeit (Entscheidung '
                     '15.11.2026)')
        gruende.append(f'Anfahrzeit des Antriebs {beschleunigen} ms statt {ANFAHREN_MS} ms – '
                       f'{folge}; {NEU_STARTEN}')
    if bremsen > BREMSEN_HOECHSTENS_MS:
        gruende.append(f'Bremszeit des Antriebs {bremsen} ms statt höchstens '
                       f'{BREMSEN_HOECHSTENS_MS} ms – die Räder folgen dann träge, und Amadeus '
                       'dreht über die Wegrichtung hinaus (K-6i); Arbeitskopie vor K-6j? '
                       'Stand holen und neu bauen (raumfahrt_basis.launch.py, '
                       f'BREMSEN_MS), dann {NEU_STARTEN}')
    zeile = (f'Beschleunigen {beschleunigen} ms, Bremsen {bremsen} ms – '
             + (f'NICHT wie für Raumfahrten vorgesehen ({soll})' if gruende
                else 'wie für Raumfahrten vorgesehen'))
    return zeile, gruende


def _anfahrverhalten(b: dict, mit_antrieb: bool, zeilen: list, gruende: list) -> None:
    """Anfahrverhalten des Antriebs laut Ausgabe des Starts (base_hardware, ANFAHREN_*).

    ``b['glaetter_protokoll']`` aus glaetter_protokoll. Mit Antrieb (verlangt
    oder base_hardware im Netz) muss die LETZTE Meldung seit dem Start
    „Anfahrverhalten bestaetigt: Beschleunigen 100 ms, Bremsen M ms, …“ mit
    M höchstens 100 sein (_anfahren_gruende, seit K-6j); sonst ein Grund: andere Werte
    (etwa 2000 ms: Kriechtempo, AT-1b), keine solche Zeile, zuletzt
    „Anfahrparameter … nicht bestaetigt“, Ausgabe nicht lesbar. Ohne Antrieb
    nur eine Zeile, nie ein Grund (es läuft kein base_hardware).
    """
    if not mit_antrieb:
        zeilen.append('Anfahrverhalten des Antriebs: ohne Antrieb nicht geprüft (base_hardware '
                      'läuft nicht)')
        return
    p = b.get('glaetter_protokoll')
    if not isinstance(p, dict):
        p = {'starts': [], 'fehler': 'nicht gelesen'}
    starts = [s for s in p.get('starts') or [] if isinstance(s, dict)]
    fehler = (([str(p['fehler'])] if p.get('fehler') else [])
              + [str(s['fehler']) for s in starts if s.get('fehler')])
    if not starts and not fehler:
        fehler = ['kein laufender Start der Raumfahrt gefunden']
    if fehler:
        warum = '; '.join(fehler)
        zeilen.append(f'Anfahrverhalten des Antriebs: nicht prüfbar ({warum})')
        gruende.append(f'Anfahrverhalten des Antriebs nicht prüfbar, die Ausgabe des Starts ist '
                       f'nicht lesbar ({warum}) – ob der Antrieb mit {ANFAHREN_MS} ms Anfahrzeit '
                       'läuft, ist nicht nachweisbar; mit Antrieb nur mit lesbarer Ausgabe '
                       '(start_raumfahrt.sh --log DATEI)')
        return
    for start in starts:
        anfahren = start.get('anfahren')
        if not isinstance(anfahren, dict):
            anfahren = _anfahren_leer()
        meldung = anfahren.get('letztes')
        zeile, neu = _anfahren_gruende(meldung if isinstance(meldung, dict) else None)
        davor = int(anfahren.get('nicht_bestaetigt') or 0)
        if davor and isinstance(meldung, dict) and meldung.get('art') == 'bestaetigt':
            zeile += (f' (seit dem Start {davor}-mal „Anfahrparameter … nicht bestaetigt“, '
                      'danach bestätigt)')
        if len(starts) > 1:
            zeile = f'Start PID {start.get("pid")}: ' + zeile
        zeilen.append('Anfahrverhalten des Antriebs: ' + zeile)
        gruende.extend(g for g in neu if g not in gruende)


def _laser(b: dict, polygon, grenze: int, zeilen: list, gruende: list,
           annaeherung: bool = False) -> None:
    """Laserpunkte im Haltebereich, in der eigenen Kontur und im Drehbereich.

    Mit ``annaeherung`` ist der Haltebereich die gepolsterte Kontur selbst
    (_monitor_annaeherung); die eigene Kontur darf dann höchstens ``grenze``
    Punkte haben (die Annäherung hielte sonst jede Bewegung an), und der
    Drehbereich reicht nur bis zur weitesten Ecke der Kontur.
    """
    scan, alter = b.get('scan'), b.get('scan_alter_s')
    if not isinstance(scan, dict) or alter is None:
        zeilen.append('Laserpunkte im Haltebereich: kein Scan /scan_normiert (auch eigene Kontur '
                      'und Drehbereich nicht prüfbar)')
        gruende.append('kein Laserscan /scan_normiert')
        return
    if alter > ALTER_S:
        gruende.append(f'Laserscan zu alt ({zahl(alter)} s)')
    laser_tf = b.get('laser_tf')
    if laser_tf is None:
        fehler = b.get('laser_tf_fehler') or 'keine'
        zeilen.append(f'Laserpunkte im Haltebereich: keine Montagepose base_link -> '
                      f'{scan.get("rahmen") or "?"} ({kurz(fehler, 80)})')
        gruende.append('Montagepose des Lasers (TF) fehlt')
        return
    # Live-Pose gegen die gemessene Montage (nur Abweichungen ausgeben)
    if scan.get('rahmen') != LASER_RAHMEN:
        gruende.append(f'Laserscan im Rahmen {kurz(scan.get("rahmen"), 40)} statt '
                       f'{LASER_RAHMEN} (Montagepose nicht prüfbar)')
    abstand, winkel = montage_abweichung(laser_tf)
    gut = abstand <= MONTAGE_TOLERANZ_M + 1e-9 and winkel <= MONTAGE_TOLERANZ_GRAD + 1e-9
    abweichung = (f'{zahl(abstand * 100.0, 1)} cm, {zahl(winkel, 1)} Grad'
                  if math.isfinite(abstand) else 'nicht lesbar')
    zeilen.append(f'Montagepose des Lasers (base_link -> {LASER_RAHMEN}): '
                  + ('wie gemessen' if gut else 'ANDERS als gemessen')
                  + f' (Abweichung {abweichung}; erlaubt {zahl(MONTAGE_TOLERANZ_M * 100.0, 0)} '
                  f'cm, {zahl(MONTAGE_TOLERANZ_GRAD, 0)} Grad)')
    if not gut:
        gruende.append(f'Montagepose des Lasers weicht von der gemessenen ab ({abweichung}; '
                       'stl27l.launch.py) – der Kollisionsmonitor sähe Hindernisse an der falschen '
                       'Stelle. Start beenden (genau ein SIGINT) und ohne Zusatzargumente neu '
                       'starten')
    anzahl = punkte_im_haltebereich(scan, laser_tf, polygon)
    if annaeherung:
        zeilen.append(f'Laserpunkte in der gepolsterten Kontur (Annäherung): {anzahl} (der '
                      f'Monitor hält ab {grenze + 1})')
        if anzahl > grenze:
            gruende.append(f'{anzahl} Laserpunkte in der gepolsterten Kontur – die Annäherung '
                           'hält jede Bewegung an (etwas liegt näher als 2 cm am Gehäuse, oder '
                           'Amadeus sieht sich selbst)')
    else:
        zeilen.append(f'Laserpunkte im Haltebereich: {anzahl} (der Monitor hält ab {grenze + 1})')
        if anzahl > grenze:
            gruende.append(f'{anzahl} Laserpunkte im Haltebereich – der Kollisionsmonitor hält '
                           'Amadeus an (vorne steht etwas zu nah)')
    kontur, fehler = b.get('fussabdruck') or (None, 'nicht gelesen')
    if kontur is None:
        zeilen.append(f'Eigene Kontur: nicht lesbar ({kurz(fehler, 80)})')
        gruende.append(f'eigene Kontur (footprint aus nav2_params_real.yaml) nicht lesbar '
                       f'({kurz(fehler, 80)})')
    ring = (max(math.hypot(x, y) for x, y in polygon) if annaeherung and polygon
            else drehring_m(polygon))
    eigen_hoechstens = min(EIGEN_HOECHSTENS, grenze) if annaeherung else EIGEN_HOECHSTENS
    try:
        eigen, dreh = laser_naehe(scan, laser_tf, kontur or [], ring)
    except ValueError as fehler:
        # turn_area rechnet nur mit lesbarer Lage des Lasers (endlich,
        # Einheitsquaternion); sonst nicht prüfbar (fail closed).
        zeilen.append(f'Eigene Kontur und Drehbereich: nicht prüfbar ({kurz(str(fehler), 80)})')
        gruende.append('eigene Kontur und Drehbereich nicht prüfbar: Lage des Lasers unlesbar')
        return
    if kontur is not None:
        zeilen.append(f'Laserpunkte in der eigenen Kontur (footprint mit Polsterung): {eigen} '
                      f'(höchstens {eigen_hoechstens})')
        if eigen > eigen_hoechstens:
            gruende.append(f'Amadeus sieht sich selbst: {eigen} Punkte in der eigenen Kontur – '
                           'die lokale Kostenkarte löscht darunter nichts '
                           '(footprint_clearing_enabled False), Amadeus käme nicht los'
                           + (', und die Annäherung hielte jede Bewegung an' if annaeherung
                              else '')
                           + '; Arm, Halter und Kabel prüfen')
    zeilen.append(f'Laserpunkte im Drehbereich (bis {zahl(ring)} m um base_link, ohne eigene '
                  f'Kontur und Mastsektor): {dreh}')
    # Seit KONZEPT 10.21 nur ein Hinweis (STARTPLATZ_FREIRAUM_M): Ein Ring von
    # 0,20 m läge ganz in der eigenen Kontur und im Mastsektor.
    if dreh and annaeherung:
        zeilen.append(f'Hinweis: {dreh} Laserpunkte im Drehbereich – beim Drehen auf der Stelle '
                      'kann die Annäherung bremsen (kein Grund)')
    elif dreh:
        zeilen.append(f'Hinweis: {dreh} Laserpunkte im Drehbereich – beim Drehen auf der Stelle '
                      'kann der Kollisionsmonitor anhalten (kein Grund mehr, KONZEPT 10.21)')


def erwartete_sender(thema: str, heck: bool = False,
                     freikommen: bool = False) -> Optional[tuple]:
    """Erwartete Sender eines Fahrbefehlsthemas; None: keine Erwartung.

    ERWARTETE_SENDER (unverändert, wie vor dem Paket), mit dem Zusatz
    heck_bestaetigt dazu HECK_SENDER (/cmd_vel_localization_raw genau
    localization_look_around). Ohne Erwartung ist jeder Sender außer
    ERLAUBTE_SENDER ein fremder Sender (ein Grund).
    """
    if thema in ERWARTETE_SENDER:
        return tuple(ERWARTETE_SENDER[thema])
    if heck and thema in HECK_SENDER:
        return tuple(HECK_SENDER[thema])
    if freikommen and thema in FREIKOMMEN_SENDER:
        return tuple(FREIKOMMEN_SENDER[thema])
    return None


def erwartete_empfaenger(thema: str, wiederfinden: str = 'aus',
                         freikommen: bool = False,
                         annaeherung: bool = False) -> Optional[tuple]:
    """Erwartete Empfänger eines Fahrbefehlsthemas; None: keine Erwartung.

    ERWARTETE_EMPFAENGER (unverändert, wie vor dem Paket), ab der Stufe dazu
    die Leser aus WIEDERFINDEN_EMPFAENGER (ab pruefen der Wächter auf
    /cmd_vel_nav, nur lesend). Darunter ist jeder weitere Empfänger ein Grund.
    """
    if freikommen and thema == FREIKOMMEN_EINGANG:
        return tuple(FREIKOMMEN_EMPFAENGER[thema])
    if thema not in ERWARTETE_EMPFAENGER:
        return None
    soll = tuple(ERWARTETE_EMPFAENGER[thema])
    zusatz = WIEDERFINDEN_EMPFAENGER.get(thema)
    if zusatz is not None and wiederfinden_rang(wiederfinden) >= wiederfinden_rang(zusatz[1]):
        soll += (zusatz[0],)
    if freikommen and thema in FREIKOMMEN_EMPFAENGER:
        soll += tuple(FREIKOMMEN_EMPFAENGER[thema])
    if freikommen and annaeherung and thema in ZURUECK_EMPFAENGER:
        soll += tuple(ZURUECK_EMPFAENGER[thema])
    return soll


def _fahrbefehle(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list,
                 wiederfinden: str = 'aus', heck: bool = False,
                 freikommen: bool = False, weiterfahren: bool = False,
                 annaeherung: bool = False) -> None:
    """Sender und Empfänger der Fahrbefehlskette.

    Mit ``weiterfahren`` liest der Missionsdienst /cmd_vel mit (WEITERFAHREN_WERTE);
    ohne ist er dort ein Grund wie jeder andere Empfänger. Mit ``freikommen`` und
    ``annaeherung`` zusammen lesen die Knoten aus ZURUECK_EMPFAENGER mit.
    """
    endpunkte = b.get('endpunkte') or {}
    sender, empfaenger = endpunkte.get('/cmd_vel', ([], []))
    echt = sorted(e for e in empfaenger if not ist_beobachter(e))
    zeilen.append(f'Fahrbefehle /cmd_vel: Sender {liste(sorted(sender))}; Empfänger '
                  f'{liste(echt)}')
    kette_gut = True
    mit = [AUFTRAGSDIENST] if weiterfahren else []
    warum = {AUFTRAGSDIENST: 'Weiterfahren'}
    if freikommen and annaeherung:
        mit = sorted(mit + list(ZURUECK_EMPFAENGER['/cmd_vel']))
        warum.update({x: 'Zurücksetzen' for x in ZURUECK_EMPFAENGER['/cmd_vel']})
    if antrieb is not None and echt != ([ANTRIEB_KNOTEN] if antrieb else []) + mit:
        kette_gut = False
        gruende.append('/cmd_vel sollte ' + ('genau base_hardware' if antrieb else 'niemand')
                       + ''.join(f' und {x} (liest nur mit, {warum[x]})' for x in mit)
                       + ' empfangen, empfangen: ' + liste(echt))
    elif antrieb is None and echt not in (mit, [ANTRIEB_KNOTEN] + mit):
        kette_gut = False
        gruende.append('/cmd_vel empfangen: ' + liste(echt))
    for thema in sorted(set(endpunkte) | set(ERWARTETE_SENDER)
                        | (set(HECK_SENDER) if heck else set())
                        | (set(FREIKOMMEN_SENDER) if freikommen else set())):
        if not thema.startswith(FAHRBEFEHL_PRAEFIX):
            continue
        s, e = endpunkte.get(thema, ([], []))
        s = sorted(s)
        soll_sender = erwartete_sender(thema, heck, freikommen)
        if soll_sender is not None:
            if s != sorted(soll_sender):
                kette_gut = False
                gruende.append(f'{thema} sollte genau {soll_sender[0]} senden'
                               + (' (Zusatz heck_bestaetigt)' if thema in HECK_SENDER else '')
                               + (' (Freikommen)' if thema in FREIKOMMEN_SENDER else '')
                               + f', senden: {liste(s)}')
        else:
            fremd = [x for x in s if x not in ERLAUBTE_SENDER.get(thema, ())]
            if fremd:
                kette_gut = False
                gruende.append(f'fremder Sender auf {thema}: ' + ', '.join(fremd))
        soll = erwartete_empfaenger(thema, wiederfinden, freikommen, annaeherung)
        if not freikommen and thema == FREIKOMMEN_EINGANG:
            # ohne den Schalter hat das Fahrtor diesen Eingang nicht
            hoert = sorted(x for x in e if not ist_beobachter(x))
            if hoert:
                kette_gut = False
                gruende.append(f'{thema} empfangen, Freikommen ist nicht verlangt: '
                               + ', '.join(hoert))
        if soll is not None:
            hoert = sorted(x for x in e if not ist_beobachter(x))
            if hoert != sorted(soll):
                kette_gut = False
                gruende.append(f'{thema} sollte genau {soll[0]} '
                               + ''.join(f'und {x} (liest nur mit, '
                                         + ('Freikommen' if x == FREIKOMMEN_KNOTEN
                                            else 'Zurücksetzen'
                                            if x in ZURUECK_EMPFAENGER.get(thema, ())
                                            else f'Wiederfinden-Stufe {wiederfinden}')
                                         + ') ' for x in soll[1:])
                               + f'empfangen, empfangen: {liste(hoert)}')
        if thema in KEIN_EMPFAENGER:
            hoert = sorted(x for x in e if not ist_beobachter(x))
            if hoert:
                kette_gut = False
                gruende.append(f'{thema} sollte niemand empfangen, empfangen: ' + ', '.join(hoert))
    if kette_gut and antrieb is not None:
        leser = [x for x in erwartete_empfaenger('/cmd_vel_nav', wiederfinden, freikommen)
                 or () if x not in ERWARTETE_EMPFAENGER['/cmd_vel_nav']]
        zeilen.append('Fahrbefehlskette: controller_server -> Fahrtor -> velocity_smoother -> '
                      'collision_monitor -> ' + ('base_hardware' if antrieb else 'niemand')
                      + ''.join(f' ({x} liest /cmd_vel_nav nur mit)' for x in leser)
                      + ''.join(f' ({x} liest /cmd_vel nur mit)' for x in mit)
                      + (f'; {UMSEHEN_KNOTEN} -> Fahrtor über {SUCHEINGANG} ('
                         + ('nur Drehen auf der Stelle oder ein kurzes Stück vorwärts '
                            if wiederfinden == 'selbst' else 'nur reines Drehen ')
                         + 'im Umsehen-Fenster, Zusatz heck_bestaetigt)' if heck else '')
                      + (f'; {FREIKOMMEN_KNOTEN} -> Fahrtor über {FREIKOMMEN_EINGANG} (nur '
                         'gerade rückwärts auf der eigenen Spur, Freikommen)' if freikommen
                         else ''))


def _tor(b: dict, antrieb: Optional[bool], zeilen: list, gruende: list,
         freikommen: bool = False, annaeherung: bool = False) -> None:
    p = b.get('tor_parameter')
    if not isinstance(p, dict):
        zeilen.append('Fahrtor: Einstellung nicht lesbar')
        gruende.append('Einstellung des Fahrtors (cmd_vel_mission_gate) nicht lesbar')
        return
    soll = dict(TOR_SOLL)
    if antrieb is not None:
        soll['hwt601_active_drive'] = antrieb
    if freikommen:
        # Paket Freikommen: Eingang Freikommen, Spur und Zähler im Fahrtor
        soll.update(TOR_FREIKOMMEN_SOLL)
    if freikommen and annaeherung:
        # Flächenregel, vorwärts nur mit frischer voller Kontur des Monitors
        soll.update(ZURUECK_TOR_SOLL)

    def text(wert):
        return str(wert).lower() if isinstance(wert, bool) else str(wert)
    abweichend = [f'{name} {text(p.get(name))} statt {text(wert)}' for name, wert in soll.items()
                  if p.get(name) is not wert]
    zeilen.append('Fahrtor: Raumfahrt ohne Nahbereichssensoren '
                  + ('an' if p.get('room_motion_without_near_field') is True else 'AUS')
                  + ', Wiederfinden Pflicht '
                  + ('ja' if p.get('require_localization') is True else 'NEIN')
                  + ', Antrieb laut Fahrtor '
                  + ('ja' if p.get('hwt601_active_drive') is True else 'nein')
                  + ((', Freikommen ' + ('an' if p.get('allow_freikommen') is True else 'AUS'))
                     if freikommen else ''))
    if abweichend:
        gruende.append('Fahrtor anders eingestellt als für die Raumfahrt: '
                       + ', '.join(abweichend))


def raumfahrt_baum(freikommen: bool = False, einparken: bool = False) -> str:
    """Dateiname des Baums, den der Start mit diesen Schaltern lädt (raumfahrt_kern)."""
    if einparken:
        return EINPARKEN_FREIKOMMEN_BAUM if freikommen else EINPARKEN_BAUM
    return FREIKOMMEN_BAUM if freikommen else UMFAHREN_BAUM


def _umfahren(b: dict, zeilen: list, gruende: list, freikommen: bool = False,
              einparken: bool = False) -> None:
    """Umfahren Schritt a: Baum der Raumfahrt und Laser in der globalen Kostenkarte.

    ``b``: navigator_parameter, auftrag_parameter, global_ebenen und
    global_laser (je {Name: Wert} oder None, wenn nicht lesbar).
    """
    nav, auftrag = b.get('navigator_parameter'), b.get('auftrag_parameter')
    ebenen_p, laser = b.get('global_ebenen'), b.get('global_laser')
    fehlt = [name for name, wert in ((NAVIGATOR, nav), (AUFTRAGSDIENST, auftrag),
                                     ('globale Kostenkarte', ebenen_p))
             if not isinstance(wert, dict)]
    if fehlt:
        zeilen.append('Umfahren: Einstellung nicht lesbar (' + ', '.join(fehlt) + ')')
        gruende.append('Einstellung für das Umfahren nicht lesbar (' + ', '.join(fehlt) + ')')
        return
    abweichend = []
    # Paket Freikommen: mit dem Schalter der Baum mit dem äußeren RecoveryNode;
    # Einparken: der Baum mit Etappen (derselbe Teilbaum darin)
    baum_soll = raumfahrt_baum(freikommen, einparken)
    for wer, pfad in ((NAVIGATOR, nav.get('default_nav_to_pose_bt_xml')),
                      (AUFTRAGSDIENST, auftrag.get('go_to_room_behavior_tree'))):
        name = os.path.basename(str(pfad or '')) or 'keinen'
        if name != baum_soll:
            abweichend.append(f'{wer} nutzt den Baum {name} statt {baum_soll}')
    ebenen = ebenen_p.get('plugins')
    if not isinstance(ebenen, list) or 'lidar_layer' not in ebenen:
        text = ', '.join(ebenen) if isinstance(ebenen, list) else 'unbekannt'
        abweichend.append(f'globale Kostenkarte ohne Laser (Ebenen: {text})')
    elif not isinstance(laser, dict):
        abweichend.append('Laser der globalen Kostenkarte nicht lesbar')
    elif (laser.get('lidar_layer.observation_sources') != 'lidar'
          or laser.get('lidar_layer.lidar.topic') != '/scan_normiert'):
        abweichend.append('Laser der globalen Kostenkarte anders eingestellt (Quelle '
                          f"{laser.get('lidar_layer.observation_sources')}, Thema "
                          f"{laser.get('lidar_layer.lidar.topic')} statt lidar, /scan_normiert)")
    if abweichend:
        zeilen.append('Umfahren: NICHT wie vorgesehen – ' + '; '.join(abweichend))
        gruende.append('Umfahren nicht wie vorgesehen (Stand vor Umfahren Schritt a? '
                       'neu bauen): ' + '; '.join(abweichend))
    else:
        zeilen.append('Umfahren: Planer sieht den Laser, Baum mit Neuplanen und Warten '
                      f'({baum_soll}' + (', dazu Freikommen' if freikommen else '')
                      + (', dazu Einparken in Etappen' if einparken else '')
                      + ') – wie vorgesehen')


def _regler(b: dict, zeilen: list, gruende: list) -> None:
    """Drehgrenze des Reglers (Kopf REGLER_DREHGRENZE, K-6i).

    ``b['regler_parameter']``: {Name: Wert} oder None (nicht lesbar).
    """
    werte = b.get('regler_parameter')
    if not isinstance(werte, dict):
        zeilen.append(f'Drehgrenze des Reglers: nicht lesbar ({REGLER})')
        gruende.append(f'Drehgrenze des Reglers nicht lesbar ({REGLER})')
        return
    wert = werte.get(REGLER_PARAMETER[0])
    if (isinstance(wert, bool) or not isinstance(wert, (int, float))
            or abs(float(wert) - REGLER_DREHGRENZE) > 1e-6):
        text = zahl(float(wert), 1) if isinstance(wert, (int, float)) and not isinstance(
            wert, bool) else 'unbekannt'
        zeilen.append(f'Drehgrenze des Reglers: NICHT wie vorgesehen – {REGLER_PARAMETER[0]} '
                      f'{text} statt {zahl(REGLER_DREHGRENZE, 1)}')
        gruende.append(f'Drehgrenze des Reglers {text} statt {zahl(REGLER_DREHGRENZE, 1)} '
                       '(Stand vor K-6j? neu bauen): mit 2,0 bremst sich der Regler beim '
                       'Richtungswechsel an der gemessenen Drehrate aus')
    else:
        zeilen.append(f'Drehgrenze des Reglers: {zahl(REGLER_DREHGRENZE, 1)} rad/s² (bremst '
                      'sich nicht an der gemessenen Drehrate aus, K-6i) – wie vorgesehen')


def _simzeit(b: dict, zeilen: list, gruende: list, freikommen: bool = False) -> None:
    """use_sim_time je Knoten in SIMZEIT_KNOTEN (Kopf SIMZEIT).

    ``b['simzeit']``: {Knoten: False, True, NICHT_DEKLARIERT, anderer Wert
    oder None (keine Antwort)}; fehlt ein Knoten, kam keine Antwort.
    """
    werte = b.get('simzeit') if isinstance(b.get('simzeit'), dict) else {}
    aus, frei, an, unlesbar = [], [], [], []
    for knoten in SIMZEIT_KNOTEN + ((FREIKOMMEN_KNOTEN,) if freikommen else ()):
        wert = werte.get(knoten)
        if wert is False:
            aus.append(knoten)
        elif wert is NICHT_DEKLARIERT:
            frei.append(knoten)
        elif wert is True:
            an.append(knoten)
        elif wert is None:
            unlesbar.append(f'{knoten} (keine Antwort)')
        else:
            unlesbar.append(f'{knoten} ({kurz(repr(wert), 30)})')
    teile = []
    if aus:
        teile.append('aus bei ' + ', '.join(aus))
    if frei:
        teile.append('nicht deklariert bei ' + ', '.join(frei))
    if an:
        teile.append('AN bei ' + ', '.join(an))
    if unlesbar:
        teile.append('nicht lesbar bei ' + ', '.join(unlesbar))
    zeilen.append(f'Simulationszeit ({SIMZEIT}): ' + '; '.join(teile))
    if an:
        gruende.append(f'{", ".join(an)} mit Simulationszeit ({SIMZEIT} true) – am Roboter '
                       'sendet niemand /clock, die Uhr stünde und Befehlsfristen liefen nie ab; '
                       'Start mit einem SIGINT beenden und ohne Zusatzparameter neu starten')
    if unlesbar:
        gruende.append(f'{SIMZEIT} nicht lesbar: ' + ', '.join(unlesbar))


def _nav2(b: dict, zeilen: list, gruende: list) -> None:
    """Lebenszyklus von Nav2; ohne Wiederfinden als Folge davon (Kopf COSTMAP_WARTET).

    Folge nur, wenn das Wiederfinden nicht bestätigt ist, planner_server
    nicht aktiv ist, alle nicht aktiven Knoten NAV2_NACH_KARTE sind (amcl
    und controller_server aktiv) und planner_server im Einschalten hängt:
    Er antwortet nicht (keine Antwort) oder die Ausgabe des Starts zeigt
    COSTMAP_WARTET. Antwortet er „inactive“ ohne diese Zeile, hängt er nicht
    am Wiederfinden: „Nav2 nicht vollständig aktiv“. Es bleibt ein Grund.
    """
    zustaende = b.get('lebenszyklus') or {}
    nicht_aktiv = [k for k in NAV2_KNOTEN if zustaende.get(k) != 'active']
    nicht = [f'{k} ({zustaende.get(k) or "keine Antwort"})' for k in nicht_aktiv]
    if not nicht:
        zeilen.append('Nav2: aktiv (' + ', '.join(NAV2_KNOTEN) + ')')
        return
    w = _ausgabe_wiederfinden(b)
    costmap = w is not None and w.get('costmap_wartet') is True
    # hängt im Einschalten: planner_server antwortet nicht (on_activate blockiert
    # seine Dienste) oder die Kostenkarte meldet COSTMAP_WARTET
    haengt = not zustaende.get('planner_server') or costmap
    folge = (not wiederfinden_bestaetigt(b) and 'planner_server' in nicht_aktiv
             and all(k in NAV2_NACH_KARTE for k in nicht_aktiv) and haengt)
    if not folge:
        zeilen.append('Nav2: nicht aktiv: ' + ', '.join(nicht))
        gruende.append('Nav2 nicht vollständig aktiv: ' + ', '.join(nicht))
        return
    beleg = f'; in der Ausgabe des Starts: „{COSTMAP_WARTET}“' if costmap else ''
    zeilen.append('Nav2: nicht aktiv: ' + ', '.join(nicht) + ' – wartet auf das Wiederfinden')
    gruende.append('Nav2 wartet auf das Wiederfinden (planner_server schaltet erst mit map → '
                   'base_link ein): nicht aktiv ' + ', '.join(nicht) + beleg)


def _weiterfahrt_zeile(m: dict, zeilen: list, gruende: list) -> None:
    """Block weiterfahrt im Missionsstatus (nur mit --weiterfahren; KONZEPT 10.42).

    Den Schlüssel sendet der Missionsdienst mit dem Schalter immer (ohne laufende
    Raumfahrt null); fehlt er, läuft es ohne (ein Grund).
    """
    if 'weiterfahrt' not in m:
        zeilen.append('Weiterfahren: der Missionsdienst meldet nichts dazu')
        gruende.append('verlangt --weiterfahren, der Missionsstatus kennt keine weiterfahrt '
                       '(Stand davor? neu bauen)')
        return
    stand = m['weiterfahrt']
    if not isinstance(stand, dict):
        zeilen.append('Weiterfahren: keine Raumfahrt läuft')
        return

    def wert(name, stellen=0) -> str:
        roh = stand.get(name)
        lesbar = isinstance(roh, (int, float)) and not isinstance(roh, bool) and math.isfinite(roh)
        return zahl(float(roh), stellen) if lesbar else '?'
    zeilen.append(
        'Weiterfahren: '
        + (f'Amadeus wartet seit {wert("wartet_seit_s")} s ({kurz(stand.get("grund") or "?", 40)})'
           if stand.get('wartet') is True else 'die Raumfahrt läuft')
        + f'; Versuch {wert("versuche")}, ohne Fortschritt {wert("ohne_fortschritt_s")} von '
        f'höchstens {wert("hoechstens_s")} s, Standort in dieser Fahrt '
        f'{wert("standort_verluste")}-mal verloren')


def _mission(b: dict, gebunden: Optional[str], zeilen: list, gruende: list,
             weiterfahren: bool = False) -> None:
    m, alter = b.get('mission'), b.get('mission_alter_s')
    if not isinstance(m, dict) or alter is None:
        zeilen.append(f'Mission ({MISSIONSSTATUS}): meldet nichts')
        gruende.append('mission_manager meldet nichts')
        return
    zeilen.append(f'Mission: {m.get("state")} / {m.get("phase")} – {kurz(m.get("message"), 120)}')
    if alter > ALTER_S:
        gruende.append(f'Missionsstatus zu alt ({zahl(alter, 1)} s)')
    if m.get('go_to_room_execution') != GO_TO_ROOM_ECHT:
        gruende.append('mission_manager führt Raumfahrten nur simuliert aus '
                       f'(go_to_room_execution {m.get("go_to_room_execution")})')
    sem = m.get('semantic_map') if isinstance(m.get('semantic_map'), dict) else {}
    if sem.get('available') is not True:
        zeilen.append('Raumkarte im mission_manager: keine')
        gruende.append('mission_manager hat keine gültige Raumkarte '
                       f'({kurz(sem.get("error") or "?", 100)})')
    elif gebunden is not None and sem.get('map_fingerprint') != gebunden:
        zeilen.append('Raumkarte im mission_manager: eine andere Karte')
        gruende.append('mission_manager kennt eine andere Karte als Karten- und Raumspeicher')
    elif gebunden is not None:
        zeilen.append('Raumkarte im mission_manager: die gebundene Karte')
    if m.get('state') == 'running':
        zeilen.append('Hinweis: Gerade läuft eine Mission.')
    if weiterfahren:
        _weiterfahrt_zeile(m, zeilen, gruende)


def _freikommen(b: dict, mit_antrieb: bool, zeilen: list, gruende: list) -> None:
    """Paket Freikommen (nur mit --freikommen): Knoten, Stände, Antriebsprobe.

    ``b``: knoten, freikommen_tor_stand (gelesenes JSON) mit
    freikommen_tor_stand_alter_s, freikommen_stand mit freikommen_stand_alter_s,
    rueckwaerts_probe. Gründe: Knoten freikommen läuft nicht, ein Stand fehlt,
    ist unlesbar oder alt, mit Antrieb Antriebsprobe nicht belegt. Eine Zeile
    ohne Koordinaten.
    """
    knoten = list(b.get('knoten') or [])
    teile = []
    if FREIKOMMEN_KNOTEN not in knoten:
        gruende.append(f'Freikommen verlangt, der Knoten {FREIKOMMEN_KNOTEN} läuft nicht')
    tor = freikommen_tor_stand(b.get('freikommen_tor_stand'))
    tor_alter = b.get('freikommen_tor_stand_alter_s')
    if tor is None:
        teile.append('Stand des Fahrtors fehlt oder unlesbar')
        gruende.append(f'Freikommen: Stand des Fahrtors ({FREIKOMMEN_TOR_STAND}) fehlt oder ist '
                       'unlesbar (Fahrtor ohne allow_freikommen?)')
    else:
        alt = not isinstance(tor_alter, (int, float)) or tor_alter > FREIKOMMEN_TOR_ALTER_S
        teile.append(f'Rückfahrten {tor["rueckfahrten"]} von {FREIKOMMEN_JE_FAHRT} in dieser '
                     f'Fahrt, Stand des Fahrtors {vor(tor_alter)}'
                     + (', aktiv' if tor['aktiv'] else '')
                     + (f', Sperrgrund {kurz(tor["sperrgrund"], 30)}' if tor['sperrgrund'] else ''))
        if alt:
            gruende.append(f'Freikommen: Stand des Fahrtors {vor(tor_alter)} (höchstens '
                           f'{zahl(FREIKOMMEN_TOR_ALTER_S, 1)} s)')
    stand = freikommen_knoten_stand(b.get('freikommen_stand'))
    stand_alter = b.get('freikommen_stand_alter_s')
    if stand is None:
        teile.append('Stand des Knotens fehlt oder unlesbar')
        gruende.append(f'Freikommen: Stand des Knotens ({FREIKOMMEN_STAND}) fehlt oder ist '
                       'unlesbar')
    else:
        teile.append(f'Stand des Knotens {vor(stand_alter)} ({kurz(stand["zustand"], 20)}'
                     + (f', zuletzt {kurz(stand["kennwort"], 30)}' if stand['kennwort'] else '')
                     + ')')
        if not isinstance(stand_alter, (int, float)) or stand_alter > FREIKOMMEN_STAND_ALTER_S:
            gruende.append(f'Freikommen: Stand des Knotens {vor(stand_alter)} (höchstens '
                           f'{zahl(FREIKOMMEN_STAND_ALTER_S, 1)} s)')
    if mit_antrieb and not rueckwaerts_probe_belegt(b.get('rueckwaerts_probe')):
        gruende.append(FREIKOMMEN_PROBE_GRUND)
    zeilen.append('Freikommen: ' + '; '.join(teile) + f' – {FREIKOMMEN_HINWEIS}')


def bewerte_zustand(b: dict, erwartet: Optional[bool] = None,
                    wiederfinden: str = 'aus',
                    bewegung_scharf: bool = False,
                    heck: bool = False,
                    freikommen: bool = False,
                    einparken: bool = False,
                    annaeherung: bool = False,
                    sensorheilung: bool = False,
                    weiterfahren: bool = False) -> tuple[bool, list[str]]:
    """Beobachtung -> (bereit, Zeilen ohne Koordinaten); letzte Zeile BEREIT/NICHT BEREIT.

    ``b`` (aus beobachte): sekunden, knoten, knoten_angaben und
    aktionskunden (graph_angaben), odom_anzahl/odom_alter_s, hwt/
    hwt_alter_s, lok_bereit/lok_bereit_alter_s, lok_status, pose_anzahl/
    pose_alter_s, lage (Rahmen, x, y; nur gerechnet), kartenstatus/raumstatus
    (JSON-Text) mit *_alter_s, karte (breite, hoehe, raster, ursprung, daten,
    fingerprint), estop/estop_alter_s, endpunkte {Thema: (Sender,
    Empfänger)}, lebenszyklus {Knoten: Zustand}, monitor_parameter,
    monitor_schalter ({Name: Wert oder NICHT_DEKLARIERT}; fehlt ein Name,
    kam keine Antwort), glaetter_parameter, glaetter_soll (Werte des
    Produkts, Fehler; glaetter_aus_profil), glaetter_protokoll (Ausgabe des
    Starts mit Glätter, Wiederfinden, Kostenkarte und Anfahrverhalten des
    Antriebs; glaetter_protokoll),
    tor_parameter, simzeit ({Knoten: use_sim_time}; simzeit_auswerten), app_parameter,
    navigator_parameter, auftrag_parameter, global_ebenen, global_laser (_umfahren),
    regler_parameter (_regler),
    app_soll und app_soll_lesen (Themen, Fehler), fussabdruck (Polygon,
    Fehler), scan/scan_alter_s, laser_tf/laser_tf_fehler,
    mission/mission_alter_s; wiederfinden_schalter, lagepruefung und
    lagepruefung_alter_s (_wiederfinden_stufe).
    ``erwartet``: True/False verlangt den Modus, None nimmt den aus dem Netz.
    ``wiederfinden``: verlangte Stufe des Pakets Wiederfinden (Vorgabe aus).
    ``bewegung_scharf``: Zusatz bewegung_scharf verlangt (Vorgabe nein).
    ``heck``: Zusatz heck_bestaetigt verlangt (Vorgabe nein; _zusatz_heck).
    ``freikommen``: Schalter des Pakets Freikommen verlangt (Vorgabe nein:
    alle Zeilen wie vorher, Sender, Empfänger und Kunden des Pakets sind ein
    Grund; _freikommen).
    ``sensorheilung``, ``weiterfahren``: Startschalter aus KONZEPT 10.42
    verlangt (Vorgabe nein; startschalter in ``b``, _startschalter).
    Hinweise (ohne Antrieb: unbekannte Knoten, nicht lesbare Ausgabe des
    Starts) stehen vor der letzten Zeile. Ist das Wiederfinden nicht
    bestätigt, steht sein Grund (mit der Ursache aus der Ausgabe des
    Starts) als erster in NICHT BEREIT.
    """
    zeilen = [f'Zustand Raumfahrt ({zahl(float(b.get("sekunden") or 0.0), 1)} s beobachtet)']
    gruende: list[str] = []
    hinweise: list[str] = []
    antrieb = _modus(b, erwartet, zeilen, gruende)
    # Mit Antrieb (verlangt oder laut Netz) sperrt jeder unbekannte Knoten und
    # eine nicht lesbare Ausgabe des Starts.
    mit_antrieb = erwartet is True or antrieb is True
    _fremde_knoten(b, mit_antrieb, zeilen, gruende, hinweise, wiederfinden, freikommen,
                   einparken, annaeherung)
    _odometrie(b, zeilen, gruende)
    _hwt(b, antrieb, zeilen, gruende, sensorheilung)
    _startschalter(b, 'Selbstheilung der Sensoren',
                   SENSORHEILUNG_SCHALTER
                   + ((SENSORHEILUNG_ANTRIEB,) if antrieb else ())
                   + (SENSORHEILUNG_WERTE if antrieb and sensorheilung else ()),
                   sensorheilung, SENSORHEILUNG_HINWEIS, '--sensorheilung', zeilen, gruende,
                   hinweise)
    _startschalter(b, 'Von selbst weiterfahren',
                   WEITERFAHREN_SCHALTER + (WEITERFAHREN_WERTE if weiterfahren else ()),
                   weiterfahren, WEITERFAHREN_HINWEIS, '--weiterfahren', zeilen, gruende,
                   hinweise)
    if weiterfahren:
        gruende.extend(weiterfahren_gruende(wiederfinden, sensorheilung, bewegung_scharf))
    _wiederfinden(b, zeilen, gruende, wiederfinden)
    _wiederfinden_stufe(b, wiederfinden, zeilen, gruende, hinweise,
                        mit_antrieb or ANTRIEB_KNOTEN in (b.get('knoten') or []),
                        bewegung_scharf, heck)
    # Zusatz heck_bestaetigt: Schalter des Fahrtors immer (ein Tor mit dem
    # Schalter ohne den Zusatz ist ein Grund), des Umsehen-Knotens mit umsehen
    _zusatz_heck(b.get('wiederfinden_schalter'), wiederfinden, heck, zeilen, gruende,
                 hinweise)
    _position(b, zeilen, gruende)
    gebunden = _bindung(b, zeilen, gruende)
    raum_zeilen, raum_gruende, _ = raeume_pruefen(b.get('raumstatus'), b.get('karte'))
    zeilen.extend(raum_zeilen)
    gruende.extend(raum_gruende)
    _startplatz(b, zeilen, gruende)
    _notaus(b, zeilen, gruende)
    _quellen(b, zeilen, gruende, freikommen, annaeherung)
    _ziele(b, zeilen, gruende, freikommen)
    _app(b, zeilen, gruende)
    # Paket Annäherung: der andere Kollisionsmonitor (ohne die Option wie vorher)
    if annaeherung:
        polygon, grenze = _monitor_annaeherung(b, zeilen, gruende, freikommen)
        if freikommen:
            _zurueck_sicht(b, zeilen, gruende)
        if not einparken:
            gruende.append(ANNAEHERUNG_GRUND)
    else:
        polygon, grenze = _monitor(b, zeilen, gruende)
    _tempo(b, zeilen, gruende, freikommen, annaeherung)
    _glaetter_ausgabe(b, mit_antrieb, zeilen, gruende, hinweise)
    # Anfahrzeit des Antriebs: mit Antrieb, und immer, wenn base_hardware im Netz ist
    # (auch wenn der Modus wegen eines zweiten Lesers unklar ist)
    _anfahrverhalten(b, mit_antrieb or ANTRIEB_KNOTEN in (b.get('knoten') or []), zeilen,
                     gruende)
    _laser(b, polygon, grenze, zeilen, gruende, annaeherung)
    _fahrbefehle(b, antrieb, zeilen, gruende, wiederfinden, heck, freikommen, weiterfahren,
                 annaeherung)
    _tor(b, antrieb, zeilen, gruende, freikommen, annaeherung)
    _simzeit(b, zeilen, gruende, freikommen)
    _nav2(b, zeilen, gruende)
    _umfahren(b, zeilen, gruende, freikommen, einparken)
    _regler(b, zeilen, gruende)
    _mission(b, gebunden, zeilen, gruende, weiterfahren)
    if freikommen:
        _freikommen(b, mit_antrieb, zeilen, gruende)
    _einparken(b, einparken, zeilen, gruende)
    zeilen.extend(hinweise)
    if gruende:
        zeilen.append('NICHT BEREIT: ' + '; '.join(gruende))
        return False, zeilen
    if antrieb:
        zeilen.append('Mit Antrieb: Raumauftrag nur mit der festgehaltenen Freigabe des Auftrags '
                      '(docs/handkartierung/AUFTRAG.md); NOT-AUS der App bereit.')
    zeilen.append('BEREIT (mit Antrieb)' if antrieb else 'BEREIT (ohne Antrieb)')
    return True, zeilen


# ---------------------------------------------------------------------------
#  ROS-Teil
# ---------------------------------------------------------------------------

def _gier(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def karte_aus_nachricht(nachricht) -> dict:
    """nav_msgs/OccupancyGrid -> Karte für freiraum_m, mit Fingerabdruck.

    Fingerabdruck wie der Kartenspeicher (amadeus_map_identity, wie
    karte_ansehen_probe.py); None, wenn er nicht berechenbar ist.
    """
    info = nachricht.info
    o = info.origin
    karte = {'breite': int(info.width), 'hoehe': int(info.height),
             'raster': float(info.resolution),
             'ursprung': (float(o.position.x), float(o.position.y), _gier(o.orientation)),
             'daten': nachricht.data, 'rahmen': str(nachricht.header.frame_id),
             'fingerprint': None}
    try:
        from amadeus_map_identity import compact_occupancy_cells, map_snapshot_fingerprint
        daten = nachricht.data
        roh = (bytes(daten.tobytes()) if hasattr(daten, 'tobytes')
               else bytes(int(v) & 0xff for v in daten))
        kompakt = compact_occupancy_cells(cells=roh, cell_count=karte['breite'] * karte['hoehe'])
        karte['fingerprint'] = map_snapshot_fingerprint(
            width=karte['breite'], height=karte['hoehe'], resolution=float(info.resolution),
            frame_id=nachricht.header.frame_id,
            origin=(float(o.position.x), float(o.position.y), float(o.position.z),
                    float(o.orientation.x), float(o.orientation.y), float(o.orientation.z),
                    float(o.orientation.w)),
            compact_cells=kompakt)
    except (ImportError, ValueError, TypeError, AttributeError, OverflowError):
        pass                                       # ohne Fingerabdruck: nicht bereit
    return karte


def _parameterwert(wert):
    """rcl_interfaces/ParameterValue -> Python (None = nicht gesetzt)."""
    art = int(wert.type)
    if art == 1:
        return bool(wert.bool_value)
    if art == 2:
        return int(wert.integer_value)
    if art == 3:
        return float(wert.double_value)
    if art == 4:
        return str(wert.string_value)
    if art == 6:
        return [bool(v) for v in wert.bool_array_value]
    if art == 7:
        return [int(v) for v in wert.integer_array_value]
    if art == 8:
        return [float(v) for v in wert.double_array_value]
    if art == 9:
        return [str(v) for v in wert.string_array_value]
    return None


def _parameter(namen: Sequence[str], antwort) -> Optional[dict]:
    """Antwort von get_parameters -> {Name: Wert}; None, wenn sie nicht vollständig ist.

    rclcpp antwortet leer, sobald ein Name nicht deklariert ist (fail closed).
    """
    if antwort is None or len(antwort.values) != len(namen):
        return None
    return {name: _parameterwert(wert) for name, wert in zip(namen, antwort.values)}


def _schalter(antwort):
    """Antwort von get_parameters für genau einen Namen -> Wert.

    Leere Antwort: der Name ist nicht deklariert (NICHT_DEKLARIERT); mehr
    als ein Wert: None (nicht lesbar).
    """
    if len(antwort.values) == 0:
        return NICHT_DEKLARIERT
    return _parameterwert(antwort.values[0]) if len(antwort.values) == 1 else None


def simzeit_auswerten(antwort, deklariert):
    """Antwort von get_parameters für [use_sim_time] -> True/False, NICHT_DEKLARIERT oder None.

    Leer (rclcpp) oder ein Wert ohne Typ (rclpy, PARAMETER_NOT_SET) heißt
    nur dann nicht deklariert, wenn list_parameters den Namen nicht kennt
    (``deklariert``: die gelisteten Namen, None ohne Antwort); sonst None.
    Keine Antwort oder mehr als ein Wert: None (nicht lesbar).
    """
    if antwort is None:
        return None
    werte = list(antwort.values)
    if len(werte) == 0 or (len(werte) == 1 and int(werte[0].type) == 0):
        return NICHT_DEKLARIERT if deklariert is not None and SIMZEIT not in deklariert else None
    return _parameterwert(werte[0]) if len(werte) == 1 else None


def einzelparameter_auswerten(name: str, antwort, deklariert):
    """Antwort von get_parameters für genau [name] -> Wert, NICHT_DEKLARIERT oder None.

    Wie simzeit_auswerten, für einen beliebigen Namen (Schalter des Pakets
    Wiederfinden): leer (rclcpp, rclpy in Jazzy) oder ein Wert ohne Typ
    (rclpy in Humble, PARAMETER_NOT_SET) heißt nur dann nicht deklariert,
    wenn list_parameters den Namen nicht kennt (``deklariert``: die
    gelisteten Namen, None ohne Antwort); sonst None (nicht lesbar).
    """
    if antwort is None:
        return None
    werte = list(antwort.values)
    if len(werte) == 0 or (len(werte) == 1 and int(werte[0].type) == 0):
        return NICHT_DEKLARIERT if deklariert is not None and name not in deklariert else None
    return _parameterwert(werte[0]) if len(werte) == 1 else None


def schalter_auswerten(antworten: dict, deklariert) -> dict:
    """Antworten von get_parameters je Schalter -> {Name: Wert, NICHT_DEKLARIERT oder None}.

    Leer antwortet rclcpp, wenn der Name nicht deklariert ist, aber auch,
    wenn er deklariert ist und keinen Wert hat. NICHT_DEKLARIERT gilt deshalb
    nur, wenn list_parameters den Namen nicht kennt (``deklariert``: die
    gelisteten Namen, None ohne Antwort); sonst None (nicht lesbar). Ein
    Name ohne Antwort fehlt in ``antworten`` und im Ergebnis.
    """
    werte = {}
    for name, antwort in antworten.items():
        wert = _schalter(antwort)
        if wert is NICHT_DEKLARIERT and (deklariert is None or name in deklariert):
            wert = None
        werte[name] = wert
    return werte


def _dienste(rclpy, knoten, anfragen: dict, frist_s: float) -> dict:
    """Dienste gleichzeitig anfragen.

    ``anfragen``: {Schlüssel: (Typ, Name, Anfrage)} -> {Schlüssel: Antwort}; wer bis
    zur Frist nicht antwortet, fehlt im Ergebnis.
    """
    ende = time.monotonic() + frist_s
    kunden = {k: knoten.create_client(typ, name) for k, (typ, name, _) in anfragen.items()}
    zukunft = {}
    try:
        while time.monotonic() < ende:
            for k, kunde in kunden.items():
                if k not in zukunft and kunde.service_is_ready():
                    zukunft[k] = kunde.call_async(anfragen[k][2])
            if len(zukunft) == len(kunden) and all(z.done() for z in zukunft.values()):
                break
            rclpy.spin_once(knoten, timeout_sec=0.05)
        return {k: z.result() for k, z in zukunft.items()
                if z.done() and z.exception() is None and z.result() is not None}
    finally:
        for kunde in kunden.values():
            knoten.destroy_client(kunde)


def graph_angaben(knoten, eigen: str) -> tuple[dict, dict]:
    """Aus dem Graphen (nur lesen): (Angaben je ros2-Kommando, Kunden je Aktion).

    Angaben: {Knoten „_ros2cli_…“: {'sendet': Themen ohne STANDARD_SENDER,
    'aktionen': Aktionen, deren Kunde er ist (Abonnement oder Dienst unter
    …/_action/), 'dienste': gerufene Dienste außer lesenden} oder None, wenn
    nicht lesbar (etwa gerade beendet)}. Kunden: {Aktion: (Abonnenten von
    …/_action/feedback, von …/_action/status)}, wie rcl_action Kunden erkennt.
    Mit den Aufrufen des Graphen, die rclpy auch in Humble hat.
    """
    angaben: dict = {}
    for name, namensraum in knoten.get_node_names_and_namespaces():
        if name == eigen or not name.startswith(ROS2CLI):
            continue
        try:
            sendet = {t for t, _ in knoten.get_publisher_names_and_types_by_node(name, namensraum)}
            liest = {t for t, _ in
                     knoten.get_subscriber_names_and_types_by_node(name, namensraum)}
            ruft = {d for d, _ in knoten.get_client_names_and_types_by_node(name, namensraum)}
        except Exception:  # noqa: BLE001 - verschwunden oder nicht lesbar: nicht nachweisbar
            angaben[name] = None
            continue
        neu = {'sendet': sorted(sendet - set(STANDARD_SENDER)),
               'aktionen': sorted({t.split(AKTION_TEIL)[0] for t in liest | ruft
                                   if AKTION_TEIL in t}),
               'dienste': sorted(d for d in ruft
                                 if AKTION_TEIL not in d and not d.endswith(LESENDE_DIENSTE))}
        if name in angaben:                # gleicher Name in zwei Namensräumen: beide zählen
            if angaben[name] is None:
                continue
            neu = {k: sorted(set(neu[k]) | set(angaben[name][k])) for k in neu}
        angaben[name] = neu

    def namen(thema):
        return [i.node_name for i in knoten.get_subscriptions_info_by_topic(thema)
                if i.node_name != eigen]
    kunden = {aktion: (namen(aktion + AKTION_TEIL + 'feedback'),
                       namen(aktion + AKTION_TEIL + 'status'))
              for aktion in tuple(AKTIONS_KUNDEN) + (FREIKOMMEN_AKTION,)}
    return angaben, kunden


def aktionsserver_lesen(knoten, eigen: str) -> Optional[dict]:
    """Server der Aktionen in EINPARKEN_AKTIONEN: Sender von …/_action/status (wie rcl_action).

    None, wenn der Graph die Frage nicht beantwortet (jede Ausnahme): Die
    Prüfung liest bei jedem --zustand, auch während einer Fahrt; sie soll dann
    „nicht lesbar“ melden und nicht mit einer Fehlermeldung enden.
    """
    try:
        return {aktion: sorted(i.node_name for i in knoten.get_publishers_info_by_topic(
            aktion + AKTION_TEIL + 'status') if i.node_name != eigen)
            for aktion in EINPARKEN_AKTIONEN}
    except Exception:  # noqa: BLE001 - nicht lesbar statt Absturz der Prüfung
        return None


def dienstserver_lesen(knoten, eigen: str) -> Optional[dict]:
    """Server der Dienste in EINPARKEN_DIENSTE: Knoten, die sie anbieten.

    Ein Knoten, der zwischen der Liste und der Abfrage verschwindet (rclpy
    wirft dann), bietet nichts an und wird übersprungen. Scheitert schon die
    Liste der Knoten: None (nicht lesbar), nie eine Fehlermeldung der Prüfung.
    """
    aus = {dienst: [] for dienst in EINPARKEN_DIENSTE}
    try:
        alle = list(knoten.get_node_names_and_namespaces())
    except Exception:  # noqa: BLE001 - nicht lesbar statt Absturz der Prüfung
        return None
    for name, raum in alle:
        if name == eigen:
            continue
        try:
            dienste = list(knoten.get_service_names_and_types_by_node(name, raum))
        except Exception:  # noqa: BLE001 - Knoten inzwischen weg: bietet nichts an
            continue
        for dienst, _typen in dienste:
            if dienst in aus:
                aus[dienst].append(name)
    return {dienst: sorted(namen) for dienst, namen in aus.items()}


def graph_kennenlernen(sekunden: float) -> dict:
    """Den Graphen der Domäne kennenlernen, bevor die Raumfahrt startet (nur lesen)."""
    import rclpy

    rclpy.init()
    knoten = rclpy.create_node(f'{EIGENER_KNOTEN}vor_start_{uuid.uuid4().hex[:6]}')
    try:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            rclpy.spin_once(knoten, timeout_sec=0.1)
        eigen = knoten.get_name()

        def namen(infos):
            return [i.node_name for i in infos if i.node_name != eigen]
        themen = {name for name, _ in knoten.get_topic_names_and_types()}
        pruefen_themen = ({t for t in themen if t.startswith(FAHRBEFEHL_PRAEFIX)}
                          | {'/cmd_vel'} | set(SENDEVERBOT_VOR_START))
        endpunkte = {t: (namen(knoten.get_publishers_info_by_topic(t)),
                         namen(knoten.get_subscriptions_info_by_topic(t)))
                     for t in sorted(pruefen_themen)}
        angaben, kunden = graph_angaben(knoten, eigen)
        return {'endpunkte': endpunkte,
                'knoten': [n for n in knoten.get_node_names() if n != eigen],
                'knoten_angaben': angaben, 'aktionskunden': kunden}
    finally:
        knoten.destroy_node()
        rclpy.shutdown()


def schalter_paare(wiederfinden: str = 'aus') -> list:
    """Schalter des Pakets Wiederfinden, die beobachte einzeln abfragt: (Knoten, Name).

    Die der Stufen immer (auch mit aus: eine höhere Stufe wäre ein Grund), den
    des Zusatzes bewegung_scharf nur mit den Stufen, mit denen er gilt, den
    des Zusatzes heck_bestaetigt am Fahrtor immer (ein Tor mit dem Schalter
    ohne den Zusatz ist ein Grund) und am Umsehen-Knoten mit umsehen (nur
    dann läuft er); dessen Schalter der Stufe selbst ebenso erst ab umsehen
    (stufenschalter). Mit selbst dazu die Werte aus WIEDERFINDEN_WERTE.
    """
    rang = wiederfinden_rang(wiederfinden)
    return ([(k, n) for k, n, _ab in stufenschalter(wiederfinden)]
            + [(k, n) for k, n, _soll, ab in WIEDERFINDEN_WERTE if rang >= wiederfinden_rang(ab)]
            + ([BEWEGUNG_SCHARF_SCHALTER] if wiederfinden in BEWEGUNG_SCHARF_STUFEN else [])
            + [HECK_SCHALTER_TOR]
            + ([HECK_SCHALTER_KNOTEN] if wiederfinden in HECK_STUFEN else []))


def beobachte(sammeln_s: float, anstossen: bool = True, wiederfinden: str = 'aus',
              freikommen: bool = False, annaeherung: bool = False,
              weiterfahren: bool = False, sensorheilung: bool = False) -> dict:
    """Ein ROS-Knoten sammelt alles für bewerte_zustand.

    Die Lage von Amadeus (/robot_map_manager/robot_pose) wird nur im Speicher
    gehalten, um den Freiraum am Startplatz zu rechnen, nie ausgegeben; Karte
    und Scan dienen nur zum Messen von Freiraum und Laserpunkten. Fehlt die
    Bindung des Raumspeichers (bindung_anstossen_noetig) und ist ``anstossen``
    gesetzt, geht GENAU EINMAL „list“ an den Kartenspeicher (einzige
    schreibende Handlung); danach wird noch einmal gesammelt. Zeilen dazu
    stehen unter ``vorab``. Die Schalter des Pakets Wiederfinden (an
    Lokalisierer, Wächter und mission_manager) und die Sender und Empfänger
    seiner Themen liest es immer (auch mit aus: eine höhere Stufe wäre ein
    Grund); die Lageprüfung abonniert es nur ab beobachten (ihre Lage wird
    nie ausgegeben). Den Schalter des Zusatzes bewegung_scharf
    (BEWEGUNG_SCHARF_SCHALTER) fragt es nur mit pruefen, suchen und umsehen,
    den des Zusatzes heck_bestaetigt am Fahrtor (HECK_SCHALTER_TOR) immer und
    am Umsehen-Knoten (HECK_SCHALTER_KNOTEN) mit umsehen. Paket Freikommen:
    Sender und Empfänger seiner Themen und die Kunden von /freikommen liest es
    immer; mit dem Schalter dazu allow_freikommen des Fahrtors, die Stände von
    Fahrtor und Knoten, use_sim_time des Knotens und das Produkt des Glätters
    mit nav2_freikommen.yaml. Einparken: die Server der Aktion des Planers
    (EINPARKEN_AKTIONEN) liest es immer. Paket Annäherung: mit dem Schalter die
    Einstellung und die Schalter des Kollisionsmonitors mit Annäherung
    (ANNAEHERUNG_MONITOR_PARAMETER, ANNAEHERUNG_MONITOR_SCHALTER) statt der mit
    StopVorne. Die Startschalter aus KONZEPT 10.42 liest es immer
    (startschalter_paare), mit ``weiterfahren`` und ``sensorheilung`` dazu ihre
    übrigen Werte.
    """
    # Schalter, die einzeln gefragt werden: die der Stufen immer, der Zusatz
    # bewegung_scharf nur mit den Stufen, mit denen er gilt.
    wf_paare = schalter_paare(wiederfinden)
    monitor_namen = ANNAEHERUNG_MONITOR_PARAMETER if annaeherung else MONITOR_PARAMETER
    if annaeherung and freikommen:
        monitor_namen += tuple(n for n in ZURUECK_MONITOR_SOLL if n not in monitor_namen)
    monitor_schalter = ANNAEHERUNG_MONITOR_SCHALTER if annaeherung else MONITOR_SCHALTER
    import rclpy
    from geometry_msgs.msg import PoseStamped
    from lifecycle_msgs.srv import GetState
    from nav_msgs.msg import OccupancyGrid, Odometry
    from rcl_interfaces.srv import GetParameters, ListParameters
    from rclpy.qos import (DurabilityPolicy, QoSProfile, ReliabilityPolicy,
                           qos_profile_sensor_data)
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import Bool, String
    import tf2_ros

    rclpy.init()
    knoten = rclpy.create_node(f'{EIGENER_KNOTEN}{uuid.uuid4().hex[:8]}')
    letzte: dict = {}
    zaehler = {'odom': 0, 'pose': 0}
    antworten_liste: dict = {}
    try:
        fest = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                          durability=DurabilityPolicy.TRANSIENT_LOCAL)
        normal = QoSProfile(depth=10)
        puffer = tf2_ros.Buffer()
        tf2_ros.TransformListener(puffer, knoten)   # hängt am Knoten (wie kartiersitzung)

        def merke(schluessel, wert):
            letzte[schluessel] = (time.monotonic(), wert)

        def als_json(text):
            try:
                wert = json.loads(text)
            except (TypeError, ValueError, RecursionError):
                return None
            return wert if isinstance(wert, dict) else None

        def odom(_):
            zaehler['odom'] += 1
            merke('odom', None)                  # nur Zeit und Anzahl

        def lage(m):
            zaehler['pose'] += 1
            merke('pose', None)
            # nur für den Freiraum am Startplatz, nie ausgegeben
            letzte['lage'] = (m.header.frame_id, m.pose.position.x, m.pose.position.y)

        def kartenstatus(m):
            merke('kartenstatus', m.data)
            daten = als_json(m.data)
            if daten is not None and daten.get('request_id') is not None:
                antworten_liste[daten.get('request_id')] = daten

        knoten.create_subscription(Odometry, '/odom', odom, qos_profile_sensor_data)
        knoten.create_subscription(PoseStamped, '/robot_map_manager/robot_pose', lage, normal)
        knoten.create_subscription(String, HWT_STATUS,
                                   lambda m: merke('hwt', als_json(m.data)), normal)
        knoten.create_subscription(Bool, WIEDERGEFUNDEN,
                                   lambda m: merke('lok_bereit', bool(m.data)), normal)
        knoten.create_subscription(String, '/localization/status_json',
                                   lambda m: merke('lok_status', als_json(m.data)), fest)
        knoten.create_subscription(String, KARTENSTATUS, kartenstatus, fest)
        knoten.create_subscription(String, '/semantic_map/status_json',
                                   lambda m: merke('raumstatus', m.data), fest)
        knoten.create_subscription(OccupancyGrid, '/map',
                                   lambda m: merke('karte', karte_aus_nachricht(m)), fest)
        knoten.create_subscription(Bool, NOTAUS, lambda m: merke('estop', bool(m.data)), fest)
        knoten.create_subscription(LaserScan, MONITOR_LASERTHEMA, lambda m: merke('scan', m),
                                   qos_profile_sensor_data)
        knoten.create_subscription(String, MISSIONSSTATUS,
                                   lambda m: merke('mission', als_json(m.data)), fest)
        if freikommen:
            # Stände des Pakets Freikommen (Fahrtor 5 Hz, Knoten dauerhaft 2 Hz)
            knoten.create_subscription(
                String, FREIKOMMEN_TOR_STAND,
                lambda m: merke('freikommen_tor_stand', als_json(m.data)), normal)
            knoten.create_subscription(
                String, FREIKOMMEN_STAND,
                lambda m: merke('freikommen_stand', als_json(m.data)), fest)
        sicht: list = []
        if freikommen and annaeherung:
            # Womit der Kollisionsmonitor rechnet (_zurueck_sicht), je Fahrbefehl eine Meldung
            from geometry_msgs.msg import PolygonStamped
            knoten.create_subscription(
                PolygonStamped, ZURUECK_SICHT,
                lambda m: sicht.append((time.monotonic(), kontur_ist_voll(m))), normal)
        if wiederfinden != 'aus':
            # Letzte Probe der laufenden Lageprüfung (QoS wie der Lokalisierer sendet)
            knoten.create_subscription(String, LAGEPRUEFUNG,
                                       lambda m: merke('lagepruefung', als_json(m.data)), fest)

        def drehen_bis(ende):
            while time.monotonic() < ende:
                rclpy.spin_once(knoten, timeout_sec=0.05)

        def parameter_anfrage(namen_liste):
            anfrage = GetParameters.Request()
            anfrage.names = list(namen_liste)
            return anfrage

        def sammle() -> dict:
            drehen_bis(time.monotonic() + WARMLAUF_S)      # Graph und gehaltene Meldungen
            zaehler['odom'] = zaehler['pose'] = 0
            beginn = time.monotonic()
            drehen_bis(beginn + sammeln_s)
            sekunden = time.monotonic() - beginn
            anzahl = dict(zaehler)                          # Fenster zu: Raten zählen bis hier
            monitor_sicht = sicht_auswerten(sicht, beginn, beginn + sekunden)

            eigen = knoten.get_name()

            def namen(infos):
                return [i.node_name for i in infos if i.node_name != eigen]
            themen = {name for name, _ in knoten.get_topic_names_and_types()}
            endpunkte = {t: (namen(knoten.get_publishers_info_by_topic(t)),
                             namen(knoten.get_subscriptions_info_by_topic(t)))
                         for t in sorted({t for t in themen if t.startswith(FAHRBEFEHL_PRAEFIX)}
                                         | set(ERWARTETE_SENDER) | set(HECK_SENDER)
                                         | set(FREIKOMMEN_SENDER) | set(FREIKOMMEN_QUELLEN)
                                         | set(ZURUECK_QUELLEN) | set(STATUS_QUELLEN)
                                         | set(WIEDERFINDEN_QUELLEN)
                                         | set(WIEDERFINDEN_EMPFAENGER)
                                         | {NOTAUS, NOTAUS_ANFORDERUNG, ZIELTHEMA, STARTLAGE})}
            alle_knoten = [n for n in knoten.get_node_names() if n != eigen]
            knoten_angaben, aktionskunden = graph_angaben(knoten, eigen)
            aktionsserver = aktionsserver_lesen(knoten, eigen)
            dienstserver = dienstserver_lesen(knoten, eigen)

            laser_tf, tf_fehler = None, None
            scan_msg = letzte.get('scan', (None, None))[1]
            if scan_msg is not None:
                rahmen = scan_msg.header.frame_id
                ende = time.monotonic() + 1.0
                while (time.monotonic() < ende
                       and not puffer.can_transform('base_link', rahmen, Time())):
                    rclpy.spin_once(knoten, timeout_sec=0.05)
                try:
                    t = puffer.lookup_transform('base_link', rahmen, Time())
                    v, r = t.transform.translation, t.transform.rotation
                    laser_tf = ((v.x, v.y, v.z), (r.x, r.y, r.z, r.w))
                except Exception as fehler:  # noqa: BLE001 - jede TF-Ausnahme: keine Montagepose
                    tf_fehler = type(fehler).__name__

            anfragen = {('zustand', n): (GetState, f'/{n}/get_state', GetState.Request())
                        for n in LEBENSZYKLUS_KNOTEN}
            anfragen[('parameter', MONITOR)] = (GetParameters, f'/{MONITOR}/get_parameters',
                                                parameter_anfrage(monitor_namen))
            # Schalter einzeln: ein nicht deklarierter Name leert sonst die ganze
            # Antwort; list_parameters bestätigt, dass er wirklich fehlt.
            for name in monitor_schalter:
                anfragen[('schalter', name)] = (GetParameters, f'/{MONITOR}/get_parameters',
                                                parameter_anfrage([name]))
            namen_anfrage = ListParameters.Request()
            namen_anfrage.prefixes = sorted({name.split('.')[0] for name in monitor_schalter})
            namen_anfrage.depth = ListParameters.Request.DEPTH_RECURSIVE
            anfragen[('namen', MONITOR)] = (ListParameters, f'/{MONITOR}/list_parameters',
                                            namen_anfrage)
            anfragen[('parameter', GLAETTER)] = (GetParameters, f'/{GLAETTER}/get_parameters',
                                                 parameter_anfrage(GLAETTER_PARAMETER))
            tor_namen = TOR_PARAMETER + (tuple(TOR_FREIKOMMEN_SOLL) if freikommen else ()) + (
                tuple(ZURUECK_TOR_SOLL) if freikommen and annaeherung else ())
            anfragen[('parameter', 'tor')] = (GetParameters,
                                              '/cmd_vel_mission_gate/get_parameters',
                                              parameter_anfrage(tor_namen))
            anfragen[('parameter', 'app')] = (GetParameters, f'/{APP_KNOTEN}/get_parameters',
                                              parameter_anfrage(APP_PARAMETER))
            anfragen[('parameter', NAVIGATOR)] = (
                GetParameters, f'/{NAVIGATOR}/get_parameters',
                parameter_anfrage(NAVIGATOR_PARAMETER))
            anfragen[('parameter', AUFTRAGSDIENST)] = (
                GetParameters, f'/{AUFTRAGSDIENST}/get_parameters',
                parameter_anfrage(AUFTRAG_PARAMETER))
            anfragen[('parameter', 'global_ebenen')] = (
                GetParameters, f'/{GLOBALE_KOSTENKARTE}/get_parameters',
                parameter_anfrage(GLOBAL_EBENEN))
            anfragen[('parameter', 'global_laser')] = (
                GetParameters, f'/{GLOBALE_KOSTENKARTE}/get_parameters',
                parameter_anfrage(GLOBAL_LASER))
            anfragen[('parameter', REGLER)] = (
                GetParameters, f'/{REGLER}/get_parameters', parameter_anfrage(REGLER_PARAMETER))
            simzeit_knoten = SIMZEIT_KNOTEN + ((FREIKOMMEN_KNOTEN,) if freikommen else ())
            for name in simzeit_knoten:
                anfragen[('simzeit', name)] = (GetParameters, f'/{name}/get_parameters',
                                               parameter_anfrage([SIMZEIT]))
                simzeit_namen = ListParameters.Request()
                simzeit_namen.prefixes = [SIMZEIT]
                simzeit_namen.depth = ListParameters.Request.DEPTH_RECURSIVE
                anfragen[('simzeit_namen', name)] = (ListParameters, f'/{name}/list_parameters',
                                                     simzeit_namen)
            # Paket Wiederfinden: je Schalter einzeln, mit list_parameters gegengeprüft
            for name_knoten, name in wf_paare:
                anfragen[('wf_schalter', name_knoten, name)] = (
                    GetParameters, f'/{name_knoten}/get_parameters', parameter_anfrage([name]))
                wf_namen = ListParameters.Request()
                wf_namen.prefixes = [name]
                wf_namen.depth = ListParameters.Request.DEPTH_RECURSIVE
                anfragen[('wf_namen', name_knoten, name)] = (
                    ListParameters, f'/{name_knoten}/list_parameters', wf_namen)
            # KONZEPT 10.42: Startschalter, ebenso einzeln und gegengeprüft
            start_paare = startschalter_paare(weiterfahren, ANTRIEB_KNOTEN in alle_knoten,
                                              sensorheilung)
            for name_knoten, name in start_paare:
                anfragen[('start_schalter', name_knoten, name)] = (
                    GetParameters, f'/{name_knoten}/get_parameters', parameter_anfrage([name]))
                start_namen = ListParameters.Request()
                start_namen.prefixes = [name]
                start_namen.depth = ListParameters.Request.DEPTH_RECURSIVE
                anfragen[('start_namen', name_knoten, name)] = (
                    ListParameters, f'/{name_knoten}/list_parameters', start_namen)
            antworten = _dienste(rclpy, knoten, anfragen, DIENST_FRIST_S)

            jetzt = time.monotonic()

            def alter(schluessel):
                return (None if schluessel not in letzte
                        else max(0.0, jetzt - letzte[schluessel][0]))

            def wert(schluessel):
                return letzte.get(schluessel, (None, None))[1]

            scan = None
            if scan_msg is not None:
                scan = {'ranges': list(scan_msg.ranges), 'angle_min': scan_msg.angle_min,
                        'angle_increment': scan_msg.angle_increment,
                        'range_min': scan_msg.range_min, 'range_max': scan_msg.range_max,
                        'rahmen': scan_msg.header.frame_id}
            return {
                'sekunden': sekunden,
                'knoten': alle_knoten,
                'knoten_angaben': knoten_angaben, 'aktionskunden': aktionskunden,
                'aktionsserver': aktionsserver, 'dienstserver': dienstserver,
                'odom_anzahl': anzahl['odom'], 'odom_alter_s': alter('odom'),
                'hwt': wert('hwt'), 'hwt_alter_s': alter('hwt'),
                'lok_bereit': wert('lok_bereit'), 'lok_bereit_alter_s': alter('lok_bereit'),
                'lok_status': wert('lok_status'),
                'pose_anzahl': anzahl['pose'], 'pose_alter_s': alter('pose'),
                'lage': letzte.get('lage'),
                'kartenstatus': wert('kartenstatus'),
                'kartenstatus_alter_s': alter('kartenstatus'),
                'raumstatus': wert('raumstatus'), 'raumstatus_alter_s': alter('raumstatus'),
                'karte': wert('karte'),
                'estop': wert('estop'), 'estop_alter_s': alter('estop'),
                'endpunkte': endpunkte,
                'lebenszyklus': {n: (antworten[('zustand', n)].current_state.label
                                     if ('zustand', n) in antworten else None)
                                 for n in LEBENSZYKLUS_KNOTEN},
                'monitor_parameter': _parameter(monitor_namen,
                                                antworten.get(('parameter', MONITOR))),
                'monitor_schalter': schalter_auswerten(
                    {name: antworten[('schalter', name)] for name in monitor_schalter
                     if ('schalter', name) in antworten},
                    None if ('namen', MONITOR) not in antworten
                    else set(antworten[('namen', MONITOR)].result.names)),
                'glaetter_parameter': _parameter(GLAETTER_PARAMETER,
                                                 antworten.get(('parameter', GLAETTER))),
                'glaetter_soll': glaetter_aus_profil(
                    (nav2_profil(), NAV2_UEBERLAGE)
                    + ((NAV2_FREIKOMMEN,) if freikommen else ())),
                'tor_parameter': _parameter(tor_namen, antworten.get(('parameter', 'tor'))),
                'simzeit': {name: simzeit_auswerten(
                    antworten.get(('simzeit', name)),
                    None if ('simzeit_namen', name) not in antworten
                    else set(antworten[('simzeit_namen', name)].result.names))
                    for name in simzeit_knoten if ('simzeit', name) in antworten},
                'app_parameter': _parameter(APP_PARAMETER, antworten.get(('parameter', 'app'))),
                'navigator_parameter': _parameter(
                    NAVIGATOR_PARAMETER, antworten.get(('parameter', NAVIGATOR))),
                'auftrag_parameter': _parameter(
                    AUFTRAG_PARAMETER, antworten.get(('parameter', AUFTRAGSDIENST))),
                'global_ebenen': _parameter(
                    GLOBAL_EBENEN, antworten.get(('parameter', 'global_ebenen'))),
                'global_laser': _parameter(
                    GLOBAL_LASER, antworten.get(('parameter', 'global_laser'))),
                'regler_parameter': _parameter(
                    REGLER_PARAMETER, antworten.get(('parameter', REGLER))),
                'app_soll': app_sendeliste(),
                'app_soll_lesen': app_leseliste(),
                'fussabdruck': fussabdruck_aus_profil(nav2_profil()),
                'scan': scan, 'scan_alter_s': alter('scan'),
                'laser_tf': laser_tf, 'laser_tf_fehler': tf_fehler,
                'mission': wert('mission'), 'mission_alter_s': alter('mission'),
                'wiederfinden_schalter': {
                    (k, n): einzelparameter_auswerten(
                        n, antworten[('wf_schalter', k, n)],
                        None if ('wf_namen', k, n) not in antworten
                        else set(antworten[('wf_namen', k, n)].result.names))
                    for k, n in wf_paare if ('wf_schalter', k, n) in antworten},
                'startschalter': {
                    (k, n): einzelparameter_auswerten(
                        n, antworten[('start_schalter', k, n)],
                        None if ('start_namen', k, n) not in antworten
                        else set(antworten[('start_namen', k, n)].result.names))
                    for k, n in start_paare if ('start_schalter', k, n) in antworten},
                'lagepruefung': wert('lagepruefung'),
                'lagepruefung_alter_s': alter('lagepruefung'),
                'freikommen_tor_stand': wert('freikommen_tor_stand'),
                'freikommen_tor_stand_alter_s': alter('freikommen_tor_stand'),
                'freikommen_stand': wert('freikommen_stand'),
                'freikommen_stand_alter_s': alter('freikommen_stand'),
                'monitor_sicht': monitor_sicht,
                'rueckwaerts_probe': getattr(freikommen_spur, 'RUECKWAERTS_PROBE', None),
            }

        def liste_senden() -> tuple[bool, list[str]]:
            """GENAU EINMAL „list“ an den Kartenspeicher; -> (gesendet, Zeilen)."""
            sender = knoten.create_publisher(String, KARTENBEFEHL, QoSProfile(depth=10))
            ende = time.monotonic() + VERBINDEN_S
            while time.monotonic() < ende and sender.get_subscription_count() < 1:
                rclpy.spin_once(knoten, timeout_sec=0.05)
            if sender.get_subscription_count() < 1:
                return False, [f'Bindung NICHT angestoßen: niemand empfängt {KARTENBEFEHL} '
                               '(Kartenspeicher?)']
            anfrage = f'raumfahrt-pruefen-{uuid.uuid4().hex[:12]}'
            sender.publish(String(data=json.dumps({'command': 'list', 'request_id': anfrage},
                                                  separators=(',', ':'))))
            zeilen = ['Bindung angestoßen (list an den Kartenspeicher)']
            ende = time.monotonic() + ANTWORT_S
            while time.monotonic() < ende and anfrage not in antworten_liste:
                rclpy.spin_once(knoten, timeout_sec=0.05)
            antwort = antworten_liste.get(anfrage)
            if antwort is None:
                zeilen.append(f'Kartenspeicher: keine Antwort auf die Liste in '
                              f'{zahl(ANTWORT_S, 0)} s')
            else:
                zeilen.append(f'Kartenspeicher: Antwort {kurz(antwort.get("last_operation"), 40)} '
                              f'({"ok" if antwort.get("ok") is True else "nicht ok"})')
            return True, zeilen

        b = sammle()
        if anstossen and bindung_anstossen_noetig(b):
            gesendet, vorab = liste_senden()
            if gesendet:
                b = sammle()
            b['vorab'] = vorab
        return b
    finally:
        knoten.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


# ---------------------------------------------------------------------------
#  Aufruf
# ---------------------------------------------------------------------------

def _sekunden(text: str) -> float:
    try:
        wert = float(text)
    except ValueError as fehler:
        raise argparse.ArgumentTypeError('Sekunden als Zahl angeben') from fehler
    if not math.isfinite(wert) or wert <= 0 or wert > 600:
        raise argparse.ArgumentTypeError('Sekunden größer 0 und höchstens 600')
    return wert


def _wiederfinden_stufe_argument(text: str) -> str:
    """--wiederfinden: nur die gebauten Stufen; die übrigen sind noch nicht gebaut."""
    if text in WIEDERFINDEN_GEBAUT:
        return text
    if text in WIEDERFINDEN_STUFEN:
        raise argparse.ArgumentTypeError(
            f'Stufe {text} ist noch nicht gebaut (prüfbar: ' + ', '.join(WIEDERFINDEN_GEBAUT)
            + ')')
    raise argparse.ArgumentTypeError('Stufe ' + ', '.join(WIEDERFINDEN_STUFEN[:-1]) + ' oder '
                                     + WIEDERFINDEN_STUFEN[-1] + f', nicht „{text}“')


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.split('\n')[0],
        epilog='Rückgabe: 0 frei bzw. BEREIT, 2 nicht frei bzw. NICHT BEREIT, '
               '3 ohne Fassung (--neueste-fassung). Einzige schreibende Handlung: '
               '--zustand schickt höchstens einmal „list“ an den Kartenspeicher, wenn die '
               'Bindung von Karte und Räumen fehlt.')
    art = p.add_mutually_exclusive_group(required=True)
    art.add_argument('--vor-start', action='store_true',
                     help='unmittelbar vor dem Start prüfen (start_raumfahrt.sh)')
    art.add_argument('--zustand', action='store_true',
                     help='den laufenden Start prüfen, vor jedem Raumauftrag (fehlt die Bindung: '
                          'genau einmal „list“ an den Kartenspeicher)')
    art.add_argument('--neueste-fassung', action='store_true',
                     help='NAME/VERSION der neuesten Fassung im Kartenspeicher (nur Anzeige)')
    modus = p.add_mutually_exclusive_group()
    modus.add_argument('--antrieb', action='store_true',
                       help='mit Antrieb (vor dem Start: Auftrag und Terminal; Zustand: '
                            'verlangt base_hardware)')
    modus.add_argument('--ohne-antrieb', action='store_true',
                       help='Zustand: verlangt den Betrieb ohne Antrieb')
    p.add_argument('--timeout', type=_sekunden, default=4.0,
                   help='Zustand: so lange sammeln (Sekunden, Vorgabe 4)')
    p.add_argument('--sekunden', type=_sekunden, default=4.0,
                   help='vor dem Start: so lange das Netz kennenlernen (Vorgabe 4)')
    p.add_argument('--start-pid', type=int,
                   help='vor dem Start: PID des Startskripts (ignoriertes SIGINT, auch ohne '
                        'Antrieb; mit Antrieb auch Vordergrund und SIGHUP); mit --antrieb '
                        'Pflicht')
    p.add_argument('--wiederfinden', type=_wiederfinden_stufe_argument, default='aus',
                   metavar='STUFE',
                   help='verlangte Stufe des Pakets Wiederfinden (wie start_raumfahrt.sh '
                        '--wiederfinden): aus (Vorgabe), beobachten, pruefen (nur ohne '
                        'Antrieb), suchen, umsehen oder selbst (alle drei auch mit Antrieb, '
                        'selbst nur mit --heck-bestaetigt); vor dem '
                        'Start und im Zustand muss genau sie laufen')
    p.add_argument('--bewegung-scharf', action='store_true',
                   help='verlangter Zusatz des Pakets Wiederfinden (wie start_raumfahrt.sh '
                        '--bewegung-scharf), nur mit --wiederfinden pruefen, suchen, '
                        'umsehen oder selbst: '
                        'Bewegung ohne Fahrbefehl entzieht die Standortfreigabe des Wächters '
                        '(unbidden_motion_loss true); gerades Schieben ohne Drehung bemerkt er '
                        'nicht')
    p.add_argument('--heck-bestaetigt', action='store_true',
                   help='verlangter Zusatz des Pakets Wiederfinden (wie start_raumfahrt.sh '
                        '--heck-bestaetigt), nur mit --wiederfinden umsehen oder selbst (dort '
                        'Pflicht): ' + HECK_HINWEIS + '; Fahrtor allow_look_around_unseen_rear und '
                        'Umsehen-Knoten rear_unseen_confirmed true')
    p.add_argument('--freikommen', action='store_true',
                   help='verlangter Schalter des Pakets Freikommen (wie start_raumfahrt.sh '
                        '--freikommen), nur mit --wiederfinden pruefen, suchen, umsehen oder '
                        'selbst: '
                        + FREIKOMMEN_HINWEIS + '; Knoten freikommen, Fahrtor allow_freikommen, '
                        'Glätter rückwärts bis 0,05 m/s, Baum mit Freikommen')
    p.add_argument('--einparken', action='store_true',
                   help='Einparken verlangt (Startargument einparken:=true, start_raumfahrt.sh '
                        '--einparken): ' + EINPARKEN_HINWEIS + '; Knoten tuerweg_planer '
                        'bietet Aktion des Planers und Prüfdienst an, planner_server die unter '
                        + EINPARKEN_PLANER_AKTION + ' und ' + EINPARKEN_PLANER_PRUEFUNG
                        + '. Ohne die Option darf das nicht sein.')
    p.add_argument('--annaeherung', action='store_true',
                   help='Paket Annäherung verlangt (Startargument annaeherung:=true, '
                        'start_raumfahrt.sh --annaeherung), nur mit --einparken: '
                        + ANNAEHERUNG_HINWEIS + '; Kollisionsmonitor mit Annaeherung und '
                        'StopKontur, Laserpunkte in der gepolsterten Kontur höchstens '
                        f'{ANNAEHERUNG_HALT_AB - 1}. Ohne die Option gilt StopVorne.')
    p.add_argument('--sensorheilung', action='store_true',
                   help='Selbstheilung der Sensoren verlangt (Startargument sensorheilung:=true, '
                        'start_raumfahrt.sh --sensorheilung; KONZEPT 10.42): '
                        + SENSORHEILUNG_HINWEIS)
    p.add_argument('--weiterfahren', action='store_true',
                   help='von selbst weiterfahren verlangt (Startargument weiterfahren:=true, '
                        'start_raumfahrt.sh --weiterfahren; KONZEPT 10.42), nur mit '
                        '--sensorheilung, --bewegung-scharf und --wiederfinden pruefen, '
                        'suchen, umsehen oder selbst: ' + WEITERFAHREN_HINWEIS)
    p.add_argument('--kartenspeicher', type=Path, default=pruefen.KARTENSPEICHER)
    p.add_argument('--proc', type=Path, default=Path('/proc'), help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.heck_bestaetigt and a.wiederfinden not in HECK_STUFEN:
        p.error(HECK_GRUND)
    if a.bewegung_scharf and a.wiederfinden not in BEWEGUNG_SCHARF_STUFEN:
        p.error(BEWEGUNG_SCHARF_GRUND)
    if a.freikommen and a.wiederfinden not in FREIKOMMEN_STUFEN:
        p.error(FREIKOMMEN_GRUND)
    if a.annaeherung and not a.einparken:
        p.error(ANNAEHERUNG_GRUND)
    if a.wiederfinden == 'selbst' and not a.heck_bestaetigt:
        p.error(SELBST_GRUND)
    if a.weiterfahren:
        fehlt = weiterfahren_gruende(a.wiederfinden, a.sensorheilung, a.bewegung_scharf)
        if fehlt:
            p.error('; '.join(fehlt))

    if a.neueste_fassung:
        wurzel = a.kartenspeicher.expanduser()
        name = neueste_fassung(wurzel)
        if name is None:
            print(f'ABBRUCH: Im Kartenspeicher {wurzel} liegt keine Fassung.', file=sys.stderr)
            return AUFRUF
        print(name)
        return FREI
    if a.vor_start:
        code, zeilen = vor_start(a.antrieb, proc=a.proc, start_pid=a.start_pid,
                                 sekunden=a.sekunden, wiederfinden=a.wiederfinden,
                                 bewegung_scharf=a.bewegung_scharf, heck=a.heck_bestaetigt,
                                 freikommen=a.freikommen, einparken=a.einparken,
                                 annaeherung=a.annaeherung, sensorheilung=a.sensorheilung,
                                 weiterfahren=a.weiterfahren)
        print('\n'.join(zeilen))
        return code
    erwartet = True if a.antrieb else (False if a.ohne_antrieb else None)
    try:
        beobachtung = beobachte(a.timeout, wiederfinden=a.wiederfinden,
                                freikommen=a.freikommen, annaeherung=a.annaeherung,
                                weiterfahren=a.weiterfahren,
                                sensorheilung=a.sensorheilung)
    except ImportError as fehler:
        print(f'NICHT BEREIT: ROS-Umgebung nicht geladen ({kurz(fehler, 100)})')
        return NICHT_BEREIT
    # Nach dem Sammeln: die Ausgabe des Starts bis jetzt (nur lesen)
    beobachtung['glaetter_protokoll'] = glaetter_protokoll(a.proc)
    for zeile in beobachtung.get('vorab') or []:
        print(zeile)
    bereit, zeilen = bewerte_zustand(beobachtung, erwartet, a.wiederfinden,
                                     a.bewegung_scharf, a.heck_bestaetigt, a.freikommen,
                                     a.einparken, a.annaeherung, a.sensorheilung,
                                     a.weiterfahren)
    print('\n'.join(zeilen))
    return BEREIT if bereit else NICHT_BEREIT


if __name__ == '__main__':
    sys.exit(main())

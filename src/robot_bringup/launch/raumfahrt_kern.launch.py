#!/usr/bin/env python3
# =====================================================================
#  raumfahrt_kern.launch.py  -  Karte, Wiederfinden, Nav2 und Schutzkette
#                               fuer die Raumfahrt (go_to_room)
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, Stufe K-6b
#  (docs/handkartierung/KONZEPT.md, Abschnitte 6, 9 und 10.6; MASTERPLAN
#  Abschnitt 11, Nachtrag 07.12.2026). Wird von raumfahrt.launch.py
#  eingebunden; allein nur fuer Tests und die Simulation. Laser, Kreisel,
#  Radsensoren, EKF und Antrieb kommen aus raumfahrt_basis.launch.py.
#
#  Startet, gestaffelt wie nav_localized.launch.py (auf dem Jetson liefen
#  Lifecycle-Dienste sonst in Fast-DDS-Zeitueberschreitungen):
#     0 s  karte_ansehen.launch.py (unveraendert): Kartenserver mit der
#          geprueften Fassung, Kartenspeicher, Raumspeicher, App-Verbindung
#          fest im app_modus raumfahrt (NOT-AUS, Raumauftrag, Status);
#     4 s  AMCL (nav2_params_real.yaml) und lifecycle_manager_amcl;
#     7 s  localization_guard (Vollscan-Abgleich Pflicht) und
#          global_scan_localizer - Wiederfinden wie in K-6a gemessen;
#    10 s  Nav2: planner_server, controller_server, behavior_server,
#          bt_navigator, velocity_smoother, lifecycle_manager_navigation;
#          Einstellung nav2_params_real.yaml und danach nav2_raumfahrt.yaml
#          (neue Hindernisse sieht nur der Laser, lidar_layer);
#    12 s  collision_monitor nur mit kollisionsmonitor_raumfahrt.yaml
#          (einzige Quelle der Laser), lifecycle_manager_collision,
#          cmd_vel_mission_gate (Fahrtor), safety_monitor (NOT-AUS) und
#          mission_manager (go_to_room echt, NOT-AUS beendet die Fahrt).
#
#  Fahrbefehle: controller_server -> cmd_vel_nav_raw -> Fahrtor ->
#  cmd_vel_nav -> velocity_smoother -> cmd_vel_smoothed ->
#  collision_monitor -> /cmd_vel -> base_hardware (nur mit antrieb:=true in
#  der Basis). Der behavior_server sendet auf cmd_vel_recovery_blocked
#  (niemand hoert zu). Der Baum der Raumfahrt
#  (navigate_to_pose_raumfahrt.xml aus mission_manager, seit 10.12.2026)
#  plant jede Sekunde neu, wenn der Weg nicht mehr frei ist, und wartet
#  sonst im Stand (Wait, kein Fahrbefehl), hoechstens fuenf Versuche; keine
#  Dreh-, Rueckwaerts- oder Costmap-Recovery (Umfahren Schritt a, KONZEPT
#  10.11). Rueckfall: wieder navigate_to_pose_no_recovery.xml (Stand K-6d).
#
#  Das Fahrtor laesst Raumfahrten ohne Nahbereichssensoren nur mit beiden
#  Schluesseln durch (require_near_field false, room_motion_without_near_field
#  true), nur mit bestaetigtem Standort (require_localization true) und nur
#  bei frischem Laser. Erkundung, Lokalisierungssuche und Stage-3-Diagnose
#  bleiben gesperrt.
#
#  Stand der Knoten: rclpy uebergeht unbekannte Parameter still. Ein vor
#  K-6b gebauter mission_manager liefe ohne cancel_go_to_room_on_estop (der
#  NOT-AUS beendete die Raumfahrt nicht), ein altes Fahrtor ohne
#  room_motion_without_near_field und room_scan_min_valid_points. Auch die
#  spaeteren Sicherheitskorrekturen zaehlen, nicht nur der erste Parameter:
#  mission_manager mit ESTOP_CANCEL_FAILED_REASON und estop_cancel_retry
#  (3216291: Auftragstyp getrimmt, ein misslungener Abbruch heisst nicht
#  „beendet“, ein erneuter NOT-AUS fordert ihn erneut an) und
#  ESTOP_STOPPING_REASON (8032442: „wird beendet“, bis Nav2 bestaetigt),
#  Fahrtor mit room_scan_plausible (5a150bf: Laserscan inhaltlich
#  geprueft). Deshalb sucht die Pruefung vor dem Start die Module, die ein
#  hier gestarteter Knoten tatsaechlich importiert
#  (importlib.util.find_spec in derselben Umgebung), liest deren Quelltext
#  und bricht ab, wenn einer dieser Namen fehlt:
#  „… ist zu alt (vor K-6b gebaut): zuerst neu bauen“.
#
#  Nach einem HOLD (Kreisel oder Radsensoren kurz unterbrochen, HWT601-
#  Waechter im Fahrtor) steht Amadeus. Ohne sensorheilung gibt das Fahrtor
#  erst wieder frei, wenn kein Auftrag mehr laeuft und Amadeus 1 s stillsteht
#  (hwt_release_without_explorer, KONZEPT 10.22); die laufende Raumfahrt
#  scheitert, und nach dem dritten HOLD bleibt alles bis zum Neustart
#  gesperrt (K-6v: etwa 13 von 31 Fahrten). Mit sensorheilung:=true heilt
#  die Sperre von selbst, siehe unten.
#
#  Wiederfinden braucht die Bindung von Kartenspeicher und Raumspeicher an
#  die veroeffentlichte Fassung (localization_guard: derselbe Fingerabdruck
#  in /robot_map_manager/status_json und /semantic_map/status_json, Raum-
#  speicher editierbar). Der Raumspeicher bindet erst, nachdem jemand dem
#  Kartenspeicher „list“ geschickt hat: Die App tut das beim Oeffnen,
#  tools/kartierung/raumfahrt_pruefen.py --zustand schickt es einmal, wenn
#  die Bindung fehlt. Bis dahin bleibt /localization/ready false und das
#  Fahrtor zu.
#
#  Die lokale Kostenkarte (nav2_raumfahrt.yaml) loescht nichts unter der
#  eigenen Kontur (footprint_clearing_enabled False, aus dem Erkundungsprofil
#  nav2_params_self_healing.yaml). Voraussetzung dort wie hier: Kein Sensor
#  sieht Amadeus selbst; ein Eigenecho bliebe als Hindernis stehen, und
#  Amadeus kaeme nicht los. Dafuer zaehlt raumfahrt_pruefen.py --zustand
#  die Laserpunkte innerhalb der gepolsterten Kontur (footprint plus
#  footprint_padding).
#
#  BEWUSST NICHT DABEI: slam_toolbox, Nahbereichssensoren (VL53), Kamera
#  (OAK), Erkunder, bt_orchestrator, Fernbedienung, Antrieb.
#
#  Entscheidung des Projektinhabers vom 07.12.2026: Raumfahrten ohne
#  Nahbereichssensoren, ganze Wohnung, niemand geht mit. GRENZE: Der Laser
#  misst nur in einer Ebene etwa 75 cm ueber dem Boden. Was niedriger ist,
#  sieht Amadeus weder in der Karte noch live; davor haelt nichts an.
#  Jede Fahrt braucht die eigene, festgehaltene Freigabe aus dem Auftrag
#  (docs/handkartierung/AUFTRAG.md).
#
#  antrieb: nur fuer das Fahrtor (hwt601_active_drive); den Antrieb selbst
#  startet die Basis.
#
#  zusatz_parameter: NUR fuer die Simulation (z. B. Jazzy-Namen der Nav2-
#  Plugins), die diesen Kern allein mit gespielten Geraeten startet. Eine
#  Parameterdatei, die an JEDEN hier gestarteten Knoten zuletzt angehaengt
#  wird (AMCL, Waechter, Vollscan, Nav2, Kollisionsmonitor, Fahrtor,
#  safety_monitor, mission_manager und deren Lifecycle-Manager). Nicht an
#  Kartenserver und App-Dienste. raumfahrt.launch.py lehnt ihn ab, und
#  tools/kartierung/start_raumfahrt.sh gibt ihn nie an.
#
#  wiederfinden: Schalter des Pakets Wiederfinden (KONZEPT 2.22, 2.23,
#  10.15), Stufen aus, beobachten, pruefen, suchen, umsehen, selbst; jede
#  schliesst die vorige ein. Vorgabe aus: Knotensatz, Parameter, Themen und
#  Verhalten wie vor dem Paket (der Lokalisierer steht woertlich im alten
#  Zweig). In diesem Stand startbar sind alle sechs Stufen. Beide Zusaetze
#  (WIEDERFINDEN_ZUSAETZE) sind gebaut (WIEDERFINDEN_ZUSAETZE_GEBAUT, unten):
#  wiederfinden_bewegung_scharf und wiederfinden_heck_bestaetigt.
#  wiederfinden_heck_bestaetigt (true/false, Vorgabe false): nur mit
#  wiederfinden umsehen oder selbst (sonst Abbruch vor dem Start; selbst
#  verlangt ihn). Mit true bekommt das
#  Fahrtor allow_look_around_unseen_rear true und der Umsehen-Knoten
#  rear_unseen_confirmed true (je echter Wahrheitswert,
#  WIEDERFINDEN_ZUSATZ_WEITERE): Im Fenster des Waechters dreht Amadeus dann
#  von selbst auf der Stelle (90 Grad bei 0,15 rad/s, hoechstens drei
#  Schritte je Verlust), obwohl der Laser den Bereich direkt hinter ihm nie
#  sieht (Mastschatten). Der Projektinhaber hat dem zugestimmt (KONZEPT
#  10.18, „Ja das darf er“); gesetzt wird der Zusatz nur in einem Auftrag.
#  Eine Beruehrung der Heckecke mit etwas direkt hinter Amadeus ist moeglich
#  (etwa 4 cm/s, Abbruch erst nach der Beruehrung). Nach dem Absetzen nicht
#  direkt hinter ihm stehen bleiben. Mit false (Vorgabe) oder ohne das
#  Argument: dieselben Knoten und Parameter wie ohne den Zusatz (mit
#  umsehen lehnt der Knoten dann jedes Fenster ab). Der Start prueft mit
#  true auch den Stand des Fahrtors (STAND_ZUSAETZE).
#  wiederfinden_bewegung_scharf (true/false, Vorgabe false): nur mit
#  wiederfinden pruefen, suchen, umsehen oder selbst (sonst Abbruch vor dem
#  Start). Mit true bekommt nur der localization_guard unbidden_motion_loss
#  true (echter Wahrheitswert): Bewegung ohne Fahrbefehl (Kreisel und
#  Radsensoren, waehrend das Fahrtor null ausgibt) entzieht die Freigabe
#  sofort, Phase lost; mit suchen und umsehen sucht der Waechter nach
#  Stillstand neu, mit pruefen bleibt das Fahrtor bis zum Neustart zu.
#  Gerades Schieben ohne Drehung
#  bemerkt der Zusatz nicht (die Odometrie zeigt beim Anheben und Schieben
#  ueber die Stuetzraeder 0 m Weg, K-6k); das bleibt Aufgabe der
#  Lagepruefung. Der Zusatz entzieht nur nach einer Freigabe aus dem
#  letzten Suchauftrag. Vor der ersten Freigabe nach dem Start (Erststart)
#  wertet weder er noch der Ablauf der Stufe suchen eine Bewegung von Hand;
#  dort bleibt nur die Lagepruefung: bei laufendem Start nicht versetzen.
#  Mit false (Vorgabe) oder ohne das Argument: dieselben
#  Knoten und Parameter wie ohne den Zusatz. Der Start prueft dann auch den
#  Stand von Waechter, Lokalisierungsvertrag und Missionsregeln
#  (STAND_ZUSAETZE).
#  beobachten: global_scan_localizer mit continuous_pose_check true, also
#  nach dem eigenen Vollscan-Treffer alle 0,5 s ein Urteil der laufenden
#  Lagepruefung auf /localization/pose_check_json. Niemand handelt danach:
#  Waechter, Fahrtor und mission_manager bleiben wie mit aus. So wird die
#  Regel am Jetson erst gemessen, bevor sie die Freigabe beruehrt (AGENTS.md
#  Abschnitt 3: erst messen). Ab beobachten prueft der Start auch den Stand
#  der Knoten (STAND_WIEDERFINDEN): Ein alter Lokalisierer uebergaebe den
#  Schalter still und rechnete nichts.
#  pruefen: dazu localization_guard mit continuous_pose_check und
#  unbidden_motion_watch true und mission_manager mit
#  report_localization_state true (WIEDERFINDEN_SCHALTER). Der Waechter
#  gibt nur frei, solange die laufende Lagepruefung die Lage frisch
#  bestaetigt; nach zwei widerlegten Proben haelt das Fahrtor bis zum
#  Neustart (ohne Stufe suchen gibt es keine neue Suche). Bewegung ohne
#  Befehl ist nur ein Schatten im Status (entzieht nie die Freigabe). Der
#  mission_manager meldet den Standort im Klartext und nimmt eine neue
#  Raumfahrt nur bei streng bestaetigter Lage an. Fahrtor, Kollisionsmonitor,
#  Knotensatz, Zeitstaffel und Umbenennungen bleiben wie mit aus. Ab pruefen
#  prueft der Start auch den Stand von Waechter und mission_manager.
#  suchen: dazu localization_guard mit auto_relocalization true. Nach
#  einem Verlust wartet der Waechter auf Stillstand (/odom) und startet
#  dann selbst einen neuen Vollscan-Auftrag wie beim Start (gleiche
#  Grenzen, zwei uebereinstimmende Scans, AMCL bestaetigt, dann zwei Proben
#  confirmed); er leert die lokale Kostenkarte ueber den vorhandenen Dienst
#  von Nav2 und sendet nie Fahrbefehle. Nach gescheiterten Auftraegen
#  meldet er „braucht Hilfe“; Schieben oder Drehen von Hand beginnt einen
#  neuen Fall. Eine beendete Raumfahrt bleibt beendet (neu beauftragen).
#  Fahrtor, Kollisionsmonitor, Lokalisierer, mission_manager, Knotensatz,
#  Zeitstaffel und Umbenennungen bleiben wie mit pruefen. Ab suchen prueft
#  der Start auch den Stand von Waechter und Wiederfinden-Ablauf
#  (relocalization_policy).
#  umsehen: dazu localization_guard mit allow_look_around true und ein
#  Knoten mehr, localization_look_around (bei 12 s mit der Schutzkette).
#  Nach einem erschoepften Suchauftrag darf der Waechter ein Umsehen-Fenster
#  oeffnen, in dem der Umsehen-Knoten auf der Stelle dreht. Ohne den Zusatz
#  wiederfinden_heck_bestaetigt legt der Knoten keinen Sender fuer
#  Fahrbefehle an und lehnt jedes Fenster ab („Bereich hinter Amadeus nicht
#  einsehbar“): Amadeus dreht nicht, der Ablauf ist der von suchen (danach
#  „braucht Hilfe“ mit diesem Grund). Das Fahrtor bleibt unveraendert (ohne
#  allow_look_around_unseen_rear laesst es kein Umsehen durch); beides
#  schaltet erst der Zusatz wiederfinden_heck_bestaetigt.
#  Lokalisierer, mission_manager, Fahrtor, Kollisionsmonitor, Zeitstaffel und
#  Umbenennungen bleiben wie mit suchen. Ab umsehen prueft der Start auch den
#  Stand von Waechter, Umsehen-Knoten und Drehbereich (turn_area).
#  selbst (KONZEPT 10.42, 21.12.2026; Projektinhaber: Amadeus muss „bei
#  verlust seines standortes nicht um hilfe fragen sonden ihn durch kurze
#  fahrtwege versuchen selbstständig zu ermitteln“): wie umsehen, nur mit
#  wiederfinden_heck_bestaetigt:=true (sonst Abbruch vor dem Start). Dazu:
#    - Lokalisierer und Waechter mit several_views: Die Suche rechnet mehrere
#      Ansichten zusammen und nutzt den letzten bestaetigten Ort; gesucht
#      wird auch an schmalen Stellen, an denen nur der Umriss Platz hat;
#    - Lokalisierer mit settle_pose: Solange nichts faehrt, rueckt er den
#      Standort nach (eine genauere Lage an AMCL, nie ein Fahrbefehl);
#    - Lokalisierer mit drei statt fuenf Versuchen je Suchauftrag: Im Stand
#      aendert sich das Bild kaum, eine Bewegung hilft mehr;
#    - Waechter mit persistent_search: Er wechselt Suchen im Stand und kurze
#      Bewegungen ab, auch vor der ersten Freigabe nach dem Start, und gibt
#      nie endgueltig auf;
#    - Umsehen-Knoten mit forward_step: ausser Drehungen (je 90 Grad) auch
#      Stuecke von 0,15 bis 0,30 m gerade vorwaerts mit 0,05 m/s, nur wo der
#      Laser vorn frei sieht; hoechstens drei von jeder Art, neue erst nach
#      30 s mit Standort. Er liest den Zustand der Sensoren mit
#      (drive_status_topic);
#    - Fahrtor mit allow_look_around_step: laesst genau diese Stuecke durch
#      (eigene Grenzen 0,35 m, 10 Grad, 10 s) und Umsehen auch vor der ersten
#      Freigabe und waehrend eine Raumfahrt wartet;
#    - lifecycle_manager_navigation schaltet velocity_smoother zuerst ein
#      (NAV2_KNOTEN_SELBST): Der Planer wartet auf den ersten Standort, und
#      die Bewegungen, die ihn suchen, laufen durch den Glaetter.
#  AMADEUS BEWEGT SICH DANN VON SELBST, auch gleich nach dem Start und ohne
#  Raumauftrag. Der Laser sieht nur eine Ebene etwa 75 cm ueber dem Boden:
#  Beim Start darf nichts Niedriges und niemand dicht um ihn sein, und kein
#  Ladekabel darf stecken.
#  Entscheidung des Integrators 3.8 (KONZEPT 10.16): pruefen geht nicht
#  allein, sondern nur zusammen mit suchen mit Antrieb an den Roboter. Mit
#  Antrieb ist von pruefen und suchen deshalb nur suchen startbar (suchen
#  schliesst pruefen ein; umsehen und selbst schliessen suchen ein und gehen
#  wie suchen auch mit Antrieb); raumfahrt.launch.py (der Start am Roboter) lehnt
#  pruefen mit antrieb:=true ab (WIEDERFINDEN_NUR_OHNE_ANTRIEB), ebenso
#  tools/kartierung/start_raumfahrt.sh. Dieser Kern allein startet pruefen
#  auch mit antrieb:=true: Ihn startet so nur die Simulation (mit
#  gespielten Geraeten, antrieb setzt hier nur hwt601_active_drive des
#  Fahrtors; den Antrieb startet die Basis).
#
#  freikommen: Schalter des Pakets Freikommen (KONZEPT 10.15, true/false,
#  Vorgabe false). Amadeus setzt an einer Engstelle selbst kurz zurueck:
#  gerade, hoechstens 0,40 m, 0,036 m/s, nur auf der eben vorwaerts
#  gefahrenen Spur und nur mit bestaetigter Lage. Nach hinten sieht er
#  nichts (Mastschatten): hinter ihm nichts abstellen, solange er an einer
#  Engstelle steht. Mit false (Vorgabe) oder ohne das Argument: dieselben
#  Knoten, Parameter, Baeume und Zeiten wie vor dem Paket. Mit true, vor dem
#  Start geprueft (FREIKOMMEN_STUFEN, FREIKOMMEN_PROBE_GRUND): nur mit
#  wiederfinden pruefen, suchen oder umsehen (die Stetigkeitskennung des
#  Waechters ist Spurbedingung des Fahrtors, Entscheidung 4.4); mit
#  antrieb:=true nur, wenn die Antriebsprobe rueckwaerts belegt ist
#  (robot_navigation.freikommen_spur.RUECKWAERTS_PROBE, Entscheidung 4.10);
#  der Stand der Knoten (STAND_FREIKOMMEN) und die Dateien. Wirkung mit
#  true: ein Knoten mehr, freikommen (robot_navigation, bei 7 s mit dem
#  Waechter, vor Nav2: der BT-Knoten BackUp braucht den Server beim Laden
#  des Baums); bt_navigator und mission_manager bekommen den Baum
#  navigate_to_pose_raumfahrt_freikommen.xml (aeusserer RecoveryNode um den
#  heutigen Teilbaum, Zweig BackUp am Server freikommen); der
#  mission_manager meldet den Stand des Knotens (report_freikommen) und
#  beendet eine haengende Anfrage (freikommen_abbruch). Das Fahrtor
#  bekommt genau einen Schluessel mehr, allow_freikommen (echter
#  Wahrheitswert; FREIKOMMEN_TOR): Eingang /cmd_vel_freikommen_raw, Spur,
#  Zaehler und Stand /fahrtor/freikommen_json, nur gerade rueckwaerts bis
#  0,036 m/s auf der eigenen Spur. Der velocity_smoother laedt als dritte
#  Datei nav2_freikommen.yaml (genau min_velocity x -0,05): Er laesst einen
#  Rueckwaertsbefehl des Tors bis 0,05 m/s durch; die anderen Nav2-Knoten
#  behalten ihre zwei Dateien. Der Kollisionsmonitor bleibt unveraendert
#  letzte Instanz jedes Fahrbefehls (er haelt auch rueckwaerts an, wenn
#  StopVorne belegt ist). Ab hier ist Rueckwaerts in der Kette moeglich.
#  Zusammen mit annaeherung:=true gelten andere Grenzen und Regeln fuer die
#  Rueckfahrt (KOLLISIONSMONITOR_ZURUECK, KONZEPT 10.44).
#
#  einparken: Schalter Einparken vor engen Tueren (KONZEPT 10.32,
#  true/false, Vorgabe false). Vor Engstellen der gespeicherten Karte unter
#  0,80 m haelt Amadeus auf der Tuerachse (Parkpunkt mit freiem Drehkreis
#  von 0,53 m: Haltebereich vorn des Kollisionsmonitors plus Rauschen),
#  dreht auf der Stelle zur Tuer, wartet, bis er still steht, und faehrt
#  dann gerade hindurch. Ohne Platz zum Drehen, bei Hindernissen auf der
#  geraden Strecke und nah an Start oder Ziel: der Weg des Planers. Mit
#  false (Vorgabe) oder ohne das Argument: dieselben Knoten, Parameter,
#  Namen und Baeume wie vorher. Mit true, vor dem Start geprueft: Stand der
#  Knoten (STAND_EINPARKEN) und die Dateien. Wirkung mit true:
#  - ein Knoten mehr, tuerweg_planer mit art einparken (robot_navigation,
#    bei 7 s mit dem Waechter, vor Nav2), Parameter EINPARKEN_PARAMETER;
#    er bietet die Aktion compute_path_to_pose und den Dienst
#    is_path_valid an, die der Baum ruft; der planner_server bietet seine
#    unter planer/... an (EINPARKEN_UMBENENNUNG). Laeuft der Knoten nicht,
#    plant Amadeus nicht und bleibt stehen.
#  - bt_navigator und mission_manager bekommen den Baum mit Etappen
#    (navigate_to_pose_raumfahrt_einparken.xml, mit freikommen:=true
#    navigate_to_pose_raumfahrt_freikommen_einparken.xml): Etappe um Etappe
#    bis zum echten Ziel; ein Parkpunkt zaehlt nie als „Raumziel erreicht“.
#  - der controller_server laedt als dritte Datei nav2_einparken.yaml
#    (yaw_goal_tolerance 0,15 statt 0,40 rad und der zweite Regler
#    „Durchfahrt“ fuer angelernte Wege, KONZEPT 10.37; ohne angelernte
#    Durchfahrt zur gebundenen Karte faehrt immer FollowPath).
#  Der Knoten sendet keinen Fahrbefehl; Regler, Fahrtor und
#  Kollisionsmonitor pruefen jede Etappe wie jede andere Fahrt.
#
#  sensorheilung: Schalter Selbstheilung der Sensoren (KONZEPT 10.42,
#  true/false, Vorgabe false). Projektinhaber nach K-6v: „das sich die
#  sensoren selbstheilen und nicht den roboter komplett sperren“. Mit true:
#  Das Fahrtor bekommt hwt_selbstheilung (jede Unterbrechung haelt weiter
#  sofort an, danach Pruefung ueber wachsende Zeit statt Sperre bis zum
#  Neustart; die laufende Raumfahrt geht weiter), die Basis gibt
#  base_hardware encoder_selbstheilung (raumfahrt_basis.launch.py), und der
#  mission_manager sendet seinen Status sparsam (status_sparsam; vorher bis
#  100-mal je Sekunde, was den Jetson mit belastete). Grenzen der Sensoren
#  bleiben unveraendert. Schwiegen die Motoren laenger als 3 s (NOT-AUS am
#  Geraet), faehrt weiter nur ein neuer Auftrag. Mit false: wie vorher.
#
#  weiterfahren: Schalter Von selbst weiterfahren (KONZEPT 10.42,
#  true/false, Vorgabe false; nur mit sensorheilung:=true, wiederfinden
#  pruefen, suchen, umsehen oder selbst und
#  wiederfinden_bewegung_scharf:=true, damit eine wartende Raumfahrt endet,
#  sobald jemand Amadeus bewegt). Projektinhaber nach K-6v: „eine
#  person ist vor amadeus gelaufen, der roboter ist angehalten, soweit so
#  gut, jedoch ist er danach nicht wieder losgefahren als die person weg
#  war“. Mit true behaelt der mission_manager den Auftrag, wenn Nav2 aufgibt:
#  Er wartet im Stand (das Fahrtor laesst dann keinen Fahrbefehl durch) und
#  schickt dasselbe Ziel wieder los, sobald Sensoren, Standort und Nav2
#  bereit sind. NOT-AUS, „Fahrt abbrechen“, eine geaenderte Karte und
#  Raeder, die trotz Befehl stehen, beenden die Raumfahrt weiter endgueltig.
#  Er liest dafuer /cmd_vel nur mit (antriebsbefehl_topic). Mit false: wie
#  vorher.
# =====================================================================
import importlib.util
import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction, TimerAction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HIER = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.path.join(os.path.dirname(HIER), 'config')
KARTE_ANSEHEN = os.path.join(HIER, 'karte_ansehen.launch.py')
NAV2_RAUMFAHRT = os.path.join(CONFIG, 'nav2_raumfahrt.yaml')
KOLLISIONSMONITOR = os.path.join(CONFIG, 'kollisionsmonitor_raumfahrt.yaml')
APP_MODUS = 'raumfahrt'

# Zeitstaffel [s] wie nav_localized.launch.py (AMCL 4 s, Waechter 7 s),
# danach Nav2 und zuletzt Kollisionsmonitor, Fahrtor, NOT-AUS und Auftrag.
AMCL_S = 4.0
WAECHTER_S = 7.0
NAV2_S = 10.0
SCHUTZ_S = 12.0

# Reihenfolge des Lifecycle-Managers wie nav_real.launch.py
NAV2_KNOTEN = ('controller_server', 'planner_server', 'behavior_server',
               'bt_navigator', 'velocity_smoother')
# Mit der Stufe selbst zuerst der Glaetter: planner_server wartet beim
# Einschalten ohne Frist auf map -> base_link (Nav2 1.1.20, costmap_2d_ros.cpp
# on_activate), also auf den ersten Standort, und alles danach bleibt so lange
# aus. Der Glaetter liegt aber in der Fahrkette (Fahrtor -> Glaetter ->
# Kollisionsmonitor): Ohne ihn kaeme keine der kurzen Bewegungen an, mit denen
# Amadeus den ersten Standort sucht. Durch laesst weiter nur das Fahrtor.
NAV2_KNOTEN_SELBST = ('velocity_smoother', 'controller_server', 'planner_server',
                      'behavior_server', 'bt_navigator')
ZUSATZ_MELDUNG = 'ZUSATZPARAMETER aktiv – nur für die Simulation'
WIEDERFINDEN_MELDUNG = 'Wiederfinden'
# Stand K-6b der Knoten mit neuen Parametern: (Paket, Modul, Namen, die der
# Quelltext enthalten muss). rclpy uebergeht unbekannte Parameter still.
# Je Paket auch Namen aus der neuesten sicherheitsrelevanten Korrektur
# (Kopf); sie gibt es erst ab diesem Commit.
STAND_K6B = (
    ('mission_manager', 'mission_manager.mission_manager_node',
     ('cancel_go_to_room_on_estop',      # 23d34c2: NOT-AUS beendet die Raumfahrt
      'ESTOP_CANCEL_FAILED_REASON',      # 3216291: misslungener Abbruch heisst nicht beendet
      'estop_cancel_retry',              # 3216291: erneuter NOT-AUS fordert erneut an
      'ESTOP_STOPPING_REASON')),         # 8032442: „wird beendet“, bis Nav2 bestaetigt
    ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
     ('room_motion_without_near_field', 'room_scan_min_valid_points',
      'room_scan_plausible')),           # 5a150bf: Laserscan inhaltlich geprueft
)
# Paket Wiederfinden: Stufen des Startarguments wiederfinden (Kopf); jede
# schliesst die vorige ein. Startbar sind in diesem Stand nur die gebauten.
WIEDERFINDEN_STUFEN = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst')
WIEDERFINDEN_GEBAUT = ('aus', 'beobachten', 'pruefen', 'suchen', 'umsehen', 'selbst')
WIEDERFINDEN_VORGABE = 'aus'
# Entscheidung des Integrators 3.8: pruefen geht nur zusammen mit suchen mit
# Antrieb an den Roboter. raumfahrt.launch.py lehnt diese Stufen mit
# antrieb:=true ab; mit Antrieb gilt dafuer suchen, das pruefen einschliesst
# (der Kern allein, also die Simulation, lehnt nichts ab; Kopf).
WIEDERFINDEN_NUR_OHNE_ANTRIEB = ('pruefen',)
# Zusaetze des Pakets (Entwurf Abschnitt 4). Ein noch nicht gebauter Zusatz
# (nicht in WIEDERFINDEN_ZUSAETZE_GEBAUT) bricht bei jeder Angabe vor dem
# Start ab, auch false (ros2 launch nimmt ein nicht deklariertes Argument
# sonst still an); in diesem Stand sind beide gebaut.
WIEDERFINDEN_ZUSAETZE = ('wiederfinden_bewegung_scharf', 'wiederfinden_heck_bestaetigt')
# Gebaute Zusaetze (Kopf): Name -> (Stufen, mit denen er gilt, Knoten,
# Parameter). Deklariert mit Vorgabe false; true setzt am Knoten genau diesen
# Parameter true (echter Wahrheitswert), dazu die Parameter aus
# WIEDERFINDEN_ZUSATZ_WEITERE; false und ohne Angabe nichts.
WIEDERFINDEN_ZUSAETZE_GEBAUT = {
    # Bewegung ohne Befehl entzieht die Freigabe (Waechter Commit 21); auch
    # mit umsehen und selbst (schliessen suchen ein).
    'wiederfinden_bewegung_scharf': (('pruefen', 'suchen', 'umsehen', 'selbst'),
                                     'localization_guard', 'unbidden_motion_loss'),
    # Drehen trotz nie einsehbarem Heckabschnitt (KONZEPT 10.18): das Fahrtor
    # laesst reines Drehen durch (Commit 26); der Name traegt die bestaetigte
    # Bedingung. Nur mit umsehen und selbst.
    'wiederfinden_heck_bestaetigt': (('umsehen', 'selbst'), 'cmd_vel_mission_gate',
                                     'allow_look_around_unseen_rear'),
}
# Stufe selbst nur mit diesem Zusatz: Ohne ihn lehnte der Umsehen-Knoten jede
# Bewegung ab, und Amadeus suchte entgegen dem Namen der Stufe nur im Stand.
WIEDERFINDEN_VERLANGT = {'selbst': 'wiederfinden_heck_bestaetigt'}
# Weitere Schalter, die derselbe Zusatz mit true setzt: Zusatz -> ((Knoten,
# Parameter), ...). heck_bestaetigt schaltet auch den Umsehen-Knoten: erst
# mit rear_unseen_confirmed legt er einen Sender fuer Fahrbefehle an (nur
# auf den Sucheingang des Fahrtors).
WIEDERFINDEN_ZUSATZ_WEITERE = {
    'wiederfinden_heck_bestaetigt': (('localization_look_around', 'rear_unseen_confirmed'),),
}
WIEDERFINDEN_ZUSATZ_VORGABE = 'false'
# Schalter je Stufe: (ab Stufe, Knoten, Parameter), immer echte
# Wahrheitswerte true. Mit aus bekommt kein Knoten einen davon; der
# Lokalisierer steht in eigenen Zweigen (_knoten), Waechter und
# mission_manager bekommen ihre Schalter zu den heutigen Parametern dazu.
WIEDERFINDEN_SCHALTER = (
    ('beobachten', 'global_scan_localizer', 'continuous_pose_check'),
    ('pruefen', 'localization_guard', 'continuous_pose_check'),
    ('pruefen', 'localization_guard', 'unbidden_motion_watch'),
    ('pruefen', 'mission_manager', 'report_localization_state'),
    ('suchen', 'localization_guard', 'auto_relocalization'),
    ('umsehen', 'localization_guard', 'allow_look_around'),
    ('selbst', 'global_scan_localizer', 'several_views'),
    ('selbst', 'global_scan_localizer', 'settle_pose'),
    ('selbst', 'localization_guard', 'several_views'),
    ('selbst', 'localization_guard', 'persistent_search'),
    ('selbst', 'localization_look_around', 'forward_step'),
    ('selbst', 'cmd_vel_mission_gate', 'allow_look_around_step'),
)
# Weitere Werte je Stufe: (ab Stufe, Knoten, Parameter, Wert)
WIEDERFINDEN_WERTE = (
    # Im Stand aendert sich das Laserbild kaum; nach drei Versuchen hilft eine
    # Bewegung mehr als ein vierter und fuenfter (KONZEPT 10.42).
    ('selbst', 'global_scan_localizer', 'maximum_attempts_per_reset', 3),
    # Der Umsehen-Knoten lehnt ab, solange das Fahrtor wegen der Sensoren
    # sperrt, statt gegen das geschlossene Tor zu fahren.
    ('selbst', 'localization_look_around', 'drive_status_topic', '/fusion/hwt601/status_json'),
)
# Stufe umsehen: ein Knoten mehr, mit der Schutzkette (SCHUTZ_S). Ohne den
# Zusatz wiederfinden_heck_bestaetigt ohne Parameter (rear_unseen_confirmed
# bleibt bei der Vorgabe false: kein Sender fuer Fahrbefehle).
UMSEHEN_KNOTEN = 'localization_look_around'
UMSEHEN_AB = 'umsehen'
# Meldung im Log je Stufe (woertlich, damit Auftraege sie mit grep finden)
WIEDERFINDEN_MELDUNGEN = {
    'beobachten': (f'{WIEDERFINDEN_MELDUNG}: Stufe beobachten – laufende Lageprüfung nur als '
                   'Status (/localization/pose_check_json), niemand handelt danach.'),
    'pruefen': ('Wiederfinden: Stufe pruefen – laufende Lageprüfung ist Freigabebedingung '
                'des Wächters (bei Verlust hält das Fahrtor bis zum Neustart), Bewegung ohne '
                'Befehl nur als Schatten, mission_manager meldet den Standort.'),
    'suchen': ('Wiederfinden: Stufe suchen – wie pruefen, dazu sucht der Wächter nach einem '
               'Verlust im Stand von selbst neu (Vollscan-Auftrag wie beim Start, keine '
               'Fahrbefehle) und leert die lokale Kostenkarte; eine beendete Raumfahrt bleibt '
               'beendet (neu beauftragen), nach gescheiterten Aufträgen braucht Amadeus Hilfe.'),
    'umsehen': ('Wiederfinden: Stufe umsehen – wie suchen, dazu darf der Wächter zwischen zwei '
                'Suchaufträgen ein Umsehen-Fenster öffnen; ohne Zusatz heck_bestaetigt legt der '
                'Umsehen-Knoten keinen Sender für Fahrbefehle an und lehnt jedes Fenster ab '
                '(Bereich hinter Amadeus nicht einsehbar): Amadeus dreht nicht.'),
    'selbst': ('Wiederfinden: Stufe selbst – kennt Amadeus seinen Standort nicht, sucht er ihn '
               'mit kurzen Bewegungen: Er dreht auf der Stelle oder fährt bis zu 30 cm vor, '
               'auch gleich nach dem Start und ohne Raumauftrag, und gibt nicht auf; im Stand '
               'rückt er den Standort nach. Der Laser sieht nur etwa 75 cm über dem Boden: '
               'nichts Niedriges und niemand dicht um ihn, Ladekabel abgezogen (KONZEPT 10.42).'),
}
# Meldung je gebautem Zusatz mit true (woertlich, damit Auftraege sie finden)
WIEDERFINDEN_ZUSATZ_MELDUNGEN = {
    'wiederfinden_bewegung_scharf': (
        'Wiederfinden: Zusatz bewegung_scharf – Bewegung ohne Fahrbefehl (Drehung laut '
        'Kreisel oder Weg laut Radsensoren, während das Fahrtor null ausgibt) entzieht die '
        'Standortfreigabe des Wächters sofort; gerades Schieben ohne Drehung bemerkt er '
        'nicht.'),
    'wiederfinden_heck_bestaetigt': (
        'Wiederfinden: Zusatz heck_bestaetigt – beim Umsehen dreht Amadeus von selbst auf der '
        'Stelle (Fahrtor allow_look_around_unseen_rear, Umsehen-Knoten rear_unseen_confirmed); '
        'den Bereich direkt hinter ihm sieht der Laser nicht: nach dem Absetzen nicht direkt '
        'hinter ihm stehen bleiben (KONZEPT 10.18).'),
}
# Stand der Knoten ab einer Stufe: (ab Stufe, Paket, Modul, Namen, die der
# Quelltext enthalten muss). Mit aus wird nichts davon geprueft. Der
# Lokalisierer zuerst: Ein Stand vor dem Paket kennt den Schalter nicht.
STAND_WIEDERFINDEN = (
    ('beobachten', 'robot_navigation', 'robot_navigation.global_scan_localizer',
     ('continuous_pose_check',           # Schalter der laufenden Lagepruefung
      'pose_basis_agrees')),             # Lagegrundlage: map->odom passt zur AMCL-Pose
    ('beobachten', 'robot_navigation', 'robot_navigation.pose_check',
     ('window_offsets',)),               # Regel der Lagepruefung (Fenster des Starts)
    ('pruefen', 'robot_navigation', 'robot_navigation.localization_guard',
     ('continuous_pose_check',           # Lagepruefung als Freigabebedingung (W3)
      'unbidden_motion_watch')),         # Bewegung ohne Befehl nur als Schatten
    ('pruefen', 'mission_manager', 'mission_manager.mission_manager_node',
     ('report_localization_state',)),    # Standort melden, Annahme nur streng bestaetigt
    # Ein Waechter vor Stufe suchen uebergaebe auto_relocalization still und
    # hielte nach einem Verlust bis zum Neustart.
    ('suchen', 'robot_navigation', 'robot_navigation.localization_guard',
     ('auto_relocalization',             # im Stand neu suchen (W4b)
      'clear_entirely_local_costmap')),  # Entscheidung 3.12 b: Kostenkarte nach Verlust leeren
    ('suchen', 'robot_navigation', 'robot_navigation.relocalization_policy',
     ('RelocalizationPolicy',            # Ablauf: Auftrag, Pause, braucht Hilfe
      'cannot_search_here')),            # Entscheidung 3.11: hier kann ich nicht suchen
    # Ein Waechter vor W4c uebergaebe allow_look_around still; ein alter Stand
    # ohne Umsehen-Knoten oder Drehbereich startete den Knoten nicht.
    ('umsehen', 'robot_navigation', 'robot_navigation.localization_guard',
     ('allow_look_around',               # Umsehen-Fenster (W4c, Commit 27)
      'decode_look_around_status')),     # liest den Status des Umsehen-Knotens
    ('umsehen', 'robot_navigation', 'robot_navigation.localization_look_around',
     ('LookAroundStep',                  # Ablauf je Fenster (Commit 28)
      'rear_unseen_confirmed')),         # ohne Bestaetigung kein Sender fuer Fahrbefehle
    ('umsehen', 'robot_navigation', 'robot_navigation.turn_area',
     ('ring_points',)),                  # Drehbereich frei (Commit 25)
    # Stufe selbst (KONZEPT 10.42): Ein aelterer Stand uebergaebe die Schalter
    # still und suchte nur im Stand, oder das Fahrtor hielte jeden Schritt an.
    ('selbst', 'robot_navigation', 'robot_navigation.global_scan_localizer',
     ('several_views', 'settle_pose')),  # mehrere Ansichten, Nachruecken im Stand
    ('selbst', 'robot_navigation', 'robot_navigation.search_proof',
     ('proof_holds',)),                  # Regeln der gemeinsamen Suche
    ('selbst', 'robot_navigation', 'robot_navigation.multi_view_match',
     ('ViewMemory',)),
    ('selbst', 'robot_navigation', 'robot_navigation.pose_settle',
     ('PoseSettle',)),
    ('selbst', 'robot_navigation', 'robot_navigation.localization_guard',
     ('persistent_search', 'several_views')),
    ('selbst', 'robot_navigation', 'robot_navigation.relocalization_policy',
     ('PERSISTENT_STEPS', 'step_follows')),
    ('selbst', 'robot_navigation', 'robot_navigation.localization_look_around',
     ('forward_step', 'drive_status_topic')),
    ('selbst', 'robot_navigation', 'robot_navigation.turn_area',
     ('free_ahead',)),                   # freier Weg vor der Kontur
    ('selbst', 'robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
     ('allow_look_around_step',)),       # laesst die Schritte durch
    ('selbst', 'mission_manager', 'mission_manager.execution_policy',
     ('LOCALIZATION_TEXT_STEP_FOLLOWS',)),   # sagt die Bewegung an
)
# Stand der Knoten je gebautem Zusatz mit true: (Paket, Modul, Namen). Ein
# Waechter vor Commit 21 uebergaebe unbidden_motion_loss still (Bewegung ohne
# Befehl bliebe ein Schatten); die Missionsregeln sagten nicht, warum.
STAND_ZUSAETZE = {
    'wiederfinden_bewegung_scharf': (
        ('robot_navigation', 'robot_navigation.localization_guard',
         ('unbidden_motion_loss',)),             # Schalter des Zusatzes (Commit 21)
        ('robot_navigation', 'robot_navigation.localization_contract',
         ('POSE_CHECK_EXTERNAL_LOSS_KINDS',)),   # Verlust von aussen (PoseCheckHold.lose)
        ('mission_manager', 'mission_manager.execution_policy',
         ('LOSS_END_UNBIDDEN',)),                # Endtext „ohne Fahrbefehl bewegt“
    ),
    # Ein Fahrtor vor Commit 26 uebergaebe allow_look_around_unseen_rear still
    # (dann dreht nichts, der Knoten liefe aber mit Sender); ein Umsehen-Knoten
    # vor Commit 28 kennt die Bestaetigung nicht.
    'wiederfinden_heck_bestaetigt': (
        ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
         ('allow_look_around_unseen_rear',       # Schalter des Fahrtors (Commit 26)
          'look_around_authorized')),            # die neun Bedingungen des Umsehens
        ('robot_navigation', 'robot_navigation.localization_look_around',
         ('rear_unseen_confirmed',               # ohne: kein Sender fuer Fahrbefehle
          'COMMAND_TOPIC')),                     # sendet nur auf den Sucheingang des Tors
    ),
}


# Paket Freikommen (Kopf). Vorgabe false: dieselben Knoten, Parameter und
# Baeume wie vor dem Paket.
FREIKOMMEN = 'freikommen'
FREIKOMMEN_VORGABE = 'false'
FREIKOMMEN_KNOTEN = 'freikommen'
# Nur mit laufender Lagepruefung (Entscheidung 4.4): die Stetigkeitskennung
# des Waechters gibt es ab pruefen.
FREIKOMMEN_STUFEN = ('pruefen', 'suchen', 'umsehen', 'selbst')
NAV2_FREIKOMMEN = os.path.join(CONFIG, 'nav2_freikommen.yaml')
FREIKOMMEN_BAUM = 'navigate_to_pose_raumfahrt_freikommen.xml'
# Schalter des mission_manager mit freikommen:=true (echte Wahrheitswerte)
FREIKOMMEN_MISSION = {'report_freikommen': True, 'freikommen_abbruch': True}
# Schalter des Fahrtors mit freikommen:=true (Schutzbereich, echter
# Wahrheitswert): genau dieser eine Schluessel zum heutigen Woerterbuch.
FREIKOMMEN_TOR = {'allow_freikommen': True}
# Woertlich, damit Auftraege die Gruende mit grep finden
FREIKOMMEN_STUFE_GRUND = (
    'freikommen:=true nur mit wiederfinden:=pruefen, suchen, umsehen oder selbst (Rückwärtsfahren '
    'nur mit laufender Lageprüfung, Entscheidung des Integrators 4.4; es läuft '
    'wiederfinden:={stufe}); nichts gestartet.')
FREIKOMMEN_PROBE_GRUND = (
    'freikommen:=true mit antrieb:=true erst nach der Antriebsprobe rückwärts '
    '(aufgebockt, dann freies Labor; tools/kartierung/freikommen_probe.py, Entscheidung '
    'des Integrators 4.10): robot_navigation.freikommen_spur.RUECKWAERTS_PROBE ist nicht '
    'belegt, Anhalteweg und Fristen sind vorläufig; nichts gestartet.')
FREIKOMMEN_MELDUNG = (
    'Freikommen: an einer Engstelle setzt Amadeus selbst kurz zurück (gerade, höchstens '
    '0,40 m, nur auf der eben gefahrenen Spur, nur mit bestätigter Lage). Nach hinten sieht '
    'er nichts: hinter ihm nichts abstellen, solange er an einer Engstelle steht.')
# Stand der Knoten mit freikommen:=true: (Paket, Modul, Namen). rclpy
# uebergeht unbekannte Parameter still; ein mission_manager vor F4/F5
# meldete nichts und beendete keine haengende Anfrage, ein Fahrtor vor F2
# haette keinen Eingang Freikommen.
STAND_FREIKOMMEN = (
    ('robot_navigation', 'robot_navigation.freikommen',
     ('FreikommenAblauf', 'COMMAND_TOPIC')),          # Knoten (F3)
    ('robot_navigation', 'robot_navigation.freikommen_befund',
     ('haltebereich_vorschau_m',)),                    # Befund (F3)
    ('robot_navigation', 'robot_navigation.freikommen_spur',
     ('RUECKWAERTS_PROBE', 'auf_kette')),              # Spurregel (F1)
    ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
     ('allow_freikommen', 'stetigkeit_gueltig')),      # Eingang des Fahrtors (F2)
    ('mission_manager', 'mission_manager.mission_manager_node',
     ('report_freikommen', 'freikommen_abbruch')),     # Meldung, Waechter (F4, F5)
    ('mission_manager', 'mission_manager.freikommen_meldung',
     ('ANFRAGE_HOECHSTENS_S',)),                       # Frist des Waechters (F5)
)


# Einparken (Kopf). Vorgabe false: dieselben Knoten, Parameter, Namen und
# Baeume wie vorher.
EINPARKEN = 'einparken'
EINPARKEN_VORGABE = 'false'
EINPARKEN_KNOTEN = 'tuerweg_planer'
# Mit einparken:=true bietet der planner_server Aktion und Pruefdienst unter
# diesen Namen an (robot_navigation.tuerweg_planer PLANER_AKTION und
# PLANER_PFAD_GUELTIG, ein Test haelt sie gleich). Eine Aktion besteht aus
# drei Diensten und zwei Themen; jedes wird einzeln umbenannt, so wirkt es in
# Humble und Jazzy gleich.
EINPARKEN_PLANER_AKTION = 'planer/compute_path_to_pose'
EINPARKEN_PLANER_PRUEFUNG = 'planer/is_path_valid'
EINPARKEN_UMBENENNUNG = [
    (f'compute_path_to_pose/_action/{teil}', f'{EINPARKEN_PLANER_AKTION}/_action/{teil}')
    for teil in ('send_goal', 'cancel_goal', 'get_result', 'feedback', 'status')] + [
    ('is_path_valid', EINPARKEN_PLANER_PRUEFUNG)]
NAV2_EINPARKEN = os.path.join(CONFIG, 'nav2_einparken.yaml')
EINPARKEN_BAUM = 'navigate_to_pose_raumfahrt_einparken.xml'
EINPARKEN_FREIKOMMEN_BAUM = 'navigate_to_pose_raumfahrt_freikommen_einparken.xml'
# Zieltoleranzen des Reglers: xy aus nav2_params_real.yaml (general_goal_checker),
# Gier aus nav2_einparken.yaml; ein Vertragstest haelt sie gleich.
EINPARKEN_PARAMETER = {'art': 'einparken', 'ziel_toleranz_xy': 0.15,
                       'ziel_toleranz_gier': 0.15,
                       # Haltepunkte je Karte (KONZEPT 10.35); der Knoten löst ~ auf
                       'haltepunkte_ordner': '~/.local/share/amadeus/haltepunkte',
                       # angelernte Durchfahrten je Karte (KONZEPT 10.37)
                       'durchfahrten_ordner': '~/.local/share/amadeus/durchfahrten',
                       # Laser für die Führung am Laserbild (Stufe D-2), wie überall
                       'scan_thema': '/scan_normiert'}
EINPARKEN_MELDUNG = (
    'Einparken: Vor engen Türen der gespeicherten Karte hält Amadeus auf der Türachse, '
    'dreht auf der Stelle zur Tür und fährt gerade hindurch; ohne Platz zum Drehen oder '
    'mit Hindernis bleibt der Weg des Planers.')
# Stand der Knoten mit einparken:=true: (Paket, Modul, Namen)
STAND_EINPARKEN = (
    ('robot_navigation', 'robot_navigation.tuerweg_planer',
     ('TuerwegPlaner', 'PLANER_PFAD_GUELTIG', 'RUHE_FRIST_S')),   # Knoten
    ('robot_navigation', 'robot_navigation.einparken',
     ('einparken_plan', 'DREH_RADIUS_M')),                        # Regel
    ('robot_navigation', 'robot_navigation.haltepunkt',
     ('etappe', 'zuordnen', 'laden')),                            # Haltepunkte (10.35)
    ('robot_navigation', 'robot_navigation.durchfahrt',
     ('etappe', 'zuordnen', 'laden', 'rest_ab')),                 # Durchfahrten (10.37)
    ('robot_navigation', 'robot_navigation.laserbild',
     ('ausrichten', 'korridor_belegt', 'umrechnung')),            # Führung am Laserbild
)


def _paket(name):
    try:
        return get_package_share_directory(name)
    except PackageNotFoundError as fehler:
        raise RuntimeError(f'Paket {name} fehlt in der geladenen Umgebung; '
                           'nichts gestartet.') from fehler


def _quelltext(paket, modul):
    """Datei und Quelltext des Moduls, das ein hier gestarteter Knoten importiert.

    Die Knoten laufen in derselben Umgebung (PYTHONPATH) wie dieser Start;
    find_spec findet also dieselbe Datei wie ihr Import.
    """
    try:
        spec = importlib.util.find_spec(modul)
    except Exception:  # noqa: BLE001 - jeder Fehler beim Suchen: nicht starten
        spec = None
    datei = getattr(spec, 'origin', None)
    if not (isinstance(datei, str) and datei.endswith('.py') and os.path.isfile(datei)):
        raise RuntimeError(
            f'{paket} ist nicht importierbar ({modul} als Quelldatei nicht gefunden, '
            f'gefunden: {datei!r}): Umgebung laden oder {paket} neu bauen; '
            'nichts gestartet.')
    try:
        with open(datei, encoding='utf-8', errors='replace') as quelle:
            return datei, quelle.read()
    except OSError as fehler:
        raise RuntimeError(f'{paket}: {datei} nicht lesbar ({fehler}); '
                           'nichts gestartet.') from fehler


def _stand_pruefen():
    """mission_manager und Fahrtor muessen den Stand von K-6b haben.

    Das heisst: die Parameter von K-6b und die neuesten Sicherheitskorrekturen
    (STAND_K6B, Kopf).
    """
    for paket, modul, namen in STAND_K6B:
        datei, text = _quelltext(paket, modul)
        fehlt = [name for name in namen if name not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt (vor K-6b gebaut): zuerst neu bauen; nichts gestartet. '
                f'{datei} kennt {", ".join(fehlt)} nicht (Parameter oder Sicherheitskorrektur '
                'von K-6b; rclpy übergeht unbekannte Parameter still; bauen: colcon build '
                f'--packages-select {paket}).')


def _stand_wiederfinden_pruefen(stufe):
    """Ab beobachten: Die Knoten kennen die Schalter der verlangten Stufe.

    rclpy uebergeht unbekannte Parameter still: Ein alter Lokalisierer liefe
    mit wiederfinden:=beobachten ohne Lagepruefung, ohne jede Meldung. Mit
    aus wird nichts geprueft; ein Stand vor dem Paket startet dann wie bisher.
    """
    rang = WIEDERFINDEN_STUFEN.index(stufe)
    for ab, paket, modul, namen in STAND_WIEDERFINDEN:
        if rang < WIEDERFINDEN_STUFEN.index(ab):
            continue
        datei, text = _quelltext(paket, modul)
        fehlt = [name for name in namen if name not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt für wiederfinden:={stufe}: zuerst neu bauen; nichts '
                f'gestartet. {datei} kennt {", ".join(fehlt)} nicht (Paket Wiederfinden; '
                'rclpy übergeht unbekannte Parameter still; bauen: colcon build '
                f'--packages-select {paket}).')


def _zusaetze_pruefen(context):
    """Noch nicht gebaute Zusaetze des Pakets Wiederfinden: jede Angabe bricht ab.

    Sie sind nicht deklariert; ros2 launch naehme sie sonst still an (auch
    false), und ein Lauf schiene mit einem Zusatz zu laufen, den kein Knoten
    kennt. raumfahrt.launch.py ruft diese Pruefung vor der eigenen
    Erlaubnisliste auf, damit der Grund dort derselbe ist. Die gebauten
    (WIEDERFINDEN_ZUSAETZE_GEBAUT) prueft _zusatz_werte.
    """
    for name in WIEDERFINDEN_ZUSAETZE:
        if name in WIEDERFINDEN_ZUSAETZE_GEBAUT:
            continue
        if name in context.launch_configurations:
            raise RuntimeError(
                f'{name}:= ist noch nicht gebaut (Zusatz des Pakets Wiederfinden; startbar '
                'ist nur wiederfinden:=STUFE); nichts gestartet.')


def _oder(stufen):
    """pruefen oder suchen; pruefen, suchen oder umsehen."""
    stufen = list(stufen)
    return (', '.join(stufen[:-1]) + ' oder ' + stufen[-1]) if len(stufen) > 1 else stufen[0]


def _zusatz_werte(context, stufe):
    """Gebaute Zusaetze -> {Name: True/False}; Abbruch bei ungueltiger Angabe.

    Gelesen mit Vorgabe (wie zusatz_parameter): raumfahrt.launch.py ruft
    _pruefen auf, bevor der Kern eingebunden ist. Nur true oder false; true
    nur mit einer Stufe, fuer die der Zusatz gilt.
    """
    werte = {}
    for name, (stufen, _knoten, _parameter) in WIEDERFINDEN_ZUSAETZE_GEBAUT.items():
        wert = LaunchConfiguration(name, default=WIEDERFINDEN_ZUSATZ_VORGABE).perform(context)
        if wert not in ('true', 'false'):
            raise RuntimeError(f'{name}:= muss true oder false sein, nicht „{wert}“; '
                               'nichts gestartet.')
        if wert == 'true' and stufe not in stufen:
            raise RuntimeError(
                f'{name}:=true gilt nur mit wiederfinden:=' + _oder(stufen)
                + f' (es läuft wiederfinden:={stufe}); nichts gestartet.')
        werte[name] = wert == 'true'
    verlangt = WIEDERFINDEN_VERLANGT.get(stufe)
    if verlangt and not werte[verlangt]:
        raise RuntimeError(
            f'wiederfinden:={stufe} nur mit {verlangt}:=true: Amadeus bewegt sich dann von '
            'selbst, auch gleich nach dem Start (KONZEPT 10.42); nichts gestartet.')
    return werte


def _stand_zusaetze_pruefen(werte):
    """Mit einem Zusatz true: Die Knoten kennen ihn (STAND_ZUSAETZE)."""
    for name, an in werte.items():
        if not an:
            continue
        for paket, modul, namen in STAND_ZUSAETZE[name]:
            datei, text = _quelltext(paket, modul)
            fehlt = [wort for wort in namen if wort not in text]
            if fehlt:
                raise RuntimeError(
                    f'{paket} ist zu alt für {name}:=true: zuerst neu bauen; nichts '
                    f'gestartet. {datei} kennt {", ".join(fehlt)} nicht (Paket Wiederfinden; '
                    'rclpy übergeht unbekannte Parameter still; bauen: colcon build '
                    f'--packages-select {paket}).')


def _freikommen_wert(context):
    """freikommen -> True/False; Abbruch bei ungueltiger Angabe.

    Mit Vorgabe gelesen (wie wiederfinden): raumfahrt.launch.py ruft _pruefen
    auf, bevor der Kern eingebunden ist.
    """
    wert = LaunchConfiguration(FREIKOMMEN, default=FREIKOMMEN_VORGABE).perform(context)
    if wert not in ('true', 'false'):
        raise RuntimeError(f'{FREIKOMMEN}:= muss true oder false sein, nicht „{wert}“; '
                           'nichts gestartet.')
    return wert == 'true'


# Paket Annäherung (KONZEPT 10.40, 2.45): Grenzen aus der echten Kontur statt aus
# Zuschlägen. Mit annaeherung:=true (nur zusammen mit einparken:=true):
#  - Kollisionsmonitor mit „Annäherung“ (Aktion approach an der gepolsterten
#    Kontur) statt des Haltebereichs StopVorne (KOLLISIONSMONITOR_ANNAEHERUNG):
#    Drehen und Zurückweichen bleiben an einem Hindernis möglich;
#  - Planer mit Kreis 0,25 statt 0,28 m und Regler „Gerade“ für die Etappe gerade
#    durch die enge Tür (NAV2_ANNAEHERUNG, dritte bzw. vierte Datei);
#  - tuerweg_planer mit annaeherung true: Drehkreis und Punkt hinter der Tür aus
#    der gepolsterten Kontur (einparken.DREHFORM_KONTUR), die gerade Strecke als
#    eigene Etappe mit dem Regler „Gerade“;
#  - angelernte Durchfahrten (10.37) bleiben ungenutzt (KONZEPT 10.42): Auf ihnen
#    weicht Amadeus nie aus und fährt gar nicht, sobald Laserbild und Standort
#    nicht zusammenpassen. In K-6v stand er deshalb dreimal in der Labortür. Die
#    Dateien bleiben liegen; ohne annaeherung gelten sie wie bisher.
# Mit false (Vorgabe) startet alles wie vor dem Paket.
ANNAEHERUNG = 'annaeherung'
ANNAEHERUNG_VORGABE = 'false'
KOLLISIONSMONITOR_ANNAEHERUNG = os.path.join(CONFIG, 'kollisionsmonitor_annaeherung.yaml')
NAV2_ANNAEHERUNG = os.path.join(CONFIG, 'nav2_annaeherung.yaml')
ANNAEHERUNG_PARAMETER = {'annaeherung': True, 'durchfahrten_ordner': ''}
ANNAEHERUNG_MELDUNG = (
    'Annäherung (annaeherung:=true): Der Kollisionsmonitor bremst vor Hindernissen an der '
    'gepolsterten Kontur, statt 12 cm davor jede Bewegung anzuhalten; Drehen und '
    'Zurückweichen bleiben möglich. Planer und Einparken rechnen mit der echten Kontur. '
    'Angelernte Durchfahrten bleiben ungenutzt.')
ANNAEHERUNG_GRUND_EINPARKEN = (
    'annaeherung:=true nur zusammen mit einparken:=true (Drehkreis, Punkt hinter der Tür '
    'und Regler „Gerade“ gehören zum Einparken); nichts gestartet.')
# Stand der Knoten mit annaeherung:=true: (Paket, Modul, Namen)
STAND_ANNAEHERUNG = (
    ('robot_navigation', 'robot_navigation.einparken',
     ('DREHFORM_KONTUR', 'dahinter_kontur')),                    # Regel
    ('robot_navigation', 'robot_navigation.tuerweg_planer',
     ('REGLER_GERADE', 'gerade_ende')),                           # Knoten
)


# Beide Pakete zusammen, annaeherung:=true und freikommen:=true (KONZEPT 10.44): Klemmt
# Amadeus in einer engen Tür, setzt er gerade zurück und versetzt neu an. Dazu
#  - Kollisionsmonitor mit einem Overlay mehr (KOLLISIONSMONITOR_ZURUECK) und der Knoten
#    monitor_kontur (KM-2 der Hauptlinie): Gerade zurück hält ihn nicht an, was vor oder
#    neben ihm im Polster liegt; vorwärts und beim Drehen prüft er wie sonst;
#  - Fahrtor: Rückfahrt nach der Flächenregel (0,0196 m/s, höchstens 0,24 m); vorwärts und
#    drehen nur, solange der Kollisionsmonitor meldet, dass er mit der vollen Kontur rechnet
#    (ZURUECK_TOR);
#  - Knoten freikommen: Anlass auch „Kollisionsmonitor hält, Nav2 will fahren“ (10.23),
#    aber nur mit Erlaubnis des Türweg-Planers;
#  - tuerweg_planer: meldet die Klemme nach 2 s, legt den nächsten Anlauf versetzt und
#    erlaubt das Zurücksetzen nur an einer engen Tür ohne etwas Neues davor.
# Mit nur einem der beiden Schalter bleibt alles wie in seinem Paket.
KOLLISIONSMONITOR_ZURUECK = os.path.join(CONFIG, 'kollisionsmonitor_annaeherung_zurueck.yaml')
MONITOR_KONTUR_KNOTEN = 'monitor_kontur'
ZURUECK_TOR = {'freikommen_annaeherung': True}
ZURUECK_KNOTEN = {'annaeherung': True}
ZURUECK_PLANER = {'zuruecksetzen': True}
ZURUECK_MELDUNG = (
    'Zurücksetzen an engen Türen (annaeherung und freikommen): Hält der Kollisionsmonitor '
    'Amadeus dort 2 s an, setzt er selbst gerade zurück (höchstens 0,24 m mit 0,02 m/s, nur wo '
    'sein Gehäuse eben war) und setzt versetzt neu an; an anderen Stellen nicht. Steht etwas '
    'Neues in der Tür, etwa eine Person, wartet er. Nach hinten sieht er nichts: nicht hinter '
    'ihm stehen, nichts hinter ihm abstellen.')
# Stand der Knoten mit beiden Schaltern: (Paket, Modul, Namen)
STAND_ZURUECK = (
    ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
     ('freikommen_annaeherung', 'FREIKOMMEN_KONTUR_THEMA')),
    ('robot_navigation', 'robot_navigation.freikommen',
     ('monitor_aus_topic', 'ART_FLAECHE', 'RUECKZUG_THEMA')),
    ('robot_navigation', 'robot_navigation.tuerweg_planer',
     ('zuruecksetzen', 'RUECKZUG_THEMA')),
    ('robot_navigation', 'robot_navigation.monitor_kontur', ('rueckzug_erlaubt',)),
    ('mission_manager', 'mission_manager.freikommen_meldung', ('keine_enge_tuer',)),
)


# Selbstheilung der Sensoren und Von selbst weiterfahren (Kopf, KONZEPT 10.42).
# Vorgabe false: dieselben Knoten und Parameter wie vorher.
SENSORHEILUNG = 'sensorheilung'
SENSORHEILUNG_VORGABE = 'false'
SENSORHEILUNG_TOR = {'hwt_selbstheilung': True}
SENSORHEILUNG_MISSION = {'status_sparsam': True}
SENSORHEILUNG_MELDUNG = (
    'Selbstheilung der Sensoren (sensorheilung:=true): Setzen Kreisel oder Radsensoren aus, '
    'hält Amadeus wie bisher sofort an; sind sie wieder gesund, geht die laufende Raumfahrt '
    'von selbst weiter, ohne Neustart. Nach einem NOT-AUS am Gerät fährt nur ein neuer Auftrag.')
STAND_SENSORHEILUNG = (
    ('robot_state_estimation', 'robot_state_estimation.hwt601_fusion_health',
     ('self_healing',)),                                         # Pruefung der Quellen
    ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
     ('hwt_selbstheilung', 'neuer_auftrag_noetig')),             # Fahrtor
    ('mission_manager', 'mission_manager.mission_manager_node',
     ('status_sparsam',)),                                       # weniger Rechenzeit
)
WEITERFAHREN = 'weiterfahren'
WEITERFAHREN_VORGABE = 'false'
WEITERFAHREN_STUFEN = ('pruefen', 'suchen', 'umsehen', 'selbst')
# antriebsbefehl_topic: Der mission_manager liest nur mit, ob die Raeder trotz
# Befehl stehen; dann faehrt er nicht noch einmal gegen dieselbe Stelle.
WEITERFAHREN_MISSION = {'weiterfahren': True, 'antriebsbefehl_topic': '/cmd_vel'}
WEITERFAHREN_MELDUNG = (
    'Von selbst weiterfahren (weiterfahren:=true): Hält ein Hindernis, eine Person oder ein '
    'Sensor Amadeus an, wartet er und fährt dieselbe Raumfahrt von selbst weiter, sobald es '
    'geht. NOT-AUS und „Fahrt abbrechen“ beenden sie endgültig.')
WEITERFAHREN_GRUND_SENSORHEILUNG = (
    'weiterfahren:=true nur zusammen mit sensorheilung:=true (sonst bleibt das Fahrtor nach '
    'einem Sensorhalt zu, solange die Raumfahrt wartet); nichts gestartet.')
WEITERFAHREN_GRUND_STUFE = (
    'weiterfahren:=true nur mit wiederfinden:=pruefen, suchen, umsehen oder selbst (es fährt '
    'nur mit streng bestätigtem Standort weiter; es läuft wiederfinden:={stufe}); nichts '
    'gestartet.')
WEITERFAHREN_GRUND_SCHARF = (
    'weiterfahren:=true nur zusammen mit wiederfinden_bewegung_scharf:=true (sonst merkt '
    'Amadeus nicht, dass ihn jemand bewegt hat, und führe danach von selbst weiter); nichts '
    'gestartet.')
STAND_WEITERFAHREN = (
    ('mission_manager', 'mission_manager.mission_manager_node',
     ('weiterfahren', 'antriebsbefehl_topic')),
    ('mission_manager', 'mission_manager.weiterfahrt',
     ('PHASE_WARTET', 'sensorstand_lesen')),                     # Regeln
    ('robot_navigation', 'robot_navigation.cmd_vel_mission_gate',
     ('room_trip_waiting',)),                                    # Sperre im Warten loesbar
)


def _wahr_oder_falsch(context, name, vorgabe):
    """Startargument ``name`` -> True/False (mit Vorgabe gelesen), sonst Abbruch."""
    wert = LaunchConfiguration(name, default=vorgabe).perform(context)
    if wert not in ('true', 'false'):
        raise RuntimeError(f'{name}:= muss true oder false sein, nicht „{wert}“; '
                           'nichts gestartet.')
    return wert == 'true'


def _stand_des_schalters_pruefen(name, tabelle):
    """Mit ``name``:=true: Die Knoten kennen den Schalter (Quelltext)."""
    for paket, modul, namen in tabelle:
        datei, text = _quelltext(paket, modul)
        fehlt = [wort for wort in namen if wort not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt für {name}:=true: zuerst neu bauen; nichts gestartet. '
                f'{datei} kennt {", ".join(fehlt)} nicht (rclpy übergeht unbekannte Parameter '
                f'still; bauen: colcon build --packages-select {paket}).')


def _weiterfahren_pruefen(sensorheilung, stufe, zusaetze):
    """Mit weiterfahren:=true: nur mit Selbstheilung, laufender Lagepruefung und dem
    Zusatz, der eine Bewegung ohne Befehl bemerkt."""
    if not sensorheilung:
        raise RuntimeError(WEITERFAHREN_GRUND_SENSORHEILUNG)
    if stufe not in WEITERFAHREN_STUFEN:
        raise RuntimeError(WEITERFAHREN_GRUND_STUFE.format(stufe=stufe))
    if zusaetze.get('wiederfinden_bewegung_scharf') is not True:
        raise RuntimeError(WEITERFAHREN_GRUND_SCHARF)


def _annaeherung_wert(context):
    """annaeherung -> True/False; Abbruch bei ungueltiger Angabe (mit Vorgabe gelesen)."""
    wert = LaunchConfiguration(ANNAEHERUNG, default=ANNAEHERUNG_VORGABE).perform(context)
    if wert not in ('true', 'false'):
        raise RuntimeError(f'{ANNAEHERUNG}:= muss true oder false sein, nicht „{wert}“; '
                           'nichts gestartet.')
    return wert == 'true'


def _annaeherung_pruefen(einparken):
    """Mit annaeherung:=true: nur mit Einparken, Dateien und Stand der Knoten (Kopf)."""
    if not einparken:
        raise RuntimeError(ANNAEHERUNG_GRUND_EINPARKEN)
    for datei in (KOLLISIONSMONITOR_ANNAEHERUNG, NAV2_ANNAEHERUNG):
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    for paket, modul, namen in STAND_ANNAEHERUNG:
        datei, text = _quelltext(paket, modul)
        fehlt = [name for name in namen if name not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt für annaeherung:=true: zuerst neu bauen; nichts '
                f'gestartet. {datei} kennt {", ".join(fehlt)} nicht (Paket Annäherung; '
                f'bauen: colcon build --packages-select {paket}).')


def _zuruecksetzen_pruefen():
    """Mit annaeherung:=true und freikommen:=true: Datei und Stand der Knoten."""
    if not os.path.isfile(KOLLISIONSMONITOR_ZURUECK):
        raise RuntimeError(f'Datei fehlt: {KOLLISIONSMONITOR_ZURUECK}; nichts gestartet.')
    for paket, modul, namen in STAND_ZURUECK:
        datei, text = _quelltext(paket, modul)
        fehlt = [name for name in namen if name not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt für annaeherung:=true mit freikommen:=true: zuerst neu '
                f'bauen; nichts gestartet. {datei} kennt {", ".join(fehlt)} nicht (bauen: '
                f'colcon build --packages-select {paket}).')


def _einparken_wert(context):
    """einparken -> True/False; Abbruch bei ungueltiger Angabe (mit Vorgabe gelesen)."""
    wert = LaunchConfiguration(EINPARKEN, default=EINPARKEN_VORGABE).perform(context)
    if wert not in ('true', 'false'):
        raise RuntimeError(f'{EINPARKEN}:= muss true oder false sein, nicht „{wert}“; '
                           'nichts gestartet.')
    return wert == 'true'


def _einparken_baum(freikommen):
    return os.path.join(_paket('mission_manager'), 'behavior_trees',
                        EINPARKEN_FREIKOMMEN_BAUM if freikommen else EINPARKEN_BAUM)


def _einparken_pruefen(freikommen):
    """Mit einparken:=true: Dateien und Stand der Knoten (Kopf)."""
    for datei in (NAV2_EINPARKEN, _einparken_baum(freikommen)):
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    for paket, modul, namen in STAND_EINPARKEN:
        datei, text = _quelltext(paket, modul)
        fehlt = [name for name in namen if name not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt für einparken:=true: zuerst neu bauen; nichts '
                f'gestartet. {datei} kennt {", ".join(fehlt)} nicht (Einparken; bauen: '
                f'colcon build --packages-select {paket}).')


def _rueckwaerts_probe():
    """RUECKWAERTS_PROBE aus dem Modul, das Fahrtor und Knoten laden."""
    datei, _text = _quelltext('robot_navigation', 'robot_navigation.freikommen_spur')
    try:
        spec = importlib.util.spec_from_file_location('freikommen_spur_stand', datei)
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
    except Exception as fehler:  # noqa: BLE001 - jeder Fehler: nicht starten
        raise RuntimeError(f'robot_navigation: {datei} nicht ladbar ({fehler}); '
                           'nichts gestartet.') from fehler
    return getattr(modul, 'RUECKWAERTS_PROBE', None)


def _freikommen_pruefen(context, stufe, antrieb):
    """Mit freikommen:=true: Stufe, Antriebsprobe, Dateien und Stand (Kopf)."""
    if stufe not in FREIKOMMEN_STUFEN:
        raise RuntimeError(FREIKOMMEN_STUFE_GRUND.format(stufe=stufe))
    for datei in (NAV2_FREIKOMMEN,
                  os.path.join(_paket('mission_manager'), 'behavior_trees', FREIKOMMEN_BAUM)):
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    for paket, modul, namen in STAND_FREIKOMMEN:
        datei, text = _quelltext(paket, modul)
        fehlt = [name for name in namen if name not in text]
        if fehlt:
            raise RuntimeError(
                f'{paket} ist zu alt für freikommen:=true: zuerst neu bauen; nichts '
                f'gestartet. {datei} kennt {", ".join(fehlt)} nicht (Paket Freikommen; '
                'rclpy übergeht unbekannte Parameter still; bauen: colcon build '
                f'--packages-select {paket}).')
    if antrieb:
        probe = _rueckwaerts_probe()
        if not (isinstance(probe, str) and probe.strip()):
            raise RuntimeError(FREIKOMMEN_PROBE_GRUND)


def _dateien():
    """Einstellungen aus den installierten Paketen (Realprofil, Auftrag, NOT-AUS)."""
    navigation = _paket('robot_navigation')
    mission = _paket('mission_manager')
    return {
        'nav2_real': os.path.join(navigation, 'config', 'nav2_params_real.yaml'),
        'katalog': os.path.join(mission, 'config', 'mission_catalog.yaml'),
        # Baum mit Neuplanung und Warten im Stand (keine Dreh-, Rueckwaerts-
        # oder Costmap-Recovery); Umfahren Schritt a, KONZEPT 10.11
        'baum': os.path.join(mission, 'behavior_trees', 'navigate_to_pose_raumfahrt.xml'),
        'not_aus': os.path.join(_paket('safety_monitor'), 'config',
                                'safety_monitor_params.yaml'),
    }


def _pruefen(context):
    """Alle Argumente pruefen, bevor irgendetwas startet."""
    karte = LaunchConfiguration('karte').perform(context)
    if not karte or not os.path.isabs(karte) or not os.path.isfile(karte):
        raise RuntimeError(
            'karte:= braucht den absoluten Pfad zur map.yaml einer gespeicherten Fassung '
            f'(Start über tools/kartierung/start_raumfahrt.sh), nicht „{karte}“; '
            'nichts gestartet.')
    # Auch app_dienste und rosbridge: karte_ansehen.launch.py startet den
    # Kartenserver, bevor es deren Bedingung auswertet.
    for name in ('antrieb', 'app_dienste', 'rosbridge'):
        wert = LaunchConfiguration(name).perform(context)
        if wert not in ('true', 'false'):
            raise RuntimeError(f'{name}:= muss true oder false sein, nicht „{wert}“; '
                               'nichts gestartet.')
    # Mit Vorgabe, wie zusatz_parameter: Wer diese Pruefung ohne das Argument
    # aufruft, bekommt den Stand vor dem Paket (aus).
    stufe = LaunchConfiguration('wiederfinden', default=WIEDERFINDEN_VORGABE).perform(context)
    if stufe not in WIEDERFINDEN_STUFEN:
        raise RuntimeError(
            'wiederfinden:= muss eine der Stufen ' + ', '.join(WIEDERFINDEN_STUFEN)
            + f' sein, nicht „{stufe}“; nichts gestartet.')
    if stufe not in WIEDERFINDEN_GEBAUT:
        raise RuntimeError(
            f'wiederfinden:={stufe} ist noch nicht gebaut (startbar: '
            + ', '.join(WIEDERFINDEN_GEBAUT) + '); nichts gestartet.')
    _zusaetze_pruefen(context)
    zusaetze = _zusatz_werte(context, stufe)
    # Paket Freikommen: Wert hier, Stufe, Probe und Stand nach den Dateien
    freikommen = _freikommen_wert(context)
    einparken = _einparken_wert(context)
    annaeherung = _annaeherung_wert(context)
    sensorheilung = _wahr_oder_falsch(context, SENSORHEILUNG, SENSORHEILUNG_VORGABE)
    weiterfahren = _wahr_oder_falsch(context, WEITERFAHREN, WEITERFAHREN_VORGABE)
    if weiterfahren:
        _weiterfahren_pruefen(sensorheilung, stufe, zusaetze)
    # Mit Vorgabe: raumfahrt.launch.py ruft diese Pruefung auf, ohne
    # zusatz_parameter zu deklarieren (dort lehnt es jeden Wert ab).
    zusatz = LaunchConfiguration('zusatz_parameter', default='').perform(context)
    if zusatz and not (os.path.isabs(zusatz) and os.path.isfile(zusatz)):
        # Eine fehlende Datei uebergeht launch nur mit einer Warnung.
        raise RuntimeError('zusatz_parameter:= braucht den absoluten Pfad einer '
                           f'vorhandenen Datei, nicht „{zusatz}“; nichts gestartet.')
    # Ohne Angabe auf der Kommandozeile gilt in app_dienste.launch.py true.
    begrenzt = LaunchConfiguration('themen_begrenzen', default='true').perform(context)
    if begrenzt.strip().lower() in ('false', '0'):
        raise RuntimeError('Raumfahrt nur mit begrenzter App-Verbindung '
                           '(themen_begrenzen:=true); nichts gestartet.')
    for datei in (KARTE_ANSEHEN, NAV2_RAUMFAHRT, KOLLISIONSMONITOR, *_dateien().values()):
        if not os.path.isfile(datei):
            raise RuntimeError(f'Datei fehlt: {datei}; nichts gestartet.')
    # Zuletzt: findet die Module, die mission_manager und Fahrtor laden
    _stand_pruefen()
    if stufe != 'aus':
        _stand_wiederfinden_pruefen(stufe)
    _stand_zusaetze_pruefen(zusaetze)
    if freikommen:
        _freikommen_pruefen(context, stufe,
                            LaunchConfiguration('antrieb').perform(context) == 'true')
    if einparken:
        _einparken_pruefen(freikommen)
    if annaeherung:
        _annaeherung_pruefen(einparken)
    if annaeherung and freikommen:
        _zuruecksetzen_pruefen()
    if sensorheilung:
        _stand_des_schalters_pruefen(SENSORHEILUNG, STAND_SENSORHEILUNG)
    if weiterfahren:
        _stand_des_schalters_pruefen(WEITERFAHREN, STAND_WEITERFAHREN)
    return []


def _knoten(context):
    """Wiederfinden, Nav2 und Schutzkette; zusatz_parameter zuletzt angehaengt."""
    antrieb = LaunchConfiguration('antrieb').perform(context) == 'true'
    zusatz = LaunchConfiguration('zusatz_parameter').perform(context)
    dateien = _dateien()
    nav2_real, katalog = dateien['nav2_real'], dateien['katalog']
    baum, not_aus = dateien['baum'], dateien['not_aus']

    def parameter(*teile):
        return list(teile) + ([zusatz] if zusatz else [])

    # Paket Wiederfinden (Kopf): _pruefen hat die Stufe schon geprueft.
    stufe = LaunchConfiguration('wiederfinden').perform(context)
    if stufe not in WIEDERFINDEN_GEBAUT:
        raise RuntimeError(f'wiederfinden:={stufe} ist nicht startbar; nichts gestartet.')
    rang = WIEDERFINDEN_STUFEN.index(stufe)
    # Gebaute Zusaetze (Kopf); _pruefen hat Wert und Stufe schon geprueft.
    zusaetze = _zusatz_werte(context, stufe)
    # Paket Freikommen (Kopf); _pruefen hat Stufe, Probe und Stand geprueft.
    freikommen = _freikommen_wert(context)
    if freikommen:
        if stufe not in FREIKOMMEN_STUFEN:
            raise RuntimeError(FREIKOMMEN_STUFE_GRUND.format(stufe=stufe))
        baum = os.path.join(_paket('mission_manager'), 'behavior_trees', FREIKOMMEN_BAUM)
    # Einparken (Kopf); _pruefen hat Wert, Dateien und Stand geprueft. Baum mit
    # Etappen fuer bt_navigator und mission_manager (mit oder ohne Freikommen).
    einparken = _einparken_wert(context)
    if einparken:
        baum = _einparken_baum(freikommen)
    # Paket Annäherung (Kopf); _pruefen hat Wert, Einparken, Dateien und Stand geprueft.
    annaeherung = _annaeherung_wert(context)
    if annaeherung and not einparken:
        raise RuntimeError(ANNAEHERUNG_GRUND_EINPARKEN)
    # Beide Pakete zusammen: aus der Klemme zurück (KOLLISIONSMONITOR_ZURUECK)
    zurueck = annaeherung and freikommen
    # Selbstheilung und Weiterfahren (Kopf); _pruefen hat Werte und Stand geprueft.
    sensorheilung = _wahr_oder_falsch(context, SENSORHEILUNG, SENSORHEILUNG_VORGABE)
    weiterfahren = _wahr_oder_falsch(context, WEITERFAHREN, WEITERFAHREN_VORGABE)
    if weiterfahren:
        _weiterfahren_pruefen(sensorheilung, stufe, zusaetze)

    def schalter(knoten):
        """Schalter und Werte der Stufe und Schalter der Zusaetze mit true fuer
        diesen Knoten; mit aus, darunter und ohne Zusatz leer."""
        werte = {name: True for ab, wer, name in WIEDERFINDEN_SCHALTER
                 if wer == knoten and rang >= WIEDERFINDEN_STUFEN.index(ab)}
        werte.update({name: wert for ab, wer, name, wert in WIEDERFINDEN_WERTE
                      if wer == knoten and rang >= WIEDERFINDEN_STUFEN.index(ab)})
        for zusatz_name, an in zusaetze.items():
            _stufen, wer, name = WIEDERFINDEN_ZUSAETZE_GEBAUT[zusatz_name]
            weitere = WIEDERFINDEN_ZUSATZ_WEITERE.get(zusatz_name, ())
            for wer, name in ((wer, name), *weitere):
                if an and wer == knoten:
                    werte[name] = True
        return werte

    # Waechter und mission_manager: die heutigen Parameter, ab pruefen dazu die
    # Schalter, ab suchen beim Waechter auch auto_relocalization, mit
    # wiederfinden_bewegung_scharf:=true auch unbidden_motion_loss (mit aus und
    # beobachten dieselben Woerterbuecher wie vor dem Paket).
    waechter = {'auto_global_localization': True, 'require_global_scan_match': True}
    waechter.update(schalter('localization_guard'))
    auftrag = {
        'enable_real_explore': False,
        'enable_real_go_to_room': True,
        'navigate_to_pose_action': '/navigate_to_pose',
        'go_to_room_behavior_tree': baum,
        'require_localization_for_real_go_to_room': True,
        'cancel_go_to_room_on_estop': True,
    }
    auftrag.update(schalter('mission_manager'))
    if freikommen:
        auftrag.update(FREIKOMMEN_MISSION)
    if sensorheilung:
        auftrag.update(SENSORHEILUNG_MISSION)
    if weiterfahren:
        auftrag.update(WEITERFAHREN_MISSION)
    tor = {
        'require_localization': True,
        'allow_localization_search': False,
        'require_near_field': False,
        'room_motion_without_near_field': True,
        'require_hwt601_fusion': True,
        'hwt601_active_drive': antrieb,
        'hwt_development_contract': False,
        'allow_explore_mission': False,
        'allow_stage3_motion_diagnostic': False,
        # Ohne Erkunder kommt nach einem HOLD der HWT-Pruefung nie RESUME;
        # das Tor loest die Sperre selbst nach 1 s Stillstand ohne Auftrag
        # mit gesunden Quellen (KONZEPT 10.22, K-6n Lauf 1).
        'hwt_release_without_explorer': True,
    }
    tor.update(schalter('cmd_vel_mission_gate'))
    if freikommen:
        # Paket Freikommen (Schutzbereich): genau ein Schluessel mehr; das Tor
        # prueft ihn beim Start (freikommen_checked) und startet sonst nicht.
        tor.update(FREIKOMMEN_TOR)
    if zurueck:
        tor.update(ZURUECK_TOR)
    if sensorheilung:
        tor.update(SENSORHEILUNG_TOR)
    # Lokalisierer: mit aus woertlich der Zweig von vor dem Paket (gleich wie
    # nav_localized.launch.py); ab beobachten mit laufender Lagepruefung
    # (continuous_pose_check), mit selbst dazu mehrere Ansichten, Nachruecken
    # im Stand und weniger Versuche je Suchauftrag. Fahrbefehle sendet er nie.
    if stufe == 'aus':
        lokalisierer = [
            Node(package='robot_navigation', executable='global_scan_localizer',
                 name='global_scan_localizer', output='screen',
                 parameters=parameter()),
        ]
    else:
        lokalisierer = [
            Node(package='robot_navigation', executable='global_scan_localizer',
                 name='global_scan_localizer', output='screen',
                 parameters=parameter(schalter('global_scan_localizer'))),
        ]

    # Stufe umsehen: der Umsehen-Knoten mit der Schutzkette (12 s), ohne
    # Umbenennung; ohne Zusatz ohne eigene Parameter (dann sendet er nie
    # Fahrbefehle). Mit aus bis suchen: kein Knoten mehr.
    umsehen = []
    if rang >= WIEDERFINDEN_STUFEN.index(UMSEHEN_AB):
        werte = schalter(UMSEHEN_KNOTEN)
        umsehen.append(
            Node(package='robot_navigation', executable=UMSEHEN_KNOTEN,
                 name=UMSEHEN_KNOTEN, output='screen',
                 parameters=parameter(*([werte] if werte else []))))

    # Paket Freikommen: der Knoten bei 7 s mit dem Waechter, vor Nav2 (der
    # BT-Knoten BackUp baut seinen Klienten beim Laden des Baums). Ohne
    # eigene Parameter (Grenzen sind Konstanten). Mit false: kein Knoten mehr.
    freikommen_knoten = []
    if freikommen:
        freikommen_knoten.append(
            Node(package='robot_navigation', executable=FREIKOMMEN_KNOTEN,
                 name=FREIKOMMEN_KNOTEN, output='screen',
                 parameters=parameter(*([ZURUECK_KNOTEN] if zurueck else []))))
    if zurueck:
        # vor dem Kollisionsmonitor (12 s): Er prüft von Anfang an gegen diese Kontur
        freikommen_knoten.append(
            Node(package='robot_navigation', executable=MONITOR_KONTUR_KNOTEN,
                 name=MONITOR_KONTUR_KNOTEN, output='screen', parameters=parameter()))

    # Einparken: der Knoten bei 7 s mit dem Waechter, vor Nav2 (die BT-Knoten
    # ComputePathToPose und IsPathValid bauen ihre Klienten beim Laden des
    # Baums); der planner_server bietet Aktion und Pruefdienst dann unter
    # planer/... an. Mit false: kein Knoten mehr, keine Umbenennung.
    einparken_knoten, planer_umbenennung = [], {}
    if einparken:
        einparken_knoten.append(
            Node(package='robot_navigation', executable=EINPARKEN_KNOTEN,
                 name=EINPARKEN_KNOTEN, output='screen',
                 parameters=parameter(EINPARKEN_PARAMETER,
                                      *([ANNAEHERUNG_PARAMETER] if annaeherung else []),
                                      *([ZURUECK_PLANER] if zurueck else []))))
        planer_umbenennung = {'remappings': list(EINPARKEN_UMBENENNUNG)}

    nav2 = (nav2_real, NAV2_RAUMFAHRT)
    # Mit annaeherung:=true als letzte Datei das Overlay (Planer-Kreis, Regler
    # „Gerade“) und der Kollisionsmonitor mit Annäherung; ohne Schalter wie vorher.
    annaeherung_nav2 = [NAV2_ANNAEHERUNG] if annaeherung else []
    kollisionsmonitor = [KOLLISIONSMONITOR_ANNAEHERUNG if annaeherung else KOLLISIONSMONITOR]
    if zurueck:
        kollisionsmonitor.append(KOLLISIONSMONITOR_ZURUECK)
    eintraege = []
    if zusatz:
        eintraege.append(LogInfo(msg=f'{ZUSATZ_MELDUNG}: {zusatz}'))
    if stufe != 'aus':
        eintraege.append(LogInfo(msg=WIEDERFINDEN_MELDUNGEN[stufe]))
    # (nicht ``zusatz``: das ist die Parameterdatei der Simulation, s. parameter())
    for zusatz_name, an in zusaetze.items():
        if an:
            eintraege.append(LogInfo(msg=WIEDERFINDEN_ZUSATZ_MELDUNGEN[zusatz_name]))
    if freikommen and not zurueck:
        eintraege.append(LogInfo(msg=FREIKOMMEN_MELDUNG))
    if einparken:
        eintraege.append(LogInfo(msg=EINPARKEN_MELDUNG))
    if annaeherung:
        eintraege.append(LogInfo(msg=ANNAEHERUNG_MELDUNG))
    if zurueck:
        eintraege.append(LogInfo(msg=ZURUECK_MELDUNG))
    if sensorheilung:
        eintraege.append(LogInfo(msg=SENSORHEILUNG_MELDUNG))
    if weiterfahren:
        eintraege.append(LogInfo(msg=WEITERFAHREN_MELDUNG))
    eintraege += [
        # Einziger Besitzer von map -> odom. Kein slam_toolbox, kein
        # statisches map -> odom.
        TimerAction(period=AMCL_S, actions=[
            Node(package='nav2_amcl', executable='amcl', name='amcl', output='screen',
                 parameters=parameter(nav2_real)),
            Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
                 name='lifecycle_manager_amcl', output='screen',
                 parameters=parameter({'autostart': True, 'node_names': ['amcl']})),
        ]),
        # Standort erst nach eindeutigem Vollscan-Abgleich (K-6a); sonst
        # bleibt /localization/ready false und das Fahrtor zu. Ab pruefen
        # zusaetzlich nur bei frisch bestaetigter laufender Lagepruefung; ab
        # suchen sucht der Waechter nach einem Verlust im Stand neu.
        TimerAction(period=WAECHTER_S, actions=[
            Node(package='robot_navigation', executable='localization_guard',
                 name='localization_guard', output='screen',
                 parameters=parameter(waechter)),
            *lokalisierer,
            *freikommen_knoten,
            *einparken_knoten,
        ]),
        TimerAction(period=NAV2_S, actions=[
            Node(package='nav2_planner', executable='planner_server',
                 name='planner_server', output='screen',
                 parameters=parameter(*nav2, *annaeherung_nav2),
                 **planer_umbenennung),
            # Die lokale Kostenkarte laeuft in diesem Prozess (lidar_layer).
            # Mit einparken:=true als dritte Datei nav2_einparken.yaml.
            Node(package='nav2_controller', executable='controller_server',
                 name='controller_server', output='screen',
                 parameters=parameter(*nav2, *([NAV2_EINPARKEN] if einparken else []),
                                      *annaeherung_nav2),
                 remappings=[('cmd_vel', 'cmd_vel_nav_raw')]),
            # Humble laedt beim Aktivieren des bt_navigator auch dessen
            # zweiten Standardbaum und erwartet dafuer die Recovery-Aktionen.
            # Ihre Fahrbefehle bleiben von der Fahrkette getrennt.
            Node(package='nav2_behaviors', executable='behavior_server',
                 name='behavior_server', output='screen', parameters=parameter(*nav2),
                 remappings=[('cmd_vel', 'cmd_vel_recovery_blocked')]),
            Node(package='nav2_bt_navigator', executable='bt_navigator',
                 name='bt_navigator', output='screen',
                 parameters=parameter(*nav2, {'default_nav_to_pose_bt_xml': baum})),
            # Mit freikommen:=true als dritte Datei das Overlay (Schutzbereich:
            # hebt „rueckwaerts nie“ auf, nur bis 0,05 m/s); ohne Schalter zwei.
            Node(package='nav2_velocity_smoother', executable='velocity_smoother',
                 name='velocity_smoother', output='screen',
                 parameters=parameter(*nav2, *([NAV2_FREIKOMMEN] if freikommen else [])),
                 remappings=[('cmd_vel', 'cmd_vel_nav'),
                             ('cmd_vel_smoothed', 'cmd_vel_smoothed')]),
            Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
                 name='lifecycle_manager_navigation', output='screen',
                 parameters=parameter({'autostart': True,
                                       'node_names': list(NAV2_KNOTEN_SELBST if stufe == 'selbst'
                                                          else NAV2_KNOTEN)})),
        ]),
        TimerAction(period=SCHUTZ_S, actions=[
            # Letzte Instanz vor /cmd_vel; einzige Quelle der Laser.
            Node(package='nav2_collision_monitor', executable='collision_monitor',
                 name='collision_monitor', output='screen',
                 parameters=parameter(*kollisionsmonitor)),
            Node(package='nav2_lifecycle_manager', executable='lifecycle_manager',
                 name='lifecycle_manager_collision', output='screen',
                 parameters=parameter({'autostart': True,
                                       'node_names': ['collision_monitor']})),
            # Alle Schalter als echte Wahrheitswerte; das Tor prueft sie
            # beim Start und startet sonst nicht. Mit
            # wiederfinden_heck_bestaetigt:=true dazu
            # allow_look_around_unseen_rear (sonst dasselbe Woerterbuch).
            Node(package='robot_navigation', executable='cmd_vel_mission_gate',
                 name='cmd_vel_mission_gate', output='screen',
                 parameters=parameter(tor)),
            # NOT-AUS: /safety/estop_request (App) -> /safety/estop.
            Node(package='safety_monitor', executable='safety_monitor',
                 name='safety_monitor', output='screen', parameters=parameter(not_aus)),
            # Wie mission_manager.launch.py mit enable_real_go_to_room:=true
            # und cancel_go_to_room_on_estop:=true; Erkundung bleibt Simulation.
            # Ab pruefen dazu report_localization_state (Standort im Klartext).
            Node(package='mission_manager', executable='mission_manager',
                 name='mission_manager', output='screen',
                 parameters=parameter(katalog, auftrag)),
            *umsehen,
        ]),
    ]
    return eintraege


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'karte', default_value='',
            description='Absoluter Pfad zur map.yaml einer Fassung aus dem Kartenspeicher '
                        '(~/.local/share/amadeus/maps/NAME/VERSION/). Pflicht.'),
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='Wie die Basis gestartet ist (true/false); setzt nur '
                        'hwt601_active_drive des Fahrtors.'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='An karte_ansehen.launch.py durchgereicht (Kartenspeicher, '
                        'Raumspeicher, App-Verbindung).'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='An karte_ansehen.launch.py durchgereicht.'),
        DeclareLaunchArgument(
            'zusatz_parameter', default_value='',
            description='NUR Simulation: Parameterdatei, zuletzt an jeden Knoten dieses '
                        'Kerns angehaengt. Leer (Vorgabe): keine.'),
        DeclareLaunchArgument(
            'wiederfinden', default_value=WIEDERFINDEN_VORGABE,
            description='Paket Wiederfinden: aus (Vorgabe, wie vor dem Paket), beobachten '
                        '(laufende Lageprüfung nur als Status), pruefen (Lageprüfung ist '
                        'Freigabebedingung des Wächters; am Roboter nur ohne Antrieb), '
                        'suchen (dazu neue Suche im Stand nach einem Verlust; am Roboter mit '
                        'Antrieb statt pruefen), umsehen (dazu Umsehen-Fenster des Wächters '
                        'und Umsehen-Knoten; ohne Zusatz heck_bestaetigt dreht Amadeus nicht) '
                        'oder selbst (nur mit heck_bestaetigt: sucht den Standort mit kurzen '
                        'Bewegungen, auch gleich nach dem Start, und gibt nicht auf).'),
        DeclareLaunchArgument(
            'wiederfinden_bewegung_scharf', default_value=WIEDERFINDEN_ZUSATZ_VORGABE,
            description='Zusatz des Pakets Wiederfinden (true/false, Vorgabe false), nur mit '
                        'wiederfinden pruefen, suchen, umsehen oder selbst: Bewegung ohne '
                        'Fahrbefehl entzieht die Standortfreigabe des Wächters '
                        '(unbidden_motion_loss); '
                        'gerades Schieben ohne Drehung bemerkt er nicht.'),
        DeclareLaunchArgument(
            'wiederfinden_heck_bestaetigt', default_value=WIEDERFINDEN_ZUSATZ_VORGABE,
            description='Zusatz des Pakets Wiederfinden (true/false, Vorgabe false), nur mit '
                        'wiederfinden umsehen oder selbst (dort Pflicht): Amadeus dreht beim '
                        'Umsehen von selbst auf der Stelle, obwohl der Laser den Bereich direkt '
                        'hinter ihm nicht sieht '
                        '(Fahrtor allow_look_around_unseen_rear, Umsehen-Knoten '
                        'rear_unseen_confirmed; KONZEPT 10.18).'),
        DeclareLaunchArgument(
            FREIKOMMEN, default_value=FREIKOMMEN_VORGABE,
            description='Paket Freikommen (true/false, Vorgabe false): an einer Engstelle '
                        'setzt Amadeus selbst kurz zurück (gerade, höchstens 0,40 m, nur auf '
                        'der eben gefahrenen Spur). Nur mit wiederfinden pruefen, suchen, '
                        'umsehen oder selbst; mit Antrieb erst nach der Antriebsprobe '
                        'rückwärts. Nach '
                        'hinten sieht er nichts: hinter ihm nichts abstellen, solange er an '
                        'einer Engstelle steht.'),
        DeclareLaunchArgument(
            ANNAEHERUNG, default_value=ANNAEHERUNG_VORGABE,
            description='Paket Annäherung (true/false, Vorgabe false), nur mit einparken:=true: '
                        'Der Kollisionsmonitor bremst an der gepolsterten Kontur statt 12 cm '
                        'davor jede Bewegung anzuhalten (Drehen und Zurückweichen bleiben '
                        'möglich); Planer-Kreis 0,25 m; Einparken mit Drehkreis und Platz '
                        'hinter der Tür aus der Kontur und Regler „Gerade“ (KONZEPT 10.40).'),
        DeclareLaunchArgument(
            EINPARKEN, default_value=EINPARKEN_VORGABE,
            description='Einparken (true/false, Vorgabe false): vor engen Türen der '
                        'gespeicherten Karte hält Amadeus auf der Türachse, dreht auf der '
                        'Stelle zur Tür und fährt gerade hindurch; ohne Platz zum Drehen oder '
                        'mit Hindernis bleibt der Weg des Planers. Ein Knoten mehr '
                        '(tuerweg_planer) vor dem Planer, Baum mit Etappen.'),
        DeclareLaunchArgument(
            SENSORHEILUNG, default_value=SENSORHEILUNG_VORGABE,
            description='Selbstheilung der Sensoren (true/false, Vorgabe false): Nach einer '
                        'Unterbrechung von Kreisel oder Radsensoren hält Amadeus an und fährt '
                        'von selbst weiter, sobald sie wieder gesund sind, statt bis zum '
                        'Neustart zu sperren (KONZEPT 10.42).'),
        DeclareLaunchArgument(
            WEITERFAHREN, default_value=WEITERFAHREN_VORGABE,
            description='Von selbst weiterfahren (true/false, Vorgabe false), nur mit '
                        'sensorheilung:=true und wiederfinden pruefen, suchen, umsehen oder '
                        'selbst: Gibt Nav2 auf, wartet Amadeus im Stand und fährt dieselbe '
                        'Raumfahrt weiter, sobald es geht (KONZEPT 10.42).'),
        OpaqueFunction(function=_pruefen),

        LogInfo(msg='Raumfahrt-Kern: Raumfahrten ohne Nahbereichssensoren und ohne Kamera. '
                    'Neue Hindernisse sieht nur der Laser, etwa 75 cm über dem Boden; '
                    'Niedrigeres sieht Amadeus nicht.'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(KARTE_ANSEHEN),
            launch_arguments={
                'karte': LaunchConfiguration('karte'),
                'app_dienste': LaunchConfiguration('app_dienste'),
                'rosbridge': LaunchConfiguration('rosbridge'),
                # Fest: NOT-AUS, Raumauftrag und Status in der App, nur begrenzt
                'app_modus': APP_MODUS,
            }.items()),

        OpaqueFunction(function=_knoten),
    ])

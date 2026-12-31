#!/usr/bin/env python3
# =====================================================================
#  raumfahrt.launch.py  -  auf der Handkarte zu einem benannten Raum fahren
# ---------------------------------------------------------------------
#  Teil des Werkzeugs „Wohnung kartografieren“, Stufe K-6
#  (docs/handkartierung/KONZEPT.md, Abschnitte 6, 9 und 10.6; MASTERPLAN
#  Abschnitt 11, Nachtrag 07.12.2026): Amadeus findet sich auf der
#  gespeicherten Handkarte wieder und faehrt auf einen Raumauftrag
#  (go_to_room) zum Fahrziel eines Raums aus dem Raumspeicher.
#
#  Startet zwei Dateien daneben (relativ zu dieser eingebunden):
#    raumfahrt_basis.launch.py  Laser STL-27L mit Montagepose,
#        /scan_normiert, Kreisel HWT601, Radsensoren oder Antrieb, EKF
#        (/odom); wie slam_lidar_hwt601.launch.py, aber ohne slam_toolbox;
#    raumfahrt_kern.launch.py   „Karte ansehen“ mit der Fassung (App-
#        Verbindung im app_modus raumfahrt), Wiederfinden (AMCL,
#        localization_guard, global_scan_localizer), Nav2 mit Neuplanung
#        um neue Hindernisse und Warten im Stand (ohne Dreh- oder
#        Rueckwaerts-Recovery), Kollisionsmonitor nur mit dem Laser, Fahrtor, safety_monitor
#        (NOT-AUS der App) und mission_manager (go_to_room echt; ein NOT-AUS
#        beendet die Raumfahrt).
#
#  Startet NICHT: slam_toolbox, Nahbereichssensoren (VL53), Kamera (OAK),
#  Erkunder, bt_orchestrator, Fernbedienung. Die geparkten Startdateien
#  (nav_localized, nav_real, nav_mapping) bleiben unveraendert.
#
#  Entscheidung des Projektinhabers vom 07.12.2026 (docs/handkartierung/
#  KONZEPT.md 10.6), wörtlich: „Die Nahbereichssensoren bleiben erstmal
#  deaktiviert. Wir befinden uns im abgesicherten Labormodus. Das heißt, ich
#  muss auch nicht mit Nothalten mitgehen, sondern der Roboter kann sich frei
#  in der Wohnung bewegen, da sie speziell präpariert wurde für den Roboter.“
#  Rahmen: ganze Wohnung, ohne Nahbereichssensoren, niemand geht mit.
#  Deshalb sieht der Laser neue Hindernisse live (lokale Kostenkarte,
#  nav2_raumfahrt.yaml) und ist die einzige Quelle des Kollisionsmonitors
#  (kollisionsmonitor_raumfahrt.yaml, haelt nur vorne).
#
#  GRENZE: Der Laser misst nur in einer Ebene etwa 75 cm ueber dem Boden
#  (0,66 m ueber base_link). Was niedriger ist - Kisten, Hocker, Schwellen,
#  Kabel -, sieht Amadeus weder in der Karte noch live; davor haelt nichts
#  an. Hinter Amadeus verdeckt der Mast einen Bereich.
#
#  Jede Fahrt braucht ihre eigene, festgehaltene Freigabe aus dem Auftrag
#  (docs/handkartierung/AUFTRAG.md); der Rahmen vom 07.12.2026 ersetzt sie
#  nicht, LAB-1 deckt sie nicht. Vor der ersten Raumfahrt: diese Kette ohne
#  Antrieb bestanden (K-6b), Fahrziele in der App gesetzt, NOT-AUS der App
#  wirkt. antrieb:=true nur mit App-Verbindung (app_dienste und rosbridge
#  true), sonst erreicht der NOT-AUS der App Amadeus nicht.
#
#  antrieb:=false (Vorgabe): motorlos. Die Radsensoren werden nur gelesen,
#  niemand nimmt /cmd_vel ab; Wiederfinden, Nav2, Fahrtor und
#  Kollisionsmonitor laufen trotzdem, so wird die ganze Kette ohne Bewegung
#  geprueft.
#
#  AMADEUS BEWEGT SICH VON SELBST, ohne Raumauftrag, nur mit antrieb:=true
#  UND wiederfinden umsehen oder selbst MIT wiederfinden_heck_bestaetigt.
#  Mit selbst auch gleich nach dem Start (KONZEPT 10.42).
#
#  wiederfinden (Vorgabe aus): Schalter des Pakets Wiederfinden, an den Kern
#  durchgereicht (Stufen und Wirkung: Kopf von raumfahrt_kern.launch.py). In
#  diesem Stand startbar: aus (wie vor dem Paket), beobachten (laufende
#  Lagepruefung nur als Status, niemand handelt danach), pruefen (die
#  Lagepruefung ist Freigabebedingung des Waechters) NUR OHNE Antrieb und
#  suchen (dazu sucht der Waechter nach einem Verlust im Stand von selbst
#  neu), auch mit Antrieb, umsehen (dazu Umsehen-Fenster des Waechters
#  und der Umsehen-Knoten localization_look_around), auch mit Antrieb, und
#  selbst (dazu sucht Amadeus seinen Standort mit kurzen Bewegungen, auch
#  gleich nach dem Start; verlangt wiederfinden_heck_bestaetigt:=true;
#  KONZEPT 10.42), auch mit Antrieb. Ohne
#  den Zusatz wiederfinden_heck_bestaetigt dreht Amadeus mit umsehen nicht:
#  Der Knoten legt keinen Sender fuer Fahrbefehle an und lehnt jedes
#  Fenster ab (Bereich hinter Amadeus nicht einsehbar). Der Zusatz
#  wiederfinden_heck_bestaetigt (true/false, Vorgabe false, an den Kern
#  durchgereicht) gilt nur mit umsehen und selbst; mit true dreht Amadeus beim
#  Umsehen von selbst auf der Stelle (Wirkung und Zustimmung des
#  Projektinhabers: Kopf des Kerns, KONZEPT 10.18); nach dem Absetzen nicht
#  direkt hinter ihm stehen bleiben. Gebaut ist auch der Zusatz
#  wiederfinden_bewegung_scharf (true/false, Vorgabe false, an den Kern
#  durchgereicht): nur mit wiederfinden pruefen, suchen, umsehen oder selbst; mit
#  true entzieht Bewegung ohne Fahrbefehl die Standortfreigabe (Wirkung:
#  Kopf des Kerns). pruefen mit antrieb:=true bricht
#  ebenso ab: Entscheidung des Integrators 3.8 (KONZEPT 10.16), pruefen geht
#  nur zusammen mit suchen mit Antrieb an den Roboter; mit Antrieb gilt
#  dafuer wiederfinden:=suchen, das pruefen einschliesst (Kern:
#  WIEDERFINDEN_NUR_OHNE_ANTRIEB). Ohne suchen bliebe Amadeus nach einem
#  Standortverlust bis zum Neustart stehen.
#
#  freikommen: Schalter des Pakets Freikommen (KONZEPT 10.15; true/false,
#  Vorgabe false, an den Kern durchgereicht; Wirkung und Pruefung: Kopf des
#  Kerns). Mit true setzt Amadeus an einer Engstelle selbst kurz zurueck:
#  gerade, hoechstens 0,40 m, nur auf der eben vorwaerts gefahrenen Spur,
#  nur mit bestaetigter Lage. Nach hinten sieht er nichts (Mastschatten):
#  hinter ihm nichts abstellen, solange er an einer Engstelle steht. Nur mit
#  wiederfinden pruefen, suchen, umsehen oder selbst; mit antrieb:=true erst nach
#  der Antriebsprobe rueckwaerts (freikommen_spur.RUECKWAERTS_PROBE belegt,
#  Entscheidung des Integrators 4.10); sonst bricht der Kern vor dem Start
#  ab. Mit false oder ohne das Argument: derselbe Lauf wie vor dem Paket.
#
#  einparken: Schalter Einparken vor engen Tueren (KONZEPT 10.32;
#  true/false, Vorgabe false, an den Kern durchgereicht; Wirkung und
#  Pruefung: Kopf des Kerns). Mit true haelt Amadeus vor engen Tueren der
#  gespeicherten Karte auf der Tuerachse, dreht auf der Stelle zur Tuer und
#  faehrt gerade hindurch. Mit false oder ohne das Argument: derselbe Lauf
#  wie vorher.
#
#  annaeherung: Paket Annaeherung (KONZEPT 10.40; true/false, Vorgabe false,
#  an den Kern durchgereicht; nur mit einparken:=true; Wirkung und Pruefung:
#  Kopf des Kerns). Mit true bremst der Kollisionsmonitor an der
#  gepolsterten Kontur statt 12 cm davor jede Bewegung anzuhalten, und
#  Planer und Einparken rechnen mit der echten Kontur. Mit false oder ohne
#  das Argument: derselbe Lauf wie vorher.
#
#  sensorheilung: Selbstheilung der Sensoren (KONZEPT 10.42; true/false,
#  Vorgabe false, an Kern und Basis durchgereicht; Wirkung: Kopf von Kern
#  und Basis). Mit true sperrt eine Unterbrechung von Kreisel oder
#  Radsensoren nicht mehr bis zum Neustart: Amadeus haelt an, die Sensoren
#  werden neu geprueft, und die laufende Raumfahrt geht weiter.
#
#  weiterfahren: Von selbst weiterfahren (KONZEPT 10.42; true/false, Vorgabe
#  false, an den Kern durchgereicht; nur mit sensorheilung:=true und
#  wiederfinden pruefen, suchen, umsehen oder selbst; Wirkung: Kopf des
#  Kerns). Mit true behaelt Amadeus seinen Auftrag, wenn ihn eine Person
#  oder ein Hindernis anhaelt, und faehrt von selbst weiter, sobald es geht.
#
#  Gestartet wird ueber
#      bash tools/kartierung/start_raumfahrt.sh --steht-still [--antrieb]
#                                               [--fassung ID]
#                                               [--wiederfinden STUFE]
#                                               [--bewegung-scharf]
#                                               [--heck-bestaetigt]
#                                               [--freikommen]
#                                               [--einparken]
#                                               [--annaeherung]
#                                               [--sensorheilung]
#                                               [--weiterfahren]
#  Das Skript prueft vorher (tools/kartierung/raumfahrt_pruefen.py
#  --vor-start), waehlt die Fassung wie start_karte_ansehen.sh und startet
#  diese Datei ueber ihren Pfad, ohne Neubau. Der Kreisel misst nach dem
#  Start seinen Nullpunkt; Amadeus muss so lange stillstehen
#  (stillstand_bestaetigt:=true) und faehrt erst, wenn
#  tools/kartierung/raumfahrt_pruefen.py --zustand BEREIT meldet. Auftrag:
#  tools/kartierung/raumauftrag.py --raum NAME oder die App; Abbrechen:
#  raumauftrag.py --abbrechen (kein Halt); Halt: NOT-AUS der App.
#  Beenden mit GENAU EINEM SIGINT an den Start, nie an die Prozessgruppe
#  (tools/kartierung/README.md).
#
#  Vorpruefung (bevor irgendetwas startet, auch der Laser): dieselben
#  Pruefungen, die Kern und Basis beim Einbinden selbst ausfuehren, und dazu:
#    - Nur die eigenen Argumente (ARGUMENTE: karte, antrieb,
#      stillstand_bestaetigt, hwt601_accel_ms, app_dienste, rosbridge,
#      wiederfinden, wiederfinden_bewegung_scharf,
#      wiederfinden_heck_bestaetigt). Seit dem Paket Freikommen gehoert auch
#      freikommen dazu, seit dem Einparken auch einparken, seit dem Paket
#      Annaeherung auch annaeherung, seit KONZEPT 10.42 auch sensorheilung
#      und weiterfahren: vierzehn Argumente.
#      ros2 launch setzt jedes NAME:=WERT der Kommandozeile als
#      Launch-Konfiguration, bevor diese Datei laeuft (auch --launch-prefix
#      als launch-prefix), und Launch-Konfigurationen gelten global: in
#      jeder eingebundenen Datei. tf_yaw:=-1.5708 drehte so still die
#      Montagepose des Lasers in stl27l.launch.py, port:= seinen Anschluss.
#      Die Vorpruefung sieht in context.launch_configurations genau die
#      Kommandozeile und die Vorgaben der eigenen DeclareLaunchArgument
#      (die eingebundenen Dateien laufen erst danach) und bricht bei jedem
#      anderen Namen ab, auch wenn der Wert der Vorgabe dort gliche.
#    - zusatz_parameter gibt es hier nicht; jeder Wert bricht ab, auch ein
#      leerer. Nur die Simulation startet raumfahrt_kern.launch.py allein
#      (mit gespielten Geraeten) und gibt ihm eine Parameterdatei;
#      start_raumfahrt.sh gibt ihn nie an.
#    - encoder_start_verzoegerung_s ist hier fest 24 s und geht als festes
#      Argument an die Basis, nicht von der Kommandozeile; jede Angabe dort
#      bricht ab. Warum 24 s: Kopf von raumfahrt_basis.launch.py.
#    - Mit App-Verbindung (app_dienste und rosbridge true) dieselbe Pruefung
#      der installierten rosbridge wie app_dienste.launch.py (kennt sie die
#      Begrenzung?). Dort laeuft sie erst, wenn die Basis schon startet;
#      hier bricht eine fehlende oder zu alte rosbridge vorher ab.
#    - Mit Antrieb: App-Verbindung Pflicht, und zwar dort, wohin sich die
#      App verbindet: rosbridge_address 0.0.0.0, rosbridge_port 9090 (die
#      Vorgaben von app_dienste.launch.py; von der Kommandozeile nicht
#      aenderbar, siehe oben). Sonst erreicht der NOT-AUS der App Amadeus
#      nicht.
#    - Mit Antrieb keine Stufe aus WIEDERFINDEN_NUR_OHNE_ANTRIEB des Kerns
#      (wiederfinden:=pruefen; mit Antrieb wiederfinden:=suchen).
#    - Kein noch nicht gebauter Zusatz aus WIEDERFINDEN_ZUSAETZE des Kerns
#      (in diesem Stand keiner); geprueft vor der Erlaubnisliste, damit der
#      Grund „noch nicht gebaut“ heisst. wiederfinden_bewegung_scharf und
#      wiederfinden_heck_bestaetigt prueft der Kern (true/false, true nur
#      mit den Stufen, fuer die der Zusatz gilt; selbst verlangt
#      heck_bestaetigt).
#    - freikommen prueft der Kern (true/false; true nur mit wiederfinden
#      pruefen, suchen, umsehen oder selbst, mit Antrieb nur nach der
#      Antriebsprobe rueckwaerts, Stand der Knoten).
#    - einparken prueft der Kern (true/false, Dateien, Stand der Knoten).
#    - sensorheilung pruefen Kern und Basis (true/false, Stand der Knoten),
#      weiterfahren der Kern (true/false; true nur mit sensorheilung:=true
#      und den Stufen ab pruefen, Stand der Knoten).
# =====================================================================
import importlib.util
import os

from ament_index_python.packages import PackageNotFoundError, get_package_prefix
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

HIER = os.path.dirname(os.path.realpath(__file__))
BASIS = os.path.join(HIER, 'raumfahrt_basis.launch.py')
KERN = os.path.join(HIER, 'raumfahrt_kern.launch.py')
# Wie karte_ansehen.launch.py sie einbindet (relativ zu dieser Datei)
APP_DIENSTE = os.path.join(HIER, 'app_dienste.launch.py')

# Fest an die Basis: Radsensoren bzw. Antrieb starten nach 24 s (Kopf dort)
ENCODER_START_S = '24.0'
# Vorgaben von app_dienste.launch.py; dorthin verbindet sich die App
# (ws://<jetson>:9090). Von der Kommandozeile nicht aenderbar (ARGUMENTE).
APP_ADRESSE = '0.0.0.0'
APP_PORT = '9090'
# Die einzigen Argumente dieser Datei (deklariert unten, Kopf). Jedes andere
# von der Kommandozeile bricht ab: Es gaelte still in allen eingebundenen
# Startdateien (Laser, Kreisel, Kern, App-Dienste).
ARGUMENTE = ('karte', 'antrieb', 'stillstand_bestaetigt', 'hwt601_accel_ms', 'app_dienste',
             'rosbridge', 'wiederfinden', 'wiederfinden_bewegung_scharf',
             'wiederfinden_heck_bestaetigt', 'freikommen', 'einparken', 'annaeherung',
             'sensorheilung', 'weiterfahren')
# Paket Wiederfinden, Entscheidung des Integrators 3.8 (KONZEPT 10.16): Die
# Stufen in WIEDERFINDEN_NUR_OHNE_ANTRIEB des Kerns (nur pruefen) startet die
# Raumfahrt nur ohne Antrieb; mit Antrieb gilt dafuer suchen. Grund je Stufe
# woertlich, damit Auftraege ihn mit grep finden.
NUR_OHNE_ANTRIEB_GRUND = {
    'pruefen': ('wiederfinden:=pruefen nur ohne Antrieb (antrieb:=false): pruefen geht nur '
                'zusammen mit suchen mit Antrieb an den Roboter (Entscheidung des Integrators '
                '3.8); mit Antrieb wiederfinden:=suchen (schließt pruefen ein), mit pruefen '
                'allein bliebe Amadeus nach einem Standortverlust bis zum Neustart stehen; '
                'nichts gestartet.'),
}


def _modul_aus(pfad, name):
    """Eine Startdatei daneben als Modul laden; startet nichts."""
    if not os.path.isfile(pfad):
        raise RuntimeError(f'Startdatei fehlt: {pfad}; nichts gestartet.')
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _pruefung_aus(pfad, name):
    """Die Pruefung einer eingebundenen Datei (dieselbe, die sie selbst ausfuehrt)."""
    return _modul_aus(pfad, name)._pruefen


def _rosbridge_pruefen():
    """Wie app_dienste.launch.py pruefen, dass die installierte rosbridge begrenzt.

    rosbridge uebergeht unbekannte Parameter still; ohne Begrenzung bliebe die
    Verbindung zur App offen. Ohne rosbridge erreicht der NOT-AUS der App
    Amadeus nicht.
    """
    dienste = _modul_aus(APP_DIENSTE, 'raumfahrt_app_dienste_pruefung')
    try:
        praefix = get_package_prefix('rosbridge_server')
    except PackageNotFoundError as fehler:
        raise RuntimeError(
            'Paket rosbridge_server fehlt in der geladenen Umgebung: ohne Verbindung zur '
            'App erreicht ihr NOT-AUS Amadeus nicht; nichts gestartet.') from fehler
    skript = os.path.join(praefix, 'lib', 'rosbridge_server', 'rosbridge_websocket')
    fehlt = dienste.begrenzung_bekannt(skript)
    if fehlt:
        raise RuntimeError(
            'rosbridge_server ist zu alt für die Begrenzung (nötig ab 2.0.7; unbekannt: '
            + ', '.join(fehlt) + '). Sie würde still übergangen und die Verbindung zur App '
            'bliebe offen; nichts gestartet.')


def _pruefen(context):
    """Alles pruefen, bevor irgendetwas startet (auch der Laser).

    Kern und Basis pruefen sich beim Einbinden selbst; hier laufen dieselben
    Pruefungen vorher, damit bei einem Fehler auch die Basis nicht startet.
    Zuerst die Erlaubnisliste (davor nur zusatz_parameter und die noch nicht
    gebauten Zusaetze des Pakets Wiederfinden, je mit eigenem Grund): Hier
    stehen in context.launch_configurations nur die Kommandozeile und die
    Vorgaben der eigenen Argumente.
    """
    konfiguration = context.launch_configurations
    # Nur die Simulation startet den Kern allein und gibt ihm eine Datei.
    if 'zusatz_parameter' in konfiguration:
        raise RuntimeError('zusatz_parameter nur für die Simulation des Kerns; '
                           'nichts gestartet.')
    kern = _modul_aus(KERN, 'raumfahrt_kern_pruefung')
    # Paket Wiederfinden: noch nicht gebaute Zusaetze (derselbe Grund wie im
    # Kern, vor der Erlaubnisliste; sie stehen nicht in ARGUMENTE)
    kern._zusaetze_pruefen(context)
    fremd = sorted(name for name in konfiguration if name not in ARGUMENTE)
    if fremd:
        raise RuntimeError(
            'Argument ' + ', '.join(f'{name}:=' for name in fremd) + ' nimmt die Raumfahrt '
            'nicht an; erlaubt sind nur ' + ', '.join(f'{name}:=' for name in ARGUMENTE)
            + '. Jedes andere gaelte still in allen eingebundenen Startdateien (z. B. '
            'Montagepose oder Anschluss des Lasers, App-Verbindung auf '
            f'{APP_ADRESSE}:{APP_PORT}, encoder_start_verzoegerung_s fest {ENCODER_START_S} s); '
            'nichts gestartet.')
    # Kern: karte, antrieb, app_dienste, rosbridge, wiederfinden (und
    # Zusaetze), zusatz_parameter, themen_begrenzen, Dateien, Stand von
    # mission_manager und Fahrtor (ab wiederfinden:=beobachten auch des
    # Lokalisierers, ab pruefen auch von Waechter und mission_manager, ab
    # suchen auch des Wiederfinden-Ablaufs, ab umsehen auch von
    # Umsehen-Knoten und Drehbereich, mit selbst auch der Regeln fuer
    # mehrere Ansichten und Nachruecken, mit
    # wiederfinden_bewegung_scharf:=true auch von Waechter,
    # Lokalisierungsvertrag und Missionsregeln, mit
    # wiederfinden_heck_bestaetigt:=true auch von Fahrtor und Umsehen-Knoten).
    # Mit sensorheilung und weiterfahren der Stand ihrer Knoten.
    # Basis: antrieb, stillstand_bestaetigt, hwt601_accel_ms,
    # encoder_start_verzoegerung_s, sensorheilung, Dateien.
    kern._pruefen(context)
    _pruefung_aus(BASIS, 'raumfahrt_basis_pruefung')(context)

    def wahr(name):
        return LaunchConfiguration(name).perform(context) == 'true'

    antrieb = wahr('antrieb')
    app = wahr('app_dienste') and wahr('rosbridge')
    if antrieb and not app:
        raise RuntimeError(
            'Mit Antrieb nur mit App-Verbindung (app_dienste:=true, rosbridge:=true): '
            'niemand geht mit, der NOT-AUS der App muss Amadeus erreichen; '
            'nichts gestartet.')
    # Paket Wiederfinden (Kopf): pruefen nur ohne Antrieb, mit Antrieb gilt
    # dafuer suchen. Die Stufe hat der Kern schon geprueft.
    stufe = LaunchConfiguration('wiederfinden').perform(context)
    if antrieb and stufe in kern.WIEDERFINDEN_NUR_OHNE_ANTRIEB:
        raise RuntimeError(NUR_OHNE_ANTRIEB_GRUND[stufe])
    # rosbridge_address und rosbridge_port stehen nicht in ARGUMENTE: Die
    # App-Verbindung liegt immer auf den Vorgaben von app_dienste.launch.py
    # (APP_ADRESSE:APP_PORT), dorthin verbindet sich die App.
    if app:
        _rosbridge_pruefen()
    return []


def generate_launch_description():
    antrieb = LaunchConfiguration('antrieb')
    return LaunchDescription([
        DeclareLaunchArgument(
            'karte', default_value='',
            description='Absoluter Pfad zur map.yaml einer Fassung aus dem Kartenspeicher '
                        '(~/.local/share/amadeus/maps/NAME/VERSION/). Pflicht.'),
        DeclareLaunchArgument(
            'antrieb', default_value='false',
            description='true bestromt den Antrieb; nur mit der Freigabe aus dem Auftrag. '
                        'false: motorlos, Radsensoren nur gelesen.'),
        DeclareLaunchArgument(
            'stillstand_bestaetigt', default_value='false',
            description='Muss true sein: Amadeus steht beim Start still (Nullpunkt des '
                        'Kreisels).'),
        DeclareLaunchArgument(
            'hwt601_accel_ms', default_value='2000',
            description='Anfahrrampe des Antriebs [ms], ganze Zahl 100..2000.'),
        DeclareLaunchArgument(
            'app_dienste', default_value='true',
            description='Kartenspeicher, Raumspeicher und App-Verbindung mitstarten; '
                        'mit Antrieb Pflicht.'),
        DeclareLaunchArgument(
            'rosbridge', default_value='true',
            description='Verbindung zur App (begrenzt, app_modus raumfahrt, 0.0.0.0:9090); '
                        'mit Antrieb Pflicht.'),
        DeclareLaunchArgument(
            'wiederfinden', default_value='aus',
            description='Paket Wiederfinden: aus (Vorgabe, wie vor dem Paket), beobachten '
                        '(laufende Lageprüfung nur als Status, niemand handelt danach), pruefen '
                        '(Lageprüfung ist Freigabebedingung des Wächters; nur ohne Antrieb), '
                        'suchen (dazu neue Suche im Stand nach einem Verlust; mit Antrieb statt '
                        'pruefen), umsehen (dazu Umsehen-Fenster und Umsehen-Knoten; ohne '
                        'Zusatz heck_bestaetigt dreht Amadeus nicht) oder selbst (nur mit '
                        'heck_bestaetigt: sucht den Standort mit kurzen Bewegungen, auch gleich '
                        'nach dem Start, und gibt nicht auf).'),
        DeclareLaunchArgument(
            'wiederfinden_bewegung_scharf', default_value='false',
            description='Zusatz des Pakets Wiederfinden (true/false, Vorgabe false), nur mit '
                        'wiederfinden pruefen, suchen, umsehen oder selbst: Bewegung ohne '
                        'Fahrbefehl entzieht die Standortfreigabe des Wächters; gerades '
                        'Schieben ohne Drehung bemerkt er nicht.'),
        DeclareLaunchArgument(
            'wiederfinden_heck_bestaetigt', default_value='false',
            description='Zusatz des Pakets Wiederfinden (true/false, Vorgabe false), nur mit '
                        'wiederfinden umsehen oder selbst (dort Pflicht): Amadeus dreht beim '
                        'Umsehen von selbst auf der Stelle, obwohl der Laser den Bereich direkt '
                        'hinter ihm nicht sieht '
                        '(KONZEPT 10.18); nach dem Absetzen nicht direkt hinter ihm stehen '
                        'bleiben.'),
        DeclareLaunchArgument(
            'freikommen', default_value='false',
            description='Paket Freikommen (true/false, Vorgabe false): an einer Engstelle setzt '
                        'Amadeus selbst kurz zurück (gerade, höchstens 0,40 m, nur auf der eben '
                        'gefahrenen Spur). Nur mit wiederfinden pruefen, suchen, umsehen oder '
                        'selbst; mit Antrieb erst nach der Antriebsprobe rückwärts. Nach hinten '
                        'sieht er '
                        'nichts: hinter ihm nichts abstellen, solange er an einer Engstelle '
                        'steht.'),
        DeclareLaunchArgument(
            'einparken', default_value='false',
            description='Einparken (true/false, Vorgabe false): vor engen Türen der '
                        'gespeicherten Karte hält Amadeus auf der Türachse, dreht auf der '
                        'Stelle zur Tür und fährt gerade hindurch; ohne Platz zum Drehen oder '
                        'mit Hindernis bleibt der Weg des Planers.'),
        DeclareLaunchArgument(
            'annaeherung', default_value='false',
            description='Paket Annäherung (true/false, Vorgabe false), nur mit einparken:=true: '
                        'Der Kollisionsmonitor bremst an der gepolsterten Kontur statt 12 cm '
                        'davor jede Bewegung anzuhalten; Planer und Einparken rechnen mit der '
                        'echten Kontur (KONZEPT 10.40).'),
        DeclareLaunchArgument(
            'sensorheilung', default_value='false',
            description='Selbstheilung der Sensoren (true/false, Vorgabe false): Nach einer '
                        'Unterbrechung von Kreisel oder Radsensoren hält Amadeus an und fährt '
                        'von selbst weiter, statt bis zum Neustart zu sperren (KONZEPT 10.42).'),
        DeclareLaunchArgument(
            'weiterfahren', default_value='false',
            description='Von selbst weiterfahren (true/false, Vorgabe false), nur mit '
                        'sensorheilung:=true und wiederfinden pruefen, suchen, umsehen oder '
                        'selbst: Hält eine Person oder ein Hindernis Amadeus an, wartet er und '
                        'fährt dieselbe Raumfahrt weiter, sobald es geht (KONZEPT 10.42).'),
        # Genau diese vierzehn Argumente (ARGUMENTE); jedes andere von der
        # Kommandozeile, auch zusatz_parameter und
        # encoder_start_verzoegerung_s, bricht die Vorpruefung ab (Kopf).
        OpaqueFunction(function=_pruefen),

        LogInfo(condition=IfCondition(antrieb),
                msg='Raumfahrt MIT Antrieb: Amadeus faehrt auf Raumauftraege, ohne '
                    'Nahbereichssensoren. Halt: NOT-AUS der App.'),
        LogInfo(condition=UnlessCondition(antrieb),
                msg='Raumfahrt OHNE Antrieb: die ganze Kette laeuft, niemand nimmt '
                    '/cmd_vel ab.'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(BASIS),
            launch_arguments={
                'antrieb': antrieb,
                'stillstand_bestaetigt': LaunchConfiguration('stillstand_bestaetigt'),
                'hwt601_accel_ms': LaunchConfiguration('hwt601_accel_ms'),
                # Fest, nicht von der Kommandozeile (Kopf der Basis)
                'encoder_start_verzoegerung_s': ENCODER_START_S,
                # Selbstheilung der Radsensoren (Kopf der Basis)
                'sensorheilung': LaunchConfiguration('sensorheilung'),
            }.items()),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(KERN),
            launch_arguments={
                'karte': LaunchConfiguration('karte'),
                'antrieb': antrieb,
                'app_dienste': LaunchConfiguration('app_dienste'),
                'rosbridge': LaunchConfiguration('rosbridge'),
                # Paket Wiederfinden; der Kern prueft Stufe, Zusatz und Stand selbst
                'wiederfinden': LaunchConfiguration('wiederfinden'),
                'wiederfinden_bewegung_scharf': LaunchConfiguration(
                    'wiederfinden_bewegung_scharf'),
                'wiederfinden_heck_bestaetigt': LaunchConfiguration(
                    'wiederfinden_heck_bestaetigt'),
                # Paket Freikommen; der Kern prueft Stufe, Probe und Stand selbst
                'freikommen': LaunchConfiguration('freikommen'),
                # Einparken; der Kern prueft Wert, Dateien und Stand selbst
                'einparken': LaunchConfiguration('einparken'),
                # Paket Annaeherung; der Kern prueft Wert, Einparken, Dateien und Stand
                'annaeherung': LaunchConfiguration('annaeherung'),
                # Selbstheilung und Weiterfahren; der Kern prueft Werte und Stand
                'sensorheilung': LaunchConfiguration('sensorheilung'),
                'weiterfahren': LaunchConfiguration('weiterfahren'),
                # Fest leer: Parameterdateien nur in der Simulation des Kerns
                'zusatz_parameter': '',
            }.items()),
    ])

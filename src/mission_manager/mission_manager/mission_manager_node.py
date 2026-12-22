#!/usr/bin/env python3
# ============================================================================
#  mission_manager_node.py - WP-4 Bedien-Layer (K1: echte Ausfuehrung)
#  ===========================================================================
#  Aufgabe:
#    - Smartphone-/LLM-Auftraege als JSON empfangen (command_json).
#    - Auftrag validieren.
#    - Fuer Typen MIT Behavior-Tree (pick_and_place, explore): den Auftrag als
#      RunMission-Action an den bt_orchestrator schicken -> ECHTE Ausfuehrung.
#      Phase/Fortschritt kommen als Action-Feedback zurueck (Befund K1).
#    - pick_object bleibt eine klar markierte Phasen-Simulation.
#    - go_to_room loest ein Karten-/Revisions-gebundenes Ziel aus der
#      semantischen Karte auf. Standardmaessig bleibt es Simulation; nur ein
#      separater Opt-in sendet das Ziel mit einem Recovery-freien Baum an Nav2.
#    - Status JSON fuer die GUI publizieren (bestehende Felder unveraendert,
#      Semantikfelder ausschliesslich additiv).
#
#  WICHTIGE TOPICS/ACTIONS:
#    Eingang : /mission_manager/command_json   (std_msgs/String)
#    Action  : <run_mission_action> (Client)   robot_interfaces/RunMission
#    Eingang : /offboard/available             (std_msgs/Bool, optional)
#    Eingang : /semantic/catalog_json          (std_msgs/String, optional)
#    Eingang : /semantic_map/status_json       (std_msgs/String, read-only)
#    Eingang : /safety/estop                   (std_msgs/Bool, nur mit
#              cancel_go_to_room_on_estop; true = NOT-AUS beendet go_to_room)
#    Ausgang : /mission_manager/status_json    (std_msgs/String)
#
#  ALLE PARAMETER -> config/mission_catalog.yaml.
# ============================================================================

import json
import math
import time
from typing import Dict, List, Optional

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.qos import QoSProfile, QoSDurabilityPolicy, QoSReliabilityPolicy
from rcl_interfaces.msg import ParameterDescriptor
from action_msgs.msg import GoalStatus
from action_msgs.srv import CancelGoal
from std_msgs.msg import String, Bool
from geometry_msgs.msg import PoseStamped, Twist
from nav2_msgs.action import NavigateToPose
from nav2_msgs.srv import ClearCostmapAroundRobot

from robot_interfaces.action import RunMission
from mission_manager.action_outcome import cancel_was_accepted, terminal_state
from mission_manager.command_payload import decode_command_payload
from mission_manager.execution_policy import (
    ORDER_REJECT_PREFIX,
    decode_localization_report,
    effective_real_types,
    execution_mode,
    go_to_room_execution_status,
    localization_loss_phase,
    localization_loss_state,
    localization_user_text,
    loss_end_message,
    loss_may_resume,
    order_allowed,
    pick_and_place_room_allowed,
)
from mission_manager import freikommen_meldung as freikommen
from mission_manager import weiterfahrt
from mission_manager.semantic_catalog import decode_catalog_payload
from mission_manager.semantic_room_goal import (
    decode_semantic_map_status,
    resolve_room_goal,
    semantic_snapshot_is_fresh,
)


# K-6b: NOT-AUS beendet eine Raumfahrt (nur mit cancel_go_to_room_on_estop).
ESTOP_TOPIC = '/safety/estop'
ESTOP_STOP_REASON = 'NOT-AUS: Raumfahrt beendet'
# Solange Nav2 den Abbruch noch nicht bestaetigt hat, ist die Fahrt nicht
# beendet; die Zwischenmeldung sagt das so.
ESTOP_STOPPING_REASON = 'NOT-AUS: Raumfahrt wird beendet'
# Fehlerpfade des Abbruchs nach einem NOT-AUS (Anforderung oder Bestaetigung
# scheitert, Nav2 nimmt ihn nicht an): Die Fahrt ist dann NICHT beendet, die
# Meldung darf das nicht behaupten.
ESTOP_CANCEL_FAILED_REASON = 'NOT-AUS: Abbruch fehlgeschlagen'
ESTOP_REJECT_REASON = 'NOT-AUS aktiv oder unbekannt - keine Raumfahrt'

# Paket Wiederfinden, Stufe pruefen (report_localization_state): Logzeilen
# woertlich, damit Auftraege sie mit grep finden. Die Texte fuer die App
# stehen in execution_policy.
LOCALIZATION_REPORT_ACTIVE_LOG = (
    'Standortzustand des Waechters wird gemeldet: neue Raumfahrt nur bei '
    'streng bestaetigter Lage')
LOCALIZATION_STATE_LOG = 'Standortzustand des Waechters'
LOCALIZATION_LOSS_STOP_LOG = (
    'Raumfahrt wird wegen fehlender Standortfreigabe abgebrochen')
# Paket Freikommen, Commit F4 (report_freikommen): Logzeile woertlich.
FREIKOMMEN_REPORT_ACTIVE_LOG = (
    'Stand des Freikommens wird gemeldet: Texte zum kurzen Zuruecksetzen')
# Paket Freikommen, Commit F5 (freikommen_abbruch): Logzeilen woertlich.
FREIKOMMEN_ABBRUCH_ACTIVE_LOG = (
    'Haengendes Zuruecksetzen beendet die Raumfahrt')
FREIKOMMEN_ABBRUCH_LOG = (
    'Raumfahrt wird beendet: Zuruecksetzen antwortet nicht')

# Von selbst weiterfahren (weiterfahren, KONZEPT 10.42): Logzeilen woertlich.
WEITERFAHREN_ACTIVE_LOG = 'Nach einem Halt geht eine Raumfahrt von selbst weiter'
WEITERFAHREN_WARTET_LOG = 'Raumfahrt wartet im Stand'
WEITERFAHREN_SENDET_LOG = 'Raumfahrt geht von selbst weiter'
WEITERFAHREN_ENDE_LOG = 'Raumfahrt geht nicht von selbst weiter'
# Mit status_sparsam: Rueckmeldungen von Nav2 (bis 100 je Sekunde) senden den
# Status nur noch, wenn der letzte so alt ist oder die Phase wechselt.
STATUS_SPARSAM_ABSTAND_S = 0.2
# So lange nach dem letzten Aussetzer gilt ein Aufgeben von Nav2 noch als
# Folge davon (es zaehlt 10 s ohne Bewegung ab dem Halt).
SENSORHALT_NOCH_S = 3.0
# In diesen Phasen sucht der Waechter den Standort selbst.
STANDORT_SUCHE_PHASEN = ('lost', 'searching', 'pausing', 'looking_around')

# Umfahren Schritt a (docs/handkartierung/KONZEPT.md 10.11): Der Baum der
# Raumfahrt (navigate_to_pose_raumfahrt.xml) wartet im Stand und plant neu,
# wenn der Weg versperrt ist; jedes Warten zaehlt Nav2 in
# number_of_recoveries. Auch das Leeren der globalen Kostenkarte zu Beginn
# zaehlt dort mit (ClearEntireCostmap ruft increment_recovery_count); darum
# gilt der Wert der ersten Rueckmeldung einer Fahrt als Grundstand, gezaehlt
# wird nur, was danach dazukommt. Die Meldung aendert nur den Text, nie die
# Phase:
# Das Fahrtor laesst eine Raumfahrt nur in nav2_ziel_senden und
# fahre_zum_raum durch (AUTHORIZED_PHASES in cmd_vel_mission_gate).
ROOM_BLOCKED_MESSAGE_S = 8.0


def room_blocked_message(count: int) -> str:
    return (f'Weg versperrt ({count}. Mal): Amadeus wartet kurz '
            'und plant neu.')


def room_blocked_failure(count: int, action_status) -> str:
    return (f'Weg versperrt: Amadeus kam nach {count}-mal Warten und '
            f'Neuplanen nicht zum Raumziel (Action-Status {action_status}). '
            'Hindernis wegraeumen oder ein anderes Fahrziel waehlen.')


class MissionManager(Node):
    def __init__(self):
        super().__init__('mission_manager')

        # -------------------------------------------------------------------
        # Parameter aus mission_catalog.yaml
        # -------------------------------------------------------------------
        self.declare_parameter('rooms', ['Wohnzimmer', 'Kueche', 'Flur'])
        self.declare_parameter('targets', ['Tisch', 'Regal'])
        self.declare_parameter('objects', ['Tasse', 'Flasche'])
        self.declare_parameter('phase_duration_s', 1.2)
        self.declare_parameter('use_dynamic_catalog', False)
        self.declare_parameter('catalog_topic', '/semantic/catalog_json')
        self.declare_parameter('semantic_map_status_topic', '/semantic_map/status_json')
        self.declare_parameter('semantic_map_expected_frame', 'map')
        self.declare_parameter('semantic_map_expected_fingerprint', '')
        self.declare_parameter('semantic_map_status_stale_timeout_s', 6.0)
        self.declare_parameter('offboard_topic', '/offboard/available')
        # K1: welche Auftragstypen ECHT ueber den Behavior-Tree laufen.
        self.declare_parameter('real_mission_types', ['pick_and_place', 'explore'])
        self.declare_parameter('enable_real_explore', False)
        self.declare_parameter('run_mission_action', '/run_mission')
        # Reale Raumfahrt ist ein separater, standardmaessig AUSgeschalteter
        # Nav2-Pfad. Sie kann nicht versehentlich ueber real_mission_types
        # aktiviert werden.
        self.declare_parameter('enable_real_go_to_room', False)
        self.declare_parameter('navigate_to_pose_action', '/navigate_to_pose')
        self.declare_parameter('go_to_room_behavior_tree', '')
        self.declare_parameter(
            'require_localization_for_real_go_to_room', True)
        self.declare_parameter(
            'localization_ready_topic', '/localization/ready')
        self.declare_parameter('localization_ready_timeout_s', 1.0)
        self.declare_parameter('localization_loss_grace_s', 0.8)
        # K-6b: Ein NOT-AUS beendet eine Raumfahrt endgueltig; ein spaeteres
        # estop=false setzt sie nie fort (LAB-1 §4). Standard AUS =
        # bisheriges Verhalten, dann gibt es kein Abo auf den NOT-AUS.
        self.declare_parameter('cancel_go_to_room_on_estop', False)
        # Paket Wiederfinden, Stufe pruefen: Standortzustand des Waechters
        # melden und eine neue Raumfahrt nur bei streng bestaetigter Lage
        # annehmen. Mit false (Vorgabe) abonniert, meldet und entscheidet der
        # Dienst wie vor dem Paket; neu ist dann nur dieser Parameter.
        self.declare_parameter('report_localization_state', False)
        # Paket Freikommen, Commit F4: ehrliche Meldungen zum kurzen
        # Zuruecksetzen (Stand des Knotens freikommen). Mit false (Vorgabe)
        # abonniert und meldet der Dienst wie vorher; neu ist dann nur dieser
        # Parameter. Aendert nur Texte, nie Zustand, Phase oder Abbruch.
        self.declare_parameter('report_freikommen', False)
        # KONZEPT 10.42: Gibt Nav2 eine Raumfahrt auf, wartet der Dienst im
        # Stand und schickt dasselbe Ziel wieder los, sobald nichts mehr
        # dagegen spricht (Regeln in weiterfahrt.py). Mit false (Vorgabe)
        # endet die Fahrt beim ersten Aufgeben, wie vorher.
        self.declare_parameter('weiterfahren', False)
        # KONZEPT 10.42: Nav2 meldet waehrend der Fahrt bis zu 100-mal je
        # Sekunde; jede Meldung schickte bisher einen ganzen Status an
        # Fahrtor und App. Mit true hoechstens etwa zehn je Sekunde.
        self.declare_parameter('status_sparsam', False)

        self.rooms = list(self.get_parameter('rooms').value)
        # Diese ursprüngliche Allowlist bleibt getrennt vom dynamischen
        # Raumkatalog. Der bestehende echte pick_and_place-Baum ignoriert das
        # Feld room und darf durch einen neu gezeichneten Raum nicht zusätzlich
        # freigeschaltet werden.
        self.pick_and_place_rooms = tuple(self.rooms)
        self.static_rooms = tuple(self.rooms)
        self.targets = list(self.get_parameter('targets').value)
        self.objects = list(self.get_parameter('objects').value)
        self.phase_duration_s = float(self.get_parameter('phase_duration_s').value)
        self.use_dynamic_catalog = bool(self.get_parameter('use_dynamic_catalog').value)
        self.catalog_topic = self.get_parameter('catalog_topic').value
        self.semantic_map_status_topic = str(
            self.get_parameter('semantic_map_status_topic').value)
        self.semantic_map_expected_frame = str(
            self.get_parameter('semantic_map_expected_frame').value)
        self.semantic_map_expected_fingerprint = str(
            self.get_parameter('semantic_map_expected_fingerprint').value)
        self.semantic_map_status_stale_timeout_s = float(
            self.get_parameter('semantic_map_status_stale_timeout_s').value)
        if (
                not math.isfinite(self.semantic_map_status_stale_timeout_s)
                or self.semantic_map_status_stale_timeout_s <= 0.0):
            raise ValueError(
                'semantic_map_status_stale_timeout_s muss endlich und > 0 sein')
        self.offboard_topic = self.get_parameter('offboard_topic').value
        configured_real_types = set(self.get_parameter('real_mission_types').value)
        self.enable_real_explore = bool(
            self.get_parameter('enable_real_explore').value)
        self.real_types = effective_real_types(
            configured_real_types,
            enable_real_explore=self.enable_real_explore)
        # Sicherheitsbarriere: Ein Konfigurationsfehler darf die vorbereitende
        # go_to_room-Simulation niemals in den Action-/Nav2-Pfad heben.
        if 'go_to_room' in configured_real_types:
            self.get_logger().error(
                "'go_to_room' aus real_mission_types entfernt: reale Fahrt ist nicht freigegeben.")
        if 'explore' in configured_real_types and not self.enable_real_explore:
            self.get_logger().warn(
                "'explore' bleibt Simulation: automatische Fahrt braucht "
                "enable_real_explore=true und das getrennte Fahrtor-Opt-in.")
        self.run_mission_action = self.get_parameter('run_mission_action').value
        self.enable_real_go_to_room = bool(
            self.get_parameter('enable_real_go_to_room').value)
        self.navigate_to_pose_action = str(
            self.get_parameter('navigate_to_pose_action').value).strip()
        if not self.navigate_to_pose_action:
            raise ValueError('navigate_to_pose_action darf nicht leer sein')
        self.go_to_room_behavior_tree = str(
            self.get_parameter('go_to_room_behavior_tree').value).strip()
        if self.enable_real_go_to_room and not self.go_to_room_behavior_tree:
            raise ValueError(
                'Reale Raumfahrt verlangt einen expliziten Recovery-freien '
                'go_to_room_behavior_tree')
        self.require_localization_for_real_go_to_room = bool(
            self.get_parameter(
                'require_localization_for_real_go_to_room').value)
        self.localization_ready_topic = str(
            self.get_parameter('localization_ready_topic').value).strip()
        if not self.localization_ready_topic:
            raise ValueError('localization_ready_topic darf nicht leer sein')
        self.localization_ready_timeout_s = float(
            self.get_parameter('localization_ready_timeout_s').value)
        if (
                not math.isfinite(self.localization_ready_timeout_s)
                or self.localization_ready_timeout_s <= 0.0):
            raise ValueError(
                'localization_ready_timeout_s muss endlich und > 0 sein')
        self.localization_loss_grace_s = float(
            self.get_parameter('localization_loss_grace_s').value)
        if (
                not math.isfinite(self.localization_loss_grace_s)
                or self.localization_loss_grace_s <= 0.0):
            raise ValueError(
                'localization_loss_grace_s muss endlich und > 0 sein')
        cancel_on_estop = self.get_parameter(
            'cancel_go_to_room_on_estop').value
        if not isinstance(cancel_on_estop, bool):
            # bool('false') waere True: nur echte Wahrheitswerte zulassen.
            raise ValueError(
                'cancel_go_to_room_on_estop muss true oder false sein')
        self.cancel_go_to_room_on_estop = cancel_on_estop
        report_state = self.get_parameter('report_localization_state').value
        if not isinstance(report_state, bool):
            raise ValueError(
                'report_localization_state muss true oder false sein')
        if report_state and not self.require_localization_for_real_go_to_room:
            # Die Meldung macht die Annahme nur strenger; ohne Pflicht zur
            # Lokalisierungsfreigabe waere das ein Widerspruch im Start.
            raise ValueError(
                'report_localization_state verlangt '
                'require_localization_for_real_go_to_room true')
        self.report_localization_state = report_state
        report_freikommen = self.get_parameter('report_freikommen').value
        if not isinstance(report_freikommen, bool):
            raise ValueError('report_freikommen muss true oder false sein')
        if report_freikommen and not self.report_localization_state:
            # Freikommen gibt es nur mit Wiederfinden ab Stufe pruefen
            # (Entscheidung 4.4); dessen Endtexte gehen vor.
            raise ValueError(
                'report_freikommen verlangt report_localization_state true')
        self.report_freikommen = report_freikommen
        weiterfahren = self.get_parameter('weiterfahren').value
        if not isinstance(weiterfahren, bool):
            raise ValueError('weiterfahren muss true oder false sein')
        if weiterfahren and not (
                self.enable_real_go_to_room
                and self.cancel_go_to_room_on_estop
                and self.report_localization_state):
            # Ohne NOT-AUS-Abo wuerde eine wartende Fahrt nach dem Loesen
            # wieder anfahren; ohne Standortzustand waere nicht zu pruefen,
            # ob die Lage wieder streng bestaetigt ist.
            raise ValueError(
                'weiterfahren verlangt enable_real_go_to_room, '
                'cancel_go_to_room_on_estop und report_localization_state '
                'true')
        self.weiterfahren = weiterfahren
        status_sparsam = self.get_parameter('status_sparsam').value
        if not isinstance(status_sparsam, bool):
            raise ValueError('status_sparsam muss true oder false sein')
        self.status_sparsam = status_sparsam

        # Pose-Katalog: Ablageort -> Pose. Dynamisch getypt, damit ein fehlender
        # Eintrag als None erkennbar ist (dann nutzt der BT seine Default-Pose).
        self.place_base_frame = str(self.declare_parameter('place_base_frame', 'map').value)
        self.place_arm_frame = str(self.declare_parameter('place_arm_frame', 'base_link').value)
        dyn = ParameterDescriptor(dynamic_typing=True)
        for t in self.targets:
            self.declare_parameter(f'place_base.{t}', descriptor=dyn)
            self.declare_parameter(f'place_arm.{t}', descriptor=dyn)

        # -------------------------------------------------------------------
        # Status-Publisher transient_local: spaete GUI-Verbindung bekommt Stand.
        # -------------------------------------------------------------------
        status_qos = QoSProfile(depth=1)
        status_qos.reliability = QoSReliabilityPolicy.RELIABLE
        status_qos.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL

        self.status_pub = self.create_publisher(String, '/mission_manager/status_json', status_qos)
        self.command_sub = self.create_subscription(
            String, '/mission_manager/command_json', self._on_command, 10)
        if self.enable_real_explore:
            self.create_subscription(
                String, '/explore/status_json', self._on_explore_status, 10)
        self.offboard_sub = self.create_subscription(
            Bool, self.offboard_topic, self._on_offboard, 10)
        if self.use_dynamic_catalog:
            catalog_qos = QoSProfile(depth=1)
            catalog_qos.reliability = QoSReliabilityPolicy.RELIABLE
            catalog_qos.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
            self.catalog_sub = self.create_subscription(
                String, self.catalog_topic, self._on_catalog, catalog_qos)

        # Read-only Cache der passiven semantischen Karte. Die Subscription
        # ist transient-local, damit auch ein spaeter gestarteter Manager den
        # letzten bestaetigten Snapshot bekommt.
        self.semantic_map_sub = self.create_subscription(
            String, self.semantic_map_status_topic,
            self._on_semantic_map_status, status_qos)
        self.localization_ready_sub = self.create_subscription(
            Bool, self.localization_ready_topic,
            self._on_localization_ready, 10)
        # K-6b: NOT-AUS nur mit ausdruecklichem Opt-in abonnieren. RELIABLE
        # und TRANSIENT_LOCAL wie safety_monitor (Sender) und Fahrtor; der
        # letzte Stand kommt auch bei spaetem Start an.
        # Tiefe 10 statt 1: Mit Tiefe 1 fiele ein Puls true -> false, der
        # innerhalb eines Executor-Durchlaufs ankommt, zu false zusammen; die
        # Raumfahrt liefe dann weiter. Ueber die App kommt so ein Puls
        # praktisch nicht vor: safety_monitor haelt den NOT-AUS fest und
        # wiederholt true alle 0,2 s bis zur ausdruecklichen Freigabe, und die
        # App gibt nur einen gemeldeten aktiven NOT-AUS frei, erst nach der
        # Rueckfrage 'NOT-AUS freigeben?'. Tiefe 10 haelt einen solchen Puls
        # trotzdem in Reihenfolge (true vor false), solange nicht mehr als 10
        # Meldungen auflaufen (etwa 2 s). Die Tiefe gehoert nicht zum
        # QoS-Abgleich: Das Abo bleibt mit dem Sender (Tiefe 1) vertraeglich,
        # und ein spaeter Start bekommt weiterhin nur dessen letzten Stand.
        self.estop_sub = None
        if self.cancel_go_to_room_on_estop:
            estop_qos = QoSProfile(depth=10)
            estop_qos.reliability = QoSReliabilityPolicy.RELIABLE
            estop_qos.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
            self.estop_sub = self.create_subscription(
                Bool, ESTOP_TOPIC, self._on_estop, estop_qos)

        # K1: Action-Client zum bt_orchestrator.
        self.mission_client = ActionClient(self, RunMission, self.run_mission_action)
        self.navigation_client = ActionClient(
            self, NavigateToPose, self.navigate_to_pose_action)

        # -------------------------------------------------------------------
        # Interner Zustand
        # -------------------------------------------------------------------
        self.state = 'idle'       # idle | running | success | failed | canceled
        self.phase = 'bereit'
        self.message = 'Bereit'
        self.progress = 0.0
        self.active_command: Dict = {}
        self.mode: Optional[str] = None   # 'real' | 'nav2' | 'sim' | None
        self.history: List[Dict] = []
        self.offboard_available = None
        self.last_rejection = ''          # S1-Fix: Ablehnung getrennt vom Zustand
        # „Fahrt abbrechen“ oder NOT-AUS seit dem letzten angenommenen
        # Auftrag, und dessen laufende Nummer (0: noch keiner)
        self._vom_nutzer_beendet = False
        self._auftrag_nr = 0
        self._semantic_snapshot = None
        self._semantic_snapshot_received_monotonic = None
        self.semantic_map_error = 'Noch kein gueltiger Semantik-Status empfangen'
        self.resolved_room_goal = None
        self._localization_ready = False
        self._localization_ready_received_monotonic = None
        self._localization_loss_started_monotonic = None
        # NOT-AUS (nur mit cancel_go_to_room_on_estop): None = noch kein
        # Signal (unbekannt), True = aktiv, False = frei.
        self._estop_active = None
        # Action-Epoche der Raumfahrt, die ein NOT-AUS beendet hat. Fuer sie
        # gibt weder Feedback noch eine spaete Zielannahme die Fahrt wieder
        # frei; ein spaeteres estop=false aendert daran nichts.
        self._estop_stopped_epoch = None
        # Paket Wiederfinden (nur mit report_localization_state gesetzt):
        # Action-Epoche der Raumfahrt, die der Takt wegen fehlender
        # Standortfreigabe abgebrochen hat, und ihr Endtext nach dem Grund
        # des Waechters beim Abbruch. Ein NOT-AUS derselben Epoche geht vor.
        self._loss_stopped_epoch = None
        self._loss_end_text = None
        # Letzter gueltiger Status des Waechters (decode_localization_report)
        self._localization_report = None
        self._localization_report_received_monotonic = None
        self._localization_report_error = 'Noch kein Status des Waechters empfangen'
        # Seit dem letzten angenommenen Auftrag ein Verlust gesehen: eine
        # spaetere Freigabe heisst dann "wiedergefunden".
        self._localization_loss_seen = False
        self._localization_logged_phase = None

        # Simulation (nur fuer Typen ohne Baum)
        self.phase_index = 0
        self.phase_started_at = time.monotonic()
        self.current_phases: List[str] = []

        # Echte Mission (Action)
        self._goal_handle = None
        # Massgebliche Sperre fuer den gesamten Action-Lebenszyklus: von
        # send_goal_async() bis Goal-Ablehnung oder bestaetigtem terminalem
        # WrappedResult. Zwischen Send und Goal-Antwort existiert noch kein
        # Handle; ein Abbruch in diesem Fenster wird deshalb vorgemerkt.
        self._real_goal_pending = False
        self._cancel_requested = False
        self._cancel_future = None
        self._action_epoch = 0
        self._active_action_epoch = None
        self._room_initial_distance = None
        # Wie oft der Baum der Raumfahrt gewartet hat (Weg versperrt), gezaehlt
        # ab dem Grundstand der ersten Rueckmeldung einer Fahrt
        self._room_recoveries = 0
        self._room_recoveries_basis = None
        self._room_recovery_monotonic = None
        self._hwt_hold_active = False
        self._hwt_seen_sequence = 0
        self._hwt_session_floor = 0
        # Laufende Raumfahrt ueber mehrere Versuche (nur mit weiterfahren)
        self._weiterfahrt: Optional[weiterfahrt.Weiterfahrt] = None
        # Letzter gesendeter Status (nur fuer status_sparsam)
        self._status_monotonic = None
        self._status_phase = None

        if self.report_localization_state:
            self._setup_localization_report()
        if self.report_freikommen:
            self._setup_freikommen_report()
        if self.weiterfahren:
            self._setup_weiterfahren()

        self.timer = self.create_timer(0.2, self._timer_tick)
        self._publish_status()
        self.get_logger().info(
            f"mission_manager bereit (echte Typen: {sorted(self.real_types)}, "
            f"Action '{self.run_mission_action}').")
        if self.enable_real_go_to_room:
            self.get_logger().warn(
                'REALE RAUMFAHRT AKTIV: go_to_room sendet ein Nav2-Ziel an '
                f"'{self.navigate_to_pose_action}' mit Behavior Tree "
                f"'{self.go_to_room_behavior_tree}'. "
                + ('Eine frische Lokalisierungsfreigabe ist Pflicht.'
                   if self.require_localization_for_real_go_to_room
                   else 'Lokalisierungsfreigabe ist AUSGESCHALTET.'))
        if self.enable_real_explore:
            self.get_logger().warn(
                'REALE AUTOMATISCHE ERKUNDUNG AKTIV: Explore-Auftraege '
                'werden an den Behavior-Tree weitergegeben.')
        if self.cancel_go_to_room_on_estop:
            self.get_logger().info(
                f"NOT-AUS ('{ESTOP_TOPIC}') beendet Raumfahrten; neue "
                'Raumfahrt nur nach empfangenem estop=false.')
        if self.report_localization_state:
            self.get_logger().warn(
                f'{LOCALIZATION_REPORT_ACTIVE_LOG} (Status '
                f"'{self.localization_status_topic}', Frist "
                f'{self.localization_status_timeout_s:.1f} s).')
        if self.report_freikommen:
            self.get_logger().warn(
                f'{FREIKOMMEN_REPORT_ACTIVE_LOG} (Stand '
                f"'{self.freikommen_status_topic}').")
            if self.freikommen_abbruch:
                self.get_logger().warn(
                    f'{FREIKOMMEN_ABBRUCH_ACTIVE_LOG} (Schweigen ueber '
                    f'{freikommen.STAND_ALTER_S:.1f} s oder Anfrage ueber '
                    f'{freikommen.ANFRAGE_HOECHSTENS_S:.1f} s).')
        if self.weiterfahren:
            self.get_logger().warn(
                f'{WEITERFAHREN_ACTIVE_LOG} (hoechstens '
                f'{weiterfahrt.OHNE_FORTSCHRITT_HOECHSTENS_S:.0f} s ohne '
                'Fortschritt; Sensorpruefung '
                + (f"'{self.sensorstand_topic}')."
                   if self.weiterfahren_sensorpruefung else 'nicht verlangt).'))

    def _setup_localization_report(self):
        """Stufe pruefen: Status des Waechters lesen (Entwurf 2.9).

        Nur mit report_localization_state. Der Status meldet Verlust, Suche,
        Umsehen, "nicht pruefbar" und "braucht Hilfe" als Klartext im Feld
        message; eine neue Raumfahrt braucht zusaetzlich eine frisch und
        streng bestaetigte Lage. Die Meldung kann nur verweigern, nie
        erlauben; der NOT-AUS geht immer vor.
        """
        self.declare_parameter(
            'localization_status_topic', '/localization/status_json')
        # Ein Status, der aelter ist als die Frist der laufenden
        # Lagepruefung des Waechters (pose_check_timeout_s, 2,0 s), sagt
        # nichts mehr; der Waechter sendet ihn im Takt von 5 Hz.
        self.declare_parameter('localization_status_timeout_s', 2.0)
        self.localization_status_topic = str(
            self.get_parameter('localization_status_topic').value).strip()
        if not self.localization_status_topic:
            raise ValueError('localization_status_topic darf nicht leer sein')
        timeout = self.get_parameter('localization_status_timeout_s').value
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError('localization_status_timeout_s muss eine Zahl sein')
        self.localization_status_timeout_s = float(timeout)
        if (
                not math.isfinite(self.localization_status_timeout_s)
                or self.localization_status_timeout_s <= 0.0):
            raise ValueError(
                'localization_status_timeout_s muss endlich und > 0 sein')
        # Fluechtig statt transient-local: Ein spaet verbundener Dienst soll
        # keinen alten Status als frisch empfangen; der Waechter sendet ihn
        # ohnehin im Takt.
        report_qos = QoSProfile(depth=1)
        report_qos.reliability = QoSReliabilityPolicy.RELIABLE
        report_qos.durability = QoSDurabilityPolicy.VOLATILE
        self.localization_report_sub = self.create_subscription(
            String, self.localization_status_topic,
            self._on_localization_report, report_qos)

    # ======================= Eingang / Validierung =======================
    def _on_command(self, msg: String):
        cmd, error = decode_command_payload(msg.data)
        if error is not None:
            self._reject(error)
            return

        command_type = str(cmd.get('type', '')).strip()
        self.get_logger().info(f'Auftrag empfangen: {cmd}')

        if command_type == 'cancel':
            # Bis zum naechsten Auftrag: Rueckmeldungen von Nav2 geben diese
            # Fahrt nicht mehr frei, und Amadeus sieht sich nicht mehr um (das
            # Fahrtor liest den Schluessel im Status).
            self._vom_nutzer_beendet = True
            self._cancel_current('Mission durch GUI abgebrochen')
            return

        if self.state == 'running' or self._real_goal_pending:
            # S1-Fix: NICHT die laufende Mission abbrechen - nur ablehnen.
            self._reject(
                'Vorherige Mission wird noch abgebrochen'
                if self._cancel_requested
                else 'Es laeuft bereits eine Mission')
            return

        self.resolved_room_goal = None
        ok, reason = self._validate_command(command_type, cmd)
        if not ok:
            self._reject(reason)
            return

        self.last_rejection = ''
        self._vom_nutzer_beendet = False
        self._auftrag_nr += 1
        if command_type == 'go_to_room' and self.enable_real_go_to_room:
            self._start_room_navigation(cmd)
            return
        mode = execution_mode(command_type, self.real_types)
        if mode == 'real':
            self._start_real_mission(command_type, cmd)
        else:
            self._start_sim_mission(command_type, cmd)

    def _validate_command(self, command_type: str, cmd: Dict):
        if command_type == 'go_to_room':
            self._expire_semantic_snapshot_if_stale()
            if (
                    self.cancel_go_to_room_on_estop
                    and self._estop_active is not False):
                # Fail-closed: aktiv oder noch nie empfangen -> keine Fahrt.
                return False, ESTOP_REJECT_REASON
            if self.weiterfahren:
                # Bleibend gesperrte Sensoren oder ein Fahrtor, das erst
                # noch Ruhe ohne Auftrag braucht: gleich ehrlich ablehnen.
                grund = weiterfahrt.auftrag_ablehnen(self._sensorstand_frisch())
                if grund is not None:
                    return False, ORDER_REJECT_PREFIX + grund
            if self._semantic_snapshot is None:
                return False, (
                    'Kein gueltiges semantisches Raumziel verfuegbar: '
                    f'{self.semantic_map_error}')
            goal, error = resolve_room_goal(
                self._semantic_snapshot,
                room_name=cmd.get('room'),
                room_id=cmd.get('room_id'))
            if error is not None:
                return False, error
            self.resolved_room_goal = goal
            if self.enable_real_go_to_room and self.report_localization_state:
                # Stufe pruefen: nur bei frischem Status, Phase localized und
                # Art confirmed; zusaetzlich zur Pruefung darunter, nie statt
                # ihrer.
                allowed, text = order_allowed(
                    self._localization_report_if_fresh(),
                    fresh=self._localization_report_is_fresh())
                if not allowed:
                    return False, ORDER_REJECT_PREFIX + text
            if (
                    self.enable_real_go_to_room
                    and self.require_localization_for_real_go_to_room
                    and not self._localization_is_ready()):
                return False, (
                    'Reale Raumfahrt gesperrt: globale Lokalisierung fehlt '
                    'oder ist veraltet')
            return True, 'ok'
        if command_type == 'pick_object':
            if cmd.get('object') not in self.objects:
                return False, f"Unbekanntes Objekt: {cmd.get('object')}"
            return True, 'ok'
        if command_type == 'pick_and_place':
            if cmd.get('object') not in self.objects:
                return False, f"Unbekanntes Objekt: {cmd.get('object')}"
            if not pick_and_place_room_allowed(
                    cmd.get('room'), self.pick_and_place_rooms):
                return False, f"Unbekannter Zielraum: {cmd.get('room')}"
            if cmd.get('target') not in self.targets:
                return False, f"Unbekannter Ablageort: {cmd.get('target')}"
            return True, 'ok'
        if command_type == 'explore':
            return True, 'ok'
        return False, f"Unbekannter Auftragstyp: {command_type}"

    # ======================= Pose-Katalog ===============================
    def _catalog_pose(self, param_name: str, frame: str, yaw_deg: bool):
        """Baut aus einem Katalog-Parameter eine PoseStamped. None, wenn der
        Eintrag fehlt/ungueltig ist (dann nutzt der BT seine Default-Pose).
        yaw_deg=True: [x, y, yaw_grad] (Basis) | False: [x, y, z] (Arm)."""
        arr = self.get_parameter(param_name).value
        if not isinstance(arr, (list, tuple)) or len(arr) < 3:
            return None
        p = PoseStamped()
        p.header.frame_id = frame
        p.pose.position.x = float(arr[0])
        p.pose.position.y = float(arr[1])
        if yaw_deg:
            yaw = math.radians(float(arr[2]))
            p.pose.orientation.z = math.sin(yaw / 2.0)
            p.pose.orientation.w = math.cos(yaw / 2.0)
        else:
            p.pose.position.z = float(arr[2])
            p.pose.orientation.w = 1.0
        return p

    # ======================= Echte Mission (Action) =====================
    def _start_room_navigation(self, cmd: Dict):
        if self.resolved_room_goal is None:
            self._finish(
                'failed', 'fehler',
                'Internes Raumziel fehlt; keine Navigation gestartet.', cmd)
            return
        if not self.navigation_client.server_is_ready():
            self._finish(
                'failed', 'fehler',
                f"Nav2 nicht erreichbar (Action '{self.navigate_to_pose_action}').",
                cmd)
            return

        if self.weiterfahren:
            self._weiterfahrt = weiterfahrt.Weiterfahrt(time.monotonic())
        self._send_room_goal(cmd)

    def _send_room_goal(self, cmd: Dict, fortsetzung: bool = False):
        """Raumziel an Nav2 senden; ``fortsetzung`` nur mit weiterfahren."""
        resolved = self.resolved_room_goal
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = resolved.frame_id
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = resolved.x
        goal.pose.pose.position.y = resolved.y
        goal.pose.pose.orientation.z = math.sin(resolved.yaw / 2.0)
        goal.pose.pose.orientation.w = math.cos(resolved.yaw / 2.0)
        goal.behavior_tree = self.go_to_room_behavior_tree

        self.state = 'running'
        self.mode = 'nav2'
        self.active_command = dict(cmd)
        self.phase = 'nav2_ziel_senden'
        if fortsetzung:
            self.message = f"Amadeus fährt weiter zu '{resolved.room_name}'."
            self._room_initial_distance = self._weiterfahrt.anfangsweg
        else:
            self.message = f"Fahrt zu '{resolved.room_name}' wird gestartet."
            self.progress = 0.0
            self._room_initial_distance = None
        self._room_recoveries = 0
        self._room_recoveries_basis = None
        self._room_recovery_monotonic = None
        self._localization_loss_started_monotonic = None
        # Neuer Auftrag: "wiedergefunden" gilt bis hierher (nur Meldung).
        self._localization_loss_seen = False
        self._goal_handle = None
        self._real_goal_pending = True
        self._cancel_requested = False
        self._cancel_future = None
        self._action_epoch += 1
        action_epoch = self._action_epoch
        self._active_action_epoch = action_epoch
        self.history.append({
            'event': ('weiterfahrt_gesendet' if fortsetzung
                      else 'start_room_navigation'),
            'command': cmd,
            'map_fingerprint': resolved.map_fingerprint,
            'map_revision': resolved.map_revision,
            't': time.time(),
        })
        self._publish_status()

        send_future = self.navigation_client.send_goal_async(
            goal,
            feedback_callback=lambda feedback, epoch=action_epoch:
                self._on_room_navigation_feedback(feedback, epoch))
        send_future.add_done_callback(
            lambda response_future, epoch=action_epoch:
                self._on_room_navigation_goal_response(response_future, epoch))

    def _on_room_navigation_goal_response(self, future, action_epoch):
        if self._active_action_epoch != action_epoch:
            return
        estop_stopped = self._estop_stopped(action_epoch)
        try:
            goal_handle = future.result()
        except Exception as exc:
            self._clear_action_state()
            self._finish(
                'failed', 'fehler',
                self._estop_note(
                    estop_stopped,
                    f'Nav2-Ziel konnte nicht gesendet werden: {exc}'),
                self.active_command)
            return

        if not goal_handle.accepted:
            if self._weiterfahrt_statt_ende(
                    'failed', action_epoch, abgelehnt=True):
                return
            was_canceled = self._cancel_requested or estop_stopped
            loss_end = self._loss_end_note(action_epoch)
            self._clear_action_state()
            if estop_stopped:
                message = f'{ESTOP_STOP_REASON} (vor der Zielannahme).'
            elif loss_end is not None:
                # Nur mit report_localization_state: Endtext nach dem Grund
                # des Waechters statt "abgebrochen" ohne Grund.
                message = loss_end
            elif was_canceled:
                message = 'Raumfahrt vor der Zielannahme abgebrochen.'
            else:
                message = 'Nav2 hat das Raumziel abgelehnt.'
            self._finish(
                'canceled' if was_canceled else 'failed',
                'abgebrochen' if was_canceled else 'fehler',
                message,
                self.active_command)
            return

        self._goal_handle = goal_handle
        if self.report_freikommen:
            self._freikommen_fahrt_beginnt()
        goal_handle.get_result_async().add_done_callback(
            lambda result_future, handle=goal_handle, epoch=action_epoch:
                self._on_room_navigation_result(result_future, handle, epoch))

        if estop_stopped:
            # NOT-AUS kam vor der Zielannahme: das angenommene Ziel sofort
            # abbrechen und die Fahrt nie freigeben.
            self._cancel_requested = True
        if self._cancel_requested:
            self._request_real_cancel(goal_handle, action_epoch)
            return

        self.phase = 'fahre_zum_raum'
        self.message = 'Nav2-Ziel angenommen; Raumfahrt laeuft.'
        self._publish_status()

    def _on_room_navigation_feedback(self, feedback_msg, action_epoch):
        if (
                self._active_action_epoch != action_epoch
                or self.state != 'running'
                or self.mode != 'nav2'
                or self._cancel_requested
                or self._vom_nutzer_beendet
                or self._estop_stopped(action_epoch)):
            # Nach einem NOT-AUS oder „Fahrt abbrechen“ darf Feedback die
            # Fahrphase nie wieder setzen, auch wenn der Abbruch abgelehnt
            # wurde: Das Fahrtor bleibt zu, bis Nav2 von selbst aufgibt.
            return
        remaining = max(0.0, float(feedback_msg.feedback.distance_remaining))
        if remaining > 0.01 and self._room_initial_distance is None:
            self._room_initial_distance = remaining
        if self._room_initial_distance:
            self.progress = max(
                0.0,
                min(0.99, 1.0 - remaining / self._room_initial_distance))
        now = time.monotonic()
        gezaehlt = int(getattr(
            feedback_msg.feedback, 'number_of_recoveries', 0) or 0)
        if self._room_recoveries_basis is None:
            # Erste Rueckmeldung: enthaelt das Leeren zu Beginn, kein Warten
            self._room_recoveries_basis = gezaehlt
        recoveries = max(0, gezaehlt - self._room_recoveries_basis)
        if self.report_freikommen:
            # Nav2 zaehlt Warten und Zuruecksetzen gemeinsam: Warten ist,
            # was nach 0,3 s keiner Anfrage des Freikommens zuzuordnen ist.
            self._freikommen_recoveries(now, recoveries)
        elif recoveries > self._room_recoveries:
            self._room_recoveries = recoveries
            self._room_recovery_monotonic = now
        # Phase bleibt fahre_zum_raum: Nur sie laesst das Fahrtor durch.
        self.phase = 'fahre_zum_raum'
        if (self._room_recovery_monotonic is not None
                and now - self._room_recovery_monotonic
                < ROOM_BLOCKED_MESSAGE_S):
            self.message = room_blocked_message(self._room_recoveries)
        else:
            self.message = f'Noch {remaining:.2f} m bis zum Raumziel.'
        if self.report_freikommen:
            text = self._freikommen_laufend_text(now)
            if text is not None:
                self.message = text
        if self._weiterfahrt is not None:
            self._weiterfahrt_rueckmeldung(feedback_msg.feedback, now)
        if (self.status_sparsam and self._status_phase == self.phase
                and self._status_monotonic is not None
                and 0.0 <= now - self._status_monotonic
                < STATUS_SPARSAM_ABSTAND_S):
            return
        self._publish_status()

    def _on_room_navigation_result(self, future, goal_handle, action_epoch):
        if (
                self._active_action_epoch != action_epoch
                or self._goal_handle is not goal_handle):
            return
        try:
            wrapped_result = future.result()
            action_status = wrapped_result.status
        except Exception as exc:
            self._cancel_requested = False
            self._cancel_future = None
            self.phase = 'status_unbekannt'
            self.message = (
                f'Nav2-Ergebnis nicht lesbar: {exc}. '
                'Keine neue Mission starten; mission_manager pruefen.')
            self._reject(self.message)
            return

        outcome = terminal_state(
            action_status,
            True,
            succeeded_status=GoalStatus.STATUS_SUCCEEDED,
            canceled_status=GoalStatus.STATUS_CANCELED,
            aborted_status=GoalStatus.STATUS_ABORTED)
        if outcome is None:
            self._cancel_requested = False
            self._cancel_future = None
            self.phase = 'status_unbekannt'
            self.message = (
                f'Unerwarteter nichtterminaler Nav2-Status {action_status}; '
                'mission_manager pruefen.')
            self._reject(self.message)
            return

        estop_stopped = self._estop_stopped(action_epoch)
        # Nur mit report_localization_state gesetzt; der NOT-AUS geht vor.
        loss_end = None if estop_stopped else self._loss_end_note(action_epoch)
        # Nur mit report_freikommen gesetzt (Waechter, Commit F5); NOT-AUS
        # und Lage gehen in den Zweigen unten vor (Reihenfolge der Pruefung).
        freikommen_end = self._freikommen_abbruch_note(action_epoch)
        recoveries = self._room_recoveries
        if self._weiterfahrt_statt_ende(outcome, action_epoch):
            return
        self._clear_action_state()
        if outcome == 'success':
            self._finish(
                'success', 'angekommen', 'Raumziel erreicht.',
                self.active_command, progress=1.0)
        elif outcome == 'canceled':
            self._finish(
                'canceled', 'abgebrochen',
                f'{ESTOP_STOP_REASON}.' if estop_stopped
                else loss_end or freikommen_end or 'Raumfahrt abgebrochen.',
                self.active_command)
        elif loss_end is not None:
            # Abbruch wegen fehlender Standortfreigabe: kein "Weg versperrt".
            self._finish('failed', 'fehler', loss_end, self.active_command)
        elif self.report_freikommen and not estop_stopped:
            # Paket Freikommen: Endtext aus dem Stand des Knotens, der beim
            # Ergebnis vorliegt (NOT-AUS und Lage gehen oben vor); hat der
            # Waechter die Fahrt beendet, sein Text.
            self._finish(
                'failed', 'fehler',
                freikommen_end or self._freikommen_endtext(action_status),
                self.active_command)
        else:
            self._finish(
                'failed', 'fehler',
                self._estop_note(
                    estop_stopped,
                    room_blocked_failure(recoveries, action_status)
                    if recoveries > 0
                    else 'Nav2-Raumfahrt fehlgeschlagen '
                    f'(Action-Status {action_status}).'),
                self.active_command)

    def _clear_action_state(self):
        self._real_goal_pending = False
        self._goal_handle = None
        self._cancel_requested = False
        self._cancel_future = None
        self._active_action_epoch = None
        self._room_initial_distance = None
        self._room_recoveries = 0
        self._room_recoveries_basis = None
        self._room_recovery_monotonic = None
        self._estop_stopped_epoch = None
        self._loss_stopped_epoch = None
        self._loss_end_text = None

    def _start_real_mission(self, command_type: str, cmd: Dict):
        if not self.mission_client.server_is_ready():
            # bt_orchestrator laeuft (noch) nicht -> ehrliche Fehlermeldung.
            self._finish('failed', 'fehler',
                         f"bt_orchestrator nicht erreichbar (Action '{self.run_mission_action}').",
                         cmd)
            return

        goal = RunMission.Goal()
        goal.mission_type = command_type
        goal.object = str(cmd.get('object', '') or '')
        goal.room = str(cmd.get('room', '') or '')
        goal.target = str(cmd.get('target', '') or '')

        # Pose-Katalog: Ablageort -> konkrete Posen ins Goal (sonst BT-Default).
        target = goal.target
        if target:
            base = self._catalog_pose(f'place_base.{target}', self.place_base_frame, yaw_deg=True)
            arm = self._catalog_pose(f'place_arm.{target}', self.place_arm_frame, yaw_deg=False)
            if base is not None:
                goal.place_base_goal = base
            if arm is not None:
                goal.place_pose = arm
            if base is None and command_type == 'pick_and_place':
                self.get_logger().warn(
                    f"Kein place_base-Katalogeintrag fuer '{target}' - BT nutzt Default-Pose.")
            elif base is not None:
                self.get_logger().info(
                    f"Ablegen bei '{target}': Basis ({base.pose.position.x:.2f}, "
                    f"{base.pose.position.y:.2f}) im {self.place_base_frame}.")

        self.state = 'running'
        self._hwt_hold_active = False
        self._hwt_session_floor = self._hwt_seen_sequence
        self._metric_exploration_result = None
        self._explore_started_wall = time.time()
        self.mode = 'real'
        self.active_command = dict(cmd)
        self.phase = 'gestartet'
        self.message = f'Mission gestartet: {command_type}'
        self.progress = 0.0
        self._goal_handle = None
        self._real_goal_pending = True
        self._cancel_requested = False
        self._cancel_future = None
        self._action_epoch += 1
        action_epoch = self._action_epoch
        self._active_action_epoch = action_epoch
        self.history.append({'event': 'start', 'command': cmd, 't': time.time()})
        self._publish_status()

        send_future = self.mission_client.send_goal_async(
            goal,
            feedback_callback=lambda feedback, epoch=action_epoch:
                self._on_mission_feedback(feedback, epoch))
        send_future.add_done_callback(
            lambda response_future, epoch=action_epoch:
                self._on_goal_response(response_future, epoch))

    def _on_goal_response(self, future, action_epoch):
        if self._active_action_epoch != action_epoch:
            return
        try:
            goal_handle = future.result()
        except Exception as exc:
            self._real_goal_pending = False
            self._cancel_requested = False
            self._cancel_future = None
            self._active_action_epoch = None
            self._finish('failed', 'fehler',
                         f'Mission konnte nicht an bt_orchestrator gesendet werden: {exc}',
                         self.active_command)
            return

        if not goal_handle.accepted:
            self._real_goal_pending = False
            self._goal_handle = None
            self._cancel_future = None
            self._active_action_epoch = None
            if self._cancel_requested:
                self._cancel_requested = False
                self._finish(
                    'canceled',
                    'abgebrochen',
                    'Mission vor dem Start abgebrochen; Action-Goal wurde nicht angenommen.',
                    self.active_command)
                return
            self._finish('failed', 'fehler',
                         'Mission vom bt_orchestrator abgelehnt (laeuft dort schon eine?).',
                         self.active_command)
            return

        self._goal_handle = goal_handle
        goal_handle.get_result_async().add_done_callback(
            lambda result_future, handle=goal_handle, epoch=action_epoch:
                self._on_mission_result(result_future, handle, epoch))

        if self._cancel_requested:
            # Abbruch kam an, waehrend send_goal_async noch auf die Annahme
            # wartete. Jetzt existiert das Handle: sofort serverseitig stoppen.
            self._request_real_cancel(goal_handle, action_epoch)
            self.get_logger().warn(
                'Vorgemerkten Missionsabbruch nach Goal-Annahme weitergegeben.')
            return

        self.message = 'Mission angenommen, laeuft ...'
        self._publish_status()

    def _on_mission_feedback(self, feedback_msg, action_epoch):
        if self._active_action_epoch != action_epoch:
            return
        fb = feedback_msg.feedback
        if self.state != 'running' or self.mode != 'real' or self._cancel_requested:
            return
        if fb.phase and not self._hwt_hold_active:
            self.phase = fb.phase
        self.progress = float(fb.progress)
        self.message = f'Phase: {self.phase}'
        self._publish_status()

    def _on_explore_status(self, msg: String):
        try:
            status = json.loads(msg.data)
        except (ValueError, TypeError):
            return
        if not isinstance(status, dict):
            return
        metric = status.get('metric_exploration')
        if (isinstance(metric, dict) and metric.get('schema_version') == 1
                and metric.get('outcome') in ('in_progress','metric_complete','usable_partial',
                                              'blocked_help_required','error','user_canceled')
                and self.state == 'running' and self.mode == 'real'
                and self.active_command.get('type') == 'explore' and not self._cancel_requested):
            stamp, started = status.get('time'), metric.get('started_wall_time')
            if (type(stamp) in (int,float) and type(started) in (int,float)
                    and 0 <= time.time()-stamp <= 2.
                    and started >= getattr(self, '_explore_started_wall', float('inf'))):
                self._metric_exploration_result = dict(metric)
                # Telemetry enriches the result; only the owned BT Action can
                # complete this mission. A delayed status never unlocks it.
                self._publish_status()
        sequence = status.get('hwt_recovery_sequence')
        if type(sequence) is not int or sequence < 0:
            return
        self._hwt_seen_sequence = max(self._hwt_seen_sequence, sequence)
        if (self.state != 'running' or self.mode != 'real'
                or self.active_command.get('type') != 'explore'
                or self._cancel_requested
                or sequence <= self._hwt_session_floor):
            return
        phase = status.get('phase')
        if phase in ('we_hwt_hold', 'we_hwt_recovery_validation'):
            self._hwt_hold_active = True
            self.phase = ('HWT_HOLD' if phase == 'we_hwt_hold'
                          else 'HWT_RECOVERING')
            self.message = 'Explore-Auftrag erhalten; HWT-Recovery ohne Fahrt.'
            self._publish_status()
        elif phase == 'we_hwt_resumed' and self._hwt_hold_active:
            self._hwt_hold_active = False
            self.phase = 'Explore'
            self.message = 'HWT validiert; Explore-Auftrag wird fortgesetzt.'
            self._publish_status()

    def _request_real_cancel(self, goal_handle, action_epoch):
        if (
                self._active_action_epoch != action_epoch
                or self._goal_handle is not goal_handle
                or self._cancel_future is not None):
            return
        try:
            cancel_future = goal_handle.cancel_goal_async()
        except Exception as exc:
            self._cancel_requested = False
            self.phase = 'laeuft'
            # Die Fahrt ist nicht beendet: kein 'Raumfahrt beendet' melden.
            self.message = self._estop_note(
                self._estop_stopped(action_epoch),
                f'Abbruch konnte nicht angefordert werden: {exc}',
                prefix=ESTOP_CANCEL_FAILED_REASON)
            self._reject(self.message)
            return

        self._cancel_future = cancel_future
        cancel_future.add_done_callback(
            lambda response_future, handle=goal_handle, epoch=action_epoch:
                self._on_cancel_response(response_future, handle, epoch))

    def _on_cancel_response(self, future, goal_handle, action_epoch):
        if (
                self._active_action_epoch != action_epoch
                or self._goal_handle is not goal_handle):
            # Das terminale Result kann vor der Cancel-Antwort eintreffen.
            return
        self._cancel_future = None
        try:
            response = future.result()
            canceling_goal_ids = (
                tuple(goal_info.goal_id.uuid)
                for goal_info in response.goals_canceling
            )
            accepted = cancel_was_accepted(
                response.return_code,
                canceling_goal_ids,
                tuple(goal_handle.goal_id.uuid),
                success_code=CancelGoal.Response.ERROR_NONE)
        except Exception as exc:
            self._cancel_requested = False
            self.phase = 'laeuft'
            # Die Fahrt ist nicht beendet: kein 'Raumfahrt beendet' melden.
            self.message = self._estop_note(
                self._estop_stopped(action_epoch),
                f'Abbruch konnte nicht bestaetigt werden: {exc}',
                prefix=ESTOP_CANCEL_FAILED_REASON)
            self._reject(self.message)
            return

        estop_stopped = self._estop_stopped(action_epoch)
        if accepted:
            self.phase = 'abbruch_angefordert'
            self.message = self._estop_note(
                estop_stopped,
                'Abbruch angenommen; warte auf Action-Ergebnis ...')
            self._publish_status()
            return

        # Ein leerer goals_canceling-Vektor bedeutet: Der Server hat den
        # Abbruch nicht angenommen (oft weil das Goal bereits terminal war).
        # Das nachfolgende WrappedResult entscheidet wahrheitsgemaess zwischen
        # success/failed/canceled.
        self._cancel_requested = False
        self.phase = 'abschluss_ausstehend'
        # Nav2 hat den Abbruch nicht angenommen; ob die Fahrt endet,
        # entscheidet erst das Ergebnis: kein 'Raumfahrt beendet' melden.
        self.message = self._estop_note(
            estop_stopped,
            f'Abbruch nicht angenommen (Code {response.return_code}); '
            'warte auf Missionsergebnis.',
            prefix=ESTOP_CANCEL_FAILED_REASON)
        self._reject(self.message)

    def _on_mission_result(self, future, goal_handle, action_epoch):
        if (
                self._active_action_epoch != action_epoch
                or self._goal_handle is not goal_handle):
            return
        try:
            wrapped_result = future.result()
            result = wrapped_result.result
            action_status = wrapped_result.status
        except Exception as exc:
            # Ohne WrappedResult ist nicht bewiesen, dass das Action-Goal
            # terminal ist. Aus Sicherheitsgruenden bleibt der Manager
            # gesperrt, damit kein zweites Goal parallel gestartet wird.
            self._cancel_requested = False
            self._cancel_future = None
            self.phase = 'status_unbekannt'
            self.message = (
                f'Missionsergebnis nicht lesbar: {exc}. '
                'Keine neue Mission starten; mission_manager pruefen.')
            self._reject(self.message)
            return

        outcome = terminal_state(
            action_status,
            bool(result.success),
            succeeded_status=GoalStatus.STATUS_SUCCEEDED,
            canceled_status=GoalStatus.STATUS_CANCELED,
            aborted_status=GoalStatus.STATUS_ABORTED)
        if outcome is None:
            # get_result_async() sollte nur terminal aufloesen. Bei einem
            # unerwarteten nichtterminalen Status bleibt die Sperre bestehen.
            self._cancel_requested = False
            self._cancel_future = None
            self.phase = 'status_unbekannt'
            self.message = (
                f'Unerwarteter nichtterminaler Action-Status {action_status}; '
                'mission_manager pruefen.')
            self._reject(self.message)
            return

        self._real_goal_pending = False
        self._goal_handle = None
        self._cancel_requested = False
        self._cancel_future = None
        self._active_action_epoch = None

        if outcome == 'canceled':
            self._finish('canceled', 'abgebrochen',
                         result.message or 'Mission vom Action-Server abgebrochen',
                         self.active_command)
        elif outcome == 'success':
            self._finish('success', 'fertig',
                         result.message or 'Mission erfolgreich abgeschlossen',
                         self.active_command, progress=1.0)
        else:
            self._finish('failed', 'fehler',
                         result.message or
                         f'Mission fehlgeschlagen (Action-Status {action_status})',
                         self.active_command)

    # ======================= Simulierte Mission =========================
    def _start_sim_mission(self, command_type: str, cmd: Dict):
        self.state = 'running'
        self.mode = 'sim'
        self.active_command = dict(cmd)
        self.phase_index = 0
        self.phase_started_at = time.monotonic()
        self.progress = 0.0

        if command_type == 'go_to_room':
            self.current_phases = [
                'Semantisches Ziel validiert',
                'Navigationsziel vorbereitet',
                'Vorbereitung abgeschlossen',
            ]
        elif command_type == 'pick_object':
            self.current_phases = ['Objekt suchen', 'Greifpose berechnen', 'Greifen', 'Griff pruefen']
        else:
            self.current_phases = ['Schritt 1', 'Schritt 2', 'Schritt 3']

        self.phase = self.current_phases[0]
        if command_type == 'go_to_room':
            self.message = (
                'Raumziel sicher aufgeloest (Simulation - keine Fahrt, kein Nav2-Auftrag)')
        else:
            self.message = f'Mission gestartet: {command_type} (Simulation - noch kein Baum)'
        self.history.append({'event': 'start_sim', 'command': cmd, 't': time.time()})
        self._publish_status()

    def _timer_tick(self):
        if self._expire_semantic_snapshot_if_stale():
            return
        if self._weiterfahrt is not None and self._weiterfahrt.wartet:
            self._weiterfahrt_takt(time.monotonic())
            return
        if self._weiterfahrt is not None and self._weiterfahrt_laufend_beenden():
            return
        if (
                self.require_localization_for_real_go_to_room
                and self._active_room_navigation()
                and self._localization_loss_requires_cancel()
                and self._fail_active_room_localization(
                    'Lokalisierungsfreigabe fehlt oder ist anhaltend veraltet')):
            return
        if (self.report_freikommen
                and self._freikommen_haengt(time.monotonic())):
            return
        if self.state == 'running' and self.mode == 'sim':
            self._tick_sim_mission()
        else:
            if self.report_freikommen:
                self._freikommen_takt(time.monotonic())
            # Status regelmaessig auffrischen (GUI nach Verbindungswechsel).
            self._publish_status()

    def _tick_sim_mission(self):
        elapsed = time.monotonic() - self.phase_started_at
        if elapsed < self.phase_duration_s:
            self.progress = self._sim_progress()
            self._publish_status()
            return
        self.phase_index += 1
        if self.phase_index >= len(self.current_phases):
            if self.active_command.get('type') == 'go_to_room':
                self._finish(
                    'success', 'vorbereitet',
                    'Semantisches Raumziel vorbereitet (Simulation - keine Fahrt)',
                    self.active_command, progress=1.0)
                return
            self._finish('success', 'fertig',
                         'Mission erfolgreich abgeschlossen (Simulation)',
                         self.active_command, progress=1.0)
            return
        self.phase = self.current_phases[self.phase_index]
        self.phase_started_at = time.monotonic()
        self.progress = self._sim_progress()
        self.message = f'Phase: {self.phase} (Simulation)'
        self._publish_status()

    def _sim_progress(self):
        if not self.current_phases:
            return 0.0
        return float(self.phase_index) / float(max(1, len(self.current_phases)))

    # ======================= Abbruch / Ablehnung ========================
    def _cancel_current(self, reason: str):
        if self.state != 'running' and not self._real_goal_pending:
            self._reject('Keine laufende Mission')
            return
        if self.state == 'running' and self.mode in {'real', 'nav2'}:
            if self._weiterfahrt is not None:
                if self._weiterfahrt.wartet:
                    # Im Warten laeuft kein Ziel in Nav2: sofort zu Ende.
                    self._finish(
                        'canceled', 'abgebrochen',
                        f'{ESTOP_STOP_REASON}.' if reason == ESTOP_STOP_REASON
                        else 'Raumfahrt abgebrochen.',
                        self.active_command)
                    return
                # Auch wenn schon ein Abbruch laeuft (Standort): Diese Fahrt
                # geht nicht mehr von selbst weiter.
                self._weiterfahrt.abgebrochen = True
            if self._cancel_requested:
                self._reject('Abbruch wurde bereits angefordert')
                return
            self._cancel_requested = True
            self.phase = 'abbruch_angefordert'
            wartend = (ESTOP_STOPPING_REASON if reason == ESTOP_STOP_REASON
                       else reason)
            self.message = f'{wartend}; warte auf Action-Bestaetigung ...'
            self.history.append({
                'event': 'cancel_requested',
                'command': self.active_command,
                't': time.time(),
            })
            if self._goal_handle is not None:
                self._request_real_cancel(
                    self._goal_handle,
                    self._active_action_epoch)
            self._publish_status()
            return
        self._finish('canceled', 'abgebrochen', reason, self.active_command)

    def _reject(self, reason: str):
        # S1-Fix: Ablehnung aendert den laufenden Missionszustand NICHT.
        self.last_rejection = reason
        self.get_logger().warn(f'Auftrag abgelehnt: {reason}')
        self.history.append({'event': 'rejected', 'reason': reason, 't': time.time()})
        self._publish_status()

    def _finish(self, state: str, phase: str, message: str, cmd: Dict, progress=None):
        self.state = state
        self._hwt_hold_active = False
        self._weiterfahrt = None
        self.mode = None
        self._localization_loss_started_monotonic = None
        self.phase = phase
        self.message = message
        if progress is not None:
            self.progress = progress
        self.history.append({'event': state, 'command': cmd, 't': time.time()})
        self._publish_status()

    # ======================= K-6b: NOT-AUS =============================
    def _on_estop(self, msg: Bool):
        """NOT-AUS (true = Halt); nur mit cancel_go_to_room_on_estop abonniert.

        estop=true beendet eine Raumfahrt ueber denselben Weg wie der
        Abbruch aus der App. Ist dieser Abbruch gescheitert, fordert ihn erst
        ein neu ausgeloester NOT-AUS (steigende Flanke) erneut an.
        estop=false merkt sich nur den Zustand: Es setzt nichts fort und
        startet nichts neu (LAB-1 §4); dafuer braucht es einen neuen Auftrag.
        """
        if not self.cancel_go_to_room_on_estop:
            return
        # Fail-closed: nur ein eindeutiges false gilt als frei.
        active = msg.data is not False
        # Steigende Flanke: vorher frei oder unbekannt, jetzt aktiv. Das
        # Wiederholen von true alle 0,2 s durch safety_monitor ist keine.
        rising_edge = active and self._estop_active is not True
        if active != self._estop_active:
            self.get_logger().info(
                'NOT-AUS-Signal: ' + ('aktiv.' if active else 'frei.'))
        self._estop_active = active
        if active:
            # Fuer das Fahrtor, falls es das Signal verpasst hat (Rechenstau)
            self._vom_nutzer_beendet = True
            self._end_room_drive_for_estop(rising_edge)

    def _end_room_drive_for_estop(self, rising_edge: bool):
        """Beendet eine wartende, startende oder laufende Raumfahrt.

        Der Auftragstyp wird wie in _on_command verglichen (str().strip()),
        damit eine angenommene Raumfahrt mit Leerzeichen im Typ nicht am
        NOT-AUS vorbeilaeuft. active_command selbst bleibt unveraendert
        (Status-JSON und Fahrtor entscheiden wie bisher). mode 'nav2' setzt
        nur _start_room_navigation; es ist immer eine Raumfahrt.
        """
        command_type = str(self.active_command.get('type', '')).strip()
        if (
                (self.mode != 'nav2' and command_type != 'go_to_room')
                or (self.state != 'running' and not self._real_goal_pending)):
            return
        nav2_drive = self.mode == 'nav2' or self._real_goal_pending
        if nav2_drive:
            epoch = self._active_action_epoch
            if self._estop_stopped(epoch):
                # Schon markiert: safety_monitor wiederholt estop=true alle
                # 0,2 s; das fordert nichts erneut an. Nur ein neu
                # ausgeloester NOT-AUS fordert einen gescheiterten Abbruch
                # noch einmal an, wenn keiner mehr aussteht (weder angefordert
                # noch Antwort offen). Die Markierung bleibt, damit weder
                # Feedback noch eine spaete Zielannahme die Fahrt freigibt.
                if (
                        rising_edge
                        and not self._cancel_requested
                        and self._cancel_future is None):
                    self.get_logger().warn(
                        'NOT-AUS erneut ausgeloest: Abbruch der Raumfahrt '
                        'wird erneut angefordert.')
                    self.history.append({
                        'event': 'estop_cancel_retry',
                        'command': self.active_command,
                        't': time.time(),
                    })
                    self._cancel_current(ESTOP_STOP_REASON)
                return
            self._estop_stopped_epoch = epoch
        self.get_logger().warn('NOT-AUS: Raumfahrt wird beendet.')
        self.history.append({
            'event': 'estop_stop',
            'command': self.active_command,
            't': time.time(),
        })
        if nav2_drive and self._cancel_requested:
            # Ein Abbruch laeuft schon (App, Lokalisierung, Karte): keinen
            # zweiten anfordern, aber den NOT-AUS melden.
            self.phase = 'abbruch_angefordert'
            self.message = (
                f'{ESTOP_STOPPING_REASON}; warte auf Action-Bestaetigung ...')
            self._publish_status()
            return
        self._cancel_current(ESTOP_STOP_REASON)

    def _estop_stopped(self, action_epoch) -> bool:
        """True, wenn ein NOT-AUS die Raumfahrt dieser Epoche beendet hat."""
        return (
            self._estop_stopped_epoch is not None
            and self._estop_stopped_epoch == action_epoch)

    @staticmethod
    def _estop_note(
            estop_stopped: bool, text: str,
            prefix: str = ESTOP_STOP_REASON) -> str:
        """Stellt bei einer vom NOT-AUS markierten Raumfahrt prefix voran.

        Ohne Markierung (Vorgabe aus, kein NOT-AUS) bleibt text wie bisher.
        Auf den Fehlerpfaden des Abbruchs ist die Fahrt nicht beendet; dort
        ESTOP_CANCEL_FAILED_REASON statt ESTOP_STOP_REASON uebergeben.
        """
        return f'{prefix}; {text}' if estop_stopped else text

    # ======================= WP-5: Offboard / dyn. Katalog =============
    def _on_offboard(self, msg: Bool):
        if self.offboard_available != msg.data:
            self.offboard_available = msg.data
            self.get_logger().info(
                f"Offboard-Server {'erreichbar' if msg.data else 'NICHT erreichbar'}.")
            self._publish_status()

    def _localization_is_ready(self):
        received = self._localization_ready_received_monotonic
        if received is None or self._localization_ready is not True:
            return False
        age = time.monotonic() - received
        return 0.0 <= age <= self.localization_ready_timeout_s

    def _on_localization_ready(self, msg: Bool):
        self._localization_ready = msg.data is True
        self._localization_ready_received_monotonic = time.monotonic()
        if self._localization_ready:
            self._localization_loss_started_monotonic = None
        self._publish_status()

    # ------------------------------------------------------------------
    # Paket Wiederfinden, Stufe pruefen (nur mit report_localization_state)
    # ------------------------------------------------------------------
    def _on_localization_report(self, msg: String):
        """Status des Waechters; nur gemerkt, gesendet wird im Takt."""
        report = decode_localization_report(msg.data)
        if report is None:
            # Ein ungueltiger Status verwirft den letzten gueltigen: Danach
            # gilt "Standort unbekannt", bis wieder ein gueltiger kommt.
            self._localization_report = None
            self._localization_report_received_monotonic = None
            self._localization_report_error = (
                'Status des Waechters nicht lesbar oder nicht von Stufe '
                'pruefen')
            return
        self._localization_report = report
        self._localization_report_received_monotonic = time.monotonic()
        self._localization_report_error = ''
        phase = report['phase']
        if localization_loss_phase(report):
            # Nicht beim ersten Start der Stufe b (Ursache start): Dort war
            # nie eine Lage, eine Freigabe heisst nicht "wiedergefunden".
            self._localization_loss_seen = True
        if phase != self._localization_logged_phase:
            self._localization_logged_phase = phase
            text = self._localization_text()
            self.get_logger().info(
                f'{LOCALIZATION_STATE_LOG}: {phase}'
                + (f' ({text})' if text else ''))

    def _localization_report_is_fresh(self) -> bool:
        received = self._localization_report_received_monotonic
        if received is None or self._localization_report is None:
            return False
        age = time.monotonic() - received
        return 0.0 <= age <= self.localization_status_timeout_s

    def _localization_report_if_fresh(self) -> Optional[dict]:
        return (
            self._localization_report
            if self._localization_report_is_fresh() else None)

    def _localization_text(self) -> Optional[str]:
        """Klartext zum Standort; None bei streng bestaetigter Lage."""
        report = self._localization_report_if_fresh()
        recovered = (
            report is not None
            and report['phase'] == 'localized'
            and self._localization_loss_seen)
        return localization_user_text(
            report, fresh=report is not None, recovered=recovered)

    # ------------------------------------------------------------------
    # Paket Freikommen, Commit F4 (nur mit report_freikommen)
    # ------------------------------------------------------------------
    def _setup_freikommen_report(self):
        """Stand des Knotens freikommen lesen (Entwurf Freikommen 3.6).

        Nur mit report_freikommen. Der Stand aendert nur Texte im Feld
        message, nie Zustand, Phase oder Abbruch (ein Abbruchweg kommt erst
        mit dem Waechter, Commit F5).
        """
        self.declare_parameter(
            'freikommen_status_topic', '/freikommen/status_json')
        self.freikommen_status_topic = str(
            self.get_parameter('freikommen_status_topic').value).strip()
        if not self.freikommen_status_topic:
            raise ValueError('freikommen_status_topic darf nicht leer sein')
        # Commit F5 (Schutzbereich, neuer Abbruchweg einer Fahrt): haengt
        # das Zuruecksetzen, beendet der Dienst die Raumfahrt. Nur mit
        # report_freikommen deklariert; Vorgabe false = nur der Text.
        self.declare_parameter('freikommen_abbruch', False)
        abbruch = self.get_parameter('freikommen_abbruch').value
        if not isinstance(abbruch, bool):
            raise ValueError('freikommen_abbruch muss true oder false sein')
        self.freikommen_abbruch = abbruch
        self._freikommen_abbruch_epoch = None
        self._freikommen_laeuft_seit = {}
        # Der Knoten sendet dauerhaft (Tiefe 1); Tiefe 10, damit kein Stand
        # zwischen zwei Durchlaeufen verloren geht.
        stand_qos = QoSProfile(depth=10)
        stand_qos.reliability = QoSReliabilityPolicy.RELIABLE
        stand_qos.durability = QoSDurabilityPolicy.TRANSIENT_LOCAL
        self._freikommen_stand = None
        self._freikommen_stand_monotonic = None
        self._freikommen_stand_unlesbar = False
        self._freikommen_zuordnung = freikommen.Zuordnung()
        self._freikommen_recoveries_roh = 0
        self._freikommen_warten_neu_seit = None
        self._freikommen_ende_schluessel = None
        self._freikommen_ende_seit = None
        self._freikommen_nachmeldung = None
        self.freikommen_status_sub = self.create_subscription(
            String, self.freikommen_status_topic, self._on_freikommen_status,
            stand_qos)

    def _freikommen_fahrt_beginnt(self):
        """Ziel angenommen: der zuletzt gesehene Stand wird Grundstand."""
        self._freikommen_zuordnung.fahrt_beginnt(self._freikommen_stand)
        self._freikommen_abbruch_epoch = None
        self._freikommen_laeuft_seit = {}
        self._freikommen_recoveries_roh = 0
        self._freikommen_warten_neu_seit = None
        self._freikommen_ende_schluessel = None
        self._freikommen_ende_seit = None
        self._freikommen_nachmeldung = None

    def _on_freikommen_status(self, msg: String):
        """Stand des Knotens; gemerkt, Texte im Takt und bei Rueckmeldung."""
        now = time.monotonic()
        stand = freikommen.status_lesen(msg.data)
        if stand is None:
            # fremdes Schema oder kaputt: heutiger Text, bis wieder ein
            # gueltiger Stand kommt
            self._freikommen_stand = None
            self._freikommen_stand_monotonic = None
            self._freikommen_stand_unlesbar = True
            return
        self._freikommen_stand = stand
        self._freikommen_stand_monotonic = now
        self._freikommen_stand_unlesbar = False
        gehoert = self._freikommen_zuordnung.notieren(stand)
        if gehoert and stand['zustand'] in freikommen.LAUFENDE_ZUSTAENDE:
            # seit wann diese Anfrage laeuft (Waechter, Commit F5)
            self._freikommen_laeuft_seit.setdefault(
                (stand['start'], stand['anfrage']), now)
        schluessel = freikommen.schluessel(stand)
        if (gehoert and freikommen.beendet(stand)
                and stand['kennwort'] == freikommen.KENNWORT_ERFOLG
                and schluessel != self._freikommen_ende_schluessel):
            self._freikommen_ende_schluessel = schluessel
            self._freikommen_ende_seit = now
        self._freikommen_nachmelden(now, stand, gehoert)

    def _freikommen_nachmelden(self, now, stand, gehoert):
        """Endstand bis 1 s nach dem Ergebnis: Text einmal ersetzen."""
        pending = self._freikommen_nachmeldung
        if pending is None:
            return
        if (not 0.0 <= now - pending['ergebnis'] <= freikommen.NACHMELDUNG_S
                or self._action_epoch != pending['epoch']
                or self.state != 'failed' or self._real_goal_pending):
            self._freikommen_nachmeldung = None
            return
        if (not gehoert or not freikommen.beendet(stand)
                or freikommen.schluessel(stand) == pending['schluessel']):
            return
        self._freikommen_nachmeldung = None
        text = freikommen.endtext(
            stand, 0.0, pending['warten'], pending['action_status'],
            pending['heute'], gehoert=True)
        if text != self.message:
            self.message = text
            self.history.append({
                'event': 'freikommen_nachmeldung', 'message': text,
                't': time.time()})
            self._publish_status()

    def _freikommen_alter(self, now) -> Optional[float]:
        received = self._freikommen_stand_monotonic
        return None if received is None else max(0.0, now - received)

    def _freikommen_recoveries(self, now, recoveries):
        """Warten = Recoveries minus Anfragen, ein Zuwachs erst nach 0,3 s."""
        self._freikommen_recoveries_roh = recoveries
        warten = freikommen.warten_gezaehlt(
            recoveries, self._freikommen_zuordnung.anfragen)
        if warten <= self._room_recoveries:
            self._freikommen_warten_neu_seit = None
            return
        if self._freikommen_warten_neu_seit is None:
            self._freikommen_warten_neu_seit = now
            return
        if now - self._freikommen_warten_neu_seit >= freikommen.WARTEN_VERZUG_S:
            self._room_recoveries = warten
            self._room_recovery_monotonic = now
            self._freikommen_warten_neu_seit = None

    def _freikommen_laufend_text(self, now) -> Optional[str]:
        stand = self._freikommen_stand
        if not self._freikommen_zuordnung.gehoert(stand):
            return None
        ende_seit = (None if self._freikommen_ende_seit is None
                     else now - self._freikommen_ende_seit)
        return freikommen.laufend(stand, self._freikommen_alter(now), ende_seit)

    def _freikommen_takt(self, now):
        """Im Takt: verzoegertes Warten und Texte ohne neue Rueckmeldung.

        Nur in einer laufenden Raumfahrt in fahre_zum_raum ohne Abbruch; nach
        NOT-AUS oder Verlust der Lage bleibt deren Text stehen.
        """
        if (not self._active_room_navigation() or self._cancel_requested
                or self.phase != 'fahre_zum_raum'
                or self._estop_stopped(self._active_action_epoch)):
            return
        vorher = self._room_recoveries
        self._freikommen_recoveries(now, self._freikommen_recoveries_roh)
        text = self._freikommen_laufend_text(now)
        if text is not None:
            self.message = text
        elif self._room_recoveries > vorher:
            self.message = room_blocked_message(self._room_recoveries)

    def _freikommen_endtext(self, action_status) -> str:
        """Endtext einer gescheiterten Raumfahrt aus dem Stand des Knotens."""
        now = time.monotonic()
        stand = self._freikommen_stand
        gehoert = self._freikommen_zuordnung.gehoert(stand)
        warten = freikommen.warten_gezaehlt(
            self._freikommen_recoveries_roh, self._freikommen_zuordnung.anfragen)
        heute = (room_blocked_failure(warten, action_status) if warten > 0
                 else f'Nav2-Raumfahrt fehlgeschlagen (Action-Status {action_status}).')
        text = freikommen.endtext(
            stand, self._freikommen_alter(now), warten, action_status, heute,
            gehoert=gehoert, unlesbar=self._freikommen_stand_unlesbar)
        self._freikommen_nachmeldung = {
            'ergebnis': now, 'epoch': self._action_epoch,
            'schluessel': freikommen.schluessel(stand) if gehoert else None,
            'warten': warten, 'action_status': action_status, 'heute': heute}
        return text

    def _freikommen_haengt(self, now) -> bool:
        """Waechter (Commit F5): haengendes Zuruecksetzen beendet die Fahrt.

        Nur mit freikommen_abbruch und nur in einer laufenden Raumfahrt ohne
        angeforderten Abbruch und ohne NOT-AUS: Gehoert der juengste Stand zu
        dieser Fahrt, laeuft seine Anfrage noch und schweigt der Knoten
        laenger als 2,0 s oder laeuft die Anfrage laenger als 20,0 s, fordert
        der Dienst den Abbruch ueber den vorhandenen Weg an (einmal je
        Fahrt). True, wenn er das in diesem Takt getan hat.
        """
        epoch = self._active_action_epoch
        if (not self.freikommen_abbruch
                or not self._active_room_navigation()
                or self._cancel_requested
                or self._goal_handle is None
                or self._estop_stopped(epoch)
                or self._freikommen_abbruch_epoch == epoch):
            return False
        stand = self._freikommen_stand
        if not self._freikommen_zuordnung.gehoert(stand):
            return False
        seit = self._freikommen_laeuft_seit.get(
            (stand['start'], stand['anfrage']))
        grund = freikommen.haengt(
            stand, self._freikommen_alter(now),
            None if seit is None else now - seit)
        if grund is None:
            return False
        self._cancel_requested = True
        self._freikommen_abbruch_epoch = epoch
        self.phase = 'abbruch_angefordert'
        self.message = freikommen.T_HAENGT_LAUFEND
        self.history.append({
            'event': 'freikommen_haengt', 'grund': grund,
            'command': self.active_command, 't': time.time()})
        self.get_logger().warn(
            f'{FREIKOMMEN_ABBRUCH_LOG} ({grund}, Anfrage {stand["anfrage"]}, '
            f'Zustand {stand["zustand"]}).')
        self._request_real_cancel(self._goal_handle, epoch)
        self._publish_status()
        return True

    def _freikommen_abbruch_note(self, action_epoch) -> Optional[str]:
        """Endtext, wenn der Waechter diese Raumfahrt beendet hat."""
        if (not self.report_freikommen
                or self._freikommen_abbruch_epoch is None
                or self._freikommen_abbruch_epoch != action_epoch):
            return None
        return freikommen.T_HAENGT_ENDE

    # ------------------------------------------------------------------
    # Von selbst weiterfahren (nur mit weiterfahren; Regeln: weiterfahrt.py)
    # ------------------------------------------------------------------
    def _setup_weiterfahren(self):
        # Die Simulation hat keinen HWT601; dort false (ausgewiesene
        # Abweichung wie require_hwt601_fusion am Fahrtor).
        self.declare_parameter('weiterfahren_sensorpruefung', True)
        self.declare_parameter(
            'sensorstand_topic', '/fusion/hwt601/status_json')
        # Wird nur gelesen. Den Namen nennt der Start; im Missionsdienst
        # selbst steht bewusst kein Fahrthema.
        self.declare_parameter('antriebsbefehl_topic', '')
        self.declare_parameter(
            'naehe_leeren_dienst',
            '/local_costmap/clear_around_local_costmap')
        verlangt = self.get_parameter('weiterfahren_sensorpruefung').value
        if not isinstance(verlangt, bool):
            raise ValueError(
                'weiterfahren_sensorpruefung muss true oder false sein')
        self.weiterfahren_sensorpruefung = verlangt
        namen = {}
        for name in ('sensorstand_topic', 'antriebsbefehl_topic',
                     'naehe_leeren_dienst'):
            namen[name] = str(self.get_parameter(name).value).strip()
            if not namen[name]:
                raise ValueError(f'{name} darf nicht leer sein')
        self.sensorstand_topic = namen['sensorstand_topic']
        self._sensorstand = None
        self._sensorstand_monotonic = None
        self._sensorhalt_monotonic = None
        if verlangt:
            self.create_subscription(
                String, self.sensorstand_topic, self._on_sensorstand, 1)
        self.create_subscription(
            Twist, namen['antriebsbefehl_topic'], self._on_antriebsbefehl, 5)
        self._naehe_client = self.create_client(
            ClearCostmapAroundRobot, namen['naehe_leeren_dienst'])

    def _on_sensorstand(self, msg: String):
        now = time.monotonic()
        self._sensorstand = weiterfahrt.sensorstand_lesen(msg.data)
        self._sensorstand_monotonic = now
        if self._sensorstand is not None and not self._sensorstand.gesund:
            self._sensorhalt_monotonic = now

    def _sensorstand_frisch(self) -> Optional[weiterfahrt.Sensorstand]:
        seit = self._sensorstand_monotonic
        if seit is None or not (
                0.0 <= time.monotonic() - seit
                <= weiterfahrt.SENSORSTAND_ALTER_S):
            return None
        return self._sensorstand

    def _on_antriebsbefehl(self, msg: Twist):
        if self._weiterfahrt is not None and not self._weiterfahrt.wartet:
            self._weiterfahrt.befehl(
                time.monotonic(), msg.linear.x, msg.angular.z)

    def _weiterfahrt_rueckmeldung(self, feedback, now):
        """Lage fuer den Fortschritt; Text, solange die Sensoren aussetzen."""
        self._weiterfahrt.anfangsweg = self._room_initial_distance
        pose = feedback.current_pose
        if pose.header.frame_id:
            # Ohne Rahmen konnte Nav2 die Lage gerade nicht bestimmen.
            q = pose.pose.orientation
            self._weiterfahrt.lage(
                now, pose.pose.position.x, pose.pose.position.y,
                2.0 * math.atan2(q.z, q.w))
        text = weiterfahrt.laufend_text(self._sensorstand_frisch())
        if text is not None:
            self.message = text

    def _standort_darf_weiter(self) -> bool:
        return loss_may_resume(
            self._localization_report_if_fresh(),
            fresh=self._localization_report_is_fresh())

    def _weiterfahrt_laufend_beenden(self) -> bool:
        """Beendet die laufende Fahrt, wenn sie nicht mehr ankommen kann.

        Sensoren bleibend gesperrt oder Motoren zu lange stumm (das Fahrtor
        gibt diese Fahrt nicht mehr frei), oder Nav2 faehrt lange nur auf der
        Stelle. Einmal je Fahrt ueber den vorhandenen Abbruch; True, wenn er
        in diesem Takt angefordert wurde.
        """
        fahrt = self._weiterfahrt
        if (fahrt.ende_text is not None or fahrt.abgebrochen
                or self._cancel_requested
                or not self._active_room_navigation()):
            return False
        text = (weiterfahrt.fahrt_beenden(self._sensorstand_frisch())
                or fahrt.kommt_nicht_voran(time.monotonic()))
        if text is None:
            return False
        fahrt.ende_text = text
        self._cancel_requested = True
        self.phase = 'abbruch_angefordert'
        self.message = text
        self.get_logger().warn(f'{WEITERFAHREN_ENDE_LOG}: {text}')
        if self._goal_handle is not None:
            self._request_real_cancel(
                self._goal_handle, self._active_action_epoch)
        self._publish_status()
        return True

    def _weiterfahrt_statt_ende(
            self, outcome, action_epoch, abgelehnt: bool = False) -> bool:
        """Nav2 ist mit dem Ziel fertig: warten statt beenden?

        True, wenn diese Methode das Ergebnis uebernommen hat (Warten oder
        eigener Endtext). False: weiter wie ohne den Schalter; das gilt fuer
        Ankunft, NOT-AUS, Abbruch aus der App, ungueltige Karte, haengendes
        Zuruecksetzen und einen Standortverlust, nach dem Amadeus nicht von
        selbst weiterfahren darf.
        """
        fahrt = self._weiterfahrt
        if (fahrt is None or outcome == 'success' or fahrt.abgebrochen
                or self._estop_stopped(action_epoch)):
            return False
        now = time.monotonic()
        verlust = self._loss_end_note(action_epoch) is not None
        if fahrt.ende_text is not None:
            self._clear_action_state()
            self._weiterfahrt_beenden(fahrt.ende_text)
            return True
        if verlust:
            # Ob Amadeus danach von selbst weiter darf, prueft schon der
            # erste Takt des Wartens unten.
            grund = weiterfahrt.GRUND_STANDORT
        elif (self._cancel_requested or outcome == 'canceled'
              or self._freikommen_abbruch_note(action_epoch) is not None):
            return False
        elif abgelehnt:
            grund = weiterfahrt.GRUND_NAVIGATION
        elif fahrt.steht_trotz_befehl(now):
            self._clear_action_state()
            self._weiterfahrt_beenden(weiterfahrt.ENDE_STEHT_TROTZ_BEFEHL)
            return True
        elif (self._sensorhalt_monotonic is not None
              and now - self._sensorhalt_monotonic <= SENSORHALT_NOCH_S):
            grund = weiterfahrt.GRUND_SENSOR
        else:
            grund = weiterfahrt.GRUND_WEG
        versperrt = self._room_recoveries > 0
        self._clear_action_state()
        fahrt.warten(now, grund, versperrt=versperrt)
        self.history.append({
            'event': 'weiterfahrt_wartet', 'grund': grund,
            'versuch': fahrt.versuche, 'command': self.active_command,
            't': time.time()})
        self.get_logger().warn(
            f'{WEITERFAHREN_WARTET_LOG} (Grund {grund}, Versuch '
            f'{fahrt.versuche}, seit '
            f'{now - fahrt.fortschritt_seit:.0f} s ohne Fortschritt).')
        self._weiterfahrt_takt(now)
        return True

    def _weiterfahrt_beenden(self, text: str):
        fahrt = self._weiterfahrt
        self.get_logger().warn(
            f'{WEITERFAHREN_ENDE_LOG} (Versuch '
            f'{0 if fahrt is None else fahrt.versuche}): {text}')
        self._finish('failed', 'fehler', text, self.active_command)

    def _weiterfahrt_hindernis(self) -> Optional[weiterfahrt.Hindernis]:
        """Was gerade dagegen spricht, das Ziel wieder loszuschicken."""
        if self.weiterfahren_sensorpruefung:
            hindernis = weiterfahrt.sensor_hindernis(self._sensorstand_frisch())
            if hindernis is not None:
                return hindernis
        report = self._localization_report_if_fresh()
        erlaubt, text = order_allowed(report, fresh=report is not None)
        if not erlaubt:
            return weiterfahrt.standort_hindernis(
                text, sucht=(report is not None
                             and report['phase'] in STANDORT_SUCHE_PHASEN))
        if not self._localization_is_ready():
            return weiterfahrt.standort_hindernis(None, sucht=False)
        if not self.navigation_client.server_is_ready():
            return weiterfahrt.NAVIGATION_HINDERNIS
        return None

    def _weiterfahrt_takt(self, now):
        """Im Takt, solange die Fahrt wartet (kein Ziel in Nav2)."""
        fahrt = self._weiterfahrt
        ende = None
        if self.resolved_room_goal is None:
            ende = weiterfahrt.ENDE_ZIEL_FEHLT
        if ende is None:
            ende = weiterfahrt.fahrt_beenden(self._sensorstand_frisch())
        if ende is None and not self._standort_darf_weiter():
            ende = loss_end_message(
                self._localization_report_if_fresh(),
                fresh=self._localization_report_is_fresh())
        if ende is not None:
            self._weiterfahrt_beenden(ende)
            return
        grund = fahrt.grund
        schritt, text = fahrt.entscheiden(now, self._weiterfahrt_hindernis())
        if schritt == 'beenden':
            self._weiterfahrt_beenden(text)
            return
        if fahrt.grund != grund:
            self.get_logger().info(f'{WEITERFAHREN_WARTET_LOG}: {text}')
        if schritt == 'senden':
            fahrt.gesendet(now)
            self.get_logger().info(
                f'{WEITERFAHREN_SENDET_LOG} (Versuch {fahrt.versuche}).')
            self._send_room_goal(self.active_command, fortsetzung=True)
            return
        if schritt == 'raeumen':
            self._naehe_leeren(fahrt, now)
        self.phase = weiterfahrt.PHASE_WARTET
        self.message = text
        self._publish_status()

    def _naehe_leeren(self, fahrt, now):
        """Alte Eintraege dicht um Amadeus aus der lokalen Kostenkarte."""
        if not self._naehe_client.service_is_ready():
            self.get_logger().warn(
                'Dienst zum Leeren der Naehe fehlt; Raumfahrt geht ohne weiter.')
            fahrt.geraeumt(now)
            return
        anfrage = ClearCostmapAroundRobot.Request()
        anfrage.reset_distance = weiterfahrt.RAEUMEN_KANTE_M
        self._naehe_client.call_async(anfrage).add_done_callback(
            lambda antwort, fuer=fahrt: self._naehe_geleert(antwort, fuer))

    def _naehe_geleert(self, antwort, fahrt):
        try:
            antwort.result()
        except Exception as exc:  # noqa: BLE001 - dann ohne Leeren weiter
            self.get_logger().warn(f'Leeren der Naehe fehlgeschlagen: {exc}')
        fahrt.geraeumt(time.monotonic())

    def _loss_end_note(self, action_epoch) -> Optional[str]:
        """Endtext, wenn der Takt diese Raumfahrt ohne Freigabe abbrach."""
        if (
                self._loss_stopped_epoch is None
                or self._loss_stopped_epoch != action_epoch):
            return None
        return self._loss_end_text

    def _localization_loss_requires_cancel(self) -> bool:
        now = time.monotonic()
        (
            self._localization_loss_started_monotonic,
            grace_expired,
        ) = localization_loss_state(
            self._localization_is_ready(),
            now=now,
            loss_started=self._localization_loss_started_monotonic,
            grace_s=self.localization_loss_grace_s)
        return grace_expired

    def _fail_active_room_localization(self, reason: str) -> bool:
        if not self._active_room_navigation():
            return False
        if not self._cancel_requested:
            self._cancel_requested = True
            if self.report_localization_state:
                # Wie beim NOT-AUS die Epoche merken; der Endtext folgt dem
                # Grund, den der Waechter beim Abbruch meldet. Ein NOT-AUS
                # derselben Epoche geht beim Ende immer vor.
                self._loss_stopped_epoch = self._active_action_epoch
                if (self._weiterfahrt is not None
                        and not self._standort_darf_weiter()):
                    self._weiterfahrt.abgebrochen = True
                self._loss_end_text = loss_end_message(
                    self._localization_report_if_fresh(),
                    fresh=self._localization_report_is_fresh(),
                    default_reason=reason)
                self.get_logger().warn(
                    f'{LOCALIZATION_LOSS_STOP_LOG} (Endtext: '
                    f'{self._loss_end_text})')
            self.phase = 'lokalisierung_verloren'
            self.message = f'{reason}; Nav2-Abbruch angefordert.'
            if self._goal_handle is not None:
                self._request_real_cancel(
                    self._goal_handle, self._active_action_epoch)
            self._publish_status()
        return True

    def _active_room_navigation(self) -> bool:
        return (
            self.state == 'running'
            and self.mode == 'nav2'
            and self.active_command.get('type') == 'go_to_room'
        )

    def _on_catalog(self, msg: String):
        update, error = decode_catalog_payload(msg.data)
        if error is not None:
            self.get_logger().warn(f'Semantik-Katalog ignoriert: {error}')
            return
        changed = False
        desired_rooms = list(update.get('rooms') or self.static_rooms)
        if desired_rooms != self.rooms:
            self.rooms = desired_rooms
            changed = True
        if changed:
            self.get_logger().info(
                f"Raumkatalog aus Semantik aktualisiert: {len(self.rooms)} Raeume; "
                'Objekte/Ablageziele bleiben statisch freigegeben.')
            self._publish_status()

    def _fail_active_room_preparation(self, reason: str) -> bool:
        if (
                self.state == 'running'
                and self.mode == 'sim'
                and self.active_command.get('type') == 'go_to_room'):
            self._finish(
                'failed', 'ziel_ungueltig',
                f'Semantisches Raumziel wurde ungueltig: {reason} (keine Fahrt)',
                self.active_command)
            return True
        if (
                self.state == 'running'
                and self.mode == 'nav2'
                and self.active_command.get('type') == 'go_to_room'):
            if self._weiterfahrt is not None:
                if self._weiterfahrt.wartet:
                    self._finish(
                        'failed', 'ziel_ungueltig',
                        f'Semantisches Raumziel wurde ungueltig: {reason}. '
                        'Raumfahrt beendet.', self.active_command)
                    return True
                self._weiterfahrt.abgebrochen = True
            if not self._cancel_requested:
                self._cancel_requested = True
                self.phase = 'ziel_ungueltig'
                self.message = (
                    f'Semantisches Raumziel wurde ungueltig: {reason}; '
                    'Nav2-Abbruch angefordert.')
                if self._goal_handle is not None:
                    self._request_real_cancel(
                        self._goal_handle, self._active_action_epoch)
                self._publish_status()
            return True
        return False

    def _invalidate_semantic_snapshot(self, reason: str) -> None:
        self._semantic_snapshot = None
        self._semantic_snapshot_received_monotonic = None
        self.semantic_map_error = reason
        self.resolved_room_goal = None

    def _semantic_snapshot_is_fresh(self) -> bool:
        return semantic_snapshot_is_fresh(
            self._semantic_snapshot_received_monotonic,
            time.monotonic(),
            self.semantic_map_status_stale_timeout_s)

    def _expire_semantic_snapshot_if_stale(self) -> bool:
        if self._semantic_snapshot is None or self._semantic_snapshot_is_fresh():
            return False
        reason = (
            'Semantik-Status ist aelter als '
            f'{self.semantic_map_status_stale_timeout_s:.1f} s')
        self._invalidate_semantic_snapshot(reason)
        self.get_logger().warn(f'Semantische Raumkarte abgelaufen: {reason}')
        return self._fail_active_room_preparation(reason)

    def _on_semantic_map_status(self, msg: String):
        snapshot, error = decode_semantic_map_status(
            msg.data,
            expected_frame_id=self.semantic_map_expected_frame,
            expected_fingerprint=self.semantic_map_expected_fingerprint)
        if error is not None:
            # Ein neuer ungueltiger Status invalidiert den alten Cache. So kann
            # nach Kartenwechsel/Fehler nie ein zuvor aufgeloestes Ziel weiter
            # als aktuell erscheinen.
            self._invalidate_semantic_snapshot(error)
            self.get_logger().warn(f'Semantische Raumkarte nicht verwendbar: {error}')
            if not self._fail_active_room_preparation(error):
                self._publish_status()
            return

        previous_binding = None
        if self._semantic_snapshot is not None:
            previous_binding = (
                self._semantic_snapshot.fingerprint,
                self._semantic_snapshot.revision)
        new_binding = (snapshot.fingerprint, snapshot.revision)
        self._semantic_snapshot = snapshot
        self._semantic_snapshot_received_monotonic = time.monotonic()
        self.semantic_map_error = ''
        if previous_binding is not None and previous_binding != new_binding:
            self.resolved_room_goal = None
            if self._fail_active_room_preparation(
                    'Kartenfingerprint oder Revision hat sich geaendert'):
                return
        self.get_logger().info(
            f'Semantische Raumkarte bereit: Revision {snapshot.revision}, '
            f'{len(snapshot.rooms)} Raeume, Fingerprint {snapshot.fingerprint[:12]}...')
        self._publish_status()

    # ======================= Statusausgabe =============================
    def _publish_status(self):
        semantic_status_age = (
            None
            if self._semantic_snapshot_received_monotonic is None
            else max(
                0.0,
                time.monotonic() - self._semantic_snapshot_received_monotonic)
        )
        semantic_map = {
            'available': self._semantic_snapshot is not None,
            'error': self.semantic_map_error,
            'status_age_seconds': semantic_status_age,
            'stale_timeout_seconds': self.semantic_map_status_stale_timeout_s,
        }
        if self._semantic_snapshot is not None:
            semantic_map.update({
                'map_fingerprint': self._semantic_snapshot.fingerprint,
                'map_revision': self._semantic_snapshot.revision,
                'frame_id': self._semantic_snapshot.frame_id,
                'room_count': len(self._semantic_snapshot.rooms),
            })
        localization_age = (
            None
            if self._localization_ready_received_monotonic is None
            else max(
                0.0,
                time.monotonic()
                - self._localization_ready_received_monotonic)
        )
        localization_loss_age = (
            None
            if self._localization_loss_started_monotonic is None
            else max(
                0.0,
                time.monotonic()
                - self._localization_loss_started_monotonic)
        )
        payload = {
            'state': self.state,
            'phase': self.phase,
            'message': self.message,
            'progress': self.progress,
            'active_command': self.active_command,
            'rooms': self.rooms,
            'pick_and_place_rooms': list(self.pick_and_place_rooms),
            'targets': self.targets,
            'objects': self.objects,
            'offboard_available': self.offboard_available,
            'cancel_pending': self._cancel_requested,
            'last_rejection': self.last_rejection,
            'semantic_map': semantic_map,
            'localization': {
                'required_for_real_go_to_room': (
                    self.require_localization_for_real_go_to_room),
                'ready': self._localization_is_ready(),
                'last_signal': self._localization_ready,
                'status_age_seconds': localization_age,
                'stale_timeout_seconds': self.localization_ready_timeout_s,
                'loss_age_seconds': localization_loss_age,
                'mission_cancel_grace_seconds': self.localization_loss_grace_s,
            },
            'resolved_room_goal': (
                self.resolved_room_goal.as_dict()
                if self.resolved_room_goal is not None else None),
            'go_to_room_execution': go_to_room_execution_status(
                self.enable_real_go_to_room),
            'explore_execution': (
                'bt_explicit_opt_in'
                if self.enable_real_explore
                else 'simulation_only_no_navigation'),
            'metric_exploration_result': getattr(self, '_metric_exploration_result', None),
            'time': time.time(),
        }
        if self.report_localization_state:
            self._add_localization_report(payload)
            # Fuer das Umsehen im Fahrtor: Hat ein Mensch die Fahrt beendet,
            # und ist seither ein neuer Auftrag gekommen?
            payload['auftrag_nr'] = self._auftrag_nr
            payload['vom_nutzer_beendet'] = self._vom_nutzer_beendet
        if self.weiterfahren:
            payload['weiterfahrt'] = (
                None if self._weiterfahrt is None
                else self._weiterfahrt.stand(time.monotonic()))
        self._status_monotonic = time.monotonic()
        self._status_phase = self.phase
        self.status_pub.publish(String(data=json.dumps(payload, ensure_ascii=False)))

    def _add_localization_report(self, payload: Dict):
        """Stufe pruefen: Standortzustand im Status (nur mit Schalter).

        Ohne laufende Mission haengt der Klartext an message an; die App
        zeigt message schon heute. Die Meldung selbst (self.message) bleibt
        unveraendert, ein NOT-AUS-Text steht also immer vorn.
        """
        report = self._localization_report_if_fresh()
        text = self._localization_text()
        received = self._localization_report_received_monotonic
        payload['localization'].update({
            'phase': None if report is None else report['phase'],
            'release_kind': None if report is None else report['release_kind'],
            'text': text,
            'report_age_seconds': (
                None if received is None
                else max(0.0, time.monotonic() - received)),
            'report_timeout_seconds': self.localization_status_timeout_s,
            'report_error': self._localization_report_error or None,
        })
        if (
                text is not None
                and self.state != 'running'
                and not self._real_goal_pending):
            payload['message'] = f'{self.message} | {text}'


def main(args=None):
    rclpy.init(args=args)
    node = MissionManager()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        if rclpy.ok():
            raise
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
